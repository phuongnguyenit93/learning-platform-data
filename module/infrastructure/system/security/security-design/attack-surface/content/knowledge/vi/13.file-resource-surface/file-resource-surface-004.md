# Xử lý hình ảnh (Image processing)

Xử lý hình ảnh là một phần của bề mặt tấn công file và resource vì ứng dụng thường nhận ảnh từ người dùng, đối tác hoặc hệ thống tự động rồi phân tích, giải mã, chuyển đổi, tạo thumbnail, trích xuất metadata và phân phối lại. Một file được đặt tên là JPG hoặc khai báo MIME là image/png vẫn có thể chứa dữ liệu không đúng định dạng, nội dung hỗn hợp hoặc cấu trúc khiến thư viện xử lý ảnh tiêu tốn tài nguyên bất thường hay gặp lỗi.

Rủi ro không chỉ nằm ở bước upload. File có thể đi qua CDN, object storage, hàng đợi xử lý nền, thư viện codec, dịch vụ OCR, công cụ tạo thumbnail, hệ thống kiểm duyệt, search index và trình duyệt. Mỗi bước có thể parse hoặc biến đổi file theo cách riêng. Một ảnh được chấp nhận ở gateway vẫn có thể làm worker lỗi khi giải mã; ảnh đã tạo thumbnail vẫn có thể lộ metadata riêng tư; SVG hoặc file polyglot có thể được phục vụ theo cách khiến trình duyệt diễn giải nội dung chủ động.

Thiết kế an toàn cần kiểm soát toàn bộ vòng đời: xác định định dạng được hỗ trợ, kiểm tra nội dung thực tế, giới hạn kích thước và độ phức tạp, xử lý trong môi trường cô lập, loại bỏ metadata không cần thiết, lưu trữ và phân phối đúng origin, cập nhật thư viện và giám sát hoạt động. Bài học này hướng dẫn cách kiểm kê pipeline xử lý ảnh, phân tích các ranh giới tin cậy và xây dựng kiểm thử có phạm vi.

## 1. Image processing trong bề mặt tấn công file

Một pipeline ảnh có thể nhận file từ browser, mobile app, API, import job hoặc hệ thống đối tác. Sau khi nhận, ứng dụng có thể:

- Kiểm tra tên file, extension, MIME type và file signature.
- Giải mã pixel bằng thư viện codec.
- Đọc EXIF, ICC profile, orientation và metadata khác.
- Tạo thumbnail, preview hoặc nhiều kích thước.
- Chuyển định dạng, thay đổi chất lượng hoặc nén lại.
- Quét malware hoặc phân loại nội dung.
- Chạy OCR, nhận diện khuôn mặt hoặc phân tích hình ảnh.
- Lưu file gốc và các bản dẫn xuất.
- Phục vụ ảnh qua application server, object storage hoặc CDN.

Mỗi thao tác có thể gọi parser phức tạp. Parser xử lý file không tin cậy có thể chứa lỗi memory corruption, integer overflow, out-of-bounds read/write, use-after-free hoặc lỗi logic. Ngoài ra, file có thể được chế tạo để tiêu thụ nhiều CPU, bộ nhớ hoặc dung lượng sau khi giải nén.

Cần coi cả file gốc, metadata, thumbnail, kết quả OCR và các bản chuyển đổi là dữ liệu có nguồn không tin cậy cho tới khi từng bước xử lý và kiểm soát được xác minh.

## 2. Sơ đồ upload và xử lý ảnh

Một kiến trúc tham khảo tách tiếp nhận file khỏi quá trình giải mã và chuyển đổi:

~~~mermaid
flowchart TD
    C[Browser or API client] --> U[Upload endpoint]
    U --> V[Size and request validation]
    V --> Q[Quarantine storage]
    Q --> J[Isolated image worker]
    J --> F[Format and decoder checks]
    F --> S[Scan and metadata policy]
    S --> T[Re-encode and derivatives]
    T --> P[Approved object storage]
    P --> D[CDN or image delivery]
    J --> L[Security and processing logs]
    V --> L
    F --> L
~~~

Các nguyên tắc kiến trúc:

- File mới tải lên đi vào vùng quarantine hoặc staging.
- API upload không tự giải mã ảnh phức tạp trong tiến trình phục vụ request nếu có thể tách worker.
- Worker chỉ nhận file từ queue có kiểm soát và có giới hạn tài nguyên.
- Chỉ bản đã xử lý đạt policy mới được chuyển sang vùng phân phối.
- File gốc cần giữ lại chỉ khi có mục đích nghiệp vụ và chính sách lưu giữ rõ ràng.
- Mọi bản dẫn xuất phải liên kết với file nguồn, policy và phiên bản bộ xử lý.
- Không dùng tên file do client cung cấp làm đường dẫn lưu trữ trực tiếp.

## 3. Kiểm kê định dạng ảnh được hỗ trợ

Định nghĩa allowlist định dạng dựa trên nhu cầu sản phẩm. Không cố gắng chấp nhận mọi định dạng mà thư viện codec có thể đọc.

Các định dạng thường gặp:

| Định dạng | Đặc điểm | Điểm cần chú ý |
|---|---|---|
| JPEG | Ảnh raster, nén mất dữ liệu | EXIF, ICC, parser complexity |
| PNG | Raster, hỗ trợ alpha và metadata | Kích thước giải nén, chunk phụ |
| WebP | Raster, có thể hỗ trợ animation | Codec version và frame count |
| GIF | Có thể chứa nhiều frame | Số frame, tổng pixel và CPU |
| AVIF / HEIF | Codec hiện đại, cấu trúc phức tạp | Decoder dependency và resource limits |
| TIFF | Có thể chứa nhiều trang hoặc image | Kích thước, frame/page count, codec |
| BMP | Raster với biến thể cấu trúc | Header validation và kích thước |
| SVG | Vector dựa trên XML và có thể chứa nội dung chủ động | Script, external reference, XML parser |

Không bật định dạng chỉ vì thư viện hỗ trợ. Mỗi định dạng cần được đánh giá theo nhu cầu, chất lượng thư viện, mức độ cập nhật, khả năng sandbox và chính sách metadata. Nếu sản phẩm không cần SVG, TIFF hoặc animation, loại bỏ chúng khỏi allowlist giúp giảm số parser và nhánh xử lý.

Ghi rõ định dạng được phép theo từng endpoint. Avatar có thể chỉ cần JPEG, PNG hoặc WebP; dịch vụ in ấn có thể cần TIFF; hệ thống tài liệu có thể cần xử lý ảnh nhúng trong PDF ở pipeline riêng.

## 4. Không tin extension và Content-Type

Tên file và Content-Type do client khai báo chỉ là gợi ý. Người gửi có thể đổi tên file hoặc gửi header MIME không đúng với nội dung.

Ví dụ, một file có tên photo.jpg không chứng minh nó là JPEG hợp lệ. Một request khai báo image/png cũng không chứng minh byte stream là PNG.

Kiểm tra nhiều lớp:

1. Extension có nằm trong allowlist của chức năng không?
2. MIME type có nằm trong danh sách chấp nhận không?
3. File signature hoặc magic bytes có phù hợp không?
4. Parser có thể giải mã hoàn chỉnh theo định dạng dự kiến không?
5. Các cấu trúc, frame và metadata có nằm trong giới hạn không?
6. File sau khi xử lý có được tạo lại theo định dạng đầu ra đã chọn không?

File signature cũng không phải bằng chứng tuyệt đối. File polyglot có thể đồng thời thỏa mãn nhiều cách diễn giải. Parser có thể bỏ qua dữ liệu phụ hoặc chấp nhận cấu trúc lỗi. Vì vậy, cần dùng decoder phù hợp, kiểm tra kết quả và thường nên re-encode thành định dạng raster chuẩn.

## 5. Giới hạn kích thước và kích thước pixel

Dung lượng file nén không phản ánh lượng tài nguyên cần thiết để giải mã. Một ảnh nén nhỏ có thể giải nén thành ma trận pixel rất lớn.

Cần giới hạn riêng:

- Kích thước upload tối đa theo byte.
- Chiều rộng và chiều cao tối đa.
- Tổng số pixel tối đa.
- Số frame hoặc page tối đa.
- Tổng số pixel trên tất cả frame.
- Số kênh màu và bit depth được hỗ trợ.
- Kích thước metadata và ICC profile.
- Bộ nhớ, CPU và thời gian giải mã.
- Số ảnh xử lý đồng thời trên mỗi worker.
- Kích thước đầu ra và số lượng derivative.

Không chỉ kiểm tra width và height riêng rẽ; cần kiểm tra phép nhân để tính tổng pixel có an toàn trước overflow hay không. Với ảnh động hoặc TIFF nhiều trang, giới hạn tổng công việc của toàn bộ frame/page thay vì chỉ frame đầu tiên.

Các giới hạn cần được đặt theo use case. Avatar thường có ngưỡng thấp hơn dịch vụ lưu trữ ảnh độ phân giải cao. Mọi ngưỡng phải được kiểm thử với dữ liệu hợp lệ thực tế để tránh từ chối nhầm.

## 6. Decompression bomb và tiêu thụ tài nguyên

Decompression bomb là file nén có thể tạo ra lượng dữ liệu giải nén rất lớn so với kích thước đầu vào. Với ảnh, một file nhỏ có thể khai báo hoặc giải mã thành số pixel khổng lồ, nhiều frame hoặc cấu trúc khiến decoder dùng nhiều bộ nhớ và CPU.

Tác động có thể gồm:

- Worker hết bộ nhớ và bị hệ điều hành dừng.
- CPU bị chiếm dụng lâu, làm backlog tăng.
- Queue bị lấp bởi tác vụ nặng.
- Storage tăng nhanh do derivative lớn.
- API upload hoặc xử lý nền bị suy giảm khả năng phục vụ.
- Một file làm ảnh hưởng các tác vụ khác nếu worker dùng chung tài nguyên.

Kiểm soát:

- Kiểm tra kích thước và header trước khi giải mã sâu.
- Đặt pixel limit, frame limit và page limit.
- Dùng timeout cứng và giới hạn CPU/memory.
- Giới hạn concurrency và queue depth.
- Hủy tác vụ khi vượt ngân sách.
- Dùng worker pool riêng cho định dạng hoặc tác vụ nặng.
- Không cho một file chiếm toàn bộ tài nguyên của node.
- Theo dõi tỷ lệ file bị từ chối và thời gian xử lý.

Không dựa vào một cờ chống decompression bomb của thư viện như kiểm soát duy nhất. Cần giới hạn ở lớp ứng dụng, worker runtime và nền tảng vận hành.

## 7. Parser và codec vulnerabilities

Thư viện giải mã ảnh thường xử lý dữ liệu nhị phân có cấu trúc phức tạp. Lỗi parser có thể gây crash hoặc trong trường hợp nghiêm trọng dẫn đến thực thi mã trong tiến trình worker.

Rủi ro có thể xuất hiện ở:

- Parser container hoặc file header.
- Codec JPEG, PNG, GIF, WebP, AVIF hoặc TIFF.
- Bộ giải mã ICC profile và color management.
- Bộ xử lý EXIF/XMP/IPTC.
- XML parser khi xử lý SVG.
- Công cụ chuyển đổi hoặc thumbnail.
- Plugin hoặc delegate mà thư viện gọi.
- Dependency native hoặc wrapper của ngôn ngữ ứng dụng.

Biện pháp:

- Dùng thư viện được duy trì và phiên bản còn được hỗ trợ.
- Theo dõi security advisory và CVE của decoder, codec và dependency native.
- Cập nhật có kiểm thử và triển khai bản vá theo mức độ rủi ro.
- Tắt coder, delegate hoặc format không cần thiết.
- Dùng build tối thiểu nếu thư viện hỗ trợ.
- Chạy parser trong process hoặc container riêng.
- Không cho worker quyền ghi vào ứng dụng hoặc truy cập secret không cần thiết.
- Fuzz parser và kiểm tra crash trong môi trường riêng.
- Giữ inventory phiên bản thư viện và định dạng được bật.

Một thư viện có tên phổ biến hoặc được dùng rộng rãi vẫn có thể có lỗ hổng. Cần quản lý phiên bản thực tế đang chạy, không chỉ phiên bản khai báo trong manifest.

## 8. Sandbox cho image worker

Image worker xử lý file do bên ngoài kiểm soát nên cần được xem là vùng có rủi ro cao. Nếu decoder bị khai thác, quyền của worker quyết định mức độ lan rộng.

Một sandbox phù hợp nên:

- Chạy dưới user không có quyền quản trị.
- Không mount filesystem ứng dụng hoặc host rộng hơn nhu cầu.
- Chỉ có quyền đọc file đầu vào và ghi output vào thư mục tạm chuyên dụng.
- Dùng filesystem tạm có quota và được dọn sau mỗi job.
- Không có network egress mặc định.
- Chặn truy cập metadata service và control plane không cần thiết.
- Giới hạn CPU, memory, process count, file descriptor và thời gian.
- Dùng syscall restriction hoặc container isolation theo nền tảng.
- Tách worker xử lý ảnh khỏi worker có secret hoặc quyền triển khai.
- Hủy và tạo lại worker khi có crash hoặc trạng thái bất thường.

Không cấp cho worker quyền đọc toàn bộ object storage hoặc secret manager nếu nó chỉ cần một object đầu vào và một prefix output. Dùng credential ngắn hạn và scope theo job hoặc workload.

## 9. SVG và nội dung chủ động

SVG là định dạng vector dựa trên XML, không giống ảnh raster thuần. Tùy nội dung và cách trình duyệt nhúng, SVG có thể chứa script, event handler, external reference, CSS hoặc các cấu trúc tương tác.

Rủi ro phụ thuộc vào cách file được phục vụ và nhúng:

- Mở trực tiếp SVG trên origin ứng dụng.
- Nhúng SVG bằng thẻ image, object, embed hoặc iframe.
- Phục vụ SVG với MIME type không phù hợp.
- Cho phép SVG tham chiếu tài nguyên bên ngoài.
- Chuyển đổi hoặc sanitize SVG bằng parser không an toàn.
- Dùng SVG không tin cậy trong giao diện quản trị.

Chính sách:

- Nếu sản phẩm không cần SVG, từ chối định dạng này.
- Nếu cần, dùng sanitizer SVG chuyên dụng và allowlist hẹp.
- Loại bỏ script, event handler, foreignObject và external reference không cần thiết.
- Không cho phép tải tài nguyên mạng tùy ý trong quá trình xử lý.
- Cân nhắc rasterize SVG trong sandbox thành PNG hoặc WebP.
- Phục vụ nội dung SVG không tin cậy từ origin tách biệt và không có cookie ứng dụng.
- Không tin rằng đổi Content-Type hoặc đổi đuôi file sẽ làm SVG trở thành ảnh an toàn.

Sanitization SVG là tác vụ chuyên biệt. Không dùng HTML sanitizer thông thường hoặc regex tự viết để làm sạch SVG.

## 10. File polyglot và dữ liệu phụ

Một file polyglot có thể được diễn giải hợp lệ theo nhiều định dạng hoặc chứa dữ liệu phụ sau phần ảnh chính. Parser khác nhau có thể bỏ qua hoặc diễn giải phần dữ liệu đó theo cách khác nhau.

Rủi ro:

- File ảnh đồng thời chứa nội dung của định dạng khác.
- Dữ liệu trailing được giữ nguyên khi ứng dụng chỉ đọc phần ảnh.
- File được phục vụ inline và trình duyệt hoặc plugin diễn giải theo MIME khác.
- Pipeline kiểm tra một parser nhưng CDN hoặc consumer dùng parser khác.
- Metadata chứa nội dung không được dự kiến.

Kiểm soát:

- Giải mã bằng parser được chọn theo allowlist.
- Re-encode từ pixel đã giải mã sang định dạng đầu ra chuẩn.
- Không giữ nguyên byte gốc khi chỉ cần nội dung ảnh đã xử lý.
- Kiểm tra output bằng decoder mục tiêu.
- Phục vụ với Content-Type chính xác và nosniff.
- Tách file gốc khỏi bản phân phối.
- Không phục vụ file gốc inline nếu chưa có lý do và kiểm soát.

Re-encode có thể loại bỏ phần dữ liệu phụ không cần thiết nhưng không phải bảo đảm tuyệt đối cho mọi pipeline. Cần kiểm tra output, metadata và cách phân phối thực tế.

## 11. EXIF, GPS và metadata riêng tư

Ảnh có thể chứa EXIF, GPS coordinates, timestamp, camera model, serial number, software name, author, thumbnail nhúng và metadata khác. Những thông tin này có thể tiết lộ vị trí, thiết bị hoặc thói quen của người chụp.

Cần xác định metadata nào có mục đích nghiệp vụ. Với ảnh công khai, thường nên loại bỏ GPS và metadata nhận diện không cần thiết. Nếu cần giữ orientation hoặc color profile để hiển thị đúng, chỉ giữ trường cần thiết hoặc áp dụng transform pixel rồi loại bỏ metadata.

Chính sách metadata nên:

- Liệt kê tag được giữ và tag bị loại.
- Xóa GPS nếu không có nhu cầu rõ ràng.
- Xóa serial number, author và thumbnail nhúng khi không cần.
- Chuẩn hóa orientation bằng cách xoay pixel và bỏ tag cũ.
- Kiểm soát ICC profile và giới hạn kích thước.
- Không đưa metadata thô vào log hoặc trang quản trị.
- Kiểm tra cả file gốc, thumbnail và derivative.
- Thông báo cho người dùng khi sản phẩm giữ metadata nhạy cảm theo mục đích đã nêu.

Không giả định thumbnail đã mất metadata chỉ vì ảnh chính đã được re-encode. Mỗi derivative cần được kiểm tra theo cùng policy.

## 12. Image re-encoding và tạo derivative

Re-encoding là giải mã ảnh đầu vào rồi mã hóa lại thành một định dạng đầu ra do hệ thống kiểm soát. Quá trình này có thể chuẩn hóa format, kích thước, orientation, metadata và loại bỏ phần dữ liệu không cần thiết.

Một pipeline an toàn có thể:

1. Nhận file vào quarantine.
2. Xác thực kích thước và định dạng được hỗ trợ.
3. Giải mã trong sandbox.
4. Kiểm tra dimension, frame count và metadata.
5. Áp dụng orientation và color policy.
6. Resize theo các kích thước sản phẩm cho phép.
7. Loại metadata không cần thiết.
8. Encode thành format output đã chọn.
9. Mở lại output bằng decoder để xác minh.
10. Ghi output vào storage được duyệt và cập nhật trạng thái.

Không dùng output filename do client cung cấp. Sinh object key ngẫu nhiên hoặc theo ID nội bộ. Giữ liên kết với source ID và processing version để hỗ trợ truy vết.

Nếu nghiệp vụ cần lưu file gốc, đặt trong vùng riêng, quyền truy cập hạn chế và không phục vụ trực tiếp cho browser. Bản dẫn xuất đã xử lý mới là bản mặc định dùng để hiển thị.

## 13. Animation, multi-page và frame processing

GIF, WebP động, TIFF nhiều trang và một số định dạng khác có thể chứa nhiều frame hoặc page. Chỉ kiểm tra frame đầu có thể bỏ sót chi phí xử lý hoặc nội dung bất thường ở các frame sau.

Giới hạn cần có:

- Số frame/page tối đa.
- Tổng pixel của tất cả frame.
- Tổng thời lượng animation.
- Frame delay tối thiểu và tối đa.
- Bộ nhớ cho frame cache.
- CPU và thời gian xử lý.
- Kích thước output sau khi chuyển đổi.
- Quy tắc chọn frame đại diện cho thumbnail.

Nếu sản phẩm không cần animation, có thể chỉ nhận frame đầu sau khi xác minh định dạng hoặc từ chối định dạng động. Nếu giữ animation, cần kiểm soát tổng công việc và kiểm thử các frame bất thường.

## 14. Color profile và metadata parser

ICC profile và các khối metadata có thể lớn hoặc phức tạp. Việc chuyển đổi màu có thể kích hoạt code path bổ sung trong thư viện xử lý ảnh.

Cần:

- Giới hạn kích thước profile và metadata.
- Chỉ xử lý profile khi nghiệp vụ cần.
- Dùng thư viện color management được cập nhật.
- Xử lý lỗi profile theo chính sách rõ ràng.
- Không cho parser metadata chạy với quyền rộng.
- Loại metadata không cần trong output.
- Kiểm thử profile lỗi, profile lớn và profile không được hỗ trợ.
- Theo dõi thời gian CPU và memory khi xử lý màu.

Nếu màu sắc chính xác không phải yêu cầu sản phẩm, có thể chuẩn hóa về profile đã chọn hoặc bỏ profile theo cách không làm sai lệch nghiêm trọng trải nghiệm.

## 15. Tải ảnh từ URL và SSRF

Một số chức năng cho phép người dùng nhập URL ảnh, import ảnh từ website, tạo preview hoặc tải avatar từ nhà cung cấp. Khi backend tự fetch URL, chức năng đó tạo thêm bề mặt SSRF.

Kiểm soát:

- Chỉ cho phép scheme và hostname theo allowlist.
- Parse URL bằng thư viện chuẩn.
- Kiểm tra DNS và địa chỉ IP đích trước khi kết nối.
- Chặn loopback, link-local, private network và metadata endpoint.
- Kiểm tra lại destination sau redirect và DNS resolution.
- Giới hạn port, redirect count, response size và timeout.
- Dùng egress proxy hoặc network policy.
- Không chuyển tiếp cookie, authorization hoặc header nội bộ.
- Xác minh nội dung tải về bằng pipeline upload ảnh như file client gửi.
- Không tin Content-Type do remote server khai báo.

Tải ảnh từ URL vẫn cần quarantine, decode, dimension limits và re-encode. Một response có header image/jpeg không bảo đảm byte stream là ảnh an toàn.

## 16. Lưu trữ, phân phối và browser isolation

Cách phục vụ ảnh ảnh hưởng tới cách trình duyệt diễn giải nội dung và mức độ tác động nếu file không an toàn.

Nguyên tắc:

- Dùng object storage hoặc media service tách khỏi application filesystem.
- Tạo object key không đoán được nhưng vẫn kiểm tra authorization.
- Không dùng tên file client làm đường dẫn.
- Phân tách private và public media.
- Không phục vụ upload chưa xử lý từ origin ứng dụng.
- Dùng domain hoặc origin riêng cho nội dung không tin cậy khi phù hợp.
- Thiết lập Content-Type chính xác và X-Content-Type-Options: nosniff.
- Dùng Content-Disposition attachment cho loại file cần tải xuống.
- Cấu hình cache theo trạng thái public/private và quyền truy cập.
- Kiểm tra signed URL, expiry và quyền object.

Một origin media riêng cần được cấu hình không chia sẻ cookie ứng dụng. Nếu có thể, dùng domain khác với domain ứng dụng và không cấp quyền CORS rộng. Public URL không đồng nghĩa file không nhạy cảm; cần xác minh quyền trước khi phát hành URL.

## 17. CDN và dịch vụ biến đổi ảnh

CDN hoặc image transformation service có thể tự động resize, crop, convert, optimize và cache. Đây là một parser boundary mới, không chỉ là lớp phân phối tĩnh.

Cần kiểm tra:

- CDN có parse ảnh gốc hay chỉ phục vụ derivative?
- Ai có thể yêu cầu URL transform và tham số transform nào được hỗ trợ?
- Có thể dùng URL để fetch nguồn tùy ý không?
- Transform có giới hạn width, height, quality và format không?
- Cache key có bao gồm mọi tham số ảnh hưởng output không?
- Có thể làm cache bloat bằng vô số kích thước hoặc format không?
- CDN có cập nhật codec và parser độc lập với ứng dụng không?
- File private có thể bị cache public hoặc chia sẻ cross-tenant không?
- Khi xóa ảnh, purge và invalidation hoạt động ra sao?

Chỉ cho phép transform preset hoặc range có giới hạn. Không mở endpoint biến đổi ảnh thành proxy fetch URL tùy ý. Cần quản lý version của pipeline và xác minh output do CDN tạo ra.

## 18. Malware scanning và content disarm

Quét malware có thể là một lớp phát hiện bổ sung cho file upload, nhất là khi hệ thống nhận file đa định dạng hoặc ảnh được chuyển tiếp tới người dùng khác. Tuy nhiên, antivirus không thay thế việc xác thực định dạng, giới hạn tài nguyên và sandbox decoder.

Một quy trình có thể gồm:

- Kiểm tra file signature và format allowlist.
- Quét malware bằng engine được cập nhật.
- Decode và re-encode trong sandbox.
- Kiểm tra output và metadata.
- Giữ file ở quarantine khi scanner hoặc worker lỗi.
- Chuyển file sang trạng thái approved chỉ khi mọi bước bắt buộc hoàn tất.

Content disarm and reconstruction (CDR) có thể được dùng trong một số hệ thống để tạo lại nội dung theo định dạng được kiểm soát. Với ảnh, re-encoding raster thường là một dạng tái tạo nội dung, nhưng cần xác minh kết quả và giới hạn parser. Không tự động chấp nhận file khi scanner timeout hoặc không có kết quả.

## 19. Queue, retry và xử lý lỗi

Image processing thường chạy bất đồng bộ. Queue và retry có thể tạo thêm rủi ro nếu không giới hạn.

Cần:

- Giới hạn queue depth và tốc độ nhận job.
- Đặt retry count và backoff.
- Đưa file lỗi lặp lại vào dead-letter queue.
- Không retry vô hạn file gây crash.
- Giới hạn số worker và memory mỗi job.
- Làm idempotent việc tạo derivative.
- Xác minh file và processing state trước khi publish.
- Dọn file tạm và output dở dang.
- Theo dõi backlog, crash, timeout và tỷ lệ reject.
- Không để job payload chứa đường dẫn tùy ý hoặc credential.

Nếu worker crash, cần cô lập job gây lỗi, thu thập metadata cần thiết và kiểm tra phiên bản decoder. Không bật lại cùng file trong vòng lặp vô hạn trên worker production.

## 20. Quản lý thư viện và dependency

Image stack thường gồm nhiều lớp: wrapper ứng dụng, image processing framework, codec, color library, XML parser và native runtime. Cập nhật một package cấp cao chưa chắc cập nhật mọi codec được liên kết.

Duy trì:

- Inventory package và phiên bản thực tế trong image runtime.
- SBOM hoặc dependency report cho worker.
- Theo dõi CVE và security advisory.
- Quy trình vá khẩn cấp cho parser có lỗ hổng nghiêm trọng.
- Build reproducible và kiểm soát nguồn package.
- Tắt format hoặc delegate không cần thiết.
- Kiểm tra cấu hình policy của thư viện.
- Regression test sau khi cập nhật codec.
- Theo dõi crash signature và lỗi giải mã.
- Loại bỏ dependency không còn dùng.

Nếu một thư viện được build kèm codec hệ thống, cần xác định phiên bản binary trong container hoặc host. Chỉ kiểm tra manifest ứng dụng có thể bỏ sót thành phần native.

## 21. Logging, audit và giám sát

Log cần giúp điều tra file nào được nhận, parser nào xử lý, kết quả ra sao và tài nguyên đã tiêu thụ bao nhiêu. Không ghi nội dung file nhị phân hoặc metadata nhạy cảm vào log.

Trường log hữu ích:

| Trường | Mục đích |
|---|---|
| Upload ID | Định danh file trong hệ thống |
| Principal / tenant | Người hoặc workload gửi file, theo policy |
| Source endpoint | Điểm nhận file |
| Declared type | Extension và MIME client khai báo |
| Detected type | Định dạng parser xác định |
| Dimensions | Width, height, frame/page count |
| Processing version | Phiên bản worker và codec |
| Result | Approved, rejected, quarantined hoặc failed |
| Resource usage | Thời gian, CPU, memory và output size |
| Derivative IDs | Liên kết thumbnail và bản chuyển đổi |
| Reason code | Lý do từ chối hoặc lỗi |
| Timestamp / request ID | Tương quan sự kiện |

Cảnh báo có thể gồm:

- Tăng đột biến file vượt dimension hoặc pixel limit.
- Nhiều parser crash hoặc timeout.
- Queue backlog tăng bất thường.
- Một principal upload nhiều file lỗi.
- Worker cố kết nối mạng ngoài dự kiến.
- File có format không nằm trong allowlist.
- Thay đổi cấu hình codec hoặc image policy.
- Tỷ lệ output lớn bất thường so với input.
- Truy cập hoặc tải file private ngoài hành vi thông thường.

Giới hạn quyền truy cập log và giữ metadata theo thời hạn phù hợp. Không ghi EXIF GPS hoặc thông tin nhận diện thiết bị nếu không cần điều tra.

## 22. Kiểm thử image processing có phạm vi

Kiểm thử cần bao phủ upload, parser, worker, storage và delivery. Dùng file test do nhóm kiểm soát và môi trường staging hoặc sandbox.

### 22.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Format hợp lệ | Upload format nằm trong allowlist | Được xử lý theo policy |
| MIME giả | Extension hoặc MIME không khớp nội dung | Bị từ chối hoặc quarantine |
| File hỏng | Header hoặc cấu trúc lỗi | Reject an toàn, worker không crash dây chuyền |
| File quá lớn | Byte size vượt limit | Từ chối trước khi decode sâu |
| Pixel quá lớn | Dimension hoặc tổng pixel vượt limit | Từ chối hoặc dừng theo ngân sách |
| Multi-frame | Frame/page vượt giới hạn | Từ chối hoặc xử lý theo policy |
| Metadata lớn | EXIF/ICC bất thường | Bị giới hạn và không làm worker treo |
| SVG | Script hoặc external reference ngoài allowlist | Từ chối, sanitize hoặc rasterize theo policy |
| Polyglot | File có cấu trúc hỗn hợp | Không phục vụ raw; output chuẩn hóa |
| URL fetch | Host hoặc IP ngoài allowlist | Không kết nối |
| Re-encode | Mở lại derivative sau encode | Output hợp lệ, metadata đúng policy |
| Isolation | Worker xử lý file lỗi | Không đọc secret hoặc truy cập mạng trái phép |
| Cache | Xóa hoặc đổi quyền ảnh | Cache và signed URL được invalidation |
| Dependency | Phiên bản codec trong runtime | Khớp inventory và patch policy |

### 22.2. Kiểm tra code và cấu hình

- Rà soát allowlist format và parser thực tế.
- Kiểm tra giới hạn byte, pixel, frame, metadata và timeout.
- Kiểm tra sandbox, user, filesystem, network và secret access.
- Kiểm tra SVG policy và MIME delivery.
- Kiểm tra metadata stripping và re-encode.
- Kiểm tra queue retry, dead-letter và cleanup.
- Kiểm tra CDN transform và cache key.
- Kiểm tra dependency inventory và phiên bản native.
- Kiểm tra log redaction và cảnh báo.

### 22.3. Giới hạn an toàn

- Không dùng file khai thác hoặc corpus không rõ nguồn trên production.
- Không thử làm crash worker production.
- Không tạo file tiêu thụ tài nguyên vượt giới hạn trên môi trường dùng chung.
- Không truy cập metadata service hoặc mạng nội bộ khi thử URL fetch.
- Không tải nội dung hoặc ảnh ngoài phạm vi.
- Dùng test corpus trong sandbox, giới hạn CPU/memory và không có egress.
- Dừng khi worker có dấu hiệu bất ổn hoặc phát hiện quyền truy cập ngoài phạm vi.
- Lưu file test, hash, request ID và kết quả đã được phê duyệt.

## 23. Ứng phó khi phát hiện file ảnh độc hại hoặc parser compromise

Khi phát hiện file gây crash, parser vulnerability hoặc nội dung không an toàn:

1. Gắn trạng thái quarantine cho file và ngăn phát hành derivative mới.
2. Xác định upload ID, principal, tenant, định dạng và processing version.
3. Cô lập worker hoặc pool có dấu hiệu bị ảnh hưởng.
4. Dừng retry tự động đối với file gây lỗi.
5. Kiểm tra log, crash dump và hoạt động mạng của worker.
6. Xác định derivative, cache, replica và bản phân phối đã được tạo.
7. Thu hồi hoặc vô hiệu hóa URL truy cập nếu cần.
8. Cập nhật thư viện hoặc tắt codec/format có vấn đề.
9. Xử lý lại file an toàn trong worker đã vá nếu cần giữ nội dung.
10. Xóa file và derivative theo chính sách lưu giữ.
11. Rà soát secret, filesystem và workload khác mà worker có thể truy cập.
12. Bổ sung regression test, cập nhật inventory và ghi nhận sự cố.

Nếu có dấu hiệu thực thi mã trong worker, xử lý như sự cố xâm nhập workload: bảo toàn bằng chứng phù hợp, thu hồi credential có thể bị truy cập, kiểm tra egress và đánh giá quyền của worker.

## 24. Sai lầm thường gặp

**Tin extension hoặc MIME type.** Client có thể khai báo sai. Kiểm tra signature, decode thực tế và re-encode.

**Chỉ giới hạn dung lượng upload.** File nhỏ vẫn có thể giải nén thành ảnh rất lớn. Giới hạn pixel, frame, metadata, CPU và memory.

**Xử lý ảnh trong API process có quyền rộng.** Parser lỗi có thể ảnh hưởng ứng dụng chính. Tách worker và sandbox.

**Cho phép mọi định dạng thư viện hỗ trợ.** Mỗi format thêm parser và code path. Chỉ bật định dạng có nhu cầu.

**Phục vụ SVG không kiểm soát từ origin ứng dụng.** SVG có thể chứa nội dung chủ động. Từ chối, sanitize chuyên dụng hoặc rasterize; tách origin khi cần.

**Giữ nguyên byte gốc sau khi chỉ kiểm tra header.** File polyglot hoặc dữ liệu phụ có thể còn tồn tại. Re-encode và xác minh output.

**Quên EXIF và thumbnail nhúng.** GPS hoặc thông tin thiết bị có thể bị lộ. Áp dụng metadata policy cho mọi derivative.

**Tin antivirus thay thế sandbox.** Scanner có thể bỏ sót và cũng phải parse file. Dùng nhiều lớp kiểm soát.

**Retry vô hạn file gây crash.** Một file có thể làm queue và worker liên tục lỗi. Giới hạn retry và đưa vào dead-letter.

**Để CDN fetch URL tùy ý.** Image transform có thể trở thành SSRF proxy. Dùng allowlist và kiểm soát egress.

**Không theo dõi codec native.** Manifest ứng dụng có thể không phản ánh phiên bản binary đang chạy. Duy trì inventory runtime và SBOM.

**Chỉ kiểm thử upload.** Lỗi có thể xuất hiện khi thumbnail, OCR, preview hoặc CDN transform. Kiểm thử toàn pipeline và mọi điểm phân phối.

## 25. Checklist rà soát image processing

- [ ] Đã kiểm kê nguồn upload, format, parser, worker và điểm phân phối.
- [ ] Chỉ chấp nhận định dạng nằm trong allowlist theo use case.
- [ ] Extension, MIME và signature được đối chiếu; không xem riêng lẻ là bằng chứng.
- [ ] File được decode bằng thư viện được hỗ trợ và cập nhật.
- [ ] Có giới hạn byte size, width, height và tổng pixel.
- [ ] Có giới hạn frame/page, metadata, CPU, memory và timeout.
- [ ] Worker chạy trong sandbox với user và quyền tối thiểu.
- [ ] Worker không có network egress hoặc secret access không cần thiết.
- [ ] SVG bị từ chối hoặc xử lý bằng policy chuyên dụng.
- [ ] File polyglot và dữ liệu trailing không được phục vụ raw.
- [ ] Ảnh được re-encode và output được xác minh.
- [ ] EXIF, GPS, ICC và thumbnail được xử lý theo metadata policy.
- [ ] File gốc được cách ly và không phục vụ trực tiếp nếu chưa được duyệt.
- [ ] Storage key do server tạo; private/public media được phân tách.
- [ ] Content-Type, nosniff, Content-Disposition và origin được cấu hình đúng.
- [ ] URL fetch có allowlist, DNS/IP validation và egress control.
- [ ] CDN transform có preset, quota, cache key và invalidation.
- [ ] Queue có concurrency, retry, timeout và dead-letter limit.
- [ ] Dependency và codec native có inventory, SBOM và patch process.
- [ ] Log có upload ID, processing version, result và resource usage.
- [ ] Có test cho file lỗi, dimension lớn, SVG, metadata, polyglot và isolation.
- [ ] Có quy trình quarantine, thu hồi derivative và ứng phó parser compromise.

## 26. Đầu ra cần có

Một hoạt động rà soát image processing nên tạo ra:

1. **Image input inventory:** endpoint, nguồn file, định dạng, owner và use case.
2. **Format allowlist:** format được phép, format bị từ chối và lý do.
3. **Processing data flow:** upload, quarantine, decode, scan, re-encode, storage và delivery.
4. **Resource policy:** byte size, pixel, frame/page, metadata, CPU, memory, timeout và concurrency.
5. **Sandbox design:** user, filesystem, network, secret access và isolation boundary.
6. **Metadata policy:** EXIF, GPS, ICC, thumbnail và trường được giữ hoặc loại.
7. **SVG and polyglot policy:** sanitize, rasterize, origin isolation và raw-file delivery.
8. **Dependency inventory:** image library, codec, native binary, version, CVE và patch status.
9. **Storage and CDN policy:** object key, access control, transform preset, cache và invalidation.
10. **Test evidence:** file corpus, hash, test environment, resource limits và kết quả.
11. **Monitoring and incident plan:** parser crash, queue backlog, quarantine, credential exposure và recovery.
12. **Exception register:** định dạng legacy, file gốc cần giữ, parser chưa thể thay và thời hạn xử lý.

Các đầu ra cần liên kết file nguồn với parser, worker, phiên bản dependency, derivative và điểm phân phối. Khi thêm định dạng mới hoặc thay đổi codec, nhóm có thể xác định tác động tới tài nguyên, ranh giới tin cậy, quyền truy cập và kiểm thử cần bổ sung.

Image processing là một chuỗi xử lý dữ liệu không tin cậy có nhiều parser và resource boundary. Khi định dạng được giới hạn, file được giải mã trong sandbox, tài nguyên có quota, metadata được kiểm soát, output được tái tạo và dependency được cập nhật, tổ chức có thể giảm nguy cơ parser compromise, denial of service, lộ dữ liệu riêng tư và phân phối nội dung không an toàn.

