# CDR và antivirus boundary: kiểm kê và bảo vệ ranh giới xử lý tệp

**Content Disarm and Reconstruction (CDR)** là kỹ thuật xử lý tệp bằng cách phân tích cấu trúc, loại bỏ những thành phần có thể gây rủi ro rồi tái tạo một bản tệp mới theo định dạng được hỗ trợ. **Antivirus (AV) scanning** là quá trình kiểm tra tệp để phát hiện mã độc hoặc dấu hiệu đáng ngờ bằng chữ ký, heuristic, phân tích hành vi hoặc sandbox. Hai cơ chế thường được kết hợp trong quy trình nhận tệp, nhưng giải quyết những vấn đề khác nhau.

Trong quản lý bề mặt tấn công, **CDR và antivirus boundary** là ranh giới tin cậy giữa tệp chưa được xác minh với nội dung đã qua kiểm tra và được phép sử dụng. Ranh giới này có thể nằm ở cổng upload, vùng quarantine, dịch vụ quét mã độc, worker CDR, object storage, hệ thống chia sẻ tài liệu hoặc pipeline xử lý tệp. Kiểm kê cần xác định nơi tệp đi vào, ai có thể truy cập từng trạng thái, công cụ nào phân tích tệp, kết quả được quyết định ra sao và bản nào được chuyển đến hệ thống downstream.

Không có kết quả antivirus nào chứng minh tuyệt đối rằng một tệp an toàn. CDR cũng không thể bảo đảm loại bỏ mọi rủi ro của mọi định dạng. Vì vậy, cần phối hợp kiểm tra loại tệp, giới hạn tài nguyên, quarantine, AV, CDR theo loại nội dung, xác minh đầu ra, kiểm soát quyền và theo dõi vòng đời. Chỉ bản tệp đã đạt chính sách của hệ thống mới được chuyển vào vùng phục vụ người dùng hoặc xử lý nghiệp vụ.

## 1. Phân biệt antivirus scanning và CDR

AV scanning tìm dấu hiệu mã độc hoặc hành vi nguy hiểm trong tệp. Công cụ có thể dùng chữ ký đã biết, heuristic, reputation, machine learning, emulation hoặc sandbox để phân tích. Kết quả thường cho biết tệp có dấu hiệu bị phát hiện, không phát hiện hoặc chưa thể kết luận theo engine và bộ dữ liệu tại thời điểm quét.

CDR tập trung vào việc tạo lại nội dung theo cấu trúc cho phép. Ví dụ, với một tài liệu văn phòng, hệ thống có thể trích xuất văn bản và hình ảnh cần thiết rồi tạo tài liệu mới, loại bỏ macro, embedded object, script, liên kết hoặc thành phần không được phép. Với PDF, một giải pháp CDR có thể tái tạo trang hoặc nội dung đã được phân tích theo chính sách. Khả năng xử lý phụ thuộc định dạng và sản phẩm.

| Cơ chế | Mục tiêu | Kết quả thường gặp | Giới hạn cần hiểu |
|---|---|---|---|
| Antivirus scan | Phát hiện mã độc hoặc dấu hiệu đáng ngờ | Clean/no detection, detected, suspicious, error hoặc unknown | Có thể bỏ sót mã độc mới, biến thể hoặc nội dung chưa được engine hỗ trợ |
| CDR | Loại bỏ thành phần không được phép và tái tạo nội dung | Một bản tệp mới đã qua chính sách tái tạo | Có thể làm mất tính năng, sai khác định dạng hoặc không hỗ trợ mọi cấu trúc |
| File type validation | Xác định định dạng thực tế và loại tệp được chấp nhận | Kết quả nhận dạng loại tệp | Không chứng minh tệp không có mã độc |
| Sandbox analysis | Quan sát hành vi khi mở/chạy tệp trong môi trường cô lập | Dấu hiệu hành vi và verdict | Có thể không kích hoạt mọi hành vi; cần giới hạn và bảo vệ sandbox |

AV không thay thế CDR nếu tổ chức muốn loại bỏ active content khỏi tài liệu. CDR không thay thế AV nếu cần phát hiện mã độc đã biết hoặc nội dung nguy hiểm trong những định dạng không thể tái tạo. Tùy mức độ nhạy cảm và loại tệp, có thể dùng một hoặc cả hai, cùng với kiểm soát khác.

## 2. Vì sao cần một ranh giới tin cậy riêng cho tệp?

Tệp do người dùng hoặc hệ thống bên ngoài gửi vào là dữ liệu không đáng tin cậy, kể cả khi tên, phần mở rộng hoặc người gửi có vẻ hợp lệ. Một tài liệu có thể chứa macro, script, embedded file, liên kết ngoài, object nhúng, metadata nhạy cảm hoặc cấu trúc bất thường. Trình phân tích, previewer, converter và renderer đều phải đọc dữ liệu có thể được tạo có chủ đích để kích hoạt lỗi parser.

Nếu tệp được lưu ở vị trí công khai hoặc được worker nghiệp vụ xử lý ngay sau upload, nội dung chưa được kiểm tra có thể đi qua nhiều hệ thống trước khi phát hiện sự cố. Một quy trình an toàn cần tách rõ các trạng thái:

- **Untrusted:** tệp vừa nhận, chưa qua kiểm tra.
- **Quarantined:** tệp được lưu riêng, chưa được phân phối hoặc xử lý nghiệp vụ.
- **Under analysis:** AV, parser hoặc CDR đang xử lý trong môi trường giới hạn.
- **Rejected/blocked:** tệp vi phạm chính sách, bị phát hiện hoặc không thể xử lý an toàn.
- **Released/approved:** bản tệp cụ thể đã đạt điều kiện và được phép chuyển vào vùng phục vụ.
- **Revoked:** tệp từng được phát hành nhưng bị thu hồi sau khi có verdict mới hoặc phát hiện sự cố.

Tách trạng thái giúp ngăn một race condition phổ biến: tệp được tải lên và người dùng có thể mở hoặc chia sẻ trước khi scan hoàn tất. Chỉ việc ghi nhận “đã gửi đi quét” không đồng nghĩa tệp đã được phê duyệt.

## 3. Bản đồ luồng xử lý tệp

Một pipeline điển hình nhận tệp vào vùng quarantine, kiểm tra loại và kích thước, chạy AV, áp dụng CDR nếu định dạng thuộc phạm vi, quét lại bản tái tạo rồi mới phát hành. Các bước có thể khác nhau theo chính sách, nhưng phải có điểm quyết định rõ ràng trước khi tệp rời vùng không tin cậy.

```mermaid
flowchart TD
    A[Client / partner / integration] --> B[Upload gateway]
    B --> C[Quarantine storage]
    C --> D[Type, size và archive validation]
    D --> E[Antivirus / sandbox scan]
    E --> F{Verdict và file class}
    F -->|Detected / unsupported / error| X[Block hoặc manual review]
    F -->|Allowed for CDR| G[Isolated CDR worker]
    F -->|No CDR required| H[Policy decision]
    G --> I[Reconstruct output]
    I --> J[Validate output và rescan]
    J --> H
    H -->|Approved| K[Clean storage]
    H -->|Rejected / inconclusive| X
    K --> L[Preview / download / downstream]
    X --> M[Audit, alert và retention cleanup]
```

Từng mũi tên cần có danh tính kỹ thuật, quyền truy cập, mã tham chiếu, trạng thái và bằng chứng. Quarantine storage và clean storage nên có quyền, namespace hoặc bucket policy tách biệt. Nếu dùng chung object storage, cần tách prefix, role, policy và đường truy cập để ứng dụng không thể đọc tệp chưa được phê duyệt.

### 3.1. Những ranh giới cần nhận diện

| Ranh giới | Tài sản hoặc thành phần | Câu hỏi kiểm soát |
|---|---|---|
| Client đến upload gateway | Browser, mobile app, partner, API | Ai được upload và có giới hạn request không? |
| Gateway đến quarantine | Upload service, object storage | Tệp có được lưu riêng và gắn ID bất biến không? |
| Quarantine đến AV | Scanner service, scan worker | Worker nào được đọc tệp và có egress không? |
| AV đến CDR | Verdict và file classification | Chỉ loại tệp được phép mới đi vào CDR? |
| CDR đến output validation | Parser, converter, reconstructed file | Đầu ra có được kiểm tra cấu trúc và quét lại không? |
| Decision đến clean storage | Policy engine, release service | Chỉ bản đúng hash/version mới được phát hành? |
| Clean storage đến consumer | Previewer, downloader, ETL, SaaS | Consumer có chỉ đọc bản đã phê duyệt không? |
| Scanner/CDR đến operations | Logs, metrics, audit, alerts | Kết quả có truy vết được mà không lộ dữ liệu không? |

## 4. Kiểm kê điểm nhận tệp và loại tài sản

Inventory cần bao phủ mọi nguồn tệp, không chỉ form upload trên website. Tệp có thể đến từ email gateway, SFTP, object storage event, webhook, ứng dụng di động, connector SaaS, tác vụ batch hoặc người quản trị nhập thủ công.

| Nguồn | Ví dụ | Điểm cần xác minh |
|---|---|---|
| Web/mobile upload | Ảnh đại diện, hồ sơ, tài liệu khách hàng | Authentication, authorization, CSRF, quota và file type |
| API | Multipart upload hoặc file body | Token scope, tenant, request limit và idempotency |
| Email | Tệp đính kèm gửi đến hộp thư nghiệp vụ | Sender trust, mail gateway, archive và macro policy |
| SFTP/file exchange | Đối tác gửi bảng kê hoặc hợp đồng | SSH key, thư mục riêng, file naming và integrity |
| Cloud storage event | Tệp được ghi vào bucket/container | Event authenticity, bucket policy và object version |
| SaaS connector | Tệp đồng bộ từ CRM hoặc document platform | OAuth scope, tenant mapping và nguồn gốc |
| Batch/ETL | Tệp nhập định kỳ từ hệ thống khác | Service identity, lịch chạy, retry và duplicate handling |
| Admin tooling | Quản trị viên tải mẫu hoặc cấu hình | Privileged access, approval và audit |

Với mỗi nguồn, ghi nhận định dạng được chấp nhận, loại dữ liệu, phân loại nhạy cảm, số lượng dự kiến, người gửi, tenant, consumer và SLA xử lý. Không dùng mức tin cậy của người gửi để bỏ qua kiểm tra file; tài khoản đối tác hoặc nội bộ cũng có thể bị xâm phạm.

## 5. Xác thực loại tệp trước khi phân tích

Phần mở rộng, tên file và MIME type do client gửi có thể sai hoặc bị giả mạo. Chúng hữu ích như tín hiệu ban đầu nhưng không đủ để quyết định parser hoặc chính sách xử lý.

Nên kết hợp:

- **Extension allowlist:** chỉ nhận phần mở rộng cần thiết cho chức năng.
- **MIME type:** so sánh loại được khai báo với loại dự kiến; không tin giá trị client tự gửi.
- **Magic bytes/signature:** nhận dạng định dạng từ nội dung theo thư viện phù hợp.
- **Structural parsing:** kiểm tra tệp có cấu trúc hợp lệ của định dạng được khai báo không.
- **Business validation:** xác minh kích thước, số trang, độ phân giải, trường dữ liệu và mục đích sử dụng.

Không nên cố gắng xử lý mọi định dạng bằng một parser tổng quát. Hãy giới hạn loại tệp theo nhu cầu nghiệp vụ. Ví dụ, chức năng avatar có thể chỉ nhận một số định dạng ảnh raster đã hỗ trợ và tái mã hóa thành định dạng chuẩn; không cần chấp nhận tài liệu văn phòng, archive hoặc tệp thực thi.

### 5.1. File polyglot và định dạng không rõ ràng

Một tệp có thể có phần mở rộng, MIME type và nội dung cấu trúc không thống nhất. Một số định dạng cũng có thể chứa nhiều cách diễn giải hoặc dữ liệu nối thêm. Nếu parser, antivirus và consumer nhận dạng khác nhau, một bước có thể đánh giá tệp là loại ít rủi ro trong khi bước khác diễn giải nó theo cách khác.

Đối với tệp có nhận dạng mơ hồ, định dạng không được hỗ trợ hoặc parser không thể kết luận, chính sách nên từ chối hoặc đưa vào manual review. Không chọn parser dựa trên phần mở rộng đơn lẻ và không phát hành chỉ vì một scanner không báo mã độc.

### 5.2. Tên tệp và đường dẫn lưu

Tên tệp do người gửi cung cấp không nên được dùng trực tiếp làm đường dẫn lưu hoặc tên object duy nhất. Tạo ID nội bộ, chuẩn hóa tên hiển thị và lưu metadata tách biệt. Chặn path traversal, ký tự điều khiển và tên có thể gây nhầm lẫn trong log hoặc giao diện.

Khi giải nén, không tin đường dẫn bên trong archive. Cần ngăn ghi ra ngoài thư mục đích, xử lý symlink/hardlink theo chính sách và không cho archive quyết định đường dẫn tuyệt đối. Tệp được giải nén phải tiếp tục qua validation và scan như một đối tượng mới.

## 6. Antivirus scanning và cách hiểu verdict

Antivirus engine có thể phát hiện mẫu mã độc đã biết bằng chữ ký, phân tích heuristic hoặc hành vi. Kết quả phụ thuộc engine, phiên bản, bộ chữ ký, cấu hình, loại tệp và khả năng giải nén/parse của scanner.

Các verdict thường gặp:

| Verdict | Ý nghĩa vận hành | Hành động gợi ý |
|---|---|---|
| Clean / no detection | Không phát hiện theo engine và cấu hình hiện tại | Chỉ tiếp tục nếu các bước policy khác đều đạt |
| Detected | Có dấu hiệu mã độc hoặc mẫu bị cấm | Block, quarantine và xử lý theo incident policy |
| Suspicious / heuristic | Có dấu hiệu bất thường nhưng chưa kết luận chắc chắn | Giữ quarantine, phân tích thêm hoặc manual review |
| Unsupported | Engine không phân tích được định dạng hoặc thành phần | Từ chối hoặc dùng quy trình thay thế được phê duyệt |
| Error / timeout | Scanner không hoàn thành kiểm tra | Không xem là clean; giữ lại và retry có giới hạn hoặc review |
| Password-protected | Không thể kiểm tra nội dung được mã hóa nếu không có khóa | Áp dụng chính sách riêng; không tự động bỏ qua scan |

“Không phát hiện” không đồng nghĩa “không có mã độc”. Một tệp có thể chứa lỗ hổng khai thác parser, nội dung chưa được nhận diện, macro độc hại chưa kích hoạt hoặc thành phần scanner không hỗ trợ. Cần ghi rõ engine, version, signature timestamp và phạm vi scan để kết quả có thể diễn giải đúng.

### 6.1. Bảo vệ dịch vụ antivirus

Scanner cũng phải đọc dữ liệu không đáng tin cậy và có thể chứa parser phức tạp. Vì vậy:

- Cập nhật engine và signature theo quy trình quản lý bản vá.
- Chạy scanner trong worker/container cô lập, không có quyền quản trị hệ thống.
- Giới hạn filesystem, network egress, CPU, RAM, thời gian và số tác vụ đồng thời.
- Không cho scanner truy cập secret hoặc dữ liệu production không cần thiết.
- Xác thực service-to-service và giới hạn ai có thể gửi job hoặc đọc verdict.
- Giám sát crash, timeout, queue backlog, signature age và lỗi parser.
- Có kế hoạch xử lý khi engine lỗi, hết hạn license hoặc không cập nhật được.

### 6.2. Sandbox và phân tích hành vi

Sandbox có thể quan sát hành vi của tệp trong môi trường kiểm soát, nhưng không phải bằng chứng tuyệt đối. Mẫu có thể không biểu hiện hành vi trong thời gian quan sát hoặc khi môi trường không đáp ứng điều kiện của nó. Sandbox cần giới hạn mạng, quyền, thời gian và khả năng tương tác với hệ thống khác.

Không dùng sandbox làm lý do để mở tệp nghi ngờ trên máy trạm thật. Nếu cần phân tích sâu, dùng môi trường chuyên dụng có kiểm soát và quy trình ứng phó sự cố.

## 7. Content Disarm and Reconstruction

CDR phân tích định dạng được hỗ trợ, chọn thành phần nội dung cần giữ, loại bỏ thành phần không được phép và tạo một tệp mới. Mục tiêu là giữ lại giá trị nghiệp vụ trong khi giảm khả năng mang theo active content hoặc cấu trúc không cần thiết.

### 7.1. Thành phần có thể được loại bỏ

Tùy định dạng và chính sách, CDR có thể loại bỏ hoặc chuẩn hóa:

- Macro và nội dung script trong tài liệu.
- Embedded object, OLE object hoặc tệp đính kèm bên trong.
- Link ngoài hoặc tham chiếu đến tài nguyên không được phép.
- Action, launch behavior, form hoặc nội dung tương tác trong PDF.
- Metadata, comment, revision history hoặc hidden content.
- Thành phần không được hỗ trợ hoặc cấu trúc không nằm trong profile cho phép.

Không phải sản phẩm CDR nào cũng xử lý tất cả loại thành phần. Inventory phải ghi rõ loại tệp, profile, tính năng được giữ, tính năng bị loại và cách xử lý khi không thể tái tạo đầy đủ.

### 7.2. Ví dụ theo định dạng

| Định dạng | Nội dung có thể giữ | Thành phần cần xem xét loại bỏ hoặc chuẩn hóa |
|---|---|---|
| DOCX/XLSX/PPTX | Văn bản, bảng, hình ảnh và bố cục cần thiết | Macro, embedded object, external link, comment, revision và nội dung ẩn |
| PDF | Văn bản, trang và hình ảnh | JavaScript, action, launch, embedded file, form hoặc nội dung tương tác theo policy |
| RTF | Văn bản và định dạng cơ bản | Object nhúng, control word không cần thiết và nội dung không được hỗ trợ |
| Email attachment | Nội dung tài liệu được chấp nhận | Tệp đính kèm lồng, macro, link và metadata theo chính sách |
| Image | Pixel hoặc hình ảnh đã giải mã | Metadata nhạy cảm, profile hoặc dữ liệu nối thêm không cần thiết |

Với hình ảnh, tái mã hóa qua thư viện đã được cập nhật có thể loại bỏ một số metadata và cấu trúc phụ. Tuy nhiên, bộ giải mã ảnh vẫn là parser xử lý dữ liệu không tin cậy và cần được cô lập, giới hạn kích thước, độ phân giải và thời gian.

### 7.3. Tác động đến tính toàn vẹn nghiệp vụ

CDR có thể thay đổi bố cục, font, công thức, chữ ký số, comment, liên kết, trường biểu mẫu hoặc nội dung động. Một tài liệu được tái tạo có thể không còn giữ nguyên chữ ký số hoặc tính chất pháp lý của bản gốc. Vì vậy, cần phân biệt:

- Bản gốc phục vụ bằng chứng, đối soát hoặc lưu trữ theo chính sách.
- Bản đã xử lý được dùng để preview, chia sẻ hoặc đưa vào workflow.
- Metadata thể hiện quan hệ giữa bản gốc và bản tái tạo.

Không âm thầm thay thế bản gốc trong các quy trình yêu cầu tính toàn vẹn hoặc lưu trữ pháp lý. Nếu người dùng cần bản đã được làm sạch, giao diện nên thông báo rằng nội dung có thể đã được tái tạo và một số tính năng có thể bị loại bỏ.

## 8. Thứ tự AV và CDR, kiểm tra đầu ra

Không có thứ tự duy nhất phù hợp với mọi định dạng và sản phẩm. Một mô hình phổ biến là scan bản gốc, CDR với loại tệp được hỗ trợ, kiểm tra cấu trúc đầu ra và scan lại bản tái tạo. Chính sách có thể yêu cầu scan thêm sau khi giải nén hoặc sau khi chuyển đổi.

Các điểm cần bảo đảm:

1. Tệp gốc được nhận dạng và lưu vào quarantine.
2. AV scan bản gốc theo profile tương ứng.
3. Nếu có verdict detected, suspicious hoặc error, không tự động phát hành.
4. Chỉ chuyển định dạng phù hợp đến CDR worker đã được cô lập.
5. CDR tạo object đầu ra mới; không ghi đè bản gốc.
6. Kiểm tra loại, cấu trúc, kích thước và metadata của bản đầu ra.
7. Quét lại bản đầu ra bằng AV hoặc bước kiểm tra phù hợp.
8. Policy engine quyết định release dựa trên hash/version của đúng object đã kiểm tra.
9. Chỉ clean storage hoặc download service được phép cung cấp bản đã phê duyệt.

CDR không đảm bảo đầu ra không có mã độc. Một lỗi parser, cấu hình sai hoặc thành phần được giữ lại có thể vẫn tạo rủi ro. AV scan đầu ra là lớp bổ sung, còn output validation và policy quyết định vẫn cần thiết.

### 8.1. Không nhầm verdict giữa bản gốc và bản tái tạo

Mỗi bản tệp phải có định danh và hash riêng. Verdict “clean” của bản gốc không tự động áp dụng cho bản CDR output; ngược lại, bản output sạch không có nghĩa bản gốc có thể được phát hành. Ghi rõ object ID, SHA-256 hoặc digest phù hợp, phiên bản scanner, CDR profile và thời điểm kiểm tra.

### 8.2. Xử lý tệp không được CDR hỗ trợ

Nếu định dạng không được hỗ trợ, không nên mặc định chuyển thẳng vào clean storage. Tùy mức rủi ro và mục đích, có thể từ chối, giữ quarantine, yêu cầu định dạng khác hoặc đưa vào quy trình manual review được kiểm soát. Chỉ miễn CDR khi có quyết định chính sách rõ ràng và các kiểm soát thay thế được xác định.

## 9. Archive, file lồng và giới hạn tài nguyên

Archive như ZIP hoặc định dạng nén khác có thể chứa nhiều tệp, archive lồng nhau hoặc kích thước giải nén lớn hơn nhiều lần kích thước ban đầu. Scanner có thể không phân tích đầy đủ nếu vượt giới hạn hoặc gặp tệp mã hóa.

Các giới hạn nên ghi nhận:

- Kích thước upload tối đa.
- Tổng kích thước sau giải nén.
- Số lượng entry và độ sâu archive lồng nhau.
- Kích thước tối đa của từng entry.
- Tỷ lệ nén và thời gian giải nén.
- Số lượng file được gửi cho scanner/CDR.
- CPU, RAM, timeout và concurrency của worker.
- Quy tắc đối với archive mã hóa hoặc entry không đọc được.

Không giải nén vào thư mục dùng chung hoặc đường dẫn do archive quyết định. Dùng thư mục tạm riêng, giới hạn quota, kiểm tra đường dẫn sau chuẩn hóa và ngăn symlink ghi ra ngoài vùng cho phép. Mỗi entry được trích xuất cần được nhận dạng và quét theo chính sách; verdict của archive không tự động bao phủ mọi entry nếu scanner không xác nhận đã phân tích chúng.

Nếu archive có mật khẩu, không gửi mật khẩu qua log hoặc kênh không bảo vệ. Chỉ hỗ trợ quy trình cung cấp mật khẩu khi có nhu cầu nghiệp vụ và cơ chế được phê duyệt. Nếu không thể kiểm tra nội dung, trạng thái phải là unknown/unsupported thay vì clean.

## 10. Quarantine, trạng thái và quyền truy cập

Quarantine là vùng lưu giữ tệp chưa được phê duyệt. Tệp ở đây không được preview bằng parser production, chia sẻ qua URL công khai, gửi email hoặc xử lý bởi workflow nghiệp vụ thông thường.

### 10.1. Quyền theo trạng thái

| Trạng thái | Người dùng cuối | Scanner/CDR | Operations/security |
|---|---|---|---|
| Untrusted/quarantined | Không được tải hoặc preview | Được đọc theo job đã xác thực | Được xem metadata và xử lý theo quyền |
| Under analysis | Chưa được sử dụng | Được truy cập đúng object/version | Theo dõi trạng thái và lỗi |
| Rejected | Không được sử dụng | Chỉ đọc khi điều tra có kiểm soát | Có thể review, xử lý incident và retention |
| Approved/clean | Được truy cập theo ACL nghiệp vụ | Không cần quyền ghi | Có thể thu hồi hoặc tái quét theo policy |
| Revoked | Không được tải hoặc chia sẻ mới | Có thể quét lại nếu cần | Được điều tra và quản lý thu hồi |

Quyền của ứng dụng tải xuống cần kiểm tra trạng thái hiện tại ở server. Không chỉ dựa vào một URL đã phát hành trước đó; signed URL phải ngắn hạn, có thể thu hồi theo thiết kế và chỉ trỏ đến object đã phê duyệt. Nếu một tệp bị thu hồi sau khi đã tạo link, cần có cách ngăn cấp link mới và giảm thời gian tồn tại của link cũ.

### 10.2. Không preview tệp chưa được xác minh

Previewer, thumbnail generator, PDF renderer và document converter đều phân tích tệp. Nếu chạy trước AV/CDR hoặc dùng chung worker có quyền cao, chúng có thể trở thành đường thực thi parser attack. Chỉ preview bản đã được phê duyệt hoặc dùng môi trường preview riêng, cô lập và có giới hạn theo chính sách.

### 10.3. Quarantine retention và privacy

Tệp quarantine có thể chứa dữ liệu cá nhân hoặc thông tin bí mật. Giới hạn người truy cập, mã hóa khi lưu, ghi audit, đặt thời hạn lưu và xóa an toàn. Khi cần giữ bản nghi ngờ làm bằng chứng, dùng quy trình incident/legal hold riêng; không kéo dài retention mặc định cho mọi tệp.

## 11. Quyết định fail-open và fail-closed

Khi AV/CDR không sẵn sàng, hệ thống cần có chính sách rõ ràng. Nếu scanner timeout mà ứng dụng vẫn cho tải tệp xuống, ranh giới kiểm tra có thể bị bỏ qua.

| Tình huống | Hành vi an toàn thường dùng | Ngoại lệ cần phê duyệt |
|---|---|---|
| AV phát hiện mã độc | Block và quarantine | Không phát hành theo luồng thông thường |
| AV timeout hoặc lỗi | Giữ quarantine, retry có giới hạn | Không tự coi là clean |
| CDR lỗi với định dạng bắt buộc CDR | Không release bản gốc; giữ quarantine hoặc từ chối | Chỉ miễn nếu có chính sách thay thế rõ ràng |
| Định dạng không hỗ trợ | Từ chối hoặc manual review | Quy trình ngoại lệ theo loại dữ liệu và consumer |
| Scanner mất kết nối kéo dài | Tạm dừng xử lý hoặc tiếp nhận vào quarantine có quota | Thông báo SLA và giới hạn hàng đợi |
| Clean storage không sẵn sàng | Không phát hành từ quarantine | Có thể giữ job chờ và retry |

Fail-closed đối với việc phát hành tệp chưa được xác minh thường phù hợp với dữ liệu nhạy cảm hoặc hành động có tác động cao. Để duy trì khả dụng, hệ thống có thể tiếp tục nhận tệp vào quarantine với quota và thông báo trạng thái đang chờ. Cách này không đồng nghĩa với fail-open vì tệp vẫn không được sử dụng.

Nếu nghiệp vụ yêu cầu ngoại lệ, cần xác định loại tệp, người phê duyệt, consumer, thời hạn, kiểm soát thay thế và audit. Không tạo một cờ “skip scan” dùng chung cho mọi người dùng hoặc tích hợp.

## 12. Chống TOCTOU và bảo đảm đúng bản tệp được phát hành

TOCTOU (time-of-check to time-of-use) xảy ra khi đối tượng được kiểm tra khác với đối tượng được sử dụng sau đó. Ví dụ, scanner kiểm tra object tại một key, nhưng một upload mới ghi đè key đó trước khi người dùng tải xuống. Verdict cũ khi đó không còn gắn với nội dung được phục vụ.

Biện pháp cần xem xét:

- Tạo object ID bất biến hoặc dùng object versioning; không tái sử dụng cùng key để thay nội dung.
- Tính hash trên byte thực tế nhận và ghi nhận hash cho từng bản đầu ra CDR.
- Gắn verdict với object ID, version ID, hash, scanner version và policy version.
- Khi release, kiểm tra object version/hash vẫn khớp với bản đã được phê duyệt.
- Tách quyền upload, scan, CDR, approve và download; không để client sửa metadata verdict.
- Chỉ policy/release service được phép chuyển trạng thái sang approved.
- Không cho phép ghi đè bản clean bằng cùng ID hoặc URL đã phát hành.
- Nếu object thay đổi hoặc được chuyển đổi lại, tạo một chu kỳ scan và approval mới.

Không dùng tên tệp, timestamp hoặc client-provided checksum làm bằng chứng duy nhất. Hash nên được tính ở phía server từ nội dung thực tế; metadata verdict cần được bảo vệ khỏi chỉnh sửa trái phép.

## 13. Logging, audit và giám sát vận hành

Audit cần cho biết tệp nào được nhận, ai gửi, được xử lý bởi phiên bản công cụ nào, verdict ra sao và bản nào được phát hành. Không cần lưu toàn bộ nội dung tệp trong log.

Thông tin nên ghi nhận:

- File/object ID, hash, version và nguồn gửi.
- User/service identity, tenant và thời điểm upload.
- File type được nhận dạng, kích thước, số trang hoặc số entry theo định dạng.
- Scanner engine/version, signature timestamp và scan profile.
- Verdict, error code, thời gian xử lý và giới hạn đã áp dụng.
- CDR engine/version, profile, kết quả tái tạo và hash đầu ra.
- Kết quả output validation và rescan.
- Policy version, quyết định release/reject và actor phê duyệt ngoại lệ.
- Consumer hoặc workflow đã nhận bản approved.

Không ghi token, mật khẩu archive, nội dung tài liệu hoặc dữ liệu cá nhân đầy đủ vào log thông thường. Dùng metadata tối thiểu, redaction, phân quyền, retention và bảo vệ tính toàn vẹn. Nếu cần lưu bản gốc hoặc trích đoạn để điều tra, sử dụng kho riêng và quy trình phê duyệt.

Các chỉ số và cảnh báo hữu ích:

- Tỷ lệ upload ở trạng thái pending/quarantine và tuổi của job lâu nhất.
- Số verdict detected, suspicious, unsupported và scanner error.
- Thời gian scan/CDR p95/p99 và queue backlog.
- Signature age và thời điểm cập nhật engine.
- Số tệp không được CDR hỗ trợ hoặc không thể giải nén.
- Số lần release bị từ chối do hash/version mismatch.
- Số ngoại lệ skip CDR/AV và thời hạn của chúng.
- Số tệp bị thu hồi sau khi đã phát hành.
- Tỷ lệ tệp được xử lý bởi profile đúng với phân loại dữ liệu.

## 14. Kiểm thử CDR và antivirus boundary có phạm vi

Kiểm thử cần dùng môi trường, tenant, file class và tài khoản được phê duyệt. Không tải mã độc thật vào hệ thống production hoặc gửi tệp nghi ngờ cho người dùng. Ưu tiên bộ test của nhà cung cấp, tệp kiểm tra vô hại và fixture do tổ chức quản lý.

Các bước xác minh phù hợp:

1. Kiểm tra upload luôn tạo object ở quarantine và không có đường tải công khai trước approval.
2. Xác minh file type được nhận dạng từ nội dung, không chỉ từ extension hoặc MIME client gửi.
3. Kiểm tra AV verdict clean, detected, unsupported, error và timeout bằng test fixture được phê duyệt.
4. Xác minh CDR chỉ chạy trên loại tệp và profile được cấu hình.
5. So sánh bản gốc với bản tái tạo để xác nhận thành phần bị loại đúng policy và nội dung cần thiết vẫn dùng được.
6. Kiểm tra output validation và AV rescan áp dụng cho đúng hash của bản CDR.
7. Mô phỏng scanner/CDR unavailable để xác minh tệp vẫn bị giữ trong quarantine.
8. Kiểm tra archive limit, file lồng, password-protected và kích thước sau giải nén trong lab.
9. Xác minh object version/hash không thể bị thay sau khi có verdict mà vẫn giữ trạng thái approved.
10. Kiểm tra quyền preview/download và thu hồi link khi tệp bị revoke.
11. Rà soát log, audit và alert để bảo đảm không lộ nội dung hoặc secret.
12. Kiểm tra cleanup, retention và quy trình xử lý false positive.

Có thể dùng tệp kiểm tra chuẩn của nhà cung cấp hoặc chuỗi kiểm tra AV vô hại như EICAR trong môi trường lab được kiểm soát để xác minh đường đi của verdict. Không dùng mã độc thật hoặc thử nghiệm vượt giới hạn scanner trên production. Với CDR, dùng tài liệu fixture chứa các thành phần mẫu không gây hại và xác minh kết quả tái tạo theo profile.

## 15. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Tệp được tải xuống trước khi scan xong | Nội dung chưa xác minh được sử dụng | Giữ quarantine đến khi policy quyết định release |
| Scanner error bị coi là clean | Tệp không được kiểm tra vẫn được phát hành | Tách error/unknown khỏi clean và giữ lại |
| CDR chỉ áp dụng theo phần mở rộng | Định dạng thật có thể khác với parser dự kiến | Kết hợp signature, structural parsing và allowlist |
| CDR output không được kiểm tra lại | Lỗi tái tạo hoặc thành phần còn sót có thể đi vào clean zone | Validate và rescan bản output |
| Scanner và consumer xử lý khác phiên bản object | Verdict không gắn với nội dung được sử dụng | Object version bất biến, hash và release check |
| Archive không có giới hạn giải nén | Resource exhaustion hoặc file traversal | Giới hạn entry, depth, expanded size và path |
| Password-protected file được đánh dấu clean | Nội dung không thể kiểm tra bị bỏ qua | Đánh dấu unknown và áp dụng chính sách riêng |
| Previewer mở tệp trong quarantine | Parser tệp không tin cậy chạy trước kiểm tra | Chặn preview hoặc dùng môi trường cô lập riêng |
| Quarantine và clean storage dùng chung quyền rộng | Người dùng hoặc service có thể đọc tệp chưa duyệt | Tách bucket/prefix, IAM role và download policy |
| AV/CDR worker có quyền mạng hoặc filesystem rộng | Lỗi parser có thể ảnh hưởng hệ thống khác | Sandbox, least privilege, egress restriction và resource limit |
| Không lưu scanner/profile/version | Không thể giải thích hoặc tái lập verdict | Ghi metadata kiểm tra và policy version |
| Ngoại lệ bỏ scan không có owner/hạn | Đường vòng trở thành mặc định | Approval, scope, expiry và audit cho từng ngoại lệ |

Ưu tiên cao với tệp có thể kích hoạt parser, tài liệu chứa macro hoặc active content, archive không rõ nguồn, tệp được dùng trong workflow đặc quyền và mọi đường có thể phát hành trước verdict. Mức rủi ro còn phụ thuộc consumer: một tệp được mở tự động trên máy chủ có mức tác động khác với tệp chỉ được lưu trữ và tải thủ công.

## 16. Ví dụ bản ghi CDR và antivirus boundary

Ví dụ dưới đây mô tả luồng nhận tài liệu văn phòng, quét AV, tái tạo bằng CDR và phát hành bản mới. Các giá trị chỉ minh họa cấu trúc inventory.

```yaml
file_security_boundary:
  id: FILE-CDR-AV-001
  service: customer-document-service
  source:
    channel: authenticated-web-upload
    accepted_types:
      - application/pdf
      - application/vnd.openxmlformats-officedocument.wordprocessingml.document
  storage:
    quarantine: isolated-quarantine-bucket
    clean: approved-document-bucket
    object_versioning: enabled
    overwrite: prohibited
  validation:
    extension_allowlist: enabled
    content_signature: required
    structural_parse: required
    max_file_size: policy-defined
    archive_limits: policy-defined
  antivirus:
    engine: managed-av-service
    signature_freshness: policy-defined
    verdicts:
      detected: block
      suspicious: quarantine-review
      unsupported: reject-or-review
      error: hold-and-retry
  cdr:
    enabled_for:
      - application/pdf
      - office-open-xml
    profile: document-safe-reconstruction
    worker_isolation: restricted-container
    network_egress: disabled-by-default
  output_validation:
    type_and_structure: required
    antivirus_rescan: required
    hash_binding: required
  release:
    decision_service: file-policy-engine
    require_approved_state: true
    download_checks_current_version: true
  audit:
    record_hash_and_tool_version: true
    record_verdict_and_profile: true
    file_content_in_logs: prohibited
  ownership:
    owner_team: document-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: upload-config-scan-policy-and-storage-iam
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra quarantine và clean bucket có policy khác nhau, scanner/CDR worker không thể phát hành trực tiếp, bản output có hash riêng, rescan áp dụng đúng object version và download service kiểm tra trạng thái approved hiện tại. Các giá trị `policy-defined` phải được đối chiếu với giới hạn cấu hình thực tế.

## 17. Checklist kiểm kê CDR và antivirus boundary

- [ ] Đã liệt kê mọi nguồn nhận tệp: web, API, email, SFTP, cloud event, SaaS và batch.
- [ ] Đã xác định file type được phép theo mục đích nghiệp vụ.
- [ ] Extension, MIME, magic bytes và cấu trúc tệp được kiểm tra kết hợp.
- [ ] Tệp mới nhận được lưu ở quarantine và không thể preview/download trước approval.
- [ ] Quarantine và clean storage được tách quyền truy cập.
- [ ] AV verdict phân biệt clean, detected, suspicious, unsupported và error.
- [ ] Scanner engine, signature version và thời điểm cập nhật được ghi nhận.
- [ ] CDR profile xác định loại nội dung giữ lại và thành phần bị loại bỏ.
- [ ] CDR worker chạy cô lập, quyền tối thiểu, giới hạn tài nguyên và network phù hợp.
- [ ] Bản CDR output được kiểm tra cấu trúc và quét lại theo policy.
- [ ] Verdict gắn với object ID, version và hash của đúng bản tệp.
- [ ] Archive có giới hạn entry, depth, expanded size, timeout và path traversal.
- [ ] Tệp mã hóa hoặc không hỗ trợ được đánh dấu unknown/unsupported, không tự coi là clean.
- [ ] Previewer, converter và downstream chỉ nhận bản được phép.
- [ ] Fail-open/fail-closed được xác định theo loại tệp và tác động nghiệp vụ.
- [ ] Signed URL và download endpoint kiểm tra trạng thái hiện tại, hỗ trợ thu hồi.
- [ ] Log không chứa nội dung tệp, password archive hoặc secret không cần thiết.
- [ ] False positive, incident, retention và cleanup có quy trình rõ ràng.
- [ ] Ngoại lệ scan/CDR có owner, phạm vi, thời hạn và audit.
- [ ] Kiểm thử dùng fixture vô hại, môi trường và giới hạn được phê duyệt.

## Kết luận

CDR và antivirus tạo thành các lớp kiểm soát khác nhau tại ranh giới tiếp nhận và xử lý tệp. Antivirus tìm dấu hiệu mã độc theo khả năng của engine; CDR tái tạo nội dung theo profile để loại bỏ thành phần không được phép. Cả hai đều cần được đặt trong một pipeline có quarantine, file type validation, giới hạn tài nguyên, worker cô lập, kiểm tra đầu ra và quyết định release rõ ràng. Gắn verdict với hash cùng object version giúp bảo đảm đúng bản đã kiểm tra mới được sử dụng; fail-closed khi scan lỗi, bảo vệ preview/download và theo dõi ngoại lệ giúp ngăn tệp chưa xác minh vượt qua ranh giới tin cậy. Khi từng nguồn tệp, công cụ, trạng thái và consumer có owner cùng bằng chứng, tổ chức có thể giảm rủi ro từ nội dung độc hại và lỗi xử lý tệp trong toàn bộ vòng đời.
