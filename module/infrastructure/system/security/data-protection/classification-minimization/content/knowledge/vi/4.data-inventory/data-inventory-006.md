# Data processor

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **data processor (bên xử lý dữ liệu)** là ai, phân biệt với **data controller (bên kiểm soát dữ liệu)**, **subprocessor (bên xử lý phụ)** và đơn vị tự quyết định mục đích xử lý.
- Xác định vai trò của từng tổ chức **theo hoạt động xử lý cụ thể**, thay vì dựa vào tên dịch vụ, chức danh hay việc một bên đang lưu giữ dữ liệu.
- Thiết kế một **data inventory** ghi nhận processor, loại dữ liệu, mức nhạy cảm, mục đích, luồng chia sẻ, quyền truy cập, địa điểm xử lý, thời hạn lưu giữ và các bản sao.
- Kết nối danh mục processor với yêu cầu tối thiểu hóa thu thập, masking, bảo vệ log, dữ liệu kiểm thử, backup, chuyển giao và xóa dữ liệu trong toàn bộ vòng đời.
- Đưa ra cách kiểm tra processor và subprocessor bằng bằng chứng kỹ thuật, hợp đồng, quy trình thay đổi và các tình huống kiểm thử.

Bài học thuộc chương **Inventory dữ liệu** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Tổ chức không thể thực thi chính sách phân loại và tối thiểu hóa nếu không biết **ai xử lý dữ liệu, xử lý để làm gì, dữ liệu di chuyển tới đâu và bên nào có trách nhiệm tại mỗi điểm**.

## 1. Data processor là gì?

Trong quản trị quyền riêng tư, **data processor** là tổ chức/cá nhân thực hiện một hoặc nhiều hoạt động xử lý dữ liệu cá nhân **thay mặt** bên kiểm soát dữ liệu và theo phạm vi chỉ dẫn hợp lệ của bên đó. Các hoạt động có thể gồm tiếp nhận, lưu trữ, chuyển đổi, truyền, tìm kiếm, phân tích, sao lưu hoặc xóa dữ liệu.

**Data controller** xác định **mục đích** và những **phương tiện thiết yếu** của hoạt động xử lý, ví dụ quyết định thu thập dữ liệu gì để xác minh khách hàng, lưu bao lâu, sử dụng cho nghiệp vụ nào và chia sẻ cho nhóm nào. **Processor** thực hiện hoạt động thay mặt controller trong phạm vi được ủy quyền; processor vẫn có thể tự quyết định một số chi tiết kỹ thuật hoặc biện pháp an toàn không làm thay đổi mục đích xử lý đã được giao.

Ví dụ: một công ty thương mại điện tử thu thập địa chỉ giao hàng để hoàn tất đơn. Công ty quyết định mục đích và phạm vi dữ liệu, vì vậy thường giữ vai trò controller đối với hoạt động này. Một nhà cung cấp nền tảng lưu trữ đơn hàng theo chỉ dẫn của công ty có thể là processor. Nếu một đơn vị khác dùng thông tin nhận được để phục vụ **mục đích riêng** mà họ tự quyết định, vai trò của đơn vị đó đối với hoạt động riêng cần được phân tích lại; không mặc định vẫn là processor.

> **Vai trò được xác định theo hoạt động xử lý, mục đích và quyền quyết định thực tế.** Cùng một nhà cung cấp có thể là processor cho dịch vụ lưu trữ theo yêu cầu của khách hàng và là controller cho hoạt động quản lý nhân sự của chính họ.

Khái niệm controller/processor phổ biến trong nhiều khung pháp lý, bao gồm GDPR. Tuy nhiên, thuật ngữ, nghĩa vụ và cách phân định có thể khác giữa các khu vực pháp lý và loại dữ liệu. Ví dụ tại Việt Nam có thể gặp cách gọi **bên kiểm soát dữ liệu cá nhân**, **bên xử lý dữ liệu cá nhân**, hoặc **bên kiểm soát và xử lý dữ liệu cá nhân** trong văn bản áp dụng. Khi triển khai, cần xác định **quy định thực sự áp dụng** và đối chiếu vai trò dựa trên hoạt động và hợp đồng. Nội dung dưới đây là khung kỹ thuật/kiểm kê, không thay thế đánh giá pháp lý.

### Phân biệt “processor” với hệ thống xử lý

Trong sơ đồ kỹ thuật, “processor” đôi khi chỉ một job ETL, consumer của hàng đợi, CPU hoặc dịch vụ phân tích. Những thành phần đó là **hệ thống/tác vụ xử lý**. Vai trò **data processor** ở bài này nói tới **chủ thể chịu trách nhiệm vận hành hoạt động xử lý thay mặt controller**. Trong inventory, nên ghi **cả hai cấp**: đơn vị pháp lý/vận hành nào là processor và những hệ thống nào của họ tiếp nhận dữ liệu. Không xem một microservice nội bộ là một pháp nhân processor riêng nếu nó chỉ là thành phần của cùng đơn vị vận hành.

## 2. Nhận diện controller, processor, subprocessor và các bên nhận dữ liệu

| Vai trò | Dấu hiệu nhận biết | Ví dụ | Câu hỏi kiểm tra |
| --- | --- | --- | --- |
| **Controller** | Quyết định mục đích, phạm vi dữ liệu và những cách xử lý thiết yếu | Doanh nghiệp quyết định sử dụng hồ sơ để hỗ trợ khách hàng | Ai quyết định **vì sao** cần dữ liệu và được dùng vào việc gì? |
| **Processor** | Xử lý **thay mặt** controller trong phạm vi chỉ dẫn | Nhà cung cấp SaaS lưu và tìm kiếm ticket theo yêu cầu doanh nghiệp | Bên này thực hiện nghiệp vụ nào cho controller, có dùng dữ liệu cho mục đích riêng không? |
| **Subprocessor** | Bên thứ ba được processor thuê để thực hiện một phần việc xử lý thay mặt controller | Nhà cung cấp OCR được SaaS ticket sử dụng để đọc file scan | Processor đầu tiên có thuê thêm đơn vị nào nhận dữ liệu hay truy cập được dữ liệu không? |
| **Controller độc lập** | Nhận dữ liệu rồi tự quyết định mục đích xử lý riêng | Đơn vị có mục đích xử lý riêng cần được xem xét độc lập | Bên nhận tự quyết định mục đích và phương tiện thiết yếu của hoạt động nào? |
| **Joint controller** (nếu khung pháp lý có áp dụng) | Hai hoặc nhiều bên cùng quyết định mục đích/phương tiện thiết yếu của một hoạt động | Hai tổ chức cùng thiết kế và quyết định mục đích một chiến dịch chung | Có bằng chứng về việc **cùng quyết định** hay chỉ phối hợp triển khai? |
| **Nhân sự và hệ thống nội bộ** | Hoạt động dưới quyền/điều hành của cùng một đơn vị | Nhân viên xử lý hồ sơ, microservice nội bộ | Là bộ phận của cùng tổ chức hay chủ thể xử lý bên ngoài? |

Không được suy ra “là processor” chỉ vì một tổ chức cung cấp phần mềm, sở hữu server, ký hợp đồng, nhìn thấy dữ liệu, hoặc có quyền truy cập quản trị. Phải khảo sát hoạt động xử lý cụ thể, ai quyết định mục đích và quyền của bên nhận.

Hai câu hỏi quan trọng:

1. **Bên nhận được phép xử lý những gì cho nghiệp vụ do controller xác định?** Nếu chỉ cung cấp dịch vụ theo chỉ dẫn, đó là dấu hiệu của processor.
2. **Bên nhận có sử dụng hoặc được phép sử dụng cùng dữ liệu cho mục đích độc lập nào không?** Nếu có, hoạt động đó cần một đánh giá vai trò và cơ sở xử lý riêng; không dùng nhãn “processor” để hợp thức hóa việc tái sử dụng.

Vai trò có thể **khác nhau theo dữ liệu và thời điểm**. Chẳng hạn nhà cung cấp có thể xử lý nội dung ticket thay mặt khách hàng, nhưng tự kiểm soát dữ liệu nhân sự hoặc thông tin thanh toán phục vụ hoạt động doanh nghiệp của mình. Vì thế, inventory cần liên kết vai trò với **processing activity**, không gắn một nhãn bất biến cho toàn bộ vendor.

## 3. Vì sao phải kiểm kê data processor?

Kiểm kê processor là một phần của data inventory: bản đồ về dữ liệu và **chuỗi tổ chức/hệ thống được quyền xử lý dữ liệu**. Nó giúp trả lời những câu hỏi nghiệp vụ và an ninh:

- **Dữ liệu ở đâu?** Kho gốc, object storage, ticket SaaS, data warehouse, log, hệ thống kiểm thử, backup và bên thứ ba.
- **Ai chịu trách nhiệm?** Chủ sở hữu nghiệp vụ, controller, processor, subprocessor, đầu mối liên lạc và người phê duyệt.
- **Xử lý để làm gì?** Mục đích được phê duyệt, hệ thống nguồn, hành động cho phép, cơ chế ngăn dùng sai mục đích.
- **Phạm vi dữ liệu bao nhiêu?** Loại dữ liệu, đối tượng liên quan, độ nhạy cảm, các trường thật sự cần thiết và lượng dữ liệu được chia sẻ.
- **Dữ liệu đi qua đâu?** API, đồng bộ batch, webhook, OCR, hệ thống AI, log quan sát, cache, backup và khu vực lưu trữ.
- **Kết thúc xử lý như thế nào?** Thời hạn lưu, cơ chế xóa/trả dữ liệu, hủy quyền, xử lý bản sao, nghĩa vụ kiểm chứng.

Nếu bỏ qua processor trong data inventory, doanh nghiệp có thể xóa dữ liệu ở hệ thống gốc nhưng dữ liệu vẫn còn trong bản sao của SaaS, log của nhà cung cấp phân tích hoặc bản backup. Tương tự, một bộ phận có thể chuyển file `RESTRICTED` tới dịch vụ OCR mà không biết dịch vụ này gửi nội dung tiếp cho subprocessor.

### Mô hình luồng dữ liệu minh họa

```mermaid
flowchart LR
  C["Khách hàng"] --> APP["Ứng dụng tiếp nhận"]
  APP --> STORE["Kho dữ liệu do doanh nghiệp kiểm soát"]
  APP --> TICKET["Processor: nền tảng ticket"]
  TICKET --> OCR["Subprocessor: dịch vụ OCR"]
  TICKET --> LOG["Log, monitoring, backup"]
  STORE --> JOB["Dịch vụ nội bộ: phân loại/masking"]
  JOB --> TICKET
  OCR -. "Kết quả trích xuất" .-> TICKET
  TICKET --> DEL["Kết thúc mục đích: trả/xóa dữ liệu theo chính sách"]
  OCR --> DEL
  LOG --> DEL
```

Sơ đồ chỉ mô tả một kiến trúc giả định. Một bên chỉ là processor hoặc subprocessor nếu quan hệ thực tế và nhiệm vụ xử lý phù hợp định nghĩa. Mũi tên xóa nhắc rằng yêu cầu kết thúc vòng đời cần tới **mọi nơi có dữ liệu liên quan**, kể cả bản dẫn xuất và các bản sao theo khả năng, giới hạn kỹ thuật và quy định áp dụng.

## 4. Data inventory cần những trường nào cho processor?

Có thể tách inventory thành: **(A) danh mục tổ chức/vendor**, **(B) danh mục hoạt động xử lý**, **(C) bản đồ luồng dữ liệu và hệ thống**, và **(D) bằng chứng/kiểm soát**. Không nhất thiết lưu tất cả trong một bảng tính; yêu cầu cốt lõi là liên kết được các bản ghi bằng khóa ổn định.

| Nhóm | Trường tối thiểu nên cân nhắc | Mục đích |
| --- | --- | --- |
| Định danh | `processor_id`, tên pháp nhân, dịch vụ, đầu mối, chủ hợp đồng, trạng thái hoạt động | Tránh nhầm tên thương mại với chủ thể thực tế chịu trách nhiệm |
| Hoạt động xử lý | `activity_id`, mô tả tác vụ, controller liên quan, vai trò, chỉ dẫn xử lý | Vai trò không bị gán cố định cho toàn bộ nhà cung cấp |
| Mục đích và phạm vi | `purpose`, tác vụ được phép, các mục đích bị cấm, nhóm người dùng được phục vụ | Ngăn sử dụng vượt mục đích ban đầu |
| Dữ liệu | Loại dữ liệu cá nhân/kinh doanh, nhóm chủ thể, nhãn phân loại, độ nhạy cảm, mức độ nhận diện | Chọn kiểm soát tương ứng theo rủi ro |
| Luồng và nơi xử lý | Nguồn, đích, hệ thống nhận, kênh truyền, nơi lưu trữ/xử lý, bên nhận tiếp theo | Định vị bản sao và xử lý chuyển giao |
| Subprocessor | Danh sách, vai trò, nhiệm vụ, dữ liệu được tiếp nhận, cơ chế thông báo/phê duyệt | Truy vết chuỗi xử lý |
| Căn cứ hợp tác | Hợp đồng, DPA/thỏa thuận xử lý dữ liệu, phiên bản và ngày hiệu lực; chủ phê duyệt | Liên kết chính sách kỹ thuật với ràng buộc được chấp thuận |
| Truy cập | Vai trò được phép, phạm vi tenant, admin/support access, MFA, cơ chế phân quyền, nhật ký | Phân biệt quyền vận hành dịch vụ và quyền xem nội dung |
| Bảo vệ | Mã hóa, masking/redaction, giới hạn export, bảo vệ log, môi trường test, backup | Kiểm soát dữ liệu ở cả nguồn và bản sao |
| Vòng đời | `retention_policy_ref`, sự kiện bắt đầu đếm, hết hạn, xóa/trả dữ liệu, xác nhận xóa | Tránh lưu giữ vô thời hạn ở processor/subprocessor |
| Vận hành | Ngày rà soát, owner, thay đổi mới, tình trạng đánh giá, sự cố, bằng chứng | Cho phép kiểm toán và tái đánh giá định kỳ |

**Không đưa dữ liệu thật của khách hàng** như số giấy tờ, mật khẩu, token hay ảnh hồ sơ vào chính data inventory. Inventory nên mô tả **danh mục** và tham chiếu đến hệ thống nguồn. Khi cần chứng cứ, lưu liên kết được phân quyền tới tài liệu kiểm toán hoặc hợp đồng đã bảo vệ.

**Nhãn phân loại** và **vai trò processor** là hai trục khác nhau. Processor xử lý `INTERNAL` và `RESTRICTED` có thể cần chính sách khác nhau ngay trong cùng dịch vụ. Một dịch vụ có quyền nhận email thông thường không mặc nhiên được nhận file định danh đính kèm.

### Phạm vi của bản ghi

Nên lập bản ghi ở mức **hoạt động xử lý + bên tham gia + loại dữ liệu + mục đích**, hoặc mức khác đủ để kiểm soát chính xác. Một bản ghi tổng quát “Dùng nhà cung cấp cloud” thường quá rộng. Nếu các nhóm dữ liệu có retention, nhãn hay khu vực xử lý khác nhau thì nên tách chúng, tránh giấu sự khác biệt trong mô tả chung.

## 5. Ví dụ inventory: cổng tiếp nhận yêu cầu khách hàng

Giả sử doanh nghiệp có hệ thống hỗ trợ người dùng. Khách hàng gửi ticket và đôi khi tải lên ảnh giấy tờ định danh để xác minh thay đổi hợp đồng. Doanh nghiệp dùng dịch vụ ticket bên ngoài, và dịch vụ này gọi OCR để đọc file scan.

Đây là mẫu metadata **giả lập**, dùng mã định danh và tên hệ thống minh họa. Không chứa dữ liệu cá nhân thật:

```yaml
record_id: ACT-SUPPORT-IDENTITY-001
processing_activity: "xac-minh-yeu-cau-thay-doi-hop-dong"
controller:
  organization: "Example Commerce"
  contact_role: "privacy-owner"
processor:
  id: PROC-TICKET-01
  organization: "Example Ticket SaaS"
  service: "ticket-management"
  role_for_this_activity: processor
  contract_ref: "DPA-SUPPORT-2026"
  instructions_ref: "SUPPORT-WORKFLOW-V2"
subprocessors:
  - id: SUB-OCR-01
    organization: "Example OCR Service"
    purpose: "extract-text-from-uploaded-scans"
    data_categories: [identity_document_image, identity_document_text]
data:
  subject_categories: [customers]
  categories:
    - support_ticket
    - identity_document_image
    - extracted_identity_text
  classification: RESTRICTED
  purpose: "identity_verification_for_case"
  prohibited_purposes: [advertising, model_training]
  source: "customer-support-portal"
systems:
  - "support-portal"
  - "ticket-saas"
  - "ocr-service"
  - "object-storage"
  - "logs-and-backups"
processing_locations:
  - "location-to-be-confirmed-with-vendors"
access:
  allowed_roles: [assigned_case_agent, identity_reviewer]
  raw_document_export: "separate_approval_required"
controls:
  mask_document_numbers_in_ui: true
  encrypt_data_in_transit: true
  audit_access: true
  log_raw_documents: false
  test_data: "synthetic_preferred"
retention:
  policy_ref: "support-identity-retention-policy"
  deletion_includes: [source, extracted_text, cache, backups_per_policy]
  deletion_evidence_required: true
review:
  owner_role: "data-governance"
  status: "PENDING_VENDOR_EVIDENCE"
```

`location-to-be-confirmed-with-vendors` là một giá trị **chưa được xác minh**, không phải vị trí xử lý hợp lệ đã được phê duyệt. Trước khi duyệt luồng thực tế, phải xác nhận địa điểm, subprocessor và các điều kiện cần thiết theo chính sách. Cũng không thể coi `log_raw_documents: false` là sự thật chỉ vì nó xuất hiện trong inventory; cần có cấu hình, kiểm thử và bằng chứng từ những hệ thống đang xử lý dữ liệu.

**Cách đọc mẫu:** Công ty tự định mục đích xác minh; nền tảng ticket xử lý theo chỉ dẫn; dịch vụ OCR là bên tiếp nhận gián tiếp cần được quản lý trong chuỗi. Bản ảnh và văn bản OCR đều là dữ liệu nhạy cảm. Chính sách yêu cầu cùng giới hạn mục đích và kiểm soát khi file được chuyển giữa các bên. Thời hạn lưu không được tự bịa từ tên chính sách; cần lấy giá trị được phê duyệt.

## 6. Cách kiểm kê processor từ hệ thống thực tế

### Bước 1 — Xác định mục đích và chủ thể chịu trách nhiệm

Bắt đầu từ **processing activity**, ví dụ “tiếp nhận ticket bảo hành”, “gửi thông báo giao hàng”, “phân tích lỗi ứng dụng”, thay vì chỉ duyệt danh sách vendor. Hỏi owner nghiệp vụ: dữ liệu nào cần cho hoạt động, ai quyết định mục đích, nhóm người dùng liên quan và sự kiện nào khiến xử lý hoàn tất?

Nếu chưa biết ai quyết định mục đích, đánh dấu `ROLE_REVIEW_REQUIRED` và chuyển chủ dữ liệu/bộ phận phụ trách đánh giá. Không tự gán “processor” cho tất cả đối tác chỉ vì họ có hợp đồng.

### Bước 2 — Tìm mọi bên và hệ thống thực sự nhận dữ liệu

Đối chiếu danh sách hợp đồng với thực tế vận hành: cấu hình tích hợp SaaS, đường gọi API, webhook, hàng đợi, quy trình xuất CSV, nơi lưu file, log, kho dữ liệu phân tích, nhà cung cấp email/SMS, dịch vụ OCR, công cụ AI, hệ thống backup, nhà cung cấp hỗ trợ kỹ thuật. Một hợp đồng có thể chưa phản ánh các tích hợp đã được thêm gần đây.

Cần nhận diện **subprocessor** và chuỗi xử lý gián tiếp. Chẳng hạn:

```text
Doanh nghiệp (controller)
  -> Nền tảng ticket (processor)
      -> Dịch vụ OCR (subprocessor)
      -> Dịch vụ lưu trữ/backup (subprocessor, nếu có xử lý thay mặt)
```

Trong một số trường hợp, chủ thể nhận dữ liệu không phải subprocessor mà giữ một vai trò pháp lý khác. Vai trò phải được xác định theo hoạt động, không dựa vào hình dạng sơ đồ.

### Bước 3 — Gắn loại dữ liệu, nhãn và rủi ro cho từng luồng

Trả lời: một luồng chuyển **metadata đơn hàng**, **nội dung chat**, **tài liệu định danh**, **bí mật truy cập**, hay **log**? Dữ liệu nào chứa thông tin trực tiếp định danh, dữ liệu nào có thể liên kết để định danh? Dữ liệu đã masking/redaction trước khi gửi chưa?

Nếu chỉ cần xác nhận “đã kiểm tra hồ sơ”, tránh chuyển toàn bộ bản scan tới processor kế tiếp. Nếu cần OCR, chỉ xử lý tài liệu hoặc vùng nội dung cần thiết; giảm kích thước và số bản sao nếu có thể.

Một tài sản có thể gồm nhiều lớp: ticket, file đính kèm, ảnh, OCR text, summary, embedding, thumbnail. Khi quyền, nhãn, mục đích hoặc retention khác nhau, phải kiểm kê tường minh các tài sản dẫn xuất.

### Bước 4 — Xác minh quyền, chỉ dẫn và nghĩa vụ của processor

Kiểm tra cơ sở hợp tác và thỏa thuận xử lý dữ liệu phù hợp phạm vi pháp lý áp dụng. Inventory nên có tham chiếu đến hợp đồng, chủ phê duyệt, trách nhiệm hai bên và tình trạng bằng chứng; không cần sao chép toàn bộ hợp đồng vào metadata.

Cần làm rõ processor được phép làm gì, những mục đích bị cấm, việc dùng subprocessor, mức hỗ trợ yêu cầu của chủ thể dữ liệu, cơ chế báo sự cố, kiểm tra bảo mật, nơi xử lý và cách trả/xóa dữ liệu. Với dịch vụ AI, phải xác nhận liệu dữ liệu đầu vào có được sử dụng cho mục đích huấn luyện, cải thiện dịch vụ hoặc chia sẻ với nhà cung cấp khác không; không tự giả định chỉ vì API được dùng “nội bộ”.

### Bước 5 — Đánh giá hoạt động kỹ thuật và an toàn vòng đời

Kiểm tra cấu hình IAM, secret, SSO/MFA, tài khoản hỗ trợ của vendor, tách tenant, mã hóa, quyền tải xuống, webhook, log, backup, staging/test và kết quả quét dữ liệu nhạy cảm. Khi cần, kiểm thử một đường truy cập từ đầu đến cuối theo quyền của người dùng, bộ phận hỗ trợ và tài khoản dịch vụ.

Dữ liệu đã xóa tại màn hình có chắc đã xóa khỏi object storage, OCR output, search index, cache, backup và log theo chính sách? Nếu không, inventory phải ghi rõ **vị trí tồn tại**, người chịu trách nhiệm và hạn chế kỹ thuật.

### Bước 6 — Duy trì bản ghi qua thay đổi và kết thúc hợp tác

Các sự kiện cần cập nhật inventory gồm: processor mới, subprocessor mới, thêm loại dữ liệu, thay mục đích, mở rộng khu vực xử lý, thay đổi nhãn, dùng cho AI/phân tích, đổi retention, xảy ra sự cố, hủy hợp đồng hoặc chuyển dữ liệu sang nhà cung cấp khác. Không đợi đến đợt kiểm toán mới phát hiện thay đổi.

Khi kết thúc hợp tác, cần xác định dữ liệu nào được **trả về**, dữ liệu nào được **xóa**, dữ liệu nào phải **lưu theo nghĩa vụ còn hiệu lực** và cách xác nhận việc thực hiện. Việc lưu backup hoặc log cần được quản lý trong giới hạn hợp lệ thay vì đơn giản ghi “đã xóa” cho toàn bộ hệ thống.

## 7. Trách nhiệm, hợp đồng và ranh giới kiểm soát

Chính sách dữ liệu phải tương ứng với hợp đồng và khả năng kỹ thuật thực tế. Các vấn đề thường cần được làm rõ với processor:

| Vấn đề | Cần xác nhận cụ thể | Bằng chứng thường dùng |
| --- | --- | --- |
| Chỉ dẫn và mục đích | Loại xử lý nào được phép? Có hoạt động cho mục đích riêng không? | DPA/thỏa thuận, mô tả dịch vụ, cấu hình tùy chọn |
| Phạm vi và nhãn | Bên nhận xử lý dữ liệu nào? Có được nhận file nhãn cao không? | Data flow, data dictionary, tài liệu tích hợp |
| Subprocessor | Ai tham gia chuỗi? Cơ chế thông báo, phê duyệt, thay đổi ra sao? | Danh sách subprocessors, lịch sử thay đổi |
| Bảo mật | Mã hóa, phân quyền, MFA, nhật ký, cô lập tenant được thực hiện thế nào? | Cấu hình, bằng chứng kiểm thử, tài liệu an toàn |
| Nhân sự hỗ trợ | Khi nào nhân sự vendor có thể xem nội dung? Ai phê duyệt và ghi audit? | Quy trình truy cập hỗ trợ, log truy cập |
| Địa điểm và chuyển giao | Dữ liệu được lưu/xử lý ở vùng nào? Có bên nhận tại vùng khác không? | Sơ đồ xử lý, công bố vùng dữ liệu, thỏa thuận |
| Xử lý sự cố | Cách phát hiện, liên hệ, thông báo và hỗ trợ điều tra | Playbook, SLA và đầu mối xử lý |
| Yêu cầu của chủ thể dữ liệu | Cơ chế tìm, xuất, chỉnh sửa, hạn chế và xóa dữ liệu liên quan | API, quy trình xử lý ticket, kiểm thử |
| Retention và chấm dứt hợp tác | Thời hạn, bản sao, backup, khả năng trả/xóa, xác nhận xóa | Retention policy, hợp đồng, biên bản/bằng chứng xóa |
| Giám sát và kiểm toán | Quyền xem báo cáo, kiểm tra, khắc phục và thời hạn xử lý sai lệch | Báo cáo phù hợp, kết quả đánh giá, kế hoạch khắc phục |

Không có một bộ điều khoản hoặc thời hạn cố định phù hợp mọi quan hệ. Trách nhiệm cụ thể tùy dữ liệu, hoạt động, quy định áp dụng và phạm vi hợp đồng. Bằng chứng “nhà cung cấp có chứng nhận” hỗ trợ đánh giá nhưng không thay thế kiểm tra **luồng dữ liệu riêng của doanh nghiệp**.

### Các tình huống thay đổi vai trò

- SaaS ticket xử lý nội dung khách hàng theo chỉ dẫn, đồng thời xử lý hóa đơn của chính mình: các hoạt động có thể có **vai trò khác nhau**; cần phân loại riêng.
- Đối tác nhận dữ liệu để thực hiện dịch vụ đã được giao nhưng muốn dùng tiếp cho phân tích thị trường của họ: cần đánh giá lại quyền quyết định mục đích và căn cứ hợp lệ của **hoạt động tái sử dụng**.
- Nhà cung cấp thuê thêm đơn vị OCR: cần ghi rõ subprocessor và cách kiểm soát quyền truy cập/xử lý gián tiếp; không thể chỉ kiểm tra processor đầu tiên.
- Nhân viên nội bộ dùng công cụ bên ngoài để dán nội dung hợp đồng: công cụ có thể trở thành một bên nhận dữ liệu ngoài inventory hiện tại, kéo theo yêu cầu đánh giá mới.

## 8. Kết nối với classification, minimization và access control

Processor không được cấp quyền “đọc toàn bộ dữ liệu vì cần vận hành dịch vụ”. Phải kết hợp mục đích, mức phân loại, quan hệ nghiệp vụ và hành động được phép.

Ví dụ chính sách minh họa:

| Loại dữ liệu | Processor có thể cần | Giới hạn quan trọng |
| --- | --- | --- |
| Email thông báo đơn hàng | Nhà cung cấp gửi email | Chỉ nhận địa chỉ nhận, nội dung cần gửi và mã tương quan tối thiểu; không nhận toàn bộ hồ sơ |
| Ticket hỗ trợ thông thường | SaaS quản lý ticket | Quyền theo tenant/nhân viên phụ trách; không dùng nội dung cho mục đích ngoài thỏa thuận |
| Ảnh giấy tờ định danh | OCR phục vụ xác minh | Phân loại nhạy cảm, chỉ gửi khi thật cần, log không chứa ảnh/raw text, giới hạn quyền tải/xuất |
| Sự kiện phân tích | Nền tảng analytics | Ưu tiên dữ liệu tổng hợp/giảm định danh; hạn chế trường chứa thông tin cá nhân |
| Log lỗi ứng dụng | Nhà cung cấp monitoring | Redact token, cookie, payload nhạy cảm trước khi gửi; retention riêng, quyền audit |
| Dữ liệu phục vụ kiểm thử | Đơn vị kiểm thử/CI bên ngoài | Ưu tiên synthetic data; không mặc định sao chép production nhạy cảm |

Các kiểm soát nên được đặt **trước điểm gửi dữ liệu ra khỏi hệ thống do doanh nghiệp quản lý**, ví dụ gateway, DLP, bộ lọc log, bộ biến đổi dữ liệu hoặc API chính. Processor nhận dữ liệu đã được tối thiểu hóa sẽ giảm rủi ro hơn so với nhận toàn bộ dữ liệu rồi mới masking trên màn hình.

### Masking, redaction và pseudonymization

- **Masking** che một phần giá trị khi hiển thị hoặc xuất: `****1234`. Dữ liệu gốc có thể vẫn tồn tại phía sau; điều này không đủ để nói processor không nhận được dữ liệu nhạy cảm.
- **Redaction** loại bỏ thông tin không cần chia sẻ khỏi bản xuất; phải bảo đảm không khôi phục được từ text layer, metadata, thumbnail hoặc bản nhúng.
- **Pseudonymization** thay định danh trực tiếp bằng mã thay thế nhưng có thể liên kết lại qua khóa/nguồn khác; dữ liệu vẫn có thể là dữ liệu cá nhân và cần kiểm soát.
- **Dữ liệu tổng hợp/synthetic** có thể giảm nhu cầu chuyển dữ liệu thật tới môi trường test hoặc vendor, nhưng cần đánh giá mức độ có thể nhận dạng hoặc rò thông tin khi xây dựng bộ dữ liệu.

Mọi cơ chế đều phụ thuộc trường hợp sử dụng. Ví dụ, bộ OCR cần đọc bản scan gốc để nhận dạng thì phải xác định rõ **khi nào và trong bao lâu processor được tiếp cận bản gốc**, thay vì viết chung chung “đã masking”.

## 9. Quản lý retention, xóa, log, backup và môi trường kiểm thử

### Retention cần đi theo mục đích xử lý

Thời hạn lưu của processor không được tùy ý kéo dài chỉ vì dịch vụ có sẵn storage. Với từng hoạt động, cần ghi:

- Sự kiện bắt đầu lưu: nhận hồ sơ, đóng ticket, kết thúc hợp đồng hoặc sự kiện được chính sách lựa chọn.
- Thời hạn/điều kiện lưu theo chính sách đã duyệt, nghĩa vụ liên quan và trường hợp ngoại lệ hợp lệ.
- Kho dữ liệu gốc, file đính kèm, OCR output, data warehouse, cache, search index, log và backup có chứa dữ liệu.
- Ai phát lệnh xóa, xử lý trường hợp legal hold/nghĩa vụ lưu trữ (nếu có), và cách nhận bằng chứng từ processor.
- Cách phối hợp xử lý dữ liệu tại subprocessor khi controller yêu cầu xóa hoặc kết thúc hợp đồng.

Không tự đặt một con số retention thống nhất chỉ dựa trên nhãn `RESTRICTED`. Mức nhạy cảm quyết định cường độ bảo vệ; thời gian giữ còn phụ thuộc nhu cầu xử lý và các nghĩa vụ áp dụng.

### Log và bản sao là một phần của data inventory

Một processor có thể không lưu file trong database chính nhưng lại ghi payload vào **error log**, **distributed trace**, **dead-letter queue** hoặc file tạm khi xử lý lỗi. Đây là các kho dữ liệu cần đưa vào kiểm kê nếu chúng chứa thông tin thuộc phạm vi quản trị.

Các cách bảo vệ điển hình: tránh log body nhạy cảm và token, che trước khi xuất log, hạn chế người truy cập, quy định retention riêng cho log, kiểm tra môi trường test/staging, mã hóa backup, quản lý quyền khôi phục và kiểm soát dữ liệu sau restore.

**Xóa trên giao diện không đồng nghĩa xóa mọi bản sao.** Inventory cần chỉ rõ giới hạn kỹ thuật của backup và lịch trình xử lý thực tế; chỉ ghi nhận hoàn tất sau khi các điều kiện cần thiết đã được kiểm chứng.

## 10. Processor trong hệ thống AI và luồng dữ liệu phái sinh

Khi gửi prompt, tài liệu, audio, ảnh hoặc kết quả truy xuất tới một dịch vụ AI bên ngoài, cần kiểm kê bên nhận và xác định vai trò **theo mục đích xử lý thực tế**. Một số luồng có thể gồm:

```mermaid
flowchart TD
  A["Hệ thống nguồn có nhãn"] --> B["Bộ kiểm tra quyền và mục đích"]
  B --> C["Giảm dữ liệu / masking phù hợp"]
  C --> D["Dịch vụ AI hoặc OCR bên ngoài"]
  D --> E["Kết quả: transcript, tóm tắt, nhãn, embedding"]
  E --> F["Lưu dẫn xuất theo nhãn/quyền/retention"]
  D --> G["Log, cache, subprocessor của bên nhận"]
  G --> H["Kiểm kê và chính sách xóa tương ứng"]
  F --> H
```

Các câu hỏi bắt buộc cần giải quyết trước khi sử dụng: dữ liệu được gửi ở đâu, được dùng cho mục đích nào, có được dùng để huấn luyện/cải tiến dịch vụ không, có subprocessor nào tham gia, đầu vào/đầu ra được log ra sao, thời hạn giữ, xóa được không và người nào có quyền xem kết quả. Nội dung trả về có thể tiết lộ dữ liệu nhạy cảm ngay cả khi đã được rút gọn.

Với **RAG**, phải kiểm kê tài liệu gốc, chunk, embedding, search index, các bản copy trong cache và nơi mô hình nhận ngữ cảnh. Quyền truy xuất cần dựa vào quyền của nguồn và được kiểm tra **trước khi** đưa chunk vào prompt; không chỉ hy vọng mô hình tự tránh tiết lộ. Khi tài liệu gốc hết hạn hoặc người dùng mất quyền, các chỉ mục/dẫn xuất và cache phải có cơ chế xử lý nhất quán.

## 11. Kiểm soát thay đổi và trách nhiệm vận hành

Mỗi record nên có owner nghiệp vụ, đầu mối kỹ thuật và người phụ trách đánh giá dữ liệu/quyền riêng tư. Ví dụ phân công trách nhiệm (chỉ có tính minh họa):

| Công việc | Business owner | Security/Data governance | Procurement/Legal | Processor/vendor |
| --- | --- | --- | --- | --- |
| Xác định mục đích, dữ liệu cần thiết | Chủ trì | Tư vấn kiểm soát | Tư vấn nghĩa vụ | Làm rõ khả năng dịch vụ |
| Xác định vai trò, thỏa thuận xử lý | Cung cấp sự kiện nghiệp vụ | Rà soát luồng/nhãn | Chủ trì đánh giá pháp lý/hợp đồng | Cung cấp thông tin và cam kết |
| Ghi inventory và kiểm thử cấu hình | Xác nhận phạm vi | Chủ trì kỹ thuật và kiểm tra quyền | Đối chiếu thỏa thuận | Cung cấp bằng chứng kỹ thuật |
| Thêm subprocessor, thay vùng xử lý | Đánh giá nhu cầu | Phân tích rủi ro | Kiểm tra thay đổi nghĩa vụ | Thông báo và chứng minh theo cam kết |
| Kết thúc hợp tác, trả/xóa dữ liệu | Xác nhận mục đích kết thúc | Xác nhận phạm vi dữ liệu và kết quả | Đối chiếu yêu cầu lưu giữ | Thực hiện trả/xóa và cung cấp bằng chứng |

Các bên có thể kết hợp vai trò tùy tổ chức; điều quan trọng là một yêu cầu không bị bỏ trống vì ai cũng tưởng người khác sẽ thực hiện.

Một luồng phê duyệt processor mới nên kiểm tra **trước khi dữ liệu thật được gửi**: dữ liệu nào, mục đích, quyền, subprocessor, hợp đồng, nơi xử lý, logging, retention, khả năng xóa và kế hoạch xử lý sự cố. Nếu thiếu bằng chứng bắt buộc, giữ trạng thái `PENDING_REVIEW` và không mở luồng chứa dữ liệu vượt phạm vi đã duyệt.

### Các sự kiện cần tự động tạo yêu cầu rà soát

- Thêm tích hợp webhook, API, SDK hoặc ứng dụng bên ngoài có thể nhận dữ liệu.
- Nhà cung cấp thay chính sách subprocessor, vùng xử lý, sản phẩm hoặc điều khoản sử dụng dữ liệu.
- Thêm loại dữ liệu có nhãn nhạy cảm hơn hoặc chuyển dữ liệu sang mục đích mới.
- Cho phép nhân sự vendor truy cập hỗ trợ, thay đổi quyền admin hoặc mở chức năng export.
- Thay đổi thời hạn lưu, chính sách backup, kết thúc hợp đồng hoặc phát sinh sự cố.
- Di chuyển dữ liệu tới môi trường kiểm thử, phân tích hoặc đưa vào dịch vụ AI.

Nên liên kết thay đổi kỹ thuật (ticket, cấu hình tích hợp, thay đổi quyền) với record inventory. Một danh sách vendor chỉ cập nhật mỗi năm sẽ khó phát hiện các đường dữ liệu mới phát sinh giữa các kỳ rà soát.

## 12. Cách đo chất lượng kiểm kê processor

Không chỉ đếm số vendor. Một inventory hữu ích phải có **độ phủ**, **tính đúng**, **truy vết** và **khả năng hành động**:

| Chỉ số | Cách đánh giá |
| --- | --- |
| Độ phủ hoạt động xử lý | Tỷ lệ hoạt động có chủ sở hữu, purpose, controller/processor và luồng dữ liệu được ghi nhận |
| Độ phủ subprocessor | Tỷ lệ luồng có danh sách bên xử lý tiếp theo và trạng thái xác minh |
| Chất lượng phân loại | Tỷ lệ tài sản truyền tới processor có danh mục dữ liệu và nhãn nhạy cảm rõ ràng |
| Độ phủ vòng đời | Tỷ lệ hoạt động có retention policy, sự kiện kết thúc, cơ chế trả/xóa và owner |
| Độ phủ kiểm soát kỹ thuật | Tỷ lệ luồng được kiểm tra quyền, bảo vệ log, hạn chế export và bảo vệ backup/test |
| Độ trễ cập nhật | Thời gian từ khi tích hợp/địa điểm/subprocessor thay đổi đến khi inventory được cập nhật |
| Bằng chứng xóa | Tỷ lệ yêu cầu xóa hoàn tất có xác nhận phù hợp với phạm vi và nghĩa vụ |
| Sai lệch phát hiện | Số processor/tích hợp chưa được phê duyệt, dữ liệu gửi quá phạm vi hoặc nhãn không khớp |

Chỉ số là công cụ quản trị, không phải lý do để ghi “đầy đủ” khi thông tin còn chưa được kiểm chứng. Có thể dùng các trạng thái `DISCOVERED`, `PENDING_REVIEW`, `APPROVED`, `SUSPENDED`, `OFFBOARDED` cho **tình trạng đánh giá**, tách biệt với nhãn phân loại dữ liệu.

## 13. Các lỗi thường gặp khi kiểm kê data processor

1. **Gán processor cho mọi vendor:** nhà cung cấp có thể là controller độc lập hoặc giữ vai trò khác ở từng hoạt động. Phải xem mục đích và quyền quyết định thực tế.
2. **Chỉ ghi tên công ty, bỏ hoạt động xử lý:** không xác định được vendor nhận loại dữ liệu nào, tại sao nhận và được làm gì.
3. **Bỏ qua subprocessor:** dữ liệu đã đi tiếp tới OCR, lưu trữ, hỗ trợ khách hàng, phân tích hoặc công cụ AI mà inventory không có.
4. **Nhìn vào giao diện sản phẩm để kết luận dữ liệu đã xóa:** bỏ sót cache, file tạm, log, backup, hàng đợi lỗi và chỉ mục.
5. **Coi masking trên UI là bảo vệ dữ liệu trong mọi luồng:** raw payload có thể đã gửi trọn vẹn tới processor từ trước.
6. **Sao chép production sang test/staging không kiểm soát:** môi trường phụ có quyền rộng hơn hoặc retention không rõ.
7. **Dùng nhãn phân loại thay cho quyền truy cập:** cùng nhãn `CONFIDENTIAL` vẫn cần giới hạn theo nhiệm vụ, tenant, mục đích và người nhận.
8. **Tin quảng cáo của nhà cung cấp như bằng chứng triển khai:** cần kiểm tra cấu hình, hợp đồng, đầu vào/đầu ra và luồng cụ thể.
9. **Không tái đánh giá khi mục đích hoặc công nghệ thay đổi:** một tích hợp dùng để hỗ trợ ticket có thể bị mở rộng sang huấn luyện mô hình hoặc quảng cáo mà chưa được rà soát.
10. **Lưu dữ liệu thật trong inventory:** tạo thêm kho tập trung nhạy cảm không cần thiết, tăng rủi ro và chi phí quản trị.

## 14. Bài thực hành

Một công ty vận hành ứng dụng bán hàng có các hoạt động sau:

- **A.** Dùng dịch vụ email để gửi thông báo giao hàng; bên nhận chỉ cần email, mẫu nội dung và mã theo dõi.
- **B.** Dùng nền tảng hỗ trợ bên ngoài để xử lý ticket; nền tảng gọi một dịch vụ OCR để đọc ảnh giấy tờ định danh do khách hàng gửi.
- **C.** Dùng công cụ phân tích lỗi của bên thứ ba; log hiện chứa token và nguyên văn request body.
- **D.** Một nhóm phát triển sao chép database production chứa hồ sơ khách hàng sang môi trường test trên cloud.
- **E.** Nhà cung cấp ticket thông báo sẽ thay đổi đơn vị lưu trữ backup và khu vực xử lý dữ liệu.

**Yêu cầu:** Hãy xác định hoạt động nào có thể liên quan processor/subprocessor; những thông tin tối thiểu cần điền vào inventory; trường hợp nào cần chặn hoặc điều chỉnh trước khi tiếp tục; và sự kiện nào yêu cầu rà soát lại vai trò, quyền, hợp đồng và cơ chế xóa.

### Gợi ý đáp án

| Hoạt động | Phân tích và hành động |
| --- | --- |
| A | Dịch vụ email có thể là processor nếu gửi theo chỉ dẫn. Ghi mục đích thông báo, dữ liệu tối thiểu, người nhận, retention và cấm tái sử dụng ngoài phạm vi. |
| B | Nền tảng ticket có thể là processor, OCR có thể là subprocessor. Kiểm kê cả ảnh và OCR text, nhãn nhạy cảm, nơi xử lý, quyền, masking, log, subprocessor và xóa bản dẫn xuất. |
| C | Công cụ phân tích lỗi có thể là processor theo mục đích dịch vụ. Chặn/chỉnh cấu hình gửi secret và request body nhạy cảm, lọc log tại nguồn, rà soát dữ liệu đã gửi và kiểm soát retention. |
| D | Xác định đơn vị cloud và vai trò theo hoạt động, đồng thời rà soát môi trường test. Ưu tiên synthetic data; không tiếp tục sao chép dữ liệu thật không cần thiết hoặc vượt quyền. |
| E | Xem xét thay đổi subprocessor, vùng xử lý, nơi backup, hợp đồng, điều kiện chia sẻ, quyền truy cập và khả năng xóa trước khi chấp thuận trong phạm vi áp dụng. |

**Câu hỏi mở rộng:** Nếu doanh nghiệp xóa ticket của khách hàng trong ứng dụng gốc, có thể đánh dấu yêu cầu xóa hoàn tất ngay không? **Chưa chắc.** Cần đối chiếu phạm vi chính sách với bản OCR, file đính kèm, cache, log, backup, nền tảng ticket và các subprocessors. Trạng thái hoàn tất chỉ nên ghi khi những bước bắt buộc và bằng chứng tương ứng đã được đáp ứng; các ngoại lệ lưu giữ hợp lệ phải được ghi rõ.

## Ghi nhớ

**Data processor là vai trò của bên xử lý dữ liệu thay mặt controller trong một hoạt động cụ thể.** Muốn quản trị đúng, data inventory phải kết nối **mục đích → chủ thể chịu trách nhiệm → loại dữ liệu/nhãn → luồng hệ thống/processor/subprocessor → quyền và kiểm soát → retention/trả/xóa**. Nhờ đó, chính sách phân loại và tối thiểu hóa được thực thi cả trong dịch vụ bên ngoài, log, bản sao, dữ liệu kiểm thử, backup và các luồng AI, thay vì chỉ tồn tại trên hệ thống nguồn.
