# Đánh giá kích thước, định dạng, nén và chất lượng hiển thị

Trong chương **SEO hình ảnh**, bài học này hướng dẫn lựa chọn kích thước pixel, định dạng tệp và mức nén phù hợp để hình ảnh vừa rõ trên thiết bị của người dùng vừa tải hiệu quả. Một ảnh quá lớn làm tăng dữ liệu tải xuống và có thể kéo dài LCP; một ảnh nén quá mạnh gây nhòe, bệt màu hoặc mất chi tiết; một ảnh có kích thước không phù hợp khiến điện thoại tải tệp dành cho màn hình lớn hoặc ảnh bị phóng lớn quá mức.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Với hình ảnh, chất lượng kỹ thuật phải đi cùng khả năng khám phá và ngữ cảnh: ảnh cần liên quan đến nội dung trang, có URL ổn định, được nhúng bằng HTML phù hợp, có kích thước đáp ứng và không bị chặn crawler. Mục tiêu không phải tạo tệp nhỏ nhất bằng mọi giá, mà là cung cấp hình ảnh đủ sắc nét với dung lượng hợp lý cho từng vị trí hiển thị.

Sau bài học, bạn có thể:

- Phân biệt kích thước pixel, kích thước CSS, mật độ điểm ảnh và kích thước tệp.
- Chọn ảnh nguồn theo kích thước hiển thị, viewport và mật độ màn hình.
- Dùng `srcset`, `sizes` và `<picture>` để phân phối ảnh responsive và định dạng thay thế.
- Chọn JPEG, PNG, WebP, AVIF, SVG hoặc GIF theo loại nội dung.
- Phân biệt nén lossy và lossless, điều chỉnh chất lượng theo ảnh và mục đích sử dụng.
- Nhận biết artifact như ringing, blocking, banding, blur và chroma bleeding.
- Giữ tỷ lệ khung hình, màu sắc, độ sắc nét và vùng crop phù hợp.
- Dùng `width`, `height`, `loading`, `decoding` và `fetchpriority` đúng ngữ cảnh.
- Đánh giá ảnh LCP, lazy loading và tác động đến LCP/CLS.
- Xây dựng quy trình tối ưu hàng loạt, kiểm tra chất lượng và theo dõi sau triển khai.

## 1. Vì sao phải tối ưu kích thước, định dạng và chất lượng ảnh?

Hình ảnh thường chiếm phần lớn dung lượng tải của một trang có nhiều ảnh sản phẩm, ảnh bài viết hoặc banner. Khi ảnh quá nặng, trình duyệt mất nhiều thời gian và băng thông để tải. Người dùng trên mạng di động hoặc thiết bị cấu hình thấp chịu ảnh hưởng rõ hơn.

Ngược lại, giảm dung lượng quá mức có thể khiến ảnh mất chi tiết, màu không chính xác hoặc chữ trong ảnh khó đọc. Điều này ảnh hưởng đến trải nghiệm, khả năng đánh giá sản phẩm và mức độ tin cậy của nội dung.

| Quyết định | Nếu làm chưa tốt | Kết quả có thể gặp |
|---|---|---|
| Kích thước pixel | Tệp quá lớn hoặc quá nhỏ so với vùng hiển thị | Tốn dữ liệu hoặc ảnh bị vỡ khi phóng lớn |
| Định dạng | Chọn định dạng không phù hợp loại ảnh | Tệp nặng hoặc mất hỗ trợ transparency/animation |
| Nén | Chất lượng quá thấp hoặc tệp chưa được nén | Artifact dễ thấy hoặc tải chậm |
| Responsive delivery | Mọi thiết bị nhận cùng một ảnh lớn | Mobile tải nhiều dữ liệu không cần thiết |
| Hiển thị | Thiếu kích thước, crop sai hoặc ảnh LCP tải muộn | Layout shift, ảnh mờ hoặc LCP cao |

### 1.1. Tối ưu ảnh có liên hệ với SEO như thế nào?

- Ảnh chất lượng tốt giúp người dùng hiểu nội dung, sản phẩm và ngữ cảnh trực quan.
- Ảnh tải nhanh góp phần cải thiện hiệu năng trang, đặc biệt khi ảnh là phần tử LCP.
- Kích thước đáp ứng giúp thiết bị nhỏ không phải tải ảnh desktop quá lớn.
- HTML image element và URL có thể crawl giúp Google khám phá ảnh.
- Tên tệp, alt text, caption và nội dung xung quanh cung cấp ngữ cảnh cho ảnh.

Không có một mức dung lượng hoặc định dạng duy nhất bảo đảm thứ hạng. Cần cân bằng chất lượng cảm nhận, tốc độ, khả năng tương thích và khả năng crawl.

## 2. Phân biệt kích thước pixel, kích thước hiển thị và dung lượng tệp

Ba khái niệm thường bị nhầm lẫn:

- **Kích thước pixel (intrinsic dimensions):** số pixel thực tế của ảnh, ví dụ 1600 × 1200 px.
- **Kích thước hiển thị (rendered/CSS dimensions):** chiều rộng và chiều cao ảnh chiếm trên trang, ví dụ 800 × 600 CSS px.
- **Dung lượng tệp (file size):** số byte cần truyền để tải ảnh, ví dụ 180 KB.

Kích thước pixel không quyết định trực tiếp dung lượng tệp. Hai ảnh cùng 1600 × 1200 px có thể có dung lượng rất khác nhau do nội dung, định dạng, mức nén, metadata và màu sắc.

### 2.1. Ví dụ về ảnh quá lớn

Một trang sản phẩm hiển thị ảnh rộng 420 CSS px trên điện thoại nhưng luôn tải ảnh 2400 px. Ảnh vẫn có thể hiển thị sắc nét, nhưng thiết bị tải nhiều pixel hơn nhu cầu.

Nếu có ảnh 480 px, 960 px và 1440 px, trình duyệt có thể chọn bản phù hợp dựa trên kích thước vùng hiển thị và mật độ màn hình.

### 2.2. Ví dụ về ảnh quá nhỏ

Một ảnh nguồn rộng 400 px được hiển thị ở 900 CSS px. Trình duyệt phải phóng ảnh lên, nên các chi tiết có thể mềm hoặc răng cưa. Nén tốt không thể khôi phục chi tiết đã mất do ảnh nguồn thiếu pixel.

### 2.3. Mật độ điểm ảnh và device pixel ratio

Màn hình có mật độ điểm ảnh cao có thể cần nhiều pixel ảnh hơn kích thước CSS để hiển thị sắc nét.

Ví dụ vùng ảnh rộng 400 CSS px:

| Device pixel ratio (DPR) | Chiều rộng ảnh gần tương ứng |
|---:|---:|
| 1x | 400 pixel |
| 2x | 800 pixel |
| 3x | 1200 pixel |

Đây là cách ước lượng cho ảnh có cùng kích thước hiển thị. Trình duyệt còn cân nhắc viewport, zoom, mạng và các yếu tố lựa chọn tài nguyên.

### 2.4. Không cần xuất mọi ảnh ở độ phân giải tối đa

Ảnh hero rộng 1200 CSS px có thể cần bản nguồn lớn hơn để hiển thị trên màn hình DPR cao, trong khi icon nhỏ chỉ cần tệp vector hoặc raster rất nhỏ. Chọn kích thước theo vị trí sử dụng, không theo một preset chung cho toàn bộ thư viện.

## 3. Chọn kích thước ảnh theo vị trí hiển thị

Trước khi xuất ảnh, xác định nơi ảnh được dùng và kích thước thực tế ở các breakpoint.

### 3.1. Phân loại vị trí ảnh

| Vị trí | Đặc điểm | Cách chuẩn bị |
|---|---|---|
| Ảnh hero/LCP | Lớn, nằm ở đầu trang, ảnh hưởng LCP | Tạo bản đủ lớn, nén tốt, phát hiện sớm |
| Ảnh sản phẩm chính | Cần nhìn rõ chi tiết, có thể zoom | Giữ chất lượng cao, cung cấp nhiều kích thước |
| Thumbnail danh mục | Hiển thị nhỏ trong lưới | Tạo bản thumbnail riêng, tránh tải ảnh gốc |
| Ảnh bài viết | Phụ thuộc chiều rộng cột nội dung | Dùng responsive candidates theo layout |
| Avatar/icon | Kích thước nhỏ hoặc lặp nhiều | SVG hoặc raster nhỏ, cache tốt |
| Ảnh nền trang trí | Không mang nội dung chính | CSS background có thể phù hợp, nhưng không dùng thay ảnh nội dung cần index |

### 3.2. Tính kích thước ứng viên

Giả sử một ảnh card hiển thị ở 320 CSS px trên mobile, 420 CSS px trên tablet và 600 CSS px trên desktop. Nếu muốn hỗ trợ DPR 2x, có thể tạo các bản rộng khoảng 640, 840 và 1200 px.

Không nhất thiết phải tạo đúng một tệp cho mỗi breakpoint. Có thể tạo một tập candidate hợp lý để trình duyệt lựa chọn mà không tạo quá nhiều bản gần giống nhau.

### 3.3. Giữ tỷ lệ khung hình

Ảnh nguồn có thể có tỷ lệ 4:3, 1:1 hoặc 16:9. Khi hiển thị, chọn một trong hai cách:

- Giữ nguyên tỷ lệ ảnh bằng `height: auto`.
- Crop vào một khung nhất quán bằng `object-fit: cover` và xác định `object-position`.

Ví dụ:

```css
.product-card__image {
  width: 100%;
  aspect-ratio: 1 / 1;
  object-fit: cover;
  object-position: center;
}
```

Crop phải giữ phần quan trọng của sản phẩm. Không để ảnh thumbnail cắt mất logo, chi tiết nhận diện hoặc phần nội dung mà người mua cần xem.

### 3.4. Không phóng ảnh nhỏ thành ảnh lớn

Khi pipeline tạo ảnh tự động, cần kiểm tra kích thước nguồn. Nếu ảnh gốc chỉ có 500 px, không tạo tệp 1600 px bằng nội suy rồi xem đó là bản độ phân giải cao. Việc phóng lớn không thêm chi tiết thực.

## 4. Responsive images: srcset và sizes

Responsive images cho phép trình duyệt chọn một tệp phù hợp trong nhiều ứng viên. Điều này giảm lượng dữ liệu không cần thiết mà vẫn giữ độ sắc nét.

### 4.1. `srcset` với width descriptor

```html
<img
  src="/images/airpure-a300-800.jpg"
  srcset="
    /images/airpure-a300-480.webp 480w,
    /images/airpure-a300-800.webp 800w,
    /images/airpure-a300-1200.webp 1200w,
    /images/airpure-a300-1600.webp 1600w
  "
  sizes="(max-width: 600px) 100vw, (max-width: 1000px) 50vw, 600px"
  width="1200"
  height="1200"
  alt="Máy lọc không khí AirPure A300 màu trắng"
>
```

- `srcset` liệt kê URL và chiều rộng pixel thực tế của từng tệp (`w`).
- `sizes` mô tả chiều rộng dự kiến ảnh sẽ chiếm trong layout ở các điều kiện viewport.
- `src` là fallback cho trình duyệt/crawler không sử dụng được `srcset`.
- `width` và `height` cung cấp tỷ lệ nội tại để trình duyệt giữ chỗ trước khi ảnh tải xong.

Browser sử dụng `srcset`, `sizes`, DPR, khả năng mạng và chính sách lựa chọn của nó để quyết định candidate. Không thể buộc mọi trình duyệt luôn chọn cùng một URL trong mọi điều kiện.

### 4.2. `sizes` phải khớp với CSS layout

Nếu ảnh chiếm toàn chiều rộng trên mobile nhưng chỉ chiếm một nửa màn hình trên desktop, `sizes` cần mô tả đúng quy tắc đó.

Ví dụ:

```html
sizes="(max-width: 700px) 100vw, 50vw"
```

Nếu khai báo `sizes="100vw"` trong khi ảnh thực tế chỉ rộng 40vw, trình duyệt có thể tải candidate lớn hơn cần thiết. Nếu khai báo quá nhỏ, ảnh có thể bị mềm trên màn hình mật độ cao.

### 4.3. `srcset` với density descriptor

Với ảnh có kích thước hiển thị cố định, có thể dùng descriptor `1x`, `2x`:

```html
<img
  src="/images/logo-200.png"
  srcset="/images/logo-200.png 1x, /images/logo-400.png 2x"
  width="200"
  height="60"
  alt="Example"
>
```

Ở đây, `1x` và `2x` mô tả mật độ điểm ảnh. Không trộn density descriptor (`1x`, `2x`) với width descriptor (`480w`, `800w`) trong cùng một `srcset`.

### 4.4. `<picture>` để chọn định dạng và art direction

`<picture>` phù hợp khi muốn cung cấp định dạng hiện đại có fallback hoặc dùng crop khác nhau theo breakpoint.

```html
<picture>
  <source
    type="image/avif"
    srcset="/images/hero-800.avif 800w, /images/hero-1400.avif 1400w"
    sizes="100vw"
  >
  <source
    type="image/webp"
    srcset="/images/hero-800.webp 800w, /images/hero-1400.webp 1400w"
    sizes="100vw"
  >
  <img
    src="/images/hero-1400.jpg"
    width="1400"
    height="700"
    alt="Không gian phòng khách với máy lọc không khí đặt cạnh ghế sofa"
  >
</picture>
```

Trình duyệt chọn source đầu tiên mà nó hỗ trợ. Thẻ `img` bên trong cung cấp fallback và nội dung thay thế.

### 4.5. Art direction: crop khác nhau theo màn hình

Một ảnh banner desktop có thể đặt chủ thể ở bên phải để chừa chỗ cho chữ; trên mobile, crop vuông có thể đưa chủ thể vào giữa. Đây là art direction, không chỉ là thay đổi độ phân giải.

```html
<picture>
  <source
    media="(max-width: 600px)"
    srcset="/images/campaign-mobile.webp"
  >
  <img
    src="/images/campaign-desktop.webp"
    width="1600"
    height="700"
    alt="Bộ sưu tập sản phẩm mùa hè"
  >
</picture>
```

Chỉ dùng crop khác khi nội dung vẫn giữ ý nghĩa và chủ thể quan trọng không bị mất. Alt text cần mô tả ảnh đang được cung cấp trong từng ngữ cảnh.

## 5. Chọn định dạng theo loại hình ảnh

Không có định dạng tốt nhất cho mọi ảnh. Cần xét ảnh là ảnh chụp, minh họa phẳng, biểu tượng, logo, ảnh có transparency hay ảnh động.

### 5.1. Bảng so sánh định dạng

| Định dạng | Loại nội dung phù hợp | Ưu điểm | Hạn chế/lưu ý |
|---|---|---|---|
| JPEG/JPG | Ảnh chụp, ảnh nhiều màu | Hỗ trợ rộng, lossy hiệu quả | Không hỗ trợ transparency; nén mạnh có thể tạo artifact |
| PNG | Screenshot, ảnh có cạnh sắc, transparency | Lossless, alpha channel | Ảnh chụp thường nặng hơn định dạng lossy |
| WebP | Ảnh chụp, đồ họa, ảnh có transparency | Lossy và lossless, hỗ trợ alpha, animation | Cần fallback nếu hỗ trợ client không đáp ứng |
| AVIF | Ảnh chụp và một số đồ họa | Nén hiệu quả, hỗ trợ lossy/lossless và alpha | Mã hóa có thể tốn CPU hơn; cần kiểm tra pipeline và fallback |
| SVG | Logo, icon, sơ đồ vector | Co giãn không vỡ, thường nhẹ với hình đơn giản | Không phù hợp ảnh chụp; cần kiểm soát SVG không tin cậy |
| GIF | Ảnh động đơn giản, legacy | Hỗ trợ rộng, animation | Bảng màu giới hạn, thường không hiệu quả cho ảnh động hiện đại |

Google Search hỗ trợ các định dạng ảnh phổ biến như BMP, GIF, JPEG, PNG, WebP, SVG và AVIF khi được tham chiếu qua `src` của phần tử `img`. Với triển khai web hiện đại, nên chọn định dạng theo nội dung và cung cấp fallback phù hợp.

### 5.2. JPEG

JPEG phù hợp với ảnh chụp có nhiều màu chuyển tiếp và chi tiết phức tạp. Nén lossy giúp giảm dung lượng, nhưng mức nén quá cao có thể làm:

- Mất chi tiết nhỏ.
- Xuất hiện block ở vùng chuyển màu.
- Viền vật thể bị ringing.
- Màu quanh chữ hoặc cạnh sắc bị lem do chroma subsampling.

JPEG không có alpha transparency. Nếu cần nền trong suốt, hãy chọn PNG, WebP, AVIF hoặc SVG tùy nội dung.

### 5.3. PNG

PNG phù hợp với ảnh chụp màn hình, biểu đồ, chữ hoặc đồ họa có cạnh sắc và cần transparency. PNG thường dùng nén lossless nên không làm mất pixel gốc, nhưng ảnh chụp có thể tạo tệp rất lớn.

Trước khi chọn PNG cho mọi ảnh, thử WebP/AVIF lossless hoặc lossy chất lượng cao nếu loại nội dung cho phép và kết quả thị giác vẫn chính xác.

### 5.4. WebP

WebP hỗ trợ cả lossy và lossless, alpha transparency và animation. Nó thường giảm dung lượng so với JPEG/PNG/GIF trong nhiều trường hợp, nhưng kết quả phụ thuộc ảnh nguồn và cài đặt encoder.

WebP là lựa chọn thực tế cho nhiều ảnh web. Với pipeline đa định dạng, có thể cung cấp AVIF trước, WebP tiếp theo và JPEG/PNG fallback qua `<picture>`.

### 5.5. AVIF

AVIF có thể tạo tệp nhỏ hơn đáng kể so với JPEG ở mức chất lượng cảm nhận tương đương trong nhiều loại ảnh. Tuy nhiên, không có một tỷ lệ tiết kiệm cố định cho mọi ảnh. Thời gian encode, giải mã, công cụ xử lý và yêu cầu tương thích cũng cần được xem xét.

Nên thử AVIF trên các nhóm ảnh đại diện, kiểm tra chất lượng ở kích thước thực tế và duy trì fallback khi cần. Đừng chỉ so sánh dung lượng tệp mà bỏ qua độ sắc nét, màu sắc và artifact.

### 5.6. SVG

SVG mô tả hình ảnh bằng vector, phù hợp với logo, icon và sơ đồ có hình học rõ ràng. Khi phóng lớn, SVG không bị vỡ như raster.

Lưu ý:

- Tối ưu path, group và metadata không cần thiết.
- Không nhúng ảnh raster lớn bên trong SVG rồi kỳ vọng tệp sẽ nhẹ.
- Kiểm soát nguồn SVG và loại bỏ script hoặc nội dung không tin cậy khi nhận tệp từ bên ngoài.
- Với ảnh SVG có ý nghĩa, cung cấp accessible name/alt phù hợp trong HTML.

### 5.7. GIF và ảnh động

GIF chỉ có bảng màu tối đa 256 màu mỗi frame, nên không phù hợp với ảnh chụp nhiều màu hoặc animation dài. Với nội dung chuyển động, cân nhắc video MP4/WebM hoặc định dạng animation hiện đại tùy yêu cầu, có poster image và điều khiển truy cập được.

Ảnh động lớn có thể gây tốn băng thông và làm người dùng phân tâm. Chỉ dùng chuyển động khi nó truyền đạt thông tin hoặc có ích cho trải nghiệm.

## 6. Nén ảnh: lossy và lossless

Nén giúp giảm dữ liệu cần truyền. Hai nhóm cơ bản là lossy và lossless.

### 6.1. Lossy compression

Lossy giảm dung lượng bằng cách loại bỏ hoặc lượng tử hóa một phần thông tin hình ảnh. Nó thường hiệu quả với ảnh chụp vì nhiều chi tiết và nhiễu khiến một số sai khác khó nhận thấy.

Các định dạng có thể dùng lossy gồm JPEG, WebP và AVIF.

Ưu điểm:

- Có thể giảm dung lượng mạnh.
- Phù hợp ảnh chụp và ảnh nhiều màu.
- Giảm thời gian tải nếu chất lượng vẫn đáp ứng nhu cầu.

Rủi ro:

- Mất chi tiết nhỏ.
- Xuất hiện blocking/ringing.
- Lem màu ở cạnh sắc.
- Banding ở gradient.
- Chữ trong screenshot khó đọc.

### 6.2. Lossless compression

Lossless giảm dung lượng mà không làm mất dữ liệu pixel gốc. PNG, GIF, WebP và AVIF có chế độ lossless.

Phù hợp khi:

- Cần giữ pixel chính xác.
- Có chữ, đường nét hoặc biểu đồ.
- Ảnh sẽ tiếp tục được chỉnh sửa.
- Artifact nhỏ cũng có thể làm sai thông tin.

Lossless không đồng nghĩa luôn có dung lượng nhỏ. Một ảnh chụp có nhiều chi tiết có thể vẫn rất nặng khi nén lossless.

### 6.3. Chọn mức quality

Không có một giá trị quality dùng tốt cho mọi encoder và định dạng. Quality 80 của JPEG không tương đương quality 80 của WebP hoặc AVIF.

Quy trình nên là:

1. Chọn một ảnh đại diện.
2. Tạo nhiều bản với mức nén khác nhau.
3. So sánh dung lượng và chất lượng ở kích thước hiển thị thật.
4. Phóng lớn vùng có chi tiết quan trọng để xem artifact.
5. Chọn mức chất lượng thấp nhất vẫn đạt yêu cầu thị giác.
6. Lặp lại với các nhóm ảnh khác nhau.

Ảnh sản phẩm có chữ nhỏ, logo hoặc bề mặt cần phân biệt màu có thể cần mức chất lượng cao hơn ảnh minh họa trang trí.

### 6.4. Không nén nhiều lần từ bản đã nén

Với lossy, mỗi lần mở và lưu lại có thể làm suy giảm chất lượng thêm. Nên tạo các kích thước và định dạng từ master source chất lượng cao, không lấy JPEG đã nén làm nguồn cho toàn bộ pipeline nếu còn bản gốc.

### 6.5. Chọn phương pháp theo nội dung

| Loại ảnh | Hướng thử nghiệm |
|---|---|
| Ảnh sản phẩm | AVIF/WebP/JPEG lossy chất lượng cao; kiểm tra màu và chi tiết |
| Ảnh chụp phong cảnh | AVIF/WebP/JPEG lossy; xem gradient và vùng nhiều chi tiết |
| Logo trong suốt | SVG hoặc PNG/WebP lossless tùy nguồn |
| Screenshot có chữ | PNG hoặc WebP lossless; tránh nén lossy gây lem chữ |
| Biểu đồ | SVG hoặc PNG/WebP lossless để giữ cạnh và chữ |
| Thumbnail | Bản resize riêng, nén theo kích thước hiển thị |

## 7. Đánh giá chất lượng hiển thị bằng mắt và công cụ

Một tệp nhỏ hơn không tự động là tệp tốt hơn. Cần đánh giá ở đúng kích thước, thiết bị và ngữ cảnh.

### 7.1. Kiểm tra các dạng artifact

- **Blocking:** các ô vuông hoặc mảng khối ở vùng ảnh, thường thấy khi nén mạnh.
- **Ringing:** viền sáng/tối giả quanh cạnh tương phản cao.
- **Blurring:** chi tiết nhỏ bị mềm hoặc mất.
- **Banding:** dải màu xuất hiện trong vùng gradient vốn chuyển màu mượt.
- **Chroma bleeding:** màu lem qua đường biên, thường dễ thấy ở chữ hoặc cạnh màu sắc.
- **Noise amplification:** nhiễu hoặc hạt trở nên rõ hơn sau xử lý.

### 7.2. Xem ảnh ở kích thước thật

Ảnh nên được đánh giá ở kích thước CSS mà người dùng thực sự thấy, không chỉ ở chế độ zoom 400%. Sau đó phóng lớn các vùng quan trọng để kiểm tra artifact.

Ví dụ ảnh thumbnail 240 × 240 px cần rõ ở kích thước card. Không cần giữ chi tiết chỉ nhìn thấy khi phóng 800% nếu chúng không có ý nghĩa, nhưng không được làm mờ logo hoặc nhãn sản phẩm.

### 7.3. So sánh ảnh gốc và ảnh nén

Đặt hai ảnh cạnh nhau hoặc dùng chế độ split view. So sánh:

- Độ sắc nét ở cạnh vật thể.
- Màu sắc và cân bằng trắng.
- Chi tiết bề mặt.
- Vùng shadow/highlight.
- Chữ và logo.
- Vùng trong suốt và viền alpha.
- Tỷ lệ crop và vị trí chủ thể.

### 7.4. Chỉ số định lượng

Một số chỉ số có thể hỗ trợ so sánh:

- **PSNR:** đo sai khác tín hiệu pixel; dễ tính nhưng không luôn phản ánh chất lượng cảm nhận.
- **SSIM:** so sánh cấu trúc và độ tương đồng thị giác theo mô hình nhất định.
- **MS-SSIM:** đánh giá cấu trúc ở nhiều thang độ phân giải.
- **VMAF:** mô hình đánh giá chất lượng video, có thể được dùng trong một số quy trình media nhưng không phải lựa chọn mặc định cho mọi ảnh tĩnh.

Không nên dùng một chỉ số làm tiêu chuẩn duy nhất. Hai ảnh có cùng SSIM vẫn có thể khác nhau ở chi tiết quan trọng với người mua. Cần kiểm tra bằng mắt và thử trên giao diện thực.

### 7.5. Màu sắc và color profile

Ảnh có thể chứa ICC profile hoặc metadata màu. Khi chuyển đổi định dạng, cần kiểm tra màu hiển thị trên trình duyệt và thiết bị mục tiêu. Không loại bỏ profile một cách mù quáng nếu ảnh phụ thuộc profile để tái hiện màu chính xác.

Với ảnh sản phẩm, màu sắc sai có thể khiến người dùng hiểu nhầm màu thực tế. Nên dùng quy trình màu nhất quán và kiểm tra bản xuất sau khi chuyển đổi.

## 8. Kích thước hiển thị, crop và layout stability

### 8.1. Khai báo width và height

Khi trình duyệt biết tỷ lệ ảnh từ thuộc tính `width` và `height`, nó có thể dành sẵn không gian trước khi tải xong ảnh, giúp giảm layout shift.

```html
<img
  src="/images/desk-lamp-800.webp"
  width="800"
  height="1000"
  alt="Đèn bàn màu đen với chụp đèn kim loại"
>
```

CSS vẫn có thể làm ảnh co theo container:

```css
img {
  max-width: 100%;
  height: auto;
}
```

Thuộc tính width/height nên phản ánh kích thước nội tại hoặc tỷ lệ của ảnh, không nhất thiết là kích thước CSS cuối cùng.

### 8.2. Dùng aspect-ratio cho khung ảnh

Nếu card cần khung vuông hoặc 16:9, có thể khai báo `aspect-ratio` và dùng `object-fit`:

```css
.article-thumbnail {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
}
```

Ảnh nguồn và khung crop cần được chọn sao cho chủ thể không bị cắt mất. Nếu dùng art direction, hãy cung cấp crop phù hợp thay vì ép mọi ảnh vào cùng một tỷ lệ.

### 8.3. Đo CLS liên quan ảnh

CLS có thể tăng khi ảnh không có kích thước hoặc tỷ lệ được dành chỗ trước, khiến nội dung phía dưới bị đẩy xuống khi ảnh tải xong. Cần xem Layout Shift trong DevTools Performance và dữ liệu field để xác định phần tử gây dịch chuyển.

Không phải mọi thay đổi vị trí đều được tính vào CLS như nhau; hãy dùng công cụ đo và xem session window, thay vì chỉ suy đoán từ mắt.

## 9. Tối ưu ảnh LCP và lazy loading

Ảnh hero hoặc ảnh sản phẩm lớn có thể là phần tử LCP. Tối ưu dung lượng và thời điểm phát hiện ảnh có ảnh hưởng trực tiếp đến thời gian hiển thị nội dung chính.

### 9.1. Không lazy-load ảnh LCP

Ảnh nằm trong viewport đầu tiên và là ứng viên LCP thường nên được tải sớm. Đặt `loading="lazy"` cho ảnh này có thể làm trình duyệt trì hoãn request và tăng LCP.

```html
<img
  src="/images/home-hero-1200.webp"
  width="1200"
  height="600"
  fetchpriority="high"
  alt="Không gian sống hiện đại với các sản phẩm gia dụng"
>
```

Chỉ dùng `fetchpriority="high"` cho tài nguyên thực sự quan trọng, thường là ảnh LCP. Đặt ưu tiên cao cho nhiều ảnh có thể làm chúng cạnh tranh băng thông.

### 9.2. Lazy-load ảnh dưới màn hình đầu tiên

Ảnh ở phía dưới trang có thể dùng native lazy loading:

```html
<img
  src="/images/customer-story-800.webp"
  width="800"
  height="600"
  loading="lazy"
  alt="Khách hàng sử dụng sản phẩm trong phòng khách"
>
```

Browser quyết định thời điểm tải dựa trên khoảng cách tới viewport và các điều kiện khác. Không cần dùng JavaScript lazy loader cho trường hợp thông thường nếu native lazy loading đáp ứng được.

### 9.3. `decoding="async"`

`decoding="async"` gợi ý trình duyệt giải mã ảnh bất đồng bộ để giảm khả năng việc giải mã ảnh chặn nội dung khác. Đây là gợi ý cho browser, không bảo đảm ảnh sẽ xuất hiện sớm hơn trong mọi tình huống.

```html
<img
  src="/images/article-detail.webp"
  width="1000"
  height="667"
  decoding="async"
  loading="lazy"
  alt="Cận cảnh chi tiết sản phẩm"
>
```

### 9.4. Preload ảnh LCP khi cần

Nếu ảnh LCP được phát hiện muộn, có thể cân nhắc preload. Tuy nhiên, nếu ảnh đã xuất hiện sớm trong HTML bằng `img`, trình duyệt thường có thể phát hiện mà không cần preload.

```html
<link
  rel="preload"
  as="image"
  href="/images/home-hero-1200.webp"
  fetchpriority="high"
>
```

Với responsive image, preload cần dùng `imagesrcset` và `imagesizes` tương ứng để tránh tải một tệp khác với candidate mà thẻ `img` chọn. Không preload mọi ảnh hero của mọi breakpoint cùng lúc.

## 10. Phân phối ảnh qua CDN và image transformation

CDN hoặc image service có thể tạo các bản ảnh theo kích thước, định dạng và chất lượng từ một ảnh gốc.

### 10.1. Các tham số biến đổi phổ biến

- Width/height: kích thước đầu ra.
- Fit/crop: cách thay đổi tỷ lệ và cắt ảnh.
- Quality: mức nén.
- Format: WebP, AVIF, JPEG hoặc PNG.
- DPR: mật độ pixel mục tiêu.
- Background: màu nền khi cần chuyển ảnh trong suốt sang ảnh không alpha.

Ví dụ URL minh họa của một image service:

```text
https://img.example.vn/products/a300?width=800&format=webp&quality=82
```

Các tham số trên phụ thuộc nhà cung cấp. Không ghép query tùy ý nếu CDN không hỗ trợ hoặc cache key chưa tính đúng tham số.

### 10.2. Tránh tạo quá nhiều biến thể

Nếu mọi giá trị width, quality và crop đều tạo một URL mới, cache có thể bị phân mảnh và kho ảnh phình lớn. Chuẩn hóa các kích thước đầu ra thường dùng, ví dụ thumbnail, card, content và hero.

### 10.3. Cache và URL ổn định

Ảnh thường là tài nguyên tĩnh, nên dùng URL ổn định và cache dài nếu nội dung không đổi. Khi ảnh được thay thế, dùng URL version/hash mới hoặc purge cache có kiểm soát.

Google khuyến nghị tham chiếu nhất quán cùng một URL cho cùng một ảnh trên nhiều trang để crawler có thể cache và tái sử dụng ảnh thay vì phải tải nhiều URL trùng nội dung.

### 10.4. Kiểm tra CDN có phục vụ đúng định dạng không

Kiểm tra:

- `Content-Type` khớp định dạng thực.
- URL `.webp` hoặc `.avif` thực sự trả đúng định dạng.
- Không trả HTML lỗi hoặc challenge thay cho ảnh.
- Cache key phân biệt các tham số biến đổi cần thiết.
- `Vary: Accept` hoặc cơ chế thương lượng định dạng được cấu hình nhất quán nếu cùng URL trả nhiều định dạng.
- Ảnh có thể truy cập không cần cookie hoặc phiên đăng nhập.

Không chỉ dựa vào phần mở rộng URL để kết luận định dạng; kiểm tra response header và file thực tế.

## 11. Khả năng Google khám phá và xử lý ảnh

Tối ưu dung lượng không có ích cho tìm kiếm hình ảnh nếu crawler không thể tìm thấy hoặc tải ảnh.

### 11.1. Dùng HTML image element cho ảnh nội dung

Google có thể tìm ảnh từ thuộc tính `src` của phần tử `img`, kể cả `img` nằm trong `<picture>`. Google không lập chỉ mục ảnh được khai báo chỉ bằng CSS `background-image` theo cách như ảnh HTML.

Với ảnh truyền tải nội dung, nên dùng:

```html
<img
  src="/images/seo-image-compression.webp"
  width="1200"
  height="800"
  alt="So sánh ảnh gốc và ảnh đã nén ở cùng kích thước"
>
```

CSS background phù hợp cho trang trí, texture hoặc phần nền không mang thông tin độc lập.

### 11.2. Kiểm tra khả năng crawl

- URL ảnh trả response thành công.
- Không bị robots.txt chặn ngoài chủ đích.
- Không yêu cầu đăng nhập hoặc cookie riêng.
- CDN không chặn Googlebot bằng WAF hoặc hotlink rule sai.
- `src` fallback tồn tại khi dùng `picture`.
- Nội dung ảnh đúng với trang và có ngữ cảnh liên quan.
- Ảnh không bị thay bằng placeholder khi crawler tải.

### 11.3. Image sitemap

Image sitemap có thể giúp cung cấp URL ảnh mà crawler khó phát hiện từ nội dung HTML, đặc biệt khi ảnh được phân phối qua CDN hoặc thư viện ảnh lớn.

Ví dụ phần mở rộng image sitemap:

```xml
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
  <url>
    <loc>https://example.vn/san-pham/airpure-a300/</loc>
    <image:image>
      <image:loc>https://cdn.example.vn/images/airpure-a300-front.webp</image:loc>
      <image:caption>Máy lọc không khí AirPure A300 nhìn từ phía trước</image:caption>
    </image:image>
  </url>
</urlset>
```

Sitemap bổ sung khả năng khám phá; nó không thay thế việc ảnh phải truy cập được và được nhúng phù hợp trên trang. URL trong sitemap cần là URL chuẩn, hoạt động và không bị chặn.

### 11.4. Ảnh và trang đích

Nội dung, title, caption, alt và văn bản xung quanh ảnh giúp công cụ tìm kiếm hiểu ảnh liên quan đến chủ đề nào. Đặt ảnh gần phần văn bản giải thích nó. Không đặt ảnh sản phẩm trong một trang không có nội dung liên quan rồi kỳ vọng filename tự giải thích toàn bộ ngữ cảnh.

### 11.5. Tên tệp và URL

Tên tệp ngắn, mô tả nội dung có thể cung cấp tín hiệu nhẹ về chủ đề ảnh:

```text
may-loc-khong-khi-airpure-a300-mau-trang.webp
```

Tránh tên chung như `IMG00023.jpg` nếu có thể đặt tên mô tả. Không cần nhồi hàng loạt từ khóa vào filename. Nếu thay tên tệp, cần redirect hoặc cập nhật mọi tham chiếu, sitemap và cache phù hợp.

## 12. Metadata, EXIF và quyền riêng tư

Ảnh có thể chứa metadata như EXIF, thời gian chụp, thiết bị, tọa độ GPS, tác giả hoặc thông tin bản quyền.

### 12.1. Giữ metadata cần thiết

Thông tin bản quyền hoặc tác giả có thể hữu ích trong quy trình quản lý ảnh. Với ảnh cần quản lý quyền sử dụng, giữ metadata cần thiết hoặc dùng cơ chế metadata bản quyền phù hợp.

### 12.2. Loại bỏ metadata không cần thiết

EXIF có thể chứa vị trí GPS hoặc dữ liệu thiết bị không cần công khai. Trước khi xuất ảnh lên web, kiểm tra và loại bỏ metadata nhạy cảm không cần thiết.

Không loại bỏ profile màu hoặc metadata cần cho quy trình hiển thị chính xác mà không kiểm tra. Cần phân biệt metadata riêng tư với metadata kỹ thuật có ích.

### 12.3. Bản quyền và nguồn ảnh

Chỉ sử dụng ảnh có quyền sử dụng phù hợp. Nếu cần ghi nhận tác giả hoặc bản quyền, lưu thông tin trong hệ thống quản lý tài sản và hiển thị/khai báo theo yêu cầu pháp lý hoặc giấy phép. Không xem việc tối ưu hoặc đổi định dạng là cách loại bỏ nghĩa vụ bản quyền.

## 13. Quy trình tối ưu một ảnh từ nguồn đến trang web

### Bước 1: Xác định vai trò ảnh

Ảnh là hero/LCP, ảnh sản phẩm, thumbnail, ảnh bài viết, logo, icon, biểu đồ hay ảnh trang trí? Vai trò quyết định mức ưu tiên, chất lượng và cách nhúng.

### Bước 2: Xác định kích thước hiển thị

Đo chiều rộng CSS ở mobile/tablet/desktop, tỷ lệ khung hình và DPR mục tiêu. Chọn các candidate đủ bao phủ nhưng không tạo quá nhiều kích thước gần nhau.

### Bước 3: Chọn định dạng

- Ảnh chụp: thử AVIF, WebP và JPEG.
- Đồ họa/chữ: thử SVG, PNG hoặc WebP lossless.
- Ảnh trong suốt: chọn định dạng hỗ trợ alpha.
- Ảnh động: cân nhắc video hoặc định dạng animation phù hợp.

### Bước 4: Tạo các bản resize từ master source

Không phóng ảnh nhỏ lên kích thước lớn. Tạo bản theo các kích thước thực sự dùng trên website và giữ bản gốc trong kho tài sản.

### Bước 5: Chọn mức nén

Tạo vài mức quality, so sánh dung lượng và chất lượng cảm nhận. Kiểm tra đặc biệt logo, chữ, đường biên, gradient và màu sản phẩm.

### Bước 6: Kiểm tra màu, crop và metadata

Kiểm tra color profile, tỷ lệ, vị trí chủ thể, EXIF/GPS và quyền sử dụng.

### Bước 7: Triển khai responsive image

Dùng `srcset`/`sizes` hoặc `<picture>`, thêm `src` fallback, `width`/`height` và alt phù hợp. Lazy-load ảnh dưới viewport; giữ ảnh LCP được phát hiện sớm.

### Bước 8: Kiểm tra trên thiết bị thật

Kiểm tra điện thoại, desktop, màn hình DPR cao, mạng chậm và các breakpoint. Xem ảnh có mờ, crop sai hoặc tải candidate quá lớn không.

### Bước 9: Đo hiệu năng

Theo dõi dung lượng truyền, thời điểm bắt đầu tải ảnh LCP, LCP, CLS và cache hit. So sánh lab và field data.

### Bước 10: Kiểm tra khả năng khám phá

Xác minh ảnh có `img src`, URL truy cập được, không bị chặn, có ngữ cảnh phù hợp và sitemap ảnh nếu cần.

## 14. Ví dụ thực tế: tối ưu ảnh sản phẩm trên mobile

Một trang sản phẩm có ảnh gốc 2400 × 2400 px, JPEG dung lượng 1,8 MB. Trên mobile, ảnh chỉ hiển thị rộng 360 CSS px; trên desktop hiển thị rộng 720 CSS px. Ảnh sản phẩm có chữ nhỏ trên nhãn và bề mặt cần giữ màu chính xác.

### 14.1. Đánh giá ban đầu

- Ảnh nguồn lớn hơn nhiều so với kích thước CSS trên mobile.
- Tệp JPEG 1,8 MB có thể làm tăng thời gian tải.
- Nén quá mạnh có thể làm nhòe chữ trên nhãn và lem màu ở cạnh.
- Nếu ảnh là LCP, request lớn có thể kéo dài LCP.

### 14.2. Đề xuất tạo candidate

Tạo các bản 480 × 480, 800 × 800 và 1200 × 1200 px từ master source. Thử AVIF/WebP lossy chất lượng cao và JPEG fallback. Với ảnh có chữ nhỏ, kiểm tra kỹ artifact; nếu cần, giữ một bản lossless hoặc chất lượng cao hơn.

### 14.3. Markup responsive

```html
<picture>
  <source
    type="image/avif"
    srcset="
      /images/a300-480.avif 480w,
      /images/a300-800.avif 800w,
      /images/a300-1200.avif 1200w
    "
    sizes="(max-width: 700px) 100vw, 720px"
  >
  <source
    type="image/webp"
    srcset="
      /images/a300-480.webp 480w,
      /images/a300-800.webp 800w,
      /images/a300-1200.webp 1200w
    "
    sizes="(max-width: 700px) 100vw, 720px"
  >
  <img
    src="/images/a300-1200.jpg"
    srcset="/images/a300-480.jpg 480w, /images/a300-800.jpg 800w, /images/a300-1200.jpg 1200w"
    sizes="(max-width: 700px) 100vw, 720px"
    width="1200"
    height="1200"
    fetchpriority="high"
    alt="Máy lọc không khí AirPure A300 màu trắng, mặt trước và bảng điều khiển"
  >
</picture>
```

Vì ảnh là phần tử chính trong viewport, không thêm `loading="lazy"`. Với trang sản phẩm có nhiều ảnh gallery phía dưới, các ảnh đó có thể lazy-load.

### 14.4. Tiêu chí nghiệm thu

- Mobile tải candidate phù hợp với kích thước hiển thị và DPR.
- Ảnh rõ ở kích thước thực, chữ trên nhãn vẫn đọc được.
- Màu sản phẩm không lệch đáng kể so với master source.
- Không có crop mất chi tiết quan trọng.
- LCP cải thiện khi ảnh là phần tử LCP.
- Không có layout shift do thiếu kích thước.
- Ảnh vẫn truy cập được với fallback và URL ổn định.

## 15. Ví dụ thực tế: ảnh banner desktop và mobile

Một banner desktop rộng 1600 × 600 px có chủ thể ở bên phải và phần chữ ở bên trái. Khi thu nhỏ trên mobile, chủ thể bị nhỏ và khó nhận biết. Đội thiết kế tạo crop mobile 720 × 900 px, đưa chủ thể vào giữa và đặt nội dung chữ ở khu vực riêng của HTML.

```html
<picture>
  <source
    media="(max-width: 600px)"
    type="image/avif"
    srcset="/images/summer-mobile-720.avif"
  >
  <source
    media="(max-width: 600px)"
    type="image/webp"
    srcset="/images/summer-mobile-720.webp"
  >
  <source type="image/avif" srcset="/images/summer-desktop-1600.avif">
  <source type="image/webp" srcset="/images/summer-desktop-1600.webp">
  <img
    src="/images/summer-desktop-1600.jpg"
    width="1600"
    height="600"
    alt="Bộ sưu tập sản phẩm mùa hè với không gian ngoài trời"
  >
</picture>
```

Nếu banner chỉ là trang trí và phần chữ đã có trong HTML, alt có thể rỗng tùy ngữ cảnh. Nếu ảnh truyền tải thông tin riêng, alt cần mô tả phần thông tin đó. Không đưa toàn bộ nội dung quảng cáo vào ảnh rồi bỏ qua văn bản HTML tương đương.

## 16. Các lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mobile tải ảnh rất nặng | Chỉ có một bản desktop | Tạo responsive candidates và khai báo sizes đúng |
| Ảnh bị mờ trên màn hình DPR cao | Candidate quá nhỏ | Tạo bản 2x/3x hoặc width candidate phù hợp |
| Ảnh sản phẩm sai màu | Nén/chuyển đổi profile không đúng | Kiểm tra color management và bản xuất |
| Chữ trong ảnh bị lem | Lossy/chroma subsampling quá mạnh | Dùng PNG/WebP lossless hoặc quality cao hơn |
| Ảnh có block/ringing | Nén lossy quá mức | Tăng quality hoặc đổi codec |
| Ảnh gradient bị banding | Bit depth/quantization hoặc nén không phù hợp | Thử codec/cài đặt khác, kiểm tra vùng chuyển màu |
| Ảnh bị crop mất chủ thể | object-fit hoặc art direction không phù hợp | Điều chỉnh crop/object-position hoặc tạo bản riêng |
| Layout nhảy khi ảnh tải | Thiếu width/height hoặc tỷ lệ không ổn định | Khai báo kích thước nội tại và aspect ratio |
| LCP tăng sau khi tối ưu lazy loading | Ảnh LCP bị lazy-load | Bỏ lazy-load cho ảnh LCP và kiểm tra priority |
| Ảnh không được Google khám phá | Chỉ dùng CSS background hoặc URL bị chặn | Dùng img src, kiểm tra crawlability và sitemap |
| CDN trả sai loại file | Content negotiation/cache key lỗi | Kiểm tra Content-Type, Accept và cache variation |
| Nhiều URL ảnh trùng nội dung | Pipeline tạo URL không chuẩn hóa | Dùng URL ổn định và tái sử dụng cùng một asset |

## 17. Đo lường và theo dõi sau tối ưu

### 17.1. Chỉ số tài nguyên

- Kích thước tệp theo từng candidate.
- Tổng byte ảnh truyền trên trang.
- Số lượng request ảnh.
- Tỷ lệ cache HIT cho ảnh tĩnh.
- Kích thước pixel so với kích thước hiển thị.
- Định dạng thực tế được tải trên từng browser.

### 17.2. Chỉ số trải nghiệm

- LCP và thời gian bắt đầu tải ảnh LCP.
- CLS do ảnh hoặc vùng chứa ảnh.
- Thời gian tải ảnh trên mạng chậm.
- Tỷ lệ lỗi tải ảnh và response không phải image.
- Chất lượng ảnh trên thiết bị có DPR khác nhau.

### 17.3. Lab và field data

Lab test giúp so sánh trước/sau trong điều kiện tương đối giống nhau. Field data phản ánh thiết bị, mạng và vị trí thật. Cần theo dõi cả hai vì giảm dung lượng ảnh trong lab chưa chắc cải thiện rõ với nhóm người dùng có mạng nhanh, trong khi người dùng mạng yếu có thể hưởng lợi nhiều.

### 17.4. Phân nhóm theo template và vị trí

Đo riêng ảnh hero, ảnh sản phẩm, thumbnail và ảnh bài viết. Không gộp toàn bộ website thành một chỉ số trung bình vì một template có thể tải ảnh nặng hơn hẳn các template khác.

### 17.5. Search Console và Image Search

Theo dõi hiệu suất tìm kiếm hình ảnh trong Search Console khi có dữ liệu. Nếu ảnh giảm hiển thị hoặc click, kiểm tra:

- URL ảnh có thay đổi không.
- robots.txt hoặc CDN rule có chặn crawler không.
- Ảnh có còn được nhúng trong HTML không.
- Sitemap ảnh có còn hợp lệ không.
- Trang đích có còn nội dung và ngữ cảnh liên quan không.
- Ảnh có bị thay bằng placeholder hoặc phiên bản khác không.

## 18. Checklist đánh giá kích thước, định dạng, nén và chất lượng

### Kích thước và responsive

- [ ] Đã xác định vị trí và kích thước CSS của ảnh.
- [ ] Đã xét DPR và kích thước pixel cần thiết.
- [ ] Không phóng ảnh nguồn nhỏ thành bản lớn giả tạo.
- [ ] Có candidate phù hợp cho mobile/tablet/desktop.
- [ ] `srcset` dùng descriptor nhất quán.
- [ ] `sizes` phản ánh đúng layout thực tế.
- [ ] Có `src` fallback.
- [ ] Crop và tỷ lệ khung hình giữ được chủ thể quan trọng.

### Định dạng và nén

- [ ] Định dạng phù hợp với ảnh chụp, đồ họa, transparency hoặc animation.
- [ ] Đã thử WebP/AVIF khi phù hợp.
- [ ] Có fallback theo yêu cầu tương thích.
- [ ] Chọn lossy/lossless theo loại nội dung.
- [ ] Đã thử nhiều mức quality trên ảnh đại diện.
- [ ] Không nén lặp từ tệp lossy đã suy giảm.
- [ ] Không có artifact rõ ở kích thước hiển thị.
- [ ] Màu và transparency được giữ đúng.

### Hiển thị và hiệu năng

- [ ] Có `width` và `height` phù hợp.
- [ ] Ảnh LCP không bị lazy-load.
- [ ] `fetchpriority="high"` chỉ dùng cho ảnh thực sự quan trọng.
- [ ] Ảnh dưới viewport dùng lazy loading khi phù hợp.
- [ ] Không preload hàng loạt ảnh.
- [ ] Không có layout shift đáng kể do ảnh.
- [ ] Đã kiểm tra trên thiết bị thật và mạng chậm.

### SEO và khả năng crawl

- [ ] Ảnh nội dung dùng HTML `img src` hoặc `picture` có fallback.
- [ ] URL ảnh truy cập được và không bị chặn.
- [ ] Tên tệp mô tả, ngắn và không nhồi từ khóa.
- [ ] Alt text phù hợp ngữ cảnh và mục đích ảnh.
- [ ] Ảnh đặt gần nội dung liên quan.
- [ ] Image sitemap được dùng khi thực sự cần bổ sung khám phá.
- [ ] URL ảnh ổn định và được tái sử dụng nhất quán.
- [ ] Metadata riêng tư và quyền sử dụng đã được kiểm tra.

## 19. Bài tập tự kiểm tra

Một trang danh mục hiển thị ảnh card sản phẩm rộng 300 CSS px trên mobile và 520 CSS px trên desktop. Trang hiện chỉ dùng một JPEG 2000 × 2000 px dung lượng 1,4 MB cho mọi thiết bị. Ảnh là ảnh chụp sản phẩm có logo và chữ nhỏ trên bao bì. Ảnh đầu tiên nằm trong viewport và là phần tử LCP; các ảnh card còn lại ở phía dưới trang. Trình duyệt hiển thị layout shift khi ảnh tải xong.

**Yêu cầu:**

1. Đề xuất các kích thước ảnh đầu ra cho mobile và desktop, có xét DPR 2x.
2. Chọn định dạng và phương pháp nén cho ảnh này.
3. Viết markup responsive dùng `srcset` và `sizes`.
4. Chỉ ra cách xử lý ảnh LCP và các ảnh phía dưới viewport.
5. Giải thích nguyên nhân layout shift và cách sửa.
6. Đề xuất tiêu chí kiểm tra chất lượng và đo hiệu năng sau triển khai.

**Gợi ý tự đối chiếu:**

- Với vùng 300 CSS px, candidate khoảng 600 px đáp ứng DPR 2x; vùng 520 CSS px cần candidate khoảng 1040 px. Có thể tạo các kích thước trung gian như 480, 640, 800, 1080 hoặc 1200 px tùy layout và thư viện ảnh.
- Thử AVIF/WebP lossy chất lượng cao và JPEG fallback; vì ảnh có logo/chữ nhỏ, kiểm tra lem màu và chi tiết. Nếu lossy không đạt, thử WebP/PNG lossless cho vùng cần chính xác.
- `srcset` nên liệt kê chiều rộng thực của từng tệp; `sizes` mô tả 300 CSS px ở mobile và khoảng 520 CSS px ở desktop theo breakpoint thật.
- Ảnh đầu tiên không lazy-load và có thể nhận `fetchpriority="high"` nếu thực sự là LCP. Ảnh phía dưới dùng `loading="lazy"`.
- Khai báo `width`/`height` theo tỷ lệ ảnh để trình duyệt giữ chỗ. Nếu card crop vuông, CSS cần có `aspect-ratio` và object-fit nhất quán.
- So sánh ảnh ở kích thước thực, kiểm tra logo/chữ/màu, dung lượng, candidate được tải, LCP, CLS, lỗi CDN và field data.

### Câu hỏi củng cố

**Câu 1.** Kích thước pixel và kích thước CSS khác nhau như thế nào?

**Gợi ý trả lời:** Kích thước pixel là số pixel trong tệp; kích thước CSS là vùng ảnh hiển thị trong layout. DPR quyết định ảnh có thể cần nhiều pixel hơn kích thước CSS để sắc nét.

**Câu 2.** Khi nào nên dùng PNG thay vì JPEG?

**Gợi ý trả lời:** Khi cần lossless, transparency hoặc giữ cạnh sắc/chữ trong screenshot và đồ họa. Ảnh chụp thường phù hợp với JPEG/WebP/AVIF lossy hơn.

**Câu 3.** `srcset` và `sizes` phối hợp thế nào?

**Gợi ý trả lời:** `srcset` liệt kê các candidate ảnh và kích thước pixel; `sizes` mô tả chiều rộng ảnh trong layout để trình duyệt chọn candidate phù hợp.

**Câu 4.** Vì sao không lazy-load ảnh LCP?

**Gợi ý trả lời:** Lazy loading có thể trì hoãn phát hiện và tải ảnh quan trọng ở đầu trang, làm tăng LCP.

**Câu 5.** Vì sao phải khai báo width và height?

**Gợi ý trả lời:** Trình duyệt biết tỷ lệ ảnh và dành sẵn không gian trước khi tải, giúp hạn chế layout shift.

**Câu 6.** Một ảnh WebP nhỏ hơn JPEG có luôn tốt hơn không?

**Gợi ý trả lời:** Không. Cần xem chất lượng cảm nhận, chi tiết, màu, artifact, tương thích và ngữ cảnh hiển thị. Dung lượng chỉ là một phần của quyết định.

## 20. Nguồn tham khảo

- **Google Search Central – Google Images SEO best practices:** https://developers.google.com/search/docs/appearance/google-images — khả năng khám phá ảnh, HTML image element, responsive images, định dạng hỗ trợ, chất lượng và image sitemap.
- **web.dev – Image performance:** https://web.dev/learn/performance/image-performance — định dạng, nén lossy/lossless, responsive images và tối ưu hiệu năng.
- **web.dev – Serve responsive images:** https://web.dev/articles/serve-responsive-images — cách dùng `srcset`, `sizes` và chọn ảnh theo màn hình.
- **web.dev – Choose the right image format:** https://web.dev/articles/choose-the-right-image-format — chọn định dạng theo ảnh chụp, đồ họa, transparency và animation.
- **MDN – Responsive images:** https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images — `srcset`, `sizes`, `<picture>` và art direction.
- **MDN – `<img>` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Element/img — `src`, `srcset`, `sizes`, `width`, `height`, `loading`, `decoding` và `fetchpriority`.
- **MDN – `<picture>` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Element/picture — chọn nguồn ảnh theo định dạng và điều kiện media.
- **web.dev – Optimize Largest Contentful Paint:** https://web.dev/articles/optimize-lcp — phát hiện sớm và ưu tiên tài nguyên LCP.
- **web.dev – Optimize CLS:** https://web.dev/articles/optimize-cls — dành chỗ trước cho ảnh và giảm layout shift.
- **Google Search Central – Image sitemaps:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/image-sitemaps — bổ sung URL ảnh cho crawler.

Tài liệu Google Search Central giải thích yêu cầu khám phá và lập chỉ mục ảnh; web.dev và MDN cung cấp hướng dẫn kỹ thuật về responsive images, định dạng, nén và hiệu năng. Khả năng hỗ trợ định dạng và hiệu quả nén có thể thay đổi theo trình duyệt, encoder và loại ảnh, vì vậy cần kiểm tra trên tập ảnh thực tế.

## Kết luận

Tối ưu ảnh là bài toán cân bằng giữa kích thước pixel, kích thước hiển thị, định dạng, mức nén và chất lượng cảm nhận. Hãy chọn candidate theo layout và DPR, dùng `srcset`/`sizes` hoặc `<picture>`, chọn JPEG/PNG/WebP/AVIF/SVG theo nội dung, thử lossy/lossless và kiểm tra artifact ở kích thước thật. Khai báo width/height để giữ chỗ, không lazy-load ảnh LCP, lazy-load ảnh dưới viewport khi phù hợp và dùng CDN có cache/format nhất quán. Với SEO, ảnh nội dung cần có HTML `img src`, URL truy cập được, alt và ngữ cảnh liên quan; image sitemap chỉ bổ sung khả năng khám phá. Sau triển khai, đo dung lượng truyền, LCP, CLS, chất lượng hiển thị và dữ liệu tìm kiếm để xác nhận cải thiện.
