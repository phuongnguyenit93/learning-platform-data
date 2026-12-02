# Xử lý ảnh trên OSS và thiết kế biến thể hình ảnh

Trong lộ trình **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud với tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ tích hợp sự kiện. Bài thuộc chương **Phân phối và xử lý nội dung** này tập trung vào một nhu cầu gần như mọi sản phẩm web/mobile đều gặp: người dùng tải lên **một ảnh gốc**, nhưng trang danh sách, thẻ sản phẩm, avatar, banner và màn hình chi tiết cần **các phiên bản kích thước, tỷ lệ khung hình và định dạng khác nhau**.

**Object Storage Service (OSS) Image Processing (IMG)** có thể xử lý ảnh gốc ngay khi đọc object: thay đổi kích thước, cắt, xoay, điều chỉnh chất lượng, đổi định dạng, thêm watermark và áp dụng **image style** đã cấu hình trong bucket. Kết hợp đúng với **CDN**, quản lý truy cập và chiến lược đặt tên biến thể giúp giảm dung lượng truyền tải, cải thiện tốc độ tải trang và kiểm soát số lượng phiên bản hình ảnh.

> Mục tiêu không phải tạo vô hạn ảnh theo yêu cầu của client. Một thiết kế tốt **giữ bản gốc**, xác định **một tập biến thể chuẩn**, bảo vệ đường truy cập và đo hiệu quả tải/caching trước khi triển khai rộng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **ảnh gốc (original)**, **ảnh xử lý theo yêu cầu (dynamic rendition)** và **ảnh biến thể được lưu thành object (materialized variant)**.
2. Dùng tham số `x-oss-process` để resize, crop, đổi định dạng và giảm chất lượng ảnh trong OSS.
3. Phân biệt các chế độ `m_lfit`, `m_mfit`, `m_fill`, `m_pad` và `m_fixed` và chọn chế độ phù hợp với từng giao diện.
4. Tạo **image style** có tên, quản lý phiên bản style và xây dựng bộ biến thể nhỏ nhưng đủ cho responsive web/mobile.
5. Phục vụ ảnh qua OSS/CDN với cache key đúng, không làm lẫn các phiên bản do CDN bỏ qua query string.
6. Phân biệt ảnh công khai với **bucket private** cần **signed URL**; hiểu cách đưa tham số xử lý vào chữ ký trước khi phát URL.
7. Kiểm soát giới hạn tài nguyên ảnh, loại file không tin cậy, metadata nhạy cảm, xử lý lỗi và chi phí.
8. Thực hành tạo style, sinh URL, dùng `srcset`/`picture`, kiểm tra kích thước và quan sát cache hit.

## 2. Hình dung bài toán: một ảnh gốc, nhiều mục đích hiển thị

Giả sử nền tảng thương mại có ảnh sản phẩm gốc **2400 × 1600 px**, lưu trong OSS bucket ở Region của ứng dụng. Giao diện yêu cầu:

| Vị trí hiển thị | Kích thước đầu ra minh họa | Tỷ lệ | Chiến lược thường phù hợp |
| --- | ---: | --- | --- |
| Danh sách kết quả trên mobile | 320 × 240 | 4:3 | `m_fill`, ưu tiên WebP khi client hỗ trợ |
| Thẻ sản phẩm trên desktop/DPR cao | 640 × 480 | 4:3 | `m_fill`, cùng tỉ lệ bản 320 |
| Ảnh chi tiết sản phẩm | Giới hạn rộng 1280 | Giữ tỷ lệ gốc | `m_lfit`, không crop |
| Ảnh đại diện người bán | 160 × 160 | 1:1 | `m_fill`, kiểm tra vị trí khuôn mặt |
| Hình banner | 1200 × 400 | 3:1 | Crop có chủ đích; có thể cần bản gốc banner khác |
| Ảnh tải về làm bằng chứng | Bản gốc theo quyền truy cập | Tỷ lệ nguyên bản | Chỉ người có quyền nhận URL tải bản gốc |

Không nên gửi nguyên ảnh **2400 × 1600** cho mọi ô thumbnail 160 px; trình duyệt vẫn phải tải toàn bộ byte, dù CSS chỉ hiển thị ảnh nhỏ. Ngược lại, tạo đúng một thumbnail 160 px rồi kéo lên banner rộng sẽ bị mờ.

### 2.1. Các dạng biến thể

- **Dynamic rendition:** client yêu cầu `image/resize,...` hoặc `style/name` khi `GetObject`; OSS xử lý ảnh tại thời điểm lấy (và có thể được CDN cache). Không cần chủ động lưu mỗi biến thể thành object riêng.
- **Materialized variant:** quy trình xử lý trước ảnh theo kích thước cố định rồi **lưu kết quả thành object** (ví dụ `variants/abc/card-640.webp`); giảm sự phụ thuộc vào xử lý lần đầu và thích hợp khối lượng tải lớn/ảnh cần kiểm duyệt hoặc xử lý tốn tài nguyên.
- **Source/original:** object nguồn có phiên bản hoặc khóa định danh rõ ràng, không dùng tên dựa vào filename người dùng để tránh đè nhau và lộ thông tin.

Thiết kế có thể kết hợp: giữ original private, tạo một số biến thể công khai cho CDN, còn các loại ít truy cập dùng dynamic styles. Quyết định dựa trên **tần suất truy cập, chi phí xử lý, chính sách dữ liệu và yêu cầu latency**.

~~~mermaid
flowchart TB
  U["Ứng dụng upload ảnh gốc"] --> V["Kiểm tra file: loại, kích thước, quyền, metadata"]
  V --> O["OSS bucket: originals/{id}/source.jpg"]
  O --> IMG["OSS Image Processing / IMG"]
  IMG --> ST["Style catalog: card, detail, avatar"]
  ST --> CDN["CDN cache theo URL/style"]
  CDN --> WEB["Web/mobile: srcset & picture"]
  IMG --> SAVE["Tùy chọn lưu variant thành object"]
  SAVE --> CDN
  AUTH["Backend + RAM/STS + signed URL khi private"] -.-> O
  AUTH -.-> IMG
~~~

## 3. Cú pháp `x-oss-process` và thứ tự thao tác

OSS IMG hỗ trợ xử lý ảnh trong `GetObject` bằng query parameter:

~~~text
https://<bucket>.oss-<region>.aliyuncs.com/<object-key>
    ?x-oss-process=image/<action1>,<parameter1>_<value1>/<action2>,<parameter2>_<value2>
~~~

Ví dụ một ảnh **public-read**:

~~~text
# Giới hạn ảnh trong chiều rộng 400 px, giữ tỷ lệ gốc:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=image/resize,w_400

# Scale và cắt giữa thành 320 × 240:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=image/resize,m_fill,w_320,h_240

# 320 × 240, xuất WebP với chất lượng tương đối 80:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=image/resize,m_fill,w_320,h_240/quality,q_80/format,webp
~~~

Địa chỉ trên là **cú pháp minh họa**; tên bucket và object phải được thay bằng giá trị thực và Region của bucket. Các path và tên object có ký tự đặc biệt phải được **URL-encode đúng**, tránh tự nối các giá trị do người dùng nhập mà chưa kiểm tra.

OSS thực hiện các thao tác **theo thứ tự xuất hiện** sau `image/`. Ví dụ `resize → quality → format` sẽ khác thứ tự `crop → resize` trong tình huống crop cần tính trên tọa độ ảnh gốc.

Các nhóm thao tác phổ biến:

| Thao tác | Tham số ví dụ | Tác dụng |
| --- | --- | --- |
| Thay đổi kích thước | `resize,w_400` | Resize theo chiều rộng |
| Fit trong khung | `resize,m_lfit,w_640,h_480` | Giữ tỷ lệ, không vượt khung |
| Fill khung | `resize,m_fill,w_640,h_480` | Scale đủ che khung, cắt phần thừa ở giữa |
| Thêm nền cho đủ khung | `resize,m_pad,w_160,h_160,color_FFFFFF` | Giữ tỷ lệ và thêm nền trắng |
| Đổi chất lượng | `quality,q_80` | Điều chỉnh chất lượng tương đối; có ý nghĩa chủ yếu với JPG/WebP |
| Đổi định dạng | `format,webp` hoặc `format,jpg` | Trả file theo định dạng đầu ra có hỗ trợ |
| Crop theo tọa độ | `crop,w_300,h_200,x_50,y_20` | Chọn một vùng hình chữ nhật từ ảnh ở bước tương ứng |
| Đọc metadata ảnh | `image/info` | Kiểm tra thông tin như kích thước, format và EXIF |
| Watermark | `watermark,...` | Chèn chữ hoặc ảnh vào rendition |
| Auto orientation | `auto-orient,...` | Xử lý hướng ảnh dựa trên dữ liệu EXIF; xem giá trị tham số theo phiên bản IMG |

**Phân biệt:** cú pháp ảnh trên OSS dùng `x-oss-process=image/...`, còn tính năng **image editing riêng của Alibaba Cloud CDN/DCDN** có thể dùng tên tham số khác, ví dụ `image_process`. Hai dịch vụ xử lý khác nhau; **không** sử dụng lẫn hai cú pháp hoặc tính phí/giới hạn của chúng.

## 4. Chọn chế độ resize theo tỷ lệ và mục tiêu hiển thị

Cách hiểu chính xác các chế độ `resize,m_<mode>`:

| Mode | Quy tắc | Ảnh gốc 200 × 100, khung 150 × 80 | Dùng khi |
| --- | --- | --- | --- |
| **`m_lfit`** (mặc định) | Scale đồng tỷ lệ để **lọt toàn bộ** ảnh vào khung | **150 × 75** | Ảnh chi tiết, ảnh cần giữ đủ nội dung |
| **`m_mfit`** | Scale đồng tỷ lệ để **bao phủ** khung; **không tự crop** | **160 × 80** | Cần đủ độ lớn để crop riêng ở bước sau |
| **`m_fill`** | Scale đủ phủ khung rồi **crop giữa** | **150 × 80** | Thẻ sản phẩm, ảnh đại diện, thumbnail cố định |
| **`m_pad`** | Scale vừa khung rồi **đệm nền** tới kích thước đích | **150 × 80** (có viền) | Ảnh sản phẩm cần thấy trọn vẹn, logo |
| **`m_fixed`** | Ép đúng chiều rộng/cao, có thể **làm méo hình** | **150 × 80** (méo) | Chỉ khi được chấp nhận bóp méo theo nghiệp vụ |

Đối với `m_lfit`, nếu muốn hiển thị ảnh trong khung cố định CSS, nên để CSS xử lý phần không gian còn lại. Đối với `m_fill`, phải kiểm tra trường hợp đầu người, chữ trên ảnh hoặc logo bị **crop mất thông tin**. Nếu nội dung quan trọng nằm ngoài giữa ảnh, cần crop theo vùng chủ thể (focal point) do người dùng chọn hoặc dùng công cụ xử lý ảnh phù hợp hơn.

Ví dụ cú pháp:

~~~text
# Ảnh chi tiết: lớn nhất 1280 × 960, giữ nội dung:
?x-oss-process=image/resize,m_lfit,w_1280,h_960

# Ảnh card tỉ lệ 4:3, crop giữa:
?x-oss-process=image/resize,m_fill,w_320,h_240

# Logo luôn trọn hình trong avatar 160 × 160, nền trắng:
?x-oss-process=image/resize,m_pad,w_160,h_160,color_FFFFFF

# Tránh ép ảnh 16:9 thành vuông bằng m_fixed nếu không có chủ đích.
~~~

### 4.1. Kích thước logic, DPI/DPR và chất lượng

Thiết bị có **device pixel ratio (DPR) = 2** thường cần ảnh nội tại gần **hai lần** kích thước CSS để giữ độ nét. Một card hiển thị rộng **320 CSS px** có thể dùng rendition **640 px** nếu chiều cao/tỷ lệ tương ứng. Trong HTML có thể dùng `srcset` để trình duyệt chọn ảnh phù hợp theo `sizes` và DPR, thay vì luôn gửi file lớn.

Chất lượng **`q_80` không có nghĩa file cuối có kích thước bằng 80% bản gốc**. Dung lượng còn phụ thuộc nội dung, định dạng, ảnh gốc, kích thước đầu ra và thuật toán nén. Hãy đo chất lượng thị giác và byte thực tế; ví dụ bắt đầu thử với JPEG/WebP `q_75`–`q_85` rồi điều chỉnh dựa trên hình ảnh thực.

### 4.2. Định dạng nguồn, đầu ra và ảnh động

- Ảnh JPEG phù hợp ảnh chụp, nhưng không giữ transparency; WebP hỗ trợ nén tốt trong nhiều tình huống web.
- PNG phù hợp ảnh có nền trong suốt, biểu tượng hoặc chi tiết sắc nét; đổi PNG thành JPEG có thể làm mất kênh alpha.
- AVIF/HEIC có thể cho chất lượng nén tốt nhưng **khả năng xuất định dạng phụ thuộc Region**; không tự giả định có mặt ở mọi bucket.
- Ảnh động như GIF cần xem kỹ cách giữ **animation**: tài liệu image styles lưu ý nếu muốn ảnh đầu ra còn động, phải cấu hình định dạng GIF phù hợp. Chuyển sang JPG hoặc một số bước xử lý khác có thể chỉ tạo ảnh tĩnh.
- Metadata **EXIF orientation** có thể làm hình xoay sai khi crop/resize; kiểm tra dữ liệu orientation trước khi quyết định thứ tự xử lý.

## 5. Image styles: hợp đồng biến thể có tên và có phiên bản

Một **image style** là tập thao tác IMG đặt tên, được tạo **trên từng OSS bucket** và gọi lại bằng:

~~~text
https://<bucket>.oss-<region>.aliyuncs.com/<object-key>?x-oss-process=style/<style-name>
~~~

Ví dụ:

~~~text
# Style card_320_webp_v1 chứa:
image/resize,m_fill,w_320,h_240/quality,q_80/format,webp

# Gọi style đã đăng ký:
https://example-bucket.oss-ap-southeast-1.aliyuncs.com/photos/item-01.jpg?x-oss-process=style/card_320_webp_v1
~~~

Có thể dùng **custom separator** như `!` để viết `/photos/item-01.jpg!card_320_webp_v1` khi bucket cấu hình cho phép. URL này không phải thao tác resize chung của HTTP; chỉ hoạt động khi **OSS bucket đã định nghĩa style và delimiter tương ứng**.

Theo tài liệu Alibaba Cloud năm 2026, một bucket hỗ trợ **tối đa 50 styles theo mặc định**; nếu cần thêm phải xin hỗ trợ. Tên style dùng chữ cái, chữ số, dấu gạch dưới, gạch ngang hoặc dấu chấm và dài **1–63 ký tự**. Đừng sinh một style mới cho mỗi người dùng hoặc mỗi pixel.

### 5.1. Danh mục style mẫu cho sản phẩm

| Style | Định nghĩa xử lý gợi ý | Mục đích |
| --- | --- | --- |
| `avatar_160_webp_v1` | `image/resize,m_fill,w_160,h_160/quality,q_80/format,webp` | Avatar vuông |
| `card_320_webp_v1` | `image/resize,m_fill,w_320,h_240/quality,q_80/format,webp` | Card mobile, 1× |
| `card_640_webp_v1` | `image/resize,m_fill,w_640,h_480/quality,q_80/format,webp` | Card mật độ cao, 2× |
| `card_640_jpg_v1` | `image/resize,m_fill,w_640,h_480/quality,q_82/format,jpg` | Phương án JPEG fallback |
| `detail_1280_webp_v1` | `image/resize,m_lfit,w_1280,h_1280/quality,q_83/format,webp` | Trang chi tiết không cắt |
| `logo_240_png_v1` | `image/resize,m_pad,w_240,h_240,color_FFFFFF/format,png` | Logo cần giữ chi tiết và khung vuông |

Danh mục trên là **đề xuất thiết kế**, chưa phải styles mặc định của OSS. Tên style có `_v1` để giữ một **hợp đồng đầu ra ổn định**. Nếu thay cách crop/chất lượng khiến ảnh người dùng nhìn thấy khác, tạo style `_v2` và sửa URL ở ứng dụng; đừng âm thầm sửa `v1` rồi để CDN/browser giữ phiên bản cũ theo cache.

### 5.2. Quy trình tạo một style qua OSS Console

1. Chọn **Region** và bucket chứa original; truy cập **OSS Console → Buckets → [bucket] → Data Processing → IMG**.
2. Chọn **Create Style** và đặt tên, ví dụ `card_320_webp_v1`.
3. Trong **Advanced Settings**, nhập `image/resize,m_fill,w_320,h_240/quality,q_80/format,webp`.
4. Lưu, thử với ảnh ngang, ảnh dọc, ảnh có chữ và ảnh có transparent background; xác minh độ phân giải và format thực tế.
5. Ghi danh mục style vào cấu hình ứng dụng, mô tả mục đích, owner, ngày thay đổi và các URL sử dụng.
6. Lặp lại chỉ với các kích thước cần thiết, không lập mọi hoán vị width × height × format × quality.

**Lưu ý:** style áp dụng trong **bucket** đang khai báo; hai bucket khác nhau không mặc nhiên dùng chung catalog style. Khi có nhiều môi trường `dev`/`prod` hoặc nhiều Region, cần đồng bộ cấu hình style bằng IaC/API hoặc quy trình triển khai được kiểm soát và kiểm thử tương ứng.

## 6. Tích hợp responsive images vào frontend

Mục tiêu là để trình duyệt chọn kích thước và định dạng phù hợp mà vẫn giữ `alt`, tỷ lệ và hạn chế giật bố cục (layout shift).

Ví dụ dùng **styles đã tạo** với một **ảnh được phép công khai** qua domain nội dung:

~~~html
<picture>
  <source
    type="image/webp"
    srcset="
      https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_320_webp_v1 320w,
      https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_640_webp_v1 640w
    "
    sizes="(max-width: 640px) 90vw, 320px"
  />
  <img
    src="https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_640_jpg_v1"
    width="320"
    height="240"
    loading="lazy"
    decoding="async"
    alt="Ảnh sản phẩm minh họa"
  />
</picture>
~~~

**Giải thích:**

- `<picture>` ưu tiên WebP khi browser hỗ trợ; `<img>` là phương án fallback JPEG.
- `srcset` cho biết **chiều rộng nội tại** của biến thể: `320w` và `640w`; `sizes` khai báo độ rộng hiển thị dự kiến.
- `width`/`height` mô tả tỷ lệ layout 4:3, giúp giảm **CLS** (cumulative layout shift).
- `loading="lazy"` dành cho ảnh dưới màn hình; ảnh **hero/LCP** ở đầu trang thường không nên lazy-load, cần cân nhắc `fetchpriority="high"` và kích thước thích hợp.
- `img.example.com` phải được cấu hình đúng với OSS/CDN và HTTPS; ví dụ tên miền **không có nghĩa** đã tồn tại hoặc bucket đã public.

Với banner có thông tin quan trọng ở một vị trí cụ thể, nên dùng **art direction**: tạo rendition riêng cho mobile và desktop, cấu hình `<source media="...">` và kiểm tra chủ thể không bị crop sai.

### 6.1. Quy ước đặt object key và mapping

Đề xuất một cấu trúc:

~~~text
originals/
  tenant-01/
    product-458/
      a1b2c3...jpg              # original không suy từ tên user
variants/                      # chỉ dùng nếu tạo file sẵn
  tenant-01/
    product-458/
      a1b2c3.../
        card_320_webp_v1.webp
        card_640_webp_v1.webp
~~~

Ứng dụng nên lưu **object key gốc**, ID ảnh, owner, MIME đã xác nhận, kích thước và phiên bản nguồn trong database; URL phân phối được sinh từ **object key + style/version + domain + policy truy cập**. Không lưu một danh sách URL vô hạn vào bảng chính và không lấy đuôi filename do client gửi làm bằng chứng loại file.

Đối với upload mới, có thể lưu object dưới **khóa bất biến** (ví dụ UUID hoặc content hash có chính sách bảo mật phù hợp). Khi thay ảnh, cấp object key mới và cập nhật tham chiếu; cách này dễ xử lý cache hơn ghi đè lên object cũ nhưng cùng URL.

## 7. Ảnh public và private: chữ ký phải bao gồm tham số xử lý

### 7.1. Public-read image

Với object thật sự cho phép **anonymous public-read**, URL chứa `?x-oss-process=image/...` hoặc `?x-oss-process=style/...` có thể được tải mà không cần chữ ký. Điều này phù hợp với ảnh sản phẩm công khai, banner marketing hoặc thumbnail không nhạy cảm.

Không sử dụng `public-read-write` để tiện thử URL: chế độ cho phép người lạ **ghi** object có thể dẫn đến thay đổi nội dung trái phép. Bucket và object policy vẫn phải có quyền tối thiểu cần thiết.

### 7.2. Private image và signed URL

Với **bucket/object private**, người đọc phải có quyền truy cập. Không thể lấy một signed URL đã tạo cho object gốc rồi **nối thêm** `&x-oss-process=...` tùy ý; tham số xử lý cần được **đưa vào yêu cầu tại thời điểm ký** bằng SDK/API, nếu không có thể bị từ chối do chữ ký không khớp.

Một ví dụ **Java OSS SDK V1** sử dụng **Signature V4** để tạo presigned GET URL có xử lý ảnh (mẫu triển khai học tập, điều chỉnh phiên bản thư viện thực tế):

~~~java
import com.aliyun.oss.*;
import com.aliyun.oss.common.auth.*;
import com.aliyun.oss.common.comm.SignVersion;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;

import java.net.URL;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;

public class SignedImageUrlExample {
    public static void main(String[] args) {
        String region = "ap-southeast-1"; // Region của bucket
        String endpoint = "https://oss-ap-southeast-1.aliyuncs.com";
        String bucket = "your-private-bucket";
        String objectKey = "originals/product-458/source.jpg";

        // Dùng credential provider; không nhúng AccessKey vào source code.
        CredentialsProvider credentials =
            CredentialsProviderFactory.newEnvironmentVariableCredentialsProvider();

        ClientBuilderConfiguration cfg = new ClientBuilderConfiguration();
        cfg.setSignatureVersion(SignVersion.V4);

        OSS client = OSSClientBuilder.create()
            .endpoint(endpoint)
            .region(region)
            .credentialsProvider(credentials)
            .clientConfiguration(cfg)
            .build();

        try {
            GeneratePresignedUrlRequest req =
                new GeneratePresignedUrlRequest(bucket, objectKey, HttpMethod.GET);
            req.setExpiration(Date.from(Instant.now().plus(Duration.ofMinutes(10))));
            // Tham số này tham gia vào quá trình tạo chữ ký.
            req.setProcess("image/resize,m_fill,w_320,h_240/format,webp");

            URL signed = client.generatePresignedUrl(req);
            System.out.println(signed); // Chỉ minh họa: không log URL thật trong production.
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Thực hành an toàn:** trong môi trường thật, nên cấp quyền qua **RAM role/STS** và provider credential phù hợp cho ECS, container hoặc Function Compute. Một signed URL là một **bearer token trong khoảng thời gian hiệu lực**: bất kỳ ai có URL đều có thể dùng theo quyền đã ký, vì vậy không đưa URL thật vào analytics, log công khai hoặc referrer không kiểm soát.

**Đối với ảnh private phía sau CDN:** dùng tính năng **private bucket back-to-origin** và cơ chế xác thực client trên CDN/token URL nếu cần. Theo tài liệu CDN, khi bật origin authentication cho private OSS bucket, **client cần dùng URL không chứa OSS signature**, còn CDN tự ký request về OSS. Không trộn signed OSS URL vào luồng CDN origin signing như ví dụ public URL ở trên. Cần thiết kế cách kiểm tra quyền người dùng ở lớp phân phối một cách riêng biệt.

### 7.3. Bảo vệ ảnh gốc

OSS có tính năng **source image protection** cho phép giới hạn việc lấy ảnh original qua anonymous URL và chỉ cho phép truy cập bằng **style** hoặc signed URL. Theo tài liệu năm 2026, đây là tính năng **public preview phải liên hệ hỗ trợ để dùng** và áp dụng cho public-read objects theo các điều kiện cụ thể; nó **không phải** biện pháp thay thế bucket private, IAM hoặc biện pháp chống sao chép tuyệt đối.

Nếu hệ thống chỉ bán ảnh preview có watermark, cần thiết kế bản gốc **private**, quyền nhận bản gốc riêng, và không tin rằng một watermark hay style URL có thể bảo vệ hoàn toàn một file đã được phát công khai.

## 8. Kết hợp CDN: cache key phải phân biệt đúng biến thể

Khi ảnh đi qua CDN, gói tin thường theo luồng:

~~~mermaid
sequenceDiagram
    participant Browser as Trình duyệt
    participant CDN as Alibaba Cloud CDN
    participant OSS as OSS IMG
    Browser->>CDN: GET /item.jpg?x-oss-process=style/card_320_webp_v1
    alt CDN có bản cache của đúng style
      CDN-->>Browser: HIT: ảnh 320 WebP
    else Chưa có bản cache
      CDN->>OSS: Origin fetch GIỮ x-oss-process
      OSS-->>CDN: Ảnh đã resize/convert
      CDN-->>Browser: MISS: ảnh đã xử lý, cache theo khóa đúng
    end
~~~

**Lỗi cấu hình rất phổ biến:** bật **Ignore Parameters**/lọc toàn bộ query string trong CDN. Khi đó:

- URL `/item.jpg` và `/item.jpg?x-oss-process=image/resize,w_320` có thể dùng **chung cache key**.
- CDN có thể **bỏ tham số khi gọi origin**, khiến OSS trả ảnh original thay vì phiên bản nhỏ.
- Hai biến thể 320 và 640 có thể bị trả cùng một response, tạo lỗi hiển thị và lãng phí băng thông.

Với **OSS IMG chạy ở origin**, cấu hình CDN **retain query parameter `x-oss-process`** trong cache key và khi back-to-origin, hoặc dùng quy tắc **Custom Cache Key** thích hợp. Nếu muốn dùng `!styleName` trong path, phải cấu hình custom separator đúng tại OSS và xác nhận CDN không xóa phần path đó.

**Không nhầm với CDN Image Editing:** khi dùng bộ xử lý ảnh **ngay tại CDN edge** thay vì IMG của OSS, tham số, định dạng hỗ trợ, chính sách cache và cách tính phí có thể khác. Chọn rõ lớp xử lý để tránh nén/crop hai lần và không đoán rằng cấu hình ở một sản phẩm được tự động dùng bởi sản phẩm khác.

### 8.1. Versioning và invalidation

Một biến thể có thể được cache ở nhiều lớp: **browser → CDN → OSS/object**. Khi thay ảnh hoặc thay style:

1. Ưu tiên **object key mới** cho original mới và **style name mới** khi thay hành vi đầu ra.
2. Ứng dụng phát URL mới; browser/CDN có thể cache lâu nếu URL bất biến.
3. Nếu bắt buộc ghi đè cùng key/style, lập kế hoạch **purge/refresh** CDN và kiểm tra header cache; không chỉ thay metadata trong database.
4. Với ảnh liên quan quyền truy cập cá nhân, tránh cache public vô tình bằng header/cache policy hoặc cấu hình CDN không phù hợp.

### 8.2. Quan sát cache thực tế

Một kiểm tra phổ biến:

~~~bash
# Thay URL bằng domain CDN và style đã cấu hình, được phép truy cập.
curl -sSI "https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_320_webp_v1"

# So kích thước response của hai styles khác nhau bằng header hoặc tải thực tế.
curl -sSI "https://img.example.com/photos/item-01.jpg?x-oss-process=style/card_640_webp_v1"
~~~

Quan sát **Content-Type**, **Content-Length** (nếu được trả), trạng thái `HIT/MISS` trong `X-Cache` của CDN và thời gian response. Không dùng **ETag** làm bằng chứng bản 320 và 640 có byte giống hay khác: theo FAQ OSS, ETag trả từ xử lý ảnh có thể **giống ETag của original** bất kể tham số IMG. Cần kiểm tra **Content-Type, kích thước ảnh thực và bytes**; nếu nghi ngờ CDN cache sai, đối chiếu URL về OSS origin trong môi trường được phép.

## 9. Giới hạn, chi phí và kiến trúc ở quy mô lớn

### 9.1. Giới hạn OSS IMG

Một số giới hạn theo tài liệu cập nhật 2026:

| Hạng mục | Giới hạn/điều kiện tham khảo | Hệ quả thiết kế |
| --- | --- | --- |
| Loại ảnh đầu vào | JPG, PNG, BMP, GIF, WebP, TIFF, HEIC và AVIF | Kiểm tra MIME thực, magic bytes; đầu vào khác có thể cần pipeline riêng |
| Kích thước file nguồn | **20 MB** mặc định | Kiểm tra upload sớm; có thể xin tăng quota theo hướng dẫn sản phẩm |
| Kích thước ảnh nguồn cho nhiều thao tác | Mỗi chiều tối đa **30.000 px**, tổng tối đa **250 triệu pixel** | Không tin rằng file nhỏ theo MB thì an toàn về độ phân giải |
| Đầu ra sau resize | Mỗi chiều tối đa **16.384 px**, tổng tối đa **16.777.216 pixel** | Quy hoạch width/height đầu ra trong giới hạn |
| Xoay ảnh | Có giới hạn riêng, ví dụ ảnh nguồn tối đa **4.096 px** mỗi chiều cho thao tác rotation | Không áp dụng một giới hạn duy nhất cho mọi thao tác |
| Image styles | **50/bucket** mặc định | Thiết kế catalog biến thể có chủ đích |
| Format AVIF/HEIC | Phụ thuộc Region và giới hạn encode/decode riêng | Có fallback WebP/JPEG, kiểm tra Region hiện hành |
| IMG throughput và QPS | Có hạn mức theo Region, loại tác vụ và nguồn ảnh | Tải cao cần kiểm tra Quota Center hoặc dùng pre-generation/CDN |

Các giới hạn này được nêu để **lập kế hoạch**, không thay cho kết quả kiểm tra trên bucket/Region thật. Ảnh động có tổng số pixel bằng **chiều rộng × chiều cao × số frame**; một GIF nhỏ về MB vẫn có thể quá ngưỡng xử lý vì nhiều frame.

### 9.2. Ảnh không đáng tin cậy

Quy trình upload phải xem ảnh là **input không tin cậy**:

- Kiểm tra **loại file bằng nội dung**, không chỉ extension/Content-Type do browser cung cấp.
- Giới hạn kích thước upload, chiều ảnh, tổng pixel và số frame để tránh file gây tiêu tốn tài nguyên giải mã.
- Nếu hệ thống có yêu cầu chống mã độc/kiểm duyệt, xử lý qua pipeline riêng trước khi cho phép public.
- Quản lý **EXIF/GPS/location** và metadata cá nhân, xóa hoặc giới hạn trước khi công khai bản gốc và biến thể theo yêu cầu dữ liệu.
- Chỉ cho phép **một tập style/width định trước**; không để người dùng tùy ý yêu cầu xử lý rất tốn CPU hoặc tạo vô số cache-key variants.
- Có fallback nếu nguồn ảnh bị lỗi/không hỗ trợ; không phát public link đến bản gốc không được kiểm duyệt chỉ để “hiển thị tạm”.

### 9.3. Chi phí và hiệu năng

Chi phí phụ thuộc Region, object storage class, lượng request, byte truyền và các dịch vụ trong chuỗi phân phối. Tài liệu OSS IMG nêu **GetObject request fee** và **outbound traffic fee theo ảnh xử lý**. Ngoài ra phải cộng chi phí OSS storage, **CDN request/traffic**, cache miss về origin, bản biến thể lưu thành object (nếu có), SLS logs, quy trình xử lý bổ sung hoặc IMM.

Mô hình định tính:

\[
\text{Tổng chi phí} =
\text{Lưu trữ} + \text{OSS GET/IMG và egress}
+ \text{CDN} + \text{lưu các variants}
+ \text{pipeline và observability}
\]

Đừng quy đổi một **image style** thành một object thật nếu hệ thống chỉ đang dùng xử lý động. Ngược lại, đừng cho rằng một request CDN cache-hit luôn tạo lại một lượt IMG trên OSS: **cache hit có thể trả ảnh ngay tại edge**. Vì vậy cache hit ratio, top styles và số origin fetch là dữ liệu quan trọng để dự toán.

Để ra quyết định giữa **on-demand** và **pre-generated**:

| Tiêu chí | On-demand IMG + CDN | Tạo variants sẵn |
| --- | --- | --- |
| Số lượng kiểu ảnh | Linh hoạt, phù hợp tập style nhỏ | Phải chọn biến thể từ trước |
| Latency lần đầu | Có thể cao hơn do origin processing | Thường ổn định hơn sau khi tạo |
| Lưu trữ | Chủ yếu lưu original (ngoài cache) | Lưu thêm mỗi biến thể |
| Vận hành | Quản lý OSS style, CDN cache và quota | Quản lý pipeline, tái tạo và dọn bản cũ |
| Tải lớn/định dạng tốn CPU | Cần xét QPS/quota, cache hit ratio | Thích hợp khi hot variants được truy cập rất thường xuyên |
| Nội dung riêng tư | Signed URL hoặc private CDN policy | Private object/URL cho từng variant, kiểm soát quyền tương ứng |

## 10. Thực hành: tạo catalog biến thể cho một ảnh sản phẩm

### 10.1. Chuẩn bị

Giả sử tài khoản học tập có:

- Bucket OSS tại một Region phù hợp, ví dụ `ap-southeast-1`.
- Một ảnh mẫu được phép chia sẻ công khai để test, khoảng 2000 × 1500 px, tên `photos/item-01.jpg`.
- Quyền RAM để **quản lý image styles** trong bucket và quyền `GetObject` đối với ảnh mẫu.
- Nếu dùng CDN: một domain `img.example.com` được cấu hình đúng, HTTPS và cơ chế origin phù hợp.

**Không chuyển bucket production từ private sang public-read chỉ để test.** Với bucket private, thực hiện phần test URL bằng **signed URL có tham số IMG** ở bước tạo chữ ký; hoặc dùng bucket lab chứa ảnh không nhạy cảm.

### 10.2. Bước thực hiện

1. **Quan sát original:** lấy kích thước, format, dung lượng và orientation; có thể dùng `?x-oss-process=image/info` trong điều kiện được quyền truy cập.
2. **Tạo ba styles:** `card_320_webp_v1`, `card_640_webp_v1`, `detail_1280_webp_v1` bằng **Data Processing → IMG → Create Style**.
3. **Gọi URL style:** lấy response trên một ảnh ngang, một ảnh dọc; xác nhận đầu ra `m_fill` đúng 4:3 còn `m_lfit` giữ nội dung.
4. **Gắn responsive HTML:** dùng `picture`/`srcset` cho card rộng 320 CSS px với lựa chọn ảnh 320/640 px.
5. **Cấu hình CDN:** giữ tham số `x-oss-process` khi tạo cache key và origin fetch; chạy hai request tới cùng style rồi so sánh `HIT/MISS`.
6. **Tạo ảnh mới với object key khác:** cập nhật URL trong app và xác minh cache không lẫn ảnh cũ.
7. **Kiểm tra private access:** thử object private bằng URL không ký (kỳ vọng `403 AccessDenied` theo chính sách); sau đó thử signed URL có `setProcess` và TTL ngắn.
8. **Thu thập số liệu:** lập bảng kích thước byte, latency lần đầu/lần sau, cache status, response format và thị giác cho mỗi variant.
9. **Dọn lab:** xóa các styles/thử nghiệm không dùng, CDN test domain/tài nguyên tính phí nếu có và tuân theo quy trình xóa của tổ chức; giữ original nếu còn bài khác dùng.

### 10.3. Bảng ghi kết quả cần điền

| Style/URL | Kích thước đo được | Content-Type | Kích thước truyền tải | Lần đầu HIT/MISS | Lần sau HIT/MISS | Có crop sai? |
| --- | --- | --- | --- | --- | --- | --- |
| Original | Đo | Đo | Đo | Đo | Đo | Đo |
| `card_320_webp_v1` | Đo | Đo | Đo | Đo | Đo | Đo |
| `card_640_webp_v1` | Đo | Đo | Đo | Đo | Đo | Đo |
| `detail_1280_webp_v1` | Đo | Đo | Đo | Đo | Đo | Đo |

Mọi ô **“Đo”** cần được thay bằng kết quả thật; bài học không giả lập số liệu benchmark hoặc cam kết WebP luôn nhỏ hơn JPEG.

## 11. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| URL `x-oss-process` trả nguyên original | CDN bỏ query string, sai action hoặc rule không có hiệu lực | Kiểm tra cache key và origin request, sau đó thử trực tiếp trên OSS |
| Hai ảnh `320` và `640` có cùng byte/kích thước | CDN dùng chung cache key hoặc style định nghĩa giống nhau | Giữ `x-oss-process` trong cache key; so đúng response dimensions |
| Private object trả `403` | Không có chữ ký/quyền; thêm query sau khi ký | Tạo signed URL có tham số xử lý ngay lúc ký, kiểm tra RAM/STS và TTL |
| `The channel can be only accessed using style` | Source image protection đang bật và anonymous request dùng IMG tham số thô | Dùng URL style hợp lệ hoặc signed URL theo chính sách |
| Crop mất đầu người/logo | `m_fill` crop ở giữa, ảnh nguồn có chủ thể lệch | Dùng focal point/crop riêng hoặc `m_pad`/`m_lfit` |
| Ảnh bị méo | Dùng `m_fixed` với tỷ lệ gốc khác tỷ lệ đích | Đổi thành `m_lfit`/`m_fill`/`m_pad` |
| Ảnh đứng bị xoay ngang | EXIF orientation chưa được xử lý đúng | Kiểm tra `image/info` và cấu hình auto orientation trước resize |
| GIF hoạt ảnh trở thành ảnh tĩnh | Style không giữ định dạng động hoặc dùng thao tác/format không hỗ trợ | Bảo toàn GIF và kiểm tra giới hạn animated IMG |
| AVIF/HEIC không xuất được | Region/format/giới hạn encode chưa hỗ trợ | Đổi WebP/JPEG hoặc chuyển pipeline sang môi trường hỗ trợ |
| Hình đổi nhưng browser vẫn thấy ảnh cũ | URL không đổi, cache TTL chưa hết | Dùng key/style version mới, purge có kiểm soát nếu cần |
| `<img>` tải file thay vì preview | OSS endpoint và Content-Disposition/custom domain | Dùng custom domain + CNAME theo hướng dẫn OSS, kiểm tra response header |
| OSS IMG chậm khi có nhiều biến thể | Cache miss cao, xử lý ảnh lớn/định dạng nặng, quota IMG | Giảm bộ style, đo quota/cache hit, pre-generate hot variants |
| Chi phí CDN/OSS tăng mạnh | Nhiều biến thể vô ích, request churn, không cache, ảnh quá lớn | Kiểm tra top URL/styles, processed bytes, cache key và bill |
| ETag giống nhau dù ảnh khác cỡ | OSS IMG có thể trả ETag của original | Kiểm tra kích thước thực và bytes, không so ETag đơn lẻ |

Quy trình chẩn đoán có thứ tự: **quyền truy cập → URL/Region/object key → cú pháp xử lý hoặc style → giới hạn định dạng/kích thước → CDN cache key/origin fetch → Content-Type/byte thực → trình duyệt**. Điều chỉnh theo lớp phát sinh lỗi trước khi mở rộng IAM hoặc bật public-read.

## 12. Bài tập tình huống và tiêu chí hoàn thành

**Bối cảnh:** một sàn bán hàng có 500.000 ảnh trong OSS. Giao diện web, Android và iOS dùng thumbnail 4:3, avatar 1:1 và ảnh chi tiết giữ tỷ lệ. Ảnh sản phẩm công khai; ảnh giấy tờ người bán ở bucket private. Hiện tại frontend luôn tải ảnh 4000 × 3000, dẫn đến trang chậm và phí egress cao. Nhóm sắp triển khai CDN và cần tránh lộ ảnh giấy tờ.

**Yêu cầu:**

1. Chọn **một catalog tối đa sáu styles** đáp ứng card mobile 1×/2×, avatar, detail và fallback JPEG; nêu cách đặt tên/version.
2. Giải thích sự khác nhau của `m_fill` và `m_lfit` với ảnh sản phẩm có chữ ở rìa; trường hợp nào dùng `m_pad`?
3. Viết hai URL IMG: card **320 × 240 WebP** và detail giới hạn cạnh dài **1280** giữ tỷ lệ.
4. Thiết kế `<picture>`/`srcset` cho card 320 CSS px có hỗ trợ màn hình DPR 2.
5. Đề xuất cơ chế lưu original, tạo dynamic rendition và lúc nào cần pre-generate variants; chỉ ra những object key nào nên bất biến.
6. Trình bày cách xử lý ảnh **giấy tờ private**, từ RAM/STS, signed URL cho processing đến thời gian hiệu lực; không dùng một public-read bucket cho tất cả file.
7. Cấu hình nguyên tắc cache key/CDN để `style/card_320` không bị lẫn với `style/card_640`; mô tả cách xác nhận bằng `X-Cache` và kích thước ảnh.
8. Đề xuất bảng quan sát gồm **processed bytes, cache hit ratio, GetObject requests, p95 latency, lỗi 403/4xx, QPS IMG, chi phí OSS/CDN**.
9. Nêu quy trình đổi chất lượng từ `q_80` sang `q_75` mà không khiến người dùng nhận đồng thời hai phiên bản không nhất quán.
10. Nếu upload một GIF có 300 frame, giải thích vì sao phải tính tổng số pixel theo **cả frame** và kiểm tra đầu ra động trước khi phát hành.

**Tiêu chí đạt:**

| Nhóm | Yêu cầu |
| --- | --- |
| Tính đúng | Chọn đúng resize mode và output format; không nhầm image style với object variant |
| Bảo mật | Original nhạy cảm private; chữ ký chứa tham số xử lý; không phát AccessKey lâu dài |
| Hiệu năng | Có `srcset`, URL/style version, cache key đúng và phương án giảm cache miss |
| Độ tin cậy | Có fallback định dạng, kiểm tra EXIF/crop, giới hạn ảnh và xử lý lỗi |
| Vận hành | Có phép thử thật, giám sát chi phí, cách đổi style an toàn và quy trình xóa lab |

### Câu hỏi tự kiểm tra

1. Vì sao một ảnh 4000 × 3000 không nên được gửi nguyên vẹn cho thumbnail 160 × 160 trên mọi thiết bị?
2. Khác biệt quan trọng giữa `m_lfit` và `m_fill` là gì?
3. OSS image style có tự tạo một object mới trong bucket không?
4. Signed URL của object private đã tạo xong có thể nối `&x-oss-process=image/...` vào cuối không?
5. Nếu CDN bỏ toàn bộ query string, hai URL cùng object nhưng resize khác nhau sẽ gặp lỗi gì?
6. Nếu ảnh gốc được ghi đè nhưng URL vẫn như cũ, cache có thể trả ảnh cũ không?
7. Vì sao chất lượng `q_80` không chứng minh byte output bằng 80% byte gốc?
8. Khi xử lý animated GIF, cần lưu ý điều gì về định dạng và tổng pixel?
9. Vì sao source image protection không thể thay thế bucket private cho giấy tờ tùy thân?
10. Với ảnh public, khi nào nên chọn pre-generate thay vì xử lý IMG ở mỗi cache miss?

**Định hướng đáp án:** (1) dư byte, chậm tải và tốn phí; (2) fit không crop, fill crop giữa để đúng khung; (3) không, nếu chỉ dynamic rendition; (4) không, phải ký kèm tham số xử lý; (5) cache-key collision và/hoặc origin nhận sai tham số; (6) có; (7) chất lượng nén không tỷ lệ tuyến tính với byte; (8) giữ animation theo style và tính pixel cả frame; (9) không ngăn signed URL hoặc tất cả cách truy cập; (10) khi biến thể nóng, throughput/latency IMG và chi phí thúc đẩy xử lý trước.

## 13. Ghi nhớ và tài liệu tham khảo

**OSS IMG cho phép xử lý một original thành nhiều rendition thông qua `x-oss-process`; image styles gom thao tác thành hợp đồng có tên; CDN phân phối rendition với cache key đúng; frontend chọn kích thước bằng `srcset`; RAM/STS/signed URL giữ an toàn cho dữ liệu private.** Thiết kế tốt chọn ít biến thể, theo dõi độ nét, byte truyền, tỷ lệ cache hit và chi phí, đồng thời dùng versioning cho source và style để thay đổi có kiểm soát.

### Tài liệu chính thức Alibaba Cloud

- [OSS — Image processing (IMG) overview and limits](https://www.alibabacloud.com/help/en/oss/user-guide/overview-17)
- [OSS — Resize images](https://www.alibabacloud.com/help/en/oss/user-guide/resize-images-4)
- [OSS — Image processing methods: URL, SDK, API](https://www.alibabacloud.com/help/en/oss/user-guide/img-implementation-modes)
- [OSS — Image styles](https://www.alibabacloud.com/help/en/oss/user-guide/image-styles)
- [OSS — Convert image formats](https://www.alibabacloud.com/help/en/oss/user-guide/convert-image-formats-2)
- [OSS — Add watermarks](https://www.alibabacloud.com/help/en/oss/user-guide/add-watermarks)
- [OSS — Process private images with signed URLs (Java example)](https://www.alibabacloud.com/help/en/oss/user-guide/resize-images-4)
- [OSS — Protect source images](https://www.alibabacloud.com/help/en/oss/user-guide/protect-source-images)
- [OSS — Image processing FAQ (ETag, troubleshooting)](https://www.alibabacloud.com/help/en/oss/user-guide/faq-2)
- [OSS — Accelerate OSS access with CDN](https://www.alibabacloud.com/help/en/oss/user-guide/cdn-acceleration)
- [CDN — Custom cache key](https://www.alibabacloud.com/help/en/cdn/user-guide/create-custom-cache-keys)
- [CDN — CDN acceleration OSS FAQ](https://www.alibabacloud.com/help/en/cdn/use-cases/cdn-acceleration-oss-faq)
