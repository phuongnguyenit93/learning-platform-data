# Unstructured data labeling: Gắn nhãn dữ liệu phi cấu trúc

Một trường `customer_email` trong cơ sở dữ liệu tương đối dễ đưa vào danh mục và gắn chính sách. Nhưng nếu cùng địa chỉ email đó xuất hiện trong email hỗ trợ, ảnh chụp màn hình, tệp PDF, bản ghi cuộc gọi, tin nhắn chat hoặc nội dung được mô hình AI tóm tắt, việc xác định **dữ liệu ở đâu, nhạy cảm đến mức nào và ai được dùng** trở nên phức tạp hơn. Đây là vấn đề của **unstructured data labeling** — gắn nhãn có thể kiểm chứng cho dữ liệu phi cấu trúc và duy trì hiệu lực của nhãn trong suốt vòng đời.

Bài học thuộc chương **Dữ liệu phi cấu trúc** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, từ kiểm kê, nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu, cũng như bảo vệ log, bản sao và dữ liệu kiểm thử.

Sau bài học, người học có thể:

- Giải thích sự khác biệt giữa **nhận diện nội dung**, **phân loại mức độ**, **gắn nhãn metadata** và **thực thi chính sách**.
- Thiết kế taxonomy nhãn cho tài liệu, email, chat, ảnh, âm thanh, video và nội dung trộn nhiều định dạng.
- Kết hợp gắn nhãn thủ công, quy tắc tự động và phân loại có hỗ trợ mô hình, có cơ chế xử lý độ tin cậy và sai sót.
- Xác định nhãn ở cấp tệp, đoạn, vùng, trang và dữ liệu dẫn xuất; quản lý nhãn khi trích xuất, chia sẻ, tóm tắt hoặc lập chỉ mục tìm kiếm.
- Liên kết nhãn với mục đích, quyền truy cập, masking, DLP, retention và yêu cầu xóa.
- Kiểm thử end-to-end để bảo đảm nhãn không mất khi chuyển dữ liệu qua API, object storage, email, backup hoặc pipeline AI.

## 1. Dữ liệu phi cấu trúc là gì?

**Dữ liệu phi cấu trúc** (*unstructured data*) là nội dung không được tổ chức chủ yếu dưới một schema hàng-cột hoặc các trường cố định phục vụ truy vấn trực tiếp. Ví dụ gồm văn bản tự do, tài liệu, email, ảnh, bản ghi âm, video hoặc những nội dung hỗn hợp.

“Phi cấu trúc” **không có nghĩa hoàn toàn không có cấu trúc**. Tệp PDF có trang, email có tiêu đề/người gửi/đính kèm, ảnh có metadata, bản ghi âm có mốc thời gian, còn nội dung chat có tác giả và thread. Điều khó là **ngữ nghĩa nhạy cảm thường nằm trong nội dung**, không chỉ trong tên tệp hay schema.

| Loại tài sản | Nội dung thường gặp | Dữ liệu nhạy cảm có thể nằm ở đâu? |
|---|---|---|
| Tài liệu Office/PDF | Hợp đồng, hóa đơn, báo cáo, hồ sơ nhân sự | Thân tài liệu, bảng, bình luận, revision, metadata, tệp đính kèm |
| Email | Trao đổi, yêu cầu hỗ trợ, xác nhận giao dịch | Subject, body, header, chữ ký, attachment, quoted thread |
| Chat/ticket | Mô tả lỗi, khiếu nại, trao đổi trực tuyến | Tin nhắn tự do, đoạn trích, file upload, ảnh màn hình |
| Ảnh/scan | Chụp giấy tờ, biểu mẫu, hiện trường | Chữ trong ảnh, khuôn mặt, biển số, thông tin vị trí, EXIF |
| Âm thanh | Gọi hỗ trợ, ghi chú giọng nói | Lời nói, tên, số tài khoản, bối cảnh và metadata |
| Video | Cuộc họp, hướng dẫn, ghi hình hỗ trợ | Khung hình, màn hình chia sẻ, lời thoại, phụ đề |
| Source code/log đính kèm | Tệp debug, config, incident attachment | API key, mật khẩu, token, đường dẫn nội bộ, dữ liệu khách hàng |
| Nội dung sinh ra/dẫn xuất | Tóm tắt, kết quả OCR, transcript, embedding, chỉ mục | Thông tin được trích lại, suy ra hoặc có thể truy vết từ dữ liệu nguồn |

Cả tài liệu lẫn phần metadata của nó đều cần xem xét. Một tệp đặt tên `report-final.pdf` có thể chứa số định danh trong nội dung, còn `report-private-customer-name.pdf` đã vô tình tiết lộ thông tin nhạy cảm ngay trong tên tệp.

### 1.1. Tại sao dữ liệu phi cấu trúc khó kiểm soát?

Có năm đặc điểm quan trọng:

1. **Ngữ nghĩa phụ thuộc ngữ cảnh.** Chuỗi số có thể là số đơn hàng, mã kiểm thử hoặc mã định danh cá nhân. Một bộ dò theo mẫu không thể quyết định hoàn toàn chỉ từ định dạng.
2. **Nhiều nơi chứa và nhiều bản sao.** Cùng tài liệu có thể tồn tại trong email, ổ đĩa chia sẻ, chat, ticket, bản download và kho lưu trữ đám mây.
3. **Nội dung thay đổi liên tục.** Người dùng thêm chú thích, trích dẫn, đính kèm hoặc chèn ảnh mới; nhãn cũ có thể không còn phù hợp.
4. **Một tài liệu có nhiều mức nhạy cảm.** Tiêu đề có thể công khai, đoạn giữa chứa dữ liệu nội bộ, phụ lục chứa bí mật ở mức cao.
5. **Nhiều định dạng và lớp ẩn.** OCR, image layer, hidden sheets, comments, transcript, thumbnail, cache và metadata có thể chứa thông tin không xuất hiện trong phần xem trước.

Vì vậy, gắn nhãn phi cấu trúc phải kết hợp **phát hiện nội dung + hiểu bối cảnh + chính sách + khả năng truy vết**.

## 2. “Label” là gì và khác “tag” thế nào?

**Label** là nhãn được gắn với dữ liệu hoặc một phần của dữ liệu để mô tả thuộc tính quản trị có ý nghĩa cho việc ra quyết định: mức phân loại, loại thông tin, mục đích được phép, điều kiện chia sẻ hoặc trạng thái lưu giữ.

Một nhãn bảo mật có thể là `CONFIDENTIAL`; nhãn loại dữ liệu có thể là `PERSONAL_CONTACT`; nhãn mục đích có thể là `CUSTOMER_SUPPORT`. **Không nên gộp mọi ý nghĩa vào một chuỗi duy nhất.**

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Content detection** — phát hiện | Phát hiện một đoạn có dạng email | Tạo tín hiệu: nội dung *có thể* thuộc loại nhạy cảm |
| **Data category** — nhóm dữ liệu | `PERSONAL_CONTACT`, `FINANCIAL`, `CREDENTIAL` | Mô tả bản chất thông tin |
| **Classification level** — mức bảo vệ | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `SECRET` | Định hướng mức kiểm soát |
| **Processing purpose** — mục đích | `SUPPORT_TICKET_RESOLUTION` | Giới hạn dữ liệu được sử dụng để làm gì |
| **Handling label** — yêu cầu xử lý | `NO_EXTERNAL_SHARE`, `MASK_BEFORE_EXPORT` | Tham chiếu kiểm soát bổ sung |
| **Lifecycle label** — trạng thái vòng đời | `RETENTION_POLICY_42`, `HOLD_ACTIVE` | Liên kết chính sách giữ và xóa |
| **Ad hoc tag** — thẻ tìm kiếm | `project-sunrise`, `invoice` | Hỗ trợ tìm kiếm, không nhất thiết có hiệu lực chính sách |

Một tag “quan trọng” do người dùng tự đặt không đương nhiên tương đương nhãn được phê duyệt. Nhãn dùng để **cấp/giới hạn quyền** cần được quản lý nguồn gốc, phiên bản và quyền thay đổi.

### 2.1. Nhãn không phải là biện pháp bảo vệ

Ghi `classification: SECRET` vào metadata không tự mã hóa file, chặn email ra ngoài hay xóa bản sao. Nhãn chỉ có giá trị nếu các điểm thực thi như storage, API, DLP, hệ thống chia sẻ, công cụ tìm kiếm và quy trình retention **đọc nhãn từ nguồn đáng tin và áp dụng policy**.

Ngược lại, một hệ thống mã hóa ổ đĩa tốt nhưng không có nhãn cũng khó biết tài liệu nào được xuất cho vendor hoặc khi nào phải xóa.

## 3. Thiết kế taxonomy nhãn nhiều chiều

Một thiết kế khả thi có thể tách ít nhất sáu chiều:

| Chiều | Câu hỏi cần trả lời | Giá trị minh họa |
|---|---|---|
| **Mức phân loại** | Nếu lộ/sửa/mất, hậu quả tới đâu? | `INTERNAL`, `CONFIDENTIAL`, `SECRET` |
| **Nhóm dữ liệu** | Nội dung chứa loại thông tin nào? | `PERSONAL_CONTACT`, `HEALTH_CONTEXT`, `ACCESS_SECRET` |
| **Mục đích xử lý** | Vì sao được thu thập/sử dụng? | `SUPPORT_CASE_HANDLING` |
| **Giới hạn chia sẻ** | Ai và kênh nào được nhận? | `INTERNAL_ONLY`, `APPROVED_VENDOR_ONLY` |
| **Vòng đời** | Khi nào hết mục đích và xóa? | Tham chiếu retention rule và mốc bắt đầu |
| **Nguồn và độ tin cậy** | Nhãn do ai/công cụ nào đặt, có được xác minh? | `manual_verified`, `auto_pending_review` |

Các tên và thang mức chỉ mang tính minh họa; mỗi tổ chức cần định nghĩa **taxonomy chính thức**, mức mặc định cho dữ liệu chưa biết, người duyệt, quy tắc chuyển mức và mapping sang công cụ.

### 3.1. Phân loại theo tác động, không chỉ từ khóa

Không phải mọi văn bản có từ “mật khẩu” đều chứa credential. Ngược lại, một chuỗi không có từ khóa nào vẫn có thể là khóa truy cập. Phân loại nên dựa trên:

- **Loại nội dung:** tài chính, thông tin cá nhân, thông tin an ninh, bí mật thương mại.
- **Mức hậu quả khi lộ:** ảnh hưởng tới người dùng, tổ chức, đối tác hoặc tính bảo mật của hệ thống.
- **Quy mô và khả năng liên kết:** một địa chỉ email riêng lẻ khác với bản export hàng trăm nghìn hồ sơ; các bản ghi nhỏ có thể trở nên nhạy cảm khi ghép.
- **Mục đích, ngữ cảnh, người nhận:** email cần cho ticket không mặc nhiên được dùng để phân tích tiếp thị.
- **Nghĩa vụ hiện hành:** cam kết, hợp đồng và quy định liên quan được người có thẩm quyền xác định.

Nhãn `SECRET` không đồng nghĩa với “secret kỹ thuật”: tài liệu thương vụ có thể ở mức `SECRET` nhưng không chứa token; một token có thể cần chính sách đặc biệt ngay cả khi nằm trong một file vốn được ghi nhãn `INTERNAL`.

### 3.2. Phân biệt confidence với cấp nhạy cảm

Một hệ thống phát hiện có thể trả `confidence=0.65` rằng ảnh chứa dữ liệu liên hệ; điều đó **không có nghĩa nhãn độ nhạy cảm là 65% của `CONFIDENTIAL`**. Cấp phân loại là quyết định chính sách; confidence phản ánh độ tin cậy của phép nhận diện.

Nên lưu riêng:

- `proposed_label` — mức/loại do công cụ đề xuất.
- `confidence` — độ tin cậy của tín hiệu theo thang đã xác định.
- `review_state` — cần kiểm chứng hay đã được chấp thuận.
- `final_label` — nhãn có hiệu lực do quy trình có thẩm quyền xác nhận.

Nếu chưa có đủ bằng chứng, cần đánh dấu `UNKNOWN` hoặc `PENDING_REVIEW` và áp dụng mặc định bảo thủ cho dữ liệu có nguy cơ cao. **Không mặc định tài liệu không quét được là `PUBLIC`.**

## 4. Chọn phạm vi gắn nhãn: tệp, vùng hay nội dung dẫn xuất?

Không phải công cụ nào cũng hỗ trợ nhãn ở cùng độ chi tiết.

| Đơn vị gắn nhãn | Ví dụ | Ưu điểm | Giới hạn |
|---|---|---|---|
| **Toàn asset/file** | `contract-123.pdf` là `CONFIDENTIAL` | Dễ thực thi tại kho file | Có thể hạn chế quá mức các phần không nhạy cảm |
| **Trang/slide/section** | Trang 7 của PDF có hồ sơ cá nhân | Cho phép chia sẻ phần đã lọc | Khó bảo toàn khi sắp xếp/sao chép trang |
| **Đoạn văn / text span** | Ký tự 120–143 là email | Hỗ trợ masking chính xác | Offset thay đổi khi OCR hoặc chỉnh sửa |
| **Vùng ảnh / khung hình** | Hình chữ nhật chứa số định danh | Có thể che đúng vùng | Độ chính xác OCR/detection thay đổi |
| **Khoảng thời gian âm thanh/video** | 01:20–01:38 là đoạn đọc số liên hệ | Hỗ trợ cắt/che tiếng | Từ và mốc thời gian có thể lệch |
| **Fragment/chunk trong index** | Đoạn tài liệu được đưa vào search/RAG | Kiểm soát truy xuất theo phần | Dễ mất liên kết nguồn hoặc lan nội dung nhạy cảm sang chunk khác |

Nếu một tệp chứa đoạn `SECRET` mà hệ thống **không có khả năng tách và thực thi chính sách theo phần**, tài sản thường cần được bảo vệ theo mức phù hợp với nội dung nhạy cảm nhất. Khi tạo **bản phái sinh đã loại bỏ nội dung nhạy cảm và được kiểm chứng**, có thể đánh giá cấp mới cho bản phái sinh đó.

Không được hạ nhãn tệp gốc chỉ vì giao diện xem trước đã che vài ký tự.

### 4.1. Label inheritance và sticky labels

Khi thực hiện copy, export, convert, OCR, transcribe hoặc transform, đầu ra nên ghi được **nguồn, phần dữ liệu được sử dụng, nhãn hiện hành và chính sách cần kế thừa**. Ví dụ:

- PDF → ảnh trang: nội dung ảnh có thể mang cùng độ nhạy cảm với trang PDF nguồn.
- Ảnh → OCR text: văn bản OCR có thể chứa dữ liệu nhạy cảm trước đó chỉ nằm trong pixel.
- Âm thanh → transcript: transcript cần được phân loại, không mặc định `PUBLIC`.
- Ticket → tóm tắt: nếu tóm tắt chứa email hay tình huống nhạy cảm, vẫn phải giữ bảo vệ tương ứng.
- File → embedding/vector: vector không mặc nhiên vô danh hay không thể suy ra nội dung, cần đánh giá điều kiện truy xuất và liên kết.

**Sticky label** là cách nói về việc nhãn hoặc nghĩa vụ đi theo dữ liệu khi nó được chuyển hoặc biến đổi. Việc lan truyền phải được thực thi, kiểm thử và có trường hợp ngoại lệ rõ ràng; không thể chỉ giả định mọi hệ thống đều hiểu nhãn.

## 5. Quy trình gắn nhãn dữ liệu phi cấu trúc

```mermaid
flowchart TD
    A["Nguồn: email, file, chat, ảnh, audio, video"] --> B["Đăng ký asset, owner, nguồn và mục đích"]
    B --> C["Phát hiện định dạng và nội dung có kiểm soát"]
    C --> D["Trích xuất an toàn: text, OCR, transcript, metadata"]
    D --> E["Phát hiện nhóm dữ liệu và dấu hiệu nhạy cảm"]
    E --> F["Đề xuất label + confidence + provenance"]
    F --> G{"Cần xác minh thủ công?"}
    G -- "Có" --> H["Reviewer kiểm tra trong môi trường bảo vệ"]
    G -- "Không" --> I["Áp dụng policy đã được phép tự quyết"]
    H --> J["Phê duyệt / sửa / nâng mức / cách ly"]
    I --> K["Ghi nhãn có phiên bản và liên kết nguồn"]
    J --> K
    K --> L["Thực thi access, DLP, masking, retention"]
    L --> M["Theo dõi bản sao và đánh giá lại khi thay đổi"]
```

Quy trình trong sơ đồ chỉ là khung. Nếu tổ chức cấm chuyển một loại tài liệu ra khỏi môi trường tin cậy, **không được tải tài liệu lên công cụ AI/OCR bên ngoài chỉ để gắn nhãn**. Bước trích xuất và phát hiện phải chạy trong vùng phù hợp, với mục đích và điều kiện xử lý đã được duyệt.

### Bước 1: Kiểm kê nguồn dữ liệu phi cấu trúc

Bắt đầu từ các kho và kênh thực tế: object storage, file server, shared drive, email, ticket, chat, nền tảng quản lý tài liệu, CRM attachments, kho multimedia và tệp xuất từ ứng dụng.

Mỗi nguồn cần có `source_id`, owner, kênh thu thập, mục đích, nhóm người nhận và chính sách lưu. Một bản sao tải xuống máy nhân viên hoặc bản gửi qua email có thể nằm ngoài hệ thống nguồn; data map phải thể hiện các đường chia sẻ quan trọng.

### Bước 2: Nhận diện định dạng và các lớp nội dung

Kiểm tra MIME/loại file thực tế, container, phiên bản và khả năng có đối tượng nhúng. Ví dụ:

- PDF có thể là PDF text-based, ảnh scan hoặc hỗn hợp.
- DOCX/XLSX/PPTX có thể chứa phần chú thích, nội dung ẩn, revision, bảng, media nhúng.
- ZIP có thể chứa tệp con ở nhiều cấp, cần giới hạn độ sâu, kích thước và an toàn giải nén.
- Email có quoted history và attachment tách biệt.
- Ảnh có EXIF và chữ có thể chỉ đọc được nhờ OCR.
- Video có phụ đề, âm thanh và nhiều khung hình thay đổi theo thời gian.

**Không tin hoàn toàn vào phần mở rộng file** do người dùng gửi. Pipeline trích xuất cần giới hạn tài nguyên, kiểm soát file nguy hiểm, file mã hóa/không đọc được và có cơ chế cách ly thay vì bỏ qua.

### Bước 3: Phát hiện thông tin cần gắn nhãn

Có thể phối hợp:

- **Rule-based:** nhận dạng pattern, tên field, dấu hiệu định dạng của số/tokens, nội dung có cấu trúc trong văn bản.
- **Dictionary/keyword:** thuật ngữ nội bộ, danh sách dự án hoặc nhãn tài liệu có kiểm soát.
- **Entity detection/ML:** phát hiện tên người, địa chỉ, thông tin tài chính, nội dung nhạy cảm theo ngữ cảnh.
- **OCR/ASR:** trích xuất chữ từ ảnh và lời nói từ âm thanh để tạo thêm tín hiệu.
- **Nguồn metadata tin cậy:** owner, thư mục nghiệp vụ, nhãn do người soạn đặt, hợp đồng chia sẻ, data map.
- **Manual review:** trường hợp độ tin cậy thấp, ảnh hưởng cao hoặc xuất dữ liệu ra khỏi miền tin cậy.

Các tín hiệu phát hiện **có thể sai**. Mã sản phẩm có thể giống số định danh; ảnh mờ có thể bỏ sót số tài khoản; từ ngữ viết tắt, nhiều ngôn ngữ và nội dung viết tay làm giảm chất lượng phát hiện. Một mô hình cho ra kết luận “không có dữ liệu nhạy cảm” cũng không phải chứng minh chắc chắn.

### Bước 4: Đưa ra nhãn chính thức và ghi bằng chứng

Tài liệu phải có nhãn ở mức phù hợp, trạng thái review, lý do và nguồn. Có thể lưu một phần bằng chứng như `detection_type=CONTACT_EMAIL`, `page=2`, `span_ref=...`, **không nhất thiết lưu lại giá trị email thật** trong catalog hoặc audit.

Khi có xung đột giữa nhãn thủ công và nhãn tự động, cần quy tắc rõ: báo reviewer, kiểm tra tác động, giữ mức bảo vệ cao hơn tạm thời nếu cần. Không mặc định “nhãn cuối cùng được ghi là đúng” hay cho phép bất kỳ người dùng nào tự hạ cấp.

### Bước 5: Tích hợp với điểm thực thi

Nhãn cần được các hệ thống thực thi sử dụng:

- Tự động hoặc có điều kiện **hạn chế truy cập**, hiển thị và tải về.
- **DLP** kiểm tra gửi email, chia sẻ link, upload sang bên ngoài hoặc export.
- **Masking/redaction** trước khi tạo bản chia sẻ ít nhạy cảm.
- **Purpose limitation** giới hạn người nhận và tác vụ.
- **Retention/deletion** áp dụng theo loại asset, mục đích và nghĩa vụ.
- **Audit** ghi hành động, người dùng, quyết định và phiên bản policy mà không sao chép nội dung nhạy cảm.

## 6. Ví dụ thiết kế metadata cho một tệp phi cấu trúc

Tình huống: một ticket hỗ trợ chứa PDF có thông tin liên hệ và ảnh chụp màn hình. File cần cho mục đích giải quyết ticket nhưng không cần chuyển nguyên bản cho đội phân tích.

Ví dụ schema YAML minh họa; các ID, tên và giá trị đều là giả định:

```yaml
asset_id: support/ticket-5821/attachment-2
file_type: application/pdf
asset_role: support_attachment
source:
  origin: customer_upload
  ingress_point: support-ticket-api
  source_id: helpdesk/customer-attachments
  parent_record_id: ticket-5821

ownership:
  data_owner: customer-support-owner
  technical_custodian: helpdesk-platform
  security_reviewer: product-security

classification:
  effective_level: CONFIDENTIAL
  policy_version: DATA_LABELING_V3
  status: VERIFIED
  categories:
    - PERSONAL_CONTACT
    - SUPPORT_CASE_DETAIL
  basis:
    - "Nội dung chứa thông tin liên hệ của người gửi"
    - "Ảnh đính kèm liên quan yêu cầu hỗ trợ"

detected_regions:
  - region_id: pdf-page-1-text-span-7
    type: CONTACT_EMAIL
    proposed_level: CONFIDENTIAL
    review_state: VERIFIED
  - region_id: pdf-page-2-image-3
    type: SCREENSHOT_WITH_ACCOUNT_CONTEXT
    proposed_level: CONFIDENTIAL
    review_state: VERIFIED

allowed_purposes:
  - support_case_resolution
allowed_consumers:
  - assigned_support_agents
sharing_policy_ref: SUPPORT_ATTACHMENT_SHARING_V2
retention_policy_ref: SUPPORT_CASE_ATTACHMENT_V2

handling:
  restricted_external_share: true
  require_redaction_for_analytics: true
  log_file_contents: false
  label_propagation_required: true

lineage:
  derived_assets:
    - support/ticket-5821/redacted-summary-v1

review:
  approved_by: support-data-steward
  last_reviewed_on: "2026-11-30"
  recheck_on_content_change: true
```

Metadata không nên lưu **nguyên nội dung nhạy cảm** hoặc bản base64 của attachment. `region_id` trỏ đến vùng trong một phiên bản tệp; khi tệp bị chỉnh sửa hoặc OCR được chạy lại, offset và vị trí có thể thay đổi nên phải gắn với `content_version` hoặc digest được quản lý theo chính sách.

### 6.1. Dùng label ở nhiều mức không có nghĩa cho phép chia sẻ một phần tự do

Nếu phần lớn tài liệu là `INTERNAL` nhưng một trang có dữ liệu `CONFIDENTIAL`, có thể tạo **bản sao đã được redaction có kiểm chứng** rồi đánh giá lại mức bảo vệ của bản đó. Tuy nhiên, người dùng không nên chỉ xóa một đoạn hiển thị trong trình xem PDF mà bỏ sót layer, text extraction, thumbnail, lịch sử phiên bản hoặc file nguồn.

Hành động redaction cần **loại thông tin khỏi kết quả chia sẻ**, không chỉ vẽ một hình chữ nhật đen phía trên nội dung có thể trích xuất.

## 7. Gắn nhãn thủ công và tự động: chọn chiến lược kết hợp

| Chiến lược | Phù hợp khi | Ưu điểm | Điểm cần kiểm soát |
|---|---|---|---|
| **Manual labeling** | Tài liệu ít, giá trị cao hoặc đòi hỏi hiểu bối cảnh sâu | Có thể lý giải theo nghiệp vụ | Chậm, không nhất quán, phụ thuộc người phân loại |
| **Rule-based auto-labeling** | Loại thông tin có dấu hiệu rõ, quy tắc ổn định | Dễ kiểm thử và giám sát | False positive/negative, dễ bỏ sót biến thể |
| **ML-assisted labeling** | Nội dung phong phú, nhiều ngôn ngữ/định dạng | Hỗ trợ phát hiện tín hiệu phức tạp | Chất lượng phụ thuộc dữ liệu, drift, khó giải thích |
| **Metadata inheritance** | Bản sao hoặc dẫn xuất có provenance đáng tin | Giữ liên kết và giảm thao tác | Có thể gắn nhãn sai nếu nguồn đã thay đổi |
| **Hybrid + human review** | Quy mô lớn nhưng vẫn có trường hợp nhạy cảm | Kết hợp tốc độ và kiểm soát | Cần ngưỡng review, owner, SLA và audit |

Một chiến lược an toàn có thể chia trường hợp như sau:

- **Dấu hiệu bí mật nghiêm trọng:** cách ly/hạn chế truy cập ngay, yêu cầu kiểm tra; nếu là credential đã lộ cần quy trình ứng phó và đánh giá thu hồi.
- **Độ tin cậy cao, chính sách rõ và rủi ro thấp:** tự động áp nhãn theo policy đã được phê duyệt, có cơ chế hậu kiểm.
- **Độ tin cậy thấp hoặc ảnh hưởng cao:** `PENDING_REVIEW`, giữ bảo vệ thận trọng cho đến khi người có thẩm quyền quyết định.
- **Không đọc được hoặc trích xuất thất bại:** ghi `UNSCANNED`, hạn chế chia sẻ và tạo nhiệm vụ xử lý, không tự động xem là không nhạy cảm.

### 7.1. Precision, recall và chi phí sai nhãn

- **False negative (bỏ sót):** nội dung chứa bí mật nhưng được gắn nhãn thấp; có thể gây lộ khi chia sẻ.
- **False positive (báo nhầm):** tài liệu không nhạy cảm nhưng được gắn nhãn cao; gây cản trở hợp tác và tăng chi phí xử lý.
- **Precision:** trong các phần được dự đoán nhạy cảm, tỷ lệ dự đoán đúng.
- **Recall:** trong các phần thực sự nhạy cảm, tỷ lệ hệ thống phát hiện được.

Nếu dùng hệ thống ML để hỗ trợ gắn nhãn, cần đánh giá tập mẫu theo loại file, ngôn ngữ, chất lượng scan, nguồn, mức nhạy cảm và phiên bản mô hình. **Không chỉ dùng một con số accuracy chung**. Một tài liệu hiếm chứa secret thật có thể rất quan trọng dù chiếm tỷ lệ nhỏ.

### 7.2. Human review phải bảo vệ người và dữ liệu

Reviewer được giao kiểm tra tài liệu nhạy cảm cần được **cấp quyền theo nhiệm vụ**, có hướng dẫn tránh lưu nội dung vào công cụ không được phép và giới hạn thông tin nhìn thấy ở mức cần thiết. Nếu công cụ hỗ trợ xem vùng trích, nên giảm hiển thị toàn bộ hồ sơ.

Quyết định của reviewer phải có ID, phiên bản, lý do và dấu vết thay đổi; không tự sao chép tài liệu vào ticket hoặc chat nội bộ chỉ để hỏi cách gắn nhãn.

## 8. Cấp quyền chia sẻ và DLP dựa trên nhãn

Một label hữu ích khi nó ảnh hưởng trực tiếp đến hành động được phép.

Ví dụ ma trận policy **minh họa**:

| Nhãn | Xem nội bộ | Chia sẻ đối tác | Xuất ra thiết bị | Đưa vào pipeline AI/analytics |
|---|---|---|---|---|
| `PUBLIC` | Có, theo quyền hệ thống | Nếu đã được phép công bố | Theo policy | Theo mục đích và điều kiện áp dụng |
| `INTERNAL` | Theo vai trò | Cần kiểm soát người nhận | Kiểm soát theo nhóm | Chỉ nội dung cần thiết |
| `CONFIDENTIAL` | Need-to-know | Phê duyệt/điều kiện cụ thể | Hạn chế và ghi audit | Tối thiểu hóa, redaction, review bên nhận |
| `SECRET` | Quyền rất hạn chế | Mặc định chặn nếu chưa có ngoại lệ có thẩm quyền | Kiểm soát chặt | Không đưa ra ngoài vùng được phê duyệt nếu chưa thẩm định |
| `UNKNOWN/UNSCANNED` | Cách ly hoặc hạn chế phù hợp | Không mặc định cho phép | Theo cơ chế an toàn | Chờ xác minh trước khi xử lý nhạy cảm |

Nhãn không tự chứng minh việc xử lý là hợp pháp; cần thêm xác nhận **mục đích, điều kiện xử lý, quyền, người nhận và phạm vi dữ liệu**. Bảng minh họa không tạo quyền chia sẻ mặc định cho bất kỳ dữ liệu nào.

### 8.1. Pseudocode kiểm soát tải xuống

```text
authorizeDocumentShare(actor, assetId, purposeId, recipient):
    asset = catalog.getVerifiedAsset(assetId)
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or asset.labelState in ["UNKNOWN", "UNSCANNED"]:
        deny("Document is not classified or cannot be scanned safely")

    if purpose is missing:
        deny("Processing purpose is not approved")

    if not accessPolicy.allows(actor, asset, purpose):
        deny("No authorization for this purpose")

    if not recipientPolicy.allows(asset.effectiveLabel, purpose, recipient):
        deny("Recipient is not approved for this data")

    if not processingConditions.satisfied(asset, purpose, recipient):
        deny("Required processing conditions are absent")

    if asset.requiresRedactionFor(recipient):
        result = createRedactedDerivedCopy(asset, purpose)
        if not verifyRedaction(result):
            deny("Redaction cannot be verified")
        output = result
    else:
        output = asset

    if not receiverCanEnforceControls(recipient, output.effectiveLabel):
        deny("Recipient cannot enforce handling requirements")

    registerLineageAndRetention(output, asset, purpose, recipient)
    auditMetadataOnly(actor.id, asset.id, purpose.id, recipient.id)
    deliverUnderApprovedControls(output, recipient)
```

Đây là pseudocode để minh họa luồng bảo vệ, không phải thành phần có thể triển khai ngay. Trong production còn cần kiểm soát quyền theo từng bản ghi, khả năng đổi file sau khi phê duyệt (*time-of-check/time-of-use*), tính nhất quán phiên bản, bảo vệ file tạm và lỗi khi chia sẻ đã gửi một phần.

**Nguyên tắc:** `classification` và `purpose_id` phải đến từ metadata đáng tin; client không được tự hạ `CONFIDENTIAL` thành `PUBLIC` hoặc gắn purpose giả để vượt policy.

## 9. OCR, transcript và những định dạng khó

### 9.1. Tài liệu scan và ảnh

Nội dung chữ trong ảnh có thể không xuất hiện khi tìm text thông thường. OCR giúp trích xuất tín hiệu nhưng có lỗi vì độ phân giải thấp, xoay trang, ngôn ngữ, chữ viết tay hoặc bố cục phức tạp.

Nếu OCR không nhận ra số định danh, điều đó không chứng minh trang scan không chứa số định danh. Với tài liệu rủi ro cao, cần kết hợp rà soát ảnh gốc, chất lượng OCR, vùng được phát hiện và quy tắc xử lý tài liệu không đọc được.

### 9.2. Audio và video

Bản ghi cuộc gọi có thể chứa thông tin liên hệ ở lời nói, còn khung hình video hiển thị màn hình có thể chứa token hoặc hồ sơ nhạy cảm. Transcript và phụ đề **không bao phủ toàn bộ** nội dung hình ảnh; ngược lại, quét khung hình không đọc được thông tin trong âm thanh.

Có thể cần:

- Tách/nhận diện đoạn tiếng nói.
- Nhận diện chữ hiển thị trên khung hình phù hợp.
- Liên kết nhãn với **mốc thời gian**.
- Đánh giá metadata về nguồn, người tham gia và mục đích.
- Hạn chế bản export hoặc bản cắt chứa đoạn nhạy cảm.

Không nên thu thêm dữ liệu giọng nói hoặc đặc tính sinh trắc học chỉ để gắn nhãn nếu không có mục đích và điều kiện được phê duyệt.

### 9.3. Bản lưu nhiều phiên bản, nội dung ẩn và tệp nén

Tài liệu gốc có thể có revision, comments, embedded object và phiên bản trước đó. Một bản “đã sửa” không làm nội dung cũ biến mất khỏi version history hoặc bản sao khác. File nén có thể chứa nhiều file con và nội dung được bảo vệ bằng mật khẩu.

Pipeline cần trạng thái rõ:

- `SCANNED` — đã kiểm tra thành công phạm vi công bố.
- `PARTIALLY_SCANNED` — chỉ quét được một số thành phần/lớp.
- `UNSCANNED` — không thể kiểm tra do mã hóa, lỗi định dạng hoặc giới hạn tài nguyên.
- `REVIEW_REQUIRED` — cần xử lý thủ công hoặc quy trình riêng.

Không tự bỏ qua file vì quét thất bại. Đặc biệt, không giải nén vô hạn hoặc thực thi macro/embedded script trong hệ thống gắn nhãn.

## 10. AI, RAG, search index và embedding

Các hệ thống tìm kiếm ngữ nghĩa và AI thường biến tài liệu thành nhiều **derived assets**: text OCR, chunks, embeddings, index entries, cache, prompt context và câu trả lời. Đây là nơi nhãn dễ mất nếu pipeline chỉ gắn nhãn ở file đầu vào.

Một luồng minh họa:

```mermaid
flowchart LR
    A["Tài liệu nguồn có label"] --> B["Extractor/OCR"]
    B --> C["Chunks có source_id + label"]
    C --> D["Embedding/vector index"]
    C --> E["Keyword search index"]
    D --> F["Retrieval theo quyền và mục đích"]
    E --> F
    F --> G["Tập ngữ cảnh tối thiểu"]
    G --> H["Mô hình / ứng dụng trả lời"]
    H --> I["Output có kiểm soát"]
    A -. "Retention/xóa" .-> J["Deletion lineage"]
    C -. "Theo dõi dẫn xuất" .-> J
    D -. "Xóa vector/index" .-> J
    E -. "Xóa index entry" .-> J
```

Những vấn đề phải xem xét:

1. **Trước ingest:** dữ liệu có được phép đưa vào hệ thống AI hoặc nhà cung cấp đó không? Đã xét mục đích, bên nhận, phạm vi, khả năng lưu giữ và điều kiện xử lý chưa?
2. **Chunking:** metadata nhãn, source ID và quyền phải gắn với từng chunk hoặc được giải quyết bằng truy vấn truy xuất nguồn đáng tin. Một chunk không được mặc định công khai vì văn bản đã tách khỏi file.
3. **Embeddings:** vector là dữ liệu dẫn xuất; không khẳng định vô danh hoặc không thể suy luận nếu chưa có đánh giá. Index cần phân quyền và retention.
4. **Retrieval:** lọc quyền **trước khi** đưa nội dung vào ngữ cảnh trả lời; không chỉ dựa vào prompt “đừng tiết lộ”.
5. **Output:** câu trả lời/tóm tắt có thể lặp lại dữ liệu nhạy cảm từ nguồn. Cần giới hạn trường, che nội dung, kiểm tra người nhận và lưu vết ở mức phù hợp.
6. **Xóa và cập nhật:** khi một tài liệu hết hạn, bị thu hồi quyền hoặc cần xóa, phải xử lý chunks, vectors, cached context, index và các đầu ra được lưu theo policy.

**Prompt injection** là một rủi ro khác: nội dung tài liệu không đáng tin có thể chứa chỉ dẫn cố thao túng ứng dụng. Labeling giúp kiểm soát dữ liệu nhưng **không thay thế** việc phân biệt dữ liệu nguồn với lệnh điều khiển của hệ thống.

### 10.1. Nhãn của kết quả sinh ra

Một bản tóm tắt do AI tạo không mặc định được hạ xuống `INTERNAL`. Cần đánh giá đầu ra thực tế: nếu chứa một phần dữ liệu cá nhân hoặc tiết lộ bí mật kinh doanh, nó có thể vẫn cần nhãn cao. Nếu bản tóm tắt chỉ mang nội dung tổng hợp đã được kiểm chứng, có thể phân loại lại theo quy trình.

Không dùng chỉ một phép kiểm tra “đầu ra không chứa email” để kết luận an toàn; dữ liệu vẫn có thể tiết lộ cá nhân qua kết hợp thuộc tính hoặc suy luận.

## 11. Masking, redaction và tạo bản phái sinh an toàn

Một luồng hỗ trợ khách hàng có thể cần chia sẻ “bản tóm tắt lỗi” với đội kỹ thuật mà không chuyển ảnh chứa email, số điện thoại hoặc giấy tờ.

So sánh:

| Kỹ thuật | Tác dụng | Giới hạn quan trọng |
|---|---|---|
| **Masking khi hiển thị** | Ẩn một phần giá trị trong UI | Bản gốc vẫn tồn tại; export/API khác có thể trả nguyên |
| **Redaction có kiểm chứng** | Loại bỏ nội dung nhạy cảm khỏi bản được phát hành | Phải kiểm tra text layer, metadata, ảnh, thumbnail, history |
| **Pseudonymization/tokenization** | Thay định danh bằng giá trị có thể liên kết theo chính sách | Nếu có khóa/ánh xạ hoặc có thể nối nguồn, vẫn cần bảo vệ |
| **Aggregation** | Tạo số liệu chung theo nhóm | Nhóm nhỏ và tổ hợp chiều có thể lộ thông tin |
| **Anonymization** | Nhằm loại khả năng nhận diện theo bối cảnh và tiêu chí phù hợp | Đòi hỏi đánh giá rủi ro, không tự suy ra từ việc bỏ tên |

Quy trình tạo bản chia sẻ có thể gồm:

1. Xác định **mục đích chia sẻ** và trường cần giữ.
2. Tạo bản dẫn xuất trong môi trường tin cậy.
3. Loại bỏ dữ liệu không cần khỏi **nội dung và metadata**.
4. Kiểm tra bằng cả chế độ hiển thị lẫn trích xuất ở các lớp tương ứng.
5. Rà soát nhãn mới và rủi ro suy luận.
6. Gắn lineage, owner, người nhận và retention cho bản phái sinh.
7. Giữ bảo vệ bản gốc; không dùng việc tạo bản redacted làm lý do bỏ kiểm soát nguồn.

**Không bao giờ chỉ vẽ một lớp che đè lên PDF rồi xem đó là xóa an toàn.** Cần kiểm chứng tệp đầu ra thực sự không còn dữ liệu cần loại.

## 12. Retention và xóa theo mục đích, không theo định dạng

Một tệp PDF, email và bản ghi âm có thể cùng chứa thông tin liên hệ nhưng được giữ cho các mục đích khác nhau. **Định dạng file không tự quyết định thời hạn lưu.**

Ví dụ một quy trình hỗ trợ có thể có:

| Asset | Mục đích | Điều kiện vòng đời cần xác định |
|---|---|---|
| Ticket và tài liệu nguồn | Xử lý yêu cầu hỗ trợ | Mốc đóng ticket, nghĩa vụ giữ và thời hạn được duyệt |
| Bản tóm tắt đã giảm dữ liệu | Chuyển thông tin kỹ thuật cần thiết | Kết thúc điều tra lỗi, giới hạn chia sẻ và retention riêng |
| OCR text / transcript | Hỗ trợ tìm kiếm xử lý ticket | Có thể xóa sớm hơn nếu không còn cần sau trích xuất |
| Search index / embedding | Truy xuất nội dung được phép | Đồng bộ cập nhật/xóa khi dữ liệu nguồn hoặc quyền thay đổi |
| Log xử lý file | Quan sát pipeline | Không ghi nội dung nhạy cảm, dùng thời hạn vận hành riêng |
| Bản backup và version history | Phục hồi hệ thống hoặc duy trì hồ sơ | Chu kỳ, quyền, ngoại lệ và xử lý khi restore |
| File export cho bên nhận | Chia sẻ theo mục đích cụ thể | Người nhận, điều kiện lưu và chứng cứ xóa nếu cần |

Một yêu cầu xóa hợp lệ có thể đòi hỏi truy tìm tài liệu gốc, bản OCR, các phiên bản, thumbnail, index, vectors và bản sao. Nếu hệ thống chỉ có đường dẫn file hiện tại mà không có lineage, việc tìm đủ bản dẫn xuất sẽ rất khó.

### 12.1. Phân biệt xóa, giữ vì nghĩa vụ và khôi phục

Nếu có nghĩa vụ giữ hồ sơ hoặc legal hold hợp lệ, cần xác định rõ **phạm vi, người có thẩm quyền, thời hạn rà soát và giới hạn sử dụng**; không giữ mọi dữ liệu phi cấu trúc vô thời hạn chỉ vì có thể phát sinh tranh chấp.

Backup bất biến có thể có chu kỳ vòng quay riêng. Cần bảo vệ backup, giới hạn quyền và thiết kế cơ chế **áp dụng lại lệnh xóa hoặc quyền** khi phục hồi. Không tuyên bố “đã xóa hoàn toàn” chỉ vì tài liệu đã biến mất khỏi giao diện.

### 12.2. Xóa label không phải xóa nội dung

Nếu ai đó xóa metadata `classification` khỏi object storage, file không vì thế trở thành công khai. Ngược lại, nếu file gốc đã bị xóa nhưng OCR index vẫn chứa nội dung, dữ liệu có thể còn hiện diện. Cần quản lý **cả nhãn lẫn asset và tất cả bản dẫn xuất**.

## 13. Quy tắc vận hành cho nhóm liên quan

| Vai trò | Trách nhiệm trọng tâm |
|---|---|
| **Data/business owner** | Xác định mục đích, mức dữ liệu cần thiết, người nhận và retention |
| **Security owner** | Xác nhận rủi ro phân loại, biện pháp bảo vệ, chia sẻ, DLP và ngoại lệ theo thẩm quyền |
| **Privacy/legal/compliance** | Đánh giá điều kiện xử lý, nghĩa vụ theo bối cảnh, các yêu cầu liên quan |
| **Data steward / catalog owner** | Bảo trì taxonomy, metadata, lineage, trạng thái và nguồn nhãn |
| **Engineering/ML/IT operations** | Triển khai ingestion, scanner, policy enforcement, indexing, retention, xóa và kiểm thử |
| **Document creator / reviewer** | Gắn nhãn khi tạo nội dung, kiểm chứng trường hợp khó và báo thay đổi |
| **Risk owner được ủy quyền** | Quyết định ngoại lệ trong hạn mức được giao và theo dõi khắc phục |

Không nên để một người có quyền chia sẻ tài liệu tự **hạ nhãn rồi phê duyệt chia sẻ ngoài tổ chức** mà không có kiểm soát. Cần quy trình phân quyền, phê duyệt và rà soát xung đột lợi ích phù hợp.

### 13.1. Khi nào cần tái gắn nhãn?

Nên đánh giá lại khi:

- File bị sửa, thêm attachment, nhận phiên bản mới hoặc thay đổi ngữ cảnh.
- Pipeline OCR/transcription/model được nâng cấp, kết quả phát hiện thay đổi.
- Nội dung được dịch, tóm tắt, ghép tài liệu hoặc tạo dataset mới.
- Mục đích hoặc bên nhận dữ liệu thay đổi.
- Một trường trước đó không nhạy cảm nay được kết hợp với nguồn khác để nhận diện.
- Có sự cố lộ thông tin hoặc phát hiện nhãn sai.
- Chính sách phân loại, retention hay quy định áp dụng thay đổi.

Quy trình rà soát cần có lịch sử **ai thay đổi, từ nhãn nào sang nhãn nào, lý do, bằng chứng, thời điểm và phiên bản nội dung**.

## 14. Kiểm thử end-to-end cho unstructured labeling

Một vài test đơn vị cho regex nhận dạng email không chứng minh cả hệ thống an toàn. Cần kiểm thử toàn bộ con đường **ingest → phân loại → lưu → tìm kiếm → chia sẻ → xóa**.

| Kiểm thử | Dữ liệu thử | Kết quả mong đợi |
|---|---|---|
| **PDF text layer** | PDF giả lập có email trong lớp text | Scanner phát hiện, gắn nhãn và chặn chia sẻ trái policy |
| **PDF scan/OCR** | Ảnh quét chứa thông tin liên hệ giả | Có phát hiện hoặc đánh dấu cần review khi OCR không chắc chắn |
| **Ảnh + EXIF** | Ảnh test có metadata vị trí | Metadata được đánh giá, giảm dữ liệu khi chia sẻ |
| **Email attachment** | Email body thường nhưng file đính kèm nhạy cảm | Không chỉ phân loại dựa vào subject; attachment được kiểm tra |
| **Comment/revision** | Tài liệu có nội dung nhạy cảm trong comment hoặc phiên bản | Không bỏ sót và không vô tình lộ qua bản xuất |
| **Archive có tệp con** | ZIP an toàn chứa PDF và ảnh giả lập | Kiểm tra tệp con trong giới hạn; không tự bỏ qua vì lồng thư mục |
| **File không quét được** | Tệp mã hóa hoặc lỗi định dạng | Trạng thái `UNSCANNED` và hạn chế chia sẻ, không hạ nhãn |
| **False positive** | Chuỗi số giống định danh nhưng là mã sản phẩm | Có cơ chế review/sửa, tránh khóa vĩnh viễn sai |
| **False negative** | Định dạng thông tin nhạy cảm lạ | Bộ test nhận ra giới hạn và kích hoạt review phù hợp |
| **Redaction PDF** | PDF có lớp text nhạy cảm giả | Sau redaction, trích xuất không còn giá trị đã loại |
| **ACL/DLP** | Tài khoản không có quyền yêu cầu file `CONFIDENTIAL` | Bị chặn tại API/share/export, có audit |
| **Hạ cấp nhãn** | Người dùng thường tự đổi `SECRET` sang `PUBLIC` | Bị từ chối hoặc yêu cầu phê duyệt |
| **Tạo bản sao** | Copy/convert PDF sang ảnh và OCR text | Nhãn và provenance được giữ hoặc tái đánh giá an toàn |
| **RAG retrieval** | Chunk giả chứa định danh nhạy cảm | Người không có quyền không truy xuất được chunk hoặc thấy trong câu trả lời |
| **Embedding/index deletion** | Xóa tài liệu test | Chunks, index, vector và cache thuộc phạm vi được xử lý |
| **Backup restore** | Phục hồi snapshot có file đã hết hạn | Áp dụng lại quyết định xóa/quyền trước khi mở truy cập |
| **Log pipeline** | Scanner gặp file lỗi chứa chuỗi thử nhạy cảm | Log/error/DLQ không ghi nguyên nội dung |
| **Schema/model drift** | Nâng phiên bản extractor hoặc classifier | Có đánh giá tác động và regression test trước thay đổi có rủi ro |
| **Chia sẻ vendor** | Xuất tài liệu sang bên nhận chưa duyệt | Bị chặn vì thiếu purpose/recipient approval |
| **Retention** | File và bản dẫn xuất tới hạn | Xử lý đúng và có evidence, retry nếu thất bại |

Dùng **dữ liệu giả lập có thể nhận dạng rõ là test**. Tránh tạo mới nội dung nhạy cảm thật chỉ để đo độ chính xác của công cụ. Các bài thử rủi ro cao cần được thực hiện trong môi trường kiểm soát.

### 14.1. Chỉ số đo lường

Nên theo dõi không chỉ số lượng tài liệu được gắn nhãn, mà cả **mức bao phủ và hiệu quả bảo vệ**:

- Tỷ lệ tài sản phi cấu trúc có owner, mục đích, nhãn và retention.
- Tỷ lệ file đã quét đầy đủ, quét một phần và chưa quét.
- Precision/recall trên bộ mẫu kiểm định theo loại định dạng và nhóm nhạy cảm.
- Thời gian hoàn tất manual review, số quyết định quá hạn.
- Số nhãn bị thay đổi hoặc hạ cấp không có phê duyệt.
- Số luồng xuất/chia sẻ bị DLP chặn đúng và số sự cố lọt qua.
- Tỷ lệ derived asset/chunk/index giữ provenance, label và policy hợp lệ.
- Số bản OCR, transcript, export hoặc cache không có retention.
- Tỷ lệ yêu cầu xóa xử lý được cả tài liệu, bản dẫn xuất và các bản sao liên quan.
- Số sự cố xuất phát từ scanner log, OCR service, công cụ AI hoặc data test.

Số liệu “100% file được gắn nhãn” không đủ nếu nhãn không cập nhật khi nội dung thay đổi, nếu PDF scan không được đọc hoặc nếu người không có quyền vẫn truy xuất được nội dung từ index.

## 15. Những sai lầm thường gặp

1. **Xem dữ liệu phi cấu trúc là không thể phân loại.** Vẫn có thể kết hợp metadata, phát hiện nội dung và review.
2. **Đánh đồng từ khóa với dữ liệu nhạy cảm.** Từ khóa là tín hiệu, không thay thế ngữ cảnh và tác động.
3. **Chỉ gắn nhãn cấp file rồi bỏ qua đoạn/vùng nguy cơ cao.** Bản chia sẻ có thể vẫn chứa phụ lục hoặc ảnh nhạy cảm.
4. **Chỉ xem phần hiển thị.** Comments, text layer, EXIF, transcript, revision và attachment có thể bị bỏ sót.
5. **Tin OCR/ML tuyệt đối.** Kết quả âm tính trong file mờ hoặc khó đọc không đồng nghĩa an toàn.
6. **Mặc định `UNSCANNED` là `PUBLIC`.** Dẫn tới mở quyền cho dữ liệu chưa biết nội dung.
7. **Cho người dùng tự hạ nhãn để gửi file.** Không kiểm tra thẩm quyền và bằng chứng.
8. **Gắn nhãn nhưng không có enforcement.** Object storage, email, chatbot và cổng export vẫn chia sẻ được tự do.
9. **Chỉ che hình ảnh PDF mà không xóa lớp text.** Dữ liệu vẫn có thể được copy hoặc trích xuất.
10. **Quên nhãn khi convert, OCR, dịch hoặc tóm tắt.** Derived asset trở thành cửa sau chia sẻ.
11. **Xem embeddings là vô danh theo mặc định.** Chúng vẫn cần đánh giá khả năng suy luận và giới hạn sử dụng.
12. **Dùng nội dung nhạy cảm để huấn luyện/phân tích ngoài mục đích.** Đã có file không có nghĩa được xử lý theo mục đích mới.
13. **Giữ bản export và OCR vô thời hạn.** Retention cần theo mục đích, bản sao và nghĩa vụ.
14. **Chỉ xóa file nguồn.** Search index, vectors, thumbnails, bản sao và backup có thể còn dữ liệu.
15. **Dùng ticket/log làm kho chứng cứ nhạy cảm.** Metadata và bằng chứng nên hạn chế nội dung và quyền truy cập.
16. **Không đo false negative.** Hệ thống có ít cảnh báo nhưng có thể đang bỏ sót dữ liệu nguy cơ cao.

## 16. Bài tập áp dụng: gắn nhãn hồ sơ hỗ trợ nhiều định dạng

**Bối cảnh:** Một hệ thống hỗ trợ khách hàng nhận email, PDF scan, ảnh chụp màn hình, bản ghi cuộc gọi và tệp ZIP. Một phần tài liệu được lưu trong object storage, phần còn lại được index để tìm kiếm. Đội hỗ trợ sử dụng chatbot nội bộ để tóm tắt ticket, còn đội vận hành cần các chỉ số tổng hợp về số lỗi. Một nhà cung cấp bên ngoài đề nghị nhận bộ dữ liệu mẫu để giúp phân tích vấn đề kỹ thuật.

Các tài liệu thử nghiệm:

- PDF A có mô tả lỗi và một trang scan chứa email cùng số điện thoại giả lập.
- Ảnh B có screenshot màn hình tài khoản và metadata vị trí.
- Audio C có lời nói nhắc tới mã đơn và thông tin liên hệ.
- ZIP D chứa báo cáo lỗi, file cấu hình với chuỗi token giả và một tài liệu bảo vệ bằng mật khẩu.
- Một bản tóm tắt do chatbot sinh ra có trích lại số liên hệ.
- Search index chứa các chunk nguồn từ PDF và transcript.

**Yêu cầu thực hành:**

1. Vẽ data map từ kênh thu thập đến storage, OCR/transcription, labeling service, search index, chatbot, export, backup và những bên nhận có thể tiếp cận.
2. Thiết kế taxonomy với tối thiểu bốn chiều: classification level, data category, processing purpose và handling restriction.
3. Đề xuất nhãn cấp tài sản và nhãn cấp đoạn/vùng cho mỗi tài liệu; chỉ ra trường hợp nào cần manual review vì kết quả scanner có thể thiếu.
4. Lập bản metadata YAML cho PDF A gồm source ID, owner, nhãn, detected regions, phiên bản, allowed purposes, sharing, retention và lineage.
5. Mô tả cách tạo bản báo cáo kỹ thuật không chứa thông tin liên hệ, đồng thời kiểm chứng redaction trên cả ảnh và text layer.
6. Thiết kế kiểm soát khi chatbot truy xuất chunk: phân quyền trước retrieval, hạn chế nội dung đưa vào prompt và ngăn câu trả lời tiết lộ số liên hệ.
7. Đề xuất cách xử lý file ZIP có tài liệu không đọc được và token giả, phân biệt việc cách ly với giả định an toàn.
8. Thiết kế quy trình chia sẻ dữ liệu cho vendor: đánh giá mục đích, người nhận, trường tối thiểu, nghĩa vụ và nhãn của bản phái sinh.
9. Lập quy tắc retention/xóa cho file gốc, transcript, OCR, vector index, bản export và backup; giải thích cách áp dụng lại quyết định xóa khi restore.
10. Đề xuất ít nhất tám test để phát hiện nhãn thất lạc, hạ cấp trái phép, lỗi OCR, redaction không triệt để, truy xuất sai quyền và bản sao quá hạn.

**Gợi ý hướng giải:** PDF scan phải có bước OCR hoặc review ảnh và không được coi là sạch khi OCR thất bại. Ảnh có thể chứa thông tin nhạy cảm trong pixel lẫn metadata. Audio cần xét lời nói và mốc thời gian. ZIP phải quét các tệp con trong giới hạn an toàn; tệp không đọc được cần trạng thái `UNSCANNED`. Token giả trong file cấu hình giúp thử bộ dò nhưng không cần giá trị bí mật thật. Chatbot phải thực thi quyền truy cập trước khi truy xuất và kiểm tra đầu ra; embedding không tự được hạ nhãn. Dữ liệu gửi vendor nên là bản dẫn xuất tối thiểu, có phê duyệt và lineage. Việc xóa phải bao gồm cả index, vector, cache và bản sao trong phạm vi chính sách.

**Ghi nhớ:** *Unstructured data labeling* là quá trình xác định, gắn và duy trì **nhãn có ý nghĩa quản trị** cho tài liệu, email, chat, ảnh, âm thanh, video và những dữ liệu dẫn xuất. Nhãn phải gắn với nội dung, nguồn, phiên bản, mục đích và trách nhiệm; không chỉ là một thẻ trang trí trên file. Gắn nhãn đáng tin kết hợp nhận diện tự động, review theo rủi ro, thực thi quyền/DLP, masking, tối thiểu hóa thu thập, retention, xóa và truy vết bản sao — kể cả OCR, search, AI/RAG, log, backup và dữ liệu test.
