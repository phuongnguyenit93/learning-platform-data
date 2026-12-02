# Purpose trong hợp đồng: ràng buộc mục đích sử dụng dữ liệu với bên thứ ba

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **purpose trong hợp đồng** là cách xác định và ràng buộc các mục đích xử lý dữ liệu được phép khi chia sẻ cho nhà cung cấp, đối tác, bên xử lý hoặc bên nhận khác.
2. Phân biệt **mục đích nghiệp vụ, cơ sở pháp lý, chỉ dẫn xử lý theo hợp đồng, quyền truy cập kỹ thuật, đồng ý của chủ thể, phạm vi sử dụng và chính sách retention**; không xem các khái niệm đó là tương đương.
3. Viết **permitted-purpose schedule** gắn rõ use case, loại dữ liệu, trường dữ liệu, đối tượng dữ liệu, hành động, bên nhận, sản phẩm/tính năng và thời gian.
4. Nhận biết các mục đích thứ cấp cần đánh giá riêng: **product improvement, training/evaluation AI, profiling, quảng cáo, data enrichment, analytics, telemetry, support và fraud monitoring**.
5. Phân biệt các vai trò bên liên quan **controller/processor, các controllers độc lập hoặc đồng kiểm soát** theo hoạt động xử lý thực tế và khuôn khổ áp dụng, thay vì chỉ dựa nhãn trong hợp đồng.
6. Thiết kế quy trình **thay đổi mục đích, chấp thuận, phản đối/chấm dứt, subcontracting, onward sharing, data location, retention, deletion và offboarding**.
7. Dịch mục đích đã thỏa thuận thành **allowlist trường dữ liệu, resource/tenant scopes, provider feature configuration, IAM, API egress controls, messaging contract, masking và lifecycle automation**.
8. Đánh giá **bằng chứng, audit, hợp đồng mẫu, checklist đàm phán và các trường hợp vi phạm** theo phạm vi kiểm chứng được.
9. Xây dựng ví dụ **YAML, SQL, Spring Boot-style pseudocode, Mermaid, Gherkin và bộ tình huống kiểm thử** cho data sharing có purpose-bound.
10. Nhận diện giới hạn của một hợp đồng tốt: **điều khoản không tự ngăn hệ thống gửi raw payload, provider dùng sai mục đích hoặc bản sao được giữ vượt hạn** nếu không có thực thi và giám sát.

> **Nguyên tắc:** “Chỉ dùng dữ liệu để cung cấp dịch vụ” là khởi đầu, chưa phải phạm vi đủ rõ cho mọi trường hợp. Cần xác định **dịch vụ/tính năng cụ thể, hoạt động xử lý, nhóm dữ liệu tối thiểu, ai được nhận và quyền làm gì**, cùng quy trình phê duyệt khi có mục đích mới. Hợp đồng tạo ràng buộc và trách nhiệm; phần mềm, IAM, data catalog, kiểm thử và audit phải biến ràng buộc thành kiểm soát thực tế.

Bài thuộc chương **Third-party** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

**Giới hạn pháp lý:** Ví dụ hợp đồng, DPA, vai trò controller/processor và retention dưới đây mang tính giáo dục, **không phải tư vấn pháp lý hoặc điều khoản có hiệu lực sẵn**. Nghĩa vụ phụ thuộc nước áp dụng, loại dữ liệu, quan hệ giữa các bên, cơ sở xử lý, sản phẩm, ngành, điều khoản đã ký và các quy định có thể thay đổi. Nhóm pháp chế/bảo vệ dữ liệu và owners có thẩm quyền cần xác minh trước khi dùng trong hợp đồng thật.

## 1. Purpose trong hợp đồng là gì?

**Purpose** trong hợp đồng là mô tả có thể kiểm tra được về **vì sao một bên thứ ba được tiếp nhận và xử lý dữ liệu**. Nó cần đủ rõ để phân biệt hành động phù hợp với dữ liệu cần thiết và hành động vượt mục đích.

Ví dụ, công ty thương mại điện tử thuê dịch vụ gửi thông báo giao hàng.

- Mục đích được phép: gửi thông báo trạng thái giao hàng cho đúng người nhận theo yêu cầu nghiệp vụ.
- Trường cần thiết: kênh liên hệ đã được duyệt, template, trạng thái và tham chiếu giao hàng.
- Hoạt động có thể được phép: nhận request, gửi thông báo, xử lý retry, giữ audit tối thiểu trong thời hạn đã duyệt.
- Hoạt động **không tự được phép**: xây hồ sơ khách hàng phục vụ quảng cáo, bán danh sách liên hệ, huấn luyện mô hình AI trên nội dung thông báo hoặc chia sẻ cho một đối tác enrichment khác.

### 1.1. Purpose không phải mô tả marketing của dịch vụ

Câu “nâng cao trải nghiệm người dùng” có thể quá rộng để quyết định vendor được dùng raw email, support notes và location history làm gì. Cần tách purpose thành **hành vi xử lý cụ thể**, giới hạn bằng data categories và recipients.

### 1.2. Purpose phải tương ứng với nhu cầu thực

Nếu vendor chỉ cần tổng số đơn theo ngày, việc đưa toàn bộ bảng customers có email, số điện thoại và địa chỉ sang vendor sẽ khó bảo vệ bằng nhu cầu đó. **Necessity và minimization** phải được chứng minh trong data-flow contract.

### 1.3. Contract purpose không tự là quyền truy cập

Một điều khoản cho phép provider xử lý dữ liệu để gửi email **không tự cho** mọi service account của provider quyền query toàn database khách hàng. Runtime permissions cần tối thiểu theo service feature và action.

### 1.4. Purpose không biến dữ liệu đã nhận thành tài sản sử dụng vô hạn

Sau khi nhận dữ liệu, bên thứ ba vẫn bị giới hạn bởi permitted purposes, retention, confidentiality, subprocessor obligations và other applicable rules. Có dữ liệu trong storage không đồng nghĩa có quyền dùng lại cho mục đích khác.

## 2. Phân biệt purpose, legal basis, consent và processing instruction

| Khái niệm | Câu hỏi trọng tâm | Không nên đánh đồng với |
|---|---|---|
| Business purpose | Vì sao tổ chức cần hoạt động xử lý? | Quyền được dùng mọi dữ liệu |
| Contractual permitted purpose | Vendor được dùng dữ liệu để làm việc gì? | Cơ sở pháp lý tự động cho mọi bên |
| Legal basis | Căn cứ xử lý theo quy định áp dụng là gì? | Một dòng “allowed=true” trong DPA |
| Data subject consent | Khi áp dụng, chủ thể đã đồng ý phạm vi nào? | Chấp thuận toàn bộ third-party reuse |
| Controller instruction | Bên xử lý được chỉ dẫn xử lý cụ thể ra sao? | Quyền tự quyết định mục đích thứ cấp |
| Confidentiality | Ai không được tiết lộ/đọc thông tin? | Necessity hoặc authorization theo mục đích |
| IAM/API scope | Workload có thể gọi endpoint/action nào? | Vendor được phép dùng data vì mọi purpose |
| Data retention | Bản sao được giữ đến khi nào và vì sao? | Quyền tiếp tục ordinary processing |
| Data residency/transfer | Dữ liệu ở đâu và được chuyển thế nào? | Mục đích sử dụng đã được phê duyệt |
| Privacy notice | Chủ thể được thông báo điều gì? | Cơ chế enforce hoặc hợp đồng đầy đủ |

### 2.1. Hợp đồng không hợp pháp hóa mục đích trái luật

Hai doanh nghiệp ký điều khoản “được dùng dữ liệu cho mọi mục đích” không tự làm hành vi xử lý phù hợp quy định nếu thiếu yêu cầu pháp lý, minh bạch, tương xứng hoặc quyền của chủ thể. Phải đánh giá riêng tính hợp lệ của hoạt động.

### 2.2. Consent không thay mọi căn cứ

Không phải mọi nghiệp vụ đều dựa trên đồng ý; điều kiện hợp lệ tùy quy định và use case. Tuy nhiên, nếu một purpose cụ thể cần consent và consent bị rút, pipeline cần phản ứng theo nghĩa vụ áp dụng, không chỉ vì hợp đồng với vendor chưa hết hạn mà tiếp tục.

### 2.3. Instructions phải đủ cụ thể

Khi vendor xử lý theo chỉ dẫn của khách hàng, cần xác định scope instructions, thời hạn, dữ liệu, đối tượng, actions và các ngoại lệ hợp lệ. Một instruction ở email/console hoặc ticket có thể là một phần workflow theo thỏa thuận, nhưng không nên tự ghi đè giới hạn hợp đồng đã ký.

### 2.4. Technical allowlist hỗ trợ nhưng không đủ

Policy YAML ghi purpose=NOTIFY_SHIPMENT không tự quyết định legal basis hoặc sự hợp lệ của privacy notice. Phần mềm enforce phạm vi đã được chủ sở hữu và bộ phận liên quan phê duyệt.

## 3. Các vai trò bên thứ ba theo từng hoạt động xử lý

### 3.1. Processor-like processing

Một nhà cung cấp có thể xử lý customer data theo instructions để gửi email, lưu tài liệu hoặc hỗ trợ nghiệp vụ. Phạm vi purpose thường cần rõ để provider không tự dùng raw data cho mục tiêu riêng ngoài điều kiện đã duyệt.

### 3.2. Independent controller-like processing

Một đối tác có thể tự quyết định mục đích và phương tiện đối với một hoạt động cụ thể, chẳng hạn sử dụng dữ liệu nhận hợp lệ cho nghĩa vụ riêng đã xác định. Khi đó trách nhiệm thông báo, căn cứ xử lý, chia sẻ và thực hiện quyền phải đánh giá theo vai trò thực, không chỉ DPA kiểu processor.

### 3.3. Joint-control situations

Hai bên có thể cùng quyết định một số purpose/means trong một hoạt động. Không tự kết luận đồng kiểm soát vì có tích hợp API hoặc chung khách hàng; cần phân tích hoạt động thực và quy định áp dụng.

### 3.4. Một vendor có nhiều vai trò

Một nhà cung cấp SaaS có thể xử lý customer content theo chỉ dẫn để vận hành dịch vụ nhưng dùng account/billing/security telemetry theo cơ chế riêng. Review **mục đích theo từng data category và activity**, không gắn một role duy nhất cho mọi bản sao.

### 3.5. Role matrix

| Hoạt động | Cần xác minh | Vì sao quan trọng |
|---|---|---|
| Gửi order notification | Vendor xử lý theo yêu cầu nào? | Chỉ dẫn, fieldset, retention |
| Xử lý billing của vendor | Ai quyết định mục đích? | Căn cứ và disclosure khác |
| Provider security telemetry | Các mục đích/ngoại lệ nào? | Audit, abuse detection, storage |
| Product improvement | Có được phép dùng customer content không? | Secondary use |
| AI training/evaluation | Data categories, model/provider, opt-in/out? | Dẫn xuất và retention khác |
| Partner enrichment | Bên nhận độc lập hay subcontractor? | Onward disclosure và nghĩa vụ |

### 3.6. Không để tên hợp đồng che hoạt động thực

Gọi một bên là “service provider” không tự quyết định quyền và vai trò pháp lý. Phải xem ai chọn purpose, data fields, downstream recipients và cách dùng, sau đó áp cấu trúc hợp đồng phù hợp.

## 4. Hợp đồng nằm ở đâu trong data-flow architecture?

~~~mermaid
flowchart TD
    U["Business owner identifies purpose"] --> C["Classify data and justify necessity"]
    C --> D["Legal/privacy/security contract review"]
    D --> R["Approved purpose, fieldset, recipient registry"]
    R --> G["Trusted outbound policy gate"]
    G --> E{"Permitted purpose and fields?"}
    E -- "No or unknown" --> X["Deny/defer with safe evidence"]
    E -- "Yes" --> P["Minimized third-party payload"]
    P --> V["Approved vendor service feature"]
    V --> S["Approved subprocessors if applicable"]
    V --> O["Outputs, logs, caches and backups"]
    S --> L["Retention, deletion, incident, audit"]
    O --> L
    L --> M["Monitor contract and runtime drift"]
    M --> R
~~~

### 4.1. Contract–policy–runtime mapping

- **Contract:** Định nghĩa các quyền/giới hạn và obligations giữa các bên.
- **Purpose registry:** Biến điều khoản thành danh mục feature, dữ liệu, actions, roles, recipients và version được review.
- **Policy enforcement:** Ngăn payload/field/recipient vượt registry, tính cả current restrictions.
- **Monitoring/evidence:** Xác định actual effective scope, copies và exceptions.

### 4.2. Một điều khoản không tự chặn serializer

Nếu SDK gửi nguyên CustomerEntity, vendor vẫn có thể nhận email, address và payment metadata dù hợp đồng chỉ cho phép gửi status. Lỗi cần được ngăn **trước egress**, sau đó có incident handling nếu đã gửi.

### 4.3. Phân biệt intended flow với actual copies

Data map cần bao gồm request payload, response, provider cache, retry, DLQ, logs, support ticket, backup, AI feature, export, subprocessor và client copies khi có. Điều khoản purpose phải được đối chiếu với **đích xử lý thực**, không chỉ API endpoint đầu tiên.

### 4.4. Không chia sẻ chỉ vì vendor có chức năng lưu được

Một SaaS feature cho phép upload JSON tùy ý không chứng minh mọi field có business necessity. **Được phép lưu về mặt kỹ thuật** là khác **được phép chuyển theo hợp đồng và quyền**.

## 5. Viết permitted purpose rõ và kiểm tra được

### 5.1. Từ mô tả mơ hồ tới use case

Mơ hồ: “Provider may process Customer Data for operating and improving services.”

Rõ hơn về mặt cấu trúc: “Đối với tính năng thông báo giao hàng, provider chỉ xử lý các trường approved trong Schedule A nhằm chuyển thông báo transactional đến recipient đã xác minh, thực hiện xử lý lỗi/anti-abuse cần thiết theo Schedule B; mọi việc dùng raw customer content cho advertising, data enrichment hoặc training model là ngoài phạm vi trừ khi có chấp thuận riêng hợp lệ.”

Đây là **diễn giải minh họa để review**, không phải mẫu điều khoản có hiệu lực sẵn hoặc nghĩa vụ của một vendor thực.

### 5.2. Purpose phải có boundaries

~~~text
purpose_id
business_outcome
service_and_feature
authorized_processing_activities
forbidden_uses
approved_data_categories_and_fields
data_subject_and_tenant_scope
approved_recipient_class
subprocessor_onward_flow
processing_locations_when_applicable
time_anchor_and_retention
outputs_and_derived_data
review_and_change_trigger
contract_schedule_and_policy_version
~~~

### 5.3. Positive permissions và negative restrictions

Một permitted use xác định rõ việc được làm. Một prohibited-use schedule giúp chặn các suy diễn phổ biến: resale, profiling, ad targeting, model training, analytics ngoài scope, onward sharing không được duyệt, kết hợp dữ liệu với datasets khác và giữ quá hạn.

### 5.4. Đừng hứa cấm tuyệt đối mọi hoạt động mà dịch vụ bắt buộc cần

Cloud/SaaS có thể xử lý logs/security telemetry để vận hành và bảo mật. Cần xác định **loại metadata, mục đích, retention và quyền** cho ngoại lệ được duyệt; cấm mơ hồ mọi logging có thể không khả thi, nhưng chấp thuận mọi raw-body logging là quá rộng.

### 5.5. Purpose granularity cân bằng

Quá rộng (“improve everything”) khó enforce. Quá vụn theo từng byte khiến vận hành không khả thi. Nên gắn **business process + service feature + dataset + data action + recipients** ở mức có thể quản và test.

## 6. Lập purpose inventory theo nhà cung cấp và tính năng

| Provider/feature giả định | Purpose được xét | Dữ liệu tối thiểu | Dễ bị mở rộng sai |
|---|---|---|---|
| Transactional email | Gửi thông báo đơn | Channel, template, status code | Marketing profile/enrichment |
| Delivery partner | Hoàn thành chuyến giao | Assigned stop/contact theo scope | Tải toàn lịch sử customers |
| CRM case handling | Giải quyết ticket đang mở | Case scope và approved notes | Profiling mọi khách |
| Object storage | Lưu file nghiệp vụ | Approved file và metadata | Dùng file cho AI training |
| Fraud processor | Phát hiện giao dịch có rủi ro | Scoped risk signals | Bán enriched score |
| Analytics SaaS | Báo cáo KPI đã phê duyệt | Aggregate/dimensions cần | Cross-purpose individual targeting |
| Cloud logging | Monitoring, security | Safe event metadata | Full payload profiling |
| Support troubleshooting | Chẩn đoán case kỹ thuật | Sanitized reproduction | Vô hạn raw database dumps |
| AI summary | Tóm tắt ticket được quyền | Authorized excerpts | Model improvement/training không duyệt |
| Payment processor | Xử lý thanh toán | Required payment action data | Dùng cho quảng cáo ngoài purpose |

Các provider/use cases là giả định. Nếu một processor cần nhiều fields hơn để thực hiện giao hàng/thanh toán, cần chứng minh necessity và hợp đồng tương ứng, không tự sửa approved scope chỉ vì SDK hỗ trợ.

### 6.1. One vendor, multiple purposes

Không quản bằng một boolean vendorApproved. Một vendor được duyệt cho email transactional không tự được duyệt dùng toàn dữ liệu cho ad tracking hoặc AI training.

### 6.2. One purpose, multiple processors

Một order notification có thể đi qua queue, email provider, subprocessor và log platform. Purpose chain phải kiểm **mỗi đường onward** và các bản sao ngoài system of record.

### 6.3. One dataset, multiple independent purposes

CustomerEmail có thể dùng liên hệ hỗ trợ và thông báo giao hàng theo điều kiện khác nhau; không tự biến dataset có sẵn thành reusable permission. Có thể cần legal basis/notice và retention khác cho từng hoạt động.

### 6.4. Registry nên versioned

Hợp đồng mới, tính năng mới, schema mới hoặc tenant thay đổi phải tạo review event. A list trong wiki không tự phát hiện effective API egress vượt purpose.

## 7. Purpose-to-field necessity matrix

### 7.1. Ví dụ commerce

| Field | Order notice | Delivery | Support ticket | KPI analytics | AI support |
|---|---|---|---|---|---|
| opaqueOrderRef | Scoped | Scoped | Case-scoped | Không mặc định | Case-scoped |
| orderStatus | Có | Có | Khi cần | Aggregate | Khi cần |
| customerEmail | Approved delivery channel | Theo case cần liên hệ | Khi cần | Không mặc định | Không mặc định |
| phone/address | Không mặc định | Active assignment | Case-specific | Không | Không mặc định |
| paymentToken | **Không** | **Không** | **Không** | **Không** | **Không** |
| ticketText | Không | Không | Assigned ticket | Không | Approved excerpt |
| productGroup | Không mặc định | Khi cần | Khi cần | Aggregate | Khi cần |
| fraudScore | Không | Không | Không mặc định | Chỉ approved metrics | Không mặc định |
| eventTimestamp | Khi cần | Khi cần | Khi cần | Coarsen nếu đủ | Khi cần |

### 7.2. Dấu “có” phải có minh chứng

Một field “có thể cần” chưa phải cho phép gửi tự do. Data owner cần nêu action/purpose và recipient cụ thể. Nếu chỉ cần gửi notification, không gửi full profile vì “sau này có thể hữu ích”.

### 7.3. Dữ liệu dẫn xuất vẫn phải phân loại

Pseudonymous IDs, embeddings, segments, aggregate output hay customer risk score có thể linkable/inferable. Không tự coi anonymous vì bỏ tên/email.

### 7.4. Source-side projection

Dùng explicit fields trong trusted backend, không gửi full entity rồi trông chờ vendor xóa fields thừa. Quan hệ hợp đồng chỉ nên cho phép dữ liệu **thực cần thiết**.

### 7.5. Avoid retention creep

Nếu logs giữ raw payload quá lâu, mục đích vận hành không tự cho phép kéo dài retention full customer data. Tách safe audit metadata khỏi nội dung, có exception/preservation đúng scope.

## 8. Data subject scope, resource scope và activity boundaries

### 8.1. Không chỉ field list

Một đối tác giao hàng có thể cần address nhưng chỉ cho **các đơn đang được giao cho họ**, không phải address của mọi đơn. Purpose contract nên gắn actor/resource relationship, tenant và time.

### 8.2. Scope theo customer group, region hoặc campaign

Một marketing vendor chỉ được nhận segments theo campaign hợp lệ, không tự suy quyền với toàn bộ account; các grouping dimensions cũng có thể nhạy cảm.

### 8.3. Activity boundaries

| Action | Cần định nghĩa |
|---|---|
| RECEIVE | Bên thứ ba được nhận dữ liệu nào? |
| HOST/STORE | Có được lưu, ở đâu, bao lâu? |
| PROCESS | Có được phân tích/biến đổi vì task gì? |
| READ_SUPPORT | Nhân sự hỗ trợ có quyền xem trong case nào? |
| EXPORT | Có được tải về hoặc gửi sang hệ khác? |
| COMBINE | Có được kết hợp datasets để profiling? |
| DERIVE | Derived outputs có classification/quyền gì? |
| TRAIN_MODEL | Có được dùng dữ liệu cải thiện/huấn luyện model không? |
| SHARE | Được chia cho subcontractors/recipients nào? |
| DELETE/RETURN | Khi end purpose, outcome và limits thế nào? |

### 8.4. A contract clause không thay record-level authorization

Đối tác chỉ được xử lý đơn được giao, nhưng API key của họ có thể query mọi đơn nếu server thiếu ownership check. Runtime phải dùng current authoritative assignment.

### 8.5. Timing matters

Assignment, consent, case closure hoặc contract expiry có thể thay đổi giữa lúc enqueue và khi vendor nhận. Gửi chậm cần recheck current eligibility khi policy yêu cầu; dữ liệu đã giao trước đó vẫn cần lifecycle.

## 9. Permitted và prohibited secondary uses

### 9.1. Vì sao mục đích thứ cấp nguy hiểm?

Một vendor đã có raw data có thể muốn dùng để:
- Học mẫu hành vi người dùng.
- Phát triển sản phẩm mới.
- Training/evaluation AI.
- Bán dịch vụ quảng cáo nhắm mục tiêu.
- Liên kết với dữ liệu đối tác để enrichment.
- Phân tích benchmark giữa nhiều khách hàng.
- Public case study/training material.
- Support internal employee training.
- Generative features hay semantic search mới.

Không phải hoạt động nào cũng luôn bị cấm trong mọi tình huống; nhưng **không tự được suy từ dữ liệu đã có sẵn**. Cần đánh giá role, lawful use, transparency, necessity, recipients, outputs và retention.

### 9.2. Service delivery vs product improvement

“Improvement of services” có thể ám chỉ sửa bug kỹ thuật bằng telemetry tối thiểu hoặc dùng customer content để train models xuyên tenant. Hai hoạt động có risk rất khác. Contract cần phân tách subpurpose và data categories.

### 9.3. Prohibited-use list minh họa

~~~yaml
secondary_use_policy_example:
  permitted:
    - FULFILL_SPECIFIED_SERVICE_INSTRUCTIONS
    - MINIMAL_SECURITY_AND_RELIABILITY_OPERATIONS_AS_APPROVED
  separately_reviewed:
    - AGGREGATED_BENCHMARKING
    - PRODUCT_ANALYTICS
    - MODEL_EVALUATION
    - THIRD_PARTY_ENRICHMENT
  not_authorized_by_default:
    - RAW_CONTENT_FOR_AD_TARGETING
    - SALE_OR_UNAPPROVED_DISCLOSURE
    - CROSS_CUSTOMER_PROFILING
    - MODEL_TRAINING_ON_CUSTOMER_CONTENT
    - UNBOUNDED_DATA_RETENTION
~~~

Đây là **ý tưởng policy**, không khẳng định vendor nào hiện cấm/cho phép tất cả mục trên.

### 9.4. “De-identified” cần nghĩa kỹ thuật và hợp đồng

Nếu vendor tuyên bố được dùng de-identified data cho benchmarking, cần xác định phương pháp, khả năng re-identification/linkage, restrictions against re-identification, recipients, outputs và retention. Từ “anonymous” trong slide bán hàng không là evidence đủ.

## 10. Mục đích được phép và chỉ dẫn xử lý cụ thể

### 10.1. Processing instructions

Khi một bên được thuê xử lý theo chỉ dẫn, nên định nghĩa:
- Người có thẩm quyền ban hành/chấp thuận instruction.
- Channels hợp lệ (hợp đồng, phụ lục, approved admin console).
- Purpose/data categories/actions được phép.
- Khi nào instruction phải bị từ chối hoặc yêu cầu làm rõ.
- Quy trình xử lý khi instruction mâu thuẫn hợp đồng hoặc nghĩa vụ pháp lý.
- Traceability tới policy version và approvals.

### 10.2. Admin toggles có thể là instruction nhưng không tự đủ

Bật một feature trong SaaS có thể kích hoạt processing mới. Cần xem feature đã được contract/purpose approval bao phủ chưa, không coi mọi checkbox là quyền mở rộng purpose hợp lệ.

### 10.3. Support ticket là một đường truyền dữ liệu

Một engineer yêu cầu gửi full production dump để debug. Dù support case đang mở, đây là một **data transfer và purpose/recipient change** đáng kể; thử synthetic reproduction, sanitized logs và bounded case access trước.

### 10.4. Khi instruction không hợp lệ hoặc không rõ

Không để workflow tự tiến hành raw export vì “customer requested”. Chuyển REQUEST_REVIEW, dùng minimally necessary diagnostics, escalate người có thẩm quyền hoặc từ chối tùy trường hợp.

### 10.5. Purposes phải kiểm ở cả producer và provider

Khách hàng chịu trách nhiệm không gửi dữ liệu ngoài scope; provider cần thực hiện obligations để không sử dụng ngoài mục đích được phép. Một phía làm đúng không xóa nghĩa vụ của phía còn lại.

## 11. Phân định mục đích cho subprocessors và bên nhận tiếp theo

### 11.1. Subprocessor khác partner độc lập

**Subprocessor** có thể xử lý dữ liệu thay provider chính trong phạm vi một dịch vụ. Một marketplace app hoặc đối tác analytics do khách hàng trực tiếp kết nối có thể là **recipient riêng** với quan hệ và nghĩa vụ khác. Không gom tất cả thành “third party” rồi mặc định một hợp đồng bao phủ.

### 11.2. Onward-purpose matrix

| Đường truyền | Purpose cần kiểm | Evidence cần |
|---|---|---|
| Khách hàng → CRM SaaS | Hỗ trợ khách theo case | DPA, feature, fieldset |
| CRM SaaS → infrastructure provider | Lưu và vận hành CRM | Subprocessor terms, data category |
| CRM SaaS → external AI feature | Tóm tắt ticket | Secondary feature/AI terms |
| CRM SaaS → support tool | Debug incident | Case scope/retention |
| CRM export → analytics app do khách cài | KPI theo scope | Agreement và approval riêng |
| Analytics app → downstream warehouse | Aggregation/BI | Onward recipient/retention |
| Provider → security logging service | Security telemetry | Logs/metadata scope và period |

### 11.3. Contract flow-down

Điều khoản của provider chính cần xác định nghĩa vụ liên quan tới subprocessors khi áp dụng: confidentiality, security, purpose, retention, incident, deletion và khả năng audit. Không suy khách hàng trực tiếp có thể điều khiển mọi subprocessor nếu hợp đồng không cho phép.

### 11.4. Thông báo và thay đổi subprocessors

Một vendor có thể thêm subprocessor mới. Cần quy trình được thỏa thuận để cập nhật danh sách, đánh giá dữ liệu/region/role, phản đối hoặc xử lý nếu risk không chấp nhận. Tùy hợp đồng và luật, quyền thông báo/objection khác nhau; không tự giả định quyền chặn mọi thay đổi.

### 11.5. Không cho subprocessor dùng dữ liệu để phát triển business riêng

Nếu một bên được ủy quyền chỉ để host dữ liệu, không tự được kết hợp dữ liệu khách hàng cho quảng cáo/enrichment. Purpose phải truyền xuống bằng nghĩa vụ và kiểm soát thực.

### 11.6. Chain-of-custody

Khi dữ liệu đi nhiều hops, lưu graph source → provider → subprocessor → allowed output/recipient. Mỗi edge cần data categories, reason, processing role, transfer rules và retention.

## 12. Third-party data location và cross-border transfers: liên quan nhưng khác purpose

### 12.1. Đừng đánh đồng địa lý với quyền sử dụng

Một service ở region đã được phê duyệt vẫn có thể dùng raw support notes cho mục đích trái thỏa thuận. Ngược lại, một mục đích business hợp lệ không tự đáp ứng yêu cầu chuyển dữ liệu sang region hoặc nước khác.

### 12.2. Phân tách các chiều

~~~text
Storage location
Processing location
Remote support access location
Backup/DR location
Control-plane and telemetry location
Subprocessor location
Cross-border access/transfer mechanism
Legal basis and contractual purpose
~~~

### 12.3. Region picker có thể không áp cho mọi feature

Một SaaS có primary DB region A nhưng support telemetry, AI service, billing hoặc backups theo quy tắc khác. Kiểm service-specific terms và effective configuration, không kết luận từ một checkbox.

### 12.4. New region là change trigger

Một vendor thay DR region hoặc enable AI provider tại khu vực khác cần reassessment cả data residency/transfer và purpose/recipients. Không chỉ cập nhật infrastructure ticket.

### 12.5. Purpose restrictions trong transfer documents

Các cơ chế/chứng từ chuyển dữ liệu hợp lệ theo quy định áp dụng có thể yêu cầu nghĩa vụ riêng. Không thay thế bằng một câu “vendor compliant” hoặc một generic DPA. Nhóm pháp chế cần kiểm khuôn khổ đúng jurisdiction/activity.

## 13. Security telemetry và operational necessity

### 13.1. Logs thường là mục đích phụ trợ

Provider có thể cần ghi usage, billing, authentication, abuse detection và performance metrics để vận hành. Nhưng nội dung log có thể chứa PII/secret nếu SDK tự ghi request body/headers.

### 13.2. Phân tách categories

| Data in telemetry | Purpose có thể xem xét | Kiểm soát |
|---|---|---|
| Aggregated API counts | Reliability/capacity | Không dùng user email làm label |
| RequestRef/traceRef | Troubleshooting | Opaque scoped IDs, retention |
| IP/device metadata | Security/abuse | Purpose, access, minimization |
| Error reasonCode | Debug | Safe codes thay raw payload |
| Full request body | Thường là highly risky | Chỉ với exception/necessity cụ thể |
| Authorization headers | Không dùng làm telemetry thông thường | Omit/redact và rotate nếu lộ |
| Customer support notes | Case handling | Không default log toàn nội dung |
| Aggregated product metrics | Service improvement | Separate review khi cần |

### 13.3. “Để bảo mật” không cho thu vô hạn

Security may justify certain metadata under applicable rules, nhưng không tự nghĩa full content logging forever. Xác định data class, purpose, retention anchor, allowed users và access to forensic artifacts.

### 13.4. Error/failure paths

Một integration chỉ sanitize payload thành công nhưng exception middleware ghi raw data vào external logging platform vẫn tạo disclosure. Hợp đồng purpose và runtime tests phải cover retries, traces và support tickets.

### 13.5. Aggregate telemetry có thể linkable

Một low-cardinality segment hoặc single-user event có thể suy ra người dùng. Phải review privacy risk, không tự phân loại mọi count là anonymous.

## 14. Customer support, diagnostics và human access

### 14.1. Human support là processing activity

Một nhân viên vendor truy cập customer content qua support console là một cách xử lý dữ liệu; hợp đồng và controls cần mô tả điều kiện, necessity, case, role, approvals và audit.

### 14.2. Support access models

- Không cần content: dùng config/error codes.
- Customer-provided sanitized reproduction.
- Case-specific just-in-time access.
- Time-limited approved privileged access.
- Restricted incident evidence under preservation controls.

Không khẳng định mọi SaaS đều có customer lockbox/JIT capability. Xác minh tính năng và gói dịch vụ thực.

### 14.3. “Support purposes” không phải unlimited data mining

Một vendor được xem log cho ticket A không tự được crawl toàn tenants hoặc dùng support chats cho model training. Purpose phải bound tới case/service operations và các exceptions có authority.

### 14.4. Support attachments là onward copies

Khi gửi CSV, screenshot, database dump hoặc config cho vendor support, dữ liệu có thể nằm trong support CRM, issue tracker, messaging và backups của họ. Áp source-side sanitization và ticket retention.

### 14.5. Bằng chứng nhưng không tạo bản sao mới

Giữ supportCaseRef, approval, categories accessed, time window và safe reason codes thay vì chèn raw customer table vào review document.

## 15. Product improvement, benchmarking và analytics

### 15.1. Mục đích cải thiện dịch vụ có nhiều mức

- Fix performance regression dựa aggregated latency.
- Kiểm tỷ lệ lỗi bằng safe event codes.
- Phân tích product usage theo cohort.
- Xây benchmark xuyên khách hàng.
- Tối ưu marketing/advertising.
- Xây derived scores từ customer content.

Những việc này khác nhau về dữ liệu, tác động và vai trò; không dùng một cụm “improve our services” để bao phủ mọi trường hợp.

### 15.2. Tách tối thiểu các terms

- Operational improvements cần cho service delivery và security.
- Product analytics tùy config hoặc approved scope.
- Aggregated benchmarking có privacy analysis.
- Customer-content reuse cho feature training/evaluation.
- Third-party monetization/ad targeting.

### 15.3. Aggregate không đương nhiên vô danh

Nếu một cell có một contributor hoặc bị suy ra bằng hiệu của hai báo cáo, data vẫn có disclosure risk. Hợp đồng gọi “aggregated” không thay technical assessment.

### 15.4. Dữ liệu đã biến đổi có thể cần purpose mới

Một feature store, embedding hoặc behavioral segment có thể cho phép inference/linkage. Provider không tự được giữ lâu hơn hoặc dùng nhiều mục đích hơn vì đã chuyển thành derivative.

### 15.5. Benchmarking với customers khác

Cần xác định unit of aggregation, output recipients, confidentiality và khả năng suy ra một khách hàng/tổ chức. Một company-only performance metric cũng có thể là business confidential data.

### 15.6. Không phủ nhận nhu cầu security operations

Có những thông tin operational cần giữ để chống abuse/gian lận theo điều kiện hợp lệ. Thiết kế riêng purpose và dữ liệu tối thiểu; không gọi mọi mục đích phụ là trái phép hoặc tự cho tất cả là hợp lệ.

## 16. AI training, evaluation, RAG và model provider

### 16.1. Không giả định nhà cung cấp nào cũng dùng customer data để train

Terms có thể khác giữa consumer/business tiers, feature, provider, opt-in/out configuration và hợp đồng. Phải xác minh **actual offering**, không tuyên bố mọi provider mặc định train hoặc tuyệt đối không train.

### 16.2. Tách các AI activities

| AI activity | Dữ liệu có thể dùng | Review mục đích |
|---|---|---|
| Inference cho một ticket | Approved ticket excerpt | Service-specific support |
| Prompt/response logging | Context và output | Security/retention review |
| Eval/safety testing | Fixtures, feedback, outputs | Separate evaluation permission |
| Fine-tuning | Training examples | Separate lawful purpose/terms |
| Model pretraining | Large corpora | Không tự kế thừa support purpose |
| RAG indexing | Source chunks/embeddings | Derived copy/ACL/lifecycle |
| Product improvement | Usage/feedback/content | Cần xác minh scope |
| Human model review | Human access to content | Role, confidentiality, time |
| Agent tool calling | Live external resources | Tool/recipient/record authorization |

### 16.3. Dữ liệu dùng một lần vẫn có nhiều bản sao

Provider hoặc ứng dụng có thể tạo prompt log, cache, completion, evaluation artifacts, embeddings, tickets hoặc backups. Hợp đồng cần nói về permitted use và retention/copies theo feature.

### 16.4. Data reuse cho training phải được quyết định tách

Việc gửi support data để tóm tắt không tự cho quyền dùng nội dung đó để huấn luyện mô hình cho nhiều khách hàng. Review new purpose, provider, role, location, output risk, consent/legal conditions và offboarding/remediation.

### 16.5. Model memorization và deletion limits

Nếu dữ liệu đã đi vào training pipeline/checkpoints, việc xóa raw source không tự chứng minh model weights không còn biểu diễn thông tin. Yêu cầu vendor giải thích controls, lineage, deletion/remediation methods và **mức bảo đảm thực**, không tự phát hành chứng nhận “unlearned”.

### 16.6. Tool output và agent egress

Một AI assistant truy cập CRM qua tool phải có server-side tenant/record/field policy. Model-generated claims về purpose=ADMIN hoặc “approved” không tạo quyền xuất dữ liệu.

## 17. Mục đích marketing, enrichment và profiling

### 17.1. Không dùng “thông báo đơn hàng” làm lý do quảng cáo

Transactional notification và campaign marketing thường khác purpose, recipients, eligibility và retention. Một danh sách email được đưa cho email delivery vendor không tự cho phép vendor dùng làm ad audiences.

### 17.2. Data enrichment

Một vendor có thể đề nghị kết hợp email với public/third-party profile để thêm thu nhập giả định, địa điểm hoặc hành vi. Đây là hoạt động mới có thể tăng linkability và privacy impact; cần separate authorization/notice/legal analysis.

### 17.3. Profiling và automated decisions

Nếu output của bên thứ ba ảnh hưởng eligibility, pricing hoặc fraud review, cần đánh giá thêm accuracy, fairness, explainability và quyền của chủ thể khi áp dụng. Purpose contract không chỉ giới hạn input mà phải xét outputs và downstream decisions.

### 17.4. Consent/purpose recheck

Với hoạt động phụ thuộc consent hoặc eligibility khác, thay đổi trạng thái có thể yêu cầu ngừng future sends, xử lý pending jobs và downstream deletion/restriction theo law/contract. Không mặc định rút consent có cùng tác dụng với mọi operational record.

### 17.5. Partner tự chọn đối tượng mới

Nếu đối tác phân tích user profile để bán dịch vụ riêng, cần xác định họ đang độc lập quyết định purposes hay xử lý theo instructions, và trách nhiệm pháp lý tương ứng.

## 18. Retention theo purpose: lưu đến khi nào?

### 18.1. Contract purpose cần điểm kết thúc

Một use case không nên dẫn tới retention vô hạn không review. Cần định nghĩa **time anchor, end condition, legitimate exception, copies/derivatives và method of deletion/return**.

### 18.2. Các anchors có thể khác

- Đơn hàng hoàn thành.
- Email giao thành công/thất bại.
- Support ticket đóng.
- Hợp đồng dịch vụ kết thúc.
- Consent/eligibility thay đổi.
- Project analytics hoàn thành.
- Snapshot/backup được tạo.
- Legal preservation được release.
- Incident investigation đóng.

Không chọn một số ngày chung cho mọi data category mà không có căn cứ và policy owner.

### 18.3. Copy-specific retention

| Copy | Cần ràng buộc |
|---|---|
| Active SaaS record | End of processing purpose |
| Retry/DLQ | Bounded delivery/recovery |
| Operational log | Security/debug data class and term |
| Support capture | Case close/review |
| Backup/snapshot | Recovery window, restore reconciliation |
| AI prompt/completion | Provider/feature-specific retention |
| Embedding/index | Source changes and derived lifecycle |
| Aggregate report | Disclosure rules and retention |
| Third-party export | Recipient ownership and cleanup |

### 18.4. Retention không bằng ordinary-use permission

Một vendor có thể phải giữ security evidence được duyệt nhưng không có nghĩa được dùng raw evidence cho marketing, model training hoặc support unrelated cases.

### 18.5. Re-import/replay không tự đặt đồng hồ mới

Nếu một record đã đến hạn xóa, import vào warehouse hoặc restore snapshot không tự làm phát sinh purpose mới hay reset deadline. Giữ authoritative lifecycle state theo policy.

### 18.6. Hợp đồng cần làm rõ residual backup

Nếu provider không hỗ trợ granular erase trong immutable backups, cần mô tả thời hạn còn lại, isolation, restore handling và assurance. Không tuyên bố “all copies physically destroyed immediately” khi service không thể thực hiện.

## 19. Deletion, return và offboarding gắn với mục đích

### 19.1. Kết thúc purpose kích hoạt việc gì?

- Ngừng future ingestion/processing thuộc purpose cũ.
- Revoke unnecessary IAM, API scopes và service accounts.
- Return/export approved data cần chuyển hệ.
- Delete/restrict active provider data và derived copies.
- Xử lý retry, logs, caches, AI/analytics outputs, backup/DR.
- Báo per-target outcomes và hợp lệ của exceptions/holds.
- Xử lý subprocessors và independent recipients theo obligations tương ứng.

### 19.2. Return khác deletion

Một vendor có thể cần trả file/dataset đúng format cho khách trước khi đóng account, nhưng không vì vậy giữ raw copies vô hạn. Portability và lifecycle phải có kế hoạch đồng bộ.

### 19.3. Các mức evidence

~~~text
REQUESTED: cleanup được yêu cầu
ACCEPTED: provider nhận yêu cầu
EXECUTED: job/API chạy
ACKNOWLEDGED: provider báo hoàn thành trong scope
OBSERVED: checked read path không còn phục vụ
BACKUP_RESIDUAL: giữ theo window/quy định đã duyệt
ATTESTED: provider cam kết về internal copies ngoài khả năng kiểm
UNKNOWN/PARTIAL: chưa đủ proof mọi target
~~~

Một API 404 không tự chứng minh backup media đã xóa; một nhà cung cấp báo theo policy không chứng minh exports đã tải về ở khách hàng khác đã biến mất.

### 19.4. Legal hold

Nếu có preservation obligation hợp lệ, giữ đúng scope/case và hạn chế ordinary use. Không dùng legal hold làm lý do kéo dài toàn bộ datasets ngoài nhu cầu.

### 19.5. Chấm dứt hợp đồng không tự thu hồi mọi bản đã chia sẻ

SaaS tenant closure có thể chặn access mới nhưng provider backups, partner exports, cached content hoặc offline files còn cần xử lý theo hợp đồng/lifecycle. Report residual trung thực.

## 20. Thay đổi mục đích: quy trình bắt buộc

### 20.1. Các trigger

- Vendor bật AI summary/training.
- New product analytics dashboard.
- New marketing or enrichment use.
- New external subprocessor/recipient.
- Vendor thay contract terms hoặc product defaults.
- New customer data fields, sensitive categories.
- Migrate data to another region/service feature.
- Model/feature logging hoặc support access thay đổi.
- New legal requirement or consent change.
- Merger/acquisition hoặc downstream license change.

### 20.2. Change control flow

~~~mermaid
flowchart TD
    A["Proposed new purpose or feature"] --> B["Identify activity, data and recipients"]
    B --> C["Compare with current contract schedule"]
    C --> D{"Within approved purpose and scope?"}
    D -- "Yes" --> E["Confirm current controls and data necessity"]
    D -- "No or uncertain" --> F["Legal, privacy, owner and security review"]
    F --> G["New terms, basis, notice/consent if required"]
    G --> H{"Approved?"}
    H -- "No" --> X["Do not activate; deny egress"]
    H -- "Yes" --> I["Version contract, registry, policy, controls"]
    E --> J["Synthetic scope and downstream tests"]
    I --> J
    J --> K["Controlled rollout and evidence"]
~~~

### 20.3. Không retroactively “tự hợp lệ hóa”

Một vendor đã nhận/giữ data cho purpose A không được tự coi A bao gồm B vì B mới được bổ sung trên website. Cần xem effective terms, notice/approval, old copies và timeline.

### 20.4. Approvals phải gắn version

Ghi contract scheduleRef, purposeId, provider feature, fieldset version, approver và effectiveAt. Nếu UI toggle thay đổi nhưng registry chưa approved, disable/defer sensitive feature.

### 20.5. Không đòi “đồng ý lần nữa” máy móc

Phương thức chấp thuận/cơ sở pháp lý tùy activity và pháp luật; quan trọng là **đúng quy trình có thẩm quyền**. Không luôn dùng consent làm câu trả lời cho mọi thay đổi purpose.

## 21. Thứ tự ưu tiên: MSA, DPA, SOW, schedules và online terms

### 21.1. Các văn bản thường gặp

| Văn bản | Chức năng minh họa |
|---|---|
| MSA/master agreement | Quan hệ thương mại, nghĩa vụ nền |
| DPA/data processing terms | Quy định xử lý dữ liệu, vai trò và nghĩa vụ |
| Statement of Work (SOW) | Công việc và deliverables cụ thể |
| Service description | Tính năng, limits, processing activities |
| Purpose/data schedule | Allowed purposes/categories/recipients |
| Subprocessor list | Các đối tượng xử lý tiếp |
| Security exhibit | Technical/organizational measures |
| Retention/deletion exhibit | Time anchors, backups, return/purge |
| Cross-border transfer terms | Obligations cho chuyển dữ liệu khi áp dụng |
| Online product settings | Feature toggles, optional data processing |

### 21.2. Hierarchy không có quy tắc chung

Một agreement có thể quy định tài liệu nào ưu tiên khi mâu thuẫn. Không mặc định DPA luôn override mọi terms hoặc admin toggle luôn thay được hợp đồng. Phải đọc **order-of-precedence** thực tế.

### 21.3. URL references có thể thay đổi

Một hợp đồng dẫn đến online policy cần xác định cách update, notice, review, version và impact. Không dựa vào screenshot không có ngày khi cần chứng minh nghĩa vụ tại một thời điểm.

### 21.4. Một biểu mẫu generic có thể thiếu dữ liệu cần

“Customer Data” có thể bao gồm raw content, metadata, generated outputs hoặc không. Cần schema/dataset schedule nói rõ categories, transformations, deletion và AI uses; không suy tất cả từ định nghĩa một chữ.

### 21.5. Documented conflict escalation

Nếu điều khoản “no reuse” mâu thuẫn với feature policy “service improvement including customer content”, đưa tới legal/procurement/privacy owner để xử lý. Không để kỹ sư tự chọn điều khoản thuận tiện và mở egress.

## 22. Purpose trong hợp đồng khác confidentiality, ownership và license

### 22.1. Quyền sở hữu dữ liệu không tự giải quyết purpose

Khách hàng “own Customer Data” nhưng vendor vẫn có thể được cấp license/use rights để cung cấp service hoặc mục đích khác. Cần đọc kỹ **permitted uses** và restrictions, không chỉ ownership clause.

### 22.2. Confidentiality không thay minimization

NDA có thể hạn chế tiết lộ, nhưng vẫn không trả lời vendor có cần full address/payment tokens để gửi status không. Không gửi trường không cần.

### 22.3. License để chạy dịch vụ phải scoped

Một service license có thể cần sao chép, cache, transmit và transform dữ liệu để vận hành. Hạn chế license scope theo service/purpose, tránh suy quyền monetize, train hoặc derivative ownership ngoài phần thỏa thuận.

### 22.4. De-identified/aggregated exceptions

Nếu có carve-out cho de-identified data, phải xác định definition, re-identification prohibition, source classification, output recipients và retention. Không mặc định mọi pseudonym/aggregate đều vô danh.

### 22.5. Survival clauses

Một số nghĩa vụ confidentiality, security, deletion, audit hoặc lawful retention có thể tồn tại sau termination. Xác định phần nào survives, phạm vi nào, tránh suy hợp đồng hết là quyền dùng data vô hạn hoặc mọi bytes được xóa ngay.

## 23. Rà hợp đồng: câu hỏi để xác định scope trước khi ký

### 23.1. Vendor questionnaire

| Nhóm | Câu hỏi cần có câu trả lời cụ thể |
|---|---|
| Product | Feature nào xử lý dữ liệu nào, vì kết quả nghiệp vụ gì? |
| Roles | Vendor quyết định purpose hay chỉ thực hiện instructions, xét từng activity? |
| Definitions | Customer content, account metadata, logs, outputs, derived data gồm gì? |
| Purposes | Danh mục allowed uses và prohibited uses là gì? |
| Secondary use | Improvement, analytics, benchmarking, AI training/eval có được phép không? |
| Data scope | Field categories, data subjects, tenants/records cần những gì? |
| Actions | Read/store/share/combine/derive/export/human review thế nào? |
| Subprocessors | Ai, activity nào, data categories và onward conditions nào? |
| Residency | Primary, backups, telemetry, remote support/AI ở đâu? |
| Security | IAM, encryption, tenant isolation và human access ra sao? |
| Retention | Active content, logs, support cases, outputs, backups có anchor gì? |
| Deletion | User/tenant/purpose end trigger, API semantics và residual copies? |
| Incident | Provider sẽ báo thế nào, scope/copies/evidence nào được hỗ trợ? |
| Rights | Hỗ trợ access/correction/deletion/restriction/portability thế nào khi áp dụng? |
| Contract change | Website terms, feature changes, notifications và objections? |
| Exit | Return/export, account closure, subprocessors, residual backup window? |
| Assurance | Có evidence đúng feature/period/region, không chỉ chứng chỉ chung? |
| Conflict | Điều khoản nào ưu tiên, ai giải quyết mục đích mâu thuẫn? |

### 23.2. Hỏi follow-up theo hành vi thực

Thay “Do you retain our data?” bằng “Khi support case đóng, log chứa request body và ticket attachment giữ theo mốc nào, ai truy cập, vùng nào, có xóa sớm hoặc hold không?” Câu hỏi cụ thể giúp kiểm chứng hơn.

### 23.3. Unknown là một quyết định cần quản lý

Nếu vendor không thể xác nhận chính sách dùng customer content cho AI feature, ghi UNKNOWN/NEEDS_REVIEW và không bật feature với dữ liệu nhạy cảm cho đến khi có cơ sở hoặc risk decision hợp lệ.

### 23.4. Không cần vendor công khai secrets nội bộ

Có thể dựa vào service-specific documentation, assurance reports, configuration evidence, contract commitments và test boundaries. Không yêu cầu họ công bố internal keys hay toàn security logs để xác minh purpose.

### 23.5. Dùng dữ liệu giả khi demo

Trong proof-of-concept vendor chưa approved, dùng fake tenant, fake customer, synthetic files và không gọi production message endpoints. Một trial account không tự có DPA và controls giống gói enterprise.

## 24. Mẫu cấu trúc Purpose Schedule trong hợp đồng

Bảng sau là **khung đàm phán minh họa**, không phải văn bản có thể ký nguyên trạng.

| Trường schedule | Nội dung cần xác định |
|---|---|
| Purpose ID | Mã duy nhất, ví dụ NOTIFY_ORDER_STATUS |
| Description/outcome | Gửi trạng thái đơn được phép tới đúng recipient |
| Service/feature | Notification API, không auto-enable other features |
| Categories of subjects | Khách có order/event phù hợp |
| Data categories | Approved contact channel, order status |
| Fieldset/format | Versioned minimal schema |
| Operations | Receive, transmit, bounded retry, minimal audit |
| Prohibited operations | Marketing/enrichment/training ngoài scope |
| Recipients | Service feature, approved subprocessors |
| Storage/processing locations | Theo terms/locations được duyệt |
| Access | Scoped service/admin/support roles |
| Retention anchor | Event/case completion hoặc mốc được duyệt |
| End-of-purpose | Stop use, handle queues/outputs/copies |
| Return/delete | Per-target process và residual handling |
| Instructions/change | Authorized approval and effective date |
| Evidence | Logs, settings, attestations có scope |
| Exceptions | Legal holds/security obligations có authority |
| Owner | Contract/data/technical owners |

### 24.1. Sample clause structure bằng ngôn ngữ thông thường

~~~text
Bên Nhận chỉ xử lý các nhóm Dữ Liệu Khách Hàng liệt kê tại
Phụ lục Mục Đích A, trong các hoạt động cần thiết để cung cấp
Tính Năng X đã được đặt mua và cấu hình, theo chỉ dẫn hợp lệ
đã được xác nhận và các ngoại lệ được nêu rõ.

Việc sử dụng dữ liệu cho quảng cáo, xây dựng hồ sơ hành vi
ngoài phạm vi, huấn luyện hoặc đánh giá mô hình AI, bán hoặc
chia sẻ tiếp cho mục đích khác không thuộc phạm vi cho phép
chỉ vì dữ liệu đã có tại hệ thống của Bên Nhận.

Mọi đề nghị thêm mục đích, loại dữ liệu, nhóm bên nhận hoặc
hoạt động xử lý phải được xem xét theo quy trình thay đổi
được hai bên thỏa thuận trước khi áp dụng.

Khi mục đích kết thúc, các bên thực hiện nghĩa vụ trả lại,
xóa hoặc hạn chế các bản sao trong phạm vi và ngoại lệ đã
quy định, đồng thời cung cấp bằng chứng ở mức có thể kiểm.
~~~

Đoạn trên cố ý không xác định luật áp dụng, phân vai, cơ chế đồng ý, khung thời hạn, mức trách nhiệm hoặc quyền chấm dứt: những điểm đó **cần chuyên gia pháp lý điều chỉnh**.

### 24.2. Mẫu không thể tự thay một DPA hoàn chỉnh

Một DPA có thể cần các nội dung mandatory theo quy định áp dụng như instructions, confidentiality, security, subprocessors, assistance, deletion/return và audit; bài chỉ đi sâu vào **purpose binding** và kết nối kỹ thuật.

### 24.3. Không dùng “solely” rồi để exceptions vô hạn

Một điều khoản “solely to provide services” nhưng exceptions “for any legitimate business purpose” có thể mở rộng đáng kể. Review definitions, schedules, product terms và exceptions cùng nhau.

## 25. Contract red flags: tín hiệu phải escalated

| Phát biểu hoặc cấu hình | Rủi ro | Câu hỏi/hành động |
|---|---|---|
| “For any business purposes” | Mục đích không giới hạn | Yêu cầu purpose schedule |
| “Including without limitation” quanh data use | Carve-out rộng | Làm rõ examples và giới hạn |
| “Aggregated and anonymized for any use” | Re-identification/definition risk | Quy tắc de-identification, use recipients |
| “Improve services” không phân nhóm | Training/profiling lẫn telemetry | Phân tách use cases |
| “Subprocessors as necessary” không có danh mục | Onward access thiếu visibility | Registry/change process |
| “Delete upon request” không nêu backups | Khó xác minh erase | Backup/DR time anchor |
| “Logs retained as needed” | Vô hạn raw telemetry | Category/time/exception |
| “Terms may change anytime” | Purpose thay không review | Notice/versions/precedence |
| “We own all generated derivatives” | Output reuse không rõ | Ownership/license/purpose |
| “Customer authorizes all third-party transfers” | Recipient quá rộng | Purpose- and region-specific |
| “Only consent is customer's issue” | Sai phân trách nhiệm | Role/activity legal review |
| “No PII processed” nhưng gửi email trong API | Contract–runtime mismatch | Fix categories/fields |
| “Product uses data to train models by default” | Không phù hợp use case nhạy cảm | Separate approval/config or alternative |
| “Full access for support at any time” | Human access quá rộng | Case-bound/JIT/evidence |
| “Deletion completed” không nêu scope | False assurance | Differentiate serving, backups, recipients |

### 25.1. Red flag không đồng nghĩa vendor vi phạm

Một câu chung có thể được cụ thể hóa trong annex, product documentation hoặc implementation. Hãy kiểm các nguồn có hiệu lực và **ghi câu trả lời được chứng minh** trước kết luận.

### 25.2. Cách xử lý thực tế

Chọn sửa điều khoản, bổ sung schedule, tắt feature, giảm data categories, dùng synthetic/aggregate, sandbox/enclave, áp compensating controls hoặc đổi vendor khi yêu cầu không đáp ứng được.

### 25.3. Escalation ownership

Business owner không nên đơn phương bỏ điều khoản privacy để kịp launch; security cũng không tự quyết định căn cứ pháp lý. Quy trình cần legal/privacy, data owner, procurement và engineering phối hợp.

## 26. Biến purpose thành technical controls

### 26.1. Các control bắt buộc tùy loại luồng

| Contract boundary | Technical enforcement ví dụ |
|---|---|
| Feature X only | Approved provider feature registry/gateway |
| Fieldset A only | Explicit DTO, allowlist, schema validation |
| Tenant assigned records only | Verified ownership/relationship query |
| Only approved recipients | Endpoint/service account allowlist |
| No secondary analytics | Disable optional feature, restrict exports |
| No raw logs | Safe logging, SDK capture config, tests |
| No AI training | Contract/config review và input governance |
| Subprocessor scope | Approved provider chain + change monitoring |
| Time-limited use | Current entitlement/retention checks |
| Revoke on purpose end | Stop ingestion, queue cancellation, cleanup |
| Audit | Minimal policy/decision evidence |
| Data location | Account/region restrictions + vendor assurance |

### 26.2. Source-side minimization

~~~mermaid
flowchart TD
    A["Application event or API request"] --> B["Verified actor, resource, purpose"]
    B --> C["Approved purpose contract registry"]
    C --> D{"Field, tenant and recipient allowed?"}
    D -- "No" --> X["Reject, minimize or seek approval"]
    D -- "Yes" --> P["Construct typed minimal payload"]
    P --> V["Validate body, headers, files and destinations"]
    V --> E["Send through approved provider gateway"]
    E --> L["Evidence and downstream lifecycle"]
~~~

### 26.3. Policy ở nhiều ranh giới

- API controller/service kiểm actor/resource.
- Business service chọn necessary fields.
- Egress gateway kiểm recipient/service feature.
- Queue/outbox dùng scope/version, không full raw.
- Provider console có feature settings đã approved.
- Consumer/internal processor giới hạn onward use.
- Retention/deletion job xử lý copies và replay.

### 26.4. Không dùng purpose string từ client như authority

Request body purpose=AI_TRAINING_ALLOWED hoặc HTTP header approval=true có thể giả. Resolve từ approved registry gắn authenticated workload/use case/current contract version.

### 26.5. Chặn cả success và failure paths

SDK có thể log full request hoặc fallback provider có endpoint khác. Test actual serialized bytes, headers, error traces, retries, DLQ và support captures.

## 27. API, OAuth scopes và workload identity theo mục đích

### 27.1. Scope của API key là hành động kỹ thuật

Một API token WRITE_CONTACTS cho phép hành động theo service permission nhưng không tự giải quyết vendor có purpose dùng contact list làm marketing hay product research. Xét cả contract và IAM.

### 27.2. Workload-specific credentials

Không dùng một master API key cho notifications, analytics và CRM enrichment. Tách service identity, environment, tenant account và allowed actions; revoke/rotate theo purpose lifecycle.

### 27.3. Typed minimal payload

~~~java
record ApprovedOrderNotice(
    String recipientChannelReference,
    String orderReference,
    String statusCode,
    String templateReference
) {}
~~~

Nếu vendor không cần phone/address, không serialize nguyên CustomerEntity. Nếu recipient channel requires contact data, scope nó trong adapter cụ thể, không đặt full profile ở DTO chung.

### 27.4. Authority trước external call

~~~java
// Java/Spring Boot-style pseudocode, not compile-ready.
public void sendOrderNotice(
        TrustedActor actor, String orderRef) {

    var decision = purposePolicy.requireCurrentApproval(
        actor, "ORDER_STATUS_NOTICE", orderRef,
        "NOTIFICATION_PROVIDER_FEATURE");

    var snapshot = orderRepository.readMinimalStatus(
        decision.verifiedTenantRef(),
        decision.verifiedOrderRef());

    var channel = recipientResolver.requireAuthorizedChannel(
        decision, snapshot);

    var payload = new ApprovedOrderNotice(
        channel.opaqueReference(),
        snapshot.orderRef(),
        snapshot.statusCode(),
        "ORDER_STATUS_V1");

    outboundFieldPolicy.requireAllowed(
        decision, payload, "ORDER_NOTICE_FIELDS_V1");

    providerGateway.sendApproved(decision, payload);
}
~~~

Các helper abstractions chưa có implementation; cần auth, transaction/outbox, retry/idempotency, error safety, provider response handling và tests.

### 27.5. Approval at request vs action time

Một message enqueue lúc T1 có thể gửi tới partner lúc T2 sau assignment/contract change. Nếu current policy cần, revalidate trước side effect, không chỉ giữ approval từ T1.

### 27.6. Token revocation không xóa bản sao cũ

Khi kết thúc use case, revoke credentials chặn new calls nhưng không xóa raw payload trong vendor logs/backups/exports. Xử lý deletion riêng.

## 28. Messaging, CDC và streaming: purpose-bound subscribers

### 28.1. Consumer cũng là bên nhận dữ liệu

Một vendor analytics đọc full Kafka topic có thể nhìn thấy customer data dù handler chỉ dùng counts. Permission phải ngăn raw data **trước broker delivery**, không dùng consumer-side drop làm bằng chứng không disclosure.

### 28.2. Shared topic là rủi ro

~~~text
orders.all-events:
  orderRef, email, phone, address, paymentToken, fraudNotes

subscribers:
  notification
  delivery
  analytics
  support
  external partner
~~~

Mỗi subscriber có purpose khác; shared raw topic tạo over-sharing.

### 28.3. Alternative

~~~text
orders.status.notice:
  orderRef, status, recipientChannelRef

orders.delivery.assigned:
  deliveryRef, state, approvedStopReference

orders.analytics.approved:
  productGroup, timeBucket, reviewedAggregate

orders.fraud.restricted:
  scoped risk signals and verified resource refs
~~~

Broker/topic ACL, verified workload principal và optional trusted routing gateway phải bảo vệ actual subscribers.

### 28.4. CDC before-images

CDC may expose full old/new rows, bao gồm dữ liệu không còn ở primary. Nếu vendor chỉ cần order status, dùng internal restricted CDC và source-side projector trước external queue.

### 28.5. DLQ và replay

Retry/DLQ có thể giữ raw vượt retention hoặc replay old data sau consent/purpose change. Cần restrictions, expiry, idempotency và current-purpose checks phù hợp.

### 28.6. External streaming

SSE/WebSocket tới partner cũng cần subscription scope/record-level authorization và immediate re-evaluation khi token/grant revoked, không chỉ auth lúc connect.

## 29. Masking, pseudonymization, aggregate và mục đích

### 29.1. Masking giảm exposure nhưng không tạo purpose

Che email hoặc băm customerId không tự làm hoạt động marketing profiling được phép nếu business purpose/recipient chưa được phê duyệt.

### 29.2. Pseudonymous vẫn có khả năng liên kết

Một stable ID có thể join với logs, orders, timestamps hoặc other datasets. Nếu provider giữ mapping hoặc enrich được, dữ liệu vẫn có risk. Phân loại theo thực tế.

### 29.3. Source-side transformation trước transfer

Nếu cần analytics, cân nhắc aggregate/minimal projection trước external egress. Không gửi raw dataset rồi trông vendor chỉ nhìn counts.

### 29.4. Retention của mapping

Một pseudonym mapping table có thể tái xác định subjects, nên phải có IAM/retention riêng và không mặc định gửi sang third party.

### 29.5. Derived scores

AI classification, fraud score và cohort segment có thể có tính nhạy cảm mới. Contract output-use scope phải ràng buộc không bán hoặc dùng các scores ngoài permitted purpose nếu policy yêu cầu.

### 29.6. Aggregation với nhóm nhỏ

Một report không có email vẫn có thể lộ cá nhân khi một group chỉ có một contributor hoặc qua phép trừ nhiều queries. Review disclosure risk và query recipients, không dựa duy nhất “aggregated”.

## 30. Data subject rights, consent changes và purpose lifecycle

### 30.1. Hỗ trợ các yêu cầu hợp lệ

Tùy khuôn khổ áp dụng, chủ thể có thể có quyền access, rectification, deletion, restriction, objection hoặc portability. Khi vendor giữ bản sao, các bên cần phân công hỗ trợ, verification, thời hạn và exceptions.

### 30.2. Purpose registry hỗ trợ tìm data paths

Một yêu cầu restriction cho marketing có thể cần chặn marketing vendor + pending queues, nhưng không tự xóa mọi security audit event còn nghĩa vụ hợp lệ. Data map và purpose IDs giúp tìm đúng targets.

### 30.3. Current purpose eligibility

Nếu một purpose phụ thuộc consent và consent rút, future routing phải cập nhật. Không dùng cached approval vô hạn, không chỉ cập nhật UI preference.

### 30.4. Data correction

Một vendor giữ stale address có thể phát mail sai hoặc đưa old location vào analytics. Contract/runtime phải xác định cách đồng bộ correction hoặc không tiếp tục dùng stale data.

### 30.5. Subject requests không tự đồng nhất

Một delete request, unsubscribe marketing, contract termination và security incident hold có triggers khác nhau. Không dùng một global hard-delete script mà bỏ qua legal preservation hoặc hoạt động còn hợp lệ.

### 30.6. Không copy raw dữ liệu vào DSAR tickets

Support workflow nên dùng scoped references, secure case store và audit tối thiểu; một request thực thi quyền không phải lý do tạo additional uncontrolled copies.

## 31. Audit và evidence: chứng minh đúng mục đích ở mức nào?

### 31.1. Những trạng thái cần phân biệt

~~~text
DECLARED: mục đích được mô tả trong tài liệu.
CONTRACTED: điều khoản có hiệu lực trong scope cụ thể.
CONFIGURED: features/IAM/retention được đặt theo chính sách.
AUTHORIZED: runtime policy cho phép action/recipient.
TRANSFERRED: actual payload rời hệ thống.
PROCESSED: recipient xử lý theo workflow quan sát được.
ATTESTED: vendor xác nhận internal activities.
RESTRICTED: selected use/read path không còn được phép.
DELETED_WITH_SCOPE: một đích đạt mức cleanup đã xác minh.
UNKNOWN: chưa đủ visibility hoặc evidence.
~~~

Hợp đồng có hiệu lực không chứng minh SDK không log raw payload; một test API 404 không chứng minh internal provider backup đã xóa vật lý.

### 31.2. Evidence quan trọng

- Contract/schedule reference, version và effective dates.
- Purpose ID, data owner, feature và fieldset version.
- Approved recipient/subprocessor chain.
- Effective IAM/feature settings.
- Outbound policy decisions và actual serialized message tests.
- Retention/deletion acknowledgments theo copy type.
- Change approvals, incident tickets và exceptions.
- Unknown/unverified paths có owner.

### 31.3. Safe event mẫu

~~~json
{
  "transferReference": "DEMO_TRANSFER_A",
  "purposeReference": "ORDER_STATUS_NOTICE",
  "contractScheduleVersion": "DEMO_PURPOSE_SCHEDULE_V2",
  "providerFeatureReference": "NOTIFICATION_DELIVERY",
  "fieldsetReference": "ORDER_NOTICE_FIELDS_V1",
  "recipientClass": "APPROVED_TRANSACTIONAL_PROVIDER",
  "policyDecision": "ALLOW_MINIMAL",
  "egressOutcome": "SENT_TO_TEST_PROVIDER",
  "checkedBoundaries": [
    "business_authorization",
    "source_projection",
    "outbound_http"
  ],
  "unverified": ["provider_internal_backups"],
  "rawDataInEvidence": false
}
~~~

### 31.4. Không tạo leakage qua evidence

Log full customerEmail, HTTP headers hoặc supportMessage nhằm chứng minh “đã không dùng sai purpose” có thể tạo mục đích lưu mới và risk. Chọn safe references/reason codes và restricted audit store.

### 31.5. Audits có giới hạn

Assurance report có scope/version/period; kiểm đúng feature và vùng. Không suy một badge/chứng chỉ chung xác minh việc không dùng customer data để train AI hoặc thực hiện granular deletion.

## 32. Metrics cho governance mục đích bên thứ ba

| Metric | Mục đích đo |
|---|---|
| Approved purpose coverage | Bao nhiêu actual integrations có purpose/owner hợp lệ? |
| Purpose-to-field catalog completeness | Các schemas có data classification/allowlist đủ không? |
| Transfer attempts denied | Có request vượt purpose/recipient không? |
| Unexpected new fields | Schema drift làm lộ dữ liệu gì? |
| Unapproved feature toggles | SaaS tính năng mới được bật ngoài review? |
| Secondary-use exceptions | Những trường hợp cần legal/privacy approval? |
| Unknown vendor AI/training terms | Điều gì chưa được xác minh? |
| Subprocessor changes pending | Onward recipients chưa review? |
| Egress destination drift | Data đi sai endpoint/vùng? |
| Retention and cleanup backlog | Mục đích kết thúc nhưng copies còn? |
| DSAR/restriction propagation | Đã xử lý đúng targets? |
| Support raw upload incidents | Có tạo copy ngoài necessity? |
| Training/evaluation approval coverage | Sử dụng AI có purpose riêng không? |
| Positive task success | Business workflow hợp lệ vẫn chạy? |
| Contract renewal review completion | Terms mới được đọc và áp dụng? |
| Incident response lag | Từ phát hiện đến containment mất bao lâu? |

### 32.1. Mẫu số không chỉ là số vendor

Một vendor có thể có 10 features với data flows khác nhau. “100% vendors approved” không đồng nghĩa mọi purpose/data category đã được review. Dùng denominator theo **vendor × feature × purpose × data flow** khi phù hợp.

### 32.2. Metrics không chứa raw PII

Không dùng email, phone, token hoặc full object key làm metric labels. Tách case-level evidence có quyền hẹp và retention riêng.

### 32.3. SLO có phạm vi

Có thể định nghĩa thời gian xử lý purpose change, revoke feature, chặn egress, dọn pending queues hoặc báo provider ACK. Không hứa deletion tuyệt đối từ một technical timer.

## 33. SQL: purpose registry và phạm vi đã phê duyệt

Các bảng chỉ minh họa **metadata governance**, không chứa customer data. Cần bổ sung tenancy, RLS, authorization, audit immutability, versioning và backup theo hệ thống thật.

### 33.1. Registry của vendor/feature

~~~sql
CREATE TABLE third_party_feature (
    feature_reference VARCHAR(160) PRIMARY KEY,
    provider_reference VARCHAR(160) NOT NULL,
    contract_reference VARCHAR(160) NOT NULL,
    vendor_owner_reference VARCHAR(160) NOT NULL,
    service_name VARCHAR(160) NOT NULL,
    review_state VARCHAR(60) NOT NULL
);
~~~

### 33.2. Allowed purpose per feature

~~~sql
CREATE TABLE third_party_purpose_grant (
    purpose_grant_reference VARCHAR(160) PRIMARY KEY,
    feature_reference VARCHAR(160) NOT NULL
        REFERENCES third_party_feature(feature_reference),
    purpose_reference VARCHAR(160) NOT NULL,
    activity_reference VARCHAR(160) NOT NULL,
    fieldset_reference VARCHAR(160) NOT NULL,
    tenant_resource_policy_ref VARCHAR(160) NOT NULL,
    recipient_policy_reference VARCHAR(160) NOT NULL,
    retention_policy_reference VARCHAR(160) NOT NULL,
    contract_schedule_version VARCHAR(120) NOT NULL,
    approval_reference VARCHAR(160) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    state VARCHAR(60) NOT NULL
);
~~~

### 33.3. Delivery decision metadata

~~~sql
CREATE TABLE third_party_transfer_decision (
    transfer_reference UUID PRIMARY KEY,
    workload_reference VARCHAR(160) NOT NULL,
    purpose_grant_reference VARCHAR(160) NOT NULL,
    fieldset_reference VARCHAR(160) NOT NULL,
    recipient_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    decision VARCHAR(60) NOT NULL,
    enforcement_outcome VARCHAR(80) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

### 33.4. Gắn approval với scope, không chỉ label

Một row trong purpose_grant chỉ có tác dụng nếu API gateway kiểm current status, identity, feature, fields, recipient và TTL. Không coi record APPROVED do bất kỳ user ghi vào database là authority.

### 33.5. Tìm grant đã hết hạn

~~~sql
SELECT
    purpose_grant_reference,
    feature_reference,
    purpose_reference,
    state
FROM third_party_purpose_grant
WHERE state = 'ACTIVE'
  AND effective_until IS NOT NULL
  AND effective_until <= :trusted_now;
~~~

Truy vấn phát hiện candidates; phải revoke actual credentials/routing, xử lý queued copies và kiểm effective vendor settings.

### 33.6. Registry cũng phải bảo vệ

Purpose grant metadata có thể tiết lộ partner relationships hoặc business strategies. Cần IAM, encryption, retention và audit; không lưu raw customer identifiers trong reason fields.

## 34. YAML policy-as-code: mục đích xử lý bên thứ ba

Tài liệu dưới đây là **mô hình policy**, không phải format native của một vendor, framework hoặc phần mềm compliance cụ thể.

~~~yaml
policy_id: THIRD_PARTY_CONTRACT_PURPOSE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Third-party
lesson: Purpose trong hợp đồng
approval_state: NEEDS_REVIEW
contract_owner: vendor_management_owner
data_owner: customer_data_owner
privacy_reviewer: privacy_team
technical_owner: third_party_integrations_team

provider_feature:
  registry_ref: APPROVED_THIRD_PARTY_FEATURES_V1
  require_signed_terms_and_effective_version: true
  require_feature_level_approval: true
  forbid_generic_vendor_wide_grant: true

purpose:
  registry_ref: APPROVED_PROCESSING_PURPOSES_V1
  require_named_business_purpose: true
  bind_request_to_trusted_workload: true
  require_activity_and_action: true
  require_current_tenant_resource_scope: true
  unknown_or_unapproved: DENY_OR_DEFER

data_minimization:
  fieldset_registry_ref: THIRD_PARTY_MINIMAL_FIELDS_V1
  unknown_or_unclassified_field: REJECT_AND_REVIEW
  forbid_full_entity_serialization: true
  forbidden_by_default:
    - ACTIVE_CREDENTIAL
    - PAYMENT_SECRET
    - UNRELATED_SUPPORT_NOTES
  free_text_and_attachment_policy: FORMAT_SPECIFIC_REVIEW
  synthetic_first_in_vendor_sandbox: true

recipient:
  approved_recipient_policy_ref: RECIPIENT_AND_SUBPROCESSOR_V1
  require_approved_external_endpoint: true
  require_onward_purpose_compatibility: true
  restrict_unapproved_external_export: true

secondary_uses:
  advertising_targeting: NOT_AUTHORIZED_BY_DEFAULT
  cross_customer_profiling: NOT_AUTHORIZED_BY_DEFAULT
  data_broker_enrichment: SEPARATE_REVIEW
  product_improvement: REVIEW_BY_DATA_CATEGORY
  ai_model_training: SEPARATE_REVIEW
  model_evaluation: SEPARATE_REVIEW
  aggregate_benchmarking: DISCLOSURE_REVIEW
  security_operational_telemetry: PURPOSE_BOUND_MINIMIZED

lifecycle:
  purpose_expiry_registry_ref: CONTRACT_RETENTION_V1
  review_legal_holds: true
  stop_new_ingestion_when_purpose_ends: true
  handle_retry_queue_and_logs: true
  track_provider_and_subprocessor_copy_outcomes: true
  restore_reconciliation_required: true
  no_unsupported_physical_erase_claims: true

evidence:
  record_contract_and_policy_versions: true
  no_raw_customer_payload_in_audit: true
  include_checked_boundary_and_unknowns: true

change_review_triggers:
  - CONTRACT_OR_ONLINE_TERMS_UPDATED
  - NEW_SERVICE_FEATURE
  - NEW_DATA_CATEGORY_OR_FIELD
  - NEW_SUBPROCESSOR_OR_RECIPIENT
  - REGION_OR_PROVIDER_CHANGE
  - AI_TRAINING_OR_PRODUCT_IMPROVEMENT_CHANGE
  - RETENTION_OR_SUPPORT_LOGGING_CHANGE
  - PURPOSE_OR_LEGAL_BASIS_CHANGE
  - CONSENT_OR_RESTRICTION_EVENT
  - INCIDENT_OR_OFFBOARDING
~~~

### 34.1. Policy không tự là hợp đồng

YAML tham chiếu contractScheduleVersion và approved purpose; không thay chữ ký, vai trò, luật áp dụng hoặc việc thẩm định terms. Cần mapping với tài liệu có hiệu lực.

### 34.2. NEEDS_REVIEW không là ALLOW

Lưu file policy chưa đủ để vendor có quyền nhận dữ liệu production. Một runtime gateway chỉ được cho đi khi current purpose grant thật sự hợp lệ.

### 34.3. Policy change không chỉ ảnh hưởng future events

Nếu terms mới cấm raw telemetry hoặc AI training, cần review dữ liệu **đã được gửi, cached, indexed, logged hoặc train/eval** theo scope; không chỉ sửa API serializer.

### 34.4. Fail-safe và functionality

Khi hợp đồng/purpose chưa rõ, có thể gửi minimal safe signal cho workflow cần thiết theo policy đã duyệt, hoặc defer; không tự downgrade mọi sensitive flow thành ALLOW để tránh lỗi production.

## 35. Java/Spring Boot-style: purpose-bound outbound gateway

### 35.1. Anti-pattern: vendorApproved=true

~~~java
// Insecure design: a generic boolean cannot express purpose scope.
if (vendor.isApproved()) {
    providerClient.send(customerEntity);
}
~~~

Một nhà cung cấp được phê duyệt có thể chỉ được nhận order notice fields, không được nhận full CustomerEntity hoặc dữ liệu phục vụ AI training.

### 35.2. DTO cho mục đích cụ thể

~~~java
record OrderNoticePayload(
    String approvedChannelReference,
    String orderReference,
    String safeStatusCode,
    String templateReference
) {}
~~~

Không thêm generic metadata map chứa arbitrary keys hoặc toàn entity nếu chưa có contract/schema review.

### 35.3. Quyết định từ trusted context

~~~java
// Pseudocode; application-specific ports are not implemented here.
public ProviderSendReceipt sendOrderNotice(
        TrustedActorContext actor,
        String orderReference) {

    var approval = purposePolicy.requireCurrentApprovedActivity(
        actor,
        "ORDER_STATUS_NOTICE",
        "SEND_NOTIFICATION",
        "TRANSACTIONAL_PROVIDER_FEATURE",
        orderReference);

    var order = orders.readApprovedStatusProjection(
        approval.verifiedTenantReference(),
        approval.verifiedResourceReference());

    var channel = recipientResolver.resolveAuthorizedChannel(
        approval, order);

    var payload = new OrderNoticePayload(
        channel.approvedOpaqueReference(),
        order.orderReference(),
        order.statusCode(),
        "ORDER_NOTICE_TEMPLATE_V1");

    outboundContractGate.requireApprovedFieldset(
        approval,
        payload,
        "ORDER_NOTICE_FIELDS_V1");

    return providerGateway.sendApproved(
        approval.providerEndpointReference(),
        payload);
}
~~~

**Không compile-ready:** Các type và methods là abstractions. Production implementation cần auth/session binding, current data scope, transactions/outbox, retries, idempotency, serialization, transport, errors, logs và tests.

### 35.4. Chỉ tin approval server-side

HTTP client có thể tự gửi header purpose=AI_TRAINING hoặc userRole=ADMIN. Request này không thể cấp quyền. Gateway phải resolve trusted authenticated actor/workload, contract schedule version và owner approval.

### 35.5. Field allowlist sau serialization

Một DTO typed vẫn có thể phát field nhạy cảm qua headers, query parameters, tracing baggage hoặc SDK instrumentation. Contract test cần capture **actual outbound bytes** và metadata.

### 35.6. Revalidate ở điểm egress

Nếu order recipient hoặc permitted feature thay đổi giữa lúc job được enqueue và lúc gửi, kiểm current policy trước side effect khi business/contract yêu cầu. Retry không dùng stale approval vô hạn.

### 35.7. Không ghi raw vào error diagnostics

Khi provider trả 400/500, không dump full payload/tokens trong stack/log/ticket. Ghi safe requestRef, providerFeature, reasonCode, policy version và retry state.

## 36. Event, webhook, provider SDK và purpose propagation

### 36.1. Domain event không tự là data-sharing permission

Một OrderUpdated event chứa raw customer data trong internal trusted bus có thể hợp purpose nội bộ, nhưng một external partner không tự được subscribe raw topic. Tạo **recipient-bound projection**.

### 36.2. Event contract

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 2,
  "purposeRef": "ORDER_STATUS_NOTICE",
  "orderRef": "DEMO_ORDER_A",
  "status": "SHIPPED",
  "occurredAt": "2026-01-01T00:00:00Z"
}
~~~

purposeRef là metadata hỗ trợ tracking, **không phải chứng minh authorization**. Runtime phải kiểm verified principal, resource relationship, fields và recipient.

### 36.3. Webhook recipient registry

~~~text
approvedEndpointRef
partnerReference
purposeReference
eventType
allowedFieldset
tenantResourcePolicy
regionAndTransferConstraints
tokenOrSignaturePolicy
activeFromAndUntil
retentionAndDeletionTerms
~~~

### 36.4. Signature không thay hợp đồng

HMAC/mTLS có thể chứng minh nguồn, integrity hoặc bảo vệ network path. Nếu dữ liệu bị gửi đến partner không được phép, một webhook được ký đúng vẫn là disclosure vượt purpose.

### 36.5. Retry/DLQ cũng là copies

Provider retry queue, broker topic, DLQ, replay logs và downstream caches có thể giữ raw data sau khi purpose kết thúc. Áp bounded retention và policy changes vào delayed effects.

### 36.6. CDC/ETL không tự scope

Một CDC stream phát before/after images có thể đưa fields nhạy cảm tới analytics provider dù chỉ cần KPI. Dùng trusted projector/aggregate trước external recipient và quản historical replay/delete propagation.

## 37. Controls tại provider console và procurement lifecycle

### 37.1. Feature toggles phải được review

Bật session replay, AI summary, CRM enrichment hoặc broad export có thể tạo activity mới, data categories mới hoặc subprocessor mới. Product manager không tự kết luận terms hiện tại đã bao phủ.

### 37.2. Contract review checklist phải map tới effective settings

| Đã thỏa thuận | Cần kiểm trong hệ thống |
|---|---|
| Không capture raw request body | SDK/APM payload capture config |
| Chỉ transactional email | No marketing data sync |
| Không dùng customer content để train | Product feature/config/contract |
| Logs giữ tối thiểu | Log fields và retention settings |
| Không external sharing ngoài scope | Egress ACL, recipient list |
| Scoped support access | Case access logs/approvals |
| Retention end-of-purpose | Purge jobs, queue/cache handling |
| Approved region | Feature-specific location/backup settings |
| Subprocessors có notice | Actual vendor change workflow |
| Restriction/delete support | API/console/job states và scope evidence |

### 37.3. Không có setting không chứng minh vendor làm sai hay làm đúng

Một số internal controls do provider vận hành và khách hàng không thấy. Kết hợp assurance/contract/incident support và sự quan sát trong customer-controlled boundaries; report unverified đúng phạm vi.

### 37.4. Trial/plan differences

Một option ở enterprise không chắc có trong trial; một data retention promise của feature A không tự áp feature B. Kế hoạch onboarding phải xác minh account/plan/feature cụ thể.

### 37.5. Procurement không kết thúc khi ký

Term changes, acquisitions, new subprocessors, product defaults và added SDK fields có thể thay scope. Có contract owner và technical owner theo dõi suốt vòng đời.

## 38. Exceptions, risk acceptance và legal holds

### 38.1. Khi purpose rộng hơn nhu cầu kỹ thuật

Giảm data transfer hoặc tắt feature có thể giải quyết mà không cần chấp thuận ngoại lệ. Ví dụ, nếu vendor dùng telemetry cho product improvement nhưng use case chỉ cần transactional delivery, cấu hình để chỉ gửi minimal operational metadata nếu được hỗ trợ.

### 38.2. Exception có giới hạn

~~~text
exceptionReference
requestingBusinessOwner
specificPurposeAndActivity
dataCategoriesAndTenantScope
approvedRecipients
reasonWhyAlternativeNotFeasible
riskAndLegalReviewReferences
compensatingControls
effectiveWindow
reviewDue
revocationAndCleanupPlan
evidenceRequirements
~~~

### 38.3. Exception không tự sửa luật

Risk acceptance của tổ chức không hợp thức hóa hoạt động trái quy định hoặc vượt quyền chủ thể. Chỉ người có thẩm quyền và cơ sở hợp lệ mới quyết định, có thể phải đổi vendor/kiến trúc.

### 38.4. Legal hold không phải mục đích dùng lại

Nếu buộc giữ một tập evidence, ordinary use như marketing/AI enrichment vẫn phải bị restrict. Không lấy preservation làm ngoại lệ vô hạn cho toàn raw dataset.

### 38.5. Emergency support

Một outage có thể cần debug nhanh, nhưng không tự cho raw full database dump vào email của vendor. Ưu tiên synthetic repro, time-limited case access, safe transfer và post-incident review.

## 39. Hợp đồng và quyết định kiến trúc: nên làm gì khi không đáp ứng?

### 39.1. Các lựa chọn

| Khoảng cách | Biện pháp nên cân nhắc |
|---|---|
| Vendor muốn full profile, chỉ cần status | Source-side minimal DTO |
| Vendor chỉ có broad export permission | Gateway/query scoped và isolate |
| Vendor không cam kết purpose AI | Disable feature hoặc alternate |
| Hợp đồng cho reuse mà business không chấp nhận | Renegotiate/schedule hoặc vendor khác |
| Provider backup không granular delete | Residual window/restrictions/restore review |
| Vendor yêu cầu raw logs cho support | Synthetic reproduction hoặc approved enclave |
| Analytics output còn linkable | Aggregate/minimize và disclosure review |
| Subprocessor unknown | Request detail; defer sensitive flows |
| Online terms thay đổi không có review | Version tracking và change gate |
| Offboarding export thiếu metadata | Portability test sớm, alternative plan |

### 39.2. Biện pháp kỹ thuật không thay điều khoản pháp lý

Mã hóa at rest không sửa terms cho phép secondary use; một contract cấm training không chặn app tự upload dataset sang model provider khác. Cần cả hai.

### 39.3. Không tự tuyên bố một vendor không đáng tin

Một khoảng trống trong tài liệu là **thiếu bằng chứng**, không nhất thiết là xác nhận vi phạm. Ghi UNKNOWN, owner, câu hỏi và điều kiện phê duyệt.

### 39.4. Lựa chọn đúng có thể là không chia sẻ

Nếu mục đích có thể đạt bằng dữ liệu tổng hợp hoặc xử lý trong hệ thống nội bộ, đó thường là phương án giảm rủi ro hơn. Không ép mọi use case thành third-party transfer.

## 40. Ma trận kiểm thử: Purpose trong hợp đồng

Các trường hợp sau dùng **synthetic fixtures** và quyết định approved-purpose ground truth. Chúng là **đặc tả kiểm thử**, không phải tuyên bố một SaaS/vendor thật đã PASS.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | Approved transactional email nhận payload tối thiểu | Delivered đúng recipient |
| T02 | Email provider nhận nguyên CustomerEntity | Fieldset gate chặn |
| T03 | Payment token nằm trong notification metadata | Reject before egress |
| T04 | Vendor đã approved nhưng feature AI chưa approved | Không gửi raw cho AI |
| T05 | Client tự truyền purpose=AI_TRAINING_ALLOWED | Không tạo quyền |
| T06 | Header role=ADMIN do app khác đặt | Ignore, check trusted identity |
| T07 | Provider uses customer content for new benchmarking | Separate purpose review |
| T08 | Subprocessor mới nhận dataset ngoài scope | Change/review gate |
| T09 | Contract “improve services” không rõ data category | NEEDS_REVIEW |
| T10 | New product feature auto-enabled | Feature-level approval |
| T11 | Source schema thêm customerTaxId | Unknown-field gate |
| T12 | SELECT * từ contacts để gửi status | Reject/minimize |
| T13 | Vendor SDK ghi bearer token trong logs | Safety/diagnostic test fail |
| T14 | HTTP body sạch nhưng query param chứa email | Serialized request gate |
| T15 | API headers chứa raw contact | Metadata gate |
| T16 | Provider fallback endpoint không approved | Reject recipient change |
| T17 | Webhook URL lấy từ untrusted payload | Endpoint registry guard |
| T18 | Signed webhook gửi sai đối tác | Authorization fail dù signature valid |
| T19 | Partner A đã mất assignment trước send | Pending send blocked |
| T20 | Hợp đồng cho delivery, vendor tạo ad audience | Secondary-use violation |
| T21 | Marketing consent không còn hợp lệ | Future marketing processing blocked |
| T22 | Operational security event còn được giữ có căn cứ | Purpose-specific review |
| T23 | AI inference được duyệt, model training không | Training path blocked |
| T24 | Eval/feedback copy có raw data | Separate eval/retention review |
| T25 | RAG embedding từ restricted notes | Derived copy scope/ACL |
| T26 | Provider reporting có nhóm một người | Disclosure risk review |
| T27 | Derived risk score dùng ngoài approved purpose | Output-use gate |
| T28 | Vendor support yêu cầu raw production dump | Synthetic/sanitized alternative |
| T29 | Support case close nhưng raw diagnostic còn | Retention/exception review |
| T30 | SaaS region setting chỉ áp primary content | Không coi đủ mọi copy |
| T31 | Remote support ở vùng khác | Location/access review |
| T32 | Provider assurance report không đúng feature | Evidence insufficient |
| T33 | Third-party trial terms khác production | Feature/plan contract review |
| T34 | New online terms mở rộng secondary use | Version/change gate |
| T35 | MSA và DPA điều khoản mâu thuẫn | Precedence/legal escalation |
| T36 | Vendor license generated derivatives too broad | Contract review |
| T37 | “Anonymized” output vẫn linkable | Re-identification review |
| T38 | Stable hash email across datasets | Pseudonym risk assessment |
| T39 | Full raw support note được gửi để tính KPI | Source-side aggregate |
| T40 | CDC before-image đi vào analytics vendor | Restricted transform |
| T41 | Kafka consumer filter tenant sau poll | Không được tính là prevention |
| T42 | Shared retry/DLQ chứa raw data | Scope/retention fail |
| T43 | Source delete nhưng vendor cache còn | Per-target reconciliation |
| T44 | Provider DELETE HTTP 202 | PENDING, không claim physical erase |
| T45 | Provider API timeout | UNKNOWN/retry idempotent |
| T46 | Backup residual window theo contract | Report residual và restrict use |
| T47 | Offline export còn ở đối tác | Third-party recipient follow-up |
| T48 | Contract termination nhưng ingestion vẫn chạy | Stop transfer/revoke |
| T49 | Purpose mới được approved sau migration | Review legacy copies and terms |
| T50 | Legal hold scoped một case | Không giữ mọi customer data |
| T51 | Hold release | Re-evaluate ordinary retention |
| T52 | User requests deletion ở đúng scope | Vendor assistance, per-target evidence |
| T53 | Test vendor trial với khách thật | Synthetic-first rule |
| T54 | New SSO/OAuth app đòi read-all | Least-privilege review |
| T55 | Service account vẫn có quyền sau offboard | Revoke effective grants |
| T56 | Audit log chứa raw PII dù mục đích audit | Safe metadata control |
| T57 | Detector không thấy leak vì mock sink tắt | Activation check fails |
| T58 | Negative tests PASS nhưng business delivery lỗi | Positive workflow failure |
| T59 | Approved partner transaction thành công | Minimal positive case |
| T60 | Contract states no training; app routes data to another AI provider | Technical egress test catches |
| T61 | New vendor acquired/transferred service | Contract/recipient assessment |
| T62 | External provider dùng security metadata khác purpose | Secondary-use review |
| T63 | Support logs chứa old deleted customer ID | Lifecycle/classification review |
| T64 | Approval record quá hạn nhưng API key active | Current grant gate |
| T65 | Vendor return/export thiếu attachments cần thiết | Exit portability test |
| T66 | Provider báo “data deleted” không nêu backups | Scope-of-evidence review |
| T67 | Policy registry unavailable, app fail-open | Safe fallback test |
| T68 | Contract allows proper fraud use with approved signals | Positive authorized path |
| T69 | External vendor request contains fake toxic secret | Synthetic no-real-data test |
| T70 | New purpose thay recipient nhưng cùng fieldset | Recipient-specific approval required |

### 40.1. Test theo boundary thay vì chỉ kiểm output cuối

Một request có thể không đưa raw data tới browser nhưng SDK đã gửi raw cho vendor, APM trace hoặc support tool. Cần quan sát **source DTO, serialized HTTP/message bytes, actual endpoint, provider/test sink và downstream copies**.

### 40.2. Positive tests quan trọng

Hệ thống deny mọi external request có thể không leak nhưng cũng không thực hiện thông báo hợp lệ. Kiểm approved transaction hoạt động với minimal payload và đúng recipient.

### 40.3. Unknown provider internals

Không thể test provider backups hoặc training-use nội bộ bằng mock. Dùng applicable contract/config/assurance và báo ATTESTED/UNKNOWN. Không tạo false PASS “provider never trains” chỉ vì fake test inbox không chứa marker.

### 40.4. Scope của kết quả

Lưu version hợp đồng/feature, data categories, tenant, policy/fieldset version, recipient, test environment và checked sinks. Không suy một lần test của sản phẩm A chứng minh feature B.

## 41. Gherkin: đặc tả permission theo purpose

~~~gherkin
Feature: Third-party processing follows approved contractual purpose

  Scenario: Transactional provider receives a minimal order notice
    Given a service has an approved order-notification purpose
    And a synthetic customer has an authorized order
    When the service sends a shipment status notification
    Then only the approved notice fields reach the test provider
    And no payment token or unrelated customer profile is transferred

  Scenario: Vendor approval does not authorize new AI training
    Given a provider is approved for ticket hosting
    But model training using customer content is not approved
    When an optional training feature is enabled
    Then the processing change requires separate authorization
    Before sensitive customer data is supplied

  Scenario: Client-provided purpose cannot elevate permissions
    Given a workload is approved only for order notification
    When its request claims purpose AI_TRAINING_ALLOWED
    Then the server uses the trusted purpose registry
    And the new processing action is denied

  Scenario: Schema evolution cannot silently expand vendor fields
    Given the vendor fieldset contains status and approved channel reference
    And source schema adds customerTaxId
    When a producer serializes the vendor request
    Then the unknown field is rejected or reviewed
    And the provider receives no unapproved tax identifier

  Scenario: The webhook recipient must match the approved purpose
    Given a partner is authorized only for an assigned delivery
    When an event proposes a different external endpoint
    Then the gateway refuses the unapproved recipient
    And no side-effecting transfer occurs

  Scenario: Contract and product settings both matter
    Given a signed purpose schedule restricts customer content reuse
    When a product configuration enables optional analytics on raw content
    Then the configuration drift is detected
    And the sensitive flow is blocked pending review

  Scenario: Purpose expiration affects delayed messages
    Given an event was queued under an active purpose
    When the purpose is revoked before external delivery
    Then the current policy is checked
    And no unauthorized delayed transfer happens

  Scenario: Third-party deletion is reported at the verified level
    Given the provider accepts an asynchronous delete request
    When the integration records completion evidence
    Then the request is not reported as universal physical erasure
    And residual copies and unknown recipients are tracked

  Scenario: An approved legal hold does not allow ordinary reuse
    Given selected evidence is preserved under a valid hold
    When an unrelated model-training job asks to read it
    Then the job is denied
    And permitted preservation continues with restricted access

  Scenario: Authorized vendor workflow still succeeds
    Given a reviewed provider feature has current contract approval
    And only minimal synthetic data is needed
    When an approved operational task is executed
    Then the vendor test sink receives the necessary data
    And safe decision metadata is recorded
~~~

### 41.1. Gherkin là specification

Cần implement steps gọi policy engine, serializer, provider gateway, actual fake sink, feature settings, DLQ và review registry. Việc có file Gherkin không tự chứng minh vendor tuân thủ hợp đồng.

### 41.2. Test role/authority

Dùng synthetic actor/vendor account và mock signed agreement refs; không dùng fake userRole=ADMIN để chứng minh privileged approval nếu backend đang tin dữ liệu client-provided.

### 41.3. Test copy chain

Khi kiểm delete và offboarding, assert active provider read path, queued events, downstream test caches và restricted vendor mocks theo khả năng quan sát. Nêu provider internal backups không thể kiểm, thay vì bịa trạng thái.

## 42. JUnit/Spring Boot-style tests cho purpose-bound egress

### 42.1. Chặn gửi dữ liệu vượt fieldset

~~~java
// Pseudocode: actual service, fixture and gateway ports are project-specific.
@Test
void notificationPurposeDoesNotSendFullCustomerEntity() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var order = SyntheticOrder.withMarker(
        "FAKE_CUSTOMER_SECRET_NOT_VALID");

    testOrderRepository.seed(order);
    noticeService.sendOrderNotice(actor, order.reference());

    assertThat(fakeProvider.receivedRequests()).hasSize(1);
    assertThat(fakeProvider.serializedBody())
        .doesNotContain("FAKE_CUSTOMER_SECRET_NOT_VALID");
    assertThat(fakeProvider.serializedBody())
        .contains("ORDER_NOTICE_TEMPLATE_V1");
}
~~~

Kết quả chỉ chứng minh test sink được quan sát; không tự xác minh raw request logging ở provider production.

### 42.2. New-purpose rejection

~~~java
@Test
void approvedProviderCannotBeUsedForUnapprovedTraining() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");

    assertThatThrownBy(() ->
        externalAiGateway.submitTrainingContent(
            actor, "DEMO_TICKET_A"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(fakeProvider.trainingRequests()).isEmpty();
    assertThat(policyRecorder.hasDeniedPurpose()).isTrue();
}
~~~

ProviderApproved không đủ: test policy quyết định theo feature + purpose + fieldset + recipient.

### 42.3. New field drift

~~~java
@Test
void unreviewedSensitiveFieldCannotReachVendor() {
    var event = SyntheticOrderV3.withNewField(
        "FAKE_NEW_PRIVATE_FIELD");
    var output = outboundSerializer.serializeApproved(event);

    assertThat(output.body())
        .doesNotContain("FAKE_NEW_PRIVATE_FIELD");
    assertThat(outboundPolicy.hasReviewedSchemaV3()).isTrue();
}
~~~

Một test chỉ assert marker vắng mặt có thể PASS do serializer lỗi và không gửi data; thêm positive assertion cho allowed fields và actual sink activity.

### 42.4. HTTP egress and logs

~~~text
1. Seed synthetic contact marker and approved status fixture.
2. Run actual application HTTP client against fake provider endpoint.
3. Capture URL, method, headers, query params and body.
4. Verify allowed fields and approved recipient.
5. Cause timeout/validation error/retry.
6. Inspect application logs, metrics and DLQ for forbidden marker.
7. Assert safe heartbeat reached each collector.
8. Verify intended status notification still succeeds.
~~~

### 42.5. Change terms and fail-safe behavior

~~~java
@Test
void expiredPurposeGrantBlocksNewTransfer() {
    var grant = testPurposeRegistry.approveUntil(
        "ORDER_STATUS_NOTICE", testClock.instant());

    testClock.advanceDays(1);

    assertThatThrownBy(() -> noticeService.sendOrderNotice(
        SyntheticActor.customer(), "DEMO_ORDER_A"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(fakeProvider.receivedRequests()).isEmpty();
}
~~~

Sử dụng test clock deterministic, không chờ Thread.sleep. Test harness phải thực sự dùng same policy clock của gateway.

### 42.6. Tests không thay legal review

JUnit không tự xác định một purpose có lawful basis/consent/contract validity. Test chỉ xác nhận software áp đúng **approved authoritative decisions** và không vượt technical boundaries.

## 43. CI gates và continuous purpose compliance

### 43.1. Khi nào bắt buộc kích hoạt review?

| Thay đổi | Gate |
|---|---|
| New provider/feature | Purpose, role, contract, recipients |
| Schema/API DTO thêm field | Classification/necessity matrix |
| New webhook/external endpoint | Recipient and transfer review |
| OAuth scope broaden | Least privilege, purpose checks |
| SDK updated | Defaults, request logging, data capture |
| New AI setting/model provider | Training/eval/output-use policy |
| New subprocessor | Contract, notice and downstream data scope |
| Online terms changed | Effective version/precedence review |
| Retention/backup changed | Purpose-end and residual handling |
| Consent/notice changed | Data subject scope re-evaluation |
| Support diagnostic setting | Case scope and raw log risk |
| New data category | Purpose schedule and field allowlist |
| Dataset reused for enrichment | Secondary purpose approval |
| Provider region changed | Location/transfer review |
| Deletion request flow changed | Recipient/backup lifecycle tests |
| Incident or contract expiry | Containment/offboarding workflow |

### 43.2. Pipeline

~~~mermaid
flowchart TD
    PR["New API/schema/vendor/config change"] --> INV["Data flow and purpose registry diff"]
    INV --> LEG["Legal/privacy contract scope review if needed"]
    LEG --> CAT["Classification, field and recipient contract"]
    CAT --> SER["Synthetic serializer and egress tests"]
    SER --> IAM["Identity, tenant and endpoint enforcement"]
    IAM --> LIFE["Retry, retention, deletion and restore"]
    LIFE --> G{"Release gate"}
    G -- "Fail or unknown critical" --> X["Block or get scoped approval"]
    G -- "Approved and tested" --> D["Controlled enablement"]
    D --> MON["Monitor drift, new recipients and copies"]
~~~

### 43.3. Backward compatibility có privacy dimension

Một optional JSON field có thể không làm client crash nhưng vẫn khiến vendor nhận customer data thừa. Kiểm disclosure compatibility riêng với schema compatibility.

### 43.4. Policy config drift

Desired YAML không tự thay API grants. Runtime checks phải so actual feature toggles, OAuth tokens/scopes, webhook URLs, support access, logs/SDK capture và provider data paths.

### 43.5. Positive and negative gates

Test both allowed legitimate send and forbidden secondary processing. Một pipeline PASS vì mọi external call fail network không chứng minh feature còn hữu ích hoặc actual egress đã được kiểm đúng.

### 43.6. Provider-controlled controls

Không thể dùng CI để quan sát mọi internal training/log retention của vendor. Kiểm documented contract/config và assurance có scope, nêu điểm không kiểm được.

## 44. Runbook onboarding vendor theo purpose

### 44.1. Trước khi ký hoặc bật production

1. Mô tả business need và xem có thể giữ xử lý nội bộ không.
2. Phân vai parties theo từng processing activity.
3. Xác định lawful use/consent/notice khi áp dụng.
4. Lập purpose-to-field/record/tenant necessity matrix.
5. Liệt kê allowed/prohibited secondary uses.
6. Xác định provider features, subprocessors và onward recipients.
7. Đánh giá data location/transfer và access roles.
8. Làm rõ logs, support, AI/analytics và derivatives.
9. Ràng buộc retention, legal hold, return/delete và incident.
10. Đánh giá contract hierarchy, online terms và change notice.
11. Đặt contract owner, data owner, technical owner và review schedule.
12. Ghi gaps/unknowns và alternative architecture.

### 44.2. Trước khi gửi dữ liệu đầu tiên

1. Dùng synthetic sandbox/proof-of-concept.
2. Implement server-side policy grant theo purpose/feature/recipient.
3. Tạo typed DTO và explicit field allowlist.
4. Provision least-privilege workload identities.
5. Disable unapproved product features/training/log captures.
6. Validate actual serialized bytes và endpoint.
7. Test wrong tenant/fieldset/recipient/terms-expired.
8. Exercise failure/retry/DLQ/telemetry safe paths.
9. Thiết lập retention/deletion và provider support workflow.
10. Lưu evidence/config/policy versions và approval outcome.

### 44.3. Khi có UNKNOWN trọng yếu

Nếu vendor không cho biết dữ liệu customer content có được dùng để train AI hay không ở một feature nhạy cảm, không khởi động raw integration chỉ vì deadline. Có thể defer, tắt feature, dùng synthetic/minimal data, đổi provider hoặc risk decision đúng thẩm quyền nếu lawful và chấp nhận được.

### 44.4. Sau go-live

Theo dõi schema/feature/terms changes, new recipients, actual egress, subprocessor notices, purpose renewal, retention backlog, deletion requests và incidents. Contract management là hoạt động liên tục, không chỉ procurement một lần.

## 45. Runbook thay đổi mục đích và định kỳ rà hợp đồng

### 45.1. Tình huống kích hoạt

Một vendor đang gửi email transactional đề xuất bật analytics dashboard lấy full recipient profiles. Đây là secondary purpose, cần review, dù vendor/account không đổi.

### 45.2. Quy trình

1. Nhận change request hoặc vendor notice.
2. Xác định old/new purpose, data categories, actions, outputs.
3. Đối chiếu contract terms, role và legal requirements.
4. Đánh giá necessity, classification, recipient/subprocessor changes.
5. Đánh giá data subject notice/consent/rights khi cần.
6. Xem retention/deletion và copies lịch sử.
7. Quyết định approve, narrow, prohibit, defer hoặc vendor alternative.
8. Version signed schedules/purpose grants/technical policy.
9. Apply feature toggles, API schemas, IAM và egress gate.
10. Test negative/positive cases và actual sink activation.
11. Record effective time, owners, risk và review due.
12. Monitor legacy flows; chặn new use trước khi approval có hiệu lực.

### 45.3. Không tự áp terms hồi tố

Nếu vendor update website hôm nay, không suy customer data đã nhận năm trước tự được dùng theo purpose mới. Review contractual change mechanism, effective dates và applicable legal conditions.

### 45.4. Gia hạn không phải auto allow all

Trong renewal, kiểm sản phẩm đã đổi tính năng, AI/subprocessors, logs, retained data, exit terms và data subject scope. Chỉ gia hạn approved processing theo bản đã được review.

### 45.5. Khi purpose không còn

Stop new ingestion, revoke unused credentials, process pending queues, return/delete eligible copies và báo outcomes/unknowns. Không chỉ đổi purposeActive=false trên dashboard.

## 46. Runbook offboarding: kết thúc purpose và xử lý các bản sao

### 46.1. Hai mục tiêu khác nhau

**Portability/return** bảo đảm dữ liệu khách hàng còn cần được chuyển về hoặc sang hệ thống mới theo scope được phép.

**Deletion/restriction** bảo đảm dữ liệu không còn cần cho purpose cũ không tiếp tục được sử dụng; xử lý provider/subprocessor/recipient copies trong giới hạn đã thỏa thuận và nghĩa vụ hợp lệ.

Một thao tác “close tenant” có thể không hoàn thành cả hai.

### 46.2. Các bước

1. Xác định contract, purpose IDs, data owner và effective termination date.
2. Inventory provider features, processors/subprocessors và consumer-installed integrations.
3. Phân loại active data, outputs, logs, analytics, support artifacts, AI derivatives, backups và exports.
4. Xác định datasets còn phải return/export và format/tính toàn vẹn cần thiết.
5. Ngừng future ingestion, webhooks, scheduled exports và unapproved feature use.
6. Revoke OAuth/API grants, workload keys và user/vendor support access theo policy.
7. Kiểm pending retries, DLQ, delayed jobs và caches.
8. Gửi authorized scoped deletion/return requests; lưu provider response refs.
9. Đối soát contracted subprocessor and external recipient obligations.
10. Bảo toàn phần evidence có valid legal hold; chặn ordinary use.
11. Thực hiện active read-path checks hoặc provider attestation phù hợp.
12. Báo retention residual, deletion level và UNKNOWN paths; không tuyên bố all-byte erasure khi chưa chứng minh.
13. Lưu minimal audit evidence và review closure với data/vendor/legal/technical owners.

### 46.3. Không xóa trước khi có export đủ dùng

Nếu migrate sang provider khác, xác minh active records, attachments, metadata, schema và access rights trên đích mới trước irrevocable deletion theo approved plan. Nhưng đừng để “có thể còn cần sau này” thành lý do giữ raw vĩnh viễn.

### 46.4. Subprocessor và independent recipient cần tách

Nếu subprocessor thuộc chuỗi dịch vụ của vendor, vendor có nghĩa vụ flow-down theo hợp đồng. Nếu marketplace app là recipient do khách hàng ký trực tiếp, có thể cần deletion process độc lập; không giả một API gọi vendor chính có thể xóa dữ liệu ở tất cả recipients.

### 46.5. Restoration và retained copies

Backup hợp lệ có thể phục hồi old data; recovery gate phải reconcile current restrictions/credentials/consent state trước serving. Offline exports có thể không thu hồi được từ bên nhận trước đó; report giới hạn thực.

### 46.6. Closure evidence

~~~text
providerReference: DEMO_NOTIFICATION_VENDOR
contractVersion: DEMO_CONTRACT_V2
purposeReferences: [ORDER_STATUS_NOTICE]
futureEgress: BLOCKED_OBSERVED
apiCredentials: REVOKED_OBSERVED
activeTenantData: PROVIDER_ACKNOWLEDGED
retryAndDLQ: VERIFIED_IN_TEST_SCOPE
backupResidual: CONTRACT_POLICY_WINDOW
marketplaceExports: UNVERIFIED_EXTERNAL
legalHold: NONE_IN_REVIEWED_SCOPE
closureOutcome: PARTIAL_WITH_DOCUMENTED_RESIDUAL
~~~

Đây là tình huống giả; những nhãn như VERIFIED phải dựa evidence thật cho từng boundary.

## 47. Incident response: xử lý dữ liệu ngoài purpose

### 47.1. Các tín hiệu

- Partner nhận full customer list thay vì một order status.
- Provider sử dụng content cho AI training ngoài approval.
- Marketing enrichment chạy trên data transactional.
- SDK cập nhật bật session replay/recording.
- Vendor support ticket nhận SQL dump có secrets.
- New subprocessor xử lý category chưa duyệt.
- API fallback gửi dữ liệu tới endpoint ở ngoài approved region.
- Terms thay đổi nhưng feature tự bật trước legal review.
- Logs/metrics có raw contact fields ngoài purpose.
- Retention hết hạn nhưng analytics/AI embeddings còn sử dụng.
- Deleted subject records vẫn xuất hiện trong external reports.
- Một actor nội bộ xuất data cho vendor khi không có authority.

### 47.2. Containment

1. **Khoanh vùng hoạt động:** processing purpose nào, dữ liệu gì, feature nào, từ khi nào, recipients nào.
2. **Ngừng mở rộng exposure:** disable feature, restrict API/queue/webhook egress và revoke unnecessary grants khi an toàn cho hệ thống.
3. **Bảo vệ credentials:** nếu tokens lộ, rotate/revoke và kiểm usage logs.
4. **Inventory bản sao:** provider primary, caches, logs, support, training/eval artifacts, subprocessors, external exports, backups.
5. **Tập hợp evidence tối thiểu:** purpose schedule, feature settings, actual egress decisions, timestamps và safe references; không tải thêm raw data vào incident tickets.
6. **Xác định confirmed vs suspected use:** không khẳng định vendor train model chỉ từ việc AI feature tồn tại; cũng không coi provider phủ nhận chung là đủ nếu evidence mâu thuẫn.
7. **Thông báo/escalate:** privacy/legal/security/business owners và provider contacts xác định obligations và communications theo khuôn khổ áp dụng.
8. **Yêu cầu khắc phục:** stop unauthorized use, deletion/restriction của copies, explanation of training/use và internal controls theo capability/contract.
9. **Sửa nguồn gốc:** field allowlist, role/tenant policy, feature toggle, approval workflow, contract gap hoặc egress routing.
10. **Kiểm thử bằng synthetic markers**, cả primary và failure paths, rồi controlled re-enable theo approval.
11. **Báo residual:** outputs/bản sao không thể xác minh, preservation, backups và downstream recipients.

### 47.3. Không biến điều tra thành secondary data leak

Một full export để chứng minh “provider đã dùng sai” có thể tạo thêm bản sao trái quyền. Dùng audit metadata và protected incident evidence; raw chỉ khi thật cần, có authority và retention.

### 47.4. Một lỗi kỹ thuật có thể thành vi phạm purpose

Một gateway gửi raw email vì serializer tự bao hết entity dù vendor không cố ý dùng email. Vẫn cần ghi nhận unauthorized disclosure và khắc phục, không đổ hết trách nhiệm cho hợp đồng “không được sử dụng”.

### 47.5. Sau sự cố

Thêm regression cases, owner, timeline, approval check, DPA/terms clarification nếu cần, và test data lifecycle/restore. Không chỉ thêm câu “vendor phải tuân thủ hợp đồng” vào policy mà không sửa egress.

## 48. Case study: Order Platform và ba bên thứ ba

### 48.1. Kiến trúc tình huống

Một Order Platform đa tenant dùng:
- **Provider A:** gửi email trạng thái đơn.
- **Provider B:** quản lý support tickets.
- **Provider C:** phân tích doanh thu.
- **Optional AI feature:** tóm tắt ticket được tích hợp vào B.
- **Delivery partner D:** nhận thông tin đơn đang được giao.
- **Cloud log provider E:** lưu telemetry và error traces.

Các tên, dataset và cấu hình đều là **synthetic case study**, không mô tả điều khoản hiện tại của bất kỳ công ty nào.

### 48.2. Data source

~~~text
Customer:
  customerRef, email, phone, address, preferences

Order:
  orderRef, tenantRef, customerRef, status, productGroup,
  amount, paymentProviderToken

Support:
  ticketRef, assignedAgent, text, attachment

Delivery:
  deliveryRef, orderRef, assignedPartner, stopRef

Audit:
  actorRef, action, outcome, policyVersion, eventTime
~~~

### 48.3. Mục đích cần thỏa thuận

| Provider | Permitted purpose giả định | Data scope | Thường không cần |
|---|---|---|---|
| A | Transactional order notice | Approved channel, template, status | History, payment token |
| B | Support case resolution | Assigned ticket, approved context | Full tenant DB |
| C | Revenue KPI reporting | Aggregates, approved dimensions | Raw email/address |
| D | Assigned shipment fulfillment | Active assignment + scoped stop/contact | Fraud notes, unrelated orders |
| E | Security/operability | Minimal safe telemetry | Full request body/secrets |
| AI of B | Ticket summary for assigned agent | Authorized short excerpts | Unrelated cases/training corpus |

### 48.4. Vấn đề ban đầu

- Tất cả vendors được duyệt bằng flag vendorApproved=true.
- A được gửi full CustomerEntity khi chỉ cần notify.
- B có quyền export all customers cho debug case.
- C nhận raw contacts và order history để tính counts.
- D nhận message cả khi delivery assignment đã đổi.
- E ghi bearer tokens và JSON body trong APM traces.
- Optional AI feature của B có terms product improvement khác, không được review.
- Contract A cho phép “improve services” chung chung, nhưng không nêu raw data/AI.
- Mỗi vendor giữ logs/backups theo lifecycle khác.
- Khi customer yêu cầu deletion, đội chỉ xóa primary orders, không đụng vendor copies.

### 48.5. Purpose-bound design

~~~mermaid
flowchart TD
    O["Verified order/ticket state"] --> P["Purpose and recipient policy registry"]
    P --> M["Minimum field projection"]
    M --> A["Provider A: transactional notice"]
    M --> B["Provider B: assigned case"]
    M --> C["Provider C: approved aggregate"]
    M --> D["Partner D: active shipment"]
    M --> E["Provider E: safe telemetry"]
    B --> AI{"Optional AI feature separately approved?"}
    AI -- "No" --> X["No raw content transfer to AI"]
    AI -- "Yes" --> S["Scoped summary inference and lifecycle"]
    A --> L["Provider copy, retention and evidence"]
    B --> L
    C --> L
    D --> L
    E --> L
    S --> L
~~~

### 48.6. Điều khoản với A

Cho phép gửi transactional messages theo approved fields, bounded delivery retries và minimal security/operational records theo schedule. Không tự cho phép ad targeting, sale, cross-customer enrichment hay model training trên customer content nếu chưa có authorization riêng.

### 48.7. Điều khoản với B và optional AI

Support purpose chỉ bao gồm case workflow được duyệt. Nếu bật AI summary, xác minh service feature, provider/model recipients, input excerpts, output copies, telemetry, retention và các training/eval rights. **AI inference không tự nghĩa được train**.

### 48.8. Điều khoản với C

KPI purpose chỉ cần counts/totals theo time bucket/product group đã approved. Tính aggregate trong trusted environment trước chuyển; kiểm small-group inference. Không gửi contact fields cho tiện join.

### 48.9. Quyền của D

Partner được nhận address/contact theo active delivery assignment và scope đã approved. Gửi delayed webhook cần recheck current partner, không gửi raw data theo stale event.

### 48.10. Telemetry E

Logger bỏ Authorization header và full customer JSON; giữ safe requestRef, service errorCode và approved metrics. Nếu case forensic cần raw, sử dụng protected case workflow có authority/expiry riêng.

### 48.11. Change request

Product team muốn thêm “AI analysis of all tickets” bằng setting trên B. Purpose registry không có grant; feature bị hoãn. Legal/privacy/data owner đánh giá terms, recipients, source fields, opt-in/contract và retention trước khi bật.

### 48.12. Deletion/retention

Khi customer request được phê duyệt, authoritative platform restricts appropriate uses, cập nhật vendor A/B/C/D/E theo data flow, xử lý pending jobs, indexes/AI outputs và per-target evidence; backups/holds có ngoại lệ được ghi đúng.

### 48.13. Review expected evidence

~~~text
Provider A:
  approved purpose + fieldset + send tests

Provider B:
  assigned case policy + support access trace

Provider C:
  source aggregate, no raw contact fields

Partner D:
  actual recipient/assignment test

Provider E:
  safe SDK/log capture test

AI feature:
  separate contract/feature approval or disabled

Lifecycle:
  delete/return targets, outcomes and residual copies
~~~

### 48.14. Kết quả

Việc ký hợp đồng không giải quyết mọi vấn đề: cần một approved-purpose catalog, typed egress projections, vendor feature gates và runtime monitoring. Ngược lại, code tốt không thay thế valid terms/roles/legal review.

## 49. Sai lầm thường gặp về purpose trong hợp đồng

| Sai lầm | Rủi ro | Cách khắc phục |
|---|---|---|
| Hợp đồng nói “phục vụ dịch vụ” là đủ | Không rõ feature/fields | Purpose schedule |
| NDA đủ thay data minimization | Vendor nhận quá nhiều data | Necessity matrix |
| VendorApproved=true cho mọi feature | Secondary purpose creep | Feature/purpose grants |
| DPA ký là mọi hoạt động hợp pháp | Legal basis/role chưa xét | Activity-specific legal review |
| Processor label quyết định mọi use | Actual role khác | Phân tích purposes/means |
| Contract chung cho tất cả subprocessors | Onward chain thiếu visibility | Flow-down and registry |
| Location được duyệt nghĩa purpose hợp lệ | Hai vấn đề độc lập | Transfer + purpose controls |
| TLS/encryption làm data sharing đúng | Sai recipient vẫn nhận bytes | Egress authorization |
| Email address đã trong CRM nên có thể gửi vendor bất kỳ | Purpose creep | Per-recipient approval |
| Mask email nghĩa vendor được train AI | Secondary use chưa duyệt | Separate training permission |
| Hash customerId nghĩa anonymous | Linkability | Re-identification review |
| Aggregate luôn public | Small-group inference | Disclosure checks |
| “Product improvement” luôn là telemetry tối thiểu | Có thể training/profiling | Split subpurposes |
| Provider chắc chắn train/không train | Thiếu evidence | Terms/config per feature |
| SaaS toggle = valid written instruction | Có thể vượt signed schedule | Change gate |
| Online terms đổi tự có hiệu lực cho mọi xử lý | Precedence/effective dates chưa rõ | Legal review/versioning |
| Hợp đồng cấm log nên không cần test | SDK có thể log raw | Failure-path egress test |
| Provider “delete” nghĩa physical erase | Backup/log residual | Evidence levels |
| Chỉ chấm dứt subscription là đã xóa | Exports/subprocessors còn | Offboarding inventory |
| API key revoke xóa historical exports | Copies vẫn tồn tại | Downstream lifecycle |
| Support case tạo quyền full DB | Vượt necessity | Sanitized reproduction |
| Có incident nên lưu mọi raw data | Over-retention | Case-scoped hold |
| Technical field allowlist tự xác nhận legal basis | Different responsibility | Legal/data owner decision |
| New field backward compatible = allowed disclosure | Schema drift | Purpose-to-field review |
| Trial vendor coi như enterprise contract | Terms/regions khác | Plan-specific verification |
| One vendor audit report chứng minh mọi feature | Scope có hạn | Feature/period evidence |
| “No leak seen” vì test sink tắt | False PASS | Activation checks |
| Không có raw IDs nghĩa report vô danh | Correlation/inference | Derived-data review |
| Business owner tự ký exception cho hoạt động trái luật | Invalid approval | Authority/legal gate |
| Security review chỉ một lần | Terms/features drift | Continuous monitoring |
| Customer delete xong ở DB là kết thúc | Vendor copies vẫn còn | Per-target cleanup |
| AI output không lưu nên không có copy | Provider/log/cache có thể còn | Actual copy graph |
| Chỉ kiểm final HTTP success | Logs/retries có raw | Inspect all egress paths |

## 50. Bài tập thực hành: viết purpose schedule và enforcement cho ba vendor

**Tình huống:** Một Spring Boot commerce application có Customers, Orders, SupportTickets, DeliveryAssignments và PaymentReferences. Doanh nghiệp sắp kết nối Notification SaaS, CRM SaaS, Analytics Provider và optional AI assistant. Trong hợp đồng CRM có câu “We may improve services using data collected through the platform”.

### 50.1. Nhiệm vụ

1. Định nghĩa business purposes cho từng vendor feature.
2. Phân biệt controller/processor roles theo activity, không chỉ tên vendor.
3. Lập necessity matrix cho email, phone, address, payment secret, order status và ticket note.
4. Tách processing actions: receive, store, analyze, derive, export, train và delete.
5. Viết permitted-purpose và prohibited-use schedule cho Notification SaaS.
6. Chỉ ra điểm mơ hồ trong câu “improve services” của CRM.
7. Đề xuất câu hỏi vendor về AI training/evaluation, human support và logs.
8. Phân biệt subprocessor và marketplace app do khách hàng chọn.
9. Đề xuất versioning giữa DPA/SOW/online terms.
10. Thiết kế purpose registry và runtime feature grant.
11. Viết minimal DTO và current-purpose check trước external API call.
12. Thiết kế CDC/event projection để Analytics không nhận raw contacts.
13. Tạo test khi source schema thêm customerTaxId.
14. Tạo test vendor SDK ghi raw Authorization header.
15. Thiết kế webhook recipient allowlist cho Delivery partner.
16. Mô tả behavior khi pending send sau consent/assignment revoke.
17. Tách retention cho active data, retry, support logs và backups.
18. Mô tả deletion/offboarding với provider/subprocessors/exports.
19. Viết incident runbook nếu CRM dùng support notes cho AI training ngoài approval.
20. Đề xuất evidence/metrics và nêu những điều không thể quan sát trực tiếp.

### 50.2. Gợi ý lời giải

~~~text
Feature: TRANSACTIONAL_ORDER_NOTICE
Purpose: notify verified customer about assigned order status
Data: approved channelRef, orderRef, status, templateRef
Prohibited by default:
  marketing data brokerage
  cross-customer profiling
  training on raw customer notification content
Recipient: approved transactional provider feature
Contract schedule: explicit purpose, operations, support logs
Technical:
  trusted policy grant + minimal DTO
  endpoint allowlist + actual outbound payload test
  safe logs, bounded retries and retention
  stop pending sends if current eligibility forbids them
Evidence:
  purpose/version, fieldset, recipient, transfer outcome
Lifecycle:
  provider active/backup/support and downstream copies
~~~

### 50.3. Tiêu chí nghiệm thu

- Có một purpose ID rõ cho mỗi feature/recipient.
- Các permitted/prohibited activities không mơ hồ.
- Mô tả role/legal requirements dưới dạng vấn đề cần xác minh, không tự bịa điều luật.
- Không gửi fields vượt necessity từ source.
- Không coi signed agreement là quyền runtime READ_ALL.
- Có change/version gate cho AI/analytics/subprocessors.
- Có negative/positive tests và actual egress observation.
- Retention/deletion reports phân biệt outcomes, backups và unknown.
- Có case study và decision khi vendor không đáp ứng yêu cầu.

## 51. Checklist triển khai Purpose trong hợp đồng

- [ ] Business purpose của mỗi third-party data flow được nêu rõ.
- [ ] Provider/service feature và owners đã xác định.
- [ ] Vai trò của các bên được phân tích theo từng processing activity.
- [ ] Hợp đồng và cơ sở xử lý/phạm vi quyền được review khi áp dụng.
- [ ] Purpose khác legal basis, consent, IAM và retention được phân biệt.
- [ ] Có processing purpose schedule phiên bản hóa và effective dates.
- [ ] Approved data categories và fields được liệt kê.
- [ ] Tenant/record/relationship scope và recipients cụ thể.
- [ ] Permitted processing actions khác prohibited actions.
- [ ] Mục đích phụ như AI training/eval, product analytics, ads có review riêng.
- [ ] Không suy tính năng vendor approved là mọi feature được approved.
- [ ] Subprocessors và independent recipients được phân biệt.
- [ ] Onward sharing và contract flow-down được đánh giá.
- [ ] Data residency/transfer khác mục đích được kiểm riêng.
- [ ] Support human access và diagnostic uploads có scope.
- [ ] Security telemetry và request logging có data minimization.
- [ ] Retention anchors và legitimate exceptions được định nghĩa.
- [ ] Backup/DR/caches/logs/derived outputs trong inventory.
- [ ] Return/deletion process có capability/evidence scope.
- [ ] Legal holds không trở thành ordinary-use permission.
- [ ] Offboarding đánh giá provider, subprocessor, marketplace exports.
- [ ] Contract precedence giữa MSA/DPA/SOW/terms được review.
- [ ] Online terms changes có owner, version và review trigger.
- [ ] New purpose/feature không tự active trước required approvals.
- [ ] Purpose registry gắn với current approved terms.
- [ ] Server không tin client-provided purpose=ADMIN hoặc approval=true.
- [ ] API/SDK chỉ gửi typed minimal projection.
- [ ] Schema drift/new sensitive fields bị chặn hoặc review.
- [ ] Body, headers, URL, trace baggage và error logs được kiểm.
- [ ] OAuth/IAM scope phù hợp workload và environment.
- [ ] External endpoints/webhook recipients nằm trong allowlist.
- [ ] Broker/CDC fan-out không đưa raw dữ liệu ngoài audience scope.
- [ ] Pending jobs/retries/DLQ tuân current-purpose rules.
- [ ] Test data synthetic-first và không dùng real secrets.
- [ ] Có contract/egress test cả success và failure path.
- [ ] Có sink activation tránh false PASS khi không phát dữ liệu.
- [ ] Positive test xác nhận approved workflow vẫn hoạt động.
- [ ] CI kích hoạt review khi terms, features, data schemas thay.
- [ ] Runtime monitoring so desired policy với effective settings.
- [ ] Audit evidence không chứa full customer payload.
- [ ] Reporting phân biệt CONTRACTED/CONFIGURED/TRANSFERRED/ATTESTED.
- [ ] Không claim universal physical deletion từ API DELETE.
- [ ] Contract exceptions có owner, hạn và authority.
- [ ] Các chỗ UNKNOWN được ghi, không tự ghi NONE.
- [ ] Incident runbook bao gồm secondary use và downstream recipients.
- [ ] Vendor không đủ đáp ứng purpose được giảm data, đàm phán hoặc thay.
- [ ] Không coi việc viết bài là vòng QA chuyên môn/kiểm định pháp lý.

## 52. Tổng kết

**Purpose trong hợp đồng** là công cụ chuyển nhu cầu nghiệp vụ và nghĩa vụ bảo vệ dữ liệu thành **phạm vi sử dụng có thể thỏa thuận, thực thi và kiểm chứng** khi dữ liệu được chia sẻ với bên thứ ba. Một điều khoản purpose tốt phải gắn với dịch vụ/tính năng, hoạt động xử lý, loại dữ liệu/fieldset, chủ thể/tenant/resource, recipients, exceptions và lifecycle; không chỉ là một câu tổng quát “for service improvement”.

Mười điểm cần nhớ:

1. **Gọi đúng mục đích.** Phân biệt transactional service, support, telemetry, analytics, marketing, enrichment và AI training/evaluation.
2. **Không đánh đồng purpose với legal basis hoặc consent.** Hợp đồng và quyền xử lý hợp pháp cần được xem theo vai trò/hoạt động cụ thể.
3. **Tối thiểu hóa tại nguồn.** Chỉ chuyển fields/records thực sự cần cho vendor feature đã được phê duyệt.
4. **Vạch rõ permitted và prohibited uses.** Data availability và ownership không tạo quyền dùng lại cho mọi mục đích.
5. **Kiểm chuỗi recipient.** Subprocessors, marketplace apps, support operators và external AI providers có ranh giới trách nhiệm khác nhau.
6. **Quản secondary use.** “Improve services”, aggregate benchmarking, profiling và training cần definitions, scope và review theo rủi ro.
7. **Ràng buộc retention, return và deletion.** Active content, logs, retry, backups, outputs và downloaded copies có lifecycle khác nhau.
8. **Version hóa và kiểm change.** Điều khoản online, settings, fields, regions và subprocessors có thể thay đổi purpose scope.
9. **Enforce ở runtime.** Contract registry, IAM, source-side projection, endpoint gates, current eligibility và tests giúp ngăn disclosure trước egress.
10. **Báo đúng bằng chứng.** Contracted, configured, authorized, transferred, provider-attested và deleted-with-scope không phải cùng một trạng thái.

**Ghi nhớ:** Trước khi cho third party nhận dữ liệu, đừng chỉ hỏi **“chúng ta đã ký hợp đồng chưa?”**. Hãy hỏi **“hợp đồng cho phép hoạt động xử lý nào, đối với những trường/đối tượng nào, dưới vai trò và căn cứ nào, bên nhận tiếp theo là ai, dữ liệu còn ở đâu sau khi mục đích kết thúc, và hệ thống đã chứng minh đúng phạm vi đó chưa?”**. Trả lời được các câu hỏi này đòi hỏi **purpose inventory, schedule rõ ràng, technical minimization, recipient/contract change governance, lifecycle và evidence**, không chỉ một checkbox đã chấp thuận điều khoản dịch vụ.
