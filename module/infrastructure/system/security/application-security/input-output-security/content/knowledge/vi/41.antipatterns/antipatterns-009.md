# Trả Content-Type sai khiến browser sniff nội dung

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, response header là một phần của ranh giới đầu ra. Browser dùng Content-Type để biết response là HTML, CSS, JavaScript, JSON, ảnh, font hay dữ liệu nhị phân. Nếu server khai báo sai hoặc bỏ trống Content-Type, một số browser và một số loại response có thể suy đoán kiểu nội dung từ bytes (MIME sniffing). Khi browser diễn giải dữ liệu theo kiểu khác với dự định của ứng dụng, nội dung do người dùng kiểm soát có thể trở thành HTML hoặc script trong một origin đáng tin cậy, dẫn đến XSS, thực thi nội dung ngoài ý muốn hoặc sai lệch cách xử lý dữ liệu.

Anti-pattern là trả một loại nội dung nhưng khai báo Content-Type khác, dùng một header chung cho mọi route, tin filename hoặc MIME type do client gửi, hay trông chờ browser “đoán đúng”. Ví dụ nguy hiểm gồm trả file upload dưới dạng text/html, trả JSON với text/html, phục vụ nội dung tùy ý dưới application/javascript, hoặc trả bytes không rõ định dạng mà không có policy tải xuống.

Thiết kế đúng cần xác định representation thực sự được trả, đặt Content-Type phù hợp, khai báo charset khi cần, kiểm soát Content-Disposition, và thêm X-Content-Type-Options: nosniff cho các response phù hợp. Với nội dung do người dùng cung cấp, cần kiểm tra file ở server, cô lập origin khi cần và thử nghiệm hành vi trên browser/proxy thực tế. Header đúng là điều kiện cần; nó không thay thế validation, authorization, output encoding hay cách ly nội dung.

## 1. Content-Type quyết định cách client diễn giải bytes

HTTP body là một dãy bytes. Content-Type mô tả media type của representation để client chọn parser và cách hiển thị. Ví dụ:

| Nội dung thực tế | Content-Type thường dùng |
|---|---|
| Trang HTML | text/html; charset=utf-8 |
| CSS | text/css; charset=utf-8 |
| JavaScript | text/javascript; charset=utf-8 |
| JSON | application/json |
| JSON Problem Details | application/problem+json |
| XML | application/xml hoặc loại XML cụ thể |
| PNG | image/png |
| JPEG | image/jpeg |
| PDF | application/pdf |
| ZIP | application/zip |
| Nội dung nhị phân không xác định | application/octet-stream |

Content-Type phải mô tả representation đang gửi. Nó không được chọn chỉ dựa trên URL extension, tên file, request Accept hoặc một header do client khai báo mà chưa kiểm tra. Một endpoint có thể trả nhiều representation theo content negotiation; khi đó mỗi response cần header tương ứng với representation thực tế.

Không dùng Content-Type như một nhãn tùy ý để “ép” browser hiển thị theo ý muốn. Browser có quy tắc xử lý theo destination (navigation, script, stylesheet, image, fetch), media type, security header và implementation. Khai báo sai làm behavior khó dự đoán và có thể mở ra parser khác với parser mà server mong đợi.

## 2. MIME sniffing là gì?

MIME sniffing là quá trình client suy đoán media type từ nội dung bytes hoặc ngữ cảnh khi header không có, không rõ ràng hoặc có quy tắc cho phép sniff. Browser có thể kiểm tra signature hoặc pattern đầu file để quyết định nội dung giống HTML, ảnh, audio, video hay định dạng khác.

Ví dụ, server trả file do user upload với Content-Type text/plain nhưng nội dung bắt đầu bằng HTML. Tùy browser, destination và header khác, nội dung có thể được diễn giải hoặc hiển thị khác với kỳ vọng của ứng dụng. Nếu file được phục vụ từ origin chứa session cookie và quyền của ứng dụng, việc diễn giải thành active content có thể gây XSS.

Không phải mọi browser đều sniff theo cùng cách, và sniffing behavior không giống nhau cho mọi destination. Một navigation tới URL, một script fetch, một stylesheet fetch và một image load có các quy tắc khác nhau. Vì vậy, không dựa vào một phép thử duy nhất hoặc giả định “browser luôn tin Content-Type”.

## 3. Tại sao Content-Type sai là vấn đề bảo mật?

Một response type sai có thể làm thay đổi parser và quyền thực thi của dữ liệu.

Các tình huống thường gặp:

- File upload do người dùng kiểm soát được trả dưới Content-Type cho phép browser parse HTML.
- JSON API trả text/html, khiến browser có thể xử lý response như tài liệu HTML trong một số luồng.
- Nội dung văn bản do user nhập được đóng gói thành file nhưng server khai báo JavaScript hoặc HTML.
- Static server dùng extension mapping không chính xác hoặc default type không an toàn.
- Proxy/CDN ghi đè hoặc loại bỏ Content-Type.
- Một route trả HTML khi thành công nhưng JSON khi lỗi mà header không thay đổi theo representation.
- Server tin Content-Type từ multipart request rồi phát lại nguyên giá trị đó trong response.

Khi dữ liệu không tin cậy được phục vụ từ cùng origin với ứng dụng, browser có thể gắn dữ liệu đó với quyền của origin. XSS trong origin chính có thể truy cập những tài nguyên mà người dùng đang đăng nhập được phép truy cập, tùy cookie flags, CSP và ứng dụng. Do đó, loại response và origin phục vụ file là quyết định kiến trúc, không chỉ là vấn đề hiển thị.

## 4. Content-Type phải theo bytes và contract của endpoint

Server nên biết endpoint trả loại representation nào. Với nội dung do ứng dụng tạo, media type thường được xác định từ contract và serializer. Với file upload hoặc file được lưu trữ, cần kiểm tra định dạng bằng pipeline đáng tin cậy và lưu metadata do server xác định.

Ví dụ:

- API trả object JSON: serializer JSON và Content-Type application/json.
- Trang lỗi HTML: template HTML và Content-Type text/html; charset=utf-8.
- File PDF đã được xác minh: application/pdf.
- File không hỗ trợ preview: application/octet-stream và thường kèm Content-Disposition: attachment.
- Ảnh đã được giải mã/encode lại bởi server: media type tương ứng với format output mới.
- File gốc chưa được xác minh: không suy ra media type chỉ từ extension hoặc client header.

File signature (magic bytes) là tín hiệu hữu ích nhưng không phải bằng chứng hoàn chỉnh. Một số định dạng có container phức tạp, polyglot hoặc parser behavior khác nhau; signature có thể giả mạo. Với loại file rủi ro, cần parse bằng thư viện phù hợp, giới hạn tài nguyên, quét malware và có thể chuyển đổi sang representation an toàn.

## 5. Không tin Content-Type do client gửi

Multipart upload thường có part header như Content-Type: image/png. Giá trị này do client gửi và có thể bị giả mạo. Filename extension cũng do client kiểm soát. Không dùng hai giá trị đó làm căn cứ duy nhất để lưu, preview hoặc phát file.

Một pipeline upload nên:

1. Giới hạn request size, số part và kích thước file.
2. Đọc file vào vùng quarantine/private storage.
3. Xác minh loại file bằng parser/signature phù hợp với policy.
4. Kiểm tra cấu trúc và giới hạn tài nguyên khi giải mã.
5. Quét malware nếu phù hợp với loại nội dung và threat model.
6. Từ chối hoặc chuyển đổi file không đáp ứng policy.
7. Sinh storage key phía server, tách khỏi filename do client gửi.
8. Lưu media type đã xác định bởi server cùng nguồn gốc và kết quả kiểm tra.
9. Chỉ publish khi trạng thái kiểm tra đạt policy.

Không trả lại nguyên Content-Type từ upload header trong response. Nếu server chuyển đổi ảnh JPEG thành WebP, Content-Type của response phải là image/webp. Nếu không thể xác định hoặc không muốn preview, dùng application/octet-stream và tải xuống.

## 6. X-Content-Type-Options: nosniff

Header X-Content-Type-Options: nosniff yêu cầu browser không tự suy đoán một số loại response trong các context được chuẩn hóa. Trong các browser hiện đại, nosniff đặc biệt quan trọng với request destination là script và stylesheet: response có MIME type không phù hợp có thể bị chặn thay vì được diễn giải theo suy đoán.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store

{"status":"ok"}
```

Với HTML page:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'
```

Cần hiểu đúng giới hạn: nosniff không phải một bộ lọc nội dung và không biến sai Content-Type thành đúng. Nó không thay thế việc chọn media type chính xác, không sanitize HTML, không xác thực file và không bảo vệ mọi trường hợp navigation/sniffing theo cùng một cách. Browser behavior phụ thuộc destination và implementation. Hãy dùng nosniff như lớp phòng vệ bổ sung cùng với header đúng và origin isolation.

Không đặt nosniff rồi tiếp tục trả mọi thứ dưới text/plain hoặc application/octet-stream trong khi mong browser xử lý đúng tất cả tính năng. Script/style có thể bị chặn nếu MIME không phù hợp; đó là hành vi an toàn hơn nhưng có thể làm ứng dụng hỏng. Sửa Content-Type theo contract.

## 7. HTML, JSON và JavaScript phải có media type riêng

Không dùng một Content-Type cho nhiều loại representation chỉ vì cùng một controller hoặc domain object.

| Endpoint/representation | Content-Type | Ghi chú |
|---|---|---|
| HTML page | text/html; charset=utf-8 | Template render HTML |
| JSON API | application/json | Serializer JSON |
| Problem Details | application/problem+json | Error response theo contract |
| JavaScript module | text/javascript | Nội dung script do ứng dụng phát hành |
| CSS | text/css | Stylesheet |
| Plain text | text/plain; charset=utf-8 | Chỉ khi contract là text thuần |

Đặc biệt, không trả user content hoặc file text dưới application/javascript. Không trả JSON dưới text/html rồi kỳ vọng frontend parse nó như JSON. Fetch API có thể parse JSON khi gọi response.json(), nhưng Content-Type vẫn cần chính xác để client, proxy, cache, security control và tooling hiểu đúng representation.

Không dùng application/json làm Content-Type cho HTML error page chỉ vì route là API. Nếu endpoint API lỗi, vẫn trả JSON error contract. Nếu browser navigation tới trang HTML, trả HTML theo contract riêng. Việc chọn representation nên dựa vào route và Accept theo quy tắc rõ ràng.

## 8. Charset và Unicode

Với text media type, khai báo charset rõ ràng khi contract yêu cầu. Ứng dụng hiện đại nên chuẩn hóa response text về UTF-8 và khai báo đúng, ví dụ text/html; charset=utf-8 hoặc text/plain; charset=utf-8.

Các lỗi thường gặp:

- Body được encode UTF-8 nhưng header khai báo charset khác.
- Header nói UTF-8 nhưng body được ghi bằng encoding khác.
- Middleware ghi Content-Type lần hai với charset không khớp.
- Proxy chuyển đổi hoặc nén response mà không giữ metadata chính xác.
- JSON serializer tạo UTF-8 nhưng code tự thêm charset/Content-Type sai.

Không tự đoán charset từ dữ liệu do user gửi. Decode input theo encoding được contract quy định, reject sequence không hợp lệ theo policy, sau đó encode output bằng UTF-8. Canonicalization Unicode là vấn đề riêng; charset đúng không có nghĩa chuỗi đã canonicalize hoặc đã được validation.

## 9. File upload: preview và download là hai use case khác nhau

Preview trong browser và tải xuống có threat model khác nhau.

**Preview** cho phép browser parse representation trực tiếp. Chỉ bật với loại file đã được xác minh và cách hiển thị an toàn. Với HTML, SVG, XML hoặc PDF có active features, cần đánh giá parser behavior, script support, external references và origin. Không preview raw user HTML từ origin ứng dụng chính.

**Download** thường nên dùng Content-Disposition: attachment để yêu cầu tải file thay vì inline preview. Header này giúp định hướng browser nhưng không phải bảo đảm tuyệt đối cho mọi client và không thay thế Content-Type chính xác, nosniff, origin isolation hoặc file validation.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="document.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Tên file trong Content-Disposition phải được tạo bằng API/framework hỗ trợ và xử lý Unicode, quote, CR/LF, separator theo chuẩn. Không nối filename thô vào header. Nếu cần giữ tên gốc, sanitize cho display/download metadata và vẫn dùng storage key riêng do server sinh.

## 10. Phục vụ nội dung do người dùng tạo từ origin riêng

Một biện pháp mạnh là lưu và phục vụ user-generated content từ một origin riêng biệt, không chia sẻ cookie hoặc quyền ứng dụng chính. Ví dụ ứng dụng chính dùng app.example.test, còn file do user upload được phục vụ từ user-content.example-cdn.test với cookie scope tách biệt.

Mục tiêu:

- Tránh cho active content của user chạy trong origin chứa session ứng dụng.
- Không gửi application session cookie tới content origin.
- Dùng CSP hạn chế nếu có thể render nội dung.
- Tách quyền CORS và không bật credential sharing tùy tiện.
- Không dùng cùng service worker scope hoặc storage origin.
- Dùng domain riêng không có cookie Domain rộng bao phủ cả hai host.
- Cân nhắc sandboxed iframe cho preview theo nhu cầu sản phẩm.

Chỉ dùng subdomain khác nhưng vẫn chia sẻ cookie Domain=.example.test có thể làm giảm hiệu quả cách ly. Cần rà soát cookie Domain, SameSite, CORS, postMessage, redirect và CSP. Một origin riêng cũng không làm file trở nên an toàn; nó giảm tác động nếu browser parse nội dung độc hại.

## 11. SVG, HTML, XML và định dạng có active content

Không phải mọi file “tài liệu” đều là dữ liệu thụ động.

- HTML có thể chứa script, event handler, form, navigation và resource loading.
- SVG có thể có script/event handler, external reference và markup phức tạp.
- XML có thể chứa entity/external reference tùy parser và cấu hình.
- PDF có thể chứa link, form hoặc active feature theo viewer.
- Office document có thể chứa macro, external link hoặc embedded object.
- Media container có thể khai báo codec/parser phức tạp.

Nếu sản phẩm chỉ cần ảnh, cân nhắc decode ảnh bằng thư viện đã cập nhật rồi encode lại thành raster format được hỗ trợ, loại metadata không cần và lưu output mới. SVG upload nên được sanitize bằng policy SVG chuyên dụng hoặc chuyển đổi thành raster nếu tính năng không cần vector. Không dùng sanitizer HTML thông thường cho mọi loại XML/SVG.

Với XML parser, tắt external entity và DTD nếu không cần; giới hạn entity expansion, depth và size. Content-Type application/xml không tự bảo vệ parser khỏi XXE hoặc resource exhaustion.

## 12. Content-Disposition và inline rendering

Content-Disposition có thể là inline hoặc attachment. Inline cho phép browser thử render theo media type; attachment khuyến khích tải xuống. Chọn theo use case và loại nội dung.

- Dùng inline cho representation do server tạo và đã được kiểm tra, ví dụ ảnh avatar đã re-encode.
- Dùng attachment cho file không cần preview hoặc chưa có parser-safe preview.
- Không để query parameter tùy ý quyết định inline cho mọi loại file.
- Không tin extension trong filename để quyết định media type.
- Đặt filename an toàn và có encoding phù hợp.
- Tránh inline HTML/SVG từ user trong origin chính.

Content-Disposition không phải cơ chế chống XSS độc lập. Một số browser, extension hoặc download workflow có thể xử lý file khác nhau; người dùng có thể mở file bằng ứng dụng ngoài. Vẫn phải kiểm tra file, xác định media type và cô lập nội dung.

## 13. Content negotiation và Vary

Một endpoint có thể trả HTML hoặc JSON tùy Accept header. Khi đó server phải chọn representation rõ ràng và trả Content-Type tương ứng. Nếu response được cache và representation phụ thuộc Accept, cần Vary: Accept để cache không phục vụ HTML cho client JSON hoặc ngược lại.

Ví dụ:

```http
Vary: Accept
Content-Type: application/problem+json
```

Không phản chiếu Accept header thô thành Content-Type. Parse Accept bằng framework negotiation, chỉ chọn media type mà endpoint hỗ trợ và trả 406 Not Acceptable khi không có representation phù hợp theo contract.

Không để middleware mặc định đổi Content-Type sau controller. Test cần xác nhận header cuối cùng sau toàn bộ filter, compression, reverse proxy và CDN.

## 14. Static file server và reverse proxy

Static server, object storage gateway, CDN và reverse proxy có thể tự gán Content-Type dựa trên extension hoặc metadata object. Nếu metadata sai từ lúc upload, edge server có thể phát sai header dù application code đúng.

Cần kiểm tra:

- Extension-to-MIME mapping của static server.
- Default type cho extension không biết.
- Metadata Content-Type khi upload object storage.
- Header override tại CDN/edge.
- Response transformation, compression và caching.
- Error page do proxy sinh.
- Redirect từ content origin sang application origin.
- Range request và partial response giữ đúng media type.
- Header bị duplicate hoặc middleware ghi đè.

Không cấu hình một default Content-Type nguy hiểm cho mọi file. Với file không biết, application/octet-stream là lựa chọn phổ biến cho binary download; nhưng vẫn phải xác định disposition, cache, authorization và origin. Không coi CDN là nơi có thể tự suy đoán và sửa metadata thay cho origin.

## 15. Ví dụ cấu hình trong ứng dụng

Ví dụ Spring MVC trả JSON:

```java
@GetMapping(
    path = "/api/profile",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<ProfileResponse> getProfile() {
    ProfileResponse body = profileService.getCurrentProfile();

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_JSON)
        .header("X-Content-Type-Options", "nosniff")
        .body(body);
}
```

Ví dụ Spring MVC trả file download đã được kiểm tra:

```java
@GetMapping("/files/{id}/download")
public ResponseEntity<Resource> download(@PathVariable UUID id) {
    AuthorizedFile file = fileService.loadAuthorizedDownload(id);

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .header("X-Content-Type-Options", "nosniff")
        .header(
            HttpHeaders.CONTENT_DISPOSITION,
            ContentDisposition.attachment()
                .filename(file.safeDownloadName(), StandardCharsets.UTF_8)
                .build()
                .toString()
        )
        .cacheControl(CacheControl.noStore())
        .body(file.resource());
}
```

Ví dụ minh họa; API ContentDisposition và cách tạo Resource phụ thuộc phiên bản Spring. Tên file phải được kiểm soát trước khi đưa vào builder; file service cần xác thực quyền, trạng thái quarantine và chính sách download. Với file đã xác minh và preview được, dùng media type cụ thể đã xác định ở server, không mặc định octet-stream cho mọi representation.

Ở Node/Express, có thể dùng response.type hoặc helper tương ứng để đặt MIME type theo route; không nhận type trực tiếp từ request. Cấu hình static middleware cần kiểm tra mapping và fallback. Dù framework có helper, cần xác minh header cuối cùng trên wire.

## 16. Error response cũng phải khai báo đúng Content-Type

Một endpoint API có thể trả JSON khi thành công nhưng exception handler lại trả HTML debug page hoặc text/plain. Client gọi response.json() sẽ thất bại, còn browser navigation có thể render nội dung khác với dự kiến.

Hãy định nghĩa error contract cho từng loại endpoint:

- JSON API: application/json hoặc application/problem+json.
- HTML page: text/html; charset=utf-8, template auto-escaping và CSP.
- Plain-text endpoint: text/plain; charset=utf-8.
- File endpoint: media type của representation hoặc application/octet-stream cho download.

Không trả stack trace trong HTML error page production. Không trả raw exception message trong JSON. Không để default proxy error page lộ banner hoặc upstream hostname. Header X-Content-Type-Options: nosniff nên được áp dụng nhất quán qua cả success và error path, theo policy của gateway/application.

## 17. Content-Type không phải output encoding

Content-Type cho browser biết loại representation. Output encoding bảo vệ dữ liệu khi đặt vào cú pháp của một context. Hai biện pháp giải quyết hai vấn đề khác nhau.

Ví dụ:

- Trả text/html đúng không tự escape giá trị user được nội suy vào HTML.
- Trả application/json đúng không làm cho frontend an toàn nếu gán field vào innerHTML.
- Trả text/plain không đảm bảo mọi browser/destination sẽ luôn hiển thị bytes như text trong mọi tình huống.
- Thêm nosniff không sanitize file.
- Dùng application/octet-stream không thay authorization hoặc malware scanning.

Với HTML, dùng template auto-escaping và không gọi raw API tùy tiện. Với JSON, serialize bằng thư viện chuẩn và render client data như text. Với URL, parse/validate scheme và encode component. Với JavaScript/CSS, tránh ghép source từ input. Với file, kiểm tra representation và chọn origin/disposition phù hợp.

## 18. Cache và security headers trên response file

Response file có thể được cache ở browser, proxy hoặc CDN. Cần đặt policy theo mức nhạy cảm:

- File riêng tư: authorization trước khi trả và Cache-Control private/no-store tùy yêu cầu.
- File công khai đã publish: cache có thể bật với immutable/versioned URL nếu policy cho phép.
- File quarantine/chưa kiểm tra: không publish hoặc cache công khai.
- Error response chứa dữ liệu cá nhân: no-store.
- Content-Type và Content-Disposition phải ổn định qua cache.
- Vary phải phản ánh header làm thay đổi representation.
- Không để cache dùng chung response giữa hai người dùng khi authorization khác nhau.

Security header nên được thêm ở một tầng có coverage đầy đủ, nhưng không được duplicate hoặc ghi đè sai. Kiểm tra header cuối cùng sau proxy/CDN và cả response 304/206 nếu có. Với file download, bảo đảm authorization được kiểm tra trước khi CDN phục vụ object hoặc dùng signed URL có TTL và scope phù hợp.

## 19. Kiểm thử Content-Type và MIME sniffing

Test cần kiểm tra response header thực tế, body representation và hành vi browser. Unit test controller chưa đủ nếu proxy/CDN hoặc middleware có thể thay header.

### Contract tests

- HTML response có text/html và charset đúng.
- JSON response có application/json hoặc problem+json theo contract.
- CSS/JavaScript có media type chính xác.
- File PDF/ảnh đã xác minh có media type khớp output bytes.
- Unknown binary download dùng octet-stream theo policy.
- Error handler giữ đúng representation.
- Accept negotiation trả Content-Type và Vary chính xác.

### Security tests

- Response phù hợp có X-Content-Type-Options: nosniff.
- User upload không thể chọn Content-Type tùy ý cho response.
- HTML/SVG/XML upload không được preview từ application origin nếu chưa có policy.
- File download dùng attachment và filename không thể chèn CR/LF.
- Response text/JSON không bị diễn giải thành HTML/script ngoài ý muốn.
- CSP, CORS, cookie domain và content origin được kiểm tra.
- Cache không phục vụ file riêng tư cho caller khác.

### Browser/proxy tests

- Kiểm tra navigation, script, stylesheet, image và fetch destination trên browser được hỗ trợ.
- Kiểm tra response khi Content-Type thiếu hoặc sai trong môi trường test cô lập.
- Xác nhận nosniff chặn script/style có MIME type không phù hợp theo browser support.
- Kiểm tra static server, object storage, reverse proxy và CDN không ghi đè header.
- Kiểm tra compression, range request, redirect và error page.
- Dùng browser automation để xác minh DOM không tạo active element từ user file.

Không chạy thử file độc hại trong môi trường người dùng hoặc production. Dùng fixture an toàn trong test environment cô lập và kiểm tra parser behavior theo policy.

## 20. Lỗi thiết kế thường gặp

- Bỏ Content-Type hoặc trả generic type cho mọi route.
- Trả JSON dưới text/html hoặc HTML dưới application/json.
- Tin extension hoặc multipart Content-Type do client gửi.
- Phát lại Content-Type upload header vào download response.
- Dùng application/javascript cho nội dung do user kiểm soát.
- Cho browser preview raw HTML/SVG từ cùng origin với ứng dụng.
- Chỉ thêm nosniff nhưng vẫn khai báo media type sai.
- Nghĩ nosniff chặn mọi MIME sniffing trong mọi browser context.
- Dùng Content-Disposition attachment như lớp bảo vệ duy nhất.
- Không kiểm tra CDN/object storage/static server metadata.
- Để error handler trả debug HTML cho JSON API.
- Không khai báo charset nhất quán với bytes.
- Nối filename thô vào Content-Disposition.
- Cache response file riêng tư mà không xét authorization.
- Không test header cuối cùng trên browser/proxy thực tế.

## 21. Checklist triển khai

- [ ] Mỗi endpoint xác định representation và media type theo contract.
- [ ] Content-Type phản ánh đúng bytes/serializer output, không lấy từ client.
- [ ] JSON, HTML, CSS, JavaScript, XML và file download có media type riêng.
- [ ] Text response dùng UTF-8 và charset khai báo khớp với bytes theo contract.
- [ ] X-Content-Type-Options: nosniff được áp dụng nhất quán theo policy.
- [ ] Không coi nosniff là thay thế cho Content-Type đúng, validation hoặc sanitization.
- [ ] Upload được quarantine, xác minh bằng parser/signature phù hợp và giới hạn tài nguyên.
- [ ] Không tin filename extension hoặc multipart Content-Type.
- [ ] User-generated content được phục vụ từ origin riêng khi threat model yêu cầu.
- [ ] Preview và download có policy khác nhau; download dùng attachment khi phù hợp.
- [ ] Content-Disposition filename được tạo bằng API an toàn và từ chối CR/LF.
- [ ] HTML, SVG, XML và PDF được đánh giá active content/parser behavior.
- [ ] Accept negotiation và Vary được cấu hình đúng.
- [ ] Static server, object storage, proxy và CDN giữ Content-Type chính xác.
- [ ] Error response dùng representation phù hợp với API/page contract.
- [ ] Cache policy, authorization, CSP, CORS và cookie scope phù hợp với file origin.
- [ ] Integration/browser tests kiểm tra header, body, nosniff và destination behavior.
- [ ] Regression test chạy khi thay framework, proxy, CDN hoặc file-processing library.

Trả Content-Type sai khiến browser sniff nội dung là anti-pattern vì nó giao quyền chọn parser cho heuristic và ngữ cảnh của client. Hãy định nghĩa representation cho từng endpoint, đặt media type khớp bytes, dùng UTF-8 nhất quán và thêm X-Content-Type-Options: nosniff như lớp bổ sung. Với file do người dùng tạo, xác minh định dạng, tách preview khỏi download và cân nhắc phục vụ từ origin riêng. Kiểm tra cả response cuối cùng sau middleware/proxy/CDN và xác minh hành vi trên browser; header đúng cần đi cùng validation, authorization, output encoding và cách ly nội dung.
