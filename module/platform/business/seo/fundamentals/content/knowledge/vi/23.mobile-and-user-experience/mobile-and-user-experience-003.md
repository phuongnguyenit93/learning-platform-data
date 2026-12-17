# Kiểm tra điều hướng, biểu mẫu, nút bấm và vùng tương tác

Trên thiết bị di động, người dùng thao tác bằng ngón tay trên một màn hình nhỏ, thường đang di chuyển và có thể dùng kết nối không ổn định. Một menu khó mở, nút quá sát nhau, biểu mẫu yêu cầu nhập liệu không phù hợp hoặc thông báo lỗi khó nhìn có thể khiến người dùng bỏ dở hành trình. Những vấn đề này cũng ảnh hưởng đến khả năng khám phá nội dung, chuyển đổi và chất lượng trải nghiệm của website.

Kiểm tra mobile user experience không chỉ là xem trang có co vừa màn hình hay không. Cần thực hiện các tác vụ thật: mở menu, đi đến trang danh mục, dùng bộ lọc, nhấn nút, nhập và gửi biểu mẫu, xử lý lỗi, đóng hộp thoại và quay lại trang trước. Mỗi thao tác phải có vùng chạm đủ lớn, phản hồi rõ ràng, hoạt động bằng bàn phím và công nghệ hỗ trợ, đồng thời dẫn người dùng đến đúng nội dung.

Bài học này tập trung vào bốn nhóm cần kiểm tra: điều hướng, biểu mẫu, nút bấm và vùng tương tác. Nội dung kết nối các nguyên tắc mobile UX với SEO: liên kết điều hướng phải có URL thật để người dùng và crawler khám phá nội dung; biểu mẫu phải giúp hoàn thành tác vụ; giao diện tương tác phải dễ sử dụng trên màn hình nhỏ và không che khuất nội dung quan trọng.

## 1. Mục tiêu kiểm tra trải nghiệm tương tác trên di động

Một trang mobile tốt cần giúp người dùng:

- Nhận biết mình đang ở đâu và tìm được nội dung tiếp theo.
- Mở menu, danh mục và các liên kết mà không phải chạm chính xác vào vùng quá nhỏ.
- Hiểu nút nào thực hiện hành động, nút nào điều hướng sang trang khác.
- Điền biểu mẫu bằng bàn phím phù hợp với loại dữ liệu.
- Nhận biết trường nào bắt buộc, lỗi nằm ở đâu và cách sửa.
- Thấy được trạng thái đang tải, thành công hoặc thất bại sau khi thao tác.
- Dùng được trang bằng cảm ứng, bàn phím và trình đọc màn hình.
- Tiếp tục tác vụ khi xoay màn hình, tải lại hoặc gặp lỗi mạng trong phạm vi hệ thống hỗ trợ.

### 1.1. Bốn nhóm cần đánh giá

| Nhóm | Câu hỏi chính | Ví dụ lỗi |
|---|---|---|
| Điều hướng | Người dùng có tìm và mở đúng trang không? | Menu che nội dung, liên kết không có URL, mục menu quá nhỏ |
| Biểu mẫu | Người dùng có nhập và gửi dữ liệu thuận tiện không? | Bàn phím sai loại, nhãn biến mất, lỗi không chỉ rõ trường |
| Nút bấm | Hành động có rõ và có phản hồi không? | Nút không phản hồi, nhấn nhiều lần tạo đơn trùng, nút bị che |
| Vùng tương tác | Có thể chạm chính xác và thoải mái không? | Icon quá nhỏ, các nút sát nhau, vùng chạm lệch khỏi biểu tượng |

### 1.2. Không chỉ kiểm tra giao diện ở một kích thước

Website cần được thử ở nhiều kích thước viewport, độ phân giải, mật độ điểm ảnh, hướng màn hình và trình duyệt. Một menu có thể hoạt động trên điện thoại lớn nhưng tràn trên màn hình hẹp; biểu mẫu có thể dễ điền ở portrait nhưng bị bàn phím che khi landscape.

Hãy kiểm tra cả thiết bị thật và công cụ mô phỏng. DevTools hữu ích để thử nhanh breakpoint, nhưng không mô phỏng hoàn toàn cảm giác chạm, bàn phím hệ thống, hiệu năng CPU hoặc hành vi trình duyệt trên mọi thiết bị.

## 2. Kiểm tra điều hướng trên di động

Điều hướng là cách người dùng và crawler khám phá cấu trúc website. Menu mobile thường thu gọn các mục điều hướng trong nút hamburger, drawer hoặc accordion. Cách triển khai cần giữ được ngữ nghĩa liên kết, trạng thái mở/đóng rõ ràng và khả năng sử dụng bằng nhiều phương thức nhập liệu.

### 2.1. Nút mở menu phải có trạng thái rõ ràng

Nút hamburger là một nút thực hiện hành động mở hoặc đóng menu. Nên dùng phần tử `<button>` với tên truy cập được và trạng thái `aria-expanded`:

```html
<button
  type="button"
  aria-label="Mở menu điều hướng"
  aria-expanded="false"
  aria-controls="primary-navigation"
>
  <svg aria-hidden="true" viewBox="0 0 24 24">
    <path d="M3 6h18M3 12h18M3 18h18" />
  </svg>
</button>

<nav id="primary-navigation" aria-label="Điều hướng chính" hidden>
  <a href="/san-pham/">Sản phẩm</a>
  <a href="/huong-dan/">Hướng dẫn</a>
  <a href="/lien-he/">Liên hệ</a>
</nav>
```

Khi menu mở, cập nhật `aria-expanded="true"` và bỏ trạng thái `hidden`; khi đóng, cập nhật lại. Tên truy cập được nên mô tả hành động hiện tại, ví dụ “Mở menu” hoặc “Đóng menu”, để người dùng trình đọc màn hình hiểu trạng thái.

Không dùng một `<div onclick>` làm nút menu. Phần tử button có sẵn hành vi focus và kích hoạt bằng bàn phím, trong khi phần tử tùy biến đòi hỏi nhiều xử lý bổ sung.

### 2.2. Các mục menu phải là liên kết thật

Menu điều hướng đến trang khác cần dùng `<a href>`:

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/may-loc-nuoc/">Máy lọc nước</a></li>
    <li><a href="/loi-loc/">Lõi lọc</a></li>
    <li><a href="/bao-hanh/">Bảo hành</a></li>
  </ul>
</nav>
```

Liên kết có `href` giúp người dùng mở trong tab mới, sao chép địa chỉ và điều hướng khi JavaScript không hoạt động. Crawler cũng có thể trích xuất URL để khám phá trang. Tránh dùng `href="#"`, `javascript:void(0)` hoặc chỉ có `data-url` cho mục menu cần điều hướng.

Nếu một mục menu chỉ mở submenu, dùng button để mở/đóng submenu và giữ các mục đích đến bên trong là liên kết thật. Không biến một hành động mở menu thành một URL giả.

### 2.3. Kiểm tra submenu và accordion

Trên màn hình cảm ứng, submenu không nên chỉ xuất hiện khi hover. Thiết bị di động thường không có trạng thái hover ổn định. Hãy cung cấp thao tác nhấn rõ ràng, đồng thời:

- Nút mở submenu có trạng thái `aria-expanded`.
- Nút liên kết đến trang cha vẫn có thể mở trang cha nếu đó là một đích điều hướng.
- Submenu không tự đóng khi người dùng chạm vào một mục bên trong.
- Có cách đóng submenu hoặc quay lại cấp trước.
- Nội dung menu không bị cắt khỏi viewport.
- Không mở nhiều lớp menu khiến người dùng mất phương hướng.

Ví dụ nút mở submenu:

```html
<button
  type="button"
  aria-expanded="false"
  aria-controls="product-submenu"
>
  Danh mục sản phẩm
</button>

<ul id="product-submenu" hidden>
  <li><a href="/may-loc-nuoc/">Máy lọc nước</a></li>
  <li><a href="/loi-loc/">Lõi lọc</a></li>
</ul>
```

### 2.4. Drawer và menu phủ toàn màn hình

Menu dạng drawer hoặc overlay có thể chiếm một phần hoặc toàn màn hình. Cần kiểm tra:

- Menu có mở đúng từ nút kích hoạt không?
- Nút đóng có dễ tìm và có vùng chạm đủ lớn không?
- Nhấn Escape có đóng được khi dùng bàn phím không?
- Nếu menu hoạt động như modal, focus có được đưa vào vùng menu và giữ trong đó đúng cách không?
- Khi đóng, focus có quay về nút mở menu không?
- Người dùng có thể cuộn nội dung menu dài không?
- Nội dung phía sau có bị tương tác nhầm khi overlay đang mở không?
- Menu có bị che bởi thanh trình duyệt hoặc bàn phím hệ thống không?

Nếu overlay thực sự là modal, cân nhắc dùng `<dialog>` hoặc mô hình dialog có quản lý focus và trạng thái phù hợp. Không đặt `aria-modal="true"` cho một menu không thực sự khóa tương tác nền.

### 2.5. Vị trí hiện tại và đường quay lại

Người dùng cần biết mình đang ở mục nào. Có thể dùng breadcrumb, tiêu đề trang, trạng thái active trong menu hoặc cấu trúc phân cấp rõ ràng.

Kiểm tra:

- Trang hiện tại có tiêu đề chính dễ nhận biết không?
- Breadcrumb có liên kết đến các cấp cha không?
- Mục menu hiện tại có được đánh dấu mà không chỉ dựa vào màu sắc không?
- Nút Back của trình duyệt có đưa người dùng về trạng thái hợp lý không?
- Menu có giữ trạng thái mở hoặc đóng nhất quán sau điều hướng không?

### 2.6. Menu mobile và khả năng khám phá nội dung SEO

Các trang quan trọng nên được liên kết bằng HTML có `href` từ hệ thống điều hướng hoặc các đường dẫn crawlable khác. Không nên để danh mục, bài viết hoặc trang sản phẩm chỉ có thể truy cập sau một chuỗi thao tác JavaScript không tạo URL liên kết rõ ràng.

Điều hướng mobile và desktop có thể trình bày khác nhau, nhưng cần bảo đảm nội dung quan trọng và các đường dẫn đến nó vẫn hiện diện, có thể truy cập và nhất quán. Với chiến lược mobile-first indexing, phiên bản mobile cần cung cấp nội dung chính và liên kết quan trọng mà website muốn công cụ tìm kiếm hiểu.

## 3. Kiểm tra biểu mẫu trên di động

Biểu mẫu thường là điểm chuyển đổi quan trọng: tìm kiếm, đăng ký, đặt lịch, yêu cầu báo giá, đăng nhập, liên hệ hoặc thanh toán. Trên mobile, việc nhập liệu có thể chậm và dễ sai hơn vì bàn phím che một phần màn hình, vùng nhập nhỏ và người dùng phải chuyển đổi giữa nhiều loại bàn phím.

### 3.1. Mỗi trường cần có nhãn rõ ràng

Không nên chỉ dùng placeholder làm nhãn. Placeholder biến mất khi người dùng nhập và có thể có độ tương phản thấp. Dùng `<label>` gắn với `id` của input:

```html
<form action="/lien-he/" method="post">
  <div>
    <label for="full-name">Họ và tên</label>
    <input id="full-name" name="full_name" autocomplete="name" required>
  </div>

  <div>
    <label for="email">Email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
  </div>

  <button type="submit">Gửi yêu cầu</button>
</form>
```

Label cần mô tả dữ liệu mong đợi. Nếu có hướng dẫn định dạng, liên kết bằng `aria-describedby` để công nghệ hỗ trợ có thể đọc cùng trường nhập.

### 3.2. Chọn đúng loại input và bàn phím

HTML input type và thuộc tính liên quan giúp trình duyệt hiển thị bàn phím phù hợp:

| Dữ liệu | Cấu hình gợi ý | Hành vi hữu ích |
|---|---|---|
| Email | `type="email"`, `autocomplete="email"` | Bàn phím có ký tự email và tự điền |
| Số điện thoại | `type="tel"`, `autocomplete="tel"` | Bàn phím số/điện thoại |
| Website | `type="url"`, `autocomplete="url"` | Bàn phím hỗ trợ nhập địa chỉ |
| Mã OTP | `inputmode="numeric"`, autocomplete phù hợp như `one-time-code` | Bàn phím số và hỗ trợ tự điền mã |
| Mã bưu chính | `autocomplete="postal-code"` | Hỗ trợ điền địa chỉ |
| Tìm kiếm | `type="search"` | Ngữ nghĩa trường tìm kiếm và giao diện phù hợp |
| Số lượng | `type="number"` khi có giá trị số thực sự | Bàn phím số và kiểm tra giá trị |

Không dùng `type="number"` cho số điện thoại, mã bưu chính hoặc mã định danh có số 0 ở đầu. Những giá trị đó là chuỗi, không phải đại lượng để tính toán.

`inputmode` chỉ gợi ý bàn phím; nó không thay thế kiểm tra dữ liệu. Ví dụ `inputmode="numeric"` không tự bảo đảm người dùng chỉ gửi chữ số.

### 3.3. Thứ tự trường nhập phải hợp lý

Đặt các trường theo thứ tự người dùng thường cung cấp thông tin. Gom nhóm những trường liên quan, tránh yêu cầu dữ liệu không cần thiết và không buộc người dùng nhập lại thông tin đã có thể tự điền.

Với biểu mẫu dài:

- Chia thành các nhóm có tiêu đề.
- Cho biết tiến độ nếu biểu mẫu có nhiều bước.
- Giữ dữ liệu đã nhập khi người dùng quay lại bước trước.
- Chỉ hỏi thông tin cần thiết cho mục tiêu của biểu mẫu.
- Giải thích lý do khi yêu cầu dữ liệu nhạy cảm hoặc ít phổ biến.

### 3.4. Kiểm tra bàn phím có che trường nhập không

Khi input ở gần cuối màn hình, bàn phím mobile có thể che trường đang focus hoặc nút gửi. Hãy thử:

- Focus từng trường trong biểu mẫu.
- Cuộn đến các trường cuối.
- Chuyển qua lại giữa trường và bàn phím.
- Đóng bàn phím rồi kiểm tra nút submit.
- Thử portrait và landscape.
- Thử autofill và trình quản lý mật khẩu nếu phù hợp.

Trình duyệt nên tự cuộn trường đang focus vào vùng nhìn thấy. Nếu giao diện có sticky footer hoặc bottom sheet, bảo đảm chúng không phủ lên trường nhập hoặc nút gửi.

### 3.5. Validation phải hữu ích và đúng thời điểm

Kiểm tra dữ liệu ở cả client và server. Client validation giúp phản hồi nhanh; server validation vẫn cần thiết vì request có thể được gửi ngoài trình duyệt hoặc bị sửa.

Thông báo lỗi tốt cần:

- Nêu trường nào có lỗi.
- Giải thích điều gì chưa đúng.
- Hướng dẫn cách sửa bằng ngôn ngữ dễ hiểu.
- Được liên kết với trường tương ứng.
- Không chỉ dùng màu đỏ hoặc icon để truyền đạt lỗi.
- Giữ lại dữ liệu hợp lệ đã nhập.

Ví dụ:

```html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  required
  aria-invalid="true"
  aria-describedby="email-error"
>
<p id="email-error">Hãy nhập địa chỉ email hợp lệ, ví dụ ten@congty.vn.</p>
```

Chỉ đặt `aria-invalid="true"` khi trường thực sự có lỗi. Khi người dùng sửa hợp lệ, cập nhật trạng thái và thông báo tương ứng.

### 3.6. Đừng chỉ báo lỗi sau khi người dùng gửi biểu mẫu

Với trường có quy tắc đơn giản, có thể kiểm tra khi người dùng rời trường hoặc sau khi họ bắt đầu sửa. Tránh hiển thị lỗi ngay khi trang vừa tải nếu người dùng chưa có cơ hội nhập.

Với biểu mẫu dài, nếu gửi thất bại:

- Hiển thị tóm tắt lỗi ở đầu biểu mẫu.
- Đưa focus đến phần tóm tắt hoặc trường đầu tiên có lỗi theo cách hợp lý.
- Cung cấp liên kết đến từng trường lỗi nếu có nhiều lỗi.
- Không xóa toàn bộ dữ liệu đã nhập.
- Không chỉ hiển thị một thông báo chung như “Có lỗi xảy ra”.

### 3.7. Nút submit và trạng thái gửi

Khi người dùng gửi biểu mẫu, cần có phản hồi rõ:

- Đang gửi: hiển thị trạng thái chờ và ngăn gửi lặp nếu cần.
- Thành công: thông báo xác nhận và chỉ rõ bước tiếp theo.
- Thất bại: giải thích lỗi, giữ dữ liệu và cho phép thử lại.

Không vô hiệu hóa nút quá sớm đến mức người dùng không hiểu chuyện gì xảy ra. Nếu request mất thời gian, hãy cho biết biểu mẫu đang được xử lý.

### 3.8. Tránh biểu mẫu mobile quá dài và gây ma sát

Hãy xem xét:

- Có thể bỏ trường không cần thiết không?
- Có thể tự điền tên, email, địa chỉ hoặc thông tin thanh toán khi người dùng cho phép không?
- Có thể dùng select, radio hoặc checkbox phù hợp thay cho nhập văn bản tự do không?
- Có thể chia bước mà không làm mất dữ liệu không?
- Có cần yêu cầu tạo tài khoản trước khi người dùng hoàn thành tác vụ không?
- Có thể giải thích trước thời gian xử lý hoặc giấy tờ cần chuẩn bị không?

Không nên rút gọn biểu mẫu bằng cách bỏ nhãn, bỏ hướng dẫn hoặc gom nhiều trường vào một ô không rõ nghĩa. Mục tiêu là giảm thao tác không cần thiết nhưng vẫn bảo đảm dữ liệu chính xác.

## 4. Kiểm tra nút bấm và hành động

Nút bấm thực hiện hành động tại chỗ: gửi biểu mẫu, thêm giỏ hàng, mở bộ lọc, lưu lựa chọn, phát video hoặc mở menu. Người dùng cần phân biệt nút hành động với liên kết điều hướng.

### 4.1. Dùng button cho hành động

Ví dụ:

```html
<button type="button" id="add-to-cart">
  Thêm vào giỏ hàng
</button>
```

Nút phải có loại phù hợp:

- `type="button"` cho hành động không gửi form.
- `type="submit"` cho nút gửi biểu mẫu.
- `type="reset"` chỉ khi thật sự cần đặt lại form; thường không nên cung cấp nút này nếu người dùng dễ mất dữ liệu.

Trong biểu mẫu, `<button>` mặc định có thể hoạt động như submit tùy ngữ cảnh. Hãy khai báo `type` rõ ràng để tránh nút mở menu hoặc nút tăng số lượng vô tình gửi form.

### 4.2. Dùng anchor cho điều hướng

Nếu thao tác đưa người dùng sang URL khác, dùng `<a href>` thay vì button:

```html
<a href="/thanh-toan/">Tiến hành thanh toán</a>
```

Không dùng button chỉ vì có thể gắn `onclick` để đổi trang. Liên kết giúp hỗ trợ mở tab mới, sao chép URL, lịch sử trình duyệt và khám phá nội dung.

### 4.3. Tên nút cần mô tả hành động

Nhãn như “OK”, “Tiếp tục” hoặc “Gửi” có thể quá chung nếu đứng riêng. Khi có thể, dùng hành động cụ thể:

- “Thêm vào giỏ hàng”.
- “Lưu địa chỉ”.
- “Gửi yêu cầu tư vấn”.
- “Áp dụng bộ lọc”.
- “Tải hóa đơn PDF”.

Nếu nút chỉ có icon, cung cấp accessible name bằng văn bản ẩn hoặc `aria-label` phù hợp. Icon trang trí nên được ẩn khỏi cây accessibility.

### 4.4. Phản hồi sau khi nhấn

Mỗi nút cần thể hiện trạng thái:

| Trạng thái | Biểu hiện gợi ý | Điều cần kiểm tra |
|---|---|---|
| Bình thường | Nhãn và kiểu nút rõ ràng | Người dùng nhận biết có thể thao tác |
| Đang xử lý | Spinner hoặc nhãn “Đang lưu…” | Tránh nhấn lặp và báo trạng thái |
| Thành công | Thông báo hoặc cập nhật nội dung | Xác nhận hành động đã hoàn tất |
| Thất bại | Thông báo lỗi và cách thử lại | Không mất dữ liệu hoặc trạng thái trước đó |
| Không khả dụng | Trạng thái disabled và lý do nếu cần | Người dùng hiểu vì sao không thể thao tác |

Không chỉ thay màu nút sau khi nhấn. Cần thông báo bằng văn bản hoặc vùng trạng thái để người dùng trình đọc màn hình cũng nhận được phản hồi.

### 4.5. Ngăn gửi lặp và hành động trùng

Trên mạng di động, request có thể chậm khiến người dùng nhấn nhiều lần. Với hành động tạo đơn hàng, thanh toán hoặc gửi yêu cầu:

- Hiển thị trạng thái đang xử lý ngay sau lần nhấn hợp lệ.
- Ngăn kích hoạt lặp trong khi request đang chạy.
- Dùng cơ chế idempotency ở server cho hành động quan trọng khi phù hợp.
- Không dựa vào disabled ở giao diện làm biện pháp duy nhất để chống request trùng.
- Nếu request timeout, cho người dùng biết trạng thái chưa xác định và hướng dẫn kiểm tra trước khi gửi lại.

### 4.6. Tránh vùng nhấn bị che hoặc dịch chuyển

Nút có thể trông lớn nhưng vẫn không dùng được nếu:

- Một banner cookie phủ lên nút.
- Sticky footer che phần dưới màn hình.
- Overlay trong suốt bắt sự kiện chạm.
- Bố cục dịch chuyển ngay trước khi người dùng chạm.
- Nút bị đặt quá sát mép hoặc sát các điều khiển khác.

Kiểm tra hit area thực tế, z-index, vị trí sticky/fixed và thay đổi bố cục trong lúc tải.

## 5. Kích thước vùng chạm và khoảng cách giữa các mục

Vùng tương tác (touch target) là diện tích mà người dùng có thể chạm để kích hoạt một điều khiển. Vùng chạm có thể lớn hơn icon hoặc chữ nhìn thấy. Trên màn hình nhỏ, vùng chạm quá bé hoặc quá sát nhau dễ gây nhấn nhầm.

### 5.1. Phân biệt kích thước hình ảnh và hit area

Một icon menu có thể chỉ rộng 16 CSS px, nhưng vùng bấm xung quanh có thể rộng 44 CSS px. Điều quan trọng là diện tích thực sự nhận thao tác, không chỉ kích thước hình vẽ.

Ví dụ CSS:

```css
.icon-button {
  display: inline-grid;
  place-items: center;
  min-width: 44px;
  min-height: 44px;
  padding: 8px;
}

.icon-button svg {
  width: 20px;
  height: 20px;
}
```

Đây là ví dụ kích thước thực hành cho một nút icon; cần kiểm tra layout và khoảng cách để các vùng chạm không chồng lấn.

### 5.2. Hiểu các hướng dẫn kích thước

Một số tiêu chuẩn và hướng dẫn thường được dùng:

| Nguồn | Kích thước tham khảo | Ý nghĩa |
|---|---:|---|
| WCAG 2.2 AA, Success Criterion 2.5.8 Target Size (Minimum) | 24 × 24 CSS px | Mức tối thiểu có các ngoại lệ được định nghĩa, gồm ngoại lệ khoảng cách và một số trường hợp đặc biệt |
| WCAG 2.2 AAA, Success Criterion 2.5.5 Target Size (Enhanced) | 44 × 44 CSS px | Mức nâng cao, không phải tiêu chí AA bắt buộc |
| Apple Human Interface Guidelines | Khoảng 44 × 44 pt | Khuyến nghị vùng tương tác cho giao diện nền tảng Apple |
| Material Design | Khoảng 48 × 48 dp | Kích thước target thường dùng trong hệ thiết kế Material |

CSS px, point (pt) và density-independent pixel (dp) là các đơn vị trong những hệ quy chiếu khác nhau; không nên coi chúng là một đơn vị vật lý giống nhau. Khi kiểm tra website, dùng CSS pixel theo tiêu chí WCAG và kiểm tra thực tế trên thiết bị.

### 5.3. Khoảng cách giữa các vùng chạm

Hai nút đặt sát nhau có thể khiến người dùng vô tình kích hoạt nút bên cạnh. Cần tạo khoảng cách đủ để ngón tay phân biệt được mục tiêu.

Kiểm tra đặc biệt với:

- Icon tăng/giảm số lượng.
- Nút đóng modal cạnh nút xác nhận.
- Các lựa chọn radio/checkbox.
- Link nhỏ trong đoạn văn.
- Các nút hành động trong thẻ sản phẩm.
- Nút phân trang và điều hướng carousel.

WCAG 2.2 AA có tiêu chí kích thước tối thiểu 24 × 24 CSS px với các ngoại lệ cụ thể; một ngoại lệ liên quan đến khoảng cách yêu cầu vùng tròn đường kính 24 CSS px đặt ở tâm bounding box của target không giao với target khác. Trong thiết kế thực tế, nên tạo vùng chạm lớn và khoảng cách thoải mái hơn khi không gian cho phép.

### 5.4. Không làm tăng vùng chạm theo cách gây chồng lấn

Có thể dùng padding hoặc pseudo-element để tăng hit area, nhưng cần kiểm tra vùng mở rộng không chồng lên mục bên cạnh. Nếu hai vùng nhận thao tác giao nhau, kết quả có thể khó đoán.

Không đặt một overlay vô hình lớn lên cả nhóm nút để làm chúng dễ chạm hơn. Mỗi vùng tương tác phải có ranh giới rõ và kích hoạt đúng điều khiển.

### 5.5. Kích thước chữ và khả năng đọc

Vùng chạm đủ lớn chưa đủ nếu chữ trong nút hoặc nhãn quá nhỏ. Hãy kiểm tra:

- Nội dung có đọc được ở kích thước màn hình thực không?
- Người dùng có thể phóng to mà không mất chức năng?
- Text có bị cắt hoặc tràn khỏi nút không?
- Màu chữ và nền có đủ tương phản không?
- Trạng thái focus, hover và active có thể nhận biết không?

## 6. Kiểm tra responsive, viewport và bố cục tương tác

### 6.1. Khai báo viewport phù hợp

Trang mobile thường cần khai báo viewport:

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

Thiếu viewport phù hợp có thể khiến trình duyệt mobile hiển thị trang theo chiều rộng layout desktop rồi thu nhỏ, làm chữ và điều khiển quá nhỏ.

Không nên đặt `user-scalable=no` hoặc giới hạn zoom theo cách ngăn người dùng phóng to. Khả năng zoom là một phần quan trọng của khả năng tiếp cận.

### 6.2. Không dùng chiều rộng cố định cho form và menu

Ví dụ không phù hợp:

```css
.contact-form {
  width: 640px;
}
```

Trên viewport hẹp, biểu mẫu có thể tràn ngang. Nên dùng kích thước linh hoạt:

```css
.contact-form {
  width: min(100% - 32px, 640px);
  margin-inline: auto;
}

input,
select,
textarea,
button {
  max-width: 100%;
}
```

### 6.3. Sticky header và bottom navigation

Thanh điều hướng cố định có thể giúp người dùng thao tác nhanh nhưng cũng có thể che tiêu đề, trường nhập hoặc nội dung neo đến.

Kiểm tra:

- Sticky header có chiếm quá nhiều chiều cao viewport không?
- Khi cuộn đến anchor, tiêu đề có bị header che không?
- Bottom navigation có che nút gửi hoặc nội dung cuối trang không?
- Bàn phím có đẩy hoặc phủ thanh cố định không?
- Khi xoay ngang, giao diện có còn đủ không gian không?

Có thể dùng `scroll-margin-top` cho mục tiêu anchor và padding phù hợp cho vùng nội dung, nhưng cần xác minh trên trình duyệt thật.

### 6.4. Modal, cookie banner và chatbot

Các lớp phủ thường tạo cản trở nếu xuất hiện cùng lúc. Ví dụ cookie banner che nút thêm giỏ hàng, chatbot che nút gửi biểu mẫu hoặc modal không có nút đóng dễ tìm.

Hãy kiểm tra:

- Người dùng có thể đóng hoặc thu gọn lớp phủ không?
- Lớp phủ có xuất hiện lại quá thường xuyên không?
- Có chặn nội dung chính trước khi người dùng hiểu trang không?
- Nút từ chối và chấp nhận có dễ tìm và có vùng chạm tương đương không?
- Chatbot có thể được di chuyển hoặc đóng khi che điều khiển quan trọng không?
- Focus có được quản lý khi modal mở và đóng không?

### 6.5. Không phụ thuộc hover

Các chức năng quan trọng phải dùng được bằng chạm và bàn phím. Hover có thể bổ sung thông tin trên thiết bị hỗ trợ, nhưng không nên là cách duy nhất để mở menu, xem giá, hiển thị tooltip hoặc truy cập nút hành động.

## 7. Accessibility cho điều hướng và tương tác

Khả năng tiếp cận không phải bước kiểm tra riêng sau khi giao diện hoàn tất. Nó ảnh hưởng đến cách người dùng nhận biết, di chuyển và thao tác trên website.

### 7.1. Thứ tự focus hợp lý

Khi dùng bàn phím, thứ tự Tab nên đi theo thứ tự đọc và thứ tự tác vụ. Tránh:

- Đưa focus đến phần tử ẩn.
- Dùng `tabindex` dương để ép thứ tự không tự nhiên.
- Để focus biến mất khi menu hoặc modal mở.
- Đóng modal nhưng không đưa focus về nút đã mở nó.
- Để người dùng Tab vào nội dung nền khi một modal thực sự đang khóa tương tác.

### 7.2. Focus indicator phải nhìn thấy

Không xóa outline mặc định nếu không có trạng thái focus thay thế rõ ràng. Ví dụ:

```css
a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible {
  outline: 3px solid #1457d9;
  outline-offset: 2px;
}
```

Màu trong ví dụ chỉ mang tính minh họa; cần kiểm tra độ tương phản với nền thực tế và bảo đảm outline không bị cắt bởi container.

### 7.3. Không chỉ dùng màu sắc để báo trạng thái

Nếu trường lỗi chỉ chuyển viền sang đỏ, người mù màu hoặc trình đọc màn hình có thể không nhận ra. Hãy kết hợp:

- Văn bản mô tả lỗi.
- Icon hoặc dấu hiệu hình ảnh có ý nghĩa.
- `aria-invalid` và `aria-describedby` khi phù hợp.
- Trạng thái thành công/thất bại được thông báo bằng văn bản.

### 7.4. Vùng trạng thái và thông báo động

Khi tải thêm, gửi form hoặc thêm sản phẩm vào giỏ, nội dung thay đổi có thể cần thông báo bằng vùng trạng thái:

```html
<p id="cart-status" role="status" aria-live="polite">
  Đã thêm sản phẩm vào giỏ hàng.
</p>
```

Không lạm dụng thông báo liên tục. Chỉ thông báo những thay đổi quan trọng để người dùng trình đọc màn hình không bị gián đoạn.

### 7.5. Kích thước văn bản và zoom

Thử phóng to trang đến 200% và kiểm tra nội dung, form, menu và nút vẫn sử dụng được. Không khóa zoom bằng viewport meta. Ở mức phóng to lớn, layout có thể chuyển thành một cột nhưng không được làm mất chức năng hoặc yêu cầu cuộn ngang cho nội dung thông thường.

## 8. Liên hệ với SEO và chuyển đổi

Trải nghiệm mobile ảnh hưởng đến khả năng người dùng tìm thấy nội dung và hoàn thành hành động. Các vấn đề điều hướng hoặc tương tác có thể gây tác động gián tiếp đến hiệu quả SEO và kinh doanh.

### 8.1. Điều hướng rõ giúp khám phá nội dung

Liên kết nội bộ có `href` giúp crawler khám phá các URL và hiểu mối quan hệ giữa các trang. Menu mobile có thể thu gọn về mặt giao diện, nhưng đường dẫn đến danh mục, sản phẩm và bài viết quan trọng vẫn cần có trong cấu trúc liên kết có thể truy cập.

Không nên để nội dung quan trọng chỉ xuất hiện sau khi nhấn một nút JavaScript không tạo URL. Nếu có tải thêm, bộ lọc hoặc submenu, hãy cung cấp liên kết và cấu trúc phù hợp với chức năng.

### 8.2. Mobile-first indexing và tính đầy đủ nội dung

Google chủ yếu dùng phiên bản mobile của nội dung để lập chỉ mục. Vì vậy, phiên bản mobile cần cung cấp nội dung chính, tiêu đề, dữ liệu có cấu trúc và các liên kết quan trọng mà website muốn được khám phá.

Việc thu gọn nội dung trong accordion hoặc tab có thể phù hợp với trải nghiệm mobile nếu nội dung vẫn được cung cấp và truy cập đúng cách. Tránh loại bỏ thông tin quan trọng khỏi phiên bản mobile chỉ để làm trang ngắn hơn.

### 8.3. Biểu mẫu tốt giúp người dùng hoàn thành tác vụ

Một biểu mẫu khó điền có thể làm giảm đăng ký, yêu cầu tư vấn, mua hàng hoặc gửi liên hệ. Dù tỷ lệ chuyển đổi không phải một tín hiệu xếp hạng trực tiếp đơn giản, việc người dùng không thể hoàn thành tác vụ làm giảm giá trị thực tế của traffic tìm kiếm.

### 8.4. Nút và vùng chạm tốt giảm thao tác nhầm

Nút đủ lớn, có nhãn rõ và phản hồi phù hợp giúp giảm thao tác sai. Điều này đặc biệt quan trọng với hành động mua hàng, thanh toán, đặt lịch hoặc gửi yêu cầu.

### 8.5. Tránh lớp phủ gây cản trở

Banner, popup hoặc chatbot che nội dung chính có thể làm người dùng khó đọc và thao tác. Hãy thiết kế lớp phủ có thể đóng, không chiếm quá nhiều màn hình và không che những thành phần cần thiết để hoàn thành tác vụ.

## 9. Quy trình kiểm thử trên thiết bị di động

Một quy trình có thể lặp lại giúp phát hiện lỗi theo tác vụ thay vì chỉ ghi nhận cảm giác chung.

### 9.1. Chuẩn bị phạm vi

Chọn các loại trang quan trọng:

- Trang chủ và trang điều hướng chính.
- Trang danh mục có bộ lọc/sắp xếp.
- Trang sản phẩm có nút thêm giỏ hàng.
- Trang bài viết hoặc hướng dẫn.
- Trang liên hệ hoặc đăng ký.
- Trang thanh toán hoặc đặt lịch nếu có.

Chọn ít nhất một thiết bị iOS và Android phổ biến trong nhóm người dùng mục tiêu khi nguồn lực cho phép. Ghi rõ thiết bị, hệ điều hành, trình duyệt, kích thước viewport và ngày kiểm tra.

### 9.2. Kiểm tra điều hướng

1. Mở menu từ trạng thái đóng.
2. Đóng menu bằng nút đóng và bằng thao tác phù hợp.
3. Mở từng submenu.
4. Chạm từng mục điều hướng và xác nhận URL đích.
5. Mở liên kết trong tab mới nếu trình duyệt hỗ trợ.
6. Thử nút Back và Forward.
7. Thử menu bằng bàn phím và trình đọc màn hình.
8. Kiểm tra menu khi xoay màn hình và khi phóng to.

### 9.3. Kiểm tra biểu mẫu

1. Focus từng trường và xác nhận bàn phím phù hợp.
2. Kiểm tra nhãn, placeholder và hướng dẫn.
3. Thử autofill.
4. Gửi biểu mẫu rỗng để xem validation.
5. Nhập dữ liệu sai định dạng.
6. Sửa lỗi và gửi lại.
7. Mô phỏng mạng chậm hoặc lỗi server.
8. Xác nhận dữ liệu hợp lệ không bị mất.
9. Kiểm tra trạng thái thành công và thông báo cho trình đọc màn hình.

### 9.4. Kiểm tra nút bấm

1. Chạm mỗi nút ở nhiều vị trí trong vùng chạm.
2. Kiểm tra nút không bị lớp phủ che.
3. Nhấn nhanh nhiều lần để phát hiện hành động lặp.
4. Kiểm tra trạng thái loading, disabled, success và error.
5. Dùng bàn phím để focus và kích hoạt.
6. Kiểm tra nhãn truy cập được nếu nút chỉ có icon.

### 9.5. Kiểm tra touch target

- Đo vùng chạm thực tế, không chỉ icon.
- Kiểm tra khoảng cách giữa các nút cạnh nhau.
- Kiểm tra icon ở header, footer, carousel và form.
- Thử trên màn hình nhỏ.
- Kiểm tra vùng chạm không chồng lấn.
- Đánh giá theo WCAG 2.2 và hướng dẫn nền tảng mục tiêu.

### 9.6. Kiểm tra bằng DevTools

Chrome DevTools có thể hỗ trợ:

- Mô phỏng viewport và thiết bị.
- Kiểm tra overflow ngang.
- Xem kích thước phần tử và bounding box.
- Kiểm tra event listener và DOM.
- Kiểm tra console/network khi form hoặc menu gặp lỗi.
- Thử throttling mạng và CPU.
- Kiểm tra trạng thái focus và accessibility tree.

DevTools không thay thế thao tác trên thiết bị thật. Cảm giác chạm, bàn phím ảo, vùng safe area, thanh trình duyệt và cử chỉ hệ điều hành cần được xác minh trực tiếp.

## 10. Đo lường hành vi và tìm điểm rơi trong hành trình

Ngoài kiểm thử thủ công, có thể dùng analytics và RUM để tìm nơi người dùng gặp khó khăn.

### 10.1. Sự kiện có thể theo dõi

| Nhóm | Sự kiện gợi ý | Mục đích |
|---|---|---|
| Điều hướng | `menu_open`, `menu_item_click`, `submenu_open` | Xem menu có được sử dụng và mục nào được chọn |
| Biểu mẫu | `form_start`, `form_submit`, `form_error`, `form_success` | Đo tỷ lệ bắt đầu, lỗi và hoàn thành |
| Nút hành động | `add_to_cart`, `apply_filter`, `load_more` | Đo hành động chính |
| Tương tác | `modal_open`, `modal_close`, `accordion_toggle` | Phát hiện thành phần gây cản trở hoặc ít được dùng |

Tên sự kiện chỉ là ví dụ; cần tuân theo quy ước analytics của website. Không gửi dữ liệu cá nhân, nội dung trường nhập hoặc thông tin nhạy cảm vào analytics nếu không có cơ sở và kiểm soát phù hợp.

### 10.2. Đo tỷ lệ hoàn thành biểu mẫu

Có thể theo dõi:

\[
\text{Tỷ lệ hoàn thành} = \frac{\text{Số biểu mẫu gửi thành công}}{\text{Số lượt bắt đầu biểu mẫu}} \times 100\%
\]

Ví dụ, 500 lượt bắt đầu và 350 lượt gửi thành công:

\[
\frac{350}{500}\times 100\%=70\%
\]

Tỷ lệ thấp có thể đến từ biểu mẫu dài, validation khó hiểu, lỗi mạng, trường nhập không phù hợp hoặc người dùng chưa có đủ thông tin. Cần phân đoạn theo thiết bị, nguồn traffic và loại biểu mẫu trước khi kết luận.

### 10.3. Phân tích theo thiết bị và trình duyệt

Nếu tỷ lệ hoàn thành trên mobile thấp hơn desktop, hãy so sánh:

- Loại bàn phím được mở.
- Số trường phải nhập.
- Tỷ lệ lỗi validation.
- Thời gian hoàn thành.
- Tỷ lệ request thất bại.
- Tỷ lệ người dùng thoát ở từng bước.
- Kích thước viewport và trình duyệt.

Không kết luận rằng mobile là nguyên nhân chỉ từ chênh lệch tỷ lệ. Có thể traffic mobile đến từ chiến dịch hoặc nhóm người dùng khác với desktop.

### 10.4. Kết hợp dữ liệu định lượng và quan sát

Analytics cho biết người dùng dừng ở đâu; kiểm thử thực tế và phản hồi người dùng giúp giải thích vì sao. Có thể dùng session replay nếu được triển khai phù hợp quyền riêng tư, nhưng cần che dữ liệu nhạy cảm và không ghi lại nội dung trường nhập riêng tư.

## 11. Ví dụ thực hành: kiểm tra hành trình tư vấn trên mobile

Một website bán máy lọc nước có mục tiêu nhận yêu cầu tư vấn. Hành trình gồm mở menu, vào trang sản phẩm, chọn nút “Tư vấn”, điền biểu mẫu và gửi.

### 11.1. Kịch bản kiểm thử

1. Mở trang chủ trên điện thoại.
2. Chạm nút hamburger để mở menu.
3. Chọn danh mục máy lọc nước.
4. Mở một trang sản phẩm.
5. Chạm nút “Yêu cầu tư vấn”.
6. Điền tên, số điện thoại và email.
7. Gửi biểu mẫu.
8. Kiểm tra thông báo thành công và bước tiếp theo.

### 11.2. Phát hiện giả định

Trong lần kiểm tra giả định, nhóm phát hiện:

- Nút menu có icon nhỏ và vùng chạm hẹp.
- Menu chỉ mở khi hover trên desktop; trên mobile không có thao tác thay thế rõ ràng.
- Nút “Yêu cầu tư vấn” bị chatbot che ở viewport hẹp.
- Trường điện thoại dùng `type="text"` và không gợi ý bàn phím số.
- Nhãn email chỉ là placeholder nên biến mất sau khi nhập.
- Khi gửi biểu mẫu, nút không đổi trạng thái và người dùng có thể nhấn nhiều lần.
- Thông báo lỗi chỉ đổi viền đỏ, không nói cách sửa.

### 11.3. Hướng khắc phục

- Dùng button có `aria-expanded` và submenu hoạt động bằng chạm.
- Giữ các mục danh mục là anchor có `href`.
- Tăng vùng chạm nút menu và tạo khoảng cách với icon khác.
- Di chuyển hoặc thu gọn chatbot để không che nút tư vấn.
- Dùng `type="tel"`, `autocomplete="tel"` cho số điện thoại.
- Thêm label cố định cho từng trường.
- Hiển thị trạng thái đang gửi và ngăn submit lặp.
- Hiển thị thông báo lỗi bằng văn bản và liên kết với input.

### 11.4. Kiểm tra lại sau khi sửa

| Hạng mục | Tiêu chí đạt |
|---|---|
| Menu | Mở/đóng bằng chạm, nút có trạng thái và tên rõ |
| Liên kết | Mỗi mục điều hướng có `href` đúng |
| Nút tư vấn | Không bị chatbot hoặc bottom bar che |
| Vùng chạm | Đủ lớn, không chồng lấn và dễ nhấn |
| Trường điện thoại | Bàn phím phù hợp, label và autocomplete đúng |
| Trường email | Có label, type email và validation dễ hiểu |
| Gửi biểu mẫu | Có loading, chống gửi lặp và xác nhận thành công |
| Lỗi | Chỉ rõ trường và cách sửa, dữ liệu hợp lệ được giữ |
| Accessibility | Focus, bàn phím và trình đọc màn hình hoạt động |

## 12. Những lỗi thường gặp

- **Dùng div làm nút:** thiếu ngữ nghĩa và hành vi bàn phím mặc định.
- **Menu chỉ hoạt động bằng hover:** người dùng cảm ứng không có cách mở rõ ràng.
- **Menu mobile không có href:** crawler và người dùng thiếu URL đích thực.
- **Nút hamburger không có trạng thái:** người dùng không biết menu đang mở hay đóng.
- **Submenu tự đóng ngoài ý muốn:** người dùng không thể chạm vào mục bên trong.
- **Placeholder thay label:** người dùng quên ý nghĩa trường sau khi nhập.
- **Dùng sai input type:** bàn phím không phù hợp, tăng lỗi nhập liệu.
- **Dùng number cho số điện thoại:** có thể làm mất số 0 đầu hoặc xử lý dữ liệu sai.
- **Form không giữ dữ liệu khi lỗi:** người dùng phải nhập lại.
- **Thông báo lỗi chỉ dựa vào màu:** không đủ rõ với nhiều người dùng.
- **Nút submit không có loading:** người dùng nhấn nhiều lần và tạo request trùng.
- **Vùng chạm quá nhỏ hoặc quá sát:** tăng nguy cơ nhấn nhầm.
- **Icon lớn nhưng hit area nhỏ:** hình vẽ không phản ánh diện tích thao tác.
- **Sticky footer che nút:** người dùng không thể hoàn tất tác vụ.
- **Popup và chatbot chồng nhau:** che nội dung và điều khiển quan trọng.
- **Khóa zoom:** gây khó khăn cho người cần phóng to.
- **Chỉ thử bằng DevTools:** bỏ sót bàn phím ảo và hành vi cảm ứng thực tế.
- **Chỉ kiểm tra desktop:** không phát hiện lỗi riêng trên mobile.
- **Đo analytics mà không bảo vệ dữ liệu:** có thể thu thập thông tin cá nhân không cần thiết.

## 13. Checklist kiểm tra mobile navigation và tương tác

### Điều hướng

- [ ] Nút mở menu dùng phần tử button và có accessible name.
- [ ] Trạng thái mở/đóng được cập nhật qua `aria-expanded`.
- [ ] Nút menu có `aria-controls` trỏ đến vùng menu tương ứng.
- [ ] Các mục điều hướng dùng `<a href>` với URL thật.
- [ ] Submenu hoạt động bằng chạm và bàn phím, không phụ thuộc hover.
- [ ] Menu dài có thể cuộn và không bị cắt khỏi viewport.
- [ ] Drawer/modal quản lý focus, Escape và thao tác đóng phù hợp.
- [ ] Trang hiện tại và breadcrumb dễ nhận biết.

### Biểu mẫu

- [ ] Mỗi trường có label gắn với input.
- [ ] Input type, inputmode và autocomplete phù hợp dữ liệu.
- [ ] Thứ tự trường hợp lý và chỉ yêu cầu dữ liệu cần thiết.
- [ ] Bàn phím không che trường hoặc nút gửi.
- [ ] Validation phía client và server hoạt động.
- [ ] Lỗi chỉ rõ trường và cách sửa, không chỉ dùng màu sắc.
- [ ] Dữ liệu hợp lệ được giữ khi gửi thất bại.
- [ ] Có trạng thái loading, success và error.
- [ ] Biểu mẫu dài có hướng dẫn và tiến độ khi cần.

### Nút bấm và vùng tương tác

- [ ] Hành động dùng button, điều hướng dùng anchor.
- [ ] Nút có nhãn mô tả và type đúng.
- [ ] Có phản hồi sau thao tác.
- [ ] Ngăn gửi lặp với hành động quan trọng.
- [ ] Vùng chạm đủ lớn theo WCAG và hướng dẫn nền tảng.
- [ ] Các vùng chạm có khoảng cách, không chồng lấn.
- [ ] Nút không bị overlay, sticky header hoặc chatbot che.
- [ ] Trạng thái focus nhìn thấy và có tương phản phù hợp.

### Responsive và kiểm thử

- [ ] Có viewport meta phù hợp và không khóa zoom.
- [ ] Không có overflow ngang ở viewport hẹp.
- [ ] Kiểm tra portrait, landscape và phóng to 200%.
- [ ] Thử trên thiết bị iOS/Android và trình duyệt mục tiêu.
- [ ] Thử bằng cảm ứng, bàn phím và trình đọc màn hình.
- [ ] Thử mạng chậm, lỗi request và tải lại khi cần.
- [ ] Kiểm tra các sự kiện analytics mà không gửi dữ liệu nhạy cảm.
- [ ] Ghi thiết bị, phiên bản, bước tái hiện, ảnh chụp và mức độ ảnh hưởng của lỗi.

## Kết luận

Kiểm tra mobile UX cần tập trung vào việc người dùng có tìm được nội dung, nhập dữ liệu và hoàn thành hành động một cách chính xác hay không. Điều hướng nên dùng liên kết có `href` cho các đích trang và button có trạng thái rõ cho thao tác mở/đóng. Biểu mẫu cần label, input type phù hợp, validation dễ hiểu và phản hồi sau khi gửi. Nút bấm cần đúng ngữ nghĩa, có trạng thái và vùng chạm đủ lớn; các mục tương tác phải có khoảng cách, không bị lớp phủ che và dùng được bằng bàn phím. Kết hợp kiểm thử thiết bị thật, DevTools, accessibility và analytics sẽ giúp phát hiện lỗi mà việc chỉ xem trang ở một kích thước màn hình không thể tìm ra, đồng thời bảo đảm người dùng và crawler tiếp cận được nội dung quan trọng.
