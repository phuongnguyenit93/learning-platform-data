# Thiết kế trải nghiệm tiếp cận được bằng bàn phím và công nghệ hỗ trợ

Một website có trải nghiệm tiếp cận tốt cho phép người dùng tìm, đọc và hoàn thành tác vụ bằng nhiều cách tương tác khác nhau. Có người không dùng chuột; có người dùng bàn phím, công tắc, điều khiển giọng nói hoặc trình đọc màn hình; có người phóng to nội dung, dùng độ tương phản cao hoặc giảm chuyển động. Thiết kế cần bảo đảm các thành phần có thể nhận biết, vận hành và hiểu được trong những cách sử dụng đó.

Khả năng tiếp cận không phải lớp trang trí được thêm sau khi giao diện đã hoàn thành. Nó bắt đầu từ cấu trúc HTML có ngữ nghĩa, thứ tự nội dung hợp lý, tên gọi rõ ràng cho điều khiển, trạng thái focus nhìn thấy được và cách thông báo kết quả khi nội dung thay đổi. Những nền tảng này cũng giúp nội dung dễ đọc, liên kết dễ hiểu và cấu trúc trang rõ ràng với công cụ tìm kiếm. Tuy nhiên, khả năng tiếp cận không tự động bảo đảm thứ hạng SEO; mục tiêu trực tiếp là giúp người dùng thực hiện công việc và tiếp cận nội dung một cách công bằng.

Bài học này hướng dẫn thiết kế trải nghiệm bằng bàn phím và công nghệ hỗ trợ theo các nguyên tắc WCAG, dùng HTML semantic trước ARIA, xây dựng thứ tự focus, hiển thị và quản lý focus, đặt accessible name cho điều khiển, hỗ trợ trình đọc màn hình, tạo biểu mẫu và hộp thoại dễ dùng, kiểm tra trên thiết bị di động, rồi xác minh bằng quy trình kiểm thử thủ công và tự động.

## 1. Hiểu khả năng tiếp cận và nhóm người dùng

Khả năng tiếp cận web (web accessibility) là việc thiết kế và phát triển website để người dùng có các khả năng, thiết bị và phương thức tương tác khác nhau vẫn có thể nhận biết, hiểu, điều hướng và sử dụng nội dung.

### Người dùng có thể tương tác theo nhiều cách

Một số tình huống thường gặp:
- Người dùng chỉ sử dụng bàn phím hoặc thiết bị mô phỏng bàn phím.
- Người dùng sử dụng trình đọc màn hình để nghe tên, vai trò, trạng thái và nội dung.
- Người dùng phóng to chữ hoặc dùng chế độ reflow.
- Người dùng cần độ tương phản cao hoặc không phân biệt được một số màu.
- Người dùng giảm chuyển động vì nhạy cảm với animation.
- Người dùng điều khiển bằng giọng nói, công tắc hoặc thiết bị hỗ trợ khác.
- Người dùng có hạn chế vận động, thị giác, thính giác, nhận thức hoặc phối hợp nhiều dạng khuyết tật.
- Người dùng tạm thời bị hạn chế do chấn thương, môi trường ồn, ánh sáng mạnh hoặc chỉ có một tay để thao tác.

Không nên giả định một người dùng khuyết tật chỉ dùng một công nghệ. Có người vừa dùng phóng to màn hình vừa dùng bàn phím; có người dùng trình đọc màn hình trên điện thoại cảm ứng; có người chuyển đổi giữa chuột và bàn phím tùy tác vụ.

### Các nguyên tắc POUR

WCAG tổ chức yêu cầu theo bốn nguyên tắc:

| Nguyên tắc | Ý nghĩa | Ví dụ trong giao diện |
|---|---|---|
| Perceivable – Có thể nhận biết | Thông tin và thành phần có thể được cảm nhận | Alt text, phụ đề, tương phản, cấu trúc tiêu đề |
| Operable – Có thể vận hành | Thành phần có thể được điều khiển | Bàn phím, focus nhìn thấy, không bẫy bàn phím |
| Understandable – Có thể hiểu | Nội dung và cách hoạt động dễ hiểu, dự đoán được | Nhãn biểu mẫu, hướng dẫn lỗi, điều hướng nhất quán |
| Robust – Tương thích bền vững | Nội dung hoạt động với trình duyệt và công nghệ hỗ trợ | HTML semantic, tên/vai trò/trạng thái chính xác |

Một giao diện chỉ đẹp và hoạt động bằng chuột chưa đáp ứng đầy đủ bốn nguyên tắc.

### Khả năng tiếp cận liên quan tới SEO như thế nào?

Một số thực hành hỗ trợ đồng thời khả năng tiếp cận và khả năng hiểu nội dung:
- HTML semantic giúp xác định heading, landmark, link, button và form control.
- Văn bản liên kết mô tả giúp người dùng và crawler hiểu đích đến.
- Alt text phù hợp truyền đạt ý nghĩa ảnh khi ảnh không thể được nhìn thấy.
- Nội dung chính dạng văn bản có thể truy cập và đọc được.
- Cấu trúc tiêu đề logic giúp người dùng quét trang.
- Trang hoạt động trên thiết bị di động và khi phóng to hỗ trợ nhiều hoàn cảnh sử dụng.

Không nên tuyên bố rằng một điểm accessibility cụ thể sẽ trực tiếp làm tăng thứ hạng. Hãy xem đây là chất lượng nền tảng của website, trải nghiệm và khả năng tiếp cận nội dung.

## 2. Dùng WCAG làm khung thiết kế và kiểm thử

Web Content Accessibility Guidelines (WCAG) là bộ hướng dẫn được sử dụng rộng rãi để đánh giá khả năng tiếp cận nội dung web. Phiên bản WCAG 2.2 bổ sung một số tiêu chí so với 2.1, trong đó có các yêu cầu liên quan tới focus, thao tác kéo, kích thước mục tiêu và xác thực.

### Hiểu mức A, AA và AAA

- **Level A:** các yêu cầu nền tảng, nếu thiếu có thể khiến một nhóm người dùng không thể truy cập nội dung.
- **Level AA:** mức mục tiêu phổ biến trong nhiều chính sách và dự án; bao gồm các yêu cầu như tương phản văn bản, focus, reflow và nhiều khía cạnh vận hành.
- **Level AAA:** mức cao hơn, không phải lúc nào cũng khả thi cho toàn bộ nội dung hoặc mọi trang; có thể áp dụng cho những phần quan trọng.

Nhiều dự án đặt mục tiêu WCAG 2.2 AA, nhưng cần xác nhận tiêu chuẩn và nghĩa vụ pháp lý áp dụng cho tổ chức, thị trường và loại dịch vụ cụ thể. Không tự suy ra rằng đạt một công cụ quét tự động đồng nghĩa đạt WCAG AA.

### Các tiêu chí liên quan trực tiếp tới bàn phím và focus

| Tiêu chí WCAG | Nội dung chính | Ý nghĩa thực tế |
|---|---|---|
| 2.1.1 Keyboard (A) | Chức năng có thể vận hành bằng bàn phím | Không bắt buộc chuột cho thao tác |
| 2.1.2 No Keyboard Trap (A) | Focus có thể rời khỏi thành phần | Không mắc kẹt trong widget |
| 2.1.4 Character Key Shortcuts (A) | Phím tắt một ký tự có thể tắt, remap hoặc chỉ hoạt động khi focus phù hợp | Tránh kích hoạt ngoài ý muốn |
| 2.4.3 Focus Order (A) | Thứ tự focus giữ ý nghĩa và khả năng vận hành | Tab đi theo luồng hợp lý |
| 2.4.7 Focus Visible (AA) | Có chỉ báo focus nhìn thấy | Người dùng biết đang ở đâu |
| 2.4.11 Focus Not Obscured (Minimum) (AA, WCAG 2.2) | Thành phần đang focus không bị che hoàn toàn bởi nội dung do tác giả tạo | Sticky header không che focus |
| 2.4.13 Focus Appearance (AAA) | Quy định nâng cao về diện tích và tương phản chỉ báo focus | Tăng khả năng nhận biết focus |
| 2.5.8 Target Size (Minimum) (AA, WCAG 2.2) | Kích thước mục tiêu tối thiểu hoặc đáp ứng ngoại lệ | Dễ bấm trên màn hình cảm ứng |
| 2.5.7 Dragging Movements (AA, WCAG 2.2) | Chức năng kéo có phương thức thay thế bằng thao tác đơn giản | Không bắt buộc kéo-thả |

Các tiêu chí có thể có ngoại lệ và điều kiện áp dụng chi tiết. Khi đánh giá tuân thủ, cần đọc nguyên văn tiêu chí và hướng dẫn kỹ thuật của WCAG thay vì chỉ dựa vào bảng tóm tắt.

### Kiểm thử theo tiêu chí, không chỉ theo điểm

Hãy lập danh sách luồng quan trọng:
- Mở menu điều hướng.
- Tìm kiếm.
- Chọn bộ lọc và biến thể sản phẩm.
- Thêm sản phẩm vào giỏ.
- Gửi biểu mẫu.
- Đăng nhập hoặc khôi phục mật khẩu.
- Mở và đóng dialog.
- Dùng phân trang.
- Xem nội dung mở rộng.
- Hoàn tất checkout.

Với mỗi luồng, kiểm tra cả bàn phím, trình đọc màn hình, zoom và màn hình nhỏ.

## 3. Ưu tiên HTML semantic trước ARIA

HTML semantic cung cấp tên, vai trò, trạng thái và hành vi mặc định mà trình duyệt cùng công nghệ hỗ trợ hiểu được. Đây thường là cách ổn định nhất để xây dựng giao diện tiếp cận được.

### Dùng đúng phần tử cho đúng mục đích

| Mục đích | Phần tử nên dùng |
|---|---|
| Điều hướng tới URL | `<a href="...">` |
| Thực hiện hành động | `<button>` |
| Nhập văn bản | `<input>`, `<textarea>` |
| Chọn một hoặc nhiều giá trị | `<select>`, checkbox, radio |
| Nội dung điều hướng chính | `<nav>` |
| Nội dung chính | `<main>` |
| Tiêu đề trang/section | `<h1>` đến `<h6>` |
| Danh sách | `<ul>`, `<ol>`, `<li>` |
| Bảng dữ liệu | `<table>`, `<th>`, `<td>` |
| Nội dung độc lập | `<article>` |
| Nội dung bổ trợ | `<aside>` |

Không dùng div hoặc span có click handler để thay thế link hoặc button khi phần tử HTML tương ứng đã tồn tại.

### Link và button không giống nhau

Link điều hướng tới một địa chỉ; button thực hiện hành động trên trang.

~~~html
<a href="/huong-dan/">Xem hướng dẫn</a>

<button type="button" id="open-filter">
  Mở bộ lọc
</button>
~~~

Một link có thể mở trong tab mới, sao chép địa chỉ hoặc được trình duyệt xử lý như URL. Một button có hành vi kích hoạt bằng Enter và Space theo quy tắc native. Nếu dùng sai phần tử, người dùng bàn phím và trình đọc màn hình có thể nhận hành vi khó đoán.

### Không mô phỏng nút bằng div

Ví dụ không nên dùng:

~~~html
<div onclick="addToCart()">Thêm vào giỏ</div>
~~~

Phần tử div không tự nhận focus, không có role button và không hỗ trợ đầy đủ phím kích hoạt mặc định.

Cách phù hợp:

~~~html
<button type="button" onclick="addToCart()">
  Thêm vào giỏ
</button>
~~~

Nếu cần giao diện tùy chỉnh, hãy giữ phần tử button và style nó bằng CSS.

### Cấu trúc heading có ý nghĩa

Dùng heading theo cấp bậc nội dung, không chọn heading chỉ vì kích thước chữ.

~~~html
<main>
  <h1>Máy lọc không khí X200</h1>
  <section aria-labelledby="features-title">
    <h2 id="features-title">Đặc điểm nổi bật</h2>
    <h3>Hệ thống lọc</h3>
  </section>
  <section aria-labelledby="specs-title">
    <h2 id="specs-title">Thông số kỹ thuật</h2>
  </section>
</main>
~~~

Không nhảy cấp heading tùy tiện nếu điều đó làm cấu trúc khó hiểu. Heading giúp người dùng trình đọc màn hình di chuyển giữa các phần mà không phải đọc tuần tự toàn bộ trang.

### Dùng landmark

Các landmark như header, nav, main, footer và aside giúp người dùng công nghệ hỗ trợ di chuyển tới vùng nội dung.

~~~html
<header>
  <a href="#main-content" class="skip-link">Bỏ qua điều hướng</a>
  <nav aria-label="Điều hướng chính">...</nav>
</header>

<main id="main-content">
  <h1>Nội dung chính</h1>
</main>

<footer>...</footer>
~~~

Nếu có nhiều vùng nav, hãy đặt tên khác nhau bằng aria-label hoặc aria-labelledby để phân biệt điều hướng chính, điều hướng phụ và breadcrumb.

## 4. Thiết kế trải nghiệm chỉ dùng bàn phím

Người dùng bàn phím cần tiếp cận mọi chức năng bằng các phím phổ biến mà không phải dựa vào chuột hoặc thao tác kéo.

### Các phím thường dùng

| Phím | Hành vi phổ biến |
|---|---|
| Tab | Di chuyển tới thành phần có thể focus tiếp theo |
| Shift + Tab | Di chuyển ngược |
| Enter | Kích hoạt link hoặc button tùy phần tử |
| Space | Kích hoạt button, chọn checkbox hoặc điều khiển native tương ứng |
| Arrow keys | Điều hướng trong radio group, menu hoặc widget theo pattern |
| Escape | Đóng dialog, menu hoặc hủy lớp tương tác khi phù hợp |
| Home / End | Di chuyển đầu/cuối danh sách trong một số widget |
| Page Up / Page Down | Cuộn hoặc di chuyển theo hành vi trình duyệt/widget |

Không nên tự gán lại phím chuẩn nếu không có lý do rõ ràng. Người dùng dựa vào hành vi quen thuộc để thao tác.

### Kiểm tra toàn bộ tác vụ bằng bàn phím

Một vòng kiểm tra đơn giản:
1. Tải lại trang và không dùng chuột.
2. Nhấn Tab từ đầu trang.
3. Quan sát focus có nhìn thấy và đi theo luồng hợp lý không.
4. Dùng Enter để mở link và kích hoạt hành động.
5. Dùng Space cho button hoặc checkbox.
6. Dùng phím mũi tên trong widget có pattern điều hướng bằng arrow.
7. Dùng Escape để đóng lớp tương tác khi có hỗ trợ.
8. Dùng Shift+Tab để quay lại.
9. Xác nhận focus không bị mất hoặc mắc kẹt.
10. Hoàn tất một tác vụ thật như tìm sản phẩm và gửi biểu mẫu.

Không chỉ kiểm tra trang tĩnh. Các trạng thái mở menu, modal, thông báo lỗi và nội dung tải động thường là nơi lỗi bàn phím xuất hiện.

### Không yêu cầu thao tác kéo làm phương thức duy nhất

Nếu người dùng phải kéo một thanh để chọn giá, cung cấp trường nhập số hoặc nút tăng/giảm. Nếu phải kéo một mục vào giỏ hoặc danh sách, cung cấp nút “Thêm”, “Di chuyển lên” hoặc menu hành động tương đương.

Thao tác thay thế cần tạo được cùng kết quả, không chỉ là một mô tả bằng văn bản.

### Phím tắt tùy chỉnh cần kiểm soát

Nếu website dùng phím đơn như chữ “s” để mở tìm kiếm hoặc “j/k” để di chuyển:
- Cho phép tắt phím tắt.
- Cho phép remap nếu phù hợp.
- Chỉ kích hoạt khi thành phần liên quan có focus hoặc trong một vùng được xác định rõ.
- Không xung đột với trình đọc màn hình hoặc nhập liệu.
- Có hướng dẫn rõ về phím tắt.

Đặc biệt tránh phím tắt đơn kích hoạt khi người dùng đang gõ vào input hoặc textarea.

## 5. Thứ tự focus và thứ tự nội dung

Thứ tự focus cần giữ ý nghĩa của trang và giúp người dùng hoàn thành tác vụ. Trình duyệt thường đi theo thứ tự DOM đối với phần tử focusable, vì vậy cấu trúc HTML cần phản ánh thứ tự đọc và thao tác.

### Tab order tự nhiên

Theo mặc định, link, button, input và một số phần tử tương tác nhận focus theo thứ tự tài liệu. Đây thường là lựa chọn tốt nhất.

~~~html
<header>...</header>
<nav>...</nav>
<main>
  <h1>Đăng ký</h1>
  <form>
    <label for="email">Email</label>
    <input id="email" type="email">
    <button type="submit">Đăng ký</button>
  </form>
</main>
~~~

Thứ tự Tab đi qua điều hướng, nội dung và biểu mẫu theo cấu trúc. Nếu CSS sắp xếp trực quan khác hẳn thứ tự DOM, focus có thể đi theo một đường khó hiểu.

### Tránh tabindex dương

Không dùng tabindex="1", tabindex="2" để ép thứ tự focus. Giá trị dương tạo một thứ tự riêng trước các phần tử có thứ tự tự nhiên và rất khó bảo trì khi trang thay đổi.

Có thể dùng:
- tabindex="0" để đưa một phần tử tùy chỉnh vào thứ tự Tab khi thực sự cần.
- tabindex="-1" để cho phép focus bằng script mà không thêm vào thứ tự Tab thông thường.

Với phần tử native đã focus được, không cần thêm tabindex="0" chỉ để lặp lại hành vi mặc định.

### Không để CSS làm thứ tự trực quan và focus mâu thuẫn

CSS Grid, flex order hoặc position có thể thay đổi thứ tự hiển thị mà không thay đổi thứ tự DOM. Nếu người dùng nhìn thấy nút A trước B nhưng Tab tới B trước A, trải nghiệm có thể gây nhầm lẫn.

Hãy sắp xếp DOM theo luồng hợp lý trước, sau đó dùng CSS để trình bày.

### Skip link

Skip link cho phép người dùng bỏ qua menu lặp lại để tới nội dung chính:

~~~html
<a class="skip-link" href="#main">
  Bỏ qua điều hướng
</a>

<header>...</header>
<nav>...</nav>

<main id="main">
  <h1>Bài viết</h1>
</main>
~~~

CSS có thể ẩn link khỏi màn hình khi không focus nhưng cần hiển thị rõ khi người dùng Tab tới:

~~~css
.skip-link {
  position: absolute;
  left: 1rem;
  top: 1rem;
  transform: translateY(-200%);
  z-index: 1000;
}

.skip-link:focus {
  transform: translateY(0);
}
~~~

Đích đến cần tồn tại và focus/scroll tới vị trí phù hợp. Kiểm tra sticky header không che tiêu đề sau khi nhảy.

## 6. Hiển thị focus rõ ràng và không bị che

Focus indicator cho người dùng biết thành phần nào đang nhận bàn phím. Nếu focus bị xóa hoặc quá mờ, người dùng có thể không biết vị trí thao tác.

### Không xóa outline mà không có thay thế

Tránh:

~~~css
:focus {
  outline: none;
}
~~~

Nếu thiết kế cần tùy chỉnh, tạo trạng thái nhìn thấy rõ:

~~~css
:focus-visible {
  outline: 3px solid #155eef;
  outline-offset: 3px;
}
~~~

Màu sắc cần tương phản với nền và các thành phần liền kề. Đừng chỉ dựa vào thay đổi màu chữ rất nhẹ.

### Phân biệt focus và hover

Hover chỉ xuất hiện khi thiết bị hỗ trợ con trỏ di chuyển. Focus xuất hiện khi người dùng điều hướng bằng bàn phím hoặc công nghệ hỗ trợ. Không dùng :hover làm trạng thái duy nhất cho thông tin hoặc hành động quan trọng.

~~~css
.button:hover {
  background: #174ea6;
}

.button:focus-visible {
  outline: 3px solid #111;
  outline-offset: 3px;
}
~~~

### Focus không bị sticky header hoặc dialog che

Nếu header cố định che thành phần đang focus, người dùng có thể không nhìn thấy vị trí hiện tại. Có thể dùng scroll-margin:

~~~css
:focus {
  scroll-margin-top: 6rem;
}
~~~

Giá trị cần phù hợp với chiều cao header thực tế. Kiểm tra cả zoom và màn hình nhỏ vì header có thể cao hơn khi nội dung xuống dòng.

### Focus appearance và tương phản

Một chỉ báo focus tốt cần:
- Có diện tích đủ dễ nhận ra.
- Tương phản rõ với nền và thành phần.
- Không bị cắt bởi overflow.
- Không bị che bởi sticky element.
- Không phụ thuộc duy nhất vào màu sắc tinh tế.
- Hiển thị trên các trạng thái focus thực tế.

WCAG 2.2 AA có tiêu chí Focus Not Obscured (Minimum); Focus Appearance là tiêu chí AAA. Dù dự án chỉ đặt AA, thiết kế focus rõ ràng vẫn nên được xem là yêu cầu trải nghiệm cơ bản.

## 7. Quản lý focus khi nội dung thay đổi

Các giao diện động có thể mở modal, tải kết quả tìm kiếm, thêm sản phẩm vào giỏ hoặc cập nhật bộ lọc. Nếu focus không được quản lý, người dùng bàn phím và trình đọc màn hình có thể không biết nội dung nào vừa xuất hiện.

### Khi mở dialog

Khi dialog mở:
1. Đặt focus vào một vị trí phù hợp bên trong dialog.
2. Giữ focus trong dialog nếu đó là modal.
3. Không cho người dùng Tab tới nội dung nền khi modal đang hoạt động.
4. Hỗ trợ Escape nếu phù hợp.
5. Khi đóng, trả focus về nút đã mở dialog hoặc vị trí hợp lý tiếp theo.

Ví dụ cấu trúc:

~~~html
<dialog id="confirm-dialog" aria-labelledby="dialog-title">
  <h2 id="dialog-title">Xác nhận xóa sản phẩm?</h2>
  <p>Thao tác này không thể hoàn tác.</p>
  <form method="dialog">
    <button value="cancel">Hủy</button>
    <button value="confirm">Xóa</button>
  </form>
</dialog>
~~~

Phần tử dialog native có hành vi focus và modal riêng khi được mở bằng showModal(). Cần kiểm tra tương thích và không giả định chỉ thêm role="dialog" là đã có toàn bộ hành vi modal.

### Khi đóng dialog

Focus nên quay về nút đã mở dialog nếu nút đó còn tồn tại. Nếu thao tác trong dialog xóa nút nguồn hoặc chuyển trang, cần chọn vị trí mới hợp lý, chẳng hạn heading của vùng kết quả hoặc nút điều khiển kế tiếp.

Không để focus rơi về body một cách bất ngờ.

### Khi cập nhật kết quả mà không chuyển trang

Ví dụ người dùng chọn bộ lọc sản phẩm:
- Giữ focus trên điều khiển bộ lọc nếu đó là hành vi mong đợi.
- Cập nhật số kết quả bằng vùng thông báo phù hợp.
- Không tự động đưa focus tới đầu trang.
- Nếu nội dung mới thay thế hoàn toàn vùng làm việc, cân nhắc chuyển focus tới heading kết quả có tabindex="-1".
- Tránh thông báo từng thay đổi nhỏ liên tục gây nhiễu.

### Khi mở/đóng menu điều hướng

Menu đơn giản có thể dùng link và button native. Khi menu mở, cần:
- Nút điều khiển có aria-expanded đúng.
- aria-controls trỏ tới id của vùng menu nếu có ích.
- Người dùng Tab tới các link trong menu.
- Escape đóng menu nếu pattern yêu cầu.
- Focus được xử lý nhất quán khi đóng.

Không tự xây dựng ARIA menu role cho một menu website thông thường nếu chỉ cần nav với danh sách link. Role menu mang theo kỳ vọng về phím mũi tên và hành vi kiểu ứng dụng desktop.

## 8. Đặt tên truy cập được cho thành phần điều khiển

Trình đọc màn hình cần tên (accessible name), vai trò (role) và trạng thái (state) để thông báo thành phần. Văn bản nhìn thấy được thường là cách tốt nhất để cung cấp tên.

### Label cho input

~~~html
<label for="email">Địa chỉ email</label>
<input id="email" name="email" type="email" autocomplete="email">
~~~

Không chỉ dùng placeholder làm nhãn:

~~~html
<input type="email" placeholder="Nhập email">
~~~

Placeholder có thể biến mất khi nhập, thường có độ tương phản thấp và không thay thế label bền vững.

### Button chỉ có icon

Nếu nút chỉ hiển thị biểu tượng, cần tên truy cập được:

~~~html
<button type="button" aria-label="Đóng cửa sổ">
  <svg aria-hidden="true" viewBox="0 0 24 24">...</svg>
</button>
~~~

Nếu có văn bản hiển thị, thường không cần aria-label trùng lặp:

~~~html
<button type="button">
  <svg aria-hidden="true" viewBox="0 0 24 24">...</svg>
  Lưu thay đổi
</button>
~~~

Tên truy cập được nên mô tả hành động hoặc mục đích, không chỉ nói “nút”.

### Link có ngữ cảnh rõ

Tránh lặp “Xem thêm” hàng chục lần nếu không có ngữ cảnh. Dùng văn bản mô tả:
- “Xem thông số kỹ thuật máy lọc X200”.
- “Đọc hướng dẫn vệ sinh bộ lọc”.
- “Tải báo cáo thường niên dạng PDF”.

Nếu thiết kế buộc phải dùng “Xem thêm”, có thể bổ sung tên qua aria-label hoặc văn bản ẩn có ngữ cảnh. Tuy nhiên, không dùng aria-label để ghi đè một văn bản hiển thị có ý nghĩa khác.

### Icon trang trí và icon mang ý nghĩa

Icon trang trí nên được ẩn khỏi accessibility tree nếu đã có tên văn bản:

~~~html
<button>
  <svg aria-hidden="true">...</svg>
  Thêm vào giỏ
</button>
~~~

Nếu hình ảnh truyền đạt thông tin độc lập, cần cung cấp văn bản thay thế hoặc tên phù hợp. Không đánh dấu aria-hidden="true" cho nội dung mà người dùng cần biết.

### Kiểm tra accessible name, role và state

Với mỗi điều khiển, hỏi:
- Tên có mô tả mục đích không?
- Vai trò có đúng loại thành phần không?
- Trạng thái mở/đóng, bật/tắt, chọn/bỏ chọn có được thông báo không?
- Tên có nhất quán giữa các trang không?
- Người dùng có hiểu điều gì sẽ xảy ra khi kích hoạt không?

## 9. Dùng ARIA đúng cách

ARIA (Accessible Rich Internet Applications) bổ sung thông tin về vai trò, tên, trạng thái và quan hệ cho công nghệ hỗ trợ. ARIA không tự thêm hành vi bàn phím, quản lý focus hoặc chức năng cho phần tử.

### Quy tắc quan trọng

1. Ưu tiên phần tử HTML native khi có thể.
2. Không thay đổi semantics native theo cách gây mâu thuẫn.
3. Mọi widget tùy chỉnh phải tự triển khai hành vi bàn phím tương ứng.
4. Không gán role hoặc aria-label chỉ để làm công cụ quét hết cảnh báo.
5. Trạng thái ARIA phải cập nhật đồng bộ với giao diện.

### aria-label và aria-labelledby

- aria-label cung cấp tên trực tiếp.
- aria-labelledby lấy tên từ một hoặc nhiều phần tử văn bản có id.
- Label HTML native thường là lựa chọn ưu tiên cho input.

Ví dụ:

~~~html
<section aria-labelledby="results-title">
  <h2 id="results-title">Kết quả tìm kiếm</h2>
  ...
</section>
~~~

### aria-expanded và aria-controls

~~~html
<button
  type="button"
  aria-expanded="false"
  aria-controls="filter-panel">
  Bộ lọc
</button>

<div id="filter-panel" hidden>
  ...
</div>
~~~

Khi mở panel, cập nhật aria-expanded thành true và bỏ hidden. Khi đóng, cập nhật ngược lại. Không để thuộc tính nói “đang mở” trong khi panel bị ẩn.

### aria-current

Dùng aria-current để chỉ trang hoặc mục hiện tại trong điều hướng:

~~~html
<nav aria-label="Phân trang">
  <a href="/danh-muc/">1</a>
  <a href="/danh-muc/?page=2" aria-current="page">2</a>
  <a href="/danh-muc/?page=3">3</a>
</nav>
~~~

### aria-hidden

aria-hidden="true" loại phần tử khỏi accessibility tree nhưng không tự loại phần tử khỏi thứ tự Tab. Không đặt aria-hidden lên container đang chứa link hoặc button còn focus được. Nếu ẩn nội dung, hãy bảo đảm nó không còn nhận focus và không có trạng thái mâu thuẫn.

### Không dùng role button cho div nếu có thể dùng button

Nếu bắt buộc tạo widget tùy chỉnh, role="button" chỉ cung cấp role cho công nghệ hỗ trợ; nhóm phát triển vẫn phải thêm tabindex, xử lý Enter và Space, focus style và trạng thái disabled. Dùng button native sẽ ít lỗi hơn.

## 10. Thiết kế biểu mẫu có thể sử dụng bằng bàn phím và trình đọc màn hình

Biểu mẫu thường là nơi người dùng phải hoàn thành tác vụ quan trọng như đăng ký, liên hệ, tìm kiếm, thanh toán hoặc gửi yêu cầu. Một biểu mẫu tiếp cận được cần nhãn, hướng dẫn, nhóm trường và thông báo lỗi rõ ràng.

### Label luôn gắn với control

~~~html
<form>
  <div>
    <label for="full-name">Họ và tên</label>
    <input id="full-name" name="fullName" autocomplete="name" required>
  </div>

  <div>
    <label for="email">Email</label>
    <input id="email" name="email" type="email"
           autocomplete="email" required>
  </div>

  <button type="submit">Gửi thông tin</button>
</form>
~~~

Label cần liên kết đúng id. Không dùng placeholder thay thế label và không dựa duy nhất vào dấu * để truyền đạt trường bắt buộc.

### Nhóm trường liên quan

Dùng fieldset và legend cho nhóm radio hoặc checkbox:

~~~html
<fieldset>
  <legend>Chọn phương thức liên hệ</legend>

  <label>
    <input type="radio" name="contact" value="email">
    Email
  </label>

  <label>
    <input type="radio" name="contact" value="phone">
    Điện thoại
  </label>
</fieldset>
~~~

Trình đọc màn hình có thể thông báo tên nhóm và lựa chọn, giúp người dùng hiểu bối cảnh.

### Hướng dẫn trước khi nhập

Nếu định dạng dữ liệu có yêu cầu, mô tả trước:
- “Mật khẩu cần ít nhất 12 ký tự.”
- “Số điện thoại gồm mã quốc gia và số thuê bao.”
- “Ngày theo định dạng ngày/tháng/năm.”

Có thể liên kết mô tả bằng aria-describedby:

~~~html
<label for="password">Mật khẩu</label>
<input id="password" type="password"
       aria-describedby="password-help">
<p id="password-help">Dùng ít nhất 12 ký tự.</p>
~~~

### Thông báo lỗi rõ và gắn với trường

~~~html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error">

<p id="email-error">Nhập địa chỉ email hợp lệ.</p>
~~~

Lỗi cần mô tả vấn đề và cách sửa. Không chỉ đổi viền thành màu đỏ hoặc thêm icon mà không có văn bản.

### Tổng hợp lỗi sau khi submit

Với biểu mẫu dài, có thể hiển thị danh sách lỗi ở đầu form và liên kết tới từng trường:

~~~html
<div role="alert" aria-labelledby="error-title">
  <h2 id="error-title">Có 2 thông tin cần kiểm tra</h2>
  <ul>
    <li><a href="#email">Email chưa hợp lệ</a></li>
    <li><a href="#phone">Số điện thoại còn thiếu</a></li>
  </ul>
</div>
~~~

Sau khi submit thất bại, cân nhắc chuyển focus tới heading của vùng lỗi hoặc trường lỗi đầu tiên theo thiết kế. Đừng làm mất dữ liệu người dùng đã nhập.

### Trạng thái thành công

Sau khi gửi thành công, thông báo rõ kết quả và bước tiếp theo. Nếu không chuyển trang, vùng trạng thái có thể dùng role="status" hoặc aria-live="polite" để thông báo thay đổi mà không cướp focus.

## 11. Xây dựng menu, accordion, tab và dialog

Widget tùy chỉnh cần tuân theo pattern bàn phím nhất quán. Dùng native HTML khi có thể, và chỉ thêm ARIA khi thực sự cần mô tả quan hệ hoặc trạng thái.

### Accordion

Một accordion đơn giản có thể dùng button với aria-expanded và vùng nội dung:

~~~html
<h3>
  <button
    type="button"
    aria-expanded="false"
    aria-controls="shipping-panel"
    id="shipping-toggle">
    Chính sách giao hàng
  </button>
</h3>

<div id="shipping-panel" hidden>
  <p>Thông tin giao hàng...</p>
</div>
~~~

Hành vi:
- Enter hoặc Space mở/đóng button.
- Tab di chuyển tới accordion tiếp theo hoặc nội dung tương tác bên trong.
- aria-expanded cập nhật đúng.
- Nội dung ẩn không còn nhận focus.
- Nếu accordion cho phép nhiều panel mở, trạng thái từng panel độc lập.

### Tabs

Tab interface có thể dùng pattern ARIA tabs nếu nội dung thực sự là các panel thay thế trong cùng một vùng. Cần triển khai:
- role="tablist", role="tab", role="tabpanel".
- aria-selected đúng.
- aria-controls và aria-labelledby phù hợp.
- Một tab trong thứ tự Tab thông thường.
- Arrow Left/Right (và Home/End nếu hỗ trợ) để chuyển tab.
- Tab hoặc phím tương ứng để chuyển focus vào panel theo pattern đã chọn.

Nếu chỉ là các link điều hướng sang trang khác, hãy dùng nav và anchor thay vì mô phỏng tab widget.

### Menu điều hướng website

Menu điều hướng thông thường nên dùng nav, ul, li và link. Nút mở menu có thể là button với aria-expanded. Không cần role="menu" trừ khi đang triển khai menu kiểu ứng dụng với đầy đủ hành vi phím mũi tên, Home/End và quản lý focus.

### Dialog modal

Dialog cần:
- Tên truy cập được, thường qua aria-labelledby.
- Mô tả nếu nội dung cần giải thích thêm.
- Focus ban đầu phù hợp.
- Focus không thoát ra nền khi modal mở.
- Escape đóng nếu không xung đột với tác vụ bắt buộc.
- Nút đóng rõ ràng.
- Focus quay về vị trí hợp lý sau khi đóng.

Với dialog native, dùng showModal() và kiểm thử hành vi thực tế. Với dialog tự xây dựng, cần tự quản lý inert/background, focus trap, Escape và restore focus.

### Disclosure và popover

Nội dung mở rộng như “Xem chi tiết” cần button có trạng thái expanded. Không dùng link giả chỉ để bật/tắt một vùng trong cùng trang.

## 12. Hình ảnh, biểu tượng, video và nội dung đa phương tiện

Nội dung phi văn bản cần phương thức thay thế phù hợp với vai trò của nó.

### Alt text cho ảnh

- Ảnh có ý nghĩa: mô tả thông tin hoặc chức năng cần truyền đạt.
- Ảnh trang trí: dùng alt="" để trình đọc màn hình bỏ qua.
- Ảnh là link hoặc button: alt hoặc tên control cần mô tả đích/hành động.
- Ảnh chứa chữ quan trọng: truyền đạt nội dung chữ trong alt hoặc nội dung tương đương.
- Biểu đồ: cung cấp tóm tắt và dữ liệu chi tiết ở dạng văn bản.

Ví dụ:

~~~html
<img src="/images/product-x200.webp"
     alt="Máy lọc không khí X200 màu trắng, bảng điều khiển ở mặt trên">
~~~

Không nhồi từ khóa vào alt. Mục đích là truyền đạt thông tin của ảnh trong ngữ cảnh, không phải tạo danh sách từ khóa SEO.

### Ảnh trang trí

~~~html
<img src="/images/decorative-wave.svg" alt="">
~~~

Nếu icon chỉ lặp lại nội dung văn bản bên cạnh, có thể ẩn icon khỏi accessibility tree.

### Video và âm thanh

Cung cấp:
- Phụ đề đồng bộ cho nội dung lời nói và âm thanh có ý nghĩa.
- Bản chép lời (transcript) khi phù hợp.
- Mô tả âm thanh hoặc nội dung hình ảnh quan trọng nếu cần.
- Điều khiển phát, tạm dừng, âm lượng có thể dùng bằng bàn phím.
- Không tự động phát âm thanh gây bất ngờ.
- Không để nội dung tự biến mất trước khi người dùng có thể đọc.

### Chuyển động và animation

Tôn trọng prefers-reduced-motion:

~~~css
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    scroll-behavior: auto !important;
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
~~~

Đây là ví dụ khởi đầu; không nên vô hiệu hóa mọi chuyển động mà làm mất thông tin hoặc trạng thái. Cần thiết kế chuyển động thay thế hoặc giữ lại phản hồi thiết yếu ở dạng ít chuyển động.

## 13. Bảng dữ liệu, thông báo và nội dung cập nhật động

Trình đọc màn hình cần hiểu quan hệ giữa tiêu đề, ô dữ liệu và trạng thái mới xuất hiện.

### Bảng dữ liệu có header

~~~html
<table>
  <caption>Giá và tình trạng sản phẩm</caption>
  <thead>
    <tr>
      <th scope="col">Sản phẩm</th>
      <th scope="col">Giá</th>
      <th scope="col">Tình trạng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Máy lọc X200</th>
      <td>4.500.000 đ</td>
      <td>Còn hàng</td>
    </tr>
  </tbody>
</table>
~~~

Không dùng bảng để dàn trang. Với bảng phức tạp, cần xác định header và quan hệ ô rõ ràng, đồng thời cung cấp cách xem phù hợp trên màn hình nhỏ.

### Thông báo trạng thái không cướp focus

Khi thêm sản phẩm vào giỏ:

~~~html
<p role="status" aria-live="polite" id="cart-status">
  Đã thêm Máy lọc X200 vào giỏ hàng.
</p>
~~~

Nội dung status cần được cập nhật khi hành động hoàn tất. Không thông báo thành công trước khi server xác nhận.

### Dùng aria-live có kiểm soát

- polite: thông báo khi trình đọc màn hình có thời điểm phù hợp.
- assertive: ngắt lời hiện tại; chỉ dùng cho thông tin khẩn cấp thực sự.
- role="alert": phù hợp với thông báo lỗi cần được nhận biết ngay.
- role="status": phù hợp với trạng thái không khẩn cấp.

Không đặt aria-live trên toàn bộ trang hoặc vùng thay đổi liên tục. Điều đó có thể khiến trình đọc màn hình đọc quá nhiều thông tin.

### Cập nhật nội dung sau tìm kiếm

Khi người dùng tìm kiếm:
- Giữ query trong input.
- Thông báo số kết quả.
- Cập nhật heading vùng kết quả.
- Không tự đưa focus về đầu trang nếu không cần.
- Đảm bảo các link kết quả có tên rõ.
- Hiển thị trạng thái không có kết quả và gợi ý tiếp theo.

## 14. Thiết kế responsive, zoom và thao tác trên di động

Khả năng tiếp cận cần hoạt động ở nhiều kích thước màn hình và mức phóng to. Người dùng có thể dùng bàn phím ngoài, trình đọc màn hình hoặc điều khiển cảm ứng trên điện thoại.

### Reflow và zoom

Kiểm tra:
- Văn bản có thể phóng to tới 200% mà không mất nội dung hoặc chức năng.
- Nội dung reflow ở chiều rộng tương đương 320 CSS pixels với các ngoại lệ phù hợp cho nội dung cần bố cục hai chiều như bảng lớn hoặc bản đồ.
- Không cần cuộn ngang toàn trang để đọc văn bản thông thường.
- Nút, menu và form không bị cắt.
- Sticky header không che nội dung focus.
- Dialog vẫn có thể cuộn và đóng ở zoom cao.

Không khóa zoom bằng viewport như user-scalable=no hoặc maximum-scale=1. Người dùng cần quyền phóng to.

### Kích thước mục tiêu chạm

WCAG 2.2 AA có tiêu chí Target Size (Minimum) với kích thước mục tiêu 24×24 CSS pixels hoặc đáp ứng một số ngoại lệ về khoảng cách và bối cảnh. Nhiều hệ thống thiết kế chọn mục tiêu lớn hơn, thường khoảng 44×44 CSS pixels, để dễ thao tác trên cảm ứng.

Các điều cần kiểm tra:
- Nút đóng dialog.
- Icon tìm kiếm.
- Nút tăng/giảm số lượng.
- Checkbox và radio.
- Điều khiển phân trang.
- Link trong menu mobile.
- Nút mở/đóng accordion.

Đừng chỉ tăng vùng hiển thị bằng padding mà để hit area thực tế nhỏ hoặc bị phần tử khác che.

### Không chỉ dựa vào màu sắc

Trạng thái lỗi, thành công, đã chọn hoặc hết hàng cần có dấu hiệu ngoài màu:
- Nhãn văn bản.
- Icon kèm tên hoặc giải thích.
- Viền, hình dạng hoặc trạng thái được thông báo.
- Text mô tả cho trình đọc màn hình.

Ví dụ, sản phẩm hết hàng không nên chỉ chuyển chữ sang màu xám; cần có nhãn “Hết hàng”.

### Điều khiển bằng bàn phím ngoài trên mobile

Người dùng có thể kết nối bàn phím Bluetooth hoặc thiết bị switch. Kiểm tra Tab, Shift+Tab, Enter, Space và Escape trên trình duyệt di động khi hỗ trợ. Đừng giả định mobile đồng nghĩa chỉ có cảm ứng.

### Hỗ trợ VoiceOver và TalkBack

Trình đọc màn hình trên điện thoại thường dùng gesture riêng để di chuyển qua phần tử. Hãy kiểm tra:
- Tên và vai trò của control.
- Thứ tự đọc.
- Vùng landmark.
- Dialog và thông báo.
- Các nút chỉ có icon.
- Menu và bộ lọc.
- Trạng thái chọn biến thể.
- Nội dung thay đổi sau AJAX hoặc fetch.

## 15. Kiểm thử bằng công nghệ hỗ trợ

Không có một trình đọc màn hình duy nhất đại diện cho mọi người dùng. Nên chọn tổ hợp trình duyệt và công nghệ hỗ trợ phổ biến theo thị trường, thiết bị và đối tượng khách hàng.

### Các tổ hợp kiểm thử tham khảo

| Nền tảng | Công nghệ hỗ trợ | Trình duyệt thường dùng để kiểm tra |
|---|---|---|
| Windows | NVDA | Firefox hoặc Chrome |
| Windows | JAWS | Chrome hoặc Edge |
| macOS | VoiceOver | Safari |
| iPhone/iPad | VoiceOver | Safari |
| Android | TalkBack | Chrome |
| Windows/macOS | Phóng to và high contrast | Trình duyệt mục tiêu |

Không phải mọi tổ hợp đều có cùng hành vi. Hãy kiểm tra ít nhất một tổ hợp desktop và một tổ hợp mobile phù hợp với nhóm người dùng chính.

### Kiểm tra bằng NVDA hoặc JAWS

Kiểm tra:
- Đọc title và heading.
- Di chuyển theo heading.
- Di chuyển theo landmark.
- Duyệt danh sách link.
- Nhận biết label và trạng thái input.
- Mở/đóng dialog.
- Nhận thông báo lỗi và status.
- Chọn radio, checkbox và option.
- Hoàn tất một tác vụ mua hàng hoặc đăng ký.

### Kiểm tra VoiceOver và TalkBack

Dùng gesture đọc tuần tự và điều hướng theo phần tử. Xác nhận:
- Thứ tự đọc có hợp lý không.
- Control có tên không.
- Heading và landmark được nhận diện không.
- Nút mở panel thông báo trạng thái đúng không.
- Nội dung mới được thông báo đúng lúc không.
- Người dùng có thể thoát khỏi dialog hoặc menu không.

### Không kiểm thử chỉ bằng cách bật trình đọc màn hình

Cần kết hợp:
- Điều hướng bàn phím không có screen reader.
- Điều hướng với screen reader.
- Zoom và reflow.
- High contrast hoặc forced colors.
- Reduced motion.
- Kiểm thử trên thiết bị thật.
- Kiểm thử các tác vụ nghiệp vụ quan trọng.

Một trang có thể hoạt động tốt với bàn phím nhưng tên accessible name sai; hoặc đọc tốt bằng screen reader nhưng focus order không hợp lý.

## 16. Kết hợp công cụ tự động và kiểm thử thủ công

Công cụ tự động phát hiện được nhiều vấn đề phổ biến, nhưng không thể đánh giá đầy đủ ý nghĩa, khả năng vận hành và trải nghiệm của người dùng.

### Công cụ tự động

Có thể dùng:
- axe DevTools.
- Lighthouse accessibility audit.
- WAVE.
- Accessibility Insights.
- Pa11y trong CI.
- Bộ kiểm tra HTML và lint rule phù hợp.

Những công cụ này có thể phát hiện:
- Thiếu accessible name.
- Label không liên kết.
- ID trùng.
- Một số lỗi ARIA.
- Tương phản màu có nguy cơ không đạt.
- Cấu trúc landmark hoặc heading có vấn đề.
- Thuộc tính HTML không hợp lệ.

### Những điều công cụ không thể kết luận hoàn toàn

Công cụ tự động thường không biết:
- Alt text có truyền đạt đúng ý nghĩa ảnh không.
- Văn bản link có đủ ngữ cảnh không.
- Thứ tự focus có hợp lý với nhiệm vụ không.
- Dialog có thực sự dễ dùng không.
- Thông báo lỗi có giúp sửa lỗi không.
- Nội dung đọc bởi screen reader có dễ hiểu không.
- Một custom widget có pattern bàn phím đúng không.

Vì vậy, không được coi 100 điểm Lighthouse accessibility là chứng nhận tuân thủ.

### Kiểm thử thủ công theo checklist

1. Điều hướng toàn trang bằng bàn phím.
2. Xác nhận mọi chức năng quan trọng hoạt động.
3. Kiểm tra focus nhìn thấy và không bị che.
4. Kiểm tra thứ tự focus.
5. Kiểm tra link, button và input bằng screen reader.
6. Kiểm tra heading, landmark và bảng.
7. Kiểm tra biểu mẫu, lỗi và thông báo thành công.
8. Kiểm tra modal, menu, accordion và tabs.
9. Kiểm tra zoom, reflow, contrast và reduced motion.
10. Kiểm tra mobile bằng VoiceOver hoặc TalkBack.

### Lập issue có thể tái hiện

Mỗi lỗi nên ghi:
- URL và template.
- Thiết bị, trình duyệt và công nghệ hỗ trợ.
- Các bước tái hiện.
- Hành vi hiện tại.
- Hành vi mong đợi.
- Tiêu chí WCAG liên quan nếu xác định được.
- Mức ảnh hưởng tới tác vụ.
- Bằng chứng ảnh, video hoặc trace.
- Người phụ trách và trạng thái sửa.

Ví dụ: “Sau khi đóng dialog chọn địa chỉ, focus rơi về đầu trang thay vì nút Mở chọn địa chỉ; người dùng bàn phím phải Tab qua toàn bộ header để tiếp tục checkout.”

## 17. Quy trình thiết kế và nghiệm thu một luồng tiếp cận được

Một quy trình nhất quán giúp nhóm phát hiện lỗi từ giai đoạn thiết kế, thay vì đợi tới QA cuối.

**Bước 1: Xác định tác vụ người dùng**

Chọn luồng quan trọng như tìm sản phẩm, chọn biến thể, thêm giỏ, đăng ký hoặc thanh toán. Liệt kê mọi trạng thái và thông báo.

**Bước 2: Chọn pattern semantic**

Ưu tiên link, button, input, select, fieldset, nav, main, dialog native. Chỉ dùng ARIA khi cần mô tả thêm tên, trạng thái hoặc quan hệ.

**Bước 3: Vẽ thứ tự thao tác**

Xác định luồng Tab, thứ tự đọc, skip link và điểm focus sau mỗi hành động. Bảo đảm DOM phản ánh thứ tự hợp lý.

**Bước 4: Thiết kế trạng thái focus**

Đặt style focus-visible rõ, kiểm tra contrast, zoom, sticky header và overflow. Không xóa outline mà không có thay thế.

**Bước 5: Thiết kế thông báo và lỗi**

Gắn label, help text, error message và status region. Xác định khi nào cần thông báo và khi nào cần chuyển focus.

**Bước 6: Kiểm thử bàn phím**

Hoàn thành tác vụ mà không dùng chuột. Kiểm tra mọi thành phần tương tác, menu, dialog và trạng thái động.

**Bước 7: Kiểm thử công nghệ hỗ trợ**

Dùng screen reader desktop và mobile để kiểm tra tên, role, state, heading, landmark, bảng và thông báo.

**Bước 8: Chạy công cụ tự động**

Quét trang và component, sửa lỗi code và chạy lại. Không dùng kết quả tự động làm kết luận duy nhất.

**Bước 9: Kiểm tra responsive và các chế độ hiển thị**

Thử zoom, reflow, forced colors, reduced motion và thiết bị thật.

**Bước 10: Nghiệm thu và theo dõi**

Ghi bằng chứng, xác nhận các tác vụ quan trọng, kiểm tra lại sau mỗi thay đổi component dùng chung và duy trì kiểm thử trong CI.

~~~mermaid
flowchart TD
    A["Chọn tác vụ người dùng"] --> B["Chọn HTML semantic và pattern phù hợp"]
    B --> C["Thiết kế Tab order và focus"]
    C --> D["Thiết kế tên, trạng thái và thông báo"]
    D --> E["Kiểm thử chỉ bằng bàn phím"]
    E --> F["Kiểm thử screen reader và mobile"]
    F --> G["Chạy audit tự động"]
    G --> H["Kiểm tra zoom, reflow và reduced motion"]
    H --> I{"Tác vụ hoàn tất được?"}
    I -- "Chưa" --> J["Sửa lỗi và kiểm tra lại"]
    J --> E
    I -- "Rồi" --> K["Ghi bằng chứng và nghiệm thu"]
~~~

## 18. Ví dụ thực hành: bộ lọc sản phẩm có thể tiếp cận

Giả sử trang danh mục có bộ lọc thương hiệu, khoảng giá và tình trạng tồn kho. Người dùng có thể mở panel bộ lọc, chọn nhiều giá trị, áp dụng và xem kết quả.

### Cấu trúc HTML cơ bản

~~~html
<button
  type="button"
  aria-expanded="false"
  aria-controls="filters">
  Bộ lọc sản phẩm
</button>

<section id="filters" aria-labelledby="filters-title" hidden>
  <h2 id="filters-title">Lọc sản phẩm</h2>

  <fieldset>
    <legend>Thương hiệu</legend>
    <label>
      <input type="checkbox" name="brand" value="a">
      Thương hiệu A
    </label>
    <label>
      <input type="checkbox" name="brand" value="b">
      Thương hiệu B
    </label>
  </fieldset>

  <fieldset>
    <legend>Tình trạng</legend>
    <label>
      <input type="checkbox" name="stock" value="available">
      Còn hàng
    </label>
  </fieldset>

  <button type="button">Áp dụng bộ lọc</button>
</section>

<p id="results-status" role="status" aria-live="polite">
  Hiển thị 24 sản phẩm.
</p>
~~~

Ví dụ cần bổ sung logic cập nhật aria-expanded và hidden khi mở/đóng. Nút mở panel giữ tên rõ ràng, nhóm checkbox có legend, và kết quả có vùng status.

### Hành vi bàn phím

- Tab tới nút “Bộ lọc sản phẩm”.
- Enter hoặc Space mở panel.
- Focus tiếp tục tới các control trong panel theo thứ tự DOM.
- Space chọn/bỏ chọn checkbox.
- Tab tới “Áp dụng bộ lọc”.
- Sau khi áp dụng, cập nhật kết quả và thông báo số lượng.
- Focus ở vị trí hợp lý, không tự động đưa người dùng về đầu trang.
- Nút đóng hoặc nút bộ lọc có thể đóng panel và focus được phục hồi.

Nếu panel là modal phủ lên nội dung, cần dùng dialog pattern với quản lý focus phù hợp. Nếu chỉ là vùng mở rộng trong trang, không nên giả lập modal.

### Nội dung kết quả

Sau khi lọc, cập nhật:
- Số lượng kết quả.
- Heading vùng kết quả.
- Danh sách sản phẩm.
- Trạng thái không có kết quả.
- Link xóa từng bộ lọc hoặc xóa tất cả.
- URL nếu trạng thái lọc cần chia sẻ hoặc truy cập trực tiếp.

Không thông báo “Đã lọc thành công” nếu request chưa hoàn tất hoặc server trả lỗi. Nếu lọc bất đồng bộ, có thể thông báo trạng thái đang tải rồi kết quả cuối cùng.

### Kiểm tra với trình đọc màn hình

Xác nhận:
- Nút mở bộ lọc được đọc đúng tên và trạng thái expanded.
- Heading “Lọc sản phẩm” được nhận diện.
- Checkbox đọc đúng nhãn.
- Nhóm checkbox đọc được legend.
- Nút áp dụng có tên rõ.
- Số kết quả mới được thông báo.
- Các link sản phẩm có tên đủ phân biệt.
- Panel không giữ focus sau khi đã đóng.

## 19. Các lỗi thường gặp và cách khắc phục

| Lỗi | Tác động | Cách xử lý |
|---|---|---|
| Dùng div làm button | Không có hành vi bàn phím native | Dùng button |
| Link không có href | Không điều hướng đúng và khó nhận diện | Dùng anchor có URL |
| Xóa outline focus | Người dùng không biết vị trí | Tạo focus-visible rõ |
| Dùng tabindex dương | Thứ tự focus khó đoán | Dùng DOM order, tabindex 0/-1 có chủ đích |
| Focus bị sticky header che | Không thấy control hiện tại | Dùng scroll margin và kiểm tra focus obscured |
| Modal không giữ focus | Người dùng Tab ra nền | Dùng dialog native hoặc quản lý focus đầy đủ |
| Đóng modal không trả focus | Mất vị trí thao tác | Restore focus về nút nguồn hoặc vị trí hợp lý |
| Placeholder thay label | Mất hướng dẫn khi nhập | Dùng label |
| Nút chỉ có icon không tên | Screen reader đọc nút không rõ | Thêm accessible name |
| aria-expanded không cập nhật | Trạng thái được thông báo sai | Đồng bộ trạng thái với giao diện |
| aria-hidden chứa control focusable | Thành phần focus được nhưng bị ẩn khỏi screen reader | Loại khỏi Tab order hoặc không ẩn container |
| Dùng role menu cho nav thường | Tạo kỳ vọng phím mũi tên không được triển khai | Dùng nav/link semantic |
| Thông báo live region quá nhiều | Screen reader bị ngắt liên tục | Giảm tần suất, dùng polite phù hợp |
| Lỗi form chỉ đổi màu | Người dùng không biết lỗi gì | Thêm thông báo văn bản và liên kết |
| Ảnh thông tin thiếu alt | Mất nội dung ảnh | Viết alt theo ngữ cảnh |
| Alt text nhồi từ khóa | Đọc khó hiểu và không mô tả ảnh | Viết ngắn, đúng mục đích |
| Không có phụ đề | Người dùng khiếm thính không tiếp cận lời nói | Thêm caption và transcript |
| Nội dung chỉ xuất hiện khi hover | Người dùng bàn phím/cảm ứng bỏ lỡ | Hỗ trợ focus và thao tác tương đương |
| Chức năng chỉ kéo-thả | Người dùng hạn chế vận động không dùng được | Thêm nút hoặc thao tác đơn giản |
| Không kiểm tra zoom/reflow | Nội dung bị cắt hoặc tràn | Kiểm tra 200%, 400% và chiều rộng hẹp |
| Chỉ chạy Lighthouse | Bỏ sót lỗi ý nghĩa và hành vi | Kết hợp thủ công và assistive technology |

## 20. Checklist nghiệm thu trải nghiệm bàn phím và công nghệ hỗ trợ

- [ ] Đã xác định các tác vụ chính và nhóm người dùng cần hỗ trợ.
- [ ] Đã dùng WCAG làm khung đánh giá và xác định mức mục tiêu.
- [ ] Link dùng anchor có href; hành động dùng button.
- [ ] Heading có cấu trúc logic.
- [ ] Landmark header, nav, main và footer được dùng phù hợp.
- [ ] Có skip link tới nội dung chính.
- [ ] Mọi chức năng quan trọng vận hành được bằng bàn phím.
- [ ] Không có keyboard trap.
- [ ] Thứ tự Tab phù hợp với thứ tự đọc và thị giác.
- [ ] Không dùng tabindex dương.
- [ ] Focus indicator rõ và có tương phản.
- [ ] Focus không bị sticky header, dialog hoặc overlay che.
- [ ] Dialog có tên, focus ban đầu, quản lý focus và restore focus.
- [ ] Menu và accordion có trạng thái mở/đóng đúng.
- [ ] Widget tùy chỉnh có keyboard pattern đầy đủ.
- [ ] Mọi input có label liên kết.
- [ ] Nhóm control dùng fieldset và legend khi phù hợp.
- [ ] Hướng dẫn và lỗi form được gắn với trường.
- [ ] Trạng thái submit và cập nhật động được thông báo phù hợp.
- [ ] Control chỉ có icon có accessible name.
- [ ] Icon trang trí được ẩn khỏi accessibility tree khi phù hợp.
- [ ] Ảnh thông tin có alt phù hợp; ảnh trang trí có alt rỗng.
- [ ] Video có phụ đề và nội dung thay thế phù hợp.
- [ ] Animation tôn trọng prefers-reduced-motion.
- [ ] Không dùng màu sắc làm tín hiệu duy nhất.
- [ ] Bảng dữ liệu có caption và header phù hợp.
- [ ] Nội dung reflow được ở chiều rộng hẹp và zoom.
- [ ] Zoom trình duyệt không bị khóa.
- [ ] Mục tiêu cảm ứng đủ lớn và có khoảng cách phù hợp.
- [ ] Đã kiểm tra ít nhất một screen reader desktop và một tổ hợp mobile phù hợp.
- [ ] Đã chạy công cụ tự động và xử lý cảnh báo có căn cứ.
- [ ] Đã kiểm thử thủ công các luồng nghiệp vụ quan trọng.
- [ ] Đã lưu bằng chứng và bước tái hiện cho lỗi còn lại.
- [ ] Đã kiểm tra lại sau khi cập nhật component dùng chung.

## Kết luận

Trải nghiệm tiếp cận được bắt đầu từ HTML semantic, tên gọi rõ ràng, thứ tự nội dung hợp lý và khả năng vận hành bằng bàn phím. Người dùng cần nhìn thấy focus, di chuyển theo một thứ tự có ý nghĩa, mở và đóng widget mà không mắc kẹt, nhận được thông báo khi nội dung thay đổi và hiểu cách sửa lỗi trong biểu mẫu. Trình đọc màn hình cần nhận đúng tên, vai trò, trạng thái và quan hệ của từng thành phần.

Hãy ưu tiên phần tử native, bổ sung ARIA khi thật sự cần và tự triển khai hành vi bàn phím cho widget tùy chỉnh. Kiểm tra bằng bàn phím thuần, trình đọc màn hình desktop và mobile, zoom, reflow, độ tương phản cùng các công cụ tự động. Những thực hành này làm nội dung dễ sử dụng và dễ hiểu hơn, đồng thời củng cố cấu trúc web rõ ràng; chúng là nền tảng chất lượng trải nghiệm chứ không phải cam kết tăng thứ hạng tìm kiếm.
