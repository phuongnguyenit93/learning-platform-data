# Kiểm tra khả năng phát, truy cập và khám phá tài nguyên video

Một video có thể phát bình thường với người đang mở website nhưng vẫn không được công cụ tìm kiếm khám phá hoặc lập chỉ mục. Ngược lại, trang có thể khai báo VideoObject và xuất hiện trong sitemap nhưng người dùng lại gặp lỗi phát, không tua được hoặc không xem được phụ đề. Vì vậy, kiểm tra SEO video cần đánh giá riêng ba câu hỏi: video có phát ổn định không, người dùng và crawler có truy cập được tài nguyên không, và công cụ tìm kiếm có đủ thông tin để khám phá đúng video trên đúng trang không.

Khả năng phát liên quan đến player, định dạng, codec, manifest, segment, máy chủ phân phối và thiết bị. Khả năng truy cập liên quan đến URL, quyền truy cập, robots.txt, HTTP status, header, CDN, CORS và cách JavaScript tải video. Khả năng khám phá liên quan đến trang xem video, vị trí nổi bật, thumbnail, metadata, VideoObject, video sitemap và tín hiệu trong Search Console.

Bài học này hướng dẫn kiểm tra toàn bộ chuỗi từ trang HTML đến file video hoặc luồng streaming, từ trình duyệt của người dùng đến crawler của Google. Người học sẽ biết cách tái hiện lỗi phát, kiểm tra request mạng, xác minh thumbnail và nội dung video có thể crawl, xây dựng sitemap và structured data phù hợp, đọc báo cáo Video indexing, rồi lập ma trận xử lý theo nguyên nhân.

## 1. Ba lớp cần kiểm tra: phát, truy cập và khám phá

Ba lớp có liên quan nhưng không thay thế nhau.

| Lớp | Câu hỏi chính | Bằng chứng thường dùng |
|---|---|---|
| Khả năng phát | Người dùng có xem, dừng, tua và nghe được video không? | Player, browser console, Network, thiết bị thật |
| Khả năng truy cập | Trình duyệt và crawler có tải được trang, thumbnail, manifest và video không? | HTTP status, headers, robots, CDN/WAF, fetch test |
| Khả năng khám phá | Search engine có nhận diện video, trang xem và metadata không? | HTML/rendered DOM, VideoObject, video sitemap, Search Console |

Một số ví dụ:

- Video phát được trong trình duyệt đã đăng nhập nhưng crawler không truy cập được vì URL cần cookie.
- Trang có VideoObject hợp lệ nhưng video nằm sâu dưới nội dung, không phải nội dung chính của trang.
- Thumbnail tải được nhưng URL video trả 403 từ CDN.
- File MP4 truy cập được nhưng player không phát vì codec không tương thích.
- Trang có thể phát video nhưng không có URL ổn định hoặc metadata để crawler nhận diện.
- Video được tải bằng JavaScript sau khi click, khiến crawler không phát hiện được trong lần render ban đầu.

Khi audit, không kết luận toàn bộ video tốt chỉ vì một lớp kiểm tra đã đạt.

## 2. Xác định trang nào thực sự là trang xem video

Google cần hiểu video nào gắn với trang nào và vai trò của video trong nội dung trang. Một trang xem video (watch page) là trang mà mục đích chính là cho người dùng xem một video cụ thể.

### 2.1. Dấu hiệu của watch page

Một watch page thường có:
- Một video chính được đặt nổi bật.
- Tiêu đề và mô tả tập trung vào video đó.
- Player xuất hiện rõ ràng trong vùng nội dung chính.
- Video là lý do chính khiến người dùng truy cập trang.
- Metadata và thumbnail mô tả đúng video.
- Trang không chỉ là danh sách liên kết đến nhiều video không có video chính.

Ví dụ phù hợp:
- Trang xem một video hướng dẫn cài đặt phần mềm.
- Trang xem bản ghi webinar.
- Trang xem video giới thiệu một sản phẩm.
- Trang xem một video bài giảng cụ thể.

### 2.2. Trang bài viết có nhúng video

Một bài viết có thể nhúng video để minh họa nội dung. Nếu mục đích chính vẫn là đọc bài viết và video chỉ là phần bổ trợ, không nên mặc định đây là watch page.

Trong trường hợp này:
- Bài viết cần có nội dung độc lập và hữu ích.
- Video có thể được mô tả như một phần của trang.
- Không ép trang thành trang xem video chỉ để nhắm tới video rich result.
- Nếu video có giá trị độc lập và cần được tìm thấy riêng, cân nhắc tạo watch page riêng với nội dung và URL rõ ràng.

### 2.3. Một trang có nhiều video

Nếu trang có nhiều video:
- Xác định video chính nếu có.
- Không gắn metadata của video A vào player của video B.
- Không khai báo nhiều VideoObject như thể tất cả đều là nội dung chính nếu trang không thể hiện như vậy.
- Có thể tạo một trang riêng cho từng video quan trọng.
- Trang danh mục có thể dùng cấu trúc danh sách phù hợp và liên kết đến watch page.

### 2.4. Kiểm tra mức độ nổi bật

Hãy xem trang ở cả desktop và mobile:
- Player có dễ nhận thấy không?
- Video có nằm trong nội dung chính không?
- Người dùng có phải cuộn qua nhiều quảng cáo hoặc nội dung không liên quan không?
- Video có bị che bởi popup hoặc banner không?
- Kích thước player có đủ để xem không?
- Trang có hiển thị tiêu đề và mô tả đúng video không?

Một video bị giấu sau tab, accordion hoặc thao tác không rõ ràng có thể khó được người dùng và crawler phát hiện. Nếu cần tải lười, phải bảo đảm URL và metadata vẫn có thể được khám phá.

## 3. Kiểm tra player và phần tử HTML video

HTML5 video là cách phổ biến để phát video trực tiếp trong trình duyệt. Cần xác minh player có sử dụng phần tử video, iframe embed hoặc một giải pháp streaming khác và cách tài nguyên được tải.

### 3.1. Kiểm tra phần tử video

Ví dụ cơ bản:

~~~html
<video
  controls
  playsinline
  preload="metadata"
  width="1280"
  height="720"
  poster="/media/video-demo-poster.jpg"
>
  <source src="/media/video-demo.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/video-demo-vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default
  >
  Trình duyệt của bạn không hỗ trợ phát video HTML.
</video>
~~~

Các thuộc tính cần hiểu:
- controls: hiển thị điều khiển phát.
- playsinline: cho phép phát inline trên thiết bị hỗ trợ.
- preload: gợi ý mức độ tải trước; không phải lệnh bắt buộc trình duyệt phải tải toàn bộ.
- width và height: cung cấp kích thước dự kiến cho bố cục.
- poster: ảnh đại diện trước khi phát.
- source: nguồn video.
- track: phụ đề, captions hoặc metadata dạng văn bản.

### 3.2. Kiểm tra iframe embed

Video từ nền tảng bên thứ ba có thể được nhúng bằng iframe. Kiểm tra:
- URL iframe có ổn định không?
- Trang embed có truy cập công khai không?
- Có yêu cầu đăng nhập hoặc consent không?
- Iframe có bị chặn bởi CSP hoặc X-Frame-Options không?
- Player có hiển thị trên mobile không?
- Kích thước iframe có được dành trước không?
- Google có thể khám phá URL video và thumbnail không?

Iframe phát được không đồng nghĩa mọi thông tin video đều có thể được crawler của website chủ truy cập. Cần kiểm tra cách nền tảng nhúng cung cấp metadata và khả năng khám phá.

### 3.3. Kiểm tra JavaScript player

Một số player được tạo hoàn toàn bằng JavaScript. Kiểm tra:
- Player có xuất hiện trong rendered DOM không?
- URL video hoặc embed có được tạo sau khi tải script không?
- Có lỗi JavaScript khiến player không khởi tạo không?
- Tài nguyên player có bị chặn bởi CSP, consent hoặc ad blocker không?
- Crawler có cần click để tạo player không?
- Video URL có xuất hiện trong DOM hoặc sitemap theo cách crawler có thể khám phá không?

Không dựa vào việc player chạy được sau khi người dùng click để kết luận crawler cũng có thể tìm thấy video. Cần kiểm tra HTML ban đầu, rendered DOM và URL tài nguyên.

## 4. Kiểm tra định dạng, codec và khả năng tương thích

Một file có đuôi MP4 không bảo đảm mọi trình duyệt phát được. Container và codec là hai khái niệm khác nhau.

- Container: định dạng đóng gói các luồng hình, tiếng và metadata, ví dụ MP4 hoặc WebM.
- Video codec: cách nén hình ảnh, ví dụ H.264, VP9 hoặc AV1.
- Audio codec: cách nén âm thanh, ví dụ AAC hoặc Opus.

Khả năng phát phụ thuộc hệ điều hành, browser, phần cứng, codec và chính sách hỗ trợ.

### 4.1. MP4 và H.264

MP4 kết hợp H.264 video và AAC audio thường có độ tương thích rộng trên nhiều thiết bị. Tuy nhiên, phải kiểm tra profile, level, audio track và encoding thực tế.

Một file có thể:
- Phát trên desktop nhưng không phát trên một thiết bị cũ.
- Có hình nhưng không có tiếng do audio codec.
- Tua chậm vì metadata hoặc cách máy chủ phục vụ.
- Không phát vì file bị lỗi hoặc upload chưa hoàn tất.

### 4.2. WebM, VP9 và AV1

WebM với VP9 hoặc AV1 có thể giảm dung lượng ở chất lượng tương đương trong các điều kiện phù hợp. Khả năng giải mã phụ thuộc browser, thiết bị và phần cứng.

Có thể cung cấp nhiều source:

~~~html
<video controls playsinline preload="metadata" poster="/media/demo.jpg">
  <source src="/media/demo-av1.webm" type="video/webm; codecs=av01">
  <source src="/media/demo-vp9.webm" type="video/webm; codecs=vp9">
  <source src="/media/demo-h264.mp4" type="video/mp4">
</video>
~~~

Ví dụ chỉ minh họa cách khai báo source. MIME type và codec string phải khớp với file thật. Không khai báo source sai codec chỉ để trình duyệt thử tải.

### 4.3. Kiểm tra bằng Media panel và công cụ media

Chrome DevTools có thể cung cấp thông tin về player và trạng thái media. Tùy phiên bản, Media panel hiển thị:
- Player properties.
- Events.
- Messages.
- Video decoder.
- Audio/video state.
- Buffer và pipeline.

Có thể dùng công cụ phân tích media ở máy phát triển để xác minh codec, thời lượng, độ phân giải và bitrate. Không cần thay đổi file gốc trong quá trình audit.

### 4.4. Kiểm tra độ phân giải và bitrate

Video bitrate quá cao có thể gây buffering trên mạng yếu. Độ phân giải lớn không tự động tạo trải nghiệm tốt nếu người dùng xem trên màn hình nhỏ hoặc kết nối hạn chế.

Kiểm tra:
- Resolution.
- Frame rate.
- Video bitrate.
- Audio bitrate.
- Keyframe interval.
- Duration.
- File size.
- Codec profile.
- Audio track.

Cần có profile phù hợp cho desktop và mobile hoặc sử dụng adaptive bitrate streaming.

## 5. Kiểm tra adaptive streaming: HLS và MPEG-DASH

Video dài hoặc có nhiều mức chất lượng thường được phân phối qua adaptive bitrate streaming. Player tải manifest, chọn rendition phù hợp với mạng và tải các segment theo thời gian.

### 5.1. HLS

HLS thường dùng manifest dạng M3U8. Manifest có thể là master playlist trỏ đến nhiều variant playlist, mỗi variant đại diện một độ phân giải hoặc bitrate.

Kiểm tra:
- URL manifest có truy cập được không?
- Master playlist có trỏ đến variant hợp lệ không?
- Variant playlist có tồn tại không?
- Segment có tải được không?
- Token hoặc chữ ký URL có hết hạn không?
- CDN có cache manifest và segment đúng không?
- Player có nhận đúng MIME type không?

### 5.2. MPEG-DASH

DASH thường sử dụng manifest MPD mô tả adaptation set và representation. Player chọn representation phù hợp với băng thông và thiết bị.

Kiểm tra:
- MPD có trả về status thành công không?
- URL segment trong MPD có đúng không?
- Segment có được phân phối qua CDN không?
- Timeline và duration có nhất quán không?
- CORS và MIME type có đúng không?
- DRM hoặc token có gây lỗi với người dùng hợp lệ không?

### 5.3. Không chỉ kiểm tra manifest

Manifest trả 200 nhưng video vẫn không phát nếu:
- Segment bị 403/404.
- URL ký hết hạn.
- CORS chặn request.
- Codec không hỗ trợ.
- Segment không có trong CDN.
- Keyframe hoặc timestamp sai.
- DRM license server không phản hồi.

Hãy theo request chain từ manifest đến segment và license endpoint khi được phép kiểm tra.

### 5.4. Adaptive bitrate và SEO

Adaptive streaming cải thiện khả năng phát trên nhiều điều kiện mạng, nhưng không tự động giúp video được index. Crawler cần có khả năng khám phá trang, thumbnail và thông tin video; player cần cung cấp URL và metadata theo cách có thể truy cập.

Không coi manifest M3U8 hoặc MPD là thay thế cho watch page, VideoObject hoặc video sitemap.

## 6. Kiểm tra HTTP và khả năng tải file video

Network panel giúp xác định trình duyệt có lấy được video, manifest, segment và thumbnail hay không.

### 6.1. Status code

| Status | Ý nghĩa | Cần kiểm tra |
|---|---|---|
| 200 | Request thành công | Nội dung có đúng loại tài nguyên không? |
| 206 | Partial Content | Range response có đúng byte range không? |
| 301/302 | Redirect | URL cuối có ổn định và truy cập được không? |
| 403 | Bị từ chối | WAF, token, quyền truy cập, hotlink protection |
| 404 | Không tìm thấy | File, manifest, segment hoặc thumbnail có bị xóa không? |
| 410 | Đã gỡ | Nội dung đã bị ngừng vĩnh viễn hay chưa? |
| 416 | Range không hợp lệ | Range, kích thước file và proxy có lỗi không? |
| 429 | Quá nhiều request | Rate limit và CDN policy |
| 5xx | Lỗi máy chủ | Origin, storage, CDN và backend |

Không chỉ xem request document. Hãy lọc theo media, fetch và XHR để nhìn toàn bộ chuỗi tài nguyên.

### 6.2. HTTP Range Requests

Trình duyệt thường cần tải một phần của file để tua đến vị trí khác mà không tải lại toàn bộ. Máy chủ có thể hỗ trợ byte range và trả 206 Partial Content.

Header thường gặp:
- Request: Range: bytes=0-1048575
- Response: Accept-Ranges: bytes
- Response: Content-Range: bytes 0-1048575/73400320
- Response: Content-Length: 1048576

Ví dụ minh họa:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Accept-Ranges: bytes
Content-Range: bytes 0-1048575/73400320
Content-Length: 1048576
~~~

Nếu range request bị proxy hoặc CDN xử lý sai, video có thể phát được từ đầu nhưng tua bị lỗi hoặc tải chậm. Cần kiểm tra cả origin và edge.

### 6.3. Content-Type

Một số MIME type thường gặp:
- video/mp4 cho MP4.
- video/webm cho WebM.
- application/vnd.apple.mpegurl hoặc application/x-mpegURL cho HLS manifest tùy hệ thống.
- application/dash+xml cho DASH MPD.
- text/vtt cho WebVTT captions.

MIME type phải phù hợp với nội dung. Đừng để server trả HTML error page với Content-Type video/mp4; player có thể báo lỗi khó hiểu.

### 6.4. Content-Length và transfer

Kiểm tra:
- File có kích thước hợp lý không?
- Response có bị cắt giữa chừng không?
- CDN có nén hoặc biến đổi nội dung không phù hợp không?
- Range response có đúng tổng kích thước không?
- Storage có đủ dữ liệu không?
- Connection có reset trong lúc tải không?

Nếu file lớn, cần kiểm tra timeout và giới hạn tải của CDN/origin.

### 6.5. CORS cho media cross-origin

Nếu trang ở một domain và video ở domain khác, browser có thể áp dụng CORS tùy cách tải, canvas, credentials và API player sử dụng.

Kiểm tra:
- Access-Control-Allow-Origin.
- Access-Control-Allow-Credentials nếu có credentials.
- Preflight khi cần.
- Header expose cho metadata hoặc range khi player cần.
- CORS nhất quán trên manifest và segment.

Không mở CORS cho mọi origin nếu không cần. Chỉ cho phép origin hợp lệ theo thiết kế bảo mật.

## 7. Kiểm tra robots.txt, quyền truy cập và crawler

Một video có thể phát với người dùng đã đăng nhập nhưng không thể truy cập với crawler công khai. Cần kiểm tra quyền ở từng tài nguyên, không chỉ trang HTML.

### 7.1. Các tài nguyên cần truy cập

- Watch page.
- Thumbnail.
- Video file hoặc streaming manifest.
- Segment.
- Player script và CSS cần thiết.
- Metadata hoặc API công khai cần để render player.
- Caption và transcript nếu được cung cấp riêng.

Nếu một tài nguyên quan trọng bị chặn, crawler có thể không xác minh được video.

### 7.2. Kiểm tra robots.txt

Đảm bảo robots.txt không chặn:
- URL video.
- Thư mục thumbnail.
- Manifest hoặc segment.
- Trang xem video.
- Tài nguyên cần để render player.

Robots.txt điều khiển crawl, không phải cơ chế xác thực hoặc bảo mật nội dung. Không dùng robots.txt để bảo vệ video trả phí; hãy dùng quyền truy cập thực sự và hiểu rằng nội dung bị chặn crawl sẽ khó được lập chỉ mục.

### 7.3. Không yêu cầu đăng nhập cho nội dung muốn index

Nếu video chỉ dành cho thành viên, nội dung trả phí hoặc người dùng nội bộ, không nên kỳ vọng Google index toàn bộ video như nội dung công khai. Có thể cung cấp trang giới thiệu công khai với mô tả, trailer hoặc preview được phép xem.

Không làm lộ video riêng tư chỉ để crawler truy cập. Quyền riêng tư và điều kiện cấp phép phải được tôn trọng.

### 7.4. Token và URL ký

CDN có thể dùng signed URL hoặc token để hạn chế hotlink. Cần xác định:
- Token hết hạn sau bao lâu?
- Crawler có lấy được URL hợp lệ không?
- URL trong structured data có hết hạn không?
- Thumbnail có cần cookie không?
- Redirect có yêu cầu session không?
- Video có bị chặn theo Referer hoặc IP không?

Một URL chỉ hoạt động trong phiên người dùng không phải URL ổn định cho metadata công khai. Nếu video cần bảo vệ, không khai báo URL riêng tư như thể tài nguyên công khai.

### 7.5. Xác minh Googlebot và Googlebot-Video

Không tin một request chỉ vì user-agent ghi Googlebot hoặc Googlebot-Video. User-agent có thể bị giả mạo.

Khi cần xác minh log:
- Reverse DNS địa chỉ IP.
- Kiểm tra hostname phù hợp với miền crawler Google.
- Forward DNS hostname để xác nhận trả về IP ban đầu.
- Hoặc đối chiếu danh sách IP crawler chính thức của Google.

Phân biệt crawler tìm kiếm, crawler video và các crawler khác của Google. Dùng quy trình xác minh hiện hành trước khi thay đổi WAF hoặc firewall.

## 8. Kiểm tra thumbnail video

Thumbnail giúp người dùng nhận diện video và là một tín hiệu quan trọng để Google hiểu nội dung video. URL thumbnail cần ổn định, có thể crawl và đại diện đúng cho video.

### 8.1. Yêu cầu thực tế

Thumbnail nên:
- Là ảnh thật hoặc khung hình đại diện phù hợp.
- Có độ phân giải đủ rõ.
- Không bị mờ hoặc méo.
- Không chứa nội dung gây hiểu lầm.
- Truy cập công khai nếu video được công khai.
- Có URL ổn định.
- Không bị robots hoặc WAF chặn.
- Không yêu cầu cookie hoặc session.

Google có hướng dẫn về kích thước và định dạng thumbnail trong tài liệu video structured data. Cần kiểm tra yêu cầu hiện hành trước khi triển khai, đặc biệt nếu sử dụng nhiều biến thể kích thước.

### 8.2. Kiểm tra URL thumbnail

Mở URL thumbnail trực tiếp:
- Có trả 200 không?
- Có trả đúng image MIME type không?
- File có giải mã được không?
- URL có redirect vòng lặp không?
- CDN có trả trang challenge không?
- Có thay đổi URL sau mỗi request không?
- Ảnh có thể truy cập trên mobile và từ vùng khác không?

Nếu URL thumbnail bị đổi theo thời gian, cập nhật metadata và sitemap đồng bộ.

### 8.3. Thumbnail trong HTML và structured data

Thumbnail có thể xuất hiện dưới dạng poster của video và trong VideoObject.thumbnailUrl. Hai nguồn cần nhất quán về nội dung.

Ví dụ:

~~~html
<video controls poster="https://cdn.example.com/thumbs/demo-1280.jpg">
  <source src="https://cdn.example.com/videos/demo.mp4" type="video/mp4">
</video>
~~~

~~~json
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Hướng dẫn sử dụng ứng dụng",
  "thumbnailUrl": [
    "https://cdn.example.com/thumbs/demo-1280.jpg"
  ],
  "uploadDate": "2026-11-20T08:00:00+07:00"
}
~~~

Ví dụ chỉ minh họa cách liên kết. Metadata phải mô tả đúng video thật và không được khai báo ngày đăng hoặc thumbnail giả.

### 8.4. Không dùng ảnh placeholder không liên quan

Nếu poster là logo chung hoặc ảnh placeholder nhưng structured data trỏ đến thumbnail khác, người dùng và crawler có thể nhận thông tin không nhất quán. Dùng thumbnail riêng cho từng video và kiểm tra ảnh đúng nội dung.

## 9. VideoObject và metadata cần nhất quán

VideoObject là kiểu Schema.org dùng để mô tả video. Structured data giúp máy tìm kiếm hiểu video, nhưng không thay thế việc cung cấp video có thể truy cập và phát.

### 9.1. Các thuộc tính thường dùng

| Thuộc tính | Ý nghĩa | Kiểm tra |
|---|---|---|
| name | Tiêu đề video | Khớp nội dung và trang |
| description | Mô tả video | Tóm tắt đúng nội dung |
| thumbnailUrl | URL thumbnail | Ảnh truy cập được |
| uploadDate | Ngày tải lên/phát hành | Dùng ngày thật, có timezone khi cần |
| duration | Thời lượng | Theo ISO 8601, ví dụ PT4M32S |
| contentUrl | URL file video | Trỏ đến nội dung video có thể tải |
| embedUrl | URL player/embed | Trỏ đến player tương ứng |
| expires | Ngày hết hạn nếu có | Chỉ khai báo khi có hạn thật |
| interactionStatistic | Số liệu tương tác | Chỉ dùng dữ liệu thật |
| regionsAllowed | Khu vực được phép xem | Phản ánh giới hạn phân phối |

Không cần khai báo tất cả thuộc tính. Chỉ dùng trường có dữ liệu đúng và phù hợp trang.

### 9.2. contentUrl và embedUrl khác nhau

- contentUrl: URL trỏ đến byte của video hoặc tài nguyên video.
- embedUrl: URL player hoặc trang nhúng video.

Không gán URL trang bài viết vào contentUrl. Không gán URL MP4 vào embedUrl nếu đó không phải URL player.

Với nền tảng bên thứ ba, có thể chỉ có embedUrl và không kiểm soát contentUrl. Hãy dùng đúng URL có thể công khai và không bịa URL file.

### 9.3. Ví dụ JSON-LD VideoObject

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Cách thiết lập tài khoản",
  "description": "Video hướng dẫn tạo tài khoản và thiết lập hồ sơ ban đầu.",
  "thumbnailUrl": [
    "https://www.example.com/media/account-setup-thumb.jpg"
  ],
  "uploadDate": "2026-11-20T08:00:00+07:00",
  "duration": "PT4M32S",
  "contentUrl": "https://cdn.example.com/videos/account-setup.mp4",
  "embedUrl": "https://www.example.com/embed/account-setup/"
}
</script>
~~~

Tên miền, video, ngày và thời lượng là dữ liệu giả định. Trong production:
- name và description phải khớp video.
- thumbnailUrl phải truy cập được.
- uploadDate phải là ngày phát hành thật.
- duration phải khớp thời lượng.
- contentUrl hoặc embedUrl phải hoạt động.
- Nội dung video phải có trên trang được đánh dấu.

### 9.4. Structured data không thay thế nội dung hiển thị

Không chỉ thêm VideoObject vào trang rồi để player không xuất hiện. Metadata phải mô tả video người dùng có thể tìm thấy trên trang. Nếu nội dung chỉ xuất hiện sau một tương tác, hãy kiểm tra khả năng crawler khám phá và chính sách của Google.

### 9.5. Nhiều video trên cùng trang

Nếu trang có nhiều video:
- Mỗi video cần metadata đúng với chính nó.
- Tránh dùng một thumbnail chung.
- Không lặp cùng một VideoObject với URL khác nhau mà không có lý do.
- Xác định video nào là nội dung chính.
- Cân nhắc watch page riêng cho video quan trọng.

## 10. Video sitemap giúp khám phá video

Video sitemap là sitemap mở rộng cung cấp thông tin về video trên trang. Nó có thể giúp Google khám phá video và metadata liên quan.

### 10.1. Các thành phần chính

Một video entry thường có:
- loc: URL trang xem video.
- video:video: phần tử mô tả video.
- video:thumbnail_loc: URL thumbnail.
- video:title: tiêu đề.
- video:description: mô tả.
- video:content_loc hoặc video:player_loc: URL video hoặc player.
- video:duration: thời lượng nếu có.
- video:publication_date: ngày phát hành.
- video:expiration_date: ngày hết hạn nếu có.

Các thuộc tính bổ sung có thể hỗ trợ mô tả video theo yêu cầu và khả năng phân phối. Cần kiểm tra tài liệu Google hiện hành trước khi thêm trường nâng cao.

### 10.2. Ví dụ video sitemap

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">
  <url>
    <loc>https://www.example.com/videos/account-setup/</loc>
    <video:video>
      <video:thumbnail_loc>
        https://www.example.com/media/account-setup-thumb.jpg
      </video:thumbnail_loc>
      <video:title>Cách thiết lập tài khoản</video:title>
      <video:description>
        Hướng dẫn tạo tài khoản và thiết lập hồ sơ ban đầu.
      </video:description>
      <video:content_loc>
        https://cdn.example.com/videos/account-setup.mp4
      </video:content_loc>
      <video:duration>272</video:duration>
      <video:publication_date>2026-11-20T08:00:00+07:00</video:publication_date>
    </video:video>
  </url>
</urlset>
~~~

Ví dụ minh họa dùng video dài 272 giây. Giá trị thời lượng trong video sitemap được biểu diễn bằng giây. URL và dữ liệu phải được thay bằng thông tin thật.

### 10.3. content_loc hay player_loc?

- video:content_loc: URL trực tiếp đến file video.
- video:player_loc: URL player cho phép phát video.

Chọn trường đúng theo kiến trúc phân phối. Không dùng cả hai chỉ để tăng khả năng nhận diện nếu chúng không phản ánh đúng tài nguyên. Tránh cung cấp URL cần token ngắn hạn hoặc URL không thể crawl.

### 10.4. Một trang, nhiều video

Video sitemap có thể mô tả nhiều video trên một URL, nhưng cần bảo đảm quan hệ giữa trang và video rõ ràng. Với nội dung có một video chính, metadata nên làm nổi bật video đó. Với một thư viện video lớn, tạo watch page riêng thường giúp mỗi video có URL và nội dung rõ hơn.

### 10.5. Sitemap phải được cập nhật

Khi video:
- Được phát hành.
- Đổi thumbnail.
- Đổi URL.
- Thay đổi tiêu đề hoặc mô tả.
- Hết hạn.
- Bị gỡ.

Hãy cập nhật sitemap tương ứng. Không giữ entry cho video đã xóa hoặc URL không còn truy cập được.

### 10.6. Khai báo sitemap

Có thể khai báo sitemap trong robots.txt hoặc gửi qua Search Console theo quy trình quản lý sitemap của website. Kiểm tra:
- URL sitemap trả 200.
- XML hợp lệ.
- URL trong sitemap là URL canonical.
- Thumbnail và video URL hợp lệ.
- Không chứa URL private hoặc noindex.
- Không có entry lỗi thời.

Sitemap là tín hiệu khám phá, không bảo đảm Google sẽ crawl hoặc index mọi video.

## 11. Kiểm tra khả năng khám phá bằng HTML và rendered DOM

Crawler cần tìm thấy URL trang và thông tin video. Cách triển khai JavaScript hoặc lazy loading có thể ảnh hưởng khả năng khám phá.

### 11.1. HTML ban đầu

Kiểm tra HTML response:
- Có video element hoặc iframe không?
- Có URL poster không?
- Có tiêu đề và mô tả không?
- Có JSON-LD không?
- Có liên kết đến watch page không?
- Video có bị đặt trong vùng chỉ render sau click không?

Nếu HTML ban đầu chưa có player, kiểm tra rendered DOM và khả năng Google render JavaScript.

### 11.2. Rendered DOM

Trong Chrome DevTools hoặc URL Inspection:
- Xác định player có xuất hiện sau render không.
- Tìm URL manifest hoặc file video.
- Kiểm tra thumbnail.
- Kiểm tra script lỗi.
- Kiểm tra nội dung có phụ thuộc cookie hoặc login không.
- Kiểm tra URL được tạo động có ổn định không.

Không chỉ dựa vào ảnh chụp màn hình. Cần xem DOM và request thực tế.

### 11.3. Lazy loading

Lazy loading có thể giảm tải trang, nhưng phải triển khai để crawler có thể khám phá video khi nội dung phù hợp được render.

Cần kiểm tra:
- Có URL video hoặc player trong HTML/rendered DOM không?
- Việc tải có phụ thuộc click không?
- Có IntersectionObserver chỉ tạo video sau khi người dùng cuộn đến không?
- Crawler có thể kích hoạt cơ chế đó không?
- Video có bị thay bằng ảnh tĩnh mà không có liên kết hoặc metadata không?

Với video chính của watch page, nên bảo đảm player và metadata được cung cấp theo cách dễ khám phá. Có thể trì hoãn tải byte video cho đến khi cần phát, nhưng URL và thông tin nhận diện cần sẵn có.

### 11.4. Infinite scroll và danh sách video

Nếu trang thư viện dùng infinite scroll:
- Cung cấp URL riêng cho từng watch page.
- Dùng liên kết HTML có thể crawl đến trang tiếp theo.
- Không chỉ dựa vào thao tác cuộn để khám phá video.
- Đảm bảo mỗi video có URL ổn định.
- Tránh tạo URL chỉ có trong trạng thái JavaScript tạm thời.

### 11.5. Video trong tab hoặc accordion

Nếu video nằm trong tab:
- Kiểm tra nội dung có trong DOM trước khi mở không.
- Kiểm tra player có được tạo sau click không.
- Đảm bảo tab có điều khiển truy cập được.
- Cân nhắc URL riêng cho video quan trọng.
- Không ẩn toàn bộ nội dung cần index sau một tương tác không cần thiết.

## 12. Phụ đề, transcript và khả năng tiếp cận

Khả năng tiếp cận không chỉ là yêu cầu UX. Phụ đề và transcript giúp người dùng hiểu video trong môi trường không có âm thanh, hỗ trợ người khiếm thính và cung cấp ngữ cảnh văn bản cho nội dung.

### 12.1. Captions và subtitles

Captions thường bao gồm lời thoại và thông tin âm thanh cần thiết như tiếng động hoặc người nói. Subtitles thường tập trung chuyển ngữ lời thoại sang ngôn ngữ khác.

WebVTT là định dạng văn bản phổ biến cho track trong HTML video.

~~~html
<track
  kind="captions"
  src="/media/tutorial-vi.vtt"
  srclang="vi"
  label="Tiếng Việt"
>
~~~

Kiểm tra:
- File VTT truy cập được.
- Timestamp hợp lệ.
- Nội dung đồng bộ với video.
- Không có lỗi encoding.
- Người dùng có thể bật/tắt.
- Có ngôn ngữ phù hợp.

### 12.2. Transcript

Transcript là bản văn bản đầy đủ hoặc có cấu trúc của nội dung video. Có thể đặt bên dưới player hoặc ở phần riêng có liên kết rõ.

Transcript hữu ích khi:
- Người dùng muốn tìm nhanh một nội dung.
- Video có nhiều thuật ngữ.
- Nội dung cần đọc lại.
- Người dùng không thể nghe video.
- Nội dung dài cần có mục lục.

Transcript phải phản ánh đúng video. Không tự thêm nội dung không có trong video hoặc nhồi từ khóa.

### 12.3. Audio description

Video có nội dung hình ảnh quan trọng nhưng không được mô tả bằng lời có thể cần audio description để người dùng khiếm thị hiểu diễn biến. Có thể cung cấp track hoặc phiên bản có mô tả âm thanh phù hợp.

### 12.4. Player có thể điều khiển bằng bàn phím

Kiểm tra:
- Tab đến được player.
- Play/pause hoạt động.
- Điều chỉnh âm lượng được.
- Tua và chọn phụ đề được.
- Focus indicator nhìn thấy rõ.
- Không trap focus.
- Điều khiển có tên dễ hiểu.
- Không tự phát âm thanh bất ngờ.

### 12.5. Không coi transcript là thay thế video

Transcript hỗ trợ nội dung và khả năng tiếp cận, nhưng không thay thế trải nghiệm xem nếu video là nội dung chính. Cần bảo đảm player hoạt động và transcript có quan hệ rõ với video.

## 13. Kiểm tra autoplay, quảng cáo và các thành phần làm gián đoạn

Autoplay, quảng cáo trước video, popup và overlay có thể ảnh hưởng cả khả năng phát lẫn trải nghiệm.

### 13.1. Autoplay

Trình duyệt thường hạn chế autoplay có âm thanh. Video autoplay có thể chỉ hoạt động khi muted hoặc khi đáp ứng chính sách của trình duyệt.

Kiểm tra:
- Autoplay có bị browser chặn không?
- Video có tự phát âm thanh không?
- Người dùng có cách dừng rõ ràng không?
- Mobile có hỗ trợ hành vi mong muốn không?
- Autoplay có tiêu tốn dữ liệu không?
- Có ảnh hưởng đến LCP hoặc INP không?

Không buộc autoplay để tăng view count hoặc tạo tương tác giả.

### 13.2. Quảng cáo trước video

Nếu video cần quảng cáo pre-roll:
- Player có thể hiển thị trạng thái chờ hợp lý.
- Quảng cáo không che mất điều khiển.
- Sau quảng cáo, nội dung chính phát được.
- Lỗi ad server không làm player treo vĩnh viễn.
- Không tính view video chính khi chỉ phát quảng cáo.
- Crawler có thể nhận diện video chính và thumbnail.

### 13.3. Overlay và consent

Cookie consent, age gate hoặc lựa chọn quyền riêng tư có thể chặn player. Hãy phân biệt:
- Consent cần thiết để xử lý dữ liệu.
- Xác nhận độ tuổi theo luật.
- Đăng nhập để truy cập nội dung private.
- Popup quảng cáo không cần thiết.

Không bỏ qua consent hoặc yêu cầu pháp lý chỉ để crawler xem nội dung. Nếu video công khai, hãy thiết kế luồng để người dùng có thể truy cập minh bạch và crawler không gặp challenge ngoài dự kiến.

## 14. Kiểm tra hiệu năng phát và chất lượng trải nghiệm

Video có thể tải được nhưng vẫn gây trải nghiệm kém do buffering, độ trễ khởi động hoặc chất lượng không phù hợp.

### 14.1. Các chỉ số video nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Startup time | Thời gian từ khi người dùng yêu cầu phát đến frame đầu tiên |
| Rebuffering ratio | Tỷ lệ thời gian phát bị gián đoạn do buffering |
| Playback failure rate | Tỷ lệ lần phát thất bại |
| Average bitrate | Bitrate trung bình khi phát |
| Video completion rate | Tỷ lệ lượt xem đạt đến điểm kết thúc theo định nghĩa analytics |
| Watch time | Thời gian xem theo định nghĩa đo lường |
| Playback errors | Lỗi codec, network, manifest, DRM hoặc player |
| Abandonment before play | Người dùng rời đi trước khi video bắt đầu |

Đây là metric sản phẩm và media analytics, không phải tất cả đều là ranking factor của Google.

### 14.2. Kiểm tra trên mạng yếu

Thử:
- Mạng di động chậm.
- Packet loss hoặc độ trễ cao trong môi trường kiểm thử.
- Chuyển từ Wi-Fi sang mobile data.
- Mất kết nối trong lúc phát.
- Tiếp tục phát sau khi mạng phục hồi.

Adaptive bitrate nên giảm chất lượng khi cần thay vì liên tục buffering. Player cần có thông báo lỗi và cách thử lại rõ.

### 14.3. Kiểm tra thiết bị

Kiểm tra trên:
- Android phổ biến.
- iPhone và iPad nếu hỗ trợ.
- Desktop Chrome, Safari, Firefox và Edge theo ma trận hỗ trợ.
- Màn hình nhỏ.
- Thiết bị cấu hình thấp.
- Thiết bị có chế độ tiết kiệm dữ liệu.

Không chỉ test một browser trên máy phát triển.

### 14.4. Video và Core Web Vitals

Video có thể ảnh hưởng:
- LCP nếu poster hoặc vùng video là phần tử lớn nhất.
- CLS nếu player hoặc iframe không có kích thước dự kiến.
- INP nếu player script nặng hoặc xử lý tương tác chậm.

Dành trước kích thước player, dùng poster phù hợp và tải script có kiểm soát. Không lazy-load video chính theo cách làm chậm nội dung quan trọng hoặc khiến player không được khám phá.

## 15. Kiểm tra CDN, cache và phân phối đa vùng

Video thường có dung lượng lớn và được phân phối qua CDN hoặc object storage. Lỗi có thể chỉ xảy ra ở một edge, khu vực hoặc loại tài nguyên.

### 15.1. Kiểm tra cache

Đối chiếu:
- Cache-Control.
- ETag.
- Last-Modified.
- Age.
- Content-Length.
- Status.
- Cache hit/miss.
- Origin response.

Manifest thường thay đổi thường xuyên hơn segment video đã mã hóa. Chính sách cache cần phù hợp vòng đời của từng loại tài nguyên.

### 15.2. Kiểm tra URL versioned

Nếu file video thay đổi nhưng URL giữ nguyên và CDN cache quá lâu, người dùng có thể nhận nội dung cũ. Có thể dùng URL versioned hoặc fingerprint cho file mới.

Thumbnail và metadata cũng cần được cập nhật đồng bộ.

### 15.3. Kiểm tra khác biệt theo vùng

Một số vùng có thể gặp:
- 403 do geo restriction.
- 404 do edge cache chưa có file.
- 5xx từ origin.
- Timeout do route mạng.
- Token hết hạn.
- DNS trỏ đến edge sai.

Dùng kiểm tra từ nhiều vùng và đối chiếu request ID hoặc edge location trong log. Một lần test ở một quốc gia không đại diện toàn bộ người dùng.

### 15.4. Hotlink protection

Hotlink protection có thể chặn video khi request đến từ domain khác. Điều này có thể làm embed hoặc crawler thất bại.

Kiểm tra:
- Referer policy.
- Origin allowlist.
- Signed URL.
- Token.
- CORS.
- WAF rule.

Không mở tài nguyên công khai cho mọi nguồn nếu không cần. Hãy cho phép đúng domain hoặc cơ chế phân phối hợp lệ.

## 16. Đọc báo cáo Video indexing trong Search Console

Search Console có báo cáo Video indexing để cho biết Google tìm thấy video nào trên website và tình trạng lập chỉ mục của các trang có video.

### 16.1. Báo cáo giúp trả lời điều gì?

Có thể dùng báo cáo để:
- Xem số trang có video được phát hiện.
- Xem số trang có video được index.
- Xem các lý do khiến video không được index.
- Xác định nhóm URL bị ảnh hưởng.
- Theo dõi thay đổi sau khi sửa.
- Chọn URL mẫu để kiểm tra sâu.

Tên trạng thái và cách phân loại có thể thay đổi theo phiên bản Search Console. Đọc chi tiết lý do trong giao diện hiện hành thay vì dựa vào tên trạng thái đã ghi nhớ.

### 16.2. Video không được xem là nội dung chính

Google có thể nhận diện video trên trang nhưng không xem video là nội dung chính. Trường hợp này thường liên quan:
- Video chỉ là phần bổ trợ trong bài viết.
- Video không nổi bật.
- Trang có nhiều nội dung khác là mục đích chính.
- Player nhỏ hoặc khó nhìn thấy.
- Trang không giống watch page.

Hãy đánh giá mục tiêu trang và vị trí video trước khi thay đổi schema.

### 16.3. Video chưa được xử lý hoặc không tìm thấy

Có thể do:
- Crawler chưa phát hiện video.
- Player tải bằng JavaScript không được render như dự kiến.
- URL video hoặc thumbnail không truy cập được.
- Video URL yêu cầu quyền.
- Trang chưa có nội dung đủ để nhận diện.
- Video không được cung cấp trong sitemap hoặc HTML.

Chọn URL mẫu, chạy URL Inspection, xem rendered HTML và Network request để xác định lớp lỗi.

### 16.4. Video không thể phát

Nếu Google nhận diện video nhưng không thể truy cập hoặc phát nội dung, kiểm tra:
- HTTP status.
- Codec và container.
- Manifest và segment.
- Quyền truy cập.
- Redirect.
- URL hết hạn.
- WAF/CDN.
- MIME type.

Không chỉ kiểm tra trang HTML; crawler còn cần lấy tài nguyên video và thumbnail.

### 16.5. Theo dõi sau sửa

Sau khi khắc phục:
- Kiểm tra lại URL mẫu.
- Xác minh video và thumbnail truy cập được.
- Đảm bảo structured data và sitemap cập nhật.
- Theo dõi báo cáo Video indexing.
- So sánh nhóm URL theo template.
- Ghi thời điểm sửa để diễn giải độ trễ báo cáo.

Một lần Live Test thành công không đảm bảo báo cáo index cập nhật ngay hoặc video chắc chắn xuất hiện trong kết quả tìm kiếm.

## 17. Phân tích hiệu quả tìm kiếm video

Search Console Performance có thể được dùng để xem hiệu suất theo Search type khi có dữ liệu phù hợp.

### 17.1. Tách loại tìm kiếm

Kiểm tra:
- Web.
- Image.
- Video.
- News nếu phù hợp.

Dữ liệu Video Search khác với tổng organic clicks của website. Không cộng trộn các loại tìm kiếm rồi quy toàn bộ kết quả cho video.

### 17.2. Phân tích theo URL và truy vấn

Theo dõi:
- Trang watch page nào có impression.
- Query nào đưa người dùng đến video.
- Quốc gia và thiết bị.
- Click và impression.
- Thời điểm video được phát hành.
- Thay đổi title, thumbnail hoặc trang.

CTR video có thể bị ảnh hưởng bởi thumbnail, tiêu đề, truy vấn, vị trí và giao diện kết quả. Không kết luận thumbnail là nguyên nhân duy nhất nếu chưa phân tích các yếu tố khác.

### 17.3. Phân biệt lượt hiển thị video với lượt phát

Search Console đo hoạt động trong kết quả tìm kiếm theo định nghĩa của báo cáo; media analytics đo lượt phát trên player. Một click từ kết quả tìm kiếm không nhất thiết trở thành một lần phát thành công.

Cần kết hợp:
- Search Console clicks.
- Player start.
- Playback success.
- Watch time.
- Completion.
- Conversion nếu có.

Không kỳ vọng số click và số lượt phát phải giống nhau.

### 17.4. Đo giá trị kinh doanh

Video có thể giúp:
- Giải thích sản phẩm.
- Hướng dẫn sử dụng.
- Tăng hiểu biết.
- Giảm yêu cầu hỗ trợ.
- Hỗ trợ quyết định mua.

Đo tác động bằng mục tiêu phù hợp như đăng ký, tải tài liệu, lead hoặc đơn hàng. Không mặc định watch time dài là giá trị kinh doanh cao.

## 18. Ma trận chẩn đoán video

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng cần lấy | Hướng xử lý |
|---|---|---|---|
| Player không xuất hiện | JS lỗi, iframe bị chặn | Console, DOM, CSP | Sửa script hoặc policy |
| Player có nhưng không phát | Codec hoặc source sai | Media panel, codec, Network | Encode source tương thích |
| Phát được nhưng không tua | Range request lỗi | 206, Content-Range | Sửa origin/CDN range handling |
| Chỉ phát khi đăng nhập | URL cần cookie/token | Request headers, status | Xác định nội dung có được công khai không |
| Manifest 200, segment 403 | Token hoặc policy không đồng nhất | Network waterfall, CDN logs | Đồng bộ quyền và token |
| Thumbnail 404 | File bị xóa hoặc URL cũ | HTTP, sitemap, JSON-LD | Cập nhật thumbnail URL |
| Video bị index sai thumbnail | Metadata không khớp | Poster, VideoObject, sitemap | Đồng bộ thumbnail |
| Google không phát hiện video | Player tạo sau click hoặc URL không lộ ra | HTML, rendered DOM | Cung cấp URL/metadata có thể khám phá |
| Video không phải nội dung chính | Watch page không rõ | Layout, vị trí player | Tạo watch page hoặc làm rõ nội dung chính |
| Search Console báo không thể phát | File, codec hoặc quyền truy cập | URL Inspection, HTTP, media | Sửa khả năng fetch và playback |
| Chỉ một vùng bị lỗi | CDN/geo/WAF | Edge logs, test đa vùng | Sửa routing hoặc policy |
| Mobile không phát | Codec, inline policy, viewport | Thiết bị thật, console | Điều chỉnh source/player |
| Video buffering nhiều | Bitrate cao, CDN hoặc mạng | Startup/rebuffer metrics | Adaptive bitrate, tối ưu phân phối |
| Phụ đề không hiển thị | VTT, MIME hoặc timestamp | Network, track file | Sửa file và track metadata |
| Video cũ vẫn xuất hiện | Sitemap/cache chưa cập nhật | Sitemap, CDN cache | Cập nhật entry và purge phù hợp |

## 19. Quy trình kiểm tra một URL video từ đầu đến cuối

### Bước 1: Xác định mục tiêu trang

Ghi nhận:
- URL trang.
- Video chính.
- Mục đích trang.
- Video có phải nội dung chính không.
- Nền tảng phân phối.
- Thị trường và quyền xem.
- Thiết bị người dùng mục tiêu.

### Bước 2: Kiểm tra trải nghiệm phát

Mở trang bằng browser profile sạch:
- Phát, dừng và tiếp tục.
- Tua đến giữa và gần cuối.
- Bật/tắt âm thanh.
- Chọn chất lượng nếu có.
- Bật phụ đề.
- Thử full screen.
- Kiểm tra portrait/landscape trên mobile.
- Kiểm tra lỗi và buffering.

### Bước 3: Kiểm tra Network

Ghi lại:
- Player script.
- Thumbnail.
- MP4 hoặc manifest.
- Segment.
- Caption.
- License request nếu có DRM.
- Status và response headers.
- Redirect và thời gian tải.

### Bước 4: Kiểm tra quyền truy cập và crawl

- Truy cập URL không đăng nhập.
- Kiểm tra robots.txt.
- Kiểm tra WAF/CDN.
- Xác minh URL có ổn định.
- Kiểm tra crawler có thể lấy thumbnail và video.
- Xác minh request Googlebot nếu đang dùng log.

### Bước 5: Kiểm tra HTML và metadata

- Watch page có URL ổn định.
- Player xuất hiện trong DOM.
- Video nổi bật.
- VideoObject khớp nội dung.
- Thumbnail truy cập được.
- Video sitemap có entry tương ứng.
- Canonical và indexability đúng.

### Bước 6: Kiểm tra Search Console

- URL Inspection.
- Video indexing report.
- Page indexing nếu có lỗi trang.
- Performance với Search type Video.
- Chọn URL mẫu từ nhóm lỗi.

### Bước 7: Ghi kết quả và ưu tiên sửa

Phân loại:
- Blocker: không truy cập hoặc không phát.
- High: crawler không thể khám phá hoặc video không được nhận diện.
- Medium: metadata hoặc thumbnail không nhất quán.
- Low: cải thiện phụ đề, transcript hoặc trải nghiệm phụ.

Sau sửa, chạy lại cùng kịch bản và lưu bằng chứng trước/sau.

## 20. Ví dụ thực hành: video phát được cho người dùng nhưng Google không khám phá

Một trang hướng dẫn có player JavaScript. Người dùng mở trang, bấm nút Xem video rồi player mới được tạo. Video được tải từ CDN bằng URL có token tồn tại trong một khoảng thời gian ngắn. Trang không có video sitemap và thumbnail chỉ được tạo trong JavaScript.

### 20.1. Dữ kiện cần thu thập

- HTML ban đầu chưa có URL video.
- Rendered DOM chỉ xuất hiện player sau click.
- Video request cần token.
- Thumbnail URL không ổn định.
- Trang có nội dung bài viết dài và player nằm dưới nhiều phần nội dung khác.
- Search Console chưa nhận diện video.

### 20.2. Giả thuyết

Crawler khó khám phá video vì URL và metadata chỉ được tạo sau thao tác click. Token ngắn hạn cũng khiến URL tài nguyên không ổn định. Ngoài ra, trang có thể không được xem là watch page nếu video chỉ là nội dung phụ.

### 20.3. Hướng khắc phục

- Xác định video có phải nội dung chính của URL không.
- Nếu có, thiết kế watch page riêng và đặt player nổi bật.
- Cung cấp metadata và URL thumbnail ổn định.
- Dùng VideoObject khớp video thực.
- Cập nhật video sitemap.
- Bảo đảm tài nguyên công khai có thể truy cập theo chính sách phân phối.
- Có thể trì hoãn tải byte video, nhưng không giấu toàn bộ thông tin nhận diện đến sau click.

### 20.4. Kiểm tra lại

- Xem HTML và rendered DOM.
- Kiểm tra URL thumbnail.
- Kiểm tra video URL hoặc player URL.
- Kiểm tra robots và HTTP.
- Chạy Rich Results Test nếu có structured data hỗ trợ.
- Dùng URL Inspection và theo dõi Video indexing report.

## 21. Ví dụ thực hành: video phát được nhưng người dùng không thể tua

Một video MP4 phát từ đầu trên desktop. Khi người dùng kéo thanh thời gian đến giữa video, player quay vòng rồi báo lỗi. Trên mobile, video đôi khi chỉ phát được vài giây đầu.

### 21.1. Dữ kiện cần kiểm tra

- Request ban đầu trả 200.
- Request khi tua có Range header.
- CDN trả 416 hoặc 200 toàn bộ thay vì 206 phù hợp.
- Header Content-Range không khớp kích thước file.
- Origin có hỗ trợ range nhưng CDN không chuyển tiếp đúng.

### 21.2. Nguyên nhân có thể

- CDN cache sai partial response.
- Reverse proxy bỏ hoặc thay đổi Range header.
- File bị truncate.
- Content-Length không khớp.
- Origin không hỗ trợ byte range như dự kiến.

### 21.3. Hành động

- So sánh request trực tiếp đến origin và qua CDN.
- Kiểm tra status 206 và Content-Range.
- Xác minh file gốc và kích thước.
- Sửa cấu hình cache/range.
- Purge cache sai nếu cần theo quy trình vận hành.
- Kiểm tra lại tua ở nhiều vị trí và trên nhiều thiết bị.

### 21.4. Kết quả mong đợi

Video phát liên tục, tua đến vị trí bất kỳ và tiếp tục tải đúng byte range. Sau đó kiểm tra lại khả năng truy cập của crawler và các URL metadata liên quan.

## 22. Checklist kiểm tra phát, truy cập và khám phá video

### Khả năng phát
- [ ] Player hiển thị trên desktop và mobile.
- [ ] Video phát, dừng và tiếp tục được.
- [ ] Tua đến đầu, giữa và cuối video được.
- [ ] Âm thanh và hình ảnh đồng bộ.
- [ ] Codec và container tương thích với thiết bị mục tiêu.
- [ ] HLS/DASH manifest và segment hoạt động nếu dùng streaming.
- [ ] Không có lỗi JavaScript hoặc player.
- [ ] Buffering và startup time ở mức chấp nhận được.

### Khả năng truy cập
- [ ] Watch page trả status phù hợp.
- [ ] Video URL hoặc embed URL truy cập được.
- [ ] Thumbnail trả 200 và đúng MIME type.
- [ ] Manifest và segment không bị 403/404.
- [ ] HTTP Range hoạt động khi cần.
- [ ] CORS đúng với origin hợp lệ.
- [ ] robots.txt không chặn tài nguyên cần thiết.
- [ ] Không có token/session hết hạn ngoài dự kiến.
- [ ] CDN/WAF không chặn crawler hợp lệ.
- [ ] Nội dung private không bị công khai ngoài ý muốn.

### Khám phá và indexing
- [ ] URL watch page ổn định.
- [ ] Video chính nổi bật trên trang.
- [ ] HTML hoặc rendered DOM cung cấp thông tin video.
- [ ] Thumbnail URL ổn định và crawl được.
- [ ] VideoObject khớp video hiển thị.
- [ ] contentUrl/embedUrl dùng đúng mục đích.
- [ ] Video sitemap hợp lệ và được cập nhật.
- [ ] Không có nhiều node metadata xung đột.
- [ ] Search Console Video indexing được theo dõi.
- [ ] Performance được phân tích riêng theo Search type Video khi có dữ liệu.

### Khả năng tiếp cận và chất lượng
- [ ] Có captions hoặc subtitles phù hợp.
- [ ] Transcript chính xác khi cần.
- [ ] Player điều khiển được bằng bàn phím.
- [ ] Có nút dừng và âm lượng rõ ràng.
- [ ] Autoplay không gây bất ngờ.
- [ ] Overlay và quảng cáo không che nội dung.
- [ ] Player có kích thước ổn định để tránh CLS.
- [ ] Video không làm chậm nội dung quan trọng ngoài mức cần thiết.

## 23. Tài liệu tham khảo chính thức

- [Google Search Central – Video SEO best practices](https://developers.google.com/search/docs/appearance/video): hướng dẫn giúp Google khám phá và hiểu video.
- [Google Search Central – Video structured data](https://developers.google.com/search/docs/appearance/structured-data/video): thuộc tính VideoObject và yêu cầu liên quan.
- [Google Search Central – Video sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/video-sitemaps): cấu trúc và cách dùng video sitemap.
- [Google Search Console – Video indexing report](https://support.google.com/webmasters/answer/9495631): theo dõi tình trạng lập chỉ mục video.
- [MDN – The video element](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/video): thuộc tính và hành vi của HTML video.
- [MDN – HTTP range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Range_requests): cách tải một phần tài nguyên qua HTTP.
- [MDN – WebVTT](https://developer.mozilla.org/en-US/docs/Web/API/WebVTT_API): định dạng phụ đề và metadata cho media.
- [W3C WAI – Audio and Video Content](https://www.w3.org/WAI/media/av/): hướng dẫn khả năng tiếp cận cho nội dung âm thanh và video.

Kiểm tra video SEO cần đi từ trải nghiệm phát thực tế đến quyền truy cập tài nguyên rồi mới đánh giá khả năng khám phá và indexing. Một player hoạt động không bảo đảm crawler thấy được video; một VideoObject hợp lệ cũng không sửa được file lỗi, thumbnail bị chặn hoặc URL cần đăng nhập. Khi watch page rõ ràng, player và tài nguyên hoạt động ổn định, thumbnail và metadata nhất quán, sitemap được cập nhật và báo cáo Search Console được theo dõi, website có cơ sở tốt hơn để người dùng xem video và công cụ tìm kiếm hiểu đúng nội dung video đó.
