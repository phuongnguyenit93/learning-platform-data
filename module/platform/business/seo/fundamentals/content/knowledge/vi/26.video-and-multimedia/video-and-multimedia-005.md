# Sử dụng dữ liệu có cấu trúc và video sitemap khi phù hợp

Video có thể giúp người dùng hiểu sản phẩm, học một thao tác hoặc theo dõi một sự kiện. Tuy nhiên, việc nhúng video vào trang chưa đủ để công cụ tìm kiếm nhận diện đầy đủ nội dung đó. Google cần khám phá được trang chứa video, xác định video nào là nội dung chính, truy cập được thumbnail và player hoặc file media, rồi hiểu tiêu đề, mô tả, thời điểm xuất bản và các thông tin liên quan.

Hai cách phổ biến để cung cấp thông tin cho Google là dữ liệu có cấu trúc `VideoObject` và video sitemap. `VideoObject` mô tả video ngay trên trang; video sitemap bổ sung thông tin video vào sitemap để hỗ trợ khám phá và thu thập dữ liệu. Có thể dùng cả hai khi phù hợp, nhưng chúng không thay thế một trang xem video có thể truy cập, một thumbnail ổn định hoặc file media mà crawler có thể tải.

Bài học này giải thích khi nào nên dùng `VideoObject`, khi nào nên tạo video sitemap, cách phân biệt URL trang xem, URL trình phát và URL file video, cách khai báo thumbnail, key moments và livestream, cũng như cách kiểm tra tình trạng lập chỉ mục trong Search Console. Mục tiêu là giúp Google hiểu đúng video và trang chứa video, đồng thời tránh tạo markup hoặc sitemap không phản ánh nội dung thật.

## 1. Video SEO và vai trò của dữ liệu có cấu trúc

Video có thể xuất hiện ở nhiều bề mặt của Google Search, gồm kết quả tìm kiếm chính, tab Video, Google Images và Google Discover. Cách hiển thị phụ thuộc vào truy vấn, nội dung, khả năng lập chỉ mục và quyết định của hệ thống Google.

`VideoObject` là kiểu Schema.org mô tả một video. Nó có thể cung cấp cho Google thông tin như:

- Tên video.
- Thumbnail.
- Ngày video được xuất bản lần đầu.
- Mô tả.
- Thời lượng.
- URL file video hoặc URL trình phát.
- Người hoặc tổ chức tạo video.
- Khu vực được phép xem và ngày hết hạn nếu có.

Video sitemap là sitemap có thêm các thẻ mô tả video được lưu trữ hoặc nhúng trên các trang của website. Nó giúp Google khám phá video mới hoặc video khó tìm thấy bằng cơ chế crawl thông thường.

### Phân biệt ba lớp thông tin

| Thành phần | Mô tả | Ví dụ |
|---|---|---|
| Watch page | Trang web chứa video và là nơi người dùng đến để xem | `/video/huong-dan-lap-dat/` |
| Video player | URL của trình phát cụ thể | `/embed/video-123` |
| Video file | URL trả về nội dung media thực tế | `/media/video-123.mp4` |

Ba URL này có thể thuộc ba máy chủ hoặc hệ thống khác nhau. Không điền URL trang xem vào `contentUrl`, cũng không điền URL file MP4 vào `embedUrl` nếu nó không phải URL player.

### Dữ liệu có cấu trúc không bảo đảm rich result

Markup hợp lệ giúp Google hiểu thông tin và có thể làm trang đủ điều kiện cho một số tính năng. Nó không buộc Google phải hiển thị video result, thumbnail, video preview, key moments hoặc LIVE badge cho mọi truy vấn.

## 2. Xác định trang có phải watch page hay không

Watch page là trang mà mục đích chính của người dùng khi truy cập là xem một video cụ thể. Đây là điều kiện quan trọng để video có cơ hội được lập chỉ mục và xuất hiện trong các tính năng tìm kiếm video.

### Ví dụ về watch page

- Trang xem một video hướng dẫn riêng.
- Trang phát một tập chương trình.
- Trang xem video tin tức.
- Trang highlight thể thao.
- Trang xem clip của một sự kiện.

### Trang không phải watch page

- Bài blog có video nhúng chỉ để bổ sung cho phần văn bản.
- Trang sản phẩm có video quay 360 độ nhưng nội dung chính vẫn là thông tin sản phẩm.
- Trang danh mục liệt kê nhiều video có mức độ nổi bật tương đương.
- Trang đánh giá phim có nhúng trailer bên cạnh nội dung đánh giá.

Google đã điều chỉnh Video mode để tập trung vào các trang mà video là nội dung chính. Vì vậy, một video bổ trợ trong bài viết hoặc trang sản phẩm không tự động được xem là video chính chỉ vì có `VideoObject`.

### Khi nào nên tạo watch page riêng?

Hãy cân nhắc một URL riêng cho mỗi video nếu:

- Người dùng có thể tìm kiếm trực tiếp tên hoặc chủ đề của video.
- Video là tài sản nội dung quan trọng của website.
- Có thể cung cấp tiêu đề, mô tả và nội dung riêng cho trang.
- Trang có player hiển thị rõ và video là trọng tâm.
- Doanh nghiệp muốn theo dõi hiệu suất tìm kiếm của video.

Một video có thể xuất hiện trên watch page và được nhúng thêm trong bài viết hoặc trang sản phẩm. Khi đó, watch page riêng là nơi phù hợp hơn để tối ưu video result; trang nội dung khác vẫn có thể được hiển thị như kết quả văn bản hoặc kết quả hình ảnh có huy hiệu video.

## 3. Khi nào dùng VideoObject, video sitemap hoặc cả hai?

Hai phương pháp bổ sung cho nhau:

| Tình huống | VideoObject | Video sitemap | Cách triển khai |
|---|---|---|---|
| Một vài watch page quan trọng | Nên dùng | Có thể dùng | Khai báo metadata trực tiếp trên từng trang |
| Website có thư viện video lớn | Nên dùng trên watch page | Rất hữu ích | Tạo sitemap tự động từ dữ liệu video |
| Video mới đăng, khó được khám phá | Nên dùng | Nên cân nhắc | Gửi sitemap để hỗ trợ phát hiện URL mới |
| Video nhúng từ YouTube/Vimeo | Nên dùng trên watch page của website | Có thể dùng | Dùng URL player của nền tảng |
| Video chỉ là phần phụ của bài viết | Có thể mô tả nếu phù hợp | Chỉ khi có lý do rõ ràng | Không kỳ vọng trang đủ điều kiện video indexing nếu video không phải nội dung chính |
| Livestream công khai | Dùng VideoObject và BroadcastEvent | Có thể dùng | Cập nhật metadata theo trạng thái phát trực tiếp |

Google khuyến nghị sử dụng video sitemap và cũng hỗ trợ mRSS feeds. Có thể tạo sitemap riêng cho video hoặc thêm các thẻ video vào sitemap XML hiện có. Chọn cách phù hợp với quy trình xuất bản và số lượng video.

### Video sitemap có bắt buộc không?

Không. Sitemap là một cách hỗ trợ khám phá, không phải điều kiện duy nhất để Google tìm thấy video. Google có thể phát hiện video qua HTML, liên kết và metadata. Video sitemap đặc biệt hữu ích khi website có nhiều video, thường xuyên xuất bản video mới hoặc có cấu trúc player/CDN khiến crawler khó phát hiện.

### Không tạo sitemap chỉ để tăng số lượng URL

Chỉ đưa vào sitemap những trang thực sự chứa video liên quan đến nội dung chính của trang. Không liệt kê thumbnail, file video hoặc URL player như thể chúng là watch page. Thẻ `<loc>` phải là URL của trang chứa video.

## 4. Điều kiện nền tảng để Google khám phá và lập chỉ mục video

Trước khi viết markup, kiểm tra các điều kiện cơ bản:

1. Trang chứa video có thể được Google tìm thấy.
2. Trang được phép crawl và index.
3. Trang là watch page nếu muốn video đủ điều kiện cho video features.
4. Video được nhúng bằng phần tử hoặc cấu trúc mà Google có thể nhận diện.
5. Thumbnail hợp lệ, ổn định và có thể truy cập.
6. Player hoặc file video có URL ổn định.
7. Video không bị ẩn sau thao tác mà crawler không thực hiện.
8. Máy chủ và CDN có đủ năng lực phục vụ request crawl.

Google chỉ lập chỉ mục video từ watch page đã được index. Ngoài việc trang được index, trang đó còn cần hoạt động tốt trong Search trước khi video được xem xét để lập chỉ mục. Vì vậy, đừng coi việc URL đã xuất hiện trong Page Indexing report là bằng chứng rằng video bên trong cũng đã được index.

### Phần tử HTML có thể giúp Google tìm video

Google có thể phát hiện video được tham chiếu bằng:

- `<video>`
- `<embed>`
- `<iframe>`
- `<object>`

Nếu dùng JavaScript để chèn player, hãy kiểm tra video xuất hiện trong rendered HTML qua URL Inspection. Không yêu cầu người dùng phải vuốt, bấm hoặc nhập mới tải video cần được khám phá.

### Không dùng fragment để tải video

Google Search nhìn chung không dùng URL fragment như `#video=123` để xác định nội dung video riêng. Hãy dùng URL trang và player có thể truy cập trực tiếp.

### JavaScript và Media Source Extensions

Website có thể dùng Media Source Extensions hoặc API media khác để phát video theo từng đoạn. Ngay cả khi API phát video thất bại, phần tử chứa video vẫn nên được đưa vào HTML để Google xác định vị trí và metadata của video.

## 5. Dùng VideoObject để mô tả video

`VideoObject` là kiểu Schema.org được Google hỗ trợ cho video. Có thể triển khai bằng JSON-LD, Microdata hoặc RDFa; JSON-LD thường dễ quản lý và cập nhật hơn.

### Ba thuộc tính bắt buộc theo hướng dẫn Google

| Thuộc tính | Ý nghĩa | Yêu cầu |
|---|---|---|
| `name` | Tiêu đề video | Dùng tên riêng, khớp video thực tế |
| `thumbnailUrl` | URL ảnh thumbnail | Dùng thumbnail riêng, ổn định và truy cập được |
| `uploadDate` | Ngày giờ video được xuất bản lần đầu | Định dạng ISO 8601, nên có múi giờ |

Nếu thiếu một thuộc tính bắt buộc, Google có thể không trích xuất được thông tin video hoặc không xem markup đủ điều kiện.

### Thuộc tính khuyến nghị

| Thuộc tính | Ý nghĩa | Ghi chú |
|---|---|---|
| `description` | Mô tả video | Nội dung riêng, phản ánh video |
| `duration` | Thời lượng | Dùng ISO 8601, ví dụ `PT5M30S` |
| `contentUrl` | URL file media thực tế | Ưu tiên nếu có thể cho Google truy cập |
| `embedUrl` | URL của player cụ thể | Dùng khi không có contentUrl hoặc video được nhúng từ nền tảng khác |
| `creator` hoặc `author` | Người hoặc tổ chức tạo video | Dùng Person hoặc Organization |
| `expires` | Thời điểm video hết hạn | Chỉ khai báo khi video thực sự hết hạn |
| `interactionStatistic` | Thống kê tương tác | Chỉ dùng số liệu thực tế |
| `regionsAllowed` | Khu vực được phép xem | Dùng mã quốc gia phù hợp |
| `ineligibleRegion` | Khu vực không đủ điều kiện xem | Chỉ dùng khi có giới hạn khu vực |

### Ví dụ VideoObject bằng JSON-LD

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "@id": "https://www.example.com/video/lap-dat-may-loc-nuoc/#video",
  "name": "Hướng dẫn lắp đặt máy lọc nước dưới bồn rửa",
  "description": "Video hướng dẫn các bước chuẩn bị, kết nối đường nước và kiểm tra máy lọc nước sau khi lắp đặt.",
  "thumbnailUrl": [
    "https://www.example.com/media/thumbs/lap-dat-may-loc-nuoc-16x9.jpg",
    "https://www.example.com/media/thumbs/lap-dat-may-loc-nuoc-4x3.jpg",
    "https://www.example.com/media/thumbs/lap-dat-may-loc-nuoc-1x1.jpg"
  ],
  "uploadDate": "2026-12-10T08:00:00+07:00",
  "duration": "PT6M42S",
  "contentUrl": "https://cdn.example.com/videos/lap-dat-may-loc-nuoc.mp4",
  "embedUrl": "https://www.example.com/embed/lap-dat-may-loc-nuoc",
  "creator": {
    "@type": "Organization",
    "name": "Đội ngũ kỹ thuật Ví dụ",
    "url": "https://www.example.com/gioi-thieu/"
  },
  "inLanguage": "vi-VN"
}
</script>
~~~

Các tên miền, đường dẫn, ngày tháng và tổ chức trong ví dụ chỉ mang tính minh họa. Thay bằng URL thực tế và bảo đảm video có thể phát tại URL được khai báo.

### contentUrl và embedUrl khác nhau

- `contentUrl` trỏ đến nội dung media thực tế, ví dụ file MP4 hoặc URL streaming được hỗ trợ.
- `embedUrl` trỏ đến player của video, thường là URL nằm trong `src` của iframe hoặc embed.

Không đặt URL của trang watch page vào hai thuộc tính này. Nếu không có quyền cung cấp file video nhưng nhúng từ YouTube hoặc Vimeo, hãy dùng URL player phù hợp trong `embedUrl`.

### Ngày xuất bản

`uploadDate` là ngày video được xuất bản lần đầu, không phải ngày trang được cập nhật, ngày video được chuyển CDN hoặc ngày sitemap được tạo. Dùng ISO 8601 và cung cấp múi giờ để tránh diễn giải khác nhau.

Ví dụ:

`2026-12-10T08:00:00+07:00`

Không cập nhật `uploadDate` mỗi lần chỉnh sửa tiêu đề hoặc thay thumbnail nếu video vẫn là cùng một nội dung được xuất bản từ trước.

## 6. Phân biệt URL trang xem, player và file video

Đây là lỗi triển khai phổ biến nhất khi tạo VideoObject hoặc video sitemap.

| Thành phần | VideoObject | Video sitemap | Ví dụ |
|---|---|---|---|
| Trang xem chứa video | `mainEntityOfPage` hoặc URL của trang | `<loc>` | `https://www.example.com/video/huong-dan/` |
| Player | `embedUrl` | `<video:player_loc>` | `https://www.example.com/embed/123` |
| File media thực tế | `contentUrl` | `<video:content_loc>` | `https://cdn.example.com/video/123.mp4` |
| Thumbnail | `thumbnailUrl` | `<video:thumbnail_loc>` | `https://cdn.example.com/thumb/123.jpg` |

### Trường hợp tự host video

Nếu website có file MP4/WebM hoặc URL streaming do hệ thống quản lý, hãy cung cấp `contentUrl` và `<video:content_loc>` nếu Google có thể truy cập file đó.

### Trường hợp dùng nền tảng bên thứ ba

Nếu website nhúng YouTube hoặc Vimeo bằng iframe:

- URL trang của website là watch page nếu mục đích chính là xem video.
- URL iframe là player URL.
- URL trang video trên YouTube/Vimeo không phải URL player embed.
- Nếu không thể cung cấp file media thực tế, dùng `embedUrl` và `<video:player_loc>`.

Google có thể index video trên trang của website và trên trang tương ứng của nền tảng thứ ba nếu cả hai đáp ứng điều kiện. Việc nhúng video không bảo đảm website sẽ sở hữu toàn bộ hiển thị video trên Search.

## 7. Tạo video sitemap

Video sitemap là sitemap XML sử dụng namespace mở rộng cho video. Nó mô tả URL trang chứa video cùng các thuộc tính video.

Có thể:

- Tạo một video sitemap riêng.
- Thêm thẻ video vào sitemap XML hiện có.
- Dùng mRSS feed nếu hệ thống phù hợp hơn.

### Cấu trúc cơ bản

Một URL trong video sitemap gồm:

- `<loc>`: URL trang xem.
- `<video:video>`: nhóm thông tin một video.
- `<video:thumbnail_loc>`: URL thumbnail.
- `<video:title>`: tiêu đề.
- `<video:description>`: mô tả.
- `<video:content_loc>` hoặc `<video:player_loc>`: URL file media hoặc player.

Google yêu cầu cung cấp `content_loc` hoặc `player_loc`. Nếu có thể, ưu tiên `content_loc` để Google tải file video trực tiếp.

### Ví dụ video sitemap cho video tự host

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">
  <url>
    <loc>https://www.example.com/video/lap-dat-may-loc-nuoc/</loc>
    <video:video>
      <video:thumbnail_loc>
        https://www.example.com/media/thumbs/lap-dat-may-loc-nuoc.jpg
      </video:thumbnail_loc>
      <video:title><![CDATA[Hướng dẫn lắp đặt máy lọc nước dưới bồn rửa]]></video:title>
      <video:description><![CDATA[Hướng dẫn chuẩn bị, kết nối đường nước và kiểm tra máy lọc nước sau khi lắp đặt.]]></video:description>
      <video:content_loc>https://cdn.example.com/videos/lap-dat-may-loc-nuoc.mp4</video:content_loc>
      <video:duration>402</video:duration>
      <video:publication_date>2026-12-10T08:00:00+07:00</video:publication_date>
      <video:uploader info="https://www.example.com/gioi-thieu/">Đội ngũ kỹ thuật Ví dụ</video:uploader>
      <video:tag>máy lọc nước</video:tag>
      <video:tag>lắp đặt</video:tag>
    </video:video>
  </url>
</urlset>
~~~

Trong ví dụ, `<loc>` là URL trang xem, còn `<video:content_loc>` là URL file MP4. Không thay hai URL này bằng nhau.

### Ví dụ video sitemap cho video nhúng YouTube

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">
  <url>
    <loc>https://www.example.com/video/huong-dan-su-dung/</loc>
    <video:video>
      <video:thumbnail_loc>
        https://www.example.com/media/thumbs/huong-dan-su-dung.jpg
      </video:thumbnail_loc>
      <video:title><![CDATA[Hướng dẫn sử dụng sản phẩm]]></video:title>
      <video:description><![CDATA[Các thao tác cơ bản để sử dụng sản phẩm an toàn và hiệu quả.]]></video:description>
      <video:player_loc>https://www.youtube.com/embed/VIDEO_ID</video:player_loc>
    </video:video>
  </url>
</urlset>
~~~

Trong ví dụ này, `player_loc` là URL embed của YouTube. Không dùng URL watch `https://www.youtube.com/watch?v=...` thay cho URL player.

## 8. Các thẻ video sitemap bắt buộc và tùy chọn

### Thẻ bắt buộc

| Thẻ | Ý nghĩa | Quy tắc |
|---|---|---|
| `<video:video>` | Nhóm thông tin một video trên URL cha | Mỗi video có một phần tử riêng |
| `<video:thumbnail_loc>` | Ảnh thumbnail | URL ảnh ổn định, có thể crawl |
| `<video:title>` | Tiêu đề video | Nên khớp tiêu đề trên trang |
| `<video:description>` | Mô tả video | Tối đa 2.048 ký tự, khớp nội dung |
| `<video:content_loc>` hoặc `<video:player_loc>` | File media hoặc player | Cần ít nhất một trong hai |

Các ký tự đặc biệt trong XML phải được escape hoặc đặt trong CDATA. Nếu mô tả chứa ký tự `&`, dấu ngoặc hoặc nội dung HTML, cần bảo đảm XML vẫn hợp lệ.

### Thẻ tùy chọn thường dùng

| Thẻ | Ý nghĩa | Khi nào dùng |
|---|---|---|
| `<video:duration>` | Thời lượng tính bằng giây | Khi có dữ liệu chính xác |
| `<video:publication_date>` | Ngày xuất bản lần đầu | Khi có thời điểm rõ ràng |
| `<video:expiration_date>` | Ngày video không còn khả dụng | Chỉ khi video thực sự hết hạn |
| `<video:uploader>` | Người hoặc tổ chức tải lên | Khi có tên uploader |
| `<video:tag>` | Chủ đề ngắn của video | Khi giúp mô tả nội dung |
| `<video:restriction>` | Giới hạn quốc gia trong kết quả | Khi có giới hạn địa lý |
| `<video:platform>` | Nền tảng được phép hoặc bị cấm | Khi video có giới hạn thiết bị/nền tảng |
| `<video:requires_subscription>` | Có cần đăng ký để xem không | Khi video nằm sau paywall/subscription |
| `<video:live>` | Video là livestream hay không | Khi mô tả video trực tiếp |

Không khai báo rating, view count hoặc expiration date bằng số liệu giả. Nếu video không hết hạn, bỏ hẳn `expiration_date` thay vì điền một ngày xa trong tương lai.

### Không dùng các thẻ đã bị loại khỏi tài liệu Google

Google đã loại bỏ một số thẻ hoặc thuộc tính cũ như `video:category`, `video:gallery_loc`, `video:price`, `video:tvshow` cùng một số thuộc tính player legacy. Không sao chép sitemap cũ mà không đối chiếu tài liệu hiện hành.

## 9. Đồng bộ VideoObject, video sitemap, HTML và Open Graph

Một video có thể được mô tả ở nhiều nơi:

- HTML player và poster.
- VideoObject JSON-LD.
- Video sitemap.
- Open Graph metadata.
- Nội dung hiển thị trên watch page.

Các nguồn này cần nhất quán:

| Dữ liệu | HTML/player | VideoObject | Video sitemap | OGP |
|---|---|---|---|---|
| Tiêu đề | Tiêu đề trang/video | `name` | `video:title` | Có thể dùng `og:title` |
| Mô tả | Nội dung trang | `description` | `video:description` | `og:description` |
| Thumbnail | `poster` | `thumbnailUrl` | `thumbnail_loc` | `og:video:image` |
| Player URL | iframe src | `embedUrl` | `player_loc` | Metadata tùy nền tảng |
| File video | source/src | `contentUrl` | `content_loc` | Không thay thế URL file |
| Ngày đăng | Thông tin trang | `uploadDate` | `publication_date` | Thường không dùng |

Nếu thumbnail được khai báo trong nhiều nguồn, hãy dùng cùng một URL cho cùng video. Mỗi video cần `name`, `description` và thumbnail riêng; không dùng chung một thumbnail cho nhiều video không liên quan.

### Tránh xung đột metadata

Các lỗi thường gặp:

- JSON-LD dùng thumbnail mới nhưng sitemap vẫn trỏ thumbnail cũ.
- HTML nhúng video A nhưng `contentUrl` lại là video B.
- `uploadDate` khác ngày hiển thị trên trang.
- `video:title` khác tiêu đề video.
- Nhiều URL player được dùng cho cùng một video khiến Google gộp metadata từ nhiều nguồn.

Hãy có một nguồn dữ liệu chuẩn trong CMS hoặc hệ thống quản lý video rồi sinh HTML, JSON-LD và sitemap từ cùng một bản ghi.

## 10. Tạo thumbnail video có chất lượng

Thumbnail là hình ảnh đại diện giúp người dùng nhận biết video trước khi phát.

### Yêu cầu kỹ thuật

- URL phải ổn định.
- Ảnh phải truy cập được với Googlebot và Googlebot Images.
- Không chặn thumbnail bằng robots.txt hoặc yêu cầu đăng nhập.
- Hỗ trợ các định dạng như BMP, GIF, JPEG, PNG, WebP, SVG và AVIF.
- Kích thước tối thiểu theo hướng dẫn Google là 60 × 30 pixel; ảnh lớn hơn được ưu tiên.
- Ít nhất 80% pixel phải có giá trị alpha lớn hơn 250 theo yêu cầu về độ trong suốt.

### Tiêu chí nội dung

- Thumbnail thể hiện đúng nội dung video.
- Chủ thể chính rõ khi thu nhỏ.
- Không dùng một ảnh chung cho toàn bộ video.
- Không dùng ảnh gây hiểu nhầm về nội dung.
- Tránh chữ quá nhỏ hoặc quá nhiều chi tiết.
- Không dùng ảnh có bản quyền chưa được cấp phép.

### Khai báo thumbnail

Có thể khai báo thumbnail qua:

- `poster` của phần tử video.
- `VideoObject.thumbnailUrl`.
- `<video:thumbnail_loc>` trong video sitemap.
- `og:video:image` trong Open Graph.

Nếu dùng nhiều nguồn, hãy đồng bộ URL. Google có thể tự chọn thumbnail khác trong một số trường hợp.

## 11. Key moments bằng Clip và SeekToAction

Key moments cho phép người dùng chuyển nhanh đến những đoạn quan trọng trong video. Google có thể tự phát hiện các đoạn này; website cũng có thể cung cấp metadata để mô tả rõ từng mốc.

### Clip

`Clip` khai báo:

- Tên đoạn video.
- `startOffset`: thời điểm bắt đầu tính bằng giây.
- `endOffset`: thời điểm kết thúc tính bằng giây.
- `url`: URL dẫn đến vị trí tương ứng trong video.

Ví dụ:

~~~json
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Hướng dẫn lắp đặt máy lọc nước",
  "thumbnailUrl": "https://www.example.com/thumbs/lap-dat.jpg",
  "uploadDate": "2026-12-10T08:00:00+07:00",
  "contentUrl": "https://cdn.example.com/videos/lap-dat.mp4",
  "hasPart": [
    {
      "@type": "Clip",
      "name": "Chuẩn bị dụng cụ",
      "startOffset": 0,
      "endOffset": 55,
      "url": "https://www.example.com/video/lap-dat/?t=0"
    },
    {
      "@type": "Clip",
      "name": "Kết nối đường nước",
      "startOffset": 55,
      "endOffset": 210,
      "url": "https://www.example.com/video/lap-dat/?t=55"
    },
    {
      "@type": "Clip",
      "name": "Kiểm tra sau lắp đặt",
      "startOffset": 210,
      "endOffset": 402,
      "url": "https://www.example.com/video/lap-dat/?t=210"
    }
  ]
}
~~~

Các mốc phải khớp thời lượng và nội dung thật. URL cần mở đúng video và bắt đầu phát ở vị trí tương ứng.

Google hỗ trợ `Clip` cho các ngôn ngữ có Google Search, bao gồm tiếng Việt.

### SeekToAction

`SeekToAction` mô tả mẫu URL timestamp để Google có thể tự tạo liên kết đến key moments. Tuy nhiên, Google hiện liệt kê hỗ trợ cho một số ngôn ngữ cụ thể; danh sách công bố không bao gồm tiếng Việt. Vì vậy, với nội dung tiếng Việt, nên ưu tiên `Clip` nếu muốn khai báo key moments thủ công, hoặc để Google tự nhận diện.

Không khai báo SeekToAction nếu URL thực tế không hỗ trợ điều hướng đến thời điểm video. Nếu URL chỉ thay đổi query string nhưng player luôn phát từ đầu, metadata sẽ gây trải nghiệm sai.

### Video YouTube

Nếu video được lưu trên YouTube, có thể dùng timestamp và nhãn trong phần mô tả YouTube để tạo chapter/key moments theo hướng dẫn của nền tảng. Cách này không thay thế việc mô tả đúng watch page của website nếu website có trang xem riêng.

## 12. Livestream và BroadcastEvent

`BroadcastEvent` có thể được kết hợp với `VideoObject` để giúp video livestream đủ điều kiện hiển thị LIVE badge.

Các thuộc tính quan trọng:

- `isLiveBroadcast`: xác định nội dung có phải phát trực tiếp.
- `startDate`: thời điểm livestream bắt đầu.
- `endDate`: thời điểm dự kiến hoặc thực tế kết thúc theo sự kiện.

Ví dụ:

~~~json
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Livestream giới thiệu sản phẩm mới",
  "description": "Chương trình phát trực tiếp giới thiệu tính năng và trả lời câu hỏi.",
  "thumbnailUrl": "https://www.example.com/thumbs/livestream-san-pham.jpg",
  "uploadDate": "2026-12-15T09:00:00+07:00",
  "embedUrl": "https://www.example.com/player/livestream-san-pham/",
  "publication": {
    "@type": "BroadcastEvent",
    "isLiveBroadcast": true,
    "startDate": "2026-12-15T09:00:00+07:00",
    "endDate": "2026-12-15T11:00:00+07:00"
  }
}
~~~

Ví dụ thời gian là minh họa. Khi sự kiện kết thúc, cập nhật trạng thái và ngày giờ thực tế. Với sự kiện livestream công khai, Google khuyến nghị dùng Indexing API để giúp Google crawl trang đúng thời điểm, đồng thời cần tuân thủ điều kiện của API và hướng dẫn LIVE badge.

Không gắn BroadcastEvent cho video ghi hình sẵn chỉ vì video mới được đăng. `isLiveBroadcast` phải phản ánh đúng trạng thái phát trực tiếp.

## 13. Video có paywall hoặc yêu cầu đăng nhập

Nếu video bị ẩn sau đăng nhập, đăng ký hoặc thanh toán, Google có thể không truy cập được nội dung. Với nội dung có paywall, cần dùng paywall structured data theo hướng dẫn của Google để mô tả phần nội dung bị giới hạn.

Không khai báo rằng video có thể xem công khai nếu thực tế yêu cầu tài khoản hoặc thanh toán. Đồng thời:

- Trang xem cần có thông tin đủ để Google hiểu video tồn tại.
- Thumbnail và metadata cần truy cập được.
- Phần nội dung miễn phí và phần trả phí phải được mô tả đúng.
- Không dùng markup để che giấu điều kiện truy cập.

Nếu video không được phép crawl hoặc không thể phục vụ Googlebot, không thể kỳ vọng sitemap hay VideoObject sẽ giúp video được index.

## 14. Đảm bảo URL video và thumbnail ổn định

Một số CDN tạo URL có token hoặc chữ ký hết hạn sau vài phút. Nếu thumbnail hoặc file video đổi URL liên tục, Google có thể không tải được tài nguyên khi quay lại crawl.

### URL ổn định cần đáp ứng

- Cùng một video có URL media ổn định.
- Thumbnail có URL riêng và không thay đổi ngẫu nhiên.
- URL không phụ thuộc session của người dùng.
- Không yêu cầu cookie hoặc đăng nhập để crawler tải tài nguyên cần thiết.
- Không trả lỗi 403/404 cho Googlebot khi URL vẫn hợp lệ với người dùng.
- Không chặn URL media trong robots.txt hoặc quy tắc noindex áp dụng sai.

Nếu cần bảo vệ video, có thể xác minh Googlebot trước khi cung cấp URL media ổn định cho crawler đáng tin cậy. Không dựa vào User-Agent đơn thuần vì header này có thể bị giả mạo; dùng quy trình xác minh crawler của Google.

### Máy chủ và CDN

Trang watch page và máy chủ phục vụ file video đều cần đáp ứng yêu cầu kỹ thuật và có đủ tài nguyên. Nếu trang ở `www.example.com` nhưng file video ở `stream.example-cdn.com`, cả hai phía cần cho phép crawler truy cập.

Kiểm tra:

- DNS và TLS.
- HTTP status.
- MIME type.
- Redirect chain.
- Quyền truy cập.
- Giới hạn tốc độ hoặc firewall.
- Hỗ trợ byte-range nếu player cần.
- Tính ổn định của URL.

Google cần tải được byte thực tế của video để hỗ trợ một số tính năng như video preview và key moments. Chỉ nhìn thấy iframe hoặc metadata chưa chắc đã đủ cho những tính năng này.

## 15. Định dạng video và khả năng truy cập

Google có thể xử lý nhiều định dạng video, bao gồm MP4, WebM, MOV, AVI, MPEG, OGV và một số định dạng streaming như M3U/M3U8. Data URL không được hỗ trợ.

### Kiểm tra file

- URL trả về đúng nội dung media.
- File không bị thay thế bằng trang HTML đăng nhập.
- Content-Type phù hợp.
- File không bị chặn bởi robots.txt.
- Không dùng Flash hoặc định dạng không được hỗ trợ.
- Nếu dùng streaming, URL manifest và tài nguyên cần thiết có thể được truy cập.

### Không nhầm URL trang với file

Nếu `contentUrl` trỏ đến trang HTML có player thay vì file video, Google có thể không lấy được byte media. Hãy kiểm tra response thực tế của URL được khai báo.

## 16. Video sitemap và giới hạn truy cập

Các URL trong video sitemap phải có thể truy cập với Googlebot:

- Không bị disallow bởi robots.txt.
- Không yêu cầu đăng nhập để lấy thông tin cần thiết.
- Không bị firewall hoặc cơ chế chống bot chặn nhầm.
- Dùng giao thức được hỗ trợ như HTTP hoặc FTP; không dùng URL của giao thức streaming không được hỗ trợ trong sitemap.
- Không trỏ đến URL hết hạn hoặc không tồn tại.

Nếu muốn giới hạn truy cập file video nhưng vẫn cho Google crawl, hãy xác minh Googlebot trước khi phục vụ nội dung. Không chặn toàn bộ crawler ở CDN rồi mong sitemap đủ sức thay thế quyền truy cập.

### Country restriction

Nếu video chỉ được phép xuất hiện trong một số quốc gia, có thể dùng:

- `regionsAllowed` hoặc `ineligibleRegion` trong VideoObject.
- `<video:restriction relationship="allow">` hoặc `deny` trong video sitemap.

Chỉ khai báo giới hạn khi có quy định phân phối thực tế. Nếu video không giới hạn theo quốc gia, hãy bỏ thuộc tính thay vì thêm danh sách mặc định không cần thiết.

### Platform restriction

`<video:platform>` có thể mô tả nền tảng mà video được phép hoặc không được phép xuất hiện. Dùng đúng quan hệ `allow` hoặc `deny` và danh sách nền tảng được hỗ trợ. Không thêm thẻ này nếu video có thể hiển thị trên mọi nền tảng.

## 17. Tạo video sitemap tự động từ CMS

Website có nhiều video không nên cập nhật sitemap bằng tay. Hãy lưu thông tin video trong một nguồn dữ liệu chuẩn và sinh sitemap khi xuất bản hoặc cập nhật.

### Trường dữ liệu nên có trong CMS

| Trường | Ví dụ | Dùng cho |
|---|---|---|
| `watchPageUrl` | `/video/huong-dan/` | `<loc>` |
| `title` | Hướng dẫn lắp đặt | `video:title`, VideoObject.name |
| `description` | Mô tả nội dung | `video:description`, VideoObject.description |
| `thumbnailUrl` | URL ảnh thumbnail | `thumbnail_loc`, `thumbnailUrl` |
| `contentUrl` | URL MP4/HLS | `content_loc`, `contentUrl` |
| `playerUrl` | URL iframe player | `player_loc`, `embedUrl` |
| `uploadDate` | ISO 8601 | `publication_date`, `uploadDate` |
| `durationSeconds` | 402 | `video:duration` |
| `expiresAt` | Ngày hết hạn hoặc rỗng | `expiration_date`, `expires` |
| `uploader` | Tên tổ chức | `video:uploader`, creator |
| `tags` | Chủ đề | `video:tag` |
| `regionsAllowed` | Mã quốc gia | Restriction metadata |

### Quy tắc sinh sitemap

1. Chỉ lấy video đã xuất bản và có watch page hợp lệ.
2. Kiểm tra URL trang là canonical.
3. Kiểm tra video và thumbnail có URL ổn định.
4. Bảo đảm có title, description và thumbnail.
5. Bảo đảm có contentUrl hoặc playerUrl.
6. Escape XML hoặc dùng CDATA đúng cách.
7. Không thêm video đã xóa hoặc hết hạn.
8. Ghi log số trang và số video đã sinh.
9. Validate XML trước khi xuất bản.
10. Cập nhật sitemap index hoặc khai báo sitemap trong Search Console.

### Nhiều video trên một trang

Video sitemap cho phép nhiều phần tử `<video:video>` bên trong một `<url>`. Tuy nhiên, Google chỉ lập chỉ mục tối đa một video cho mỗi trang. Vì vậy, nếu muốn nhiều video có cơ hội xuất hiện riêng, hãy cân nhắc tạo watch page riêng cho từng video.

## 18. Theo dõi video bằng Google Search Console

Search Console cung cấp ba nguồn quan trọng:

### Video indexing report

Báo cáo này cho biết có bao nhiêu trang đã index chứa video được Google nhận diện và bao nhiêu trang có video nhưng video chưa được index, kèm lý do.

Báo cáo chỉ bao phủ các trang đã index và có video được Google phát hiện. Nó không phải tổng số video duy nhất trên toàn website. Nếu một video xuất hiện trên nhiều URL hoặc một trang có nhiều video, số liệu có thể khác số lượng file video thực tế.

### Video rich result report

Báo cáo này tập trung vào lỗi và trạng thái của `VideoObject` structured data. Nó khác với Video indexing report:

- Video indexing report cho biết Google có index video trên watch page hay không.
- Video rich result report kiểm tra markup VideoObject.

Một trang có thể có VideoObject hợp lệ nhưng video vẫn không được index vì trang không phải watch page hoặc file media không truy cập được.

### Performance report

Dùng Search appearance filter `Videos` để theo dõi lượt hiển thị, lượt nhấp, CTR và truy vấn liên quan đến video trong Google Search.

### URL Inspection

Kiểm tra từng watch page:

1. Trang có được index không?
2. Google có phát hiện video không?
3. Video nào được chọn làm ứng viên tốt nhất?
4. Thumbnail URL nào được nhận diện?
5. Video có được index không?
6. Lý do không index là gì?
7. Canonical và rendered HTML có đúng không?

URL Inspection live test có thể phát hiện video trong trang, nhưng trạng thái video indexing đầy đủ nằm trong dữ liệu đã xử lý của URL Inspection, không nhất thiết xuất hiện trong live test.

## 19. Chẩn đoán các lỗi video indexing

| Dấu hiệu trong Search Console | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Watch page chưa được index | Trang bị noindex, robots, lỗi server hoặc duplicate | Page Indexing report và URL Inspection |
| No video found on page | Video không xuất hiện trong rendered HTML hoặc crawler không nhận diện player | Kiểm tra HTML, iframe, video element và JS |
| Video is not on a watch page | Video chỉ là nội dung phụ | Tạo watch page riêng nếu phù hợp |
| Invalid thumbnail | Thumbnail sai URL, không tải được hoặc không đúng định dạng | Kiểm tra response và URL thumbnail |
| Thumbnail too small | Ảnh thumbnail không đáp ứng kích thước | Xuất ảnh lớn hơn |
| Video file blocked | Robots, firewall, CDN hoặc authentication chặn file | Kiểm tra truy cập Googlebot |
| Unsupported video format | File media không được hỗ trợ | Chuyển sang định dạng phù hợp |
| Invalid video URL | URL không phải player hoặc file video | Kiểm tra `contentUrl`/`embedUrl` |
| Video ngoài viewport hoặc quá nhỏ | Player không hiển thị đủ rõ | Đặt video ở vị trí dễ thấy và kích thước phù hợp |
| Google kết hợp metadata từ nhiều nguồn | Nhiều URL được xem là cùng video | Đồng bộ URL player, file và thumbnail |

### Trình tự xử lý

1. Xác nhận watch page có index.
2. Kiểm tra canonical được Google chọn.
3. Kiểm tra rendered HTML và vị trí video.
4. Kiểm tra URL thumbnail.
5. Kiểm tra player URL và file media.
6. Kiểm tra robots, firewall và authentication.
7. Kiểm tra VideoObject và video sitemap.
8. Sửa nguồn dữ liệu trong CMS.
9. Validate lại và yêu cầu crawl lại khi phù hợp.
10. Theo dõi báo cáo sau khi Google xử lý lại.

Không bắt đầu bằng cách thêm nhiều thuộc tính JSON-LD khi vấn đề thực tế là watch page chưa index hoặc CDN chặn file video.

## 20. Ví dụ thực hành: website hướng dẫn có thư viện video

Một website có 300 video hướng dẫn. Mỗi video có một trang xem riêng, file MP4 trên CDN và thumbnail được tạo từ CMS.

### Kiến trúc đề xuất

- Mỗi video có một watch page canonical.
- Trang hiển thị player rõ ràng và nội dung mô tả video.
- Mỗi trang có VideoObject JSON-LD.
- CMS lưu title, description, thumbnail, content URL, upload date và duration.
- Video sitemap được sinh tự động từ các bản ghi đã xuất bản.
- Sitemap được khai báo trong sitemap index hoặc Search Console.
- CDN cho phép Googlebot truy cập file và thumbnail ổn định.

### Quy trình phát hành

1. Biên tập viên tải video và thumbnail lên hệ thống.
2. CMS lưu URL file, player, thumbnail và metadata.
3. Hệ thống sinh watch page cùng VideoObject.
4. Sitemap generator thêm `<video:video>` vào video sitemap.
5. XML validator kiểm tra cấu trúc.
6. Sau khi publish, URL được thêm vào sitemap.
7. Search Console được dùng để kiểm tra trạng thái index.

### Lợi ích

Một nguồn dữ liệu chuẩn giúp giảm sai khác giữa trang, JSON-LD và sitemap. Khi thay thumbnail hoặc sửa tiêu đề, CMS có thể cập nhật đồng thời các metadata liên quan.

## 21. Ví dụ thực hành: bài viết có video bổ trợ

Một bài viết hướng dẫn dài có một video 90 giây minh họa thao tác. Người dùng chủ yếu đến để đọc hướng dẫn; video chỉ bổ sung cho nội dung.

### Cách triển khai

- Trang vẫn được tối ưu như một bài viết.
- Video có thể được nhúng bằng iframe hoặc video element.
- Có thể mô tả video bằng VideoObject nếu dữ liệu đúng và hữu ích.
- Không giả định bài viết trở thành watch page.
- Không kỳ vọng video được index trong Video mode nếu video không phải nội dung chính.

Nếu video có giá trị tìm kiếm độc lập, hãy cân nhắc một watch page riêng với tiêu đề, mô tả, player và nội dung tập trung vào video. Bài viết có thể liên kết đến watch page đó.

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng URL trang xem làm contentUrl | Google không lấy được byte video | Dùng URL file media thực |
| Dùng URL watch YouTube làm embedUrl | URL không phải player embed | Dùng URL iframe player |
| Thumbnail thay đổi liên tục | Google khó tải lại ảnh | Dùng URL ổn định |
| Một thumbnail cho mọi video | Metadata thiếu riêng biệt | Tạo thumbnail riêng |
| Video chỉ tải sau click | Crawler không thấy video ban đầu | Render container và metadata ổn định |
| Chỉ dùng CSS hoặc JS ẩn player | Google khó phát hiện nội dung chính | Dùng phần tử video/iframe rõ ràng |
| Đưa mọi video vào một trang category | Không có watch page riêng cho từng video | Tạo trang riêng nếu video cần tìm kiếm độc lập |
| Dùng VideoObject để biến video phụ thành nội dung chính | Không đáp ứng tiêu chí watch page | Đặt video làm trọng tâm hoặc không kỳ vọng video indexing |
| Thiếu uploadDate hoặc thumbnailUrl | Markup không đủ thuộc tính bắt buộc | Bổ sung dữ liệu thực |
| Sitemap thiếu content_loc và player_loc | Google không xác định được file hoặc player | Cung cấp ít nhất một thẻ |
| Sitemap dùng URL thumbnail bị chặn | Google không tải được ảnh | Mở quyền truy cập crawler |
| Metadata giữa JSON-LD và sitemap khác nhau | Google có thể gộp hoặc chọn sai dữ liệu | Sinh từ cùng nguồn CMS |
| Gắn BroadcastEvent cho video ghi sẵn | Mô tả sai trạng thái | Chỉ dùng cho livestream |
| Khai báo expiration date giả | Video có thể bị loại khỏi kết quả | Chỉ khai báo nếu thực sự hết hạn |
| Đợi rich result xuất hiện ngay | Đánh giá sai thời gian crawl | Theo dõi sau khi Google xử lý lại |
| Nghĩ sitemap bảo đảm index | Bỏ qua chất lượng trang và khả năng crawl | Kiểm tra watch page, canonical và media |

## 23. Checklist triển khai VideoObject và video sitemap

### Watch page và khả năng khám phá

- [ ] Xác định video có phải nội dung chính của trang không.
- [ ] Có watch page riêng nếu video cần được tìm kiếm độc lập.
- [ ] Trang có thể crawl và index.
- [ ] Video xuất hiện trong rendered HTML.
- [ ] Không yêu cầu thao tác người dùng để crawler mới thấy video.
- [ ] Player đủ rõ và không bị che khuất.
- [ ] Canonical trỏ đến URL watch page chuẩn.

### VideoObject

- [ ] Có `@context` và `@type: VideoObject`.
- [ ] Có `name` riêng cho video.
- [ ] Có `thumbnailUrl` ổn định.
- [ ] Có `uploadDate` chính xác theo ISO 8601.
- [ ] Có description riêng và đúng nội dung.
- [ ] Có duration nếu biết.
- [ ] `contentUrl` trỏ đến file media thực hoặc `embedUrl` trỏ đến player.
- [ ] Creator/author và các trường khác phản ánh dữ liệu thật.
- [ ] Không có expiration date giả.

### Video sitemap

- [ ] Namespace video được khai báo đúng.
- [ ] `<loc>` là URL watch page.
- [ ] Có `<video:video>`.
- [ ] Có thumbnail_loc, title và description.
- [ ] Có content_loc hoặc player_loc.
- [ ] URL media/player khác URL `<loc>`.
- [ ] XML được escape hoặc dùng CDATA đúng cách.
- [ ] Không liệt kê video không liên quan đến nội dung trang.
- [ ] Không liệt kê video đã xóa hoặc hết hạn.
- [ ] Các URL tham chiếu có thể truy cập với Googlebot.

### Thumbnail và media

- [ ] Thumbnail riêng cho từng video.
- [ ] URL thumbnail ổn định.
- [ ] Ảnh có kích thước đủ lớn và định dạng hỗ trợ.
- [ ] File video có định dạng hỗ trợ.
- [ ] CDN và máy chủ media không chặn crawler hợp lệ.
- [ ] URL không yêu cầu session hoặc token ngắn hạn.
- [ ] Kiểm tra MIME type, HTTP status và redirect.

### Kiểm thử và theo dõi

- [ ] Validate JSON-LD bằng Rich Results Test.
- [ ] Validate sitemap XML.
- [ ] Kiểm tra URL Inspection.
- [ ] Theo dõi Video indexing report.
- [ ] Theo dõi Video rich result report.
- [ ] Theo dõi Performance report với Videos search appearance.
- [ ] Sửa lỗi theo nguyên nhân và kiểm tra lại sau crawl.

## 24. Tài liệu tham khảo và nguyên tắc cập nhật

Tài liệu video SEO và cấu trúc sitemap có thể thay đổi. Khi triển khai, hãy đối chiếu nguồn chính thức:

- Google Search Central, Video SEO best practices: https://developers.google.com/search/docs/appearance/video
- Google Search Central, Video structured data: https://developers.google.com/search/docs/appearance/structured-data/video
- Google Search Central, Video sitemaps and alternatives: https://developers.google.com/search/docs/crawling-indexing/sitemaps/video-sitemaps
- Google Search Console Help, Video indexing report: https://support.google.com/webmasters/answer/9495631
- Google Search Console Help, URL Inspection tool: https://support.google.com/webmasters/answer/9012289
- Google Search Central, Video indexing report announcement: https://developers.google.com/search/blog/2022/07/video-indexing-report
- Google Search Central, Video mode and main content update: https://developers.google.com/search/blog/2023/12/video-is-the-main-content
- Schema.org, VideoObject: https://schema.org/VideoObject
- Schema.org, Clip: https://schema.org/Clip
- Schema.org, BroadcastEvent: https://schema.org/BroadcastEvent

Các nguyên tắc cần nhớ:

- VideoObject mô tả video; video sitemap hỗ trợ Google khám phá video.
- Watch page phải được index và video phải là nội dung chính nếu muốn đủ điều kiện cho video features.
- VideoObject cần name, thumbnailUrl và uploadDate.
- Ưu tiên contentUrl nếu có thể; dùng embedUrl khi chỉ có player.
- Trong video sitemap, `<loc>` là trang xem; `content_loc` là file media; `player_loc` là player.
- Thumbnail và URL media cần ổn định, truy cập được và không bị chặn.
- Clip có thể khai báo key moments; SeekToAction có giới hạn hỗ trợ ngôn ngữ, hiện không liệt kê tiếng Việt.
- BroadcastEvent chỉ dùng cho livestream thực sự.
- Search Console có báo cáo riêng cho video indexing, video rich result và hiệu suất video.
- Markup hợp lệ và sitemap đã gửi không bảo đảm video được index hoặc hiển thị rich result.

## Kết luận

Để Google hiểu và khám phá video, hãy bắt đầu từ một watch page có thể crawl, index và đặt video làm nội dung chính khi muốn video đủ điều kiện xuất hiện trong video features. Sau đó dùng VideoObject để mô tả tên, thumbnail, ngày đăng và URL media hoặc player; tạo video sitemap khi website có nhiều video, nội dung mới hoặc cấu trúc khiến crawler khó phát hiện.

Điều quan trọng là phân biệt URL trang xem, URL player, URL file và URL thumbnail; giữ chúng ổn định và đồng bộ giữa HTML, JSON-LD, sitemap và Open Graph. Kiểm tra quyền truy cập crawler, định dạng file, thumbnail, ngày tháng và dữ liệu livestream/key moments trước khi phát hành. Cuối cùng, dùng Video indexing report, Video rich result report, URL Inspection và Performance report để tìm nguyên nhân khi video chưa được index hoặc chưa tạo ra hiệu suất tìm kiếm mong muốn.
