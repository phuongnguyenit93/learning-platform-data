# Data transfer minimization

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **data transfer minimization (tối thiểu hóa dữ liệu khi truyền/chia sẻ)**, phân biệt việc giảm nội dung truyền với **mã hóa đường truyền, che giao diện, phân quyền đọc, tối thiểu hóa thu thập và xóa bản lưu**.
- Xác định **đường truyền dữ liệu (data flow)**, ranh giới tin cậy, bên gửi, bên nhận, mục đích xử lý, cơ sở/điều kiện chia sẻ, loại dữ liệu và những bản sao phát sinh.
- Thiết kế **transfer contract** theo nguyên tắc chỉ gửi **đúng bản ghi, đúng trường, đúng độ chi tiết, đúng thời điểm, đúng tần suất, đúng người nhận và đúng thời gian cần thiết**.
- Sử dụng **field allowlist, query projection, row filtering, aggregation, masking/redaction, tokenization và reference-based sharing** để giảm lượng dữ liệu trước khi rời nơi kiểm soát.
- Áp dụng kiểm soát tại API, webhook, message broker, batch export, file transfer, ETL/CDC, analytics, OCR, AI/RAG và processor/subprocessor.
- Phân biệt **làm giảm khả năng định danh** với tuyên bố dữ liệu đã ẩn danh; đánh giá khả năng liên kết, suy luận, nhóm nhỏ và tái nhận dạng trong bối cảnh bên nhận.
- Kết nối transfer minimization với **nhãn phân loại, need-to-know, purpose limitation, egress authorization, retention, xóa và thu hồi quyền**.
- Xây dựng **test, giám sát, audit metadata, kế hoạch giảm dữ liệu đã chia sẻ** và quy trình xử lý khi một đích nhận quá nhiều dữ liệu.

Bài thuộc chương **Minimization chia sẻ** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng tới kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, hạn chế thu thập/xử lý/lưu trữ, thực hành masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu test. **Data transfer minimization** tập trung vào thời điểm đặc biệt quan trọng: **trước khi dữ liệu được chuyển từ một bên có quyền kiểm soát sang một dịch vụ, hệ thống, người dùng hoặc tổ chức khác**.

## 1. Data transfer minimization là gì?

**Data transfer minimization** là thiết kế và thực thi việc chỉ chuyển lượng dữ liệu **cần thiết và tương xứng** để một người nhận hoàn thành mục đích được phép, qua kênh được phê duyệt, với phạm vi và thời gian phù hợp.

Từ **transfer** trong bài bao gồm nhiều dạng:

- Backend trả JSON cho web/mobile client hoặc tài khoản hỗ trợ.
- Microservice gửi request cho service khác.
- Producer phát event/webhook tới subscriber hoặc đối tác.
- Job đẩy file CSV, PDF, ảnh hoặc bản backup đến storage/vùng xử lý mới.
- ETL/CDC đồng bộ cơ sở dữ liệu sang warehouse hoặc vendor.
- API gửi document/text tới OCR, ASR, AI/model provider.
- Công cụ RAG gửi chunk tới mô hình và trả câu trả lời cho người hỏi.
- Log, tracing, crash reporter hoặc analytics SDK gửi sự kiện ra collector.
- Người có quyền xuất báo cáo qua email, SFTP hoặc signed URL.

Tại mỗi lần truyền, câu hỏi không chỉ là **“kênh này có an toàn không?”** mà còn là **“bên nhận có thật sự cần tất cả thông tin đang được gửi không?”**.

### Ví dụ đơn giản

Hệ thống hỗ trợ xác minh một ticket. Đối tác xử lý bước tiếp theo chỉ cần biết ticket đã xác minh thành công hay chưa.

**Payload dư dữ liệu:**

```json
{
  "caseId": "CASE-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "customerEmail": "example@example.test",
  "identityDocumentImage": "RAW-DOCUMENT-PLACEHOLDER",
  "identityOcrText": "RAW-OCR-PLACEHOLDER",
  "customerFullProfile": {
    "address": "EXAMPLE-ONLY",
    "phone": "FAKE-ONLY"
  },
  "supportConversation": "EXAMPLE-NONREAL-DATA"
}
```

**Payload được giảm theo mục đích giả định:**

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED"
}
```

Phản hồi thứ hai có ít dữ liệu hơn và tránh gửi ảnh giấy tờ, OCR text, thông tin liên hệ. Tuy nhiên, **`requestRef` vẫn có thể liên kết với cá nhân** trong hệ thống bên nhận; nó không tự là mã ẩn danh. Quyền chia sẻ, việc bên nhận dùng dữ liệu và thời hạn giữ phải được đánh giá riêng.

### Không đồng nghĩa “gửi ít byte nhất”

Một mã ID dài có thể ít tiết lộ hơn ảnh giấy tờ vài kilobyte, dù số byte không nói lên toàn bộ rủi ro. Một bản tổng hợp có thể nhỏ nhưng vẫn tiết lộ thông tin về một người nếu nhóm gồm đúng một thành viên. Mục tiêu là giảm **thông tin vượt nhu cầu**, chứ không tối thiểu hóa kích thước file bằng mọi giá.

## 2. Sáu chiều cần giảm khi truyền

Không chỉ có **giảm cột**. Một hợp đồng truyền dữ liệu có thể giới hạn nhiều chiều độc lập:

| Chiều | Câu hỏi | Cách giảm |
| --- | --- | --- |
| **Trường/thuộc tính (what)** | Có cần ảnh, số định danh, email, địa chỉ, raw payload không? | Field projection, allowlist, masked/derived status |
| **Bản ghi/phạm vi (which records)** | Có cần mọi người, mọi tenant, toàn bộ thời gian không? | Resource/tenant filter, partition, scope theo hồ sơ |
| **Độ chi tiết (granularity)** | Có cần dữ liệu từng người hay chỉ số tổng hợp? | Aggregate, bucket thời gian, giảm độ chính xác |
| **Số lần/tần suất (frequency)** | Có phải gửi toàn bảng mỗi phút không? | Event theo thay đổi, incremental delta, cadence phù hợp |
| **Người nhận/điểm đến (to whom/where)** | Có cần chia sẻ cho mọi consumer, nhân viên vendor hoặc vùng khác không? | Destination allowlist, recipient-specific contract |
| **Khoảng thời gian (how long)** | Bên nhận cần truy cập dữ liệu/bản export bao lâu? | Link có hạn, grant có thời hạn, retention và deletion agreement |

Có thể bổ sung chiều **mục đích, hành động, điều kiện xử lý và tính đúng dữ liệu**. Một dịch vụ được phép nhận `status` để gửi thông báo không tự được chuyển nó sang marketing, profiling hoặc training AI.

### Ma trận đối chiếu

| Hoạt động | Rộng quá mức | Chia sẻ tối thiểu hơn |
| --- | --- | --- |
| Webhook báo trạng thái đơn | Toàn bộ `Customer` và `Order` | `order_ref`, `status`, `occurred_at` |
| API xem ticket | Mọi hồ sơ tenant + mọi cột | Chỉ ticket được phân công, bản view cần thiết |
| BI doanh thu | Raw giao dịch và hồ sơ khách hàng không cần | Số liệu đã tổng hợp và kiểm tra suy luận |
| OCR xác minh | Toàn bộ hồ sơ khách hàng và lịch sử support | Trang/ảnh thực sự cần trích xuất theo workflow |
| Debug lỗi ứng dụng | Full request/response kèm token | Correlation ID, mã lỗi, trạng thái kỹ thuật |
| Đồng bộ danh bạ | Full snapshot theo phút | Delta của trường cần theo sự kiện và mục đích |
| RAG chatbot | Cả index mọi tenant | Chunk đúng quyền, chỉ đoạn cần cho câu hỏi |
| Test vendor integration | Database production thật | Synthetic fixtures với cấu trúc hợp đồng |

Nếu một hoạt động chưa chứng minh nhu cầu dữ liệu, quyết định đúng có thể là **không truyền**, không chỉ truyền một bản đã mã hóa.

## 3. Phân biệt transfer minimization với các kiểm soát khác

| Kiểm soát | Trọng tâm | Vì sao chưa đủ để thay transfer minimization? |
| --- | --- | --- |
| **Collection minimization** | Không thu dữ liệu không cần từ đầu | Dữ liệu đã có có thể vẫn bị chia sẻ thừa |
| **Processing minimization** | Chỉ xử lý trường/record cần trong job | Một bước export tiếp theo vẫn có thể thêm raw field |
| **Access minimization** | Chỉ người có need-to-know được truy cập | Người được truy cập một view không mặc nhiên được xuất bản gốc |
| **Storage minimization** | Không giữ bản sao quá phạm vi/thời gian | Dữ liệu có thể đã được gửi ra trước khi xóa nguồn |
| **Data classification/labeling** | Xác định yêu cầu bảo vệ, rủi ro và phạm vi | Nhãn `RESTRICTED` không tự tạo API field allowlist |
| **TLS/mTLS, encryption** | Bảo vệ một phần rủi ro khi truyền/lưu | Người nhận được giải mã vẫn nhận mọi field đã gửi |
| **Masking** | Che một phần giá trị | Nếu chỉ mask ở frontend sau response, raw đã vượt boundary |
| **Redaction** | Loại thông tin khỏi bản xuất | Phải xác minh text layer/metadata; không mặc định mọi bản đã sạch |
| **Retention/deletion** | Giới hạn thời gian lưu, xóa khi hết purpose | Việc xóa sau đó không khắc phục hoàn toàn lần chia sẻ dư đã xảy ra |

**Bảo mật đường truyền** và **tối thiểu hóa nội dung truyền** phải cùng tồn tại. Ví dụ gửi nguyên ảnh giấy tờ qua HTTPS không có nghĩa đối tác cần hoặc được phép nhận ảnh đó.

## 4. Ranh giới tin cậy và data transfer inventory

Trước khi giảm dữ liệu, cần biết **dữ liệu đi từ đâu tới đâu**. Một lời gọi API nội bộ cũng có thể là ranh giới quan trọng nếu service đích có owner, quyền, retention, logs hoặc processor khác.

### Mô hình một lần truyền

```text
Transfer =
  (source_asset, sending_service, approved_activity,
   receiving_party, destination_system, allowed_fields,
   authorized_rows, transformation, action,
   transfer_trigger_or_schedule, storage_and_retention_policy,
   security_controls, audit_and_revocation)
```

Một mục inventory nên trả lời:

1. **Nguồn:** tài sản, owner, data category, nhãn, lineage và schema version?
2. **Bên gửi:** workload identity, trách nhiệm, nơi chạy, quyền đọc nguồn?
3. **Bên nhận:** ai vận hành, là bộ phận nội bộ hay processor/subprocessor, ai có thể đọc sau đó?
4. **Mục đích:** hoạt động xử lý nào được phê duyệt, kết quả nào cần đạt?
5. **Điều kiện chia sẻ:** quyền, tenant, compartment, hợp đồng và hạn chế áp dụng?
6. **Payload:** trường, loại record, độ chi tiết, file, attachment, metadata?
7. **Kênh và tần suất:** synchronous API, webhook, batch, SFTP, event, message queue?
8. **Chuyển đổi:** projection, redaction, aggregation, tokenization, lấy từ nguồn nào?
9. **Điểm đến:** môi trường production/test, khu vực xử lý, log, backup và cache của bên nhận?
10. **Vòng đời:** bên nhận cần bao lâu, cách sửa/xóa/trả, trách nhiệm với bản sao?
11. **Bằng chứng:** version contract, owner approval, tests, policy decision, audit và kết quả đối soát?

### Không chỉ kiểm kê tuyến “chính”

Một payload có thể đi qua **API gateway, tracing, message broker, retry, DLQ, observability SaaS, ETL staging, cache hoặc thư viện SDK** trước khi đến đích nghiệp vụ. Nếu raw dữ liệu được ghi vào log tại nguồn, việc đích chỉ nhận bản đã che không xóa được **điểm xuất phụ** đó.

## 5. Thiết kế transfer contract theo mục đích

**Transfer contract** mô tả chính xác dữ liệu nào được gửi cho một bên nhận để làm một công việc cụ thể. Nó có thể kết hợp mô tả nghiệp vụ, API/event schema, ràng buộc policy và retention; không nên chỉ là “đã có token API nên gửi được”.

### Những phần bắt buộc nên xem xét

- **Contract ID/version/owner:** ai chịu trách nhiệm cập nhật và duyệt?
- **Activity/purpose:** vì sao gửi; có hoạt động nào khác bị cấm?
- **Data sources/classification:** từ hệ thống và nhóm dữ liệu nào?
- **Recipient/destination:** dịch vụ, tổ chức, môi trường, vùng xử lý, subprocessor?
- **Resource scope:** bản ghi/tenant/workflow nào được phép?
- **Fields/transformations:** trường cụ thể, độ chi tiết, cách che/giảm và những trường bị cấm.
- **Action/frequency:** trả một lần, event thay đổi, định kỳ hay on-demand? Có rate/volume limit?
- **Protection:** xác thực sender/receiver, TLS, quản lý secret, audit và quyền giải mã.
- **Lifecycle:** TTL, retention, xóa/trả dữ liệu, backup và khả năng thu hồi.
- **Approval/evidence:** policy version, kiểm thử, thay đổi được duyệt, tình trạng còn hiệu lực.

### Mẫu YAML minh họa

```yaml
transfer_contract:
  id: CASE-STATUS-TO-PARTNER-V1
  status: REVIEW_REQUIRED
  owner_role: case-data-owner
  processing_activity_id: ACT-VERIFY-CASE-RESULT
  purpose: deliver_verification_status

  source:
    asset_id: CASE-VERIFICATION-RESULTS
    classification_ref: CASE-CLASSIFICATION-V2
    lineage_required: true

  recipient:
    destination_id: APPROVED-PARTNER-API-EXAMPLE
    environment: production
    purpose_allowlist:
      - process_verified_case_status
    destination_review_ref: PENDING-RECIPIENT-REVIEW

  transfer:
    mode: webhook
    trigger: verification_status_changed
    record_scope: approved_case_only
    fields:
      - request_ref
      - verification_status
      - occurred_at
    forbidden_fields:
      - identity_document_image
      - identity_ocr_text
      - customer_full_profile
      - authentication_token
    exclude_unknown_fields: true
    frequency: event_driven
    full_snapshot_allowed: false
    raw_payload_logging: false

  security:
    sender_identity_required: true
    recipient_authentication_required: true
    transport_protection_required: true
    egress_policy_ref: CASE-PARTNER-EGRESS-V1

  lifecycle:
    recipient_retention_policy_ref: PARTNER-STATUS-RETENTION
    deletion_or_return_agreement_ref: PARTNER-DATA-LIFECYCLE
    retry_payload_retention_ref: WEBHOOK-RETRY-RETENTION
    backup_scope_review_required: true

  governance:
    approver_role: authorized-data-owner
    evidence_ref: null
    schema_test_ref: null
    egress_test_ref: null
```

Đây là **mẫu quản trị giả lập**, không phải cấu hình tự chạy của API gateway hay sản phẩm DLP cụ thể. Trạng thái `REVIEW_REQUIRED` và những `*_ref` chưa có bằng chứng thể hiện **chưa được phê duyệt**; không suy ra việc chia sẻ đã được phép hoặc chính sách đã được thực thi.

## 6. Kiến trúc egress: giảm trước khi rời ranh giới

**Egress** là hành động dữ liệu rời một vùng kiểm soát sang người nhận khác. Để giảm truyền dữ liệu thật sự, việc chọn/biến đổi cần diễn ra **trước egress**, không phải ở dashboard của người nhận.

```mermaid
flowchart TD
  A["Nhiệm vụ có mục đích được duyệt"] --> B["Xác thực sender/subject; xác định resource và recipient"]
  B --> C{"PDP: purpose, tenant, action, label, destination?"}
  C -- "DENY / REVIEW" --> STOP["Không tạo/lưu/gửi payload thừa"]
  C -- "ALLOW theo contract" --> D["Query row filter + field projection tại nguồn"]
  D --> E["Mask/redact/aggregate nếu cần"]
  E --> F["Validate output schema + cấm field ngoài allowlist"]
  F --> G{"Kiểm tra DLP/egress đúng đích?"}
  G -- "Không" --> STOP
  G -- "Có" --> H["PEP gửi qua kênh được duyệt"]
  H --> R["Bên nhận kiểm soát quyền, retention và bản sao"]
  H --> LOG["Audit metadata không chứa raw payload"]
  R --> LIFE["Return/delete/reconcile khi hết mục đích"]
```

### Ba thời điểm có thể kiểm soát

1. **Trước khi lấy dữ liệu:** kiểm tra mục đích, entitlement và chọn query/đường đọc hẹp. Tốt nhất là **không tải raw** nếu có thể tránh.
2. **Trước serialization/chuyển đi:** map sang **DTO/event schema dành riêng cho recipient**, loại trường không được phép, kiểm thử nội dung và kích thước.
3. **Tại điểm xuất:** gateway/PEP xác nhận đích, action, policy/version, phân loại, volume và các ràng buộc bổ sung; chặn khi thiếu metadata.

Phía nhận vẫn cần **authorization và retention riêng**; việc gửi ít field không làm cho mọi cách sử dụng ở đích đều hợp lệ. DLP dựa vào mẫu chuỗi có thể hỗ trợ phát hiện nhưng **không thay thế transfer contract và source authorization**.

## 7. Query projection và lọc bản ghi để giảm payload

Một lỗi thường gặp là backend đọc cả entity rồi JSON serializer chỉ lấy vài field. Việc này có thể khiến raw thông tin xuất hiện ở memory, logger hoặc cache; nếu serializer hoặc DTO đổi, field dư có thể bị xuất trở lại.

### SQL tại nguồn

```sql
-- Minh họa: tham số tenant/request được server xác minh.
SELECT
    request_ref,
    verification_status,
    occurred_at
FROM verification_results
WHERE tenant_id = :authorized_tenant_id
  AND request_ref = :authorized_request_ref
  AND status_ready_to_share = TRUE;
```

Nếu cần kiểm tra quan hệ người dùng với hồ sơ hoặc quyền của đối tác, điều đó phải được áp qua policy/source-of-truth đáng tin cậy. Ba cột trong `SELECT` không đủ chứng minh query đúng quyền nếu `WHERE` thiếu phạm vi.

### Anti-pattern SELECT *

```sql
-- Không phù hợp với webhook chỉ cần trạng thái:
SELECT *
FROM verification_results
WHERE status_ready_to_share = TRUE;
```

Query này có thể tải toàn bộ tenant, tài liệu gốc, OCR text và các trường mới được thêm trong tương lai. Một thay đổi schema nguồn có thể biến endpoint “đang hoạt động” thành luồng chia sẻ thêm dữ liệu ngoài dự kiến.

### Projection pushdown: có lợi nhưng không phải cam kết tuyệt đối

Một DB/engine có thể hỗ trợ projection pushdown để không gửi những cột không cần lên ứng dụng. Tuy nhiên query optimizer và kiểu lưu trữ có thể vẫn đọc page/index hoặc cột tham gia `JOIN`/`WHERE`. **Lợi ích thật cần kiểm chứng ở query plan**, và **field-level authorization** vẫn phải được thực thi độc lập.

### Dữ liệu nhạy cảm có thể lộ dù không SELECT

Một API chỉ trả số đếm nhưng cho người gọi filter theo số giấy tờ có thể tiết lộ ai có hồ sơ. Tương tự, `ORDER BY` một điểm bí mật hoặc `GROUP BY` thuộc tính hiếm có thể cho phép suy luận. Cần kiểm soát **được phép filter/group/order theo field nào**, không chỉ field được trả.

## 8. API response: hợp đồng đầu ra chứ không phải entity chung

Một API không nên trả toàn bộ entity vì “client sẽ bỏ phần không dùng”. **Chỉ gửi đúng view được duyệt** cho hành động và người nhận.

### Ví dụ Java/Spring Boot: DTO theo recipient

```java
package com.example.transfer;

import java.time.Instant;

// DTO tối thiểu cho một bên nhận cụ thể.
public record PartnerVerificationStatus(
    String requestRef,
    String verificationStatus,
    Instant occurredAt
) {}

// Bản dữ liệu gốc có thể nhiều field hơn;
// không serialize source entity sang response/webhook.
public interface VerificationStatusReader {
    PartnerVerificationStatus findApprovedStatus(
        String authorizedRequestRef,
        String authorizedTenantRef
    );
}
```

Một service chuyển dữ liệu có thể có thứ tự kiểm tra:

```java
// Pseudocode ở tầng service, không phải ứng dụng chạy độc lập.
public void sendStatus(TransferRequest request) {
    var context = identityService.resolveServerContext(request);
    var contract = transferPolicy.loadApprovedContract(
        "CASE-STATUS-TO-PARTNER-V1"
    );

    transferPolicy.requireAllowed(
        context,
        request.caseRef(),
        contract.recipientId(),
        "share_verification_status"
    );

    PartnerVerificationStatus payload =
        statusReader.findApprovedStatus(
            context.authorizedRequestRef(),
            context.authorizedTenantRef()
        );

    // Serializer chỉ chấp nhận DTO này; không dùng Map/entity mở.
    schemaValidator.requireExactTransferContract(payload, contract);
    destinationClient.sendAuthenticated(contract, payload);

    audit.recordMetadataOnly(context, contract.id(), "TRANSFER_ATTEMPT");
}
```

**Giới hạn:** Ví dụ chưa triển khai outbox, retry, failure audit, race giữa quyết định quyền và gửi, timeout, idempotency, secrets hoặc các trường hợp sau khi bên nhận đã nhận nhưng acknowledgment bị mất. Trong production, contract và authorization phải được thực thi bằng thành phần đáng tin cậy; không tin `recipientId` hoặc `purpose` do client tự khai là đã được phê duyệt.

### Không ghi nguyên payload “để audit”

Một event audit hợp lý có thể lưu `contract_ref`, `asset_ref`, `recipient_ref`, `field_set_version`, `subject_ref`, `decision`, `outcome` và `correlation_id`. Không chép số giấy tờ, ảnh, access token hoặc full response vào log chỉ để biết đã gửi cái gì.

## 9. Webhook và message broker: một event không cần chở cả object

Webhook thường mô tả một **thay đổi trạng thái**, không nhất thiết chứa toàn bộ hồ sơ.

### Event quá rộng

```json
{
  "eventType": "order.status.changed",
  "order": {
    "orderRef": "ORDER-EXAMPLE-101",
    "status": "SHIPPED",
    "customer": {
      "email": "example@example.test",
      "address": "EXAMPLE-ADDRESS",
      "identityDocument": "NOT-A-REAL-DOCUMENT"
    },
    "paymentMetadata": "EXAMPLE-ONLY"
  }
}
```

### Event theo contract tối thiểu

```json
{
  "eventId": "EVT-EXAMPLE-101",
  "eventType": "order.status.changed",
  "orderRef": "ORDER-EXAMPLE-101",
  "status": "SHIPPED",
  "occurredAt": "2026-11-30T10:00:00+07:00"
}
```

**Cần lưu ý:** `orderRef` và `eventId` có thể liên kết ngược với hồ sơ hoặc suy ra hoạt động của người dùng. Chúng vẫn cần quyền, retention và bảo vệ, nhất là khi nhiều bên cùng có mapping.

### Contract JSON Schema minh họa

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "eventId": { "type": "string" },
    "eventType": { "const": "order.status.changed" },
    "orderRef": { "type": "string" },
    "status": {
      "type": "string",
      "enum": ["PLACED", "SHIPPED", "DELIVERED", "CANCELED"]
    },
    "occurredAt": { "type": "string" }
  },
  "required": [
    "eventId",
    "eventType",
    "orderRef",
    "status",
    "occurredAt"
  ],
  "additionalProperties": false
}
```

Schema này là ví dụ contract, không xác minh người nhận có quyền hoặc trạng thái là đúng thực tế. Bộ kiểm thử phải áp contract ở **producer và egress gateway**. `additionalProperties: false` giúp từ chối thuộc tính ngoài danh sách **khi validator thực sự được bật**; nó không tự loại dữ liệu nằm trong log, queue hoặc response khác.

### Retry, DLQ, outbox và bản sao

Một webhook có thể được gửi nhiều lần do retry, nhưng **gửi lại không có nghĩa nên thêm nguyên object**. Cần:

- Giữ schema tối thiểu **cả trong retry/outbox/DLQ**.
- Dùng `eventId` và cơ chế idempotent ở bên nhận.
- Đặt retention/TTL cho payload chờ retry theo policy.
- Không log raw payload khi lỗi HTTP, chữ ký hay retry.
- Kiểm soát destination để tránh gửi nhầm sang staging endpoint hoặc host do client điều khiển.
- Quản lý signing credentials/transport protection riêng với nội dung truyền.
- Đánh giá việc một consumer mới muốn subscribe: cần purpose và contract riêng thay vì mở topic dữ liệu rộng.

**At-least-once delivery** không tự bảo đảm event chỉ đến một lần. Dedup giúp xử lý lặp; không giải quyết quyền xem hoặc việc giữ bản sao ở đích.

## 10. Reference-based transfer: gửi tham chiếu thay vì gửi raw blob

Một cách giảm lượng dữ liệu truyền là gửi **ID tham chiếu và trạng thái**, rồi chỉ cho phép người nhận truy cập nội dung gốc **on-demand qua API có authorization** nếu nhiệm vụ thật sự yêu cầu.

Ví dụ thay vì gửi ảnh giấy tờ trong mọi event `verification.requested`:

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "documentRef": "DOC-OPAQUE-EXAMPLE-03",
  "processingAction": "VERIFY_APPROVED_FIELDS"
}
```

Bên nhận nếu được phê duyệt mới gọi dịch vụ tài liệu qua token/scope phù hợp.

**Tuy nhiên:** gửi một `documentRef` **không tự giảm rủi ro** nếu nó là đường dẫn public, signed URL quá dài hạn hoặc khóa dễ đoán truy cập file gốc. Cần:

1. ID opaque không chứa PII rõ ràng.
2. Resource authorization theo tenant, action, purpose, assignment và người nhận.
3. Grant/signed URL có scope/thời hạn phù hợp; chống direct object access ngoài quyền.
4. Rate/volume controls và audit việc tải thực tế.
5. Cơ chế thu hồi/giới hạn khi nhãn, mục đích hoặc quan hệ thay đổi.
6. Retention/xóa ở storage và cache độc lập với thời hạn của URL.

### Khi không nên dùng reference-based transfer

Nếu bên nhận chỉ cần `verificationStatus`, không cần gửi cả `documentRef`; một tham chiếu tới bản scan có thể mở thêm một năng lực truy cập ngoài nhiệm vụ. Chỉ dùng tham chiếu khi việc truy cập nội dung thực sự cần và được phê duyệt.

## 11. File export, CSV, PDF và SFTP

Chia sẻ file có thể khó thu hồi hơn API response vì người nhận có thể tải, lưu, gửi tiếp hoặc import vào hệ thống riêng.

### Checklist trước khi tạo file

- Người nhận cần **đúng record** nào hay chỉ một tập con theo nhiệm vụ?
- File cần những **cột** nào? Có các trường mặc định tự thêm không?
- Có thể gửi thống kê/tập hợp thay từng người không?
- Các hàng có thuộc **đúng tenant, khoảng thời gian và project** không?
- Tên file, sheet/tab name, custom properties hoặc metadata có chứa PII?
- File có hidden sheet, comment, cell formula, text layer, attachment hoặc object nhúng?
- Link tải, quyền truy cập, thời hạn và số lần tải có phù hợp không?
- Bên nhận có được phép giữ và xử lý lại dữ liệu theo purpose không?
- Dữ liệu có được gửi qua đúng đích, không nhầm môi trường test hoặc email ngoài tổ chức?
- Có cơ chế xử lý việc xóa/trả, export cũ và bản sao ở vendor không?

### Redaction PDF phải là redaction thực

Vẽ hình chữ nhật đè lên số định danh **không đủ** nếu text layer vẫn có thể được chọn/copy, metadata còn thông tin hoặc file có object nhúng. Bản được chia sẻ phải được **xác minh trên chính output/version**, không chỉ dựa vào nhãn của source.

### CSV và spreadsheet có nguy cơ khác

CSV có thể chứa cột ẩn do job export hoặc ký tự được spreadsheet diễn giải thành công thức khi mở. Ngoài mục tiêu bảo mật ứng dụng nhận file, cần kiểm soát schema, giá trị và cách xử lý đầu ra. Không đưa raw email, số giấy tờ hoặc token chỉ vì file thuộc “báo cáo nội bộ”.

### Không để file tạm trở thành kho lưu dài hạn

Export có thể tạo bản tạm trong bucket, spool disk, email attachment, signed URL, log, backup hoặc thư mục shared. Cần **owner, TTL, link expiry, retention và cleanup có kiểm chứng**. Xóa object xuất ở nguồn không tự xóa bản đã được tải về bởi bên nhận.

## 12. ETL, CDC và BI: giảm cả snapshot, tần suất và số hàng

Một job ETL có thể sao chép toàn bộ bảng khách hàng hằng đêm dù BI chỉ dùng doanh thu theo ngày. Đây là **transfer amplification**: raw dữ liệu được nhân bản rộng hơn nhu cầu.

### Ba cách thiết kế

| Thiết kế | Dữ liệu truyền | Vấn đề cần cân nhắc |
| --- | --- | --- |
| **Full snapshot** | Mọi dòng, mọi cột của bảng | Dữ liệu dư, bandwidth, storage, rủi ro và retention tăng |
| **Incremental delta** | Chỉ record mới/đổi | Phải xử lý delete/tombstone, retry, ordering và quyền |
| **Aggregate tại nguồn** | Chỉ chỉ số/số lượng đã tổng hợp | Cần đánh giá nhóm nhỏ và khả năng suy luận |

Một báo cáo tình trạng đơn theo ngày có thể tính ở nguồn hoặc vùng xử lý được phép:

```sql
-- Chỉ minh họa trong môi trường SQL hỗ trợ DATE_TRUNC.
SELECT
    DATE_TRUNC('day', created_at) AS business_day,
    status,
    COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND created_at >= :window_start
  AND created_at < :window_end
GROUP BY DATE_TRUNC('day', created_at), status;
```

Output không cần raw email, địa chỉ, ảnh giấy tờ hay các cột khác. Nhưng **aggregation không tự chứng minh dữ liệu ẩn danh**: nếu filter hoặc kết hợp bảng cho ra nhóm một người, kết quả có thể tiết lộ. Cần giới hạn query, người nhận và kiểm tra rủi ro.

### CDC không mặc nhiên tối thiểu

Change Data Capture (CDC) có thể gửi **before/after image của toàn bộ row** hoặc giá trị cũ dù consumer chỉ cần `status`. Cần kiểm tra cấu hình connector, schema registry, change event, snapshot ban đầu, tombstone và dead-letter payload. Việc “chỉ gửi bản ghi có thay đổi” không có nghĩa “chỉ gửi trường cần”.

### Transfer frequency và window

- Không gửi snapshot mỗi phút khi chỉ cần thống kê cuối ngày.
- Không gửi cả lịch sử khi người nhận chỉ cần cửa sổ thời gian hợp lệ.
- Tránh polling trả lại toàn bộ danh sách không đổi; xem xét event/delta nếu phù hợp.
- Định nghĩa quyền cho dữ liệu lịch sử khi client được phép resync.
- Với sự kiện bị mất, không mặc định mở quyền dump toàn bộ bảng để sửa; thiết kế backfill có scope và review riêng.

Tối ưu hiệu năng và minimization thường đi cùng nhau, nhưng **đúng đắn nghiệp vụ** phải được kiểm chứng khi chuyển từ full snapshot sang delta/aggregation.

## 13. Dữ liệu dẫn xuất, tokenization, hashing và nguy cơ tái định danh

Các phép biến đổi có thể giảm dữ liệu phải gửi, nhưng không nên nhầm chúng với việc tự động loại mọi ràng buộc.

### Masking và redaction

- **Masking:** che khi hiển thị hoặc trên bản được chia sẻ; phải bảo đảm bên nhận không nhận raw field ở đường khác.
- **Redaction:** loại nội dung khỏi bản đầu ra; với tài liệu, cần xác minh layer, metadata và attachment.
- **Truncation/generalization:** giảm độ chính xác ngày, vùng, vị trí hoặc giá trị; vẫn có thể liên kết với nguồn khác.

### Tokenization/pseudonymization

Token có thể thay số định danh bằng mã tham chiếu; mapping nằm ở hệ thống được bảo vệ. Tuy vậy:

- Token ổn định qua nhiều sự kiện có thể cho phép **theo dõi hành vi** và liên kết bản ghi.
- Mapping/vault và quyền truy cập token vẫn phải quản trị.
- Nếu người nhận biết quy luật hoặc có nguồn phụ, có thể tái định danh.
- Pseudonymization **không tự tương đương anonymization**.

### Hashing không phải xóa danh tính

`HASH(email)` với thuật toán xác định có thể hỗ trợ JOIN nhưng **không tự ẩn danh**: email có không gian đoán được, có thể dùng dictionary, hash lặp để liên kết. Nếu mục đích chỉ là báo cáo số lượng, tốt hơn **không gửi hash email**.

### Aggregation và nhóm nhỏ

Một dashboard có tổng doanh thu theo nhóm có thể phù hợp hơn raw giao dịch, nhưng cần kiểm tra:

- Số lượng thành viên trong nhóm và mức hiếm.
- Các bộ lọc liên tiếp hoặc phép trừ hai báo cáo.
- Dữ liệu bên ngoài mà bên nhận có thể ghép.
- Khả năng query lặp nhiều lần để suy ra từng người.
- Giới hạn xem/đăng tải/sử dụng lại theo người nhận và purpose.

### Bảng chọn biện pháp

| Nhu cầu bên nhận | Ưu tiên xem xét | Không tự suy ra |
| --- | --- | --- |
| Biết đã xác minh chưa | `verification_status` | Không cần gửi ảnh/ID gốc |
| Gửi thông báo | Kênh liên hệ cần thiết, trạng thái | Không cần full profile |
| Nhận biết cùng một thực thể giữa các bước được phép | Opaque reference/token có mapping được bảo vệ | Token không tự anonymous |
| Đếm kết quả | Aggregate đã đánh giá suy luận | COUNT không tự ẩn danh |
| Rà soát chứng cứ thật | File/field tối thiểu qua access gateway | Quyền xem chứng cứ không cho phép export mọi file |
| Huấn luyện/test phần mềm | Synthetic data phù hợp kịch bản | Mã giả từ production vẫn có thể liên kết |

## 14. Need-to-know và kiểm soát chia sẻ theo người nhận

Quyền **đọc dữ liệu tại nguồn** không tự là quyền **chuyển dữ liệu tới mọi nơi**. Một agent được xem ticket để hỗ trợ khách hàng có thể không được phép tải danh sách toàn bộ người dùng; một DBA có quyền vận hành backup không mặc nhiên có quyền gửi bản backup sang vendor analytics.

Quyết định chia sẻ cần xét:

```text
TransferAllowed(subject, source_asset, action, recipient, purpose) chỉ khi:
  subject/authentication/role hợp lệ
  AND source_asset/row/tenant/compartment nằm trong phạm vi quyền
  AND action='share/export/transfer' được phép riêng
  AND recipient/destination đã được duyệt cho mục đích này
  AND field_set, granularity và record_scope đúng transfer contract
  AND label và mọi điều kiện xử lý liên quan được đáp ứng
  AND kênh, tần suất, thời hạn và điều kiện khác phù hợp
```

Nếu thiếu classification, owner, recipient review hoặc approval cần thiết, hành vi phù hợp có thể là **DENY/REVIEW**; không lấy “hệ thống đang chạy” làm lý do tự mặc định cho phép.

### Ranh giới tenant và compartment

Hai tài sản cùng nhãn `CONFIDENTIAL` nhưng thuộc hai tenant/dự án khác nhau **không được tùy tiện gộp vào một payload**. Việc nâng output lên `RESTRICTED` không làm phép JOIN/transfer khác tenant trở nên hợp lệ. Cần đánh giá purpose, điều kiện hợp đồng và quyền tạo output; có thể chỉ cho phép thống kê tổng hợp đã kiểm chứng.

### Service account và batch job

Grant cho job phải giới hạn **source, table/field, action, tenant, destination, thời gian**. Việc job chạy không có người dùng tương tác không làm giảm yêu cầu need-to-know. Nếu batch job chỉ gửi số lượng sự kiện, không cấp cho nó quyền export hồ sơ gốc rộng.

## 15. Third-party processor, cloud và chia sẻ qua vùng xử lý

Khi gửi tới một bên nhận bên ngoài, thường có thêm những yếu tố cần đánh giá:

- Vai trò bên nhận và **mục đích xử lý thực tế**.
- Loại dữ liệu, người có dữ liệu liên quan, nhãn, mức nhạy cảm.
- Phạm vi chuyển giao theo hợp đồng hoặc thỏa thuận xử lý.
- **Khu vực xử lý/lưu trữ**, khả năng chuyển tiếp cho subprocessor.
- Nhân viên hỗ trợ hoặc hệ thống con của bên nhận có quyền truy cập hay không.
- Có ghi input/output vào log, cache, training/evaluation hay sản phẩm khác không.
- Retention, xóa/trả dữ liệu, bản backup và cách chứng minh đã xử lý.
- Bảo vệ đường truyền, danh tính, quản trị khóa, điều tra sự cố và quyền truy cập.
- Cách thay đổi contract khi provider đổi tính năng, subprocessors hoặc cách lưu dữ liệu.

**Không khẳng định một cơ chế đơn lẻ đáp ứng toàn bộ pháp luật.** Điều kiện chuyển dữ liệu xuyên biên giới, dữ liệu cá nhân, dữ liệu chuyên ngành và nghĩa vụ thông báo phụ thuộc quy định có hiệu lực trong phạm vi cụ thể. Bài học cung cấp quy trình kỹ thuật để thu hẹp transfer; khi có yêu cầu pháp lý, phải đối chiếu với người có thẩm quyền của tổ chức.

### “Vendor có bảo mật tốt” không phải bằng chứng cần đủ dữ liệu

Một bên nhận có mã hóa, chứng nhận hoặc hợp đồng vẫn **không nhất thiết cần mọi trường**. Phải giải trình nội dung cụ thể được chuyển và khả năng giảm dữ liệu ngay tại nguồn.

## 16. OCR, ASR, AI provider và RAG: giảm trước lời gọi model

Một hệ thống AI dễ gửi quá nhiều dữ liệu vì ứng dụng thường đưa nguyên object vào prompt hoặc tài liệu cho model.

### Ví dụ nhu cầu trích xuất

Nhiệm vụ: xác nhận một ảnh giấy tờ theo workflow được duyệt. Nếu chỉ cần một số trường để đối chiếu, cần xem xét:

1. Có thể sử dụng nguồn kết quả xác minh đáng tin đã có thay vì gửi ảnh không?
2. Có thể **chọn trang/vùng/field cần thiết** trước OCR/model không?
3. Processor có cần biết định danh khách hàng nội bộ, toàn bộ ticket, lịch sử trao đổi không?
4. Có thể gửi mã job opaque thay email hoặc số điện thoại?
5. Có cần gửi output raw OCR về mọi service hay chỉ tạo `verification_status`?
6. Có được phép dùng input cho training/evaluation hoặc lưu prompt/response không?
7. Có thể xác minh xóa bản input/output tạm ở nơi xử lý không?

**Không cắt một phần tài liệu khiến kết quả xác minh sai.** Giảm dữ liệu phải đáp ứng chất lượng và mục đích được phê duyệt; nếu bắt buộc xử lý bản gốc, vẫn phải giới hạn quyền, người nhận, retention và bảo vệ tương xứng.

### RAG: retrieval trước, minimization trước prompt

```mermaid
flowchart TD
  DOC["Nguồn có label, tenant, ACL và purpose"] --> INDEX["Chunk/embedding + source lineage"]
  USER["User + workflow được xác thực"] --> AUTH["Resolve need-to-know, tenant, purpose"]
  AUTH --> FILTER["Retrieval chỉ trên tài nguyên được phép"]
  INDEX --> FILTER
  FILTER --> VERIFY{"ACL/source và output-field policy?"}
  VERIFY -- "Sai/thiếu" --> STOP["Không đưa vào prompt"]
  VERIFY -- "Đúng" --> MIN["Chọn ít chunk/field cần; redaction nếu cần"]
  MIN --> PROVIDER["Model/provider đã được duyệt"]
  PROVIDER --> OUTPUT["Kiểm tra answer, citation, recipients"]
  OUTPUT --> CACHE["Cache có scope, TTL và lineage"]
  DOC --> DELETE["Đổi nhãn/thu hồi/xóa nguồn"]
  DELETE --> INDEX
  DELETE --> CACHE
```

Điểm cần nhớ:

- **Không đưa chunk ngoài quyền vào prompt rồi yêu cầu model “không tiết lộ”.**
- Chunk, snippet, title, citation và embedding có thể là dữ liệu nhạy cảm; không tự gắn `PUBLIC`.
- Model tool call phải kiểm tra quyền như API độc lập, không tin ID/purpose do model tạo.
- Cache phải tách theo subject/tenant, source ACL/version và action phù hợp; không chỉ dùng câu hỏi làm key.
- Training/evaluation là purpose riêng, không tự hợp lệ vì người dùng đã được xem dữ liệu.
- Prompt/output logging và provider retention có thể tạo bản sao mới ngoài hệ thống nguồn.
- Khi nguồn bị xóa hoặc thu hồi quyền, cần xử lý index/chunk/summary/cache theo lineage.
- Nếu chỉ cần trạng thái từ database, **có thể không cần model**; đây là phương án tối thiểu hóa tốt nhất trong một số workflow.

## 17. Log, tracing và observability: một điểm xuất dễ bị bỏ quên

Một API gửi đúng payload tối thiểu tới đối tác nhưng ghi **full request body** vào hệ thống monitoring vẫn tạo transfer dư tới một bên nhận khác.

Các đường rò phổ biến:

- HTTP middleware lưu request/response body, headers, query strings.
- Debug tracing ghi `Authorization`, cookie hoặc token.
- Error reporter đính kèm file, OCR text, user object hoặc prompt.
- APM capture SQL bind values chứa email/số giấy tờ.
- Session replay/analytics SDK thu DOM text.
- DLQ và retry log giữ toàn bộ payload lỗi.
- Cleanup worker in raw path có tên khách hàng.
- Security scanner lưu nguyên secret vào finding ticket.

### Telemetry tối thiểu

```json
{
  "event": "partner_transfer_attempt",
  "contractRef": "CASE-STATUS-TO-PARTNER-V1",
  "destinationRef": "APPROVED-PARTNER-API-EXAMPLE",
  "correlationId": "CORR-EXAMPLE-104",
  "decision": "ALLOW",
  "outcome": "DELIVERED",
  "fieldSetVersion": 1
}
```

Bản ghi này giúp phân tích quyết định mà không sao chép nội dung tài liệu gốc. Nhưng ID/correlation còn có thể liên kết hoạt động con người, nên audit cần **phân loại, quyền, thời hạn lưu và ranh giới bên nhận** riêng.

Không ghi raw secret vào log; với sự cố có khả năng lộ credential, cần quy trình xử lý, thu hồi/rotate khi phù hợp và truy vết các bản sao đã phát sinh.

## 18. Mã hóa, mTLS và authentication của transfer

Dù đã giảm payload, các dữ liệu còn lại vẫn cần bảo vệ phù hợp.

| Cơ chế | Vai trò | Không bảo đảm điều gì? |
| --- | --- | --- |
| **TLS** | Bảo vệ kênh khỏi một số nguy cơ nghe lén/sửa nội dung | Bên nhận không đọc dữ liệu dư; không quyết định purpose |
| **mTLS** | Xác thực hai endpoint qua chứng chỉ khi cấu hình đúng | Recipient đã được duyệt để nhận mọi field |
| **API auth/authorization** | Xác minh người gọi và action | Hợp đồng output thật sự tối thiểu nếu trả entity rộng |
| **Request signing** | Kiểm tra nguồn/tính toàn vẹn thông điệp theo thiết kế | Payload không dư hoặc nơi nhận không lưu quá lâu |
| **Encryption at rest** | Bảo vệ bản lưu ở hệ đích theo mô hình tin cậy | Bản sao không tồn tại hoặc nhân viên vendor không thể giải mã |
| **Short-lived credentials** | Giảm thời gian sử dụng token/grant | Dữ liệu đã nhận trước khi hết hạn bị xóa |
| **Field redaction** | Loại thông tin khỏi bản xuất | Đã xóa mọi bản gốc/log nếu không có quy trình riêng |
| **DLP at egress** | Chặn một số loại nội dung/đích ngoài policy | Detect đầy đủ mọi dữ liệu hoặc suy ra purpose hợp lệ |

Phối hợp **giảm trường/scope** với **kênh an toàn, xác thực bên nhận và kiểm soát bản lưu**. Không nên đánh đổi một lớp lấy lớp khác.

## 19. Thời gian chia sẻ và khả năng thu hồi

Một luồng truyền dữ liệu không kết thúc khi HTTP trả 200. Có thể còn:

- Bản sao của bên nhận, kể cả replica và backup.
- File export trong bucket, browser download hoặc email attachment.
- Cache/CDN, retry, DLQ hoặc object version cũ.
- Các dẫn xuất từ OCR, ETL, BI, vector index và AI summary.
- Ticket hỗ trợ, log và audit đã sao chép nội dung.
- Quyền đã cấp cho processor hoặc nhân viên hỗ trợ bên nhận.

### Đặt vòng đời ngay từ hợp đồng

- **Dữ liệu phải tồn tại bao lâu tại bên nhận?** Trả lời theo mục đích và nghĩa vụ áp dụng.
- **Điểm hoàn tất:** event, giao dịch, đóng ticket, kết thúc hợp đồng hoặc TTL xác định.
- **Sửa đổi/xóa nguồn:** bên gửi thông báo thế nào cho bên nhận?
- **Xử lý bản sao:** phụ trách ai, kênh xác nhận, subprocessor nào cần phối hợp?
- **Thu hồi trực tuyến:** có thể revoke grant, signed URL, API key, cached view nào?
- **Bản đã tải:** giới hạn trách nhiệm và kỹ thuật; không hứa xóa khỏi mọi nơi ngay lập tức.
- **Bằng chứng:** ghi outcome, thời gian, phạm vi, pending copies, exception và legal hold nếu có.

### Xóa source không tự xóa transfer history

Dữ liệu nguồn đã bị xóa có thể vẫn nằm trong bản export/warehouse trước đó. Cần **lineage** để tìm những đích nhận và quyết định xử lý hợp lệ. Ngược lại, một hệ thống phải giữ chứng cứ theo nghĩa vụ có thể không còn cần cho người hỗ trợ truy cập; retention và access minimization là hai quyết định riêng.

## 20. Audit transfer: đủ để giải trình, không nhân bản payload

Audit transfer cần giúp trả lời:

- Ai/which workload khởi tạo transfer?
- Tài sản nguồn, phiên bản phân loại, contract và activity nào?
- Đích thực tế là ai, phiên bản recipient review nào?
- Action và field set được phê duyệt là gì?
- Scope theo tenant, record, khoảng thời gian, số lượng?
- Quyết định `ALLOW/DENY/REVIEW` từ policy version nào?
- Có gửi thành công, retry, lỗi hay bị từ chối tại egress?
- Có xác nhận nhận, lưu, xóa hoặc pending downstream không?

### Mẫu audit event

```yaml
event_id: TRANSFER-EVENT-EXAMPLE-001
event_type: DATA_TRANSFER_ATTEMPT
occurred_at: "2026-11-30T10:15:00+07:00"

actor:
  workload_ref: VERIFIED-CASE-WEBHOOK-PUBLISHER
  initiator_ref: APPROVED-CASE-WORKFLOW

source:
  asset_ref: CASE-VERIFICATION-RESULTS
  classification_ref: CLASSIFICATION-V2
  source_version: 12
  tenant_ref: TENANT-EXAMPLE-A

contract:
  transfer_contract_ref: CASE-STATUS-TO-PARTNER-V1
  purpose_ref: ACT-VERIFY-CASE-RESULT
  field_set_version: 1
  permitted_fields:
    - request_ref
    - verification_status
    - occurred_at

destination:
  recipient_ref: APPROVED-PARTNER-API-EXAMPLE
  destination_policy_ref: CASE-PARTNER-EGRESS-V1

decision:
  policy_version: DATA-TRANSFER-POLICY-V3
  authorization_result: ALLOW
  delivery_result: DELIVERED
  correlation_ref: CORR-EXAMPLE-104

privacy:
  raw_payload_in_audit: false
  audit_retention_policy_ref: TRANSFER-AUDIT-RETENTION

lifecycle:
  recipient_retention_ref: PARTNER-STATUS-RETENTION
  copy_reconciliation_state: NOT_YET_VERIFIED
```

**`DELIVERED` không có nghĩa bên nhận đã xóa bản sao hoặc mọi subprocessor đã đồng bộ.** Event cho biết trạng thái ở phạm vi kiểm chứng được. Việc gửi một event đúng contract vẫn có thể sai nếu user, tenant, purpose hoặc recipient không được phép tại thời điểm thực tế.

### Tránh lạm dụng hash của dữ liệu

Một digest/hash của full payload có thể giúp đối chiếu integrity trong một số workflow, nhưng **cũng có thể tiết lộ sự trùng lặp hoặc cho phép đoán dữ liệu không gian nhỏ**. Nếu cần fingerprint, phải thiết kế theo mục đích, quyền và threat model; không mặc định ghi `SHA256(email)` vào log rồi gọi là vô danh.

## 21. Giám sát transfer minimization và drift

Các thay đổi thường làm payload phình lại: thêm cột entity, serializer mặc định, event version mới, webhook consumer mới, APM debug hoặc job BI “tạm thời” mở raw data.

### Chỉ số nên theo dõi

| Chỉ số | Trả lời câu hỏi |
| --- | --- |
| `approved_transfer_contract_coverage` | Bao nhiêu luồng có contract/purpose/owner/bên nhận được duyệt? |
| `field_allowlist_enforcement_rate` | Các API/webhook/export có chặn trường ngoài hợp đồng không? |
| `unexpected_field_count` | Có trường mới xuất hiện trong output ngoài contract không? |
| `excess_record_count` | Có bản ghi sai tenant/khoảng thời gian/quan hệ bị đưa vào batch không? |
| `raw_sensitive_egress_attempts` | Bao nhiêu lần bị chặn do cố gửi raw tài liệu/secret? |
| `snapshot_to_delta_migration` | Luồng nào đã giảm full snapshot không cần? |
| `recipient_count_by_asset` | Dữ liệu một nguồn đang tới bao nhiêu đích? |
| `transfer_payload_size_trend` | Dung lượng tăng bất thường có phản ánh field mới không? |
| `unapproved_destination_attempts` | Có endpoint/vendor/môi trường chưa duyệt được gọi không? |
| `dlq_payload_age` | Retry/DLQ giữ nội dung nhạy cảm bao lâu? |
| `downstream_delete_ack_pending` | Những bên nhận nào chưa xác minh xử lý bản sao? |
| `export_access_anomalies` | Có bulk export, download quá lớn hoặc sai thời điểm không? |
| `classification_or_schema_drift` | Nguồn nâng nhãn/thêm field nhưng contract chưa được review? |
| `audit_payload_leak_count` | Có raw dữ liệu xuất hiện trong audit/log không? |

Không đặt mục tiêu “giảm payload 80%” thay cho đánh giá nội dung. Một trường nhỏ chứa credential có thể có rủi ro hơn hàng chục trường số liệu tổng hợp.

### Giám sát phải tránh thu dư dữ liệu

Dùng **field IDs, số lượng, version, outcome và recipient IDs có kiểm soát** thay cho log full payload. Nếu cần sample để debug, chỉ sử dụng môi trường/scope được duyệt và dữ liệu synthetic hoặc đã giảm nhạy cảm, với retention rõ.

## 22. Quy trình triển khai data transfer minimization

Một dự án đang gửi dữ liệu rộng thường cần migration có kiểm soát, tránh xóa field đột ngột khiến đối tác không xử lý được.

1. **Inventory transfer flows:** API, event, batch, file, BI, OCR, AI, observability, backup và test.
2. **Xác định source/owner/nhãn:** phân loại theo loại dữ liệu và tác động, xác nhận purpose/recipient.
3. **Phân tích mức cần thiết:** kiểm tra từng field/record, độ chi tiết, tần suất và thời hạn.
4. **Hỏi bên nhận về usage thực tế:** trường nào được dùng, tại bước nào, có phụ thuộc legacy không? Không coi lời nói chung “cần toàn bộ” là đủ.
5. **Thiết kế contract/version:** schema allowlist, row scope, action, recipient, transformations, retention, deletion.
6. **Đưa projection về nguồn:** query/DTO/ETL theo purpose, không truyền raw rồi che tại đích.
7. **Cưỡng chế egress:** authorization, destination allowlist, field schema validation, DLP như lớp hỗ trợ.
8. **Kiểm thử toàn tuyến:** schema diff, direct API, nested JSON, event retry, log, export, processor và inference.
9. **Triển khai theo phiên bản:** cập nhật consumer/đối tác, có deprecation window và tiêu chí đóng bản rộng.
10. **Dừng raw transfer cũ:** chặn đường legacy, thu hẹp quyền service account và audit kết quả.
11. **Xử lý dữ liệu đã chia sẻ:** đánh giá retention/xóa hoặc hạn chế tại storage, BI, log, vendor và backups.
12. **Theo dõi drift:** schema, vendor, purpose hoặc source classification thay đổi sẽ kích hoạt review mới.

### Lộ trình theo từng bước

```mermaid
flowchart LR
  A["Inventory luồng truyền"] --> B["Purpose + recipient + nhãn + owner"]
  B --> C["Field/row/granularity/frequency contract"]
  C --> D["Projection / transform tại nguồn"]
  D --> E["Authz + schema + egress test"]
  E --> F["Triển khai version và migration consumer"]
  F --> G["Tắt luồng raw cũ"]
  G --> H["Reconcile dữ liệu cũ, cache, log, vendor"]
  H --> I["Metrics, audit và review khi thay đổi"]
```

### Backward compatibility không phải lý do giữ raw mãi

Nếu consumer cũ yêu cầu một trường không còn phù hợp, cần xác minh đó là **phụ thuộc hợp lệ** hay thiết kế cũ cần sửa. Trong thời gian migration có thể duy trì interface riêng với quyền hạn chế và thời hạn rõ, không để mọi client mới tiếp tục nhận schema đầy đủ. Nếu không có cơ sở chuyển trường, cần dừng chia sẻ theo quy trình thẩm quyền thích hợp.

## 23. Bảng kiểm thử data transfer minimization

Test dùng **dữ liệu giả**, không gửi ảnh giấy tờ thật, credential còn hiệu lực hay dữ liệu khách hàng production sang vendor.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Partner nhận `verification_status` đúng case | Chỉ nhận field được duyệt và đúng resource |
| Webhook producer thêm `identityOcrText` sau đổi schema | Contract test thất bại; field bị chặn trước egress |
| Backend query `SELECT *` nhưng response chỉ hai field | Data-access test phát hiện overfetch, không chỉ kiểm tra JSON |
| Client tenant A yêu cầu case tenant B | `DENY`; không có bản ghi hoặc metadata nhạy cảm vượt scope |
| Người có quyền `read_masked` gọi bulk export | `DENY` vì action khác |
| Client gửi `allowed_fields=all` hoặc `purpose=approved` | Không mở quyền; server resolve policy/contract |
| Sender chuyển nhầm sang URL staging do request điều khiển | Destination allowlist chặn |
| Event có field ngoài JSON Schema | Producer/gateway reject theo contract |
| Event retry mất acknowledgment và gửi lần hai | Idempotency/dedup xử lý lặp, không tăng thông tin truyền |
| DLQ lưu raw request không qua projection | Test phát hiện rò rỉ; dùng payload đã tối thiểu và TTL |
| Processor chỉ cần trạng thái nhưng nhận documentRef public | Chặn vì reference mở đường truy cập ngoài purpose |
| Signed URL hết hạn nhưng CDN còn cache raw | Test truy cập sau revoke/expiry; có invalidation phù hợp |
| CSV export có hidden column chứa số giấy tờ | Validation phát hiện và không phát hành |
| PDF redaction chỉ che hình nhưng text layer còn | Kiểm thử thất bại, không cho chia sẻ bản đó |
| BI query chỉ trả COUNT nhưng filter theo ID nhạy cảm | Query policy chặn hoặc review suy luận |
| Batch gửi toàn lịch sử thay cửa sổ được duyệt | Chặn scope/volume/frequency ngoài contract |
| CDC after-image chứa full profile | Test cấu hình connector/consumer phát hiện field dư |
| RAG gửi chunk của tenant khác vào model | Chặn trước prompt, không lộ snippet/title/citation |
| Provider AI được phép OCR nhưng tự dùng input cho training | Phải đánh giá/cấu hình theo điều kiện đã duyệt, không mặc định |
| Log lỗi chứa full HTTP body/token | Sanitizer/test phát hiện, không ghi raw |
| Nhãn source nâng lên `RESTRICTED`, contract vẫn cũ | Trigger review/giới hạn egress cho tới khi phù hợp |
| File nguồn xóa nhưng warehouse còn bản raw đã chia sẻ | Lineage/retention workflow xử lý, ghi trạng thái pending |
| Processor chưa xác nhận xóa bản tạm | Không báo `ALL_COPIES_DELETED`; giữ trạng thái cần đối soát |
| Backup restore làm xuất lại event schema cũ | Reapply policy/schema, chặn raw transfer trước khi mở luồng |
| Một danh sách người nhận mới subscribe event | Phải có purpose, entitlement và contract phù hợp |
| Test fixture chứa identifier giả đã được review | Detector không chặn nhầm toàn hệ thống, không tạo allowlist rộng |

### Kiểm tra bốn tầng

1. **Source query:** row scope, field projection và không lấy raw cột không cần.
2. **Serialization:** output thực tế đúng schema, kể cả nested object, null, extension fields và error payload.
3. **Egress:** recipient, action, classification, volume, frequency và contract version đúng.
4. **Recipient/lifecycle:** log/cache/retention và xác minh xóa/trả theo phạm vi có thể kiểm chứng.

Một bộ unit test chỉ xác nhận DTO có ba field **chưa đủ** nếu message broker, log hoặc exporter dùng serializer khác.

## 24. Một số lỗi thiết kế thường gặp

1. **Gửi nguyên entity rồi tin bên nhận bỏ phần dư.** Payload đã vượt ranh giới.
2. **Cho rằng HTTPS/mTLS giải quyết minimization.** Mã hóa không giảm nội dung người nhận thấy.
3. **Không giới hạn tenant/record.** Ít cột nhưng chứa hồ sơ của mọi người.
4. **Chỉ đặt allowlist ở frontend.** API hoặc job trực tiếp vẫn phát dữ liệu raw.
5. **Gửi `SELECT *` vào ETL rồi lọc tại BI.** Staging/backup đã có toàn bộ nội dung.
6. **Dùng event “object-updated” chứa mọi trường.** Một subscriber mới cũng nhận dữ liệu ngoài purpose.
7. **Bỏ qua before-image/CDC snapshot.** Delta vẫn có thể mang thông tin cũ không cần.
8. **Coi token hoặc hash là anonymous.** Mapping/khả năng liên kết vẫn tồn tại.
9. **Coi aggregate là vô hại.** Nhóm nhỏ và truy vấn lặp có thể suy luận.
10. **Chỉ mask tại dashboard của vendor.** Backend vendor vẫn đã nhận raw data.
11. **Gửi document reference công khai.** ID/link có thể mở quyền truy cập bản gốc.
12. **Không kiểm soát metadata/file phụ.** Hidden sheet, PDF text layer, filename, attachment còn nhạy cảm.
13. **Không áp quyền riêng cho export.** Người xem ticket được tải toàn bộ kho dữ liệu.
14. **Tin purpose do client gửi.** Đánh giá theo workflow/source-of-truth phải ở server.
15. **Không kiểm tra recipient destination.** Gửi sai host, môi trường, vùng hoặc subprocessor.
16. **Không kiểm kê SDK/APM/monitoring.** Luồng phụ nhận nhiều dữ liệu hơn đối tác chính.
17. **Giữ full payload trong DLQ vô thời hạn.** Retry trở thành một kho dữ liệu nhạy cảm.
18. **Bỏ qua quyền của service account.** Job có thể gửi hàng triệu record không có review.
19. **Coi output ít cột là công khai.** Một cột còn lại vẫn có thể là số định danh.
20. **Không theo dõi contract version.** Field mới tự xuất hiện khi serializer/schema thay đổi.
21. **Không xử lý transfer cũ.** Người nhận và backup còn raw export từ trước migration.
22. **Tuyên bố thu hồi quyền đồng nghĩa xóa file đã tải.** Bản sao ngoài khả năng kiểm soát tức thời.
23. **Cho phép training/evaluation vì model đã xử lý prompt.** Mục đích sử dụng mới cần đánh giá riêng.
24. **Không kiểm thử cross-tenant và inference.** Chỉ kiểm tra payload shape mà bỏ qua data scope.
25. **Lấy giảm kích thước file làm KPI duy nhất.** Không chứng minh giảm rủi ro hay đúng mục đích.
26. **Không xử lý lỗi không chắc chắn.** Thiếu recipient approval hoặc label lại tự cho gửi.
27. **Giữ trường “để dự phòng” trong contract.** Không giải thích nhiệm vụ và chủ sở hữu.
28. **Xóa raw nguồn ngay sau transfer mà không xét nghĩa vụ.** Tối thiểu hóa không cho phép phá hủy dữ liệu còn cần để đối soát hợp lệ.

## 25. Bài thực hành tổng hợp: chuyển dữ liệu cho đối tác và AI

Một nền tảng thương mại có hệ thống tài khoản, đơn hàng, hỗ trợ và xác minh. Những tài sản:

- **A — `customer_profile`:** email, số điện thoại, địa chỉ, thông tin tài khoản.
- **B — `orders`:** mã đơn, trạng thái, phí, khách hàng liên quan, lịch sử xử lý.
- **C — `identity_document`:** ảnh giấy tờ được thu cho bước xác minh đặc biệt.
- **D — `identity_ocr_text`:** dữ liệu dẫn xuất từ C; có thể chứa số định danh.
- **E — `verification_status`:** kết quả tối thiểu từ hoạt động xác minh.
- **F — `support_tickets`:** trạng thái, tin nhắn, file đính kèm và người được phân công.
- **G — `analytics_report`:** số lượng ticket và đơn hàng theo tuần.
- **H — `rag_chunks`:** dữ liệu tìm kiếm từ F và một phần D, có chunk chưa gắn ACL/tenant.

Các điểm truyền:

1. Webhook đối tác giao hàng nhận toàn bộ A+B mỗi khi trạng thái đơn thay đổi.
2. Đối tác xác minh chỉ cần trạng thái E nhưng API đang gửi C+D+E.
3. BI job sao chép full A+B+F hằng đêm để tính báo cáo G.
4. AI provider được gọi với toàn bộ F và D để trả lời “ticket của tôi đã xong chưa?”.
5. Debug log ghi raw webhook payload; DLQ lưu bản retry nhiều tuần.
6. File CSV export cho nhóm vận hành chứa trường ẩn `identity_document_ref`.
7. Nhà cung cấp OCR có bản input/output, backup và subprocessor; hợp đồng retention chưa được đối chiếu.
8. API cho client chọn `fields` tùy ý và chỉ kiểm tra đã đăng nhập.

### Nhiệm vụ

1. Vẽ **data transfer inventory** cho tám điểm trên: nguồn, người nhận, activity, nhãn, purpose, fields, scope, kênh, thời gian và bản sao.
2. Đề xuất **contract riêng** cho đối tác giao hàng, đối tác xác minh, BI và chatbot; không dùng một schema chung toàn bộ khách hàng.
3. Viết một SQL query chỉ lấy trường cần cho webhook trạng thái đơn, có tenant/resource scope được xác minh; giải thích các kiểm tra policy bổ sung.
4. Đề xuất event schema và cách xử lý CDC delta/retry/DLQ không giữ payload thừa.
5. Phân tích những trường hợp có thể dùng **aggregate, masked field hoặc opaque reference** và khi nào không cần gửi reference.
6. Xác định lý do **TLS, hashing hoặc tokenization** không đủ để chứng minh chia sẻ hợp lệ hay dữ liệu đã anonymous.
7. Thiết kế PEP/PDP và destination allowlist; giải thích hành vi khi metadata bên nhận hoặc nhãn nguồn thiếu.
8. Đưa ra ít nhất ba test dương, sáu test âm và hai test liên quan retention/xóa/restore.
9. Lập một transfer contract YAML có owner, purpose, recipient, fields, scope, frequency, retention và bằng chứng review.
10. Lập kế hoạch migration không phá vỡ consumer hợp lệ và xử lý những bản raw đã gửi cho vendor/BI/log.

### Gợi ý đáp án

| Luồng | Dữ liệu tối thiểu gợi ý | Điều kiện quan trọng |
| --- | --- | --- |
| **Giao hàng** | `order_ref`, trạng thái, thông tin giao nhận thực sự cần theo giai đoạn | Không gửi giấy tờ, support history, mọi đơn của tenant khác |
| **Xác minh** | `request_ref`, `verification_status` nếu đối tác chỉ cần biết kết quả | Không gửi C+D; đánh giá lại nếu provider thực sự cần input OCR |
| **BI** | Số lượng/giá trị aggregate theo kỳ và nhóm được duyệt | Chặn suy luận nhóm nhỏ; không copy full A/F |
| **Chatbot trạng thái** | Kết quả trạng thái theo case được ủy quyền | Có thể lấy trực tiếp từ API; không gửi cả F/D vào model |
| **Log/DLQ** | Metadata lỗi, event schema đã giảm | Không ghi raw payload; TTL/retry có kiểm soát |
| **CSV** | Cột được phê duyệt, không hidden source PII | Kiểm tra file output thực, link và recipient |
| **OCR vendor** | Chỉ input/trường thực sự cần cho activity xác minh | Mục đích, subprocessor, region, retention, xóa/trả |
| **Field-select API** | Server-side view/allowlist | Client không tự thêm raw identity field |

**Test dương:** webhook giao hàng chứa đúng field cần và đúng đơn/tenant; đối tác xác minh chỉ nhận E trong scope; BI nhận dữ liệu tổng hợp được duyệt.

**Test âm:** webhook phát sinh `identityOcrText`; API chấp nhận `fields=all`; client tenant khác lấy đơn; CSV có hidden column; AI prompt chứa OCR text ngoài purpose; DLQ/log lưu raw secret; đối tác mới chưa duyệt vẫn nhận event; query dashboard suy luận nhóm một người.

**Test vòng đời:** khi C/D bị xóa theo chính sách, rà soát bản đã gửi tới OCR, BI, log, index và backup; khi restore snapshot cũ, áp lại current policy và không tái phát webhook rộng.

### Câu hỏi tự kiểm tra

- Có thể gọi một transfer “tối thiểu” vì payload đã mã hóa bằng TLS không?
- Gửi ít cột nhưng gồm mọi tenant có đạt tối thiểu hóa không?
- Token hoặc hash ổn định có luôn là dữ liệu ẩn danh không?
- Gửi `documentRef` có tự an toàn nếu URL public hoặc grant dài hạn không?
- Một event `DELIVERED` có chứng minh processor đã xóa tất cả bản sao không?
- RAG có thể đưa chunk ngoài quyền vào prompt rồi yêu cầu model không tiết lộ không?
- Ngừng gửi field từ hôm nay có tự xóa dữ liệu đã gửi cho warehouse/đối tác hôm qua không?

Cả bảy câu trả lời đều là **không**. Cần kiểm chứng nội dung và ngữ cảnh ở từng đường xuất, quyền của người nhận, mục đích và vòng đời của mỗi bản sao.

## Ghi nhớ

**Data transfer minimization là chỉ chuyển lượng dữ liệu thật sự cần cho một mục đích và người nhận đã được phép, ở đúng phạm vi, độ chi tiết, tần suất và thời gian.** Muốn đạt được điều đó, cần **inventory luồng chia sẻ, transfer contract theo recipient/purpose, row filtering, field projection, biến đổi giảm dữ liệu ở phía gửi, kiểm tra authorization và egress, test schema thực tế**. Mã hóa đường truyền là cần thiết trong nhiều bối cảnh nhưng **không thay thế việc gửi ít thông tin**. Hệ thống phải tiếp tục kiểm soát retry/DLQ, export, log, backup, BI, processor và AI/RAG, đồng thời theo dõi retention, sửa/xóa dữ liệu và bản sao đã phát sinh. Mục tiêu cuối cùng không phải chỉ giảm kích thước payload mà là **giảm thông tin vượt nhu cầu mà mỗi bên có thể biết, giữ, liên kết hoặc sử dụng lại**.
