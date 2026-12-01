# Unlabeled data: giám sát và xử lý dữ liệu chưa được gắn nhãn

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **unlabeled data** và phân biệt dữ liệu chưa được gắn nhãn với nhãn UNKNOWN, UNCLASSIFIED, nhãn bị thất lạc, dữ liệu được miễn gắn nhãn có phê duyệt và dữ liệu đã được phân loại PUBLIC.
2. Xây dựng quy trình giám sát liên tục để phát hiện **data assets, database columns, object files, API fields, message payloads, logs, backups, exports và derived datasets** thiếu classification/purpose/owner metadata.
3. Định nghĩa **tập tài sản phải được gắn nhãn** làm mẫu số đo coverage, tránh báo tỷ lệ 100% khi nguồn chưa inventory vẫn bị bỏ sót.
4. Áp dụng kiểm tra tại **ingestion, schema registry, CI/CD, runtime, catalog reconciliation và scheduled scans** nhằm bắt kịp field mới, asset mới, nhãn hết hiệu lực và nhãn mất qua pipeline.
5. Thiết kế kết hợp **metadata-based checks, schema/lineage analysis, content detection giới hạn, sampling có bảo vệ và human review**; hiểu false positives/false negatives.
6. Phân luồng theo **risk, exposure, ownership, data category, destination và business criticality**, chọn deny, quarantine, restricted handling hoặc exception có hạn theo policy.
7. Tạo quy trình **triage → assign owner → classify → approve → propagate → validate → close**, có audit evidence tối thiểu và SLA cụ thể theo độ rủi ro.
8. Thiết kế kiểm soát **data minimization, masking, retention, deletion, access restriction** cho dữ liệu đang UNKNOWN nhằm tránh lan rộng trước khi nhãn được xác nhận.
9. Dùng SQL, YAML, Spring Boot-style pseudocode, Mermaid và Gherkin để mô tả hệ thống giám sát unlabeled data có thể kiểm thử.
10. Đánh giá alerts/metrics theo denominator, độ trễ phát hiện, mức độ tái diễn và hiệu quả remediation; báo cáo rõ phần chưa thể quan sát.

> **Nguyên tắc cốt lõi:** **Thiếu nhãn không đồng nghĩa dữ liệu công khai hoặc vô hại.** Monitoring phải nhận diện những dữ liệu chưa có quyết định phân loại đáng tin cậy, ngăn chúng được đối xử như PUBLIC chỉ vì metadata trống và thúc đẩy owner gắn nhãn đúng với mục đích sử dụng và vòng đời dữ liệu.

Bài thuộc chương **Monitoring** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ; kết hợp masking, hạn chế thu thập, retention, deletion và bảo vệ log, bản sao, dữ liệu thử nghiệm suốt vòng đời.

**Giới hạn:** Các nhãn, SLA, tiêu chí ưu tiên, đoạn SQL/YAML/Java và quy trình dưới đây là ví dụ đào tạo. Không tự suy một ngưỡng rủi ro, nhãn hoặc thời hạn là chuẩn pháp lý chung. Khả năng scan nội dung, gắn nhãn tự động và đọc metadata tùy hệ thống, provider, quyền truy cập và chính sách tổ chức.

## 1. Unlabeled data là gì?

**Unlabeled data** là dữ liệu hoặc tài sản dữ liệu đáng lẽ phải có **nhãn phân loại** theo chính sách nhưng hiện không có nhãn hợp lệ, có nhãn chưa được xác nhận hoặc không thể chứng minh nhãn còn áp dụng cho dữ liệu thực tế.

Ví dụ:
- Bảng **orders_v2** có cột **customer_tax_id** mới nhưng catalog không có classification.
- Object storage có file CSV do job export tạo, nhưng không có sensitivity label.
- Message **ORDER_UPDATED** được mở rộng bằng JSON metadata tùy ý chưa đăng ký fieldset.
- Logs chứa raw request body không có classification/retention owner.
- Test dataset được gắn tag TEST nhưng thực chất lấy từ production chưa được sanitized.
- Search index, embedding hoặc warehouse table phát sinh từ restricted source mà mất provenance.

### 1.1. Thiếu nhãn khác nhãn không nhạy cảm

Một trường email thiếu nhãn không phải PUBLIC; đó là **chưa có kết luận được phê duyệt**. Ngược lại, một tập aggregate có thể được gắn PUBLIC sau review disclosure/field/recipient hợp lệ, nhưng vẫn phải có evidence về quyết định đó.

### 1.2. Nhãn không chỉ là màu trên giao diện

Nhãn có thể tác động đến access, masking, DLP, export restrictions, retention, monitoring, consent/purpose, backup handling và incident severity. Một label sai hoặc rỗng có thể khiến cả chuỗi kiểm soát chọn chế độ quá lỏng.

### 1.3. Thuật ngữ “unlabeled” có nhiều loại

Một asset có thể không có nhãn vì chưa ai phát hiện, vì service catalog không đồng bộ, vì pipeline làm mất metadata, hoặc vì policy chưa xác định loại dữ liệu mới. Triaging khác nhau, dù nguyên tắc không tự PUBLIC vẫn giống nhau.

### 1.4. Mục tiêu không phải gắn nhãn tùy ý để đạt KPI

Nếu team áp INTERNAL cho tất cả cột mới chỉ để xóa cảnh báo, coverage tăng nhưng bảo vệ có thể tệ hơn. Cần **classification đúng theo nội dung/purpose/risk và người có thẩm quyền xác nhận**.

## 2. Phân biệt unlabeled, unknown, unclassified và mislabeled

| Trạng thái | Ý nghĩa | Hành động mặc định |
|---|---|---|
| UNLABELED | Metadata nhãn bị thiếu ở asset có yêu cầu nhãn | Tạo finding, kiểm scope |
| UNKNOWN | Chưa đủ bằng chứng quyết định data class | Restrict/review theo risk |
| UNCLASSIFIED | Chưa hoàn tất quy trình phân loại | Gắn owner và deadline |
| PENDING_REVIEW | Detector/candidate có nhưng chưa duyệt | Không coi candidate là authoritative |
| LABEL_STALE | Nhãn hiện có nhưng schema/purpose thay đổi | Reevaluate và kiểm data lineage |
| LABEL_LOST | Source có nhãn, derived copy không preserve | Sửa propagation, backfill metadata |
| MISLABELED | Nhãn không đúng so với evidence/policy | Correct + impact assessment |
| EXEMPT_APPROVED | Tạm/đặc biệt không cần nhãn theo phạm vi có duyệt | Track exception và review date |
| PUBLIC_APPROVED | Đã xác nhận có thể public trong scope | Cho phép theo policy, không vô hạn |
| RESTRICTED_CONFIRMED | Đã được xác nhận thuộc loại nhạy cảm | Apply controls tương ứng |

### 2.1. Một trường nullable label chưa đủ ngữ nghĩa

Trong database, label=NULL có thể là “chưa phân loại”, “pipeline lỗi đồng bộ”, “không áp dụng” hoặc “record catalog cũ”. Model hóa **status + reason + source + policy version** để không suy sai.

### 2.2. EXEMPT không tự là PUBLIC

Một health-check metric không mang data subject có thể được miễn một số yêu cầu ở cấp field theo policy, nhưng vẫn có owner, scope và không được thêm PII ngoài mục đích. Exemption có hạn và điều kiện, không phải lối bỏ qua classification.

### 2.3. Candidate label từ detector khác approved label

Regex thấy email có thể gợi ý RESTRICTED_PERSONAL, nhưng detection false positive/negative; cần cơ chế rule/high-confidence auto-labeling có authority hoặc review theo policy. Không thay nhãn chính thức bằng kết quả classifier chưa kiểm chứng.

### 2.4. Khi nghi dữ liệu đã bị mislabel

Nếu cột được gắn PUBLIC mà sample/schema cho thấy chứa secrets, vấn đề có thể nghiêm trọng hơn UNLABELED: kiểm tra data đã export hoặc truy cập dưới nhãn PUBLIC trong quá khứ, không chỉ sửa tag hiện tại.

## 3. Vì sao unlabeled data quan trọng trong bảo vệ dữ liệu?

### 3.1. Không có nhãn → áp policy không chính xác

Một engine DLP hoặc exporter chỉ chặn dữ liệu label=RESTRICTED có thể vô tình cho data thiếu nhãn đi qua nếu logic dùng “not restricted” tương đương “public”. Đây là **fail-open do missing metadata**.

### 3.2. Nhãn thường là đầu vào của nhiều quyết định

~~~mermaid
flowchart TD
    A["Data asset and classification metadata"] --> B["Access and field masking"]
    A --> C["Purpose and external sharing"]
    A --> D["Retention and deletion lifecycle"]
    A --> E["Test-data sanitization"]
    A --> F["Logging, backup and analytics controls"]
    A --> G["Incident severity and monitoring"]
    U["Missing or stale label"] --> R["Unknown-risk handling and owner review"]
    R --> A
~~~

### 3.3. Một label trống có thể tạo quá nhiều bản sao

ETL dựa trên nhãn để chọn trường được chia sẻ có thể copy raw contact vào warehouse. Từ warehouse, dữ liệu tiếp tục thành BI report, CSV export, search index, embedding hoặc partner API call. Monitoring phải nhận diện **nguồn và bản dẫn xuất**, không chỉ sửa một cell trong catalog.

### 3.4. Availability không thay privacy

Nếu label service lỗi, ứng dụng có thể phải tiếp tục các hoạt động thiết yếu đã được duyệt; nhưng không nên tự mở broad export/raw logging để giữ uptime. Thiết kế safe fallback theo data category/action, có xét business continuity.

### 3.5. Không chỉ security

Unlabeled data còn gây khó cho data ownership, retention, deletion, audit, incident response, analytics semantics và data quality. Giám sát nên có data governance, engineering và business owner cùng tham gia.

## 4. Định nghĩa phạm vi và đơn vị đo

### 4.1. Asset, field và copy là những đơn vị khác nhau

~~~text
Asset: customers database table
Field: customers.email
Copy: analytics.raw_customers_extract
Record subset: tenant A records from recent window
Artifact: exports/orders_2026_01.csv
Event: ORDER_UPDATED schema v3
Derived dataset: vector index of support notes
~~~

Một bảng có asset-level label nhưng field mới chưa có label. Vì thế báo “table coverage 100%” chưa chứng minh **field coverage**.

### 4.2. Quy tắc applicability

Một policy có thể yêu cầu:
- Mọi physical/logical data asset có owner và asset classification.
- Mọi field chứa payload thực phải có classification hoặc exemption rõ.
- Mọi dataset mới có lineage tới source classes.
- Mọi external export có effective label và recipient policy.
- Mọi AI/analytics derived copy có classification riêng hoặc propagation rule.
- Mọi retention-controlled copy có lifecycle owner/label.

### 4.3. Denominator phải lấy từ inventory độc lập

Nếu chỉ scan 1.000 cột đã ghi trong catalog, rồi thấy 1.000 cột có label, kết luận 100% là sai khi production có 200 cột chưa inventoried. Cần **discover actual sources**, reconcile với catalog rồi mới tính coverage.

### 4.4. Multi-dimensional coverage

| Metric | Mẫu số | Lý do |
|---|---|---|
| Asset coverage | Tất cả in-scope assets phát hiện | Bắt database/file/topic còn thiếu |
| Field coverage | Tất cả fields in-scope theo schema | Bắt new columns |
| Copy coverage | Tất cả known copies/derived datasets | Bắt export/backup/index |
| Ownership coverage | Assets phải có owner | Có người chịu trách nhiệm |
| Current-label coverage | Assets với labels còn hợp lệ | Phát hiện nhãn stale |
| Verified-label coverage | Assets có nhãn đã review/tự động duyệt có authority | Không tính machine suggestions như confirmed |
| Purpose mapping coverage | Third-party datasets/flows cần purpose | Không chia sẻ thiếu căn cứ |
| Critical-source discovery coverage | Số nguồn dự kiến đã được kiểm | Đo blind spots |

### 4.5. Không gộp một con số thành chứng minh tuyệt đối

Coverage cao trong các nguồn quan sát được **không có nghĩa không có shadow datasets**. Luôn báo scope, inventory timestamp, connectors/regions và known inaccessible sources.

## 5. Taxonomy dữ liệu thiếu nhãn cần giám sát

| Nguồn | Unlabeled manifestation | Risk thường gặp |
|---|---|---|
| Relational DB | New column, JSONB field, temp table | PII/secret auto-export |
| NoSQL/document | Nested key, dynamic schema | Scanner bỏ sót fields |
| Object storage | CSV/JSON/parquet/PDF không metadata | Share/download không qua DLP |
| Data lake/warehouse | Raw landing table, derived view | Query/export broad |
| API | New response/request DTO field | Field creep |
| Message broker | Event schema/headers ngoài catalog | Consumer nhận raw |
| CDC/ETL | Before-image, staging/extract | Copy dữ liệu không cần |
| Logs/APM | Trace baggage, request payload | Centralized raw PII |
| Backups/snapshots | Data copies thiếu source labels | Restore/test disclosure |
| CI/test fixtures | Sample data không rõ provenance | Raw production trong test |
| Support tools | Ticket attachment, debug bundle | New recipient |
| Analytics/AI | Feature store, embeddings, summaries | Linkage/membership risk |
| Third-party SaaS | Uploaded dataset không có labels/purpose | Secondary use |
| User devices | Offline export/report | Khó theo dõi retention |
| Monitoring itself | Scanner samples/evidence | Tạo thêm bản sao nhạy cảm |

### 5.1. Dynamic schema là điểm mù

Một cột JSONB tên metadata có thể chứa email, location hoặc credential trong nested keys. Monitor không chỉ dựa schema names; cần approved schema registry hoặc secure format-aware detection phù hợp.

### 5.2. Unstructured data

Text notes, PDFs, scans, attachments và images có thể chứa thông tin nhạy cảm mà filename không mô tả. Scanning có giới hạn detection; unknown content cần review/segmentation thay vì auto PUBLIC.

### 5.3. Derived data

Một embedding không chứa email dạng rõ nhưng vẫn có thể mang semantic signal. Tên “derived” không phải lý do miễn classification. Gắn lineage và mức rủi ro sau transform.

### 5.4. Bản sao khó quan sát

Provider-managed backups, customer downloads hoặc external partner copies có thể không expose content/metadata. Ghi monitored boundary, contract/attestation và unknowns; không tự ghi “no unlabeled data” vì không quét được.

## 6. Data inventory và coverage baseline

### 6.1. Bắt đầu từ danh sách hệ thống được phê duyệt

~~~text
Systems:
  production databases
  analytics warehouse
  object buckets
  broker topics and schemas
  API repositories and route contracts
  log/telemetry destinations
  test and staging data stores
  managed backup/DR services
  third-party uploads and exports
~~~

Danh sách này được đưa vào monitoring plan theo data owners, không tự đồng nghĩa đã discover đủ mọi object.

### 6.2. Discovery và catalog reconciliation

~~~mermaid
flowchart LR
    A["Independent data-source discovery"] --> R["Reconcile actual assets with catalog"]
    C["Catalog labels, owners, purpose, policies"] --> R
    R --> U["Uncataloged or unlabeled findings"]
    R --> S["Stale/mismatched label findings"]
    U --> T["Risk triage and owner"]
    S --> T
    T --> V["Classification and enforcement"]
    V --> M["Verified closure and continuous recheck"]
~~~

### 6.3. Source connectors có giới hạn

Một database scanner dùng service account chỉ nhìn thấy schema trong namespace được cấp quyền. Ghi scopes/permissions, auth failures và last_success. Một báo cáo “zero unlabeled” khi scanner bị 403 phải là **monitoring failure**, không phải PASS.

### 6.4. Initial bootstrap

Lần quét đầu tiên có thể có nhiều phát hiện cũ. Phân loại theo exposure và business impact để xử lý ưu tiên, đồng thời theo dõi tốc độ tạo unlabeled assets mới.

### 6.5. Không biến inventory thành warehouse raw

Discovery nên thu metadata cần thiết (assetRef, field names, types, labels, owner), không sao nguyên payload vào registry. Content sampling chỉ khi thật cần và trong protected boundary.

## 7. Nguồn nhãn đáng tin cậy và thứ tự ưu tiên

### 7.1. Labels từ đâu?

- Owner-reviewed classification catalog.
- Approved schema contract hoặc field annotation.
- Governance/retention policy registry.
- Data lineage transformation policy.
- Provider object labels/tags nếu được quản trị đúng.
- Auto-classification engine có validation và approval policy.
- Temporary risk classification do incident/triage owner áp.

### 7.2. Không tin user-supplied label mù quáng

Một client có thể gửi x-data-classification=PUBLIC hoặc JSON metadata label=INTERNAL. Nếu field này không từ trusted authority, không được tự hạ sensitivity/egress controls.

### 7.3. Nhãn authoritative vs candidate

~~~text
Authoritative label:
  source = approved catalog or reviewed policy
  owner/reviewer = verified identity
  effectiveVersion = versioned and current

Candidate label:
  source = detector/heuristic/schema inference
  confidence = estimate, not proof
  status = PENDING_REVIEW or rule-approved auto-labeling
~~~

### 7.4. Thứ tự ưu tiên khi nguồn mâu thuẫn

Ví dụ metadata tag PUBLIC mâu thuẫn với classification catalog RESTRICTED. Không auto chọn PUBLIC vì tag mới hơn. Định nghĩa precedence và tạo conflict finding; áp **safe handling** cho tới khi resolve.

### 7.5. Không “sanitize” label history

Khi label bị sửa vì sai, cần giữ provenance và timestamp để điều tra các exports xảy ra dưới nhãn cũ. Audit history có quyền hẹp và retention theo policy, không giữ raw data vô hạn.

## 8. Ingestion-time gates: chặn trước khi phát sinh copies

### 8.1. Khi nguồn mới xuất hiện

Tạo dataset, topic, API response hoặc file mới phải có:
- Data owner.
- Business purpose.
- Data categories/fieldset nếu biết.
- Classification policy reference.
- Retention/lifecycle owner.
- Allowed recipients/environment.
- Unknown-field behavior.

### 8.2. Các lựa chọn thực thi

| Loại dữ liệu | Có nhãn hợp lệ | Thiếu nhãn/nhãn stale |
|---|---|---|
| Public static asset | Cho theo policy | Review/exemption trước public |
| Sensitive database field | Dùng controls theo label | Restrict access/export, owner review |
| External API payload | Publish minimal approved fields | Block/review unknown fields |
| Analytics raw feed | Approved transform | Quarantine/limit downstream |
| Recovery backup | Backup theo DR policy | Protect như source, log finding |
| Runtime operational event | Approved safe event | Controlled minimal fallback/defer |
| Test data | Synthetic/approved sanitized | Không copy production raw |

### 8.3. Không cứ thiếu label là drop hết production traffic

Một hệ thống có thể có availability obligations. Thiết kế **risk-based safe mode**: ví dụ cho phép trạng thái giao hàng không nhạy cảm đã approved nhưng chặn external raw dump, hoặc defer job chưa rõ nội dung. Quyết định phải do owner/policy duyệt, không do service tự chọn tùy ý.

### 8.4. Tách ingest và release

Có thể nhận dữ liệu vào **restricted quarantine** để xác định classification trong protected zone, nhưng không public/export downstream cho đến khi review. Quarantine cũng có retention, access, logs và deletion controls.

### 8.5. Gắn provenance tại nguồn

Nếu nhãn/purpose/owner được gắn sau khi đã xuất dữ liệu cho partner, monitoring chỉ phát hiện trễ. Ưu tiên check trước source ingestion, schema publish và egress khi có thể.

## 9. Schema drift và fields mới

### 9.1. Tình huống phổ biến

~~~text
V1 order event:
  orderRef, status

V2 order event:
  orderRef, status, customerTaxId
~~~

Consumer analytics đã approved cho V1. Nếu generic serializer chuyển cả V2, customerTaxId có thể tới ngoài scope dù không ai sửa phần mềm analytics.

### 9.2. Detection flow

~~~mermaid
flowchart TD
    N["New DB/API/event schema"] --> D["Diff against approved catalog"]
    D --> Q{"Every field classified and purpose-mapped?"}
    Q -- "Yes" --> V["Run contract and egress tests"]
    Q -- "No" --> F["Create UNLABELED_FIELD finding"]
    F --> O["Owner/classification review"]
    O --> P["Update allowed fields and labels"]
    P --> V
    V --> G{"Tests and approval pass?"}
    G -- "No" --> X["Block unsafe release"]
    G -- "Yes" --> A["Controlled deployment and monitoring"]
~~~

### 9.3. CI vs runtime

CI schema diff bắt field mới trong code, nhưng dynamic SQL/JSON payloads, manual SaaS uploads hoặc runtime feature flags có thể tạo trường không qua CI. Cần periodic/runtime discovery và effective checks.

### 9.4. Schema backward compatibility không đủ

Một field optional có thể không làm consumer lỗi, nhưng vẫn gửi dữ liệu nhạy cảm ngoài hợp đồng. Kiểm **privacy disclosure compatibility**, không chỉ parse/serialization compatibility.

### 9.5. Nested fields và wildcard paths

Rule chỉ kiểm top-level customer không phát hiện customer.metadata.taxId. Dùng path canonicalization và pattern reviews, tránh auto-label wildcard “metadata.* PUBLIC”.

### 9.6. Historical copies

Sau khi gắn nhãn cột mới RESTRICTED, phải xét các bản sao **đã xuất** trong khoảng label còn thiếu, không chỉ cập nhật future schema.

## 10. Phát hiện unlabeled data bằng metadata trước content

### 10.1. Metadata sources

- Information schema/data dictionary của database.
- Data catalog assets/field registry.
- Object storage tags/content type và paths.
- API/OpenAPI contract definitions khi có.
- Message schema registry.
- ETL job lineage và transformation manifests.
- Warehouse tables/views metadata.
- Logging pipeline field schemas.
- Data classification annotations.
- IAM/owner/reference metadata.

### 10.2. Nhận diện nhãn thiếu

Một detector có thể tìm:
- Asset có label NULL/empty.
- Asset có label value không thuộc taxonomy.
- Field không có mapping sau schema diff.
- Copy thiếu parent classification lineage.
- Label đã hết hiệu lực theo policyVersion.
- Field mới không có reviewed purpose.
- Source có RESTRICTED label nhưng target copy thiếu label.
- Invalid exemption/expired review.

### 10.3. Metadata detection không chứng minh content

Tên cột email_address gợi ý personal data; tên payload có thể chứa nhiều loại. Dùng metadata để phát hiện thiếu nhãn nhanh và có ít exposure, sau đó owner/secure scanner đánh giá nội dung cần thiết.

### 10.4. Quá nhiều false positives

Một cột example_email trong synthetic test fixture có thể có type string nhưng không chứa user thật. Đừng gắn production PII chắc chắn chỉ từ tên; yêu cầu provenance/asset environment và policy.

### 10.5. Quá nhiều false negatives

Một field blob hoặc commentText không có tên sensitive nhưng có thể chứa bank numbers, passport scans hoặc secrets. Kết hợp classification rules, content detection theo risk và lineage.

### 10.6. Thực thi least privilege

Metadata scanner không nhất thiết cần SELECT raw mọi row. Tách metadata-only discovery principal khỏi protected content-inspection worker, với approvals và safe sampling.

## 11. Content-aware detection: khi nào cần đọc dữ liệu?

### 11.1. Vì sao metadata-only chưa đủ?

Một field content TEXT có thể chứa support notes, identifiers hoặc credentials. Một CSV tên monthly-report có thể bao gồm employee salary, nhưng object tag vẫn INTERNAL. Khi metadata không đủ xác định, content inspection có thể hỗ trợ triage.

### 11.2. Nội dung scan phải có authority và purpose

Trước khi scan raw:
1. Xác minh tài sản và classification hiện tại.
2. Xác định scan purpose, approved service identity và môi trường.
3. Xem có thể dùng schema/lineage/format metadata trước không.
4. Nếu buộc sampling, giới hạn fields/rows/bytes.
5. Thực hiện trong vùng bảo vệ có logs/exports tối thiểu.
6. Chỉ trả **finding metadata/candidate class**, không đưa raw values vào ticket.

### 11.3. Các detector phổ biến

| Detector | Điểm mạnh | Hạn chế |
|---|---|---|
| Column-name heuristics | Rẻ, ít đụng raw | Tên mơ hồ, đổi tên |
| Type/format patterns | Nhận diện định dạng | False positives, obfuscation |
| Dictionary/NER | Tìm tên, địa danh, đối tượng | Sai ngữ cảnh, ngôn ngữ |
| Secret scanners | Tìm token/key patterns | Miss custom secrets/false alerts |
| Schema contracts | Kiểm đúng fieldset | Bỏ sót runtime dynamic payload |
| Lineage propagation | Ít phải đọc nội dung | Source label sai, transform thiếu |
| ML classifier | Xử lý text phức tạp | Không tất định, privacy/cost/risk |
| Human review | Đánh giá ngữ cảnh/purpose | Chậm, human exposure |
| Vendor DLP | Bao phủ nhiều data formats | Scope/detection/terms phải xác minh |

### 11.4. Không gửi raw sample tới model chưa được duyệt

Một classifier sử dụng LLM/API bên ngoài có thể tự tạo data transfer mới. Nếu dùng AI để phân loại, cần approved provider/purpose/retention, tối thiểu hóa input và bảo vệ outputs. Không gửi production PII chỉ để “test nhãn”.

### 11.5. Confidence chỉ là tín hiệu

Một classifier trả confidence=0.98 không đương nhiên nghĩa 98% xác suất đúng theo policy; calibration theo tập kiểm chứng và loại dữ liệu mới có ý nghĩa. High-impact labels có thể cần independent review.

### 11.6. Báo rủi ro nhưng không lộ ví dụ

Finding nên chứa assetRef, fieldPath, detector rule, confidence band, ownerRef, observed time và evidenceRef có quyền hẹp. Nếu phải giữ snippet để giải quyết incident, dùng protected evidence store, bounded retention và access log.

## 12. Sampling bảo vệ quyền riêng tư

### 12.1. Lấy mẫu không có nghĩa được sao chép tự do

Một scanner lấy 100 bản ghi raw để phân loại có thể tạo dữ liệu nhạy cảm trong queue, memory dump, local cache hoặc annotation platform. Xem scanner là một **data processor** có purpose/retention riêng.

### 12.2. Sampling strategies

- Metadata và schema trước tiên.
- Random/bounded sample khi cần hiểu distribution.
- Targeted fields có suspicion từ rules.
- Edge-case sampling cho JSON/text/blob, nếu approved.
- Incremental scan khi nguồn lớn, tránh full dumps.
- Sampling trong source trusted environment khi khả thi.

### 12.3. Không dùng sampling để chứng nhận tuyệt đối sạch

Một mẫu không chứa PII không chứng minh mọi hàng đều không có PII, nhất là dataset có rare entries. Ghi phạm vi và detection uncertainty, kết hợp schemas/policies và risk-based review.

### 12.4. Masked evidence

Với email-like finding, report dạng “rule matched in source field, sampleCount=…” thay raw email. Masking snippet không loại hết risk nếu còn full name/time/location kết hợp.

### 12.5. Content coverage phải định lượng

Theo dõi số assets/fields/records/bytes đã được kiểm, phương pháp sampling và interval. Không báo classifier coverage=100% chỉ vì đã bắt đầu job scan một phần.

### 12.6. Lịch scan và chi phí

Scans có thể ảnh hưởng DB load, data lake costs và API rate limits. Thực hiện controls như read replicas có phê duyệt, bounded queries, scheduling, backpressure và retry để không gây outage; nhưng không kéo raw ra provider thứ ba thiếu quyền.

## 13. Label propagation qua ETL, CDC và derived data

### 13.1. Pipeline có thể làm mất nhãn

~~~mermaid
flowchart LR
    S["Source: customer.email = RESTRICTED"] --> E["ETL job"]
    E --> W["Warehouse column emailAddress"]
    E --> L["Landing file"]
    W --> R["BI report/export"]
    L --> R
    S --> P["Lineage/transform policy"]
    P --> C["Derived label decision and checks"]
    C --> W
    C --> L
~~~

Đổi tên cột không biến mất sensitivity. Nếu raw email được copied sang emailAddress, label nên được propagate theo policy.

### 13.2. Transform có thể thay sensitivity nhưng cần chứng minh

- Omit field: đầu ra không có field đó, nhưng các trường còn lại có thể linkable.
- Mask: có thể vẫn dễ tái xác định từ context.
- Tokenization: mapping/vault vẫn nhạy cảm.
- Aggregate: low group size dễ disclosure.
- Hash: stable unkeyed hash có thể liên kết/dictionary attack.
- Embedding: semantic/membership signal có thể tồn tại.

Không auto PUBLIC cho mọi derived dataset.

### 13.3. Lineage levels

Ghi sourceAssetRef, sourceFieldPath, transformVersion, outputAssetRef, outputFieldPath và classificationDecisionRef. Nếu lineage broken, tạo finding LABEL_LINEAGE_MISSING, không cho thông tin “unknown” biến thành “public”.

### 13.4. Dòng dữ liệu nhiều nguồn

Một warehouse table join INTERNAL orders và RESTRICTED contacts phải được đánh giá theo combined exposure. Không tự chọn nhãn thấp nhất hoặc phần lớn cột là INTERNAL.

### 13.5. CDC và hidden copies

Before/after images, broker DLQ, replay logs và analytics landing tables có thể chứa nguồn RESTRICTED ngay cả khi curated view đã aggregate. Monitor từng copy type, không chỉ bảng cuối.

### 13.6. Labels gắn vào output chưa đủ

Nếu pipeline xuất raw có thể đọc trước khi label được gắn sau, đã có exposure window. Giảm bằng gate trước publish hoặc restricted staging, áp label và controls trước serving/egress.

## 14. API và message: unlabeled fields trên đường egress

### 14.1. Field mới trong API

Một endpoint customer summary thêm phoneNumber nhưng OpenAPI/schema governance chưa cập nhật classification. Nếu client hiện tại có quyền customer summary, không tự suy họ được phoneNumber.

### 14.2. Producer-first checks

API/service nên tạo typed minimal DTO theo approved fieldset; gateway xác nhận tenant/resource/purpose/recipient và unknown fields trước trả response hoặc publish event.

### 14.3. Broker ACL không bảo vệ field-level exposure

Một Kafka-style consumer có READ topic và nhận toàn payload, dù handler sau đó drop unclassified field, vẫn đã thấy bytes. Cần channel segmentation/trusted projection trước broker delivery khi audiences khác nhau.

### 14.4. Topic key và headers

Unlabeled fields có thể nằm trong topic key, HTTP query parameter, tracing baggage hoặc error headers chứ không ở JSON body. Review serializer output và metadata, không chỉ domain DTO.

### 14.5. Stream replay và schema drift

Historical messages từ nhiều schema versions có thể chứa fields chưa có trong current catalog. Replay/backfill cần approved scope, current restrictions và label coverage theo **event version/time**.

### 14.6. External webhook

Một webhook receiver có thể là third-party recipient lưu logs/backups. Nếu event chứa field chưa phân loại, phải review/minimize trước egress; signed webhook không tự tạo quyền dùng data.

## 15. Databases, data lakes và warehouse

### 15.1. Database fields

Information schema có thể phát hiện cột mới nhưng không tự cho biết dữ liệu nhạy cảm. Gắn với data owner, schema evolution, SQL views/export permissions và test transforms.

### 15.2. Dynamic NoSQL

Một document có thêm arbitrary key mà schema registry chưa biết. Monitor nested paths, variants và record counts; không chỉ scan tên collection. Quá nhiều variants có thể cần giới hạn/validation ở ingestion.

### 15.3. Data lake file schemas

Parquet/Avro/CSV/JSON files có thể xuất qua ETL, notebooks hoặc manual uploads. Cần object inventory, schema extraction có quyền, classification tags và lineage; object prefix không tự xác định content.

### 15.4. Warehouse staging

Raw landing tables thường chưa curated, dễ chứa dữ liệu cá nhân chưa gắn nhãn. Gắn restriction phù hợp và retention ngay từ landing zone, không đợi đến khi model BI hoàn tất.

### 15.5. Views/materialized results

Một view có label nhưng underlying table/caches không được quản lý sẽ tạo đường khác. Cần effective permissions và data lineage; labels trên UI không thay backend IAM.

### 15.6. Database backups

Snapshot là bản sao của dữ liệu nguồn, kể cả fields chưa gắn nhãn. Monitor backup/restore catalogue và source classification; không cần mở raw recovery snapshots chỉ để tìm nhãn nếu source lineage đủ, nhưng phải biết residual risks.

## 16. Logs, telemetry và monitoring self-leak

### 16.1. Bẫy giám sát gây thêm disclosure

Để phát hiện unlabeled data, một detector có thể ghi raw offending values vào logs, Slack channel, incident ticket hoặc metrics label. Nó biến hệ thống monitoring thành bên nhận dữ liệu nhạy cảm mới.

### 16.2. Safe findings

~~~json
{
  "findingRef": "DEMO_FINDING_A",
  "assetRef": "DEMO_ORDERS_V2",
  "fieldPath": "customer.extraInfo",
  "findingType": "MISSING_CLASSIFICATION",
  "candidateSensitivity": "REVIEW_REQUIRED",
  "detectorRuleRef": "SCHEMA_DRIFT_V3",
  "checkedBoundary": "database_metadata",
  "rawValueIncluded": false
}
~~~

### 16.3. Telemetry fieldset riêng

Monitoring chỉ cần counts, classes, ownerRef, failureReasonCode, policyVersion, timestamps và assetRefs. Không cần full payload để vẽ dashboard trend.

### 16.4. Log exporters và APM

External observability vendor nhận logs cũng là recipient có purpose/retention riêng. Redact headers, SQL bind parameters, request bodies và traced baggage trước exporter, không gửi raw rồi chỉ filter trên dashboard.

### 16.5. Metrics cardinality

Không dùng email/userId/orderId làm metric label vì vừa lộ thông tin vừa tăng cardinality. Dùng service, detectorId, category, severity, state và environment hợp lệ.

### 16.6. Access tới finding records

Asset paths hoặc field names cũng có thể nhạy cảm (ví dụ tên dự án mật). Dùng IAM theo role, không public full inventory ra general dashboards.

## 17. Object storage, exports và files không có nhãn

### 17.1. File tags không là tất cả

Một object có classification tag=PUBLIC nhưng chứa raw contact CSV là MISLABELED. Một object không tag nhưng nằm trong private bucket cần finding UNLABELED, không tự suy public/private dựa bucket name.

### 17.2. Event-driven detection

Khi upload file:
1. Resolve uploader/workload identity và intended purpose.
2. Đọc metadata và source lineage nếu có.
3. Kiểm label/owner/retention.
4. Nếu thiếu, đặt restricted default state trước public/share action.
5. Queue metadata review/content scan có authority.
6. Chỉ allow external download khi label/recipient policy pass.

### 17.3. Object versions và replication

Thêm label lên current object version không tự chắc áp cho tất cả previous versions, replicas hoặc exports. Xem backend semantics và copy inventory.

### 17.4. Signed URLs

Một pre-signed URL có thể hết hạn nhưng file vẫn ở storage. Label/retention cleanup là workflow riêng; unauthorized download trong quá khứ không đảo ngược được bằng đổi tag.

### 17.5. User-uploaded unstructured data

CV, hóa đơn, chứng từ và support attachments có thể chứa personal data. Format-aware scanning có giới hạn, có thể cần quarantine/owner review thay vì auto PUBLIC.

### 17.6. Offline copies

CSV đã tải xuống laptop hoặc đính vào email không còn cùng boundary với source object. Monitor export events/recipients khi có, và quản retention/offboarding; không tuyên bố đã dọn hết chỉ vì bucket sạch.

## 18. Test/dev/staging và synthetic data

### 18.1. Tên environment không là phân loại

Dataset nằm ở staging nhưng clone từ production có thể giữ emails, token hashes, notes, identifiers và business secrets. TEST tag không tự có nghĩa low sensitivity.

### 18.2. Synthetic-first

Tạo fake identifiers, relational records, edge cases và distributions cần thiết; không cần raw customer table để test API contract. Synthetic vẫn cần provenance, tránh sinh data trùng active credentials hoặc liên kết đến real accounts.

### 18.3. Derived test dataset

Nếu phải lấy subset production cho bug hiếm, cần data owner, purpose, row/field scope, source-side sanitization, transform version, privacy/fidelity tests, deadline và isolated environment.

### 18.4. Unlabeled test artifact

Một CI attachment (CSV/JSON log/screenshot) không có label có thể được chia sẻ rộng. Monitor build artifacts và failure logs, không chỉ databases.

### 18.5. Re-label không xóa leak

Nếu production raw đã được copy tới staging, chỉ bổ sung tag RESTRICTED không tự thu hồi external copies/laptops. Cần impact/copy review và cleanup/incident workflow theo scope.

### 18.6. Hidden side effects

Restored test environment có thể dùng active SMTP/payment/webhook credentials. Monitoring unlabeled data phải phối hợp kiểm secret classification, egress restrictions và test-only identities.

## 19. Third-party và provider-managed copies

### 19.1. Bên ngoài không nhất thiết expose granular labels

SaaS có thể chỉ cung cấp tenant-level classification hoặc không expose internal logs/backups. Cần biết **source data class, agreed purpose, feature recipient, provider copies và assurance limits**.

### 19.2. Purpose contract liên quan label coverage

Nếu dữ liệu RESTRICTED chưa có nhãn khi tích hợp third party, vendorApproved=true không đủ. Trước transfer cần purpose/fieldset/recipient gate và regulatory/contract assessment khi áp dụng.

### 19.3. Provider assurance có scope

Một vendor report chứng minh security controls tổng quát không tự xác nhận toàn bộ nội dung khách hàng đã gắn nhãn hoặc mọi backup được xóa granular. Ghi ATTESTED/UNVERIFIED khi không quan sát được.

### 19.4. AI provider và classifier bên ngoài

Dùng model để tự phân loại dữ liệu nhạy cảm có thể tạo prompt/context copy mới. Đánh giá data minimization, retention, training/eval terms, processor roles và regional transfers trước dùng.

### 19.5. Khi vendor feature thay đổi

Một optional AI summary hoặc analytics export có thể tạo derived dataset mà catalog chưa có nhãn. Change-driven monitoring phải cập nhật inventory và reevaluate.

### 19.6. External exports làm nhãn bị thất lạc

Nhãn trong database không tự đi cùng CSV gửi email/partner. Nếu format không hỗ trợ metadata, cần external manifest/policy gate và recipient controls; không dựa vào filename.

## 20. Risk triage: unlabeled không phải mọi trường hợp đều khẩn cấp như nhau

### 20.1. Chiều đánh giá

- Khả năng chứa data nhạy cảm dựa provenance/field/content.
- Exposure: public, external, internal scoped, enclave.
- Volume và concentration dữ liệu về một subject.
- Active purpose và business criticality.
- Dòng dữ liệu: API, broker, exports, backup/DR.
- Ease of re-identification/linkage.
- Quá hạn review và unknown owner.
- Tín hiệu có secret/token hoặc prior incident.
- Khả năng ngăn future copies và phục hồi.
- Downstream recipients/copies chưa biết.

### 20.2. Priority tiers minh họa

| Tier | Ví dụ | Response phù hợp |
|---|---|---|
| Critical | Unlabeled export public chứa khả năng có credential | Immediate containment, rotate nếu exposure |
| High | New unlabeled personal field đi tới vendor | Stop/limit egress và expedited review |
| Medium | Internal staging JSON key chưa phân loại, access hẹp | Owner triage + bounded review |
| Low | Synthetic fixture thiếu catalog annotation | Backfill label có provenance |
| Unknown-critical | Không rõ raw data đã truyền external ở đâu | Preserve visibility, restrict và điều tra |

### 20.3. Không dùng severity để quyết định data class

Criticality của finding và classification của data là hai chiều. Một field RESTRICTED trong môi trường bảo vệ tốt có thể lower exposure, nhưng vẫn phải gắn label đúng.

### 20.4. Không gửi raw mẫu vào alert để “ưu tiên”

Triage có thể dùng detector type, external destination, owner, data class suspicion và counts. Raw evidence chỉ trong restricted case store nếu thật cần.

### 20.5. SLA theo policy

Ví dụ có thể yêu cầu Critical triage ngay theo incident process, High trong window ngắn và Low theo review cycle. Bài không gán số giờ chung; tổ chức phải xác định SLA phù hợp risk/legal/business.

### 20.6. Escalation khi không có owner

Unowned/unknown shadow asset không có nghĩa bỏ qua cảnh báo. Có fallback owner/platform/security team, quarantine có kiểm soát và deadline.

## 21. Vòng đời một finding unlabeled data

### 21.1. Các trạng thái

| Finding state | Ý nghĩa |
|---|---|
| DETECTED | Detector thấy missing/invalid/stale label |
| VALIDATION_PENDING | Cần xác minh finding không do catalog lag |
| CONFIRMED_UNLABELED | Xác nhận asset in-scope chưa có nhãn |
| OWNER_ASSIGNMENT_PENDING | Chưa xác định owner |
| TRIAGED | Có risk, scope, deadline và safe handling |
| QUARANTINED_OR_RESTRICTED | Đã hạn chế use/egress phù hợp |
| CLASSIFICATION_PENDING | Đang đánh giá nội dung/purpose |
| LABEL_APPROVED | Có nhãn được authority chấp thuận |
| PROPAGATION_PENDING | Đang cập nhật downstream views/copies |
| VERIFICATION_PENDING | Chưa kiểm controls và impacts |
| CLOSED_VERIFIED | Nhãn và required controls được xác minh trong scope |
| FALSE_POSITIVE_REVIEWED | Finding không áp dụng, có lý do/evidence |
| EXCEPTION_ACTIVE | Ngoại lệ có approval/scope/expiry |
| REOPENED | Schema/asset thay đổi hoặc phát hiện gap trở lại |

### 21.2. Không đóng finding chỉ bằng cách nhập text label

Nếu field customerTaxId được gắn RESTRICTED nhưng ETL và API vẫn publish nó như PUBLIC, remediation chưa xong. Closure cần kiểm **enforcement, lineage/copies và tests** theo risk.

### 21.3. State transitions có quyền

Detector được CREATE finding, data owner được đề xuất classification, reviewer/approved auto-rule được duyệt nhãn, platform được deploy enforcement, verifier được xác nhận evidence. Không để bất kỳ user nào tự đổi CLOSED_VERIFIED thiếu test.

### 21.4. Idempotency và duplicate findings

Hai scanners có thể phát hiện cùng field cùng schema revision. Dùng stable finding key (assetRef, fieldPath, issueType, policyVersion), giữ observations/timestamps mà không tạo hàng nghìn tickets.

### 21.5. Reopen khi label stale

Source schema mới, classification catalog đổi hoặc transform copy thay đổi làm old approval không đủ. Reopen/review affected assets; không giấu old finding history.

## 22. Ownership, RACI và quyền xử lý

### 22.1. Các vai trò

| Role | Vai trò đối với unlabeled data |
|---|---|
| Data owner | Quyết định business context, class và allowed purposes |
| Technical asset owner | Xác minh asset/schema/lineage, sửa pipeline |
| Data governance steward | Chịu trách nhiệm policy/taxonomy/catalog quality |
| Security/privacy reviewer | Đánh giá severity, disclosure, exceptions |
| Detection engineer | Rule/scanner, quality, false negatives |
| Platform/SRE | Runtime alerts, containment, reliability |
| Application/API owner | DTO, schema, egress enforcement |
| ETL/analytics owner | Propagation, source-to-target classification |
| Retention/deletion owner | Remediation lifecycle cho copies |
| Vendor management | External provider scope/contract/copy evidence |
| Auditor/reviewer | Kiểm evidence có giới hạn |
| Incident commander | Điều phối khi đã có unauthorized disclosure |

### 22.2. RACI minh họa

~~~text
Detect asset missing label   -> Detector: Responsible
Determine expected owner     -> Platform/catalog: Responsible
Approve classification       -> Data owner: Accountable
Approve exception            -> Authorized policy owner: Accountable
Fix ETL label propagation    -> ETL team: Responsible
Validate external egress     -> Security/API team: Responsible
Close finding                -> Reviewer/workflow: Accountable
Monitor overdue findings     -> Governance/SRE: Responsible
~~~

Đây là tổ chức vai trò minh họa; chính sách nội bộ xác định accountability thật.

### 22.3. Không dùng cùng role tự đánh giá mọi thứ

Developer thêm field không nên tự gắn PUBLIC, tự tắt detector và tự đóng finding trên cùng đường không có review. Hệ thống nên có separation of duties cho high-risk cases.

### 22.4. Owner không trả lời

Fallback owner hoặc security triage có thể tạm restrict external egress; đặt escalation và deadline. Không chuyển finding sang EXEMPT mặc định vì chờ lâu.

### 22.5. Business context không được đoán từ tên cột

Một cột region có thể là tỉnh giao hàng hoặc cloud deployment region. Data owner xác minh nguồn/purpose và classification, không coi detector keyword là quyết định cuối.

## 23. Grouping, deduplication và root cause analysis

### 23.1. Một lỗi upstream tạo nhiều alerts downstream

Ví dụ field mới customerTaxId chưa label ở Orders DB, sau đó xuất hiện trong 4 API schemas, 2 Kafka topics, warehouse và object export. Đóng 8 findings bằng tag thủ công không sửa nguồn.

### 23.2. Grouping key

~~~text
rootSourceAssetRef
sourceFieldPath
schemaOrLineageVersion
classificationPolicyRef
missingLabelCause
impactedCopiesAndRecipients
~~~

### 23.3. Root cause categories

- Asset discovery lag.
- Owner missing.
- Schema change bypassed review.
- Label propagation bug.
- Manual export outside managed pipeline.
- Catalog connector permission lost.
- Classification rule incomplete.
- Label overridden/removed during migration.
- Dynamic JSON/unstructured field not modeled.
- Approved exception expired.

### 23.4. Alert grouping không che số affected assets

Một incident ticket cho root cause có thể liên kết hàng trăm affected copies. Metrics cần cả unique root causes và count of assets/fields/recipients affected; đừng giảm báo cáo chỉ vì dedup thành một ticket.

### 23.5. False-positive suppression

Một suppression hợp lệ phải gắn specific asset/scope/rule, reason, owner và expiration/review date. Không dùng wildcard “ignore all new columns” để đạt ít alerts.

## 24. Alerting và escalation an toàn

### 24.1. Một alert đủ hành động

~~~text
findingRef: DEMO_FINDING_A
issueType: UNLABELED_NEW_FIELD
sourceAssetRef: ORDERS_DB
fieldPath: customer.extraInfo
environment: PRODUCTION
suspectedCategory: PERSONAL_DATA_REVIEW
observedExternalFlow: YES_TO_APPROVED_GATEWAY
riskPriority: HIGH
assignedOwner: ORDERS_TEAM
firstSeenAt: [trusted timestamp]
reviewDueAt: [policy-derived timestamp]
safeEvidenceRef: DEMO_EVIDENCE_A
~~~

Không đặt raw email/secret trong notification.

### 24.2. Các tuyến thông báo

- Ticket/issue tracker có quyền hẹp cho owner.
- Security incident pager khi có credible active exposure.
- Data governance queue cho classification review.
- Platform/SRE alert khi scanner connector hỏng.
- Vendor/privacy team khi external flow affected.

### 24.3. Alert severity khác data classification

Một field RESTRICTED trong locked-down backup có thể không cần paged incident nếu không có exposure và policy cho phép, nhưng cần label review. Một secret unclassified ở public export cần containment ngay.

### 24.4. Đừng alert storm

Rate limit, dedup/group, backoff và escalation. Tuy nhiên tránh làm mất critical new exposure vì bị suppress chung với hàng nghìn low-risk fields.

### 24.5. Không gửi sensitive details vào Slack/email rộng quyền

Notifications chỉ nên có safe references và link tới restricted review portal. Một incident ticket có evidence snippets phải có access/retention phù hợp.

### 24.6. Monitoring outage cần alert riêng

Nếu scanner không chạy hoặc connector gặp 403, phát detector-health finding; không giảm số unlabeled findings thành 0 vì thiếu observation.

## 25. Metrics, SLI/SLO và coverage thực chất

### 25.1. Công thức cơ bản

**Asset label coverage**:

\[
C_{\text{asset}} = \frac{\text{số in-scope assets có nhãn approved hiện hành}}{\text{tổng in-scope assets đã discover}} \times 100\%
\]

**Field label coverage**:

\[
C_{\text{field}} = \frac{\text{số fields có nhãn approved hoặc exemption hợp lệ}}{\text{tổng fields thuộc diện phải phân loại}} \times 100\%
\]

Cả hai chỉ có ý nghĩa khi mẫu số được đối chiếu với independent discovery, và ghi rõ nguồn chưa quét được.

### 25.2. Một ví dụ minh họa

~~~text
Known databases: 4
Discoverable fields in approved scope: 500
Reviewed/approved field labels: 450
Valid field-level exemptions: 10
Unclassified fields: 40
Visible coverage: (450 + 10) / 500 = 92%
Unreachable external provider fields: 30 (reported separately)
~~~

**Không** được ghi 92% là coverage toàn tổ chức nếu còn 30 fields ngoài khả năng quan sát. Nên báo “92% của 500 fields discoverable; 30 additional fields unverified”, kèm thời điểm, connectors và owners.

### 25.3. Đo nhiều chiều

| Metric | Diễn giải |
|---|---|
| Asset/field/copy coverage | Nhãn hợp lệ theo đơn vị |
| Discovery gap count | Actual sources không có trong catalog |
| Unreachable-source count | Connector không quan sát được |
| Label stale rate | Nhãn cần re-review sau schema drift |
| Mean/percentile time to detect | Độ trễ từ asset creation đến finding |
| Time to assign owner | Triage ownership latency |
| Time to approved classification | Review latency |
| Time to remediation/verify | Không chỉ thời gian edit metadata |
| High-risk open findings | Backlog theo exposure |
| Reopened/recurrence rate | Fix root cause hay không |
| Label propagation failure | Downstream copy không giữ nhãn |
| False-positive rate | Alert noise (cần ground truth) |
| Estimated false-negative rate | Blind spots qua seeded tests |
| Exemptions overdue | Những miễn trừ hết hiệu lực |
| External egress with unknown label | Mức rủi ro active disclosure |
| Positive workflow pass | Legitimate data flow vẫn hoạt động |

### 25.4. SLO minh họa cần context

Chẳng hạn một hệ thống đặt mục tiêu “new schema fields phải được phân loại trước production release”, “high-risk external findings phải triage theo incident procedure” và “critical data-source connectors không được mất telemetry không cảnh báo”. Số giờ/ngày do tổ chức quyết định; không có một SLA chuẩn cho mọi rủi ro.

### 25.5. Đừng tối ưu metric bằng auto-label INTERNAL

KPI nên theo dõi verified labels, rule quality, unknown exposure và recurrence. Coverage 100% với nhãn gán đại có thể tệ hơn coverage thấp nhưng minh bạch về gaps.

### 25.6. Dashboard cần giải thích scope

Luôn hiển thị denominators, environment, time window, connector health, data classes, asset types, known unknowns và confidence bands; tránh một màu xanh chung che rủi ro.

## 26. Monitoring pipeline: kết hợp nhiều điểm quan sát

### 26.1. Kiến trúc tham khảo

~~~mermaid
flowchart TD
    A["DB/schema, object, API, broker discovery"] --> N["Normalized metadata inventory"]
    B["Classification and lineage catalog"] --> J["Reconciliation and drift rules"]
    N --> J
    C["Authorized content inspection when necessary"] --> J
    J --> F["Deduped findings and risk triage"]
    F --> O["Owner and reviewer workflow"]
    O --> P["Approve classification or exception"]
    P --> G["Enforcement and label propagation"]
    G --> V["Positive/negative verification"]
    V --> H["Closure, trend metrics and recheck"]
    I["Connector health/coverage monitoring"] --> J
    J --> Q["Restricted alerting"]
~~~

### 26.2. Planes nên tách

- **Discovery plane:** Liệt kê assets/fields/copies.
- **Classification plane:** Xác định suggested/approved labels và owner.
- **Enforcement plane:** Bảo vệ access, masking, egress, retention.
- **Evidence plane:** Ghi checked boundaries, outputs và unknowns.
- **Monitoring health plane:** Xem detector/connector có hoạt động thật.

### 26.3. Tránh scanner READ_ALL vĩnh viễn

Metadata-only service principal trước; content-inspection dùng separate scoped identity và approvals, tối thiểu sampling/retention, không export vào analytics hoặc AI chưa được duyệt.

### 26.4. Event-driven và periodic scan bổ sung

Event-driven phát hiện field mới sớm nhưng có thể miss manual change hoặc event loss. Periodic full metadata reconciliation bắt drift/false negatives. Both cần health indicators.

### 26.5. Schema/copy inventory có thể cuối cùng nhất quán

Catalog cập nhật sau actual database change có thể có lag. Monitor detection latency, handle pending propagation và tránh false positive do expected short delay, nhưng không để long lag tạo unprotected egress.

### 26.6. Protected evidence boundary

Không đưa content sample vào metrics/alert bus. Findings store giữ metadata và links tới secure evidence store nếu cần, theo IAM và retention riêng.

## 27. SQL: mô hình inventory và classification metadata

Đây là PostgreSQL-like schema minh họa cho data governance, **không lưu raw row values**.

### 27.1. Asset registry

~~~sql
CREATE TABLE data_asset_inventory (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_system_reference VARCHAR(180) NOT NULL,
    environment_reference VARCHAR(80) NOT NULL,
    asset_type VARCHAR(80) NOT NULL,
    owner_reference VARCHAR(180),
    purpose_policy_reference VARCHAR(180),
    last_discovered_at TIMESTAMPTZ NOT NULL,
    discovery_connector_reference VARCHAR(180) NOT NULL,
    source_schema_version VARCHAR(120)
);
~~~

### 27.2. Field inventory

~~~sql
CREATE TABLE data_field_inventory (
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset_inventory(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    data_type_name VARCHAR(120),
    discovered_schema_version VARCHAR(120),
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_reference, field_path)
);
~~~

### 27.3. Approved label versions

~~~sql
CREATE TABLE approved_field_label (
    asset_reference VARCHAR(180) NOT NULL,
    field_path VARCHAR(500) NOT NULL,
    label_policy_version VARCHAR(120) NOT NULL,
    approved_label VARCHAR(80) NOT NULL,
    approval_reference VARCHAR(180) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    PRIMARY KEY (asset_reference, field_path, label_policy_version),
    FOREIGN KEY (asset_reference, field_path)
        REFERENCES data_field_inventory(asset_reference, field_path)
);
~~~

Thực tế cần integrity guard tránh multiple simultaneously active approvals không phù hợp; schema minh họa chưa xử lý temporal constraints/transactions.

### 27.4. Finding metadata

~~~sql
CREATE TABLE unlabeled_data_finding (
    finding_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL,
    field_path VARCHAR(500),
    issue_type VARCHAR(80) NOT NULL,
    detector_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    risk_priority VARCHAR(60) NOT NULL,
    owner_reference VARCHAR(180),
    state VARCHAR(80) NOT NULL,
    first_detected_at TIMESTAMPTZ NOT NULL,
    last_observed_at TIMESTAMPTZ NOT NULL,
    evidence_reference VARCHAR(180),
    remediation_reference VARCHAR(180)
);
~~~

### 27.5. Không ghi full raw data vào các bảng

Asset paths, schema names và owner IDs vẫn có thể nhạy cảm. Ràng buộc quyền đọc và retention theo policy, không biến catalog thành data dump tập trung.

### 27.6. Thêm nguồn quan sát độc lập

Một bảng inventory chỉ có các assets mà scanner nhìn thấy. Để biết missing nguồn, cần đối chiếu authorized cloud account/service inventories, deployment manifests hoặc approved source list mà không đọc raw content ngoài scope.

## 28. SQL: tìm fields chưa có nhãn hiện hành

### 28.1. Truy vấn từ discovered fields

~~~sql
-- Illustrative PostgreSQL-style query.
-- :as_of is a trusted evaluation timestamp.
SELECT
    f.asset_reference,
    f.field_path,
    f.discovered_schema_version
FROM data_field_inventory f
LEFT JOIN approved_field_label l
  ON l.asset_reference = f.asset_reference
 AND l.field_path = f.field_path
 AND l.effective_from <= :as_of
 AND (l.effective_until IS NULL OR l.effective_until > :as_of)
WHERE l.asset_reference IS NULL;
~~~

Đoạn này tìm fields không có label active trong mẫu schema. Trong thực tế cần check taxonomy values, mismatched policy versions, exceptions, source schema changes và duplicate approvals.

### 28.2. Tìm owner trống

~~~sql
SELECT asset_reference, source_system_reference, asset_type
FROM data_asset_inventory
WHERE owner_reference IS NULL
   OR TRIM(owner_reference) = '';
~~~

Owner missing không phải proof field PII, nhưng là governance gap. Gắn fallback triage.

### 28.3. Tìm stale discovery

~~~sql
SELECT asset_reference, discovery_connector_reference, last_discovered_at
FROM data_asset_inventory
WHERE last_discovered_at < :approved_staleness_cutoff;
~~~

Không đếm stale source là “có nhãn hợp lệ và đã kiểm hôm nay”; health state cần riêng.

### 28.4. Đếm coverage

~~~sql
WITH current_labels AS (
    SELECT DISTINCT f.asset_reference, f.field_path
    FROM data_field_inventory f
    JOIN approved_field_label l
      ON l.asset_reference = f.asset_reference
     AND l.field_path = f.field_path
     AND l.effective_from <= :as_of
     AND (l.effective_until IS NULL OR l.effective_until > :as_of)
)
SELECT
    (SELECT COUNT(*) FROM data_field_inventory)
        AS discovered_fields,
    (SELECT COUNT(*) FROM current_labels)
        AS fields_with_active_label;
~~~

Đây là **discovered-field coverage**, chưa bao gồm unobserved assets, approved exemption logic hay expired policy version checks. Dashboard phải trình bày đúng mẫu số.

### 28.5. Tìm label conflict

Nếu approved field label có nhiều source decisions và policy versions, phải thiết kế conflict resolution. Không chọn MIN(label) theo thứ tự alphabet làm sensitivity precedence.

## 29. YAML: policy monitoring unlabeled data

~~~yaml
policy_id: UNLABELED_DATA_MONITORING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
lesson: Unlabeled data
approval_state: NEEDS_REVIEW

owners:
  policy_owner: DATA_GOVERNANCE_OWNER
  monitoring_owner: SECURITY_DATA_PLATFORM
  source_owner_required: true
  fallback_triage_owner: SECURITY_ON_CALL

inventory:
  independent_discovery_required: true
  in_scope_source_registry: APPROVED_DATA_SOURCES_V1
  include:
    - DATABASES_AND_DYNAMIC_FIELDS
    - OBJECT_STORAGE_AND_VERSIONS
    - APIS_AND_MESSAGE_SCHEMAS
    - CDC_ETL_WAREHOUSE_AND_VIEWS
    - LOGS_APM_AND_TRACES
    - TEST_CI_EXPORTS_AND_SUPPORT
    - BACKUP_REPLICA_AND_DERIVED_DATA
    - THIRD_PARTY_COPIES_WHEN_VISIBLE
  unreachable_source: REPORT_AS_UNKNOWN

classification:
  authoritative_catalog_ref: DATA_LABEL_CATALOG_V1
  missing_label: UNKNOWN_REQUIRES_REVIEW
  invalid_label: REJECT_AND_REVIEW
  stale_label: REVALIDATE
  client_provided_public_label: NOT_TRUSTED
  unknown_new_field_at_external_egress: BLOCK_OR_DEFER
  approved_exemptions_registry: DATA_LABEL_EXEMPTIONS_V1

detection:
  metadata_first: true
  content_inspection: AUTHORIZED_RISK_BASED_ONLY
  raw_sample_in_general_audit: false
  schema_drift_gate: true
  lineage_propagation_gate: true
  periodic_reconciliation: true
  detector_health_required: true

handling:
  high_risk_external_unknown: RESTRICT_AND_ESCALATE
  low_risk_internal_unknown: BOUNDED_REVIEW
  quarantine_is_restricted_and_expires: true
  preserve_approved_operational_flows: true
  forbid_auto_public_from_null: true

workflow:
  require_owner_and_due_time: true
  evidence_scoped_to_asset_and_field: true
  verify_enforcement_before_closure: true
  reopen_on_schema_or_policy_change: true
  false_positive_requires_approved_reason: true
  exceptions_require_expiry: true

evidence:
  include_discovery_denominators: true
  include_unreachable_sources: true
  no_raw_sensitive_values_in_ticket: true
  include_checked_boundaries: true
  distinguish_suggested_and_approved_labels: true

review_triggers:
  - NEW_DATA_ASSET
  - NEW_FIELD_OR_DYNAMIC_KEY
  - SOURCE_LABEL_CHANGED
  - ETL_OR_CDC_SCHEMA_CHANGED
  - NEW_EXPORT_OR_THIRD_PARTY_FLOW
  - NEW_AI_ANALYTICS_DERIVATIVE
  - RETENTION_OR_DELETION_CHANGE
  - DETECTOR_PERMISSION_OR_HEALTH_FAILURE
  - INCIDENT_OR_CLASSIFICATION_CONFLICT
~~~

### 29.1. YAML không tự chạy

Các keys mô tả policy mong muốn, cần được mapping tới services/data catalogs/gates, rights và scan jobs thực tế. Từ NEEDS_REVIEW không phải authorization.

### 29.2. Không mặc định fail-open

Nếu approved label thiếu ở external egress, không đưa raw payload qua rồi chỉ alert sau. Dùng safe minimal projection/defer theo policy; critical workflows có degraded plan được duyệt.

### 29.3. Không tự fail-closed mọi thứ

Một emergency DR backup vẫn cần bảo vệ nguồn dữ liệu unknown mà không nhất thiết drop backup job, nếu policy cho phép recoverability. Cách xử lý dựa purpose và sensitivity, nhưng không nới quyền đọc ngoài nhu cầu.

### 29.4. Config drift

Một YAML ghi metadata_first=true nhưng scanner code vẫn đọc hàng triệu raw records cần bị phát hiện qua effective configuration/permission test.

## 30. Java/Spring Boot-style: label gate trước outbound payload

### 30.1. Contract DTO

~~~java
record ApprovedOrderStatus(
    String tenantReference,
    String orderReference,
    String statusCode
) {}
~~~

Ngay cả orderReference/tenantReference có thể linkable, cần authorization và recipient.

### 30.2. Gate minh họa

~~~java
// Conceptual pseudocode, not a runnable Spring Boot service.
public void publishStatus(
        TrustedActorContext actor, String orderReference) {

    var authorized = orderAccess.requireOrder(
        actor, orderReference, "STATUS_NOTIFICATION");

    var approvedSchema = labelCatalog.requireCurrentFieldset(
        "ORDER_STATUS_EVENT_V2");

    var event = new ApprovedOrderStatus(
        authorized.tenantReference(),
        authorized.orderReference(),
        authorized.statusCode());

    var verdict = outboundPolicy.validate(
        approvedSchema,
        authorized.approvedPurpose(),
        authorized.approvedRecipient(),
        event);

    if (verdict.hasUnknownOrForbiddenFields()) {
        safeFindingService.raise(
            authorized.assetReference(),
            verdict.safeIssueSummary());
        throw new DataClassificationReviewRequiredException();
    }

    eventGateway.publishAuthorized(
        verdict.approvedChannelReference(), event);
}
~~~

### 30.3. Scope của ví dụ

Các class/ports là abstractions; production cần identity/tenant binding, schema version, output serialization, headers, outbox, retries, logging, concurrency và actual broker/gateway tests.

### 30.4. Không trust label từ HTTP client

Client gửi x-classification=PUBLIC không tạo approvedFieldset. Dùng authoritative registry theo service/resource/field.

### 30.5. Guard actual serialized message

Một DTO đúng vẫn có thể gửi raw email qua tracing/header hoặc SDK default. Test bytes tại boundary và scan safe synthetic markers.

### 30.6. Không kéo data production vào test để kiểm gate

Dùng synthetic fixtures với fake.invalid recipients và known fields, fake tokens không hiệu lực, kiểm positive status message vẫn đến authorized test sink.

## 31. Remediation: từ finding đến nhãn có hiệu lực

### 31.1. Workflow chuẩn

~~~mermaid
flowchart TD
    F["Confirmed unlabeled finding"] --> O["Assign accountable owner"]
    O --> C["Determine data category, purpose and source"]
    C --> R["Approve label or valid exemption"]
    R --> U["Update catalog/schema/field policy"]
    U --> P["Propagate labels to copies and derived data"]
    P --> E["Apply masking, access, egress, retention controls"]
    E --> T["Run negative and positive tests"]
    T --> V{"Verified in defined scope?"}
    V -- "No" --> F
    V -- "Yes" --> X["Close with evidence and recheck trigger"]
~~~

### 31.2. Chỉ gắn nhãn là một bước

Một cột mới chứa phone được gắn RESTRICTED, nhưng nếu analytics job đã export tất cả rows trước đó thì còn **secondary copies**. Review data recipients, historical transfers, possible unauthorized access và deletion/restriction requests.

### 31.3. Cập nhật policy đi cùng fieldset

Classification label có thể kéo theo:
- Column-/row-level access restrictions.
- Masking/tokenization trong UI/report.
- DLP rules cho exports.
- API/consumer allowed fieldset.
- Retention, deletion và legal hold scope.
- Logging/telemetry filters.
- Sanitized test dataset generation.
- Third-party contractual purpose checks.

### 31.4. Không chọn label cho tiện triển khai

Nếu backend không hỗ trợ RESTRICTED column-level ACL ngay, không được gắn INTERNAL chỉ để release kịp. Thêm safeguard/projection/quarantine, owner approval và risk tracking.

### 31.5. Kiểm upstream root cause

Một ETL transform làm rơi labels phải được sửa transform contract, không chỉ backfill một dataset đầu ra. Nếu không, pipeline chạy lần sau lại tạo unlabeled copies.

### 31.6. Closure evidence có scope

~~~text
findingRef: DEMO_FINDING_A
owner: ORDERS_DATA_OWNER
classificationDecision: RESTRICTED_PERSONAL
catalogVersion: V3
sourceField: orders.customerExtraInfo
propagatedTargets: warehouse.orders_curated, api.orders_v2
negativeTests: WRONG_ROLE_DENIED, EXPORT_FIELD_EXCLUDED
positiveTests: ORDER_STATUS_STILL_WORKS
historicalCopies: REVIEW_PENDING
closureState: PARTIAL_UNTIL_COPY_REVIEW
~~~

Ví dụ này **không được CLOSED_VERIFIED** toàn bộ khi historical copies chưa được đánh giá theo policy.

## 32. Historical impact: phát hiện nhãn muộn phải làm gì?

### 32.1. Khoảng thời gian chưa có nhãn

Ghi:
- Field/asset createdAt hoặc firstSeenAt.
- Thời điểm label đáng lẽ phải được gắn.
- Thời điểm monitoring phát hiện.
- Các deployment, ETL, export và recipient hoạt động trong khoảng đó.
- Data categories, row/tenant scope và access paths.
- Sự thay đổi purpose/retention/deletion trong khoảng đó.

### 32.2. Không tự coi mọi missing label là incident đã xác nhận

Thiếu metadata là một control gap, **không tự chứng minh raw data đã lộ**. Nhưng nếu logs cho thấy external export hoặc public object, cần security/privacy incident triage. Phân biệt confirmed, likely, possible và unknown.

### 32.3. Kiểm đồ thị bản sao

~~~text
Source field
  -> API response
  -> Message topic/retry/DLQ
  -> Data warehouse landing
  -> BI report/export
  -> Test clone
  -> Search/vector index
  -> External SaaS
  -> Logs, backups and snapshots
~~~

Đánh giá chỉ các edges thực tế theo lineage/evidence, không tự giả mọi hệ thống đã nhận data; nhưng cũng không bỏ qua đường chưa quan sát được.

### 32.4. Remediate theo quyền

Nếu ngoài approved purpose, có thể phải hạn chế future transfer, revoke access, xử lý pending messages và yêu cầu recipient cleanup. Định nghĩa theo business policy, legal/contractual obligations và evidence scope.

### 32.5. Historical reclassification cần không hủy evidence

Nếu có approved incident/legal hold, preserve đúng phần trong protected store; ordinary access vẫn bị restrict. Không xóa bừa backup chain hoặc forensic record để đạt green KPI.

### 32.6. Update monitoring rule

Sau incident, thêm regression test/schema guard cho field type/transform/egress tương tự, không chỉ cập nhật nhãn thủ công.

## 33. False positives, false negatives và quality validation

### 33.1. False positive

Detector báo thiếu nhãn nhưng asset thực sự có approved classification ở registry khác hoặc là asset exempt hợp lệ. Cần trace catalog references và policy version; không silence rule toàn bộ.

### 33.2. False negative

Detector không báo cột raw credential vì tên “config” không nằm trong heuristic. Đây là nguy cơ lớn khi hệ thống dựa duy nhất vào keyword scan. Synthetic seeded cases và independent checks giúp đo.

### 33.3. Confusion matrix minh họa

| | Ground truth unlabeled | Ground truth labeled/approved exemption |
|---|---:|---:|
| Detector báo finding | True positive | False positive |
| Detector không báo | False negative | True negative |

Ground truth phải do approved source/reviewer xác định, không lấy output của cùng detector làm chuẩn.

### 33.4. Precision, recall và bối cảnh

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}
\]

Precision cao tránh alert fatigue; recall cao tránh bỏ sót. Không thể tối đa mọi thứ bằng “tăng confidence threshold”; phải kết hợp metadata, schema, lineage, secure content inspection và human feedback.

### 33.5. Calibration và drift

Dữ liệu mới, ngôn ngữ, loại file và schema khác training/test fixtures có thể làm detector kém đi. Giám sát label candidate distributions, rule performance và reviewer overrides; không tuyên bố 99% accuracy mọi hoàn cảnh.

### 33.6. Synthetic ground truth

Dùng fake records/fields/headers cố ý missing labels để test detector. Đừng lấy real customer IDs, passwords hoặc production secrets làm seed chỉ để đo recall.

## 34. Scanner health: không thấy finding chưa phải an toàn

### 34.1. Các failure modes

- Connector token hết hạn/permission mất.
- Source account/project mới chưa được register.
- Scan queue dead-letter đầy, worker ngừng.
- Catalog API 429/500 khiến bản scan partial.
- Schema snapshot bị stale/cache.
- Event notifications bị mất.
- Content detector không load model/rules.
- Timezone/fake clock/lag làm kỳ báo cáo sai.
- Scan job hết budget, truncated.
- Vendor API không expose inherited/new feature copies.

### 34.2. Health status riêng

~~~text
HEALTHY_AND_COMPLETE_WITHIN_SCOPE
HEALTHY_BUT_PARTIAL_SCOPE
SCANNING_IN_PROGRESS
DEGRADED
PERMISSION_DENIED
SOURCE_UNREACHABLE
SCHEMA_STALE
UNKNOWN
~~~

Không biến scan error thành unlabeled count=0.

### 34.3. Heartbeat và known-safe canary

Đặt một synthetic asset/field giả thiếu nhãn theo quy trình kiểm thử trong isolated environment; detector phải tạo finding, owner mapping và alert đúng. Tách test data khỏi production subject data.

### 34.4. Quan sát pipeline từ đầu tới cuối

Kiểm inventory connector → metadata normalization → rule engine → dedup → ticket/alert → owner review. Một process đang chạy nhưng ticket sink tắt vẫn là monitoring gap.

### 34.5. Source freshness

Ghi lastSuccessfulScanAt, inspectedInventoryVersion, discoveredAssetCount, errorCount và partial/capped flags. Báo warning khi freshness vượt giới hạn được duyệt.

### 34.6. Lỗi giám sát cũng có chủ

Scanner outage là operational finding của platform/SRE, không được gán nhãn PUBLIC cho những assets chưa được quét.

## 35. Bộ kiểm thử tổng hợp cho Unlabeled data

Bảng dưới là **68 tình huống** kiểm thử đề xuất bằng synthetic data và test accounts, không tuyên bố môi trường thật đã thực thi.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| U01 | Table mới không có asset label | Inventory/finding created |
| U02 | Field customerEmail thiếu label | Owner triage, not PUBLIC |
| U03 | Field có approved PUBLIC với evidence | Không báo thiếu nhãn |
| U04 | Label candidate nhưng chưa review | PENDING không coi approved |
| U05 | UNKNOWN label ở external export | Safe block/defer |
| U06 | Null label trong runtime policy | Không fail-open thành public |
| U07 | Invalid label value | Finding INVALID_LABEL |
| U08 | Approved exemption còn hiệu lực | Theo exception scope |
| U09 | Exemption hết hạn | Reopen/review |
| U10 | Catalog label stale sau schema change | LABEL_STALE finding |
| U11 | Nhãn bị ETL bỏ khi rename field | LABEL_LOST finding |
| U12 | Source RESTRICTED, target auto PUBLIC | Conflict, not downgrade |
| U13 | Two catalog sources conflict | Precedence/review |
| U14 | Client gửi classification=PUBLIC | Không là authority |
| U15 | Schema thêm customerTaxId | Unknown-field CI gate |
| U16 | JSON nested contact field mới | Dynamic field detection |
| U17 | CSV upload không có classification tag | Restricted review |
| U18 | Object version cũ không có nhãn | Version-aware inventory |
| U19 | Public share link tới unlabeled object | Exposure triage |
| U20 | SQL SELECT * auto thêm field | Egress contract fail |
| U21 | Kafka payload field không nhãn | Producer fieldset gate |
| U22 | Kafka header/key chứa raw marker | Metadata scan |
| U23 | CDC before-image không có label lineage | Source propagation review |
| U24 | Consumer handler drop after poll | Không tính ngăn disclosure |
| U25 | Warehouse raw landing mất nhãn | Restricted staging |
| U26 | BI aggregate nhóm một người | Disclosure review |
| U27 | Vector embedding unclassified | Derived class review |
| U28 | AI summary provider khác approved scope | Recipient/purpose review |
| U29 | Log event có unclassified raw JSON | Logging finding |
| U30 | Scanner log chứa raw marker | Scanner self-leak test fail |
| U31 | General ticket đính raw screenshot | Safe evidence gate |
| U32 | Test DB tên FAKE nhưng clone prod | Provenance/classification fail |
| U33 | Synthetic fixture được approved | Label/exemption đúng |
| U34 | Support attachment chưa classification | Restricted case review |
| U35 | External SaaS upload thiếu purpose | Block/review |
| U36 | Provider internal backup không inspect được | UNKNOWN/ATTESTED |
| U37 | Label sửa trên source, cache vẫn stale | Propagation check |
| U38 | Label sửa nhưng historical export còn | Copy review pending |
| U39 | Runtime policy READ_ALL khi label unknown | Authorization fail |
| U40 | Runtime fail-closed làm status notification hỏng | Positive functional fail |
| U41 | Recovery backup chứa unknown fields | Protect as source/DR policy |
| U42 | Scanner connector mất token | Health alert, not zero findings |
| U43 | Partial scan bị truncated | Coverage explicitly partial |
| U44 | Source account mới không vào inventory | Discovery gap |
| U45 | Duplicate scans cùng field | Dedup, retain observations |
| U46 | Owner nghỉ việc | Fallback/transfer ownership |
| U47 | Owner set INTERNAL để dập alert | Review authority gate |
| U48 | False positive có approved exemption | Reviewed suppression |
| U49 | Broad wildcard suppression | Policy rejects |
| U50 | Synthetic unlabeled canary không tạo finding | Detector health fail |
| U51 | Safe canary finding đi tới ticket | End-to-end monitoring pass |
| U52 | Metrics label chứa raw email | Metric minimization fail |
| U53 | Catalog stale nhưng dashboard 100% | Coverage calculation fail |
| U54 | Missing 30 unreachable provider fields | Report out-of-scope/unverified |
| U55 | New schema deployed without CI review | Runtime drift catches |
| U56 | Old data already sent during unlabeled interval | Historical assessment |
| U57 | Secret marker in outbound SDK error | Failure path test fail |
| U58 | Legal hold scoped record | Preservation not public access |
| U59 | Subject deletion while label pending | Restrict/coordinate lifecycle |
| U60 | Classifier confidence high but wrong | Human/ground-truth review |
| U61 | NER misses rare free-text identifier | Recall test/report limitation |
| U62 | Scan samples too few rows | No universal clean claim |
| U63 | Approved status event, no sensitive fields | Positive delivery success |
| U64 | Approved sanitized test dataset with valid FK | Positive privacy/fidelity |
| U65 | Source restored from old snapshot | Reconcile labels/restrictions |
| U66 | Content scan triggers external SaaS call | Approved recipient/purpose required |
| U67 | Unlabelled temporary export survives job failure | Cleanup/retention review |
| U68 | New topic without catalog owner | Inventory/owner assignment finding |

### 35.1. Test catalog coverage trước detection

Nếu scanner chỉ nhận 50 fields nhưng source có 60, một test “tất cả 50 đều có nhãn” không chứng minh coverage. Assert inventory equality/known-gap flags với synthetic source manifest.

### 35.2. Test các lớp riêng

Metadata discovery, schema/lineage, content detector, labeling approval, enforcement, alerting và lifecycle cần test độc lập và kết hợp. Một mock detector luôn trả finding không kiểm source connector hoạt động.

### 35.3. Test positive

Hệ thống phải cho approved workload/fields hoạt động và backup/recovery hợp lệ. Không biến “deny everything” thành kết quả security tối ưu nếu nghiệp vụ không thể chạy.

### 35.4. Evidence theo boundary

Mỗi test ghi source/connector/policy/schema versions, target/environment, expected finding, observed behavior, fixture và limitations. Không suy test ở synthetic DB đã chứng minh provider internal backup.

## 36. Gherkin: phát hiện nhãn thiếu và an toàn dữ liệu

~~~gherkin
Feature: Unlabeled data is discovered, controlled, and reviewed

  Scenario: New unclassified database field produces a finding
    Given an approved database asset exists with a reviewed schema
    And a new synthetic field has no authoritative classification
    When schema discovery and reconciliation run
    Then an unlabeled-field finding is created for that field
    And the field is not automatically classified as public

  Scenario: Client-supplied public label cannot override catalog
    Given an API field is classified restricted by the catalog
    When a request claims its classification is public
    Then the server uses authoritative metadata
    And the client claim does not expand disclosure permissions

  Scenario: An external event cannot silently include an unknown field
    Given an approved event contract includes orderRef and status
    When the producer introduces synthetic customerTaxId
    Then the new field requires review before external delivery
    And the authorized test consumer receives no unknown field bytes

  Scenario: A derived data copy preserves its source restrictions
    Given a synthetic source field has a restricted label
    When an ETL job copies and renames the field
    Then the destination retains appropriate classification
    Or the pipeline raises a label-propagation finding

  Scenario: Missing scanner permissions cannot produce a false green report
    Given the metadata connector lacks permission to inspect a source
    When the monitoring cycle runs
    Then the source is reported unreachable or partially observed
    And the result is not presented as zero unlabeled data

  Scenario: A safe canary proves monitoring is operational
    Given an isolated synthetic asset deliberately has no label
    When the scheduled metadata scanner runs
    Then a finding reaches the approved test alert sink
    And the detector health indicator records the observation

  Scenario: A label approval alone does not close a risky finding
    Given a new restricted field was previously exported to analytics
    When a data owner approves the restricted label
    Then downstream copies and access paths require review
    Before the finding is marked fully verified

  Scenario: A reviewed exemption is not a public-data classification
    Given a synthetic test-only field has a bounded exemption
    When label reconciliation runs
    Then the exemption is applied only in its approved scope
    And the field is not automatically treated as public for export

  Scenario: Authorized workflow remains functional
    Given a valid order status field is approved for notification
    When an order status event is published
    Then the approved minimal event reaches the test consumer
    And no unrelated raw customer field is transmitted

  Scenario: Old restore cannot reopen unsafe use
    Given a backup contains an old unlabeled sensitive field
    And the current policy classifies it as restricted
    When the backup is restored into an isolated test environment
    Then current labels, access policies, and restrictions are applied
    Before serving or external exports are enabled
~~~

### 36.1. Gherkin không tự là implementation

Các Given/When/Then cần nối tới source discovery, catalog API, rules, event gateway, ticket sink, test DB và restore harness thực. Script chỉ viết “Then alert raised” mà không kiểm actual sink không chứng minh hệ thống giám sát.

### 36.2. Không seed real customer leaks

Canaries phải dùng data giả, fake.invalid recipients và nonfunctional secrets. Không cố chép production PII sang staging để kiểm classifier.

### 36.3. Tách visible results và provider internals

Gherkin chỉ xác minh assets/sinks test có thể quan sát; provider-managed backups hoặc offline recipients cần contract/attestation/UNKNOWN rõ.

## 37. JUnit/Spring Boot-style test harness

### 37.1. Missing label blocks unsafe export

~~~java
// Conceptual JUnit-style pseudocode with project-specific ports.
@Test
void unknownFieldCannotReachExternalRecipient() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var payload = SyntheticOrder.withUnlabeledField(
        "FAKE_NEW_PRIVATE_MARKER_A");

    assertThatThrownBy(() ->
        externalGateway.exportOrder(actor, payload))
        .isInstanceOf(DataClassificationReviewRequiredException.class);

    assertThat(fakeProvider.receivedRequests()).isEmpty();
    assertThat(findingRecorder.hasUnlabeledFieldFinding()).isTrue();
}
~~~

### 37.2. Canary demonstrates detector health

~~~java
@Test
void unlabeledCanaryReachesApprovedAlertSink() {
    testSourceCatalog.seedUnlabeledSyntheticField(
        "DEMO_CANARY_FIELD");

    monitoringJob.runSingleTestCycle();

    assertThat(metadataConnector.probeSucceeded()).isTrue();
    assertThat(alertSink.receivedFindingFor(
        "DEMO_CANARY_FIELD")).isTrue();
}
~~~

Đây là pseudocode, không compile-ready. Test actual connector/job/sink, không để mocks trả true vô điều kiện.

### 37.3. Mislabel conflict remains restricted

~~~java
@Test
void publicTagCannotDowngradeRestrictedCatalogLabel() {
    var asset = SyntheticAsset.withTag("PUBLIC");
    approvedCatalog.setLabel(
        asset.reference(), "RESTRICTED_PERSONAL");

    var verdict = reconciliation.check(asset);

    assertThat(verdict.isConflict()).isTrue();
    assertThat(egressGateway.canPublishToPublic(asset)).isFalse();
}
~~~

### 37.4. Avoid scanner self-leak

~~~java
@Test
void findingLogsContainNoSyntheticSecret() {
    contentScanner.scanSyntheticFixture(
        "FAKE_TEST_SECRET_NOT_VALID");

    assertThat(auditSink.safeHeartbeatObserved()).isTrue();
    assertThat(auditSink.capturedText())
        .doesNotContain("FAKE_TEST_SECRET_NOT_VALID");
    assertThat(findingsRepository.hasSafeMetadataResult()).isTrue();
}
~~~

### 37.5. Positive workflow

~~~java
@Test
void approvedStatusFieldRemainsPublishable() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var event = SyntheticOrderStatus.approved();

    outboundService.sendStatus(actor, event);

    assertThat(fakeProvider.approvedStatusMessages()).hasSize(1);
    assertThat(fakeProvider.containsForbiddenFields()).isFalse();
}
~~~

### 37.6. Limits

Mock-based tests không chứng minh DLP vendor detection, read-replica security, cloud object versions hoặc provider backups. Thêm integration tests theo source/backend đúng phiên bản; báo test coverage thật.

## 38. CI/CD: kiểm tra labels trước schema và feature release

### 38.1. Khi nào chạy gate?

| Thay đổi | Kiểm tra |
|---|---|
| Add database column | Classification, owner, purpose |
| Rename column/JSON path | Lineage and label propagation |
| Add API DTO field | Field allowlist, recipient scope |
| Add event schema/header/key | New data type/classification |
| Add object export | File labeling and lifecycle |
| Add ETL destination | Derived class/access/copy inventory |
| Add third-party SaaS feature | Purpose/recipient terms |
| Add AI/vector index | Source sensitivity and outputs |
| Update SDK/logging | Raw capture and metadata |
| New test dataset | Synthetic/provenance |
| New cloud region/account | Independent discovery coverage |
| Retention/deletion change | Copies and restore behavior |
| Policy label reclassification | Legacy target re-review |
| Detector rule update | Precision/recall regression |

### 38.2. CI flow

~~~mermaid
flowchart LR
    P["Schema/API/dataflow change"] --> I["Data asset and field diff"]
    I --> L["Classify new fields and owner"]
    L --> C["Check purpose and lineage"]
    C --> T["Synthetic privacy + functionality tests"]
    T --> G{"All required gates passed?"}
    G -- "No / unknown high risk" --> X["Block release or approved exception"]
    G -- "Yes" --> R["Deploy controlled"]
    R --> M["Runtime discovery and drift alerts"]
~~~

### 38.3. Không tin chỉ vào repository annotations

Manual SQL, cloud console uploads, new SaaS feature toggles hoặc dynamic events có thể phát sinh ngoài code review. Runtime discovery/periodic reconciliation vẫn cần.

### 38.4. Test failure path

Một exporter có thể bỏ field thừa ở happy path nhưng log full request khi provider 500. CI nên test timeout/error/invalid schema/retry/DLQ, không chỉ serializer DTO.

### 38.5. Lỗi connector không được làm CI xanh

Nếu catalog unavailable, policy nên fail/defer risk-sensitive change hoặc áp approved cached schema theo giới hạn rõ. Không auto assume no unlabeled data.

## 39. Runbook giám sát thường kỳ

### 39.1. Đầu chu kỳ

1. Xác định phạm vi accounts, regions, environments, source types.
2. Kiểm connector health, credentials, last success và lag.
3. Kiểm synthetic canary end-to-end khi có.
4. Đối soát independent discovery với catalog inventory.
5. Tìm unknown/unlabeled/invalid/stale/missing-owner assets.
6. Tìm label-loss qua lineage và new copies.
7. Deduplicate/aggregate findings theo root cause.
8. Triage risk/exposure/recipient/purpose.
9. Gán owner, review deadline và safe interim controls.
10. Theo dõi remediation, propagation và tests.
11. Publish dashboard với denominator/known unknowns.
12. Escalate scanner outage và overdue high-risk cases.

### 39.2. Khi phát hiện field mới

Không scan full table ngay theo phản xạ. Kiểm schema, data owner và approved purpose; khi metadata không đủ, dùng protected bounded content inspection. Gắn candidate/review, không tự PUBLIC.

### 39.3. Khi owner không phản hồi

Dùng fallback owner/escalation, restrict high-risk exports và ghi decision. Không tự chuyển sang EXEMPT để tránh SLO violation.

### 39.4. Khi source unreachable

Giữ last known state với timestamp và mark coverage degraded/UNKNOWN. Không báo “hôm nay không có findings” như clean pass.

### 39.5. Khi sửa xong

Kiểm catalog version, runtime policy, source/copy labels, approved test outcomes, historical exposure/copy assessment và planned recheck trigger. Đóng finding theo đúng verified scope.

## 40. Runbook incident: unlabeled data đi ra ngoài scope

### 40.1. Tín hiệu cấp cao

- Unclassified field chứa active credential đã được gửi provider.
- Object export unlabeled được public/download.
- New API field chưa phân loại lọt tới tenant khác.
- Warehouse/AI model nhận data vượt approved purpose.
- Logs/telemetry chứa raw personal data do labeling gate bị bypass.
- Label propagation thất bại, cả một topic có restricted content nhưng tag PUBLIC.

### 40.2. Containment

1. Xác định source, data categories, asset/field version và time range.
2. Chặn unsafe egress/public sharing và các jobs tiếp tục tạo copy, cân nhắc business continuity.
3. Revoke/rotate active secrets nếu có khả năng đã bị lộ.
4. Xem verified tenants/records/recipients đã truy cập theo audit evidence, không đoán.
5. Inventory downstream copies: broker, DLQ, warehouse, SaaS, search, logs, snapshots, exports.
6. Bảo vệ evidence tối thiểu, không gửi raw sample vào general incident chat.
7. Nhóm security/privacy/legal/business xác định nghĩa vụ theo bối cảnh.
8. Fix authoritative label, fieldset, runtime policy và pipeline root cause.
9. Xử lý restriction/deletion per target theo scope, preserve valid holds.
10. Chạy synthetic regression và actual boundary tests trước re-enable.
11. Báo confirmed/suspected/unverified exposure, timeline, residual copies và owner.

### 40.3. Không chỉ đổi nhãn sau sự cố

Nếu raw payload đã tới partner, thêm RESTRICTED tag trên primary DB không xóa past disclosure hoặc recipient logs. Cần follow-up theo hợp đồng/lifecycle và incident handling.

### 40.4. Phân loại sự cố có authority

Không tự kết luận một finding unlabeled nhất định phải thông báo regulator; nghĩa vụ phụ thuộc dữ liệu, sự kiện thực, khuôn khổ áp dụng và deadlines. Điều tra với nhóm có thẩm quyền.

### 40.5. Học từ nguyên nhân

Bổ sung controls trước tạo/đưa dữ liệu ra ngoài, cải thiện detector health, independent inventory, rule tests và team workflow. Không chỉ đặt alert threshold thấp hơn, gây thêm noise mà không sửa issue.

## 41. Nhãn dữ liệu và retention, deletion, restore

### 41.1. Nhãn ảnh hưởng tới retention nhưng không quyết định tất cả

Classification có thể là input cho retention, masking và access. Nhưng hai datasets cùng RESTRICTED có thể có **mục đích và retention anchors khác nhau**. Không tự đặt mọi field RESTRICTED cùng một TTL khi nghĩa vụ hoặc mục đích khác.

### 41.2. Unlabeled không được giữ vô hạn

Một dữ liệu chưa phân loại nhưng đã tồn tại trong logs, exports hoặc test copies cần có interim restriction và **review/cleanup path**. Không dùng UNKNOWN để trì hoãn quyết định retention vô thời hạn.

### 41.3. Xóa source và bản sao

Một subject deletion request hợp lệ có thể cần propagate tới database, caches, search, data lake, warehouse, CDN, AI-derived indexes, provider/SaaS và backups theo scope. Nếu label thiếu, inventory/lineage càng quan trọng để không bỏ sót sink.

### 41.4. Restore historical snapshot

~~~mermaid
flowchart TD
    B["Historical backup containing old label state"] --> R["Isolated restore"]
    C["Current label, restriction, IAM and retention catalog"] --> G["Reconciliation gate"]
    R --> G
    G --> L["Apply latest approved classifications"]
    L --> P["Reapply resource/field restrictions and purge rules"]
    P --> V["Synthetic negative and positive tests"]
    V --> S["Controlled serving/egress enablement"]
~~~

### 41.5. Không dùng nhãn cũ từ backup làm authoritative

Restore old catalog/DB có thể đưa lại nhãn PUBLIC cho field hiện được RESTRICTED, đồng thời hồi sinh credentials/records đã revoke. Current authoritative policy phải được áp trước serving/exports.

### 41.6. Phân biệt xóa với nhãn

Việc xóa metadata label không xóa bytes. Một SQL DELETE không chứng minh WAL/snapshots/remote copies đã physically erased. Báo evidence theo từng target và backend capability.

### 41.7. Legal hold

Khi có approved preservation obligation, giữ đúng case/data scope với restricted ordinary use. Không xóa evidence trái hold, cũng không dùng hold để cho mọi người đọc data chưa phân loại.

### 41.8. Deletion evidence

~~~text
AssetRef
Source/Copy lineage
Approved request and authority
Active read restriction outcome
Primary delete/cleanup status
Downstream targets and acknowledgments
Backup/DR residual window
Legal hold status
Unknown recipients/unverified copies
EvidenceRef and policy version
~~~

Không đưa raw subject data vào general cleanup report.

## 42. Case study: cột mới không có nhãn lọt vào ETL và API

### 42.1. Bối cảnh

Một nền tảng đặt hàng đa tenant dùng PostgreSQL-like Orders DB, Spring Boot API, Kafka-style event bus, analytics warehouse, cloud object storage, search index và một dịch vụ notification bên thứ ba.

Nhóm product thêm field **customerContactPreferenceDetails** để phục vụ hỗ trợ đơn hàng. Field là free text/JSON chứa thông tin liên hệ và đôi khi ghi chú nhạy cảm.

### 42.2. Thiết kế trước sự cố

~~~text
Orders DB:
  orderRef: INTERNAL_LINKABLE
  status: INTERNAL
  customerEmail: RESTRICTED_PERSONAL
  customerContactPreferenceDetails: [NO LABEL]

API:
  OrderDto generated from full entity

Kafka:
  ORDER_UPDATED includes full OrderDto

ETL:
  SELECT * from orders into raw warehouse

Analytics:
  dashboard query and CSV export

Telemetry:
  logs full request body on errors
~~~

### 42.3. Rủi ro xuất hiện theo từng lớp

1. Catalog chưa biết field mới nên DLP thiếu rule.
2. Generic serializer đưa field vào API response.
3. Event producer publish field cho mọi consumer trên shared topic.
4. ETL tự copy cột vào warehouse landing.
5. CSV export có thể gửi tới analyst ngoài approved purpose.
6. Error path có thể ghi field vào log collector.
7. Test dataset định kỳ từ production copy field không sanitized.
8. Cloud object versions/backup giữ dữ liệu sau khi UI được sửa.

### 42.4. Timeline giả định

~~~text
T1: Developer adds free-text field in a migration.
T2: Schema change deploys without field classification.
T3: Runtime discovery sees new field and raises finding.
T4: Data governance identifies RESTRICTED_PERSONAL content.
T5: API/ETL egress are restricted, root cause examined.
T6: Source label approved; projections and propagation fixed.
T7: Historical copies/exports reviewed.
T8: Synthetic regression and operational tests pass.
T9: Finding closed only to the verified scope.
~~~

### 42.5. Detection design

~~~mermaid
flowchart TD
    A["DB migration adds new field"] --> D["Schema diff detector"]
    A --> P["API and ETL actual outputs"]
    D --> F["UNLABELED_NEW_FIELD finding"]
    F --> O["Order data owner + security review"]
    O --> C["Approved classification and purpose"]
    C --> S["Minimal DTO and ETL projection"]
    S --> V["Source, API, warehouse, log verification"]
    P --> H["Historical copy impact analysis"]
    H --> V
    V --> X["Scoped closure or residual backlog"]
~~~

### 42.6. Immediate containment

Không nhất thiết phải drop production table. Có thể tạm chặn external export/new field trong serializers, áp field-level permission, giữ restricted landing zone và prevent logging; quyết định theo runtime needs và owner authority.

### 42.7. Source-side remediation

Trước:

~~~java
// Anti-pattern: sends any newly added field automatically.
return ResponseEntity.ok(orderEntity);
~~~

Sau, minh họa:

~~~java
record OrderStatusResponse(
    String orderReference,
    String statusCode
) {}

public OrderStatusResponse toApprovedStatus(Order order) {
    return new OrderStatusResponse(
        order.reference(), order.statusCode());
}
~~~

Mã minh họa không có full authorization implementation. Backend vẫn phải kiểm current tenant/resource/purpose và outgoing headers/logs.

### 42.8. ETL remediation

Trước:

~~~sql
-- Dangerous for reviewed analytics contract:
SELECT * FROM orders;
~~~

Sau:

~~~sql
-- Approved projection for status KPI preparation.
SELECT
    order_status,
    product_group,
    DATE_TRUNC('day', placed_at) AS day_bucket
FROM orders
WHERE placed_at >= :approved_start
  AND placed_at < :approved_end;
~~~

Output có thể vẫn linkable theo nhóm nhỏ; aggregator/disclosure review cần riêng. Không tự gửi raw rows sang public analytics chỉ vì bỏ email.

### 42.9. Tests

- Source catalog có label approved đúng schema version.
- DTO actual bytes không có fake marker free-text.
- Kafka/CDC topics đúng fieldset và recipients.
- ETL raw landing có restricted classification/cleanup.
- Warehouse view không tự export field.
- Log sink được kích hoạt và không thấy synthetic secret marker.
- Old exports được review với known recipients.
- Approved order status workflow vẫn hoạt động.
- Restore old snapshot được current label/permissions reconcile.

### 42.10. Kết luận về incident

Finding UNLABELED là confirmed control gap. Nếu chứng cứ cho thấy field đã gửi tới third-party ngoài approved purpose, cần xử lý incident phù hợp. Nếu không có evidence external transfer, không tự tuyên bố đã có breach nhưng vẫn ghi unknowns và các đường chưa kiểm được.

## 43. Những trường hợp khó và quyết định xử lý

### 43.1. Dataset có nhãn cấp asset nhưng field thiếu nhãn

Một asset-level RESTRICTED có thể làm guard bảo thủ cho cả bảng, nhưng governance field mapping vẫn thiếu. Không báo field coverage=100% chỉ vì asset tag tồn tại.

### 43.2. Data PUBLIC hợp lệ nhưng catalog không đồng bộ

Metadata discovery thấy NULL do API cache. Kiểm authoritative source/policy version, giải quyết connector lag và false positive; không biến status thành CLOSED nếu source thật chưa áp nhãn.

### 43.3. Thông tin “anonymized” từ vendor

Nếu vendor đã de-identify một dataset, cần hiểu phương pháp, linkability, re-identification obligations và output recipients. Không tự gắn PUBLIC bằng một self-attestation marketing thiếu kiểm chứng.

### 43.4. Data ở storage bất biến

Một immutable backup có field chưa phân loại không nhất thiết được sửa từng row. Label source/backup set và current recovery policy, giới hạn restore/use và chứng minh theo khả năng backend.

### 43.5. Label taxonomy thay đổi

Một tổ chức đổi INTERNAL_CONFIDENTIAL thành RESTRICTED_INTERNAL. Migration label phải preserve meaning, permissions, lineage và audit; không biến invalid enum thành PUBLIC.

### 43.6. Legacy unmanaged dataset

Đã không còn owner/metadata từ nhiều năm. Khởi đầu với independent discovery và risk triage, quarantine/export restriction khi cần, tìm owner/retention, cân nhắc deletion nếu hết purpose và có authority.

### 43.7. AI/ML training corpus lâu năm

Corpus có thể chứa sources chưa label và embeddings/derived artifacts không track lineage. Không chỉ thêm field label vào training manifest rồi suy model không còn thông tin. Cần processing purpose/copy review và remediation theo khả năng.

### 43.8. Label chính thức bị mất do đổi tên

Một migration đổi column user_email thành contact_primary nhưng không preserve field mapping. Tự so type/value similarity có thể gợi ý lineage; cần xác minh, tránh auto-lower classification.

### 43.9. Monitoring quét nhưng source không thể cho quyền

Dùng metadata/assurance của provider nếu có; nêu unreachable scope, risk, owner và alternative control. Không circumvent permissions bằng credential chia sẻ hoặc raw export không được duyệt.

### 43.10. Alert mới nhưng dữ liệu có thể không cần tồn tại

Thay vì chỉ classify, hỏi **vì sao field được thu thập và giữ**. Nếu không cần, có thể remove collection, delete scoped data/copies và giảm gánh phân loại, theo quyền và retention policy.

## 44. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| NULL label nghĩa PUBLIC | Fail-open disclosure | Unknown-risk policy |
| Tính coverage từ catalog tự thân | Quên shadow assets | Independent discovery |
| Chỉ đo bảng có nhãn | Field mới vẫn thiếu | Field-level coverage |
| Quét thất bại coi 0 findings | False green | Connector health status |
| Dựa chỉ tên cột | Bỏ sót JSON/free text | Metadata + protected detection |
| Quét raw mọi records không cần | Tạo new data copies | Metadata-first, bounded sampling |
| Gửi samples lên AI bất kỳ | Third-party transfer mới | Approved classifier/purpose |
| ML confidence cao = authoritative | Misclassification | Calibration/review |
| Dùng một detector làm ground truth cho chính nó | Metrics ảo | Independent labeled fixtures |
| Tất cả JSON metadata.* là INTERNAL | Hidden sensitive fields | Dynamic path/schema guard |
| Gắn INTERNAL cho mọi field để đạt KPI | Under-protection | Owner/class review |
| Auto PUBLIC cho data aggregate | Inference | Disclosure analysis |
| Tokenized data luôn public | Mapping/linkage | Context-aware classification |
| Asset label đủ cho mọi fields | New fields không được kiểm | Multi-granularity catalog |
| UI mask là source đã sạch | Backend raw vẫn còn | Source/copy control |
| Thêm nhãn là xóa past leak | Historical copies còn | Impact assessment |
| Tag file current version áp mọi versions | Old copies không nhãn | Version-aware inventory |
| Kafka consumer filter sau poll là an toàn | Raw đã tới consumer | Pre-delivery projection |
| DLP scan PASS nghĩa không có PII | False negatives | Coverage and limitations |
| Tests dùng production secrets | Tạo leak để kiểm | Synthetic canaries |
| Alert chứa real email | Monitoring self-leak | Safe finding references |
| Metrics label dùng customerId | PII/cardinality | Service/category labels |
| Shared scanner service account READ_ALL | Blast radius lớn | Least-privilege sampling |
| Exemption không hạn | Thoát policy vĩnh viễn | Scoped expiry and owner |
| Scanner heartbeat process là đủ | Ticket sink có thể chết | End-to-end canary |
| Chỉ sửa label trên source | Derived copies còn lỗi | Propagate/verify |
| Public export sai nhưng không xem past recipients | Miss impact | Timeline/copy graph |
| Xóa column nghĩa backup sạch | WAL/snapshot còn | Backend-aware lifecycle |
| Restore tin old catalog | Reopen revoked rights | Current policy reconciliation |
| Gán risk severity bằng label duy nhất | Thiếu exposure context | Risk dimensions |
| Ticket đóng khi owner nhập nhãn | Enforcement chưa sửa | Test-based closure |
| Một dashboard 100% nghĩa toàn công ty sạch | Unknown sources | Denominator and gaps |
| Tắt rule nhiều alert | Blind spots | Dedup/root cause |
| Không có owner thì bỏ finding | Orphan tồn tại | Fallback/escalation |
| Security-only ownership | Business purpose thiếu | Data owner involvement |
| CI PASS nên bỏ runtime scans | Manual changes/dynamic data | Periodic reconciliation |
| Provider có DPA nên labels đầy đủ | Contract không là inventory | Service-specific evidence |

## 45. Bài tập thực hành: xây monitoring pipeline cho unlabeled data

**Tình huống:** Một learning-commerce platform dùng Orders DB, Customers, PostgreSQL-like warehouse, object storage, Kafka-style topics, Spring Boot APIs, monitoring/APM, CI test artifacts, CRM SaaS và AI support.

### 45.1. Nhiệm vụ

1. Xác định assets/fields/copies thuộc phạm vi phải có nhãn.
2. Viết taxonomy UNLABELED, UNKNOWN, STALE, LOST, MISLABELED và EXEMPT.
3. Lập discovery inventory độc lập với label catalog.
4. Xác định owner/fallback owner cho DB, API, broker, object, SaaS.
5. Thiết kế source schema diff cho field mới customerTaxId.
6. Xây label propagation contract từ DB sang warehouse/CDC.
7. Tạo controlled content inspection cho JSON/text mới.
8. Chỉ ra failure modes khiến scanner thấy zero findings giả.
9. Tạo synthetic canary và end-to-end alert test.
10. Thiết kế safe finding payload không chứa raw contact/secret.
11. Chọn priority tier cho public object, internal staging và backup.
12. Mô hình hóa finding lifecycle, review và exception expiry.
13. Xây SQL inventory/field label/finding queries.
14. Viết YAML monitoring policy và rule unknown-field egress.
15. Thêm tests cho client-provided PUBLIC header và fake secret.
16. Thêm test legitimate status notification vẫn hoạt động.
17. Xem retention/deletion của original và derived copies.
18. Đề xuất cách kiểm historical exports trong unlabeled interval.
19. Xây dashboard với denominator, unreachable sources và SLO.
20. Viết incident runbook khi unclassified raw data đã gửi CRM vendor.

### 45.2. Gợi ý đáp án

~~~text
Monitoring scope:
  db columns, dynamic JSON, API fields, event schemas, object files
  ETL landing, warehouse, logs, test artifacts, derived copies

Discovery:
  metadata-first from independently listed sources
  reconcile against authoritative field catalog
  content inspection only by approved scoped job

Finding:
  assetRef + fieldPath + policyVersion
  status = CONFIRMED_UNLABELED
  owner = relevant data owner
  risk = source class suspicion + exposure/recipient
  evidence = safe metadata and checked boundaries

Handling:
  unknown field cannot silently enter external payload
  approved business status event still works
  prior copies reviewed when sensitive label discovered

Validation:
  synthetic detector canary
  test wrong public downgrade
  test schema drift, headers/logs, ETL propagation
  audit no raw marker, verify collector activated

Reporting:
  field coverage over actual discovered fields
  separate unreachable sources and unknowns
  track time-to-detect, owner, remediation, recurrence
~~~

### 45.3. Tiêu chí nghiệm thu

- Không coi thiếu nhãn là PUBLIC.
- Phân biệt nhãn được đề xuất và nhãn authoritative.
- Mẫu số coverage đáng tin cậy, có source health và unknowns.
- Scanner không tạo thêm raw data leak.
- Detection bao phủ schema, lineage, runtime và copies.
- Có owner, triage, restrictions và closure tests.
- Positive/negative paths đều được quan sát.
- Retention/deletion/restore không bỏ sót data lifecycle.
- Audit và dashboard trình bày giới hạn đúng thực tế.

## 46. Checklist triển khai Unlabeled data monitoring

- [ ] Đã xác định đơn vị asset, field, record group và copy cần label.
- [ ] Có taxonomy/phân biệt UNLABELED, UNKNOWN, STALE, LOST và MISLABELED.
- [ ] Không mặc định missing label = PUBLIC.
- [ ] Data classification và data owner là nguồn authoritative.
- [ ] Candidate labels từ detector không tự thành approved.
- [ ] Valid exemptions có scope, owner và review date.
- [ ] Có independent inventory discovery thay vì chỉ query catalog.
- [ ] Asset/field coverage có denominator rõ.
- [ ] Có báo cáo unreachable/unscanned sources.
- [ ] Scanner health và last successful scan được giám sát.
- [ ] Có end-to-end synthetic canary/activation check.
- [ ] Metadata-first trước raw content scan.
- [ ] Content sampling có authority, scope, budget và protected execution.
- [ ] Không gửi raw samples tới unapproved AI/third parties.
- [ ] Logs, metrics, tickets không chứa raw personal data/secrets.
- [ ] Có detection cho schema/JSON/nested fields mới.
- [ ] CI kiểm data field annotations và purpose mapping.
- [ ] Runtime discovery bắt manual/dynamic changes ngoài CI.
- [ ] API/message outbound chỉ dùng approved fieldsets.
- [ ] Broker tenant/consumer scope thực thi trước raw delivery.
- [ ] Headers, topic keys, tracing baggage cũng được kiểm.
- [ ] Dữ liệu được gắn nhãn đúng qua CDC/ETL/warehouse.
- [ ] Copies, exports, files, logs và backups có lineage/classification.
- [ ] Derived AI/analytics dữ liệu không tự coi PUBLIC.
- [ ] Staging/test data có provenance, synthetic-first.
- [ ] Provider-managed copies có visibility/attestation limitations.
- [ ] Severity kết hợp data class, exposure và recipients.
- [ ] Findings được dedup nhưng vẫn ghi affected scope.
- [ ] Mỗi finding có owner/fallback, priority, deadline và state.
- [ ] High-risk unknown egress có safe restriction/defer.
- [ ] Không auto-label INTERNAL để giảm alert volume.
- [ ] Label fixes trigger access/masking/retention updates.
- [ ] Copy-history impact review khi nhãn được gắn muộn.
- [ ] Có tests cho label conflict/downgrade và invalid values.
- [ ] Có test scanner 403/unreachable/partial scan.
- [ ] Có kiểm precision/recall trên independent synthetic ground truth.
- [ ] False-positive suppression có owner, scope, hạn.
- [ ] Có positive tests cho workflow hợp lệ.
- [ ] Finding chỉ đóng sau enforcement/propagation verify khi cần.
- [ ] Retention/deletion của data unknown không bị bỏ mặc.
- [ ] Restore áp current authoritative labels/restrictions.
- [ ] Legal hold không bị hiểu thành quyền general use.
- [ ] Audit evidence nêu scope, checked sinks và gaps.
- [ ] Dashboard trình bày denominators/connector health.
- [ ] Incident runbook cho external leak và secret rotation.
- [ ] Chủ sở hữu tính hiệu lực của label/policy sau schema change.
- [ ] Khi data không còn cần thiết, cân nhắc ngừng thu thập/xóa hợp lệ.
- [ ] Không coi full content/security QA đã được thực hiện chỉ vì technical write PASS.

## 47. Tổng kết

**Unlabeled data** là tín hiệu quan trọng về **khoảng trống giữa tài sản dữ liệu thực và khả năng phân loại/quản trị được xác minh**. Thiếu nhãn có thể xuất hiện ở database field mới, dynamic JSON, API/message schema, logs, ETL, object storage, test artifacts, SaaS, backups và các representation được sinh bởi analytics/AI.

Mười điều cần ghi nhớ:

1. **Thiếu nhãn không có nghĩa là công khai.** Đánh dấu UNKNOWN/REVIEW_REQUIRED và dùng controls phù hợp rủi ro.
2. **Định nghĩa đúng mẫu số.** Coverage phải so với discovery thực tế, không chỉ catalog đã có nhãn.
3. **Metadata-first, content scan có thẩm quyền.** Scanner không được trở thành hệ thống sao chép raw vô hạn.
4. **Bắt schema drift từ sớm.** Field mới không tự được gửi qua API/ETL/CDC/third party.
5. **Labels phải theo dữ liệu qua lineage.** Copy, view, export, embedding và backup không tự mất nghĩa vụ.
6. **Giám sát cả sức khỏe scanner.** Zero finding khi connector lỗi không phải chứng minh an toàn.
7. **Triage theo exposure và purpose.** Một unlabeled public export khác một synthetic field nội bộ có exemption.
8. **Sửa root cause và kiểm chứng.** Gắn tag chưa đủ nếu permissions, egress hoặc historical copies còn sai.
9. **Đo chất lượng chứ không chỉ số nhãn.** Precision/recall, detection lag, open risk, recurrence, checked sinks và unknowns đều cần.
10. **Vòng đời liên tục.** Retention, deletion, legal hold, restore và quyền recipient phải được reconcile với classification hiện hành.

**Ghi nhớ:** Khi gặp một dataset hoặc field không có nhãn, đừng hỏi đơn giản **“gắn INTERNAL có xong không?”**. Hãy hỏi **“nguồn dữ liệu này ở đâu, có owner và purpose nào, vì sao không có nhãn hợp lệ, đã được sao chép tới ai, chính sách nào đang fail-open, detector có thật sự quan sát được không, và bằng chứng nào xác nhận remediation đã hiệu lực?”**. Monitoring tốt biến câu trả lời thành **inventory, phát hiện liên tục, owner review, safe restrictions, label propagation, lifecycle controls và evidence có phạm vi**, không phải chỉ một bảng thống kê màu xanh.
