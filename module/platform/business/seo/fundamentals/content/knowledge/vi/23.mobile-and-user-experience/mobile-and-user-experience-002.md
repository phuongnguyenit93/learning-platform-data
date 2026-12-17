# Kiểm tra viewport và responsive design trên nhiều kích thước màn hình

Một website có thể được mở trên điện thoại nhỏ, điện thoại màn hình lớn, máy tính bảng, laptop, màn hình desktop hoặc cửa sổ trình duyệt đã thu hẹp. Cùng một trang phải giữ được nội dung, chức năng và khả năng đọc trong những không gian hiển thị rất khác nhau. Nếu thiết kế chỉ phù hợp với một vài kích thước thiết bị quen thuộc, người dùng có thể phải phóng to, cuộn ngang, bấm nhầm hoặc không nhìn thấy nội dung quan trọng.

Viewport là vùng hiển thị mà trình duyệt dùng để trình bày trang. Trên thiết bị di động, cấu hình viewport ảnh hưởng cách trình duyệt tính toán chiều rộng CSS và áp dụng layout. Responsive design sử dụng các kỹ thuật như layout linh hoạt, media queries, container queries, hình ảnh thích ứng và kiểu chữ co giãn để nội dung tự điều chỉnh theo không gian thực tế. Mục tiêu là tạo một trang dễ đọc và dễ thao tác ở mọi kích thước, thay vì chỉ thu nhỏ giao diện desktop.

Trong SEO, kiểm tra responsive còn giúp bảo đảm phiên bản mobile có đầy đủ nội dung chính, metadata, liên kết và tài nguyên cần thiết. Google dùng phiên bản mobile của nội dung để lập chỉ mục và xếp hạng theo mobile-first indexing. Một trang desktop đầy đủ nhưng phiên bản mobile bị ẩn nội dung, thiếu liên kết hoặc bị chặn tài nguyên có thể làm công cụ tìm kiếm hiểu trang không đầy đủ.

Sau bài học, người học có thể:

- Giải thích viewport, CSS pixel, device pixel và device pixel ratio.
- Cấu hình thẻ viewport đúng cho thiết bị di động.
- Phân biệt responsive design, adaptive design, dynamic serving và URL riêng cho mobile.
- Thiết kế mobile-first bằng layout linh hoạt, media queries và container queries.
- Chọn breakpoint dựa trên nội dung và không gian thực tế.
- Tạo hình ảnh, typography, bảng và thành phần giao diện thích ứng.
- Kiểm tra orientation, zoom, text scaling, safe area và kích thước cửa sổ.
- Đánh giá khả năng đọc, thao tác chạm và reflow theo WCAG.
- Kiểm tra tính tương đương nội dung mobile/desktop phục vụ mobile-first indexing.
- Xây ma trận kiểm thử responsive trên nhiều kích thước và thiết bị.
- Chẩn đoán lỗi layout, overflow, nội dung bị cắt và chức năng không hoạt động.

## 1. Hiểu viewport và vùng hiển thị của trình duyệt

Viewport là vùng mà nội dung trang web được hiển thị. Khi thiết kế responsive, cần phân biệt kích thước màn hình vật lý với chiều rộng viewport theo CSS pixel. Hai giá trị này không nhất thiết bằng nhau.

### Layout viewport và visual viewport

Trên trình duyệt hiện đại, có thể gặp hai khái niệm:

- **Layout viewport:** vùng tham chiếu mà trình duyệt dùng để tính layout CSS của trang.
- **Visual viewport:** phần nội dung thực sự đang nhìn thấy sau khi tính đến zoom hoặc bàn phím ảo trên một số thiết bị.

Khi người dùng phóng to, visual viewport có thể nhỏ hơn layout viewport. Khi bàn phím ảo xuất hiện, vùng nhìn thấy theo chiều dọc có thể giảm. Các thành phần cố định ở cạnh màn hình, modal hoặc thanh hành động cần được kiểm tra trong các trạng thái này.

### CSS pixel và device pixel

CSS pixel là đơn vị logic mà CSS dùng để xác định kích thước. Device pixel là pixel vật lý của màn hình. Trên màn hình mật độ điểm ảnh cao, một CSS pixel có thể tương ứng với nhiều device pixel.

Ví dụ, nếu `devicePixelRatio` bằng 2 thì một vùng rộng 390 CSS px có thể được hiển thị trên khoảng 780 device pixel theo chiều ngang. Điều này không có nghĩa layout CSS phải rộng 780 px.

```javascript
console.log(window.innerWidth);       // chiều rộng layout viewport theo CSS px
console.log(window.devicePixelRatio); // tỷ lệ device pixel trên CSS pixel
```

Không dùng độ phân giải vật lý của điện thoại để viết breakpoint CSS. Hãy kiểm tra chiều rộng viewport theo CSS pixel mà trình duyệt thực sự cung cấp.

### Vì sao cùng một điện thoại có thể có viewport khác nhau?

Chiều rộng vùng hiển thị có thể thay đổi bởi:

- Thanh công cụ trình duyệt và chế độ hiển thị toàn màn hình.
- Thanh bên, panel công cụ hoặc cửa sổ trình duyệt thu hẹp.
- Chia đôi màn hình trên tablet.
- Zoom trình duyệt và cỡ chữ do người dùng thiết lập.
- Orientation dọc hoặc ngang.
- Thanh địa chỉ và bàn phím ảo trên mobile.

Vì vậy, responsive design cần dựa trên không gian hiện có, không dựa vào tên thiết bị hoặc một kích thước màn hình cố định.

### Viewport meta tag cho mobile

Trang HTML cần khai báo viewport để trình duyệt di động sử dụng chiều rộng thiết bị làm chiều rộng layout viewport phù hợp.

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

Ý nghĩa:

- `width=device-width`: đặt chiều rộng layout viewport theo chiều rộng thiết bị tính bằng CSS pixel.
- `initial-scale=1`: bắt đầu ở mức zoom 1:1.

Nếu thiếu thẻ này, một số trình duyệt di động có thể dùng layout viewport rộng kiểu desktop rồi thu nhỏ toàn trang, khiến chữ và thành phần giao diện rất nhỏ.

### Không khóa khả năng zoom

Tránh cấu hình như:

```html
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
```

Việc ngăn người dùng phóng to có thể gây khó khăn cho người có thị lực yếu hoặc cần tăng kích thước nội dung. Hãy để trình duyệt hỗ trợ zoom và kiểm tra giao diện khi người dùng tăng mức phóng đại.

## 2. Phân biệt các cách triển khai website mobile

Có nhiều cách phục vụ nội dung cho thiết bị khác nhau. Cần hiểu khác biệt vì mỗi cách có yêu cầu riêng về URL, cache, nội dung và SEO.

| Phương pháp | HTML và URL | Cách thay đổi giao diện | Điểm cần quản lý |
|---|---|---|---|
| Responsive design | Cùng URL, thường cùng HTML | CSS thích ứng với viewport và khả năng thiết bị | Layout, breakpoint, nội dung và tài nguyên responsive. |
| Adaptive design | Có thể cùng URL và HTML, nhưng chọn các layout/biến thể định trước | Chuyển giữa các cấu hình layout theo điều kiện | Số lượng biến thể và hành vi ở kích thước trung gian. |
| Dynamic serving | Cùng URL nhưng máy chủ có thể trả HTML khác nhau | Nhận diện user-agent và phục vụ markup phù hợp | `Vary: User-Agent`, cache, crawler và parity nội dung. |
| Separate mobile URLs | URL khác nhau cho desktop/mobile | Chuyển người dùng/crawler đến phiên bản tương ứng | Redirect, annotation alternate/canonical, nội dung và metadata tương đương. |

### Responsive design

Responsive design thường là lựa chọn dễ duy trì: cùng một URL và nội dung được trình bày theo kích thước viewport. Google khuyến nghị responsive design vì cách này thường đơn giản hơn để triển khai và bảo trì.

Ưu điểm:

- Một URL cho nội dung, chia sẻ và liên kết.
- Giảm rủi ro nội dung mobile và desktop không đồng bộ.
- Không cần nhận diện thiết bị bằng user-agent để chọn phiên bản HTML.
- Dễ duy trì canonical, metadata và liên kết nhất quán.

Responsive không có nghĩa mọi thành phần phải giữ nguyên vị trí. Menu, cột, hình ảnh và thứ tự trình bày có thể thay đổi, miễn là nội dung và chức năng chính vẫn đầy đủ và dễ tiếp cận.

### Adaptive design

Adaptive design thường dùng một số layout định trước, sau đó chọn cấu hình phù hợp với không gian hoặc loại thiết bị. Ví dụ, website có layout 360 px, 768 px và 1200 px. Nếu viewport nằm giữa các cấu hình, cần có quy tắc rõ để tránh khoảng trống hoặc tràn nội dung.

Adaptive có thể hữu ích với hệ thống có cấu trúc giao diện rất khác nhau, nhưng cần kiểm tra các kích thước không trùng với preset. Không nên chỉ thử đúng ba kích thước đã thiết kế.

### Dynamic serving và URL riêng

Nếu máy chủ trả HTML khác theo user-agent, cần cấu hình cache đúng và gửi tín hiệu `Vary: User-Agent` khi phù hợp. Nếu dùng URL riêng cho mobile, cần quản lý quan hệ giữa phiên bản desktop và mobile, redirect phù hợp và bảo đảm Google có thể crawl cả các URL liên quan.

Những mô hình này có thêm điểm cần kiểm soát so với responsive design. Nếu không có lý do kiến trúc rõ ràng, không nên tạo phiên bản mobile riêng chỉ để thay đổi bố cục.

## 3. Xây dựng layout linh hoạt

Responsive design không nên phụ thuộc hoàn toàn vào nhiều breakpoint. Hãy bắt đầu bằng các thành phần co giãn theo không gian và chỉ thêm breakpoint khi bố cục thực sự cần thay đổi.

### Dùng đơn vị linh hoạt

Các đơn vị thường dùng:

- `%`: tỷ lệ theo vùng chứa.
- `rem`: theo cỡ chữ gốc, phù hợp với typography và spacing có tính hệ thống.
- `em`: theo cỡ chữ của phần tử hoặc ngữ cảnh kế thừa.
- `vw`/`vh`: theo kích thước viewport; cần thận trọng với thanh công cụ mobile.
- `fr`: chia phần không gian còn lại trong CSS Grid.
- `minmax()`, `min()`, `max()` và `clamp()`: kiểm soát giới hạn co giãn.

Ví dụ:

```css
.page {
  width: min(100% - 2rem, 72rem);
  margin-inline: auto;
}

.product-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr));
  gap: 1.25rem;
}

h1 {
  font-size: clamp(1.75rem, 1.2rem + 2vw, 3rem);
}
```

`clamp()` đặt giới hạn tối thiểu, giá trị co giãn và tối đa. Nhờ vậy, chữ có thể thay đổi theo không gian nhưng không quá nhỏ hoặc quá lớn.

### Flexbox cho thành phần theo hàng/cột

Flexbox phù hợp với menu, nhóm nút, thanh công cụ và các thành phần cần phân bố theo một chiều.

```css
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
}

.toolbar__search {
  flex: 1 1 16rem;
  min-width: 0;
}
```

`flex-wrap` cho phép phần tử xuống dòng khi không đủ chỗ. `min-width: 0` thường cần thiết cho phần tử con trong flex/grid để nội dung dài có thể co lại thay vì ép container tràn ngang.

### CSS Grid cho bố cục hai chiều

Grid hữu ích với danh sách sản phẩm, thẻ nội dung và dashboard.

```css
.cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

@media (max-width: 48rem) {
  .cards {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 32rem) {
  .cards {
    grid-template-columns: 1fr;
  }
}
```

Ví dụ dùng breakpoint minh họa; cần điều chỉnh theo nội dung thực tế. Nếu grid có thể tự thích ứng bằng `auto-fit` và `minmax()`, có thể không cần nhiều media query.

### Tránh kích thước cố định gây overflow

Ví dụ dễ gây lỗi:

```css
.content {
  width: 1200px;
}
```

Trên viewport hẹp, phần tử sẽ vượt khỏi vùng hiển thị. Có thể thay bằng:

```css
.content {
  width: min(100% - 2rem, 75rem);
  margin-inline: auto;
}
```

Kiểm tra cả các phần tử con có `min-width`, ảnh có kích thước cố định, chuỗi dài, bảng và code block. Một phần tử con quá rộng cũng có thể làm toàn trang xuất hiện cuộn ngang.

## 4. Chọn breakpoint theo nội dung

Breakpoint là điểm mà layout cần thay đổi để nội dung tiếp tục dễ đọc và dễ sử dụng. Không có bộ breakpoint duy nhất phù hợp với mọi website.

### Không thiết kế theo danh sách model điện thoại

Danh sách thiết bị thay đổi liên tục. Nếu viết media query cho từng model, CSS sẽ phức tạp và vẫn bỏ sót cửa sổ trình duyệt, tablet, màn hình gập hoặc kích thước mới.

Thay vào đó, hãy kéo giãn và thu hẹp viewport để tìm thời điểm:

- Menu không còn đủ chỗ.
- Cột nội dung quá hẹp để đọc.
- Thẻ sản phẩm không còn đủ chiều rộng.
- Form bị ép khiến label và input khó sử dụng.
- Sidebar cần chuyển xuống dưới nội dung chính.
- Nút hành động không còn đủ diện tích hoặc bị chen chúc.

Đặt breakpoint tại thời điểm bố cục bắt đầu mất chất lượng.

### Mobile-first

Mobile-first bắt đầu với layout cho viewport hẹp, sau đó mở rộng khi có đủ không gian. Cách này giúp xác định nội dung và tác vụ cốt lõi trước, tránh mang toàn bộ bố cục desktop thu nhỏ xuống mobile.

```css
/* Base styles: layout hẹp */
.layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
}

/* Khi có đủ không gian, thêm sidebar */
@media (min-width: 56rem) {
  .layout {
    grid-template-columns: minmax(0, 1fr) 18rem;
    gap: 2rem;
  }
}
```

Mobile-first không có nghĩa mobile luôn là thiết bị quan trọng nhất với mọi sản phẩm. Đây là cách tổ chức CSS giúp ưu tiên nội dung và mở rộng layout có kiểm soát.

### Breakpoint dựa trên độ dài nội dung

Ví dụ, menu có năm mục điều hướng. Ở 760 px, các mục bắt đầu chồng lấn; breakpoint nên được đặt trước thời điểm đó để chuyển sang menu gọn hơn. Nếu một website khác chỉ có hai mục, breakpoint có thể thấp hơn.

Hãy kiểm tra:

1. Nội dung thực tế dài nhất.
2. Font và cỡ chữ thực tế.
3. Khoảng cách giữa thành phần.
4. Cỡ chữ khi người dùng tăng zoom.
5. Ngôn ngữ có từ dài hoặc bản dịch dài hơn.

### Breakpoint không nên quá dày

Quá nhiều breakpoint có thể tạo CSS khó bảo trì và hành vi khó dự đoán. Dùng layout linh hoạt làm nền; chỉ thêm breakpoint khi cấu trúc cần chuyển đổi rõ ràng.

## 5. Media queries và container queries

Media queries cho phép áp dụng style theo đặc tính của môi trường hiển thị. Container queries cho phép một component thay đổi theo kích thước vùng chứa của chính nó.

### Media query theo chiều rộng viewport

```css
.navigation {
  display: flex;
  gap: 1.5rem;
}

@media (max-width: 44rem) {
  .navigation {
    display: grid;
    gap: 0.5rem;
  }
}
```

Có thể kiểm tra các đặc tính khác:

```css
@media (orientation: landscape) and (max-height: 30rem) {
  .hero {
    min-height: auto;
  }
}

@media (hover: none) and (pointer: coarse) {
  .menu-button {
    min-height: 2.75rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    scroll-behavior: auto;
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

Không dùng `orientation` để suy ra chắc chắn một thiết bị là điện thoại hay tablet. Một cửa sổ desktop hẹp cũng có thể ở portrait; hãy dựa vào không gian và nhu cầu layout.

### Container queries cho component tái sử dụng

Một card sản phẩm có thể nằm trong trang chủ, sidebar hoặc danh mục. Cùng một viewport nhưng vùng chứa của card có thể có chiều rộng khác nhau. Container query giúp component thích ứng theo không gian thực tế của nó.

```css
.product-panel {
  container-type: inline-size;
}

.product-card {
  display: grid;
  grid-template-columns: 1fr;
  gap: 0.75rem;
}

@container (min-width: 34rem) {
  .product-card {
    grid-template-columns: 9rem minmax(0, 1fr);
    align-items: start;
  }
}
```

Container query hữu ích khi xây design system và component dùng ở nhiều vị trí. Cần kiểm tra hỗ trợ trình duyệt theo yêu cầu sản phẩm và cung cấp layout cơ bản có thể hoạt động khi tính năng không khả dụng nếu phạm vi hỗ trợ đòi hỏi.

### Kiểm tra media preferences

Responsive không chỉ là chiều rộng. Một số người dùng thiết lập:

- `prefers-reduced-motion`: giảm chuyển động.
- `prefers-color-scheme`: giao diện sáng/tối.
- `forced-colors`: chế độ màu tương phản cao.
- `hover` và `pointer`: khả năng hover và loại con trỏ.

Không đặt thông tin quan trọng chỉ trong hover. Các hành động phải dùng được bằng chạm, bàn phím và công nghệ hỗ trợ.

## 6. Thiết kế typography và nội dung dễ đọc

Responsive layout cần bảo đảm nội dung có thể đọc được mà không cần phóng to liên tục hoặc cuộn ngang để xem từng dòng.

### Cỡ chữ co giãn có giới hạn

```css
html {
  font-size: 100%;
}

body {
  font-size: 1rem;
  line-height: 1.6;
}

h1 {
  font-size: clamp(1.75rem, 1.25rem + 2vw, 3rem);
  line-height: 1.15;
}
```

Không đặt cỡ chữ gốc quá nhỏ để nhồi thêm nội dung vào màn hình. Dùng line-height, chiều dài dòng và khoảng cách đoạn hợp lý. Tránh đặt chiều cao cố định cho vùng chứa văn bản nếu nội dung có thể dài hơn do dịch thuật hoặc tăng cỡ chữ.

### Độ dài dòng

Trên màn hình rộng, một dòng quá dài khiến người đọc khó theo dõi. Có thể giới hạn chiều rộng vùng văn bản:

```css
.article-body {
  max-width: 70ch;
  margin-inline: auto;
}
```

Đơn vị `ch` có thể giúp kiểm soát độ dài dòng gần theo độ rộng ký tự, nhưng cần xem font và ngôn ngữ. Tiếng Việt có dấu và các từ dài có thể tạo cách ngắt dòng khác với tiếng Anh.

### Nội dung dài và chuỗi không ngắt

Kiểm tra:

- URL dài.
- Mã sản phẩm.
- Email.
- Tên file.
- Code block.
- Từ ghép hoặc thuật ngữ không có dấu cách.

Dùng `overflow-wrap: anywhere` ở vùng phù hợp thay vì để chuỗi kéo rộng toàn trang. Với code và bảng, có thể dùng vùng cuộn ngang riêng khi cần giữ cấu trúc hai chiều.

### Không cắt nội dung chỉ để giao diện gọn

Trên mobile, có thể dùng accordion hoặc tab để tổ chức nội dung dài, nhưng người dùng và crawler vẫn cần tiếp cận được nội dung quan trọng. Không loại bỏ phần mô tả, thông số, chính sách hoặc câu trả lời cần thiết chỉ vì màn hình nhỏ.

## 7. Hình ảnh, video và media responsive

Media thường là nguyên nhân gây tràn ngang hoặc tải không phù hợp với viewport. Hình ảnh cần vừa co giãn vừa giữ tỷ lệ và chất lượng.

### Ảnh co giãn theo container

```css
img,
video {
  max-width: 100%;
  height: auto;
}
```

Đây là quy tắc nền tảng để media không vượt quá chiều rộng vùng chứa. Với ảnh có tỷ lệ cố định trong card, có thể dùng `aspect-ratio` và `object-fit`.

### Responsive images với srcset và sizes

```html
<img
  src="/images/product-800.webp"
  srcset="/images/product-400.webp 400w,
          /images/product-800.webp 800w,
          /images/product-1200.webp 1200w"
  sizes="(max-width: 40rem) 100vw, (max-width: 70rem) 50vw, 40rem"
  width="1200"
  height="900"
  alt="Máy lọc nước đặt trong không gian bếp">
```

Trình duyệt dùng `srcset` và `sizes` để chọn tài nguyên phù hợp với không gian hiển thị và mật độ điểm ảnh. Cần bảo đảm các file thực sự tồn tại, có tỷ lệ tương thích và không tải ảnh quá lớn cho mobile.

### Art direction với picture

Nếu mobile cần một khung hình cắt khác desktop, dùng `<picture>`:

```html
<picture>
  <source
    media="(max-width: 40rem)"
    srcset="/images/kitchen-mobile.webp">
  <img
    src="/images/kitchen-wide.webp"
    alt="Không gian bếp với máy lọc nước">
</picture>
```

Art direction thay đổi cách crop hoặc bố cục hình ảnh, nhưng không nên làm mất thông tin quan trọng trên mobile.

### Video và iframe

Video và iframe cần giới hạn chiều rộng, giữ tỷ lệ và không vượt viewport. Với nội dung nhúng có kích thước cố định, đặt vùng chứa thích ứng. Kiểm tra nút điều khiển, phụ đề và nội dung thay thế trên màn hình nhỏ.

## 8. Điều hướng, biểu mẫu và thao tác chạm

Giao diện responsive cần thay đổi cách bố trí điều khiển nhưng vẫn giữ chức năng và khả năng sử dụng.

### Điều hướng trên màn hình hẹp

Menu nhiều cột có thể chuyển thành menu gọn hoặc drawer. Cần bảo đảm:

- Nút mở menu có tên truy cập được.
- Trạng thái mở/đóng được thông báo phù hợp.
- Menu dùng được bằng bàn phím và screen reader.
- Focus được quản lý đúng khi menu dạng modal mở.
- Liên kết quan trọng vẫn có thể khám phá và truy cập.
- Menu không che nội dung hoặc hành động thiết yếu một cách khó hiểu.

Không ẩn toàn bộ điều hướng chỉ vì viewport hẹp mà không cung cấp cách thay thế.

### Kích thước mục tiêu chạm

WCAG 2.2 Success Criterion 2.5.8 (Target Size Minimum, mức AA) yêu cầu mục tiêu đầu vào con trỏ tối thiểu 24 × 24 CSS pixel, trừ các ngoại lệ được tiêu chí quy định, chẳng hạn khoảng cách đủ, chức năng tương đương, liên kết inline hoặc trường hợp thiết yếu. Đây là ngưỡng tuân thủ tối thiểu trong phạm vi tiêu chí, không phải kích thước tối ưu cho mọi nút cảm ứng.

Trong thiết kế mobile, có thể chọn vùng thao tác lớn hơn, thường khoảng 44–48 CSS px theo chiều cao cho nút chính, để dễ chạm hơn. Đây là khuyến nghị thiết kế phổ biến, không nên nhầm với yêu cầu tối thiểu 24 × 24 của WCAG 2.2 AA.

### Khoảng cách giữa các nút

Các nút xóa, hủy, xác nhận hoặc icon nhỏ cần đủ khoảng cách để giảm thao tác nhầm. Kiểm tra cả khi giao diện được phóng to và khi nút nằm gần mép màn hình.

### Biểu mẫu trên mobile

- Dùng label rõ ràng và gắn đúng input.
- Chọn `type` phù hợp như `email`, `tel`, `number` khi thích hợp.
- Dùng `autocomplete` để giảm nhập liệu lặp.
- Không ép input rộng cố định vượt viewport.
- Hiển thị lỗi gần trường liên quan và không chỉ dùng màu.
- Bảo đảm bàn phím ảo không che nút gửi hoặc nội dung đang nhập.
- Giữ dữ liệu người dùng khi có lỗi validation.

### Bàn phím ảo và visual viewport

Khi người dùng focus input, bàn phím ảo có thể chiếm một phần lớn chiều cao màn hình. Các thanh hành động cố định ở cuối trang cần được kiểm tra để không che nút hoặc trường nhập. Tránh giả định `100vh` luôn bằng chiều cao vùng nhìn thấy hiện tại trên mọi trình duyệt mobile.

## 9. Xử lý chiều cao viewport, orientation và safe area

Responsive design cần kiểm tra cả chiều cao và hướng màn hình, không chỉ chiều rộng.

### Orientation dọc và ngang

Một số người dùng xoay thiết bị để xem bảng, video, bản đồ hoặc nhập liệu. Kiểm tra:

- Menu và header có chiếm quá nhiều chiều cao không.
- Dialog có thể cuộn khi viewport thấp không.
- Nội dung có bị cắt ở landscape không.
- Hành động chính có còn nhìn thấy và truy cập được không.
- Video và media có giữ tỷ lệ phù hợp không.

Không khóa orientation nếu không có lý do chức năng thiết yếu.

### 100vh trên mobile

Trên mobile, thanh địa chỉ và thanh công cụ trình duyệt có thể thay đổi vùng hiển thị khi cuộn. `100vh` có thể không phản ánh chính xác chiều cao visual viewport trong mọi trạng thái.

Các đơn vị viewport hiện đại gồm:

- `svh`: small viewport height, dựa trên vùng nhìn nhỏ hơn khi các thanh giao diện hiện diện.
- `lvh`: large viewport height, dựa trên vùng nhìn lớn hơn khi các thanh giao diện thu gọn.
- `dvh`: dynamic viewport height, thay đổi theo trạng thái giao diện trình duyệt.

Ví dụ:

```css
.full-screen-panel {
  min-height: 100vh;  /* fallback */
  min-height: 100svh;
}

.dynamic-panel {
  min-height: 100dvh;
}
```

Chọn đơn vị theo mục tiêu. `dvh` thay đổi theo vùng nhìn động nhưng có thể làm layout điều chỉnh khi thanh công cụ xuất hiện/ẩn. Không dùng chiều cao toàn viewport một cách máy móc cho mọi nội dung.

### Safe area trên thiết bị có vùng khuyết

Một số thiết bị có notch, góc bo hoặc thanh home indicator. Với giao diện tràn cạnh, có thể cần dùng safe-area inset:

```css
.bottom-actions {
  padding-bottom: max(1rem, env(safe-area-inset-bottom));
}

.page-header {
  padding-top: max(1rem, env(safe-area-inset-top));
}
```

Kiểm tra trong chế độ hiển thị phù hợp và không để nút quan trọng nằm dưới vùng hệ thống.

## 10. Reflow, zoom và khả năng truy cập

Responsive design cần phục vụ người dùng có thị lực, khả năng vận động và cách thiết lập trình duyệt khác nhau. Việc kiểm tra ở kích thước mặc định chưa đủ.

### Reflow ở 320 CSS pixel

WCAG 2.2 Success Criterion 1.4.10 (Reflow, mức AA) yêu cầu nội dung có thể trình bày mà không mất thông tin hoặc chức năng và không cần cuộn theo hai chiều đối với nội dung cuộn dọc ở chiều rộng tương đương 320 CSS pixel, trừ nội dung cần bố cục hai chiều để sử dụng hoặc hiểu.

Ví dụ ngoại lệ có thể gồm bảng dữ liệu phức tạp, bản đồ, sơ đồ, video hoặc giao diện cần không gian hai chiều. Ngoại lệ không có nghĩa toàn trang được phép cuộn ngang; chỉ vùng nội dung thực sự cần bố cục hai chiều mới nên có cách cuộn riêng.

### Zoom và tăng cỡ chữ

Kiểm tra người dùng có thể phóng to văn bản đến 200% mà không mất nội dung hoặc chức năng. Không khóa zoom trong viewport meta. Tránh dùng chiều cao cố định, text clipping hoặc `overflow: hidden` trên vùng chứa nội dung có thể tăng chiều cao.

### Bàn phím và focus

- Tất cả chức năng cần thiết có thể thao tác bằng bàn phím.
- Focus indicator nhìn thấy rõ.
- Thứ tự focus phù hợp với thứ tự nội dung.
- Menu, dialog và accordion không làm focus bị mất.
- Nội dung không chỉ xuất hiện khi hover.

### Touch target và khoảng cách

Kiểm tra mục tiêu chạm theo WCAG 2.2 2.5.8, các ngoại lệ liên quan và mức độ thoải mái khi sử dụng. Không đặt nhiều icon nhỏ sát nhau mà không có khoảng cách.

### Nội dung không bị phụ thuộc màu hoặc hover

Thông báo lỗi, trạng thái chọn và cảnh báo không nên chỉ phân biệt bằng màu. Trên mobile không có hover, hãy cung cấp trạng thái và thao tác tương đương bằng chạm hoặc bàn phím.

## 11. Bảo đảm tính tương đương mobile/desktop cho SEO

Google dùng phiên bản mobile của nội dung để lập chỉ mục và xếp hạng trong mobile-first indexing. Responsive design thường giúp duy trì cùng nội dung trên một URL, nhưng vẫn cần kiểm tra nội dung sau khi layout thay đổi.

### Nội dung chính phải tương đương

So sánh mobile và desktop về:

- Nội dung chính và thông tin quan trọng.
- Title, meta description và robots meta.
- Canonical.
- Heading và nội dung văn bản.
- Internal links và anchor text.
- Hình ảnh, alt text và tài nguyên liên quan.
- Structured data.
- Hreflang nếu website đa ngôn ngữ.

Có thể tổ chức nội dung trong accordion hoặc tab để tiết kiệm không gian mobile, nhưng nội dung quan trọng vẫn cần có thể truy cập và tương đương với desktop.

### Không ẩn nội dung quan trọng chỉ vì màn hình nhỏ

Nếu mobile chỉ hiển thị đoạn giới thiệu ngắn còn desktop có mô tả, thông số hoặc hướng dẫn đầy đủ, Google có thể không nhận được toàn bộ thông tin như trước. Hãy ưu tiên tổ chức nội dung theo thứ tự và cách mở rộng phù hợp, không loại bỏ nội dung cốt lõi.

### Liên kết phải có thể khám phá

Liên kết trong menu mobile, accordion hoặc tab cần dùng markup và hành vi phù hợp. Các trang quan trọng nên có liên kết HTML với `href` rõ ràng; không chỉ dựa vào sự kiện JavaScript khó khám phá.

### Tài nguyên mobile phải crawl được

Kiểm tra robots.txt và quyền truy cập cho CSS, JavaScript, hình ảnh và API cần thiết. Không chặn thư mục tài nguyên mobile chỉ vì chúng là file kỹ thuật. Nếu dynamic serving hoặc URL riêng, kiểm tra tài nguyên và phản hồi của từng phiên bản.

### Structured data và metadata

Nếu desktop có structured data nhưng mobile thiếu, dữ liệu có thể không được Google nhìn thấy trong phiên bản dùng để index. Giữ markup tương đương và phản ánh nội dung thực tế. Không thêm dữ liệu có trên desktop nhưng không tồn tại với người dùng mobile.

## 12. Kiểm tra responsive bằng DevTools và thiết bị thật

Emulation giúp kiểm tra nhanh nhiều viewport, nhưng không thay thế hoàn toàn thiết bị thật. Cần kết hợp cả hai.

### Chrome DevTools Device Mode

Device Mode hỗ trợ:

- Chọn kích thước viewport hoặc nhập chiều rộng/chiều cao.
- Chuyển portrait/landscape.
- Mô phỏng một số thiết bị và mật độ điểm ảnh.
- Throttling mạng/CPU trong phạm vi hỗ trợ.
- Kiểm tra media queries và breakpoint.
- Quan sát layout và request qua Network/Elements.

Đây là môi trường mô phỏng. Cảm ứng, bàn phím ảo, thanh địa chỉ, font hệ thống, GPU và hành vi trình duyệt có thể khác thiết bị thật.

### Kiểm tra bằng cách kéo thay đổi chiều rộng

Không chỉ chọn preset 390 px và 1280 px. Kéo cửa sổ từ hẹp đến rộng để tìm các điểm layout bắt đầu lỗi:

- Thanh điều hướng bị xuống dòng bất ngờ.
- Card có chiều rộng quá nhỏ.
- Heading tràn hoặc chồng lấn.
- Form vượt container.
- Bảng kéo rộng toàn trang.
- Footer và modal không còn sử dụng được.

### Kiểm tra thiết bị thật

Chọn thiết bị đại diện theo nhóm viewport và nền tảng đang có traffic. Kiểm tra:

- Android và iOS nếu cả hai có lượng người dùng đáng kể.
- Màn hình nhỏ và màn hình lớn.
- Tablet portrait và landscape.
- Thiết bị cấu hình thấp nếu đối tượng người dùng có nhóm này.
- Trình duyệt phổ biến trong thị trường mục tiêu.

Không cần sở hữu mọi model. Hãy chọn mẫu đại diện và kiểm tra thêm các viewport trung gian bằng DevTools.

### Kiểm tra với zoom và text scaling

Thử zoom 200% và viewport 320 CSS px; kiểm tra tăng cỡ chữ hoặc cỡ hiển thị ở thiết bị. Nội dung, nút, form và menu cần giữ chức năng. Không dùng ảnh chụp màn hình ở mức zoom mặc định làm bằng chứng duy nhất.

## 13. Xây ma trận kiểm thử viewport

Một ma trận kiểm thử tốt kết hợp chiều rộng, chiều cao, orientation, mức zoom, loại tương tác và template. Các kích thước bên dưới là điểm bắt đầu minh họa, không phải danh sách tiêu chuẩn bắt buộc.

### Ma trận viewport gợi ý

| Nhóm | Viewport minh họa (CSS px) | Mục tiêu kiểm tra |
|---|---|---|
| Mobile nhỏ | 320 × 640 | Reflow, nội dung dài, form, nút và overflow. |
| Mobile phổ biến | 360 × 800 | Layout một cột, menu, card, CTA. |
| Mobile lớn | 390 × 844 hoặc 430 × 932 | Khoảng trắng, hình ảnh, cột và điều hướng. |
| Tablet dọc | 768 × 1024 | Chuyển một/two columns, sidebar và bảng. |
| Tablet ngang | 1024 × 768 | Điều hướng, grid và nội dung đa cột. |
| Laptop | 1280 × 800 | Độ dài dòng, max-width và khoảng trắng. |
| Desktop rộng | 1440 × 900 trở lên | Giới hạn chiều rộng, grid và nội dung không bị kéo quá rộng. |

Các kích thước này không đại diện cho mọi thiết bị. Hãy thêm viewport phát sinh từ analytics, breakpoint thực tế và cửa sổ trình duyệt thường gặp của người dùng.

### Kiểm tra kích thước trung gian

Nếu layout có breakpoint tại 768 px, hãy kiểm tra các giá trị ngay dưới, đúng và ngay trên điểm đó, chẳng hạn 750, 768 và 786 CSS px. Điều này giúp phát hiện khoảng trống do media query, border-box hoặc kích thước nội dung.

### Ma trận theo trạng thái

| Trạng thái | Điều cần kiểm tra |
|---|---|
| Portrait | Nội dung một cột, menu và form. |
| Landscape | Chiều cao thấp, dialog và header. |
| Zoom 200% | Nội dung không bị cắt, chức năng vẫn dùng được. |
| Width 320 CSS px | Reflow, không cuộn ngang toàn trang. |
| Text tăng cỡ | Container tự mở rộng, không clipping. |
| Keyboard open | Input và nút gửi không bị che. |
| Menu open | Focus, scroll lock và vùng hiển thị. |
| Loading/error | Layout ổn định và thông báo rõ. |

### Chọn mẫu URL theo template

Không chỉ kiểm tra trang chủ. Chọn URL đại diện cho:

- Trang chủ.
- Danh mục và trang lọc.
- Trang sản phẩm có nội dung dài và nhiều biến thể.
- Bài viết dài, có bảng và ảnh.
- Form liên hệ/đặt lịch.
- Trang có widget, quảng cáo hoặc nội dung nhúng.
- Trang đa ngôn ngữ có bản dịch dài hơn.

## 14. Phát hiện và sửa lỗi responsive thường gặp

Khi phát hiện lỗi, cần tìm nguyên nhân ở phần tử gây overflow hoặc quy tắc layout, thay vì thêm `overflow-x: hidden` cho toàn trang để che triệu chứng.

### Horizontal overflow

Nguyên nhân thường gặp:

- Width cố định lớn hơn viewport.
- Ảnh hoặc video không co giãn.
- Flex/grid child có `min-width` mặc định quá lớn.
- Bảng, code block hoặc URL dài.
- Position absolute/fixed đặt sai tọa độ.
- Margin âm hoặc transform đẩy phần tử ra ngoài.
- Menu desktop không wrap.

Quy trình:

1. Dùng DevTools kiểm tra `document.documentElement.scrollWidth` so với `clientWidth`.
2. Tìm phần tử có bounding box vượt khỏi viewport.
3. Kiểm tra width, min-width, margin, transform và intrinsic size.
4. Sửa ở phần tử gây lỗi.
5. Chỉ tạo vùng cuộn ngang riêng cho nội dung cần hai chiều như bảng.

Ví dụ CSS:

```css
.grid-child,
.flex-child {
  min-width: 0;
}

.long-text {
  overflow-wrap: anywhere;
}

.table-scroll {
  max-width: 100%;
  overflow-x: auto;
}
```

### Nội dung bị cắt

Nguyên nhân:

- `height` cố định.
- `overflow: hidden` trên vùng văn bản.
- `white-space: nowrap` không phù hợp.
- Text clamp áp dụng cả nội dung quan trọng.
- Font tăng kích thước nhưng container không mở rộng.

Giải pháp là để vùng chứa tự tăng chiều cao, dùng giới hạn chiều rộng và cho phép wrap. Chỉ dùng line clamp cho phần preview khi toàn bộ nội dung vẫn có đường truy cập rõ ràng.

### Menu hoặc modal vượt màn hình

Kiểm tra max-height theo visual viewport, vùng cuộn nội bộ, focus trap, nút đóng và safe area. Modal cần hoạt động khi bàn phím ảo mở và khi màn hình ở landscape.

### Bảng dữ liệu

Bảng có thể cần hai chiều để so sánh cột. Bọc bảng trong vùng cuộn riêng và giữ tiêu đề/nhãn dễ hiểu. Tránh làm toàn bộ trang cuộn ngang. Nếu có thể, cung cấp cách trình bày dạng card cho dữ liệu phù hợp nhưng không làm mất quan hệ giữa các cột.

### Hình ảnh và video

Kiểm tra intrinsic width/height, `max-width`, `aspect-ratio`, `object-fit` và `srcset`. Media không nên ép container rộng hơn viewport hoặc bị kéo méo.

### Font và ngôn ngữ

Một bản dịch có thể dài hơn đáng kể so với ngôn ngữ gốc. Kiểm tra label, nút, menu và heading ở tất cả ngôn ngữ hỗ trợ. Tránh đặt width cứng theo một chuỗi ngắn hoặc dùng font không có đủ glyph.

## 15. Ví dụ thực hành: responsive cho website thương mại điện tử

### Bối cảnh giả định

Một website thương mại điện tử có trang danh mục, trang sản phẩm và bài viết hướng dẫn. Nhóm QA kiểm tra ở một số viewport và phát hiện:

| Mã | Viewport | Hiện tượng |
|---|---|---|
| A | 320 × 640 | Trang danh mục xuất hiện cuộn ngang do card có `min-width: 280px` và gap cố định. |
| B | 360 × 800 | Nút thêm giỏ hàng nhỏ và hai icon điều khiển đặt quá sát nhau. |
| C | 768 × 1024 | Sidebar và grid cùng chiếm chiều rộng, nội dung sản phẩm bị ép quá hẹp. |
| D | 1024 × 768 landscape | Menu desktop xuống dòng, che một phần heading. |
| E | Zoom 200% | Modal chọn biến thể có chiều cao cố định, nút xác nhận bị cắt. |
| F | Mobile | Mô tả sản phẩm ngắn hơn desktop; một số thông số chỉ hiển thị trên desktop. |

Đây là dữ liệu giả định cho bài học. Nhóm cần xác minh CSS, DOM, nội dung và cách tương tác trước khi chọn giải pháp.

### Phân tích nguyên nhân

- A: `min-width` của card cộng với gap khiến tổng chiều rộng grid lớn hơn container.
- B: target size và khoảng cách chưa đủ thuận tiện cho thao tác chạm.
- C: breakpoint không dựa trên không gian thực tế; sidebar xuất hiện quá sớm.
- D: menu cần chuyển layout trước khi các mục điều hướng chồng lấn.
- E: modal cố định chiều cao và không cuộn theo vùng hiển thị hiện tại.
- F: nội dung mobile không tương đương desktop, có thể làm thiếu thông tin cho người dùng và mobile-first indexing.

### Kế hoạch sửa

1. Dùng `minmax(0, 1fr)`, `min-width: 0` và grid linh hoạt để loại bỏ overflow ở A.
2. Tăng vùng thao tác và khoảng cách cho nút/icon ở B; đối chiếu WCAG 2.2 2.5.8.
3. Chuyển sidebar xuống dưới nội dung hoặc thu gọn ở C cho đến khi có đủ chiều rộng.
4. Đặt breakpoint menu theo điểm nội dung bắt đầu chồng lấn ở D.
5. Cho modal có `max-height` theo viewport, `overflow-y: auto` và vùng nút không bị bàn phím che ở E.
6. Bảo đảm nội dung thông số và mô tả chính có thể truy cập trên mobile ở F.

### Kết quả cần xác minh

| Hạng mục | Điều kiện hoàn tất |
|---|---|
| Overflow | Không có cuộn ngang toàn trang ngoài nội dung hai chiều có chủ đích. |
| Touch target | Mục tiêu thao tác đáp ứng tiêu chí áp dụng và đủ khoảng cách thực tế. |
| Tablet | Grid và sidebar không ép nội dung quá hẹp. |
| Menu | Không chồng lấn, dùng được bằng chạm và bàn phím. |
| Modal | Nội dung và nút thao tác truy cập được ở zoom và landscape. |
| Nội dung mobile | Đầy đủ nội dung chính, liên kết và thông tin quan trọng. |

## 16. Quy trình kiểm tra responsive theo vòng đời

### Bước 1: Xác định nhóm người dùng và template

Dùng analytics hoặc dữ liệu sản phẩm để xác định thiết bị, viewport, thị trường và các trang quan trọng. Chọn template đại diện và các trường hợp có nội dung dài.

### Bước 2: Kiểm tra viewport meta

Xác nhận trang có khai báo `width=device-width, initial-scale=1`, không khóa zoom và không có nhiều thẻ viewport mâu thuẫn.

### Bước 3: Kiểm tra layout linh hoạt

Rà soát width cố định, min-width, grid/flex, ảnh, bảng, chuỗi dài và container. Kéo viewport để tìm thời điểm layout mất chất lượng.

### Bước 4: Kiểm tra breakpoint

Đối chiếu breakpoint với nội dung. Kiểm tra ngay dưới, tại và ngay trên breakpoint; xem cả các cửa sổ trung gian.

### Bước 5: Kiểm tra tương tác

Thử menu, nút, form, modal, tab, accordion, bàn phím ảo, touch target và focus.

### Bước 6: Kiểm tra accessibility và reflow

Kiểm tra 320 CSS px, zoom 200%, tăng cỡ chữ, bàn phím, reduced motion và trạng thái focus. Xác minh ngoại lệ hai chiều chỉ áp dụng cho vùng nội dung cần thiết.

### Bước 7: Kiểm tra nội dung SEO mobile

So sánh nội dung chính, metadata, canonical, robots, structured data, hreflang, hình ảnh và internal links giữa mobile/desktop.

### Bước 8: Kiểm tra thiết bị thật

Xác minh trên thiết bị đại diện và trình duyệt mục tiêu. Kiểm tra orientation, safe area, bàn phím ảo, cuộn và hành vi chạm.

### Bước 9: Ghi lỗi và ưu tiên

Ghi viewport, URL, template, bước tái hiện, ảnh chụp, phần tử lỗi, mức ảnh hưởng và người phụ trách. Ưu tiên lỗi làm mất nội dung, chức năng hoặc khả năng hoàn thành tác vụ.

### Bước 10: Kiểm tra lại sau phát hành

Chạy lại cùng ma trận viewport, kiểm tra production và theo dõi dữ liệu field. Bảo đảm thay đổi không tạo lỗi ở kích thước khác hoặc ngôn ngữ khác.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Chọn template và nhóm người dùng] --> B[Kiểm tra viewport meta và CSS nền]
    B --> C[Thử nhiều chiều rộng và chiều cao]
    C --> D{Có overflow hoặc layout lỗi?}
    D -->|Có| E[Tìm phần tử gây lỗi và sửa layout]
    D -->|Không| F[Kiểm tra menu, form, modal và touch]
    E --> C
    F --> G[Kiểm tra zoom, reflow và accessibility]
    G --> H[So sánh nội dung SEO mobile/desktop]
    H --> I[Kiểm tra thiết bị thật]
    I --> J[Ghi lỗi, ưu tiên và phát hành]
    J --> K[Chạy lại ma trận và theo dõi field]
```

## 17. Đo lường chất lượng responsive

Responsive design không chỉ đo bằng số viewport không có overflow. Cần đo cả khả năng hoàn thành tác vụ, lỗi tương tác và tính tương đương nội dung.

### Chỉ số kỹ thuật

- Số URL/template có horizontal overflow ngoài chủ đích.
- Số breakpoint có layout lỗi.
- Số thành phần bị cắt hoặc chồng lấn.
- Tỷ lệ ảnh/media hiển thị đúng kích thước.
- Số lỗi JavaScript hoặc console phát sinh ở viewport cụ thể.
- Tỷ lệ template vượt qua kiểm tra 320 CSS px và zoom 200%.

### Chỉ số trải nghiệm

- Tỷ lệ hoàn thành tác vụ trên mobile/tablet/desktop.
- Tỷ lệ lỗi form và thao tác nhầm.
- Tỷ lệ mở/đóng menu thành công.
- Thời gian hoàn thành tác vụ theo thiết bị.
- Tỷ lệ người dùng phải zoom hoặc cuộn ngang toàn trang.
- Core Web Vitals theo thiết bị và template khi có field data.

### Chỉ số SEO

- Nội dung chính mobile/desktop có tương đương không.
- Internal links và canonical có nhất quán không.
- Tài nguyên mobile có thể crawl/render không.
- Metadata và structured data có đầy đủ không.
- Organic impressions/clicks theo thiết bị và landing page.
- Lỗi index hoặc render liên quan đến phiên bản mobile.

### KPI nội bộ tham khảo

```text
Tỷ lệ viewport vượt kiểm tra =
  Số tổ hợp URL/viewport đạt checklist
  / Tổng tổ hợp URL/viewport được kiểm tra
  × 100%

Tỷ lệ template không có overflow ngoài chủ đích =
  Số template không tràn ngang toàn trang
  / Tổng template đã kiểm tra
  × 100%

Tỷ lệ nội dung mobile tương đương =
  Số URL mobile có nội dung chính và tín hiệu SEO đầy đủ
  / Tổng URL mobile được kiểm tra
  × 100%
```

Đây là KPI QA nội bộ, không phải chỉ số xếp hạng của Google. Cần ghi rõ danh sách viewport, template và tiêu chí pass để kết quả có thể lặp lại.

## 18. Những sai lầm thường gặp

- **Thiếu viewport meta:** trình duyệt mobile có thể dùng layout viewport kiểu desktop và thu nhỏ trang. Khai báo `width=device-width, initial-scale=1`.
- **Khóa zoom:** làm người dùng khó phóng to nội dung. Cho phép zoom theo khả năng trình duyệt.
- **Dùng pixel cố định cho toàn bộ layout:** gây tràn ở viewport hẹp. Dùng max-width, grid/flex và đơn vị linh hoạt.
- **Chọn breakpoint theo model điện thoại:** bỏ sót cửa sổ trung gian. Chọn breakpoint theo nội dung.
- **Chỉ kiểm tra hai kích thước:** lỗi có thể xuất hiện giữa breakpoint. Kéo viewport và kiểm tra sát breakpoint.
- **Dùng `overflow-x: hidden` để che lỗi:** có thể cắt nội dung hoặc điều khiển. Tìm phần tử gây overflow.
- **Ẩn nội dung chính trên mobile:** làm người dùng và crawler thiếu thông tin. Giữ nội dung tương đương.
- **Dùng hover cho chức năng quan trọng:** thiết bị cảm ứng không có hover như chuột. Cung cấp thao tác chạm và bàn phím.
- **Nút quá nhỏ hoặc sát nhau:** dễ bấm nhầm. Đáp ứng WCAG và kiểm tra khoảng cách thực tế.
- **Đặt chiều cao cố định cho văn bản/modal:** nội dung bị cắt khi zoom hoặc dịch ngôn ngữ. Cho phép vùng chứa mở rộng/cuộn.
- **Ảnh không co giãn:** media làm tràn container. Dùng max-width và responsive images.
- **Không kiểm tra landscape:** modal, header và menu có thể chiếm hết chiều cao. Kiểm tra orientation và viewport thấp.
- **Giả định 100vh luôn là chiều cao nhìn thấy:** thanh trình duyệt và bàn phím có thể làm thay đổi visual viewport. Cân nhắc svh/dvh.
- **Không dành safe area:** nút bị che bởi notch hoặc home indicator. Dùng safe-area inset khi cần.
- **Chỉ thử Device Mode:** bỏ sót khác biệt thiết bị thật. Kết hợp emulation và thiết bị thực.
- **Bản dịch làm vỡ layout:** chuỗi dài hơn gây tràn. Kiểm tra mọi ngôn ngữ hỗ trợ.
- **Structured data hoặc metadata khác mobile/desktop:** phiên bản được dùng để index thiếu tín hiệu. Giữ thông tin tương đương.

## 19. Checklist kiểm tra viewport và responsive

### Cấu hình viewport và layout

- [ ] Có thẻ viewport `width=device-width, initial-scale=1`.
- [ ] Không khóa zoom hoặc đặt maximum-scale gây hạn chế người dùng.
- [ ] Layout dùng kích thước linh hoạt và giới hạn chiều rộng hợp lý.
- [ ] Không có width/min-width cố định gây tràn.
- [ ] Grid, flex và breakpoint dựa trên nội dung.
- [ ] Đã kiểm tra kích thước ngay dưới/trên breakpoint.

### Nội dung và media

- [ ] Văn bản wrap đúng và không bị cắt.
- [ ] Ảnh/video co giãn, giữ tỷ lệ và dùng tài nguyên phù hợp.
- [ ] Bảng/code có vùng cuộn riêng khi cần.
- [ ] Nội dung chính không bị ẩn hoặc loại bỏ trên mobile.
- [ ] Các bản dịch dài không làm vỡ layout.

### Tương tác và accessibility

- [ ] Menu, form, modal và tab dùng được bằng chạm/bàn phím.
- [ ] Touch target và khoảng cách đáp ứng tiêu chí áp dụng.
- [ ] Focus indicator rõ và thứ tự focus hợp lý.
- [ ] Không phụ thuộc hover.
- [ ] Kiểm tra zoom 200% và reflow ở 320 CSS px.
- [ ] Bàn phím ảo không che input hoặc nút quan trọng.
- [ ] Orientation dọc/ngang hoạt động.
- [ ] Safe area được xử lý khi giao diện tràn cạnh.

### SEO và kiểm thử

- [ ] Nội dung, metadata, canonical và robots mobile/desktop nhất quán.
- [ ] Structured data và hreflang tương đương khi áp dụng.
- [ ] CSS/JS/image cần thiết không bị chặn crawl.
- [ ] Đã kiểm tra URL đại diện cho từng template.
- [ ] Đã kiểm tra Device Mode và thiết bị thật.
- [ ] Đã lưu viewport, bước tái hiện và bằng chứng lỗi.
- [ ] Đã kiểm tra lại sau deploy trên toàn ma trận.

## 20. Bài tập thực hành

### Bối cảnh

Một website thương mại điện tử có trang danh mục, sản phẩm và bài viết. Nhóm QA phát hiện các vấn đề sau:

| Mã | Kích thước/trạng thái | Vấn đề |
|---|---|---|
| A | 320 CSS px | Danh mục có cuộn ngang do grid dùng cột 280 px cộng gap cố định. |
| B | 360 CSS px | Nút thêm giỏ hàng có vùng thao tác 20 × 20 CSS px; icon yêu thích nằm sát bên. |
| C | 768 CSS px | Sidebar chiếm 320 px trong khi grid vẫn cố giữ ba cột. |
| D | 1024 × 600 landscape | Menu và header chiếm gần hết chiều cao, modal không cuộn được. |
| E | Zoom 200% | Bảng thông số và modal bị cắt do container đặt height cố định. |
| F | Mobile-first indexing | Phiên bản mobile ẩn phần thông số và một số internal links có trên desktop. |
| G | Dịch sang tiếng Việt | Label nút và tên danh mục dài hơn, bị tràn khỏi card. |

Đây là tình huống giả định. Người học cần xác định nguyên nhân cụ thể trong CSS/DOM và kiểm tra chức năng trước khi đưa ra giải pháp.

### Nhiệm vụ

1. Phân loại A–G theo lỗi viewport, layout, tương tác, accessibility hoặc SEO.
2. Đề xuất sửa grid cho A mà không che overflow.
3. Đánh giá B theo WCAG 2.2 Target Size Minimum và đề xuất kích thước/spacing hợp lý.
4. Thiết kế breakpoint cho C dựa trên không gian thực tế.
5. Sửa modal và header cho D khi viewport thấp và ở landscape.
6. Đề xuất cách xử lý bảng và modal ở zoom 200% cho E.
7. Xác định cách khôi phục nội dung và internal links mobile cho F.
8. Sửa typography và layout cho bản dịch ở G.
9. Lập ma trận kiểm thử trước/sau gồm 320, 360, 768, 1024, zoom 200% và orientation.
10. Đề xuất KPI và tiêu chí nghiệm thu.

### Sản phẩm cần nộp

- Bảng phân loại lỗi và mức độ ảnh hưởng.
- Bản đề xuất CSS/layout và breakpoint.
- Checklist accessibility/reflow.
- Ma trận viewport và template.
- Danh sách kiểm tra nội dung mobile phục vụ SEO.
- KPI và tiêu chí pass/fail.

### Gợi ý tự đối chiếu

Một lời giải tốt cần loại bỏ nguyên nhân overflow ở A bằng layout co giãn; tăng vùng thao tác và khoảng cách ở B; chuyển sidebar hoặc giảm số cột ở C; làm header gọn và modal cuộn được ở D; tránh chiều cao cố định và giữ bảng trong vùng cuộn riêng ở E; khôi phục nội dung và liên kết cần thiết trên mobile ở F; và cho phép label wrap hoặc điều chỉnh component ở G. Sau sửa, cần kiểm tra cả kích thước trung gian, zoom, orientation và thiết bị thật.

## 21. Tự kiểm tra kiến thức

1. Viewport là gì và khác kích thước màn hình vật lý như thế nào?
2. CSS pixel và device pixel khác nhau ra sao?
3. Vì sao cần khai báo `width=device-width, initial-scale=1`?
4. Vì sao không nên khóa zoom bằng viewport meta?
5. Responsive design khác adaptive design và dynamic serving như thế nào?
6. Vì sao nên chọn breakpoint theo nội dung thay vì model thiết bị?
7. Mobile-first CSS hoạt động theo nguyên tắc nào?
8. Media query và container query giải quyết các bài toán khác nhau ra sao?
9. Làm thế nào xử lý ảnh responsive bằng `srcset`, `sizes` và `picture`?
10. WCAG 2.2 Reflow yêu cầu điều gì ở chiều rộng 320 CSS px?
11. Target Size Minimum 24 × 24 CSS px có những ngoại lệ nào?
12. Vì sao cần kiểm tra zoom 200%, orientation và bàn phím ảo?
13. Nội dung mobile cần tương đương desktop như thế nào trong mobile-first indexing?
14. Vì sao Device Mode không thay thế hoàn toàn thiết bị thật?
15. Làm thế nào phát hiện phần tử gây horizontal overflow?

Người học đạt yêu cầu khi có thể cấu hình viewport đúng, thiết kế layout linh hoạt, chọn breakpoint có căn cứ và kiểm tra nội dung, tương tác cùng khả năng truy cập trên nhiều kích thước màn hình.

## 22. Nguyên tắc áp dụng vào responsive design

Bắt đầu bằng việc hiểu viewport theo CSS pixel và khai báo thẻ viewport phù hợp. Xây layout bằng grid, flex và kích thước linh hoạt; dùng media query khi cấu trúc cần thay đổi và container query khi component phụ thuộc không gian vùng chứa. Chọn breakpoint theo thời điểm nội dung bắt đầu mất chất lượng, không theo danh sách model thiết bị.

Kiểm tra cả chiều rộng, chiều cao, orientation, zoom, text scaling, bàn phím ảo và safe area. Bảo đảm văn bản không bị cắt, media giữ tỷ lệ, bảng có vùng cuộn riêng và các mục tiêu chạm đủ kích thước/khoảng cách. Đối chiếu WCAG 2.2 về reflow và target size, đồng thời giữ khả năng thao tác bằng bàn phím và công nghệ hỗ trợ.

Với SEO, so sánh nội dung chính, metadata, canonical, robots, structured data, hình ảnh và liên kết giữa mobile/desktop. Google sử dụng phiên bản mobile trong mobile-first indexing, vì vậy không để phiên bản này thiếu thông tin hoặc tài nguyên cần thiết. Dùng DevTools để kiểm tra nhanh nhiều viewport, sau đó xác minh trên thiết bị thật và theo dõi dữ liệu người dùng sau khi phát hành.

## 23. Tài liệu tham khảo

- Google Search Central, [Mobile site and mobile-first indexing best practices](https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing): nguyên tắc nội dung mobile, responsive design và mobile-first indexing.
- MDN Web Docs, [Responsive design](https://developer.mozilla.org/docs/Learn_web_development/Core/CSS_layout/Responsive_Design): nguyên tắc layout responsive và breakpoint.
- MDN Web Docs, [CSS media queries](https://developer.mozilla.org/docs/Web/CSS/CSS_media_queries/Using_media_queries): media features và cách áp dụng media queries.
- MDN Web Docs, [Viewport meta tag](https://developer.mozilla.org/docs/Web/HTML/Viewport_meta_tag): cấu hình viewport trên thiết bị di động.
- W3C, [Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): tiêu chí Reflow và Target Size Minimum.
- W3C WAI, [Understanding Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum): giải thích tiêu chí kích thước mục tiêu thao tác.
- Chrome for Developers, [Device Mode](https://developer.chrome.com/docs/devtools/device-mode/): mô phỏng viewport và thiết bị trong DevTools.
