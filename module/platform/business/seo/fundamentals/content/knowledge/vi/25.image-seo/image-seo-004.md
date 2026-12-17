# Thiết kế responsive image và chiến lược tải ảnh

Một hình ảnh trên trang web cần hiển thị sắc nét trên điện thoại, máy tính bảng và màn hình desktop mà không tải nhiều byte hơn mức cần thiết. Nếu mọi thiết bị đều tải cùng một ảnh desktop lớn, người dùng mobile phải tải dữ liệu dư thừa. Nếu chỉ phục vụ một ảnh nhỏ, màn hình có mật độ điểm ảnh cao có thể hiển thị ảnh mờ. Ngoài kích thước, thời điểm tải cũng quan trọng: ảnh chính ở đầu trang có thể là phần tử LCP, trong khi ảnh nằm sâu bên dưới thường nên được tải khi người dùng sắp nhìn thấy.

Responsive image giải quyết việc chọn đúng tài nguyên theo kích thước hiển thị, mật độ điểm ảnh và bố cục. Chiến lược tải ảnh quyết định ảnh nào được ưu tiên, ảnh nào tải trì hoãn và ảnh nào cần giải mã bất đồng bộ. Hai phần này cần được thiết kế cùng nhau để cân bằng chất lượng hình ảnh, dung lượng truyền tải, tốc độ hiển thị và khả năng khám phá ảnh của công cụ tìm kiếm.

Bài học này hướng dẫn cách dùng `srcset`, `sizes` và `<picture>`, phân biệt resolution switching với art direction, chọn định dạng ảnh, dùng `loading`, `fetchpriority`, `decoding` và preload, hạn chế CLS, đồng thời kiểm tra hiệu quả trên thiết bị thực.

## 1. Responsive image là gì?

Responsive image là cách cung cấp một hoặc nhiều phiên bản hình ảnh để trình duyệt chọn tài nguyên phù hợp với không gian hiển thị và điều kiện thiết bị. Mục tiêu không chỉ là co giãn ảnh bằng CSS, mà còn tránh tải file có độ phân giải hoặc cách cắt không phù hợp.

### 1.1. Co giãn bằng CSS không đồng nghĩa với responsive image

CSS sau giúp ảnh co theo chiều rộng container:

```css
img {
  max-width: 100%;
  height: auto;
}
```

Quy tắc này ngăn ảnh tràn khỏi vùng chứa và giữ tỷ lệ khung hình. Tuy nhiên, nếu HTML chỉ cung cấp một file rộng 2400 px, điện thoại hiển thị ảnh ở 360 CSS px vẫn có thể phải tải file 2400 px đó. CSS thay đổi kích thước hiển thị, không tự chọn file nguồn nhỏ hơn.

Responsive image dùng `srcset`, `sizes` hoặc `<picture>` để trình duyệt chọn nguồn phù hợp trước khi tải.

### 1.2. Hai bài toán khác nhau

| Bài toán | Câu hỏi | Công cụ HTML thường dùng |
|---|---|---|
| Resolution switching | Cùng một hình ảnh, nên tải bản 480 px, 800 px hay 1600 px? | `srcset` và `sizes` |
| Art direction | Trên mobile có cần một cách crop hoặc bố cục ảnh khác desktop không? | `<picture>` và `<source media>` |

Có thể kết hợp cả hai. Ví dụ, mobile dùng ảnh crop dọc với nhiều mức độ phân giải, còn desktop dùng ảnh ngang với các mức độ phân giải riêng.

### 1.3. Vì sao cần tối ưu theo viewport và mật độ điểm ảnh?

Một ảnh hiển thị rộng 400 CSS px trên màn hình DPR 1 cần khoảng 400 pixel ảnh theo chiều rộng để hiển thị ở độ phân giải gốc. Trên màn hình DPR 2, ảnh rộng khoảng 800 pixel có thể phù hợp hơn để giữ độ sắc nét.

Trình duyệt có thể cân nhắc:

- Chiều rộng slot ảnh trong layout.
- Mật độ điểm ảnh của màn hình (device pixel ratio).
- Các candidate trong `srcset`.
- Giá trị `sizes` do tác giả cung cấp.
- Điều kiện mạng, chế độ tiết kiệm dữ liệu và thuật toán lựa chọn riêng của trình duyệt.

Vì vậy, không nên giả định mọi trình duyệt luôn chọn cùng một file trong mọi điều kiện. Cần cung cấp các candidate hợp lý và mô tả đúng kích thước hiển thị.

## 2. Dùng srcset để cung cấp nhiều phiên bản độ phân giải

`srcset` khai báo danh sách tài nguyên hình ảnh và mô tả đặc điểm của từng tài nguyên. Trình duyệt chọn một candidate phù hợp.

### 2.1. Width descriptor: 480w, 800w, 1200w

Khi các phiên bản ảnh có cùng nội dung và tỷ lệ khung hình nhưng khác chiều rộng, dùng width descriptor:

```html
<img
  src="/images/may-loc-nuoc-800.webp"
  srcset="
    /images/may-loc-nuoc-480.webp 480w,
    /images/may-loc-nuoc-800.webp 800w,
    /images/may-loc-nuoc-1200.webp 1200w,
    /images/may-loc-nuoc-1600.webp 1600w
  "
  sizes="100vw"
  width="1600"
  height="1067"
  alt="Máy lọc nước đặt trong gian bếp"
>
```

`480w` có nghĩa tài nguyên có chiều rộng nội tại 480 pixel. Đây không phải kích thước CSS mà ảnh sẽ được hiển thị.

Khi dùng width descriptor, cần cung cấp `sizes` để trình duyệt ước tính chiều rộng slot ảnh trong layout. Nếu thiếu `sizes`, trình duyệt có thể mặc định giả định slot rộng `100vw`, dẫn đến lựa chọn file lớn hơn cần thiết.

### 2.2. Density descriptor: 1x, 2x, 3x

Với hình ảnh có kích thước hiển thị cố định, ví dụ logo hoặc icon, có thể dùng density descriptor:

```html
<img
  src="/images/logo-1x.png"
  srcset="
    /images/logo-1x.png 1x,
    /images/logo-2x.png 2x,
    /images/logo-3x.png 3x
  "
  width="160"
  height="48"
  alt="Example Việt Nam"
>
```

Ở đây `width` và `height` mô tả kích thước hiển thị mong muốn theo CSS pixel. Candidate 2x có độ phân giải gấp đôi để hiển thị sắc nét trên màn hình mật độ cao.

Không trộn density descriptor (`1x`, `2x`) và width descriptor (`480w`, `800w`) trong cùng một danh sách `srcset`. Hãy chọn cách mô tả phù hợp với bài toán.

### 2.3. Chọn loại descriptor nào?

| Trường hợp | Nên cân nhắc |
|---|---|
| Ảnh nội dung có chiều rộng thay đổi theo layout | Width descriptor (`w`) |
| Logo/icon có kích thước hiển thị cố định | Density descriptor (`x`) |
| Ảnh sản phẩm trong grid nhiều breakpoint | Width descriptor kết hợp `sizes` |
| Ảnh hero có kích thước khác nhau theo viewport | Width descriptor kết hợp `sizes`, hoặc `<picture>` nếu cần crop khác |

## 3. Dùng sizes để mô tả chiều rộng slot ảnh

`srcset` cho trình duyệt biết những file nào có sẵn; `sizes` mô tả ảnh dự kiến chiếm bao nhiêu không gian trong layout ở các điều kiện viewport.

### 3.1. Ví dụ ảnh chiếm toàn chiều rộng mobile và một nửa desktop

```html
<img
  src="/images/product-800.webp"
  srcset="
    /images/product-480.webp 480w,
    /images/product-800.webp 800w,
    /images/product-1200.webp 1200w,
    /images/product-1600.webp 1600w
  "
  sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 33vw"
  width="1600"
  height="1200"
  alt="Máy lọc nước RO A100"
>
```

Ý nghĩa:

- Viewport tối đa 640 px: slot ảnh rộng gần bằng viewport.
- Viewport trên 640 px đến 1024 px: slot ảnh rộng khoảng một nửa viewport.
- Viewport lớn hơn: slot ảnh rộng khoảng một phần ba viewport.

Các giá trị này phải phản ánh CSS layout thật. Nếu container có padding, sidebar hoặc max-width, `sizes` cần mô tả gần đúng slot thực tế chứ không chỉ sao chép breakpoint ví dụ.

### 3.2. sizes không đặt kích thước CSS cho ảnh

`sizes` là gợi ý cho trình duyệt chọn candidate từ `srcset`; nó không thay thế CSS width, grid hoặc flexbox. Kích thước hiển thị vẫn do layout quyết định.

Ví dụ CSS:

```css
.product-card img {
  display: block;
  width: 100%;
  height: auto;
}

.product-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}

@media (max-width: 640px) {
  .product-grid {
    grid-template-columns: 1fr;
  }
}
```

Nếu mobile hiển thị một cột còn desktop ba cột, `sizes` cần phản ánh tỷ lệ slot tương ứng. Một giá trị `sizes="100vw"` cho mọi breakpoint có thể khiến desktop tải file quá lớn.

### 3.3. Hệ quả khi khai báo sizes sai

- Khai báo slot lớn hơn thực tế: trình duyệt có thể tải ảnh lớn hơn cần thiết.
- Khai báo slot nhỏ hơn thực tế: ảnh có thể mờ hoặc bị nội suy trên màn hình mật độ cao.
- Không cập nhật sizes khi đổi grid/breakpoint: lựa chọn ảnh không còn tối ưu.
- Dùng `sizes="100vw"` cho mọi ảnh trong grid: thường làm trình duyệt đánh giá quá cao diện tích mỗi ảnh.

Kiểm tra bằng DevTools ở nhiều viewport và DPR, không chỉ đọc giá trị HTML.

## 4. Dùng picture cho art direction và định dạng ảnh

`<picture>` cho phép cung cấp nhiều nguồn ảnh với điều kiện media hoặc định dạng. Trình duyệt chọn nguồn đầu tiên phù hợp, sau đó dùng phần tử `<img>` làm fallback.

### 4.1. Art direction: crop khác nhau trên mobile và desktop

Có những ảnh cần crop khác nhau để giữ chủ thể trong bố cục. Ví dụ ảnh hero desktop là ảnh ngang có người và không gian nền; mobile dùng crop dọc tập trung vào chủ thể.

```html
<picture>
  <source
    media="(max-width: 600px)"
    srcset="/images/hero-mobile-480.webp 480w, /images/hero-mobile-800.webp 800w"
    sizes="100vw"
  >
  <img
    src="/images/hero-desktop-1200.webp"
    srcset="
      /images/hero-desktop-800.webp 800w,
      /images/hero-desktop-1200.webp 1200w,
      /images/hero-desktop-1800.webp 1800w
    "
    sizes="100vw"
    width="1800"
    height="700"
    alt="Gia đình sử dụng máy lọc nước trong căn bếp"
  >
</picture>
```

Trong ví dụ, mobile và desktop có thể dùng ảnh crop khác nhau. Hãy bảo đảm `width`/`height` và CSS layout giữ được tỷ lệ phù hợp; nếu hai crop có tỷ lệ khác nhau, có thể cần khai báo tỷ lệ qua CSS hoặc thiết kế container phù hợp để tránh layout shift.

### 4.2. Chọn định dạng theo khả năng trình duyệt

`<picture>` cũng có thể cung cấp AVIF, WebP và fallback JPEG/PNG:

```html
<picture>
  <source
    type="image/avif"
    srcset="/images/may-loc-nuoc-800.avif 800w, /images/may-loc-nuoc-1400.avif 1400w"
    sizes="(max-width: 700px) 100vw, 50vw"
  >
  <source
    type="image/webp"
    srcset="/images/may-loc-nuoc-800.webp 800w, /images/may-loc-nuoc-1400.webp 1400w"
    sizes="(max-width: 700px) 100vw, 50vw"
  >
  <img
    src="/images/may-loc-nuoc-800.jpg"
    srcset="/images/may-loc-nuoc-800.jpg 800w, /images/may-loc-nuoc-1400.jpg 1400w"
    sizes="(max-width: 700px) 100vw, 50vw"
    width="1400"
    height="933"
    alt="Máy lọc nước RO A100"
  >
</picture>
```

Trình duyệt chọn source có định dạng hỗ trợ. Phần tử `<img>` cung cấp fallback và các thuộc tính như `alt`, `width`, `height`.

### 4.3. Không tạo quá nhiều biến thể không cần thiết

Mỗi candidate và định dạng làm tăng số file cần tạo, lưu trữ, cache và kiểm thử. Hãy chọn một tập kích thước đủ bao phủ các slot chính thay vì tạo hàng chục bản có chênh lệch rất nhỏ.

Ví dụ, một tập 480, 800, 1200 và 1600 px có thể đủ cho nhiều layout, nhưng cần đo theo kích thước thực tế của website. Ảnh hero, ảnh sản phẩm và thumbnail có thể cần bộ candidate khác nhau.

### 4.4. Khi nào dùng CSS background và image-set?

Ảnh mang nội dung nên thường dùng `<img>` hoặc `<picture>` vì có thể có `alt`, kích thước nội tại và tham gia luồng khám phá ảnh. CSS background phù hợp hơn với ảnh trang trí hoặc lớp nền.

Ví dụ ảnh trang trí:

```css
.promo-banner {
  background-image: image-set(
    url("/images/pattern-1x.webp") 1x,
    url("/images/pattern-2x.webp") 2x
  );
}
```

Nếu ảnh nền chứa thông tin quan trọng, người dùng cần biết nội dung đó qua văn bản tương đương và cần cân nhắc dùng `<img>` thay vì background. `image-set()` không thay thế toàn bộ chức năng của `srcset`, `sizes` và `<picture>`.

## 5. Chọn định dạng và chất lượng ảnh

Responsive image quyết định file nào được tải; định dạng và chất lượng quyết định file đó nặng bao nhiêu và trông ra sao.

### 5.1. Các định dạng phổ biến

| Định dạng | Phù hợp với | Lưu ý |
|---|---|---|
| JPEG | Ảnh chụp, ảnh có nhiều màu | Hỗ trợ rộng; không có transparency |
| PNG | Hình có vùng trong suốt, đồ họa cần nén lossless | Có thể nặng với ảnh chụp |
| WebP | Ảnh chụp, đồ họa, transparency | Nén tốt; hỗ trợ rộng trên trình duyệt hiện đại |
| AVIF | Ảnh chụp và đồ họa cần dung lượng thấp | Có thể giảm dung lượng tốt; cần fallback theo hỗ trợ trình duyệt và pipeline |
| SVG | Logo, icon và đồ họa vector | Co giãn sắc nét; cần tối ưu markup và bảo đảm an toàn nguồn |

Không có định dạng thắng trong mọi trường hợp. Hãy so sánh chất lượng thị giác và dung lượng trên chính loại ảnh của website.

### 5.2. Chọn chất lượng nén hợp lý

Với định dạng lossy, tăng mức nén có thể giảm byte nhưng làm xuất hiện artifact, mất chi tiết hoặc banding. Kiểm tra ở kích thước hiển thị thực, đặc biệt với:

- Ảnh sản phẩm có chữ, nhãn hoặc chi tiết nhỏ.
- Ảnh có gradient và vùng màu phẳng.
- Ảnh chân dung và tông da.
- Ảnh hero lớn, dễ nhận thấy lỗi nén.

Không chỉ đánh giá thumbnail nhỏ. Hãy xem ảnh ở kích thước lớn và trên màn hình có mật độ điểm ảnh cao.

### 5.3. Cắt ảnh theo mục đích hiển thị

Không nên dùng cùng một crop cho mọi vị trí nếu chủ thể bị mất hoặc không cân đối. Có thể tạo:

- Crop ngang cho hero desktop.
- Crop dọc cho mobile.
- Ảnh vuông cho thẻ sản phẩm.
- Thumbnail nhỏ cho danh sách và ảnh lớn cho trang chi tiết.

Art direction cần giữ cùng ý nghĩa nội dung. Nếu crop mobile loại bỏ thông tin quan trọng, cần điều chỉnh ảnh hoặc bổ sung nội dung thay thế.

### 5.4. Không phóng to file nhỏ

Nếu slot rộng 900 CSS px và màn hình DPR 2, ảnh 400 px sẽ phải nội suy nhiều, khiến ảnh mờ. Cần có candidate đủ lớn cho các slot quan trọng, nhưng cũng không cần tải ảnh 4000 px cho một thumbnail 200 px.

## 6. Chiến lược tải ảnh: eager, lazy và ưu tiên

Không phải mọi ảnh trên trang đều nên tải cùng lúc. Chiến lược tải cần dựa trên vị trí ảnh, vai trò nội dung và tác động đến lần hiển thị đầu tiên.

### 6.1. Tải eager cho ảnh cần thiết ngay

Ảnh hero hoặc ảnh chính nhìn thấy ngay khi trang mở thường cần được phát hiện và tải sớm. Có thể dùng mặc định eager hoặc khai báo rõ:

```html
<img
  src="/images/hero-1200.webp"
  srcset="/images/hero-800.webp 800w, /images/hero-1200.webp 1200w"
  sizes="100vw"
  width="1200"
  height="600"
  fetchpriority="high"
  loading="eager"
  alt="Không gian bếp với máy lọc nước"
>
```

`loading="eager"` yêu cầu trình duyệt tải ảnh ngay khi xử lý tài nguyên. Đây cũng là hành vi mặc định khi không khai báo `loading`.

### 6.2. Lazy loading cho ảnh nằm ngoài màn hình đầu

Ảnh nằm sâu bên dưới có thể dùng native lazy loading:

```html
<img
  src="/images/loi-loc-800.webp"
  srcset="/images/loi-loc-480.webp 480w, /images/loi-loc-800.webp 800w"
  sizes="(max-width: 640px) 100vw, 50vw"
  width="800"
  height="600"
  loading="lazy"
  decoding="async"
  alt="Bộ lõi lọc thay thế cho máy lọc nước"
>
```

`loading="lazy"` cho phép trình duyệt trì hoãn tải đến khi ảnh gần vùng nhìn thấy. Trình duyệt quyết định khoảng cách tải trước dựa trên cơ chế riêng; không nên giả định ảnh chỉ bắt đầu tải đúng lúc chạm vào viewport.

### 6.3. Không lazy-load ảnh LCP hoặc ảnh hero quan trọng

Nếu ảnh chính là phần tử LCP, gắn `loading="lazy"` có thể khiến trình duyệt trì hoãn phát hiện hoặc tải ảnh, làm LCP xấu đi. Không lazy-load ảnh nằm trong viewport ban đầu hoặc ảnh được biết là cần hiển thị sớm.

Nguyên tắc thực hành:

- Ảnh hero/LCP: tải eager, cân nhắc `fetchpriority="high"`.
- Ảnh nội dung gần viewport: thường để trình duyệt tải theo mặc định, đánh giá theo layout.
- Ảnh nằm sâu dưới trang: có thể dùng `loading="lazy"`.
- Thumbnail không quan trọng: có thể lazy-load nếu không ảnh hưởng nội dung ban đầu.

Không gắn `loading="lazy"` cho mọi `<img>` chỉ bằng một selector toàn cục.

### 6.4. fetchpriority là gợi ý ưu tiên tải

`fetchpriority` cho trình duyệt biết mức độ ưu tiên tương đối của tài nguyên:

- `high`: ưu tiên cao.
- `low`: ưu tiên thấp.
- `auto`: để trình duyệt tự quyết định.

Ví dụ, ảnh hero LCP có thể dùng `fetchpriority="high"`. Chỉ nên ưu tiên cao cho một số ít tài nguyên thực sự quan trọng. Nếu đặt high cho mọi ảnh, trình duyệt mất khả năng phân biệt tài nguyên ưu tiên và các tài nguyên quan trọng khác như CSS hoặc font có thể bị cạnh tranh băng thông.

`fetchpriority` là hint, không phải cam kết tuyệt đối về thứ tự tải. Cần đo Network waterfall và LCP sau khi thay đổi.

### 6.5. decoding="async" và giải mã ảnh

`decoding` gợi ý cách trình duyệt giải mã ảnh:

- `async`: cho phép giải mã bất đồng bộ để giảm khả năng chặn việc trình bày nội dung khác.
- `sync`: yêu cầu giải mã đồng bộ theo ngữ cảnh trình duyệt hỗ trợ.
- `auto`: để trình duyệt quyết định.

Ví dụ:

```html
<img
  src="/images/bai-viet-800.webp"
  width="800"
  height="533"
  loading="lazy"
  decoding="async"
  alt="Nhân viên thay lõi lọc nước"
>
```

`decoding="async"` không thay thế lazy loading và không làm file nhỏ hơn. Nó là gợi ý về thời điểm giải mã. Không nên áp dụng một giá trị máy móc cho mọi ảnh mà không kiểm tra cách trình duyệt hiển thị.

## 7. Preload ảnh quan trọng đúng cách

Preload báo cho trình duyệt phát hiện và tải sớm một tài nguyên quan trọng mà có thể được phát hiện muộn trong quá trình xử lý trang.

### 7.1. Khi nào nên preload?

Preload có thể hữu ích nếu ảnh LCP:

- Được khai báo trong CSS background.
- Chỉ được phát hiện sau khi JavaScript chạy.
- Nằm sâu trong cấu trúc hoặc phát hiện muộn qua stylesheet.
- Là tài nguyên quan trọng nhưng trình duyệt không phát hiện sớm từ HTML.

Nếu ảnh đã có trong HTML ban đầu dưới dạng `<img src>` hoặc `<picture>` dễ phát hiện, trình duyệt thường có thể tìm thấy nó sớm mà không cần preload riêng. Preload thừa có thể tạo request không cần thiết hoặc tải hai biến thể khác nhau.

### 7.2. Preload responsive image

Với ảnh dùng `srcset` và `sizes`, preload có thể khai báo `imagesrcset` và `imagesizes` để trình duyệt chọn candidate phù hợp:

```html
<link
  rel="preload"
  as="image"
  href="/images/hero-1200.webp"
  imagesrcset="/images/hero-800.webp 800w, /images/hero-1200.webp 1200w, /images/hero-1800.webp 1800w"
  imagesizes="100vw"
  fetchpriority="high"
>
```

Thông tin preload cần khớp với `srcset` và `sizes` của ảnh trong HTML. Nếu không khớp, trình duyệt có thể tải trước một file rồi tiếp tục tải file khác khi gặp `<img>`.

### 7.3. Tránh preload mọi ảnh

Preload nhiều ảnh có thể cạnh tranh với CSS, font, JavaScript và các tài nguyên quan trọng khác. Chỉ preload ảnh thật sự quan trọng cho lần hiển thị đầu, thường là ảnh LCP hoặc ảnh hero cần thiết.

### 7.4. Cẩn trọng khi preload ảnh trong picture

Với `<picture>` có nhiều source theo media hoặc format, preload phải tương thích với nguồn mà trình duyệt sẽ chọn. Nếu preload JPEG nhưng `<picture>` sau đó chọn AVIF, có thể xảy ra tải trùng. Chỉ thêm preload khi đã xác minh request được tái sử dụng và không tạo tải dư.

## 8. Bảo đảm kích thước ảnh không gây CLS

CLS (Cumulative Layout Shift) có thể tăng khi ảnh chưa tải và trình duyệt chưa biết nó chiếm bao nhiêu không gian. Khi ảnh xuất hiện, nội dung phía dưới bị đẩy xuống.

### 8.1. Khai báo width và height

```html
<img
  src="/images/product-800.webp"
  width="800"
  height="600"
  alt="Máy lọc nước RO A100"
>
```

`width` và `height` cho phép trình duyệt xác định tỷ lệ khung hình trước khi ảnh tải xong và dành sẵn không gian phù hợp. CSS có thể thay đổi chiều rộng hiển thị nhưng vẫn giữ tỷ lệ.

### 8.2. Dùng aspect-ratio khi cần kiểm soát container

```css
.product-image {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: contain;
  display: block;
}

.hero-image {
  width: 100%;
  aspect-ratio: 16 / 7;
  object-fit: cover;
  display: block;
}
```

`object-fit: contain` giữ toàn bộ ảnh trong khung, có thể tạo khoảng trống. `object-fit: cover` lấp đầy khung nhưng có thể crop nội dung. Chọn theo mục tiêu ảnh và không làm mất thông tin quan trọng.

### 8.3. Các nguồn gây layout shift khác

- Không khai báo kích thước hoặc tỷ lệ ảnh.
- Candidate responsive có tỷ lệ khung hình khác nhau nhưng container không thích ứng.
- Quảng cáo hoặc widget chèn ảnh sau khi trang đã hiển thị.
- Lazy-loaded image không có không gian dự phòng.
- Font hoặc nội dung động làm thay đổi kích thước container chứa ảnh.

Hãy kiểm tra CLS bằng Lighthouse, DevTools và dữ liệu người dùng thực tế nếu có. Ảnh không phải nguồn duy nhất gây dịch chuyển bố cục.

## 9. Responsive image và khả năng khám phá ảnh trong SEO

Ảnh quan trọng cần có cách khai báo để trình duyệt và crawler nhận diện được tài nguyên, đồng thời có ngữ cảnh nội dung phù hợp.

### 9.1. Dùng img cho ảnh nội dung

Ảnh có ý nghĩa với bài viết, sản phẩm hoặc hướng dẫn nên dùng `<img>` hoặc `<picture>` với `src`/`srcset` rõ ràng. CSS background phù hợp với ảnh trang trí và không cung cấp thuộc tính `alt`.

### 9.2. Đừng chỉ đặt URL trong data-src

Một mẫu cũ có thể đặt URL trong `data-src` và đợi JavaScript thay vào `src`:

```html
<img data-src="/images/product.jpg" alt="Máy lọc nước">
```

Nếu JavaScript không chạy hoặc nội dung không được render đúng, ảnh có thể không tải và crawler khó khám phá URL. Ưu tiên native lazy loading với `src`/`srcset` thật trong HTML:

```html
<img
  src="/images/product-800.webp"
  srcset="/images/product-480.webp 480w, /images/product-800.webp 800w"
  sizes="(max-width: 640px) 100vw, 50vw"
  loading="lazy"
  width="800"
  height="600"
  alt="Máy lọc nước RO A100"
>
```

Nếu dùng Intersection Observer cho hệ thống tùy chỉnh, bảo đảm ảnh được tải khi tiến gần viewport mà không cần click hoặc cuộn qua một chuỗi thao tác không thể tái hiện; URL ảnh phải xuất hiện trong DOM render và có thể truy cập.

### 9.3. Không lazy-load ảnh cần thiết cho lần hiển thị đầu

Ảnh chính đầu trang có thể là LCP và cũng là ảnh quan trọng để người dùng hiểu nội dung. Hãy để ảnh này được phát hiện sớm, không trì hoãn bằng lazy loading.

### 9.4. Cung cấp ngữ cảnh và văn bản thay thế

`alt` cần mô tả mục đích hoặc thông tin ảnh trong ngữ cảnh trang. Ảnh trang trí có thể dùng `alt=""`; ảnh sản phẩm nên mô tả sản phẩm và đặc điểm cần thiết. Không nhồi từ khóa hoặc lặp toàn bộ tiêu đề trang vào mọi ảnh.

Tên file, caption và văn bản xung quanh có thể giúp làm rõ ngữ cảnh, nhưng không thay thế nội dung ảnh và `alt` phù hợp.

### 9.5. Image sitemap khi cần

Với website có nhiều ảnh, ảnh được tải qua JavaScript hoặc khó khám phá qua liên kết thông thường, image sitemap có thể bổ sung đường dẫn đến tài nguyên. Sitemap không thay thế việc khai báo ảnh đúng trong HTML và không bảo đảm ảnh được index.

## 10. Tích hợp CDN và pipeline xử lý ảnh

Website có nhiều ảnh thường cần pipeline tự động để tạo kích thước, crop và định dạng phù hợp.

### 10.1. Tạo candidate từ ảnh gốc

Một pipeline có thể:

1. Nhận ảnh gốc và xác minh định dạng/kích thước.
2. Tạo các chiều rộng chuẩn cho slot mobile, tablet và desktop.
3. Tạo crop riêng khi art direction cần thiết.
4. Xuất AVIF/WebP và fallback JPEG/PNG phù hợp.
5. Tạo thumbnail cho grid và ảnh lớn cho trang chi tiết.
6. Gắn metadata và tên file có thể quản lý.
7. Lưu trữ và phân phối qua CDN.

### 10.2. URL biến thể và cache

CDN có thể tạo ảnh theo tham số như width, height, crop, quality hoặc format. Hãy bảo đảm:

- Các URL biến thể có quy tắc ổn định.
- Cache key bao gồm những tham số làm thay đổi nội dung ảnh.
- Không tạo vô hạn biến thể do giá trị width tùy ý.
- Ảnh không bị thay đổi nội dung tại cùng URL nếu cache dài hạn mà không có invalidation.
- URL trong HTML và sitemap có thể truy cập ổn định.

Với asset có version/hash trong URL, có thể dùng cache dài hạn. Khi nội dung ảnh đổi, tạo URL mới hoặc cơ chế invalidation phù hợp.

### 10.3. Tối ưu chất lượng và hiệu năng ở pipeline

Không nên chuyển mọi ảnh sang một định dạng hoặc quality cố định. Ảnh sản phẩm có chữ nhỏ cần giữ chi tiết; ảnh nền có thể chấp nhận nén mạnh hơn. Hãy có profile theo loại ảnh và kiểm tra bằng mắt.

### 10.4. Tránh tạo file quá lớn hoặc quá nhỏ

- Không tạo ảnh 4000 px cho thumbnail 160 px nếu không có mục đích.
- Không dùng một file 320 px cho hero rộng 1400 px.
- Không tạo hàng chục candidate chênh nhau vài pixel.
- Không để CDN crop mất chủ thể hoặc nội dung quan trọng.
- Không thay đổi tỷ lệ giữa candidate mà không kiểm soát layout.

## 11. Quy trình audit responsive image và loading strategy

1. **Kiểm kê ảnh quan trọng:** hero/LCP, ảnh sản phẩm, ảnh bài viết, thumbnail và ảnh trang trí.
2. **Đo slot hiển thị:** ghi nhận chiều rộng ảnh ở các breakpoint và loại thiết bị.
3. **Kiểm tra candidate:** xem `srcset` có đủ kích thước và đúng descriptor không.
4. **Kiểm tra sizes:** so sánh `sizes` với CSS layout thực tế.
5. **Kiểm tra art direction:** xác minh crop mobile/desktop giữ đúng chủ thể.
6. **Kiểm tra format:** đánh giá AVIF/WebP/fallback và chất lượng thị giác.
7. **Kiểm tra loading:** ảnh LCP có được tải sớm; ảnh dưới màn hình có lazy load phù hợp không.
8. **Kiểm tra priority:** chỉ dùng `fetchpriority="high"` cho tài nguyên thực sự quan trọng.
9. **Kiểm tra preload:** chỉ preload khi giúp phát hiện ảnh sớm và không gây tải trùng.
10. **Kiểm tra layout:** xác nhận width/height, aspect ratio và CLS.
11. **Kiểm tra SEO:** URL ảnh, alt, nội dung xung quanh, khả năng crawl và image sitemap nếu cần.
12. **Đo trước/sau:** dung lượng truyền, LCP, CLS, request waterfall và trải nghiệm trên thiết bị thực.

```mermaid
flowchart TD
    A[Kiểm kê ảnh và vị trí hiển thị] --> B[Đo slot theo breakpoint]
    B --> C{Cùng nội dung hay cần crop khác?}
    C -- Cùng nội dung --> D[srcset và sizes]
    C -- Crop khác --> E[picture và source media]
    D --> F[Chọn format và candidate]
    E --> F
    F --> G{Ảnh quan trọng cho LCP?}
    G -- Có --> H[Eager và cân nhắc fetchpriority high]
    G -- Không --> I[Lazy load nếu nằm dưới viewport]
    H --> J[Đặt kích thước và aspect ratio]
    I --> J
    J --> K[Kiểm tra crawl, Network, LCP và CLS]
    K --> L[Điều chỉnh và đo lại]
```

## 12. Ví dụ thực hành: trang danh mục sản phẩm

Một trang danh mục máy lọc nước có hero ảnh rộng ở đầu trang và lưới sản phẩm bên dưới. Desktop hiển thị ba cột sản phẩm; mobile hiển thị một cột. Hero là ảnh LCP; ảnh sản phẩm thứ 6 trở đi nằm ngoài viewport ban đầu.

### 12.1. Chiến lược cho hero

- Cung cấp các candidate desktop và mobile nếu cần crop khác nhau.
- Dùng `<picture>` cho art direction.
- Khai báo `width` và `height` hoặc tỷ lệ tương ứng.
- Không dùng `loading="lazy"` cho hero.
- Cân nhắc `fetchpriority="high"` nếu hero thực sự là LCP.
- Chỉ preload nếu ảnh được phát hiện muộn và preload khớp với candidate thực tế.

### 12.2. Chiến lược cho ảnh sản phẩm

Ảnh sản phẩm trong grid dùng cùng nội dung nhưng có kích thước khác nhau theo viewport. Ví dụ:

```html
<div class="product-grid">
  <article class="product-card">
    <a href="/san-pham/a100/">
      <img
        src="/images/a100-800.webp"
        srcset="
          /images/a100-320.webp 320w,
          /images/a100-480.webp 480w,
          /images/a100-800.webp 800w
        "
        sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 33vw"
        width="800"
        height="600"
        loading="lazy"
        decoding="async"
        alt="Máy lọc nước RO A100"
      >
      <h2>Máy lọc nước RO A100</h2>
    </a>
  </article>
</div>
```

Ví dụ dùng lazy loading cho ảnh card ở ngoài viewport. Với những card đầu tiên xuất hiện ngay trong viewport, hãy kiểm tra có nên để tải mặc định thay vì lazy hay không.

### 12.3. Kiểm tra kết quả

| Hạng mục | Kỳ vọng |
|---|---|
| Mobile | Tải candidate vừa với slot một cột và DPR thiết bị |
| Desktop | Tải candidate phù hợp slot một phần ba chiều rộng |
| Hero | Được phát hiện sớm, không bị lazy load |
| Ảnh card dưới màn hình | Có thể lazy load để giảm tải ban đầu |
| CLS | Không dịch chuyển bố cục khi ảnh xuất hiện |
| SEO | Ảnh nội dung có `src`/`srcset`, alt và URL truy cập được |
| Chất lượng | Không mờ trên màn hình DPR cao và không nén quá mức |

### 12.4. Dữ liệu cần ghi nhận trước và sau

- URL và loại trang được kiểm tra.
- Thiết bị, viewport và DPR.
- File ảnh được chọn trong Network.
- Kích thước truyền tải và kích thước nội tại.
- Thời gian phát hiện request và thời gian tải.
- LCP element và LCP value.
- CLS do ảnh gây ra nếu có.
- Chất lượng thị giác ở kích thước hiển thị thực.

## 13. Những lỗi thường gặp

- **Chỉ dùng CSS để co ảnh:** file nguồn lớn vẫn được tải trên mobile.
- **srcset không có sizes:** trình duyệt có thể giả định slot rộng toàn viewport.
- **sizes không khớp layout:** tải file quá lớn hoặc quá nhỏ.
- **Trộn `w` và `x` descriptor:** danh sách srcset không hợp lệ theo quy tắc lựa chọn.
- **Dùng density descriptor cho grid co giãn:** không mô tả đúng slot thay đổi theo viewport.
- **Crop mobile làm mất chủ thể:** không kiểm tra art direction trên màn hình nhỏ.
- **Chỉ xuất một định dạng mới:** bỏ qua fallback cho trình duyệt hoặc pipeline chưa hỗ trợ.
- **Tạo quá nhiều candidate:** tăng chi phí lưu trữ và quản lý mà ít lợi ích.
- **Lazy load ảnh hero/LCP:** làm chậm lần hiển thị đầu.
- **Lazy load tất cả ảnh:** trì hoãn cả ảnh đang nhìn thấy.
- **fetchpriority high cho mọi ảnh:** làm mất khả năng phân biệt tài nguyên quan trọng.
- **Preload không khớp srcset/sizes:** tải trước một file rồi tải thêm file khác.
- **Preload quá nhiều:** cạnh tranh băng thông với CSS, font và tài nguyên quan trọng.
- **Thiếu width/height:** ảnh tải xong làm nội dung phía dưới dịch chuyển.
- **Dùng background cho ảnh nội dung:** thiếu alt và khó thể hiện ngữ nghĩa.
- **Chỉ đặt URL trong data-src:** ảnh có thể phụ thuộc JavaScript để được phát hiện/tải.
- **Ảnh CDN cache sai biến thể:** tham số width/format/crop không được đưa vào cache key.
- **Nén quá mạnh:** ảnh sản phẩm hoặc ảnh hero mất chi tiết.
- **Không đo trên DPR/viewport khác nhau:** bỏ sót ảnh mờ hoặc tải dư.

## 14. Checklist responsive image và chiến lược tải ảnh

### Nguồn và kích thước

- [ ] Đã xác định slot ảnh ở các breakpoint chính.
- [ ] Có candidate phù hợp cho mobile, tablet và desktop.
- [ ] `srcset` dùng descriptor đúng (`w` hoặc `x`).
- [ ] `sizes` phản ánh chiều rộng slot thực tế khi dùng `w` descriptor.
- [ ] Ảnh không bị phóng to từ file quá nhỏ hoặc tải file quá lớn không cần thiết.
- [ ] Crop và tỷ lệ ảnh phù hợp với từng bố cục.

### Định dạng và chất lượng

- [ ] Đã đánh giá AVIF/WebP và fallback phù hợp.
- [ ] Chất lượng nén được kiểm tra bằng mắt ở kích thước thực.
- [ ] Ảnh sản phẩm, chữ và chi tiết nhỏ không bị mất nét.
- [ ] Pipeline không tạo quá nhiều biến thể không cần thiết.

### Loading và hiển thị

- [ ] Ảnh LCP/hero được phát hiện và tải sớm.
- [ ] Không lazy-load ảnh cần thiết trong viewport ban đầu.
- [ ] Ảnh dưới màn hình dùng lazy loading khi phù hợp.
- [ ] `fetchpriority="high"` chỉ dành cho ít tài nguyên thật sự quan trọng.
- [ ] Preload chỉ dùng khi cần và khớp `srcset`/`sizes`.
- [ ] `decoding` được dùng như hint phù hợp, không nhầm với lazy loading.
- [ ] Ảnh có `width`/`height` hoặc aspect ratio để giữ chỗ.
- [ ] Không có CLS đáng kể do ảnh.

### SEO và kiểm thử

- [ ] Ảnh nội dung dùng `<img>` hoặc `<picture>` với URL thật trong `src`/`srcset`.
- [ ] Không phụ thuộc riêng vào click hoặc `data-src` để crawler mới tìm thấy ảnh.
- [ ] `alt` mô tả đúng mục đích và ngữ cảnh, không nhồi từ khóa.
- [ ] URL ảnh truy cập được và không bị chặn ngoài ý muốn.
- [ ] Đã kiểm tra candidate được chọn trong DevTools Network ở nhiều viewport/DPR.
- [ ] Đã đo byte truyền, LCP và CLS trước/sau.
- [ ] Đã thử trên thiết bị mobile thực tế.
- [ ] Image sitemap được cân nhắc khi ảnh khó khám phá bằng crawl thông thường.

## Kết luận

Responsive image giúp trình duyệt chọn đúng phiên bản ảnh theo slot, viewport và mật độ điểm ảnh; `srcset` và `sizes` phù hợp với việc đổi độ phân giải, còn `<picture>` hỗ trợ crop khác nhau và fallback định dạng. Chiến lược tải cần ưu tiên ảnh LCP/hero, lazy-load ảnh nằm sâu bên dưới, dùng `fetchpriority` và preload có chọn lọc, đồng thời khai báo kích thước để tránh CLS. Hãy giữ URL ảnh có thể khám phá trong HTML, dùng `<img>`/`<picture>` cho ảnh nội dung và kiểm tra candidate thực tế qua Network trên nhiều thiết bị. Đo dung lượng truyền, chất lượng thị giác, LCP và CLS cùng nhau để cân bằng hiệu suất, trải nghiệm và SEO hình ảnh.
