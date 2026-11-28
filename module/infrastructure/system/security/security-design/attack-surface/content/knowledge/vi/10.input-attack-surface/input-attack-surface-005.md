# File input

Chức năng tải lên, nhập hoặc xử lý tệp thường xuất hiện trong hồ sơ người dùng, hóa đơn, tài liệu, ảnh đại diện, báo cáo, dữ liệu nhập hàng loạt và tích hợp đối tác. Những chức năng này mở ra một bề mặt tấn công riêng: ứng dụng nhận dữ liệu nhị phân có thể do người dùng kiểm soát, lưu trữ nó, phân tích nội dung hoặc chuyển cho dịch vụ khác xử lý. Một tệp có vẻ hợp lệ về tên hoặc phần mở rộng vẫn có thể chứa nội dung độc hại, dữ liệu quá lớn, cấu trúc gây lỗi parser hoặc thông tin không thuộc quyền của người tải lên.

**File input** là mọi điểm mà hệ thống tiếp nhận, tham chiếu, nhập, tải lên hoặc xử lý tệp do người dùng, ứng dụng khác hay một quy trình tự động cung cấp. Phạm vi gồm form upload trên web/mobile, API multipart hoặc binary, import qua object storage, tệp đính kèm, xử lý archive, tài liệu được chuyển đổi và các luồng đồng bộ tệp từ bên thứ ba.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê file input giúp xác định nơi dữ liệu tệp đi vào, ai có thể gửi, tệp được kiểm tra ở đâu, lưu tại đâu, dịch vụ nào xử lý và ai có thể tải lại. Mục tiêu là giảm khả năng tệp không tin cậy dẫn tới thực thi mã, truy cập trái phép, rò rỉ dữ liệu, cạn tài nguyên hoặc di chuyển sang hệ thống khác.

## 1. File input là một phần của attack surface

File input không chỉ là nút chọn tệp trên giao diện. Một tệp có thể đi vào hệ thống qua nhiều đường:

- Form upload của ứng dụng web hoặc ứng dụng di động.
- REST API nhận multipart/form-data, binary body hoặc một object reference.
- API import dữ liệu CSV, JSON, XML, spreadsheet hoặc archive.
- Webhook hoặc tích hợp đối tác gửi tệp và metadata.
- Upload trực tiếp lên object storage bằng URL ký sẵn.
- Tác vụ đồng bộ từ cloud drive, SFTP, email hoặc hệ thống quản lý tài liệu.
- Tệp được tạo bởi một dịch vụ nội bộ rồi chuyển sang worker khác.
- Chức năng tải tệp từ URL do người dùng cung cấp.

Mỗi đường có thể đi qua các thành phần và ranh giới tin cậy khác nhau. Ví dụ, upload trực tiếp lên object storage có thể bỏ qua API gateway sau khi client nhận URL ký sẵn; một worker xử lý archive có thể chạy với quyền truy cập rộng hơn dịch vụ nhận tệp; một endpoint tải tệp có thể trả dữ liệu của tenant khác nếu thiếu kiểm tra quyền trên object.

Khi kiểm kê, cần ghi nhận cả điểm nhận tệp và các bước xử lý sau đó. Một API upload an toàn ở lớp đầu vào vẫn có thể tạo rủi ro nếu tệp được giải nén trong thư mục công khai, được trình duyệt render trực tiếp hoặc được parser xử lý với quyền quá rộng.

## 2. Xác định các loại file input

Phân loại theo mục đích giúp xác định kiểu dữ liệu, kiểm soát và mức rủi ro phù hợp.

| Loại chức năng | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Tệp người dùng tải lên | Ảnh đại diện, hồ sơ, tài liệu đính kèm | Nội dung độc hại, dữ liệu cá nhân, quyền truy cập |
| Tệp nghiệp vụ | Hóa đơn, hợp đồng, chứng từ, báo cáo | Dữ liệu nhạy cảm, lưu giữ, tính toàn vẹn |
| Import dữ liệu | CSV, JSON, XML, XLSX | Parser, công thức, dữ liệu lớn, sai lệch schema |
| Archive | ZIP, TAR hoặc định dạng nén khác | Archive traversal, file lồng nhau, decompression bomb |
| Media | Ảnh, âm thanh, video | Parser codec, metadata, kích thước và thời gian xử lý |
| Tệp thực thi hoặc package | Script, installer, plugin, package | Thực thi mã, nguồn cung ứng và chữ ký |
| Tệp từ đối tác | Báo cáo, feed dữ liệu, chứng từ | Danh tính nguồn gửi, tính toàn vẹn và trách nhiệm hai bên |
| Tệp nhập từ URL | Tài liệu từ một địa chỉ do người dùng cung cấp | SSRF, redirect, DNS và truy cập mạng nội bộ |
| Tệp tạo nội bộ | Export, thumbnail, bản chuyển đổi | Quyền worker, dữ liệu nguồn và rò rỉ qua URL |

Không nên cho phép mọi định dạng chỉ vì hệ thống có thể lưu chúng. Mỗi chức năng cần xác định danh sách định dạng cần thiết, mục đích sử dụng và nơi tệp sẽ được xử lý.

## 3. Lập bản đồ luồng tệp và ranh giới tin cậy

Một luồng file input thường có các bước: client chọn tệp, API nhận metadata và nội dung, hệ thống xác thực danh tính, kiểm tra chính sách, lưu tạm, quét, xử lý, lưu chính thức và cấp quyền tải xuống.

~~~~mermaid
flowchart LR
    U["Người dùng / hệ thống đối tác"] --> G["API Gateway / Upload API"]
    G --> V["Xác thực và kiểm tra chính sách"]
    V --> T["Vùng lưu tạm / quarantine"]
    T --> S["Quét malware và kiểm tra định dạng"]
    S --> P["Worker xử lý trong môi trường giới hạn"]
    P --> O["Object storage chính thức"]
    O --> D["Download API / URL ký sẵn"]
    D --> U
    S -. "Tệp bị từ chối" .-> Q["Cách ly và xử lý sự cố"]
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class U external
    class G,V,T,S,P,O,D,Q internal
~~~~

Sơ đồ là mô hình tham khảo. Với mỗi hệ thống thực tế, cần thay bằng gateway, bucket, worker, scanner và dịch vụ đúng tên; xác định dữ liệu đi qua mạng nào, danh tính nào được sử dụng và nơi nào có thể truy cập nội dung thô.

Các câu hỏi quan trọng:

1. Ai được phép tải tệp lên và thay mặt tài khoản hoặc tenant nào?
2. Tệp đi qua API hay được tải trực tiếp lên storage?
3. Metadata và nội dung được kiểm tra ở đâu?
4. Tệp ở trạng thái pending, quarantined, approved hay rejected?
5. Worker xử lý tệp có quyền truy cập những tài nguyên nào?
6. Tệp gốc, bản chuyển đổi và bản preview được lưu ở đâu?
7. Ai được phép xem, tải, chia sẻ hoặc xóa từng tệp?
8. Tệp bị từ chối, lỗi hoặc hết hạn được xử lý như thế nào?

## 4. Kiểm kê endpoint và hợp đồng upload

Mỗi điểm nhận tệp cần một bản ghi inventory riêng hoặc liên kết rõ với endpoint nghiệp vụ.

| Trường | Nội dung cần ghi |
|---|---|
| File input ID | Mã định danh ổn định |
| Endpoint/entry point | Host, path, method, storage upload hoặc nguồn nhập |
| Application/service | Ứng dụng và thành phần sở hữu |
| Environment | Production, staging, test hoặc lab |
| Caller | Người dùng, tenant, đối tác, workload hoặc job |
| Purpose | Ảnh, tài liệu, import, media, package hoặc loại khác |
| Allowed formats | Định dạng và phiên bản được chấp nhận |
| Size/complexity limits | Giới hạn byte, số tệp, số trang, độ dài media, số entry hoặc độ sâu |
| Validation | Extension, MIME, signature, schema và parser checks |
| Scanning | Malware scanning, CDR, sandbox hoặc kiểm tra bổ sung |
| Storage | Bucket, container, vùng quarantine và chính sách mã hóa |
| Processing | Worker, parser, converter, queue và quyền workload |
| Access policy | Owner, tenant, người được chia sẻ và điều kiện download |
| Retention | Thời hạn lưu, xóa và xử lý bản sao |
| Monitoring | Log, metric, cảnh báo và audit event |
| Owner/evidence | Nhóm chịu trách nhiệm, nguồn cấu hình và lần xác minh |

Phân biệt upload endpoint với download endpoint. Chúng có cùng một đối tượng tệp nhưng khác hướng dữ liệu, quyền và tác động. Tương tự, URL ký sẵn để upload và URL ký sẵn để download phải được ghi thành các chức năng riêng, với quyền, method, object key và thời hạn riêng.

## 5. Xác thực định dạng tệp nhiều lớp

Không có một tín hiệu đơn lẻ đủ để xác định một tệp an toàn. Phần mở rộng, Content-Type và file signature đều có thể sai lệch hoặc bị giả mạo. Nên kiểm tra nhiều lớp, phù hợp với mục đích sử dụng.

### 5.1. Phần mở rộng (extension)

Extension giúp xác định định dạng dự kiến và áp dụng chính sách cho người dùng. Ví dụ, chức năng ảnh đại diện có thể chỉ nhận một số định dạng ảnh đã hỗ trợ.

Kiểm soát cần có:

- Dùng allowlist phần mở rộng theo từng chức năng.
- Chuẩn hóa tên và extension theo quy tắc rõ ràng.
- Xử lý đúng chữ hoa/chữ thường, nhiều dấu chấm và tên có ký tự Unicode.
- Không cho phép extension không cần thiết hoặc định dạng thực thi nếu chức năng không yêu cầu.
- Không dùng extension làm bằng chứng duy nhất về nội dung tệp.

Một tệp có tên kết thúc bằng .jpg không nhất thiết là ảnh JPEG. Có thể đổi tên một tệp khác hoặc tạo nội dung hỗn hợp. Extension chỉ là một tín hiệu chính sách.

### 5.2. MIME type và Content-Type

Content-Type do client gửi có thể giúp chọn parser hoặc xử lý request, nhưng không đáng tin nếu không được xác minh. Một client có thể khai báo một loại MIME trong khi nội dung thực tế thuộc định dạng khác.

Nên:

- Kiểm tra MIME dự kiến với loại tệp được phép.
- Không chỉ dựa vào header do client cung cấp.
- Dùng bộ nhận diện nội dung phía server nếu phù hợp.
- Không chuyển MIME không tin cậy trực tiếp sang response download.
- Tránh dùng Content-Type tùy ý để render tệp trong cùng origin với ứng dụng.

### 5.3. File signature và cấu trúc

File signature (magic bytes) là các byte đặc trưng thường xuất hiện ở đầu hoặc vị trí quy định của một định dạng. Nó giúp nhận diện loại tệp thực tế tốt hơn extension đơn lẻ, nhưng không chứng minh tệp là vô hại.

Sau khi nhận diện signature, parser vẫn cần kiểm tra cấu trúc và giới hạn. Một tệp có header đúng vẫn có thể chứa cấu trúc hỏng, dữ liệu bất thường, nội dung nhúng hoặc khai thác lỗ hổng parser.

### 5.4. Kiểm tra schema theo mục đích

Với CSV, JSON, XML hoặc spreadsheet, cần xác minh schema, encoding, số cột, kiểu dữ liệu, số hàng, tên sheet, công thức và giới hạn xử lý. Với ảnh hoặc video, cần xác minh cấu trúc container, codec, kích thước và thời lượng theo nhu cầu. Với PDF hoặc tài liệu văn phòng, cần xem xét macro, object nhúng, liên kết ngoài và tính năng không cần thiết.

Chỉ chấp nhận phần cấu trúc mà chức năng thực sự sử dụng. Nếu import chỉ cần một số cột, không nên xử lý hoặc lưu mọi trường bổ sung trong tệp.

## 6. Kiểm soát tên tệp và đường dẫn

Tên tệp do người dùng cung cấp là dữ liệu không tin cậy. Nếu sử dụng trực tiếp tên này làm đường dẫn lưu, có thể phát sinh ghi đè, truy cập sai thư mục, xung đột tên hoặc lộ thông tin hệ thống.

Các nguyên tắc:

- Tạo storage key hoặc tên lưu nội bộ ngẫu nhiên, không dùng tên người dùng làm đường dẫn vật lý.
- Giữ tên gốc dưới dạng metadata đã được chuẩn hóa nếu cần hiển thị.
- Loại bỏ hoặc mã hóa ký tự điều khiển và ký tự không phù hợp.
- Không nối tên tệp trực tiếp vào đường dẫn filesystem.
- Dùng thư mục hoặc object key cố định do server quản lý.
- Kiểm tra quyền truy cập ở tầng ứng dụng trước khi đọc hoặc ghi object.
- Ngăn ghi đè tệp của người dùng hoặc tenant khác.
- Không để tệp được upload trở thành file thực thi trong thư mục phục vụ web.

Khi giải nén archive, không tin đường dẫn nội bộ của entry. Chỉ cho phép ghi vào vùng đích đã xác định, chuẩn hóa đường dẫn và từ chối entry cố gắng thoát khỏi thư mục được phép. Cần xử lý cả separator khác nhau, tên tuyệt đối, đường dẫn tương đối, ký tự Unicode và liên kết tượng trưng theo chính sách của nền tảng.

## 7. Giới hạn kích thước và độ phức tạp

Giới hạn dung lượng tệp đơn lẻ là cần thiết nhưng chưa đủ. Một tệp nhỏ có thể yêu cầu thời gian xử lý lớn, chứa hàng triệu entry, nhiều trang, cấu trúc lồng sâu hoặc mở rộng thành dữ liệu rất lớn sau giải nén.

Các giới hạn nên cân nhắc:

- Số tệp trong một request hoặc một phiên upload.
- Kích thước từng tệp và tổng kích thước request.
- Số phần, số dòng, số sheet hoặc số trang.
- Số entry archive và tổng kích thước sau giải nén.
- Độ sâu archive lồng nhau.
- Kích thước ảnh sau decode và số pixel.
- Thời lượng media và số frame cần xử lý.
- Độ sâu cấu trúc JSON/XML và số node.
- Thời gian CPU, memory, disk, network và timeout của parser.
- Số tác vụ xử lý đồng thời trên mỗi user hoặc tenant.

### Decompression bomb và archive bomb

Một archive có thể rất nhỏ khi truyền nhưng mở rộng thành dữ liệu rất lớn. Nếu hệ thống giải nén không giới hạn, worker có thể cạn disk, memory hoặc CPU.

Biện pháp:

- Giới hạn tổng kích thước sau giải nén, không chỉ kích thước archive.
- Giới hạn số entry và độ sâu lồng nhau.
- Theo dõi tỷ lệ giữa kích thước nén và kích thước giải nén.
- Đặt timeout và giới hạn tài nguyên cho worker.
- Không giải nén vào vùng công khai hoặc filesystem có quyền rộng.
- Dừng xử lý khi vượt ngưỡng và ghi nhận lý do từ chối.

Ngưỡng cụ thể cần dựa trên chức năng và năng lực hệ thống. Không dùng một giới hạn chung cho ảnh đại diện, video, import dữ liệu và tài liệu lưu trữ dài hạn.

## 8. Quét malware và xử lý nội dung không tin cậy

Tệp được chấp nhận về định dạng vẫn có thể chứa malware, macro, script, nội dung nhúng hoặc dữ liệu kích hoạt lỗi trong parser. Với loại tệp và mức rủi ro phù hợp, cần quét trước khi cho phép sử dụng.

Các lớp kiểm soát có thể gồm:

- Antivirus hoặc malware scanning cập nhật chữ ký.
- Phân tích heuristic hoặc reputation khi được hỗ trợ.
- Sandbox để mở tệp trong môi trường cô lập.
- Content Disarm and Reconstruction (CDR) để loại bỏ nội dung chủ động và tạo bản sạch cho một số loại tài liệu.
- Kiểm tra macro, script, embedded object và liên kết ngoài.
- Xác minh chữ ký số hoặc nguồn phát hành với package và tài liệu cần tính toàn vẹn.

Kết quả scan nên có trạng thái rõ: pending, clean, suspicious, malicious, failed hoặc unsupported. Không nên coi lỗi scanner hay timeout là clean. Với tệp chưa được kiểm tra, giữ ở quarantine hoặc hạn chế truy cập cho tới khi có quyết định theo chính sách.

CDR có thể thay đổi nội dung hoặc làm mất tính năng của tài liệu. Cần giữ bản gốc trong vùng được bảo vệ nếu yêu cầu pháp lý/nghiệp vụ cần, ghi quan hệ giữa bản gốc và bản đã xử lý, đồng thời cho người dùng biết bản nào được cung cấp.

## 9. Lưu trữ an toàn

Vị trí lưu tệp ảnh hưởng trực tiếp tới khả năng thực thi, truy cập và rò rỉ dữ liệu.

### Tách vùng lưu

- Lưu tệp upload thô trong vùng quarantine riêng.
- Chỉ chuyển sang vùng lưu chính thức sau khi hoàn tất kiểm tra cần thiết.
- Lưu ngoài web root hoặc trong object storage không public mặc định.
- Tách bucket/container theo môi trường, tenant hoặc mức nhạy cảm khi phù hợp.
- Không cho phép public listing hoặc truy cập anonymous nếu chức năng không yêu cầu.
- Dùng encryption at rest và TLS khi truyền theo chính sách dữ liệu.
- Áp dụng retention, versioning và lifecycle policy phù hợp.

### Storage key và metadata

Server nên tạo object key không thể đoán dễ dàng và không chứa dữ liệu nhạy cảm. Tên gốc, owner, tenant, MIME đã xác minh, kích thước, hash và trạng thái scan được lưu trong metadata hoặc database có kiểm soát.

Không dùng tính khó đoán của object key thay cho authorization. Người dùng không được phép đọc object chỉ vì họ biết URL hoặc ID. Mọi thao tác download, preview, share và delete cần kiểm tra quyền phía server.

### Integrity và checksum

Có thể dùng hash để phát hiện thay đổi ngoài dự kiến, đối chiếu bản upload và bản lưu, hoặc xác định tệp trùng lặp theo chính sách. Hash không chứng minh nội dung an toàn và không thay thế chữ ký số khi cần xác thực nguồn phát hành.

## 10. Kiểm soát truy cập và tải xuống

Upload và download là hai hướng quyền khác nhau. Người dùng được phép tải tệp lên không đồng nghĩa với việc mọi người trong tổ chức đều được xem tệp đó.

Kiểm tra:

- Tệp thuộc user, tenant, dự án hoặc hồ sơ nào?
- Ai được xem metadata và ai được tải nội dung?
- Quyền chia sẻ có thể được cấp ra ngoài tổ chức không?
- Link tải có hết hạn, giới hạn số lần hoặc gắn với danh tính không?
- Người dùng có thể đoán ID để truy cập tệp của người khác không?
- Tệp đã bị xóa, cách ly hoặc thu hồi quyền thì link cũ còn hoạt động không?
- Preview, thumbnail và bản chuyển đổi có cùng quyền với bản gốc không?

### URL ký sẵn (pre-signed URL)

URL ký sẵn có thể cho phép client upload hoặc download trực tiếp với object storage mà không cần gửi nội dung qua API. Cách này giảm tải cho ứng dụng nhưng tạo thêm điểm kiểm soát:

- URL phải có thời hạn ngắn phù hợp với thao tác.
- Giới hạn đúng object key, method, content length và header cần thiết.
- Không cho client tự chọn bucket hoặc object key tùy ý.
- Không tái sử dụng URL upload như URL download.
- Không ghi URL đầy đủ vào log hoặc analytics nếu nó chứa chữ ký.
- Xác minh upload hoàn tất và scan object trước khi công bố hoặc xử lý.
- Có quy trình xóa object tạm nếu client không hoàn tất upload.

URL ký sẵn là một credential dạng bearer trong thời hạn hiệu lực. Ai có URL có thể thực hiện thao tác mà chữ ký cho phép, vì vậy cần bảo vệ và thu hồi bằng cách phù hợp với nền tảng.

## 11. Phục vụ tệp an toàn qua trình duyệt

Tệp do người dùng upload có thể được mở hoặc render trong trình duyệt. Nếu nội dung được phục vụ cùng origin với ứng dụng, một số loại nội dung chủ động có thể tạo nguy cơ thực thi script hoặc truy cập phiên tùy cách trình duyệt xử lý.

Biện pháp:

- Phục vụ nội dung không tin cậy từ origin riêng biệt khi phù hợp.
- Dùng Content-Type đã xác minh, không sao chép mù quáng MIME do client khai báo.
- Đặt X-Content-Type-Options: nosniff cho phản hồi phù hợp.
- Dùng Content-Disposition: attachment khi muốn buộc tải xuống thay vì render inline.
- Áp dụng CSP hoặc sandbox cho luồng preview cần render nội dung phức tạp.
- Không nhúng HTML/SVG không tin cậy trực tiếp vào trang ứng dụng.
- Kiểm soát tên tệp khi tạo header Content-Disposition để tránh header injection.
- Không cho phép trình duyệt suy diễn loại nội dung từ dữ liệu không đáng tin.

SVG, HTML, XML và một số định dạng tài liệu có thể chứa nội dung chủ động hoặc tham chiếu tài nguyên ngoài. Chỉ cho phép inline preview khi có chính sách xử lý rõ, cách ly origin và kiểm tra phù hợp.

## 12. Parser và worker xử lý tệp

Parser, thumbnail generator, OCR, antivirus, document converter và archive extractor đều xử lý dữ liệu không tin cậy. Lỗ hổng trong các thành phần này có thể biến một file input thành điểm thực thi mã hoặc truy cập tài nguyên nội bộ.

Thiết kế worker an toàn:

- Chạy với user không đặc quyền và quyền tối thiểu.
- Cô lập process hoặc container theo workload.
- Không gắn filesystem nhạy cảm hoặc socket quản trị nếu không cần.
- Hạn chế network egress; worker xử lý tệp không nên tự do truy cập Internet hoặc mạng quản trị.
- Đặt CPU, memory, disk, process và thời gian tối đa.
- Dùng thư viện parser được hỗ trợ và cập nhật.
- Không chạy macro, script hoặc embedded content khi không có nhu cầu đã được phê duyệt.
- Ghi nhận phiên bản parser, scanner và cấu hình xử lý.
- Làm sạch thư mục tạm sau thành công, thất bại hoặc timeout.
- Không đưa nội dung tệp trực tiếp vào lệnh shell hoặc câu lệnh hệ thống.

Nếu cần gọi công cụ hệ điều hành, truyền đối số theo API an toàn, dùng đường dẫn do server tạo và tránh shell interpolation. Không cho tên tệp hoặc metadata do người dùng kiểm soát trở thành một phần của câu lệnh thực thi.

## 13. Xử lý import dữ liệu

CSV, spreadsheet, JSON và XML thường được dùng để nhập dữ liệu hàng loạt. Ngoài rủi ro parser, dữ liệu import có thể làm thay đổi nhiều bản ghi hoặc kích hoạt hành động nghiệp vụ.

### CSV và spreadsheet

- Giới hạn số hàng, cột, sheet và kích thước.
- Xác minh header và schema; từ chối cột ngoài hợp đồng nếu không cần.
- Kiểm tra kiểu dữ liệu, encoding, ngày tháng, số và giá trị bắt buộc.
- Không thực thi macro hoặc công thức trong quá trình import.
- Chú ý formula injection khi dữ liệu được xuất lại sang CSV/spreadsheet cho người khác mở.
- Hiển thị preview và số bản ghi sẽ được thay đổi trước khi commit khi nghiệp vụ cần.
- Hỗ trợ dry-run hoặc staging để phát hiện lỗi trước khi ghi dữ liệu thật.
- Ghi nhận người tải, file ID, phiên bản schema và kết quả từng batch.

### JSON và XML

- Dùng schema hoặc contract version rõ ràng.
- Giới hạn độ sâu, số node, kích thước string và số phần tử.
- Với XML, tắt external entity và các tính năng parser không cần thiết để tránh truy cập tài nguyên ngoài ý muốn.
- Không tự động gọi URL hoặc tham chiếu bên ngoài được khai báo trong dữ liệu.
- Kiểm tra quan hệ và quyền của từng đối tượng trước khi import.

### Tính toàn vẹn của import

Một file import có thể hợp lệ về cấu trúc nhưng chứa dữ liệu không được phép thay đổi. Cần áp dụng authorization trên từng record hoặc phạm vi dữ liệu, kiểm tra quy tắc nghiệp vụ, chống duplicate và có cơ chế rollback hoặc xử lý lỗi từng phần.

## 14. Nhập tệp từ URL và nguồn bên ngoài

Một số chức năng cho phép người dùng nhập URL để server tải tài liệu. Đây là một file input đặc biệt vì server chủ động tạo kết nối mạng dựa trên dữ liệu do caller cung cấp. Nếu không kiểm soát, chức năng có thể trở thành đường SSRF tới dịch vụ nội bộ hoặc metadata endpoint.

Nếu nghiệp vụ thực sự cần tải tệp từ URL:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Ưu tiên allowlist domain hoặc nhà cung cấp đã xác minh.
- Chặn địa chỉ loopback, private, link-local, multicast và vùng địa chỉ đặc biệt theo chính sách.
- Kiểm tra DNS resolution và địa chỉ đích trước khi kết nối; cân nhắc DNS rebinding.
- Xử lý redirect có giới hạn và xác minh lại từng đích sau redirect.
- Không chuyển tiếp cookie, Authorization header hoặc credential nội bộ.
- Giới hạn kích thước, thời gian, số redirect và tốc độ tải.
- Hạn chế egress của worker ở tầng mạng.
- Lưu nguồn URL, thời điểm và kết quả xác minh nhưng không ghi thông tin xác thực nhúng trong URL.

Không dựa riêng vào kiểm tra chuỗi hostname. DNS có thể trả nhiều địa chỉ và thay đổi theo thời gian; proxy, redirect hoặc resolver có thể đưa request tới một địa chỉ khác. Kiểm soát mạng egress là lớp bảo vệ bổ sung quan trọng.

## 15. Trạng thái xử lý và quy trình quarantine

Tệp nên có trạng thái vòng đời rõ ràng để các thành phần không vô tình sử dụng nội dung chưa được kiểm tra.

| Trạng thái | Ý nghĩa | Quyền xử lý |
|---|---|---|
| Initiated | Upload được tạo nhưng chưa có nội dung hoàn chỉnh | Chỉ chủ thể được phép tiếp tục upload |
| Uploaded | Nội dung đã nhận đủ, đang chờ kiểm tra | Chưa công bố hoặc xử lý nghiệp vụ |
| Quarantined | Tệp bị cách ly để scan hoặc điều tra | Chỉ scanner/nhóm được cấp quyền truy cập |
| Scanning | Đang kiểm tra định dạng, malware hoặc policy | Hạn chế download và xử lý tiếp |
| Approved | Đã vượt qua các kiểm tra bắt buộc | Có thể chuyển sang vùng lưu chính thức |
| Rejected | Không đáp ứng chính sách hoặc có dấu hiệu độc hại | Không cho sử dụng; giữ bằng chứng theo quy định |
| Processing | Worker đang tạo bản chuyển đổi hoặc import | Giới hạn quyền và tài nguyên |
| Failed | Xử lý thất bại hoặc không thể xác minh | Không tự động coi là clean |
| Expired | Upload tạm hoặc link đã hết hạn | Dọn dẹp theo lifecycle policy |
| Deleted | Đã xóa theo chính sách | Kiểm tra bản sao và quyền truy cập tồn dư |

Chỉ chuyển tệp sang trạng thái Approved khi các kiểm tra bắt buộc hoàn tất. Nếu scanner không khả dụng, hệ thống cần có chính sách rõ: giữ quarantine, từ chối hoặc cho phép ngoại lệ có phê duyệt và thời hạn. Không tự động bỏ qua scan chỉ để tăng tính sẵn sàng.

## 16. Quyền, tenant isolation và chia sẻ tệp

Tệp thường gắn với một chủ sở hữu và phạm vi dữ liệu. Cần kiểm tra quyền tại mọi thao tác:

- Tạo upload session.
- Gửi nội dung hoặc hoàn tất upload.
- Xem metadata, preview hoặc trạng thái scan.
- Tải xuống bản gốc và bản chuyển đổi.
- Chia sẻ với người dùng hoặc hệ thống khác.
- Đổi tên, di chuyển, thay thế hoặc xóa.
- Tạo URL ký sẵn.

Không tin file ID do client cung cấp như bằng chứng quyền. Server cần tra owner và tenant từ metadata đáng tin cậy, rồi xác minh caller có quyền trên object. Tệp được chia sẻ phải có chính sách người nhận, thời hạn, khả năng thu hồi và audit.

Với multi-tenant storage, tránh để bucket policy hoặc object key cho phép một tenant liệt kê hoặc đọc object của tenant khác. Kiểm tra cả thumbnail, preview, OCR output, export và bản sao tạm vì chúng có thể mang cùng dữ liệu nhạy cảm như tệp gốc.

## 17. Logging, monitoring và audit

File input cần quan sát được từ lúc bắt đầu upload tới khi xóa hoặc hết hạn. Log nên giúp trả lời ai tải tệp nào, qua endpoint nào, kết quả kiểm tra ra sao và worker nào xử lý.

Các trường hữu ích:

- File input ID và object ID nội bộ.
- Identity ID, tenant ID và client/app đã khởi tạo.
- Endpoint, môi trường và nguồn upload.
- Kích thước, loại nội dung đã xác minh và hash nếu phù hợp.
- Thời điểm upload, scan, processing, approval, rejection và deletion.
- Scanner/parser version và trạng thái kiểm tra.
- Worker/job ID, thời gian xử lý và tài nguyên tiêu thụ.
- Kết quả policy, lý do từ chối và correlation ID.
- Người phê duyệt ngoại lệ hoặc hành động thủ công.

Không ghi nội dung tệp, token, URL ký sẵn đầy đủ hoặc dữ liệu cá nhân nhạy cảm vào log thông thường. Log cần có quyền truy cập và thời hạn lưu phù hợp.

### Cảnh báo nên có

- Upload tăng đột biến theo user, tenant, IP hoặc endpoint.
- Tệp vượt ngưỡng kích thước hoặc độ phức tạp.
- Scanner timeout, lỗi hoặc không thể phân tích định dạng.
- Tỷ lệ tệp bị từ chối tăng bất thường.
- Worker có CPU, memory, disk hoặc thời gian xử lý bất thường.
- Tệp được tải xuống trước khi được approved.
- Một danh tính đọc hoặc chia sẻ nhiều tệp ngoài hành vi thông thường.
- URL ký sẵn bị sử dụng sau khi upload đã hết hạn hoặc object đã bị thu hồi.
- Tệp được truy cập qua đường dẫn trực tiếp không đi qua authorization.

## 18. Ưu tiên xử lý rủi ro file input

Không phải mọi chức năng upload có cùng mức rủi ro. Ưu tiên dựa trên khả năng tiếp cận, dữ liệu, loại parser, quyền worker và tác động nếu xử lý sai.

| Tình huống | Rủi ro chính | Hướng xử lý |
|---|---|---|
| Upload tài liệu công khai, được render cùng origin | Nội dung chủ động có thể ảnh hưởng trình duyệt hoặc phiên | Tách origin, xác minh MIME, attachment hoặc sandbox preview |
| Import archive không giới hạn | Cạn tài nguyên hoặc ghi tệp ngoài thư mục dự kiến | Giới hạn giải nén, số entry, path và worker resource |
| Upload CSV thay đổi dữ liệu hàng loạt | Sai lệch nghiệp vụ hoặc sửa record ngoài quyền | Schema, preview, dry-run, authorization và rollback |
| Tệp được lưu trong web root | Có thể bị truy cập hoặc thực thi ngoài dự kiến | Lưu ngoài web root/object storage riêng và kiểm soát download |
| URL import do người dùng cung cấp | SSRF tới tài nguyên nội bộ | Allowlist, DNS/redirect validation và egress control |
| URL ký sẵn không giới hạn object | Upload hoặc download object ngoài phạm vi | Scope object, method, size, expiry và xác minh owner |
| Scanner lỗi nhưng tệp vẫn được phát hành | Nội dung chưa được kiểm tra được sử dụng | Fail-safe theo policy, quarantine và cảnh báo |
| Worker có quyền cloud rộng | Tệp độc hại có thể tác động nhiều tài nguyên | Workload identity riêng, least privilege và sandbox |
| Download chỉ dựa vào file ID | Truy cập chéo user hoặc tenant | Object-level authorization ở server |
| Tệp tồn tại lâu sau khi hết mục đích | Dữ liệu nhạy cảm bị lưu giữ quá mức | Retention, lifecycle, xóa bản sao và audit |

Khi phát hiện vấn đề, ghi rõ endpoint, loại tệp, luồng xử lý, owner, bằng chứng, mức độ ảnh hưởng và tiêu chí hoàn tất. Không kết luận một tệp an toàn chỉ vì nó qua được một lớp kiểm tra.

## 19. Kiểm thử file input có kiểm soát

Kiểm thử chỉ thực hiện trên endpoint, tenant, tài khoản, loại tệp và môi trường được phê duyệt. Dùng tệp thử vô hại, dữ liệu giả lập và giới hạn kích thước đã thống nhất. Không tải malware thật, tệp phá hoại hoặc dữ liệu của người khác lên hệ thống production.

Các bước xác minh:

1. Đối chiếu endpoint và phương thức upload với inventory/API specification.
2. Xác minh authentication, authorization và tenant binding.
3. Kiểm tra extension, MIME và file signature có được đối chiếu ở server không.
4. Kiểm tra định dạng không được phép bị từ chối rõ ràng.
5. Kiểm tra giới hạn kích thước, số lượng, archive entry và thời gian xử lý bằng dữ liệu thử an toàn.
6. Xác minh tệp mới upload ở trạng thái quarantine/pending cho tới khi scan hoàn tất.
7. Kiểm tra scanner timeout hoặc lỗi không bị coi là clean.
8. Xác minh tên tệp không thể ghi đè hoặc điều hướng ra ngoài vùng lưu.
9. Kiểm tra quyền download, preview, share và delete giữa các user/tenant thử.
10. Xác minh URL ký sẵn có đúng method, object, giới hạn và thời hạn.
11. Kiểm tra worker chạy với quyền và tài nguyên giới hạn.
12. Đối chiếu log, audit event, retention và cleanup sau thất bại.

Với import dữ liệu, dùng bản ghi giả lập để kiểm tra schema, quyền trên từng record, duplicate, dry-run và rollback. Với URL import, chỉ dùng máy chủ thử nghiệm do tổ chức kiểm soát và các đích đã nằm trong phạm vi.

### Tiêu chí hoàn tất

- Mọi file input đã được gắn owner, mục đích và môi trường.
- Định dạng và giới hạn được thực thi phía server.
- Tệp chưa scan không thể được công bố hoặc xử lý ngoài chính sách.
- Storage không public mặc định và không thực thi nội dung upload.
- Download, preview và share có authorization theo object/tenant.
- Parser và worker có giới hạn tài nguyên, quyền và network.
- Lỗi scan hoặc xử lý có trạng thái rõ, cảnh báo và cleanup.
- Log có thể truy nguyên nhưng không làm lộ nội dung hoặc credential.

## 20. Quản lý vòng đời và retention

Tệp có thể chứa dữ liệu cá nhân, tài chính, hợp đồng hoặc bí mật nghiệp vụ. Lưu giữ vô thời hạn làm tăng tác động khi tài khoản hoặc storage bị xâm nhập.

Chính sách vòng đời cần xác định:

- Mục đích và căn cứ lưu giữ.
- Thời hạn cho tệp gốc, bản preview, thumbnail, OCR output và bản chuyển đổi.
- Thời gian lưu trong quarantine và vùng tạm.
- Xử lý tệp bị từ chối hoặc upload dở dang.
- Quy trình xóa object, metadata, cache và bản sao.
- Cách xử lý backup và versioning theo yêu cầu retention.
- Quy trình legal hold nếu có nghĩa vụ lưu giữ.
- Bằng chứng xóa và owner phê duyệt.

Khi người dùng xóa tệp, cần xác định thao tác là xóa mềm hay xóa thực, các URL ký sẵn còn hiệu lực bao lâu và bản sao được tạo bởi worker có bị xóa theo không. Không nên để preview hoặc export tồn tại lâu hơn bản gốc nếu chúng chứa cùng dữ liệu nhạy cảm mà không có lý do.

## 21. Ví dụ áp dụng: upload hóa đơn cho hệ thống mua hàng

Một ứng dụng mua hàng cho phép nhân viên tải hóa đơn PDF hoặc ảnh hóa đơn lên hồ sơ đề nghị thanh toán. Tệp được upload qua API, lưu vào vùng tạm, quét, chuyển qua OCR để trích xuất số hóa đơn và tổng tiền, sau đó lưu trong object storage riêng của tenant.

Nhóm lập bản đồ luồng và phát hiện các điểm cần kiểm soát:

| Thành phần | Dữ liệu/hành động | Kiểm soát |
|---|---|---|
| Upload API | Nhận PDF/JPEG/PNG theo hồ sơ | Authentication, tenant authorization, allowlist, size limit |
| Quarantine storage | Lưu bản gốc chưa duyệt | Private bucket, encryption, lifecycle và access policy |
| Scanner | Kiểm tra malware và loại nội dung | Trạng thái rõ, timeout và không fail-open ngoài policy |
| OCR worker | Trích xuất dữ liệu hóa đơn | Container cô lập, quyền đọc đúng object, CPU/memory/time limit |
| Validation service | Kiểm tra schema, số tiền và nhà cung cấp | Business validation và kiểm tra record thuộc tenant |
| Final storage | Lưu bản được chấp nhận | Object key do server tạo, quyền truy cập theo hồ sơ |
| Download API | Cấp quyền xem/tải hóa đơn | Object-level authorization và URL ký sẵn thời hạn ngắn |

Trong rà soát, nhóm nhận thấy API chỉ kiểm tra phần mở rộng PDF và tin Content-Type do client gửi. Họ bổ sung nhận diện nội dung phía server, giới hạn trang và kích thước, giữ tệp ở quarantine cho tới khi scan hoàn tất. OCR worker trước đó có quyền đọc toàn bộ bucket; nhóm chuyển sang workload identity chỉ đọc vùng tệp đã được phân công. Download API cũng được cập nhật để xác minh hồ sơ thuộc tenant của caller trước khi cấp URL ký sẵn.

Kiểm thử dùng tệp mẫu không chứa nội dung độc hại, tài khoản thử thuộc hai tenant riêng và một số trường hợp định dạng không hợp lệ. Nhóm xác nhận tệp chưa duyệt không thể tải xuống, user tenant A không truy cập được tệp tenant B, worker không thể đọc object ngoài scope và tệp tạm được dọn sau khi hết hạn. Inventory ghi lại owner, policy, trạng thái scan, storage và bằng chứng kiểm tra.

## 22. Danh sách tự kiểm tra

Trước khi coi file input đã được quản lý, hãy kiểm tra:

1. Đã liệt kê mọi đường nhận tệp: web, mobile, API, object storage, import, webhook và URL fetch chưa?
2. Mỗi điểm nhận có owner, mục đích, caller, môi trường và dữ liệu được xử lý chưa?
3. Extension, MIME, signature và cấu trúc có được xác minh nhiều lớp ở server không?
4. Tên tệp và đường dẫn có được tách khỏi storage key do server quản lý không?
5. Kích thước, số lượng, độ sâu, số entry và thời gian xử lý có giới hạn không?
6. Archive traversal và decompression bomb có được kiểm soát không?
7. Scanner lỗi hoặc timeout có giữ tệp ở trạng thái an toàn không?
8. Quarantine và vùng lưu chính thức có được tách biệt không?
9. Parser/worker có quyền tối thiểu, sandbox, giới hạn tài nguyên và egress không?
10. Download, preview, share và delete có kiểm tra quyền theo object và tenant không?
11. URL ký sẵn có scope, method, size và thời hạn phù hợp không?
12. Tệp được render trong trình duyệt có origin, MIME và header an toàn không?
13. Import có schema, authorization, preview/dry-run và xử lý rollback không?
14. Log, alert, retention và cleanup có bao phủ toàn bộ vòng đời tệp không?
15. Kiểm thử có phạm vi, tệp thử và bằng chứng phù hợp không?

Nếu chưa thể trả lời, hãy ghi rõ điểm nhận tệp, bước xử lý, nguồn cần xác minh và người chịu trách nhiệm. Một file input được quản lý tốt phải cho biết dữ liệu đến từ đâu, được xác minh và xử lý ở đâu, ai có thể truy cập, khi nào bị xóa và cách ngăn một tệp không tin cậy ảnh hưởng tới các tài sản khác.
