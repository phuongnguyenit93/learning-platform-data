# Theo dõi lỗi liên quan đến xử lý và lập chỉ mục video

Một video có thể xuất hiện trên trang nhưng không được Google index. Một trang có thể được index nhưng video bên trong không được phát hiện, không đủ điều kiện làm watch page hoặc không thể xử lý thumbnail. Ngoài ra, Google có thể phát hiện video nhưng chưa xử lý xong, không lấy được file media hoặc chọn một URL khác làm canonical cho trang.

Vì vậy, khi điều tra video SEO, cần tách các lớp vấn đề: **lập chỉ mục trang**, **phát hiện video**, **đánh giá watch page**, **lấy metadata và thumbnail**, **fetch/xử lý video**, rồi mới đến **hiệu suất hiển thị**. Search Console cung cấp báo cáo và trạng thái cho từng lớp, nhưng mỗi công cụ có phạm vi và độ trễ riêng.

Bài học này hướng dẫn cách đọc Video indexing report, phân biệt lỗi trang với lỗi video, chẩn đoán từng reason, kiểm tra player và URL media, xử lý metadata không nhất quán, dùng URL Inspection đúng cách, xác nhận bản sửa và theo dõi hiệu quả sau khi Google crawl lại.

Sau bài học này, người học có thể:

- Phân biệt page indexing, video discovery, video indexing và Video rich result validity.
- Đọc đúng hai trạng thái Video indexed và No video indexed.
- Hiểu vì sao một trang hoặc video không xuất hiện trong Video indexing report.
- Chẩn đoán các reason như watch page, player position/size, thumbnail, hostload, video processing và host service.
- Kiểm tra watch page, rendered HTML, canonical, robots, HTTP status và khả năng fetch.
- Đối chiếu VideoObject, video sitemap, HTML tags, Open Graph và mRSS.
- Phân biệt video URL, player URL, thumbnail URL và watch page URL.
- Sử dụng URL Inspection cho indexed version và live test đúng mục đích.
- Phân biệt Video indexing report với Video rich result report và Performance report.
- Thiết lập quy trình validation, theo dõi cohort và ngăn lỗi tái phát.

## 1. Bốn lớp cần phân biệt khi xử lý lỗi video

Một video chỉ có cơ hội xuất hiện trong các tính năng video của Google khi trang chứa video và bản thân video đáp ứng nhiều điều kiện. Không nên gộp tất cả thành một khái niệm “video đã index”.

### Lớp 1 — Page indexing

Google phải tìm thấy, crawl và index trang chứa video. Trang có thể không được index hoặc Google không đọc được nội dung trang vì:

- Google chưa tìm thấy URL.
- URL bị chặn crawl bởi robots.txt nên Google không đọc được nội dung video trên trang.
- Trang có noindex.
- Trang yêu cầu đăng nhập.
- Trang trả lỗi hoặc không truy cập ổn định.
- Trang là bản trùng lặp và Google chọn URL canonical khác.
- Nội dung không đáp ứng yêu cầu chất lượng hoặc có vấn đề kỹ thuật khác.

Nếu watch page không được index, video trên trang đó không thể được index trong ngữ cảnh của trang này.

### Lớp 2 — Video discovery

Google cần phát hiện video trên trang đã index. Một trang có thể được index nhưng không xuất hiện trong Video indexing report nếu Google không nhận diện được video.

Nguyên nhân thường gặp:

- Player chỉ được tạo sau khi người dùng click hoặc swipe.
- Video chỉ được tải bằng URL fragment.
- JavaScript lỗi hoặc không tạo video container trong rendered HTML.
- Trang chỉ có ảnh poster, không có player khi tải.
- Player bị che hoặc nằm trong cấu trúc mà Google không nhận diện được.
- Metadata và HTML không cung cấp thông tin video đủ rõ.

### Lớp 3 — Video indexing

Sau khi phát hiện video, Google đánh giá video và watch page. Một số điều kiện quan trọng:

- Trang phải được index.
- Watch page đã index phải hoạt động tốt trong Search trước khi video được xem xét lập chỉ mục.
- Trang phải có mục đích chính là cho người dùng xem video đó.
- Video phải được nhúng trên watch page.
- Player phải hiển thị, có vị trí và kích thước xác định.
- Video cần thumbnail hợp lệ và có URL ổn định.
- Nội dung không bị che khuất bởi thành phần khác.

Trang đã index không đồng nghĩa video được index. Google cũng chỉ index tối đa một video trên mỗi trang.

### Lớp 4 — Video rich result và hiệu suất

Video indexing report theo dõi trang đã index có video được index hay không. Video rich result report kiểm tra các item VideoObject và lỗi liên quan đến structured data. Performance report theo dõi impressions, clicks và các chỉ số hiển thị.

Ba loại báo cáo trả lời ba câu hỏi khác nhau:

| Lớp | Câu hỏi | Công cụ |
|---|---|---|
| Page indexing | Trang có được Google index không? | Page indexing report, URL Inspection |
| Video indexing | Google có phát hiện và index video trên trang không? | Video indexing report, URL Inspection |
| Structured data validity | VideoObject có đáp ứng yêu cầu rich result không? | Video rich result report, Rich Results Test |
| Search performance | Video/page có impressions và clicks ra sao? | Performance report |

Không dùng một báo cáo để kết luận thay cho báo cáo khác.

## 2. Hiểu đúng Video indexing report

Video indexing report trong Search Console cho biết các trang đã được index có chứa video mà Google đã index hoặc chưa index, kèm lý do đối với các trường hợp không thành công.

### Hai trạng thái chính

| Trạng thái | Ý nghĩa |
|---|---|
| Video indexed | Google đã index trang và index được một video trên trang |
| No video indexed | Google phát hiện ít nhất một video trên trang nhưng không index được video nào |

Nếu trang chưa được index, trang đó không xuất hiện trong báo cáo. Nếu trang đã index nhưng Google không phát hiện video, trang cũng không xuất hiện trong báo cáo.

### Báo cáo đếm trang, không phải tổng số video duy nhất

Video indexing report không phải danh sách tổng số video duy nhất trên website. Các yếu tố làm tổng số khác với số video thực tế:

- Một trang có thể chứa nhiều video.
- Cùng một video có thể được nhúng trên nhiều trang.
- Google có thể không xác định được video trên một số trang.
- Trang chứa video có thể chưa được index hoặc là bản non-canonical.
- Google chỉ index tối đa một video trên mỗi trang.

Vì vậy, tổng Video indexed cộng No video indexed chỉ nên được dùng để ước lượng số trang đã index mà Google phát hiện có video.

### Đọc tổng số trang

Nếu tổng Video indexed + No video indexed thấp hơn nhiều so với số trang đã index có video, có hai hướng cần kiểm tra:

1. Google không index được các trang chứa video.
2. Google index trang nhưng không phát hiện video trên trang.

Nếu số No video indexed cao, vấn đề thường nằm ở khả năng index video, watch page, player, thumbnail hoặc media host hơn là khả năng index trang.

### Báo cáo chỉ bao gồm trang đã index

Trang bị noindex, blocked, non-canonical hoặc chưa được index sẽ không xuất hiện trong Video indexing report. Khi số lượng giảm, phải kiểm tra Page indexing report và URL Inspection trước khi kết luận video bị lỗi.

### Bộ lọc sitemap

Có thể lọc Video indexing report theo sitemap để xem những URL thuộc sitemap đã chọn mà Google đã index và phát hiện video.

Lưu ý:

- Bộ lọc áp dụng cho biểu đồ, tổng số, danh sách reason và dữ liệu xuất.
- Báo cáo chỉ hiển thị URL đã index và Google đã tìm thấy video.
- Bộ lọc không yêu cầu URL phải có video sitemap tag.
- URL có trong sitemap nhưng chưa index sẽ không xuất hiện.
- URL có trong sitemap thông thường, không có video tags, vẫn có thể xuất hiện nếu Google phát hiện video.

### Impression trong Video indexing report

Impressions trong Video indexing report được tổng hợp theo page. Cách tính có thể khác Performance report, tùy việc lọc theo Search Appearance, Search type, biểu đồ hay bảng. Không cộng hoặc đối chiếu trực tiếp các tổng số nếu chưa hiểu cách mỗi báo cáo tổng hợp dữ liệu.

## 3. Quy trình điều tra theo thứ tự

Khi một video không được index, hãy kiểm tra từ trang đến video rồi đến metadata. Thứ tự này giúp tránh sửa structured data trong khi nguyên nhân thật là trang không được index.

### Bước 1 — Xác định URL và phạm vi

Ghi lại:

- Watch page URL.
- Video ID hoặc tên video.
- Template và loại trang.
- Ngày phát hành hoặc ngày thay đổi player.
- Video URL và player URL.
- Thumbnail URL.
- Canonical URL.
- Các nguồn metadata đang dùng: HTML, VideoObject, video sitemap, OGP hoặc mRSS.

Chọn thêm một URL cùng template đang hoạt động bình thường để làm mẫu đối chiếu.

### Bước 2 — Kiểm tra trang đã index chưa

Trong URL Inspection, xem:

- URL có nằm trong Google index không?
- Google chọn canonical nào?
- Trang có robots.txt block hoặc noindex không?
- Trang có lỗi fetch hoặc yêu cầu đăng nhập không?
- Lần crawl gần nhất của trang là khi nào?

Nếu trang chưa index, giải quyết page indexing trước. Video không thể được index từ một watch page chưa được index.

### Bước 3 — Kiểm tra Google có phát hiện video không

Trong URL Inspection của indexed version hoặc Video indexing report:

- Có phần Video indexing không?
- Google có hiển thị video URL không?
- Có thumbnail URL không?
- Is on a watch page? được đánh giá Yes hay No?
- Video indexed hay No video indexed?

Nếu không có phần Video indexing, Google có thể chưa phát hiện video trên trang.

### Bước 4 — Kiểm tra rendered HTML

Dùng live test và screenshot:

- Player/container có xuất hiện khi tải trang không?
- Có phải click mới tạo iframe hoặc video element không?
- Player có vị trí và kích thước thực tế không?
- Player có bị popup, overlay hoặc banner che không?
- JavaScript có lỗi khi khởi tạo player không?

Live test chỉ cho biết Google có phát hiện video trên bản hiện tại; nó không cho biết video đã được index hay chưa.

### Bước 5 — Kiểm tra thumbnail và media

Kiểm tra riêng:

- Thumbnail URL có trả ảnh hợp lệ không?
- Googlebot và Googlebot Images có truy cập được không?
- URL có ổn định không?
- File video có định dạng được hỗ trợ không?
- Video host có công khai và phục vụ được nội dung không?
- CDN/WAF có chặn Googlebot hoặc giới hạn request không?

### Bước 6 — Đối chiếu metadata

So sánh:

- VideoObject.
- HTML video poster/src hoặc iframe src.
- Video sitemap.
- Open Graph.
- mRSS nếu đang dùng.

Các nguồn cần mô tả cùng một video bằng thông tin nhất quán.

### Bước 7 — Sửa, kiểm tra và theo dõi

- Sửa nguyên nhân ở template hoặc dữ liệu nguồn.
- Kiểm tra lại URL đại diện.
- Kiểm tra live URL và rendered HTML.
- Gửi yêu cầu index nếu phù hợp với page indexing.
- Request validation cho issue trong Video indexing report sau khi đã sửa tất cả trường hợp.
- Theo dõi sau khi Google crawl lại.

## 4. Lỗi: Video isn't on a watch page

### Ý nghĩa

Google không xem trang là watch page. Watch page có mục đích chính là cho người dùng xem một video cụ thể.

Ví dụ thường không được xem là watch page:

- Bài blog có video bổ sung cho phần chữ.
- Trang chi tiết sản phẩm có video 360 độ.
- Trang danh mục liệt kê nhiều video ngang hàng.
- Trang đánh giá phim có trailer nhúng.

### Cách kiểm tra

1. Xác định lý do chính khiến người dùng truy cập URL.
2. Kiểm tra video có phải nội dung chính không.
3. Xem player có nổi bật và nằm ở vị trí dễ thấy không.
4. Kiểm tra title và description có riêng cho video không.
5. Kiểm tra trang có nhiều nội dung hoặc nhiều video khác cạnh tranh vai trò chính không.
6. Xem trường Is on a watch page? trong thông tin video của Search Console nếu có.

### Cách khắc phục

- Tạo dedicated watch page nếu video có mục đích xem độc lập.
- Đặt một video chính làm trọng tâm.
- Đưa player lên vị trí dễ thấy trong HTML.
- Viết title và description riêng cho video.
- Giữ phần văn bản bổ trợ để giúp người xem hiểu nội dung, nhưng không để nội dung khác lấn át video.
- Nếu trang vốn là bài viết hoặc trang sản phẩm, chấp nhận vai trò video bổ trợ thay vì cố ép trang thành watch page.

Không phải mọi video trên website đều cần được index trong Video mode. Một trang bài viết hoặc sản phẩm vẫn có thể hữu ích trong kết quả tìm kiếm thông thường.

## 5. Lỗi: Cannot determine video position and size

### Ý nghĩa

Player không hiện diện trong trang tại thời điểm tải hoặc Google không xác định được vị trí/kích thước của player.

Trường hợp thường gặp:

- Trang chỉ hiển thị ảnh poster hoặc ảnh chụp player.
- Người dùng phải click mới tạo iframe.
- Player được chèn sau một tương tác.
- Player được tạo quá muộn bởi JavaScript.
- Container không có kích thước rõ ràng.

### Cách kiểm tra

- Mở live test và xem screenshot.
- Mở rendered HTML.
- Kiểm tra DOM có iframe, video, embed hoặc object không.
- Kiểm tra width/height hoặc CSS layout của container.
- Kiểm tra player có bị ẩn bằng display:none, visibility:hidden hoặc overlay không.
- Kiểm tra thứ tự DOM và vị trí player trong trang.

### Cách khắc phục

- Render player/container ngay khi trang tải.
- Không phụ thuộc click, swipe hoặc typing để tạo player.
- Cung cấp kích thước thực tế bằng width/height hoặc aspect-ratio.
- Đưa container lên gần phần đầu nội dung.
- Nếu dùng Media Source API, vẫn phải tạo HTML video container ngay cả khi API tải media thất bại.
- Đảm bảo player không bị lớp giao diện khác che khuất.

Nút Play vẫn có thể yêu cầu người dùng nhấn để phát video. Điều cần tránh là chỉ tạo ra chính player/container sau khi người dùng tương tác.

## 6. Lỗi: No video found on page

### Ý nghĩa

Trang đã được index nhưng Google không phát hiện video trên trang. Khi đó URL không xuất hiện trong Video indexing report.

Điều này khác với No video indexed:

| Tình trạng | Google đã phát hiện video? | Trang có trong Video indexing report? |
|---|---|---|
| No video found on page | Không | Không |
| No video indexed | Có | Có |
| Video indexed | Có | Có |

### Nguyên nhân có thể

- Player chỉ được tạo sau tương tác.
- Video được tải bằng URL fragment.
- HTML chỉ có ảnh đại diện.
- JavaScript lỗi hoặc bị chặn.
- Player nằm trong thành phần không được render.
- Không có video element hoặc iframe được nhận diện.
- Media API lỗi và container không được tạo.

### Cách xử lý

- Kiểm tra rendered HTML bằng URL Inspection.
- Dùng HTML element phổ biến như video, embed, iframe hoặc object.
- Không dựa vào URL fragment để tải video.
- Bảo đảm container vẫn được tạo khi media API gặp lỗi.
- Bổ sung VideoObject hoặc video sitemap để cung cấp metadata, nhưng không xem metadata là phương án thay thế player có thể phát hiện.

## 7. Lỗi: No thumbnail URL provided

### Ý nghĩa

Google không tìm thấy thumbnail được khai báo và cũng không thể tự tạo thumbnail từ video.

Thumbnail là thông tin cần thiết để video đủ điều kiện cho các tính năng video.

### Nguồn có thể cung cấp thumbnail

- VideoObject.thumbnailUrl.
- Video sitemap video:thumbnail_loc.
- mRSS media:thumbnail.
- Thuộc tính poster của HTML video.
- Open Graph og:video:image.

### Cách kiểm tra

- URL Inspection cho biết thumbnail URL nào Google nhận được.
- Kiểm tra HTML video poster.
- Kiểm tra VideoObject và video sitemap.
- Kiểm tra URL có trả ảnh thật không.
- Kiểm tra các nguồn có trỏ đến những ảnh khác nhau không.

### Cách khắc phục

- Khai báo thumbnailUrl trong VideoObject.
- Thêm video:thumbnail_loc trong video sitemap nếu dùng sitemap.
- Có thể khai báo poster trong video element.
- Dùng cùng một thumbnail URL cho cùng một video trên các nguồn metadata.
- Không dùng một thumbnail chung cho nhiều video khác nhau nếu nó làm Google nhầm các video là cùng một nội dung.

Nếu đã có thumbnail trong JSON-LD nhưng Google vẫn báo thiếu, kiểm tra xem HTML tag hoặc sitemap có đang khai báo một thumbnail URL khác cho cùng video không.

## 8. Lỗi thumbnail: format, size và transparency

### Unsupported thumbnail format

Google không hỗ trợ định dạng được khai báo hoặc phần mở rộng file không đúng với định dạng thật.

Các định dạng thumbnail được hỗ trợ theo hướng dẫn hiện hành:

- BMP.
- GIF.
- JPEG.
- PNG.
- WebP.
- SVG.
- AVIF.

Kiểm tra cả phần mở rộng URL, MIME type và nội dung file. Đừng đổi tên file .webp thành .jpg mà không chuyển đổi dữ liệu ảnh thật.

### Invalid thumbnail size

Thumbnail không đáp ứng kích thước tối thiểu.

Yêu cầu tối thiểu được Google công bố là 60 x 30 pixel; kích thước lớn hơn được khuyến nghị. Trong thực tế, nên cung cấp ảnh đủ lớn để hiển thị tốt ở nhiều kích thước và tỷ lệ.

Kiểm tra:

- Chiều rộng và chiều cao thực của ảnh.
- Ảnh có bị crop quá nhỏ không.
- URL có trả đúng file thumbnail không.
- CDN có trả một ảnh placeholder khác kích thước không.

### Thumbnail is transparent

Google yêu cầu ít nhất 80% pixel của thumbnail có alpha/transparency lớn hơn 250. Ảnh quá trong suốt có thể không hợp lệ cho video indexing.

Kiểm tra file ảnh thực tế, không chỉ xem preview. Một số công cụ thiết kế xuất PNG có alpha trong suốt dù ảnh trông như có nền trên giao diện chỉnh sửa.

### Invalid thumbnail

Đây là lỗi tổng quát khi thumbnail không hợp lệ vì nguyên nhân không nằm trong các nhóm cụ thể khác.

Kiểm tra:

- File có tồn tại không?
- URL có trả ảnh thật không?
- Định dạng có được hỗ trợ không?
- Kích thước có đạt yêu cầu không?
- Ảnh có quá trong suốt không?
- Nội dung có thực sự là thumbnail của video đó không?
- Googlebot và Googlebot Images có truy cập được không?

## 9. Lỗi: Thumbnail blocked by robots.txt

### Ý nghĩa

URL ảnh thumbnail bị chặn bởi robots.txt nên Google không thể crawl ảnh.

Lưu ý: thumbnail có thể nằm trên domain CDN hoặc image host khác với watch page. Kiểm tra robots.txt của đúng host chứa ảnh.

### Quy trình kiểm tra

1. Sao chép thumbnail URL từ Search Console.
2. Xác định hostname của URL.
3. Kiểm tra robots.txt của hostname đó.
4. Kiểm tra đường dẫn ảnh có khớp rule Disallow không.
5. Dùng Rich Results Test để kiểm tra khả năng crawl URL thumbnail khi phù hợp.
6. Nếu ảnh nằm trên nền tảng bên thứ ba, liên hệ đơn vị quản lý host.

### Cách khắc phục

- Cho phép Googlebot và Googlebot Images truy cập đường dẫn thumbnail.
- Không yêu cầu đăng nhập để tải ảnh.
- Kiểm tra firewall hoặc CDN rule có chặn crawler không.
- Nếu không thể mở URL cũ, cung cấp một thumbnail khác có thể truy cập.

Không cần mở toàn bộ thư mục ảnh nếu chỉ một đường dẫn cụ thể bị chặn. Điều chỉnh rule theo phạm vi cần thiết.

## 10. Lỗi: Thumbnail could not be reached

### Ý nghĩa

Google không thể tải thumbnail tại URL đã cung cấp. Theo mô tả của Search Console, lỗi này không nhất thiết do robots.txt.

Nguyên nhân có thể:

- Ảnh đã bị xóa hoặc di chuyển.
- URL chứa token đã hết hạn.
- Server yêu cầu authentication.
- CDN trả lỗi 403, 404, 410 hoặc lỗi máy chủ.
- URL redirect qua một chuỗi không ổn định.
- Host chỉ phục vụ ảnh cho một số user agent.
- Firewall hoặc WAF chặn request.

### Cách kiểm tra

- Mở URL trong cửa sổ không đăng nhập.
- Kiểm tra HTTP status và redirect.
- Kiểm tra response content-type.
- Kiểm tra URL có trả đúng file ảnh hay HTML lỗi.
- Kiểm tra token, cookie và chữ ký URL.
- Kiểm tra CDN/WAF logs nếu có.

### Cách khắc phục

- Dùng URL thumbnail công khai và ổn định.
- Không dùng signed URL có thời hạn ngắn cho metadata cần Google truy cập về sau.
- Sửa redirect hoặc lỗi phân phối ảnh.
- Cho phép Googlebot và Googlebot Images tải ảnh.
- Dùng URL riêng cho từng video.

## 11. Lỗi: Thumbnail could not be crawled due to hostload

### Ý nghĩa

Google ước tính host đang ở mức tải cao và không thể lấy thumbnail tại thời điểm crawl. Đây là dấu hiệu liên quan đến khả năng phục vụ request và tải máy chủ, không nhất thiết là file ảnh bị lỗi.

### Kiểm tra

- Tải CPU, memory và băng thông của image host.
- Số request đồng thời.
- Tỷ lệ 5xx, timeout và 429.
- CDN cache hit/miss.
- WAF/rate limit.
- Log request của Googlebot và Googlebot Images.
- Host có dùng chung tài nguyên với video streaming không.

### Cách xử lý

- Bảo đảm image host có đủ năng lực phục vụ crawler.
- Dùng CDN ổn định và cache thumbnail lâu dài.
- Tránh tạo lại thumbnail URL liên tục.
- Kiểm tra rate limit có quá chặt không.
- Giảm lỗi origin và cải thiện khả năng phục vụ khi tải tăng.
- Theo dõi log và thông báo crawl errors trong Search Console.

Không giải quyết lỗi hostload bằng cách chỉ đổi tên file ảnh. Cần xác định vì sao host không thể đáp ứng request.

## 12. Lỗi: Video not processed và Video not processed yet

Hai reason này có ý nghĩa khác nhau.

### Video not processed

Google phát hiện trang có video nhưng quyết định không index video. Một nguyên nhân cần kiểm tra là URL media không ổn định hoặc Google không thể xử lý nội dung video.

Kiểm tra:

- Video file URL có thay đổi liên tục không?
- URL có token hết hạn không?
- File có định dạng được hỗ trợ không?
- Host có cho Google fetch không?
- Watch page có đủ điều kiện không?
- Thumbnail có hợp lệ không?
- Có metadata mâu thuẫn giữa các nguồn không?

### Video not processed yet

Google đang xử lý video và chưa hoàn tất. Tài liệu Search Console khuyến nghị kiểm tra lại sau vài ngày.

Cách xử lý:

- Xác nhận URL video và thumbnail vẫn ổn định.
- Không thay URL liên tục trong thời gian xử lý.
- Kiểm tra host có phục vụ media bình thường không.
- Theo dõi lại sau vài ngày.
- Nếu trạng thái kéo dài bất thường, kiểm tra thêm các lỗi fetch, format, host và metadata.

Không thay đổi hàng loạt cấu trúc video chỉ vì trạng thái đang chờ xử lý. Trước tiên cần bảo đảm dữ liệu và URL ổn định.

## 13. Lỗi: Video not found on host service

### Ý nghĩa

Video ID hoặc URL video không còn tồn tại trên dịch vụ host, hoặc video nằm trong dịch vụ riêng tư mà Googlebot không thể truy cập.

### Nguyên nhân thường gặp

- Video bị xóa trên YouTube/Vimeo hoặc nền tảng host.
- Video ID trong iframe bị sai.
- Video chuyển sang private/unlisted theo cấu hình không cho crawler truy cập.
- Quyền embed bị giới hạn theo domain.
- Tài khoản host hết hạn hoặc bị khóa.
- URL player cũ không còn hoạt động.

### Cách kiểm tra

1. Mở video trực tiếp trên nền tảng host.
2. Kiểm tra video ID và trạng thái public/private.
3. Kiểm tra quyền embed trên domain website.
4. Kiểm tra iframe src hoặc player URL.
5. Kiểm tra video có bị gỡ vì chính sách hoặc bản quyền không.

### Cách khắc phục

- Cập nhật đúng video ID hoặc player URL.
- Mở quyền truy cập phù hợp nếu video cần được index.
- Nếu video đã bị gỡ, cập nhật watch page, sitemap và metadata.
- Không giữ VideoObject trỏ đến video không còn tồn tại.

## 14. Lỗi MRSS failure; try using schema.org instead

### Ý nghĩa

Website đang dùng mRSS (Media RSS) để mô tả video nhưng Google gặp lỗi xử lý thông tin đó.

### Cách xử lý

- Kiểm tra cấu trúc mRSS và các trường metadata.
- Đối chiếu thumbnail, title, description và video URL.
- Kiểm tra XML có hợp lệ và URL có truy cập được không.
- Cân nhắc dùng VideoObject theo Schema.org để mô tả video.
- Có thể dùng video sitemap nếu phù hợp với kiến trúc website.

Không nên đồng thời duy trì nhiều nguồn metadata mâu thuẫn. Nếu dùng mRSS, VideoObject và video sitemap, hãy tạo chúng từ cùng một nguồn dữ liệu chuẩn.

## 15. Thiếu Video URL hoặc nhiều URL bị gộp thành một video

### Missing video URL

Trong phần chi tiết video của Search Console, URL có thể hiển thị N/A nếu Google phát hiện trang có video nhưng không tìm thấy URL video hoặc player.

Cách xử lý:

- Khai báo VideoObject.contentUrl nếu có URL bytes thật.
- Khai báo VideoObject.embedUrl nếu dùng player.
- Bảo đảm HTML có URL trong video, source, iframe, embed hoặc object phù hợp.
- Thêm video:content_loc hoặc video:player_loc trong video sitemap.

Không dùng watch page URL làm contentUrl hoặc embedUrl.

### Multiple URLs for the same video

Google có thể tìm thấy nhiều URL và coi chúng là các nguồn trỏ đến cùng một video. Khi đó Google có thể kết hợp metadata từ các nguồn khác nhau, ví dụ lấy title từ URL này và thumbnail từ URL khác.

Nếu các URL thực sự đại diện cho cùng một video:

- Dùng title nhất quán.
- Dùng cùng thumbnail URL.
- Bảo đảm video URL trong VideoObject khớp HTML và sitemap.
- Tránh các nguồn metadata cũ hoặc stale.

Nếu các URL là những video khác nhau:

- Dùng video URL riêng cho từng video.
- Dùng thumbnail riêng cho từng video.
- Không tái sử dụng cùng ID hoặc thumbnail.
- Kiểm tra player và VideoObject có trỏ đúng video tương ứng không.

## 16. Phân biệt watch page, player, video file và thumbnail URL

Nhiều lỗi phát sinh vì các URL này bị gán nhầm.

| URL | Ý nghĩa | Thuộc tính tương ứng |
|---|---|---|
| Watch page URL | Trang HTML chứa player | Video sitemap loc |
| Player URL | URL của player cụ thể, thường là iframe src | VideoObject.embedUrl, video:player_loc |
| Video file URL | URL chứa bytes video thật hoặc stream | VideoObject.contentUrl, video:content_loc |
| Thumbnail URL | URL ảnh đại diện video | VideoObject.thumbnailUrl, video:thumbnail_loc |

### Ví dụ

~~~text
Watch page:
https://www.example.com/video/thay-loi-ro/

Player:
https://player.example.com/embed/video-123

Video file:
https://media.example.com/videos/video-123.mp4

Thumbnail:
https://cdn.example.com/thumbs/video-123.jpg
~~~

### Quy tắc kiểm tra

- Watch page phải là URL của trang người dùng truy cập.
- Player URL phải mở đúng player của video.
- Video file URL phải trỏ đến media bytes thật.
- Thumbnail URL phải trả ảnh đại diện của chính video đó.
- Các URL cần ổn định và truy cập được theo mục đích sử dụng.

## 17. Kiểm tra VideoObject, video sitemap và metadata nguồn

### VideoObject

Các property quan trọng của VideoObject:

| Property | Ý nghĩa |
|---|---|
| name | Tên video |
| thumbnailUrl | Thumbnail |
| uploadDate | Ngày video được xuất bản |
| contentUrl | URL media bytes thật |
| embedUrl | URL player |
| description | Mô tả video |
| duration | Thời lượng |

Nếu Search Console hiển thị thiếu video URL, hãy kiểm tra contentUrl hoặc embedUrl. Nếu thumbnail không có, kiểm tra thumbnailUrl và các nguồn khác.

### Video sitemap

Một entry video sitemap thường có:

- loc: URL watch page.
- video:thumbnail_loc: thumbnail.
- video:title: tiêu đề video.
- video:description: mô tả.
- video:content_loc hoặc video:player_loc: URL media hoặc player.

content_loc được khuyến nghị nếu có thể vì nó giúp Google fetch video file trực tiếp. Nếu không có content_loc, dùng player_loc phù hợp.

### HTML tags

Kiểm tra:

- video src hoặc source src.
- video poster.
- iframe src.
- embed src.
- object data.
- Các tag metadata liên quan đến video và thumbnail.

### Open Graph và mRSS

Google có thể lấy metadata từ Open Graph và mRSS. Nếu nhiều nguồn cùng mô tả một video, cần đồng bộ title, thumbnail và video URL.

### Một nguồn dữ liệu chuẩn

Tốt nhất là sinh HTML, VideoObject, video sitemap và OGP từ cùng một bản ghi video trong CMS. Không nhập tay từng nguồn riêng biệt vì dễ lệch URL hoặc title.

### Đọc nguồn metadata trong Search Console

Chi tiết video có thể cho biết Google lấy thông tin từ nguồn nào. Một số nguồn thường gặp:

| Nguồn hiển thị | Ý nghĩa |
|---|---|
| Structured data | Metadata lấy từ Schema.org VideoObject |
| Sitemap | Metadata lấy từ video sitemap |
| Open Graph Protocol | Metadata lấy từ OGP |
| HTML tag | Metadata lấy từ video, source, iframe, embed, object hoặc các tag ảnh |
| mRSS | Metadata lấy từ Media RSS |
| Google-rendered screenshot | Google xử lý video và tạo thumbnail từ nội dung video |
| Generated by Google | Google tự tạo thông tin từ file hoặc nội dung đã phát hiện |
| Provided by video hosting platform | Thumbnail hoặc thông tin do nền tảng host cung cấp |
| video tag poster attribute | Thumbnail lấy từ thuộc tính poster của HTML video |

Nếu nguồn không khớp với dữ liệu dự kiến, kiểm tra chính URL được Google nhận diện và vị trí metadata đang được khai báo. Search Console có thể dùng dữ liệu từ nhiều nguồn khác nhau cho cùng một video.

## 18. Kiểm tra khả năng fetch video file và hạ tầng host

Google có thể cố gắng fetch video file trong quá trình xử lý. Việc fetch thành công bytes video là điều kiện để bật một số tính năng như video previews và key moments. Tuy nhiên, không nên suy luận rằng video không thể xuất hiện trong Search chỉ vì một lần fetch file thất bại; Google có thể index video ngay cả khi không fetch thành công file video.

### Các điều kiện cần kiểm tra

- Video URL ổn định.
- File thuộc định dạng được hỗ trợ.
- Không dùng data URL.
- Không chặn video bytes bằng robots.txt hoặc noindex nếu cần các tính năng cần fetch.
- Không yêu cầu đăng nhập hoặc cookie riêng tư để tải media.
- CDN và media server có đủ năng lực.
- Watch page host và media host đều đáp ứng yêu cầu kỹ thuật.

### Kiểm tra HTTP và CDN

Với URL video và thumbnail, kiểm tra:

- DNS/TLS có hoạt động không?
- HTTP response có thành công không?
- Redirect có dẫn đến URL hợp lệ không?
- Content-Type có phù hợp không?
- WAF/rate limit có chặn crawler không?
- Token có hết hạn không?
- Host có timeout hoặc 5xx khi tải cao không?

Nếu video được phục vụ từ một CDN khác domain với watch page, cả hai host đều cần đủ tài nguyên và cho phép Google crawl theo yêu cầu.

### Hạn chế truy cập có kiểm soát

Nếu cần bảo vệ video, có thể xác minh Googlebot trước khi cung cấp URL media ổn định theo hướng dẫn Google. Không nên chỉ dựa vào user-agent string chưa xác thực để mở dữ liệu cho bất kỳ bot nào tự nhận là Googlebot.

## 19. URL Inspection: indexed version và live test

URL Inspection có hai góc nhìn khác nhau.

### Indexed version

Đây là dữ liệu từ phiên bản Google đã index gần nhất. Có thể xem:

- Page indexing status.
- Google-selected canonical.
- Video indexing status nếu Google đã phát hiện video.
- Video URL.
- Thumbnail URL.
- Lý do video không được index.
- Rendered/crawled page information trong phạm vi công cụ hỗ trợ.

Đây là nơi kiểm tra trạng thái video đã được Google ghi nhận trong index.

### Live test

Live test tải và kiểm tra URL hiện tại. Nó hữu ích để:

- Xác nhận player hiện diện trong rendered HTML.
- Xem screenshot Google-InspectionTool.
- Kiểm tra tài nguyên được tải và JavaScript output.
- Kiểm tra page availability và các lỗi có thể phát hiện hiện tại.

Nhưng live test **không xác nhận video đã được index hay chưa**. Nó chỉ báo liệu có phát hiện video trên bản live.

### Cách sử dụng kết hợp

1. Xem indexed version để hiểu trạng thái Google đang dùng.
2. Xem canonical và page indexing.
3. Chạy live test sau khi sửa.
4. So sánh rendered HTML và screenshot.
5. Nếu live test phát hiện video nhưng indexed version chưa có, chờ Google crawl lại.
6. Kiểm tra lại Video indexing report sau khi dữ liệu được cập nhật.

### Lưu ý về Last crawled

Trường Last crawled trong issue details là lần crawl trang, không phải lần Google fetch video file. Không dùng mốc này để kết luận video đã được xử lý lại vào thời điểm đó.

## 20. Phân biệt Video indexing report, Video rich result report và Performance report

### Video indexing report

Theo dõi:

- Trang đã index có video được index hay không.
- Reason khiến video không được index.
- Video URL và thumbnail URL được nhận diện.
- Watch page status.

Report này không chỉ kiểm tra VideoObject. Google có thể nhận diện video từ HTML, sitemap, OGP, mRSS hoặc nguồn khác.

### Video rich result report

Theo dõi tính hợp lệ của VideoObject structured data cho các tính năng rich result được hỗ trợ. Một item VideoObject hợp lệ không bảo đảm video đã được index. Ngược lại, một video có thể được index từ một trang dù website không có VideoObject đầy đủ, nếu Google phát hiện video bằng nguồn khác và các điều kiện index được đáp ứng.

### Performance report

Performance report cho biết impressions, clicks, CTR và position. Có thể dùng search type hoặc search appearance liên quan đến video để phân tích hiệu suất.

Không dùng performance để chẩn đoán trực tiếp lỗi crawl. Khi impressions giảm, kiểm tra thêm:

- Video indexing report.
- Page indexing.
- Query demand và mùa vụ.
- Thay đổi SERP.
- Canonical và nội dung.
- Search appearance.

### Bảng chọn công cụ

| Tình huống | Công cụ ưu tiên |
|---|---|
| Trang không được index | URL Inspection, Page indexing report |
| Trang index nhưng không thấy video | URL Inspection live test, rendered HTML |
| Video được phát hiện nhưng không index | Video indexing report |
| VideoObject invalid | Video rich result report, Rich Results Test |
| Thumbnail bị block | URL thumbnail, robots.txt, Rich Results Test crawl check |
| Video URL không truy cập được | Kiểm tra HTTP/CDN/host |
| Impressions video giảm | Performance report và Video indexing report |

## 21. Validation sau khi sửa lỗi

Khi đã sửa issue, có thể yêu cầu Search Console xác nhận bản sửa.

### Trước khi nhấn Validate fix

- Sửa tất cả instance của cùng issue.
- Kiểm tra nhiều URL trong cùng template.
- Kiểm tra các biến thể dữ liệu.
- Xác nhận live URL đã đúng.
- Đảm bảo URL không bị loại khỏi index ngoài ý muốn.

Nếu còn một URL bị lỗi, validation có thể dừng khi Google phát hiện instance đó.

### Các bước validation

1. Mở issue trong Video indexing report.
2. Kiểm tra các URL ví dụ.
3. Sửa toàn bộ trường hợp liên quan.
4. Nhấn Validate fix.
5. Theo dõi validation progress.
6. Nếu thất bại, mở See details để tìm URL còn lỗi.
7. Sửa các URL đó rồi bắt đầu validation mới sau khi chu kỳ hiện tại kết thúc.

### Thời gian validation

Google cho biết validation thường mất đến khoảng hai tuần nhưng có thể lâu hơn. Không nhấn Validate fix liên tục trong khi chu kỳ trước chưa kết thúc.

### Validation theo sitemap

Có thể tạo sitemap chỉ chứa nhóm URL quan trọng, gửi sitemap và lọc báo cáo theo sitemap trước khi yêu cầu validation. Cách này có thể giúp giới hạn phạm vi URL được kiểm tra. Tuy nhiên, nếu đã lọc theo sitemap, validation chỉ áp dụng cho các item trong sitemap đó tại thời điểm yêu cầu.

### Trạng thái validation

| Trạng thái | Ý nghĩa |
|---|---|
| Not started | Chưa có validation cho issue |
| Started | Đã bắt đầu kiểm tra |
| Looking good | Các URL đã kiểm tra đến thời điểm hiện tại không còn lỗi |
| Passed | Tất cả instance đã biết đã được xác nhận không còn lỗi |
| N/A | Google tự phát hiện lỗi đã hết mà không cần yêu cầu validation |
| Failed | Google vẫn tìm thấy instance còn lỗi |

Một URL không còn truy cập được có thể được ghi nhận ở trạng thái Other. Điều đó không nhất thiết có nghĩa nội dung video đã được sửa; cần xem URL còn tồn tại và có nên được index hay không.

## 22. Ví dụ thực hành: video không được index sau khi thay player

Một website có 1.200 watch page. Sau khi thay player, Video indexing report ghi nhận:

| Chỉ số | Trước thay đổi | Sau thay đổi |
|---|---:|---:|
| Trang đã index có video được phát hiện | 1.080 | 1.065 |
| Video indexed | 980 | 720 |
| No video indexed | 100 | 345 |
| Issue Cannot determine video position and size | 15 | 210 |
| Issue No thumbnail URL provided | 20 | 75 |
| Issue Video not processed yet | 30 | 45 |

Các số liệu giả định để minh họa quy trình điều tra, không phải benchmark của Google.

### Bước 1 — Khoanh vùng

- Tổng số trang được phát hiện video giảm nhẹ.
- Số No video indexed tăng rõ rệt.
- Issue player position/size tăng mạnh.
- Thumbnail issue cũng tăng sau release.

Đây là dấu hiệu thay đổi player có thể gây ảnh hưởng, nhưng vẫn cần kiểm tra URL cụ thể.

### Bước 2 — Kiểm tra indexed version

Chọn:

- Một URL có issue position/size.
- Một URL cùng template không lỗi.
- Một URL được cập nhật trong cùng release.
- Một URL không thuộc template thay đổi.

Kiểm tra canonical, Last crawled, Video URL và thumbnail URL.

### Bước 3 — Kiểm tra live test

Screenshot cho thấy player chỉ được tạo sau khi nhấn nút Play. HTML ban đầu chỉ có ảnh poster và nút kích hoạt.

Nguyên nhân: component mới chuyển việc tạo iframe vào event handler.

### Bước 4 — Kiểm tra thumbnail

Một số URL thumbnail mới chứa token hết hạn sau 15 phút. Google không thể truy cập ảnh khi crawl lại.

Nguyên nhân thứ hai: CDN tạo signed URL quá ngắn.

### Bước 5 — Sửa

- Render iframe/container ngay khi trang tải.
- Giữ kích thước player trong DOM.
- Không yêu cầu click để tạo player.
- Dùng thumbnail URL ổn định.
- Đồng bộ thumbnail trong VideoObject, video sitemap và poster.

### Bước 6 — Xác nhận

- Chạy live test và kiểm tra screenshot.
- Kiểm tra URL thumbnail không cần đăng nhập và không hết hạn nhanh.
- Chạy Rich Results Test cho VideoObject.
- Theo dõi Video indexing report sau khi Google crawl lại.
- Request validation cho các issue đã sửa.

Không đóng sự cố chỉ vì một URL mẫu đã hoạt động. Cần kiểm tra đủ cohort và các biến thể dữ liệu của template.

## 23. Checklist chẩn đoán và phòng ngừa

### Page indexing

- [ ] URL được liên kết nội bộ hoặc có trong sitemap.
- [ ] Không bị robots.txt chặn ngoài dự kiến.
- [ ] Không có noindex ngoài dự kiến.
- [ ] Không yêu cầu đăng nhập nếu nội dung được quảng bá là công khai.
- [ ] HTTP status và redirect đúng.
- [ ] Canonical trỏ đến URL chuẩn.
- [ ] Trang không phải duplicate bị Google chọn canonical khác.

### Video discovery và watch page

- [ ] Video là nội dung chính của watch page.
- [ ] Watch page đã được index và hoạt động tốt trong Search.
- [ ] Có một video chính rõ ràng.
- [ ] Player/container xuất hiện trong rendered HTML khi tải trang.
- [ ] Không cần click, swipe hoặc typing để tạo player.
- [ ] Player có vị trí và kích thước thực.
- [ ] Không bị popup hoặc overlay che khuất.
- [ ] Không dùng URL fragment để tải video.

### Thumbnail và metadata

- [ ] Có thumbnail URL.
- [ ] Định dạng và kích thước được hỗ trợ.
- [ ] Thumbnail không quá trong suốt.
- [ ] Googlebot và Googlebot Images truy cập được.
- [ ] URL thumbnail ổn định.
- [ ] Title, thumbnail và video URL nhất quán giữa HTML, VideoObject, sitemap, OGP và mRSS.
- [ ] VideoObject contentUrl/embedUrl trỏ đúng loại URL.

### Video host và media

- [ ] Video ID tồn tại và có thể truy cập.
- [ ] Host cho phép embed.
- [ ] Media URL ổn định.
- [ ] Định dạng video được hỗ trợ.
- [ ] Không dùng data URL.
- [ ] CDN/WAF không chặn crawler.
- [ ] Host và streaming server có đủ năng lực phục vụ.

### Sau khi sửa

- [ ] Live test xác nhận player và thumbnail hiện tại.
- [ ] URL Inspection indexed version được kiểm tra sau crawl lại.
- [ ] Video indexing report cập nhật.
- [ ] Validation được yêu cầu sau khi sửa tất cả instance.
- [ ] Search performance được theo dõi riêng.
- [ ] Test hồi quy được thêm vào CI hoặc crawler nội bộ.

## 24. Bài tập tự kiểm tra

Một website có 2.400 trang đã index và có video. Search Console ghi nhận:

- Video indexed: 1.500 trang.
- No video indexed: 300 trang.
- 600 trang không xuất hiện trong Video indexing report.
- Trong 300 trang No video indexed, có 170 trang báo Cannot determine video position and size, 60 trang báo Thumbnail could not be reached, 40 trang báo Video isn't on a watch page và 30 trang báo Video not processed yet.
- Một số URL trong 600 trang không xuất hiện có canonical trỏ sang trang khác.

Hãy tự trả lời:

1. Vì sao không thể kết luận website có đúng 1.800 video?
2. 600 trang không xuất hiện cần được điều tra theo những hướng nào?
3. Cần làm gì với 170 trang player position/size?
4. Cần kiểm tra gì với 60 thumbnail không truy cập được?
5. 40 trang không phải watch page có nhất thiết phải sửa không?
6. Nên xử lý 30 trang Video not processed yet thế nào?
7. Khi nào dùng Video rich result report và khi nào dùng Video indexing report?

### Gợi ý tự đối chiếu

- 1.800 là số trang có video được phát hiện trong báo cáo, không phải số video duy nhất. Báo cáo chỉ bao gồm trang đã index và tối đa một video được index trên mỗi trang.
- 600 URL có thể chưa được index, là duplicate/non-canonical hoặc Google chưa phát hiện video. Kiểm tra Page indexing và URL Inspection.
- Player position/size cần được render ngay khi tải, không chờ click; cung cấp kích thước thực và kiểm tra screenshot.
- Thumbnail cần kiểm tra URL, HTTP response, authentication, token hết hạn, CDN và robots.txt.
- Nếu video chỉ bổ trợ cho bài viết hoặc trang sản phẩm, không cần ép trang thành watch page; cân nhắc dedicated watch page khi video có nhu cầu xem độc lập.
- Video not processed yet có thể đang được xử lý; giữ URL ổn định và kiểm tra lại sau vài ngày.
- Video indexing report theo dõi trạng thái video trên indexed pages; Video rich result report kiểm tra tính hợp lệ của VideoObject.

## 25. Ghi nhớ

- Google chỉ index video từ watch page đã được index.
- Trang đã index không có nghĩa video trên trang đã được index.
- Video indexing report chỉ bao gồm trang đã index mà Google phát hiện có video.
- Report đếm trang có video được phát hiện, không phải tổng số video duy nhất.
- Không có phần Video indexing trong URL Inspection có thể nghĩa là Google chưa phát hiện video.
- Live test chỉ báo video có được phát hiện trên bản live, không báo trạng thái video indexing.
- Last crawled trong issue details là ngày crawl trang, không phải ngày fetch video.
- Các reason cần kiểm tra riêng: watch page, player position/size, thumbnail, hostload, processing, host service và metadata.
- Thumbnail và video URL cần ổn định; các nguồn metadata phải nhất quán.
- Google cần fetch video bytes cho video previews và key moments, nhưng một lần fetch file thất bại không tự động chứng minh video không thể xuất hiện trong Search.
- Video indexing report khác Video rich result report và Performance report.
- Chỉ yêu cầu validation sau khi đã sửa tất cả instance và cần chờ chu kỳ kiểm tra hoàn tất.

## Tài liệu tham khảo

Các reason và giao diện Search Console có thể thay đổi. Khi xử lý sự cố thực tế, đối chiếu trực tiếp tài liệu hiện hành:

1. [Google Search Console Help: Video indexing report](https://support.google.com/webmasters/answer/9495631) — trạng thái, reason, giới hạn báo cáo, thông tin video và validation.
2. [Google Search Console Help: URL Inspection tool](https://support.google.com/webmasters/answer/9012289) — indexed version, live test, rendered page và giới hạn kiểm tra video.
3. [Google Search Central: Video SEO best practices](https://developers.google.com/search/docs/appearance/video) — điều kiện phát hiện, index, thumbnail, media URL, player và video host.
4. [Google Search Central: Video sitemaps and alternatives](https://developers.google.com/search/docs/crawling-indexing/sitemaps/video-sitemaps) — video sitemap, content_loc, player_loc và khả năng truy cập.
5. [Google Search Central Blog: Announcing the Video indexing report](https://developers.google.com/search/blog/2022/07/video-indexing-report) — phân biệt Video indexing report với Video rich result report và cách kiểm tra video theo URL.
