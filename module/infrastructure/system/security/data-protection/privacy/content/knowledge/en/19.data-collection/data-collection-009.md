# Kiểm soát dữ liệu trong file upload

> **Chương:** Thu thập dữ liệu  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Bài này đi sâu vào **thiết kế, tiếp nhận, kiểm tra, lưu trữ, sử dụng và kết thúc vòng đời các tệp do người dùng tải lên**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **dữ liệu cá nhân hiển thị, dữ liệu ẩn và metadata** trong ảnh, PDF, tài liệu Office, bảng tính, bản ghi âm, tệp nén hoặc tệp hỗn hợp.
2. Giải thích vì sao **tệp upload là một luồng thu thập dữ liệu**, không phải một trường đầu vào đơn giản; phân tích mục đích, tính cần thiết, độ nhạy cảm, người liên quan và các bản sao phát sinh.
3. Thiết kế một quy trình từ **chọn tệp → nhận tệp tạm → kiểm tra → phân loại → đưa vào phạm vi sử dụng → kiểm soát quyền → lưu giữ/xóa** có điểm kiểm tra rõ.
4. Phân biệt **kiểm tra an toàn tệp (file security scanning)** với **đánh giá dữ liệu cá nhân, DLP, phân loại và giảm dữ liệu**; hiểu giới hạn của mỗi biện pháp.
5. Đánh giá nguy cơ từ **EXIF, PDF metadata, tracked changes, comments, hidden sheets, embedded objects, OCR, trích xuất và bản preview**.
6. Thiết kế thông báo, lựa chọn và cách sửa lỗi giúp người dùng **không vô tình gửi nhiều dữ liệu hơn mục đích yêu cầu**.
7. Xây test cases về **quyền truy cập, file không phù hợp, race condition, retry, quét lỗi, bên nhận, dữ liệu dẫn xuất, DSAR, retention và chống dữ liệu tái xuất hiện**.
8. Xây một **bảng kiểm soát và kế hoạch nghiệm thu** để review tính năng upload trước khi xử lý tệp thật.

## 1. Tình huống mở đầu: một tệp PDF chứa nhiều hơn bảng điểm

Một nền tảng học trực tuyến cho phép người học tải lên **bảng điểm để xét hỗ trợ học phí**. Biểu mẫu ghi: “Vui lòng đính kèm bảng điểm gần nhất”.

Một người học tải lên tệp PDF có năm trang:

- Trang 1 là bảng điểm cần để xét điều kiện.
- Trang 2 ghi số căn cước và địa chỉ nhà.
- Trang 3 là thư từ trường, có tên, email và số điện thoại của người khác.
- Trang 4 là bản chụp giấy xác nhận y tế.
- Trang 5 là bản scan không rõ nội dung.

Tệp còn có **tên tác giả, tên phần mềm, lịch sử tạo và sửa** trong metadata. Người phát triển chỉ thấy một trường **file**; service nhận toàn bộ tệp rồi:

1. Gửi bản gốc lên object storage.
2. Sinh thumbnail hoặc preview.
3. Chuyển nội dung cho một dịch vụ OCR.
4. Lưu kết quả trích xuất trong search index.
5. Ghi tên file và đường dẫn vào log.
6. Tạo bản sao cho nhân viên xét học phí và bộ phận báo cáo.

Ngay cả khi ảnh trang bảng điểm đã được mã hóa trên storage, hệ thống có thể **thu thập nhiều dữ liệu hơn mức cần thiết**, bao gồm thông tin rất nhạy cảm và dữ liệu của người khác. Tệp có thể tiếp tục tồn tại ở nhiều điểm mà nhóm sản phẩm chưa kiểm kê.

**Bài toán cần giải quyết:** tổ chức chỉ cần bằng chứng về kết quả học tập, nhưng giao diện nhận **một gói dữ liệu không có cấu trúc**, có thể chứa nhiều mục đích và đối tượng khác nhau.

Giải pháp không chỉ là “quét virus” hoặc “mã hóa file”. Cần kiểm soát **tính cần thiết, phạm vi dữ liệu, quyền sử dụng, bản sao và vòng đời** ngay trước khi tải lên, trong khi xử lý và sau khi kết thúc.

## 2. File upload là một hoạt động thu thập dữ liệu cá nhân

Tệp người dùng gửi có thể chứa cả:

- **Dữ liệu do chính người dùng cung cấp:** ảnh, giấy tờ, hợp đồng, bài luận, bảng điểm, âm thanh.
- **Dữ liệu về người khác:** người trong ảnh, người ký giấy tờ, học viên khác trong bảng điểm, thông tin liên lạc trong tài liệu.
- **Dữ liệu quan sát hoặc metadata:** thời gian chụp, thiết bị, vị trí, tên tác giả, tên thư mục, lịch sử chỉnh sửa.
- **Dữ liệu có thể suy luận:** nhóm sức khỏe, hoàn cảnh kinh tế, kết quả học tập, hành vi hoặc quan hệ xã hội.
- **Dữ liệu được tạo mới khi xử lý:** OCR text, transcript, embeddings, nhãn phân loại, ảnh preview, checksum và log thao tác.

Một tệp không có tên người trong nội dung hiển thị vẫn có thể là dữ liệu cá nhân nếu **có thể liên kết tới tài khoản, ID hồ sơ, khuôn mặt, giọng nói hoặc dữ liệu ở hệ thống khác**.

### 2.1. Ba lớp cần nhận diện

| Lớp | Ví dụ | Vì sao cần kiểm soát? |
| --- | --- | --- |
| **Nội dung hiển thị** | Họ tên, điểm số, ảnh mặt, địa chỉ, hồ sơ sức khỏe | Có thể vượt mục đích, chứa dữ liệu nhạy cảm và của người khác |
| **Cấu trúc/ẩn bên trong tệp** | Comment, tracked changes, hidden sheet, embedded object, PDF attachment | Người dùng không chắc nhìn thấy những gì hệ thống nhận |
| **Ngữ cảnh của upload** | Tài khoản gửi, thời điểm, địa chỉ mạng, vị trí storage, người truy cập | Bản thân sự kiện upload có thể liên kết với cá nhân |

### 2.2. Những câu hỏi phải trả lời trước khi tạo nút tải tệp

1. **Mục đích cụ thể:** vì sao cần một tệp và nội dung nào thực sự cần?
2. **Phương án ít dữ liệu hơn:** có thể dùng một biểu mẫu, trạng thái xác nhận hoặc vài trường thay cho toàn bộ tài liệu?
3. **Tính bắt buộc:** ai phải upload, ai có thể dùng phương án thay thế và hậu quả nếu không upload?
4. **Loại dữ liệu có thể xuất hiện:** thông tin của người gửi, người khác, dữ liệu nhạy cảm, thông tin không liên quan?
5. **Ai được xem:** chỉ nhóm xử lý hồ sơ hay cả hỗ trợ, phân tích, vendor, mô hình?
6. **Hoạt động xử lý:** lưu nguyên tệp, OCR, trích dữ liệu, đánh giá thủ công, chuyển vendor hay huấn luyện AI?
7. **Thông báo và điều kiện:** người gửi có biết mục đích, người nhận, vòng đời, quyền và giới hạn theo quy định áp dụng?
8. **Kết thúc:** nếu từ chối hồ sơ, hoàn tất xét duyệt hoặc rút yêu cầu thì tệp được xử lý ra sao?

### 2.3. Không coi khả năng người dùng tự chọn tệp là giấy phép dùng mọi thứ bên trong

Một người dùng tải lên hồ sơ **không tự đồng nghĩa** với việc tổ chức được dùng toàn bộ trang, mọi metadata hoặc dữ liệu người thứ ba cho mọi mục đích.

Phải phân biệt:

- **Người gửi có khả năng chọn tệp:** thao tác trên giao diện.
- **Mục đích và điều kiện xử lý:** đánh giá theo hoạt động và luật áp dụng.
- **Đồng ý nếu cần:** phải đáp ứng điều kiện tương ứng, không tự suy ra từ một cú bấm upload.
- **Quyền và nghĩa vụ với dữ liệu của người khác:** có thể tồn tại dù chủ tài khoản là người gửi.

Không mặc định mọi upload đều phải có checkbox đồng ý, cũng không mặc định mọi upload là đủ căn cứ xử lý. Cần đánh giá đúng **khung pháp luật, quan hệ dịch vụ, loại dữ liệu và vai trò các bên**.

## 3. Tối thiểu hóa trước khi người dùng chọn tệp

Biện pháp giảm dữ liệu có hiệu quả nhất thường là **không yêu cầu tệp không cần thiết**.

### 3.1. Thiết kế lại yêu cầu thu thập

| Nhu cầu nghiệp vụ | Cách thu thập rộng, dễ rủi ro | Phương án nên cân nhắc |
| --- | --- | --- |
| Biết đã hoàn thành khóa học | Yêu cầu ảnh chụp toàn bộ hồ sơ học | Mã xác nhận, trạng thái kết nối với nguồn được phép hoặc trường kết quả tối thiểu |
| Xét học bổng theo kết quả | Yêu cầu toàn bộ học bạ và giấy tờ gia đình | Chỉ trang/tiêu chí học tập cần, hỗ trợ che phần ngoài phạm vi |
| Kiểm tra tình trạng đăng ký | Yêu cầu bản scan giấy tờ tùy thân của tất cả người học | Xác minh bằng cơ chế ít dữ liệu hơn khi đủ điều kiện |
| Xử lý lỗi ứng dụng | Yêu cầu file log đầy đủ từ thiết bị người dùng | Log đã giảm/redact, khoảng thời gian và loại sự kiện cần thiết |
| Đánh giá bài làm | Nhận mọi tệp với mọi định dạng | Chọn các loại và nội dung phù hợp, loại bỏ trường không cần |
| Hỗ trợ người khuyết tật | Yêu cầu nộp toàn bộ hồ sơ y tế | Đánh giá hình thức xác nhận tối thiểu, giới hạn quyền và bảo vệ tăng cường khi cần |

**Phương án ít dữ liệu hơn** vẫn phải bảo đảm tính đúng, công bằng, khả năng tiếp cận và nhu cầu nghiệp vụ. Không nên ép người dùng xóa dữ liệu làm mất giá trị chứng cứ khi điều đó không phù hợp.

### 3.2. Hướng dẫn trước khi upload

Giao diện có thể nêu:

> “Chỉ tải trang hoặc phần tài liệu thể hiện kết quả học tập được yêu cầu. Trước khi tải lên, hãy kiểm tra và che thông tin không cần như địa chỉ, mã định danh hoặc thông tin của người khác, nếu việc che không làm mất giá trị hồ sơ. Nếu không thể tách hoặc che, hãy sử dụng kênh hỗ trợ được công bố.”

Đoạn này là **mẫu nội dung**, chỉ dùng nếu tổ chức có thể tiếp nhận tệp theo cách mô tả và không có yêu cầu phải nộp bản nguyên vẹn.

### 3.3. Không làm khó người dùng để né trách nhiệm

Nếu sản phẩm chỉ hỗ trợ tải lên tệp lớn, không hướng dẫn trường cần thiết, sau đó nói “người dùng tự chịu trách nhiệm vì đã gửi nhiều dữ liệu”, đó chưa phải thiết kế Privacy by Design.

Tổ chức cần chủ động:

- Giới hạn yêu cầu tài liệu, loại tệp và chức năng sử dụng.
- Cung cấp hướng dẫn **dễ hiểu và có thể thực hiện**.
- Dự liệu trường hợp người dùng không thể xóa phần dư hoặc cần nộp bản nguyên gốc.
- Thiết kế tuyến hỗ trợ để xử lý tệp có nội dung ngoài phạm vi một cách an toàn.
- Tránh dùng dữ liệu dư phát hiện được để mở mục đích mới.

## 4. Dữ liệu ẩn trong các định dạng thường gặp

Không có một công cụ quét nào nhận diện hoàn hảo mọi dữ liệu ẩn. Cần biết cấu trúc và mức rủi ro của từng định dạng.

### 4.1. Ảnh: EXIF, GPS, khuôn mặt và nền

Ảnh JPEG/HEIC/TIFF hoặc các định dạng khác có thể mang metadata:

- Thời gian chụp hoặc sửa.
- Loại thiết bị, phần mềm, thiết lập máy ảnh.
- Tọa độ GPS hoặc vị trí liên quan, nếu có.
- Chú thích, tên người tạo hoặc trường tùy biến.

**Nội dung nhìn thấy** cũng có thể chứa nhiều thông tin hơn người gửi nhận ra: giấy tờ nằm trong nền, biển số, số điện thoại, gương phản chiếu, người khác, mã QR.

Một **thumbnail** có thể tiếp tục hiển thị nội dung nhạy cảm; việc xóa EXIF khỏi ảnh preview không làm thông tin nhìn thấy biến mất.

### 4.2. PDF: text layer, attachment và metadata

Một PDF có thể chứa:

- Văn bản có thể chọn/copy, ngoài hình ảnh hiển thị.
- Metadata về tác giả, tiêu đề, phần mềm, thời điểm và lịch sử.
- Form fields, annotations, comments, attachments hoặc nội dung nhúng.
- Các layer/nội dung bị ẩn, văn bản OCR nằm sau hình scan.
- Cấu trúc hoặc thành phần có khả năng khai thác lỗ hổng trình xem.

Một ô màu đen đặt lên hình trong PDF **không chắc đã xóa văn bản nằm dưới nó**. Nếu xử lý redact, phải **loại bỏ nội dung nguồn phù hợp**, kiểm tra bằng công cụ hỗ trợ và đối chiếu bản kết quả.

### 4.3. Word/PowerPoint: comment, revision và đối tượng nhúng

Tài liệu văn phòng có thể chứa:

- Comments, tên người nhận xét, tracked changes và phần đã bị xóa trong lịch sử.
- Document properties, author, company, template path.
- Notes, slide ẩn hoặc nội dung tạm.
- Embedded spreadsheets, images, chart data hoặc đối tượng có dữ liệu ngoài phạm vi.
- Macro hoặc nội dung chủ động có rủi ro bảo mật.

Thao tác “Save as PDF” không tự bảo đảm mọi metadata hay nội dung ẩn đã được loại bỏ. Cần kiểm tra **tệp đầu vào, quy trình chuyển đổi và tệp đầu ra**.

### 4.4. Excel/CSV: sheet ẩn, dữ liệu rộng và công thức

Bảng tính có thể chứa:

- Hidden rows/columns/sheets, named ranges và comments.
- Bảng nhiều người, dữ liệu nhạy cảm ở cột khác với cột mục tiêu.
- Pivot cache, external links hoặc dữ liệu liên kết tới workbook khác.
- Formula có thể gây rủi ro khi mở hoặc xuất lại.

CSV không có sheet ẩn nhưng có thể chứa dữ liệu hàng loạt và **formula injection** nếu một ô được mở bằng ứng dụng bảng tính. Cần bảo vệ người đọc/nhân viên xử lý khi xuất và mở; không coi CSV là văn bản thuần vô hại chỉ vì phần mở rộng đơn giản.

### 4.5. Audio, video và transcript

Âm thanh/video có thể chứa:

- Giọng nói, hình ảnh khuôn mặt và cuộc trò chuyện của người khác.
- Vị trí, thời điểm, metadata thiết bị hoặc phụ đề nhúng.
- Bối cảnh nhạy cảm do người nói tự tiết lộ.
- Transcript/nhãn/embedding được tạo trong bước xử lý tiếp.

Khi tích hợp speech-to-text hoặc phân tích AI, phải kiểm tra **mục đích, bên nhận, quyền và thời hạn** của cả file gốc lẫn dữ liệu được tạo mới.

### 4.6. ZIP và tệp nén

Tệp nén có thể chứa cả cây thư mục người dùng không chủ ý cung cấp, hoặc một lượng dữ liệu rất lớn sau giải nén. Nó cũng tạo rủi ro kỹ thuật:

- Nhiều tệp lồng nhau, nested archives.
- Tên đường dẫn hoặc cấu trúc có thể dẫn đến **path traversal** khi giải nén không an toàn.
- **Decompression bomb**, kích thước mở rộng lớn hoặc số lượng tệp không giới hạn.
- Archive mã hóa không thể quét theo quy trình hiện tại.

Chỉ chấp nhận tệp nén nếu **mục đích thật sự cần** và có giới hạn, sandbox, validation và luồng xử lý phù hợp. Một file ZIP được người dùng đặt tên “bảng điểm” không chứng minh nội dung chỉ có bảng điểm.

### 4.7. Ma trận loại tệp

| Loại tệp | Dữ liệu ngoài ý muốn | Điểm kiểm tra |
| --- | --- | --- |
| Ảnh | EXIF/GPS, nền ảnh, người khác | Metadata, loại ảnh, preview, vùng che |
| PDF | Text layer, comment, attachment, metadata | Parser phù hợp, kiểm tra redact và bản dẫn xuất |
| DOCX/PPTX | Revision, comment, author, embedded content | Inspect nội dung ẩn và conversion |
| XLSX/CSV | Hidden sheet, cột dư, công thức, dữ liệu hàng loạt | Schema, scope, formula-injection khi xuất |
| Audio/video | Giọng/khuôn mặt, metadata, transcript | Loại nội dung, mục đích xử lý tiếp, vendor |
| ZIP/archive | Nhiều loại tệp, nested, đường dẫn, dữ liệu lớn | Giới hạn giải nén, duyệt thành phần, chống traversal |
| Tệp mã hóa/password-protected | Nội dung chưa thể kiểm tra | Chính sách từ chối hoặc xử lý theo tuyến kiểm soát riêng |

## 5. Đánh giá rủi ro: không chỉ là malware

Quét mã độc là một kiểm soát **an ninh** quan trọng. Nhưng một tệp an toàn về mã độc vẫn có thể gây hại cho quyền riêng tư.

| Rủi ro | Ví dụ | Hậu quả đối với cá nhân |
| --- | --- | --- |
| **Thu quá mức** | Bảng điểm kèm địa chỉ, hồ sơ y tế không cần | Dữ liệu nhạy cảm được giữ/chia sẻ ngoài mục đích |
| **Tiết lộ người thứ ba** | File điểm có tên cả lớp | Người khác bị thu dữ liệu không có ngữ cảnh rõ |
| **Truy cập sai quyền** | Giáo viên lớp A xem file lớp B | Lộ hồ sơ học tập hoặc giấy tờ |
| **Chia sẻ ngoài phạm vi** | Dịch vụ OCR nhận toàn bộ PDF thay vì phần cần | Mở rộng bên nhận và mục đích xử lý |
| **Lưu giữ quá lâu** | File tạm, preview, OCR text không hết hạn | Dữ liệu tồn tại sau khi mục đích kết thúc |
| **Suy luận ngoài mục đích** | Nội dung giấy tờ được index cho tìm kiếm/AI | Tạo hồ sơ/suy luận không được đánh giá |
| **Lộ qua log/URL** | Ghi tên file, token tải hoặc nội dung lỗi | Tiết lộ ngoài vòng kiểm soát file chính |
| **Tái xuất hiện sau xử lý** | Backup/queue tái tạo metadata đã xóa | Tiếp tục sử dụng ngoài trạng thái hợp lệ |
| **Lạm dụng file** | File chứa script, macro hoặc nested archive | Lộ dữ liệu hoặc gián đoạn qua khai thác xử lý tệp |

**Rủi ro tới tổ chức** như phạt, thiệt hại tài chính và uy tín có thể cần theo dõi thêm. Nhưng đánh giá privacy cần nêu **cá nhân nào bị tác động, bằng cách nào và mức độ không chắc chắn**.

## 6. Kiến trúc tiếp nhận an toàn: không công bố file khi chưa kiểm tra

Một thiết kế tham khảo có thể sử dụng **vùng tiếp nhận tạm/quarantine**, tách khỏi nơi nhân viên hoặc người dùng khác có thể tải file.

### 6.1. Sơ đồ luồng

~~~~mermaid
flowchart TD
    A[Người dùng chọn tệp] --> B[UI hướng dẫn phạm vi và mục đích]
    B --> C[API xác minh tài khoản, quyền, purpose và upload session]
    C --> D[Upload vào vùng tạm private]
    D --> E[Kiểm tra size, type, cấu trúc và toàn vẹn]
    E --> F[Security scan trong môi trường cách ly]
    F --> G[Phân loại PII/metadata và kiểm tra mục đích]
    G --> H{Đủ điều kiện sử dụng?}
    H -->|Không| I[Từ chối / yêu cầu sửa / review có kiểm soát]
    H -->|Có| J[Chấp nhận vào kho theo purpose và tenant]
    J --> K[Preview/OCR/index chỉ khi cần]
    K --> L[Thực hiện nghiệp vụ với quyền tối thiểu]
    L --> M[Retention, quyền cá nhân và kết thúc vòng đời]
    I --> N[Hủy/giới hạn tệp tạm theo chính sách]
    E --> O[Fail-safe khi lỗi kiểm tra]
    F --> O
    G --> O
    O --> P[Trạng thái chờ xử lý / cách ly, không công bố file]
~~~~

**Đây là kiến trúc tham khảo**. Các bước có thể được triển khai khác nhau tùy nghiệp vụ, nhưng phải giữ bất biến: **tệp chưa qua các kiểm tra bắt buộc không được đưa vào luồng dùng chung**, và trạng thái phải phản ánh thực tế.

### 6.2. Bất biến quan trọng

1. Upload session chỉ được tạo khi người gửi **được phép** thực hiện thao tác trong đúng hồ sơ/tenant/mục đích.
2. Tệp tạm được lưu **private**, không lập tức thành URL công khai hoặc index tìm kiếm.
3. Không tin **tên tệp, MIME do client khai, Content-Type hay phần mở rộng** như bằng chứng duy nhất của nội dung.
4. Các kiểm tra cấu trúc, giới hạn tài nguyên và scan phù hợp phải được thực hiện ở môi trường kiểm soát.
5. Nếu bước bắt buộc **timeout, crash hoặc không kiểm tra được**, hệ thống không tự đổi trạng thái thành ACCEPTED.
6. File được chấp nhận chỉ đi tới dịch vụ và người nhận **đúng mục đích đã thẩm định**.
7. Mọi bản phát sinh (preview, thumbnail, OCR text, index) có **owner, ACL và vòng đời**.
8. Quy trình sửa/xóa/hạn chế hoặc chấm dứt mục đích phải xét file gốc **và** các bản liên quan.
9. Log, metric và hồ sơ audit không sao chép thêm dữ liệu cá nhân vượt nhu cầu.

### 6.3. Trạng thái nên rõ ràng

| Trạng thái minh họa | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **INITIATED** | Phiên upload được tạo | File đã gửi thành công |
| **UPLOADED_QUARANTINED** | Tệp đã vào vùng tiếp nhận tạm | Nội dung đã được kiểm tra hoặc cho phép đọc |
| **VALIDATING** | Đang kiểm tra loại, giới hạn, cấu trúc, metadata | File hợp lệ hoàn toàn |
| **SCANNING** | Đang quét theo policy | Đã sạch mọi mã độc hoặc không chứa PII |
| **REVIEW_REQUIRED** | Cần người có thẩm quyền đánh giá phạm vi hoặc trường hợp đặc biệt | File đã được sử dụng cho nghiệp vụ |
| **REJECTED** | Không chấp nhận file theo kết quả/tiêu chí đã xác định | Có quyền giữ file vô thời hạn |
| **ACCEPTED_FOR_PURPOSE** | File được phép đưa vào luồng đã xác định | Được phép dùng cho mục đích bất kỳ |
| **PROCESSING** | Đang OCR/chuyển đổi/trích xuất trong phạm vi | Mọi bản dẫn xuất đã được quản trị |
| **PURGED / RETAINED_UNDER_RULE** | Vòng đời theo kết quả và điều kiện lưu | File đã bị xóa khỏi mọi bản sao ở mọi nơi |

Tách **trạng thái file**, **trạng thái nghiệp vụ**, **trạng thái bản dẫn xuất** và **tình trạng quyền của cá nhân** khi chúng có vòng đời khác nhau. Một boolean **uploaded=true** không đủ.

## 7. Kiểm tra loại tệp và giới hạn tài nguyên

### 7.1. Kiểm tra ở client chỉ giúp trải nghiệm

Giao diện có thể gợi ý chấp nhận PDF hoặc ảnh và hiển thị kích thước tối đa. Nhưng người gửi có thể gọi API trực tiếp, sửa header, đổi phần mở rộng hoặc gửi multipart không đúng mong đợi.

**Server phải xác minh lại**:

- Người gửi và quyền với hồ sơ đích.
- Mục đích và loại file được chấp nhận theo chức năng.
- Kích thước **bytes thực**, số trang/frame/pixel khi cần.
- Kiểu nội dung thực qua parser/file signature đáng tin cậy trong phạm vi hỗ trợ.
- Cấu trúc file, dữ liệu bị hỏng, embedded content và format đặc biệt.
- Giới hạn số tệp, tần suất gửi, tổng dung lượng và quota theo rủi ro.
- Tài nguyên tiêu thụ sau giải nén/chuyển đổi/OCR.

Không có một giới hạn số MB/số trang **phù hợp toàn cầu**. Hạn mức cần dựa vào mục đích, thiết bị, khả năng xử lý, mức rủi ro và nhu cầu tiếp cận.

### 7.2. Tên file là dữ liệu không đáng tin cậy

Tên file có thể chứa họ tên, mã số, ký tự đặc biệt, chuỗi path traversal hoặc nội dung dùng để đánh lừa UI.

Nên:

- Tạo **object key ngẫu nhiên** do server quản lý; không dùng nguyên tên file làm đường dẫn.
- Lưu tên gốc tối thiểu khi có mục đích thật; escape đúng ngữ cảnh khi hiển thị.
- Không đưa tên file gốc vào URL công khai, log rộng quyền hoặc notification nếu không cần.
- Ngăn overwrite ngoài chủ thể/tenant ngay cả khi hai người dùng cùng đặt tên.
- Không dùng chuỗi từ client làm quyền truy cập hoặc nơi lưu.

### 7.3. Tệp nén, số lượng phần tử và zip bomb

Nếu có archive, kiểm soát:

1. Định dạng và kiểu nén được chấp nhận.
2. Số cấp nested tối đa phù hợp.
3. Tổng dung lượng **sau giải nén** và số phần tử.
4. Đường dẫn tuyệt đối, đường dẫn đi lên thư mục và symlink/hardlink nếu liên quan.
5. Tệp hỗn hợp, extension lừa, encrypted nested entry.
6. Timeout/CPU/memory/storage và dọn dẹp khi lỗi.

Một ZIP 2 MB có thể mở rộng thành dung lượng rất lớn. **Chỉ kiểm tra kích thước upload không đủ** để bảo vệ hệ thống và những file khác.

### 7.4. File mã hóa hoặc không đọc được

Khi parser hoặc scanner không thể đánh giá nội dung:

- **Không mặc định là sạch**.
- Xác định chính sách từ chối, yêu cầu người dùng nộp lại hoặc chuyển tuyến xem xét có kiểm soát.
- Hạn chế quyền tiếp cận trong khi chờ.
- Phản hồi đủ hữu ích mà **không tiết lộ nội dung nhạy cảm qua thông báo lỗi**.
- Không tự phá mã hóa hoặc yêu cầu mật khẩu qua email không bảo vệ chỉ để nhanh xử lý.

Quy trình thực tế phải cân nhắc nhu cầu bảo vệ tài liệu, yêu cầu chứng cứ và khả năng tiếp cận của người dùng.

## 8. Tách malware scanning, DLP và đánh giá nội dung

Ba hoạt động liên quan nhưng **khác mục tiêu**.

### 8.1. So sánh

| Hoạt động | Câu hỏi | Có thể phát hiện | Không tự chứng minh |
| --- | --- | --- | --- |
| **File validation** | File có đúng loại/cấu trúc, kích thước và phạm vi cho phép? | File giả extension, lỗi cấu trúc, giới hạn bị vượt | Nội dung không có dữ liệu cá nhân dư |
| **Malware/security scanning** | File có dấu hiệu độc hại hoặc rủi ro thực thi? | Mẫu mã độc, nội dung nguy hiểm đã biết, một số khai thác | Không có PII hoặc không bao giờ chứa mã độc |
| **DLP/PII classification** | Có dữ liệu ngoài mục đích hoặc nhạy cảm cần review không? | Mẫu định danh, từ khóa, nhận dạng một số dữ liệu có cấu trúc | Đã tìm ra mọi trường hợp, kể cả ảnh scan/ẩn/biến thể |
| **Human/content review** | Nội dung có phù hợp mục đích và bằng chứng không? | Ngữ cảnh khó tự động đánh giá, thông tin bên thứ ba | Đã có căn cứ pháp lý hoặc loại trừ mọi lỗi con người |

### 8.2. DLP không phải phán quyết cuối cùng

DLP có thể gặp:

- **False positive:** một chuỗi số học hoặc mã môn học trông giống số định danh.
- **False negative:** ảnh scan nghiêng, chữ viết tay, tiếng Việt không dấu, phần bị che, file có font/encoding lạ.
- **Giới hạn cấu trúc:** PDF attachment, bảng ẩn, OCR layer, tệp mã hóa hoặc nested archive.
- **Giới hạn ngữ cảnh:** một số định danh là cần thiết cho mục đích đã thẩm định; số khác là ngoài phạm vi.

Khi hệ thống báo “có dữ liệu nhạy cảm”, cần quy trình **phân loại, chuyển tuyến, kiểm tra quyền và lựa chọn xử lý**, không tự xóa bừa hoặc gửi toàn bộ tệp cho nhiều nhân viên xem.

### 8.3. Kiểm soát chính công cụ quét

Scanner, dịch vụ OCR hoặc công cụ DLP **cũng là một điểm xử lý dữ liệu cá nhân**. Cần đánh giá:

- Chạy nội bộ, trên môi trường riêng hay chuyển file cho nhà cung cấp?
- Có giữ file gốc, kết quả trích xuất, log hoặc mẫu phục vụ cải tiến không?
- Có sử dụng dữ liệu để huấn luyện mô hình hoặc hỗ trợ sản phẩm khác không?
- Dữ liệu được lưu ở đâu và nhân viên/vendor nào xem được?
- Có hỗ trợ xóa/hạn chế và đáp ứng nghĩa vụ liên quan không?
- Quét trong vùng cách ly thế nào để không phát sinh đường đọc ngoài quyền?

Không nói “chúng tôi không chia sẻ dữ liệu” nếu file được gửi tới một dịch vụ quét bên ngoài chưa được đánh giá.

## 9. Redaction, loại metadata và chuyển đổi an toàn

### 9.1. Những mục đích khác nhau của xử lý

- **Ẩn thông tin trên giao diện:** che khi preview, chưa chắc xóa khỏi file gốc.
- **Xóa metadata:** loại thông tin về tác giả, vị trí hoặc thiết bị trong bản được xử lý.
- **Redaction thực sự:** loại bỏ nội dung nhạy cảm khỏi bản được dùng/chia sẻ để không khôi phục bằng cách copy, mở layer hoặc xem properties.
- **Tách trang hoặc trích trường:** chỉ lấy phần cần thiết cho nghiệp vụ.
- **Sanitization/content disarm:** loại hoặc vô hiệu thành phần chủ động rủi ro khi cần, có thể làm thay đổi chức năng tệp.

Đừng đánh đồng các thao tác này. Một ảnh được vẽ hình chữ nhật lên thông tin vẫn có thể còn bản gốc ở storage; một PDF được che bằng overlay có thể vẫn chứa text nguyên vẹn.

### 9.2. Nguyên tắc chọn cách xử lý

1. Xác định **nội dung thật cần** và tính hợp lệ của việc thay đổi tệp.
2. Kiểm tra loại file và phương pháp sanitization/redaction phù hợp.
3. Tạo bản được phép sử dụng, bảo vệ bản gốc theo cơ sở và mục đích riêng nếu cần giữ.
4. Kiểm tra lại bản kết quả bằng **parser, trích text, metadata inspection và preview**, không chỉ nhìn ảnh.
5. Giới hạn dữ liệu trong log và bản tạm của công cụ xử lý.
6. Lưu record rằng đã xử lý và phiên bản công cụ ở mức cần thiết.
7. Phản hồi người dùng nếu tệp bị thay đổi làm thiếu thông tin cần thiết; có quy trình nộp lại.

### 9.3. Cẩn trọng với tài liệu làm bằng chứng

Trong một số quy trình, **bản gốc** hoặc metadata có thể quan trọng để xác minh nguồn gốc hoặc chống giả mạo. Không tự xóa/sửa chứng cứ mà chưa đánh giá yêu cầu nghiệp vụ và pháp lý.

Một thiết kế có thể:

- Giữ bản gốc trong kho có quyền hạn chế **chỉ khi có căn cứ và thời hạn phù hợp**.
- Sinh bản đã giảm dữ liệu dùng cho người xét và các hệ thống downstream.
- Cấm dùng bản gốc cho analytics hoặc AI ngoài phạm vi.
- Có cơ chế đối chiếu/đánh giá và kết thúc vòng đời riêng.

**Giữ bản gốc** không có nghĩa cấp cho mọi người cùng quyền mở bản gốc.

### 9.4. Người dùng tự che dữ liệu trước khi gửi

Công cụ có thể hướng dẫn hoặc hỗ trợ chọn vùng che trên thiết bị, nhưng cần:

- Giải thích **che trước khi upload** khác che sau khi server đã nhận file.
- Không quảng cáo “đã xóa vĩnh viễn” nếu công cụ chỉ vẽ overlay.
- Bảo đảm bản gửi đi là bản đã xử lý thật; tránh upload nguyên bản song song.
- Có lối cho người dùng không thể tự che hoặc tài liệu không được phép thay đổi.
- Kiểm tra nội dung khác còn lộ trong metadata, thumbnail hoặc trang bên cạnh.

## 10. Kiểm soát truy cập theo chủ thể, hồ sơ và mục đích

Một file “không có mã độc” vẫn phải **không thể được xem bởi người không có quyền**.

### 10.1. Những đối tượng cần gán

| Thuộc tính | Mục đích |
| --- | --- |
| **Upload ID và object key** | Định danh nội bộ ngẫu nhiên, tránh phụ thuộc tên gốc |
| **Data subject / hồ sơ** | Biết file liên quan đến ai; có thể có người thứ ba |
| **Uploader / authorized representative** | Phân biệt người gửi với chủ thể và người đại diện |
| **Tenant/organization** | Ngăn truy cập chéo tổ chức |
| **Purpose ID** | Giới hạn dùng file cho hoạt động cụ thể |
| **File class / sensitivity** | Chọn biện pháp bảo vệ phù hợp |
| **Processing state** | Không cho đọc trước khi vượt kiểm tra bắt buộc |
| **Recipient / viewer roles** | Xác định ai được xem bản gốc, preview và dữ liệu trích xuất |
| **Retention and rights state** | Giới hạn vòng đời theo yêu cầu, ngoại lệ và thay đổi trạng thái |

### 10.2. Mẫu quyền truy cập

| Vai trò | Bản gốc | Bản đã giảm dữ liệu | OCR text / metadata | Ghi chú |
| --- | --- | --- | --- | --- |
| Người upload | Có thể truy cập file của mình theo chức năng | Khi chức năng cho phép | Theo quyền và thông báo | Không được xem file người khác chỉ vì biết URL |
| Nhân viên xét hồ sơ | Chỉ nếu cần và được duyệt | Ưu tiên bản phục vụ đúng nghiệp vụ | Chỉ trường cần | Scope theo case, tenant và mục đích |
| Support | Theo ticket và mức cần thiết | Có thể cần view giới hạn | Không mặc định đọc toàn bộ | Không dùng quyền admin phổ thông |
| Data analyst | Thường không cần bản gốc | Có thể cần thống kê không định danh khi phù hợp | Chỉ theo mục đích được duyệt | Không dùng file upload như dữ liệu huấn luyện mặc định |
| Service OCR/scanner | Đúng phiên xử lý và mục đích | Theo input được phê duyệt | Có thể tạo bản dẫn xuất | Service account quyền tối thiểu và vòng đời |
| Vendor | Chỉ những phần được phép, hợp đồng/điều kiện phù hợp | Ưu tiên dữ liệu tối thiểu | Khi thẩm định | Có audit, xóa/return theo trách nhiệm |

Đây là **mẫu quản trị**, không phải RBAC áp dụng sẵn. Cần triển khai kiểm tra quyền tại **server-side API, object storage, CDN, preview, download và hệ thống dẫn xuất**.

### 10.3. Broken object-level authorization

Nếu endpoint cho phép:

~~~~text
GET /api/files/file-12345
~~~~

Không thể xem **biết file ID** là có quyền đọc. Server phải xác minh danh tính, tenant, case, mục đích, trạng thái và đối tượng được phép.

Các test bắt buộc gồm:

- Người B đoán file ID của người A.
- Tenant C biết URL ảnh preview của tenant A.
- Nhân viên hết quyền hoặc bị chuyển bộ phận truy cập link cũ.
- Người upload xóa tài khoản nhưng URL cũ vẫn truy cập được.
- File chưa scan xong bị gọi API preview/download.
- Service account OCR thử đọc một bucket ngoài phạm vi.

### 10.4. Không trả file qua URL công khai

Đường dẫn tải xuống cần có kiểm tra quyền và kênh bảo vệ phù hợp. Nếu dùng signed URL, phải:

- Chỉ tạo cho người đã được phép với **đúng object, thao tác và phạm vi**.
- Đặt thời hạn phù hợp; hạn chế phát tán qua log, referrer, cache hoặc chat.
- Xác định khả năng thu hồi/giới hạn khi quyền thay đổi.
- Không cho phép liệt kê bucket hoặc truy cập object khác bằng cách đổi đường dẫn.
- Kiểm soát các bản thumbnail, OCR text và preview không có mức bảo vệ thấp hơn.

Signed URL **không phải chính sách quyền tự đầy đủ**. Người cầm URL trong thời gian hiệu lực có thể sử dụng nó theo thiết kế, nên cần đánh giá cách cấp phát và rò rỉ token.

## 11. Upload trực tiếp lên object storage và upload phân mảnh

Ứng dụng quy mô lớn thường dùng cơ chế **pre-signed upload URL** hoặc multipart/resumable upload. Các kỹ thuật này cần được review ở cả lớp ứng dụng và storage.

### 11.1. Luồng minh họa

~~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as App API
    participant S as Private upload storage
    participant W as Validation / scan worker
    participant P as Purpose-scoped storage
    U->>API: Xin upload session theo hồ sơ và purpose
    API->>API: Kiểm tra quyền, loại file, quota, trạng thái
    API-->>U: Token/URL giới hạn phạm vi, hiệu lực
    U->>S: Gửi tệp vào vùng quarantine
    S-->>API: Object event / upload reference
    API->>W: Xác minh size, type, cấu trúc và scan
    W-->>API: Kết quả kiểm tra gắn upload ID
    API->>API: Đánh giá phạm vi và trạng thái
    API->>P: Chuyển bản được chấp nhận theo purpose
    API-->>U: Trạng thái tiếp nhận/được chấp nhận
~~~~

Đây là **sơ đồ logic**; việc xác nhận object event có thể bất đồng bộ, trùng hoặc đến muộn. Quyền truy cập file sau upload phải được server phê duyệt độc lập với việc storage đã nhận bytes.

### 11.2. Những điểm dễ quên

- Token upload cần ràng buộc với **user/tenant/case/purpose**, object key hoặc phạm vi đã cấp, giới hạn thao tác và hiệu lực.
- Sau upload phải **kiểm tra lại object thực tế**; không tin trước rằng client đã dùng đúng Content-Type hoặc size.
- Không cho người dùng chọn arbitrary object key dẫn tới overwrite file khác.
- Có cách loại bỏ **multipart parts bỏ dở** và file rác khi quá hạn.
- Retry/resume không làm bỏ qua bước scan hoặc tạo bản công bố mới ngoài kiểm soát.
- Khi trạng thái quyền hoặc mục đích thay đổi giữa lúc upload, hệ thống phải kiểm tra lại trước khi dùng.
- Callback hoặc event từ storage cần xác thực nguồn, liên kết đúng upload ID và tránh replay.
- Object mặc định private; staging không phải kho lâu dài cho dữ liệu người dùng.

### 11.3. Race condition: tệp đã gửi nhưng chưa được chấp nhận

Giả sử service preview lắng nghe event **ObjectCreated** và tự tạo link trước khi worker scan xong. Khi đó người dùng hoặc nhân viên có thể xem **tệp chưa được xác minh**.

Cách giảm rủi ro:

1. Event tạo object chỉ đánh dấu **UPLOADED_QUARANTINED**.
2. Worker scan/classify trả kết quả gắn object checksum/version.
3. Decision service chuyển trạng thái theo các điều kiện đã phê duyệt.
4. Downstream chỉ tiếp nhận event **FILE_ACCEPTED_FOR_PURPOSE** từ nguồn được phép.
5. API download/preview luôn kiểm tra trạng thái và quyền ở thời điểm truy cập.

Đổi tên sự kiện không đủ; phải kiểm thử rằng các consumer **thực sự không nhận tệp trước điểm phê duyệt**.

## 12. Preview, OCR, search index và dữ liệu dẫn xuất

Một upload có thể tạo **nhiều bản dữ liệu mới**. Đặc biệt, OCR và AI làm nội dung trong tệp dễ tìm kiếm hoặc kết hợp với nguồn khác.

### 12.1. Ma trận dẫn xuất

| Dữ liệu/bản dẫn xuất | Sinh ra từ đâu? | Rủi ro riêng |
| --- | --- | --- |
| Thumbnail | Ảnh/PDF | Lộ hình ảnh nhạy cảm trong cache/CDN |
| Preview PDF/HTML | Tài liệu văn phòng hoặc ảnh | Nội dung ẩn, liên kết hoặc script không an toàn |
| OCR text | Ảnh hoặc PDF scan | Dữ liệu từng khó tìm trở thành toàn văn có thể tìm kiếm |
| Transcript | Audio/video | Lộ hội thoại của người khác, metadata bổ sung |
| Index tìm kiếm | Text/OCR/metadata | Truy cập chéo, retention khác file gốc |
| Embedding/vector | Nội dung tệp | Có thể liên kết hồ sơ hoặc tiết lộ thông tin khi truy vấn |
| Nhãn phân loại | DLP hoặc AI | Gắn nhãn nhạy cảm/đánh giá sai về cá nhân |
| Báo cáo/xuất tệp | Bản gốc hoặc dữ liệu trích | Nhân bản và chia sẻ ngoài phạm vi |

### 12.2. Không tự bật OCR cho mọi file

Nếu nghiệp vụ chỉ cần nhân viên xác nhận **trang đầu thể hiện kết quả**, việc OCR toàn bộ tài liệu hoặc tạo vector embedding của năm trang có thể vượt nhu cầu.

Cần quyết định:

- OCR phần nào, vì mục đích gì?
- Có thật sự cần giữ toàn văn sau khi trích dữ liệu cần thiết?
- Có bản sao thô/metadata trong cache, log, vector store hoặc vendor?
- Có cần tìm kiếm nội dung theo cá nhân hay chỉ đọc trong từng hồ sơ?
- Nếu dữ liệu bị sửa/xóa, những dẫn xuất nào phải cập nhật hoặc ngừng sử dụng?

### 12.3. Render file không đáng tin cậy

Preview service có thể phải xử lý tài liệu lạ, macro, script hoặc đường dẫn ngoài. Nên sử dụng trình xử lý cách ly, định dạng đầu ra được kiểm soát, giới hạn tài nguyên và chính sách trình duyệt phù hợp.

Không hiển thị trực tiếp HTML/SVG hoặc nội dung có khả năng thực thi từ người dùng trong vùng tin cậy của ứng dụng. Với việc trả file xuống, cần đánh giá **Content-Type, Content-Disposition, chính sách CSP, download behavior** và định dạng phục vụ thực tế.

**Security rendering** là điều kiện hỗ trợ privacy; nhưng render an toàn về script không chứng minh tệp đã được xử lý đúng mục đích.

### 12.4. Quyền trên dẫn xuất không được rộng hơn mục đích gốc

Nếu nhân viên xét hồ sơ được phép xem một bản PDF, không có nghĩa toàn bộ OCR text có thể đổ vào search index chung để mọi nhân viên truy vấn.

Một nguyên tắc thiết kế:

> Bản dẫn xuất phải có **liên kết nguồn, mục đích, quyền truy cập, retention và hành vi thực hiện quyền** được xác định, chứ không chỉ có khóa ngoại tới file gốc.

## 13. File upload và nhà cung cấp dịch vụ

Các bước có thể chuyển dữ liệu tới:

- Object storage và CDN.
- Malware scanning, DLP hoặc content disarm.
- OCR, speech-to-text, document conversion.
- AI/LLM để phân loại hoặc trích thông tin.
- Dịch vụ email, hỗ trợ, ticketing.
- Công cụ search, analytics hoặc cloud logging.

### 13.1. Những câu hỏi trước khi gửi tệp cho vendor

1. Đơn vị nào nhận nội dung gốc, dữ liệu trích hoặc chỉ metadata?
2. Vai trò xử lý, mục đích và điều kiện/chế định pháp lý nào liên quan?
3. Dữ liệu được chuyển/lưu ở đâu; có nhà thầu phụ?
4. Vendor có giữ tệp để huấn luyện, chẩn đoán hoặc cải tiến dịch vụ không?
5. Có thể hạn chế loại trường hoặc chỉ gửi trang/phần cần thiết không?
6. Khi người gửi sửa hoặc yêu cầu xóa, bên nhận phối hợp như thế nào?
7. Có điều kiện xử lý file lỗi, log tạm, cache và retention không?
8. Có cơ chế chứng minh đã gửi, nhận, thực hiện hoặc từ chối xử lý không?

Không nên tự gửi file tới một API AI chỉ vì nó trích xuất thông tin tốt. **Độ chính xác kỹ thuật không thay điều kiện xử lý dữ liệu**.

### 13.2. Không đồng nhất trạng thái bên nhận

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Submitted** | Tổ chức đã gửi một yêu cầu tới vendor |
| **Accepted/acknowledged** | Vendor đã nhận yêu cầu/tác vụ |
| **Processing/completed claimed** | Vendor báo xử lý theo giao thức |
| **Verified per agreed method** | Đối soát kết quả bằng phương pháp và giới hạn đã chấp thuận |

Đối với xóa hoặc chấm dứt mục đích, không kết luận “đã xóa toàn bộ” chỉ vì API trả HTTP 200 hoặc một bên nói đã nhận yêu cầu.

## 14. Thông báo và trải nghiệm người dùng khi upload

### 14.1. Người gửi cần biết điều gì?

Ngay tại điểm upload, thông tin theo ngữ cảnh có thể trả lời:

- **Vì sao** cần file, chỉ những phần nào cần?
- Loại và định dạng nào được phép gửi?
- Có thể che hoặc loại dữ liệu không liên quan không?
- File được lưu và dùng vào **mục đích nào**, có OCR/AI hoặc nhân viên xét không?
- Có chia sẻ cho bên cung cấp dịch vụ hoặc bộ phận nào khi cần thông báo?
- Thời hạn/tiêu chí lưu được áp dụng thế nào?
- Khi gửi nhầm, cần sửa, rút hồ sơ hoặc thực hiện quyền thì dùng kênh nào?

Thông báo chi tiết có thể liên kết tới nội dung đầy đủ đã được thẩm định. Không nhồi tất cả chi tiết vào một hộp thoại dài nhưng cũng không che điều trọng yếu phía sau liên kết khó tìm.

### 14.2. Ví dụ thông báo tốt hơn

**Mơ hồ:**

> “Tải tài liệu lên. Bằng việc tải lên, bạn đồng ý chúng tôi có thể sử dụng tài liệu cho mọi mục đích cần thiết.”

**Dự thảo rõ hơn, cần đối chiếu với hệ thống thật:**

> “Hãy gửi trang thể hiện kết quả học tập dùng để xét điều kiện hỗ trợ học phí. Nếu phù hợp với yêu cầu hồ sơ, bạn có thể che địa chỉ, mã định danh và thông tin của người khác không liên quan. Tài liệu được nhóm xét hồ sơ được phân quyền xử lý theo mục đích đã nêu. Xem phần thông tin xử lý dữ liệu để biết bên nhận, thời hạn và cách gửi yêu cầu liên quan.”

Không dùng đoạn trên nếu nghiệp vụ **phải** thu nguyên bản hoặc hiện tại file bị gửi tới một bên nhận chưa được mô tả.

### 14.3. Thông báo khi phát hiện dữ liệu ngoài phạm vi

Nên giúp người dùng tự sửa:

> “Chúng tôi không thể xác minh rằng tệp chỉ chứa nội dung cần cho hồ sơ. Vui lòng kiểm tra các trang, thông tin ẩn hoặc dữ liệu của người khác và tải lại bản phù hợp. Nếu bạn cần giữ nguyên tài liệu để làm bằng chứng, hãy dùng kênh hỗ trợ được công bố.”

Không gửi chi tiết dữ liệu nhạy cảm đã nhận diện qua **email, snackbar, analytics event hoặc thông báo lỗi**. Không nên trả một nội dung như “chúng tôi phát hiện bệnh X và số định danh Y” cho một kênh chưa xác minh.

### 14.4. Accessibility và phương án thay thế

Người dùng có thể không biết cách xóa EXIF, tách trang PDF hoặc sử dụng công cụ redact. Thiết kế nên:

- Có hướng dẫn bằng ngôn ngữ dễ hiểu và ví dụ không dùng dữ liệu thật.
- Hỗ trợ mobile, bàn phím và công nghệ trợ năng phù hợp.
- Có quy trình nộp tài liệu thay thế khi thiết bị không hỗ trợ.
- Không tự từ chối hồ sơ chỉ vì định dạng bị giới hạn nhưng không có lối xử lý hợp lý.
- Không ép gửi giấy tờ qua kênh kém bảo vệ khi upload thất bại.

## 15. Lưu giữ, xóa, thay thế và quyền của cá nhân

### 15.1. File không chỉ nằm trong bảng upload

~~~~mermaid
flowchart LR
    F[Tệp upload gốc] --> Q[(Staging/quarantine)]
    F --> O[(Object storage)]
    O --> T[(Thumbnail/preview)]
    O --> X[(OCR/transcript)]
    X --> I[(Search/vector index)]
    O --> C[(Cache/CDN)]
    O --> B[(Backup/snapshot)]
    O --> V[Vendor/processor]
    X --> R[(Report/export)]
    Q --> E[Lifecycle + rights orchestration]
    O --> E
    T --> E
    X --> E
    I --> E
    C --> E
    B --> E
    V --> E
    R --> E
~~~~

Sơ đồ mô tả những điểm **cần kiểm kê khi có**. Không phải hệ thống nào cũng tạo đủ mọi bản, và không phải yêu cầu xóa nào cũng buộc xóa tức thì mọi loại bản ở cùng một cách; phải xét điều kiện và ngoại lệ áp dụng.

### 15.2. Retention theo trạng thái và đối tượng

| Loại dữ liệu | Câu hỏi retention |
| --- | --- |
| File upload chưa hoàn tất | Bao lâu thì xóa staging/multipart parts bỏ dở? |
| File bị từ chối | Có cần giữ bằng chứng tối thiểu? Nội dung tệp thô có thể hủy sớm hơn không? |
| File đang xét hồ sơ | Đến mốc nào còn cần cho mục đích đã nêu? |
| File hoàn tất hồ sơ | Có nghĩa vụ hoặc lý do hợp lệ để lưu tiếp không? |
| Bản preview/OCR/index | Có lý do giữ sau khi bản gốc hết mục đích? |
| Tệp xuất/backup | Ai quản lý vòng đời, quyền đọc và kiểm soát restore? |
| Bản ở vendor | Thời hạn, phương thức xác nhận và giới hạn thu hồi? |
| Log và hồ sơ kiểm toán | Cần giữ những trường nào để giải trình mà không tạo kho PII thứ hai? |

Mỗi loại cần **mục đích, thời hạn hoặc tiêu chí được thẩm định, owner và cách kiểm tra thực thi**. Không tự đặt một con số ngày duy nhất cho toàn bộ tệp.

### 15.3. Các yêu cầu của chủ thể dữ liệu

Một file có thể liên quan đến quyền:

- **Truy cập:** cung cấp thông tin/bản dữ liệu thuộc phạm vi qua kênh an toàn; bảo vệ dữ liệu của người khác.
- **Sửa:** thay thế tệp lỗi hoặc sửa thông tin được trích, đồng bộ dẫn xuất liên quan khi cần.
- **Xóa:** xét điều kiện và ngoại lệ, xóa hoặc giới hạn bản thuộc phạm vi và điều phối bên nhận.
- **Hạn chế/phản đối:** kiểm soát hoạt động sử dụng theo mục đích liên quan khi quyền áp dụng.
- **Rút đồng ý:** với những hoạt động thực sự dựa vào đồng ý, cập nhật xử lý theo điều kiện tương ứng.
- **Chuyển dữ liệu:** nếu quyền và điều kiện áp dụng, xử lý phạm vi/định dạng/kênh thích hợp.

**Không khẳng định mọi người có mọi quyền trong mọi hoàn cảnh.** Luật, loại dữ liệu, quan hệ xử lý và ngoại lệ quyết định yêu cầu cụ thể.

### 15.4. Khi thay một tệp mới

Người học tải lại “bảng điểm mới” không nên khiến tệp cũ tiếp tục được chọn ngẫu nhiên làm căn cứ:

- Version và trạng thái nguồn nào có hiệu lực?
- Bản cũ có phải giữ vì hồ sơ/lý do hợp lệ không? Nếu có, ai được xem?
- OCR, cache, preview và dữ liệu phân tích nào phải cập nhật?
- Nếu consumer xử lý sự kiện upload cũ sau sự kiện mới, làm sao ngăn ghi đè?
- Có phản hồi người dùng đúng về việc tệp mới đã được chấp nhận hay mới nhận vào quarantine?

### 15.5. Chống data resurrection

Khi file bị xóa hoặc thay, một job retry có thể tạo lại thumbnail hoặc OCR text từ bản cũ. Backup restore có thể làm sống lại object trong vùng đang phục vụ.

Một cơ chế có thể gồm:

1. File version, trạng thái quyền và mục đích được quản lý tập trung.
2. Event downstream chỉ xử lý nếu phiên bản và trạng thái còn hợp lệ.
3. Tombstone hoặc trạng thái thu hồi phù hợp cho bản hết quyền sử dụng.
4. Quy trình đối soát sau retry, migration và restore.
5. Chặn quyền download/index của bản cũ trước khi các bản dẫn xuất được xử lý đầy đủ theo chính sách.

Không cần lưu vĩnh viễn toàn bộ nội dung đã xóa để chống tái tạo. Những dữ liệu trạng thái tối thiểu còn giữ cũng cần căn cứ, giới hạn quyền và vòng đời.

## 16. Audit và nhật ký không làm lộ file lần thứ hai

Việc cần giải trình **không đồng nghĩa** phải ghi nội dung, ảnh thumbnail hoặc OCR text vào log.

### 16.1. Audit record tối thiểu minh họa

~~~~json
{
  "event": "upload_file_accepted_for_purpose",
  "upload_ref": "upload-demo-019",
  "case_ref": "case-demo-042",
  "tenant_ref": "tenant-demo-01",
  "purpose_id": "scholarship_eligibility_document_review",
  "file_policy_version": "v2-draft",
  "scan_status": "passed_required_checks",
  "decision": "accepted",
  "recorded_at": "2026-11-30T09:00:00+07:00"
}
~~~~

Đây là **dữ liệu tổng hợp minh họa**, không phải dữ liệu thật. Mã tham chiếu có thể liên kết đến người học, nên không mặc định là dữ liệu ẩn danh.

### 16.2. Những trường cần hạn chế

Tránh mặc định ghi:

- Họ tên trong tên file gốc hoặc trong đường dẫn.
- Số giấy tờ, địa chỉ, thông tin sức khỏe trong lỗi DLP.
- Toàn bộ OCR text, bản base64 tệp hoặc ảnh preview.
- Pre-signed URL/token còn hiệu lực.
- Nội dung request multipart hoặc payload debug ở mức toàn tệp.

Một báo cáo sự cố hoặc ticket hỗ trợ cần có **quyền và vòng đời** cho chính bằng chứng đó. Không gửi thông tin nhạy cảm vào hệ thống chat/analytics chung chỉ để tiện điều tra.

### 16.3. Những dữ kiện audit cần cho hoạt động quyền

Có thể cần kiểm chứng:

- Ai tạo session, thuộc hồ sơ và purpose nào.
- File được nhận, kiểm tra, chấp nhận hoặc từ chối khi nào.
- Dịch vụ nào tạo dẫn xuất và bên nhận nào đã tiếp nhận.
- Ai tải/xem bản gốc hoặc preview trong phạm vi cần thiết.
- Trạng thái yêu cầu sửa/xóa và kết quả đối soát.
- Những bản nào bị lỗi, chờ xử lý hoặc giữ theo ngoại lệ đã thẩm định.

Audit phải đủ cho trách nhiệm giải trình nhưng **không biến thành kho lưu vô hạn mọi nội dung upload**.

## 17. Mẫu policy upload và metadata

Một bản đặc tả có thể giúp product, privacy, security và engineering cùng hiểu **điều được phép, điều bị cấm và cách kiểm chứng**.

### 17.1. Mẫu YAML

~~~~yaml
upload_policy:
  id: UPLOAD-PRIVACY-DEMO-009
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  feature: scholarship_evidence_upload
  purpose_id: scholarship_eligibility_document_review
  expected_data:
    - academic_results_required_for_review
  unrelated_data_guidance:
    - government_identifier_if_not_required
    - unrelated_contact_details
    - third_party_information_not_needed
    - health_information_not_required_for_purpose
  allowed_file_types:
    - application/pdf
    - image/jpeg
    - image/png
  constraints:
    max_bytes: pending_product_security_review
    max_pages: pending_approved_rule
    max_files_per_case: pending_approved_rule
  upload_pipeline:
    initial_visibility: private_quarantine
    verify_user_case_and_tenant: required
    server_side_content_validation: required
    malware_scan: required_by_reviewed_policy
    pii_scope_classification: review_required
    unscannable_file_action: hold_or_reject_under_policy
    allowed_consumer_event: file_accepted_for_purpose
  derived_outputs:
    preview: if_needed_and_reviewed
    ocr: pending_necessity_assessment
    ai_training: prohibited_without_separate_review
  access:
    original: restricted_case_reviewers_if_necessary
    preview: purpose_scoped_viewers
    cross_tenant_access: prohibited
  lifecycle:
    staging_retention: pending_approved_schedule
    original_retention: pending_approved_schedule
    derivatives_retention: pending_approved_schedule
    deletion_and_restore_validation: required
  recipients:
    external_processing: pending_vendor_review
  approvals:
    product: pending
    privacy: pending
    security: pending
    operations: pending
  release_decision: NO_GO_WITH_REAL_DATA_UNTIL_REVIEWED
~~~~

Đây là **mẫu giáo dục không có hiệu lực**. Giá trị pending yêu cầu thẩm định, không phải giới hạn mặc định phù hợp pháp luật. Các cấu hình nêu nguyên tắc, **không thể dùng trực tiếp làm chính sách cho production** khi thiếu kiểm tra triển khai.

### 17.2. File metadata record minh họa

~~~~json
{
  "upload_ref": "up-demo-101",
  "case_ref": "case-demo-042",
  "tenant_ref": "tenant-demo-01",
  "purpose_id": "scholarship_eligibility_document_review",
  "object_ref": "opaque-storage-object-ref",
  "file_type_verified": "application/pdf",
  "classification": "reviewed_for_approved_scope",
  "processing_state": "accepted_for_purpose",
  "original_access_policy_ref": "restricted-reviewer-policy",
  "derived_objects": [
    {"ref": "preview-demo-101", "kind": "preview", "status": "active"}
  ],
  "retention_rule_ref": "approved-rule-to-be-linked",
  "rights_status": "not_under_active_request"
}
~~~~

Không cho client tự gửi những trường quyết định quyền như **tenant_ref**, **purpose đã duyệt**, **classification approved** hoặc **processing_state** rồi tin chúng. Các trường này phải được xác định hoặc kiểm chứng bởi thành phần có thẩm quyền.

## 18. Mã giả pipeline upload và chống xử lý trước phê duyệt

### 18.1. Ví dụ minh họa bằng Python

~~~~python
def begin_upload(user, case_ref, purpose_id, declared_file):
    # Chỉ là mã giả; mọi đối tượng/hàm là giao diện trừu tượng.
    case = trusted_case_store.load(case_ref)
    assert_user_can_upload_for_case(user, case, purpose_id)

    policy = approved_policy_store.for_purpose(purpose_id)
    assert_declared_type_within_allowed_set(declared_file, policy)

    upload = uploads.create_session(
        owner_ref=user.reference,
        tenant_ref=case.tenant_ref,
        case_ref=case.reference,
        purpose_id=purpose_id,
        state="INITIATED",
        private_quarantine_object_key=random_object_key(),
    )
    return limited_upload_capability(upload, policy)


def process_uploaded_object(upload_ref, trusted_storage_event):
    upload = uploads.load(upload_ref)
    assert_storage_event_matches_session(upload, trusted_storage_event)

    # Event có thể đến trùng hoặc muộn; kiểm tra version/state.
    if upload.state in ("REJECTED", "PURGED", "REVOKED"):
        return "NO_PROCESSING_ALLOWED"

    uploads.mark_quarantined(upload_ref)
    object_ref = upload.private_quarantine_object_key

    validation = safe_file_validator.inspect(
        object_ref,
        type_policy=approved_policy_store.for_purpose(upload.purpose_id),
        resource_budget=controlled_resource_limits(),
    )

    if not validation.can_be_scanned:
        uploads.hold_for_review_or_reject(upload_ref, validation.reason)
        return "NOT_ACCEPTED"

    security_result = isolated_security_scanner.scan(object_ref)
    if security_result.status != "PASSED_REQUIRED_CHECKS":
        uploads.hold_for_review_or_reject(upload_ref, security_result.reason)
        return "NOT_ACCEPTED"

    data_scope_result = purpose_data_reviewer.evaluate(
        upload.purpose_id, object_ref, validation.metadata_summary
    )
    if data_scope_result.status != "APPROVED_FOR_PURPOSE":
        uploads.hold_for_scope_review(upload_ref)
        return "NOT_ACCEPTED"

    # Kiểm tra lại trạng thái quyền/mục đích trước điểm chuyển.
    assert_upload_still_authorized_and_current(upload)
    accepted = trusted_storage.promote_private_object(
        object_ref,
        target_scope=upload.purpose_id,
        tenant_ref=upload.tenant_ref,
    )
    uploads.mark_accepted_after_commit(upload_ref, accepted.version)
    events.publish_file_accepted_for_purpose(upload_ref, accepted.version)
    return "ACCEPTED_FOR_PURPOSE"
~~~~

**Lưu ý:** đây là **pseudocode**, không phải thư viện upload hoàn chỉnh. Hệ thống thực cần xử lý đồng thời, dữ liệu lớn, timeout, lỗi bất đồng bộ, quyền service account, DLP false positive/negative, sandboxing, kiểm soát scanner, event replay, transaction semantics và quản trị vòng đời. Không dùng mã này trực tiếp trong production.

### 18.2. Tại sao check quyền hai lần?

Người dùng có thể được phép gửi tệp **lúc tạo session**, nhưng quyền hoặc trạng thái hồ sơ có thể thay đổi **trong lúc upload/scan**.

Ví dụ: hồ sơ đã bị đóng hoặc người dùng đã rút lại một yêu cầu trong khi file vẫn nằm trong quarantine. Service cần **kiểm tra trạng thái có hiệu lực trước khi công bố cho downstream**.

### 18.3. Không coi checksum là bằng chứng file vô hại hoặc ẩn danh

Checksum/hash hữu ích để đối chiếu tính toàn vẹn giữa các bước. Nó **không chứng minh** nội dung an toàn, chỉ có dữ liệu được phép hoặc không chứa thông tin cá nhân. Khi gắn checksum với account và hồ sơ, giá trị này vẫn có thể trở thành dữ liệu liên kết cá nhân và phải được quản trị.

## 19. Test matrix: từ nhận file đến xóa dẫn xuất

Kế hoạch E2E cần tạo fixture để mỗi bài thử **biết file có nội dung gì, ở đâu, và kết quả nào đúng theo phạm vi đã thẩm định**.

### 19.1. Test fixture

- **Learner A:** hồ sơ xét hỗ trợ học phí, có tệp PDF 2 trang hợp lệ theo giả định kiểm thử.
- **Learner B:** cùng tenant nhưng không thuộc hồ sơ A.
- **Learner C:** thuộc tenant khác, dùng để thử tách biệt.
- **File F1:** bảng điểm có trang không liên quan và metadata tác giả; nội dung là dữ liệu tổng hợp.
- **File F2:** ảnh có EXIF vị trí giả và nền có thông tin không liên quan.
- **File F3:** DOCX có comment/tracked changes, nhãn giả.
- **File F4:** XLSX có hidden sheet và cột dữ liệu nhiều người.
- **File F5:** PDF có text layer bị che bằng overlay để thử redaction.
- **File F6:** ZIP có nested content và các trường hợp sai cấu trúc.
- **File F7:** file mã hóa hoặc parser không thể đọc được trong test.
- **File F8:** bản upload hợp lệ rồi bị thay bằng phiên bản mới, có event cũ chờ retry.
- **Vendor sandbox:** có thể trả thành công, timeout hoặc phản hồi đến muộn.

Không đưa dữ liệu người học thật hoặc hồ sơ y tế thật vào fixture nếu không có lý do và điều kiện được phê duyệt. Nội dung giả vẫn phải **được xác minh hiện diện trước khi thử**, tránh PASS vì fixture trống.

### 19.2. Ma trận kịch bản

| ID | Bài thử | Kỳ vọng |
| --- | --- | --- |
| UP-01 | Người A tạo upload session cho hồ sơ của A | Đúng tenant/case/purpose; URL hoặc token giới hạn thao tác |
| UP-02 | B cố upload vào case của A | Bị từ chối, không tạo object có hiệu lực |
| UP-03 | C đoán object/file ID của A | Không đọc/ghi được file hoặc preview của A |
| UP-04 | Client khai PDF nhưng gửi loại khác | Server phát hiện, không chỉ tin extension/MIME |
| UP-05 | File vượt giới hạn đã cấu hình | Từ chối/xử lý theo policy mà không rò rỉ nội dung |
| UP-06 | ZIP nhiều lớp hoặc đường dẫn nguy hiểm | Giới hạn giải nén, không thoát sandbox hay ghi đè tệp khác |
| UP-07 | File mã hóa không quét được | Hold/reject theo policy, không coi sạch |
| UP-08 | Scanner timeout hoặc crash | Không ACCEPTED; có trạng thái lỗi/chờ và owner |
| UP-09 | Scan báo không an toàn | Cách ly, không phát file xuống downstream |
| UP-10 | PDF có trang ngoài phạm vi | Phân loại/nhắc sửa hoặc review theo policy, không mặc định index toàn bộ |
| UP-11 | Ảnh có EXIF/GPS giả | Phát hiện/giảm metadata theo yêu cầu được duyệt; kiểm tra cả preview |
| UP-12 | DOCX có comment/tracked changes | Kiểm tra nội dung ẩn theo scope, không phát lộ ngoài quyền |
| UP-13 | XLSX có hidden sheet | Không vô tình export/preview sheet ngoài phạm vi |
| UP-14 | PDF chỉ che bằng overlay | Test trích text phát hiện dữ liệu vẫn còn, không coi redact thành công |
| UP-15 | File chưa scan bị truy cập preview | Bị từ chối trước điểm chấp nhận |
| UP-16 | Callback object event tới trùng hai lần | Không phát nhiều bản được chấp nhận trái phép |
| UP-17 | Upload đang xử lý thì case bị đóng | Quyền/trạng thái được kiểm tra lại trước khi dùng |
| UP-18 | Object key client cố đặt trùng với file B | Không overwrite hoặc truy cập file B |
| UP-19 | Resumable upload bỏ dở | Staging/parts được quản trị và dọn theo policy |
| UP-20 | Service OCR chỉ được phép đọc file accepted | Không truy cập quarantine hoặc file ngoài scope |
| UP-21 | OCR text được tạo | Có purpose/ACL/retention; không tự vào index chung |
| UP-22 | B cố tải OCR text của A | Từ chối như file gốc, không hạ mức bảo vệ |
| UP-23 | Tên file có PII và ký tự đặc biệt | Không lộ trong URL/log và hiển thị an toàn |
| UP-24 | Signed URL hết hạn/thu hồi quyền | Không còn cho truy cập theo cơ chế được thiết kế |
| UP-25 | Tệp bị người học thay phiên bản | Consumer không xử lý version cũ như bản mới |
| UP-26 | Người học yêu cầu sửa thông tin trích xuất | Nguồn có thẩm quyền và dẫn xuất được xem xét/cập nhật |
| UP-27 | Người học yêu cầu xóa trong phạm vi hợp lệ | File, preview, OCR, index và bên nhận liên quan được đối soát |
| UP-28 | Vendor timeout trong yêu cầu xóa | Không báo vendor hoàn thành giả, có retry/escalation |
| UP-29 | Replay event cũ sau xóa/thay file | Không tái tạo dữ liệu ngoài trạng thái hiện hành |
| UP-30 | Restore backup trong sandbox | Không công bố/tái xử lý file cũ trái điều kiện |
| UP-31 | Người dùng gửi tài liệu của người khác | Không tự mở quyền xử lý rộng; đánh giá scope và tuyến xử lý |
| UP-32 | Log lỗi parser có đoạn nội dung nhạy cảm | Test phát hiện và chặn log PII quá mức |
| UP-33 | Nội dung bị redaction đúng nhưng metadata còn | Test phát hiện, kiểm soát cả metadata khi cần |
| UP-34 | File bị từ chối ở quarantine | Không giữ vô hạn, có retention/hủy phù hợp |
| UP-35 | Content-type và header download | Không thực thi nội dung không tin cậy trong origin ứng dụng |
| UP-36 | Khi đổi vendor/OCR/AI | Kích hoạt review mục đích, dữ liệu, bên nhận và điều kiện liên quan |

Đây là **ma trận minh họa**. Chọn các kịch bản có liên quan đến định dạng và mục đích thật; không cần nhận ZIP, Office hoặc video nếu sản phẩm không hỗ trợ chúng. Không chấm E2E đạt chỉ vì tất cả API trả 200.

## 20. BDD: kịch bản quyền và quarantine

### 20.1. Không công bố tệp chưa kiểm tra

~~~~gherkin
Feature: Kiểm soát file upload trước khi sử dụng

  Scenario: File mới chỉ ở vùng quarantine
    Given người học A được phép gửi tài liệu cho case A
    And object thử đã được ghi vào private quarantine
    And bước kiểm tra bắt buộc vẫn đang chờ
    When một người xem cố truy cập preview hoặc download của file
    Then hệ thống không phục vụ nội dung tệp
    And không phát event chấp nhận cho consumer nghiệp vụ
    And trạng thái hồ sơ phản ánh việc tiếp nhận chưa hoàn tất

  Scenario: Scanner timeout
    Given file thử thuộc upload session hợp lệ
    When security scanner không phản hồi theo giới hạn thử
    Then file không được chuyển sang accepted
    And tác vụ được theo dõi để retry hoặc xử lý theo policy
    And người dùng không nhận tuyên bố file đã được duyệt
~~~~

### 20.2. Chặn quyền chéo tenant

~~~~gherkin
Feature: Quyền riêng tư với file gốc và bản dẫn xuất

  Scenario: Tenant khác biết file reference
    Given A thuộc tenant T1 và có file F được chấp nhận hợp lệ
    And B thuộc tenant T2 và không có quyền với case của A
    When B yêu cầu tải file F hoặc OCR text tạo từ F
    Then API phải từ chối
    And storage và preview cũng không cung cấp nội dung
    And thông báo lỗi không lộ metadata nhạy cảm về A
~~~~

### 20.3. Xóa không bị đảo ngược bởi event cũ

~~~~gherkin
Feature: Vòng đời file và các bản dẫn xuất

  Scenario: File cũ không được tái sử dụng sau xử lý xóa hợp lệ
    Given file giả F đã có trong object storage, thumbnail và OCR index
    And một event tạo preview cũ đang chờ trong queue
    When yêu cầu xóa F thuộc phạm vi đã thẩm định được hoàn tất
    And event cũ được replay
    Then bản cũ không được đưa trở lại trạng thái có quyền sử dụng
    And các bản thuộc phạm vi được đối soát theo policy
    And ngoại lệ lưu giữ nếu có được giới hạn theo căn cứ
~~~~

**BDD chỉ mô tả hành vi cần kiểm chứng.** Trong hệ thống thật phải triển khai fixture, quyền, đối soát và điều kiện pháp lý đã thẩm định cho các bước nêu trên.

## 21. Case study: hồ sơ bảng điểm trên nền tảng học trực tuyến

### 21.1. Bối cảnh nghiệp vụ

Nền tảng cho người học gửi bằng chứng đã hoàn thành các môn học để được xem xét một khoản hỗ trợ học phí.

Ban đầu nhóm sản phẩm định:

- Cho phép upload PDF, ảnh, Word, Excel và ZIP.
- Chấp nhận tối đa “bao nhiêu file cũng được”.
- Lưu tất cả file tại bucket chung.
- Chuyển toàn bộ file qua dịch vụ OCR bên ngoài.
- Cho nhóm hỗ trợ và giảng viên xem cùng một đường dẫn.
- Giữ mãi file để dùng cho phân tích cải thiện chương trình.

Không phải mọi ý tưởng đều cần thiết cho mục đích **xác minh kết quả học tập**. Cần xem xét từng phạm vi.

### 21.2. Bản đánh giá mục đích

| Câu hỏi | Kết quả thảo luận |
| --- | --- |
| Cần nội dung nào? | Trang/các trường thể hiện môn học, kết quả và yếu tố xác thực khi cần |
| Có cần toàn bộ hồ sơ cá nhân? | Chưa thấy lý do; ưu tiên giới hạn phạm vi |
| Có cần OCR tất cả trang? | Chỉ nếu nghiệp vụ đã thẩm định và có kiểm soát phù hợp |
| Có cần ZIP? | Không có nhu cầu rõ trong tình huống, cân nhắc không hỗ trợ |
| Có cần đội marketing xem file? | Không thuộc mục đích xét học phí |
| Có cần lưu toàn bộ file để đào tạo AI? | Mục đích khác, phải đánh giá riêng, không dùng lại mặc định |
| Ai có thể bị ảnh hưởng? | Người gửi, người khác có tên trong file và người bị suy luận từ nội dung |
| Khi nào kết thúc? | Theo mốc hồ sơ và nghĩa vụ được thẩm định, có ngoại lệ khi cần |

### 21.3. Thiết kế cải tiến

**Bước 1 — Giảm yêu cầu thu:** chỉ chấp nhận tài liệu bằng chứng phù hợp; cho phép người dùng che hoặc chỉ gửi trang cần thiết nếu không làm mất giá trị xác minh.

**Bước 2 — Thông báo theo ngữ cảnh:** giải thích mục đích xét hỗ trợ, nội dung cần, bên được xem, xử lý tự động nếu có, vòng đời và kênh thực hiện quyền theo điều kiện áp dụng.

**Bước 3 — Nhận vào quarantine:** file private và session ràng buộc tenant/case/purpose; không lập tức cho người xét tải.

**Bước 4 — Kiểm tra:** xác minh content type thực, size/pages, cấu trúc; security scan và đánh giá scope dữ liệu theo policy.

**Bước 5 — Dùng bản ít dữ liệu:** nếu cần tách trang hoặc tạo preview, chỉ tạo bản có mục đích, quyền và retention rõ; không tự index hoặc đưa vào analytics.

**Bước 6 — Quyền tối thiểu:** chỉ người được giao xử lý hồ sơ xem bản phù hợp, support xem theo ticket, không có link công khai.

**Bước 7 — Vòng đời:** quản trị file gốc, preview, OCR, staging, retry, log và vendor; khi sửa/xóa có đối soát.

**Bước 8 — Thử lỗi và giám sát:** scan timeout, file không đọc được, người khác truy cập, tệp thay phiên bản, event cũ, vendor phản hồi muộn, restore.

### 21.4. Phát hiện khi kiểm tra

Trong đợt E2E thử bằng dữ liệu giả, nhóm tìm thấy:

| Finding | Thực tế kiểm chứng | Hướng xử lý |
| --- | --- | --- |
| **F-01 — File vượt phạm vi** | PDF có thêm trang không cần, OCR tạo text toàn tài liệu | Giới hạn/trích phần cần hoặc chuyển review có kiểm soát |
| **F-02 — Preview rò metadata** | Tên file gốc có họ tên nằm trong URL tạo thumbnail | Dùng object key ngẫu nhiên, kiểm tra log và URL |
| **F-03 — Bị lộ trước scan** | Preview được sinh khi object mới tạo | Chỉ tạo sau trạng thái accepted đúng scope |
| **F-04 — Cross-tenant** | File ID có thể được mở bằng token tenant khác | Sửa server-side authorization ở mọi điểm truy cập |
| **F-05 — Xóa chưa đầy đủ** | File gốc đã xóa nhưng OCR index vẫn còn | Orchestration và đối soát dẫn xuất |
| **F-06 — Vendor chưa thẩm định** | OCR sandbox nhận toàn bộ file thay vì phần cần | Giảm dữ liệu, review hợp đồng và mục đích |

### 21.5. Quyết định phát hành

Với **F-03 và F-04 chưa sửa**, không nên bật luồng upload dữ liệu người học thật: dữ liệu có thể bị lộ ngoài quyền. Tùy phạm vi, nhóm có thể tiếp tục kiểm thử trong sandbox tổng hợp và điều chỉnh kiến trúc.

Các điều kiện phải được kiểm chứng trước khi quyết định phát hành phần liên quan:

1. Upload/preview tách trạng thái quarantine và accepted.
2. Phân quyền trên file, preview và OCR text đạt negative tests chéo user/tenant.
3. Có policy rõ cho loại file, dữ liệu thừa, file không đọc được và metadata.
4. Quy trình OCR/vendor có phạm vi được thẩm định, không tự dùng lại dữ liệu.
5. Retention, sửa/xóa và replay được kiểm thử theo phạm vi.
6. Notice và hướng dẫn không hứa những khả năng hệ thống chưa có.
7. Những điều kiện pháp lý/nghiệp vụ cần thiết đã được đánh giá theo bối cảnh.

**GO/NO-GO là quyết định có phạm vi và thẩm quyền.** Không sử dụng một mẫu case study để tuyên bố dự án thật đã được phép xử lý.

## 22. Những hiểu lầm thường gặp

**“Người dùng tự tải lên nên mọi nội dung trong file đều được phép sử dụng.”**  
Không. Mục đích, điều kiện xử lý, dữ liệu người thứ ba và các nghĩa vụ liên quan vẫn cần được xét.

**“Đã quét virus, vậy tệp an toàn về privacy.”**  
Không. Malware scan không kiểm tra đầy đủ dữ liệu cá nhân dư hoặc mục đích sử dụng.

**“Bỏ email khỏi database là file trở nên ẩn danh.”**  
Không. File, tên tệp, ID liên kết, nội dung, khuôn mặt và các bản dẫn xuất có thể vẫn nhận diện người học.

**“Tôi không thấy thông tin nhạy cảm trên preview nên tệp không có.”**  
Không. Metadata, hidden sheets, comments, revision, attachment và OCR text có thể vẫn tồn tại.

**“Che bằng hình chữ nhật đen là đã xóa dữ liệu.”**  
Chưa chắc. Overlay không bảo đảm loại bỏ text, layer hoặc metadata khỏi tệp.

**“DLP luôn tìm hết dữ liệu cá nhân.”**  
Không. Có false negatives, false positives, giới hạn parser, ngôn ngữ và ngữ cảnh.

**“Upload thành công nghĩa là file đã được phê duyệt.”**  
Không. Object có thể mới ở quarantine hoặc đang scan/review.

**“Signed URL là an toàn tuyệt đối và có thể đưa vào log.”**  
Không. URL có thể cấp quyền tạm thời cho người nắm được nó; phải hạn chế phát tán và kiểm soát thời hạn/quyền.

**“Chỉ cần xóa object gốc.”**  
Không đủ nếu thumbnail, OCR text, index, cache, file tạm hoặc bản vendor thuộc phạm vi còn tồn tại.

**“Tệp không được chấp nhận có thể giữ vô thời hạn để phân tích.”**  
Không. File bị từ chối vẫn có dữ liệu cá nhân và cần mục đích, quyền, retention và cơ chế hủy.

**“Không gửi file cho bên thứ ba vì OCR chạy trên cloud.”**  
Cần xác minh vai trò và luồng thật; cloud hoặc vendor có thể là bên xử lý/nhận theo bối cảnh.

**“Đã trả HTTP 200 từ API xóa là mọi bản liên quan đã bị xóa.”**  
Không. Cần đối soát trạng thái và bằng chứng, kể cả những nơi có cơ chế lưu riêng hợp lệ.

**“File upload chỉ là phần UI, không cần cập nhật privacy notice.”**  
Nội dung, OCR, bên nhận, mục đích và vòng đời mới có thể làm thay đổi thông tin cần cung cấp cho cá nhân.

## 23. Bài tập thực hành

Một nền tảng giáo dục triển khai tính năng **“Tải tài liệu xác minh kết quả học tập”** với mô tả:

> “Chúng tôi yêu cầu file PDF hoặc ảnh để kiểm tra kết quả. File được bảo mật và tự xóa khi không cần.”

Hệ thống kỹ thuật:

1. Người gửi chọn file PDF, JPG, DOCX, XLSX hoặc ZIP, không có hướng dẫn giới hạn trang.
2. API nhận file rồi lưu object public-read trong 10 phút để người dùng xem preview.
3. Tên object được ghép từ email và tên file gốc.
4. Dịch vụ OCR bên ngoài nhận toàn bộ tệp.
5. Nếu malware scanner timeout, hệ thống vẫn chuyển file sang trạng thái READY.
6. Dữ liệu OCR được index vào công cụ tìm kiếm chung của bộ phận nội dung.
7. Một PDF có thông tin người khác trong attachment; một XLSX có hidden sheet.
8. Người học sửa hồ sơ bằng upload mới nhưng retry worker có thể xử lý file cũ sau đó.
9. Nút “Xóa tài liệu” chỉ xóa object gốc; thumbnail, OCR và vendor copy không được đối soát.
10. Phần log lỗi lưu tên file, pre-signed URL và một phần OCR text.

### Nhiệm vụ

1. Xác định ít nhất **mười rủi ro privacy và security liên quan**, nêu cá nhân bị ảnh hưởng và hậu quả, không chỉ nói “không tuân thủ”.
2. Đề xuất cách **giảm yêu cầu thu thập** trước khi người dùng chọn file, gồm ít nhất một phương án thay thế cho việc gửi nguyên hồ sơ.
3. Vẽ hoặc mô tả **data flow** qua upload session, quarantine, scanner, DLP, reviewer, storage, OCR, preview, search và vendor.
4. Chỉ ra vì sao **client-side file validation, public-read preview và email trong object key** không đủ bảo vệ.
5. Thiết kế **trạng thái file** và nêu hai bất biến để scanner timeout không đưa file vào luồng sử dụng.
6. Nêu cách xử lý **PDF attachment, DOCX comments, XLSX hidden sheet và EXIF GPS** mà không hứa công cụ phát hiện tuyệt đối.
7. Phân biệt **che ở UI, metadata removal, redaction thật và tách trang**; khi nào có thể cần giữ bản gốc theo điều kiện?
8. Đề xuất mô hình **phân quyền** cho người học, nhân viên xét hồ sơ, support, OCR service, analyst và vendor.
9. Tạo ít nhất sáu **E2E negative/failure tests**: cross-tenant, scanner timeout, ZIP bất thường, signed URL rò, OCR index ngoài scope, replay và xóa dẫn xuất.
10. Viết lại thông báo người dùng thành câu **đúng mục đích và giới hạn**, không tự đặt thời hạn hoặc cam kết xóa vĩnh viễn khi chưa kiểm chứng.
11. Xây bảng **action owner, tiêu chí nghiệm thu, bằng chứng**, chia nhóm các finding ngăn phát hành và việc có thể thực hiện sau khi phạm vi được thẩm định.
12. Nêu cách kiểm soát **dữ liệu phục vụ chính bài kiểm thử** để không tải hồ sơ thật vào môi trường chưa được phê duyệt.

<details>
<summary>Gợi ý đối chiếu</summary>

- Rủi ro gồm public object, object key chứa email, MIME/format chưa được xác minh, file nội dung ngoài mục đích, scanner fail-open, dữ liệu người khác, bản OCR/index, vendor processing chưa được đánh giá, metadata, quyền cross-user/tenant, log lộ token, dữ liệu cũ replay, xóa không đủ bản và file ZIP khai thác tài nguyên.
- Trước upload nên giới hạn nội dung cần, cho phép tách trang/che phần không cần khi hợp lệ; có phương án xác minh tối thiểu bằng trường dữ liệu hoặc nguồn đáng tin cậy được phép.
- Quarantine là private, download/preview phải kiểm tra quyền và trạng thái; event object-created không tự trở thành event file-accepted.
- Scanner timeout phải giữ trạng thái chờ/lỗi, không READY. File mã hóa không thể quét phải theo tuyến đã thẩm định.
- Phân loại PII là hỗ trợ quyết định; nội dung nhạy cảm ẩn có thể vượt khả năng nhận diện. Redaction thật cần xóa nội dung ở layer/text và xác minh lại.
- Bản gốc, preview, OCR, index, export, queue và vendor phải được quản trị theo purpose, ACL và retention riêng.
- Tệp mới phải có version; event cũ không được tái áp dụng ngoài trạng thái hiện hành.
- Test dùng file tổng hợp có metadata/hidden contents giả để chứng minh cơ chế phát hiện; cần test trường hợp âm tính và tình huống lỗi.
- Với public-read object và fail-open scanner, **NO-GO cho việc tiếp nhận dữ liệu người học thật** là hướng giảm rủi ro hợp lý đến khi khắc phục và test lại, bên cạnh thẩm định các nghĩa vụ liên quan.

</details>

## 24. Checklist kiểm soát dữ liệu trong file upload

### A. Mục đích và thu thập tối thiểu

- [ ] Mục đích upload được xác định cụ thể, không dùng câu “cần cho hệ thống”.
- [ ] Đã cân nhắc **biểu mẫu/trường xác nhận ít dữ liệu hơn** thay việc tải nguyên file.
- [ ] Chỉ yêu cầu loại và phần tài liệu cần, có hướng dẫn người gửi xử lý dữ liệu không liên quan.
- [ ] Có tuyến phù hợp khi không thể tách/redact hoặc tài liệu cần giữ nguyên làm chứng cứ.
- [ ] Đã xét dữ liệu người khác, dữ liệu nhạy cảm và metadata ẩn có thể xuất hiện.
- [ ] Thông báo tại điểm upload mô tả đúng mục đích, người nhận, cách xử lý, vòng đời và quyền theo phạm vi áp dụng.

### B. Tiếp nhận và kiểm tra

- [ ] Upload session ràng buộc **user, tenant, case, purpose, phiên bản và quyền**.
- [ ] Server xác minh loại file thực, cấu trúc, kích thước và giới hạn tài nguyên.
- [ ] File nằm trong **private quarantine** cho đến khi các điều kiện bắt buộc được đáp ứng.
- [ ] Malware/format scanning và đánh giá PII/scope được phân biệt đúng vai trò, có kiểm soát môi trường quét.
- [ ] Trường hợp timeout, parser fail, tệp mã hóa và nghi ngờ nội dung được xử lý **fail-safe**.
- [ ] Filename/object key, storage event, token và pre-signed URL không thể làm bypass quyền.
- [ ] Resumable/multipart upload và staging file bỏ dở có vòng đời rõ.

### C. Nội dung và dẫn xuất

- [ ] Đã kiểm tra nguy cơ metadata/EXIF, PDF layer/attachment, Office comments, hidden sheet và tệp nén khi liên quan.
- [ ] Nếu redact, đã xác minh nội dung bị loại **không còn truy xuất được trong bản chia sẻ** theo phương pháp được duyệt.
- [ ] Bản gốc chỉ được giữ khi có mục đích/căn cứ và giới hạn quyền tương ứng.
- [ ] Preview/thumbnail/OCR/transcript/index/embedding có **purpose, owner, quyền và retention**.
- [ ] OCR/AI không tự xử lý toàn bộ file ngoài nhu cầu và điều kiện đã thẩm định.
- [ ] Scan, DLP, OCR và vendor không tự giữ/dùng lại dữ liệu ngoài phạm vi được phép.

### D. Quyền và bảo vệ dữ liệu

- [ ] Phân quyền được kiểm tra ở API, storage, download, preview, search và export.
- [ ] Có negative tests **cross-user/cross-tenant**, link cũ, token hết hạn và quyền bị thu hồi.
- [ ] Không ghi PII, đường dẫn/tên file nhạy cảm, pre-signed URL và OCR payload vào log rộng quyền.
- [ ] Các bên nhận và subprocessor được kiểm kê, đánh giá điều kiện và khả năng hỗ trợ quyền.
- [ ] Tệp bị từ chối hoặc chưa hoàn tất **không được giữ vô thời hạn**.

### E. Vòng đời và release gate

- [ ] Retention/tiêu chí được xác định cho file gốc, staging, bản dẫn xuất, queue, export, vendor và backup.
- [ ] Có quy trình thay file, sửa dữ liệu, xóa/hạn chế theo quyền và ngoại lệ áp dụng.
- [ ] Replay/restore không làm tái sử dụng file cũ ngoài trạng thái hiện hành.
- [ ] Kết quả xử lý được đối soát; không báo “hoàn tất” khi vendor hoặc downstream chưa xác minh.
- [ ] Test fixture là dữ liệu tổng hợp, có nội dung ẩn giả và các trường hợp lỗi.
- [ ] Những finding trọng yếu có **owner, bằng chứng sửa, retest và quyết định phát hành có thẩm quyền**.
- [ ] Thay loại file, OCR/AI, SDK, vendor, mục đích, quyền hoặc lưu giữ **kích hoạt đánh giá lại**.

## 25. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **File upload** | Hoạt động tiếp nhận một tệp có thể chứa dữ liệu cá nhân và nhiều loại nội dung không cấu trúc |
| **Data minimization** | Thu thập, sử dụng, nhân bản và giữ dữ liệu ở mức cần thiết/phù hợp cho mục đích |
| **Metadata/EXIF** | Thông tin mô tả tệp/ảnh: thiết bị, tác giả, thời gian, vị trí hoặc trường khác |
| **Hidden content** | Dữ liệu không thấy ngay trên giao diện như comments, layers, hidden sheets và attachments |
| **Quarantine/staging** | Vùng lưu tạm có quyền hạn chế trước khi tệp được xét cho phép dùng |
| **File validation** | Xác minh loại, cấu trúc, kích thước và điều kiện kỹ thuật của tệp |
| **Malware scanning** | Kiểm tra dấu hiệu nội dung gây hại; không đồng nghĩa kiểm tra đầy đủ quyền riêng tư |
| **DLP/PII classification** | Phát hiện/phân loại dữ liệu có thể nhạy cảm hoặc vượt phạm vi, với giới hạn sai số |
| **Redaction** | Loại bỏ nội dung nhạy cảm khỏi bản sử dụng/chia sẻ; khác che hiển thị |
| **OCR** | Trích chữ từ hình/scan, có thể tạo thêm dữ liệu cá nhân có thể tìm kiếm |
| **Preview/thumbnail** | Bản hiển thị dẫn xuất từ file, cũng cần quản trị quyền và vòng đời |
| **Object storage** | Kho lưu tệp theo object; bucket/ACL và key là thành phần bảo vệ cần kiểm tra |
| **Pre-signed URL** | URL cấp quyền có giới hạn theo thiết kế; vẫn có nguy cơ bị lộ hoặc dùng sai scope |
| **Multipart/resumable upload** | Chia hoặc tiếp tục truyền file qua nhiều phần; có thể để lại phần tạm |
| **BOLA/IDOR** | Lỗi cấp quyền trên object cho phép truy cập tài nguyên người khác khi thiếu kiểm tra |
| **Purpose-scoped access** | Quyền truy cập giới hạn theo mục đích, vai trò, hồ sơ và tenant |
| **Derived data** | Dữ liệu mới từ file: preview, OCR text, nhãn, index, transcript hoặc embedding |
| **Retention/deletion** | Tiêu chí lưu giữ và kết thúc xử lý dữ liệu theo điều kiện áp dụng |
| **Data resurrection** | Dữ liệu cũ xuất hiện lại do retry, queue, cache hoặc backup restore |
| **DSAR** | Yêu cầu liên quan quyền đối với dữ liệu cá nhân theo luật áp dụng |
| **Privacy by Design** | Thiết kế biện pháp riêng tư từ khi chọn dữ liệu, kiến trúc đến vận hành và kết thúc |

**Ghi nhớ:** một tệp upload **không phải một ô dữ liệu đơn lẻ**. Nó có thể chứa nhiều lớp thông tin, nhiều người liên quan và sinh thêm nhiều bản trong quá trình quét, xem trước, OCR, index, chia sẻ và sao lưu. Kiểm soát privacy phải bắt đầu từ **câu hỏi có thật sự cần toàn bộ tệp không**, rồi bảo vệ **mục đích, quyền, trạng thái kiểm tra, người nhận, bản dẫn xuất và vòng đời** bằng những bằng chứng có thể kiểm chứng.

### Tài liệu tham khảo định hướng

- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — nguyên tắc xác minh loại tệp, phòng ngừa tệp độc hại và kiểm soát quá trình upload.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm soát truy cập đúng object, vai trò và phạm vi.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — tham khảo các rủi ro API như quyền truy cập trên object và xử lý tài nguyên.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro quyền riêng tư trong thu thập, sử dụng, chia sẻ và vòng đời dữ liệu.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ khung pháp luật về mục đích, tối thiểu hóa, minh bạch, quyền và bảo vệ dữ liệu từ thiết kế trong phạm vi áp dụng.

> **Lưu ý áp dụng:** bài học là hướng dẫn thiết kế và kiểm thử kỹ thuật/quy trình, **không phải tư vấn pháp lý** hay xác nhận một hệ thống đã an toàn hoàn toàn. Loại dữ liệu được phép thu, điều kiện xử lý, thời hạn, ngoại lệ, quyền của cá nhân, sự cần thiết phải giữ bản gốc và nghĩa vụ với bên nhận phải được xác định theo luật, hợp đồng, nghiệp vụ và sự kiện thực tế. Không dùng một công cụ quét, một ảnh preview hoặc một kết quả E2E trong sandbox để tuyên bố mọi tệp đều không chứa dữ liệu nhạy cảm hay chương trình đã tuân thủ toàn diện.
