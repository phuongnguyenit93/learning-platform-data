# Phân biệt vai trò của HTML, CSS và JavaScript trong trang người dùng nhìn thấy

Một trang web người dùng nhìn thấy trên màn hình là kết quả phối hợp của ba thành phần chính: HTML mô tả cấu trúc và nội dung, CSS quyết định cách trình bày, còn JavaScript bổ sung hành vi và cập nhật trang khi có tương tác hoặc dữ liệu mới. Trình duyệt nhận các tài nguyên này, xử lý chúng rồi tạo ra giao diện mà người dùng có thể đọc và thao tác.

Trong SEO, hiểu đúng vai trò của từng thành phần giúp xác định nội dung nằm ở đâu, liên kết được tạo như thế nào, vì sao một trang hiển thị khác với mã nguồn ban đầu và vì sao công cụ tìm kiếm đôi khi không nhìn thấy nội dung giống người dùng. Một trang đẹp mắt chưa chắc có cấu trúc nội dung rõ ràng; một trang hoạt động tốt sau khi tải JavaScript cũng chưa chắc cung cấp đủ nội dung trong phản hồi HTML ban đầu.

## 1. Ba thành phần, ba nhiệm vụ

| Thành phần | Vai trò chính | Ví dụ thường gặp | Câu hỏi khi kiểm tra SEO |
|---|---|---|---|
| HTML (*HyperText Markup Language*) | Tạo cấu trúc, nội dung và ý nghĩa của các phần tử | Tiêu đề, đoạn văn, hình ảnh, liên kết, danh sách, biểu mẫu | Nội dung chính, tiêu đề và liên kết có hiện diện trong tài liệu HTML không? |
| CSS (*Cascading Style Sheets*) | Quy định cách các phần tử được trình bày và bố trí | Màu sắc, kiểu chữ, khoảng cách, lưới, bố cục di động | Nội dung có dễ đọc trên các kích thước màn hình và tài nguyên CSS có tải được không? |
| JavaScript (JS) | Xử lý hành vi, tương tác và cập nhật nội dung | Menu mở rộng, bộ lọc, giỏ hàng, tải dữ liệu, chuyển tab | Nội dung và liên kết có phụ thuộc vào mã chạy phía trình duyệt không? Nếu có, mã đó có hoạt động ổn định không? |

Có thể ghi nhớ bằng ba câu hỏi: **HTML cho biết trang có gì; CSS cho biết trang trông như thế nào; JavaScript cho biết trang phản ứng và thay đổi ra sao.** Đây là cách phân biệt nhiệm vụ, không có nghĩa ba thành phần hoạt động tách biệt. JavaScript có thể tạo hoặc sửa HTML trong DOM, CSS có thể thay đổi cách phần tử được hiển thị, còn HTML có thể liên kết đến cả tệp CSS lẫn JavaScript.

## 2. HTML: cấu trúc và ý nghĩa của nội dung

HTML dùng các phần tử (*elements*) để mô tả nội dung. Một phần tử thường có thẻ mở, nội dung và thẻ đóng; một số phần tử như `img` hoặc `meta` không có thẻ đóng theo cách thông thường. Thuộc tính (*attributes*) bổ sung thông tin cho phần tử, ví dụ `href` xác định đích của liên kết hoặc `alt` cung cấp văn bản thay thế cho hình ảnh.

Ví dụ:

```html
<main>
  <article>
    <h1>Cách chọn giày chạy bộ</h1>
    <p>Hãy chọn giày theo địa hình, cự ly và đặc điểm bàn chân.</p>
    <h2>Chọn giày theo địa hình</h2>
    <p>Giày chạy đường nhựa thường có đế phù hợp với bề mặt bằng phẳng.</p>
    <a href="/huong-dan/chon-size-giay">Xem hướng dẫn chọn kích cỡ</a>
    <img src="/images/giay-chay-bo.jpg" alt="Đôi giày chạy bộ trên đường chạy">
  </article>
</main>
```

Đoạn mã cho trình duyệt và các công nghệ hỗ trợ biết đâu là nội dung chính, đâu là tiêu đề, đoạn văn, liên kết và hình ảnh. Trình duyệt thường hiển thị chúng bằng kiểu mặc định ngay cả khi chưa tải CSS.

### HTML ngữ nghĩa

HTML ngữ nghĩa (*semantic HTML*) sử dụng phần tử theo đúng ý nghĩa của nội dung. Ví dụ:

- `header` chứa phần đầu của trang hoặc một khu vực.
- `nav` đánh dấu khu vực điều hướng.
- `main` chứa nội dung chính của trang.
- `article` biểu thị một nội dung độc lập, có thể được phân phối riêng.
- `section` nhóm nội dung có chủ đề liên quan, thường có tiêu đề.
- `h1` đến `h6` biểu thị các cấp tiêu đề.
- `p`, `ul`, `ol`, `li` biểu thị đoạn văn và danh sách.
- `a` tạo liên kết đến một tài nguyên hoặc vị trí.
- `button` biểu thị một hành động có thể được kích hoạt.

Phần tử ngữ nghĩa giúp cấu trúc tài liệu dễ hiểu hơn với trình duyệt, công cụ hỗ trợ người khuyết tật và hệ thống xử lý nội dung. Đối với SEO, tiêu đề và cấu trúc rõ ràng giúp thể hiện chủ đề, quan hệ giữa các phần và nội dung quan trọng. Tuy nhiên, dùng đúng thẻ không tự động giúp trang đạt thứ hạng cao; chất lượng, mức độ hữu ích và sự phù hợp với nhu cầu tìm kiếm vẫn rất quan trọng.

Không nên chọn thẻ chỉ vì kiểu hiển thị mặc định. Ví dụ, dùng `h2` vì muốn chữ to là sai mục đích; kích thước chữ nên được điều chỉnh bằng CSS, còn cấp tiêu đề phải phản ánh cấu trúc nội dung.

### Liên kết và hình ảnh trong HTML

Một liên kết thông thường nên được viết bằng phần tử `a` với thuộc tính `href`:

```html
<a href="/danh-muc/giay-chay-bo">Giày chạy bộ</a>
```

Đây là một liên kết có đích rõ ràng. Một phần tử `div` có sự kiện `onclick` để chuyển trang có thể hoạt động với chuột, nhưng không thể hiện cùng ngữ nghĩa và khả năng điều hướng chuẩn như `a href`. Liên kết chuẩn cũng thuận tiện hơn cho thao tác bàn phím, mở trong tab mới, sao chép địa chỉ và việc crawler khám phá URL.

Với hình ảnh nội dung, dùng `img` và viết `alt` mô tả thông tin hoặc chức năng của ảnh. Nếu ảnh chỉ mang tính trang trí, có thể dùng `alt=""`. Ảnh nền CSS thường phù hợp với mục đích trang trí; không nên dùng ảnh nền để thay thế hình ảnh nội dung cần được mô tả bằng văn bản.

HTML cũng chứa thông tin trong `title`, `meta description`, `link rel="canonical"`, dữ liệu có cấu trúc và các chỉ thị liên quan đến lập chỉ mục. Đây là các thông tin dành cho trình duyệt, công cụ tìm kiếm hoặc hệ thống khác, không nhất thiết xuất hiện trực tiếp trong vùng nội dung người dùng nhìn thấy. Cần bảo đảm các giá trị này nhất quán với nội dung và URL chuẩn của trang.

## 3. CSS: cách trình bày và bố cục

CSS mô tả cách trình duyệt trình bày các phần tử HTML. Một quy tắc CSS thường có bộ chọn (*selector*) và một hoặc nhiều khai báo thuộc tính:

```css
article {
  max-width: 68rem;
  margin-inline: auto;
  padding: 1.5rem;
  color: #222;
  font-family: Arial, sans-serif;
}

h1 {
  font-size: clamp(2rem, 4vw, 3rem);
  line-height: 1.15;
}

@media (max-width: 40rem) {
  article {
    padding: 1rem;
  }
}
```

Đoạn CSS trên giới hạn chiều rộng nội dung, căn giữa bài viết, thiết lập kiểu chữ và điều chỉnh khoảng đệm trên màn hình nhỏ. Nội dung HTML vẫn là tiêu đề, đoạn văn và liên kết như trước; CSS chỉ thay đổi cách chúng xuất hiện.

### CSS quyết định điều gì?

CSS có thể kiểm soát:

- Màu sắc, phông chữ, cỡ chữ, độ đậm và khoảng cách dòng.
- Kích thước, lề, đường viền, nền và bóng đổ.
- Bố cục bằng Flexbox, Grid, định vị và các cơ chế dàn trang khác.
- Cách giao diện thích ứng với kích thước màn hình bằng media query.
- Trạng thái trình bày như hover, focus, animation và transition.
- Việc phần tử được hiển thị, ẩn hoặc sắp xếp trong bố cục.

CSS không thay thế cấu trúc nội dung. Chẳng hạn, đặt một dòng chữ có cỡ lớn và màu đậm không biến nó thành tiêu đề HTML. Tương tự, thay đổi thứ tự trực quan bằng CSS không nhất thiết thay đổi thứ tự đọc trong DOM hoặc thứ tự mà công nghệ hỗ trợ tiếp cận nội dung.

### CSS và trải nghiệm người dùng

CSS có ảnh hưởng lớn đến khả năng đọc và sử dụng trang. Bố cục bị tràn ngang trên điện thoại, chữ quá nhỏ, độ tương phản thấp hoặc nút khó nhận biết đều có thể làm người dùng khó tiếp cận nội dung. Các vấn đề về bố cục và độ ổn định hiển thị cũng có thể ảnh hưởng đến trải nghiệm tải trang, bao gồm chỉ số Core Web Vitals.

Một số lưu ý khi xây dựng CSS:

- Bảo đảm nội dung chính vẫn có thể hiểu được khi CSS chưa tải hoặc bị lỗi.
- Thiết kế bố cục đáp ứng (*responsive*) để nội dung đọc được trên thiết bị di động.
- Tránh tải quá nhiều CSS không cần thiết làm chậm quá trình hiển thị ban đầu.
- Kiểm tra các tài nguyên CSS có bị chặn hoặc trả về lỗi hay không.
- Dùng CSS để trang trí và bố cục; không đặt thông tin thiết yếu chỉ trong ảnh nền hoặc pseudo-element như `::before` và `::after`.

Các thuộc tính như `display: none`, `visibility: hidden` hoặc kỹ thuật thu gọn nội dung có thể làm thay đổi khả năng nhìn thấy phần tử. Nội dung ẩn không phải lúc nào cũng đồng nghĩa với nội dung không thể được lập chỉ mục, nhưng cần có lý do trải nghiệm hợp lý và không được dùng để trình bày nội dung khác nhau một cách đánh lừa người dùng và công cụ tìm kiếm.

## 4. JavaScript: hành vi và nội dung động

JavaScript là ngôn ngữ lập trình thường được chạy trong trình duyệt để xử lý sự kiện, tính toán, gọi API và cập nhật giao diện. Nó giúp trang phản hồi khi người dùng tìm kiếm, chọn bộ lọc, mở menu, thêm sản phẩm vào giỏ hoặc chuyển qua các bước của biểu mẫu.

Ví dụ một nút cập nhật lời chào:

```html
<p id="message">Chào mừng bạn đến với cửa hàng.</p>
<button id="change-message" type="button">Đổi lời chào</button>
```

```javascript
const button = document.querySelector("#change-message");
const message = document.querySelector("#message");

button.addEventListener("click", () => {
  message.textContent = "Chúc bạn mua sắm thuận tiện!";
});
```

HTML tạo đoạn văn và nút. JavaScript lắng nghe sự kiện `click` rồi đổi nội dung văn bản trong trang. Khi mã chạy, trình duyệt cập nhật DOM và hiển thị nội dung mới mà không cần tải lại toàn bộ tài liệu.

### JavaScript có thể làm gì?

- Mở hoặc đóng menu, hộp thoại, tab và phần nội dung mở rộng.
- Kiểm tra dữ liệu biểu mẫu và hiển thị thông báo.
- Gửi yêu cầu đến API để lấy sản phẩm, giá, đánh giá hoặc kết quả tìm kiếm.
- Cập nhật giỏ hàng, bộ lọc, phân trang và trạng thái đăng nhập.
- Tạo thêm phần tử HTML hoặc sửa nội dung và thuộc tính hiện có.
- Điều hướng giữa các màn hình trong ứng dụng một trang (*Single-Page Application*, SPA).

Vì JavaScript có thể tạo nội dung và liên kết sau khi tải trang, nội dung nhìn thấy trên màn hình có thể khác với HTML phản hồi ban đầu. Điều này quan trọng trong SEO: crawler cần truy cập tài nguyên, thực thi mã khi cần, nhận dữ liệu và dựng được nội dung để xử lý. Nếu một yêu cầu API thất bại, mã JavaScript có lỗi hoặc nội dung chỉ xuất hiện sau một thao tác không được thực hiện, người dùng và crawler có thể không thấy cùng một phần nội dung.

### Cách nạp JavaScript

JavaScript có thể được nhúng trực tiếp hoặc nạp từ tệp bên ngoài:

```html
<script src="/assets/app.js" defer></script>
```

Với script cổ điển không có `async` hoặc `defer`, trình duyệt thường dừng phân tích HTML để tải và thực thi script tại vị trí gặp thẻ. Script có thể cần DOM phía trước và cũng có thể làm chậm việc dựng trang.

Hai thuộc tính thường gặp:

- `defer`: tải tệp song song với quá trình phân tích HTML, sau đó thực thi khi tài liệu đã được phân tích xong; các script `defer` cổ điển giữ thứ tự xuất hiện.
- `async`: tải tệp song song và thực thi ngay khi tải xong; thứ tự thực thi giữa nhiều script `async` không được bảo đảm.

Chọn cách nạp theo quan hệ phụ thuộc của mã. Không gắn `async` một cách máy móc cho các script cần thứ tự khởi tạo. Với mã cần DOM, `defer` thường là lựa chọn phù hợp; với script độc lập, có thể cân nhắc `async`. Cần kiểm tra hành vi thực tế sau khi thay đổi.

## 5. Trình duyệt kết hợp HTML, CSS và JavaScript như thế nào?

Quy trình dưới đây là mô hình khái quát. Trình duyệt có thể tối ưu và thực hiện một số công việc song song, nhưng các bước giúp giải thích vì sao tài nguyên chậm hoặc mã lỗi có thể ảnh hưởng đến giao diện.

```mermaid
flowchart TD
    A[Trình duyệt yêu cầu URL] --> B[Nhận HTML]
    B --> C[Phân tích HTML và tạo DOM]
    B --> D[Tải CSS và tạo CSSOM]
    C --> E[Thực thi JavaScript khi đến thời điểm]
    D --> F[Kết hợp DOM và CSSOM]
    E --> F
    F --> G[Tạo cây hiển thị]
    G --> H[Layout: tính vị trí và kích thước]
    H --> I[Paint: vẽ các phần tử]
    I --> J[Composite: ghép các lớp và hiển thị]
    E --> K[JavaScript có thể sửa DOM hoặc CSS]
    K --> F
```

Các khái niệm chính:

1. **DOM (*Document Object Model*):** Cấu trúc đối tượng mà trình duyệt tạo từ HTML. JavaScript có thể truy cập và sửa DOM.
2. **CSSOM (*CSS Object Model*):** Cấu trúc biểu diễn các quy tắc CSS đã được trình duyệt xử lý.
3. **Cây hiển thị (*render tree*):** Kết hợp thông tin nội dung và kiểu trình bày của các phần tử cần tham gia hiển thị.
4. **Layout:** Tính toán kích thước và vị trí của các phần tử.
5. **Paint và composite:** Vẽ nội dung rồi ghép các lớp để tạo khung hình cuối cùng trên màn hình.

Khi JavaScript thay đổi nội dung, kích thước hoặc kiểu trình bày, trình duyệt có thể cần tính toán lại layout hoặc vẽ lại một phần giao diện. Những thay đổi lớn, lặp lại hoặc không cần thiết có thể gây giật, chậm phản hồi và làm trải nghiệm kém mượt.

CSS có thể ảnh hưởng đến thời điểm trình duyệt sẵn sàng hiển thị nội dung vì trình duyệt cần xử lý kiểu trình bày để dựng trang chính xác. JavaScript đồng bộ cũng có thể chặn quá trình phân tích HTML. Vì vậy, cần ưu tiên tài nguyên quan trọng, giảm mã không cần thiết và tránh để script lớn trì hoãn nội dung chính.

## 6. HTML ban đầu và DOM sau khi JavaScript chạy

Đây là một khác biệt quan trọng khi kiểm tra trang SEO.

- **HTML phản hồi ban đầu:** Tài liệu máy chủ gửi về khi trình duyệt hoặc crawler yêu cầu URL. Có thể xem nội dung này bằng chức năng *View Page Source* hoặc xem phản hồi tài liệu trong thẻ Network.
- **DOM hiện tại:** Cấu trúc mà trình duyệt đang giữ sau khi phân tích HTML và thực thi JavaScript. Có thể xem bằng thẻ Elements trong DevTools.

DOM hiện tại có thể chứa các phần tử do JavaScript tạo thêm, nội dung đã được cập nhật hoặc thuộc tính đã thay đổi. Vì vậy, chỉ xem DOM sau khi trang tải xong chưa đủ để biết nội dung nào có sẵn trong phản hồi ban đầu.

Ví dụ, máy chủ chỉ trả về:

```html
<main id="app">
  <p>Đang tải sản phẩm...</p>
</main>
<script src="/assets/products.js" defer></script>
```

Sau khi JavaScript gọi API, trang mới có thể hiển thị danh sách sản phẩm. Khi kiểm tra, cần xác định:

- API có trả dữ liệu ổn định và đúng mã trạng thái không?
- JavaScript có thực thi thành công trên thiết bị và trình duyệt mục tiêu không?
- Danh sách sản phẩm có xuất hiện trong DOM sau khi tải không?
- Tên sản phẩm và liên kết đến trang chi tiết có được tạo bằng HTML có ngữ nghĩa phù hợp không?
- Nội dung chính có thể truy cập được khi JavaScript gặp lỗi hoặc bị tắt không?

Đối với trang quan trọng về SEO, việc đưa nội dung chính và các liên kết điều hướng quan trọng vào HTML ban đầu giúp giảm phụ thuộc vào quá trình thực thi phía trình duyệt. Có thể thực hiện bằng render phía máy chủ (*Server-Side Rendering*, SSR), tạo trang tĩnh (*Static Site Generation*, SSG) hoặc các cơ chế render trước phù hợp với nền tảng.

## 7. SSR, CSR và hydration

Các ứng dụng web hiện đại có nhiều cách tạo nội dung. Ba thuật ngữ sau thường xuất hiện khi phân tích khả năng hiển thị và SEO.

### Client-Side Rendering (CSR)

Với CSR, máy chủ thường gửi một khung HTML cơ bản cùng JavaScript. Trình duyệt tải mã, chạy ứng dụng, lấy dữ liệu và tạo phần lớn giao diện ở phía người dùng.

Ưu điểm là giao diện có thể tương tác linh hoạt và chuyển màn hình nhanh sau lần tải đầu. Hạn chế là nội dung chính có thể chưa xuất hiện trong HTML ban đầu; trang phụ thuộc vào JavaScript, API và thời gian khởi tạo. Nếu tài nguyên bị chặn hoặc có lỗi, nội dung có thể không được dựng.

### Server-Side Rendering (SSR)

Với SSR, máy chủ tạo HTML có nội dung cho từng yêu cầu hoặc theo cơ chế render của ứng dụng rồi gửi cho trình duyệt. Người dùng có thể nhận được nội dung sớm hơn, kể cả trước khi JavaScript phía trình duyệt khởi tạo xong.

SSR có thể hỗ trợ crawler tiếp cận nội dung và liên kết ngay trong HTML ban đầu. Tuy vậy, SSR không tự bảo đảm SEO tốt: máy chủ vẫn phải trả nội dung đúng, mã trạng thái phù hợp, canonical nhất quán và liên kết có thể khám phá. Nội dung render phía máy chủ cũng cần phản ánh đúng phiên bản người dùng nhìn thấy.

### Hydration

Hydration là quá trình JavaScript phía trình duyệt gắn các trình xử lý sự kiện và trạng thái ứng dụng vào HTML đã được render trước đó. Nếu HTML ban đầu và kết quả render phía trình duyệt không khớp, có thể xuất hiện lỗi hydration, nội dung nhấp nháy hoặc giao diện bị dựng lại.

| Cách render | HTML ban đầu thường chứa gì? | Điểm cần kiểm tra |
|---|---|---|
| CSR | Khung ứng dụng và nội dung tải sau bằng JavaScript | API, lỗi JS, khả năng render và liên kết trong DOM cuối |
| SSR | Nội dung trang đã được máy chủ dựng | HTML trả về, mã trạng thái, nội dung và canonical nhất quán |
| SSG | HTML được tạo trước khi có yêu cầu của người dùng | Nội dung có được cập nhật khi dữ liệu thay đổi và URL có đúng không |
| SSR/SSG kết hợp hydration | HTML có nội dung, sau đó JS bổ sung tương tác | Nội dung ban đầu và DOM sau hydration có khớp nhau không |

Không phải mọi website đều cần chuyển sang SSR. Cách render phù hợp phụ thuộc vào loại trang, tần suất cập nhật, nền tảng, hiệu năng và khả năng vận hành. Điều quan trọng là nội dung cần lập chỉ mục phải được crawler truy cập và xử lý đáng tin cậy.

## 8. Vì sao ba thành phần quan trọng với SEO?

### HTML giúp thể hiện nội dung và đường dẫn

Công cụ tìm kiếm cần khám phá URL, hiểu nội dung và xử lý các tín hiệu trên trang. HTML ngữ nghĩa, tiêu đề phù hợp, văn bản có ích, liên kết `a href`, hình ảnh có văn bản thay thế và metadata nhất quán tạo nền tảng rõ ràng cho quá trình này.

Một trang có giao diện điều hướng rất đẹp nhưng các mục điều hướng chỉ là phần tử `div` xử lý bằng `onclick` có thể gây khó khăn cho crawler, bàn phím và công nghệ hỗ trợ. Hãy dùng liên kết HTML thực cho điều hướng đến URL và nút cho hành động trên trang.

### CSS giúp nội dung dễ tiếp cận và dễ sử dụng

CSS không phải nơi chứa cấu trúc nội dung chính, nhưng cách trình bày ảnh hưởng đến khả năng đọc, điều hướng và trải nghiệm trên thiết bị. Bố cục di động tốt, chữ dễ đọc, vùng tương tác đủ lớn và hiển thị ổn định giúp người dùng sử dụng nội dung hiệu quả hơn.

Không nên dùng CSS để tạo ra hai phiên bản nội dung đánh lừa người dùng và crawler. Cũng không nên đặt thông tin thiết yếu duy nhất trong hình nền hoặc hiệu ứng trang trí.

### JavaScript có thể mở rộng nội dung và tương tác

JavaScript có thể giúp xây dựng bộ lọc, tìm kiếm, phân trang và các trải nghiệm phức tạp. Nhưng khi nội dung quan trọng chỉ được tạo sau khi chạy JS, SEO phụ thuộc thêm vào khả năng crawler tải và thực thi mã, truy cập API và xử lý kết quả render.

Google có khả năng render JavaScript trong quá trình xử lý tìm kiếm, nhưng quá trình này có thể diễn ra sau bước thu thập ban đầu và không nên giả định mọi crawler đều thực thi JavaScript như trình duyệt thông thường. Cách render khác nhau giữa các công cụ tìm kiếm và hệ thống thu thập. Vì thế, nên cung cấp nội dung quan trọng, tiêu đề, metadata và liên kết chính trong HTML ban đầu khi kiến trúc website cho phép.

### Ví dụ về rủi ro

| Tình huống | Người dùng có thể thấy | Rủi ro cần kiểm tra |
|---|---|---|
| Nội dung được tải từ API sau khi chạy JS | Nội dung xuất hiện nếu API và script hoạt động | Crawler có thể không nhận được nội dung nếu render hoặc API thất bại |
| Menu điều hướng chỉ dùng `onclick` trên `div` | Nhấp chuột có thể chuyển trang | Thiếu liên kết chuẩn, khó khám phá URL và khó thao tác bằng bàn phím |
| CSS bị chặn hoặc lỗi | Nội dung vẫn có thể tồn tại nhưng bố cục vỡ | Crawler hoặc người dùng có thể nhìn thấy trang khác dự kiến; trải nghiệm di động bị ảnh hưởng |
| Script đồng bộ quá lớn | Nội dung hoặc tương tác xuất hiện muộn | Phân tích HTML và hiển thị ban đầu có thể bị trì hoãn |
| JavaScript thay đổi canonical hoặc chỉ thị robots | DOM cuối có thể chứa giá trị khác HTML ban đầu | Tín hiệu lập chỉ mục có thể không nhất quán hoặc khó chẩn đoán |
| Nội dung chỉ xuất hiện sau thao tác nhấn nút | Người dùng có thể mở rộng nội dung | Không nên giả định crawler sẽ thực hiện mọi thao tác để khám phá nội dung |

## 9. Ví dụ hoàn chỉnh: một thẻ sản phẩm

Ví dụ sau minh họa cách phân chia trách nhiệm. HTML mô tả tên, giá và liên kết sản phẩm; CSS tạo bố cục; JavaScript cập nhật số lượng khi người dùng nhấn nút.

**HTML**

```html
<article class="product-card">
  <img src="/images/giay-trail.jpg" alt="Giày chạy địa hình màu xanh">
  <h2><a href="/san-pham/giay-trail-xanh">Giày chạy địa hình xanh</a></h2>
  <p class="price">1.250.000 đ</p>
  <button type="button" id="add-one">Thêm một đôi</button>
  <p aria-live="polite">Số lượng đã chọn: <span id="quantity">0</span></p>
</article>
```

**CSS**

```css
.product-card {
  display: grid;
  gap: 0.75rem;
  max-width: 22rem;
  padding: 1rem;
  border: 1px solid #ddd;
  border-radius: 0.75rem;
}

.product-card img {
  display: block;
  width: 100%;
  height: auto;
  aspect-ratio: 4 / 3;
  object-fit: cover;
}

.price {
  font-weight: 700;
}
```

**JavaScript**

```javascript
const addButton = document.querySelector("#add-one");
const quantity = document.querySelector("#quantity");
let selectedQuantity = 0;

addButton.addEventListener("click", () => {
  selectedQuantity += 1;
  quantity.textContent = String(selectedQuantity);
});
```

Nếu JavaScript không chạy, người dùng vẫn có thể đọc tên sản phẩm, giá và mở trang chi tiết qua liên kết. Chức năng tăng số lượng không hoạt động, nhưng nội dung và đường dẫn chính vẫn tồn tại trong HTML. Đây là một ví dụ của cách xây dựng theo hướng tăng cường dần (*progressive enhancement*): cung cấp nội dung và chức năng nền trước, sau đó bổ sung tương tác bằng JavaScript.

## 10. Cách kiểm tra một trang thực tế

Khi kiểm tra một trang gặp vấn đề về hiển thị hoặc SEO, hãy đi từ phản hồi ban đầu đến giao diện sau khi chạy mã.

### Bước 1: Kiểm tra HTML phản hồi

Mở *View Page Source* hoặc xem phản hồi tài liệu trong thẻ Network của DevTools. Tìm các yếu tố quan trọng:

- Tiêu đề chính và phần nội dung cốt lõi.
- Các liên kết điều hướng có `href` hợp lệ.
- `title`, meta description, canonical và chỉ thị robots.
- Các phần tử hình ảnh và văn bản thay thế khi cần.
- Mã trạng thái HTTP và URL cuối sau chuyển hướng.

Nếu nội dung quan trọng hoàn toàn không có trong HTML ban đầu, hãy xác định nó được tạo bởi script nào và dữ liệu đến từ API nào.

### Bước 2: Kiểm tra DOM sau khi tải

Mở tab Elements và tìm nội dung, liên kết hoặc thuộc tính cần kiểm tra. So sánh với HTML ban đầu để biết JavaScript đã thêm, xóa hoặc sửa điều gì. Quan sát xem nội dung có xuất hiện sau một khoảng chờ, sau thao tác người dùng hay chỉ khi cuộn trang không.

### Bước 3: Kiểm tra tài nguyên và lỗi JavaScript

Trong tab Network và Console:

- Lọc theo JS, CSS, Fetch/XHR để tìm tệp hoặc yêu cầu API bị lỗi.
- Kiểm tra mã HTTP, thời gian tải và các yêu cầu bị chặn.
- Tìm lỗi JavaScript, lỗi truy cập phần tử chưa tồn tại hoặc lỗi dữ liệu.
- Kiểm tra script có tải đúng thứ tự và có phụ thuộc vào cookie, phiên đăng nhập hoặc tương tác không.
- Xem các tài nguyên thiết yếu có bị chặn bởi cấu hình máy chủ, CDN hoặc chính sách bảo mật không.

### Bước 4: Kiểm tra hiển thị và khả năng sử dụng

- Thử trên màn hình di động và máy tính.
- Kiểm tra nội dung có tràn ngang, bị che hoặc có độ tương phản thấp không.
- Thử điều hướng bằng bàn phím và kiểm tra trạng thái focus.
- Xem nội dung chính có đọc được khi CSS chưa tải không.
- Kiểm tra ảnh, font và các tài nguyên làm thay đổi kích thước bố cục.

### Bước 5: Kiểm tra khả năng crawler xử lý

Với URL quan trọng, dùng công cụ kiểm tra URL và khả năng render dành cho chủ sở hữu website, chẳng hạn URL Inspection trong Google Search Console. Đối chiếu HTML hoặc ảnh chụp được render với trải nghiệm trình duyệt, đồng thời kiểm tra tài nguyên bị chặn, lỗi tải và nội dung không xuất hiện.

Kết quả render của một công cụ tìm kiếm cụ thể không đại diện cho mọi crawler. Nếu website phục vụ nhiều công cụ tìm kiếm hoặc nền tảng chia sẻ, hãy xác định khả năng xử lý JavaScript của từng hệ thống mục tiêu.

## 11. Các lỗi thường gặp và hướng xử lý

| Lỗi | Hệ quả có thể gặp | Hướng xử lý |
|---|---|---|
| Dùng thẻ không đúng ngữ nghĩa | Cấu trúc khó hiểu, hỗ trợ tiếp cận kém | Dùng `h1`–`h6`, `nav`, `main`, `article`, `a`, `button` theo đúng mục đích |
| Dùng `div` có `onclick` thay cho liên kết | Crawler và công nghệ hỗ trợ khó nhận diện đích điều hướng | Dùng `a href` cho điều hướng; dùng `button` cho hành động |
| Nội dung chính chỉ được tải sau nhiều lớp JavaScript | Nội dung có thể không được render khi script hoặc API lỗi | Render nội dung quan trọng ở máy chủ hoặc cung cấp HTML ban đầu phù hợp |
| JavaScript đồng bộ chặn phân tích HTML | Nội dung và tương tác có thể xuất hiện muộn | Giảm mã, chia nhỏ gói và chọn `defer`/`async` đúng quan hệ phụ thuộc |
| CSS làm nội dung tràn hoặc bị che trên di động | Người dùng khó đọc và thao tác | Kiểm tra responsive, kích thước chữ, khoảng cách và vùng tương tác |
| Thay đổi DOM nhưng không đồng bộ metadata | Tiêu đề, canonical hoặc robots có thể không nhất quán | Đặt metadata ổn định và kiểm tra cả phản hồi ban đầu lẫn bản render |
| Liên kết chỉ xuất hiện sau hover hoặc thao tác đặc biệt | Một số người dùng và crawler khó khám phá nội dung | Cung cấp cấu trúc liên kết có thể truy cập và dùng điều khiển rõ ràng |
| Nội dung và trạng thái tải không có phương án lỗi | Người dùng chỉ thấy vùng trống hoặc thông báo tải vô hạn | Có trạng thái tải, lỗi và nội dung thay thế phù hợp; ghi log lỗi API |

## 12. Bài tập tự kiểm tra

Một trang danh mục có HTML ban đầu chỉ gồm logo, menu và dòng “Đang tải sản phẩm...”. JavaScript gọi API để tải danh sách 30 sản phẩm rồi tạo tên, giá và liên kết chi tiết. CSS tạo lưới ba cột trên máy tính và một cột trên điện thoại.

Hãy trả lời các câu hỏi sau:

1. Thành phần nào tạo cấu trúc của danh sách sản phẩm?
2. Thành phần nào quy định số cột và khoảng cách giữa các thẻ sản phẩm?
3. Thành phần nào gọi API và thêm các thẻ sản phẩm vào trang?
4. Nếu API trả lỗi, người dùng có thể thấy gì và crawler có thể thiếu dữ liệu nào?
5. Nên kiểm tra những gì để xác nhận công cụ tìm kiếm có thể khám phá liên kết đến trang chi tiết?
6. Có thể cải thiện kiến trúc render ra sao để nội dung sản phẩm quan trọng có sẵn trong HTML ban đầu?

**Gợi ý tự đối chiếu:** HTML mô tả cấu trúc thẻ sản phẩm và liên kết; CSS điều khiển bố cục; JavaScript lấy dữ liệu và cập nhật DOM. Khi API lỗi, danh sách có thể trống hoặc chỉ còn thông báo tải. Cần kiểm tra phản hồi API, DOM sau render, liên kết `a href`, lỗi Console và kết quả URL Inspection. Có thể cân nhắc SSR hoặc SSG để trả sẵn tên sản phẩm, giá và liên kết trong HTML, sau đó dùng JavaScript bổ sung bộ lọc và tương tác.

## Checklist khi xây dựng hoặc rà soát trang SEO

- [ ] HTML có tiêu đề, nội dung chính và cấu trúc ngữ nghĩa rõ ràng.
- [ ] Điều hướng dùng liên kết `a href` có URL hợp lệ; hành động dùng `button` phù hợp.
- [ ] Hình ảnh nội dung có văn bản thay thế phù hợp; ảnh trang trí không tạo nhiễu.
- [ ] CSS trình bày nội dung dễ đọc, đáp ứng trên di động và không che khuất thông tin thiết yếu.
- [ ] JavaScript không làm nội dung chính hoặc liên kết quan trọng phụ thuộc vào thao tác khó khám phá.
- [ ] Các script và yêu cầu API tải ổn định, có trạng thái lỗi phù hợp và không tạo lỗi runtime.
- [ ] HTML ban đầu và DOM sau khi chạy JavaScript không mâu thuẫn về nội dung hoặc tín hiệu lập chỉ mục.
- [ ] Canonical, title, robots và dữ liệu có cấu trúc nhất quán.
- [ ] Trang đã được kiểm tra trên trình duyệt thực tế và công cụ render dành cho crawler mục tiêu.

## Kết luận

HTML tạo nền tảng cấu trúc và ý nghĩa của trang; CSS quyết định cách nội dung được trình bày; JavaScript bổ sung hành vi và có thể tạo hoặc cập nhật nội dung động. Trình duyệt kết hợp cả ba để tạo giao diện cuối cùng. Khi kiểm tra SEO, cần phân biệt HTML phản hồi ban đầu với DOM sau khi JavaScript chạy, đồng thời xác nhận tài nguyên, nội dung và liên kết quan trọng có thể được truy cập ổn định.

Một trang tốt nên có cấu trúc HTML rõ ràng, trình bày dễ sử dụng và JavaScript hoạt động có kiểm soát. Khi nội dung chính có thể được cung cấp ngay trong HTML và các tương tác chỉ bổ sung trải nghiệm, website sẽ dễ kiểm tra, dễ tiếp cận và ít phụ thuộc hơn vào những bước render có thể thất bại.
