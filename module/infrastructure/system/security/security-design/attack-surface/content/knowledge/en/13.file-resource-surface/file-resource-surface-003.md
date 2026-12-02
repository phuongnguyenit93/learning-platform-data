# File preview

File preview là chức năng cho phép người dùng xem nội dung tệp ngay trong ứng dụng hoặc trình duyệt mà không cần tải tệp về và mở bằng ứng dụng riêng. Hệ thống thường nhận tệp, lưu trữ, nhận dạng định dạng, phân tích hoặc chuyển đổi nội dung, tạo thumbnail hay bản xem trước, rồi cung cấp kết quả cho người dùng. Các định dạng phổ biến gồm ảnh, PDF, văn bản, tài liệu Office, SVG, video, audio và archive.

Trong quản lý file và resource attack surface, preview là một pipeline xử lý dữ liệu không tin cậy. Tệp có thể chứa nội dung chủ động, tham chiếu tài nguyên bên ngoài, cấu trúc phức tạp, metadata nhạy cảm hoặc dữ liệu được thiết kế để khai thác parser/converter. Một file preview an toàn cần bảo vệ cả lúc nhận tệp, xử lý ở server, lưu kết quả, phân quyền truy cập và hiển thị trên browser. Chỉ kiểm tra phần mở rộng hoặc quét malware không đủ để bảo đảm pipeline an toàn.

Mục tiêu là kiểm kê mọi điểm nhận và xem trước tệp, nhận dạng định dạng thực tế, giới hạn tài nguyên, cô lập parser/converter, kiểm soát truy cập đến tệp gốc và bản preview, cách ly nội dung chủ động, ngăn truy cập mạng ngoài ý muốn và theo dõi vòng đời của file. Inventory cần liên kết endpoint, loại file, parser/version, worker, storage, quyền truy cập, chính sách browser, owner và bằng chứng kiểm thử.

## 1. File preview là gì?

File preview là cách tạo hoặc phân phối một biểu diễn có thể xem được của tệp. Preview có thể là chính file gốc được trình duyệt hiển thị, thumbnail ảnh, trang PDF, ảnh raster hóa từ tài liệu, đoạn văn bản trích xuất hoặc một bản chuyển đổi sang định dạng khác.

Một luồng preview điển hình:

1. Người dùng hoặc hệ thống tích hợp gửi tệp.
2. API kiểm tra quyền, kích thước và giới hạn upload.
3. Hệ thống lưu file gốc vào vùng lưu trữ phù hợp.
4. Bộ nhận dạng xác định định dạng và loại nội dung thực tế.
5. Worker phân tích, quét, trích xuất metadata hoặc chuyển đổi tệp.
6. Hệ thống tạo thumbnail hoặc preview artifact.
7. Artifact được lưu và liên kết với file gốc, owner, tenant và policy.
8. Người dùng yêu cầu xem trước; server kiểm tra quyền rồi trả nội dung với header và origin phù hợp.

Không phải preview nào cũng cần chuyển đổi. Ảnh JPEG có thể được phục vụ trực tiếp nếu đã được xác minh và chính sách cho phép; PDF có thể được hiển thị bằng browser viewer; tài liệu Office có thể cần chuyển thành PDF hoặc ảnh. Mỗi cách có rủi ro khác nhau và cần được ghi nhận riêng.

## 2. File preview nằm ở đâu trong attack surface?

Preview có thể được kích hoạt từ nhiều giao diện và dịch vụ:

| Điểm | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Upload endpoint | Avatar, hợp đồng, hóa đơn, tài liệu hỗ trợ | File giả định dạng, payload lớn, upload trái quyền |
| Preview endpoint | Xem PDF, ảnh, tài liệu | Browser xử lý active content, thiếu authorization |
| Thumbnail worker | Tạo ảnh thu nhỏ | Parser vulnerability, decompression/resource exhaustion |
| Document converter | Office-to-PDF, HTML-to-PDF | Macro/content handling, SSRF, command execution |
| OCR/text extractor | Trích văn bản và metadata | Parser lỗi, dữ liệu nhạy cảm, tài nguyên quá tải |
| Archive viewer | Xem danh sách ZIP hoặc nội dung bên trong | Path traversal, archive bomb, nested archive |
| Video/audio preview | Tạo poster, waveform, transcode | Codec/parser vulnerability, CPU/GPU exhaustion |
| Browser-side viewer | PDF.js hoặc viewer tùy chỉnh | DOM XSS, script/content isolation, worker integrity |
| Share link | Liên kết xem file cho người khác | Token leakage, quyền chia sẻ quá rộng, cache |
| Admin/support console | Nhân viên xem file người dùng gửi | Stored active content trong ngữ cảnh đặc quyền |
| Import pipeline | Tệp đính kèm được đưa vào workflow | Worker hoặc downstream service chưa được bảo vệ |

Một file có thể đi qua nhiều preview engine. Ví dụ, người dùng upload DOCX; worker giải nén ZIP; parser đọc XML; converter tạo PDF; thumbnail service raster hóa từng trang; browser viewer hiển thị PDF. Mỗi bước có dependency, quyền và giới hạn riêng.

## 3. Mô hình đe dọa và ranh giới tin cậy

File do người dùng hoặc đối tác gửi cần được xem là không tin cậy, kể cả khi extension hợp lệ, đến từ tài khoản đã đăng nhập hoặc đã được lưu trong database. Tệp có thể được tạo bởi phần mềm lỗi thời, bị sửa đổi, chứa dữ liệu nhúng hoặc cố tình khai thác parser.

Các ranh giới quan trọng:

- **Client đến upload service:** client kiểm soát byte, tên file, MIME type khai báo và metadata.
- **Upload service đến storage:** cần ngăn ghi đè, path manipulation và truy cập chéo tenant.
- **Storage đến worker:** worker nhận dữ liệu không tin cậy, cần quyền tối thiểu và cách ly.
- **Parser đến filesystem/network:** parser có thể đọc hoặc ghi tài nguyên nếu quyền tiến trình cho phép.
- **Converter đến downstream service:** nội dung có thể tạo request, gọi helper hoặc kích hoạt xử lý khác.
- **Preview service đến browser:** browser có thể diễn giải HTML, SVG, PDF, media hoặc script-capable content.
- **Preview cache/CDN đến người dùng:** cache có thể làm lộ file nếu key hoặc policy không phân biệt người dùng/tenant.

```mermaid
flowchart TD
    U[User / Partner] --> A[Upload API]
    A --> V[AuthZ, size and type checks]
    V --> O[(Quarantine / Original Storage)]
    O --> Q[Queue]
    Q --> W[Isolated Preview Worker]
    W --> P[Parser / Converter / Scanner]
    P --> R[(Preview Artifact Storage)]
    R --> S[Preview API]
    S --> Z[Object-level authorization]
    Z --> B[Browser / Isolated Viewer]
    P -.-> N[Restricted network and filesystem]
```

Không chạy parser hoặc converter trong tiến trình web có quyền rộng chỉ vì việc preview cần phản hồi nhanh. Có thể dùng queue và worker riêng để giới hạn CPU, memory, filesystem, network và thời gian xử lý.

## 4. Nhận dạng định dạng tệp

Không nên tin riêng phần mở rộng, tên file hoặc MIME type do client gửi. Các giá trị này có thể bị giả mạo hoặc không khớp nội dung thực tế.

Nên kết hợp:

- Extension do người dùng cung cấp để hỗ trợ hiển thị, không dùng làm bằng chứng tin cậy.
- MIME type khai báo trong request như một tín hiệu ban đầu.
- File signature/magic bytes để nhận dạng định dạng phổ biến.
- Parser/decoder phù hợp để xác minh cấu trúc và khả năng đọc.
- Policy ứng dụng xác định định dạng nào được phép preview.

File signature cũng không phải bằng chứng tuyệt đối. Một file có thể là polyglot, chứa nhiều định dạng hợp lệ hoặc có cấu trúc phức tạp khiến các công cụ nhận dạng khác nhau. Một số định dạng như TXT không có magic bytes đặc trưng; SVG và XML có thể bắt đầu bằng nhiều kiểu encoding; Office thường là ZIP container chứa nhiều file thành phần.

Quy tắc nên áp dụng:

- Dùng allowlist định dạng theo chức năng cần thiết.
- Từ chối hoặc cách ly định dạng không xác định.
- So sánh extension, MIME và nội dung thực tế; ghi nhận mismatch.
- Không đổi tên file để biến định dạng nguy hiểm thành định dạng an toàn.
- Chọn parser theo định dạng đã xác minh, không theo tên file đơn thuần.
- Giới hạn số lần thử parser khác nhau để tránh parser confusion.
- Xác định rõ xử lý file polyglot, archive và định dạng có nội dung nhúng.

## 5. Tên file, đường dẫn và lưu trữ

Tên file do client cung cấp là dữ liệu không tin cậy. Tên có thể chứa ký tự điều khiển, dấu phân cách đường dẫn, tên trùng, Unicode gây nhầm lẫn hoặc chuỗi quá dài.

Nguyên tắc lưu trữ:

- Tạo object key hoặc storage ID ngẫu nhiên ở server; không dùng tên file làm đường dẫn vật lý.
- Lưu tên gốc riêng như metadata đã chuẩn hóa và encode khi hiển thị.
- Không ghép trực tiếp tên file vào filesystem path.
- Chuẩn hóa Unicode và xử lý ký tự điều khiển theo policy.
- Không cho phép upload ghi đè file của người khác hoặc object đã tồn tại.
- Phân tách original, quarantine, working directory và preview artifact.
- Dùng quyền filesystem tối thiểu; thư mục làm việc không được thực thi nội dung tải lên.
- Thiết lập retention và dọn file tạm theo vòng đời.
- Mã hóa storage khi cần và kiểm soát quyền truy cập theo tenant/object.

Không trả đường dẫn vật lý hoặc bucket key nội bộ trong response. API nên dùng opaque file ID và kiểm tra quyền trên từng yêu cầu.

## 6. Upload limit và kiểm soát tài nguyên

Giới hạn kích thước upload là lớp đầu tiên, nhưng preview có thể tiêu thụ tài nguyên lớn hơn nhiều so với file gốc. Một ảnh độ phân giải cực lớn, PDF có hàng nghìn trang, video dài hoặc archive có tỷ lệ nén cao có thể tạo tải lớn.

Các giới hạn cần xác định:

- Kích thước request và file gốc tối đa.
- Số lượng file trong một request hoặc một batch.
- Kích thước sau giải nén và tổng số entry của archive.
- Số trang, frame, layer, track hoặc đối tượng nhúng.
- Chiều rộng, chiều cao và tổng pixel ảnh.
- Thời lượng video/audio, bitrate và độ phân giải.
- Thời gian parse, convert, OCR và scan.
- CPU, memory, disk, file descriptor và số process.
- Số tác vụ đồng thời trên mỗi user, tenant và worker pool.
- Kích thước preview artifact và tổng dung lượng lưu trữ.

Áp dụng giới hạn ở API, storage, queue và worker. Một worker cần có timeout, memory limit, disk quota và concurrency cap; không chỉ dựa vào timeout của HTTP request. Khi vượt giới hạn, hủy tác vụ an toàn, dọn file tạm và ghi nhận lý do.

## 7. Active content trong HTML và SVG

HTML và SVG có thể chứa nội dung chủ động hoặc tham chiếu tài nguyên. Nếu browser mở file tải lên trên cùng origin với ứng dụng, nội dung có thể tương tác với cookie, storage hoặc các quyền theo origin tùy cấu hình.

### HTML preview

Không phục vụ HTML không tin cậy như trang cùng origin của ứng dụng. Một trang HTML upload có thể chứa script, form, iframe, link, resource reference hoặc nội dung giả mạo giao diện. Nếu cần preview, hãy dùng môi trường cách ly riêng, không gửi cookie ứng dụng, áp dụng sandbox và CSP hạn chế. Nếu không có nhu cầu tương tác, chuyển thành ảnh/PDF an toàn hơn hoặc phục vụ dưới dạng attachment.

### SVG preview

SVG là XML nhưng có thể chứa script, event handler, external reference, embedded content và các tính năng khác tùy cách browser sử dụng. Tắt XXE trong server parser không tự làm SVG an toàn khi browser render.

Biện pháp:

- Xử lý SVG như nội dung active, không như ảnh raster thông thường.
- Nếu chỉ cần hình ảnh, rasterize trong worker cô lập và phục vụ bản raster.
- Nếu cần giữ SVG, dùng sanitizer chuyên dụng, allowlist phần tử/thuộc tính và loại bỏ script, event handler, foreign content hoặc external reference không cần thiết.
- Không chèn SVG không tin cậy inline vào DOM của ứng dụng.
- Phục vụ từ origin cách ly và không có cookie ứng dụng.
- Giới hạn kích thước, số node, độ sâu và thời gian xử lý.

### Browser isolation

Một iframe sandbox có thể giảm quyền của nội dung nhúng. Chỉ bật các quyền thật sự cần; tránh kết hợp các quyền làm nội dung không tin cậy có thể chạy script và giữ cùng origin với ứng dụng. Cấu hình chính xác cần dựa trên browser support và chức năng preview.

Ví dụ khung preview bị sandbox:

```html
<iframe
  title="File preview"
  src="https://preview-isolated.example.test/view/opaque-id"
  sandbox
  referrerpolicy="no-referrer">
</iframe>
```

Đây là minh họa nguyên tắc cách ly. Nếu preview cần JavaScript, hãy đánh giá riêng quyền cần cấp, dùng origin tách biệt và không chia sẻ credential với ứng dụng chính.

## 8. Content-Type, Content-Disposition và browser handling

Preview endpoint cần trả header phù hợp với định dạng đã xác minh. Không sao chép MIME type từ client vào response mà không kiểm tra.

Các header cần xem xét:

| Header | Vai trò | Lưu ý |
|---|---|---|
| Content-Type | Cho browser biết kiểu nội dung | Chọn từ kết quả nhận dạng server-side |
| Content-Disposition | Chọn inline hoặc attachment và tên tải xuống | Chỉ dùng inline cho loại file đã được phê duyệt |
| X-Content-Type-Options | Ngăn một số hành vi MIME sniffing | Dùng nosniff cho response phù hợp |
| Content-Security-Policy | Giới hạn khả năng của document | Cấu hình theo loại preview và origin |
| Cache-Control | Kiểm soát lưu cache | Tránh public cache nội dung riêng tư |
| Referrer-Policy | Giới hạn referrer được gửi đi | Tránh rò rỉ URL có token hoặc định danh |
| Cross-Origin-Resource-Policy | Giới hạn cách tài nguyên được tải cross-origin | Chọn policy phù hợp viewer và kiến trúc |

```http
Content-Type: application/pdf
Content-Disposition: inline; filename="preview.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
Referrer-Policy: no-referrer
```

Header ví dụ cần được điều chỉnh theo loại file, viewer và yêu cầu cache. Không dùng một bộ header cố định cho mọi định dạng. Với nội dung active hoặc không được tin cậy, cân nhắc attachment hoặc origin cách ly thay vì inline trên ứng dụng chính.

## 9. PDF preview

PDF thường được xem là tài liệu tĩnh nhưng có thể chứa link, form, embedded file, metadata, object stream và một số tính năng chủ động tùy phiên bản, reader và policy. Parser PDF cũng là phần mềm xử lý định dạng phức tạp, có thể có lỗ hổng.

Rà soát:

- PDF có được phục vụ trực tiếp hay chuyển thành ảnh/PDF chuẩn hóa?
- Browser viewer hoặc server-side converter dùng phiên bản nào?
- Có xử lý JavaScript, launch action, embedded file, external link hoặc form không?
- Có tải tài nguyên ngoài khi render không?
- Có giới hạn trang, kích thước, object, thời gian và memory không?
- Metadata có thể chứa tên người tạo, đường dẫn, email hoặc thông tin nội bộ không?
- Preview có làm lộ nội dung ẩn, layer, comment hoặc attachment không?
- Link trong PDF có được mở theo policy và cảnh báo phù hợp không?

Với nhu cầu chỉ xem nội dung, rasterize từng trang hoặc tạo bản PDF đã làm sạch trong môi trường cô lập có thể giảm một số rủi ro, nhưng cũng có thể làm mất accessibility, text search, form hoặc tính năng nghiệp vụ. Cần cân bằng yêu cầu sản phẩm với mô hình đe dọa và giữ file gốc trong vùng lưu trữ có kiểm soát.

## 10. Office documents và định dạng dựa trên ZIP/XML

DOCX, XLSX và PPTX thường là các container ZIP chứa nhiều thành phần XML, media, relationship và metadata. Một converter có thể giải nén và phân tích nhiều file con trước khi tạo preview.

Rủi ro cần xem xét:

- Archive entry path và tên file có thể gây path traversal khi giải nén.
- Archive bomb có thể mở rộng thành dung lượng rất lớn.
- Tài liệu có thể chứa macro hoặc embedded object tùy định dạng.
- External relationship có thể tham chiếu tài nguyên bên ngoài.
- Parser XML, image, font và media bên trong có thể có lỗ hổng riêng.
- Converter có thể tải tài nguyên hoặc gọi helper với quyền rộng.
- Nội dung ẩn, comment, tracked changes hoặc metadata có thể xuất hiện trong preview.

Không thực thi macro để tạo preview. Tắt hoặc loại bỏ active content theo policy; không cho converter truy cập mạng ngoài ý muốn; giới hạn archive entries, tổng kích thước sau giải nén và nested archives. Dùng converter được duy trì, chạy trong sandbox và xóa working directory sau khi hoàn tất.

## 11. Ảnh, metadata và định dạng media

Ảnh không phải lúc nào cũng vô hại. Parser ảnh xử lý header, profile màu, metadata, frame, thumbnail và cấu trúc nén. File có thể gây lỗi parser, tiêu thụ bộ nhớ lớn hoặc chứa metadata nhạy cảm.

Rà soát:

- Decoder/library và version được sử dụng.
- Giới hạn pixel, chiều rộng, chiều cao, frame và số layer.
- Metadata EXIF/XMP/IPTC có được giữ hay loại bỏ.
- Ảnh động hoặc định dạng nhiều frame có được xử lý theo policy không.
- File được decode rồi encode lại hay phục vụ nguyên bản.
- Thumbnail có được tạo trong worker cô lập không?
- Có kiểm soát profile màu, embedded thumbnail và dữ liệu bất thường không?

Metadata có thể tiết lộ GPS, thiết bị, tên tác giả hoặc phần mềm nội bộ. Nếu không cần cho sản phẩm, loại bỏ metadata khỏi bản preview hoặc bản chia sẻ. Việc re-encode ảnh có thể loại bỏ một số nội dung thừa nhưng không thay thế cập nhật decoder và giới hạn tài nguyên.

Video/audio cần giới hạn thời lượng, codec, resolution, bitrate, số stream và thời gian transcode. Media converter thường dùng nhiều thư viện native; chạy trong worker riêng với quyền tối thiểu.

## 12. Archive preview và giải nén an toàn

Archive viewer cho phép liệt kê hoặc xem nội dung bên trong ZIP, TAR và định dạng tương tự. Rủi ro không chỉ nằm ở file gốc mà còn ở tên entry, đường dẫn, symlink, nested archive và tổng dung lượng sau giải nén.

Các kiểm soát:

- Chuẩn hóa entry path và từ chối đường dẫn tuyệt đối, traversal segment hoặc path thoát khỏi thư mục đích.
- Không theo symlink ra ngoài working directory.
- Giới hạn số entry, độ sâu thư mục, kích thước từng entry và tổng kích thước sau giải nén.
- Giới hạn tỷ lệ nén, thời gian giải nén và số archive lồng nhau.
- Không ghi đè file đã tồn tại hoặc file của job khác.
- Dùng thư mục tạm riêng cho mỗi job với quyền tối thiểu.
- Không thực thi file sau khi giải nén.
- Xóa nội dung tạm kể cả khi job thất bại hoặc bị hủy.
- Kiểm tra nội dung file con theo policy trước khi cho preview.

Không chỉ kiểm tra chuỗi traversal; cần xử lý chuẩn hóa đường dẫn, separator khác nhau, encoding và symlink theo nền tảng. Nếu chỉ cần hiển thị danh sách, có thể đọc metadata archive mà không giải nén toàn bộ nội dung.

## 13. Remote URL preview và SSRF

Một số sản phẩm cho phép người dùng nhập URL để tạo preview trang web, ảnh hoặc tài liệu từ xa. Đây là một attack surface riêng vì server trở thành bên gửi request đến địa chỉ do người dùng chọn.

Rủi ro:

- Truy cập địa chỉ loopback, private network hoặc dịch vụ quản trị.
- Truy cập endpoint metadata của cloud nếu network policy cho phép.
- DNS rebinding hoặc redirect đến địa chỉ không được phép.
- Tải file quá lớn, phản hồi chậm hoặc nội dung vô hạn.
- Gửi credential của hệ thống hoặc cookie nội bộ đến host ngoài.
- Bị dùng làm proxy hoặc tạo lưu lượng đến dịch vụ khác.

Nếu có URL preview:

- Chỉ cho phép scheme cần thiết, thường là HTTPS; từ chối scheme không hỗ trợ.
- Phân giải DNS và kiểm tra mọi địa chỉ IP trước khi kết nối.
- Chặn loopback, private, link-local, multicast và dải địa chỉ đặc biệt theo policy.
- Kiểm tra lại đích sau redirect; giới hạn số redirect và không theo redirect đến vùng cấm.
- Bảo vệ chống DNS rebinding bằng cách ràng buộc kết quả DNS đã xác minh với kết nối thực tế.
- Không gửi cookie, Authorization header hoặc credential nội bộ.
- Giới hạn timeout, response size, content type và số request.
- Chạy fetcher trong network zone riêng với egress allowlist.
- Không dùng parser/converter có thể tự tải URL trong cùng môi trường có quyền rộng.

URL validation ở tầng ứng dụng không thay thế network egress policy. Nếu chức năng không thật sự cần tải từ URL tùy ý, dùng danh sách host được phê duyệt hoặc tắt chức năng này.

## 14. Parser và converter chạy trong sandbox

Parser, decoder, OCR và converter thường là dependency phức tạp, có thể chứa lỗi memory safety hoặc xử lý định dạng. Chạy chúng trong tiến trình web chính làm tăng hậu quả nếu có lỗi.

Thiết kế worker an toàn:

- Chạy dưới user không đặc quyền, không có quyền quản trị.
- Không mount source code, secret store hoặc thư mục dữ liệu nhạy cảm không cần thiết.
- Chỉ cấp quyền đọc file input và ghi vào thư mục output riêng.
- Dùng filesystem tạm, read-only root filesystem khi khả thi và disk quota.
- Hạn chế network egress; mặc định không cần truy cập Internet.
- Giới hạn CPU, memory, process, file descriptor và thời gian.
- Tách worker theo loại file hoặc parser có rủi ro khác nhau.
- Dùng container/VM hoặc sandbox phù hợp với threat model; cập nhật runtime và kernel.
- Giao tiếp với worker qua message có schema và kích thước giới hạn.
- Không cho phép converter nhận command hoặc path tùy ý từ người dùng.
- Xóa tài nguyên tạm và hủy process con khi job timeout.

Sandbox giảm tác động nếu parser bị khai thác nhưng không làm parser trở nên an toàn. Cần cập nhật dependency, cấu hình parser, kiểm tra output và theo dõi hành vi worker.

## 15. Malware scanning và Content Disarm and Reconstruction

Malware scanner có thể giúp phát hiện file độc hại đã biết hoặc mẫu đáng ngờ. Content Disarm and Reconstruction (CDR) tạo một bản tài liệu mới bằng cách giữ lại nội dung được phép và loại bỏ thành phần chủ động hoặc không cần thiết.

Các điểm cần hiểu:

- Scanner không phát hiện được mọi biến thể hoặc lỗ hổng parser.
- Kết quả clean không chứng minh file hoàn toàn an toàn.
- Scanner cũng là parser và cần được cập nhật, giới hạn tài nguyên, cô lập.
- CDR có thể làm mất macro, form, chữ ký, comment hoặc tính năng nghiệp vụ.
- File gốc và bản đã xử lý cần được phân biệt rõ.
- Người dùng cần biết preview được tạo từ bản gốc hay bản đã làm sạch.
- Kết quả scan, engine version, timestamp và policy cần được ghi nhận.
- File bị nghi ngờ nên ở trạng thái quarantine cho đến khi policy cho phép tiếp tục.

Không tự động chuyển file từ quarantine sang public storage chỉ vì scanner trả về clean. Quyết định cần kết hợp định dạng, nguồn, policy, kết quả parser và quyền truy cập.

## 16. Authorization cho file gốc và preview artifact

Preview artifact có thể chứa cùng dữ liệu nhạy cảm như file gốc. Không nên coi thumbnail hoặc bản chuyển đổi là dữ liệu công khai chỉ vì nó không phải file gốc.

Kiểm soát:

- Kiểm tra quyền ở mỗi lần tải file và mỗi lần xem preview.
- Kiểm tra quyền theo object, owner, tenant, project hoặc hồ sơ nghiệp vụ.
- Không dựa vào ID khó đoán làm biện pháp authorization.
- Áp dụng cùng hoặc policy rõ ràng cho original, thumbnail, extracted text và converted document.
- Kiểm tra quyền khi tạo share link và khi link được sử dụng.
- Token chia sẻ cần scope, thời hạn, khả năng revoke và không xuất hiện trong log/referrer.
- Xác định quyền của admin/support và ghi audit khi truy cập file nhạy cảm.
- Không để endpoint thumbnail hoặc static bucket bypass quyền của preview API.

Nếu file được chia sẻ cho đối tác, cần xác định thời hạn, phạm vi, quyền download/preview, khả năng forward link và quy trình thu hồi. Signed URL chỉ là cơ chế cấp quyền có thời hạn; cần giới hạn object, method và TTL phù hợp.

## 17. Cache, CDN và phân tách tenant

Preview artifact có thể được cache để giảm chi phí chuyển đổi. Nếu cache key hoặc quyền không được thiết kế đúng, một người dùng có thể xem file của tenant khác.

Rà soát:

- Cache key có gắn với file ID và phiên bản artifact không?
- Cache có phân biệt tenant hoặc quyền truy cập khi nội dung riêng tư không?
- Signed URL hết hạn có bị cache hoặc tái sử dụng vượt TTL không?
- CDN có cache response chứa cookie hoặc dữ liệu nhạy cảm không?
- Thumbnail URL có thể truy cập trực tiếp mà không qua authorization không?
- Khi file bị revoke hoặc xóa, preview cache có được invalidation không?
- Preview mới có thể bị nhầm với artifact cũ sau khi file thay đổi không?
- Cache có lưu response lỗi hoặc nội dung một phần không?

Với dữ liệu riêng tư, chọn private hoặc no-store theo yêu cầu. Nếu cần cache phân phối, dùng cơ chế token hóa hoặc authorization ở edge có scope rõ ràng và quy trình purge khi quyền thay đổi. Không dùng public cache cho file chỉ vì URL chứa ID ngẫu nhiên.

## 18. Preview endpoint và response policy

Preview API nên tách trách nhiệm giữa yêu cầu tạo preview và yêu cầu đọc artifact đã sẵn sàng. Cách này giúp tránh request browser đồng thời kích hoạt parser tốn tài nguyên.

Một mô hình:

- POST /files nhận file, kiểm tra quyền và tạo file record.
- POST /files/{id}/preview-jobs yêu cầu tạo preview nếu policy cho phép.
- GET /files/{id}/preview-status trả trạng thái xử lý.
- GET /files/{id}/preview trả artifact sau khi kiểm tra quyền.
- DELETE /files/{id} hoặc workflow retention xóa file và artifact theo policy.

Response cần:

- Chọn Content-Type từ định dạng artifact đã xác minh.
- Chọn inline hay attachment theo loại nội dung và trust level.
- Đặt X-Content-Type-Options: nosniff khi phù hợp.
- Dùng CSP hoặc sandbox cho document preview.
- Dùng cache policy phù hợp với mức riêng tư.
- Không lộ filesystem path, bucket key, worker error hoặc metadata nhạy cảm.
- Dùng filename đã chuẩn hóa và header encoding an toàn.
- Hạn chế response range/request count nếu file hoặc viewer cần hỗ trợ range.

Không để endpoint preview chấp nhận arbitrary file path hoặc arbitrary converter option từ client. API chỉ nên nhận opaque file ID và các lựa chọn preview đã được allowlist.

## 19. Storage, temporary file và cleanup

Preview pipeline thường tạo nhiều bản sao: original, extracted content, normalized file, thumbnail, OCR output và cache. Mỗi bản sao có thể làm tăng rủi ro rò rỉ dữ liệu.

Nguyên tắc:

- Phân tách bucket/container theo môi trường và mức tin cậy.
- Quarantine file mới trước khi xử lý hoặc chia sẻ theo policy.
- Dùng object key không dựa vào tên file người dùng.
- Bảo vệ storage bằng IAM policy tối thiểu và encryption phù hợp.
- Mỗi job có thư mục tạm riêng, không dùng chung path dễ đoán.
- Dọn file tạm khi thành công, thất bại, timeout hoặc hủy.
- Có lifecycle rule cho original, preview và extracted data.
- Khi xóa hoặc thu hồi file, xử lý cả thumbnail, OCR text, cache, replica và share link.
- Không ghi nội dung file vào log, crash dump hoặc telemetry không kiểm soát.
- Theo dõi dung lượng và phát hiện file mồ côi.

Nếu cần giữ file gốc theo yêu cầu pháp lý hoặc nghiệp vụ, hãy phân biệt retention của original và preview artifact. Bản preview có thể cần thời hạn ngắn hơn hoặc phải được xóa cùng file gốc.

## 20. Logging, audit và monitoring

Log cần cho biết ai tải lên, ai xem preview, worker nào xử lý và kết quả ra sao mà không lưu nội dung tệp hoặc secret.

Sự kiện nên ghi:

- Upload accepted/rejected, file ID, owner/tenant và detected type.
- Mismatch giữa extension, MIME và file signature.
- Scan started/completed/quarantined và engine/version.
- Preview job created, started, completed, failed hoặc timed out.
- Parser/converter name/version và resource usage.
- Preview accessed, denied, downloaded, shared hoặc revoked.
- URL fetch bị chặn, redirect bị từ chối hoặc egress policy violation.
- File/artifact deleted, expired hoặc cleanup failed.
- Thay đổi policy, allowlist và worker configuration.

Không ghi raw file bytes, token, signed URL đầy đủ, nội dung tài liệu hoặc dữ liệu cá nhân không cần thiết. Dùng file ID, job ID, correlation ID và metadata đã chuẩn hóa.

Các tín hiệu bất thường:

- Tỷ lệ file type mismatch tăng đột biến.
- Một user hoặc tenant tạo quá nhiều preview job.
- Worker thường xuyên timeout, crash hoặc dùng memory cao.
- Parser tạo outbound connection không mong muốn.
- Nhiều request preview bị từ chối hoặc enumeration file ID.
- Artifact được truy cập từ tenant không khớp.
- Cache hit cho nội dung đã revoke.
- Quarantine backlog hoặc cleanup failure tăng.

Kết hợp telemetry upload, worker, storage, preview API và network để điều tra đường đi của file.

## 21. Thiết kế inventory cho file preview

Inventory nên mô tả từng pipeline theo định dạng và thành phần xử lý. Một endpoint có thể hỗ trợ nhiều loại file nhưng dùng parser khác nhau; cần ghi chi tiết đủ để biết loại nào được xử lý theo policy nào.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Preview flow ID, application ID, endpoint ID | Liên kết với tài sản và điểm vào |
| Source | User, partner, internal service, URL fetch | Xác định trust level |
| File policy | Allowed types, max size, detection method | Kiểm soát đầu vào |
| Parser | Library, version, decoder, scanner | Xác định dependency |
| Conversion | Tool, version, options, output format | Theo dõi pipeline |
| Isolation | Worker identity, sandbox, filesystem, egress | Giới hạn tác động |
| Resource limits | CPU, memory, disk, timeout, pages/pixels | Chống resource exhaustion |
| Storage | Original, quarantine, temp, artifact locations | Quản lý dữ liệu |
| Browser policy | Content-Type, disposition, CSP, origin, sandbox | Bảo vệ người xem |
| Authorization | Owner, tenant, share policy, artifact access | Ngăn truy cập chéo |
| Cache | Cache key, TTL, invalidation | Tránh rò rỉ dữ liệu |
| Ownership | Business, application, platform owner | Giao trách nhiệm |
| Evidence | Test date, config source, observed_at | Truy vết và độ mới |
| Lifecycle | Active, deprecated, retired, exception | Quản lý thay đổi |

Ví dụ bản ghi:

```yaml
preview_flow_id: customer-document-preview
application: customer-portal
entry_point:
  upload: /api/v1/files
  preview: /api/v1/files/{fileId}/preview
allowed_types:
  - application/pdf
  - image/jpeg
  - image/png
detection:
  server_side_signature_check: true
  parser_validation: required
processing:
  worker: isolated-document-worker
  sandbox: enabled
  network_egress: denied
  filesystem_access: per_job_temp_only
limits:
  max_file_bytes: 20971520
  max_processing_seconds: 30
  max_pages: 100
storage:
  original: quarantine_then_private_object_store
  preview: private_artifact_store
browser:
  inline_types: [application/pdf, image/jpeg, image/png]
  nosniff: true
  cache_policy: private
authorization:
  object_and_tenant_check: required
owner: customer-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa và cần điều chỉnh theo yêu cầu sản phẩm. Không lưu file bytes, signed URL, credential hoặc dữ liệu cá nhân vào inventory.

## 22. Kiểm thử file preview có phạm vi

Kiểm thử cần giới hạn ứng dụng, endpoint, định dạng, parser, worker và môi trường. Dùng fixture được chuẩn bị cho kiểm thử, không sử dụng tài liệu thật của khách hàng hoặc file có thể gây tác động đến hệ thống ngoài phạm vi.

Kế hoạch nên ghi:

- Ứng dụng, tenant, upload/preview endpoint và worker trong phạm vi.
- Các định dạng được phép và loại trừ.
- Tài khoản, role và file fixture thử nghiệm.
- Giới hạn kích thước, số lượng file, thời gian và concurrency.
- Parser/converter version và sandbox configuration.
- Storage, cache, CDN và browser origin cần kiểm tra.
- Egress, filesystem và các tài sản không được truy cập.
- Người liên hệ, điều kiện dừng và cách dọn dữ liệu thử nghiệm.

Các bước xác minh:

1. Kiểm tra upload authorization, size limit và file type detection.
2. So sánh extension, MIME khai báo và signature thực tế bằng fixture an toàn.
3. Xác minh định dạng không được hỗ trợ bị từ chối hoặc cách ly.
4. Kiểm tra parser/converter chạy trong worker với quyền và giới hạn đúng.
5. Dùng fixture archive để kiểm tra path normalization và extraction limits.
6. Xác minh SVG/HTML active content không được phục vụ cùng origin ứng dụng.
7. Kiểm tra PDF/Office/media preview theo policy và phiên bản parser.
8. Xác minh worker không có egress hoặc filesystem access ngoài yêu cầu.
9. Kiểm tra quyền trên file gốc, thumbnail, extracted text và preview artifact.
10. Kiểm tra header, CSP, disposition, cache và referrer policy.
11. Xác minh revoke/delete làm mất quyền truy cập đến mọi artifact.
12. Đối chiếu log và cleanup sau job thành công, lỗi và timeout.

Không dùng archive bomb, file exploit, macro độc hại hoặc SSRF target thật ngoài lab được phê duyệt. Với kiểm tra URL fetch, dùng canary host và mạng mô phỏng do nhóm kiểm thử kiểm soát. Khi worker crash hoặc có outbound request bất thường, dừng phép thử và chuyển cho owner.

## 23. Khắc phục và ứng phó khi phát hiện rủi ro

Khi phát hiện file preview có thể thực thi nội dung, truy cập tài nguyên ngoài ý muốn hoặc làm lộ file, cần xác định phạm vi từ upload đến browser.

Quy trình xử lý:

1. Xác định file ID, owner/tenant, endpoint, parser/converter và thời điểm xử lý.
2. Cách ly file hoặc tắt preview cho loại định dạng bị ảnh hưởng theo quy trình.
3. Bảo toàn metadata và log cần thiết; không sao chép payload nhạy cảm ra nơi không kiểm soát.
4. Xác định worker có thể truy cập filesystem, network, secret hoặc service nào.
5. Kiểm tra outbound connection, process, file access, storage và preview access bất thường.
6. Thu hồi share link hoặc artifact nếu có nguy cơ truy cập trái phép.
7. Cập nhật parser/converter hoặc áp dụng cấu hình hạn chế; triển khai sandbox và resource limits.
8. Xử lý preview artifact và cache đã tạo từ file bị ảnh hưởng.
9. Đánh giá dữ liệu có thể bị đọc, gửi đi hoặc lộ qua browser.
10. Kiểm thử lại và cập nhật inventory, owner, exception và bằng chứng.

Nếu parser dùng chung cho nhiều ứng dụng, cần xác định mọi luồng có thể bị ảnh hưởng. Không chỉ vá một endpoint trong khi worker hoặc converter dùng chung vẫn còn cấu hình yếu.

## 24. Tích hợp kiểm soát vào SDLC và vận hành

File preview phụ thuộc nhiều thư viện native, codec, parser và converter. Quản lý an toàn cần bao gồm dependency, cấu hình worker và quy trình triển khai.

Các biện pháp:

- Duy trì inventory parser, image library, PDF renderer, Office converter, OCR và media codec.
- Theo dõi advisory, bản vá và vòng đời hỗ trợ của dependency.
- Dùng allowlist định dạng theo chức năng, không mở tất cả loại file mặc định.
- Review thay đổi file type, preview mode, converter option và worker permission.
- Đưa size/depth/time limits vào cấu hình được version hóa.
- Kiểm tra sandbox, egress và filesystem policy trong deployment pipeline.
- Dùng fixture regression cho file signature mismatch, archive, SVG, PDF và Office.
- Tách preview worker khỏi request-serving process.
- Kiểm soát quyền CMS/share link và object-level authorization.
- Đưa cache invalidation và artifact cleanup vào lifecycle workflow.
- Ghi nhận parser/converter version cùng build hoặc image version đã triển khai.

Không chỉ dựa vào dependency scanner; một thư viện có thể không có CVE nhưng vẫn được cấu hình nguy hiểm hoặc chạy với quyền quá rộng. Cần kết hợp version, configuration, runtime isolation và kiểm thử.

## 25. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên nguồn file, khả năng parser truy cập tài nguyên, loại nội dung được browser diễn giải, quyền worker và mức nhạy cảm của file.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Source trust | File đến từ public user, partner hay hệ thống nội bộ? |
| Format | Có active content, archive, macro, embedded object hoặc parser phức tạp không? |
| Parser exposure | Parser/converter có lỗ hổng, version cũ hoặc cấu hình yếu không? |
| Worker privilege | Worker có filesystem, network, secret hoặc quyền cloud nào? |
| Resource limits | Có giới hạn file, pages, pixels, archive expansion, time và concurrency không? |
| Browser context | Nội dung có được mở cùng origin hoặc với quyền script không? |
| Authorization | Original và mọi artifact có kiểm tra object/tenant không? |
| Storage/cache | Artifact, cache và share link có thể tồn tại sau revoke/delete không? |
| Data sensitivity | File có chứa dữ liệu cá nhân, tài chính hoặc thông tin mật không? |
| Confidence | Parser behavior và network/filesystem access đã được xác minh runtime chưa? |

Các trường hợp thường cần ưu tiên cao:

- HTML/SVG không tin cậy được phục vụ cùng origin ứng dụng.
- Parser/converter xử lý file public với quyền filesystem hoặc network rộng.
- URL preview cho phép truy cập địa chỉ nội bộ hoặc theo redirect không giới hạn.
- Archive extraction không giới hạn path, entry hoặc kích thước sau giải nén.
- Preview artifact có thể truy cập mà không kiểm tra quyền của file gốc.
- PDF/Office converter lỗi thời hoặc không được cô lập.
- File bị revoke nhưng thumbnail/CDN cache vẫn truy cập được.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ preview flow có parser/version được kiểm kê | Đo độ bao phủ inventory |
| Tỷ lệ worker chạy trong sandbox theo baseline | Đo mức cô lập |
| Số định dạng được phép nhưng chưa có policy rõ | Phát hiện khoảng trống kiểm soát |
| Tỷ lệ file type mismatch được cách ly | Đo hiệu quả kiểm soát đầu vào |
| Số worker outbound request ngoài allowlist | Phát hiện SSRF hoặc cấu hình sai |
| Tỷ lệ artifact có authorization theo object/tenant | Đo kiểm soát truy cập |
| Tỷ lệ file revoke/delete được purge khỏi cache | Đo chất lượng lifecycle |
| Số job timeout/crash và resource-limit violation | Theo dõi ổn định và lạm dụng |
| Thời gian xử lý finding parser nghiêm trọng | Đo hiệu quả remediation |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá an toàn chỉ bằng tỷ lệ file được antivirus đánh dấu clean; cần xét toàn bộ pipeline và cách browser sử dụng artifact.

## 26. Ví dụ thực hành: preview tài liệu đối tác

Một portal cho phép đối tác tải DOCX và PDF lên hồ sơ giao dịch. Hệ thống tạo PDF preview và thumbnail để nhân viên xem trong dashboard. Khi rà soát, nhóm phát hiện upload API chỉ kiểm tra extension, converter chạy trong container có outbound network, và thumbnail URL có thể truy cập trực tiếp mà không kiểm tra tenant.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Chỉ kiểm tra extension | File giả định dạng có thể đến parser không phù hợp | Kết hợp MIME, signature và parser validation |
| Converter có egress rộng | Tài liệu có thể kích hoạt truy cập mạng ngoài dự kiến | Chặn egress, dùng allowlist nếu thật sự cần |
| Worker dùng chung thư mục tạm | Job có thể đọc/ghi dữ liệu của job khác | Thư mục riêng, identity riêng và cleanup |
| Thumbnail URL không kiểm tra tenant | Rò rỉ dữ liệu qua artifact | Authorization theo object/tenant ở mọi lần đọc |
| Không có giới hạn trang | File lớn gây tiêu thụ tài nguyên | Giới hạn page count, time, memory và concurrency |

Nhóm chuyển file mới vào quarantine, nhận dạng định dạng ở server, dùng worker riêng với egress bị chặn, giới hạn tài nguyên và tạo artifact trong private storage. Preview API kiểm tra quyền trên file gốc và tenant trước khi trả thumbnail hoặc PDF. Nhóm kiểm thử bằng fixture giả lập, xác minh cache bị purge khi file bị thu hồi và cập nhật inventory parser, converter, storage, owner cùng policy.

Ví dụ cho thấy preview artifact có cùng mức nhạy cảm với tài liệu nguồn. Bảo vệ upload nhưng để thumbnail public hoặc converter có quyền mạng rộng vẫn tạo ra đường tấn công đáng kể.

## 27. Sai lầm thường gặp

- **Tin extension hoặc MIME type do client gửi:** bỏ qua định dạng thực tế và file giả dạng.
- **Coi magic bytes là đủ:** bỏ qua polyglot và cấu trúc parser phức tạp.
- **Chạy converter trong web process:** tăng tác động khi parser bị lỗi hoặc bị khai thác.
- **Cho worker truy cập Internet mặc định:** tạo đường SSRF và tải tài nguyên ngoài ý muốn.
- **Phục vụ HTML/SVG cùng origin:** đưa active content không tin cậy vào vùng tin cậy của ứng dụng.
- **Chỉ quét antivirus:** bỏ qua lỗ hổng parser, cấu hình và nội dung chưa biết.
- **Chỉ giới hạn kích thước upload:** bỏ qua archive expansion, pixel count, pages và CPU.
- **Giải nén trực tiếp vào thư mục chung:** tạo nguy cơ path traversal và ghi đè file.
- **Không kiểm tra quyền thumbnail:** làm lộ dữ liệu qua artifact hoặc CDN.
- **Dùng public cache cho file riêng tư:** gây rò rỉ chéo user/tenant.
- **Không dọn file tạm:** tích tụ dữ liệu nhạy cảm và tăng dung lượng.
- **Không xóa preview khi file bị revoke:** artifact tiếp tục truy cập được sau khi quyền thay đổi.
- **Tin rằng PDF hoặc Office chỉ là tài liệu tĩnh:** bỏ qua active feature, embedded object và parser risk.

## 28. Checklist quản lý file preview

- [ ] Đã kiểm kê upload, preview, thumbnail, converter, OCR, archive và media pipeline.
- [ ] File type được xác minh ở server bằng nhiều tín hiệu; extension/MIME client không được tin tuyệt đối.
- [ ] Định dạng được phép nằm trong allowlist theo nhu cầu.
- [ ] File mới được cách ly trước khi xử lý hoặc chia sẻ theo policy.
- [ ] Parser/converter và version được kiểm kê, cập nhật và theo dõi advisory.
- [ ] Worker chạy với user không đặc quyền, filesystem riêng và network egress hạn chế.
- [ ] Có giới hạn file size, pages, pixels, archive expansion, time, memory và concurrency.
- [ ] HTML/SVG active content không được phục vụ cùng origin ứng dụng nếu chưa được cách ly.
- [ ] PDF/Office/media được xử lý theo policy và không thực thi macro hoặc nội dung chủ động ngoài yêu cầu.
- [ ] Archive extraction chống path traversal, symlink escape và archive bomb.
- [ ] Remote URL preview có DNS/IP validation, redirect control, timeout và egress policy.
- [ ] Original, thumbnail, extracted text và converted artifact có authorization theo object/tenant.
- [ ] Content-Type, Content-Disposition, nosniff, CSP và cache policy phù hợp.
- [ ] Share link có scope, TTL, revoke và không rò rỉ qua log/referrer.
- [ ] Storage, temp files, cache và artifact có lifecycle/cleanup rõ ràng.
- [ ] Malware scan/CDR được xem là lớp bổ sung, không phải bằng chứng tuyệt đối an toàn.
- [ ] Log chỉ lưu metadata cần thiết, không lưu raw file hoặc secret.
- [ ] Kiểm thử có scope, fixture, giới hạn tài nguyên và điều kiện dừng.
- [ ] Dependency, worker config và file type policy được review trong SDLC.
- [ ] Xóa/revoke file đồng thời xử lý preview, cache, replica và share link.
- [ ] Inventory có owner, evidence, ngày review và trạng thái vòng đời.

File preview là pipeline biến dữ liệu không tin cậy thành nội dung có thể được parser, converter và browser diễn giải. Khi định dạng được xác minh, worker được cô lập, tài nguyên bị giới hạn, artifact có authorization riêng và nội dung active được cách ly khỏi origin ứng dụng, tổ chức có thể cung cấp trải nghiệm xem trước mà vẫn kiểm soát được rủi ro trên toàn bộ file và resource surface.
