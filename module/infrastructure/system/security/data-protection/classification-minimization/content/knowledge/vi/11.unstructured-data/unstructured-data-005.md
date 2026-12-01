# PDF và office file: phân loại, tối thiểu hóa và bảo vệ dữ liệu trong tài liệu

**PDF và office file** là các tài liệu như `.pdf`, `.docx`, `.xlsx`, `.pptx` và những định dạng tương tự, chứa thông tin dưới dạng văn bản, bảng, ảnh, biểu đồ, biểu mẫu, ghi chú hoặc đối tượng nhúng. Chúng thường được xếp vào **dữ liệu phi cấu trúc (unstructured data)** trong quản trị dữ liệu, dù bên trong file có thể tồn tại các cấu trúc rất rõ ràng như XML, bảng tính, lớp văn bản PDF và metadata.

Bài thuộc chương **Dữ liệu phi cấu trúc** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Trong phạm vi này, người học không chỉ nhận diện nội dung nhạy cảm trên trang tài liệu mà còn phải **kiểm kê nơi lưu, gắn nhãn phân loại, xác định mục đích và phạm vi chia sẻ, tối thiểu hóa dữ liệu trước khi phát hành, kiểm soát masking/redaction, retention và xóa**, kể cả đối với các bản sao trong log, cache, preview, backup và môi trường kiểm thử.

> **Điểm quan trọng:** Thứ nhìn thấy khi mở file không nhất thiết là tất cả dữ liệu mà file chứa. Che một dòng bằng hình chữ nhật đen, ẩn một worksheet hoặc xóa nội dung trên màn hình chưa chắc đã loại thông tin khỏi file thực tế.

## 1. Tài liệu phi cấu trúc khác gì bản ghi database?

Với bảng dữ liệu có schema, ứng dụng thường biết `customer_id`, `phone` và `address` nằm ở cột nào. Trong tài liệu, cùng một thông tin có thể xuất hiện trong **đoạn văn, ảnh chụp, bảng, chú thích, footnote, comment, thuộc tính file hoặc bản nhúng**. Một tệp hợp đồng có thể chứa nhiều người ký, số tài khoản, con dấu, phiên bản cũ và phụ lục.

| Đặc điểm | Dữ liệu theo schema | PDF/Office file |
| --- | --- | --- |
| Ranh giới trường dữ liệu | Thường do schema định nghĩa rõ. | Có thể nằm ở nhiều đoạn, trang, đối tượng hoặc file nhúng. |
| Tìm thông tin nhạy cảm | Kiểm tra theo cột, schema, quy tắc giá trị. | Kết hợp phân tích văn bản, metadata, ảnh/OCR, cấu trúc file và review. |
| Giảm dữ liệu trước chia sẻ | Projection, lọc cột/hàng, tổng hợp. | Tạo bản xuất chỉ chứa nội dung cần, redaction thật, xóa metadata và đối tượng thừa. |
| Bản sao | Replica, ETL, event, export. | Bản gốc, bản sửa, preview, thumbnail, bản OCR, bản PDF xuất, bản đính kèm, file tải xuống. |
| Xóa và hết hạn | Theo key/record và hệ thống liên quan. | Theo file, phiên bản, đường dẫn, bản dẫn xuất, nơi người nhận lưu và backup. |

**Không phải “phi cấu trúc” nghĩa là không thể phân loại bằng máy.** Hệ thống vẫn có thể trích xuất văn bản, quét nhãn DLP, đọc cấu trúc Office và gắn metadata. Tuy nhiên, khả năng nhận diện tự động thường không hoàn chỉnh, nhất là với ảnh quét, file mã hóa, bố cục phức tạp và dữ liệu suy luận từ nhiều phần.

## 2. Các nơi thông tin có thể bị bỏ sót trong PDF

PDF có thể chứa **nhiều lớp thông tin** ngoài bề mặt trang in:

| Vị trí/thành phần | Có thể chứa gì? | Rủi ro khi chia sẻ |
| --- | --- | --- |
| **Text layer** | Văn bản có thể chọn, tìm kiếm và trích xuất. | Nội dung bị “che” bằng hình vẫn có thể copy hoặc search. |
| **Ảnh raster** | Ảnh chụp chứng từ, chữ ký, địa chỉ, mã QR. | Quét text layer không thấy chữ trong ảnh nếu không xử lý OCR. |
| **Annotations/comments** | Ghi chú review, tên người duyệt, trao đổi nội bộ. | Gửi bản nháp có bình luận mà người nhận không cần. |
| **Form fields** | Giá trị trường biểu mẫu, thông tin cá nhân, dữ liệu chưa được làm phẳng. | Nội dung có thể còn ở các field dù giao diện hiển thị khác. |
| **Metadata / XMP** | Tác giả, ứng dụng tạo, ngày chỉnh sửa, tên dự án. | Lộ danh tính, nội dung nội bộ hoặc lịch sử tạo file. |
| **Embedded files** | Bảng tính, ảnh, XML, phụ lục hoặc file nguồn nhúng. | Bản PDF “công khai” thực tế chứa tài liệu nhạy cảm khác. |
| **Layers/optional content** | Nội dung có thể bật/tắt theo lớp hoặc cấu hình xem. | Thông tin ít hiển thị vẫn có thể được truy xuất. |
| **Incremental revisions** | Các cập nhật được thêm vào PDF theo cơ chế của định dạng. | Một số dữ liệu cũ có thể còn trong phiên bản file nếu không được loại bỏ đúng cách. |
| **Chữ ký số/cấu trúc tài liệu** | Thông tin xác minh, chứng thư, tên người ký và phạm vi đã ký. | Biến đổi file có thể phá giá trị xác minh chữ ký; dữ liệu định danh có thể được công khai ngoài ý muốn. |

### Scan PDF không tự động an toàn

Một PDF gồm ảnh chụp thường **không có text layer tìm kiếm được**, nhưng vẫn chứa hình ảnh đầy đủ của số tài khoản, số định danh, hồ sơ bệnh án hoặc chữ ký. Nếu chạy OCR, một **bản text dẫn xuất** có thể xuất hiện ở bộ nhớ, database tìm kiếm, công cụ phân loại hoặc cache.

Ngược lại, PDF có text layer sau OCR có thể chứa văn bản ẩn phía sau ảnh quét. Quá trình công bố cần kiểm tra **cả hình hiển thị và lớp văn bản**, không chỉ một trong hai.

### Vì sao vẽ ô đen không phải redaction?

Nếu đặt một hình chữ nhật màu đen **đè lên** số tài khoản trong PDF, văn bản gốc có thể vẫn tồn tại bên dưới. Công cụ chọn chữ, copy, trích xuất text hoặc thao tác khác có thể lấy lại giá trị. **Redaction thực** phải loại bỏ nội dung bị che khỏi dữ liệu của file đầu ra bằng công cụ/chế độ phù hợp, không chỉ thay đổi cách hiển thị.

Sau redaction cần kiểm tra lại **text layer, vùng ảnh, annotations, attachments, metadata và khả năng khôi phục phiên bản cũ**. Không tuyên bố “đã xóa chắc chắn” chỉ từ việc bản xem trước trông sạch.

## 3. Dữ liệu ẩn và dư thừa trong Microsoft Office

Các file `.docx`, `.xlsx` và `.pptx` thuộc họ định dạng tài liệu có thể chứa nhiều phần và metadata. Việc xóa nội dung ở một trang hoặc một sheet chưa chắc đã xử lý các cấu trúc khác.

| Loại tài liệu | Nơi thường bị bỏ sót | Ví dụ rủi ro |
| --- | --- | --- |
| **Word / DOCX** | Track Changes, comments, header/footer, footnote/endnote, hidden text, document properties, custom XML, embedded objects. | Hợp đồng gửi khách có cả đoạn đàm phán đã bị sửa hoặc nhận xét của pháp chế. |
| **Excel / XLSX** | Hidden/very hidden sheets, hidden rows/columns, named ranges, formulas, cached values, pivot cache, data connections, external links, notes/comments. | File báo cáo chỉ thấy tổng doanh thu nhưng sheet ẩn chứa lương theo người. |
| **PowerPoint / PPTX** | Speaker notes, hidden slides, comments, alt text, file nhúng, đồ thị liên kết dữ liệu, metadata. | Bản trình chiếu công khai kèm speaker notes nói về kế hoạch chưa công bố. |
| **PDF** | Text layer, comment, form fields, annotations, embedded files, metadata, revisions. | Báo cáo đã che số tài khoản bằng hình nhưng vẫn copy được text. |
| **File có macro** (`.docm`, `.xlsm`, `.pptm`) | Mã macro và hành vi tự động tùy định dạng/cấu hình. | Tài liệu không đáng tin có thể là nguy cơ an toàn môi trường mở file. |
| **Định dạng cũ/khác** | Cấu trúc nhúng và tính năng thay đổi theo định dạng/công cụ. | Bộ phân tích hiện hành không đọc đủ hoặc bỏ qua nội dung. |

**Ghi chú:** “Hidden” trong Excel hoặc PowerPoint là một trạng thái hiển thị, **không phải cơ chế bảo mật**. Người có file và công cụ thích hợp thường có thể khám phá thông tin bên trong.

### Những nơi nằm ngoài phần người soạn đang nhìn thấy

- **Metadata:** tên tác giả, công ty, đường dẫn, tên mẫu, thời gian tạo/chỉnh sửa.
- **Lịch sử chỉnh sửa trong file:** các thay đổi chưa được chấp nhận/từ chối hoặc comment chưa xử lý.
- **Đối tượng nhúng:** bảng tính trong slide, tài liệu trong Word, dữ liệu biểu đồ, tệp phụ.
- **Đường liên kết ngoài:** có thể lộ đường dẫn nội bộ, tên máy hoặc cấu hình kết nối; một số liên kết còn tạo truy vấn khi mở.
- **Văn bản thay thế và phụ đề:** cần cho tiếp cận nội dung nhưng có thể chứa dữ liệu không dự kiến công bố.
- **Công thức và bộ nhớ đệm tính toán:** file chỉ hiển thị giá trị làm tròn nhưng công thức/nguồn dữ liệu vẫn có thể tiết lộ chi tiết.
- **Thumbnail/preview:** có thể phản ánh trang hoặc slide cũ, tạo một bản dẫn xuất phải được kiểm tra theo cách file được tạo.

Không phải tất cả cấu trúc này luôn tồn tại ở mọi file. Bài toán kiểm kê là **xác định cấu trúc nào thực sự có mặt và có khả năng chứa dữ liệu cần bảo vệ**.

## 4. Gắn data category và classification level cho tài liệu

Một tài liệu có thể đồng thời chứa **personal data**, **financial data**, **dữ liệu hợp đồng**, **bí mật kinh doanh**, **dữ liệu xác thực** và **nội dung đã được công bố**. Nhãn phân loại của file đầu ra phải dựa trên **nội dung thực tế và tác động nếu lộ, bị sửa hoặc không sẵn sàng**, không chỉ dựa vào đuôi file hay tên thư mục.

Ví dụ chính sách phân loại **minh họa**:

| Tài liệu | Data categories | Nhãn ví dụ | Lập luận |
| --- | --- | --- | --- |
| Tờ rơi sản phẩm đã xuất bản | Commercial/Public content | Public cho bản đã duyệt. | Nội dung được phép đọc công khai; bản nháp và dữ liệu nguồn vẫn có thể khác nhãn. |
| Hợp đồng khách hàng đã ký | Personal + contractual + financial (nếu có) | Confidential. | Có tên, địa chỉ, điều khoản giao dịch và chữ ký. |
| Bảng lương có tài khoản nhận | Financial + personal + HR | Restricted hoặc nhãn cao tương ứng. | Lộ thông tin tài chính và quyền riêng tư của nhân viên. |
| Báo cáo tổng doanh thu nội bộ | Financial + business | Internal hoặc Confidential tùy bối cảnh. | Có thể tiết lộ số liệu kinh doanh chưa công bố. |
| Báo cáo thống kê đã công khai | Aggregate data | Public **sau review**. | Cần kiểm tra nhóm nhỏ, metadata và quyền công bố. |
| File scan giấy tờ xác minh | Identity + personal, có thể rất nhạy cảm | Nhãn cao theo chính sách. | Chứa dữ liệu nhận dạng và hình ảnh cần kiểm soát nghiêm. |

### Không gắn Public chỉ vì đã chuyển sang PDF

Chuyển một bảng lương từ `.xlsx` sang `.pdf` không làm giảm độ nhạy cảm. Tương tự, việc bỏ tên khỏi một PDF vẫn có thể không đủ nếu mã hồ sơ, số tiền, địa chỉ, ngày tháng và ngữ cảnh cho phép suy ra người liên quan.

Nếu file chứa nhiều phần với độ nhạy cảm khác nhau, có hai hướng:

1. **Giữ file gốc trong phạm vi hạn chế** phù hợp với nội dung nhạy cảm nhất theo chính sách.
2. **Tạo bản dẫn xuất đã được kiểm soát** chỉ có phần cần chia sẻ, đánh giá lại mức nhạy cảm sau khi trích xuất/redact và phê duyệt.

Đánh giá nhãn file phải xét cả **nội dung ẩn và các đối tượng nhúng**, không chỉ trang đầu tiên.

## 5. Data inventory nên ghi gì cho một PDF/Office file?

Một **document register** có thể là một phần của data inventory. Không cần đưa nội dung gốc vào bảng kiểm kê; cần metadata đủ để tìm file, phân loại và quản lý mục đích.

| Trường metadata | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `asset_id` | ID ổn định của tài liệu/tập tài liệu. | `contract_2026_042` |
| `document_type` | PDF scan, PDF text, DOCX, XLSX, PPTX... | `pdf_scanned` |
| `source` | Người/hệ thống tạo hoặc kênh upload. | Portal ký hợp đồng |
| `business_owner` | Ai quyết định mục đích và quyền chia sẻ? | Contract Operations |
| `technical_owner` | Ai quản lý kho lưu và xử lý? | Document Platform |
| `purpose` | Vì sao có file và phải xử lý? | Thực hiện/tham chiếu hợp đồng |
| `data_categories` | Dữ liệu hiện diện hoặc có khả năng hiện diện. | Personal + Contractual |
| `classification` | Nhãn hiện hành và trạng thái review. | Confidential / approved |
| `embedded_content` | Có ảnh, form, file nhúng, comments, revision? | `attachments_review_required` |
| `locations` | Nơi lưu gốc và bản sao/preview/index/backup. | Object store, search index, backup |
| `recipients` | Vai trò/nơi nhận được phép. | Nhân viên hợp đồng được cấp quyền |
| `retention` | Căn cứ, mốc bắt đầu, thời hạn/hành động hết hạn. | Theo chính sách và nghĩa vụ áp dụng |
| `deletion_process` | Xóa/gỡ ở kho, bản dẫn xuất và sau restore ra sao? | Workflow theo ID tài sản và lineage |
| `version` / `lineage` | Từ bản nào sinh ra, biến đổi gì? | `contract_2026_042_redacted_v1` |
| `evidence_ref` | Dấu vết quét, phê duyệt và xác minh. | ID kết quả scan và review |

Ví dụ YAML quản trị tài liệu (giá trị minh họa):

```yaml
asset_id: contract_2026_042
file_type: application/pdf
document_class: contract
source_system: contract_portal
business_owner: contract_operations
technical_owner: document_platform
data_categories: [personal, contractual, financial]
classification:
  level: CONFIDENTIAL
  review_state: approved
purpose: "Lưu hồ sơ giao dịch và hỗ trợ thực hiện hợp đồng"
locations:
  primary: protected_document_store
  derivatives:
    - searchable_text_index
    - authorized_preview_cache
  backups: managed_backup_policy
allowed_recipients:
  - authorized_contract_staff
retention:
  basis: "Chính sách và nghĩa vụ thực tế áp dụng"
  event_start: "Sự kiện được quy định trong hồ sơ"
  disposition: "Xóa/hạn chế/lưu tiếp có căn cứ"
lineage:
  parent_asset: null
  output_variants:
    - contract_2026_042_redacted_v1
review_triggers:
  - new_recipient
  - new_embedded_attachment
  - new_processing_purpose
  - retention_change
```

**Không lưu số căn cước, thông tin tài khoản, chữ ký hoặc payload tài liệu trong entry inventory** chỉ để có ví dụ. Những giá trị đó nằm trong kho có quyền phù hợp; inventory chỉ cần mô tả và tham chiếu.

## 6. Lập data map cho các bản gốc và dẫn xuất

Một file upload thường không dừng ở object storage. Pipeline có thể tạo **nhiều bản dẫn xuất** phục vụ hiển thị, tìm kiếm, kiểm tra hoặc chia sẻ.

```mermaid
flowchart LR
    U["Người dùng / hệ thống nhập"] --> IN["Cổng upload"]
    IN --> Q["Quarantine / kiểm tra định dạng và an toàn"]
    Q --> ORG[("Kho bản gốc có phân quyền")]
    ORG --> T["Trích xuất text / OCR có kiểm soát"]
    T --> IDX[("Search index / metadata")]
    ORG --> V["Render preview / thumbnail"]
    V --> CACHE[("Preview cache")]
    ORG --> R["Review và tạo bản rút gọn/redact"]
    R --> OUT[("Bản xuất đã phê duyệt")]
    OUT --> EXT["Người nhận / đối tác"]
    ORG --> BK[("Backup theo chính sách")]
    IDX --> E["Xóa/hết hạn theo lineage"]
    CACHE --> E
    OUT --> E
    BK --> E
```

Các đường trong sơ đồ là **những nơi có thể có dữ liệu** tùy kiến trúc. Không mặc nhiên toàn bộ pipeline phải tạo OCR hoặc thumbnail cho mọi file.

Đối với mỗi edge, cần ghi:

- **Nội dung nào:** toàn bộ file, văn bản OCR, trang preview, metadata hay bản đã rút gọn?
- **Ai nhận:** dịch vụ, đội, đối tác hoặc công cụ xử lý nào?
- **Vì sao:** xem trước, phân loại, tìm kiếm, ký, kế toán, chia sẻ hoặc điều tra?
- **Độ nhạy cảm:** có kế thừa nhãn bản gốc không; có thay đổi sau biến đổi không?
- **Bản sao tồn tại bao lâu:** cache, index, log, temporary storage và backup có retention gì?
- **Chấm dứt thế nào:** khi bản gốc bị xóa hoặc quyền thay đổi, bản dẫn xuất có được vô hiệu hóa/xóa theo không?

**Lineage quan trọng hơn tên file.** `hop-dong-final-v3-clean.pdf` không chứng minh file đã được làm sạch. Hệ thống nên dùng ID/version có kiểm soát và lưu bằng chứng chuyển đổi/phê duyệt.

## 7. Quy trình tiếp nhận file an toàn và tối thiểu

PDF/Office từ bên ngoài là **đầu vào không đáng tin cậy**, cả về nội dung và cấu trúc kỹ thuật. Trước khi cho vào kho phục vụ người dùng, thiết kế một pipeline kiểm soát:

### Bước 1 — Giới hạn ngay tại cửa nhận

Xác định loại file thực sự cần cho mục đích, giới hạn kích thước/số trang/số file và quyền upload. Không cho phép mọi định dạng chỉ vì tiện. Kiểm tra phần mở rộng, MIME và dấu hiệu cấu trúc thực tế; **không dựa vào tên file do client gửi**.

Nếu chỉ cần bằng chứng giao dịch, cân nhắc API dữ liệu có schema hoặc mẫu xác nhận thay cho việc buộc người dùng tải **toàn bộ sao kê**.

### Bước 2 — Tạm giữ file chưa đáng tin

Đặt file ở vùng **quarantine** có quyền hạn chế, không công khai qua URL trực tiếp. Kiểm tra cấu trúc, giới hạn tài nguyên khi giải nén/parse, xử lý lỗi và ghi nhận ID upload. Hạn chế chạy macro, active content hoặc mở bằng ứng dụng desktop với quyền rộng.

Kiểm tra phần mềm độc hại có ích nhưng **không bảo đảm file an toàn tuyệt đối**; file mã hóa/password-protected hoặc định dạng không đọc được phải có trạng thái xử lý riêng, không mặc định “quét không thấy gì tức là an toàn”.

### Bước 3 — Trích xuất và nhận diện dữ liệu

Phân tích metadata, text layer, trang, bảng, notes/comments/embedded objects, kết nối ngoài và nội dung ẩn theo định dạng hỗ trợ. Chỉ chạy OCR khi có mục đích rõ, vì nó tạo thêm một bản text có thể chứa thông tin nhạy cảm.

Các công cụ DLP và pattern matching có thể gợi ý email, mã định danh, số tài khoản hoặc thông tin có dấu hiệu tài chính; cần đánh giá **false positive và false negative**, nhất là trong ảnh hoặc văn bản nhiều ngữ cảnh.

### Bước 4 — Quyết định nhãn và quyền

Xác định data category, classification, chủ sở hữu, mục đích, người nhận, thời hạn và biện pháp bảo vệ. Khi chưa xem được nội dung hoặc thiếu thông tin, **không hạ nhãn** chỉ vì scan thất bại. Có thể giữ ở trạng thái chờ review hoặc từ chối nhập tùy chính sách.

### Bước 5 — Tạo bản cần dùng, không phát tán nguyên bản

Nếu consumer chỉ cần hai số liệu trong hóa đơn, trích xuất và kiểm tra **hai trường đó** thay vì cho cả nhóm tải PDF. Nếu cần bản chia sẻ, tạo tài liệu mới đã loại dữ liệu không phục vụ mục đích. Nên dùng **mẫu xuất allowlist** khi khả thi, thay vì cố “che cho hết” trên bản gốc.

### Bước 6 — Xác minh và đưa vào kho được cấp quyền

Kiểm thử nội dung đầu ra (bao gồm metadata, cấu trúc ẩn, text layer, ảnh và file nhúng), phân loại lại nếu phù hợp, phê duyệt đúng phiên bản rồi mới chia sẻ. Ghi lineage và giới hạn bản sao preview/OCR/temp theo chính sách.

```mermaid
flowchart TD
    A["Nhận PDF/Office file"] --> B["Kiểm tra quyền, loại file, kích thước"]
    B --> C{"Có thể xử lý an toàn trong giới hạn?"}
    C -- "Không" --> Z["Từ chối / cách ly / review thủ công"]
    C -- "Có" --> D["Quarantine, scan và trích xuất metadata"]
    D --> E["Phân tích nội dung + dữ liệu ẩn + OCR khi cần"]
    E --> F{"Đủ bằng chứng để phân loại?"}
    F -- "Không" --> Z
    F -- "Có" --> G["Gắn category, classification, owner, purpose"]
    G --> H["Loại bỏ/giảm dữ liệu hoặc tạo bản xuất"]
    H --> I["Kiểm tra độc lập đầu ra và phê duyệt"]
    I --> J["Lưu và chia sẻ đúng phạm vi, theo dõi vòng đời"]
```

## 8. Minimization theo mục đích: một file không nên phục vụ mọi người nhận

Ví dụ một doanh nghiệp nhận **hóa đơn PDF** có tên, địa chỉ, mã số thuế, số tài khoản, thông tin sản phẩm, giá và chữ ký. Các bên cần dữ liệu khác nhau:

| Người nhận/mục đích | Thông tin thật sự có thể cần | Phương án giảm dữ liệu |
| --- | --- | --- |
| Hạch toán giao dịch | Số chứng từ, ngày, khoản tiền, loại thuế và thông tin theo nghĩa vụ áp dụng. | Trích xuất trường cần và lưu chứng từ gốc trong kho có quyền. |
| Nhân viên đối soát | Mã giao dịch, số tiền, tiền tệ, tham chiếu đơn. | Bảng đối soát có schema; không chia sẻ bản PDF đầy đủ. |
| Chăm sóc khách | Mã đơn, trạng thái xử lý, số tiền nếu liên quan yêu cầu. | Giao diện theo quyền, không cung cấp thông tin ngân hàng nếu không cần. |
| Bộ phận phân tích doanh thu | Ngày/kỳ, nhóm hàng, số tiền tổng hợp. | Dataset tổng hợp, đánh giá nhóm nhỏ. |
| Nhà cung cấp dịch vụ lưu trữ | Dữ liệu cần lưu theo hợp đồng xử lý. | Mã hóa, quyền, giới hạn truy cập, khu vực lưu và retention. |
| Đối tác nhận bản trích yếu | Những dòng và trường trong phạm vi hợp đồng. | Xuất bản rút gọn/redact được kiểm tra và phê duyệt. |

**Không giả định** mọi hóa đơn đều có cùng yêu cầu lưu trữ pháp lý hoặc luôn được phép xóa ngay. Phải phân biệt nghĩa vụ giữ bản gốc với việc **không cần nhân bản bản gốc cho tất cả consumer**.

### Ưu tiên thu dữ liệu có schema nếu đã biết mục tiêu

Nếu cần duy nhất `invoice_number`, `date` và `total_amount`, cân nhắc giao diện nhập ba trường hoặc trích xuất với review. Việc giữ file gốc chỉ nên thực hiện khi có mục đích/bằng chứng hợp lệ; không phải cứ tải lên là phải nhân bản file vào data warehouse.

## 9. Masking, redaction, anonymization và chuyển đổi định dạng

Các kỹ thuật này **không thể thay thế tùy ý cho nhau**.

| Kỹ thuật | Ý nghĩa chính | Có xóa dữ liệu gốc khỏi mọi nơi không? |
| --- | --- | --- |
| **Masking hiển thị** | Chỉ hiện một phần giá trị cho người xem. | Không; bản gốc thường vẫn còn trong hệ thống. |
| **Redaction thực** | Loại nội dung được chọn ra khỏi bản tài liệu **đầu ra** bằng cách phù hợp với định dạng. | Chỉ cho bản đã xử lý và đã xác minh; không tự xóa bản nguồn, cache hoặc backup. |
| **Pseudonymization/tokenization** | Thay định danh bằng giá trị tham chiếu; thường còn khả năng liên kết. | Không; thường vẫn là dữ liệu cần bảo vệ theo bối cảnh. |
| **Anonymization** | Biến đổi để không còn nhận diện được cá nhân theo đánh giá áp dụng. | Phải đánh giá nguy cơ tái nhận diện; không mặc nhiên đạt chỉ vì bỏ tên. |
| **Trích xuất có chọn lọc** | Chỉ lấy trường/đoạn cần và tạo bản mới. | Có thể giảm rõ rệt phạm vi chia sẻ; file nguồn vẫn phải quản lý. |
| **Chuyển DOCX/XLSX sang PDF** | Chuyển hình thức trình bày, có thể làm mất một số tính năng biên tập. | Không bảo đảm loại mọi nội dung nhạy cảm, metadata, ghi chú hoặc file nhúng. |

### Một quy trình redaction có thể kiểm chứng

1. Xác định **chính xác loại thông tin phải loại**, phạm vi và đối tượng nhận.
2. Giữ file nguồn ở nơi có quyền, tạo **bản làm việc** hoặc bản xuất mới.
3. Dùng thao tác redaction **thực sự loại nội dung**, không dùng shape/đổi màu/ẩn chữ.
4. Loại comments, thay đổi chưa xử lý, metadata hoặc file nhúng **không còn cần trong bản nhận**.
5. Kiểm tra **bề mặt hiển thị và dữ liệu có thể trích xuất**; với PDF cần lưu ý text layer, ảnh, annotation và các phiên bản nội bộ.
6. Kiểm tra lại độc lập nếu nội dung nhạy cảm cao; ghi kết quả/ID, không lưu bản nhạy cảm trong báo cáo review.
7. Phê duyệt **đúng file/phiên bản** trước khi gửi, xác nhận kênh và thời hạn chia sẻ.

**Không nên khẳng định mọi công cụ “Save as PDF” đều sanitization an toàn**. Cấu hình xuất, phiên bản ứng dụng, các đối tượng được hỗ trợ và nội dung nguồn có thể ảnh hưởng kết quả. Khi có chữ ký số, việc chỉnh sửa/chuyển đổi có thể làm mất hiệu lực kiểm tra chữ ký; cần quyết định nghiệp vụ và phương án lưu bản đã ký riêng.

## 10. Kiểm tra file Office trước khi chia sẻ

### 10.1. Word: loại bản nháp và dấu vết nội bộ

Với hợp đồng `.docx`, review tối thiểu:

- Bản hiển thị và **Track Changes** đã được xử lý theo quy trình chưa?
- Comments, tên reviewer, ghi chú và phần văn bản ẩn có cần ở bản chia sẻ không?
- Header/footer, phụ lục, footnote/endnote, field và custom properties có chứa thông tin chưa được công bố không?
- Có đối tượng nhúng, liên kết ngoài, ảnh hoặc tài liệu gốc khác không?
- Nội dung sau khi xuất PDF có còn lớp văn bản hoặc metadata nhạy cảm không?

Nếu cần đưa cho đối tác **bản ký cuối**, tạo đúng phiên bản được phê duyệt; đừng gửi file chỉnh sửa mở với toàn bộ nhận xét và lịch sử đàm phán vì tiện.

### 10.2. Excel: kiểm tra cả dữ liệu không hiện trên worksheet đang mở

Với bảng tính `.xlsx`:

- Hidden/very hidden sheet, dòng/cột ẩn, named range, notes/comments, data validation và bảng được nhúng.
- Công thức, dữ liệu nguồn của biểu đồ, cache của pivot, external links, query và kết nối dữ liệu.
- Sheet có thông tin cá nhân, tài chính, nhân sự hoặc dữ liệu nguồn chi tiết dù màn hình chỉ hiển thị tổng hợp.
- Quyền sửa công thức hoặc các cell ảnh hưởng tới số liệu phải công bố.
- Những trường nào có thể chuyển thành **báo cáo tổng hợp riêng** thay vì chia sẻ workbook hoạt động.

Nếu người nhận chỉ cần tổng doanh thu theo quý, hãy tạo **bản xuất chỉ gồm kết quả cần thiết**. Hành động `Hide Sheet` hoặc `Protect Sheet` không phải cách xóa dữ liệu khỏi file phân phối.

### 10.3. PowerPoint: notes và đối tượng nhúng

Với slide `.pptx`:

- Speaker notes có chứa kế hoạch nội bộ, dữ liệu khách hàng hoặc bình luận dành riêng cho người thuyết trình?
- Hidden slides và file nhúng có nội dung vượt phạm vi chia sẻ?
- Alt text, comments, metadata, đường dẫn liên kết ngoài và ảnh nguồn có lộ thông tin?
- Bản xuất PDF có bao gồm notes hoặc các phần không mong muốn theo tùy chọn xuất?
- Các số liệu được đưa lên slide có vượt mức cho phép công bố không?

Tạo **bản trình chiếu công bố** từ nội dung đã duyệt; không coi thao tác “ẩn slide” là ngăn người nhận đọc.

## 11. Văn bản OCR và công cụ tìm kiếm tạo thêm phạm vi dữ liệu

OCR, full-text search, semantic search hoặc hệ thống hỗ trợ AI có thể giúp tìm nội dung trong tài liệu; đồng thời có thể **nhân bản dữ liệu nhạy cảm** vào những nơi mà người dùng không trực tiếp nhìn thấy.

Một pipeline có thể tạo:

1. **Bản gốc** PDF hoặc DOCX.
2. **Bản trích xuất text** có cả dữ liệu trong ảnh hoặc form.
3. **Index** gồm token, đoạn trích, metadata, tọa độ trang, quyền truy cập.
4. **Preview** hoặc thumbnail.
5. **Bản chia đoạn** (chunks) hoặc các dạng dữ liệu dẫn xuất dùng cho tìm kiếm.
6. **Log** về lỗi parser, kết quả tìm kiếm hoặc request.
7. **Backup** của các tập trên.

### Phân loại phải đi theo bản dẫn xuất

Nếu OCR trích số tài khoản từ bản scan Confidential, text OCR **không tự thành Public**. Nếu index tìm kiếm chứa toàn bộ văn bản nhưng endpoint chỉ giới hạn quyền ở kho file gốc, có nguy cơ người dùng tìm được đoạn nhạy cảm trong index.

Các kiểm soát cần thiết:

- **Kế thừa/đánh giá lại nhãn** ở bản text, index, chunk và preview theo nội dung thực tế.
- Áp dụng **quyền truy cập nhất quán** giữa file gốc, kết quả tìm kiếm và bản preview.
- Chỉ lập chỉ mục tập trường/đoạn thực sự phục vụ mục đích.
- Giới hạn việc gửi nội dung sang dịch vụ OCR/AI bên thứ ba; xác định nơi nhận, hợp đồng và retention.
- Khi file hết hạn hoặc bị đổi quyền, **gỡ hoặc cập nhật các dẫn xuất tương ứng**, kể cả cache.
- Kiểm tra khả năng rò dữ liệu qua snippet, autocomplete, bản tóm tắt và log.

**Giới hạn kỹ thuật:** OCR có thể đọc sai ký tự, nhầm dòng hoặc bỏ sót phần khó thấy. DLP tự động có thể bỏ qua chữ trong ảnh chất lượng thấp hoặc trong file được mã hóa. Không dùng kết quả “không phát hiện thông tin nhạy cảm” như bằng chứng chắc chắn để công bố dữ liệu.

## 12. Metadata, quyền truy cập, liên kết chia sẻ và phiên bản

### Quyền đọc và quyền chia sẻ là hai hành động khác nhau

Một người có quyền xem file theo nhiệm vụ không nhất thiết có quyền **tải bản gốc, xuất PDF, sao chép link công khai hoặc gửi cho bên thứ ba**. Nên thiết kế phân quyền theo vai trò, tài sản, mục đích và thao tác.

| Thao tác | Cần kiểm soát | Ghi chú |
| --- | --- | --- |
| Xem nội dung | Xác thực, quyền theo tài sản, phạm vi hiển thị. | Preview cũng phải tuân thủ quyền của file. |
| Tải bản gốc | Quyền tải riêng nếu phù hợp, ghi audit. | Tải file tạo bản sao trên thiết bị người nhận. |
| Tạo bản rút gọn | Người được phép chọn trường/phần và công cụ xử lý. | Không tự gắn nhãn thấp hơn khi chưa xác minh. |
| Xuất bản/chia sẻ ngoài | Phê duyệt, kênh, danh sách người nhận, thời hạn. | URL “không đoán được” không thay thế xác thực khi nội dung cần hạn chế. |
| Sửa/ghi đè file | Kiểm soát version, kiểm tra tài liệu đã ký. | Không để sửa thầm lặng tài liệu chứng cứ quan trọng. |
| Gỡ/xóa | Quyền, căn cứ và xử lý toàn bộ dẫn xuất có thể kiểm soát. | Cần tính đến backup, index và các bản đã tải. |

**Liên kết có thời hạn** có thể giúp giới hạn truy cập, nhưng không tự xóa file đã được tải về và không thay cho việc thu hồi quyền khi cần. Token trong URL/log hoặc liên kết gửi nhầm người có thể tạo rủi ro; kênh cung cấp và giám sát phải được bảo vệ.

### Versioning

Một tài liệu có thể có `draft_v1`, `review_v2`, `signed_v3`, `shared_redacted_v3`. Mỗi phiên bản có thể có **nội dung, quyền, nhãn, chữ ký và thời hạn khác nhau**. Một bản đã gỡ khỏi giao diện vẫn có thể tồn tại trong lịch sử phiên bản.

Không nên chỉ ghi `filename: final.pdf`; cần ID, hash/checksum theo mục đích kỹ thuật nếu dùng, phiên bản, owner, thời điểm hiệu lực và nguồn dẫn xuất. Hash giúp đối chiếu file nhưng **không chứng minh nội dung đã được sanitization hoặc được phép chia sẻ**.

## 13. Vòng đời, retention và xóa bản gốc/bản dẫn xuất

Một file chứa dữ liệu cá nhân có thể cần lưu vì hợp đồng, chứng từ hoặc yêu cầu nghiệp vụ; các bản preview, OCR, export hoặc bản tạm lại **không nhất thiết cần lưu cùng thời hạn**.

| Loại bản sao | Mục đích | Câu hỏi vòng đời |
| --- | --- | --- |
| Bản gốc được duyệt lưu | Hồ sơ giao dịch, chứng cứ hoặc nghiệp vụ. | Căn cứ giữ và mốc bắt đầu tính retention là gì? |
| Bản nháp/revision | Cộng tác và review. | Còn cần sau khi hoàn tất bản chính thức không? |
| Text OCR/index | Tìm kiếm nội dung. | Nếu file bị xóa/đổi quyền, index được xóa hoặc lọc ra sao? |
| Preview/thumbnail | Xem nhanh. | TTL và cơ chế invalidate có phù hợp không? |
| File tạm khi convert | Xử lý kỹ thuật. | Có được dọn khi lỗi, timeout hoặc job bị hủy không? |
| File export/chia sẻ | Gửi người nhận đã được phê duyệt. | Link hết hạn, bản xuất còn trên server và bên nhận giữ ra sao? |
| Log/quét DLP | Chẩn đoán và bằng chứng kiểm soát. | Log có lưu tên trường/ID đủ dùng thay vì raw content không? |
| Backup/snapshot | Phục hồi khi có sự cố. | Thời hạn, quyền, cách xử lý dữ liệu đã xóa sau restore? |
| Dev/test fixture | Kiểm thử. | Có thể dùng file tổng hợp/giả và hết hạn ngay sau thử nghiệm không? |

### Xóa phải có lineage

Một yêu cầu xóa/hết hạn nên xác định **asset ID** rồi truy ra:

```text
Original document
  ├── OCR text
  ├── Search index entries
  ├── Preview / thumbnails
  ├── Review copies
  ├── Export files and download links
  ├── Temporary conversion outputs
  ├── Authorized recipient copies (theo khả năng/thỏa thuận)
  └── Backups / snapshots (theo chính sách lưu giữ)
```

Không tuyên bố “đã xóa hoàn toàn ở mọi nơi ngay lập tức” khi bản sao của bên nhận hoặc backup bất biến còn tồn tại. Cần mô tả **điểm đã xóa, điểm chưa thể xóa ngay, căn cứ giữ, mốc hết hạn và cách kiểm tra**, đặc biệt khi phục hồi bản sao cũ có thể làm tài liệu đã gỡ xuất hiện trở lại.

Khi phải lưu chứng từ vì nghĩa vụ hợp lệ, có thể cần hạn chế mục đích/quyền thay vì xóa mọi bản ngay. Điều này không biện minh cho việc giữ vô hạn các file OCR, preview, log hoặc bản export không còn cần.

## 14. Kiểm soát log, backup và môi trường kiểm thử

### Log an toàn hơn: metadata có chủ đích

Không ghi nội dung file vào log lỗi parser hoặc trace. Với yêu cầu chẩn đoán upload/conversion, thường chỉ cần metadata vừa đủ:

```json
{
  "event": "document_conversion_completed",
  "document_ref": "doc_42e8",
  "job_ref": "job_913c",
  "source_format": "docx",
  "output_format": "pdf",
  "scan_result": "reviewed",
  "elapsed_ms": 1420,
  "outcome": "success"
}
```

Ngay cả `document_ref` cũng có thể liên kết đến thông tin cá nhân; log cần giới hạn quyền và thời hạn. Tránh ghi raw extracted text, đoạn OCR bị lỗi, file đính kèm hoặc toàn bộ payload request vào log mặc định.

### Backup và restore

Backup có thể giữ cả file gốc lẫn bản nháp trước khi redaction. Khi khôi phục:

1. Kiểm tra quyền và cấu hình kho tài liệu sau restore.
2. Áp dụng lại trạng thái đã xóa/hết hạn, thay đổi phân loại và quyền từ thời điểm backup.
3. Xác minh index và cache không phục vụ nội dung cũ trái chính sách.
4. Đối chiếu file quan trọng và chữ ký số khi có; không tùy tiện chỉnh sửa bản chứng từ cần bảo toàn.
5. Ghi bằng chứng hoàn tất kiểm tra trước khi đưa dịch vụ phục hồi trở lại hoạt động.

### Testing

Ưu tiên **synthetic PDF, DOCX, XLSX, PPTX** với dữ liệu giả nhưng đủ cấu trúc để kiểm thử:

- PDF có text layer, scan ảnh và trường form giả.
- DOCX có comment/tracked changes và dữ liệu giả trong header/footer.
- XLSX có hidden sheet, công thức, pivot/linked data giả.
- PPTX có speaker notes, slide ẩn và file nhúng giả.
- File bị lỗi, quá lớn, được mã hóa hoặc chứa đặc tính không được bộ parser hỗ trợ.

Không sao chép hợp đồng, bảng lương, hồ sơ khách hàng thật vào môi trường test chỉ để có ví dụ. Nếu có ngoại lệ bắt buộc theo quy trình được duyệt, cần minimization, kiểm soát môi trường, thời hạn và ghi inventory của bản sao.

## 15. Thiết kế kỹ thuật: tạo bản export PDF an toàn theo mục đích

Một mẫu xử lý tốt là **tạo tài liệu công bố từ dữ liệu cần thiết** thay vì xuất nguyên file hoạt động rồi xóa dần nội dung.

### Ví dụ nghiệp vụ

Bộ phận hỗ trợ cần gửi cho khách **xác nhận hoàn tiền**. Dữ liệu giao dịch nguồn có thể chứa thông tin thẻ/token, ghi chú đối soát, mã lỗi nội bộ và thông tin người xử lý. Tài liệu gửi khách chỉ cần **mã đơn, số tiền hoàn, tiền tệ, ngày và trạng thái được xác minh**.

Một hợp đồng dữ liệu đầu ra:

```json
{
  "document_type": "refund_confirmation",
  "order_reference": "ord_982",
  "refund_reference": "ref_31d",
  "amount_minor": 250000,
  "currency": "VND",
  "confirmed_at": "2026-11-30T06:00:00Z",
  "status": "CONFIRMED"
}
```

Dữ liệu trong ví dụ hoàn toàn là dữ liệu giả. Trường `amount_minor` cần quy ước rõ đơn vị theo currency và giá trị đã xác minh từ nguồn tin cậy.

### Pseudocode pipeline

```text
function generateCustomerRefundPdf(orderId, caller):
    authorize(caller, "download_refund_confirmation", orderId)

    refund = getVerifiedRefundSummary(orderId)
    assert refund.status == "CONFIRMED"

    allowed = {
        orderReference: refund.orderRef,
        refundReference: refund.ref,
        amount: formatMoney(refund.amountMinor, refund.currency),
        confirmedAt: refund.confirmedAt,
        status: refund.status
    }

    document = renderApprovedTemplate("refund_confirmation_v1", allowed)
    validateOutput(document, expectedFields=allowed.keys)
    assert noUnexpectedEmbeddedContent(document)
    assert noUnexpectedMetadata(document)

    assetId = registerDerivedDocument(
        source=refund.reference,
        purpose="customer_refund_confirmation",
        classification=approvedClassification,
        retention=approvedRule
    )

    return protectedDownload(assetId, caller)
```

Đây là **pseudocode định hướng**, không phải đoạn mã bảo đảm PDF an toàn. Hàm `validateOutput` cần được triển khai bằng kiểm tra thực, thích hợp với thư viện render và định dạng đầu ra. Việc bảo đảm đúng tài khoản người tải, tránh xử lý giá trị không tin cậy và chống ghi nhầm metadata cũng là trách nhiệm của hệ thống.

**Ưu điểm của tạo từ mẫu allowlist:** giảm khả năng comments, hidden sheets, tracked changes hoặc đối tượng nhúng từ file nguồn đi vào tài liệu đầu ra. Tuy nhiên, vẫn cần review template và cả metadata/artifact được sinh.

## 16. Test plan và tiêu chí nghiệm thu cho PDF/Office

Một kế hoạch kiểm thử nên kết hợp **positive case** (đúng dữ liệu được chia sẻ) và **negative case** (không rò nội dung ngoài mục đích).

| Trường hợp | Điều cần kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| PDF bị che thông tin bằng shape | Trích xuất text và kiểm tra nội dung bị che. | Phát hiện bản che không đạt, không cho công bố. |
| PDF scan có số định danh trong ảnh | Kết hợp quét ảnh/OCR và review khi cần. | Không coi “text extraction rỗng” là an toàn. |
| PDF có file nhúng | Kiểm kê và đánh giá embedded attachment. | Không phát hành nếu attachment ngoài phạm vi chia sẻ. |
| DOCX có Track Changes/comments | Kiểm tra các revision và comment. | Bản chia sẻ không chứa lịch sử nội bộ ngoài mục đích. |
| XLSX có very hidden sheet | Phân tích workbook structure. | Không gửi nguyên file nếu sheet chứa dữ liệu nhạy cảm. |
| PPTX có speaker notes | Kiểm tra notes và hidden slides. | Bản công bố không vô ý kèm ghi chú nội bộ. |
| Export DOCX/XLSX thành PDF | Kiểm tra text, hình, metadata và bố cục đầu ra. | Không suy rằng convert tự xóa dữ liệu cần bảo vệ. |
| File password-protected | Xử lý khả năng scan bị hạn chế. | Chuyển review/từ chối theo chính sách, không “auto approved”. |
| Thay đổi quyền hoặc xóa nguồn | Kiểm tra preview, index, cache, link. | Các bản dẫn xuất được cập nhật/xóa theo quy trình. |
| Restore backup cũ | Kiểm tra trạng thái xóa và bản công bố. | Không phục vụ bản cũ trái chính sách khi khôi phục. |
| Người không đủ quyền tải bản gốc | Thử kiểm soát authorization, không chỉ UI. | Từ chối truy cập ngay tại server. |
| Log lỗi parser/convert | Kiểm tra trường log và nội dung exception. | Không lộ raw file content hoặc dữ liệu bí mật. |

**Không có một bộ regex hoặc công cụ OCR đơn lẻ đủ chứng minh mọi file đã sạch.** Với dữ liệu có hậu quả cao, cần review con người, công cụ/format phù hợp và xác minh **bản đầu ra thực sự gửi đi**. Đầu ra phải được kiểm tra sau mỗi thay đổi bộ chuyển đổi hoặc phiên bản mẫu.

## 17. Các anti-pattern dễ gây lộ dữ liệu

**“File PDF chỉ có những gì mắt nhìn thấy.”** Sai: còn text layer, annotations, form data, attachments và metadata. Bản che bằng hình màu đen vẫn có thể để lộ chữ.

**“Chuyển DOCX sang PDF là loại hết lịch sử sửa.”** Không thể khẳng định nếu chưa kiểm tra nội dung, cách xuất, comment/metadata và các đối tượng đi kèm.

**“Ẩn sheet hoặc slide là đã phân quyền.”** Hidden sheet/slide không bảo vệ được dữ liệu khi người nhận đã sở hữu file.

**“Dữ liệu đã OCR chỉ là metadata.”** Text OCR có thể chứa toàn bộ dữ liệu cá nhân và bí mật của ảnh nguồn; cần phân loại và giới hạn như một bản sao dữ liệu.

**“Quét DLP không tìm thấy gì thì Public.”** File scan, mã hóa hoặc định dạng chưa hỗ trợ có thể làm công cụ bỏ sót nội dung. Quyết định Public cần mục đích, quyền công bố và bằng chứng review.

**“Có link bí mật là đủ an toàn.”** Link có thể bị chuyển tiếp, ghi log, đoán hoặc lộ. Tài liệu cần giới hạn phải kiểm soát quyền theo yêu cầu và quản lý hiệu lực liên kết.

**“Đã xóa file ở object storage nên xong.”** Index, preview, OCR, export, phiên bản cũ, đối tác và backup có thể còn dữ liệu. Cần data map và lineage để xử lý.

**“Lưu bản gốc ở mọi môi trường cho dễ debug.”** Bản sao production trong staging và máy cá nhân thường tăng phạm vi rủi ro. Ưu tiên fixture tổng hợp và dữ liệu tối thiểu.

**“Cứ xóa mọi PDF ngay sẽ tối thiểu nhất.”** Có tài liệu cần giữ theo nghĩa vụ/hợp đồng. Tối thiểu hóa phải phân biệt **bản gốc cần giữ** với **bản tạm hoặc bản sao dư thừa**, bảo toàn chứng cứ đúng cách.

## 18. Case study: chia sẻ bảng lương và hợp đồng với đối tác

**Bối cảnh giả định:** một doanh nghiệp có hai file:

- `payroll-2026.xlsx` gồm lương từng nhân viên, tài khoản nhận lương, bảng tính chi phí tổng, sheet ẩn chứa dữ liệu nhân sự, và một kết nối ngoài để cập nhật dữ liệu.
- `vendor-contract.docx` gồm điều khoản đã duyệt, nhưng còn Track Changes, comments đàm phán và một phụ lục PDF nhúng có thông tin liên hệ cá nhân.

Nhóm nghiệp vụ cần **gửi tổng chi phí lương theo bộ phận** cho một đơn vị tư vấn, và **gửi hợp đồng đã duyệt** cho nhà cung cấp. Một người đề xuất chỉ ẩn sheet chứa tài khoản, chuyển DOCX sang PDF rồi gửi cả hai file bằng link chia sẻ không xác thực.

### Nhiệm vụ của người học

1. Xác định data categories và nhãn phân loại **của nguồn**. Có nên coi cả hai file là Public không? Vì sao?
2. Kiểm kê ít nhất năm nơi dữ liệu có thể tồn tại: file gốc, phiên bản, bản xuất, preview, cache, log, backup, đối tác...
3. Đề xuất phương án **tối thiểu hóa** đúng mục đích cho file lương; nếu chỉ cần tổng theo bộ phận, có cần tên hoặc số tài khoản không?
4. Đề xuất quy trình làm sạch/kiểm tra bản hợp đồng chia sẻ, gồm Track Changes, comments, metadata, tệp nhúng và nội dung bản PDF sau xuất.
5. Mô tả cơ chế phân quyền, người phê duyệt, link hết hạn, retention và xử lý khi phát hiện gửi nhầm.
6. Đề xuất ít nhất bốn kiểm thử phát hiện dữ liệu ẩn hoặc rò rỉ từ các bản dẫn xuất.

### Gợi ý lời giải

- Bảng lương nguồn có thể chứa **Financial + HR + Personal data**, cần nhãn bảo vệ cao theo chính sách. Hợp đồng có thể chứa thông tin contractual, commercial và personal; chưa thể gắn Public chỉ vì cần chia sẻ với một đối tác.
- Với mục đích tư vấn tổng chi phí, **tạo dataset/báo cáo mới** chỉ có tên bộ phận và tổng tiền nếu đã duyệt; xem xét bộ phận quá nhỏ có thể suy ra lương cá nhân, áp dụng gộp nhóm nếu cần. Không gửi workbook nguồn.
- Bản hợp đồng chia sẻ phải được chốt phiên bản, xử lý lịch sử chỉnh sửa và comments, loại hoặc review phụ lục nhúng, kiểm tra metadata và xuất bản PDF được phê duyệt. Sau xuất, xác minh cả text/ảnh và cấu trúc file, không chỉ trang render.
- Quyền chia sẻ được cấp cho đúng đối tác/nhân sự theo mục đích và thời hạn; lưu bản gốc trong kho bảo vệ, theo dõi bản export và cơ chế thu hồi trong phạm vi có thể.
- Kiểm tra ẩn sheet/đường liên kết, comment/tracked changes, embedded PDF, text extraction sau che hoặc convert, metadata và đường link truy cập không đủ quyền.
- Nếu phát hiện rò rỉ, ngừng chia sẻ trong phạm vi kiểm soát, đánh giá dữ liệu đã gửi/đã tải, thông báo đến người phụ trách và kích hoạt quy trình ứng phó phù hợp. Không tuyên bố gỡ link là thu hồi được mọi bản tải xuống.

**Điểm tự đánh giá:** Bài làm tốt phải nêu được **đúng phiên bản/đúng người nhận/đúng dữ liệu cần dùng**, đồng thời chỉ ra các bản sao phát sinh ngoài file gốc và cách hạn chế/xử lý chúng.

## 19. Checklist review trước khi xuất bản hoặc chia sẻ

- [ ] Đã xác định **mục đích** cụ thể của việc nhận, lưu, chuyển đổi và chia sẻ tài liệu.
- [ ] File có **owner, data categories, mức phân loại và người nhận** được duyệt.
- [ ] Đã kiểm tra **nội dung hiển thị và nội dung ẩn** theo định dạng: metadata, comments, revisions, embedded objects, sheets/slides ẩn.
- [ ] PDF scan đã được xử lý theo nhu cầu; không xem text extraction rỗng là bằng chứng an toàn.
- [ ] Nếu cần redaction, đã dùng cơ chế **loại nội dung thực** và kiểm chứng bản đầu ra, không che hình.
- [ ] Có thể **tạo bản trích xuất/allowlist** thay cho gửi file gốc khi mục đích chỉ cần một phần nội dung.
- [ ] Có ranh giới an toàn khi tiếp nhận file không tin cậy, kể cả file lỗi, định dạng lạ hoặc mã hóa.
- [ ] Preview, OCR, index, temp file, log, export, bản đã tải và backup có trong data inventory/data map phù hợp.
- [ ] Quyền truy cập, tải bản gốc, phát hành, sửa và xóa được tách theo nhu cầu.
- [ ] Đã đánh giá rủi ro **tái nhận diện** của dữ liệu tổng hợp hoặc bản đã rút gọn.
- [ ] Đã xác định retention/hết hạn theo mục đích và nghĩa vụ; không đặt một thời hạn vô hạn cho tất cả dẫn xuất.
- [ ] Có quy trình cập nhật quyền/xóa các bản dẫn xuất khi bản gốc bị thay đổi hoặc không còn được phép chia sẻ.
- [ ] Không dùng dữ liệu cá nhân/tài chính thật trong file test nếu dữ liệu tổng hợp có thể đáp ứng mục đích.
- [ ] Có kiểm thử và bằng chứng cho **chính phiên bản file cuối cùng được gửi**, không chỉ kiểm tra nguồn trước khi chuyển đổi.

**Kết luận:** PDF và office file có thể chứa nhiều dữ liệu hơn phần được hiển thị, và quá trình OCR, chuyển đổi, xem trước, tìm kiếm hoặc chia sẻ có thể tạo thêm bản sao ngoài dự kiến. Muốn bảo vệ dữ liệu phi cấu trúc hiệu quả, cần **kiểm kê cả nội dung ẩn và bản dẫn xuất, phân loại theo nội dung thực, hạn chế dữ liệu theo mục đích, xác minh redaction, kiểm soát quyền và quản lý retention/xóa xuyên suốt vòng đời tài liệu**.

