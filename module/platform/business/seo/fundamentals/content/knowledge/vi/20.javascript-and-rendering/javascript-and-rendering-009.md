# Bảo đảm metadata, canonical và structured data nhất quán sau render

Website dùng JavaScript có thể tạo hoặc thay đổi nhiều thành phần quan trọng sau khi trình duyệt tải HTML ban đầu. Title có thể được cập nhật sau khi API trả dữ liệu; canonical có thể được thêm khi ứng dụng nhận diện route; JSON-LD có thể được tạo từ thông tin sản phẩm; thẻ robots hoặc hreflang có thể thay đổi trong quá trình hydration. Nếu HTML ban đầu và DOM sau render không thống nhất, công cụ tìm kiếm có thể nhận tín hiệu khác nhau tùy thời điểm xử lý, còn crawler mạng xã hội có thể nhìn thấy metadata thiếu hoặc sai.

**Bảo đảm metadata, canonical và structured data nhất quán sau render** là quá trình thiết kế, triển khai và kiểm tra để các tín hiệu SEO quan trọng phản ánh cùng một trang, cùng một nội dung và cùng một URL chuẩn ở mọi giai đoạn cần thiết. Mục tiêu không chỉ là tạo đúng thẻ trong DOM cuối cùng, mà còn bảo đảm HTML ban đầu, dữ liệu sau khi JavaScript chạy, trạng thái sau hydration và nội dung thực tế không mâu thuẫn.

Các thành phần cần quản lý gồm title, meta description, robots meta, canonical, hreflang, Open Graph, Twitter Card, JSON-LD và dữ liệu nội dung mà chúng mô tả như tên sản phẩm, giá, tình trạng hàng, tiêu đề bài viết, tác giả và ngày xuất bản.

Một trang có thể render đẹp trên trình duyệt nhưng vẫn gửi tín hiệu SEO sai. Vì vậy, cần kiểm tra cả phản hồi HTML ban đầu, DOM sau render và cách Google nhìn nhận URL.

## 1. Phân biệt HTML ban đầu, DOM và nội dung sau render

Khi trình duyệt truy cập một URL, máy chủ có thể trả về HTML đã chứa nội dung và metadata, hoặc chỉ trả về một khung ứng dụng để JavaScript tải dữ liệu rồi tạo trang.

| Lớp | Ý nghĩa | Cách kiểm tra | Rủi ro thường gặp |
|---|---|---|---|
| HTML ban đầu (raw response/source) | Nội dung máy chủ trả về trước khi JavaScript chạy | View Source, HTTP response hoặc công cụ tải HTML | Thiếu title, canonical, robots hoặc nội dung chính |
| DOM sau render | Cấu trúc tài liệu sau khi JavaScript chạy và thay đổi DOM | DevTools Elements, rendered HTML, công cụ kiểm tra URL | Metadata bị ghi đè, trùng thẻ hoặc cập nhật sai route |
| Nội dung người dùng nhìn thấy | Nội dung thực tế sau tải dữ liệu, CSS và tương tác | Trình duyệt, thiết bị thật, kiểm tra trạng thái đăng nhập | Nội dung hiển thị khác metadata hoặc structured data |

HTML ban đầu và DOM sau render không nhất thiết giống nhau. Trong ứng dụng client-side, phần tử head có thể gần như trống lúc tải ban đầu rồi được JavaScript bổ sung. Trong SSR hoặc SSG, title, canonical và nội dung thường đã có trong HTML đầu tiên, sau đó JavaScript hydrate ứng dụng.

### DOM không phải bản sao cố định của HTML nguồn

JavaScript có thể thêm, xóa hoặc thay đổi title và meta; thay canonical theo route; tạo hoặc cập nhật script JSON-LD; thay nội dung trang khi API trả dữ liệu; hoặc chuyển người dùng sang route khác mà không tải lại toàn bộ tài liệu.

Chỉ xem View Source có thể bỏ sót thay đổi sau render; chỉ xem Elements cũng có thể bỏ qua việc HTML ban đầu đã gửi tín hiệu khác.

### Công cụ tìm kiếm có thể cần thời gian để render

Google có khả năng xử lý JavaScript và dùng dịch vụ render để tạo nội dung sau khi tải trang. Quá trình này có thể diễn ra sau giai đoạn crawl HTML ban đầu và không nhất thiết hoàn tất ngay trong cùng thời điểm. Các công cụ tìm kiếm khác, mạng xã hội và crawler bên thứ ba có thể xử lý JavaScript theo cách khác hoặc không render đầy đủ.

Do đó, metadata quan trọng nên có sẵn trong HTML ban đầu khi kiến trúc cho phép. Không nên phụ thuộc hoàn toàn vào một thay đổi JavaScript chạy muộn để xác định URL chuẩn hoặc chỉ thị lập chỉ mục.

## 2. Vòng đời render và điểm có thể phát sinh sai lệch

Một trang dùng JavaScript thường đi qua các bước khái quát:

~~~text
Yêu cầu URL
    ↓
Máy chủ trả HTML ban đầu
    ↓
Trình duyệt tải CSS, JavaScript và tài nguyên
    ↓
JavaScript khởi tạo ứng dụng
    ↓
Hydration hoặc client-side rendering
    ↓
Ứng dụng gọi API và nhận dữ liệu
    ↓
DOM, nội dung và metadata được cập nhật
    ↓
Người dùng tương tác hoặc chuyển route
    ↓
Metadata và structured data phải tiếp tục khớp route hiện tại
~~~

Các điểm dễ phát sinh lỗi:

1. Máy chủ trả metadata mặc định cho mọi URL.
2. JavaScript không chạy hoặc bị lỗi trước khi cập nhật head.
3. API trả dữ liệu chậm khiến metadata tạm thời không chính xác.
4. Hydration ghi đè metadata SSR bằng dữ liệu mặc định.
5. SPA đổi nội dung nhưng không cập nhật title, canonical hoặc JSON-LD.
6. Chuyển route nhanh khiến dữ liệu của trang trước ghi vào trang sau.
7. Component cũ không được dọn khỏi head, tạo nhiều canonical hoặc JSON-LD trùng.
8. Structured data khác nội dung người dùng nhìn thấy.

Một thiết kế tốt phải xác định nguồn dữ liệu chuẩn, thời điểm metadata được tạo và cách dọn metadata cũ khi route thay đổi.

## 3. Những thành phần metadata cần được đồng bộ

Không phải mọi thẻ trong head đều có cùng vai trò. Cần phân biệt thành phần ảnh hưởng đến crawl/index, thành phần mô tả trang và thành phần phục vụ chia sẻ.

| Thành phần | Mục đích | Yêu cầu nhất quán |
|---|---|---|
| title | Tiêu đề tài liệu và tín hiệu hiển thị trong kết quả | Phù hợp nội dung, duy nhất theo trang, cập nhật đúng route |
| meta description | Đề xuất mô tả cho snippet | Mô tả đúng nội dung hiện tại; Google có thể tự tạo snippet khác |
| meta robots | Chỉ thị lập chỉ mục và hiển thị snippet | Không mâu thuẫn giữa HTML ban đầu và DOM sau render |
| canonical | Gợi ý URL đại diện | Khớp URL chuẩn, redirect, sitemap và internal links |
| hreflang | Khai báo phiên bản ngôn ngữ/khu vực tương đương | Các phiên bản tham chiếu lẫn nhau và canonical phù hợp |
| Open Graph | Thông tin khi chia sẻ trên mạng xã hội | Tiêu đề, mô tả, ảnh và URL phản ánh đúng trang |
| Twitter Card | Thông tin hiển thị khi chia sẻ trên X | Khớp nội dung và ảnh đại diện |
| JSON-LD | Mô tả thực thể và nội dung có cấu trúc | Dữ liệu đúng, hợp lệ và phù hợp nội dung hiển thị |

### Title và meta description

Title nên mô tả chính xác nội dung và mục đích của trang. Mỗi route cần có title phù hợp riêng. Nếu SPA chỉ đổi nội dung chính mà giữ title của trang trước, trang mới có thể mang title sai.

Meta description nên tóm tắt nội dung chính, nhưng Google không bắt buộc dùng nguyên văn thẻ này làm snippet. Google có thể chọn đoạn văn khác trên trang theo truy vấn. Dù vậy, mô tả sai hoặc cũ vẫn là vấn đề chất lượng metadata.

### Robots meta

Robots meta có thể chứa các chỉ thị như index, noindex, follow hoặc nofollow. Không để template thêm noindex mặc định rồi trông chờ JavaScript xóa nó sau khi API trả dữ liệu. Google có thể không render trang nếu phát hiện noindex trong HTML ban đầu. Hãy quyết định trạng thái index ở phía máy chủ hoặc ngay khi tạo HTML ban đầu.

### Open Graph và metadata chia sẻ

Open Graph và Twitter Card thường được đọc bởi crawler mạng xã hội. Nhiều crawler chia sẻ không thực thi JavaScript giống Google. Nếu các thẻ này chỉ được thêm sau khi ứng dụng chạy, ảnh hoặc tiêu đề chia sẻ có thể thiếu. Nên xuất chúng trong HTML ban đầu.

## 4. Chọn kiến trúc render phù hợp cho metadata SEO

Không có một kiến trúc render duy nhất phù hợp mọi trang. Điều quan trọng là metadata quan trọng được tạo đúng từ dữ liệu của URL.

| Kiến trúc | Cách tạo HTML | Khả năng cung cấp metadata ban đầu | Điểm cần quản lý |
|---|---|---|---|
| SSR | Máy chủ render theo request | Có thể tạo đầy đủ theo URL và dữ liệu mới nhất | Cache, thời gian phản hồi, dữ liệu API |
| SSG | HTML được tạo trước khi deploy/build | Có thể chứa đầy đủ metadata và nội dung | Tái tạo khi nội dung thay đổi |
| ISR hoặc revalidation | HTML tĩnh được cập nhật theo cơ chế làm mới | Có thể cung cấp metadata từ bản build hoặc bản cache | Độ trễ cập nhật và invalidation |
| CSR | Trình duyệt tạo nội dung bằng JavaScript | HTML ban đầu có thể thiếu metadata theo trang | Phụ thuộc JavaScript, API và quá trình render |
| Hybrid | Kết hợp server render, static và client render | Có thể tối ưu từng loại route | Đồng bộ dữ liệu giữa server và client |

### SSR

Server-side rendering tạo HTML theo request. Máy chủ có thể lấy dữ liệu sản phẩm hoặc bài viết rồi xuất title, description, canonical và JSON-LD ngay trong response. Cần tránh tình trạng metadata trên server khác với dữ liệu client nhận sau hydration.

### SSG

Static site generation tạo HTML trước khi người dùng truy cập. Phù hợp với nội dung ít thay đổi hoặc có thể tái tạo theo lịch. Khi bài viết hoặc sản phẩm thay đổi, quy trình build/revalidation phải cập nhật cả nội dung và metadata.

### CSR

Client-side rendering thường trả một HTML khung, sau đó JavaScript lấy dữ liệu và tạo nội dung. Google có thể render JavaScript trong nhiều trường hợp, nhưng việc phụ thuộc hoàn toàn vào client làm tăng rủi ro về độ trễ, lỗi tài nguyên và crawler không thực thi JavaScript.

Với trang quan trọng về SEO, cân nhắc SSR, SSG hoặc hybrid rendering để title, canonical, robots và nội dung chính có mặt trong HTML ban đầu.

### Hybrid rendering

Có thể dùng SSR/SSG cho nội dung và metadata chính, còn client-side JavaScript phụ trách tương tác như bộ lọc, giỏ hàng hoặc tab. Cách này giúp nội dung có thể được khám phá ngay cả khi JavaScript chưa chạy, đồng thời vẫn duy trì trải nghiệm tương tác.

## 5. Xây dựng một nguồn dữ liệu chuẩn cho metadata

Metadata không nên được nhập riêng ở nhiều component hoặc được tạo từ những biến khác nhau. Cần có một nguồn dữ liệu chuẩn theo route hoặc thực thể.

Ví dụ cấu trúc dữ liệu trang:

~~~json
{
  "url": "https://example.com/san-pham/model-a/",
  "title": "Máy lọc nước Model A: thông số và giá",
  "description": "Xem thông số, công nghệ lọc, giá và chính sách bảo hành của máy lọc nước Model A.",
  "canonical": "https://example.com/san-pham/model-a/",
  "robots": "index,follow",
  "image": "https://cdn.example.com/images/model-a-main.jpg",
  "locale": "vi_VN"
}
~~~

Đây là ví dụ dữ liệu nội bộ để minh họa. Hệ thống có thể dùng schema hoặc tên trường khác.

Từ cùng một đối tượng dữ liệu, ứng dụng có thể tạo title, meta description, canonical, Open Graph, Twitter Card, JSON-LD và breadcrumb.

### Lợi ích của một nguồn dữ liệu

- Giảm nguy cơ title khác với JSON-LD name.
- Giảm nguy cơ canonical khác URL đang hiển thị.
- Tránh giá sản phẩm trong schema khác giá trên trang.
- Giúp kiểm thử tự động dễ hơn.
- Cho phép cập nhật metadata cùng thời điểm cập nhật nội dung.

### Không dùng dữ liệu chưa xác thực

Nếu API trả lỗi hoặc chưa có dữ liệu, không tạo structured data với giá mặc định, tên sản phẩm placeholder hoặc trạng thái còn hàng giả. Có thể trả trang lỗi phù hợp, hiển thị trạng thái đang tải cho người dùng hoặc không xuất JSON-LD cho đến khi dữ liệu hợp lệ.

## 6. Quản lý title và meta description khi render bằng JavaScript

Ứng dụng cần xác định title và description theo URL hiện tại, không chỉ theo component được mount đầu tiên.

### Quy tắc triển khai

- Mỗi trang indexable có title mô tả riêng.
- Title phải được cập nhật khi route thay đổi.
- Không giữ title của route trước khi dữ liệu mới tải xong.
- Không để component con và component cha cùng tạo nhiều thẻ description.
- Meta description cần khớp nội dung đang hiển thị.
- Nếu dữ liệu chưa đủ, dùng metadata dự phòng đúng với loại trang, không dùng một tiêu đề chung cho toàn bộ website.
- Sau khi chuyển route, dọn hoặc thay thế metadata cũ.

### Ví dụ lỗi trong SPA

Người dùng truy cập trang A, title được đặt thành “Máy lọc nước Model A”. Sau đó họ chuyển sang trang B mà ứng dụng chỉ cập nhật phần nội dung chính. Nếu title không đổi, trang B vẫn mang title của Model A. Nếu JSON-LD cũ vẫn còn, Google có thể đọc dữ liệu sản phẩm A trên URL B.

### Kiểm tra title

1. Mở URL trực tiếp trong tab mới.
2. Kiểm tra title trong HTML ban đầu.
3. Kiểm tra title trong DOM sau khi render.
4. Chuyển sang route khác trong SPA.
5. Kiểm tra title sau chuyển route.
6. Tải lại trực tiếp URL mới và so sánh.
7. Kiểm tra khi API chậm hoặc lỗi.

## 7. Bảo đảm canonical nhất quán trước và sau render

Canonical là tín hiệu gợi ý URL đại diện cho một trang hoặc nhóm trang trùng lặp/tương tự. Khi JavaScript tham gia tạo head, canonical cần được quản lý đặc biệt cẩn thận.

### Quy tắc canonical

- Dùng URL tuyệt đối.
- Chỉ có một canonical chính cho mỗi tài liệu.
- Canonical trỏ đến URL chuẩn có thể truy cập và phù hợp nội dung.
- URL canonical nên nhất quán với redirect, internal links và sitemap.
- Trang indexable độc lập thường nên có canonical tự tham chiếu.
- Không canonical các trang có intent hoặc nội dung khác biệt đáng kể chỉ để gom từ khóa.
- Không để canonical của trang trước còn tồn tại sau khi SPA chuyển route.

### HTML ban đầu và DOM sau render phải cùng ý nghĩa

Ví dụ URL hiện tại là:

~~~text
https://example.com/san-pham/model-a/
~~~

HTML ban đầu khai báo:

~~~html
<link rel="canonical" href="https://example.com/san-pham/model-a/">
~~~

DOM sau render cũng phải có cùng canonical. Nếu JavaScript đổi canonical sang trang chủ, URL có tham số hoặc sản phẩm khác, website đang gửi tín hiệu không nhất quán.

### JavaScript có thể tạo canonical nhưng cần kiểm soát

Google có thể xử lý canonical được thêm bằng JavaScript trong một số trường hợp. Tuy nhiên, cách an toàn là tạo canonical chính xác ngay trong HTML ban đầu. Nếu server đã xuất canonical, JavaScript không nên thay đổi sang một URL khác trừ khi có lý do rõ ràng và nội dung thực sự tương đương.

Không tạo hai thẻ canonical cùng lúc. Một số thư viện head manager có thể thêm thẻ mới mà không xóa thẻ cũ nếu key hoặc cơ chế quản lý không đúng.

### Canonical không thay thế redirect

Nếu URL cũ đã được thay thế vĩnh viễn, redirect 301 thường phù hợp hơn. Canonical chỉ gợi ý URL đại diện trong khi URL biến thể vẫn có thể truy cập. Không dùng canonical để che giấu một URL cũ đang cần chuyển hướng.

## 8. Kiểm soát canonical khi có tham số và route động

Ứng dụng có thể tạo nhiều URL từ tham số, bộ lọc, sắp xếp hoặc trạng thái giao diện.

Ví dụ:

~~~text
https://example.com/may-loc-nuoc/
https://example.com/may-loc-nuoc/?sort=price
https://example.com/may-loc-nuoc/?utm_source=email
https://example.com/may-loc-nuoc/?filter=ro
~~~

Không phải mọi tham số đều cần canonical về cùng một URL. Cần phân biệt tham số theo dõi chiến dịch, tham số sắp xếp, tham số lọc, phân trang và biến thể sản phẩm. Một số tham số không thay đổi nội dung; một số khác có thể tạo nội dung và nhu cầu tìm kiếm riêng.

### Quy tắc thực hiện

1. Xác định tham số nào làm thay đổi nội dung có ý nghĩa.
2. Xác định URL nào có mục tiêu index.
3. Tạo canonical theo quy tắc nhất quán.
4. Không xóa tham số có ý nghĩa khỏi canonical một cách máy móc.
5. Đồng bộ internal links và sitemap với URL mục tiêu.
6. Kiểm tra URL sau render và URL tải trực tiếp.

### Không dùng một canonical tĩnh cho mọi route

Một lỗi phổ biến là template dùng cùng canonical trang chủ hoặc URL danh mục cho mọi trang sản phẩm. Hãy lấy canonical từ dữ liệu route đã chuẩn hóa, không ghép chuỗi URL theo cách dễ tạo sai host, giao thức hoặc đường dẫn.

## 9. Hreflang và canonical trên website đa ngôn ngữ

Website có nhiều phiên bản ngôn ngữ hoặc thị trường cần bảo đảm canonical và hreflang không mâu thuẫn.

Ví dụ:

~~~html
<link rel="canonical" href="https://example.com/vi/san-pham/model-a/">
<link rel="alternate" hreflang="vi" href="https://example.com/vi/san-pham/model-a/">
<link rel="alternate" hreflang="en" href="https://example.com/en/products/model-a/">
<link rel="alternate" hreflang="x-default" href="https://example.com/products/model-a/">
~~~

Đây là ví dụ minh họa; các phiên bản cần thực sự tương đương về nội dung và mục đích.

### Các nguyên tắc

- Mỗi phiên bản ngôn ngữ có canonical phù hợp với chính URL đó khi là trang độc lập.
- Hreflang khai báo các phiên bản tương đương và cần tham chiếu hai chiều.
- URL trong hreflang phải truy cập được và là URL chuẩn.
- Không canonical tất cả ngôn ngữ về một ngôn ngữ mặc định nếu nội dung là các phiên bản dành cho thị trường khác nhau.
- Metadata title, description và JSON-LD cần phản ánh đúng ngôn ngữ của trang.
- Khi route thay đổi, không để hreflang của trang trước còn sót lại.

Nếu JavaScript tạo hreflang, phải kiểm tra DOM cuối và bảo đảm danh sách alternate tương ứng với route hiện tại. Với trang SEO quan trọng, nên xuất hreflang trong HTML ban đầu hoặc sitemap phù hợp.

## 10. Structured data phải khớp nội dung hiển thị

Structured data giúp công cụ tìm kiếm hiểu thực thể và nội dung trang theo một cấu trúc rõ ràng. JSON-LD là định dạng phổ biến, thường được đặt trong thẻ script với type application/ld+json.

Dữ liệu có cấu trúc có thể mô tả Product và Offer, Article hoặc NewsArticle, BreadcrumbList, Organization hoặc LocalBusiness, VideoObject, Event, Recipe và các loại khác khi phù hợp.

### Quy tắc nhất quán

- Thực thể trong JSON-LD phải là nội dung thực sự được trình bày trên trang.
- Tên, mô tả, hình ảnh và URL phải đúng.
- Giá, tiền tệ và tình trạng còn hàng phải khớp thông tin người dùng nhìn thấy.
- Ngày xuất bản và ngày sửa đổi phải phản ánh thời điểm thực.
- Tác giả và nhà xuất bản phải xác định đúng.
- Không khai báo đánh giá hoặc xếp hạng không hiển thị hoặc không có nguồn hợp lệ.
- Không dùng structured data để quảng cáo nội dung không tồn tại.

### Structured data có thể được thêm bằng JavaScript

Google có thể xử lý JSON-LD được tạo sau khi JavaScript chạy nếu trang được render thành công và dữ liệu truy cập được. Tuy vậy, nếu JSON-LD quan trọng phụ thuộc vào API chậm, lỗi hoặc yêu cầu tương tác, dữ liệu có thể không xuất hiện trong lần render mà crawler xử lý.

Với trang sản phẩm, bài viết hoặc nội dung quan trọng, nên tạo JSON-LD từ cùng dữ liệu với HTML ban đầu nếu kiến trúc cho phép. Không cần đợi người dùng bấm nút hoặc mở tab mới mới tạo structured data mô tả nội dung chính.

## 11. Ví dụ JSON-LD cho trang sản phẩm

Ví dụ sau mô tả một sản phẩm. Tất cả giá trị là giả định và phải được thay bằng dữ liệu thực tế của trang.

~~~json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước Model A",
  "description": "Máy lọc nước gia đình với hệ thống lọc RO.",
  "image": [
    "https://cdn.example.com/images/model-a-main.jpg"
  ],
  "sku": "MODEL-A",
  "brand": {
    "@type": "Brand",
    "name": "Example"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://example.com/san-pham/model-a/",
    "priceCurrency": "VND",
    "price": "5900000",
    "availability": "https://schema.org/InStock"
  }
}
~~~

### Những điều cần đồng bộ

| Trường JSON-LD | Nguồn kiểm tra trên trang |
|---|---|
| name | Tên sản phẩm hiển thị |
| description | Mô tả sản phẩm có thể đọc được |
| image | Ảnh sản phẩm thực tế |
| sku | Mã sản phẩm chính xác |
| brand | Thương hiệu được trình bày |
| offers.price | Giá đang hiển thị theo đúng điều kiện |
| offers.priceCurrency | Đơn vị tiền tệ |
| offers.availability | Tình trạng hàng thực tế |
| offers.url | URL sản phẩm chuẩn |

Nếu giá thay đổi qua API, JSON-LD phải được cập nhật cùng lúc với giá hiển thị. Không để HTML cho thấy 5.900.000 VND nhưng structured data khai báo 4.900.000 VND. Nếu sản phẩm hết hàng, không tiếp tục khai báo InStock.

## 12. Ví dụ JSON-LD cho bài viết

~~~json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Cách chọn máy lọc nước cho gia đình",
  "description": "Các tiêu chí đánh giá công nghệ lọc, công suất và chi phí sử dụng.",
  "image": [
    "https://cdn.example.com/images/huong-dan-may-loc-nuoc.jpg"
  ],
  "datePublished": "2026-11-20T09:00:00+07:00",
  "dateModified": "2026-12-10T14:30:00+07:00",
  "author": {
    "@type": "Person",
    "name": "Nguyen Van A"
  },
  "publisher": {
    "@type": "Organization",
    "name": "Example",
    "logo": {
      "@type": "ImageObject",
      "url": "https://example.com/assets/logo.png"
    }
  },
  "mainEntityOfPage": {
    "@type": "WebPage",
    "@id": "https://example.com/blog/cach-chon-may-loc-nuoc/"
  }
}
~~~

### Kiểm tra tính nhất quán

- Headline phải khớp hoặc phản ánh đúng tiêu đề bài viết.
- Description phải mô tả nội dung thực tế.
- Image phải là ảnh phù hợp với bài.
- datePublished không được thay bằng ngày cập nhật.
- dateModified chỉ đổi khi nội dung được cập nhật đáng kể.
- Author và publisher phải là thực thể có thật và được trình bày phù hợp.
- mainEntityOfPage phải trỏ đến URL chuẩn của bài.

Không khai báo ngày sửa đổi mới chỉ vì hệ thống build lại trang. Không dùng tên tác giả giả định hoặc logo không thuộc nhà xuất bản.
## 13. Tránh structured data trùng lặp sau hydration

Một lỗi phổ biến là SSR đã xuất JSON-LD, sau đó component client lại thêm một script khác cho cùng thực thể. DOM cuối có thể chứa hai Product hoặc hai Article với dữ liệu khác nhau.

### Nguyên nhân

- Server và client cùng render JSON-LD mà không có cơ chế thay thế.
- Head manager không nhận diện key của script.
- Component mount nhiều lần khi chuyển route.
- Dữ liệu API đến muộn và tạo thêm script thay vì cập nhật script cũ.
- Component cũ không được unmount hoặc dọn khi route đổi.

### Cách kiểm soát

- Chỉ có một nguồn chịu trách nhiệm xuất JSON-LD chính cho mỗi thực thể.
- Nếu SSR đã xuất JSON-LD, hydration nên tiếp nhận cùng dữ liệu thay vì thêm bản sao.
- Dùng key ổn định hoặc cơ chế quản lý head của framework.
- Khi chuyển route, xóa JSON-LD của route trước.
- Kiểm tra DOM cuối có script trùng hoặc dữ liệu mâu thuẫn không.
- Kiểm tra nhiều loại schema có liên quan có được tổ chức đúng quan hệ không.

Một trang có thể có nhiều thực thể khác nhau như Organization, BreadcrumbList và Product. Điều cần tránh là lặp cùng một thực thể nhiều lần với thông tin khác nhau hoặc tạo các thực thể không liên quan.

## 14. Quản lý dữ liệu bất đồng bộ và trạng thái tải

Metadata và structured data thường phụ thuộc API. Nếu dữ liệu đến muộn, ứng dụng cần xử lý trạng thái tải, lỗi và thay đổi dữ liệu một cách có chủ đích.

### Không phát metadata từ dữ liệu placeholder

Ví dụ, khi trang sản phẩm vừa tải, tên tạm thời là “Đang tải sản phẩm”, giá là 0 và tình trạng hàng là InStock mặc định. Nếu các giá trị này được đưa vào title hoặc JSON-LD, crawler có thể đọc metadata sai.

### Xử lý trạng thái dữ liệu

| Trạng thái | Nội dung người dùng | Metadata/structured data |
|---|---|---|
| Đang tải | Skeleton hoặc thông báo đang tải | Dùng metadata an toàn từ server nếu có; không tạo dữ liệu giả |
| Thành công | Nội dung thật | Cập nhật title, description, canonical và JSON-LD từ cùng nguồn |
| Không tìm thấy | Trang 404 phù hợp | Trả HTTP 404 nếu tài nguyên không tồn tại; không để Product schema cũ |
| Không có quyền | Trang yêu cầu đăng nhập hoặc 403 | Không phát metadata công khai của nội dung riêng tư |
| Lỗi tạm thời | Thông báo lỗi phù hợp | Không giữ structured data lỗi thời như thể dữ liệu hiện tại |

### Tránh race condition

Khi người dùng chuyển từ sản phẩm A sang B trước khi API A hoàn tất, phản hồi A có thể đến muộn và ghi đè title hoặc JSON-LD của B. Hãy gắn dữ liệu với route/request hiện tại, hủy request cũ khi phù hợp hoặc bỏ qua phản hồi không còn thuộc route đang hiển thị.

## 15. Metadata khi điều hướng trong SPA

Ứng dụng Single Page Application có thể thay route mà không tải lại toàn bộ document. Điều đó có nghĩa hệ thống phải tự cập nhật các thành phần SEO theo mỗi route.

### Những gì cần cập nhật

- document title.
- Meta description.
- Canonical.
- Robots meta nếu trạng thái index thực sự khác.
- Hreflang.
- Open Graph và Twitter Card.
- JSON-LD.
- Breadcrumb nếu cấu trúc trang thay đổi.

### Những gì cần dọn

- Metadata của route trước.
- JSON-LD của thực thể cũ.
- Hreflang của phiên bản cũ.
- Canonical cũ.
- Thẻ social image hoặc description không còn đúng.

### Kiểm tra route nội bộ và tải trực tiếp

Một route có thể hoạt động đúng khi điều hướng từ trang chủ nhưng lỗi khi người dùng hoặc crawler truy cập trực tiếp URL. Kiểm tra cả hai cách:

1. Mở URL trực tiếp trong tab mới.
2. Truy cập trang chủ rồi điều hướng nội bộ đến URL.
3. Nhấn Back và Forward.
4. Chuyển nhanh qua nhiều route.
5. Tải lại trang ở route con.
6. Kiểm tra title, canonical và JSON-LD sau mỗi lần chuyển.

Máy chủ phải xử lý deep link đúng cách. Nếu URL con trả 404 ở server dù SPA có thể điều hướng đến nó từ trang chủ, crawler có thể không truy cập được route đó.

## 16. Hydration và sự khác biệt giữa server/client

Hydration gắn các event handler và trạng thái ứng dụng phía client vào HTML đã được server render. Nếu server và client dùng dữ liệu hoặc logic khác nhau, nội dung có thể bị thay đổi sau khi hydrate.

### Các nguyên nhân thường gặp

- Server dùng cache cũ, client lấy dữ liệu mới.
- Server render theo ngôn ngữ mặc định, client đổi ngôn ngữ theo trình duyệt.
- Server dùng giá sản phẩm tại thời điểm build, client dùng giá mới.
- Client đọc timezone hoặc cookie và thay đổi nội dung.
- Component head chạy lại và tạo metadata khác.
- Dữ liệu có giá trị mặc định khác nhau giữa server và client.

### Cách phòng tránh

- Dùng cùng dữ liệu hoặc cùng phiên bản dữ liệu cho server và client khi hydrate.
- Đưa locale, currency và trạng thái thị trường vào ngữ cảnh render rõ ràng.
- Tránh tạo canonical từ hostname tùy request không được chuẩn hóa.
- Tránh để client tự đổi URL chuẩn chỉ dựa vào trạng thái giao diện.
- Đồng bộ dữ liệu structured data với nội dung đã hydrate.
- Kiểm tra cảnh báo hydration và lỗi console.

Hydration mismatch không chỉ là vấn đề giao diện. Nếu quá trình sửa lỗi làm thay đổi head hoặc nội dung chính, tín hiệu SEO cũng có thể bị ảnh hưởng.

## 17. Bảo đảm metadata không phụ thuộc tương tác của người dùng

Thông tin quan trọng của trang không nên chỉ xuất hiện sau khi người dùng bấm mở tab, mở accordion, nhấn nút tải thêm, chọn bộ lọc, cuộn đến cuối trang hoặc đăng nhập vào phiên không dành cho nội dung công khai.

Nếu nội dung chính hoặc structured data chỉ được tạo sau tương tác, crawler có thể không nhận được đầy đủ thông tin trong lần render.

### Tab và accordion

Có thể dùng tab/accordion để tổ chức nội dung, nhưng nội dung quan trọng nên có trong DOM và có thể được truy cập mà không cần hành động đặc biệt. Structured data phải mô tả nội dung thực sự có sẵn cho người dùng, không khai báo thông tin ẩn hoặc không được cung cấp.

### Lazy loading

Lazy loading hình ảnh hoặc nội dung có thể tiết kiệm tài nguyên, nhưng cần bảo đảm tài nguyên được tải theo cơ chế crawler có thể kích hoạt. Không tạo metadata dựa trên nội dung chỉ xuất hiện sau một thao tác không thể được thực hiện trong quá trình render.

## 18. Khả năng truy cập tài nguyên JavaScript và API

Để render metadata đúng, trình duyệt và crawler cần tải được các tài nguyên cần thiết.

Kiểm tra:

- JavaScript bundle trả về 200.
- API công khai trả dữ liệu cần thiết.
- CSS hoặc script không bị robots.txt chặn ngoài ý muốn.
- CDN không chặn crawler hợp lệ.
- CORS và quyền truy cập được cấu hình đúng.
- Không yêu cầu cookie hoặc token ngắn hạn cho dữ liệu công khai.
- API không trả dữ liệu khác nhau một cách ngoài ý muốn theo user-agent.
- Không có lỗi JavaScript khiến quá trình render dừng trước khi tạo nội dung.

### Kiểm tra Network và Console

Trong Chrome DevTools:

1. Mở tab Network và bật Preserve log nếu cần.
2. Tải lại URL.
3. Lọc JS, Fetch/XHR và Doc.
4. Kiểm tra request lỗi, bị chặn hoặc timeout.
5. Xem response API có đúng dữ liệu không.
6. Mở tab Console để tìm lỗi JavaScript.
7. Kiểm tra DOM sau khi dữ liệu tải xong.

Một trang có thể hiển thị nhờ dữ liệu cache trong trình duyệt của người dùng nhưng crawler nhận lỗi API. Cần kiểm tra phiên truy cập sạch và không phụ thuộc dữ liệu đã lưu.

## 19. Kiểm tra metadata trên HTML ban đầu và DOM sau render

Quy trình kiểm tra cần so sánh cùng một URL ở nhiều trạng thái.

### Bước 1: Kiểm tra HTTP response

Xem status code, URL cuối sau redirect, title và meta ban đầu, canonical ban đầu, robots meta ban đầu, JSON-LD ban đầu và việc nội dung chính có trong HTML hay không.

Có thể dùng View Source hoặc tải response bằng HTTP client. Không lấy DOM Elements làm đại diện cho HTML ban đầu.

### Bước 2: Kiểm tra DOM sau render

Trong DevTools Elements, kiểm tra:

- Chỉ có một title phù hợp.
- Meta description không bị lặp.
- Canonical đúng URL.
- Robots không mâu thuẫn.
- Hreflang đúng phiên bản.
- Open Graph và Twitter Card đúng trang.
- JSON-LD đầy đủ và không trùng.

### Bước 3: So sánh hai trạng thái

| Thành phần | HTML ban đầu | DOM sau render | Kết quả |
|---|---|---|---|
| Title | Có/giá trị | Có/giá trị | Khớp hoặc khác |
| Description | Có/giá trị | Có/giá trị | Khớp hoặc khác |
| Canonical | URL | URL | Phải cùng ý nghĩa |
| Robots | Chỉ thị | Chỉ thị | Không được mâu thuẫn |
| Hreflang | Danh sách | Danh sách | Các phiên bản đồng bộ |
| JSON-LD | Có/không, nội dung | Có/không, nội dung | Không thiếu hoặc trùng sai |
| Nội dung chính | Có/không | Có/không | Phản ánh cùng trang |

Nếu HTML ban đầu thiếu metadata nhưng DOM sau render có đầy đủ, hãy đánh giá crawler và nền tảng cần phục vụ. Với Google, kiểm tra rendered output bằng URL Inspection; với crawler mạng xã hội hoặc công cụ khác, nên bảo đảm metadata có sẵn trong response ban đầu.

## 20. Dùng Google Search Console để kiểm tra phiên bản Google nhìn thấy

URL Inspection giúp kiểm tra URL đã biết và thực hiện live test khi cần.

### Kiểm tra trạng thái đã lập chỉ mục

Xem Google có biết URL không, lần crawl gần nhất, trạng thái lập chỉ mục, user-declared canonical, Google-selected canonical, robots và các vấn đề truy cập được báo cáo.

### Kiểm tra live URL

Live test có thể giúp xác định Google hiện có truy cập được trang hay không và xem kết quả render theo khả năng công cụ cung cấp.

Kiểm tra:

- Trang có thể được tải không?
- Có lỗi tài nguyên quan trọng không?
- Nội dung chính có được render không?
- Metadata và canonical có đúng không?
- Structured data có được phát hiện không?

Live test không phải bảo đảm trang sẽ được index hoặc hiển thị ngay. Trạng thái index đã lưu và kết quả live test có thể khác nhau do thời điểm xử lý.

### So sánh canonical

Nếu user-declared canonical và Google-selected canonical khác nhau, kiểm tra:

- Nội dung có thực sự tương đương không?
- Canonical có trỏ URL trả 200 không?
- Redirect có nhất quán không?
- Internal links và sitemap đang ưu tiên URL nào?
- URL có tham số hoặc biến thể không?
- HTML ban đầu và DOM sau render có canonical khác nhau không?

Không cố ép canonical bằng cách lặp lại yêu cầu index. Hãy sửa tín hiệu tại nguồn.

## 21. Kiểm tra structured data bằng công cụ phù hợp

Structured data cần được xác thực ở hai mức: cú pháp và khả năng đáp ứng yêu cầu của loại kết quả.

### Rich Results Test

Dùng để kiểm tra các loại structured data đủ điều kiện cho rich results mà công cụ hỗ trợ. Công cụ có thể phát hiện lỗi, cảnh báo và thông tin được đọc từ trang.

### Schema Markup Validator

Dùng để kiểm tra cấu trúc dữ liệu theo Schema.org rộng hơn. Một schema hợp lệ theo Schema.org không đồng nghĩa chắc chắn đủ điều kiện cho rich result của Google.

### URL Inspection

Dùng để kiểm tra dữ liệu mà Google phát hiện trong ngữ cảnh crawl/render URL, khi báo cáo hỗ trợ.

### Kiểm tra thủ công

- JSON-LD có parse được không?
- Có lỗi dấu phẩy, dấu ngoặc hoặc escape không?
- @context và @type đúng không?
- Các thuộc tính có đúng kiểu dữ liệu không?
- URL ảnh có thể truy cập không?
- Dữ liệu có khớp nội dung hiển thị không?
- Có thực thể trùng hoặc thông tin mâu thuẫn không?

Không nhầm cảnh báo với lỗi nghiêm trọng. Một thuộc tính tùy chọn bị thiếu có thể là cảnh báo, trong khi một trường bắt buộc sai kiểu có thể khiến loại rich result không đủ điều kiện.

## 22. Kiểm tra dữ liệu có cấu trúc theo từng loại trang

### Product

- Tên và mô tả sản phẩm.
- Ảnh sản phẩm.
- SKU và brand nếu có.
- Giá, tiền tệ và tình trạng hàng.
- URL offer và URL sản phẩm.
- Biến thể hoặc điều kiện giá nếu được mô tả.

### Article

- Headline.
- Author.
- Publisher.
- Image.
- Date published.
- Date modified.
- Main entity/page URL.

### BreadcrumbList

- Thứ tự các cấp.
- Tên từng cấp.
- URL đích.
- Quan hệ với cấu trúc điều hướng thực tế.

### Organization hoặc LocalBusiness

- Tên tổ chức/doanh nghiệp.
- URL.
- Logo hoặc hình ảnh phù hợp.
- Địa chỉ và thông tin liên hệ khi có.
- Các thuộc tính phải phản ánh dữ liệu công khai thực tế.

### VideoObject

- Tên và mô tả video.
- Thumbnail.
- Upload date.
- Duration.
- Content URL hoặc embed URL phù hợp.
- Trang chứa video.

Không đưa loại schema chỉ vì template có thể sinh ra nó. Chọn schema phản ánh thực thể và nội dung thực tế.

## 23. Quản lý metadata khi nội dung thay đổi thường xuyên

Một số nội dung thay đổi theo giá, tồn kho, lịch sự kiện hoặc dữ liệu thời gian thực.

### Sản phẩm

Khi giá hoặc tồn kho thay đổi:

- HTML hiển thị cần được cập nhật.
- JSON-LD Offer cần dùng cùng nguồn dữ liệu.
- Meta description hoặc title chỉ thay đổi nếu thực sự cần.
- Cache SSR/CDN phải được invalidation hoặc revalidation đúng.
- Trang không được tiếp tục hiển thị trạng thái cũ trong HTML ban đầu quá lâu.

### Bài viết

Khi cập nhật:

- Giữ datePublished là ngày xuất bản lần đầu.
- Chỉ cập nhật dateModified khi có thay đổi đáng kể.
- Đồng bộ headline, description, tác giả và hình ảnh.
- Tránh thay ngày chỉ vì build lại.

### Sự kiện

Khi sự kiện đổi ngày hoặc địa điểm:

- Cập nhật nội dung hiển thị.
- Cập nhật Event structured data.
- Kiểm tra startDate, endDate, location và event status.
- Không để schema cũ tồn tại sau khi sự kiện kết thúc hoặc bị hủy.

## 24. Cache và CDN có thể làm metadata không nhất quán

Metadata có thể đúng trên máy chủ ứng dụng nhưng cũ ở CDN hoặc cache.

### Dấu hiệu

- Người dùng đăng nhập thấy giá mới nhưng khách truy cập ẩn danh thấy giá cũ.
- View Source khác với nội dung sau khi client gọi API.
- Một số khu vực nhận canonical cũ.
- JSON-LD trên bản cache không khớp nội dung.
- Sau deploy, một số URL vẫn dùng HTML cũ.

### Cách kiểm tra

- So sánh response ở nhiều thời điểm và vùng mạng.
- Kiểm tra cache headers, Age và các header CDN liên quan.
- Kiểm tra cache key có bao gồm các biến ảnh hưởng đến nội dung không.
- Kiểm tra quy trình purge/invalidation.
- Xác nhận HTML ban đầu sau khi cache được làm mới.

Không cache metadata của một sản phẩm cho URL sản phẩm khác. Không để cache theo ngôn ngữ hoặc thị trường bị trộn giữa các phiên bản.

## 25. Kiểm thử tự động metadata và structured data

Có thể xây dựng kiểm tra tự động cho các route quan trọng để phát hiện lỗi trước khi deploy.

### Kiểm tra HTML ban đầu

- [ ] HTTP status đúng.
- [ ] Có một title hợp lệ.
- [ ] Có meta description nếu trang cần.
- [ ] Có đúng một canonical.
- [ ] Robots meta đúng với mục tiêu index.
- [ ] Có hreflang nếu trang thuộc cụm đa ngôn ngữ.
- [ ] Có JSON-LD hợp lệ khi trang cần structured data.
- [ ] Nội dung chính có thể được khám phá.

### Kiểm tra DOM sau render

- [ ] Title khớp route hiện tại.
- [ ] Canonical không đổi sang URL sai.
- [ ] Không có canonical trùng.
- [ ] JSON-LD không còn dữ liệu từ route trước.
- [ ] Structured data phản ánh nội dung hiển thị.
- [ ] Metadata được cập nhật sau điều hướng SPA.

### Kiểm tra chuyển route

- [ ] Mở URL trực tiếp.
- [ ] Điều hướng từ trang khác.
- [ ] Back/Forward.
- [ ] Tải lại route con.
- [ ] Chuyển nhanh giữa hai route.
- [ ] API chậm hoặc lỗi.
- [ ] Locale hoặc currency thay đổi.

### Kiểm tra môi trường

- [ ] Desktop và mobile.
- [ ] Người dùng ẩn danh.
- [ ] Không có cookie/session cũ.
- [ ] HTML từ CDN sau deploy.
- [ ] Google URL Inspection trên mẫu URL quan trọng.

Không chỉ kiểm tra trang chủ. Hãy chọn route đại diện cho từng template: sản phẩm, danh mục, bài viết, địa điểm, trang đa ngôn ngữ và trang có dữ liệu động.

## 26. Ma trận chẩn đoán lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| View Source thiếu title nhưng DOM có | CSR tạo title sau khi JavaScript chạy | Cân nhắc SSR/SSG cho metadata quan trọng; kiểm tra rendered output |
| Title vẫn là trang trước sau SPA navigation | Router không cập nhật head | Đồng bộ title theo route và dọn metadata cũ |
| Hai canonical trong DOM | Server và client cùng thêm thẻ | Dùng một nguồn quản lý head, key ổn định và loại bản sao |
| Canonical ban đầu khác canonical sau render | Logic client ghi đè hoặc route chưa đồng bộ | Tạo canonical từ dữ liệu URL chuẩn ở một nguồn |
| Google chọn canonical khác | Tín hiệu nội bộ không nhất quán hoặc nội dung tương đương ở URL khác | Kiểm tra redirect, links, sitemap, content và canonical |
| JSON-LD có giá cũ | API hoặc cache không đồng bộ | Dùng cùng nguồn dữ liệu và kiểm soát cache |
| JSON-LD xuất hiện hai lần | SSR và client cùng chèn script | Dedupe theo thực thể và route |
| Schema mô tả nội dung không hiển thị | Dữ liệu ẩn, placeholder hoặc route cũ | Chỉ khai báo dữ liệu đúng với trang thực tế |
| Hreflang của route trước còn sót | Head manager không dọn alternate links | Tạo danh sách hreflang theo route và thay thế đầy đủ |
| Meta robots noindex trong HTML đầu | Template mặc định hoặc cache cũ | Sửa nguồn HTML; không chờ JS xóa noindex |
| Google không render nội dung | JS/API lỗi hoặc tài nguyên bị chặn | Kiểm tra Network, Console, robots và quyền truy cập |
| Social share thiếu ảnh/tiêu đề | Open Graph chỉ được tạo sau JS | Xuất social metadata trong HTML ban đầu |
| Giá hiển thị và Offer schema khác nhau | Hai nguồn dữ liệu hoặc cache khác nhau | Dùng chung dữ liệu giá và thời điểm cập nhật |
| URL con hoạt động khi điều hướng nhưng lỗi khi tải trực tiếp | Server không xử lý deep link | Cấu hình fallback/SSR cho route và trả status đúng |

## 27. Quy trình xử lý một lỗi metadata sau render

1. **Chọn URL mẫu:** xác định route và template đang có vấn đề.
2. **Ghi nhận kỳ vọng:** title, description, canonical, robots, hreflang và schema đúng phải là gì.
3. **Kiểm tra response:** lưu HTML ban đầu và status code.
4. **Kiểm tra DOM:** xem metadata sau JavaScript và hydration.
5. **So sánh dữ liệu:** xác định thẻ nào thiếu, trùng hoặc khác.
6. **Kiểm tra nguồn dữ liệu:** CMS, API, cache, route state và logic head manager.
7. **Kiểm tra tài nguyên:** Network, Console, robots và CDN.
8. **Sửa tại nguồn:** thống nhất dữ liệu và thời điểm tạo metadata.
9. **Kiểm tra route khác:** bảo đảm sửa template không làm sai trang cùng loại hoặc route khác.
10. **Kiểm tra Google:** dùng URL Inspection/live test và công cụ structured data khi phù hợp.
11. **Triển khai:** deploy, purge cache nếu cần và xác minh HTML mới.
12. **Theo dõi:** kiểm tra crawl, canonical được chọn, structured data và kết quả tìm kiếm.

## 28. Ví dụ thực hành: canonical bị thay sai sau hydration

Tình huống giả định:

- URL truy cập là /san-pham/model-a/.
- HTML ban đầu có canonical đúng đến Model A.
- Sau hydration, component dùng biến global currentCanonical đã lưu từ route trước và đổi canonical sang Model B.
- Nội dung hiển thị vẫn là Model A.

### Phân tích

Đây là lỗi đồng bộ route và metadata. Canonical sau render không phản ánh nội dung hoặc URL đang hiển thị.

### Hướng xử lý

1. Xác định canonical từ dữ liệu route hiện tại.
2. Không dùng biến global có thể giữ giá trị từ route trước.
3. Bảo đảm server và client nhận cùng canonical.
4. Khi route thay đổi, cập nhật canonical và xóa canonical cũ.
5. Kiểm tra HTML ban đầu, DOM sau render và URL Inspection.

### Tiêu chí hoàn tất

- HTML ban đầu và DOM đều trỏ đến URL Model A.
- Chỉ có một canonical.
- Model B không còn được tham chiếu từ trang A.
- Chuyển route giữa A và B không làm lẫn canonical.

## 29. Ví dụ thực hành: Product schema chứa giá cũ sau khi API cập nhật

Tình huống giả định:

- Giá hiển thị trên trang đã đổi thành 5.900.000 VND.
- HTML ban đầu được render từ cache với giá 5.500.000 VND.
- JSON-LD được tạo từ API client và vẫn chứa giá 5.500.000 VND.

### Phân tích

Có hai nguồn giá khác nhau: cache HTML và API. Việc chỉ sửa JSON-LD không giải quyết được sự không nhất quán giữa nội dung người dùng và dữ liệu structured data.

### Hướng xử lý

1. Chọn một nguồn dữ liệu giá có thẩm quyền.
2. Đồng bộ cache và API theo cùng phiên bản dữ liệu.
3. Render giá và Offer schema từ cùng dữ liệu.
4. Kiểm tra tiền tệ, tình trạng hàng và điều kiện ưu đãi.
5. Xác minh HTML ban đầu, DOM sau render và Rich Results Test.

### Tiêu chí hoàn tất

- Giá trong HTML, giao diện và JSON-LD đều là giá hiện hành.
- Không còn JSON-LD cũ sau hydration.
- Cache được làm mới đúng.
- Không khai báo giá hoặc tình trạng hàng không còn áp dụng.

## 30. Ví dụ thực hành: Open Graph đúng sau render nhưng sai khi chia sẻ

Tình huống giả định: trang bài viết dùng CSR. Khi mở trên trình duyệt, JavaScript cập nhật og:title và og:image. Tuy nhiên, khi chia sẻ URL qua một ứng dụng nhắn tin, ảnh và tiêu đề không xuất hiện.

### Phân tích

Crawler chia sẻ có thể chỉ đọc HTML ban đầu và không chạy JavaScript. Metadata được thêm sau render không có mặt trong response đầu tiên.

### Hướng xử lý

- Xuất Open Graph title, description, image và URL trong HTML ban đầu.
- Dùng ảnh có thể truy cập công khai.
- Bảo đảm og:url khớp URL chuẩn.
- Kiểm tra response sau deploy và công cụ preview của nền tảng chia sẻ.
- Giữ metadata client đồng bộ nếu SPA có cập nhật route.

## 31. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra DOM sau render | Bỏ sót HTML ban đầu thiếu hoặc sai metadata | So sánh source và rendered DOM |
| Dùng một title cho mọi route SPA | Trang con mang tiêu đề sai | Tạo title theo route và nội dung |
| Để canonical của route trước còn lại | Google nhận URL chuẩn sai | Quản lý head theo route và dọn thẻ cũ |
| Xuất hai canonical từ SSR và client | Tín hiệu canonical mâu thuẫn | Dùng một nguồn quản lý canonical |
| Đặt noindex mặc định rồi xóa bằng JavaScript | Google có thể bỏ qua render do noindex ban đầu | Quyết định robots ở bước tạo HTML |
| Chỉ thêm Open Graph sau khi JavaScript chạy | Crawler chia sẻ có thể không đọc được | Xuất social metadata trong HTML ban đầu |
| Tạo JSON-LD từ placeholder | Dữ liệu có cấu trúc sai | Chỉ phát schema khi có dữ liệu hợp lệ |
| Giá và availability trong schema khác giao diện | Dữ liệu sản phẩm thiếu tin cậy | Dùng chung nguồn dữ liệu |
| SSR và hydration tạo JSON-LD trùng | Có nhiều thực thể hoặc giá trị mâu thuẫn | Dedupe và quản lý vòng đời script |
| Không dọn schema khi đổi route | Trang mới chứa dữ liệu trang cũ | Gắn schema với route và dọn khi chuyển |
| Dùng canonical để thay redirect | URL cũ vẫn tồn tại và tiếp tục được truy cập | Dùng 301 khi URL đã được thay thế vĩnh viễn |
| Canonical mọi trang đa ngôn ngữ về một ngôn ngữ | Các phiên bản thị trường có thể bị gộp sai | Canonical phù hợp từng phiên bản và hreflang tương hỗ |
| Dùng dữ liệu API khác nhau cho HTML và JSON-LD | Metadata không khớp nội dung | Dùng cùng snapshot hoặc nguồn dữ liệu |
| Chỉ kiểm tra trang chủ | Bỏ sót lỗi ở template sản phẩm, bài viết hoặc route con | Kiểm tra mẫu từng loại trang |
| Không kiểm tra cache/CDN | Một số crawler nhận HTML cũ | Kiểm tra response và quy trình invalidation |

## 32. Checklist bảo đảm nhất quán sau render

### HTML ban đầu

- [ ] URL trả về status code đúng.
- [ ] Title phản ánh đúng trang.
- [ ] Meta description phù hợp nội dung.
- [ ] Canonical đúng URL chuẩn và chỉ có một.
- [ ] Robots meta đúng mục tiêu index.
- [ ] Hreflang đầy đủ nếu có phiên bản ngôn ngữ.
- [ ] Open Graph và Twitter Card có sẵn nếu cần chia sẻ.
- [ ] Structured data ban đầu hợp lệ nếu trang cần.
- [ ] Nội dung chính có thể được khám phá.

### DOM sau render và hydration

- [ ] Title không bị ghi đè sai.
- [ ] Description khớp nội dung.
- [ ] Canonical không thay đổi ngoài dự kiến.
- [ ] Không có nhiều canonical.
- [ ] Robots không mâu thuẫn.
- [ ] Hreflang phản ánh đúng route.
- [ ] JSON-LD không trùng và không còn dữ liệu cũ.
- [ ] Giá, trạng thái hàng, tác giả và ngày khớp nội dung.
- [ ] Route SPA cập nhật và dọn metadata đúng.

### Dữ liệu và tài nguyên

- [ ] API trả dữ liệu đúng và có thể truy cập.
- [ ] Không phát metadata từ placeholder.
- [ ] Race condition được kiểm soát.
- [ ] CDN/cache không phân phối HTML cũ.
- [ ] JavaScript và tài nguyên cần thiết không bị chặn.
- [ ] Trang hoạt động với phiên truy cập sạch.

### Xác minh công cụ tìm kiếm

- [ ] Đã kiểm tra URL Inspection cho URL quan trọng.
- [ ] Đã so sánh user-declared và Google-selected canonical khi có.
- [ ] Đã kiểm tra rendered output.
- [ ] Đã xác thực structured data bằng công cụ phù hợp.
- [ ] Đã kiểm tra các template và route đại diện.
- [ ] Đã theo dõi sau deploy và sau khi Google crawl lại.

## 33. Quy trình triển khai trong dự án web

Để tránh lỗi quay lại ở các lần phát triển sau, cần đưa metadata vào quy trình phát triển ứng dụng.

### Trách nhiệm nội dung

- Cung cấp title, description, nội dung, tác giả, ngày và dữ liệu sản phẩm chính xác.
- Xác định trang nào cần index.
- Xác định URL chuẩn và các phiên bản ngôn ngữ.
- Xác nhận structured data phản ánh nội dung được xuất bản.

### Trách nhiệm phát triển

- Xây dựng metadata từ dữ liệu route chuẩn.
- Xuất metadata quan trọng trong HTML ban đầu khi có thể.
- Quản lý vòng đời head khi chuyển route.
- Tránh trùng canonical và JSON-LD.
- Đồng bộ server/client và cache.
- Bảo đảm deep link và API hoạt động.

### Trách nhiệm SEO kỹ thuật

- Xác định quy tắc canonical, robots và hreflang.
- Kiểm tra URL mẫu ở từng template.
- Đối chiếu HTML ban đầu và DOM sau render.
- Kiểm tra Search Console và structured data.
- Theo dõi tác động sau deploy.

### Điều kiện trước khi phát hành

- Có test cho title, canonical và robots ở các route chính.
- Có test phát hiện canonical trùng.
- Có test parse JSON-LD.
- Có test dữ liệu schema khớp dữ liệu hiển thị quan trọng.
- Có test SPA navigation và deep link.
- Có quy trình purge/revalidate cache.
- Có danh sách URL mẫu để kiểm tra sau deploy.

## 34. Kết luận

Bảo đảm metadata, canonical và structured data nhất quán sau render đòi hỏi website quản lý đúng cả HTML ban đầu lẫn DOM sau JavaScript và hydration. Hãy dùng một nguồn dữ liệu chuẩn theo route để tạo title, description, canonical, hreflang và JSON-LD; ưu tiên xuất các tín hiệu quan trọng trong HTML ban đầu; kiểm soát metadata khi SPA chuyển route; và bảo đảm structured data khớp nội dung người dùng nhìn thấy. Khi kiểm tra, cần so sánh source, DOM, URL Inspection và công cụ xác thực schema, đồng thời kiểm tra API, cache, CDN và các trạng thái lỗi. Một trang render đẹp chưa đủ: URL chuẩn, chỉ thị index và dữ liệu có cấu trúc phải mô tả cùng một trang một cách chính xác ở mọi giai đoạn cần thiết.
