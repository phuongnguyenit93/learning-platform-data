# Input phá vỡ parser hoặc làm quá tải tài nguyên

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, dữ liệu không tin cậy phải được kiểm soát ngay từ lúc được tiếp nhận, phân tích cú pháp và chuyển qua các thành phần xử lý. Một request có thể đúng định dạng ở lớp ngoài nhưng chứa cấu trúc khiến parser diễn giải khác nhau, đi vào nhánh xử lý bất thường hoặc tiêu tốn quá nhiều CPU, bộ nhớ, dung lượng lưu trữ và kết nối. Đây là nhóm rủi ro cần được đưa vào threat model vì chúng có thể làm hỏng tính toàn vẹn của luồng dữ liệu, gây từ chối dịch vụ (DoS) hoặc tạo điều kiện cho các lỗi bảo mật tiếp theo.

Bài học tập trung vào hai mục tiêu tấn công có liên quan:

- **Phá vỡ hoặc làm sai lệch quá trình parse:** input khiến các thành phần hiểu cùng một dữ liệu theo những cách khác nhau, parser xử lý một cấu trúc không hợp lệ hoặc thư viện gặp lỗi khi phân tích.
- **Làm cạn kiệt tài nguyên:** input khiến một thao tác có chi phí lớn bất thường so với kích thước dữ liệu, hoặc buộc hệ thống giữ quá nhiều công việc đồng thời.

Kiểm soát cần được đặt ở nhiều lớp: giới hạn giao thức và kích thước, parser nghiêm ngặt và nhất quán, giới hạn cấu trúc và chi phí, cách ly các bộ xử lý phức tạp, quản lý concurrency và giám sát hành vi bất thường. Chỉ kiểm tra một vài ký tự ở controller không đủ để bảo vệ toàn bộ đường đi dữ liệu.

## 1. Parser là một boundary bảo mật

Parser chuyển byte hoặc ký tự thành cấu trúc có ý nghĩa đối với chương trình: HTTP request thành header/body, JSON thành object, XML thành cây node, multipart thành các phần, archive thành danh sách tệp, ảnh thành pixel hoặc tài liệu thành trang và đối tượng. Sau bước parse, ứng dụng thường tin rằng nó đang làm việc với cấu trúc có ý nghĩa. Vì vậy, lỗi trong parser hoặc sự khác biệt giữa các parser có thể ảnh hưởng trực tiếp đến quyết định bảo mật.

Một ứng dụng thường có nhiều parser nối tiếp nhau:

```mermaid
flowchart LR
    A[Bytes từ client] --> B[Proxy hoặc gateway parser]
    B --> C[HTTP server parser]
    C --> D[Framework body parser]
    D --> E[Schema và business validation]
    E --> F[Service và database]
    E --> G[Parser tệp hoặc thư viện bên ngoài]
```

Các lớp có thể khác nhau về phiên bản, cấu hình và cách xử lý dữ liệu biên. Nếu proxy và origin server không thống nhất cách xác định ranh giới request, một chuỗi byte có thể bị chia thành request khác nhau ở hai nơi. Nếu hai parser JSON xử lý khóa trùng lặp khác nhau, một lớp có thể kiểm tra giá trị đầu tiên trong khi lớp khác sử dụng giá trị cuối cùng. Nếu một bộ xử lý bỏ qua dữ liệu thừa còn bộ khác tiếp tục diễn giải, chính sách ở lớp trước có thể không áp dụng cho cấu trúc mà lớp sau nhìn thấy.

Do đó, parser phải được xem là một phần của trust boundary. Threat model cần liệt kê parser ở gateway, framework, thư viện định dạng, dịch vụ chuyển đổi và công cụ xử lý tệp; đồng thời xác định nơi nào chịu trách nhiệm parse, kiểm tra và từ chối dữ liệu mơ hồ.

## 2. Những cách input có thể phá vỡ hoặc làm sai lệch parser

### Cú pháp mơ hồ và parser differential

Hai thành phần có thể chấp nhận cùng một input nhưng diễn giải khác nhau. Sự khác biệt có thể đến từ quy tắc ưu tiên, trường trùng lặp, khoảng trắng, mã hóa ký tự, cách xử lý byte không hợp lệ, delimiter hoặc dữ liệu còn dư sau khi parse.

Ví dụ về những điểm cần kiểm soát:

- Các HTTP intermediary diễn giải không thống nhất độ dài body hoặc framing của request.
- Header có tên trùng lặp, header không hợp lệ hoặc giá trị bị chuẩn hóa khác nhau giữa proxy và server.
- JSON có khóa trùng lặp, số quá lớn, kiểu dữ liệu bất ngờ hoặc cấu trúc lồng nhau vượt giới hạn.
- URL có nhiều lớp percent-encoding hoặc các thành phần được giải mã ở những tầng khác nhau.
- Multipart có boundary, header phần hoặc tên trường không hợp lệ; các tầng xử lý không đồng nhất cách phân tách phần.
- Văn bản Unicode chứa chuỗi byte không hợp lệ hoặc các dạng chuẩn hóa khác nhau dẫn đến so sánh không nhất quán.

Khi các lớp hiểu khác nhau về một request, hệ thống có thể kiểm tra một đối tượng nhưng xử lý đối tượng khác. Với HTTP, cần dùng proxy và server được cấu hình để thống nhất quy tắc framing, từ chối request mơ hồ hoặc sai chuẩn, giới hạn header và đóng kết nối không hợp lệ. Không tự viết bộ phân tích HTTP hoặc tự suy đoán ranh giới message bằng cách nối chuỗi.

### Cấu trúc quá sâu hoặc quá lớn

Parser có thể dùng đệ quy, cấp phát object, giữ toàn bộ cây dữ liệu trong bộ nhớ hoặc thực hiện nhiều lần chuyển đổi. Một JSON/XML lồng nhau quá sâu, danh sách có số phần tử rất lớn, chuỗi khổng lồ hoặc tài liệu có nhiều đối tượng có thể gây stack exhaustion, memory exhaustion hoặc thời gian xử lý tăng mạnh.

Giới hạn phải áp dụng cả trước và trong khi parse. Giới hạn body ở gateway không thay thế giới hạn độ sâu, số node, số phần tử, chiều dài chuỗi và tổng kích thước sau giải mã ở parser. Với dữ liệu lớn, ưu tiên streaming parser và dừng sớm khi vượt ngân sách.

### Parser có lỗi hoặc thư viện lỗi thời

Parser xử lý định dạng phức tạp như ảnh, PDF, font, archive, video và tài liệu văn phòng có thể chứa lỗi về quản lý bộ nhớ, số học, kiểm tra độ dài hoặc xử lý đối tượng lồng nhau. Input được thiết kế để kích hoạt lỗi trong một thư viện dễ bị tổn thương có thể dẫn đến crash, hỏng bộ nhớ hoặc thực thi mã trong tiến trình xử lý.

Giảm thiểu bằng cách duy trì thư viện/parser được hỗ trợ, theo dõi bản vá bảo mật, loại bỏ định dạng không cần thiết, dùng parser chuyên dụng cho định dạng được cho phép và chạy xử lý trong môi trường cách ly với quyền tối thiểu. Không coi việc file có magic bytes hoặc phần mở rộng hợp lệ là bằng chứng parser sẽ xử lý an toàn.

## 3. Những kiểu input gây cạn kiệt tài nguyên

DoS qua input không nhất thiết cần lượng dữ liệu lớn. Một input nhỏ có thể tạo ra lượng công việc rất lớn hoặc kích hoạt thuật toán có độ phức tạp cao.

| Kiểu rủi ro | Cơ chế gây tải | Ví dụ kiểm soát |
|---|---|---|
| Payload quá lớn | Tốn băng thông, bộ nhớ, thời gian parse và lưu trữ | Giới hạn bytes ở gateway, server và parser; giới hạn tổng số trường/phần tử |
| Cấu trúc lồng sâu | Tốn stack, bộ nhớ và thời gian duyệt cây | Giới hạn độ sâu, số node, số phần tử; tránh đệ quy không giới hạn |
| Nén có tỷ lệ mở rộng lớn | Dữ liệu nhỏ sau truyền trở thành dữ liệu rất lớn khi giải nén | Giới hạn bytes sau giải nén, tỷ lệ nén, số entry và độ sâu archive |
| Thuật toán có độ phức tạp xấu | Một input kích hoạt lượng tính toán tăng nhanh | Tránh regex dễ ReDoS; giới hạn độ dài; dùng thuật toán có chi phí dự đoán được |
| Nhiều request hoặc tác vụ đồng thời | Giữ connection, worker, thread, file descriptor hoặc memory | Rate limit, concurrency limit, queue bound, timeout và backpressure |
| Tệp có nhiều đối tượng | Parser phải xử lý nhiều trang, frame, layer, font hoặc metadata | Giới hạn số trang/frame/object và thời gian xử lý |
| Retry hoặc fan-out | Một request tạo nhiều tác vụ hoặc lặp lại khi lỗi | Giới hạn fan-out, retry budget, idempotency và dead-letter queue |

### Nén và archive bomb

Tệp nén có thể có kích thước truyền tải nhỏ nhưng giải nén thành dữ liệu lớn. Archive cũng có thể chứa nhiều entry, cấu trúc lồng nhau hoặc tên đường dẫn bất thường. Chỉ kiểm tra kích thước file nén là không đủ.

Khi xử lý archive:

- Giới hạn kích thước archive đầu vào, tổng bytes sau giải nén, kích thước từng entry và số lượng entry.
- Giới hạn tỷ lệ nén và độ sâu archive lồng nhau; dừng khi vượt bất kỳ ngân sách nào.
- Giải nén theo luồng vào vùng cách ly, tránh cấp phát toàn bộ nội dung trước khi kiểm tra.
- Kiểm tra đường dẫn sau khi chuẩn hóa và phân giải; ngăn đường dẫn tuyệt đối, thành phần `..` và liên kết tượng trưng thoát khỏi thư mục đích.
- Đặt timeout và giới hạn CPU/memory cho tiến trình giải nén; xóa dữ liệu tạm khi thất bại.

### Regular expression và thuật toán có chi phí bất thường

Một số biểu thức chính quy có thể có thời gian xử lý tăng theo cấp số nhân hoặc rất lớn khi input không khớp. Nếu ứng dụng áp dụng regex trên chuỗi do người dùng kiểm soát mà không giới hạn độ dài, một request có thể chiếm CPU lâu và làm nghẽn worker.

Ưu tiên parser hoặc thuật toán tuyến tính cho cấu trúc phức tạp. Nếu dùng regex, tránh mẫu có nhiều nhánh lồng nhau và quantifier mơ hồ, giới hạn chiều dài input, đặt timeout nếu engine hỗ trợ và kiểm thử trường hợp xấu. Không chạy tác vụ regex không giới hạn trên thread xử lý request chính.

### Concurrency và khuếch đại công việc

Một request có thể tạo nhiều truy vấn, gọi nhiều dịch vụ, sinh nhiều message hoặc khởi động nhiều tiến trình. Nếu mỗi request có fan-out lớn và server cho phép quá nhiều request đồng thời, hệ thống có thể cạn pool kết nối, thread, bộ nhớ hoặc quota của dịch vụ phụ thuộc.

Đặt giới hạn tổng thể và theo người gọi: số request đồng thời, số tác vụ trên mỗi request, độ dài queue, số kết nối ra ngoài, số tiến trình con và số lần retry. Dùng backpressure để từ chối hoặc trì hoãn công việc khi hệ thống quá tải, thay vì tiếp tục nhận việc rồi tích lũy hàng đợi không giới hạn.

## 4. Xây dựng ngân sách tài nguyên cho từng boundary

Một giới hạn đơn lẻ không bảo vệ được toàn bộ pipeline. Hãy xây dựng ngân sách tài nguyên cho mỗi loại input và mỗi giai đoạn xử lý.

| Giai đoạn | Ngân sách nên xác định |
|---|---|
| Tiếp nhận mạng | Request bytes, header bytes, số header, thời gian đọc, số kết nối và tốc độ request |
| Parse giao thức/body | Body bytes, thời gian parse, độ sâu, số trường, số phần tử và chiều dài chuỗi |
| Giải mã/giải nén | Bytes sau giải mã, tỷ lệ mở rộng, số archive entry, số tầng lồng và thời gian |
| Xử lý nghiệp vụ | Số truy vấn, số bản ghi, fan-out, CPU time và số thao tác trên mỗi request |
| Xử lý tệp | Kích thước, số trang/frame/object, pixel count, thời gian, CPU và memory |
| Queue/worker | Độ dài queue, concurrency, tuổi message, retry count và thời gian xử lý |
| Đầu ra | Kích thước response, số dòng export, số tệp và thời gian tạo nội dung |

Ngân sách cần có đơn vị và cách đo rõ ràng. Phân biệt kích thước truyền tải với kích thước sau giải nén; thời gian chờ I/O với CPU time; số request với số tác vụ thực tế được tạo. Chọn ngưỡng theo nhu cầu nghiệp vụ, đo trên dữ liệu bình thường và kiểm thử tải trước khi triển khai. Không lấy một con số chung cho mọi định dạng vì một ảnh, một JSON và một archive có đặc tính tài nguyên khác nhau.

Áp dụng giới hạn theo tầng để có thể từ chối sớm. Gateway giới hạn request thô; framework giới hạn body/parser; service giới hạn nghiệp vụ; worker giới hạn CPU/memory và thời gian; hệ thống lưu trữ giới hạn quota. Mỗi tầng cần có phản hồi lỗi phù hợp và không được âm thầm bỏ qua giới hạn của tầng trước.

## 5. Thiết kế parser và validation an toàn

### Parse một cách nghiêm ngặt và nhất quán

- Dùng parser chuẩn, được duy trì và cấu hình rõ ràng; tránh tự viết parser cho giao thức phức tạp.
- Parse theo một quy tắc duy nhất ở mỗi boundary; từ chối cú pháp sai, dữ liệu thừa không được hỗ trợ, trường trùng lặp nguy hiểm và biểu diễn mơ hồ.
- Đồng bộ cách xử lý giữa proxy, gateway, framework và service; kiểm tra phiên bản và cấu hình của các thành phần trung gian.
- Không giải mã hoặc chuẩn hóa lặp ở nhiều tầng. Xác định rõ tầng chịu trách nhiệm cho từng lớp encoding.
- Không tiếp tục xử lý một phần object nếu parser báo lỗi giữa chừng, trừ khi định dạng và nghiệp vụ định nghĩa rõ cách phục hồi an toàn.

### Kiểm tra schema sau parse

Sau khi parser tạo cấu trúc, kiểm tra kiểu dữ liệu, trường bắt buộc, enum, miền giá trị, độ dài, số lượng và quan hệ giữa các trường. Ưu tiên allowlist cho các giá trị điều khiển như loại thao tác, tên trường sắp xếp, định dạng xuất và chế độ xử lý.

Không để schema validation tự động chuyển một trường do người dùng gửi thành cấu hình đặc quyền. Tránh mass assignment; ánh xạ rõ các trường được phép vào command/domain object. Kiểm tra quyền trên tài nguyên độc lập với kiểm tra schema.

### Giải mã và canonicalization có kiểm soát

Giải mã đúng một lần theo giao thức và chuẩn hóa theo quy tắc miền dữ liệu. Khi so sánh đường dẫn, URL hoặc định danh, phải so sánh dạng chuẩn mà ứng dụng thực sự sẽ sử dụng. Từ chối dữ liệu có chuỗi mã hóa sai hoặc mơ hồ. Tránh kiểm tra chuỗi thô rồi đưa một phiên bản đã giải mã nhiều lần vào parser khác.

Canonicalization không thay validation. Sau khi chuẩn hóa, vẫn phải xác minh giá trị thuộc miền được phép và không vượt giới hạn. Không dùng NFKC hoặc chuyển đổi chữ hoa/thường một cách tổng quát nếu điều đó làm thay đổi ý nghĩa định danh.

## 6. Kiểm soát theo loại parser

| Loại parser | Rủi ro cần đưa vào threat model | Kiểm soát phòng thủ |
|---|---|---|
| HTTP | Sai lệch framing giữa proxy và origin, header mơ hồ, request/body quá lớn | Proxy/server tương thích, từ chối request sai chuẩn, giới hạn header/body/time, quản lý connection rõ ràng |
| JSON | Khóa trùng lặp, số lớn bất thường, độ sâu và số phần tử lớn | Parser được duy trì, chính sách khóa trùng lặp, giới hạn depth/size/count, schema validation |
| XML | External entity, entity expansion, DTD và cấu trúc lồng sâu | Tắt DTD/external entity nếu không cần, giới hạn entity/node/depth, dùng parser an toàn và cập nhật |
| URL/form | Giải mã lặp, tham số trùng, encoding sai, số trường lớn | Quy tắc decode nhất quán, giới hạn số tham số, định nghĩa rõ xử lý tham số trùng |
| Multipart | Số phần quá nhiều, phần lớn, header phần bất thường, file tạm tăng nhanh | Giới hạn tổng body, số part, part size, header part, dung lượng tạm và thời gian upload |
| Archive | Decompression bomb, entry quá nhiều, path traversal, archive lồng nhau | Giới hạn bytes sau giải nén, entry/depth/ratio, đường dẫn và sandbox |
| Ảnh/video | Pixel/frame/object count lớn, metadata phức tạp, lỗi thư viện codec | Giới hạn dimension/pixel/frame/duration, parser cập nhật, xử lý trong sandbox |
| PDF/tài liệu | Số trang/object/font lớn, cấu trúc phức tạp, parser vulnerability | Giới hạn trang/object, cập nhật parser, chuyển đổi trong sandbox và timeout |

Với XML, nếu ứng dụng không cần DTD hoặc external entity, hãy tắt chúng ở parser. Nếu cần tính năng này cho nghiệp vụ, phải kiểm soát nguồn tham chiếu, cấm truy cập mạng hoặc file ngoài phạm vi, giới hạn số entity và tài nguyên mở rộng. Với định dạng tài liệu, hãy chỉ hỗ trợ các loại thật sự cần và cập nhật thư viện xử lý theo lịch vá lỗi.

## 7. Cô lập và quản lý thời gian xử lý

Parser phức tạp và tác vụ chuyển đổi tệp nên chạy trong worker hoặc tiến trình riêng có giới hạn. Cô lập giúp lỗi parser hoặc input gây tải không chiếm toàn bộ tài nguyên của web server.

Các biện pháp nên kết hợp:

- **Quyền tối thiểu:** tiến trình xử lý không chạy với quyền quản trị; chỉ đọc/ghi thư mục cần thiết; không có secret hoặc network access nếu không cần.
- **Giới hạn tài nguyên:** đặt CPU, memory, file size, file descriptor, process count và thời gian tối đa theo nền tảng triển khai.
- **Timeout và cancellation:** hủy tác vụ khi hết thời gian; bảo đảm hủy cả công việc con và giải phóng tài nguyên.
- **Queue có giới hạn:** đặt max depth, concurrency và thời gian chờ; áp dụng backpressure khi quá tải.
- **Temporary storage:** dùng thư mục riêng, quota và cleanup; tránh để file tạm tồn tại vô hạn sau lỗi.
- **Cập nhật và giám sát:** theo dõi phiên bản parser, bản vá bảo mật, crash và lỗi parse bất thường.

Timeout ở client không đủ nếu server vẫn tiếp tục xử lý sau khi client ngắt kết nối. Hệ thống cần truyền cancellation tới tầng parser, worker và các dependency khi có thể. Nếu một tác vụ không thể hủy an toàn, cần giới hạn concurrency và cách ly tài nguyên để nó không làm ảnh hưởng các request khác.

## 8. Rate limiting, quota và backpressure

Rate limiting giới hạn tốc độ yêu cầu; quota giới hạn tổng tài nguyên mà một principal có thể sử dụng; concurrency limit giới hạn số công việc chạy cùng lúc; backpressure ngăn hàng đợi tăng không kiểm soát. Các cơ chế này bổ sung cho nhau.

Thiết kế nên xác định:

- Giới hạn theo IP hoặc nguồn mạng ở gateway, đồng thời giới hạn theo user, API key, tenant và loại tác vụ ở tầng ứng dụng.
- Quota cho dung lượng upload, tổng bytes đã giải nén, số lần export, số trang xử lý và thời gian compute.
- Giới hạn số request đồng thời, số tác vụ mỗi tenant và số kết nối đến dependency.
- Hàng đợi có dung lượng tối đa, chính sách từ chối khi đầy, retry có backoff và dead-letter cho tác vụ lỗi lặp lại.
- Ưu tiên công việc quan trọng và công bằng giữa tenant để một khách hàng không chiếm toàn bộ worker.
- Phản hồi lỗi có thể hành động, chẳng hạn 413 khi payload vượt kích thước, 429 khi vượt quota/rate và 503 khi dịch vụ tạm quá tải; dùng `Retry-After` khi phù hợp.

Rate limit chỉ theo IP có thể không đủ cho ứng dụng có NAT hoặc nhiều tenant dùng chung địa chỉ. Ngược lại, chỉ giới hạn theo user có thể bị lạm dụng qua nhiều tài khoản. Chọn nhiều chiều giới hạn phù hợp với mô hình danh tính và chi phí của từng thao tác.

## 9. Ví dụ: upload archive để xử lý tài liệu

Giả sử người dùng tải lên một archive chứa tài liệu để ứng dụng trích xuất và lập chỉ mục. Luồng an toàn có thể được thiết kế như sau:

1. **Gateway:** xác thực request, giới hạn tốc độ, thời gian upload, tổng bytes và số kết nối đồng thời. Từ chối request có framing hoặc header không hợp lệ.
2. **Upload service:** parse multipart bằng parser chuẩn; giới hạn số part, kích thước từng part và tổng body. Tạo object key ngẫu nhiên do server sinh, lưu tệp vào vùng cách ly và gắn với tenant/user đã xác thực.
3. **Job creation:** chỉ tạo một job có giới hạn cho mỗi upload; lưu metadata do server quản lý và đưa message tối thiểu vào queue có giới hạn. Message có event ID và schema version.
4. **Worker:** kiểm tra message, quyền truy cập object và trạng thái job; tải tệp trong giới hạn; chạy archive parser trong sandbox có CPU, memory, thời gian và dung lượng tạm bị giới hạn.
5. **Extraction:** kiểm tra số entry, tổng bytes sau giải nén, kích thước mỗi entry, độ sâu archive và đường dẫn đã phân giải. Dừng ngay khi vượt ngân sách hoặc gặp cấu trúc không hợp lệ.
6. **Document parser:** chỉ xử lý loại file được cho phép, dùng thư viện cập nhật và giới hạn trang/object. Không chạy macro hoặc nội dung chủ động. Nếu cần chuyển đổi, dùng tiến trình riêng với quyền tối thiểu.
7. **Indexing:** giới hạn số tài liệu và tổng nội dung được trích xuất; tránh fan-out không giới hạn sang search hoặc dịch vụ khác.
8. **Cleanup và audit:** xóa file tạm, đánh dấu job thất bại theo mã lỗi không nhạy cảm, ghi nhận thời gian/kích thước/tài nguyên và giữ lại bằng chứng vận hành cần thiết.

Nếu archive vượt giới hạn, worker dừng xử lý và đánh dấu job không hợp lệ hoặc vượt quota. Không thử giải nén một phần rồi vẫn công bố kết quả như một bộ tài liệu hoàn chỉnh. Người dùng nhận thông báo phù hợp, còn log không chứa toàn bộ nội dung file hoặc dữ liệu nhạy cảm.

## 10. Xử lý lỗi và quan sát vận hành

Parser error và resource limit là sự kiện vận hành cần được đo lường. Nếu chỉ ghi một lỗi chung, đội vận hành khó phân biệt dữ liệu người dùng sai, bug trong ứng dụng, dependency lỗi hoặc hành vi gây DoS.

Nên ghi nhận có cấu trúc:

- Loại parser và phiên bản thư viện; loại định dạng và giai đoạn xử lý.
- Kích thước input, kích thước sau giải mã/giải nén, số trường/entry/page và thời gian xử lý.
- Loại giới hạn bị vượt, thời gian CPU, peak memory, queue wait và số lần retry.
- Caller/tenant theo định danh nội bộ phù hợp, request/job ID và kết quả xử lý.
- Tỷ lệ parse failure, timeout, worker crash, queue depth, rate-limit rejection và dependency saturation.

Không ghi raw payload, token, cookie, nội dung file hoặc dữ liệu cá nhân đầy đủ chỉ để chẩn đoán. Dùng sampling và phân quyền log để tránh một đợt input độc hại làm log tăng nhanh hoặc gây lộ dữ liệu. Tạo cảnh báo khi có thay đổi đột ngột về kích thước, tỷ lệ lỗi, thời gian parse, CPU/memory hoặc queue depth.

Lỗi trả cho client nên ổn định và không tiết lộ stack trace, đường dẫn nội bộ, tên thư viện hay chi tiết hệ thống. Phân biệt lỗi cú pháp, vượt giới hạn và lỗi hệ thống trong mã lỗi nội bộ để đội vận hành điều tra.

## 11. Threat modeling và kiểm thử

Khi đưa input parser/resource exhaustion vào threat model, hãy xác định:

- **Asset:** tính sẵn sàng của API, dữ liệu, worker pool, storage, queue, database và dịch vụ phụ thuộc.
- **Entry point:** HTTP request, webhook, import, upload, message queue, batch job, API nội bộ và tác vụ quản trị.
- **Parser và dependency:** parser nào chạy, phiên bản nào, có xử lý định dạng phức tạp hoặc gọi parser lồng nhau không.
- **Trust boundary:** proxy → origin, API → service, queue → worker, upload → file processor và service → dependency.
- **Abuse case:** input mơ hồ, sai cú pháp, quá sâu, quá lớn, tỷ lệ giải nén cao, regex tốn CPU, fan-out lớn, request đồng thời hoặc retry lặp.
- **Impact:** crash, memory/CPU exhaustion, queue backlog, connection pool exhaustion, lưu trữ đầy, xử lý sai dữ liệu hoặc bỏ qua kiểm soát ở lớp khác.
- **Mitigation:** parser nhất quán, schema, giới hạn nhiều tầng, timeout, quota, backpressure, sandbox, patch management và monitoring.

Kiểm thử cần bao gồm:

1. Input sai chuẩn, bị cắt giữa chừng, trường trùng lặp, encoding không hợp lệ và dữ liệu thừa.
2. Cấu trúc có độ sâu, số phần tử, chiều dài chuỗi hoặc số part sát và vượt ngưỡng.
3. Tệp có kích thước lớn, nhiều trang/frame/object, archive nhiều entry hoặc tỷ lệ giải nén cao trong môi trường kiểm thử được kiểm soát.
4. Request kéo dài, nhiều request đồng thời, queue đầy, dependency chậm, worker timeout và retry lặp.
5. Kiểm tra cancellation, cleanup file tạm, giải phóng connection và phục hồi worker sau lỗi parser.
6. Kiểm tra tính nhất quán giữa proxy, framework và service bằng bộ test giao thức; xác nhận các tầng từ chối cùng một input mơ hồ.
7. Kiểm tra cảnh báo và log không chứa raw secret hoặc payload nhạy cảm.

Fuzz testing có thể giúp tìm trường hợp parser chưa dự kiến, nhưng cần chạy trong môi trường cô lập với input corpus, giới hạn CPU/memory/time và cơ chế thu thập crash. Không fuzz trực tiếp hệ thống production. Khi cập nhật parser hoặc cấu hình, chạy lại regression test trên các trường hợp biên đã phát hiện.

## 12. Checklist thiết kế

- [ ] Đã liệt kê tất cả entry point và parser trong đường đi của dữ liệu.
- [ ] Các tầng proxy, HTTP server và framework thống nhất cách parse và từ chối input mơ hồ.
- [ ] Parser được duy trì, có quy trình theo dõi CVE và cập nhật bản vá.
- [ ] Có giới hạn request/header/body, độ sâu, số trường, số phần tử và chiều dài chuỗi.
- [ ] Có giới hạn dữ liệu sau giải mã/giải nén, số entry/page/frame/object và thời gian xử lý.
- [ ] Regex và thuật toán xử lý input có chi phí dự đoán được hoặc có timeout/giới hạn phù hợp.
- [ ] Worker, parser tệp và tiến trình chuyển đổi chạy với quyền tối thiểu, CPU/memory/time quota và sandbox phù hợp.
- [ ] Queue, concurrency, fan-out, retry, storage và dependency pool có giới hạn; có backpressure.
- [ ] Có rate limit/quota theo nguồn, user, tenant và loại tác vụ.
- [ ] Có cancellation, cleanup, idempotency và xử lý lỗi nhất quán.
- [ ] Log/metric ghi đủ để điều tra nhưng không lưu raw payload hoặc secret không cần thiết.
- [ ] Đã kiểm thử parser differential, input sai chuẩn, trường hợp biên, tải đồng thời và khả năng phục hồi.

Input phá vỡ parser hoặc làm quá tải tài nguyên là rủi ro xuyên suốt nhiều tầng của ứng dụng. Bảo vệ hiệu quả cần kết hợp parser nghiêm ngặt, schema rõ ràng, ngân sách tài nguyên có thể đo được, giới hạn concurrency, cách ly và quan sát vận hành. Mỗi boundary phải từ chối dữ liệu mơ hồ hoặc vượt ngân sách trước khi nó có thể tiêu thụ tài nguyên không kiểm soát hay làm thay đổi cách các thành phần phía sau hiểu dữ liệu.
