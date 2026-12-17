# Nén, thay đổi kích thước và quản lý metadata ảnh

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kích thước điểm ảnh**, **dung lượng tệp**, **bộ nhớ bitmap sau giải mã**, **tỉ lệ khung hình**, **crop**, **chất lượng mã hóa** và **metadata**; không đánh đồng “giảm quality” với “giảm số pixel”.
2. Thiết kế pipeline nhận ảnh từ camera/photo picker → **kiểm tra nguồn và metadata** → giải mã theo kích thước mục tiêu → xử lý hướng/khung hình/màu sắc → chọn định dạng và mã hóa → xác minh đầu ra → lưu ngoại tuyến/tải lên.
3. Chọn JPEG, PNG, HEIF/HEIC, WebP hoặc các định dạng khác theo **loại ảnh, alpha, tương thích Android/iOS/backend, quyền bảo toàn dữ liệu, HDR và yêu cầu phát hành**, không chỉ theo mức nén tiếp thị.
4. Áp dụng **downsampling khi decode** trên Android (`ImageDecoder`, `BitmapFactory.Options`) và iOS (`CGImageSourceCreateThumbnailAtIndex`) để tránh cấp phát bitmap nguyên bản trước khi thu nhỏ.
5. Đọc/diễn giải **EXIF Orientation**, ngày giờ, GPS, thiết bị chụp, ICC/color profile và các nhóm metadata khác; phân biệt **xoay pixel thật** với **gắn thẻ Orientation** và xử lý cả ảnh lật gương.
6. Thiết kế chính sách metadata **giữ tối thiểu/loại bỏ mặc định dữ liệu riêng tư**, đặc biệt GPS; hiểu việc encode lại có thể làm mất các thông tin có ích như color profile, dấu thời gian hoặc provenance nếu không chủ động quản lý.
7. Dùng `content:// Uri`, Photo Picker và file trong app sandbox trên Android; dùng Photos Picker/PHPicker, file URL và Image I/O trên iOS, không giữ quyền đọc ảnh do picker cấp lâu hơn thực tế.
8. Thiết kế tải ảnh lên **offline-first** có operation ID, file tồn tại qua process death, bản gốc và bản dẫn xuất riêng, kiểm checksum, lỗi thiếu tệp, retry, quyền truy cập và cleanup.
9. Đánh giá chất lượng bằng cả **độ rõ của chứng từ** và số liệu (pixel dimensions, bytes, thời gian, RAM, CPU, pin, metadata disclosure) với ma trận kiểm thử thực tế.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng native Android/iOS cần làm việc với camera, media APIs, vòng đời ứng dụng, quyền truy cập, lưu offline và xử lý nền. Bài thuộc chương **Camera và đa phương tiện**, tập trung vào một công việc thường bị đánh giá đơn giản: **đưa ảnh lên server với dung lượng hợp lý mà không biến ảnh thành sai hướng, mất thông tin cần thiết hoặc để lộ dữ liệu riêng tư**.

**Nguyên tắc xuyên suốt:** *Chỉ tải vào bộ nhớ số pixel thực sự cần, mã hóa đúng cho mục đích sử dụng, và chỉ chuyển đi metadata đã được phê duyệt.* Tệp đã nén nhỏ không đương nhiên bảo vệ quyền riêng tư; tệp quay đúng hướng trên một điện thoại cũng chưa chắc đúng trên trình xem khác nếu metadata và pixel orientation không nhất quán.

## 1. Tình huống: ảnh hiện trường trong ứng dụng giao nhận

Một nhân viên dùng điện thoại Android hoặc iPhone để chụp ảnh kiện hàng bị móp, gắn vào biên bản giao nhận offline. Người dùng cần:

- Xem **thumbnail nhỏ** trong danh sách biên bản.
- Mở **ảnh xem trước** đủ rõ để kiểm tra số trên nhãn.
- Gửi **ảnh có chất lượng bằng chứng** lên backend, có thể chờ mạng và retry.
- Không vô tình gửi **tọa độ GPS** hoặc thông tin camera/số serial trong EXIF nếu nghiệp vụ không yêu cầu.
- Giữ bản gốc hoặc không tùy **chính sách dữ liệu của sản phẩm**, không tự xóa dữ liệu nguồn ngay khi ảnh upload lỗi.

**Bộ dữ kiện minh họa riêng cho bài:**

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Ảnh đầu vào | JPEG 4032 × 3024 pixels, landscape, 12.192.768 pixels. |
| Số kênh/bộ nhớ đơn giản hóa | Bitmap RGBA 4 byte/pixel; chưa tính các buffer và cache khác. |
| Thumbnail | Long edge tối đa 320 px, giữ tỉ lệ hình. |
| Ảnh xem trước | Long edge tối đa 1280 px, giữ tỉ lệ hình. |
| Bản upload cho biên nhận thông thường | Long edge tối đa 1600 px, JPEG quality gợi ý 0,80/80 (tùy encoder). |
| Metadata upload | Chỉ các trường thuộc allowlist theo hợp đồng; không chuyển GPS EXIF mặc định. |
| Khi mất mạng | Lưu bản dẫn xuất và outbox trong vùng bền của ứng dụng. |

Các kích thước và quality ở đây là **giá trị đề xuất để luyện tập**, không phải quy chuẩn tối ưu cho mọi ảnh chứng cứ. Nếu phải đọc chữ rất nhỏ, chứng từ pháp lý, ảnh RAW y tế hoặc có yêu cầu xác thực nguyên gốc, cần thiết kế policy riêng và có thể phải giữ **bản gốc không suy giảm**.

### 1.1. Phân biệt bản gốc và bản dẫn xuất

```mermaid
flowchart TD
    A["Nguồn camera/Photo Picker"] --> B["Kiểm URI, type, dimensions, metadata"]
    B --> C{"Mục đích sử dụng?"}
    C --> D["Thumbnail: khoảng 320 px"]
    C --> E["Preview: khoảng 1280 px"]
    C --> F["Upload: khoảng 1600 px"]
    C --> G["Original: chỉ giữ nếu policy cần"]
    D --> H["UI list/cache"]
    E --> I["Màn hình xem trước"]
    F --> J["File bền + Outbox"]
    G --> K["Kho lưu bảo vệ/retention policy"]
    J --> L["API upload idempotent"]
```

Không nên dùng một biến `Bitmap`/`UIImage` lớn cho **tất cả** tình huống; mỗi sản phẩm đầu ra có ràng buộc chất lượng, bộ nhớ và thời hạn lưu riêng.

### 1.2. Thế nào là hoàn thành?

Một pipeline hoàn chỉnh phải chứng minh:

1. Tệp mới **mở được** trên cả các trình xem mục tiêu, đúng chiều và không biến ảnh chụp chữ thành khó đọc.
2. Số pixel/bytes nằm trong policy đã công bố, **không dựa vào quality đơn lẻ** để đoán dung lượng.
3. Metadata được kiểm tra bằng **file thực tế sau encode**, đặc biệt GPS/orientation/ICC theo yêu cầu.
4. File tồn tại qua restart và được outbox tham chiếu đúng đến lúc upload ACK/cleanup hợp lệ.
5. Người dùng thấy trạng thái **“Đã lưu trên thiết bị”** khác **“Đã đồng bộ với máy chủ”**.

## 2. Bốn đại lượng không được đánh đồng

### 2.1. Kích thước điểm ảnh (pixel dimensions)

Ảnh `4032 × 3024` có:

\[
P = 4032 \times 3024 = 12\,192\,768\;\text{pixels}.
\]

Đây là số **điểm ảnh** mà bộ giải mã có thể tạo, không phải số byte tệp JPEG. Nếu ảnh được giữ trong bitmap 4 byte/pixel:

\[
M_{\mathrm{RGBA}} \approx 12\,192\,768 \times 4 =
48\,771\,072\;\text{bytes} \approx 46.51\;\text{MiB}.
\]

Ảnh nguồn nén trên đĩa có thể chỉ vài MB, nhưng bitmap sau giải mã có thể chiếm **hàng chục MiB**, chưa gồm bitmap trung gian, layer UI, bộ lọc màu, encoder buffers và cache. Với nhiều ảnh xử lý cùng lúc, đỉnh bộ nhớ có thể lớn hơn đáng kể.

### 2.2. Dung lượng tệp mã hóa

Dung lượng JPEG/HEIC/WebP phụ thuộc **nội dung, chi tiết, nhiễu, định dạng, mức chất lượng, encoder, metadata, chroma subsampling**. Không có một ánh xạ cố định kiểu “quality 80 nghĩa là 80% kích thước” hay “giảm chiều dài xuống một nửa chắc chắn giảm tệp 75%”.

`quality=0.8` trong một API không thể so trực tiếp với `quality=80` của API khác nếu chưa đo. Các codec sử dụng thang đo/thuật toán khác nhau; quality là **tham số điều khiển encoder**, không phải bảo đảm về số byte, PSNR hoặc khả năng đọc chữ.

### 2.3. Tỉ lệ khung hình

`4032/3024 = 4/3`. Nếu chỉ giới hạn long edge ở `1280`, giữ nguyên tỉ lệ và không crop, ảnh đầu ra là:

\[
w' = 1280,\quad h' = 3024\frac{1280}{4032}=960.
\]

Bitmap RGBA 1280 × 960 chỉ có:

\[
1280 \times 960 \times 4 = 4\,915\,200\;\text{bytes}
 \approx 4.69\;\text{MiB},
\]

nhỏ hơn khoảng **9,92 lần** số byte bitmap của ảnh gốc trong mô hình 4 byte/pixel. **Đó là tiết kiệm bộ nhớ decode**, không là lời hứa file JPEG nhỏ hơn đúng 9,92 lần.

### 2.4. DPI/PPI và pixel

EXIF/JFIF có thể ghi `XResolution/YResolution` (ví dụ 72 hoặc 300 dpi), nhưng đổi giá trị DPI **không tự sinh thêm hoặc làm mất pixel**. Trong ứng dụng mobile/upload web, quan trọng là width × height và cách UI render. DPI chỉ có ý nghĩa rõ hơn khi **in với kích thước vật lý**.

Ví dụ ảnh 1200 px in ở 300 dpi có bề ngang lý thuyết 4 inch nếu dùng đúng mapping; nếu chỉ sửa metadata từ 72 thành 300 mà không resample, nó vẫn là ảnh **1200 px**.

### 2.5. Kích thước trên màn hình

Android dùng `dp` và iOS dùng **points** để bố trí UI; một thumbnail hiển thị 160 dp/pt có thể cần 320 hoặc 480 pixel thực tùy mật độ/presentation scale. Chọn kích thước thumbnail theo **độ phân giải hiển thị + chính sách cache**, không giải mã ảnh 12 MP cho một cell chỉ rộng vài trăm pixel.

## 3. Nén ảnh, thay kích thước, cắt hình và chuyển định dạng

### 3.1. Bốn phép biến đổi khác nhau

| Phép biến đổi | Thao tác | Ví dụ | Rủi ro |
| --- | --- | --- | --- |
| **Resize/Resample** | Thay số pixel bằng thuật toán nội suy/lọc. | 4032×3024 → 1280×960. | Mất chi tiết nếu giảm quá sâu; artefacts do bộ lọc. |
| **Crop** | Loại một vùng ảnh để đạt khung nhìn mới. | 4:3 → 16:9. | Mất thông tin mép ảnh; có thể cắt mã hàng/chứng cứ. |
| **Encode/compress** | Mã hóa pixel vào định dạng với codec/quality. | Bitmap 1280×960 → JPEG quality 80. | Lossy artifacts, ảnh bị banding/chữ mờ. |
| **Transcode** | Chuyển JPEG↔HEIC/WebP/PNG, có hoặc không biến đổi pixel. | HEIC → JPEG để backend cũ đọc được. | Mất alpha/HDR/animation/metadata; độ tương thích khác. |

Đổi đuôi tên `.heic` thành `.jpg` **không phải transcode**. Upload phải dùng đúng bytes/format và MIME type thực tế, không tin extension do người dùng nhập.

### 3.2. Giảm chiều trước, điều chỉnh quality sau

Một policy thông thường cho ảnh gửi API:

1. Đọc header để biết dimensions, orientation và media type.
2. Quyết định pixel budget cần thiết theo nghiệp vụ.
3. **Downsample tại bước decode**, tránh tạo bitmap full-size.
4. Áp orientation, crop (chỉ nếu mục đích yêu cầu), color policy.
5. Encode định dạng chấp nhận được với quality hợp lý.
6. Kiểm file size **sau khi ghi**, image dimensions và metadata còn lại.
7. Nếu vượt ngưỡng, có thể chọn **giảm quality hoặc dimensions có kiểm soát**, nhưng bảo đảm chữ/biên bản còn đọc được.

Không khuyên nén JPEG nhiều lần tuần tự từ **bản đã nén**. Các lần recompress từ bản suy giảm trước có thể làm mất chi tiết tích lũy; nếu cần thử quality khác, tốt hơn dùng **cùng một bitmap/nguồn đã downsample** hoặc nguồn ban đầu nếu còn và đủ bộ nhớ.

### 3.3. Chất lượng là tiêu chí nghiệp vụ

Ảnh phong cảnh để preview có thể chấp nhận nhiều mất mát hơn ảnh:

- Chụp mã hàng có chữ rất nhỏ.
- Biên lai có số tiền/thuế.
- Vết nứt/sự cố cần xem chi tiết.
- Tài liệu cần giữ màu chính xác hoặc chứng cứ nguyên gốc.

**Không đặt một quality 50 cố định cho mọi ảnh** chỉ để đạt mục tiêu MB. Khi hệ thống cần ảnh đủ tin cậy làm bằng chứng, có thể cần **giữ nguyên bản gốc, ký hash, phân quyền xem** và gửi một bản dẫn xuất chỉ để UI hiển thị.

## 4. Kiến trúc pipeline và nguồn sự thật của file

### 4.1. Thiết kế theo giai đoạn

```mermaid
flowchart TD
    A["Capture/Picker URI hoặc File URL"] --> B["Access + header/type/size validation"]
    B --> C["Read EXIF/IPTC/XMP/ICC as needed"]
    C --> D["Decode downsampled image"]
    D --> E["Orientation/mirror, aspect, crop, color"]
    E --> F["Encode output format and quality"]
    F --> G["Validate output dimensions/bytes/metadata"]
    G --> H["Atomically stage file + local DB record"]
    H --> I["UI: saved locally"]
    H --> J["Outbox upload with stable operation ID"]
    J --> K["Server validation / ACK / retry"]
```

**Quy tắc:** pipeline có thể lấy ảnh nguồn từ camera, Android Photo Picker hoặc iOS Photos Picker, nhưng ngay khi cần công việc nền/offline, nó phải có một **file bền do ứng dụng quản** thay vì chỉ một đối tượng bitmap trong bộ nhớ hoặc một URL picker tạm thời.

### 4.2. Bản gốc và các biến thể có metadata riêng

```text
Attachment
  attachmentID: UUID ổn định
  ownerRecordID: biên nhận/ghi chú
  tenantID/account scope
  originalSourceID: camera/picker (có thể không lưu lâu)
  originalPath?: private protected file
  thumbnailPath?: private cache
  previewPath?: private cache hoặc bền tùy policy
  uploadPath: private durable file
  uploadMediaType: image/jpeg
  uploadWidth, uploadHeight, uploadBytes, sha256
  uploadMetadataPolicyVersion: 1
  uploadState: PENDING | IN_FLIGHT | ACKED | NEEDS_ACTION
  operationID: stable UUID (idempotency)
```

Không dùng một `URL.absoluteString` từ Photos Picker hay một `content:// Uri` không có quyền bền làm khóa chính vĩnh viễn. File upload có thể thay đổi sau khi app process bị kill nếu bạn không staging/copy vào storage của ứng dụng.

### 4.3. Điều kiện dừng sớm

Nên từ chối hoặc chuyển sang luồng chuyên biệt nếu:

- Không đọc được nguồn, quyền picker đã hết hoặc user hủy.
- File vượt **giới hạn input bytes/pixels/frame count** do ứng dụng quy định.
- Decoder không hỗ trợ hoặc phát hiện file hỏng/truncated.
- Ảnh nhiều frame/animated mà pipeline chỉ hỗ trợ ảnh tĩnh.
- Nội dung có HDR/wide-gamut/alpha quan trọng nhưng đầu ra lossy không thể bảo toàn.
- Nguồn là chứng cứ cần lưu nguyên trạng mà policy hiện tại định resize/crop.

Lỗi phải được thể hiện rõ trong UI; **không lấy một ảnh 1×1 hoặc màu trắng làm thay thế ngầm** rồi báo upload thành công.

## 5. Tính kích thước: fit, fill và ranh giới crop

### 5.1. Fit trong khung giới hạn

Cho ảnh đã xét orientation có chiều `W × H`, khung mục tiêu `B_w × B_h`. Muốn **không crop và không phóng lớn**:

\[
s=\min\left(1,\frac{B_w}{W},\frac{B_h}{H}\right),\quad
W'=\max(1,\operatorname{round}(Ws)),\quad
H'=\max(1,\operatorname{round}(Hs)).
\]

Ví dụ 4032×3024 fit vào 1280×720:

\[
s=\min(1,1280/4032,720/3024)=720/3024,
\]

vậy ảnh đầu ra **960×720** (không phải 1280×720). Phần trống trong UI được xử lý bằng nền/letterbox, không tự kéo giãn chiều ngang.

### 5.2. Fill một khung không méo hình

Muốn đầy một khung 1280×720 bằng ảnh gốc 4:3, thường phải:

1. Scale để **phủ toàn bộ khung**: `s = max(1280/4032, 720/3024)`, được ảnh trung gian **1280×960**.
2. Crop giữa (hoặc theo điểm focus hợp lệ) còn **1280×720**, tức bỏ tổng cộng **240 px theo chiều dọc** của ảnh đã scale.

```mermaid
flowchart LR
    A["Nguồn 4032×3024 (4:3)"] --> B["Resize giữ tỉ lệ 1280×960"]
    B --> C["Center crop 1280×720 (16:9)"]
    B --> D["Hoặc fit 960×720, giữ đủ nội dung"]
```

**Trong ảnh chứng cứ**, crop là quyết định có thể làm mất nội dung. Nếu không có yêu cầu rõ, nên giữ toàn bộ ảnh upload và chỉ crop ở **thumbnail UI** (và phải cho user xem ảnh đầy đủ khi cần).

### 5.3. Các phép biến đổi phải theo đúng thứ tự

Nếu ảnh EXIF Orientation 6 (xoay 90° theo hướng hiển thị), raw width/height và width/height **sau orientation** có thể hoán đổi. Hãy xác định mục tiêu theo **hướng ảnh hiển thị đúng** trước khi tính fit/fill/crop; nếu không, ảnh portrait có thể bị resize như landscape rồi crop sai.

### 5.4. Hàm kích thước thuần Kotlin, dễ unit test

```kotlin
import kotlin.math.roundToInt
import kotlin.math.min

data class PixelSize(val width: Int, val height: Int)

fun fitWithin(
    source: PixelSize,
    bounds: PixelSize
): PixelSize {
    require(source.width > 0 && source.height > 0)
    require(bounds.width > 0 && bounds.height > 0)

    val scale = min(
        1.0,
        min(
            bounds.width.toDouble() / source.width,
            bounds.height.toDouble() / source.height
        )
    )
    return PixelSize(
        (source.width * scale).roundToInt().coerceAtLeast(1),
        (source.height * scale).roundToInt().coerceAtLeast(1)
    )
}
```

Phép fit tính bằng double để tránh integer division bằng 0. Với ảnh quá lớn, vẫn cần kiểm **giới hạn pixel/byte và integer overflow** trước khi decode. Android `ImageDecoder`/iOS Image I/O có thể chọn kích thước decode tối ưu gần mục tiêu; chính sách cuối nên kiểm dimensions của **file đã xuất**.

## 6. Chọn định dạng theo nội dung và đầu nhận

### 6.1. Không có codec “tốt nhất” trong mọi trường hợp

| Định dạng | Điểm mạnh | Giới hạn/rủi ro | Tình huống nên cân nhắc |
| --- | --- | --- | --- |
| **JPEG (.jpg)** | Phổ biến với ảnh chụp, hỗ trợ rộng ở client/backend; lossy quality linh hoạt. | Không alpha; tái mã hóa nhiều lần giảm chất lượng; có thể chứa EXIF/GPS. | Ảnh hiện trường cần chia sẻ với backend/đối tác cũ. |
| **PNG (.png)** | Lossless cho raster, hỗ trợ alpha, sắc nét ở text/screenshot đơn giản. | Ảnh chụp nhiều chi tiết có thể rất lớn; không phải tất cả PNG đều cùng không gian màu/bit depth. | Screenshot, sơ đồ, hình có nền trong suốt hoặc cần lossless. |
| **HEIF/HEIC (.heic/.heif)** | Mã hóa ảnh hiệu quả trong nhiều trường hợp; container có thể giữ metadata, image sequences/độ sâu màu. | Codec và khả năng decode/encode tùy OS, phần cứng, server và license; không mặc định mọi endpoint đọc được. | Nguồn iPhone hoặc upload khi cả hai đầu đã kiểm chứng hỗ trợ. |
| **WebP (.webp)** | Có các chế độ lossy/lossless, alpha và animation theo khả năng decoder; hữu ích ở web/app. | Encoding/API availability khác nhau theo Android/iOS và SDK; backend cần khai đúng MIME. | Thumbnail/asset hiển thị hoặc upload tới server có hỗ trợ WebP đã test. |
| **AVIF (.avif)** | Tiềm năng nén tốt với nhiều loại ảnh và hỗ trợ high bit depth theo implementation. | Hỗ trợ/hiệu năng không đồng đều theo OS/version/hardware/tooling; encode có thể tốn CPU. | Chỉ khi đánh giá kỹ compatibility/quality/energy ở các thiết bị mục tiêu. |
| **GIF/animated WebP** | Nhiều frame/animation. | Pipeline tĩnh có thể chỉ lấy frame đầu và **đánh mất animation**. | Chỉ chuyển thành ảnh tĩnh khi user đồng ý hoặc sản phẩm quy định. |
| **RAW/DNG** | Bảo toàn thông tin cảm biến/biên độ hậu kỳ tốt hơn. | Tệp lớn, cần xử lý màu/metadata chuyên dụng, không phải chỉ JPEG quality. | Ảnh cần phân tích/chỉnh sửa chuyên nghiệp, nghiệp vụ chứng cứ đặc thù. |

**Không đánh đồng HEIF container với một codec duy nhất.** Một tệp có thể có nhiều ảnh, thumbnail, depth data, HDR gain map hoặc các tài nguyên phụ trợ. Khi chuyển nó thành JPEG 8-bit tĩnh, có thể mất các phần này; cần **quyết định rõ giữ hay loại**.

### 6.2. Ma trận tương thích cần chốt trước khi code

```text
Input support:
  Android decoder? iOS decoder? phiên bản OS tối thiểu?
  Có ảnh portrait/EXIF Orientation, alpha, HDR, multi-frame?

Output support:
  Android encoder? iOS Image I/O destination writer?
  Backend MIME allowlist? Image processing CDN? Third-party viewer?
  Yêu cầu lưu nguyên bản? Yêu cầu hash/chứng cứ?

Fallback:
  Nếu không decode? báo không hỗ trợ hoặc giữ nguyên nguồn hợp lệ.
  Nếu server không nhận HEIC? transcode được phép sang JPEG.
  Nếu cần alpha? dùng PNG/WebP lossless hoặc format tương thích.
  Nếu cần HDR? định nghĩa rõ giữ HDR hay tone-map SDR.
```

Đừng khẳng định “iOS luôn nhận AVIF” hoặc “Android luôn encode HEIC” cho mọi phiên bản. **Phát hiện khả năng và kiểm trên danh sách OS/thiết bị/server đang hỗ trợ**; không chọn định dạng chỉ từ chữ “mới hơn”.

### 6.3. Một ảnh có nền trong suốt không nên bị chuyển JPEG mù quáng

JPEG không biểu diễn alpha. Nếu nguồn là logo PNG trong suốt:

- **Giữ alpha:** chọn PNG/WebP lossless hoặc định dạng có hỗ trợ thật.
- **Chuyển thành JPEG:** phải **composite lên nền màu được sản phẩm quyết định**, ví dụ trắng cho tài liệu, thay vì để encoder tự loại alpha theo cách không kiểm soát.
- Test pixel mép có alpha để phát hiện viền đen/trắng ngoài ý muốn.

Ảnh màn hình có text/vạch mã thường phù hợp định dạng lossless hơn ảnh camera nhiều nhiễu, nhưng cần đo trên dữ liệu thật.

### 6.4. Giữ lossless/original khi có giá trị pháp lý

Nếu ảnh là chứng cứ yêu cầu tính toàn vẹn:

1. Giữ bytes nguồn **nguyên trạng** trong vùng lưu bảo vệ nếu policy yêu cầu.
2. Ghi hash (ví dụ SHA-256) và chain of custody/event log nếu domain cần.
3. Tạo bản preview/upload-derived riêng với policy version.
4. Backend phân biệt hash bản gốc và hash bản dẫn xuất; **hash khác nhau sau resize là đúng**, không được gọi đó là cùng tệp.
5. Ghi rõ ai được xem bản nguyên trạng có GPS/metadata và ai chỉ được xem bản đã ẩn thông tin.

Một file JPEG nén nhỏ không thay thế cơ chế chứng minh nguồn gốc, và hash trên preview không chứng minh metadata của original được giữ.

## 7. EXIF Orientation: hướng nhìn và pixel raster không phải lúc nào giống nhau

### 7.1. Tại sao ảnh bị nằm ngang sau upload?

Camera có thể ghi raster theo một hướng cảm biến cố định rồi thêm tag **EXIF Orientation** để trình xem xoay/lật khi hiển thị. Một app đọc ảnh qua framework biết xử lý orientation, nhưng pipeline server hoặc ảnh đã được encode lại có thể **bỏ tag** hoặc **áp transform hai lần**.

Ví dụ: raw raster 4032×3024 có `Orientation=6` (hiển thị xoay 90° theo chiều kim đồng hồ). Người dùng nhìn thấy portrait 3024×4032. Nếu resize/crop dựa vào **raw dimensions** rồi xóa orientation tag mà không xoay pixels, ảnh upload sẽ nằm ngang.

### 7.2. EXIF Orientation có tám trạng thái, gồm lật gương

| Giá trị EXIF | Diễn giải hướng hiển thị so với raster lưu trữ |
| --- | --- |
| 1 | Bình thường. |
| 2 | Lật ngang. |
| 3 | Xoay 180°. |
| 4 | Lật dọc. |
| 5 | Hoán đổi trục kết hợp lật (transpose). |
| 6 | Xoay 90° theo chiều kim đồng hồ để hiển thị. |
| 7 | Hoán đổi trục kết hợp lật theo hướng còn lại (transverse). |
| 8 | Xoay 90° ngược chiều kim đồng hồ để hiển thị. |

Chỉ xử lý `3/6/8` là chưa đủ nếu nguồn có camera trước, ảnh lật hoặc phần mềm đã ghi orientation 2/4/5/7. Nếu tự implement matrix transform, viết **golden image tests cho đủ tám hướng**.

### 7.3. Hai chiến lược nhất quán

**Chiến lược A — chuẩn hóa pixel:**

1. Đọc Orientation.
2. Decoder/transform áp orientation (kể cả mirror).
3. Resize/crop theo chiều nhìn.
4. Encode bản mới với pixels đã đúng chiều.
5. Output `Orientation=1` hoặc không có tag với hiểu ngầm hướng bình thường.

**Chiến lược B — giữ raster và tag:**

1. Giữ pixel data/hướng lưu nguyên gốc.
2. Giữ metadata Orientation chính xác.
3. Bảo đảm mọi client/CDN/thumbnail pipeline luôn hiểu tag.

Với ảnh upload tới nhiều hệ thống, **A** thường dễ dự đoán hơn; với bảo quản nguyên gốc hoặc workflow chuyên dụng, **B** có thể cần. **Không vừa xoay pixels vừa giữ Orientation=6**, vì viewer có thể xoay thêm lần nữa.

### 7.4. Công cụ tương ứng

- **Android:** `ImageDecoder` (API 28+) có cơ chế decode ảnh kèm orientation, và `androidx.exifinterface.media.ExifInterface` có thể đọc tag để kiểm. Với pipeline `BitmapFactory` cũ, cần xác định/apply EXIF transform riêng theo nguồn.
- **iOS:** `CGImageSourceCreateThumbnailAtIndex` với `kCGImageSourceCreateThumbnailWithTransform: true` hỗ trợ đưa thumbnail về hướng đúng theo dữ liệu nguồn; `UIImage.imageOrientation` cũng cần chú ý khi chuyển thành `CGImage`.
- **Backend:** thư viện image processing cần đọc orientation hoặc nhận file đã normalize; không suy ra orientation dựa vào width/height.

### 7.5. Kiểm bằng ảnh bất đối xứng

Test không nên chỉ dùng ảnh hình vuông hay nền một màu. Dùng fixture có chữ **TOP / LEFT / RIGHT**, gương mặt hoặc biểu tượng bất đối xứng, đủ tám EXIF orientations. Xác minh:

- Chữ không bị đảo gương.
- Camera trước có orientation/mirror đúng policy.
- Pixel dimensions output khớp hướng đã normalize.
- File được mở bằng Android Gallery, iOS Photos, browser và backend preview vẫn cùng chiều.
- Sau encode, tag Orientation không gây double rotation.

## 8. Metadata ảnh: một tệp có nhiều lớp thông tin

### 8.1. EXIF, IPTC, XMP, ICC và container-specific metadata

| Nhóm | Ví dụ dữ liệu | Tầm quan trọng |
| --- | --- | --- |
| **EXIF/TIFF** | Orientation, camera make/model, exposure, focal length, datetime, GPS. | Hữu ích để hiển thị/kiểm ảnh, nhưng có thể chứa dữ liệu nhạy cảm. |
| **IPTC** | Caption, author, copyright, subject/keywords. | Hữu ích trong quy trình nội dung/chứng từ có yêu cầu tác giả. |
| **XMP** | Thẻ mô tả, edit history, sidecar/embedded metadata, đôi khi GPS. | Một tệp có thể chứa thêm thông tin ngoài EXIF chuẩn. |
| **ICC profile** | Thông tin không gian màu, profile để chuyển màu đúng. | Cần phân biệt **metadata mô tả màu** với **định vị GPS**; xóa tất cả có thể làm sai màu. |
| **Container metadata** | HEIF image sequences, thumbnails, depth, gain map, animation frames. | Cần quyết định rõ giữ/lược bỏ; không chỉ là một EXIF dictionary. |
| **File system metadata** | Tên tệp, thời gian tạo/sửa file, extended attributes. | Không nhất thiết giống thời điểm ảnh được chụp, có thể thay khi copy. |
| **Business metadata ngoài tệp** | Attachment ID, receipt ID, upload operation ID, consent/policy version. | Nên lưu trong DB/API có kiểm soát, **không nhét hết vào EXIF**. |

Không có một API “xóa EXIF” nào bảo đảm xóa mọi dữ liệu nhạy cảm của mọi định dạng. **GPS có thể xuất hiện ở EXIF, XMP hoặc metadata khác**, và một tên tệp, caption hoặc địa chỉ trên ảnh có thể tiết lộ thông tin dù GPS tags đã bị xóa.

### 8.2. Bảng metadata cần quyết định trước khi upload

| Trường | Ảnh biên nhận thông thường | Khi nào giữ |
| --- | --- | --- |
| Width/height sau biến đổi | **Cần giữ**, và ghi cùng DB/API. | Luôn khi backend cần validate rendering. |
| EXIF Orientation | Normalize pixels rồi bỏ tag hoặc để 1. | Giữ tag nếu workflow raw/archival có hợp đồng. |
| Camera make/model/serial | **Không gửi mặc định**. | Khi kiểm định thiết bị chuyên ngành và có căn cứ. |
| EXIF GPS latitude/longitude/altitude | **Loại bỏ mặc định**. | Chỉ có mục đích vị trí cụ thể/đồng ý/căn cứ hợp lệ. |
| DateTimeOriginal | Cân nhắc tách thành trường nghiệp vụ được xác minh. | Khi cần trace thời điểm chụp, có xử lý timezone/độ tin cậy. |
| Artist/OwnerName/UserComment | **Không gửi mặc định**. | Khi người dùng chủ động điền caption có kiểm soát. |
| ICC/color profile | Giữ hoặc convert màu về không gian đích rõ ràng. | Khi cần hiển thị/đối soát màu đúng. |
| Embedded thumbnail | Thường bỏ nếu tạo preview riêng. | Khi workflow/định dạng cần và kiểm privacy. |
| XMP/IPTC/private vendor tags | **Không gửi mặc định**. | Chỉ theo allowlist có review và test. |

**Metadata policy phải có version**, ví dụ `uploadMetadataPolicyVersion=1`, vì thay đổi yêu cầu riêng tư giữa các bản ứng dụng có thể cần re-encode những ảnh pending. Đừng cập nhật metadata của bản gốc bất biến chỉ vì thay policy cho bản upload.

### 8.3. Giữ “thời điểm chụp” có thể khó hơn đọc EXIF DateTimeOriginal

`DateTimeOriginal` có thể:

- Không tồn tại.
- Là local wall-clock string thiếu timezone.
- Bị sửa bởi phần mềm.
- Không nhất quán với thời gian tạo file hoặc thời gian người dùng gửi.

Đối với kiểm kê/giao nhận, hãy phân biệt:

```text
deviceCaptureTimestamp?        // Do camera/file cung cấp, có độ tin cậy riêng
appImportedAtUtc               // App nhận file
appConfirmedAtUtc              // Người dùng xác nhận attach
serverReceivedAtUtc            // Backend nhận request
serverAckedAtUtc               // Backend cam kết operation
```

Đừng coi EXIF timestamp là chữ ký chống gian lận; nó thường là metadata có thể sửa. Nếu domain yêu cầu chứng cứ có nguồn gốc xác minh, cần camera capture workflow, attestations, hash/signature, server time và threat model riêng.

### 8.4. Không log raw metadata

Đọc GPS để biết có cần strip **không** đồng nghĩa được log tọa độ. Trong Debug/Release, có thể log:

```text
metadataAudit:
  inputHadGPS = true/false
  outputHasGPS = true/false
  inputOrientation = 6
  outputOrientation = 1
  outputMediaType = image/jpeg
  colorPolicy = normalized-sRGB
```

Không log `GPSLatitude`, camera serial, username, raw XMP, caption hoặc full file path khi không phục vụ mục tiêu được phép. Ngay cả file hash cũng có thể liên kết ảnh giữa hệ thống; chỉ dùng trong phạm vi access/retention hợp lệ.

## 9. Android: nhận ảnh an toàn bằng picker/camera và content URI

### 9.1. Photo Picker thay vì xin quyền toàn thư viện

Khi chỉ cần đính kèm **một hoặc vài ảnh do user chủ động chọn**, Android Photo Picker (qua API/AndroidX phù hợp) thường cho ứng dụng nhận một `Uri` có quyền đọc ảnh đã chọn **mà không xin quyền đọc toàn thư viện**. Trên các OS/thiết bị hỗ trợ, launcher có thể cung cấp giao diện hệ thống hoặc fallback phù hợp với contract của AndroidX.

Ví dụ Activity Result API:

```kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

class ReceiptAttachmentActivity : ComponentActivity() {
    private val choosePhoto = registerForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri != null) {
            // Bắt đầu import vào private staging + validate,
            // không chỉ giữ uri trong một biến ViewModel để upload sau.
            importSelectedPhoto(uri)
        }
    }

    fun onAddPhotoClicked() {
        choosePhoto.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }

    private fun importSelectedPhoto(uri: Uri) {
        // Đưa sang use case/repository, đọc ở dispatcher I/O.
    }
}
```

`Uri` không phải một đường dẫn file thường. Không gọi `File(uri.path!!)` rồi giả nó trỏ tới một file local; nguồn có thể nằm ở media provider hoặc cloud-backed provider và chỉ đọc qua `ContentResolver`.

### 9.2. Quyền truy cập URI không nên được giả định sống mãi

Kết quả picker có thể mang **quyền đọc tạm** theo OS/provider. Nếu muốn tiếp tục sử dụng trong công việc kéo dài, Android có cơ chế persistable URI permission trong những trường hợp được hỗ trợ, nhưng **không phải mọi URI/provider/cách chọn đều hỗ trợ như nhau**. Với ảnh cần upload sau nhiều giờ, thiết kế an toàn thường là:

1. Ngay sau chọn, mở InputStream qua `ContentResolver`.
2. **Copy vào file riêng được ứng dụng sở hữu** nếu nguồn và chính sách cho phép.
3. Kiểm số byte, MIME thực tế/decoder, loại ảnh, dimensions và metadata.
4. Tạo các bản dẫn xuất sau khi có nguồn bền.
5. Ghi DB + outbox trỏ tới **file app-private**, không trỏ duy nhất tới URI picker có khả năng hết quyền.

Nếu chọn cách giữ URI và gọi `takePersistableUriPermission(...)`, cần kiểm **grant flags, provider support, khả năng bị thu hồi**, và giải phóng grant khi không dùng. Đừng bọc try/catch rồi bỏ qua lỗi persist để báo “đã lưu” khi thực tế chưa có file bền.

### 9.3. Camera capture khác photo selection

- Một Activity dùng **camera trong ứng dụng** (CameraX/Camera2) cần quyền camera và lifecycle phù hợp, trừ các API/hợp đồng hệ thống cụ thể cho phép giao việc chụp ảnh mà app không trực tiếp sử dụng camera.
- Nếu dùng **camera app hệ thống** qua Activity Result `TakePicture`, thường cung cấp một output `Uri` có quyền ghi thích hợp; cần chuẩn bị nơi lưu và xử lý kết quả thành công/thất bại.
- File mới chụp có thể chưa có metadata đầy đủ, orientation khác nhau tùy camera/OS/vendor; **kiểm đầu ra thực tế** thay vì đoán tất cả camera dùng cùng EXIF.
- Không giữ camera preview hoặc bitmap 12 MP xuyên lifecycle không cần thiết. Nếu cần chụp nhiều ảnh liên tục, quản buffer, thread và backpressure.

### 9.4. Scoped storage và nơi ghi file

| Nơi lưu | Sử dụng | Lưu ý |
| --- | --- | --- |
| App-private files directory | Bản upload/outbox cần sống qua process restart. | Quản quota, cleanup, file protection và backup policy. |
| App cache directory | Thumbnail hoặc biến thể có thể tạo lại. | OS có thể dọn cache; không giữ bản duy nhất chưa upload ở đây. |
| MediaStore | Ảnh người dùng muốn xuất ra thư viện/hệ thống. | Dùng MediaStore insert/update/IS_PENDING theo OS phù hợp; không tự cho mọi dẫn xuất vào gallery. |
| Picker `content:// Uri` | Đầu vào do user chọn. | Quyền truy cập có phạm vi/thời hạn; không coi là private durable path. |
| External/shared file URI | Chia sẻ với app khác khi user yêu cầu. | Dùng ContentProvider/FileProvider và cấp đúng URI grants, không lộ absolute internal paths. |

Người dùng **chọn ảnh** và ứng dụng **đọc ảnh** không có nghĩa app được quyền xóa/ghi đè original trong thư viện. Giữ **source immutable** và tạo file dẫn xuất trong app sandbox trừ khi user xác nhận chỉnh sửa original theo API được hỗ trợ.

## 10. Android: downsampling ngay khi giải mã

### 10.1. Android 9 (API 28+) dùng ImageDecoder

`ImageDecoder` cho phép quyết định target size **trong `onHeaderDecoded`**, thay vì decode toàn bộ rồi mới gọi `Bitmap.createScaledBitmap`. Đây là chiến lược nên ưu tiên khi muốn giảm peak RAM.

Ví dụ Kotlin:

```kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import androidx.annotation.RequiresApi
import kotlin.math.max
import kotlin.math.roundToInt

@RequiresApi(Build.VERSION_CODES.P)
fun decodeBoundedBitmap(
    resolver: ContentResolver,
    uri: Uri,
    maxLongEdge: Int
): Bitmap {
    require(maxLongEdge in 1..8192)
    val source = ImageDecoder.createSource(resolver, uri)

    return ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
        val width = info.size.width
        val height = info.size.height
        require(width > 0 && height > 0)
        require(width.toLong() * height.toLong() <= 100_000_000L) {
            "Source exceeds pixel policy"
        }

        val scale = minOf(
            1.0,
            maxLongEdge.toDouble() / max(width, height)
        )
        val targetWidth =
            (width * scale).roundToInt().coerceAtLeast(1)
        val targetHeight =
            (height * scale).roundToInt().coerceAtLeast(1)

        decoder.setTargetSize(targetWidth, targetHeight)
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        // Decoder xử lý thông tin orientation theo format/API,
        // nhưng vẫn phải verify file xuất khi transform/encode.
    }
}
```

**Giới hạn của ví dụ:** đây là một hàm decode **có giới hạn dimensions**, không phải decoder đủ hardened cho nguồn hostile. Ứng dụng thật cần **giới hạn input bytes/frame count/decode time**, xử lý `IOException/DecodeException/OutOfMemoryError` phù hợp, cancellation ở tầng coroutine, và kiểm actual bitmap dimensions. Không dùng “catch Throwable rồi cứ tiếp tục” để che ảnh hỏng. Android ImageDecoder còn có đường decode `Drawable` và hỗ trợ animated images theo format; đoạn trên **cố ý xuất một Bitmap tĩnh**, không dùng làm pipeline animation.

Nếu ImageDecoder có áp EXIF orientation khi decode, hãy **kiểm bằng fixtures orientation 1–8**, không tự áp xoay lần nữa. Nếu nguồn/vendor có orientation bất thường, cần bước normalize rõ và kiểm output metadata. Để quản profile/HDR của những ảnh nhạy màu, định nghĩa pipeline màu riêng thay vì cho rằng việc gọi `ALLOCATOR_SOFTWARE` tự chuyển mọi ảnh về sRGB.

### 10.2. Android API cũ: BitmapFactory bounds + inSampleSize

Trước API 28, phương án thường dùng là đọc **header trước**, sau đó decode với `inSampleSize`. `BitmapFactory` thường không tự áp EXIF orientation khi decode raster; phải xử lý hướng từ `ExifInterface` hoặc dùng decoder/wrapper có contract rõ.

```kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import kotlin.math.max

fun decodeSampledLegacy(
    resolver: ContentResolver,
    uri: Uri,
    requestedLongEdge: Int
): Bitmap? {
    require(requestedLongEdge in 1..8192)

    val bounds = BitmapFactory.Options().apply {
        inJustDecodeBounds = true
    }
    resolver.openInputStream(uri)?.use { input ->
        BitmapFactory.decodeStream(input, null, bounds)
    } ?: return null

    val width = bounds.outWidth
    val height = bounds.outHeight
    if (width <= 0 || height <= 0 ||
        width.toLong() * height.toLong() > 100_000_000L
    ) return null

    var sampleSize = 1
    // Chọn mẫu lớn nhất vẫn giữ long edge >= mục tiêu,
    // rồi resample chính xác một lần nếu cần.
    // Không oversample quá mức làm mất chi tiết không thể phục hồi.
    while (sampleSize < (1 shl 24) &&
           max(width, height) / (sampleSize * 2) >=
               requestedLongEdge) {
        sampleSize *= 2
    }

    val options = BitmapFactory.Options().apply {
        inSampleSize = sampleSize
        inPreferredConfig = Bitmap.Config.ARGB_8888
    }
    return resolver.openInputStream(uri)?.use { input ->
        BitmapFactory.decodeStream(input, null, options)
    }
}
```

**Cảnh báo:** `inSampleSize` là gợi ý sampling/decoder rounding; output có thể không đúng kích thước đích chính xác. Nếu cần 1280×960 cuối cùng, sau sampled decode có thể **resample một lần** trong bộ nhớ đã giảm. Hàm này chưa áp EXIF Orientation/mirror, chưa xử lý nguồn có color/HDR/animation; **không dùng nguyên hàm để xuất file cuối cho người dùng** nếu chưa thêm normalize/validation.

### 10.3. Vì sao phải mở InputStream hai lần?

`inJustDecodeBounds` đọc metadata kích thước nhưng không tạo bitmap. Sau đó cần stream khác để decode pixels. **Không nên giả định `InputStream` từ `content:// Uri` hỗ trợ seek/reset** hoặc có thể đọc lại sau khi đã consume. Nếu URI grant chỉ là tạm thời, mở lại có thể thất bại; khi đó **staging vào app-private file** trước khi chạy pipeline nhiều lượt sẽ đáng tin hơn.

### 10.4. Memory và concurrency budget

Ngay cả khi mỗi ảnh preview chỉ chiếm khoảng 4,69 MiB RGBA, 10 ảnh decode song song có thể dùng gần 47 MiB chỉ cho output pixels; cộng source/transform/encoder/cache và UI thì peak cao hơn. Hạn chế số job encode đồng thời, dùng lazy thumbnails, huỷ việc không còn cần khi user cuộn và đừng giữ cả original+preview+thumbnail bitmap lâu hơn cần.

## 11. Android: mã hóa JPEG, quản lý đầu ra và đọc EXIF

### 11.1. Mã hóa tệp mới, không ghi đè ảnh nguồn

`Bitmap.compress(...)` nhận format/quality và OutputStream. Với JPEG trên Android, quality thường ở thang **0–100**, nhưng **80 không bảo đảm dung lượng tệp nhỏ hơn 20%** so với một mức khác. Chỉ chọn JPEG nếu ảnh đã được biến đổi sang raster phù hợp (không cần alpha/HDR chưa xử lý) và backend hỗ trợ.

Đoạn Kotlin dưới đây ghi file dẫn xuất vào **directory app-private được caller cấp**, sử dụng tên UUID, staging file và `renameTo` trong cùng directory:

```kotlin
import android.graphics.Bitmap
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.UUID

fun encodeJpegToPrivateFile(
    sourceBitmap: Bitmap,
    privateDirectory: File,
    quality: Int = 80
): File {
    require(quality in 0..100)
    require(privateDirectory.isDirectory) {
        "Caller must provide an existing app-private directory"
    }
    require(sourceBitmap.width > 0 && sourceBitmap.height > 0)

    val temp = File.createTempFile("attachment-", ".tmp", privateDirectory)
    val destination = File(
        privateDirectory, UUID.randomUUID().toString() + ".jpg"
    )
    try {
        FileOutputStream(temp).use { stream ->
            if (!sourceBitmap.compress(
                    Bitmap.CompressFormat.JPEG, quality, stream
                )
            ) {
                throw IOException("JPEG encoder rejected bitmap")
            }
            stream.fd.sync()
        }

        if (!temp.renameTo(destination)) {
            throw IOException("Cannot promote staged JPEG")
        }
        return destination
    } finally {
        if (temp.exists()) {
            temp.delete()
        }
    }
}
```

**Giới hạn:** đổi tên trong cùng filesystem thường giảm cửa sổ thấy file ghi dở, nhưng **không là transaction chung với database**; vẫn cần cleanup orphan file và kiểm file tồn tại sau crash. Một số filesystem có semantics khác, nên khi cần durability mạnh phải đánh giá atomic rename/directory sync theo nền tảng. Đoạn code **không xử lý alpha flatten, color conversion, privacy metadata audit và storage quota**; những bước này thuộc pipeline bên ngoài.

`Bitmap.compress` tạo một tệp mã hóa mới từ pixels. Nó không phải lời đảm bảo formal rằng **không còn bất kỳ metadata riêng tư nào**; phải **kiểm đầu ra thực tế và metadata namespaces** bằng pipeline/test phù hợp. Không copy toàn bộ `ExifInterface` từ source sang output “để giữ ảnh đúng chiều” sau khi đã xoay pixels.

### 11.2. AndroidX ExifInterface: đọc metadata có chọn lọc

`androidx.exifinterface.media.ExifInterface` hỗ trợ đọc nhiều thẻ EXIF từ file hoặc stream theo định dạng được thư viện hỗ trợ. Trong ví dụ chỉ lấy **các tín hiệu cần quyết định policy**, không log giá trị GPS:

```kotlin
import androidx.exifinterface.media.ExifInterface
import java.io.File

data class BasicExifAudit(
    val orientation: Int,
    val hasGpsTags: Boolean,
    val hasOriginalDateTime: Boolean
)

fun inspectBasicExif(file: File): BasicExifAudit {
    val exif = ExifInterface(file.absolutePath)
    val orientation = exif.getAttributeInt(
        ExifInterface.TAG_ORIENTATION,
        ExifInterface.ORIENTATION_NORMAL
    )
    val hasGps = listOf(
        ExifInterface.TAG_GPS_LATITUDE,
        ExifInterface.TAG_GPS_LONGITUDE,
        ExifInterface.TAG_GPS_ALTITUDE
    ).any { tag -> exif.getAttribute(tag) != null }

    return BasicExifAudit(
        orientation = orientation,
        hasGpsTags = hasGps,
        hasOriginalDateTime =
            exif.getAttribute(ExifInterface.TAG_DATETIME_ORIGINAL) != null
    )
}
```

Nếu nguồn chỉ là `content:// Uri`, có thể dùng InputStream với constructor phù hợp; **không assume `uri.path` là đường dẫn thật**. Một provider có thể yêu cầu mở stream mới cho mỗi lần đọc. Xem xét thời gian/quota nếu ExifInterface phải đọc một file lớn để kiểm metadata.

**Audit này không đủ cho privacy sign-off:** nó chỉ kiểm **một số EXIF tags**. Vị trí có thể ở XMP/private tags hoặc nội dung pixel (biển số, giấy tờ). Để có bảo đảm cần **allowlist khi export** và test file output với parser có thể nhận diện metadata của **các định dạng được hỗ trợ**.

### 11.3. Xoay và metadata khi encode lại

Có hai đường:

| Đầu vào | Hành động | Đầu ra đúng |
| --- | --- | --- |
| Decoder đã áp Orientation 6 vào pixels. | Resize/encode từ bitmap hiển thị đúng. | Orientation=1/không cần tag, không được giữ 6. |
| Decoder chỉ trả raw pixels và orientation tag chưa áp. | Áp matrix EXIF (cả mirror), sau đó resize/encode. | Pixels đúng chiều, Orientation=1. |
| Original phải giữ nguyên. | Không mutate source; tạo derived file riêng. | Original còn orientation gốc, derived normalized. |

Khi dùng `ExifInterface.saveAttributes()` để ghi thẻ, chỉ làm trên **file writable do ứng dụng sở hữu** và với định dạng có hỗ trợ, tránh sửa ảnh thư viện/URI của người khác. **Không copy metadata XMP/EXIF nguyên gói** chỉ vì cần giữ ICC: chuyển đổi màu phải là chính sách riêng.

### 11.4. Xác minh sau khi ghi tệp

Checklist code-level cho tệp Android mới:

1. File tồn tại, non-zero bytes, dung lượng không vượt limit.
2. Decoder đọc lại được ít nhất header/dimensions; kiểm `width/height` đúng policy.
3. Orientation nhìn đúng qua golden fixture, không double rotation.
4. Scan EXIF/XMP/private metadata theo policy để xác nhận **không có GPS** ngoài allowlist.
5. ICC/color appearance đạt mục tiêu; ảnh alpha được flatten đúng nếu là JPEG.
6. File digest tính từ **bytes cuối cùng**, không từ input stream hoặc bitmap trước encode.
7. Chỉ sau các bước cần thiết mới ghi trạng thái “ảnh sẵn sàng upload” vào local DB/outbox.

### 11.5. Gợi ý xử lý nền và hủy công việc

Decode/encode file lớn chạy trên dispatcher nền:

```kotlin
import android.content.ContentResolver
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.coroutines.coroutineContext

suspend fun prepareJpegVariant(
    resolver: ContentResolver,
    uri: Uri,
    appPrivateDirectory: File
): File = withContext(Dispatchers.IO) {
    coroutineContext.ensureActive()
    val bitmap = if (android.os.Build.VERSION.SDK_INT >= 28) {
        decodeBoundedBitmap(resolver, uri, 1600)
    } else {
        decodeSampledLegacy(resolver, uri, 1600)
            ?: error("Unable to decode image")
    }
    coroutineContext.ensureActive()

    // Production: normalize orientation, handle alpha/color policy,
    // verify privacy metadata and output file before durable commit.
    encodeJpegToPrivateFile(bitmap, appPrivateDirectory, 80)
}
```

Ví dụ này **chưa hoàn chỉnh để ship** vì legacy decode chưa xử lý EXIF Orientation và alpha/color có thể cần xử lý. Trong production, nếu bitmap là tài nguyên do job sở hữu, giải phóng tham chiếu khi xong; không gọi `recycle()` lên bitmap đang được UI hoặc tác vụ khác dùng chung. `ensureActive` trước/sau decode **không làm native decoder tự động cancel giữa chừng**, nên vẫn cần concurrency limit, timeouts và quy trình không ghi DB nếu job đã hủy.

## 12. iOS: Photo Picker/PhotosUI và vòng đời quyền truy cập nguồn

### 12.1. Chọn ảnh khác với tự truy vấn toàn thư viện

Nếu user chỉ cần đính kèm ảnh đã chọn:

- Dùng `PhotosPicker` (SwiftUI) hoặc `PHPickerViewController` theo deployment target/UI stack.
- Không yêu cầu toàn quyền Photo Library chỉ để user tự chọn một ảnh theo giao diện picker.
- Nhận `PhotosPickerItem` hoặc item provider/transfer representation, rồi import có kiểm soát.
- Nếu cần asset metadata nguyên trạng, Live Photo, edit ảnh gốc hoặc quản lý cả thư viện, đánh giá Photos framework, các quyền/limited library và policy riêng.

Ví dụ giao diện SwiftUI:

```swift
import SwiftUI
import PhotosUI

struct ChooseReceiptPhotoView: View {
    @State private var selectedItem: PhotosPickerItem?

    var body: some View {
        PhotosPicker(
            selection: $selectedItem,
            matching: .images
        ) {
            Label("Chọn ảnh đính kèm", systemImage: "photo")
        }
        .onChange(of: selectedItem) { item in
            guard let item else { return }
            // Giao item cho import coordinator theo policy.
            // Không giữ chỉ một UIImage trong UI memory.
        }
    }
}
```

Nếu dùng mẫu `loadTransferable(type: Data.self)` cho ảnh nguồn rất lớn, app có thể giữ **toàn bộ encoded bytes** trong RAM, sau đó thêm một full-size decode và tăng peak memory. Với media lớn, ưu tiên **file-backed Transferable/NSItemProvider file representation** hoặc pipeline có thể truy cập file/stream và copy vào vùng staging, sau đó tạo thumbnail bằng Image I/O.

### 12.2. File representation cần copy trước khi callback kết thúc

Ảnh từ `PhotosPickerItem/NSItemProvider` có thể xuất hiện dưới dạng **temporary file URL**, URL được provider cấp quyền trong một phạm vi nhất định hoặc dữ liệu được hệ thống transcode để tương thích. Không lưu trần `URL.absoluteString` vào DB rồi upload sau nhiều ngày. Luồng an toàn:

1. User chọn ảnh.
2. Import API cấp file/data/asset representation.
3. **Copy** file được cấp vào staging thuộc sandbox khi còn được phép.
4. Đọc metadata/type/dimensions và quyết định bảo tồn gốc hay transcode.
5. Tạo derived file cho upload.
6. Commit DB record + outbox, rồi mới báo “Đã lưu trên thiết bị”.

Một ảnh HEIC chọn từ Photos có thể được chuyển thành representation khác tùy lựa chọn API/chế độ compatibility. **Không mặc định bytes nhận được giống nguyên gốc trong thư viện** hoặc chứa toàn bộ EXIF từ ảnh ban đầu; nếu nghiệp vụ chứng cứ cần nguyên trạng, phải test representation mode và quyền tiếp cận asset thực tế.

### 12.3. Đối với ảnh camera mới chụp

Khi dùng AVFoundation (`AVCapturePhotoOutput`), đầu ra có thể chứa **processed image**, metadata và tùy cấu hình cả RAW/depth/capture data. Ứng dụng nên:

- Quyết định có lưu output original hay chỉ bản upload.
- Không đưa raw full-resolution pixel buffer lên main thread.
- Áp orientation/color/HDR metadata chính xác theo format xuất.
- Không tự chèn GPS EXIF nếu người dùng chỉ cho phép camera mà không cho phép location.
- Quản camera session theo lifecycle/permission; không giữ active khi màn hình đã đóng trái mục đích.

### 12.4. iOS privacy permission và metadata

Quyền truy cập **Camera**, **Photo Library** và **Location** là các loại quyền khác nhau; chọn ảnh qua Photos Picker thường không đòi quyền đọc toàn bộ thư viện. Một ảnh được user chọn vẫn có thể chứa EXIF GPS; **quyền đọc ảnh không tự đồng nghĩa người dùng muốn công khai vị trí chụp**. Export pipeline phải áp dụng metadata policy ngay cả khi hệ điều hành không yêu cầu thêm location permission để đọc bytes đã được chia sẻ.

## 13. iOS: downsampling với Image I/O thay vì UIImage full-resolution

### 13.1. Vì sao Image I/O phù hợp?

`CGImageSource` cho phép đọc thông tin ảnh từ URL/data provider và tạo **thumbnail ở kích thước mục tiêu**. Các option quan trọng:

- `kCGImageSourceShouldCache: false` khi tạo source để tránh decode eager ngoài ý muốn.
- `kCGImageSourceCreateThumbnailFromImageAlways: true` để tạo thumbnail thay vì chỉ dùng thumbnail sẵn có.
- `kCGImageSourceThumbnailMaxPixelSize` để giới hạn chiều dài.
- `kCGImageSourceCreateThumbnailWithTransform: true` để áp orientation/transform theo metadata.

Đây là cách tiết kiệm bộ nhớ hơn việc tạo `UIImage(contentsOfFile:)` full-res rồi vẽ lại bằng `UIGraphicsImageRenderer` mà không kiểm memory budget.

### 13.2. Swift: decode downsampled và encode JPEG

Ví dụ dùng **file input đã được app stage** và một **temp output URL** thuộc thư mục app-private. Để đơn giản, đoạn mã chỉ chấp nhận ảnh tĩnh một frame và dùng JPEG 8-bit; ảnh có animation, alpha cần bảo toàn, RAW hoặc HDR quan trọng phải vào pipeline khác.

```swift
import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

enum ImagePipelineError: Error {
    case cannotReadSource
    case unsupportedFrameCount
    case invalidDimensions
    case cannotCreateThumbnail
    case cannotCreateDestination
    case cannotFinalize
}

func exportBoundedJpeg(
    inputURL: URL,
    temporaryOutputURL: URL,
    maxLongEdge: Int = 1600,
    quality: CGFloat = 0.80
) throws {
    precondition(maxLongEdge > 0 && maxLongEdge <= 8192)
    precondition(quality >= 0 && quality <= 1)

    let sourceOptions: [CFString: Any] = [
        kCGImageSourceShouldCache: false
    ]
    guard let source = CGImageSourceCreateWithURL(
        inputURL as CFURL,
        sourceOptions as CFDictionary
    ) else {
        throw ImagePipelineError.cannotReadSource
    }
    guard CGImageSourceGetCount(source) == 1 else {
        throw ImagePipelineError.unsupportedFrameCount
    }

    // Guard trước decode; ngưỡng là policy minh họa.
    guard let props = CGImageSourceCopyPropertiesAtIndex(
        source, 0, nil
    ) as? [String: Any],
          let width = props[kCGImagePropertyPixelWidth as String] as? Int,
          let height = props[kCGImagePropertyPixelHeight as String] as? Int,
          width > 0, height > 0,
          width <= 20000, height <= 20000,
          Int64(width) * Int64(height) <= 100_000_000 else {
        throw ImagePipelineError.invalidDimensions
    }

    let thumbnailOptions: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxLongEdge,
        kCGImageSourceShouldCache: false
    ]
    guard let image = CGImageSourceCreateThumbnailAtIndex(
        source, 0, thumbnailOptions as CFDictionary
    ) else {
        throw ImagePipelineError.cannotCreateThumbnail
    }

    guard let destination = CGImageDestinationCreateWithURL(
        temporaryOutputURL as CFURL,
        UTType.jpeg.identifier as CFString,
        1,
        nil
    ) else {
        throw ImagePipelineError.cannotCreateDestination
    }

    let encodeProperties: [CFString: Any] = [
        kCGImageDestinationLossyCompressionQuality: quality
    ]
    // Không merge/source-copy toàn bộ EXIF/GPS dictionary.
    CGImageDestinationAddImage(
        destination, image, encodeProperties as CFDictionary
    )
    guard CGImageDestinationFinalize(destination) else {
        throw ImagePipelineError.cannotFinalize
    }
}
```

**Đúng phạm vi ví dụ:** đây là một hàm **tạo bản JPEG tĩnh** từ Image I/O, không phải full workflow bảo toàn màu/HDR, privacy-audited, cancellation-safe. Nó **không cố ý sao chép EXIF/XMP/GPS từ nguồn** nhưng **chưa chứng minh mọi metadata riêng tư đã bị loại**: cần audit output bằng Image I/O/metadata parser, kiểm không gian màu, alpha flatten, pixel dimensions và file size trước khi promote thành durable upload file.

Để tránh tồn dư file bị lỗi, caller cần:

1. Tạo `temporaryOutputURL` duy nhất trong app sandbox.
2. Dùng queue/actor phù hợp để chạy mã decode/encode ngoài main khi ảnh lớn.
3. Khi hàm thành công, validate **decoded output** và metadata policy.
4. Chuyển temp file sang durable file path theo quy trình promote an toàn.
5. Khi thất bại/cancel, xóa temp có kiểm soát; không xóa source ảnh người dùng.

### 13.3. Đọc metadata đầu vào/đầu ra với Image I/O

```swift
import Foundation
import ImageIO

struct PhotoMetadataAudit: Equatable {
    let hasGPS: Bool
    let hasEXIF: Bool
    let hasTIFF: Bool
    let pixelWidth: Int?
    let pixelHeight: Int?
}

func inspectImageMetadata(url: URL) -> PhotoMetadataAudit? {
    guard let source = CGImageSourceCreateWithURL(
        url as CFURL, nil
    ), let props = CGImageSourceCopyPropertiesAtIndex(
        source, 0, nil
    ) as? [String: Any] else {
        return nil
    }

    return PhotoMetadataAudit(
        hasGPS: props[kCGImagePropertyGPSDictionary as String] != nil,
        hasEXIF: props[kCGImagePropertyExifDictionary as String] != nil,
        hasTIFF: props[kCGImagePropertyTIFFDictionary as String] != nil,
        pixelWidth: props[kCGImagePropertyPixelWidth as String] as? Int,
        pixelHeight: props[kCGImagePropertyPixelHeight as String] as? Int
    )
}
```

Hàm này kiểm **GPS dictionary ở lớp properties mà Image I/O báo**. Nó không thể chứng minh không còn XMP/private tags hoặc thông tin nhạy cảm được vẽ trực tiếp vào pixels. Metadata privacy sign-off cần **kiểm tra nhiều namespaces/format** theo allowlist của sản phẩm và test file thực tế.

### 13.4. Nhóm ảnh nhiều frame, HEIF auxiliary assets và Live Photo

`CGImageSourceGetCount(source)` có thể khác 1 đối với ảnh nhiều frame hoặc container có nhiều image resources. Trong ví dụ, trường hợp này được báo `unsupportedFrameCount` **thay vì tự lấy frame 0 và báo đã chuyển thành công**. Nếu sản phẩm muốn:

- Ảnh GIF/animated WebP → chọn giữ animation hoặc yêu cầu user xác nhận ảnh tĩnh.
- Live Photo → phải xử lý phần ảnh và video/paired resources theo API đúng; một JPEG mới không còn là Live Photo.
- HEIF HDR/depth/multi-image → xác định primary image, gain map, auxiliary resources và output policy.
- RAW → đi qua decode/color workflow chuyên dụng, không dùng JPEG thumbnail làm bảo đảm chất lượng bản gốc.

Sự cẩn trọng này cần thiết nhất khi hình ảnh là bằng chứng: **lấy frame đầu rồi bỏ thông tin còn lại mà không thông báo có thể làm sai nội dung**.

## 14. Quản lý màu, alpha và HDR

### 14.1. Profile màu không giống metadata GPS

ICC profile giúp trình xem diễn giải/mapping các giá trị màu. Ảnh nguồn có thể ở **sRGB**, **Display P3** hoặc profile khác. Khi resample/encode:

- Nếu đầu nhận chỉ hỗ trợ sRGB đáng tin cậy, có thể **convert pixel values sang sRGB** rồi gắn/mô tả output nhất quán.
- Nếu cần giữ wide color, phải bảo đảm codec, output profile và viewer/backend đều hỗ trợ.
- Không chỉ **xóa ICC profile** khỏi dữ liệu P3 rồi xem nó là sRGB; màu có thể lệch dù file vẫn mở được.
- Không coi quality cao là bảo đảm màu chính xác; color transform và clipping có thể là nguồn sai khác lớn hơn compression.

### 14.2. iOS và CGImage/UIImage

`CGImage` có color space và pixel representation; `UIImage` còn có scale/orientation phục vụ hiển thị. Việc gọi `image.cgImage` không nhất thiết đã “bake” mọi transform từ `UIImage.imageOrientation`. Vì vậy Image I/O thumbnail transform thường là đường rõ ràng khi bắt đầu từ file có orientation metadata.

Khi cần convert P3 sang sRGB, sử dụng Core Graphics/Core Image với **destination color space rõ ràng** và kiểm golden image; không giả rằng `CGImageDestinationAddImage` với quality 0.8 tự chọn conversion đúng cho mọi content.

### 14.3. HDR/10-bit/dynamic range

Ảnh HEIF mới có thể chứa HDR/dynamic range cao hơn JPEG SDR 8-bit thông thường. Nếu xuất thành JPEG phục vụ backend cũ, sản phẩm cần quyết định rõ **tone-map** như thế nào và kiểm highlight/shadow/gamma. Không chỉ áp chất lượng 100 để “giữ HDR” — quality không đổi giới hạn biểu diễn của định dạng đầu ra.

### 14.4. Text, barcode, grayscale và đường viền

Ảnh biên lai/chứng từ chứa chữ nhỏ, đường biên sắc và barcode rất nhạy với **JPEG ringing/blocking artifacts** và downsampling. Một hình 4032 px giảm xuống 640 px rồi JPEG quality 85 có thể nhỏ nhưng **không quét được mã**. Test bằng OCR/barcode reader thực tế ở kích thước đầu ra, không chỉ xem thumbnail đẹp trên màn hình nhỏ.

### 14.5. Bảng chính sách nội dung

| Nội dung | Chiến lược ưu tiên kiểm thử | Lưu ý |
| --- | --- | --- |
| Ảnh hiện trường nhiều chi tiết | JPEG/HEIC đã xác minh + downsample giữ nội dung chính. | Tránh over-compression; kiểm chữ trên nhãn. |
| Screenshot UI có chữ | PNG/WebP lossless hoặc JPEG chất lượng cao nếu bắt buộc. | Kiểm độ sắc nét văn bản. |
| Logo/nền trong suốt | PNG hoặc định dạng có alpha; flatten có chủ đích nếu JPEG. | Kiểm halo/viền alpha. |
| QR/Barcode để hệ thống đọc lại | Lossless hoặc mức chất lượng/dimensions được test quét thành công. | Không crop mất quiet zone. |
| Ảnh HDR/ảnh màu sản phẩm | Giữ profile/dynamic range hoặc color-convert có kiểm chứng. | Không chỉ tăng JPEG quality để giữ màu. |
| Ảnh cần nguyên trạng | Lưu original immutable và tạo derivatives tách riêng. | Hash, access control, privacy của metadata gốc. |

## 15. Metadata privacy: loại bỏ theo allowlist, không chỉ “xóa GPS EXIF”

### 15.1. Chính sách mặc định cho ảnh biên nhận

Trong ứng dụng giao nhận giả định, không có nghiệp vụ nào cần biết chính xác vị trí **nơi ảnh gốc được chụp**. Vì thế:

- Không đưa GPS EXIF, GPS XMP hoặc tọa độ trong private vendor tags lên backend.
- Không gửi camera serial, device owner name, comment hoặc lịch sử chỉnh sửa nếu không có hợp đồng rõ.
- Không tự thêm GPS của **vị trí upload hiện tại** vào ảnh để “thay thế” GPS cũ; nó không phản ánh nơi chụp.
- Sau khi áp orientation, ghi file output ở hướng bình thường.
- Bảo đảm màu hiển thị đúng theo color policy (ví dụ sRGB nếu server/clients chỉ được kiểm với sRGB).
- Ghi vào DB riêng `attachmentId, sourceType, outputWidth/Height, uploadMIME, uploadHash, metadataPolicyVersion` thay vì nhồi các trường nghiệp vụ vào EXIF.

**Giữ tối thiểu** không có nghĩa mọi thông tin không gian màu đều bị loại; một ảnh muốn hiển thị chính xác cần có conversion và mô tả màu thích hợp. Chính sách metadata phải phân biệt **thẻ riêng tư** với **thẻ kỹ thuật cần render đúng**.

### 15.2. Quy trình export cho từng metadata namespace

```text
Input:
  JPEG/HEIC/PNG/etc.
  EXIF/TIFF/GPS
  XMP/IPTC/private fields
  ICC profile / color interpretation
  auxiliary images / EXIF thumbnail / gain map

Policy:
  accepted input formats, frame count and pixel cap
  orientation: normalize to upright pixels
  location: drop embedded GPS by default
  author/device data: drop unless explicitly allowed
  color: convert/retain intentionally
  output MIME: backend-supported type
  metadata version: uploadPolicyVersion=1

Output audit:
  decode and verify output width/height/orientation
  inspect EXIF GPS and XMP/private metadata
  compare required color appearance/profile
  reject output violating policy
  record derived-file hash and metadata-policy version
```

Chỉ **không truyền source EXIF dictionary** khi gọi encoder là bước đầu tốt, nhưng không đủ làm bằng chứng mọi loại metadata đã biến mất trên mọi container. Một số encoder/copy path có thể giữ source properties, ICC hoặc XMP. **Đọc lại file đầu ra bằng parser phù hợp**, kiểm hợp đồng và chỉ khi đạt mới cho upload.

### 15.3. Không copy metadata cũ bằng thao tác tiện lợi

Phản mẫu:

```text
1. Decode source and fix orientation.
2. Encode JPEG.
3. Copy EVERY original EXIF/XMP key "to preserve quality".
4. Upload.

Possible result:
  GPS still present
  device serial leaks
  Orientation=6 still present even after rotating pixels
  app/user comments transferred unexpectedly
```

Chất lượng pixel **không nằm trong mọi tag EXIF**. Nếu cần giữ ngày/điều kiện chụp, lựa chọn **những trường được phép, độ tin cậy và cách biểu diễn** rõ thay vì copy tất cả metadata. Ví dụ nếu đã chuẩn hóa pixels, chỉ đặt Orientation=1 chứ không giữ tag gốc.

### 15.4. Nếu sản phẩm cần vị trí thật sự

Ví dụ báo cáo tai nạn giao hàng yêu cầu tọa độ **tại thời điểm nhân viên lập biên nhận**. Đây là một yêu cầu dữ liệu địa lý riêng:

1. Giải thích mục đích và xin location permission đúng thời điểm/OS policy.
2. Lấy location cùng `capturedAt, accuracy, source` nếu được phép; cho fallback nếu không có.
3. Gắn tọa độ vào **record nghiệp vụ được phân quyền**, không tự dựa vào GPS EXIF vì ảnh có thể được chụp trước đó nhiều ngày.
4. Nếu buộc phải embed GPS, đưa vào metadata allowlist rõ và bảo đảm người dùng/đơn vị nhận biết.
5. Khi chia sẻ ảnh công khai, tạo một **bản chia sẻ đã strip GPS** độc lập; không gửi bản gốc nhạy cảm.

**Location permission và photo selection là các luồng đồng ý khác nhau.** Ảnh có GPS từ quá khứ không làm app mặc nhiên được phép phân phối tọa độ đó.

### 15.5. Chống dò dữ liệu từ metadata đã ẩn

Thử file export bằng **ít nhất hai con đường**:

- Parser chuyên dụng nhận các nhóm metadata mà app tuyên bố hỗ trợ (EXIF, XMP, IPTC, color profile).
- Chương trình kiểm thử độc lập hoặc decoder trên backend/CDN để phát hiện metadata bất ngờ.

Tuy nhiên metadata đã bỏ hết vẫn có thể lộ vị trí qua **biển số, tên cửa hàng, địa danh, màn hình chứa tài khoản** trong pixels. Nếu sản phẩm cần làm mờ/ẩn thông tin trong ảnh, đó là bước **redaction bằng pixel** có test riêng; không thay bằng xóa EXIF.

### 15.6. Security khi import file không tin cậy

Nguồn ảnh có thể bị hỏng, có header giả hoặc bị chế tạo để ép decoder dùng nhiều tài nguyên:

- Kiểm bytes/pixels/frame count trước khi tạo full raster.
- Không tin filename extension/MIME khai báo mà bỏ qua decoder thực tế.
- Có giới hạn thời gian, số job đồng thời và tổng dung lượng staging.
- Không parse XMP/private metadata chưa được kiểm soát bằng regex trên toàn file nếu có parser phù hợp.
- Giữ thư viện decode/metadata được cập nhật; không lôi mã decoder tự viết không được audit vào production.
- Xử lý lỗi an toàn, **không đưa đường dẫn nội bộ và metadata nhạy cảm vào thông báo người dùng**.

Một ảnh 100 KB vẫn có thể tuyên bố dimensions cực lớn và đe dọa RAM khi giải mã; **giới hạn bytes file đơn thuần chưa đủ**.

## 16. Thực thi không chặn UI và quản lý vòng đời

### 16.1. Decode/encode là công việc tốn CPU và RAM

Các thao tác sau không nên chạy trong một callback UI khiến màn hình treo:

- Đọc/parse ảnh 12–50 MP.
- Áp orientation/crop/filter và convert color space.
- Encode JPEG/HEIC nhiều lần để thử kích thước.
- Tính hash cho tệp lớn và kiểm metadata sâu.

Android có thể dùng coroutine `Dispatchers.IO/Default` theo loại việc và giới hạn concurrency; iOS dùng `Task.detached`/actor/operation queue theo ownership phù hợp. Tuy nhiên **đẩy việc sang một background thread không làm nó tự bền qua process death**.

### 16.2. Tách “xử lý ảnh” và “tải ảnh lên”

```mermaid
flowchart TD
    A["User chọn/chụp ảnh"] --> B["Import/coarse metadata + staging"]
    B --> C["Image processor bounded decode + encode"]
    C --> D["Verify + publish derived file"]
    D --> E["DB transaction: attachment + outbox"]
    E --> F["UI: Lưu trên thiết bị"]
    E --> G["Background upload scheduler"]
    G --> H{"OS/network cho phép?"}
    H -->|Chưa| I["Giữ PENDING trong DB"]
    H -->|Có| J["POST/PUT upload idempotent từ file"]
    J --> K["ACK hoặc retry/needs-action"]
```

Nếu user thoát màn hình sau khi file đã được commit vào DB và outbox, upload vẫn có thể tiếp tục theo OS. Nhưng nếu user rời màn hình **trong lúc ảnh mới chỉ là URI tạm chưa import**, tác vụ phụ thuộc UI có thể bị hủy; cần trạng thái **“Đang chuẩn bị ảnh”** và chiến lược restore rõ.

### 16.3. Android lifecycle và WorkManager

WorkManager có ý nghĩa với **upload đã được lưu bền và có thể hoãn**, không phải cơ chế bảo đảm ImageDecoder tiếp tục chạy nếu process bị kill ở giữa. Có thể design:

1. UI import source vào app-private file.
2. Enqueue một **durable image-processing operation** riêng nếu việc chuẩn bị dài và phải tiếp tục sau restart; worker có thể đọc lại file, tái xử lý idempotent và checkpoint.
3. Sau khi output được kiểm, DB ghi attachment+upload outbox.
4. WorkManager upload chỉ đọc file output.

Nếu tất cả ảnh nhỏ và thao tác chuẩn bị chạy khi UI còn mở, có thể không cần WorkManager riêng cho transform; cần đo UX/lifecycle. Tránh một chuỗi jobs phụ thuộc CPU quá dài chỉ để xử lý thumbnail không quan trọng.

### 16.4. iOS background execution

`BGTaskScheduler` có thể hữu ích cho công việc **deferrable** theo điều kiện hệ điều hành; không bảo đảm callback chạy tức thời sau khi user tắt màn hình. Background `URLSession` thích hợp cho một số upload từ **file** đã được ghi bền và cấu hình session/delegate phù hợp; không tự giữ một `UIImage` trong RAM khi app suspend.

Khi app mở lại, repository cần kiểm những trạng thái:

- Source đã import nhưng output chưa tạo → có thể xử lý lại theo policy.
- Output file đã có nhưng DB chưa commit → orphan file cần garbage collection cẩn thận.
- DB đã commit nhưng output file bị xóa/hỏng → `NEEDS_ACTION`, không báo đã upload.
- Server đã nhận nhưng ACK bị mất → retry hoặc đối soát cùng operation ID, không tạo attachment mới.

### 16.5. Đừng lưu “trạng thái đang nén” như dữ liệu hoàn tất

`@State`/`remember` có thể giữ progress trong UI, nhưng **không** chứng minh file đã tồn tại. UI nên phân biệt:

```text
SELECTED_SOURCE
  -> IMPORTING
  -> PROCESSING
  -> VALIDATING
  -> SAVED_LOCALLY
  -> QUEUED_FOR_UPLOAD
  -> UPLOADING
  -> SERVER_ACKED
        or NEEDS_RETRY / NEEDS_USER_ACTION
```

Trạng thái `SAVED_LOCALLY` chỉ xuất hiện sau khi file cần thiết và DB record có đủ tính bền theo contract. **Progress=100%** trên UI encode không tự tương đương backend ACK.

### 16.6. Hủy việc và cleanup

Khi user hủy import:

- Ngừng tạo các bản dẫn xuất nếu việc đó thuộc một intent chưa được commit.
- Chỉ xóa temp files **còn thuộc operation đã hủy**; không xóa một file đang được worker khác dùng.
- Không xóa ảnh gốc trong thư viện hoặc camera roll khi user chỉ hủy attach.
- Nếu file đã được commit vào một biên nhận, chuyển sang luồng **Remove attachment** theo business policy, không chỉ cancel coroutine.
- Ghi state/operation ID để callback encode hoàn thành muộn không tự thêm lại ảnh đã bị user xóa.

Một structured concurrency `Task.cancel()` hoặc `Job.cancel()` có thể không ngắt ngay native encode I/O đang chạy. Cần kiểm trạng thái intent/epoch trước khi **publish kết quả vào database/UI**.

## 17. Offline-first: ảnh, hash, transaction và outbox

### 17.1. Vì sao phải persist file trước outbox?

Giả sử app lưu record `Attachment(PENDING)` trong SQLite nhưng ảnh chỉ còn ở `UIImage`/`Bitmap` thuộc ViewModel. Khi OS kill process, outbox sống nhưng ảnh đã mất — worker không có bytes để upload.

Một quy trình bền:

1. Import nguồn khi còn quyền.
2. Viết file dẫn xuất đã kiểm vào app-private staging.
3. Đảm bảo output đã đóng/flush và có thể đọc lại.
4. Promote file tới **stable app-owned path**.
5. Trong local transaction, ghi attachment row và upload operation với đường dẫn/checksum/metadata policy.
6. Nếu transaction fail, đánh dấu file orphan để cleanup sau; **không báo đã lưu**.

Tệp ảnh và SQLite/Core Data không cùng một transaction vật lý. Phải xử lý **crash windows** và orphan garbage collection, không chỉ viết `transaction { insertAttachment() }` rồi tuyên bố cả file system đã atomic.

### 17.2. Schema local giả định

```text
Attachment:
  attachmentID           UUID
  ownerRecordID          String
  accountID/tenantID     String
  outputFileRelativePath String
  outputFormat           "image/jpeg"
  outputBytes            Int64
  outputWidth            Int
  outputHeight           Int
  outputSHA256           hex digest
  metadataPolicyVersion  Int
  sourceAvailability     ORIGINAL_KEPT | DERIVED_ONLY
  attachmentState        PROCESSING | SAVED | MISSING_FILE | REMOVED

UploadOperation:
  operationID            UUID (stable across retries)
  attachmentID           UUID
  accountID/tenantID     String
  payloadFingerprint     hash of immutable upload contract
  expectedOwnerRevision  optional
  status                 PENDING | IN_FLIGHT | RETRY_WAIT | ACKED
  attemptCount           Int
  retryAt                Timestamp?
  serverAssetID          optional
```

**Không lưu access/refresh token vào attachment/outbox** để “dùng lại khi retry”. Worker lấy credential hợp lệ cho **đúng account**, server kiểm lại authorization. Một operation ID là định danh nghiệp vụ, không phải chứng thực.

### 17.3. Hai file có cùng pixels vẫn có thể là hai attachment khác

Nếu user đính cùng một ảnh vào hai biên nhận độc lập, **hai attachment operations** có thể hợp lệ. SHA-256 của file giúp:

- Kiểm integrity sau staging/upload.
- Hỗ trợ cache/dedup **nội dung** khi hợp đồng backend cho phép.
- Kiểm lại file không bị thay đổi giữa lúc tạo outbox và lúc gửi.

Nhưng SHA-256 **không phải operation ID** và không tự chứng minh người dùng chỉ định đính kèm một lần. Nếu cần dedup content, phải tách khỏi idempotency ở tầng nghiệp vụ. Đừng làm “hai nội dung giống nhau chỉ gửi một biên nhận” chỉ dựa trên hash.

### 17.4. Upload idempotent khi mạng chập chờn

Một ví dụ:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Android/iOS App
    participant DB as Local DB + File
    participant S as Backend
    U->>APP: Chọn ảnh
    APP->>APP: Downsample + encode + strip metadata
    APP->>DB: Persist file/attachment OP-IMG-001
    DB-->>APP: Local commit OK
    APP-->>U: Đã lưu trên thiết bị
    APP->>S: Upload OP-IMG-001 (file hash H)
    S->>S: Commit asset + idempotency ledger
    S--xAPP: Mất phản hồi sau commit
    APP->>DB: Giữ operation outcome unknown/retry
    APP->>S: Retry cùng OP-IMG-001, hash H
    S-->>APP: Replay receipt của asset đã lưu
    APP->>DB: Mark ACKED for same operation
```

Nếu backend đã commit nhưng ACK bị mất, client **không tạo operation ID mới** và không nén lại ảnh với quality khác rồi gửi dưới cùng key. Snapshot bytes/hash của operation đã gửi phải ổn định; nếu người dùng thay ảnh, đó là **ý định mới** với operation ID/payload mới.

### 17.5. Các cửa sổ dễ crash và cách phục hồi

| Thời điểm bị kill/mất điện | Dữ liệu có thể tồn tại | Cách phục hồi |
| --- | --- | --- |
| Sau picker, chưa copy file | Chỉ còn URI/URL tạm. | UI báo cần chọn lại nếu grant không còn; không bịa file. |
| Copy source đang dở | Temp file không hoàn chỉnh. | Bỏ temp theo owner/age, cho import lại. |
| Derived output ghi dở | File `.tmp`. | Kiểm magic/size, bỏ temp không hợp lệ. |
| Output đã promote, DB chưa commit | Orphan file. | Cleanup sau retention/lease check hoặc recover có căn cứ. |
| DB commit, trước upload | Stable attachment+outbox. | Restart worker, đọc file từ storage. |
| Backend commit, response bị mất | File vẫn còn, local operation retry. | Retry/lookup cùng operation ID/bytes. |
| ACK local đã ghi | Có receipt server. | Cleanup theo policy, không xóa ảnh cần giữ để tra cứu. |

Không xóa tệp ngay sau một timeout HTTP: server có thể đã nhận, nhưng client còn cần file để đối soát. Retention/cleanup phải có reference count/worker lease và chính sách xóa rõ để không gây race với upload đang chạy.

### 17.6. File protection và giới hạn nền

Android app-private storage và iOS app sandbox có cơ chế bảo vệ nhưng **không bảo đảm dữ liệu mã hóa/không thể truy cập đối với mọi kẻ tấn công**. Khi file nhạy cảm, áp dụng policy bảo vệ dữ liệu nền tảng, cân nhắc encryption-at-rest phù hợp, quyền thư mục, backup policy và trường hợp thiết bị đã khóa.

Trên iOS, Data Protection class có thể làm background URLSession/worker **không đọc được tệp khi điện thoại khóa**, tùy policy/khả năng OS. Trên Android, đánh giá vùng credential-encrypted/device-encrypted storage, tình huống trước khi user unlock và các ràng buộc phù hợp. **Không hạ protection vô cớ chỉ để upload nền dễ hơn**; nếu cần, thiết kế lịch upload hoặc loại tệp và quyền truy cập được review.

## 18. Tính đúng, hiệu năng và chiến lược giảm dung lượng có điều kiện

### 18.1. Cách xác định byte budget

Giả sử server có giới hạn **2 MiB cho một ảnh biên nhận** trong một bài toán giả định. Đặt các mục tiêu riêng:

- Pixel budget, ví dụ long edge tối đa 1600.
- MIME allowlist: `image/jpeg`.
- Quality range có thể chấp nhận, ví dụ `0.68–0.85` tùy encoder.
- Bytes tối đa sau encode: `2 × 1024 × 1024 = 2.097.152 bytes`.
- Chất lượng bắt buộc: mã kiện và vùng hỏng còn đọc được.
- Metadata policy: không có GPS/XMP nhạy cảm.

Nếu bản xuất ở quality 0.8 vượt 2 MiB, không được báo “đã nén theo quality nên chắc chắn đạt”. Cần đo tệp, điều chỉnh policy có giới hạn hoặc yêu cầu dùng bản gốc qua upload chuyên dụng nếu nghiệp vụ không cho phép mất chi tiết.

### 18.2. Điều chỉnh quality bằng một tập thử có giới hạn

Một chiến lược có thể là:

```text
source already downsampled to an approved pixel budget
for candidate quality in [85, 78, 70]:
    encode from SAME pixel source, never from previous JPEG
    validate orientation/metadata/byte count
    if fits size budget AND passes quality threshold:
        select this output; stop

if no candidate accepted:
    mark NEEDS_ACTION or choose a documented higher-capacity route
    do NOT silently upload a blurred unusable receipt
```

Với các lần thử nhiều quality, phải giới hạn **CPU/pin, số tệp temp và concurrency**. Nếu sản phẩm đòi bằng chứng chi tiết, ưu tiên điều chỉnh điều kiện server/định dạng thay vì tiếp tục giảm chất lượng tới mức hỏng chữ.

### 18.3. Đo RAM và thời gian tại các pha

| Pha | Chỉ số nên đo | Nguy cơ |
| --- | --- | --- |
| Open source/header | Bytes nguồn, type, dimensions, thời gian đọc. | URI hết quyền/cloud download chậm. |
| Decode/downsample | Target dimensions, peak RSS/heap, CPU time. | OOM, decode full-res ngoài ý muốn. |
| Transform/crop/color | Kích thước intermediate, thời gian GPU/CPU. | Tạo nhiều bitmap copy, sai màu/orientation. |
| Encode | Output bytes, quality, thời gian, format. | Encoder quá chậm hoặc ảnh vượt quota. |
| Metadata audit | GPS/XMP/ICC flags và policy result. | Rò dữ liệu hoặc mất profile cần thiết. |
| Persist | File size/hash, transaction duration, disk quota. | Báo đã lưu khi còn temp/orphan. |
| Upload | Network bytes, retries, server status, server assetID. | Double upload, mất ACK, hết pin/network. |

Đo riêng **cold start, một ảnh, sáu ảnh liên tiếp, 20 ảnh liên tiếp**, và cả ảnh 48 MP nếu thiết bị mục tiêu hỗ trợ. Không lấy một benchmark ảnh màu đơn giản làm đại diện cho ảnh chụp chi tiết/biên nhận/chế độ thiếu sáng nhiều noise.

### 18.4. Quality measurement không chỉ là PSNR/SSIM

PSNR/SSIM hữu ích khi có ảnh tham chiếu, nhưng có thể không phản ánh điều quan trọng nhất của biên nhận: **mã hàng còn đọc được không**. Test:

- Khả năng đọc text nhỏ ở độ zoom cần thiết.
- QR/barcode scanning success rate nếu có.
- Số lượng chi tiết bị mất ở vết nứt/biên đối tượng.
- Màu vùng quan trọng theo bảng mẫu nếu domain yêu cầu.
- Mức artefacts JPEG (ringing/blocking/banding), alpha halo.
- Người dùng có nhìn được dấu hiệu quan trọng trên backend viewer hay không.

### 18.5. Lỗi xuất hiện khi encode qua nhiều lần

| Lỗi | Khả năng nguyên nhân | Cách sửa |
| --- | --- | --- |
| Ảnh quay ngang | Không áp EXIF Orientation trước encode. | Normalize orientation, golden fixtures. |
| Ảnh xoay hai lần | Đã xoay pixels nhưng vẫn giữ Orientation cũ. | Output pixels đúng + Orientation=1/absent. |
| Ảnh trước đẹp, sau mờ | Resize quá nhỏ hoặc re-encode nhiều lần. | Dùng source/bitmap chuẩn để encode, chọn quality budget. |
| Màu lệch | Bỏ ICC/đổi profile sai, HDR→SDR không tone-map. | Color management policy, profile and visual tests. |
| Viền đen ở logo | JPEG không có alpha, flatten ngầm. | PNG hoặc composite background có chủ đích. |
| Ảnh metadata vẫn có GPS | Chỉ xóa một EXIF tag nhưng còn XMP/namespace khác. | Allowlisted export + output inspection. |
| App OOM với sáu ảnh | Decode full-res đồng thời, giữ cache. | Bounded decode, concurrency limit, lifecycle cleanup. |
| Upload 413 Payload Too Large | Quality không bảo đảm bytes, thiếu đo output. | File-size audit, policy retries/alternate route. |
| Worker không mở được ảnh | URI picker hết quyền hoặc file nằm trong cache đã bị dọn. | Stage durable app-owned file trước commit outbox. |
| Ảnh upload trùng | Retry tạo operation mới hoặc mất idempotency. | Stable operationId/hash, server contract. |
| Metadata thời gian sai | Tin EXIF timestamp thiếu timezone. | Business capturedAt/confirmedAt riêng, provenance. |
| Một ảnh động thành một frame | Pipeline tĩnh tự lấy frame 0. | Định nghĩa animated/multi-frame policy và UI cảnh báo. |

## 19. Kiểm thử ảnh: từ unit pixels đến quyền riêng tư và tải lên

### 19.1. Chia ba tầng kiểm thử

| Tầng | Kiểm gì? | Có cần ảnh thực và điện thoại? |
| --- | --- | --- |
| **Pure unit tests** | Tính fit/fill, ratio, giới hạn pixels/bytes, route policy, chọn MIME/quality, dedup identities. | Không; dùng dimensions/fixtures nhỏ. |
| **Codec/metadata integration** | Decoder output, orientation 1–8, ICC, EXIF/XMP/GPS removal, file hash, type/alpha/HDR/animation. | Cần golden files và công cụ decode/metadata thật; có thể chạy trong CI theo nền tảng. |
| **Device/E2E** | Camera/Photo Picker, URI lifecycle, OOM, rotation, app kill, background upload, màn hình/server viewer. | **Có** cho các hành vi Android/iOS/permission/lifecycle. |

Một unit test khẳng định `fitWithin(4032×3024,1280×1280)=1280×960` **không chứng minh JPEG file đã được xuất đúng hướng hoặc xóa GPS**. Phải có test trên bytes thực tế sau encode và test end-to-end.

### 19.2. Kotlin: test phép fit với kích thước chuẩn

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ResizePolicyTests {
    @Test
    fun longEdge1280PreservesFourToThree() {
        val output = fitWithin(
            PixelSize(4032, 3024),
            PixelSize(1280, 1280)
        )
        assertEquals(PixelSize(1280, 960), output)
    }

    @Test
    fun box1280By720UsesContainNotCrop() {
        val output = fitWithin(
            PixelSize(4032, 3024),
            PixelSize(1280, 720)
        )
        assertEquals(PixelSize(960, 720), output)
    }

    @Test
    fun thumbnailLongEdge320() {
        val output = fitWithin(
            PixelSize(4032, 3024),
            PixelSize(320, 320)
        )
        assertEquals(PixelSize(320, 240), output)
    }

    @Test
    fun sourceSmallerThanBoundsIsNotUpscaled() {
        val output = fitWithin(
            PixelSize(800, 600),
            PixelSize(1600, 1600)
        )
        assertEquals(PixelSize(800, 600), output)
    }
}
```

**Cần thêm integration test cho ảnh có Orientation=6/8:** khi xét hướng hiển thị portrait, dimensions trước phép fit có thể là `3024×4032`; thumbnail long edge 320 phải có **240×320**, không nhầm 320×240.

### 19.3. Fixture ảnh cho CI

Một bộ golden test nên chứa:

```text
fixture_exif_orientation_1_to_8/
  asymmetric_text_and_arrows + all 8 EXIF orientation tags

fixture_gps/
  jpeg_gps_exif_and_xmp
  heif_gps_if_supported
  png_text_metadata_with_sensitive_string

fixture_color/
  sRGB test chart
  Display P3 / ICC profile
  HDR / gain-map input (if supported)
  transparent PNG with alpha edges

fixture_content/
  small text, QR/barcode, receipt
  high-noise low-light photograph
  12 MP / 48 MP photographs

fixture_invalid/
  truncated JPEG
  corrupted length/header
  unsupported type
  huge declared dimensions
  animated/multi-frame
```

Không cần lưu ảnh nhạy cảm thật vào test repository; tạo synthetic fixtures hoặc dữ liệu được phép dùng. Với metadata GPS, dùng **tọa độ giả** và kiểm bộ xuất đã loại những tag đó, tránh vô tình lưu vị trí người thật trong CI artifacts.

### 19.4. Ma trận 48 ca kiểm thử

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| IMG-01 | JPEG 4032×3024, fit long edge 1280. | Output 1280×960, không crop. | Unit/codec. |
| IMG-02 | JPEG 4032×3024, fit box 1280×720. | Output 960×720, không stretch. | Unit/codec. |
| IMG-03 | Ảnh portrait sau EXIF Rotation=6. | Hiển thị/encode portrait đúng, dimensions hoán đổi. | Codec. |
| IMG-04 | EXIF Orientation=2/4/5/7 (mirror). | Không đảo chữ/biểu tượng; normalized correctly. | Golden codec. |
| IMG-05 | Ảnh đã xoay pixels nhưng tag Orientation vẫn 6. | Audit phát hiện double-rotation risk, sửa tag. | Metadata. |
| IMG-06 | Chỉ thay EXIF DPI 72→300. | Số pixel giữ nguyên; không báo ảnh tăng độ nét. | Unit/metadata. |
| IMG-07 | Resize 1600 px nhưng file bytes vẫn trên quota. | Không coi quality là size guarantee; retry policy/needs-action. | Codec/domain. |
| IMG-08 | JPEG quality thấp làm mã kiện khó đọc. | Reject output theo readability threshold. | Visual/UX. |
| IMG-09 | Nén JPEG nhiều lần từ kết quả lần trước. | Test chứng minh suy giảm; pipeline dùng cùng nguồn. | Codec. |
| IMG-10 | PNG trong suốt bị xuất JPEG. | Chỉ được flatten lên nền do sản phẩm chọn; không viền đen. | Alpha/visual. |
| IMG-11 | Screenshot chữ nhỏ. | Lossless hoặc mã hóa đảm bảo đọc đúng; không nhòe chữ. | Content/codec. |
| IMG-12 | Ảnh RAW/DNG đầu vào. | Route tới pipeline chuyên biệt hoặc từ chối có giải thích. | Compatibility. |
| IMG-13 | Animated GIF/multi-frame HEIF. | Không âm thầm bỏ frame, có policy rõ. | Compatibility. |
| IMG-14 | HEIC được backend khai không hỗ trợ. | Transcode sang loại chấp nhận được hoặc lỗi rõ; MIME đúng. | API contract. |
| IMG-15 | File có extension jpg nhưng bytes không phải ảnh. | Decoder/type validation bắt lỗi. | Security. |
| IMG-16 | Ảnh có ICC Display P3. | Giữ/convert theo policy; màu không lệch ngoài ngưỡng. | Color. |
| IMG-17 | Ảnh HDR 10-bit được xuất JPEG SDR. | Tone-map/khả năng mất HDR được nhận diện và test. | HDR/color. |
| IMG-18 | Ảnh có EXIF GPS + XMP GPS. | Export không còn thông tin vị trí bị cấm trong mọi namespace kiểm soát. | Privacy. |
| IMG-19 | Ảnh có camera owner/serial/UserComment. | Không đưa metadata đó vào upload mặc định. | Privacy. |
| IMG-20 | Ảnh có DateTimeOriginal không có timezone. | Không tự coi timestamp là UTC chuẩn. | Metadata/domain. |
| IMG-21 | Android picker trả `content:// Uri`. | Đọc qua ContentResolver, không dùng File(uri.path). | Android. |
| IMG-22 | Android picker URI grant hết trước upload. | Ảnh đã được import sang app-private file, worker vẫn có bytes. | Android/lifecycle. |
| IMG-23 | Android app chỉ chọn một ảnh. | Không xin quyền đọc toàn thư viện không cần thiết. | Android/privacy. |
| IMG-24 | Android CameraX ảnh có orientation khác. | Decode/normalize/test đúng cho vendor/thiết bị. | Android/camera. |
| IMG-25 | Android API 28+ ImageDecoder setTargetSize. | Giảm peak decoded pixels, tránh full raster. | Android/memory. |
| IMG-26 | Android API 26–27 BitmapFactory downsample. | Bounds+inSampleSize, orientation xử lý riêng. | Android/memory. |
| IMG-27 | InputStream provider không seek/reset được. | Mở stream riêng hoặc stage trước, không reuse sai. | Android/storage. |
| IMG-28 | Android app giải mã sáu ảnh 12 MP cùng lúc. | Concurrency limit, không OOM/không giữ full bitmap. | Android/performance. |
| IMG-29 | Android app-private file write fail/disk full. | Không báo đã lưu; temp cleanup và retry/user action. | Storage/fault. |
| IMG-30 | iOS PhotosPicker chọn HEIC lớn. | Import file-backed/có limit, không giữ cả full bytes+bitmap ở main. | iOS/memory. |
| IMG-31 | iOS PhotosPicker file URL tạm hết hiệu lực. | Đã copy bền trước upload, hoặc UI yêu cầu chọn lại. | iOS/lifecycle. |
| IMG-32 | iOS Image I/O thumbnail transform với Orientation=8. | Portrait đúng, không bị xoay thêm sau encode. | iOS/codec. |
| IMG-33 | iOS Image I/O output multi-frame input. | Từ chối/policy riêng, không silently frame 0. | iOS/codec. |
| IMG-34 | iOS color profile source khác sRGB. | Output color policy đúng và được kiểm display. | iOS/color. |
| IMG-35 | Input compressed nhỏ nhưng dimensions khổng lồ. | Pixel count cap trước decode; không OOM. | Security/performance. |
| IMG-36 | File JPEG bị truncated giữa stream. | Decoder error/needs-action, không upload file rác. | Security/codec. |
| IMG-37 | User hủy trong lúc encode còn chạy. | Stale callback không ghi attachment mới. | Lifecycle/race. |
| IMG-38 | App bị kill sau temp file nhưng trước DB transaction. | Orphan cleanup/recovery, không mất attachment đã commit. | Storage/crash. |
| IMG-39 | DB commit xong thì cache bị OS dọn. | Upload dùng durable directory chứ không phụ thuộc cache. | Offline/storage. |
| IMG-40 | Mạng mất sau app đã lưu file. | Outbox PENDING, file giữ nguyên, UI trung thực. | Offline/sync. |
| IMG-41 | Server commit ảnh nhưng response mất. | Retry cùng operation/file hash, không duplicate asset. | Backend/idempotency. |
| IMG-42 | User thay ảnh trong lúc operation cũ đang gửi. | Operation mới/payload mới, không mutate bytes của operation cũ. | Domain/sync. |
| IMG-43 | Account A logout, B login giữa upload. | Worker không dùng token B để gửi ảnh A; callback tách scope. | Security. |
| IMG-44 | Dẫn xuất bị sửa sau khi tính SHA-256. | Hash validation fail; không gửi payload không còn phù hợp. | Integrity. |
| IMG-45 | UI thumbnail dùng center crop 16:9. | Danh sách đẹp nhưng user vẫn xem được ảnh đầy đủ nguyên khung. | UX. |
| IMG-46 | File output có GPS do encoder/plugin copy ngầm. | Metadata audit chặn publish; có test EXIF/XMP. | Privacy/release. |
| IMG-47 | App background khi image-processing/upload đang chạy. | Không hứa CPU chạy mãi; checkpoint/outbox phục hồi. | Android/iOS/device. |
| IMG-48 | Release build trên Android/iOS/backend viewer. | MIME, orientation, profile, policy, performance đúng bộ thiết bị hỗ trợ. | Release E2E. |

### 19.5. Thử hiệu năng theo phân phối, không lấy một ảnh làm đại diện

Sử dụng các lớp đầu vào khác nhau: screenshot nhỏ, JPEG 12 MP, HEIC/HDR, ảnh thiếu sáng có noise, ảnh nhiều chữ, PNG alpha, ảnh 48 MP và ảnh lỗi. Với mỗi lớp ghi:

```text
OS/device/SDK version
input format, bytes, pixel width x height, orientation
output format, bytes, pixel width x height
compression quality and export policy version
decode/transform/encode durations
peak memory & process termination/OOM signal
metadata audit result (flags, not raw values)
visual readability/color correctness
offline upload ACK/retry result
```

P50/P95 processing time chỉ có nghĩa khi đủ mẫu trong điều kiện thiết bị đại diện (pin, nhiệt độ, thiết bị low-end và iPhone/iPad mục tiêu). Một lần render đẹp trên simulator không chứng minh đường xử lý ổn định trên điện thoại có RAM thấp và nhiều ảnh đồng thời.

### 19.6. Kiểm privacy không chỉ đọc metadata

Ở bản Release cần xác minh:

- Output file **không có GPS/owner/private metadata** ngoài allowlist.
- Upload API không nhận original ngoài ý muốn khi đáng lẽ chỉ nhận derived file.
- Tên file, URL query, log analytics không chứa GPS/tên người dùng.
- Ảnh share/export không rò source URI hoặc app-private path.
- Nếu ảnh chứa thông tin riêng tư trong pixels, redaction được test và không thể đảo ngược đơn giản từ thumbnail/preview khác.
- Chỉ tài khoản/tenant có quyền mới nhận ảnh; CDN/access control/retention hoạt động theo hợp đồng.

**Phân biệt việc “không còn EXIF GPS” với “không còn dữ liệu định vị trong cả hệ thống”.** Bản gốc có thể còn trong khu vực riêng, business record có tọa độ từ check-in, backend có logs và người xem có thể suy địa điểm từ nội dung ảnh. Bảo vệ phải theo **toàn bộ data flow**, không dừng ở một lời gọi encoder.

## 20. Tình huống tích hợp: ba ảnh cho một biên nhận ngoại tuyến

### 20.1. Yêu cầu sản phẩm giả định

Đội phát triển ứng dụng **Phiếu giao nhận** trên Android 10–15 và iOS 16+ cần hỗ trợ chụp/chọn ảnh chứng minh kiện hàng. Backend v1 chỉ chấp nhận **JPEG SDR** với kích thước **không quá 2 MiB cho mỗi ảnh**. File ảnh dùng để xem trên web quản lý và làm bằng chứng trong phạm vi nghiệp vụ; ảnh nguyên gốc chỉ được lưu khi policy yêu cầu.

Ba đầu vào độc lập trong cùng biên nhận `RCPT-401`:

| Ảnh | Nguồn | Đặc điểm | Yêu cầu riêng |
| --- | --- | --- | --- |
| **PIC-A** | Android camera JPEG 4032×3024, EXIF Orientation=6, có GPS. | Raw landscape nhưng hiển thị **portrait** 3024×4032. Nhãn hàng ở giữa ảnh. | Normalize orientation, không crop nhãn, bỏ GPS. |
| **PIC-B** | iPhone Photo Picker HEIC 4032×3024, Display P3 và có thể có HDR-related metadata. | Ảnh màu chứng minh vết trầy. | Backend chỉ nhận JPEG SDR, cần color conversion/tone mapping có kiểm chứng; cân nhắc giữ original riêng. |
| **PIC-C** | Screenshot PNG 1440×900 có nền trong suốt và chữ/mã kiện nhỏ. | PNG sắc nét, alpha ở phần mép. | Nếu JPEG bắt buộc, flatten nền **trắng** và kiểm mã vẫn đọc được; hoặc đề xuất backend hỗ trợ PNG lossless. |

Các dữ kiện này là **giả định học tập**. Chưa có tệp ảnh thực nên không thể suy ra file JPEG cuối sẽ có bao nhiêu byte, không tự điền số MB “đúng tuyệt đối”. Nếu cần quyết định chất lượng, phải đo kết quả encode trên fixtures và thiết bị thật.

### 20.2. Kích thước dẫn xuất cần tính

Policy UI và upload:

- Thumbnail: long edge tối đa **320 px**, fit (không crop nội dung).
- Preview: long edge tối đa **1280 px**, fit.
- Upload: long edge tối đa **1600 px**, fit; nếu nhỏ hơn thì không upscale.

| Ảnh | Sau normalize orientation | Thumbnail | Preview | Upload |
| --- | --- | --- | --- | --- |
| PIC-A | **3024×4032** (portrait) | **240×320** | **960×1280** | **1200×1600** |
| PIC-B | **4032×3024** (landscape) | **320×240** | **1280×960** | **1600×1200** |
| PIC-C | **1440×900** | **320×200** | **1280×800** | **1440×900** |

**Giải thích PIC-C:** long edge của nguồn là 1440, nhỏ hơn upload bound 1600, nên không phóng lên 1600. Nhưng với preview bound 1280, scale `1280/1440=8/9`, nên chiều cao `900×8/9=800`.

Đối với PIC-A, nếu app quên orientation và dùng raw dimensions, nó sẽ ghi upload **1600×1200 landscape** thay vì **1200×1600 portrait**. Một khác biệt nhỏ trên dữ liệu đầu vào có thể dẫn đến một file xem sai toàn bộ.

### 20.3. Kích thước bộ nhớ khác kích thước file

Ví dụ PIC-A upload 1200×1600 có **1.920.000 pixels**, tương đương khoảng:

\[
1\,920\,000 \times 4 = 7\,680\,000\;\text{bytes}
 \approx 7.32\;\text{MiB}
\]

cho bitmap RGBA minh họa. JPEG output **có thể** nhỏ hơn nhiều, nhưng không thể kết luận chắc nó dưới 2 MiB chỉ từ dimensions. Một ảnh nhiều nhiễu có thể lớn hơn ảnh nền đơn sắc ở cùng dimensions/quality.

Nếu encode PIC-B với quality 0.80 mà vượt 2 MiB, app cần thử lại **từ cùng raster đã transform** với một quality được phép thấp hơn hoặc xử lý theo policy; **không được lặng lẽ giảm xuống 320 px** làm mất thông tin vết trầy. Nếu quality thấp làm ảnh không đáp ứng chứng cứ, hệ thống phải có luồng **NEEDS_ACTION/alternate upload** thay vì đánh dấu thành công giả.

### 20.4. Metadata policy của từng ảnh

| Ảnh | Hành vi cần có | Bằng chứng kiểm |
| --- | --- | --- |
| PIC-A | Xoay pixels và Orientation=1/không tag; xóa EXIF/XMP GPS. | Test ảnh bất đối xứng + parser metadata output. |
| PIC-B | Chuyển màu P3/HDR→SDR sRGB có kiểm chứng theo backend; không tự copy toàn bộ metadata. | Golden color chart/visual QA, ICC output và EXIF/XMP audit. |
| PIC-C | Nếu JPEG, composite alpha lên nền trắng; giữ chữ/mã đọc được; không crop. | Pixel compare/reader test và alpha-edge visual QA. |

**Metadata không liên quan trực tiếp tới vị trí check-in:** nếu nhân viên chọn một ảnh PIC-A từ ngày trước, EXIF GPS của nơi chụp **không phải** vị trí hiện tại của biên nhận RCPT-401. Nếu biên nhận cần vị trí giao, lấy và lưu location theo permission + business event riêng, có timestamp/accuracy/căn cứ hợp lệ.

### 20.5. Dòng thời gian xử lý và upload

```mermaid
sequenceDiagram
    participant U as Nhân viên
    participant App as Mobile App
    participant FS as Private Files
    participant DB as Local DB/Outbox
    participant S as Backend
    U->>App: Chọn PIC-A/B/C
    App->>FS: Import sources while picker access exists
    App->>App: Metadata inspection + bounded decode
    App->>App: Normalize orientation/color/alpha + encode
    App->>App: Verify dimensions/bytes/GPS/quality
    App->>FS: Promote derived files and compute hashes
    App->>DB: Commit 3 attachments + upload operations
    DB-->>App: Local commit OK
    App-->>U: 3 ảnh đã lưu trên thiết bị
    Note over App,S: Mạng tạm không khả dụng
    App->>FS: Read immutable output file when online
    App->>S: Upload PIC-A OP-A401 / hash A
    S-->>App: ACK A
    App->>S: Upload PIC-B OP-B401 / hash B
    S--xApp: ACK bị mất sau commit
    App->>S: Retry OP-B401 với cùng bytes/hash B
    S-->>App: Replay receipt B
    App->>S: Upload PIC-C OP-C401 / hash C
    S-->>App: ACK C
    App->>DB: Mark each exact operation ACKED
```

Đây là **thứ tự minh họa**; upload ảnh độc lập có thể song song với giới hạn, trừ khi backend quy định dependency. **Đánh dấu ACK theo từng ảnh/operation**, không đánh dấu cả RCPT-401 đã đồng bộ chỉ vì PIC-A thành công trong khi PIC-B/C còn pending.

### 20.6. Lỗi cần chủ động phát hiện

| Phản mẫu | Hệ quả | Cách sửa |
| --- | --- | --- |
| PIC-A được scale trước khi xoay. | Upload sai hướng, có thể crop nhãn. | Tính size sau orientation, normalize trước encode. |
| PIC-A xóa EXIF GPS nhưng giữ XMP location. | Rò vị trí vẫn tồn tại. | Allowlisted export + output audit đa namespace. |
| PIC-B bỏ profile P3, không convert. | Màu vết trầy thay đổi. | Color transform và kiểm backend viewer. |
| PIC-B nén nhiều lần từ JPEG lần trước. | Chi tiết mất tích lũy. | Re-encode từ cùng transformed raster/nguồn thích hợp. |
| PIC-C chuyển sang JPEG nhưng không flatten alpha. | Viền đen/alpha bị xử lý không nhất quán. | Composite nền trắng theo policy. |
| App giữ PhotosPicker URL ở DB. | File không đọc được khi background upload. | Copy stage vào private durable storage. |
| Worker tạo operation mới khi request timeout. | Asset trùng trên server. | Stable operationId, hash, idempotent server contract. |
| PIC-A upload nhưng PIC-B/C chưa xong, UI báo tất cả đã đồng bộ. | Sai trạng thái chứng từ. | Trạng thái ACK theo từng ảnh và aggregate rõ. |
| Xóa output file ngay sau lỗi 500. | Không còn bytes để retry/đối soát. | Retain tới ACK hoặc policy cleanup hợp lệ. |
| Output JPEG vượt quota nhưng UI vẫn lưu. | Upload 413, backlog kéo dài. | Validate file bytes trước durable commit/upload. |

### 20.7. Tiêu chí nghiệm thu

| Mã | Tiêu chí | Phương pháp |
| --- | --- | --- |
| MEDIA-01 | PIC-A ra portrait 1200×1600, không double rotation. | EXIF orientation golden fixture. |
| MEDIA-02 | PIC-B ra JPEG SDR, màu hợp policy. | Color chart/visual backend QA. |
| MEDIA-03 | PIC-C còn đọc được text/mã sau flatten/nén. | Barcode/text reader test. |
| MEDIA-04 | Mỗi upload file ≤ 2 MiB hoặc báo lỗi/fallback rõ. | Đo bytes sau encode. |
| MEDIA-05 | Không còn GPS/metadata cấm. | EXIF+XMP metadata audit đầu ra. |
| MEDIA-06 | Source URI hết quyền vẫn không mất ảnh đã import. | Device test after process restart. |
| MEDIA-07 | 3 files có SHA-256 sau cùng, cùng account scope. | File/DB integrity assertions. |
| MEDIA-08 | Server nhận một asset trên mỗi operation dù ACK mất. | Commit-drop-response fake backend. |
| MEDIA-09 | Dữ liệu vẫn còn khi offline/app kill giữa upload. | DB/outbox restart test. |
| MEDIA-10 | Có trạng thái pending/acked từng ảnh và toàn biên nhận. | UI/repository tests. |
| MEDIA-11 | Preview/thumbnail không decode full original không cần thiết. | Profile peak memory/decode timing. |
| MEDIA-12 | iOS/Android/backend viewer hiển thị đúng. | Release cross-platform E2E. |

## 21. Bài tập thực hành và tự kiểm tra

### 21.1. Đề bài

Tạo một mô-đun **“Chụp và gửi ảnh kiểm kê”** cho Android và iOS. Dữ kiện **giả định**:

- Android hỗ trợ API 26+, iOS hỗ trợ iOS 16+.
- Đầu vào là JPEG/PNG và HEIC khi hệ điều hành/decoder được kiểm chứng; ảnh RAW/animated có luồng từ chối hoặc xử lý chuyên biệt.
- Hỗ trợ camera capture và system photo picker.
- Thumbnail long edge **256 px**, preview **1024 px**, upload **1600 px** (không upscale, giữ tỉ lệ).
- Backend v1 chỉ nhận `image/jpeg`, max **2 MiB**; backend có API upload idempotent.
- Chỉ chuyển metadata kỹ thuật trong allowlist; **không gửi GPS EXIF/XMP/owner name**.
- Ảnh có thể được chụp khi offline **tối đa 8 giờ** theo chính sách bài tập; outbox phải giữ file trong app-owned durable storage qua restart.
- File đầu vào mẫu A là **4000×3000** với Orientation=6; mẫu B là **1200×800** với alpha cần giữ hoặc flatten; mẫu C là ảnh 20 MP có chữ nhỏ.

**Lưu ý:** không cộng số pixel hay file limit của bài tập với dữ kiện PIC-A/B/C ở mục 20; đây là **một bài thực hành độc lập**.

### 21.2. Nhiệm vụ

1. Vẽ pipeline nguồn → metadata inspect → downsample → orientation/alpha/color → encode → output audit → durable commit → outbox.
2. Tính dimensions của ảnh A sau orientation rồi fit vào thumbnail 256, preview 1024 và upload 1600.
3. Giải thích khác nhau giữa `pixel dimensions`, `file bytes`, `RGBA decoded memory` và EXIF DPI.
4. Viết Kotlin `fitWithin` hoặc dùng hàm mục 5; kiểm 4:3, portrait, nhỏ hơn bound, và invalid dimensions.
5. Thực thi Android `ImageDecoder.setTargetSize` cho API 28+ và `BitmapFactory.Options.inSampleSize` cho API thấp hơn; giải thích vì sao phải kiểm EXIF orientation riêng ở đường legacy.
6. Sử dụng Android Photo Picker để nhận URI; mô tả bước copy file trước khi lưu outbox, và nơi nào chỉ phù hợp cho thumbnail cache.
7. Thực thi iOS `CGImageSourceCreateThumbnailAtIndex` với orientation transform, xuất JPEG bằng `CGImageDestination`; không tự copy source GPS.
8. Xây hàm `inspectMetadata` kiểm EXIF GPS, XMP GPS/private tags theo toolchain/format hỗ trợ; test trên output file chứ không chỉ đọc source.
9. Thiết kế xử lý hình B có alpha khi backend chỉ nhận JPEG, chọn nền composite có lý do và kiểm viền.
10. Thiết kế color/HDR policy cho ảnh HEIC/Display P3 dù backend chỉ nhận JPEG SDR, nêu cách kiểm màu.
11. Thiết kế retry quality có giới hạn khi file > 2 MiB; nêu ngưỡng chất lượng để **không phá chữ nhỏ** của ảnh C.
12. Định nghĩa `Attachment/UploadOperation` schema với file path, dimensions, bytes, hash, account, metadata policy version và operation ID.
13. Mô phỏng app kill sau file promote nhưng trước DB commit; nêu cách phục hồi orphan, tránh báo đã lưu giả.
14. Viết fake backend cho **server commit nhưng ACK mất**, retry cùng key và cùng bytes; kiểm chỉ một asset server.
15. Lập ít nhất **18 test cases** gồm EXIF 1–8, PNG alpha, GPS/XMP, ICC/HDR, server 413, URI hết quyền, offline, đổi tài khoản và file mất.
16. Viết một **ADR ngắn** giải thích chọn JPEG hay xin backend hỗ trợ PNG/HEIC cho các loại ảnh khác nhau; kèm tradeoff hiệu năng/compatibility/privacy.

### 21.3. Tự kiểm tra

1. Ảnh JPEG 2 MiB có thể tốn 46 MiB RAM sau decode không? Vì sao?
2. JPEG quality 80 có bảo đảm output là 80% bytes của quality 100 không?
3. Khi ảnh portrait được lưu dưới dạng raster landscape và Orientation=6, resize nên tính từ dimensions nào?
4. Một ảnh được xoay pixels rồi mà giữ Orientation=6 sẽ bị gì ở viewer?
5. Vì sao sửa DPI từ 72 sang 300 không làm ảnh nét hơn trên màn hình?
6. Xóa GPS EXIF có đủ chứng minh không còn tọa độ trong XMP không?
7. ICC profile có giống metadata địa điểm hay không, và vì sao xóa ICC có thể làm sai màu?
8. Khi Photo Picker trả URL/URI, app có thể dùng đường dẫn đó làm file bền cho worker không?
9. Vì sao thumbnail center crop được chấp nhận cho UI nhưng có thể không được chấp nhận làm bản chứng cứ?
10. Khi server đã nhận ảnh nhưng ACK bị mất, nên retry với operation ID và file hash nào?
11. Nếu user xoá ảnh đính kèm lúc encode đang chạy, callback encode đến muộn có được tự thêm lại attachment không?
12. Nếu ảnh nguồn chứa animation/HDR/RAW, có thể coi một JPEG frame đầu là dữ liệu tương đương không?

### 21.4. Gợi ý tự đối chiếu

Với ảnh A 4000×3000 và Orientation=6, hướng nhìn đúng là **3000×4000 portrait**. Giữ tỉ lệ, không upscale:

- Thumbnail long edge 256: **192×256**.
- Preview long edge 1024: **768×1024**.
- Upload long edge 1600: **1200×1600**.

Các câu trả lời quan trọng:

- Dung lượng JPEG phụ thuộc nội dung/codec/quality; **không** suy ra bytes chỉ từ pixels.
- Giảm RAM bằng **downsampling tại decode**, tránh giữ full bitmap và nhiều bản copy.
- Orientation 1–8 gồm mirror; nếu đã normalize pixels phải bỏ tag cũ hoặc để 1.
- Android có thể dùng Photo Picker không xin toàn bộ quyền thư viện, nhưng nguồn picker **không thay private durable file**.
- iOS Image I/O thumbnail transform giúp normalize hướng; export output cần audit metadata.
- GPS, owner info và XMP/private tags cần allowlist; ICC cần color conversion/retention có chủ đích.
- Hình alpha nếu xuất JPEG phải chọn nền; ảnh có chữ cần giữ readability/độ tương phản.
- Upload bằng outbox cần **stable bytes/hash và operation ID**; retry sau timeout không được tự thay quality.
- App kill/OS background không làm dữ liệu đã commit vào DB+file bền biến mất, nhưng không hứa temporary picker URL tồn tại mãi.
- Nếu metadata/private information cần giữ cho bản gốc, **phân quyền lưu original** riêng với derived image dùng cho upload.

## 22. Checklist phát hành và tài liệu kỹ thuật

### 22.1. Quyết định chất lượng và kích thước

- [ ] Đã phân biệt **file bytes**, **decoded bitmap bytes**, **width×height**, **DPI**, **quality**, **crop** và **format**.
- [ ] Có yêu cầu pixel budget riêng cho thumbnail, preview, upload, original nếu cần.
- [ ] Chính sách mặc định là **giữ tỉ lệ và không upscale**, trừ khi UX có lý do khác.
- [ ] Ảnh dùng làm chứng cứ không bị crop mất thông tin ngoài ý muốn; thumbnail crop có đường xem ảnh đầy đủ.
- [ ] Kích thước upload tính theo **orientation hiển thị**, không dựa mù vào raw raster dimensions.
- [ ] Đã kiểm đủ tám giá trị EXIF Orientation, gồm mirror; không double rotation.
- [ ] Đầu ra JPEG có tag Orientation=1/không tag khi pixels đã normalize.
- [ ] Quality không bị dùng làm cam kết số byte; file size được đo sau encode.
- [ ] Khi thử nhiều mức quality, encode từ cùng nguồn/raster đã chuẩn hóa, không chồng nhiều lần lossy.
- [ ] Tệp có chữ/QR/barcode/vết hỏng vẫn đạt ngưỡng readability/visual QA.
- [ ] Định dạng đầu ra nằm trong allowlist và thực sự giải mã được ở Android, iOS, backend/CDN.
- [ ] Có chiến lược riêng cho alpha, PNG lossless, HEIC/HEIF, WebP/AVIF, multi-frame, RAW và HDR nếu hỗ trợ.
- [ ] Không đổi tên extension rồi coi là transcode; MIME/codec bytes và metadata nhất quán.

### 22.2. Android

- [ ] Dùng Android Photo Picker/Activity Result khi chỉ cần ảnh user chọn, không xin toàn thư viện vô cớ.
- [ ] Không gọi `File(uri.path!!)` trên `content:// Uri`; đọc qua `ContentResolver`.
- [ ] Quyền đọc URI được xử lý theo lifetime/grant thật; file cần offline được copy vào app-private durable storage.
- [ ] CameraX/Camera2/system capture được dùng theo đúng API, quyền và lifecycle.
- [ ] API 28+ dùng `ImageDecoder.setTargetSize` tại header callback khi phù hợp.
- [ ] API cũ dùng `BitmapFactory.inJustDecodeBounds/inSampleSize`, mở stream lại và xử lý EXIF orientation riêng.
- [ ] Không tạo full-size bitmap rồi scale sau nếu downsampling có thể đáp ứng.
- [ ] Đã giới hạn số job encode/bitmap cùng lúc, xử lý memory/disk failures và cancellation.
- [ ] `Bitmap.compress` thành công được kiểm cùng output dimensions, bytes và metadata policy.
- [ ] AndroidX `ExifInterface` được dùng đúng vai trò; không copy mọi source tags vào ảnh upload.
- [ ] File upload nằm trong vùng bền thay vì cache có thể bị dọn; MediaStore chỉ dùng khi sản phẩm thật sự cần export vào thư viện.
- [ ] Background upload dùng WorkManager từ local outbox, không phụ thuộc Activity/ViewModel/URI tạm.

### 22.3. iOS

- [ ] Photos Picker/PHPicker được dùng khi user chỉ chọn ảnh, không xin toàn Photo Library không cần thiết.
- [ ] `PhotosPickerItem/NSItemProvider` file representation được import vào app sandbox trước khi grant/temp URL hết.
- [ ] Không dùng `loadTransferable(Data.self)` bừa bãi cho ảnh khổng lồ nếu có file-backed path.
- [ ] `CGImageSourceCreateThumbnailAtIndex` với pixel bound/transform được test trên Orientation 1–8.
- [ ] `CGImageDestination` xuất đúng format, quality và không cố copy EXIF/XMP nguyên gói.
- [ ] Nếu output cần sRGB, đã thực hiện/kiểm color conversion chứ không chỉ xóa P3 profile.
- [ ] Đã xử lý alpha/hdr/multi-frame/RAW theo policy, không âm thầm biến mọi đầu vào thành JPEG frame đầu.
- [ ] Decode/encode nặng được làm ngoài main và có owner/cancellation policy.
- [ ] Tệp output được audit và promote bền trước khi DB/outbox đánh dấu đã lưu.
- [ ] Background URLSession/BGTask chỉ dùng theo giới hạn OS; có checkpoint và khả năng khôi phục khi process bị kill.
- [ ] Đã thử Data Protection/file access khi thiết bị khóa và background upload.

### 22.4. Metadata, riêng tư và bảo mật

- [ ] Metadata policy có version, allowlist và phân biệt original với derived upload.
- [ ] EXIF GPS/altitude, XMP location, camera serial/owner/comment/private tags bị loại nếu không có mục đích được phép.
- [ ] Output được scan **sau khi encode**, không chỉ dựa vào source metadata hoặc lời gọi strip GPS.
- [ ] EXIF Orientation không mâu thuẫn với pixels đã transform.
- [ ] ICC/color metadata được giữ hoặc chuyển đổi có chủ đích để tránh lệch màu.
- [ ] Ngày chụp, thời gian import, thời gian user xác nhận và thời gian server ACK là các trường khác nhau.
- [ ] Không coi EXIF timestamp là bằng chứng bất biến hoặc tự giả định timezone.
- [ ] Nếu ghi vị trí nghiệp vụ, lấy theo permission và sự kiện xác nhận, không mặc định lấy GPS cũ từ ảnh.
- [ ] Không log GPS/camera serial/raw XMP/user comments/source file URI hoặc token.
- [ ] Ảnh có dữ liệu riêng tư **trong pixels** được đánh giá redaction riêng, không dựa vào xóa metadata.
- [ ] Giới hạn input type/bytes/pixels/frames, hạn chế “decompression bomb” và file hỏng.
- [ ] Backend kiểm MIME/size/auth/tenant/content integrity, không tin client filename.
- [ ] Có kiểm retention/backup/file protection/encryption-at-rest theo chính sách và nhu cầu.

### 22.5. Offline, upload và trạng thái UI

- [ ] Tệp nguồn tạm và derived output được phân biệt, không ghi đè original của user.
- [ ] Source chưa stage xong không được báo đã lưu bền.
- [ ] Output có stable file path, dimensions, bytes, SHA-256 và metadata policy version trong DB.
- [ ] Local transaction lưu attachment + outbox và giữ đúng account/tenant scope.
- [ ] Đã định nghĩa recovery cho orphan files, missing file, DB commit fail và process kill.
- [ ] Worker gửi bytes **đã commit**; không tự nén lại với quality mới khi retry cùng operation ID.
- [ ] Upload API hỗ trợ idempotency theo operation key/tenant/payload và đối soát khi mất ACK.
- [ ] Logout/đổi tài khoản không khiến worker dùng token người khác để upload ảnh.
- [ ] UI phân biệt **đang chuẩn bị, đã lưu cục bộ, pending, uploading, server ACK, needs action**.
- [ ] Người dùng có thể hủy/xóa attachment theo owner/operation và không bị callback cũ thêm lại file.
- [ ] File cleanup theo retention/reference/worker lease, không xóa tệp còn cần retry.
- [ ] User có phương án khi ảnh không tương thích, quá dung lượng hoặc cần file nguyên gốc.

### 22.6. Kiểm thử chất lượng và phát hành

- [ ] Unit tests fit/fill, no-upscale, dimensions sau orientation và boundary inputs.
- [ ] Golden fixtures cho tám EXIF orientations, mirrored selfies và asymmetric text.
- [ ] Tests JPEG/PNG/HEIC, alpha, ICC/Display P3, HDR, animated/multi-frame/RAW theo hỗ trợ sản phẩm.
- [ ] Metadata privacy tests bao phủ EXIF, XMP, IPTC/private fields và kiểm output thực tế.
- [ ] Device tests camera/picker, URI/URL grant lifetime, file protection, process death và background upload.
- [ ] Fault injection cho disk full, input truncated, OOM budget, cancellation, 413, network timeout và lost server ACK.
- [ ] Đã đo encode time/peak memory/network bytes trên thiết bị low-end và nhiều ảnh liên tiếp.
- [ ] Có kiểm độ đọc của chữ/mã QR/nhãn và màu ở backend viewer.
- [ ] Có UI accessibility cho progress/error/retry, không chỉ spinner và màu.
- [ ] Release build dùng đúng SDK/target, media capability và policies của Play/App Store.
- [ ] Có ma trận **OS × device × input codec × output codec × backend viewer** được kiểm thực tế.

### 22.7. Tài liệu chính thức để đối chiếu với SDK đang dùng

Các API, phiên bản hỗ trợ codec, privacy semantics và background limits có thể thay đổi theo OS/SDK. Trước khi phát hành, kiểm tài liệu đúng deployment target/target SDK và test với file đầu vào thật:

- [Android Developers — ImageDecoder](https://developer.android.com/reference/android/graphics/ImageDecoder)
- [Android Developers — BitmapFactory.Options](https://developer.android.com/reference/android/graphics/BitmapFactory.Options)
- [Android Developers — Bitmap.compress](https://developer.android.com/reference/android/graphics/Bitmap#compress(android.graphics.Bitmap.CompressFormat,int,java.io.OutputStream))
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker)
- [Android Developers — CameraX](https://developer.android.com/media/camera/camerax)
- [Android Developers — Access media files](https://developer.android.com/training/data-storage/shared/media)
- [AndroidX — ExifInterface](https://developer.android.com/reference/androidx/exifinterface/media/ExifInterface)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Apple Developer — Image I/O: CGImageSource](https://developer.apple.com/documentation/imageio/cgimagesource)
- [Apple Developer — Image I/O: CGImageDestination](https://developer.apple.com/documentation/imageio/cgimagedestination)
- [Apple Developer — kCGImageSourceCreateThumbnailWithTransform](https://developer.apple.com/documentation/imageio/kcgimagesourcecreatethumbnailwithtransform)
- [Apple Developer — PhotosUI](https://developer.apple.com/documentation/photosui)
- [Apple Developer — AVCapturePhotoOutput](https://developer.apple.com/documentation/avfoundation/avcapturephotooutput)
- [Apple Developer — UniformTypeIdentifiers](https://developer.apple.com/documentation/uniformtypeidentifiers)
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)

**Ghi nhớ:** Ảnh không chỉ là một chuỗi bytes cần “nén xuống dưới 2 MB”. Khi viết ứng dụng Android/iOS, phải kiểm **kích thước pixels, bộ nhớ decode, tỉ lệ hình, crop, orientation, codec, màu, alpha, HDR và metadata riêng tư**. Nên **downsample tại decode**, chỉ lưu và gửi biến thể phù hợp, **đọc lại file sau export để xác minh GPS/EXIF và màu sắc**, giữ file upload trong kho bền cùng outbox và chỉ báo server đã đồng bộ sau khi có ACK. Quy trình đạt yêu cầu khi ảnh **đúng nội dung, đúng chiều, đủ rõ, không rò dữ liệu và sống qua gián đoạn mạng/vòng đời** — chứ không chỉ khi một JPEG được xuất thành công.






