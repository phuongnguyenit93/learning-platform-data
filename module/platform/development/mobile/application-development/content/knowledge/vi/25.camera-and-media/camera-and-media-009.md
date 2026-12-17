# Quản lý bộ nhớ khi xử lý ảnh hoặc video độ phân giải cao

## Mục tiêu học tập

Sau bài học, người học có thể phân biệt file nén với pixels giải mã, tính ngân sách bộ nhớ cho ảnh 48 MP/video 4K, giảm kích thước ảnh trước khi decode, dùng bộ nhớ đệm có giới hạn, giải phóng camera/codec frames, xử lý media bằng Android BitmapFactory/ImageDecoder/CameraX và iOS Image I/O/AVFoundation/Core Video, điều phối tác vụ bất đồng bộ và kiểm thử memory pressure. Người học cũng biết bảo vệ media trong app-private storage, đồng bộ ngoại tuyến đúng tài khoản và không báo server đã nhận khi mới xử lý ảnh cục bộ.

**Bối cảnh:** Chương **Camera và đa phương tiện** thuộc mô-đun **MOBILE_APPLICATION_DEVELOPMENT** về thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Không có ghi chú đặc biệt bổ sung.

**Tình huống xuyên suốt — FieldReports:** An tạo báo cáo hiện trường R-104 thuộc tài khoản A, tenant X. An chọn 12 ảnh 48 MP và một video 4K, xem thumbnail, crop/annotate, lưu offline rồi upload. Bình có thể đăng nhập sau khi An logout trên cùng thiết bị. Mọi thông số thử nghiệm trong bài mang tính giả định để học, không phải giới hạn cố định của hệ điều hành.

**Nguyên tắc:** Có file nguyên bản trên disk không đồng nghĩa cần giữ bitmap nguyên bản trong RAM. Chỉ decode pixels cần dùng, trong thời gian cần dùng, với số tác vụ đồng thời được giới hạn.

## 1. Ảnh JPEG 5 MB vẫn có thể làm app hết bộ nhớ

JPEG 8.000 × 6.000 có thể nén còn khoảng 5 MB, nhưng khi giải mã sang RGBA 4 byte/pixel, pixels đã chiếm **192.000.000 bytes ≈ 183,11 MiB**. Nếu app giữ bản gốc, bản xoay và bản đã lọc cùng lúc, chúng có thể chiếm hơn 549 MiB trước khi tính compressed ByteArray, texture GPU, decoder buffers, UI framework và các thumbnails.

Hậu quả có thể là Android OutOfMemoryError, iOS jetsam termination, UI giật, video bị bỏ khung hình hoặc chậm upload do app bị kill. Không nên dựa vào việc một thiết bị flagship chạy được để suy mọi máy đều an toàn.

**Vấn đề thật:** peak đồng thời của pixels, bản sao, buffers và cache quan trọng hơn dung lượng file nén trên ổ đĩa.

## 2. Các lớp bộ nhớ phải theo dõi riêng

| Lớp | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Encoded file | JPEG/HEIC/MP4 ở ổ đĩa | Disk quota, thời hạn lưu, file streaming |
| Compressed bytes trong RAM | Kotlin ByteArray, Swift Data | Không read-all khi tệp lớn |
| CPU bitmap | Bitmap, CGImage backing | Downsample trước decode |
| GPU/graphics | Texture, render target, Surface | Giới hạn texture/intermediate và release |
| Video codec buffers | MediaCodec, CVPixelBuffer | Frame queue có bound, trả buffer |
| Camera analysis | ImageProxy, CMSampleBuffer | Đóng frame và backpressure |
| Chỉnh sửa | Crop, rotate, filter output | Non-destructive edit, tiling |
| Memory cache | Thumbnail bitmaps | LRU theo byte và phân vùng account |
| Disk thumbnail cache | Encoded derivative | Quota và bảo vệ dữ liệu |
| OS/runtime overhead | Heap, native, driver | Đo footprint của cả process |

Một bộ nhớ native/hardware có thể không hiện đầy đủ trong Java heap hoặc Swift allocations. Khi đánh giá, đo peak process footprint và graphics/native memory, không chỉ heap.

## 3. Công thức tính dung lượng pixels

Với ảnh không nén:

\[
M_{\mathrm{pixel}} \approx W \times H \times B
\]

Trong đó W/H là kích thước sau giải mã và B là bytes trên mỗi pixel. Đây là **payload gần đúng**, chưa bao gồm row stride padding, texture mipmaps, decoder scratch allocations và framework.

| Định dạng minh họa | Bytes/pixel | Lưu ý |
| --- | ---: | --- |
| RGB_565 | 2 | Không alpha, giảm chất lượng màu |
| RGBA_8888/BGRA_8888 | 4 | Phổ biến cho ảnh hiển thị |
| RGBA_F16 | 8 | Wide gamut/HDR có footprint lớn |
| YUV420 8-bit | Khoảng 1,5 | Chưa tính stride và alignment |
| P010 10-bit YUV420 | Khoảng 3 | Layout tùy codec/platform |

**1 MiB = 1.048.576 bytes**, còn 1 MB = 1.000.000 bytes.

### 3.1. Ảnh 12 MP

4.032 × 3.024 × 4 = 48.771.072 bytes ≈ **46,51 MiB**.

### 3.2. Ảnh 48 MP

8.000 × 6.000 × 4 = 192.000.000 bytes ≈ **183,11 MiB**. Ở RGBA_F16, payload xấp xỉ **366,21 MiB**.

### 3.3. Thumbnail 320 × 240

320 × 240 × 4 = 307.200 bytes ≈ **0,293 MiB**. Mười hai thumbnails chỉ khoảng **3,52 MiB**, trong khi mười hai originals 48 MP khoảng **2.197,3 MiB**. Đây là chênh lệch hơn 600 lần về pixels, chưa tính overhead.

## 4. Peak quan trọng hơn average

Một lúc app có thể tồn tại compressed Data, original RGBA, output xoay, output crop, preview GPU texture và ảnh thumbnail. Dù mỗi bước riêng lẻ chạy ổn, **đỉnh chồng lấn** có thể vượt ngân sách.

~~~mermaid
flowchart TD
    IN["Original JPEG/HEIC trên disk"] --> HEAD["Inspect header, dimensions, orientation"]
    HEAD --> ROUTE{"Mục đích?"}
    ROUTE -- "Gallery" --> THUMB["Decode thumbnail đúng target px"]
    ROUTE -- "Editor" --> EDIT["Decode region/preview + edit instructions"]
    ROUTE -- "Upload" --> FILE["File-backed streaming, không decode"]
    THUMB --> CACHE["Bounded byte cache"]
    EDIT --> DERIV["Lưu derivative khi cần"]
    FILE --> API["Backend validate + AuthZ"]
    CACHE --> RELEASE["Evict khi memory pressure"]
~~~

Đặt ngân sách theo tác vụ: số pixels mỗi output, cache budget, bao nhiêu decode tasks, frame queue depth, video player count, kích thước stream buffer và không gian cho OS/runtime. Giá trị cụ thể phụ thuộc thiết bị/OS và phải được đo.

## 5. Kích thước file nén không dự đoán được RAM

Hai JPEG 12 MP có thể có file size rất khác, nhưng decoded RGBA gần bằng nhau. Một file nén nhỏ với header dimensions cực lớn có thể gây **decompression bomb**. Ngược lại, file lớn có thể là ảnh animation, metadata nhiều hoặc video dài.

Một import pipeline cần các cổng độc lập:

1. Giới hạn compressed bytes.
2. Kiểm tra signature/format thật, không chỉ extension/MIME nhà cung cấp.
3. Đọc dimensions từ header mà chưa decode full pixels.
4. Dùng số nguyên lớn để tính pixel count, tránh overflow.
5. Giới hạn decoded pixel count/frame count/time duration khi phù hợp.
6. Kiểm tra định dạng hỗ trợ và dữ liệu corrupt/truncated.
7. Xử lý riêng HDR, HEIC, alpha, animated images và video codec.
8. Đối chiếu validation tại server trước khi nhận file.

**Input bytes cap không thay pixel count cap.**

## 6. Kích thước preview nên theo pixels thực tế của viewport

Một ô thumbnail 120 dp trên màn hình Android density 3× cần khoảng 360 pixels mỗi chiều; 120 pt trên iPhone scale 3× cũng tương tự. Decode 8.000 × 6.000 để hiển thị trong ô đó là lãng phí.

- Đo kích thước view theo pixel và scale.
- Chọn sampling/thumbnail target trước khi decoder cấp phát.
- Cân nhắc centerCrop/fitCenter và nội dung cần giữ.
- Cache output ở kích thước đích.
- Khi user zoom, decode vùng/tile hoặc kích thước lớn hơn theo nhu cầu.
- Không lấy mỗi một bản full-resolution để phục vụ mọi ảnh trong gallery.

Giảm mỗi chiều 4 lần làm số pixel còn xấp xỉ **1/16**. Ảnh 8.000 × 6.000 xuống gần 2.000 × 1.500 ở RGBA chỉ khoảng **11,44 MiB**, thay vì 183,11 MiB.

## 7. Nhận ảnh Android từ ContentResolver bằng streaming

Android Photo Picker/Storage Access Framework có thể trả **content URI**, không phải đường dẫn filesystem. Không chuyển URI.path thành File(path) rồi kỳ vọng đọc được. Nội dung có thể nằm ở provider hoặc cloud, và quyền có thời hạn.

Sai:

~~~kotlin
val bytes = resolver.openInputStream(uri)!!.readBytes()
val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
~~~

Code này giữ file compressed bytes và full decoded bitmap đồng thời.

Một cách nhập file có giới hạn:

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.IOException

fun stageMedia(
    resolver: ContentResolver,
    uri: Uri,
    destination: File,
    maxBytes: Long
): Long {
    require(maxBytes > 0L)
    var total = 0L
    try {
        val source = resolver.openInputStream(uri)
            ?: throw IOException("Cannot open media")
        source.use { input ->
            destination.outputStream().use { output ->
                val buffer = ByteArray(64 * 1024)
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    total += count.toLong()
                    if (total > maxBytes) {
                        throw IOException("Media too large")
                    }
                    output.write(buffer, 0, count)
                }
            }
        }
        return total
    } catch (error: Exception) {
        destination.delete()
        throw error
    }
}
~~~

**Giới hạn:** Đây là hàm đồng bộ; production gọi ngoài main thread, có cancellation, quota, random temp filename, file protection, checksum/validation, cleanup orphan files và recovery sau process death. Nếu ảnh cloud-backed chưa tải về, source có thể không mở được khi offline. Không lưu URI tạm như bản nháp bền vững nếu chưa được cấp quyền giữ lâu dài theo contract.

## 8. Android BitmapFactory: đọc header rồi decode bằng inSampleSize

**inJustDecodeBounds** chỉ đọc width/height/MIME từ nguồn mà không tạo bitmap. Đóng stream rồi mở stream thứ hai để decode mẫu giảm kích thước.

~~~kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.IOException

data class Dimensions(val width: Int, val height: Int)

fun inspectDimensions(
    resolver: ContentResolver,
    uri: Uri
): Dimensions {
    val options = BitmapFactory.Options().apply {
        inJustDecodeBounds = true
    }
    resolver.openInputStream(uri)?.use {
        BitmapFactory.decodeStream(it, null, options)
    } ?: throw IOException("Cannot read media")

    if (options.outWidth <= 0 || options.outHeight <= 0) {
        throw IOException("Invalid image header")
    }
    return Dimensions(options.outWidth, options.outHeight)
}

fun decodeSmallBitmap(
    resolver: ContentResolver,
    uri: Uri,
    maxEdgePixels: Int,
    sourcePixelLimit: Long
): Bitmap {
    require(maxEdgePixels > 0)
    val dims = inspectDimensions(resolver, uri)
    if (
        dims.width.toLong() * dims.height.toLong() >
        sourcePixelLimit
    ) {
        throw IOException("Pixel budget exceeded")
    }

    var sample = 1
    val maxSourceEdge = maxOf(dims.width, dims.height)
    while (
        maxSourceEdge.toLong() / sample > maxEdgePixels &&
        sample < (1 shl 20)
    ) {
        sample *= 2
    }

    val options = BitmapFactory.Options().apply {
        inSampleSize = sample
        inPreferredConfig = Bitmap.Config.ARGB_8888
    }

    return resolver.openInputStream(uri)?.use {
        BitmapFactory.decodeStream(it, null, options)
    } ?: throw IOException("Decode failed")
}
~~~

**Giới hạn:** Hàm chạy trên worker/IO dispatcher, không trên UI. inSampleSize có behavior phụ thuộc decoder/định dạng và không cam kết exact target size. Đọc EXIF orientation đúng một lần. Decode có thể thất bại dù header hợp lệ. Pixel count phải kiểm tra bằng Long và còn cần quota bytes/time/frames.

## 9. Android ImageDecoder: kích thước đích trước decode

Android API 28+ hỗ trợ ImageDecoder, cho phép đọc header và đặt target dimensions **trước** khi cấp phát bitmap.

~~~kotlin
import android.content.Context
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import androidx.annotation.RequiresApi

@RequiresApi(Build.VERSION_CODES.P)
fun smallPreview(
    context: Context,
    uri: Uri,
    maxEdge: Int
): Bitmap {
    require(maxEdge > 0)
    val source = ImageDecoder.createSource(
        context.contentResolver, uri
    )
    return ImageDecoder.decodeBitmap(source) {
        decoder, info, _ ->
        val width = info.size.width
        val height = info.size.height

        require(width > 0 && height > 0)
        require(
            width.toLong() * height.toLong()
                <= 100_000_000L
        )

        val scale = minOf(
            1.0,
            maxEdge.toDouble() /
                maxOf(width, height).toDouble()
        )

        decoder.setTargetSize(
            maxOf(1, (width * scale).toInt()),
            maxOf(1, (height * scale).toInt())
        )
        // Chỉ ép software khi cần CPU pixel operations.
        decoder.allocator =
            ImageDecoder.ALLOCATOR_SOFTWARE
    }
}
~~~

ImageDecoder có thể dùng allocator hardware phù hợp tác vụ hiển thị nhưng hardware bitmap vẫn tiêu thụ graphics memory và không phù hợp để sửa pixels trên CPU. Đừng ép mọi ảnh sang software nếu chỉ cần render; đồng thời đừng cố map hardware bitmap như một mảng mutable pixels.

**Giới hạn:** Đặt target size không bảo đảm decoder không có transient overhead. Cần xử lý unsupported format, ảnh corrupt, EXIF orientation, color space/HDR, cancellation và giới hạn số tác vụ decode.

## 10. Chọn Bitmap.Config và bộ nhớ cache

| Cấu hình | Payload thường gặp | Hệ quả |
| --- | ---: | --- |
| ARGB_8888 | 4 B/pixel | Chất lượng SDR/alpha phổ biến |
| RGB_565 | 2 B/pixel | Banding, giảm chất lượng, không alpha |
| RGBA_F16 | 8 B/pixel | HDR/wide gamut, footprint gấp đôi |
| HARDWARE | GPU/native backing | Không mutable software pixels |

Hạ từ ARGB_8888 sang RGB_565 chỉ giảm khoảng một nửa payload, có thể làm hỏng màu ảnh chứng cứ. **Giảm số pixels theo target size** thường an toàn hơn: giảm mỗi chiều 4 lần làm số pixel còn 1/16.

Khi bitmap được chia sẻ với ImageView/Compose/image loader, không gọi recycle tùy tiện trước khi owner đã ngừng dùng. Chọn thư viện ảnh và ownership thống nhất.

### 10.1. LruCache theo bytes

~~~kotlin
import android.graphics.Bitmap
import android.util.LruCache

class ThumbnailMemoryCache(maxBytes: Int) {
    private val cache =
        object : LruCache<String, Bitmap>(maxBytes) {
            override fun sizeOf(
                key: String,
                value: Bitmap
            ): Int {
                return value.allocationByteCount
            }
        }

    fun get(key: String): Bitmap? = cache.get(key)

    fun put(key: String, value: Bitmap) {
        cache.put(key, value)
    }

    fun trim() {
        cache.evictAll()
    }
}
~~~

Không chọn cache theo **100 ảnh** vì 100 thumbnails và 100 originals rất khác nhau. Cache key nên gồm account ID, tenant ID, attachment ID, revision, target size, crop/transform và color policy khi cần. Khi logout, không để thumbnails của An hiển thị trong phiên Bình.

Các thư viện như Coil/Glide có thể giảm công tự viết decoder/cache, nhưng **không tự cứu** nếu UI luôn request original-size, prefetch cả album hoặc giữ mọi bitmap trong state holder. Phải cấu hình request size, cache và cancellation phù hợp.

## 11. CameraX ImageAnalysis: luôn trả ImageProxy

CameraX chuyển frames đến analyzer qua **ImageProxy**. Nếu không gọi close khi xong, camera pipeline có thể cạn buffers hoặc stall.

~~~mermaid
sequenceDiagram
    participant C as CameraX
    participant A as Analyzer
    participant UI as State holder
    C->>A: analyze(ImageProxy N)
    A->>A: Tính feature nhỏ từ Y plane
    A->>UI: Gửi kết quả, không gửi full bitmap
    A->>A: image.close()
    C->>A: Frame N+1
~~~

~~~kotlin
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy

class SampledLumaAnalyzer(
    private val publishAverage: (Double) -> Unit
) : ImageAnalysis.Analyzer {
    override fun analyze(image: ImageProxy) {
        try {
            val yPlane = image.planes.firstOrNull()
                ?: return
            val buffer = yPlane.buffer
            val rowStride = yPlane.rowStride
            val pixelStride = yPlane.pixelStride

            var sum = 0L
            var count = 0L

            for (y in 0 until image.height step 16) {
                for (x in 0 until image.width step 16) {
                    val index = y * rowStride +
                        x * pixelStride
                    if (
                        index >= 0 &&
                        index < buffer.limit()
                    ) {
                        sum +=
                            (buffer.get(index).toInt() and 255)
                        count++
                    }
                }
            }
            if (count > 0L) {
                publishAverage(
                    sum.toDouble() / count
                )
            }
        } finally {
            image.close()
        }
    }
}
~~~

Ví dụ chỉ ước lượng độ sáng, không phải phân tích ảnh đầy đủ. Y plane có stride/padding; không giả định byte index bằng y × width + x. Đừng block analyzer thread để cập nhật UI. Nếu chuyển frame sang task async, phải quản lý ownership và close **sau khi** xử lý xong, hoặc copy bounded region cần thiết rồi close ngay.

### 11.1. Backpressure

- KEEP_ONLY_LATEST: phù hợp preview/ML chỉ quan tâm frame mới, chấp nhận bỏ frame cũ.
- BLOCK_PRODUCER: có thể chặn camera nếu analyzer chậm.
- Không dùng channel không giới hạn chứa ImageProxy chưa close.
- Giảm resolution/frame rate nếu model chỉ cần 640 px hoặc 10 fps.
- Đặt giới hạn số frames đang xử lý, đo thời gian p95 của analyzer.

## 12. CameraX ImageCapture nên ghi file, không decode để upload

ImageCapture có thể lưu file chụp độ phân giải cao vào app-private storage. Từ cùng file có thể phát sinh ba nhánh:

~~~text
Original file ở private storage
    → Thumbnail 320x240: decode nhỏ
    → Editor: preview/tile vừa viewport
    → Uploader: stream file hoặc derivative
~~~

Không bắt buộc decode ảnh 48 MP chỉ để gửi server. Một pipeline tốn RAM cần tránh:

~~~text
Capture 48 MP
→ Decode full Bitmap
→ Encode PNG ByteArray
→ Base64 String
→ JSON body
→ Upload
~~~

Base64 tăng kích thước dữ liệu nén khoảng một phần ba trước overhead của string/JSON. Dùng file-backed multipart/resumable upload khi API hỗ trợ, giới hạn buffers, và không báo đồng bộ xong khi mới chụp xong.

**Chú ý:** callback CameraX báo ghi file thành công không chứng minh file đã được import vào durable attachment/outbox. cacheDir có thể bị OS dọn; nếu cần offline nhiều ngày, chuyển vào vùng lưu trữ bền vững và commit metadata.

## 13. EXIF orientation và chỉnh sửa không phá bộ nhớ

Ảnh có thể lưu pixels landscape nhưng EXIF nói xoay 90°. Nếu decoder đã áp orientation rồi app xoay lần nữa, ảnh sẽ xoay sai.

- Đọc orientation từ metadata mà không full decode.
- Áp orientation một lần trong thumbnail/viewer/export.
- Không crop mất phần quan trọng do khác tỷ lệ preview và file.
- Không sửa pixels original nếu muốn giữ chứng cứ; lưu edit instructions.
- Chỉ render editor preview gần kích thước UI.
- Khi export full-resolution, dùng pipeline tile/region hoặc memory-bounded phù hợp.
- Dọn intermediates và không giữ các bản full-size trong undo history.

### 13.1. Non-destructive editing

~~~text
Original file (disk)
+
EditInstructions {
    cropRect
    rotationDegrees
    annotations
    brightness
    contrast
}
+
Preview derivative nhỏ trong RAM
~~~

Lịch sử Undo chỉ cần lưu edit parameters. Một chuỗi crop, rotate, blur lưu thành 10 Bitmap originals có thể tiêu thụ hàng GiB. Với filter xử lý từng tile (như blur), cần vùng lân cận halo pixels để không tạo vệt ở ranh giới.

## 14. Video 4K và phép tính memory per frame

Một video 3.840 × 2.160 ở 60 fps có nhiều frame. Mỗi frame RGBA_8888:

\[
3840 \times 2160 \times 4
=33\,177\,600\text{ bytes}
\approx31.64\text{ MiB}.
\]

Một frame YUV420 8-bit lý tưởng:

\[
3840\times2160\times1.5
=12\,441\,600\text{ bytes}
\approx11.87\text{ MiB}.
\]

Nếu queue giữ **30 frame RGBA** không giải phóng:

\[
30\times31.64\approx949.2\text{ MiB}.
\]

Đó mới là pixel payload; codec buffers và textures còn làm tăng footprint. Không phải mọi player giữ 30 frames; ví dụ chỉ mô tả nguy cơ của queue không giới hạn.

Tại 60 fps, lượng pixel data RGBA lý thuyết đi qua một pipeline sao chép toàn frame:

\[
33\,177\,600\times60
=1\,990\,656\,000\text{ bytes/s}
\approx1.99\text{ GB/s}.
\]

**Không dùng một mảng UIImage/Bitmap giữ mọi frame video.** Hardware decoding, Surface và buffer pools có thể tránh nhiều bản sao CPU, nhưng vẫn phải đo native/GPU resources.

## 15. Ba bài toán video phải tách

| Tác vụ | Hướng xử lý | Tránh |
| --- | --- | --- |
| Playback | Media3 ExoPlayer / AVPlayer dùng decoder và Surface/layer | Decode toàn video trước phát |
| Poster/thumbnail | Seek một frame, xuất theo maximum size | Tạo 100 frames 4K rồi cache RAM |
| Transcode | MediaCodec/MediaMuxer/Media3 Transformer hoặc AVFoundation export | Giữ uncompressed frames trong collection |
| Realtime ML | CameraX/AVCaptureVideoDataOutput, queue bounded | Mở task cho mỗi frame bất kể tốc độ |
| Upload | Stream original MP4/file-backed transfer | Base64 cả video trong JSON |

Video có thể chứa audio và presentation timestamps. Nếu bỏ frame để giảm tải **preview**, không đồng nghĩa được tùy tiện bỏ frame trong output file cần đồng bộ audio/video.

## 16. Android Media3 ExoPlayer và vòng đời tài nguyên

Player có thể giữ codec, renderers, audio track và Surface nằm ngoài heap. Một list 30 video thumbnails không nên tạo 30 ExoPlayers đồng thời.

~~~kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.media3.common.MediaItem
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView

class ClipPreviewActivity : ComponentActivity() {
    private var player: ExoPlayer? = null

    override fun onStart() {
        super.onStart()
        val created = ExoPlayer.Builder(this).build()
        player = created

        val view = findViewById<PlayerView>(
            R.id.playerView
        )
        view.player = created

        created.setMediaItem(
            MediaItem.fromUri(validatedLocalVideoUri())
        )
        created.prepare()
    }

    override fun onStop() {
        val view = findViewById<PlayerView>(
            R.id.playerView
        )
        view.player = null
        player?.release()
        player = null
        super.onStop()
    }

    private fun validatedLocalVideoUri():
        android.net.Uri {
        error("App repository supplies staged URI")
    }
}
~~~

Đây chỉ là skeleton lifecycle: cần layout, player state, playback position và chính sách PiP/background audio thực tế. Nếu app hỗ trợ phát nền, release tại thời điểm phù hợp thay vì máy móc ở onStop. Không tạo player mới cho mỗi recomposition/row.

## 17. MediaCodec output buffers có ownership rõ

Khi dùng MediaCodec trực tiếp:

- Trả output buffers qua API release phù hợp sau khi xử lý/render.
- Không giữ ByteBuffer tham chiếu sau khi đã trả lại codec.
- Với Surface output, tránh chuyển mọi frame qua CPU khi chỉ cần hiển thị.
- Khi seek, stop hoặc reconfigure, invalidate callbacks cũ và giải phóng buffer/Surface đúng vòng đời.
- Xử lý output format changes, EOS, codec errors và hardware/software fallback.
- Với YUV planes, kiểm tra row stride/pixel stride, không giả định chúng luôn packed NV21.
- Nếu phải tạo bản RGBA cho ML, crop/downsample và giới hạn frames inflight.

Một decoder có thể **stall** chỉ vì output buffers không được release, kể cả khi heap chưa đầy. Memory leak và resource starvation là hai vấn đề liên quan nhưng không giống nhau.

## 18. Frame pacing: khi xử lý chậm hơn tốc độ video

Ở 30 fps, khoảng cách giữa frames khoảng **33,3 ms**. Nếu analyzer dùng 80 ms cho mỗi frame mà vẫn enqueue mọi frame, hàng đợi tăng không giới hạn.

Các lựa chọn:

1. **Drop old frames** khi tác vụ chỉ cần kết quả realtime mới nhất.
2. **Lower resolution/frame rate** để giảm CPU, RAM và energy.
3. **Bounded queue** với chính sách overload rõ ràng.
4. **Backpressure** về producer khi API và mục đích cho phép.
5. **Measure p50/p95 processing time** so với frame interval.

Không dùng Channel hoặc AsyncStream không giới hạn để giữ raw ImageProxy/CVPixelBuffer lâu hơn vòng đời cần thiết. Khi drop frame, release hoặc close buffer đúng cách, không chỉ xóa reference UI.

## 19. iOS: vì sao UIImage(data:) không phải thumbnail decoder

Một cách dễ gây peak memory:

~~~swift
let fileBytes = try Data(contentsOf: originalURL)
let image = UIImage(data: fileBytes)
let compressedAgain = image?.jpegData(
    compressionQuality: 0.85
)
~~~

Tại một thời điểm có thể tồn tại compressed Data, decoded backing pixels, một bản Data mới và texture phục vụ UI. UIImage có thể giải mã trì hoãn, nên memory peak có thể xuất hiện **khi vẽ hoặc transform**, không phải ngay lúc khởi tạo.

Đối với thumbnail, hãy dùng **Image I/O** đọc thông tin từ file URL và tạo thumbnail đúng target size. Đối với upload, dùng **file URL/file-backed transfer**, không phải Data chứa toàn video.

### 19.1. Không kết luận UIImage là một cấu trúc dữ liệu nhẹ

UIImage là wrapper hiển thị. Một UIImage có thể giữ CGImage/CIImage/image representations, và nhiều UI instances có thể tham chiếu cùng backing data hoặc tạo bản sao khi transform. Ownership và lifetime phải được đo, không suy chỉ từ số lượng wrapper.

## 20. iOS Image I/O: CGImageSource thumbnail từ file

Dùng CGImageSourceCreateThumbnailAtIndex để giải mã **thumbnail tại nguồn**, giới hạn kích thước trước khi materialize CGImage.

~~~swift
import Foundation
import ImageIO
import CoreGraphics

enum MediaThumbnailError: Error {
    case cannotOpenSource
    case invalidDimensions
    case cannotCreateThumbnail
}

func makeSmallImage(
    at fileURL: URL,
    maxEdgePixels: Int
) throws -> CGImage {
    guard maxEdgePixels > 0 else {
        throw MediaThumbnailError.invalidDimensions
    }

    let sourceOptions: [CFString: Any] = [
        kCGImageSourceShouldCache: false
    ]

    guard let source = CGImageSourceCreateWithURL(
        fileURL as CFURL,
        sourceOptions as CFDictionary
    ) else {
        throw MediaThumbnailError.cannotOpenSource
    }

    guard let info = CGImageSourceCopyPropertiesAtIndex(
        source, 0, nil
    ) as? [CFString: Any],
        let width = info[kCGImagePropertyPixelWidth]
            as? Int,
        let height = info[kCGImagePropertyPixelHeight]
            as? Int,
        width > 0,
        height > 0
    else {
        throw MediaThumbnailError.invalidDimensions
    }

    let sourcePixels = Int64(width) * Int64(height)
    guard sourcePixels <= 100_000_000 else {
        throw MediaThumbnailError.invalidDimensions
    }

    let thumbnailOptions: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceThumbnailMaxPixelSize: maxEdgePixels,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceShouldCacheImmediately: true
    ]

    guard let image = CGImageSourceCreateThumbnailAtIndex(
        source, 0, thumbnailOptions as CFDictionary
    ) else {
        throw MediaThumbnailError.cannotCreateThumbnail
    }
    return image
}
~~~

**Điểm mạnh:**

- Không cần đọc toàn bộ file vào Data.
- Đọc pixel dimensions trước khi decode.
- Decode output gần target edge, không giữ 48 MP original khi chỉ cần thumbnail.
- Tùy format, Image I/O có thể áp transform theo EXIF orientation.
- File URL có thể nằm trong private staged storage và được quản lý riêng.

**Giới hạn:** Source có thể corrupt, animated/multi-frame, color profiles/HDR; header không bảo đảm nội dung decode hợp lệ. Với ảnh nhiều frame hoặc nhiều trang, cần xét frame index, count và tổng tài nguyên. Chạy tác vụ ngoài main actor, kiểm tra file protection/security-scoped access và giữ nguyên privacy policy về EXIF.

## 21. Swift: pixel size và scaling trên iPhone/iPad

Trên iOS, View thường đo bằng **points**, còn Image I/O thumbnail size được biểu diễn qua **pixels**. Nếu ảnh hiển thị rộng 200 pt trên scale 3×, target hợp lý có thể gần 600 px theo chiều tương ứng.

Không chọn maxPixelSize bằng điểm đo UI nếu muốn đảm bảo chất lượng retina; cũng không luôn chọn original 8.000 px chỉ vì màn hình lớn.

Khi cần crop, phải tính aspect ratio/output viewport. Một ảnh 8.000 × 6.000 đưa vào ô vuông nhỏ có thể decode thành 600 px gần cạnh lớn rồi crop; nếu chỉ crop một vùng cực nhỏ trong original, dùng region/tiled strategy nếu codec/library có khả năng.

### 21.1. EXIF orientation và double rotation

CGImageSource option CreateThumbnailWithTransform có thể áp orientation. Đừng áp thêm UIImage orientation transform một lần nữa mà không kiểm tra dữ liệu output. Đối với ảnh chứng cứ, cần thống nhất preview và final upload image.

## 22. UIImage, CGImage, CIImage và CVPixelBuffer

| Loại dữ liệu | Vai trò | Nguồn chi phí bộ nhớ |
| --- | --- | --- |
| UIImage | UI wrapper, scale/orientation | CGImage/CIImage backing, deferred decode |
| CGImage | Raster image | Decoded pixel storage |
| CIImage | Mô tả graph Core Image, có thể lazy | Materialization khi render/transform |
| CIContext | Engine render Core Image | Texture/cache/native allocations |
| CVPixelBuffer | Core Video pixel planes | Native buffers/pool |
| MTLTexture | GPU image resource | GPU heap, mipmaps/targets |
| Swift Data | Encoded file bytes hoặc payload khác | Trọn tệp trong RAM và bản sao khi bridge |

**CIImage có thể lightweight khi chỉ biểu diễn operations**, nhưng output của CIContext.createCGImage hoặc render vào texture vẫn tốn bộ nhớ tương ứng dimensions. Không giữ mọi intermediate output nếu không cần.

### 22.1. Core Image pipeline

Thay vì tạo ba CGImages full-resolution liên tiếp, có thể xây một CIImage graph rồi render **một output** theo kích thước cần. Một số filters yêu cầu buffers tạm; vẫn cần profiling và giới hạn concurrency.

Tái sử dụng CIContext đúng ownership/threading model có thể giảm setup overhead; nhưng context và caches cũng phải được quản lý khi không còn dùng hoặc memory pressure cao.

## 23. iOS autoreleasepool trong vòng xử lý ảnh hàng loạt

Trong một vòng lặp đồng bộ xử lý nhiều ảnh, Foundation/UIKit/CGImage bridge objects có thể được autorelease muộn hơn kỳ vọng.

~~~swift
import Foundation
import CoreGraphics

func createPosters(
    sourceURLs: [URL],
    maxEdge: Int
) throws {
    for url in sourceURLs {
        try autoreleasepool {
            let thumbnail = try makeSmallImage(
                at: url,
                maxEdgePixels: maxEdge
            )
            try savePosterFile(thumbnail, for: url)
        }
    }
}

func savePosterFile(
    _ image: CGImage,
    for url: URL
) throws {
    // File-backed export, đúng quota.
}
~~~

Autoreleasepool có thể giúp transient Objective-C objects được giải phóng giữa các lần lặp. Nhưng **nó không sửa retained reference leak**: nếu app giữ toàn bộ CGImages trong array/cache/closure, bộ nhớ vẫn tồn tại.

### 23.1. Không dùng autoreleasepool để quản lý Task async

Nếu tạo một Task bên trong autoreleasepool rồi callback mới giải mã sau đó, pool đã kết thúc trước khi task chạy. Ownership của async tasks, file URLs và buffers phải được quản lý độc lập.

## 24. CVPixelBuffer: native buffers có layout và lifetime riêng

AVCaptureVideoDataOutput và nhiều AVFoundation pipelines nhận CMSampleBuffer/CVPixelBuffer, không tự là UIImage.

- Đọc pixel format trước khi diễn giải planes.
- Sử dụng CVPixelBufferGetWidth/Height và CVPixelBufferGetBytesPerRow.
- Nếu truy cập CPU pixels, LockBaseAddress/UnlockBaseAddress phải có cặp.
- Với planar buffer, số planes/stride khác non-planar; không giả định luôn có ba planes.
- Không copy YUV→RGBA nếu có thể dùng texture/surface.
- Giới hạn số buffers đang giữ; tái sử dụng pool khi thích hợp.
- Không giữ CMSampleBuffer lâu khiến capture output chậm hoặc mất frame.

~~~swift
import CoreVideo

struct PixelBufferSummary {
    let width: Int
    let height: Int
    let format: OSType
    let planes: Int
}

func summarize(
    _ buffer: CVPixelBuffer
) -> PixelBufferSummary {
    PixelBufferSummary(
        width: CVPixelBufferGetWidth(buffer),
        height: CVPixelBufferGetHeight(buffer),
        format: CVPixelBufferGetPixelFormatType(buffer),
        planes: CVPixelBufferGetPlaneCount(buffer)
    )
}
~~~

Code chỉ đọc metadata, không copy pixels. Với packed buffer, plane count có thể là 0. Không suy bytesPerRow bằng width × bytesPerPixel một cách vô điều kiện.

### 24.1. CVPixelBufferPool cũng có giới hạn

Pool giúp tái sử dụng buffer nhưng vẫn giữ native allocations. Không tạo một pool mới cho mỗi frame size rồi giữ mãi các pool cũ. Giới hạn số buffers inflight, theo dõi bộ đệm được trả về pool và đóng xử lý khi màn hình rời đi.

## 25. AVFoundation: phát video khác tạo poster và export

**AVPlayer** dùng cho playback; không decode trọn video thành UIImage array.

**AVAssetImageGenerator** tạo thumbnail tại một hoặc nhiều thời điểm với maximumSize và rotation transform.

**AVAssetExportSession** hỗ trợ export/transcode theo preset trong phạm vi API.

**AVAssetReader/AVAssetWriter** dành cho pipeline video tự điều khiển với CMSampleBuffer, timestamps và bounded buffers.

Ví dụ tạo video poster bằng API synchronous; chỉ gọi trên worker/queue ngoài main thread:

~~~swift
import AVFoundation
import CoreGraphics

func videoPoster(
    fileURL: URL,
    second: Double
) throws -> CGImage {
    let asset = AVURLAsset(url: fileURL)
    let generator = AVAssetImageGenerator(asset: asset)
    generator.appliesPreferredTrackTransform = true
    generator.maximumSize = CGSize(
        width: 640,
        height: 640
    )
    let time = CMTime(
        seconds: second,
        preferredTimescale: 600
    )
    return try generator.copyCGImage(
        at: time,
        actualTime: nil
    )
}
~~~

**Lưu ý:**

- Có API asynchronous cho những hệ điều hành hỗ trợ; dùng cancellation và giới hạn concurrency thích hợp.
- actualTime có thể khác thời điểm yêu cầu do seek/keyframes; không hứa chính xác tuyệt đối.
- maximumSize giảm output, không chứng minh decoder không cần memory tạm.
- Có thể gặp video variable frame rate, HDR, rotation, codec không hỗ trợ hoặc iCloud asset chưa tải.
- Không tạo 200 video posters cùng lúc và giữ tất cả trong RAM; dùng file-backed disk cache.

## 26. iOS PhotosPicker/NSItemProvider: tránh loadTransferable Data cho video lớn

Ví dụ có nguy cơ tăng memory:

~~~swift
let bytes = try await selectedItem.loadTransferable(
    type: Data.self
)
// Nếu file video lớn, Data có thể giữ cả tệp.
~~~

Với video lớn, ưu tiên **file-backed Transferable representation** hoặc NSItemProvider.loadFileRepresentation. File URL do provider cấp có thể **chỉ hợp lệ trong completion handler**; cần copy vào app-private staging trước khi handler trả về hoặc sử dụng contract hỗ trợ ownership phù hợp.

~~~swift
import Foundation
import UniformTypeIdentifiers

func importMovieFile(
    provider: NSItemProvider,
    destination: URL,
    completion: @escaping (Result<URL, Error>) -> Void
) {
    guard provider.hasItemConformingToTypeIdentifier(
        UTType.movie.identifier
    ) else {
        completion(.failure(NSError(
            domain: "FieldReports.Media",
            code: 1
        )))
        return
    }

    provider.loadFileRepresentation(
        forTypeIdentifier: UTType.movie.identifier
    ) { tempURL, error in
        guard let tempURL else {
            completion(.failure(error ?? NSError(
                domain: "FieldReports.Media",
                code: 2
            )))
            return
        }

        do {
            // Sao chép trong scope của callback.
            try FileManager.default.copyItem(
                at: tempURL,
                to: destination
            )
            completion(.success(destination))
        } catch {
            completion(.failure(error))
        }
    }
}
~~~

**Không dùng nguyên ví dụ trong production** khi file có thể rất lớn: bổ sung quota, target temp filename ngẫu nhiên, bounded copy, file protection, cancellation, account scope, xử lý destination tồn tại và orphan cleanup. Đừng tạo một detached Task để copy sau khi provider completion kết thúc nếu URL tạm không còn hợp lệ.

### 26.1. Android tương đương

Với Android Photo Picker dùng ContentResolver.openInputStream/openFileDescriptor, không chuyển content URI thành File(path) và không readBytes() trên video hàng GB. Nếu quyền URI ngắn hạn, import vào staging trước khi rời flow.

## 27. Kiểm soát đồng thời và khả năng hủy

Ngay cả khi mỗi thumbnail decode chỉ 8 MiB, 12 tasks cùng chạy có thể cần gần 96 MiB pixels chưa tính intermediates. Với một full-res transform, peak có thể tăng vài trăm MiB.

Một policy **giả định để khởi đầu đo lường**:

| Workload | Concurrency thử nghiệm |
| --- | ---: |
| Thumbnail decoders | 2–3 |
| Full-resolution export | 1 |
| Video transcode | 1 |
| Camera analysis inflight | 1–3 frames |
| Video poster generation | 1–2 |
| Streaming upload | Theo bandwidth/quota và buffer cap |

Những số này cần tối ưu theo RAM/CPU/thermal/UX và loại input.

**Không tạo 60 async tasks rồi mới phát hiện quá nhiều:** dùng semaphore/queue bounded **trước** khi cấp phát decoder. Khi user cuộn nhanh, ưu tiên ảnh đang ở viewport, hủy hoặc giảm ưu tiên ảnh đã rời viewport.

### 27.1. Cancellation và cleanup theo trạng thái

| Trạng thái | Khi cancel |
| --- | --- |
| Chưa bắt đầu decode | Bỏ queue item |
| Đang đọc stream | Đóng stream/file descriptor, xóa file partial nếu an toàn |
| Đang decode | Dừng theo API khi được hỗ trợ, không giữ output không dùng |
| Đang filter | Release intermediate buffers/textures |
| CameraX ImageProxy đang xử lý | close đúng khi không còn consumer |
| CVPixelBuffer đang lock | unlock trong đường cleanup |
| Đang upload | Không tự xóa bản nháp; server outcome có thể chưa rõ |
| Đã local commit | Giữ đúng file/operation theo retention |

Cancellation không đảo transaction server đã commit và không thay thế checks owner/session generation.

## 28. Lifecycle và tài nguyên GPU/native

Một màn hình editor có thể giữ:

- Full-resolution bitmap;
- Thumbnails;
- GPU render targets;
- CIContext/Metal textures hoặc Android graphics surface;
- Video decoder;
- Completion closures/Tasks;
- Memory cache entries.

Khi rời màn hình, không đủ để chỉ xóa UI label. Phải giải phóng đúng owner: release ExoPlayer/AVPlayer khi không còn nhu cầu, bỏ references của Bitmap/CGImage, cancel editor job, evict heavy cache nếu cần và dừng GPU processing.

### 28.1. Hardware acceleration không có nghĩa miễn phí

Hardware decoding có thể giảm CPU copies nhưng vẫn giữ native/GPU buffers. Giới hạn textures, mipmaps và output sizes, tránh readback GPU→CPU mỗi frame nếu chỉ render. Một app có thể bị kill do graphics footprint dù Java heap không lớn.

### 28.2. HDR/wide gamut có thể cần 8 bytes/pixel

RGBA_F16 và một số color processing pipelines cần hơn 4 bytes/pixel. Không vội chuyển HDR sang 8-bit làm mất highlights nếu ảnh phục vụ chứng cứ; có thể giữ original và tạo derivative SDR cho thumbnail.

## 29. Android memory pressure và khả năng recovery

Android có các tín hiệu như ComponentCallbacks2.onTrimMemory (tùy API/lifecycle), low-RAM device indicators và profiling tools. Memory pressure callbacks giúp app giảm caches, nhưng **không bảo đảm** sẽ luôn có callback trước process kill.

~~~text
Memory pressure:
    pause speculative prefetch
    trim memory thumbnail cache
    release inactive video players / editor surfaces
    lower preview decode target nếu UX cho phép
    retain staged original file and durable outbox
~~~

Không xóa original draft chỉ để giải phóng RAM; xóa file là quyết định retention/disk khác.

### 29.1. Leak khác cache

Nếu một singleton/closure giữ Bitmap đã rời màn hình, evict LRU cache không đủ. Cần Memory Profiler/heap dump và native allocations để tìm reference giữ object. Không coi memory tăng tạm thời do caching là leak cho tới khi kiểm tra steady state và lặp lại thao tác.

## 30. iOS memory pressure, jetsam và Instruments

Trên iOS, hệ thống có thể kết thúc process do memory pressure (**jetsam**) mà không có Swift exception catchable. Xcode Instruments hỗ trợ:

- Allocations/Leaks;
- VM Tracker/memory footprint;
- Metal System Trace khi GPU ảnh hưởng lớn;
- Memory Graph để tìm reference cycles;
- Signposts để gắn peaks với decode/transform/upload;
- Termination diagnostics khi sản phẩm có dữ liệu phù hợp.

Memory warning có thể xảy ra trước khi bị kill, nhưng **không chắc chắn**. Ứng dụng phải recover từ staged files và local DB/outbox, không dựa vào việc có cơ hội lưu ở callback cuối.

### 30.1. ARC không tự dọn các reference cycles

View controller giữ image loader, loader giữ closure capture self, task giữ image outputs, hoặc CIContext giữ caches có thể kéo dài vòng đời. Dùng weak captures khi phù hợp, nhưng quan trọng hơn là xác định owner, cancel work và release resources đúng thời điểm.

### 30.2. Autoreleasepool không thay ownership

Pool giúp transient Objective-C allocations trong vòng lặp **đồng bộ**, nhưng không giải phóng objects còn strong references. Với Task async, pool của nơi spawn task kết thúc trước khi task hoàn thành; phải kiểm soát lifetime độc lập.

## 31. Quy trình chẩn đoán memory spike và leak

Một bài đo đáng tin cần phân biệt **peak tạm thời** với **memory còn bị giữ sau khi màn hình đóng**.

1. Mở app và ghi baseline footprint ở một màn hình không có media.
2. Vào gallery chứa 12 ảnh 48 MP, đo memory sau khi thumbnails xuất hiện.
3. Cuộn nhanh 20 vòng, ghi số decode jobs đang hoạt động và p95 frame time.
4. Mở editor, crop/rotate liên tục, ghi peak decoded bitmap/graphics memory.
5. Mở video 4K, đo codec/surface footprint và dropped frames.
6. Đóng editor/player, hủy các tác vụ không còn owner.
7. Đo steady state sau khi resources được release.
8. Lặp thao tác 20 lần; nếu baseline tăng mãi, tìm retained references.
9. Thử thiết bị RAM thấp và hoàn cảnh memory pressure.
10. Sửa từng yếu tố, chạy lại cùng media, thiết bị và điều kiện.

| Metric | Mục đích |
| --- | --- |
| peakProcessFootprintMiB | Memory peak của cả process |
| steadyStateAfterCloseMiB | Memory còn giữ sau khi đóng feature |
| sourcePixelCount | Rủi ro kích thước đầu vào |
| decodedWidth/decodedHeight | Kích thước output thực |
| thumbnailCacheBytes | Cache hiện tại |
| activeDecodeJobs | Concurrency |
| videoFramesInFlight | Frames chưa được trả |
| droppedFrames | Mức quá tải pipeline |
| p95DecodeMs | Thời gian decode |
| p95UIFrameMs | Jank |
| failedImportsByReason | Lỗi quota, format, permission |
| memoryPressureEvents | Tín hiệu hệ điều hành |

**Không ghi raw ảnh, EXIF GPS, tên tài khoản, token hay payload báo cáo trong log.** Dùng mã tình huống, số pixels và thời gian, theo privacy policy.

## 32. Android và iOS: cùng bài toán, API khác nhau

| Nhu cầu | Android | iOS |
| --- | --- | --- |
| Inspect dimensions | BitmapFactory inJustDecodeBounds / ImageDecoder header | CGImageSource properties |
| Decode thumbnail | inSampleSize / setTargetSize | CGImageSourceCreateThumbnailAtIndex |
| Camera frame | CameraX ImageProxy | CMSampleBuffer / CVPixelBuffer |
| Frame backpressure | ImageAnalysis strategy | AVCaptureVideoDataOutput queue/drop policy |
| Video player | Media3 ExoPlayer | AVPlayer |
| Video poster | Media frame retriever/decoder | AVAssetImageGenerator |
| CPU memory cache | LruCache hoặc image loader | NSCache hoặc image loader |
| Tracing/profiling | Android Memory Profiler, native/graphics | Instruments, VM Tracker, Metal |
| Low-memory handling | Memory trim, lifecycle, recovery | Pressure warning, jetsam recovery |
| Picker content | ContentResolver + content URI | Transferable/NSItemProvider/file URL |
| Upload file | File-backed networking/WorkManager | Background URLSession/file-backed |
| Offline persistence | Room/SQLite + private file | Core Data/SwiftData/SQLite + private file |

Một plugin Flutter/React Native/Kotlin Multiplatform có thể chia sẻ domain logic, nhưng **không xóa khác biệt native** về memory ownership, URL grants, codecs, GPU buffers và background restrictions. Test trên từng OS vẫn bắt buộc.

## 33. Offline-first: cache không phải nơi lưu bản nháp

Một attachment nên có metadata bền vững gồm: localAttachmentId, ownerAccountId, tenantId, reportId, stagedPrivateFileRef, verifiedMimeType, compressedByteCount, width/height, videoDuration/codec khi có, sourceKind, privacyPolicyVersion, localState, stableUploadOperationId và serverAttachmentId sau ACK.

**Các trạng thái riêng:** IMPORTING, LOCAL_SAVED, WAITING_FOR_NETWORK, UPLOADING, REMOTE_UNKNOWN, REJECTED và CONFIRMED.

Quy trình nhập:

1. Camera/Photo Picker cung cấp file hoặc URI.
2. Copy có quota vào file tạm trong app-private storage.
3. Kiểm tra magic bytes, dimensions, pixel count, metadata và format.
4. Lưu thumbnail derivative riêng nếu thực sự cần.
5. Trong local DB transaction, ghi attachment metadata cùng outbox operation có account/tenant/report scope.
6. Chỉ sau commit mới báo **Đã lưu trên thiết bị**.
7. Upload từ file với credential đúng owner; không decode full bitmap cho upload.
8. Server kiểm tra AuthN, tenant/resource AuthZ, file type/size và finalization.
9. Chỉ sau canonical server ACK mới báo **Đã đồng bộ**.
10. Khi response mất, giữ operation ID để reconcile; không sinh upload mới tùy tiện.

### 33.1. File rename và SQLite transaction không đồng nguyên tử

Giả sử file đã copy, rename thành attachment.media nhưng process bị kill **trước DB commit**. File mồ côi có thể tồn tại, vì filesystem và database không chia sẻ một transaction. Phải có staging journal/recovery scan/orphan cleanup theo ID, không tự xóa file đang được outbox hoặc editor tham chiếu.

### 33.2. Disk quota khác memory budget

Downsampling giải quyết RAM, không tự giảm dung lượng original trên disk. Cần quota theo account/report, retention, backup policy và thông báo khi thiếu storage. Không xóa bản nháp đã cam kết lưu local chỉ để giải phóng một memory cache.

## 34. Quyền riêng tư và phân vùng theo tài khoản

An dùng account A/tenant X, Bình dùng B/Y trên cùng thiết bị. Cache key không được chỉ gồm filename hoặc attachmentId; cần thêm owner/tenant, content revision, target dimensions và transformation policy.

Những điều phải bảo đảm:

- Callback decode đến muộn từ A không render trong UI B.
- Import context được capture khi người dùng bắt đầu thao tác, không lấy currentAccount khi callback về.
- Staged files và thumbnails gắn owner, có chính sách khóa/giữ/xóa khi logout.
- Outbox A không dùng access token B để upload.
- EXIF GPS, ảnh gốc, thumbnail và video không tự đi vào analytics/crash SDK.
- Backend chỉ chấp nhận media khi principal có quyền trên đúng report.

Khi thu hồi quyền camera/Photos, file đã được lưu cần xử lý theo retention policy, không tự xóa. Khi quyền backend bị thu hồi, server có thể trả 403 dù ảnh vẫn còn ở local và OS camera vẫn được cấp.

### 34.1. Original và derivative

Giữ original khi quy trình chứng cứ/kiểm toán thực sự cần. Nếu chỉ cần hình minh họa, có thể lưu derivative đã giảm kích thước theo chính sách sản phẩm. Việc strip GPS hoặc re-encode cần giữ orientation/chất lượng phù hợp, không âm thầm thay bằng ảnh giảm chất lượng không đáp ứng nghiệp vụ.

## 35. Cancellation, lifecycle và process death

Một số race condition thường gặp:

- Fragment bị recreate khi bitmap đang decode.
- SwiftUI View bị dismiss khi PhotosPicker đang tải iCloud.
- User đóng editor khi filter GPU chưa hoàn tất.
- Video player không được release khi rời màn hình.
- CameraX callback về sau khi coordinator đã hủy.
- User A logout, B login trước khi import callback của A đến.
- OS kill app sau file copy nhưng trước DB transaction.

Giải pháp: mỗi import/decode/upload task giữ **operation ID + owner account/tenant/report + session generation**, kiểm tra lại trước commit và render. Khi cancellation, đóng stream và giải phóng frame/codec buffers, nhưng **không** mặc định xóa file đã local committed hoặc đánh dấu server không nhận.

Hãy có recovery path khôi phục attachment từ staged file/DB sau process death. Dùng checksums/versioning khi cần đối chiếu file và metadata, không coi memory cache là nguồn chân lý.

## 36. Case study FieldReports: 12 ảnh 48 MP và một video 4K

### 36.1. Dữ kiện

- 12 ảnh 8.000 × 6.000, compressed JPEG giả định 5 MB/file.
- Một video 3.840 × 2.160 ở 60 fps.
- Gallery cần thumbnail 320 × 240.
- Editor cho crop, rotate, ghi chú.
- Báo cáo R-104 thuộc tài khoản An A/X, offline.
- User có thể đổi sang Bình B/Y giữa một decode/upload request.

### 36.2. Thiết kế lỗi

Gallery giải mã 12 originals thành Bitmap, editor giữ từng snapshot full-resolution để Undo, video player giải mã toàn bộ frames vào array, importer đọc cả tệp vào Data/ByteArray rồi Base64, upload worker lấy token global của tài khoản đang active và cache không phân vùng account.

### 36.3. Thiết kế cải tiến

~~~mermaid
sequenceDiagram
    actor U as An
    participant UI as Gallery/Editor
    participant REPO as Media Repository
    participant FILE as Private files
    participant DEC as Image/Video decoders
    participant DB as DB/Outbox
    participant API as Backend
    U->>UI: Mở gallery R-104
    UI->>REPO: List attachments A/X/R-104
    REPO-->>UI: Metadata
    UI->>DEC: Decode thumbnails 320x240 (bounded)
    DEC->>FILE: Source staged images
    DEC-->>UI: Small previews
    U->>UI: Chỉnh một ảnh
    UI->>DEC: Decode viewport/tiles
    DEC-->>UI: Editor preview
    U->>UI: Crop/rotate
    UI->>REPO: Save edit instructions
    REPO->>DB: Durable local transaction
    U->>UI: Phát video
    UI->>DEC: Open one player/surface
    Note over DEC: Backpressure và release frame
    DB->>API: Upload file-backed A/X khi có mạng
    API-->>DB: AuthZ + canonical ACK
~~~

### 36.4. Đo lường

| Chế độ | Payload pixels minh họa |
| --- | ---: |
| Một ảnh gốc 48 MP RGBA | 183,11 MiB |
| 12 ảnh gốc đồng thời | 2.197,3 MiB |
| Một thumbnail 320×240 | 0,293 MiB |
| 12 thumbnails | 3,52 MiB |
| Một frame video 4K RGBA | 31,64 MiB |
| 30 frames video 4K RGBA | 949,2 MiB |

Các số không bao gồm padding, cached Data, native decoder và GPU allocations.

### 36.5. Tiêu chí nghiệm thu

1. Gallery không giải mã 12 originals cùng lúc.
2. Thumbnail đủ độ phân giải UI, không lãng phí.
3. Editor dùng preview nhỏ/non-destructive instructions.
4. Codec/camera frames được trả đúng hạn.
5. Decode/transform queue có giới hạn.
6. Đóng màn hình không làm baseline tăng liên tục.
7. Staged file và outbox còn sau restart.
8. Media của A không hiện ở B.
9. Có chính sách EXIF GPS rõ.
10. Chỉ báo CONFIRMED sau server ACK.

## 37. Ma trận kiểm thử 52 tình huống

| Mã | Điều kiện kiểm thử | Kết quả kỳ vọng |
| --- | --- | --- |
| **MEM01** | JPEG nén 5 MB, ảnh 48 MP | Budget dựa trên pixels |
| **MEM02** | Bitmap 8.000 × 6.000 RGBA | ~183,11 MiB |
| **MEM03** | Bitmap 48 MP RGBA_F16 | ~366,2 MiB |
| **MEM04** | Thumbnail 320 × 240 RGBA | ~0,293 MiB |
| **MEM05** | Gallery 12 ảnh 48 MP | Không decode 12 originals |
| **MEM06** | Compressed file nhỏ, header pixel cực lớn | Reject trước full decode |
| **MEM07** | Width × height vượt Int | Long/Int64 arithmetic |
| **MEM08** | JPEG truncated/corrupt | Decode failure an toàn |
| **MEM09** | Provider MIME sai | Kiểm tra signature/decoder |
| **MEM10** | BitmapFactory bounds-only | Không cấp full bitmap |
| **MEM11** | BitmapFactory decode stream lần hai | Open stream mới đúng |
| **MEM12** | ImageDecoder target size | Output gần kích thước yêu cầu |
| **MEM13** | RGB_565 khi cần alpha/màu chính xác | Không hạ chất lượng tùy tiện |
| **MEM14** | Hardware Bitmap cần CPU editing | Chọn allocator phù hợp |
| **MEM15** | Cache 100 originals | Byte-based eviction |
| **MEM16** | Cache key thiếu tenant | Không rò ảnh cross-tenant |
| **MEM17** | Cuộn gallery nhanh | Hủy/bỏ stale requests |
| **MEM18** | 50 jobs decode cùng lúc | Bound concurrency |
| **MEM19** | CameraX quên ImageProxy.close | Phát hiện stall |
| **MEM20** | Y plane rowStride khác width | Đọc đúng stride |
| **MEM21** | Analyzer 80 ms ở 30 fps | Backpressure/drop policy |
| **MEM22** | ImageCapture đã lưu file | Không decode original để upload |
| **MEM23** | EXIF rotate đã được decoder áp | Không double rotate |
| **MEM24** | Editor có 10 bản Undo full size | Thay bằng edit instructions |
| **MEM25** | Viewer zoom 48 MP | Region/tile khi phù hợp |
| **MEM26** | Frame 4K RGBA | ~31,64 MiB |
| **MEM27** | Frame 4K YUV420 | ~11,87 MiB trước stride |
| **MEM28** | 30 frames 4K RGBA bị giữ | Không unbounded queue |
| **MEM29** | 30 video list rows | Không tạo 30 ExoPlayers |
| **MEM30** | Đóng video player | Release decoder/surface |
| **MEM31** | MediaCodec output buffer không trả | Không stall |
| **MEM32** | MediaCodec YUV format khác | Không memcpy sai |
| **MEM33** | Swift Data(contentsOf:) video lớn | Dùng file-backed |
| **MEM34** | UIImage(data:) rồi resize full 48 MP | ImageIO thumbnail |
| **MEM35** | ImageIO source corrupt | Fail an toàn |
| **MEM36** | Thumbnail maximumPixelSize | Decode reduced output |
| **MEM37** | EXIF orientation iOS | Ảnh xoay đúng một lần |
| **MEM38** | Autoreleasepool nhưng array giữ CGImages | Nhận diện retained refs |
| **MEM39** | CVPixelBuffer lock không unlock | Resource management test fail |
| **MEM40** | Plane count/stride khác giả định | Decode plane đúng |
| **MEM41** | 100 video poster jobs | Có concurrency/cache cap |
| **MEM42** | NSItemProvider temporary URL | Copy trong thời hạn hợp lệ |
| **MEM43** | content URI Android không có path thật | Dùng ContentResolver |
| **MEM44** | iCloud item unavailable offline | Báo/fallback rõ |
| **MEM45** | Cancel giữa streaming copy | Close + xóa partial |
| **MEM46** | Disk full giữa staging | Không false local save |
| **MEM47** | Process death trước DB commit | Orphan recovery |
| **MEM48** | Android memory trim | Giảm cache, giữ draft |
| **MEM49** | iOS jetsam không có warning | Recover local files |
| **MEM50** | GPU filters/HDR | Đo native/graphics footprint |
| **MEM51** | An logout/Bình login giữa decode | Không render/commit sai account |
| **MEM52** | Upload bytes 100% chưa có ACK | Không báo CONFIRMED |

### 37.1. Cách tổ chức

**Unit tests:** Công thức size, sample size, pixel cap, cache key, queue bound, state transitions.

**Integration tests:** URI/NSItemProvider import, local file staging, metadata/DB/outbox và thumbnail generation.

**Device tests:** Máy RAM thấp, Android nhiều OEM, iPhone/iPad, 48 MP, 4K/HDR, app foreground/background và pressure.

**Fault injection:** Corrupt header, disk full, cancel, process kill, codec error, cloud unavailable, late callbacks.

**Privacy tests:** EXIF GPS, account isolation, log leakage, backend AuthZ.

Không dùng kết quả giả lập để khẳng định mọi codec/device model có cùng memory behavior.

## 38. Bài tập thực hành

### 38.1. Đề bài

Bạn phụ trách Gallery và Editor của FieldReports. Một report có 12 JPEG 8.000 × 6.000, trung bình file nén 5 MB, một video 4K 60 fps, thumbnail 320 × 240, crop/rotate/annotate, upload khi có mạng. User An A/X có thể logout khi việc decode/upload còn chạy; Bình B/Y đăng nhập ngay sau đó.

Thiết kế cũ giữ 12 bitmaps full-resolution trong danh sách, giữ mọi phiên bản Undo bằng bản sao pixels, decode toàn bộ video vào array, upload qua Base64 JSON, chỉ lưu bitmap trong RAM và dùng token tài khoản hiện hành khi worker chạy.

### 38.2. Nhiệm vụ

1. Tính decoded MiB cho 4.032×3.024 RGBA, 8.000×6.000 RGBA và RGBA_F16.
2. Tính 12 thumbnails và so sánh với 12 original bitmaps.
3. Giải thích tại sao file JPEG 5 MB không đại diện memory footprint.
4. Vẽ pipeline camera/picker → private staged file → thumbnail/editor → outbox/upload.
5. Viết Kotlin dùng BitmapFactory bounds mode, sampling và Long pixel count.
6. So sánh ImageDecoder với BitmapFactory.
7. Thiết kế byte-budget LruCache có account-scoped key.
8. Giải thích ImageProxy.close và CameraX backpressure.
9. Tính một frame video 4K RGBA/YUV420 và queue 30 frames.
10. Thiết kế Media3 player lifecycle và video thumbnail generation.
11. Viết Swift ImageIO thumbnail từ file URL, maximumPixelSize.
12. So sánh UIImage, CGImage, CIImage, CVPixelBuffer và Data.
13. Giải thích autoreleasepool không sửa retained reference leak.
14. Thiết kế AVAssetImageGenerator poster.
15. Đề xuất file-backed NSItemProvider/PhotosPicker import.
16. Giới hạn decode/transform concurrency và cancellation.
17. Đề xuất phản ứng Android memory trim, iOS jetsam.
18. Xử lý account switch khi callback về trễ.
19. Phân biệt LOCAL_SAVED, UPLOADING, REMOTE_UNKNOWN, CONFIRMED.
20. Chọn ít nhất **25 ca MEM01–MEM52**, có low RAM, corrupt media, video và process death.
21. Đề xuất release gates theo peak, retained footprint, p95 latency và data privacy.

### 38.3. Tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự giải</summary>

**48 MP:** 192.000.000 bytes ≈ 183,11 MiB RGBA. Ba copies khoảng 549,3 MiB trước overhead.

**Thumbnail:** 320×240×4 = 307.200 bytes ≈ 0,293 MiB; 12 thumbnails ≈ 3,52 MiB.

**Video:** 4K RGBA frame ≈ 31,64 MiB; 30 frames ≈ 949 MiB. Không decode mọi frame trước khi phát.

**Android:** inJustDecodeBounds + inSampleSize, ImageDecoder target size, ImageProxy.close, LRU theo bytes, Media3 release.

**iOS:** Image I/O thumbnail, file-backed import, CVPixelBuffer ownership, AVAssetImageGenerator. Autoreleasepool giúp transient objects, không sửa reference leak.

**Offline:** File/DB/outbox bền vững theo owner; cache có thể bị evict; server ACK độc lập với upload bytes.

</details>

## 39. Checklist triển khai và phát hành

- [ ] Có input bytes cap và decoded pixel count cap.
- [ ] Đọc header/dimensions trước khi full decode.
- [ ] Tính budget bằng bytes/pixel và số bản sao.
- [ ] Có giới hạn dimensions, frames, total duration theo media type.
- [ ] Decode thumbnail theo viewport và device scale.
- [ ] Gallery không giải mã originals đồng thời.
- [ ] Editor không giữ Undo bằng full-res bitmaps.
- [ ] Viewer zoom ảnh rất lớn có tile/region strategy nếu cần.
- [ ] Concurrency cap được áp dụng trước decoder allocation.
- [ ] Image caches giới hạn theo bytes, không theo count.
- [ ] Cache key có account/tenant, revision, size/transform.
- [ ] Stale requests không render vào item/màn hình mới.
- [ ] BitmapFactory bounds-only và sampling đúng.
- [ ] ImageDecoder target size/allocator theo use case.
- [ ] Không recycle bitmap còn UI đang dùng.
- [ ] CameraX analyzer luôn close ImageProxy.
- [ ] Có backpressure/drop policy cho video/camera.
- [ ] Media3 player/Surface/codec release đúng lifecycle.
- [ ] MediaCodec output buffers được trả đúng.
- [ ] iOS ImageIO tạo thumbnail từ URL, không original resize.
- [ ] iOS CVPixelBuffer lock/unlock và pool lifetime đúng.
- [ ] iOS autoreleasepool chỉ là phụ trợ, không thay ownership.
- [ ] NSItemProvider temp URL được copy trước khi hết hiệu lực.
- [ ] Video poster generation có maximum size và concurrency cap.
- [ ] GPU/native memory được đo riêng với Java/Swift heap.
- [ ] HDR/wide color có budget và quality policy.
- [ ] EXIF orientation/GPS xử lý đúng.
- [ ] Không Base64 toàn ảnh/video lớn khi có file-backed upload.
- [ ] Local staged files + DB/outbox recover sau process death.
- [ ] Cache không bị coi là dữ liệu bền vững.
- [ ] Có disk quota, partial-file cleanup, orphan recovery.
- [ ] Không xóa local draft khi chỉ bị cancel upload.
- [ ] Server AuthN/AuthZ và file validation hoạt động độc lập.
- [ ] Không false CONFIRMED khi mới upload xong bytes.
- [ ] Account switch không gây rò thumbnail/media.
- [ ] Không log raw image, EXIF GPS, token hoặc report payload.
- [ ] Đã đo peak, steady-state, p95 decode và UI frame times.
- [ ] Memory pressure giảm cache, không xóa bản nháp hợp lệ.
- [ ] Có test máy RAM thấp với 12×48 MP và video 4K.
- [ ] Có test corrupt media, disk full, app kill, iCloud offline.
- [ ] Có test accessibility và lỗi được truyền đạt rõ.
- [ ] Release gate chặn unbounded queue, leak, false ACK, cross-account leak.

## 40. Tài liệu tham khảo

Đối chiếu API theo phiên bản Android, CameraX/Media3, iOS và thiết bị thực tế.

1. [Android — Loading large bitmaps](https://developer.android.com/topic/performance/graphics/load-bitmap).
2. [Android — Managing Bitmap Memory](https://developer.android.com/topic/performance/graphics/manage-memory).
3. [Android — BitmapFactory.Options](https://developer.android.com/reference/android/graphics/BitmapFactory.Options).
4. [Android — ImageDecoder](https://developer.android.com/reference/android/graphics/ImageDecoder).
5. [Android — Bitmap](https://developer.android.com/reference/android/graphics/Bitmap).
6. [Android — LruCache](https://developer.android.com/reference/android/util/LruCache).
7. [Android — CameraX ImageAnalysis](https://developer.android.com/media/camera/camerax/analyze).
8. [Android — CameraX ImageCapture](https://developer.android.com/media/camera/camerax/take-photo).
9. [Android — ImageProxy](https://developer.android.com/reference/androidx/camera/core/ImageProxy).
10. [Android — Media3 ExoPlayer](https://developer.android.com/media/media3/exoplayer).
11. [Android — MediaCodec](https://developer.android.com/reference/android/media/MediaCodec).
12. [Android — MediaExtractor](https://developer.android.com/reference/android/media/MediaExtractor).
13. [Android — MediaMuxer](https://developer.android.com/reference/android/media/MediaMuxer).
14. [Android — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker).
15. [Android — Memory management](https://developer.android.com/topic/performance/memory).
16. [Android — Memory Profiler](https://developer.android.com/studio/profile/memory-profiler).
17. [Android — ExifInterface](https://developer.android.com/reference/androidx/exifinterface/media/ExifInterface).
18. [Android — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
19. [Apple — Image I/O](https://developer.apple.com/documentation/imageio).
20. [Apple — CGImageSource](https://developer.apple.com/documentation/imageio/cgimagesource).
21. [Apple — CGImageSourceCreateThumbnailAtIndex](https://developer.apple.com/documentation/imageio/1465271-cgimagesourcecreatethumbnailatindex).
22. [Apple — UIImage](https://developer.apple.com/documentation/uikit/uiimage).
23. [Apple — Core Image](https://developer.apple.com/documentation/coreimage).
24. [Apple — CVPixelBuffer](https://developer.apple.com/documentation/corevideo/cvpixelbuffer).
25. [Apple — CVPixelBufferPool](https://developer.apple.com/documentation/corevideo/cvpixelbufferpool).
26. [Apple — AVFoundation](https://developer.apple.com/documentation/avfoundation).
27. [Apple — AVAssetImageGenerator](https://developer.apple.com/documentation/avfoundation/avassetimagegenerator).
28. [Apple — AVAssetReader](https://developer.apple.com/documentation/avfoundation/avassetreader).
29. [Apple — AVAssetWriter](https://developer.apple.com/documentation/avfoundation/avassetwriter).
30. [Apple — AVPlayer](https://developer.apple.com/documentation/avfoundation/avplayer).
31. [Apple — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
32. [Apple — NSItemProvider](https://developer.apple.com/documentation/foundation/nsitemprovider).
33. [Apple — Instruments](https://developer.apple.com/tutorials/instruments).
34. [Apple — Reducing your app's memory use](https://developer.apple.com/documentation/xcode/reducing-your-app-s-memory-use).
35. [Apple — Memory pressure](https://developer.apple.com/documentation/xcode/understanding-the-impact-of-memory-pressure).
36. [Apple — Metal](https://developer.apple.com/documentation/metal).
37. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
38. [OWASP MASTG](https://mas.owasp.org/MASTG/).

## 41. Những bất biến cần giữ

**I1.** Bounded bytes và pixel count trước khi giải mã input không tin cậy.

**I2.** Downsample đúng target size; không mở original chỉ để hiển thị thumbnail.

**I3.** Bounded concurrency/frame queues; không có unbounded producer-consumer pipeline.

**I4.** Tài nguyên CameraX, MediaCodec, CVPixelBuffer, streams và GPU surfaces có owner/cleanup.

**I5.** Memory cache không là nguồn lưu offline draft bền vững.

**I6.** Không có cross-account render/upload sau session switch.

**I7.** Không báo server đã đồng bộ khi chưa có canonical ACK.

**I8.** EXIF GPS và media raw tuân thủ chính sách riêng tư.

**I9.** Release decision dựa trên peak process footprint thực tế, không chỉ heap.

**I10.** Process kill không làm mất dữ liệu đã được app xác nhận local-saved.

## 42. Kết luận

**Ảnh hoặc video độ phân giải cao không nhất thiết phải tồn tại toàn bộ trong RAM.** Hãy giữ original trong file private, đọc metadata và giới hạn pixels, decode thumbnail đúng kích thước, giảm copies khi crop/filter, giới hạn decoder tasks và frame queues, giải phóng native/graphics buffers đúng vòng đời và đo peak footprint trên thiết bị thực. Tách riêng **hiển thị**, **chỉnh sửa**, **lưu ngoại tuyến** và **đồng bộ** để FieldReports vẫn an toàn, không mất bản nháp và không lộ media giữa tài khoản.

