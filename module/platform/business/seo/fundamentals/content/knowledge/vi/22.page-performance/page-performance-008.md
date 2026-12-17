# Giảm dịch chuyển bố cục từ quảng cáo, ảnh và nội dung tải muộn

Dịch chuyển bố cục ngoài dự kiến (Cumulative Layout Shift – CLS) xảy ra khi các phần tử đang hiển thị thay đổi vị trí mà người dùng không chủ động yêu cầu. Một quảng cáo xuất hiện muộn đẩy tiêu đề xuống dưới, ảnh sản phẩm chưa có kích thước làm nội dung nhảy khi tải xong, hoặc khối đề xuất được chèn vào giữa bài viết đều có thể khiến người đọc mất vị trí đang xem và bấm nhầm.

Trong SEO, CLS là một trong ba chỉ số Core Web Vitals. Nó đo mức độ ổn định trực quan của trang trong quá trình tải và sử dụng. Một trang có nội dung tốt nhưng liên tục dịch chuyển vẫn tạo trải nghiệm kém, nhất là trên thiết bị di động và mạng chậm. Quảng cáo, hình ảnh và các thành phần tải bất đồng bộ là những nguồn gây dịch chuyển thường gặp vì kích thước hoặc thời điểm xuất hiện của chúng chưa được dự trù.

Bài học này hướng dẫn cách nhận diện và giảm CLS bằng cách dành trước không gian cho quảng cáo, ảnh, video, font chữ và nội dung động. Người học sẽ hiểu cách đo CLS, đọc bằng chứng trong Chrome DevTools và dữ liệu thực tế, thiết kế placeholder có kích thước ổn định, xử lý các tình huống responsive và kiểm tra trước/sau khi phát hành.

## 1. CLS là gì và vì sao cần kiểm soát?

CLS đo mức độ dịch chuyển bố cục ngoài dự kiến trong vòng đời trang. Chỉ số này không đơn giản là tổng mọi lần một phần tử di chuyển. Nó dựa trên điểm số của từng layout shift và cách các shift được nhóm thành session window.

Một layout shift xảy ra khi một phần tử đang hiển thị thay đổi vị trí giữa hai frame liên tiếp mà sự thay đổi đó không được xem là do tương tác đủ gần của người dùng. Kích thước phần tử không nhất thiết phải đổi; chỉ cần vị trí của phần tử trong viewport thay đổi là có thể tạo shift.

### 1.1. Ví dụ dễ nhận biết

Một trang bài viết có tiêu đề ở đầu trang. Ban đầu, HTML hiển thị tiêu đề ngay sau thanh điều hướng. Vài giây sau, quảng cáo được tải và chèn một khối cao 280 pixel phía trên tiêu đề. Toàn bộ nội dung bên dưới bị đẩy xuống.

Người đọc có thể:
- Mất vị trí đang đọc.
- Bấm nhầm liên kết vì nó di chuyển ngay trước thao tác.
- Không theo dõi được nội dung trên màn hình.
- Cảm thấy trang thiếu ổn định hoặc chậm.

Một ví dụ khác là ảnh sản phẩm không khai báo kích thước. Khi ảnh tải xong, trình duyệt mới biết tỷ lệ khung hình và dành chỗ cho ảnh. Nội dung bên dưới bị đẩy xuống dù ảnh không có lỗi tải.

### 1.2. Ngưỡng đánh giá CLS

Google phân loại CLS tại phân vị thứ 75 (75th percentile) của lượt truy cập, tách biệt theo thiết bị khi dữ liệu có sẵn:

| CLS | Đánh giá |
|---:|---|
| ≤ 0,1 | Tốt |
| > 0,1 và ≤ 0,25 | Cần cải thiện |
| > 0,25 | Kém |

Mục tiêu vận hành là giữ CLS ở mức 0,1 trở xuống cho phần lớn lượt truy cập thực tế. Không nên chỉ tối ưu một lần chạy trên máy phát triển rồi kết luận toàn bộ người dùng đã có trải nghiệm tốt.

### 1.3. Cách tính ở mức khái quát

Điểm layout shift của một frame được tính từ:

- **Impact fraction:** phần diện tích viewport bị ảnh hưởng bởi các phần tử dịch chuyển.
- **Distance fraction:** khoảng cách lớn nhất mà phần tử dịch chuyển, so với kích thước viewport.

Công thức khái quát:

\[
\text{Layout shift score} =
\text{Impact fraction} \times \text{Distance fraction}
\]

CLS hiện được tính bằng tổng điểm của session window lớn nhất trong vòng đời trang. Một session window bắt đầu với layout shift và có thể tiếp tục khi khoảng cách giữa hai shift liên tiếp nhỏ hơn 1 giây, nhưng tổng thời lượng cửa sổ không vượt quá 5 giây.

Cách nhóm theo session window giúp tránh việc cộng vô hạn mọi shift trên một trang được mở lâu. Vì vậy, CLS không đơn giản là cộng tất cả giá trị layout shift mà DevTools hiển thị trong toàn bộ thời gian.

### 1.4. Dịch chuyển do tương tác và dịch chuyển ngoài dự kiến

Một số thay đổi xảy ra ngay sau hành động rõ ràng của người dùng, chẳng hạn mở accordion hoặc chọn bộ lọc. Các shift trong khoảng thời gian gần một input hợp lệ có thể được loại khỏi CLS theo quy tắc đo lường của trình duyệt.

Điều này không có nghĩa mọi dịch chuyển sau click đều tốt. Nếu một nút bấm làm nội dung phía dưới nhảy mạnh, trải nghiệm vẫn có thể khó chịu dù metric không tính phần shift đó. Cần xem cả CLS và khả năng sử dụng thực tế.

Cuộn trang không nên được xem như lý do để bỏ qua mọi shift. Một phần tử tự xuất hiện và đẩy nội dung trong lúc người dùng đang đọc vẫn có thể gây mất ổn định.

## 2. Những nguồn gây CLS thường gặp

Các nguồn dịch chuyển thường liên quan đến việc trình duyệt chưa biết trước kích thước của một phần tử hoặc một thành phần mới được chèn vào luồng bố cục sau khi trang đã hiển thị.

| Nguồn | Nguyên nhân | Biểu hiện |
|---|---|---|
| Ảnh | Thiếu width/height hoặc tỷ lệ khung hình | Nội dung bị đẩy khi ảnh tải |
| Quảng cáo | Slot chưa giữ chỗ hoặc creative đổi kích thước | Nội dung nhảy khi quảng cáo xuất hiện |
| Video/embed | Iframe chưa có tỷ lệ hoặc chiều cao | Khối nội dung mở rộng muộn |
| Nội dung API | Khối dữ liệu được chèn sau request | Các phần bên dưới dịch chuyển |
| Font web | Font thay thế có metric khác font dự phòng | Dòng chữ xuống dòng lại |
| Banner/cookie | Thành phần xuất hiện ở đầu trang | Header và nội dung bị đẩy xuống |
| Widget bên thứ ba | Script tạo khối sau khi tải | Layout thay đổi không dự đoán |
| SPA/hydration | DOM bị thay thế sau render ban đầu | Nội dung hoặc kích thước đổi |
| Lazy loading | Phần tử chỉ được tạo khi gần viewport | Không gian chưa được dành trước |
| Animation | Thay đổi height, width, margin hoặc top | Bố cục bị tính lại liên tục |

### 2.1. Phân biệt nguyên nhân trực tiếp và nguyên nhân gốc

Ví dụ DevTools cho thấy đoạn văn bị dịch chuyển. Đoạn văn có thể chỉ là phần tử bị ảnh hưởng, trong khi nguyên nhân gốc là quảng cáo được chèn phía trên nó.

Khi điều tra:
1. Xác định phần tử bị dịch chuyển.
2. Tìm phần tử mới xuất hiện hoặc thay đổi kích thước ngay trước đó.
3. Kiểm tra script, API hoặc CSS tạo thay đổi.
4. Xác định vì sao không gian chưa được dự trù.
5. Sửa nguồn tạo shift thay vì chỉ chỉnh phần tử bị đẩy.

### 2.2. Phần tử gây shift và phần tử bị shift

Một layout shift có thể liên quan nhiều phần tử:
- **Phần tử gây thay đổi:** quảng cáo, ảnh, banner hoặc khối nội dung mới.
- **Phần tử bị dịch chuyển:** tiêu đề, đoạn văn, nút mua, liên kết hoặc hình ảnh khác.

Trong DevTools, cần đọc cả vùng trước và sau dịch chuyển. Chỉ nhìn phần tử bị đẩy có thể dẫn đến sửa nhầm.

## 3. Quảng cáo là nguồn CLS cần quản lý theo slot

Quảng cáo thường được tải bất đồng bộ qua ad server, mạng quảng cáo hoặc header bidding. Kích thước creative có thể chưa biết ở thời điểm HTML ban đầu. Nếu trang không dành trước không gian, khi quảng cáo xuất hiện nó có thể đẩy nội dung đang hiển thị.

### 3.1. Không để quảng cáo được chèn bất ngờ lên đầu nội dung

Một tình huống dễ gây CLS:

1. Trang tải và hiển thị tiêu đề.
2. Script quảng cáo tải sau.
3. Ad slot được thêm phía trên tiêu đề.
4. Nội dung chính bị đẩy xuống.

Nên xác định vị trí quảng cáo trong cấu trúc trang ngay từ đầu và dành không gian trước khi ad creative trả về. Tránh chèn slot mới vào phía trên nội dung đã hiển thị.

### 3.2. Dành trước chiều cao cho ad slot

Ví dụ một vị trí quảng cáo desktop thường dùng kích thước gần 970 × 250:

~~~html
<div class="ad-slot ad-slot--leaderboard" aria-label="Quảng cáo">
  <div id="ad-leaderboard"></div>
</div>
~~~

~~~css
.ad-slot--leaderboard {
  width: 100%;
  min-height: 250px;
  display: flex;
  justify-content: center;
  align-items: flex-start;
}
~~~

Đây chỉ là ví dụ. Kích thước cần được xác định từ inventory và các creative thực sự có thể phân phối. Nếu quảng cáo có thể cao hơn nhiều, min-height 250 pixel vẫn chưa đủ để ngăn shift khi creative cao hơn.

Nếu biết kích thước chính xác, có thể dành một khung cố định. Nếu có nhiều kích thước, hãy chọn kích thước hoặc chiều cao dự phòng phù hợp với từng breakpoint và chính sách quảng cáo.

### 3.3. Dùng slot responsive

Quảng cáo desktop và mobile thường có kích thước khác nhau. Không nên áp một chiều cao lớn cho mọi màn hình nếu làm lãng phí không gian, cũng không nên để mobile slot có chiều cao bằng 0 rồi mở rộng muộn.

Ví dụ:

~~~css
.ad-slot {
  width: 100%;
  min-height: 250px;
}

@media (max-width: 767px) {
  .ad-slot {
    min-height: 100px;
  }
}
~~~

Các giá trị trên chỉ minh họa. Cần căn cứ vào kích thước creative được phép phân phối ở mỗi breakpoint. Kiểm tra ở các chiều rộng phổ biến và cả các kích thước trung gian.

### 3.4. Quảng cáo không được lấp đầy

Nếu slot không có quảng cáo nhưng vẫn giữ nguyên khoảng trống lớn, trang có thể xuất hiện vùng trắng không cần thiết. Nếu slot ban đầu bị collapse rồi mở rộng khi quảng cáo được trả về, trang có thể bị shift.

Có thể cân nhắc:
- Dành trước kích thước dự kiến có xác suất fill phù hợp.
- Sử dụng nội dung thay thế có kích thước tương đương khi không có quảng cáo.
- Quyết định slot có hiển thị trước lần render đầu dựa trên dữ liệu fill rate.
- Tránh mở rộng slot sau khi nội dung chính đã ổn định.
- Nếu cần collapse slot trống, thực hiện quyết định sớm trước khi nội dung xung quanh được hiển thị, hoặc thiết kế vị trí không làm dịch chuyển vùng đang đọc.

Không có một chính sách collapse phù hợp cho mọi website. Cần cân bằng doanh thu, diện tích quảng cáo và sự ổn định bố cục. Đo trên các trường hợp fill và no-fill riêng biệt.

### 3.5. Creative thay đổi kích thước sau khi tải

Một ad slot có thể dành chỗ cho banner 250 pixel nhưng creative thực tế cao 300 pixel, hoặc iframe được resize sau khi chạy script.

Hãy:
- Khai báo các size được phép cho slot.
- Đặt giới hạn kích thước ở container.
- Dùng iframe hoặc wrapper có tỷ lệ phù hợp.
- Không cho creative tự ý thay đổi kích thước vùng ngoài dự kiến.
- Theo dõi resize event và kích thước thực tế.
- Kiểm tra nhiều creative và nhiều nhà cung cấp.

Nếu quảng cáo thực sự cần kích thước thay đổi, cần thiết kế khoảng dự phòng đủ lớn hoặc đặt slot ở vị trí ít ảnh hưởng đến nội dung đang xem.

### 3.6. Quảng cáo sticky và anchor ads

Quảng cáo sticky có thể chiếm không gian cố định ở đầu hoặc cuối viewport. Nếu nó được thêm vào luồng tài liệu sau khi trang đã hiển thị, layout có thể dịch chuyển. Nếu đặt fixed hoặc overlay, nó có thể không tạo layout shift theo cùng cách nhưng vẫn có thể che nội dung hoặc nút điều khiển.

Cần:
- Dành vùng cho thành phần nếu nó chiếm chỗ trong luồng.
- Nếu overlay, bảo đảm không che nội dung quan trọng và có cách đóng rõ ràng.
- Kiểm tra khi xuất hiện và biến mất.
- Tránh thay đổi padding hoặc margin toàn trang muộn.
- Kiểm tra trên mobile vì diện tích viewport nhỏ hơn.

Không coi CLS thấp là bằng chứng quảng cáo không gây phiền. Overlay có thể không làm CLS tăng nhưng vẫn cản trở người dùng.

### 3.7. Tách thời điểm tải quảng cáo khỏi việc bố trí nội dung chính

Có thể tải script quảng cáo bất đồng bộ để không chặn render. Tuy nhiên, async loading không tự giải quyết CLS. Nếu slot chưa giữ chỗ, quảng cáo tải nhanh hay chậm đều có thể đẩy nội dung.

Nguyên tắc là:
- Xác định slot từ đầu.
- Dành kích thước trước.
- Tải creative vào slot đã có hình học ổn định.
- Không thêm vị trí quảng cáo mới phía trên vùng người dùng đang đọc.
- Đo cả khi mạng nhanh và chậm.

## 4. Ảnh và hình minh họa cần có kích thước trước khi tải

Ảnh là nguyên nhân CLS phổ biến vì trình duyệt có thể chưa biết không gian cần dành nếu HTML thiếu kích thước hoặc tỷ lệ khung hình.

### 4.1. Khai báo width và height trong HTML

Ví dụ:

~~~html
<img
  src="/images/giay-trail-a.webp"
  width="1200"
  height="800"
  alt="Giày chạy địa hình mẫu A"
>
~~~

Các thuộc tính width và height cung cấp tỷ lệ nội tại cho trình duyệt trước khi file ảnh tải xong. CSS có thể điều chỉnh kích thước hiển thị theo container mà vẫn giữ tỷ lệ.

~~~css
.product-image {
  display: block;
  width: 100%;
  height: auto;
}
~~~

Không cần tải xong ảnh mới biết nó cần chiếm bao nhiêu không gian.

### 4.2. Dùng aspect-ratio cho khung ảnh

Nếu muốn khung ảnh có tỷ lệ cụ thể:

~~~css
.product-media {
  aspect-ratio: 3 / 2;
  overflow: hidden;
}

.product-media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
~~~

Tỷ lệ 3:2 chỉ là ví dụ. Chọn tỷ lệ phù hợp với loại ảnh và thiết kế. Không ép mọi ảnh sản phẩm vào một tỷ lệ nếu điều đó cắt mất thông tin quan trọng.

### 4.3. Responsive images vẫn cần giữ tỷ lệ

Dùng srcset và sizes để trình duyệt chọn ảnh phù hợp với viewport, nhưng vẫn phải giữ kích thước hoặc tỷ lệ dự kiến.

~~~html
<img
  src="/images/product-800.webp"
  srcset="/images/product-400.webp 400w,
          /images/product-800.webp 800w,
          /images/product-1200.webp 1200w"
  sizes="(max-width: 600px) 100vw, 50vw"
  width="1200"
  height="800"
  alt="Giày chạy trail mẫu A"
>
~~~

Các file trong srcset nên có cùng tỷ lệ nếu chúng đại diện cho cùng một ảnh. Nếu các bản crop khác tỷ lệ, cần thiết kế khung chứa và hành vi hiển thị rõ ràng.

### 4.4. Lazy loading không có nghĩa là bỏ kích thước

Có thể lazy-load ảnh nằm ngoài viewport:

~~~html
<img
  src="/images/review-product.webp"
  width="800"
  height="600"
  loading="lazy"
  alt="Khách hàng sử dụng sản phẩm"
>
~~~

Ngay cả khi ảnh chưa được tải, trình duyệt vẫn có thể dành trước không gian nhờ width và height.

Không nên dùng lazy loading cho ảnh hero hoặc ảnh LCP quan trọng nằm trong viewport đầu. Ảnh chính cần được tải sớm phù hợp với thứ tự ưu tiên; trì hoãn ảnh này có thể làm LCP chậm.

### 4.5. Placeholder và ảnh blur

Placeholder có thể cải thiện cảm nhận khi chờ ảnh thật, nhưng nó phải có cùng kích thước hoặc tỷ lệ với ảnh cuối cùng.

Ví dụ:
- Khung nền có aspect-ratio.
- Ảnh blur nhỏ dùng cùng tỷ lệ.
- Ảnh thật thay vào đúng khung.
- Không xóa placeholder rồi mới thêm ảnh khiến chiều cao thay đổi.

Nếu ảnh cuối cùng có tỷ lệ khác placeholder, vẫn có thể xuất hiện shift khi thay thế.

### 4.6. Background image

Ảnh nền CSS không có thuộc tính width/height HTML. Hãy tạo vùng chứa có kích thước hoặc tỷ lệ trước khi background được tải.

~~~css
.hero {
  min-height: 360px;
  aspect-ratio: 16 / 9;
  background-image: url("/images/hero.webp");
  background-size: cover;
  background-position: center;
}
~~~

Không dựa vào background image để xác định chiều cao của phần tử. Container cần có geometry độc lập với thời điểm ảnh tải.

### 4.7. Ảnh logo, avatar và thumbnail

Các ảnh nhỏ cũng có thể gây shift nếu xuất hiện muộn trong hàng điều hướng, danh sách tác giả hoặc review.

Hãy:
- Khai báo width/height.
- Dành khung avatar cố định.
- Dùng object-fit phù hợp.
- Giữ tỷ lệ nhất quán.
- Tránh thay ảnh placeholder bằng ảnh có kích thước hiển thị khác.

### 4.8. Video và iframe

Video, bản đồ, widget review và nội dung nhúng thường có kích thước chưa biết trước khi tải. Hãy dành trước khung theo tỷ lệ:

~~~css
.video-frame {
  aspect-ratio: 16 / 9;
  width: 100%;
}

.video-frame iframe {
  width: 100%;
  height: 100%;
  border: 0;
}
~~~

Nếu embed có kích thước đặc biệt, dùng tỷ lệ hoặc chiều cao thực tế. Không để iframe được thêm vào DOM mà không có không gian dự kiến.

## 5. Nội dung tải muộn từ API và hệ thống bên thứ ba

Nội dung động thường được tải sau HTML ban đầu. Nếu khối mới được chèn vào giữa trang, các phần tử phía sau sẽ bị đẩy.

### 5.1. Các ví dụ phổ biến

- Giá hoặc tình trạng tồn kho.
- Tóm tắt đánh giá.
- Khối đề xuất sản phẩm.
- Bài viết liên quan.
- Bản đồ cửa hàng.
- Widget chat.
- Bảng so sánh.
- Thông báo khuyến mại.
- Kết quả cá nhân hóa.
- Nội dung từ hệ thống quản lý consent.

### 5.2. Dành trước không gian bằng skeleton

Skeleton nên gần với kích thước nội dung cuối cùng. Ví dụ một khối review dự kiến có tiêu đề, điểm sao và hai dòng mô tả:

~~~html
<section class="review-summary" aria-busy="true">
  <div class="review-summary__placeholder"></div>
</section>
~~~

~~~css
.review-summary {
  min-height: 120px;
}

.review-summary__placeholder {
  height: 120px;
  border-radius: 8px;
  background: #f1f1f1;
}
~~~

Khi dữ liệu về, thay nội dung bên trong nhưng giữ vùng chứa ổn định. Nếu nội dung thực tế cao hơn nhiều, vẫn có thể xảy ra shift; cần đo phân bố kích thước thực tế và thiết kế chiều cao dự phòng hợp lý.

### 5.3. Skeleton không nên là bản sao quá lớn

Một skeleton cao 500 pixel trong khi nội dung thật chỉ cao 100 pixel sẽ tạo khoảng trống thừa. Khi skeleton biến mất, trang có thể dịch chuyển theo hướng ngược lại.

Hãy:
- Dựa trên kích thước nội dung thực tế.
- Dùng chiều cao gần với giá trị phổ biến.
- Xem xét các biến thể nội dung dài/ngắn.
- Dùng min-height khi phù hợp.
- Tránh thay đổi đột ngột khi tải xong.
- Kiểm tra cả trường hợp API không trả dữ liệu.

### 5.4. Chèn nội dung sau khi trang đã ổn định

Nếu khối nội dung không quan trọng cho phần đầu trang, cân nhắc:
- Đặt nó sau nội dung chính.
- Tải khi người dùng cuộn gần đến vùng đó nhưng vẫn giữ chỗ trước.
- Dùng nút mở rộng do người dùng chủ động.
- Không chèn khối mới phía trên vị trí đang đọc.
- Không tự động mở rộng vùng nội dung sau khi người dùng đã bắt đầu tương tác.

Nội dung có giá trị SEO không nên bị ẩn hoặc chỉ xuất hiện sau hành động không thể crawl. Cần tách việc tải nội dung khỏi việc thay đổi geometry.

### 5.5. Banner khuyến mại và thông báo cookie

Banner xuất hiện sau khi tải cấu hình có thể đẩy header và nội dung xuống. Có thể:
- Dành vùng cố định ngay từ đầu.
- Hiển thị banner trong một overlay không làm thay đổi luồng tài liệu, nhưng không che nội dung quan trọng.
- Đưa banner vào vùng đã được dự trù.
- Không chèn thanh mới phía trên trang sau vài giây.

Nếu banner được đóng, phần không gian được giải phóng có thể làm nội dung dịch chuyển. Đây là thay đổi do người dùng chủ động, nhưng vẫn cần đảm bảo nút đóng rõ ràng và vị trí nội dung không gây nhầm lẫn.

### 5.6. Cá nhân hóa theo người dùng

Nội dung cá nhân hóa có thể có độ dài khác nhau giữa các phiên. Nếu khối cá nhân hóa được chèn vào đầu trang sau khi API hoàn tất, CLS có thể tăng.

Giải pháp:
- Dành vùng ổn định.
- Render cấu trúc chung từ server.
- Đưa dữ liệu cá nhân vào vùng đã có.
- Tránh thay toàn bộ layout khi xác định người dùng.
- Không dùng một placeholder cố định quá nhỏ cho trường hợp nội dung dài.

## 6. Font chữ và dịch chuyển văn bản

Font web có thể làm layout thay đổi khi font dự phòng được thay bằng font tải từ xa. Hai font có metric khác nhau khiến từ ngữ xuống dòng khác, thay đổi chiều cao tiêu đề hoặc đoạn văn.

### 6.1. Font swap có thể gây layout shift

Quy trình thường gặp:
1. Trình duyệt hiển thị font dự phòng.
2. Font web được tải.
3. Font mới thay thế font cũ.
4. Độ rộng ký tự và line-height thay đổi.
5. Dòng văn bản xuống dòng lại.
6. Các phần tử phía dưới dịch chuyển.

Không phải mọi font swap đều tạo CLS đáng kể. Tác động phụ thuộc metric, kích thước chữ, độ dài nội dung và vị trí trên viewport.

### 6.2. Chọn font dự phòng có metric tương đương

Nên chọn fallback gần với font chính về:
- Độ rộng ký tự.
- Chiều cao x-height.
- Ascent và descent.
- Line gap.
- Weight.
- Line-height thực tế.

CSS có thể dùng các font metric override như size-adjust, ascent-override, descent-override và line-gap-override trong khai báo @font-face khi phù hợp với font và môi trường hỗ trợ.

Ví dụ minh họa:

~~~css
@font-face {
  font-family: "SiteFallback";
  src: local("Arial");
  size-adjust: 98%;
  ascent-override: 90%;
  descent-override: 22%;
  line-gap-override: 0%;
}
~~~

Các giá trị trên không phải cấu hình dùng chung. Cần đo font chính và fallback rồi hiệu chỉnh. Đặt sai metric có thể làm chữ quá lớn, quá nhỏ hoặc cắt mất dấu.

### 6.3. Preload font quan trọng có chọn lọc

Có thể preload font cần cho nội dung đầu trang:

~~~html
<link
  rel="preload"
  href="/fonts/site-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin
>
~~~

Chỉ preload font thực sự quan trọng. Preload quá nhiều font hoặc nhiều weight có thể cạnh tranh băng thông với ảnh LCP và tài nguyên quan trọng khác.

### 6.4. Font-display

font-display điều khiển cách trình duyệt hiển thị văn bản khi font chưa tải xong. Chọn swap, optional hoặc block cần cân nhắc giữa khả năng đọc sớm, tính nhất quán thương hiệu và nguy cơ thay đổi metric.

Đừng đổi font-display một cách máy móc để giảm CLS. Hãy kiểm tra font fallback, thời gian tải và metric của font.

## 7. CSS và kỹ thuật bố cục ổn định

Cách xây dựng layout quyết định phần tử có giữ được không gian hay không.

### 7.1. Dùng kích thước và tỷ lệ có thể dự đoán

Với các khối quan trọng:
- Xác định chiều rộng theo container.
- Dành trước chiều cao hoặc tỷ lệ.
- Tránh thay đổi kích thước khi dữ liệu về.
- Dùng grid/flex có cấu trúc rõ.
- Kiểm tra các breakpoint.
- Đặt min-height khi có lý do và dữ liệu hỗ trợ.

Không nên đặt chiều cao cố định quá lớn cho nội dung biến thiên vì có thể gây khoảng trống hoặc cắt nội dung. Ưu tiên tỷ lệ, min-height hợp lý và cấu trúc linh hoạt.

### 7.2. Dùng transform cho animation phù hợp

Animation thay đổi top, left, width, height, margin hoặc padding có thể làm layout phải tính lại. Nếu mục tiêu chỉ là chuyển động thị giác, có thể dùng transform hoặc opacity khi phù hợp.

Ví dụ:

~~~css
.card {
  transition: transform 180ms ease, opacity 180ms ease;
}

.card:hover {
  transform: translateY(-2px);
}
~~~

Không dùng transform để che một layout sai hoặc làm phần tử chồng lấn. Cần kiểm tra focus, hit area và khả năng truy cập.

### 7.3. Tránh chèn phần tử trước nội dung đã hiển thị

Nếu cần thêm thông báo hoặc khuyến mại, cân nhắc:
- Render vị trí từ đầu.
- Chèn sau khối nội dung liên quan.
- Dùng vùng overlay có kiểm soát.
- Dùng tương tác chủ động.
- Tránh prepend vào đầu danh sách khi người dùng đang đọc.

Nếu danh sách được cập nhật theo thời gian thực, hãy giữ vị trí cuộn và tránh thay đổi thứ tự các phần tử đang hiển thị ngoài ý muốn.

### 7.4. content-visibility và contain-intrinsic-size

Với nội dung dài ngoài viewport, CSS content-visibility có thể trì hoãn render một số phần để tiết kiệm công việc trình duyệt. Khi dùng, contain-intrinsic-size có thể cung cấp kích thước dự kiến cho vùng chưa được render.

Ví dụ:

~~~css
.article-section {
  content-visibility: auto;
  contain-intrinsic-size: auto 700px;
}
~~~

Giá trị 700px chỉ minh họa. Nếu kích thước nội dung thật khác xa kích thước dự kiến, khi vùng được render có thể xuất hiện shift. Cần đo kích thước thực tế theo loại nội dung và kiểm tra khi cuộn.

### 7.5. Sticky header và thay đổi chiều cao

Header có thể co lại khi người dùng cuộn. Nếu chiều cao thay đổi bằng height hoặc padding, phần nội dung có thể dịch chuyển.

Có thể thiết kế header có vùng chiếm chỗ ổn định và dùng transform cho phần chuyển động bên trong. Kiểm tra:
- Header khi tải lần đầu.
- Header sau khi cuộn.
- Khi mở menu.
- Khi banner được đóng.
- Khi viewport đổi kích thước.

Không để header thay đổi chiều cao bất ngờ khi font hoặc logo tải xong.

## 8. Responsive layout và kích thước viewport

Không thể giả định một kích thước slot hoặc ảnh phù hợp với mọi màn hình. CLS cần được kiểm tra trên các viewport và thiết bị khác nhau.

### 8.1. Thiết kế theo breakpoint

Với quảng cáo, hero, video và ảnh:
- Xác định kích thước ở desktop, tablet và mobile.
- Dùng CSS media queries hoặc container queries phù hợp.
- Dành trước không gian cho từng breakpoint.
- Tránh đổi chiều cao sau khi JavaScript phát hiện viewport.
- Kiểm tra các chiều rộng trung gian.

### 8.2. Tránh layout nhảy khi JavaScript đo viewport

Một số ứng dụng render layout mặc định rồi dùng JavaScript đo chiều rộng để thay đổi cấu trúc. Điều này có thể tạo shift sau khi trang hiển thị.

Ưu tiên CSS responsive cho bố cục. Nếu cần logic JavaScript, hãy bảo đảm kích thước hoặc cấu trúc cuối cùng được dự đoán trước hoặc vùng chứa giữ ổn định trong khi thay đổi.

### 8.3. Kiểm tra hướng màn hình và zoom

Thay đổi orientation, zoom hoặc kích thước cửa sổ có thể làm layout reflow. Những thay đổi do người dùng chủ động không nhất thiết là vấn đề CLS, nhưng vẫn cần kiểm tra tính dễ sử dụng.

Tập trung vào trường hợp trang tự thay đổi sau khi tải mà không có hành động của người dùng.

## 9. Đo CLS bằng dữ liệu thực tế và công cụ phòng lab

Cần kết hợp field data và lab data để biết vấn đề xuất hiện với người dùng thật và có thể tái hiện trong môi trường kiểm thử hay không.

### 9.1. Field data

Field data ghi nhận trải nghiệm thực tế từ người dùng trên thiết bị, mạng và điều kiện khác nhau. Các nguồn có thể gồm:
- Chrome UX Report (CrUX).
- PageSpeed Insights field data.
- Google Search Console Core Web Vitals report.
- RUM do website tự thu thập bằng thư viện Web Vitals.

Field data giúp phát hiện:
- CLS cao trên mobile nhưng không cao trên desktop.
- Một số template có vấn đề.
- Người dùng mạng chậm gặp shift nhiều hơn.
- Một nhóm trang có quảng cáo hoặc nội dung tải muộn gây ảnh hưởng.

CrUX thường dùng dữ liệu cửa sổ 28 ngày trượt và phân vị thứ 75. Vì vậy, thay đổi vừa triển khai có thể chưa phản ánh ngay trong dữ liệu.

### 9.2. Lab data

Lab data được đo trong môi trường kiểm thử có thể kiểm soát:
- Viewport.
- CPU throttling.
- Network throttling.
- Cache.
- Nội dung.
- Thời điểm bắt đầu.
- Hành động của người dùng.

Công cụ thường dùng:
- Lighthouse.
- Chrome DevTools Performance.
- PageSpeed Insights lab diagnostics.
- WebPageTest.
- Chrome Web Vitals extension.

Lab data hữu ích để tái hiện và xác định nguyên nhân. Nó không đại diện toàn bộ lượt truy cập thực tế.

### 9.3. Search Console Core Web Vitals report

Báo cáo Core Web Vitals trong Search Console phân nhóm URL theo trạng thái và loại thiết bị dựa trên dữ liệu người dùng thực tế khi có đủ dữ liệu. Một nhóm URL có thể đại diện cho các trang tương tự.

Báo cáo này không nhất thiết liệt kê mọi URL riêng lẻ. Khi nhóm URL bị đánh giá kém, hãy chọn các URL mẫu, kiểm tra template chung và xác minh bằng công cụ lab hoặc RUM.

### 9.4. PageSpeed Insights

PageSpeed Insights có thể kết hợp:
- Field data từ CrUX nếu URL hoặc origin có đủ dữ liệu.
- Lab data từ Lighthouse.
- Gợi ý chẩn đoán và cơ hội cải thiện.

Field data và lab data có thể khác nhau. Không chọn một kết quả rồi bỏ qua kết quả còn lại. Hãy dùng field data để biết trải nghiệm thật và lab để điều tra nguyên nhân có thể tái hiện.

## 10. Dùng Chrome DevTools tìm phần tử gây dịch chuyển

Chrome DevTools Performance là công cụ quan trọng để xác định layout shift trong một lần tải hoặc tương tác.

### 10.1. Ghi lại quá trình tải trang

Quy trình cơ bản:
1. Mở Chrome DevTools.
2. Chọn tab Performance.
3. Bật các tùy chọn cần thiết như Screenshots hoặc Web Vitals nếu có.
4. Bắt đầu recording.
5. Tải lại trang hoặc thực hiện thao tác tái hiện.
6. Dừng recording sau khi các thành phần tải xong.
7. Tìm track Layout Shifts hoặc các sự kiện liên quan.
8. Chọn từng shift để xem node và vùng ảnh hưởng.

Tên và bố cục giao diện có thể thay đổi theo phiên bản Chrome.

### 10.2. Xem phần tử trước và sau shift

Khi chọn một layout shift:
- Xem phần tử bị ảnh hưởng.
- So sánh vị trí trước và sau.
- Kiểm tra phần tử mới xuất hiện.
- Xác định script hoặc request xảy ra gần thời điểm đó.
- Xem screenshot để hiểu tác động trong viewport.

Nếu tiêu đề bị đẩy xuống, hãy kiểm tra quảng cáo, banner hoặc khối ảnh nằm phía trên thay vì chỉ chỉnh margin của tiêu đề.

### 10.3. Tái hiện trên mạng chậm

Một số shift chỉ xuất hiện khi tài nguyên tải chậm. Hãy thử:
- Slow 4G hoặc cấu hình mạng tương đương.
- CPU throttling.
- Cache lạnh.
- Lần tải đầu tiên.
- Trang có quảng cáo fill.
- Trang không có quảng cáo fill.
- API trả chậm.

Tải nhanh trên máy phát triển có thể che giấu vấn đề mà người dùng thực tế gặp phải.

### 10.4. Kiểm tra nhiều trạng thái trang

Ngoài lần tải đầu, cần kiểm tra:
- Sau khi quảng cáo xuất hiện.
- Sau khi ảnh lazy-load.
- Sau khi font được tải.
- Sau khi API trả dữ liệu.
- Khi banner được hiển thị hoặc đóng.
- Khi chuyển route trong SPA.
- Khi mở accordion hoặc tab.
- Khi cuộn đến phần nội dung động.

CLS có thể phát sinh sau load event. Chỉ đo trong vài giây đầu có thể bỏ sót shift xảy ra muộn.

## 11. Theo dõi layout shift bằng PerformanceObserver

Có thể dùng PerformanceObserver trong môi trường phát triển để ghi nhận các layout-shift entry và tìm node liên quan.

Ví dụ:

~~~javascript
if (typeof PerformanceObserver !== "undefined") {
  const observer = new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      if (entry.hadRecentInput) continue;

      console.log("Layout shift:", {
        value: entry.value,
        startTime: entry.startTime,
        sources: entry.sources?.map((source) => ({
          node: source.node,
          previousRect: source.previousRect,
          currentRect: source.currentRect
        }))
      });
    }
  });

  observer.observe({
    type: "layout-shift",
    buffered: true
  });
}
~~~

Đoạn mã này hữu ích cho debug trong trình duyệt hỗ trợ Layout Instability API. Nó không tự tính CLS hoàn chỉnh theo session window và không thay thế thư viện Web Vitals khi cần đo metric theo đúng định nghĩa.

### 11.1. Dùng thư viện web-vitals

Đối với RUM, có thể dùng thư viện web-vitals của Google để đo CLS theo cách triển khai được khuyến nghị.

Ví dụ minh họa:

~~~javascript
import { onCLS } from "web-vitals";

onCLS((metric) => {
  const report = {
    name: metric.name,
    value: metric.value,
    id: metric.id,
    rating: metric.rating
  };

  navigator.sendBeacon(
    "/rum/vitals",
    JSON.stringify(report)
  );
});
~~~

Trong production, cần:
- Gửi dữ liệu đến endpoint được kiểm soát.
- Không gửi thông tin cá nhân hoặc nội dung nhạy cảm.
- Gắn thông tin template, device class và release version phù hợp.
- Tránh thu thập quá nhiều dữ liệu không cần thiết.
- Tuân thủ chính sách consent và quyền riêng tư áp dụng cho website.
- Dùng sampling nếu lưu lượng lớn.

### 11.2. Gắn dữ liệu với template và phiên bản phát hành

Một giá trị CLS riêng lẻ không chỉ ra nguyên nhân. Nên phân nhóm theo:
- Page template.
- Device class.
- Release version.
- Ad slot variant.
- Có/không có quảng cáo.
- Có/không có banner.
- Loại nội dung.
- Network condition nếu được thu thập hợp lệ.

Nhờ đó có thể xác định một lần deploy làm CLS tăng trên trang sản phẩm mobile hoặc một loại quảng cáo cụ thể.

## 12. Ma trận chẩn đoán CLS theo nguồn

| Dấu hiệu | Nguyên nhân thường gặp | Bằng chứng cần xem | Hướng sửa |
|---|---|---|---|
| Nội dung nhảy khi ad xuất hiện | Slot chưa giữ chỗ | Layout shift event, ad request, slot size | Reserve slot theo breakpoint |
| Slot quảng cáo thay đổi chiều cao | Creative resize hoặc nhiều size | Iframe/container dimensions | Giới hạn size, dành chỗ phù hợp |
| Trang nhảy khi ảnh tải | Thiếu width/height hoặc ratio | DOM, image dimensions, Performance | Khai báo kích thước/aspect-ratio |
| Ảnh hero làm nội dung dịch chuyển | Khung hero phụ thuộc ảnh tải | HTML và CSS ban đầu | Dành trước khung hero |
| Video hoặc iframe mở rộng | Chưa có tỷ lệ | Iframe dimensions | Dùng aspect-ratio |
| Tiêu đề xuống dòng sau font swap | Font metric khác | Font loading, computed style | Metric-compatible fallback, preload chọn lọc |
| Banner đẩy nội dung | Chèn banner muộn ở đầu trang | DOM mutation, timing | Reserve area hoặc overlay phù hợp |
| Khối review xuất hiện muộn | API trả dữ liệu sau | Network, DOM, layout shift | Skeleton có kích thước gần thực |
| Header co giãn bất ngờ | JS đổi height/padding | Performance, CSS changes | Giữ vùng header ổn định |
| CLS chỉ cao trên mobile | Slot/ảnh không phù hợp breakpoint | Field data theo device, responsive test | Điều chỉnh kích thước mobile |
| CLS chỉ cao khi mạng chậm | Tài nguyên hoặc API đến muộn | Throttling, request timing | Reserve space, ưu tiên tải cần thiết |
| Shift sau route transition | SPA thay DOM hoặc giữ state sai | Performance, route lifecycle | Giữ layout shell và vùng chứa |
| Shift khi widget bên thứ ba tải | Widget thêm node hoặc resize | Network, iframe, mutation | Reserve space hoặc trì hoãn có kiểm soát |
| Shift khi danh sách cập nhật | Prepend hoặc reorder item | DOM mutations, scroll position | Không chèn phía trên vùng đang đọc |

## 13. Quy trình xử lý một lỗi CLS

Một quy trình rõ giúp đội SEO, frontend, quảng cáo và nội dung tìm cùng nguyên nhân.

### Bước 1: Xác định phạm vi

Ghi nhận:
- URL mẫu.
- Template.
- Thiết bị.
- CLS field và lab.
- Thời điểm.
- Release version.
- Có quảng cáo hoặc widget nào.
- Lỗi xảy ra ở lần tải đầu hay sau tương tác.

### Bước 2: Tái hiện

Dùng browser profile sạch và điều kiện mạng phù hợp. Thử nhiều lần với:
- Cache lạnh.
- Cache ấm.
- Mobile viewport.
- Desktop viewport.
- Ad fill/no-fill.
- API nhanh/chậm.
- Font cache có/không.

### Bước 3: Xác định phần tử bị dịch chuyển

Dùng DevTools Performance và screenshot. Ghi node, vị trí trước/sau, score và thời điểm.

### Bước 4: Tìm phần tử hoặc request gây shift

Đối chiếu:
- DOM insertion.
- CSS size change.
- Image load.
- Ad response.
- API completion.
- Font loading.
- Script bên thứ ba.

### Bước 5: Xác định lý do không gian chưa được dự trù

Hỏi:
- Có width/height hoặc aspect-ratio không?
- Ad slot có min-height không?
- Nội dung được prepend vào đâu?
- Placeholder có đúng kích thước không?
- Font fallback có metric khác không?
- JS có đổi geometry sau render không?

### Bước 6: Chọn giải pháp theo nguồn

Không dùng một mẹo CSS cho mọi trường hợp. Ảnh cần intrinsic size; quảng cáo cần slot reservation; nội dung API cần placeholder phù hợp; font cần metric tương thích.

### Bước 7: Kiểm thử hồi quy

Kiểm tra:
- CLS.
- LCP và INP để tránh đánh đổi hiệu năng.
- Layout trên nhiều viewport.
- Không có khoảng trắng quá lớn.
- Nội dung không bị cắt.
- Quảng cáo vẫn hiển thị đúng inventory.
- Accessibility và keyboard navigation.
- Trang vẫn hoạt động khi API hoặc ad provider lỗi.

### Bước 8: Theo dõi field data

Sau khi phát hành, theo dõi RUM, CrUX và Search Console theo thời gian. Dữ liệu field cần đủ thời gian và lượng truy cập để phản ánh thay đổi.

## 14. Tối ưu theo từng loại trang

### 14.1. Trang bài viết

Nguồn shift thường gặp:
- Quảng cáo giữa nội dung.
- Ảnh đầu bài.
- Font heading.
- Khối tác giả.
- Banner newsletter.
- Bài viết liên quan.

Nên:
- Dành trước vùng quảng cáo.
- Khai báo kích thước ảnh.
- Render heading và metadata ổn định.
- Không chèn newsletter phía trên đoạn người đọc đang xem.
- Đặt bài liên quan sau một section có cấu trúc.
- Kiểm tra sticky header và banner.

### 14.2. Trang sản phẩm

Nguồn shift:
- Ảnh gallery.
- Giá và khuyến mại.
- Tình trạng tồn kho.
- Widget review.
- Biến thể sản phẩm.
- Banner giao hàng.

Nên:
- Dành trước khung ảnh sản phẩm.
- Giữ vùng giá và nút mua ổn định.
- Dành vùng cho review summary.
- Không thay toàn bộ layout khi API tồn kho trả về.
- Giữ chiều cao vùng chọn biến thể phù hợp.
- Kiểm tra ảnh thumbnail và ảnh hero.

### 14.3. Trang danh mục

Nguồn shift:
- Quảng cáo đầu danh mục.
- Bộ lọc tải muộn.
- Số lượng sản phẩm.
- Ảnh thumbnail.
- Sort bar.
- Infinite scroll.

Nên:
- Giữ kích thước filter bar ổn định.
- Dùng ảnh có tỷ lệ xác định.
- Không chèn banner giữa grid sau khi tải.
- Giữ vị trí scroll khi cập nhật danh sách.
- Dành vùng cho quảng cáo theo breakpoint.

### 14.4. Trang địa phương

Nguồn shift:
- Bản đồ nhúng.
- Giờ hoạt động từ API.
- Review widget.
- Banner đặt lịch.
- Hình ảnh cửa hàng.

Nên:
- Dành trước khung bản đồ.
- Render địa chỉ và thông tin chính ổn định.
- Tải widget bản đồ sau nếu không cần cho nội dung đầu trang.
- Giữ vùng CTA đặt lịch có kích thước ổn định.
- Khai báo kích thước ảnh cửa hàng.

## 15. Những cách sửa sai có thể tạo vấn đề mới

| Cách làm | Rủi ro | Cách dùng đúng |
|---|---|---|
| Đặt min-height rất lớn cho mọi ad slot | Khoảng trắng lớn và giảm không gian nội dung | Dùng dữ liệu kích thước/fill theo breakpoint |
| Collapse slot trống sau khi tải | Nội dung phía dưới bị đẩy lên | Quyết định sớm hoặc thiết kế vùng ổn định |
| Lazy-load mọi ảnh | Ảnh LCP tải chậm | Chỉ lazy-load ảnh ngoài viewport |
| Đặt height cố định cho mọi ảnh | Méo hoặc crop ảnh không phù hợp | Dùng tỷ lệ và object-fit có chủ đích |
| Skeleton quá cao | Nội dung nhảy khi skeleton biến mất | Đo chiều cao thực và dùng placeholder gần đúng |
| Chuyển banner sang fixed để CLS bằng 0 | Banner có thể che nội dung và nút | Kiểm tra overlay, safe area và khả năng đóng |
| Tắt toàn bộ quảng cáo | Ảnh hưởng doanh thu và không xử lý gốc | Sửa slot sizing và creative behavior |
| Dùng transform cho mọi thành phần | Có thể gây chồng lấn và hit area sai | Chỉ dùng cho chuyển động thị giác phù hợp |
| Preload tất cả font | Cạnh tranh băng thông | Chỉ preload font cần thiết cho nội dung đầu |
| Chỉ test trên desktop | Bỏ sót shift mobile | Đo field và lab theo device |
| Chỉ dựa vào Lighthouse | Không đại diện mọi lượt truy cập | Kết hợp field data và RUM |
| Chỉ nhìn CLS tổng | Không tìm được nguồn gây shift | Dùng attribution, DevTools và phân nhóm |

## 16. Ví dụ thực hành: quảng cáo đầu trang làm tiêu đề dịch chuyển

Một trang tin tức có quảng cáo leaderboard nằm trên tiêu đề bài viết. Khi tải trang:
- HTML ban đầu không dành chỗ cho quảng cáo.
- Tiêu đề hiển thị ở vị trí gần đầu viewport.
- Ad server trả creative sau khoảng một giây.
- Một slot cao 250 pixel được chèn vào.
- Tiêu đề và toàn bộ nội dung bị đẩy xuống.

### 16.1. Chẩn đoán

Trong Performance recording:
- Layout shift xuất hiện ngay sau ad request.
- Tiêu đề và breadcrumb là các node bị dịch chuyển.
- Container quảng cáo được thêm vào trước các node này.
- Kích thước container ban đầu bằng 0, sau đó tăng lên.

Nguyên nhân gốc là vùng quảng cáo chưa được dự trù trước khi nội dung hiển thị.

### 16.2. Thiết kế lại slot

- Render container quảng cáo trong HTML ban đầu.
- Dành chiều cao phù hợp cho desktop và mobile.
- Giới hạn các creative được phép phân phối.
- Không chèn slot mới trước tiêu đề sau khi trang đã render.
- Có phương án cho trường hợp no-fill.
- Theo dõi creative resize và slot dimensions.

### 16.3. Kiểm tra sau sửa

Chạy lại với:
- Ad fill.
- No-fill.
- Mạng nhanh.
- Mạng chậm.
- Desktop.
- Mobile.

Kết quả mong đợi là vị trí tiêu đề không thay đổi khi creative xuất hiện. Cần đồng thời kiểm tra không có khoảng trắng bất hợp lý khi quảng cáo không được lấp đầy.

## 17. Ví dụ thực hành: ảnh sản phẩm tải muộn làm trang nhảy

Một trang sản phẩm có ảnh chính nằm phía trên giá và nút mua. HTML chỉ có thẻ img với src, không có width hoặc height. Khi ảnh tải xong, trình duyệt mới xác định tỷ lệ ảnh và đẩy giá cùng nút mua xuống.

### 17.1. Chẩn đoán

- Browser Network cho thấy ảnh tải sau document.
- Performance ghi nhận layout shift gần thời điểm ảnh hoàn tất.
- DOM ban đầu không dành vùng chứa.
- Ảnh nguồn có tỷ lệ 4:3.

### 17.2. Sửa

Khai báo kích thước nội tại và giữ tỷ lệ:

~~~html
<img
  src="/images/product-main.webp"
  width="1200"
  height="900"
  alt="Ảnh sản phẩm chính"
>
~~~

~~~css
.product-main-image {
  width: 100%;
  height: auto;
  display: block;
}
~~~

Nếu layout cần crop theo khung, dùng container có aspect-ratio và object-fit phù hợp.

### 17.3. Kiểm tra hồi quy

- Ảnh tải chậm và nhanh.
- Ảnh lỗi hoặc không tải.
- Các biến thể ảnh responsive.
- Mobile và desktop.
- Gallery thumbnail.
- Ảnh lazy-loaded ở phần dưới.

Mục tiêu là giữ chỗ ngay cả khi file ảnh chưa tải xong.

## 18. Ví dụ thực hành: khối đánh giá tải từ API

Trang sản phẩm hiển thị tên và mô tả ngay. Sau đó API đánh giá trả về một danh sách review dài và khối review được chèn trước phần mô tả. Nội dung phía dưới dịch chuyển.

### 18.1. Chẩn đoán

- Network cho thấy request review hoàn tất muộn.
- DOM ban đầu không có vùng review.
- Khi API trả dữ liệu, component thêm một khối mới.
- Các phần tử phía dưới bị đẩy xuống.

### 18.2. Hướng xử lý

- Render vùng review trong cấu trúc trang ngay từ đầu.
- Dành chiều cao dự kiến cho summary.
- Đưa danh sách review chi tiết xuống phần riêng.
- Dùng skeleton có kích thước gần với summary.
- Không chèn khối mới phía trên nội dung người dùng đang đọc.
- Xử lý API lỗi bằng trạng thái rỗng ổn định.

### 18.3. Kết quả cần xác minh

- Summary không làm dịch chuyển nội dung khi tải.
- API lỗi không tạo vùng cao bất thường.
- Số review dài/ngắn không làm layout nhảy lớn.
- Người dùng vẫn có thể mở danh sách review chủ động.
- Nội dung review công khai có thể được crawl theo chiến lược nội dung của website.

## 19. Checklist kiểm soát CLS trước và sau phát hành

### Quảng cáo
- [ ] Slot quảng cáo có trong cấu trúc ban đầu.
- [ ] Đã dành trước kích thước theo breakpoint.
- [ ] Đã kiểm tra fill và no-fill.
- [ ] Creative không tự ý làm slot thay đổi chiều cao ngoài dự kiến.
- [ ] Không chèn quảng cáo mới phía trên nội dung đang hiển thị.
- [ ] Sticky/anchor ads không che nội dung quan trọng.

### Ảnh và media
- [ ] Ảnh có width/height hoặc tỷ lệ khung hình.
- [ ] CSS giữ tỷ lệ hoặc crop có chủ đích.
- [ ] Ảnh responsive có tỷ lệ nhất quán.
- [ ] Ảnh LCP không bị lazy-load không cần thiết.
- [ ] Ảnh dưới viewport được lazy-load nhưng vẫn giữ chỗ.
- [ ] Video, iframe và embed có khung dự kiến.
- [ ] Placeholder có kích thước gần nội dung cuối.

### Nội dung tải muộn
- [ ] API không chèn khối lớn bất ngờ vào đầu trang.
- [ ] Skeleton có kích thước hợp lý.
- [ ] Banner/cookie có vùng hoặc overlay được thiết kế trước.
- [ ] Widget bên thứ ba không làm thay đổi layout ngoài dự kiến.
- [ ] Cá nhân hóa không thay toàn bộ cấu trúc sau khi render.
- [ ] Header và menu giữ geometry ổn định.

### Font và CSS
- [ ] Font fallback có metric tương thích.
- [ ] Font quan trọng được preload có chọn lọc.
- [ ] Không animation width/height/margin không cần thiết.
- [ ] Ưu tiên transform/opacity cho chuyển động thị giác phù hợp.
- [ ] Nội dung ngoài viewport có kích thước dự kiến khi dùng content-visibility.
- [ ] Responsive layout được kiểm tra ở nhiều breakpoint.

### Đo lường và QA
- [ ] Đã xem field data theo thiết bị.
- [ ] Đã chạy lab test trên cache lạnh và mạng chậm.
- [ ] Đã ghi Performance trace và xác định node gây shift.
- [ ] Đã so sánh trước/sau theo cùng điều kiện.
- [ ] Đã kiểm tra cả trường hợp quảng cáo/API không trả dữ liệu.
- [ ] Đã theo dõi CLS cùng LCP và INP.
- [ ] Đã theo dõi CrUX, Search Console hoặc RUM sau phát hành.
- [ ] Đã ghi release version và thời điểm đo.

## 20. Tài liệu tham khảo chính thức

- [web.dev – Cumulative Layout Shift (CLS)](https://web.dev/articles/cls): định nghĩa, cách tính và cách diễn giải CLS.
- [web.dev – Optimize Cumulative Layout Shift](https://web.dev/articles/optimize-cls): cách chẩn đoán và giảm layout shifts, bao gồm field và lab data.
- [Google Search Central – Core Web Vitals and Google Search results](https://developers.google.com/search/docs/appearance/core-web-vitals): vai trò của Core Web Vitals trong trải nghiệm trang và Search.
- [web.dev – Optimize CLS: Images without dimensions](https://web.dev/articles/optimize-cls#images_without_dimensions): dành trước không gian cho ảnh và media.
- [MDN – aspect-ratio](https://developer.mozilla.org/en-US/docs/Web/CSS/aspect-ratio): xác định tỷ lệ khung hình bằng CSS.
- [MDN – HTMLImageElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement): thuộc tính và hành vi của ảnh trong trình duyệt.
- [Chrome DevTools – Performance panel](https://developer.chrome.com/docs/devtools/performance/): ghi và phân tích hoạt động trình duyệt.
- [web.dev – Web Vitals](https://web.dev/articles/vitals): cách đo và diễn giải các chỉ số trải nghiệm chính.

Giảm CLS bắt đầu từ việc dự đoán không gian mà mỗi thành phần sẽ cần trước khi nội dung xuất hiện. Quảng cáo cần slot ổn định theo breakpoint; ảnh, video và iframe cần kích thước hoặc tỷ lệ; nội dung API và widget cần placeholder gần với kích thước thực; font cần metric phù hợp để tránh văn bản xuống dòng lại. Khi kết hợp field data, lab test và bằng chứng từ DevTools, đội phát triển có thể xác định đúng phần tử gây shift, sửa ở nguồn và xác minh rằng trang ổn định hơn trên cả desktop lẫn mobile.
