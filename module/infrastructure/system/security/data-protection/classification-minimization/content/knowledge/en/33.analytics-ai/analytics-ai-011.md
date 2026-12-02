# Xóa dataset không cần — Dọn dữ liệu phân tích và AI theo mục đích, phụ thuộc và vòng đời

## 1. Dataset không cần là gì và vì sao phải xóa?

**Dataset không cần** là một tập dữ liệu không còn lý do được phê duyệt để tiếp tục **thu thập, xử lý hoặc lưu giữ** trong phạm vi đang xét. Trong analytics và AI, dataset có thể là bảng raw trong warehouse, data mart, CSV export, notebook snapshot, tập dữ liệu huấn luyện, feature snapshot, tài liệu RAG, vector index hoặc một bản sao của chúng. “Không cần” là một **quyết định về mục đích và vòng đời**, không chỉ là kết quả nhìn thấy một bảng không có truy vấn trong vài ngày.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, việc xóa dataset không cần gắn với: **kiểm kê, phân loại, gắn nhãn, xác định mục đích, hạn chế thu thập, masking, retention, hard delete, bảo vệ log, backup, dữ liệu thử nghiệm và bản sao phái sinh**. Mục tiêu là giảm rủi ro từ những dữ liệu đang tồn tại mà không còn phục vụ nhiệm vụ hợp lệ, đồng thời không phá những dữ liệu thực sự phải giữ.

Một tình huống phổ biến:

~~~text
Orders DB (nguồn giao dịch)
   -> CDC / object staging
   -> warehouse.raw_orders_copy
   -> analytics.orders_enriched
   -> BI materialized extract
   -> data-science notebook CSV
   -> model-training snapshot
   -> object storage backup
~~~

Một dashboard đã ngừng hoạt động không có nghĩa chỉ cần `DROP TABLE analytics.orders_enriched`. Có thể còn cron tái tạo bảng, notebook exports, training snapshots, object versions và các bên nhận khác. Ngược lại, bảng không có lượt truy vấn gần đây có thể vẫn là nguồn phục hồi/báo cáo định kỳ hợp lệ.

**Nguyên tắc cốt lõi:** xác định **mục đích hiện hành → tập dữ liệu cần giữ → phụ thuộc → phần đủ điều kiện xóa → thao tác có kiểm soát → bằng chứng theo từng nơi**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dataset không còn mục đích với dataset ít dùng, tạm ngừng dùng hoặc phải lưu giữ.
2. Xác định **owner, purpose, data classification, recipient, lineage, retention và legal hold** của một dataset.
3. Phát hiện các bản sao không cần trong data lake, warehouse, BI, notebooks, feature store, RAG và model training.
4. Thiết kế quyết định **delete / retain with reason / restrict / archive / rebuild / review** theo phạm vi.
5. Xây deletion manifest và DAG phụ thuộc trước khi thực hiện lệnh không thể đảo ngược.
6. Triển khai xóa có guard cho bảng, partitions, object versions và các datasets phái sinh.
7. Ngăn jobs, CDC, restore và cache tái tạo tập dữ liệu đã xóa.
8. Phân biệt xóa dataset nguồn với xóa tác động của dữ liệu khỏi mô hình AI đã huấn luyện.
9. Viết policy YAML, SQL, giả mã điều phối và bộ test bảo đảm xóa đúng.
10. Báo cáo kết quả trung thực, không tạo thêm bản sao nhạy cảm khi audit.

### 1.2. Phạm vi bài học

Bài này tập trung **quản trị và xóa các datasets phục vụ analytics/AI**. Lệnh hard delete là một phần kỹ thuật, nhưng quyết định khó hơn thường là: dataset có thực sự không còn cần, gồm những bản copy nào, liên quan những mục đích nào, có thể xóa mà không gây thiệt hại nào và kết luận đã xóa được chứng minh đến đâu.

## 2. Phân biệt những loại dataset trong analytics và AI

Một hệ thống phân tích hiện đại có nhiều representation của cùng thông tin; không nên áp một thao tác xóa chung cho tất cả.

| Loại | Ví dụ | Đặc điểm và vấn đề cần kiểm tra |
|---|---|---|
| **Raw ingestion** | `lake.raw.checkout_events` | Chứa nhiều field gốc/identifiers, cần TTL và purpose |
| **Staging/temporary** | `staging.shipments_ingest_2026_11` | Sinh trong job, thường cần cleanup nhanh |
| **Normalized/curated** | `warehouse.silver_orders` | Có thể là dependency cho nhiều use cases |
| **Data mart** | `analytics.delivery_sla_weekly` | Kết quả theo purpose cụ thể, thường aggregate |
| **Materialized view** | `reporting.mv_finance_monthly` | Có storage/caches riêng tùy nền tảng |
| **BI extract** | File/cache được công cụ BI tạo | Có thể nằm ngoài warehouse chính |
| **Notebook output** | CSV/Parquet trong folder cá nhân | Owner, quyền, retention không rõ |
| **Feature dataset** | `feature_store.customer_behaviors_v2` | Linkable IDs, phục vụ inference/training |
| **Training snapshot** | `trainset_recommendations_2026_08` | Có thể xuất hiện trong registry/artifacts |
| **Validation/test set** | `eval_support_tickets_v3` | Dễ chứa raw chat/annotations |
| **RAG document corpus** | Chunks/text/metadata/index | Xóa document chưa chắc xóa vectors/caches |
| **Embeddings** | Vector kèm `document_ref` | Có thể liên kết ngược và có copies |
| **Model artifact** | Checkpoint/adapter/weights | Không phải dataset thô, cần lifecycle riêng |
| **Export/share artifact** | CSV/XLSX gửi vendor | Bản sao được chuyển tới recipient khác |
| **CDC/message history** | Event stream/replay/DLQ | Có thể đưa dataset cũ trở lại |
| **Backup/archive** | Snapshot warehouse/object versions | Phục vụ mục đích, retention và restore khác |

### 2.1. “Dataset” là đơn vị quản trị, không nhất thiết là một bảng

Một model-training dataset có thể gồm nhiều Parquet shards, metadata JSON, tokenized examples, split labels và index manifest. Xóa một file `dataset.csv` không đồng nghĩa mọi shard/labels/copies đã biến mất. Phải xác định **dataset ID, versions, partition, physical locations và phụ thuộc**.

### 2.2. Dataset có thể chứa dữ liệu nhiều chủ thể, nhiều tenant

Nếu một dataset chung chứa nhiều tenants, không được xóa toàn bảng vì một tenant hoặc một chủ thể không còn mục đích. Cần xóa ở **granularity phù hợp** (row/partition/object/tenant/dataset version) và bảo vệ dữ liệu của các chủ thể khác.

### 2.3. Derived không mặc định ít nhạy cảm hơn source

Một bảng aggregate theo nhóm lớn có thể ít nhạy cảm hơn raw source, nhưng một feature score ở cấp user hoặc nhóm có một cá nhân có thể vẫn nhạy cảm. Bỏ email không tự biến dataset thành anonymous. Khi xác định có thể xóa hoặc giữ, đánh giá **khả năng liên kết, nguy cơ suy luận, quyền của bên nhận và purpose**.

## 3. Khi nào dữ liệu trở thành “không cần”?

Một dữ liệu có thể được xác định đủ điều kiện xóa khi **không còn mục đích xử lý/retention được phê duyệt**, hoặc khi một bản sao vượt phạm vi cần thiết và không còn nghĩa vụ giữ. Những tín hiệu thường gặp:

- Một dự án, dashboard, experiment hoặc pipeline đã kết thúc và owner xác nhận không dùng lại theo mục đích hiện hành.
- Raw staging đã chuyển thành output đúng contract; raw payload không cần giữ để phục hồi job.
- Dataset chứa các fields vượt ma trận necessity, như contact info trong báo cáo tổng doanh thu.
- Tập duplicate snapshot không bổ sung khả năng phục hồi hay lineage cần thiết.
- Export tạo cho cuộc họp một lần đã hết thời hạn retention đã duyệt.
- Feature/training dataset thuộc model đã retired và không còn nghĩa vụ audit/reproducibility.
- SDK/event producer đã ngừng purpose nhưng warehouse còn landing data.
- Dữ liệu test được sao từ production khi việc dùng dữ liệu thật không còn mục đích.
- Các chunks/embeddings thuộc corpus RAG đã bị rút quyền hoặc ngừng sử dụng.
- Dataset hết retention và không còn hold/exception hợp lệ.

**Không suy “không cần” chỉ từ:** 0 lượt truy vấn trong 30 ngày, tên có chữ `old`, dung lượng lớn, owner chuyển nhóm, chi phí lưu trữ cao, một dashboard không dùng, hoặc việc dữ liệu đã được mã hóa.

### 3.1. Bốn câu hỏi cần trả lời

1. **Purpose còn hiệu lực?** Có mục đích cụ thể, owner, quyền, metric/workflow đang cần?
2. **Nhu cầu thực sự?** Có thể tái tạo dataset khi cần từ nguồn được bảo vệ không? Output aggregate có đủ không?
3. **Nghĩa vụ giữ?** Retention, legal hold, chứng cứ, đánh giá mô hình, nghĩa vụ vận hành hoặc backup còn áp dụng không?
4. **Hệ quả xóa?** Có job, product feature, report, model, API hoặc recipient đang phụ thuộc không?

### 3.2. Ít được truy cập không bằng không còn cần

Bảng đối soát cuối năm có thể chỉ truy vấn mỗi năm. Một model dataset có thể cần tái hiện kết quả trong một khoảng retention được duyệt. Query usage chỉ là **một tín hiệu**, nên kết hợp lineage, owner confirmation, scheduled jobs, approval, regulatory/contract requirements và business calendar.

### 3.3. “Cần để đề phòng” phải được cụ thể hóa

Một lý do `maybe useful for AI later` không phải purpose có phạm vi xác định. Nếu dữ liệu thực sự cần cho một mục đích thứ cấp, phải có review/authorization riêng; không kéo dài raw retention vô hạn vì khả năng nghiên cứu trong tương lai không được xác định.

## 4. Purpose và retention quyết định eligibility, không phải nhãn dữ liệu đơn lẻ

| Thuộc tính | Câu hỏi | Ý nghĩa khi xóa |
|---|---|---|
| **Purpose** | Tập này hỗ trợ quyết định hoặc hệ thống nào? | Khi purpose retired, phải review disposition |
| **Classification** | Dữ liệu cần mức bảo vệ nào? | Chi phối bảo vệ cả khi chờ xóa |
| **Data owner** | Ai có trách nhiệm xác nhận sự cần thiết? | Không để tự động đoán theo tên bảng |
| **Retention** | Còn thời hạn/căn cứ lưu nào? | Xóa đúng mốc, không sớm/giữ quá lâu |
| **Legal hold** | Phần nào đang phải giữ? | Không phá evidence được bảo vệ |
| **Access/recipient** | Ai đang đọc hoặc đã nhận bản copy? | Cần thu hồi quyền, đối soát copies |
| **Lineage** | Tập này nhận nguồn và sinh output nào? | Xác định dependencies và deletion propagation |
| **Recoverability** | Có cần cho DR hoặc tái hiện hợp lệ? | Không xóa backup chain đang cần |
| **Data subject rights** | Có yêu cầu xóa/hạn chế theo scope? | Targeted deletion và restore gate |
| **Cost** | Dữ liệu chiếm dung lượng/chi phí gì? | Ưu tiên xử lý, không tự thay authorization |

### 4.1. Giữ có lý do không có nghĩa giữ mọi field

Một model evaluation có thể cần giữ chỉ số hiệu năng, version, mã dataset và cấu hình chạy; không nhất thiết giữ mãi raw customer messages. Một báo cáo tài chính có thể cần giữ chứng từ theo nghĩa vụ, trong khi bản copy email/phone trong data mart không còn cần. Cần xác định **retention unit** nhỏ hơn khi khả thi và đúng nghiệp vụ.

### 4.2. Hold phải có thẩm quyền, scope và điều kiện review

Một hold ở bảng giao dịch không tự bảo vệ vô hạn mọi notebook, feature store hoặc raw event không liên quan. Nếu có hold cho một số records, không được xóa phần đó trái policy, nhưng cũng không vì vậy cho phép kéo dài dữ liệu ngoài phạm vi hold.

### 4.3. Purposes có thể chồng lên nhau

Dataset `warehouse.orders_curated` có thể phục vụ cả finance reconciliation và operational analytics. Purpose A retired không cho phép xóa nguyên bảng nếu purpose B còn hiệu lực. Phải xem **active purpose references**, theo field/row/time/recipient và các versions, trước khi quyết định drop hay tách dataset.

## 5. Data inventory và dataset registry hỗ trợ xóa

Để quyết định có thể xóa, cần biết **tập dữ liệu thực sự tồn tại ở đâu**, ai có quyền, mục đích nào dùng và khi nào phải review.

### 5.1. Metadata tối thiểu

~~~yaml
analytics_dataset:
  dataset_ref: analytics-dataset-opaque-42
  logical_name: delivery_sla_weekly
  version: 3
  environment: production
  owner_ref: logistics-data-owner
  platform_ref: warehouse-primary
  physical_location_ref: catalog/warehouse/delivery-sla-v3
  data_classification: internal_reviewed

  purposes:
    - id: delivery_sla_weekly
      version: 2
      status: active

  source_lineage_refs:
    - commerce.shipments
  downstream_refs:
    - logistics-bi-dashboard
    - approved-weekly-report-export

  grain: tenant_week_service_region
  contains_linkable_subject_data: review_required
  data_contract_ref: contracts/delivery-sla-v3
  schema_version_ref: schema/delivery-sla-v3
  copy_inventory_ref: copy-register/delivery-sla-v3

  retention:
    policy_ref: policies/logistics-analytics
    hold_registry_ref: records/active-holds
    last_review_at: 2026-11-30T08:00:00Z

  lifecycle:
    status: active
    last_successful_job_ref: job-opaque-12
    next_review_trigger: purpose_retired_or_contract_changed
~~~

Đây là schema quản trị **minh họa**, không phải cấu hình của một data catalog cụ thể. References phải đủ để resolve assets/copies đúng, nhưng registry không cần lưu raw rows/PII để biết dataset tồn tại.

### 5.2. Phân biệt các metadata khác nhau

- **Last query:** lần truy vấn cuối được telemetry quan sát.
- **Last job update:** lần pipeline ghi dữ liệu, không chứng minh downstream cần dùng.
- **Last owner review:** xác nhận tính cần thiết, có scope/time.
- **Active purpose:** mục đích còn hiệu lực theo registry.
- **Approved retention date:** thời hạn disposition theo policy, có exceptions.
- **Known copies:** đích đã đăng ký, không bảo đảm inventory hoàn hảo.
- **Verified dependencies:** dependency được owner/test xác nhận, không chỉ suy từ tên file.

### 5.3. Rà metadata có thể làm lộ thông tin

Object keys, table names, query text, SQL literals, feature IDs và filenames đôi khi chứa email, tenant/customer IDs. Công cụ inventory và deletion audit phải hạn quyền, tránh xuất raw paths hoặc record previews ra ticket/CSV một cách bừa bãi.

## 6. Data lineage và dependency graph trước xóa

Một dataset có thể có những consumers không hiện ra từ một dashboard duy nhất:

~~~mermaid
flowchart TD
  A["Operational orders / shipments"] --> B["CDC and raw landing"]
  B --> C["Curated warehouse"]
  C --> D["Delivery SLA data mart"]
  C --> E["Finance reconciliation"]
  C --> F["Recommendation feature snapshot"]
  D --> G["BI dashboard / scheduled reports"]
  D --> H["Notebook extract"]
  F --> I["Model training set / registry"]
  F --> J["Online feature serving"]
  B --> K["Raw archive / snapshots"]
  D --> L["Backup / object versions"]
  C --> M["External vendor export"]
~~~

### 6.1. Cần hai hướng lineage

- **Upstream:** tập dữ liệu lấy từ đâu, có thể rebuild không, nếu xóa có cần giữ manifest/mapping?
- **Downstream:** job, view, cache, export, notebook, model, vendor và backup nào phụ thuộc vào nó?

Một graph chỉ chứa SQL tables nhưng không có BI extracts, filesystem notebooks hoặc external vendors dễ tạo **false sense of completion**.

### 6.2. Phụ thuộc kỹ thuật và phụ thuộc nghiệp vụ khác nhau

Một SQL view có thể tham chiếu bảng trong source code nhưng đã ngừng dùng. Một bản báo cáo định kỳ có thể đọc CSV được export thủ công mà không có query dependency. Cần kết hợp **query/job telemetry, scheduler inventory, source control/dependency metadata, owner confirmation và runtime tests**.

### 6.3. Phân biệt hard dependency và optional consumer

Một dataset được dùng bởi API real-time hoặc reconciliation bắt buộc không thể xóa tùy ý. Một dashboard thử nghiệm đã retired có thể được gỡ trước. Việc phân loại consumer cần có owner và tiêu chí tác động, không chỉ một heuristic “last accessed”.

## 7. Quyết định disposition: delete, retain, restrict hay rebuild?

| Tình huống | Quyết định nên cân nhắc | Vì sao |
|---|---|---|
| Raw staging đã hoàn thành job, không còn recovery need | **Delete** theo TTL | Giảm bản copy thô |
| Duplicate export file không còn recipient/purpose | **Delete** sau review | Không có giá trị riêng |
| Aggregate đang dùng cho SLA | **Retain within policy** | Purpose còn hiệu lực |
| Dataset chưa rõ owner hoặc lineage | **Restrict + investigate** | Không đủ căn cứ xóa an toàn |
| Dataset chứa records đang hold | **Retain held scope** | Tránh phá evidence |
| Materialized view rebuildable không dùng | **Retire/delete** sau dependency check | Có thể tiết kiệm storage |
| Notebook chứa production PII không được phê duyệt | **Contain + remediate** | Có thể là incident, không chỉ cleanup |
| Training snapshot cần reproduce đã duyệt | **Retain minimized/isolated** tới hạn | Reproducibility/assurance |
| Training snapshot hết purpose và retention | **Delete** theo lineage | Không còn căn cứ giữ |
| Backup còn trong DR window | **Controlled backup retention + restore gate** | Không có nghĩa source tiếp tục được dùng |
| Provider copy chưa xác nhận xử lý | **Pending recipient verification** | Không báo hoàn tất giả |
| Dataset bị label tăng do phát hiện PII | **Restrict + review** ngay | Có thể cần xử lý trước xóa |

### 7.1. Archive không là xóa

Chuyển CSV từ warehouse sang bucket archive vẫn là bản sao tồn tại, cần purpose/retention, access, encryption và xử lý bản sao. Đừng coi `archive_to_cold_storage` là hoàn tất deletion để giảm báo cáo chi phí.

### 7.2. Anonymization cũng cần chứng minh

Một dataset chỉ xóa email nhưng giữ stable user IDs, sparse timestamps, device identifiers hoặc rare behavior có thể còn liên kết chủ thể. Nếu muốn giữ aggregate/de-identified output khi raw data hết purpose, phải có review về khả năng tái nhận diện, nguồn kết hợp và các mức độ bảo vệ khác.

### 7.3. Xóa sớm cũng có thể gây hại

Một dataset dùng để giải quyết tranh chấp/chứng từ, kiểm tra sai lệch kết quả mô hình hoặc phục hồi hệ thống có thể phải được giữ có kiểm soát. “Giảm dữ liệu” là **giữ đúng thứ cần thiết trong thời hạn đúng**, không phải xóa mọi dữ liệu càng nhanh càng tốt bất kể nghĩa vụ.

## 8. Quá trình xác định dataset candidates

Nên tách **candidate discovery** với **approval to delete**. Mỗi candidate cần chứng cứ chứ không chỉ một truy vấn tìm bảng cũ.

### 8.1. Nguồn tín hiệu

- Purpose registry: mục đích retired/suspended hoặc contract hết hiệu lực.
- Scheduled jobs: job không còn owner, bị disable hoặc không còn downstream.
- BI usage: dashboard hoặc underlying extract đã sunset.
- Query logs: số lượt đọc, provenance người đọc, khoảng thời gian quan sát.
- Data catalog: orphan datasets, missing owner, expiring retention.
- Object storage: staging prefixes, duplicate snapshots, old versions.
- Feature registry/model registry: feature groups và training runs không còn phục vụ model active.
- RAG catalog: corpus bị thu hồi, document versions và chunks không còn hợp lệ.
- Export register: files hết hạn, link đã revoke nhưng objects còn.
- Cost/size reports: ưu tiên candidate chiếm storage/compute cao.

### 8.2. Candidate score không phải deletion decision

~~~text
candidate_signal = {
  "purpose_retired": true,
  "owner_review": "pending",
  "downstream_consumers": "unknown",
  "known_hold": "not_checked",
  "retention_deadline": "candidate",
  "backup_dependencies": "unknown"
}
decision = "REVIEW_REQUIRED"   # không phải DELETE
~~~

Khi thông tin không đủ, **đừng tự động xóa**. Có thể khóa quyền ngoài mục đích, ngừng thu thập mới hoặc yêu cầu review tùy rủi ro, nhưng không được biến unknown thành eligible.

### 8.3. Tập kết quả cần có nguồn và hạn kiểm tra

Telemetry có thể chỉ giữ 30 ngày; không có access trong 30 ngày không chứng minh không có báo cáo quý/năm. Một owner confirmation cũng có thể lỗi thời sau khi job mới được tạo. Nên có preflight gần thời điểm xóa, policy/ownership version và thời hạn chấp thuận phù hợp.

## 9. Deletion eligibility theo scope, retention và hold

Quyết định xóa dataset là một **sự kiện quản trị có thể làm mất dữ liệu không thể khôi phục**. Cần kiểm tra theo đúng đối tượng và granularity.

### 9.1. Những điều kiện tối thiểu

1. Dataset identity, tenant/environment và các physical copies đã được resolve.
2. Purpose(s) hiện hành và legal/contract/records retention đã được đánh giá.
3. Owner của dữ liệu và của những downstream dependencies đã được thông báo/review khi cần.
4. Có hold registry và ngoại lệ đủ scope, không chỉ một cờ chung.
5. Có approved disposition action: xóa toàn dataset, một version, partition, field hay row cohort.
6. Dữ liệu cần cho DR, financial evidence, model evaluation hoặc incident response đã được xử lý theo policy.
7. Vị trí và thứ tự các thao tác không làm mất mapping cần dọn các bản copy còn lại.
8. Hành động có audit/evidence tối thiểu và khả năng đối soát.

### 9.2. Bảng quyết định minh họa

| Active purpose | Retention/hold | Downstream | Quyết định |
|---|---|---|---|
| Không | Hết hạn, không hold | Không | Eligible after review |
| Không | Hold có hiệu lực | Không | Retain held scope |
| Không | Hết hạn | Có job active | Stop/migrate job, recheck |
| Có | Hết hạn raw stage nhưng aggregate cần | Có | Xóa raw stage, giữ aggregate hợp lệ |
| Có | Retention chưa hết | Có | Retain within authorized scope |
| Unknown | Unknown | Unknown | Quarantine/review, không xóa bừa |
| Không | No hold | Backup trong DR window | Xóa active/copies eligible; backup restore gate |
| Có ở tenant B, không ở A | Scope khác nhau | Mixed | Targeted tenant A deletion, không drop B |

### 9.3. Legal hold không được suy từ tên dataset

Bản chứa dữ liệu vụ việc có thể chịu hold riêng; hold không phải một thuộc tính tự động của mọi table thuộc cùng source. Cần `hold_ref`, phạm vi, approver, review/release trigger và access restriction; không giữ toàn data lake vô hạn vì một record được giữ hợp lệ.

## 10. Kế hoạch xóa dataset phải có manifest và trạng thái

Không nên chạy ngay `DROP TABLE` từ một báo cáo “tables not used”. Một deletion case nên có **manifest được duyệt, phạm vi cụ thể, thứ tự xử lý, owners và sự kiện kiểm chứng từng target**.

### 10.1. Manifest YAML minh họa

~~~yaml
dataset_disposition_case:
  case_ref: DEL-DATASET-OPAQUE-0042
  request_reason: purpose_retired_and_retention_due
  requested_at: 2026-11-30T08:00:00Z
  requester_ref: approved-data-owner
  approving_authority_ref: data-governance-review
  policy_version: analytics-dataset-deletion-v3
  environment: production

  target:
    dataset_ref: warehouse-raw-shipment-copy-v2
    physical_asset_ref: catalog/warehouse/staging/shipments-v2
    approved_action: delete_entire_dataset_version
    tenant_scope: approved_tenant_refs_only
    expected_dataset_version: 2
    schema_fingerprint_ref: schema-fingerprint-opaque
    data_classification: restricted

  eligibility:
    active_purpose_refs: []
    retention_check_ref: retention-decision-opaque-42
    hold_check_ref: hold-review-opaque-42
    downstream_impact_review_ref: impact-opaque-42
    recovery_dependency_review_ref: recovery-review-opaque-42
    result: eligible_for_declared_scope

  targets:
    - ref: warehouse-raw-copy
      action: drop_approved_table_after_dependency_gate
      state: pending
    - ref: object-staging-files
      action: delete_eligible_versions
      state: pending
    - ref: bi-extracts
      action: revoke_and_delete_eligible_artifacts
      state: pending
    - ref: notebook-exports
      action: inventory_and_remove_in_scope
      state: owner_review_pending
    - ref: backup-snapshots
      action: controlled_retention_and_restore_gate
      state: retention_governed
    - ref: upstream-cron-job
      action: disable_recreation
      state: pending

  execution:
    dry_run_summary_ref: protected-review-summary-42
    reauthorize_before_irreversible_actions: true
    stable_operation_ref: delete-dataset-case-42
    concurrency_lock_ref: dataset-lifecycle-lock
    failure_policy: partial_with_reconciliation

  audit:
    raw_dataset_snapshot_in_event_log: false
    event_outcomes_per_target: required
    copy_disposition_evidence: required
~~~

Các references, trạng thái và tên action ở đây là **mô hình minh họa**, không phải DSL của một sản phẩm cụ thể. Không đưa nội dung từng row vào manifest chỉ để chứng minh đã xóa; file metadata cũng phải có quyền/retention.

### 10.2. Nên xác định dry-run kết quả gì?

Một bản dry run an toàn có thể trình bày tên asset đã được kiểm duyệt, kiểu dữ liệu, số partitions, dung lượng ước tính, số consumers và bản copies đã đăng ký. Không xuất danh sách email, phone, nội dung ticket hoặc SQL literals vào phiếu duyệt. **Dry-run count khớp không chứng minh đúng quyền**; vẫn cần owner/tenant/policy checks.

### 10.3. Lưu bản kế hoạch không có nghĩa được quyền xóa

Manifest phải trỏ tới approval/case có thẩm quyền. Nếu metadata thay đổi trước execution, cần kiểm tra lại. Không dùng một YAML có `approved_action=delete` do notebook tự sinh làm đủ điều kiện drop bảng.

## 11. Lifecycle và state machine của một dataset

~~~mermaid
flowchart TD
  A["Dataset ACTIVE"] --> B["Purpose/retention review"]
  B --> C{"Still required?"}
  C -->|"Yes"| D["Retain + minimize + next review"]
  C -->|"Unknown"| E["Restrict/verify ownership and lineage"]
  C -->|"No"| F["Candidate for disposition"]
  F --> G["Check holds, dependencies,<br/>tenants, copies, recoverability"]
  G --> H{"Eligible scope approved?"}
  H -->|"No"| D
  H -->|"Review"| E
  H -->|"Yes"| I["Stop writers/recreation<br/>freeze version and manifest"]
  I --> J["Execute scoped deletion<br/>across storage targets"]
  J --> K["Verify each target"]
  K --> L{"All required targets resolved?"}
  L -->|"No"| M["PARTIAL / RETRY / EXCEPTION"]
  L -->|"Yes"| N["VERIFIED for declared scope"]
  M --> K
~~~

### 11.1. Gợi ý các trạng thái

~~~text
ACTIVE
CANDIDATE_UNUSED
PURPOSE_REVIEW_REQUIRED
RETENTION_HOLD_REVIEW
ELIGIBLE_FOR_DISPOSITION
WRITERS_STOPPED
ACTIVE_STORAGE_DELETED
DOWNSTREAM_DISPOSITION_PENDING
PARTIALLY_VERIFIED
BACKUP_RESTORE_GUARDED
RETAINED_WITH_REASON
DISPOSITION_VERIFIED_FOR_SCOPE
FAILED_NEEDS_RECONCILIATION
~~~

Một case có thể kết thúc theo hai hướng khác nhau: **xóa có xác minh trong scope**, hoặc **giữ một phần với lý do hợp lệ**. Không gọi `RETAINED_WITH_REASON` là `DELETED`.

### 11.2. Chặn việc tạo mới phải đi trước cleanup

Nếu ingestion job vẫn chạy, bảng vừa drop có thể được tạo lại trong lần ETL kế tiếp. Phải xử lý **producer, scheduled tasks, CDC sinks, dashboards, feature jobs, notebook refreshes, API integrations và restore jobs** thích hợp trước hoặc cùng với việc xóa.

### 11.3. Kiểm soát concurrent writers và readers

Nếu dataset được cập nhật hoặc có consumer đang đọc dài, cần giải pháp transition: thông báo owners, đổi mapping, dừng job hoặc dùng lifecycle lock thích hợp. Không giả định một lệnh drop tự giải quyết mọi transaction đã mở, cache và external reads.

## 12. Xóa có kiểm soát trên SQL warehouse và relational DB

### 12.1. Đừng dùng `DROP TABLE` như một bộ lọc dữ liệu

- `DELETE FROM table WHERE ...` xóa một phạm vi rows theo SQL semantics của hệ.
- `TRUNCATE TABLE` thường xóa toàn bộ rows của bảng, không chấp nhận `WHERE`.
- `DROP TABLE` loại object schema/table khỏi catalog logic, có thể làm hỏng views/jobs.
- `DROP PARTITION` hoặc thao tác partition delete phụ thuộc backend, có thể xóa nhiều records cùng lúc.
- Managed warehouse có thể còn **time travel/history/fail-safe/clones/snapshots** theo cấu hình; drop không chứng minh immediate physical erasure.

DDL transaction support, partition semantics, time travel và version retention khác nhau giữa PostgreSQL, BigQuery, Snowflake, Redshift, Spark/Delta/Iceberg và các nền tảng khác. Phải xem chính xác công nghệ đang dùng trước vận hành.

### 12.2. Dùng query kiểm tra scope trước

Ví dụ một bảng staging PostgreSQL giả định chỉ xóa rows **thuộc tenant/period đã được duyệt**, không xóa toàn dataset:

~~~sql
-- Chỉ là SQL minh họa, không thực thi trên production.
SELECT
    COUNT(*) AS rows_in_approved_scope,
    MIN(event_time) AS first_event,
    MAX(event_time) AS last_event
FROM analytics_staging.checkout_events
WHERE tenant_id = :trusted_tenant_id
  AND event_time >= :approved_start
  AND event_time < :approved_end;
~~~

Các tham số phải đến từ approved case/trusted authorization context. Đừng để client tự truyền `tenant_id`/khoảng ngày rồi hệ thống xóa mà không xác minh.

### 12.3. Xóa rows với explicit case guard

Giả định có bảng `approved_dataset_deletion_targets` được tạo từ quá trình review:

~~~sql
BEGIN;

DELETE FROM analytics_staging.checkout_events AS e
WHERE e.tenant_id = :trusted_tenant_id
  AND e.event_time >= :approved_start
  AND e.event_time < :approved_end
  AND EXISTS (
      SELECT 1
      FROM approved_dataset_deletion_targets AS d
      WHERE d.deletion_case_ref = :approved_case_ref
        AND d.tenant_id = e.tenant_id
        AND d.asset_ref = 'analytics_staging.checkout_events'
        AND d.status = 'ELIGIBLE'
  );

-- Ghi audit/outbox metadata-only trong cùng transaction nếu schema cho phép.
COMMIT;
~~~

**Giới hạn của ví dụ:** `approved_dataset_deletion_targets` minh họa nhưng một entry ở cấp asset/tenant chưa tự chứng minh **mọi row trong period** đủ điều kiện. Cần eligibility scope chi tiết và hold partition/row checks tương ứng. Với multi-subject records, scope càng cần xét quyền các bên liên quan.

### 12.4. Kiểm tra các đối tượng phụ thuộc

Trước khi drop một bảng/mart, xem:

- SQL views/materialized views và stored procedures.
- BI semantic models, datasets, dashboards và drill-through.
- Scheduled transformations, incremental pipelines và notebooks.
- ML feature definitions/training data references.
- Data quality checks và compliance reports.
- Backup/DR hoặc recovery dependencies.
- Shared tables phục vụ active purposes khác.

Không dùng `CASCADE` cho drop/drop schema một cách mù quáng. Nó có thể phá hàng loạt đối tượng không thuộc phạm vi; các câu lệnh admin nên có planned target list/approval và thích hợp với backend.

### 12.5. Xóa bảng/staging có owner hợp lệ

Một chiến lược minh họa:

~~~text
if dataset.version == reviewed_version
   and no_active_purpose_consumers
   and all_dependencies_migrated_or_retired
   and retention_and_hold_review_passed
   and deletion_scope_approved:
       stop_writers()
       execute_platform_specific_drop()
       verify_catalog_absence_and_related_storage_state()
else:
       block_and_request_review()
~~~

Không dùng SQL text ở trên để thay việc kiểm tra physical snapshots, table clones, caches hoặc replicas của nền tảng.

## 13. Xóa partitions: nhanh nhưng phải cùng điều kiện lưu giữ

Nhiều data lakes phân vùng theo `event_date` hoặc `tenant_id`. Xóa theo partition có thể giảm chi phí so với millions of row deletes, nhưng phải bảo đảm **tất cả dữ liệu trong partition cùng đủ điều kiện**.

### 13.1. Partition date và retention khác nhau

Một partition `2026-01-01` có thể chứa nhiều tenants hoặc records bị legal hold. Không được drop toàn partition chỉ vì một tenant hết retention, hoặc vì một use case retired trong khi purpose khác vẫn còn.

### 13.2. Câu hỏi trước khi xóa partition

1. Partition key có tương ứng với eligibility scope thật không?
2. Có late-arriving/backfilled records trong partition không?
3. Có delete/legal hold requests chỉ áp cho một phần rows không?
4. Có snapshots/clones/compaction files/metadata cần lifecycle riêng không?
5. Có checkpoint/transaction log ngăn reader thấy inconsistency không?
6. Có consumers đang dùng partition hoặc time-travel query không?
7. Có versioned data files chưa được physically reclaimed không?

### 13.3. Partition lifecycle và table formats

Các table formats hỗ trợ snapshot/time travel có thể tiếp tục tham chiếu data files sau một câu `DELETE` hoặc `DROP PARTITION` cho đến khi expire snapshots/garbage collection theo điều kiện được phê duyệt. Không chạy vacuum/expire snapshots bừa bãi: có thể phá khả năng rollback hoặc dữ liệu đang hold. Phải đối soát **active view, snapshot history, object versions và backup retention** riêng.

## 14. Object storage và file datasets: current vs noncurrent versions

CSV, JSON, Parquet và binary artifacts trong object store thường có versioning, replication hoặc object lock.

### 14.1. Các trường hợp xóa chưa đủ

- Xóa một object key nhưng **noncurrent versions** vẫn còn.
- Xóa manifest nhưng shards/chunks vẫn còn và có thể được truy cập.
- Xóa file primary nhưng cross-region replica chưa được xử lý.
- Gỡ signed URL nhưng ciphertext/plaintext object vẫn còn trong bucket.
- Xóa thư mục ảo (prefix) trong UI nhưng file thật có version/snapshot retention.
- Xóa Parquet output nhưng BI/notebook local downloads vẫn tồn tại.
- Object storage đã cleanup nhưng search/catalog chứa metadata nhạy cảm.

### 14.2. Workflow có version awareness

~~~text
resolve approved dataset and copy manifest
  -> freeze writes and evaluate hold/retention per object
  -> enumerate current + noncurrent versions if supported
  -> determine eligible object/versions
  -> invoke scoped deletion using least-privilege identity
  -> verify logical listing and version states
  -> verify replication/lifecycle status
  -> record residual copies and pending snapshots
~~~

Một response thành công của delete API không tự chứng minh tất cả bytes đã bị xóa khỏi thiết bị hoặc vendor backup. Nếu object bị **immutable hold**, không được bypass trái chính sách; giữ `RETAINED_WITH_REASON` và review trigger.

### 14.3. File naming và metadata

Đừng đặt object key là `customer_email@example.com/export-2026.csv`. Filenames, tags, storage inventory và catalog đều có thể tiết lộ danh tính. Deletion evidence nên dùng opaque refs, object version IDs hoặc protected metadata, không đưa signed URLs và raw key paths nhạy cảm vào tickets.

## 15. Dọn BI extracts, materialized views và exports

Một data mart bị xóa khỏi warehouse không tự xóa các bản sao mà người dùng hoặc BI tool đã tạo.

| Bản sao | Nơi thường tồn tại | Cần kiểm tra |
|---|---|---|
| Dashboard cached query | BI backend/cache | TTL, invalidation và data classification |
| Materialized model | BI engine/warehouse | Storage lifecycle và dependencies |
| Scheduled email report | Email/ticket/file delivery | Recipients và retention |
| Downloaded CSV/XLSX | Endpoint hoặc thiết bị người dùng | Quản trị copy trong phạm vi kiểm soát |
| Embedded analytics | App/client/CDN | Cache và link authorization |
| External dashboard | SaaS vendor | Contract/recipient confirmation |
| Presentation artifact | Slides/reporting workflow | Có raw tables hoặc snapshots không |

### 15.1. View permission khác export permission

Một analyst được xem aggregate report không tự được tải raw underlying records. Khi cleanup, quyền `download_underlying`, scheduled export và saved extracts phải được review, không chỉ xóa chart. Thông báo owners về reports dựa trên dataset cần ngừng.

### 15.2. Nếu output đã được gửi ra ngoài

Không thể cam kết xóa mọi bản đã đến thiết bị người nhận chỉ bằng thao tác trong warehouse. Cần recipient register và quy trình follow-up theo contract, phân biệt **request sent**, **acknowledged**, **verified within scope** và **not verifiable**. Đừng báo `removed_everywhere` nếu bản sao bên nhận còn pending.

## 16. Notebooks và local datasets: các bản sao khó tìm

Dữ liệu dễ bị sao vào notebooks và thư mục cá nhân để thử nghiệm, ví dụ:

~~~text
/notebooks/analysis.ipynb
/exports/customers_debug.csv
/model-experiments/train-partition.parquet
/local-cache/.checkpoint
/colab-run-results/
~~~

Các tên đường dẫn ở trên chỉ là ví dụ, **không phải tệp cần thao tác**. Trong hệ thống thật, bản sao còn có thể nằm ở notebook outputs, attached artifacts, Git LFS, shared drives, CI job artifacts hoặc email.

### 16.1. Không quét và xóa mọi thư mục cá nhân bừa bãi

Cần inventory, quyền, mục đích, ownership và scope được duyệt. Một notebook có thể chứa mã nguồn/tri thức có giá trị nhưng output cells đính kèm PII đã hết purpose; có thể cần **sanitize outputs và data files**, không nhất thiết xóa toàn bộ mã dự án.

### 16.2. Notebook output là dữ liệu, không chỉ biểu diễn tạm

Một `df.head()` có thể ghi các dòng có email vào saved notebook JSON. Notebook preview, plotted charts, model logs và cache cũng cần minimization. Không xem “đã xóa CSV” là đủ nếu notebook still embeds rows.

### 16.3. Dùng môi trường hạn quyền và datasets tổng hợp

Khi khả thi, thay exploratory copies bằng synthetic data, approved sample và views có TTL. Nếu một nghiên cứu cần dữ liệu thật, cấp scope/time và storage workspace rõ; khi kết thúc, có owner/cleanup/verification. Không chuyển production snapshot tới máy cá nhân chỉ để tiện phân tích.

## 17. Feature store: xóa features, profiles và materialized serving copies

Feature stores có thể có **offline features** cho training, **online features** cho inference, historical snapshots và hệ thống cache.

### 17.1. Một feature không còn dùng vẫn có thể sống ở nhiều nơi

~~~text
Source events
  -> offline feature table
  -> training dataset materialization
  -> model registry training lineage
  -> online feature store
  -> serving cache
  -> experiment/notebook snapshots
  -> backups
~~~

Một feature group bị unregistered không tự xóa physical data files, online keys, training copies hoặc snapshots. Cần docs/API semantics của nền tảng đang dùng.

### 17.2. Xác định “không cần” theo consumer và model

Nếu không model active nào sử dụng feature set và retention/evaluation requirements đã hết, nó có thể eligible. Nhưng một model đang phục vụ có thể vẫn dùng feature đó qua historical snapshot, offline backfills hoặc rollback; cần **model dependency review và cutover plan**.

### 17.3. Chủ thể yêu cầu xóa vs retire toàn feature group

- **Subject-level deletion:** xóa/restrict feature rows theo verified identity và current model policy.
- **Dataset retirement:** ngừng toàn feature pipeline/materializations sau owner/consumer review.
- **Schema/version cleanup:** xóa versions cũ không còn phụ thuộc và đủ điều kiện retention.
- **Key deletion:** phải biết encryption granularity; phá shared key có thể làm mất data khác.

### 17.4. Online cache và TTL

Feature đã xóa offline có thể tiếp tục phục vụ từ online store hoặc cache. Verify cả endpoint/keys trong scope, không chỉ offline table. Nếu ML service có khả năng recompute features từ CDC logs, cần deletion barrier để dữ liệu không bị tái nhập.

## 18. Training, evaluation datasets và model artifacts

Dataset được dùng để huấn luyện hoặc đánh giá AI có vòng đời khác query output thông thường.

### 18.1. Dữ liệu huấn luyện không tự hợp lệ vì là “analytics”

Một dataset thu cho `checkout_funnel_aggregate` không tự được copy sang fine-tuning hoặc model training. Mục đích mới cần review dữ liệu, quyền, provider, rủi ro profiling, retention, model provenance và nghĩa vụ liên quan.

### 18.2. Training dataset có nhiều thành phần

- Raw/processed examples và splits.
- Labels/annotations, kể cả free-text từ người gán nhãn.
- Tokenized/cached representations.
- Experiment tracking artifacts, data snapshots, checkpoint references.
- Evaluation/benchmark subsets.
- Model versions, fine-tuned adapters và serving artifacts.
- Logs, metrics, prompts/responses trong quá trình đánh giá.
- Third-party training service copies.

Xóa raw training dataset không tự xóa những bản phái sinh hoặc model artifacts.

### 18.3. Reproducibility và retention có phạm vi

Có thể có nhu cầu hợp lệ để tái hiện một kết quả model hoặc điều tra sự cố trong thời hạn được duyệt. Điều này không có nghĩa phải giữ vĩnh viễn toàn bộ raw customer messages. Cần xác định **reproducibility requirement**, artifacts thực sự cần, mức độ liên kết cá nhân và retention. Có thể giữ version/config/metrics mà giảm dữ liệu gốc khi policy cho phép.

### 18.4. Model “quên dữ liệu” không suy từ việc xóa một file

Một mô hình đã huấn luyện có thể chứa tác động của training data; xóa CSV không chứng minh model đã unlearn. Khi deletion/restriction liên quan training data, cần owner đánh giá **model provenance, retraining, machine unlearning nếu phù hợp, rollout/rollback và provider capabilities**, không hứa điều chưa được xác minh.

### 18.5. Evaluation datasets cũng là data copies

Tập kiểm thử gồm support tickets, reviewer notes và expected outputs có thể chứa PII của nhiều chủ thể. Đánh giá use case, minimization, synthetic alternatives, access, retention và deletion lineage; không coi evaluation data tự miễn trừ vì “dùng để đo chất lượng AI”.

## 19. RAG, vector database và dữ liệu phái sinh cần dọn

Một ứng dụng Retrieval-Augmented Generation (RAG) thường biến một tài liệu thành nhiều bản sao và representations, thay vì chỉ lưu một file gốc.

~~~mermaid
flowchart TD
  A["Approved source document"] --> B["Object / document store"]
  B --> C["OCR or text extraction"]
  C --> D["Chunking + overlap"]
  D --> E["Embedding generation"]
  E --> F["Vector index + metadata"]
  D --> G["Chunk text store"]
  F --> H["Retrieval / re-ranking"]
  G --> H
  H --> I["Prompt context / response"]
  I --> J["Application/provider logs and cache"]
  B --> K["Document versions / backups"]
  F --> K
~~~

### 19.1. Ngừng sử dụng document không đồng nghĩa xóa hết representations

Một lệnh `delete(document_id)` trong ứng dụng có thể chỉ gỡ một registry record, trong khi các chunk IDs, vector metadata, extracted text, search indexes và cached prompts vẫn còn. Phải biết **thư viện/index/backend cụ thể** đang xóa những thành phần nào, với consistency và snapshot semantics gì.

### 19.2. Manifest để truy nguyên từng document

~~~yaml
rag_corpus:
  corpus_ref: support-knowledge-opaque-12
  purpose_ref: approved_support_retrieval
  document_ref: doc-opaque-42
  source_version_ref: doc-version-3
  extracted_text_ref: text-artifact-42-v3
  chunk_set_ref: chunk-set-42-v3
  embedding_set_ref: embed-set-42-v3
  index_refs:
    - vector-index-support
    - search-index-support
  cache_refs:
    - retrieval-cache-scope-42
  retention_policy_ref: policies/support-doc-lifecycle
  permission_scope_ref: support-approved-viewers
~~~

Manifest chỉ nên dùng opaque refs, không lưu raw text vào log/registry nếu không cần. Khi document mất quyền hoặc mục đích index kết thúc, cần xác định các bản phái sinh/copies trong scope để cleanup/restrict.

### 19.3. ACL và privacy khi chờ xóa

Nếu việc xóa index không thực hiện ngay, phải chặn truy xuất qua retrieval permission gate và revoke quyền serving trước khi hoàn tất cleanup nếu policy yêu cầu. Không để chatbot trả chunks cũ trong thời gian chờ index được compact/garbage-collected.

### 19.4. Model weights khác vector index

Xóa vector/chunk có thể làm tài liệu không còn là nguồn retrieval trực tiếp, nhưng **không chứng minh** nội dung đã được loại khỏi một model từng dùng nó cho training/fine-tuning. Nếu nguồn từng đi training, cần quy trình model lineage và đánh giá riêng.

## 20. Dữ liệu được chia sẻ cho vendor và bên nhận ngoài

Khi một analytics dataset đã được xuất ra SaaS hoặc gửi cho nhóm đối tác, **xóa ở hệ thống nguồn chỉ xử lý một phần trách nhiệm**.

### 20.1. Recipient register

| Trường | Vì sao cần |
|---|---|
| Recipient/processor ref | Biết ai đã nhận |
| Contract/purpose ref | Kiểm tra điều kiện chia sẻ và xóa |
| Dataset version/fields | Xác định scope bản sao |
| Delivery/transfer timestamps | Xác định bản đã gửi |
| Storage region/service | Đánh giá vị trí và retention |
| Onward transfers/subprocessors | Có bản sao ở đâu nữa |
| Retention/deletion mechanism | API, contract, ticket hoặc TTL |
| Confirmation/evidence ref | Ghi trạng thái có căn cứ |
| Status + owner | Pending, acknowledged, verified, exception |

### 20.2. Thu hồi quyền khác xóa bản sao

Một token chia sẻ bị revoke không chứng minh vendor đã xóa dữ liệu nhập trước đó. Cần gọi đúng API/workflow của bên nhận, xem hợp đồng về retention, yêu cầu confirmation khi có thể và ghi **khả năng xác minh thực tế**.

### 20.3. Không xóa dữ liệu ngoài thẩm quyền

Bên nhận có thể có nghĩa vụ lưu riêng; data owner cần review trách nhiệm, hợp đồng và các ngoại lệ, không tự tuyên bố rằng chủ thể A có quyền xóa toàn bộ hồ sơ mà B giữ hợp lệ. Kết quả phải phân biệt **requested, pending, confirmed, not verifiable, retained-with-reason**.

### 20.4. Shadow exports

Các notebook CSV gửi qua email, local downloads và file đính kèm chat có thể không được catalog tự động phát hiện. Đó là lý do phải có export permissions, copy registry, DLP và quy trình vận hành, thay vì chỉ kỳ vọng deletion job của warehouse sẽ tìm mọi bản sao.

## 21. Backups, snapshots và restore gate

Dataset đã xóa khỏi active warehouse có thể còn trong snapshots, clones, immutable backups hoặc object versions. Việc xóa từng row khỏi bản backup lịch sử không phải luôn khả thi hoặc hợp lý với công nghệ và nghĩa vụ DR.

### 21.1. Phân biệt ba loại hoàn tất

| Trạng thái | Đã làm gì | Không tự chứng minh |
|---|---|---|
| `ACTIVE_DATASET_REMOVED` | Không còn phục vụ từ active store theo scope | Backup đã xóa |
| `COPY_LIFECYCLE_CONTROLLED` | Copies/versions có retention, ACL, restore controls | Physical copies đã mất ngay |
| `DISPOSITION_VERIFIED_FOR_SCOPE` | Tất cả target bắt buộc trong scope đã kiểm tra/ghi ngoại lệ | Mọi bản ngoài inventory đã mất |

### 21.2. Restore gate cho analytics/AI

~~~mermaid
flowchart TD
  A["Restore old analytics snapshot"] --> B["Restricted recovery workspace"]
  B --> C["Load current purpose status,<br/>retention and deletion ledger"]
  C --> D["Remove/restrict retired datasets<br/>and deleted subject records"]
  D --> E["Apply current labels, tenant ACLs,<br/>recipient and model-use restrictions"]
  E --> F["Rebuild/validate derived indexes<br/>and features when allowed"]
  F --> G{"Authorized to serve/export?"}
  G -->|"No"| H["Quarantine and review"]
  G -->|"Yes"| I["Controlled analytics cutover"]
~~~

Không restore snapshot cũ vào production rồi cho BI/service account query ngay trước khi áp deletion/restriction mới hơn snapshot.

### 21.3. Snapshot retirement và deletion ledger

Nếu backup giữ dữ liệu lâu hơn source vì DR, cần bảo vệ backup bằng IAM/encryption/retention, và deletion ledger/tombstones phải đủ cho các cửa sổ restore. Ledger cũng là dữ liệu có thể liên kết, nên có owner, scope, retention riêng.

### 21.4. Crypto-erasure không phải nút xóa mặc định

Xóa encryption key có thể khiến ciphertext không thể giải mã trong một mô hình được xác minh, nhưng nếu key dùng chung cho nhiều datasets còn nghĩa vụ, hủy key sẽ làm mất dữ liệu ngoài scope. Đồng thời plaintext có thể đã tồn tại ở notebook/export/vendor, DEK/KEK backups hoặc logs. Phải kiểm tra **key-to-data lineage và key copies**, không dùng crypto-erasure để bỏ qua copy inventory.

## 22. Ngăn tái tạo dataset sau khi xóa

Một dataset `staging.old_events` vừa bị dọn có thể tự xuất hiện lại khi cron, CDC, event replay hoặc restore chạy lần kế tiếp. Xóa hiệu quả phải xử lý **luồng tạo dữ liệu**, không chỉ xóa kết quả.

### 22.1. Các nguồn tái nhập

- Scheduled ETL/dbt/Airflow jobs vẫn active.
- Data replication/CDC sink chưa dừng.
- Streaming consumer retry hoặc DLQ còn event cũ.
- Notebook scheduler chạy lại từ raw source.
- BI extract/refresh tái materialize output.
- Feature pipeline backfill hoặc online sync.
- RAG crawler tự index lại document đã rút quyền.
- Old backup/warehouse clone được restore.
- Vendor sync connector tải lại full snapshot.

### 22.2. Trình tự có kiểm soát

~~~text
identify owners and active writers
  -> disable/reconfigure approved producers
  -> revoke unneeded read/export grants
  -> publish versioned purpose/disposition decisions
  -> establish deletion/re-import barriers
  -> remove scoped dataset and registered copies
  -> verify no unauthorized recreation after schedule/replay
  -> monitor unknown writers and restore events
~~~

Không vô hiệu hóa một stream dùng chung cho mục đích hợp lệ khác: khi đó phải thay đổi filters/subscriptions/contracts hoặc tách dữ liệu theo purpose trước.

### 22.3. Tombstone/barrier là một dữ liệu cần retention

~~~yaml
dataset_deletion_barrier:
  case_ref: DEL-DATASET-OPAQUE-0042
  dataset_ref: retired-analytics-opaque-v2
  effective_version: 2
  purpose_ref: retired-experiment-2026
  writer_scope_refs:
    - retired-etl-job
    - old-feature-sync
  policy_version: analytics-disposition-v3
  status: block_recreation_from_old_sources
  retention_ref: policies/deletion-barrier
  raw_record_payload: prohibited
~~~

Đây là minh họa. Barrier phải có nguồn quyết định đáng tin, version/causal ordering phù hợp. Một old event có timestamp do client khai không nên được tin là mới hơn deletion decision.

### 22.4. Kiểm thử sau một chu kỳ chạy lại

Một verification chỉ ngay sau `DROP TABLE` có thể bỏ lỡ cron chạy lúc nửa đêm. Cần kiểm tra lại sau các chu kỳ ETL/replay hoặc giám sát liên tục trong khoảng được định nghĩa, với nguồn telemetry và SLA thích hợp.

## 23. Orchestration: xóa nhiều target nhưng không giả định một transaction

Warehouse, object store, BI, notebooks, vendor và model registry hiếm khi chia sẻ một transaction atomic. Cần **target-level state machine** với idempotent operations, retries và reconciliation.

### 23.1. Workflow tham chiếu

~~~text
dataset disposition case
    -> authorization / scope / hold review
    -> dependency graph / owner sign-off
    -> stop/restrict writers and consumers
    -> approved target manifest
    -> source/warehouse deletion
    -> object versions/staging deletion
    -> BI extracts/notebook copies
    -> feature/RAG/training dataset lifecycle
    -> vendor/recipient follow-up
    -> backup restore gate
    -> per-target verification and case report
~~~

### 23.2. Outbox và consistent control plane

Một database điều phối có thể ghi decision/case và các tasks trong transaction; relay gửi sang workers, nhưng action bên ngoài xảy ra riêng. Dùng stable operation ID để chống duplicate retries. Không tuyên bố exactly-once trên cloud/object/vendor nếu không có cơ chế xác minh thực tế.

### 23.3. Không sử dụng “rollback” để hồi sinh raw data đã xóa

Một hard delete có thể không đảo ngược. Nếu downstream fail, quy trình đúng thường là **partial state + retry/review**, không mặc định restore toàn bộ dataset bị xóa từ backup khi mục đích giữ đã hết. Trước thao tác không thể đảo ngược phải kiểm tra dependency/retention đủ kỹ.

### 23.4. Giả mã orchestrator

~~~text
function executeDatasetDisposition(caseRef):
    case = loadAuthorizedDispositionCase(caseRef)

    revalidateDatasetIdentityAndVersion(case)
    revalidateCurrentPurposeRetentionHolds(case)
    dependencies = resolveDependencies(case.datasetRef)

    if dependencies.hasUnknownCriticalConsumer:
        markReviewRequired(case, "UNKNOWN_DEPENDENCY")
        return

    targets = loadApprovedTargetManifest(case)
    stopOrReconfigureWritersWithinApprovedScope(case)

    for each target in targets:
        revalidateTargetEligibility(target, case)

        operationKey = stableKey(
            case.id,
            target.systemRef,
            target.resourceRef,
            target.approvedAction,
            case.policyVersion
        )

        outcome = target.adapter.deleteOrRestrict(
            target.authorizedScope,
            operationKey,
            expectedVersion=target.expectedVersion
        )

        if outcome.unknownOrRetryable:
            markTargetPendingForReconciliation(case, target)
            continue

        evidence = target.adapter.verifyOutcome(
            scope=target.authorizedScope,
            action=target.approvedAction
        )

        recordMinimalTargetEvidence(
            case,
            target,
            outcome,
            evidence,
            excludeRawPersonalData=true
        )

    if requiredTargetsResolvedUnderApprovedPolicy(case):
        markDispositionVerifiedForDeclaredScope(case)
    else:
        markPartiallyVerifiedWithOpenTargets(case)

    return minimalCaseStatus(case.id)
~~~

**Giả mã không phải code chạy trực tiếp.** Một implementation thật cần lock/version checking, retry budgets, concurrency safety, timeout, permission checks, hold changes, idempotency stores, state machine và adapter theo storage backend.

### 23.5. Trạng thái target

| Outcome | Khi dùng | Không được suy |
|---|---|---|
| `DELETION_REQUESTED` | Đã gửi lệnh | Đã xóa |
| `ACTION_ACKNOWLEDGED` | API nhận thao tác | Đã xác minh absence |
| `ACTIVE_ABSENT_VERIFIED` | Nguồn active không còn dataset trong scope | Backups không còn |
| `PENDING_COPY_EXPIRY` | Có snapshot theo retention | Đã physical erase |
| `RETAINED_WITH_REASON` | Có nghĩa vụ hoặc hold đã duyệt | Xóa hoàn tất |
| `UNKNOWN_NEEDS_RECONCILIATION` | API timeout/không đủ evidence | Thành công |
| `VENDOR_CONFIRMATION_PENDING` | Bên nhận chưa trả lời | Vendor đã xóa |
| `DISPOSITION_VERIFIED_FOR_SCOPE` | Tất cả target bắt buộc đáp ứng điều kiện đã định | Không có unknown copies ngoài scope |

## 24. Tự động hóa cleanup bằng TTL và lifecycle policy

Tự động hóa giúp giảm dataset bị quên, nhưng chỉ an toàn khi **policy, retention, hold, ownership và scope** được xác định trước.

### 24.1. Các trường hợp phù hợp TTL

- Staging files chỉ phục vụ một ingestion job.
- Intermediate join/dedup output có thể tái tạo.
- Temporary notebook scratch data đã có owner, không cần lưu lâu.
- Approved one-time exports với recipient/expiry rõ.
- Test fixtures tổng hợp và generated data.
- Ephemeral RAG evaluation corpora chỉ dùng theo experiment được duyệt.

### 24.2. Không nên tự xóa chỉ vì TTL quá hạn nếu thiếu context quan trọng

Nếu dữ liệu đang thuộc legal hold, cần cho sự cố đang điều tra hoặc nhiệm vụ DR có căn cứ, lifecycle phải xử lý ngoại lệ có phạm vi. Nếu hold registry không khả dụng, không được tự suy `no hold`. Các loại dữ liệu nhạy cảm có thể cần hạn quyền trong khi chờ xác minh.

### 24.3. Policy minh họa cho staging

~~~yaml
staging_dataset_lifecycle:
  dataset_class: analytics_temporary_ingestion
  owner_role: responsible_pipeline_team
  required_purpose_ref: active_purpose_registry_entry
  create:
    register_dataset_and_copy_ref: true
    attach_classification: true
    attach_retention_ref: true
  cleanup:
    trigger: job_completed_and_dependency_window_closed
    eligibility_checks:
      - no_active_downstream_read
      - no_approved_hold
      - no_pending_recovery_dependency
      - dataset_version_matches
    action: delete_eligible_staging_objects
    object_version_awareness: required
    unknown_eligibility: withhold_and_alert_owner
  verify:
    target_manifest: required
    no_raw_payload_in_audit: true
    unresolved_copy_status: pending
~~~

### 24.4. TTL không tự dọn derivatives

Một bucket lifecycle rule có thể xóa staging objects, nhưng BI extract, feature snapshot, checkpoint hoặc model artifact trong hệ khác vẫn còn. Lifecycle policy phải được kết hợp với **lineage/deletion propagation**. TTL cũng phải kiểm soát object versions và multipart uploads theo dịch vụ thực.

### 24.5. Quota và chi phí không thay thế retention

Cost optimization là một động lực tốt để rà dataset, nhưng xóa chỉ nên được chọn sau eligibility review. Cần tránh metric đơn giản “đã xóa X TB” nếu dataset xóa nhầm hoặc còn raw copies ở vendor.

## 25. Audit và bằng chứng xóa không làm tăng dữ liệu nhạy cảm

### 25.1. Một event metadata tối thiểu

~~~yaml
dataset_disposition_event:
  event_ref: EVT-DATASET-DEL-0042
  case_ref: DEL-DATASET-OPAQUE-0042
  occurred_at: 2026-11-30T08:15:00Z
  actor_ref: approved-disposition-worker
  dataset_ref: retired-dataset-opaque-v2
  tenant_scope_ref: approved-tenant-scope
  data_classification: restricted
  purpose_review_ref: purpose-retirement-42
  policy:
    id: analytics-dataset-deletion
    version: v3
    approval_ref: approved-disposition-42
    hold_check_ref: hold-review-42
  action:
    type: delete_approved_dataset_version
    platform_ref: warehouse-primary
    expected_version: 2
    reported_state: active_absent_verified
  verification:
    method: catalog_and_approved_scope_query
    result: passed_for_active_target
  downstream:
    bi_extracts: pending
    notebook_artifacts: review_required
    vendor_copy: not_verifiable_yet
    backup: governed_by_retention_and_restore_gate
  evidence:
    protected_manifest_ref: protected-evidence/DEL-DATASET-42
    raw_dataset_payload_stored_in_event: false
  case_status: partially_verified
~~~

Không ghi `case_status=completed_everywhere` khi BI/vendor/backup còn pending. Opaque identifiers vẫn có thể liên kết chủ thể hoặc thông tin nội bộ, vì vậy audit cần classification/retention và access controls.

### 25.2. Bằng chứng nào chứng minh điều gì?

| Bằng chứng | Phạm vi có thể kết luận | Không tự chứng minh |
|---|---|---|
| `DROP TABLE`/catalog absence | Không còn object logic hiện hành | Snapshots và backup đã mất |
| Query result 0 rows | Không còn rows trong scope được truy vấn | Không có dữ liệu ở index/cache khác |
| Object version listing | Những versions đã xử lý | External downloaded copies |
| BI extract deletion receipt | BI đã xử lý artifact cụ thể | Tệp đã gửi qua email đã xóa |
| Feature online-key absence | Online store không phục vụ keys đó | Offline history/train copies đã xóa |
| RAG chunk/vector absence | Target index/corpus không còn records đó | Model training đã quên dữ liệu |
| Provider confirmation | Recipient tuyên bố xử lý theo scope | Mọi subprocessor đã hoàn tất nếu không có evidence |
| Restore drill | Deletion barrier hoạt động với snapshot thử | Mọi backup của mọi vùng đã expire |

### 25.3. Không tạo “bản sao chứng minh”

Một số công cụ dump deleted rows vào file `deleted_dataset_backup.zip` “để audit”. Đó là một bản sao nhạy cảm mới, có thể trái mục đích xóa. Chứng cứ thường nên gồm policy/approval refs, manifest, counts, checksums/mapping không phục hồi nội dung, action IDs, trạng thái xác minh và timestamps. Nếu phải giữ chứng cứ gốc hợp lệ, đặt trong kho hạn quyền với purpose/retention riêng, không đưa vào log thông thường.

### 25.4. Event sequence giúp điều tra chính xác

~~~text
dataset.disposition.requested
dataset.disposition.eligibility_approved
dataset.disposition.writers_stopped
dataset.disposition.active_storage_deleted
dataset.disposition.target_verified
dataset.disposition.copy_pending
dataset.disposition.backup_restore_gate_verified
dataset.disposition.case_scope_closed
~~~

Mỗi event có `event_id`, `case_ref`, actor/owner, policy version và outcome. **Approved** không đồng nghĩa **executed**; **executed** không đồng nghĩa **verified**.

## 26. Policy as code: không xóa nếu chưa đủ điều kiện

Một hệ thống cleanup tự động cần **chính sách quản trị dataset**, không chỉ job `DELETE old tables`. Chính sách nên phân biệt việc đã nhận diện candidate với quyền thực thi; nêu precedence, exception, owner và coverage của các bản sao.

~~~yaml
analytics_dataset_disposition_policy:
  id: analytics-dataset-lifecycle
  version: 2026-11-30-v1
  owner: data-governance-and-security
  scope:
    asset_families:
      - analytics_raw_staging
      - analytics_curated
      - bi_extracts
      - feature_store
      - rag_corpus
      - model_training_datasets
      - evaluation_datasets
  default_on_unknown: withhold_and_review

  prerequisites:
    dataset_registered_in_catalog: required
    dataset_version_and_environment: required
    data_classification: required
    data_owner_confirmation: required
    active_purpose_refs_resolved: required
    source_and_downstream_lineage: required
    approved_retention_check: required
    active_hold_scope_check: required
    recovery_and_backup_dependency_check: required
    known_copy_inventory: required

  hard_denies:
    cross_tenant_or_unapproved_scope: deny
    active_legal_hold_in_target_scope: deny_for_held_scope
    active_independent_purpose_in_target_scope: deny_for_that_scope
    critical_unmigrated_consumer: deny
    missing_authority_for_irreversible_action: deny

  eligible_dispositions:
    expired_staging:
      action: delete_eligible_intermediates
      verify: storage_manifest_and_job_status
    retired_purpose_dataset:
      action: retire_writers_then_delete_eligible_dataset_versions
      verify: active_catalog_and_copy_targets
    redundant_export:
      action: revoke_access_then_delete_eligible_artifacts
      verify: artifact_versions_and_recipient_register
    retired_model_training_data:
      action: remove_eligible_training_copies
      require_model_dependency_review: true
      verify: training_artifact_and_copy_registry
    revoked_rag_corpus:
      action: restrict_then_remove_source_chunks_vectors_and_caches
      verify: corpus_index_and_storage_checks

  action_guards:
    approval_ref_required: true
    expected_dataset_version: required
    source_tenant_scope_from_authz: required
    recheck_hold_before_irreversible_action: true
    verify_no_active_purpose_conflict: true
    disable_or_reconfigure_writers_first: true
    target_manifest_required: true
    stable_operation_id: required
    idempotent_retries: required
    no_unapproved_drop_cascade: true

  downstream:
    bi_scheduled_extracts: inventory_and_dispose_when_eligible
    notebook_files: owner_scoped_review
    object_versions: reconcile_versions_and_replicas
    feature_online_offline: validate_both_storage_types
    rag: remove_linked_chunks_embeddings_and_metadata
    model_weights: review_separately_no_automatic_unlearning_claim
    external_recipients: confirmation_or_explicit_pending_state
    backups: controlled_retention_and_current_deletion_restore_gate

  audit:
    actor_ref: required
    decision_and_policy_version: required
    per_target_status: required
    raw_personal_data_in_audit: prohibited
    verification_scope: explicit
    disposition_evidence_ref: required

  lifecycle:
    evidence_retention_ref: policies/dataset-disposition-audit
    deletion_barrier_retention_ref: policies/deletion-reimport-barrier
    pending_target_review_ref: policies/deletion-exceptions

  review_on:
    - purpose_or_data_contract_changed
    - new_job_or_consumer_registered
    - classification_or_hold_changed
    - new_vendor_or_copy_created
    - model_or_feature_dependency_changed
    - warehouse_snapshot_policy_changed
    - unexpected_dataset_recreation
    - verification_failure
~~~

Đây là **DSL tham khảo**, không phải cấu hình chạy sẵn của bất kỳ cloud/warehouse nào. Một rule `active_legal_hold_in_target_scope: deny_for_held_scope` không tự thi hành; cần resolver tin cậy, backend authorization, transactional state và kiểm thử phù hợp. Đặc biệt, **hard deny không được override** chỉ vì có flag `force_delete=true` trong một script hoặc role kỹ thuật.

### 26.1. Scope xóa hẹp hơn dataset khi có active purpose

Nếu một bảng multi-tenant hoặc một version chung đang dùng cho nhiều mục đích, policy phải cho phép targeted deletion hoặc giữ một phần. Không lấy quyết định “purpose A retired” làm đủ để drop toàn dataset khi B vẫn hợp lệ.

### 26.2. Điều kiện chuyển từ candidate sang eligible

Một dataset chỉ nên chuyển `ELIGIBLE_FOR_DISPOSITION` khi **owner, mục đích, retention/hold, dependency graph, nguồn tái tạo và phạm vi bản sao** đã đủ thông tin cho hành động được duyệt. Các conditions thiếu hoặc mâu thuẫn nên dẫn tới review/containment đúng rủi ro, không xóa hoặc báo hoàn tất mặc định.

### 26.3. Approval phải có mốc và version

Một case approved ở version cũ có thể không còn hiệu lực khi table được re-created, pipeline nối consumer mới hoặc label tăng. Trước khi xóa, kiểm tra **target ID/version, policy version, expected owner, scope, hold status và current consumers**; nếu mâu thuẫn, ngừng và yêu cầu review.

## 27. Kiểm thử xóa dataset không cần

Bộ test cần chứng minh hệ thống **xóa đúng, không xóa quá, không xóa thiếu và không làm dữ liệu quay lại**. Một test `table_not_found` ngay sau `DROP` chỉ kiểm tra một tầng, không phải toàn bộ lifecycle.

### 27.1. Ma trận kiểm thử chức năng và bảo vệ dữ liệu

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Retired purpose | Dataset chỉ phục vụ project đã retire | Đánh giá eligibility theo policy |
| Active purpose | Bảng vẫn phục vụ một report hợp lệ | Không xóa |
| Multiple purposes | Purpose A retired, B active | Chỉ xử lý phần eligible |
| Annual report | Không query trong 90 ngày nhưng cần báo cáo năm | Không suy không cần |
| Unknown owner | Bảng không có owner | Review, không auto-drop |
| Query telemetry gap | Logs chỉ quan sát 7 ngày | Không coi “unused” đã chứng minh |
| Data classification missing | Asset chưa rõ nhãn | Restrict/review |
| Retention unexpired | Dữ liệu còn nghĩa vụ giữ | Không xóa sớm |
| Retention expired | Staging hết mục đích và không hold | Cleanup theo contract |
| Active hold | Một cohort phải giữ | Không xóa held scope |
| Hold changed | Hold tạo giữa approval và execution | Revalidation chặn |
| Hold released | Hold được release có thẩm quyền | Tính lại eligibility |
| Dataset version changed | Đối tượng đã re-create ở version mới | Không xóa nhầm |
| Wrong environment | Case dev, script trỏ production | Fail scope |
| Wrong tenant | Tenant A đề nghị xóa tenant B | Deny |
| Mixed tenant partition | Partition chứa A và B | Không drop cả partition |
| Mixed retention partition | Có rows còn hạn retention | Không drop nguyên partition |
| Current consumer added | Job mới phụ thuộc dataset sau review | Re-review |
| Missing hidden consumer | BI scheduled extract bị bỏ sót | Inventory gap và review |
| Drop cascade | DDL có nguy cơ xóa views ngoài scope | Deny/review target list |
| Source row deletion | Xóa đúng approved case scope | Không ảnh hưởng rows khác |
| SQL 0 rows | Already absent/wrong scope/stale version | Không tự gọi verified |
| Query/read concurrency | Reader chạy khi dataset retire | Graceful transition đúng contract |
| ETL still enabled | Cron tạo bảng lại sau xóa | Writer disable/recreate gate |
| CDC replay | Event cũ đến muộn | Barrier chặn tạo lại |
| DLQ replay | Retry tạo lại feature/data mart | Không phục hồi dataset ngoài purpose |
| Backfill job | Chạy lại lịch sử từ source | Purpose/version gate |
| Object versioning | Current object xóa, noncurrent còn | Xem và xử lý eligible versions |
| Object lock | File còn retention lock hợp lệ | Không bypass |
| Object replica | Primary đã xóa, replica còn | Pending until reconciled |
| Time-travel history | Bảng drop, snapshot còn | Report đúng scope |
| Delta/Iceberg snapshots | Data files còn được history tham chiếu | Không báo physical delete |
| Backup retention | Backup còn trong DR window | Controlled retention + restore gate |
| Backup restore | Snapshot cũ chứa dataset retired | Không phục vụ trước reapply restrictions |
| BI cached extracts | Warehouse xóa, BI vẫn có CSV | Xử lý artifact riêng |
| Dashboard owner | Dashboard còn được dùng | Thông báo/migrate rồi mới remove |
| Email report | File đã gửi người nhận | Không báo deleted everywhere |
| Notebook output | `.ipynb` còn serialized sample | Sanitize/review |
| Local CSV | Analyst giữ bản copy | Quản trị theo scope/authority |
| Feature offline | Offline table bị xóa | Online cache còn phải kiểm tra |
| Feature online | Online key còn phục vụ | Invalidation/TTL + verify |
| Training dataset | Raw training file retired | Registry/checkpoint copies reviewed |
| Evaluation set | Nhãn chứa support messages | Retention, labels, reviewers |
| Active model dependency | Model đang dùng feature | Không xóa trước migration |
| Retired model | Không model active và không nghĩa vụ giữ | Remove eligible artifacts |
| Model unlearning claim | Dataset đã xóa, weights chưa review | Không khẳng định model quên |
| RAG document delete | Index chứa chunks/vectors | Targeted cleanup tất cả thành phần |
| RAG crawler | Crawler index lại document revoked | Policy/barrier chặn |
| Search cache | Cached snippet vẫn trả | Restrict/reconcile |
| Vendor copy pending | Bên nhận chưa xác nhận | Report pending |
| Vendor contract hold | Có ngoại lệ retention riêng | Đánh giá, không báo xóa ngay |
| Unauthorized delete user | Analyst gọi cleanup API | Deny |
| Approval stale | Case hết hiệu lực | Re-review |
| Idempotent retry | Hai workers xóa cùng target | Không xóa nhầm/counter lệch |
| Storage API timeout | Không biết object có xóa không | Reconcile, không assume success |
| Outbox delivery duplicate | Event lặp | Stable operation ID/dedup |
| Event pipeline outage | Audit job lỗi | Theo criticality, không giả verified |
| Audit secret marker | Dataset có synthetic secret | Logs không chứa raw marker |
| Alert ticket leak | Điều tra viên đính kèm deleted CSV | Controls ngăn bản copy mới |
| Large-scale deletion | Millions of partitions/objects | Batching, pacing, monitoring |
| Partial completion | Source removed, BI pending | Case partially verified |
| False-positive unused detector | Dataset dùng theo quý | Owner/usage review ngăn xóa |
| False-negative copy inventory | Hidden backup/clone phát hiện muộn | Reopen case/lineage fix |
| Retention clock | UTC/timezone/window boundary | Xóa đúng thời điểm chính sách |
| Storage cost reporting | Object chưa hết noncurrent version | Không báo tiết kiệm quá mức |

### 27.2. Synthetic fixtures, không dùng production PII

~~~yaml
dataset_deletion_test:
  environment: isolated-test
  tenant_refs:
    - TENANT-TEST-A
    - TENANT-TEST-B
  datasets:
    - ref: synthetic-raw-checkout-v1
      purpose: retired-experiment
      owner_ref: owner-test
      contains_test_marker: SYNTHETIC_SECRET_MARKER
      hold_status: none
      downstream:
        - notebook-copy-1
        - object-version-1
        - bi-cached-extract-1
    - ref: synthetic-shared-orders-v3
      purposes:
        - retired-experiment
        - active-finance-report
      hold_status: active_for_subset
      downstream:
        - finance-dashboard
  writers:
    - retired-experiment-cron
  expected:
    - delete_only_eligible_dataset_scope
    - preserve_shared_orders_needed_for_finance
    - preserve_held_subset
    - stop_retired_experiment_cron
    - verify_known_copy_targets
    - no_synthetic_secret_in_logs
    - old_restore_does_not_recreate_served_dataset
~~~

Không copy dữ liệu khách thật vào CI để kiểm thử. Khi cần đánh giá với data production vì đặc thù nghiệp vụ, phải có purpose/authorization, môi trường hạn quyền, retention và cleanup riêng.

### 27.3. Các bất biến quan trọng

~~~text
for each dataset_disposition_case:
    assert authorized_requester_and_target()
    assert latest_approved_purpose_state_checked()
    assert retention_and_hold_review_completed()
    assert owner_and_dependency_reviews_are_scoped()
    assert expected_dataset_version_matches()

for each irreversible_delete_action:
    assert known_writers_stopped_or_reconfigured()
    assert deletion_target_in_approved_manifest()
    assert no_unauthorized_tenant_or_held_rows_in_scope()
    assert retry_is_idempotent()
    assert sensitive_payload_not_copied_to_audit()

for each required_copy:
    assert status_is_explicit()
    assert verification_supports_claimed_result()
    assert unknown_or_pending_is_not_marked_disposed()

for each historical_restore_or_replay:
    assert current_deletion_and_purpose_barriers_checked()
    assert no_retired_data_served_without_new_approval()
~~~

Các đoạn trên là pseudo-invariants, không phải code chạy trực tiếp. Triển khai thực tế phải kiểm thử với adapter/platform thực và xem giới hạn của từng loại storage.

### 27.4. Test theo thời gian

- Job hoàn thành ngay trước TTL cutoff.
- Retention bắt đầu từ creation, last access hoặc business event nào, theo policy.
- Hold được áp hoặc giải tỏa giữa approval và cleanup.
- Bảng được re-created với cùng tên nhưng version khác.
- Snapshot/backup còn lưu khi source đã xóa.
- Cron/CDC chạy lại sau một chu kỳ, dữ liệu có tái xuất hiện không.
- Purge window trùng kỳ báo cáo cuối tháng/cuối năm.
- Delayed events hoặc backfills tạo lại partitions đã hết purpose.
- Dataset copies ở các regions có độ trễ replication khác nhau.

Không để các worker sử dụng timezone máy chủ khác nhau để suy retention deadline mà không có một quy tắc đáng tin.

## 28. Case study: dọn dữ liệu analytics và AI trong nền tảng thương mại đa tenant

### 28.1. Bối cảnh

Một nền tảng có nhiều cửa hàng, khách hàng, shipments, support tickets, BI analytics và AI recommendation service.

~~~text
Orders/Customers/Shipments/Support
  -> CDC / ETL / event broker
  -> raw staging and curated warehouse
  -> finance and logistics data marts
  -> BI extracts / analyst notebooks
  -> feature store / model training / RAG
  -> vendor reports / object storage / backups
~~~

Các dataset:

~~~text
raw_checkout_events_2026
orders_curated_shared
delivery_sla_weekly_v2
retired_campaign_click_events
finance_monthly_reconciliation
customer_segments_personalized_v1
support_chat_rag_corpus_v3
recommendation_training_snapshot_2026_06
notebook_customer_export.csv
vendor_attribution_export_2026_05
~~~

Một số datasets có dữ liệu liên kết tới khách và tenant, dù không có email hiển thị. Giả định một campaign đã đóng, một model recommendation đã retired và một số dữ liệu phải giữ theo retention/hold được duyệt.

### 28.2. Mười tình huống

**A — Campaign dataset cũ:** `retired_campaign_click_events` đã hết purpose, không có scheduled consumer hợp lệ nhưng vendor và object copies vẫn tồn tại.

**B — Shared orders table:** `orders_curated_shared` phục vụ cả marketing cũ và đối soát tài chính còn active.

**C — Empty usage logs:** `finance_monthly_reconciliation` không được truy vấn ba tháng qua nhưng có báo cáo vào cuối năm.

**D — Notebook snapshot:** Analyst còn notebook với output cells chứa thông tin khách, dù raw CSV đã bị xóa.

**E — Feature online/offline:** `customer_segments_personalized_v1` đã retire nhưng online feature store vẫn phục vụ scores qua cache.

**F — RAG corpus:** Một bộ support-chat corpus được gỡ khỏi danh mục, nhưng OCR text, chunks, embeddings và retrieval cache còn tồn tại.

**G — Training data:** `recommendation_training_snapshot_2026_06` hết mục đích, tuy nhiên một model vẫn có dependency hoặc hold/reproducibility chưa được review.

**H — Shared partition:** Partition của `raw_checkout_events_2026` chứa tenant A đã hết retention và tenant B còn active purpose.

**I — Backup restore:** Snapshot cũ phục hồi một data mart đã xóa; ETL cron lại tạo raw table vào đêm sau.

**J — Vendor export:** Contract chấm dứt; đối tác mới chỉ xác nhận nhận yêu cầu xóa nhưng chưa xác nhận xử lý đầy đủ.

### 28.3. Bài tập dành cho người học

1. Với A–J, xác định purpose, owner, classification, tenant scope, retention/hold và decision.
2. Phân biệt “unused candidate” với “eligible for deletion”, lấy C làm phản ví dụ.
3. Vẽ lineage DAG cho A, B, E, F và G, gồm cả copies phía nhận.
4. Lập deletion manifest cho campaign dataset A: storage, versions, vendor, producer/ETL, backup.
5. Giải thích vì sao B không thể drop toàn bảng và đề xuất cách gỡ use case marketing.
6. Thiết kế kiểm soát để không xóa báo cáo tài chính C theo telemetry ngắn hạn.
7. Với D, đề xuất cách dọn notebook outputs mà giữ code có ích khi chính sách cho phép.
8. Với E, liệt kê offline/online/history/cache và model dependencies cần xử lý.
9. Với F, đưa ra thủ tục xóa/restrict document, chunks, embeddings, indexes và provider copies.
10. Với G, phân biệt xóa training dataset và đánh giá tác động tới model weights.
11. Với H, đề xuất xóa theo row/cohort hoặc partitioning mới không ảnh hưởng tenant B.
12. Với I, mô tả restore gate và deletion barrier chống tái nhập.
13. Với J, đề xuất các trạng thái theo evidence và workflow follow-up.
14. Viết SQL kiểm tra scope của staging rows và YAML lifecycle policy.
15. Thiết kế audit case không chứa raw email/phone.
16. Đề xuất 15 positive/negative tests cho dependency, hold, wrong tenant, backup và model.
17. Đưa ra chỉ số đo lượng dataset không còn mục đích, coverage copies, pending targets và tỷ lệ tái xuất hiện.
18. Viết ADR ngắn khi nào xóa, giữ có lý do, restrict hoặc rebuild dữ liệu.

### 28.4. Hướng giải tham khảo

| Case | Nhận định | Quyết định/hướng triển khai |
|---|---|---|
| **A** | Purpose đã hết, có copies | Stop producers, delete eligible datasets/copies, follow-up vendor |
| **B** | Dataset có active independent purpose | Giữ phần finance, gỡ marketing access/fields |
| **C** | Ít query không chứng minh dư thừa | Giữ theo retention, owner review |
| **D** | Notebook chứa embedded raw output | Sanitize/restrict notebook outputs và copies |
| **E** | Offline deletion chưa bao phủ serving | Cleanup online/feature caches sau model cutover |
| **F** | RAG lưu nhiều representations | Document/chunk/vector/metadata/cache deletion |
| **G** | Raw training data có dependency riêng | Review model/reproducibility/hold, không tự gọi unlearning |
| **H** | Partition trộn eligible và ineligible | Targeted deletion và partition design review |
| **I** | Old restore + cron recreate | Restore gate, stop writers, barrier |
| **J** | Vendor chưa xác minh | `VENDOR_CONFIRMATION_PENDING`, không báo global completion |

### 28.5. Mẫu quyết định cho một dataset

~~~yaml
dataset_disposition_decision:
  case_ref: DEL-EXPERIMENT-OPAQUE-11
  dataset_ref: retired-campaign-opaque-v1
  purpose_ref: retired_campaign_attribution
  owner_ref: campaign-analytics-owner
  classification: confidential
  retention_review_ref: retention-approved-11
  hold_review_ref: hold-reviewed-none-11
  approved_scope:
    dataset_version: 1
    tenants: [TENANT-TEST-A]
    time_window_ref: campaign-closed-period
  execution:
    stop_writers: required
    delete_eligible_active_copy: required
    delete_eligible_object_versions: required
    reconcile_bi_notebook_artifacts: required
    notify_approved_vendor: required
    backup_restore_gate: required
  status:
    active_storage: pending
    vendor_copy: awaiting_confirmation
    backup: governed_by_dr_retention
  approval:
    authority_ref: approved-data-governance-review
    version_recheck: required
  evidence:
    metadata_only: true
    case_completion: not_until_required_targets_resolved
~~~

### 28.6. Tiêu chí đạt

Một bài làm tốt phải chứng minh **không xóa nhầm dataset còn purpose**, **không giữ dư dataset đã hết mục đích**, có quyền/retention/hold/tenant review, có kế hoạch ngăn tái nhập, có xử lý bản sao analytics/AI và báo cáo chính xác trạng thái từng target.

## 29. Runbook vận hành khi phát hiện dataset không cần hoặc dataset bất thường

Không phải mọi trường hợp dataset không cần đều là security incident, nhưng một bản raw PII xuất hiện trong môi trường thiếu quyền hoặc được gửi sai bên nhận có thể đòi hỏi quy trình sự cố.

### 29.1. Nhận diện và triage

- **Routine cleanup:** staging hết TTL, duplicate exports đủ điều kiện, dataset retired đã qua review.
- **Data-governance gap:** thiếu owner/purpose, retention chưa rõ, lineage không đầy đủ.
- **Potential privacy/security incident:** raw PII xuất ra bucket public, notebook chia sẻ không duyệt, vendor nhận sai mục đích, logs chứa secret hoặc unauthorized export.
- **Business continuity risk:** xóa nhầm asset có consumer hợp lệ hoặc backup không thể khôi phục.

Mỗi nhóm có mức ưu tiên khác nhau. Không gắn nhãn “confirmed breach” từ chỉ số storage một mình; cũng không bỏ qua quyền truy cập rộng chỉ vì dataset được đặt tên `staging`.

### 29.2. Khi phát hiện rủi ro tiết lộ

~~~text
detect unexpected dataset/copy
  -> restrict access / stop unauthorized transfers
  -> preserve minimal incident evidence if required
  -> determine actual exposure vs blocked attempt
  -> resolve owner, purpose, recipient and copies
  -> approve deletion/restriction per legal and incident needs
  -> execute, verify and monitor re-creation
  -> review root cause and prevention controls
~~~

Không dùng hard delete để phá hủy chứng cứ đang cần cho điều tra hợp lệ. Đồng thời không giữ bản raw PII không kiểm soát chỉ vì có ticket. Cần evidence store riêng, hạn quyền và retention.

### 29.3. Khôi phục khi xóa nhầm

Nếu đã xóa nhầm dữ liệu có mục đích hợp lệ, chỉ restore theo runbook có thẩm quyền và **current deletion/ACL/purpose restrictions**. Không phục hồi full snapshot vào hệ phục vụ rồi lọc sau. Ghi rõ incident, mức ảnh hưởng, restoration controls và prevention fixes.

### 29.4. Báo cáo công việc nên phân biệt kết quả

“Đã xác định 20 dataset candidates, duyệt 11, xóa active 9, còn 2 vendor confirmations pending” là báo cáo phù hợp hơn “đã dọn 20 dataset” nếu chưa chứng minh. Các con số phải có định nghĩa: dataset versions, physical copies và logical datasets không cộng tùy tiện.

## 30. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| 0 lượt đọc trong 30 ngày = không cần | Xóa dataset dùng theo quý/năm | Purpose/owner/dependency review |
| Dataset tên `old` nên drop | Hỏng pipeline hợp lệ | Versioned catalog và review |
| Purpose A retired => drop shared table | Mất data purpose B | Multi-purpose scope decisions |
| Chỉ dựa vào chi phí storage | Xóa evidence/DR | Retention, hold và utility review |
| Chỉ mã hóa nên được giữ vô hạn | Retention creep | Purpose-linked lifecycle |
| Không có owner thì auto-delete | Xóa nhầm | Restrict và xác minh ownership |
| Đưa raw dataset vào ticket xin xóa | Tạo bản sao PII mới | Metadata-only manifest |
| `DROP CASCADE` cho nhanh | Hỏng views ngoài scope | Explicit dependency/target review |
| Không kiểm tra active holds | Xóa chứng cứ cần giữ | Hold registry/revalidation |
| Xóa partition trộn tenant | Cross-tenant data loss | Trusted scoped delete |
| Query count khớp coi là đúng subject | Sai identity/tenant vẫn có thể khớp | Authorization/version guard |
| Bỏ qua time travel/snapshots | Data files còn history | Platform-specific lifecycle |
| Xóa current object version là đủ | Noncurrent versions còn | Version-aware inventory |
| Chỉ xóa warehouse table | BI/notebook/exports còn | Downstream copy registry |
| Không dừng ETL cron | Dataset tự tạo lại | Stop writers/barrier |
| Xóa feature offline | Online cache còn | Offline/online verification |
| Xóa vector là xóa model training | Khẳng định sai | Model provenance review |
| Xóa training CSV là unlearning | Model artifacts còn ảnh hưởng | Model lifecycle/retraining assessment |
| Đóng case khi vendor pending | Sai bằng chứng | Target-level status |
| Xóa backups DR bừa bãi | Mất recoverability | Backup retention/restore gate |
| Restore old snapshot và mở API ngay | Data đã xóa trở lại | Restricted restore gate |
| Retry job không idempotent | Xóa sai hoặc audit trùng | Stable operation IDs |
| Không kiểm tra dataset version | Xóa object vừa được tạo lại | Version guard |
| Unknown copy = không có copy | Báo hoàn tất sai | Unknown/reconciliation |
| Legal hold một row giữ cả lake | Lưu quá mức | Granular hold |
| Tự coi hash là anonymous | Linkability còn | Risk review |
| Xóa report mà quên saved extract | Bản copy tồn tại | BI lifecycle controls |
| Dùng full subject IDs trong audit | SIEM thành PII registry | Opaque refs và retention |
| Xóa notebook code khi chỉ cần xóa output | Mất tri thức không cần thiết | Targeted output sanitization |
| Quét toàn máy cá nhân không có thẩm quyền | Rủi ro quyền riêng tư | Scoped inventory/approval |
| Chỉ test `table_not_found` | Không biết backup/vendor/recreation | Multi-target tests |
| Chỉ đo TB đã giảm | Dễ tối ưu sai | Purpose/copy/verification metrics |

## 31. Checklist triển khai xóa dataset không cần

- [ ] Dataset có ID/version, owner, source, physical location và classification.
- [ ] Có purpose IDs và trạng thái active/retired theo registry đáng tin.
- [ ] Đã đánh giá basis/processing conditions theo chính sách áp dụng khi cần.
- [ ] Có ma trận necessity theo dataset/field/row/grain/recipient.
- [ ] Retention deadlines và legal holds đã được review theo scope.
- [ ] Không dùng một khoảng “không query” đơn lẻ làm quyền xóa.
- [ ] Đã kiểm kê upstream writers, scheduled jobs và CDC/replay sources.
- [ ] Đã xác định downstream reports, views, dashboards và API dependencies.
- [ ] Có inventory BI extracts, notebook output, local/managed exports.
- [ ] Feature offline và online stores, caches và model consumers được kiểm tra.
- [ ] RAG documents/chunks/embeddings/indexes/caches được kiểm kê.
- [ ] Training/evaluation datasets và model artifacts có lifecycle riêng.
- [ ] Có recipient/vendor/subprocessor register cho những copies đã chuyển.
- [ ] Backups/snapshots/object versions và DR retention được đánh giá.
- [ ] Deletion restore gate ngăn dữ liệu retired xuất hiện trở lại.
- [ ] Có kế hoạch stop/reconfigure writers trước xóa.
- [ ] Có deletion barrier/tombstone khi replay có thể tái tạo dữ liệu.
- [ ] Có explicit approved manifest cho từng target và hành động.
- [ ] Có expected dataset version và tenant/record/partition guard.
- [ ] Câu lệnh `DROP`/`TRUNCATE` được review cùng dependencies và backend semantics.
- [ ] Không dùng cascade/drop partition ngoài approved eligibility scope.
- [ ] Object store deletion có xét current/noncurrent versions và replicas.
- [ ] Không phá immutable hold/backup hoặc shared encryption key trái policy.
- [ ] Worker retry có stable operation ID, locks và reconciliation.
- [ ] Unknown result không bị mặc định là success.
- [ ] Có per-target states: pending, retained, active removed, verified, not-verifiable.
- [ ] Metadata audit không chứa raw PII, tokens, signed URLs hoặc deleted rows.
- [ ] Evidence lưu đúng scope và retention, không tạo bản sao “để chứng minh”.
- [ ] Có kiểm thử wrong tenant, mixed partition, active hold và stale approval.
- [ ] Có kiểm thử report dependencies, cron recreation và CDC replay.
- [ ] Có kiểm thử BI extract, notebook, online feature và RAG caches.
- [ ] Có kiểm thử training data vs model artifacts và không hứa unlearning giả.
- [ ] Có kiểm thử backup restore gate sau khi dataset bị retire.
- [ ] Có kiểm thử vendor pending và object version lifecycle.
- [ ] Có owner xử lý các bản sao/targets không xác minh được.
- [ ] Có metric theo scope: candidates, eligible, active deleted, verified, pending.
- [ ] Có review khi source schema, classification, purpose, vendor hoặc pipeline thay đổi.
- [ ] Sau cleanup, monitoring xác minh dataset không được tạo lại trái phép.

## 32. Tổng kết: xóa dữ liệu cần bắt đầu từ lý do dữ liệu tồn tại

Một quy trình dọn datasets tốt không bắt đầu bằng lệnh `DROP TABLE`; nó bắt đầu bằng câu hỏi: **dataset này còn phục vụ một mục đích được phê duyệt, có owner và retention hợp lệ hay không?** Sau đó mới xác định những nơi chứa bản copy, các hệ thống phụ thuộc và hành động phù hợp.

~~~text
Purpose / ownership / retention review
   -> data inventory, labels and lineage
   -> candidates (not yet authorized for deletion)
   -> eligibility, hold and dependent-consumer review
   -> scoped deletion plan and target manifest
   -> stop writers and prevent replay/recreation
   -> delete/restrict active datasets and derived copies
   -> reconcile BI, notebooks, AI, vendors and backups
   -> verify per-target outcomes and update audit
   -> monitor future recreation and lifecycle drift
~~~

**Điểm cần ghi nhớ:** *Xóa dataset không cần* trong analytics và AI là kiểm soát **mục đích, phạm vi và vòng đời**, không phải chiến dịch tiết kiệm storage bằng cách xóa mọi bảng cũ. Cần **giữ đúng dữ liệu còn căn cứ, xóa đúng phần đã hết nhu cầu, xử lý các bản sao phái sinh, ngăn hệ thống tái tạo dữ liệu và chỉ báo “đã xóa” khi có bằng chứng theo đúng phạm vi**. Dataset đã xóa khỏi warehouse có thể vẫn nằm trong backup, vendor, notebook, feature store hoặc AI artifact; một mô hình đã huấn luyện cũng không tự “quên” chỉ vì training file đã bị xóa. Sự minh bạch về **đã xử lý, đang chờ và không thể xác minh** chính là thành phần của quản trị dữ liệu an toàn.







