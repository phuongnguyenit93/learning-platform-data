# Kiểm tra tính dễ đọc, tương phản và cấu trúc ngữ nghĩa HTML

Trong chương **Di động và trải nghiệm**, bài học này hướng dẫn đánh giá ba nền tảng giúp người dùng tiếp nhận và sử dụng nội dung trên website: tính dễ đọc, độ tương phản màu và cấu trúc HTML ngữ nghĩa. Một trang có thể hiển thị đẹp trên màn hình lớn nhưng khó đọc trên điện thoại, dùng màu chữ quá nhạt hoặc xây dựng giao diện bằng các phần tử không thể hiện đúng vai trò. Khi đó, người dùng có thị lực khác nhau, người dùng bàn phím hoặc trình đọc màn hình có thể gặp khó khăn khi hiểu và điều hướng.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Trong phạm vi này, trải nghiệm mobile và HTML ngữ nghĩa giúp nội dung dễ tiếp cận, cấu trúc rõ ràng và hoạt động ổn định trên nhiều thiết bị. HTML đúng ngữ nghĩa còn giúp trình duyệt, công nghệ hỗ trợ và crawler hiểu vai trò của tiêu đề, điều hướng, liên kết, biểu mẫu và nội dung. Tuy nhiên, không nên xem một thẻ HTML riêng lẻ là bảo đảm thứ hạng tìm kiếm; mục tiêu chính là nội dung hữu ích, cấu trúc rõ và trải nghiệm sử dụng tốt.

Sau bài học, bạn có thể:

- Đánh giá tính dễ đọc trên màn hình nhỏ bằng cỡ chữ, độ dài dòng, khoảng cách và bố cục.
- Áp dụng nguyên tắc reflow, zoom và text spacing để nội dung vẫn sử dụng được khi người dùng thay đổi cách hiển thị.
- Giải thích tỷ lệ tương phản và các ngưỡng WCAG 2.2 cho văn bản và thành phần giao diện.
- Tính hoặc kiểm tra contrast ratio cho màu chữ, nền, trạng thái và nội dung đặt trên ảnh.
- Không dùng màu sắc làm dấu hiệu duy nhất để truyền đạt thông tin.
- Dùng heading, landmark, link, button, list, table và form đúng ngữ nghĩa.
- Viết văn bản thay thế cho ảnh theo mục đích và ngữ cảnh.
- Kiểm tra thứ tự heading, tên accessible, focus bàn phím và ngôn ngữ tài liệu.
- Kết hợp công cụ tự động với kiểm thử thủ công trên thiết bị và trình đọc màn hình.

## 1. Vì sao tính dễ đọc, tương phản và HTML ngữ nghĩa quan trọng?

Người dùng truy cập website bằng nhiều cách: màn hình điện thoại nhỏ, màn hình lớn, phóng to chữ, chế độ tương phản cao, bàn phím, trình đọc màn hình hoặc thiết bị có kết nối chậm. Thiết kế tốt cần giữ nội dung dễ hiểu và các chức năng có thể sử dụng trong những điều kiện đó.

| Thành phần | Câu hỏi cần trả lời | Vấn đề nếu làm kém |
|---|---|---|
| Tính dễ đọc | Người dùng có đọc và hiểu nội dung mà không phải phóng to hoặc cuộn ngang liên tục không? | Chữ nhỏ, dòng quá dài, đoạn dày, khoảng cách chật |
| Tương phản | Chữ, biểu tượng và trạng thái có phân biệt rõ với nền không? | Chữ nhạt, placeholder khó nhìn, nút hoặc biểu đồ khó nhận biết |
| HTML ngữ nghĩa | Trình duyệt và công nghệ hỗ trợ có biết phần tử là tiêu đề, điều hướng, liên kết, nút hay biểu mẫu không? | Điều hướng khó, thứ tự đọc sai, điều khiển không có tên hoặc vai trò |

### 1.1. Liên hệ với SEO

Các yếu tố này hỗ trợ SEO theo những cách thực tế:

- Nội dung có cấu trúc rõ giúp người đọc tìm thông tin nhanh hơn.
- Heading và landmark giúp tổ chức trang và hỗ trợ công nghệ hỗ trợ điều hướng.
- Liên kết có văn bản mô tả giúp người dùng hiểu đích đến.
- Nội dung có thể đọc và thao tác trên mobile giảm rào cản khi truy cập từ tìm kiếm.
- HTML chuẩn và cấu trúc ổn định giúp trình duyệt và crawler xử lý nội dung dễ dự đoán hơn.

Không nên khẳng định rằng đạt một tỷ lệ tương phản hoặc dùng một thẻ semantic cụ thể sẽ tự động tăng thứ hạng. Đây trước hết là yêu cầu chất lượng, khả năng truy cập và khả năng sử dụng; chúng góp phần tạo nền tảng tốt cho website.

### 1.2. Accessibility là trách nhiệm của toàn bộ giao diện

Một trang không thể được xem là dễ tiếp cận chỉ vì đã chạy qua công cụ kiểm tra tự động. Cần xem màu sắc, nội dung, cấu trúc, bàn phím, focus, tên accessible, thứ tự đọc và cách trang hoạt động khi phóng to.

## 2. Đánh giá tính dễ đọc trên mobile

Tính dễ đọc phụ thuộc cách chữ và nội dung được trình bày trong không gian thực tế. Một thiết kế desktop thu nhỏ nguyên trạng xuống điện thoại thường tạo ra cột quá hẹp, chữ quá nhỏ hoặc các thành phần chen lấn.

### 2.1. Cỡ chữ cơ bản

Với nội dung thân bài, `1rem` thường là điểm bắt đầu hợp lý vì nó dựa trên cỡ chữ gốc của trình duyệt/người dùng. Nhiều website dùng cỡ chữ thân bài khoảng 16–18 CSS px trên mobile, sau đó điều chỉnh theo font và nội dung.

Ví dụ:

```css
html {
  font-size: 100%;
}

body {
  font-family: system-ui, sans-serif;
  font-size: 1rem;
  line-height: 1.6;
}

h1 {
  font-size: clamp(1.8rem, 5vw, 2.8rem);
  line-height: 1.15;
}
```

Không nên khóa toàn bộ văn bản ở kích thước cố định quá nhỏ hoặc vô hiệu hóa khả năng phóng to của trình duyệt. Người dùng cần có thể điều chỉnh chữ theo nhu cầu.

### 2.2. Độ dài dòng

Dòng quá dài làm mắt khó theo dõi khi chuyển từ cuối dòng về đầu dòng tiếp theo; dòng quá ngắn khiến người đọc phải ngắt nhịp thường xuyên. Với văn bản dài, khoảng 45–75 ký tự mỗi dòng là một mốc thiết kế tham khảo, không phải tiêu chuẩn bắt buộc cho mọi loại nội dung.

Có thể giới hạn chiều rộng bằng đơn vị `ch`:

```css
.article-content {
  max-width: 70ch;
  margin-inline: auto;
  padding-inline: 1rem;
}
```

Trên mobile, nội dung nên tự co theo viewport, có padding đủ để chữ không chạm mép màn hình. Trên desktop, giới hạn chiều rộng giúp tránh đoạn văn trải quá rộng.

### 2.3. Line height và khoảng cách đoạn

Line height quá thấp làm các dòng dính vào nhau; quá cao có thể làm người đọc khó nhận ra mối liên hệ giữa các dòng trong cùng đoạn. Với văn bản thân bài, khoảng 1.4–1.7 thường là điểm khởi đầu tốt để thử nghiệm.

```css
p {
  line-height: 1.6;
  margin-block: 0 1em;
}

h2 {
  line-height: 1.25;
  margin-block: 2em 0.6em;
}
```

Khoảng cách cần thể hiện rõ ranh giới giữa đoạn, heading, danh sách và phần nội dung khác. Không dùng khoảng trắng quá ít khiến các phần nhập làm một, hoặc quá nhiều khiến người đọc mất mạch.

### 2.4. Chọn font và cách trình bày

- Chọn font có hình dạng ký tự rõ ở kích thước nhỏ.
- Kiểm tra dấu tiếng Việt, chữ số và ký tự đặc biệt.
- Tránh dùng quá nhiều kiểu chữ hoặc trọng lượng font trên một trang.
- Không dùng chữ in hoa toàn bộ cho đoạn dài.
- Hạn chế chữ nghiêng kéo dài và font trang trí cho nội dung chính.
- Dùng bold để nhấn mạnh có chọn lọc, không làm toàn bộ đoạn văn nặng mắt.
- Đảm bảo font fallback vẫn hiển thị được khi font web chưa tải.

### 2.5. Đoạn văn và cấu trúc nội dung

Một đoạn nên tập trung vào một ý chính. Với nội dung hướng dẫn, có thể chia thành:

- Đoạn giải thích ngắn.
- Danh sách bước thực hiện.
- Bảng so sánh khi có nhiều thuộc tính.
- Ví dụ hoặc ghi chú tách biệt.
- Heading mô tả phần tiếp theo.

Không chia đoạn thành quá nhiều câu đơn rời rạc chỉ để tạo khoảng trắng. Mục tiêu là giữ mạch lập luận và giúp người đọc quét nhanh.

### 2.6. Tránh bố cục gây cuộn ngang

Trên màn hình hẹp, nội dung thường nên reflow thành một cột. Kiểm tra:

- Không có phần tử rộng hơn viewport ngoài trường hợp nội dung cần cuộn riêng.
- Hình ảnh co theo container.
- Bảng lớn có phương án xem phù hợp, không làm toàn trang bị tràn ngang.
- Menu và thanh công cụ không che nội dung.
- Các nút và trường nhập không bị cắt.
- Người dùng có thể phóng to mà không mất chức năng.

Ví dụ CSS cơ bản:

```css
img,
video,
iframe {
  max-width: 100%;
}

.page-shell {
  width: min(100% - 2rem, 72rem);
  margin-inline: auto;
}
```

## 3. Reflow, zoom và text spacing

Khả năng đọc không chỉ được đánh giá ở cỡ chữ mặc định. Cần kiểm tra khi người dùng phóng to hoặc thay đổi khoảng cách chữ.

### 3.1. Reflow ở chiều rộng nhỏ

WCAG 2.2 Success Criterion 1.4.10 Reflow yêu cầu nội dung có thể trình bày mà không cần cuộn theo hai chiều đối với nội dung đọc theo chiều dọc ở chiều rộng tương đương 320 CSS px, và nội dung đọc theo chiều ngang ở chiều cao tương đương 256 CSS px, trừ những trường hợp cần bố cục hai chiều để hiểu hoặc sử dụng.

Ví dụ ngoại lệ có thể gồm bản đồ, bảng dữ liệu lớn, sơ đồ hoặc nội dung cần so sánh theo hai chiều. Dù có ngoại lệ, phần còn lại của trang vẫn nên reflow.

### 3.2. Phóng to văn bản đến 200%

Kiểm tra trang khi zoom 200%:

- Chữ không bị cắt hoặc chồng lên nhau.
- Menu vẫn truy cập được.
- Nút và biểu mẫu vẫn sử dụng được.
- Nội dung không biến mất sau khi phóng to.
- Người dùng không phải cuộn ngang toàn trang để đọc đoạn văn thông thường.

Không dùng `user-scalable=no` hoặc giới hạn `maximum-scale` theo cách ngăn người dùng phóng to nội dung.

### 3.3. Text spacing theo WCAG 1.4.12

Người dùng có thể ghi đè khoảng cách văn bản tối thiểu sau mà không mất nội dung hoặc chức năng:

| Thuộc tính | Mức ghi đè tham chiếu |
|---|---:|
| Line height | Ít nhất 1.5 lần cỡ chữ |
| Khoảng cách sau đoạn | Ít nhất 2 lần cỡ chữ |
| Letter spacing | Ít nhất 0.12 lần cỡ chữ |
| Word spacing | Ít nhất 0.16 lần cỡ chữ |

Đây là bài kiểm tra khả năng chịu thay đổi spacing, không phải yêu cầu website phải dùng chính xác các giá trị đó làm mặc định. Khi áp dụng, nội dung và chức năng vẫn phải còn đầy đủ.

### 3.4. Tránh chiều cao cố định cho vùng văn bản

Các khối có `height` cố định hoặc `overflow: hidden` có thể cắt nội dung khi người dùng phóng to hoặc tăng spacing.

Không nên:

```css
.card-description {
  height: 48px;
  overflow: hidden;
}
```

Nếu cần giới hạn nội dung vì lý do thiết kế, cung cấp cách mở rộng có thể truy cập và bảo đảm phần nội dung không bị mất với zoom hoặc spacing.

## 4. Tương phản màu là gì?

Tương phản (contrast) mô tả mức khác biệt về độ sáng giữa hai màu. Với giao diện, thường quan tâm tỷ lệ tương phản giữa chữ và nền hoặc giữa một thành phần đồ họa quan trọng với màu liền kề.

Ví dụ:

- Chữ xám đậm trên nền trắng thường dễ đọc hơn chữ xám rất nhạt trên nền trắng.
- Nút màu xanh cần có chữ đủ tương phản với nền nút.
- Viền input cần đủ rõ để người dùng nhận ra vùng nhập liệu.
- Biểu đồ cần phân biệt dữ liệu bằng nhiều dấu hiệu, không chỉ bằng các màu gần nhau.

### 4.1. Tỷ lệ tương phản WCAG

Contrast ratio được tính từ độ chói tương đối (relative luminance) của hai màu:

\[
CR = \frac{L_{sáng}+0.05}{L_{tối}+0.05}
\]

Trong đó `L_sáng` là độ chói tương đối lớn hơn và `L_tối` là độ chói nhỏ hơn. Tỷ lệ nằm trong khoảng 1:1 đến 21:1.

- `1:1`: hai màu có cùng độ chói.
- `4.5:1`: ngưỡng WCAG AA cho văn bản thông thường.
- `7:1`: ngưỡng WCAG AAA cho văn bản thông thường.
- `3:1`: ngưỡng AA cho văn bản lớn và một số thành phần phi văn bản.
- `21:1`: tương phản tối đa giữa đen và trắng.

### 4.2. Ngưỡng WCAG 2.2 AA cho văn bản

| Loại văn bản | Ngưỡng AA | Ngưỡng AAA |
|---|---:|---:|
| Văn bản thông thường | 4.5:1 | 7:1 |
| Văn bản lớn | 3:1 | 4.5:1 |

Văn bản lớn theo WCAG là chữ từ 18 pt trở lên ở kiểu thường (khoảng 24 CSS px), hoặc từ 14 pt trở lên ở kiểu đậm (khoảng 18.67 CSS px). Không nên nhầm 18 px với 18 pt; 1 pt tương đương 1.333 CSS px ở quy đổi chuẩn.

### 4.3. Ngưỡng cho thành phần phi văn bản

WCAG 2.2 Success Criterion 1.4.11 Non-text Contrast yêu cầu tỷ lệ tối thiểu 3:1 giữa các màu liền kề đối với phần hiển thị cần thiết để nhận diện:

- Thành phần giao diện và trạng thái của chúng, ví dụ đường viền input hoặc biểu tượng điều khiển.
- Các phần của đồ họa cần thiết để hiểu nội dung, ví dụ đường biểu diễn trong biểu đồ.

Không phải mọi đường viền trang trí hoặc mọi chi tiết trong ảnh đều phải đạt 3:1. Cần xác định phần nào thực sự cần để người dùng nhận biết thành phần hoặc hiểu thông tin.

### 4.4. Trường hợp ngoại lệ

Một số trường hợp được miễn yêu cầu tương phản văn bản theo tiêu chí WCAG, ví dụ:

- Logo hoặc tên thương hiệu là một phần của logo.
- Văn bản trang trí không truyền tải thông tin.
- Văn bản trong hình ảnh không hoạt động và không thiết yếu trong một số trường hợp được quy định.
- Thành phần giao diện không hoạt động (inactive) theo phạm vi ngoại lệ của tiêu chí.

Không nên dựa vào ngoại lệ để làm chữ nội dung, nhãn hoặc điều khiển khó nhìn. Mục tiêu thiết kế tốt thường cao hơn mức tối thiểu.

## 5. Cách tính độ chói tương đối

WCAG sử dụng độ chói tương đối của màu sRGB. Để tính, cần chuyển mỗi kênh màu đỏ, xanh lá và xanh dương từ giá trị sRGB sang dạng tuyến tính.

### 5.1. Chuẩn hóa giá trị màu

Với mỗi kênh màu 8-bit từ 0 đến 255, chia cho 255 để đưa về khoảng 0 đến 1, gọi là `c`.

Chuyển sang giá trị tuyến tính:

\[
c_{lin}=\begin{cases}
\frac{c}{12.92}, & c \leq 0.04045 \\
\left(\frac{c+0.055}{1.055}\right)^{2.4}, & c > 0.04045
\end{cases}
\]

### 5.2. Tính độ chói tương đối

Sau khi chuyển ba kênh sang tuyến tính:

\[
L=0.2126R_{lin}+0.7152G_{lin}+0.0722B_{lin}
\]

Hệ số thể hiện mức đóng góp của từng kênh vào độ chói tương đối theo công thức WCAG.

### 5.3. Tính contrast ratio

Sắp xếp hai màu theo độ chói, rồi áp dụng:

\[
CR=\frac{L_{max}+0.05}{L_{min}+0.05}
\]

Ví dụ, màu chữ đen trên nền trắng có độ tương phản 21:1. Màu xám trung bình trên nền trắng có tỷ lệ thấp hơn; cần dùng công cụ để kiểm tra chính xác thay vì ước lượng bằng mắt.

### 5.4. Alpha transparency và nền ảnh

Nếu màu có độ trong suốt, phải xác định màu cuối cùng sau khi hòa trộn với nền rồi mới tính contrast. Chữ đặt trên ảnh cần được kiểm tra trên các vùng ảnh mà chữ có thể phủ lên, không chỉ kiểm tra màu chữ với một màu nền giả định.

Các giải pháp thường dùng:

- Thêm lớp nền đặc hoặc bán trong suốt phía sau chữ.
- Đặt chữ trên vùng ảnh có độ sáng ổn định.
- Dùng gradient overlay đã kiểm tra ở các kích thước màn hình.
- Không đặt text trực tiếp trên vùng ảnh biến động mà không có nền bảo đảm.

## 6. Kiểm tra màu trong các trạng thái giao diện

Không chỉ kiểm tra màu chữ ở trạng thái bình thường. Các trạng thái hover, focus, active, selected, error và disabled cũng cần được đánh giá theo tiêu chí phù hợp.

### 6.1. Văn bản thân bài và văn bản phụ

Đừng làm chữ phụ quá nhạt chỉ để tạo cảm giác nhẹ. Ngày đăng, mô tả ảnh, thông tin giá, nhãn trạng thái hoặc chú thích có thể vẫn cần đọc được.

### 6.2. Placeholder và label

Placeholder không nên thay thế label. Placeholder thường có màu nhạt và biến mất khi người dùng nhập; nếu dùng làm chỉ dẫn duy nhất, người dùng có thể quên nội dung cần nhập.

Ví dụ tốt hơn:

```html
<label for="email">Địa chỉ email</label>
<input id="email" name="email" type="email" autocomplete="email">
```

Nếu có placeholder, vẫn giữ label hiển thị hoặc accessible name rõ ràng.

### 6.3. Link trong đoạn văn

Không chỉ dựa vào khác biệt màu để phân biệt liên kết với văn bản xung quanh. Có thể dùng gạch chân hoặc một dấu hiệu bổ sung rõ ràng.

```css
article a {
  color: #174ea6;
  text-decoration: underline;
  text-underline-offset: 0.15em;
}
```

Kiểm tra cả màu link, màu nền và trạng thái focus/visited theo thiết kế.

### 6.4. Nút và điều khiển

Kiểm tra chữ trên nút, nền nút, viền cần thiết và trạng thái focus. Với biểu tượng không có chữ, cần accessible name phù hợp và biểu tượng phải dễ nhận biết.

### 6.5. Biểu đồ và trạng thái dữ liệu

Không dùng duy nhất màu đỏ/xanh để biểu thị tăng/giảm hoặc đạt/không đạt. Bổ sung nhãn, ký hiệu, pattern, vị trí hoặc văn bản giải thích. Đảm bảo các đường biểu đồ quan trọng đủ tương phản với nền và với những đường liền kề cần phân biệt.

### 6.6. Màu sắc không phải dấu hiệu duy nhất

WCAG 1.4.1 Use of Color yêu cầu không dùng màu sắc làm phương tiện trực quan duy nhất để truyền tải thông tin, chỉ ra hành động, yêu cầu phản hồi hoặc phân biệt thành phần.

Ví dụ không tốt: biểu mẫu chỉ viền đỏ ở trường lỗi nhưng không có thông báo.

Ví dụ tốt hơn: viền đỏ, biểu tượng lỗi và thông báo “Vui lòng nhập địa chỉ email hợp lệ” được liên kết với trường nhập.

## 7. Xây dựng bảng màu có thể tiếp cận

Thiết kế hệ thống màu theo vai trò giúp kiểm soát nhất quán giữa các template.

### 7.1. Đặt token màu theo mục đích

Ví dụ CSS:

```css
:root {
  --color-text: #1f2937;
  --color-text-muted: #4b5563;
  --color-surface: #ffffff;
  --color-surface-subtle: #f3f4f6;
  --color-link: #174ea6;
  --color-primary: #1d4ed8;
  --color-on-primary: #ffffff;
  --color-border: #6b7280;
  --color-danger: #b42318;
  --color-success: #166534;
}

body {
  color: var(--color-text);
  background: var(--color-surface);
}

a {
  color: var(--color-link);
}

.button-primary {
  color: var(--color-on-primary);
  background: var(--color-primary);
}
```

Đây là bộ token minh họa; vẫn cần đo contrast của từng cặp màu thực tế, bao gồm trạng thái hover, focus, disabled và các nền thay thế.

### 7.2. Tạo ma trận kiểm tra màu

| Thành phần | Màu foreground | Màu background | Tiêu chí kiểm tra |
|---|---|---|---|
| Body text | Màu chữ chính | Surface chính | Văn bản thường 4.5:1 |
| Muted text | Chữ phụ | Nền thực tế | Văn bản thường 4.5:1 nếu truyền thông tin |
| Heading lớn | Chữ heading | Nền thực tế | 3:1 nếu đáp ứng định nghĩa large text; 4.5:1 nếu không |
| Button label | Chữ nút | Nền nút | Văn bản thường 4.5:1 hoặc large text 3:1 |
| Input border | Viền điều khiển | Nền liền kề | 3:1 khi viền cần để nhận diện component |
| Focus indicator | Dấu focus | Màu liền kề | Kiểm tra rõ ràng và tiêu chí focus liên quan |
| Chart line | Đường dữ liệu | Nền biểu đồ | 3:1 nếu cần để hiểu đồ họa |

### 7.3. Kiểm tra dark mode

Không thể chỉ đảo trắng thành đen rồi cho rằng mọi cặp màu vẫn đạt. Kiểm tra lại:

- Chữ chính và chữ phụ.
- Link và visited link.
- Nền card, modal và menu.
- Border và divider có ý nghĩa.
- Focus ring.
- Biểu đồ, trạng thái lỗi và thành công.
- Ảnh hoặc video có overlay chữ.

### 7.4. Kiểm tra màu theo theme và trạng thái

Nếu website có theme theo khách hàng hoặc thị trường, mỗi bộ màu cần qua cùng quy trình kiểm tra. Không cho phép CMS tự chọn màu chữ và nền tùy ý mà không có giới hạn tương phản.

## 8. HTML ngữ nghĩa là gì?

HTML ngữ nghĩa (semantic HTML) dùng phần tử HTML theo đúng vai trò của nội dung hoặc hành động. Trình duyệt và công nghệ hỗ trợ có thể dựa vào ngữ nghĩa để tạo accessibility tree, tên, vai trò và trạng thái cho từng phần tử.

Ví dụ:

- `<h1>` đến `<h6>` cho tiêu đề theo cấp bậc.
- `<nav>` cho vùng điều hướng.
- `<main>` cho nội dung chính.
- `<article>` cho nội dung độc lập.
- `<section>` cho nhóm nội dung có chủ đề.
- `<a href>` cho điều hướng.
- `<button>` cho hành động.
- `<form>`, `<label>`, `<input>` cho biểu mẫu.
- `<ul>`, `<ol>`, `<li>` cho danh sách.
- `<table>`, `<th>`, `<td>` cho dữ liệu dạng bảng.

### 8.1. Semantic HTML giúp điều gì?

- Người dùng trình đọc màn hình có thể điều hướng theo heading, landmark, link và form.
- Bàn phím có thể sử dụng các điều khiển native theo hành vi chuẩn.
- Trình duyệt có thể cung cấp hành vi mặc định phù hợp.
- Code dễ đọc, bảo trì và kiểm thử hơn.
- Cấu trúc tài liệu rõ ràng giúp công cụ xử lý nội dung có ngữ cảnh hơn.

### 8.2. Không dùng phần tử theo hình thức thay vì ý nghĩa

Không dùng `<div>` cho mọi thứ chỉ vì dễ tạo CSS. Một `div` không tự mang vai trò điều hướng, liên kết hoặc nút. Nếu phần tử có chức năng cụ thể, hãy dùng phần tử phù hợp trước khi cân nhắc ARIA.

### 8.3. HTML ngữ nghĩa không thay thế nội dung tốt

Một trang có heading đúng cấp nhưng tiêu đề mơ hồ vẫn khó hiểu. Một link có thẻ `<a>` nhưng văn bản “xem thêm” lặp lại không rõ đích đến vẫn khó điều hướng. Ngữ nghĩa phải đi cùng nội dung mô tả chính xác.

## 9. Cấu trúc heading và thứ bậc nội dung

Heading giúp chia nội dung thành các phần có thứ bậc. Người dùng có thể quét trang bằng tiêu đề hoặc dùng trình đọc màn hình để nhảy giữa các heading.

### 9.1. Dùng heading theo cấp bậc

Ví dụ:

```html
<main>
  <h1>Hướng dẫn chọn máy lọc không khí</h1>

  <section>
    <h2>Chọn công suất theo diện tích phòng</h2>
    <p>...</p>

    <h3>Phòng ngủ nhỏ</h3>
    <p>...</p>
  </section>

  <section>
    <h2>Chọn loại bộ lọc</h2>
    <p>...</p>
  </section>
</main>
```

### 9.2. Không chọn heading chỉ vì kiểu chữ

Không dùng `<h3>` chỉ vì mặc định font nhỏ hơn `<h2>`. Dùng CSS để định dạng; chọn heading theo cấu trúc nội dung.

### 9.3. Tránh nhảy cấp tùy tiện

Thông thường, một phần con của `h2` nên dùng `h3`; phần con của `h3` dùng `h4`. Không cần máy móc phải có đủ mọi cấp, nhưng không nên chọn cấp chỉ theo kích thước trực quan.

### 9.4. Tiêu đề phải mô tả nội dung

Heading như “Thông tin”, “Khác” hoặc “Xem thêm” có thể quá chung chung nếu không có ngữ cảnh. Ưu tiên tiêu đề giúp người đọc dự đoán nội dung phần tiếp theo.

### 9.5. Một H1 có phải yêu cầu tuyệt đối?

Một trang thường nên có một tiêu đề chính rõ ràng, thường được đánh dấu bằng H1. HTML cho phép nhiều H1 trong một số cấu trúc, nhưng với website nội dung thông thường, một H1 mô tả chủ đề chính giúp quản lý nội dung và kiểm tra dễ hơn. Không nên tuyên bố rằng số lượng H1 tự nó quyết định thứ hạng.

## 10. Landmark và bố cục trang

Landmark giúp người dùng công nghệ hỗ trợ nhảy đến vùng quan trọng mà không phải nghe hoặc duyệt toàn bộ nội dung tuần tự.

### 10.1. Các landmark phổ biến

| Phần tử | Vai trò |
|---|---|
| `<header>` | Vùng đầu trang hoặc đầu một phần nội dung |
| `<nav>` | Vùng điều hướng |
| `<main>` | Nội dung chính của trang |
| `<aside>` | Nội dung liên quan hoặc phụ |
| `<footer>` | Vùng chân trang hoặc chân một phần nội dung |
| `<form>` | Vùng biểu mẫu có thể tạo landmark khi có accessible name |

Ví dụ:

```html
<header>
  <a href="/" aria-label="Trang chủ Example">Example</a>
  <nav aria-label="Điều hướng chính">
    <a href="/san-pham/">Sản phẩm</a>
    <a href="/kien-thuc/">Kiến thức</a>
  </nav>
</header>

<main id="main-content">
  <h1>Kiến thức SEO</h1>
  <article>
    <h2>Hướng dẫn tối ưu nội dung</h2>
    <p>...</p>
  </article>
</main>

<footer>
  <p>© Example</p>
</footer>
```

### 10.2. Một trang thường chỉ nên có một main landmark

Không dùng nhiều `<main>` hiển thị đồng thời cho các vùng nội dung chính độc lập. Phần tử main nên chứa nội dung trung tâm của trang, không bao gồm header/footer lặp lại hoặc điều hướng chính.

### 10.3. Đặt tên cho nhiều vùng nav

Nếu trang có nhiều vùng điều hướng, ví dụ menu chính và mục lục bài viết, hãy đặt tên để người dùng phân biệt:

```html
<nav aria-label="Điều hướng chính">...</nav>
<nav aria-label="Mục lục bài viết">...</nav>
```

Không gắn `aria-label` tràn lan cho mọi phần tử. Dùng khi tên giúp phân biệt landmark hoặc điều khiển.

### 10.4. Skip link

Skip link cho phép người dùng bàn phím bỏ qua menu lặp lại và đến nội dung chính:

```html
<a class="skip-link" href="#main-content">Bỏ qua điều hướng, đến nội dung chính</a>
```

Liên kết cần hiển thị rõ khi focus và đích `id` phải tồn tại. Đây là cải thiện nhỏ nhưng hữu ích cho trang có menu dài.

## 11. Dùng link và button đúng vai trò

Liên kết và nút có vẻ giống nhau về hình thức nhưng mang ý nghĩa khác nhau.

### 11.1. Anchor dùng để điều hướng

```html
<a href="/dich-vu/seo/">Tìm hiểu dịch vụ SEO</a>
```

Anchor có `href` cung cấp URL đích, hỗ trợ mở tab mới, sao chép liên kết, menu ngữ cảnh và crawler khám phá URL.

### 11.2. Button dùng để thực hiện hành động

```html
<button type="button" aria-expanded="false" aria-controls="filter-panel">
  Mở bộ lọc
</button>
```

Button phù hợp cho hành động như mở modal, gửi form, bật/tắt panel hoặc thêm mục vào giỏ hàng.

### 11.3. Không dùng `div` giả làm button

```html
<!-- Không nên -->
<div onclick="submitOrder()">Đặt hàng</div>
```

Phần tử này không có hành vi bàn phím và vai trò button mặc định. Dùng `<button>` để nhận hành vi native và khả năng truy cập phù hợp.

### 11.4. Văn bản liên kết cần mô tả đích đến

Không nên lặp “nhấn vào đây” hoặc “xem thêm” cho nhiều link không có ngữ cảnh. Dùng văn bản mô tả:

```html
<a href="/kien-thuc/kiem-tra-core-web-vitals/">
  Xem hướng dẫn kiểm tra Core Web Vitals
</a>
```

Nếu thiết kế bắt buộc dùng biểu tượng, cung cấp accessible name cho link hoặc button và tránh tên lặp không có ý nghĩa.

## 12. Form và điều khiển nhập liệu

Biểu mẫu cần có nhãn rõ, thứ tự đọc hợp lý và thông báo lỗi có thể nhận biết.

### 12.1. Gắn label với input

```html
<label for="phone">Số điện thoại</label>
<input id="phone" name="phone" type="tel" autocomplete="tel">
```

`for` của label phải khớp `id` của input. Placeholder có thể bổ sung ví dụ nhưng không thay thế label.

### 12.2. Nhóm trường liên quan

```html
<fieldset>
  <legend>Phương thức liên hệ</legend>

  <label>
    <input type="radio" name="contact" value="email">
    Email
  </label>

  <label>
    <input type="radio" name="contact" value="phone">
    Điện thoại
  </label>
</fieldset>
```

`fieldset` và `legend` giúp công nghệ hỗ trợ hiểu các lựa chọn thuộc cùng một nhóm.

### 12.3. Thông báo lỗi

Khi input sai, cần mô tả vấn đề bằng văn bản và liên kết thông báo với trường tương ứng:

```html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error"
>
<p id="email-error">Vui lòng nhập địa chỉ email hợp lệ.</p>
```

Không chỉ đổi viền sang màu đỏ. Cần thông báo rõ cách sửa và đưa focus đến vị trí phù hợp khi hiển thị lỗi tổng hợp.

### 12.4. Không thay đổi thứ tự tab một cách khó hiểu

Thứ tự focus bàn phím nên theo thứ tự đọc và thứ tự thị giác hợp lý. Tránh dùng `tabindex` dương để tự tạo thứ tự riêng. Thường dùng thứ tự DOM tự nhiên và `tabindex="0"` chỉ khi cần đưa một phần tử tùy biến vào thứ tự focus.

## 13. Danh sách, bảng và nội dung có cấu trúc

### 13.1. Danh sách

Dùng `<ul>` cho danh sách không theo thứ tự và `<ol>` cho danh sách có thứ tự:

```html
<ol>
  <li>Kiểm tra màu chữ và nền.</li>
  <li>Đo contrast ratio.</li>
  <li>Kiểm tra trạng thái focus và lỗi.</li>
</ol>
```

Không dùng dấu gạch ngang hoặc ký tự trang trí trong một đoạn để giả lập danh sách nếu cấu trúc danh sách có ý nghĩa.

### 13.2. Bảng dữ liệu

Với bảng dữ liệu, dùng caption và header cell:

```html
<table>
  <caption>Ngưỡng tương phản WCAG cho văn bản</caption>
  <thead>
    <tr>
      <th scope="col">Loại văn bản</th>
      <th scope="col">WCAG AA</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Văn bản thường</th>
      <td>4.5:1</td>
    </tr>
    <tr>
      <th scope="row">Văn bản lớn</th>
      <td>3:1</td>
    </tr>
  </tbody>
</table>
```

Không dùng table để dàn trang. Với bảng phức tạp có nhiều nhóm header, cần thiết kế quan hệ header/data rõ và kiểm thử bằng trình đọc màn hình.

### 13.3. Bảng rộng trên mobile

Nếu bảng cần cuộn ngang, chỉ giới hạn vùng bảng thay vì làm toàn bộ trang tràn ngang. Có thể thêm nhãn hoặc hướng dẫn cho vùng cuộn và bảo đảm bàn phím có thể truy cập nội dung.

```html
<div class="table-scroll" role="region" aria-label="Bảng so sánh sản phẩm" tabindex="0">
  <table>...</table>
</div>
```

Chỉ dùng `role="region"` và `tabindex="0"` khi vùng cuộn thực sự cần được đưa vào thứ tự focus; tránh tạo quá nhiều vùng focus không cần thiết.

## 14. Ảnh, alt text và nội dung phi văn bản

Văn bản thay thế giúp truyền đạt mục đích hoặc thông tin của ảnh cho người không nhìn thấy ảnh.

### 14.1. Ảnh mang thông tin

Alt cần truyền tải thông tin quan trọng mà ảnh cung cấp trong ngữ cảnh.

```html
<img
  src="/images/so-do-kiem-tra-seo.png"
  alt="Sơ đồ gồm ba bước: kiểm tra crawl, xác minh indexing và đo hiệu quả tìm kiếm"
>
```

Không cần bắt đầu bằng “Hình ảnh của” nếu ngữ cảnh đã rõ. Không nhồi từ khóa vào alt.

### 14.2. Ảnh trang trí

Ảnh chỉ có vai trò trang trí nên dùng alt rỗng để trình đọc màn hình bỏ qua:

```html
<img src="/images/decorative-shape.svg" alt="">
```

Không bỏ thuộc tính `alt` nếu ảnh là phần tử nội dung; thiếu alt có thể khiến screen reader đọc tên file hoặc URL.

### 14.3. Ảnh là liên kết hoặc nút

Nếu ảnh nằm trong link và là nội dung duy nhất của link, alt nên mô tả đích đến hoặc hành động của liên kết, không chỉ mô tả hình dạng.

```html
<a href="/san-pham/airpure-a300/">
  <img src="/images/airpure-a300.jpg" alt="Xem máy lọc không khí AirPure A300">
</a>
```

### 14.4. Biểu đồ và hình phức tạp

Với biểu đồ, alt ngắn có thể nêu chủ đề, còn dữ liệu và kết luận chính nên có trong văn bản gần đó hoặc bảng dữ liệu tương đương. Không cố nhét toàn bộ dữ liệu phức tạp vào một alt dài.

### 14.5. Nội dung âm thanh/video

Video có lời nói cần phụ đề khi phù hợp; nội dung âm thanh cần transcript. Nếu video truyền tải thông tin thị giác quan trọng không được nói ra, có thể cần mô tả âm thanh hoặc văn bản tương đương.

## 15. Ngôn ngữ tài liệu và nội dung đa ngôn ngữ

Khai báo ngôn ngữ chính của trang trong phần tử `html`:

```html
<html lang="vi">
```

Nếu trang có đoạn ngôn ngữ khác, có thể đánh dấu riêng:

```html
<p>Thuật ngữ tiếng Anh: <span lang="en">Search intent</span>.</p>
```

Khai báo ngôn ngữ giúp trình đọc màn hình chọn cách phát âm phù hợp. Với website đa ngôn ngữ, cần đảm bảo `lang`, URL, nội dung và hreflang không mâu thuẫn.

Không khai báo `lang="en"` cho toàn trang tiếng Việt chỉ vì một số thuật ngữ chuyên ngành dùng tiếng Anh. Ngược lại, không đánh dấu từng từ mượn nếu không cần thiết; tập trung vào đoạn thực sự chuyển ngôn ngữ.

## 16. Accessible name, role, state và ARIA

Trình đọc màn hình thường cần biết một điều khiển có tên gì, vai trò gì và đang ở trạng thái nào.

- **Name:** tên người dùng nghe được, ví dụ “Tìm kiếm”.
- **Role:** vai trò như button, link, checkbox hoặc textbox.
- **State:** trạng thái như checked, expanded, selected hoặc disabled.

### 16.1. Ưu tiên HTML native

```html
<button type="button" aria-expanded="false" aria-controls="site-menu">
  Mở menu
</button>
```

Phần tử button đã có role và hành vi bàn phím mặc định. ARIA bổ sung trạng thái mở/đóng và quan hệ với vùng menu.

### 16.2. Không dùng ARIA để sửa HTML sai nếu có phần tử native

Nếu có thể dùng `<button>`, không nên dùng `<div role="button">` rồi tự viết lại mọi hành vi bàn phím. ARIA bổ sung ngữ nghĩa nhưng không tự tạo hành vi.

### 16.3. Không gán role mâu thuẫn

Không đặt role không phù hợp lên phần tử native. Kiểm tra role, accessible name và state trong Accessibility pane của DevTools.

### 16.4. Focus phải nhìn thấy được

Người dùng bàn phím cần biết vị trí focus hiện tại. Không xóa outline mà không cung cấp dấu hiệu thay thế đủ rõ.

```css
:focus-visible {
  outline: 3px solid #174ea6;
  outline-offset: 3px;
}
```

Kiểm tra focus trên cả nền sáng/tối, trong modal, menu và vùng có overflow. Đảm bảo focus không bị che bởi sticky header hoặc thanh điều hướng cố định.

## 17. Kiểm tra bằng công cụ và thao tác thủ công

Không công cụ đơn lẻ nào có thể chứng minh một website hoàn toàn dễ tiếp cận. Cần kết hợp kiểm tra tự động và đánh giá bằng người dùng.

### 17.1. Công cụ kiểm tra tương phản

Có thể dùng:

- WebAIM Contrast Checker.
- Colour Contrast Analyser.
- Chrome DevTools color picker và contrast information.
- axe DevTools hoặc Lighthouse để phát hiện một số vấn đề tương phản có thể tự động nhận diện.

Nhập foreground/background đúng trạng thái thực tế. Với text trên ảnh hoặc gradient, kiểm tra những vùng có contrast thấp nhất mà chữ có thể xuất hiện.

### 17.2. Công cụ kiểm tra cấu trúc và accessibility

- Lighthouse Accessibility audit.
- axe DevTools.
- WAVE Evaluation Tool.
- Accessibility pane trong Chrome DevTools.
- HTML validator để phát hiện một số lỗi cấu trúc.

Công cụ tự động có thể phát hiện thiếu label, contrast rõ ràng, heading hoặc landmark ở một số trường hợp, nhưng không đánh giá đầy đủ chất lượng văn bản, thứ tự đọc hoặc tính dễ hiểu.

### 17.3. Kiểm thử bàn phím

Thử thao tác mà không dùng chuột:

1. Nhấn `Tab` để đi qua các liên kết và điều khiển.
2. Nhấn `Shift+Tab` để quay lại.
3. Dùng `Enter` để kích hoạt link hoặc button theo hành vi chuẩn.
4. Dùng `Space` cho button, checkbox hoặc điều khiển phù hợp.
5. Dùng phím mũi tên trong widget có mô hình bàn phím riêng như radio group hoặc tablist.
6. Đóng modal bằng nút đóng hoặc phím `Escape` nếu thiết kế hỗ trợ.
7. Xác nhận focus không bị mất hoặc mắc kẹt ngoài ý muốn.

### 17.4. Kiểm thử trình đọc màn hình

Thử ít nhất một tổ hợp trình đọc màn hình và trình duyệt phổ biến trong nhóm người dùng mục tiêu, ví dụ NVDA với Firefox/Chrome hoặc VoiceOver với Safari. Kiểm tra:

- Tên trang và ngôn ngữ.
- Heading outline.
- Landmark.
- Tên link và button.
- Label và thông báo lỗi của form.
- Bảng dữ liệu và quan hệ header/cell.
- Trạng thái mở/đóng và thông báo nội dung động.

### 17.5. Kiểm thử trên thiết bị mobile

- Dùng viewport hẹp và thiết bị thật khi có thể.
- Kiểm tra chữ ở cỡ mặc định và zoom.
- Kiểm tra contrast ngoài trời hoặc độ sáng màn hình thấp nếu phù hợp.
- Kiểm tra bàn phím ảo không che trường nhập.
- Kiểm tra menu, modal, cookie banner và sticky controls.
- Thử xoay màn hình và thay đổi kích thước chữ.

## 18. Quy trình audit một template trang

### Bước 1: Chọn template đại diện

Chọn các mẫu có cấu trúc khác nhau như bài viết, danh mục, sản phẩm, form liên hệ và trang dịch vụ. Một template lỗi có thể ảnh hưởng hàng trăm URL.

### Bước 2: Kiểm tra readability

Đánh giá cỡ chữ, line height, chiều rộng nội dung, khoảng cách đoạn, heading, danh sách, bảng và reflow trên mobile.

### Bước 3: Kiểm tra contrast

Đo các cặp foreground/background của body text, muted text, link, button, input, focus, error, chart và nội dung trên ảnh.

### Bước 4: Kiểm tra semantic structure

Kiểm tra `lang`, title, H1–H6, landmarks, link, button, form, list, table, alt và accessible name.

### Bước 5: Kiểm tra tương tác

Điều hướng bằng bàn phím, phóng to, dùng screen reader và thử các trạng thái loading/error/expanded.

### Bước 6: Ghi nhận lỗi theo mức độ

Ghi URL/template, thành phần, tiêu chí, ảnh chụp hoặc bước tái hiện, mức ảnh hưởng và đề xuất sửa. Ưu tiên lỗi chặn nội dung hoặc hành động chính trước lỗi trang trí.

### Bước 7: Sửa ở design system hoặc component dùng chung

Nếu nhiều trang dùng chung một button, form field hoặc typography token, sửa tại component gốc để giảm lỗi lặp. Kiểm tra lại các theme và trạng thái phụ thuộc.

### Bước 8: Kiểm tra regression

Chạy lại công cụ tự động, kiểm tra thủ công và thử các template liên quan. Đảm bảo thay đổi CSS không làm hỏng bố cục, focus hoặc nội dung trên mobile.

## 19. Ma trận lỗi và hướng xử lý

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Chữ mờ trên nền sáng | Contrast thấp | Chọn màu chữ đậm hơn hoặc nền khác và đo lại |
| Link chỉ khác màu | Dùng màu làm dấu hiệu duy nhất | Thêm underline hoặc dấu hiệu trực quan khác |
| Text trên ảnh khó đọc | Ảnh có vùng sáng/tối thay đổi | Thêm nền/overlay ổn định và kiểm tra nhiều viewport |
| Chữ bị cắt khi zoom | Container có height cố định/overflow hidden | Dùng chiều cao linh hoạt, cho phép nội dung mở rộng |
| Cuộn ngang toàn trang trên mobile | Thành phần rộng hơn viewport | Reflow, giới hạn ảnh, xử lý bảng và code block riêng |
| Heading outline lộn xộn | Chọn heading theo kích thước | Sắp xếp lại cấp heading, dùng CSS để định dạng |
| Nút không dùng được bằng bàn phím | Dùng div/span có click handler | Dùng button native hoặc triển khai đầy đủ widget pattern |
| Link không có tên rõ | Link chỉ có icon hoặc “xem thêm” lặp | Thêm accessible name hoặc văn bản mô tả đích đến |
| Form không đọc được label | Placeholder thay label | Gắn label với input bằng `for`/`id` |
| Trình đọc màn hình phát âm sai | Thiếu hoặc sai `lang` | Khai báo ngôn ngữ tài liệu và đoạn khác ngôn ngữ |
| Focus không nhìn thấy | Xóa outline hoặc focus bị che | Thêm focus indicator rõ và kiểm tra sticky element |
| Bảng khó hiểu | Thiếu caption/header scope | Dùng caption, th, scope và cấu trúc header phù hợp |

## 20. Ví dụ thực tế: audit trang sản phẩm mobile

Một trang sản phẩm có các vấn đề:

- Nội dung mô tả dùng chữ xám nhạt trên nền trắng.
- Link “Thông số”, “Bảo hành” và “Đánh giá” chỉ khác màu, không gạch chân.
- Giá và trạng thái còn hàng chỉ phân biệt bằng màu xanh/đỏ.
- Tên sản phẩm được đánh dấu bằng `<div class="title">` thay vì heading.
- Nút “Thêm vào giỏ” là `<span onclick="addToCart()">`.
- Trường chọn số lượng không có label.
- Ảnh sản phẩm chính không có alt.
- Khi zoom 200%, phần mô tả bị cắt do chiều cao card cố định.

### 20.1. Phân tích

- Chữ xám nhạt có thể không đạt contrast 4.5:1.
- Link thiếu dấu hiệu ngoài màu có thể khó nhận biết với người mù màu.
- Trạng thái chỉ dùng màu vi phạm nguyên tắc không truyền đạt bằng màu duy nhất.
- Tiêu đề không có ngữ nghĩa heading nên khó điều hướng theo heading.
- Span không có hành vi button mặc định và khó dùng bằng bàn phím.
- Input thiếu label làm tên trường không rõ.
- Ảnh sản phẩm mang thông tin nhưng thiếu văn bản thay thế.
- Chiều cao cố định làm mất nội dung khi phóng to.

### 20.2. Cách sửa minh họa

```html
<main>
  <article>
    <h1>Máy lọc không khí AirPure A300</h1>

    <p class="product-price">Giá: 3.990.000 ₫</p>
    <p class="stock-status">Còn hàng</p>

    <img
      src="/images/airpure-a300.jpg"
      alt="Máy lọc không khí AirPure A300 nhìn từ phía trước"
      width="800"
      height="800"
    >

    <nav aria-label="Thông tin sản phẩm">
      <a href="#specifications">Thông số kỹ thuật</a>
      <a href="#warranty">Chính sách bảo hành</a>
      <a href="#reviews">Đánh giá của khách hàng</a>
    </nav>

    <label for="quantity">Số lượng</label>
    <input id="quantity" name="quantity" type="number" min="1" value="1">

    <button type="button">Thêm vào giỏ hàng</button>

    <section id="specifications">
      <h2>Thông số kỹ thuật</h2>
      <p>...</p>
    </section>

    <section id="warranty">
      <h2>Chính sách bảo hành</h2>
      <p>...</p>
    </section>

    <section id="reviews">
      <h2>Đánh giá của khách hàng</h2>
      <p>...</p>
    </section>
  </article>
</main>
```

Trong sản phẩm thật, button cần được nối với logic giỏ hàng và cập nhật trạng thái accessible sau thao tác. Ví dụ tập trung vào cấu trúc; không phải đoạn code hoàn chỉnh cho thương mại điện tử.

### 20.3. Cách xác minh

1. Đo contrast của body text, giá, link, trạng thái và button.
2. Kiểm tra trạng thái còn hàng bằng chữ hoặc biểu tượng, không chỉ màu.
3. Dùng Tab/Enter/Space để thao tác menu, input và button.
4. Kiểm tra heading outline và landmark.
5. Dùng screen reader để nghe tên sản phẩm, ảnh, input và hành động.
6. Zoom 200% và kiểm tra ở chiều rộng 320 CSS px.
7. Xác nhận nội dung không bị cắt và không có cuộn ngang toàn trang.

## 21. Ưu tiên sửa lỗi theo tác động

Không phải lỗi nào cũng có mức độ ảnh hưởng như nhau. Có thể ưu tiên:

| Mức | Ví dụ | Hành động |
|---|---|---|
| P0 – Chặn nhiệm vụ chính | Người dùng không thể gửi form, mua hàng hoặc truy cập nội dung do điều khiển không hoạt động | Sửa ngay, kiểm tra luồng chính trên template liên quan |
| P1 – Ảnh hưởng lớn | Contrast chữ chính không đạt, focus bị mất, menu không dùng được bằng bàn phím | Ưu tiên cao, sửa design system/component dùng chung |
| P2 – Ảnh hưởng một phần | Heading outline khó hiểu, bảng mobile khó sử dụng, link thiếu mô tả | Lập kế hoạch sửa theo template và nội dung |
| P3 – Cải thiện | Khoảng cách, typography hoặc chi tiết trang trí chưa tối ưu nhưng không cản trở nhiệm vụ | Đưa vào backlog thiết kế và kiểm tra regression |

Đây là khung ưu tiên vận hành. Mức độ thực tế cần dựa trên người dùng bị ảnh hưởng, nhiệm vụ bị chặn và phạm vi template.

## 22. Checklist kiểm tra tính dễ đọc, tương phản và HTML ngữ nghĩa

### Tính dễ đọc và mobile

- [ ] Cỡ chữ thân bài đủ đọc và tôn trọng cài đặt font của người dùng.
- [ ] Line height và khoảng cách đoạn giúp phân biệt nội dung.
- [ ] Chiều rộng dòng phù hợp với văn bản dài.
- [ ] Không dùng chữ in hoa hoặc chữ nghiêng cho đoạn dài ngoài chủ đích.
- [ ] Trang reflow ở chiều rộng 320 CSS px, trừ nội dung cần hai chiều.
- [ ] Zoom 200% không làm mất nội dung hoặc chức năng.
- [ ] Text spacing có thể tăng mà nội dung không bị cắt.
- [ ] Không có cuộn ngang toàn trang không cần thiết.

### Tương phản và màu sắc

- [ ] Văn bản thường đạt ít nhất 4.5:1 theo WCAG AA.
- [ ] Văn bản lớn đạt ít nhất 3:1.
- [ ] Thành phần giao diện/đồ họa cần nhận diện đạt 3:1 khi tiêu chí áp dụng.
- [ ] Chữ trên ảnh/gradient được kiểm tra ở mọi vùng liên quan.
- [ ] Placeholder không thay thế label và đủ dễ đọc.
- [ ] Link có dấu hiệu ngoài màu sắc.
- [ ] Trạng thái lỗi/thành công không chỉ được phân biệt bằng màu.
- [ ] Dark mode, hover, focus, selected và disabled được kiểm tra.

### Cấu trúc HTML

- [ ] Tài liệu có `lang` phù hợp.
- [ ] Heading phản ánh đúng thứ bậc nội dung.
- [ ] Có main landmark rõ ràng.
- [ ] Các vùng nav có tên khi cần phân biệt.
- [ ] Skip link hoạt động khi phù hợp.
- [ ] Link dùng anchor có `href` và mô tả đích đến.
- [ ] Hành động dùng button native.
- [ ] Form có label liên kết đúng với input.
- [ ] Danh sách và bảng dùng cấu trúc phù hợp.
- [ ] Ảnh có alt theo mục đích; ảnh trang trí dùng alt rỗng.
- [ ] Accessible name, role và state rõ ràng.
- [ ] Focus hiển thị và thứ tự bàn phím hợp lý.

### Kiểm thử

- [ ] Đã chạy công cụ tự động nhưng không xem đó là bằng chứng duy nhất.
- [ ] Đã đo contrast bằng công cụ.
- [ ] Đã thử điều hướng chỉ bằng bàn phím.
- [ ] Đã thử ít nhất một trình đọc màn hình phù hợp.
- [ ] Đã thử mobile, zoom và text spacing.
- [ ] Đã kiểm tra template dùng chung và trạng thái tương tác.
- [ ] Đã ghi lỗi, bước tái hiện, mức độ và kết quả sau sửa.

## 23. Bài tập tự kiểm tra

Một trang bài viết trên mobile có các thông tin sau:

| Thành phần | Hiện trạng |
|---|---|
| Body text | `#999999` trên nền `#FFFFFF`, cỡ 14 CSS px |
| Link | Màu xanh nhạt, không underline và không có dấu hiệu khác |
| Heading chính | Một `div` có class `page-title` |
| Nội dung chính | Được đặt trong nhiều `div`, không có main landmark |
| Menu | Các mục là `span` có click handler |
| Form đăng ký | Input chỉ có placeholder “Email của bạn” |
| Trạng thái lỗi | Chỉ đổi viền input sang màu đỏ |
| Ảnh minh họa | Ảnh trang trí và ảnh biểu đồ đều không có alt |
| Bố cục | Card mô tả có `height: 72px; overflow: hidden` |

**Yêu cầu:**

1. Phân loại vấn đề readability, contrast, semantic HTML và keyboard accessibility.
2. Xác định các cặp màu cần đo và tiêu chí tương phản tương ứng.
3. Đề xuất cấu trúc HTML cho heading, main, navigation và form.
4. Phân biệt alt cho ảnh trang trí và ảnh biểu đồ.
5. Nêu cách kiểm tra sau khi sửa trên mobile, zoom và trình đọc màn hình.

**Gợi ý tự đối chiếu:**

- Body text 14 px là văn bản thường; màu `#999999` trên trắng có contrast thấp hơn ngưỡng 4.5:1, cần chọn màu tối hơn và đo lại.
- Link cần thêm underline hoặc dấu hiệu không dựa riêng vào màu; kiểm tra contrast của link với nền.
- Dùng `<h1>` cho tiêu đề chính, `<main>` cho nội dung, `<nav>` cho điều hướng; các mục điều hướng dùng `<a href>`.
- Form cần `<label for>` liên kết với input. Khi lỗi, thêm thông báo văn bản và `aria-describedby`, không chỉ đổi viền đỏ.
- Ảnh trang trí dùng `alt=""`; biểu đồ cần alt ngắn mô tả chủ đề và phần dữ liệu/kết luận chính có văn bản hoặc bảng tương đương.
- Bỏ chiều cao cố định gây cắt nội dung; cho phép card mở rộng theo văn bản. Kiểm tra 320 CSS px, zoom 200%, tăng text spacing, bàn phím và screen reader.

### Câu hỏi củng cố

**Câu 1.** Văn bản thường cần contrast tối thiểu bao nhiêu theo WCAG AA?

**Gợi ý trả lời:** 4.5:1. Văn bản lớn cần ít nhất 3:1 theo AA.

**Câu 2.** Vì sao không nên dùng màu sắc làm dấu hiệu duy nhất cho lỗi form?

**Gợi ý trả lời:** Người dùng có thể không phân biệt được màu hoặc không nhận biết ý nghĩa màu. Cần thêm thông báo văn bản, biểu tượng hoặc dấu hiệu khác.

**Câu 3.** Vì sao `<a>` và `<button>` không nên thay thế cho nhau?

**Gợi ý trả lời:** Anchor điều hướng đến URL; button thực hiện hành động. Dùng đúng phần tử cung cấp hành vi bàn phím và ngữ nghĩa phù hợp.

**Câu 4.** Ảnh trang trí nên có alt như thế nào?

**Gợi ý trả lời:** Dùng `alt=""` để trình đọc màn hình bỏ qua ảnh không truyền tải thông tin.

**Câu 5.** Công cụ tự động báo không có lỗi có đủ chứng minh trang dễ tiếp cận không?

**Gợi ý trả lời:** Không. Cần kiểm thử thủ công với bàn phím, zoom, trình đọc màn hình, nội dung thực tế và các trạng thái tương tác.

## 24. Nguồn tham khảo

- **W3C – Web Content Accessibility Guidelines (WCAG) 2.2:** https://www.w3.org/TR/WCAG22/ — tiêu chí về contrast, reflow, text spacing, use of color, keyboard và cấu trúc.
- **W3C – Understanding Success Criterion 1.4.3 Contrast (Minimum):** https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html — ngưỡng contrast cho văn bản.
- **W3C – Understanding Success Criterion 1.4.11 Non-text Contrast:** https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html — contrast cho thành phần giao diện và đồ họa.
- **W3C – Understanding Success Criterion 1.4.10 Reflow:** https://www.w3.org/WAI/WCAG22/Understanding/reflow.html — nội dung reflow ở viewport hẹp.
- **W3C – Understanding Success Criterion 1.4.12 Text Spacing:** https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html — khả năng chịu thay đổi khoảng cách văn bản.
- **W3C WAI – Semantic Structure:** https://www.w3.org/WAI/fundamentals/accessibility-principles/ — nguyên tắc cấu trúc và khả năng truy cập nội dung web.
- **MDN – HTML elements reference:** https://developer.mozilla.org/en-US/docs/Web/HTML/Element — vai trò và cách dùng phần tử HTML.
- **MDN – ARIA:** https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA — accessible name, role, state và cách bổ sung ARIA.
- **WebAIM – Contrast Checker:** https://webaim.org/resources/contrastchecker/ — kiểm tra tỷ lệ tương phản foreground/background.
- **WAVE Web Accessibility Evaluation Tool:** https://wave.webaim.org/ — phát hiện một số vấn đề accessibility trong trang.

WCAG 2.2 là nguồn tham chiếu cho các ngưỡng và tiêu chí accessibility. Công cụ tự động chỉ hỗ trợ phát hiện; việc đánh giá cuối cùng cần xem ngữ cảnh, nội dung, tương tác và người dùng thực tế.

## Kết luận

Một trang mobile dễ sử dụng cần chữ đủ đọc, bố cục reflow hợp lý, khoảng cách rõ và màu sắc có tương phản phù hợp. Theo WCAG 2.2 AA, văn bản thường cần 4.5:1, văn bản lớn cần 3:1 và thành phần phi văn bản cần contrast 3:1 khi tiêu chí áp dụng. HTML ngữ nghĩa giúp người dùng và công nghệ hỗ trợ nhận biết heading, landmark, liên kết, nút, form, bảng và danh sách. Hãy kiểm tra cả màu, cấu trúc và hành vi: đo contrast, phóng to, dùng bàn phím, thử trình đọc màn hình và kiểm tra template trên mobile. Công cụ tự động hỗ trợ tìm lỗi, nhưng cần kiểm thử thủ công để xác nhận nội dung và chức năng thực sự dễ tiếp cận.
