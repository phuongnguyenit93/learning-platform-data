# Xử lý image, iframe và embedded object

## Mục tiêu

Hình ảnh, iframe và embedded object thường xuất hiện trong nội dung rich content, bài viết, hồ sơ, tài liệu và trang do người dùng tạo. Chúng có thể làm nội dung phong phú hơn, nhưng mỗi loại có cách trình duyệt xử lý và bề mặt tấn công khác nhau. Image có thể là file upload hoặc tài nguyên từ URL; iframe tạo một browsing context riêng và tải tài liệu từ nguồn khác; object và embed có thể mở nội dung theo MIME type hoặc handler đặc thù.

Không thể coi các phần tử này là những tag trình bày vô hại. Một file có phần mở rộng là ảnh chưa chắc là ảnh hợp lệ. Một URL có vẻ là video chưa chắc thuộc nhà cung cấp được phép. Một iframe có thể tải trang lừa đảo hoặc nội dung có quyền truy cập khác. Một object có thể nhúng định dạng phức tạp hoặc tài nguyên ngoài dự kiến.

Ứng dụng cần xác định loại nội dung nào thực sự được phép, kiểm tra file và URL ở phía server, giới hạn nguồn tài nguyên, kiểm soát quyền và cách trình duyệt nhúng nội dung. Với rich HTML, chỉ giữ các tag và attribute cần thiết theo allowlist. Các tính năng không có nhu cầu rõ ràng nên từ chối iframe, object và embed.

Sau bài học, người học có thể:

1. Phân biệt rủi ro của image upload, image URL, iframe và embedded object.
2. Xác minh file ảnh bằng nội dung thực tế và parser, không dựa riêng vào tên file hoặc Content-Type từ client.
3. Giới hạn kích thước file, kích thước ảnh, số pixel và tài nguyên xử lý.
4. Chuẩn hóa ảnh, loại bỏ metadata không cần và lưu file bằng định danh do server tạo.
5. Chỉ cho phép iframe từ provider và URL được xác minh, với sandbox và quyền tối thiểu.
6. Phân biệt CSP frame-src với frame-ancestors và áp dụng policy đúng chiều.
7. Kiểm soát object, embed, SVG, data URL, postMessage và các luồng fetch preview.
8. Kiểm thử file độc hại, URL không hợp lệ, quyền truy cập và hành vi trình duyệt.

## 1. Phân biệt ba loại nội dung

### 1.1. Image

Image thường được hiển thị bằng phần tử img hoặc CSS background. Nguồn ảnh có thể là:

- File do người dùng tải lên.
- Asset đã được ứng dụng lưu và xử lý.
- URL từ một máy chủ bên ngoài.
- Ảnh được tạo bởi dịch vụ nội bộ.
- Dữ liệu nhúng như data URL, nếu sản phẩm cho phép.

Image raster thông thường không có cùng khả năng tương tác như một trang HTML, nhưng file ảnh vẫn là input phức tạp cho decoder và thư viện xử lý. Một file có thể khai báo MIME type hoặc extension giả, chứa metadata không cần thiết, có kích thước giải nén rất lớn hoặc khai thác lỗi của thư viện xử lý ảnh. SVG có cấu trúc XML và các khả năng riêng, vì vậy cần policy khác với JPEG hoặc PNG.

### 1.2. Iframe

Iframe tạo một browsing context lồng trong trang hiện tại. Trình duyệt tải một tài liệu riêng ở URL được chỉ định. Tài liệu đó có thể có script, cookie, form, navigation, storage và các request mạng theo origin của nó, tùy chính sách browser và cấu hình sandbox.

Iframe thường được dùng để nhúng video, bản đồ, biểu đồ hoặc nội dung từ đối tác. Việc nhúng cần một allowlist provider cụ thể, URL được xây dựng từ dữ liệu đã xác minh, sandbox với quyền tối thiểu, CSP và kiểm soát giao tiếp giữa frame với trang cha.

### 1.3. Embedded object

Các phần tử object và embed có thể yêu cầu trình duyệt hiển thị tài nguyên theo MIME type hoặc handler được cài đặt. Chúng có thể được dùng cho PDF, media, plugin cũ hoặc nội dung nhúng khác. Khả năng và hành vi phụ thuộc browser, hệ điều hành và loại tài nguyên.

Trong rich HTML do người dùng gửi, object và embed thường không cần thiết. Mặc định nên loại bỏ chúng. Nếu sản phẩm cần xem PDF hoặc media, ưu tiên viewer hoặc component được ứng dụng quản lý, với nguồn file, quyền, MIME type và sandbox được kiểm soát.

| Loại | Rủi ro chính | Kiểm soát trọng tâm |
|---|---|---|
| Image upload | File giả định dạng, parser bug, image bomb, metadata, lưu trữ và phục vụ sai kiểu | Kiểm tra nội dung, decode/re-encode, giới hạn tài nguyên, storage và response headers |
| Image URL | Tracking, nguồn ngoài, redirect, URL sai scheme hoặc host | URL parser, host allowlist hoặc asset proxy có egress policy |
| Iframe | Nội dung active, clickjacking, quyền frame, navigation và giao tiếp cross-origin | Provider allowlist, sandbox, CSP, Permissions Policy, postMessage validation |
| Object/embed | MIME handler, plugin hoặc renderer phức tạp, tài nguyên ngoài | Mặc định chặn; dùng viewer chuyên biệt nếu có nhu cầu |

## 2. Xác định nhu cầu và policy trước khi cho phép

### 2.1. Không bật tag chỉ vì editor hỗ trợ

Một rich-text editor có thể tạo img, iframe, object hoặc embed. Điều đó không có nghĩa backend nên chấp nhận mọi tag mà editor có thể sinh ra. Người gửi có thể bỏ qua giao diện, sửa request hoặc gọi API trực tiếp.

Trước khi cho phép, xác định:

- Người dùng cần hiển thị ảnh upload hay ảnh từ URL?
- Có cần nhúng video hoặc bản đồ từ provider cụ thể không?
- Có cần PDF viewer hay một component xem tài liệu không?
- Nội dung được hiển thị công khai, trong tenant hay trong trang quản trị?
- Tài nguyên có chứa dữ liệu riêng tư không?
- Ai được phép upload, publish và chia sẻ?
- Nội dung có xuất hiện trong email, PDF, mobile webview hoặc trang khác không?

Nếu nhu cầu chỉ là ảnh, không cho phép iframe hoặc object. Nếu cần video, cung cấp một loại block video có provider và media ID thay vì nhận HTML iframe tùy ý.

### 2.2. Policy theo loại nội dung

Tách policy theo tính năng. Ví dụ:

| Tính năng | Policy phù hợp |
|---|---|
| Avatar | Chỉ raster format được hỗ trợ, kích thước nhỏ, crop và re-encode |
| Ảnh trong bài viết | Raster allowlist, giới hạn pixel và file size, URL asset nội bộ |
| Video nhúng | Chỉ provider đã duyệt, URL được tạo từ provider ID, iframe sandbox |
| Bản đồ nhúng | Provider và loại embed được phê duyệt, quyền frame tối thiểu |
| PDF | Upload riêng, scan/validate, mở qua viewer được quản lý hoặc tải xuống |
| Rich HTML không có nhu cầu embed | Loại bỏ iframe, object, embed và SVG theo policy |

Không dùng một allowlist rộng cho toàn bộ ứng dụng chỉ vì một trang cần nhúng video. Cấu hình cần thể hiện rõ loại nội dung và nơi render.

### 2.3. Quyền và phạm vi

Kiểm tra authorization ở server cho upload, cập nhật, đọc, publish và xóa asset. Một người dùng không được thay URL asset ID để truy cập file của tenant khác. Nếu asset riêng tư, không phát hành URL công khai lâu dài; dùng quyền truy cập hoặc signed URL có thời hạn.

Với iframe, kiểm tra người dùng có quyền sử dụng block embed trong loại nội dung đó. Nếu chỉ biên tập viên được phép nhúng video, kiểm tra quyền ở API và khi publish, không chỉ ẩn nút trong editor.

## 3. Xử lý image upload an toàn

### 3.1. Không tin extension hoặc Content-Type từ client

Tên file và Content-Type trong multipart request do client cung cấp, nên không đủ để xác nhận định dạng. File tên photo.jpg có thể không phải JPEG; header image/png cũng có thể được gửi cho dữ liệu khác.

Quy trình nên gồm:

1. Giới hạn request body và kích thước file ngay tại ingress.
2. Tạo tên lưu trữ mới do server sinh, không dùng tên đường dẫn từ client.
3. Kiểm tra extension như một tín hiệu phụ theo policy.
4. Kiểm tra magic bytes hoặc file signature.
5. Decode file bằng thư viện ảnh được duy trì trong môi trường có giới hạn.
6. Xác minh decoder nhận đúng format và ảnh có cấu trúc hợp lệ.
7. Áp dụng giới hạn kích thước, chiều rộng, chiều cao và tổng số pixel.
8. Re-encode sang format đầu ra được cho phép.
9. Lưu output đã chuẩn hóa và gắn metadata với owner/tenant.
10. Chỉ publish sau khi các bước xử lý thành công.

Magic bytes cũng không phải bằng chứng tuyệt đối. Một file có thể chứa nhiều cấu trúc hoặc dữ liệu nối thêm. Việc decode thành công bằng parser ảnh phù hợp và re-encode ra một file mới giúp loại bỏ nhiều phần không cần thiết, nhưng vẫn cần thư viện được cập nhật và resource limits.

### 3.2. Decode và re-encode

Với ảnh raster, một pipeline thường dùng là đọc file bằng decoder phù hợp rồi ghi lại thành một representation mới, chẳng hạn JPEG, PNG hoặc WebP theo nhu cầu sản phẩm.

Re-encode giúp:

- Tạo file đầu ra theo format mà ứng dụng chủ động hỗ trợ.
- Loại bỏ dữ liệu nối thêm không thuộc representation ảnh được tạo.
- Chuẩn hóa cấu trúc file.
- Có cơ hội bỏ metadata không cần.
- Giảm sự phụ thuộc vào tên file hoặc MIME type do client gửi.

Re-encode không bảo đảm thư viện decoder không có lỗ hổng. Chạy thư viện trong worker có quota, cập nhật thường xuyên, giới hạn thời gian và bộ nhớ. Không xử lý file không tin cậy bằng tiến trình có quyền filesystem hoặc network rộng.

### 3.3. Chống image bomb và tiêu tốn tài nguyên

Một file nén nhỏ có thể khai báo kích thước pixel rất lớn hoặc tốn nhiều CPU khi decode. Giới hạn cần áp dụng cả trước và trong quá trình xử lý:

- Kích thước upload tối đa theo tính năng.
- Chiều rộng và chiều cao tối đa.
- Tổng số pixel tối đa.
- Số frame tối đa đối với ảnh động.
- Tổng dung lượng sau decode và re-encode.
- Thời gian xử lý và bộ nhớ của worker.
- Số file xử lý đồng thời theo quota.

Không chỉ kiểm tra file byte size. Một ảnh có dung lượng nhỏ vẫn có thể cần bộ nhớ lớn khi giải nén thành bitmap. Tính toán pixel count bằng kiểu số có thể biểu diễn an toàn và tránh overflow khi nhân width với height.

Nếu ảnh vượt giới hạn, từ chối rõ ràng hoặc tạo thumbnail trong worker có quota theo policy. Không để request đồng bộ giữ thread web trong thời gian decode dài.

### 3.4. Metadata và nội dung riêng tư

Ảnh có thể chứa EXIF hoặc metadata khác, ví dụ vị trí GPS, thời gian chụp, model thiết bị, thumbnail hoặc thông tin phần mềm. Nếu sản phẩm không cần các trường này, loại bỏ metadata khi re-encode.

Không trả EXIF cho người xem công khai nếu không có nhu cầu. Với ảnh y tế, ảnh giấy tờ hoặc ảnh nội bộ, đánh giá dữ liệu nhạy cảm và quyền truy cập. Không ghi nội dung ảnh hoặc metadata riêng tư vào log.

### 3.5. SVG cần policy riêng

SVG là định dạng vector dựa trên XML, có namespace, reference và khả năng phức tạp hơn ảnh raster. Không coi SVG là một file ảnh raster chỉ vì extension là .svg hoặc MIME type là image/svg+xml.

Mặc định an toàn cho upload không cần vector là từ chối SVG hoặc chuyển đổi thành raster bằng pipeline được kiểm soát. Nếu sản phẩm cần SVG:

- Dùng sanitizer SVG-aware được duy trì, không dùng HTML sanitizer chung mà chưa xác minh hỗ trợ.
- Allowlist element, attribute và URL/reference theo use case.
- Loại bỏ script, event handler, foreignObject và nội dung active không cần.
- Kiểm soát external reference, CSS, animation và namespace.
- Không nhúng raw SVG inline từ nguồn không tin cậy.
- Phục vụ trên origin tách biệt và với response policy phù hợp.
- Kiểm thử browser parser, DOM và network behavior.

Không cho SVG đi vào object/embed hoặc mở như document cùng origin nếu chưa đánh giá quyền và parser behavior.

## 4. Lưu trữ và phục vụ image

### 4.1. Tên file và vị trí lưu

Không dùng tên file do client gửi làm đường dẫn lưu trực tiếp. Tạo object key hoặc filename ngẫu nhiên, không chứa path separator hay thành phần điều khiển. Lưu tên gốc như metadata nếu nghiệp vụ cần hiển thị hoặc tải xuống, sau khi giới hạn và encode phù hợp.

Lưu file trong object storage hoặc vùng không được thực thi như mã ứng dụng. Không đặt file upload vào thư mục source, thư mục executable hoặc webroot có khả năng diễn giải script. Phân quyền đọc/ghi riêng và kiểm tra tenant ownership.

### 4.2. Origin phục vụ file

Với nội dung không tin cậy, cân nhắc phục vụ từ một origin riêng không chia sẻ cookie xác thực với ứng dụng chính. Điều này giúp giảm hậu quả nếu một định dạng hoặc browser handler có hành vi active ngoài dự kiến.

Không chỉ dựa vào subdomain nếu cookie Domain được đặt quá rộng. Kiểm tra cookie scope, CORS, CSP và quyền truy cập của origin lưu trữ. Private asset cần authorization hoặc signed URL ngắn hạn; public asset cần policy cache rõ ràng.

### 4.3. Header khi phục vụ ảnh

Server nên tạo Content-Type từ format đầu ra đã xác minh, không sao chép giá trị client khai báo. Có thể dùng:

~~~http
Content-Type: image/webp
X-Content-Type-Options: nosniff
Content-Disposition: inline
~~~

Ví dụ chỉ phù hợp khi file thực sự là WebP và sản phẩm chủ định hiển thị inline. Với file không cần preview, ưu tiên Content-Disposition: attachment và tên tải xuống được tạo an toàn. Không phục vụ nội dung không xác định dưới text/html.

nosniff là lớp bổ sung, không sửa MIME type sai. Nếu file được tạo lại thành PNG, response phải khai báo image/png và byte output phải tương ứng.

### 4.4. Cache và quyền

Cache key cần gắn với asset version hoặc immutable object key. Không cache nội dung riêng tư trong shared cache nếu policy không bảo đảm phân tách người dùng. Khi asset bị thay thế hoặc thu hồi, invalidation và URL version phải phản ánh thay đổi.

Không để URL công khai cũ tiếp tục phục vụ file đã bị xóa hoặc thay quyền. Với signed URL, giới hạn thời gian, method và object cụ thể; không dùng một URL có quyền rộng cho nhiều tài nguyên.

## 5. Xử lý image URL trong rich HTML

### 5.1. URL không phải chỉ là chuỗi cần escape

Nếu policy cho phép img src, phải parse URL bằng thư viện chuẩn. Kiểm tra scheme, host, port, userinfo và dạng relative URL theo hợp đồng. Không kiểm tra host bằng tìm chuỗi con hoặc regex đơn giản.

Các lựa chọn an toàn hơn:

- Chỉ cho phép asset ID do server quản lý.
- Chỉ cho phép URL HTTPS thuộc danh sách host chính xác.
- Proxy ảnh qua dịch vụ riêng có egress policy.
- Từ chối URL có scheme hoặc host ngoài policy.

Không mặc định cho phép data URL hoặc blob URL trong HTML được lưu. Data URL có thể chứa payload lớn hoặc định dạng ngoài mong đợi; blob URL gắn với context browser và không phải định danh lưu trữ lâu dài.

### 5.2. External image và tracking

Ảnh từ host ngoài có thể gửi request khi người xem mở trang. Host đó có thể quan sát IP, thời điểm truy cập, user agent và một số metadata request. Một URL có thể được dùng như tracking pixel hoặc thay đổi nội dung sau khi bài viết được duyệt.

Nếu không cần ảnh ngoài, yêu cầu upload qua pipeline của ứng dụng. Nếu cho phép, giới hạn host, cân nhắc proxy/cache và thông báo chính sách phù hợp. Không để URL tùy ý được tải ở trang quản trị hoặc email mà không có đánh giá riêng.

### 5.3. Server-side image proxy và SSRF

Nếu backend tải ảnh từ URL do người dùng cung cấp để tạo thumbnail hoặc cache, tính năng đó trở thành server-side fetch và có nguy cơ SSRF. Không dùng HTTP client tự do với URL không tin cậy.

Cần:

- Chỉ cho phép scheme và host cần thiết.
- Resolve DNS và kiểm tra địa chỉ đích theo egress policy.
- Chặn loopback, private, link-local và địa chỉ metadata nội bộ theo kiến trúc mạng.
- Xử lý redirect có giới hạn và kiểm tra lại từng đích sau redirect.
- Giới hạn response size, timeout, số redirect và loại nội dung.
- Không gửi credential nội bộ hoặc cookie người dùng tới host ngoài.
- Chạy fetch trong worker/service có quyền mạng tối thiểu.

Không chỉ kiểm tra URL ban đầu rồi tin redirect. Đích cuối cùng phải tuân thủ cùng policy.

## 6. Xử lý iframe an toàn

### 6.1. Chỉ cho phép provider đã được phê duyệt

Không nhận nguyên chuỗi iframe HTML hoặc URL iframe tùy ý từ người dùng. Hãy cung cấp block embed có schema rõ, ví dụ provider và media identifier. Server ánh xạ provider đã duyệt sang một URL embed được tạo theo template cố định.

Ví dụ dữ liệu:

~~~json
{
  "provider": "video-provider-a",
  "mediaId": "clip-1042"
}
~~~

Server xác thực provider, định dạng media ID và quyền sử dụng block, rồi tạo src từ origin và path đã định nghĩa. Không dùng URL người dùng gửi trực tiếp làm src.

Nếu cần nhận URL, parse bằng thư viện chuẩn và xác minh scheme HTTPS, hostname chính xác, port, path và query parameters được phép. Không dùng kiểm tra kiểu url.includes("trusted.example"), vì hostname giả có thể chứa chuỗi đó ở vị trí khác.

### 6.2. Dùng sandbox với quyền tối thiểu

Thuộc tính sandbox giới hạn một số khả năng của tài liệu trong iframe. Khi không có token mở quyền, browser áp dụng tập hạn chế mạnh hơn. Chỉ thêm token mà provider và use case thật sự cần, chẳng hạn cho phép script hoặc form nếu có lý do và đã đánh giá.

Ví dụ khái niệm cho một provider đã được duyệt:

~~~html
<iframe
  src="https://player.provider.example/embed/clip-1042"
  title="Video hướng dẫn"
  sandbox="allow-scripts allow-presentation"
  referrerpolicy="strict-origin"
  loading="lazy"
  allow="fullscreen; picture-in-picture">
</iframe>
~~~

Đây là ví dụ minh họa, không phải cấu hình chung cho mọi provider. Kiểm tra tài liệu provider và thử nghiệm quyền cần thiết. Tránh thêm allow-top-navigation, allow-popups, allow-downloads hoặc quyền khác nếu sản phẩm không cần.

Đặc biệt cẩn trọng khi kết hợp allow-scripts và allow-same-origin cho nội dung cùng origin với trang cha. Trong một số cấu hình same-origin, nội dung có thể có khả năng thoát khỏi ý định cô lập của sandbox. Với nội dung không tin cậy, ưu tiên origin tách biệt và token sandbox tối thiểu.

### 6.3. Không cho phép srcdoc tùy ý

Thuộc tính srcdoc đưa một HTML document trực tiếp vào iframe. Nếu ứng dụng cho người dùng cung cấp srcdoc hoặc raw iframe markup, nó mở thêm một HTML parsing context và có thể làm mất tác dụng của policy sanitization bên ngoài.

Mặc định loại bỏ srcdoc khỏi rich HTML. Nếu sản phẩm cần preview HTML, tạo preview service riêng trên origin cô lập, sanitize nội dung, dùng sandbox phù hợp và không cấp quyền cookie hoặc storage của ứng dụng chính.

### 6.4. Permissions Policy và thuộc tính allow

Iframe có thể được cấp quyền cho các tính năng browser thông qua thuộc tính allow, ví dụ camera, microphone, geolocation hoặc fullscreen. Không sao chép allow string từ người dùng hoặc provider mà không review.

Chỉ bật tính năng cần thiết. Đối với camera, microphone, geolocation hoặc clipboard, yêu cầu nghiệp vụ và quyền người dùng phải rõ ràng. Kết hợp iframe allow với Permissions-Policy ở response của trang cha để đặt giới hạn tổng thể.

### 6.5. Referrer policy và loading

Dùng referrerpolicy phù hợp để giới hạn thông tin URL của trang cha được gửi tới provider. Có thể dùng strict-origin hoặc policy hẹp hơn theo nhu cầu. Không gửi query string nhạy cảm hoặc token trong URL embed.

loading="lazy" có thể giảm tải tài nguyên cho iframe ngoài vùng nhìn thấy, nhưng đây là tối ưu hiệu năng, không phải kiểm soát bảo mật. Vẫn cần allowlist, sandbox và CSP.

## 7. CSP cho frame và nội dung nhúng

### 7.1. Phân biệt frame-src và frame-ancestors

Hai directive có hướng kiểm soát khác nhau:

- frame-src quy định nguồn mà trang hiện tại được phép tải vào iframe/frame.
- frame-ancestors quy định những origin nào được phép nhúng chính trang hiện tại trong frame.

Ví dụ, nếu trang chỉ nhúng video từ provider A và bản đồ từ provider B:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://player.provider-a.example https://maps.provider-b.example; object-src 'none'; base-uri 'self'
~~~

Nếu ứng dụng không cần nhúng object, đặt object-src 'none'. Đây là ví dụ policy rút gọn; cần kết hợp các directive khác theo tài nguyên thật của ứng dụng và kiểm thử ở chế độ report-only trước khi enforce nếu phù hợp.

Nếu trang không được nhúng bởi website khác, dùng frame-ancestors 'none'. Nếu chỉ cho một số portal tin cậy nhúng, liệt kê origin chính xác theo policy. Không nhầm frame-ancestors với frame-src.

### 7.2. CSP không thay URL allowlist và sandbox

CSP là lớp phòng vệ ở browser. Nó không xác minh người dùng có quyền tạo embed, không kiểm tra media ID, không bảo vệ backend khỏi SSRF khi server tự fetch URL và không thay thế sandbox.

Hãy kết hợp:

- Server-side provider allowlist.
- URL parser và validation.
- iframe sandbox.
- iframe allow và Permissions-Policy.
- CSP frame-src, object-src và frame-ancestors.
- Authorization và audit.
- Kiểm thử network và browser behavior.

### 7.3. X-Frame-Options và clickjacking

X-Frame-Options chủ yếu kiểm soát việc trang của bạn có được nhúng trong frame của trang khác hay không. Nó không thay thế frame-src để kiểm soát trang cha tải iframe nào. Với CSP hiện đại, frame-ancestors là cơ chế linh hoạt hơn để kiểm soát embedding của chính trang.

Đối với trang quản trị hoặc trang có thao tác nhạy cảm, xác định rõ chính sách chống clickjacking. Không để một trang có quyền cao bị nhúng vào origin không tin cậy.

## 8. Giao tiếp giữa iframe và trang cha

### 8.1. postMessage cần xác minh origin và source

Nếu trang cha giao tiếp với iframe qua postMessage, không dùng wildcard origin cho dữ liệu nhạy cảm. Ở phía nhận message:

- Kiểm tra event.origin khớp chính xác origin được phép.
- Kiểm tra event.source là frame hoặc window dự kiến.
- Validate schema, kiểu, kích thước và loại message.
- Chỉ xử lý command trong allowlist.
- Không coi message là authorization; server vẫn kiểm tra quyền.
- Không gửi token hoặc secret vào message nếu không cần.

Ở phía gửi, dùng targetOrigin cụ thể thay vì wildcard khi biết origin đích. Nếu provider dùng nhiều origin, cấu hình danh sách chính xác và xử lý từng trường hợp.

### 8.2. Không tin dữ liệu frame gửi về

Một iframe có thể bị điều hướng, nội dung provider có thể thay đổi hoặc frame có thể bị chiếm quyền. Mọi message nhận được vẫn là input không tin cậy. Không dùng message để trực tiếp thực hiện hành động đặc quyền, cập nhật thanh toán hoặc thay đổi tài khoản nếu không có xác thực và xác nhận phía server.

### 8.3. Điều hướng và popup

Iframe có thể yêu cầu navigation, popup hoặc mở tab tùy token sandbox và browser policy. Chỉ cấp quyền cần thiết. Nếu cần mở liên kết, yêu cầu frame gửi một message theo schema và trang cha kiểm tra origin, source, URL policy và hành động được phép trước khi điều hướng.

Không để iframe quyết định URL tùy ý mà trang cha sẽ mở.

## 9. Xử lý object và embed

### 9.1. Mặc định loại bỏ khỏi rich HTML

Trong nội dung người dùng gửi, loại bỏ object, embed và các phần tử plugin/embedded tương đương nếu sản phẩm không có use case được phê duyệt. Các phần tử này có thể khiến browser hoặc handler bên ngoài xử lý tài nguyên theo MIME type, có thể tải nội dung khác hoặc dùng renderer phức tạp.

Không cho phép người dùng điều khiển:

- data URL của object.
- type/MIME type tùy ý.
- codebase hoặc classid cũ.
- param lồng nhau.
- fallback markup có thể tạo thêm cấu trúc không được phép.
- URL tài nguyên hoặc plugin configuration.

### 9.2. Dùng viewer hoặc component do ứng dụng quản lý

Nếu cần hiển thị PDF, video hoặc tài liệu, tạo một block có schema rõ. Ví dụ, block PDF chỉ nhận asset ID đã được xác minh; ứng dụng mở asset qua viewer riêng hoặc cung cấp link tải xuống. Viewer cần authorization, CSP, giới hạn tài nguyên và origin phù hợp.

Với media, dùng component video/audio được kiểm soát, định dạng và nguồn đã được allowlist. Không cần cho người dùng gửi object/embed raw để đạt cùng chức năng.

### 9.3. MIME type và response policy

MIME type phải phản ánh nội dung thực tế đã được xác minh. Không tin type attribute của object hoặc Content-Type do client gửi. Với file không preview, dùng attachment và tên file an toàn. Với PDF viewer, kiểm tra parser và browser behavior; có thể cần origin riêng, CSP chặt và giới hạn tải tài nguyên.

Không phục vụ file không xác định dưới MIME type có thể được browser diễn giải như HTML hoặc script.

## 10. HTML sanitizer và rich content policy

### 10.1. Allowlist tag và attribute

Nếu rich HTML được phép, sanitizer cần có policy cụ thể. Ví dụ, img có thể được cho phép với các thuộc tính tối thiểu như src, alt, width và height đã được kiểm tra. Iframe chỉ nên được cho phép khi tính năng embed có provider allowlist, URL builder và policy sandbox. Object và embed thường bị loại bỏ.

Không cho phép mọi attribute chỉ vì tag đã được duyệt. Loại bỏ event handler, srcdoc, style nếu không có CSS policy, và các thuộc tính điều khiển tài nguyên hoặc navigation ngoài nhu cầu.

### 10.2. Sanitizer phải hiểu parser

Không dùng regex để lọc img, iframe hoặc object. HTML parser có cách phục hồi markup sai định dạng và xử lý attribute, namespace riêng. Dùng sanitizer được duy trì, cấu hình allowlist theo tag và attribute, rồi kiểm tra kết quả qua parser/browser đích.

Nếu ứng dụng sửa HTML sau sanitization, ví dụ thêm src, rel, class hoặc đổi URL, phải thực hiện trên cấu trúc DOM/model, xác minh giá trị và sanitize lại fragment cuối trước khi render.

### 10.3. Không tái sử dụng fragment cho context khác

HTML fragment đã sanitize cho trang web không tự động an toàn khi nhúng vào email, PDF, JavaScript, CSS, XML hoặc HTML attribute. Tạo representation riêng cho từng consumer và policy. Không dùng HTML đã sanitize như dữ liệu tin cậy phổ quát.

## 11. Kiểm soát upload và embed ở API

### 11.1. Upload endpoint

Upload endpoint nên:

- Xác thực người dùng và kiểm tra quyền với resource/tenant.
- Giới hạn request size, file size, số file và tốc độ.
- Kiểm tra file signature và decode bằng parser phù hợp.
- Giới hạn pixel/frame và thời gian xử lý.
- Re-encode ảnh raster; xử lý SVG theo policy riêng.
- Quét malware nếu loại file và threat model yêu cầu.
- Lưu bằng object key do server tạo ở storage không thực thi.
- Ghi metadata owner, tenant, loại đã xác minh, kích thước và trạng thái.
- Đưa file vào quarantine cho đến khi xử lý xong.
- Không công bố URL trước khi asset được chấp nhận.

### 11.2. Embed endpoint hoặc block

Nếu người dùng tạo iframe block:

- Nhận provider code và media ID thay vì raw HTML.
- Allowlist provider và kiểm tra media ID.
- Tạo src từ template cố định.
- Gắn sandbox, allow, referrerpolicy và title do ứng dụng quản lý.
- Không cho phép srcdoc hoặc attribute tùy ý.
- Kiểm tra quyền publish và phạm vi audience.
- Ghi audit event cho provider, media ID và người tạo.
- CSP frame-src chỉ cho phép provider đã duyệt.

### 11.3. Không fetch URL để xác minh bằng request tùy tiện

Nếu backend cần kiểm tra URL embed hoặc lấy metadata, không gửi request tới URL do người dùng cung cấp mà không có egress policy. Ưu tiên API chính thức của provider với hostname cố định và identifier đã xác minh.

Nếu phải fetch, giới hạn scheme, host, DNS/IP, redirect, timeout, response size và content type. Không chuyển credential hoặc cookie nội bộ tới host ngoài. Tách dịch vụ fetch khỏi application network có quyền truy cập rộng.

## 12. Ví dụ tổng hợp: bài viết có ảnh và video

Một tác giả tạo bài viết gồm đoạn văn, ảnh upload và video từ provider đã được duyệt.

Luồng xử lý:

1. Server xác thực tác giả và quyền sửa bài.
2. Ảnh được upload qua endpoint riêng, kiểm tra signature, decode, giới hạn pixel, re-encode và lưu ở asset storage.
3. Server trả asset ID, không trả raw filesystem path.
4. Editor gửi rich-text model chứa image node với asset ID và video node chứa provider code cùng media ID.
5. Server validate schema, quyền asset và provider allowlist.
6. Renderer tạo img src từ asset service và iframe src từ template provider cố định.
7. iframe được gắn title, sandbox và allow tối thiểu.
8. Sanitizer áp dụng policy cuối cho HTML fragment.
9. Trang có CSP frame-src và object-src phù hợp; asset origin có response headers đúng.
10. Nội dung được publish và cache theo tenant, asset version và policy version.

Nếu tác giả gửi raw object, embed hoặc iframe với host không được phép, server từ chối hoặc loại bỏ theo policy. Không cố gắng sửa URL bằng cách thay một phần chuỗi.

## 13. Kiểm thử và tiêu chí chấp nhận

### 13.1. Image upload

| Trường hợp | Kết quả mong đợi |
|---|---|
| Extension và MIME type khớp nội dung | Vẫn phải xác minh bằng signature và decoder |
| Extension giả | Không được tin; parser xác định format thực |
| File không phải ảnh | Từ chối |
| File hỏng hoặc parser lỗi | Từ chối có kiểm soát |
| Ảnh có pixel count quá lớn | Từ chối hoặc xử lý trong quota theo policy |
| Ảnh động có quá nhiều frame | Giới hạn hoặc từ chối |
| EXIF GPS không cần thiết | Metadata được loại bỏ |
| SVG upload | Từ chối, rasterize hoặc sanitize bằng policy SVG riêng |
| Tên file chứa path separator | Không ảnh hưởng object key |
| Upload tenant khác | Authorization ngăn truy cập hoặc ghi đè |

### 13.2. Iframe và URL

- URL HTTP hoặc scheme không được phép bị từ chối.
- Host giả chứa chuỗi của provider thật bị từ chối.
- Port, userinfo, path và query ngoài template bị từ chối.
- Redirect tới host ngoài allowlist không được theo tự động.
- iframe không có sandbox hoặc token quyền thừa bị từ chối trong output.
- srcdoc và raw iframe HTML bị loại bỏ.
- CSP frame-src chặn origin ngoài danh sách.
- Permissions Policy và iframe allow chỉ cấp quyền cần thiết.
- postMessage từ origin hoặc source không mong đợi bị bỏ qua.
- Nội dung embed không thể điều hướng hoặc mở popup ngoài policy.

### 13.3. Object/embed và parser

- object, embed và param bị loại bỏ nếu không có use case được phê duyệt.
- MIME type do client khai không quyết định renderer.
- Không có plugin handler hoặc file không xác định được mở inline.
- Sanitizer xử lý markup sai định dạng bằng parser được duy trì.
- DOM sau parse không có tag/attribute ngoài allowlist.
- Không có request mạng ngoài policy do resource reference tạo ra.

### 13.4. End-to-end và regression

- Kiểm tra upload qua ingress, worker, object storage và CDN.
- Kiểm tra quyền đọc asset của user/tenant khác.
- Kiểm tra response Content-Type và nosniff.
- Kiểm tra CSP trên trang render và origin asset.
- Kiểm tra browser và webview được hỗ trợ.
- Kiểm tra cache invalidation khi asset bị thay hoặc thu hồi.
- Kiểm tra dịch vụ thumbnail/preview không bị SSRF.
- Chạy regression test khi nâng cấp image decoder, sanitizer, proxy hoặc browser support.

### 13.5. Tiêu chí chấp nhận

Có thể phát hành khi:

- Image được xác minh bằng nội dung và parser, giới hạn tài nguyên và chuẩn hóa trước khi public.
- SVG có policy riêng hoặc bị từ chối.
- File được lưu ngoài vùng thực thi, dùng tên do server tạo và có authorization.
- Iframe chỉ được tạo từ provider allowlist và media ID đã xác minh.
- Sandbox, allow, referrerpolicy và CSP được cấu hình tối thiểu.
- Object/embed bị chặn hoặc dùng viewer chuyên biệt có threat model riêng.
- Không có raw HTML hoặc URL tùy ý đi vào resource sink.
- Server-side fetch có egress policy chống SSRF.
- Có test qua toàn bộ upload, render, proxy và browser path.

## 14. Sai lầm thường gặp

- **Tin extension hoặc MIME type do client gửi:** không chứng minh file là ảnh.
- **Chỉ kiểm tra magic bytes:** file vẫn cần decode bằng parser phù hợp và giới hạn tài nguyên.
- **Không giới hạn pixel count:** file nhỏ có thể giải nén thành bitmap rất lớn.
- **Lưu tên file gốc làm path:** có thể gây path confusion hoặc ghi đè.
- **Phục vụ upload từ cùng origin đặc quyền:** làm tăng ảnh hưởng của nội dung active hoặc parser lỗi.
- **Cho phép SVG như PNG/JPEG:** SVG có XML structure và khả năng riêng.
- **Nhận URL ảnh tùy ý:** có thể tracking hoặc tải nguồn ngoài.
- **Backend fetch URL tùy ý:** tạo SSRF và rủi ro redirect/DNS.
- **Nhận raw iframe HTML:** người dùng điều khiển src và attribute.
- **Chỉ kiểm tra URL bằng substring:** có thể chấp nhận hostname giả.
- **Không dùng sandbox:** frame có thể có quyền rộng hơn nhu cầu.
- **Cấp allow token quá rộng:** mở popup, navigation, download hoặc capability không cần.
- **Nhầm frame-src với frame-ancestors:** kiểm soát nguồn frame tải và ai được nhúng trang là hai chiều khác nhau.
- **Dùng wildcard postMessage:** có thể nhận message từ origin ngoài dự kiến.
- **Cho object/embed để xem PDF:** mở MIME handler hoặc renderer phức tạp không cần thiết.
- **Tin sanitizer chung xử lý mọi SVG/namespace:** cần xác minh parser và policy cụ thể.
- **Chỉ kiểm tra editor:** API có thể nhận raw markup trực tiếp.
- **Bỏ qua asset authorization và cache:** có thể rò rỉ file giữa tenant.

## 15. Checklist review

Trước khi cho phép image, iframe hoặc embedded object trong rich content, hãy xác nhận:

- [ ] Use case và audience được xác định; chỉ bật loại embed thực sự cần.
- [ ] Quyền upload, publish, đọc và xóa được kiểm tra phía server.
- [ ] File size, request size, pixel count, frame count và thời gian xử lý có giới hạn.
- [ ] Extension và Content-Type client không được coi là bằng chứng định dạng.
- [ ] File được xác minh bằng signature và decoder; raster image được re-encode.
- [ ] Metadata EXIF không cần thiết được loại bỏ.
- [ ] SVG bị từ chối hoặc có sanitizer/pipeline SVG riêng.
- [ ] Tên lưu trữ do server tạo; file ở storage không thực thi.
- [ ] Asset private có authorization hoặc signed URL phù hợp.
- [ ] Response dùng Content-Type chính xác và X-Content-Type-Options: nosniff.
- [ ] Nội dung upload không tin cậy được phục vụ trên origin và CSP phù hợp.
- [ ] Image URL được parse và kiểm tra scheme/host; data URL bị giới hạn theo policy.
- [ ] Server-side fetch có egress controls, redirect validation, timeout và response-size limit.
- [ ] Iframe chỉ dùng provider allowlist và URL được tạo từ identifier đã xác minh.
- [ ] iframe có sandbox và allow tối thiểu, title và referrerpolicy phù hợp.
- [ ] Không cho phép srcdoc hoặc raw iframe attribute tùy ý.
- [ ] CSP frame-src, frame-ancestors và object-src được cấu hình đúng mục đích.
- [ ] postMessage kiểm tra chính xác origin, source và schema.
- [ ] object/embed bị loại bỏ hoặc thay bằng viewer/component chuyên biệt.
- [ ] HTML sanitizer dùng parser và allowlist tag/attribute theo tính năng.
- [ ] Có test parser, browser, network, tenant authorization và SSRF boundary.
- [ ] Cache, asset version và quyền truy cập được xử lý khi file bị thay hoặc thu hồi.

Image, iframe và embedded object cần được coi là ba loại tài nguyên khác nhau. Hãy xác minh và chuẩn hóa file ảnh trước khi lưu hoặc phục vụ; tạo iframe từ provider đã duyệt với sandbox, CSP và quyền tối thiểu; và mặc định loại bỏ object/embed nếu không có viewer chuyên biệt. Kết hợp kiểm soát URL, authorization, origin, giới hạn tài nguyên và kiểm thử end-to-end giúp rich content giữ được chức năng cần thiết mà không trao quyền tải hoặc thực thi nội dung tùy ý cho dữ liệu người dùng.
