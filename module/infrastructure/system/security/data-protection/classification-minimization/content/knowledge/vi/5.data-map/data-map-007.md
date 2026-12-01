# Điểm xuất dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa **điểm xuất dữ liệu (data egress point / data output point)** trên bản đồ luồng dữ liệu và phân biệt điểm xuất với nguồn, đích, kênh truyền, điểm thu thập và bản sao.
- Nhận diện các điểm xuất qua API, giao diện, email, webhook, tải xuống, dữ liệu phân tích, log, backup, hệ thống kiểm thử, dịch vụ bên thứ ba và ứng dụng AI.
- Lập **data map** có thể kiểm tra được: dữ liệu nào rời khỏi ranh giới nào, vì mục đích gì, theo quyền nào, đến ai, ở đâu và tồn tại bao lâu.
- Thiết kế lớp kiểm soát dựa trên phân loại, giới hạn mục đích, tối thiểu hóa, masking/redaction, phê duyệt xuất dữ liệu và khả năng thu hồi.
- Kiểm thử việc phát hiện, chặn, giám sát và xử lý các điểm xuất thiếu chủ sở hữu, thiếu nhãn hoặc phát sinh ngoài luồng được duyệt.

Bài thuộc chương **Data map** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu của mô-đun là xây dựng chính sách phân loại và tối thiểu hóa dữ liệu trong toàn bộ vòng đời: từ kiểm kê, gắn nhãn và xác định mục đích đến kiểm soát chia sẻ, bảo vệ log, bản sao, dữ liệu kiểm thử, retention và xóa dữ liệu. Bản đồ **điểm xuất** kết nối các yêu cầu đó với nơi dữ liệu thực sự được sử dụng hoặc chuyển đi.

## 1. Điểm xuất dữ liệu là gì?

**Điểm xuất dữ liệu** là vị trí logic hoặc vật lý mà tại đó một luồng dữ liệu **rời khỏi phạm vi đang được quản lý** để tới người dùng, hệ thống, kho lưu trữ, miền tin cậy hoặc tổ chức nhận khác. Điểm xuất có thể nằm ở API trả response, nút tải file, hàng đợi sự kiện, tác vụ ETL, webhook gửi sang đối tác hoặc bộ thu thập log.

Không phải mọi điểm xuất đều là việc truyền dữ liệu ra Internet, và không phải mọi hành động xuất đều trái phép. Một dịch vụ nội bộ gửi bản ghi chứa thông tin khách hàng sang hệ thống monitoring có quyền truy cập rộng hơn cũng tạo ra **ranh giới cần kiểm soát**. Ngược lại, gửi dữ liệu cho một processor theo hợp đồng và đúng mục đích có thể là luồng hợp lệ nhưng vẫn cần được ghi nhận, giảm dữ liệu và bảo vệ.

Một điểm xuất trên data map nên trả lời đủ sáu câu hỏi:

1. **Cái gì** được xuất: loại dữ liệu, trường dữ liệu, nội dung phi cấu trúc, nhãn nhạy cảm và dữ liệu dẫn xuất?
2. **Từ đâu**: hệ thống nguồn, bảng, object, tài liệu, tenant hoặc workload nào?
3. **Qua đâu**: API endpoint, giao diện, sự kiện, công việc batch, SDK, email, object URL, kênh log...?
4. **Đến ai và đâu**: người nhận, ứng dụng, vendor/processor/subprocessor, môi trường hoặc khu vực xử lý nào?
5. **Vì sao và theo quyền nào**: mục đích được duyệt, hành động, vai trò, quan hệ hồ sơ, điều kiện và phê duyệt?
6. **Điều gì xảy ra sau đó**: có lưu thành bản sao, tạo chỉ mục, ghi log, chuyển tiếp, retention và xóa thế nào?

### Phân biệt các khái niệm trong data map

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Nguồn dữ liệu (source)** | Dữ liệu xuất phát từ tài sản nào? | Cơ sở dữ liệu đơn hàng, kho file đính kèm |
| **Điểm xuất (egress point)** | Điểm nào thực hiện đưa dữ liệu vượt qua ranh giới? | `GET /reports/export`, webhook `order.updated` |
| **Kênh truyền (channel)** | Dữ liệu đi bằng cơ chế nào? | HTTPS, hàng đợi sự kiện, email, SFTP, file tải về |
| **Đích/bên nhận (destination / recipient)** | Ai hoặc hệ thống nào nhận? | Trình duyệt người dùng, đối tác vận chuyển, kho BI |
| **Ranh giới tin cậy (trust boundary)** | Quyền, chủ thể quản lý hoặc điều kiện bảo vệ thay đổi ở đâu? | Từ ứng dụng sang SaaS của nhà cung cấp |
| **Bản sao/dữ liệu dẫn xuất** | Sau khi tới đích, dữ liệu còn tồn tại ở dạng nào? | CSV, cache, bản OCR, log, backup, chunk |
| **Điểm nhập (ingress point)** | Hệ thống nhận dữ liệu từ đâu? | API nhận callback, upload file; là đầu vào với hệ thống nhận |

Một kết nối thường có **điểm xuất ở phía gửi** và **điểm nhập ở phía nhận**. Hai phía cần được ghi nhận nhất quán, nhưng có thể thuộc các nhóm quản trị, nhãn quyền và hệ thống khác nhau.

## 2. Vì sao phải vẽ điểm xuất trên data map?

Inventory giúp biết **những tài sản dữ liệu đang tồn tại**. Data map bổ sung **đường đi và sự thay đổi phạm vi kiểm soát**. Nếu chỉ biết “có bảng `customers`” hoặc “có nhà cung cấp email”, tổ chức chưa biết những trường khách hàng nào đang được gửi cho nhà cung cấp và liệu bản sao có bị ghi vào log hay không.

Vẽ điểm xuất có thể phát hiện các vấn đề sau:

- Một API cung cấp dữ liệu nhiều hơn giao diện cần, như trả cả ngày sinh và số định danh dù màn hình chỉ hiển thị trạng thái.
- Một thao tác `export CSV` lấy dữ liệu từ toàn bộ tenant, mặc dù người gọi chỉ được phép xem một tập khách hàng.
- Một nền tảng analytics tự động nhận dữ liệu cá nhân trong URL, event property hoặc metadata của SDK.
- Một tác vụ lỗi ghi nguyên request/response, cookie hoặc token sang hệ thống log do bên khác vận hành.
- Một trợ lý AI nhận prompt chứa tài liệu nhạy cảm và đưa thông tin vào dịch vụ hoặc log bên ngoài phạm vi đã phê duyệt.
- Một job backup hay công cụ test tạo bản sao ở tài khoản cloud, vùng dữ liệu hoặc chính sách retention khác hệ thống nguồn.
- Một đường cấp URL truy cập object trực tiếp bỏ qua kiểm soát xuất dữ liệu tại API.

Điểm xuất trở nên đặc biệt quan trọng với dữ liệu có nhãn `CONFIDENTIAL` hoặc `RESTRICTED`: quyền đọc dữ liệu trong hệ thống nguồn **không tự động** là quyền tải bản gốc, gửi bên ngoài hoặc sao chép vào môi trường thử nghiệm.

## 3. Phân loại điểm xuất thường gặp

| Nhóm điểm xuất | Ví dụ cụ thể | Bản chất rủi ro | Dữ liệu/kiểm soát nên ghi nhận |
| --- | --- | --- | --- |
| **Giao diện người dùng** | Màn hình chi tiết, xem ảnh, preview PDF, in, copy | Lộ qua màn hình, cache trình duyệt, nội dung ẩn | Chủ thể được xem, masking, phân quyền mức trường, session |
| **API đồng bộ** | REST/GraphQL response, endpoint tải attachment | Bị trả thêm trường, IDOR/BOLA, sai tenant, thiếu phân quyền hành động | Schema trả ra, trường, resource owner, authz, rate limit |
| **Xuất file** | CSV, Excel, PDF, ZIP, report download | Lượng lớn dữ liệu, tồn tại ngoài hệ thống sau khi tải | Phạm vi lọc, quyền export, giới hạn khối lượng, kiểm toán |
| **Chia sẻ qua URL** | Presigned URL, link công khai, link chia sẻ | URL chuyển tiếp, thời hạn quá dài, thiếu khả năng thu hồi | TTL, người nhận, scope, trạng thái quyền, loại dữ liệu |
| **Webhook và event** | `customer.updated`, `order.shipped` | Event có payload dư, đích không xác minh, retry lưu bản sao | Event schema, consumer, chữ ký/xác thực, hàng đợi lỗi |
| **Batch/ETL/CDC** | Đồng bộ data warehouse, object storage, SFTP | Chuyển khối lượng lớn, dữ liệu thay đổi, lịch trình kín | Job owner, tập dữ liệu, điều kiện lọc, region, bản sao |
| **Email, chat, thông báo** | Gửi hóa đơn, báo cáo, file đính kèm cho đối tác | Sai người nhận, chuyển tiếp, giữ bản trong hộp thư | Recipient, template, attachment policy, mục đích |
| **SDK và telemetry** | Analytics, monitoring, crash reporter | URL/query/body chứa định danh/secret ngoài dự kiến | Allowlist thuộc tính, sanitization, chính sách log |
| **Dịch vụ AI/OCR/ASR** | Prompt, ảnh scan, transcript, embedding API | Nội dung nhạy cảm tới provider, kết quả dẫn xuất, log | Purpose, dữ liệu tối thiểu, điều kiện sử dụng/retention |
| **Backup, restore, DR** | Bản sao liên vùng, snapshot, gói sao lưu tải xuống | Quyền hoặc vùng lưu khác nguồn, lưu lâu hơn cần thiết | Chính sách backup, restore rights, encryption, xóa |
| **Test/staging/support** | Seed dữ liệu, bản dump, truy cập hỗ trợ vendor | Production data tại môi trường ít kiểm soát | Dữ liệu synthetic, pseudonymization, quyền truy cập |
| **Chia sẻ qua con người** | Chụp màn hình, copy/paste, gửi file thủ công | Khó thu hồi và theo dõi sau khi rời hệ thống | Chính sách sử dụng, giới hạn export, đào tạo và giám sát |

Một hệ thống có thể có **nhiều điểm xuất cho cùng một tài sản**. Ví dụ tài liệu định danh có thể đi qua endpoint download, OCR, công cụ hỗ trợ, cache bản xem trước, audit log và gói backup; kiểm soát chỉ một trong các đường đó chưa đủ.

## 4. Ranh giới tin cậy: cách xác định một điểm xuất có cần kiểm soát riêng

Hãy phân chia data map thành những vùng có người quản trị, người nhận, quyền truy cập và cam kết bảo vệ khác nhau:

- **Thiết bị và phiên người dùng** so với ứng dụng phía máy chủ.
- **Ứng dụng giao dịch** so với hệ thống phân tích, monitoring hoặc kho backup.
- **Tenant A** so với **Tenant B**, dù cùng một hệ thống vật lý.
- **Môi trường production** so với staging/test, tài khoản phát triển hoặc máy cá nhân.
- **Doanh nghiệp** so với processor, subprocessor, đối tác độc lập và khách hàng.
- **Khu vực lưu trữ/xử lý** được phê duyệt so với khu vực hoặc tổ chức quản trị khác.

Một thay đổi về ranh giới có thể đòi hỏi **quyết định chính sách riêng**, ngay cả khi truyền dữ liệu qua kết nối nội bộ đã mã hóa. Mã hóa bảo vệ quá trình truyền nhưng không giải quyết liệu bên nhận **được phép nhận dữ liệu đó** hay được lưu trong bao lâu.

### Sơ đồ dòng dữ liệu minh họa

```mermaid
flowchart LR
  U["Khách hàng"] -->|Upload| API["Cổng hỗ trợ"]
  API --> STORE["Kho ticket và attachment"]
  STORE -->|1. Response / preview| AG["Nhân viên hỗ trợ"]
  STORE -->|2. OCR request| OCR["Dịch vụ OCR bên ngoài"]
  OCR -->|Trả văn bản| STORE
  STORE -->|3. Event status| PARTNER["Đối tác liên quan"]
  STORE -->|4. Telemetry| LOG["Nền tảng monitoring"]
  STORE -->|5. Backup| BAK["Kho sao lưu"]
  STORE -->|6. Export| REP["Báo cáo nội bộ"]
  STORE -->|7. Retrieval| RAG["Chỉ mục tìm kiếm / AI"]
  style STORE fill:#e7f0ff,stroke:#64748b
```

Các đường 1–7 là **điểm xuất riêng biệt** để kiểm kê, dù cùng đọc một nguồn. Mỗi đường có người nhận, mục đích, dữ liệu tối thiểu và thời hạn lưu khác nhau. Đường đưa dữ liệu vào OCR có thể hợp lệ cho xác minh tài liệu nhưng không hợp lệ cho mục đích huấn luyện mô hình. Đường gửi event tới đối tác có thể chỉ cần trạng thái xử lý mà không cần nội dung attachment.

## 5. Quy trình xác định và lập bản đồ điểm xuất

### Bước 1 — Xác định hệ thống, dữ liệu nguồn và phạm vi

Bắt đầu từ business flow, chẳng hạn “tiếp nhận yêu cầu hỗ trợ”, “giao hàng”, “tạo báo cáo”, “khôi phục sự cố”. Liệt kê tài sản dữ liệu đã kiểm kê: bảng, collection, file, email, object storage, ticket, hệ thống chat, telemetry, kho backup, chỉ mục tìm kiếm và dữ liệu dẫn xuất.

Với từng tài sản, ghi owner, người chịu trách nhiệm bảo vệ, tenant, loại dữ liệu và **nhãn phân loại** theo chính sách tổ chức. Nếu chưa phân loại, đánh dấu trạng thái cần rà soát; không gán nhãn thấp chỉ vì công cụ không phát hiện nội dung nhạy cảm.

### Bước 2 — Tìm các đường có thể xuất dữ liệu

Duyệt theo hành vi thực tế thay vì chỉ danh sách cổng mạng:

1. **Người dùng:** màn hình, menu export, API, link chia sẻ, download, print, bản xem trước.
2. **Ứng dụng:** webhook, event, queue, HTTP client, email, SDK analytics, gọi dịch vụ AI, tệp tạm, batch.
3. **Hạ tầng:** object replication, backup, snapshot, monitoring, error reporting, CI/CD và hệ thống hỗ trợ vận hành.
4. **Tích hợp bên thứ ba:** đối tác, processor/subprocessor, tool support, các kết nối tự động hoặc thủ công.

Đối chiếu mô tả kiến trúc với cấu hình đang hoạt động: route API, danh sách subscription, lịch job, bảng quyền bucket, mẫu email, kết nối tích hợp, cấu hình log, quy trình vận hành và danh sách vendor. Không cần truy cập dữ liệu cá nhân thật để kiểm kê; ưu tiên metadata, hợp đồng, schema và mẫu dữ liệu giả.

### Bước 3 — Xác định dữ liệu thực sự rời đi

Với mỗi đường, ghi chi tiết **trường và nhóm nội dung** thay vì chỉ tên bảng. Ví dụ API trả:

```json
{
  "case_id": "CASE-123",
  "status": "VERIFIED",
  "customer_name": "Nguoi Dung Mau",
  "identity_number": "[FAKE-ID-FOR-TEST]"
}
```

Nếu UI chỉ cần `case_id` và `status`, việc xuất `customer_name` và `identity_number` là dấu hiệu thu thập/chia sẻ **vượt mục đích của response**, dù thông tin vẫn nằm trong JSON mà người dùng không nhìn thấy.

Đối với PDF/ảnh/email, phải xét text layer, file đính kèm, metadata, thumbnail, comment và dữ liệu OCR. Đối với event, kiểm tra payload và header; đối với log, kiểm tra cả URL, query parameter, exception message và context/tracing attributes.

### Bước 4 — Gắn mục đích, người nhận và quyền

Xác định **mục đích được phê duyệt** của lần xuất và người nhận hợp lệ. Một mục đích có thể cho phép gửi dữ liệu tối thiểu cho đối tác vận chuyển nhưng cấm gửi cùng dữ liệu cho marketing. Tên vai trò như `admin` không tự động hợp thức hóa mọi thao tác export.

Liên kết quyết định truy cập với subject, resource, action, context và purpose. Với luồng tự động, tài khoản dịch vụ/batch cũng phải có danh tính và quyền độc lập. Với processor/subprocessor, ghi rõ bên nhận thực sự và giới hạn chỉ dẫn xử lý; không coi mọi vendor là processor nếu họ tự quyết định mục đích riêng.

### Bước 5 — Đánh dấu ranh giới và kết quả sau khi xuất

Chỉ ra ranh giới có thay đổi: công ty → vendor, production → staging, server → client, tenant → tenant, hệ thống nguồn → log. Ghi kênh truyền, vị trí xử lý dự kiến và **tài sản mới ở đích**: CSV tải xuống, bản sao trong SaaS, log, bản OCR, index, cache, file backup.

Mỗi tài sản dẫn xuất cần được xem xét nhãn, quyền, retention và xóa. Bản tóm tắt không tự động ít nhạy cảm hơn bản gốc; embedding không tự động trở thành dữ liệu ẩn danh; masking trên màn hình không bảo vệ bản gốc đã được gửi nguyên vẹn qua API.

### Bước 6 — Đối chiếu chính sách và ghi biện pháp kiểm soát

Chọn cách xử lý thích hợp: loại bỏ dữ liệu thừa, masking/redaction tại nguồn, giới hạn vai trò và scope, giới hạn người nhận, phê duyệt riêng cho xuất file, khóa direct object access, lọc event, cấu hình log hoặc chặn hoàn toàn luồng chưa được phép.

Ghi trạng thái `DISCOVERED`, `REVIEW_REQUIRED`, `APPROVED`, `DISABLED` hoặc tương đương cho việc đánh giá **điểm xuất**. Đây là trạng thái quản trị, **không phải mức phân loại dữ liệu**. Tránh coi “đã có sơ đồ” đồng nghĩa “đã kiểm soát”.

## 6. Mẫu bản ghi điểm xuất trong data map

Một bản ghi cần đủ cụ thể để người khác có thể tìm đúng luồng trong code, cấu hình hoặc hệ thống vận hành:

| Nhóm thông tin | Trường đề xuất | Ví dụ |
| --- | --- | --- |
| Định danh | `egress_id`, `name`, `owner`, `environment` | `EG-CASE-EXPORT-01`, production |
| Nguồn | `source_system`, `source_asset`, `source_owner`, `tenant_scope` | Ticket service, attachment store |
| Kích hoạt | `trigger`, `frequency`, `request_action` | Người dùng tải xuống, mỗi yêu cầu |
| Kênh và ranh giới | `channel`, `endpoint_or_job`, `trust_boundary` | HTTPS, `POST /cases/{id}/export`, server → client |
| Bên nhận | `destination`, `recipient_type`, `processor_id`, `region` | Trình duyệt nhân viên; nếu là vendor thì ghi bên nhận |
| Dữ liệu | `data_categories`, `fields`, `classification`, `derived_assets` | Trạng thái, tên khách hàng; `CONFIDENTIAL` |
| Cơ sở xử lý | `purpose`, `allowed_actions`, `approval_ref` | Xử lý yêu cầu, xem bản masking |
| Bảo vệ | `authz_policy`, `transformations`, `transport_security`, `rate_or_volume_limit` | Scope theo ticket, redaction |
| Vòng đời | `destination_retention_ref`, `copies`, `deletion_path` | Quy tắc lưu bản export; giới hạn sao lưu |
| Kiểm chứng | `review_status`, `last_verified`, `evidence_ref`, `risk_owner` | Đã duyệt và có testcase/evidence |

Ví dụ YAML giả lập dưới đây chỉ là **schema minh họa**; tên trường không phải cấu hình chuẩn của một sản phẩm bảo mật cụ thể:

```yaml
egress_id: EG-SUPPORT-ID-001
name: support-identity-export
owner_team: support-platform
environment: production
source:
  system: ticket-service
  asset: identity-attachment
  tenant_scope: ticket-tenant
data:
  categories:
    - identity_document_image
    - extracted_identity_text
  classification: RESTRICTED
  subject_type: customer
channel:
  type: https_download
  endpoint: "POST /cases/{caseId}/identity/export"
  boundary: "service-to-authorized-user-device"
destination:
  type: authorized_user
  organization_scope: internal
purpose: identity_verification
authorized_action: export_original
requirements:
  authenticated: true
  matching_tenant: true
  assigned_case: true
  role: authorized_identity_reviewer
  mfa_verified: true
  approval_required: true
transformation:
  output_variant: original_only_when_approved
  default_view: masked
controls:
  direct_object_access: deny
  audit_metadata_only: true
  link_expires: "short_lived_per_policy"
  encrypt_in_transit: true
retention:
  export_policy_ref: support-export-retention
  source_policy_ref: support-identity-retention
review:
  status: REVIEW_REQUIRED
  evidence_ref: "security-review/EG-SUPPORT-ID-001"
```

Giá trị `REVIEW_REQUIRED` có chủ ý: bản ghi mẫu chưa chứng minh hệ thống thực sự có đủ điều kiện xuất. Không tự suy ra `link_expires: short_lived_per_policy` đã được thực thi, cũng không suy ra một thời hạn retention cụ thể từ tên policy. Trong triển khai cần đối chiếu cấu hình, log đã làm sạch, kiểm thử quyền và xác nhận của chủ sở hữu.

## 7. Xây dựng ma trận điểm xuất theo nhãn dữ liệu

Giả sử tổ chức dùng bốn nhãn ví dụ `PUBLIC`, `INTERNAL`, `CONFIDENTIAL` và `RESTRICTED`. Cách gán và quyền cụ thể phải theo chính sách được phê duyệt.

| Hành động/đường xuất | `PUBLIC` | `INTERNAL` | `CONFIDENTIAL` | `RESTRICTED` |
| --- | --- | --- | --- | --- |
| Hiển thị trên giao diện | Bản đã duyệt phát hành | Xác thực và quyền công việc | Người có nhiệm vụ, cân nhắc masking | Bản masking mặc định, kiểm soát chặt bản gốc |
| Gửi qua API nội bộ | Kiểm soát schema và tính toàn vẹn | Đúng service scope | Tối thiểu trường, quyền theo tài nguyên | Kiểm tra mục đích và quyền riêng của dịch vụ |
| Xuất CSV/PDF/ZIP | Chỉ dữ liệu đã phát hành | Giới hạn phạm vi người xuất | Quyền export riêng, giám sát khối lượng | Chỉ ngoại lệ được phê duyệt, kiểm soát người nhận |
| Gửi vendor/processor | Đúng bản và mục đích | Thẩm định bên nhận thích hợp | Đánh giá hợp đồng, nhãn, vùng xử lý, retention | Xác minh rõ phạm vi, mục đích, an toàn và các điều kiện cao hơn |
| Log/monitoring | Tránh dữ liệu thừa | Không tự động log toàn payload | Loại bỏ nội dung/định danh không cần thiết | Không log bí mật hoặc tài liệu gốc |
| AI/OCR/ASR bên ngoài | Theo mục đích đã duyệt | Kiểm tra điều kiện cung cấp dịch vụ | Giảm dữ liệu, đánh giá việc sử dụng và lưu giữ | Luồng đặc biệt theo chính sách, chỉ dữ liệu thật sự cần |
| Backup/test | Theo yêu cầu vận hành | Phân quyền và retention | Backup có bảo vệ; test dùng dữ liệu tổng hợp | Kiểm soát restore, ưu tiên synthetic cho test |

**Đây là bảng tham khảo để đặt câu hỏi, không phải policy mặc định áp cho tất cả hệ thống.** Một tổ chức có thể cấm hoàn toàn xuất `RESTRICTED` ra bên ngoài; tổ chức khác cho phép theo quy trình đặc thù. Mức nhãn chỉ là một thuộc tính đầu vào cùng vai trò, tenant, quan hệ công việc, action, purpose, destination và ngữ cảnh.

Khi có nhiều mức nhạy cảm trong cùng tài liệu/gói, phải bảo vệ **toàn gói** phù hợp nội dung nhạy cảm nhất mà người nhận sẽ thấy. Muốn chia sẻ bản ít nhạy cảm, tạo một bản đã loại bỏ thật sự nội dung dư thừa, kiểm tra lớp dữ liệu ẩn và cấp nhãn/quyền độc lập cho **bản xuất**; không hạ nhãn bản gốc.

## 8. Đặt kiểm soát ở đâu trên đường xuất?

Một thiết kế đáng tin cậy đặt kiểm tra **trước khi byte dữ liệu đi qua ranh giới**, đồng thời có kiểm soát tại đích khi cần:

```mermaid
flowchart TD
  R["Yêu cầu xuất / event / batch"] --> ID["Xác thực subject và đích nhận"]
  ID --> RES["Xác định nguồn, tenant, nhãn và mục đích"]
  RES --> POL{"Policy cho phép kênh, action, đích, dữ liệu?"}
  POL -- "Không hoặc thiếu thông tin" --> DENY["Deny / yêu cầu rà soát"]
  POL -- "Có" --> MIN["Giảm trường và nội dung theo purpose"]
  MIN --> MASK["Masking / redaction / tokenization nếu cần"]
  MASK --> VAL["Kiểm tra payload cuối, scope và giới hạn khối lượng"]
  VAL --> E["Egress point được quản lý"]
  E --> DEST["Đích nhận được phép"]
  E --> AUD["Audit tối thiểu, tránh payload nhạy cảm"]
  DEST --> RET["Retention / quyền / xóa dữ liệu dẫn xuất"]
```

Chú ý các khác biệt:

- **Authentication** xác nhận chủ thể; **authorization** xác định chủ thể đó được phép xuất tài nguyên này bằng hành động này. Đăng nhập thành công chưa đủ.
- **Data minimization** bỏ những trường không cần. **Masking** che giá trị khi hiển thị; **redaction** loại bỏ nội dung khỏi bản xuất nếu cần. Nếu hệ thống gửi toàn bộ dữ liệu cho bên nhận rồi chỉ che trên UI của họ, ranh giới xuất đã đi qua khi dữ liệu gốc còn nguyên.
- **Encryption in transit** giảm nguy cơ bị đọc trộm trên đường truyền nhưng không hợp thức hóa việc gửi sai người, sai mục đích hoặc lưu quá lâu.
- **DLP/content inspection** có thể phát hiện dấu hiệu nhạy cảm nhưng vẫn có false positive/false negative. Lỗi OCR, PDF không parse được hoặc metadata thiếu phải dẫn đến kiểm tra bổ sung thay vì tự động cho phép xuất mức thấp.
- **Rate limit/quota** giúp hạn chế tải số lượng lớn nhưng không thay thế phân quyền. Một request lấy một hồ sơ sai quyền vẫn là vấn đề.
- **Audit** ghi ai, khi nào, tài sản nào, hành động nào, policy version, quyết định và kênh; không ghi nguyên văn secret hoặc hồ sơ vào log.

### Điểm thực thi trong kiến trúc

Ở API và download, đặt **Policy Enforcement Point (PEP)** ở tầng thực sự phục vụ nội dung, đối chiếu quyết định với policy và thuộc tính từ nguồn tin cậy. Ở message bus, kiểm soát producer, schema, topic/consumer, đồng thời lọc payload ngay trước publish. Ở batch, kiểm soát quyền service account, danh sách đích và bộ lọc tập dữ liệu. Ở object storage, ngăn truy cập trực tiếp vượt API; signed URL phải có phạm vi và thời hạn phù hợp, không xem URL là quyền vĩnh viễn.

Không tin `classification`, `tenant_id`, `purpose` hay `approved=true` do client tự khai. Những thuộc tính quyết định quyền phải được lấy hoặc xác minh từ nguồn có thẩm quyền: IAM, danh mục phân loại, workflow phê duyệt, hồ sơ người phụ trách và tài nguyên hiện tại.

### Pseudocode minh họa ở cổng xuất

```python
# Pseudocode minh họa, không phải triển khai production.
def prepare_egress(request, identity, resource, policy):
    if not identity.authenticated:
        return deny("UNAUTHENTICATED")

    # Nhãn, owner và tenant được tải từ nguồn dữ liệu đáng tin cậy.
    labels = catalog.get_classification(resource.id)
    if labels is None or labels.review_pending:
        return deny("CLASSIFICATION_REQUIRED")

    if not access_control.permit(
        subject=identity,
        resource=resource,
        action=request.action,
        purpose=request.workflow_purpose,
        destination=request.destination_id,
    ):
        return deny("EGRESS_NOT_AUTHORIZED")

    allowed_fields = policy.fields_for(
        resource=resource,
        action=request.action,
        destination=request.destination_id,
    )
    payload = select_fields(resource, allowed_fields)
    payload = apply_redaction_or_masking(payload, policy)

    if not validate_payload_and_scope(payload, request, policy):
        return deny("PAYLOAD_POLICY_VIOLATION")

    audit.record(
        actor_id=identity.id,
        resource_id=resource.id,
        action=request.action,
        destination_id=request.destination_id,
        policy_version=policy.version,
        result="ALLOW",
        # Không ghi payload vào audit.
    )
    return send_to_approved_destination(payload, request.destination_id)
```

Luồng trên chỉ mô tả thứ tự kiểm soát. Hệ thống thật cần xử lý cấp quyền theo quan hệ/tài khoản, thay đổi nhãn giữa lúc kiểm tra và lúc gửi (TOCTOU), retry, idempotency, dữ liệu stream lớn, phê duyệt riêng khi xuất, kiểm soát lỗi của hệ thống audit và việc thu hồi quyền.

## 9. Ví dụ xuyên suốt: xuất dữ liệu trong quy trình hỗ trợ khách hàng

Một công ty cho phép khách hàng gửi ticket thay đổi hợp đồng. Ticket có mã yêu cầu, trạng thái xử lý và đôi khi chứa ảnh giấy tờ định danh. Nhãn ví dụ: trạng thái ticket là `INTERNAL`, hợp đồng chưa công bố là `CONFIDENTIAL`, ảnh giấy tờ định danh là `RESTRICTED`. Hệ thống có nhân viên hỗ trợ, người phê duyệt định danh, nhà cung cấp OCR và đối tác nhận kết quả xử lý.

### Bản đồ điểm xuất được đề xuất

| Điểm xuất | Dữ liệu thực sự cần | Đích | Kiểm soát và retention |
| --- | --- | --- | --- |
| `EG-01`: giao diện xem ticket | Mã ticket, trạng thái, thông tin cần cho nhiệm vụ | Nhân viên được phân công | Kiểm tra tenant/case, masking trường định danh, không xuất raw |
| `EG-02`: OCR request | Chỉ trang/vùng tài liệu cần OCR khi mục đích cho phép | Dịch vụ OCR được duyệt | Xác nhận processor, nơi xử lý, mục đích, giữ/xóa input và output |
| `EG-03`: API trả kết quả xác minh | Mã yêu cầu, kết quả hoặc trạng thái cần thiết | Đối tác có quyền | Không gửi ảnh, OCR text hoặc toàn bộ ticket |
| `EG-04`: log/trace | Request ID giả danh, mã lỗi, thời gian, kết quả quyết định | Monitoring | Không ghi ảnh, số định danh, token; retention theo chính sách log |
| `EG-05`: xuất bản gốc | File định danh gốc | Người rà soát được ủy quyền | Quyền `export_original` riêng, MFA/phê duyệt nếu policy yêu cầu |
| `EG-06`: báo cáo nội bộ | Số lượng hồ sơ theo trạng thái, dữ liệu tổng hợp | Kho BI | Ưu tiên thống kê tổng hợp, hạn chế khả năng tái định danh |
| `EG-07`: backup | Tài sản cần phục hồi | Kho backup được kiểm soát | Mã hóa, quyền restore, khu vực, retention và quy trình xóa liên quan |

Trong `EG-03`, đối tác cần biết yêu cầu đã xác minh hay chưa. Không có lý do nghiệp vụ để họ nhận ảnh định danh, nên cổng xuất phải tạo response **chỉ gồm dữ liệu tối thiểu**. Nếu bên nhận cần bổ sung thông tin, phải đánh giá lại mục đích và quyền trước khi mở rộng payload.

Một response minh họa:

```json
{
  "case_id": "CASE-123",
  "identity_verification_status": "VERIFIED"
}
```

Không nên vô tình gửi kèm đối tượng `customer` đầy đủ rồi kỳ vọng đối tác “chỉ sử dụng hai trường”. Việc chọn trường phải xảy ra **trước điểm xuất**.

### Tình huống lỗi cần nhận diện

- Nhân viên có thể xem bản masking nhưng endpoint export khác cho phép lấy file gốc: **thiếu phân quyền theo hành động**.
- Hệ thống OCR được duyệt nhưng log request chứa base64 của toàn bộ ảnh: **phát sinh điểm xuất thứ hai** tới monitoring.
- Một đường tải file trả URL có hiệu lực dài và có thể chuyển tiếp: **điểm xuất có khả năng chia sẻ ngoài phạm vi**.
- Đối tác nhận event bao gồm object `customer` đầy đủ: **dữ liệu dư thừa trong hợp đồng schema**.
- Nhân viên rời nhiệm vụ nhưng link tải đã phát trước vẫn hoạt động: **thiếu thu hồi quyền hoặc ràng buộc thời điểm sử dụng**.
- Đã xóa ticket nhưng bản OCR, cache, backup và báo cáo xuất ra còn tồn tại: **thiếu bản đồ dữ liệu dẫn xuất/vòng đời**.

## 10. Kiểm kê và kiểm chứng điểm xuất thực tế

Data map dễ lỗi thời khi code và tích hợp thay đổi. Cần kết hợp **khảo sát thiết kế** với **bằng chứng vận hành**, không suy diễn từ một chiều.

### Những nguồn bằng chứng hữu ích

| Nguồn | Có thể phát hiện | Giới hạn |
| --- | --- | --- |
| Danh mục API, route, OpenAPI/GraphQL schema | Endpoint đọc, download, export, dữ liệu trả về theo hợp đồng | Schema không bảo đảm response thực tế không thêm field |
| Cấu hình job, event bus và topic | Tác vụ batch, CDC, consumer, webhook, retry | Payload thực tế cần kiểm chứng riêng |
| Cấu hình cloud/storage | Replication, bucket sharing, presigned access, snapshot | Không cho biết mọi mục đích nghiệp vụ |
| Egress gateway/proxy, network flow | Kết nối tới đích và dịch vụ bên ngoài | TLS có thể che nội dung; IP/destination không đủ xác định dữ liệu |
| Log đã giảm dữ liệu, audit | Ai xuất, lúc nào, action, tài nguyên và policy version | Cần tránh ghi chính dữ liệu nhạy cảm đang kiểm kê |
| Vendor/processor register và hợp đồng | Bên nhận, phạm vi cam kết, subprocessor, region | Danh mục hợp đồng có thể chậm hơn tích hợp thực tế |
| Kiểm thử nghiệp vụ với dữ liệu giả | Schema, field bị lọt, nhãn, quyền, log, retry | Chỉ phản ánh ca thử; cần cập nhật theo thay đổi |

Không thu thập hàng loạt payload nhạy cảm chỉ để “khám phá luồng”. Có thể dùng kiểm tra schema, metadata, mẫu giả và thống kê đã hạn chế dữ liệu; chỉ phân tích nội dung thật khi có mục đích và quyền hợp lệ.

### Tính đầy đủ của bản đồ

Có thể dùng đối chiếu theo hai hướng:

- **Từ tài sản ra ngoài:** với mỗi dataset/file nhạy cảm, truy ra các API, job, consumer, người dùng và nhà cung cấp nhận dữ liệu.
- **Từ kênh về nguồn:** với mỗi route export, event, webhook, backup, SDK và AI request, truy ngược tới asset, nhãn, owner, purpose và retention.

Hai cách phát hiện những trường hợp bỏ sót khác nhau. Ví dụ inventory có tài liệu nhưng thiếu đường xuất qua SDK; hoặc hệ thống có webhook nhưng không ai biết dữ liệu nguồn thuộc nhóm nhạy cảm nào.

## 11. Quản lý bản sao, retention và xóa sau khi xuất

Dữ liệu đã rời hệ thống nguồn có thể tạo những bản tiếp theo: email trong hộp thư người nhận, CSV trên máy tính, object của vendor, transcript/OCR, index, cache, bản tóm tắt, log, snapshot và backup. Data map nên mô tả **dữ liệu sống ở đâu sau khi xuất** và ai quản lý việc kết thúc vòng đời.

| Đích nhận | Vấn đề vòng đời | Hành động quản trị |
| --- | --- | --- |
| Trình duyệt hoặc máy người dùng | File đã tải có thể tồn tại ngoài khả năng thu hồi trực tiếp | Hạn chế xuất, người nhận, phạm vi, thời hạn link và kênh lưu trữ được duyệt |
| Vendor/processor | Bản gốc, log, cache và subprocessor có thể lưu tiếp | Ghi mục đích, retention, chỉ dẫn xóa/trả, bằng chứng theo hợp đồng |
| Email/chat | Đính kèm được lưu, chuyển tiếp, tìm kiếm và backup | Tối thiểu hóa nội dung và người nhận; ưu tiên link có phân quyền khi phù hợp |
| Data warehouse | Đồng bộ liên tục và giữ lịch sử độc lập | Nhãn, quyền theo dataset, retention, cơ chế xóa dữ liệu liên quan |
| Chỉ mục tìm kiếm/AI | Chunk, embedding, bản tóm tắt có thể chứa thông tin nhạy cảm | Liên kết nguồn/nhãn, lọc quyền truy xuất, xóa/cập nhật theo nguồn |
| Log và backup | Dữ liệu có thể tồn tại lâu hơn hệ thống chính | Tránh log nội dung nhạy cảm, mã hóa backup, quyền restore, lịch xử lý theo chính sách |

**Retention không được suy ra từ nhãn một cách máy móc**: nhãn quyết định cường độ bảo vệ, thời hạn lưu còn phụ thuộc mục đích, nghĩa vụ và chính sách áp dụng. Không ghi “đã xóa hết” nếu backup có cơ chế xử lý trì hoãn hoặc bản đã tải ra khỏi hệ thống chưa thể thu hồi; cần ghi rõ phạm vi hoàn thành, ngoại lệ và những giới hạn được phê duyệt.

**Quyền xóa/restore/export** cũng là quyền truy cập cần quản lý. Một tài khoản sao lưu có thể cần đọc dữ liệu để tạo backup, nhưng không vì thế có quyền gửi gói backup cho nhà cung cấp tùy ý.

## 12. Giám sát rủi ro và phản ứng khi phát hiện điểm xuất ngoài kiểm soát

Định nghĩa tiêu chí đánh giá theo **đường xuất cụ thể**:

- **Độ phủ:** tỷ lệ điểm xuất có owner, mục đích, nguồn, nhãn, người nhận, loại hành động và retention.
- **Độ khớp dữ liệu:** lượng/trường dữ liệu thực gửi có vượt schema và phạm vi đã phê duyệt không.
- **Độ phủ thực thi:** tỷ lệ điểm xuất có kiểm tra quyền, lọc payload, audit và giới hạn kênh phù hợp.
- **Cập nhật:** thời gian từ lúc route, SDK, webhook, processor hoặc chính sách thay đổi đến lúc data map được cập nhật.
- **Bất thường:** export khối lượng lớn, chia sẻ ngoài tenant, đích chưa phê duyệt, đường tải trực tiếp hoặc data egress mới phát sinh.
- **Vòng đời:** tỷ lệ điểm xuất có đường xử lý bản sao, retention, trách nhiệm xóa/trả và bằng chứng tương ứng.

Khi phát hiện đường xuất không được duyệt hoặc lộ dữ liệu:

1. **Xác nhận** tài sản, loại dữ liệu, điểm xuất, thời gian, tài khoản và bên nhận bằng metadata/audit đã bảo vệ.
2. **Hạn chế tiếp tục xuất** bằng tắt tích hợp, thu hồi token/link, chặn export hoặc áp policy deny tùy phạm vi ảnh hưởng.
3. **Phối hợp xử lý** theo quy trình sự cố của tổ chức: chủ dữ liệu, security/privacy, owner dịch vụ và nhà cung cấp nếu có.
4. **Đánh giá bản đã đi ra**: nội dung và số lượng, đích nhận, log/backup/chunk liên quan, khả năng thu hồi/xóa và nghĩa vụ áp dụng.
5. **Sửa nguyên nhân**: schema, phân quyền, cấu hình SDK, log sanitizer, default deny hoặc quy trình phê duyệt tích hợp.
6. **Kiểm chứng và cập nhật data map** để nắm tình trạng các điểm xuất còn lại và tránh lỗi lặp lại.

Quy trình cần dùng kênh bảo mật khi truyền chứng cứ. Không đưa nguyên nội dung nhạy cảm vào hệ thống chat hoặc ticket rộng quyền để giải thích sự cố.

## 13. Bộ kiểm thử điểm xuất

Sử dụng tài khoản và dữ liệu kiểm thử giả có nhãn khác nhau. Kiểm cả luồng hợp lệ và luồng phải bị chặn.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người dùng A gọi API export cho tài nguyên thuộc tenant B | **DENY**; không lộ file hoặc metadata nhạy cảm |
| Người xem bản masking gọi trực tiếp URL bản gốc | **DENY** nếu thiếu quyền `export_original` |
| Event chỉ cần trạng thái nhưng payload chứa dữ liệu cá nhân dư | Bị phát hiện trong review/schema/payload validation; chỉ publish bản tối thiểu |
| Thêm field nhạy cảm vào response API sau thay đổi code | Contract/security test phát hiện và yêu cầu cập nhật policy/map |
| File thiếu nhãn hoặc OCR không đọc được | **REVIEW_REQUIRED/DENY** theo luồng an toàn; không tự xuất công khai |
| Gửi log với token hoặc request body chứa hồ sơ | Bộ lọc loại bỏ trước khi tới monitoring; kiểm chứng bằng dữ liệu giả |
| Webhook trỏ đến đích chưa được phê duyệt | Bị từ chối hoặc chuyển rà soát, không gửi dữ liệu thật |
| Một link tải cũ sau khi thu hồi quyền | Không còn truy cập được theo cơ chế thu hồi/chính sách thời hạn |
| AI/RAG truy xuất chunk ngoài quyền người dùng | Không đưa chunk vào prompt; không hiển thị câu trả lời/citation ngoài quyền |
| Backup được phục hồi trong môi trường test | Chỉ theo quyền và quy trình duyệt; bảo vệ như dữ liệu nguồn |
| Báo cáo thống kê chỉ cần số lượng | Không gửi danh sách cá nhân chi tiết sang BI nếu không có mục đích |
| Processor thay subprocessor hoặc vùng xử lý | Tạo yêu cầu rà soát và cập nhật luồng trước khi mở rộng theo chính sách |

Một hệ thống chỉ từ chối mọi export là không đáp ứng nghiệp vụ. Chất lượng kiểm soát thể hiện ở việc **cho phép đúng người, đúng mục đích, đúng dữ liệu và đúng kênh**, đồng thời chặn các biến thể vượt phạm vi.

## 14. Những sai lầm thường gặp

1. **Chỉ vẽ network boundary:** bỏ sót API response, bản xem trước, email, log, browser download và thay đổi tenant trong cùng cụm dịch vụ.
2. **Chỉ đánh dấu đường ra Internet:** nội bộ production → analytics/test hoặc source → monitoring cũng có thể mở rộng người được xem.
3. **Ghi “API export customers” mà không chỉ ra trường và bản sao:** không thể kiểm tra dữ liệu có dư, nhãn gì và đích giữ lại bao lâu.
4. **Tin rằng TLS bảo đảm chia sẻ hợp lệ:** truyền an toàn vẫn có thể gửi sai người, sai mục đích hoặc dữ liệu không cần thiết.
5. **Masking sau khi đã gửi bản gốc:** dữ liệu nhạy cảm vẫn đi qua ranh giới và tồn tại ở bên nhận.
6. **Kiểm tra trên UI mà quên API, object URL, webhook, retry và batch:** tồn tại đường vòng để xuất dữ liệu.
7. **Không tính bản dẫn xuất:** OCR, transcript, thumbnail, embedding, cache, báo cáo và log có thể tiết lộ nội dung nguồn.
8. **Không phân loại hoặc không cập nhật map khi schema thay đổi:** route cũ bắt đầu xuất thêm trường nhạy cảm mà không qua review.
9. **Bỏ qua dữ liệu đã tải hoặc đã chia sẻ:** bản sao ngoài hệ thống có cơ chế xóa/thu hồi khác nhau, cần được tính đến khi duyệt export.
10. **Lưu payload thật trong audit để chứng minh kiểm soát:** tạo ra kho nhạy cảm mới, có thể lại là một điểm xuất qua monitoring.

## 15. Bài thực hành

Một sản phẩm quản lý hồ sơ khách hàng có các thành phần: API phục vụ ứng dụng, kho tài liệu, BI, dịch vụ email, monitoring, dịch vụ OCR và hệ thống AI/RAG. Nhân viên hỗ trợ có thể xem ticket được phân công; người phụ trách định danh có quyền truy cập file gốc khi đáp ứng điều kiện phê duyệt. Hệ thống phát sinh sáu luồng:

- **A:** API trả cả `customer_profile` cho màn hình chỉ cần tên hiển thị và trạng thái ticket.
- **B:** Job hàng đêm đưa toàn bộ bảng customer lên kho BI, bao gồm trường định danh và thông tin liên hệ.
- **C:** OCR nhận ảnh định danh để phục vụ xác minh nhưng có log mặc định lưu payload.
- **D:** Nhân viên được xem bản masking lấy được presigned URL của ảnh gốc từ một endpoint khác.
- **E:** Dịch vụ email gửi thông báo đã xử lý, gồm tên, email, kết quả và một bản scan đính kèm.
- **F:** RAG chia tài liệu hỗ trợ thành chunk nhưng không ghi nhãn/tenant, sau đó dùng chung cache cho mọi người.

**Yêu cầu:**

1. Liệt kê các **điểm xuất**, nguồn, đích, mục đích và dữ liệu thực sự cần đi qua mỗi điểm.
2. Chỉ ra ranh giới tin cậy, trường/bản sao dư thừa, nhãn nhạy cảm và quyền cần được xét lại.
3. Đề xuất nơi đặt kiểm tra trước khi xuất, cách giảm payload, bảo vệ log/backup và khả năng thu hồi/xóa.
4. Thiết kế ít nhất hai test âm (phải từ chối) và hai test dương (được cho phép đúng phạm vi).

### Gợi ý đáp án

| Luồng | Điểm xuất và vấn đề | Cải tiến |
| --- | --- | --- |
| A | API response từ backend tới client; trả thừa `customer_profile` | Áp field allowlist, kiểm tra tenant/case, chỉ trả tên/trạng thái nếu mục đích cho phép |
| B | Batch/ETL sang BI; xuất dữ liệu vượt mục đích báo cáo | Ưu tiên dữ liệu tổng hợp, loại trường định danh, phân quyền job và gắn retention của bản BI |
| C | OCR request tới processor và log từ OCR tới monitoring; có **ít nhất hai điểm xuất** | Xác minh bên nhận, gửi nội dung cần thiết, chặn log raw, quản lý output/cache/backup và thời hạn xóa |
| D | Endpoint cấp URL/file; quyền masked không cho phép tải original | Kiểm tra `export_original`, chặn direct object access trái quyền, dùng URL ngắn hạn và thu hồi khi cần |
| E | Email thông báo; file scan là dữ liệu thừa | Gửi trạng thái và thông tin tối thiểu, bỏ scan, kiểm tra người nhận và vòng đời email |
| F | Chunk/embedding sang kho tìm kiếm, nội dung truy xuất vào prompt và cache | Gắn nguồn/nhãn/tenant, filter quyền trước retrieval, scope cache, xử lý xóa và đổi quyền theo nguồn |

**Test âm:** người không phụ trách ticket tải file; người chỉ có quyền masked lấy bản original; truy xuất chunk khác tenant; webhook gửi tới đích chưa duyệt. **Test dương:** nhân viên được phân công xem trạng thái và bản masking; đối tác được nhận event chỉ có mã yêu cầu và kết quả; job BI được cấp quyền chỉ xuất thống kê đã giảm dữ liệu.

### Câu hỏi tự kiểm tra

Vì sao việc mã hóa `GET /export` bằng HTTPS không giải quyết đủ rủi ro? Vì TLS bảo vệ trên đường truyền, trong khi khả năng xuất dữ liệu sai người, vượt mục đích, thiếu phân quyền, ghi log hoặc lưu vô thời hạn ở đích vẫn tồn tại. Vì sao cần ghi thêm các bản sao? Vì khi quyền thay đổi hoặc yêu cầu xóa phát sinh, nguồn ban đầu không còn là nơi duy nhất chứa dữ liệu.

## Ghi nhớ

**Điểm xuất dữ liệu** là nơi data map gắn các tài sản và nhãn phân loại với **quyết định chia sẻ cụ thể**: ai nhận, nhận phần nào, qua kênh gì, với mục đích nào và dữ liệu tồn tại ra sao sau khi đi qua ranh giới kiểm soát. Kiểm kê điểm xuất phải bao phủ cả API, UI, file export, event, email, log, backup, processor, AI và dữ liệu dẫn xuất. Ở mỗi điểm, hệ thống cần áp dụng **phân quyền theo hành động, tối thiểu hóa payload, masking/redaction phù hợp, kiểm soát đích và retention/xóa**, rồi kiểm chứng bằng dữ liệu giả và bằng chứng vận hành.
