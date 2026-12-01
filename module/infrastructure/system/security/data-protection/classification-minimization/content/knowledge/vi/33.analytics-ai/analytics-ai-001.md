# Analytics purpose — Xác định và giới hạn mục đích sử dụng dữ liệu phân tích

## 1. Analytics purpose là gì?

**Analytics purpose** là **mục đích cụ thể, được xác định và quản trị** mà một tổ chức dùng dữ liệu để tạo thống kê, báo cáo, chỉ số, dự báo hoặc insight phục vụ một quyết định hay quy trình. Không nên hiểu mục đích phân tích chỉ là nhãn chung `analytics`: “đếm số đơn giao trễ để cải tiến vận hành” khác căn bản với “xây hồ sơ sở thích của từng người để nhắm quảng cáo”, dù cả hai cùng sử dụng dữ liệu đơn hàng.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài này gắn trực tiếp với kiến thức về **data inventory, classification, data labeling, purpose limitation, data minimization, masking, retention, deletion và bảo vệ bản sao**. Mục tiêu là tránh việc dữ liệu đã đi vào kho phân tích trở thành “dữ liệu dùng lại cho mọi việc” không có giới hạn.

Một analytics purpose tốt trả lời được:

1. **Câu hỏi nghiệp vụ là gì?** Ví dụ: “Tỷ lệ giao hàng đúng hẹn theo tuần là bao nhiêu?”
2. **Ai chịu trách nhiệm và ai dùng kết quả?** Đội vận hành logistics và người được phép đọc dashboard.
3. **Quyết định nào phụ thuộc kết quả?** Điều phối tài xế hoặc cải thiện SLA.
4. **Dữ liệu tối thiểu cần thiết là gì?** Trạng thái giao hàng, mốc thời gian, loại dịch vụ, vùng rộng.
5. **Độ chi tiết cần đến đâu?** Tổng hợp theo tuần/vùng, không cần hồ sơ cá nhân.
6. **Phạm vi chủ thể, tenant, thời gian và vị trí lưu là gì?**
7. **Cơ sở xử lý và điều kiện áp dụng là gì?** Phải được review theo bối cảnh pháp lý/chính sách thực tế, không tự suy chỉ từ nhãn “phân tích”.
8. **Bên nhận có được phép nhận loại dữ liệu này không?** Internal BI hay nhà cung cấp bên ngoài.
9. **Dữ liệu và output còn được giữ bao lâu?** Có cơ chế thu hồi/quyết định xóa không?
10. **Thay đổi mục đích sẽ được duyệt và kiểm thử thế nào?**

### 1.1. Phân biệt câu hỏi phân tích và một mục đích đủ điều kiện

Một yêu cầu “đưa tất cả customer events vào lake để sau này khai thác” chưa mô tả mục đích cụ thể. Nó không nói rõ insight cần tạo, fields, thời gian, người nhận hay retention. Tương tự, “tăng trưởng”, “AI” hoặc “data science” quá rộng để trở thành quyền truy cập mọi nguồn dữ liệu.

Ngược lại, `on_time_delivery_measurement` là một purpose code có thể được kiểm định: chỉ lấy các trường cần đo thời gian hứa giao và thời gian thực tế, dùng output tổng hợp, có owner và thời hạn.

### 1.2. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt **purpose**, **cơ sở xử lý/authorization**, **kỹ thuật phân tích**, **data contract**, **metric** và **output recipient**.
- Viết mục đích phân tích đo được, có scope và điều kiện thay đổi.
- Tạo ma trận **purpose × dataset × field × grain × time × recipient × retention**.
- Tìm **secondary use/purpose creep** khi data được chuyển vào warehouse, BI, SDK, AI hoặc model training.
- Thiết kế khai báo mục đích trong data inventory, lineage, access policy và event contracts.
- Chọn projection, aggregation, suppression, sampling hoặc pseudonymization đúng rủi ro.
- Quản trị re-use dữ liệu, consent/preference khi áp dụng, thay đổi policy và downstream copies.
- Thiết kế tests, audit và review cho purpose enforcement trong môi trường multi-tenant.

## 2. Vì sao analytics cần một purpose riêng?

Các hệ thống phân tích thường có xu hướng lưu và kết hợp dữ liệu từ nhiều nguồn. Việc lưu trữ tập trung làm nảy sinh ba rủi ro lớn:

**Thứ nhất, dữ liệu bị mở rộng phạm vi sử dụng.** Địa chỉ giao hàng được thu thập để giao đơn không có nghĩa có thể dùng địa chỉ chi tiết để suy diễn thu nhập, hành vi hoặc gửi quảng cáo. Khi chuyển sang data lake, không được “reset” mục đích ban đầu.

**Thứ hai, độ chi tiết bị vượt nhu cầu.** Một dashboard có thể chỉ cần tổng số đơn theo tuần nhưng pipeline lại lưu email, tên, địa chỉ, nội dung ticket và payment reference ở raw fact table rồi cấp quyền rộng cho analyst.

**Thứ ba, dữ liệu được sao chép quá nhiều.** Sự kiện đi qua SDK, message queue, ETL staging, bronze/silver/gold layers, BI extracts, notebooks, AI feature stores và files export; mỗi bản sao có retention và recipient khác nhau.

### 2.1. Ví dụ: ba yêu cầu cùng dùng dữ liệu đơn hàng

| Yêu cầu | Mục đích | Đơn vị phân tích tối thiểu | Dữ liệu không cần |
|---|---|---|---|
| Theo dõi giao hàng đúng hạn | Vận hành dịch vụ | Vùng rộng × tuần × loại giao hàng | Email, số điện thoại, địa chỉ cụ thể |
| Đối soát doanh số tháng | Báo cáo tài chính | Tháng × tiền tệ × trạng thái | Nội dung chat, lịch sử duyệt sản phẩm |
| Phân tích sở thích từng cá nhân | Cá nhân hóa/marketing | Có thể cần dữ liệu cấp chủ thể | Không thể tự lấy quyền từ hai mục đích trên |

Cùng một nguồn dữ liệu không đồng nghĩa cùng một điều kiện sử dụng. Mục đích thứ ba có thể yêu cầu đánh giá bổ sung về tính cần thiết, cơ sở xử lý, minh bạch, quyền từ chối và tác động tới chủ thể. Bài học **không** giả định một căn cứ pháp lý hoặc cơ chế consent áp dụng chung cho mọi nơi.

### 2.2. Analytics output cũng có thể nhạy cảm

Một biểu đồ tổng hợp có thể rò thông tin nếu nhóm rất nhỏ, ví dụ “chỉ một khách ở một mã bưu chính hiếm đã mua loại hàng đặc biệt”. Cần phân loại **cả output**, không chỉ nguồn. Việc bỏ tên không đủ nếu thông tin vẫn có thể liên kết hoặc suy ngược danh tính.

### 2.3. Tối ưu quyết định, không tối đa hóa dữ liệu

Không đo chất lượng chương trình analytics bằng số terabytes đã thu thập. Một output với 12 dòng thống kê có thể giải quyết vấn đề vận hành tốt hơn một dump 2 triệu hồ sơ. Nên ưu tiên **câu hỏi cần trả lời, dữ liệu thật sự cần và tính đúng của chỉ số**.

## 3. Purpose, lawful basis, consent và policy khác nhau ra sao?

Trong thiết kế hệ thống, những khái niệm này liên quan nhưng không thay thế nhau.

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Purpose** | Dữ liệu được dùng để làm gì? | Đo SLA giao hàng |
| **Basis/authorization** | Việc xử lý có điều kiện/căn cứ nào cho phép? | Quyết định qua legal/privacy review áp dụng |
| **Collection notice/transparency** | Chủ thể được thông báo gì, ở thời điểm nào? | Thông báo mục đích đo dịch vụ |
| **Consent/preference** | Có lựa chọn/chấp thuận nào cần tôn trọng trong trường hợp áp dụng? | `optional_analytics` disabled |
| **Data contract** | Asset, fields, grain, output nào được chuyển? | `delivery_status`, `promised_at`, `delivered_at` |
| **Access policy** | Ai được xử lý/tải output trong scope nào? | BI analyst theo tenant |
| **Retention policy** | Khi nào raw/aggregate/feature sẽ hết hạn? | Reference tới policy registry |
| **Data classification** | Dữ liệu cần mức bảo vệ nào? | Confidential/Restricted |

### 3.1. Không dùng một nhãn “consented” thay mọi điều kiện

Một consent signal, nếu được sử dụng, chỉ có ý nghĩa trong **scope và mục đích** đã gắn với nó, ở thời điểm được thu thập và theo yêu cầu thực tế. Nó không tự cho quyền giữ mọi bản sao vô hạn, gửi dữ liệu sang vendor mới hoặc dùng raw data cho model training.

Tương tự, không được nói “analytics luôn cần consent” hoặc “analytics nội bộ luôn không cần consent” như quy luật phổ quát. Phải đánh giá **pháp luật, chính sách, loại dữ liệu, sự kỳ vọng của chủ thể, transparency, quyền và rủi ro** theo bối cảnh.

### 3.2. Consent/preferences trong vận hành

Nếu một use case phụ thuộc signal lựa chọn của người dùng, pipeline phải xác minh signal hiện hành và phạm vi áp dụng. Người dùng đổi preference có thể ảnh hưởng **tương lai**, dữ liệu đã thu và downstream uses theo quy tắc được phê duyệt; không mặc định mọi loại telemetry có cùng semantics.

### 3.3. Các mục đích tương thích hay mới hoàn toàn?

Một yêu cầu phân tích thứ cấp cần được xem xét theo tiêu chí/khung chính sách có thẩm quyền: mối quan hệ với mục đích ban đầu, kỳ vọng chủ thể, loại dữ liệu, hậu quả có thể xảy ra, safeguards và cơ sở xử lý. Không lấy **cùng team**, **cùng vendor** hoặc **đã có dữ liệu trong warehouse** làm bằng chứng tự động rằng mục đích mới được phép.

## 4. Viết purpose statement rõ, kiểm tra được

Một purpose statement nên cụ thể đến mức có thể dùng để chấp nhận hoặc từ chối một truy vấn và một việc chia sẻ dữ liệu.

### 4.1. Mẫu câu

> “Phân tích [chỉ số/quyết định] cho [quy trình/đơn vị] bằng [asset/category cần thiết] ở độ chi tiết [grain] trong khoảng [time scope], chỉ cung cấp [output/recipients], giữ [theo policy], loại trừ [những cách dùng khác].”

Ví dụ:

> “Đo tỷ lệ giao hàng đúng hạn theo tuần và vùng phục vụ để cải thiện phân bổ nguồn lực logistics; dùng timestamps và trạng thái giao hàng của các đơn trong tenant được duyệt; xuất tỷ lệ và số lượng nhóm tổng hợp cho đội vận hành; không sử dụng email, nội dung chat, payment reference hoặc quảng cáo cá nhân; thời hạn theo policy thống kê vận hành.”

### 4.2. Purpose anti-patterns

| Mục đích quá rộng | Tại sao chưa đạt | Cách làm rõ |
|---|---|---|
| “Analytics” | Không có câu hỏi, field hoặc recipient | “Đo tỷ lệ hoàn tất checkout mỗi tuần” |
| “AI improvement” | Không rõ training, inference hay evaluation | “Đánh giá độ chính xác bộ phân loại ticket bằng tập dữ liệu giả/được duyệt” |
| “Product growth” | Không rõ tracking nào | “Đo tỷ lệ hoàn tất onboarding theo phiên đã được phép” |
| “Customer intelligence” | Có nguy cơ profiling ngoài kỳ vọng | Xác định từng use case và legal/privacy review |
| “Future research” | Không giới hạn thời gian/phạm vi | Xây request cụ thể khi xuất hiện nghiên cứu |
| “Fraud/marketing/general” | Gộp mục đích có điều kiện khác nhau | Tách purpose IDs, contracts, decisions |

### 4.3. Purpose phải có owner

Data analyst hoặc nhóm sản phẩm có thể đề xuất mục đích; data owner chịu trách nhiệm về dữ liệu, privacy/legal/security review những điều kiện cần, platform owner enforce policy. Một ô văn bản tự khai từ user **không phải approval**.

## 5. Purpose registry — danh mục mục đích có vòng đời

Một **purpose registry** là nguồn cấu trúc ghi chính xác những mục đích đang được phê duyệt, asset/fields cần thiết, recipients, expiry/review triggers và những điều cấm sử dụng lại.

### 5.1. YAML minh họa

~~~yaml
analytics_purpose:
  purpose_id: delivery_sla_weekly
  version: 2
  status: approved
  name: Do ty le giao hang dung han theo tuan
  business_question: Ti le hoan tat dung han theo tuan va vung la bao nhieu?
  decision_supported: allocate_logistics_capacity
  purpose_owner: logistics-operations
  data_owner: commerce-data-governance
  legal_privacy_assessment_ref: review/delivery-sla-v2
  review_status: approved_for_described_scope

  source_assets:
    - asset_ref: commerce.shipments
      fields:
        - tenant_id
        - shipment_id
        - promised_delivery_at
        - actual_delivery_at
        - shipment_status
        - service_region_code
      query_filter_ref: policies/authorized-tenant-scope
  categories:
    - service_timestamps
    - shipment_status

  processing:
    aggregation_grain: tenant_week_service_region
    prohibit_row_level_publication: true
    small_group_disclosure_review: required
    use_raw_identifier_only_for_deduplication: true

  recipients:
    internal:
      - approved_logistics_bi_workspace
    external: none

  prohibited_secondary_uses:
    - individualized_ad_targeting
    - unapproved_model_training
    - raw_contact_enrichment

  lifecycle:
    raw_staging_retention_ref: policies/logistics-raw-stage
    aggregated_output_retention_ref: policies/logistics-weekly-metrics
    export_policy_ref: policies/analytics-aggregate-export

  enforcement:
    authorization_policy_ref: policies/delivery-sla-analytics
    data_contract_ref: contracts/delivery-sla-v2
    owner_approval_ref: approvals/delivery-sla-v2
    strict_field_allowlist: true
    recipient_allowlist: true

  review_on:
    - new_data_field
    - new_recipient_or_vendor
    - aggregation_grain_changed
    - change_to_source_classification
    - consent_or_preference_requirement_changed
    - proposed_training_or_profiling
    - retention_or_region_changed
~~~

Đây là **DSL minh họa**, không phải cấu hình tự động có hiệu lực trong mọi hệ thống. `review_status: approved` phải được liên kết tới nguồn phê duyệt đáng tin; client hoặc notebook không được tự điền rồi có quyền đọc dữ liệu.

### 5.2. Versioning và thời điểm hiệu lực

Một purpose đã được phê duyệt v1 không tự bao phủ fields/recipient mới ở v2. Query jobs, SDK events, data contracts và model pipelines phải biết `purpose_id` và version có hiệu lực tại thời điểm xử lý. Một job đang chạy theo v1 có thể cần re-evaluate nếu policy/retention/labels thay đổi.

### 5.3. Trạng thái mục đích

~~~text
DRAFT
  -> UNDER_REVIEW
  -> APPROVED
  -> ACTIVE
  -> SUSPENDED
  -> RETIRED

Thay đổi:
  APPROVED v1 -> CHANGE_REVIEW -> APPROVED v2
  hoặc REJECTED / REQUIRES_NEW_PURPOSE
~~~

`RETIRED` phải dẫn tới việc ngừng thu thập/tái xử lý theo mục đích đó, kiểm tra bản sao và disposition theo policy. Nó không tự có nghĩa đã xóa mọi raw/aggregate data.

## 6. Data necessity matrix theo analytics purpose

Trước khi viết ETL, hãy chỉ ra **mỗi trường góp phần vào công thức chỉ số hoặc kiểm soát nào**. Một cột được phép đọc phục vụ nghiệp vụ gốc không mặc định cần cho analytics.

Giả sử một đơn hàng có:

~~~text
orders(
  order_id, tenant_id, customer_id, customer_name,
  email, phone, delivery_address,
  order_total, currency, status, completed_at,
  payment_reference, negotiated_discount,
  support_note, raw_debug_payload
)
~~~

Purpose: `monthly_revenue_reconciliation`, tạo tổng doanh thu đơn hoàn tất theo tháng và currency.

| Trường | Dùng cho purpose? | Cách xử lý |
|---|---|---|
| `tenant_id` | Có — giới hạn dữ liệu theo quyền | Dùng trong filter trusted |
| `completed_at` | Có — tháng báo cáo | Chuyển thành month grain |
| `order_total` | Có — tổng tiền | Aggregate |
| `currency` | Có — loại tiền | Giữ trong output |
| `status` | Có — lọc đơn hoàn tất | Filter |
| `order_id` | Có thể cần — dedupe/count | Dùng có kiểm soát ở compute, không output raw |
| `customer_id` | Không cho báo cáo này | Không chọn |
| `customer_name`, `email`, `phone` | Không | Không chọn |
| `delivery_address` | Không | Không chọn |
| `payment_reference` | Không | Không chọn |
| `negotiated_discount` | Không theo định nghĩa hiện tại | Review nếu metric change |
| `support_note`, `raw_debug_payload` | Không | Không chọn |

### 6.1. Nguồn được quét khác dữ liệu được công bố

Một query có thể đọc nhiều rows để tính tổng; **source rows processed** không bằng **output rows** hay **số chủ thể bị disclosure**. Vẫn phải quản lý quyền xử lý nguồn và retention của intermediates.

### 6.2. Không dùng `SELECT *` để tiết kiệm thiết kế

Một pipeline dùng wildcard có thể tự động thu thập cột mới `identity_document` khi schema nguồn thay đổi. Nên dùng projection tường minh và kiểm tra schema drift; unknown columns không được “mặc nhiên” đi vào bronze, warehouse, feature store hoặc BI.

### 6.3. Sự cần thiết phải xét theo thời gian

Một phân tích SLA tháng trước có thể không cần tất cả lịch sử từ ngày hệ thống ra đời. Thời gian thu thập/nhìn lại và retention của raw vs aggregate phải có lý do riêng. Không lưu raw dữ liệu 10 năm chỉ vì dashboard hiển thị 10 năm tổng hợp.

## 7. Data-flow mapping: analytics tạo những bản sao nào?

~~~mermaid
flowchart TD
  A["Ứng dụng giao dịch<br/>đúng mục đích nguồn"] --> B["Event producer / ETL<br/>allowlist và purpose tag"]
  B --> C{"Purpose và điều kiện<br/>hiện hành hợp lệ?"}
  C -->|"Không"| X["Không chuyển dữ liệu<br/>audit metadata tối thiểu"]
  C -->|"Có"| D["Restricted ingestion / staging<br/>TTL ngắn và access controls"]
  D --> E["Purpose-scoped transform<br/>filter, project, aggregate"]
  E --> F["Approved analytic dataset<br/>label, lineage, retention"]
  F --> G["BI / dashboard<br/>authorized viewers"]
  F --> H["Approved export / recipient<br/>policy gate"]
  F --> I["AI / feature pipeline<br/>new scope review when required"]
  G --> J["Output classification<br/>small-group disclosure review"]
  H --> J
  I --> J
  D -.-> K["Copy inventory + deletion lineage"]
  F -.-> K
  J -.-> K
~~~

### 7.1. Điểm đặt kiểm soát

- **Collection:** đừng phát events/fields không cần hoặc không được phép.
- **Ingestion:** xác thực nguồn, purpose và contract; tránh “raw dump by default”.
- **Transformation:** scope tenant/field/row và lọc đúng nghiệp vụ trước tạo bản sao lớn.
- **Storage:** labels, keys, ACLs, TTL, retention và lineage cho raw/derived.
- **Query:** người xem có purpose/asset/tenant/grain authorization.
- **Export/recipient:** quyền tải và chia sẻ tách với quyền xem.
- **AI reuse:** huấn luyện, embedding, profiling, inference cần đánh giá riêng.
- **Deletion/restriction:** áp trên bản nguồn và bản sao có liên kết trong phạm vi trách nhiệm.

### 7.2. Bronze/silver/gold không phải ranh giới miễn trách nhiệm

Trong kiến trúc medallion, một bronze layer chứa nguyên events có thể nhạy cảm hơn gold aggregates. Chỉ vì “bronze là tạm” không có nghĩa không cần purpose, encryption, retention, deletion hoặc vendor access review. Silver/gold cũng không tự ẩn danh nếu chứa IDs liên kết.

### 7.3. Analytics event payload có thể là dữ liệu cá nhân

Một event `checkout_completed` có thể mang `session_id`, stable user ID, IP, device info, timestamp và basket details. Những trường này có thể liên kết cá nhân dù tên/email không xuất hiện. Thiết kế collection dựa trên **purpose** và data classification, không dựa vào quan niệm “telemetry thì không phải PII”.

## 8. Phân loại analytics purposes thành các use cases riêng

| Purpose ID minh họa | Đích nghiệp vụ | Dữ liệu tối thiểu | Điểm cần review |
|---|---|---|---|
| `delivery_sla_weekly` | Cải thiện giao vận | Delivery timestamps, trạng thái, vùng rộng | Small groups, vendor/tenant |
| `checkout_funnel_aggregate` | Cải thiện trải nghiệm | Bước funnel, thống kê phiên/nhóm phù hợp | Session linkability và preference |
| `capacity_forecasting` | Dự báo nhu cầu hạ tầng | Tổng load, traffic categories | IP/URL/token trong raw telemetry |
| `billing_reconciliation` | Đối soát tài chính | Order refs và số tiền, sau đó aggregate | Business retention và access |
| `fraud_pattern_review` | Phân tích rủi ro gian lận | Trường được phê duyệt cho phát hiện | False positives, sensitive profiling, review |
| `customer_support_quality` | Chất lượng hỗ trợ | Nhãn nhóm vấn đề/tổng hợp | Raw chat có dữ liệu nhiều người |
| `feature_adoption_metrics` | Đo sử dụng chức năng | Tần suất event tối thiểu | User-level tracking không cần |
| `personalized_recommendations` | Gợi ý cá nhân | Features được phê duyệt theo subject | Profiling, choice/conditions |
| `marketing_attribution` | Đo hiệu quả chiến dịch | Campaign events hợp lệ | Third-party SDK/cross-context |
| `model_evaluation` | Đánh giá AI | Synthetic/de-identified/test data được duyệt | Label provenance, leakage và retention |
| `model_training` | Huấn luyện/cập nhật AI | Tập data/feature đáp ứng điều kiện riêng | New purpose, provider, model artifacts |

Tên purpose không thay thế review. Ví dụ `fraud_pattern_review` có thể chính đáng trong một workflow nhưng không cho phép dùng thông tin tài chính nhạy cảm để xếp hạng khách cho quảng cáo.

## 9. Purpose-aware collection: hạn chế ngay từ SDK và event producer

### 9.1. Không gửi “full context” theo mặc định

Một analytics SDK có thể tự thu user ID, device ID, URL, query string, IP, screen name hoặc payload. Không nên giả định SDK chỉ gửi những fields lập trình viên nhìn thấy trong `track()`. Cần đánh giá **auto-collection**, cấu hình privacy, nơi dữ liệu được nhận, chế độ consent/preference và vendor processing.

### 9.2. Event contract minh họa

~~~yaml
analytics_event_contract:
  event_type: checkout_step_completed
  version: 1
  purpose_id: checkout_funnel_aggregate
  owner: product-analytics
  required_fields:
    - step_code
    - event_time_bucket
    - approved_tenant_scope_ref
  optional_fields:
    - coarse_client_platform
    - experiment_cohort_ref
  prohibited_fields:
    - full_name
    - email
    - phone
    - access_token
    - raw_url_query
    - payment_card_data
    - full_basket_contents
    - free_text_comments
  identity:
    persistent_individual_id: not_required_for_aggregate_use_case
    anonymous_or_ephemeral_ref: only_if_needed_and_reviewed
  schema:
    reject_unknown_fields: true
    no_arbitrary_properties_map: true
  lifecycle:
    ingestion_ttl_ref: policies/checkout-events
    aggregate_retention_ref: policies/checkout-funnel
  recipient:
    approved_analytics_workspace_only: true
~~~

### 9.3. Metadata và thời gian có thể tái nhận diện

Một event không có user ID vẫn có thể liên kết qua precise timestamps, location, device fingerprint và chuỗi hành vi hiếm. Giảm độ phân giải và số chiều khi đủ cho metric; không tuyên bố “anonymous” chỉ vì bỏ email.

### 9.4. Không dùng preference signal do client tự gửi mà không kiểm tra

Client có thể thông báo trạng thái lựa chọn theo quy trình phù hợp, nhưng server phải **diễn giải tín hiệu được xác minh theo policy**, scope và timing. Không đặt `purpose=fraud` hoặc `consent=true` do client khai làm chìa khóa mở quyền cho warehouse jobs.

## 10. Purpose-aware access control: mục đích phải được thực thi, không chỉ khai báo

Một query có câu `WHERE purpose='approved'` không đủ nếu `purpose` là tham số do người gọi tự đặt. Hệ thống phải ràng buộc **actor/workload + action + data asset + tenant/row/field + purpose ID/version + recipient + retention** với một quyết định quyền lấy từ nguồn tin cậy.

### 10.1. Ma trận điều kiện cho một analytics job

| Chiều | Câu hỏi | Nguồn quyết định |
|---|---|---|
| Actor/workload | Job nào, ai chịu trách nhiệm? | Service identity, approved job owner |
| Action | Read, transform, train, export hay share? | Action permission theo purpose |
| Asset | Bảng, stream, feature hoặc file nào? | Data catalog và authorization |
| Classification | Nhãn nguồn và output là gì? | Label registry + validation |
| Row scope | Tenant/cohort/khoảng kỳ nào? | Trusted dataset policy |
| Field scope | Những columns nào thật sự cần? | Versioned data contract |
| Purpose | Mục đích đã được phê duyệt và còn hiệu lực? | Purpose registry + evidence |
| Recipient | BI workspace/model/vendor nào? | Recipient approval |
| Time scope | Query kỳ nào, retention còn đúng? | Approved window và policy |
| Consent/preference | Điều kiện cần có còn hợp lệ nếu áp dụng? | Trusted signal service |
| Volume/export | Có vượt budget hoặc thay đổi grain? | Cumulative quota/output policy |
| Legal/hold | Có hạn chế hay ngoại lệ nào? | Current policy registry |

### 10.2. Hợp đồng quyền là một ràng buộc có phiên bản

~~~text
allowed = authorize(
  actor=trusted_service_identity,
  action="analytics.aggregate",
  asset="commerce.shipments",
  tenant_scope=resolved_authorized_tenants,
  row_scope=approved_reporting_period,
  fields=purpose_contract.allowed_fields,
  purpose=purpose_registry.active_version("delivery_sla_weekly"),
  recipient=approved_bi_workspace
)

if not allowed:
    deny_before_query_and_record_minimal_security_event()
~~~

Đây là giả mã. Không nên cho notebook tự gắn nhãn `approved_purpose` rồi chạy dưới một warehouse superuser. Khi mục đích bị suspended, role bị thu hồi hoặc contract thay đổi, các jobs định kỳ phải được re-evaluate.

### 10.3. RBAC, ABAC và purpose-based policies

- **RBAC:** nhóm analyst hoặc service được quyền truy cập dataset/view nào.
- **ABAC:** data classification, purpose, recipient, tenant, thời gian và môi trường.
- **ReBAC/row relationships:** actor được xem các records thuộc đơn vị/assignment nào.
- **Purpose-based controls:** một dataset có thể chỉ cho phép một nhóm xử lý nhất định, không cho raw export hoặc model training.
- **Separation of duties:** người khai báo mục đích không tự phê duyệt mở data access ở use case nhạy cảm.

Các lớp này bổ sung cho nhau. `FinanceAnalyst` không tự có quyền đọc mọi bảng chứa dữ liệu cá nhân của khách.

### 10.4. Purpose claims phải chống tự khai

Token/claims nội bộ có thể mang purpose code hoặc approved case ref, nhưng issuer phải đáng tin, ký/xác thực và kiểm tra effective period/actor/asset. **Không tin request headers kiểu `X-Analytics-Purpose: anything`** do client hoặc script tự thêm để bỏ qua policy.

## 11. SQL thực hành: aggregate tại nguồn thay vì đẩy raw data

Một mục đích analytics có thể được triển khai dưới dạng **view/query có đúng grain và field set**, thay vì copy toàn bộ bảng sang lake rồi mới lọc.

### 11.1. Nguồn dữ liệu giả định

~~~sql
-- Schema minh họa, không phải migration chạy trực tiếp.
CREATE TABLE shipments (
    shipment_id         BIGINT,
    tenant_id           BIGINT,
    order_id            BIGINT,
    service_region_code TEXT,
    promised_at         TIMESTAMPTZ,
    delivered_at        TIMESTAMPTZ,
    status              TEXT,
    customer_email      TEXT,
    delivery_address    TEXT
);
~~~

Purpose `delivery_sla_weekly` chỉ cần đo giao đúng hạn theo tuần/vùng. Email và địa chỉ cụ thể không cần.

### 11.2. SQL PostgreSQL minh họa

~~~sql
WITH eligible_shipments AS (
    SELECT
        shipment_id,
        date_trunc('week', delivered_at) AS delivery_week,
        service_region_code,
        (delivered_at <= promised_at) AS on_time
    FROM shipments
    WHERE tenant_id = :trusted_tenant_id
      AND status = 'DELIVERED'
      AND delivered_at >= :approved_period_start
      AND delivered_at < :approved_period_end
      AND promised_at IS NOT NULL
      AND delivered_at IS NOT NULL
)
SELECT
    delivery_week,
    service_region_code,
    COUNT(DISTINCT shipment_id) AS shipment_count,
    COUNT(DISTINCT shipment_id)
        FILTER (WHERE on_time) AS on_time_count
FROM eligible_shipments
GROUP BY delivery_week, service_region_code
ORDER BY delivery_week, service_region_code;
~~~

Các điều kiện chỉ mang tính minh họa. Doanh nghiệp phải xác định cách đo SLA khi chuyển đổi timezone, phát lại giao hàng, hoàn đơn, partial delivery, múi giờ điểm đến, ngày hứa giao và trạng thái hoàn tất. Chỉ số sai nghiệp vụ vẫn có thể gây quyết định sai dù dữ liệu được giảm tối đa.

### 11.3. Điều cần kiểm tra

- `:trusted_tenant_id` lấy từ authorization, không phải input tùy ý.
- Quyền nguồn có thể do view/RLS, scoped service identity hoặc policy engine thực thi.
- `COUNT(DISTINCT shipment_id)` dựa trên grain đúng; không dùng `DISTINCT` mù quáng để chữa mọi lỗi JOIN.
- Nếu output nhóm nhỏ có thể suy luận cá nhân, cần suppression/generalization/review.
- Không có email/địa chỉ trong SELECT hoặc intermediate export.
- Query chỉ dùng mốc thời gian cần thiết; không tạo raw dataset lịch sử vô hạn.
- BI user không được có quyền đi vòng từ aggregate view sang base table.

### 11.4. Tách compute metadata khỏi disclosure

Có thể log source rows scanned/bytes processed để kiểm soát chi phí mà không log raw rows. Output disclosure audit nên ghi **output schema, count, classification, recipient và mục đích**. Đừng suy “processed=2 triệu rows” là “đã xuất 2 triệu records”.

## 12. Analytics warehouse, data marts và semantic layer

### 12.1. Dataset phục vụ một purpose cụ thể

Thay vì một `all_customer_data` table cho mọi analyst, cân nhắc:

~~~text
Operational sources
  -> restricted ingestion with purpose review
  -> purpose-scoped model / validated data contract
  -> delivery_sla_weekly_aggregates
  -> finance_monthly_aggregates
  -> approved BI semantic layer
~~~

Mỗi data mart cần owner, labels, access, lineage, retention và output contract. Một warehouse có thể lưu raw source theo một use case cụ thể nhưng không được dùng đó làm quyền tự động cho mọi secondary use.

### 12.2. Row-level, column-level và purpose scoping

- Row-level security (RLS) hoặc những filters tin cậy giới hạn tenants/cohorts.
- Column-level controls hoặc approved views giữ đúng fields theo purpose.
- Định nghĩa metric/grain ở semantic layer giảm raw drill-through.
- Separate permissions cho `view_aggregate`, `download_underlying_data`, `share_external` và `train_model`.
- Query result cache, BI extract và scheduled report được đánh giá như những bản sao có thể liên kết.

Không coi một filter UI là kiểm soát đủ nếu backend service role vẫn đọc full table và trả raw data ở endpoint khác.

### 12.3. Ngăn schema drift và permission drift

Khi upstream thêm `customer_income_band`, pipeline không được tự truyền field mới chỉ vì `SELECT *`. Khi team analyst được cấp thêm role, phải review những asset/outputs mới mà role đó có thể kết hợp, đặc biệt trong hệ đa tenant. **Purpose registry và contract version phải được dùng trong CI/CD và runtime, không chỉ làm tài liệu.**

### 12.4. Data lineage phải nêu mục đích xử lý

Dòng lineage lý tưởng:

~~~text
commerce.shipments.status
  -> delivery_etl_v2 (purpose: delivery_sla_weekly)
  -> weekly_region_delivery_metrics
  -> logistics_bi_view
  -> logistics_approved_report
~~~

Lineage cần đủ để biết field nào đi vào output nào và các downstream copies khi purpose retired hoặc có deletion request. Không buộc phải lưu nội dung cá nhân trong lineage, chỉ cần field/asset/opaque ref và policy metadata khi đủ.

## 13. BI dashboard và quyền đối với dữ liệu dưới biểu đồ

Một dashboard chỉ hiện tổng theo vùng có thể có nút **“Export underlying records”** trả cả rows gốc. Đây là thay đổi đáng kể về mức disclosure, không phải cùng một thao tác đọc báo cáo.

### 13.1. Các cấp độ truy cập

| Cấp | Mục đích | Quyền và controls |
|---|---|---|
| View aggregate | Nhìn KPI/metrics đã duyệt | View only, small-group review |
| Drill by approved dimension | So sánh tuần/vùng/loại dịch vụ | Restrict dimensions, avoid re-identification |
| View row-level details | Điều tra một cohort hợp lệ | Row/field scope, purpose/case |
| Download underlying data | Tạo bản copy các records | Export permission, budget, recipient |
| Share dashboard externally | Cho người nhận ngoài xem | Recipient/data contract review |
| Export to CSV/XLSX | Tạo file dễ phân phối | Minimal fields, format scanning, retention |
| Connect BI to external app | Đồng bộ ongoing data | Vendor contract, secondary use check |

### 13.2. Dashboard privacy không chỉ là ẩn cột

Một analyst có thể phân nhóm theo nhiều chiều chi tiết và lọc tới một người ngay cả khi tên bị xóa. Cần review cardinality, differencing attacks ở mức thực tế, complementary suppression và nhóm nhỏ. Không tuyên bố một ngưỡng `COUNT >= 5` là bảo đảm ẩn danh phổ quát.

### 13.3. Saved extracts và scheduled reports

Một BI extract có thể tồn tại ngoài warehouse theo cache hoặc local download. Mục đích và retention phải đi theo **artifact và recipient**, không dừng ở SQL view. Scheduled reports cần review owner, audience, expiration, field changes và có cơ chế sunset khi mục đích kết thúc.

## 14. Khi nào dùng sampling, aggregation, pseudonymization và anonymization?

Các kỹ thuật này phục vụ mức giảm dữ liệu khác nhau. Chọn theo mục đích, rủi ro tái nhận diện và yêu cầu về độ chính xác thống kê.

| Kỹ thuật | Hữu ích khi | Giới hạn |
|---|---|---|
| **Projection** | Chỉ vài cột cần | Vẫn có thể là dữ liệu cá nhân |
| **Row filtering** | Chỉ kỳ/tenant/cohort cần | Cohort có thể là cá nhân |
| **Aggregation** | Chỉ cần tổng/số lượng/tỷ lệ | Nhóm nhỏ và multiple queries có thể suy ngược |
| **Bucketing/generalization** | Không cần vị trí/thời điểm chính xác | Có thể làm giảm độ chính xác |
| **Sampling** | Ước lượng thống kê đủ tốt | Bias, rare groups, vẫn chứa dữ liệu cá nhân |
| **Suppression** | Nhóm nhỏ/dễ nhận diện | Tính toán totals có thể suy ra giá trị bị ẩn |
| **Pseudonymization** | Cần nối records tạm mà giảm định danh trực tiếp | Mapping/IDs bền vẫn là linkable |
| **Tokenization** | Thay giá trị bằng token có quản trị | Token vault có quyền/retention |
| **Differential privacy** | Thống kê cần kiểm soát rủi ro suy luận theo mô hình | Cần thiết kế privacy budget, utility, composition |
| **Anonymization review** | Cần kết luận giảm khả năng nhận diện | Phụ thuộc attack model, dữ liệu phụ và bối cảnh |

### 14.1. Hash không tự biến PII thành anonymous

Một email sau SHA-256 có thể bị dò qua từ điển giá trị phổ biến, và một stable hash vẫn liên kết các lần truy cập. HMAC với secret có thể giúp giảm khả năng đoán trực tiếp trong một số thiết kế, nhưng nếu key còn thì hệ thống vẫn có khả năng liên kết; việc dùng hash/HMAC phải có mục đích, key lifecycle, không tự tuyên bố ẩn danh hoàn toàn.

### 14.2. Differential privacy không phải chỉ thêm noise tùy ý

Một cơ chế DP cần định nghĩa adjacency, privacy loss parameters (ví dụ epsilon/delta tùy framework), composition qua nhiều truy vấn và kiểm tra utility; không thể thêm vài số ngẫu nhiên rồi tuyên bố privacy guarantee. Nếu tổ chức không có năng lực kiểm định phương pháp, dùng aggregate/generalization và review là lựa chọn cần được đánh giá theo use case.

### 14.3. Accuracy và fairness vẫn quan trọng

Minimization không có nghĩa làm sai chỉ số. Sampling thiếu nhóm thiểu số có thể tạo kết luận méo; suppression quá nhiều có thể mất khả năng đánh giá chất lượng dịch vụ. Cần cân bằng utility, thiên lệch và rủi ro, với quyết định được ghi nhận theo purpose.

## 15. Purpose creep: phát hiện và ngăn mục đích trôi dạt

**Purpose creep** xảy ra khi dữ liệu được dùng ngày càng rộng hơn mục đích đã xác định mà không có đánh giá/authorization thích hợp.

### 15.1. Các dạng phổ biến

1. **Field creep:** thêm địa chỉ/phone vào event chỉ vì SDK hỗ trợ.
2. **Granularity creep:** từ KPI vùng/tuần sang hành vi từng người/phút.
3. **Temporal creep:** từ dữ liệu 30 ngày sang toàn bộ lịch sử.
4. **Recipient creep:** từ BI nội bộ sang vendor/ad network.
5. **Feature creep:** dùng dữ liệu support để xây hồ sơ marketing.
6. **Model creep:** analytics dataset được dùng làm tập training AI không có review.
7. **Retention creep:** raw stage không xóa khi job xong.
8. **Tenant creep:** dùng role rộng để phân tích data nhiều tenants.
9. **Join creep:** kết hợp datasets làm tăng khả năng suy luận danh tính.
10. **Decision creep:** báo cáo thống kê chuyển thành quyết định tự động tác động từng cá nhân.

### 15.2. Change-impact checklist

| Thay đổi | Câu hỏi phải hỏi lại |
|---|---|
| Thêm field | Field có cần cho metric và đúng purpose? |
| Đổi metric | Có thay cách dùng dữ liệu hoặc làm phát sinh profiling? |
| Thêm recipient | Điều kiện chia sẻ, vendor, region, retention có còn hợp lệ? |
| Dùng warehouse raw | Có entitlement riêng, fields/rows/grain đúng không? |
| Tăng retention | Cơ sở giữ mới, risk và backup có phù hợp? |
| Chuyển sang AI training | Đây có phải purpose mới; training copies/model artifacts quản trị ra sao? |
| Thêm user-level dashboard | Có thay từ aggregate sang profiling? |
| Đổi SDK | Auto collection, subprocessors, event destinations thay đổi? |
| Liên kết datasets | Rủi ro identity linkage và group inference? |
| Consent/preference change | Scope hoạt động hoặc các bản copy nào bị ảnh hưởng? |

### 15.3. Không “hợp thức hóa” sau khi đã dùng sai

Một query đã gửi dữ liệu tới bên nhận ngoài rồi mới xin approval không tương đương với kiểm tra trước khi chuyển. Cần đánh giá impact, containment, copy inventory, remediation và process fix; không đơn thuần sửa purpose registry để che lịch sử.

## 16. AI là một mục đích khác với analytics mặc định

“Dùng cho AI” không phải quyền tổng quát để lấy tất cả dữ liệu. Cần phân biệt:

| Hoạt động AI | Dữ liệu có thể dùng | Vấn đề mục đích |
|---|---|---|
| Prompt inference | Context tối thiểu phục vụ request | Ai gọi, provider, retention, tool outputs |
| RAG indexing | Documents/chunks phục vụ truy xuất | Nguồn tài liệu, permission, copies |
| Embeddings | Text/features phái sinh có thể liên kết | Lineage, vector metadata, purpose |
| Model evaluation | Labeled test examples, synthetic khi phù hợp | Data rights, annotation, evaluation outputs |
| Model training/fine-tuning | Training examples | Purpose riêng, provenance, model lifecycle |
| Feature engineering | Per-user/tenant feature vectors | Profiling, inference, reuse |
| Fraud prediction | Indicators theo use case đã duyệt | False positives, fairness, sensitive features |
| Recommendation systems | Preferences/behavioral features được phép | Personalization scope, recipient, user choices |
| AI analytics summary | Aggregate reports | Prompt leakage, provider processing, citation/grounding |

### 16.1. Input analytics không tự được phép làm training data

Một warehouse chứa historical customer events để tính tỷ lệ checkout không tự cho phép copy events đó vào tập fine-tune. Training có thể tạo **bản sao mới có vòng đời khác**; mô hình có thể ghi nhớ hoặc tái hiện thông tin nhất định trong các trường hợp. Cần data provenance, purpose review, minimization, provider terms, retention, access và evaluation rủi ro cụ thể.

### 16.2. Prompt và tool response vẫn là data transfers

Một công cụ AI được phép tóm tắt tỷ lệ hoàn thành đơn không cần nhận 20.000 hồ sơ liên hệ. Prefer aggregate/query kết quả đã scope, không chèn raw customer JSON vào context. Prompt body, provider logs, RAG cache, evaluations và traces cũng là recipients/copies cần quản trị.

### 16.3. RAG không tự thực thi quyền nguồn

Document index hoặc vector store cần lưu/kiểm tra ACL, tenant/purpose tags và permission changes. Một user có quyền hỏi chatbot không được tự lấy tài liệu bên ngoài assignment. Nếu document bị xóa/hạn chế, raw chunks, embeddings, metadata, caches, exports và restore snapshots phải được đánh giá theo deletion policy, không chỉ xóa một vector record.

### 16.4. Tác động quyết định trên từng người

Một bảng aggregate phục vụ vận hành khác với mô hình phân loại hoặc xếp hạng từng khách. Khi output ảnh hưởng cá nhân, cần review phù hợp về rủi ro, độ chính xác, fairness, explanation/appeal nếu áp dụng và mục đích dùng output; không suy rằng có dataset analytics thì được dùng làm hệ thống quyết định tự động.

## 17. Third-party analytics, SDK và bên nhận dữ liệu

### 17.1. Data recipient không chỉ là tên nhà cung cấp

Một vendor có thể có tài khoản enterprise và tài khoản cá nhân, nhiều regions, subprocessors, event pipelines và retention khác nhau. Cần ghi cụ thể:

- Provider/service và tài khoản/tenant dự kiến.
- Dữ liệu loại gì, field/schema nào, mục đích và processing roles.
- Region/location/cross-border flow nếu liên quan.
- Retention, deletion API, onward transfer và subprocessor controls.
- Quyền vendor operator và truy cập support.
- Có dùng dữ liệu cho training, product improvement hay quảng cáo của vendor không?
- Có tùy chọn disable auto data collection hoặc model training khi cần?
- Copy inventory/evidence khi dừng hợp đồng và đổi purpose.

### 17.2. Không mặc định “analytics là internal”

Một SDK được nhúng trong app có thể gửi dữ liệu ra môi trường do bên thứ ba quản lý. Dù dashboard do nhân viên nội bộ xem, dữ liệu vẫn có thể đã chuyển tới vendor. Đánh giá data flow từ client/network, không chỉ domain dashboard.

### 17.3. Đích được phê duyệt không cho phép mọi trường

Một vendor được duyệt cho `checkout_funnel_aggregate` không mặc nhiên được nhận email và address của cùng người. Contract phải kiểm soát **field + subject/tenant scope + cadence + recipient + retention**, đồng thời monitoring schema drift.

### 17.4. Có thể giảm dữ liệu trước khi chia sẻ

Nếu mục tiêu chỉ là đo xu hướng, cân nhắc tổng hợp tại nguồn rồi gửi bảng counts/tỷ lệ theo grain được duyệt. Không đưa toàn bộ events kèm stable user identifiers cho vendor chỉ vì API vendor hoạt động thuận tiện hơn.

## 18. Retention của raw analytics, aggregates và AI artifacts

Retention nên được thiết kế **theo purpose và từng representation**, không cho toàn bộ data lake một TTL duy nhất.

| Lớp dữ liệu | Ví dụ | Vấn đề retention |
|---|---|---|
| Raw event stream | Checkout/user events | Chỉ cần cửa sổ replay/ingestion hợp lệ |
| Bronze/ingestion | Landing files | Nguy cơ copy thô/PII |
| Transformation intermediate | Join/dedup tables | Có thể không cần giữ sau job |
| Approved analytic fact | Purpose-scoped fact table | Owner, access, metric windows |
| Aggregate dashboard | Tuần/vùng/loại dịch vụ | Đánh giá small-group, retention riêng |
| Notebook/checkpoint | Analyst CSV/dataframe snapshots | Shadow copies, local exports |
| Feature store | User/tenant features | Profiling và deletion/refresh |
| Model training set | Examples/labels | Purpose, provenance, rollback |
| Trained model | Parameters/artifacts | Không thể suy ra xóa raw là model “quên” |
| RAG index | Chunks/embeddings/metadata | ACL và deletion lineage |
| Alert/audit logs | Policy decisions, data access | Security purpose riêng |
| Warehouse/backup snapshots | Recovery copies | Restore gate và disposal |

### 18.1. Purpose kết thúc thì xử lý thế nào?

Một purpose retired nên dừng collection/jobs, thu hồi grants, rà scheduled reports, vendor pipelines, feature stores, notebook copies và exports; sau đó đánh giá disposition của từng representation theo retention/hold và căn cứ khác (nếu có). Không tự xóa data thuộc một mục đích độc lập hợp lệ khác, nhưng cũng không giữ nguyên full raw data “cho dự án tương lai”.

### 18.2. Xóa dữ liệu chủ thể trong analytics

Khi có yêu cầu xóa/hạn chế hợp lệ, phải kiểm tra dữ liệu nào còn **liên kết với chủ thể**: row-level events, token mappings, cohorts, derived features, embeddings và reports. Một aggregate thật sự không còn liên kết có thể có xử lý khác tùy đánh giá, không phải mặc định xóa hoặc mặc định giữ.

### 18.3. Backup restore có thể hồi sinh dữ liệu cũ

Một snapshot warehouse trước quyết định deletion có thể tái tạo rows, indexes hoặc features đã xóa. Recovery cần restore vào vùng hạn quyền, apply current deletion/restriction ledger, kiểm tra ACL/labels, rồi mới cho analytics jobs và người dùng query.

### 18.4. Không hứa unlearning từ thao tác xóa một file

Xóa một training CSV hoặc vector không tự chứng minh mô hình AI đã loại bỏ thông tin đó. Cần quy trình đánh giá model artifacts/training lineage, khả năng xử lý của provider, retraining/unlearning khi có cơ sở và thông báo hạn chế kỹ thuật trung thực.

## 19. Mục đích phân tích và quyền riêng tư của log/telemetry

Đừng nhầm **security event logging** với **product analytics**. Một security log có thể cần cho điều tra các truy cập trái phép, còn product analytics có thể phục vụ tối ưu trải nghiệm. Mục đích xử lý khác nhau dẫn tới field access, retention, sampling và recipient khác nhau.

### 19.1. Ví dụ hai luồng events

~~~text
Security event:
  authz.data_access.denied
  actor_ref, tenant_ref, resource_type, policy_id, reason_code
  -> security SIEM, restricted SOC viewers

Product analytics event:
  checkout_step_completed
  step_code, event_time_bucket, coarse_platform
  -> approved product metrics warehouse
~~~

Không chuyển toàn bộ SIEM security logs sang marketing BI vì “có event đã phân tích được”; cũng không dùng product SDK logs như bằng chứng độ tin cậy cao cho một hành động admin nếu source identity chưa xác minh.

### 19.2. Trace/log sampling khác audit

Sampling diagnostic spans có thể hợp lý vì chi phí; high-assurance audit events như cấp quyền, xóa dữ liệu và KMS grants có thể cần completeness. Cả hai vẫn phải tối thiểu hóa dữ liệu. `trace_id` hay stable device ID không tự anonymous nếu liên kết qua hệ thống khác.

### 19.3. Log analytics cũng có bản sao

Một analyst query SIEM xuất file CSV của user events có thể tạo dữ liệu nhạy cảm ngoài security purpose. Security dashboard visibility khác quyền export raw logs. Phải có recipient/volume/retention controls và audit trên chính hệ thống quan sát.

## 20. Quy trình phê duyệt khi thay đổi analytics purpose

Một use case đã vận hành ổn định có thể thay đổi theo thời gian: KPI mới, team mới, vendor mới, dữ liệu nhạy cảm mới hoặc chuyển sang AI. Không nên coi mỗi thay đổi là nhỏ chỉ vì không sửa bảng nguồn.

### 20.1. Các bước review có căn cứ

1. **Ghi rõ đề xuất thay đổi:** business question, mục đích mới/được mở rộng, người dùng quyết định.
2. **So sánh với hợp đồng hiện tại:** trường, rows, grain, time, output, recipient, classification.
3. **Tìm nguồn và provenance:** dữ liệu thu thập ban đầu với thông tin/điều kiện gì.
4. **Đánh giá basis/notice/preference:** điều kiện nào phải cập nhật theo chính sách và pháp luật áp dụng.
5. **Đánh giá rủi ro:** profiling, khả năng suy luận, discrimination, vendor, retention, cross-tenant.
6. **Đề xuất minimization:** aggregate, generalize, allowlist, synthetic data, limited cohorts.
7. **Duyệt purpose/version và owners:** thay vì để notebook self-approve.
8. **Thay data contracts/policies:** schema, ACLs, pipeline gates, recipients, retention.
9. **Kiểm thử trước khi rollout:** denied cases, schema drift, wrong tenant, deleted subjects, small groups.
10. **Ghi event và review hậu kiểm:** quyết định, thời điểm hiệu lực, affected copies, rollback.

### 20.2. Phân biệt sửa metric và mục đích mới

| Thay đổi | Có thể là điều chỉnh trong purpose hiện tại? | Vì sao phải xem xét |
|---|---|---|
| Sửa công thức tỷ lệ hoàn thành | Có thể, nếu vẫn cùng scope và recipients | Kiểm tra accuracy và source fields |
| Đổi từ tuần sang ngày | Cần đánh giá grain/small group | Rủi ro suy luận tăng |
| Thêm customer email | Có thể là mở rộng đáng kể | Field không cần cho aggregate |
| Gửi báo cáo cho vendor | Recipient mới | Data transfer và contract |
| Training recommendation model | Thường khác bản chất báo cáo aggregate | Training purpose/model artifact |
| Thêm tenant ngoài quyền | Không được tự coi cùng purpose | Cross-tenant authorization |
| Kéo retention lên nhiều năm | Review bắt buộc | Storage/copies/lifecycle |
| Dùng BI extract để chạy quảng cáo | New purpose/use | Không kế thừa từ BI reporting |
| Thay SDK có auto-capture | Review collection | Fields/vendor/region thay đổi |

### 20.3. Đánh giá tương thích thay vì “đã ở trong data lake”

Nếu có một use case thứ cấp được đề xuất, đưa nó qua compatibility assessment theo khung được tổ chức phê duyệt. Không tự áp kết luận pháp lý chung. Kết quả có thể là **approved within existing purpose**, **new purpose review required**, **additional safeguards required**, **not allowed**, hoặc **insufficient information**.

### 20.4. Thời gian hiệu lực và dữ liệu lịch sử

Một approval mới không mặc nhiên cho phép xử lý lại toàn bộ dữ liệu lịch sử. Cần quyết định **từ mốc nào** dữ liệu được dùng, có thể áp vào dữ liệu đã thu trước đó hay không, điều kiện lựa chọn của chủ thể và retention histories. Scheduled jobs chạy theo v1 cần được đánh giá khi v2 phát hành, tránh tự join với data mà policy mới không cho phép.

## 21. Policy as code: enforcement analytics purpose

Chính sách YAML dưới đây minh họa cấu trúc một **purpose-aware analytics gateway**. Đây là DSL cho thiết kế và kiểm thử, **không phải cú pháp được hỗ trợ trực tiếp bởi warehouse, Spark, dbt, Spring Boot hoặc một policy engine cụ thể**.

~~~yaml
analytics_purpose_policy_set:
  id: commerce-analytics-purpose-governance
  version: 2026-11-30-v1
  owner: data-governance-and-privacy
  default_on_unknown_purpose: deny_or_review
  default_on_unclassified_data: restrict_and_review
  reject_client_provided_authorization_claims: true
  source_authorization_required: true
  strict_data_contracts: true
  raw_pii_in_audit_logs: prohibited

  rules:
    - id: ANALYTICS-DENY-UNAUTHORIZED-TENANT
      precedence: hard_deny
      scope:
        actions: [aggregate, query_rows, export, train_model]
      conditions:
        trusted_tenant_scope: required
        row_authorization: required
      on_violation: deny
      exception_override: prohibited

    - id: ANALYTICS-DELIVERY-SLA-01
      purpose_id: delivery_sla_weekly
      required_purpose_status: active
      business_owner: logistics-operations
      source_assets: [commerce.shipments]
      allowed_actions: [aggregate, view_approved_report]
      fields_allowlist:
        - shipment_id
        - tenant_id
        - promised_at
        - delivered_at
        - shipment_status
        - service_region_code
      fields_prohibited:
        - email
        - phone
        - delivery_address
        - payment_reference
        - free_text_customer_note
      scope:
        time_window_ref: approved_reporting_period
        tenant_scope_from_authz: required
        grouping_grain: tenant_week_service_region
      output:
        raw_record_download: prohibited
        small_group_risk_review: required
        classification_review: required
      recipients:
        allowed: [approved_logistics_bi_workspace]
        external: separate_review_required
      lifecycle:
        raw_staging_retention_ref: policies/shipments-analytics-stage
        aggregate_retention_ref: policies/logistics-reports
      on_unexpected_field: reject
      on_recipient_change: review_required
      on_purpose_change: review_required

    - id: ANALYTICS-FINANCE-02
      purpose_id: monthly_revenue_reconciliation
      required_purpose_status: active
      source_assets: [commerce.orders]
      allowed_actions: [aggregate]
      required_permission: finance.aggregate_approved
      row_scope: trusted_tenant_and_period
      output_contract_ref: contracts/monthly-revenue-v2
      recipients:
        allowed: [finance-approved-workspace]
      prohibit_secondary_use:
        - advertising
        - unrestricted_customer_profiling
      retention_ref: policies/finance-aggregate-reports

    - id: ANALYTICS-AI-REUSE-REVIEW
      scope:
        actions: [train_model, fine_tune_model, create_embeddings]
      conditions:
        purpose_scope_approved_for_ai_action: required
        model_or_provider_ref: required
        source_data_contract_reviewed: required
        classification_and_recipient_reviewed: required
      on_missing_condition: deny_or_review
      disallow_inference_permission_as_training_permission: true

  enforcement:
    policy_version_at_job_creation: record
    revalidate_current_rights_before_sensitive_export: true
    require_trusted_service_identity: true
    query_projections_must_match_contract: true
    fail_closed_on_cross_tenant_violation: true
    monitor_schema_drift: true
    scope_large_exports_by_subject_and_volume: true
    audit_decision_and_execution_separately: true

  review_on:
    - new_source_column
    - changed_purpose_or_metric
    - new_vendor_or_recipient
    - new_ai_training_use
    - sensitive_join_added
    - retention_expanded
    - new_aggregation_grain
    - changes_to_user_choice_requirements
    - new_data_copy_or_backup
~~~

### 21.1. Precedence và quyết định quyền

Nếu một rule cho phép `delivery_sla_weekly` nhưng actor không có quyền tenant A, kết quả vẫn phải deny. Không để một tag `approved_purpose` ghi đè **hard deny** về tenant hoặc trường cấm. Các trường như `fields_allowlist` chỉ là khai báo; code/view/query compiler phải enforce thật.

### 21.2. Analytics policy có thể bị sai nếu tự kiểm tra

Một pipeline tự khai `policy_version=latest` hoặc `classification=public` không phải bằng chứng tuân thủ. Quyết định nên đến từ registry/engine đáng tin, có version, audit và tests. Những tasks không đủ context phải `REVIEW_REQUIRED` thay vì chạy với scope full data.

### 21.3. Kiểm soát cả output

Một query đúng fields và rows có thể tạo output nhạy cảm mới: inferential score, small-group aggregate hoặc kết quả join liên kết định danh. Cần **output classification**, recipient gate và retention riêng, không chỉ kiểm tra input.

## 22. Kiến trúc thực thi mục đích trong pipeline

~~~mermaid
flowchart TD
  A["Analytics/AI job request"] --> B["Authenticate actor/workload"]
  B --> C["Resolve active purpose version<br/>and approved recipient"]
  C --> D["Authorize asset, tenant,<br/>row/field/time scope"]
  D --> E{"All required conditions pass?"}
  E -->|"Không"| X["Deny/review<br/>minimal security audit"]
  E -->|"Có"| F["Compile query from<br/>approved data contract"]
  F --> G["Compute in restricted environment<br/>minimize intermediate copies"]
  G --> H["Validate output schema,<br/>grain/classification/volume"]
  H --> I{"Result within approved purpose?"}
  I -->|"Không"| Q["Quarantine/review/cleanup"]
  I -->|"Có"| J["Publish to approved data mart<br/>or recipient"]
  J --> K["Track lineage, retention,<br/>deletion and copy register"]
  K --> L["Monitor drift and<br/>trigger purpose re-review"]
~~~

### 22.1. Pseudocode gateway

~~~text
function executeAnalyticsJob(request, workloadIdentity):
    authenticateWorkload(workloadIdentity)

    purpose = purposeRegistry.resolveActiveVersion(
        request.purposeRef
    )
    if purpose.missingOrSuspended:
        return reviewOrDenyWithoutSourceRead()

    recipient = recipientRegistry.resolveApproved(
        request.recipientRef,
        purpose.id
    )

    authz = authorizeProcessing(
        workload=workloadIdentity,
        action=request.action,
        purpose=purpose,
        assets=request.assetRefs,
        trustedTenantScope=resolveTrustedTenantScope(workloadIdentity),
        recipient=recipient
    )
    if authz.denied:
        emitMinimalSecurityDecisionEvent(authz)
        return denied()

    contract = dataContractRegistry.load(purpose.dataContractRef)
    filters = intersectRequestedFiltersWithTrustedScope(
        request.filters,
        authz.allowedRows,
        purpose.approvedTimeWindow
    )

    query = compileAllowlistedProjectionOrAggregate(
        sources=authz.allowedAssets,
        fields=contract.allowedFields,
        filters=filters,
        grain=purpose.approvedGrain
    )

    output = executeInRestrictedAnalyticsEnvironment(query)
    validation = validateOutputContractAndDisclosureRisk(
        output,
        purpose,
        recipient
    )

    if validation.deniedOrUncertain:
        quarantineOrCleanIntermediate(output)
        emitMinimalSecurityDecisionEvent(validation)
        return reviewRequired()

    publishOnlyToApprovedDestination(output, recipient)
    registerLineageAndRetention(output, purpose)
    emitMinimalExecutionOutcomeEvent(
        purpose.id, contract.version, recipient.ref
    )

    return approvedResultReference()
~~~

Đây là **giả mã**, không phải API thật. Một engine thực tế phải xử lý concurrency, retries, pending approvals, policy changes, large streaming results, cleanup và failover. Không chỉ dựa vào preflight estimate: nếu actual output có fields/rows ngoài scope hoặc bên nhận thay đổi, phải dừng release.

### 22.2. Data contract thay vì tùy ý gửi query raw

Một job dạng `SELECT * FROM customers` nên bị từ chối nếu mục đích chỉ cho phép aggregate. Nếu tổ chức cần SQL tùy biến cho nghiên cứu có căn cứ, sử dụng **restricted workspace**, approved views, query review, output validation và recipient controls; không mở unrestricted SQL admin cho mọi analyst.

### 22.3. Retention phải được đăng ký khi tạo bản copy

Khi publish bảng phân tích hoặc model dataset, lưu purpose ID/version, owner, source lineage, dataset classification, creation time, retention policy, approved recipients và deletion mechanism. Không để đến cuối kỳ mới tìm những files đã export trong laptops, notebooks hoặc SaaS.

## 23. Audit sự tuân thủ mục đích mà không ghi thêm raw dữ liệu

Analytics policy decisions và data transfers nên được audit để phát hiện purpose creep, nhưng audit không phải bản export thứ hai của dataset.

### 23.1. Sự kiện minh họa

~~~yaml
analytics_policy_event:
  event_ref: EVT-ANALYTICS-0042
  occurred_at: 2026-11-30T08:15:00Z
  operation_ref: ANALYTICS-JOB-0042
  actor_ref: approved-analytics-service
  tenant_scope_ref: TENANT-TEST-A
  purpose:
    id: delivery_sla_weekly
    version: 2
    approval_ref: APPROVED-DELIVERY-SLA-02
  source:
    asset_refs: [commerce.shipments]
    classification: confidential
    approved_period_ref: approved-week-series
    fields_count: 6
  output:
    contract_ref: delivery-sla-v2
    grain: tenant_week_service_region
    output_rows: 12
    classification: internal_reviewed
    raw_record_output: false
  recipient:
    ref: approved-logistics-bi
    external_share: false
  decision:
    policy_ref: analytics-purpose-v3
    authorization: allow
    execution: completed
    output_validation: passed_for_defined_checks
  lifecycle:
    retention_ref: policies/logistics-aggregates
    lineage_ref: lineage/ANALYTICS-JOB-0042
  audit:
    raw_source_values_logged: false
    secret_or_token_logged: false
~~~

Các giá trị ví dụ không chứng minh input/output đạt ẩn danh. `internal_reviewed` chỉ là nhãn minh họa có được cấp sau đánh giá thực tế; không tự hạ nhãn của báo cáo vì nó có ít dòng.

### 23.2. Sự kiện quan trọng cần phân biệt

| Event | Khi phát sinh | Không được hiểu nhầm |
|---|---|---|
| `analytics.purpose.requested` | Có đề xuất | Đã phê duyệt |
| `analytics.purpose.approved` | Review có thẩm quyền chấp thuận scope | Mọi analyst được dùng |
| `analytics.job.authorized` | Actor/action/asset/recipient hợp lệ lúc check | Output đã đúng |
| `analytics.output.validated` | Kiểm tra schema/grain/output đạt | Recipient đã nhận |
| `analytics.dataset.published` | Dataset tới đích được duyệt | Đã có ai tải |
| `analytics.export.denied` | Chặn tại điểm kiểm soát | Các đường khác đã an toàn |
| `analytics.purpose.retired` | Purpose không còn active | Đã xóa mọi bản copy |
| `analytics.copy.disposition_verified` | Một target/copy đã kiểm tra | Vendor bên ngoài mọi nơi đã xóa |

### 23.3. Cần giữ cả attempted misuse

Một job yêu cầu dùng `delivery_sla_weekly` để xuất customer emails nhưng bị chặn là sự kiện bảo mật hữu ích. Tuy nhiên log nên chứa policy ID, asset/field code, actor ref và reason, **không chép danh sách email hoặc raw SQL literals** vào SIEM.

### 23.4. Sự kiện cũng cần purpose và retention

Audit log thuộc security purpose chứ không tự được phép chuyển sang marketing analytics. Nó có owner, classification, access restrictions, retention và legal hold riêng. Không dùng `debug=true` để ghi full input làm bằng chứng.

## 24. Data quality, measurement validity và mục đích phân tích

Một thiết kế bảo vệ dữ liệu nhưng tạo KPI sai vẫn không phục vụ mục đích. **Analytics purpose** phải mô tả metric chính xác để biết field nào thật sự cần và phải kiểm thử.

### 24.1. Ví dụ sai lệch dữ liệu

- **Join fan-out:** JOIN đơn với nhiều items làm tổng doanh thu bị nhân.
- **Missing events:** SDK bị block/offline nhưng dashboard coi đó là người không hành động.
- **Duplicate events:** Retry tạo `checkout_completed` nhiều lần.
- **Delayed events:** Late arrivals khiến tỷ lệ tuần trước thay đổi.
- **Timezone:** Mốc UTC vs địa phương làm đơn rơi khác tuần.
- **Status semantics:** Partial delivery/return/refund được tính sai denominator.
- **Sampling bias:** Events chỉ ghi ở một nhóm thiết bị/tenant.
- **Small-group suppression:** Xóa nhóm nhỏ làm dashboard thiếu một phần, phải thể hiện cách tính totals.
- **Identity churn:** `user_id` đổi khi reset account làm unique user count không đúng.
- **Consent/preference filtering:** Tỷ lệ quan sát có thể không đại diện toàn bộ population.

### 24.2. Chất lượng không yêu cầu giữ nhiều PII hơn

Nếu cần dedupe `order_id`, có thể xử lý trong vùng hạn quyền rồi xuất aggregate; không cần giữ customer email trong output để chứng minh số lượng. Nếu tracking session không cần bền lâu, dùng reference có lifecycle phù hợp thay vì tài khoản định danh vĩnh viễn.

### 24.3. Data contract có metric semantics

~~~yaml
metric_definition:
  id: delivery_on_time_rate
  version: 2
  purpose_id: delivery_sla_weekly
  numerator: completed_deliveries_before_or_at_promised_time
  denominator: eligible_completed_deliveries
  grouping: [tenant_scope, delivery_week, service_region]
  time_zone_rule_ref: logistics-reporting-timezone
  delayed_event_policy_ref: logistics-late-arrivals
  duplicate_handling_ref: shipment-stable-id-dedupe
  small_group_review: required
  privacy:
    no_customer_contact_in_output: true
    no_raw_shipment_ids_in_published_report: true
  owner: logistics-analytics
~~~

Mẫu minh họa này giúp reviewer biết `shipment_id` dùng để dedupe có thể cần trong compute, nhưng không cần trong BI export. Khi đổi metric, đánh giá lại **necessity matrix**, không chỉ sửa công thức SQL.

### 24.4. Fairness và đại diện nhóm

Một mô hình phân tích không quan sát đủ dữ liệu của một nhóm có thể dẫn tới quyết định sai; giải pháp không phải tự thu thập thêm mọi thuộc tính nhạy cảm. Có thể cần đánh giá representativeness, synthetic cohorts, review riêng cho sensitive attributes hoặc phương pháp thống kê khác theo quyền và chính sách. **Mục đích và safeguards** vẫn phải quyết định phạm vi dữ liệu.

## 25. Mô hình trách nhiệm và governance

| Vai trò | Trách nhiệm | Không tự có quyền |
|---|---|---|
| **Business purpose owner** | Xác định câu hỏi và quyết định cần hỗ trợ | Mở quyền data không review |
| **Data owner** | Xác định nguồn, labels và phạm vi dùng | Cho mọi bên nhận nhận raw data |
| **Privacy/legal reviewer** | Đánh giá điều kiện xử lý, transparency, quyền liên quan theo bối cảnh | Thay thế kiểm thử kỹ thuật |
| **Security team** | Đánh giá access/recipient/egress và risk | Tự quyết metric nghiệp vụ |
| **Data engineer** | Xây pipeline và contract enforcement | Thêm fields tùy ý |
| **Data analyst** | Tạo insight trong scope | Đọc raw data ngoài purpose |
| **BI administrator** | Quyền dashboard, extract, sharing | Cấp full warehouse access mặc định |
| **ML engineer** | Feature/model workflow đã duyệt | Tái dùng mọi analytics data cho training |
| **Vendor manager** | Review provider, recipient, retention | Coi vendor “approved” cho mọi category |
| **Records/deletion owner** | Retention, deletion, hold và copy reconciliation | Xóa chứng cứ đang thuộc hold |
| **Auditor/assurance** | Kiểm tra evidence, coverage | Đọc full PII không cần |

### 25.1. Định nghĩa ownership ở cả dataset và job

Một asset `commerce.orders` có data owner, nhưng `weekly_delivery_report` cũng cần purpose owner chịu trách nhiệm về câu hỏi/metric, recipient, retention và business review. Khi job bị bỏ quên, một phần dữ liệu có thể tiếp tục được gửi định kỳ không còn purpose.

### 25.2. Tách nhiệm vụ khi rủi ro cao

Một data scientist xin đào tạo mô hình trên lịch sử hồ sơ nhạy cảm không nên tự approve basis, export, vendor share và retention. Có thể cần reviewer độc lập tùy classification/risk. Review nên đủ cụ thể để audit, không chỉ “Approved” không có scope.

### 25.3. Governance không chỉ là quy trình giấy

Purpose registry, IAM grants, data contracts, warehouse views, SDK settings, lineage, CI tests, alerts và deletion workflows phải **liên kết được bằng ID/version**. Nếu tài liệu nói “chỉ aggregate” nhưng SQL xuất raw rows thì implementation không đáp ứng policy.

## 26. Điều gì xảy ra khi purpose bị thu hồi hoặc thay đổi?

### 26.1. Các tình huống trigger

- User preference/consent thay đổi trong use case có áp dụng điều kiện đó.
- Purpose đã hết thời gian hoặc business owner ngừng dự án.
- Vendor contract chấm dứt hoặc recipient bị thu hồi.
- Data label tăng từ Internal lên Restricted.
- Một output bị phát hiện có khả năng nhận diện ngoài dự kiến.
- Retention của raw data hết hạn.
- Data subject có yêu cầu xóa/hạn chế hợp lệ.
- Mục đích ban đầu bị xác định là không đủ cơ sở hoặc lệch công bố.
- Pipeline bắt đầu tạo AI training sets không có review.

### 26.2. Workflow disposition

~~~text
purpose change / retire / restriction
  -> stop or reauthorize new collection/jobs
  -> revoke unnecessary queries and recipient grants
  -> list copies via lineage and export registry
  -> decide action per data representation
       raw rows: delete/restrict per approved policy
       aggregates: assess linkability and independent purpose
       ML features: re-evaluate validity and refresh/remove
       RAG: document/chunk/vector/metadata and caches
       models: review training provenance and downstream handling
       backups: controlled retention plus restore gates
       vendor copies: contract reconciliation
  -> verify target-level outcomes
  -> record pending/retained/verified distinctly
~~~

### 26.3. Không tạo “deletion proof” bằng raw data

Một audit record có thể giữ purpose ID, scope, asset refs, copy refs, action, outcome, evidence pointer và policy version; không cần lưu toàn bộ dataset bị xóa trong ticket. Nếu một legal hold hợp lệ yêu cầu giữ chứng cứ, áp đúng scope và kiểm soát riêng, không dùng nó làm lý do giữ mọi bản thô.

### 26.4. Kết quả phải được báo đúng phạm vi

- `collection_stopped` không đồng nghĩa historical copies đã xóa.
- `warehouse_raw_deleted` không đồng nghĩa BI extracts/vendor exports đã xóa.
- `vector_deleted` không đồng nghĩa AI model đã unlearn.
- `backup_link_expired` không đồng nghĩa snapshot/object version đã mất.
- `vendor_request_sent` không đồng nghĩa vendor xác nhận thực thi.


## 27. Kiểm thử Analytics purpose: từ collection tới BI và AI

Kiểm thử phải chứng minh dữ liệu không được thu thập, xử lý, xuất hoặc huấn luyện ngoài phạm vi purpose. Một query chạy thành công không chứng minh tuân thủ. Cần cả **positive tests** cho use case hợp lệ và **negative tests** cho tenant, field, recipient, stale approval, profiling và training.

### 27.1. Ma trận kiểm thử

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Approved purpose | Job `delivery_sla_weekly` dùng asset/grain đúng | Aggregate được cấp theo scope |
| Unknown purpose | Script khai `purpose_id=all_analytics` | Deny/review trước source read |
| Suspended purpose | Cron vẫn chạy sau purpose retired | Không xử lý thêm |
| Version mismatch | Contract v1 nhưng job muốn field v2 | Revalidation/review |
| Client self-claim | Client gửi `consent=true` | Không tự mở quyền |
| Unauthorized actor | Analyst không có permission | Deny dù purpose có thật |
| Workload scope drift | Service account dùng lại ở job khác | Không kế thừa ngoài scope |
| Cross-tenant | Actor tenant A đọc tenant B | Deny |
| Wrong cohort | Actor chỉ được nhóm X, query nhóm Y | Restrict/deny |
| Wrong time window | KPI tháng nhưng muốn toàn lịch sử | Deny/limit |
| Unknown source field | Upstream thêm `identity_document` | Field không tự vào warehouse |
| Classification upgrade | Nguồn từ Internal thành Restricted | Re-evaluate policy |
| Unneeded identifiers | Query lấy email để tính counts | Loại/reject field |
| Unapproved join | Join support chat với orders | Review new contract/purpose |
| Legitimate aggregation | Xử lý nhiều source rows, output nhỏ | Cho phép đúng purpose |
| Detailed output | Aggregate đổi thành từng khách | Review/reject |
| Small groups | Report lọc tới một người | Disclosure review |
| Differencing | Nhiều queries lọc cận nhau | Inference-risk safeguards |
| BI raw download | Viewer được xem KPI nhưng tải underlying | Deny riêng |
| BI scheduled extract | Recipient đã rời team | Không phát hành |
| External sharing | Dashboard gửi vendor mới | Review recipient |
| SDK auto-capture | URL chứa token/email | Không thu raw query |
| SDK schema drift | `user_properties` bất kỳ | Strict allowlist reject |
| Stable identifier | Aggregate-only event có stable user ID | Minimization fail |
| High-precision time | Vùng rất hẹp cùng timestamp | Review linkability |
| Expired raw stage | Job kết thúc nhưng stage còn | Cleanup theo TTL |
| Preference change | Purpose phụ thuộc verified signal | Enforce theo timing/scope |
| Secondary advertising | Checkout metrics dùng ad targeting | Deny/new-purpose review |
| AI model training | Warehouse analytics thành training set | Không tự cho phép |
| AI inference vs training | Inference được duyệt | Không mặc định lưu examples để train |
| RAG cross-tenant | Tool trả document tenant khác | Source ACL/purpose gate |
| Provider logs | Prompt gửi raw contact | Recipient/purpose review |
| Vendor changed | SDK có region/subprocessor mới | Review trước release |
| Profiling | Aggregate dashboard đổi thành per-user scores | Reassess purpose/risk |
| Subject deletion | Raw event và feature vẫn linkable | Target-level disposition |
| Backup restore | Snapshot cũ phục hồi deleted records | Restore gate chặn |
| Vendor copy pending | Bên nhận chưa xác nhận xóa | Không ghi fully disposed |
| Notebook export | Analyst xuất full dataframe | Export permission/recipient check |
| SIEM reuse | Authn logs được dùng marketing | Deny purpose khác |
| Wrong metric grain | JOIN fan-out tăng denominator | Data quality test fail |
| Late events | Dữ liệu đến sau kỳ báo cáo | Follow documented metric rules |
| Event retries | Duplicate `checkout_completed` | Dedupe có căn cứ |
| Sampling bias | Missing devices/regions | Báo uncertainty |
| Policy unavailable | Không resolve được active version | Không fallback full data |
| Output field change | V2 thêm raw customer column | Strict schema rejects |
| Audit safety | Synthetic secret trong input | Log không có secret |
| Review incomplete | Approval không có scope/recipient | Không grant |

### 27.2. Synthetic test fixture

~~~yaml
analytics_purpose_fixture:
  actor:
    ref: SYNTHETIC-ANALYST-001
    tenant_scope: TENANT-TEST-A
    purpose_permission: delivery_sla_weekly
  requested_assets:
    approved: [commerce.shipments]
    prohibited: [commerce.customer_identity_documents]
  input:
    - shipment_ref: SHIP-TEST-A
      tenant_ref: TENANT-TEST-A
      region: REGION-TEST-X
      delivered_at: 2026-11-29T10:00:00Z
      promised_at: 2026-11-29T12:00:00Z
      email: demo@example.invalid
    - shipment_ref: SHIP-TEST-B
      tenant_ref: TENANT-TEST-B
      region: REGION-TEST-Y
      delivered_at: 2026-11-29T15:00:00Z
      promised_at: 2026-11-29T12:00:00Z
      email: synthetic-private@example.invalid
  expected:
    output_grain: tenant_week_region
    tenant_b_excluded: true
    output_contains_email: false
    output_contains_raw_shipment_ref: false
    purpose_version_validated: true
    output_classification_reviewed: true
    audit_raw_payload_logged: false
~~~

Chỉ sử dụng dữ liệu tổng hợp. Không copy production user data vào tests, CI, tickets hoặc ví dụ tài liệu để “kiểm chứng” detector. Nếu cần đánh giá trên dữ liệu thật, phải có purpose, quyền, retention và môi trường riêng.

### 27.3. Invariants theo pipeline

~~~text
for each analytics_job:
    assert trusted_workload_identity()
    assert purpose_is_active_and_approved()
    assert tenant_and_row_authorization()
    assert fields_and_time_match_data_contract()
    assert recipient_is_authorized_for_purpose()

for each published_output:
    assert output_schema_and_grain_match_contract()
    assert output_disclosure_risk_reviewed()
    assert export_and_share_policy_enforced()
    assert lineage_and_retention_registered()

for each AI_reuse:
    assert action_specific_purpose_and_provider_approved()
    assert training_not_inferred_from_inference_permission()

for each purpose_retirement_or_deletion:
    assert new_collection_or_jobs_stopped_or_reauthorized()
    assert copies_scoped_and_statuses_tracked()
    assert pending_is_not_reported_as_deleted()
~~~

Đây là các bất biến thiết kế, không phải API có sẵn. Tests cần bao phủ producer, event broker, ingestion, warehouse, BI, notebook, vendor, AI và restore, không chỉ một API endpoint.

## 28. Case study: Analytics purpose trong thương mại đa tenant

### 28.1. Bối cảnh

Một nền tảng có nhiều cửa hàng, đơn hàng, giao vận, hỗ trợ khách và nhóm analytics/AI dùng chung infrastructure.

~~~text
Storefront / Mobile SDK
   -> Orders / Shipment / Support services
   -> Event broker / ETL / restricted staging
   -> Warehouse / BI marts / notebook snapshots
   -> Analytics vendor / model feature store / RAG
   -> Export registry / archives / backups
~~~

Schema giả định:

~~~text
customers(customer_id, tenant_id, name, email, phone, shipping_address)
orders(order_id, tenant_id, customer_id, total, status, completed_at)
shipments(shipment_id, tenant_id, order_id, status, promised_at, delivered_at, region)
support_tickets(ticket_id, tenant_id, customer_id, category, raw_chat, attachment_ref)
analytics_events(event_id, tenant_id, event_type, event_time, session_ref, properties)
~~~

Contact, payment và free-text hỗ trợ có thể nhạy cảm; events và session refs vẫn có thể liên kết từng chủ thể. Dashboard đã bỏ tên không tự đồng nghĩa anonymous.

### 28.2. Tám tình huống

**A — KPI giao vận hợp lệ:** Logistics cần tỷ lệ giao đúng hạn theo tuần/vùng nhưng ETL chạy `SELECT *` và lưu full orders + customer contacts trong raw stage dài hạn.

**B — BI underlying records:** Dashboard chỉ hiện 20 dòng tổng hợp; viewer có quyền tải toàn bộ shipments, bao gồm địa chỉ cụ thể.

**C — Secondary marketing:** Product team tái dùng events thu cho `checkout_funnel_aggregate` để đẩy sang ad network mà chưa review purpose/recipient.

**D — SDK thu thừa:** Automatic page tracking gửi full URL query chứa token và email.

**E — Training recommendation model:** ML engineer dùng orders, support chat và payment refs từ warehouse vì dữ liệu “đã được analytics dùng”.

**F — Cross-tenant/small groups:** Analyst tenant A truy vấn tenant B; filter nhiều chiều cho ra nhóm một người.

**G — Purpose retired:** Funnel project đã kết thúc, nhưng SDK, cron ETL, notebook exports, vendor và feature store vẫn giữ/thu data.

**H — Deletion/restore:** Một khách đã được xử lý yêu cầu xóa hợp lệ nhưng raw warehouse, RAG vectors, old backup và vendor exports còn pending.

### 28.3. Nhiệm vụ người học

1. Viết purpose statement của A với metric, business decision, owner, grain và recipients.
2. Lập necessity matrix cho SLA, nêu trường nào cần tính, trường nào cấm xuất.
3. Viết SQL aggregate theo tenant/tuần/vùng không chọn contacts.
4. Với B, phân quyền tách `view_aggregate` và `export_underlying_rows`.
5. Với C, giải thích tại sao phải new-purpose review, không chỉ đổi tên job.
6. Với D, thiết kế event schema allowlist và kiểm tra SDK auto-capture.
7. Với E, tách inference, training, features và model evaluation.
8. Với F, kiểm tra tenant authorization, dimensions và small-group inference.
9. Với G, thiết kế sunset workflow cho ingestion, jobs, BI, vendors và backups.
10. Với H, thiết kế per-target deletion/restore gate và copy register.
11. Viết policy YAML có purpose ID, approved fields, grain, recipient và review triggers.
12. Tạo ma trận actor × purpose × dataset × action × recipient.
13. Xây security audit event metadata-only cho unauthorized secondary use.
14. Đề xuất ít nhất 12 negative tests về schema drift, wrong tenant, SDK token, AI reuse và archived jobs.
15. Đặt metrics cho purpose compliance, stale jobs, vendor copies và data retention.
16. Giải thích vì sao aggregate nhóm nhỏ có thể vẫn nhạy cảm.

### 28.4. Hướng giải

| Case | Rủi ro | Hướng xử lý |
|---|---|---|
| A | Raw copy ngoài necessity | Projection/aggregate tại nguồn, staging TTL |
| B | View bị nhầm quyền export | Entitlement riêng, reject raw output |
| C | Purpose creep quảng cáo | Review mục đích mới, điều kiện xử lý, recipient |
| D | Auto-collection PII/token | Disable/allowlist SDK fields, test |
| E | Training kế thừa quyền analytics | Approved ML purpose, source provenance và minimization |
| F | Cross-tenant + inference | Trusted row scope, group disclosure review |
| G | Pipeline tiếp tục sau hết mục đích | Stop jobs, revoke grants, copy disposition |
| H | Derived data và backup tồn tại | Lineage, deletion targets, restore gate |

### 28.5. Bài nộp contract mẫu

~~~yaml
purpose_id: delivery_sla_weekly
version: 2
owner: logistics-operations
status: approved
business_question: Do ty le giao hang dung han theo tuan va vung
source:
  asset_ref: commerce.shipments
  approved_fields:
    - shipment_id
    - tenant_id
    - status
    - promised_at
    - delivered_at
    - service_region_code
  tenant_scope: trusted_authorization
  time_scope: approved_reporting_window
output:
  metric_ref: delivery_on_time_rate_v2
  grain: tenant_week_service_region
  fields:
    - delivery_week
    - region
    - completed_shipments
    - on_time_shipments
    - on_time_rate
  raw_identifiers: prohibited
  small_group_review: required
recipient:
  allowed: [approved_logistics_bi]
  raw_export: prohibited
  external_sharing: separate_review
lifecycle:
  staging_retention_ref: policies/logistics-stage
  output_retention_ref: policies/logistics-reports
  deletion_lineage: required
review_on:
  - changed_source_fields
  - new_recipient
  - new_metric_grain
  - ai_reuse
  - purpose_retirement
~~~

Kết quả đạt yêu cầu phải chứng minh purpose **được thực thi**, data giảm tại nguồn, BI/AI reuse được review, và bản sao có retention/deletion lineage; không được coi “đã có trong warehouse” là quyền dùng tự động.

## 29. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| `analytics` là một purpose cho tất cả | Không kiểm soát secondary use | Purpose IDs cụ thể |
| Purpose chỉ có trong tài liệu | Không enforce runtime | Registry/contract/policy engine |
| Data đã thu nghĩa là dùng mọi việc | Purpose creep | Change review |
| Nhầm purpose và lawful basis | Thiếu đánh giá | Tách hai chiều |
| Mọi analytics luôn cần/không cần consent | Kết luận sai theo ngữ cảnh | Review điều kiện áp dụng |
| Tin client khai `consent=true` | Bypass policy | Trusted signal |
| `SELECT *` vào warehouse | Thu field không cần | Projection/strict schema |
| Bronze “tạm” không cần retention | Raw PII tồn tại lâu | Staging TTL/access |
| Hash email = anonymous | Liên kết/tấn công từ điển | Threat model, key controls |
| Aggregate = anonymous | Nhóm nhỏ suy ngược | Disclosure review |
| DP = thêm noise tùy ý | Không có guarantee đúng | Privacy budget/utility review |
| Dashboard view = raw export | Tạo bản copy ngoài scope | Separate permissions |
| Vendor approved = mọi fields | Share sai recipient/purpose | Recipient data contract |
| SDK chỉ track fields truyền vào | Auto-collect URL/device | SDK inspection/tests |
| “Future research” làm mục đích | Giữ data vô thời hạn | Use case cụ thể |
| Marketing reuse = analytics | Secondary purpose không review | New-purpose assessment |
| Inference permission = training | Model artifacts ngoài mục đích | Action-specific review |
| Xóa vector = model unlearn | Tuyên bố thiếu căn cứ | Model provenance/lifecycle |
| Source rows = disclosure rows | Sai risk/metrics | Phân biệt compute và output |
| Không recheck purpose | Cron chạy quyền cũ | Reauthorization/retirement gate |
| Không quản lý notebooks/extracts | Shadow copies | Copy registry/export controls |
| Giữ raw data “dự phòng” | Retention quá mức | Purpose-linked retention |
| Hold một record giữ cả lake | Quá phạm vi | Scoped legal hold |
| SIEM logs dùng marketing | Mục đích an ninh bị chuyển sai | Purpose separation |
| Xóa source là xóa toàn analytics | Features/backup/vendor còn | Lineage + verification |
| Chỉ test HTTP 200 | Không test quyền/fields/grain | Negative tests |
| Log full SQL/payload làm audit | Tạo kho PII mới | Minimal event schema |

## 30. Checklist triển khai Analytics purpose

- [ ] Có business question, output/metric và purpose owner cụ thể.
- [ ] Purpose ID/version và trạng thái hiệu lực được quản trị.
- [ ] Điều kiện xử lý/cơ sở được review đúng bối cảnh, không tự suy.
- [ ] Transparency, consent/preference signal được xử lý khi áp dụng.
- [ ] Có data inventory, classification, source provenance và labels.
- [ ] Có necessity matrix theo field/row/grain/time/recipient.
- [ ] Kiểm tra auto-collection của SDK và URL/query headers.
- [ ] Event contracts có allowlist; unknown fields bị reject/review.
- [ ] Workload identity, tenant/row scope lấy từ nguồn đáng tin.
- [ ] RBAC/ABAC/data contracts enforce ở query/warehouse.
- [ ] Projection/aggregation tại nguồn trước khi tạo raw copy khi phù hợp.
- [ ] Có small-group/linkability review cho output.
- [ ] Hash/pseudonymization không bị gọi nhầm anonymous.
- [ ] Differential privacy nếu dùng có threat model/budget review.
- [ ] BI dashboard quyền xem tách raw underlying export.
- [ ] Recipient/vendor/subprocessor/region được quản trị theo purpose.
- [ ] Notebook, scheduled extracts và exports có owner/lifecycle.
- [ ] AI inference, RAG, features, evaluation, training được tách actions.
- [ ] Training không kế thừa tự động quyền analytics reporting.
- [ ] Model/training/embedding artifacts có provenance và retention riêng.
- [ ] Metric grain, deduplication, late events, timezone được test.
- [ ] Schema drift và permission drift có cảnh báo.
- [ ] Có change-review cho new fields, metric, vendor, AI và retention.
- [ ] Purpose retired ngừng producer/ETL/scheduled jobs khi cần.
- [ ] Raw staging, aggregate, feature và report có TTL riêng.
- [ ] Copy/lineage registry hỗ trợ deletion và restriction.
- [ ] Backup restore gate áp current deletion/ACL/labels.
- [ ] Vendor pending không bị ghi thành deleted everywhere.
- [ ] Audit purpose/policy/outcome metadata-only, không raw PII.
- [ ] Test wrong tenant, wrong purpose, field drift, wrong recipient.
- [ ] Test consent/preference logic khi có phụ thuộc.
- [ ] Test SDK tokens, BI raw download và AI training reuse.
- [ ] Test stale approvals, retired cron và subject deletion.
- [ ] Có owner định kỳ rà purpose creep và dataset/copy inventory.

## 31. Tổng kết: Analytics purpose là giới hạn kỹ thuật có thể kiểm chứng

Một purpose tốt không chỉ ghi “dùng dữ liệu để cải thiện sản phẩm”. Nó xác định **câu hỏi và quyết định nghiệp vụ, data owner, assets/fields cần thiết, độ chi tiết, thời hạn, actor, recipient và điều kiện xử lý**, kèm cơ chế review.

~~~text
Câu hỏi nghiệp vụ
  -> purpose ID / owner / approved conditions
  -> necessity matrix và data contract
  -> source minimization + authorized collection
  -> purpose-aware warehouse, BI hoặc AI processing
  -> output classification và recipient gates
  -> audit, lineage, retention/deletion và review
~~~

**Điểm cần ghi nhớ:** *Analytics purpose* giới hạn **dữ liệu được dùng để làm gì, bởi ai, theo cách nào và trong bao lâu**. Một dataset dùng hợp lệ để vận hành không tự được tái sử dụng cho quảng cáo, profiling hoặc AI training. Để thực thi, cần kết hợp **purpose registry, row/field minimization, access controls, aggregate outputs, recipient governance, change review và quản trị bản sao**. Analytics chỉ có giá trị khi số liệu đúng nghiệp vụ và được tạo từ dữ liệu được phép xử lý, có bằng chứng đủ nhưng không phát sinh kho dữ liệu cá nhân không kiểm soát.







