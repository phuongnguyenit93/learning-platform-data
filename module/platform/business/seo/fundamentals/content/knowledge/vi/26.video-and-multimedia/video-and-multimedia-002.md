# Thiết kế trang xem video và vai trò của video trong nội dung chính

Một website có thể chứa video ở nhiều nơi: video hướng dẫn trong bài blog, video giới thiệu sản phẩm, video đánh giá, bản tin, buổi phát trực tiếp hoặc thư viện nhiều video. Tuy nhiên, không phải trang nào có trình phát video cũng là trang xem video theo cách Google Search định nghĩa. Điều quyết định là mục đích chính của trang và vai trò của video đối với nhu cầu người dùng.

Trang xem video (watch page) được thiết kế chủ yếu để người dùng xem một video cụ thể. Người dùng truy cập trang vì muốn xem nội dung video đó; player là thành phần chính, nổi bật và dễ tiếp cận. Ngược lại, trong một bài viết phân tích, trang sản phẩm hoặc trang danh mục, video có thể chỉ là nội dung bổ trợ cho phần chữ và các thông tin khác. Hai mô hình này cần cách tổ chức trang, nội dung, player và chiến lược SEO khác nhau.

Google nêu rõ rằng video phải nằm trên một watch page được index và bản thân trang phải hoạt động tốt trong Search trước khi video được xem xét để index. Việc một trang đã được index không có nghĩa video trên trang cũng được index. Vì vậy, thiết kế watch page cần kết hợp mục đích nội dung, trải nghiệm xem, khả năng Google phát hiện player, metadata, thumbnail, URL media ổn định và khả năng theo dõi trong Search Console.

Bài học này hướng dẫn cách quyết định khi nào nên tạo watch page riêng, cách đặt video làm nội dung chính, cách tổ chức phần nội dung hỗ trợ, lựa chọn player, triển khai metadata và video sitemap, tối ưu trải nghiệm đa thiết bị, xử lý video nhúng từ nền tảng bên thứ ba và chẩn đoán tình trạng lập chỉ mục video.

Sau bài học này, người học có thể:

- Phân biệt trang xem video với trang chỉ có video bổ trợ.
- Xác định ý định tìm kiếm và quyết định có nên tạo watch page riêng.
- Thiết kế bố cục trong đó một video cụ thể là nội dung chính.
- Tổ chức title, description, transcript, chapter và thông tin tác giả/nhà xuất bản.
- Chọn player HTML5, iframe hoặc nền tảng video bên thứ ba phù hợp.
- Bảo đảm Google phát hiện được video trong HTML đã render.
- Phân biệt watch page URL, player URL, video file URL và thumbnail URL.
- Tạo VideoObject, video sitemap và metadata nhất quán.
- Tối ưu thumbnail, khả năng truy cập, hiệu năng và responsive layout.
- Theo dõi Video indexing report, URL Inspection và hiệu suất tìm kiếm video.
- Xử lý lỗi thường gặp và lập checklist trước/sau khi phát hành watch page.

## 1. Trang có video và trang xem video khác nhau thế nào?

### Trang có video

Trang có video là bất kỳ trang nào nhúng hoặc liên kết đến một video. Video có thể giúp giải thích nội dung, minh họa sản phẩm, bổ sung bằng chứng hoặc tăng mức độ tương tác.

Ví dụ:

- Bài blog hướng dẫn chọn máy lọc nước có một video minh họa.
- Trang sản phẩm có video quay 360 độ để xem thiết kế.
- Bài đánh giá phim nhúng trailer.
- Trang danh mục hiển thị nhiều video cùng cấp độ nổi bật.
- Trang tin có một video bổ sung cho bài viết dài.

Trong các trường hợp này, người dùng có thể truy cập trang chủ yếu để đọc bài, so sánh sản phẩm hoặc duyệt danh mục. Video là một phần của trải nghiệm nhưng không phải lý do chính khiến người dùng đến trang.

### Watch page

Watch page là trang có mục đích chính là cho người dùng xem một video cụ thể. Người dùng truy cập URL đó chủ yếu để xem video, không phải để đọc một bài viết khác rồi tình cờ gặp video.

Ví dụ:

- Trang xem một video hướng dẫn cụ thể.
- Trang phát một tập chương trình.
- Trang xem video tin tức.
- Trang highlight một trận đấu hoặc sự kiện.
- Trang phát lại một đoạn video sự kiện.

### So sánh nhanh

| Tiêu chí | Trang có video bổ trợ | Watch page |
|---|---|---|
| Mục đích chính | Đọc, tìm hiểu, mua hàng hoặc duyệt nội dung | Xem một video cụ thể |
| Vai trò video | Bổ sung cho nội dung khác | Nội dung chính |
| Player | Có thể nằm trong phần nội dung | Nổi bật, dễ thấy và dễ phát |
| Nội dung chữ | Có thể là phần trọng tâm | Giải thích, tóm tắt và hỗ trợ video |
| Số video | Có thể có nhiều video | Nên tập trung một video chính |
| Tiềm năng Video Search | Không mặc nhiên đủ điều kiện | Có thể đủ điều kiện nếu đáp ứng các yêu cầu khác |
| Ví dụ | Trang sản phẩm có video 360 độ | Trang riêng để xem video giới thiệu sản phẩm |

Google không xem một trang là watch page chỉ vì trang có VideoObject hoặc một iframe. Mục đích chính của trang và vị trí, khả năng hiển thị của video vẫn rất quan trọng.

## 2. Xác định ý định tìm kiếm trước khi tạo watch page

Không nên tạo một URL riêng cho mọi video chỉ vì muốn có thêm trang để Google index. Trước tiên, cần hiểu người dùng tìm gì và họ mong đợi trải nghiệm nào.

### Ý định xem video

Người dùng muốn xem một video hoặc một nội dung nghe nhìn cụ thể:

- Xem cách thay lõi lọc nước.
- Xem toàn bộ buổi phỏng vấn.
- Xem video hướng dẫn cài đặt thiết bị.
- Xem highlight sự kiện.
- Xem lại buổi livestream.

Với ý định này, watch page riêng thường phù hợp vì trang có thể tập trung vào một video và cung cấp player, mô tả, transcript, chapter cùng nội dung liên quan.

### Ý định đọc hoặc so sánh

Người dùng có thể muốn:

- So sánh thông số của nhiều sản phẩm.
- Đọc đánh giá chi tiết.
- Tìm câu trả lời bằng văn bản.
- Xem bảng giá hoặc chính sách.
- Duyệt danh sách nhiều video.

Trong trường hợp đó, video thường nên hỗ trợ trang hiện có. Tạo một watch page riêng chỉ hợp lý khi video có giá trị độc lập và đáp ứng một nhu cầu xem cụ thể.

### Câu hỏi quyết định

Trước khi tạo watch page, hãy trả lời:

1. Nếu bỏ phần văn bản hỗ trợ, người dùng vẫn hiểu lý do truy cập trang và có thể xem nội dung chính không?
2. Nếu bỏ video, trang còn đáp ứng đầy đủ mục đích tìm kiếm không?
3. Người dùng có mong đợi một player nổi bật ngay khi mở URL không?
4. Video có một chủ đề, tiêu đề và nội dung đủ khác biệt để có URL riêng không?
5. Trang có thể cung cấp thêm giá trị thực tế ngoài việc nhúng một player trống không?

Nếu video là lý do chính khiến người dùng truy cập, watch page có thể phù hợp. Nếu người dùng chủ yếu cần thông tin sản phẩm, bài viết hoặc danh mục, hãy giữ video ở vai trò bổ trợ.

## 3. Quyết định kiến trúc: watch page riêng hay nhúng trong trang hiện có?

### Khi nên tạo watch page riêng

Tạo một trang riêng khi:

- Video có chủ đề và mục đích xem độc lập.
- Video có thể đáp ứng một truy vấn tìm kiếm cụ thể.
- Có thể viết title, description và phần giới thiệu riêng cho video.
- Có thumbnail, player và URL media ổn định.
- Đội ngũ có thể duy trì trang khi video thay đổi hoặc hết hạn.
- Nội dung video đủ giá trị để người dùng truy cập trực tiếp.

Ví dụ: một khóa học có video “Cách lắp đặt máy lọc nước tại nhà” dài 12 phút. Trang watch page có thể tập trung vào video đó, kèm tóm tắt, danh sách dụng cụ, transcript và các bước thực hiện.

### Khi nên giữ video trong trang hiện có

Không cần tạo watch page riêng nếu:

- Video chỉ là một góc quay bổ sung cho trang sản phẩm.
- Video là trailer nằm trong bài đánh giá phim.
- Video chỉ minh họa một đoạn trong bài hướng dẫn dài.
- Trang danh mục có nhiều video cùng mức độ nổi bật.
- Video không có nội dung độc lập hoặc không có nhu cầu xem riêng.

Trang hiện có vẫn có thể xuất hiện dưới dạng kết quả văn bản hoặc kết quả hình ảnh có dấu video nếu đáp ứng các điều kiện tương ứng. Không phải video bổ trợ nào cũng cần chuyển thành watch page.

### Có thể dùng cùng một video ở hai nơi không?

Có thể đặt cùng một video trên watch page và một trang khác như bài viết hoặc trang sản phẩm. Khi đó:

- Watch page tập trung vào việc xem video.
- Trang bài viết/sản phẩm dùng video để bổ sung thông tin.
- Mỗi URL có title, nội dung và mục đích riêng.
- Canonical phải phản ánh đúng quan hệ giữa các URL, không tự động canonical tất cả về watch page.
- Không tạo hai watch page gần như giống hệt chỉ khác URL.

Nếu cùng video được nhúng trên nhiều URL, Google có thể chọn một trang phù hợp hơn để index video. Hãy thiết kế URL chính rõ ràng và liên kết nội bộ nhất quán.

## 4. Thiết kế cấu trúc một watch page

Một watch page tốt giúp người dùng nhanh chóng nhận ra họ đang xem video nào, nội dung gì, thời lượng bao lâu và có thể tìm phần cần xem ở đâu.

### Bố cục cơ bản

~~~text
Header / điều hướng website
        |
Breadcrumb
        |
Tiêu đề riêng của video
Mô tả ngắn
        |
Player video chính
        |
Thông tin video
- Người tạo / đơn vị xuất bản
- Ngày đăng / thời lượng
- Phụ đề / transcript
        |
Chapters / các mốc nội dung
        |
Nội dung hỗ trợ
- Tóm tắt
- Tài liệu liên quan
- Hướng dẫn hoặc nguồn tham khảo
        |
Video liên quan / bước tiếp theo
        |
Footer
~~~

Đây là cấu trúc tham khảo. Có thể thay đổi thứ tự tùy loại video, nhưng player chính phải nổi bật và người dùng không phải tìm kiếm lâu mới thấy nội dung họ đến để xem.

### Một video chính trên một trang

Google Video indexing report chỉ index tối đa một video trên mỗi trang. Nếu trang có nhiều video, Google có thể chọn một video để hiển thị trong báo cáo. Vì vậy:

- Dùng một video chính rõ ràng cho watch page.
- Các video liên quan nên được đặt ở vị trí phụ.
- Không làm nhiều player cạnh tranh sự chú ý ngang nhau.
- Nếu mỗi video có ý định xem riêng, cân nhắc tạo URL riêng cho từng video.

### Title và H1 riêng cho video

Title và H1 cần mô tả chính xác video, không dùng một tiêu đề chung cho hàng trăm URL.

Ví dụ:

- Tốt: “Cách thay lõi lọc nước RO tại nhà trong 5 bước”.
- Chung chung: “Video hướng dẫn”.
- Không phù hợp: “Máy lọc nước tốt nhất 2026” nếu video chỉ hướng dẫn thay lõi.

Title nên phản ánh nội dung người dùng thực sự nhìn thấy trong video. Không nhồi từ khóa hoặc hứa hẹn điều video không cung cấp.

### Mô tả riêng

Description nên trả lời:

- Video giải quyết vấn đề gì?
- Người xem sẽ học hoặc nhìn thấy điều gì?
- Video dành cho đối tượng nào?
- Có điều kiện hoặc chuẩn bị nào cần biết trước không?

Không sao chép cùng một mô tả cho tất cả video trong thư viện.

## 5. Đặt video làm nội dung chính

### Player cần nổi bật

Người dùng nên nhận ra player là phần trọng tâm ngay khi mở trang. Với watch page, video thường nên xuất hiện ở vùng đầu trang hoặc gần đầu nội dung, có kích thước đủ lớn và không bị các khối quảng cáo, popup hoặc banner che khuất.

Không có một kích thước pixel bắt buộc áp dụng cho mọi thiết bị. Hãy thiết kế theo chiều rộng nội dung, tỷ lệ khung hình và kích thước màn hình. Trên mobile, player phải vừa viewport, không gây tràn ngang hoặc buộc người dùng phóng to.

### Không đặt video sau nhiều bước tương tác

Nếu trang chỉ hiển thị một ảnh giả player và yêu cầu người dùng click mới tạo iframe hoặc video element, Google có thể không xác định được vị trí và kích thước video khi tải trang.

Đối với watch page cần được Google phát hiện:

- Player hoặc container video cần có trong HTML đã render khi trang tải.
- Không phụ thuộc swipe, click hoặc nhập liệu để tạo video element.
- Không che player bằng overlay khiến video không thể được nhìn thấy.
- Nếu dùng JavaScript để tạo player, xác minh player xuất hiện trong rendered HTML bằng URL Inspection.

Nút Play là hành vi phát video bình thường. Điều cần tránh là yêu cầu người dùng tương tác mới tải hoặc tạo ra chính player/container mà crawler cần phát hiện.

### Vị trí và kích thước

Google có thể báo “Cannot determine video position and size” nếu player không hiện diện khi trang được tải, thường gặp khi trang chỉ có ảnh đại diện player và chờ click mới tải video. Để hạn chế:

- Render container video ở kích thước thực tế.
- Cung cấp width/height hoặc aspect ratio.
- Đảm bảo player ở vị trí dễ nhìn.
- Không đặt video dưới một lớp nội dung che phủ.
- Kiểm tra cả raw HTML và rendered HTML.

## 6. Nội dung hỗ trợ quanh video

Video là nội dung chính nhưng watch page vẫn cần đủ ngữ cảnh để người dùng và công cụ tìm kiếm hiểu video nói về điều gì.

### Phần tóm tắt

Tóm tắt ngắn giúp người dùng quyết định có nên xem. Nên nêu:

- Vấn đề video giải quyết.
- Các nội dung chính.
- Kết quả hoặc kiến thức người xem nhận được.
- Những giới hạn, điều kiện hoặc lưu ý quan trọng.

Tóm tắt phải dựa trên video thật, không viết một đoạn SEO chung không phản ánh nội dung.

### Transcript

Transcript là bản văn bản của lời thoại hoặc nội dung được nói trong video. Nó giúp:

- Người dùng tìm thông tin cụ thể mà không phải xem lại toàn bộ video.
- Người khiếm thính hoặc người không thể bật âm thanh tiếp cận nội dung.
- Người dùng đọc trên môi trường không tiện phát video.
- Đội ngũ biên tập kiểm tra tính chính xác và tái sử dụng nội dung có trách nhiệm.

Transcript nên đúng với video, có người nói nếu cần, dấu câu dễ đọc và phân đoạn hợp lý. Không tự tạo lời thoại hoặc bổ sung nội dung không có trong video.

### Phụ đề và caption

Phụ đề giúp người xem hiểu video trong môi trường không bật âm thanh và hỗ trợ người dùng khiếm thính. Với video nhiều ngôn ngữ, cung cấp track phụ đề phù hợp thay vì chỉ dùng một bản tự động chưa kiểm tra.

Transcript và caption không hoàn toàn giống nhau:

- Caption thường đồng bộ theo thời gian phát và có thể mô tả âm thanh quan trọng.
- Transcript là bản văn bản liên tục hoặc phân đoạn, không nhất thiết đồng bộ từng thời điểm.

### Chapters và mốc thời gian

Chapters giúp người xem chuyển nhanh đến phần cần thiết. Mỗi mốc nên:

- Có nhãn mô tả nội dung.
- Đúng thời điểm bắt đầu.
- Theo thứ tự thời gian.
- Trỏ đến đúng vị trí trong video.

Không tạo mốc thời gian giả chỉ để tăng khả năng xuất hiện key moments.

### Tài liệu và nguồn liên quan

Nếu video hướng dẫn một thao tác, có thể kèm:

- Danh sách công cụ hoặc vật liệu.
- Tài liệu tải về.
- Hướng dẫn từng bước.
- Cảnh báo an toàn hoặc điều kiện thực hiện.
- Nguồn tham khảo.

Phần hỗ trợ phải bổ sung giá trị và không làm mất trọng tâm video.

## 7. Thiết kế cho khả năng truy cập và trải nghiệm người xem

### Điều khiển player

Player nên hỗ trợ:

- Play/pause.
- Âm lượng.
- Thanh tiến trình.
- Toàn màn hình.
- Phụ đề.
- Tốc độ phát nếu phù hợp.
- Điều hướng bằng bàn phím.

Nút điều khiển cần có nhãn dễ hiểu và trạng thái rõ ràng. Không chỉ dựa vào màu sắc để truyền đạt trạng thái.

### Không tự động phát âm thanh

Autoplay có âm thanh có thể làm người dùng giật mình và gây trải nghiệm kém. Thông thường nên để người dùng chủ động phát video. Nếu có autoplay preview, phải tắt tiếng theo chính sách trình duyệt và cung cấp điều khiển rõ ràng.

SEO không yêu cầu video phải tự phát. Điều quan trọng là player và video có thể được phát hiện, truy cập và sử dụng.

### Phụ đề và bản dịch

Với khán giả ở nhiều thị trường:

- Cung cấp phụ đề đúng ngôn ngữ.
- Dùng bản dịch đã được kiểm tra.
- Không gắn nhãn ngôn ngữ sai.
- Giữ title và description phù hợp với phiên bản video.
- Nếu video được lồng tiếng hoặc biên tập thành phiên bản riêng, mô tả đúng nội dung của từng phiên bản.

### Giảm rào cản truy cập

Không yêu cầu tài khoản nếu video được quảng bá là nội dung công khai. Nếu video có paywall hoặc yêu cầu đăng nhập, cần thiết kế quyền truy cập minh bạch và triển khai structured data cho nội dung trả phí theo hướng dẫn phù hợp.

## 8. Chọn player và cách nhúng video

### HTML5 video

Nếu website kiểm soát file media, có thể dùng phần tử video HTML:

~~~html
<video
  controls
  width="1280"
  height="720"
  poster="https://cdn.example.com/thumbs/thay-loi-ro.jpg">
  <source
    src="https://cdn.example.com/videos/thay-loi-ro.mp4"
    type="video/mp4">
  Trình duyệt của bạn không hỗ trợ phát video.
</video>
~~~

Ưu điểm:

- Kiểm soát giao diện và metadata.
- Có thể cung cấp poster và nhiều định dạng source.
- Dễ quản lý player container trong HTML.
- Có thể tích hợp caption track.

Nhược điểm:

- Website phải quản lý lưu trữ, phân phối, encoding và băng thông.
- Cần xử lý adaptive streaming, tương thích thiết bị và bảo vệ nội dung.
- Cần bảo đảm URL file media có thể được Google fetch nếu muốn hỗ trợ các tính năng cần đọc video bytes.

### Iframe từ nền tảng bên thứ ba

Ví dụ nhúng player của nền tảng video:

~~~html
<iframe
  src="https://www.youtube.com/embed/VIDEO_ID"
  title="Cách thay lõi lọc nước RO"
  width="1280"
  height="720"
  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
  allowfullscreen>
</iframe>
~~~

Ưu điểm:

- Nhà cung cấp xử lý lưu trữ, encoding và phân phối.
- Có sẵn player, analytics và công cụ quản lý video.
- Giảm gánh nặng hạ tầng media cho website.

Nhược điểm:

- Ít quyền kiểm soát player và trải nghiệm.
- Có thể tải thêm script, cookie hoặc request bên thứ ba.
- Khả năng Google fetch video file phụ thuộc nhà cung cấp.
- Video có thể được index trên trang của nền tảng và trên watch page của website nếu cả hai đáp ứng điều kiện.

Nếu nhúng player bên thứ ba trên watch page của riêng website, vẫn nên cung cấp VideoObject và có thể đưa trang vào video sitemap. Kiểm tra nhà cung cấp có cho Google fetch video file để hỗ trợ video previews và key moments hay không.

### Không dùng fragment để tải video

Không thiết kế cơ chế mà video chỉ được xác định bằng fragment URL như #video=123. Google Search nhìn chung không dùng URL fragment để phát hiện video. Hãy dùng URL tài nguyên hoặc player rõ ràng trong HTML và metadata.

### Media Source API và player JavaScript

Nếu dùng Media Source Extensions hoặc một player JavaScript:

- HTML video container phải được render ngay cả khi media API gặp lỗi.
- Không phụ thuộc click để tạo container.
- Bảo đảm player có kích thước và vị trí rõ ràng.
- Xác minh trong rendered HTML của URL Inspection.
- Cung cấp metadata và URL video phù hợp để Google hiểu nội dung.

## 9. Phân biệt bốn URL liên quan đến video

Một video thường có nhiều URL khác nhau. Nhầm lẫn chúng có thể làm structured data hoặc video sitemap sai.

| Loại URL | Ý nghĩa | Vị trí sử dụng |
|---|---|---|
| Watch page URL | Trang HTML người dùng truy cập để xem video | URL canonical của trang; video sitemap dùng trong loc |
| Player URL | URL của player cụ thể, thường là src của iframe | VideoObject.embedUrl; video sitemap dùng player_loc |
| Video file URL | URL chứa bytes thực tế của video hoặc stream | VideoObject.contentUrl; video sitemap dùng content_loc |
| Thumbnail URL | URL ảnh đại diện của video | VideoObject.thumbnailUrl; video sitemap dùng thumbnail_loc |

Ví dụ:

~~~text
Watch page:
https://www.example.com/video/thay-loi-ro/

Player:
https://player.example.com/embed/video-123

Video file:
https://media.example.com/video-123/master.mp4

Thumbnail:
https://cdn.example.com/thumbnails/video-123.jpg
~~~

### Watch page URL

Đây là URL của trang có player và nội dung hỗ trợ. Người dùng nhấp kết quả tìm kiếm sẽ đến trang này.

### Player URL

Đây là URL mở player cho video cụ thể, thường nằm trong thuộc tính src của iframe. Nó không phải URL trang watch page.

### Video file URL

Đây là URL trả về bytes media thật, ví dụ MP4 hoặc stream playlist. Không đặt URL watch page vào contentUrl.

### Thumbnail URL

Đây là URL ảnh đại diện video. URL phải ổn định, duy nhất cho video và truy cập được bởi Googlebot cùng Googlebot Images.

## 10. Thiết kế thumbnail cho watch page

Thumbnail vừa là hình đại diện trên trang vừa là một phần metadata quan trọng cho video search.

### Thumbnail cần có chất lượng tốt

- Thể hiện đúng nội dung video.
- Có chủ thể rõ ràng.
- Dễ nhận biết ở kích thước nhỏ.
- Không dùng ảnh mờ, ảnh lỗi hoặc ảnh không liên quan.
- Không dùng logo thay cho hình đại diện nếu logo không thể hiện nội dung video.
- Không đặt chữ quá nhỏ hoặc thông tin gây hiểu nhầm.

### Yêu cầu kỹ thuật

Theo hướng dẫn Google hiện hành:

- Định dạng hỗ trợ gồm BMP, GIF, JPEG, PNG, WebP, SVG và AVIF.
- Kích thước tối thiểu là 60 x 30 pixel; kích thước lớn hơn được khuyến nghị.
- Ảnh phải truy cập được bởi Googlebot và Googlebot Images.
- Không chặn thumbnail bằng robots.txt hoặc yêu cầu đăng nhập.
- URL thumbnail phải ổn định.
- Ít nhất 80% pixel phải có alpha (transparency) lớn hơn 250; thumbnail quá trong suốt không hợp lệ.

Không dùng URL có chữ ký hoặc token hết hạn quá nhanh nếu Google không thể tải ảnh trong lần crawl sau.

### Nhất quán giữa các nguồn

Nếu cùng một video được mô tả trong HTML, VideoObject, video sitemap và Open Graph, hãy dùng cùng thumbnail URL. Tránh trường hợp poster trỏ một ảnh, JSON-LD trỏ ảnh khác và sitemap trỏ ảnh cũ.

## 11. VideoObject và metadata cho watch page

VideoObject giúp mô tả video bằng dữ liệu có cấu trúc. Nó hỗ trợ Google hiểu tên, thumbnail, ngày tải lên và các thuộc tính liên quan.

### Các property bắt buộc cho Google VideoObject

| Property | Ý nghĩa |
|---|---|
| name | Tên video, duy nhất và mô tả đúng nội dung |
| thumbnailUrl | URL ảnh thumbnail riêng của video |
| uploadDate | Ngày giờ video được xuất bản lần đầu, định dạng ISO 8601 |

### Property nên có khi phù hợp

| Property | Ý nghĩa |
|---|---|
| description | Mô tả nội dung video |
| duration | Thời lượng theo ISO 8601, ví dụ PT12M30S |
| contentUrl | URL bytes thực tế của video, nếu có |
| embedUrl | URL player cụ thể, dùng thay thế khi không có contentUrl |
| creator hoặc author | Cá nhân/tổ chức tạo video |
| expires | Thời điểm video hết khả dụng, chỉ khai báo nếu thực sự có hạn |
| interactionStatistic | Số lượt tương tác thực tế nếu có dữ liệu tin cậy |
| hasPart | Các đoạn video quan trọng như Clip |

### Ví dụ JSON-LD

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "@id": "https://www.example.com/video/thay-loi-ro/#video",
  "name": "Cách thay lõi lọc nước RO tại nhà",
  "description": "Video hướng dẫn chuẩn bị dụng cụ và thay lõi lọc nước RO theo từng bước.",
  "thumbnailUrl": "https://cdn.example.com/thumbnails/thay-loi-ro.jpg",
  "uploadDate": "2026-11-12T09:00:00+07:00",
  "duration": "PT12M30S",
  "contentUrl": "https://media.example.com/videos/thay-loi-ro.mp4",
  "embedUrl": "https://player.example.com/embed/thay-loi-ro",
  "creator": {
    "@type": "Organization",
    "name": "Example Digital",
    "url": "https://www.example.com/"
  }
}
</script>
~~~

Ví dụ dùng dữ liệu giả định. Khi triển khai, thay tên, ngày, thời lượng và URL bằng dữ liệu thực. Không khai báo contentUrl nếu website không có URL bytes thực hoặc không thể cung cấp một cách ổn định; trong trường hợp đó có thể cung cấp embedUrl nếu phù hợp.

### Phân biệt contentUrl và embedUrl

- contentUrl phải trỏ đến file media hoặc stream có bytes thực.
- embedUrl phải trỏ đến player cụ thể.
- Cả hai đều không phải URL watch page.

Google khuyến nghị contentUrl nếu có thể vì đây là cách hiệu quả nhất để fetch nội dung video. Nếu không có contentUrl, có thể dùng embedUrl làm lựa chọn thay thế.

### Metadata phải khớp video thật

Không khai báo:

- Tên video không đúng nội dung.
- Ngày upload mới hơn ngày xuất bản thật.
- Thời lượng giả.
- Thumbnail không đại diện cho video.
- Lượt xem hoặc lượt thích được ước lượng.
- URL media không thể truy cập.

Structured data phải nhất quán với nội dung người dùng nhìn thấy và các metadata khác trên trang.

## 12. Video sitemap và Open Graph

Video sitemap giúp cung cấp metadata video cho Google ngoài HTML và structured data. Nó hữu ích khi website có nhiều watch page hoặc cần quản lý metadata tập trung.

### Cấu trúc video sitemap

Một entry thường có:

- loc: URL watch page.
- video:video: nhóm metadata cho video.
- video:thumbnail_loc: thumbnail.
- video:title: tên video.
- video:description: mô tả.
- video:content_loc: URL file video thực.
- video:player_loc: URL player.
- video:duration: thời lượng nếu khai báo.

Ví dụ rút gọn:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">
  <url>
    <loc>https://www.example.com/video/thay-loi-ro/</loc>
    <video:video>
      <video:thumbnail_loc>
        https://cdn.example.com/thumbnails/thay-loi-ro.jpg
      </video:thumbnail_loc>
      <video:title>Cách thay lõi lọc nước RO tại nhà</video:title>
      <video:description>
        Hướng dẫn chuẩn bị dụng cụ và thay lõi lọc nước RO.
      </video:description>
      <video:content_loc>
        https://media.example.com/videos/thay-loi-ro.mp4
      </video:content_loc>
      <video:duration>750</video:duration>
    </video:video>
  </url>
</urlset>
~~~

Đây là ví dụ tối giản để minh họa quan hệ URL. Khi triển khai thực tế, kiểm tra đầy đủ schema XML, namespace, các trường bắt buộc của video sitemap và giới hạn hiện hành trong tài liệu Google.

### Open Graph

Open Graph có thể cung cấp metadata cho việc chia sẻ trang trên mạng xã hội, ví dụ:

- og:title.
- og:description.
- og:image.
- og:video hoặc metadata media phù hợp với nền tảng.

OGP không thay thế VideoObject hoặc video sitemap. Hãy đồng bộ title, description, thumbnail và URL giữa các nguồn.

### Một nguồn dữ liệu chuẩn

Để tránh metadata khác nhau giữa JSON-LD, sitemap và OGP, nên sinh chúng từ cùng một bản ghi video:

| Dữ liệu nguồn | HTML/player | VideoObject | Video sitemap | OGP |
|---|---|---|---|---|
| Tên video | H1/title | name | video:title | og:title |
| Mô tả | Phần giới thiệu | description | video:description | og:description |
| Thumbnail | poster | thumbnailUrl | thumbnail_loc | og:image |
| Video file | source URL | contentUrl | content_loc | tùy nền tảng |
| Player | iframe src | embedUrl | player_loc | tùy nền tảng |
| Ngày đăng | ngày hiển thị | uploadDate | publication_date nếu dùng | tùy nền tảng |

## 13. Bảo đảm Google có thể phát hiện và fetch video

### HTML element dễ nhận diện

Google có thể phát hiện video được tham chiếu bằng các phần tử HTML phổ biến:

- video.
- embed.
- iframe.
- object.

Nếu dùng JavaScript để chèn video, xác minh player xuất hiện trong rendered HTML của URL Inspection.

### Không chặn file video

Nếu muốn hỗ trợ video previews hoặc key moments, Google cần fetch được bytes thực của video. Không chặn URL video bằng robots.txt hoặc noindex. URL media cần ổn định và trả nội dung phù hợp.

### Hỗ trợ định dạng

Google có thể xử lý các định dạng video được liệt kê trong tài liệu Video SEO hiện hành, bao gồm MP4, WebM, MOV, AVI, MPEG, OGV và một số định dạng streaming như M3U/M3U8. Data URL không được hỗ trợ.

Không chỉ dựa vào phần mở rộng file. Hãy kiểm tra response header, MIME type, khả năng tải bytes và định dạng thực tế.

### URL ổn định

Một số CDN tạo URL media hoặc thumbnail có token hết hạn nhanh. Nếu URL thay đổi trước lần Google crawl tiếp theo, video có thể không được fetch.

Nên:

- Dùng URL ổn định cho thumbnail và video file.
- Tránh token ngắn hạn trong metadata công khai.
- Kiểm tra response của CDN từ môi trường bên ngoài.
- Bảo đảm URL trả cùng nội dung qua các lần truy cập.
- Có thể xác minh Googlebot trước khi cung cấp URL media ổn định nếu cần kiểm soát truy cập, theo hướng dẫn của Google.

### Năng lực hạ tầng

Nếu watch page nằm ở domain chính nhưng file video nằm trên media CDN riêng, cả hai host cần có khả năng đáp ứng crawl. Kiểm tra:

- DNS và TLS.
- HTTP status.
- Redirect.
- Rate limit/WAF.
- Khả năng trả thumbnail.
- Khả năng phục vụ video bytes.
- Tải máy chủ khi nhiều request đồng thời.

## 14. Paywall, đăng nhập và giới hạn vùng

### Video có paywall

Nếu người dùng cần đăng nhập hoặc đăng ký mới xem được video:

- Nói rõ nội dung nào bị giới hạn.
- Không mô tả video là công khai nếu người dùng không thể xem.
- Dùng structured data cho paywalled content theo hướng dẫn Google khi phù hợp.
- Đảm bảo phần nội dung được phép crawl có thể truy cập.
- Không dùng markup để khai báo nội dung mà crawler không thể xác minh.

Google có hướng dẫn paywall structured data để mô tả nội dung bị giới hạn và giúp hệ thống hiểu cách truy cập. Cần tuân thủ chính sách và không che giấu nội dung khác nhau với crawler.

### Video giới hạn theo quốc gia

Nếu video chỉ khả dụng ở một số khu vực:

- Hiển thị thông tin giới hạn rõ ràng.
- Dùng regionsAllowed hoặc ineligibleRegion trong VideoObject khi phù hợp.
- Đồng bộ với quy tắc phân phối thực tế.
- Không khai báo phạm vi rộng hơn khả năng phục vụ.

### Video đã hết hạn hoặc bị gỡ

Khi video không còn khả dụng:

- Trả 404 cho watch page nếu trang không còn nội dung.
- Dùng noindex cho watch page nếu cần loại khỏi index.
- Cập nhật hoặc gỡ video sitemap entry.
- Cập nhật metadata expires nếu video có ngày hết hạn thật.
- Không giữ player lỗi hoặc thumbnail giả khiến trang vẫn có vẻ như video còn hoạt động.

Không khai báo expires nếu video không có thời hạn hết hiệu lực.

## 15. Tối ưu trải nghiệm và hiệu năng của watch page

Video thường là tài nguyên nặng. Cần giữ player dễ sử dụng nhưng tránh để tải media làm chậm nội dung quan trọng.

### Giữ tỷ lệ khung hình

Đặt width/height hoặc aspect ratio để trình duyệt dành sẵn không gian:

~~~css
.watch-player {
  width: 100%;
  aspect-ratio: 16 / 9;
  background: #000;
}

.watch-player iframe,
.watch-player video {
  display: block;
  width: 100%;
  height: 100%;
}
~~~

Nếu player có tỷ lệ khác 16:9, dùng đúng tỷ lệ thực tế. Không ép video dọc hoặc vuông vào khung ngang khiến nội dung bị cắt.

### Tải poster trước, media theo nhu cầu

Poster chất lượng giúp người dùng nhận ra video. Với video dài, có thể tránh tải toàn bộ file ngay lập tức nếu player và nền tảng hỗ trợ streaming theo nhu cầu.

Tuy nhiên, với watch page muốn Google phát hiện video:

- Container/player cần xuất hiện khi trang tải.
- Không chỉ có một ảnh giả player chờ click để tạo player.
- URL video/stream và metadata cần có thể được phát hiện.
- Không chặn Google fetch video bytes khi muốn hỗ trợ các tính năng cần đọc file.

Đây là điểm cần cân bằng giữa hiệu năng và khả năng index. Có thể trì hoãn một phần tải media hoặc dùng streaming, nhưng không được làm player biến mất khỏi rendered page cho đến khi có tương tác.

### Không lazy load video chính như một nội dung ngoài màn hình

Lazy loading phù hợp với iframe hoặc video bổ trợ nằm xa vùng nhìn thấy đầu tiên. Với watch page, player chính là nội dung trọng tâm; không nên trì hoãn việc tạo player/container đến khi người dùng cuộn hoặc nhấn.

### Tối ưu kích thước và streaming

- Dùng adaptive bitrate khi phù hợp.
- Cung cấp nhiều độ phân giải theo thiết bị và mạng.
- Tối ưu poster.
- Không tự động tải video full-resolution nếu không cần.
- Dùng CDN có khả năng phục vụ ổn định.
- Kiểm tra thời gian bắt đầu phát và khả năng tua.

### Tránh layout shift

- Dành sẵn kích thước player.
- Dành sẵn không gian cho banner, phụ đề và quảng cáo.
- Không chèn player hoặc widget phía trên nội dung sau khi trang đã ổn định.
- Kiểm tra CLS trên mobile và desktop.

## 16. Video chapters và key moments

Key moments giúp người dùng chuyển nhanh đến các phần quan trọng trong video. Google có thể tự phát hiện các đoạn hoặc nhận dữ liệu do website cung cấp.

### Clip structured data

Clip mô tả một đoạn video với:

- name: tên đoạn.
- startOffset: thời điểm bắt đầu tính bằng giây.
- endOffset: thời điểm kết thúc tính bằng giây.
- url: URL watch page có tham số deep link đến thời điểm bắt đầu.

Ví dụ:

~~~json
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Cách thay lõi lọc nước RO",
  "thumbnailUrl": "https://cdn.example.com/thumbs/thay-loi-ro.jpg",
  "uploadDate": "2026-11-12T09:00:00+07:00",
  "hasPart": [
    {
      "@type": "Clip",
      "name": "Chuẩn bị dụng cụ",
      "startOffset": 0,
      "endOffset": 95,
      "url": "https://www.example.com/video/thay-loi-ro/?t=0"
    },
    {
      "@type": "Clip",
      "name": "Tháo lõi cũ",
      "startOffset": 95,
      "endOffset": 260,
      "url": "https://www.example.com/video/thay-loi-ro/?t=95"
    }
  ]
}
~~~

Đoạn mã minh họa cấu trúc. Khi triển khai cần bảo đảm URL thực sự seek được đến đúng thời điểm, các đoạn có nhãn chính xác và không có hai Clip trên cùng video dùng cùng startOffset. Hướng dẫn Google yêu cầu video tối thiểu 30 giây đối với Clip/SeekToAction.

### SeekToAction

SeekToAction cho Google biết quy tắc URL để chuyển đến một timestamp. Ví dụ URL dùng tham số t:

~~~json
{
  "@type": "SeekToAction",
  "target": "https://www.example.com/video/thay-loi-ro/?t={seek_to_second_number}",
  "startOffset-input": "required name=seek_to_second_number"
}
~~~

Chỉ khai báo khi website thực sự hỗ trợ deep link đến timestamp và Google có thể fetch video content files theo yêu cầu của tính năng. Lưu ý về ngôn ngữ: tài liệu Google hiện liệt kê SeekToAction cho tiếng Anh, Tây Ban Nha, Bồ Đào Nha, Ý, Trung, Pháp, Nhật, Đức, Thổ Nhĩ Kỳ, Hàn, Hà Lan và Nga; tiếng Việt chưa nằm trong danh sách hỗ trợ được công bố. Với video tiếng Việt, không nên dựa vào SeekToAction để kỳ vọng Google tạo key moments. Clip được Google ghi nhận hỗ trợ ở tất cả ngôn ngữ mà Google Search có mặt.

### YouTube timestamps

Nếu video được host trên YouTube, có thể đặt timestamp và nhãn trong mô tả video. Định dạng thời gian theo giờ:phút:giây; mỗi mốc trên một dòng, theo thứ tự thời gian và có nhãn mô tả.

### Không bảo đảm key moments xuất hiện

Structured data hoặc timestamp giúp Google hiểu các đoạn video, nhưng không bảo đảm tính năng key moments sẽ xuất hiện trong mọi kết quả. Google có thể tự chọn hoặc không hiển thị tùy hệ thống và truy vấn.

## 17. Nội dung chính, chất lượng video và tính độc lập của trang

Watch page không nên chỉ là một URL trống với player. Trang cần đáp ứng mục đích người xem và cung cấp thông tin chính xác về nội dung.

### Video cần có giá trị riêng

Một video có giá trị khi:

- Giải thích hoặc trình diễn điều khó hiểu bằng chữ.
- Cung cấp góc nhìn, bằng chứng hoặc quy trình trực quan.
- Hướng dẫn từng bước.
- Ghi lại sự kiện hoặc nội dung độc quyền.
- Giải đáp nhu cầu xem cụ thể.

Không tạo nhiều video gần giống nhau chỉ để phủ từ khóa hoặc tạo thêm URL.

### Nội dung chữ phải hỗ trợ video

Phần chữ không cần dài một cách máy móc. Nó cần cung cấp ngữ cảnh, hướng dẫn, transcript, tài liệu hoặc câu trả lời mà người xem cần trước/sau khi phát video.

Ví dụ trang xem video thay lõi lọc:

- Video là nội dung chính.
- Tóm tắt nêu loại máy và lõi tương thích.
- Transcript ghi lại các bước.
- Danh sách dụng cụ giúp chuẩn bị.
- Cảnh báo an toàn nêu thao tác cần tránh.
- Link đến trang mua lõi chính hãng nếu có liên quan.

### Không dùng nội dung tự động thay thế chất lượng

Không tạo transcript tự động chưa kiểm tra, mô tả chung chung hoặc nội dung sao chép từ nhà sản xuất nếu không phản ánh video. Hãy biên tập để thông tin chính xác, dễ hiểu và hữu ích.

## 18. Điều hướng và liên kết nội bộ

Watch page cần nằm trong cấu trúc website dễ khám phá.

### Breadcrumb

Ví dụ:

~~~text
Trang chủ > Video hướng dẫn > Cách thay lõi lọc nước RO
~~~

Breadcrumb giúp người dùng hiểu vị trí trang và quay lại thư viện video hoặc chuyên mục liên quan.

### Liên kết từ nội dung liên quan

Liên kết đến watch page từ:

- Bài hướng dẫn liên quan.
- Trang sản phẩm phù hợp.
- Trang tác giả hoặc chuyên gia.
- Danh mục video.
- Trang tài liệu hỗ trợ.

Anchor text nên mô tả nội dung video, không chỉ ghi “xem tại đây”.

### Liên kết từ watch page

Watch page có thể liên kết đến:

- Video tiếp theo trong chuỗi.
- Bài hướng dẫn chi tiết.
- Tài liệu tải về.
- Trang sản phẩm hoặc dịch vụ liên quan.
- Hồ sơ người tạo nội dung.

Không để các video liên quan lấn át player chính hoặc khiến trang trông giống danh mục nhiều video ngang hàng.

### URL và canonical

- Dùng URL ổn định cho watch page.
- Có canonical tự tham chiếu khi trang là bản chuẩn.
- Tránh nhiều URL tham số tạo nội dung trùng lặp.
- Nếu timestamp URL chỉ thay đổi vị trí phát, xử lý canonical và deep link theo chiến lược rõ ràng.
- Không để watch page canonical sang một URL không có player nếu video chính chỉ tồn tại trên trang hiện tại.

## 19. Đo lường và theo dõi video trong Search Console

Search Console có các công cụ riêng để theo dõi video:

- Video indexing report.
- Video rich result report.
- Performance report với Videos search appearance.
- URL Inspection.

### Video indexing report

Video indexing report cho biết số trang đã được index có chứa video mà Google đã index hoặc chưa index, cùng lý do cho các trường hợp không thành công.

Hai trạng thái chính:

| Trạng thái | Ý nghĩa |
|---|---|
| Video indexed | Google index trang và một video trên trang |
| No video indexed | Google phát hiện ít nhất một video nhưng không index được video nào trên trang |

Lưu ý quan trọng:

- Báo cáo chỉ bao gồm các trang đã được index.
- Google chỉ index một video trên mỗi trang.
- Nếu một trang có nhiều video, báo cáo có thể chỉ hiển thị thông tin của một video.
- Nếu cùng video xuất hiện trên nhiều trang, tổng số không phản ánh số video duy nhất.
- Báo cáo không phải danh sách tổng số mọi video trên website.

### Video indexing reasons

Một số lý do thường gặp:

| Lý do | Cách điều tra |
|---|---|
| Video isn't on a watch page | Xem video có thật sự là nội dung chính hay chỉ bổ trợ |
| Cannot determine video position and size | Kiểm tra player có render khi tải trang và có kích thước thực không |
| No thumbnail URL provided | Kiểm tra VideoObject, sitemap hoặc metadata thumbnail |
| Unsupported thumbnail format | Kiểm tra định dạng và phần mở rộng |
| Invalid thumbnail size | Dùng thumbnail đạt kích thước hỗ trợ |
| Thumbnail blocked by robots.txt | Cho phép Googlebot và Googlebot Images truy cập |
| Thumbnail is transparent | Kiểm tra alpha/transparency |
| Thumbnail could not be reached | Kiểm tra URL, authentication, CDN và HTTP response |
| Video not processed | Kiểm tra URL media ổn định và khả năng fetch |
| Video not processed yet | Chờ xử lý và kiểm tra lại sau vài ngày |
| Video not found on host service | Xác minh video ID và trạng thái trên nền tảng host |

### URL Inspection

Khi kiểm tra watch page:

1. Nhập URL watch page.
2. Xem trạng thái index và canonical.
3. Kiểm tra phần Video indexing nếu Google phát hiện video.
4. Xem trạng thái video indexed hoặc not indexed.
5. Kiểm tra URL thumbnail, player và thông tin video được phát hiện.
6. Dùng live test để xác minh bản hiện tại sau khi sửa.

Nếu không có phần Video indexing, có thể Google chưa phát hiện video trên trang. Kiểm tra rendered HTML và cách player được tạo.

### Performance report

Dùng search type hoặc search appearance liên quan đến Videos để xem impressions, clicks và các chỉ số hiệu suất. Chú ý rằng cách tổng hợp impressions trong Video indexing report có thể khác Performance report; không cộng hoặc so sánh trực tiếp các tổng số mà không hiểu định nghĩa.

## 20. Ví dụ thực hành: cùng một video trên trang sản phẩm và watch page

Một doanh nghiệp bán máy lọc nước có video “Cách thay lõi lọc nước RO tại nhà”. Video được dùng ở hai nơi:

1. Trang sản phẩm Model A có video ngắn minh họa vị trí lõi lọc.
2. URL riêng /video/thay-loi-ro/ có video hướng dẫn chi tiết.

### Trang sản phẩm

Mục đích chính là giúp khách hàng đánh giá sản phẩm và quyết định mua. Trang có:

- Tên và hình ảnh sản phẩm.
- Thông số, giá và tình trạng.
- Chính sách bảo hành.
- Video ngắn minh họa một tính năng.

Video là nội dung bổ trợ. Trang này không nên được thiết kế như watch page chỉ vì có video nhúng.

### Watch page

URL riêng tập trung vào việc xem video hướng dẫn:

- H1: Cách thay lõi lọc nước RO tại nhà.
- Player là nội dung nổi bật.
- Mô tả nêu loại lõi và các bước.
- Transcript và chapters.
- Danh sách dụng cụ và lưu ý an toàn.
- VideoObject mô tả video.
- Liên kết đến sản phẩm lõi tương thích.

### Metadata

Watch page có:

- URL trang riêng.
- Player URL hoặc video file URL.
- Thumbnail ổn định.
- VideoObject với name, thumbnailUrl, uploadDate và các thuộc tính phù hợp.
- Video sitemap entry nếu website quản lý video sitemap.

### Cách kiểm tra

1. Mở watch page ở chế độ không đăng nhập.
2. Xác nhận player hiện diện ngay khi tải trang.
3. Kiểm tra URL Inspection rendered HTML.
4. Kiểm tra thumbnail và file media có thể truy cập.
5. Chạy Rich Results Test cho VideoObject.
6. Theo dõi Video indexing report sau khi Google crawl lại.
7. Kiểm tra trang sản phẩm vẫn tập trung vào nội dung sản phẩm.

Mô hình này giữ đúng mục đích của từng URL: một trang giúp chọn sản phẩm, một trang giúp xem và học từ video.

## 21. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Cho rằng mọi trang có video đều là watch page | Kỳ vọng sai về Video Search | Xác định video có phải nội dung chính hay không |
| Đặt nhiều video ngang hàng trên một URL | Google chỉ index tối đa một video/page | Tạo trang riêng cho video có nhu cầu độc lập |
| Chỉ hiển thị ảnh giả player và chờ click | Google khó xác định vị trí/kích thước video | Render player/container ngay khi tải |
| Video bị che bởi popup hoặc overlay | Người dùng và crawler khó tiếp cận nội dung chính | Để player hiển thị rõ ràng |
| Dùng thumbnail URL hết hạn nhanh | Google không fetch được thumbnail ở lần crawl sau | Dùng URL ổn định |
| Nhầm contentUrl với watch page | Google không nhận được URL bytes của video | contentUrl trỏ file media; embedUrl trỏ player |
| Không có title/description riêng | Trang không thể hiện rõ nội dung video | Viết metadata duy nhất, đúng video |
| Chỉ có VideoObject nhưng player không tồn tại | Markup không phản ánh nội dung thực tế | Đồng bộ markup với player và nội dung hiển thị |
| Lazy load player chính đến khi cuộn | Video có thể không được phát hiện khi tải trang | Render player chính ngay từ đầu |
| Chặn file video bằng robots/noindex | Google không fetch được video bytes | Cho phép truy cập nếu cần video previews/key moments |
| Dùng URL video khác nhau trong sitemap và JSON-LD | Metadata không nhất quán | Sinh từ một nguồn dữ liệu chuẩn |
| Đánh giá thành công chỉ bằng URL Inspection | Chưa chứng minh video đã được index | Theo dõi Video indexing report sau crawl |
| Nhầm trang index với video indexed | Trang có thể index nhưng video không | Kiểm tra trạng thái video riêng |
| Tạo watch page mỏng chỉ để nhúng video | Trang ít giá trị cho người xem | Bổ sung ngữ cảnh, transcript và nội dung hỗ trợ thực chất |

## 22. Checklist thiết kế và phát hành watch page

### Trước khi tạo trang

- [ ] Xác định ý định tìm kiếm là xem video hay đọc/tìm hiểu thông tin.
- [ ] Xác định video có phải nội dung chính không.
- [ ] Quyết định có cần URL watch page riêng không.
- [ ] Chọn một video chính cho mỗi watch page.
- [ ] Xác định URL chuẩn và cấu trúc liên kết nội bộ.

### Nội dung và UX

- [ ] Title, H1 và description riêng cho video.
- [ ] Player nổi bật, dễ thấy và không bị che.
- [ ] Có tóm tắt nội dung.
- [ ] Có transcript hoặc phụ đề khi phù hợp.
- [ ] Có chapter và timestamp chính xác.
- [ ] Player dùng được trên mobile và desktop.
- [ ] Có điều khiển, caption và hỗ trợ bàn phím.
- [ ] Có nội dung hỗ trợ thực sự hữu ích.

### Kỹ thuật

- [ ] Player/container xuất hiện trong rendered HTML khi tải trang.
- [ ] Không cần click/swipe để tạo player.
- [ ] Có width/height hoặc aspect ratio.
- [ ] URL watch page, player, content và thumbnail được phân biệt.
- [ ] Video file và thumbnail dùng URL ổn định.
- [ ] Googlebot có thể truy cập các tài nguyên cần thiết.
- [ ] Định dạng media được hỗ trợ.
- [ ] Không dùng fragment để xác định video.
- [ ] Có fallback nếu player hoặc Media API lỗi.

### Metadata và sitemap

- [ ] VideoObject có name, thumbnailUrl và uploadDate.
- [ ] description, duration, contentUrl hoặc embedUrl được thêm khi phù hợp.
- [ ] Metadata khớp video thực tế.
- [ ] Thumbnail nhất quán giữa poster, JSON-LD, sitemap và OGP.
- [ ] Video sitemap có watch page URL đúng.
- [ ] Không tạo URL media hết hạn quá nhanh.

### Sau phát hành

- [ ] Kiểm tra Rich Results Test.
- [ ] Kiểm tra URL Inspection và rendered HTML.
- [ ] Theo dõi Video indexing report.
- [ ] Điều tra các lý do No video indexed.
- [ ] Theo dõi Video search appearance và impressions.
- [ ] Kiểm tra lại khi video thay đổi, hết hạn hoặc bị gỡ.

## 23. Bài tập tự kiểm tra

Một website có ba trang:

- Trang A: bài blog “Cách chọn máy lọc nước”, có video phỏng vấn chuyên gia nằm giữa bài.
- Trang B: trang riêng phát video “Hướng dẫn thay lõi lọc Model A”, có transcript và chapter.
- Trang C: trang danh mục hiển thị 12 video hướng dẫn, các video có kích thước và mức độ nổi bật ngang nhau.

Sau khi triển khai, Search Console ghi nhận:

- Trang A được index nhưng video không được index.
- Trang B được index nhưng báo “Cannot determine video position and size”.
- Trang C có video được phát hiện nhưng không có video nào được index.
- Thumbnail của trang B có URL chứa token hết hạn sau 30 phút.

Hãy tự trả lời:

1. Trang nào có mô hình watch page phù hợp nhất? Vì sao?
2. Vì sao video trên trang A có thể không đủ điều kiện video indexing?
3. Cần sửa gì ở trang B để Google xác định được vị trí và kích thước player?
4. Vì sao trang C không phù hợp để tập trung 12 video ngang hàng trên một watch page?
5. Cần thay đổi thumbnail URL của trang B như thế nào?
6. Những công cụ nào cần dùng để xác nhận video đã được phát hiện và index?

### Gợi ý tự đối chiếu

- Trang B là watch page phù hợp vì mục đích chính là xem một video cụ thể.
- Trang A là bài blog có video bổ trợ; Google có thể không xem video là nội dung chính của trang.
- Trang B cần render player/container với kích thước và vị trí thực ngay khi trang tải, không chờ click để tạo player.
- Trang C là danh mục nhiều video ngang hàng; nên giữ vai trò thư viện/danh mục và tạo URL watch page riêng cho video có nhu cầu xem độc lập.
- Thumbnail cần URL ổn định, duy nhất và có thể truy cập lâu dài bởi Googlebot và Googlebot Images.
- Dùng Rich Results Test, URL Inspection và Video indexing report; theo dõi sau khi Google crawl lại.

## 24. Ghi nhớ

- Trang có video không đồng nghĩa với watch page.
- Watch page có mục đích chính là cho người dùng xem một video cụ thể.
- Google yêu cầu watch page được index; việc trang index không bảo đảm video được index.
- Video phải là nội dung chính, được nhúng trên watch page và không bị che khuất.
- Player/container cần xuất hiện trong rendered HTML khi trang tải; không phụ thuộc click hoặc swipe để tạo player.
- Một trang chỉ được Google index tối đa một video.
- Phân biệt watch page URL, player URL, video file URL và thumbnail URL.
- Thumbnail và video file cần URL ổn định; thumbnail phải truy cập được và đúng định dạng/kích thước.
- VideoObject cần name, thumbnailUrl và uploadDate; contentUrl hoặc embedUrl giúp Google xác định media/player.
- Video sitemap và OGP cần nhất quán với HTML và structured data.
- Video indexing report chỉ bao gồm trang đã index và cho biết lý do video chưa được index.
- Trang sản phẩm hoặc bài blog có video bổ trợ vẫn có thể hữu ích trong Search theo vai trò nội dung riêng của trang.

## Tài liệu tham khảo

Các yêu cầu về video indexing và tính năng video có thể được Google cập nhật. Kiểm tra tài liệu hiện hành trước khi triển khai:

1. [Google Search Central: Video SEO best practices](https://developers.google.com/search/docs/appearance/video) — watch page, khả năng phát hiện video, điều kiện index, URL ổn định, thumbnail, player và video sitemap.
2. [Google Search Console Help: Video indexing report](https://support.google.com/webmasters/answer/9495631) — trạng thái Video indexed/No video indexed, giới hạn một video trên mỗi trang và các lý do lỗi.
3. [Google Search Central: Video structured data](https://developers.google.com/search/docs/appearance/structured-data/video) — VideoObject, Clip, SeekToAction, BroadcastEvent và các property.
4. [Google Search Central Blog: Video mode now only shows pages where video is the main content](https://developers.google.com/search/blog/2023/12/video-is-the-main-content) — lý do video bổ trợ không còn được xem như nội dung chính trong Video mode.
5. [Google Search Console Help: URL Inspection tool](https://support.google.com/webmasters/answer/9012289) — kiểm tra trang đã crawl, rendered HTML và trạng thái video indexing.
