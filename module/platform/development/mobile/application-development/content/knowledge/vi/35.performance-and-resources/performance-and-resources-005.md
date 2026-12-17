# Quản lý bộ nhớ ảnh, cache và vòng đời tài nguyên

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dung lượng tệp ảnh đã nén**, **bộ nhớ bitmap sau giải mã**, **bản sao phục vụ biến đổi**, **GPU texture** và **cache trên đĩa**; ước lượng dung lượng bằng kích thước pixel và bytes/pixel.
2. Giải thích vì sao ảnh JPEG/HEIF vài MB có thể chiếm hàng chục MB RAM sau giải mã, và vì sao nhiều ảnh nhỏ trong danh sách cũng có thể gây giật/thiếu bộ nhớ.
3. Chọn **kích thước giải mã theo kích thước hiển thị tính bằng pixel** (đã xét mật độ màn hình), giữ tỷ lệ, orientation và chất lượng mà không giải mã ảnh nguồn đầy đủ khi không cần.
4. Dùng **BitmapFactory/ImageDecoder** ở Android cho các tình huống hợp lý, đồng thời ưu tiên image-loading library có cache/cancellation/lifecycle phù hợp như **Coil** hoặc **Glide** trong giao diện thực tế.
5. Sử dụng **ImageIO/CGImageSource thumbnail downsampling** trên iOS, phân biệt `UIImage`, `CGImage`, `Image` của SwiftUI, và triển khai cache bằng `NSCache` khi cần.
6. Thiết kế cache nhiều tầng: **HTTP/encoded disk cache → decoded memory cache → GPU/hiển thị**, lựa chọn eviction, TTL, cache key và chính sách invalidation phù hợp.
7. Tránh **cache sai account/tenant**, lưu ảnh riêng tư vượt retention hoặc dùng raw signed URL/token trong cache key/log; hiểu lựa chọn thư mục cache và backup policy.
8. Gắn việc tải/giải mã ảnh với **vòng đời Activity/Fragment/Compose, SwiftUI view/UIKit cell, scene và tác vụ bất đồng bộ**; hủy công việc không còn cần nhưng không vô tình xóa dữ liệu cần cho tác vụ bền.
9. Phân biệt **memory leak**, **bộ nhớ được giữ bởi cache có chủ ý**, **tăng peak do decode/transform**, **sự kiện memory pressure** và **process termination/OOM**.
10. Sử dụng Android Studio Memory Profiler/Heap Dump và Apple Instruments (Allocations/Leaks/VM Tracker) để đo allocation, retained objects, bộ nhớ hình ảnh và dấu hiệu rò rỉ.
11. Đo **thời gian giải mã, tỷ lệ cache hit/miss, mức sử dụng RAM/đĩa, độ mượt cuộn và độ trễ hiển thị ảnh**; biết giới hạn của benchmark trên emulator/simulator.
12. Thiết kế **prefetch, cancellation, backpressure và giới hạn tác vụ song song** để tránh kéo hàng chục ảnh gốc vào RAM khi lướt danh sách.
13. Xử lý ảnh từ **Photo Picker, camera, Content URI/Photos, file ngoại tuyến, thumbnail video** mà không giả quyền truy cập hoặc vòng đời file tồn tại vô hạn.
14. Xây test double, unit tests, integration/device tests và ma trận kiểm thử cho **chuyển account, scroll nhanh, ảnh cực lớn, cache pressure, app background/foreground và offline**.
15. Hoàn thành một tình huống tổng hợp có số liệu cụ thể, lập **memory/cache budget**, giải thích từng nguồn RAM và đưa ra thay đổi kiểm chứng được bằng profiling.

Bài thuộc chương **Hiệu năng và tài nguyên** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc công nghệ đa nền tảng. Trọng tâm của bài là **quản lý ảnh đúng kích thước, dùng cache đúng trách nhiệm, và giải phóng tham chiếu/tác vụ theo vòng đời** — không phải học cách gọi garbage collector hoặc “xóa sạch cache” mỗi khi thấy RAM tăng.

**Nguyên tắc xuyên suốt:** *Ảnh phải được giải mã đủ cho mục đích hiển thị, không phải theo kích thước tệp tải về; cache được phép giữ dữ liệu để tăng tốc, nhưng phải có ngân sách, quyền sở hữu và chính sách thu hồi. Vòng đời UI và vòng đời tác vụ đồng bộ bền vững là hai thứ khác nhau.*

## 1. Tình huống xuyên suốt: ảnh biên bản trong ứng dụng offline-first

Ứng dụng giả định **FieldInspection Mobile** hiển thị danh sách các biên bản kỹ thuật với ảnh hiện trường. Người dùng kéo danh sách, mở một biên bản để xem ảnh lớn, chụp thêm ảnh, làm việc khi mất mạng, rồi gửi ảnh và biểu mẫu sau khi có kết nối. Ứng dụng có bản **Android (Kotlin, Compose/Views, Room/WorkManager)** và **iOS (SwiftUI/UIKit, ImageIO, background URLSession hoặc tác vụ phù hợp)**.

### 1.1. Dữ liệu thử nghiệm (toàn bộ là synthetic)

| Thành phần | Giá trị giả định | Ý nghĩa |
| --- | --- | --- |
| Test run | `run-image-042` | Mỗi CI run thực tế có namespace riêng. |
| Tài khoản | `INSPECTOR-A`, tenant `TENANT-NORTH` | Chỉ đọc ảnh có quyền trong account scope. |
| Biên bản | `INSP-204`, `DRAFT`, revision 7 | Màn chi tiết có ảnh đã đính kèm. |
| Danh sách | 120 biên bản, 25 thumbnail trong phạm vi cache/viewport thử nghiệm | Không tải 120 ảnh gốc đồng thời. |
| Kích thước ảnh gốc | 4032 × 3024 pixel, 4 kênh giả định 8 bit | Một ảnh cỡ gần 12,2 megapixel. |
| Tệp ảnh đã nén | Giả sử JPEG 2,4 MiB | **Chỉ là ví dụ**; kích thước tệp tùy nội dung/chất lượng. |
| Thumbnail UI | 160 × 120 pixel thực (để tính), tùy layout thực tế | Kích thước giải mã phải xét pixel density. |
| Preview | 1008 × 756 pixel | Có thể dùng ảnh downsampled thay ảnh nguồn. |
| Mạng ban đầu | `OFFLINE` | Đọc cache/file local nếu được phép. |
| Backend sau gửi | Operation `OP-UPLOAD-204-1` | Tác vụ upload độc lập với view hiển thị. |
| Thời gian kiểm thử | `2026-12-10T09:00:00Z` | Fake clock cho TTL và test logs; không phải benchmark latency. |

**Giả định kỹ thuật:** các phép tính dưới đây dùng **4 bytes/pixel** cho một raster RGBA/ARGB 8 bit đơn giản, không tính row alignment, GPU mipmaps, decoder scratch buffers hay overhead object. Trên thiết bị thật, định dạng và allocator có thể khác, nên đây là **ước lượng cơ sở**, không phải số RAM cam kết.

### 1.2. Hai trạng thái người dùng dễ bị nhầm

1. **Danh sách/preview:** cần thumbnail sắc nét đủ nhìn ở kích thước đích; không cần giữ 12 MP cho từng row.
2. **Gửi ảnh lên backend:** đôi khi cần **tệp gốc hoặc bản được xử lý theo chính sách sản phẩm**, nhưng upload phải đọc/stream từ file có quản lý vòng đời, không lấy `Bitmap/UIImage` đang nằm trong view rồi giả dữ liệu đó sẽ còn khi app tắt.

**Câu hỏi gỡ lỗi:** nếu người dùng lướt 25 ảnh và app tăng RAM 200 MiB, có phải “leak” không? Chưa thể kết luận. Có thể ứng dụng giữ **25 bitmap ảnh gốc**, đang decode song song, cache không có giới hạn hoặc thực sự rò `Activity/UIViewController`. Phải đo **retained references, allocations, memory cache policy và peak** mới xác định nguyên nhân.

### 1.3. Ranh giới kiến trúc

~~~mermaid
flowchart TD
    U["List / Detail UI"] --> L["Lifecycle-aware image loader"]
    L --> MEM["Decoded memory cache"]
    L --> SRC["Image source resolver"]
    SRC --> DISK["Encoded disk / HTTP cache"]
    SRC --> FILE["Local original file / content URI"]
    SRC --> NET["Authenticated image endpoint"]
    L --> DEC["Downsample + orientation + decode"]
    DEC --> MEM
    MEM --> GPU["Rendered bitmap / GPU resources"]
    FILE --> OUT["Durable upload outbox"]
    OUT --> WORK["WorkManager / iOS background transfer"]
    WORK --> SERVER["Backend + authorization"]
    U -. "View disappears: cancel UI request" .-> L
    U -. "Does NOT delete durable upload" .-> OUT
~~~

Sơ đồ tách **ảnh để xem**, **file nguồn**, **cache tùy biến** và **upload nền bền vững**. Nếu view biến mất, image request cho view có thể được hủy; operation upload đã stage trong outbox phải được quản lý theo nghiệp vụ riêng.

## 2. Ba loại kích thước ảnh: file, raster và GPU

### 2.1. File JPEG 2,4 MiB không có nghĩa giải mã chỉ tốn 2,4 MiB

Ảnh raster thường cần số byte gần:

\[
\text{Decoded bytes} \approx \text{width(px)} \times \text{height(px)} \times \text{bytes per pixel}.
\]

Với 4032 × 3024:

\[
4032 \times 3024 = 12\,192\,768\ \text{pixels}.
\]

\[
12\,192\,768 \times 4 = 48\,771\,072\ \text{bytes}
\approx 46.51\ \text{MiB}.
\]

Một tệp JPEG giả định **2,4 MiB** có thể trở thành raster khoảng **46,51 MiB**; hệ số mở rộng khoảng **19,4 lần**, **chưa cộng** dữ liệu tạm, texture, ảnh sau transform, metadata, cache hoặc row alignment. PNG/HEIF/WebP/AVIF cũng là **định dạng mã hóa** và có dung lượng nén khác nhau; không dùng kích thước download để suy thẳng RAM.

### 2.2. Ảnh preview/thumbnails có kích thước bộ nhớ khác hẳn

| Kích thước giải mã | Pixels | Raster 4 B/px | Ước lượng MiB |
| --- | ---: | ---: | ---: |
| 4032 × 3024 (gốc) | 12.192.768 | 48.771.072 B | **46,51 MiB** |
| 2016 × 1512 (1/2 mỗi chiều) | 3.048.192 | 12.192.768 B | **11,63 MiB** |
| 1008 × 756 (1/4 mỗi chiều) | 762.048 | 3.048.192 B | **2,91 MiB** |
| 160 × 120 (thumbnail) | 19.200 | 76.800 B | **0,073 MiB** |
| 320 × 240 (thumbnail lớn) | 76.800 | 307.200 B | **0,293 MiB** |

Giải mã **25 ảnh gốc** cùng lúc có tổng raster lý thuyết gần **1.162,7 MiB**; **25 thumbnails 160 × 120** chỉ gần **1,83 MiB** trước overhead. Điều này giải thích vì sao **giảm kích thước trước khi decode** có tác động lớn hơn việc nén JPEG thêm vài phần trăm cho màn hình danh sách.

### 2.3. dp/pt không phải pixels

Android giao diện thường khai báo kích thước bằng **dp**, iOS bằng **points (pt)**. Decode target nên dựa kích thước pixel thiết bị và quy tắc scaling:

~~~text
Android example:
  row width = 160 dp
  density = 3 px/dp
  target decoded width ~= 480 px

iOS example:
  row width = 160 pt
  display scale = 3 px/pt
  target decoded width ~= 480 px
~~~

**160 dp/pt không tự đồng nghĩa 160 px.** Nếu tính 160 × 120 pixel trên thiết bị scale 3 nhưng hiển thị trong vùng 160 × 120 dp/pt, thumbnail có thể mờ. Ví dụ mục 1 chỉ dùng 160 × 120 **pixel thực** để tính dễ hiểu; trong sản phẩm, phải đo target sau layout/density rồi chọn sample/thumbnail tương ứng.

### 2.4. Aspect ratio, crop và orientation

Ảnh 4032 × 3024 có tỷ lệ **4:3**. Một view hình vuông có thể dùng `CenterCrop/ContentScale.Crop`; hệ thống sẽ cắt bớt ảnh **sau khi đã decode** hoặc ở pipeline thumbnail phù hợp. Đừng ép decoder tạo một ảnh 4032 × 4032 chỉ vì UI là hình vuông.

Camera thường có **EXIF orientation**: chiều nhìn đúng không nhất thiết trùng với chiều pixel gốc. Android/iOS có APIs/pipeline hỗ trợ xoay khi decode/thumbnail; kiểm ảnh xoay 90°, front-camera mirrored và metadata để tránh tạo một bản bitmap full-size chỉ nhằm rotate. Khi dùng transformations, cân nhắc **peak memory của cả ảnh trước và sau transform**.

### 2.5. Tối đa không phải trung bình

Với 120 ảnh trong danh sách, user không xem cả 120 cùng lúc nhưng **prefetch + network retries + memory cache + detail viewer** có thể giữ nhiều bitmap. Một thao tác detail có thể tạm chứa:

~~~text
Decoded original 12 MP           ~= 46.51 MiB
Rotated/copied intermediate      ~= 46.51 MiB
GPU copy / render surface        = variable
Thumbnail cache and list cells   = additional
Network/decoder scratch buffers  = additional
~~~

Vì thế cải thiện **peak usage** và số decode đồng thời quan trọng không kém cache tổng. Đo baseline/peak trên thiết bị thật; đừng chỉ nhìn biểu đồ trung bình một giây.

## 3. Bốn lớp dữ liệu ảnh và tuổi thọ khác nhau

### 3.1. Lớp 1 — Tệp nguồn/nguồn mạng

Ảnh có thể đến từ `content:// URI` qua Android Photo Picker/Storage Access Framework, `file:// URL` trong app sandbox, Photos framework, hoặc HTTP endpoint đã xác thực. **Nguồn** có thể là file cần giữ để upload, nhưng **quyền truy cập** và **thời hạn URL** không phải bất biến.

- `Content URI` có thể gắn quyền đọc tạm hoặc cần quyền kéo dài theo API/provider hỗ trợ.
- Photo Picker iOS có thể trả file tạm/transferable mà app cần sao chép hợp lệ nếu upload phải sống qua restart.
- Signed HTTP URL có thể hết hạn; cache key không nên lưu nguyên token của URL vào log.
- HTTP response headers/ETag và chính sách quyền truy cập ảnh cần được tôn trọng khi cache.

### 3.2. Lớp 2 — Encoded memory/disk cache

Ở lớp này lưu **bytes tệp mã hóa** (JPEG/HEIF/WebP...) để tránh tải mạng lại. Bộ nhớ lưu trữ có thể nhỏ hơn raster, nhưng không miễn phí: dung lượng đĩa, đọc/ghi, encryption, expiry và quyền riêng tư vẫn quan trọng. Disk cache có thể bị OS xóa bất cứ lúc nào (nếu nằm trong thư mục cache), nên **không thể là bản duy nhất** của dữ liệu upload chưa hoàn tất.

### 3.3. Lớp 3 — Decoded memory cache

Decoded cache giữ bitmap/image đã giải mã để hiện nhanh. Nó tiêu RAM tương ứng pixel, có thể gồm các biến thể theo kích thước, crop, màu sắc hoặc transformation. Dùng **LRU/NSCache/image-loader memory policy** với ngân sách và key rõ.

Một ảnh nguồn có thể có:

- Variant 480 × 360 cho list.
- Variant 1008 × 756 cho detail.
- Variant được làm mờ/blur cho một UI khác.

Nếu dùng key chỉ bằng URL và bỏ qua biến thể, ảnh list có thể bị dùng nhầm vào detail gây mờ, hoặc ảnh gốc 12 MP có thể bị giữ trong list vì “cache hit”.

### 3.4. Lớp 4 — Surface/texture và tài nguyên render

Android graphics/Compose và iOS Core Animation/Metal có thể giữ tài nguyên ảnh trên GPU hoặc render surfaces **ngoài các object heap dễ nhìn thấy**. Một biểu đồ Java/Kotlin heap thấp không chứng minh tổng bộ nhớ process thấp; tương tự một `UIImage` nhỏ về object metadata có thể trỏ đến nhiều MB pixel.

Không tự khẳng định GPU texture luôn là bản sao 1:1 của decoded bitmap: tùy allocator, hardware bitmap, rendering pipeline, compression và driver. Dùng profiler về native/graphics memory và device measurements để hiểu thực trạng.

### 3.5. Đừng cộng trừ mọi layer như thể cùng sở hữu một buffer

Image loaders/OS có thể chia sẻ bitmap, trì hoãn decode hoặc chuyển allocator. Do đó bài toán `encoded + decoded + GPU` là một **mô hình phát hiện nguồn tăng memory**, không phải công thức chính xác cho mọi phiên bản Android/iOS. Dùng model để đưa ra giả thuyết, **profiler để xác nhận**.

## 4. Cache là một hợp đồng: key, lifetime, eviction, scope

### 4.1. Năm quyết định trước khi bật cache

1. **Lưu gì?** Bytes đã mã hóa, bitmap được downsample, biến thể blur/crop hay metadata?
2. **Định danh bằng gì?** Stable asset/version + requested target size + transformation + account/authorization scope khi cần.
3. **Giữ bao lâu?** LRU theo ngân sách bộ nhớ, TTL/disk retention và purge ở logout theo policy.
4. **Ai được đọc?** Tenant/account/session khác nhau có bị chia sẻ ảnh không?
5. **Khi nào phải invalid?** File được cập nhật, ETag đổi, ảnh bị revoke/xóa, user logout, quyền truy cập bị thu hồi.

Cache không được phép quyết định **phân quyền** thay server. Một cached image từ user A không nên được trả cho user B chỉ vì hai request có cùng URL path.

### 4.2. Cache key có nhiều thành phần

~~~text
imageKey:
  scope = opaque-account-or-tenant-cache-partition
  assetId = stable synthetic image ID
  version = revision or ETag
  targetPixelSize = 480x360
  transform = crop-center-v1
  colorPolicy = sRGB-or-specified

Do not include:
  raw bearer token
  email / precise GPS
  signed URL query secret
~~~

Nếu loader dùng key mặc định từ URL, cần đánh giá URL ký số có thay đổi mỗi lần (làm cache miss) hay URL giống nhau giữa hai account (rủi ro scope). Một số thư viện cho phép custom keys và authenticated fetchers; chính sách thực tế phải kiểm bằng tests, không giả mọi loader tự phân vùng multi-tenant đúng.

### 4.3. TTL, validation và eviction khác nhau

| Khái niệm | Mục đích | Không bảo đảm |
| --- | --- | --- |
| **LRU** | Loại phần tử ít dùng gần đây khi vượt budget | Dữ liệu chắc chắn đã hết hạn |
| **TTL** | Giới hạn thời gian tồn tại theo policy | Nội dung không đổi trước TTL |
| **ETag/Last-Modified** | HTTP validation để tránh tải lại nội dung không đổi | User vẫn còn quyền đọc sau logout |
| **Versioned asset key** | Đổi phiên bản cache khi ảnh thay đổi | Ngăn chia sẻ giữa accounts nếu thiếu scope |
| **Explicit invalidate** | Loại khi xóa/sửa/revoke/logout | Xóa mọi bản sao OS/backup nếu policy chưa xét |

Một disk cache có thể tuân chính sách HTTP caching nhưng vẫn cần **authorization/retention controls** riêng. Không dùng “TTL 24 giờ” như lời bảo đảm có thể tiếp tục hiển thị ảnh đã bị thu hồi quyền trong 24 giờ.

### 4.4. Cache stampede và giới hạn tác vụ đồng thời

Nếu cùng một ảnh xuất hiện ở 10 chỗ, 10 views không nên tự mở 10 request/decodes giống nhau khi chưa có entry. Image loaders thường hỗ trợ request coalescing hoặc cần cơ chế **single-flight** theo key. Tuy nhiên phải test cancellation của mỗi consumer: một view biến mất không được hủy request mà 9 views còn cần.

### 4.5. Prefetch phải có ngân sách

Prefetch 3–5 thumbnails sắp xuất hiện có thể cải thiện cuộn; prefetch cả 120 ảnh gốc sẽ chiếm RAM/băng thông không cần thiết. Chính sách nên xét:

- Số phần tử gần viewport và hướng cuộn.
- Kích thước pixel mục tiêu.
- Network/power conditions và dữ liệu di động.
- Số requests/decodes đồng thời.
- Vòng đời màn hình và cancellation khi đổi tab/account.

Prefetch là tối ưu hóa **có số đo**, không phải luôn bật tối đa.

## 5. Android BitmapFactory: đọc kích thước trước, giải mã sau

### 5.1. Khi nào cần tự decode?

Nếu UI là `ImageView` hay Compose component thông thường, nên ưu tiên một **image loader theo vòng đời**. Nhưng khi cần xử lý nguồn local đặc biệt, tạo ảnh chuẩn bị upload, thumbnail cho nội dung không có loader tương thích hoặc debug pipeline, việc hiểu `BitmapFactory` rất quan trọng.

`BitmapFactory.decodeStream(...)` có thể giải mã cả ảnh nguồn vào memory. Cách chủ động:

1. Mở nguồn lần đầu với `inJustDecodeBounds=true` để lấy `outWidth/outHeight` mà không yêu cầu tạo bitmap ảnh hoàn chỉnh.
2. Tính `inSampleSize` dựa trên kích thước pixel đích.
3. **Mở nguồn lại** bằng stream mới, giải mã bitmap đã giảm kích thước.
4. Xử lý orientation/crop/tone mapping theo pipeline phù hợp.
5. Đưa bitmap cho owner có vòng đời/cache cụ thể; không lưu vào singleton tùy tiện.

Các Content URIs không nhất thiết cho stream seek/reset; mở lại bằng `ContentResolver.openInputStream` là một lựa chọn nhưng có thể thất bại nếu quyền hết hạn hoặc provider chỉ hỗ trợ một lần. Với nguồn một lần, cần **sao chép hợp lệ sang app-owned file** theo storage/privacy policy trước khi làm nhiều pass, không đọc toàn bộ vào một `ByteArray` lớn chỉ để tiện.

### 5.2. Tính inSampleSize bằng sức chứa mỗi chiều

Một bộ tính sample factor thông dụng, ưu tiên các hệ số 1, 2, 4, 8…:

~~~kotlin
fun computeSampleSize(
    sourceWidth: Int,
    sourceHeight: Int,
    targetWidthPx: Int,
    targetHeightPx: Int
): Int {
    require(sourceWidth > 0 && sourceHeight > 0)
    require(targetWidthPx > 0 && targetHeightPx > 0)

    var sample = 1
    val halfW = sourceWidth / 2
    val halfH = sourceHeight / 2

    while (
        halfW / sample >= targetWidthPx &&
        halfH / sample >= targetHeightPx
    ) {
        sample *= 2
    }
    return sample
}
~~~

Đây là **giải thuật gần đúng**: tùy decoder/format, `inSampleSize` không bảo đảm chính xác kích thước cuối cùng. Với ảnh 4032 × 3024 và target 1008 × 756, sample tính được **4**; raster khoảng 2,91 MiB thay vì 46,51 MiB. Nếu target rất nhỏ, sau sample có thể cần transform cuối, nhưng không nên tạo thêm bitmap full-res để rồi scale.

### 5.3. Đọc BitmapFactory.Options với stream độc lập

~~~kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.IOException

@Throws(IOException::class, SecurityException::class)
fun decodeSampledImage(
    resolver: ContentResolver,
    uri: Uri,
    targetWidthPx: Int,
    targetHeightPx: Int
): Bitmap {
    require(targetWidthPx > 0 && targetHeightPx > 0)

    val bounds = BitmapFactory.Options().apply {
        inJustDecodeBounds = true
    }
    resolver.openInputStream(uri)?.use { input ->
        BitmapFactory.decodeStream(input, null, bounds)
    } ?: throw IOException("Cannot open image source")

    val width = bounds.outWidth
    val height = bounds.outHeight
    if (width <= 0 || height <= 0) {
        throw IOException("Invalid or unsupported image dimensions")
    }

    val options = BitmapFactory.Options().apply {
        inSampleSize = computeSampleSize(
            width, height,
            targetWidthPx, targetHeightPx
        )
        inPreferredConfig = Bitmap.Config.ARGB_8888
    }

    return resolver.openInputStream(uri)?.use { input ->
        BitmapFactory.decodeStream(input, null, options)
    } ?: throw IOException("Image decode failed")
}
~~~

**Giới hạn của ví dụ:**

- Đoạn này **chưa áp EXIF orientation** và không thực hiện crop/resize chính xác sau decode; với camera cần pipeline hỗ trợ orientation/mirror và colorspace.
- `BitmapFactory` vẫn có thể gặp OOM/decoder failure hoặc ảnh quá lớn/bị lỗi; **không** dùng `catch (OutOfMemoryError) { retryFullDecode() }`.
- Nên giới hạn file size/dimensions theo policy, tránh ảnh khai header cực lớn (decompression bomb) làm tốn tài nguyên.
- Chạy decode ở **background dispatcher** hoặc loader, không chặn main/UI thread.
- Nếu Content URI bị thu hồi quyền, cần fallback “không thể đọc ảnh” thay vì crash/cố giữ stream mãi.

### 5.4. Vì sao không đọc toàn bộ ByteArray trước?

~~~kotlin
// Phản mẫu cho ảnh lớn trong list:
val encoded = inputStream.readBytes()
val bitmap = BitmapFactory.decodeByteArray(
    encoded, 0, encoded.size
)
~~~

Trong cùng thời điểm có **encoded byte array + raster bitmap**, thậm chí decode/transform scratch buffers. Với ảnh 2,4 MiB encoded không quá lớn nhưng nhiều ảnh xử lý song song gây peak; với file 50 MiB hoặc ảnh hàng trăm megapixel có thể nguy hiểm. Nếu cần xử lý file tạm cho upload, dùng streaming/copy-to-file và decode thumbnail riêng.

### 5.5. inBitmap, RGB_565 và phần tối ưu hóa nâng cao

Một số pipeline cho phép **tái sử dụng bộ nhớ bitmap** hoặc cấu hình `RGB_565` để giảm số byte/pixel khi không cần alpha. Nhưng:

- `RGB_565` có ít mức màu hơn, không có alpha, có thể tạo banding và sai nội dung ảnh.
- `inBitmap` có ràng buộc tương thích, quyền sở hữu và thời điểm reuse; dùng sai có thể gây lỗi hiển thị hoặc crash.
- Bitmap hardware/software có giới hạn truy cập pixel/mutability khác nhau.

Không dùng thủ công các kỹ thuật này khi loader đang quản lý decoding/cache tốt, trừ khi profiling chỉ ra lợi ích và có test cho chất lượng ảnh, cancellation và lifecycle.

## 6. Android ImageDecoder và pipeline ảnh hiện đại

### 6.1. ImageDecoder hỗ trợ chọn kích thước trước khi decode

Trên Android API 28 trở lên, `ImageDecoder` cung cấp callback đọc header và thiết lập target size. Ví dụ local URI:

~~~kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import androidx.annotation.RequiresApi
import kotlin.math.roundToInt

@RequiresApi(Build.VERSION_CODES.P)
fun decodePreview(
    resolver: ContentResolver,
    uri: Uri,
    maxWidthPx: Int,
    maxHeightPx: Int
): Bitmap {
    require(maxWidthPx > 0 && maxHeightPx > 0)
    val source = ImageDecoder.createSource(resolver, uri)

    return ImageDecoder.decodeBitmap(source) {
        decoder, info, _ ->
        val width = info.size.width
        val height = info.size.height
        require(width > 0 && height > 0)

        val scale = minOf(
            1.0,
            maxWidthPx.toDouble() / width,
            maxHeightPx.toDouble() / height
        )
        val targetW = (width * scale)
            .roundToInt().coerceAtLeast(1)
        val targetH = (height * scale)
            .roundToInt().coerceAtLeast(1)
        decoder.setTargetSize(targetW, targetH)

        // If mutable/pixel access is required by a later
        // transform, configure an appropriate allocator.
    }
}
~~~

**Giải thích:** không upscale ảnh nhỏ (hệ số tối đa 1), giữ tỷ lệ nguồn và tạo raster đủ cho target bounding box. Code không xử lý mọi trường hợp animated images/EXIF/crop/HDR/colorspace, cũng không áp giới hạn pixel nguồn của policy. `ImageDecoder` là API nền tảng; thư viện ảnh hiện đại có thể phối hợp decoder cùng cache/network/lifecycle cho bạn.

### 6.2. Hardware bitmap và việc chỉnh sửa pixel

Một `Bitmap.Config.HARDWARE` thường phù hợp với hiển thị được tăng tốc phần cứng nhưng không hỗ trợ các thao tác mutable pixel trực tiếp. Nếu cần truy cập pixels trong CPU hoặc output từ canvas software, pipeline phải chọn software-compatible allocator/config phù hợp; **không luôn copy hardware bitmap thành software full-size** ngay trước khi render. Các bản sao như vậy có thể nhân đôi memory.

### 6.3. Tránh giải mã lại cho mỗi composable recomposition

Trong Compose:

~~~kotlin
// Phản mẫu: làm decode có tác dụng phụ ngay trong body.
@Composable
fun BadImageRow(uri: Uri, resolver: ContentResolver) {
    val bitmap = decodeSampledImage(
        resolver, uri, 480, 360
    )
    // ... render bitmap
}
~~~

Composable có thể được gọi lại do state change; decode đồng bộ trong body sẽ gây jank, lặp allocation và làm hệ thống khó cancellation. Thay bằng **image loader + request gắn với lifecycle, kích thước và key ổn định**.

### 6.4. Image-loading libraries giải quyết nhiều việc hơn decode

Coil/Glide (API và phiên bản tùy dự án) thường hỗ trợ:

- Load `content://, file, HTTP` tùy fetcher/decoder và quyền.
- Downsample dựa requested display size.
- Memory/disk cache, request deduplication và transformations.
- Lifecycle/cancellation, placeholders, failure states.
- Prefetch và giới hạn concurrency qua configuration.

Đừng tùy tiện xếp **Coil + Glide + cache tự viết + một cache URLSession bên server** lên cùng màn hình; mỗi lớp có thể giữ thêm bản sao. Chọn một pipeline có owner và đo cache hits/allocations trước khi thêm lớp mới.

### 6.5. Ví dụ Coil 3 trong Jetpack Compose

~~~kotlin
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage

data class InspectionPhotoRow(
    val stableId: String,
    val safeUri: String
)

@Composable
fun InspectionThumbnail(photo: InspectionPhotoRow) {
    AsyncImage(
        model = photo.safeUri,
        contentDescription = "Ảnh hiện trường",
        modifier = Modifier.size(
            width = 160.dp,
            height = 120.dp
        ),
        contentScale = ContentScale.Crop
    )
}
~~~

**Phiên bản:** ví dụ dùng namespace **Coil 3**; Coil 2 và các plugin network có dependencies/API khác nhau. Với HTTP cần fetcher network được cấu hình; `safeUri` chỉ biểu thị một nguồn đã xác thực theo app policy, **không nên chứa signed secret đưa vào logs**. Loader nhận constraints sau layout để chọn size thích hợp, nhưng cần kiểm cấu hình request/scale/caching thực của thư viện và target display density. Nên localize `contentDescription`; nếu thumbnail hoàn toàn trang trí và đã có text mô tả, có thể dùng null để tránh đọc lặp.

### 6.6. Stable list keys và không giữ bitmap trong saved state

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items

@Composable
fun InspectionPhotoList(
    photos: List<InspectionPhotoRow>
) {
    LazyColumn {
        items(
            items = photos,
            key = { it.stableId }
        ) { photo ->
            InspectionThumbnail(photo)
        }
    }
}
~~~

Danh sách chỉ giữ **stable IDs/URIs/metadata** trong UI state, không đưa `Bitmap` vào `rememberSaveable`, `SavedStateHandle`, `Bundle` hoặc navigation arguments. Android có kích thước Binder transaction giới hạn, saved-state chứa nhiều ảnh sẽ gây lỗi và chiếm RAM không cần thiết. Khi quay lại màn hình, loader có thể đọc cache theo key rồi dựng lại thumbnail.

## 7. Android vòng đời: Activity, Fragment, Compose, background worker

### 7.1. Vòng đời UI và vòng đời cache không giống nhau

| Sự kiện | Việc thường hợp lý | Việc dễ gây lỗi |
| --- | --- | --- |
| RecyclerView holder tái sử dụng | Hủy/bind request mới, reset placeholder | Để callback ảnh cũ hiển thị vào row mới |
| Fragment `onDestroyView` | Giải phóng view binding/listener, bỏ tham chiếu view | Giữ `ImageView` qua fragment lifecycle |
| Compose row rời composition | Request UI tương ứng được cancel theo loader lifecycle | Giữ job trong global scope chạy vô hạn |
| Activity recreation | Dựng lại UI từ IDs/metadata và cache | Cố giữ reference Activity/bitmap trong singleton |
| App về background | Giảm prefetch/UI-only work nếu không cần | Hủy luôn durable upload operation |
| App process bị kill | Outbox/file nguồn còn nếu đã lưu đúng | Giả `onDestroy/finally` chắc chắn chạy |
| Memory pressure | Trim cache theo policy, giảm concurrency/prefetch | Xóa mọi dữ liệu offline chưa upload |

**Không** gọi `bitmap.recycle()` khi bitmap còn nằm trong cache hoặc được renderer/image loader sử dụng. Chỉ recycle trong một pipeline **thực sự sở hữu riêng bitmap** và chắc chắn không còn ai dùng nó; đa số ứng dụng hiện đại nên để loader/GC/native allocator quản lý.

### 7.2. Fragment view binding cần giải phóng đúng lúc

~~~kotlin
import androidx.fragment.app.Fragment
import com.example.app.databinding.FragmentPhotoBinding

class PhotoFragment : Fragment() {
    private var _binding: FragmentPhotoBinding? = null
    private val binding get() = requireNotNull(_binding)

    override fun onDestroyView() {
        // Cancel any view-owned callbacks/listeners/requests.
        // Lifecycle-aware image loaders usually handle this.
        _binding?.photoView?.setImageDrawable(null)
        _binding = null
        super.onDestroyView()
    }
}
~~~

Đây là **skeleton lifecycle**, thiếu hàm `onCreateView/onViewCreated` khởi tạo `_binding`, không nên copy thành Fragment chạy ngay. Nguyên tắc là **không giữ một view hierarchy đã hủy**. Nếu custom coroutine callback capture `binding`, cần gắn job với `viewLifecycleOwner.lifecycleScope` hoặc cancel đúng lúc; check reference trước khi apply result.

### 7.3. Compose remember không phải cache ảnh toàn ứng dụng

`remember` giữ object khi composable instance còn trong composition. `rememberSaveable` lưu dữ liệu nhỏ có thể serialize theo state restoration, không nên dùng để giữ bitmap hàng MB. Nếu nhiều screens cần cùng thumbnail, để một **image loader/cache owner** quản lý cấp app/account, không nhét cả list of bitmaps vào ViewModel.

Trong Compose, key state theo `photo.id` và requested variant; khi đổi account, đổi scope hoặc clear cache cần bảo đảm ảnh A không bị tái sử dụng để hiển thị ở B. Nếu request ảnh chậm đến sau khi row đã bind ID khác, loader/consumer phải kiểm cancellation/identity trước khi apply.

### 7.4. Android memory pressure: onTrimMemory

~~~kotlin
import android.app.Application

class InspectionApplication : Application() {
    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        // The application's image-cache coordinator can
        // reduce prefetch and trim evictable entries.
        imageCacheCoordinator.onMemoryPressure(level)
    }
}
~~~

`imageCacheCoordinator` là dependency do ứng dụng định nghĩa/inject; snippet thể hiện **điểm tích hợp**, không phải class có sẵn. Các level và policies có thể thay đổi theo API; một số tín hiệu memory pressure không đến trước process termination. Nên dùng hướng dẫn của image library và APIs theo target OS. Cache trim cần ưu tiên **evictable decoded images**, không xóa original file/outbox.

### 7.5. Worker upload không được phụ thuộc vào ImageView

~~~text
Correct durable upload:
  user captures image -> persist app-owned file/reference
  -> stage outbox record with stable operation ID
  -> worker opens file/stream when scheduled
  -> uploads as required
  -> persist canonical ACK
  -> cleanup source only after safe policy says so

Wrong:
  user captures image -> hold Bitmap in Activity static field
  -> WorkManager tries to read Activity.bitmap later
  -> process recreated -> missing data / leaked Activity
~~~

**Content URI grant** không nhất thiết sống đến lần Worker chạy; đối với upload cần sống qua restart, cân nhắc sao chép file **hợp lệ, có kiểm soát dung lượng và retention** vào app-owned storage. Worker xử lý streaming thay vì load cả ảnh vào bitmap nếu chỉ cần truyền bytes.

### 7.6. Thay ảnh ở row khi callback đến muộn

Kịch bản:

~~~text
T0 row view-holder binds inspection image A
T1 download A begins
T2 fast scroll: same holder binds image B
T3 download A completes
T4 image A is incorrectly shown in row B
~~~

Một image loader gắn đúng target thường có cơ chế cancel/replace request. Nếu tự làm, giữ `boundAssetId` trong holder, cancel previous request và chỉ apply result khi ID vẫn khớp. Test **rapid scroll + delayed response** phải phát hiện hiển thị sai asset. Đừng chỉ đặt placeholder rồi không kiểm callback.

## 8. iOS ImageIO: downsample từ nguồn trước khi tạo UIImage

### 8.1. Vì sao UIImage(contentsOfFile:) không phải thumbnail pipeline?

`UIImage` là abstraction ảnh dùng trong UIKit và có thể trỏ tới ảnh raster/CGImage hoặc biểu diễn khác; không nên suy từ kích thước đối tượng Swift mà ra footprint thực. Khi dùng ảnh 12 MP cho một thumbnail nhỏ, cách an toàn hơn là **tạo CGImage thumbnail bằng ImageIO với kích thước mục tiêu ngay từ nguồn**.

Tương tự Android: không tải toàn bộ file thành `Data` rồi `UIImage(data:)` chỉ để hiển thị biểu tượng 120 pt. Việc decode có thể trì hoãn cho đến khi draw, nhưng peak memory và CPU work vẫn tồn tại; loader nên kiểm soát chỗ decode thay vì để layout vô tình kích hoạt.

### 8.2. ImageIO lấy thumbnail theo max pixel size

~~~swift
import Foundation
import ImageIO
import UIKit

enum ImageDecodeError: Error {
    case invalidTarget
    case unsupportedSource
    case thumbnailCreationFailed
}

func loadDownsampledImage(
    from fileURL: URL,
    maxPixelSize: Int
) throws -> UIImage {
    guard maxPixelSize > 0 else {
        throw ImageDecodeError.invalidTarget
    }

    let sourceOptions: [CFString: Any] = [
        kCGImageSourceShouldCache: false
    ]
    guard let source = CGImageSourceCreateWithURL(
        fileURL as CFURL,
        sourceOptions as CFDictionary
    ) else {
        throw ImageDecodeError.unsupportedSource
    }

    let thumbOptions: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxPixelSize,
        kCGImageSourceShouldCacheImmediately: true
    ]
    guard let thumbnail = CGImageSourceCreateThumbnailAtIndex(
        source, 0, thumbOptions as CFDictionary
    ) else {
        throw ImageDecodeError.thumbnailCreationFailed
    }

    return UIImage(
        cgImage: thumbnail,
        scale: 1,
        orientation: .up
    )
}
~~~

**Giải thích:** đây là hàm dùng cho **file URL đã được cấp quyền đọc**, tạo thumbnail với cạnh dài tối đa `maxPixelSize` theo decoder. `kCGImageSourceCreateThumbnailWithTransform` yêu cầu transform theo metadata khi thích hợp, giúp giảm các bước xoay full-res. `scale: 1` trong ví dụ nghĩa là kích thước `UIImage` tính theo points sẽ bằng kích thước pixel của thumbnail; renderer có thể scale tiếp theo view. Code chưa giải quyết tất cả profile màu/HDR/animated/multipage sources; cần tests cho từng loại ảnh thực tế.

### 8.3. File URL và network Data là hai nguồn khác nhau

`CGImageSourceCreateWithURL` phù hợp để đọc local file URL. Với ảnh từ HTTP:

1. Dùng authenticated `URLSession` theo chính sách cache và retry.
2. Nếu ảnh lớn, cân nhắc `URLSession.download(for:)` để nhận **file tạm** thay vì giữ toàn bộ `Data` của payload trong bộ nhớ.
3. Downsample từ file; nếu cần dùng file sau khi URLSession callback kết thúc, **sao chép/move hợp lệ vào thư mục app-owned** theo retention.
4. Không mặc định file download temporary còn tồn tại qua app restart.

Với nhiều ảnh thumbnail trong feed, ưu tiên loader có image processing và cache thích hợp thay vì triển khai riêng toàn bộ retry/network/cancellation chỉ bằng một hàm giải mã.

### 8.4. Tính target trên iPhone/iPad

Giả sử thumbnail hiển thị rộng 160 pt, cao 120 pt trên màn hình scale 3:

\[
\text{targetPixelWidth} \approx 160 \times 3 = 480,\qquad
\text{targetPixelHeight} \approx 120 \times 3 = 360.
\]

`maxPixelSize=480` là hợp lý nếu ảnh cùng tỷ lệ 4:3, nhưng trường hợp ảnh dọc/crop khác tỷ lệ phải tính dựa constraints và scale/crop policy. Với image view có `contentMode=.scaleAspectFill`, thường cần raster đủ lớn để crop không bị mờ, nhưng không nhất thiết cần 12 MP.

### 8.5. Tránh hai bước full decode rồi scale

~~~swift
// Phản mẫu: mở ảnh nguồn lớn, sau đó render để resize.
let original = UIImage(contentsOfFile: filePath)
let result = original.map { fullSize in
    resizeUsingLargeGraphicsContext(fullSize)
}
~~~

`resizeUsingLargeGraphicsContext` là tên hàm giả định. Pipeline kiểu này có thể tạo bitmap nguồn đầy đủ và bitmap kết quả, làm peak lớn. Khi nguồn là tệp camera, dùng **ImageIO thumbnail** hoặc loader downsampling trước nếu mục tiêu chỉ là hiển thị.

### 8.6. autoreleasepool giúp gì trong xử lý theo lô?

Ở một số pipeline Objective-C/Core Foundation, các đối tượng tạm có thể sống đến khi autorelease pool được xả. Trong một batch xử lý nhiều file độc lập, có thể dùng:

~~~swift
for fileURL in localPhotoURLs {
    autoreleasepool {
        // Synchronous, bounded per-file image processing.
        // Do not retain full images in an outer array.
        processOneThumbnail(at: fileURL)
    }
}
~~~

Đây là **pseudocode**: `localPhotoURLs/processOneThumbnail` do app định nghĩa. `autoreleasepool` không thay giải mã nhỏ, cache budget hay cancellation; đặc biệt không đặt `await` trực tiếp trong closure đồng bộ này. Trên Swift concurrency, cần thiết kế batch loop, max concurrent work và actor ownership phù hợp.

## 9. iOS NSCache, URLCache và SwiftUI

### 9.1. NSCache lưu decoded images theo cost

`NSCache` phù hợp với dữ liệu có thể tái tạo/tải lại; hệ thống có thể tự loại entries theo điều kiện memory pressure. API `totalCostLimit` và `countLimit` là **gợi ý ngân sách**, không phải giới hạn cứng bảo đảm RAM process không bao giờ vượt giá trị.

~~~swift
import Foundation
import UIKit

final class PreviewMemoryCache {
    private let cache = NSCache<NSString, UIImage>()

    init() {
        cache.totalCostLimit = 24 * 1024 * 1024 // 24 MiB
        cache.countLimit = 100
    }

    func image(for safeKey: String) -> UIImage? {
        cache.object(forKey: safeKey as NSString)
    }

    func insert(
        _ image: UIImage,
        for safeKey: String
    ) {
        let cg = image.cgImage
        let estimatedBytes = cg.map {
            $0.bytesPerRow * $0.height
        } ?? 0
        cache.setObject(
            image,
            forKey: safeKey as NSString,
            cost: estimatedBytes
        )
    }

    func removeAll() {
        cache.removeAllObjects()
    }
}
~~~

**Giới hạn:** `cgImage.bytesPerRow × height` là cost ước lượng cho một dạng raster, không cộng mọi GPU/temporary buffers và có thể không phản ánh chính xác ảnh backed by `CIImage`/animated content. Code ví dụ chưa xử lý **account-scoped key generation, TTL, disk persistence hay concurrency lifecycle** — những phần đó phải được thiết kế ở owner của cache/loader. `NSCache` bảo vệ các thao tác cache cơ bản; logic phối hợp nhiều requests/actors vẫn cần đồng bộ phù hợp.

### 9.2. URLCache không thay decoded memory cache

`URLCache` của Foundation quản lý dữ liệu HTTP caching khi response/cache policy cho phép; nó không đồng nghĩa một cache `UIImage` đã giải mã và kích thước mục tiêu. Ngược lại `NSCache<NSString, UIImage>` không tự biết HTTP ETag, token renewal hay file expiry. Hai lớp có trách nhiệm khác:

| Lớp | Thường giữ | Key/invalidation |
| --- | --- | --- |
| `URLCache` | Encoded HTTP responses | URL, request/cache headers, HTTP policy |
| Disk image cache riêng | Encoded files/metadata | Auth scope, asset version, TTL |
| `NSCache` | Decoded `UIImage` preview | Scoped image ID + target size + transform |
| SwiftUI `Image` | View mô tả render | View identity/state, không phải cache mạng đầy đủ |

Một request HTTP có `Cache-Control: no-store` hoặc yêu cầu nhạy cảm cần tuân theo policy; không tự copy response vào disk cache riêng để né cache headers nếu không có quyền lưu.

### 9.3. SwiftUI AsyncImage dễ dùng nhưng giới hạn kiểm soát

~~~swift
import SwiftUI

struct RemotePhoto: View {
    let imageURL: URL

    var body: some View {
        AsyncImage(url: imageURL) { phase in
            switch phase {
            case .empty:
                ProgressView()
            case .success(let image):
                image
                    .resizable()
                    .scaledToFill()
            case .failure:
                Image(systemName: "photo")
                    .accessibilityLabel("Không tải được ảnh")
            @unknown default:
                EmptyView()
            }
        }
        .frame(width: 160, height: 120)
        .clipped()
    }
}
~~~

`AsyncImage` phù hợp cho nhu cầu đơn giản nhưng **không nên giả nó cung cấp custom decoded cache, downsample target, account isolation hoặc prefetch policy** như một image loader chuyên dụng. Với feed nhiều ảnh, ảnh có auth hoặc offline-first, cần đánh giá cache/decoder/URLSession lifecycle thực tế và cân nhắc dùng image pipeline tùy biến/thư viện đã được kiểm.

Lưu ý `frame(width: 160, height: 120)` ở đây dùng **points**; trên thiết bị scale 3 target cần khoảng 480 × 360 pixels nếu muốn đủ sắc nét, không phải 160 × 120 pixels.

### 9.4. SwiftUI .task(id:) và cancellation

`.task(id: imageKey)` giúp gắn async work với view identity, tự yêu cầu cancel khi ID thay đổi hoặc view rời lifecycle theo SwiftUI. Tuy nhiên loader của bạn phải **tôn trọng cancellation**; một request detached/unstructured có thể tiếp tục chạy nếu không được nối với task này.

~~~swift
import SwiftUI
import UIKit

protocol PreviewLoading {
    func preview(
        for key: String,
        maxPixelSize: Int
    ) async throws -> UIImage
}

struct CachedPreviewView: View {
    let imageKey: String
    let loader: any PreviewLoading
    @State private var preview: UIImage?

    var body: some View {
        Group {
            if let preview {
                Image(uiImage: preview)
                    .resizable()
                    .scaledToFill()
            } else {
                ProgressView()
            }
        }
        .frame(width: 160, height: 120)
        .clipped()
        .task(id: imageKey) {
            preview = nil
            do {
                // Loader must perform expensive decode off-main.
                let loaded = try await loader.preview(
                    for: imageKey,
                    maxPixelSize: 480
                )
                try Task.checkCancellation()
                preview = loaded
            } catch is CancellationError {
                // No UI error if the view/item changed.
            } catch {
                // Production: use a visible, accessible error.
            }
        }
    }
}
~~~

**Mã minh họa:** đối tượng `loader` cần tồn tại đủ lâu, được inject, hỗ trợ safe cache scope và thực hiện decode ngoài main actor. `UIImage` và concurrency isolation cần cấu hình phù hợp Swift/Xcode target; trong Swift strict concurrency có thể cần một actor/service boundary rõ cho UI image results. Mẫu này **không tự giải quyết memory pressure hoặc disk caching**, và `maxPixelSize=480` chỉ là giá trị cho ví dụ 160 pt × scale 3; production phải lấy scale/viewport thực.

### 9.5. MainActor chỉ dùng khi cập nhật UI

Decode ảnh 12 MP, tạo thumbnail hoặc xử lý file không nên chiếm main thread. Nhưng thay đổi `@State/UIView.image` phải diễn ra ở actor/thread UI đúng. Không giải quyết bằng `Task { @MainActor in decodeHugeImage() }`; nó sẽ chuyển **tất cả** decode lên main actor và tạo jank. Phần đọc file/decoder cần được tách ở loader phù hợp.

## 10. UIKit reusable cells và vòng đời request ảnh

### 10.1. Vấn đề cell reuse

Trong `UITableView/UICollectionView`, một cell có thể hiển thị 10 items khác nhau trong vài giây cuộn nhanh. Nếu request A đến muộn sau khi cell đã hiển thị B, ảnh A có thể ghi đè B. Ngoài tính đúng đắn, request A không còn cần vẫn giữ bytes và decoded pixels làm tăng peak.

### 10.2. Cấu trúc UIKit cell an toàn hơn

~~~swift
import UIKit

struct PhotoItem {
    let id: String
    let cacheKey: String
}

protocol AsyncThumbnailLoader {
    func load(
        key: String,
        maxPixelSize: Int
    ) async throws -> UIImage
}

final class PhotoCollectionCell: UICollectionViewCell {
    let photoView = UIImageView()
    private var boundItemID: String?
    private var imageTask: Task<Void, Never>?

    func configure(
        item: PhotoItem,
        loader: any AsyncThumbnailLoader
    ) {
        imageTask?.cancel()
        boundItemID = item.id
        photoView.image = nil // Placeholder state.

        imageTask = Task { [weak self] in
            do {
                let image = try await loader.load(
                    key: item.cacheKey,
                    maxPixelSize: 480
                )
                guard !Task.isCancelled,
                      self?.boundItemID == item.id else {
                    return
                }
                self?.photoView.image = image
            } catch is CancellationError {
                // Normal cancellation on reuse.
            } catch {
                // Show a safe error placeholder if still bound.
            }
        }
    }

    override func prepareForReuse() {
        super.prepareForReuse()
        imageTask?.cancel()
        imageTask = nil
        boundItemID = nil
        photoView.image = nil
    }
}
~~~

**Giới hạn:** đây là khung với `UICollectionViewCell`; chưa có Auto Layout cho `photoView`, placeholder/accessibility labels và dependency injection. UIKit cập nhật trên main actor; khi bật Swift strict concurrency, đảm bảo loader trả ảnh qua boundary an toàn và caller nằm đúng actor, không chuyển UIKit object vô tội vạ giữa actors. `Task.cancel()` chỉ **yêu cầu hủy**; loader/transport phải cooperative và vẫn kiểm `boundItemID` trước apply.

### 10.3. Không để cell sở hữu disk cache toàn app

Cell có vòng đời rất ngắn; không khởi tạo một `NSCache` riêng cho mỗi cell. Nên có **image pipeline owner** sống ở scope session/app (đã bảo vệ account scope), còn cell chỉ sở hữu **request handle/task và hiện trạng image view**. Nếu mỗi cell có cache riêng, nội dung trùng bị decode nhiều lần.

### 10.4. Reuse và accessibility labels

Không để `accessibilityLabel`, `accessibilityIdentifier` hoặc trạng thái loading của item A lưu lại khi cell đã bind item B. Các labels có thể chứa thông tin nhạy cảm về biên bản; lỗi reuse không chỉ sai ảnh mà còn có thể **lộ dữ liệu người khác** qua VoiceOver và automation tree.

### 10.5. Màn detail có zoom cần chiến lược riêng

Ảnh bản vẽ kỹ thuật/ảnh hiện trường có thể cần zoom gần vào chi tiết. Giải mã full 12 MP cho mọi màn detail là cách đơn giản nhưng đắt đỏ; cân nhắc **progressive loading, tile-based rendering, multi-resolution pyramid** hoặc giải mã preview trước rồi yêu cầu variant độ phân giải lớn khi user zoom. Đo memory peak với hai viewer cùng mở trên tablet/iPad, không chỉ một màn iPhone.

## 11. Photo Picker, camera, video và file tạm

### 11.1. Chọn ảnh và hiển thị ảnh là hai vòng đời

Khi chọn ảnh:

~~~text
OS picker returns a URI/provider item
   -> app validates type/size/access
   -> app may copy to app-owned staging file
   -> UI generates small thumbnail
   -> durable upload outbox points at staging file
   -> worker streams original/approved transformed file
   -> after ACK/retention policy, staging file is removed
~~~

Không lưu chỉ `Bitmap/UIImage` trong view model rồi giả background upload có thể sống qua process termination. Nếu phải upload bản đã nén/resize, xuất ra **file mã hóa mới** với kích thước, metadata, quyền và quality policy rõ, thay vì giữ giant bitmap trong bộ nhớ trong thời gian chờ.

### 11.2. Android Content URI và quyền đọc

Photo Picker/Storage Access Framework có thể cấp URI với permissions khác nhau theo API. Không giả mọi `content://...` tồn tại suốt đời hoặc có đường dẫn filesystem thông thường. Nếu cần access lại sau restart:

- Kiểm API/provider có hỗ trợ persistable URI permission hay không.
- Nếu không ổn định, sao chép sang app-owned staging file với streaming và giới hạn dung lượng.
- Không đưa URI string có thông tin riêng tư vào logs.
- Sau logout hoặc user xóa attachment, hủy related requests và purge cache/file theo policy.

**Không yêu cầu quyền truy cập toàn bộ thư viện ảnh** chỉ để user chọn một ảnh nếu hệ điều hành có picker phù hợp.

### 11.3. iOS PhotosPicker và loadTransferable

`PhotosPicker` giúp người dùng chọn nội dung theo quyền OS; `loadTransferable(type: Data.self)` tiện lợi nhưng có thể tạo một `Data` lớn. Với nhiều tệp/ảnh độ phân giải cao, cân nhắc một `Transferable` hỗ trợ **file representation** hoặc Photos APIs phù hợp, đọc/đưa về app-owned staging file rồi downsample từ file.

File trong temporary directory do provider/transfer trả về có thể bị xóa, nên nếu upload offline cần đảm bảo file nguồn được giữ đúng quyền và vòng đời. Không lưu original vào app Documents/backup bừa bãi nếu policy yêu cầu retention ngắn; dùng thư mục staging/caches phù hợp và cleanup rõ.

### 11.4. Ảnh từ camera có orientation và metadata riêng

Ảnh camera có thể chứa **EXIF GPS, timestamp, thiết bị**, depth metadata hoặc orientation. Khi tạo thumbnail hoặc upload:

- Xác định cần giữ/loại metadata nào theo nghiệp vụ và quyền riêng tư.
- Không log toàn bộ EXIF; đặc biệt không log GPS.
- Kiểm ảnh xoay/mirrored và trường hợp file format khác JPEG.
- Đảm bảo file staged không bị xóa sớm trước upload ACK.
- Khi tạo bản downsample gửi server, ghi rõ pixels/quality/metadata contract; đừng âm thầm làm mất chi tiết mà người dùng cần.

### 11.5. Video thumbnail và AVFoundation/MediaMetadataRetriever

Một danh sách video có poster ảnh vẫn cần quản lý decode/cache. Trên iOS có thể dùng `AVAssetImageGenerator`, trên Android dùng APIs tạo frame thumbnail phù hợp. **Không decode nhiều full-resolution video frames** đồng thời chỉ để hiển thị một poster. Cancel frame-generation khi row reuse, cache poster theo video ID/time/version và kiểm quy tắc orientation.

### 11.6. Không dùng thumbnail làm bằng chứng original còn tồn tại

Nếu disk cache lưu thumbnail nhưng original staging file đã bị OS xóa, UI vẫn có thể hiện ảnh nhỏ dù background upload sẽ thất bại. Khi chẩn đoán, phân biệt:

- `thumbnail_cache_hit`: ảnh UI có thể hiện.
- `original_file_accessible`: worker có thể mở bytes để upload.
- `outbox_operation_pending`: nghiệp vụ còn chờ.
- `remote_upload_ack`: server đã xác nhận.

Đây là **bốn trạng thái khác nhau**. Cache hình ảnh không thay thế durable file store hoặc operation ledger.

## 12. Nhận diện memory leak, retention bình thường và đỉnh giải mã

### 12.1. RAM tăng không luôn có nghĩa rò bộ nhớ

| Quan sát | Khả năng | Cách kiểm |
| --- | --- | --- |
| Mở gallery lần đầu, RAM tăng rồi ổn định | Decoded cache có chủ ý | So cache hit/range, memory after repeated loop |
| Vào/ra màn detail 30 lần, retained Activities tăng đều | View/context reference leak | Heap dump/retained paths, LeakCanary/debug review |
| Cuộn nhanh, peak tăng rồi hạ sau vài giây | Decode/transform song song và GC/eviction | Allocation timeline + active jobs |
| Về background, app bị kill trên máy RAM thấp | OS memory pressure hoặc resource limit | OS logs/diagnostics và resident/graphics memory |
| Sau logout, ảnh tenant A vẫn hiện ở account B | Cache key/invalidation/permission bug | Account-scope integration test |
| Danh sách chậm dù heap không tăng | Decode trên main, I/O, GPU upload, overdraw | Frame profiler, CPU/trace, image loading timings |

Đừng gọi mọi đồ thị dạng răng cưa là memory leak: GC/ARC, cache eviction và OS reclamation có thể tạo dao động hợp lệ. Ngược lại heap Java không tăng **không loại trừ** native buffer/GPU tăng.

### 12.2. Leak là một đường giữ tham chiếu sai vòng đời

Một leak phổ biến trên Android:

~~~text
Singleton repository/cache
  -> listener or callback
  -> Fragment/ViewBinding
  -> ImageView
  -> Activity/large view hierarchy
~~~

Một leak trên iOS:

~~~text
Long-lived image loader
  -> retained completion closure / Combine subscription
  -> UIViewController / SwiftUI view model
  -> UIImage or nested view resources
~~~

Vấn đề không chỉ là bitmap lớn: **owner dài hạn giữ object UI ngắn hạn**. Cần tìm reference path và sửa ownership: cancel subscription, weak capture khi phù hợp, tách callbacks/handles khỏi singleton, và không giữ view/controller trong cache key/value.

### 12.3. Android: LeakCanary/heap dump và lifecycle

Ở debug/test, LeakCanary hoặc heap tools có thể phát hiện Activity/Fragment/View bị giữ sau khi đáng lẽ được giải phóng. Nhưng:

- Một object còn tồn tại ngay sau navigation **không tự là leak**; GC/cancellation có thời điểm riêng.
- Bitmap hardware/native memory có thể không hiện đầy đủ trong Java heap histogram.
- Thêm leak detector/logging có overhead, không dùng nguyên kết quả profiler-enabled để kết luận jank production.
- Nếu object được cache **có chủ đích** và có budget/eviction, đó không tự là leak, nhưng retention quá lớn vẫn là **memory pressure bug**.

### 12.4. iOS ARC và retain cycle

Swift ARC giải phóng object khi không còn strong references, nhưng **retain cycle** qua closure/delegate/timer hoặc task ownership có thể giữ `UIViewController` và images lâu hơn mong muốn. `[weak self]` có ích với callback thuộc object có đời dài, nhưng không thay việc **cancel task, remove observer và quản lý request ownership**. Không dùng `unowned` nếu object có thể bị giải phóng trước callback.

Trên iOS, Xcode Memory Graph và Instruments Leaks/Allocations giúp xem object graph, allocations và memory trends; VM Tracker giúp điều tra virtual-memory regions/graphics-related allocations khi heap objects không giải thích tổng footprint.

### 12.5. Peak memory có thể đến từ nhiều bản đồng thời

Giả sử loader decode bản full 46,51 MiB rồi xoay hoặc crop tạo bản 46,51 MiB nữa. Trong lúc cả hai còn sống, **ít nhất** khoảng 93,02 MiB raster có thể tồn tại, chưa cộng source encoded, GPU texture và scratch buffers. Khi background workers cũng decode ảnh nguồn để upload (dù thực ra có thể streaming), peak càng tăng. Giải pháp thường là **không decode full ngay từ đầu** chứ không phải “gọi GC sau crop”.

### 12.6. Memory warnings không phải cleanup callback đáng tin tuyệt đối

Android có callback như `onTrimMemory`; iOS có notifications/callbacks liên quan memory warning tùy lifecycle. Các tín hiệu giúp giảm cache/prefetch nhưng **OS có thể terminate process mà không báo trước**. Vì vậy:

- Image cache phải luôn evictable/reconstructable.
- Original staged upload/file + outbox phải được lưu bền trước khi view mất.
- UI cần khởi tạo lại từ metadata sau process restart.
- Không đặt tính đúng đắn vào việc callback “onLowMemory” chắc chắn chạy.

## 13. Cache nhiều tài khoản, quyền riêng tư và lưu trữ ngoại tuyến

### 13.1. Account switch là một cache boundary

Giả sử user A ở `TENANT-NORTH` đang xem ảnh `ASSET-204`, sau đó logout và user B ở `TENANT-SOUTH` login. Nếu cache key chỉ là `/images/ASSET-204`, image loader có thể trả bitmap của A cho B trước khi network request kiểm quyền.

**Giải pháp thiết kế:**

1. Scoped key theo account/session/tenant authorization namespace khi cần; không dựa vào token raw.
2. Khi logout, cancel UI requests, clear account-owned decoded memory entries và **quản lý disk cache partition** theo retention policy.
3. Không cho stale callback của A cập nhật UI hiện thuộc B.
4. Với backend, **vẫn phải kiểm quyền** trên mỗi request; client cache key không thay server authorization.
5. Test cả **memory cache hit** và **offline disk cache hit** sau đổi account, không chỉ network path.

### 13.2. A/B cùng asset ID vẫn không có cùng quyền

Định danh asset có thể được tái sử dụng giữa tenants hoặc nội dung cập nhật theo revision. Cache key cần đủ thành phần:

~~~text
cache_namespace = opaque-per-account-boundary
asset_id        = ASSET-204
content_version = rev-7
pixel_size      = 480x360
transformation  = center-crop-v1
~~~

Một shareable public asset có thể không cần account partition như ảnh riêng tư; **không áp chung một policy cho toàn bộ app**. Tuy nhiên, tránh dùng user email/phone hay bearer token làm cache namespace/key in logs.

### 13.3. Nên lưu dữ liệu ở thư mục nào?

| Nhu cầu | Android | iOS | Lưu ý |
| --- | --- | --- | --- |
| Thumbnail có thể tạo lại | App `cacheDir` / cache loader | `Library/Caches` | OS có thể xóa; không là nguồn duy nhất |
| File ảnh chờ upload offline | App-owned durable file area như `filesDir` (theo policy) | `Application Support`/app-owned data area | Cần retention, dung lượng, backup/exclusion |
| Media được user muốn giữ lâu | Storage được thiết kế theo quyền/lựa chọn user | Documents/Photos APIs theo policy | Không tự xóa khi dọn cache |
| File tạm cho decode/transform | App temp/cache scoped | `tmp` | Dọn sau task/timeout; có thể mất khi OS reclaim |

Tên đường dẫn là định hướng, không phải mệnh lệnh dùng một vị trí cho mọi loại file. Với dữ liệu riêng tư, cần xem xét encryption/data-protection, OS backup/cloud sync, access control, purge khi logout và chính sách pháp lý áp dụng. **Không lưu pending upload duy nhất trong cacheDir/Caches** rồi trông chờ nó sống qua một thời gian offline dài.

### 13.4. Security-scoped URLs, URI grants và signed URLs

Các nguồn từ Document Picker/Photo Picker có thể cần quyền đọc do OS cấp; một cached thumbnail **không chứng minh** có quyền mở source file lần nữa. Signed URL có thể hết hạn:

- Cache metadata cần biết source/access policy.
- Loader có thể phải refresh URL nhưng vẫn map về stable asset/version key theo auth scope.
- Sau logout/revoke, clear/purge dữ liệu đã lưu theo policy.
- Không log signed query string; chỉ log asset kind, safe error code và opaque request/correlation IDs.

### 13.5. Không đưa PII vào EXIF hoặc cache diagnostics

Nhật ký cache nên ghi:

~~~json
{
  "event": "image.preview.cache_lookup",
  "variant": "480x360-center-crop",
  "outcome": "HIT",
  "account_scope": "TEST_NORTH",
  "estimated_cost_bytes": 691200
}
~~~

Không log email, địa chỉ hiện trường, tọa độ GPS EXIF, bearer token, full local file path hay raw signed URL. Với hệ thống metrics, **không dùng từng asset ID làm metric label** vì cardinality sẽ tăng rất lớn.

### 13.6. Xóa cache và xóa dữ liệu nghiệp vụ là hai thao tác khác nhau

~~~text
Clear decoded preview cache:
  permitted if images can be reloaded and user scope respected

Clear temporary encoded image cache:
  permitted according to TTL/retention and authorization

Delete original pending-upload staging file:
  NOT permitted merely because RAM pressure was reported
  only after upload/account-retention policy says it is safe

Delete user-owned photo:
  requires explicit product/user policy, not “clear cache”
~~~

Một nút “Xóa cache” trong ứng dụng không nên âm thầm xóa ảnh chưa đồng bộ. Nếu người dùng xóa tài khoản hoặc revoke quyền, quy trình purge phải bao gồm các nguồn/cache/account-specific files theo chính sách riêng và có xử lý pending work.

## 14. Tối ưu tải/giải mã song song, prefetch và cuộn danh sách

### 14.1. Một frame ngắn hơn nhiều so với một lần decode

Ở 60 Hz, mỗi frame có khoảng **16,67 ms** theo lý thuyết; ở 120 Hz khoảng **8,33 ms**. Không nên hiểu toàn bộ số ms đó là ngân sách dành riêng cho decode: còn layout, input, animation, compositing và OS scheduling. Decode ảnh lớn trên main thread có thể vượt deadline frame, gây jank.

### 14.2. Giới hạn đồng thời theo resource, không theo số item

Nếu danh sách có 120 ảnh, không nên bắt đầu 120 network downloads và 120 full decodes. Một pipeline cần:

- Queue ưu tiên visible items, sau đó gần viewport.
- Concurrency limit riêng cho network, disk I/O và decode/transform.
- Duplicate request coalescing theo cache key.
- Cancellation khi item không cần hiển thị nữa.
- Backpressure khi người dùng lướt nhanh.
- Giảm prefetch trong power/network constraint hoặc khi background.

Không có một con số “2 downloads, 4 decodes” tối ưu cho mọi thiết bị. Hãy đặt **ngân sách ban đầu**, đo bằng profiler/frame metrics, rồi điều chỉnh theo cấu hình máy thấp, mạng chậm và tốc độ cuộn.

### 14.3. Priority inversion do background prefetch

Một prefetch của 20 thumbnails dưới danh sách không nên chặn ảnh detail mà người dùng vừa mở. Image loader cần có ưu tiên **visible detail** cao hơn low-priority prefetch. Nếu network requests không thể re-prioritize, có thể cancel một phần prefetch và dùng queue có số worker giới hạn.

### 14.4. Callback cũ phải kiểm identity và generation

Khi row A được tái sử dụng cho B, callback ảnh A đến trễ; khi account A logout/login B, callback còn đến trễ hơn. Cả hai cần kiểm **request generation/asset ID/account scope** trước khi cập nhật state. Cancel request là cần thiết nhưng chưa đủ: cancellation có thể đến muộn hoặc một SDK vẫn gọi completion callback.

### 14.5. LRU không giải quyết thrash khi working set lớn

Nếu decoded cache budget chỉ đủ cho 5 ảnh nhưng viewport/scroll liên tục cần 25 ảnh, hit rate thấp và CPU decode lại cao. Nếu budget tăng quá lớn, dễ bị OS kill. Cân bằng:

- Downsample nhỏ hơn nhưng đủ sắc nét.
- Cache encoded bytes trên đĩa để giảm network khi decoded cache miss.
- Giữ visible images/prefetch queue hiệu quả.
- Dùng variants theo kích thước, tránh giữ 3 bản full-res cho cùng asset.
- Đo warm scroll, cold scroll và revisit flow.

### 14.6. Prefetch trong môi trường offline-first

Một user đang offline có thể vẫn xem ảnh đã được cache. Prefetch online có thể ưu tiên thumbnails của biên bản dự kiến mở sắp tới, nhưng phải xét **dung lượng đĩa và chi phí dữ liệu di động**. Nếu user rời màn hình, prefetch UI có thể dừng, còn **outbox upload** có chính sách retry bền riêng. Đừng xóa file pending-upload khi giảm prefetch.

### 14.7. Cache hits không nói hết performance

Hai pipeline đều có 90% memory cache hit nhưng một pipeline:

- Decode miss ngay trên main.
- Giữ bitmap 12 MP cho thumbnails.
- Upload texture GPU gây spike.
- Có transformation rất đắt mỗi time scroll.

Pipeline đó vẫn giật. Cần đo **time to first meaningful image, decode latency, peak memory, GC/ARC behavior, dropped frames, battery/network và cache hit rate** cùng nhau.

## 15. Memory pressure, foreground/background và khôi phục sau process death

### 15.1. Ba mức phản ứng vận hành

| Tình huống | Ứng xử mong đợi | Không nên làm |
| --- | --- | --- |
| User cuộn nhanh nhưng chưa memory pressure | Giới hạn prefetch/concurrency, cache theo budget | Decode full-source cho mọi row |
| Memory warning/trim signal | Giảm decoded cache, bỏ prefetch không cần, giải phóng view-owned images | Xóa original/outbox chưa upload |
| Process termination/relaunch | Dựng lại UI từ durable metadata + file nguồn, resume operation theo OS policy | Giả in-memory cache còn hoặc callback cleanup đã chạy |

Image cache là **tăng tốc**, không phải cơ sở dữ liệu. Dữ liệu nghiệp vụ phải có mô hình persistence riêng để tồn tại qua restart.

### 15.2. Android onTrimMemory không bảo đảm cleanup xảy ra

Một ứng dụng có thể nhận `ComponentCallbacks2.onTrimMemory` với các level khác nhau tùy phiên bản/policy. Loader/OS cũng có thể tự quản cache. Nên:

1. Giảm số requests low-priority.
2. Evict các decoded images không được màn hình hiện tại dùng.
3. Kiểm thay đổi memory sau trim, không gọi `System.gc()` như giải pháp cố định.
4. Đảm bảo request còn active không dùng bitmap đã bị recycle bằng tay.
5. Khôi phục view từ source/metadata nếu cache đã bị evict.

**Process có thể bị kill mà không có callback trước.** Test phải bao gồm cold relaunch.

### 15.3. iOS memory warning và NSCache

`NSCache` có thể tự eviction khi pressure; UIKit có memory-warning notifications/callbacks tùy lifecycle, nhưng không được phụ thuộc chúng để lưu dữ liệu. Với một cache image tự viết, có thể chủ động `removeAllObjects` hoặc giảm budget theo application policy, song **không xóa ảnh đang được sử dụng của UI theo cách làm view crash**. Giữ logic loader có thể load lại sau eviction.

### 15.4. Cảnh giác với xử lý ảnh ở background

Ứng dụng có thể cần upload ảnh hoặc thực hiện một thao tác xử lý bounded trong background. Tách hai loại:

**UI-only thumbnail generation:** có thể cancel khi app không còn cần hiển thị.

**Durable business transformation/upload:** phải stage file/work có chính sách retry, lưu intermediate outputs đúng lúc, xử lý process death, permissions và account switch.

Trên Android WorkManager và iOS background URLSession/BGTaskScheduler, **OS quyết định lịch thực thi**. Không giả “đã schedule” đồng nghĩa “xong upload”, cũng không giữ toàn bộ original raster trong RAM trong lúc chờ mạng hàng giờ.

### 15.5. Ngắt kết nối và retry không tạo thêm bitmap gốc

Nếu HTTP upload thất bại:

- Đóng stream/file descriptor hợp lệ.
- Giữ source file và stable operation ID theo retention.
- Retry streaming từ file khi thích hợp.
- Không cần decode ảnh thành bitmap trừ khi API transform bắt buộc.
- Nếu transform có đầu ra mã hóa mới, persist artifact phù hợp để retry **không lặp decode lớn vô hạn**.
- Sau ACK, xóa staging file theo policy, không xóa ảnh user đã chọn lưu lâu dài.

### 15.6. Cache warming sau khôi phục

Khi app cold-launch, memory cache trống. Có thể render placeholders rồi load encoded disk cache/thumbnails dần theo viewport; không warm toàn bộ 120 full-res ảnh ngay trong `Application.onCreate` hoặc `sceneDidBecomeActive`. Warm-up được đo bằng **startup latency, perceived placeholder time và peak memory**, không chỉ mục tiêu “mở màn hình là có ảnh”.

## 16. Đo bằng Android Studio, Instruments và log có cấu trúc

### 16.1. Một phép đo phải ghi điều kiện thử

Nếu báo “cache tiết kiệm 200 MB”, phải biết:

- App build, Android API/iOS version, device RAM, pixel density và screen size.
- Cold cache hay warm cache? HTTP cache có data sẵn không?
- Bộ ảnh synthetic có tổng bao nhiêu file, kích thước nén và pixel dimensions?
- Số rows visible và prefetch; có detail viewer cùng lúc không?
- Network offline, Wi-Fi hay mạng bị làm chậm có kiểm soát?
- Đã bật profiler/debugger/strict mode nào có thể làm thay đổi thời gian chạy?
- Peak được đo sau thao tác nào? Data đã ổn định sau scroll chưa?

Không so **emulator debug build bật profiler** với **iPhone release build không profiler** rồi quy khác biệt cho thư viện ảnh.

### 16.2. Android Studio Memory Profiler

Trong Android Studio, sử dụng công cụ profiling tương thích bản IDE/Android API để xem:

1. **Java/Kotlin heap allocations** và retained references.
2. **Native/graphics memory** hoặc thông tin tổng process mà profiler/OS expose.
3. **Heap dump** sau vòng mở/đóng màn hình để tìm Activity/Fragment/view giữ lại.
4. **Timeline** khi cuộn nhanh, mở ảnh lớn, quay lại danh sách và logout.
5. **GC activity** và khả năng memory không hạ vì cache hợp lệ.

Một snapshot chỉ có 1 con số không chỉ rõ nguồn leak. So ít nhất **baseline → thao tác → trở về baseline → lặp lại**, và phân tích object/reference graph.

### 16.3. Android adb meminfo là tín hiệu tổng quan

~~~bash
# Ví dụ chỉ đọc diagnostics trên thiết bị test được cấp quyền.
adb shell dumpsys meminfo com.example.fieldinspection
~~~

Lệnh mang package giả. Output có thể gồm các nhóm như Java heap, native heap, graphics và tổng PSS tùy OS/API; không phải bản kiểm kê chính xác từng bitmap. Khi so sánh, dùng cùng device/build/điều kiện và hiểu cách công cụ phân loại shared pages/native allocations. `PSS` cũng không đơn giản bằng tổng `Bitmap.byteCount` vì chia sẻ bộ nhớ và allocator.

### 16.4. Android CPU/frames và image loading

Đo các dấu hiệu:

- Main thread có block vì `BitmapFactory.decodeStream`, file I/O hoặc JSON metadata parse?
- Có frame drops khi cuộn 120 rows?
- Có repeated image requests do composable recomposition hoặc item keys không ổn định?
- Có cache miss gây decode lại mỗi khi đi lên/xuống danh sách?
- Có memory spike do animated images/transformations nhiều lần?

Các công cụ như Android Studio CPU/System Trace, Frame/Jank metrics hoặc Macrobenchmark (khi được setup phù hợp) giúp đo hành vi. Không coi số frame bị drop trong một lần emulator run là kết luận release performance.

### 16.5. Apple Instruments và Memory Graph

Với iOS, lựa chọn công cụ theo câu hỏi:

| Công cụ | Mục tiêu |
| --- | --- |
| Xcode Memory Graph | Tìm strong reference cycles, controller/UIImage còn retained |
| Instruments Allocations | Xem các allocations/object lifetime và peak qua workflow |
| Instruments Leaks | Phát hiện một số loại memory leaks theo khả năng công cụ |
| Instruments VM Tracker | Theo dõi virtual-memory allocations/regions, bao gồm mảng native/graphics phù hợp |
| Time Profiler | Tìm decode/transform/resize làm tốn CPU |
| Core Animation/Animation Hitches tools | Điều tra frame drops và rendering |
| Energy/Network diagnostics | Kiểm chi phí prefetch/download khi cuộn |

Không có một profiler nào tự chứng minh chính xác “một UIImage = x bytes GPU” cho mọi renderer. Đối chiếu **cache cost estimates, allocations và process footprint**, đồng thời phân tích reference ownership.

### 16.6. Phép đo lạnh/ấm và kiểm tra lặp

Một kế hoạch:

~~~text
Run A — cold:
  clear only test-owned recomputable image caches
  launch list
  scroll 120 rows to bottom and back
  open detail, close, repeat 10 times
  record latency/peak/frame data

Run B — warm:
  keep appropriate encoded/memory caches
  repeat the same scripted gestures and image IDs
  record cache hit ratio and latency

Run C — pressure:
  simulate supported low-memory conditions or
  use device test designed for pressure
  confirm graceful cache eviction and reload

Run D — restart:
  kill/recreate process under controlled test
  confirm pending upload source/outbox persists
~~~

**Không xóa account data hay original pending-upload files** khi “clear cache” trước benchmark. Mọi file/test resources phải được namespace riêng và cleanup cuối run. Dùng thử trên máy RAM thấp thực tế nếu sản phẩm hướng tới nhóm máy đó.

### 16.7. Chọn metrics đủ ý nghĩa

| Metric | Đơn vị/gợi ý | Cách đọc |
| --- | --- | --- |
| Peak process footprint/PSS | MiB | Quan trọng ở máy RAM thấp, so cùng OS |
| Decoded cache estimated cost | bytes/MiB | Kiểm ngân sách nhưng không là tổng process |
| Encoded disk cache size | MiB | Đĩa/retention, không phải RAM |
| Decode duration | ms từ monotonic clock | Thấy CPU decode tăng trên thiết bị yếu |
| Image display latency | ms từ request đến first usable preview | UX; cần phân biệt cache hit/miss |
| Memory/disk cache hit rate | % theo request class | Cần xem thêm quality/eviction/correctness |
| Active image requests/decodes | số tác vụ đồng thời | Phát hiện fan-out không giới hạn |
| Dropped/janky frames | tỷ lệ/số frames theo tool | Không chỉ xem average CPU |
| Network bytes per session | MiB | Tránh tải ảnh gốc không cần thiết |
| Reuse/cancel stale callbacks | số lượng/case | Đánh giá correctness khi scroll nhanh |

Không log raw asset ID, URL có token, địa chỉ hiện trường hoặc thông tin người dùng vào metrics labels. Có thể ghi **variant=THUMBNAIL_480x360**, **result=HIT/MISS**, **platform** và **error code enum**.

### 16.8. Instrument image pipeline đúng ranh giới

~~~json
{
  "schema_version": 1,
  "event": "image.preview.loaded",
  "variant": "480x360-center-crop",
  "source": "DISK_ENCODED_CACHE",
  "outcome": "SUCCESS",
  "decode_duration_ms": 17,
  "estimated_decoded_bytes": 691200,
  "request_generation": 5
}
~~~

Đây là **sample synthetic**, không phải kết quả đo. Mỗi layer nên có event nhất quán: `request_started`, `cache_hit/miss`, `decode_completed`, `rendered`, `request_cancelled`; nhưng không spam từng pixel/frame. Không gọi `image.preview.loaded` khi mới có HTTP response nhưng decoder chưa tạo ảnh hợp lệ.

### 16.9. Thiết lập performance budgets: khởi đầu, không là luật chung

Một team có thể chọn **budget giả định để benchmark** như “decoded image cache khoảng 24 MiB” hoặc “tối đa 3 concurrent decodes cho thiết bị thử”, rồi dùng thực nghiệm để điều chỉnh. Giá trị hợp lý phụ thuộc kích thước screen, RAM, loại nội dung, ảnh animation/HDR và số màn hình cùng mở. **Không tồn tại ngân sách RAM duy nhất đúng cho mọi Android/iOS app.**

## 17. Các phản mẫu cần tránh khi quản lý ảnh và cache

### 17.1. Decode ảnh gốc để render thumbnail

~~~text
4032x3024 -> decode 46.51 MiB -> display 160dp wide
~~~

**Sai:** trả giá full raster dù chỉ cần vài trăm pixels. **Sửa:** target size theo density, downsample trước decode, dùng image loader/library phù hợp.

### 17.2. Dùng tệp JPEG nhỏ để suy RAM nhỏ

**Sai:** “file chỉ 2,4 MiB nên có thể cache 100 ảnh”. **Sửa:** tính pixel × bytes/pixel, cộng memory variants, scratch/GPU theo profiler.

### 17.3. Giữ Bitmap/UIImage trong saved state hoặc navigation args

**Sai:** ảnh nằm trong `Bundle/SavedStateHandle/rememberSaveable` hoặc một cấu trúc state restoration lớn. **Sửa:** lưu stable IDs, source refs/metadata nhỏ và load lại từ cache/file.

### 17.4. Đọc toàn bộ ảnh vào ByteArray/Data cho mọi đường

**Sai:** stream → giant byte array → bitmap → resize, đặc biệt khi tải nhiều ảnh cùng lúc. **Sửa:** disk/download-to-file hoặc decoder downsampling, streaming cho upload.

### 17.5. Resize sau khi đã giải mã full-resolution

**Sai:** tạo full bitmap và một bitmap scaled mới, làm peak tăng. **Sửa:** `inSampleSize/ImageDecoder setTargetSize/CGImageSourceThumbnailMaxPixelSize`.

### 17.6. Coi `NSCache.totalCostLimit` là hard memory cap

**Sai:** công bố “app không bao giờ vượt 24 MiB vì NSCache giới hạn 24 MiB”. **Sửa:** cost chỉ là heuristic cho một cache; còn UI, GPU, decoder, OS, buffers và các caches khác.

### 17.7. Tự gọi `Bitmap.recycle` khi image loader còn dùng

**Sai:** giải phóng buffer đang được draw/cache/share. **Sửa:** để loader/GC quản quyền sở hữu; chỉ recycle tài nguyên bạn sở hữu duy nhất và hiểu mọi consumer.

### 17.8. Tự thêm nhiều cache cùng lúc

**Sai:** một memory cache của Coil, một `Map<String,Bitmap>` ở ViewModel, một singleton images map và một cache per Activity. **Sửa:** xác định một owner/policy, đo hiệu quả của cache hiện hữu trước khi thêm lớp mới.

### 17.9. Dùng cùng cache key cho thumbnail và full preview

**Sai:** load thumbnail mờ cho detail hoặc giữ 12 MP trong list. **Sửa:** key theo asset/version/size/transformation/color policy.

### 17.10. Dùng raw signed URL hoặc token làm key/log

**Sai:** dữ liệu nhạy cảm bị lưu vào cache filename/debug logs và URL đổi mỗi lần làm miss. **Sửa:** opaque stable asset ID + authorized cache partition; không log secrets.

### 17.11. Cache ảnh A rồi trả cho account B

**Sai:** cùng path/ID và stale request callback sau logout. **Sửa:** scoped caches, purge/cancel khi account switch, session-generation guard và backend authorization.

### 17.12. Xóa cache đồng nghĩa xóa ảnh chưa upload

**Sai:** pending original nằm trong cache có thể bị OS xóa hoặc bị clear khi pressure. **Sửa:** durable staging file và outbox riêng, retention theo ACK/policy.

### 17.13. Mỗi row tạo một download Task không hủy

**Sai:** scroll 120 rows sinh 120 requests/decodes, callback cũ hiển thị sai row. **Sửa:** image loader coalescing, cancellation, bounded queue và identity guard.

### 17.14. Prefetch toàn bộ ảnh gốc

**Sai:** tốn bandwidth, pin, đĩa và gây OOM trước khi user mở. **Sửa:** prefetch thumbnails gần viewport, điều chỉnh bằng measurement và network/power policies.

### 17.15. Decode ảnh ngay trên main/UI thread

**Sai:** một decode vài chục ms gây rớt frame. **Sửa:** loader/dispatcher off-main và giới hạn đồng thời; chỉ cập nhật UI trên đúng thread/actor.

### 17.16. Gắn request với Activity/UIViewController singleton

**Sai:** long-lived callback giữ view/context dẫn đến leak. **Sửa:** lifecycle-aware scope, yếu tham chiếu khi phù hợp, cancel listeners/Tasks, dùng app context cho tài nguyên cần dài hạn.

### 17.17. Không kiểm EXIF orientation và camera mirror

**Sai:** thumbnail xoay sai, developer sửa bằng cách tạo thêm full-size rotated bitmap. **Sửa:** dùng decoder thumbnail transform khi hỗ trợ, test orientation/mirrored fixtures.

### 17.18. Không giới hạn dimensions/encoded size từ nguồn không tin cậy

**Sai:** file được khai báo vài chục nghìn pixel theo mỗi chiều gây memory/time blow-up. **Sửa:** validate metadata/format/source length, decode bounding box có giới hạn, xử lý lỗi an toàn.

### 17.19. Đo một lần trên emulator rồi kết luận

**Sai:** không thấy crash trên emulator cao cấp, cho rằng máy RAM thấp ổn. **Sửa:** profiling cold/warm/pressure/restart trên device matrix, lặp thử với cùng synthetic fixtures.

### 17.20. Gọi GC hoặc clear all caches để “fix” leak

**Sai:** che retention path và làm app chậm vì decode lại. **Sửa:** tìm reference owner, sửa lifecycle; dùng eviction/policy có ngân sách, không xóa dữ liệu bền.

### 17.21. Trộn performance issue với data correctness

**Sai:** thumbnail hiện từ cache được hiểu là original file còn và upload đã thành công. **Sửa:** kiểm riêng cached preview, durable source, outbox và server ACK.

### 17.22. Không tính tới GPU/native memory

**Sai:** Java/Swift object heap thấp nhưng process vẫn vượt giới hạn. **Sửa:** xem native/graphics/VM metrics và render surfaces, tính peak transformations.

### 17.23. Không xóa observer/notification/Combine subscription

**Sai:** controller đã đóng vẫn giữ image callback và cache reference. **Sửa:** cancel subscriptions/Task handles và kiểm deinit/heap graph sau repeated navigation.

### 17.24. Xóa cache theo timer mà không xét phiên tài khoản và quyền

**Sai:** dữ liệu đã revoke còn tồn tại vì TTL chưa hết; hoặc cache bị xóa quá sớm khiến offline UX mất. **Sửa:** phân biệt TTL/permanent data/authorization revocation, explicit invalidation và test account switch.

## 18. Ma trận 64 ca kiểm thử bộ nhớ ảnh và cache

### 18.1. Cách sử dụng ma trận

Bộ `IMG-01` đến `IMG-64` gồm **unit tests, adapter tests, UI/device tests và security/release checks**. Mỗi case phải ghi: source file synthetic, dimensions, encoded format, device/scale, cache state, account scope, kết quả mong đợi, cleanup status và metric đo được khi thích hợp. Không yêu cầu mọi test phải chạy trên thiết bị; test thuật toán sample size nên chạy nhanh ở unit, còn native/GPU pressure cần device/instrumentation.

| ID | Điều kiện / thao tác | Kết quả mong đợi và bằng chứng | Tầng |
| --- | --- | --- | --- |
| IMG-01 | Tính raster 4032 × 3024 × 4. | **48.771.072 bytes ≈ 46,51 MiB**. | Pure unit |
| IMG-02 | Ảnh JPEG 2,4 MiB. | Không đồng nhất encoded bytes với decoded RAM. | Design |
| IMG-03 | 4032 × 3024 target 1008 × 756. | `computeSampleSize(...) == 4`. | Android unit |
| IMG-04 | Ảnh nhỏ hơn target. | Không upscale vô ích; sample factor 1. | Unit |
| IMG-05 | Target width/height bằng 0. | Reject input rõ ràng, không divide-by-zero. | Unit |
| IMG-06 | Pixel dimensions quá lớn theo policy. | Từ chối hoặc downsample an toàn; không OOM vô kiểm soát. | Decode integration |
| IMG-07 | 160 dp/pt ở density/scale 3. | Request khoảng 480 px, không 160 px. | UI/layout |
| IMG-08 | Ảnh 4:3 trong view crop 1:1. | Đúng content scale/crop, không méo tỷ lệ. | UI |
| IMG-09 | BitmapFactory đọc bounds trước. | Không tạo full bitmap chỉ để lấy kích thước. | Android integration |
| IMG-10 | Content URI không mở được lần hai. | Safe failure/copy-to-staging khi được phép; không crash. | Android storage |
| IMG-11 | Ảnh EXIF xoay 90°. | Preview orientation đúng. | Android/UI |
| IMG-12 | Ảnh front camera mirrored. | Preview không bị lật sai theo product policy. | Android/UI |
| IMG-13 | ImageDecoder API 28+ chọn target. | Không decode full nguồn khi không cần. | Android integration |
| IMG-14 | Transform cần CPU pixel access. | Allocator/config phù hợp; không đọc hardware bitmap sai. | Android/native |
| IMG-15 | Compose row recomposition 30 lần. | Không kích hoạt 30 full decodes cùng asset/variant. | Android Compose |
| IMG-16 | Coil/Glide cùng variant có cache hit. | Ít request/decode hơn và vẫn đúng ảnh. | Android loader |
| IMG-17 | Swift ImageIO local file 12 MP. | Thumbnail cạnh dài giới hạn; không giữ full raster. | iOS integration |
| IMG-18 | ImageIO thumbnail EXIF rotated. | Render đúng orientation/transform. | iOS/UI |
| IMG-19 | ImageIO nguồn không hợp lệ. | Typed failure/placeholder, không treo/crash. | iOS unit/integration |
| IMG-20 | iPhone view 160 pt × scale 3. | Target khoảng 480 px ngang khi 4:3. | iOS layout |
| IMG-21 | NSCache với cost limit 24 MiB. | Đo cache eviction/soft budget, không giả hard cap. | iOS/cache |
| IMG-22 | NSURL/URLCache không có decoded entry. | Decoder vẫn chạy theo policy, không lẫn HTTP hit với memory hit. | iOS/cache |
| IMG-23 | SwiftUI `.task(id:)` đổi asset. | Request cũ cancel/ignore, image mới chính xác. | iOS/UI |
| IMG-24 | UIKit cell reuse A→B. | Không hiển thị ảnh A vào cell B dù callback tới muộn. | iOS/UI |
| IMG-25 | Cache key cùng asset, size 160 vs 1008. | Hai variants khác hoặc reuse an toàn theo size policy. | Unit/cache |
| IMG-26 | Version/ETag đổi sau ảnh cập nhật. | Cache invalidated, không dùng bản cũ sai. | Cache integration |
| IMG-27 | Same key từ 10 views đồng thời. | Coalescing/single-flight khi có thể, không tải mười lần vô ích. | Loader concurrency |
| IMG-28 | Hai requests một ảnh, một view rời. | Không hủy consumer còn cần ảnh. | Concurrency |
| IMG-29 | Disk cache vượt budget. | LRU/eviction theo policy, không xóa durable source. | Disk integration |
| IMG-30 | TTL hết hạn khi offline. | Behavior rõ theo quyền/policy, không lấy cached data bị revoke trái phép. | Cache/UX |
| IMG-31 | Ảnh signed URL đổi token query. | Key ổn định theo asset/version và auth scope, không log secret. | Cache/security |
| IMG-32 | Memory cache miss nhưng disk encoded hit. | Decode lại từ local bytes, không tải mạng khi không cần. | Cache integration |
| IMG-33 | RecyclerView holder bind item khác. | Request cũ cancel và đúng new bound ID. | Android/UI |
| IMG-34 | Fragment `onDestroyView`. | ViewBinding/listener/reference được giải phóng. | Android lifecycle |
| IMG-35 | Activity recreation. | UI phục hồi qua IDs/cache, không giữ Activity cũ. | Android lifecycle |
| IMG-36 | Compose row rời composition. | Image request UI được hủy/cập nhật, không leak task. | Android lifecycle |
| IMG-37 | App Android nhận memory trim. | Evict preview/prefetch hợp lý, không xóa pending source. | Android pressure |
| IMG-38 | WorkManager upload khi UI đóng. | File/outbox bền, không cần ImageView/Bitmap. | Android background |
| IMG-39 | SwiftUI view biến mất. | Async image load hủy hợp lệ, stale result không apply. | iOS lifecycle |
| IMG-40 | UIKit controller deinit/reuse lặp. | Không retain cycle/subscription leak. | iOS ARC |
| IMG-41 | iOS NSCache evicted sau pressure. | View có thể load lại từ source/encoded cache. | iOS pressure |
| IMG-42 | BG URLSession upload sau scene background. | Source file còn, không phụ thuộc UIImage in memory. | iOS background |
| IMG-43 | Android Photo Picker URI hết quyền. | Safe error/permission path, không crash hoặc retry vô hạn. | Android storage |
| IMG-44 | iOS PhotosPicker trả file tạm. | Copy staged khi cần bền, không phụ thuộc temp URL lâu dài. | iOS storage |
| IMG-45 | Camera photo có EXIF GPS. | Metadata/log handling theo policy, không leak tọa độ. | Privacy |
| IMG-46 | User logout A/login B, cùng asset path. | Không trả bitmap/disk cache của A cho B. | Security |
| IMG-47 | Late A image callback sau B login. | Không apply A image vào B UI. | Security/concurrency |
| IMG-48 | Backend revoke quyền xem ảnh. | Cached-private content không còn được expose trái chính sách. | Security/contract |
| IMG-49 | Scroll 120 items cold cache. | Đo peak, decode count, bandwidth, frame latency. | Device benchmark |
| IMG-50 | Scroll cùng items warm cache. | Tỷ lệ cache hit hợp lý, ít network/decode thừa. | Device benchmark |
| IMG-51 | Open/close detail 30 lần. | Không tăng retained views/controllers vô hạn. | Memory leak test |
| IMG-52 | Two full-sized bitmap transforms đồng thời. | Peak được nhận diện, không vượt budget không kiểm soát. | Performance |
| IMG-53 | Decode trên main thread. | Test/trace phát hiện jank; chuyển off-main. | CPU/frame |
| IMG-54 | Prefetch cả list 120 originals. | Bị chặn bằng bounded queue/variant policy. | Performance |
| IMG-55 | Memory cache hit rate cao nhưng jank. | Điều tra GPU upload/transform/main work, không kết luận từ hit rate. | Profiling |
| IMG-56 | Thiết bị RAM thấp, memory warning/kill. | Cache evictable, dữ liệu nghiệp vụ khôi phục từ storage. | Device lifecycle |
| IMG-57 | App relaunch sau process kill. | Pending upload source/outbox còn theo contract. | Persistence |
| IMG-58 | Thử retry HTTP upload ba lần. | Không decode original thành bitmap ba lần khi chỉ stream bytes. | Offline integration |
| IMG-59 | Original staged file bị xóa khi trim. | Test fail, bảo vệ file nguồn đến ACK/retention rule. | Data integrity |
| IMG-60 | Xóa cache account A. | Không xóa user-owned photos; purge đúng account-owned previews. | Privacy/UX |
| IMG-61 | Test fixture rất lớn hoặc malformed. | Hạn chế encoded size/dimensions, typed failure không OOM. | Security/resource |
| IMG-62 | Log/metric về cache. | Chỉ allowlisted fields, không URL token/GPS/PII. | Privacy/CI |
| IMG-63 | CI parallel Android/iOS. | Fixture namespaces độc lập, cleanup không xóa file của run khác. | CI isolation |
| IMG-64 | Release-like low-memory device suite. | Đủ chất lượng ảnh, memory budget, UX và privacy theo mục tiêu. | Release |

### 18.2. Một fake có thể chứng minh được đến đâu?

| Assertion | Fake/image-loader mock có thể kiểm? | Bằng chứng cần thêm |
| --- | --- | --- |
| View không apply stale callback | **Có**: controllable deferred result + bound ID | Device/real loader smoke test |
| Cache key gồm scope/variant | **Có**: pure function/recording cache | Disk/memory implementation integration |
| Byte size tính đúng | **Có**: unit arithmetic | Profiler để đo actual footprint |
| BitmapFactory/ImageIO thực sự downsample | Không nếu chỉ stub typed preview | Adapter/platform decode test |
| NSCache evicts khi memory pressure | Fake không đủ; NSCache cũng không có hard guarantee | Real cache+device pressure observation |
| App sống sau process death | Không nếu chỉ RAM fake | File-backed storage/relaunch test |
| App không giữ GPU textures | Fake không đủ | Graphics/native profiling |
| Backend chỉ nhận một upload operation | Không từ UI thumbnail test | Outbox/network/backend idempotency tests |
| Cache không lộ tenant khác | Unit policy có thể kiểm một phần | Authenticated account-switch disk/network tests |

### 18.3. Test oracle phải phân biệt kết quả người dùng và số liệu

Ví dụ `IMG-24` không chỉ assert task A bị cancel mà phải assert **ảnh hiển thị sau cùng thuộc item B**. `IMG-51` không chỉ đo heap tại một thời điểm mà phải kiểm retained controllers/image references qua **nhiều lần điều hướng**. `IMG-57` không chỉ nhìn thumbnail vẫn có sau restart mà phải kiểm **original upload file/outbox**.

### 18.4. Test dữ liệu ác ý/ảnh bất thường có giới hạn rõ

Một test tài nguyên nên gồm:

- 1 × 1 pixel, very small image, source nhỏ hơn target.
- 4032 × 3024 JPEG/HEIF với orientation bình thường.
- EXIF rotate 90° và mirrored camera.
- PNG có alpha, ảnh transparent background.
- Animated image/ảnh nhiều frame nếu app hỗ trợ.
- File malformed/unsupported, file size lớn và khai báo pixel dimensions bất thường.
- URI/file bị revoke/missing, storage full, account scope mismatch.

Không phải loader nào cũng hỗ trợ AVIF/HEIC/HDR/animated WebP trên mọi OS version. Một feature không được hỗ trợ phải có **fallback/error UX rõ**, không được giả decoder sẽ luôn thành công chỉ vì extension hợp lệ.

### 18.5. Định nghĩa điều kiện thử để không tạo benchmark gây hiểu lầm

Khi chạy ma trận trên máy yếu:

1. Dùng ảnh synthetic giống nhau về dimensions/format (có thể thay nội dung để tránh mọi ảnh cache về cùng một bytes key).
2. Tách lần đầu cold và lần lặp warm.
3. Dùng cùng scrolling script/screen density/network conditions.
4. Ghi peak, retained object trend, decode operations, frame metrics và cache hit rate.
5. Phân biệt performance target định trước với số thu được; **không viết PASS trước khi đo**.
6. Dọn các files/test accounts và cancel tasks sau mỗi run.

## 19. Tình huống nghiệm thu: 25 thumbnails, một preview và upload ngoại tuyến

### 19.1. Yêu cầu sản phẩm và ngân sách ban đầu

Ứng dụng **FieldInspection Mobile** cần hiển thị danh sách 120 biên bản, mỗi biên bản có thumbnail 4:3. Người dùng mở chi tiết `INSP-204`, thêm một ảnh mới và Submit khi offline. Chỉ sau khi backend ACK, trạng thái upload mới chuyển sang hoàn tất. Nhóm muốn giới hạn **decoded memory cache xấp xỉ 24 MiB** trong cấu hình thử nghiệm, giảm jank khi cuộn và vẫn giữ file nguồn cho upload sau khi process bị kill.

**Đây là ngân sách giả định để thiết kế và đo, không phải kết quả benchmark hoặc cam kết toàn bộ process RSS/PSS không vượt 24 MiB.**

| Dữ kiện | Giá trị synthetic | Phạm vi |
| --- | --- | --- |
| Run | `run-image-042` | Cô lập fixture; không dùng production |
| Account/tenant | `INSPECTOR-A / TENANT-NORTH` | Có quyền với ảnh hiện trường A |
| Record/asset | `INSP-204 / ASSET-204` | DRAFT revision 7 |
| Số biên bản trong danh sách | **120** | Paging/list virtualization |
| Số thumbnails mong đợi trong memory working set | **25** | Bao gồm visible và prefetch theo fixture |
| Nguồn mỗi ảnh | **4032 × 3024** pixels, JPEG ~2,4 MiB | Kích thước nén chỉ giả định |
| UI thumbnail | **160 dp/pt × 120 dp/pt** | Density/scale **3**, target **480 × 360 px** |
| UI detail preview | **1008 × 756 px** | Raster 4 bytes/pixel |
| Decoded cache budget | **24 MiB** | Soft target dùng trong test, không bao gồm GPU/OS/decoder scratch |
| Operation upload | `OP-UPLOAD-204-1` | Stable across retry; không phải cache key |
| Network | OFFLINE → ONLINE → 503 → ACK | Mỗi giai đoạn test điều khiển |
| Fake clock | `2026-12-10T09:00:00Z` | Dùng TTL/fixture, không dùng đo decode duration |

**Bảo vệ tài khoản:** `TENANT-SOUTH` là tenant khác dùng trong negative test; không được đọc thumbnails A từ memory hoặc disk cache. Test file gốc thuộc app-owned staging directory và chỉ xóa theo policy sau ACK.

### 19.2. Tính toán working set, không quên density

Giải mã thumbnail ở 480 × 360 pixels (4 B/px):

\[
480\times360\times4 = 691\,200\ {\rm bytes}
\approx 0.659\ {\rm MiB}.
\]

Với **25 thumbnails**:

\[
25\times691\,200=17\,280\,000\ {\rm bytes}
\approx 16.48\ {\rm MiB}.
\]

Thêm một detail preview 1008 × 756:

\[
1008\times756\times4=3\,048\,192\ {\rm bytes}
\approx2.91\ {\rm MiB}.
\]

Tổng raster ước lượng:

\[
17\,280\,000+3\,048\,192
=20\,328\,192\ {\rm bytes}
\approx 19.39\ {\rm MiB}.
\]

**Còn khoảng 4,61 MiB trong ngân sách cache giả định 24 MiB** dành cho các entries/variants khác. Tuy nhiên đây là **ước lượng decoded memory cache**. Peak process còn UI/layout, encoded data, decoder buffers, GPU textures và file I/O. Khi có một ảnh gốc full decode 46,51 MiB xuất hiện tạm, ngân sách cache không ngăn process memory tăng vượt 24 MiB.

### 19.3. So sánh thiết kế sai và đúng

| Pipeline | Decoded raster 25 ảnh | Một preview | Tổng gần đúng |
| --- | ---: | ---: | ---: |
| **Sai:** tất cả 25 ảnh đều full 4032 × 3024 | 25 × 46,51 MiB | Có thể thêm 46,51 MiB | Vượt **1 GiB** dễ dàng |
| **Đúng về kích thước:** 25 × 480 × 360 | ~16,48 MiB | ~2,91 MiB | ~**19,39 MiB** |

Phép so này chỉ tính raster, **không chứng minh** thực tế image loader luôn giữ đủ 25 bitmaps hoặc đúng allocator. Nhưng chênh lệch đủ lớn để ưu tiên **downsampling trước các vi tối ưu khác**.

### 19.4. Đừng nhầm network budget với memory budget

Nếu mỗi JPEG gốc nén 2,4 MiB, 25 downloads có thể tải tổng **60 MiB encoded data** ngay cả khi loader downsample raster xuống 480 × 360. Nếu API có thumbnail variant được tạo từ backend với authorization và content version chính xác, có thể giảm bandwidth đáng kể. Cần test remote thumbnails có cùng privacy/access policy, không được lấy một public CDN URL vô kiểm soát để “tăng tốc”.

### 19.5. Kịch bản định thời trong test

| Mốc UTC giả | Hành động | Điều kỳ vọng |
| --- | --- | --- |
| **09:00:00** | Cold-launch, app đang OFFLINE, local preview cache được seed có quyền | Danh sách render placeholders, không crash |
| **09:00:10** | Cuộn 25 thumbnails ở 160 dp/pt, scale 3 | Decode target khoảng 480 × 360, memory budget được đo |
| **09:00:20** | Mở `INSP-204` detail | Preview 1008 × 756, không decode full 12 MP vô ích |
| **09:00:30** | Chọn ảnh mới, stage file gốc + thumbnail | File nguồn bền và outbox có op ID |
| **09:00:40** | Submit khi OFFLINE | Outbox pending, UI có thông báo chưa đồng bộ |
| **09:00:50** | Rời màn hình, đóng/khởi động lại process theo test | Image UI requests được cancel, file nguồn vẫn mở được |
| **09:01:00** | Mạng ONLINE, worker upload streaming từ staged file | Không cần Bitmap/UIImage của view |
| **09:01:10** | Backend trả 503 | Operation/file vẫn pending; retry giữ ID |
| **09:01:40** | Backend ACK sau retry | Local ACK được lưu; cleanup staging theo policy |
| **09:02:00** | Logout A, login B | Không reuse cached private previews của A |

Mốc giờ là **test script điều khiển**, không phải cam kết WorkManager/BGTaskScheduler sẽ chạy đúng từng giây trong sản phẩm. Với device E2E thực, dùng timeout/condition-based assertions và ghi timestamps quan sát.

### 19.6. Timeline bộ nhớ dự kiến

~~~mermaid
sequenceDiagram
    participant UI as UI List/Detail
    participant LOAD as Image Loader
    participant CACHE as Decoded Cache
    participant FILE as Durable File + Outbox
    participant WORK as Background Upload
    UI->>LOAD: Request 25 thumbnails at 480x360
    LOAD->>CACHE: Insert evictable variants
    CACHE-->>UI: 25 thumbnails (estimated 16.48 MiB)
    UI->>LOAD: Open detail preview 1008x756
    LOAD->>CACHE: Reuse/downsample 2.91 MiB preview
    UI->>FILE: Stage original file + upload operation
    UI-->>LOAD: View disappears; cancel UI-only requests
    Note over CACHE,FILE: Image cache may be evicted; file/outbox must persist
    WORK->>FILE: Reopen original as stream after restart
    WORK->>WORK: Retry stable operation ID if network fails
    WORK->>FILE: ACK and cleanup according to policy
~~~

### 19.7. Kotlin unit test cho ước lượng có giới hạn overflow

~~~kotlin
fun estimatedRasterBytes(
    width: Int,
    height: Int,
    bytesPerPixel: Int = 4
): Long {
    require(width > 0 && height > 0 && bytesPerPixel > 0)
    return Math.multiplyExact(
        Math.multiplyExact(
            width.toLong(),
            height.toLong()
        ),
        bytesPerPixel.toLong()
    )
}

// The calculations used by this case:
check(estimatedRasterBytes(480, 360) == 691_200L)
check(estimatedRasterBytes(1008, 756) == 3_048_192L)
check(
    estimatedRasterBytes(480, 360) * 25 +
        estimatedRasterBytes(1008, 756) ==
        20_328_192L
)
~~~

Đoạn `check` là minh họa trong test runner/Kotlin context; nếu dùng JUnit, đặt trong hàm `@Test`. `Math.multiplyExact` giúp phát hiện overflow thay vì tạo số âm im lặng. Đây vẫn là **raster estimate**: bitmap stride/pixel format, GPU/VM overhead và cache implementation cần đo riêng.

### 19.8. Các kiểm thử thực tế trong tình huống

**Unit:** tính sample/size, cache key gồm size/version/account, retry không đổi op ID, background upload không nhận Bitmap/UIImage.

**Android adapter/UI:** sample/Coil loader thực, Compose/RecyclerView scroll/rebind, lifecycle cancellation, Android Studio profiler trên emulator và máy thấp cấu hình.

**iOS adapter/UI:** ImageIO thumbnail thực, `NSCache` cost, SwiftUI/UIKit cancellation, Instruments peak/retention trên thiết bị.

**Storage/Backend:** original file sống qua process death, cache bị xóa không xóa outbox, backend enforce tenant và nhận stable upload operation, ACK dẫn tới cleanup đúng.

### 19.9. Mười sáu tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng PASS |
| --- | --- | --- |
| PERF-01 | Test fixture synthetic, scope đúng. | INSP-204, ASSET-204, tenant A, file/ID do harness quản. |
| PERF-02 | Decode size 4 B/pixel tính đúng. | Full image 46,51 MiB; preview 2,91 MiB. |
| PERF-03 | Thumbnail density 3 đúng target. | 160 dp/pt → khoảng 480 px, không dùng 160 px máy móc. |
| PERF-04 | 25 thumbnail decoded estimate rõ. | 17.280.000 bytes ≈ 16,48 MiB. |
| PERF-05 | Tổng preview + list trong cache budget mô hình. | 20.328.192 bytes ≈ 19,39 MiB, dưới 24 MiB giả định. |
| PERF-06 | Đo peak process riêng với cache estimate. | Profiler/OS report kèm device/build/baseline. |
| PERF-07 | Danh sách 120 items được lazy load/prefetch có giới hạn. | Không decode 120 originals, không unbounded requests. |
| PERF-08 | Scrolling/rebind không hiển thị sai ảnh. | Late callback A không ghi vào row B. |
| PERF-09 | Detail preview đúng orientation và chất lượng. | EXIF/scale/crop tests với image fixture. |
| PERF-10 | UI requests dừng đúng lifecycle. | Không giữ Activity/controller sau đóng màn hình. |
| PERF-11 | Original file/outbox sống sau process death. | File-backed storage/relaunch test; không phụ thuộc decoded cache. |
| PERF-12 | Upload streaming, retry vẫn cùng operation ID. | Không decode original 12 MP để chỉ gửi bytes. |
| PERF-13 | Cache trim không xóa pending upload. | 503/pressure rồi retry vẫn có source. |
| PERF-14 | Account switch không lộ private image. | Memory/disk cache và late callback đều scope đúng. |
| PERF-15 | Measurements trên ít nhất một device cấu hình thấp. | Cold/warm/pressure, latency/frames/peak được ghi; không bịa số PASS. |
| PERF-16 | Cleanup/policy/release review đầy đủ. | Test artifacts/file/cache được dọn, không log PII/URL secrets. |

### 19.10. Phân tích khi ngân sách bị vượt

Nếu thực nghiệm cho thấy cache estimate 19,39 MiB nhưng process peak tăng 140 MiB:

1. Kiểm có phải một/ hai bản **full-source raster 46,51 MiB** được tạo do một decode path khác không.
2. Xem GPU/native allocations và transformations có thêm buffers.
3. Kiểm concurrency: hai thumbnails batches load trùng, cache key không coalesce.
4. Kiểm image loader có giữ variants cũ sau account/viewport change.
5. So heap dump để tìm retained controllers/bitmap references.
6. Kiểm encoded Data/ByteArray được đọc nguyên vẹn và giữ trong RAM.
7. Lặp với prefetch disabled, target downsampled, transformations disabled **từng biến một** để cô lập nguyên nhân.

Không “fix” bằng xóa toàn bộ disk cache hoặc tắt ảnh ở mọi màn. Chọn nguyên nhân đo được và bảo đảm UX/accessibility/offline vẫn đúng sau sửa.

## 20. Bài tập độc lập: quản lý ảnh kiểm kê kho trên Android và iOS

### 20.1. Đề bài

Nhóm phát triển **StockCount Mobile** đang chuẩn bị phát hành phiên bản có ảnh sản phẩm trong danh sách kiểm kê. Trên một số máy RAM thấp, ứng dụng bị đóng khi người dùng cuộn nhanh rồi chụp thêm ảnh sản phẩm. Cần thiết kế image pipeline, giới hạn cache và vòng đời file/upload sao cho không làm mất dữ liệu kiểm kê ngoại tuyến.

**Đây là tình huống độc lập** với FieldInspection ở mục 19: không cộng số ảnh, cache budgets, bản ghi hay operation IDs của hai case với nhau.

### 20.2. Dữ kiện bắt buộc của bài tập

| Thuộc tính | Giá trị | Giải thích |
| --- | --- | --- |
| Run ID | `run-stock-280` | Dữ liệu synthetic, CI có namespace riêng |
| Tài khoản | `AUDITOR-C`, tenant `DEPOT-WEST` | Được xem ảnh kiểm kê |
| Tài khoản phủ định | `AUDITOR-D`, tenant `DEPOT-EAST` | Không được xem ảnh riêng tư của C |
| Phiếu | `COUNT-780`, status `OPEN`, revision 3 | User có thể thêm ảnh |
| Asset | `ASSET-780` | Ảnh sản phẩm nguồn |
| Số dòng dữ liệu | **80** items | Danh sách lazy/paging |
| Số thumbnails trong working set | **18** | Gồm visible và prefetch |
| Ảnh gốc | **4000 × 3000 px** | Giả sử raster 4 bytes/pixel |
| Tệp mã hóa | JPEG giả sử **3,1 MiB** | Không đại diện mọi ảnh |
| Thumbnail UI | **180 dp/pt × 135 dp/pt** | Device scale/density **2**, target 360 × 270 px |
| Detail preview | **1200 × 900 px** | Không cần full source nếu chỉ xem preview |
| Cache budget mục tiêu | **16 MiB decoded images** | Chỉ là soft budget cho thử nghiệm |
| Operation ID | `OP-UPLOAD-780-1` | Bền qua retry upload |
| Network | OFFLINE → ONLINE → HTTP 503 → success | Script kiểm soát trong test |
| Fake UTC clock | `2026-12-12T14:00:00Z` | Dùng TTL/fixture, không đo CPU duration |

Giả định: original file đã chọn phải còn để upload sau process restart; cache thumbnail có thể bị xóa bất kỳ lúc nào. Backend có contract idempotent cho `OP-UPLOAD-780-1`. Test negative với account D dùng **fixture/backend authorization thật ở sandbox** khi cần kiểm quyền, không chỉ fake repository.

### 20.3. Các câu hỏi tính toán

1. Ảnh 4000 × 3000 ở 4 B/px chiếm bao nhiêu **bytes** và **MiB** sau decode?
2. Thumbnail 180 dp/pt ở scale 2 cần bao nhiêu **pixel** mỗi chiều?
3. Một thumbnail sau decode tốn bao nhiêu bytes/MiB?
4. **18 thumbnails** tốn bao nhiêu bytes/MiB?
5. Một detail preview 1200 × 900 tốn bao nhiêu bytes/MiB?
6. Tổng 18 thumbnails + một preview có nằm dưới **16 MiB** decoded budget không? Còn lại bao nhiêu?
7. Nếu `BitmapFactory inSampleSize=2` với nguồn 4000 × 3000, bitmap tạo ra gần kích thước nào? Nó đã đúng target 1200 × 900 chưa?
8. Nếu một lần resize tạo bản full-res thứ hai, peak raster tối thiểu của hai copies gần bao nhiêu?
9. Tệp JPEG 3,1 MiB có làm câu trả lời về decoded RAM thay đổi không? Vì sao?
10. Nếu tải đủ 18 tệp gốc mã hóa, ước lượng tổng **network bytes encoded** theo giả định là bao nhiêu MiB?

Không nhầm `MB (10^6 bytes)` và `MiB (2^20 bytes)`; ghi rõ đơn vị trong bài giải.

### 20.4. Nhiệm vụ thiết kế hệ thống

1. Vẽ sơ đồ **list/detail UI → image loader → decoded cache → encoded disk cache → file/HTTP source**.
2. Tách một nhánh **original file → durable outbox → WorkManager/background URLSession → server**.
3. Chọn cache key có **asset ID, version, pixel size, crop/transform và account scope**; không chứa raw signed URL/token.
4. Viết unit test cho hàm tính raster bytes có kiểm overflow.
5. Viết helper Android tính sample factor; xác định khi nào `ImageDecoder.setTargetSize` phù hợp hơn.
6. Dùng `BitmapFactory inJustDecodeBounds` hoặc `ImageDecoder` để tạo thumbnail local file; xử lý nguồn lỗi.
7. Tạo một danh sách Compose có stable item key và image loader request theo bounds đã đo.
8. Thiết kế một Fragment/View test bảo đảm `ImageView` của row cũ không giữ ảnh khi holder tái sử dụng.
9. Viết ImageIO thumbnail helper cho iOS dùng `CGImageSourceCreateThumbnailAtIndex`.
10. Dùng `NSCache<NSString, UIImage>` với cost estimate và account-scoped key; giải thích vì sao budget không hard.
11. Thiết kế SwiftUI `.task(id:)` hoặc UIKit imageTask cancellation, kiểm callback cũ không ghi sai row.
12. Với Photo Picker, xác định lúc nào cần copy file tạm/Content URI sang app-owned staging file.
13. Tạo cache TTL/versioning policy và xử lý ảnh đã bị server revoke quyền.
14. Thiết kế prefetch priority: 18 thumbnails gần viewport, không tải 80 originals cùng lúc.
15. Thiết kế test offline: user thêm ảnh, background upload chạy sau restart dù memory cache trống.
16. Thiết kế test HTTP 503 rồi success: retry cùng `OP-UPLOAD-780-1`, không decode original thành bitmap mỗi lần.
17. Thiết kế test account switch: AUDITOR-C logout/D login, callback ảnh C đến muộn không được render trong D.
18. Viết plan benchmark cold/warm/pressure trên một Android low-memory device và một iPhone/iPad phù hợp.
19. Đề xuất ít nhất **20 test cases** chia unit decode, Android/iOS adapter, lifecycle, storage/permission, privacy và UX.
20. Nêu cách đọc memory charts: phân biệt heap leak, peak decode và GPU/native memory.
21. Viết checklist cleanup đúng **test-owned** cache/files/Tasks/network fixtures, không xóa file user-owned hoặc pending-upload tùy tiện.
22. Viết ADR ngắn về việc chọn **một image loader/cache owner**, ngân sách decoded cache và chiến lược multi-account.

### 20.5. Các mốc thời gian của kịch bản

| Thời điểm UTC giả | Sự kiện | Điều phải còn/đúng |
| --- | --- | --- |
| **14:00:00** | Seed danh sách 80 items, chưa có image cache | App khởi động ổn |
| **14:00:10** | Scroll 18 thumbnails (scale 2) | Có preview đúng mục tiêu, không 18 full decodes |
| **14:00:20** | Mở COUNT-780 detail | Preview phù hợp target 1200 × 900 |
| **14:00:30** | User chọn ảnh nguồn mới, app stage upload offline | Original file + outbox tồn tại |
| **14:00:40** | User rời màn hình | UI request cancel, durable upload không mất |
| **14:01:00** | Process restart, network ONLINE | Loader có thể reload thumbnail, worker đọc original từ file |
| **14:01:10** | HTTP 503 | Giữ source/op ID và retry theo policy |
| **14:01:40** | HTTP success/ACK | Canonical state cập nhật, cleanup source theo retention |
| **14:02:00** | AUDITOR-C logout/D login | Không có private thumbnail của C ở UI/cache D |

Mốc thời gian chỉ là **test-controlled script**, không phải OS scheduler SLA. Với WorkManager/iOS background transfers thực, test cần wait condition và có timeout; force-stop/force-quit có behavior riêng theo OS và không nên gom vào “process restart” đơn giản.

### 20.6. Gợi ý tự đối chiếu phép tính

**Đáp án số học cho mục đích tự kiểm:**

| Đại lượng | Giá trị đúng |
| --- | --- |
| Full 4000 × 3000 × 4 | **48.000.000 bytes ≈ 45,78 MiB** |
| Thumbnail target trên scale 2 | **360 × 270 px** |
| Một thumbnail × 4 B/px | **388.800 bytes ≈ 0,371 MiB** |
| 18 thumbnails | **6.998.400 bytes ≈ 6,67 MiB** |
| Detail 1200 × 900 × 4 | **4.320.000 bytes ≈ 4,12 MiB** |
| Tổng 18 + detail | **11.318.400 bytes ≈ 10,79 MiB** |
| Budget 16 MiB = 16.777.216 B, dư | **5.458.816 bytes ≈ 5,21 MiB** |
| inSampleSize 2 nguồn 4000 × 3000 | Xấp xỉ **2000 × 1500 px**, vẫn lớn hơn target 1200 × 900 |
| Hai bản full source đồng thời | **96.000.000 bytes ≈ 91,55 MiB** |
| 18 encoded files × 3,1 MiB | **55,8 MiB** truyền tải giả định |

Các kết quả này **chưa** tính row alignment, extra transforms, GPU textures, encoded buffers, OS cache, thumbnails của items khác hoặc control overhead. Vì vậy một cache mục tiêu 16 MiB chỉ có ý nghĩa khi được kiểm bởi profiling và không suy thành toàn bộ process memory.

### 20.7. Gợi ý tự đối chiếu các tình huống

**Scroll rất nhanh:** visible row được ưu tiên; requests offscreen bị cancel/giảm ưu tiên; callback cũ không ghi sai image vào row mới. Image decode dựa target pixels, không dựa kích thước JPEG nén.

**Sau process restart:** memory cache có thể rỗng mà tính năng vẫn đúng vì metadata, original file và outbox được lưu bền. Nếu thumbnail vẫn có nhờ disk cache nhưng file original đã mất, **upload vẫn là lỗi**.

**HTTP 503:** source file không bị xóa, operation ID không đổi; retry có giới hạn và không tạo full Bitmap/UIImage nếu chỉ upload encoded bytes.

**Account switch:** purge/cancel scope C theo policy; cache D không được trả ảnh riêng tư của C; backend vẫn phải tự kiểm quyền. Nếu account D nhìn thấy thumbnail C offline, đó là **security regression**, không chỉ vấn đề memory cache.

**Memory warning:** trim evictable thumbnails/prefetch và cho phép reload; không xóa outbox/file nguồn pending upload. **Memory leak:** phải tìm retained owner/reference path, không chữa bằng gọi GC mỗi lần quay lại màn hình.

### 20.8. Câu hỏi tự kiểm tra

1. Vì sao 3,1 MiB JPEG không có nghĩa 3,1 MiB bitmap?
2. Khi nào nên đo target bằng dp/pt và khi nào phải chuyển sang pixels?
3. Tại sao GPU memory không nhất thiết phản ánh trong Java heap/Swift object size?
4. `BitmapFactory.inJustDecodeBounds` giúp điều gì?
5. `ImageDecoder.setTargetSize` khác bước scale bitmap sau decode như thế nào?
6. `kCGImageSourceThumbnailMaxPixelSize` có vai trò gì trên iOS?
7. Khi nào `UIImage(contentsOfFile:)` chưa phải cách giải quyết thumbnail tối ưu?
8. `NSCache.totalCostLimit` có bảo đảm app không vượt memory budget không?
9. Encoded cache và decoded cache khác mục tiêu?
10. Vì sao cache key cần requested size, version và transform?
11. Vì sao private cache nên phân vùng theo account?
12. Vì sao một signed HTTP URL không nên dùng nguyên dạng làm tên file cache/log?
13. Khi một row reuse, cancellation thôi có đủ ngăn stale callback không?
14. `rememberSaveable` có phù hợp giữ một bitmap 12 MP không?
15. Tại sao image loader nên tồn tại lâu hơn cell nhưng không giữ view?
16. Khi nào OS có thể kill app dù không có memory warning callback?
17. Vì sao pending-upload file không nên nằm trong cache có thể bị OS purge?
18. Vì sao một lần HTTP retry không nên load toàn bộ original vào UIImage?
19. Tại sao cache hit rate cao không đủ chứng minh UI cuộn mượt?
20. Phải đo cold/warm tests khác nhau thế nào?
21. Heap dump và GPU/VM tracking giúp trả lời những câu hỏi gì khác nhau?
22. Sau khi xóa private cache A, có cần backend authorization cho B không?
23. Nếu decoder gặp ảnh cực lớn/bị lỗi, phản ứng đúng nên như thế nào?
24. Một memory budget và một data-retention policy có thể thay thế nhau không?

## 21. Runbook chẩn đoán: ảnh mờ, cuộn giật, memory spike và upload thất bại

### 21.1. Từ lời phàn nàn đến giả thuyết có thể bác bỏ

Khi người dùng nói “ảnh hiện trường làm app chậm”, đừng lập tức tăng cache hoặc giảm chất lượng toàn hệ thống. Chẩn đoán theo bảng:

| Triệu chứng | Những nguyên nhân cần xét | Thử nghiệm phân biệt |
| --- | --- | --- |
| Thumbnail mờ | Target pixels sai do quên density/scale; reuse bản thumbnail quá nhỏ | So intrinsic decoded size vs display px, cache key variant |
| Danh sách giật khi cuộn | Decode/network on main, transform lặp, GPU upload, cache thrash | CPU/frame trace + decode timeline + cold/warm |
| RAM tăng ngay khi mở detail | Full 12 MP decode, hai bản copy khi crop/rotate, zoom texture | Allocation/native/GPU timeline, thử downsample trước |
| RAM không giảm sau đóng màn | Cache giữ có chủ ý hoặc Activity/controller leak | Repeated navigation + retained reference graph |
| App bị OS kill trên máy yếu | Peak image decode/concurrency/graphics vượt khả năng | Low-memory device + OS report + peak trace |
| Ảnh của row A hiện ở row B | Callback tới muộn, cell reuse không cancel/guard identity | Deferred mock image loader + rapid scroll |
| User B thấy ảnh của A | Cache partition sai, stale response sau logout | Cross-account memory/disk test; backend auth test |
| Offline thấy thumbnail nhưng upload lỗi | Original staged file không còn, URI permission hết hạn | File existence/readability/outbox DB test |
| Tải lại ảnh liên tục | Cache key không ổn định, URL ký số đổi, TTL/eviction quá nhanh | Cache hit/miss instrumentation và request IDs |
| Ảnh lệch xoay | EXIF orientation/mirror không được áp | Fixture rotate/mirror + UI test |

Mỗi giả thuyết phải đi cùng **phép đo hoặc test có thể phủ định**. Đừng xem mọi tăng RAM là leak hoặc mọi cache miss là bug; chính sách bảo mật/TTL có thể chủ động loại entry.

### 21.2. Bước 1 — thiết lập dữ liệu tái hiện tối thiểu

~~~text
Device and app:
  Android API/brand/RAM or iOS version/device/scale
  app build and debug/release-like profile

Synthetic fixture:
  runId, test-safe accountScope
  exact image format, encoded file size, width x height
  list item count and prefetch count
  cold/warm cache state, screen density/scale
  network mode, OS lifecycle setup

Repro:
  list cold load -> scroll -> open detail -> back
  repeat -> background -> process recreate -> account switch
~~~

Không sao chép ảnh khách, địa chỉ hiện trường, EXIF GPS hay signed URLs vào bug report công khai. Dùng assets synthetic và namespace test; nếu sự cố chỉ xảy ra với file production cụ thể, cần quy trình thu thập **được phép, bảo mật và tối thiểu hóa dữ liệu**.

### 21.3. Bước 2 — so sánh encoded, decoded, GPU và native

Lập bảng từng variant:

| Asset/variant | Source px | Render px | Encoded size | Decoded estimate | Owner |
| --- | --- | --- | --- | --- | --- |
| Test camera source | 4032×3024 | Không render full | ~2,4 MiB | ~46,51 MiB nếu full decode | Durable file |
| List thumbnail | Cùng source | 480×360 | Tùy variant HTTP/disk | ~0,659 MiB | Evictable image loader cache |
| Detail preview | Cùng source | 1008×756 | Tùy source/cache | ~2,91 MiB | UI + bounded cache |
| GPU/compositing | Renderer quyết định | Theo display | N/A | **Phải đo**, không suy chính xác từ công thức | OS/renderer |

Nếu chỉ Java heap báo 40 MiB nhưng PSS lớn hơn nhiều, điều tra native/graphics/VM allocations. Nếu cache dự kiến 24 MiB nhưng peak process 140 MiB, tìm full-size buffer và overlapping transforms trước khi tăng budget.

### 21.4. Bước 3 — cô lập đường decode đắt

Tạm thử lần lượt trên **test build**:

1. Giữ số items nhưng thay ảnh bằng thumbnail đã downsample sẵn.
2. Tắt low-priority prefetch, giữ visible requests.
3. Đổi full decode thành `ImageDecoder/ImageIO` với target size.
4. Giảm số concurrent decodes/requests.
5. Bỏ một transform blur/rotate đắt nếu có, vẫn kiểm orientation.
6. So memory/frame metrics theo cùng device và script.

Mỗi lần chỉ thay **một biến chính**, tránh thay cache, network và UI layout cùng lúc rồi không biết nguyên nhân được cải thiện ở đâu.

### 21.5. Bước 4 — kiểm request và lifecycle

Nếu ảnh sai khi scroll:

- Ghi item ID đang bind và request generation (opaque/test-safe).
- Test response A được giữ lại đến sau khi holder đã bind B.
- Kiểm request A đã được cancel/ignored và cuối cùng chỉ ảnh B được render.
- Kiểm SwiftUI `.task(id:)`/UIKit `prepareForReuse`/Compose loader lifecycle.
- Kiểm app switch account trong lúc ảnh A đang tải.

**Đừng** dùng `sleep(5 seconds)` để “tránh race” hoặc đổi selector sang row thứ nhất. Sửa ownership/identity/conditional application.

### 21.6. Bước 5 — kiểm file tồn tại và quyền

Nếu thumbnail vẫn có nhưng upload thất bại:

1. Kiểm **staging file** app-owned có tồn tại và mở đọc được sau restart không.
2. Kiểm Content URI/Photos file access/permission có còn theo OS contract.
3. Kiểm DB outbox row, operation ID và account scope.
4. Kiểm streaming network adapter có nhận bytes khi worker chạy hay không.
5. Kiểm backend ACK; không xóa source dựa trên việc UI render thumbnail.
6. Kiểm cleanup rule không chạy trước ACK hoặc xóa nhầm file của run khác.

Đây là vấn đề **data integrity và tài nguyên**, không giải quyết bằng tăng decoded memory cache.

### 21.7. Bước 6 — sửa lỗi và bảo vệ bằng hồi quy

Một fix tốt có:

- Root-cause đủ cụ thể: ví dụ “Coil request key không có asset version” hoặc “cell callback không kiểm bound ID”.
- Đo baseline/after với cùng synthetic fixtures.
- Test đúng tầng: pure unit cho size/key, adapter cho decoder, UI cho reuse, device cho peak/pressure, backend cho authorization/upload.
- Review chất lượng ảnh, orientation, accessibility và offline behavior sau tối ưu.
- Không log PII/raw signed URL hoặc tạo memory spike mới do diagnostics.
- Cleanup test-owned cache/files/tasks khi hoàn tất.

### 21.8. Mẫu bug report có thể hành động

~~~text
Title:
  Album thumbnails allocate full 12 MP bitmaps during fast scroll

Environment:
  Android test device 3 GiB RAM, density 3, app debug-build-X
  (or iOS model/OS/scale under test)

Fixture:
  run-image-042, 120 synthetic records
  each source 4032x3024, JPEG ~2.4 MiB
  target list 160dp x 120dp -> 480x360 px

Expected:
  bounded thumbnail decode/cache, smooth list scroll
  durable original upload independent of UI

Observed:
  profiler shows repeated full-resolution allocations
  peak exceeds agreed baseline; dropped frames observed

Hypothesis:
  loader request uses source dimensions, not target bounds

Falsification:
  same fixture with target-size decode
  compare allocations/frames/cache keys

Regression:
  adapter thumbnail size test
  list rapid-scroll and process-restart test

Cleanup:
  only test-owned images/cache/outbox resources removed
~~~

Đây là **mẫu báo cáo**, không phải một số liệu profiler đã đo thật; không tuyên bố PASS nếu chưa chạy trên thiết bị. Với security/cache leak, xử lý theo quy trình incident/permission riêng và không chia sẻ dữ liệu khách.

## 22. Checklist phát hành và tài liệu tra cứu

### 22.1. Dung lượng ảnh và decode

- [ ] Mọi UI image variant có target size bằng **pixels**, đã xét density/scale, crop và aspect ratio.
- [ ] Không giải mã ảnh 12 MP chỉ để render thumbnail vài trăm pixel.
- [ ] Đã tính nguồn 4 B/px (hoặc format thực) cùng ít nhất một kịch bản worst-case.
- [ ] Có kiểm EXIF orientation, mirrored camera, alpha, animated/unsupported formats theo yêu cầu.
- [ ] Có giới hạn source dimension, encoded bytes, error handling cho malformed/huge images.
- [ ] Decode/transform nặng không chặn main thread/main actor.
- [ ] Đã xét peak do ảnh trước/sau crop/rotate, GPU texture và scratch buffer.
- [ ] Không sử dụng `Bitmap.recycle` cho shared/cached bitmap không thuộc sở hữu riêng.
- [ ] Chất lượng thumbnail được kiểm trên thiết bị density/scale cao, không chỉ emulator thấp.
- [ ] Với ảnh zoom lớn, có strategy preview/tiles/multi-resolution thay vì full decode mọi lúc.

### 22.2. Android

- [ ] `BitmapFactory.Options.inJustDecodeBounds` / `inSampleSize` hoặc `ImageDecoder.setTargetSize` dùng đúng tình huống.
- [ ] `ImageDecoder` chỉ dùng trên API được hỗ trợ; có fallback hoặc loader phù hợp cho OS cũ.
- [ ] Code decode chạy ngoài main thread, có cancellation/error handling.
- [ ] Coil/Glide/ImageLoader được cấu hình đúng phiên bản và fetcher cho URI/file/network.
- [ ] Compose list dùng stable item keys; không decode trong composable body khi recomposition.
- [ ] Không đưa `Bitmap` vào `Bundle/SavedStateHandle/rememberSaveable`.
- [ ] RecyclerView holder hủy/replace request cũ, reset placeholder và kiểm item identity.
- [ ] Fragment `onDestroyView` giải phóng binding/view-owned callbacks; không giữ Activity trong singleton.
- [ ] App xử lý memory trim bằng cache policy phù hợp, không phụ thuộc callback luôn chạy.
- [ ] WorkManager upload mở durable original file/stream, không lấy Bitmap từ Activity.
- [ ] Content URI grants và file permissions được kiểm cho trường hợp upload sau process restart.
- [ ] Android Studio profiling/heap/native-graphics diagnostics bao phủ cả máy RAM thấp.

### 22.3. iOS

- [ ] ImageIO `CGImageSourceCreateThumbnailAtIndex` với max pixel size được dùng cho preview lớn khi cần.
- [ ] File/source access, EXIF orientation/transform, màu sắc và lỗi decoder có test.
- [ ] `UIImage` không bị giữ vô hạn trong long-lived view/controller chỉ vì muốn cache.
- [ ] `NSCache` cost/limit được hiểu là soft hints, không cam kết hard cap.
- [ ] `URLCache` (encoded HTTP) được phân biệt với decoded UIImage cache.
- [ ] SwiftUI `.task(id:)` gắn với view identity; loader tôn trọng cancellation.
- [ ] UIKit reusable cells reset image/task/ID khi bind/reuse; không leak closure/controller.
- [ ] ImageIO/file decode nặng không chạy trên main actor.
- [ ] PhotosPicker/file-transfer tạm có chính sách copy-to-durable staging nếu cần background upload.
- [ ] Background URLSession/BGTaskScheduler không phụ thuộc một UIImage sống trong RAM của scene.
- [ ] Instruments/Memory Graph đo Allocations, Leaks, VM và frames trong cold/warm/repeat flows.
- [ ] iPad multiple windows/detail viewers và Dynamic Type được thử theo yêu cầu sản phẩm.

### 22.4. Cache và quyền riêng tư

- [ ] Cache layers có owner rõ: HTTP/disk encoded, decoded memory, GPU/render và business storage.
- [ ] Key gồm asset/version/size/transformation; đúng account/tenant scope khi ảnh riêng tư.
- [ ] Không dùng raw bearer token, email, tọa độ hoặc signed URL query làm key/log/file name.
- [ ] Có cache invalidation khi content revision đổi, permission revoked hoặc logout theo policy.
- [ ] Disk cache có TTL/retention/budget, không là nơi giữ **bản duy nhất** của pending-upload file.
- [ ] Memory cache có eviction policy, không giữ mọi full-resolution image không giới hạn.
- [ ] Repeated requests có request coalescing/deduplication khi cần và cancellation đúng consumer.
- [ ] Khi app về background, giảm UI-only prefetch nhưng không hủy durable business operation.
- [ ] User-owned photos không bị xóa bởi lệnh “clear cache” thiếu phân biệt.
- [ ] OS backup/data protection/encryption và app private storage được review cho nguồn nhạy cảm.
- [ ] Account A logout/login B không trả private image của A từ memory/disk cache.
- [ ] Backend vẫn kiểm authorization, không dựa vào cache key như một cơ chế bảo mật.

### 22.5. Hiệu năng và độ ổn định

- [ ] Có baseline/mục tiêu **decoded cache budget**, tách khỏi toàn process peak.
- [ ] Theo dõi cold/warm image latency, cache hit/miss, decode count, frame drops và peak RAM.
- [ ] Có device thử nghiệm cấu hình thấp, không chỉ máy/emulator mạnh.
- [ ] Đã thử scroll nhanh, item reuse, detail open/close nhiều lần, orientation/layout change.
- [ ] Đã thử memory trim/pressure và app process relaunch theo OS policy.
- [ ] Đã thử nguồn lớn/malformed, encoder/decoder errors, revoked URI/file missing.
- [ ] Image prefetch có concurrency limit, ưu tiên visible items và giảm khi memory/network pressure.
- [ ] Không dùng `System.gc()` hoặc clear all caches để che leak.
- [ ] Leak checks phân biệt cached retention có chủ ý với retained views/controllers bất thường.
- [ ] Tối ưu có phép đo trước/sau cùng build/device/fixture và không giảm độ chính xác nghiệp vụ.

### 22.6. Offline upload, test và CI

- [ ] Source file cần upload được stage trong app-owned durable storage đúng policy.
- [ ] Outbox lưu stable operation ID/asset reference và không dựa vào view-owned image object.
- [ ] Retry HTTP/OS work không tạo bản full decoded raster khi chỉ cần stream file bytes.
- [ ] Original file chỉ cleanup sau ACK/retention/auth policy, không vì decoded cache bị evict.
- [ ] Process death/restart vẫn mở nguồn upload được; lỗi quyền/file missing có recovery UX.
- [ ] 401/403/409/429/503 và timeout được phân loại theo API contract khi upload.
- [ ] Test double kiểm key/priority/cancellation; integration test kiểm decoder/cache/file thật.
- [ ] Backend contract test xác minh tenant authorization/idempotency, không suy từ thumbnail UI.
- [ ] CI dùng synthetic fixtures và namespace theo run/worker/case, dọn **chỉ** test-owned resources.
- [ ] Không log PII, EXIF GPS, raw upload payload, access tokens hoặc signed URL secrets.
- [ ] Kết quả được báo là **đã đo/đã thử** hay **giả định để thiết kế**, không trộn lẫn.

### 22.7. Bảng quyết định nhanh

| Câu hỏi | Nên kiểm/đổi ở đâu |
| --- | --- |
| Thumbnail quá tốn RAM? | Pixel target/downsample + decoded memory profiler |
| Ảnh mờ ở màn density 3? | dp/pt→px target, cache variant key/scale |
| Cuộn giật? | Decode main thread, concurrency, GPU upload, frame metrics |
| Mở/đóng detail làm RAM tăng mãi? | Retained references/heap/ARC graph, cancellation |
| Image sai row sau scroll? | Bound asset ID, request generation, cell reuse |
| Reload mất ảnh offline? | Encoded disk cache/original staging; không suy từ RAM cache |
| Background upload mất file? | Content URI permission, durable staging, outbox retention |
| User B thấy ảnh user A? | Cache partition/logout purge/callback guard/backend auth |
| Image cache 24 MiB nhưng process >100 MiB? | Temporary full decodes, native/GPU/other caches |
| Cache hit thấp? | Key/version/TTL/budget và working set; không tự tăng RAM vô hạn |
| Cache hit cao nhưng scroll vẫn giật? | Decode transforms, rendering, main I/O, GPU/CPU timeline |
| Ảnh bị xoay sai? | EXIF transform, camera mirror, ImageIO/ImageDecoder pipeline |

### 22.8. Các vấn đề đặc thù khi dùng công nghệ đa nền tảng

Đối với **Kotlin Multiplatform**, shared code có thể mô tả image IDs, cache keys, lifetime policy và retry/upload business logic; Android/iOS actual image decode và cache memory/graphics vẫn có backend platform-specific cần đo riêng.

Đối với **Flutter**, image providers/ImageCache và engine graphics có memory behavior riêng; cần áp đúng target decode/cache dimensions, quản lý widget lifecycle và kiểm memory native/GPU, không mặc định Dart heap cho thấy mọi textures. Các plugin camera/photo cần quyền/stream/file lifetime riêng.

Đối với **React Native**, JS component/caching logic không thay được image loader native và GPU render resource lifecycle; UI virtualization, request cancellation và account partition phải được test cả ở native modules khi liên quan.

**Tiêu chí lựa chọn framework:** có hỗ trợ decode theo target px, cache phân vùng an toàn, cancellation/lifecycle, debug/profiling đến native layers và background upload bền không? Không chọn chỉ vì một thư viện có `Image(...)` hoặc API preload đơn giản.

### 22.9. Tài liệu tham khảo

Khi áp dụng trong dự án, kiểm phiên bản Android SDK/AndroidX, Coil/Glide, Xcode/Swift/iOS và quyền media hiện hành trên môi trường triển khai; API có thể khác tùy OS và thư viện:

- [Android Developers — Loading large bitmaps efficiently](https://developer.android.com/topic/performance/graphics/load-bitmap)
- [Android Developers — ImageDecoder](https://developer.android.com/reference/android/graphics/ImageDecoder)
- [Android Developers — BitmapFactory.Options](https://developer.android.com/reference/android/graphics/BitmapFactory.Options)
- [Android Developers — Memory management](https://developer.android.com/topic/performance/memory)
- [Android Developers — Profiling memory usage](https://developer.android.com/studio/profile/memory-profiler)
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker)
- [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started)
- [Coil — Image loading for Android and Compose](https://coil-kt.github.io/coil/)
- [Apple Developer — ImageIO](https://developer.apple.com/documentation/imageio)
- [Apple Developer — NSCache](https://developer.apple.com/documentation/foundation/nscache)
- [Apple Developer — AsyncImage](https://developer.apple.com/documentation/swiftui/asyncimage)
- [Apple Developer — PhotosUI](https://developer.apple.com/documentation/photosui)
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [Apple Developer — AVAssetImageGenerator](https://developer.apple.com/documentation/avfoundation/avassetimagegenerator)
- [Apple Developer — Instruments](https://developer.apple.com/tutorials/instruments)

### 22.10. Kết luận

**Ghi nhớ:** quản lý ảnh trên Android/iOS bắt đầu từ **kích thước pixel sau decode**, không phải kích thước JPEG/HEIF/WebP đã nén. Với nguồn 4032 × 3024, chỉ một bitmap 4 B/px đã gần **46,51 MiB**; việc chọn thumbnail theo density/scale trước khi decode có thể giảm rất nhiều peak RAM. Hãy dùng **BitmapFactory/ImageDecoder/Coil hoặc Glide** phù hợp trên Android; **ImageIO/NSCache/SwiftUI/UIKit image pipeline** phù hợp trên iOS. Cache phải có **key đúng variant, account scope, ngân sách và eviction**, còn **file gốc/outbox để upload ngoại tuyến** phải có vòng đời bền riêng. Giảm prefetch, hủy yêu cầu UI khi view biến mất và không apply callbacks đến muộn vào item/account khác. Khi gặp jank, OOM hoặc ảnh sai, **đo peak, decode count, retained objects, GPU/native memory và frame metrics** trước khi sửa; kết hợp unit, adapter, device và backend tests. Tối ưu thành công là khi ảnh đủ sắc nét, cuộn mượt, không rò dữ liệu, không mất upload và ứng dụng vẫn khôi phục được sau áp lực bộ nhớ hoặc process restart.
