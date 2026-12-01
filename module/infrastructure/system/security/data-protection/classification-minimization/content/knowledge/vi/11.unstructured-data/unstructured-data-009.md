# Metadata classification

## 1. Metadata classification trong dữ liệu phi cấu trúc là gì?

**Metadata classification (phân loại metadata)** là hoạt động nhận diện, đánh giá, gắn nhãn và quản lý **siêu dữ liệu** dựa trên nội dung nó mô tả, tác động khi bị lộ/sửa/sử dụng sai và các chính sách có hiệu lực. Với **dữ liệu phi cấu trúc** như PDF, tài liệu văn phòng, ảnh, âm thanh, video, email hoặc file đính kèm, phân loại metadata có hai ý nghĩa bổ sung nhau:

1. **Phân loại chính metadata:** xác định tên file, tác giả, vị trí GPS, thời gian, người nhận, lịch sử sửa, nhãn tài liệu, quan hệ chia sẻ hoặc các thuộc tính khác có nhạy cảm không.
2. **Sử dụng metadata để hỗ trợ phân loại tài sản nội dung:** xem nguồn gốc, chủ sở hữu, loại tài liệu, đường dẫn, nhãn hiện có, mục đích, người nhận và tín hiệu trích xuất để **đề xuất nhãn** cho file/tập dữ liệu. Metadata là **bằng chứng**, không phải kết luận duy nhất.

Ví dụ, một bức ảnh không có người trong khung hình vẫn có thể chứa **tọa độ GPS, thời điểm và tên thiết bị** trong EXIF. Một file báo cáo tên `payroll_Q4.xlsx` có thể chứa tên người lập, công ty và phiên bản, nhưng tên file **không đủ** để chứng minh toàn bộ nội dung là dữ liệu lương. Ngược lại, một file tên `notes.pdf` có thể chứa hồ sơ cá nhân nhạy cảm dù metadata mô tả là “tài liệu thông thường”.

Đây là bài **“Metadata classification”** thuộc chương **Dữ liệu phi cấu trúc** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời. Metadata classification cung cấp lớp thông tin để những quyết định đó **có thể tìm kiếm, thực thi và kiểm chứng**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt metadata, dữ liệu nội dung, dữ liệu dẫn xuất và **nhãn phân loại**.
2. Nhận diện metadata có thể tiết lộ thông tin nhạy cảm trong tài liệu, ảnh, email, âm thanh/video và dữ liệu do công cụ xử lý sinh ra.
3. Thiết kế thang nhãn, quy tắc kế thừa, nâng mức và quy trình rà soát khi nguồn metadata không đáng tin.
4. Xây dựng inventory/data map cho metadata và các bản sao như preview, index, log, backup và hệ thống bên nhận.
5. Kết nối nhãn với mục đích xử lý, quyền truy cập, giới hạn chia sẻ, masking/redaction, retention và xóa.
6. Kiểm chứng pipeline phân loại bằng test, bằng chứng, chỉ số độ bao phủ và xử lý ngoại lệ.

## 2. Metadata khác nội dung và nhãn phân loại thế nào?

**Nội dung (content)** là phần thông tin tài liệu, ảnh, âm thanh hoặc tin nhắn thể hiện trực tiếp. **Metadata** là thông tin mô tả, định danh, quản lý hoặc phản ánh bối cảnh của nội dung; nhiều metadata **tự chúng cũng là dữ liệu cần bảo vệ**. **Classification label** là kết quả đánh giá và quyết định bảo vệ, có thể được lưu như một trường metadata quản trị.

| Nhóm | Ví dụ | Vai trò trong phân loại |
| --- | --- | --- |
| **Nội dung gốc** | Văn bản hợp đồng, ảnh giấy tờ, bản ghi âm cuộc gọi | Cần kiểm tra nội dung và mục đích thực tế |
| **Metadata mô tả** | Tiêu đề, tên file, tag, từ khóa, mô tả, ngôn ngữ | Giúp tìm tài sản nhưng có thể tự chứa bí mật |
| **Metadata kỹ thuật** | MIME thực tế, kích thước, codec, số trang, hash | Phục vụ xử lý, bảo toàn và phát hiện loại tệp |
| **Metadata quản trị** | Owner, nơi lưu, ACL, nhãn, retention, ngày phê duyệt | Liên kết dữ liệu với chính sách và trách nhiệm |
| **Metadata nguồn gốc/lineage** | Được tải từ đâu, người tạo, phiên bản, job trích xuất | Hỗ trợ độ tin cậy, truy vết bản sao và việc xóa |
| **Metadata hành vi** | Thời gian truy cập, người nhận, số lần tải, lịch sử sửa | Có thể tiết lộ mối quan hệ hoặc lịch hoạt động |
| **Dữ liệu trích xuất/dẫn xuất** | OCR, transcript, tóm tắt, embedding, chỉ mục từ khóa | Thường là **nội dung dẫn xuất** hoặc bản sao có khả năng tiết lộ thông tin nguồn |
| **Nhãn phân loại** | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Quyết định áp dụng mức kiểm soát, không phải sự thật tự xác nhận |

Ví dụ, một file ảnh có thể mang `GPSLatitude` và `GPSLongitude` trong EXIF. Những trường ấy thuộc **metadata nhúng**, nhưng có thể tiết lộ vị trí một người và cần được đánh giá tương tự thông tin vị trí trong database. Một đường dẫn object storage chứa tên khách hàng cũng có thể tự trở thành dữ liệu định danh.

### 2.1. Hai lớp nhãn nên tách riêng

- **Nhãn của metadata:** ví dụ `file_owner_email` có thể là thông tin cá nhân; `gps_location` có thể nhạy cảm; `classification_decision_reason` đôi khi tiết lộ tên bệnh hoặc dự án mật.
- **Nhãn của nội dung/tài sản:** ví dụ một file hợp đồng chưa công bố được phân loại Mật; một bản báo cáo được duyệt công khai có thể được phân loại Công khai **sau khi** kiểm tra cả nội dung lẫn metadata còn đi kèm.

Nhãn của metadata và nội dung **có thể khác nhau**. Tệp hình quảng cáo đã công bố có nội dung công khai nhưng EXIF chứa vị trí văn phòng riêng hoặc tên nhân viên. Bản phân phối ra ngoài nên được tạo với metadata phù hợp, không tự động chuyển toàn bộ thuộc tính nhúng ra cùng nội dung công khai.

## 3. Bản đồ các loại metadata trong dữ liệu phi cấu trúc

| Loại nguồn | Metadata phổ biến | Nguy cơ hoặc câu hỏi cần kiểm tra |
| --- | --- | --- |
| **PDF** | Title, Author, Subject, Keywords, thời gian tạo/sửa, XMP, phần mềm tạo | Có chứa tên người, dự án nội bộ, thông tin phiên bản hoặc tổ chức không? |
| **DOCX/PPTX** | Tác giả, người sửa cuối, custom properties, comments, revision history, tên template | Có còn tên nhân sự, dấu vết đàm phán, nhận xét hoặc nội dung ẩn không? |
| **XLSX** | Core/custom properties, sheet name, sheet ẩn, named ranges, external links | Các thuộc tính hoặc phần ẩn có làm lộ dữ liệu kinh doanh không? |
| **JPEG/HEIC/ảnh** | EXIF: GPS, thời gian, thiết bị; XMP/IPTC: tác giả, bản quyền, mô tả | Có tiết lộ nơi ở/làm việc, lịch di chuyển hoặc định danh cá nhân không? |
| **Audio/video** | Thời gian, codec, track, vị trí, tác giả, marker, subtitle | Có phụ đề/transcript hoặc thông tin thu âm nhạy cảm trong track/phụ trợ không? |
| **Email** | From, To, Cc, Bcc, Subject, Date, Message-ID, chuỗi hội thoại | Chỉ header đã tiết lộ bên liên hệ, thời điểm, chủ đề nhạy cảm? |
| **Đối tượng cloud** | Object key, tag, bucket, tenant, region, phiên bản, uploader, ACL | Tên object có chứa PII? Tag có đúng nguồn và đáng tin không? |
| **Kho cộng tác** | Owner, nhóm chia sẻ, link, ngày hết hạn, download count, folder | Quyền chia sẻ có vượt mục đích? Metadata truy cập có nhạy cảm không? |
| **OCR/transcript** | Ngôn ngữ, trang, đoạn, offset, confidence, speaker label | Trích xuất có đưa thêm dữ liệu cá nhân vào index/log không? |
| **Tìm kiếm/vector store** | Document ID, chunk ID, source URI, access tags, embedding model | Có giữ bản nội dung cũ hoặc trả snippet trái quyền nguồn không? |

**Đừng đánh đồng mọi phần ẩn của tài liệu với metadata.** Tracked changes, comments, hidden sheets hoặc attachment bên trong tệp có thể chứa **nội dung thực**, không chỉ thuộc tính mô tả. Quy trình kiểm tra phải xem cả các vùng nội dung này trước khi công bố hoặc hạ nhãn.

### 3.1. Ví dụ: metadata làm lộ điều mà hình ảnh không thể hiện

Một nhóm truyền thông định công bố ảnh sản phẩm. Phần ảnh chỉ là vật thể trên nền trung tính, nhưng EXIF cho biết ảnh được chụp ở một địa điểm riêng tư vào thời điểm cụ thể. Nếu đăng nguyên file, metadata có thể làm lộ vị trí, lịch hoạt động hoặc người chụp.

Giải pháp không phải **xóa mọi metadata vô điều kiện**. Trước khi phát hành, nhóm cần xác định thuộc tính nào cần thiết để bảo vệ bản quyền, bảo đảm xuất xứ hoặc phục vụ chức năng; thuộc tính nào không cần chia sẻ công khai thì loại khỏi **bản phát hành**. Bản gốc và hồ sơ chứng cứ được giữ ở nơi có quyền và retention phù hợp.

### 3.2. Ví dụ: tên file và email là metadata nhưng vẫn có thể nhạy cảm

Tên `medical-review-employee-123.pdf` hoặc subject `Kết quả đánh giá sức khỏe nhân viên` đã tiết lộ bối cảnh sức khỏe cho dù người xem chưa mở file. Ghi đầy đủ đường dẫn hoặc subject vào log có thể tạo **bản sao thông tin nhạy cảm**. Vì vậy, cơ chế search, audit và alert cần cân nhắc những trường metadata nào thực sự cần lưu và hiển thị.

## 4. Phân loại dựa trên ngữ cảnh, không tin tuyệt đối vào metadata

Metadata có nhiều nguồn tin cậy khác nhau. Tên file, MIME do client gửi hoặc tag `public` do người dùng nhập có thể sai hoặc bị cố tình giả mạo. Metadata từ data catalog hoặc policy engine cũng có thể lỗi thời khi tài sản bị thay nội dung.

### 4.1. Nguồn bằng chứng và giới hạn

| Nguồn | Điểm hữu ích | Không được suy diễn |
| --- | --- | --- |
| **Nhãn do owner phê duyệt** | Có thẩm quyền và căn cứ nếu còn hiệu lực | Không bảo đảm nội dung mới vẫn đúng nhãn cũ |
| **Hệ thống nguồn và folder** | Cho biết phạm vi nghiệp vụ, quyền, nơi lưu | File chuyển folder không làm nội dung tự đổi mức nhạy cảm |
| **Tên file/subject/tag tự khai báo** | Dùng như tín hiệu phát hiện nhanh | Không đủ để tự hạ mức xuống Public |
| **Định dạng thực và metadata nhúng** | Phát hiện loại tệp, tác giả, GPS hoặc nguồn xuất | Metadata có thể bị sửa, thiếu hoặc giả |
| **Phân tích nội dung/OCR/transcript** | Phát hiện dữ liệu không có trong tên file | Có false positive/false negative, có thể đọc thiếu |
| **DLP/rule engine/model phân loại** | Hỗ trợ đánh dấu quy mô lớn | Điểm tin cậy không thay quyết định của người có thẩm quyền |
| **Lineage và quyền nguồn** | Biết dữ liệu tạo từ tài sản nào, có nhãn kế thừa không | Bản dẫn xuất có thể cần mức cao hơn do ghép nguồn |
| **Rà soát của con người** | Giải quyết trường hợp khó, phê duyệt ngoại lệ | Cần lưu phạm vi, bằng chứng, người duyệt và thời hạn |

**Quy tắc an toàn:** nguồn không đáng tin có thể **đề xuất tăng mức hoặc mở rà soát**, nhưng không được tự ý hạ mức bảo vệ đã phê duyệt. Khi phân tích không thành công, phải giữ trạng thái **UNKNOWN / REVIEW_REQUIRED** và áp dụng xử lý tạm thận trọng theo chính sách thay vì mặc nhiên cho rằng nội dung an toàn.

### 4.2. Confidence không phải sensitivity

Một bộ phân loại có thể trả `confidence=0.93` rằng file chứa dữ liệu định danh. Con số 0.93 diễn tả **độ tin cậy dự đoán theo cách công cụ đo**, không phải “mức độ nhạy cảm 93%” hay xác suất bị tấn công 93%.

Nên lưu độc lập:

- **Candidate category:** loại dữ liệu nghi ngờ, như identity, health, secret, financial.
- **Proposed classification:** nhãn được đề xuất theo chính sách.
- **Confidence và evidence:** mức chắc chắn kèm tín hiệu, vùng trích xuất, quy tắc.
- **Decision status:** proposed, confirmed, review_required hoặc rejected.
- **Decision authority:** người/hệ thống được phép gắn nhãn cuối cùng và điều kiện thay đổi.

Không nên cắt ngưỡng `confidence < 0.5` để cho xuất tự do; với dữ liệu có hậu quả lớn, thiếu bằng chứng có thể là lý do **cần rà soát** hơn là lý do hạ nhãn.

## 5. Thang nhãn và quy tắc kế thừa cho tài liệu

Một thang nhãn minh họa trong tổ chức:

| Nhãn | Ý nghĩa tham khảo | Ví dụ tài liệu | Hướng bảo vệ |
| --- | --- | --- | --- |
| **PUBLIC** | Đã qua phê duyệt phát hành, tác động tiết lộ thấp | Hướng dẫn đã xuất bản, ảnh truyền thông đã rà soát | Quản lý quyền xuất bản và tính toàn vẹn |
| **INTERNAL** | Dùng trong tổ chức, chưa dành công bố | Tài liệu quy trình thông thường | Kiểm soát danh tính và nhóm được đọc |
| **CONFIDENTIAL** | Rò rỉ/sửa sai có thể gây thiệt hại đáng kể | Hợp đồng chưa công bố, ticket có thông tin liên hệ | Quyền theo nhiệm vụ, giám sát export, masking |
| **RESTRICTED** | Có khả năng gây hậu quả rất nghiêm trọng | Hồ sơ cá nhân nhạy cảm, secret, chiến lược tối quan trọng | Phân quyền nghiêm, phê duyệt cụ thể, giảm bản sao |

Đây là **thang do tổ chức có thể tự thiết kế**, không phải thang phân loại mặc định của pháp luật. Các nhóm dữ liệu cá nhân đặc biệt hoặc dữ liệu có nghĩa vụ riêng cần thêm **category tags và kết quả rà soát điều kiện xử lý**. Mức nhãn bảo vệ và phân nhóm pháp lý không đồng nghĩa.

### 5.1. Quy tắc kết hợp nhãn minh họa

1. **Nội dung và metadata cùng được đánh giá:** nếu metadata đủ nhạy cảm để cần bảo vệ cao hơn nội dung, bản file được chia sẻ nguyên trạng phải đáp ứng mức đó.
2. **Kế thừa từ nguồn:** bản sao nguyên nội dung nên mặc định nhận nhãn nguồn, trừ khi được chứng minh đã biến đổi và phê duyệt nhãn dẫn xuất.
3. **Kết hợp nhiều nguồn:** nếu không tách quyền/loại nội dung đáng tin, bảo vệ bản kết hợp theo tác động nghiêm trọng nhất có căn cứ.
4. **Nhóm trộn:** file gồm phần công khai và một phụ lục rất nhạy cảm nên được bảo vệ theo phần nhạy cảm cho tới khi tách bản.
5. **Phát hành:** bản được tạo để chia sẻ ngoài cần kiểm tra nội dung, metadata nhúng, link, quyền và khả năng tái nhận dạng; không hạ nhãn chỉ vì đổi tên file.
6. **Không xác định:** tệp mã hóa hoặc lỗi parser chưa đọc được không đồng nghĩa không chứa dữ liệu nhạy cảm; giữ hạn chế xử lý tới khi có phương án xác minh.

**Ví dụ:** tài liệu PDF về quy trình bảo hành có nội dung công khai, nhưng Author và custom properties lại ghi tên dự án phát triển chưa công bố. Có thể tạo **bản xuất bản đã loại thuộc tính không cần thiết**, kiểm tra lại, rồi cho bản xuất bản mang nhãn PUBLIC. Bản gốc vẫn giữ nhãn phù hợp với metadata và các bản nháp/nhận xét của nó.

## 6. Quy trình phân loại metadata có thể vận hành

~~~mermaid
flowchart TD
    A[Phát hiện tệp và đăng ký asset ID] --> B[Nhận diện nguồn, owner, mục đích và nơi lưu]
    B --> C[Trích xuất metadata trong môi trường giới hạn quyền]
    C --> D[Chuẩn hóa trường, kiểm tra nguồn và chất lượng]
    D --> E[Áp dụng nhãn nguồn và phân tích metadata]
    E --> F[Đối chiếu tín hiệu nội dung, OCR, quyền và lineage]
    F --> G{Đủ căn cứ để quyết định?}
    G -->|Không| H[REVIEW_REQUIRED, giới hạn chia sẻ tạm]
    H --> I[Owner/steward phối hợp Security/Privacy rà soát]
    I --> J[Chốt nhãn, mục đích, phạm vi và điều kiện]
    G -->|Có| J
    J --> K[Thi hành quyền, mask, sharing và retention]
    K --> L[Kiểm chứng xuất bản, index, log và bản sao]
    L --> M[Theo dõi thay đổi, phát hiện nhãn lệch]
    M -->|Nội dung/metadata/mục đích đổi| D
~~~

### Bước 1 – Phát hiện tài sản và gắn định danh

Data inventory nên có mã tài sản ổn định, loại file/tập nội dung, data owner, data steward, technical owner và hệ thống nguồn. Một thư mục chứa hàng triệu ảnh có thể được quản lý ở cấp collection khi chính sách đồng nhất, nhưng các đối tượng có nhãn, bên nhận hoặc lịch giữ khác nhau phải được **nhận diện đủ chi tiết**.

### Bước 2 – Trích xuất metadata an toàn

Chỉ xử lý file bằng công cụ phù hợp trong **môi trường giới hạn quyền, tài nguyên và thời gian**. Kiểm tra loại file thực tế thay vì tin tên hoặc MIME từ client. Đối với file nén, tệp lồng nhau, macro, PDF phức tạp, metadata lỗi, ảnh lớn hoặc media không tin cậy, cần giới hạn dung lượng, độ sâu, CPU và cách truy cập tài nguyên bên ngoài.

Không nên đưa nguyên nội dung vào log chỉ để debug parser. Với file được mã hóa mà không thể kiểm tra, ghi **không kiểm tra được** và chuyển quy trình phù hợp; không tự mở quyền.

### Bước 3 – Chuẩn hóa metadata và nguồn gốc

Có thể quy về cấu trúc thống nhất như `created_at`, `source_actor_ref`, `object_type`, `embedded_location_present`, `classification_source`, `source_hash` và `processing_purpose`. **Không nhất thiết lưu giá trị GPS, email cá nhân hoặc subject nguyên văn** nếu việc phân loại chỉ cần biết chúng có xuất hiện.

Giữ dấu vết phân biệt trường **do nguồn khai báo**, **do extractor đọc**, **do engine suy luận** và **do người có thẩm quyền xác nhận**. Bản nhãn từ metadata client tự khai báo không nên được ghi đè quyết định đã phê duyệt.

### Bước 4 – Gắn nhãn dự kiến và đánh giá liên kết

Áp dụng policy dựa trên loại thông tin nhạy cảm, nguồn, nhãn kế thừa và tác động. Một tên file chứa từ khóa liên quan sức khỏe có thể kích hoạt rà soát, nhưng nhãn cuối cùng phải xem nội dung/định nghĩa nghiệp vụ và khả năng liên kết cá nhân; một trường `patient_id` có thể có ý nghĩa khác nhau ở bộ dữ liệu test giả và hệ thống khám thực.

### Bước 5 – Rà soát ngoại lệ

Các tài sản nên được đưa tới owner hoặc người được ủy quyền khi:

- Content và metadata cho kết luận mâu thuẫn.
- File không mở được, trích xuất thiếu, bị mã hóa hoặc parser báo lỗi.
- Nhãn bị đề xuất **hạ** so với nguồn hoặc phạm vi pháp lý.
- File sắp chia sẻ công khai, sang bên thứ ba hoặc sang môi trường test.
- Có dữ liệu đặc biệt, dữ liệu định danh quy mô lớn, secret hoặc bằng chứng suy luận nhạy cảm.
- Các nguồn được ghép và có nguy cơ tạo thông tin nhạy cảm mới.

### Bước 6 – Thực thi và kiểm tra

Gắn quyết định với IAM, policy của bucket/kho tài liệu, kiểm tra quyền tại server, nhãn hiển thị, điều kiện export, DLP, lưu giữ và xóa. Sau đó **kiểm thử** rằng user không có quyền không đọc được cả nội dung **lẫn metadata nhạy cảm**, tìm kiếm không trả snippet ngoài quyền và bản xuất đã loại thuộc tính không cần thiết.

### Bước 7 – Rà soát theo thay đổi

Khi thêm version, thay nội dung, bổ sung comment, gắn nhãn mới, chuyển bucket, cấp link ngoài, trích xuất OCR, đưa vào hệ thống AI hoặc thay retention, cần cập nhật nhãn và các điểm dẫn xuất liên quan. Không coi lần scan đầu tiên là kiểm soát vĩnh viễn.

## 7. Mô hình metadata quản trị đề xuất

Ví dụ YAML dưới đây mô tả **metadata của một tài sản giả định**. Không chứa dữ liệu khách hàng thật và không phải schema bắt buộc của một công cụ:

~~~yaml
asset_id: document.customer-case-204
display_name: "Hồ sơ hỗ trợ khách hàng"
content_kind: pdf_with_attachments
source_system: support-document-service
object_ref: opaque-object-reference
content_owner: customer-support-owner
data_steward: support-domain-steward
technical_owner: support-platform-team
processing_purposes:
  - resolve_customer_case
source:
  environment: production
  provenance_type: customer_uploaded
  declared_mime: application/pdf
  detected_format: pdf
  content_hash_ref: controlled-hash-record
metadata_inventory:
  - field: document_author
    present: true
    source: embedded_properties
    sensitivity: PERSONAL_DATA_POSSIBLE
    retain_raw_value: false
  - field: geolocation
    present: false
    source: embedded_properties
    sensitivity: LOCATION_IF_PRESENT
    retain_raw_value: false
  - field: attachment_names
    present: true
    source: pdf_structure
    sensitivity: REVIEW_REQUIRED
    retain_raw_value: false
  - field: modification_history
    present: true
    source: embedded_properties
    sensitivity: INTERNAL_CONTEXT_POSSIBLE
    retain_raw_value: false
classification:
  inherited_label: CONFIDENTIAL
  proposed_label: RESTRICTED
  proposed_categories:
    - personal_contact_information
    - potential_sensitive_attachment
  proposal_confidence: medium
  status: REVIEW_REQUIRED
  evidence_refs:
    - metadata-scan-204
    - permitted-content-review-204
  approved_label: null
  approval_ref: null
access_scope:
  tenant: customer-support-tenant
  readers:
    - assigned-support-agent
  bulk_export: false
downstream_locations:
  - private-document-storage
  - access-controlled-search-index
  - approved-document-backup
controls:
  - protect_source_and_extracted_metadata
  - enforce_server_side_document_access
  - suppress_sensitive_values_in_logs
  - inspect_preview_and_redacted_release
retention_rule_ref: approved-support-record-retention
deletion_workflow_ref: support-document-deletion
review_triggers:
  - external_publication
  - new_attachment
  - changed_purpose
  - changed_recipient
  - new_derived_dataset
~~~

Lưu ý: `proposal_confidence: medium` chỉ là độ chắc chắn của **nhận định**, không biểu diễn mức nhạy cảm. Khi `status: REVIEW_REQUIRED` và `approved_label: null`, hệ thống không được diễn giải rằng file đã được phê duyệt để xuất công khai. `object_ref` nên là tham chiếu được kiểm soát, tránh URL chia sẻ có thể truy cập tự do.

### 7.1. Khi nào lưu giá trị metadata thô?

Chỉ giữ giá trị gốc nếu nó **cần cho chức năng, truy vết, xác thực nguồn hoặc nghĩa vụ áp dụng**. Ví dụ, tài liệu chứng cứ có thể cần giữ tác giả và thời gian sửa gốc tại kho có quyền hạn chế; trang phát hành công khai có thể chỉ cần tác giả tổ chức và ngày phát hành đã duyệt.

Nếu chỉ cần biết ảnh có GPS để loại GPS trước khi công bố, catalog có thể lưu `embedded_location_present: true` và kết quả kiểm tra **không lưu tọa độ**. Tuy vậy, boolean cũng có thể là metadata nhạy cảm trong một số bối cảnh, nên quyền xem metadata cần được đánh giá.

## 8. Mẫu chính sách phân loại có thể triển khai

Để tránh quyết định tùy hứng, định nghĩa **quy tắc theo loại nguồn và loại rủi ro**. Bảng minh họa sau không phải danh sách pháp lý:

| Tín hiệu | Hành động khởi đầu | Điều kiện để thay đổi |
| --- | --- | --- |
| File sao chép nguyên từ tài sản RESTRICTED | Kế thừa mức bảo vệ RESTRICTED | Cần bằng chứng biến đổi và phê duyệt bản dẫn xuất |
| Ảnh chuẩn bị công bố có GPS EXIF | Gắn cờ nhạy cảm ở metadata vị trí | Tạo bản phát hành đã loại GPS, kiểm tra và duyệt |
| File chứa tên dự án/secret trong thuộc tính | Tăng nhãn hoặc chặn phát hành theo policy | Xử lý secret, rà soát hậu quả và bản sao |
| Không trích xuất được vì file lỗi/mã hóa | Giữ trạng thái UNKNOWN/REVIEW_REQUIRED | Rà soát thủ công hoặc quy trình kiểm tra khác đáng tin |
| Tên file có từ khóa nhạy cảm | Cần xác minh thêm | Không tự kết luận hoặc hạ nhãn từ một tên file |
| Tài liệu có tracked changes/comments | Xem cả nội dung ẩn và metadata | Chỉ xuất bản sau khi kiểm tra phiên bản/phần còn lại |
| File BI tổng hợp từ dữ liệu nhạy cảm | Kế thừa bảo vệ thận trọng và kiểm tra tái nhận dạng | Phê duyệt nhãn sau biến đổi và kiểm thử phù hợp |

### 8.1. Pseudocode cho việc đề xuất nhãn

~~~python
ORDER = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]

def stricter(a, b):
    return ORDER[max(ORDER.index(a), ORDER.index(b))]

def propose_label(asset, metadata_scan, source_policy):
    """Minh họa quyết định thận trọng, không phải bộ DLP hoàn chỉnh."""
    proposed = source_policy.inherited_label or "INTERNAL"
    reasons = []
    needs_review = False

    if metadata_scan.parse_failed or metadata_scan.encrypted_uninspected:
        needs_review = True
        reasons.append("cannot_verify_embedded_metadata")

    if metadata_scan.has_location_coordinates:
        proposed = stricter(proposed, "CONFIDENTIAL")
        reasons.append("embedded_location_metadata")

    if metadata_scan.detected_sensitive_personal_context:
        proposed = stricter(proposed, "RESTRICTED")
        reasons.append("sensitive_context_detected")

    if metadata_scan.detected_secret:
        proposed = stricter(proposed, "RESTRICTED")
        needs_review = True
        reasons.append("possible_live_secret")

    if asset.requested_external_release:
        needs_review = True
        reasons.append("external_release_requires_review")

    return {
        "proposed_label": proposed,
        "decision_status": "REVIEW_REQUIRED" if needs_review else "PROPOSED",
        "reasons": reasons,
    }
~~~

Trong triển khai thật, `detected_sensitive_personal_context` phải có định nghĩa và bằng chứng phù hợp; hệ thống **không tự quyết định căn cứ pháp lý** từ tên file hoặc kết quả của model. Pseudocode không tự hạ nhãn, không cấp quyền, không tự xóa file và không mặc định kết quả PROPOSED là đã được owner phê duyệt.

### 8.2. Không để người dùng tự đánh dấu Public để vượt chính sách

Tag do người gửi gắn có thể phục vụ mô tả nhu cầu, nhưng việc chuyển từ CONFIDENTIAL sang PUBLIC phải đi qua **quy trình xuất bản/khử dữ liệu nhạy cảm** có thẩm quyền. Hệ thống kiểm soát truy cập cần đọc **nhãn đã phê duyệt** từ nguồn đáng tin, không trực tiếp dùng `x-classification: public` trong request như một sự thật.

## 9. Gắn nhãn metadata trên data map và các bản sao dẫn xuất

Các bước trích xuất và tìm kiếm có thể tạo thêm nơi lưu dữ liệu. Mỗi nơi có thể có **metadata mới**, dữ liệu gốc hoặc cả hai:

~~~mermaid
flowchart TD
    U[Người dùng gửi PDF/ảnh/tài liệu] --> UP[Upload API]
    UP --> S[(Object storage: bản gốc)]
    S --> EX[Extractor giới hạn quyền]
    EX --> M[(Catalog: metadata cần thiết)]
    EX --> OCR[(OCR/text và preview)]
    OCR --> IDX[(Search index/chunk store)]
    S --> B[(Backup có lịch hết hạn)]
    M --> P[Policy engine và owner review]
    P --> ACL[Quyền xem, nhãn và hạn xuất]
    ACL --> VIEW[Người xem được ủy quyền]
    S --> R[Quy trình xóa/khử nhận dạng]
    OCR --> R
    IDX --> R
    M --> R
    B --> R
~~~

**Data map phải phân biệt:** bản gốc, bản đã chuyển định dạng, thumbnail, preview, text OCR, transcript, metadata đã trích xuất, chỉ mục tìm kiếm, vector embedding, log, file tạm và backup. Không mặc định xóa bản gốc sẽ xóa sạch mọi bản đã dẫn xuất.

### 9.1. Thay đổi nhãn và quyền phải lan tới bản sao

Nếu một tài liệu ban đầu là INTERNAL nhưng phát hiện dữ liệu cá nhân nhạy cảm:

- **Nâng nhãn** bản nguồn và những bản sao có thể chứa cùng thông tin.
- Thu hẹp quyền truy cập đối với **index, preview, snippet, API xuất và link chia sẻ**.
- Điều tra liệu trước đó đã có người dùng ngoài phạm vi xem/tải tài liệu hay chưa.
- Kiểm tra cache/CDN và TTL; không giả định một nhãn mới lập tức thu hồi mọi link cũ.
- Tạo bản đã loại thông tin nhạy cảm nếu mục đích chia sẻ cho nhóm rộng vẫn hợp lệ.
- Lưu provenance và version của quyết định, đồng thời xác minh các hệ thống downstream đã nhận nhãn.

### 9.2. Metadata của pipeline AI và tìm kiếm

Một vector store có thể lưu `source_document_id`, `chunk_id`, `tenant_id`, quyền nguồn và nhãn. Những trường đó quan trọng cho truy xuất và xóa, nhưng chỉ đủ nếu **quyền được kiểm tra ở truy vấn/đầu ra**, không chỉ ghi trong metadata. Nội dung tóm tắt hoặc embedding có thể còn tiết lộ thông tin nguồn và phải được quản lý như dữ liệu dẫn xuất, không coi là metadata vô hại.

## 10. Metadata minimization: thu thập và chia sẻ ít hơn

Phân loại metadata không có mục tiêu **thu gom càng nhiều thuộc tính càng tốt**. Từ yêu cầu nghiệp vụ, chọn những thuộc tính tối thiểu cần để lưu trữ, tìm kiếm, bảo vệ, kiểm toán hoặc thực hiện nghĩa vụ.

| Mục đích | Cần thực sự? | Phương án giảm dữ liệu |
| --- | --- | --- |
| **Hiển thị ảnh trên trang công khai** | Có thể cần kích thước, định dạng, quyền sử dụng ảnh | Xuất bản bản ảnh không kèm GPS, serial thiết bị và người chụp cá nhân nếu không cần |
| **Tìm tài liệu theo chủ đề nội bộ** | Cần chủ đề, mã tài liệu, nhóm người có quyền | Tránh lưu tên nhân viên trong searchable tags nếu chỉ cần mã và loại |
| **Kiểm tra có GPS nhúng** | Chỉ cần phát hiện để chặn hoặc loại | Lưu cờ `has_location_metadata`, không cần giữ tọa độ tại catalog |
| **Xác minh nguồn gốc tài liệu** | Có thể cần lịch sử, người ký, thời điểm và hash | Giữ metadata xác thực trong kho có quyền thay vì công bố toàn bộ |
| **Phát hiện tài liệu nhạy cảm** | Có thể cần category/label và dấu vết rule | Không lưu đoạn chứa số định danh nguyên văn vào ticket/alert |
| **Audit truy cập** | Cần ID tài sản, danh tính đã kiểm soát, thời gian và hành động | Không ghi text tài liệu hay trường metadata nhạy cảm dư |
| **Phân tích hoạt động lưu trữ** | Có thể chỉ cần số file, loại và kích thước tổng hợp | Tránh xuất tên file, chủ sở hữu và đường dẫn chi tiết nếu không cần |

### 10.1. Tránh hai sai lầm trái ngược

1. **Thu quá mức:** extractor lưu trọn XMP/EXIF, comments và author trong mọi index; dashboard hiển thị cho toàn bộ nhân viên. Cách này tạo thêm bản sao nhạy cảm và rủi ro lộ.
2. **Xóa bừa:** loại sạch metadata chứng cứ cần để xác thực tài liệu, truy tìm thay đổi, bảo đảm bản quyền hoặc điều tra sự cố theo nghĩa vụ. Cách này có thể làm giảm toàn vẹn, khả năng kiểm toán và giá trị pháp lý/nghiệp vụ.

Giải pháp là **phân loại theo từng mục đích**: bản gốc có quyền hạn chế và thời hạn phù hợp; bản chia sẻ được làm sạch; catalog giữ metadata cần thiết cho tìm kiếm và thực thi chính sách; log ghi sự kiện thay vì giá trị thô.

## 11. Masking, redaction và loại metadata khi chia sẻ

**Masking** là che một phần thông tin trong giao diện/đầu ra; **redaction** là loại bỏ không thể phục hồi thông tin khỏi bản được tạo để chia sẻ khi thực hiện đúng; **pseudonymization** thay định danh nhưng vẫn có thể liên kết; **anonymization** đòi hỏi đánh giá khả năng tái nhận dạng phù hợp. Những biện pháp này không thể xem là tương đương.

### 11.1. Quy trình tạo bản phát hành an toàn

1. Xác định **mục đích và bên nhận**: công chúng, đối tác có hợp đồng, nhóm nội bộ hay người kiểm toán.
2. Phân tích **nội dung và metadata**, kể cả EXIF/XMP, core properties, comments, revisions, metadata hình ảnh nhúng và attachment.
3. Giữ bản gốc theo chính sách bảo toàn chứng cứ, nếu có yêu cầu.
4. Tạo **bản dẫn xuất để phát hành** bằng công cụ loại thông tin không cần thiết, không chỉ che phần nhìn thấy.
5. Kiểm tra lại bằng công cụ độc lập hoặc quy trình thích hợp: metadata còn tồn tại không, text layer, comment, ảnh, nội dung ẩn, link và phiên bản có còn gì nhạy cảm?
6. Gắn nhãn/phê duyệt **cho chính bản phát hành**, ghi ID nguồn, phiên bản và phạm vi người nhận.
7. Chia sẻ qua kênh có quyền và thời hạn phù hợp; hạn chế bản copy trong log hoặc kho tạm.

**Ví dụ PDF:** vẽ hình chữ nhật đen lên dòng số định danh có thể chỉ che hiển thị; text layer bên dưới vẫn được trích xuất. Redaction đúng phải kiểm tra cả text, annotation, metadata, attachment và các lớp nội dung liên quan. Với tài liệu được ký số, việc loại metadata có thể ảnh hưởng tính hợp lệ của chữ ký; cần tạo bản phát hành/phụ bản có quy trình xác thực phù hợp, không tùy ý sửa bản gốc chứng cứ.

### 11.2. Metadata của bản chia sẻ phải được đánh giá lại

Một bản đã loại GPS không mặc nhiên PUBLIC nếu nội dung vẫn tiết lộ vị trí riêng tư hoặc dữ liệu cá nhân. Ngược lại, nếu cả nội dung và metadata còn lại đã được người có thẩm quyền kiểm tra và cho công bố, bản dẫn xuất có thể có nhãn thấp hơn **bản nguồn**, nhưng phải giữ mối liên hệ với quyết định và điều kiện phát hành.

## 12. Retention và xóa metadata trong toàn bộ vòng đời

Metadata có thể tồn tại lâu hơn tệp gốc trong **catalog, index, lịch sử phiên bản, log, bản sao đồng bộ, công cụ SaaS và backup**. Retention cần xem xét từng điểm:

| Nơi lưu | Câu hỏi quản trị | Biện pháp |
| --- | --- | --- |
| **Tệp gốc** | Đến khi nào còn cần phục vụ mục đích/điều kiện giữ? | Retention theo tài sản và quy tắc xóa hoặc lưu giữ hợp lệ |
| **Metadata nhúng** | Có cần giữ ở bản gốc, bản phát hành hoặc cả hai? | Bảo toàn bản nguồn nếu cần; loại thuộc tính thừa ở bản phát hành |
| **Data catalog** | Có cần giữ nhãn, người duyệt, thời điểm thay đổi sau khi tệp xóa? | Chỉ lưu audit metadata tối thiểu theo nghĩa vụ và hạn đã duyệt |
| **Search index/embedding** | Có thể còn tên file, chunk và text hoặc nguồn liên kết? | Đồng bộ xóa/thu hồi quyền, kiểm thử query và cache |
| **OCR/preview/thumbnail** | Có bản diễn giải hoặc nội dung nhạy cảm từ nguồn không? | Xóa bản dẫn xuất phù hợp với nguồn và mục đích |
| **Log và error tracking** | Có lưu raw metadata nhạy cảm hoặc thông tin chia sẻ không? | Không ghi dư tại nguồn, TTL, giới hạn quyền, quy trình sự cố |
| **Bản export và công cụ bên nhận** | Có thêm bản sao metadata ở ngoài hệ thống? | Định danh bên nhận, thời hạn, điều kiện xóa và bằng chứng |
| **Backup/version history** | Bản cũ chứa metadata đã thay/xóa? | Lịch hết hạn, quyền khôi phục, quy trình áp dụng lại xóa khi restore |
| **Staging/test** | Có dùng ảnh, PDF hoặc file thật chứa metadata cá nhân? | Synthetic data và metadata giả, ngoại lệ có kiểm soát |

### 12.1. Xóa tệp có nhất thiết xóa mọi bằng chứng audit?

Không phải lúc nào cũng vậy. Tổ chức có thể cần giữ một **bản ghi tối thiểu** chứng minh yêu cầu đã được xử lý theo nghĩa vụ, nhưng bản ghi đó không nên mặc nhiên chứa đầy đủ metadata cá nhân hoặc nội dung tài liệu. Điều kiện lưu giữ, loại bằng chứng và thời hạn cần được phê duyệt theo mục đích và các yêu cầu áp dụng.

### 12.2. Restore bản backup cũ có thể đưa metadata trở lại

Nếu bản backup cũ khôi phục cả object và chỉ mục, metadata đã xóa hoặc nhãn đã nâng mức có thể bị hồi sinh ở trạng thái cũ. Runbook nên có bước **đối chiếu thay đổi nhãn, quyền bị thu hồi, sự kiện xóa và lịch hết hạn**, sau đó cập nhật lại bản phục hồi trước khi mở truy cập. Không khẳng định “đã xóa ở mọi nơi” nếu backup bất biến còn dữ liệu tới hạn hết tuổi theo chính sách.

## 13. Bảo vệ luồng trích xuất và kiểm thử

### 13.1. Nguy cơ kỹ thuật của metadata không đáng tin

Metadata là **đầu vào không tin cậy** từ người dùng hoặc nhà cung cấp. File có thể cố ý chứa trường rất dài, sai encoding, đường dẫn tương đối độc hại, cấu trúc nén sâu, thuộc tính không chuẩn hoặc macro. Quy trình cần:

- Giới hạn kích thước file, tổng dữ liệu giải nén, độ sâu lồng và thời gian chạy parser.
- Chạy extractor trong môi trường giới hạn quyền/không có secret production, hạn chế outbound network khi không cần.
- Không thực thi macro/script hay tải tài nguyên ngoài chỉ để đọc metadata.
- Escape/encode giá trị metadata trước khi hiển thị trong HTML hoặc dashboard để tránh XSS/injection.
- Không đưa metadata thô vào query, lệnh shell hoặc URL nếu chưa được kiểm tra và mã hóa phù hợp.
- Giới hạn quyền ghi nhãn và audit mọi thay đổi được dùng để cấp quyền; không tin tag do client tự gửi.
- Xử lý file không đọc được dưới trạng thái cần rà soát, không coi là sạch.

### 13.2. Kịch bản kiểm thử cần có

| Trường hợp | Mục tiêu | Kết quả kỳ vọng |
| --- | --- | --- |
| Ảnh có GPS EXIF | Phân loại metadata vị trí và tạo bản chia sẻ | Bản phát hành không còn GPS nếu không cần; bản gốc có quyền |
| DOCX có author, comment và tracked change | Kiểm tra phần có thể bị bỏ sót | Phát hiện/đánh giá dữ liệu ẩn; không công bố chỉ từ trang hiển thị |
| PDF có text layer bị che bằng hình | Kiểm tra redaction thực sự | Trích xuất không còn văn bản bị loại trong bản phát hành |
| File mã hóa/không hỗ trợ | Kiểm tra trạng thái không xác định | Không tự hạ nhãn; yêu cầu rà soát |
| MIME và extension bất đồng | Chống tin client | Không phân loại sai chỉ bằng tên file |
| File được gắn `public` nhưng nguồn RESTRICTED | Kiểm tra nguồn nhãn và thẩm quyền | Không tự downgrade; chặn phát hành |
| Hai phiên bản có nội dung/metadata khác | Kiểm tra tái phân loại | Nhãn và index cập nhật theo phiên bản |
| File đã xóa còn thumbnail, OCR, index | Kiểm tra xóa lan truyền | Các bản dẫn xuất được xử lý theo chính sách |
| Quyền tài liệu bị thu hồi | Kiểm tra quyền trên metadata | Search, preview, metadata API không tiếp tục tiết lộ |
| Log parser khi lỗi | Kiểm tra phơi lộ qua observability | Không log subject, GPS, secret hoặc raw payload không cần |
| Staging dùng ảnh và PDF giả | Kiểm tra cách ly môi trường | Không có metadata nhận dạng người thật trong fixture |

### 13.3. Chỉ số chất lượng

| Chỉ số | Cách tính gợi ý | Cảnh báo khi diễn giải |
| --- | --- | --- |
| **Độ bao phủ inventory** | Số tài sản phi cấu trúc đã phát hiện và định danh / số tài sản tìm thấy trong phạm vi | Mẫu số thiếu hệ thống ngoài quy trình làm tỷ lệ bị thổi phồng |
| **Tỷ lệ có nhãn được xác minh** | Số tài sản có quyết định hợp lệ / tổng tài sản cần phân loại | Phân biệt nhãn dự đoán với nhãn được duyệt |
| **Tỷ lệ cần rà soát** | Tài sản có status REVIEW_REQUIRED / số tài sản quét | Tỷ lệ cao có thể do đầu vào khó, không chỉ do pipeline kém |
| **False negative theo mẫu kiểm chứng** | Nội dung nhạy cảm bị công cụ bỏ sót trong bộ mẫu đã thẩm định | Đặc biệt quan trọng trước khi mở quyền chia sẻ |
| **Tỷ lệ bản dẫn xuất đúng nhãn** | Bản index/preview/export kế thừa nhãn phù hợp / số bản kiểm tra | Cần xem cả quyền truy cập thực tế |
| **Thời gian cập nhật nhãn** | Từ thay đổi nguồn đến khi metadata, index và quyền đồng bộ | Độ trễ có thể tạo khoảng lộ dữ liệu |
| **Tỷ lệ xóa bản dẫn xuất có bằng chứng** | Lệnh xóa được xác minh downstream / tổng lệnh hợp lệ | Backup có thể có quy trình hết hạn riêng |

**Độ chính xác cao trên một bộ test đơn giản không bảo đảm không bỏ sót dữ liệu thật.** Kiểm thử nên có dữ liệu nhiều ngôn ngữ, scan chất lượng kém, định dạng đa dạng, nội dung lẫn metadata trái ngược, tài liệu lớn, dữ liệu dẫn xuất và tình huống lỗi.

## 14. Phân công trách nhiệm và xử lý ngoại lệ

| Vai trò | Nhiệm vụ |
| --- | --- |
| **Data owner** | Phê duyệt phạm vi, mức phân loại, mục đích và quyết định chia sẻ trong thẩm quyền |
| **Data steward** | Thiết kế metadata schema, kiểm kê, giải thích trường, theo dõi nhãn và chất lượng nguồn |
| **Security** | Thiết kế ngưỡng kiểm soát, DLP, đánh giá rủi ro parser, chia sẻ và sự cố |
| **Privacy/Legal/Compliance** | Xác minh điều kiện xử lý dữ liệu cá nhân/nhạy cảm và nghĩa vụ áp dụng |
| **Engineering/Custodian** | Triển khai extractor, catalog, IAM, mask, index, log, TTL, backup và xóa |
| **Business/Product owner** | Chứng minh dữ liệu/metadata cần cho chức năng nào, mức chi tiết và thời gian |
| **Data consumer/đối tác** | Chỉ dùng đúng mục đích, phạm vi được nhận và quy tắc chia sẻ tiếp |

### 14.1. Cơ chế xử lý xung đột nhãn

Nếu người gửi chọn PUBLIC nhưng file có nhãn RESTRICTED từ nguồn chuẩn, **không được tự giải quyết theo lựa chọn thấp hơn**. Tạo ticket nêu mã asset, phiên bản, tín hiệu mâu thuẫn, phạm vi bị ảnh hưởng, quyền hiện tại, người xử lý, thời hạn và điều kiện đóng. Nếu phát hiện secret hoạt động trong metadata/log công khai, cần kích hoạt quy trình xử lý sự cố phù hợp, kể cả thu hồi/luân chuyển credential khi cần.

### 14.2. Những sự kiện cần rà soát lại

- Nội dung, metadata, tác giả, hình thức xuất file hoặc lớp chỉnh sửa/nhận xét thay đổi.
- Thêm kiểu file, OCR, transcript, thumbnail generator, index hay dịch vụ AI.
- Thay người nhận, chính sách chia sẻ, phân quyền, vùng lưu hoặc SaaS.
- File chuyển trạng thái từ nội bộ sang phát hành công khai.
- Ghép nguồn hoặc thêm phân tích có thể suy luận đặc điểm nhạy cảm.
- Phát hiện tag khai báo sai, metadata bị giả, secret trong file hoặc file không thể trích xuất.
- Đổi retention, workflow xóa, backup/restore hoặc môi trường staging.

## 15. Bài tập tình huống: bộ tài liệu chuẩn bị công bố

**Bối cảnh.** Một công ty chuẩn bị công bố tài liệu giới thiệu sản phẩm gồm một PDF, một ảnh chụp hiện trường và một bảng tính tổng hợp. Người thiết kế đã đặt nhãn `public` cho cả ba file. Tuy nhiên:

- PDF có `Author` là tên cá nhân, custom property chứa mã dự án nội bộ; một dòng hợp đồng bị che bằng hình chữ nhật đen.
- Ảnh có tọa độ GPS và thời gian chụp trong EXIF, dù hình chỉ có sản phẩm.
- XLSX có worksheet ẩn chứa ghi chú của nhóm kinh doanh và external link tới tài liệu nội bộ.
- Pipeline tự tạo thumbnail, OCR, search index và lưu thông tin file trong log lỗi.
- Nhóm marketing muốn giữ tất cả bản gốc ở kho có link công khai vô thời hạn.

### 15.1. Yêu cầu thực hành

1. Xác định **đâu là metadata, đâu là content ẩn hoặc dẫn xuất** trong từng file.
2. Đề xuất nhãn ban đầu và lý do không thể tin `public` do người gửi tự chọn.
3. Thiết kế quy trình tạo bản phát hành bảo vệ nội dung lẫn metadata.
4. Chỉ ra các điểm lưu và bản sao phải được kiểm kê, phân quyền và áp dụng retention.
5. Mô tả cách xử lý khi file bị thay nội dung sau khi đã được duyệt.
6. Liệt kê bằng chứng kỹ thuật để xác minh bản phát hành không tiết lộ thông tin ngoài mục đích.

### 15.2. Đáp án định hướng

**Phân biệt:** Author, custom property, EXIF GPS và thời điểm là metadata; dòng hợp đồng ẩn dưới hình che là **nội dung vẫn có thể còn trong text layer**; worksheet ẩn là nội dung, external link là thuộc tính/liên kết có thể tiết lộ tài sản khác; OCR, thumbnail và index là bản dẫn xuất cần quản lý.

**Nhãn và thẩm quyền:** giữ nhãn bảo vệ thận trọng theo nguồn và tác động, đánh dấu REVIEW_REQUIRED; không phê duyệt công khai chỉ từ tag của người tạo. Data owner cùng các bên liên quan xác nhận mục đích và điều kiện phát hành, steward lưu bằng chứng, kỹ thuật tạo bản chia sẻ.

**Tạo bản phát hành:** sử dụng bản gốc có kiểm soát; loại metadata cá nhân/vị trí/thuộc tính nội bộ không cần thiết; redaction thật đối với nội dung không được công bố; kiểm tra sheet ẩn, comment, external link và mọi lớp nhúng; xác minh bằng kiểm tra độc lập. Sau đó gắn nhãn riêng cho **bản xuất bản đã rà soát**.

**Data map/retention:** quản lý kho nguồn, bản phát hành, thumbnail, OCR, search index, cache, file tạm, log, backup và hệ thống phân phối/đối tác. Chỉ bản phát hành đã được duyệt mới được đưa lên kênh công khai; bản gốc giữ theo mục đích và lịch được duyệt. Link và file tạm có hạn tồn tại phù hợp.

**Thay đổi và kiểm chứng:** nếu file có version mới, quyết định cũ không mặc nhiên áp dụng; cần quét và rà soát lại. Bằng chứng gồm report metadata trước/sau, kiểm tra text layer và nội dung ẩn, test quyền bucket/link, kết quả tìm kiếm, log không chứa thuộc tính nhạy cảm, nhãn/phiên bản quyết định và cấu hình lifecycle/xóa.

## 16. Checklist triển khai metadata classification

- [ ] Đã định nghĩa rõ **metadata, content, dữ liệu dẫn xuất và nhãn bảo vệ**.
- [ ] Đã phát hiện tài sản phi cấu trúc theo nguồn, owner, hệ thống, phiên bản và mục đích.
- [ ] Đã nhận diện EXIF/XMP, properties, headers, comments, revisions và phần nội dung ẩn liên quan.
- [ ] Có quy tắc đánh giá **metadata tự thân có nhạy cảm không**, không chỉ dùng metadata để suy ra nhãn content.
- [ ] Có thang nhãn và category tags theo ngữ cảnh, tác động, nghĩa vụ áp dụng.
- [ ] Có quy tắc kế thừa nhãn nguồn, nâng mức, xử lý bản ghép và phê duyệt downgrade.
- [ ] Nguồn tự khai báo không được tự quyết định quyền Public; parser lỗi dẫn tới REVIEW_REQUIRED.
- [ ] Hệ thống phân biệt proposed label, confidence, approved label và người phê duyệt.
- [ ] Trích xuất file trong môi trường giới hạn quyền và có xử lý input không đáng tin.
- [ ] Catalog không lưu nguyên GPS, địa chỉ, subject, secret hoặc nội dung nhạy cảm khi không cần.
- [ ] Phân quyền tại server cho cả nội dung, metadata, search, preview và export.
- [ ] Bản phát hành đã được kiểm tra metadata, text layer, nội dung ẩn và khả năng tái nhận dạng.
- [ ] Data map ghi nhận OCR, transcript, thumbnail, index, embedding, log, cache, backup và bên nhận.
- [ ] Có retention và quy trình xóa/thu hồi quyền cho nguồn và các bản sao dẫn xuất.
- [ ] Staging/test ưu tiên file và metadata giả, không copy production mặc định.
- [ ] Đã thử trường hợp lỗi extractor, thay version, mâu thuẫn nhãn, chia sẻ ngoài và phục hồi backup.
- [ ] Có bằng chứng, người chịu trách nhiệm, ngày rà soát và trigger đánh giá lại.

**Ghi nhớ:** metadata của dữ liệu phi cấu trúc không chỉ là “thông tin phụ” vô hại. Tên file, tác giả, EXIF, header, tag, lịch sử và quan hệ chia sẻ có thể tự tiết lộ thông tin nhạy cảm; đồng thời chúng giúp xác định nguồn, quyền và mục đích của nội dung. Metadata classification hiệu quả phải **phân loại chính metadata, dùng nó như tín hiệu có kiểm chứng để phân loại tài sản, kiểm soát nhãn được phê duyệt và quản lý mọi bản dẫn xuất**, từ lúc thu thập cho tới khi retention, xóa và khôi phục kết thúc.
