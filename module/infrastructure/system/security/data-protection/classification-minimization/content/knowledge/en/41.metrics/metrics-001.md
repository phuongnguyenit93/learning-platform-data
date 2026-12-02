# Inventory coverage

## Mục tiêu học tập

Sau khi học bài **Inventory coverage**, người học có thể:

- Giải thích **độ bao phủ kiểm kê dữ liệu** là tỷ lệ và mức độ mà các **tài sản dữ liệu, hệ lưu trữ, trường dữ liệu, luồng xử lý, bản sao và chủ thể chịu trách nhiệm** trong phạm vi đã định được phát hiện, ghi nhận, xác minh và quản trị; không đánh đồng số dòng trong catalog với số dữ liệu thực sự đã được biết.
- Phân biệt **asset coverage, discovery coverage, classification coverage, field coverage, ownership coverage, purpose coverage, lineage/flow coverage, copy coverage, retention coverage, access-control coverage và freshness/verification coverage**.
- Xác định **tử số, mẫu số, đơn vị đo, phạm vi, thời điểm, nguồn độc lập, điều kiện loại trừ, mức tin cậy và cách xử lý trạng thái UNKNOWN** trước khi công bố một phần trăm.
- Thiết kế mô hình đo có khả năng nhận diện **shadow data, orphaned buckets, unknown SaaS connectors, database replicas, logs/traces, analytics/AI artifacts, backups, test copies, unscannable assets, schema drift và cross-region processing**.
- Tính coverage theo **đơn vị tài sản** và **trọng số rủi ro**, nhưng không dùng một điểm tổng hợp để che giấu những tài sản restricted hoặc những bề mặt không quan sát được.
- Phân biệt **đã phát hiện, đã đăng ký, đã phân loại, đã phê duyệt mục đích, có owner, có policy retention, đã kiểm chứng bằng bằng chứng và đã xóa**; mỗi trạng thái cần dẫn chứng riêng.
- Triển khai ví dụ **SQL/PostgreSQL, Java, JSON, YAML, Mermaid**, xây dựng bộ đếm có chống đếm trùng, xử lý mẫu số bằng 0 và dữ liệu đến trễ.
- Thiết kế dashboard, service-level indicators, backlog remediation, owner recertification, reconciliation giữa các nguồn và incident response khi phát hiện dữ liệu ngoài inventory.
- Nhận diện **metric gaming, false completeness, denominator drift, sampling bias, stale catalog, sensitive metadata leakage, contradictory evidence và quá nhiều phép quét**.
- Thực hành qua **case study đa tenant, risk register, ma trận synthetic tests, bài tập và checklist** để đánh giá coverage có phạm vi và độ tin cậy rõ ràng.

Bài thuộc chương **Metrics** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu module là kiểm kê, phân loại, giảm lượng dữ liệu thu thập/chia sẻ, kiểm soát masking/retention/xóa và bảo vệ cả bản sao, log và dữ liệu kiểm thử. Vì vậy **Inventory coverage** không chỉ đo catalog có bao nhiêu bảng: nó là chỉ số nền tảng cho việc biết **dữ liệu đang ở đâu, được xử lý vì sao và những lỗ hổng quản trị nào chưa nhìn thấy**.

## 1. Inventory coverage là gì?

**Inventory coverage** mô tả mức độ **population tài sản và hoạt động xử lý dữ liệu thuộc phạm vi** đã được inventory phát hiện, ghi nhận và có **bằng chứng đủ mới, đủ tin cậy** so với một tập tham chiếu đã xác định.

Ví dụ một công ty sở hữu:
- Cơ sở dữ liệu ứng dụng chứa customer/order/shipment.
- Object storage giữ ảnh/hóa đơn/exports.
- Data warehouse và scheduled ETL.
- SaaS support, email, analytics và AI inference.
- Application logs, traces, SIEM/DLP events.
- Snapshot/backups/DR vault.
- Caches, search index, Kafka topics và DLQ.
- Developer laptops, CI/test databases và temporary exports.

Một bảng inventory chỉ chứa database production và warehouse có thể có **độ đầy đủ rất thấp**, dù các hàng đã ghi trong bảng đó đều được phân loại chính xác.

### 1.1. Cần phân biệt biết và kiểm soát

Một asset có thể:
1. **Tồn tại** trong môi trường được quản lý.
2. **Được nguồn discovery quan sát**.
3. **Được đăng ký** với asset ID chuẩn.
4. **Có owner** và service/tenant scope.
5. **Có data classification** từ nguồn tin cậy.
6. **Có purpose/processing activity**.
7. **Có flows, copies, recipients** được mô hình hóa.
8. **Có retention, deletion và access controls**.
9. **Có bằng chứng kiểm tra** còn hiệu lực.
10. **Có remediation** khi thiếu trường hoặc lệch policy.

Không nên ghi một cột `covered=true` để thay cho cả mười bước.

### 1.2. Coverage không phải mức độ an toàn

Một catalog biết chính xác bucket public chứa PII có thể đạt **inventory discovery coverage cao** nhưng **security posture kém**. Ngược lại một bucket mã hóa chưa được phát hiện có thể được bảo vệ tốt ở tầng storage nhưng **không được quản trị đúng** nếu không ai biết dữ liệu, retention và người chịu trách nhiệm.

### 1.3. Coverage không phải xếp hạng toàn bộ privacy compliance

Một tổ chức biết 100% assets đã khai báo vẫn có thể:
- Thu thập fields không cần.
- Cấp quyền sai tenant.
- Lưu lâu hơn retention.
- Chia sẻ trái purpose.
- Để raw data trong logs.
- Không truyền yêu cầu xóa tới backup/SaaS.

Inventory coverage là **đầu vào**, không phải chứng nhận hoàn thành mọi nghĩa vụ.

### 1.4. Ví dụ số liệu đơn giản

Giả sử đội quản trị có **120 asset IDs** trong danh mục tham chiếu từ cloud accounts và service registries; **90** có inventory record hợp lệ, **72** có nhãn được xác minh, **60** có owner và retention được phê duyệt.

Khi dùng cùng mẫu số 120:
- Registered coverage = 90/120 = **75%**.
- Verified classification coverage = 72/120 = **60%**.
- Owner-and-retention coverage = 60/120 = **50%**.

Các tỷ lệ giả định này **không nói** 120 là toàn bộ vũ trụ tài sản: unknown personal SaaS accounts hoặc workstation files có thể chưa vào mẫu số. Báo cáo phải ghi **population nguồn và độ tin cậy**.

## 2. Vấn đề cốt lõi: mẫu số thật thường không biết hết

### 2.1. Chỉ đếm các asset đã có trong catalog tạo 100% giả

Nếu inventory chứa 80 assets, và cả 80 có nhãn, phép tính `80/80=100%` chỉ chứng minh **classification completeness trong catalog**, không chứng minh đã inventory toàn bộ tài sản tổ chức.

### 2.2. Population tham chiếu phải có nguồn độc lập

Một số nguồn:
- Cloud organization/account/project/resource inventory.
- Database instance/schema metadata.
- Kubernetes/workload/service registries.
- IaC/deployment manifests.
- Application data-product/API registries.
- Object bucket inventories.
- Data warehouse datasets/tables/views.
- SaaS procurement/SSO/OAuth/expense registers.
- Backup/DR/snapshot inventory.
- ETL/CDC/message-broker connection registries.
- Endpoint/DLP/device inventories trong scope.
- Vendor/subprocessor and data-sharing registers.

**Không nguồn nào tự bảo đảm đầy đủ**; cần reconciliation nhiều lớp. Lấy nguồn discovery làm mẫu số và sau đó dùng chính nó để “chứng minh phát hiện mọi thứ” là vòng lặp logic.

### 2.3. Ba tập và những tên gọi rõ

Ký hiệu:
- \(U\): population thực tế thuộc phạm vi; nhiều khi **không quan sát được toàn bộ**.
- \(E\): tập tài sản **được kỳ vọng/khẳng định có** từ nguồn tham chiếu có thẩm quyền.
- \(D\): tập tài sản được **discovery quan sát**.
- \(I\): tập tài sản có **inventory record hợp lệ**.
- \(V\): tập tài sản có **evidence xác minh đạt yêu cầu**.

Thực tế chỉ có thể tính các phép giao giữa tập **được nhận diện**. Nếu `E` và `D` đều bỏ sót một shadow SaaS độc lập, coverage đo trên `E∪D` vẫn không bao trùm `U`.

### 2.4. Công thức minh họa

Với universe tham chiếu `R` đã reconciliation, timestamp và scope rõ:

\[
C_{\mathrm{inventory}|R}
=\frac{|I\cap R|}{|R|}\times100\%.
\]

\[
C_{\mathrm{verified}|R}
=\frac{|V\cap I\cap R|}{|R|}\times100\%.
\]

Khi `R` chưa đầy đủ, nên viết **“Coverage of observed/reconciled reference population”**, không viết **“Coverage of all organizational data”**.

### 2.5. Asset chưa scan được vẫn thuộc mẫu số

Nếu 100 assets đã xác định và 8 không thể quét vì key/permission/API limitation, không tự bỏ 8 khỏi mẫu số rồi công bố `92/92=100%`. Báo cáo nên có cả:
- **In-scope known coverage:** 92/100 nếu 92 đạt.
- **Scannability:** 92/100 assets có phương pháp kiểm tra hữu hiệu.
- **Evidence state:** 8 `UNSCANNABLE/UNVERIFIED`.
- **Conditional scan-success rate:** 92/92, **chỉ với tập có thể scan**.

### 2.6. Mẫu số bằng không

Nếu không có tài sản trong scope tham chiếu, \(\frac{0}{0}\) **không được tự hiển thị 100%**. Ghi `N/A (NO_IN_SCOPE_ASSETS)` kèm evidence scope, owner và kỳ đo; nếu do discovery thất bại thì trạng thái phải là `UNKNOWN_POPULATION`, không phải scope rỗng hợp lệ.

## 3. Chốt phạm vi và đơn vị đo trước khi tính phần trăm

### 3.1. Những chiều bắt buộc

Một metric definition nên ghi:
- Business unit/service và responsible owner.
- Production/staging/dev/test.
- Cloud accounts/projects/regions.
- Tenant/data-product families.
- Asset types: DB/table/column/bucket/object/stream/report/API...
- Data classification/categories và sensitivity.
- Processor/SaaS/on-prem/remote endpoints.
- Discovery sources và thời kỳ hiệu lực.
- Evidence criteria, refresh interval, allowed lag.
- Exclusions được phê duyệt và hạn.
- Numerator/denominator logic, dedup keys.
- Rule/registry version và output audience.

### 3.2. Không trộn đơn vị

| Đơn vị | Ví dụ | Hạn chế |
|---|---|---|
| Cloud resource | Một bucket hoặc DB instance | Có thể chứa nhiều data classes |
| Dataset/table | `shipping.shipments` | Không phải số field/record |
| Field/column | `recipient_phone` | Nested arrays/dynamic keys |
| Data product | Approved shipping KPI output | Có thể dùng nhiều bảng nguồn |
| Flow/edge | Controller→carrier | Một connection có nhiều payloads |
| Copy/replica | Snapshot/version/backup export | Lifecycle riêng |
| Processing activity | Purpose/service operation | Có thể liên quan nhiều assets |
| Subject | Một người/tenant entity | Tránh thu thập raw identities chỉ để đo |
| Permission/role | Grant tới actor | Không tương đương data asset |

Không cộng **10 tables + 4 buckets + 5 API flows** rồi tuyên “19 assets” nếu metric definition dự kiến coverage tại data-product level.

### 3.3. Hierarchical coverage

Một DB instance có record trong inventory chưa chứng minh mọi schema/table/column đã được kiểm kê. Nên có các mức:

```text
Organization
  └─ Cloud account / on-prem zone / vendor contract
       └─ Data store / SaaS application
            └─ Dataset / table / topic / bucket prefix
                 └─ Field / nested key / document type
                      └─ Subject / business record classes
```

Có thể báo **resource coverage=100%** nhưng **sensitive-field coverage=60%** trong cùng scope. Cần tránh “inherit coverage” từ parent xuống child nếu chưa quét.

### 3.4. Tenant scope

Một table đa tenant có thể được inventory như 1 physical dataset. Tuy nhiên **data governance** có thể cần biết tenants/regions/retention classes nào đang dùng dataset. Không biến tenant count/size thành public metrics nếu nhạy cảm; có thể báo tenant-group coverage trong controlled dashboard.

### 3.5. Time scope

Snapshot at T0 phải nói rõ ngày giờ và freshness. Hai báo cáo tháng khác nhau không thể so trực tiếp nếu một bên thêm 3 cloud accounts hoặc đổi asset definition mà không ghi.

## 4. Các mức trạng thái và điều kiện chứng minh coverage

### 4.1. State model đề xuất

```text
UNSEEN_OR_UNKNOWN
  → DISCOVERED_CANDIDATE
  → CANONICAL_ASSET_MATCHED
  → INVENTORY_RECORDED
  → OWNER_CONFIRMED
  → DATA_CLASSIFICATION_VERIFIED
  → PURPOSE_RETENTION_LINKED
  → FLOW_COPY_MAP_REVIEWED
  → ACCESS_CONTROL_EVIDENCE_LINKED
  → CURRENT_VERIFICATION_PASS

Possible non-happy states:
  UNKNOWN_SOURCE
  UNREACHABLE
  UNSCANNABLE
  DUPLICATE_ALIAS
  CLASSIFICATION_CONFLICT
  OWNER_UNASSIGNED
  STALE_EVIDENCE
  TOMBSTONED_PENDING_COPY_CHECK
  OUT_OF_SCOPE_APPROVED
  INCIDENT_QUARANTINED
```

Không nên ép tất cả vào một Enum tuần tự nếu một asset có owner confirmed nhưng flow unknown. Trong hệ thật, dùng **các chiều trạng thái độc lập** với quality gates.

### 4.2. Trạng thái `DISCOVERED` chưa phải `VERIFIED`

API metadata cho biết bucket tồn tại, nhưng không chứng minh bucket đã được kiểm tra data classification/purpose/retention. Verified có thể yêu cầu:
- Resource tồn tại tại thời điểm đo.
- Canonical identity/resource scope đúng.
- Owner xác nhận.
- Classification theo cơ chế đã review.
- Purpose và retention được gắn.
- Evidence/current checks trong freshness window.

### 4.3. Unknown không phải No

Một warehouse field chưa được scanner hỗ trợ phải ghi `UNKNOWN_CLASS`, không tự điền `PUBLIC`. Một vendor copy không trả được API không được coi như không có dữ liệu. Đây là nguyên tắc xuyên suốt.

### 4.4. Duplicate aliases

Cùng một bucket có thể xuất hiện qua:
- Cloud resource discovery.
- IaC inventory.
- DLP scanner.
- Asset catalog.
- Backup destination register.

Nếu đếm 4 rows như 4 assets, coverage numerator/denominator có thể sai. Canonicalize bằng **provider account/resource ID/region + immutable ID khi có**, giữ aliases và provenance; không dùng tên hiển thị dễ đổi làm khóa duy nhất.

### 4.5. Owner confirmed khác owner guessed

Tags `owner=team-a` có thể stale hoặc copy từ template. Kết hợp service ownership registry và recertification. Đừng coi mọi resource có tag là “owned and approved”; đo **owner attestation freshness** riêng.

### 4.6. Lifecycle end states

Asset deleted khỏi source không tự có nghĩa mọi snapshot/cache/exports/logs đã xóa. Khi asset tombstoned:
- Xác minh source deletion.
- Liệt kê known downstream copies.
- Áp retention/hold/delete paths.
- Giữ alias/evidence metadata cần thiết theo policy.
- Không giảm mẫu số một cách im lặng để cải thiện coverage.

## 5. Các lớp coverage phải đo riêng

| Mã | Metric | Định nghĩa minh họa |
|---|---|---|
| **DISC** | Discovery coverage | Assets trong reference population đã được nguồn discovery quan sát |
| **REG** | Registration coverage | Assets có canonical record trong catalog |
| **OWN** | Ownership coverage | Assets có active accountable owner được xác minh |
| **CLASS** | Classification coverage | Assets/fields có label hợp lệ và còn hiệu lực |
| **PURP** | Purpose coverage | Assets gắn documented processing purpose hợp lệ |
| **RET** | Retention coverage | Assets gắn policy retention/hold/deletion tương ứng |
| **FLOW** | Flow/lineage coverage | Known source→sink/processor edges đã ghi nhận và verify |
| **COPY** | Copy/backup coverage | Known replicas/snapshots/exports/caches có inventory và lifecycle |
| **ACC** | Access-control coverage | Critical assets có grant/effective permission evidence |
| **FRESH** | Evidence freshness coverage | Records có validation gần đây trong policy window |
| **SENS-FIELD** | Sensitive-field coverage | In-scope expected/observed sensitive fields đã classified và controlled |
| **VENDOR** | Processor coverage | Known services/copies/recipients được review ở phạm vi |
| **INSTR** | Instrumentation coverage | In-scope stores/flows có telemetry/scan capability và health |
| **COMPOSITE** | Fully governed coverage | Assets cùng lúc đạt mọi mandatory criteria cho use case |

**Mỗi chỉ số cần mẫu số và quality gate riêng.** Không suy rằng catalog chứa record nên 100% classification, flow hay retention.

### 5.1. Full-governed coverage

Với tập `R` và điều kiện bắt buộc \(M\):

\[
C_{\mathrm{governed}|R}
=\frac{|\{a\in R:\forall m\in M,\ m(a)=\mathrm{PASS}\}|}{|R|}\times100\%.
\]

Nếu `M` bao gồm owner, classification, purpose, retention, copies và freshness, một asset thiếu flow sẽ không đạt composite dù các trường khác đầy đủ.

### 5.2. Không bình quân phần trăm thiếu mẫu số

Nếu DB coverage 95% trên 200 tables và SaaS coverage 20% trên 50 apps, average 57,5% là **macro-average** không phải coverage asset-level. Nếu cùng đơn vị và union disjoint, micro-average có thể là `(190+10)/(200+50)=80%`. Nhưng DB tables và SaaS apps không đồng nhất rủi ro/kích thước, nên vẫn cần báo theo slice.

### 5.3. Không đánh đồng evidence của metric

`OWN=PASS` có thể dựa verified service owner, `CLASS=PASS` cần field catalog/scanner/review, `RET=PASS` cần lifecycle enforcement evidence. Mỗi phần trăm có lineage riêng; nếu dùng một boolean chung sẽ mất khả năng audit.

## 6. Công thức đo coverage đúng nghĩa

### 6.1. Định nghĩa tập tham chiếu

Gọi `R(t,s,v)` là tập **canonical in-scope assets** tại thời điểm `t`, trong scope `s` theo policy/definition version `v`. Một phép đo phải chốt cả ba.

Đối với criteria `k`, đặt:

\[
\mathrm{Pass}_k(a,t)=
\begin{cases}
1 & \text{khi asset }a\text{ có bằng chứng }k\text{ hợp lệ tại }t,\\
0 & \text{khi không đạt, không biết hoặc đã hết hạn.}
\end{cases}
\]

\[
\mathrm{Coverage}_k(t,s,v)=
\frac{\sum_{a\in R(t,s,v)}\mathrm{Pass}_k(a,t)}
{|R(t,s,v)|}\times 100\%,\quad |R|>0.
\]

Trong report, **không nên gộp UNKNOWN vào FAILED khi giải thích nguyên nhân**: về tử số, cả hai không đạt; về remediation, lý do hoàn toàn khác.

### 6.2. Báo disjoint status counts

```text
Total eligible / reconciled: 120
PASS/current:             72
FAIL/invalid:             18
UNKNOWN/not verified:     12
UNSCANNABLE:              8
STALE:                   10
--------------------------------
Sum:                    120
Coverage PASS / eligible: 60.0%
```

Ví dụ các trạng thái được quy về **một trạng thái chính có thứ tự ưu tiên** cho report snapshot. Các lỗi chi tiết có thể chồng lấn ở hệ lưu trữ evidence; không double count khi cộng tổng.

### 6.3. Conditional rate vs population coverage

Nếu 8/120 assets unscannable, có thể công bố:
- `verified / eligible = 72/120 = 60%`.
- `verified / scannable = 72/112 ≈ 64.3%`, **conditional**.
- `unscannable = 8/120 ≈ 6.7%`.
- `unknown/estimated beyond reference population` phải mô tả riêng.

Không đưa `64.3%` làm số coverage chính nếu người đọc hiểu là trên 120.

### 6.4. Formula của owner-and-classification completeness

Cần đếm intersection, không cộng phần trăm:

\[
C_{\mathrm{owner+class}|R}
=\frac{|R\cap O\cap C|}{|R|}.
\]

Ví dụ owner coverage 90%, class coverage 80% không có nghĩa combined = 72%; nếu không biết overlap, combined có thể từ 70% đến 80% trên cùng universe. Tính từ **asset-level records**, không nhân hai tỷ lệ như các sự kiện độc lập.

### 6.5. Weight theo rủi ro

Với trọng số \(w(a)>0\) đã duyệt và cố định theo kỳ:

\[
C_{\mathrm{weighted},k}
=\frac{\sum_{a\in R}w(a)\mathrm{Pass}_k(a)}
{\sum_{a\in R}w(a)}\times 100\%.
\]

Một policy học tập có thể cho restricted assets trọng số 5, confidential 3, internal 1. Đây **không phải thang chuẩn bắt buộc**, và trọng số không thay được báo cáo raw counts và uncovered high-risk list.

### 6.6. Không dùng weighted score che tài sản trọng yếu

Nếu 99 public datasets hoàn chỉnh, 1 restricted production database chưa inventory, simple coverage = 99%; nhưng rủi ro rất cao. Dashboard phải hiển thị:
- `Restricted uncovered count=1`.
- `Critical environment uncovered count`.
- Risk-weighted coverage.
- Owner and remediation deadline.
- Status of evidence/no monitoring.
  
Không chỉ công bố một điểm trung bình “xanh”.

### 6.7. Mẫu số trôi và so sánh kỳ

Coverage tăng từ 60%→75% có thể do:
- 15 assets được xử lý thật.
- 20 assets bị bỏ khỏi scope sai.
- Dedup alias làm mẫu số nhỏ.
- Inventory bỏ sót new cloud account.
- Rule nới lỏng condition `PASS`.
- Stale evidence không còn được check.

Do đó lưu **population snapshot, definition version và movement decomposition**: added, removed, reclassified, verified, stale, excluded và newly discovered.

## 7. Tìm tài sản bằng nhiều nguồn và reconciliation

### 7.1. Discovery ≠ data sampling

Discovery có thể xác định resource/dataset tồn tại qua metadata mà không scan raw rows. Content scanning có thể tìm data class ở selected fields/objects. Hai việc nên được quản lý tách biệt để **không mở rộng thu thập PII chỉ nhằm cải thiện coverage metric**.

### 7.2. Luồng kiến trúc

```mermaid
flowchart TD
    A[Cloud accounts and resource inventory] --> F[Normalize identifiers]
    B[DB / warehouse / broker metadata] --> F
    C[IaC / CI / service and data-product registry] --> F
    D[SaaS procurement / SSO / OAuth registry] --> F
    E[Backup, object-copy and vendor registers] --> F
    F --> G[Canonical asset identity + aliases]
    G --> H[Reconcile expected vs discovered]
    H --> I[Coverage eligibility and exclusions]
    I --> J[Ownership / classification / purpose checks]
    J --> K[Flow / retention / access evidence]
    K --> L[Coverage snapshots and gap backlog]
    L --> M[Data owner / security / privacy review]
    N[Source health and scan freshness] -.-> H
    O[Restricted evidence store] -.-> K
```

### 7.3. Cần một source registry

Mỗi discovery source cần:
- Source ref/owner/type.
- Assets/accounts/regions nó **được kỳ vọng** quan sát.
- Last successful scan và scan result.
- Permissions/scopes/rate limits.
- Sampling/exclusions/errors.
- Version/API shape.
- Source quality status.
- Last incident/credential changes.
- Evidence hash/ref và retention.

Nếu scanner hết quyền đọc 2 cloud accounts, coverage phải **giảm độ tin cậy**, không được giữ xanh do cached results.

### 7.4. Reconciliation sets

```text
Expected resource refs (E) -------+
                                   |
Discovered resource refs (D) -----+--> canonical union / join
                                   |       |
Catalog records (I) --------------+       +--> E not in D: visibility gap
                                           +--> D not in E: shadow/new asset
                                           +--> D not in I: unregistered
                                           +--> I not in E or D: stale/orphan
```

Tập `E∪D∪I` là **observed/reconciled universe**, không mặc định toàn bộ `U`. Các khác biệt cần triage, không auto “xóa catalog row” để làm đẹp tỷ lệ.

### 7.5. Scope exclusions phải được quản trị

Ví dụ một temporary test fixture sinh tự động có TTL vài phút có thể được theo dõi bằng **resource class/parent workflow** thay vì mỗi object là một top-level asset. Nếu loại khỏi metric, ghi:
- Rule/mục đích loại trừ.
- Owner/approver.
- Effective date and expiry.
- Lý do hợp lý.
- Parent coverage và copy/retention rules.

Không loại unscannable/restricted datasets chỉ vì khó đo.

## 8. Shadow data và kiểm kê ngoài chính thức

### 8.1. Shadow data ở đâu?

- Personal SaaS/cloud account không nằm trong procurement.
- Object bucket lập thủ công, không có IaC.
- Developer laptop local database/CSV export.
- Support ticket attachments.
- SQL notebook snapshots và BI extracts.
- Unmanaged shared drives.
- Temporary ETL staging và ad-hoc backfill.
- Unregistered vendor connector/app OAuth grant.
- AI prompt files, embeddings/vector store, model dataset cache.
- CI artifacts/test DB dump, screenshots/logs.
- Old backup/DR vault và account lưu trữ cũ.

### 8.2. Không thể đo phần chưa tìm bằng một tỷ lệ chính xác

Nếu phát hiện 15 shadow assets trong tháng, **shadow asset count=15** là quan sát được; không thể kết luận `15 / all shadow assets = 100%` nếu chưa biết mẫu số. Một chương trình tốt sẽ báo:
- Newly discovered shadow assets.
- Percentage reconciled/remediated **among those detected**.
- Independent source participation.
- Time-to-register/classify.
- Repeat discovery and source blind spots.
- Risk-tiered backlog.

### 8.3. Shadow assets không phải lúc nào là vi phạm

Một bucket mới có thể hợp lệ nhưng chưa được catalog cập nhật; một SaaS app có thể đã được doanh nghiệp mua nhưng chưa nối SSO; một test export có TTL hợp lệ. Triage **ownership/purpose/approval/data class** trước khi gọi incident, tránh false positives.

### 8.4. Không scan máy cá nhân vô hạn

Endpoint discovery phải theo policy, purpose và quyền riêng tư của nhân viên, chỉ dùng metadata cần thiết; không tự thu thập toàn bộ file cá nhân chỉ để mở rộng inventory.

### 8.5. Remediation choices

- Register + classify/assign owner.
- Replace ad-hoc copy with governed data product.
- Restrict access/quarantine.
- Set retention/expiry.
- Move to approved region/account.
- Delete after legal/retention checks.
- Investigate incident and copies.
- Add prevention to resource creation workflow.

## 9. Data-store coverage: cloud, database, objects và message brokers

### 9.1. Database instance vs table vs column

Một PostgreSQL cluster có thể chứa nhiều DB/schema/tables, cùng dynamic JSONB keys. Resource inventory biết cluster nhưng không biết mọi personal fields. Đo:
1. Cluster/instance discovered.
2. Database/schema/table listed.
3. Column/nested field mapping/classification.
4. Owner/purpose/retention.
5. Connection/consumer flows.
6. Access role/backup copies.

### 9.2. Object storage granularity

Một bucket có thể chứa:
- Source uploads.
- Generated invoices.
- Exports.
- Test fixtures.
- Backups.
- Search snapshots.
- App logs.

`bucket_count=1` không biểu diễn 6 data families. Dùng **prefix/object-type/data product** theo contract; khi prefixes không đáng tin, dựa event producers/object tags/schema và safe sampling được review.

### 9.3. Cloud accounts và vùng

Một policy “scan account A, region X” không bao phủ account B hoặc region Y. Dùng organization account inventory/assumed-role grants, cross-account resource shares và cloud audit để phát hiện **tài sản ngoài đường chính**.

### 9.4. Message broker và DLQ

Kafka topic có thể chứa records với retention time, schema registry và consumers. Bên cạnh topic, cần inventory:
- Producers/consumers.
- Payload schema/classification.
- Replay/backfill semantics.
- Dead-letter queues.
- Connector sinks.
- Backup/replication.
- Deletion propagation limits.
- Access roles and processor recipients.

### 9.5. Caches, search indexes và materialized views

Redis/search index có thể lưu bản sao dữ liệu đã mask hoặc raw fields. Parent DB inventory không tự bao phủ cache. Khi source data deletion/retention thay, copy coverage và TTL policy phải xét các stores phụ.

### 9.6. Ephemeral resources

Containers, temp tables, signed download files, short-lived object prefixes có lifetime ngắn. Thay vì kỳ vọng poll định kỳ luôn bắt được, bổ sung **resource creation hooks, job manifests, audit events và parent service ownership**, đo % temp workflows có lifecycle policy. Không dùng scan period dài rồi kết luận không có assets ngắn hạn.

## 10. Field-level classification và sensitive-data coverage

### 10.1. Asset-level classification có thể che nhiều loại dữ liệu

Một bảng `orders` có email, phone, delivery address, payment reference, behavior attributes và synthetic test flags. Nhãn table `INTERNAL` không thể thay đánh giá cụ thể từng field theo policy.

### 10.2. Field population và schema drift

Để tính classification coverage theo field, cần:
- Danh sách fields expected from schema.
- Fields thực tế observed ở runtime (đặc biệt JSON/document schemas).
- Nested paths.
- Type and producer contract versions.
- PII/secrets categories.
- Label confidence/review status.
- Unknown/unsupported scans.
- Dynamic/free-text fields.
- New fields requiring re-review.

### 10.3. “Not detected” không bằng “not sensitive”

Regex/ML classification scanner có false positives và false negatives. Field `payload` có thể chứa PII không được detector nhận diện qua sampling. Dùng **unknown-unreviewed** khi thiếu ground truth, kết hợp schema owner/developer assessment và targeted tests.

### 10.4. Cách đo khác nhau

- `field_record_coverage` = fields có inventory entry / expected fields.
- `field_classification_coverage` = fields có label hợp lệ / expected fields.
- `sensitive_field_control_coverage` = fields nhạy cảm đã xác định và có protection checks / known sensitive fields.
- `unknown_field_rate` = fields chưa xác định class / observed in-scope fields.

Tỷ lệ thứ ba **không chứng minh toàn bộ sensitive fields trong thực tế đã được tìm** vì unknowns nằm ngoài tập known-sensitive. Dashboard cần hiển thị cả unknown.

### 10.5. Null/empty/masked examples

Một field trống trong 100 sample rows không chứng minh field không bao giờ có PII. Một field đã masking ở API response nhưng raw ở warehouse/snapshot vẫn cần inventory/copy lineage. **Classification theo nguồn và luồng xử lý**, không suy từ một mẫu.

### 10.6. Role of schema contracts

Contract explicit có thể buộc field mới vào workflow review trước khi phát hành cho SaaS/export/AI. Đây là **preventive control**, complement coverage metrics. Không cho output serializer tự thêm fields khiến downstream inventory bị stale.

## 11. Ownership, accountability và purpose coverage

### 11.1. Owner không chỉ là một tag

Một asset có `owner=payments-team` nhưng team đã giải thể hoặc không ai nhận nhiệm vụ retention chưa chắc đạt **ownership verified**. Cần:
- Accountable owner/role có trong registry.
- Service/process owner liên kết.
- Owner đã attested trong freshness window.
- Có fallback/escalation nếu vắng.
- Có review khi migration, reorganization, acquisition.
- Access review và data classification ownership rõ.

### 11.2. Owner coverage theo risk tier

Có thể đặt policy:
- Restricted/critical assets phải có named accountable business/data owner và security reviewer.
- Internal datasets có service owner với recertification định kỳ.
- Ephemeral assets gắn parent workflow owner và expiry.

Đừng tự áp một cadence cho mọi doanh nghiệp; tiêu chí và ngày review thuộc policy đã được phê duyệt.

### 11.3. Purpose coverage

Một asset **được khai báo** thuộc `P-DELIVERY-FULFILLMENT` chưa được xem là đủ nếu nó còn dùng cho `AI-TRAINING` hoặc `MARKETING-ENRICHMENT` ngoài purpose register. Phải kiểm tra:
- Tài sản được xử lý vì các mục đích nào?
- Actor/processor nào tiêu thụ?
- Mục đích đã được duyệt bởi đúng authority?
- Có legal/contract context khi cần?
- Các field/subject/population có tối thiểu tương xứng?
- Mục đích hết hạn thì data/copy được xử lý thế nào?

### 11.4. Many-to-many

Một dataset có thể phục vụ nhiều purposes; một purpose dùng nhiều datasets. Thiết kế **mapping table** `asset_ref × purpose_ref × consumer_ref × evidence_version`, không ép `purpose` thành một string duy nhất làm mất lineage.

### 11.5. Ownership drift

Khi repository chuyển team, IAM ownership tag có thể update trước data catalog; nếu báo coverage dựa mỗi tag, dễ tạo false confidence. Reconciliation giữa **service registry, HR/team registry, cloud tags và attestation**; một mismatch là backlog, không auto PASS.

### 11.6. Owner of copies

Một backup/ETL export có thể do platform tạo nhưng data owner chịu trách nhiệm về purpose và retention. Cần phân biệt **data accountable owner** và **technical custodian**, đặc biệt khi copy ở vendor hoặc DR vault.

## 12. Data-flow và lineage coverage

### 12.1. Inventory assets không đồng nghĩa biết đường chuyển

Một ứng dụng có thể inventory được:
- `customer_db`.
- `support_saas`.
- `analytics_warehouse`.
- `ai_endpoint`.

Nhưng nếu không ghi **customer_db→support_saas**, **support_saas→ai_endpoint**, không biết field/purpose/location của flow, tổ chức vẫn chưa kiểm soát được data sharing. **Flow coverage** phải tính theo **cạnh** chứ không chỉ node.

### 12.2. Directed graph

```mermaid
flowchart LR
    A[(Order DB)] --> B[Spring Boot API]
    B --> C[Carrier Processor]
    B --> D[Support SaaS]
    B --> E[Observability Pipeline]
    A --> F[Warehouse ETL]
    F --> G[Weekly KPI]
    D --> H[Optional AI Summary]
    A --> I[Encrypted Backup Vault]
    I --> J[DR Restore]
    K[Catalog classification/purpose] -.-> A
    L[Flow evidence/approval] -.-> C
    L -.-> D
    L -.-> H
    L -.-> I
```

**Node coverage** có thể đạt 100%, nhưng flow `D→H` chưa được register, vẫn có gap về **processor AI use**.

### 12.3. Edge evidence

Một edge `source→destination` nên có:
- Producer/consumer identity.
- Source and destination asset refs.
- Event/API/file/snapshot channel.
- Data product/schema/allowed fields.
- Data classification/purpose.
- Tenant/subject scope.
- Processing location.
- Processor/subprocessor (nếu liên quan).
- Frequency/window và retention.
- Owner/approval ref.
- Last observed/config verified evidence.
- Correction/deletion propagation path.

### 12.4. Flow population khó xác định

Instrumentation có thể quan sát network calls mà không biết chúng chứa personal data. IaC có thể có connection được cấu hình nhưng chưa từng dùng. Một SaaS có thể tạo internal processing không thể đọc từ cloud account của controller. Nên báo:
- `declared_flow_coverage` trong flows được khai báo.
- `observed_flow_reconciliation` giữa logs/registry.
- `unregistered_observed_edges`.
- `unknown_vendor_internal_edges`.
- `coverage_source_quality`.

### 12.5. Mỗi luồng có thể sinh copies mới

Nếu API export viết Parquet rồi chuyển warehouse và backup, cần thêm **derived assets** trong lineage. Parent asset có owner/classification không tự làm derived product có retention đúng.

### 12.6. Cross-border và cross-region

Flow coverage có thể được slice theo source/destination region/account/processor. Không chỉ dựa primary storage region để kết luận không có cross-border remote access, vendor support hoặc backup copies.

## 13. Copy, backup, snapshot và deletion coverage

### 13.1. Copy inventory

Một record không chỉ nằm ở source database. Có thể có:
- Read replicas/materialized views.
- Cache/search index.
- Message broker/DLQ.
- Object export files.
- Data warehouse copies.
- Local notebook exports.
- Backup/snapshot/object versions.
- Vendor SaaS caches/logs.
- Test/staging snapshots.
- AI prompt/embedding/vector indexes.

Do đó **copy coverage** là một metric riêng với sự không chắc chắn lớn ở external recipients.

### 13.2. Parent-child copy graph

```text
customer_db.table
 ├─ redis_contact_cache (TTL policy)
 ├─ search_customer_index (update/delete job)
 ├─ support_saas_case_export (recipient/retention)
 ├─ analytics_warehouse_table (purpose)
 ├─ backup_snapshot_2026... (vault/restore rules)
 ├─ ai_case_context_cache (inference retention)
 └─ dev_test_snapshot (needs provenance/classification)
```

Một asset parent đạt inventory status PASS không bảo đảm các child copies đã được xác minh.

### 13.3. Backup eligibility và universe

Nếu policy yêu cầu inventory **tất cả recoverable snapshots**, sample có thể được lấy từ backup control plane. Nếu chỉ báo `daily backup jobs configured` mà không biết snapshots tồn tại/quá hạn/cross-region, copy coverage chưa đầy đủ.

### 13.4. Deletion coverage khác inventory coverage

Để quản trị xóa dữ liệu, cần biết copy targets và hành động:
- Source deletion requested/executed.
- Cache/index invalidated.
- Warehouse refresh/correction.
- Vendor deletion/return requested and reported.
- Backup expiry/restore reconciliation.
- Unknown/unreachable targets.
- Legal hold/exception review.
  
`copies_known=12` không có nghĩa `copies_deleted=12`.

### 13.5. Immutability/hold

Một archive immutable có thể vẫn có metadata và quyền truy cập trong scope, mặc dù physical deletion từng record chưa khả thi. Đánh dấu **policy exception/retention+restore protections** thay vì tự xóa khỏi inventory. Compliance assessment là trách nhiệm riêng theo framework/contract.

### 13.6. Asset retired nhưng copy còn

Đừng drop retired DB khỏi denominator liên quan lifecycle ngay khi app ngừng chạy, nếu backup/exports của nó còn tồn tại. Có thể dùng:
- Active-asset inventory population.
- Retired-but-retained copy population.
- Deletion/disposal backlog.
- Historical evidence under bounded retention.

Các metric không đồng nhất nhưng cùng giúp thấy trách nhiệm còn tồn tại.

## 14. Logs, telemetry và monitoring asset coverage

### 14.1. Logs thường là bản sao ngoài ý muốn

Một hệ thống đã kiểm kê customer DB nhưng ứng dụng log full request body, SQL bind parameters, error dumps hay Authorization headers. Data inventory phải có log pipelines:
- Application logs.
- API gateway access logs.
- Database statement/audit logs.
- APM/trace attributes.
- Metrics labels.
- Exception reporter.
- SIEM/DLP alert payloads.
- Vendor observability.
- CI/debug logs.

### 14.2. Log coverage ít nhất hai tầng

1. **Log pipeline known/registered:** Source→collector→store→viewer/processor.
2. **Log data class and safe schema verified:** Có bảo đảm không chứa raw secrets/PII ngoài mục đích trong phạm vi test?

Có catalog cho SIEM không chứng minh những logs đang tuân quy định minimization.

### 14.3. Không kiểm kê bằng cách đổ logs thô vào catalog

Thu metadata: logger name, stream ref, schema fields/categories, retention, region, owner, forwarding destination. Nếu muốn detect PII trong logs, dùng **privacy-safe scanning, findings counts/refs và restricted evidence** thay vì lưu mọi matched values.

### 14.4. Monitoring source health

Một scanner log source hết quyền sau khi deploy có thể không phát hiện pipeline mới. Inventory freshness và detection completeness phải dựa nguồn audit/permissions health; không tin cache snapshots vô hạn.

### 14.5. Metrics labels cũng là asset

Một metrics series có labels `customer_email` hoặc `subject_id` có thể tạo data copy rộng sang dashboard/retention. Kiểm kê schema/label allowlist và cardinality; không lưu identity thô chỉ để tính coverage.

### 14.6. Incident investigation copies

Một evidence bundle từ incident có thể có screenshot/CSV chứa raw data. Nó cũng cần owner/classification/retention/access, thường không tự thuộc “log data already governed”.

## 15. Development/testing và synthetic data coverage

### 15.1. Không loại môi trường test khỏi data governance

Một staging DB có thể chứa production dump cũ, local CSV của developer, test runner logs hoặc CI artifacts. Production inventory coverage 100% chưa chứng minh **organization data copy coverage** nếu test/staging nằm ngoài scope.

### 15.2. Synthetic vs production-derived

- **Rule-based synthetic:** Tạo từ schema/rules mà không dùng production records.
- **Masked production-derived:** Vẫn có lineage từ source thật; có thể link qua quasi-identifiers.
- **Pseudonymized:** Có thể nhận diện lại dưới điều kiện nhất định; vẫn cần controls phù hợp.
- **Anonymized:** Cần risk/context assessment; không tự coi vì đã bỏ name/email.

Metric nên có `test_data_provenance_coverage`, không tự gán tất cả test database là synthetic.

### 15.3. Ephemeral CI resources

CI jobs tạo test DB/container volumes/object store tạm. Không nên cộng mỗi build thành một “new permanent asset” nếu business population definition là parent pipeline, nhưng phải inventory **workflow và policy cho temp outputs/retention/cleanup**. Event-driven discovery giúp không bỏ qua resources tồn tại ngắn.

### 15.4. Test secrets và connected resources

Một test environment có thể kết nối production API vì config lỗi. Inventory coverage của test resource nên bao gồm external endpoints, credentials, cloud accounts và network egress; không chỉ số table giả.

### 15.5. Legacy fixture quarantine

Một CSV có tên `synthetic.csv` nhưng provenance unknown cần status `UNKNOWN_SOURCE` / `REVIEW_REQUIRED`, không tự PASS. Khi migration sang synthetic mới, vẫn quản lý historical Git/CI/vendor copies theo policy.

### 15.6. Unscannable local machines

Endpoint inventory phải cân bằng privacy của người dùng và organizational requirements. Đo coverage theo managed-device enrollment/classified data handling trong scope được phê duyệt, không ép thu raw private files.

## 16. SaaS, third-party và AI coverage

### 16.1. Không chỉ nhìn cloud account của chính mình

Một customer-support SaaS, marketing automation, payment vendor hoặc AI provider có thể xử lý dữ liệu nhưng assets/copies **không xuất hiện trong AWS/GCP/Azure account inventory**. Cần cross-source reconciliation:
- Procurement/vendor contracts.
- SSO/federation apps.
- OAuth grants.
- API outbound telemetry.
- Billing/expense registrations.
- Data processing agreements.
- Subprocessor notices.
- Data flow/product owner declarations.

### 16.2. Processor vs recipient roles

Không gán mọi external vendor thành processor theo pháp lý. Vai trò phụ thuộc hoạt động xử lý, luật/hợp đồng. Metric nên ghi `recipient_role_assessment_status` và `approved_processing_purpose`, không suy role từ tên thương hiệu.

### 16.3. Vendor internal copies

Controller có thể biết transfer sang vendor nhưng không quan sát được support log/backup/subprocessor internals. Báo:
- **Controller-visible outbound transfer coverage**.
- **Known vendor data asset mapping coverage**.
- **Vendor assurance/contract evidence freshness**.
- **Unverified internal copies**.

Không ghi `vendor_copy_coverage=100%` chỉ từ vendor ACK hoặc một public security page.

### 16.4. SaaS app chưa approved

Một OAuth app mới có quyền đọc full contact list có thể là shadow processor/recipient. Triage permission/data purpose, disable/restrict nếu cần, inventory app/token, owner/region/subprocessor và data copies đã sinh. Không chỉ thêm một record vào catalog để nâng tỷ lệ.

### 16.5. AI data assets và flows

AI pipeline có thể tạo:
- Prompt/input context.
- Retrieved documents/chunks.
- Embeddings/vector indexes.
- Model outputs/summaries.
- Feedback/evaluation datasets.
- Provider request logs.
- Training/fine-tune artifacts nếu có.
- Inference caches, tool-query results.

Mỗi thành phần có thể giữ source-linked data. Một model artifact có nguy cơ memorization nếu trained trên dữ liệu nhạy cảm; classification và evidence riêng, không coi “synthetic” hay “embedding” là đã anonymous.

### 16.6. Agent tool inventory

Một AI agent có tool đọc SQL/CRM/file storage bằng service account có thể tạo paths ngoài sơ đồ API chính. Inventory cần tool registrations, granted scopes, source data products, approval/purpose, output recipients, model endpoints và logs. Không coi prompt “chỉ đọc dữ liệu cần” là enforcement.

## 17. Freshness, last-seen và verification latency

### 17.1. Một record đúng năm ngoái có thể sai hôm nay

Coverage muốn có ý nghĩa phải gắn **last verified**. Asset có thể:
- Chuyển account/region.
- Thêm fields/columns.
- Thay owner.
- Bật new SaaS subprocessor.
- Tạo backup ngoài vault cũ.
- Đổi retention.
- Mất scanner permission.
- Mở export/public link.

### 17.2. Không đồng nhất last discovery và last verification

`last_seen_at` cho biết source từng thấy asset; `last_classified_at`/`last_owner_attested_at`/`last_retention_verified_at` có thể khác. Để PASS composite cần evidence còn hiệu lực theo từng criterion.

### 17.3. Freshness window do risk chọn

Ví dụ policy:
- Critical/restricted active assets: cần verify thường xuyên hơn.
- Internal/stable assets: kỳ dài hơn nếu đủ evidence.
- New schema fields: trigger ngay.
- Ephemeral test resources: event-driven registration.
- Vendor/subprocessor change: event-driven.
- Retired copies: theo retention/expiry milestones.

Không coi một mốc “7 ngày” là tiêu chuẩn chung; các ví dụ phải gắn policy version/owner.

### 17.4. Metric định nghĩa freshness

Với asset a, kiểm tra evidence `e` còn trong window \(F_k\):

\[
\mathrm{fresh}_k(a,t)=
1[\mathrm{verifiedAt}_k(a)\ge t-F_k]
\]

Khi không có `verifiedAt` hoặc source unavailable, `fresh=0` trong coverage PASS, đồng thời state giải thích là UNKNOWN/UNREACHABLE chứ không tự gán FAILED_CLASSIFICATION.

### 17.5. Stale detection không tự xóa record

Catalog record stale là remediation backlog. Không tự drop khỏi mẫu số và làm coverage tăng. Chỉ tombstone có evidence scope/lifecycle mới nên ảnh hưởng active population.

### 17.6. Timezone/event lag

Source scans dùng UTC/timestamps có timezone; kết quả scan về muộn có thể đại diện trạng thái T0 nhưng nhập catalog T1. Report nên phân biệt **observed_at, captured_at, evaluated_at** và không dùng giờ upload làm thời điểm xác minh thực.

## 18. Confidence, sampling và sai số của coverage

### 18.1. Khái niệm confidence

Một coverage value như 92% cần đi kèm:
- Universe reference quality.
- Source coverage/health.
- Scan reachability.
- Evidence criteria/freshness.
- Classification accuracy/false negatives.
- Missing/unknown external assets.
- Dedup/canonical identity quality.
- Sampling method nếu có.
- Relevant change/version.

Không nhất thiết tạo một confidence probability nếu chưa có mô hình đo chính thức; có thể dùng **evidence quality tiers**.

### 18.2. Tầng evidence đề xuất

| Level | Ý nghĩa | Ví dụ |
|---|---|---|
| **L0 UNVERIFIED** | Không có nguồn/bằng chứng đủ | Vendor copy được nói miệng |
| **L1 DECLARED** | Owner khai báo, chưa đối chiếu | Manually entered catalog |
| **L2 DISCOVERED** | Source nhận diện resource | Cloud API list result |
| **L3 CORROBORATED** | Có nguồn độc lập hoặc review | Cloud + IaC + owner |
| **L4 VERIFIED** | Có test/evidence đạt policy | Field label + retention + owner review |
| **L5 MONITORED** | Verification liên tục/health | Event-driven registration + controls |

Các levels là **schema giáo dục**, không là tiêu chuẩn chứng nhận. Một evidence L5 vẫn có coverage gaps nếu toàn bộ source registry bỏ sót shadow account.

### 18.3. Sampling bias

Một classifier quét 1% objects theo random sample có thể bỏ qua hiếm field cực kỳ nhạy cảm. Sample có thể hỗ trợ ước lượng về **defined population** nếu chọn mẫu, phân tầng, weighting và uncertainty hợp lệ, nhưng không cho phép kết luận “toàn bộ bucket không có PII”. Critical unknowns cần targeted scans/schema controls.

### 18.4. Sampling confidence intervals

Nếu có khảo sát xác suất thực sự trên population ổn định và sampling frame đáng tin, có thể ước lượng tỷ lệ với interval; nhưng **missing assets ngoài frame** gây coverage bias không được giải quyết bằng interval thống kê. Không đưa một “99% confidence” từ scanner vendor marketing vào report khi không có design/assumptions.

### 18.5. Classification false positives và false negatives

Một field bị scanner gắn PII nhầm làm metric `sensitive_classified` tăng nhưng precision có thể thấp. Một field chứa PII không được phát hiện làm coverage “tốt” giả. Nên đo:
- Label coverage.
- Review quality/confirmed labels.
- Sampled precision/recall theo ground truth controlled.
- Unknown/unsupported data types.
- Incident-driven detector update.

Không tự ghi label được scanner đưa ra là ground truth.

### 18.6. Metric đạt 100% trong scope có thể vẫn đáng tin — nếu mô tả đúng

Có thể nói: **“100% of the 40 named production DB instances in the approved cloud account were registered and verified within the last 24 hours.”** Không nên nói: **“100% of all company data is cataloged”**, trừ khi có cơ sở bao quát toàn bộ (thường rất khó).

## 19. Data model cho inventory snapshots và evidence

### 19.1. Schema logic

```text
AssetIdentity
  asset_ref
  asset_type
  environment_ref
  account_ref
  region_ref
  canonical_resource_ref
  parent_asset_ref
  lifecycle_state

AssetEvidence
  evidence_ref
  asset_ref
  source_ref
  criterion
  status
  evaluated_at
  observed_at
  policy_version
  scope_ref
  measurement_quality

CoverageSnapshot
  snapshot_ref
  scope_ref
  timestamp_utc
  definition_version
  universe_population_ref
  eligible_count
  pass_count
  fail_count
  unknown_count
  unscannable_count
  stale_count
  exclusion_count
  source_health_ref

GapCase
  gap_ref
  asset_ref
  criterion
  reason
  severity
  owner
  due_at
  evidence_ref
  remediation_state
```

### 19.2. Vì sao cần canonical ID và alias table?

Cùng resource được gọi `db-prod-1` trong CMDB, cloud ARN trong API và `orders_prod` trong BI. Lưu normalized ref + aliases/provenance để dedup mà không làm mất hướng đi tìm asset. Alias collision cần review khi một tên bị tái sử dụng.

### 19.3. Snapshot bất biến theo thời điểm

Coverage historical report phải giữ:
- Population gồm những asset nào.
- Which criteria/versions.
- Evidence states as-of timestamp.
- Source health and missing sources.
- Exclusions/overrides.
- Numerator/denominator and warnings.

Không chạy lại query trên catalog hiện tại rồi gọi đó là coverage của tháng trước nếu records đã đổi.

### 19.4. Evidence tối thiểu hóa

Không lưu raw PII sample chỉ để chứng minh label. Có thể lưu signed metadata finding ref, scan job, schema version và restricted evidence vault link. Metadata resource paths có thể chứa customer names/secrets, cần sanitize hoặc opaque IDs.

### 19.5. Evidence confidence/authority

Nguồn owner self-attestation và nguồn scanner tự động có độ tin cậy khác nhau cho từng criterion; policy định nghĩa evidence acceptance. Không để owner đánh dấu PASS cho mọi criterion nếu kiểm tra cần technical proof.

### 19.6. Consistency và state conflicts

Nếu cloud API báo resource đã deleted, backup registry nói vẫn có restore copy và catalog nói ACTIVE, **không chọn tùy tiện một trạng thái**. Dùng conflict case với source timestamps/versions và data lifecycle owner, tách active source khỏi retained copy.

## 20. PostgreSQL: mô hình dữ liệu và công thức tính cơ bản

### 20.1. DDL minh họa trong môi trường cô lập

```sql
-- Illustrative inventory metrics schema.
-- Review migrations, keys, IAM, indices and data-retention
-- before use; do not run destructive setup in production.
CREATE TABLE inventory_assets (
    asset_ref text PRIMARY KEY,
    scope_ref text NOT NULL,
    asset_type text NOT NULL,
    environment_ref text NOT NULL,
    canonical_resource_ref text NOT NULL,
    lifecycle_state text NOT NULL,
    eligible_in_snapshot boolean NOT NULL DEFAULT true
);

CREATE TABLE inventory_criterion_evidence (
    asset_ref text NOT NULL REFERENCES inventory_assets(asset_ref),
    criterion text NOT NULL,
    evidence_state text NOT NULL,
    verified_at timestamptz,
    evidence_ref text NOT NULL,
    policy_version text NOT NULL,
    PRIMARY KEY (asset_ref, criterion)
);

CREATE TABLE inventory_scope_snapshots (
    snapshot_ref text PRIMARY KEY,
    scope_ref text NOT NULL,
    captured_at timestamptz NOT NULL,
    definition_version text NOT NULL,
    population_source_ref text NOT NULL
);
```

Trong production nên lưu **historical evidence versions/immutable snapshots** thay vì bảng current-only như minh họa; tránh ghi đè `verified_at` làm mất audit trail.

### 20.2. SQL coverage tránh double-count

```sql
-- :scope_ref and :as_of must come from trusted reporting context.
-- This query measures a *named* eligible population; it does
-- not establish that all organizational assets are discovered.
SELECT
    COUNT(*) AS eligible_count,
    COUNT(*) FILTER (
      WHERE ev.evidence_state = 'PASS'
        AND ev.verified_at IS NOT NULL
        AND ev.verified_at <= :as_of
        AND ev.verified_at >= :minimum_fresh_at
    ) AS verified_count,
    CASE
      WHEN COUNT(*) = 0 THEN NULL
      ELSE ROUND(
        100.0 * COUNT(*) FILTER (
          WHERE ev.evidence_state = 'PASS'
            AND ev.verified_at IS NOT NULL
            AND ev.verified_at <= :as_of
            AND ev.verified_at >= :minimum_fresh_at
        ) / COUNT(*), 2
      )
    END AS inventory_criterion_coverage_pct
FROM inventory_assets a
LEFT JOIN inventory_criterion_evidence ev
  ON ev.asset_ref = a.asset_ref
 AND ev.criterion = :criterion
WHERE a.scope_ref = :scope_ref
  AND a.eligible_in_snapshot = true;
```

**Giới hạn:** Vì `inventory_assets` chứa current assets, câu này **không đủ** để báo một historical as-of snapshot đúng khi assets/evidence đã thay đổi; hãy dùng snapshot membership và versioned evidence trong hệ thật. `:minimum_fresh_at` phải lấy từ criterion-specific policy, không hardcode chung cho mọi loại tài sản.

### 20.3. Vì sao LEFT JOIN?

Nếu asset chưa có evidence row, INNER JOIN sẽ bỏ nó khỏi mẫu số và làm coverage tăng giả. `LEFT JOIN` giữ asset trong eligible universe; unmatched evidence không đạt PASS.

### 20.4. Vì sao không join nhiều evidence rows trực tiếp?

Một asset có owner/class/retention evidence có thể tạo **join multiplication** khi ghép nhiều bảng. Trước khi tính coverage phải dedup/normalize hoặc dùng `EXISTS` per criterion. Count asset canonical IDs, không count raw scan event rows.

### 20.5. Empty denominator

Nếu `COUNT(*)=0`, kết quả `coverage_pct=NULL` (N/A) và cần reason state. Không hiển thị 100 hoặc 0 tùy tiện khi missing inventory source có thể là nguyên nhân.

### 20.6. Audit/source quality không nằm trong SQL này

Ngay cả SQL chính xác trên rows hiện có cũng không bảo đảm scope population đầy đủ hoặc scanner healthy. Report phải join riêng **population source evidence, scan coverage và exclusions**.

## 21. SQL reconciliation nhiều nguồn và gap classification

### 21.1. Tách expected population và discovery results

Để đối chiếu inventory, cần có **hai (hoặc hơn) nguồn** với keys đã canonicalize. Ví dụ logic SQL:

```sql
-- Illustrative normalized relations. Not complete DDL.
WITH expected AS (
    SELECT DISTINCT canonical_asset_ref
    FROM approved_resource_registry
    WHERE scope_ref = :scope_ref
      AND active_at_snapshot = true
),
discovered AS (
    SELECT DISTINCT canonical_asset_ref
    FROM trusted_discovery_observations
    WHERE scope_ref = :scope_ref
      AND scan_ref = :scan_ref
      AND observation_state = 'OBSERVED'
),
catalogued AS (
    SELECT DISTINCT canonical_asset_ref
    FROM approved_asset_catalog
    WHERE scope_ref = :scope_ref
      AND catalogue_state = 'REGISTERED'
),
population AS (
    SELECT canonical_asset_ref FROM expected
    UNION
    SELECT canonical_asset_ref FROM discovered
    UNION
    SELECT canonical_asset_ref FROM catalogued
)
SELECT
    p.canonical_asset_ref,
    (e.canonical_asset_ref IS NOT NULL) AS in_expected,
    (d.canonical_asset_ref IS NOT NULL) AS in_discovery,
    (c.canonical_asset_ref IS NOT NULL) AS in_catalog,
    CASE
      WHEN e.canonical_asset_ref IS NOT NULL
       AND d.canonical_asset_ref IS NULL
        THEN 'EXPECTED_NOT_OBSERVED'
      WHEN d.canonical_asset_ref IS NOT NULL
       AND c.canonical_asset_ref IS NULL
        THEN 'DISCOVERED_UNREGISTERED'
      WHEN c.canonical_asset_ref IS NOT NULL
       AND e.canonical_asset_ref IS NULL
       AND d.canonical_asset_ref IS NULL
        THEN 'CATALOG_ORPHAN_OR_STALE'
      ELSE 'RECONCILED_OR_REVIEW'
    END AS gap_class
FROM population p
LEFT JOIN expected e USING (canonical_asset_ref)
LEFT JOIN discovered d USING (canonical_asset_ref)
LEFT JOIN catalogued c USING (canonical_asset_ref);
```

Đây là **reconciliation của những gì các nguồn đã nhìn thấy**. Nếu nguồn Expected và Discovery đều cùng mất một cloud account, row tương ứng không xuất hiện, không thể coi là “không có shadow data”.

### 21.2. Mối quan hệ cardinality

`UNION` loại duplicate canonical refs; nó không sửa được **false merge** nếu canonical identity mapping sai. Một resource tồn tại ở hai account với cùng display name phải có hai canonical keys. Khi merge/split IDs, coverage snapshot cần có mapping change record.

### 21.3. Không auto xóa orphan

Catalog có row cũ nhưng scanner hiện không thấy có thể do:
- Resource đã được xóa thật.
- Scanner mất quyền.
- Account/region bị thiếu.
- Temporary permission error.
- Asset được rename/move.
- Alias conflict.
- Network/API outage.

`CATALOG_ORPHAN_OR_STALE` là **review case**, không phải lệnh xóa danh mục.

### 21.4. Coverage matrix per source

```text
Cloud organization registry:   HEALTHY, accounts 10/10 confirmed
Resource discovery:            PARTIAL, accounts 9/10 scanned
Database catalog introspection: HEALTHY, 43/43 known instances
SaaS registry:                PARTIAL, 2 procurement sources missing
Backup inventory:             HEALTHY for registered vaults
Endpoint local copies:        NOT_INSTRUMENTED in declared scope
Vendor internal backup copies: UNVERIFIED
```

Các con số hoàn toàn giả định để minh họa cách công bố evidence. Khi một source missing, nên **giữ flagged gap** thay vì giảm mẫu số cho các resources nó không scan được.

### 21.5. Data-class slice

Một count breakdown hữu ích:
- Restricted in-scope assets PASS/FAIL/UNKNOWN.
- Personal-data assets PASS/FAIL/UNKNOWN.
- Unknown-class assets (risk unknown, không tự low).
- Public/internal assets PASS/FAIL/UNKNOWN.
- Multi-class assets có label conflicts.

Không gắn một asset chỉ vào level cao nhất rồi mất thông tin field-level classification khi dùng cho downstream decisions.

### 21.6. SQL permissions của reporting

Inventory SQL thường chứa account IDs, asset paths, cloud resources và data processors, có thể tiết lộ attack surface. Reporting DB role phải có read access scoped, tránh đưa credentials/object locations có bearer tokens vào materialized views.

## 22. Java: tính coverage có kiểu dữ liệu và trạng thái rõ

### 22.1. Không dùng boolean covered duy nhất

Trong Java 17+, có thể mô hình hóa các states:

```java
enum CoverageState {
    PASS,
    FAIL,
    UNKNOWN,
    UNSCANNABLE,
    STALE
}

record AssetCriterionResult(
    String assetRef,
    String criterionRef,
    CoverageState state,
    String evidenceRef
) {}

record CoverageReport(
    long eligible,
    long passed,
    long failed,
    long unknown,
    long unscannable,
    long stale,
    java.math.BigDecimal percentage,
    String populationRef,
    String definitionVersion
) {}
```

`UNKNOWN` và `UNSCANNABLE` không góp vào tử số PASS, nhưng phải xuất hiện trong quality report.

### 22.2. Tính tỷ lệ và xử lý zero

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Collection;

final class InventoryCoverageCalculator {

    CoverageReport calculate(
        Collection<AssetCriterionResult> onePerEligibleAsset,
        String populationRef,
        String definitionVersion
    ) {
        // Caller must already validate:
        // - only in-scope eligible canonical assets;
        // - exactly one state per asset per criterion;
        // - no duplicated aliases;
        // - evidence freshness as-of the report time.
        long eligible = onePerEligibleAsset.size();
        long passed = count(onePerEligibleAsset, CoverageState.PASS);
        long failed = count(onePerEligibleAsset, CoverageState.FAIL);
        long unknown = count(onePerEligibleAsset, CoverageState.UNKNOWN);
        long unscannable = count(
            onePerEligibleAsset, CoverageState.UNSCANNABLE);
        long stale = count(onePerEligibleAsset, CoverageState.STALE);

        BigDecimal percentage = eligible == 0 ? null
            : BigDecimal.valueOf(passed)
                .multiply(BigDecimal.valueOf(100))
                .divide(
                    BigDecimal.valueOf(eligible),
                    2,
                    RoundingMode.HALF_UP
                );

        return new CoverageReport(
            eligible, passed, failed, unknown, unscannable,
            stale, percentage, populationRef, definitionVersion);
    }

    private long count(
        Collection<AssetCriterionResult> input,
        CoverageState state
    ) {
        return input.stream().filter(x -> x.state() == state).count();
    }
}
```

Đây là **ví dụ học tập**, không bảo đảm compiling nếu ghép với domain model khác mà không điều chỉnh package/import. Quan trọng nhất là **canonical population membership được quyết định trước phép tính**. `eligible==0` trả `null/N/A`, không tuyên 100%.

### 22.3. Java record input cần invariant

Nếu `onePerEligibleAsset` chứa hai rows cho cùng asset, `eligible` bị phồng. Code production cần validate set uniqueness by `assetRef+criterionRef`, ensure states disjoint, cross-check `counts sum = eligible` và reject unrecognized enum/criteria. Điều này tốt hơn “dedup âm thầm” khiến lỗi nguồn không được nhìn thấy.

### 22.4. Risk-weighted BigDecimal

Để tính weighted coverage:
- Trọng số lấy từ approved classification/risk policy.
- Group theo một canonical asset duy nhất.
- `weight > 0` và numeric precision.
- Denominator = sum weights of eligible assets.
- PASS numerator = sum weights of PASS.
- Zero denominator → N/A.
- Báo kèm nonweighted counts và uncovered critical assets.

Không dùng người viết dashboard tự điều chỉnh trọng số để làm KPI xanh hơn.

### 22.5. Composite coverage

Tạo mapping `assetRef → criterion state map`, pass nếu **tất cả mandatory criteria** đều PASS và current. Nếu thiếu criterion row, mặc định `UNKNOWN`. Không lấy trung bình `(owner+class+retention)/3` thay cho intersection.

### 22.6. Java test cases tối thiểu

```java
// JUnit 5-style illustrative assertions.
@Test
void unknownAndStaleStayInDenominator() {
    var items = List.of(
        new AssetCriterionResult("A", "CLASS", CoverageState.PASS, "EV1"),
        new AssetCriterionResult("B", "CLASS", CoverageState.UNKNOWN, "EV2"),
        new AssetCriterionResult("C", "CLASS", CoverageState.STALE, "EV3"),
        new AssetCriterionResult("D", "CLASS", CoverageState.FAIL, "EV4")
    );

    CoverageReport report = new InventoryCoverageCalculator()
        .calculate(items, "SCOPE-TEST-01", "METRIC-V3");

    assertEquals(4, report.eligible());
    assertEquals(1, report.passed());
    assertEquals(new BigDecimal("25.00"), report.percentage());
}
```

Cần import `List`, `BigDecimal`, `Test` và assertions của JUnit 5 trong test module thật. Test này **không** chứng minh universe đã phát hiện hết; nó chỉ kiểm tra phép tính trên input xác định.

## 23. YAML: metric contract, source health và approval

### 23.1. Metric definition mẫu

```yaml
metric_ref: INVENTORY_VERIFIED_CLASSIFICATION_V3
metric_family: INVENTORY_COVERAGE
version: 3
status: illustrative_only

scope:
  service_ref: shipping_platform
  environments: [production]
  locations: [approved_account_region_set]
  eligible_asset_types:
    - database_table
    - object_dataset
    - event_topic
    - data_product
  population_ref: RECONCILED_ASSET_POPULATION_V5
  excluded_asset_classes:
    - ref: ephemeral_test_objects
      exclusion_policy_ref: approved_parent_workflow_inventory

units:
  counted_entity: canonical_asset_ref
  numerator: assets_with_current_verified_classification
  denominator: eligible_reconciled_canonical_assets
  unknown_handling: IN_DENOMINATOR_NOT_IN_NUMERATOR
  zero_denominator: NOT_APPLICABLE_WITH_REASON
  duplicate_handling: ALIAS_RECONCILIATION_REQUIRED

evidence:
  accepted_sources:
    - data_catalog_validation
    - schema_introspection_with_owner_review
  verification_max_age: policy_defined
  scanner_unavailable: UNVERIFIED
  label_conflict: FAIL_REVIEW_REQUIRED
  unknown_data_class: NOT_PASS
  source_health_required: true

reporting:
  slices:
    - environment
    - data_class
    - asset_type
    - accountable_owner
    - processing_region
    - source_quality
  show_unscannable_and_stale: true
  show_newly_discovered_shadow_assets: true
  forbid_global_100_percent_claim_without_scope: true

governance:
  metric_owner_ref: security_data_governance
  approver_ref: data_protection_owner
  policy_change_audit: required
  next_review: policy_defined
```

Đây **không phải native YAML** của một product/monitoring vendor. Cần triển khai parser/schema validation, integration connectors và runtime policies. Một YAML đẹp không tự làm scanner hoạt động.

### 23.2. Dashboard query là một versioned artifact

Ghi:
- Query/code version.
- Population ref and snapshot.
- Criteria/freshness rules.
- Sources used and health.
- Last successful refresh.
- Intended audience/privacy tier.

Nếu dashboard tự kéo live catalog nhưng reference population snapshot chưa update, numerator/denominator có thể lệch thời điểm.

### 23.3. Metric contract change

Thêm `AI prompts` vào eligible asset types làm coverage giảm; đó có thể là **tiến bộ về visibility**, không phải chất lượng đội team đột nhiên kém. Báo change reason, new universe và comparable cohort.

### 23.4. Không ghi bí mật trong config

Đừng để YAML metric policy chứa database password, bearer token, signed scan URL hoặc raw matched PII. Dùng references tới credential management, restricted evidence và provider SDK config.

### 23.5. Phân biệt metrics công khai và nội bộ

Risk-weighted uncovered asset count, external endpoints, named cloud accounts và missing scan credentials là thông tin nhạy cảm đối với an ninh. Public-facing dashboard có thể chỉ hiển thị aggregate được duyệt; remediation backlog có IAM riêng.

## 24. Dashboard: hiển thị đúng hơn một “% coverage” duy nhất

### 24.1. Bộ số liệu tối thiểu

Một dashboard đáng tin gồm:
1. **Scope** và population snapshot (vùng, môi trường, thời điểm, định nghĩa).
2. **Registered coverage**.
3. **Verified classification coverage**.
4. **Ownership, purpose, retention coverage**.
5. **Fully governed coverage**.
6. **Scannability, unknown, stale, source-unavailable**.
7. **New/discovered-shadow assets**.
8. **Critical/restricted uncovered**.
9. **Flow/copy/SaaS coverage** theo nhóm.
10. **Aging remediation backlog** và trend.
11. **Change in numerator and denominator** từ kỳ trước.
12. **Confidence/coverage limitations**.

### 24.2. Ví dụ dashboard giả lập

| Slice | Eligible known | PASS | UNKNOWN / UNSCANNABLE / STALE | Coverage PASS | Ghi chú |
|---|---:|---:|---:|---:|---|
| Production DB tables | 100 | 90 | 4 / 2 / 4 | 90% | All 3 accounts verified |
| Object datasets | 80 | 56 | 10 / 8 / 6 | 70% | New bucket inventory incomplete |
| SaaS applications | 20 | 10 | 6 / 2 / 2 | 50% | Procurement source partial |
| Backup sets | 30 | 18 | 5 / 4 / 3 | 60% | Cross-region review pending |
| Analytics data products | 40 | 30 | 6 / 0 / 4 | 75% | AI connector discovery ongoing |

**Số liệu giả định**, chỉ dùng minh họa. Các rows có thể gồm **đơn vị khác nhau**, không cộng thẳng để tuyên global asset coverage. Cột remaining ở đây chỉ gộp ba loại tình trạng; nếu có FAIL riêng phải thêm vào để tổng state counts chính xác.

### 24.3. Bắt buộc có badge/report về reference completeness

Không phải badge màu trang trí; trong báo cáo chuyên môn, đặt một trường rõ ràng như `population_assurance=PARTIAL` hoặc `source_quality=UNVERIFIED`. Người đọc không được lầm 90% của known DB tables thành 90% toàn bộ dữ liệu công ty.

### 24.4. Drill-down theo owner và criticality

Hiển thị:
- Critical assets missing owner/class/retention.
- New unknown destinations.
- Data products with unclassified fields.
- Backups without restore/deletion policy.
- SaaS apps without role review.
- Source failures.
- Gaps past SLA and repeated offenders.

Đừng đưa raw customer names/secret filenames vào dashboard để minh họa.

### 24.5. Waterfall của thay đổi

Một coverage score tháng này có thể được phân tích:

```text
Last month eligible:   100
+ Newly discovered:    20
- Verified retirements: 5
This month eligible:   115

Last month PASS:        75
+ Remediated to PASS:  18
- Became stale:        3
- Retired PASS:        2
This month PASS:        88

Rate: old 75/100 = 75%
      new 88/115 ≈ 76.5%
```

Trong ví dụ, **tử và mẫu di chuyển khác nhau**. Đây là số minh họa; ở hệ thật cần movement accounting đầy đủ cho failed/unknown/stale cases.

### 24.6. Macro vs micro và comparability

Nếu cần chỉ số tổng hợp, ghi rõ:
- Có cùng unit hay không.
- Cách weighted.
- Aggregation by disjoint partitions hay overlap.
- Mẫu số tương thích giữa các kỳ.
- Hidden high-risk gaps hiển thị riêng.

Không đưa avg 5 loại coverage với denominator khác nhau thành “enterprise coverage” không giải thích.

## 25. Risk-weighted coverage và SLA remediation

### 25.1. Vì sao criticality cần được ưu tiên?

Một restricted multi-tenant data lake chứa contacts/payment data thiếu classification có thể nguy hiểm hơn 100 public demo datasets. Coverage theo raw count vẫn hữu ích cho tiến độ, nhưng cần **risk-based queue**.

### 25.2. Risk weighting minh bạch

Một policy nội bộ có thể tính weights từ:
- Sensitivity/classification.
- Subject counts (sử dụng bands, không raw subject IDs).
- Criticality, external recipients.
- Access exposure/privileged paths.
- Location/cross-border complexity.
- Retention/deletion obligations.
- Incident history and unknown copies.

Giá trị phải approved, versioned và review tránh thao túng; không dùng biến hành vi khó kiểm chứng làm certainty giả.

### 25.3. Rủi ro của weights

Nếu classification UNKNOWN bị gán weight thấp, metric risk-weighted sẽ tự đẹp khi thiếu inventory. Rule nên **conservative default** cho unknown high-impact environments hoặc báo unknown weight separately; không đồng nhất unknown = public.

### 25.4. Dùng hai metric song song

- **Asset-count coverage**: dễ giải thích tiến độ.
- **Risk-weighted verified coverage**: phản ánh ưu tiên rủi ro.

Kèm **critical uncovered count** bắt buộc; weighted 99% vẫn không phải “pass” nếu một asset rất nhạy cảm chưa có owner/retention.

### 25.5. Remediation SLAs

Không đưa một SLA universal cho mọi asset. Có thể có policy-based targets theo:
- Restricted production newly discovered.
- Unknown SaaS access to PII.
- Unscannable backup with open cross-account share.
- Low-risk internal nonpersonal dataset.
- Ephemeral test output with expired TTL.

Theo dõi **age since discovery**, **time-to-first-owner**, **time-to-verified**, **overdue gaps**; nếu actor cố không discover để tránh SLA thì phải có source coverage KPI.

### 25.6. Escalation và risk acceptance

Một asset không scan được vì vendor internal restrictions có thể cần compensating controls/assurances và owner-signed exception; không đổi thành `PASS` nếu evidence chưa đạt. Status `EXCEPTION_ACCEPTED` là loại riêng, hạn và review.

## 26. Governance của ownership và remediation backlog

### 26.1. Gap case không chỉ là một ticket đóng/mở

Một gap nên lưu:
- Canonical asset ref và risk tier.
- Scope/source detection timestamp.
- Missing criterion and evidence quality.
- Business/data owner and technical custodian.
- Remediation action and due date.
- Dependencies/blocked source.
- Status transitions and comments.
- Review and verification by qualified source.
- Copy/retention/incident follow-up.

### 26.2. Tách các dạng công việc

| Gap type | Công việc phù hợp |
|---|---|
| Undiscovered expected asset | Restore scanner permissions, examine source registry |
| Discovered not catalogued | Canonical registration and owner |
| Unknown classification | Schema/field review or safe scan |
| Orphan owner | Ownership confirmation/escalation |
| Purpose missing | Business/legal/data owner review |
| Retention undefined | Policy mapping and enforcement check |
| Flow unknown | Producer/consumer/recipient data map |
| Copy not governed | Backup/vendor/retention inventory |
| Evidence stale | Revalidate current config, not only refresh date |
| Unscannable | Document blocker, compensating verification |
| Conflict | Reconcile contradictory source evidence |
| Out-of-scope claim | Require approved exclusion criteria |

### 26.3. Closing một ticket phải đổi evidence

Không lấy `ticket_state=CLOSED` làm `inventory_criterion=PASS`. Chỉ PASS khi asset record/evidence được cập nhật và readback/verification thực tế đạt. Nếu issue đóng “won't fix”, báo exception/unknown chứ không nâng coverage.

### 26.4. Quality of ownership

Owner có thể được assign trên giấy nhưng không có quyền thay policy hoặc xác minh data class. Ghi escalation route và quyền của từng reviewer. Tránh auto-assignment vào shared “platform-team” cho mọi asset không rõ purpose.

### 26.5. Feedback vào preventive controls

Nếu nhiều shadow buckets do manual IaC bypass, sửa provisioning workflow để bắt buộc:
- Resource registration.
- Owner/purpose/class tags.
- Storage region/retention defaults.
- Access policies.
- Event emission/catalog webhook.
- Expiry/cleanup for temp datasets.

Metrics không chỉ đo dọn backlog, mà còn giúp **giảm tốc độ tạo gap mới**.

### 26.6. Chống metric gaming

- Không làm coverage tăng bằng cách xóa unknown assets khỏi scope.
- Không auto PASS qua self-attestation unsupported.
- Không đổi unit từ column→table mà không version.
- Không tạo 100 fake small assets để kéo trung bình.
- Không gộp multiple roles/owners mà thiếu accountability.
- Không stop scan để tránh bad findings.
- Không coi security exception là verified implementation.
- Không refresh timestamps mà không kiểm tra actual state.

## 27. Instrumentation coverage: scanner health và observability

### 27.1. Đo chính công cụ đo

Một inventory metric muốn đáng tin phải biết **nguồn liệu có hoạt động hay không**:
- Discovery scan success/failure.
- Resource listing permissions.
- Accounts/regions expected vs reached.
- Last scan time and lag.
- API pagination/truncation.
- Schemas/objects unsupported.
- Rate limits/timeouts.
- Repeated event duplicates.
- Source registry version.
- Data contract changes.
- Reconciliation failures.
- Evidence expiry.
- Dashboard refresh errors.

### 27.2. Instrumentation numerator/denominator

```text
Known cloud accounts in scope:   12
Accounts with healthy scanner:  10
Accounts unable to scan:         2
Instrumented account coverage:  10/12 = 83.3%

Datasets discovered in scanned accounts: 530
Datasets that exist in unscannable accounts: UNKNOWN
Global dataset inventory coverage: NOT_ESTABLISHED
```

Không lấy 530 datasets như mẫu số toàn công ty rồi báo 100% catalog.

### 27.3. Health alert không chỉ khi scanner không chạy

Scanner có thể trả HTTP 200 nhưng API pagination chỉ đọc page đầu, permissions không gồm region mới hoặc response bị lọc. Test **expected resource canaries, next-page traversal, account mapping và schema coverage**, không chỉ uptime.

### 27.4. Detector silent failure

Một kết nối đã hết quyền có thể vẫn có cached data, nên dashboard trông bình thường. So `last_observed_at` với expected scan cadence và raise coverage degradation; không gọi không có new changes là "all up to date".

### 27.5. Sampling scope

Nếu chỉ scan object metadata cho 10% files, report **metadata resource coverage** và **content-inspection sample quality** riêng. Đừng gộp “đã có key của object” với “đã kiểm tra sensitive content”.

### 27.6. Sensitive canaries

Có thể dùng **synthetic test datasets** với known schema/classification để verify scanner coverage; không tạo real PII/secret canaries hay đẩy fake tokens tới production recipients. Canaries có hạn và không thay assessment trên real dynamic content.

## 28. Metrics phải gắn với các quyết định nghiệp vụ

### 28.1. Tại sao đo coverage?

Để trả lời:
- Tài sản nào chưa có owner?
- Data class nào chưa được xác định?
- Có luồng đưa dữ liệu đến vendor ngoài scope không?
- Dữ liệu nào không có retention/deletion rule?
- AI/test/logging tạo copies mới ở đâu?
- Cloud accounts nào không scan được?
- Policy changes tạo new blind spot?
- Nên ưu tiên remediation theo rủi ro ở đâu?

### 28.2. Metrics là chỉ số hành động

Một metric không có owner/action/exception process sẽ trở thành dashboard chỉ để trình bày. Mỗi gap phải map tới **việc cụ thể**:
- Assign owner.
- Classify field.
- Restrict share.
- Register processor.
- Apply retention.
- Restore scanner.
- Verify deletion.
- Quarantine unsafe copy.
- Change deployment gate.

### 28.3. Không đo asset vì dễ đo mà bỏ data product

Hệ thống có thể có 1000 cloud objects nhưng chỉ 4 data products mang PII ngoài scope. Đếm objects có thể gây nhiễu và che risk. Chọn unit phù hợp với policy decisions và vẫn có descendant visibility.

### 28.4. Trends cần giải thích denominator movement

Nếu coverage từ 80% về 70% sau khi onboard SaaS registry mới, đây có thể là **discovery tiến bộ**. Báo count assets newly exposed to governance và plan remediation thay vì chỉ phạt team vì KPI giảm.

### 28.5. Leading vs lagging metrics

- **Leading:** % new data products passed pre-release registration; % resource creation with owner tags; % schema additions with classification review; % new connectors approved before use.
- **Lagging:** % existing assets verified; unknown/overdue gaps; shadow discoveries; incident-derived missing copies.

Cả hai cần; leading gates giảm xuất hiện gap, lagging cho biết tồn tại hiện tại.

### 28.6. Không thay audit/compliance decisions

Inventory coverage cao không quyết định data minimization/consent/legal basis đúng; đó là các controls khác. Reporting nên liên kết metrics để support decisions, không tự tuyên tuân thủ mọi quy định.

## 29. Privacy, security và retention của chính inventory

### 29.1. Asset metadata có thể nhạy cảm

Inventory có thể chứa:
- Internal database names/hosts.
- Cloud account/project IDs.
- Bucket paths có tên khách.
- Processors, regions, system owners.
- Schema fields `health_condition`, `salary`.
- Data classification/incident gaps.
- Access roles/KMS relationships.
- Vendor identities and contract refs.
- Historical deletion evidence.

Tài liệu này có thể **tiết lộ attack surface** ngay cả khi không chứa raw customer rows.

### 29.2. Data minimization trong catalog

Ưu tiên:
- Opaque asset refs.
- Bounded classification categories.
- Parent product/field schemas.
- Safe counts/risk bands.
- Evidence pointers thay raw matches.
- Credentials quản lý ở secret store.
- Classification/region on registry, not customer contact values.

### 29.3. Access control and audit-of-audit

Một engineer có thể cần xem inventory của service mình, SOC thấy risk gaps, privacy owner thấy processor flows; không nhất thiết tất cả có quyền xem mọi asset paths. IAM/RBAC/ABAC, row-level controls cho multi-team/tenant scopes, audit read/export của inventory.

### 29.4. Scanner permissions

Để lấy metadata, scanner có thể dùng privileges rộng và trở thành security risk. Dùng read-only discovery scopes khi khả thi, không cấp `SELECT *` raw production mọi bảng nếu schema metadata đủ; tách content classification scanner và metadata scanner identities.

### 29.5. Retention của historical inventories

Historical snapshots phục vụ audit/trend nhưng có thể chứa hạ tầng cũ/owner identities. Có bounded retention/hold, access restriction và xử lý deletions/corrections khi áp dụng; không cần lưu raw personal data dài vô hạn để so coverage trend.

### 29.6. External dashboards và SaaS processors

Nếu gửi inventory data tới BI/SIEM/SaaS, đó là **data sharing flow** mới. Xem classification, minimization, region/recipient/subprocessors và access controls. Không public CSV full asset paths có quyền nhạy cảm.

## 30. Incident response khi discovery phát hiện tài sản đáng ngờ

### 30.1. Trigger

- Một object bucket chứa PII không có owner.
- External SaaS OAuth grant có quyền đọc customer contacts.
- Test environment có production-derived dump.
- AI prompt files hoặc vector DB không có inventory.
- Backup snapshot trong region/account chưa duyệt.
- Logs chứa secrets/PII thô.
- Một cloud account không được scanner bao phủ lâu.
- Một data export file quá retention.
- Classification conflict làm restricted field xuất với label thấp.
- App đã xóa source nhưng vendor cache/copy còn.

### 30.2. Discovery finding vs confirmed incident

Phát hiện “bucket chưa đăng ký” không tự chứng minh data breach; phát hiện “public bucket chứa restricted sample” cần triage/contain phù hợp. Ghi trạng thái:
- `NEW_UNREGISTERED_ASSET`.
- `SENSITIVE_CONTENT_SUSPECTED`.
- `SOURCE_VALIDATION_REQUIRED`.
- `UNAPPROVED_RECIPIENT_POSSIBLE`.
- `EXPOSURE_CONFIRMED_IN_SCOPE`.
- `INCIDENT_REVIEW_REQUIRED`.
- `REMEDIATION_VERIFIED`.
- `UNKNOWN_COPIES`.

### 30.3. Quy trình tám bước

1. **Triage:** Nguồn discovery, asset identity, class, owner, location, timestamp, false positives.
2. **Protect:** Ngăn new exposure/exports, quarantine hoặc hạn quyền theo approved response; không auto xóa evidence/DR snapshot cần giữ.
3. **Determine source:** Producer/workflow, purpose, tenant, recipients và lifecycle.
4. **Scope copies:** Replicas, logs, backups, CI/test, SaaS/AI/model, downloads.
5. **Review obligations:** Security/privacy/legal/data owner quyết định trách nhiệm theo context.
6. **Remediate:** Register/classify/assign owner, fix access/retention, delete/migrate khi hợp lệ.
7. **Prevent recurrence:** Provisioning/CI/connector controls và synthetic regressions.
8. **Verify/close:** Per-target evidence, gap state, owner, remaining unknowns và timeline.

### 30.4. Sơ đồ

```mermaid
flowchart TD
    A[New inventory/discovery gap] --> B[Verify source quality and identity]
    B --> C{Sensitive or unapproved sharing?}
    C -->|Unknown| D[Restricted triage and evidence review]
    C -->|Yes| E[Contain access and assess incident]
    C -->|No| F[Register/assign/classify as appropriate]
    D --> E
    D --> F
    E --> G[Map active resources, flows and copies]
    F --> G
    G --> H[Correct ownership/purpose/retention/access]
    H --> I[Re-run verification and copy lifecycle checks]
    I --> J[Update coverage and record unknowns]
```

### 30.5. Không tái nhân bản sensitive content trong ticket

Khi scanner tìm thấy PII, chỉ phát **finding ref, data class, source asset, risk tier, owner, evidence vault ref** vào workflow; raw snippet nếu bắt buộc phải lưu ở controlled store với IAM/TTL, không paste vào Slack/email.

### 30.6. Metric movement không phải containment proof

Coverage tăng từ 60% lên 80% sau khi đăng ký một shadow bucket không chứng minh public read đã bị chặn hoặc files đã xóa. Kiểm tra access/remediation outcomes trong kênh riêng, không dùng PASS inventory thay confirmed incident closure.

## 31. Risk register: 60 kịch bản làm sai hoặc giảm Inventory coverage

**Các kịch bản dưới đây là giả định cho mục đích đào tạo**, không phải findings trên hệ thống thực. Mỗi mục nên được xác nhận bằng evidence, gắn owner, severity theo context, remediation và review time.

### 31.1. Universe, denominator và canonical identity

| ID | Rủi ro | Nguyên nhân | Kiểm soát cần xác minh |
|---|---|---|---|
| **INV-R01** | Catalog có 80 assets/80 classified rồi báo 100% toàn công ty | Denominator = catalog | Independent reference population |
| **INV-R02** | Một account mới không được tính vào scope | Account registry stale | Reconcile organization accounts |
| **INV-R03** | Một region không được scanner quét | Region allowlist thiếu | Account×region health |
| **INV-R04** | SaaS không thuộc cloud account vẫn chứa PII | Only-cloud discovery | Procurement/SSO/OAuth/egress sources |
| **INV-R05** | Một resource được đếm bốn lần | Aliases từ scanner/IaC/catalog | Canonical identity dedup |
| **INV-R06** | Hai resources khác account bị merge do cùng tên | Display name as key | Provider immutable resource identity |
| **INV-R07** | Asset retired bị xóa khỏi universe khi backup còn | Lifecycle mis-scope | Retained-copy population |
| **INV-R08** | Unscannable asset bị loại khỏi denominator | Denominator gaming | Keep eligible unknown in denominator |
| **INV-R09** | Scope exclusion không có owner/expiry | Silent opt-out | Approved exclusion register |
| **INV-R10** | Cùng asset bị gán vào hai partitions rồi cộng | Overlap slices | Disjoint grouping and clear units |
| **INV-R11** | Table and bucket counts được cộng như cùng unit | Incompatible units | Report by type/separate denominator |
| **INV-R12** | Mẫu số 0 được hiển thị 100% | Incorrect default | N/A with scope and source health |

### 31.2. Discovery, evidence và classification

| ID | Rủi ro | Nguyên nhân | Kiểm soát cần xác minh |
|---|---|---|---|
| **INV-R13** | Scanner trả HTTP 200 nhưng chỉ đọc page đầu | Pagination bug | Multi-page canary tests |
| **INV-R14** | Scanner hết quyền nhưng dashboard xanh | Cached data | Last verified/source health |
| **INV-R15** | Bucket chưa được quét do key restriction | Unscannable | Preserve UNKNOWN and remediation |
| **INV-R16** | Field JSONB mới chứa PII không được catalog | Schema drift | Runtime/schema contract discovery |
| **INV-R17** | Scanner regex không thấy custom identifier | False negative | Owner/controlled ground-truth review |
| **INV-R18** | Scanner gắn nhầm identifier giả là PII | False positive | Classification review and precision |
| **INV-R19** | Dữ liệu trống ở sample bị gọi không nhạy cảm | Sampling bias | Unknown state/owner classification |
| **INV-R20** | New field đi thẳng sang SaaS trước classification | Late governance | Pre-release schema gate |
| **INV-R21** | Owner tag được copy template không ai xác nhận | Fake ownership | Attestation and service registry |
| **INV-R22** | Accountable owner chuyển team, catalog stale | Ownership drift | Event-driven recertification |
| **INV-R23** | “Purpose=analytics” chưa được approve | Self-declared purpose | Governed purpose registry |
| **INV-R24** | Metric PASS dù evidence đã quá hạn | Freshness ignored | Criterion-specific expiry checks |

### 31.3. Flows, copies, lifecycle và external data

| ID | Rủi ro | Nguyên nhân | Kiểm soát cần xác minh |
|---|---|---|---|
| **INV-R25** | Tất cả stores có trong catalog nhưng edge không được map | Node-only inventory | Directed flow coverage |
| **INV-R26** | Redis cache bản raw contact không được inventory | Secondary store omitted | Copy graph and TTL policy |
| **INV-R27** | Kafka DLQ giữ message PII dài hơn source | Untracked event copy | DLQ/schema/retention coverage |
| **INV-R28** | Backup vault region khác không có asset record | Only primary location | Snapshot/DR discovery |
| **INV-R29** | Restore tại T2 hồi sinh record xóa T1 | Copy lifecycle gap | Deletion ledger reconciliation |
| **INV-R30** | Export CSV đã download không còn thuộc source inventory | Recipient copy omitted | Export/recipient lifecycle |
| **INV-R31** | Vendor trả ACK deletion được coi đã purge mọi copy | Evidence inflation | Per-target copy status |
| **INV-R32** | Source bị xóa còn vendor index/cache | Propagation missing | Source→processor copy map |
| **INV-R33** | Telemetry log chứa raw credentials không inventory | Log pipeline omitted | Schema/sink inspection |
| **INV-R34** | Metrics labels chứa subject IDs | Inventory privacy gap | Metric label allowlist |
| **INV-R35** | Developer laptop lưu production dump | Local shadow copy | Managed endpoint governance |
| **INV-R36** | CI artifact chứa real test export | CI overlooked | Artifact lineage/TTL/scanning |
| **INV-R37** | Test DB có production-derived rows nhưng gắn synthetic | Wrong provenance | Test-data lineage review |
| **INV-R38** | OAuth SaaS app đọc CRM ngoài registry | Shadow processor | SSO/OAuth/egress reconciliation |
| **INV-R39** | AI prompt/output/model artifact giữ customer data | AI data surfaces omitted | AI pipeline asset mapping |
| **INV-R40** | Vendor subprocessor mới xử lý logs ở region B | Onward change | Subprocessor/location recertification |
| **INV-R41** | Data product được gắn owner nhưng unapproved retention | Composite metric too shallow | Full-governed criteria |
| **INV-R42** | Subject deletion coverage suy từ source DELETE | Copy states ignored | Copy-level lifecycle evidence |

### 31.4. Metric quality, operations và governance

| ID | Rủi ro | Nguyên nhân | Kiểm soát cần xác minh |
|---|---|---|---|
| **INV-R43** | Coverage tăng khi tài sản UNKNOWN bị drop | Denominator shrink | Population movement audit |
| **INV-R44** | % tăng do đổi field-level thành table-level | Metric version drift | Unit/definition versioning |
| **INV-R45** | Dashboard dùng live numerator và old denominator | Time skew | Snapshot-consistent query |
| **INV-R46** | JOIN evidence nhân rows nhiều lần | Join cardinality | Canonical distinct/EXISTS |
| **INV-R47** | Incomplete scanner result được coi full scan | Source quality ignored | Completeness/health flags |
| **INV-R48** | Weighted score xanh dù critical DB không classified | Risk aggregation hides gap | Critical uncovered explicit |
| **INV-R49** | Unknown label được gán weight thấp | Incentive distortion | Conservative unknown policy |
| **INV-R50** | 100 public fixtures được thêm để tăng score | Asset gaming | Scope/unit checks and risk slices |
| **INV-R51** | Security exception chuyển thành PASS tự động | Exception ≠ evidence | Separate accepted-risk status |
| **INV-R52** | Ticket đóng nhưng criterion chưa verify | Workflow conflation | Evidence gate before PASS |
| **INV-R53** | Dùng 1% sample suy không có PII cả bucket | Sampling overclaim | Method/interval/unknown |
| **INV-R54** | Source canary không test pagination/regions | Shallow scanner health | Multi-scope synthetic canaries |
| **INV-R55** | Reporting metrics public lộ asset paths | Metadata disclosure | RBAC/redaction/aggregation |
| **INV-R56** | Scanner dùng production DB admin để lấy schema | Overprivileged collector | Least-privilege scan identity |
| **INV-R57** | Inventory historical snapshots giữ secrets vô hạn | Evidence overcollection | Retention/evidence vault |
| **INV-R58** | Incident fix được ghi PASS dù public ACL còn | Access risk not measured | Separate control verification |
| **INV-R59** | Coverage 100% của known assets tuyên enterprise-wide | Scope overstatement | Qualified report language |
| **INV-R60** | SaaS/internal data copy không thể quan sát nhưng ghi zero | Visibility gap masked | UNVERIFIED with owner and risk |

### 31.5. Risk case YAML

```yaml
risk_ref: INV-RISK-TEST-016
status: NEEDS_VERIFICATION
metric_ref: SENSITIVE_FIELD_CLASSIFICATION_COVERAGE_V3
asset_ref: ecommerce.orders_table_test
environment_ref: PROD_LIKE_TEST_ONLY
hypothesis:
  event: new_nested_json_field
  weakness: schema_inventory_scans_only_top_level_columns
  consequence:
    - unclassified_sensitive_field
    - unauthorized_downstream_export_risk
  reference_population_note: dynamic_fields_may_be_unobserved
controls_to_verify:
  preventive:
    - schema_contract_change_gate
    - unknown_field_export_rejection
  detective:
    - runtime_nested_field_discovery
    - field_level_classification_review
    - catalog_source_health
  corrective:
    - update_field_schema_and_label
    - restrict_downstream_projection
    - reverify_flow_and_retention
owners:
  data: order_data_owner
  security: data_protection
  engineering: orders_platform
evidence:
  synthetic_test_ref: IC-T045
  observed_state: PENDING
review_triggers:
  - source_schema_change
  - new_saas_export
  - owner_recertification
```

Đây là **ví dụ mô hình hóa rủi ro**, không phải kết quả quét source thật. Không được tự đổi `NEEDS_VERIFICATION` thành PASS chỉ từ một YAML.

### 31.6. Các nhóm rủi ro cần priority

- **Reference universe gaps:** Unknown cloud accounts/regions và shadow SaaS.
- **Critical asset gaps:** Restricted PII/log/backup chưa owner/class/purpose.
- **Data sharing paths:** External export, processor, AI, unregistered flow.
- **Lifecycle gaps:** Retired source còn vendor/backups.
- **Measurement integrity:** Pagination, aliases, stale evidence, denominator gaming.
- **Privacy of inventory:** Metadata/secret disclosure và overly privileged scanners.

Cần xem severity theo affected data and permissions, không theo chỉ số thứ tự của risk ID.

## 32. Case study: đo Inventory coverage cho nền tảng giao hàng đa tenant

### 32.1. Bối cảnh giả lập

Một nền tảng thương mại điện tử có:
- Spring Boot services: Checkout, Shipping, Customer Support, Reporting.
- PostgreSQL application databases.
- Redis cache và search index.
- Kafka topics/CDC và dead-letter queues.
- Object storage cho invoice, proof-of-delivery, exports.
- BI warehouse cho weekly KPI.
- Support SaaS và carrier/payment processors.
- AI support assistant với RAG/vector store.
- Application logs, APM/SIEM.
- Backup/DR vault, restored snapshots.
- CI/staging/test databases và developer workspaces.

Đội data governance muốn trả lời: **đã xác định được bao nhiêu tài sản/luồng/bản sao**, những asset nào chưa phân loại hoặc chưa có owner/retention, và liệu phần trăm tăng giảm có phản ánh cải thiện thật không?

### 32.2. Hiện trạng ban đầu

1. Catalog có 80 database tables do team DBA nhập.
2. Dashboard ghi “Classification coverage = 80/80 = 100%”.
3. Mới chỉ kiểm kê production Postgres, không có SaaS.
4. Không ai đếm Redis caches và Kafka DLQs.
5. An analyst thường export CSV sang shared drive.
6. Customer support SaaS tạo attachments ngoài data map.
7. AI pilot vector DB tồn tại trong một cloud project khác.
8. CI artifacts từng giữ production-derived files.
9. Backup vault ở region B chưa nằm trong asset catalog.
10. Một cloud account mới không được discovery credentials bao phủ.
11. Một scanner đang chỉ đọc page đầu của object list.
12. Labels dựa chủ yếu table names; JSON nested fields chưa được review.
13. Owner tag được copy từ IaC template và đã stale.
14. Một data product có purpose “operations” nhưng dùng thêm cho AI evaluation.
15. Retention policy được khai trong Wiki nhưng chưa map vào datasets.
16. Các retired source tables bị xóa khỏi catalog dù backups còn.
17. Dashboard chỉ cho một KPI tổng hợp màu xanh.
18. Không có khái niệm `UNSCANNABLE` và `UNVERIFIED`.
19. Nhân viên có thể export full asset paths/locations từ dashboard.
20. Một incident “unknown SaaS export” được đóng bằng cách thêm tên app vào catalog.

### 32.3. Bước 1 — xác định reference universe có authority

Thiết kế sources:
- Cloud organization account inventory.
- DB metadata/introspection.
- Object storage resource/manifest listing.
- Kafka/CDC connection/topic registry.
- IaC/service catalog.
- SaaS procurement/SSO/OAuth grants.
- Backup/DR inventory.
- Data product/purpose register.
- CI/test resource governance.
- AI tool/model endpoint registry.

Tách nguồn **listing resources** với nguồn **xác minh classification/purpose/retention**.

### 32.4. Bước 2 — snapshot đã reconciliation

Giả sử sau canonicalization có **160 known eligible datasets/assets** thuộc một scope được định nghĩa chặt chẽ. Các trạng thái cho criterion `verified classification` như sau:

| Trạng thái | Số assets | Ý nghĩa |
|---|---:|---|
| PASS_CURRENT | 96 | Label và evidence hợp lệ tại snapshot |
| FAIL_REVIEW_REQUIRED | 24 | Có label sai/mâu thuẫn |
| UNKNOWN_UNCLASSIFIED | 20 | Chưa có bằng chứng |
| UNSCANNABLE | 8 | Nằm trong scope nhưng không kiểm được |
| STALE_EVIDENCE | 12 | Từng có evidence, đã hết hạn |
| **Tổng known eligible** | **160** | Chưa chắc là toàn universe thực |

\[
C_{\mathrm{verified\ classification}} = 96/160 = 60\%.
\]

Không được lấy 96/(96+24)=80% rồi báo coverage chính, vì **UNKNOWN/UNSCANNABLE/STALE** vẫn thuộc population.

### 32.5. Bước 3 — tách một kết quả theo asset type

| Asset group | Known eligible | PASS classification | Gaps |
|---|---:|---:|---|
| Database tables | 80 | 64 | 16 |
| Object datasets | 30 | 14 | 16 |
| Kafka/CDC products | 15 | 6 | 9 |
| BI/analytics | 10 | 6 | 4 |
| SaaS/AI data products | 15 | 3 | 12 |
| Backup/test copy products | 10 | 3 | 7 |
| **Tổng** | **160** | **96** | **64** |

Đây là **các nhóm loại trừ lẫn nhau trong ví dụ**, không phải đề xuất ghép các đơn vị khác nhau tùy tiện. Một app SaaS có 5 data products nên tuân canonical asset granularity đã khai trong definition.

### 32.6. Bước 4 — thêm một discovered population mới

Tuần sau phát hiện **20 assets** khác thuộc scope mà source cũ bỏ sót; 4/20 có classification current từ nguồn đáng tin và 16 chưa đạt. Nếu các assets còn lại giữ nguyên trạng thái:

\[
C_{\mathrm{new}}=(96+4)/(160+20)=100/180\approx55.6\%.
\]

Coverage **giảm từ 60% xuống 55.6%**, nhưng việc phát hiện 20 previously unknown assets là **tiến bộ về discovery**. Không nên phạt team bằng một KPI “đi xuống” mà không giải thích population expansion và remediation backlog.

### 32.7. Bước 5 — coverage theo các lớp khác

Ở cùng snapshot 180 assets, giả sử:
- 160 có canonical catalog record.
- 135 có active owner confirmed.
- 120 có documented purpose current.
- 110 có retention mapping.
- 100 có verified classification.
- 70 đạt đồng thời tất cả mandatory gates trên.

Kết quả:
- Registration: `160/180 ≈ 88.9%`.
- Ownership: `135/180 = 75%`.
- Purpose: `120/180 ≈ 66.7%`.
- Retention: `110/180 ≈ 61.1%`.
- Classification: `100/180 ≈ 55.6%`.
- Composite: `70/180 ≈ 38.9%`.

Các tập có thể giao nhau. Không được lấy trung bình năm chỉ số hay nhân độc lập để suy ra composite; phải đếm **asset nào PASS tất cả**.

### 32.8. Bước 6 — phát hiện lỗ hổng nghiêm trọng ngoài tổng %

Khi drill down:
- Một backup vault thiếu verified owner/retention.
- Một AI vector index có customer-linked source nhưng unknown processing purpose.
- Hai SaaS connectors không có processor access review.
- Một app log stream chứa synthetic secret marker trong test.
- Một exported CSV đã download và copy status ở vendor `UNVERIFIED`.
- Một resource scanner không có quyền tới account mới.

Mỗi trường hợp có **risk-specific case/owner**, không dùng aggregate 55.6% để quyết định remediation cụ thể.

### 32.9. Bước 7 — nguồn data flow và copy graph

```mermaid
flowchart TD
    A[Approved source registries] --> C[Canonical inventory catalog]
    B[Active discovery scanners] --> C
    C --> D[Asset classification, owner, purpose]
    D --> E[Flow and copy graph]
    E --> F[Retention and access evidence]
    F --> G[Coverage snapshot by criterion]
    G --> H[Gap backlog and owner actions]
    H --> I[Reverification]
    I --> G
    J[SaaS/AI/backup inventories] --> C
    K[Scanner health and expected accounts] -.-> G
```

### 32.10. Bước 8 — báo cáo có hạn chế minh bạch

```text
Report scope:
  Shipping platform, approved production data-product population
  and named attached data stores/processors as of T.
  Canonical asset definition version V3.

Reference population:
  180 known eligible assets from reconciled sources.
  Newly discovered since prior snapshot: 20.

Verified classification:
  100 / 180 = 55.6% (known eligible population).

Fully governed:
  70 / 180 = 38.9%.

Gaps:
  80 not currently classified-verified.
  Unknown/unscannable/stale remain in denominator.
  One cloud account scan permission incomplete.
  Vendor-internal copies not directly observed.

High-priority:
  Backup vault, AI vector index, SaaS processors, raw logging.

Limitations:
  Not a claim about all undiscovered organizational assets.
  Not evidence that every inventory asset is access-compliant.
  Not a statement of total deletion across external recipients.
```

**Đây là mẫu báo cáo giả định, không phải hệ thống thực đã được scan.** Kỳ đo và policy version phải được điền từ evidence thực khi triển khai.

### 32.11. Bước 9 — remediation theo thứ tự

1. Restore scanner account visibility và pagination.
2. Quarantine/review external SaaS/AI/backup high-risk gaps.
3. Link data owners and purposes.
4. Verify field classification and schema drift.
5. Define retention/copy/access policies.
6. Test flows and source-side restrictions.
7. Reconcile retired-but-retained copies.
8. Build release gates cho new data products.
9. Re-run evidence freshness.
10. Publish delta numerator/denominator and unknowns.

### 32.12. Bài học chính

Một catalog **80/80 classified** không thể thay **universe reconciliation**. Số coverage giảm sau khi discovery tốt hơn có thể là tín hiệu program trưởng thành. Điểm quan trọng là có **mẫu số trung thực, trạng thái chưa biết, dẫn chứng hiện hành, phân tích rủi ro và đường khắc phục cụ thể**, thay vì tìm cách khiến dashboard luôn báo 100%.

## 33. Kiểm soát thay đổi: từ resource creation tới coverage regression

### 33.1. Infrastructure provisioning gate

Khi tạo bucket/database/topic mới, pipeline có thể yêu cầu:
- Service/owner reference.
- Environment/account/region.
- Data class and intended fields.
- Purpose/consumers.
- Retention and deletion behavior.
- Access policy.
- Expected copy/backup flows.
- Catalog registration event.
- Evidence of appropriate review.

Gate có thể **deny/quarantine/review** các resource high-risk thiếu metadata. Không tự bắt mọi temp resource phải hoàn thành thủ tục như một production DB; dùng parent workflow registration với TTL khi phù hợp.

### 33.2. Schema-change gate

Khi application thêm `recipient_phone` hoặc free-text nested field:
1. Schema diff.
2. Classification/purpose review.
3. Data minimization decision.
4. API/BI/SaaS/AI output projection review.
5. Retention/logging review.
6. Update catalog field and flow mapping.
7. Test synthetic path.
8. Verify post-deploy actual schema and scanner.

Nếu gate chỉ dựa tên field mà không đọc contract/context, có thể bỏ sót nhiều loại dữ liệu nhạy cảm.

### 33.3. SaaS/AI connector-change gate

Mọi new OAuth app/tool permission, vendor subprocessor, AI model endpoint hoặc external destination có thể tạo data flow. Kết hợp procurement/SSO/egress data và owner review, cập nhật asset/flow inventory; không đợi DLP incident rồi mới đăng ký.

### 33.4. Backup/DR change gate

Một new cross-region snapshot copy làm phát sinh copy asset và location mới. Kiểm tra IAM/KMS/retention/restore/deletion, thêm vào copy graph và source health; không để DR automation thoát inventory vì “system owned”.

### 33.5. Metric regression gates

Khi deployment làm giảm coverage:
- Nếu do source scanner mất quyền, alert coverage quality.
- Nếu do new asset không có metadata, tạo gap case.
- Nếu do data product scope mở hợp lệ, cập nhật denominator và báo movement.
- Nếu do policy version thay, giữ comparable historical series.
- Nếu do temp asset đã expire, verify disposal/parent workflow trước removal.

### 33.6. Change event không tự sinh PASS

Catalog event “dataset registered” chỉ là `REGISTRATION`; owner/classification/retention/copy evidence phải có checks riêng. Không lấy pipeline green build làm proof mọi data lifecycle controls được enforce.

## 34. Ma trận kiểm thử Inventory coverage

Các test cases sau cần chạy trên **synthetic assets, test cloud accounts, giả lập SaaS manifests và dữ liệu metadata an toàn**. Chúng mô tả expected outcomes, **chưa phải kết quả đo thực tế** của module. Mỗi case nên có `fixture_version, scope_ref, canonical_asset_ref, source_health, as_of, criterion, evidence_ref, expected/actual, owner`.

### 34.1. Population, canonical identity, dedup và exclusions

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **IC-T001** | 10 expected assets, 8 catalogued | Registration coverage = 8/10 |
| **IC-T002** | 8 catalog assets, đều classified, nhưng 2 expected assets chưa catalog | Classification over expected population không = 100% |
| **IC-T003** | Một cloud account mới trong organization register | Denominator mở rộng / new asset discovery |
| **IC-T004** | Một cloud region chưa scanner reach | In-scope source gap/UNSCANNABLE |
| **IC-T005** | Cloud asset xuất hiện ở IaC, CMDB và DLP | Canonical asset đếm một lần |
| **IC-T006** | Hai accounts có cùng bucket display name | Không merge sai canonical IDs |
| **IC-T007** | Một alias được rename nhưng immutable resource giữ nguyên | Maintain identity/evidence lineage |
| **IC-T008** | Alias mapping conflict | Review, không auto merge hoặc PASS |
| **IC-T009** | Asset ở expected source nhưng absent discovery | EXPECTED_NOT_OBSERVED gap |
| **IC-T010** | Asset phát hiện bởi discovery nhưng thiếu catalog | DISCOVERED_UNREGISTERED |
| **IC-T011** | Catalog asset không còn trong source/discovery | STALE/ORPHAN review, không auto remove |
| **IC-T012** | Scanner pagination chỉ trả page đầu | Health/coverage test fail |
| **IC-T013** | Một source register không có account scope rõ | Confidence/source gap |
| **IC-T014** | Asset thuộc temp workflow đã đăng ký ở parent | Exclusion xử lý theo approved policy |
| **IC-T015** | High-risk unscannable resource xin exclusion | Không auto remove khỏi denominator |
| **IC-T016** | Exclusion hết hạn | Asset quay lại eligible scope/review |
| **IC-T017** | Eligible population thực sự rỗng, source healthy | Coverage = N/A, không 100% |
| **IC-T018** | Scanner hỏng khiến population rỗng | UNKNOWN_POPULATION, không N/A "không tài sản" |
| **IC-T019** | Asset được retire nhưng backup chưa expire | Retained-copy population vẫn có |
| **IC-T020** | Count tables và buckets bị cộng như cùng unit không giải thích | Report validation fail |

### 34.2. Owner, classification, purpose và retention

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **IC-T021** | Asset có current verified classification | PASS cho criterion CLASS |
| **IC-T022** | Asset thiếu classification row | UNKNOWN, trong denominator |
| **IC-T023** | Asset có label expired | STALE, không PASS |
| **IC-T024** | Asset có hai labels mâu thuẫn | CONFLICT/REVIEW_REQUIRED |
| **IC-T025** | Scan detector không biết nested JSON field | Unknown field gap |
| **IC-T026** | Field được thêm vào schema sau release | Trigger classification/purpose review |
| **IC-T027** | Sample 1% không có PII match | Không tự kết luận field không nhạy cảm |
| **IC-T028** | Regex flag fake identifier là PII | False-positive review |
| **IC-T029** | Known secret field bị scan bỏ sót | Ground-truth false-negative test |
| **IC-T030** | Bucket label INTERNAL nhưng chứa restricted asset type | Asset/field mapping conflict |
| **IC-T031** | Owner cloud tag tồn tại, team không xác nhận | Ownership không mặc định PASS |
| **IC-T032** | Owner attestation hết hạn | STALE ownership |
| **IC-T033** | Service chuyển team, registry và catalog khác nhau | Ownership drift gap |
| **IC-T034** | Asset có technical custodian nhưng không accountable data owner | Ownership criterion theo policy không đạt |
| **IC-T035** | Dataset gắn purpose tự khai chưa approved | Purpose not verified |
| **IC-T036** | Cùng asset dùng hai purposes, một chưa approve | Purpose mapping incomplete |
| **IC-T037** | Existing purpose hết hạn nhưng data còn | Lifecycle review trigger |
| **IC-T038** | Asset có retention policy ref nhưng no enforcement evidence | Retention claim not fully verified |
| **IC-T039** | Legal hold exception có approval nhưng không xoá được | Separate approved exception, không giả PASS deletion |
| **IC-T040** | Asset có owner/class PASS nhưng flow/retention UNKNOWN | Composite không PASS |

### 34.3. Flow, copy, SaaS, AI và môi trường phụ

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **IC-T041** | Hai nodes catalogued, flow edge không đăng ký | Flow coverage gap |
| **IC-T042** | API response gửi field ngoài declared data contract | Schema/lineage review |
| **IC-T043** | Carrier connector truyền đúng assigned shipment DTO | Approved edge verification |
| **IC-T044** | SaaS app chỉ xuất hiện trong OAuth grants | Shadow vendor asset registration |
| **IC-T045** | Nested field runtime xuất hiện không có schema | Sensitive-field coverage gap |
| **IC-T046** | Kafka topic registered nhưng DLQ không có | Copy/retention gap |
| **IC-T047** | Redis chứa raw contacts đã từ source DB | Cache child copy inventory |
| **IC-T048** | Search index được tạo bằng job mới | Copy graph update |
| **IC-T049** | Backup snapshot ở region khác | Snapshot asset/location inclusion |
| **IC-T050** | Snapshot đã delete tại nguồn nhưng replica còn | Copy lifecycle remains pending |
| **IC-T051** | Export CSV đã tải bởi vendor | Receipt và downstream status riêng |
| **IC-T052** | Source DELETE nhưng SaaS cache chưa xóa | Deletion propagation gap |
| **IC-T053** | Restore snapshot cũ trước deletion ledger | Lifecycle negative regression |
| **IC-T054** | Immutable archive đang hold hợp lệ | Managed exception + access controls |
| **IC-T055** | Vendor ACK deletion nhưng không có evidence copy status | PENDING/UNVERIFIED |
| **IC-T056** | APM traces chứa synthetic contact sentinel | Logging data class risk finding |
| **IC-T057** | Metrics labels chứa email/subject ID | Privacy schema review |
| **IC-T058** | CI logs/volumes chứa old test export | Test-copy inventory and TTL |
| **IC-T059** | Test fixture được gọi synthetic nhưng lấy từ production dump | Provenance classification fails |
| **IC-T060** | Developer notebook CSV không được registry biết | Shadow asset discovery |
| **IC-T061** | AI agent có tool đọc full CRM | Tool identity/source flow mapping |
| **IC-T062** | RAG vector store không nằm trong catalog | Derived asset inventory |
| **IC-T063** | LLM output chứa case summary linked subject | Derived classification review |
| **IC-T064** | AI provider internal logging không quan sát | External copy UNVERIFIED |
| **IC-T065** | Vendor thêm subprocessor ở region B | Data-flow/recipient change trigger |

### 34.4. Calculations, snapshots, freshness và metric integrity

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **IC-T066** | 120 eligible, 72 PASS, 8 unscannable | Coverage = 60%, không 72/112 |
| **IC-T067** | 120 eligible, tất cả 120 PASS | 100% *named reference population* |
| **IC-T068** | PASS count > eligible do JOIN | Query/data integrity failure |
| **IC-T069** | Duplicate aliases inflate denominator | Reconciliation required |
| **IC-T070** | One asset có 5 evidence events | Criterion counted once per canonical asset |
| **IC-T071** | 90% owner, 80% class nhưng overlap unknown | Không suy 72% composite bằng phép nhân |
| **IC-T072** | Snapshot A khác timestamp với evidence B | Reject or flag temporal mismatch |
| **IC-T073** | Classification last_verified quá policy window | STALE, not PASS |
| **IC-T074** | Scanner chạy thành công nhưng chưa quét new region | Partial instrumentation |
| **IC-T075** | Scanner mất quyền account C | Coverage source unavailable, không zero asset |
| **IC-T076** | Dashboard sử dụng cached numerator và live denominator | Snapshot consistency failure |
| **IC-T077** | New 20 shadow assets discovered, 4 PASS | Population increases, rate recalculated |
| **IC-T078** | Retired assets 5 nhưng backups còn | Lifecycle slice preserved |
| **IC-T079** | Definition version thay field→table granularity | Historical comparison annotated |
| **IC-T080** | Weight UNKNOWN được đặt 0 để đẹp score | Risk-weight policy rejects |
| **IC-T081** | Critical restricted asset chưa verified, overall 99% | Critical gap still highlighted |
| **IC-T082** | Source health metadata chỉ có scan timestamp cũ | Freshness/source warning |
| **IC-T083** | New schema v4 nhưng classifier chỉ hiểu v3 | Version gap detected |
| **IC-T084** | Sampling biased tới objects nhỏ | No unsupported statistical claim |
| **IC-T085** | Estimated classification coverage được gọi exact | Confidence/report validation failure |

### 34.5. Remediation, privacy, incident và audit

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **IC-T086** | Gap ticket đóng nhưng asset evidence vẫn UNKNOWN | Coverage chưa tăng |
| **IC-T087** | Owner đổi label tay không có approval | Evidence validity fail |
| **IC-T088** | Scanner tự cấp DB superuser không cần | IAM least-privilege finding |
| **IC-T089** | Inventory dashboard chứa cloud account credentials | Secret scanning/access control fail |
| **IC-T090** | Asset path có real customer email | Sanitize or restrict metadata |
| **IC-T091** | Inventory exported sang unapproved SaaS | Recipient/purpose review fail |
| **IC-T092** | Historical report giữ full PII finding snippet | Data minimization/retention fail |
| **IC-T093** | Alert finding raw secret bị paste vào ticket | Evidence vault policy required |
| **IC-T094** | Unknown public bucket chứa restricted test marker | Incident review and registration |
| **IC-T095** | Bucket phát hiện nhưng chưa có verified access fix | Inventory PASS ≠ security remediation |
| **IC-T096** | Unscannable asset có exception approved | Exception status separate, not PASS |
| **IC-T097** | New data product required metadata bị bypass ở CI | Provisioning gate regression |
| **IC-T098** | Source gap nhiều kỳ không owner | Overdue/escalation metric |
| **IC-T099** | Dashboard tuyên “all company data covered” từ 10 known accounts | Reject unsupported scope claim |
| **IC-T100** | Vendor internal copy không có telemetry | UNVERIFIED and responsible owner, no zero claim |

### 34.6. Given–When–Then: numerator/denominator

```text
Given:
  A verified reference population of 10 synthetic asset IDs.
  8 assets have current classification evidence.
  1 asset is unscannable, 1 asset has no class evidence.
When:
  Classification coverage is calculated as-of the snapshot.
Then:
  Eligible = 10, PASS = 8, UNSCANNABLE = 1, UNKNOWN = 1.
  Coverage = 80%, not 100% of the scannable subset.
  Source quality and limitations are displayed.
```

### 34.7. Given–When–Then: discovery mở mẫu số

```text
Given:
  At T0: 100 known eligible assets, 80 current PASS.
  A new independent scanner finds 20 additional in-scope assets.
  5 of the new assets have accepted current evidence.
When:
  The T1 reference population and scope snapshot are reconciled.
Then:
  Eligible = 120, PASS = 85, coverage ≈ 70.8%.
  Newly discovered assets are recorded as a positive discovery result.
  T0 and T1 snapshots show population movement and definition.
  The decrease from 80% is not silently hidden or called regression alone.
```

### 34.8. Given–When–Then: duplicated canonical resource

```text
Given:
  One synthetic bucket B has:
    cloud inventory ref,
    IaC ref,
    data catalog ref,
    scanner alias.
When:
  Discovery observations are ingested.
Then:
  All four aliases resolve to one canonical asset ID.
  Population and pass numerator count B exactly once.
  Alias provenance remains available for troubleshooting.
  If two distinct buckets share a name, they are not merged.
```

### 34.9. Given–When–Then: source outage

```text
Given:
  The cloud organization registry expects 5 accounts.
  Discovery connector can scan only 4 accounts.
  The missing account has unknown number of datasets.
When:
  Inventory coverage report is generated.
Then:
  Account scan coverage = 4/5.
  Dataset count in the fifth account remains UNKNOWN.
  The report does not call discovered datasets
  the complete organizational population.
  Scanner IAM gap triggers remediation.
```

### 34.10. Given–When–Then: copy và deletion

```text
Given:
  Synthetic customer source record exists at T0.
  A warehouse copy and a DR snapshot also contain the record.
  Source deletion is requested/executed at T1.
When:
  Data inventory and deletion coverage are reconciled at T2.
Then:
  Active source state reflects deletion.
  Warehouse and snapshot remain listed as known copy targets.
  Each target has own deletion/retention/restore evidence state.
  The source delete does not auto-mark all copies as deleted.
```

### 34.11. Given–When–Then: sensitive field drift

```text
Given:
  Application schema V2 has 10 reviewed fields.
  Deployment V3 adds one nested sensitive field.
  Downstream data product still declares schema V2.
When:
  Runtime and declared schema inventories are reconciled.
Then:
  Field population expands or a drift finding is created.
  Field classification coverage cannot remain 100% silently.
  Export/AI/BI release paths are reviewed before new data flows.
  No raw subject values are copied into catalog metrics.
```

### 34.12. Given–When–Then: metric gaming

```text
Given:
  100 eligible assets, 60 current classification PASS,
  and 40 FAIL/UNKNOWN/STALE.
When:
  An operator proposes excluding 35 uncovered assets
  because their scanners cannot read them.
Then:
  Exclusion requires explicit policy authority/justification.
  Unscannable assets remain visible in the in-scope denominator
  unless a legitimate scoped definition change is approved.
  A metric version/population change is published.
  Historical comparisons are not reported as apples-to-apples.
```

### 34.13. Given–When–Then: inventory privacy

```text
Given:
  Scanner identifies a test asset containing a synthetic PII marker.
  The finding is reviewed by a security analyst.
When:
  Coverage and classification evidence is emitted.
Then:
  Inventory stores data-class ref, field/schema ref and finding ref.
  Raw marker/secret values are absent from shared dashboard/logs.
  Restricted evidence (if required) has separate access and TTL.
  Classification result does not grant raw data access to all users.
```

### 34.14. Verification scope

Một test SQL PASS chỉ xác nhận phép tính; một scanner canary PASS chỉ xác nhận canary path; một vendor attestation không cho khả năng nhìn thấy mọi internal copy; một asset có classification PASS không bảo đảm access/retention PASS. Kết luận phải luôn **nêu nguồn, scope, thời điểm, definition, coverage gaps và phép đo thực sự**.

## 35. Bài thực hành: xây hệ thống đo Inventory coverage

**Bài toán:** Một nền tảng Spring Boot xử lý đơn hàng/giao vận đa tenant dùng PostgreSQL, Kafka, Redis, object storage, BI, support SaaS, AI/RAG, cloud backup/DR và CI/test. Team cần thiết kế inventory coverage có khả năng phản ánh **data classification, minimization, sharing, retention và secondary copies** mà không quét/đổ raw customer records vào dashboard.

### 35.1. Nhiệm vụ

1. Viết phạm vi: accounts, regions, environments, asset families, vendor services, snapshot time.
2. Định nghĩa đơn vị đo canonical asset và phân cấp resource/dataset/field/flow/copy.
3. Tạo synthetic `expected_resource_registry` với 30 assets.
4. Tạo `discovery_observations` từ hai nguồn độc lập, có aliases và overlaps.
5. Tạo catalog records cho 24 assets, 6 assets chưa catalog.
6. Tạo một asset xuất hiện ở ba nguồn nhưng chỉ tính một lần.
7. Tạo hai bucket khác account có cùng display name để test false merge.
8. Cố tình bỏ một cloud region khỏi scanner để test source-health/denominator.
9. Thiết kế `inventory_status` cho PASS/FAIL/UNKNOWN/UNSCANNABLE/STALE.
10. Tính registered coverage và classification coverage theo đúng eligible population.
11. Thử case `eligible=0` và quyết định N/A vs UNKNOWN_POPULATION.
12. Tạo các assets với owner tags stale và missing accountability.
13. Tạo purpose mapping nhiều-một, một-nhiều, thêm một unapproved purpose.
14. Tạo retention mapping và một policy đã expired.
15. Tạo nested JSON field mới chưa classification, test schema drift.
16. Vẽ dataflow DB→API→Carrier và API→Support SaaS→AI summary.
17. Thêm cache, DLQ, warehouse, export, DR snapshot vào copy graph.
18. Thiết kế processor/internal copy evidence state.
19. Tạo cloud snapshot ở region không approved, trigger review.
20. Tạo synthetic CI artifact từ old production-derived source marker theo provenance giả lập, không dùng dữ liệu thật.
21. Thử source deletion ở T1, snapshot restore ở T2 và giữ copy inventory đúng.
22. Thiết kế short-lived test resource parent workflow vs each object.
23. Định nghĩa scanner source-health metrics và pagination tests.
24. Thiết kế owner recertification/freshness interval theo risk tier.
25. Viết SQL `LEFT JOIN` để giữ assets thiếu evidence trong denominator.
26. Viết SQL reconciliation `UNION` expected/discovery/catalog aliases.
27. Viết Java calculator với BigDecimal, enum states và zero denominator handling.
28. Viết unit tests chống duplicated aliases, join multiplication, stale evidence.
29. Tính per-criterion và composite intersection coverage.
30. Thiết kế weighted coverage với weights đã approved, đồng thời hiển thị raw counts.
31. Thiết kế dashboard scoped, có population source quality và uncovered critical list.
32. Tạo population movement khi thêm 10 shadow assets ở T1.
33. Ghi risk case, owner, due date và remediation verification cho mỗi gap.
34. Tạo policy YAML có metric version và exclusion approvals.
35. Thử scanner mất quyền, dashboard phải giảm confidence chứ không “zero assets”.
36. Thiết kế safe findings để không log raw PII/secret/object signed URLs.
37. Thực hành một incident discovery: public object bucket chứa synthetic restricted marker.
38. Lập kế hoạch thay đổi để không tạo assets chưa đăng ký ở deploy tiếp theo.
39. Chọn 30 test cases IC-T001..IC-T100 có cả positive/negative/unknown.
40. Báo cáo kết luận với **scope và unknowns**, không ghi “100% dữ liệu công ty đã được kiểm kê” nếu không có evidence.

### 35.2. Synthetic input manifest

```yaml
exercise_ref: INVENTORY_COVERAGE_LAB_V3
status: illustrative_only
population:
  scope_ref: SHIPPING_TEST_SCOPE
  definition_version: 3
  at_utc: 2026-11-30T00:00:00Z
  expected_canonical_assets: 30
  environments: [ISOLATED_TEST]
sources:
  - source_ref: cloud_resource_registry_test
    health: HEALTHY
    assets_reported: 24
  - source_ref: data_catalog_test
    health: HEALTHY
    assets_reported: 24
  - source_ref: scanner_test
    health: PARTIAL
    assets_reported: 20
    missing_region_ref: REGION-TEST-B
controls:
  canonicalize_by: provider_account_region_immutable_resource_ref
  no_production_data: true
  raw_sample_uploads: forbidden
  unknowns_in_denominator: true
  empty_population: NOT_APPLICABLE_WITH_REASON
  copy_graph_required: true
  owner_and_policy_freshness: policy_defined
expected_tests:
  - duplicate_alias_is_one_asset
  - missing_expected_asset_is_gap
  - scanner_outage_is_not_zero_assets
  - stale_classification_is_not_pass
  - new_field_changes_population_or_gaps
  - retired_asset_copy_still_inventory
  - zero_denominator_returns_na
  - no_sensitive_values_in_metrics
```

Các counts `assets_reported` thuộc các tập **có thể chồng lấn**, không cộng thành 68 distinct assets. Cần xem danh sách canonical IDs để biết union/intersection; sample không cung cấp đầy đủ list.

### 35.3. Bảng mẫu dữ liệu từ registry

| Canonical asset ref | Expected | Discovered | Registered | CLASS | Owner | Copy |
|---|---|---|---|---|---|---|
| `DB-TEST-ORDERS` | Yes | Yes | Yes | PASS | PASS | DB backup known |
| `BUCKET-TEST-INVOICES` | Yes | Yes | Yes | STALE | PASS | Object versions unknown |
| `KAFKA-TEST-SHIPMENTS` | Yes | Yes | Yes | PASS | UNKNOWN | DLQ known |
| `VECTOR-TEST-SUPPORT` | No | Yes | No | UNKNOWN | UNKNOWN | Vendor processor under review |
| `SNAPSHOT-TEST-DR` | Yes | No | Yes | UNSCANNABLE | PASS | Pending region access |
| `SAAS-TEST-SUPPORT` | Yes | Yes | Yes | UNKNOWN | PASS | Internal vendor copies UNVERIFIED |

Đây chỉ là **6 rows minh họa**, không đủ để tính coverage của 30 assets mà không có phần còn lại.

### 35.4. Báo cáo cuối của bài lab

```text
Scope and population:
  SHIPPING_TEST_SCOPE, V3, as-of T.
  30 expected canonical assets with independent source registry.
  Scanner health: partial because Region B not reached.

Findings:
  Known registered/verified categories reported separately.
  One new observed-but-not-expected vector store.
  One stale object-classification evidence.
  One unscannable backup snapshot.
  Vendor internal copies remain UNVERIFIED.

Controls:
  Duplicate aliases deduplicated.
  Unknown and stale assets remain in denominator.
  Source and copy lifecycle not inferred from catalog rows.
  Raw synthetic markers do not appear in report metadata.

Limitations:
  This is a synthetic exercise, not a production audit.
  Unknown assets outside all source registries may exist.
  Classification coverage does not prove authorization compliance.
  Source deletion does not prove downstream copy deletion.
```

### 35.5. Câu hỏi tự kiểm tra

**Câu 1:** “Catalog có 100 assets, cả 100 có owner, có thể nói ownership coverage 100%?”

**Trả lời:** Chỉ trong population **100 assets đã đăng ký**, nếu owner được xác minh còn hiệu lực. Muốn nói toàn bộ in-scope organization assets cần independent reference population/source assurance; còn có thể có shadow assets.

**Câu 2:** “Scanner không truy cập 8/100 assets. Nên bỏ 8 khỏi denominator?”

**Trả lời:** Không nếu chúng thuộc scope. Báo verified/eligible và `UNSCANNABLE` riêng; conditional scan-success rate có thể trình bày nhưng không thay coverage chính.

**Câu 3:** “Một bảng 30 fields được catalog, vậy field classification coverage là 100%?”

**Trả lời:** Không. Cần biết nested/dynamic schema fields, label evidence, freshness và source confidence. Parent table trong inventory không xác minh từng field.

**Câu 4:** “Tại sao coverage giảm sau khi thêm cloud scanner mới?”

**Trả lời:** Scanner có thể tìm được previously unknown in-scope resources, làm mẫu số tăng. Đó có thể là cải thiện visibility, không chỉ là regression; cần báo added assets và số remediated.

**Câu 5:** “Có bản ghi backup trong catalog nghĩa dữ liệu đã được xóa khi source DELETE?”

**Trả lời:** Không. Inventory biết sự tồn tại và lineage, còn deletion status cần evidence per copy/target và restore reconciliation.

**Câu 6:** “Có thể dùng raw customer samples để kiểm thử scanner không?”

**Trả lời:** Nên ưu tiên synthetic test fixtures có labels/edge cases và scan trong môi trường cô lập. Nếu kiểm tra dữ liệu thật là thật sự cần thiết, phải có purpose/access/minimization/retention được review; không copy raw data vào dashboard.

### 35.6. Rubric

| Tiêu chí | Đạt khi |
|---|---|
| Scope | Canonical population và nguồn tham chiếu rõ |
| Formula | Tử/mẫu/units/zero handling chính xác |
| Dedup | Cùng asset nhiều aliases đếm một lần |
| State | PASS, FAIL, UNKNOWN, UNSCANNABLE, STALE tách biệt |
| Freshness | Current evidence theo criterion-specific policy |
| Data layers | Assets, fields, flows, copies, recipients |
| Governance | Owner, purpose, retention, change review |
| Source quality | Scanner health và unknown population được nêu |
| Risk | Critical uncovered assets không bị aggregate che |
| Privacy | Không raw PII/secrets trong dashboard/evidence |
| Testing | Synthetic positive/negative tests và state consistency |
| Reporting | Definition version, scope, date, limitations đúng |

## 36. Sai lầm thường gặp khi đo Inventory coverage

| Sai lầm | Vì sao kết luận sai | Hướng cải thiện |
|---|---|---|
| “100% hàng trong catalog có label = 100% dữ liệu tổ chức.” | Mẫu số chỉ là catalog | Dùng independent reference/discovery reconciliation |
| “Không biết asset nào thì không cần tính.” | Unknown universe bị giấu | Công bố scope/source confidence và shadow findings |
| “Scanner không truy cập được asset nên loại khỏi mẫu số.” | Denominator bị thu nhỏ | In-scope unscannable giữ trong denominator |
| “Source scan thành công có nghĩa tất cả assets đã được liệt kê.” | Pagination/permissions có thể thiếu | Source health + completeness tests |
| “Một cloud account đã scan thì mọi region đã scan.” | Scope trôi | Account×region coverage |
| “IaC chứa resource nên chắc resource còn active.” | Declared ≠ observed | Reconcile live resource state |
| “Resource không thấy trong scan hiện tại nghĩa đã xóa.” | Scanner outage/permission | Orphan vs stale vs deleted evidence |
| “Một bucket là một data product.” | Bucket có thể chứa nhiều families | Prefix/producer/product contracts |
| “Một database instance = mọi table/field classified.” | Hierarchical scope khác | Dataset/field metrics |
| “Column schema không đổi nên không có new fields.” | JSONB/free-text có nested keys | Runtime schema drift + contract |
| “Field không bị PII scanner phát hiện thì chắc PUBLIC.” | False negatives/sampling | Unknown + owner review |
| “Regex match là ground truth.” | False positives/semantics | Controlled validation/precision |
| “Field trống trong sample không bao giờ có PII.” | Sampling bias | Schema/purpose-based classification |
| “Class ở table tự động đúng với output API.” | Projection có thể khác | Source-to-output lineage |
| “Asset đã có owner tag = owner confirmed.” | Copy template/stale team | Attestation freshness |
| “Technical operator chính là accountable owner.” | Custodian ≠ purpose owner | Separate roles |
| “Nhiều purposes gộp vào chuỗi 'operations' là đủ.” | Không rõ recipients/authority | Many-to-many purpose register |
| “Có retention policy text nghĩa data retention enforced.” | Cấu hình/copies khác | Policy + implementation evidence |
| “Tài sản đã deleted source thì khỏi inventory.” | Backups/exports còn | Retired/copy population |
| “Đã biết source DB nên biết mọi bản sao.” | Cache/BI/AI/log/snapshot còn | Copy graph |
| “Backup job success nghĩa snapshots được govern.” | Region/key/expiry/grants chưa biết | Per-snapshot or scoped backup inventory |
| “SaaS app nằm ngoài cloud account không thuộc dữ liệu công ty.” | External processor nhận data | Procurement/SSO/OAuth/transfer reconciliation |
| “Vendor có DPA thì mọi internal copies đều verified.” | Contract ≠ observation | Assurance with UNVERIFIED gaps |
| “Embedding là anonymous nên không inventory.” | Linkability/memorization possible | AI/vector asset classification |
| “Test environment mặc định synthetic.” | Có thể chứa production-derived | Test provenance checks |
| “Log chỉ là operational metadata.” | Có thể chứa PII/tokens | Log schema and copy inventory |
| “Metrics labels có subject IDs không đáng lo.” | Identity disclosure/cardinality | Label allowlist and RBAC |
| “Ticket attachment không phải data store.” | Copy có lifecycle riêng | Support artifact inventory |
| “Một người xem dashboard cần xem mọi resource paths.” | Attack-surface information leakage | Role-scoped views |
| “Scanner càng nhiều quyền càng dễ đo, không có rủi ro.” | Overprivileged service | Least privilege/scoped secrets |
| “Có raw PII findings trong catalog giúp kiểm tra.” | Tạo secondary PII copy | Opaque evidence refs/vault |
| “Join evidence rows rồi COUNT(*) là số assets.” | Join multiplication | Canonical IDs/EXISTS/distinct |
| “Alias name giống nhau = cùng asset.” | False merge across accounts | Canonical immutable keys |
| “Một asset xuất hiện 3 sources = 3 assets.” | Duplicates | Reconciliation and aliases |
| “Group counts có thể cộng dù overlap.” | Double count | Disjoint partitions/unit metadata |
| “90% owner × 80% class = 72% composite.” | Không biết intersection | Asset-level all-criteria PASS |
| “Trung bình 90% tables + 40% SaaS = 65% toàn hệ.” | Khác mẫu số/đơn vị | Separate slices/clear macro average |
| “Coverage 99% chắc chắn an toàn.” | Một restricted gap có thể trọng yếu | Critical uncovered count |
| “Risk weight 0 cho assets unknown giúp ít noise.” | Giấu rủi ro | Conservative unknown treatment |
| “Một policy exception có thể được tính PASS.” | Accepted risk ≠ verified control | Separate exception state |
| “Mẫu số bằng 0 thì coverage 100%.” | Không xác định | N/A with reason and source health |
| “Không có asset trong source vì scanner hỏng nghĩa scope rỗng.” | Visibility failure | UNKNOWN_POPULATION |
| “Sau khi tag lại asset, evidence tự current.” | Label timestamp ≠ verification | Validation and freshness |
| “Refresh UI timestamp nghĩa kiểm tra đã chạy.” | Display time khác observed_at | Source/evidence timestamps |
| “Một tháng với nhiều accounts hơn so với tháng trước là so sánh cùng mẫu.” | Universe/version drift | Population movement decomposition |
| “Coverage giảm luôn nghĩa team làm kém.” | Discovery tốt hơn có thể mở denominator | Explain new findings/remediation |
| “Coverage tăng nhờ xóa orphan rows nghĩa đã khắc phục.” | Có thể xóa chứng cứ | Review tombstones/copies |
| “Ticket CLOSED nghĩa data class PASS.” | Workflow ≠ control evidence | Reverification gate |
| “Scanner run 200 OK nghĩa pagination đầy đủ.” | Partial result vẫn HTTP 200 | Page/token/completeness checks |
| “Source heartbeat ok nghĩa mọi field scanner hỗ trợ.” | Capability gaps | Field type coverage/source quality |
| “Sampling 1% cho phép tuyên no PII trong 100% objects.” | Frame and selection bias | Qualified estimates/unknown |
| “95% confidence từ tool là absolute truth.” | Cần model/assumptions | Evidence methodology |
| “Không phát hiện shadow data nghĩa không có shadow data.” | Detection coverage chưa đủ | Independent sources and caveats |
| “Processor cache không quan sát thì count=0.” | Absence ≠ zero | UNVERIFIED + assurances |
| “Source deletion cũng xóa backup.” | Restore/copy lifecycle khác | Ledger propagation and copy statuses |
| “Inventory metrics thay privacy legal review.” | Different objectives | Cross-functional governance |
| “Add 100 low-risk test assets sẽ tăng security posture.” | Denominator gaming | Risk-tiered reporting/approved units |
| “Chỉ cần một số % trên dashboard.” | Không hành động được | Status slices/source health/gaps |
| “Dashboard có tên 1000 assets nên đọc được mọi grants là hợp lệ.” | Inventory cũng cần least privilege | Role-based details/audit |
| “Chỉ scan production, còn CI/SaaS không liên quan.” | Có thể chứa real copies | Purposeful expanded scope |
| “New data product tự inherit all parent policies.” | Different field/purpose/recipient | Versioned data-product review |
| “Observed flow có nghĩa hợp lệ.” | Flow observation ≠ approval | Purpose/destination checks |
| “Một source đã có inventory thì mọi flow từ nó covered.” | Edges/copies unknown | Independent flow coverage |
| “Đã báo 100% metrics thì có thể đóng security incident.” | Coverage ≠ access remediation | Incident evidence/verification |
| “Không cần lưu definition version.” | Metric không thể so sánh | Versioned contract and snapshots |
| “Metrics có nhiều decimals nghĩa chính xác.” | Unknown universe vẫn tồn tại | Confidence and rounded honest reporting |
| “Một false-positive scanner finding chứng minh mọi scanner không tin được.” | Error theo class/context | Ground-truth review and tuning |
| “Một synthetic test pass nghĩa production 100% covered.” | Runtime sources/permissions khác | Scoped test evidence |
| “Unknown external copies sau offboarding được coi removed.” | Không có evidence | Per-target pending/unknown |
| “Dữ liệu nào có classification cũng đã tối thiểu hóa.” | Field count/purpose/rights khác | Separate minimization metrics |

## 37. Lộ trình triển khai đo Inventory coverage

### 37.1. Giai đoạn 0 — Xác định phạm vi và mục tiêu

- Chọn **business questions**: assets chưa biết, owner gaps, sensitive-field risks, copies, retention.
- Chốt population sources độc lập và scope/environment/region.
- Chọn **canonical asset unit** và parent-child hierarchy.
- Định nghĩa metrics/quality gates/definitions version.
- Xác định classes/owner/purpose/data-flow/copy requirements.
- Thiết kế audience/access và privacy của catalog.
- Tránh yêu cầu scanner lấy raw customer contents khi không cần.

### 37.2. Giai đoạn 1 — Reference registry và discovery

- Kết nối organization cloud account and region registries.
- Đọc DB/warehouse/broker/object metadata.
- Reconcile IaC/services/data products.
- Thêm SSO/OAuth/procurement/SaaS sources.
- Thêm backup/DR/CI/test/AI model/tool registers.
- Canonicalize aliases và preserve provenance.
- Instrument scan health/pagination/sampling.
- Ghi population gaps và unscannable sources.

### 37.3. Giai đoạn 2 — Classification và ownership gates

- Mọi new data product có owner/purpose.
- Field-level metadata và data classes.
- Unknown sensitive fields fail/review before release.
- Owner attestation và recertification.
- Schema-change event review.
- Active vs retired asset states.
- Mandatory retention mapping theo classification.
- Accepted evidence sources/version/freshness.

### 37.4. Giai đoạn 3 — Flows, copies và processors

- API/event/ETL and data-sharing edges.
- Cache/index/DLQ/export chains.
- Backup/snapshot/DR vaults và KMS locations.
- SaaS processors/subprocessors and audit.
- AI prompt/embedding/output/evaluation artifacts.
- Test/staging/CI copies/provenance.
- Retention/deletion/hold propagation.
- Copy targets with separate verification state.

### 37.5. Giai đoạn 4 — Metrics platform và dashboard

- Versioned metric contract.
- Named reference snapshot and timing.
- Dedup canonical asset refs.
- PASS/FAIL/UNKNOWN/UNSCANNABLE/STALE status.
- NULL/N/A on empty denominator.
- Risk tiered/count and weighted reports.
- Population movement waterfall.
- Drill-down by asset owner/data class/region/type.
- Source health/recency indicators.
- Remediation backlog and overdue alerts.

### 37.6. Giai đoạn 5 — Change/CI integration và operation

- Provisioning/registry gates.
- Schema and data-product change gates.
- New SaaS/AI/processor onboarding triggers.
- Event-driven recertification.
- Synthetic scanner canaries and negative tests.
- Incident runbook for unregistered sensitive assets.
- Source credentials rotation and least-privilege tests.
- Periodic independent reference reconciliation.
- Report QA/review before executive publication.
- Retire outdated metrics/aliases without deleting needed evidence.

### 37.7. Rollout thay vì “big-bang 100%”

Bắt đầu với một bounded scope, ví dụ 3 production DBs/2 known SaaS services/1 backup vault, để đo precision/source health, sau đó mở rộng. **Đừng trình bày pilot coverage như toàn doanh nghiệp**. Mỗi scope expansion có thể làm tỷ lệ giảm nhưng tăng hiểu biết về rủi ro.

## 38. Definition of Done, SLI và acceptance criteria

### 38.1. Metric tính được không đồng nghĩa chương trình đã trưởng thành

Một pipeline trả `85%` đúng công thức nhưng missing SaaS accounts chưa đạt kỳ vọng về inventory. Một DoD cần cả **calculation correctness và source assurance**.

### 38.2. Acceptance criteria theo tầng

| Tầng | Điều kiện đạt trong scope | Bằng chứng |
|---|---|---|
| Definition | Unit, scope, denominator, state semantics versioned | Approved metric contract |
| Discovery | Expected accounts/regions/systems covered by healthy sources | Source inventory/health |
| Identity | Canonicalization and alias conflict resolution | Reconciliation tests |
| Evidence | Criteria verified, fresh, conflict handled | Criterion evidence snapshots |
| Security | Catalog/scanners least privilege and safe metadata | IAM/log/data inspection |
| Completeness | Unknown/unscannable and high-risk gaps visible | Coverage breakdown |
| Lifecycle | Retired sources/copies/retention treated appropriately | Copy graph and DR checks |
| Reliability | Pagination, retries, lag, missing API failures detected | Synthetic source tests |
| Governance | Owner, remediation, exception, recertification | Backlog and approvals |
| Reporting | Time/definition/population movement, no overclaims | Reviewed dashboard/export |

### 38.3. SLI definitions

Một vài SLI có thể là:
- `healthy_discovery_sources / expected_discovery_sources`.
- `eligible_known_assets_with_current_criterion_evidence / eligible_known_assets`.
- `new_assets_registered_within_policy_window / new_assets_detected`.
- `unclassified_high_risk_assets_count`.
- `unscannable_assets_count`.
- `overdue_gap_cases / open_gap_cases`.
- `flows_with_verified_recipient/purpose / known_in_scope_flows`.
- `known_copies_with_lifecycle_policy / known_in_scope_copies`.
- `new_source_schema_changes_reviewed_before_release / eligible_changes`.

Tất cả cần sample/reference quality; không dùng **zero expected sources** như zero missing coverage mà không review.

### 38.4. SLOs phải theo khả năng thực

Không áp một mục tiêu 100% mỗi ngày cho mọi vendor internal backups khi provider không có visibility. Có thể ưu tiên:
- Zero unknown owners trên new critical production stores (gate).
- Short verification lag cho critical schemas.
- No unapproved external share for restricted data (control).
- Defined cadence cho low-risk catalogs.
- Mandatory visibility of sources missing scan permissions.

Target cụ thể và acceptable residual risks do organization quyết định.

### 38.5. Việc còn UNKNOWN vẫn được ghi nhận

Một việc có blocker từ vendor API có thể hoàn thành effort engineering nhưng status trong inventory vẫn `UNVERIFIED`; report có owner/compensating evidence/next review, không tự biến thành PASS để đạt SLA.

### 38.6. Không kết luận compliance từ green dashboard

Inventory coverage trả lời **chúng ta biết và kiểm kê được bao nhiêu**. Quyết định tuân thủ collection minimization, lawful purpose, encryption, access, deletion, breach notification cần các nguồn và review riêng. Có thể liên kết metrics nhưng không gộp thành một lời khẳng định không có chứng cứ.

## 39. Checklist triển khai và review Inventory coverage

### 39.1. Scope và mẫu số

- [ ] Scope nêu rõ service, environment, accounts, regions và asset types.
- [ ] `menuLevel2` metric được định nghĩa bằng đơn vị rõ.
- [ ] Có independent expected/reference sources, không chỉ catalog.
- [ ] Có reconciliation expected/discovered/catalogued, không circular reasoning.
- [ ] Coi reference population là **observed/reconciled**, không tự toàn universe.
- [ ] Mỗi canonical asset có ID và aliases/provenance.
- [ ] Không double-count cùng asset qua IaC/CMDB/scanner.
- [ ] Không merge nhầm cùng display name qua accounts/regions.
- [ ] Parent resource coverage không tự inherit xuống fields.
- [ ] Table/bucket/topic/API/copy units được tách theo definition.
- [ ] New cloud accounts/regions được phát hiện và đưa vào scope review.
- [ ] Asset exclusions có owner/reason/approval/expiry.
- [ ] Unscannable/unknown assets không bị ẩn khỏi mẫu số.
- [ ] Empty reference population hiển thị N/A với reason.
- [ ] Source outage không được xem là population thật bằng 0.
- [ ] Retired asset còn copies có population riêng.

### 39.2. Classification và accountability

- [ ] Inventory có owners, technical custodians và purpose mappings.
- [ ] Owner tags không tự thành attested ownership.
- [ ] Owner recertification có timestamp/policy.
- [ ] Field-level/nested schema classification được review phù hợp.
- [ ] New JSON/free-text fields không tự bị coi PUBLIC.
- [ ] Scanner false positives/false negatives có controlled review.
- [ ] Sampling methodology/limitations được ghi.
- [ ] Unknown sensitivity không bị đánh giá low risk mặc định.
- [ ] Classification/owner/purpose evidence có source refs.
- [ ] Criterion freshness được kiểm theo risk.
- [ ] Label/purpose conflicts không bị auto PASS.
- [ ] Retention/hold/deletion mappings có evidence riêng.
- [ ] Composite coverage là intersection of mandatory criteria.
- [ ] Risk-weighted score đi kèm raw counts và uncovered critical list.

### 39.3. Flows, copies và data minimization

- [ ] Có mapping source→processor/recipient→destination.
- [ ] Data-flow edges được inventory riêng với asset nodes.
- [ ] Access actor/role/tenant/purpose được ghi theo scope cần thiết.
- [ ] Cache/search index/materialized view/warehouse copies được biết.
- [ ] Kafka topics, CDC, DLQ và backfill copies được bao phủ.
- [ ] Object exports, signed URLs, download metadata có lifecycle rules.
- [ ] Snapshots, backups, DR restore/KMS grants được xem xét.
- [ ] Source deletion không tự mark all copies deleted.
- [ ] Vendor/SaaS logs, support attachments và subprocessors được review.
- [ ] External internal copies không quan sát được mang status UNVERIFIED.
- [ ] CI/test/dev copies và provenance được inventory.
- [ ] Không tự phân loại test database là synthetic.
- [ ] AI prompts/chunks/embeddings/model outputs/tool flows được xét.
- [ ] Data class/copy/region status được xem ở recipient boundary.
- [ ] Inventory không tạo thêm raw PII copies qua content sampling.

### 39.4. Metrics engineering và chất lượng nguồn

- [ ] Có metric definition/ref và version.
- [ ] Numerator/denominator/time/source/units/cadence được giải thích.
- [ ] Không lấy % registered assets làm % toàn tổ chức.
- [ ] Coverage luôn kèm population snapshot ref.
- [ ] PASS/FAIL/UNKNOWN/UNSCANNABLE/STALE được báo tách.
- [ ] Zero denominator trả N/A, không mặc định 100%.
- [ ] SQL joins không nhân đôi assets do nhiều evidence rows.
- [ ] Tính asset-level intersection trước composite metrics.
- [ ] Source scan pagination/permissions/timeouts được test.
- [ ] Nguồn scanner có health/last_seen/last_verified/lag.
- [ ] Missing source không được coi “no assets found”.
- [ ] Có synthetic canaries test coverage của source.
- [ ] Coverage freshness theo từng criterion, không dùng UI refresh time.
- [ ] Snapshot report có consistent as-of time.
- [ ] Historical snapshots/definition versions cho comparability.
- [ ] Population added/removed/reclassified delta được phân tích.
- [ ] Metric trend giảm do discovery tốt hơn được giải thích.
- [ ] Không dùng averages giữa đơn vị khác mà thiếu phương pháp.
- [ ] Risk weighting được phê duyệt và không che critical gaps.
- [ ] Source confidence/sampling limitations được công bố.

### 39.5. Bảo mật và quản trị vận hành

- [ ] Scanner identity có quyền metadata tối thiểu cần thiết.
- [ ] Inventory/catalog dashboard có role-based read/export permissions.
- [ ] Asset paths và cloud topology không public không cần thiết.
- [ ] Không có raw subject IDs/emails/secrets trong metrics/logs.
- [ ] Evidence chỉ gồm safe refs và restricted vault khi cần.
- [ ] Historical inventory/snapshots có retention/audit-of-audit.
- [ ] SaaS processor nhận inventory metadata có purpose/region/recipient review.
- [ ] Unknown sensitive asset trigger risk triage.
- [ ] Gap cases có owner/due date/action/evidence status.
- [ ] Ticket closed không tự làm coverage PASS.
- [ ] Policy exceptions không tự thành verified evidence.
- [ ] Có change gates cho new resource/schema/SaaS/AI/backup.
- [ ] Có incident response cho shadow PII data và unauthorized sharing.
- [ ] Incident containment/deletion verified riêng với inventory registration.
- [ ] Đã kiểm thử synthetic positive/negative scenarios từ IC-T001..IC-T100.
- [ ] Content QA học thuật và publication được quản lý ở bước riêng.
- [ ] Báo cáo không nói “all enterprise data” khi chưa có đủ evidence.

## 40. Tổng kết: một phần trăm tốt bắt đầu từ mẫu số trung thực

Hãy hỏi sáu câu trước khi công bố **Inventory coverage**:

1. **What is the universe?** Những accounts, regions, SaaS, data products, fields, flows, copies và môi trường nào nằm trong phạm vi? Những nguồn nào chứng minh population, nguồn nào còn không nhìn thấy?
2. **What is counted?** Canonical asset, dataset, field, flow, copy hay subject? Mỗi alias có được deduplicate đúng không?
3. **What counts as PASS?** Chỉ discovered/registered, hay đã có owner, classification, purpose, retention, copy/access evidence và freshness đủ theo policy?
4. **How current and reliable?** Timestamp, scanner reachability, sampling, evidence confidence, missing source và unknown state được biểu diễn thế nào?
5. **What changed?** Coverage tăng/giảm do xử lý gaps thật, thay mẫu số, new shadow discoveries, stale evidence, policy version hay asset retirements?
6. **What must happen next?** Asset/copy nào high-risk chưa được quản trị, ai sở hữu remediation, kiểm chứng cuối cùng, retention/deletion và incident obligations ra sao?

**Ghi nhớ:** **Inventory coverage không phải số dòng đã nhập trong data catalog chia cho chính số dòng đó.** Một metric có giá trị phải bắt đầu từ **reference population độc lập và được reconciliation**, ghi **tử số/mẫu số/đơn vị/thời điểm/version** rõ ràng, giữ **UNKNOWN, UNSCANNABLE, STALE** trong trạng thái minh bạch, xác minh **owner–classification–purpose–retention–data flows–copies**, và kiểm soát **scanner health, data minimization cùng quyền riêng tư của chính inventory**. Tỷ lệ giảm khi tìm thêm shadow assets có thể là tiến bộ; tỷ lệ cao khi bỏ qua SaaS, AI, logs, backup hoặc test copies có thể chỉ là ảo giác. **Chỉ kết luận mức độ bao phủ trong phạm vi đã xác minh**, không dùng một điểm 100% để tuyên mọi dữ liệu đã được biết, mọi quyền đã đúng hoặc mọi bản sao đã được xóa.











