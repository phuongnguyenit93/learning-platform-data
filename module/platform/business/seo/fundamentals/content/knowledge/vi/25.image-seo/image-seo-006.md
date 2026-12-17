# Quản lý CDN ảnh, URL biến thể và thay đổi đường dẫn

CDN ảnh giúp phân phối hình ảnh từ máy chủ gần người dùng, giảm tải origin và tạo các phiên bản phù hợp với kích thước màn hình. Hệ thống có thể thay đổi kích thước, crop, chất lượng, định dạng hoặc đường dẫn của ảnh theo từng trang. Những khả năng này cải thiện hiệu năng, nhưng cũng tạo thêm URL và lớp cache cần quản lý.

Nếu URL ảnh thay đổi mà website không cập nhật đầy đủ, trình duyệt hoặc crawler có thể gặp ảnh lỗi, redirect chain, URL cũ, phiên bản cache lỗi thời hoặc biến thể không thể truy cập. Một số hệ thống còn tạo URL có chữ ký hết hạn, chặn hotlink hoặc phân phối ảnh khác nhau theo user-agent mà không cấu hình cache phù hợp. Kết quả là ảnh quan trọng có thể không được Google Images khám phá, người dùng thấy ảnh thiếu hoặc trang mất lợi ích hiệu năng.

Quản lý CDN ảnh cho SEO cần bảo đảm mỗi ảnh có nguồn gốc rõ, URL ổn định, biến thể có quy tắc, response HTTP đúng, cache nhất quán và crawler có thể truy cập. Khi thay đổi đường dẫn, phải cập nhật tất cả nơi tham chiếu, duy trì redirect phù hợp và theo dõi quá trình chuyển đổi.

Sau bài học, bạn có thể:

- Hiểu vai trò của CDN ảnh và luồng phân phối từ origin tới edge.
- Phân biệt ảnh gốc, rendition và URL biến thể.
- Thiết kế quy tắc URL cho kích thước, crop, chất lượng và định dạng.
- Quản lý cache key, TTL, purge và versioning.
- Kiểm tra responsive images với srcset, sizes và picture.
- Xác minh crawler có thể tải ảnh từ CDN và đọc đúng response.
- Lập kế hoạch đổi hostname, thư mục hoặc quy tắc URL ảnh.
- Tạo redirect map, cập nhật tham chiếu và xử lý URL cũ.
- Theo dõi crawl, image indexing, lỗi tài nguyên và hiệu năng sau migration.

## 1. CDN ảnh là gì?

Content Delivery Network (CDN) là mạng lưới máy chủ phân phối nội dung ở nhiều vị trí. Khi người dùng yêu cầu một ảnh, request có thể được xử lý tại edge server gần người dùng thay vì luôn đi tới origin server.

CDN ảnh thường có thêm chức năng xử lý hình ảnh:

- Thay đổi chiều rộng và chiều cao.
- Crop theo tỷ lệ hoặc vùng tập trung.
- Nén và điều chỉnh chất lượng.
- Chuyển đổi định dạng như JPEG, PNG, WebP hoặc AVIF.
- Tạo thumbnail và phiên bản responsive.
- Tối ưu theo device pixel ratio (DPR).
- Lưu cache phiên bản đã xử lý.

### Luồng phân phối cơ bản

~~~mermaid
flowchart LR
    A[Asset gốc] --> B[Origin storage]
    B --> C[Image transformation]
    C --> D[CDN edge cache]
    D --> E[Trình duyệt người dùng]
    D --> F[Googlebot-Image]
    C --> G[Các rendition khác]
    G --> D
~~~

Ảnh gốc thường được lưu ở object storage hoặc máy chủ ứng dụng. CDN nhận URL yêu cầu, áp dụng quy tắc biến đổi, lấy ảnh từ origin nếu cần và lưu kết quả ở edge cache. Những request tiếp theo có thể nhận phiên bản đã cache.

### CDN không tự bảo đảm SEO

CDN có thể cải thiện thời gian tải và độ sẵn sàng, nhưng ảnh vẫn cần:

- Được nhúng trong nội dung phù hợp.
- Có URL truy cập được.
- Không bị chặn bởi robots hoặc cơ chế bảo vệ.
- Trả đúng định dạng và nội dung.
- Có ngữ cảnh, alt text và metadata phù hợp.
- Được liên kết từ trang có thể crawl.

Một ảnh tải rất nhanh nhưng URL trả 403 cho crawler vẫn không đáp ứng mục tiêu khám phá. Một CDN có cache hit cao nhưng trả ảnh cũ sau khi thay file cũng có thể làm sai nội dung trang.

## 2. Phân biệt ảnh gốc, rendition và URL biến thể

Quản lý ảnh cần một mô hình rõ ràng giữa tài sản nguồn và các phiên bản được phân phối.

### Ảnh gốc (source/original asset)

Ảnh gốc là tệp nguồn được lưu làm bản tham chiếu. Tệp có thể là ảnh độ phân giải cao, bản xuất từ máy ảnh hoặc ảnh được nhận từ nhà cung cấp.

Ảnh gốc nên có:

- Asset ID ổn định.
- Tên tệp và định dạng nguồn.
- Kích thước pixel và dung lượng.
- Thông tin creator, credit và license nếu có.
- Ngày nhận, ngày cập nhật và nguồn.
- Hồ sơ chỉnh sửa hoặc chuyển đổi.

### Rendition

Rendition là phiên bản được tạo từ ảnh gốc theo mục đích sử dụng cụ thể. Ví dụ:

- Thumbnail 160 × 160.
- Ảnh danh sách 480 × 360.
- Ảnh chi tiết 960 × 720.
- Ảnh hero 1600 × 900.
- Bản WebP hoặc AVIF của cùng ảnh.

Rendition có thể khác kích thước, crop, định dạng và chất lượng nhưng cần giữ đúng nội dung, nguồn và quyền sử dụng của ảnh gốc.

### URL biến thể

URL biến thể là URL biểu diễn một rendition hoặc một yêu cầu xử lý. Ví dụ:

~~~text
https://img.example.com/products/chair-a.jpg?w=480&h=360&fit=crop
https://img.example.com/products/chair-a.jpg?w=960&format=webp
https://img.example.com/resize/640x480/products/chair-a.jpg
~~~

Các tham số trong ví dụ chỉ minh họa. Mỗi CDN có cú pháp và quy tắc cache riêng.

### Bảng quản lý rendition

| Asset ID | Vai trò | Kích thước | Định dạng | Dùng ở đâu |
|---|---|---:|---|---|
| IMG-001 | Thumbnail | 160 × 160 | WebP | Kết quả tìm kiếm nội bộ |
| IMG-001 | Listing | 480 × 360 | WebP | Trang danh mục |
| IMG-001 | Detail | 960 × 720 | AVIF/WebP | Trang sản phẩm |
| IMG-001 | Original | 2400 × 1800 | JPEG | Kho nguồn |

Không cần tạo hàng trăm kích thước cho mọi ảnh. Chọn tập rendition dựa trên các breakpoint, layout và nhu cầu thực tế để tránh cache phân mảnh và chi phí lưu trữ.

## 3. Thiết kế URL CDN ảnh ổn định

URL ảnh cần đủ ổn định để được tham chiếu trong HTML, sitemap, structured data và các trang khác. Cấu trúc URL nên phản ánh một tài nguyên hoặc một biến thể có thể tái tạo.

### Mô hình URL theo đường dẫn

~~~text
https://cdn.example.com/images/products/chair-a-960.webp
~~~

Ưu điểm:

- Dễ đọc và dễ kiểm tra.
- Có thể version hóa bằng tên tệp.
- Cache key thường rõ ràng.
- Có thể dùng URL riêng cho từng rendition.

Hạn chế:

- Có thể tạo nhiều tệp vật lý.
- Cần quản lý quy trình tạo và xóa biến thể.

### Mô hình URL theo tham số

~~~text
https://cdn.example.com/products/chair-a.jpg?width=960&quality=80&format=webp
~~~

Ưu điểm:

- Có thể tạo rendition theo yêu cầu.
- Giảm nhu cầu lưu sẵn mọi kích thước.
- Dễ thử nhiều thông số biến đổi.

Hạn chế:

- Cần cache key tính đúng các tham số ảnh hưởng nội dung.
- Có thể sinh rất nhiều URL gần giống nhau.
- Tham số có thể bị chuẩn hóa hoặc loại bỏ sai bởi CDN/proxy.
- URL không được kiểm soát có thể tạo tải xử lý ảnh lớn.

### Mô hình URL kết hợp

Một số CDN dùng đường dẫn để xác định phép biến đổi và phần cuối để chỉ ảnh gốc. Ví dụ:

~~~text
https://cdn.example.com/cdn-cgi/image/width=960,quality=80,format=auto/products/chair-a.jpg
~~~

Mô hình cụ thể phụ thuộc nhà cung cấp. Nhóm SEO cần hiểu cách URL được tạo, cache, purge và redirect thay vì chỉ lưu một mẫu URL.

### Nguyên tắc thiết kế

- URL cần xác định được ảnh nguồn.
- Các tham số có ảnh hưởng tới nội dung phải được quản lý.
- Không để tham số tracking tạo rendition mới không cần thiết.
- Tránh tạo biến thể chỉ khác thứ tự tham số nếu hệ thống có thể chuẩn hóa.
- Không dùng URL tạm thời hết hạn trong nội dung công khai.
- Duy trì một URL đại diện ổn định cho ảnh quan trọng.
- Có quy tắc versioning khi nội dung ảnh thực sự thay đổi.

## 4. Quản lý URL biến thể và tham số chuyển đổi

Mỗi tham số ảnh cần có định nghĩa rõ ràng. Một số tham số có thể thay đổi nội dung ảnh; một số khác chỉ phục vụ đo lường.

| Tham số | Ảnh hưởng | Ví dụ |
|---|---|---|
| width | Kích thước đầu ra | width=640 |
| height | Kích thước đầu ra | height=480 |
| fit | Cách co/crop ảnh | fit=cover |
| crop | Vùng hoặc cách cắt | crop=faces |
| quality | Mức nén | quality=80 |
| format | Định dạng đầu ra | format=webp |
| dpr | Mật độ pixel | dpr=2 |
| background | Màu nền khi xử lý alpha | background=white |
| token/signature | Quyền hoặc thời hạn truy cập | token=... |
| utm/tracking | Đo lường, không nên thay đổi ảnh | utm_source=... |

### Chuẩn hóa tham số

Nếu hai URL có cùng ý nghĩa nhưng khác thứ tự tham số, CDN nên có quy tắc chuẩn hóa để tránh cache duplicate:

~~~text
?width=640&quality=80&format=webp
?format=webp&quality=80&width=640
~~~

Nếu CDN coi hai URL là hai cache key khác nhau, chúng có thể tạo hai bản cache cho cùng rendition. Điều này làm giảm cache hit và tăng số URL.

### Không loại bỏ tham số làm thay đổi ảnh

Nếu width, crop hoặc format ảnh hưởng nội dung đầu ra, không được loại bỏ khỏi cache key trừ khi hệ thống có cơ chế khác để phân biệt rendition. Nếu cache key bỏ qua width, request 320 px có thể nhận ảnh 1600 px hoặc ngược lại.

### Loại bỏ tham số không liên quan

Tracking parameters không nên tạo một bản ảnh mới nếu chúng không làm thay đổi nội dung. Có thể chuẩn hóa hoặc loại khỏi cache key theo cấu hình CDN, nhưng phải xác minh URL vẫn trả ảnh đúng.

### Kiểm soát số lượng biến thể

Không cho phép người dùng tạo vô hạn kích thước tùy ý nếu CDN phải xử lý và cache từng kích thước. Nên:

- Định nghĩa các breakpoint và kích thước cho phép.
- Giới hạn khoảng width/height.
- Giới hạn kiểu crop.
- Chuẩn hóa quality và format.
- Chặn request transformation bất thường.
- Theo dõi số lượng rendition và cache hit.

## 5. Responsive images và URL biến thể

Responsive images cho phép trình duyệt chọn ảnh phù hợp với viewport và mật độ màn hình.

### srcset và sizes

Ví dụ:

~~~html
<img
  src="https://cdn.example.com/images/chair-960.jpg"
  srcset="
    https://cdn.example.com/images/chair-480.webp 480w,
    https://cdn.example.com/images/chair-960.webp 960w,
    https://cdn.example.com/images/chair-1440.webp 1440w"
  sizes="(max-width: 600px) 100vw, 50vw"
  width="960"
  height="720"
  alt="Ghế gỗ tựa lưng đặt cạnh bàn làm việc"
>
~~~

Trình duyệt chọn một nguồn phù hợp dựa trên kích thước hiển thị, mật độ pixel và các điều kiện liên quan. Thuộc tính src vẫn cung cấp ảnh fallback.

### picture và format fallback

~~~html
<picture>
  <source
    type="image/avif"
    srcset="
      https://cdn.example.com/images/chair-640.avif 640w,
      https://cdn.example.com/images/chair-1280.avif 1280w"
    sizes="100vw"
  >
  <source
    type="image/webp"
    srcset="
      https://cdn.example.com/images/chair-640.webp 640w,
      https://cdn.example.com/images/chair-1280.webp 1280w"
    sizes="100vw"
  >
  <img
    src="https://cdn.example.com/images/chair-960.jpg"
    width="960"
    height="720"
    alt="Ghế gỗ tựa lưng đặt cạnh bàn làm việc"
  >
</picture>
~~~

Trình duyệt chọn nguồn phù hợp và dùng img làm fallback. Cần kiểm tra tất cả URL trong srcset/source đều hoạt động, trả đúng MIME type và không bị chặn.

### Google và khả năng khám phá ảnh

Google có thể xử lý nhiều cách triển khai ảnh responsive, nhưng cần bảo đảm ảnh quan trọng được biểu diễn bằng phần tử img có nguồn có thể truy cập. Không chỉ đặt ảnh nền bằng CSS nếu mục tiêu là để Google Images khám phá ảnh đó.

### Không tạo quá nhiều biến thể trong HTML

Chỉ cung cấp các kích thước thực sự cần cho layout. Danh sách srcset quá lớn làm HTML phức tạp và tăng công quản lý. Hãy dùng một tập kích thước hợp lý, có kiểm thử trên thiết bị thật.

## 6. Chọn định dạng ảnh và thương lượng nội dung

CDN có thể chuyển ảnh sang WebP hoặc AVIF để giảm dung lượng, đồng thời giữ fallback cho trình duyệt không hỗ trợ.

### Các định dạng thường gặp

| Định dạng | Điểm mạnh | Lưu ý |
|---|---|---|
| JPEG | Phù hợp ảnh chụp, hỗ trợ rộng | Không có transparency |
| PNG | Phù hợp đồ họa cần alpha hoặc chi tiết sắc nét | File có thể lớn |
| WebP | Nén tốt, hỗ trợ ảnh tĩnh và animation | Cần kiểm tra pipeline và metadata |
| AVIF | Có thể đạt hiệu quả nén cao | Cần kiểm tra hỗ trợ, thời gian encode và fallback |
| SVG | Phù hợp logo/icon dạng vector | Cần kiểm soát nội dung và tài nguyên bên trong |

### Format negotiation

Một số CDN chọn định dạng dựa trên header Accept của trình duyệt và dùng cùng một URL. Khi đó, cùng URL có thể trả WebP cho trình duyệt này và JPEG cho trình duyệt khác.

Ví dụ response:

~~~http
Content-Type: image/webp
Vary: Accept
Cache-Control: public, max-age=31536000, immutable
~~~

Nếu nội dung response phụ thuộc Accept, cache phải phân biệt biến thể tương ứng hoặc xử lý theo cơ chế của CDN. Nếu không, một trình duyệt có thể nhận định dạng mà nó không hỗ trợ.

### Kiểm tra format negotiation

- Request với Accept khác nhau có trả định dạng đúng không?
- Content-Type có khớp bytes thực tế không?
- Vary: Accept hoặc cache key tương ứng có được cấu hình không?
- CDN có chuẩn hóa Accept thành các nhóm hỗ trợ hay không?
- Fallback có hoạt động nếu định dạng hiện đại không được hỗ trợ không?
- Metadata quyền và màu sắc có được giữ đúng sau chuyển đổi không?

Không chỉ kiểm tra đuôi URL. Tệp có đuôi .jpg nhưng response thực tế là WebP có thể gây nhầm lẫn cho hệ thống tải và xử lý.

## 7. Cache CDN ảnh: cache key, TTL và invalidation

Cache lưu ảnh đã phân phối để request sau không phải xử lý lại từ origin. Với ảnh biến thể, cache cần nhận diện đúng rendition.

### Cache key

Cache key có thể được tạo từ:

- Hostname.
- Path.
- Query parameters được chọn.
- Header như Accept nếu ảnh phụ thuộc định dạng.
- Các yếu tố khác do CDN hỗ trợ.

Ví dụ hai request:

~~~text
/chair.jpg?width=480&format=webp
/chair.jpg?width=960&format=webp
~~~

Phải tạo hai cache entry khác nhau vì kích thước đầu ra khác nhau.

### TTL

TTL xác định thời gian response được xem là còn mới trong cache. Ảnh tĩnh có URL versioned có thể dùng TTL dài. Ảnh được ghi đè tại cùng URL cần TTL ngắn hơn hoặc có quy trình purge/revalidation rõ.

Ví dụ:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Chỉ nên dùng chính sách dài hạn như ví dụ khi URL thay đổi theo phiên bản nội dung và file không bị ghi đè dưới cùng URL.

### Invalidation và purge

Khi ảnh thay đổi, có thể:

- Purge cache theo URL.
- Purge theo tag hoặc asset ID nếu CDN hỗ trợ.
- Tăng version trong tên file.
- Thay đổi URL rendition.
- Dùng revalidation theo ETag hoặc Last-Modified.

Purge cần bao phủ các lớp cache liên quan. Xóa ở origin không có nghĩa ảnh đã được xóa khỏi mọi edge.

### ETag và Last-Modified

ETag là định danh phiên bản representation. Last-Modified thể hiện thời điểm tài nguyên được sửa. Trình duyệt hoặc CDN có thể gửi conditional request để xác minh nội dung còn mới hay không.

Không dùng Last-Modified giả hoặc ETag không đổi khi bytes ảnh đã thay. Metadata cache cần phản ánh đúng nội dung được phân phối.

### Cache riêng cho từng rendition

Một asset có thể có nhiều rendition. Khi cập nhật ảnh gốc, cần biết rendition nào được tái tạo và cache nào cần purge. Có thể dùng asset ID để lập bản đồ từ ảnh gốc tới các URL biến thể.

## 8. Versioning: thay ảnh mà không phục vụ nội dung cũ

Versioning giúp thay đổi nội dung ảnh mà vẫn kiểm soát cache.

### Version trong tên file

~~~text
/images/chair-a.v1.jpg
/images/chair-a.v2.jpg
~~~

Hoặc dùng content hash:

~~~text
/images/chair-a.8f3a21.webp
~~~

Khi bytes thay đổi, URL mới được tạo. Cache dài hạn có thể tiếp tục giữ phiên bản cũ mà không ảnh hưởng request mới nếu trang đã trỏ tới URL mới.

### Version trong query

~~~text
/images/chair-a.jpg?v=2
~~~

Cách này chỉ hiệu quả nếu CDN giữ tham số version trong cache key. Nếu cấu hình bỏ query parameters, v=2 có thể vẫn nhận ảnh cũ.

### Không ghi đè URL bất biến

Nếu response có immutable và TTL dài nhưng nội dung file bị thay dưới cùng URL, cache có thể tiếp tục trả ảnh cũ trong thời gian dài. Chọn một trong hai:

- URL có version và nội dung bất biến.
- URL ổn định nhưng TTL/invalidation được quản lý chủ động.

Không kết hợp URL bất biến với việc ghi đè file mà không có purge.

## 9. Thay đổi hostname hoặc đường dẫn CDN

Migration CDN có thể thay đổi hostname, thư mục, quy tắc biến thể, định dạng hoặc nhà cung cấp.

Ví dụ:

~~~text
Trước:
https://old-cdn.example.com/assets/products/chair-a.jpg

Sau:
https://images.example.com/products/chair-a/chair-a-960.webp
~~~

Thay đổi có thể ảnh hưởng tới:

- HTML img/src và srcset.
- CSS background-image.
- Structured data image.
- Open Graph và social metadata.
- Image sitemap.
- Nội dung bài viết hoặc dữ liệu CMS lưu URL cũ.
- Cache, redirect và log.
- Quyền truy cập và hotlink protection.

### Kiểm kê mọi nơi tham chiếu

Trước khi đổi URL, tìm các nguồn:

- CMS và database.
- Template frontend.
- API trả về image URL.
- CSS và stylesheet đã build.
- JSON-LD.
- Open Graph/Twitter metadata.
- Image sitemap.
- Email hoặc trang đích nếu còn sử dụng.
- Tài liệu và landing page có ảnh nhúng.

Không chỉ thay URL trong HTML trang chủ. Ảnh có thể được tham chiếu từ hàng nghìn trang và nhiều hệ thống khác nhau.

### Lập redirect map

| URL cũ | URL mới | Loại xử lý | Ghi chú |
|---|---|---|---|
| old-cdn.../chair-a.jpg | images.../chair-a-960.webp | 301/308 | Ảnh chi tiết tương đương |
| old-cdn.../chair-a-thumb.jpg | images.../chair-a-160.webp | 301/308 | Thumbnail tương đương |
| old-cdn.../campaign-old.jpg | Không có | 404/410 hoặc giữ ảnh | Phụ thuộc nội dung thay thế |

Trong tài liệu thật, phải ghi đầy đủ URL tuyệt đối và kiểm tra từng cặp. Không redirect tất cả ảnh cũ về một ảnh chung hoặc trang chủ.

### Chọn redirect phù hợp

Nếu ảnh cũ có URL được crawl, backlink hoặc tham chiếu bên ngoài, redirect vĩnh viễn tới ảnh mới tương đương có thể giúp chuyển người dùng và crawler tới tài nguyên mới. Tránh redirect chain và loop.

Nếu ảnh bị gỡ và không có ảnh thay thế tương đương, trả 404 hoặc 410 phù hợp thay vì redirect tới ảnh không liên quan.

### Cập nhật tham chiếu đồng thời

Redirect là lớp tương thích cho URL cũ. Các tham chiếu nội bộ nên được cập nhật trực tiếp sang URL mới để giảm request phụ và phụ thuộc redirect:

- src và srcset.
- picture/source.
- CSS background khi có lý do dùng.
- JSON-LD.
- og:image và metadata liên quan.
- Image sitemap.
- URL trong CMS/API.

Giữ redirect cũ trong thời gian cần thiết theo yêu cầu vận hành và các tham chiếu bên ngoài. Không xóa mapping ngay sau khi deploy nếu vẫn còn URL cũ được sử dụng.

## 10. Thay đổi quy tắc URL biến thể

Một migration có thể thay từ query parameters sang path-based transformation hoặc ngược lại.

### Ví dụ chuyển quy tắc

~~~text
Trước:
/images/chair-a.jpg?width=640&quality=80

Sau:
/cdn/image/640x-auto,q80/images/chair-a.jpg
~~~

### Những điều cần ánh xạ

- Asset nguồn.
- Kích thước đầu ra.
- Crop/fit.
- Quality.
- Format.
- DPR.
- Nền hoặc alpha.
- URL mới.

Không chỉ thay chuỗi URL bằng quy tắc tổng quát nếu tham số cũ và mới không tương đương. Ví dụ, fit=cover có thể crop khác với fit=contain; URL mới phải giữ ý nghĩa hiển thị.

### Giữ đúng ngữ cảnh ảnh

Ảnh hero, thumbnail, ảnh sản phẩm và ảnh minh họa có thể cần crop khác nhau. Nếu migration ánh xạ tất cả sang một kích thước hoặc crop, ảnh có thể mất phần quan trọng hoặc không còn phù hợp với nội dung.

### Kiểm tra biến thể cũ

- URL cũ có trả ảnh đúng hoặc redirect tới rendition tương đương không?
- Tham số cũ không còn hỗ trợ có được xử lý rõ không?
- URL sai kích thước có bị tạo cache không giới hạn không?
- URL mới có thể truy cập trực tiếp không?
- Tệp mới có đúng MIME type và kích thước không?

## 11. Crawler, robots và khả năng index ảnh

Googlebot-Image cần có thể truy cập ảnh và tài nguyên liên quan. CDN có thể vô tình chặn crawler qua robots, firewall, hotlink protection hoặc signed URL.

### Kiểm tra robots.txt

- Hostname CDN có cho phép crawler truy cập ảnh công khai không?
- Có rule Disallow chặn thư mục ảnh hoặc rendition không?
- Có chặn nhầm user-agent Googlebot-Image không?
- Ảnh được tải từ subdomain khác có policy riêng không?
- CSS/JS cần thiết để render trang có bị chặn không?

Robots.txt không phải cơ chế bảo mật. Nếu ảnh riêng tư, dùng kiểm soát truy cập phù hợp; nếu ảnh công khai và muốn được khám phá, không chặn crawler ngoài ý muốn.

### HTTP response

Ảnh công khai nên trả response phù hợp:

- 200 OK cho request tải bình thường.
- 304 Not Modified khi conditional request xác nhận nội dung chưa đổi.
- Content-Type đúng định dạng.
- Không trả trang HTML lỗi dưới MIME type ảnh.
- Không trả 403 do hotlink protection hoặc firewall.
- Không trả 404/5xx cho URL đang được sử dụng.

### Hotlink protection

Một số CDN chỉ cho phép ảnh được tải từ website có referrer nhất định. Cơ chế này có thể chặn crawler hoặc request không có referrer. Cần kiểm tra chính sách với Googlebot-Image và các luồng truy cập hợp lệ.

Không dựa duy nhất vào referrer để xác định quyền truy cập. Referrer có thể vắng mặt hoặc bị thay đổi; hãy thiết kế quy tắc bảo vệ phù hợp với tài nguyên công khai và riêng tư.

### Signed URLs

Signed URL thường chứa token hoặc chữ ký có thời hạn. Chúng phù hợp với tài nguyên riêng tư hoặc tải xuống có kiểm soát, nhưng có thể không phù hợp với ảnh công khai cần crawl lâu dài nếu URL hết hạn.

Với ảnh công khai:

- Ưu tiên URL ổn định, không hết hạn.
- Không nhúng token ngắn hạn vào HTML hoặc sitemap.
- Không để URL ảnh thay đổi mỗi lần render.
- Kiểm tra request sau khi token hết hạn.

Với ảnh riêng tư, không công bố URL trong sitemap hoặc structured data công khai. Dùng xác thực và phân quyền đúng mục đích.

## 12. Image sitemap và tham chiếu trên trang

Image sitemap giúp cung cấp thêm URL ảnh cho công cụ tìm kiếm. Nó không thay thế việc nhúng ảnh trong nội dung hoặc bảo đảm ảnh sẽ được index.

### Khi nào nên dùng

- Website có nhiều ảnh quan trọng.
- Ảnh được tải bằng JavaScript hoặc có cấu trúc phức tạp.
- Ảnh nằm trên CDN khác hostname.
- Cần khai báo ảnh liên quan tới landing page.

### Ví dụ image sitemap

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
  <url>
    <loc>https://www.example.com/products/chair-a/</loc>
    <image:image>
      <image:loc>https://cdn.example.com/images/chair-a-960.webp</image:loc>
    </image:image>
  </url>
</urlset>
~~~

### Nguyên tắc quản lý

- URL trang trong sitemap phải là URL trang chuẩn.
- URL ảnh phải trả tài nguyên đúng và có thể truy cập.
- Không liệt kê URL biến thể tạm thời hoặc hết hạn.
- Cập nhật image sitemap khi đường dẫn ảnh thay đổi.
- Loại URL ảnh đã xóa hoặc không còn được sử dụng.
- Không đưa ảnh riêng tư vào sitemap công khai.

### Sitemap và HTML cần nhất quán

Nếu HTML dùng URL ảnh mới nhưng sitemap vẫn liệt kê URL cũ, nhóm cần cập nhật cả hai. Nếu redirect cũ còn hoạt động, crawler có thể vẫn tới ảnh mới, nhưng sitemap nên phản ánh URL đang được dùng.

## 13. Metadata và ngữ cảnh ảnh

URL CDN là một phần của SEO hình ảnh. Ảnh còn cần ngữ cảnh phù hợp trên trang.

### Thẻ img

- Dùng alt mô tả nội dung ảnh khi ảnh mang thông tin.
- Dùng alt rỗng cho ảnh trang trí khi phù hợp.
- Đặt ảnh gần nội dung liên quan.
- Có caption khi giúp người dùng hiểu ảnh.
- Khai báo width và height để giảm layout shift.
- Tránh dùng tên file hoặc alt nhồi từ khóa.

### Structured data

Nếu trang dùng Product, Article hoặc ImageObject, cập nhật URL ảnh trong structured data khi URL CDN thay đổi. URL cần truy cập được và mô tả đúng ảnh thực tế.

### Open Graph và social metadata

Kiểm tra og:image và metadata chia sẻ nếu website dùng ảnh đại diện trên mạng xã hội. Chúng có thể có kích thước hoặc crop riêng với ảnh trong nội dung.

### Không để CDN làm mất ngữ cảnh

Nếu ảnh chuyển sang hostname mới, bảo đảm:

- URL mới vẫn xuất hiện trong HTML.
- Alt text không bị mất khi thay component.
- Caption và credit còn đúng.
- Structured data và Open Graph được cập nhật.
- Trang chứa ảnh vẫn có thể crawl.

## 14. Hiệu năng ảnh và Core Web Vitals

CDN ảnh thường được dùng để giảm dung lượng và thời gian tải. Nhưng nếu tạo sai rendition, cache miss liên tục hoặc lazy load ảnh hero, hiệu năng có thể xấu đi.

### Chọn kích thước hợp lý

Ảnh nên có kích thước gần với kích thước hiển thị và mật độ màn hình. Không gửi ảnh 3000 px cho vùng chỉ hiển thị 300 px nếu không có lý do.

### Chọn quality phù hợp

Nén quá mạnh có thể làm ảnh mờ hoặc tạo artifact. Chọn quality theo loại nội dung, sau đó kiểm tra trực quan trên thiết bị thật.

### Lazy loading

Ảnh ngoài vùng nhìn thấy đầu tiên có thể dùng lazy loading:

~~~html
<img
  src="https://cdn.example.com/images/review-photo-640.webp"
  loading="lazy"
  width="640"
  height="480"
  alt="Chi tiết sản phẩm sau khi lắp đặt"
>
~~~

Không nên lazy-load ảnh hero hoặc ảnh LCP quan trọng nếu việc đó trì hoãn nội dung lớn nhất. Có thể dùng fetchpriority="high" cho ảnh LCP khi phù hợp và không lạm dụng cho nhiều ảnh.

### Theo dõi chỉ số

- LCP: ảnh hero có tải đúng kích thước và ưu tiên không?
- CLS: ảnh có width/height hoặc aspect ratio không?
- INP: xử lý ảnh hoặc JavaScript có chiếm main thread không?
- TTFB: CDN có cache hit và origin có phản hồi tốt không?
- Transfer size: rendition có dung lượng phù hợp không?

### Đo trước và sau

So sánh cùng URL/template, thiết bị, mạng và điều kiện cache. Đo cả cold cache và warm cache để biết ảnh hưởng của CDN.

## 15. Bảo mật, quyền ảnh và CDN

Không phải mọi ảnh trong kho đều là ảnh công khai. CDN cần phân biệt ảnh công khai với tài nguyên riêng tư.

### Ảnh công khai

- Có URL ổn định.
- Không cần session riêng để tải.
- Có thể cache công khai theo chính sách.
- Crawler có thể truy cập nếu muốn index.

### Ảnh riêng tư

- Cần xác thực hoặc signed URL phù hợp.
- Không được đưa vào sitemap công khai.
- Không được cache công khai nếu chứa dữ liệu riêng.
- Không để token hết hạn hoặc session ID bị lộ qua URL công khai.
- Không cho phép đoán ID để truy cập ảnh của tài khoản khác.

### Quyền sử dụng

Khi tạo rendition, quyền ảnh gốc vẫn cần được tôn trọng. Crop, resize, watermark hoặc chuyển định dạng không tự tạo ra quyền mới. Giữ creator, credit và license theo hồ sơ tài sản.

Nếu ảnh được cấp phép có thời hạn, theo dõi các URL đang dùng và có quy trình thay/gỡ khi quyền hết hạn. CDN cache không được tiếp tục phục vụ ảnh khi tổ chức không còn quyền sử dụng theo yêu cầu pháp lý hoặc hợp đồng.

## 16. Quy trình migration CDN ảnh

Migration cần có kế hoạch inventory, mapping, thử nghiệm, rollout và giám sát.

### Giai đoạn 1: Inventory

Thu thập:

- Danh sách URL ảnh hiện tại.
- Asset ID và URL ảnh gốc.
- Các rendition đang dùng.
- Hostname và đường dẫn CDN.
- Query parameters và transformation rules.
- URL được tham chiếu trong HTML, CSS, CMS, API, JSON-LD và sitemap.
- Lưu lượng và mức độ quan trọng của ảnh.

### Giai đoạn 2: Mapping

Với từng URL cũ, xác định:

- URL mới.
- Asset nguồn tương ứng.
- Kích thước/crop/format mới.
- Response mong đợi.
- Redirect hoặc cách xử lý URL cũ.
- Cache purge/versioning cần thiết.

### Giai đoạn 3: Kiểm thử staging

- Kiểm tra ảnh ở các template chính.
- Kiểm tra src, srcset và picture.
- Kiểm tra HTTP status và Content-Type.
- Kiểm tra redirect map.
- Kiểm tra cache key và Vary.
- Kiểm tra crawler truy cập.
- So sánh chất lượng ảnh và hiệu năng.
- Kiểm tra metadata và sitemap.

### Giai đoạn 4: Rollout

- Triển khai CDN và cấu hình cache.
- Cập nhật HTML, CMS, API, metadata và sitemap.
- Kích hoạt redirect cũ tới ảnh mới tương đương.
- Purge cache cần thiết.
- Chạy smoke test ngay sau phát hành.

### Giai đoạn 5: Giám sát

- Theo dõi 4xx/5xx và redirect.
- Theo dõi cache hit/miss.
- Theo dõi request từ Googlebot-Image.
- Kiểm tra ảnh trong URL Inspection khi phù hợp.
- Theo dõi Image Search traffic.
- Theo dõi LCP và dung lượng ảnh.
- Kiểm tra URL cũ còn được gọi từ đâu.

## 17. Ma trận kiểm thử URL ảnh

Mỗi nhóm URL cần được kiểm tra cả response, nội dung và cache.

| Test | Điều kiện | Kết quả mong đợi |
|---|---|---|
| IMG-01 | URL ảnh gốc | Trả đúng file và MIME type |
| IMG-02 | Rendition nhỏ | Đúng kích thước và crop |
| IMG-03 | Rendition lớn | Đúng kích thước và không upscale quá mức |
| IMG-04 | URL WebP/AVIF | Trả đúng định dạng |
| IMG-05 | Accept khác nhau | Format negotiation và cache đúng |
| IMG-06 | Query width thay đổi | Cache key phân biệt rendition |
| IMG-07 | Tracking parameter thêm vào | Không tạo rendition/cache không cần thiết |
| IMG-08 | Googlebot-Image request | Không bị chặn ngoài ý muốn |
| IMG-09 | URL cũ sau migration | Redirect trực tiếp tới ảnh tương đương |
| IMG-10 | URL mới | Trả 200 và hiển thị đúng |
| IMG-11 | URL ảnh không tồn tại | Trả 404/410 phù hợp |
| IMG-12 | Cache purge | Phiên bản mới được phân phối |
| IMG-13 | Trang sản phẩm | HTML, srcset, schema và sitemap nhất quán |
| IMG-14 | Ảnh riêng tư | Không truy cập được nếu không có quyền |

### Mẫu ghi kết quả

~~~text
Test ID:
Asset ID:
Old URL:
New URL:
Request headers:
HTTP status:
Content-Type:
Cache-Control:
Vary:
Cache status:
Redirect chain:
Rendered dimensions:
Visual comparison:
Crawler access:
Result: PASS / FAIL / BLOCKED
Evidence:
Owner:
~~~

## 18. Ví dụ thực hành: chuyển từ CDN cũ sang CDN mới

Một website bán nội thất có 20.000 ảnh sản phẩm. CDN cũ sử dụng query parameters; CDN mới sử dụng path-based transformations.

### Cấu trúc cũ

~~~text
https://old-cdn.example.com/products/chair-a.jpg?w=640&q=80
https://old-cdn.example.com/products/chair-a.jpg?w=160&q=75
~~~

### Cấu trúc mới

~~~text
https://images.example.com/640w_q80/products/chair-a.jpg
https://images.example.com/160w_q75/products/chair-a.jpg
~~~

### Rủi ro

- URL cũ còn trong CMS hoặc nội dung bài viết.
- CDN mới hiểu q80 khác quality 80 của CDN cũ.
- Crop hoặc fit mặc định thay đổi.
- Cache key mới không phân biệt kích thước.
- Image sitemap vẫn trỏ tới hostname cũ.
- Googlebot-Image bị chặn do hotlink protection.

### Kế hoạch

1. Tạo mapping asset ID và rendition cũ/mới.
2. So sánh kích thước, crop, quality và format.
3. Cập nhật CMS/API/template để dùng URL mới.
4. Tạo redirect 301/308 cho URL cũ tới rendition tương đương.
5. Cập nhật JSON-LD, Open Graph và image sitemap.
6. Purge cache theo asset hoặc URL khi cần.
7. Crawl một nhóm sản phẩm, danh mục và bài viết.
8. Theo dõi log, Image Search, cache và Core Web Vitals sau rollout.

### Tiêu chí nghiệm thu

- Không có ảnh quan trọng trả 4xx/5xx.
- URL mới trả đúng file và Content-Type.
- URL cũ chuyển thẳng tới ảnh tương đương.
- Không có redirect loop hoặc chain dài.
- srcset và sizes vẫn chọn rendition phù hợp.
- Crawler có thể truy cập ảnh công khai.
- Sitemap và structured data dùng URL mới.
- Cache không trả nội dung sai hoặc ảnh cũ.
- LCP và dung lượng ảnh không suy giảm vượt ngưỡng dự án.

## 19. Chẩn đoán sự cố thường gặp

### Ảnh không hiển thị sau migration

Kiểm tra:

- URL trong HTML có đúng không?
- DNS và TLS của hostname CDN hoạt động không?
- Response status có phải 200 không?
- Content-Type có đúng không?
- Origin path có ánh xạ đúng không?
- Có lỗi CORS, hotlink protection hoặc token không?
- CDN có cache response lỗi không?

### Googlebot-Image không tải được ảnh

Kiểm tra:

- robots.txt trên hostname ảnh.
- Firewall/WAF và bot protection.
- Signed URL có hết hạn không?
- CDN có yêu cầu referrer/cookie không?
- URL có redirect tới login hoặc challenge page không?
- Tài nguyên có trả 403/429/5xx không?

### Ảnh cũ vẫn xuất hiện

Kiểm tra:

- Cache tại edge, browser và service worker.
- URL có version hay bị ghi đè?
- Purge đã chạy ở đúng zone/host chưa?
- HTML hoặc CMS còn tham chiếu URL cũ?
- Redirect có bị cache sai?
- srcset còn chứa rendition cũ?

### Ảnh quá lớn trên mobile

Kiểm tra:

- srcset và sizes.
- CSS width và container.
- DPR.
- CDN có nhận đúng width parameter không?
- Cache key có phân biệt kích thước không?
- Browser có chọn fallback lớn do thiếu source phù hợp không?

### Ảnh bị mờ hoặc crop sai

Kiểm tra:

- Quality và fit/crop.
- Ảnh nguồn có đủ độ phân giải không?
- DPR có bị bỏ qua?
- CDN có upscale quá mức?
- URL mapping có trỏ sai rendition?
- Crop focus có giữ vùng nội dung quan trọng không?

### Image Search giảm sau thay đổi CDN

Kiểm tra:

1. Thời điểm bắt đầu giảm có trùng migration không?
2. Những hostname/path nào bị ảnh hưởng?
3. URL ảnh cũ có redirect hoặc lỗi không?
4. Crawler có truy cập ảnh mới không?
5. HTML, image sitemap và structured data có dùng URL mới không?
6. Ảnh có thay đổi nội dung, chất lượng hoặc ngữ cảnh không?
7. Có thay đổi khác về nội dung trang, nhu cầu hoặc SERP không?

Không kết luận migration là nguyên nhân chỉ từ tương quan thời gian. Cần đối chiếu log, URL và phạm vi ảnh bị ảnh hưởng.

## 20. Mẫu quản lý Asset và URL

~~~text
ASSET ID:
Original URL:
Original filename:
Source:
Creator/rights:
License:
Original dimensions:
Original format:

RENDITIONS
- Variant ID:
- Width/height:
- Crop/fit:
- Quality:
- Format:
- DPR:
- CDN URL:
- Cache policy:

REFERENCES
- HTML templates:
- CMS/API:
- CSS:
- Structured data:
- Open Graph:
- Image sitemap:

MIGRATION
- Old URL:
- New URL:
- Redirect:
- Cache purge:
- Rollout batch:
- Validation result:

MONITORING
- HTTP errors:
- Cache hit ratio:
- Googlebot-Image access:
- Image Search:
- LCP/transfer size:
- Last verified:
- Owner:
~~~

## 21. Những sai lầm thường gặp

- **Đổi hostname nhưng quên cập nhật HTML:** trang tiếp tục gọi CDN cũ.
- **Chỉ cập nhật src mà bỏ srcset:** trình duyệt vẫn tải ảnh từ URL cũ.
- **Quên CSS và CMS:** ảnh nền hoặc nội dung lưu trong hệ thống vẫn dùng đường dẫn cũ.
- **Không cập nhật sitemap:** crawler tiếp tục nhận URL ảnh cũ.
- **Không cập nhật structured data và Open Graph:** metadata trỏ tới ảnh lỗi thời.
- **Redirect mọi ảnh cũ tới một ảnh chung:** mất tính tương đương nội dung.
- **Redirect chain:** tăng request và làm migration khó kiểm soát.
- **Bỏ tham số khỏi cache key:** rendition khác nhau dùng chung cache entry.
- **Cache key giữ tracking parameter:** cache bị phân mảnh không cần thiết.
- **Ghi đè ảnh dưới URL immutable:** cache tiếp tục phục vụ bytes cũ.
- **Purge chỉ ở origin:** edge cache vẫn giữ bản cũ.
- **Signed URL hết hạn:** ảnh công khai không còn tải được.
- **Hotlink protection chặn crawler:** Googlebot-Image nhận 403.
- **Sai Content-Type:** trình duyệt và crawler xử lý tài nguyên không đúng.
- **Lazy-load ảnh hero:** trì hoãn phần tử LCP.
- **Tạo quá nhiều kích thước tùy ý:** tăng cache miss và chi phí xử lý.
- **Chuyển format không kiểm tra Vary:** cache trả định dạng không phù hợp.
- **Không giữ metadata quyền:** creator, credit hoặc license bị mất sau xử lý.
- **Chỉ kiểm tra một ảnh:** bỏ sót lỗi theo template hoặc rendition.

## Checklist quản lý CDN ảnh và URL biến thể

- [ ] Có inventory asset ID, ảnh gốc và các rendition đang dùng.
- [ ] Quy tắc URL biến thể được tài liệu hóa.
- [ ] Các tham số width, height, crop, quality, format và DPR được quản lý.
- [ ] Cache key phân biệt đúng các biến thể ảnh.
- [ ] Tracking parameters không tạo cache entry không cần thiết.
- [ ] Có chiến lược TTL, purge, ETag hoặc versioning.
- [ ] URL immutable không bị ghi đè nội dung.
- [ ] src, srcset, sizes và picture trỏ tới URL hợp lệ.
- [ ] Format negotiation và Vary được kiểm tra.
- [ ] Content-Type và HTTP status đúng.
- [ ] CDN không chặn crawler ảnh công khai ngoài ý muốn.
- [ ] Signed URL hết hạn không được dùng cho ảnh công khai cần crawl lâu dài.
- [ ] Redirect map bao phủ URL cũ và URL biến thể quan trọng.
- [ ] Redirect đi thẳng tới ảnh tương đương, không loop hoặc chain.
- [ ] CMS, API, CSS, JSON-LD, Open Graph và image sitemap đã cập nhật.
- [ ] Cache cũ được purge hoặc URL được version hóa.
- [ ] Ảnh hiển thị đúng crop, chất lượng và kích thước.
- [ ] Alt, caption, credit và quyền sử dụng được giữ chính xác.
- [ ] Đã crawl và kiểm thử các template quan trọng.
- [ ] Có monitoring cho HTTP errors, cache, Googlebot-Image và Image Search.

## Ghi nhớ

CDN ảnh giúp phân phối và tối ưu rendition, nhưng mỗi URL biến thể cần có quy tắc rõ về kích thước, crop, format và cache key. Giữ URL ổn định cho ảnh công khai, version hóa khi bytes thay đổi và purge đúng các lớp cache khi cần. Khi đổi hostname hoặc đường dẫn, kiểm kê mọi tham chiếu, ánh xạ URL cũ sang ảnh mới tương đương, cập nhật HTML, srcset, CSS, CMS, structured data, Open Graph và image sitemap. Kiểm tra response, MIME type, robots, signed URL, hotlink protection và khả năng truy cập của Googlebot-Image. Sau rollout, theo dõi lỗi, cache, Image Search và Core Web Vitals theo từng template. Quản lý URL và cache nhất quán giúp ảnh tiếp tục được phân phối đúng, tải nhanh và có thể được công cụ tìm kiếm khám phá.
