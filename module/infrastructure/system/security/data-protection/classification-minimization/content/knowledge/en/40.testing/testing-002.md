# Test label propagation – Kiểm thử lan truyền nhãn phân loại dữ liệu xuyên hệ thống

**Test label propagation** là hoạt động kiểm chứng rằng **nhãn phân loại dữ liệu và các ràng buộc gắn với dữ liệu** được nhận diện, bảo toàn, kết hợp, biến đổi hoặc đánh giá lại đúng khi dữ liệu chuyển qua **bảng/cột/bản ghi, truy vấn và JOIN, ETL, CDC, event, API, file export, cache, search index, AI tools, logs, backup và môi trường kiểm thử**. Mục tiêu không phải “mọi nơi đều có một trường label”, mà là chứng minh **mỗi output và bản sao có quyết định classification đáng tin**, các controls theo nhãn được thực thi và những trường hợp thiếu nhãn không bị mặc định chia sẻ rộng.

Ví dụ, cột **customer.contactEmail** được phân loại CONTACT/CONFIDENTIAL ở nguồn. Dịch vụ tạo JSON order-status không cần email nên phải **loại email khỏi response**, nhưng một event **ORDER_UPDATED** nếu dùng full entity có thể mang email sang broker. Sau đó analytics warehouse nhận CDC, search index giữ customerRef, error trace ghi raw body và backup có thể phục hồi giá trị cũ. Một test chỉ kiểm tra nhãn trên schema PostgreSQL có thể PASS, trong khi **dữ liệu thật đã đi qua các đường không có phân loại hoặc quyền tương ứng**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Testing**, bài học này đặt kiểm thử nhãn trong quy trình **data inventory, classification, data minimization, masking/redaction, purpose binding, access control, retention, deletion, log/test-fixture protection và third-party sharing**. Người học sẽ xây được **data-flow graph, propagation policy, test oracle, fixtures synthetic, kiểm thử tự động và bằng chứng audit** để trả lời: dữ liệu được phân loại ở đâu, nhãn còn đúng sau phép biến đổi nào, người nhận có được phép xử lý không, và phát hiện sai lệch bằng cách nào?

> **Nguyên tắc:** **Nhãn không phải bằng chứng cấp quyền**. Một output có nhãn CONFIDENTIAL nhưng vẫn được phát tới public webhook là sai; một output không mang nhãn vì metadata bị mất cũng không tự trở thành PUBLIC. Kiểm thử phải bao phủ **classification decision, runtime enforcement, consumer purpose, provenance và copy lifecycle** trên từng đường dữ liệu được phép.

## 1. Label propagation là gì?

**Label** có thể mô tả nhiều thứ: **data category, confidentiality/sensitivity level, handling restrictions, purpose limitations, tenant/owner binding, retention class, residency** hoặc **source-of-truth provenance**. **Propagation** là việc bảo toàn và xử lý những thuộc tính đó khi dữ liệu được copy, chuyển đổi hoặc kết hợp.

Ví dụ:

~~~text
Source:
  customer.contactEmail
    category = CONTACT
    sensitivity = CONFIDENTIAL
    purpose = CUSTOMER_SUPPORT
    tenant = tenant-A

Transform:
  SELECT customerRef, contactEmail FROM customer
  -> mapping to a support API message

Expected output:
  support.contactEmail
    retains category CONTACT and sensitivity CONFIDENTIAL
    retains approved use/recipient restrictions
    records source lineage and mapping version

Enforcement:
  only authorized support consumer can receive/read/export
  logs and public status endpoints do not contain contactEmail
~~~

Nếu một hệ thống chỉ chép text CONFIDENTIAL mà không hiểu **purpose, recipient và effective role**, vẫn có thể phát dữ liệu sai. Ngược lại, nếu chỉ áp IAM nhưng catalog không biết trường đã phát đi đâu, retention/deletion hay incident response sẽ khó đối soát.

## 2. Tại sao cần kiểm thử riêng propagation thay vì chỉ test classification?

**Classification test** kiểm đúng nhãn của asset tại một thời điểm. **Propagation test** kiểm **cạnh chuyển tiếp giữa assets, phép biến đổi, nhãn output, quyền thực tế và tác động lên bản sao**.

| Test đơn lẻ | Có thể PASS khi nào? | Phần còn thiếu |
| --- | --- | --- |
| DB column label | email được gắn CONFIDENTIAL | API/event có thể drop label hoặc phát email qua raw body. |
| Data catalog scan | 100% tables đã có tags | Stored procedure, JSON path, files, cache/backup có thể chưa được quan sát. |
| API schema test | DTO khai báo đúng allowed fields | Runtime serializer/headers/errors có thể thêm metadata/raw data. |
| Kafka schema registry | Event schema có classification annotation | Broker retention, consumer topic ACL và DLQ có thể sai. |
| Warehouse lineage graph | Source → ETL → output đã có edges | Label combine/downgrade logic có thể sai. |
| IAM test | User bị deny bảng nguồn | User vẫn có thể đọc derived table/CSV đã mất nhãn. |
| Masking test | Field phone trả "***" | Original value có thể còn trong log, mapping vault hoặc backup. |
| Deletion test | Source row đã bị xóa | Replica/search/vector index/replay còn dữ liệu với nhãn cũ. |

Do đó suite cần **test đúng node, edge, transform, output và policy enforcement**; không lấy coverage của một lớp làm bảo đảm cho các lớp còn lại.

## 3. Những loại nhãn cần phân biệt

Một hệ thống có thể dùng từ “label” cho nhiều loại metadata. Cần kiểm riêng từng dimension, tránh một ENUM đơn giản thay mọi ràng buộc.

| Chiều | Ví dụ | Test propagation cần hỏi |
| --- | --- | --- |
| **Data category** | CONTACT, IDENTITY, PAYMENT, LOCATION, FREE_TEXT | Loại dữ liệu đi qua transform có còn được nhận biết? |
| **Sensitivity** | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Có bị downgrade không có decision hoặc thiếu evidence? |
| **Purpose** | ORDER_FULFILLMENT, SUPPORT, ANALYTICS | Recipient có sử dụng đúng purpose đã được duyệt? |
| **Tenant/subject binding** | tenant-A, customerRef opaque | Output có trộn hoặc mất ownership/tenant scope? |
| **Record class** | SUPPORT_TICKET, INVOICE, SECURITY_LOG | Retention có còn đúng sau copy/join? |
| **Residency** | approved region policy ref | Replica, backup, remote support có tuân thủ không? |
| **Restrictions** | NO_EXPORT, NEED_MASKING, HUMAN_REVIEW | Action mới có bị chặn hoặc bảo vệ tương đương? |
| **Provenance** | sourceRef, version, lineage edge | Có truy vết được nguồn, transform và decision không? |
| **Confidence/review state** | VERIFIED, INFERRED, UNKNOWN, STALE | Khi thiếu nhãn/scan thất bại, có fail safe không? |

**Ví dụ nhãn là mô hình minh họa**, không phải taxonomy bắt buộc của mọi tổ chức. Cấu hình thực tế do data owner và governance/security định nghĩa; các ràng buộc retention hoặc pháp lý không thể suy hoàn toàn từ sensitivity.

### Không gom purpose vào nhãn mức nhạy cảm

Hai trường cùng CONFIDENTIAL có thể có **purpose restrictions khác nhau**: contactEmail có thể cần cho support, trong khi internalRiskScore chỉ dành cho fraud review. Kiểm thử phải phân biệt **cùng nhãn mức độ** và **khác quyền chia sẻ**.

## 4. Những phạm vi gắn nhãn và quy tắc truyền

| Scope | Ví dụ | Rủi ro propagation |
| --- | --- | --- |
| **Organization/domain** | Data domain CRM | Nhãn tổng quát che field nhạy cảm hơn. |
| **Database/schema/table** | orders table | Table mixed sensitivity không thể lấy nhãn trung bình. |
| **Column/JSON path** | profile.contacts[*].phone | Nested schema mới bị bỏ sót. |
| **Row/record** | Ticket thuộc một case đang hạn xử lý | Context row-specific bị mất khi UNION/JOIN. |
| **File/object** | orders-export.csv, attachment.pdf | File được export không còn schema labels. |
| **Dataset/batch** | Daily order metrics | Thao tác aggregate có nguy cơ suy luận. |
| **Event/message/header** | ORDER_SHIPPED v2 | Schema label không đi cùng payload/consumer ACL. |
| **API representation** | REST response/GraphQL selection/gRPC | Field được lựa chọn theo audience nhưng nhãn output không ghi nhận. |
| **Derived materialization** | Search/vector index, view | Output mang content/embedding nhạy cảm khác source. |
| **Copy/restore point** | Snapshot, backup, CI artifact | Bản sao có thể phục hồi raw values ngoài policy. |

### Protection floor cho asset hỗn hợp

Một file chứa **99 trường INTERNAL và 1 trường RESTRICTED** thường phải được bảo vệ đủ cho trường nhạy cảm nhất mà người nhận có thể đọc; không lấy trung bình các nhãn. Tuy nhiên **không phải mọi ràng buộc là thứ bậc tuyến tính**: purpose, data region, hold và tenant có thể là tập điều kiện khác nhau cần **compose** hoặc tách output. Test phải dùng rules được duyệt, không tự suy max(level) đủ cho mọi trường hợp.

## 5. Data-flow graph là đơn vị kiểm thử cốt lõi

Đối tượng test hữu ích là **cạnh dữ liệu từ source asset sang output asset, có transform và trust boundary**.

~~~text
Edge E:
  sourceAssetRef
  destinationAssetRef
  fieldMapping / transformationRef
  lineageType = COPY | PROJECT | JOIN | AGGREGATE | MASK | DERIVE
  producerVersion / consumerVersion
  owner / approvedPurpose / recipient / destinationRegion
  expectedLabelDecisionRef
  enforcementPolicyRef
  observedRuntimeEvidenceRef
~~~

### Sơ đồ minh họa

~~~mermaid
flowchart TD
  A["SoR: customer and order fields"] --> B["Approved SQL projection"]
  A --> C["CDC connector"]
  B --> D["REST DTO / GraphQL / gRPC"]
  D --> E["Browser, mobile and partner recipient"]
  C --> F["Broker topic and DLQ/replay"]
  F --> G["Warehouse / materialized views"]
  G --> H["Aggregate reports / BI export"]
  A --> I["Backup / snapshot / QA clone"]
  D --> J["HTTP logs / APM"]
  F --> K["Consumer logs / vendor SaaS"]
  L["Classification registry + policy versions"] --> B
  L --> C
  L --> D
  L --> G
  L --> H
  M["Propagation tests and evidence"] --> B
  M --> C
  M --> D
  M --> F
  M --> I
  M --> J
  M --> K
~~~

**Mọi nhánh cần được quản lý**, kể cả nhánh được thiết kế để không mang dữ liệu (ví dụ logs metadata-only). Tên endpoint hoặc schema registry không mô tả hết data flow khi exception, retry hoặc export tạo thêm bản sao.

## 6. Test oracle: ai định nghĩa expected label?

Một bài test cần **oracle độc lập tương đối với logic propagation đang được kiểm tra**. Nếu lấy nhãn output do chính pipeline tạo ra rồi so với chính nó, test có thể PASS dù cả hai cùng sai.

### Các nguồn oracle đáng tin

1. **Classification registry đã duyệt** với fieldRef ổn định, owner, source schema version, label vocabulary version.
2. **Transformation contract** mô tả field mapping, semantics, allowed declassification và intended audience.
3. **Policy decision** theo action/recipient/purpose/tenant và current lifecycle state.
4. **Golden test cases** sử dụng dữ liệu synthetic với nhãn/expected outputs do người có thẩm quyền review.
5. **Independent inspection** của serialized payload, database/query result và các artifacts có thể quan sát.

### Ví dụ oracle

~~~yaml
expectedPropagation:
  caseRef: "SUPPORT_CONTACT_PROJECTION"
  sourceFieldRef: "customer.contactEmail@schema18"
  transformationRef: "SUPPORT_CONTACT_VIEW@3"
  outputFieldRef: "support.contactEmail@contract3"
  expectedCategories: [CONTACT, LINKABLE_IDENTIFIER]
  expectedSensitivity: CONFIDENTIAL
  expectedPurposeRef: CUSTOMER_SUPPORT
  requiredActionRef: READ_ASSIGNED_TICKET
  allowedRecipientRef: SUPPORT_AGENT_SCOPED
  prohibitedRecipientRefs: [PUBLIC_WEB, MERCHANT_STATUS_WEBHOOK]
  evidenceRef: classification-policy-decision-opaque-24
~~~

**Oracle không chỉ là metadata expectedLabel=CONFIDENTIAL.** Nếu field còn trong public webhook, test phải FAIL dù metadata đầy đủ.

## 7. Phân biệt propagate, reclassify và declassify

| Hành động | Nghĩa | Yêu cầu chứng minh |
| --- | --- | --- |
| **Propagate** | Giữ nhãn/ràng buộc tương ứng với source và transform | Lineage, field mapping, policy preserved. |
| **Compose** | Kết hợp từ nhiều sources/attributes | Rules đúng theo data categories, purpose, label floor, joins. |
| **Reclassify** | Đánh giá mới output vì nội dung hoặc ngữ cảnh thay | Data owner/policy, content evidence, output semantics. |
| **Declassify** | Hạ hạn chế theo quyết định được duyệt | Justification, privacy/inference assessment, approvals và proof transform. |
| **Restrict** | Bổ sung giới hạn do recipient, record, hold, purpose | Effective enforcement và đúng scope. |
| **Drop** | Không tạo/không truyền field không cần | Kiểm serialization/log/cache/exports, tránh hidden copies. |

### Không để transform tự quyết định hạ nhãn

Một function tên maskEmail() không tự biến CONFIDENTIAL thành PUBLIC. Nếu output vẫn là **stable pseudonym, address suffix, device ID hoặc linkable hash**, có thể vẫn nhạy cảm. Test declassification phải có **transformation-specific approval và data risk evidence**, không dùng một if masked then PUBLIC.

## 8. Quy tắc copy/projection: giữ nhãn đúng và chỉ cấp field cần

**Copy 1:1** thường giữ category/sensitivity và restrictions của field nguồn; nhưng destination có thể áp điều kiện riêng về recipient/region/retention. **Projection** chỉ chọn subset, cần kiểm tra cả việc field **bị loại thực sự không đi qua**.

### Ví dụ input

~~~json
{
  "orderRef": "order-test-a-001",
  "status": "SHIPPED",
  "customerEmail": "synthetic@example.invalid",
  "identityDocumentRef": "doc-test-opaque-5",
  "internalRiskScore": 82
}
~~~

### Expected status response

~~~json
{
  "orderRef": "order-test-a-001",
  "status": "SHIPPED"
}
~~~

Nếu test chỉ kiểm **response orderRef có label** mà không assert các **forbidden fields absent**, nó có thể không phát hiện over-sharing. Kiểm tra **root + nested JSON paths, headers, errors, export variants và downstream caches**.

### Source vẫn giữ nhãn

Không vì DTO không chứa identityDocumentRef mà xóa classification của source table; các systems khác có thể đọc/backup dữ liệu gốc. Output có data footprint riêng nhưng **lineage phải còn đủ để quản trị sửa/xóa và khôi phục**.

## 9. Kết hợp nhãn khi JOIN/UNION và tạo thuộc tính suy luận

Một phép JOIN có thể tăng khả năng liên kết dù mỗi bảng đầu vào chỉ chứa identifiers ít nhạy cảm.

| Biến đổi | Ví dụ | Kiểm thử bắt buộc |
| --- | --- | --- |
| **JOIN** | customerRef + deviceRef + orderLocation | Phân loại output theo linkability, inferred attributes và scope. |
| **UNION** | Ghép customer exports từ nhiều tenants | Không làm mất tenant/owner binding; action export hợp lệ. |
| **GROUP BY** | count theo location/day | Đánh giá small groups/inference, output contract. |
| **WINDOW** | Top purchase behavior ranking | Ranking có thể tiết lộ inferred profile. |
| **ENRICH** | Add device fingerprint or fraud score | New category/recipient/purpose restrictions. |
| **MERGE** | Consolidate identities from CRM and billing | Mapping/multi-source retention và authorized joins. |
| **UNNEST** | JSON arrays thành rows | Không bỏ nhãn nested field hoặc đảo owner context. |
| **HASH/ENCODE** | Email thành hash để match | Linkability persists; không tự declassify. |

### Nhãn “max(source levels)” chỉ là một phần

Đối với confidentiality level có thứ bậc, policy có thể dùng **least upper bound/protection floor**. Tuy nhiên JOIN có thể tạo một **sensitive inferred attribute** không có ở source dưới dạng field riêng, nên test cần xét **semantics** thay vì chỉ tính max. **Purpose/tenant/region constraints** cũng không gộp được bằng phép max số học.

## 10. Aggregation và masking: bài test hạ nhãn cần independent review

Aggregation thường giảm độ chi tiết, nhưng dữ liệu nhóm nhỏ, repeated queries hoặc unique combinations có thể suy ra thông tin cá nhân. Masking có thể che một trường mà vẫn để raw value ở output khác.

### Bốn test khác nhau

1. **Transformation correctness:** masked/aggregated fields đúng theo contract?
2. **Residual data risk:** có raw PII, quasi-ID, stable token, rare groups, inference path?
3. **Declassification authorization:** data owner/privacy reviewer đã duyệt downgrade cho use case/recipient cụ thể?
4. **Runtime enforcement:** output/historical copies/exports/logs có sử dụng effective label/permissions mới?

### Ví dụ

~~~text
Input:
  1 payment row + exact timestamp + district + product = CONFIDENTIAL

Proposed output:
  one-row district/day aggregate with count = 1

Do not automatically:
  label = PUBLIC because output has only count

Review:
  minimum group size and differencing risk (context-specific)
  auxiliary data held by consumer
  query budget, row filters, output disclosure and purpose
~~~

Không có ngưỡng nhóm chung nào tự chứng minh ẩn danh hoặc luôn thỏa yêu cầu pháp lý; bài test phải dựa **policy, threat model và recipient**.

## 11. Unknown, missing, conflicting và stale labels

Trong hệ thống phân tán, việc thiếu nhãn có thể do **schema evolution, catalog lag, parser không nhận dạng, producer lỗi, registry outage hoặc event version cũ**. Test cần phân biệt **UNKNOWN** với **PUBLIC**, và phân biệt **mâu thuẫn nhãn** với **đã được declassify**.

| Trạng thái | Ví dụ | Expected test outcome |
| --- | --- | --- |
| **KNOWN_VERIFIED** | Field identity và category đã review theo schema version | Cho phép propagation theo policy. |
| **INFERRED_UNVERIFIED** | Detector đoán phone do pattern | Review và giữ protection floor bảo thủ. |
| **UNKNOWN_SOURCE** | Blob từ vendor không có provenance | Quarantine/restrict, không public. |
| **UNKNOWN_FIELD** | JSON path mới | Chặn egress không duyệt, mở review. |
| **MISSING_LABEL** | Serializer bỏ labelRef | Không suy data low-risk, test fail. |
| **STALE_VERSION** | Producer schema v4, registry v3 | Không auto-approve field drift. |
| **CONFLICT** | Source RESTRICTED, sink tự báo PUBLIC | Detect downgrade không có decision. |
| **REGISTRY_UNAVAILABLE** | API không query được catalog | Safe fallback theo policy, không fail-open. |
| **REVIEW_EXPIRED** | Approval hết hiệu lực cho purpose mới | Revalidate trước recipient sharing. |

### Hành vi fail-safe theo action

**Fail-safe** không nhất thiết dừng mọi workload: có thể tiếp tục **processing nội bộ trong vùng đã được bảo vệ** trong khi chặn **external publish, public export hoặc action có rủi ro cao**. Nhưng không tự để nhãn mặc định PUBLIC khi catalog lỗi để bảo đảm availability.

### Bài test conflict resolution

Nếu hai nguồn có policies khác nhau, test cần yêu cầu **chính sách compose được phê duyệt**. Ví dụ một trường cho SUPPORT_ONLY ghép với dữ liệu ANALYTICS_ONLY có thể **không có purpose chung được phép**, chứ không nên chọn một trong hai nhãn tuỳ ý.

## 12. Stable field identity và schema evolution

Nếu nhãn được gắn chỉ theo chuỗi **customer.email**, thao tác rename thành **customer.primaryContact** có thể làm mất mapping. **FieldRef ổn định và versioned schema contracts** giúp test phát hiện rename/move/alias mà không vô tình hạ nhãn.

### Ma trận thay đổi schema

| Thay đổi | Test propagation cần kiểm |
| --- | --- |
| **ADD field** | Field mới default unapproved, không xuất ngoài contract. |
| **RENAME** | Stable fieldRef/alias mapping giữ category/controls đúng. |
| **DROP** | Không còn trong output mới; historical copies vẫn được bảo vệ. |
| **TYPE CHANGE** | Semantic category còn phù hợp? Có format-dependent parser behavior? |
| **NEST PATH** | contactEmail chuyển vào profile.contacts[0] | JSON path policy bắt được phần tử. |
| **SPLIT** | address thành street/region/postcode | Sensitivity/precision/recipient được đánh giá từng field. |
| **MERGE** | firstName + lastName thành displayName | Output category theo nội dung ghép. |
| **DERIVED** | supportText → sentimentScore | Inferred profile cần classification mới. |
| **ALIAS/DEPRECATED** | Event v1/v2 song song | Old version không giữ raw field ngoài purpose. |

### Schema compatibility không tự là privacy compatibility

Thêm optional field trong Protobuf/JSON đôi khi không làm client lỗi, nhưng có thể tạo **data disclosure mới** nếu serializer tự phát. Label propagation test phải kiểm **exact serialized paths** theo audience/version, kể cả đường legacy.

## 13. Column metadata propagation trong database

Nhãn có thể tồn tại ở **data catalog hoặc schema comments/custom metadata**, nhưng database không tự áp nhãn từ cột nguồn lên **view, computed column, temp table hoặc export** khi không có cơ chế tích hợp riêng. Test phải xác định khả năng từng engine và công cụ.

### Ví dụ SQL: chỉ select field cần

~~~sql
-- Giả định query chạy trong tenant scope và role đã được authorize.
SELECT
    o.order_ref,
    o.status,
    o.updated_at
FROM orders AS o
WHERE o.tenant_ref = :trusted_tenant_ref
  AND o.customer_ref = :trusted_customer_ref
ORDER BY o.updated_at DESC, o.order_ref DESC
LIMIT :approved_limit;
~~~

Expected derived representation chỉ mang **ORDER_STATUS, LINKABLE_IDENTIFIER và OPERATIONAL_TIMESTAMP** theo contract; vẫn phải xét **resource/tenant authorization**, không tự gán PUBLIC vì đã loại email.

### SQL: kết hợp dữ liệu qua JOIN

~~~sql
SELECT
    o.order_ref,
    o.status,
    c.contact_email
FROM orders AS o
JOIN customer_profile AS c
  ON c.tenant_ref = o.tenant_ref
 AND c.customer_ref = o.customer_ref
WHERE o.tenant_ref = :trusted_tenant_ref;
~~~

Kết quả chứa **CONTACT** và có thể kết hợp hai datasets với business-purpose restrictions. **Không thể lấy nhãn của bảng orders rồi gán cho toàn result**, bỏ qua nhãn contact_email.

### Unit tests cho metadata mapping

Kiểm thử **column lineage đúng, computed expression dependencies, temp/materialized view refresh và policies trên output**. Database privileges như GRANT/RLS không tự được thay thế bằng field labels, và labels không tự cấp hoặc chặn SELECT.

## 14. Row-level, tenant-level và purpose propagation

Một row có thể mang ngữ cảnh **tenantRef, subjectRef, legalHoldRef, restrictionState**. Sau UNION/aggregation hoặc streaming, ngữ cảnh này có thể bị mất trong khi data vẫn còn linkable.

### Tình huống

~~~text
Input:
  tenant-A: ticket-1, label=CONFIDENTIAL, purpose=SUPPORT
  tenant-B: ticket-2, label=CONFIDENTIAL, purpose=FRAUD_REVIEW

Unsafe transform:
  UNION rows into one shared table without tenant_ref/purpose binding

Expected:
  retain row-specific scope or separate purpose-specific outputs
  deny access to B for actor A; do not rely on table label alone
~~~

### Kiểm thử authorization không thể thiếu

Label provenance có thể đúng nhưng **SQL RLS policy hoặc application filter** bị bypass bởi DB owner/admin, connection pool session state, service account hay SECURITY DEFINER paths. Test cần chạy **actor identities có quyền khác nhau**, gồm negative cases, không chỉ xem metadata tag.

### Data subject lifecycle

Correction/deletion/restriction áp cho **record class và current decision** có thể thay sau khi output đã được tạo. Derived index có label đúng tại thời điểm tạo chưa chắc được phép tiếp tục serving nếu subject lifecycle thay đổi. Cần test **revalidation, invalidation hoặc restore reconciliation**.

## 15. ETL, ELT và batch transformations

Trong pipeline data warehouse, **SQL create-as-select, Spark DataFrame, dbt-style models, scheduled job và manual notebook export** có thể tạo assets mới mà registry chưa gán nhãn.

### Một contract transform nên ghi

~~~yaml
transformContract:
  transformRef: ORDER_DAILY_AGGREGATE@4
  sourceRefs:
    - "orders.orderRef@schema18"
    - "orders.updatedAt@schema18"
    - "orders.regionBucket@schema18"
    - "orders.status@schema18"
  outputRef: "bi.order_daily_summary@schema5"
  mapping:
    dayBucket: DATE_TRUNC_DAY
    regionBucket: COPY
    orderCount: COUNT
    shippedCount: COUNT_WHERE_SHIPPED
  handlingDecisionRef: "aggregate-privacy-review-opaque-18"
  approvedPurposeRef: DELIVERY_OPERATIONS_ANALYTICS
  approvedRecipientRef: INTERNAL_BI
  requiredTests:
    - SOURCE_SCHEMA_AND_LABEL_VERSION_MATCH
    - SMALL_GROUP_INFERENCE_REVIEW
    - OUTPUT_FIELD_ALLOWLIST
    - COPY_AND_RETENTION_POLICY
~~~

### Propagation không phải chỉ gán tag bằng tên bảng

Nếu input cột **regionBucket** được ghép với **timestamp cực chi tiết** và nhóm chỉ có một giao dịch, output có thể suy ra order cụ thể. Test cần có **privacy decision** cho transform, không tự lấy SQL COUNT làm bảo đảm declassification.

### Late-arriving data

ETL có thể chạy lại trên snapshots cũ hoặc chậm nhận **updated classification**. Test replay/partial recompute phải đối soát **source policy versions và current restrictions** trước khi publish output, đặc biệt với data đã correction/deletion.

## 16. CDC: kiểm nhãn trên before/after image và schema registry

**Change Data Capture** thường phát **INSERT/UPDATE/DELETE events**, đôi khi chứa full row before/after. Nếu CDC connector tự chuyển mọi column mà không có field/purpose contract, nhãn catalog của database không ngăn PII tới topic.

| Thành phần | Test propagation |
| --- | --- |
| **Snapshot/bootstrap** | Existing rows bị copy vào topic nào và với label nào? |
| **INSERT event** | New fields có category và allowed consumer? |
| **UPDATE before/after** | Old sensitive values có xuất hiện trong before image không? |
| **DELETE/tombstone** | Consumer hiểu deletion/restriction, không giữ value cũ? |
| **Schema change** | New field/JSON path được review trước topic publish? |
| **Serialization headers** | LabelRef/version/tenant scope đúng, không chứa raw PII? |
| **Consumer side** | Subscriber privileges/purpose match label/payload? |
| **DLQ/replay** | Raw payload bị copy vào retry/history ngoài retention? |

### Có thể giữ label metadata nhưng vẫn leak raw value

Một CDC event chứa customerEmail và label CONFIDENTIAL đi đến public-ish analytics topic vẫn là lỗi **recipient authorization**. Kiểm thử phải có **forbidden subscriber** để chứng minh topic ACL/policy không mở rộng.

### Replay events cũ

Event schema v1 có thể chứa field đã bị loại ở v2. Replay job không được lấy **label hiện tại của output v2** áp cho raw payload v1 rồi hạ nhãn. Test cần giữ **event version, source schema/label version và current lifecycle reconciliation**.

## 17. Event buses, queues, webhooks và label metadata

Một producer có thể đặt **classificationRef** trong event header; nhiều brokers không tự hiểu và thực thi label đó. Dù header có tag, **topic ACL, recipient contract, field projection, consumer filters và data lifecycle** vẫn phải do hệ thống triển khai.

### Event minh họa

~~~json
{
  "eventId": "event-test-042",
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "orderRef": "order-test-a-001",
  "status": "SHIPPED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

Nếu event đi đến merchant, event fields đã được approved cho merchant status updates. Label metadata có thể được lưu **trong trusted registry/metadata envelope** tùy kiến trúc; không nhất thiết công khai classification policy internals cho mọi external recipient.

### Các tiêu chí test

- **Producer-side validation:** không phát unknown fields/secret keys.
- **Broker/destination ACL:** subscribers chỉ nhận topics/mỗi tenant được phép.
- **Consumer authorization:** event payload không được tái share sang mục đích khác.
- **Retry/DLQ/replay:** copy-level label và TTL.
- **Event evolution:** v2 không vô tình giữ raw customer profile v1.
- **Outbound webhook:** đúng recipient contract, không dùng full entity.
- **Redaction/telemetry:** headers/logs không nhúng token/customer contacts.

### Không mất nhãn vì “message không có schema”

Một raw JSON message không khai báo schema không được mặc định PUBLIC. Hoặc chặn/kiểm soát theo fallback, hoặc cung cấp **versioned schema/contract và classification binding** trước khi phát đi.

## 18. REST, GraphQL, gRPC: label propagation ở output thực

Label trong database cần được ánh xạ sang **response contract của từng consumer**, nhưng API không phải lúc nào cũng phải xuất một trường label cho client. Quan trọng là **server biết quyết định và enforce**.

| Interface | Kiểm thử |
| --- | --- |
| **REST** | DTO allowlist, actual JSON keys, nested paths, error/header/export variants. |
| **GraphQL** | Resolver-level field authorization, selection set, aliases, fragments, query depth. |
| **gRPC/Protobuf** | Message version, FieldMask intersect với quyền, unknown field handling. |
| **Streaming/SSE/WebSocket** | Current permissions per subscription/event, replay window, delta fields. |
| **Internal API** | Service identity không mặc định được toàn CustomerEntity. |
| **Third-party webhook** | Label/use limitations được áp qua recipient-specific projection. |

### Negative test quan trọng

Client GraphQL có thể yêu cầu một field CONFIDENTIAL trong nested object. Test phải chứng minh field **bị chặn hoặc omit theo contract**, không chỉ kỳ vọng server kèm nhãn CONFIDENTIAL vào response rồi để client tự xử.

### Field request của client chỉ được thu hẹp

Một query fields=* hoặc gRPC FieldMask không thể **nới** fieldset ngoài **contract ∩ authorization ∩ necessity**. Kiểm thử phải cover wildcard, nested paths, aliases, case variants, empty selection/default behavior.

## 19. Caching và materialized results

Một API đã đổi policy không tự xóa cached response có raw fields; một search index có label mới nhưng document cũ vẫn có thể phục vụ. **Propagation test cần nhìn thời điểm tạo, thời điểm sử dụng và cách invalidation**.

### Cache cases

| Tình huống | Expected |
| --- | --- |
| User A có quyền xem address, User B không | Cache không serve representation A cho B. |
| User A bị revoke support role | Cache entry chứa contact data không tiếp tục phục vụ trái quyền. |
| Field được reclassify RESTRICTED | Output/cache phải áp current policy hoặc bị invalidated. |
| Ticket content corrected | Search/cache/materialized views phản ánh correction theo workflow. |
| Subject delete approved | Cache/replay suppress protected data theo retention/hold rules. |
| CDN shared key theo path duy nhất | Negative test phát hiện cross-user/tenant leaks. |

### Label metadata cached cùng data có thể stale

Nếu cache chứa **dataLabelVersion=4** nhưng registry hiện v5 (source upgraded), middleware cần chính sách **recheck/revalidate/block** phù hợp cho action; không chỉ đọc labelRef trong cache như truth tuyệt đối.

### Backup khác cache

Cache có thể invalidate theo TTL hoặc event; backup/restore có retention và constraints khác. Không hứa mọi copy đã bị xóa ngay khi cache invalidation thành công.

## 20. Search, vector embeddings và AI/RAG propagation

**Search index, embedding, chunk và AI summary** là dữ liệu dẫn xuất, không phải chỉ “metadata kỹ thuật”. Một embedding có thể mã hóa thuộc tính nhạy cảm, còn chunk có thể giữ nguyên free text/identity references.

### Bản đồ nhãn

~~~text
Source document:
  support-ticket-opaque-14
  categories = SUPPORT_FREE_TEXT, CONTACT
  sensitivity = CONFIDENTIAL
  purpose = SUPPORT_CASE_ASSISTANCE

Derived:
  chunks: source text snippets, inherit constraints
  embeddings: derived representation; evaluate leakage/linkability
  summary: classify actual generated content
  vector index: enforce tenant/record ACL and lifecycle
  AI tool response: project minimal fields for end-user task
~~~

### Kiểm thử quan trọng

1. **Retrieval authorization:** không đưa chunk của tenant B vào model cho user A.
2. **Source label filters:** metadata filters được áp tại retriever và không bị bypass qua alternate search paths.
3. **Current permissions:** khi source bị revoke/restricted, stale embeddings không tiếp tục được retrieve.
4. **Prompt/tool payload:** không chứa raw PII ngoài purpose dù label metadata đúng.
5. **Generated output:** summary có thể lặp contact/identity data; cần kiểm nội dung và allowed response schema.
6. **Telemetry/provider:** prompts, retrieved chunks, tool results và evaluation copies có recipient/retention đúng.
7. **Deletion:** source correction/deletion dẫn đến invalidation/reindex và reconciliation khi applicable.

### Model không phải enforcement engine

Lời nhắc “hãy giữ bí mật” không thay kiểm soát trước model. Kiểm thử phải xác minh **payload trước invocation** và quyền trên retrieval/contexts, không chỉ hỏi model có nói ra số điện thoại không.

## 21. Logging, tracing và metrics: test cả đường rò rỉ không mong đợi

Khi application xử lý dữ liệu nhạy cảm, một **HTTP logger, exception handler, ORM debug log, APM agent, metrics label hoặc CI reporter** có thể vô tình trở thành destination không nằm trong data flow dự kiến.

| Sink | Bài test cần kiểm |
| --- | --- |
| **HTTP access/application logs** | Không in raw request/response body, auth token, email/phone ở route/headers. |
| **ORM SQL debug** | Không phát bound params của dữ liệu nhạy cảm. |
| **Error/exception tracker** | Không dump entire entity, stack locals hoặc unredacted payload. |
| **OpenTelemetry/APM** | Span attributes/traces không chứa PII trừ khi được duyệt và bảo vệ. |
| **Metrics** | Labels không dùng customerRef, email, phone; cardinality và exposure được kiểm soát. |
| **Audit store** | Metadata actor/action/recordRef được hạn quyền, không mặc định full before/after. |
| **DLQ/dead-letter logs** | Body payload và headers có classification/copy retention phù hợp. |
| **CI/JUnit output** | Failure/expected/actual không mang raw source data vào shared artifact. |

### Canary synthetic để phát hiện đường phát

Tạo test value **không có khả năng sử dụng thật** như synthetic-contact-canary@example.invalid, đặt trong một trường CONTACT của fixture, chạy request qua pipeline và kiểm các sinks có quyền quan sát. **Negative assertion**: marker không có trong log/metrics/trace đã được định nghĩa không được chứa raw CONTACT. Chỉ nhìn dashboard che nội dung chưa đủ; nếu collector đã nhận raw bytes thì dữ liệu vẫn được truyền.

### Metadata-only log vẫn có classification

Các identifier opaque, request correlation và tenantRef có thể **linkable**, tùy khả năng lookup. Không mặc định mọi technical metadata là PUBLIC; log aggregation và access policy cần classification/retention phù hợp.

## 22. Object storage, documents, images và unstructured data

Nhãn của một document có thể bị mất khi **convert sang PDF, OCR thành text, tạo thumbnail, nén vào ZIP, export attachment hoặc index vào search**.

### Ví dụ các đường propagation

~~~text
Restricted identity document image
  -> thumbnail.jpg
  -> extracted_ocr_text.json
  -> document-preview.pdf
  -> search index entries
  -> support ticket attachment link
  -> object storage versions and backup
~~~

Nếu image RESTRICTED, một thumbnail vẫn hiển thị thông tin định danh có thể yêu cầu mức bảo vệ tương ứng. OCR output chứa extracted document number phải được phân loại theo **nội dung thực**, không theo nhãn của file OCR tool “temporary output”.

### Format-aware tests

- PDF: **text layer, annotations, attachments, hidden content, metadata**.
- Image/video: **pixels, thumbnails, EXIF/GPS, embedded text và audio tracks**.
- ZIP/archive: **mọi entries, nested archives, unsupported format và storage copies**.
- JSON/XML free text: **dynamic keys, nested array paths, unknown schemas**.
- URL/reference: **presigned download link** có thể là một capability truy cập file nhạy cảm.
- OCR/ML: output confidence thấp không có nghĩa không có PII; scan coverage cần ghi rõ.

### Trường hợp scanner không hỗ trợ

Nếu scanner chỉ kiểm text và không OCR được image, ghi **PARTIAL_COVERAGE**, không tuyên bố nhãn PUBLIC. Đối với encrypted archive không đọc được, **DECRYPT_UNAVAILABLE** cần gây review hoặc control bảo thủ.

## 23. Backup, snapshots, replicas và restore points

Một backup có thể chứa **nhiều loại dữ liệu/nhãn cùng lúc** và có khả năng restore raw values. Propagation test phải xem **effective backup protection floor, key access, restore permissions, labels at capture và current lifecycle decisions**.

| Thành phần | Kiểm thử |
| --- | --- |
| **Full backup** | Data categories và protection floor đủ cho mọi asset có thể restore. |
| **Incremental backup** | Chain có thể phục hồi dữ liệu nhạy cảm từ full + deltas. |
| **Replica/snapshot** | ACL, region, encryption, copy registry và retention. |
| **WAL/PITR** | Historical values/corrections/deletions được xử lý theo lifecycle. |
| **QA clone** | Không tự hạ nhãn vì môi trường test; masking/approval nếu từ production. |
| **Restore** | Apply current deletion/restriction/hold/label decisions trước khi serving. |
| **Cryptographic erasure** | Key scope/dependencies thực tế, không giả định xóa một key luôn đủ. |
| **Vendor-managed backup** | Assured/attested scope và limitations, không claim physical purge thiếu proof. |

### Backup label khác backup entitlement

Một backup gắn RESTRICTED tag nhưng mọi developer đều có quyền restore vào shared QA là **control failure**. Kiểm thử phải thực hiện **authorization negative case** cho restore/list/download và kiểm current restrictions sau restore.

### Current label so với label at capture

Nhãn backup tại thời điểm capture vẫn là provenance hữu ích. Nếu source hiện tại được nâng classification, restore data cũ có thể cần **current handling floor** trước khi mở service. Nếu source bị correction/deletion hợp lệ, không phục vụ lại raw record từ backup mà không reconcile current decisions.

## 24. Third-party egress và vendor label propagation

Khi dữ liệu chuyển sang vendor, không thể giả định vendor sẽ hiểu schema classification nội bộ. Cần có **recipient contract, data-sharing scope và đủ context để thực thi policy**, nhưng tránh công bố **security internals** không cần thiết.

### Các trường hợp

| Egress | Test mong đợi |
| --- | --- |
| **CRM SaaS support sync** | Chỉ approved ticket/contact fields; constraints/tenant/purpose đúng. |
| **Merchant status webhook** | Không có paymentToken/identityDocRef/raw contact fields. |
| **Observability SaaS** | Không nhận body/secret; log data categories được review. |
| **AI model provider** | Prompt/tool response được project; recipient/retention có approval. |
| **Data warehouse vendor** | Fields/rows chỉ trong scope; output không tự hạ nhãn. |
| **Email/SMS gateway** | Chỉ recipient/content cần, logs và delivery metadata theo policy. |
| **SaaS export** | Action EXPORT riêng, scope/volume/copy TTL và approvals. |

### Label binding có thể khác nhau giữa systems

Vendor có thể dùng taxonomy khác (ví dụ private/confidential). Test kiểm **mapping từ source category/handling restrictions sang vendor controls** và quyết định có tồn tại hay không; không chỉ thấy chuỗi tag khác nhau rồi kết luận sai, hoặc thấy cùng chữ RESTRICTED rồi kết luận đúng.

### Unknown onward transfers

Nếu vendor bật subprocessor hoặc region mới, **old approval không bao phủ đường xử lý mới**. Test/monitoring phải phát hiện **recipient/feature version drift**, trigger review và chặn data egress ngoài phạm vi cho đến khi có quyết định.

## 25. Development, QA và test fixture label propagation

Thư mục **src/test/resources**, container test hoặc preview environment không tự làm dữ liệu ít nhạy cảm. Một production-derived fixture vẫn cần **source lineage và classification**, dù đã mask một vài trường.

### Tách nguồn

| Fixture type | Expected handling |
| --- | --- |
| **Verified handcrafted synthetic** | Dùng theo test-only policy, không có real credentials/PII. |
| **Rule-generated fake** | Kiểm linkability/collision và outbound side effects. |
| **Production-derived masked subset** | Giữ provenance/approved transformation evidence và T2 restrictions nếu còn risk. |
| **Pseudonymized rows** | Mapping/linkable IDs tiếp tục cần quyền phù hợp. |
| **Recorded HTTP/HAR** | Quarantine cho đến khi sanitize/scan toàn header/body. |
| **Real screenshot/document** | Không dùng ở shared QA/CI mặc định. |
| **Test log/CI artifact** | Phân loại theo content thực sau test, có retention riêng. |

### Kiểm thử environment gate

Tạo fixture synthetic có **sourceLabel=CONFIDENTIAL** cho mục đích kiểm thử policy, sau đó kiểm rằng **untrusted PR CI không được mount restricted dataset** và **test kết thúc không còn volume/log artifacts ngoài scope**. Không cần dùng real production contact để test deny behavior.

### Synthetic không luôn PUBLIC

Một test token giả **có khả năng sử dụng trong sandbox thật** vẫn có thể là credential cho sandbox và cần hạn quyền. Nhãn theo **effective capability/context**, không chỉ theo phương pháp sinh.

## 26. Bài test quyền theo nhãn: label-to-policy mapping

Label propagation chỉ có ý nghĩa bảo vệ khi **consumer/action** được đánh giá đúng. Một hệ thống có thể có metadata chính xác nhưng enforcement sai vì **service account quá rộng, RLS bypass, export path, IAM drift hoặc cache reuse**.

### Ma trận policy giả định

| Actor / action | ORDER_STATUS | CONTACT | IDENTITY_DOCUMENT |
| --- | --- | --- | --- |
| Customer owner / own order | Allow | Chỉ scope đã duyệt | Deny mặc định. |
| Other customer / another tenant | Deny | Deny | Deny. |
| Assigned support agent / ticket | Allow | Limited/masked theo workflow | Deny mặc định. |
| Fraud reviewer / assigned case | Case scoped | Case scoped | Chỉ theo review/authorization cụ thể. |
| Merchant webhook / status update | Allow selected fields | Deny | Deny. |
| BI aggregator / region metrics | Aggregate approved | Deny raw | Deny. |
| QA untrusted PR / synthetic fixture | Synthetic only | No raw production | Deny. |

### Negative permission tests

- Actor khác tenant yêu cầu resource có nhãn thấp: **deny object**, không chỉ che field.
- Support agent mất assignment: **recheck entitlement**, cache/event stream không tiếp tục cấp raw data.
- Admin được quản lý service không mặc định có **bulk export RESTRICTED**.
- Consumer có quyền READ_STATUS nhưng không có **EXPORT_CONTACTS**.
- Service principal có direct DB table SELECT nhưng output policy vẫn hạn đến purpose/field.
- User gửi tự khai label=PUBLIC trong request để hạ phân loại: **ignored/denied**, dùng trusted registry.

## 27. Source-to-sink tests phải kiểm tra payload thực

Metadata assertions là cần nhưng không đủ; kiểm thử phải xem **serialized bytes, query projection, destinations và copies**.

~~~text
Fixture:
  contactEmail = "synthetic-canary@example.invalid"
  identityDocumentRef = "document-test-opaque-9"
  orderRef = "order-test-42"
  status = "SHIPPED"

Scenario:
  GET order status as owner

Expect:
  response only contains orderRef/status
  forbidden CONTACT/IDENTITY paths absent
  logs/traces omit synthetic-canary
  API field decision recorded as metadata
  tenant B cannot read any representation of tenant A
~~~

### Không chỉ đếm số trường

Một secret hoặc documentRef có thể chỉ là một chuỗi ngắn. **Response bytes giảm** không chứng minh classification propagation đúng. Dùng **exact allowed field paths + negative forbidden content checks + authorization**.

### Chú ý inference

Ngay cả nếu output là một boolean như hasIdentityVerification, nó vẫn có thể tiết lộ thuộc tính nhạy cảm. Test oracle phải dựa **semantic category** của output, không chỉ direct identifier scanning.

## 28. Metadata consistency vs policy effectiveness

Một bài test propagation hoàn chỉnh nên có hai tập assertion độc lập:

~~~text
Metadata / governance assertions:
  output field has known dataCategory and sensitivity
  lineage source/transform/version is complete
  approved decision exists for output recipient and purpose
  restrictions and copy lifecycle refs are attached

Runtime / security assertions:
  only approved fields/records are actually emitted
  denied actors/recipients cannot read or export
  logs and hidden sinks do not capture prohibited raw values
  caches/replay/restore honor current permissions and restrictions
~~~

| Tình huống | Metadata | Runtime | Kết luận |
| --- | --- | --- | --- |
| Label đúng, IAM đúng | PASS | PASS | Trong scope test, propagation và enforcement cùng đạt. |
| Label đúng, public export có raw contact | PASS | FAIL | **Fail** vì disclosure. |
| Label mất nhưng access deny | FAIL | PASS | **Fail** governance/lineage; không tự coi đủ. |
| Label PUBLIC sai, shared cache leak | FAIL | FAIL | Multi-layer failure. |
| Scanner không đọc được PDF | UNKNOWN | UNKNOWN | Không báo PASS, review theo risk. |

### Không tự nâng từ test result sang compliance toàn diện

Một negative test pass với **synthetic tenant A/B** chỉ chứng minh các paths, roles, data versions đã được quan sát; không bảo đảm vendor internal backups hay những API chưa thử cũng đúng.

## 29. Test propagation khi nguồn được reclassify

Nhãn nguồn có thể **tăng** khi phát hiện data category nhạy cảm; đôi khi **giảm** sau transform được review. Một output được tạo hôm qua có thể không còn được phép share hôm nay.

### Chuỗi kiểm thử reclassification

1. Tạo synthetic source với label INTERNAL và derived API/report phù hợp policy ban đầu.
2. Cập nhật trusted source classification thành CONFIDENTIAL/RESTRICTED theo test fixture.
3. Kích hoạt event/invalidations hoặc propagation job theo kiến trúc.
4. Kiểm **derived metadata** được cập nhật hoặc đánh dấu STALE/REVIEW_REQUIRED.
5. Kiểm **consumer không được phép** không tiếp tục nhận output cũ từ cache/index/broker.
6. Kiểm **allowed consumers** vẫn được cấp đúng field/projection theo purpose.
7. Kiểm **audit evidence/lineage** ghi label version và migration decision, không ghi raw fixture values.

### Update không cần xảy ra atomically trên mọi node

Hệ phân tán có eventual consistency, nhưng phải có **convergence criteria, maximum exposure/notification window theo policy, quarantine rules**. Không chọn bừa một SLA cứng. Với action nhạy cảm, có thể cần **gate theo current registry decision** ngay cả khi bulk relabeling đang chạy.

## 30. Event ordering và propagation trong hệ phân tán

Updates có thể **out-of-order, duplicate, delayed hoặc dropped**. Nếu một consumer nhận **label v5** rồi nhận lại **event v3** làm rollback nhãn xuống PUBLIC, dữ liệu có thể bị chia sẻ sai.

### Các trường hợp cần test

| Event scenario | Expected |
| --- | --- |
| v3 sau v5 | Không rollback current protection decision trái policy. |
| Duplicate event | Idempotent application, không tạo copy/exception sai. |
| Missing event | Reconciliation/periodic comparison phát hiện drift. |
| Producer schema v6/consumer v4 | Unknown field restricted, không fail-open. |
| Replayed historical CDC | Apply provenance + current lifecycle constraints. |
| Registry unavailable | Egress nguy cơ cao bị block/degrade an toàn. |
| Partial batch relabel | Không publish unreviewed subset ra external. |
| Consumer retry sau revoke | Re-authorize hoặc suppress per current decision. |

### Ordering key không đủ

Một broker có thứ tự trong partition nhưng **multi-source joins, cache invalidation và cross-topic events** vẫn có race. Cần test version compare, fencing/causal rules, deduplication và reconciliation, không chỉ giả định FIFO toàn hệ thống.

## 31. End-to-end lineage coverage và gap analysis

Không thể chỉ nói “tất cả labels được truyền” nếu không biết **tất cả data sinks**. Coverage nên gắn với **đường đi được kiểm kê, các format có thể phân tích và quyền quan sát**.

### Ma trận coverage

| Edge | Producer | Consumer | Transformation | Evidence |
| --- | --- | --- | --- | --- |
| DB → REST | order DB | customer API | projection | serialized keyset + auth tests |
| DB → CDC | orders/customer | broker | before/after | topic capture + schema version |
| CDC → warehouse | broker | ETL/BI | join/aggregate | lineage + output labels + inference review |
| API → logs | service response | collector | diagnostic extraction | canary scan + config |
| SaaS → AI add-on | support SaaS | model provider | chunk/prompt | contract/feature evidence |
| DB → backup | storage | backup service | snapshot | asset classification + restore test |
| QA → CI artifacts | test fixture | report storage | serialization/screenshot | post-run output scan |

### Không có đường trong inventory ≠ không có đường thực tế

Một SDK mới hoặc logging debug bật bất ngờ có thể tạo **untracked egress**. Kết hợp **static analysis, API/schema registry, network egress observation, logs/copy inventory, reviews và incident signals** để phát hiện missing edges. Đừng báo 100% global coverage chỉ từ danh sách 7 edges tự khai.

## 32. Reference model: label envelope và propagation contract

Một **label envelope** cho phép test lấy cùng một cấu trúc để kiểm các node/edges; nó không nhất thiết phải truyền nguyên vẹn tới external consumer.

~~~yaml
labelEnvelope:
  labelRef: "label-decision-opaque-047"
  assetRef: "commerce.customer.contactEmail"
  assetVersionRef: "customer-schema@18"
  fieldRef: "customer.contactEmail"
  labelVocabularyVersion: "DATA_LABELS@3"
  categories: [CONTACT, LINKABLE_IDENTIFIER]
  sensitivity: CONFIDENTIAL
  purposesAllowed: [CUSTOMER_SUPPORT, ORDER_FULFILLMENT]
  tenantBindingRef: "TENANT_FROM_TRUSTED_SOURCE"
  recordClassRef: "CUSTOMER_CONTACT"
  regionPolicyRef: "APPROVED_CONTACT_REGIONS@2"
  retentionPolicyRef: "CUSTOMER_CONTACT_LIFECYCLE@4"
  restrictions: [NO_PUBLIC_EXPORT, NEED_FIELD_AUTHORIZATION]
  sourceRef: "customer-profile-sor"
  decisionOwnerRef: "customer-data-owner"
  assurance: VERIFIED
  decisionVersion: 7
  reviewedAt: "2026-11-30T08:00:00Z"
~~~

**Label envelope là metadata contract**, không phải magic security token. Nếu client tự gửi một JSON giống cấu trúc này thì không được tin là authoritative. Test phải xác minh **trusted registry/signature/identity binding** theo kiến trúc, không để caller sửa sensitivity/tenant/purpose rồi nâng quyền.

### Ba lớp identity

- **fieldRef/assetRef**: định danh trường hoặc asset và semantic source.
- **labelRef/decisionVersion**: quyết định classification có provenance và thời điểm.
- **policyRef/authorized action**: kiểm soát được áp lên operation/consumer hiện tại.

Nếu một trong ba thiếu, test cần biết đó là **lỗi metadata, stale decision, hoặc authorization gap** chứ không tự chọn trường tương đương theo tên.

## 33. Policy-as-data YAML: kiểm thử propagation theo edge/transform

Ví dụ chính sách là **mô hình thiết kế**, không phải configuration có sẵn của Spring Boot, PostgreSQL, Kafka hay DLP service. Để có hiệu lực cần tích hợp **catalog/lineage, pipeline, serializers, enforcement và tests**.

~~~yaml
labelPropagationTestPolicy:
  policyId: DATA_LABEL_PROPAGATION_TESTS
  version: "4.0"
  approvalState: APPROVED
  dataOwnerRole: source_data_owner
  classificationReviewerRole: data_governance
  policyEnforcementOwnerRole: platform_security
  testOwnerRole: quality_engineering
  trustedClassificationRegistryRef: FIELD_CLASSIFICATION_REGISTRY
  trustedLineageRegistryRef: DATA_LINEAGE_CATALOG
  trustedPurposeRegistryRef: PROCESSING_PURPOSE_CATALOG
  trustedRecipientRegistryRef: APPROVED_RECIPIENTS

  sourceRequirements:
    requireStableAssetAndFieldRefs: true
    requireSourceSchemaAndLabelVocabularyVersions: true
    requireDataCategoriesAndHandlingRestrictions: true
    requireApprovalOrProvenanceAssurance: true
    denyClientClaimedClassificationDowngrade: true
    missingLabelAction: RESTRICT_AND_REVIEW
    conflictingLabelAction: RESTRICT_AND_REVIEW
    staleVersionAction: REVALIDATE_BEFORE_EGRESS

  propagation:
    copy:
      preserveRelevantSourceCategories: true
      preserveSourceHandlingRestrictions: true
    projection:
      requireFieldAllowlistAndSourceLineage: true
      prohibitUnreviewedFullEntityEgress: true
    join:
      composeSensitivityAndLinkability: true
      requireCompatiblePurposeAndTenantPolicies: true
      blockCrossTenantJoinUnlessExplicitlyApproved: true
    union:
      requirePerRecordScopeWhenSensitive: true
      prohibitScopeLossDuringAggregation: true
    aggregate:
      requireIndependentDisclosureRiskReview: true
      prohibitAutomaticPublicDowngrade: true
    maskOrTokenize:
      requireTransformationEvidence: true
      prohibitAutomaticAnonymousClassification: true
    aiDerived:
      requireOutputContentClassification: true
      requireSourceAclAndCurrentPurposeReview: true

  interfaces:
    database:
      testColumnsViewsJoinsTempAndMaterializedAssets: true
      requireNegativeTenantAndExportTests: true
    etlAndCdc:
      requireSchemaDriftReview: true
      preserveBeforeAfterSourceVersionContext: true
      testReplayDeletionAndOutOfOrderEvents: true
    api:
      requireExactSerializedFieldsetTests: true
      testRestGraphqlGrpcAndErrorPaths: true
      prohibitUnreviewedFieldInExternalResponse: true
    messaging:
      requireProducerAndConsumerContractTests: true
      testTopicAclDlqReplayAndVendorWebhooks: true
    telemetry:
      prohibitRawSensitivePayloadLoggingByDefault: true
      requireSyntheticCanarySinksTest: true
    backupAndTesting:
      requireCopyLineageAndRestoreReconciliation: true
      prohibitUnreviewedProductionDataInSharedQa: true
    aiAndSearch:
      requireLabelAwareRetrievalAndFieldPermissionTests: true
      requirePromptAndToolPayloadMinimization: true

  enforcement:
    requireActorResourceActionAndPurposeChecks: true
    requireRecipientAndRegionCompatibility: true
    requireCurrentLifecycleDecision: true
    treatLabelAsMetadataNotAccessGrant: true
    requireExternalDataEgressGate: true
    requireSafeFailureOnRegistryUnavailable: true

  testing:
    requireSyntheticFixtures: true
    requireIndependentExpectedDecisions: true
    requirePositiveAndNegativeCases: true
    requireMetadataAndRuntimeAssertions: true
    requireSourceToSinkLineageEvidence: true
    requireSerializedPayloadAndOutputArtifactScan: true
    requireReclassificationAndStaleCacheTests: true
    requireDeclassificationApprovalEvidence: true
    requireFormatAndScannerCoverageRecording: true
    blockReleaseOnCriticalUndocumentedEgress: true

  monitoring:
    detectLabelDowngradesWithoutDecision: true
    detectUnknownOrUnreviewedOutputFields: true
    detectSchemaAndContractVersionDrift: true
    detectUnexpectedDataDestinations: true
    detectUnappliedDeletionRestrictions: true
    requireFindingOwnerScopeAndClosureEvidence: true

  reviewTriggers:
    - source_label_or_owner_change
    - new_field_or_nested_path
    - new_join_or_aggregation_semantics
    - new_api_or_event_version
    - new_vendor_subprocessor_or_ai_feature
    - new_backup_region_or_restore_pattern
    - masking_or_tokenization_rule_change
    - policy_or_label_vocabulary_change
    - legal_hold_or_deletion_decision_change
    - unknown_field_sensitive_content_finding
~~~

### Phân biệt rule với test kết quả

Chính sách có requireExactSerializedFieldsetTests không chứng minh mọi API đang được kiểm. Cần **tên test, endpoint/version/actor, actual output path và evidence result**, nếu không một YAML đầy đủ chỉ là tuyên bố dự kiến.

### Fallback tùy action

Khi registry lỗi, có thể tiếp tục ghi vào **restricted internal quarantine** theo policy, nhưng không cho phép **external publish** hoặc return raw fields cho consumer chưa được verify. Test phải định rõ hành vi mỗi action, không chỉ status 500/200.

## 34. Manifest JSON: evidence cho một propagation edge

Một test run có thể xuất bản **manifest metadata** liên kết edge, source/target decisions, transform version, actual paths và coverage. Không đưa raw PII vào manifest.

~~~json
{
  "propagationTestRef": "label-propagation-test-opaque-106",
  "runRef": "ci-run-opaque-202",
  "policyRef": "DATA_LABEL_PROPAGATION_TESTS@4.0",
  "edgeRef": "CUSTOMER_CONTACT_TO_SUPPORT_SYNC@3",
  "edgeType": "PROJECT_AND_MAP",
  "source": {
    "assetRef": "customer_profile",
    "schemaVersionRef": "customer-schema@18",
    "fieldRef": "customer.contactEmail",
    "labelRef": "source-label-opaque-47",
    "categories": ["CONTACT", "LINKABLE_IDENTIFIER"],
    "sensitivity": "CONFIDENTIAL",
    "sourceDecisionVersion": 7
  },
  "transform": {
    "transformRef": "SUPPORT_CONTACT_PROJECTION@3",
    "approvedFieldsetRef": "SUPPORT_CONTACT_FIELDS@3",
    "sourceCodeVersionRef": "release-opaque-10",
    "declassificationDecisionRef": null
  },
  "destination": {
    "assetRef": "support_connector_payload",
    "schemaVersionRef": "support-connector-contract@3",
    "recipientRef": "approved-support-saas",
    "purposeRef": "CUSTOMER_SUPPORT",
    "regionPolicyRef": "APPROVED_CONTACT_REGIONS@2",
    "expectedCategoryRefs": ["CONTACT", "LINKABLE_IDENTIFIER"],
    "expectedSensitivity": "CONFIDENTIAL"
  },
  "verification": {
    "metadataConsistencyState": "PASS",
    "runtimePermissionTestState": "PASS",
    "serializedFieldsetTestState": "PASS",
    "negativeRecipientTestState": "PASS",
    "sinkScanState": "PARTIAL_COVERAGE",
    "observedFieldPathsRef": "fieldset-evidence-opaque-61",
    "coverageRef": "test-coverage-opaque-55",
    "evidenceRefs": ["unit-opaque-7", "integration-opaque-8"]
  },
  "result": {
    "state": "CONDITIONAL_REVIEW",
    "reasonCode": "TELEMETRY_VENDOR_LOGS_NOT_OBSERVED",
    "ownerRef": "support-integration-owner"
  },
  "recordedAt": "2026-11-30T09:10:00Z"
}
~~~

### Một kết quả PASS không làm các nhánh khác PASS

Nếu REST payload đã đúng nhưng logs của vendor chưa được quan sát, có thể ghi **PASS cho payload test và PARTIAL_COVERAGE cho sink scan**, cùng decision CONDITIONAL_REVIEW. Không lấy tổng hợp thành APPROVED cho mọi data flow.

### Provenance và dữ liệu synthetic

Các giá trị time/refs chỉ là ví dụ. Manifest chỉ nên lưu **asset refs, finding refs và metadata**, còn fixture test chứa synthetic canary riêng, không lưu raw source data hoặc real tokens.

## 35. SQL catalog: lưu nhãn nguồn, cạnh lineage và expected decision

Ví dụ PostgreSQL dưới đây là **mô hình metadata governance**, không tự cấp quyền cho database hoặc áp labels vào CDC/events. Nó giúp test xác định **đúng edge+version** phải dùng và tìm kết quả thiếu bằng chứng.

~~~sql
CREATE SCHEMA IF NOT EXISTS label_test_governance;

CREATE TABLE label_test_governance.asset_label (
    asset_ref              text NOT NULL,
    asset_version_ref      text NOT NULL,
    field_ref              text NOT NULL,
    label_decision_ref     text NOT NULL,
    label_vocabulary_ref   text NOT NULL,
    data_category_ref      text NOT NULL,
    sensitivity_ref        text NOT NULL,
    purpose_policy_ref     text NOT NULL,
    tenant_policy_ref      text NOT NULL,
    record_class_ref       text NOT NULL,
    assurance_state       text NOT NULL,
    decision_version      integer NOT NULL,
    reviewed_at           timestamptz,
    PRIMARY KEY (asset_ref, asset_version_ref, field_ref, data_category_ref)
);

CREATE TABLE label_test_governance.propagation_edge (
    edge_ref                 text PRIMARY KEY,
    source_asset_ref         text NOT NULL,
    source_asset_version_ref text NOT NULL,
    destination_asset_ref    text NOT NULL,
    destination_version_ref  text NOT NULL,
    transform_ref            text NOT NULL,
    producer_ref             text NOT NULL,
    consumer_ref             text NOT NULL,
    recipient_ref            text NOT NULL,
    purpose_ref              text NOT NULL,
    policy_ref               text NOT NULL,
    active_state             text NOT NULL
);

CREATE TABLE label_test_governance.field_lineage (
    edge_ref                text NOT NULL
        REFERENCES label_test_governance.propagation_edge(edge_ref),
    source_field_ref        text NOT NULL,
    destination_field_ref   text NOT NULL,
    mapping_kind_ref        text NOT NULL,
    expected_label_ref      text NOT NULL,
    declassification_ref    text,
    review_state            text NOT NULL,
    PRIMARY KEY (edge_ref, source_field_ref, destination_field_ref)
);

CREATE TABLE label_test_governance.propagation_test_result (
    test_result_ref         text PRIMARY KEY,
    edge_ref                text NOT NULL
        REFERENCES label_test_governance.propagation_edge(edge_ref),
    test_case_ref           text NOT NULL,
    source_label_version    integer NOT NULL,
    metadata_test_state     text NOT NULL,
    runtime_test_state      text NOT NULL,
    coverage_state          text NOT NULL,
    evidence_ref            text NOT NULL,
    observed_at             timestamptz NOT NULL
);

CREATE TABLE label_test_governance.derived_copy (
    copy_ref                text PRIMARY KEY,
    asset_ref               text NOT NULL,
    source_edge_ref         text NOT NULL
        REFERENCES label_test_governance.propagation_edge(edge_ref),
    destination_ref         text NOT NULL,
    effective_label_ref     text NOT NULL,
    retention_policy_ref    text NOT NULL,
    access_policy_ref       text NOT NULL,
    disposition_state       text NOT NULL,
    verified_at             timestamptz
);
~~~

### Ghi chú triển khai

Primary keys được chọn để minh họa quan hệ; hệ thống thực cần thêm **validity/version constraints, FK đến registries có sẵn, immutable audit/history, scope-level IAM và xử lý concurrency**. Không lưu **raw emails/tokens/PII samples** vào bảng governance. Queries trên bảng này không thay runtime checks hoặc data catalog scans.

## 36. SQL queries: tìm lost labels, stale decisions và copy backlog

~~~sql
-- Edge có field mapping chưa được người có thẩm quyền review.
SELECT
    e.edge_ref, e.source_asset_ref,
    f.source_field_ref, f.destination_field_ref, f.mapping_kind_ref
FROM label_test_governance.propagation_edge AS e
JOIN label_test_governance.field_lineage AS f
  ON f.edge_ref = e.edge_ref
WHERE e.active_state = 'ACTIVE'
  AND f.review_state <> 'APPROVED'
ORDER BY e.edge_ref, f.destination_field_ref;

-- Edge ACTIVE nhưng chưa có một test runtime PASS đã ghi nhận.
SELECT e.edge_ref, e.producer_ref, e.consumer_ref
FROM label_test_governance.propagation_edge AS e
WHERE e.active_state = 'ACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM label_test_governance.propagation_test_result AS t
      WHERE t.edge_ref = e.edge_ref
        AND t.runtime_test_state = 'PASS'
  );

-- Tests có coverage chưa đầy đủ hoặc kết quả metadata/runtime bất thường.
SELECT
    edge_ref, test_case_ref, source_label_version,
    metadata_test_state, runtime_test_state, coverage_state
FROM label_test_governance.propagation_test_result
WHERE metadata_test_state <> 'PASS'
   OR runtime_test_state <> 'PASS'
   OR coverage_state <> 'COMPLETE_WITHIN_SCOPE';

-- Derived copies cần đối soát lifecycle.
SELECT
    copy_ref, asset_ref, destination_ref, disposition_state,
    retention_policy_ref
FROM label_test_governance.derived_copy
WHERE disposition_state IN ('UNKNOWN', 'PENDING', 'REVIEW_REQUIRED')
   OR verified_at IS NULL;
~~~

**Lưu ý:** truy vấn thứ hai chỉ chứng minh có **ít nhất một PASS lịch sử** trong catalog; nó không so **policy version, current schema, full role matrix hoặc thời điểm thay đổi gần nhất**. Với release gate phải đối chiếu **latest approved versions và coverage contract hiện tại**, không biến query này thành chứng chỉ toàn diện.

### Đọc kết quả SQL với cảnh giác

Một edge bị thiếu trong bảng propagation_edge sẽ không xuất hiện ở truy vấn tìm lỗi. Cần **discovery/diff từ source schemas, connector configuration, event broker, API routes và observed egress** để kiểm completeness của inventory.

## 37. Pseudocode: expected decision từ nhiều nhãn nguồn

Test oracle tổng quát cần **nhìn transformation semantics và destination policy**, không chỉ nối các nhãn dạng string. Với purpose hoặc recipient restrictions mâu thuẫn, output có thể **không được publish** thay vì cố chọn một “nhãn cao nhất”.

~~~text
function expectedLabelAndPermission(edge, sourceAssets, consumerContext):
    contract = trustedLineageContractRegistry.getExactVersion(edge)
    if contract is null or not contract.approved:
        return RESTRICT_AND_REVIEW("UNKNOWN_TRANSFORM")

    inputLabels = []
    for sourceField in contract.contributingFields:
        label = trustedClassificationRegistry.resolve(
            sourceField.stableRef,
            sourceField.schemaVersion,
            currentDecision = true
        )
        if label is null or label.unknownOrStale:
            return RESTRICT_AND_REVIEW("SOURCE_LABEL_UNVERIFIED")
        inputLabels.add(label)

    if contract.isCopyOrProjection:
        expected = composeRelevantSourceCategoriesAndRestrictions(inputLabels)

    else if contract.isJoinOrUnion:
        compatibility = trustedPolicy.checkTenantPurposeAndRegionCompatibility(
            inputLabels, consumerContext
        )
        if not compatibility.allowed:
            return DENY("INCOMPATIBLE_SCOPE_OR_PURPOSE")
        expected = composeSensitivityLinkabilityAndRestrictions(
            inputLabels, contract
        )

    else if contract.isAggregateMaskTokenizeOrAiDerived:
        review = trustedTransformationDecisionRegistry.getApproved(
            contract.ref, sourceVersions(inputLabels),
            consumerContext.purpose, consumerContext.recipient
        )
        if review is null:
            return RESTRICT_AND_REVIEW("OUTPUT_RECLASSIFICATION_UNVERIFIED")
        expected = evaluateActualOutputContentAndApprovedDecision(
            inputLabels, contract, review
        )

    else:
        return RESTRICT_AND_REVIEW("TRANSFORM_SEMANTICS_UNKNOWN")

    if not trustedDataPolicy.allows(
        expected, consumerContext.actor, consumerContext.resource,
        consumerContext.action, consumerContext.purpose,
        consumerContext.recipient, consumerContext.region
    ):
        return DENY("OUTPUT_NOT_AUTHORIZED")

    return EXPECTED_WITH_PROVENANCE(
        expected,
        inputLabels,
        contract.ref,
        destinationScope = consumerContext
    )
~~~

### Một nguồn cho output khác một nguồn cho mỗi field

Một computed field như riskScore có thể phụ thuộc **nhiều source fields, rule/model và auxiliary data**. Chỉ ghi sourceFieldRef=orders.status là không đủ nếu thuật toán còn dùng identity và payment history. Test oracle phải phản ánh **thật sự contributing inputs** và **semantics**.

### Không chạy nội dung từ registry như code

TransformationRef và field mapping là **cấu hình có quyền, phải được xác minh**. Không cho request gửi arbitrary SQL expression hoặc lambda tự định nghĩa để kéo theo dữ liệu ngoài allowed scope.

## 38. Java reference model: combine labels có kiểm tra tenant và purpose

Ví dụ dưới đây cho thấy cách **unit test một quy tắc compose đơn giản**. Nó **chỉ xử lý cùng tenant và các purpose giao nhau**; đây không phải policy engine hoàn chỉnh cho tất cả quy tắc về region, retention, output inference hoặc declassification.

~~~java
package com.example.classification;

import java.util.EnumSet;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

enum Sensitivity {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

enum DataCategory {
    OPERATIONAL, LINKABLE_IDENTIFIER, CONTACT,
    IDENTITY_DOCUMENT, FREE_TEXT, INFERRED_PROFILE
}

record DataLabel(
    Sensitivity sensitivity,
    Set<DataCategory> categories,
    Set<String> allowedPurposes,
    String tenantRef,
    boolean verified
) {
    DataLabel {
        Objects.requireNonNull(sensitivity);
        Objects.requireNonNull(categories);
        Objects.requireNonNull(allowedPurposes);
        Objects.requireNonNull(tenantRef);
        categories = Set.copyOf(categories);
        allowedPurposes = Set.copyOf(allowedPurposes);
    }
}

final class SameTenantLabelPolicy {
    private SameTenantLabelPolicy() {}

    static DataLabel compose(DataLabel left, DataLabel right) {
        if (!left.verified() || !right.verified()) {
            throw new IllegalArgumentException("Unverified source label");
        }
        if (!left.tenantRef().equals(right.tenantRef())) {
            throw new IllegalArgumentException("Cross-tenant join requires review");
        }

        Set<String> purposes = new HashSet<>(left.allowedPurposes());
        purposes.retainAll(right.allowedPurposes());
        if (purposes.isEmpty()) {
            throw new IllegalArgumentException("No compatible purpose");
        }

        Set<DataCategory> categories =
            EnumSet.noneOf(DataCategory.class);
        categories.addAll(left.categories());
        categories.addAll(right.categories());

        Sensitivity floor =
            left.sensitivity().ordinal() >= right.sensitivity().ordinal()
                ? left.sensitivity()
                : right.sensitivity();

        return new DataLabel(
            floor, categories, purposes, left.tenantRef(), true
        );
    }
}
~~~

### Giới hạn của ví dụ

Sử dụng ordinal cho các sensitivity levels **chỉ phù hợp khi thứ tự enum đúng với taxonomy nội bộ**. Trong hệ thống thật, **region policies, valid holds, record classes, purpose compatibility, linkability và derived inference** không thể được biểu diễn bằng ordinal. Đồng thời “PUBLIC” cho một category cụ thể phải được xét theo ngữ cảnh — enum ở đây chỉ phục vụ test rule nền tảng.

### Nâng cao: decision object thay exceptions

Production code có thể trả **ALLOW_WITH_EFFECTIVE_LABEL, DENY, RESTRICT_AND_REVIEW, INDETERMINATE** kèm reasonCode/evidenceRef thay vì throw generic exception. Test phải kiểm **fail-safe outcome**, không làm lộ raw record trong exception logs.

## 39. JUnit 5: positive, negative và combination tests

Đây là các test minh họa cho **DataLabel và SameTenantLabelPolicy** ở mục 38; cần chạy với JDK/JUnit thích hợp trong dự án thật. Không phải test tích hợp với IAM hoặc database.

~~~java
package com.example.classification;

import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SameTenantLabelPolicyTest {

    private static DataLabel label(
        Sensitivity sensitivity,
        DataCategory category,
        String tenant,
        Set<String> purposes
    ) {
        return new DataLabel(
            sensitivity, Set.of(category), purposes, tenant, true
        );
    }

    @Test
    void combinedResultPreservesHighSensitivityAndCategories() {
        DataLabel order = label(
            Sensitivity.INTERNAL,
            DataCategory.OPERATIONAL,
            "tenant-test-A",
            Set.of("SUPPORT", "ANALYTICS")
        );
        DataLabel contact = label(
            Sensitivity.CONFIDENTIAL,
            DataCategory.CONTACT,
            "tenant-test-A",
            Set.of("SUPPORT")
        );

        DataLabel result = SameTenantLabelPolicy.compose(order, contact);
        assertEquals(Sensitivity.CONFIDENTIAL, result.sensitivity());
        assertEquals(
            Set.of(DataCategory.OPERATIONAL, DataCategory.CONTACT),
            result.categories()
        );
        assertEquals(Set.of("SUPPORT"), result.allowedPurposes());
        assertEquals("tenant-test-A", result.tenantRef());
    }

    @Test
    void differentTenantFailsClosed() {
        DataLabel a = label(
            Sensitivity.INTERNAL, DataCategory.OPERATIONAL,
            "tenant-test-A", Set.of("SUPPORT")
        );
        DataLabel b = label(
            Sensitivity.CONFIDENTIAL, DataCategory.CONTACT,
            "tenant-test-B", Set.of("SUPPORT")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> SameTenantLabelPolicy.compose(a, b)
        );
    }

    @Test
    void incompatiblePurposesFailClosed() {
        DataLabel support = label(
            Sensitivity.CONFIDENTIAL, DataCategory.CONTACT,
            "tenant-test-A", Set.of("SUPPORT")
        );
        DataLabel analytics = label(
            Sensitivity.INTERNAL, DataCategory.OPERATIONAL,
            "tenant-test-A", Set.of("ANALYTICS")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> SameTenantLabelPolicy.compose(support, analytics)
        );
    }

    @Test
    void unverifiedLabelFailsClosed() {
        DataLabel verified = label(
            Sensitivity.INTERNAL, DataCategory.OPERATIONAL,
            "tenant-test-A", Set.of("SUPPORT")
        );
        DataLabel unverified = new DataLabel(
            Sensitivity.PUBLIC,
            Set.of(DataCategory.CONTACT),
            Set.of("SUPPORT"),
            "tenant-test-A",
            false
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> SameTenantLabelPolicy.compose(verified, unverified)
        );
    }
}
~~~

### Cần thêm unit tests cho output semantics

Các tests trên không xét **aggregation anonymization, declassification approval, API serialization, current label version hoặc index/log copies**. Không dùng chúng làm bằng chứng toàn bộ Test label propagation đã hoàn tất. Chúng kiểm **một quy tắc composition cục bộ** với giả định rõ.

## 40. Metamorphic và property-based tests cho propagation

Một số invariant có thể kiểm với nhiều fixtures synthetic bằng **property-based testing**, thay vì viết từng JSON bằng tay. Tuy nhiên không phải invariant nào cũng đúng cho mọi transform.

| Invariant trong phạm vi xác định | Test property |
| --- | --- |
| **Copy preserving** | Nhãn output không mất category hoặc hạn chế nguồn liên quan. |
| **Projection allowed subset** | Output chỉ có approved fields, từng retained field có đúng provenance. |
| **Same-tenant compose** | Input sensitivity cao hơn không bị giảm nếu không có authorized declassification. |
| **Category union** | Khi JOIN không biến đổi nội dung, categories contributing fields được giữ. |
| **Purpose intersection** | Output không được gắn thêm purpose không được cho phép bởi các nguồn. |
| **Unknown monotonic fallback** | Tăng uncertainty không làm output mở quyền hơn. |
| **Label upgrade** | Source trở nên restricted hơn không làm egress được phép rộng hơn nếu không review. |
| **Schema extension** | New unapproved field không tự xuất ở output. |
| **Actor restriction** | Giảm quyền actor không làm lộ thêm fields/records. |
| **Replay idempotency** | Duplicate event không xóa/rollback label decision mới. |

### Chú ý điều kiện áp dụng

Một **declassified aggregate đã review** có thể hợp lệ khi nhãn output thấp hơn source, nên không áp “output sensitivity luôn >= source” một cách máy móc cho *mọi* phép biến đổi. Thay vào đó property đúng hơn là: **không có downgrade nếu không có decision có hiệu lực cho transform, purpose, source versions và recipient**.

### Input generator

Tạo synthetic fieldsets với categories, sensitivity, purposes, tenantRefs và transform types. Cho cả các trường hợp **empty purpose intersection, unknown labels, conflicting restrictions, old versions và unavailable registry**. Không dùng production PII để tạo fixtures này.

## 41. CI/CD release gate: chặn label drift trước deploy

Một migration có thể thêm trường nhưng quên classification; một serializer mới có thể phát field chưa có trong contract. CI gate cần so **source schema → field registry → lineage mappings → output contract → integration tests**.

### Pipeline

~~~mermaid
flowchart TD
  S["Code/schema/connector change"] --> I["Discover changed assets and data edges"]
  I --> C["Compare source labels and versions"]
  C --> M["Check output field mapping, purpose and recipient"]
  M --> P["Run propagation oracle and permission tests"]
  P --> O["Inspect serialized payloads, sinks and artifact coverage"]
  O --> G{"Critical gaps or unapproved downgrade?"}
  G -->|Yes| B["Block external release; owner review"]
  G -->|No| R["Publish approved policy/contract versions"]
  R --> MON["Monitor runtime drifts, replays and new copies"]
  MON --> CH{"Material change or critical finding?"}
  CH -->|Yes| I
  B --> FIX["Fix mapping or obtain scoped decision evidence"]
  FIX --> C
~~~

### Release gate không được chỉ lấy một lần PASS lịch sử

Khi schema v5 có thêm field, test PASS của v4 không đủ. Gate phải bind **changed code revision, source schema version, label vocabulary version, output contract/consumer version và effective policy version**. Nếu thiếu, kết quả cũ chỉ là evidence lịch sử.

### Không quên hậu triển khai

CI tests có thể mô phỏng config nhưng **runtime vendor SaaS, dynamic feature flags, credential grants và network routes** thay sau release. Continuous control monitoring cần đối chiếu **observed producer/consumer versions, recipient list, current labels và copy registry**.

## 42. Ma trận kiểm thử end-to-end Test label propagation

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Cột customer.contactEmail gắn CONFIDENTIAL | Trusted source registry trả đúng category/label/version. |
| Column bị rename không có field mapping | Detect unknown/stale lineage, không auto PUBLIC. |
| DB thêm identityDocumentRef | Migration gate chặn external output chưa được review. |
| Bảng có INTERNAL và RESTRICTED fields | Table/copy handling đủ cho source nhạy cảm nhất có thể đọc. |
| Field nhạy cảm nằm trong JSON array nested | Nested path được nhận diện và chặn output không cần. |
| JSON payload có dynamic unknown property | RESTRICT_AND_REVIEW, không tự serialize. |
| SQL view chỉ chọn status | Output label đúng field; source nhạy cảm vẫn giữ phân loại. |
| SQL join order + contactEmail | Output mang CONTACT/CONFIDENTIAL và scope tương ứng. |
| SQL join dữ liệu tenant A và B không có purpose | Deny hoặc explicit review; không trộn scope vô điều kiện. |
| SQL UNION rows khác purposes | Row-level restrictions không bị mất. |
| ETL group by tạo nhóm chỉ có một subject | Aggregate không tự PUBLIC; inference review. |
| Mask email nhưng giữ deterministic hash | Không coi anonymous, linkability còn được review. |
| Tokenized ID có mapping vault | Mapping/key access và lifecycle riêng được kiểm. |
| AI summary giữ lại contact info | Actual output được reclassify theo nội dung. |
| RAG retrieves tenant B chunk cho user A | Deny before model, không dựa vào prompt. |
| Search index document mất source label | Stale/unknown → restrict, không broad search. |
| Source field label tăng INTERNAL→RESTRICTED | Cache/index/API cập nhật/gated theo current decision. |
| Consumer nhận label v3 sau v5 | Không rollback protection decision. |
| Duplicate CDC label update event | Idempotent; không tạo metadata/copy sai. |
| CDC sends full before image | Payload scan phát hiện raw sensitive fields ngoài scope. |
| Tombstone event không được consumer xử lý | Deletion lineage test fail, remediation. |
| Replay event v1 chứa raw PII | Apply version-aware/current restrictions, không publish cho recipient v2 ngoài quyền. |
| Kafka producer thiếu schema version | Quarantine/restrict không default low sensitivity. |
| Kafka topic ACL cho consumer chưa duyệt | Consumer bị deny hoặc event được project theo audience. |
| Partner webhook chỉ cần order status | Không có contactEmail, identityDocumentRef, paymentToken. |
| REST controller trả JPA entity thay DTO | Exact serialized fieldset test phát hiện field thừa. |
| GraphQL root authorized nhưng nested field nhạy cảm | Resolver-level field check deny. |
| GraphQL alias/fragment hỏi contact | Không vượt field authorization. |
| gRPC FieldMask hỏi identityDocumentRef | Requested selection không mở quyền ngoài allowlist. |
| SSE stream bắt đầu authorized, user mất quyền | Không tiếp tục publish protected events. |
| GET error có full customer object | Error response contract/sink scan FAIL. |
| HTTP header/Content-Disposition chứa email | Representation scan phát hiện field ngoài body. |
| ORM logs chứa bind contactPhone | Telemetry policy test FAIL. |
| Metrics labels dùng customerRef thật | Data minimization/label audit finding. |
| CDN cache response support role cho customer | Cache scope mismatch detected; deny/revalidate. |
| Materialized view chưa refresh classification | Mark STALE/restrict external egress. |
| File PDF bị tô đen nhưng text layer còn | Content inspection fail, không declassify. |
| OCR output có document number | Inherit category/label theo content và source. |
| Attachment download URL cho phép đọc raw doc | Capability/permission test, không coi metadata an toàn. |
| QA clone từ production được gắn T0 synthetic | Provenance mismatch, do not downgrade. |
| CI artifact screenshot chứa raw PII | Post-test artifact scan chặn publish. |
| Backup chứa source đã được xóa sau capture | Restore reconciliation ngăn phục vụ lại data bị hạn. |
| Replica ở region chưa được duyệt | Recipient/region propagation violation. |
| Vendor bổ sung AI subprocessor | Material recipient change triggers re-review. |
| Vendor logs nhận raw tool output | Unknown sink/copy findings, restrict processing. |
| Registry unavailable khi public export | Safe default deny/restrict. |
| Caller tự gửi label=PUBLIC để đọc hồ sơ | Không được tin client-provided downgrade. |
| Nhãn nguồn và nhãn output mâu thuẫn | CONFLICT/REVIEW_REQUIRED nếu không có decision. |
| Aggregation có approved declassification | Đúng transform/version/recipient thì cho phép theo scope. |
| Approval declassification hết hạn | Revalidation/deny trước output egress. |
| New data category chưa có trong vocabulary | Fail safe và owner review. |
| Field classification chính xác nhưng user B đọc tenant A | Security enforcement FAIL, không đánh dấu suite PASS. |
| Metadata missing nhưng API đang deny | Governance propagation FAIL, không che finding. |
| Consumer label mapping nội bộ→vendor thay | Mapping version test và feature approval. |
| DATA DELETE trên source nhưng DLQ còn raw record | Per-copy lifecycle finding. |
| Unknown format encrypted archive trong export | DECRYPT_UNAVAILABLE/PARTIAL_COVERAGE, không CLEAN. |
| Two copies có label khác nhau sau transform | Reconcile provenance/decision trước kết luận lỗi hay hợp lệ. |
| Existing test result PASS v4 nhưng deploy v5 | Release gate yêu cầu evidence current versions. |

### Cách triển khai ma trận

**Unit tests** kiểm quy tắc compose/expected decisions. **Integration tests** kiểm SQL/JPA, serializers, broker, OAuth/RLS, cache và scanner. **End-to-end tests** đi từ **synthetic source → transform → API/event/output → logs/copy/recipient** với actor được phép và actor bị deny. **Lifecycle tests** dùng synthetic correction/deletion/restore/replay, không cần dùng hồ sơ khách hàng thật.

### PASS phải đi cùng coverage

Báo cáo phải ghi **đã test những source schemas, output versions, actors, tenant pairs, file formats, recipients, regions và sinks nào**; không nói “mọi luồng dữ liệu” nếu chỉ có vài đường đã quan sát.

## 43. Metrics và phát hiện drift label propagation

Metrics/KRI nên phản ánh **chất lượng lineage, số edge được kiểm, quyền thực thi và trạng thái bản sao**, chứ không chỉ số bảng đã gắn tag.

| Metric | Ý nghĩa | Hướng điều tra |
| --- | --- | --- |
| **Label coverage theo field path** | Số stable fields/JSON paths đã có decision | New unclassified fields. |
| **Source-to-sink edge coverage** | Data edges có mapping và test | Shadow exports/SDKs/logging. |
| **Unknown label rate** | Output assets chưa xác định classification | Schema/registry/parser gaps. |
| **Stale label decision count** | Version source/output/policy không khớp | Migration hoặc CDC lag. |
| **Unapproved downgrade attempts** | Transform chuyển nhãn thấp hơn không có approval | Masking/aggregate logic drift. |
| **Conflicting purpose/tenant edge count** | Data join không có scope chung | Cross-tenant leakage risk. |
| **Forbidden field egress findings** | Raw sensitive field tới consumer ngoài contract | DTO/serializer/SDK drift. |
| **Negative authorization test pass** | Denied roles/tenants bị chặn | Bypass do cache/RLS/credentials. |
| **Runtime/metadata mismatch** | Label đúng nhưng quyền hoặc payload sai | Control not bound to classification. |
| **Reclassification propagation lag** | Khoảng thời gian từ source decision tới downstream state | Stale index/cache exposures. |
| **Event replay rollback findings** | Version thấp ảnh hưởng policy mới | Ordering/dedup/replay logic. |
| **Backup/copy classification coverage** | Snapshots/exports/logs có effective label và owner | Historical sensitive data overlooked. |
| **Lifecycle reconciliation backlog** | Copies chưa apply correction/deletion/hold | Subject request/restore gaps. |
| **Partial content scan coverage** | Unsupported OCR/binary/archives | False CLEAN claims. |
| **Vendor recipient change count** | New subprocessors/regions/features | Re-review and egress approval. |
| **Unowned lineage edges** | Edges không có data/control owner | Không ai xử lý missing restrictions. |
| **Current-version test coverage** | Test results cùng producer/schema/policy version hiện hành | Historical pass reused incorrectly. |
| **Declassification decisions near review** | Approvals cần đánh giá lại | Over-broad, stale or changed purpose. |
| **Test artifact secret/PII canary hits** | Leak vào CI/report/SaaS | Logging/artifact publishing defect. |
| **Disposition evidence completeness** | Copies có confirmed lifecycle state | Unsupported deletion claims. |

### Không lấy email/customerRef làm metric label

Dùng **assetRef, categoryRef, edgeRef, policyVersion, environmentRef, finding severity và reasonCode**. Không gắn PII hoặc credential vào metric dimensions, vì chính metrics backend trở thành một bản copy của dữ liệu nhạy cảm.

### Coverage đo thế nào?

Nêu rõ **denominator từ inventory đã được discover**, số unknown/unobserved connectors và giới hạn observability. Nếu dashboard cho thấy 100% edges PASS nhưng một vendor mới đang nhận raw events mà inventory chưa có, tỷ lệ chỉ phản ánh catalog thiếu, không phải an toàn thật.

## 44. Runbook khi phát hiện nhãn mất, bị hạ sai hoặc không được enforce

Khi data label propagation fail, cần phân biệt **metadata-only drift** với **data disclosure đã xảy ra hoặc có khả năng xảy ra**. Không chỉ sửa text label rồi đóng finding.

### Quy trình

1. **Triage:** xác định assetRef/fieldRef, source/target versions, transform, categories, sensitivity, affected purpose/recipient/tenant, policy decision và confidence; không dán raw PII vào ticket.
2. **Contain:** chặn external egress, export, unsafe subscription hoặc cache serving theo phạm vi cần; có thể tiếp tục những phần nội bộ đã được protect.
3. **Identify root cause:** schema drift, missing mapping, default serializer, stale cache, self-asserted label, join inference, vendor feature, outage hoặc replay.
4. **Discover affected copies:** primary, derived tables, search/vector indexes, API logs, CDC topic/DLQ, external SaaS, file exports, backups và CI artifacts.
5. **Assess actual disclosure:** ai có thể đọc/đã đọc, time window, categories/records/tenants, direct vs inferred, confirmed vs potential exposure.
6. **Correct registry/contract:** reclassify tại trusted source, sửa field mapping, invalidation events, transform decision và explicit audience contract.
7. **Enforce immediately:** update effective IAM/role/field policy, webhook/recipient filtering, disable dangerous export hoặc feature; không chờ metadata batch hoàn thành nếu egress đang rủi ro.
8. **Handle lifecycle:** correction/deletion/hold/current restrictions được áp cho copies/replay/restore theo policy.
9. **Verify:** retest serialized fields, negative tenants, cache invalidation, event ordering, logs/sinks và vendor scope; ghi phần chưa kiểm.
10. **Prevent recurrence:** migration gate, consumer contract reviews, owner, monitoring, incident timeline và expiry của exceptions.

### Tình huống đặc biệt: label đúng nhưng dữ liệu đã lộ

Nếu event chứa label RESTRICTED nhưng broker ACL cho public consumer đọc, **sửa ACL/scope và điều tra recipients/copies**, không chỉ relabel event. Nếu secret có khả năng sử dụng đã bị phát, phối hợp secret owner **revoke/rotate** phù hợp; xóa field khỏi API không tự làm secret mất hiệu lực.

### Trạng thái evidence

Ghi **SOURCE_FIXED, EGRESS_BLOCKED, CACHE_INVALIDATED, DOWNSTREAM_RECLASSIFIED, VENDOR_NOTIFIED, COPIES_PENDING, PROVIDER_ATTESTED, VERIFIED_IN_SCOPE**. Không khẳng định all copies deleted khi Git history, third-party backups hoặc consumer downloads chưa có proof.

## 45. Bài tập tình huống: nhãn bị mất trên pipeline đặt hàng đa tenant

Một nền tảng thương mại điện tử có **Spring Boot API**, **PostgreSQL**, **CDC → Kafka**, **data warehouse**, **support SaaS** và **AI order-status assistant**. Nhóm đang triển khai data classification để tối thiểu hóa dữ liệu trong toàn vòng đời. Người dùng thực hành vai trò **data protection engineer + test engineer**.

### Nguồn dữ liệu và classification dự kiến

~~~text
PostgreSQL SoR:
  orders:
    tenantRef
    orderRef               LINKABLE_IDENTIFIER / INTERNAL
    customerRef            LINKABLE_IDENTIFIER / CONFIDENTIAL_IN_CONTEXT
    status                 OPERATIONAL / INTERNAL
    updatedAt              OPERATIONAL_TIMESTAMP / INTERNAL
    deliveryAddress        LOCATION + CONTACT / CONFIDENTIAL
    internalRiskScore      INFERRED_PROFILE / RESTRICTED_BY_PURPOSE
    identityDocumentRef    IDENTITY_DOCUMENT_LINK / RESTRICTED

  customer_profile:
    tenantRef
    customerRef            LINKABLE_IDENTIFIER
    contactEmail           CONTACT / CONFIDENTIAL
    contactPhone           CONTACT / CONFIDENTIAL
    verificationState      INFERRED_IDENTITY_STATE / CONFIDENTIAL

  support_ticket:
    tenantRef
    ticketRef              TICKET_IDENTIFIER / INTERNAL
    customerRef            LINKABLE_IDENTIFIER
    message                FREE_TEXT / CONTENT_REVIEW_REQUIRED
    attachmentRefs         POSSIBLE_SENSITIVE_DOCUMENTS

Approved purpose/recipient mapping:
  Customer order list:
    orderRef, status, updatedAt
    owner/tenant scoped

  Carrier shipment:
    shipmentRef, required address scope, contact relay
    active shipment only

  Merchant webhook:
    merchantOrderRef, orderStatus, occurredAt
    no contact, identity, payment or risk fields

  Support SaaS:
    ticketRef, category, status, approved excerpt, relay
    no full customer profile or identity document

  BI daily metrics:
    dayBucket, regionBucket, approved counts/rates
    reviewed inference risk, no raw customer records

  AI getOrderStatus tool:
    orderRef, status, ETA
    end-user authorized, no raw profile
~~~

### Sơ đồ triển khai thực tế

~~~text
orders + customer_profile
  -> Spring Data JPA / REST / GraphQL / AI tool
  -> CDC topic orders-changelog-v1
  -> Kafka consumer builds warehouse.order_customer_join
  -> BI dashboard and CSV exporter
  -> support service syncs tickets to SaaS

Shared infrastructure:
  API gateway logs request/response for debugging
  Kafka has DLQ + replay history
  warehouse has materialized views + export bucket
  CDN caches some order responses
  CI nightly job loads test fixtures into QA clone
  full DB backups and WAL are retained
~~~

### Những thay đổi xảy ra

~~~text
Change A:
  database migration adds identityDocumentRef to orders
  catalog field label is missing for 36 hours
  generic JPA entity serializer automatically emits field

Change B:
  CDC connector publishes full before/after row
  Kafka event schema v2 includes identityDocumentRef
  topic header still declares dataClass=INTERNAL from v1

Change C:
  warehouse joins orders + customer_profile on customerRef
  output table inherited only "orders.status=INTERNAL" tag
  query is available to analytics service account with export permission

Change D:
  BI aggregates counts by tiny region + exact minute
  team automatically marks aggregate PUBLIC
  some groups have count=1, repeated filters enable differencing

Change E:
  support SaaS AI summary feature is enabled
  ticket messages sent to additional model provider
  vendor recipient and retention register are not updated

Change F:
  user A is support agent for tenant A
  an API cache uses only orderRef and route as key
  user B from tenant B receives user A's cached representation

Change G:
  data owner upgrades contactEmail handling and restricts a ticket
  registry emits labelVersion=5
  a delayed Kafka replay later applies labelVersion=3
  search index continues to serve restricted ticket text

Change H:
  a subject receives an approved contact correction/deletion decision
  source row is updated, but old values exist in warehouse,
  support SaaS, DLQ, nightly QA snapshot and backup restore chain

Change I:
  JUnit tests confirm all source table columns have a tag
  dashboard shows "100% classified"
  no negative recipient tests, no actual payload scans
~~~

### Bài tập dành cho người học

1. Vẽ **data-flow graph** có source/transform/destination và chỉ rõ mọi **hidden sinks/copies**.
2. Xác định **nhãn và purpose restrictions** cần propagate theo từng field và dạng output.
3. Phân loại A–I thành **missing label, stale version, wrong composition, unauthorized downgrade, enforcement failure, copy lifecycle gap hoặc combination**.
4. Thiết kế **test oracle** cho SQL projection, CDC before/after, Kafka headers, warehouse join, aggregate, API DTO, SaaS and AI tool.
5. Xác định những hành vi phải **deny/restrict ngay** trước khi có approval mới.
6. Viết **negative tests** với synthetic tenant A/B và banned field canaries.
7. Thiết kế **schema migration gate** để field mới không tự xuất qua serializer/CDC.
8. Đề xuất **policy for out-of-order label events**, current-version reads và reconciliation.
9. Đề xuất cách kiểm **small-group/repeated-query inference** cho aggregate.
10. Kiểm thử **current deletion/correction decision** áp đến materialized view, SaaS và restore.
11. Phân biệt khi nào có thể **giữ pipeline nội bộ restricted** và khi nào phải chặn **external egress**.
12. Mô tả **metrics, coverage, evidence và owner** chứng minh mỗi finding được xử lý.
13. Phân biệt **source label classification** và **quyền đọc/export** của downstream account.
14. Xác định test suite nào có thể chạy trên **T0 synthetic fixtures** thay vì QA clone chứa production data.
15. Viết báo cáo không tuyên bố “all copies deleted” khi vendor backup chưa có bằng chứng.

## 46. Hướng giải tham khảo cho tình huống

### Bước 1 – Dựng graph và tìm edges ngoài inventory

Tạo nodes cho **orders/customer_profile/support_ticket SoR**, JDBC/JPA service, REST/GraphQL/AI tool output, Kafka before/after events, DLQ/replay, warehouse joined table, BI aggregate, CSV exporter, SaaS AI processing, logs/APM, CDN, QA snapshot và backups. Mỗi edge ghi **producer version, source/target fieldRefs, transformation, purpose, recipient, region, owner và copy retention**. Những edges chưa xác minh là **UNKNOWN**, không coi là absent.

### Bước 2 – A: field mới identityDocumentRef phải fail-safe

Migration bổ sung ID document reference nhưng **catalog chưa được duyệt**. CI phải phát hiện unclassified column/JSON path và **ngăn serialization/public egress**, dù full entity mapper có thể tự copy. Bổ sung **stable fieldRef, category IDENTITY_DOCUMENT_LINK, sensitivity theo policy, purpose restrictions, data owner decision** và sửa controller thành explicit DTO/projected SQL. Metadata fix không đủ nếu endpoint vẫn trả field.

### Bước 3 – B: CDC label/header sai và full before/after

Event v2 chứa identityDocumentRef nhưng header vẫn INTERNAL từ v1: **source/contract mismatch**. Giảm CDC output theo use case nếu có thể; nếu phải có internal raw changelog, bảo vệ topic theo **effective source categories + tenant + purpose/consumer ACL**, không phát cho merchant/BI mặc định. Kiểm **before image, bootstrap, DLQ, replay** và stale labels; không để consumer tự hạ nhãn vì header string.

### Bước 4 – C: JOIN cần compose categories và permissions

warehouse.order_customer_join có **CONTACT, LINKABLE_IDENTIFIER, OPERATIONAL** và có thể suy ra profile. Chỉ kế thừa orders.status=INTERNAL là sai. Cần field lineage cho **cả orders và customer_profile**, phân loại output/join inference, kiểm **analytics principal không có raw contact export** và tách dataset/report đã tối thiểu với full restricted join table. Không chỉ sửa table tag rồi giữ export permission.

### Bước 5 – D: aggregate không tự PUBLIC

Groups với count=1 và repeated minute/region filters gây **inference/differencing risk**. Dùng purpose-reviewed aggregation contract, coarse enough buckets, group suppression/budgets hoặc các biện pháp thống kê phù hợp threat model; không áp một threshold universal rồi khẳng định anonymous. Chỉ downgrade sau **approved transformation decision** có source versions/recipient/utility/privacy evidence.

### Bước 6 – E: AI SaaS tạo recipient/purpose/copy mới

Chặn hoặc giới hạn **AI raw ticket sync** cho đến khi có **recipient/subprocessor, model feature, region, training/logging/retention và deletion capabilities** được review. Dùng **narrow tool response và ACL-aware retrieval**, kiểm synthetic prompt canary, label-aware chunk/embedding/summary lifecycle. Không chờ annual audit vì data flow đã thay.

### Bước 7 – F: cache phải theo quyền và representation

Cache chỉ key theo orderRef/route gây cross-tenant disclosure. Sửa **principal/tenant/permission/contract-aware cache policy** hoặc không cache shared cho personalized sensitive responses; kiểm quyền khi cache hit và invalidate khi entitlement/labels đổi. Test tenant A/B với orderRef synthetic trùng/vượt scope phải **không nhận dữ liệu nhau**. Nhãn đúng trên cache không thay enforcement.

### Bước 8 – G: reclassification ordering và index

labelVersion=5 phải không bị rollback bởi version=3. Áp **monotonic version handling/reconcile trusted current policy** theo contract; các derived indexes được **invalidate/relabel/reindex** hoặc chặn serving cho actor không còn quyền. Test reorder/duplicate/dropped event và registry outage. Không áp nhãn v3 lên raw events mới rồi mở rộng quyền.

### Bước 9 – H: correction/deletion và backup copies

Source correction/deletion phải được propagate tới **warehouse/materialized views, SaaS copies, cache, search index và event replay** theo khả năng/valid hold. Backup restore point phải có **current decision reconciliation trước phục vụ**. QA clone production-derived không tự trở thành synthetic; xử lý **source/provenance, masking, tenant access, snapshot/disposition**. Ghi per-copy state, bao gồm **PENDING_VENDOR_ATTESTATION/UNKNOWN_BACKUP_SCOPE** khi chưa thể verify.

### Bước 10 – I: đổi definition of done

“100% source table tags” chỉ là **metadata coverage**. Definition of done cần **approved field contracts, current lineage edges, transform/declassification reviews, exact serialized output, positive/negative consumer/tenant tests, sink scans, cache/replay/restore tests và copy lineage**. Mỗi test result gắn **schema/policy/label vocabulary versions** hiện hành.

### Bước 11 – Hành động containment theo mức rủi ro

Có thể cho phép **nội bộ restricted processing** nếu đúng purpose/quyền và cần thiết để tránh gián đoạn, trong khi **chặn external egress, public BI export, raw AI ticket sync và cross-tenant cache path**. Không tự bật tất cả sau khi sửa metadata: go-live mỗi flow cần technical proof và acceptance đúng thẩm quyền.

### Bước 12 – Bảng quyết định cuối

| Đường/biến đổi | Expected decision | Test chứng minh |
| --- | --- | --- |
| Customer order summary | Conditional allow | Exact DTO fields, owner/tenant auth, no raw logs. |
| CDC full row topic | Restricted | Schema/category + topic ACL + before/after/DLQ checks. |
| Merchant status webhook | Allow minimal | Recipient-specific event fields, no contact/identity. |
| Warehouse raw join | Restricted | Multi-source label compose, export action deny for BI. |
| BI small group report | Review/restrict | Inference/differencing and recipient approval. |
| AI raw ticket summary | Suspend/restrict | Subprocessor/purpose/ACL/retention/deletion evidence. |
| Cross-tenant CDN cache | Block | Negative cache hit across tenant A/B. |
| Delayed label v3 event | Reject rollback | Version/order/replay tests. |
| Restore old backup | Restrict before serving | Current deletion/hold/policy reconciliation test. |
| Shared QA production clone | Restrict/review | Provenance, masking, secrets/CI output/TTL tests. |

Đây là **hướng giải học tập**. Quyết định cuối trong hệ thống thật phụ thuộc **contract, policy, purpose, data owner, quy định áp dụng và kết quả test có scope**; không lấy một ví dụ giả lập làm phê duyệt hoạt động.

## 47. Anti-pattern và sai lầm phổ biến

| Anti-pattern | Vì sao không đủ hoặc sai | Cách cải thiện |
| --- | --- | --- |
| Tất cả bảng đã có tag nên propagation PASS | Tag ở node không chứng minh cạnh/copy | Source-to-sink lineage và runtime tests. |
| Nhãn được copy sang event header nên an toàn | Broker/consumer không nhất thiết enforce | Topic ACL, recipient/field contract và negative tests. |
| Metadata CONFIDENTIAL tự chặn access | Label không tự cấp/deny SQL/API rights | Bind policy vào IAM/RLS/serializer/export. |
| Copy nhãn từ tên table khi JOIN | Bỏ qua fields/tenants/purposes khác | Compose contributing sources và review inference. |
| Lấy trung bình sensitivity của file | Một RESTRICTED field vẫn có thể đọc | Protection floor và field-specific restrictions. |
| max(sensitivity) giải quyết mọi ràng buộc | Purpose/region/hold không phải linear levels | Compose riêng từng dimension, deny incompatible. |
| Hash email rồi tự PUBLIC | Stable hash có thể link/guess | Reidentification/recipient review. |
| Aggregate = anonymous | Nhóm nhỏ/repeated queries có thể suy ra | Privacy review trước declassification. |
| Masked field có nghĩa toàn record sạch | Free text/log/attachment còn raw PII | Whole data path và copy assessment. |
| Nhãn của output thấp nên source cũng thấp | Source/backup vẫn có raw data | Phân loại từng asset và giữ lineage. |
| Chỉ test JSON body | Headers/errors/filename/logs vẫn lộ | Scan toàn representation và sinks. |
| DTO allowlist đủ nên bỏ query projection | ORM vẫn load/cache/log raw entity | Source-side narrow query khi khả thi. |
| Client gửi label=PUBLIC được tin | Caller có thể tự downgrade | Trusted server-side classification registry. |
| Thiếu label xem như PUBLIC | Fail-open khi parser/registry lỗi | UNKNOWN→RESTRICT/REVIEW. |
| New optional API field tự được publish | Compatibility khác privacy approval | Schema/field necessity release gate. |
| Rename field tạo tag mới mặc định | Mất stable identity và restrictions | Versioned fieldRefs/alias mappings. |
| GraphQL root resolver có quyền là đủ | Nested field/alias có thể lộ | Resolver field auth và selection tests. |
| FieldMask do client chọn là quyền | Client có thể xin raw ID docs | Requested ∩ allowed ∩ authorized. |
| Truyền mọi field qua CDC để dễ debug | Before/after và DLQ chứa secrets | Purpose-scoped CDC/ACL/replay control. |
| Event v3 có thể ghi đè label v5 | Rollback policy qua out-of-order | Version compare/dedup/reconciliation. |
| Warehouse table chỉ mang nhãn bảng orders | JOIN tạo CONTACT/INFERRED data | Multi-source dependency graph. |
| Cache không cần label vì có TTL | TTL không chặn serving sau revoke | Entitlement/label-aware validation. |
| Search chunk là metadata kỹ thuật | Content và embeddings có thể nhạy cảm | Content classification + ACL + deletion. |
| Prompt bảo model không lộ PII là đủ | Raw data đã được gửi model | Narrow tool/retrieval input trước AI. |
| CDN response chỉ cache theo URL | Cross-user/tenant data mixing | Private keyed representation hoặc no-store. |
| Label trên backup đủ để bảo vệ | Restore role/quyền có thể rộng | Effective restore access + current decisions. |
| QA clone production mặc định T0 | Copy raw data còn sensitivity | Provenance/masking/approval/TTL. |
| Log security được giữ vô hạn | Audit logs vẫn có PII/copies | Metadata-only logging + record-class retention. |
| Test scanner sạch nghĩa là file anonymous | Format/coverage/inference có giới hạn | Coverage, content and privacy review. |
| Synthetic test không cần isolation | Side effects có thể gửi email/SMS thật | Mock/egress deny/test principals. |
| Test chỉ dùng người có quyền | Không chứng minh isolation | Denied actors/tenants/recipients. |
| Test status 200 tức policy đúng | Metadata/forbidden fields/copies có thể sai | Exact outputs + source/recipient negative tests. |
| Test có 1 historical PASS áp cho mọi release | Schema/contract/policy thay đổi | Bind evidence to current versions. |
| Một câu count(*) = 0 chứng minh không có copy | Untracked source/sinks không nằm trong catalog | Discovery và external evidence. |
| Hạ nhãn vì tên function sanitizeData | Transform có thể vẫn linkable | Independently approved reclassification. |
| Update label ở source là sửa mọi downstream | Cache/index/replay/vendor còn stale | Propagation monitoring/reconciliation. |
| Delete record ở DB xong là hết copies | Backups/DLQ/exports còn data | Per-copy lifecycle evidence. |
| Vendor nhận classification string là tuân thủ | Vendor controls/mapping chưa được verify | Contract, field, action, region và actual test. |
| Dùng PII thật làm test canary | Tạo thêm disclosure không cần | Inert synthetic values và scope-limited tests. |
| Nhãn là thông tin PUBLIC có thể gửi mọi nơi | Labels có thể tiết lộ policy/asset info | Metadata access and recipient minimization. |
| Không có evidence từ vendor mà ghi VERIFIED | Attestation khác direct observation | Scope/limitations/UNKNOWN rõ. |
| Chỉ báo PASS/FAIL tổng hợp | Che metadata fail hoặc runtime fail riêng | Split dimensions, evidence và remediation. |

## 48. Checklist tự đánh giá và kết quả học tập

### Kiểm tra thiết kế trước khi viết tests

- Tôi xác định được **Test label propagation** khác với classification một bảng/cột?
- Tôi hiểu **category, sensitivity, purpose, tenant, record class, residency, retention, restrictions và provenance** là các chiều khác nhau?
- Tôi dùng **trusted label registry**, không tin label do client tự khai?
- Tôi có **stable fieldRef/assetRef và schema/label/policy versions**?
- Tôi định nghĩa **source, transformation, destination, owner, consumer và recipient** cho từng edge?
- Tôi có **lineage graph** bao gồm DB, API, CDC, broker, warehouse, cache, logs, search, AI, backups, vendor, QA?
- Tôi phân biệt **asset metadata label** và **runtime access control**?
- Tôi có **độc lập oracle** xác định expected label/permissions thay vì so output với chính nó?
- Tôi biết những transform nào **COPY, PROJECT, JOIN, UNION, AGGREGATE, MASK, TOKENIZE, DERIVE**?
- Tôi không giả định một **max(sensitivity)** xử lý được mọi purpose/tenant/region constraints?
- Tôi biết **JOIN/derived inference** có thể nâng risk dù source fields có nhãn thấp?
- Tôi biết masking/hash/tokenize/aggregate **không tự anonymous**?
- Nếu declassification được phép, có **owner decision/evidence gắn transform và recipient**?
- Tôi có default cho **UNKNOWN/MISSING/STALE/CONFLICT** và registry outage?

### Kiểm thử theo kỹ thuật và data flow

- Test **projection** chứng minh field không cần **không xuất thực tế**, không chỉ được ẩn ở UI?
- Test **SQL JOIN/UNION** xét cả source categories, tenant và purpose compatibility?
- Test **ETL/ELT/materialized views** có source lineage và output classification review?
- Test **CDC snapshot/before/after/tombstone** có versioned labels và event controls?
- Test **Kafka topic ACL, consumer permissions, DLQ/replay** bằng synthetic data?
- Test **REST/GraphQL/gRPC** xét fields thực, nested paths, client selectors và negative rights?
- Test **SSE/WebSocket** kiểm revocation/revalidation trên events phát muộn?
- Test **headers, errors, attachments, exports, mobile/browser caches**, không chỉ JSON body?
- Test **logs/APM/metrics/ORM SQL binds** không ghi raw contact/identity/secrets ngoài scope?
- Test **PDF/image/OCR/unstructured content** xét metadata/text layer và coverage?
- Test **search index, embeddings, AI prompts, retrieval và generated summary** theo source/current ACL?
- Test **backup/restore** theo current label, deletion, correction, hold và tenant scope?
- Test **vendor SaaS/subprocessor/AI feature** khi recipient/region/purpose đổi?
- Test **QA/CI fixtures** không làm raw production data thành T0 chỉ vì đường dẫn file?
- Test **all known copies** có label/owner/retention/rights, kể cả historical/versions?
- Test **cross-tenant/unauthorized actor** không được đọc ngay cả field ít nhạy cảm?
- Test **READ vs EXPORT** và field-level policy thay vì chỉ có role name?

### Kiểm thử phiên bản, thời gian và failure

- Test **ADD/RENAME/DROP/NEST fields** không tự mất hoặc hạ nhãn?
- Test **schema evolution/legacy event versions** không tự xuất field mới/old raw payload?
- Test **out-of-order, duplicate, delayed, lost events** có dedup/reconciliation?
- Test **source label upgraded** dẫn tới derived/cache/index restrictions hiện hành?
- Test **registry outage** không làm public egress fail-open?
- Test **stale cache hoặc materialized result** không phục vụ trái quyền?
- Test **correction/deletion/hold** được đối soát tại output và restore?
- Test **unknown file formats/partial scans** ghi trạng thái giới hạn, không CLEAN?
- Test **release gate** dùng cùng versions của source, transform, policy và output?
- Test **runtime vs governance** có hai kết quả riêng và đủ negative cases?

### Bằng chứng, vận hành và phản ứng

- Tôi có **manifest theo edge/version/test run** với expected vs observed metadata?
- Tôi lưu **policy YAML, source field mappings, SQL catalog/test results, code tests và run evidence**?
- Tôi đo **label/lineage coverage, drift, forbidden egress, lag, copy lifecycle và remediation backlog**?
- Tôi biết coverage chỉ có ý nghĩa với **inventory và sinks thực đã được kiểm kê**?
- Tôi không tạo thêm PII/secret khi logging findings hoặc làm screenshots/debug?
- Tôi có runbook **contain → trace copies → reclassify → enforce → reconcile → verify**?
- Tôi có thể phân biệt **OBSERVED, VENDOR_ATTESTED, PARTIAL_COVERAGE, UNKNOWN và VERIFIED_IN_SCOPE**?
- Tôi không tuyên bố **all copies deleted** nếu vendor/backups/Git history chưa có evidence?
- Tôi có thể giải thích **một label đúng không tự chứng minh người nhận có quyền**?
- Tôi có thể trình bày **những data flows đã được test, những flows còn UNKNOWN và ai chịu trách nhiệm đóng gap**?

### Bộ artifact tối thiểu nên có

1. **Data map và classification inventory:** stable field/asset refs, data categories, source labels, lineage/recipient/copy map và current schema/label versions.
2. **Propagation and decision contracts:** mapping từng COPY/PROJECT/JOIN/AGGREGATE/MASK/DERIVE, expected label rules, purpose/tenant/recipient policies và declassification decisions.
3. **Executable verification:** synthetic fixtures, Java/JUnit unit tests, SQL/CDC/API/message/AI/copy integration checks, metamorphic properties và serialized-output negative tests.
4. **Operational evidence:** CI gate, actual runtime observations, test manifest, monitoring, drift/incident handling, retention/deletion/restore reconciliation và limitations.

Nếu thiếu **(1)**, test không biết những edges nào tồn tại. Nếu thiếu **(2)**, pipeline có thể tự hạ nhãn sai. Nếu thiếu **(3)**, policy chỉ nằm trên giấy và data có thể rò qua actual paths. Nếu thiếu **(4)**, một kết quả PASS cũ không phản ánh source/version/recipient mới hoặc historical copies.

**Kết quả học tập mong đợi:** người học có thể **thiết kế và thực thi Test label propagation** theo đúng phạm vi module bảo vệ/phân loại/tối thiểu hóa dữ liệu; xây graph source-to-sink và test oracle theo **category, sensitivity, purpose, tenant, recipients và lifecycle**; kiểm propagation qua **SQL/ETL/CDC/Kafka/REST/GraphQL/gRPC/AI/search/logs/backups/vendor/QA**, phát hiện **missing, stale, conflicting labels, unauthorized downgrade và enforcement failures**, và xây **policy YAML, evidence JSON, SQL catalog, Java/JUnit tests, pseudocode, Mermaid workflow, metrics, E2E test matrix, incident runbook và case study** để kiểm chứng hệ thống không phát dữ liệu ngoài scope.

**Kết luận:** Kiểm thử label propagation không kết thúc khi một field có nhãn hoặc một job gắn tag chạy thành công. Chỉ có thể kết luận **PASS trong phạm vi đã kiểm chứng** khi nhãn đúng theo provenance và transform, quyền/recipient/purpose được enforce trong runtime, bản sao/copy lifecycle được quản lý và bằng chứng đủ rõ để truy lại. Mục tiêu là **đúng nhãn, đúng nguồn, đúng phép biến đổi, đúng người nhận, đúng quyền và đúng vòng đời có thể kiểm chứng**.
