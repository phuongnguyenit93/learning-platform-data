# Kiểm tra liên kết có href và khả năng mở trực tiếp từng trang trong danh sách tải thêm

Website dùng JavaScript để tải thêm sản phẩm, bài viết hoặc kết quả khi người dùng nhấn “Xem thêm” hay cuộn xuống cuối trang. Cách làm này có thể tạo trải nghiệm liền mạch, nhưng cũng dễ khiến các mục phía sau chỉ xuất hiện sau một thao tác mà crawler không thực hiện. Nếu danh sách không có các URL phân trang ổn định và liên kết HTML có `href`, công cụ tìm kiếm có thể khó khám phá nội dung ở những trang sâu.

Để nội dung tải thêm có thể được khám phá tốt, mỗi phần của danh sách cần có URL riêng, liên kết điều hướng đến URL đó phải thể hiện bằng phần tử `<a href="...">`, và URL phải mở trực tiếp được khi người dùng hoặc crawler truy cập mà không cần đi qua trang đầu hay tạo trạng thái bằng một lần nhấp trước đó. JavaScript có thể nâng cấp liên kết thành thao tác tải thêm tại chỗ, nhưng cần giữ đường dẫn thật và bảo đảm URL phân trang vẫn trả đúng nội dung khi mở độc lập.

Bài học này hướng dẫn cách phân biệt liên kết thật với phần tử click giả lập, thiết kế phân trang cho nút tải thêm và infinite scroll, kiểm tra direct access, xử lý render phía máy chủ và phía trình duyệt, đồng thời bảo đảm trải nghiệm bàn phím và trình đọc màn hình.

## 1. Vì sao liên kết có href quan trọng?

Crawler khám phá nhiều URL thông qua các liên kết trên trang. Một liên kết HTML chuẩn có dạng:

```html
<a href="/tin-tuc/?page=2">Trang tiếp theo</a>
```

Thuộc tính `href` chứa địa chỉ đích rõ ràng. Trình duyệt có thể mở URL khi người dùng nhấp, mở trong tab mới hoặc sao chép địa chỉ; crawler cũng có thể trích xuất URL từ HTML để khám phá trang tiếp theo.

Ngược lại, một phần tử chỉ có sự kiện JavaScript:

```html
<div onclick="loadNextPage()">Xem thêm</div>
```

không phải là liên kết HTML. Nó không cung cấp URL đích trong `href`. Crawler có thể không thực hiện thao tác click để kích hoạt hàm `loadNextPage()`, vì vậy không nên dựa vào phần tử này làm đường duy nhất để khám phá nội dung.

### 1.1. Liên kết thật và phần tử click giả lập

| Cách triển khai | Có URL đích trong HTML? | Hành vi chính | Đánh giá cho khám phá URL |
|---|---|---|---|
| `<a href="/list/?page=2">` | Có | Điều hướng đến URL | Phù hợp để crawler tìm URL đích |
| `<a href="/list/?page=2" onclick="...">` | Có | Có thể điều hướng hoặc được JavaScript nâng cấp | Giữ được URL đích nếu triển khai đúng |
| `<button onclick="loadMore()">` | Không | Thực hiện hành động tải thêm tại chỗ | Cần có liên kết phân trang crawlable riêng |
| `<div onclick="loadMore()">` | Không | Click tùy biến | Không nên dùng làm đường điều hướng nội dung |
| `<a href="#" data-page="2">` | Không có URL trang đích thực | Thay đổi trạng thái bằng script | Không đủ để mô tả trang tiếp theo |
| `<a href="javascript:void(0)">` | Không có URL trang đích | Chạy JavaScript | Không dùng cho liên kết nội dung |

### 1.2. href phải chứa URL có ý nghĩa

Không chỉ cần có thuộc tính `href`; giá trị của nó cũng phải là URL thật, ổn định và trỏ đến đúng trang.

Ví dụ không phù hợp:

```html
<a href="#">Xem thêm</a>
<a href="javascript:void(0)">Trang 2</a>
<a data-href="/tin-tuc/?page=2">Trang tiếp theo</a>
```

Các ví dụ này không cung cấp một URL phân trang có thể mở trực tiếp bằng điều hướng thông thường. `data-href` chỉ là thuộc tính dữ liệu tùy chỉnh; crawler không coi nó như `href`.

Ví dụ phù hợp:

```html
<a href="/tin-tuc/?page=2">Trang tiếp theo</a>
```

### 1.3. Dùng đúng phần tử theo mục đích

- Dùng `<a href>` khi người dùng chuyển đến một URL khác.
- Dùng `<button>` khi người dùng thực hiện hành động tại chỗ, chẳng hạn mở menu, đóng hộp thoại hoặc gửi biểu mẫu.
- Nếu nút “Xem thêm” tải nội dung từ URL trang kế tiếp, cần có liên kết phân trang thật để cung cấp đường đi crawlable. Có thể dùng chính liên kết đó làm cơ chế nâng cấp bằng JavaScript.

Không dùng `<div>` hoặc `<span>` có `onclick` để giả lập liên kết. Cách làm này thường gây khó khăn cho bàn phím, trình đọc màn hình, thao tác mở tab mới và crawler.

## 2. Danh sách tải thêm cần có mô hình URL phân trang

Một danh sách dài nên được chia thành các trang có URL xác định. Ví dụ:

```text
/may-loc-nuoc/
/may-loc-nuoc/?page=2
/may-loc-nuoc/?page=3
/may-loc-nuoc/?page=4
```

Mỗi URL đại diện cho một phần dữ liệu cụ thể. Khi mở trực tiếp `/may-loc-nuoc/?page=3`, máy chủ phải trả về đúng các sản phẩm thuộc trang 3, không yêu cầu người dùng phải mở trang 1 rồi nhấn “Xem thêm” hai lần.

### 2.1. URL phân trang phải ổn định

URL ổn định có các đặc điểm:

- Cùng một URL dẫn đến cùng một phần danh sách trong điều kiện dữ liệu không thay đổi.
- URL có thể được tải trực tiếp từ thanh địa chỉ hoặc mở trong tab mới.
- Không phụ thuộc vào session tạm thời hoặc trạng thái JavaScript chỉ tồn tại trong bộ nhớ trình duyệt.
- Có quy tắc rõ ràng cho trang đầu, trang cuối và giá trị ngoài phạm vi.
- Có thể được liên kết từ các trang khác bằng `href`.

Nếu thứ tự danh sách thay đổi liên tục theo thời gian, ví dụ tin tức mới được chèn lên đầu, trang 2 có thể dịch chuyển nội dung. Đây là hành vi bình thường với danh sách động, nhưng cần tránh tạo URL ngẫu nhiên cho mỗi lần tải. Với nội dung cần tham chiếu lâu dài, có thể dùng phân trang theo ID hoặc cursor ổn định nếu hệ thống hỗ trợ và URL vẫn mở trực tiếp được.

### 2.2. URL phải trả đúng nội dung khi mở độc lập

Một URL trang 3 không nên chỉ hoạt động sau khi JavaScript đã lưu các trang 1 và 2 vào state. Khi request trực tiếp, ứng dụng cần xác định trang dựa trên URL và trả nội dung tương ứng.

Ví dụ, khi mở:

```text
https://www.example.com/tin-tuc/?page=3
```

phản hồi cần chứa hoặc render được các bài viết thuộc trang 3. Nếu server chỉ trả app shell chung và JavaScript cần một biến `currentPage=2` được thiết lập từ những lần nhấp trước, URL không thực sự độc lập.

### 2.3. Trang đầu và cách biểu diễn page=1

Website có thể dùng `/tin-tuc/` cho trang đầu và `/tin-tuc/?page=2` cho trang hai. Không nhất thiết phải có thêm `/tin-tuc/?page=1` nếu nó chỉ là bản sao của URL trang đầu.

Hãy chuẩn hóa một cách biểu diễn:

```text
/tin-tuc/             Trang 1
/tin-tuc/?page=2      Trang 2
/tin-tuc/?page=3      Trang 3
```

Nếu `?page=1` vẫn được ứng dụng hỗ trợ, hãy chuyển về URL trang đầu hoặc xử lý canonical phù hợp để tránh hai URL đại diện cho cùng một phần dữ liệu.

### 2.4. Xử lý trang cuối và số trang không hợp lệ

Không để liên kết “Trang tiếp theo” tiếp tục xuất hiện khi đã hết dữ liệu. Với URL ngoài phạm vi, ví dụ `?page=999999`, cần trả trạng thái phù hợp với logic ứng dụng thay vì trả `200 OK` cho một trang rỗng không có ý nghĩa.

Tùy trường hợp:

- Trang không tồn tại: trả `404` nếu số trang nằm ngoài phạm vi hợp lệ.
- Trang cuối có nội dung: trả `200` và không có liên kết next.
- Danh sách tạm thời rỗng nhưng danh mục vẫn tồn tại: hiển thị trạng thái phù hợp, không tự động coi mọi URL là 404.

## 3. Triển khai phân trang bằng liên kết HTML

Ví dụ danh sách tin tức gồm ba trang:

```html
<main>
  <h1>Tin tức</h1>

  <section aria-label="Danh sách tin tức">
    <article>
      <h2><a href="/tin-tuc/huong-dan-chon-may-loc/">Hướng dẫn chọn máy lọc nước</a></h2>
    </article>
    <article>
      <h2><a href="/tin-tuc/bao-tri-loi-loc/">Lịch bảo trì lõi lọc</a></h2>
    </article>
  </section>

  <nav aria-label="Phân trang">
    <a href="/tin-tuc/" aria-current="page">1</a>
    <a href="/tin-tuc/?page=2">2</a>
    <a href="/tin-tuc/?page=3">3</a>
    <a href="/tin-tuc/?page=2">Trang tiếp theo</a>
  </nav>
</main>
```

Đây là ví dụ minh họa cấu trúc. Trên trang 2, liên kết trang hiện tại cần được đánh dấu đúng và liên kết “Trang tiếp theo” phải trỏ đến trang 3. Không nên giữ một liên kết `href` giả cho mục hiện tại.

### 3.1. Không dựa vào click handler để tạo URL

Ví dụ sau không cung cấp đường dẫn cho crawler:

```html
<button type="button" onclick="loadPage(2)">
  Trang tiếp theo
</button>
```

Nếu chỉ dùng button, người dùng có thể tải thêm trong giao diện nhưng crawler không có một liên kết điều hướng chuẩn để khám phá URL trang 2. Hãy bổ sung phân trang HTML có `href` hoặc dùng liên kết thật làm điểm kích hoạt cho chức năng tải thêm.

### 3.2. Không ẩn toàn bộ liên kết phân trang khỏi HTML ban đầu

Một số website chỉ tạo các liên kết trang sau khi người dùng nhấn nút hoặc khi JavaScript chạy. Dù Google có khả năng render JavaScript trong nhiều trường hợp, việc chỉ dựa vào tương tác không cần thiết làm tăng độ phức tạp và rủi ro khám phá.

Nên để liên kết phân trang có URL thật xuất hiện trong HTML được trả về hoặc trong HTML render ổn định. Nếu cần ẩn về mặt giao diện khi JavaScript hoạt động, vẫn phải bảo đảm liên kết được thể hiện trong cấu trúc HTML và có thể truy cập khi JavaScript không chạy.

### 3.3. Không cần dùng rel=next/prev để Google hiểu phân trang

Google đã thông báo không còn dùng `rel="next"` và `rel="prev"` như tín hiệu lập chỉ mục. Website vẫn có thể sử dụng các thuộc tính này nếu có lý do tương thích với hệ thống khác, nhưng không nên dựa vào chúng thay cho các liên kết `<a href>` thực tế giữa các trang.

Điều quan trọng là từng trang có URL ổn định, nội dung tương ứng và liên kết crawlable đến các phần tiếp theo.

## 4. Nút “Xem thêm” và progressive enhancement

Nút “Xem thêm” thường tải trang kế tiếp rồi nối các mục mới vào cuối danh sách hiện tại. Trải nghiệm này có thể được triển khai mà vẫn giữ đường dẫn thật.

### 4.1. Dùng anchor làm đường dẫn cơ sở

Ví dụ:

```html
<section id="product-list" aria-label="Sản phẩm">
  <!-- Các sản phẩm của trang hiện tại -->
</section>

<p id="load-status" aria-live="polite"></p>

<nav aria-label="Điều hướng danh sách">
  <a href="/may-loc-nuoc/?page=2" data-load-more>
    Xem thêm sản phẩm
  </a>
</nav>
```

Không có JavaScript, liên kết vẫn đưa người dùng đến trang 2. Khi JavaScript hoạt động, script có thể bắt sự kiện click, tải URL trong `href`, trích xuất các sản phẩm mới và nối chúng vào danh sách hiện tại.

### 4.2. Progressive enhancement hoạt động ra sao?

Progressive enhancement bắt đầu từ HTML có chức năng cơ bản, sau đó dùng JavaScript để nâng cấp trải nghiệm:

1. Server trả danh sách hiện tại và liên kết đến trang kế tiếp.
2. Người dùng có thể nhấp liên kết để mở trang kế tiếp như một trang bình thường.
3. Nếu JavaScript sẵn sàng, script có thể tải URL trong `href` bằng `fetch`.
4. Nội dung trang tiếp theo được thêm vào danh sách hiện tại.
5. Liên kết “Xem thêm” được cập nhật sang URL trang tiếp theo, hoặc bị loại bỏ khi hết dữ liệu.
6. Nếu request lỗi, người dùng vẫn có thể mở `href` để điều hướng đến trang kế tiếp.

JavaScript không được tự tạo một địa chỉ khác với `href` rồi khiến hai đường đi không nhất quán. URL trong liên kết phải là nguồn sự thật cho trang tiếp theo.

### 4.3. Ví dụ nâng cấp bằng JavaScript

Đoạn mã dưới đây minh họa nguyên tắc: dùng `href` của liên kết làm URL tải dữ liệu, kiểm tra response, lấy các mục mới và cập nhật liên kết. Bộ chọn HTML cụ thể cần khớp với cấu trúc website.

```html
<section id="product-list" aria-label="Danh sách sản phẩm">
  <!-- Các article của trang hiện tại -->
</section>

<p id="load-status" aria-live="polite"></p>

<nav aria-label="Điều hướng danh sách">
  <a href="/may-loc-nuoc/?page=2" id="load-more">
    Xem thêm
  </a>
</nav>

<script>
  const link = document.querySelector("#load-more");
  const list = document.querySelector("#product-list");
  const status = document.querySelector("#load-status");

  link?.addEventListener("click", async (event) => {
    // Giữ hành vi điều hướng bình thường nếu không thể nâng cấp.
    if (!window.fetch || !list) return;

    event.preventDefault();
    const nextUrl = link.href;
    link.setAttribute("aria-disabled", "true");
    status.textContent = "Đang tải thêm sản phẩm...";

    try {
      const response = await fetch(nextUrl, {
        headers: { "X-Requested-With": "XMLHttpRequest" }
      });

      if (!response.ok) throw new Error("Không tải được trang tiếp theo");

      const html = await response.text();
      const documentNext = new DOMParser().parseFromString(html, "text/html");
      const nextItems = documentNext.querySelectorAll("#product-list article");
      nextItems.forEach((item) => list.append(item));

      const nextLink = documentNext.querySelector("#load-more");
      if (nextLink) {
        link.href = nextLink.href;
        link.removeAttribute("aria-disabled");
        status.textContent = `Đã tải thêm ${nextItems.length} sản phẩm.`;
      } else {
        link.remove();
        status.textContent = "Đã hiển thị tất cả sản phẩm.";
      }
    } catch (error) {
      // Cho phép người dùng điều hướng trực tiếp nếu tải thêm thất bại.
      link.removeAttribute("aria-disabled");
      status.textContent = "Không tải thêm được. Hãy mở trang tiếp theo.";
      window.location.href = nextUrl;
    }
  });
</script>
```

Đây là ví dụ minh họa, không phải một thư viện tải thêm hoàn chỉnh. Trong triển khai thực tế, cần xử lý chống nhấp lặp, trạng thái loading, hủy request khi cần, lỗi mạng, nội dung trùng, bảo mật HTML, cập nhật lịch sử trình duyệt nếu URL đại diện cho trạng thái hiện tại và khả năng tương thích với framework.

### 4.4. Nút thật và liên kết thật có vai trò khác nhau

Nếu “Xem thêm” chỉ gọi một API mà không có trang đích công khai, một `<button>` có thể đúng về ngữ nghĩa giao diện. Nhưng để crawler khám phá nội dung sâu, website vẫn cần các URL phân trang và liên kết HTML đến chúng ở một vị trí phù hợp.

Nếu mục tiêu là tải trang tiếp theo có thể mở trực tiếp, dùng anchor `href` làm đường dẫn cơ sở sẽ đơn giản và dễ dự phòng hơn. JavaScript có thể chặn click để tải tại chỗ, nhưng khi script lỗi hoặc bị tắt, liên kết vẫn hoạt động.

## 5. Infinite scroll cần đường dẫn phân trang ổn định

Infinite scroll tự động tải thêm nội dung khi người dùng cuộn gần cuối trang. Nếu không có URL phân trang riêng, phần nội dung phía sau có thể chỉ được tải sau một chuỗi sự kiện cuộn.

### 5.1. Vấn đề khi chỉ tải theo sự kiện cuộn

Ví dụ giao diện:

```html
<div id="feed"></div>
<div id="sentinel"></div>
```

JavaScript dùng `IntersectionObserver` để phát hiện khi `sentinel` đi vào viewport, sau đó gọi API lấy dữ liệu tiếp theo. Nếu API chỉ dùng cursor tạm thời trong bộ nhớ và không có URL công khai ổn định, crawler khó khám phá các phần dữ liệu sâu.

### 5.2. Kết hợp infinite scroll với URL phân trang

Một thiết kế tốt có thể:

- Dùng URL riêng cho từng trang dữ liệu.
- Có liên kết `href` đến trang tiếp theo trong HTML.
- Dùng infinite scroll để tự động tải nội dung khi người dùng cuộn.
- Duy trì phân trang truyền thống làm phương án dự phòng.
- Bảo đảm URL của từng trang mở trực tiếp và trả đúng nội dung.

Ví dụ:

```html
<section id="article-list">
  <!-- Nội dung trang hiện tại -->
</section>

<nav aria-label="Phân trang">
  <a href="/bai-viet/?page=2" id="next-page">Trang tiếp theo</a>
</nav>
```

JavaScript có thể tự tải `next-page.href` khi người dùng cuộn gần cuối, nhưng liên kết vẫn tồn tại trong HTML để cung cấp đường dẫn rõ ràng.

### 5.3. Không dựa vào cursor không thể tái tạo

Một API có thể trả cursor như:

```text
/api/items?cursor=eyJvZmZzZXQiOjIw...
```

Cursor có thể hữu ích để phân trang dữ liệu, nhưng cần xem xét:

- Cursor có ổn định đủ lâu để URL có thể mở trực tiếp không?
- Request có phụ thuộc cookie hoặc trạng thái phiên không?
- Cursor có hết hạn trước khi crawler truy cập không?
- Có thể tạo URL trang công khai thay vì URL API tạm thời không?
- URL có thể được tải lại và trả đúng phần nội dung tương ứng không?

Không nên dùng token ngẫu nhiên, token phiên hoặc cursor chỉ hợp lệ sau một lần tương tác làm đường duy nhất để khám phá nội dung. Có thể dùng API cursor phía sau giao diện, trong khi trang công khai vẫn cung cấp URL phân trang ổn định.

### 5.4. Cập nhật URL khi nội dung được tải thêm

Nếu người dùng cuộn và nội dung của trang 2, 3 được nối vào cùng một màn hình, website cần quyết định URL trên thanh địa chỉ đại diện cho điều gì.

Hai cách thường gặp:

- **Giữ URL trang đầu:** giao diện chỉ tải thêm để đọc liên tục. Các URL phân trang vẫn tồn tại độc lập và được liên kết trong HTML; URL hiện tại không nhất thiết phải thay đổi theo mỗi lần tải.
- **Cập nhật URL theo phần đang xem:** dùng History API như `pushState` hoặc `replaceState` khi người dùng đi qua ranh giới trang, đồng thời xử lý `popstate`, cuộn và khôi phục trạng thái.

Nếu cập nhật URL, phải bảo đảm URL mới mở trực tiếp được và thể hiện cùng nội dung tương ứng. Không tạo URL trạng thái mà khi tải lại lại quay về trang 1 hoặc trả dữ liệu khác.

## 6. Mở trực tiếp từng trang trong danh sách tải thêm

Direct access là khả năng truy cập URL phân trang từ một request mới mà không cần dựa vào thao tác trước đó. Đây là yêu cầu quan trọng để người dùng chia sẻ liên kết, mở tab mới, quay lại lịch sử và để crawler khám phá các phần sâu.

### 6.1. Các cách thử direct access

Với một danh sách có bốn trang:

```text
/san-pham/
/san-pham/?page=2
/san-pham/?page=3
/san-pham/?page=4
```

Hãy kiểm tra từng URL:

1. Sao chép URL trang 2 từ HTML hoặc công cụ crawl.
2. Mở URL trong tab mới hoặc cửa sổ riêng tư.
3. Tải lại trang bằng reload.
4. Mở trực tiếp URL trang 3 mà không truy cập trang 1 trước.
5. Kiểm tra nội dung có đúng nhóm mục của trang đó không.
6. Kiểm tra liên kết next/previous và trạng thái trang hiện tại.
7. Tắt JavaScript để xác định HTML cơ bản có cung cấp đường đi dự phòng không.

Không chỉ thử bằng cách nhấn “Xem thêm” tuần tự. Cách đó có thể che giấu lỗi phụ thuộc state vì trình duyệt đã lưu dữ liệu từ các trang trước.

### 6.2. Những lỗi direct access thường gặp

- Trang 2 chỉ hoạt động sau khi người dùng nhấn nút ở trang 1.
- URL trang 3 tải lại nhưng hiển thị nội dung trang 1.
- Server trả `404` vì không có session dù URL là trang hợp lệ.
- Server trả `200` nhưng API cần cookie được tạo bởi thao tác trước đó.
- URL có cursor hết hạn hoặc token ngẫu nhiên.
- JavaScript lấy dữ liệu từ state nội bộ thay vì đọc tham số URL.
- CDN cache mọi giá trị `page` thành cùng một response.
- Router phía server không xử lý query parameter hoặc route con khi reload.
- Liên kết next dùng `data-href` nhưng không có `href`.
- Trang cuối vẫn có liên kết next đến một trang rỗng.

### 6.3. Server phải hiểu URL phân trang

Với server-side rendering hoặc hybrid rendering, máy chủ nên đọc tham số trang từ request và trả đúng dữ liệu. Ví dụ logic tổng quát:

```text
GET /san-pham/?page=3
  → parse page = 3
  → truy vấn nhóm sản phẩm của trang 3
  → render HTML chứa nhóm sản phẩm đó
  → trả HTTP 200 nếu trang hợp lệ
```

Không nên chỉ trả một app shell chung rồi phụ thuộc vào một biến JavaScript được thiết lập khi người dùng đi từ trang trước. Nếu dùng client-side rendering, ứng dụng vẫn cần khởi tạo state từ URL và tải đúng dữ liệu khi trang được mở mới.

### 6.4. Không yêu cầu người dùng đăng nhập cho danh sách công khai

Nếu danh sách được thiết kế để công khai và có thể index, crawler không nên cần cookie hoặc trạng thái tài khoản để đọc nội dung chính. Nếu một phần danh sách thực sự riêng tư, hãy dùng xác thực đúng cách và không kỳ vọng nội dung đó được lập chỉ mục.

## 7. Server-side rendering, client-side rendering và hydration

JavaScript có thể tạo nội dung ở nhiều giai đoạn. Cần hiểu nội dung nào có trong HTML ban đầu và nội dung nào chỉ xuất hiện sau khi trình duyệt chạy script.

### 7.1. Server-side rendering (SSR)

Với SSR, máy chủ tạo HTML có nội dung trang trước khi gửi về trình duyệt. Nếu request đến `/list/?page=2`, HTML ban đầu có thể chứa các mục của trang 2 cùng liên kết đến trang 3.

Ưu điểm:

- Nội dung và liên kết quan trọng có ngay trong HTML ban đầu.
- Direct access có thể hoạt động mà không cần state từ trang trước.
- Crawler và công cụ kiểm tra có thể đọc cấu trúc dễ hơn.
- Người dùng thấy nội dung sớm hơn trong nhiều tình huống.

SSR vẫn có thể lỗi nếu server không xử lý đúng URL, trả sai status hoặc render nội dung không đầy đủ.

### 7.2. Client-side rendering (CSR)

Với CSR, HTML ban đầu có thể chỉ chứa khung ứng dụng. JavaScript sau đó tải dữ liệu và tạo danh sách.

CSR có thể hoạt động tốt nếu:

- Crawler có thể tải và thực thi script cần thiết.
- API công khai trả dữ liệu ổn định.
- State được khởi tạo từ URL khi mở trực tiếp.
- Các URL phân trang có thể được truy cập độc lập.
- Có liên kết HTML crawlable đến trang tiếp theo.

Nếu nội dung chỉ xuất hiện sau click hoặc scroll và không có URL độc lập, khả năng khám phá sẽ yếu hơn.

### 7.3. Hydration

Hydration là quá trình JavaScript gắn hành vi tương tác vào HTML đã được render trước. Trong quá trình này, cần tránh làm mất hoặc thay đổi liên kết `href` đã có trong HTML.

Một số lỗi thường gặp:

- HTML ban đầu có liên kết đúng nhưng hydration thay bằng `href="#"`.
- Server render trang 2 nhưng client khởi tạo lại state trang 1.
- Client và server dùng hai cách tạo URL khác nhau.
- Nội dung bị xóa rồi tải lại, gây nhấp nháy hoặc mất vị trí cuộn.
- Liên kết next chỉ được thêm sau khi API tải xong nhưng API bị lỗi.

Hãy kiểm tra cả View Source, DOM sau hydration và request trực tiếp đến URL.

### 7.4. Google có thể render JavaScript, nhưng không nên dựa vào tương tác người dùng

Google có khả năng xử lý JavaScript để render trang trong nhiều trường hợp. Tuy nhiên, không nên giả định crawler sẽ cuộn trang, nhấn nút “Xem thêm” hoặc thực hiện mọi thao tác tương tác như người dùng.

Hãy cung cấp đường dẫn `<a href>` đến từng URL phân trang. Nếu nội dung quan trọng chỉ được tải sau sự kiện click/scroll mà không có URL có thể truy cập, crawler có thể không khám phá được toàn bộ danh sách.

## 8. Canonical và indexability của các trang phân trang

URL phân trang không phải lúc nào cũng là bản sao của trang đầu. Trang 2 có thể chứa sản phẩm hoặc bài viết khác trang 1.

### 8.1. Không canonical tất cả trang về trang đầu

Ví dụ:

```text
/tin-tuc/             Bài 1–20
/tin-tuc/?page=2      Bài 21–40
/tin-tuc/?page=3      Bài 41–60
```

Nếu mỗi URL chứa nhóm bài khác nhau, canonical tất cả về `/tin-tuc/` có thể gửi tín hiệu sai về quan hệ nội dung. Thực hành thường dùng là mỗi trang phân trang có canonical tự tham chiếu, nếu trang đó được thiết kế để có thể được index.

### 8.2. Trang phân trang có cần được index không?

Không phải mọi trang phân trang đều cần trở thành landing page tìm kiếm. Tuy nhiên, chúng có thể đóng vai trò đường dẫn để crawler khám phá các sản phẩm hoặc bài viết nằm sâu hơn.

Hãy phân biệt:

- **Khả năng crawl:** bot có thể theo liên kết đến trang phân trang và tiếp tục khám phá các mục.
- **Khả năng index:** công cụ tìm kiếm có quyết định đưa chính URL phân trang vào chỉ mục hay không.

Một trang có thể không phải mục tiêu index chính nhưng vẫn cần đường dẫn crawlable để crawler tìm thấy các mục bên trong. Chính sách canonical/noindex cần được thiết kế cẩn thận để không làm mất đường khám phá.

### 8.3. Sitemap và liên kết nội bộ

Sitemap thường ưu tiên URL chuẩn của các trang nội dung cần index. Không nhất thiết phải đưa mọi trang phân trang vào sitemap nếu chúng đã được khám phá qua liên kết nội bộ. Dù có hay không có trong sitemap, các URL phân trang cần có đường dẫn rõ ràng từ trang danh sách.

## 9. Khả năng tiếp cận và trải nghiệm người dùng

Một hệ thống tải thêm tốt cần hoạt động với chuột, bàn phím, thiết bị cảm ứng và công nghệ hỗ trợ.

### 9.1. Liên kết có tên dễ hiểu

Tránh nhãn chỉ có “Xem thêm” nếu người dùng không biết thêm nội dung gì. Có thể dùng:

- “Xem thêm sản phẩm”.
- “Tải thêm bài viết”.
- “Xem trang tiếp theo”.

Nếu có nhiều danh sách trên cùng trang, nhãn cần phân biệt danh sách tương ứng.

### 9.2. Thông báo trạng thái tải

Khi tải thêm bằng JavaScript:

- Thể hiện trạng thái đang tải.
- Thông báo số lượng mục mới hoặc trạng thái hoàn tất bằng vùng `aria-live` phù hợp.
- Không để người dùng nhấn liên tục và tạo request trùng.
- Khôi phục trạng thái nếu request lỗi.
- Giữ focus hợp lý sau khi nội dung được thêm.

### 9.3. Bàn phím và phần tử ngữ nghĩa

Liên kết `<a>` có thể được focus và kích hoạt bằng bàn phím theo hành vi chuẩn của trình duyệt. Nút `<button>` cũng có hành vi bàn phím phù hợp cho tác vụ. Một `<div onclick>` không có sẵn các hành vi này và cần nhiều xử lý bổ sung; tốt hơn là dùng đúng phần tử HTML.

### 9.4. Giữ vị trí cuộn và lịch sử trình duyệt

Khi người dùng mở trang 2 rồi nhấn Back, họ nên quay lại vị trí hợp lý trong danh sách. Nếu JavaScript nối nhiều trang vào một màn hình, cần xử lý lịch sử và khôi phục vị trí cuộn nhất quán.

Không thay đổi URL bằng `pushState` nếu ứng dụng không thể khôi phục đúng nội dung tương ứng khi reload hoặc Back/Forward.

## 10. Kiểm tra liên kết và direct access trong thực tế

Nên kiểm tra từ HTML, DOM render, trình duyệt, công cụ crawl và log máy chủ.

### 10.1. Kiểm tra HTML ban đầu

Mở View Source hoặc tải HTML từ server và tìm:

- Phần tử `<a>` cho trang tiếp theo.
- Thuộc tính `href` có URL thật.
- Các URL phân trang có khác nhau đúng theo từng trang.
- Không có `href="#"`, `javascript:void(0)` hoặc chỉ có `data-href`.
- Liên kết next dừng ở trang cuối.

Ví dụ một dòng HTML có thể tìm thấy:

```html
<a href="https://www.example.com/san-pham/?page=2">Xem thêm</a>
```

### 10.2. Kiểm tra DOM sau render

Trong DevTools, chọn phần tử liên kết và xác nhận:

- DOM vẫn có `href` thật sau hydration.
- JavaScript không thay URL bằng giá trị rỗng hoặc `#`.
- Link không bị phủ bởi phần tử khác khiến không thể nhấp.
- `href` trỏ đến URL tương ứng với nội dung được tải.
- URL tiếp theo được cập nhật sau mỗi lần tải thêm.

So sánh View Source với DOM sau render để phát hiện trường hợp HTML ban đầu đúng nhưng JavaScript thay đổi sai.

### 10.3. Kiểm tra mở trực tiếp

Thử mở URL trang 2, 3 và trang cuối trong tab mới, cửa sổ riêng tư và sau khi xóa cookie. Kiểm tra reload, Back, Forward và truy cập bằng URL được sao chép.

Mỗi URL cần:

- Trả trạng thái HTTP phù hợp.
- Hiển thị đúng nhóm dữ liệu.
- Có title/H1 phù hợp với danh sách hoặc trang hiện tại.
- Có liên kết đến phần trước/sau khi tương ứng.
- Không phụ thuộc vào session hoặc state của trang trước.

### 10.4. Kiểm tra bằng curl

Có thể dùng:

```bash
curl -sS -D - -o page-2.html "https://www.example.com/san-pham/?page=2"
```

Lệnh gửi GET, lưu HTML vào file và in response headers. Kiểm tra status code, redirect, `Content-Type` và nội dung trong `page-2.html`. Với website CSR, HTML ban đầu có thể chưa chứa sản phẩm; khi đó cần kiểm tra thêm khả năng render, API và URL có thể khởi tạo state từ query parameter.

### 10.5. Kiểm tra bằng công cụ crawl

Thiết lập crawler để:

- Bắt đầu từ URL danh sách.
- Trích xuất liên kết `<a href>`.
- Theo liên kết phân trang trong phạm vi domain.
- Ghi nhận status code và redirect.
- Kiểm tra độ sâu crawl và số trang được khám phá.
- So sánh số trang phân trang với số URL thực tế.
- Tìm trang orphan hoặc trang chỉ có thể truy cập sau tương tác.

Nếu công cụ hỗ trợ render JavaScript, có thể so sánh crawl HTML thuần và crawl đã render. Sự khác biệt giúp phát hiện liên kết chỉ xuất hiện sau khi script chạy.

### 10.6. Kiểm tra trong Search Console

Với URL phân trang hoặc trang chứa danh sách tải thêm, dùng URL Inspection để kiểm tra khả năng truy cập và trạng thái index khi cần. Công cụ này hỗ trợ kiểm tra một URL cụ thể; nó không thay thế việc audit toàn bộ đường liên kết và direct access của các trang sâu.

## 11. Các lỗi thường gặp và cách sửa

| Lỗi | Tác động | Cách sửa |
|---|---|---|
| Nút tải thêm không có URL đích | Crawler thiếu đường dẫn đến trang sau | Tạo URL phân trang và liên kết `href` |
| Dùng `href="#"` | Không thể mở trực tiếp trang tiếp theo | Dùng URL thực trong `href` |
| Chỉ dùng `onclick` trên div | Không có ngữ nghĩa liên kết và khó truy cập | Dùng anchor hoặc button đúng mục đích |
| URL trang 2 phụ thuộc state trang 1 | Direct access thất bại | Khởi tạo dữ liệu từ URL và xử lý request độc lập |
| API cần cookie tạm thời | Crawler hoặc người dùng mới không tải được | Cung cấp endpoint công khai phù hợp cho nội dung công khai |
| Trang sau chỉ tải khi cuộn | Crawler có thể không kích hoạt được | Cung cấp phân trang crawlable và URL ổn định |
| JavaScript thay mất href sau hydration | Link ban đầu không còn dùng được | Giữ href thật trong DOM sau render |
| Trang cuối vẫn có next | Sinh URL rỗng hoặc vô hạn | Chỉ render next khi còn dữ liệu |
| `page=9999` trả 200 rỗng | Tạo soft 404 | Trả trạng thái phù hợp với trang ngoài phạm vi |
| Canonical mọi trang về trang 1 | Gửi tín hiệu sai khi nội dung khác nhau | Đánh giá canonical riêng cho từng trang phân trang |
| Cursor ngẫu nhiên hoặc hết hạn | URL không ổn định và không mở lại được | Dùng URL phân trang công khai hoặc cursor ổn định |
| Chỉ kiểm tra sau khi nhấn liên tục | Không phát hiện lỗi direct access | Mở URL trực tiếp trong tab mới và reload |

## 12. Ví dụ thực hành: danh sách sản phẩm với nút tải thêm

Một website có 240 sản phẩm, hiển thị 20 sản phẩm mỗi trang. Giao diện ban đầu cho thấy 20 sản phẩm và nút “Xem thêm”. Sau mỗi lần nhấn, JavaScript gọi API và nối thêm 20 sản phẩm.

### 12.1. Hiện trạng

HTML ban đầu:

```html
<div id="products"></div>
<button onclick="loadMore()">Xem thêm</button>
```

API được gọi bằng cursor lưu trong biến JavaScript. Không có URL công khai cho trang 2, 3 hoặc 4. Người dùng có thể xem đủ 240 sản phẩm bằng cách nhấn nhiều lần, nhưng không thể sao chép một URL để mở trực tiếp nhóm sản phẩm thứ ba.

### 12.2. Vấn đề

- Không có liên kết `href` đến các phần nội dung tiếp theo.
- Crawler không có đường dẫn HTML ổn định để khám phá trang sâu.
- Direct access không tồn tại vì cursor chỉ được lưu trong state.
- Reload trang sẽ mất các sản phẩm đã tải thêm.
- Người dùng không thể chia sẻ liên kết đến một phần cụ thể của danh sách.

### 12.3. Thiết kế lại

Tạo URL:

```text
/san-pham/             20 sản phẩm đầu
/san-pham/?page=2      20 sản phẩm tiếp theo
/san-pham/?page=3      20 sản phẩm tiếp theo
/san-pham/?page=4      20 sản phẩm cuối
```

HTML trang đầu:

```html
<main>
  <h1>Sản phẩm máy lọc nước</h1>
  <section id="products" aria-label="Danh sách sản phẩm">
    <!-- 20 sản phẩm đầu -->
  </section>
  <nav aria-label="Phân trang">
    <a href="/san-pham/?page=2" id="load-more">Xem thêm sản phẩm</a>
  </nav>
</main>
```

URL `/san-pham/?page=2` khi mở trực tiếp trả về 20 sản phẩm thuộc trang 2 và liên kết đến trang 3. JavaScript có thể nâng cấp liên kết “Xem thêm” thành tải tại chỗ, nhưng nếu request lỗi thì người dùng vẫn có thể điều hướng đến URL trang 2.

### 12.4. Kịch bản kiểm thử

1. Mở `/san-pham/` và xác nhận 20 sản phẩm đầu.
2. Kiểm tra HTML có `href="/san-pham/?page=2"`.
3. Mở `/san-pham/?page=2` trực tiếp trong tab mới.
4. Xác nhận trang 2 trả đúng 20 sản phẩm tiếp theo.
5. Mở `/san-pham/?page=3` mà không truy cập trang 2 trước.
6. Tắt JavaScript và kiểm tra liên kết phân trang vẫn hoạt động.
7. Nhấn “Xem thêm” khi JavaScript bật và kiểm tra nội dung được nối đúng.
8. Kiểm tra URL tiếp theo được cập nhật và dừng ở trang 4.
9. Mở `/san-pham/?page=5` để xác nhận xử lý ngoài phạm vi.
10. Crawl từ trang đầu và xác nhận bot tìm thấy URL phân trang cùng các trang sản phẩm.

### 12.5. Tiêu chí đạt

- Mỗi trang có URL ổn định.
- Mỗi URL mở trực tiếp và reload được.
- HTML có liên kết `href` đến trang tiếp theo.
- JavaScript chỉ nâng cấp trải nghiệm, không tạo đường đi độc quyền.
- Trang cuối không có liên kết next.
- Nội dung và trạng thái HTTP phản ánh đúng URL.
- Người dùng bàn phím và trình đọc màn hình có thể sử dụng điều hướng.

## 13. Checklist kiểm tra liên kết và danh sách tải thêm

- [ ] Liên kết đến trang tiếp theo dùng phần tử `<a>` với `href` thật.
- [ ] Không dùng `href="#"`, `javascript:void(0)` hoặc chỉ `data-href` cho liên kết nội dung.
- [ ] Mỗi phần danh sách có URL phân trang ổn định.
- [ ] URL trang 2, 3 và các trang sâu mở trực tiếp được.
- [ ] Reload trang sâu không làm mất nội dung hoặc quay về trang đầu ngoài ý muốn.
- [ ] Server hoặc ứng dụng khởi tạo đúng dữ liệu từ URL.
- [ ] Không phụ thuộc vào cookie, session hoặc cursor tạm thời cho nội dung công khai.
- [ ] HTML ban đầu hoặc HTML render ổn định có liên kết phân trang crawlable.
- [ ] JavaScript không xóa hoặc thay sai `href` sau hydration.
- [ ] Nếu dùng load more, `href` vẫn là đường dẫn dự phòng khi script lỗi.
- [ ] Nếu dùng infinite scroll, vẫn có URL phân trang và đường dẫn đến từng phần.
- [ ] Trang cuối không tạo liên kết next vô hạn.
- [ ] URL ngoài phạm vi trả trạng thái phù hợp, không tạo soft 404 hàng loạt.
- [ ] Canonical của trang phân trang phản ánh đúng nội dung; không gộp máy móc về trang đầu.
- [ ] Có trạng thái tải, lỗi và hoàn tất rõ ràng cho người dùng.
- [ ] Liên kết và nút hoạt động bằng bàn phím, có nhãn dễ hiểu.
- [ ] Đã thử direct access trong tab mới, cửa sổ riêng tư và khi tắt JavaScript.
- [ ] Đã kiểm tra bằng crawl audit và công cụ quản trị tìm kiếm khi cần.

## Kết luận

Danh sách tải thêm chỉ hỗ trợ SEO tốt khi nội dung phía sau có thể được khám phá qua các URL ổn định và liên kết HTML thật. Hãy dùng `<a href>` để chỉ rõ trang kế tiếp, bảo đảm mỗi URL phân trang mở trực tiếp và trả đúng nội dung mà không phụ thuộc vào thao tác trước đó. JavaScript có thể nâng cấp liên kết thành load more hoặc infinite scroll, nhưng cần giữ đường dẫn dự phòng, xử lý trạng thái và khả năng truy cập. Kiểm tra HTML ban đầu, DOM sau render, direct access, trang cuối, status code và trải nghiệm bàn phím để chắc chắn người dùng lẫn crawler đều có thể đi đến từng phần của danh sách.
