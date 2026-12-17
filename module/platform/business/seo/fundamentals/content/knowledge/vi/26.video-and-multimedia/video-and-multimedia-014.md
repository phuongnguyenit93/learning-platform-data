# Quản lý nội dung âm thanh, tài liệu PDF và tài nguyên có thể tìm kiếm

Website có thể xuất bản nhiều loại tài nguyên ngoài trang HTML: podcast, bản ghi âm, bài giảng, sách điện tử, báo cáo PDF, catalogue, tài liệu hướng dẫn và các tệp tải xuống. Những tài nguyên này có thể mang lại giá trị lớn cho người dùng và hỗ trợ SEO, nhưng cách công cụ tìm kiếm thu thập, đọc và hiển thị chúng không giống nhau.

Google có thể lập chỉ mục nội dung PDF và một số định dạng tài liệu, hình ảnh, video được công bố trong danh sách hỗ trợ. Tuy nhiên, không nên suy luận rằng mọi tệp có thể được tải hoặc phát trong trình duyệt đều có thể được lập chỉ mục như một trang web. Với âm thanh, tài liệu Google hiện liệt kê audio như một loại request trong Crawl Stats, nhưng danh sách định dạng media có thể lập chỉ mục không liệt kê audio như một định dạng nội dung tìm kiếm được hỗ trợ. Vì vậy, cách tiếp cận an toàn là xây dựng trang HTML có nội dung văn bản hữu ích cho mỗi tài nguyên âm thanh, kèm transcript và thông tin mô tả.

Bài học này hướng dẫn cách quản lý âm thanh, PDF và tài nguyên tải xuống theo mục tiêu tìm kiếm: giúp Google khám phá đúng URL, hiểu nội dung, chọn phiên bản chuẩn, kiểm soát việc lập chỉ mục, đồng thời giúp người dùng truy cập, đọc, nghe và sử dụng tài liệu thuận tiện.

## 1. Phân loại tài nguyên trước khi tối ưu

Không nên áp dụng một quy tắc SEO cho mọi tệp. Trước tiên hãy xác định loại tài nguyên, nội dung chính, đối tượng sử dụng và mục tiêu xuất hiện trên Google.

| Loại tài nguyên | Ví dụ | Cách tiếp cận tìm kiếm |
|---|---|---|
| Âm thanh | Podcast, phỏng vấn, bài giảng, bản ghi âm | Trang HTML có tiêu đề, mô tả, transcript, thông tin tập và trình phát |
| PDF có văn bản | Báo cáo, catalogue, hướng dẫn, white paper | Có thể được Google lập chỉ mục trực tiếp; cần văn bản có thể trích xuất và URL ổn định |
| PDF scan | Tài liệu giấy được quét thành ảnh | Cần lớp văn bản OCR và kiểm tra khả năng truy cập |
| Tài liệu văn phòng | DOCX, XLSX, PPTX, EPUB | Google công bố hỗ trợ một số định dạng; cần xem xét trải nghiệm và phiên bản HTML |
| Tệp tải xuống | ZIP, bộ dữ liệu, biểu mẫu, bản cài đặt | Xác định rõ có nên xuất hiện trong Search hay chỉ là tài nguyên phụ |
| Nội dung đa phương tiện nhúng | Audio player, tài liệu xem trước, viewer | Nội dung chính cần có bản HTML có thể truy cập và liên kết crawlable |

### Xác định mục tiêu của từng tài nguyên

Mỗi tài nguyên nên được xếp vào một trong các mục tiêu:

- **Tài nguyên là nội dung chính:** ví dụ báo cáo PDF độc lập hoặc một tài liệu hướng dẫn có giá trị tìm kiếm riêng.
- **Tài nguyên hỗ trợ một trang HTML:** ví dụ file âm thanh đi kèm bài viết hoặc slide bổ trợ cho khóa học.
- **Tài nguyên chỉ dành cho người đã biết đường dẫn:** ví dụ file nội bộ, bản xuất tạm hoặc tài liệu riêng tư.
- **Tài nguyên trùng lặp với nội dung HTML:** ví dụ cùng một báo cáo được xuất thành HTML và PDF.

Mục tiêu này quyết định URL nào nên được index, URL nào nên làm canonical và URL nào cần noindex hoặc bảo vệ truy cập.

## 2. Phân biệt crawl, xử lý và indexing

Ba khái niệm này không đồng nghĩa:

1. **Crawl:** crawler gửi request để truy cập URL hoặc tải tài nguyên.
2. **Processing:** hệ thống phân tích định dạng, metadata và nội dung có thể đọc được.
3. **Indexing:** nội dung được đưa vào chỉ mục và có thể đủ điều kiện xuất hiện trong kết quả tìm kiếm.

Một request xuất hiện trong Crawl Stats chỉ chứng minh Google đã yêu cầu tài nguyên. Nó không chứng minh nội dung đã được lập chỉ mục hoặc sẽ được hiển thị.

Ví dụ:

- Googlebot tải một file PDF: đó là hoạt động crawl; nội dung có thể được phân tích và lập chỉ mục nếu đáp ứng điều kiện.
- Crawl Stats ghi nhận một request có loại Audio: đó là phân loại request; không tự chứng minh file âm thanh có một mục trong chỉ mục Search.
- Trang HTML có trình phát audio được index: trang có thể xuất hiện trong Search dựa trên văn bản và nội dung của nó, ngay cả khi file âm thanh không được index như một tài liệu độc lập.

Google không bảo đảm crawl, index hoặc hiển thị mọi URL. Nội dung, khả năng truy cập, tính hữu ích, trùng lặp và nhu cầu tìm kiếm đều có thể ảnh hưởng đến kết quả.

## 3. Google hỗ trợ những định dạng tài liệu nào?

Google công bố danh sách các loại file có thể lập chỉ mục. Danh sách này bao gồm HTML và các định dạng văn bản thuần, một số tài liệu được mã hóa như PDF, DOC/DOCX, XLS/XLSX, PPT/PPTX, EPUB, RTF và một số định dạng khác. Danh sách media công bố gồm nhiều định dạng ảnh và video.

Cần đọc danh sách này theo đúng phạm vi:

- PDF là một định dạng tài liệu được hỗ trợ để lập chỉ mục nội dung.
- Google có thể đọc nhiều định dạng tài liệu có văn bản.
- Danh sách media có thể lập chỉ mục hiện công bố ảnh và video; không liệt kê audio như một định dạng media có thể lập chỉ mục.
- Search Console Crawl Stats vẫn có thể phân loại request là Audio. Phân loại request không phải cam kết indexability.
- Một định dạng không nằm trong danh sách không nên được giả định là có thể index chỉ vì trình duyệt mở được file.

Danh sách hỗ trợ có thể thay đổi. Khi triển khai trên website thực tế, hãy kiểm tra tài liệu File types indexable by Google hiện hành.

## 4. Chiến lược SEO cho nội dung âm thanh

Âm thanh thường khó được hiểu chỉ từ file media. Người dùng có thể nghe podcast hoặc bản ghi âm, nhưng công cụ tìm kiếm cần tín hiệu văn bản và ngữ cảnh để hiểu chủ đề, người nói, nội dung, thời điểm và mục đích của tài nguyên.

### Tạo trang HTML riêng cho mỗi nội dung âm thanh quan trọng

Một tập podcast hoặc bài giảng quan trọng nên có một URL HTML ổn định. Trang này có thể chứa:

- Tiêu đề cụ thể của tập hoặc bản ghi.
- Tóm tắt nội dung.
- Tên chương trình, series hoặc khóa học.
- Người dẫn, người nói và khách mời.
- Ngày phát hành hoặc ngày ghi âm khi phù hợp.
- Thời lượng.
- Trình phát âm thanh.
- Transcript đầy đủ hoặc bản ghi đã biên tập.
- Các mốc thời gian hoặc chương.
- Liên kết đến tập trước, tập sau và nội dung liên quan.
- Nguồn tham khảo, tài liệu tải xuống hoặc hành động tiếp theo.

Không tạo hàng loạt trang chỉ có một trình phát và tiêu đề chung. Trang cần cung cấp thông tin đủ hữu ích để người không nghe file vẫn hiểu nội dung chính.

### Transcript là phần văn bản quan trọng

Transcript giúp người dùng tìm kiếm trong nội dung, đọc thay vì nghe, tiếp cận nội dung bằng công nghệ hỗ trợ và tìm đến đoạn cụ thể. Nó cũng cung cấp văn bản có thể được crawler đọc trên trang HTML.

Transcript nên:

- Ghi đúng nội dung được nói.
- Phân biệt người nói khi cần.
- Sửa lỗi nhận dạng giọng nói và thuật ngữ chuyên ngành.
- Giữ tên riêng, số liệu và đơn vị chính xác.
- Có dấu câu và chia đoạn dễ đọc.
- Dùng timestamp hoặc heading cho nội dung dài.
- Đánh dấu âm thanh không lời hoặc nội dung quan trọng khi có ý nghĩa.
- Được cập nhật nếu file audio được thay thế hoặc biên tập lại.

Không nên đăng transcript tự động chưa kiểm tra nếu có nhiều lỗi làm sai nghĩa. Với nội dung chuyên môn, y tế, pháp lý hoặc tài chính, cần kiểm tra thuật ngữ và phát biểu có ảnh hưởng đến quyết định của người nghe.

### Tóm tắt không thay thế transcript khi nội dung cần chi tiết

Một đoạn tóm tắt có thể giúp người dùng hiểu chủ đề nhanh, nhưng không cung cấp toàn bộ nội dung. Nếu người dùng có nhu cầu tìm một câu trả lời, trích dẫn hoặc chi tiết được nhắc trong audio, transcript đầy đủ sẽ hữu ích hơn.

Có thể kết hợp:

- Tóm tắt ngắn ở đầu trang.
- Các điểm chính theo chương.
- Transcript đầy đủ ở phần dưới.
- Liên kết đến chủ đề hoặc tài liệu liên quan.

## 5. Quản lý podcast và thư viện audio

Với podcast hoặc thư viện nhiều tập, cần thiết kế cấu trúc thông tin rõ ràng.

### Cấu trúc nội dung gợi ý

- Trang chương trình hoặc series.
- Trang mùa hoặc nhóm chủ đề nếu có.
- Trang riêng cho mỗi tập.
- Trang tác giả, người dẫn hoặc khách mời nếu có giá trị độc lập.
- Trang chủ đề tổng hợp các tập liên quan.
- Trang transcript hoặc bản ghi nếu có nhu cầu sử dụng riêng.

Mỗi tập cần có định danh và URL ổn định. Không dùng URL thay đổi theo session hoặc URL có chữ ký hết hạn làm liên kết chính trong trang công khai.

### RSS feed cho podcast

RSS feed có thể giúp ứng dụng podcast và nền tảng phân phối phát hiện tập mới. Feed nên có metadata nhất quán như tiêu đề chương trình, mô tả, tác giả, ngôn ngữ, artwork, URL enclosure, MIME type, thời lượng và ngày phát hành theo đặc tả nền tảng phân phối mà chương trình sử dụng.

RSS feed phục vụ phân phối podcast không thay thế trang HTML cho SEO website. Trang HTML vẫn cần nội dung mô tả và transcript có thể truy cập.

### Không nhầm RSS với sitemap

RSS/Atom feed có thể được crawler nhận diện như một loại tài nguyên syndication. XML sitemap là danh sách URL được quản lý để hỗ trợ khám phá. Hai loại file có mục đích khác nhau.

Với nội dung âm thanh:

- Dùng RSS theo yêu cầu phân phối podcast.
- Dùng liên kết HTML crawlable để nối trang chương trình và từng tập.
- Đưa trang HTML quan trọng vào sitemap website.
- Chỉ đưa URL tài nguyên vào sitemap khi URL đó có mục tiêu tìm kiếm và chiến lược index rõ ràng.
- Không xem việc gửi feed hoặc sitemap là bảo đảm được crawl hay index.

## 6. AudioObject và dữ liệu có cấu trúc

Schema.org có type AudioObject để mô tả một đối tượng âm thanh. Dữ liệu có cấu trúc có thể giúp máy hiểu tên, mô tả, thời lượng, định dạng, URL nội dung và quan hệ với trang hoặc tác phẩm.

Ví dụ minh họa:

~~~json
{
  "@context": "https://schema.org",
  "@type": "AudioObject",
  "name": "Tập 12: Xây dựng nội dung hữu ích",
  "description": "Cuộc trò chuyện về nghiên cứu nhu cầu và xây dựng nội dung.",
  "contentUrl": "https://example.com/media/tap-12.mp3",
  "encodingFormat": "audio/mpeg",
  "duration": "PT28M30S",
  "uploadDate": "2026-12-10"
}
~~~

Đây là ví dụ mô tả ngữ nghĩa theo Schema.org. Không nên suy ra rằng chỉ cần thêm AudioObject thì Google sẽ tạo một rich result hoặc index file audio trực tiếp. Hãy kiểm tra Search Gallery và tài liệu Google hiện hành trước khi hứa hẹn một tính năng tìm kiếm cụ thể.

### Dùng dữ liệu đúng với nội dung

- name phải là tên thật của tập.
- description phải tóm tắt đúng nội dung.
- contentUrl phải trỏ đến tài nguyên công khai, ổn định nếu khai báo.
- encodingFormat phải phản ánh MIME type thực tế.
- duration phải khớp thời lượng file.
- uploadDate phải đúng ngày phát hành hoặc tải lên theo định nghĩa được dùng.
- Không khai báo metadata của một tập trên trang của tập khác.

Nếu trang có nội dung PodcastEpisode hoặc CreativeWork phù hợp, có thể mô tả quan hệ theo vocabulary Schema.org. Cấu trúc phải phản ánh mô hình nội dung thực tế, không phải thêm type chỉ để tăng số lượng markup.

## 7. Kỹ thuật phục vụ file âm thanh

SEO không thay thế yêu cầu phát lại ổn định. Một file khó tải hoặc không phát được sẽ làm trải nghiệm kém dù trang HTML được index.

### Định dạng và MIME type

Chọn định dạng tương thích với trình duyệt và nền tảng người nghe. Một số MIME type thường gặp:

| Định dạng | MIME type thường dùng |
|---|---|
| MP3 | audio/mpeg |
| WAV | audio/wav |
| Ogg Vorbis | audio/ogg |
| AAC trong MP4 | audio/mp4 |

Server/CDN cần trả Content-Type phù hợp với file thực tế. Không trả HTML lỗi hoặc trang đăng nhập với status 200 cho URL có đuôi .mp3.

### URL ổn định

- Dùng URL có thể duy trì lâu dài.
- Tránh URL phụ thuộc session hoặc token ngắn hạn cho nội dung công khai.
- Khi thay file, giữ URL nếu nội dung vẫn là cùng một tập và có thể cập nhật an toàn.
- Nếu đổi URL, dùng redirect phù hợp và cập nhật các liên kết, feed, sitemap.
- Không tạo nhiều URL khác nhau cho cùng một bản audio mà không có lý do.

### Tải và phát lại

- Dùng CDN có độ phủ phù hợp với người nghe.
- Bật cache cho tài nguyên công khai có thể cache.
- Cân nhắc hỗ trợ HTTP Range requests để tua và phát tiếp thuận tiện.
- Trả status code phù hợp cho request range.
- Kiểm tra file lớn trên mạng di động.
- Không tải toàn bộ thư viện audio ngay khi mở trang.
- Chỉ tải metadata hoặc bắt đầu tải khi người dùng cần theo cấu hình player.
- Có fallback khi trình duyệt không hỗ trợ codec.

### HTML audio player

Ví dụ đơn giản:

~~~html
<audio controls preload="metadata">
  <source src="https://example.com/media/tap-12.mp3" type="audio/mpeg">
  Trình duyệt của bạn không hỗ trợ phát âm thanh.
</audio>
~~~

Trình phát cần có điều khiển dễ dùng, hỗ trợ bàn phím, hiển thị trạng thái và không tự động phát âm thanh gây bất ngờ. Nội dung văn bản quanh player cần cho người dùng biết họ đang nghe gì.

## 8. Quản lý tài liệu PDF

PDF là định dạng tài liệu có thể được Google lập chỉ mục. File PDF có thể xuất hiện trực tiếp trong kết quả tìm kiếm, tùy khả năng crawl, nội dung và các điều kiện lập chỉ mục khác.

PDF thường được dùng cho:

- Báo cáo nghiên cứu.
- Hướng dẫn sử dụng.
- Catalogue sản phẩm.
- Bảng thông số.
- Sách trắng (white paper).
- Tài liệu đào tạo.
- Biểu mẫu.
- Tài liệu kỹ thuật và tiêu chuẩn.

Không phải mọi PDF đều cần index. Hãy xác định tài liệu có giá trị tìm kiếm công khai hay chỉ là file tải xuống phụ trợ.

### PDF cần có lớp văn bản có thể trích xuất

Một PDF chứa văn bản thực có thể cho phép người dùng chọn, tìm và sao chép nội dung. PDF chỉ chứa ảnh quét từng trang có thể không cung cấp văn bản mà parser có thể đọc.

Đối với tài liệu scan:

- Chạy OCR để tạo lớp văn bản.
- Kiểm tra thứ tự đọc.
- Kiểm tra dấu tiếng Việt, ký tự đặc biệt và thuật ngữ.
- Đối chiếu bảng, công thức và số liệu.
- Không để lớp OCR sai làm thay đổi ý nghĩa tài liệu.
- Giữ ảnh trang đủ rõ để người dùng đọc được.

Không nên dựa vào giả định rằng Google sẽ tự OCR mọi PDF scan. Hãy xuất bản tài liệu có văn bản thực và kiểm tra bằng thao tác tìm kiếm/chọn văn bản trong PDF reader.

### Cấu trúc tài liệu

Một PDF hữu ích nên có:

- Tiêu đề tài liệu rõ ràng.
- Tên tác giả hoặc đơn vị chịu trách nhiệm.
- Ngày phát hành và phiên bản.
- Mục lục hoặc bookmark cho tài liệu dài.
- Heading có cấu trúc.
- Số trang và điều hướng nhất quán.
- Bảng, hình và chú thích có thể hiểu được.
- Liên kết hoạt động.
- Ngôn ngữ tài liệu được khai báo.
- Thông tin bản quyền hoặc giấy phép khi cần.

PDF có cấu trúc và thẻ accessibility tốt sẽ thuận tiện hơn cho người dùng công nghệ hỗ trợ và dễ bảo trì.

## 9. Tối ưu metadata và tên file PDF

Tên file và metadata giúp người dùng, hệ thống quản lý và công cụ hiểu tài liệu.

### Tên file

Tên file nên ngắn, mô tả đúng chủ đề và có thể đọc được:

- Tốt: huong-dan-su-dung-may-loc-nuoc-model-a.pdf
- Tốt: bao-cao-thi-truong-ban-le-viet-nam-2026.pdf
- Kém: final-v7-new-revised-02.pdf
- Kém: download12345.pdf

Tên file không cần nhồi tất cả từ khóa. Hãy chọn một mô tả chính xác và ổn định.

### Metadata trong PDF

Thiết lập:

- Document Title.
- Author.
- Subject.
- Keywords nếu có ý nghĩa thực tế.
- Language.
- Creation/Modification date chính xác.
- Version hoặc trạng thái phát hành trong nội dung.

Không xem metadata nhúng là yếu tố thay thế nội dung tài liệu hoặc trang HTML. Title, heading và văn bản bên trong PDF vẫn cần mô tả đúng chủ đề.

### URL và đường dẫn

- Dùng URL HTTPS.
- Tránh URL có token hoặc session.
- Tránh đổi tên file liên tục.
- Dùng redirect khi URL cũ đã được thay thế.
- Không dùng nhiều URL cho cùng một bản PDF nếu không cần thiết.
- Đảm bảo server trả đúng Content-Type là application/pdf.

## 10. Trang HTML đi kèm PDF

Một tài liệu quan trọng thường nên có trang HTML giới thiệu tài liệu. Trang này có thể giúp người dùng hiểu giá trị trước khi tải và cung cấp văn bản có thể tìm kiếm, liên kết nội bộ và metadata trang.

Trang HTML nên có:

- Title và H1 mô tả tài liệu.
- Tóm tắt nội dung.
- Đối tượng phù hợp.
- Các chủ đề hoặc câu hỏi tài liệu giải quyết.
- Tác giả/đơn vị và ngày phát hành.
- Phiên bản tài liệu.
- Ảnh bìa hoặc hình minh họa có alt phù hợp.
- Liên kết tải PDF rõ ràng.
- Dung lượng và số trang nếu hữu ích.
- Nội dung xem trước hoặc mục lục.
- Các tài liệu liên quan.

Không tạo trang HTML chỉ có một nút Download và vài dòng chung chung. Trang nên cung cấp giá trị độc lập cho người dùng.

### Liên kết tải phải crawlable

Dùng liên kết HTML chuẩn với href:

~~~html
<a href="/downloads/bao-cao-thi-truong-2026.pdf">
  Tải báo cáo thị trường bán lẻ Việt Nam 2026 (PDF)
</a>
~~~

Không chỉ dùng sự kiện JavaScript trên một div hoặc button không có URL liên kết. Liên kết HTML rõ ràng giúp crawler phát hiện URL và giúp người dùng sao chép hoặc mở trong tab mới.

Anchor text nên mô tả tài liệu, không dùng toàn bộ liên kết với nội dung mơ hồ như “click here” hoặc “download”.

## 11. Chọn canonical giữa HTML và PDF

Một tài liệu có thể tồn tại dưới dạng trang HTML và file PDF. Nếu hai phiên bản chứa nội dung gần như giống nhau, cần xác định URL nào là phiên bản chuẩn.

Có ba tình huống phổ biến:

### Tình huống A: PDF là phiên bản chính

Ví dụ tài liệu được thiết kế để in, tải và trích dẫn; trang HTML chỉ giới thiệu ngắn. Có thể để PDF là URL chính nếu nó là nội dung có giá trị độc lập và được quản lý tốt.

### Tình huống B: HTML là phiên bản chính

Nếu nội dung đầy đủ đã có trên HTML và PDF chỉ là bản tải xuống tương đương, có thể chỉ định HTML là canonical của PDF bằng HTTP Link header.

Ví dụ phản hồi cho file PDF:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Link: <https://example.com/bao-cao-thi-truong-2026/>; rel="canonical"
~~~

Google hỗ trợ rel=canonical qua HTTP response header cho các tài liệu không phải HTML, bao gồm PDF, trong phạm vi kết quả web. URL canonical nên là URL tuyệt đối.

### Tình huống C: HTML và PDF phục vụ hai mục đích khác nhau

Nếu HTML là trang giới thiệu, phân tích và điều hướng, còn PDF chứa biểu mẫu hoặc catalogue có giá trị tải xuống riêng, hai URL có thể phục vụ nhu cầu khác nhau. Không tự động canonical chúng với nhau chỉ vì cùng chủ đề.

### Những điều cần tránh

- Canonical vòng lặp giữa HTML và PDF.
- Canonical trỏ đến URL redirect hoặc lỗi.
- Khai báo canonical không thống nhất giữa header và trang.
- Dùng canonical để thay thế redirect khi URL cũ đã bị bỏ vĩnh viễn.
- Để nhiều phiên bản PDF cũ và mới cạnh tranh mà không có quy tắc.

## 12. Kiểm soát việc lập chỉ mục PDF và file tải xuống

Không phải tài liệu nào cũng nên xuất hiện trong Google Search. Có thể cần giữ file công khai cho người dùng nhưng không muốn URL file xuất hiện trong kết quả.

### Dùng X-Robots-Tag cho file không phải HTML

Với PDF, có thể trả HTTP header:

~~~http
X-Robots-Tag: noindex
~~~

Ví dụ cấu hình NGINX:

~~~nginx
location = /downloads/internal-form.pdf {
    add_header X-Robots-Tag "noindex";
}
~~~

Đây là ví dụ cấu hình; cần kiểm tra header thực tế trong response sau deploy.

### Không dùng robots.txt thay cho noindex

robots.txt điều khiển việc crawl. Nếu URL bị chặn crawl, Google có thể không đọc được X-Robots-Tag noindex trên file. URL vẫn có thể xuất hiện trong kết quả dựa trên tín hiệu từ liên kết bên ngoài hoặc nội bộ.

Nếu cần noindex một file:

1. Cho phép crawler truy cập URL.
2. Trả X-Robots-Tag noindex.
3. Kiểm tra response header.
4. Chờ Google crawl lại.
5. Theo dõi trạng thái trong Search Console hoặc kiểm tra tìm kiếm sau khi cập nhật.

### Khi tài liệu cần bảo mật

Nếu tài liệu chỉ dành cho nhân viên hoặc khách hàng được phép, dùng xác thực và kiểm soát truy cập thực sự. Không dựa vào robots.txt hoặc noindex để bảo vệ dữ liệu riêng tư. Tài liệu bí mật không nên được phục vụ công khai chỉ vì URL khó đoán.

## 13. Trùng lặp và phiên bản tài liệu

PDF thường có nhiều phiên bản: bản xem trước, bản in, bản cập nhật, bản theo ngôn ngữ và bản dành cho từng khách hàng.

Cần xác định:

- Phiên bản hiện hành.
- Phiên bản đã hết hiệu lực.
- Bản HTML tương đương.
- Bản PDF được lưu trữ vì yêu cầu pháp lý.
- Bản ngôn ngữ hoặc thị trường khác nhau.
- Bản tài liệu cá nhân hóa.

### Quản lý phiên bản

- Đặt ngày và mã phiên bản trong tài liệu.
- Dùng một URL ổn định cho bản hiện hành khi có thể.
- Lưu trữ phiên bản cũ ở nơi có quy tắc rõ.
- Redirect URL cũ đến phiên bản thay thế khi nội dung đã được thay thế hoàn toàn.
- Giữ trang lưu trữ riêng nếu người dùng cần truy cập phiên bản lịch sử.
- Không để sitemap chỉ ra nhiều URL trùng nội dung mà không có mục tiêu.

### Ngôn ngữ

Nếu có PDF nhiều ngôn ngữ, tạo trang HTML tương ứng cho từng phiên bản và liên kết rõ ràng. Dùng hreflang trên các trang HTML khi các trang là phiên bản tương đương theo ngôn ngữ hoặc khu vực. Hreflang không phải thẻ để gắn trực tiếp vào file PDF; hãy quản lý quan hệ ngôn ngữ ở các URL HTML.

## 14. Liên kết nội bộ và khám phá tài nguyên

Một file có thể truy cập trực tiếp nhưng vẫn khó được phát hiện nếu không có liên kết hoặc tín hiệu khám phá phù hợp.

### Đặt liên kết ở nơi có ngữ cảnh

- Trang chủ đề liên quan.
- Bài viết hướng dẫn.
- Trang sản phẩm hoặc dịch vụ.
- Trung tâm tài nguyên.
- Trang tác giả hoặc khóa học.
- Trang tổng hợp báo cáo và nghiên cứu.

Anchor text cần mô tả nội dung tài nguyên. Ví dụ “Tải hướng dẫn lắp đặt Model A (PDF)” hữu ích hơn “Tải tại đây”.

### Liên kết trực tiếp và liên kết qua JavaScript

Crawler thường có thể phân tích liên kết chuẩn dạng anchor với href. Không nên chỉ gắn sự kiện click JavaScript lên một thành phần không có URL. Nếu ứng dụng chèn liên kết bằng JavaScript, hãy kiểm tra rendered HTML để chắc chắn thẻ anchor và href tồn tại.

### Sitemap

- Đưa các trang HTML quan trọng vào XML sitemap.
- Có thể đưa URL PDF nếu file là tài nguyên công khai có mục tiêu index.
- Dùng lastmod chính xác khi nội dung thực sự thay đổi.
- Không đưa URL noindex hoặc URL redirect vào sitemap.
- Không kỳ vọng sitemap buộc Google phải crawl hoặc index.
- Với audio, ưu tiên sitemap của trang HTML tập/chương trình và liên kết trực tiếp đến file trong nội dung.

## 15. Robots, HTTP status và khả năng truy cập

Tài nguyên cần có phản hồi máy chủ chính xác.

| Tình huống | Hành vi mong muốn |
|---|---|
| File công khai, hợp lệ | HTTP 200 và Content-Type đúng |
| File đã chuyển sang URL mới | Redirect 301 hoặc 308 phù hợp |
| File đã bị xóa vĩnh viễn, không thay thế | HTTP 404 hoặc 410 |
| File cần đăng nhập | Yêu cầu xác thực; không để nội dung riêng tư công khai |
| File cần noindex | Crawler truy cập được và nhận X-Robots-Tag noindex |
| URL không tồn tại | Trả 404, không trả trang lỗi với status 200 |
| URL có token hết hạn | Không dùng làm URL chính cho tài nguyên công khai |

### Các lỗi phổ biến

- CDN trả 403 cho Googlebot do rule chống bot quá rộng.
- URL audio trả HTML login nhưng status 200.
- PDF trả Content-Type application/octet-stream dù nội dung là PDF.
- File lớn bị timeout hoặc server đóng kết nối.
- Redirect chain dài.
- URL tải xuống phụ thuộc cookie.
- Robots.txt chặn cả thư mục chứa file cần index.
- Header X-Robots-Tag không được trả trên response thực tế.

Không giả mạo User-Agent Googlebot để mở quyền truy cập nội dung riêng tư. Nếu cần nội dung công khai cho Search, thiết kế quyền truy cập rõ ràng và áp dụng nhất quán cho người dùng cùng crawler.

## 16. Theo dõi crawl trong Search Console

Crawl Stats report có thể phân loại request theo file type như HTML, Image, Video, PDF, JavaScript, CSS, Syndication, Audio và một số loại khác.

Điểm cần hiểu:

- File type trong Crawl Stats mô tả loại request được Google thực hiện.
- Request PDF không chứng minh PDF đã được index.
- Request Audio không chứng minh audio xuất hiện trong Search.
- Số lượng request không phải số URL đã lập chỉ mục.
- Average response time giúp phát hiện file type có phản hồi chậm.
- Tăng request có thể liên quan đến cập nhật, liên kết mới, thay đổi cấu trúc hoặc hành vi crawl khác.

### Quy trình điều tra

1. Mở Search Console property.
2. Vào Settings → Crawl stats.
3. Xem breakdown theo file type.
4. Chọn PDF hoặc Audio để xem request và response time.
5. Đối chiếu thời điểm tăng lỗi với thay đổi server/CDN.
6. Kiểm tra URL mẫu và response header.
7. Xem log server nếu cần xác nhận request và mã phản hồi.
8. Phân biệt lỗi truy cập với vấn đề index hoặc chất lượng nội dung.

Đối với URL trang HTML, dùng Page Indexing và URL Inspection để kiểm tra trạng thái trang. Đối với file không phải HTML, cần kiểm tra HTTP header và khả năng truy cập của chính tài nguyên; không giả định mọi báo cáo HTML áp dụng giống hệt cho file media.

## 17. Kiểm tra file PDF và audio bằng lệnh HTTP

Có thể dùng công cụ mạng hoặc terminal để kiểm tra response header.

Ví dụ với curl:

~~~bash
curl -I https://example.com/downloads/bao-cao-2026.pdf
curl -I https://example.com/media/tap-12.mp3
~~~

Kiểm tra:

- HTTP status.
- Content-Type.
- Content-Length.
- Content-Disposition nếu có.
- Cache-Control.
- Location nếu redirect.
- Link rel=canonical nếu PDF cần canonical.
- X-Robots-Tag nếu cần noindex.
- Accept-Ranges hoặc phản hồi range nếu audio cần tua.

Đối với file lớn, có thể kiểm tra request range:

~~~bash
curl -sS -D - -o /dev/null -H "Range: bytes=0-1023" https://example.com/media/tap-12.mp3
~~~

Máy chủ có thể trả 206 Partial Content khi hỗ trợ range. Cần xác minh bằng response thực tế; không phải mọi hệ thống đều có cùng cấu hình.

Không tải hàng loạt file lớn chỉ để kiểm tra SEO. Chọn URL đại diện và dùng log/CDN metrics khi cần đánh giá ở quy mô lớn.

## 18. Đo lường hành vi sử dụng audio và PDF

Search Console đo hiệu suất tìm kiếm; analytics đo hành vi trên website. Cần thiết kế event theo mục tiêu của tài nguyên.

### Audio

Có thể theo dõi:

- audio_play.
- audio_pause.
- audio_resume.
- audio_complete.
- audio_progress.
- audio_error.
- audio_download.

Các tham số hữu ích:

- content_id.
- episode_title.
- audio_duration.
- progress_percent.
- player_location.
- page_type.
- content_language.

Không gửi dữ liệu nhạy cảm hoặc nội dung biểu mẫu trong event. Không tạo event cho mọi giây phát vì có thể tạo lượng dữ liệu lớn và khó phân tích.

### PDF

Có thể theo dõi:

- pdf_link_click.
- pdf_open.
- pdf_download nếu có thể xác nhận hành động tải.
- pdf_preview_open.
- document_version.
- document_id.

GA4 Enhanced Measurement có thể tự ghi nhận một số click tải file theo danh sách phần mở rộng được hỗ trợ. Hãy kiểm tra cấu hình hiện tại và danh sách file extension; không giả định mọi PDF viewer hoặc audio player đều tự động được đo đầy đủ.

Một click vào liên kết PDF không nhất thiết chứng minh người dùng đã tải xong hoặc đọc tài liệu. Nếu cần đo hoàn tất, phải có cơ chế đo phù hợp với cách phục vụ file và trình xem.

### Kết nối với mục tiêu kinh doanh

Tùy loại tài nguyên, theo dõi:

- Đăng ký nhận tin sau khi nghe podcast.
- Đăng ký khóa học sau khi nghe bài giảng.
- Yêu cầu tư vấn sau khi đọc white paper.
- Đăng ký dùng thử sau khi tải catalogue.
- Mua hàng sau khi đọc hướng dẫn hoặc bảng thông số.

Đọc số lượt tải cùng với conversion, không xem số lượt tải là giá trị cuối cùng.

## 19. Trải nghiệm người dùng và khả năng tiếp cận

SEO và accessibility thường hỗ trợ nhau vì cả hai đều cần nội dung có cấu trúc, dễ hiểu và có thể truy cập.

### Audio

- Có transcript dễ tìm.
- Có player điều khiển bằng bàn phím.
- Có nhãn rõ cho nút phát, tạm dừng và tua.
- Hiển thị thời lượng và trạng thái.
- Có thể điều chỉnh âm lượng.
- Không tự phát âm thanh gây bất ngờ.
- Transcript có thể đọc bằng screen reader.
- Có mô tả âm thanh quan trọng khi nội dung phụ thuộc vào âm thanh đó.

### PDF

- Có heading có cấu trúc.
- Có thẻ PDF phù hợp.
- Có thứ tự đọc đúng.
- Bảng có header và quan hệ rõ.
- Hình ảnh có alternative text khi cần.
- Màu sắc và độ tương phản dễ đọc.
- Có bookmark/mục lục cho tài liệu dài.
- Ngôn ngữ tài liệu được khai báo.
- Có phiên bản HTML hoặc định dạng thay thế nếu người dùng cần.

Không nên biến trang HTML thành một bản sao khó đọc chỉ để thêm văn bản cho crawler. Nội dung cần phục vụ người dùng thật.

## 20. Quyền sử dụng, bảo mật và nội dung nhúng

Tài nguyên có thể được chia sẻ rộng rãi sau khi xuất hiện trong Search. Trước khi cho phép index, cần xác định quyền phát hành.

Kiểm tra:

- Bản quyền âm thanh, nhạc nền và giọng nói.
- Quyền sử dụng hình ảnh hoặc tài liệu đính kèm.
- Thông tin cá nhân trong bản ghi.
- Dữ liệu khách hàng trong PDF.
- Điều khoản sử dụng và giấy phép.
- Quyền truy cập của đối tác.
- Thời hạn công khai.
- Nội dung cần gỡ hoặc thay thế.

Nếu tài nguyên chỉ dành cho người dùng đã đăng nhập, cần bảo vệ bằng xác thực thực sự. Không để file công khai rồi chỉ ẩn liên kết bằng CSS hoặc JavaScript.

Nếu cần ngừng xuất bản một tài liệu, xác định nên trả 404/410, redirect sang phiên bản thay thế hay dùng noindex. Việc chọn cách xử lý phụ thuộc tài liệu có bản thay thế và giá trị lịch sử hay không.

## 21. Chẩn đoán khi PDF không xuất hiện trong Search

Một PDF không xuất hiện có thể do nhiều nguyên nhân. Hãy điều tra từ khả năng truy cập đến chất lượng nội dung.

### Kiểm tra kỹ thuật

- URL có trả HTTP 200 không?
- Content-Type có phải application/pdf không?
- Googlebot có bị chặn bởi robots hoặc firewall không?
- Có yêu cầu đăng nhập hoặc cookie không?
- File có lỗi hoặc bị hỏng không?
- PDF có lớp văn bản có thể trích xuất không?
- Có X-Robots-Tag noindex không?
- Canonical có trỏ sang URL khác không?
- Có liên kết HTML crawlable đến file không?
- URL có bị redirect hoặc tạo nhiều bản sao không?

### Kiểm tra nội dung

- Tài liệu có đủ hữu ích và khác biệt không?
- Title và nội dung có mô tả đúng chủ đề không?
- PDF có chỉ là bản scan khó đọc không?
- Có quá nhiều trang trống hoặc nội dung lặp không?
- Phiên bản đã cũ hoặc không còn liên quan không?
- Trang HTML tương đương có thể được chọn làm canonical không?

### Công cụ kiểm tra

- Search Console URL Inspection cho URL trang và tín hiệu crawl phù hợp.
- Crawl Stats để xem Google có request file PDF không.
- HTTP headers bằng curl hoặc công cụ kiểm tra mạng.
- PDF reader để xác minh văn bản có thể chọn và tìm.
- Search bằng filetype:pdf như một phép kiểm tra mẫu, không phải báo cáo index đầy đủ.

## 22. Chẩn đoán khi audio có lượt nghe nhưng không có tìm kiếm

Lượt nghe từ ứng dụng podcast, mạng xã hội hoặc người dùng trực tiếp không đồng nghĩa nội dung có khả năng được tìm thấy trong Google Search.

Kiểm tra:

- Mỗi tập có trang HTML riêng chưa?
- Trang có tiêu đề và mô tả cụ thể không?
- Transcript có thể đọc trong HTML không?
- Trang có liên kết nội bộ crawlable không?
- URL có ổn định và trả HTTP 200 không?
- Nội dung có chủ đề tìm kiếm rõ không?
- Trang có trùng lặp với tập khác hoặc bản phát hành khác không?
- Nội dung có thực sự hữu ích với người tìm kiếm không?
- Player có hoạt động trên mobile không?

Nếu Googlebot chỉ có thể tải file audio, không có nghĩa Google sẽ hiểu đầy đủ nội dung được nói. Bổ sung transcript và ngữ cảnh văn bản trên trang là bước quan trọng để nội dung có thể được tìm thấy theo chủ đề.

## 23. Quản lý tài nguyên đa định dạng và nội dung trùng lặp

Một nội dung có thể tồn tại dưới nhiều định dạng:

- Bài HTML.
- PDF.
- Audio.
- EPUB.
- Slide.
- Transcript.
- Bản tóm tắt.

Hãy lập bản đồ quan hệ giữa các phiên bản:

| Nội dung | URL | Vai trò | Trạng thái tìm kiếm |
|---|---|---|---|
| Bài giới thiệu | /huong-dan/ | Trang nội dung chính | Index nếu có giá trị |
| PDF đầy đủ | /downloads/huong-dan.pdf | Bản tải/in | Index hoặc canonical theo chiến lược |
| Audio | /media/huong-dan.mp3 | Bản nghe | Dẫn từ trang HTML; không giả định raw audio được index |
| Transcript | /huong-dan/transcript/ | Bản văn bản | Index nếu có giá trị độc lập |
| EPUB | /downloads/huong-dan.epub | Bản đọc trên thiết bị | Kiểm tra định dạng và mục tiêu index |

Không cần tạo URL index riêng cho mọi bản chuyển đổi. Nếu transcript chỉ là nội dung trùng hoàn toàn với trang HTML, hãy cân nhắc tích hợp vào trang chính. Nếu transcript có giá trị độc lập như bản ghi đã biên tập, có thể có trang riêng với nội dung và mục đích rõ.

## 24. Quy trình xuất bản một tài nguyên mới

### Trước khi xuất bản

1. Xác định loại tài nguyên và mục tiêu index.
2. Kiểm tra quyền sử dụng và nội dung nhạy cảm.
3. Chuẩn bị tên file và URL ổn định.
4. Kiểm tra định dạng, metadata và khả năng đọc.
5. Tạo trang HTML giới thiệu.
6. Viết tóm tắt, transcript hoặc nội dung xem trước.
7. Xác định canonical, noindex và sitemap.
8. Chuẩn bị tracking event phù hợp.

### Khi xuất bản

1. Đưa file lên nơi lưu trữ công khai hoặc hệ thống có quyền truy cập phù hợp.
2. Kiểm tra HTTP status và Content-Type.
3. Kiểm tra URL file trên trình duyệt.
4. Đặt liên kết crawlable từ trang HTML.
5. Cập nhật sitemap cho trang HTML và tài nguyên cần thiết.
6. Kiểm tra canonical hoặc X-Robots-Tag.
7. Kiểm tra player/PDF viewer trên desktop và mobile.

### Sau khi xuất bản

1. Kiểm tra response và các redirect.
2. Kiểm tra URL trang bằng Search Console.
3. Xem Crawl Stats khi cần điều tra request PDF/Audio.
4. Theo dõi trạng thái index của URL có mục tiêu index.
5. Kiểm tra event nghe/tải và key events.
6. Rà soát lỗi truy cập và phản hồi người dùng.
7. Cập nhật phiên bản khi nội dung thay đổi.

Không có thời hạn index cố định. Sitemap và yêu cầu recrawl là tín hiệu khám phá, không phải cam kết hiển thị.

## 25. Ví dụ thực hành: một tập podcast cần được tìm thấy qua chủ đề

Tình huống giả định:

Một doanh nghiệp xuất bản podcast về thiết kế website. Tập 18 nói về cách cải thiện trải nghiệm mobile. Hiện tại website chỉ có file MP3 và một trang danh sách tập, không có transcript.

### Vấn đề

- Trang danh sách có nhiều tập nhưng không mô tả riêng từng tập.
- Người dùng không thể tìm một nội dung cụ thể trong bản ghi.
- Google có ít văn bản để hiểu chủ đề chi tiết của tập.
- URL file audio không nên được xem là URL tìm kiếm chính chỉ vì nó phát được.

### Hướng xử lý

1. Tạo trang HTML riêng cho tập 18.
2. Viết title và mô tả cụ thể.
3. Thêm người dẫn, khách mời, ngày phát hành và thời lượng.
4. Thêm player với URL audio ổn định.
5. Xuất transcript đã kiểm tra.
6. Chia transcript theo các chủ đề hoặc timestamp.
7. Liên kết từ trang podcast, bài viết liên quan và trang series.
8. Đưa trang HTML vào sitemap.
9. Dùng AudioObject nếu cần mô tả ngữ nghĩa, không hứa hẹn rich result.
10. Theo dõi traffic landing page và event nghe.

### Tiêu chí hoàn tất

- Trang tập có nội dung hữu ích ngay cả khi người dùng không phát audio.
- Transcript chính xác và có thể đọc.
- Player hoạt động trên thiết bị phổ biến.
- URL audio công khai và ổn định.
- Liên kết đến trang tập là crawlable.
- Analytics phân biệt click play, progress và complete.

## 26. Ví dụ thực hành: PDF scan không có văn bản

Tình huống giả định:

Một catalogue sản phẩm được tải lên dưới dạng PDF gồm các trang ảnh scan. Người dùng có thể xem nhưng không thể chọn hoặc tìm văn bản trong file.

### Vấn đề

- Nội dung không có lớp text thực.
- Tên sản phẩm và thông số chỉ xuất hiện trong hình ảnh.
- Trình đọc màn hình không thể hiểu cấu trúc.
- Search engine có thể không trích xuất được nội dung mong muốn.

### Hướng xử lý

1. Chạy OCR để tạo lớp văn bản.
2. Kiểm tra tên sản phẩm, mã SKU, giá và đơn vị.
3. Tạo heading và bookmark.
4. Gắn thẻ cấu trúc PDF khi có thể.
5. Kiểm tra thứ tự đọc và bảng.
6. Tạo trang HTML giới thiệu catalogue.
7. Kiểm tra Content-Type và response.
8. Chọn canonical giữa HTML và PDF theo mục tiêu.
9. Kiểm tra bằng thao tác tìm kiếm văn bản trong PDF reader.
10. Theo dõi crawl và index sau khi xuất bản.

### Tiêu chí hoàn tất

- Văn bản có thể chọn, tìm và sao chép.
- OCR không làm sai thông tin sản phẩm.
- PDF có tiêu đề và metadata phù hợp.
- HTML cung cấp tóm tắt và liên kết tải.
- Canonical nhất quán.
- Tài liệu dễ dùng trên mobile và công nghệ hỗ trợ.

## 27. Ví dụ thực hành: HTML và PDF cùng chứa một báo cáo

Tình huống giả định:

Một báo cáo nghiên cứu có bản HTML đầy đủ và file PDF tải xuống. Hai phiên bản gần như giống nhau, nhưng Google đang hiển thị PDF trong khi nhóm nội dung muốn người dùng đến trang HTML có biểu đồ tương tác và liên kết liên quan.

### Hướng xử lý

1. Xác nhận HTML chứa nội dung chính và phục vụ mục tiêu người dùng tốt hơn.
2. Giữ URL PDF cho nhu cầu tải xuống.
3. Trả rel=canonical HTTP header từ PDF trỏ đến URL HTML nếu hai phiên bản tương đương và muốn HTML là canonical.
4. Kiểm tra URL canonical tuyệt đối và phản hồi header.
5. Giữ liên kết tải PDF trên trang HTML.
6. Cập nhật sitemap theo URL chuẩn.
7. Kiểm tra redirect và liên kết nội bộ.
8. Theo dõi Google chọn canonical sau khi crawl lại.

### Tiêu chí hoàn tất

- HTML là URL chuẩn theo tín hiệu đã triển khai.
- PDF vẫn tải được cho người dùng.
- Không có canonical mâu thuẫn.
- Các liên kết nội bộ trỏ đúng URL.
- Sitemap không ưu tiên URL không chuẩn.

## 28. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Cho rằng mọi file có thể phát đều được Google index | Đặt kỳ vọng sai về audio | Phân biệt Crawl Stats và danh sách file indexable |
| Chỉ xuất bản MP3 mà không có trang HTML | Thiếu văn bản và ngữ cảnh | Tạo trang tập với transcript |
| Dùng transcript tự động chưa kiểm tra | Nội dung sai tên riêng, số liệu và thuật ngữ | Biên tập và kiểm chứng transcript |
| Chỉ có PDF scan | Nội dung khó trích xuất và khó tiếp cận | OCR và tạo lớp text |
| Dùng robots.txt để noindex PDF | Google có thể không đọc được chỉ thị | Dùng X-Robots-Tag và cho phép crawl |
| Dùng canonical không nhất quán | Google nhận tín hiệu URL chuẩn mâu thuẫn | Chọn một phiên bản chuẩn và đồng bộ header/link |
| Tạo trang HTML chỉ có nút download | Trang thiếu giá trị độc lập | Viết tóm tắt, mục lục, tác giả và ngữ cảnh |
| Đổi URL file liên tục | Liên kết cũ và tín hiệu khám phá bị mất | Dùng URL ổn định hoặc redirect |
| Dùng URL có token hết hạn | Crawler và người dùng không truy cập ổn định | Cung cấp URL công khai ổn định cho tài nguyên công khai |
| Trả sai Content-Type | Khó xử lý định dạng và phát file | Cấu hình MIME type chính xác |
| Nhầm request Audio với audio đã index | Báo cáo crawl bị diễn giải sai | Kiểm tra khả năng index riêng |
| Đưa mọi file vào sitemap | Sitemap chứa nhiều URL không có mục tiêu | Chỉ gửi URL quan trọng, hợp lệ |
| Không theo dõi tải và phát | Không hiểu hành vi sau truy cập | Đo event và key event phù hợp |
| Bỏ qua bản quyền và quyền riêng tư | Rủi ro khi tài nguyên được chia sẻ rộng | Kiểm tra quyền phát hành trước khi public |

## 29. Checklist quản lý audio, PDF và tài nguyên tải xuống

### Chiến lược nội dung

- [ ] Đã xác định mục tiêu index của từng tài nguyên.
- [ ] Đã xác định trang HTML chính và quan hệ với file tải xuống.
- [ ] Nội dung có giá trị riêng và không chỉ là bản sao mỏng.
- [ ] Đã chuẩn bị transcript hoặc lớp văn bản khi phù hợp.
- [ ] Đã kiểm tra quyền sử dụng và thông tin nhạy cảm.

### Kỹ thuật

- [ ] URL ổn định và có thể truy cập.
- [ ] HTTP status chính xác.
- [ ] Content-Type phù hợp.
- [ ] Không có redirect chain không cần thiết.
- [ ] Canonical hoặc X-Robots-Tag đúng mục tiêu.
- [ ] Robots.txt không chặn crawler đọc chỉ thị cần thiết.
- [ ] Liên kết HTML dùng anchor và href.
- [ ] Sitemap chứa URL phù hợp.
- [ ] File lớn được phục vụ ổn định.
- [ ] CDN/cache và range request được kiểm tra khi cần.

### Trải nghiệm

- [ ] Audio player hoạt động và có điều khiển.
- [ ] Transcript dễ tìm và dễ đọc.
- [ ] PDF có văn bản chọn được.
- [ ] PDF có heading, mục lục và thứ tự đọc phù hợp.
- [ ] Tài nguyên dùng được trên mobile.
- [ ] Có hỗ trợ công nghệ trợ năng.
- [ ] Link tải mô tả rõ file và định dạng.

### Đo lường

- [ ] Đã phân biệt crawl, processing và indexing.
- [ ] Đã kiểm tra Crawl Stats theo file type khi cần.
- [ ] Đã kiểm tra URL trang bằng Search Console.
- [ ] Đã cấu hình event nghe, xem trước hoặc tải file.
- [ ] Đã xác định key events và giá trị kinh doanh.
- [ ] Đã ghi nhận phiên bản và ngày cập nhật.

## 30. Kết luận

Quản lý nội dung âm thanh, PDF và tài nguyên tải xuống cần bắt đầu từ mục tiêu tìm kiếm của từng loại file. PDF có văn bản là định dạng Google công bố có thể lập chỉ mục; PDF scan cần lớp văn bản đáng tin cậy. Với audio, Crawl Stats có thể ghi nhận request loại Audio nhưng điều đó không chứng minh file âm thanh được index như nội dung Search. Hãy tạo trang HTML có tiêu đề, mô tả, transcript và liên kết rõ ràng để nội dung được khám phá và hiểu trong ngữ cảnh. Quản lý URL, Content-Type, canonical, X-Robots-Tag, robots.txt và sitemap theo mục tiêu thực tế; đồng thời bảo đảm tài nguyên tải nhanh, truy cập được, có quyền phát hành và dễ sử dụng. Cuối cùng, đo cả khả năng tìm thấy, lượt nghe/tải và hành động sau truy cập để biết tài nguyên có thực sự phục vụ người dùng và mục tiêu kinh doanh hay không.

## Tài liệu tham khảo chính thức

- [Google Search Central – File types indexable by Google](https://developers.google.com/search/docs/crawling-indexing/indexable-file-types): danh sách định dạng tài liệu và media có thể lập chỉ mục.
- [Google Search Console Help – Crawl Stats report](https://support.google.com/webmasters/answer/9679690): phân loại request theo HTML, PDF, Audio, Video và các loại tài nguyên khác.
- [Google Search Central – Robots meta tag and X-Robots-Tag](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag): kiểm soát lập chỉ mục cho file không phải HTML.
- [Google Search Central – How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): rel=canonical qua HTTP header cho tài liệu như PDF.
- [Google Search Central – Link best practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable): liên kết crawlable và anchor text.
- [Google Search Central – SEO guide for developers](https://developers.google.com/search/docs/fundamentals/get-started-developers): nội dung văn bản, HTML ngữ nghĩa và khả năng hiểu nội dung.
- [Schema.org – AudioObject](https://schema.org/AudioObject): vocabulary mô tả đối tượng âm thanh.

*Phạm vi hỗ trợ định dạng được đối chiếu với tài liệu Google hiện hành ngày 15/12/2026. Danh sách file và quy tắc crawl/index có thể thay đổi; hãy kiểm tra tài liệu chính thức tại thời điểm triển khai.*
