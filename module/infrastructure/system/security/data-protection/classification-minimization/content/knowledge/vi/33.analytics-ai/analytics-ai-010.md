# Data lineage cho dataset

Trong chương **Analytics và AI** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **data lineage cho dataset** là việc ghi nhận và truy vết **dataset được tạo từ đâu, đã đi qua phép biến đổi nào, sử dụng những phiên bản dữ liệu nào, được vật chất hóa hoặc sao chép đến đâu và ai chịu trách nhiệm đối với từng bước**. Lineage giúp người học thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm và mục đích sử dụng đến phạm vi chia sẻ, masking, retention, xóa và bảo vệ dữ liệu trong log, bản sao, dữ liệu thử nghiệm và quy trình AI.

Ví dụ hệ thống giao hàng có bảng đơn hàng, bảng địa chỉ, sự kiện vận chuyển và log hỗ trợ. Một pipeline đưa chúng vào data warehouse, kết hợp thành báo cáo vận hành, sau đó tạo feature set dự báo giao muộn, tập huấn luyện và một dashboard. Nếu số điện thoại bị xóa theo một yêu cầu hợp lệ ở nguồn, câu hỏi không dừng ở lệnh DELETE trên bảng đầu tiên: **dataset downstream, cache, export, feature store, training snapshot, vector index hoặc bản sao đối tác nào còn chứa hoặc suy ra được thông tin liên quan?** Lineage tạo bản đồ để đánh giá; retention/deletion workflows và bằng chứng thực thi mới xác nhận được kết quả xử lý.

Bài này tập trung vào lineage **cho dataset** thay vì chỉ lineage của một file ETL hoặc một cột. Nội dung phân biệt metadata được khai báo với bằng chứng vận hành, dataset-level với column/row-level, transformation với copy, lineage lịch sử với quyền truy cập hiện hành. Các tên bảng, schema, nhãn, thời điểm và chính sách trong ví dụ là giả định kỹ thuật, **không tự là quy định pháp luật, lịch retention hay cấu hình sản xuất được phê duyệt**.

> **Nguyên tắc:** Lineage đúng phải trả lời được **nguồn – biến đổi – phiên bản – nơi đến – mục đích – chủ sở hữu – độ tin cậy – nghĩa vụ dữ liệu**. Không biến catalog lineage thành một kho raw PII mới; không coi việc đã vẽ một cạnh dữ liệu là bằng chứng bản sao có quyền, đã xóa, không còn lưu ở backup hoặc an toàn để dùng cho AI.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích dataset lineage, provenance, data catalog, data flow, copy inventory và dependency graph.
2. Thiết kế mô hình **dataset node, dataset version, job/run, input/output edges, field/row lineage và transformation metadata**.
3. Xác định điểm thu thập lineage từ **ingest, CDC, ETL/ELT, SQL, BI, feature engineering, model training, batch/streaming, export và RAG**.
4. Phân biệt các cạnh **DERIVED_FROM, COPIED_FROM, AGGREGATED_FROM, JOINED_FROM, FILTERED_FROM, MASKED_FROM, EXPORTED_TO** và hành vi phát sinh nghĩa vụ.
5. Theo dõi **classification, C/I/A, purpose, compartment, access, tenant, recipient, retention, deletion và legal hold** theo đúng scope.
6. Hiểu vì sao phép join/aggregation/pseudonymization không tự biến output thành Public hoặc Anonymous.
7. Thiết kế event/manifest lineage theo **dataset version, schema version, code/config version, watermarks, run ID và snapshot refs**.
8. Xây dựng phương án **impact analysis, subject/deletion propagation, restore/replay gate và discovery bản sao không đăng ký**.
9. Dùng **SQL, YAML, JSON, Java/Spring Boot, pseudocode và Mermaid** để mô tả pipeline.
10. Đánh giá tính đúng và đủ của lineage bằng **coverage, freshness, attribution, confidence, exceptions và observed evidence**.
11. Kiểm soát metadata nhạy cảm, cross-tenant isolation, việc lộ SQL literals và quyền truy vấn lineage.
12. Thiết kế kiểm thử, monitoring, runbook, case study và checklist triển khai cho dataset dùng trong analytics/AI.

## 2. Data lineage cho dataset là gì?

Một dataset có thể là bảng quan hệ, partition, view/materialized view, tập Parquet trong object storage, CSV export, tập feature, training corpus, index documents, vector store hoặc tập events. **Dataset lineage** ghi nhận các mối quan hệ hình thành/điều chỉnh những dataset này qua thời gian.

Một đơn vị lineage tối thiểu thường gồm:

- **Source dataset**: dữ liệu hoặc bản sao đầu vào được đọc.
- **Processing job/run**: phép xử lý với code/config và môi trường.
- **Output dataset**: kết quả được tạo hoặc cập nhật.
- **Relationship**: loại biến đổi, dependency, projection và scope.
- **Time/version**: đầu vào/đầu ra nào tại thời điểm nào.
- **Owner/purpose/evidence**: ai chịu trách nhiệm, vì sao dùng và biết từ đâu.

### 2.1. Một đồ thị có hướng

Trong trường hợp phổ biến, lineage là đồ thị có hướng đi từ các input đến output. Nhưng lịch sử retry, replay, views tự tham chiếu hoặc periodic materializations có thể trông như chu trình nếu gộp mọi phiên bản thành một node. **Version-aware lineage** giúp phân biệt các vòng xử lý hợp lệ với một vòng phụ thuộc vô tình.

### 2.2. Không chỉ vẽ mũi tên

Mũi tên “orders → dashboard” không cho biết dashboard chứa mọi order hay chỉ tổng số, có phone hay không, cập nhật khi nào, đã xuất cho ai, hoặc được giữ đến ngày nào. Cần ghi transformation type, version và phạm vi fields/records nếu có thể.

### 2.3. Data lineage là metadata, không phải toàn dataset

Một lineage service thường chỉ cần object references, schema names được kiểm soát, field paths, transformation refs, run IDs, version IDs và evidence. Nó không nên copy toàn bộ hồ sơ khách để chứng minh quan hệ.

## 3. Phân biệt lineage với provenance, catalog, inventory và audit

| Khái niệm | Câu hỏi | Giá trị | Không tự chứng minh |
|---|---|---|---|
| **Data inventory** | Những tài sản dữ liệu nào tồn tại? | Phạm vi quản trị | Dataset được tạo từ đâu |
| **Data catalog** | Dataset có owner, schema, mô tả và nhãn gì? | Tìm kiếm/quản trị | Job thực tế đã chạy đúng |
| **Lineage** | Dữ liệu đi từ đâu qua bước nào đến đâu? | Impact/dependency map | ACL/xóa đã thực thi |
| **Provenance** | Bằng chứng về nguồn và quy trình tạo ra kết quả là gì? | Audit/reproducibility | Kết quả chắc chắn đúng về nghiệp vụ |
| **Data flow map** | Dữ liệu qua hệ thống/địa điểm/người nhận nào? | Trust boundaries | Độ hạt từng version/field |
| **Copy ledger** | Bản sao nào đã được ghi nhận/quan sát? | Retention/deletion scope | Bản ngoài quản lý đã biến mất |
| **Audit log** | Actor/action nào thực hiện lúc nào? | Accountability | Mọi downstream dependency có mặt |
| **Access policy** | Ai được phép đọc/chia sẻ/sửa/xóa? | Enforcement | Không còn bản ở hệ thống khác |
| **Data quality checks** | Output có đầy đủ/chính xác/nhất quán? | Reliability | Output tuân thủ purpose |
| **Model registry** | Model/version/artifacts nào tồn tại? | MLOps quản trị | Mọi training input đã truy vết đủ |

### 3.1. Khai báo khác quan sát

Một DAG khai báo job đọc orders, nhưng runtime job có thể dùng bản cached data, một bảng test hoặc phiên bản cũ. Lineage chỉ lấy từ source code là **declared lineage**; event thực thi có thể cho **observed lineage**. Cần hợp nhất có provenance và phát hiện drift.

### 3.2. Có lineage không tự là tuân thủ

Một graph có đầy đủ links nhưng node training_data có raw phone, không có purpose hoặc được share Public vẫn không phù hợp chính sách. Lineage hỗ trợ kiểm tra, không thay guardrails.

### 3.3. Bảo toàn độ tin cậy của bằng chứng

Một record “job finished” không tự chứng minh output hoàn chỉnh. Cần output manifest, schema/record counts, checkpoint/digest tùy use case và xử lý partial failures.

## 4. Dataset identity: tên, version và representation

Một dataset được gọi chung là orders có thể tồn tại ở nhiều hệ thống, phiên bản hoặc thời điểm. Nếu dùng tên này làm identity duy nhất, lineage dễ nhầm.

### 4.1. Các yếu tố định danh

- **Namespace/location**: catalog/database/schema/bucket/project/tenant phù hợp.
- **Logical datasetRef**: định danh bền vững của dataset trong catalog.
- **Physical representationRef**: bảng/view/object prefix/feature group.
- **Dataset versionRef**: snapshot ID, commit hash, table version, partition range.
- **Schema version**: cấu trúc field và kiểu dữ liệu.
- **Source version/watermark**: dữ liệu đầu vào đến mốc nào.
- **Run ID**: job instance và code/config đã dùng.
- **Lifecycle state**: active, superseded, held, deleted, unknown.
- **Classification/purpose**: ràng buộc không được tách khỏi bản.

### 4.2. Logical dataset khác physical copy

Một dashboard view và một table materialized có thể thuộc cùng logical product nhưng là hai nơi lưu khác nhau. Nếu chỉ lưu tên business product, có thể bỏ qua bản sao raw ở warehouse hoặc export.

### 4.3. Version dữ liệu khác version schema

Một dataset schema v3 có thể có hàng nghìn snapshot dữ liệu; ngược lại snapshot lịch sử có schema v2. Khi tái lập training job phải ghi cả hai. Không dùng timestamp của file làm chứng cứ snapshot hoàn toàn nhất quán.

### 4.4. ID và đường dẫn cũng có thể nhạy cảm

Tên object có email, phone, customer ID hoặc caseRef bí mật gây rò qua catalog. Dùng opaque refs trong lineage và mapping được phân quyền; không đưa raw identifiers vào metrics labels.

## 5. Mức độ hạt của lineage

| Mức | Mô tả | Ví dụ | Giới hạn |
|---|---|---|---|
| System-level | Luồng giữa hệ thống | Order DB → warehouse | Không biết dataset cụ thể |
| Dataset-level | Source/output datasets | orders → delivery_mart | Không biết field nào |
| Partition-level | Partition/time scope | orders/2026-11 | Không biết từng record |
| Column-level | Field source → output | order.status → delivery.status | Không chứng minh mọi row |
| Row-level | Record set/keys phụ thuộc nhau | orderRef R → output row R | Tốn chi phí, nhạy cảm |
| Cell/field-instance | Giá trị cụ thể chuyển đổi | Một giá trị phone được mask | Rất nhạy cảm/khó mở rộng |
| Model/feature-level | Features/training/model artifacts | features v5 → model v8 | Không tự xác định ảnh hưởng từng người |
| Recipient/copy-level | Dataset đi tới người nhận | CSV v2 → partner | Bản tải ngoài kiểm soát không chắc biết |

### 5.1. Không nhất thiết lưu row-level đầy đủ

Một warehouse có hàng tỷ rows nếu lưu mỗi quan hệ row-by-row có thể làm lineage graph rất lớn và tạo index cá nhân. Có thể dùng **predicate, partition range, snapshotRef và proof of transformation**; chỉ drill-down theo case được phép.

### 5.2. Metadata đủ cho câu hỏi cụ thể

Khi cần “schema change ảnh hưởng dashboard nào?”, dataset/column lineage thường đủ. Khi cần “xóa một subject có còn ở đâu?”, có thể phải kết hợp record membership index có quyền, deletion registry và runtime checks, không suy từ dataset-level mũi tên rằng tất cả rows đều chứa subject.

### 5.3. Coverage phải gắn với level

Một graph có 100% dataset edges không được báo “100% record-level lineage”. Báo chính xác loại coverage và giới hạn.

## 6. Mô hình graph node và edge

Một graph có thể dùng **dataset versions** và **job runs** làm nodes. Các cạnh phổ biến:

| Cạnh | Ý nghĩa | Điểm cần đánh giá |
|---|---|---|
| READS | Job đọc dataset version | Mức snapshot thực |
| WRITES | Job ghi output version | Atomicity/partial write |
| DERIVED_FROM | Output được tính từ input | Transform logic/code |
| COPIED_FROM | Bản sao cùng/khác representation | Owner/recipient/retention |
| FILTERED_FROM | Output lấy subset records | Điều kiện filter và policy |
| PROJECTED_FROM | Output chỉ lấy một số fields | Field allowlist và unknown |
| JOINED_FROM | Output kết hợp nhiều inputs | Risk of linkage/CIA |
| AGGREGATED_FROM | Output dùng group/aggregate | Small-group inference |
| MASKED_FROM | Output giảm hiển thị giá trị | Original/raw copies vẫn còn? |
| TOKENIZED_FROM | Giá trị được thay bằng token | Key/lookup quyền, linkability |
| TRAINED_ON | Model training dựa trên data versions | Training snapshot, scope, provider |
| EMBEDDED_FROM | Vector/chunk bắt nguồn tài liệu | Content/metadata deletion |
| EXPORTED_TO | Dataset/file gửi tới nơi nhận | Recipient and copy boundary |
| SNAPSHOT_OF | Snapshot tại một điểm | Restore/tombstones |
| REPLAYED_FROM | Rebuild từ event/history | Current obligations |
| CORRECTED_BY | Version có correction/addendum | Không sửa lịch sử âm thầm |

### 6.1. Cạnh READS không tự đồng nghĩa output chứa mọi field

Một job đọc phone để phát hiện vùng giao hàng nhưng output có thể chỉ chứa counts. Cần column lineage/purpose và review rủi ro khi output có thể suy ngược.

### 6.2. Loại cạnh không phải quyền chia sẻ

EXPORTED_TO ghi việc truyền dữ liệu; không chứng minh người nhận được phép hay đã xóa bản phía họ. Policy engine cần xác minh recipient, purpose và obligations riêng.

### 6.3. Có thể có nhiều cạnh giữa cùng hai nodes

Một job kết hợp dữ liệu từ source theo nhiều phép biến đổi. Cạnh phải có relationRef/runRef/version, không chỉ từ A tới B một lần.

## 7. Kiến trúc lineage cho dataset

~~~mermaid
flowchart TD
    A["Authoritative source datasets"] --> B["Ingestion/CDC and ETL/ELT jobs"]
    B --> C["Warehouse/lakehouse datasets"]
    C --> D["BI marts and exports"]
    C --> E["Feature engineering datasets"]
    E --> F["Training/evaluation dataset versions"]
    F --> G["Model artifacts and inference services"]
    C --> H["RAG documents/chunks/embeddings"]
    H --> I["Retrieval and AI outputs"]
    J["Run events, SQL parser, manifests, catalogs"] --> K["Lineage event intake"]
    B -. "run metadata" .-> K
    C -. "snapshot/version" .-> K
    F -. "dataset provenance" .-> K
    H -. "chunk mapping" .-> K
    K --> L["Metadata validation and normalization"]
    L --> M["Versioned lineage graph/catalog"]
    N["Classification/purpose/retention/hold registries"] --> M
    O["Deletion and access-control registries"] --> M
    M --> P["Impact analysis and governance checks"]
    M --> Q["Scoped review and deletion workflows"]
    P --> R["Owners, alerts and minimal audit"]
    Q --> R
~~~

### 7.1. Capture không nên sao raw payload

Lineage intake thu refs, schema/version, transformation, count/range, timestamps, policy/evidence refs. Không chuyển mọi source row sang lineage service. Một số metadata như SQL text, query literals, URL và column names có thể nhạy cảm; sanitize trước khi lưu.

### 7.2. Catalog là nơi điều phối, không phải storage thay thế

Một node trong graph đại diện một asset tồn tại ở storage cụ thể. Graph không tự xóa object, revoke IAM, mask field hoặc ngăn provider giữ bản sao.

### 7.3. Hệ thống thiếu event vẫn cần reconciliation

Nếu một pipeline không phát run events nhưng vẫn tạo file export hoặc staging table, chỉ dựa trên events sẽ bỏ sót copy. Kết hợp provider inventory và discovery độc lập để tìm unregistered outputs.

## 8. Ví dụ xuyên suốt: từ đơn hàng tới analytics/AI

Giả sử doanh nghiệp có Order Service, Delivery Service, CRM, Support Portal, warehouse, BI, feature store và một pipeline AI dự báo giao hàng muộn.

Dataset nguồn (giả lập):

| Dataset | Fields ví dụ | Mục đích gốc | Rủi ro |
|---|---|---|---|
| orders | orderRef, customerRef, status, completedAt | Quản lý đơn | Linkability |
| delivery_events | orderRef, route, scanAt, outcome | Theo dõi giao | Vị trí/thời gian |
| recipient_contact | orderRef, phone, address | Phục vụ giao hàng | PII/Confidential |
| support_notes | caseRef, orderRef, noteText | Xử lý sự cố | Unstructured/Unknown |
| payment_events | orderRef, paymentStatus, credentialRef | Thanh toán | Sensitive/Restricted |
| export_registry | exportRef, recipientRef, purpose | Quản trị bản sao | Linkable metadata |

### 8.1. Target được duyệt

- delivery_daily_summary: tổng số giao thành công/thất bại theo nhóm đủ lớn.
- late_delivery_features: đặc trưng vận hành với fields được phê duyệt.
- late_delivery_training_vN: snapshot training có version, purpose, retention.
- support_masked_view: giao diện hiển thị phone đã mask theo quyền.
- customer_contact_export: bản tạm có recipient, purpose và TTL rõ.

### 8.2. Những đường dữ liệu cần kiểm soát

Một dataset training có thể bắt nguồn từ orders, delivery events và support notes; nếu join thêm raw phone mà không có purpose thì lineage giúp phát hiện over-collection. Nếu model vẫn trả output không có phone, điều đó không làm việc training ingest phone được phép.

### 8.3. Source delete và downstream datasets

Khi một record có quyết định xóa hợp lệ, cần xác định dataset versions nào có thể chứa record; nhưng graph ở mức dataset không đủ chứng minh membership từng row. Có thể cần subject-ref index có quyền, snapshot/partition mapping và deletion actions theo output type.

## 9. Source ingest, CDC và lineage events

Ingestion là nơi thường mất dấu **snapshot nào đã được tiêu thụ** hoặc thay đổi dữ liệu đã đến sink chưa.

### 9.1. Batch ingest

Ghi input datasetRef/snapshot, extract window, schema version, job/run, transform version, output object list hoặc manifest và status. Tránh chỉ lưu jobStartedAt: một job chạy cùng lúc với source updates có thể nhìn dữ liệu không đồng nhất.

### 9.2. CDC

Change Data Capture có thể truyền INSERT/UPDATE/DELETE qua offsets/LSN; lineage cần ghi stream/topic, source watermark, sink applied offset, event schema version và delete/tombstone handling. CDC là phương tiện vận chuyển, **không tự là policy xóa hay catalog lineage đầy đủ**.

### 9.3. Late events

Một delivery event đến muộn có thể làm phiên bản mart cũ sai. Ghi correction/reprocessing run và đầu ra được supersede; không xóa mất provenance của phiên bản đã sử dụng để huấn luyện model cũ.

### 9.4. Replay

Nếu rebuild dataset từ sự kiện lịch sử, áp current deletion registry và classification/access obligations trước serving. Một DELETE ở source có thể bị hồi sinh nếu sink rebuild từ INSERT cũ mà bỏ tombstone.

### 9.5. Runtime lineage vs source declaration

Nếu DAG khai báo đọc orders_daily nhưng actual job đọc orders_backup_copy vì fallback, event runtime phải ghi input thật. Mismatch là một finding, không âm thầm chỉnh lịch sử khai báo.

## 10. Lineage của SQL projection, filter và join

Một câu SQL có thể trông vô hại vì chỉ lấy một số cột, nhưng join có thể tạo suy luận mới hoặc lộ dữ liệu chéo tenant.

### 10.1. Projection sớm

~~~sql
SELECT
    o.tenant_ref,
    o.order_ref,
    o.completed_at,
    e.final_delivery_status
FROM orders o
JOIN approved_delivery_events e
  ON e.tenant_ref = o.tenant_ref
 AND e.order_ref = o.order_ref
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.business_state = 'CLOSED'
  AND e.event_status = 'VERIFIED_FINAL';
~~~

Ví dụ chỉ lấy fields cho workflow đã duyệt. Không SELECT *, không thêm raw phone/address hoặc supportNote nếu purpose không yêu cầu.

### 10.2. Ghi lineage cho query

- Input datasets: orders@sourceVersion, approved_delivery_events@sourceVersion.
- Output: completed_delivery_projection@datasetVersion.
- Output field lineage: completed_at ← orders.completed_at.
- Output field lineage: final_delivery_status ← delivery_events.final_delivery_status.
- Filter semantics: CLOSED + VERIFIED_FINAL.
- Join keys: tenant_ref và order_ref.
- Scope: tenant được xác minh, row window được duyệt.
- TransformationRef: validated query version, không lưu raw SQL literal chứa PII.

### 10.3. Join trên orderRef cần xem khả năng liên kết

Một dataset chỉ có orderRef và timestamp vẫn có thể kết hợp để xác định khách ở hệ thống khác. Không xem việc bỏ tên/phone là declassification tự động.

### 10.4. Cross-tenant isolation

JOIN chỉ theo order_ref nếu key không unique toàn hệ thống có thể ghép lẫn tenant. Lineage và query tests nên kiểm tra exact tenant join/predicate, nhưng chính backend authorization phải enforce access; lineage bản thân không thay quyền.

### 10.5. Metadata query text có thể lộ secrets

Dynamic SQL có thể embed phone, token hoặc literal query text. Khi ghi transformation code/source SQL vào lineage, ưu tiên approved SQL template/query hash kèm version và nguồn lưu có quyền.

## 11. Column-level lineage và transformation semantics

Column lineage hữu ích khi một source field bị nâng nhãn, sửa schema hoặc được yêu cầu ngừng chia sẻ.

| Output field | Input fields | Transformation | Ghi chú |
|---|---|---|---|
| delivery_status | delivery_events.status | Last approved event | Provenance by watermark |
| completion_date | orders.completedAt | Date transform | Timezone matters |
| late_flag | expectedAt, actualAt | Comparison | Có thể suy ra thời điểm |
| avg_delivery_minutes | per-order duration | Aggregation | Review group size |
| masked_phone | recipient.phone | Masking | Bản gốc vẫn tồn tại ở source |
| customer_token | customerRef | Tokenization | Linkability/key custody |
| feature_delivery_count | delivery_events.orderRef | Count per approved window | Key can still identify group |

### 11.1. Một output có thể phụ thuộc nhiều fields

AVG(x) phụ thuộc toàn bộ x trong group; một expression CASE có nhiều condition fields, không chỉ field được trả trong SELECT. Một join/where có thể ảnh hưởng membership của output dù không xuất hiện trong output fields.

### 11.2. Direct và indirect dependencies

- **Direct value flow**: source phone → masked_phone.
- **Indirect/control flow**: source risk_flag trong WHERE quyết định row có xuất hiện, dù risk_flag không được output.
- **Join influence**: presence/absence của row trong bảng phụ ảnh hưởng aggregate.
- **Statistical influence**: training data ảnh hưởng model parameters mà không xác định đơn giản output field.

### 11.3. Column lineage chưa chứng minh privacy-safe

Field status có thể được dùng để dự đoán thuộc tính nhạy cảm; aggregates nhỏ có thể suy ra cá nhân. Cần output risk review, không tự downgrade nhãn do transformation name.

### 11.4. Unknown field trong schema evolution

Nếu source thêm field payment_credential, một pipeline SELECT * sẽ tự copy vào output. Dùng projection allowlist và schema drift tests; lineage detector phải flag newly observed fields.

## 12. Row-level lineage, record membership và chi phí riêng tư

Khi cần trả lời "dataset nào chứa record của người X?", dataset-level dependencies là bước bắt đầu nhưng không đủ.

### 12.1. Record membership index

Có thể duy trì một mapping có quyền từ opaque subjectRef/recordRef đến datasetVersion/partitionRef, projectionRef và operationRef. Không dùng phone/email raw làm index công khai.

### 12.2. Không luôn ghi một cạnh cho mỗi row

Một join nhiều-nhiều có thể tạo hàng tỷ edges, làm chi phí và risk tăng. Tùy mục đích, dùng partition/time windows, data manifests, set membership Bloom filter có kiểm soát, snapshot ID, query predicate hoặc log của task đã được kiểm chứng.

### 12.3. Bloom filter không tự chứng minh không có record

Bloom filter có false positives và thiết kế probability riêng; không dùng một approximate match để tự quyết định destructive delete, đồng thời negative có ý nghĩa tùy cách tạo/coverage. Bảo vệ hashes/filter vì vẫn có thể leak membership.

### 12.4. Record scope có thể thay đổi sau join

Một order có nhiều delivery events. Dòng output aggregate có thể phụ thuộc toàn bộ window, nên xóa một source event không luôn tương đương xóa một target row; có thể cần recompute aggregate/model features.

### 12.5. Tách lineage metadata khỏi data subject lookup

Subject-level query phải xác minh requester, case, purpose và permissions, không cho mọi analyst tra lịch sử dữ liệu từng người qua graph UI.

## 13. Truyền nhãn phân loại và C/I/A qua biến đổi

Một dataset downstream có thể chứa fields từ nhiều nguồn với mức nhạy cảm khác nhau. **Việc đặt nhãn không thể chỉ dựa trên việc field name nghe “ẩn danh”**.

### 13.1. Confidentiality

Khi copy hoặc join raw Confidential/Restricted data, output thường cần baseline tối thiểu tương ứng trừ khi có **đánh giá transformation/declassification** được phê duyệt. Masking, tokenization, aggregation không mặc nhiên xóa khả năng liên kết.

### 13.2. Integrity

Một output analytics có thể ảnh hưởng quyết định nghiệp vụ; nếu source status sai, ETL join nhầm hoặc model training corpus bị poison, tác động Integrity có thể cao ngay cả khi không chứa PII.

### 13.3. Availability

Một dataset phục vụ quyết định real-time có RTO/RPO khác batch research corpus. Lineage giúp tìm upstream dependencies và blast radius khi nguồn hỏng, nhưng không tự chứng minh backup/restore khả dụng.

### 13.4. Obligation tags

Nhãn kỹ thuật Confidential chưa phản ánh hết purpose, legal basis, consent restrictions, region, recipient contract, retention/hold hoặc data subject restrictions. Cần obligation metadata theo source/transform/output.

### 13.5. Label resolution không luôn là max()

Một phép gom dữ liệu lớn có thể giảm rủi ro, nhưng group nhỏ có thể suy ngược. Việc "lấy nhãn cao nhất của mọi input" đôi khi là default bảo thủ, chưa phải đánh giá output cuối. Declassification phải có actor/authority, evidence, policy version và tests.

## 14. Purpose limitation và data minimization trong graph

Một pipeline có thể có lineage đầy đủ nhưng vẫn xử lý quá mục đích. Gắn purpose cho **job, output và recipient**, không chỉ source.

### 14.1. Purpose của source không truyền tự động

Một dataset contact được thu cho giao hàng không tự có quyền dùng để quảng cáo hoặc training model. Khi node feature engineering đọc contact, cần quyết định purpose riêng và phạm vi approved fields.

### 14.2. Field minimization

Một job chỉ cần time-to-delivery không nên nhận raw phone trong dataframe, logs, snapshots hoặc feature group. Loại field ngay tại projection trước khi dữ liệu vào AI pipeline.

### 14.3. Row minimization

Lọc sớm theo tenant, window, trạng thái và record set được phép. Một output daily summary có thể không cần toàn bộ lịch sử hoặc mọi tenant.

### 14.4. Recipient/copy boundary

Một dataset được phép dùng nội bộ không tự được phép export sang vendor/partner. Cạnh EXPORTED_TO cần recipientRef, purpose, scope, retention obligations và confirmation/tracking của bản sao.

### 14.5. Không đổi purpose bằng cách đổi tên dataset

Tên output anonymized_marketing_features không thay tính chất data, phép biến đổi và cơ sở xử lý. Governance review phải nhìn provenance, fields và rủi ro thực tế.

## 15. Materialization, views và copies: lineage phải thể hiện nơi lưu

Dataset có thể là logical view hoặc materialized file/table. Trường hợp này thay đổi khả năng retention và deletion.

### 15.1. Logical view

View có thể chỉ thực thi query khi người dùng yêu cầu. Nhưng cache/query result export hoặc materialized engine có thể tạo bản sao; cần inventory thực tế.

### 15.2. Materialized view

Một table snapshot có bytes độc lập và lifecycle riêng. Xóa source record không tự xóa materialized view nếu không refresh/rebuild đúng cách.

### 15.3. Object storage versions

Parquet files trong data lake có thể được rewrite, nhưng noncurrent versions hoặc snapshot manifests vẫn còn. Cạnh dữ liệu cần object/manifest version, không đánh dấu Deleted chỉ vì path hiện hành đổi.

### 15.4. Export files

CSV, XLSX, PDF, notebook output hoặc BI export tạo bản sao mới với owner/recipient, purpose, TTL. Một analyst tải local không nhất thiết có telemetry cho các lần chia sẻ tiếp; ghi giới hạn kiểm chứng.

### 15.5. Caches, indexes và logs

Search indices, OCR, embedding caches, debug logs có thể là derived copies hoặc chứa raw values khác. Lineage nên liên kết những output đã quản trị và kích hoạt discovery nếu thấy asset không có node/cạnh.

## 16. Thiết kế metadata lineage tối thiểu và an toàn

Một lineage event có thể chứa thông tin vận hành hữu ích mà không lộ raw data. Ghi đúng **reference**, không sao payload.

### 16.1. Nên ghi

- DatasetRef/namespace/version và schemaRef.
- JobRef/runRef, codeCommit/configVersion.
- Input/output edgeRef, transform type.
- Snapshot/partition range, watermark, counts khi có.
- Classification/purpose/retention refs.
- Actor/workloadRef và authorized tenant scope.
- Event time và ingest time.
- EvidenceRef/coverage/confidence.
- Technical status và error category an toàn.

### 16.2. Không ghi mặc định

- Full SQL statement có raw literals/parameters.
- Customer name/phone/email hoặc full identity docs.
- HTTP authorization headers, API keys và credentials.
- Full object name/path chứa PII.
- Raw query/sample rows để “minh họa”.
- AI prompts/retrieved documents hoặc raw model outputs.
- Debug stack trace có user input.
- Link tới object có bearer token còn sống.

### 16.3. Metadata cũng cần phân loại

Một graph tiết lộ dòng dữ liệu sang đối tác, tên feature tài chính hoặc dataset restricted có thể là thông tin nhạy cảm dù không chứa raw customer record. Phân quyền graph queries theo asset/tenant/purpose, audit và retention.

### 16.4. Không để lineage service tự thành nơi sao dữ liệu

Nếu dùng tự động capture SQL query hoặc dataframe preview, cần cấu hình sanitization/deny defaults. Không tạo bucket full input rows chỉ để hỗ trợ schema inspection.

## 17. Mức tin cậy, coverage và evidence của lineage

Một graph chỉ có ích nếu biết **cạnh nào được xác nhận, cạnh nào suy luận và cạnh nào chưa quan sát**.

| Evidence state | Nguồn | Có thể kết luận |
|---|---|---|
| DECLARED | DAG/static SQL config | Dependency được khai báo |
| PARSED | Parser phân tích query/code | Dependency có thể theo syntax |
| RUNTIME_OBSERVED | Job/run event có input-output refs | Job được ghi nhận đã dùng inputs |
| MANIFEST_VERIFIED | Snapshot/object/output manifest | Output/versions có bằng chứng |
| FIELD_LINEAGE_VERIFIED | Column expressions và tests | Field mapping trong scope |
| REPRODUCED | Re-run cùng inputs/code cho output phù hợp | Tăng tin cậy tái lập |
| INFERRED | Heuristic/log naming/content scan | Cần review, không làm proof |
| UNKNOWN | Missing connector/events/permissions | Không kết luận absence |
| RECIPIENT_REPORTED | Bên nhận cung cấp thông tin | Không tự là kiểm chứng mọi copies |

### 17.1. Không thấy edge không có nghĩa không tồn tại dependency

Một pipeline chạy trong notebook hoặc service không có instrumentation có thể tạo output ngoài graph. Coverage gaps phải hiển thị và được giao owner, không được đổi thành “không có bản sao”.

### 17.2. Observation cần thời gian

Cạnh runtime có observedAt, code/config version, event ordering và run status. Một successful run năm ngoái không xác nhận dataset hiện nay dùng cùng source.

### 17.3. Partial failures

Output object có thể đã ghi nhưng lineage event publish thất bại hoặc ngược lại. Cần outbox/reconciliation và status như PENDING/ORPHAN, không dùng event record làm proof duy nhất.

### 17.4. Không overclaim impact

Column dependency ở mức static parse có thể không tính đúng dynamic SQL/UDF/condition branches. Báo confidence và audit query process, thay vì tuyên bố full column-level lineage cho mọi source.

## 18. Data contracts, ownership và schema evolution

**Data contract** là thỏa thuận giữa producer và consumer về schema, semantics, quality, freshness, purpose, classification và cách thông báo thay đổi. Lineage kết nối contract của nguồn với kết quả được tạo trong các job thực.

### 18.1. Gắn contract với version

Một dataset có thể thay schema từ v2 sang v3 và đổi định nghĩa business field. Lineage cần biết job run nào đọc phiên bản nào, model/dashboard nào dùng output cũ, và các phép migration/conversion. Không xem việc cả hai đều gọi "late_flag" là đảm bảo semantics giống nhau.

### 18.2. Breaking changes

Ví dụ cột duration_minutes được thay bằng duration_seconds. Nếu pipeline không đổi transform, feature tăng khoảng 60 lần. Column lineage giúp tìm consumers bị ảnh hưởng, nhưng contract tests mới xác minh đơn vị và range.

### 18.3. Thêm field nhạy cảm

Khi producer thêm recipient_phone, consumer SELECT * có thể vô tình lưu giá trị trong raw staging và training dataset. Contract nên yêu cầu approved projection allowlist, review nhãn và regression tests cho fields mới. Không chờ một incident để biết schema đã mở rộng.

### 18.4. Owner và notification

Một node/cạnh quan trọng cần data owner, technical operator, steward và consumer owner. Khi schema/label/retention thay đổi, graph cho biết nơi cần đánh giá và thông báo; không chỉ thay metadata ở source.

### 18.5. Contract version không bằng policy version

Dataset schema thay đổi là một loại sự kiện; security policy và retention/hold thay đổi là loại khác. Snapshot lineage cần lưu cả hai để giải thích tại sao một job trước đây được phép nhưng hiện nay phải re-evaluate.

## 19. Thu thập lineage: static parsing, runtime events và manifests

Không có một phương pháp duy nhất thu đủ thông tin cho ETL, SQL, notebooks, stream processors và AI.

| Kỹ thuật | Thu được | Giới hạn |
|---|---|---|
| **Static parsing** | SQL/DAG declarations, table/column references | Dynamic SQL/UDF/runtime branches có thể thiếu |
| **Runtime instrumentation** | Run IDs, actual inputs/outputs, statuses | Connector coverage, missing events |
| **Storage manifests** | Exact files, versions, partitions, counts | Không giải thích đầy đủ business semantics |
| **CDC metadata** | Offsets, snapshots, changes và watermarks | Không biết mọi downstream use |
| **Query history** | Actual executed SQL và tables | Có thể chứa raw literals/PII |
| **Catalog API** | Registered dataset info | Không chắc phản ánh thực |
| **Model/feature registry** | Training/feature/version refs | Model-level effects không tự tính được |
| **External recipient ledger** | Share/export records và attestations | Không kiểm chứng unmanaged copies |
| **Independent discovery** | Datasets/objects ngoài registry | Có thể không biết original source/purpose |

### 19.1. Capture thực thi phải gắn trạng thái

Một job FAILED có thể vẫn tạo partial output. Đừng gắn output lineage như dataset sẵn sàng khi pipeline mới ghi staging và chưa commit catalog. Cần STARTED, RUNNING, COMPLETED, FAILED/ABORTED, retry và reconciliation.

### 19.2. Trace job version trong deployment

Code commit, image digest, SQL template version, config, feature flags và environment có thể làm biến đổi thay đổi. Tránh ghi credentials hoặc raw config values vào event; dùng config version hash an toàn.

### 19.3. Outbox và failure gap

Nếu job ghi object thành công nhưng publish lineage event lỗi, tạo orphan output. Có thể dùng durable outbox/reconciliation để event eventually được ghi; khi thiếu, đánh dấu UNKNOWN/UNREGISTERED thay vì bỏ qua.

### 19.4. Đừng kết luận từ tên pipeline

Job tên anonymize_orders có thể chỉ hash phone yếu hoặc để lại raw trong staging. Lineage cần sự thật về transformation và đánh giá output/controls, không tin mỗi tên.

## 20. Streaming datasets, windows và late-arriving data

Với stream processing, output dataset có thể cập nhật liên tục, không có một snapshot tĩnh.

### 20.1. Event time và processing time

Một giao hàng xảy ra lúc 10:00 nhưng event nhận lúc 10:10. Lineage cần ghi window bounds và lateness policy; nếu không, dữ liệu analytics hôm qua không thể giải thích vì sao hôm nay đổi.

### 20.2. Window lineage

Một aggregate theo ngày có thể phụ thuộc các sự kiện trong event-time window, watermark và policy late events. Không chỉ ghi "consumes delivery_events" mà bỏ phạm vi thời gian/partition.

### 20.3. Retractions/corrections

Khi event cũ bị correction hoặc deletion, streaming aggregate có thể cần retraction, recompute hoặc một result version mới. Cần lưu lineage giữa source event/version và affected output window.

### 20.4. Consumer checkpoint

Đối với Kafka/CDC pipeline, ghi topic/partition/offset range và checkpointRef theo run. Bỏ mất tombstone có thể khiến sink vẫn chứa record, trong khi catalog biểu thị current source đã xóa.

### 20.5. Chồng lấn windows

Một event có thể thuộc nhiều windows, có nhiều downstream outputs. Impact traversal cần kiểm tra cả window specifications, không suy một event chỉ ảnh hưởng một aggregate row.

### 20.6. Quyền theo từng processing stage

Một streaming job có raw PII trong memory/state store, dù output là aggregate. State store, checkpoint/backup và DLQ là bản sao cần quản lý retention, access và deletion riêng.

## 21. Feature store lineage: offline, online và point-in-time correctness

Feature engineering tạo dữ liệu dẫn xuất cho machine learning. Một feature có thể tồn tại trong cả **offline store** (huấn luyện/phân tích) và **online store** (inference nhanh).

### 21.1. Ví dụ feature

| Feature | Nguồn | Phép tính | Rủi ro |
|---|---|---|---|
| last_7d_delivery_count | delivery_events | Count per approved key/window | Linkability tới entity |
| average_delay_minutes | delivery_events | Average duration | Small group/quality |
| failed_delivery_ratio | verified outcomes | Ratio | Có thể ảnh hưởng quyết định |
| service_region | approved route metadata | Coarse categorization | Small-group inference |
| support_note_embedding | support_notes | Text embedding | Có thể chứa nội dung nhạy cảm |
| customer_contact_token | recipient_contact | Tokenization | Key/purpose và linkability |

### 21.2. Feature definition version

Một feature có tên giống nhau nhưng thay window từ 7d sang 30d tạo semantics khác. Lưu featureRef/version, expression/source snapshots, event-time semantics, normalization và code/config version.

### 21.3. Point-in-time joins

Training data phải tránh dùng thông tin chỉ xuất hiện **sau** thời điểm dự đoán. Lineage cần ghi as-of-time constraints, feature availability time và source watermark để phát hiện data leakage (từ tương lai) trong validation.

### 21.4. Online/offline consistency

Một model training trên offline feature v4 nhưng production serving từ online feature v5 có thể drift. Lineage gắn modelVersion ↔ featureVersion ↔ online/offline dataset refs để kiểm tra tương thích và tác động của sửa nguồn.

### 21.5. Deletion propagation

Nếu record bị xóa hợp lệ, offline snapshots và online feature cache có thể vẫn có values; cần tìm affected keys/partitions, backfill/recompute/TTL theo policy. Không coi việc xóa feature row ở online store đủ xử lý training snapshot.

### 21.6. Không giữ identity thừa vì join thuận tiện

Entity keys có thể cần cho matching, nhưng không tự cần raw name/phone/address. Dùng controlled opaque refs, segregated key mapping và access controls theo mục đích.

## 22. Lineage của training, validation và test datasets

Model training phụ thuộc **dữ liệu nào, phiên bản nào, cách chia tập ra sao**. Những thông tin này quan trọng cho reproducibility, privacy và tác động khi nguồn sai.

### 22.1. Những metadata cần ghi

- TrainingDatasetRef/version/snapshot.
- Input sources and transformations, featureRef versions.
- Label/target definition và prediction timestamp.
- Split method, split version, deterministic seedRef khi phù hợp.
- Population inclusion/exclusion criteria.
- Class balance, counts và quality summaries ở mức an toàn.
- Data owner, authorized purpose, recipient/provider, region.
- Classification/obligation tags và retention/hold refs.
- Training run/model registry refs, code/config version.
- Sanitization, masking/tokenization và review evidence.
- Copy artifacts: checkpoints, evaluation exports, cache, local notebooks.

### 22.2. Split membership có thể nhạy cảm

Một record vào train/test set có thể tiết lộ việc cá nhân tham gia tập dữ liệu. Không mở membership list rộng, không log raw subject IDs hoặc làm công khai seed map.

### 22.3. Data leakage theo nghĩa ML

Nếu target hoặc future event được dùng làm feature, offline evaluation có thể quá tốt. Lineage hỗ trợ phát hiện dependency bất hợp lý, nhưng cần point-in-time tests và data science review, không chỉ graph.

### 22.4. Data leakage theo nghĩa bảo mật

Một training dataset có thể chứa raw PII không cần cho purpose. Đây là vấn đề khác với target leakage. Áp field allowlist, output classification, controlled provider transfer và retention.

### 22.5. Test data không tự là dữ liệu ít nhạy cảm

Một "test.csv" được copy từ production có thể chứa dữ liệu khách. Việc đặt tên test không declassify; lineage cần thể hiện source thực và phương pháp sanitization được phê duyệt.

### 22.6. Snapshot đã dùng trong model trước đây

Khi training job hoàn tất, input dataset có thể bị xóa sau TTL nhưng model artifact vẫn tồn tại. Cần ghi lineage đã dùng và khả năng xử lý downstream khi có yêu cầu xóa hoặc data quality issue; **không tự hứa xóa tác động khỏi model** chỉ bằng cách xóa file input.

## 23. Model lineage: dataset không kết thúc ở bước huấn luyện

Model artifact, checkpoints, adapters, evaluation reports, inference logs và deployment packages có thể phụ thuộc training/evaluation datasets.

### 23.1. Graph mở rộng

~~~mermaid
flowchart LR
    A["Source datasets + approved scope"] --> B["Feature dataset v4"]
    B --> C["Training snapshot v7"]
    B --> D["Validation snapshot v3"]
    C --> E["Training run RUN-101"]
    D --> E
    E --> F["Model artifact v8"]
    F --> G["Model deployment"]
    G --> H["Inference telemetry / outputs"]
    C --> I["Checkpoint/cache artifacts"]
    D --> J["Evaluation reports"]
~~~

### 23.2. Model lineage không phải giải thích từng prediction

TRAINED_ON là quan hệ giữa artifacts và datasets; không chứng minh output prediction bất kỳ đến từ một row cụ thể. Attribution/counterfactual influence là bài toán khác, cần phương pháp và assumptions riêng.

### 23.3. Dữ liệu đã xóa và model weights

Việc xóa training file không chứng minh model weights không còn ảnh hưởng từ dữ liệu đó. Tùy hệ thống và nghĩa vụ áp dụng, có thể cần đánh giá model unlearning, retraining, model retirement, provider deletion hoặc controls khác. Không tự gọi "completely erased" khi chỉ xóa snapshot.

### 23.4. Dữ liệu đầu vào prompt/inference

Model deployment có thể nhận runtime input từ user và log kết quả. Những inference records là một dòng dữ liệu riêng với purpose/retention và recipient; không đồng nhất với training-data lineage.

### 23.5. Evaluation dataset cũng cần quản trị

Validation/test corpora có thể chứa nội dung thật, annotation và vendor copies. Đừng chỉ theo dõi training dataset mà bỏ qua benchmark exports và evaluation reports.

## 24. RAG lineage: tài liệu → chunk → embedding → retrieval

Retrieval-Augmented Generation thường tạo nhiều bản sao dẫn xuất từ nguồn: extracted text, chunks, vectors, index metadata, caches và prompt context.

### 24.1. Chuỗi lineage RAG

~~~mermaid
flowchart TD
    A["Approved source document version"] --> B["Text extraction and sanitization"]
    B --> C["Chunk set with source/version refs"]
    C --> D["Embedding/vector index version"]
    D --> E["ACL-checked retrieval"]
    E --> F["Prompt context / tool response"]
    F --> G["Model response"]
    G --> H["Optional output/log/export"]
    I["Current classification + access policy"] --> E
    J["Deletion registry / correction events"] --> D
    J --> E
~~~

### 24.2. Chunk ID phải gắn với source version

Một PDF được cập nhật có thể tạo chunks khác; nếu index chỉ ghi file name, xóa một bản PDF không đủ biết vectors cũ nào còn. Lưu documentRef/version, chunkRangeRef, transform version và index version.

### 24.3. Embeddings không mặc định Public

Vector có thể gợi lại/lộ đặc điểm văn bản hoặc kết hợp với metadata. Không tự declassify vì không thấy text raw; áp purpose/access/retention và đánh giá output risk.

### 24.4. Quyền trước retrieval

Lineage giúp biết source doc và chunk, nhưng retrieval service phải thực thi **current user/tenant/compartment ACL** trước khi đưa content vào prompt. Không dựa vào việc model "sẽ không trả" thông tin bị cấm.

### 24.5. Deletion của RAG corpus

Khi tài liệu được xóa/sửa theo policy, cần tìm chunk sets, vector indexes, metadata, cached retrieval results, prompt traces và exports. Có thể rebuild/reindex theo source version, kiểm chứng index không phục vụ old content; backup/third-party providers có lifecycle riêng.

### 24.6. Prompt injection và lineage

Một tài liệu không đáng tin có thể chứa chỉ dẫn gây thao túng. Việc ghi provenance/trust label của source giúp phân biệt dữ liệu được truy xuất với instruction authority; **lineage không làm nội dung không đáng tin trở thành lệnh hợp lệ**.

## 25. Pseudonymization, aggregation và declassification

Các transformation thường được gọi là "anonymization" nhưng cần đánh giá cụ thể.

### 25.1. Hash và tokenization

Hash của phone/email có thể bị brute-force hoặc liên kết giữa datasets; tokenization có lookup key làm khả năng đảo ngược tùy quyền. Lineage nên ghi transformRef và key-policyRef, **không ghi key/secret**.

### 25.2. Masking

Mask phone trong reporting view có thể giảm hiển thị, nhưng raw source, materialized intermediate, logs hoặc debug exports vẫn còn. Ghi đúng representation và copy scope; không đặt edge MASKED_FROM rồi quên raw copies.

### 25.3. Aggregation

Một report counts theo ngày/vùng có thể ít nhạy cảm hơn raw data, nhưng nhóm có một record hoặc kết hợp nhiều reports có thể suy ra hành vi cá nhân. Đánh giá k-anonymity-like thresholds, suppression/noise khi thích hợp và residual risk; không chỉ đổi nhãn vì COUNT(*) đã dùng.

### 25.4. Differential privacy

Nếu áp cơ chế differential privacy thật, cần ghi mechanism/version, privacy budget accounting, population unit, composition và review. Không tự gắn nhãn "DP" chỉ vì đã thêm random noise, và lineage metadata không chứng minh output có bảo đảm DP nếu implementation sai.

### 25.5. Declassification có thẩm quyền

Một quyết định hạ classification phải có actor/approval, rationale, scope, policyVersion, transformationRef và test evidence. Không tự động gán Public cho mọi output không có direct identifiers.

## 26. Xóa dữ liệu theo lineage: impact trước, hành động sau

Lineage có giá trị đặc biệt khi một bản ghi, cột hoặc dataset phải được xóa/không tiếp tục xử lý.

### 26.1. Đầu vào của yêu cầu

- Trusted deletion/correction event hoặc verified subject request.
- Source dataset/recordRef/fieldRef và version.
- Reason/authority, purpose và policy scope.
- Effective date, active holds/retention.
- Data owner và các downstream custodians.

### 26.2. Tìm downstream candidates

Từ sourceRef/version đi theo các cạnh DERIVED_FROM, COPIED_FROM, EXPORTED_TO, TRAINED_ON hoặc EMBEDDED_FROM. Tạo candidate list gồm dataset versions, files, materializations, caches, features, indexes, model/checkpoints và recipients.

### 26.3. Không suy mọi candidate đều chứa record

Một aggregate hoặc filtered dataset có thể không có row của subject. Dataset-level lineage chỉ chứng minh **có thể phụ thuộc** nguồn; cần record membership/predicate/window/index có thẩm quyền để xác định scope thực trước hành động.

### 26.4. Lập action theo output type

| Downstream asset | Ví dụ hành động có thể cần |
|---|---|
| Raw warehouse row | Delete/update theo policy và current hold |
| Materialized view | Refresh/rebuild/retire version |
| Feature store | Delete/recompute affected keys/windows |
| Training snapshot | Dispose/rebuild theo obligations |
| Model artifact | Evaluate retrain/unlearning/retire |
| Vector index | Remove affected chunks, reindex và verify |
| BI export | Revoke/delete per copy, recipient follow-up |
| Cache/search | Invalidate và kiểm tra actual serving |
| Backup/immutable | Rotation, access restrictions, restore tombstones |
| Partner/vendor | Scoped deletion request và confirmation |

### 26.5. Deletion evidence cần actual outcomes

Một graph node trạng thái DELETE_REQUESTED không có nghĩa storage provider đã xóa. Ghi per-copy/provider results, pending/held/unknown, version, evidenceRef và verification time. Không tuyên bố universal erasure khi không quan sát được bản ngoài quyền quản trị.

### 26.6. Ngăn hồi sinh dữ liệu khi replay

Restore/retraining/reindex từ snapshot cũ phải áp deletion registry/tombstones hiện hành trước serving. Lineage cho biết snapshot nào nguy cơ chứa old versions; recovery gate thực thi.

## 27. Retention, legal hold và lifecycle của dataset derivatives

Dataset-derived copies có thể có thời hạn khác nhau theo purpose và record family.

### 27.1. Không áp một TTL cho toàn bộ graph

Orders có thể giữ theo nghĩa vụ nghiệp vụ, raw support export có thời hạn ngắn, training dataset có retention riêng, inference logs/traces có lịch khác. Một nhãn Confidential/Restricted **không tự cho ra retention duration**.

### 27.2. Retention trigger

Có thể tính từ transaction completion, case closure, training run end, model retirement hoặc approval event. Ghi triggerRef/time, policy version, timezone và owner. Không mặc định tạo dữ liệu lúc nào là hết hạn từ lúc đó.

### 27.3. Legal hold scoped

Hold có thể áp riêng case/records/copies cần làm chứng cứ. Không tự khóa toàn dataset vĩnh viễn; không xóa hồ sơ đang hold hợp lệ. Khi release hold, re-evaluate expirations và copy states.

### 27.4. Đối soát source vs derivatives

Một source đã expired nhưng materialized view/feature store còn giá trị cũ có thể là RETENTION_DRIFT. Một bản backup giữ có căn cứ riêng không tự được dùng làm nguồn analytics mới.

### 27.5. Lưu lineage metadata sau data deletion

Có thể cần bằng chứng tối thiểu đã xử lý deletion/lineage để audit theo approved schedule. Nhưng không nên giữ raw personal identifiers, full SQL literals hay payload chỉ vì muốn giữ graph. Metadata cũng có retention và quyền.

### 27.6. Immutable snapshots và backup

Object delete marker, snapshot retention và dedup references có ngữ nghĩa khác nhau. Không tuyên bố physical deletion nếu storage vẫn giữ versions/chunks theo policy. Restore phải áp current deletion/hold/ACL constraints.

## 28. Versioned lineage event JSON minh họa

Dữ liệu minh họa dưới đây là **contract tự thiết kế**, lấy cảm hứng từ các hệ sinh thái phát run/dataset events, không được tuyên bố tương thích nguyên trạng với một chuẩn/vendor cụ thể. Trong production phải validate version/schema và tự map sang công cụ đang dùng.

~~~json
{
  "eventType": "DATASET_RUN_COMPLETED",
  "eventVersion": "lineage-event-v1",
  "eventRef": "EVENT-DEMO-2048",
  "runRef": "RUN-ETL-2048",
  "jobRef": "delivery-analytics-projection",
  "workloadRef": "WORKLOAD-CONTROLLED",
  "tenantScopeRef": "TENANT-SCOPE-APPROVED",
  "occurredAt": "2026-11-30T08:00:00Z",
  "codeVersionRef": "GIT-COMMIT-OPAQUE",
  "configVersionRef": "CONFIG-APPROVED-V3",
  "inputs": [
    {
      "datasetRef": "orders",
      "versionRef": "SOURCE-SNAPSHOT-V17",
      "schemaRef": "orders-schema-v5",
      "fieldsRead": ["tenant_ref", "order_ref", "completed_at"],
      "watermarkRef": "SOURCE-COMMIT-OPAQUE"
    },
    {
      "datasetRef": "approved_delivery_events",
      "versionRef": "EVENT-WINDOW-V6",
      "schemaRef": "events-schema-v2",
      "fieldsRead": ["tenant_ref", "order_ref", "status"],
      "watermarkRef": "CDC-CHECKPOINT-OPAQUE"
    }
  ],
  "outputs": [
    {
      "datasetRef": "completed_delivery_projection",
      "versionRef": "WAREHOUSE-V18",
      "schemaRef": "projection-schema-v3",
      "manifestRef": "CONTROLLED-MANIFEST-REF",
      "fieldsWritten": ["order_ref", "completed_at", "final_delivery_status"],
      "publicationState": "VERIFIED"
    }
  ],
  "transformation": {
    "type": "JOIN_FILTER_PROJECT",
    "logicVersionRef": "SQL-TEMPLATE-V3",
    "fieldMappingRef": "CONTROLLED-FIELD-MAPPING",
    "approvedProjectionRef": "ORDER-DELIVERY-PROFILE"
  },
  "governance": {
    "purposeRef": "APPROVED_DELIVERY_ANALYTICS",
    "classificationPolicyRef": "DATA-LABEL-V4",
    "retentionRuleRef": "APPROVED-DATASET-SCHEDULE",
    "recipientScopeRef": "INTERNAL-APPROVED-ANALYTICS",
    "obligationRefs": ["COMPARTMENT-APPROVED"]
  },
  "quality": {
    "recordCount": 1000,
    "schemaValidated": true,
    "snapshotConsistent": true,
    "coverage": "RUNTIME_AND_MANIFEST_VERIFIED"
  }
}
~~~

### 28.1. No raw record in event

Đây là refs/metadata; values, credentials và full customer rows không được đưa vào event. Even recordCount trên nhóm nhỏ có thể cần hạn quyền theo data sensitivity.

### 28.2. Runtime event khác output proof

Job completed event là bằng chứng một bước, không chắc mọi downstream output được catalog commit hoặc readable. Manifest/integrity/schema/availability checks bổ sung, và có reconciliation khi partial commit.

### 28.3. Event time và hệ thống nhận event

occurredAt khác receivedAt. Khi event đến muộn hoặc retry, deduplicate theo eventRef/runRef và bảo toàn thứ tự/lifecycle, không xóa mất lịch sử correction.

## 29. YAML policy-as-code cho dataset lineage

Cấu hình dưới đây là **đề xuất thiết kế** cho hệ thống lineage/governance, không phải cú pháp chuẩn của Spring Boot, OpenLineage, Spark hoặc một data catalog cụ thể. Production cần triển khai adapters/validators và tham chiếu retention schedule, identity và policy có thẩm quyền.

~~~yaml
policy_id: GOVERNED-DATASET-LINEAGE-EXAMPLE
version: 2
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Analytics và AI
topic: Data lineage cho dataset

governance:
  accountable_data_owner_role: domain_data_owner
  steward_role: analytics_data_steward
  technical_operator_role: lineage_platform_team
  security_reviewer_role: data_security
  privacy_legal_review: when_applicable
  separate_approvals_for:
    - cross_tenant_data_join
    - declassification_of_sensitive_output
    - new_external_recipient
    - deleting_held_or_required_copies
    - model_training_purpose_change

datasets:
  identity:
    required:
      - tenant_scope_ref
      - dataset_ref
      - version_ref
      - schema_version
      - representation
  inventory:
    required_fields:
      - owner_role
      - business_purpose_ref
      - approved_field_profile_ref
      - effective_classification_ref
      - retention_rule_ref
      - access_policy_ref
    unknown_label: RESTRICT_AND_REVIEW
    missing_retention: OWNER_REVIEW_REQUIRED

lineage:
  event_capture:
    job_run_ref: required
    input_output_versions: required
    transformation_type: required
    code_or_sql_template_version: required
    execution_status: required
    observed_at: required
    evidence_ref: required_when_available
  levels:
    dataset: required
    column: where_supported_and_approved
    partition: where_available
    record: only_for_scoped_authorized_workflows
  source:
    static_declaration: supported
    runtime_observation: preferred_for_actual_execution
    storage_discovery: required_for_orphan_detection
  quality:
    missing_event: UNKNOWN_NOT_ABSENT
    partial_run: NOT_PUBLISHED_AS_COMPLETE
    unverified_claim: REVIEW_REQUIRED
    stale_observation: FLAG_FRESHNESS_GAP
    cyclic_version_graph: FLAG_FOR_REVIEW

transformation_controls:
  schema_projection_allowlist: required
  cross_tenant_join: explicitly_authorized_only
  no_raw_payment_credentials: true
  no_unapproved_personal_contact_fields: true
  reclassification_after_join_or_aggregation: required
  masking_does_not_prove_anonymity: true
  declassification_requires_signed_review_ref: true
  unknown_fields_block_unreviewed_export: true

analytics_and_ai:
  feature_store:
    record_feature_definition_version: true
    record_offline_online_representations: true
    record_point_in_time_join_policy: true
  training:
    record_snapshot_and_split_ref: true
    record_model_training_run_ref: true
    record_provider_and_recipient_scope: true
    record_evaluation_dataset_ref: true
  rag:
    record_document_version_to_chunk_index_mapping: true
    enforce_current_acl_before_retrieval: true
    carry_classification_into_vector_metadata: where_supported
    reindex_or_remove_on_approved_deletion: true
  model_deletion:
    never_claim_training_data_erased_from_weights_by_file_delete: true
    require_model_impact_review: when_applicable

retention_and_deletion:
  resolved_schedule_from_authoritative_registry: required
  per_copy_category_clock: required
  scoped_holds: enforce
  source_deletion_event: trigger_downstream_impact_plan
  subject_membership: use_authorized_verification
  unknown_lineage: include_in_limitation_report
  prevent_restore_or_replay_resurrection: true
  actual_provider_deletion_evidence: required_for_verified_state

security:
  workload_identity: verified
  tenant_isolation: enforced_on_all_graph_queries
  purpose_based_read_access: required
  metadata_may_be_sensitive: true
  raw_record_values_in_lineage_events: prohibited_by_default
  raw_sql_literals_and_credentials: prohibited
  lineage_query_audit: required_for_sensitive_scopes
  storage_and_transport_encryption: approved_platform_baseline

monitoring:
  - lineage_event_coverage
  - runtime_vs_declared_dependency_drift
  - orphan_datasets_and_unregistered_exports
  - unknown_and_partial_evidence
  - schema_and_label_propagation_drift
  - unauthorized_recipient_edges
  - retention_expired_downstream_copies
  - deletion_propagation_backlog
  - restore_resurrection_failures
  - metadata_leakage_regressions

change_triggers:
  - new_column_or_dataset_version
  - changed_sql_or_feature_definition
  - new_destination_or_external_provider
  - classification_or_purpose_change
  - hold_or_deletion_event
  - model_training_or_rag_corpus_update
  - storage_or_replication_topology_change
~~~

### 29.1. Không coi YAML là enforcement

Chính sách chỉ có ý nghĩa khi pipeline dùng verified identities, policy service, schema validation và checks để quyết định. Một job vẫn có thể SELECT * nếu code không enforce allowlist; lineage chỉ phát hiện, không tự chặn.

### 29.2. Unknown là kết quả cần xử lý

Một connector không quan sát notebooks/partner exports là coverage gap có owner; không tự báo "full lineage" vì toàn bộ những gì đang biết đều được vẽ.

### 29.3. Separate retention của graph metadata

Lineage graph có thể phải giữ metadata phục vụ audit một thời gian khác với raw dataset. Điều này cần schedule/authorization riêng và tối thiểu hóa references, không được lén lưu payload thừa.

## 30. SQL: mô hình dataset versions, job runs và edges

DDL minh họa theo phong cách PostgreSQL. Production phải quyết định composite keys, constraints, graph scale, partitioning, indexes, tenant isolation, enum/schema migrations và audit. **Không lưu raw rows trong lineage tables.**

~~~sql
CREATE TABLE governed_dataset_versions (
    version_ref           TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    dataset_ref           TEXT NOT NULL,
    representation        TEXT NOT NULL,
    schema_version        TEXT NOT NULL,
    owner_ref             TEXT NOT NULL,
    purpose_ref           TEXT NOT NULL,
    classification_ref    TEXT NOT NULL,
    retention_rule_ref    TEXT NOT NULL,
    access_policy_ref     TEXT NOT NULL,
    lifecycle_state       TEXT NOT NULL,
    source_manifest_ref   TEXT,
    created_at            TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_job_runs (
    run_ref               TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    job_ref               TEXT NOT NULL,
    code_version_ref      TEXT NOT NULL,
    config_version_ref    TEXT,
    purpose_ref           TEXT NOT NULL,
    run_state             TEXT NOT NULL,
    started_at            TIMESTAMPTZ NOT NULL,
    completed_at          TIMESTAMPTZ,
    evidence_ref          TEXT
);

CREATE TABLE governed_lineage_edges (
    edge_ref              TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    from_version_ref      TEXT NOT NULL,
    to_version_ref        TEXT NOT NULL,
    producing_run_ref     TEXT NOT NULL,
    relation_type         TEXT NOT NULL,
    transform_ref         TEXT NOT NULL,
    evidence_state        TEXT NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (from_version_ref)
      REFERENCES governed_dataset_versions(version_ref),
    FOREIGN KEY (to_version_ref)
      REFERENCES governed_dataset_versions(version_ref),
    FOREIGN KEY (producing_run_ref)
      REFERENCES governed_job_runs(run_ref)
);

CREATE TABLE governed_field_lineage (
    field_edge_ref        TEXT PRIMARY KEY,
    edge_ref              TEXT NOT NULL,
    input_field_ref       TEXT NOT NULL,
    output_field_ref      TEXT NOT NULL,
    influence_type        TEXT NOT NULL,
    mapping_version_ref   TEXT NOT NULL,
    FOREIGN KEY (edge_ref)
      REFERENCES governed_lineage_edges(edge_ref)
);

CREATE TABLE governed_lineage_findings (
    finding_ref           TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    subject_version_ref   TEXT NOT NULL,
    finding_category      TEXT NOT NULL,
    evidence_ref          TEXT,
    confidence_state      TEXT NOT NULL,
    owner_role            TEXT NOT NULL,
    resolution_state      TEXT NOT NULL,
    detected_at           TIMESTAMPTZ NOT NULL
);
~~~

### 30.1. Mô hình có thể bổ sung composite tenant keys

FOREIGN KEY theo một ref đơn lẻ chưa đủ bảo đảm không có cross-tenant edge nếu ứng dụng tạo hai versionRefs thuộc tenant khác nhau. Production nên thiết kế composite keys/constraints hoặc kiểm tra tenant nhất quán trong transaction với RLS/authorization, rồi test cross-tenant attempts.

### 30.2. Cần bảng observations riêng cho output không đăng ký

Những object/BI exports tìm thấy ngoài catalog không có versionRef nên không thể tạo edge FK ngay. Dùng unregistered_dataset_discoveries staging table có tenant/location/observedAt/coverage, review rồi map.

### 30.3. Mỗi run có thể nhiều input/output

Một job join đọc ba datasets và ghi hai targets; lineage edges nối từng input version với output version qua producing_run_ref. Có thể bổ sung read/write edges với job-node để bảo toàn nghĩa, tránh coi mọi input đều trực tiếp ảnh hưởng mọi output khi code thực tế khác.

### 30.4. Index và truy vấn phải có quyền

Các bảng chứa metadata về sự tồn tại của assets, tên sources và processing purpose. Kiểm tra actor/tenant/compartment/purpose trước khi mở query/API, không giao raw DB read cho analyst mặc định.

## 31. SQL: impact analysis theo đồ thị có hướng

Ví dụ dùng **recursive CTE kiểu PostgreSQL** để tìm downstream dataset versions từ một source version, giới hạn depth và ngăn chu trình theo path. Kết quả là **candidates cần review**, không phải tự động danh sách phải xóa.

~~~sql
WITH RECURSIVE downstream AS (
    SELECT
        v.tenant_scope_ref,
        v.version_ref,
        0 AS depth,
        ARRAY[v.version_ref]::TEXT[] AS visited
    FROM governed_dataset_versions v
    WHERE v.tenant_scope_ref = :verified_tenant_ref
      AND v.version_ref = :approved_source_version_ref

    UNION ALL

    SELECT
        e.tenant_scope_ref,
        e.to_version_ref AS version_ref,
        d.depth + 1 AS depth,
        d.visited || e.to_version_ref AS visited
    FROM downstream d
    JOIN governed_lineage_edges e
      ON e.tenant_scope_ref = d.tenant_scope_ref
     AND e.from_version_ref = d.version_ref
    WHERE d.depth < :approved_max_depth
      AND NOT e.to_version_ref = ANY(d.visited)
)
SELECT DISTINCT
    d.tenant_scope_ref,
    d.version_ref,
    v.dataset_ref,
    v.representation,
    v.lifecycle_state
FROM downstream d
JOIN governed_dataset_versions v
  ON v.version_ref = d.version_ref
 AND v.tenant_scope_ref = d.tenant_scope_ref
WHERE d.depth > 0
ORDER BY v.dataset_ref, d.version_ref;
~~~

### 31.1. Recursive traversal cần budget

DAG lớn có thể sinh nhiều paths đến cùng target. Đặt max depth, timeouts, row caps và materialized graph indexes phù hợp; không gửi toàn bộ raw graph/metadata cross-tenant cho caller không được phép.

### 31.2. Chỉ đi theo những cạnh có ý nghĩa

Một số edges như TRAINED_ON, SNAPSHOT_OF và EXPORTED_TO cần action khác với DERIVED_FROM. Production cần filter relationType, event validity/version, scope và graph semantics trước khi đánh giá impact.

### 31.3. Không tự xóa mọi target được trả

Dataset-level candidate có thể không chứa subject cụ thể. Cần record/partition membership checks, obligations/holds và output-specific remediation như recompute, reindex hoặc retrain review.

### 31.4. Missing edge là false negative có thể có

SQL chỉ đi qua graph đã ghi. Nếu notebook tạo unregistered CSV, nó không xuất hiện. Kết hợp storage discovery, export registry, runtime events và connector coverage.

### 31.5. Cần cân nhắc graph cycle theo version

Nếu alias datasetRef trỏ tới cùng logical output nhiều run, có thể tạo chu trình khi gộp versions. Version nodes và visited path tránh infinite recursion; không có nghĩa mọi vòng logical trong processing là lỗi.

## 32. SQL: phân tích cột và ảnh hưởng của nhãn mới

Khi một source field được nâng nhãn Restricted, có thể tìm field edges gần nguồn rồi truy vết versions cần đánh giá.

~~~sql
SELECT DISTINCT
    e.to_version_ref,
    v.dataset_ref AS output_dataset,
    f.output_field_ref,
    f.influence_type,
    e.transform_ref,
    e.evidence_state
FROM governed_lineage_edges e
JOIN governed_field_lineage f
  ON f.edge_ref = e.edge_ref
JOIN governed_dataset_versions v
  ON v.version_ref = e.to_version_ref
 AND v.tenant_scope_ref = e.tenant_scope_ref
WHERE e.tenant_scope_ref = :verified_tenant_ref
  AND e.from_version_ref = :source_version_ref
  AND f.input_field_ref = :approved_source_field_ref;
~~~

### 32.1. Influence type quan trọng

Một field có thể tham gia WHERE/JOIN mà không xuất trong SELECT. Nếu parser chỉ ghi VALUE_FLOW, sẽ bỏ indirect dependencies. Column-lineage policy cần nêu supported semantics và unknown/UDF gaps.

### 32.2. Muốn đi nhiều hop cần graph traversal riêng

Query chỉ phát hiện direct first-hop. Để tìm field impact nhiều hop, có thể build field-lineage graph (edge từ input field instance sang output field instance) và dùng recursive traversal có controls. Không coi direct query là full transitive coverage.

### 32.3. Policy engine kiểm tra nhãn

Một mapping có label mismatch không tự xác định mức hợp lệ; classification taxonomy, compartments, purpose và approved declassification review quyết định cần restrict/retag/remediate.

## 33. Java/Spring Boot: types cho run và lineage events

Các đoạn Java dưới đây là **architecture examples**, không phải thư viện chính thức hay dịch vụ production có đầy đủ giao dịch, auth và multi-tenant enforcement.

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedLineageProducer(
    String workloadRef,
    String authorizedTenantScopeRef,
    String approvedPurposeRef
) {}

public record DatasetVersionRef(
    String datasetRef,
    String versionRef,
    String schemaVersionRef,
    String representation
) {}

public record DatasetRunEvent(
    String eventRef,
    String runRef,
    String jobRef,
    String codeVersionRef,
    String transformVersionRef,
    Instant occurredAt,
    List<DatasetVersionRef> inputs,
    List<DatasetVersionRef> outputs,
    String approvedProjectionRef,
    String evidenceRef,
    String runState
) {}

public enum LineageEvidenceState {
    DECLARED,
    RUNTIME_OBSERVED,
    MANIFEST_VERIFIED,
    UNKNOWN
}

public record ImpactCandidate(
    DatasetVersionRef target,
    String relationType,
    LineageEvidenceState evidenceState,
    String reviewReason
) {}

public record ImpactReport(
    String requestRef,
    List<ImpactCandidate> candidates,
    boolean coverageComplete,
    List<String> limitations
) {}
~~~

### 33.1. Không nhận VerifiedLineageProducer từ JSON client tùy ý

Trusted workload identity phải được xác minh bởi infrastructure authentication, không cho API caller khai tenant và purpose rồi làm server tin.

### 33.2. Run event không chứa rows/raw SQL

List inputs/outputs, transformRef và evidenceRef là metadata; full SQL literal hoặc dataset samples có thể chứa PII. Nếu cần debug query, đặt ở kho kiểm soát riêng có sanitization.

### 33.3. Model không tự biết những bản không có lineage

ImpactReport.coverageComplete cần dựa trên connector quality và discovery, không tính bằng việc đã duyệt hết entries đang có trong graph.

## 34. Java/Spring Boot: service nhận lineage event có validation

Ví dụ minh họa **authorized metadata capture**. Phần lưu bền vững, schema validation, outbox, reconciliation và RLS phải được implement theo dự án.

~~~java
import org.springframework.stereotype.Service;

@Service
public final class GovernedLineageEventService {
    private final LineageEventAuthorizer authorizer;
    private final LineageEventValidator validator;
    private final LineageRegistry registry;
    private final SafeLineageAudit audit;

    public GovernedLineageEventService(
        LineageEventAuthorizer authorizer,
        LineageEventValidator validator,
        LineageRegistry registry,
        SafeLineageAudit audit
    ) {
        this.authorizer = authorizer;
        this.validator = validator;
        this.registry = registry;
        this.audit = audit;
    }

    public void capture(
        VerifiedLineageProducer producer,
        DatasetRunEvent event
    ) {
        authorizer.requireProducerScope(producer, event);
        validator.requireValidSchemaAndSafeMetadata(event);
        validator.requireInputsOutputsInAuthorizedScope(
            producer, event
        );

        if (!"COMPLETED".equals(event.runState())) {
            registry.recordRunStateWithoutPublishingOutput(
                producer, event
            );
            audit.recordMetadataOnly(
                event.eventRef(), event.runRef(), "RUN_NOT_PUBLISHED"
            );
            return;
        }

        // Must be backed by a real output/manifest check.
        if (!validator.outputManifestsVerified(event)) {
            registry.recordPendingVerification(producer, event);
            audit.recordMetadataOnly(
                event.eventRef(), event.runRef(), "PENDING_VERIFICATION"
            );
            return;
        }

        // Idempotent eventRef/runRef + version constraints
        // are required in the persistence implementation.
        registry.upsertVerifiedLineage(producer, event);
        audit.recordMetadataOnly(
            event.eventRef(), event.runRef(), "LINEAGE_RECORDED"
        );
    }
}

interface LineageEventAuthorizer {
    void requireProducerScope(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );
}

interface LineageEventValidator {
    void requireValidSchemaAndSafeMetadata(DatasetRunEvent event);

    void requireInputsOutputsInAuthorizedScope(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );

    boolean outputManifestsVerified(DatasetRunEvent event);
}

interface LineageRegistry {
    void recordRunStateWithoutPublishingOutput(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );

    void recordPendingVerification(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );

    void upsertVerifiedLineage(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );
}

interface SafeLineageAudit {
    void recordMetadataOnly(
        String eventRef, String runRef, String outcome
    );
}
~~~

### 34.1. Giới hạn quan trọng

- String runState và các record types cần validation/enum/version semantics trong production.
- Không mô tả outbox/transaction isolation, race giữa object manifest và event commit.
- Không tự derive classification hoặc retention từ event caller.
- Không reconcile discovered unregistered copies.
- Không hiển thị policy/ACL checks cho từng graph query.
- Code không có raw SQL logging, nhưng dependencies có thể log inputs nếu không cấu hình; cần test.

### 34.2. “Verified” là hợp đồng phải được implement

Method outputManifestsVerified cần kiểm tra actual object/version/schema/record count theo yêu cầu; chỉ có một boolean từ caller không phải evidence.

### 34.3. Không publish partial output như ready dataset

Một ETL ghi tệp Parquet trước khi transaction commit có thể tạo file tồn tại nhưng dataset chưa hoàn tất. Registry cần phân biệt staged/committed/verified và có cleanup orphan.

## 35. Pseudocode: impact analysis khi dữ liệu bị xóa hoặc đổi nhãn

Một request từ data owner hoặc deletion workflow có thể dùng graph để lập **kế hoạch rà soát**, không trực tiếp xóa mọi target.

~~~text
function assessDownstreamImpact(request):
    actor = identity.verifyAuthorizedRequester(request.actor)

    source = catalog.resolveControlledSource(
        request.sourceRef,
        actor.authorizedTenantScope
    )

    if not authorization.allowed(actor, source, request.action):
        return DENY

    policy = policyRegistry.loadCurrentPolicy(source)
    change = workflow.verifyTrustedChangeOrDeletionCase(request)

    if not change.authorized():
        return DENY

    graph = lineageGraph.traverseDownstream(
        sourceVersion = change.sourceVersion,
        maxDepth = approvedTraversalBudget,
        tenantScope = actor.authorizedTenantScope,
        includeRelations = approvedImpactRelations
    )

    candidates = []
    for target in graph.reachableTargets:
        exactScope = scopeResolver.verifyMembershipOrDependency(
            source, target, change.recordOrFieldScope
        )

        if exactScope.unknown():
            candidates.add(reviewCandidate(
                target, "MEMBERSHIP_UNKNOWN"
            ))
            continue

        obligations = governance.resolveCurrentObligations(target)
        hold = holdRegistry.currentEffectiveHold(target)

        if hold.applies():
            candidates.add(restrictAndReview(
                target, hold.reference
            ))
            continue

        if not authorization.canRemediateTarget(target, change):
            candidates.add(ownerReview(target))
            continue

        candidates.add(remediationPlanner.planByType({
            target,
            exactScope,
            changeType: change.type,
            currentRetention: obligations.retention,
            currentLabel: obligations.classification,
            recipientScope: obligations.recipient,
            targetRepresentation: target.representation
        }))

    candidates.addAll(
        discovery.reconcileUnregisteredCopiesAndExports(
            source, change
        )
    )

    report = impactLedger.persistMetadataOnly({
        sourceRef: source.opaqueRef,
        candidates,
        coverage: graph.coverage,
        limitations: graph.unknownEdges,
        policyVersion: policy.version
    })

    return REPORT_FOR_APPROVED_ACTIONS_AND_REVIEW
~~~

### 35.1. Revalidate trước destructive action

Hold, retention, recipient và permissions có thể đổi sau lúc lập plan. Trước xóa/reindex/retrain, người thực thi phải kiểm tra current policy/owner/version; nếu thiếu confidence, review thay vì delete bừa.

### 35.2. Một target có thể cần recompute, không chỉ delete

Nếu output aggregate phụ thuộc một event đã xóa, có thể cần tính lại group theo approved source set. Nếu dataset là training corpus, có thể phải rebuild snapshot và đánh giá model; nếu là partner export, cần recipient confirmation.

### 35.3. Policy no automatic “erasure from model”

Một graph có TRAINED_ON chỉ nêu quan hệ huấn luyện. Không đủ chứng minh một record cụ thể ảnh hưởng weights bao nhiêu hoặc đã được loại hoàn toàn; quyết định xử lý model cần chuyên môn, obligations và evidence.

### 35.4. Không coi traversal coverage là 100%

Notebooks, third-party exports, log dumps, external AI provider copies có thể thiếu event. Report cần unknown scope, owner và next action, không tuyên bố universal remediation.

## 36. Reproducibility và độ đúng của dataset lineage

Lineage không chỉ phục vụ bảo mật; nó còn giúp giải thích kết quả phân tích/model.

### 36.1. Reproducible run manifest

Để tái lập một dataset hoặc feature snapshot, cần:
- Exact input dataset versions và source consistency boundaries.
- Query/transform logic version.
- Code commit và configuration version.
- Library/runtime/container version phù hợp.
- Random seed khi dùng randomness và ý nghĩa của seed.
- Timezone/currency/unit semantics.
- Partition/window/filter definitions.
- Output manifest/hash/schema version.
- Nondeterminism notes: external APIs, concurrent writes, changing reference tables.

### 36.2. Byte-equal khác business-correct

Một output có checksum đúng vẫn có thể join sai tenant, làm tròn số tiền hoặc dùng timestamp không đúng. Lineage provenance giúp tìm nguyên nhân, nhưng cần data quality tests và business reconciliation.

### 36.3. Nondeterministic transformations

Một job dùng random sampling, approximate algorithms hoặc model inference có thể tạo bytes khác khi re-run cùng inputs. Reproducibility contract cần ghi tolerance/seed/model version và methodology, không tuyên bố hash mismatch luôn corruption.

### 36.4. Không lưu raw training/test rows chỉ để chứng minh tái lập

Manifest, dataset snapshotRefs và approved secure storage đủ cho nhiều use cases; lineage service không tự tạo thêm full training copy.

## 37. Phát hiện orphan datasets và reconciliation

Một hệ thống lineage chỉ ghi những job đã đăng ký sẽ không biết các file được tạo bằng ad hoc SQL, notebook, BI export hoặc manual copy.

### 37.1. Observed vs expected

- **Expected**: assets/copies theo approved pipeline, purpose, recipient, retention.
- **Observed**: storage/warehouse/BI/provider inventories và runtime events trong phạm vi.
- **Finding**: UNREGISTERED_DATASET, UNKNOWN_OWNER, EXTRA_COPY, STALE_VERSION, LABEL_DRIFT, ACCESS_DRIFT, RETENTION_DRIFT hoặc MISSING_EXPECTED.

### 37.2. Reverse join

Tìm observed assets không có node/versionRef trong approved catalog, không chỉ đi từ graph đã biết. Ghi discovery time, source connector/coverage và metadata, review owner; không tự xóa mọi orphan vì có thể là evidence/hold.

### 37.3. Incomplete discovery không là clean bill of health

Nếu scanner bị 403, timeout hoặc bỏ qua version history, không kết luận “không có bản sao”. Report coverage/unknown, retry và chịu trách nhiệm khắc phục observation gaps.

### 37.4. Drift sau policy change

Một source được nâng nhãn Restricted, nhưng output dashboards còn Internal; impact graph hỗ trợ tìm vùng sai. Backend permissions phải được sửa, không chỉ cập nhật tag lineage.

### 37.5. Khi deletion vẫn chưa thực thi

Một edge/data node có status DELETE_REQUESTED nhưng file còn trong object version hoặc vector index vẫn phục vụ. Reconciliation cần actual provider check, không dựa trên sự kiện yêu cầu.

## 38. Quyền truy vấn lineage: RBAC, ABAC và separation of duties

Một lineage graph có thể tiết lộ business-sensitive architecture, routes, provider recipients, field classifications và record membership.

### 38.1. Các loại người dùng

| Actor | Quyền thường phù hợp | Không tự được cấp |
|---|---|---|
| Data steward | Đọc catalog và lineage trong domain | Download raw datasets |
| Data owner | Phê duyệt policy/purpose và review impact | Bypass hold/tenant rules |
| Pipeline operator | Ghi metadata run trong scope workload | Khai báo classification Public tùy ý |
| Security/privacy reviewer | Review nhãn/obligation/evidence cần thiết | Export metadata toàn công ty vô hạn |
| Data analyst | Xem lineage của datasets được phép dùng | Subject membership index |
| MLOps engineer | Model/feature lineage trong project | Truy xuất raw personal contacts |
| Deletion operator | Thực thi approved disposal plans | Xóa final backup/held evidence trái quyền |
| Auditor | Read-only evidence scoped | Thay graph hoặc raw content mặc định |
| External partner | Chỉ receipt/scope trong hợp đồng | Xem toàn internal graph |

### 38.2. Enforcement phải ở API và storage

UI ẩn node không đủ nếu graph API có thể truy vấn toàn tenant. Enforce resource/action/purpose/tenant tại server; dùng row/column scopes hoặc graph query filters phù hợp.

### 38.3. Metadata access cũng phải được audit

Tra subject-level deletion impact hoặc dataset có label cao có thể là hành vi nhạy cảm. Audit actorRef, resource scope, action và outcome, không đưa payload/SQL literals vào log.

### 38.4. Identity của workload và dữ liệu nguồn khác nhau

Service account được quyền ghi lineage event không có nghĩa được phép đọc raw source data hoặc gọi DELETE trên target. Tách producer, graph viewer, policy reviewer và remediation executor.

### 38.5. Cross-tenant joins và graph traversal

Một lineage edge từ source tenant A sang output tenant B có thể hợp lệ trong một use case được duyệt hoặc là leak. Không mặc định cho graph query cross-tenant; yêu cầu explicit authorization và kiểm soát recipient.

## 39. Threat model và những rủi ro bảo mật của lineage

Một hệ thống lineage không chỉ nhận metadata trung tính. Nó có thể trở thành **bản đồ tập trung** của những nguồn dữ liệu nhạy cảm, người nhận, phiên bản và luồng xử lý của toàn tổ chức.

### 39.1. Những mối đe dọa thường gặp

- **Metadata exfiltration:** người không có quyền xem graph biết asset restricted nằm ở đâu, output đi tới vendor nào hoặc model nào dùng nó.
- **Event spoofing:** workload không được ủy quyền gửi lineage event khai rằng dataset đã được sanitize/anonymized hoặc không có input nhạy cảm.
- **Provenance tampering:** run hoặc manifest refs bị sửa để che nguồn của dataset.
- **Cross-tenant edge:** edge nhầm hoặc cố ý nối dataset của tenant A sang output của tenant B, tạo leak khi query.
- **SQL literal leakage:** static/query capture lưu raw tokens, email hoặc identifiers trong transformation metadata.
- **Graph traversal overreach:** một query impact không giới hạn đọc toàn bộ consumers/source providers.
- **Stale classification:** edge/copy đã nâng nhãn nhưng catalog vẫn dùng label cũ.
- **Delete spoofing:** job chỉ phát event DELETE_SUCCESS mà chưa xóa object/version thật.
- **Missing events:** notebook, manual exports và failed publish không có provenance.
- **Retention abuse:** dùng lý do “data governance” để giữ raw record mappings vô hạn.
- **Indirect disclosure:** một graph hoặc count query tiết lộ sự tồn tại của một người trong training dataset.

### 39.2. Defense in depth

Áp workload authentication, event schema validation, signed/controlled run references khi phù hợp, append-only evidence hoặc tamper detection, graph authorization, allowlisted metadata, retention schedule và independent storage discovery. Các lớp này hỗ trợ nhau; không một control đơn lẻ đủ cho mọi threat.

### 39.3. Data poisoning trong analytics/AI

Một dataset giả hoặc nguồn dữ liệu bị thao túng có thể được đưa vào training và ảnh hưởng model. Lineage giúp tìm input version/producer, nhưng không tự xác minh nội dung là đúng. Cần provenance integrity, schema/data quality checks và training gate.

### 39.4. Graph query như một đường side-channel

Ngay cả khi ẩn dữ liệu raw, query “mẫu huấn luyện có chứa recordRef X không” có thể tiết lộ membership. Dùng actor/case verification, controlled aggregation và output minimization cho những truy vấn nhạy cảm.

## 40. Bằng chứng kỹ thuật: integrity, confidence và run lifecycle

**Graph completeness** và **evidence integrity** là hai yêu cầu khác nhau. Một DAG đầy đủ nhưng mũi tên do một caller giả mạo tạo ra vẫn không đáng tin.

### 40.1. Quản lý run lifecycle

Một job có thể có trạng thái:

~~~text
REGISTERED
  -> STARTED
  -> INPUT_SNAPSHOT_RESOLVED
  -> PROCESSING
  -> OUTPUT_STAGED
  -> OUTPUT_VALIDATED
  -> OUTPUT_COMMITTED
  -> LINEAGE_RECORDED

Failure at any step -> RETRYABLE / FAILED / REVIEW_REQUIRED
Never publish staged or unverified output as ready dataset.
~~~

### 40.2. Snapshot consistency

Nếu input bảng A chụp lúc 09:00 còn input B chụp lúc 09:05 trong khi doanh nghiệp đang cập nhật, output có thể không nhất quán. Ghi transaction snapshot, event-time/watermark và input source versions. Không tự dùng runStartedAt làm mốc dữ liệu nhất quán.

### 40.3. Hash và checksum

Digest giúp xác minh bytes của một representation/manifest nhất định. Hash của Parquet compressed và CSV cùng nội dung logic có thể khác. Digest cũng không chứng minh field mapping, purpose, ACL hoặc deletion. Cần business completeness checks riêng.

### 40.4. Actual output vs event

Nếu lineage event tới catalog nhưng target table write bị rollback, không được coi output đã tồn tại. Ngược lại nếu object write thành công nhưng event thất bại, tạo orphan cần reconciliation. Thiết kế idempotent runRef/manifestRef và actual state checks.

### 40.5. Confidence không là một tỷ lệ tự động

Một cạnh RUNTIME_OBSERVED có thể mạnh hơn DECLARED nhưng vẫn chưa kiểm chứng output content. Ghi nguồn, phạm vi, timestamp, mức bằng chứng và limitations thay vì gán confidence=100% tùy ý.

## 41. Monitoring và metrics đánh giá lineage

Một hệ thống lineage thành công cần **độ bao phủ, độ mới, khả năng hành động và độ trung thực của kết quả**.

| Metric | Câu hỏi cần trả lời |
|---|---|
| % critical datasets có owner và version | Governance coverage |
| % critical jobs phát runtime events | Capture coverage |
| % actual storage outputs map vào catalog | Orphan detection |
| % edges có validated input/output versions | Evidence quality |
| % fields thuộc approved projection | Field minimization |
| Số schema/label drift chưa review | Policy backlog |
| Số high-risk cross-tenant edges | Isolation exposure |
| Số unregistered exports/notebook outputs | Shadow copies |
| Số training/model versions có snapshot refs | MLOps reproducibility |
| Số RAG index entries còn sourceVersion refs | Content provenance |
| Số deletion requests thiếu downstream mapping | Deletion coverage gap |
| Số stale downstream datasets sau correction | Data quality/disposal lag |
| Số assets expired nhưng chưa disposed | Retention execution |
| Số holds quá hạn review | Over-retention |
| Số restore/replay resurrected records | Deletion protection regression |
| Graph query latency/max depth violations | Runtime reliability |
| Unknown/unverified lineage count | Uncertainty |
| Event lag/loss/duplicate rate | Capture trustworthiness |
| Sensitive metadata leakage findings | Privacy of lineage |
| Unauthorized graph query attempts | Security monitoring |

### 41.1. Không dùng số edges như KPI duy nhất

Một graph hàng triệu edges có thể trông lớn nhưng thiếu source version/tenants hoặc chưa theo dõi được exports. Chất lượng được đo theo câu hỏi nghiệp vụ và policy controls, không chỉ số mũi tên.

### 41.2. Không loại Unknown khỏi mẫu số

Nếu một connector không đọc được data warehouse vì 403, không báo “mọi nguồn được quan sát đều compliant” như thể là 100%. Ghi coverage denominator, connector health, scan lag, freshness và unknown.

### 41.3. Metrics không chứa raw identifiers

Không dùng phone, email, tokens hoặc dataset object key có PII làm metric label. Với tập nhỏ và nhạy cảm, review disclosure risk của counts.

### 41.4. Theo dõi thời gian xử lý impact

Khi source schema/label/deletion đổi, đo thời gian phát hiện downstream, owner review, remediation và actual verification, tách high-risk assets.

## 42. Runbook: thay đổi schema, nhãn hoặc purpose

Lineage có giá trị khi một thông tin nguồn thay đổi và cần biết người tiêu thụ bị tác động.

### 42.1. Khi schema thay đổi

1. Nhận schema-change event từ nguồn tin cậy.
2. Xác định datasetRef/version, fields và transformation semantics.
3. Chạy direct + transitive downstream traversal trong scope.
4. Xem field/partition lineage coverage và dynamic SQL/UDF unknowns.
5. Xác định BI dashboards, feature definitions, training jobs và RAG pipelines cần kiểm thử.
6. Chạy contract tests cho type/units/nullability và join semantics.
7. Cập nhật approved projection/transform version.
8. Migrate/rebuild affected targets theo owner approval.
9. Ghi exact run/manifest versions và verify data quality.
10. Gửi thông báo cho downstream owners; không âm thầm sửa lịch sử.

### 42.2. Khi field được nâng classification

1. Lấy effective label và lý do từ catalog có thẩm quyền.
2. Tìm nodes/edges có field trực tiếp và gián tiếp.
3. Đánh giá output có còn raw/linkable hoặc đã declassify được phê duyệt không.
4. Thu hẹp quyền/copy exposure theo risk và thẩm quyền.
5. Kiểm tra shares, vendors, BI exports, vector indexes và training snapshots.
6. Cập nhật ACL, tags, field profiles và retention obligations.
7. Verify effective access bằng test negative/positive.
8. Không chỉ sửa label trong graph rồi coi downstream đã an toàn.

### 42.3. Khi purpose thay đổi

Một data scientist muốn dùng delivery contact để marketing model. Lineage cho biết fields/source; nhưng **purpose change cần quyết định mới** chứ không kế thừa quyền từ job đã chạy cho mục đích khác. Thực thi deny hoặc review trước khi tạo training dataset mới.

### 42.4. Khi nguồn được correction

Tìm output versions bị stale; recompute theo input corrected, ghi version mới và không giấu provenance. Nếu model training cũ dùng giá trị sai, đánh giá nhu cầu retrain/rollback thay vì chỉ update dashboard.

## 43. Case study: data lineage cho dự báo giao hàng trễ

### 43.1. Bối cảnh

Hệ thống gồm Order DB, Delivery Events, Support Portal, data lake, warehouse, BI dashboard, feature store, training/evaluation datasets, model registry và RAG support bot. Mục đích được phê duyệt là **theo dõi giao hàng và dự báo trễ bằng các thuộc tính vận hành cần thiết**.

Nguồn dữ liệu:

~~~text
orders:
  tenant_ref
  order_ref
  completed_at
  customer_ref
  delivery_region
  payment_credential_ref

recipient_contact:
  order_ref
  recipient_name
  recipient_phone
  shipping_address

delivery_events:
  tenant_ref
  order_ref
  event_at
  event_type
  route_id
  actual_delivery_at

support_cases:
  case_ref
  order_ref
  ticket_status
  note_text
~~~

Phân loại các trường phải theo policy thực; trong ví dụ phone/address là Confidential, payment credential reference có rủi ro cao và note_text là Unknown cho tới khi review.

### 43.2. Pipeline thiếu lineage và minimization

Một notebook dùng SELECT * từ cả bốn bảng, join theo orderRef mà bỏ tenantRef, ghi Parquet cho training vào object storage. Sau đó một model training job nạp file, còn analyst export CSV và đẩy nội dung support_note vào RAG index. Graph chỉ ghi "data lake → model".

Hậu quả có thể gặp:
- Nhập raw contact/payment fields vượt purpose.
- Ghép lẫn tenants vì join key sai.
- Không biết snapshot/source versions model đã dùng.
- Support notes chưa phân loại được đi vào embeddings.
- Export và object versions không có owner/retention.
- Source deletion/correction không truyền tới feature store và index.
- Vendor/provider nhận data không có recipient review.
- Không thể giải thích data-quality drift của model.

### 43.3. Thiết kế cải tiến

1. **Source contract:** Data owner phê duyệt fields vận hành cần thiết và loại raw phone/payment credentials khỏi pipeline AI.

2. **Ingest:** CDC/batch runs ghi source datasetRef/snapshot/watermark và event versions.

3. **Projection:** SQL chọn approved fields sớm, có tenant predicate và join trên composite scope.

4. **Warehouse:** mỗi materialized dataset có version, schema/field lineage, manifest và effective label.

5. **Features:** định nghĩa feature version, approved event-time windows và point-in-time join.

6. **Training:** lưu training/evaluation dataset snapshots, splits, code/config và model registry refs.

7. **RAG:** chỉ ingest documents đã phân loại và duyệt, giữ chunk/source/index versions, enforce ACL trước retrieval.

8. **Copy inventory:** ghi BI exports, model evaluation artifacts, vendor transfers, notebook outputs và restore test datasets.

9. **Lifecycle:** source/deletion/hold events kích hoạt impact plan, actual copy disposition/recompute và restore gate.

10. **Evidence:** per-run lineage events với output manifest, coverage và metadata-only audit.

### 43.4. Một graph cải tiến

~~~mermaid
flowchart LR
    A["orders v17"] --> C["approved_delivery_projection v3"]
    B["delivery_events v6"] --> C
    C --> D["delivery_mart v8"]
    D --> E["late_delivery_features v4"]
    E --> F["training_snapshot v7"]
    F --> G["model v8"]
    D --> H["BI dashboard v5"]
    I["approved_support_docs v2"] --> J["chunk_set v4"]
    J --> K["RAG index v5"]
    K --> L["support retrieval with ACL"]
    M["deletion/correction registry"] -. "revalidate" .-> D
    M -. "recompute/review" .-> E
    M -. "remove affected chunks" .-> K
~~~

### 43.5. Kịch bản deletion

Khi một yêu cầu xóa hợp lệ áp vào record ở orders:
- Tìm trực tiếp version/partition của orders và các consumers.
- Xác minh membership thực trong warehouse/feature store, không tự giả định mọi output chứa record.
- Kiểm tra retention/holds và source record family.
- Recompute/delete affected target rows, materialized outputs, features và index chunks khi được phép.
- Đánh giá model artifact nếu training snapshot chứa record; không khẳng định file delete đã loại tác động khỏi model.
- Gửi scoped requests tới external recipients nếu có.
- Kiểm tra restore/replay tombstones để không hồi sinh.
- Ghi actual outcomes, pending/held/unknown và evidence refs.

### 43.6. Kết quả cần đo

| Mục tiêu | Bằng chứng |
|---|---|
| Training không lấy raw phone | Projection/schema tests + runtime evidence |
| Join không lẫn tenant | SQL contract tests |
| Feature point-in-time đúng | Event-time test + feature version |
| Model version có reproducible inputs | Manifest/code/config/split refs |
| RAG tôn trọng source ACL | Retrieval authorization tests |
| Deletion được đánh giá downstream | Impact graph + membership resolution |
| Copies có lifecycle riêng | Export/backup/provider ledger |
| Không bỏ lọt unknown | Coverage và orphan discovery reports |

## 44. Áp dụng vào CI/CD và change management

Lineage tốt không nên chỉ được lập sau incident. Nó cần tham gia vào vòng thay đổi schema, SQL, workflow và model.

### 44.1. Trước merge

- Kiểm tra query/feature definitions có column/field allowlist.
- Kiểm tra source/target owner và purpose refs tồn tại.
- Flag join thiếu tenant scope hoặc query SELECT * trên source nhạy cảm.
- Validate schema/contract version và transformation mappings.
- Flag new external recipients, storage regions và provider sinks.
- Kiểm tra sự thay đổi label/obligation propagation.
- Yêu cầu review khi hạ nhãn hoặc thêm input Restricted.

### 44.2. Khi deploy

- Emit event theo run/job/code version.
- Confirm actual inputs/outputs và manifest.
- Compare runtime observed lineage với approved dependency plan.
- Không publish partial output như complete.
- Monitor event gaps/orphan outputs và schema drift.
- Chỉ publish BI/model/index khi current access/label/retention checks đạt.

### 44.3. Khi rollback

Rollback code không tự rollback dataset versions hoặc external exports. Ghi version graph và đánh giá outputs đã materialize, model/checkpoints, index/BI caches, deletion state và quyền hiện hành.

### 44.4. Synthetic tests thay raw production samples

Khi chứng minh column lineage, dùng test datasets giả và controlled manifests. Không dump raw customers ra CI logs/artifacts.

## 45. Ma trận kiểm thử Data lineage cho dataset

| Tình huống | Kết quả mong đợi |
|---|---|
| Một ETL đọc đúng sourceVersion, ghi output verified | Có runtime edge với runRef/manifest |
| DAG khai input khác actual runtime | DECLARED/RUNTIME drift finding |
| Input snapshot chưa được commit | Không publish edge như complete |
| Output object ghi thành công nhưng event thất bại | Orphan discovered/reconciled |
| Event completed nhưng object không tồn tại | Verification fail/PENDING |
| Retry same eventRef/runRef | Idempotent, không tạo cạnh ảo |
| Schema v2 → v3 đổi đơn vị phút thành giây | Contract/impact tests |
| Source thêm trường Restricted mới | Projection allowlist không tự copy |
| Dynamic SQL parser thiếu dependency | UNKNOWN coverage, runtime check |
| UDF dùng input field trong điều kiện | Influence/coverage review |
| JOIN thiếu tenantRef | Isolation test fail |
| User tenant A truy vấn lineage tenant B | Deny/NotFound |
| Field nằm trong WHERE nhưng không output | Indirect dependency được xét |
| Column lineage parser chỉ bắt SELECT | Coverage limitation |
| Row-level mapping cần raw phone | Privacy design review |
| Hash phone để làm opaque ID | Linkability assessment |
| Training split thay seed/method | Version/provenance change |
| Training snapshot không có manifest | Reproducibility gap |
| Feature offline v4, online v5 | Version consistency drift |
| Feature dùng event xảy ra sau prediction time | Point-in-time leakage fail |
| CDC delete event mất ở sink | Deletion propagation finding |
| Late event làm daily aggregate đổi | Correction/version linkage |
| Source row được xóa, warehouse vẫn có | Downstream delete candidate |
| Source row không thuộc filtered target | Membership check tránh xóa nhầm |
| Aggregate phụ thuộc row đã xóa | Recompute review |
| Materialized view vẫn chứa old version | Stale output |
| Object current path bị xóa, noncurrent còn | Version-specific copy review |
| Unregistered BI CSV export | Independent discovery finding |
| Notebook output không có lineage | Unknown/unregistered output |
| Vector index có chunk của doc đã xóa | Remove/reindex/verify |
| RAG retrieval trả chunk ngoài current ACL | Authorization fail |
| AI prompt/tool output chứa raw customer data | Field minimization fail |
| External model provider lưu copy không xác nhận | Pending/unknown recipient |
| Xóa training file và tuyên bố model unlearned | Assertion invalid; review model |
| Dataset có legal hold active | Không destructive delete trong scope |
| Hold release sau retention expiry | Re-evaluate disposition |
| Source label tăng nhưng output giữ nhãn thấp | Label drift + controls |
| Aggregate nhóm một khách được gọi Public | Inference review fail |
| Data steward có quyền graph, không raw data | Raw access denied |
| Graph metadata có SQL literal chứa token | Sanitization test fail |
| Dataset key có raw email | Metadata leakage finding |
| Backup restore đưa deleted row vào serving | Restore gate fail |
| Restore dùng ACL của nhân viên đã nghỉ | Reapply current IAM |
| Query graph vượt maxDepth | Bound/timeout/controlled result |
| Scan thiếu quyền dẫn tới zero candidates | UNKNOWN, không 100% clean |
| Observed output không có catalog node | Reverse discovery identifies orphan |
| Event timestamp bị lệch hoặc đến muộn | Correct ordering/version reconciliation |
| Corrupt output manifest | Integrity verification fail |
| Đồng nhất hash CSV và Parquet bằng bytes | Không suy logical equality |
| Multiple graph paths tới một target | Deduplicated candidates, preserved evidence |
| Query membership index trái purpose | Access denied và minimal audit |
| Retention hết nhưng snapshot đang hold | Review scope; không bypass |
| Reviewer tự đổi label Public | Chỉ policy authority được duyệt |
| Lineage metadata quá hạn audit | Metadata lifecycle/disposal |

### 45.1. Test thuận và test nghịch

Cần xác minh pipeline hợp lệ vẫn chạy, model training có reproducible dataset versions và truy vấn impact đúng. Đồng thời cross-tenant access, raw fields, missing events, false deletion claims và hold violations phải bị phát hiện.

### 45.2. Test end-to-end với data synthetic

Tạo orders/events giả, chạy projection → feature dataset → training snapshot → RAG index giả; tạo schema change, deletion và hold; truy vấn graph; xác minh actual outcomes và không rò raw test values trong metadata/logs. Không sử dụng production personal data trong ví dụ.

### 45.3. Kiểm tra giới hạn observation

Thử ngắt connector, bỏ event, lỗi API pagination, missed notebook export để chắc hệ thống báo Unknown/Incomplete thay vì hoàn tất giả.

## 46. Sự cố: dataset nhạy cảm bị đưa vào training ngoài mục đích

Giả sử một analyst tạo training snapshot từ orders và support_notes, có raw phone trong noteText, rồi gửi snapshot sang một provider AI chưa được duyệt.

### 46.1. Các bước ứng phó

1. Xác minh nguồn sự cố, snapshotRef, provider/recipient và affected fields.
2. Contain permissions/exports/job schedule trong thẩm quyền; không tự phá evidence cần giữ.
3. Xem source classification và purpose hiện hành.
4. Dùng lineage để tìm upstream source versions và downstream model/checkpoints, evaluations, notebook exports, cached features.
5. Kiểm tra manifests để xác nhận nội dung và scope có bằng chứng, không tự đoán từ dataset name.
6. Kiểm tra data recipients/subprocessors và actual transfers.
7. Xác định retention/hold exceptions và nghĩa vụ tương ứng với từng copy.
8. Lập scoped deletion/restriction/rotations/retraining review theo owner/Privacy/Security/Legal phù hợp.
9. Theo dõi provider reported actions khác verified deletion.
10. Recheck access, logs, caches, object versions, training artifact state và restore gates.
11. Sửa source allowlists, train dataset contracts và CI checks.
12. Ghi postmortem có minimal metadata và những giới hạn chưa xác minh.

### 46.2. Lineage không thể kết luận exposure tuyệt đối

Một graph có thể có cạnh EXPORTED_TO nhưng không chứng minh partner đã mở file; ngược lại không thấy cạnh không chứng minh chưa có export ngoài luồng. Kết hợp network/provider logs, controlled inventory và statements khi phù hợp.

### 46.3. Không dùng incident làm lý do tạo thêm bản raw

Không forward full training dataset vào chat hoặc issue để “tìm hiểu”. Dùng controlled evidenceRef, summary counts và truy cập trong môi trường quản lý.

## 47. Anti-patterns cần tránh

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| Lineage chỉ có bảng tên datasets | Không biết versions/fields | Versioned nodes + mappings |
| Xem DAG declaration là actual execution | Bỏ fallback/runtime branches | Runtime events/reconciliation |
| Ghi graph là chứng cứ đã xóa | Storage vẫn có bản copy | Actual provider verification |
| Xóa source và bỏ qua downstream | Feature/cache/export còn | Impact traversal + actions |
| Ghi tất cả row values vào lineage DB | Tạo kho PII mới | Metadata-first refs |
| Full SQL text chứa literals | Lộ secrets/identifiers | Sanitized templates |
| Lưu raw phone trong object key | Lộ qua catalogs/logs | Opaque IDs |
| Không xem data owner/purpose | Hợp thức hóa sử dụng ngoài scope | Governance checks |
| Tự gọi hashed data Anonymous | Linkability | Risk/transform review |
| Aggregation tự hạ label Public | Small group inference | Declassification approval |
| SELECT * từ raw warehouse | Field mới chảy vào AI | Projection allowlist |
| Join không gắn tenant | Cross-tenant mixing | Scope-aware SQL and authorization |
| Không ghi schema/code version | Không tái lập được | Reproducibility manifest |
| Feature store không có snapshotRef | Offline/online drift | Feature version lineage |
| Training split không version | Evaluation không tái lập | Split/method metadata |
| Xóa training CSV = model unlearned | Kết luận không có bằng chứng | Model impact review |
| Chỉ xóa PDF, quên vectors | RAG còn tài liệu | Chunk/index lineage |
| Không áp current ACL khi RAG | Truy xuất sai quyền | Authorization before retrieval |
| Catalog báo 100% vì scanner im | Blind spots | Coverage/health accounting |
| Chỉ truy đồ thị từ known nodes | Bỏ orphan outputs | Reverse discovery |
| Auto delete orphan | Xóa hồ sơ đang hold | Owner/hold review |
| Hold toàn domain vô hạn | Over-retention | Scoped hold and review |
| Dùng một TTL cho mọi derivative | Sai mục đích | Per-record-family schedules |
| Không có restore tombstones | Hồi sinh dữ liệu đã xóa | Current deletion gate |
| Query graph mở toàn công ty | Lộ architecture/partners | RBAC/ABAC/tenant scope |
| Event publish trước output commit | Edge ảo | State/manifest verification |
| Bỏ partial runs | Mất evidence/copies | Explicit staged/failed states |
| Chỉ kiểm tra hash | Sai business logic vẫn lọt | Quality/semantics tests |
| Lỗi event collector bị bỏ qua | Lineage thiếu mà không biết | Reliability/coverage metrics |
| Không biết copy từ BI/export | Vùng mù deletion | Copy ledger integration |
| Giữ event metadata vô hạn | Overcollection | Evidence retention |
| Không tính chi phí row lineage | Graph phình/rủi ro | Risk-based granularity |

## 48. Bài tập tình huống

### A — Có graph nhưng không có snapshot version

Model v8 dùng feature late_delivery_features, nhưng catalog chỉ lưu tên feature.

**Câu hỏi:** Có thể tái lập training không?

**Gợi ý:** Thiếu feature definition/version, input snapshot/watermark, split, code/config và environment refs; cần reproducibility manifest.

### B — Data scientist gọi hash(phone) là anonymous

Dataset AI giữ hash số điện thoại, cùng customerRef và timestamp.

**Câu hỏi:** Có thể hạ Public tự động?

**Gợi ý:** Không. Hash phone có thể brute-force/link, join thêm identifiers; cần risk review, authority và controls.

### C — Source delete, output aggregate còn

Một đơn được xử lý xóa; báo cáo count theo vùng/ngày vẫn dùng dữ liệu lịch sử.

**Câu hỏi:** Có phải xóa ngay cả báo cáo?

**Gợi ý:** Cần obligations/hold, output risk, group size, retention và recompute logic. Không đồng nhất mọi derived aggregate với raw record.

### D — Training data có raw phone nhưng model output không chứa phone

**Câu hỏi:** Điều đó đã đáp ứng minimization?

**Gợi ý:** Chưa. Dữ liệu không cần đã được ingest/training; kiểm tra purpose, projection, copies và model impact.

### E — Notebook tạo CSV ngoài DAG

Scanner thấy bucket file lạ mà graph không có cạnh nguồn.

**Câu hỏi:** Nên kết luận gì?

**Gợi ý:** UNREGISTERED_COPY/UNKNOWN_LINEAGE, owner review và controlled discovery; không coi không có edge là không tồn tại.

### F — SQL join thiếu tenant

orders và delivery_events cùng orderRef ở hai tenants khác nhau.

**Câu hỏi:** Lineage có tự chặn cross-tenant?

**Gợi ý:** Không. Backend query authorization, tenant-aware join tests và data quality controls phải thực thi; lineage giúp phát hiện.

### G — Customer delete và model weights

Training dataset chứa dữ liệu khách đã xử lý xóa; file snapshot được xóa.

**Câu hỏi:** Có thể báo dữ liệu đã xóa khỏi model?

**Gợi ý:** Không tự suy. Cần review model training scope, khả năng retraining/unlearning/retirement và evidence.

### H — RAG document mới nhưng embeddings cũ

PDF v3 đã thay v2 nhưng vector index vẫn tham chiếu chunks v2.

**Câu hỏi:** Có thể phát hiện thế nào?

**Gợi ý:** Chunk/sourceVersion/indexVersion lineage và stale-version reconciliation, reindex/cleanup.

### I — Gắn nhãn Restricted ở nguồn

Output mart trước đây gắn Internal.

**Câu hỏi:** Có cần sửa nhãn ngay không?

**Gợi ý:** Thu hẹp access theo rủi ro, xác định field/row influence và transformations, kiểm tra declassification có thẩm quyền, rồi reclassify/remediate.

### J — Legal hold trên một phần dataset

Một case đang hold 10 records; job deletion muốn xóa cả Parquet partition.

**Câu hỏi:** Quyết định phù hợp?

**Gợi ý:** Đánh giá scoped hold, copy/partition layout, replacement và records policy; không xóa bừa hoặc giữ vô hạn mọi dữ liệu không liên quan.

### K — Run event COMPLETED nhưng output object thiếu

**Câu hỏi:** Có thể coi dataset READY?

**Gợi ý:** Không; output manifest/schema/availability verification và reconcile event vs actual state.

### L — Metadata query lộ nguồn dữ liệu Restricted

Một analyst không được phép xem Restricted dataset nhưng graph UI hiển thị source/recipient và SQL literal.

**Câu hỏi:** Vấn đề?

**Gợi ý:** Graph metadata tự là asset nhạy cảm; enforce query permissions, sanitize SQL và audit.

### M — CDC replay khôi phục record đã xóa

Sau DR, sink dựng lại từ event INSERT cũ mà không áp tombstone.

**Câu hỏi:** Thiếu control?

**Gợi ý:** Current deletion registry/checkpoint/restore gate trước serving.

### N — Một field nằm trong WHERE

Column lineage parser báo output không liên quan riskFlag vì không có riskFlag trong SELECT.

**Câu hỏi:** Kết luận có đúng?

**Gợi ý:** Không; WHERE/JOIN influence có thể quyết định record xuất hiện. Cần indirect dependencies hoặc coverage limitation.

### O — Hai file giống dữ liệu nhưng khác hash

Một file JSON và một file Parquet nén biểu diễn cùng records; system cho rằng không liên quan vì digest khác.

**Câu hỏi:** Thiếu gì?

**Gợi ý:** Representation-aware matching, schema/manifest/lineage, không chỉ byte hash.

### P — Scanner mất quyền, báo không có dữ liệu training cũ

**Câu hỏi:** Có thể xác nhận không còn copies?

**Gợi ý:** Không. UNKNOWN_COVERAGE, repair access, provider/version check và report limitation.

## 49. Checklist triển khai Data lineage cho dataset

### 49.1. Inventory và identity

- [ ] Có owner, steward, purpose và classification cho dataset.
- [ ] DatasetRef, versionRef, schemaVersion và representation phân biệt rõ.
- [ ] Có input snapshotRef/watermark, jobRef/runRef/code/config versions.
- [ ] Có data map cho data lake/warehouse/BI/feature store/model/RAG/exports.
- [ ] Có bản sao, versions, replicas, caches, logs và test assets trong inventory.
- [ ] Không dùng raw phone/email/customer data làm IDs hoặc metadata công khai.
- [ ] Metadata lineage cũng có ACL, retention và audit.

### 49.2. Capture và chất lượng

- [ ] Có static declarations và runtime events khi hỗ trợ.
- [ ] Output lineage gắn với actual committed/verified manifest.
- [ ] Job failures/partial writes có state, retry và reconciliation.
- [ ] Dataset-level edges có relation semantics.
- [ ] Column-level lineage ghi direct/indirect influences khi có.
- [ ] Record/subject-level tracing chỉ dùng trong authorized workflows.
- [ ] Có confidence/coverage/freshness và Unknown states.
- [ ] Có reverse discovery cho orphan datasets/exports.
- [ ] Có schema drift tests và projection allowlists.
- [ ] Có data-quality/business completeness checks, không chỉ hash.

### 49.3. Analytics và AI

- [ ] Feature definitions có versions và point-in-time semantics.
- [ ] Offline/online feature stores có consistency checks.
- [ ] Training/validation/test snapshots, splits và model run refs được ghi.
- [ ] Model artifacts, checkpoints, evaluations và providers có lineage.
- [ ] RAG document/chunk/vector/index có sourceVersion mappings.
- [ ] Retrieval kiểm tra current user/tenant/record ACL trước prompt.
- [ ] Không tự xem embeddings/hashed IDs là anonymous.
- [ ] Không tuyên bố file deletion đã xóa ảnh hưởng khỏi model.
- [ ] AI prompt traces, notebooks và vendor copies có retention riêng.
- [ ] Mọi new purpose/recipient có review trước materialization/export.

### 49.4. Privacy, security và lifecycle

- [ ] Field và row minimization thực thi trước các bản sao mới.
- [ ] Classification/C/I/A/obligations được tính theo nguồn và transformation.
- [ ] Declassification có approval/evidence/risk review, không tự động.
- [ ] Cross-tenant joins và graph API enforcement được test.
- [ ] Retention rule/trigger theo asset/representation, không tự đoán từ nhãn.
- [ ] Legal hold scoped, có authority/review/release.
- [ ] Source deletion kích hoạt downstream impact/membership resolution.
- [ ] Disposal theo per-copy actual outcomes, không chỉ graph status.
- [ ] Backup/immutable versions có policy và restore gates.
- [ ] Restore/replay/retraining/reindex không hồi sinh deleted records.
- [ ] External recipient confirmation tách reported và verified.
- [ ] Metadata logs, SQL templates và evidence không chứa raw secrets.

### 49.5. Kiểm thử và vận hành

- [ ] Unit/integration/E2E tests có synthetic source và target data.
- [ ] Test missing runtime events, partial manifests và orphan discovery.
- [ ] Test schema changes, field label upgrades và impact traversal.
- [ ] Test join isolation, point-in-time correctness và data-quality drift.
- [ ] Test row membership không xóa nhầm filtered datasets.
- [ ] Test graph query permissions/compartments và privacy side-channels.
- [ ] Test active hold vs deletion, release và expired schedules.
- [ ] Test RAG index cleanup, feature recompute và model impact review.
- [ ] Test backup restore với current deletion/ACL registry.
- [ ] Monitor coverage, freshness, unknown, policy drift và fix latency.
- [ ] Có runbooks cho schema, label, recipient, incident và deletion.
- [ ] Báo cáo nêu chính xác phạm vi có bằng chứng và giới hạn.
- [ ] Không coi STEP 4 viết bài là thay cho QA chuyên môn hoặc rollout production.

---

**Điểm cần ghi nhớ:** **Data lineage cho dataset** là bản đồ có phiên bản về **nguồn, phép biến đổi, nơi lưu/bản sao, mục đích, người nhận và bằng chứng** của từng dataset qua analytics và AI. Lineage giúp phân tích tác động khi schema/label thay đổi, tái lập training, bảo vệ RAG/feature store và truy tìm các bản có thể liên quan khi retention hoặc deletion được kích hoạt. Nhưng **một cạnh trong graph không tự chứng minh record hiện diện, được phép sử dụng hay đã bị xóa**; cần kết hợp policy enforcement, field/record scoping, runtime manifests, storage discovery, verification, legal hold và restore gates. Thiết kế tốt **giữ metadata tối thiểu, thể hiện Unknown/Partial trung thực, không tự hạ nhãn sau transform và không tuyên bố xóa khỏi model chỉ vì đã xóa input file**.



