# Content-Type chính xác và X-Content-Type-Options

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **HTTP response security**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

Mỗi HTTP response mang một representation: HTML, JSON, JavaScript, CSS, ảnh, tài liệu tải xuống hoặc một định dạng khác. Header `Content-Type` khai báo media type của representation đó. Nếu khai báo sai hoặc bỏ trống, browser và các thành phần trung gian có thể phải suy đoán cách xử lý nội dung. Sự khác biệt giữa loại nội dung server định gửi và cách client diễn giải có thể tạo ra MIME confusion, thực thi nội dung ngoài dự kiến hoặc làm sai cách xử lý dữ liệu.

Hai kiểm soát cần phối hợp:

- **Content-Type chính xác:** khai báo đúng media type và charset cho bytes thực sự được trả về.
- **X-Content-Type-Options: nosniff:** yêu cầu browser không thực hiện một số hành vi MIME sniffing; đặc biệt, browser áp dụng kiểm tra MIME nghiêm ngặt cho các response được dùng làm script hoặc stylesheet.

`nosniff` là lớp phòng thủ bổ sung. Nó không sửa một `Content-Type` sai, không xác thực nội dung tệp và không phải cơ chế ngăn mọi cách browser diễn giải nội dung. Ứng dụng vẫn phải chọn media type đúng, kiểm soát tệp tải lên và tách biệt nội dung không tin cậy.

## 1. Content-Type mô tả representation của response

Header `Content-Type` có dạng tổng quát:

~~~http
Content-Type: type/subtype
~~~

Một số media type thường gặp:

| Nội dung thực sự trả về | Content-Type phù hợp |
|---|---|
| HTML | `text/html; charset=utf-8` |
| Văn bản thuần | `text/plain; charset=utf-8` |
| JSON API | `application/json` |
| JavaScript | `text/javascript; charset=utf-8` |
| CSS | `text/css; charset=utf-8` |
| XML | `application/xml; charset=utf-8` |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| WebP | `image/webp` |
| PDF | `application/pdf` |
| Nội dung nhị phân chưa có định dạng chuyên biệt | `application/octet-stream` |

Media type phải phản ánh nội dung thực tế sau khi ứng dụng tạo hoặc chuyển đổi representation. Ví dụ, nếu endpoint serialize object thành JSON thì response phải là JSON; nếu trả một trang lỗi HTML thì phải khai báo HTML. Không dùng một Content-Type chung cho mọi route chỉ vì chúng được phục vụ bởi cùng controller hoặc framework.

Với các định dạng văn bản, khai báo charset nhất quán, thường là UTF-8. JSON được chuẩn hóa để trao đổi bằng UTF-8; ứng dụng nên phát JSON UTF-8 và khai báo `application/json`. Tránh tạo body UTF-16 hoặc một encoding khác rồi kỳ vọng client đoán đúng.

Không nhầm `Content-Type` của response với `Content-Type` của request. Request header mô tả representation client gửi lên; response header mô tả representation server trả về. Không sao chép trực tiếp MIME type do client gửi trong upload thành Content-Type của response.

## 2. MIME sniffing và MIME confusion

MIME sniffing là việc browser hoặc thành phần nhận diện nội dung dựa trên bytes hoặc dấu hiệu trong body khi media type thiếu, không rõ hoặc không phù hợp. Hành vi cụ thể phụ thuộc loại tài nguyên, vị trí sử dụng, browser và các header liên quan.

Rủi ro xuất hiện khi server định phục vụ dữ liệu như văn bản hoặc tệp tải xuống nhưng client diễn giải nó như một loại nội dung có khả năng hoạt động. Ví dụ, một tệp do người dùng tải lên có tên trông như ảnh nhưng nội dung thực tế là HTML hoặc SVG; nếu được phục vụ cùng origin ứng dụng với kiểu nội dung không phù hợp, browser có thể xử lý nó theo cách vượt ngoài dự kiến.

Các nguyên nhân thường gặp:

- Không đặt `Content-Type` hoặc để framework tự suy đoán từ phần mở rộng không đáng tin.
- Dùng `text/plain` hoặc một MIME type khác cho body thực tế là HTML/JavaScript.
- Tin phần mở rộng tệp do người dùng đặt tên.
- Dùng MIME type từ request upload để quyết định response.
- Phục vụ nội dung do người dùng tạo inline trong origin có cookie và quyền của ứng dụng.
- Proxy, CDN hoặc middleware thay đổi hay loại bỏ header khi chuyển tiếp response.

MIME sniffing không diễn ra giống nhau trong mọi trường hợp. Không nên dựa vào giả định rằng browser luôn sniff hoặc luôn tôn trọng một MIME type sai. Hãy khai báo chính xác, dùng `nosniff` và thiết kế cách phân phối tệp theo mức độ tin cậy.

## 3. X-Content-Type-Options: nosniff làm gì?

Header response:

~~~http
X-Content-Type-Options: nosniff
~~~

Giá trị được dùng là `nosniff`. Header này yêu cầu browser không thực hiện MIME sniffing trong các trường hợp được định nghĩa cho việc tải script và stylesheet. Khi response được dùng làm script hoặc stylesheet nhưng media type không phù hợp, browser có thể chặn tài nguyên thay vì đoán và thực thi/áp dụng nó.

Ví dụ:

- Một script được yêu cầu như script nhưng server trả `text/plain`; với `nosniff`, browser thực hiện strict MIME checking và chặn việc dùng response đó như JavaScript.
- Một stylesheet được yêu cầu như stylesheet nhưng server trả media type không phải `text/css`; browser có thể chặn stylesheet.
- Nếu response khai báo đúng `text/javascript` hoặc `text/css` tương ứng với nội dung, tài nguyên có thể được xử lý bình thường.

`nosniff` không có nghĩa:

- Browser sẽ từ chối mọi nội dung có MIME type sai trong mọi loại navigation hoặc download.
- Một file HTML độc hại trở nên vô hại chỉ vì header được thêm vào.
- Nội dung JSON được serialize đúng hoặc không chứa dữ liệu nhạy cảm.
- MIME type do client khai báo được xác thực.
- Nội dung SVG, HTML hoặc tệp tải lên được làm sạch.

Do đó, bật `nosniff` cho response phù hợp trên toàn ứng dụng là một baseline tốt, nhưng vẫn phải đặt Content-Type chính xác và xử lý tệp không tin cậy theo chính sách riêng.

## 4. Đặt header tại server hoặc middleware

Nên cấu hình `X-Content-Type-Options: nosniff` ở một lớp response chung để giảm nguy cơ route mới bị bỏ sót. Đồng thời, từng endpoint vẫn phải khai báo Content-Type đúng với body của nó.

Ví dụ Node.js/Express:

~~~js
app.use((req, res, next) => {
  res.setHeader("X-Content-Type-Options", "nosniff");
  next();
});

app.get("/api/profile", (req, res) => {
  res
    .status(200)
    .type("application/json")
    .send(JSON.stringify({
      displayName: "Example User"
    }));
});

app.get("/help", (req, res) => {
  res
    .status(200)
    .type("text/html")
    .send("<!doctype html><html><body><h1>Help</h1></body></html>");
});
~~~

Ví dụ minh họa cách đặt header chung và media type riêng cho từng response. Trong ứng dụng thực tế, ưu tiên JSON response helper của framework thay vì tự nối chuỗi; dùng template engine cho HTML và giữ auto-escaping bật. Nếu middleware chạy sau route hoặc một middleware khác ghi đè header, chính sách có thể không được áp dụng như dự kiến.

Ví dụ với ASP.NET Core có thể đặt header trong middleware:

~~~csharp
app.Use(async (context, next) =>
{
    context.Response.Headers["X-Content-Type-Options"] = "nosniff";
    await next();
});
~~~

Vị trí middleware và các response được tạo trước/sau nó cần được kiểm tra theo pipeline thực tế. Với reverse proxy, API gateway hoặc CDN, xác minh header cuối cùng mà browser nhận được, không chỉ cấu hình trong ứng dụng.

## 5. Content-Type phải khớp với body và mục đích endpoint

Mỗi endpoint nên có một response contract rõ:

| Endpoint / mục đích | Body | Content-Type |
|---|---|---|
| Trang giao diện | HTML render từ template | `text/html; charset=utf-8` |
| API thành công | JSON serialize từ DTO | `application/json` |
| API lỗi | JSON error object nếu API contract dùng JSON | `application/json` |
| Trang lỗi cho browser navigation | HTML error page | `text/html; charset=utf-8` |
| Tải file không tin cậy | Bytes của file | Thường là `application/octet-stream` kèm chính sách download |
| Tải ảnh đã xác minh/biến đổi | Bytes ảnh đúng định dạng | Media type ảnh tương ứng |
| Tải CSS ứng dụng | CSS | `text/css; charset=utf-8` |
| Tải JavaScript ứng dụng | JavaScript | `text/javascript; charset=utf-8` |

Không trả HTML error page với `Content-Type: application/json`, hoặc JSON body dưới `text/html`, chỉ vì một middleware dùng chung. Với API, cả response thành công và lỗi cần tuân theo cùng hợp đồng định dạng. Với request content negotiation, server chọn representation dựa trên loại nội dung mà endpoint thực sự hỗ trợ; nếu có nhiều representation, quản lý cache và `Vary: Accept` phù hợp.

Các response không có body như `204 No Content` không cần một Content-Type mô tả representation rỗng. Với redirect, kiểm tra status và Location; không biến nội dung do người dùng kiểm soát thành một trang HTML ngoài dự kiến.

## 6. Charset và encoding của nội dung văn bản

Media type và charset phải thống nhất với bytes được gửi. Với HTML, khai báo UTF-8 ở header và trong tài liệu theo chuẩn của ứng dụng:

~~~http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
~~~

Với JSON:

~~~http
Content-Type: application/json
X-Content-Type-Options: nosniff
~~~

Ứng dụng nên serialize JSON thành UTF-8. Không cần dựa vào một charset do client đoán hoặc tự thêm BOM không nhất quán. Nếu server chuyển đổi nội dung sang một charset khác, header phải mô tả đúng bytes đầu ra và toàn bộ pipeline cần xử lý nhất quán.

Không dùng charset để sửa một response có body sai định dạng. Ví dụ, gắn `charset=utf-8` vào HTML không làm JSON body trở thành HTML an toàn. Content-Type xác định loại representation; charset chỉ mô tả cách mã hóa ký tự của representation văn bản.

## 7. Xử lý tệp tải lên và tải xuống

Tệp do người dùng tải lên là nguồn dữ liệu không tin cậy. Phần mở rộng, tên file và MIME type do client khai báo đều có thể sai hoặc bị cố tình chọn để đánh lừa hệ thống. Cần xác định nội dung thực tế bằng quy trình kiểm tra phù hợp với định dạng, không chỉ dựa vào một header.

Khi nhận upload:

1. Giới hạn kích thước, số lượng, thời gian và quota.
2. Kiểm tra phần mở rộng theo allowlist nghiệp vụ.
3. Kiểm tra chữ ký/định dạng thực tế bằng parser hoặc decoder phù hợp; không coi magic bytes là bằng chứng đầy đủ.
4. Giải mã và re-encode ảnh nếu chức năng chỉ cần ảnh raster.
5. Với SVG, HTML, XML hoặc tài liệu có nội dung chủ động, dùng sanitizer chuyên dụng hoặc từ chối nếu không cần hỗ trợ.
6. Lưu file ngoài web root hoặc trong object storage riêng, dùng tên lưu trữ do server tạo.
7. Ghi metadata đã kiểm tra và không tin MIME type request như một quyết định bảo mật.

Khi phục vụ tệp không tin cậy:

- Nếu người dùng chỉ cần tải về, ưu tiên `Content-Disposition: attachment` và `Content-Type: application/octet-stream`.
- Thêm `X-Content-Type-Options: nosniff` cho response.
- Không phục vụ HTML hoặc SVG không tin cậy inline trong origin chính của ứng dụng.
- Nếu cần xem trước, cân nhắc chuyển đổi sang định dạng an toàn hơn hoặc dùng origin riêng không mang cookie/quyền của ứng dụng.
- Tạo `Content-Disposition` filename an toàn; loại bỏ CR/LF và ký tự điều khiển, đồng thời dùng API framework để encode header đúng cách.

`Content-Disposition: attachment` là một chỉ dẫn tải xuống, không phải bộ lọc nội dung. Nếu ứng dụng cần hiển thị ảnh inline, chỉ làm sau khi xác minh và/hoặc giải mã, chuyển đổi nội dung sang định dạng raster được phép. Với nội dung active như SVG hoặc HTML, cân nhắc cô lập origin và chính sách sandbox.

## 8. SVG và các định dạng có thể chứa nội dung chủ động

SVG là định dạng vector dựa trên XML và có thể chứa cấu trúc, liên kết hoặc tính năng có hành vi tùy môi trường. Không coi mọi file có phần mở rộng `.svg` là ảnh tĩnh vô hại. Nếu SVG không cần thiết, từ chối upload. Nếu cần, dùng parser/sanitizer chuyên dụng, giới hạn element/attribute/protocol, loại bỏ hành vi không được phép và kiểm thử browser.

HTML, XML, PDF và một số định dạng tài liệu cũng có thể chứa nội dung tham chiếu hoặc hoạt động tùy viewer. Chọn Content-Type theo bytes thực tế, nhưng đánh giá riêng khả năng chủ động của định dạng. Đối với nội dung người dùng tạo, ưu tiên download hoặc phục vụ từ origin cô lập thay vì inline trên origin ứng dụng.

Không dùng `text/plain` như một cách duy nhất để “vô hiệu hóa” nội dung tùy ý. Header có thể ảnh hưởng cách browser xử lý nhưng không thay thế download policy, origin isolation hoặc kiểm tra nội dung.

## 9. Không lấy Content-Type response trực tiếp từ dữ liệu client

Các nguồn sau không đủ tin cậy để quyết định Content-Type response:

- Request `Content-Type` của upload.
- Phần mở rộng do người dùng đặt trong filename.
- Một trường `mimeType` trong JSON hoặc metadata do client gửi.
- Tên file lấy từ database nhưng chưa được xác minh.
- Kết quả sniff một phần nội dung mà không dùng parser/decoder phù hợp.

Thay vào đó, ứng dụng nên ánh xạ định dạng đã được xác minh sang media type cố định. Ví dụ, sau khi decoder xác nhận nội dung là PNG và ứng dụng đã tạo lại ảnh PNG, response mới có thể khai báo `image/png`. Nếu không thể xác định định dạng an toàn, dùng `application/octet-stream` cho download hoặc từ chối.

Không phản chiếu một giá trị MIME tùy ý vào header response. Header là một phần của giao thức HTTP; dữ liệu không được kiểm soát có thể gây sai định dạng header hoặc header injection nếu framework không xử lý đúng. Dùng API header của framework, kiểm tra giá trị theo allowlist và không nối chuỗi header thủ công.

## 10. Các header liên quan và phạm vi của chúng

`X-Content-Type-Options: nosniff` nên phối hợp với các kiểm soát khác:

| Header / cơ chế | Vai trò | Giới hạn |
|---|---|---|
| `Content-Type` | Mô tả media type và charset của response | Chỉ đúng khi khớp representation thực tế |
| `X-Content-Type-Options: nosniff` | Hạn chế MIME sniffing trong các ngữ cảnh browser được quy định, đặc biệt script/style | Không làm sạch nội dung hoặc chặn mọi navigation |
| `Content-Disposition: attachment` | Gợi ý browser tải file thay vì hiển thị inline | Không xác minh nội dung và không thay thế origin isolation |
| Content Security Policy | Hạn chế nguồn và cách script/style được phép tải hoặc chạy | Không sửa Content-Type sai và không thay output encoding |
| `frame-ancestors` trong CSP | Kiểm soát trang có thể được nhúng bởi origin nào | Không thay thế xác thực message hoặc kiểm tra nội dung |

Chọn header theo chức năng của response. Không thêm header tùy tiện rồi giả định hệ thống đã an toàn. Kiểm tra tính tương thích của CSP, download flow, iframe và API theo yêu cầu sản phẩm.

## 11. Kiểm thử header trên response thực tế

Kiểm thử phải quan sát response cuối cùng sau middleware, reverse proxy, gateway và CDN. Kiểm tra cả status code, header và bytes/body; không chỉ xem cấu hình trong source code.

Ma trận kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| HTML page | `Content-Type: text/html; charset=utf-8`; có `nosniff` |
| JSON API success | `Content-Type: application/json`; body parse được |
| JSON API error | Vẫn trả JSON theo contract; không trả nhầm HTML error page |
| CSS asset | `Content-Type: text/css`; browser tải stylesheet bình thường với `nosniff` |
| JavaScript asset | Media type JavaScript đúng; browser không phải đoán MIME |
| Script response có MIME sai | Browser chặn theo strict MIME checking khi áp dụng `nosniff` |
| Stylesheet response có MIME sai | Browser chặn stylesheet theo strict MIME checking |
| Upload có phần mở rộng và MIME giả | Không tin metadata client; kiểm tra định dạng thực tế |
| Tệp không tin cậy được tải về | Attachment policy và `application/octet-stream` được áp dụng khi phù hợp |
| SVG/HTML do người dùng tạo | Không inline trong origin chính nếu chưa được xử lý và cho phép |
| Error/redirect/edge response | Header và Content-Type không bị middleware/proxy bỏ sót hoặc ghi đè sai |
| Charset | Bytes UTF-8 khớp với khai báo và nội dung hiển thị đúng |

Có thể dùng browser DevTools Network hoặc HTTP integration test để xác nhận header response. Với test browser, xác nhận tài nguyên script/style sai MIME bị chặn và tài nguyên hợp lệ vẫn hoạt động. Với upload, dùng fixture an toàn có metadata giả để chứng minh ứng dụng không tin request header hoặc phần mở rộng. Không dùng file độc hại thật trong kiểm thử.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao không đủ | Cách xử lý |
|---|---|---|
| Thêm `nosniff` nhưng Content-Type vẫn sai | Header không sửa representation hoặc media type | Đặt Content-Type chính xác theo body |
| Cho rằng `nosniff` chặn mọi MIME sniffing ở mọi loại navigation | Phạm vi strict checking phụ thuộc context browser | Kết hợp download policy, origin isolation và kiểm tra nội dung |
| Lấy MIME type từ upload request | Client kiểm soát header và có thể khai báo sai | Xác minh nội dung và ánh xạ media type phía server |
| Dựa vào phần mở rộng filename | Tên file không chứng minh định dạng | Dùng parser/decoder và allowlist |
| Phục vụ SVG/HTML upload inline cùng origin | Nội dung active có thể chạy trong origin ứng dụng | Attachment, rasterize hoặc origin riêng |
| Dùng một Content-Type cho cả API và trang HTML | Client diễn giải response sai và có thể mở ra MIME confusion | Response contract riêng cho từng endpoint |
| Chỉ cấu hình ở ứng dụng mà không kiểm tra proxy/CDN | Header có thể bị loại bỏ hoặc ghi đè | Test response cuối cùng từ edge tới browser |
| Coi `Content-Disposition: attachment` là sanitizer | Header không làm sạch bytes của file | Kiểm tra, chuyển đổi và cô lập nội dung |

## 13. Checklist review

- [ ] Mỗi endpoint khai báo Content-Type đúng với representation thực tế.
- [ ] Charset của nội dung văn bản khớp với bytes được gửi; ưu tiên UTF-8.
- [ ] JSON API success và error tuân thủ cùng response contract.
- [ ] JavaScript và CSS asset có media type phù hợp để strict MIME checking hoạt động.
- [ ] `X-Content-Type-Options: nosniff` được áp dụng nhất quán cho response phù hợp.
- [ ] Không dùng MIME type, filename extension hoặc metadata do client gửi làm quyết định bảo mật.
- [ ] Upload được giới hạn và kiểm tra bằng parser/decoder phù hợp.
- [ ] Tệp không tin cậy được download hoặc phục vụ từ origin cô lập theo chính sách.
- [ ] SVG/HTML/XML và định dạng có nội dung chủ động được đánh giá riêng.
- [ ] Content-Disposition filename được tạo an toàn qua API framework.
- [ ] Reverse proxy, gateway và CDN giữ nguyên các header cần thiết.
- [ ] Có integration/browser test cho header, MIME mismatch, upload và error response.

## Kết luận

`Content-Type` phải mô tả chính xác representation mà server thực sự trả về; `X-Content-Type-Options: nosniff` giúp browser áp dụng kiểm tra MIME nghiêm ngặt trong các ngữ cảnh quan trọng như script và stylesheet. Hai kiểm soát này giảm nguy cơ MIME confusion nhưng không thay thế validation, output encoding, sanitizer hoặc chính sách phân phối tệp. Hãy khai báo media type theo nội dung đã xác minh, dùng UTF-8 nhất quán, không tin MIME metadata từ client, phục vụ tệp không tin cậy bằng download policy hoặc origin cô lập và kiểm thử response cuối cùng sau mọi middleware/proxy.
