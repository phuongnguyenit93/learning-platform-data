# Minimum shared fields: Chỉ chia sẻ những trường dữ liệu bên thứ ba thực sự cần

> **Chương:** Third-party  
> **Chủ đề:** Minimum shared fields  
> **Mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khái niệm **minimum shared fields** trong chia sẻ dữ liệu với vendor, partner, nhà cung cấp dịch vụ, processor/subprocessor, hệ thống SaaS và các tổ chức nhận dữ liệu.
2. Xây dựng ma trận **recipient × purpose × operation × field/row × precision × retention** để chứng minh vì sao mỗi trường có hoặc không có trong một payload, file hoặc data share.
3. Phân biệt **field minimization, record minimization, scope/purpose limitation, least privilege, masking, pseudonymization, aggregation và deletion**; nhận diện giới hạn của từng kỹ thuật.
4. Kiểm kê nguồn, phân loại nhạy cảm, xác định data owner, đối tượng dữ liệu và đường truyền qua API, webhook, batch CSV, object storage, dashboard, AI tool hoặc cloud data share.
5. Thiết kế **data-sharing contract có explicit allowlist**, schema/version, recipient identifier, mục đích, source owner, classification và hạn thời gian.
6. Giảm rủi ro từ **identifier có thể liên kết, free text, exact timestamps, location, nested objects, document metadata, signed URLs, event headers và log**.
7. Xây dựng lớp **producer-side projection**, quyền theo tenant/record, gateway kiểm tra người nhận và các kiểm soát onward sharing để không phụ thuộc việc bên nhận tự bỏ trường dư.
8. Phân tích nhu cầu **notification, order fulfillment, delivery tracking, payment reconciliation, OCR, analytics, support escalation và AI integration** để chọn các fields phù hợp thay vì phát toàn bộ entity.
9. Thiết kế **SQL view/row filter, Java/Spring Boot DTO, JSON Schema và policy-as-code** dùng làm khung triển khai; hiểu những gì code minh họa chưa chứng minh.
10. Kiểm chứng field-level exposure trên **dữ liệu thực sự được serialize, mạng, storage, cache, retry/DLQ, logs, exports và bản sao bên thứ ba**, cùng retention, thu hồi, correction và xóa dữ liệu.
11. Đánh giá **schema change, vendor change, contract amendment và exception** theo data owner/purpose trước khi mở rộng tập trường.
12. Lập bộ kiểm thử và bằng chứng **APPROVED → ENFORCED → VERIFIED**, không nhầm lệnh chia sẻ thành bằng chứng đã kiểm soát mọi bản sao.

## 1. Minimum shared fields là gì?

**Minimum shared fields** là nguyên tắc chỉ gửi cho một bên thứ ba **những trường thông tin và mức chi tiết thực sự cần để hoàn thành một mục đích xử lý đã được chấp thuận**. Từ “minimum” không có nghĩa phải cắt mọi trường đến mức không thực hiện được công việc; nó có nghĩa từng trường được giữ lại phải có **lý do nghiệp vụ, chủ sở hữu, phạm vi người nhận và thời hạn xử lý rõ ràng**.

Giả sử nền tảng giao hàng lưu:

~~~text
OrderEntity:
  tenantRef
  orderRef
  customerRef
  recipientName
  recipientPhone
  recipientEmail
  deliveryAddress
  deliveryNote
  paymentReference
  totalAmount
  status
  estimatedDeliveryWindow
  deliveredAt
  proofOfDeliveryDocumentRef
  internalFraudScore
  supportTicketNotes
~~~

Đối tác chỉ cung cấp dashboard theo dõi trạng thái **không cần** recipientPhone, deliveryAddress, internalFraudScore hoặc supportTicketNotes. Một webhook tốt có thể chỉ chứa:

~~~json
{
  "eventType": "DeliveryStatusChanged",
  "partnerShipmentRef": "PARTNER-SYN-SHIP-041",
  "status": "DELIVERED",
  "statusUpdatedAt": "2026-11-30T09:00:00Z"
}
~~~

Các giá trị đều hư cấu. Trường partnerShipmentRef là tham chiếu dành riêng cho bên nhận, không mặc định được xem là ẩn danh; nếu có mapping thì nó vẫn có thể liên kết tới người hoặc đơn hàng.

Ngược lại, gửi toàn bộ OrderEntity rồi yêu cầu vendor “chỉ dùng status” **không đạt minimization**: dữ liệu thừa đã vượt trust boundary và có thể được ghi vào logs, retry queues, bản backup hoặc hệ thống phân tích của vendor.

### 1.1. Cần giảm nhiều chiều, không chỉ số cột

| Chiều | Câu hỏi kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| **Field** | Mỗi cột có thật sự cần? | Explicit allowed fields |
| **Record** | Có gửi đúng đơn/khách thuộc scope? | Tenant/record-level selection |
| **Granularity** | Cần địa chỉ đầy đủ hay chỉ khu vực? | Coarse value khi đủ |
| **Time** | Cần lịch sử dài hay trạng thái hiện tại? | Time-window limitation |
| **Frequency** | Cần snapshot mỗi phút hay chỉ lúc đổi trạng thái? | Event-driven/periodic đúng nhu cầu |
| **Recipient** | Ai thật sự được nhận? | Named/workload-specific identity |
| **Purpose** | Có dùng lại cho analytics/AI ngoài mục đích? | Purpose-bound processing |
| **Copies** | Có cần raw trong DLQ/logs/backups? | Restricted/minimized derivatives |
| **Access duration** | Grant hoạt động trong bao lâu? | Scoped expiry/review |
| **Retention** | Khi nào bên nhận dừng lưu/xử lý? | Contract/lifecycle tracking |

Một payload chỉ có ba cột nhưng gửi **mọi bản ghi của mọi tenant** vẫn có thể vi phạm mục tiêu tối thiểu hóa. Một payload chỉ có một objectRef nhưng object đó chứa PDF đầy đủ và một signed URL mở quyền tải có thể tạo mức chia sẻ rất lớn.

### 1.2. Không phải “giảm byte” là giảm rủi ro

Một trường **accessToken** vài chục ký tự có thể nhạy cảm hơn 100 dòng trạng thái công khai. Một identifier băm có thể cho phép join nhiều dataset. Cần phân loại theo **nội dung, quyền sử dụng, khả năng liên kết, mục đích và threat model**, không đo riêng kích thước.

## 2. Bên thứ ba là ai trong luồng chia sẻ dữ liệu?

Trong kiến trúc hiện đại, bên nhận có thể là:

- Nhà cung cấp gửi email/SMS/notification.
- Đối tác giao vận, đối soát thanh toán, hỗ trợ khách hàng, đối tác khảo sát.
- Một hệ thống SaaS CRM, helpdesk hoặc marketing.
- Nhà cung cấp OCR/AI inference, cloud analytics hoặc fraud service.
- Managed hosting/provider, cloud storage hoặc dịch vụ giám sát.
- Nhà thầu, đơn vị phát triển phần mềm, chuyên viên audit.
- Một subprocessor được vendor thuê tiếp.
- Một tài khoản doanh nghiệp khác cùng tập đoàn nhưng **khác quyền/purpose hoặc trust boundary**.
- Một dịch vụ nội bộ nhưng dùng chung quyền với nhiều tenants và được cấp data ngoài phạm vi cần thiết.

Các cách gọi **controller, processor, service provider, vendor, subprocessor** có ý nghĩa hợp đồng/pháp luật khác nhau tùy ngữ cảnh và hệ thống pháp lý. Bài này không tự gán vai trò pháp lý cho một tổ chức; trước khi chia sẻ cần **xác định vai trò và trách nhiệm thực tế** trong hợp đồng và chính sách áp dụng.

### 2.1. Một công ty có nhiều vai trò recipient

Một SaaS vendor có thể cung cấp **transactional email** và đồng thời bán **marketing analytics**. Không vì đã approve vendor cho gửi email mà tự chuyển dữ liệu sang hệ thống marketing hoặc model training. Approval phải ràng buộc **dịch vụ, mục đích, data fields, recipient components và onward transfers**, không chỉ tên vendor.

### 2.2. Mỗi endpoint và integration là một data path

Một vendor có thể nhận data qua API, webhook, batch upload và support ticket. Dùng cùng nhà cung cấp không có nghĩa mọi endpoint, region, storage và retention giống nhau. Phải inventory **actual recipient service/account/project/region/subprocessor**.

### 2.3. Nội bộ hay bên ngoài đều cần minimization

Một service nội bộ ít quyền có thể không cần toàn bộ CustomerEntity. Khi đi ra khỏi domain, tổ chức hoặc tenant, rủi ro cao hơn nên cần rõ **purpose và recipient-specific projection** ngay từ producer.

## 3. Vì sao cần quyết định theo trường thay vì “chia sẻ bảng”?

Một bảng dữ liệu nghiệp vụ được thiết kế để phục vụ nhiều workflows, không phải để xuất nguyên vẹn cho từng vendor.

| Cách làm | Rủi ro | Thay thế |
| --- | --- | --- |
| Serialize toàn OrderEntity | Bị động mở rộng fields, nested relationships | DTO rõ allowed fields |
| SELECT * rồi xuất CSV | Cột mới tự vào export | Explicit SQL view/column list |
| Gửi toàn bộ PDF | Hidden metadata/OCR/attachments | Redacted/extracted proof subset |
| Gửi address cho dashboard status | Không đúng purpose | Zone/status hoặc không gửi address |
| Gửi phone cho mọi notification consumer | Mỗi consumer có contact copy | Restricted contact lookup tại authorized service |
| Dùng raw customerId xuyên vendors | Cross-vendor correlation | Recipient-scoped opaque reference khi phù hợp |
| Cho vendor tài khoản SELECT trên bảng | Truy cập rộng, bulk export | Read-only scoped view/API |
| Giữ snapshot vĩnh viễn ở vendor | Vượt vòng đời xử lý | Retention + disposal contract và evidence |
| Gắn quyền cho toàn workspace SaaS | Người nhận ngoài hợp đồng | Named recipients và effective ACL checks |

### 3.1. Không coi “bên nhận có trách nhiệm bảo mật” là đủ

Điều khoản bảo mật, mã hóa và IAM đều hữu ích nhưng **không thay câu hỏi có cần gửi trường đó không**. Bên nhận ít dữ liệu hơn sẽ có **ít dữ liệu để vô tình log, copy, lộ hoặc xử lý sai** hơn.

### 3.2. Producer có trách nhiệm trước khi emit

Consumer-side filtering chỉ làm giảm dữ liệu **sau khi đã nhận**; không làm biến mất dữ liệu đã đi qua đường truyền, API gateway, broker hoặc vendor edge. Tối thiểu hóa nên xảy ra tại **nguồn hoặc egress boundary trước khi vượt trust boundary**.

## 4. Threat model cho việc chia sẻ dữ liệu thừa

| Rủi ro | Ví dụ giả định | Kiểm soát trọng tâm |
| --- | --- | --- |
| Over-sharing fields | Gửi phone trong status webhook | Field allowlist/DTO |
| Over-sharing rows | Partner A nhận đơn tenant B | Trusted tenant/resource checks |
| Over-precise data | Dashboard nhận GPS từng giây | Coarsen/bucket/aggregate |
| Identifier correlation | Một customerId dùng ở nhiều vendors | Recipient-scoped reference |
| Free-text leakage | Ghi chú chứa tên, số ID, health info | Omit/scan/redact theo purpose |
| Nested object expansion | Serializer tự thêm Customer/Payment | Explicit projection và schema diff |
| Hidden document content | PDF che hình nhưng text layer vẫn còn | Content/metadata verification |
| URL capability leakage | Signed PDF URL trong webhook/log | Opaque ref + authenticated fetch |
| API field drift | New sensitive column tự xuất hiện | Deny unknown + release gate |
| Query bypass | Read-only vendor role còn SELECT bảng | Least privilege/effective tests |
| Unapproved onward processing | Vendor chuyển dữ liệu sang AI provider | Subprocessor/transfer approval |
| Data residency drift | Replica/logs ở region ngoài policy | End-to-end location review |
| Retention drift | Vendor giữ export sau kết thúc purpose | Copy inventory, deletion/review |
| Bulk extraction | Vendor được list/download mọi records | Row/action/bulk limits |
| Logs/traces | API error in full request JSON | Metadata-only telemetry |
| DLQ/retry | Gửi lại full raw payload nhiều lần | Minimal messages, restricted copies |
| Backup restore | Bản dữ liệu đã xóa quay lại | Current decision ledger/restore gate |
| Misclassification | Unlabeled treated as Public | Restrict/review unknown category |
| Inference | Status+timestamp+zone xác định một người | Linkability/inference review |
| Privileged operator | Vendor admin có quyền xem raw payload | Privileged access/audit and contract |

**Mỗi rủi ro cần đường thực thi cụ thể và bằng chứng kiểm chứng**. Một chính sách “never share PII” không đủ nếu payload chứa dữ liệu liên kết được nhưng taxonomy chỉ tìm trường phone/email.

## 5. Khởi đầu bằng inventory và classification tại nguồn

Trước khi viết integration code, cần lập **data inventory** có authority:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| sourceAssetRef | Bảng/file/topic/field nguồn |
| dataOwnerRef | Người có thẩm quyền duyệt mục đích và chia sẻ |
| fieldCategoryRefs | Contact, identity, location, payment, operational, free text |
| classificationRef | Mức bảo vệ theo taxonomy được duyệt |
| sourceTenant/recordScope | Chủ sở hữu và các bản ghi được phép |
| purposeRef | Mục đích nghiệp vụ của lần chia sẻ |
| recipientServiceRef | Endpoint/account/workload bên nhận cụ thể |
| allowedOperations | View, update, process, download, export, forward |
| precisionPolicy | Độ chi tiết cho phép của values |
| retention/holdRef | Vòng đời và ngoại lệ bảo toàn dữ liệu |
| transformationRef | Masking/aggregation/tokenization/redaction |
| lawful/contractual reviewRef | Quyết định theo yêu cầu áp dụng |
| verificationEvidenceRef | Kết quả thực thi và kiểm tra |

Các refs có thể là metadata liên kết được với chủ thể. Không public toàn bộ catalog, log raw customer data hoặc lấy tên cột làm bằng chứng classification.

### 5.1. Field danh nghĩa “business” cũng có thể nhạy cảm

Một shipmentRef, unique invoice ID, IP, exact timestamp hoặc deliveryZone có thể cho phép join với dataset bên ngoài. Cần đánh giá **direct/indirect identification**, không dựa vào việc field có chữ personal hay không.

### 5.2. Classification ở đầu vào và đầu ra

Nguồn có nhãn Restricted không có nghĩa mọi projection vẫn Restricted ở cùng mức, nhưng **cũng không tự giảm xuống Public** chỉ vì bỏ name/phone. Đánh giá output theo **fields còn lại, độ hiếm, recipient, rủi ro tái nhận diện và khả năng phục hồi raw thông tin**.

### 5.3. Khi không rõ nhãn, không tự cho phép

Một trường JSON extensible như **metadata**, **notes**, **customFields** hoặc **debug** thường thiếu taxonomy. Nếu chưa xác minh, nên **không chia sẻ / review / chuyển thành explicit approved fields**, không coi unknown là “không nhạy cảm”.

## 6. Phương pháp thực tế: Recipient–Purpose–Field Decision

Để quyết định tối thiểu, xây ma trận với mỗi cặp **recipient × purpose**:

1. **Recipient** là tổ chức/dịch vụ/account cụ thể nào?
2. **Business task** nào bên nhận phải hoàn thành?
3. **Output/decision** của task đó cần thông tin gì?
4. **Trường tối thiểu** nào làm được task một cách chính xác?
5. **Dòng dữ liệu** nào thuộc quyền và phạm vi?
6. **Độ chi tiết** nào là đủ (full address, zone, country)?
7. Có thể dùng **derived value, token, intent, status, yes/no** thay raw?
8. Bên nhận có cần **history** hay chỉ current state?
9. Bao lâu cần access và lưu copy?
10. Bên nhận có được **đọc, sửa, chia sẻ tiếp, train model, export** không?
11. Đã có **approval và nơi thực thi** các điều kiện này?
12. Có thể **kiểm thử negative cases** chứng minh dữ liệu thừa không phát?

### 6.1. Mẫu decision record

~~~json
{
  "decisionRef": "SHARE-DECISION-SYN-041",
  "recipientRef": "PARTNER-STATUS-SERVICE",
  "purposeRef": "delivery_status_notification",
  "sourceAssetRef": "DELIVERY_ORDERS",
  "tenantScopeRef": "SYN-TENANT-A",
  "fieldDecision": {
    "allowed": [
      "partnerShipmentRef",
      "status",
      "statusUpdatedAt"
    ],
    "denied": [
      "recipientName",
      "recipientPhone",
      "deliveryAddress",
      "deliveryNote",
      "paymentReference",
      "internalFraudScore"
    ]
  },
  "rowScopeRef": "APPROVED_PARTNER_SHIPMENTS",
  "precisionRef": "STATUS_TIMESTAMP_SECONDS",
  "allowedOperations": ["NOTIFY_STATUS"],
  "retentionPolicyRef": "PARTNER_STATUS_LIFECYCLE",
  "policyVersion": "MIN-SHARE-V5"
}
~~~

Đây là **minh họa không chứa dữ liệu thật**, không phải token cấp quyền hoặc JSON schema của một vendor cụ thể. fieldDecision.denied là tư liệu review; **enforcement nên dựa trên allowlist**, không chỉ danh sách fields cấm.

### 6.2. Trường bắt buộc về mặt kỹ thuật có thể cần thiết

Ví dụ một provider cần **destinationRef** để định tuyến; nếu recipient dùng công cụ định tuyến khác nhau, field này có thể cần. Nhưng phải hỏi vì sao không thể cung cấp **opaque recipient-scoped alias** hoặc thực thi định tuyến trong trusted gateway. “API của vendor yêu cầu” là một constraint kỹ thuật cần xác minh, **không phải giấy phép gửi mọi trường vendor yêu cầu**.

### 6.3. Một field, nhiều mục đích khác nhau

Phone có thể cần cho SMS delivery ở notification processor, nhưng không cần ở shipping analytics. Một field có lý do hợp lệ trong một integration **không tự được phát tới mọi integration**.

## 7. Ma trận ví dụ cho hệ thống giao vận

| Field | Giao hàng trực tiếp (courier) | Partner status dashboard | Thanh toán/đối soát | AI tổng hợp báo cáo | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| Recipient name | Có thể cần trong ca được phân công | Không | Không | Không | Cần review theo workflow |
| Phone | Có thể cần, timebound | Không | Thường không | Không | Tốt hơn qua contact gateway |
| Full delivery address | Có thể cần giao hàng | Không | Không | Không | Không để analytics nhận |
| Delivery zone | Có thể đủ cho dispatch | Có thể không | Không | Aggregate/coarse | Vẫn có thể linkable |
| OrderRef nội bộ | Hạn khi không cần | Không nên raw | Internal reconciliation có mapping | Không nếu aggregate đủ | Dùng partner-specific alias |
| PartnerShipmentRef | Có thể | Có | Có nếu mapping hợp đồng | Không | Opaque không tự anonymous |
| Order status | Có | Có | Có thể cần trạng thái thanh toán khác | Aggregate | Tên enum theo contract |
| Exact deliveredAt | Có thể cần | Có thể dùng time band | Có thể cần đối soát | Time bucket | Tránh precision không cần |
| Total amount | Không cho status-only | Không | Có nếu giao dịch | Aggregate | Currency/tax requirements riêng |
| Payment token | Không | Không | Chỉ workflow có quyền đặc thù | Không | Không gửi thừa |
| Delivery note | Chỉ khi nhiệm vụ cần | Không | Không | Không | Free text nhiều rủi ro |
| Proof PDF | Hạn theo case | Không | Có thể chỉ proofRef | Không | PDF có metadata/attachments |
| Internal fraud score | Không | Không | Không mặc định | Review separately | Sensitive internal inference |
| CustomerSupportNotes | Không | Không | Không | Không | Không đưa vào integration chung |

**Ma trận trên chỉ mang tính mô phỏng**, không xác định ai có quyền pháp lý hoặc hợp đồng. Courier có thể cần địa chỉ khi đang giao nhưng không còn được xem khi nhiệm vụ kết thúc; payment processor cần các fields đúng payment operation, không đồng nghĩa được nhận complete OrderEntity.

### 7.1. Tách trường cần và trường “nice to have”

Mỗi field nên có một trong các quyết định **REQUIRED / DERIVED / OPTIONAL_WITH_APPROVAL / FORBIDDEN / UNKNOWN_NEEDS_REVIEW**. Không biến optional thành “gửi hết phòng trường hợp đối tác muốn dùng sau”.

### 7.2. Dữ liệu phải đủ đúng để vận hành

Cắt bỏ amount/currency khỏi một giao dịch cần đối soát có thể gây lỗi nghiệp vụ. Minimum shared fields không phải minimal bytes bằng mọi giá; phải bảo đảm **accuracy và contractual fitness for purpose**.

## 8. Data-sharing graph: Nguồn → egress → bên nhận → bản sao

~~~mermaid
flowchart LR
    A[(Source of truth)] --> B[Trusted classification and ownership]
    A --> C[Recipient-specific projection]
    B --> C
    C --> D[Policy decision and authorization]
    D --> E[API / webhook / file export]
    E --> F[Approved third-party service]
    F --> G[Third-party operational store]
    F --> H[Logs / queue / retry]
    F --> I[Subprocessor / backup]
    J[Access and disposition ledger] --> D
    J --> F
    K[Verification / DLP / audit] --> E
    K --> G
~~~

Cần inventory không chỉ **file nguồn và payload gửi đi** mà cả:

- Outbox/event broker và retry/DLQ tại phía gửi.
- API gateway logs, APM traces, metrics labels và error handling.
- Object storage, signed URLs, CDN, browser cache và exports.
- Vendor ingestion queues, logs, backups và analytics.
- Subprocessors, data residency, onward sharing và vendor exit.
- Các phiên bản payload/schema cũ vẫn còn trong archives.
- Data subject correction, deletion, retention/hold và restore paths.

### 8.1. Đường dữ liệu thực tế quan trọng hơn mô hình lý tưởng

Nếu tài liệu nói chỉ gửi status nhưng app vẫn gọi **JSON.stringify(order)** hoặc **SELECT *** thì field minimization chưa được áp. Phải kiểm tra **bytes và effective permissions**.

### 8.2. Mọi data transformation là một asset có vòng đời

Một projected CSV, materialized view, partner-specific reference table, OCR text hoặc BI extract có thể trở thành **bản sao riêng**, cần classification, access, retention và deletion controls. Không coi projection là thứ vô hình vì nó “ít trường”.

## 9. Contract-first: Xác định allowed fields trước khi code

Một data-sharing contract tối thiểu nên chứa:

| Thành phần | Giải thích |
| --- | --- |
| contractRef/version | Định danh và phiên bản của hợp đồng |
| sourceOwnerRef | Người chịu trách nhiệm dữ liệu nguồn |
| recipientRef/service | Bên nhận cụ thể |
| approvedPurposeRef | Việc được phép thực hiện |
| schema/allowedFields | Danh sách fields được phép gửi |
| fieldTransformations | Coarsen/mask/tokenize/redact nếu cần |
| rowScope | Tenants/records/events được phép |
| permittedOperations | Read/process/retain/export/reshare theo phạm vi |
| classification decision | Data categories và rủi ro đầu ra |
| technical endpoint/identity | Workload credential, URL host, region |
| retention/deletion obligations | Khi nào dừng xử lý, xóa/return data |
| onwardTransferPolicy | Subprocessor/third-party sharing |
| audit/evidenceRef | Điều gì có thể xác minh |
| review/change triggers | Thay fields, region, vendor, model hoặc purpose |
| exceptionRef | Phê duyệt đặc thù có thời hạn, nếu có |

### 9.1. Hợp đồng dữ liệu và thỏa thuận pháp lý

**Technical data contract** giúp producer/consumer thống nhất schema và quyền. **Commercial/privacy/data-processing agreement** có thể định nghĩa trách nhiệm, lawful basis, bảo mật, subprocessor, retention và xử lý yêu cầu của cá nhân theo luật/hợp đồng áp dụng. Hai lớp cần phù hợp nhưng **không thay nhau**; không có JSON Schema nào tự chứng minh nghĩa vụ pháp lý đã hoàn tất.

### 9.2. Schema là bản sắc thực thi

Nếu contract liệt kê allowedFields nhưng serializer dùng reflection đi qua toàn DTO/entity, contract mới là tài liệu. Cần validator/mapper/CI test **chặn unknown fields và chứng minh payload thực tế**.

### 9.3. Không xem fields cũ mặc định được phép mãi

Một contract V1 cho status có thể hợp lý. Nếu V2 thêm recipientEmail để marketing, đó là **mục đích và field mới**, cần review lại recipient, lawful/contractual context, retention và egress; không chỉ tăng version vì schema vẫn backward-compatible.

## 10. API/Webhook: Projection theo người nhận tại egress

Một integration không nên gửi raw JPA OrderEntity:

~~~text
Bad:
  POST /partner-events
  body: fullOrderEntity

Better:
  source record
     -> recipient policy
     -> approved projection DTO
     -> schema validation
     -> authenticated partner endpoint
~~~

### 10.1. Mẫu JSON webhook phù hợp status

~~~json
{
  "eventId": "PARTNER-EVT-SYN-041",
  "type": "DeliveryStatusChanged",
  "partnerShipmentRef": "PARTNER-SHIP-SYN-041",
  "status": "DELIVERED",
  "statusTime": "2026-11-30T09:00:00Z"
}
~~~

**Không có:** phone, email, address, delivery note, payment details, raw evidence URL, unbounded metadata hay internalFraudScore. EventId cũng có thể được recipient-scoped nếu cross-vendor correlation là rủi ro.

### 10.2. Row scope và object ownership

Một webhook status-only nhưng gửi **mọi đơn ở mọi tenant** vẫn sai. Producer phải xác minh **partner-to-tenant/asset mapping từ nguồn tin cậy** trước khi chọn rows. Không tin tenantRef do client hay URL path truyền đến làm authorization.

### 10.3. Không gắn full entity vào error metadata

Webhook retry có thể dump requestBody vào queue/trace; lúc đó dữ liệu thừa đã trở thành bản sao. Lỗi nên ghi **eventRef, partnerRef, status code, retry count, sanitized error category**, không cần customer profile.

### 10.4. Partner ACK có giới hạn

HTTP 200/202 của recipient chỉ là kết quả giao thức. Nó **không chứng minh dữ liệu đã được xóa đúng hạn, không chuyển tiếp hoặc không được lưu ở backup**. Evidence cần chia **submitted, delivered, applied, revoked, disposed** theo từng target.

## 11. Batch CSV, XLSX, JSON exports: Danh sách cột và dòng phải cố định

Batch exports là đường rò phổ biến: một query dùng SELECT * rồi đưa raw file lên SFTP/object storage/SaaS folder hoặc gửi email.

### 11.1. Data export manifest minh họa

~~~yaml
exportContractRef: PARTNER-STATUS-DAILY-V2
ownerRef: DELIVERY-DATA-OWNER
recipientRef: APPROVED-STATUS-PARTNER
purposeRef: delivery_status_reconciliation
sourceRef: DELIVERY_ORDERS
approvedColumns:
  - partnerShipmentRef
  - status
  - statusDate
forbiddenColumns:
  - recipientPhone
  - deliveryAddress
  - deliveryNote
  - customerSupportNotes
rowScopeRef: APPROVED_PARTNER_SHIPMENTS
timeWindowRef: RECONCILIATION_WINDOW
format: csv
classificationDecisionRef: PARTNER-STATUS-CLASS-V2
retentionPolicyRef: PARTNER-FILE-LIFECYCLE
exportLocationRef: APPROVED_PRIVATE_DELIVERY
auditPolicyRef: METADATA_ONLY
~~~

Đây là **mẫu dữ liệu giả**; bản CSV thực tế phải có kiểm tra **headers, field count, row predicates, delimiter/quote escaping, encoding, file metadata và recipient ACL**.

### 11.2. Export không dùng tên cột tự động

Cột mới được thêm vào bảng có thể lọt vào file nếu SELECT * hoặc serializer spread object. Dùng **explicit projections**, schema checks và file content validation. Ngay cả khi người nhận dùng only three columns, extra columns trong file vẫn là disclosure.

### 11.3. File vẫn có các lớp dữ liệu khác

XLSX có thể chứa **hidden sheets, comments, formulas, data connections, metadata**; PDF chứa text layer/attachments; ZIP có file ẩn hoặc paths. Không đánh giá chỉ qua những gì UI preview hiển thị.

### 11.4. CSV formula injection và bảo vệ recipient

Text field do user nhập bắt đầu bằng dấu đặc biệt có thể được công cụ spreadsheet xử lý như công thức, tùy ứng dụng. Khi export CSV mở bằng bảng tính, cần escape/neutralize theo môi trường recipient và test thực tế. Việc giảm fields cũng giúp hạn **free-text attack surface**, nhưng không thay output-encoding control.

### 11.5. Export một lần vẫn là bản sao

File đặt ở bucket private nhưng đối tác có thể download và giữ bản tại system riêng. Cần **delivery inventory, object expiry, recipient retention contract và evidence**, không dựa hoàn toàn vào link expiry.

## 12. Tài liệu, ảnh, OCR và free text: Không chỉ giảm JSON fields

Một payload có thể chỉ chứa **documentRef**, nhưng file đích chứa nhiều field không cần. Ví dụ PDF xác nhận giao hàng có thể gồm tên người nhận, chữ ký, vị trí GPS, ảnh, metadata máy ảnh, ghi chú và văn bản OCR.

### 12.1. Phương án thay raw document

| Mục đích recipient | Dữ liệu có thể đủ | Không gửi mặc định |
| --- | --- | --- |
| Xác nhận đã giao | Delivered yes/no và coarse time | Full signed PDF |
| Kiểm tra tranh chấp | Redacted case-specific proof | Hồ sơ tất cả đơn |
| Đánh giá OCR chất lượng | Synthetic/truncated document | Real ID/health records |
| Thống kê bằng chứng | Count/availability flag | Document bytes/text |
| Kiểm toán case có thẩm quyền | Version được phê duyệt qua viewer | Public signed URL |
| AI classification | Minimal extracted features | Unreviewed raw prompt/PDF |

### 12.2. Redaction phải xem cả derivatives

Che hình trong PDF không xóa chắc **text layer, attachments, annotations, EXIF, QR, thumbnails, search index hoặc previous versions**. Test actual bytes và downstream OCR/extraction output; chỉ hạ classification khi có bằng chứng.

### 12.3. Free text là trường khó phân loại

Customer notes có thể chứa phone, location, finance hoặc health details bất ngờ. Nếu vendor chỉ cần delivery status, chọn **omit free-text field** trước khi tính tới DLP. Nếu phải chia sẻ, áp **purpose review, sanitization, content scan có nhận thức false negatives, human review khi phù hợp, retention riêng**.

### 12.4. Opaque documentRef không tự cấp quyền

Recipient cần gọi **authenticated gateway** kiểm tra actor, tenant, purpose, document version và lifecycle. Không gắn raw signed URL làm long-lived documentRef trong một bus hoặc dashboard có nhiều subscribers.

## 13. Identifiers và dữ liệu có thể liên kết: Không chỉ nhìn phone/email

Một field không mang tên cá nhân vẫn có thể dùng để liên kết tới người:

- OrderRef, shipmentRef, invoiceRef, customerRef.
- IP address, deviceRef, advertising identifier, browser fingerprint.
- GPS, delivery zone hiếm, exact location.
- Exact timestamp cùng trạng thái hiếm hoặc địa chỉ khu vực.
- Document hash, image fingerprint, tracking ID.
- Partner-provided user key có thể join ngược.
- Pseudonymized token tồn tại lâu và dùng chung nhiều bên nhận.

### 13.1. Recipient-scoped references

Một pattern có thể là:

~~~text
Internal source:
  internalOrderRef = ORDER-SYN-A-041

Partner A sees:
  partnerOrderRef = PA-SYN-001

Partner B sees:
  partnerOrderRef = PB-SYN-079

Trusted mapping:
  (recipientRef, partnerOrderRef)
    -> internalOrderRef, tenantRef, purposeRef
~~~

Điều này có thể giảm khả năng cross-recipient join, nhưng mapping là **asset nhạy cảm** cần ACL, encryption, retention và key rotation. Không dùng simple reversible pattern hoặc ID được tạo từ raw phone/email nếu muốn hạn correlation.

### 13.2. HMAC/tokenization và giới hạn

HMAC với key bí mật, tokenization vault hoặc random surrogate có thể là phương án tùy rủi ro, không tự đồng nghĩa anonymization. Các rủi ro còn lại: **key leakage, online lookup oracle, collisions, mapping compromise, stable patterns và auxiliary information**.

### 13.3. Một mã vận đơn có thể là thông tin cá nhân

Nếu ai có mã này mở được trang tracking trả tên/address, thì việc chia sẻ mã vận đơn rộng hơn có thể mở quyền gián tiếp. Review **lookup endpoint authorization**, không chỉ đánh giá độ ngẫu nhiên của chuỗi ID.

### 13.4. Có lúc phải dùng raw identifier

Một bên nhận có nhiệm vụ đã được duyệt để gửi hàng thực tế có thể cần **recipient name/address hoặc phone**, tùy cách vận hành. Minimum không phải cấm tuyệt đối; khi cần raw thì **giới hạn tới đúng nhiệm vụ, thời gian, records và contact channel**, không dùng cùng payload cho analytics.

## 14. Giảm độ chi tiết: Exact value, band, enum và derived result

Cùng một mục đích đôi khi có nhiều cách biểu diễn dữ liệu.

| Nhu cầu | Dữ liệu quá chi tiết | Dạng có thể đủ hơn |
| --- | --- | --- |
| Xem trạng thái giao hàng | Full customer note/PDF | DELIVERED/IN_PROGRESS |
| Phân tuyến theo khu vực | GPS từng mét | Zone/service area |
| Báo cáo tuần | Exact timestamp từng đơn | Week/time bucket |
| Ngưỡng giao dịch | Full amount và account data | Threshold flag nếu thật sự đủ |
| Chống trùng lặp | Raw email/phone | Scoped token/hash có bảo vệ |
| Kiểm tra độ tuổi được phép | Full date of birth | Eligibility result nếu phù hợp |
| Tồn tại chứng từ | Full PDF bytes | EvidenceAvailable boolean |
| Tổng hợp hiệu suất | Từng user event | Aggregate với inference review |
| Hệ thống OCR | Toàn hồ sơ nhiều trang | Relevant field/page trong approved scope |
| AI classifier | Raw personal record | Derived feature, synthetic example nếu đủ |

### 14.1. Derived result cần accuracy và review

Một boolean “isEligible” có thể bộc lộ thuộc tính nhạy cảm, tùy use case. Derived values cần xem xét **cách tính, xác suất sai, khả năng suy ngược, transparency và data subject rights** theo yêu cầu áp dụng. Không tự coi derived output là Public.

### 14.2. Coarsening có trade-off

Đổi timestamp chính xác sang ngày có thể đủ cho thống kê nhưng không đủ cho một yêu cầu đối soát thời gian giao hàng. Phải ghi **business tolerance** và xác minh use case, không coarsen khiến hệ thống báo sai.

### 14.3. Aggregation có rủi ro nhóm nhỏ

Nếu một zone chỉ có một khách, COUNT=1 cùng các thông tin ngoài khác có thể làm lộ hoạt động của người đó. Review **small cells, differencing across reports, repeated queries, auxiliary datasets và recipient query freedom**; một threshold đơn lẻ không bảo đảm privacy trong mọi trường hợp.

### 14.4. Transform trước khi share

Ưu tiên **chọn đúng rows/fields → transform/coarsen → validate output → egress**, thay vì gửi raw rồi yêu cầu bên nhận tự biến đổi. Nếu transform cần raw data, hãy giữ raw trong **trusted processing boundary** với quyền và retention phù hợp.

## 15. Field allowlist: Default-deny thay vì blacklist hoặc SELECT *

Một blacklist chỉ ghi các fields biết là nguy hiểm. Khi schema thêm **medicalNote** hoặc **newPaymentToken**, field mới có thể không nằm trong blacklist và tự xuất hiện trong JSON.

### 15.1. Explicit projection

~~~text
Wrong:
  payload = serialize(orderEntity)
  remove payload.recipientPhone if detected

Better:
  payload = {
    partnerShipmentRef: approvedAlias,
    status: approvedStatus,
    statusTime: approvedTime
  }
  validate_exact_schema(payload)
~~~

### 15.2. Không cho client tự chọn fields nếu thiếu policy

GraphQL, REST sparse fieldsets hoặc SQL-style query cho phép consumer truyền trường mong muốn. Chỉ hỗ trợ field selection khi API **kiểm tra quyền theo user/tenant/purpose/field**, không để caller gửi fields=* và lấy full entity.

### 15.3. Schema unknown và nested maps

Một key **customFields**, **additionalData**, **metadata** hoặc **extensions** có thể mang toàn bộ PII mới. Không allow nested arbitrary map theo mặc định. Nếu extensibility cần thiết, định nghĩa **nested allowlist/version/size**, phân loại chính giá trị và chống serialization của unknown fields.

### 15.4. Fail closed và fallback an toàn

Nếu policy registry lỗi hoặc recipient contract không tìm được, hệ thống không nên fallback **all fields**. Có thể **deny/quarantine, retry sau hoặc trả minimal safe status đã được thiết kế**; phải ghi outcome, owner và error category không chứa raw values.

### 15.5. Field mới có thể thay đổi ý nghĩa field cũ

Một mã status trước đây chỉ phản ánh giao hàng có thể được mở rộng để chứa loại sự cố nhạy cảm. Governance cần xem **semantic change**, không chỉ schema diff; enum value hoặc query mapping cũng có thể tạo exposure mới.

## 16. JSON Schema và hợp đồng kiểu dữ liệu

Ví dụ contract cho status webhook:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "PartnerDeliveryStatusV2",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "partnerShipmentRef",
    "status",
    "statusTime"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "partnerShipmentRef": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "status": {
      "enum": ["ASSIGNED", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
    },
    "statusTime": {
      "type": "string",
      "format": "date-time"
    }
  }
}
~~~

Đây là **mẫu hư cấu**, cần validator/runtime và business semantics riêng. JSON Schema có thể kiểm tra shape, nhưng **không chứng minh source ownership, lawful/contractual purpose, recipient identity, retention hay output anonymity**. Keyword **format** phải được bật/thi hành phù hợp thư viện; không dựa vào nó để bảo đảm thời điểm hợp lệ về nghiệp vụ.

### 16.1. Schema là giới hạn đầu ra, không phải authorization

Payload có đúng bốn fields nhưng order thuộc tenant khác vẫn là disclosure. Authorization cần **server-trusted mapping và row policy** trước khi serialize.

### 16.2. Một schema chung có thể không đủ

Khi đối tác A chỉ cần status, đối tác B cần additional delivery-window, không nên thêm cả hai vào topic chung cho tiện. Có thể dùng **recipient-specific DTO, projection schema hoặc giao thức** tùy mức cô lập và chi phí vận hành.

### 16.3. Tương thích schema khác an toàn dữ liệu

Avro/Protobuf/JSON có thể cho phép optional field mới mà consumers cũ vẫn parse. Nhưng **optional field** vẫn có thể bị emit cho mọi subscriber. CI phải kiểm tra **added field → category → purpose → recipients → retention → approval** chứ không chỉ backward compatibility.

### 16.4. Kiểm tra actual serialization bytes

Một mapper có thể giữ unknown fields, serializer có thể thêm metadata, headers và nested values. Không chỉ test DTO class. Capture **body, headers, query params, message key, HTTP URL và actual network payload** trong môi trường cô lập.

## 17. Record minimization và quyền theo tenant/case

Một trong các lỗi nghiêm trọng nhất là đúng fields nhưng sai **số lượng rows** hoặc sai data subject:

~~~text
Partner A approved:
  shipments = 41, 42, 43

Bad export:
  fields = partnerRef, status
  rows = all tenants

Correct:
  fields = approved status projection
  rows = trusted ownership/partner assignment scope
~~~

### 17.1. Tenant có quyền phải được resolve từ nguồn tin cậy

Không nhận client-supplied tenantRef rồi dùng nó để quyết định toàn bộ quyền. Trust chain nên gồm **authenticated workload/caller → contractRef/partnerRef → tenant/resource mapping từ hệ thống có thẩm quyền → row selection**. Đặc biệt cẩn thận cross-tenant IDs bị trùng và service account đọc nhiều tenants.

### 17.2. Scope theo case và thời gian

Đối tác support chỉ được truy cập **tickets đã được assign và còn purpose**. Khi case đóng, contract hết hạn hoặc vendor offboard, scope phải được review/revoke. Một file export hợp lệ hôm qua không chứng minh quyền share cùng file hôm nay.

### 17.3. Bulk exports khác truy vấn từng record

Một API có thể cho đọc từng status nhưng không cho download toàn bộ dữ liệu lịch sử. **Rate/volume/time-window limits** và approval bulk action giúp giảm exposure. Tuy nhiên rate limit không thay row-level ownership và field allowlist.

### 17.4. Chặn direct DB path bypass

Nếu SaaS/partner có một read-only user SELECT toàn bảng, việc API chỉ trả ba fields không đủ. Phải review **database grants, RLS, views, warehouse shares, replica credentials, BI exports, stored functions và debug endpoints** với effective tests.

### 17.5. Records bị xóa hoặc sửa không phải current data

Một data-sharing job có thể đọc snapshot hoặc cache cũ. Cần reconcile **correction/deletion/hold/retention decisions** trước egress để không gửi lại dữ liệu mà purpose hiện tại không cho phép.

## 18. Authentication, authorization và contractual scope

Các lớp kiểm soát có nhiệm vụ khác nhau:

| Lớp | Điều nó chứng minh hoặc thực thi | Không tự chứng minh |
| --- | --- | --- |
| mTLS/OAuth/API key | Kết nối hoặc principal được xác thực | Có quyền đọc mọi asset |
| Partner account ACL | Bên nhận có quyền tới endpoint/topic | Đúng mọi field/tenant |
| JWT claims | Một số claims được issuer chứng thực khi kiểm tra đúng | Dữ liệu của tenant đó thực sự thuộc caller |
| Field-level policy | Allowed columns cho recipient/purpose | Row ownership nếu không đánh giá |
| Row-level policy | Chọn đúng records | Free-text/hidden fields sạch |
| Contract/DPA | Nghĩa vụ sử dụng/xử lý theo thỏa thuận | Payload thực đã tối thiểu |
| Encryption | Bảo vệ dữ liệu trên kênh/lưu trữ | Dữ liệu đã giảm số field |
| Audit | Có chứng cứ hoạt động theo coverage | Mọi bản copy đã xóa |
| Vendor access review | Principal/roles hiện còn hợp lệ | Không có hidden exports |

### 18.1. Không lấy token người dùng đem gửi cho vendor không cần

Một integration chỉ cần eventRef/status không nên copy **Authorization header, session cookie, end-user JWT hoặc refresh token** vào message/body. Token có thể trở thành bearer capability, xuất hiện ở logs và vượt hạn thời gian.

### 18.2. IAM role có thể rộng hơn contract

Một service account có quyền GetObject trên cả bucket không được coi là recipient-specific access chỉ vì ứng dụng hiển thị đúng 1 object. Cần align **IAM resource scope, KMS Decrypt, data contract và application PEP**.

### 18.3. Một quyền đọc không phải quyền chia sẻ tiếp

Recipient được phép read/status không mặc định được export raw, train model, onward share cho vendor khác hoặc dùng cho marketing. Kiểm soát **permitted operations/purpose** và điều khoản kỹ thuật/hợp đồng cần rõ.

## 19. Thẩm định vendor trước khi cấp fields

Một checklist chỉ đánh dấu “có SOC report/encryption” không thay việc xem **bên nhận có cần từng field**.

### 19.1. Cần hỏi vendor

- Task cụ thể là gì? Output, accuracy và latency yêu cầu?
- API có bắt buộc trường nào? Vì sao? Có alternative?
- Có xử lý free-text, attachments, OCR, location hoặc biometric không?
- Storage/training/logs/cache có lưu raw payload không?
- Retention mặc định và lựa chọn giảm retention?
- Có dùng data để cải thiện sản phẩm hoặc huấn luyện mô hình không, theo contract/config?
- Dữ liệu đi qua region/account/provider nào?
- Có subprocessors hoặc external support access nào?
- Có giới hạn scope theo recipient/client project không?
- Có cách tách **test/sandbox/prod** và purge test dữ liệu không?
- Access tokens, keys và encryption thế nào?
- Có audit, deletion/correction API, export history hoặc attestation?
- Có cơ chế trả lại/xóa dữ liệu khi hợp đồng kết thúc?
- Có hỗ trợ **recipient-specific pseudonyms hoặc purpose-bound fields**?
- Nếu provider không thể kiểm chứng xóa backup, họ mô tả giới hạn ra sao?

### 19.2. Không coi vendor documentation là toàn bộ chứng cứ

Vendor có thể công bố retention hoặc region chung nhưng một **endpoint/plan/model/service version** có hành vi khác. Dùng **bản điều khoản áp dụng cho đúng dịch vụ, cấu hình thực tế và thử nghiệm**; nếu chưa xác minh, ghi UNKNOWN/REVIEW thay vì tự khẳng định.

### 19.3. Contract quá rộng tạo khó khăn kỹ thuật

Nếu hợp đồng ghi được dùng “for any business purposes” nhưng integration chỉ cần status, nên làm rõ purpose và onward use trước khi chia sẻ. Không được suy rằng điều khoản hợp đồng tự thay quyền theo field/row hoặc đảm bảo phù hợp luật áp dụng.

### 19.4. Data owner không phải người duy nhất

Khi có dữ liệu nhạy cảm hoặc chuyển dữ liệu ngoài boundary, có thể cần **privacy/legal/security/procurement/compliance** theo governance thực tế. Bài không áp đặt một bộ phận duyệt chung cho mọi tổ chức; phải **định nghĩa approval chain** theo loại thông tin và pháp luật/hợp đồng.

## 20. Subprocessor, onward sharing và recipient graph

Dữ liệu gửi tới Vendor A có thể tiếp tục được xử lý bởi **cloud storage, analytics, OCR, support platform, AI provider, messaging relay hoặc backup contractor**. Field minimization tại điểm đầu giúp giảm rủi ro, nhưng còn cần hiểu quyền chia sẻ tiếp.

~~~mermaid
flowchart TD
    A[Data owner / source] --> B[Approved vendor application]
    B --> C[Operational database]
    B --> D[Support platform]
    B --> E[Observability provider]
    B --> F[AI/OCR processor]
    B --> G[Backup / DR]
    H[Data field and purpose contract] --> A
    H --> B
    I[Subprocessor approval / contract] --> D
    I --> E
    I --> F
    I --> G
    J[Per-target disposition evidence] --> B
    J --> C
    J --> D
    J --> E
    J --> F
    J --> G
~~~

### 20.1. Đường đi không chỉ là storage chính

Vendor có thể không lưu phone trong database nhưng giữ **request body trong APM trace** hoặc support ticket. Contract cần bao gồm **error logs, temporary queues, backups và incident access**, không chỉ production database.

### 20.2. Vendor có nhiều tenants

Một shared SaaS platform có thể dùng chung operational account hoặc analytics pipeline. Hạn quyền **tenant, client account/project, endpoint và data category**, review cross-tenant isolation và service credentials.

### 20.3. Onward transfer không tự hợp lệ vì vendor được duyệt

Vendor A được duyệt không tự cấp phép Vendor B/AI model vendor nhận lại dữ liệu. Khi mở thêm subprocessor, location hoặc purpose, cần **change notification/review theo hợp đồng và chính sách áp dụng**, cùng dữ liệu cụ thể được phép chuyển.

### 20.4. Giảm dữ liệu ở mọi hop khi có thể

Vendor A có thể chỉ cần **status** từ nguồn, nhưng subprocessor tính metrics chỉ cần **count**. Không truyền nguyên status-level per-order dataset nếu aggregate đã đủ; hợp đồng nên nêu **subprocessor-specific minimization** khi áp dụng.

## 21. Data location, region và kiểm soát khi chuyển dữ liệu

Một “data region” cấu hình trong SaaS có thể chỉ là region **storage at rest**. Dữ liệu còn có thể đi qua edge, logs, support, backups, email provider hoặc cross-region DR.

### 21.1. Inventory luồng địa lý

| Thành phần | Câu hỏi |
| --- | --- |
| Source DB | Region/locality và current classification? |
| API ingress | TLS termination/edge processing ở đâu? |
| Vendor application | Project/account/service region nào? |
| Observability/logs | APM/error bodies/metadata được lưu ở đâu? |
| Object storage | Bucket và replica locations? |
| AI/OCR service | Model runtime, logging, subprocessors? |
| External support | Nhân viên/contractor truy cập từ đâu? |
| Backups | DR region, retention, encryption/key access? |
| Exit/export | Vendor trả lại dữ liệu bằng kênh nào? |

### 21.2. Không tự đưa ra kết luận pháp lý chung

Việc chuyển dữ liệu qua biên giới có thể phụ thuộc **quốc gia, loại dữ liệu, vai trò bên nhận, hợp đồng, căn cứ xử lý, biện pháp bảo vệ và luật áp dụng**. Không có quy tắc tổng quát rằng chỉ bật encryption thì đủ, hoặc mọi cross-border share luôn bị cấm.

### 21.3. Region không thay minimization

Dù vendor ở region được phê duyệt, vẫn không được gửi **full entity** khi chỉ cần status. Region giải quyết một chiều rủi ro, không thay field/row/purpose controls.

## 22. Encryption, masking và quyền truy cập khóa

Tăng bảo mật đường truyền/lưu trữ **không thay giảm dữ liệu tại nguồn**:

| Kiểm soát | Công dụng | Điều không tự bảo đảm |
| --- | --- | --- |
| TLS/mTLS | Bảo vệ kết nối và có thể xác thực workload | Field cần thiết/purpose |
| At-rest encryption | Bảo vệ bản lưu | Vendor app/decrypt principal không đọc raw |
| Application/client-side encryption | Giới hạn một số người giữ plaintext | Recipient giữ key không copy data |
| KMS key segregation | Giới hạn phạm vi decrypt | Không lộ qua export hợp lệ |
| Masking | Ẩn một phần value | Không thể tái nhận diện |
| Tokenization | Tách raw và token/map | Mapping/vault không bị lộ |
| Pseudonymization | Giảm direct identifiers | Không còn dữ liệu cá nhân |
| Aggregation | Giảm record-level exposure | Không có small-cell inference |
| Data omission | Không gửi trường không cần | Mọi field còn lại đều vô hại |
| Authenticated fetch | Kiểm soát read khi cần | External downloaded copy tự biến mất |

### 22.1. Thứ tự ưu tiên

Nếu đối tác không cần phone, **bỏ phone** tốt hơn encrypt phone rồi gửi cho đối tác có decrypt key. Nếu cần nhận SMS, xử lý phone trong **notification boundary với quyền và retention riêng**, không đưa phone vào mọi webhook.

### 22.2. Bảo vệ mapping

Tokenization table và recipient reference mapping có thể liên kết token với người thật. Phải có **ACL, secret/key rotation, key custody, audit, retention và deletion**; mapping bị lộ có thể làm mất phần lớn giá trị minimization.

### 22.3. Khóa hết hạn không thu hồi plaintext đã tải

Revoke KMS Decrypt hoặc cho signed URL hết hạn không xóa file/phone mà recipient đã lưu. Khi xử lý kết thúc purpose, cần **disposal/retention obligations** cho copies và evidence thích hợp.

## 23. Retention, purpose expiry và giới hạn lưu trữ bên nhận

Một field được phép chia sẻ hôm nay không mặc nhiên được phép **giữ hoặc sử dụng vô thời hạn**. Minimum shared fields phải đi kèm **minimum retention và processing window**.

### 23.1. Retention gắn với purpose và copy type

| Bản sao | Lý do tồn tại | Kiểm soát |
| --- | --- | --- |
| API request/transit | Gửi dữ liệu | Tránh log raw, hạn retry persistence |
| Producer outbox | Reliable delivery | Cleanup theo publish/recovery policy |
| Retry/DLQ | Xử lý delivery failure | Restricted ACL, expiry và review |
| Vendor operational DB | Thực thi task | Purpose-specific retention |
| Vendor analytics | Có thể là purpose khác | Không auto opt-in, review trước |
| Search/OCR/embedding index | Hỗ trợ chức năng | Field/derived-copy classification |
| Evidence/audit | Chứng minh hành động | Metadata-only, hold/retention riêng |
| Vendor backup/DR | Khôi phục dịch vụ | Backup retention, restore gate |
| Downloaded CSV/PDF | File vật lý ở recipient | Disposal/forwarding restrictions |
| Cached preview/CDN | Performance hoặc rendering | Cache access/invalidation controls |

### 23.2. Không bịa một retention số ngày chung

Thời hạn có thể phụ thuộc **business purpose, hợp đồng, quy định áp dụng, audit obligations, dispute window, legal hold và technical capability**. Bài không tự áp 30/90/365 ngày cho mọi data category; record phải có **approved retentionPolicyRef, owner và expiry/review trigger**.

### 23.3. Retention không đồng nghĩa quyền phục vụ tiếp

Một vendor có thể cần **giữ chứng cứ** nhưng không còn được phép dùng cho marketing hoặc shared dashboard. Tách **preservation, access, processing purpose và deletion**; không để hold mở rộng quyền view/export.

### 23.4. Time-bound data access

Khi partner được cấp một dataset cho một vụ đối soát, hạn grant theo **thời hạn hợp đồng/ticket**, reapproval khi gia hạn; khi kết thúc cần revoke token/share, xác minh effective deny và xử lý copies theo retention policy. Revoke quyền **không thu hồi** bản đã tải.

## 24. Correction, deletion và vendor exit: Không phát lại fields đã bị thu hồi

Source data có thể được sửa, phân loại lại hoặc có quyết định xóa. Một hệ thống share tốt phải cập nhật **consumer state và downstream copies trong phạm vi có quyền**, không coi lần export đầu là bất biến.

### 24.1. Các quyết định cần phân biệt

~~~text
DATA_CORRECTED:
  source field/value has changed
  -> recipient-specific correction/update if required

PURPOSE_EXPIRED:
  stop additional processing and sharing
  -> revoke access, reconcile remaining copies

DELETE_APPROVED:
  apply deletion/disposition to scoped targets
  -> track retention exceptions and backups

HOLD_APPLIED:
  preserve approved evidence under restricted access
  -> do not continue unrelated processing

VENDOR_EXIT:
  stop credentials, exports and onward processing
  -> return/delete data according to agreement and law
~~~

### 24.2. Không gửi lại raw PII trong deletion event

Một control event có thể chứa **recipientScopeRef, assetRef, decisionRef, version và requested operation**, không cần phát lại phone/address. Consumer phải xác minh nguồn và scope; không cho caller tự xóa record bằng một ID không thuộc quyền.

### 24.3. Tombstone không chứng minh erasure vật lý

Trong stream có log compaction, tombstone thường tác động tới state theo key trong quá trình cleanup; nó không chứng minh các **broker segments, backups, exports và external vendor copies** lập tức không còn. Các target cần outcome và evidence riêng.

### 24.4. Tránh hồi sinh dữ liệu khi retry/restore

Nếu vendor xử lý DELETE rồi sau đó replay một webhook cũ chứa address, dữ liệu có thể xuất hiện lại. Cần **current decision ledger, event/version checks, idempotency và restore gates**; không lấy timestamp do client gửi làm authority duy nhất.

### 24.5. Vendor exit checklist

Đối soát **API credentials, OAuth consent, SaaS external guests, cross-account IAM/KMS grants, scheduled exports, active files, data returned/deleted, subprocessors, archived logs và backup restore obligations**. Không kết luận “đã chấm dứt” chỉ vì disable một integration endpoint.

## 25. Audit và logs: Giữ bằng chứng nhưng không nhân bản data thừa

Logs dùng để giải thích ai chia sẻ trường nào cho vendor nào, nhưng không nên **lưu raw payload, signed URL, access token, SQL query binds hoặc full files**.

### 25.1. Mẫu audit tối thiểu

~~~json
{
  "eventRef": "SHARE-AUDIT-SYN-041",
  "action": "THIRD_PARTY_PAYLOAD_SENT",
  "sourceAssetRef": "DELIVERY-ORDER-SYN-041",
  "recipientRef": "PARTNER-STATUS-SERVICE",
  "contractRef": "PARTNER-STATUS-V2",
  "purposeRef": "delivery_status_notification",
  "policyVersion": "MIN-SHARE-V5",
  "fieldSetRef": "STATUS-FIELDS-V2",
  "rowScopeRef": "SYN-APPROVED-SHIPMENTS",
  "resultCode": "DELIVERED_TO_ENDPOINT",
  "evidenceRef": "EVID-SYN-041",
  "time": "2026-11-30T09:00:00Z"
}
~~~

Đây là **schema minh họa**; ngay cả sourceAssetRef/recipientRef có thể là metadata linkable, nên logs cần **RBAC, retention, integrity và cross-tenant protection**.

### 25.2. Chống raw data trong diagnostics

- Không dùng logger.info(order.toString()) hoặc log full HttpEntity.
- Không ghi Authorization header, Cookie, JWT, refresh token.
- Không log pre-signed URL hoặc query signature.
- Không đặt customerId/email làm metric label hoặc trace baggage.
- Không gửi raw matched PII snippets từ DLP scanner vào SIEM.
- Không upload request dumps có thật lên ticket/chat rộng.
- Không sao chép file vendor export vào observability dashboard.
- Không log raw exception của partner nếu error message chứa request body.

### 25.3. Audit không cho biết mọi hành vi downstream

Source log có thể xác minh **gửi request và có phản hồi**, không chứng minh vendor có hoặc không download, lưu backup, chuyển data cho subprocessor hay xóa mọi copy. Báo cáo cần nêu **coverage, unknowns và loại bằng chứng**.

### 25.4. Trace ID không phải quyền truy cập

Correlation ID/tracing baggage có thể từ client, không phải identity được xác thực. Authorization theo **trusted principal, asset/tenant mapping và policy**, không theo chuỗi trong trace metadata.

## 26. DLP và phát hiện field vượt hợp đồng

**Data Loss Prevention (DLP)** có thể kiểm tra payload/file có chứa thông tin nhạy cảm không mong muốn. Tuy nhiên, data minimization không được phụ thuộc hoàn toàn vào scanner regex.

### 26.1. Các lớp kiểm soát bổ trợ

| Lớp | Mục tiêu | Giới hạn |
| --- | --- | --- |
| Field allowlist/typed DTO | Chặn fields ngoài contract ở producer | Free-text được phép vẫn có thể chứa PII |
| JSON/Avro/Proto schema gate | Kiểm tra shape/versions | Không tự biết purpose/tenant |
| Source classification | Gán nhãn data categories | Classification có thể stale |
| DLP content scan | Phát hiện PII trong strings/files | False positives/negatives |
| Document/OCR/metadata scan | Kiểm tra PDF/image derivatives | Không đảm bảo phát hiện tất cả |
| Vendor egress gateway | Policy theo recipient/purpose | Có thể bị bypass bởi direct export |
| IAM/KMS | Hạn đường truy cập | Không tự loại raw field |
| Audit/monitoring | Phát hiện drift/abuse | Coverage phụ thuộc event logs |
| Red-team/test probes | Xác minh negative cases | Không chứng minh mọi lỗ hổng đã hết |

### 26.2. Không mở rộng processor chỉ vì đang quét

Nếu gửi toàn bộ payload Restricted sang một cloud DLP vendor để scan, đó là một **luồng chia sẻ mới** cần review purpose, region, scope, retention và subprocessors. Ưu tiên **static contract enforcement** và scan có bảo vệ tại trusted boundary khi có thể.

### 26.3. Detection khác enforcement

Một detector báo “phone found” không đồng nghĩa share đã bị chặn. Phải ghi riêng **detected, policy decision, enforcement attempted, blocked/quarantined/allowed, downstream delivery và verified result**. Không dùng zero alerts để chứng minh không có data thừa.

### 26.4. Những trường cần scan ngoài body

URL path/query, multipart attachments, object metadata, Kafka key/headers, HTTP redirects, CSV hidden columns, PDF text layer, retry/DLQ, error logs và APM baggage. Phát hiện trường thừa ở consumer **đến quá muộn** để ngăn broker/third-party ingress nhận raw.

## 27. SQL: View cụ thể thay vì cấp SELECT trên toàn bảng

Một partner cần xem status có thể được phục vụ qua **database view có cột và hàng được giới hạn**, hoặc qua API/service projection. Cần quyết định theo kiến trúc; view không tự an toàn nếu role vẫn có quyền bảng nguồn.

### 27.1. Ví dụ PostgreSQL trong sandbox

~~~sql
CREATE SCHEMA IF NOT EXISTS app_private;
CREATE SCHEMA IF NOT EXISTS partner_contract;

CREATE TABLE app_private.delivery_orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    partner_shipment_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    recipient_phone TEXT,
    delivery_address TEXT,
    delivery_note TEXT,
    internal_fraud_score NUMERIC,
    PRIMARY KEY (tenant_ref, order_ref)
);

-- Demo: Một contract cố định cho một partner/tenant.
-- Không phải generic multi-tenant authorization.
CREATE VIEW partner_contract.demo_partner_status_v1
WITH (security_barrier = true)
AS
SELECT
    partner_shipment_ref,
    status,
    updated_at
FROM app_private.delivery_orders
WHERE tenant_ref = 'SYN-TENANT-A';
~~~

Ví dụ **không chèn dữ liệu thật**. View này chỉ là projection cố định, không thay policy khi có nhiều partners, per-order assignments hoặc session roles.

### 27.2. Grant scope cần được review

~~~sql
-- Ví dụ quyền trong sandbox; không phải migration hoàn chỉnh.
CREATE ROLE demo_partner_reader NOLOGIN;

GRANT USAGE ON SCHEMA partner_contract
TO demo_partner_reader;

GRANT SELECT
ON partner_contract.demo_partner_status_v1
TO demo_partner_reader;

REVOKE ALL ON app_private.delivery_orders
FROM demo_partner_reader;

REVOKE ALL ON SCHEMA app_private
FROM demo_partner_reader;
~~~

**REVOKE một role trực tiếp không chứng minh thiếu quyền hiệu lực** nếu còn grants từ PUBLIC, membership, ownership, SECURITY DEFINER functions hoặc connection dùng privileged identity. PostgreSQL view mặc định thường truy cập nguồn theo quyền view owner; với security_invoker (PostgreSQL 15+) semantics khác và có thể đòi quyền bảng trực tiếp. RLS và table owner/BYPASSRLS cũng cần kiểm tra theo phiên bản.

### 27.3. Các negative probes

~~~sql
-- Chạy trong sandbox bằng đúng test login role có membership
-- tương đương demo_partner_reader, không dùng DB admin.
SELECT partner_shipment_ref, status, updated_at
FROM partner_contract.demo_partner_status_v1;
-- EXPECT: only approved fields and tenant rows.

SELECT recipient_phone
FROM app_private.delivery_orders;
-- EXPECT: permission denied for the strictly view-only reader.
~~~

Nếu test chỉ kiểm tra query view trả đúng ba columns, chưa đủ: cần kiểm tra **direct base table denied, other views/functions, wrong tenant, bulk export, row scope và log/CSV copies**.

### 27.4. Tránh SELECT * và schema drift

Một migration thêm field nhạy cảm vào bảng không được tự thêm vào partner export. Versioned contract nên có **explicit column list**, schema diff review và test results. Không dùng fallback “nếu view fail thì SELECT full table bằng admin user”.

### 27.5. SQL view không tự xử lý downstream lifecycle

CSV từ view, cache, read replica, materialized view và backup có thể giữ dữ liệu sau khi nguồn đổi/xóa. Cần **copy inventory, retention và restore reconciliation**, không coi SELECT ít cột là kết thúc quản trị.

## 28. Java/Spring Boot: Explicit DTO và policy trước khi gửi

Đoạn Java 17 sau là **ví dụ thiết kế**, không phải service chạy độc lập. Các interface về authentication/policy/alias mapping cần được triển khai và kiểm thử trong dự án thật.

### 28.1. DTO tối thiểu cho một recipient contract

~~~java
import java.time.Instant;

public record PartnerDeliveryStatusV2(
        String eventId,
        String partnerShipmentRef,
        String status,
        Instant statusTime) {}
~~~

DTO không có **phone, address, free text, payment reference, internalFraudScore**. Khi schema nguồn thêm cột, DTO không tự phát trường mới.

### 28.2. Policy và mapped alias thuộc server-side

~~~java
public record ShareRequest(
        String sourceOrderRef,
        String recipientServiceRef,
        String purposeRef) {}

public record ApprovedShare(
        String tenantRef,
        String sourceOrderRef,
        String recipientServiceRef,
        String purposeRef,
        String contractVersion) {}

public interface ThirdPartySharePolicy {
    ApprovedShare requireApprovedScope(
            AuthenticatedWorkload caller,
            ShareRequest request);
}

public interface PartnerOrderProjection {
    PartnerDeliveryStatusV2 getApprovedStatus(
            ApprovedShare approvedShare);
}

public interface PartnerStatusTransport {
    void send(ApprovedShare approved,
              PartnerDeliveryStatusV2 payload);
}

public final class PartnerStatusSharingService {
    private final ThirdPartySharePolicy policy;
    private final PartnerOrderProjection projection;
    private final PartnerStatusTransport transport;

    public PartnerStatusSharingService(
            ThirdPartySharePolicy policy,
            PartnerOrderProjection projection,
            PartnerStatusTransport transport) {
        this.policy = policy;
        this.projection = projection;
        this.transport = transport;
    }

    public void publish(
            AuthenticatedWorkload caller,
            ShareRequest request) {
        ApprovedShare approved =
                policy.requireApprovedScope(caller, request);
        PartnerDeliveryStatusV2 minimalPayload =
                projection.getApprovedStatus(approved);
        transport.send(approved, minimalPayload);
    }
}
~~~

**AuthenticatedWorkload** là type giả định từ cơ chế identity đáng tin. Triển khai thật phải resolve source/tenant từ database, validate status/ref, map partner-specific ID tại trusted boundary và áp contract version. Không tin caller gửi tenantRef hoặc partner alias bất kỳ.

### 28.3. Những phần mã chưa bao quát

- Runtime authentication, authorization implementation và transaction.
- Recipient endpoint validation, mTLS/OAuth/HMAC, secret rotation.
- JSON Schema validation và body/header/URL size checks.
- Retries/outbox, idempotency, ordering và DLQ.
- Policy fallback behavior và failure quarantine.
- Audit, DLP, metrics, data retention và deletion.
- External vendor copy tracking và contractual protections.
- Enforcement với direct DB/warehouse/storage bypass.
- Token/alias mapping và cross-recipient linkability.
- API/network tests với đúng service principal.

Do đó, **Java DTO ít fields là một lớp tốt nhưng chưa chứng minh cả pipeline an toàn**.

### 28.4. Không dùng Jackson annotations làm toàn bộ ranh giới

Có thể dùng annotations để ẩn fields, nhưng nếu object graph vẫn là OrderEntity thì một thay đổi serializer hoặc nested getter có thể phát dữ liệu mới. Tạo **dedicated external contract DTO** và test exact serialized fields tốt hơn sử dụng entity + blacklist.

## 29. Policy-as-code cho minimum shared fields

Pseudo YAML dưới đây là mô hình quy tắc, **không phải cấu hình có thể chạy trực tiếp** của Spring Security, Kafka, cloud provider hay DLP engine.

~~~yaml
policy_id: minimum_shared_fields
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_recipient: deny
  unknown_purpose: deny
  unknown_field_classification: restrict_and_review
  unapproved_schema_version: quarantine
  untrusted_tenant_from_client: deny
  raw_entity_serialization: forbidden
  unapproved_bulk_export: deny
  raw_signed_url_or_token_in_payload: forbidden
  full_payload_logging: forbidden
  missing_retention_or_vendor_exit_plan: review

contracts:
  - contract_ref: PARTNER-DELIVERY-STATUS-V2
    recipient_ref: APPROVED-STATUS-PARTNER
    purpose_ref: delivery_status_notification
    source_asset_ref: DELIVERY_ORDERS
    approved_fields:
      - eventId
      - partnerShipmentRef
      - status
      - statusTime
    denied_fields:
      - recipientName
      - recipientPhone
      - deliveryAddress
      - deliveryNote
      - paymentReference
      - internalFraudScore
      - supportTicketNotes
    row_scope_ref: PARTNER_ASSIGNED_SHIPMENTS
    precision_ref: APPROVED_STATUS_TIME
    operations:
      - NOTIFY_STATUS
    allowed_schema_versions: [2]
    recipient_alias_required: true
    external_onward_use_requires_review: true
    retention_policy_ref: STATUS_VENDOR_LIFECYCLE
    classification_decision_ref: SHARE-CLASS-V2

verification:
  require_actual_serialized_body_test: true
  require_headers_keys_query_params_test: true
  require_wrong_tenant_negative_test: true
  require_no_direct_raw_table_access: true
  require_vendor_copy_lifecycle_review: true
  require_change_approval_for_added_fields: true
  require_external_egress_destination_review: true
  audit_metadata_only: true
  per_target_disposition_evidence: true
~~~

### 29.1. Mapping từ policy sang enforcement points

| Quy tắc | Enforcement point khả thi |
| --- | --- |
| Allowlist | DTO/serializer/JSON Schema validator |
| Tenant/record scope | Application PDP/DB RLS/authorized query |
| Recipient identity | mTLS/OAuth/partner service account |
| Partner-specific alias | Trusted mapping service |
| Endpoint/region | Egress proxy/network policy |
| Row/bulk limits | API gateway/worker/query policy |
| No raw logs | Logger/APM collector redaction |
| DLP | Pre-egress content scanner |
| Schema version | CI contract checks/registry |
| Retention/exit | Data lifecycle and vendor process |
| Forbidden field tests | Integration tests with actual bytes |
| Onward processor changes | Vendor contract/procurement review |
| Per-target deletion | Reconciliation and evidence ledger |

### 29.2. Policy-as-code không thay business approval

Một policy file có thể đã triển khai nhưng data owner chưa phê duyệt purpose hoặc vendor đã đổi service. Ngược lại, owner đã duyệt contract nhưng producer vẫn **serialize full entity**. Cần cả **decision, enforcement và verification**.

### 29.3. Không đặt secrets trong policy file

Lưu refs/IDs và rule configuration, không nhét production API keys, phone của khách, access tokens hoặc vendor passwords. Contract metadata có thể tiết lộ cấu trúc business, nên cần access theo vai trò.

## 30. Schema change, vendor change và exception management

Một field tối thiểu hôm nay có thể trở thành field thừa hoặc không được phép ngày mai do purpose, dataset, hợp đồng hoặc recipient thay đổi.

### 30.1. Trigger re-review

- Producer thêm hoặc đổi ý nghĩa field.
- Vendor API yêu cầu trường mới.
- Thêm nested metadata, attachment hoặc free-text.
- Thay service account, endpoint, cloud region hoặc AI model.
- Bổ sung subprocessor hoặc onward transfer.
- Mở rộng tenant, country hoặc customer population.
- Chuyển từ status reporting sang marketing/AI training.
- Bên nhận thay retention, logs hoặc backup policy.
- Thêm bulk export, dashboard drill-down, search/warehouse direct access.
- Source classification nâng mức nhạy cảm.
- Data subject correction/deletion/hold ảnh hưởng logic.
- Chuyển từ server-side processing sang client-side download.
- Role/group membership hoặc cross-account trust mở rộng.
- Phát hiện payload không đúng contract qua DLP/incident.
- Cần nâng SDK/serializer làm thay đổi schema output.

### 30.2. Ngoại lệ phải có phạm vi

Một exception có thể ghi **recipient, purpose, fields, rows, time window, reviewer, compensating controls, expiry, evidenceRef và renewal conditions**. Không cấp ngoại lệ “allow all PII” hoặc “vendor trusted forever”.

### 30.3. “Vendor bắt buộc” cần thử alternative

Nếu vendor muốn DOB đầy đủ nhưng use case chỉ là kiểm tra trên một độ tuổi, hỏi họ có hỗ trợ **eligibility flag** hay verification token không. Nếu không, cân nhắc giải pháp khác hoặc review chính thức; không tự hạ toàn bộ nhãn vì API contract external.

### 30.4. Rollback cũng có thể gây rò

Một bản rollback đưa producer về serializer full entity V1 có thể mở lại leakage khi V2 fail. Phải thiết kế **safe fallback: deny/quarantine/retry, old approved projection hoặc tắt chức năng tạm thời**, không tự quay về raw payload rộng.

## 31. Verification: Kiểm tra thực tế từng lớp chia sẻ

Một implementation phải chứng minh **thông tin nào đã được chia sẻ và ai có thể đọc**, không dừng ở code review.

### 31.1. Lớp kiểm tra

1. **Decision:** Owner/recipient/purpose/field list đã được approve?
2. **Source classification:** Có trường mới/unclassified/free-text không?
3. **Row selection:** Tenant, assignments, date range và ownership đúng?
4. **Projection:** Expected allowed fields chính xác, không auto nested fields?
5. **Serialization:** JSON/CSV/Proto bytes có extra properties/hidden data?
6. **Transport:** Headers/query/body/URL/attachments không có secret/PII thừa?
7. **Runtime identity:** Principal có đúng rights, không thể bypass qua DB/API khác?
8. **Recipient:** Correct endpoint/account/region/service, not wrong partner?
9. **Retries/queues:** DLQ không tạo bản raw ngoài policy?
10. **Logs/APM:** Không log full payload/tokens?
11. **Exports/caches:** Materialized CSV, dashboard, file version không chứa extra fields?
12. **Onward copies:** Vendor/subprocessors có retention/delete evidence?
13. **Change/restore:** Schema/replay/backup không hồi sinh raw fields?
14. **Lifecycle:** Hết purpose đã revoke access, xử lý copies theo policy?

### 31.2. Negative cases mạnh hơn happy path

Dùng synthetic tenants A/B có cùng localOrderRef, wrong recipient, unknown field, unexpected nested metadata, raw signed URL, mismatched purpose, expired access và excessive file export. Assert **không gửi request** khi preflight fail, không chỉ nhận HTTP 403 sau khi data đã gửi.

### 31.3. Không chạy test bằng dữ liệu khách hàng thật

Để chứng minh scanner phát hiện phone, dùng **synthetic markers/test-reserved values** và sandbox recipients. Kiểm thử phải tránh tạo thêm disclosure; test network target không được là production vendor endpoint nếu không được phép.

### 31.4. Kết quả VERIFIED có scope

Một kiểm thử JSON body cho thấy đúng fields không chứng minh **PDF attachment**, signed URL hoặc downstream APM logs sạch. Ghi **targetRef, method, policy version, observed outcome, timestamp, verifier identity và unresolved paths**.

## 32. Metrics và dashboard theo dõi oversharing

| Chỉ số | Hữu ích để phát hiện | Giới hạn |
| --- | --- | --- |
| Fields sent per contract | Payload có phình ra? | Ít fields vẫn có thể nhạy cảm |
| Unknown/unclassified fields | Governance drift | DLP có false negatives |
| Forbidden field emission | Schema/serializer regression | Phải giám sát cả nested/headers |
| Consumer count per topic | Fan-out exposure | Một consumer vẫn có thể sai |
| Partner export rows/bytes | Bulk risk | Legitimate workloads có thể lớn |
| Contracts past review date | Approval stale | Review overdue không tự là breach |
| New subprocessor destinations | Onward transfer drift | Cần xác minh thực tế provider |
| Unverified deletion copies | Vòng đời chưa đóng | Inventory có thể chưa đầy đủ |
| External PII events | Recipients nhận sensitive fields | Classification và scope cần đúng |
| API 403 vs delivery outcomes | Authorization behavior | 403 tại một đường không chặn đường khác |
| DLP alert and false-positive rate | Detection quality | Zero alerts không bảo đảm sạch |
| Expired external grants | Quyền còn quá hạn | ACK revoke chưa chứng minh effective deny |
| Outbound schema change frequency | Risk re-review | Semantic change có thể không đổi schema |
| Signed URL leakage in logs | Bearer capability exposure | Scanner không thấy mọi sink |
| Retention/backup lag | Copies còn tồn tại | Không có một SLA áp cho mọi vendor |
| Cross-tenant negative probes | Scope regression | Synthetic tests không exhaustive |
| Vendor exit completion | Credentials/copies tracked | External evidence có giới hạn |
| Policy decision overrides | Exception load | Cần xem purpose và owner |

### 32.1. Tránh metrics labels chứa customer IDs

Metrics nên dùng **contractRef, recipient category, field category, policy version, outcome code, size band** thay email/phone/orderRef. Analytics của chương trình minimization không nên tạo một dataset PII mới.

### 32.2. Đo effectiveness chứ không chỉ bytes

Số byte giảm không phải chuẩn privacy duy nhất. Một chỉ số có ích hơn là **tỷ lệ contracts không phát field ngoài allowlist, % recipient row scopes verified, % downstream copies có disposition rõ và % high-risk changes được review**.

### 32.3. Từ số liệu đến hành động

Khi phát hiện field expansion, hệ thống có thể **quarantine egress, notify contract owner, revert to previously approved projection, run negative tests và investigate historical exports**. Không tự block mọi share hợp lệ chỉ dựa một heuristic thiếu confidence; phải phân biệt policy deterministic với detector risk scoring.

## 33. Ứng phó khi phát hiện chia sẻ thừa dữ liệu cho bên thứ ba

Một sự cố có thể xuất phát từ **serializer thêm field mới, CSV dùng SELECT *, nhầm vendor endpoint, role cấp quyền quá rộng hoặc log chứa raw payload**. Mục tiêu là ngăn data tiếp tục chảy, xác minh phạm vi đã lộ và xử lý copies không tạo thêm disclosure.

### 33.1. Quy trình xử lý theo trường dữ liệu

1. **Phát hiện:** Schema test, DLP alert, đối tác báo, log audit hoặc review contract.
2. **Xác định content:** Field nào không được phép, data category/classification, có direct/indirect identifiers?
3. **Xác minh source/recipient:** Asset, tenant, time range, recipient account/project, onward processors và contract version.
4. **Containment:** Tạm chặn export/webhook sai scope, revoke accidental grants, quarantine retry jobs hoặc chuyển về projection đã duyệt.
5. **Bảo toàn bằng chứng đúng quyền:** Audit metadata, hashes, reference IDs, versions; không đưa raw PII vào ticket rộng.
6. **Đánh giá thực tế:** Có bao nhiêu requests delivered, rows/fields/versions, observed downloads, vendor storage hay logs?
7. **Xem bản sao:** Producer outbox, broker, retry/DLQ, API logs, vendor queues, search, analytics, backup, CDN, downloads.
8. **Sửa nguyên nhân:** Mapper/schema/SQL view, IAM, row policy, egress, change gate.
9. **Đánh giá quyền/credentials:** Nếu token/key lộ, xoay hoặc thu hồi theo plan và blast radius.
10. **Xử lý recipient:** Yêu cầu vendor quarantine/delete/restrict đúng scope và subprocessors theo hợp đồng; ghi response và verification.
11. **Đánh giá nghĩa vụ thông báo:** Theo phân loại, tác động, hợp đồng và pháp luật áp dụng; không tự phát biểu deadline chung.
12. **Regression tests:** Actual serialized bytes, wrong tenant, unknown fields, direct table access, logs và replay.
13. **Đóng theo evidence:** Ghi known, unknown, residual risk và target chưa xử lý; không kết luận mọi copy sạch chỉ từ source code fix.

### 33.2. Phân biệt ba kết luận

| Nhận định | Có thể chứng minh bằng | Không được suy |
| --- | --- | --- |
| Unapproved field was emitted | Captured request/archived payload | Mọi recipient đã đọc |
| Vendor ACK deletion request | Response/ticket/API status | Mọi bản vật lý/subprocessor đã xóa |
| New egress path is clean | Schema/negative/runtime test | Old retry, logs, backup cũng sạch |

### 33.3. Không phát tán thêm dữ liệu trong quá trình điều tra

Nếu một CSV chứa customer contact bị xuất nhầm, đừng tải toàn bộ CSV về máy cá nhân rồi gửi qua chat cho nhóm. Dùng **restricted evidence vault và metadata-only case tracking**; chỉ người có thẩm quyền mới xem raw khi cần.

### 33.4. Root cause cần xem cả con người và kỹ thuật

Ví dụ: Vendor yêu cầu phone và developer thêm vào DTO mà không có field approval. Cần sửa **change-review workflow, data owner signoff, schema pipeline, docs và contract**, không chỉ xóa phone trong code rồi coi vấn đề kết thúc.

## 34. Lộ trình chuyển từ full entity sharing sang minimum fields

Một hệ thống chạy lâu có thể đã gửi full OrderEntity cho nhiều đối tác. Thay đổi không nên phá correctness hay re-send raw history, nhưng cũng không giữ full-entity contract vô thời hạn.

### 34.1. W0 — Inventory và xác định ranh giới

- Tìm source entities/tables/views và integration serializers.
- Liệt kê vendors, partner accounts, endpoints, topics, CSV jobs và SaaS links.
- Xác định dữ liệu thực đã gửi **trong schema, headers, query strings, files và logs**.
- Mapping recipient purposes, retention, contract/law review và subprocessors.
- Liệt kê copy targets, old versions, backups và exports.
- Thu thập safe evidence không copy thêm raw payload.

### 34.2. W1 — Thiết kế projections riêng

- Phỏng vấn business owner và vendor để xác nhận output/task thực cần.
- Lập field decision matrix và row/precision scope.
- Chọn **recipient-specific aliases** và chuyển raw contact sang authorized service nếu phù hợp.
- Viết versioned schema với allowed fields, cấm arbitrary nested metadata.
- Chuẩn bị contract tests, log/egress redaction, role grants và retention plan.
- Đánh giá backward compatibility không đồng nghĩa cho phép extra fields.

### 34.3. W2 — Thử nghiệm trên synthetic multi-tenant data

- Tạo tenants A/B có cùng local orderRef.
- Test send exact allowed fields và wrong-tenant DENY.
- Test unknown/new nested fields không đi ra.
- Test partnerId/alias mapping không trộn account.
- Test file exports, CSV columns, hidden PDF metadata và signed URLs.
- Test retry/DLQ, logs/APM, delayed delivery, external redirect.
- Test revoke, correction, stale replay và restore.
- Test data completeness cho legitimate vendor task.

### 34.4. W3 — Triển khai có kiểm soát

- Ship new **contract V2** với rollout theo recipient/service.
- Chỉ duy trì legacy V1 nếu có thời hạn và risk acceptance rõ.
- Không dùng “dual publish” vô hạn, vì tăng copies và rủi ro.
- Rotate/restrict old credentials, unused topics/exports, staging files.
- Theo dõi DLP/schema mismatch/field emission metrics.
- Nếu V2 fail, dùng **safe rollback** không tự trở lại full raw entity.
- Ghi owner, approvals, deployments và verification results.

### 34.5. W4 — Thu hồi đường cũ và đối soát copies

- Tắt full-entity producer endpoints và broad SQL grants.
- Kiểm tra vendor ingress còn nhận V1 payload không.
- Xử lý old queues, retries, DLQs, archive/BI exports theo retention.
- Xem vendor backup/subprocessor copy status và data return/deletion.
- Diễn tập restore để không hồi sinh old sharing code/data.
- Đóng theo **per-target evidence**, giữ PARTIAL/UNKNOWN nơi chưa thể chứng minh.

### 34.6. Lựa chọn khi vendor không hỗ trợ projection

Nếu partner chỉ có API nhận full data, có thể trao đổi **contract extension, vendor API customization, approved minimal alternate workflow hoặc thay service**. Không tự tạo payload giả thiếu field làm sai dữ liệu quan trọng; cũng không xem vendor technical limitation là bằng chứng dữ liệu thừa được phép.

## 35. Case study: Ba đối tác cùng xử lý một đơn giao vận

### 35.1. Bối cảnh giả định

Một nền tảng giao vận Spring Boot lưu:

~~~text
orders(
  tenant_ref,
  order_ref,
  customer_ref,
  recipient_name,
  recipient_phone,
  recipient_email,
  delivery_address,
  delivery_note,
  status,
  delivery_zone,
  order_total,
  currency,
  payment_reference,
  delivered_at,
  proof_document_ref,
  internal_risk_score
)

share_contracts(
  contract_ref, recipient_ref, purpose_ref,
  allowed_field_set_ref, row_scope_ref,
  retention_ref, policy_version
)
~~~

Có ba recipients:

1. **Partner Status** cần nhận trạng thái và thời gian thay đổi đơn được gán.
2. **Notification Vendor** cần gửi SMS khi đơn giao thành công; có thể cần số điện thoại theo workflow được duyệt.
3. **Payment Reconciliation** cần đối chiếu giao dịch theo reference/amount/currency và trạng thái thanh toán, không cần delivery note.

Ngoài ra có **BI analytics** cần đếm số đơn theo zone và **Support Escalation** đôi khi phải kiểm tra chứng từ. Cả hai không được tự coi là chung quyền với ba recipients trên.

### 35.2. Thiết kế cũ

~~~text
Order Service
  -> JSON.stringify(orderEntity)
  -> shared Kafka topic
  -> Partner Status
  -> Notification Vendor
  -> Payment Vendor
  -> BI
  -> Support Tool
~~~

Một OrderEntity có chứa phone, email, address, free text, proof URL, payment reference và internal risk score. Mỗi consumer có thể nhận dữ liệu vượt purpose, còn **Kafka retries, logs và data lake** giữ các bản phụ. Nếu dùng một shared topic, broker subscription ACL có thể quá rộng.

### 35.3. Data-sharing matrix mới

| Recipient | Approved purpose | Fields cần theo thiết kế mẫu | Fields loại khỏi đường gửi |
| --- | --- | --- | --- |
| Status Partner | Status synchronization | partnerShipmentRef, status, statusTime | Phone, address, note, payment, PDF |
| Notification Vendor | Gửi một thông báo | notificationIntentRef hoặc số liên lạc đúng scoped request + template code; tùy API | Full OrderEntity, fraud score, proof PDF |
| Payment Reconciliation | Đối soát số tiền/giao dịch | partnerPaymentRef, amount, currency, paymentState | Address, note, phone, fraud score |
| BI Analytics | Aggregate delivery performance | timeBucket, zoneBand, orderCount sau inference review | Row-level contact/raw IDs |
| Support escalation | Chứng cứ theo case đã duyệt | scoped caseRef, proof viewer hoặc redacted document | Toàn bucket và all customer notes |
| QA/demo vendor | Thử tích hợp | Synthetic fixtures và fake references | Production snapshot |

Đây là bài tập minh họa, không khẳng định mọi notification vendor cần số điện thoại gửi qua payload. Nếu dùng **restricted contact gateway** và vendor API có thể nhận token, nên cân nhắc phương án đó. Nếu vendor bắt buộc số thật thì cấp đúng workflow/TTL, không đặt trong status topic chung.

### 35.4. Kiến trúc sau cải tiến

~~~mermaid
flowchart TD
    A[(Private order source)] --> B[Data classification and owner catalog]
    A --> C[Verified share decision / row scope]
    B --> C
    C --> D[Status DTO]
    C --> E[Notification intent]
    C --> F[Payment DTO]
    C --> G[BI aggregate]
    D --> H[Status Partner]
    E --> I[Restricted contact gateway]
    I --> J[Notification Vendor]
    F --> K[Payment Vendor]
    G --> L[BI]
    M[Audit/contract ledger] --> C
    N[Deletion/correction ledger] --> C
    N --> H
    N --> J
    N --> K
    N --> L
~~~

### 35.5. Thiết kế data contracts minh họa

~~~json
{
  "contractRef": "PARTNER-STATUS-V2",
  "recipientRef": "STATUS-PARTNER-DEMO",
  "purposeRef": "delivery_status_sync",
  "allowedFields": [
    "partnerShipmentRef",
    "status",
    "statusTime"
  ],
  "rowScopeRef": "ASSIGNED_SHIPMENTS_ONLY",
  "allowedOperations": ["NOTIFY"],
  "classificationDecisionRef": "CLASS-STATUS-V2",
  "retentionPolicyRef": "STATUS-SYNC-LIFECYCLE"
}
~~~

~~~json
{
  "contractRef": "PAYMENT-RECONCILIATION-V1",
  "recipientRef": "PAYMENT-PARTNER-DEMO",
  "purposeRef": "authorized_payment_reconciliation",
  "allowedFields": [
    "partnerPaymentRef",
    "amount",
    "currency",
    "paymentState"
  ],
  "rowScopeRef": "AUTHORIZED_PAYMENT_TRANSACTIONS",
  "allowedOperations": ["RECONCILE"],
  "classificationDecisionRef": "CLASS-PAYMENT-V1",
  "retentionPolicyRef": "PAYMENT-RECON-LIFECYCLE"
}
~~~

Các contracts đều dùng references giả và chưa có quyền thực thi. Mỗi workflow phải resolve **trusted source, tenant và recipient mapping** chứ không dùng client-supplied partnerRef.

### 35.6. Tình huống lỗi cần ngăn

1. Status DTO bị thêm field recipientPhone ở version mới.
2. Partner Status nhận cả tenant B vì query thiếu tenant predicate.
3. Notification worker gửi full CustomerEntity tới provider logs.
4. Payment reconciliation nhận delivery note chứa thông tin sức khỏe.
5. Một endpoint trả signed proof PDF URL cho partner chỉ cần status.
6. BI export có one-row small group và exact timestamps.
7. SaaS support ticket đính kèm CSV có toàn bộ columns.
8. Vendor offboard nhưng OAuth refresh token vẫn hoạt động.
9. Producer rollback về OrderEntity V1 khi endpoint V2 timeout.
10. Một replay job gửi lại file sau khi purpose đã hết.
11. Vendor chuyển raw requests sang AI model khác chưa được review.
12. Source correction/delete không được phản ánh ở downstream.
13. Cấu hình APM ghi full payload dù body gửi đi đã được minimization ở frontend.
14. Một read-only database account vẫn có SELECT full table.
15. Schema unknown metadata được serializer cho qua.

### 35.7. Runbook triển khai

1. Lập inventory fields/recipients/purposes/data copy locations.
2. Phân loại raw và derived fields, bao gồm phone/notes/document metadata.
3. Xác định field needs bằng acceptance criteria cho từng partner.
4. Tạo recipient-specific mappings/aliases và trusted row scopes.
5. Phê duyệt contract versions, subprocessor/region và retention.
6. Tạo DTOs/SQL views/field allowlist với explicit columns.
7. Chặn direct table/legacy export bypass và broad topic subscription.
8. Kiểm tra actual JSON/CSV/files/headers và outbound URLs.
9. Kiểm thử wrong-tenant, added field, unknown schema, replay.
10. Tách notification contact retrieval khỏi status-only fan-out.
11. Hạn log, DLQ, cache, signed URLs và provider copies.
12. Rollout từng recipient và đo contract drift.
13. Thu hồi đường V1 và credentials không còn dùng.
14. Đối soát retention/deletion/correction, backup và vendor exit.
15. Lưu audit/evidence metadata-only cho từng target.
16. Chỉ đóng toàn bộ khi các đường trong phạm vi đã có bằng chứng.

### 35.8. Kết quả nghiệm thu giả định

~~~text
STATUS_PROJECTION_FIELDS:       VERIFIED
STATUS_TENANT_SCOPE:            VERIFIED
PAYMENT_PROJECTION_FIELDS:      VERIFIED
NOTIFICATION_CONTACT_BOUNDARY:  VERIFIED
PRODUCER_OUTBOX_AND_LOGS:        VERIFIED
LEGACY_FULL_ENTITY_KAFKA_TOPIC: PENDING_RETENTION
BI_OLD_EXPORTS:                 PARTIAL
VENDOR_SUBPROCESSOR_COPIES:     UNKNOWN
RESTORE_GATE_REPLAY:            PENDING_TEST
OVERALL:                        PARTIAL
~~~

Trạng thái **PARTIAL** là đúng trong ví dụ này. Không được tuyên bố đã giải quyết mọi exposure chỉ vì DTO mới sạch; bản V1/exports/logs và bên nhận còn cần đánh giá.

### 35.9. Câu hỏi thực hành

1. Vì sao partner chỉ xem status không cần full CustomerEntity?
2. Cùng một field phone được phép dùng trong workflow nào và vì sao không được phát ở topic chung?
3. Bỏ phone nhưng giữ exact GPS/timestamp đã đủ privacy chưa?
4. Tại sao partnerShipmentRef có thể vẫn linkable?
5. Schema backward-compatible có bảo đảm field mới được phép không?
6. Một read-only database role có phải view-only role không?
7. Bên nhận có HTTP 200 nghĩa dữ liệu đã xóa đúng hạn không?
8. Khi nào phải re-review một subprocessor mới?
9. Vì sao signed URL mang risk dù body JSON chỉ có một field?
10. Đối soát correction và deletion có nên gửi full old values không?
11. Nếu vendor cần thêm trường, team cần chứng minh điều gì?
12. Vì sao retry/DLQ và APM phải nằm trong data flow inventory?
13. Một BI COUNT có thể tiết lộ người nào trong tập không?
14. Để đảm bảo row scope, tenantRef nên lấy ở đâu?
15. Những negative tests nào chứng minh không phát field ngoài contract?
16. Kết quả nào phải ở trạng thái UNKNOWN thay vì VERIFIED?

## 36. Bộ kiểm thử end-to-end cho Minimum shared fields

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Partner chỉ cần status | Gửi partnerRef/status/time, không full entity |
| Mapper tự thêm recipientPhone | Contract test FAIL |
| Unknown nested metadata | Reject hoặc review, không auto forward |
| Field mới có label Restricted | Reapproval trước egress |
| Schema JSON additionalProperties=false | Reject unexpected keys trong validator áp dụng |
| JSON Schema format date-time chưa bật | Business validator vẫn kiểm tra thời gian |
| Partner A được gán đơn tenant A | ALLOW đúng row/fields |
| Partner A hỏi đơn tenant B | DENY, không gửi bytes |
| Hai tenant có cùng local orderRef | Không join nhầm tenant |
| Client gửi tenantRef giả | Không được dùng làm authority |
| Operator dùng service admin credentials | Least-privilege guardrail FAIL |
| Vendor role direct SELECT base table | Effective permission probe FAIL |
| API ẩn field nhưng CSV export có field | Cross-channel contract test FAIL |
| Producer rollback về serializer full entity | Safe rollback DENY/quarantine |
| Broker key chứa customer email | Field minimization FAIL |
| Trace baggage chứa user phone | Sanitize/reject |
| Signed document URL trong webhook | Reject, dùng scoped ref |
| Partner only needs evidenceAvailable flag | Không phát raw PDF |
| PDF che ảnh nhưng còn text layer | Document validation FAIL |
| Hidden Excel sheets chứa contacts | Export validation FAIL |
| SQL SELECT * trong partner export | Static/dynamic contract check FAIL |
| CSV free-text bắt đầu formula trigger | Output encoding neutralization test |
| Data mask phone nhưng address còn | Privacy review FAIL |
| Customer hash có dictionary reidentification | Linkability review |
| Một zone có một đơn | Aggregate inference review |
| Exact timestamp không cần thiết | Coarsen theo contract |
| Notification vendor chỉ cần intent token | Không gửi full customer profile |
| Payment vendor nhận deliveryNote | Schema/purpose test FAIL |
| Wrong vendor endpoint configured | Destination allowlist test DENY |
| OAuth connector xin all files | Scope review DENY |
| Vendor account đổi tenant mapping | Revalidate roles/row scope |
| SaaS folder kế thừa external guest | Effective ACL review |
| Cross-region replica mới | Location/processor re-review |
| AI subprocessor thêm model provider | Onward processing approval required |
| DLP gặp OCR file không scan được | REVIEW/QUARANTINE theo policy |
| DLP scanner phát zero alert | Không suy toàn bộ đã sạch |
| Partner webhook retry duplicate | Idempotent outcomes, không thêm fields |
| DLQ ghi raw exception/request | Log copy test FAIL |
| API 401 trả full payload trong error | Security/telemetry test FAIL |
| Partner version V1 vẫn archive | Copy lifecycle tracked |
| Vendor backup retains legacy fields | Not mark disposed verified |
| Source delete rồi stale replay update | Reconciliation chặn data resurrection |
| Source correction đổi phone | Không phát phone tới status partner |
| Source classification nâng Restricted | Trigger contract/field review |
| Expired purpose nhưng token còn | Revoke access + verify deny |
| Revoked access nhưng downloaded CSV còn | External copy status riêng |
| Vendor ACK delete nhưng subprocessor chưa | Overall PARTIAL |
| Retention/hold cùng một asset | Preserve narrowly, stop unrelated sharing |
| Metrics label chứa customerRef | Observability privacy test FAIL |
| BI report filter có thể differencing | Inference/query review |
| Direct table grant cho partner | Access governance FAIL |
| Policy engine unavailable | No fallback to all fields |
| Producer emits valid schema but wrong row | Authorization test FAIL |
| Source status and payment amount mismatched | Contract correctness test FAIL |
| New vendor contract thiếu owner/purpose | DENY/REVIEW |
| Old file download link còn open | Verify effective expiry/invalidation |
| Recovery restores old broad grants | Reapply current policy before serving |
| Test payload dùng contact thật | Test data policy FAIL |
| Provider logs retained outside review | Record UNKNOWN/review |
| Batch archive gồm hidden customer columns | File-content validation FAIL |
| Test shows DTO exact fields only | Không coi toàn pipeline VERIFIED |
| App sends recipient-specific alias | Check mapping and no cross-vendor reuse |
| Schema change request without data category | Governance CI rejects |
| Bulk export vượt approved rows | Deny/approval required |

### 36.1. Given–When–Then

~~~text
Given:
  - status partner đã được duyệt ba fields
  - source entity có thêm recipientPhone và supportNotes
When:
  - producer phát event sau khi schema thay đổi
Then:
  - actual serialized body chỉ có approved field set
  - raw contact/note không vào headers, URL, DLQ hoặc logs
  - schema change không tự mở hợp đồng cho partner

Given:
  - partner A và B có cùng local orderRef=041
  - caller có credential cho partner A
When:
  - partner A yêu cầu dữ liệu tenant B
Then:
  - server-trusted partner-to-resource mapping từ chối
  - không tạo signed URL hay trả payload
  - ghi safe audit metadata, không raw record

Given:
  - data owner sửa một field nhạy cảm của source
  - partner status không có quyền nhận field đó
When:
  - correction propagation chạy
Then:
  - status partner không nhận raw old/new value
  - bên nhận cần correction được xử lý theo contract riêng
  - downstream copies được đối soát theo target

Given:
  - một vendor chính kết thúc hợp đồng
  - backup và subprocessor vẫn có bản của vendor
When:
  - vendor exit workflow thực hiện
Then:
  - credentials/grants/export jobs được revoke
  - mỗi copy target có trạng thái disposition/evidence
  - overall không VERIFIED khi còn external unknowns

Given:
  - một webhook V2 bị lỗi và retry job muốn fallback V1
  - V1 chứa full OrderEntity
When:
  - failure handling chạy
Then:
  - không gửi V1 full payload
  - dùng safe retry/quarantine hoặc approved projection
  - giữ idempotency và log error metadata-only
~~~

## 37. Những sai lầm thường gặp

**Sai lầm 1 — “Chỉ cần vendor ký NDA.”** Bảo mật theo hợp đồng không thay quyết định field và purpose.

**Sai lầm 2 — “Đối tác trusted nên được gửi cả entity.”** Trust cần scope, không có quyền mặc định trên mọi cột.

**Sai lầm 3 — “Field ít nên chắc an toàn.”** Một field token hoặc định danh độc nhất có thể làm lộ quyền.

**Sai lầm 4 — “Đã mask phone là anonymous.”** Địa chỉ, thời gian, join keys, metadata có thể tái nhận diện.

**Sai lầm 5 — “Email gửi cho vendor để họ tự bỏ field thừa.”** Dữ liệu đã vượt boundary.

**Sai lầm 6 — “Một allowlist áp cho mọi vendor.”** Purpose và recipient khác nhau nên fields khác nhau.

**Sai lầm 7 — “Có JSON Schema là đủ.”** Schema không quyết định tenant/record ownership.

**Sai lầm 8 — “Schema compatible nghĩa field mới hợp lệ.”** Business approval và privacy review vẫn cần.

**Sai lầm 9 — “Cấm một số field bằng blacklist là đủ.”** Cột mới có thể không nằm trong blacklist.

**Sai lầm 10 — “Role chỉ đọc nghĩa là chỉ đọc ba cột.”** SELECT trên bảng nguồn vẫn cho quyền rất rộng.

**Sai lầm 11 — “Opaque ID đã không còn là dữ liệu cá nhân.”** Mapping và linkability vẫn có thể tồn tại.

**Sai lầm 12 — “Một URL không chứa PII là vô hại.”** Signed URL là bearer capability và file đích có thể đầy dữ liệu.

**Sai lầm 13 — “PDF đã được che trên hình nên sạch.”** Text layer, OCR và versions có thể còn raw.

**Sai lầm 14 — “Không cần xem retry/DLQ.”** Chúng là các bản sao riêng có retention.

**Sai lầm 15 — “Vendor ở region được duyệt là chia sẻ hợp lệ.”** Region không thay field/purpose authorization.

**Sai lầm 16 — “Mã hóa toàn OrderEntity giải quyết oversharing.”** Người nhận có key vẫn được cấp dữ liệu thừa.

**Sai lầm 17 — “Marketing vendor dùng cùng SaaS với email service nên được dùng dữ liệu contact.”** Mục đích và recipients khác nhau.

**Sai lầm 18 — “Hết hạn URL là mọi file đã bị xóa.”** Downloads, caches và backups tồn tại độc lập.

**Sai lầm 19 — “Vendor ACK tức đã xóa data.”** ACK không chứng minh mọi copies/subprocessors đã xóa.

**Sai lầm 20 — “DLP không báo thì không có leakage.”** False negatives và unscannable formats tồn tại.

**Sai lầm 21 — “SELECT * tiện cho schema evolution.”** Nó có thể tự mở dữ liệu nhạy cảm trong exports.

**Sai lầm 22 — “TraceId mang tenant nên có thể dùng làm auth.”** Tracing metadata không phải nguồn danh tính đáng tin.

**Sai lầm 23 — “Một status event cần toàn bộ lịch sử.”** Phải chứng minh thời gian/record scope theo task.

**Sai lầm 24 — “Có hold nên mọi recipient vẫn được xem.”** Preservation không thay quyền xử lý.

**Sai lầm 25 — “Thay source code xong là đã xử lý dữ liệu cũ.”** Old V1 streams, logs, files và vendor copies còn cần đối soát.

## 38. Checklist trước khi chia sẻ trường dữ liệu cho bên thứ ba

- **Owner:** Có người chịu trách nhiệm cho source asset và contract.
- **Recipient:** Định danh đúng vendor service/account/project/endpoint.
- **Purpose:** Có task cụ thể, không “cần để dùng sau”.
- **Field matrix:** Mỗi field có lý do và classification.
- **Records:** Tenant/resource/case/time-window scope từ nguồn đáng tin.
- **Precision:** Coarse/derived fields nếu đủ cho workflow.
- **Identifiers:** Opaque/recipient-specific reference và linkability review.
- **No full entity:** DTO/SQL explicit fields thay SELECT * hoặc auto serializer.
- **Unknown fields:** Default restrict/review, no arbitrary metadata forwarding.
- **Free text:** Omit khi không cần; scan/review khi thật sự cần.
- **Files:** PDF/OCR/EXIF/attachments/versions được kiểm tra.
- **Sensitive URLs:** Không phát signed URL/token ngoài purpose.
- **Schema/version:** JSON/Avro/Proto/CSV contract và change gate.
- **Authorization:** Verified principal, tenant/record/field permission.
- **Bulk/export:** Giới hạn action, rows, frequency và file copies.
- **Direct paths:** DB roles, cloud IAM, SaaS ACL, warehouse shares được review.
- **Transport:** Authenticated channel, TLS, endpoint allowlist và secrets.
- **Region/subprocessor:** Actual data paths và onward recipients đã review.
- **Encryption/KMS:** Key rights phù hợp; không thay omission.
- **Analytics/AI:** Training/reuse purpose và feature projection được phê duyệt.
- **Logging:** Metadata-only; raw payload/tokens không vào APM/DLQ.
- **DLP:** Pre-egress coverage và uncertainty được quản lý.
- **Retention:** Owner/policy, backup/restore và vendor exit plan.
- **Corrections:** Có thể điều chỉnh dữ liệu sai ở scoped recipients.
- **Deletion:** Tombstones/revoke không tự là physical erasure.
- **Access lifecycle:** Expiry/reapproval và old grants được thu hồi.
- **Exceptions:** Scope, owner, compensating controls và expiry.
- **Test data:** Synthetic examples, không dùng production raw để chứng minh.
- **Negative tests:** Wrong tenant, unknown field, leaked secret, schema drift.
- **Serialization:** Kiểm tra actual body/key/headers/attachments/CSV bytes.
- **Contract monitoring:** Field expansion, changes, drift và unverified exports.
- **Incident:** Có containment và per-target downstream reconciliation.
- **Evidence:** APPROVED, SENT, APPLIED, REVOKED, DISPOSED được phân biệt.
- **Honest closure:** UNKNOWN/PARTIAL khi chưa kiểm chứng external copies.

## 39. Tổng kết

**Minimum shared fields** là một trong những cách thực tế nhất để áp dụng data classification và minimization khi dữ liệu đi qua ranh giới với bên thứ ba: **chọn đúng fields, đúng rows, đúng độ chi tiết, đúng recipient, đúng mục đích và đúng vòng đời**. Nó không chỉ là thiết kế JSON đẹp; nó cần **data inventory, classification, source ownership, policy-as-code, explicit producer projections, trusted tenant/record authorization, contract/version controls và thử nghiệm actual bytes được phát**.

Quy trình triển khai là **xác định nhiệm vụ vendor → lập ma trận trường và bản ghi tối thiểu → chọn transform/alias có kiểm soát → duyệt contract, onward processors và retention → enforce bằng SQL/DTO/gateway/IAM → kiểm thử positive/negative trên body/headers/files/logs → giám sát schema/recipient drift → xử lý correction, revoke, deletion, backups và vendor exit → ghi bằng chứng riêng theo từng target**.

Kết quả mong muốn là bên thứ ba **có đúng thông tin cần để thực hiện nhiệm vụ hợp lệ nhưng không có thêm dữ liệu hoặc quyền truy cập không cần thiết**. Một contract được ký, một API trả HTTP 200 hoặc một DTO không có phone **không tự chứng minh toàn bộ data flow đã được tối thiểu hóa**; những bản sao hoặc đường chia sẻ chưa xác minh cần giữ trạng thái **PENDING, PARTIAL hoặc UNKNOWN** thay vì được tuyên bố an toàn tuyệt đối.




