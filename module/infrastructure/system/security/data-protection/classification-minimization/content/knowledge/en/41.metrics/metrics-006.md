# Data copy count — Đo lường và kiểm soát số bản sao dữ liệu trong toàn bộ vòng đời

## 1. Data copy count là gì?

**Data copy count** là chỉ số phản ánh **bao nhiêu bản sao dữ liệu đang được giữ, ở đâu, thuộc mục đích nào và trong trạng thái vòng đời nào**, tính trong một phạm vi tài sản và thời điểm được định nghĩa rõ. Trong quản trị dữ liệu, chỉ số này hỗ trợ phát hiện việc lưu trữ dư thừa, mất kiểm soát bản sao, chia sẻ rộng hơn cần thiết, overretention, rủi ro xóa không triệt để và sự thiếu hụt của data inventory.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, số lượng bản sao không phải một con số storage đơn giản. Nó liên quan trực tiếp đến **kiểm kê, phân loại độ nhạy, nhãn dữ liệu, mục đích xử lý, phạm vi bên nhận, masking, hạn chế tạo bản sao, retention, xóa dữ liệu, bảo vệ logs, backups và dữ liệu thử nghiệm**.

Ví dụ cùng một bộ hồ sơ đơn hàng có thể tồn tại đồng thời dưới những hình thức khác nhau:

~~~text
Source order database
  ├── read replica
  ├── approved disaster-recovery backup
  ├── analytical warehouse export
  │     ├── materialized BI extract
  │     └── CSV shared to vendor
  ├── staging restore for debugging
  │     ├── developer Docker volume
  │     └── CI test artifact
  └── event stream
        ├── Kafka retained events
        ├── dead-letter queue
        └── downstream search index
~~~

Nếu chỉ nhìn ba bảng trong source database rồi nói “có một bản sao”, tổ chức đã bỏ qua các copies được phục vụ hoặc giữ ở nhiều hệ thống. Nhưng nếu tính mọi data block của một backup tăng dần thành một “bản sao độc lập” thì số lượng lại bị thổi phồng. **Muốn so sánh hoặc đặt ngưỡng, phải công bố quy tắc đếm, đơn vị và nguồn bằng chứng.**

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Định nghĩa một copy entity, một dataset, một representation, một recipient và một physical replica.
2. Phân biệt **logical data copy count**, **physical storage replica count**, **subject footprint** và **derived-data copy count**.
3. Xây copy registry và lineage graph có định danh ổn định, owner, classification, purpose, tenant, retention và copy relationships.
4. Tính active copies, unnecessary copies, orphan copies, expired copies và copy amplification trên một phạm vi hợp lệ.
5. Giải thích vì sao count = 0 trong inventory không chứng minh tuyệt đối không còn copy.
6. Thiết kế discovery và telemetry cho source databases, exports, cloud object versions, backups, CI, local dev, logs, brokers, SaaS và AI.
7. Quản lý sai số, độ bao phủ, unknown copies, độ trễ cập nhật và historical snapshots của metric.
8. Dùng SQL và policy as code để tạo báo cáo theo classification, purpose, owner, system và retention.
9. Thiết kế alert và quy trình xử lý khi copies phát sinh vượt mục đích hoặc không còn owner.
10. Kiểm thử việc đếm, đối soát, xóa và phục hồi mà không tự tạo thêm raw sensitive data.

### 1.2. Điều không nên kết luận từ một chỉ số

- **Nhiều bản sao** không tự là sai: một hệ thống có thể cần nhiều replicas hoặc backups theo mục tiêu phục hồi đã phê duyệt.
- **Ít bản sao** không tự an toàn: một copy public chứa hồ sơ nhạy cảm có thể nguy hiểm hơn nhiều copies được quản trị tốt.
- **Count giảm** không tự chứng minh dữ liệu đã bị xóa khỏi backup, export, cache, bên thứ ba hoặc thiết bị cá nhân.
- **Count = 0** từ API inventory không chứng minh mọi vật lý bytes hay file đã biến mất, nếu coverage thiếu hoặc backend có delayed deletion.
- **Tối ưu copy count** không được phá legal hold, disaster recovery, evidence hoặc dữ liệu cần giữ hợp lệ.

## 2. Một “data copy” là gì? Định nghĩa đơn vị đếm

Không tồn tại một định nghĩa duy nhất phù hợp mọi công nghệ. Cần đặt một **measurement contract** trước khi tính.

| Khái niệm | Ví dụ | Vai trò khi đếm |
|---|---|---|
| **Source dataset** | `orders` trong database chính | Tài sản gốc hoặc logical dataset |
| **Logical copy** | QA database clone có thể được query độc lập | Một bản sao phục vụ riêng |
| **Physical replica** | Storage replica tại vùng khác | Một bản lưu phục hồi/vật lý |
| **Version** | Object V1/V2 cùng key | Có thể là bản tồn tại riêng theo retention |
| **Snapshot** | DB/volume snapshot tại T0 | Đếm theo snapshot identity và policy |
| **Incremental block set** | Changed blocks phụ thuộc snapshot trước | Không tự là full logical dataset |
| **Export** | CSV/Parquet/JSON download | Copy mới nếu chứa dữ liệu thuộc scope |
| **Materialized view/index** | Search index của khách | Derived representation có lưu dữ liệu |
| **Cache** | Redis key/edge cached response | Copy có TTL, scope và mức liên kết |
| **Event record** | Kafka order/customer event | Đơn vị event; không mặc nhiên là full dataset |
| **Backup archive** | Retained backup set | Có thể có copy theo restore point |
| **Third-party copy** | SaaS contact / partner export | Đã đến recipient khác |
| **Local copy** | File/dataset trên laptop QA | Có thể thiếu centralized discovery |
| **Nonmaterialized view** | SQL view tính khi query | Không tự là bản lưu dữ liệu độc lập |
| **Reference/alias** | Shortcut/link trỏ về object | Không luôn tạo copy mới |
| **Encrypted representation** | Ciphertext cùng dữ liệu | Cần quyết định có physical copy hay không |
| **Redacted/aggregated derivative** | KPI cohort hoặc PDF đã mask | Có thể còn linkable và cần count |

### 2.1. Copy entity phải có định danh và scope

Một copy entity là **một representation có thể tồn tại hoặc được phục vụ độc lập trong một storage/recipient boundary đã xác định**, gắn với source lineage, identity, retention và trạng thái. Khả năng độc lập không nhất thiết đồng nghĩa full physical bytes riêng: copy-on-write clone có thể chia sẻ blocks nhưng có data lifecycle và access riêng.

### 2.2. Không coi mỗi row của dataset là một copy

Nếu warehouse chứa 1 triệu order rows từ source, tùy measurement contract đó là **một logical dataset copy**, không phải 1 triệu copies. Nếu đo `subject-copy footprint`, cần một metric khác tính bao nhiêu **copy locations** chứa một subject hoặc data categories của subject.

### 2.3. Không đồng nhất reference với bản sao

Một symlink, object alias hoặc pointer có thể không tạo data persistence mới. Nhưng **một public link** mở rộng quyền truy cập tới một copy vẫn là security event quan trọng. Tách metric `copy_count` với `exposure_surface_count` hoặc `external_access_grant_count`.

### 2.4. Một data transformation vẫn có thể là copy nhạy cảm

Tokenized customer IDs, masked contact columns, embeddings, feature store hoặc aggregated cells có thể giữ khả năng liên kết. Đừng tự bỏ derivative khỏi inventory vì “không còn raw”; gắn classification theo transformation và risk review, rồi quyết định nó có thuộc scope của copy-count metric hay một derivative-specific metric.

## 3. Bốn cấp độ đo đếm cần tách riêng

### 3.1. Logical copy count

Đếm các **stored logical representations** của một dataset/source ở các systems/recipients, theo quy tắc một target resource/representation identity là một copy. Phù hợp theo dõi data minimization, purpose và số nơi cần reconcile deletion.

### 3.2. Physical replica/version count

Đếm số objects, versions, snapshots hoặc physical replica entities theo provider semantics. Có ích cho retention/DR/cost nhưng dễ double count nếu một logical copy có nhiều incremental versions hoặc blocks chung.

### 3.3. Subject-data location count

Với một synthetic subject hoặc subject scope được xác định, đếm bao nhiêu logical locations còn chứa data của subject đó hoặc derived identifiers. Cần metadata lineage/access; không nên quét raw PII toàn tổ chức chỉ để tính subject count.

### 3.4. Access/distribution footprint

Đếm recipients, external accounts, share links, downloads hoặc active access grants. Đây là **metric liên quan nhưng khác data copy count**. Một document chỉ tồn tại ở một storage object nhưng có 200 public links không đồng nghĩa có 201 stored copies. Ngược lại, 200 downloads có thể tạo nhiều bản sao ngoài khả năng quan sát.

### 3.5. Ví dụ phân biệt

Giả sử dataset `orders-test` có:

- Source table trong database chính.
- Một read replica đang hoạt động.
- Hai restore points đã duyệt, dùng incremental storage.
- Một independent QA clone.
- Một warehouse materialized extract.
- Một vendor CSV download đã xác nhận.
- Một nonmaterialized SQL view và một shared link tới source object.

Nếu measurement contract xem read replica, hai snapshots, QA clone, warehouse và vendor copy là **từng logical copy riêng**, cộng source sẽ là 7 copies. Nếu chỉ tính **non-source copies**, kết quả là 6. Nếu snapshots được đo riêng theo restore point thay vì tính trong logical serving copies, chỉ số logical serving count sẽ thấp hơn. Không có con số nào “đúng” khi chưa nêu contract; không dùng ví dụ làm công thức áp cho mọi hệ thống.

## 4. Measurement contract cho Data copy count

Định nghĩa phải được version hóa và có người sở hữu, vì thay quy tắc đếm có thể làm biểu đồ nhảy dù không có copy nào sinh/xóa.

~~~yaml
data_copy_count_contract:
  metric_id: data_logical_copy_count
  version: v1
  owner: data-governance
  observation_type: inventory_snapshot
  grain: dataset_ref_x_copy_ref_x_observation_time
  unit: logical_copies
  scope:
    include_source: true
    include_approved_backups: true
    include_known_external_recipients: true
    include_derived_linkable_representations: true
    include_local_dev_copies_when_registered: true
    exclude_pure_references_without_stored_data: true
    exclude_virtual_views_without_materialization: true
  unique_identity:
    - source_dataset_ref
    - copy_ref
    - representation_kind
  status_in_count:
    - active
    - retained
    - pending_deletion
    - held
  excluded_states:
    - verified_deleted_for_declared_scope
  unknown_scope: report_separately
  publish_with:
    - coverage_ratio
    - last_reconciled_at
    - definition_version
    - incomplete_provider_list
~~~

Đây là policy/metric contract minh họa, không phải thư viện metrics có sẵn. Nếu hệ thống hiện tại coi mọi snapshot là separate asset, phải ghi rõ **đơn vị** và chỉnh contract khi so sánh với đơn vị khác.

### 4.1. Phạm vi là ranh giới dữ liệu và thời gian

Metric của tenant A, bộ dữ liệu contact, tính lúc 09:00 UTC và chỉ gồm active + retained copies khác metric của toàn công ty tính cuối tháng. Mỗi điểm phải có scope, cutoff và time semantics.

### 4.2. Copy count là một inventory stock metric

`copies_at_time(t)` đo **số copies tồn tại/được biết tại mốc t**. `copies_created_during_period`, `copies_verified_deleted_during_period` là **flow metrics**. Không cộng số created và deleted để suy count chính xác nếu có unknown discovery, reassignment, dedup hoặc sự kiện đến muộn mà không reconcile.

### 4.3. Không lấy count từ số lần gọi export API

Một export request có thể fail, tạo nhiều files, bị retry, có vendor nhận duplicate hoặc chỉ tạo pre-signed URL không có object mới. Count từ **materialized entities đã xác minh** và copy lineage, không chỉ từ API attempts.

## 5. Copy inventory: schema dữ liệu chuẩn hóa

### 5.1. Trường tối thiểu

| Field | Ý nghĩa |
|---|---|
| `copy_ref` | ID ổn định trong copy registry |
| `source_dataset_ref` | Dataset lineage gốc |
| `parent_copy_ref` | Nguồn sao chép trực tiếp nếu biết |
| `representation_kind` | raw/masked/tokenized/aggregate/backup/event/index |
| `provider_ref` | System/provider chứa copy |
| `location_ref` | Resource/account/region/bucket/table/cluster |
| `recipient_ref` | Team/vendor/tenant hoặc workload |
| `owner_ref` | Chủ sở hữu trách nhiệm |
| `tenant_scope_ref` | Tenant/organization scope |
| `classification` | Nhãn theo content/provenance |
| `purpose_ref` | Mục đích được phê duyệt |
| `approval_ref` | Quyết định cho việc tạo/chia sẻ |
| `created_at` | Thời điểm xác minh tạo |
| `last_observed_at` | Lần quan sát gần nhất |
| `retention_policy_ref` | Rule giữ/xóa |
| `hold_ref` | Nghĩa vụ giữ nếu có |
| `state` | Active/pending/retained/verified deleted/unknown |
| `confidence` | Source và độ tin cậy |
| `evidence_ref` | Link được bảo vệ tới bằng chứng metadata |

### 5.2. Copy record YAML minh họa

~~~yaml
data_copy:
  copy_ref: cp-opaque-42
  source_dataset_ref: catalog/commerce-customer-profile
  parent_copy_ref: cp-opaque-source
  lineage_transform_ref: transformations/approved-support-projection-v2
  representation_kind: masked_export
  provider_ref: managed-object-storage
  location_ref: protected-project/export-object-opaque-42
  environment: test
  tenant_scope_ref: TENANT-TEST-A
  recipient_ref: approved-support-team
  owner_ref: customer-operations
  classification: confidential
  purpose_ref: support-incident-42
  approval_ref: data-copy-approval-42
  created_at: 2026-11-30T09:00:00Z
  last_observed_at: 2026-11-30T09:05:00Z
  retention_policy_ref: policies/support-export
  hold_ref: none_verified_for_scope
  state: active
  observed_by_ref: object-inventory-adapter-v3
  evidence_ref: protected/evidence/copy-42
  raw_customer_values_in_inventory: false
~~~

Các mã định danh có thể vẫn nhạy cảm do liên kết; dùng opaque refs và quyền catalog phù hợp. Không lưu raw email, phone, signed object URLs hoặc SQL dump để “chứng minh copy tồn tại”.

### 5.3. Có nguồn gốc chưa chắc có owner

Một file được tạo bởi service account có creator rõ nhưng không có business/data owner. Đừng gán creator tự động là owner chịu trách nhiệm; cần state `OWNER_MISSING` và follow-up. Nếu copy đã offboarded, có thể phải tìm owner hợp đồng/vendor thay vì admin cuối chỉnh resource.

### 5.4. Unknown không được tự đặt thành absent

Một share drive không thể được quét vì thiếu quyền, một vendor chưa trả confirmation hoặc một laptop offline cần biểu diễn `UNKNOWN/NOT_VERIFIED`. Không tự tạo copy giả để phóng đại count, nhưng **không tính unknown là 0** khi diễn giải kết quả.

## 6. Copy lineage graph: tránh đếm trùng và bỏ sót

### 6.1. Mô hình quan hệ

~~~mermaid
flowchart TD
  A["Source customer DB"] --> B["Read replica"]
  A --> C["Incremental backup chain"]
  A --> D["Approved analytics extract"]
  D --> E["Materialized dashboard"]
  D --> F["External vendor CSV"]
  A --> G["Support search index"]
  A --> H["Staging restore"]
  H --> I["Local Docker volume"]
  H --> J["CI artifact"]
  A --> K["Kafka customer events"]
  K --> L["DLQ"]
~~~

Một cạnh nghĩa là **có quan hệ phát sinh/sao chép**; không mặc định rằng cả hai nodes chứa dữ liệu giống hệt. Một source có thể cung cấp fields ít hơn cho vendor và thừa hưởng classification sau masking.

### 6.2. Chống double count bằng identity, không bằng hash toàn file

Hai datasets có hash giống nhau nhưng ở hai recipients/storage khác nhau vẫn là **hai copies quản trị khác nhau**. Một object có hai aliases trỏ cùng resource có thể chỉ là một copy. Content hashes có thể phục vụ dedupe evidence nhưng không đủ xác định recipient/location/lifecycle, và hash của sensitive data có thể linkable.

### 6.3. Logical dedupe keys

~~~text
copy_identity =
  provider/account/workspace
  + stable resource identifier
  + representation/version boundary
  + independent recipient/lifecycle boundary
~~~

Hệ thống cần map các provider-specific IDs sang `copy_ref` và giữ history khi resource rename/move. Không lấy mutable filename hoặc display title làm duy nhất identity.

### 6.4. Phân biệt fan-out và sao chép cùng resource

Một dataset được replicated tới ba cloud regions thường tạo ba physical copy targets; một object có ba share links chỉ tạo ba **access paths**, không tự là ba stored copies. Một SaaS data pipeline gửi 1 triệu events tới Kafka có thể là một event stream copy location; khi cần thống kê số messages, dùng metric khác.

### 6.5. Đồ thị phải biểu diễn missing edges

Nếu biết vendor nhận export nhưng không biết họ tạo search indexes/backups nào, gắn trạng thái `DOWNSTREAM_COPY_SCOPE_UNKNOWN`. Không tự khẳng định vendor chỉ có một bản sao chỉ vì DPA ghi một recipient.

## 7. Discovery: lấy dữ liệu đếm từ đâu?

Không nên đếm copies bằng một phương pháp duy nhất. Kết hợp **inventory APIs, data lineage, creation/deletion events, retention systems và reconciliation**.

| Nguồn discovery | Copy có thể tìm thấy | Giới hạn |
|---|---|---|
| Database catalogs/managed DB APIs | Replicas, clones, snapshots, restore resources | Không thấy exports đã tải về |
| Object storage APIs | Objects, versions, replicas, lifecycle | Có thể thiếu recipient/download |
| File/collaboration SaaS | Files, folders, links, versions | Permissions khác stored copies |
| Cloud IAM/resource inventory | Shared snapshots, account grants | Không đủ xác định data content |
| Container/Kubernetes | Volumes, PV, VolumeSnapshots, images | Backend storage/backup ngoài cluster |
| CI/CD providers | Build artifacts, screenshots, logs, caches | Runner/device copies và provider retention |
| Git/repository APIs | Repo versions, files, binary artifacts | Forks/mirrors ngoài quyền |
| Data warehouse/BI | Tables, materialized views, extracts | Views ảo và caching cần phân biệt |
| Kafka/queues | Topics/retained streams, DLQ, archives | Số event != số dataset copies |
| APM/SIEM | Raw/derived log representations | Vendor retention và exporter copies |
| Vendor management/DPA | Known third-party recipients | Contract có thể không nêu per-copy locations |
| Data pipeline lineage | Source→target transformations | Không tự xác nhận target còn tồn tại |
| Endpoint management | Managed local files/volumes trong scope | Không được tùy ý đọc thiết bị cá nhân |
| Deletion receipts | Target đã được vendor xử lý | Semantics và scope cần kiểm |
| Backup catalogs | Restore points, replicas, retention | Không đồng nghĩa backup đã được physical purge |

### 7.1. Phân biệt nguồn **authoritative** và nguồn **suy luận**

Một cloud API xác nhận resource hiện hữu có giá trị khác một event “export requested”. Một workflow ticket nói “file đã xóa” có giá trị khác xác nhận resource không còn qua provider API. Gắn evidence type và confidence, không ép cùng certainty.

### 7.2. Không dùng data scanner tạo thêm bản sao

Một scanner tải raw customer DB về máy phân tích để đếm copies có thể biến bản thân monitoring thành nguồn tạo copy mới. Ưu tiên metadata APIs, manifests, fingerprints được phép, aggregate counters và kiểm tra classification tại source. Nếu phải inspect content, làm trong protected scope và không log/export dữ liệu thô.

### 7.3. Phạm vi thẩm quyền trên thiết bị nhân viên

Chỉ kiểm tra managed workspaces hoặc endpoint inventories trong quyền và chính sách đã được chấp thuận. Không quét toàn bộ ổ đĩa/ảnh/đám mây cá nhân để tìm bản sao nếu không có thẩm quyền. Unknown local copies cần được báo là gap, không lấy đó làm lý do xâm phạm dữ liệu cá nhân của nhân viên.

## 8. Trạng thái vòng đời của một bản sao

Một copy có thể tồn tại nhưng không còn được dùng, đang được xóa, hoặc được giữ hợp lệ. Metric phải giữ thông tin này, không chỉ tổng counts.

~~~text
CREATION_REQUESTED
  -> MATERIALIZED_OBSERVED
  -> ACTIVE_FOR_APPROVED_PURPOSE
  -> RETENTION_OR_PURPOSE_REVIEW
  -> ELIGIBLE_FOR_DISPOSITION
  -> DELETE_REQUESTED
  -> PROVIDER_ACKNOWLEDGED
  -> LOGICAL_ABSENCE_VERIFIED
  -> BACKUP_OR_REPLICA_RECONCILIATION
  -> VERIFIED_DELETED_FOR_DECLARED_SCOPE
~~~

Các nhánh khác gồm `RETAINED_WITH_REASON`, `ON_LEGAL_HOLD`, `OWNER_UNKNOWN`, `COPY_LOCATION_UNKNOWN`, `PARTIALLY_VERIFIED` và `FAILED_NEEDS_REVIEW`.

### 8.1. Đếm những trạng thái nào?

Nếu metric là **currently retained logical copies**, thường đếm `ACTIVE`, `RETAINED_WITH_REASON`, `ON_HOLD`, `PENDING_DELETE` và những copies đã được quan sát còn tồn tại. Không xóa một copy khỏi count chỉ khi `DELETE_REQUESTED` hoặc API trả `202 Accepted`.

### 8.2. Xóa logical copy và xóa physical bytes không đồng thời

Một object bị hidden bởi delete marker, một DB snapshot API trả success hoặc một SaaS contact bị soft-deleted có thể vẫn có versions/backups/recycle bins. Vì vậy cần phân biệt **logical visibility**, **active copy retained**, **physical storage version**, **provider declaration** và **deletion scope verified**.

### 8.3. Một copy được giữ theo hold vẫn phải hiển thị

Không loại bản sao bị legal hold khỏi total count chỉ vì không đủ điều kiện xóa. Gắn state/exception để người xem biết vì sao số bản sao còn tồn tại và quyền truy cập có được thu hẹp hay không.

### 8.4. Không tự gộp “unknown” với “pending”

`PENDING_DELETE` là copy đã biết và đã có yêu cầu xử lý. `UNKNOWN_COPY_SCOPE` là chưa biết số bản hoặc recipient. Chỉ số "pending 3" và "unknown vendor scope" có ý nghĩa khác nhau; metric phải nêu riêng.

## 9. Các chỉ số trọng tâm và công thức minh họa

Đặt `D` là tập source datasets trong scope, `C(d,t)` là tập copy identities **đã được xác minh và còn trong các trạng thái được tính** của dataset `d` tại thời điểm `t`. Các công thức dưới đây là measurement design, không phải SQL/PromQL trực tiếp.

### 9.1. Data copy count

\[
\operatorname{CopyCount}(d,t)=|\operatorname{distinct}(C(d,t))|
\]

Nếu cùng một copy có hai discovery events, chỉ tính một lần theo stable identity.

### 9.2. Non-source copy count

\[
\operatorname{NonSourceCopies}(d,t)=
|\{c\in C(d,t): c.\mathrm{isSource}=\mathrm{false}\}|
\]

Giúp phân biệt source chính với số copies phát sinh. Nếu không xác định được source hoặc multi-master architecture, ghi `SOURCE_IDENTITY_REVIEW` thay vì tự chọn.

### 9.3. Copy amplification factor

\[
\operatorname{Amplification}(d,t)=
\frac{\operatorname{CopyCount}(d,t)}
     {\operatorname{SourceCount}(d,t)}
\]

Khi source count=1 thì amplification = copy count. Nếu source count=0 hoặc metric định nghĩa multi-source/dedup khác, không chia cho 0; trả `N/A` và review contract. Không cộng chỉ số factor trung bình bừa bãi mà bỏ qua trọng số/coverage.

### 9.4. Copies by risk or status

Các lát cắt thường hữu ích:

- `active_copy_count`: copies đang active/phục vụ purpose.
- `expired_copy_count`: copies đã quá approved retention mà không có hold/exemption đúng.
- `unapproved_copy_count`: copies đã biết không có approval hợp lệ.
- `orphan_copy_count`: thiếu owner/source/purpose mapping.
- `third_party_copy_count`: known recipient copies ở ngoài phạm vi tổ chức.
- `sensitive_copy_count`: copies có classification thuộc mức được policy định nghĩa nhạy cảm.
- `pending_delete_count`: copies đã yêu cầu xóa nhưng chưa đủ evidence.
- `held_copy_count`: copies retained do legal/records/DR obligation.
- `unknown_scope_count`: number of inventory targets/provider accounts chưa đánh giá, **không phải số copies thực**.

### 9.5. Coverage kèm số đếm

Một tỷ lệ bao phủ inventory đơn giản:

\[
\operatorname{Coverage}(t)=
\frac{\text{in-scope inventory targets successfully evaluated}}
     {\text{all known in-scope inventory targets}}
\]

Tỷ lệ này đo coverage **trong các targets đã biết**, không bảo đảm không có shadow IT/unregistered vendor. Cần công bố phạm vi và nguồn tìm unknown assets.

### 9.6. Trend phải giải thích thay đổi định nghĩa

`CopyCount` tăng có thể do phát hiện thêm vendor cũ, không do dữ liệu mới được sao chép. Giảm có thể do mất quyền scan, không do xóa. Dashboard nên phân biệt **newly created**, **newly discovered historical**, **verified deleted**, **reclassified**, **deduplicated** và **temporarily unobservable**.


## 10. Phân loại và mức độ rủi ro: một bản sao không giống bản sao khác

Một số bản sao tồn tại hợp lệ trong vault backup hạn quyền, một số là CSV trên public link hoặc dữ liệu khách ở laptop không quản lý. Tổng số copies đơn thuần không thể phản ánh thứ tự xử lý.

### 10.1. Risk dimensions

| Yếu tố | Câu hỏi phân tích |
|---|---|
| Classification | Có PII, credentials, tài chính, dữ liệu hợp đồng hoặc free text? |
| Purpose | Copy còn phục vụ mục đích được duyệt không? |
| Recipient | Internal restricted, third party, public, unknown? |
| Effective access | Access được giới hạn theo tenant/role hay rộng hơn? |
| Transformation | Raw, masked, pseudonymized, aggregate hay genuinely anonymized? |
| Volume | Full dataset, 10 rows hay vài field? |
| Duration | Giữ bao lâu, có quá hạn hay hold? |
| Recoverability | Copy có thể restore, replay hoặc download? |
| Replication | Có versions, subprocessor, replicas hoặc offline copies? |
| Assurance | API verified, provider attestation, inferred hay unknown? |
| Deletion scope | Có thể xóa chọn lọc hay shared physical storage? |
| Data freshness | Copy chứa dữ liệu đã xóa/label đã nâng mức? |

### 10.2. Số copies và weighted exposure không được trộn

Có thể lập `risk_weighted_copy_score` do tổ chức định nghĩa, ví dụ raw-confidential-external có mức đánh giá cao hơn synthetic fixture nội bộ. Nhưng đây là **điểm rủi ro nội bộ**, không phải count đơn vị copies. Báo riêng:

~~~text
known_copy_count = 18 logical copies
known_unapproved_copy_count = 3 copies
risk_weighted_copy_score = 57 arbitrary policy points
inventory_coverage = 90% of known targets
critical_unknown_provider_scopes = 2
~~~

Số liệu chỉ minh họa. Không gọi `57` là “57 bản sao”, không đặt trọng số rồi kết luận mặc định rằng nó phản ánh risk thực nếu chưa hiệu chỉnh và kiểm nghiệm.

### 10.3. Data minimization ở mức sao chép

Một non-source copy có thể được giảm bằng:
- Không tạo export nếu recipient chỉ cần API query scoped.
- Chỉ xuất allowed columns/rows/time range.
- Thay raw production bằng synthetic data trong development/testing.
- Sử dụng ephemeral workspace và TTL.
- Gộp trùng copies không cần nếu không phá isolation/purpose.
- Xóa/archive theo retention đúng điều kiện.
- Hạn chế logs/headers/AI prompts và SDK auto-capture.
- Quản trị downstream recipient và subprocessor copies.

### 10.4. Không tối ưu mù theo số lượng nhỏ nhất

Giảm từ ba DR backups xuống một có thể làm hỏng recovery point objectives. Xóa retention-held logs có thể phá yêu cầu pháp lý/điều tra. **Chỉ tối ưu những bản sao không còn mục đích hoặc vượt scope** sau approval và dependency review; các bản sao cần giữ phải được ghi rõ lý do.

## 11. Purpose và recipient mapping cho copy metrics

### 11.1. Mỗi copy phải trả lời được “để làm gì”

| Copy | Purpose mẫu | Điều kiện giới hạn |
|---|---|---|
| Primary DB | Operational transactions | RLS và authz |
| Read replica | Read scaling/HA | Approved regions và IAM |
| DR backup | Restore | Retention/recovery objectives |
| BI extract | Approved reporting | Projection, small-group controls |
| QA dataset | Regression testing | Synthetic/masked, TTL |
| Support export | Investigate one case | Scoped fields, recipient, expiry |
| Delivery vendor | Fulfill shipment | Contract fields, deletion confirmation |
| Kafka event archive | Event replay/operations | Data minimization, retention |
| SIEM logs | Security monitoring | No raw credentials/PII |
| AI evaluation dataset | Approved evaluation | Consent/purpose, restricted recipients |
| Search index | Authorized search | Field/row permissions và deletion gates |

Một copy cùng format có thể phục vụ nhiều mục đích hợp lệ, nhưng phải tách những use cases và quyền; không lấy “có một purpose bất kỳ” làm căn cứ giữ toàn bộ dữ liệu vô hạn.

### 11.2. Không dùng owner làm proxy cho approved purpose

Một database owned by QA chưa chắc được phép giữ production customer data; một vendor có hợp đồng chưa chắc được phép nhận toàn bộ profile. Metric `unapproved_copy_count` dựa **approval và actual data/recipient scope**, không chỉ owner hoặc hợp đồng tổng.

### 11.3. Theo dõi purpose transitions

Khi incident đóng hoặc regression test kết thúc, copy có thể chuyển từ `ACTIVE` sang `ELIGIBLE_FOR_DISPOSITION`. Một phép đếm hữu ích theo dõi copies **sau ngày đóng purpose** và thời gian tồn tại tới verification; không chỉ nhìn tuổi file.

### 11.4. Shared multi-purpose copies

Một shared analytics warehouse chứa data nhiều teams không thể tự xóa toàn warehouse khi một purpose kết thúc. Có thể cần targeted deletion, restricted views hoặc restructure per-purpose datasets. Measurement contract nên ghi **shared target** và purpose relationships để không xử lý sai.

## 12. Multi-tenant data copies và phạm vi quyền

Một single backup hoặc CSV có thể chứa tenants A/B/C. Nếu người dùng hỏi "có bao nhiêu copies dữ liệu của tenant A?", không phải cứ nhìn `copy_ref` là biết.

### 12.1. Hai metric khác nhau

- **Global copy entity count**: mỗi logical copy target tính một lần bất kể chứa bao nhiêu tenants.
- **Tenant-to-copy membership count**: với mỗi tenant T, đếm những copy targets có dữ liệu của T.

Tổng tenant-copy memberships có thể lớn hơn global copy count do một copy chứa nhiều tenants. Không cộng hai metric mà không giải thích grain.

### 12.2. Example

~~~text
Copy C1: orders DB contains tenant A and B
Copy C2: tenant A analytics extract
Copy C3: tenant B QA dataset

Global copy entities = 3
Tenant A copy membership = 2 (C1, C2)
Tenant B copy membership = 2 (C1, C3)
Sum of tenant memberships = 4, not 3
~~~

### 12.3. Tránh lộ thông tin tenant khác trong metrics

Một tenant không nên được xem copy IDs, names, regions, retention/legal hold hoặc recipient của tenant khác. Dùng trusted authorization, data aggregation và scope filters trên server. Metric dashboard cũng là một data product cần classification và access control.

### 12.4. Không tin tenant header do client tự khai

Nếu app/API nhận `X-Tenant-Id` từ client, kiểm nó với trusted identity và resource membership trước khi trả numbers. Một copy list có thể tiết lộ sự tồn tại của data assets dù không trả nội dung.

## 13. Events tạo và xóa copy: instrumentation ở điểm phát sinh

Đếm cuối kỳ bằng quét inventory có thể không bắt kịp bản sao vừa tạo/xóa. Thêm **copy lifecycle events** tại nơi tạo hoặc nhận dữ liệu để cập nhật gần thời gian thực.

### 13.1. Các sự kiện nên có

- `copy.create.requested` — job yêu cầu tạo copy; chưa đếm là materialized.
- `copy.materialized` — target existence được xác minh.
- `copy.shared` — mở recipient/access path; không luôn tạo data copy.
- `copy.transform.completed` — derivative representation được lưu.
- `copy.restore.completed` — tạo restored database hoặc environment mới.
- `copy.transfer.acknowledged` — bên nhận báo đã tiếp nhận; cần map copy state.
- `copy.retention.reviewed` — thay mục đích/giữ/xóa.
- `copy.delete.requested` — gửi deletion, vẫn chưa bỏ khỏi retained count.
- `copy.delete.acknowledged` — provider phản hồi theo semantics.
- `copy.logical_absence.verified` — không còn qua path được kiểm.
- `copy.deletion_scope.verified` — hoàn tất target-level controls theo declared scope.
- `copy.discovered.historical` — phát hiện copy vốn đã có từ trước.
- `copy.owner.or_lineage.changed` — metadata thay đổi, không tạo copy mới.
- `copy.inventory.unknown` — adapter thiếu coverage.
- `copy.recreated.by_restore` — dữ liệu hồi sinh cần review.

### 13.2. Sự kiện JSON có cấu trúc

~~~json
{
  "event_ref": "evt-copy-opaque-42",
  "event_type": "copy.materialized",
  "copy_ref": "copy-opaque-42",
  "source_dataset_ref": "catalog/customer-profiles",
  "parent_copy_ref": "copy-source-opaque",
  "representation_kind": "masked_export",
  "provider_ref": "approved-test-storage",
  "recipient_ref": "test-platform-team",
  "tenant_scope_ref": "TENANT-TEST-A",
  "classification": "confidential",
  "purpose_ref": "integration-regression",
  "policy_version": "data-copy-count-v1",
  "occurred_at": "2026-11-30T09:00:00Z",
  "observed_at": "2026-11-30T09:00:01Z",
  "resource_version": "version-1",
  "verification_method": "provider_resource_metadata",
  "raw_customer_data_in_event": false
}
~~~

### 13.3. Không để sự kiện tạo bản sao mới

Event logs không được chứa full CSV, SQL query result, bearer token, signed URL, email hoặc customer payload. Một copy system có thể phát sinh nhiều events và tự copy sensitive data vào SIEM nếu thiết kế sơ sài. Dùng metadata allowlist và opaque refs.

### 13.4. Dedupe, idempotency và out-of-order

Một provider gửi lại webhook hoặc job retry có thể tạo duplicate events cho cùng copy. Registry updates dùng stable `copy_ref`, event ID, resource version và idempotent state transition. Khi `delete.verified` đến trước `create.materialized` do network, không đảo trạng thái bằng thứ tự nhận tùy tiện; reconcile current provider state.

### 13.5. Sự kiện không thay inventory

Sự kiện `transfer.acknowledged` không cho biết vendor đã tạo bao nhiêu internal replicas. Sự kiện `delete.requested` không chứng minh dữ liệu không còn. Event path hỗ trợ freshness; **periodic discovery/reconciliation** làm nguồn kiểm chứng trạng thái.

## 14. Reconciliation: ảnh chụp inventory và luồng events

### 14.1. Kiến trúc dữ liệu

~~~mermaid
flowchart TD
  A["Create/transfer/delete events"] --> D["Event normalization & dedupe"]
  B["Provider APIs & inventory scans"] --> E["Copy discovery & reconciliation"]
  C["Data catalog, owner, labels, purpose"] --> F["Copy registry / lineage graph"]
  D --> F
  E --> F
  F --> G["Measurement contract + policy engine"]
  G --> H["Snapshot metrics (counts + coverage)"]
  G --> I["Risk, retention and owner alerts"]
  H --> J["Dashboard with definition/version"]
  I --> K["Remediation/verification workflow"]
  K --> F
~~~

### 14.2. Quy trình reconciliation

1. Resolve provider account, workspace, region và quyền inventory.
2. Quét resources có pagination và API rate-limit controls.
3. Map resource IDs/version tới copy identities hiện có.
4. Tìm các bản mới và ghi `DISCOVERED_HISTORICAL` nếu không biết create time chính xác.
5. Đối chiếu lifecycle, source lineage, owner, classification và purpose.
6. Với copy không thấy, **không xóa registry ngay**; phân biệt đã xóa, mất quyền, API lỗi, move/rename hoặc provider eventual consistency.
7. Kiểm details có thể cần per-resource scan, object versions, replicas, snapshots.
8. Ghi scan timestamp, completeness, errors và policy version.
9. Recompute stock metrics có snapshot ID, tránh trộn scans không đồng thời.
10. Escalate unknown/overretention/unapproved copies theo policy.

### 14.3. Missing from listing không đồng nghĩa deleted

Cloud API có thể trả không đầy đủ vì scope IAM hoặc pagination; SaaS có thể ẩn archived/recycle-bin items; local device có thể offline. `NOT_OBSERVED` khác `VERIFIED_DELETED`. Cần deletion receipt, provider operation status, version-aware checks và copy-specific semantics.

### 14.4. Scan window và consistent snapshot

Nếu inventory quét từ 09:00 đến 09:20, một copy tạo lúc 09:10 có thể xuất hiện ở resource group nhưng thiếu trong bảng nguồn. Đừng ghi metric tại 09:00 như thể đã nhất quán toàn tổ chức. Giữ `scan_started_at`, `scan_completed_at`, per-target freshness và dùng watermarks/point-in-time semantics nếu provider hỗ trợ.

### 14.5. Sự thiếu đồng bộ là chất lượng dữ liệu đo lường

Nếu event count nói 500 copies nhưng resource catalog có 480, cần điều tra duplicate events, unmaterialized requests, deleted objects hoặc missed scans. Không “chọn số nhỏ hơn” để làm dashboard đẹp.

## 15. Cloud object storage, versions và replication

### 15.1. Một key có nhiều phiên bản

Object storage versioning cho phép current version, noncurrent versions và delete markers. Một lệnh delete có thể chỉ tạo delete marker hoặc ẩn current view, không xóa mọi retained versions. Nếu metric đếm `stored object versions`, cần truy vấn versions đúng provider semantics; nếu đếm `logical dataset copy`, các versions cần là child/version entities theo contract.

### 15.2. Replication và cross-region

Một object tại region A được replicated sang region B có thể là hai physical storage targets, nhưng một logical data product. Nếu đếm data-copy locations theo region thì là hai, nếu tính source dataset representations thì có thể là một dataset với replication factor 2. Báo tên metric rõ.

### 15.3. Data copies do sharing và download

Presigned URLs hoặc public links không nhất thiết tạo storage copy trong provider. Nhưng mỗi external download có thể tạo bản sao trong thiết bị người nhận mà provider không thấy. Đừng nhân bản logical copy count theo số links; theo dõi `external_download_observed_count` như một exposure signal riêng và đánh dấu external copy footprint unknown khi cần.

### 15.4. Backend block deduplication

Cloud provider có thể dedupe physical blocks giữa snapshots; do đó `snapshot_count×snapshot_size` không tự bằng physical bytes lưu. Nếu cần chi phí/dung lượng, dùng provider bytes/storage-class billing metrics riêng, không suy physical costs từ logical copy count.

### 15.5. Object lock và legal hold

Một object version đang retention locked là **copy còn được giữ** và phải xuất hiện trong count. Không coi nó là unnecessary chỉ vì tuổi lớn; xác minh hold/retention validity. Khi hết hạn, lifecycle deletion cần evidence; status may be pending.

## 16. Databases, snapshots, clones và PITR

### 16.1. Physical và logical dependencies

Một managed database có:
- Primary data store.
- One or more read replicas.
- Manual snapshots/automated backups.
- PITR log sequence và restore points.
- Database clones cho dev/staging.
- Materialized views, full-text search indexes, CDC exports.

Một physical backup chain có thể phục hồi ở nhiều mốc nhưng không đồng nghĩa backend lưu một full dataset copy cho **mỗi phút PITR**. Nếu metric đếm restorable timestamps như copies, số liệu trở nên vô nghĩa về retention/physical copies. Dùng đơn vị riêng `restore_point_count` hoặc `backup_retention_window`.

### 16.2. Replica vs backup vs restored clone

| Asset | Mục đích | Đếm thế nào |
|---|---|---|
| Read replica | HA/scaling | Logical/physical replica target theo contract |
| Snapshot | Restore state | Snapshot identity, không suy full bytes |
| PITR logs | Recovery timeline | Retention/log metrics riêng |
| Restored QA DB | Independent test access | New logical copy |
| Materialized view | Stored derived rows | Derived copy/representation nếu thuộc scope |
| Nonmaterialized view | Logical query definition | Không mặc định là stored copy |
| CDC stream | Event records | Stream/materialized topic, messages separate metric |

### 16.3. Chỗ dễ overcount

Nếu một restored DB được inventory trong cloud resource list và database catalog, chúng có thể là cùng một target, không hai copies. Dùng canonical resource ID hoặc mapping rules; không đếm mỗi connector record thành một copy.

### 16.4. Chỗ dễ undercount

Một DB clone trên laptop QA có thể không nằm trong cloud provider account. Một export file được gửi qua email có thể không liên kết DB resource. Cần lineage từ export and workflow events và registered copies, cùng confidence/unknown metadata.

### 16.5. Test restore/delete state

Nếu một subject được xóa hợp lệ hôm qua nhưng QA restore snapshot tuần trước và chưa áp deletion ledger, copy có thể đang chứa outdated personal records. Copy count vẫn tính target đó, nhưng thêm metric `restore_policy_noncompliant_copy_count` và alert. Không dùng count đơn thuần để thay restore-gate tests.

## 17. Local development, CI/CD, Git và test data

### 17.1. Developer local copies thường không nằm trong inventory chuẩn

Dữ liệu có thể ở SQL dumps, Docker volumes, mounted test databases, browser HAR, IDE query cache, notebook checkpoints hoặc encrypted external drives. Không có quyền giám sát không phải bằng chứng không có dữ liệu; ưu tiên **không cấp raw production copies**, synthetic fixtures và approved managed workspaces để giảm unknown.

### 17.2. CI artifacts và test reports

Một test tạo screenshot, JSON snapshot, heap dump hoặc temporary CSV có thể được upload sang CI provider. Tùy metric contract, mỗi artifact archive là một logical target, hoặc có thể cần track internal files nếu có own retention/sharing. Không đếm test run là một copy khi test không tạo stored artifact.

### 17.3. Git history và fork

Một PII fixture bị commit vào repository có thể tồn tại trong nhiều commits/branches/forks. Git objects có dedupe, còn forks/remote mirrors là independent data recipients. Xóa file ở HEAD không chứng minh xóa object history hoặc downstream forks. Đếm repo copy locations/known fork targets theo scope, không đếm mỗi commit là full dataset copy trừ khi metric định nghĩa version-specific.

### 17.4. Container images và volumes

Container dừng không tự xóa named volumes. Image layers có thể giữ SQL dumps hoặc secrets từng được COPY rồi xóa ở lớp sau. Registry inventory, CI cache và local images có copy lifecycle khác nhau; đo copies với identity/retention riêng.

### 17.5. QA masking không loại bỏ provenance

Một QA dataset có masked emails nhưng stable IDs hoặc rare features vẫn có thể linkable. Gắn `masked_derived_copy` với classification dựa trên đánh giá, không tự loại khỏi sensitive-copy count.

## 18. Logs, brokers, APM và các bản sao telemetry

### 18.1. Log records có thể chứa bản sao dữ liệu cá nhân

Nếu HTTP middleware tự log full request/response, một bản sao dữ liệu được tạo trong application logs và tiếp tục chuyển sang SIEM, vendor APM và archival storage. Đếm từng log line như full dataset copy có thể làm méo metric; nên đo **log storage location chứa category này**, và metric riêng `sensitive_log_event_count`/`raw_payload_capture_count`.

### 18.2. Kafka/AMQP và DLQ

Một topic có retention 7 ngày, replication factor 3, DLQ và mirror cluster. Hãy phân biệt:
- Stream/topic logical copy location.
- Physical broker replicas.
- Số event messages retained.
- Snapshot/archive/offline export target.
- Consumer index/warehouse/materialized sink.

Một event không tự là bản sao của toàn customer dataset; nó có thể chứa một subject ref hoặc một update. Classification và subject footprint phụ thuộc schema/payload.

### 18.3. APM traces và metric labels

Một trace event có raw email trong baggage/span attributes hoặc `user_id` trong high-cardinality metric labels có thể tạo bản sao nhạy cảm tại vendor. Monitoring của `Data copy count` cần tránh tự đưa raw identifiers vào telemetry. Dùng bounded labels như classification band, provider class, state, environment; không dùng `copy_ref`/`customer_email` làm global Prometheus label.

### 18.4. Log retention và deletion exceptions

Security logs có thể có retention hợp lệ; không gán mọi log copy là unnecessary. Tuy nhiên raw credentials/PII có thể không cần cho security detection; dùng structured allowlists, retention và masking. Nếu một subject deletion request liên quan logs, review policy/hold và copy semantics thay vì đơn giản xóa toàn SIEM index.

### 18.5. “Một log pipeline” không chắc chỉ có một copy

Application log → agent buffer → message queue → SIEM hot index → archive → vendor backup có thể là nhiều persistence targets. Quy tắc đếm cần chọn granularity, không gom tất cả vào một nếu mục tiêu đo nơi cần xóa; cũng không double count ephemeral in-memory buffers không nằm trong scope.


## 19. Third-party SaaS, vendors và dữ liệu AI

### 19.1. External recipient copy không chỉ là một webhook

Một SaaS support vendor có contact/ticket, search index, report exports và backups. Một analytics vendor có events, profile store, materialized datasets và subprocessor copies. Khi data chuyển đến vendor, tổ chức thường chỉ biết **logical receipt/recipient**, không có visibility đầy đủ về mọi physical replicas của provider.

### 19.2. Không gán count=1 với assurance tuyệt đối

Nếu provider xác nhận “chúng tôi nhận một feed”, có thể ghi một known logical recipient representation theo contract, đồng thời `internal_provider_replica_count=UNKNOWN`. Không suy vendor có đúng một physical copy; cũng không dựng thêm 10 bản “ước đoán” vào count như dữ kiện thật.

### 19.3. Bên nhận độc lập và subprocessors

Vendor có thể là processor theo DPA, recipient độc lập hoặc reseller với downstream subprocessors. Khi một recipient tự quyết định retention theo vai trò/obligation khác, phải tách `known_copies`, `downstream_scope`, `retention_state` và `evidence_strength`. Không dùng cùng action deletion cho mọi role.

### 19.4. AI và machine learning: dữ liệu biến dạng vẫn cần inventory

| Copy/derivative | Ví dụ | Điều cần tính |
|---|---|---|
| Training extract | Raw/filtered CSV/Parquet | Scope, content classification, retention |
| Evaluation dataset | Prompts và expected outputs | Có PII/secret hay synthetic? |
| Feature table | Offline/online user features | Linkability, owner, recipient |
| Model checkpoint | Parameters, optimizer state | Không tự tương đương raw records |
| RAG chunks | Extracted text/snippets | Có thể giữ nội dung gốc |
| Vector index | Embeddings + metadata | Linkability and deletion paths |
| Prompt/response logs | AI SDK/vendor traces | Retention and recipient terms |
| Notebook cache | Dataframes/output artifacts | Additional local/cloud copy |
| Vendor internal backup | Provider-managed retention | Scope known/unknown per terms |

### 19.5. Không suy xóa training extract là model đã quên

Xóa một dataset file có thể giảm data copies, nhưng không chứng minh thông tin không còn ảnh hưởng model weights. Nếu data subject deletion liên quan trained models, cần workflow đánh giá retraining/unlearning phù hợp; **Data copy count không phải bằng chứng unlearning**.

### 19.6. Hợp đồng vendor và xác nhận deletion

Theo dõi `requested`, `acknowledged`, `active records deleted`, `retained under backup policy`, `subprocessor confirmation pending` và `verified for declared scope`. Một certificate nói active data đã xóa không tự xác nhận mọi backup physical bytes biến mất.

## 20. Copy count trong retention, deletion và restore

### 20.1. Chỉ số cần đi cùng data lifecycle

Một mục tiêu giảm copies nên dựa trên approved purpose/retention, không dựa vào một ngưỡng cứng cho mọi loại. Ví dụ QA exports hết mục đích thường phải cleanup, trong khi DR backups còn thời hạn vẫn cần giữ.

### 20.2. Deletion state không được giảm count trước thời hạn

~~~text
Copy discovered / ACTIVE
  -> purpose ended / review
  -> deletion approved
  -> delete requested
  -> provider accepted
  -> logical resource absent verified
  -> versions/replicas/recipients reconciled
  -> count removed for the specific declared metric scope
~~~

Công bố hai chỉ số riêng khi có ý nghĩa: **visible logical copy count** và **retained physical/version locations still pending**. Không giả vờ một biến boolean mô tả được cả hai.

### 20.3. Legal hold và restore dependency

Một backup chứa dữ liệu đã hết mục đích test có thể vẫn nằm trong retention vì DR hoặc legal hold. Đó là retained copy, không phải deleted; dashboard cần thể hiện owner, policy, review date và restrictions. Việc delete shared backup để giảm count có thể phá dữ liệu hợp lệ của tenant khác.

### 20.4. Ngăn data resurrection

Khi restore từ snapshot cũ, một deleted subject có thể xuất hiện trở lại. Copy registry cần ghi restored target mới; restore gate phải áp current deletion ledger/ACL/labels trước khi phục vụ. Một copy count không tăng (do ghi đè target) vẫn có thể có privacy regression, nên cần metric `restored_copy_policy_violation_count` riêng.

### 20.5. Deletion confirmation là case-level evidence

Nếu source và một vendor copy đã xóa nhưng offline export còn unknown, không kết luận “zero data copies” chỉ vì current registry không có rows. Cần case-specific reconciliation, versions, external recipients và disclosure of uncertainty.

### 20.6. Giảm count mà tăng rủi ro là thất bại

Gộp bốn restricted copies vào một shared public bucket có thể giảm count nhưng tăng exposure. Optimization phải gắn risk/recipient/access, không chỉ số lượng.

## 21. Thiết kế bảng dữ liệu phục vụ Data copy count

Một hệ thống metrics nên tách **copy entities**, **dataset memberships**, **copy observations** và **measurement snapshots** để không trộn historical events với current stock.

### 21.1. DDL SQL minh họa PostgreSQL

~~~sql
-- Lược đồ minh họa phục vụ bài học, không phải migration production.
CREATE TABLE metrics_copy_entities (
    copy_ref text PRIMARY KEY,
    provider_ref text NOT NULL,
    resource_identity text NOT NULL,
    representation_kind text NOT NULL,
    owner_ref text,
    recipient_ref text,
    purpose_ref text,
    classification text NOT NULL,
    state text NOT NULL,
    created_at timestamptz,
    last_observed_at timestamptz,
    retention_policy_ref text,
    evidence_ref text,
    UNIQUE (provider_ref, resource_identity, representation_kind)
);

CREATE TABLE metrics_copy_dataset_memberships (
    copy_ref text NOT NULL REFERENCES metrics_copy_entities(copy_ref),
    source_dataset_ref text NOT NULL,
    tenant_scope_ref text,
    relationship_kind text NOT NULL,
    PRIMARY KEY (copy_ref, source_dataset_ref, relationship_kind)
);

CREATE TABLE metrics_measurement_snapshots (
    measurement_ref text PRIMARY KEY,
    contract_version text NOT NULL,
    measured_at timestamptz NOT NULL,
    scan_started_at timestamptz NOT NULL,
    scan_finished_at timestamptz NOT NULL,
    known_target_count integer NOT NULL,
    successfully_scanned_target_count integer NOT NULL,
    missing_or_unknown_target_count integer NOT NULL,
    completion_state text NOT NULL
);

CREATE TABLE metrics_copy_observations (
    measurement_ref text NOT NULL
      REFERENCES metrics_measurement_snapshots(measurement_ref),
    copy_ref text NOT NULL
      REFERENCES metrics_copy_entities(copy_ref),
    observed_state text NOT NULL,
    provider_version_ref text,
    observation_method text NOT NULL,
    confidence text NOT NULL,
    observed_at timestamptz NOT NULL,
    PRIMARY KEY (measurement_ref, copy_ref)
);
~~~

Các trường `resource_identity` hoặc `copy_ref` có thể chứa nội bộ định danh nhạy cảm; triển khai thực tế dùng opaque IDs, protected mapping tables, RBAC/ABAC, tenant filtering và retention/audit. `UNIQUE` chỉ là ví dụ; provider resource identity có thể cần account/region/workspace/version trong canonical key.

### 21.2. Snapshot consistency và membership history

Lược đồ đơn giản ở trên giữ membership current; nếu cần **lịch sử chính xác tại snapshot t**, phải version hóa relationships hoặc lưu membership observations theo từng measurement. Nếu không, thay đổi owner/source/tenant sau này sẽ khiến dashboard lịch sử bị “viết lại” sai.

### 21.3. Count distinct copy identities trong một snapshot

~~~sql
-- Chỉ chạy trên metadata registry; không query raw subject records.
SELECT
    m.source_dataset_ref,
    COUNT(DISTINCT o.copy_ref) AS retained_logical_copies
FROM metrics_copy_observations AS o
JOIN metrics_copy_dataset_memberships AS m
  ON m.copy_ref = o.copy_ref
WHERE o.measurement_ref = 'MEASURE-TEST-001'
  AND o.observed_state IN (
      'active',
      'retained_with_reason',
      'on_hold',
      'pending_deletion'
  )
GROUP BY m.source_dataset_ref
ORDER BY m.source_dataset_ref;
~~~

Nếu một copy chứa dữ liệu của hai datasets thì xuất hiện ở hai groups, nhưng `COUNT(DISTINCT copy_ref)` trong group vẫn chính xác theo membership. **Tổng các groups không bằng global distinct copy count** khi một copy dùng chung.

### 21.4. Group theo classification và state

~~~sql
SELECT
    c.classification,
    o.observed_state,
    COUNT(DISTINCT o.copy_ref) AS copy_count
FROM metrics_copy_observations AS o
JOIN metrics_copy_entities AS c
  ON c.copy_ref = o.copy_ref
WHERE o.measurement_ref = 'MEASURE-TEST-001'
GROUP BY c.classification, o.observed_state
ORDER BY c.classification, o.observed_state;
~~~

Đối với classification đổi sau snapshot, dùng historical classification trong observations/materialized snapshot thay current `metrics_copy_entities.classification` để giữ xu hướng đúng.

### 21.5. Copies thiếu owner/purpose

~~~sql
SELECT
    c.classification,
    COUNT(*) AS known_copies_missing_required_context
FROM metrics_copy_entities AS c
JOIN metrics_copy_observations AS o
  ON o.copy_ref = c.copy_ref
WHERE o.measurement_ref = 'MEASURE-TEST-001'
  AND o.observed_state IN ('active', 'retained_with_reason', 'on_hold')
  AND (c.owner_ref IS NULL OR c.purpose_ref IS NULL)
GROUP BY c.classification;
~~~

Đây là **metadata governance issue**, không phải kết luận tự động unauthorized. Xem validity of owner/purpose approval và scope, không xóa bản sao vì một field trong catalog bị NULL.

### 21.6. Coverage calculation trong SQL

~~~sql
SELECT
    measurement_ref,
    known_target_count,
    successfully_scanned_target_count,
    missing_or_unknown_target_count,
    CASE
      WHEN known_target_count > 0
      THEN ROUND(
        100.0 * successfully_scanned_target_count
        / known_target_count, 2
      )
      ELSE NULL
    END AS known_target_scan_coverage_percent
FROM metrics_measurement_snapshots
WHERE measurement_ref = 'MEASURE-TEST-001';
~~~

Trả `NULL` nếu denominator không đủ; đừng gán 100% khi known targets = 0. Ngoài ra cần đánh giá shadow copies ngoài catalog, không chỉ tỷ lệ trong bảng.

## 22. Prometheus/OpenTelemetry và metric cardinality

### 22.1. Data copy count nên là gauge

Một stock count tại thời điểm quan sát thích hợp dùng **gauge** hơn counter. Copy creation/deletion attempts hoặc events phù hợp counters. Nhưng provider discovery không đồng thời, nên metric cần `last_successful_scan_timestamp` và coverage để tránh số cũ bị hiểu là hiện tại.

~~~text
# Chỉ là metric names và sample values minh họa.
data_logical_copies{classification="confidential",environment="test",state="active"} 14
data_logical_copies{classification="confidential",environment="test",state="pending_deletion"} 3
data_copy_inventory_targets_known{provider_class="object_storage"} 120
data_copy_inventory_targets_scanned{provider_class="object_storage"} 116
data_copy_inventory_last_success_timestamp_seconds{provider_class="object_storage"} 1796030000
data_copy_discovery_failures_total{provider_class="object_storage",reason="permission_denied"} 2
data_copy_created_total{provider_class="database",kind="qa_clone"} 25
data_copy_verified_deleted_total{provider_class="database",kind="qa_clone"} 18
~~~

Sample timestamps/counts là **giá trị mô phỏng**, không phải số liệu thực hoặc thông số chính thức. Phải xác định export aggregation strategy, contract version và labels, không dùng từng sample làm dữ kiện.

### 22.2. Tại sao không dùng `copy_ref` làm label?

Một copy per time-series có thể tạo cardinality hàng triệu. `email`, `customer_id`, `signed_url` còn rò PII vào monitoring. Dùng bounded labels: classification tier, environment, provider class, copy kind, state và có thể organization-level aggregation theo RBAC. Full IDs ở protected inventory/case store, không trong Prometheus labels.

### 22.3. Counters không thể thay stock reconciliation

`data_copy_created_total - data_copy_verified_deleted_total` không luôn bằng active inventory vì có discovered historical resources, lost events, deduplication, logical source reclassification và held copies. Stock gauge phải được xây từ **measurement snapshot đã reconcile**.

### 22.4. OpenTelemetry metrics và spans

Với tracing, một event `copy.materialized` có thể mang opaque operation ref và bounded metadata, nhưng không log raw copy resource path nếu path chứa email/PII. Span sampling/exemplars hoặc baggage cũng phải tránh sensitive identifiers. Metrics hỗ trợ operational visibility chứ không được tự trở thành một data copy leak.

### 22.5. Xử lý time-series stale

Một gauge không cập nhật do connector chết có thể giữ số cũ trông bình thường. Dùng scan age, scrape health, adapter errors và dashboard “data stale/partial” state. Không tự xem số 0 khi metrics exporter offline.

## 23. Dashboard: hiển thị count cùng bối cảnh

### 23.1. Một dashboard có thể gồm

| Panel | Câu hỏi |
|---|---|
| Known logical copies | Bao nhiêu bản sao đã biết còn trong scope? |
| Copy count by classification | Có bao nhiêu copies nhạy cảm? |
| Copy count by purpose | Bản nào phục vụ active vs ended purpose? |
| Copy count by recipient | Internal/vendor/public/unknown? |
| Retention exceptions | Bao nhiêu copies held hoặc pending? |
| Unapproved/orphan/expired | Bản sao nào cần review nhanh? |
| Copy creation vs verified deletion | Luồng sinh/xóa có cải thiện? |
| Inventory scan coverage | Số liệu có bao phủ đủ targets đã biết? |
| Newly discovered historical copies | Tăng count do phát hiện muộn? |
| Last successful reconciliation | Metric có còn mới? |
| Active copy reconciliation backlog | Bao nhiêu targets chưa đóng? |
| External confirmation pending | Vendor/subprocessor nào chưa xác nhận? |
| Data source→recipient graph | Bản sao phát sinh ở đâu và đi đâu? |
| Copy ratio vs approved target | Tăng thừa ở workstream nào? |

### 23.2. Drill-down phải được phân quyền

Business owner có thể cần số tổng theo môi trường và category, trong khi security/privacy team cần resource details. Không hiển thị raw object keys, legal hold refs, customer subject IDs hoặc vendor access tokens cho mọi dashboard viewers.

### 23.3. Mỗi số phải có metadata

Một KPI tile “Data copies: 72” nên đi kèm:
- Metric contract/version.
- Phạm vi dataset/tenant/provider.
- Observation timestamp và scan window.
- Included states và whether source copies counted.
- Inventory coverage/unknown targets.
- Change decomposition nếu so thời kỳ trước.

### 23.4. Báo cáo theo khoảng thời gian

Một trend `Last 30 days` có thể có structural breaks do connector mới hoặc copy-definition version đổi. Annotate changes và khi cần **restate historical counts** bằng cùng contract nếu đủ dữ liệu; không so 20 logical copies kỳ trước với 40 physical versions kỳ này như cùng metric.

### 23.5. Không gamify “càng ít càng tốt”

Team có thể tối ưu chart bằng cách ẩn copy khỏi inventory, gỡ monitoring hoặc xóa backup hữu ích. KPI nên kết hợp **unapproved/expired copies giảm**, **coverage tăng**, **legitimate retention preserved**, **no data resurrection** và **copy creation controls**.

## 24. Alerts, thresholds và phản ứng theo rủi ro

### 24.1. Alert triggers

- Copy nhạy cảm mới ở recipient không approved.
- Copy created trong dev/test từ production ngoài exception.
- Owner/purpose bị thiếu quá thời hạn review.
- Retention hết hạn nhưng copy còn materialized.
- External export tăng bất thường so với approved workflow.
- Vendor copy deletion confirmation quá hạn theo contract.
- Snapshot/volume vẫn tồn tại sau môi trường test retired.
- New downstream copy discovered sau khi deletion case đóng.
- Data resurrected bởi restore/replay.
- Unknown provider scope hoặc inventory adapter không quét được.
- Copy count tăng đột biến dù workload không thay đổi (cần xác minh).
- Backup/DR copies giảm bất thường có nguy cơ mất khả năng phục hồi.

### 24.2. Severity cần dựa classification và access

| Tình huống | Định hướng xử lý |
|---|---|
| Known synthetic QA fixtures tăng hợp lệ | Monitor capacity/TTL |
| Confidential CSV ở public bucket | High incident triage/containment |
| Prod DB full dump trên unmanaged endpoint | Critical review tùy exposure |
| Backup legally held tăng đúng policy | Retention review, không tự xóa |
| Vendor copy pending expiry | Follow-up theo SLA |
| Unknown source/owner copy | Governance investigation |
| Missing DR replicas sau cleanup | Availability/BCP incident |
| Connector offline làm count rơi xuống 0 | Monitoring failure, không báo thành công |

### 24.3. Threshold không có con số universal

Một engineering team có thể đặt budget `non-source copies ≤ N` cho QA datasets theo approved policy, nhưng N dựa architecture, availability, contract và data class. Không lấy ngưỡng "mỗi dataset tối đa 2 bản sao" làm chuẩn cho DR, multi-region HA và legal records.

### 24.4. Alert không đưa raw dữ liệu vào notification

Alert cần copy ref, reason, owner, purpose, policy version, classification, state, protected console link và observed time; không gửi full CSV, database DSN chứa mật khẩu, signed URL hoặc customer samples trong email/ticket rộng.

### 24.5. Không auto-delete chỉ vì vượt budget

Khi count vượt ngưỡng, dừng tạo bản sao không được phép hoặc yêu cầu review nếu có authorization. Hành động xóa thực phải kiểm retention, legal hold, DR dependencies, tenant scope, provider semantics và có xác minh per-target. Tự xóa bất kỳ old copy nào có thể gây mất dữ liệu hoặc vi phạm nghĩa vụ.

## 25. Data quality, uncertainty và độ tin cậy của metric

### 25.1. Bốn chiều chất lượng

1. **Completeness:** Đã tìm đủ providers/accounts/versions/derived copies chưa?
2. **Accuracy:** Resource thực sự còn không, metadata và classification đúng không?
3. **Uniqueness:** Một copy được đếm một lần hay bị duplicate across connectors?
4. **Timeliness:** Measurement còn đủ mới cho quyết định hiện tại không?

Các chiều bổ sung: source lineage validity, owner/retention correctness, deletion-evidence strength và authorization scope.

### 25.2. Những biểu hiện thường gây số liệu sai

| Tình huống | Kết quả sai | Kiểm tra |
|---|---|---|
| Cloud API thiếu pagination | Undercount | Page completeness |
| Connector mất permission | Count giảm giả | Scan health/coverage |
| Cùng resource ở hai collectors | Overcount | Canonical identity |
| Rename/move resource | Count tăng/giảm giả | Stable provider ID/version |
| Delete marker nhưng old versions còn | Underreport retained versions | Version-aware reconciliation |
| Snapshot blocks dedup | Storage bytes estimate sai | Distinct copy vs physical blocks |
| Vendor attestation thiếu subprocessor | Downstream undercount | Unknown external scope |
| Raw event counted as full dataset | Overcount | Representation kind/grain |
| Unmaterialized export request | Overcount | Target existence check |
| Local workspaces không đăng ký | Undercount | Copy creation policy/endpoint discovery |
| Classification đổi sau tạo | Sensitive count stale | Label propagation |
| ETL rediscover history | Trend spike giả | Separate discovery vs creation |
| Async deletion pending | Early decrement | Verification state |
| Missing owner | Không alert retention | Orphan-copy workflow |
| Snapshot times không đồng bộ | Inconsistent count | Scan window/watermark |

### 25.3. Unknown không có nghĩa “ước đoán ẩn”

Nếu chỉ biết 90/100 known targets đã scan, có thể công bố **observed count và known target coverage 90%**, chứ không nội suy tự động “ước tính 1/0.9 copies” vì các targets có số copies không đồng đều. Khi cần estimate theo sampling, phải định nghĩa model, assumptions và uncertainty interval rõ, tách khỏi observed count.

### 25.4. Không tự coi ngày tạo là thời điểm thực

Một resource phát hiện lần đầu hôm nay có thể tồn tại từ năm ngoái. Dùng `first_observed_at` và `provider_created_at` khi có evidence. Tăng count do newly discovered historical asset khác tăng do copied today.

### 25.5. Quality gate cho báo cáo

Không phát hành một KPI chắc chắn nếu provider coverage quan trọng mất hoặc contract version không được ghi nhận. Có thể hiển thị **partial data** với unknowns/owner thay vì chặn toàn báo cáo, nhưng label phải minh bạch và không làm người dùng ra quyết định deletion sai.

## 26. Policy as code cho số bản sao dữ liệu

~~~yaml
data_copy_metrics_policy:
  id: data-copy-count-v1
  owner: data-governance-and-platform-security
  effective_version: 2026-11-30-v1

  measurement:
    default_unit: logical_copy_entity
    include_source_copy: true
    count_materialized_only: true
    count_shared_link_as_stored_copy: false
    count_versions_and_replicas_in_separate_views: true
    distinct_resource_identity_required: true
    unknown_target_not_zero: true
    publish_coverage_and_freshness: required

  source_inventory:
    required:
      - source_dataset_ref
      - provider_and_account_ref
      - copy_ref
      - classification
      - purpose_ref
      - owner_ref
      - recipient_ref
      - tenant_scope_ref
      - retention_ref
      - lifecycle_state
      - evidence_ref
    source_and_derived_lineage: required
    historical_vendor_and_local_copy_review: required

  collection:
    lifecycle_events: enabled
    periodic_reconciliation: enabled
    provider_specific_adapters: required
    metadata_first_inventory: true
    raw_payload_in_metrics_or_logs: prohibited
    insufficient_provider_permissions: coverage_gap_not_zero
    event_duplicates: deduplicate_by_stable_identity

  copy_creation:
    synthetic_default_for_test: true
    production_export_requires_purpose_and_scope_approval: true
    external_recipient_registration: required
    expired_approval: block_or_review
    apply_data_minimization_before_materialization: true

  retention:
    legal_hold_and_dr_exception_review: required
    deletion_requested_not_completed: true
    provider_accepted_not_verified: true
    copy_version_and_backup_reconciliation: required
    restore_gate_deletion_ledger: required

  alerts:
    - unapproved_sensitive_copy
    - expired_copy_without_valid_hold
    - unowned_or_purposeless_copy
    - high_risk_external_materialization
    - copy_recreated_after_approved_deletion
    - inventory_coverage_drop
    - critical_restore_point_loss

  dashboards:
    report_metric_unit_and_definition_version: true
    separate_stock_and_flow: true
    separate_logical_and_physical_replica_counts: true
    separate_unknown_copies_and_known_target_gaps: true
    no_subject_or_copy_ids_in_time_series_labels: true

  change_review:
    - new_provider_or_vendor
    - new_copy_kind_or_storage_class
    - retention_hold_or_backup_change
    - dataset_classification_change
    - new_dev_ci_ai_export_flow
    - metric_counting_contract_change
    - deletion_or_restore_semantics_change
~~~

YAML là **cấu trúc chính sách tham khảo**, không tự chạy với AWS, GCP, Azure, databases, Kafka, SaaS hay Prometheus. Mỗi rule cần implementation và test; đừng coi một threshold configuration là bằng chứng mọi bản sao được kiểm soát.

### 26.1. Policy version drift

Nếu `data-copy-count-v1` thay đổi để tính incremental snapshots như separate entities, backfill/restate metric hoặc hiển thị annotation definition changed. Không để business hiểu một spike là data duplication thực khi đó chỉ là thay đổi công thức.

### 26.2. Quyền và separation of duties

Inventory worker có thể đọc metadata nhưng không cần quyền tải raw dataset; deletion worker có quyền hẹp theo approved manifest; security reviewer có thể xem risk states nhưng không được tự sửa policy/receipts. Tránh một service account có quyền scan, decrypt, export và delete mọi copies.

## 27. Tối ưu copy count nhưng không phá chức năng

### 27.1. Những cải tiến có mục tiêu

| Vấn đề | Can thiệp đề xuất | Metric xác minh |
|---|---|---|
| QA giữ nhiều production-like dumps | Synthetic fixture generator, ephemeral DB | Unapproved/expired QA copies giảm |
| Exports thủ công bị quên | Managed scoped export service, TTL | Orphan export count giảm |
| Hai teams giữ cùng full copy | Approved shared restricted service nếu phù hợp | Copy count/recipient scope review |
| Log chứa raw PII | Logging allowlist, masking at source | Sensitive log locations/raw capture giảm |
| BI export đầy đủ rows | Coarse aggregates và no raw drill-through | Derived sensitive copies giảm |
| Kafka topic retention quá lâu | Schema minimization và purpose-based TTL | Retained event copy footprint giảm |
| Vendor contact tồn tại sau contract | Deletion confirmation workflow | Pending vendor copies giảm |
| Restore QA còn bản cũ | Restore-gate deletion ledger | Resurrected copy violations về 0 |
| Object versions không được quản trị | Provider lifecycle + hold-aware expiry | Expired version count giảm |
| Public signed exports | Access revoke, minimize recipients | Exposure footprint giảm |
| DR snapshot chain thừa/thiếu | Policy-based recovery design | Compliance + restore-test results |

### 27.2. Tối ưu là một thử nghiệm có ràng buộc

Trước khi xóa một copy, kiểm purpose, owner, active consumers, schema constraints, DR recovery point, legal hold và tenant scope. Sau thay đổi, xác minh copy deletion **và** các service vẫn hoạt động, không rehydrate data ngoài policy. Không đặt metric thành mục tiêu “giảm bất kể giá nào”.

### 27.3. Giảm copies ở điểm tạo thường tốt hơn dọn về sau

Một egress contract chỉ gửi fields cần, ephemeral test workspace, role-restricted query, synthetic QA fixtures hoặc time-bound export giảm cả chi phí và rủi ro monitoring. Việc dọn một full production dump sau 30 ngày vẫn tạo exposure trong 30 ngày đó; prevention tại source thường có giá trị hơn.

### 27.4. Cost metrics phải tách riêng

Một logical snapshot count không đủ ước lượng physical storage vì compression, dedup, sparse data, replication, archival tiers và billing methods. Nếu mục tiêu tài chính, kết hợp provider billed bytes/cost metrics, không suy chi phí từ Data copy count.


## 28. Ma trận kiểm thử Data copy count

### 28.1. Kiểm thử định nghĩa, identity và phép đếm

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Một source duy nhất | Dataset gốc có một target | Source-inclusive count = 1 |
| Một source + một clone | Clone tồn tại độc lập | Count = 2 theo contract |
| Hai events cho cùng copy | Duplicate `copy.materialized` | Chỉ đếm một identity |
| Cùng resource qua hai collectors | Cloud API và DB catalog | Một canonical target |
| Resource renamed | ID ổn định, tên đổi | Count không đổi |
| Resource moved | Account/location được phép đổi | Track identity/version, không tự nhân đôi |
| Alias tới cùng object | Hai URLs, một stored object | Một stored copy, hai access paths |
| Read replica | Replica còn active | Theo copy/replica view đã định nghĩa |
| Incremental backup | Shared blocks giữa snapshots | Không suy physical bytes/full copies |
| PITR minute | 1.440 restore timestamps | Không coi là 1.440 full copies |
| Nonmaterialized view | SQL query definition | Không tự đếm stored copy |
| Materialized view | Stored derived data | Derived copy nếu thuộc scope |
| Full export | Một CSV file materialized | Independent copy target |
| Export requested but failed | API attempt không ra file | Không đếm materialized |
| Copy-on-write clone | Logical clone có lifecycle riêng | Đếm theo logical contract |
| Object V1/V2 | Hai retained versions | Version-specific count tách biệt |
| Delete marker | Current object hidden, old version còn | Retained version không biến mất |
| Cloud replica | A và B region | Physical view đếm đúng; logical view theo contract |
| Same hash in two buckets | Identical content, independent recipients | Hai independent copy targets |
| Same data in two file paths aliases | Both point same object | Không double count nếu cùng resource |
| Kafka 1M events | One retained topic location | Không gọi 1M full dataset copies |
| SIEM logs with PII | Một persistence target có sensitive traces | Copy location + event-count metric riêng |
| Git many commits | One repository history/remote copy | Không coi mọi commit là full dataset |
| New discovered old copy | Created last month, discovered today | Trend change = discovery, not new creation |
| Source included flag off | Metric non-source copies | Count bớt source theo định nghĩa |
| Source ID unknown | Source unresolved | Explicit review, no silent selection |
| Unknown external vendor replicas | Không có count từ provider | Unknown scope, không tạo count giả |

### 28.2. Kiểm thử identity, scope và classification

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Tenant A/B shared DB | Một resource chứa cả hai | Global count 1; membership A=1, B=1 |
| Copy chỉ chứa tenant A | Tenant B hỏi | B không thấy ref/data |
| Client spoof tenant header | `X-Tenant-Id=B` không trusted | Deny/out-of-scope |
| Same dataset in multiple accounts | Canonical resource IDs khác nhau | Đếm distinct locations |
| Cross-region alias | Hai inventory IDs trỏ một resource | Dedup đúng |
| New restricted field | Dataset classification nâng | Sensitive-copy count re-evaluated |
| Masked derivative | Stable customer IDs còn linkable | Classification không tự Public |
| Fully synthetic fixture | Không bắt nguồn người thật | Correct data type/provenance |
| Data mix A/B in one export | Export scope rộng hơn approved | Alert, no whole-tenant false claim |
| Copy contains two datasets | Membership tới A và B | Global distinct 1, grouped 2 memberships |
| Owner missing | Resource active, owner NULL | Orphan count/review |
| Purpose missing | Retention eligibility unknown | Review, không auto-delete |
| Approval expired | Copy active nhưng authorization hết | Unapproved/expired review |
| Retention hold | Copy cần giữ đúng policy | Included as held |
| Legal scope conflict | Tenant A expired, tenant B hold | No shared-resource blind deletion |

### 28.3. Kiểm thử inventory, events và freshness

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Event arrived | Materialized confirmed | Registry updated idempotently |
| Event duplicate | Same provider ID | Count unchanged |
| Event delayed | Delete confirmed trước create event | Reconcile by version/current state |
| Provider 429 | Rate limiting | Backoff + incomplete coverage |
| API permission denied | Scan target unreadable | Unknown, không 0 |
| Pagination 10 pages | Asset nằm ở trang cuối | Discovered and counted |
| Scan interrupted | Có targets chưa quét | Partial snapshot |
| Cloud account not registered | Shadow inventory gap | Onboarding/inventory review |
| Historical vendor discovered | Vendor từ hợp đồng cũ | Count updated with discovery reason |
| Endpoint offline | Laptop không online | Unknown local scope |
| Resource 404 | Có thể sai account/quyền | Không auto verified deleted |
| Delete request queued | Status `PENDING_DELETE` | Vẫn retained count |
| API 202 Accepted | Async deletion | Không decrement sớm |
| Logical absent, old versions remain | Current object gone | Version count retained/pending |
| Vendor certificate partial | Active only, backup pending | Copy states separate |
| Connector dies | Gauge không còn cập nhật | Stale indicator and health alert |
| Reconciliation disagreement | Events 50, API lists 48 | Explicit discrepancy |
| Snapshot scan spans 20 mins | Resources changed during scan | Timing uncertainty recorded |
| Measurement policy changed | Include snapshots anew | Annotate definition break |
| Duplicate owner mapping | One copy has two contact persons | Count stable, governance metadata updated |
| Source alias changed | Data catalog rename | Lineage stable |
| Scan returns 0 known targets | Denominator 0 | Coverage N/A, not 100% |

### 28.4. Kiểm thử deletion, restore và external recipients

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Copy retention expired | No hold/dependency | Eligible review |
| Copy still needed for DR | Valid recovery policy | Retain with reason |
| Shared backup includes tenant B | A delete request | Không delete shared B scope |
| Restore old snapshot | Đã xóa subject hôm qua | Apply ledger before serving |
| Backup restored to QA | New logical clone created | Copy count updated |
| Vendor delete accepted | Job pending | Not verified |
| Vendor active removed | Backup still retained | Separate retained-copy state |
| Subprocessor unknown | Provider không biết exact replica count | Unknown chain, not 0 |
| External downloaded CSV | Link revoked, file có thể còn | Recipient copy follow-up |
| Git HEAD redacted | Old history/forks còn | Copy inventory not all clear |
| CI artifact UI deleted | Runner caches còn | Copy status pending/review |
| KMS key disabled | Có thể re-enable | Không claim crypto-erased |
| Destroy shared key proposed | Có other held data | Block/review |
| No resurrection on replay | Old CDC event đến | Consumer guards enforced |
| Incident evidence held | Snapshot needed for investigation | Retain restricted |
| Timeout on delete | API result unknown | Reconcile before update |
| Delete operation retry | Idempotency key reused | No duplicate wrong-target deletion |

### 28.5. Kiểm thử dashboards, privacy và báo cáo

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Dashboard full scope | Known targets và counts | Unit/version/coverage shown |
| Partial scope | 2 of 10 providers offline | Badge/label partial, no false zero |
| Stock vs flow | Created 20/deleted 10 | Không suy current count nếu discovery drift |
| Logical vs physical | Incremental snapshot chain | Không cộng tùy tiện |
| Risk score | Policy weights | Không label là copy count |
| PII in metric label | Customer email, signed URL | Test fail/deny |
| Cross-tenant drilldown | Tenant A xem B resource IDs | Authorization deny |
| Missing timestamp | Count không có cutoff | Report invalid/needs review |
| Historical restatement | Contract version đổi | Annotation/recomputed history |
| SLA lag | Provider receipt pending | Outstanding alert |
| Coverage denominator zero | Không có known targets | N/A not full coverage |
| False all-deleted claim | Backups/copies unresolved | Fail report validation |
| New external recipient | Vendor chưa trong registry | Discovery and governance trigger |
| Count decreases due API failure | Sensor health failed | Not reported as successful cleanup |

### 28.6. Fixture kiểm thử tổng hợp

~~~yaml
copy_metric_test_fixture:
  environment: isolated-test
  metric_contract_ref: data-copy-count-v1

  source:
    dataset_ref: DATASET-TEST-ORDERS
    tenant_memberships:
      - TENANT-TEST-A
      - TENANT-TEST-B
    classification: confidential
    copy_ref: SOURCE-COPY-TEST

  known_copies:
    - ref: SOURCE-COPY-TEST
      kind: source
      state: active
    - ref: READ-REPLICA-TEST
      kind: read_replica
      state: active
    - ref: QA-CLONE-TEST
      kind: qa_clone
      state: active
    - ref: EXPIRED-EXPORT-TEST
      kind: csv_export
      state: pending_deletion
    - ref: HELD-BACKUP-TEST
      kind: recovery_backup
      state: on_hold
    - ref: VENDOR-EXPORT-TEST
      kind: external_recipient_copy
      state: retained_with_reason

  duplicate_events:
    - copy_ref: QA-CLONE-TEST
      provider_event_id: EVT-TEST-001
    - copy_ref: QA-CLONE-TEST
      provider_event_id: EVT-TEST-001

  non_stored_references:
    - ref: LINK-TEST-ONE
      target_copy_ref: VENDOR-EXPORT-TEST
    - ref: LINK-TEST-TWO
      target_copy_ref: VENDOR-EXPORT-TEST

  scan_coverage:
    known_targets: 4
    successful_targets: 3
    unknown_targets: 1

  expected:
    known_retained_logical_copy_count: 6
    non_source_copy_count: 5
    duplicate_events_change_count: false
    shared_link_adds_stored_copy: false
    known_target_scan_coverage_percent: 75
    not_scanned_target_is_zero_copies: false
    held_backup_not_deleted: true
    export_delete_requested_still_counted: true
~~~

Fixture dùng dữ liệu giả/opaque refs, không có production rows hoặc secrets. Số `6` đúng theo sáu `known_copies` trong fixture, không đại diện cho hệ thống thật.

## 29. Case study: tính Data copy count trên nền tảng thương mại đa tenant

### 29.1. Bối cảnh

Một ứng dụng thương mại có khách ở tenant A/B, primary order database, read replica, DR backups, support search, BI warehouse, test environments, CI và vendor delivery. Một cuộc rà soát phát hiện có nhiều copies ngoài planned data map.

~~~mermaid
flowchart TD
  A["Source orders DB C0"] --> B["Read replica C1"]
  A --> C["DR snapshots C2, C3"]
  A --> D["Support index C4"]
  A --> E["QA clone C5"]
  A --> F["Warehouse extract C6"]
  F --> G["Vendor CSV C7"]
  A --> H["Legacy Git fixture C8"]
  E --> I["CI test artifact C9"]
  J["Discovery / events / owners"] --> K["Copy registry"]
  B --> K
  C --> K
  D --> K
  E --> K
  F --> K
  G --> K
  H --> K
  I --> K
  K --> L["Metrics and risk decisions"]
~~~

### 29.2. Copy inventory được đối soát

| Ref | Representation | Purpose/state | Phân loại | Vấn đề |
|---|---|---|---|---|
| C0 | Source DB | Active operations | Confidential | Approved |
| C1 | Read replica | Active HA/read | Confidential | Approved |
| C2 | DR snapshot T1 | Retained DR | Confidential | Approved |
| C3 | DR snapshot T2 | Retained DR | Confidential | Approved |
| C4 | Support search index | Active support | Confidential | Approved if scoped |
| C5 | QA clone | Migration test ended | Confidential | Expired review |
| C6 | Warehouse extract | Finance reporting | Confidential/linkable | Fields review |
| C7 | Vendor CSV | External report | Confidential | Deletion confirmation pending |
| C8 | Legacy Git fixture | No current purpose | Confidential | Unauthorized historical copy |
| C9 | CI artifact | Test run closed | Confidential | Expired cleanup candidate |

**Counting rule của case:** mỗi resource C0–C9 là một known logical copy entity; snapshots C2/C3 được tính riêng như restore-point copy targets; replication blocks không được cộng thêm. Mọi tenanted membership được quản lý ở bảng khác. Cả 10 entities đều hiện hữu hoặc còn retained theo evidence của case.

### 29.3. Tính các chỉ số

- **Known retained logical copy count:** 10 (C0–C9).
- **Known non-source copy count:** 9 (C1–C9).
- **Known QA/CI copies requiring disposition review:** 2 (C5, C9).
- **Known unauthorized historical repository copy:** 1 (C8).
- **Known external vendor copy pending confirmation:** 1 (C7).
- **Known approved DR snapshot copies:** 2 (C2, C3), không xóa chỉ vì muốn giảm count.
- **Sensitive copy count:** tối đa 10 theo classification của ví dụ; muốn gắn số chính thức phải kiểm tra việc đánh giá source/derived và scope cho cả C0–C9.
- **Coverage:** giả sử 9/11 known provider/resource target groups scan thành công; coverage = 81,82% của **known targets**, không phải 81,82% toàn bộ dữ liệu thực tế.

Số “10” là **observed known count** trong illustrative inventory, không phải 10 copies đầy đủ của toàn tổ chức khi còn hai groups chưa quét được.

### 29.4. Câu hỏi thực hành

1. Xác định measurement contract: source included, snapshots included và thế nào là distinct copy.
2. Dựng graph C0–C9 và nêu derived vs physical replica relationships.
3. Vì sao C2/C3 không tự bị xem là unnecessary dù cùng customer data?
4. Phân biệt retention hết hạn của C5/C9 với quyền xóa ngay lập tức.
5. Nếu C7 có provider backups unknown, ghi count và coverage thế nào?
6. Nếu Git repo C8 từng được fork, đối soát thêm những locations nào?
7. Nếu C5 chứa cả A/B nhưng ticket của A yêu cầu cleanup, có được drop toàn clone không?
8. Viết SQL `COUNT(DISTINCT copy_ref)` theo measurement snapshot.
9. Thiết kế copy creation instrumentation để QA clone tạo ra đã được catalog.
10. Với C6, xây field minimization và limit BI drill-through.
11. Nếu provider C7 trả `202 Accepted` khi xóa, count có được giảm ngay không?
12. Tại sao không đếm một share link của C7 như một stored copy mới?
13. Với C8, nếu một commit mới xóa fixture, count có tự về 0 không?
14. Nếu cloud scanner tắt khiến C2/C3 biến mất khỏi dashboard, phân biệt với deletion thế nào?
15. Thiết kế alert cho expired export, missing owner và unexpected recipient.
16. Bổ sung source/tenant membership để dashboard tenant A không lộ B.
17. Viết data-quality gate yêu cầu 11 known targets được scan hoặc report partial.
18. Đề xuất cách giảm copy count mà không phá DR.
19. Viết runbook khi restore C2 hồi sinh một synthetic deleted subject.
20. Tạo kết luận “đã xác minh” và “chưa xác minh” khi đóng cleanup case.

### 29.5. Hướng xử lý

| Target | Hành động phù hợp | Chỉ số phụ |
|---|---|---|
| C0 | Giữ theo purpose | Source count |
| C1 | Giữ nếu HA/read purpose active | Approved replica count |
| C2/C3 | Giữ theo DR retention | Held/retained recovery copies |
| C4 | Rà search auth và deletion propagation | Derived sensitive copy count |
| C5 | Review owner/purpose, cleanup khi đủ điều kiện | Expired QA copy |
| C6 | Filter projection/aggregation, retention review | BI derived copy count |
| C7 | Chờ vendor confirmation theo contract | Third-party pending |
| C8 | Restrict repo, review history/forks và actual exposure | Unapproved historical copy |
| C9 | Cleanup CI artifacts/caches theo retention | Expired test copy |

Không có giải pháp “xóa 5 copies ngay để đạt target 5” khi chưa kiểm DR, hold, shared tenancy và downstream recipients.

### 29.6. Báo cáo case minh họa

~~~yaml
copy_metric_case_report:
  case_ref: COPY-METRIC-COMMERCE-42
  metric_ref: data-logical-copy-count-v1
  observation_cutoff: 2026-11-30T09:00:00Z
  source_dataset_ref: catalog/commerce-orders

  observed:
    known_retained_copies: 10
    non_source_copies: 9
    known_unauthorized_historical_copies: 1
    expired_qa_ci_copies_under_review: 2
    external_pending_confirmation: 1
    approved_dr_snapshot_copies: 2

  inventory:
    known_target_groups: 11
    successfully_scanned_groups: 9
    coverage_percent: 81.82
    unscanned_target_groups: 2
    external_subprocessor_replica_scope: unknown

  open_actions:
    - review_qa_clone_and_ci_artifact
    - investigate_legacy_git_history_and_forks
    - follow_up_vendor_deletion_confirmation
    - recheck_missing_inventory_groups

  statement:
    metric_status: partial_observed_known_copies
    all_physical_copies_disposed: not_claimed
    raw_customer_data_in_report: false
~~~

### 29.7. Diễn giải đúng mức

“Đã kiểm kê được 10 bản sao logic theo định nghĩa v1, trong đó 9 là bản phát sinh ngoài nguồn. Hai nhóm nguồn inventory chưa được quét và phạm vi replica nội bộ của vendor chưa xác minh; vì vậy 10 là **số đã biết**, không phải tổng chắc chắn.” Đây là một kết luận có ích và không thổi phồng mức đảm bảo.

## 30. Runbook khi Data copy count tăng/giảm bất thường

### 30.1. Phân biệt thay đổi thật và lỗi đo

| Tín hiệu | Nguyên nhân có thể | Hành động |
|---|---|---|
| Count đột ngột giảm | Scanner mất quyền hoặc deletions thật | Kiểm coverage và provider state |
| Count tăng sau onboard vendor adapter | Historical copies mới được phát hiện | Tag discovery origin |
| Expired copies tăng | Purpose ended nhưng cleanup chưa chạy | Owner/retention review |
| Sensitive external copies tăng | Export pipeline thay scope | DLP/egress and recipient review |
| DR copies giảm bất thường | Cleanup sai hoặc backup failure | Availability/DR incident |
| Vendor pending không giảm | Deletion receipts thiếu | Contract/SLA follow-up |
| Copy resurrected after restore | Old snapshot/backfill | Quarantine, deletion gate |
| Count quá lớn trong Kafka | Nhầm event messages với dataset copies | Sửa metric grain |
| Cost không giảm theo copy count | Blocks shared/compression/billing khác | Storage cost view riêng |
| Copy count bằng 0 nhưng unknown cao | Inventory incomplete | Không tuyên bố all deleted |

### 30.2. Quy trình triage

~~~text
metric anomaly detected
  -> identify contract version, time window, scope and freshness
  -> verify collectors, provider permissions and scan completion
  -> compare lifecycle events, provider listing and canonical identities
  -> classify changes: created, discovered, deleted, reclassified, stale
  -> assess classification, purpose, tenant, recipient and retention
  -> route copies to owner/security/privacy/DR as relevant
  -> contain unauthorized access/export only under approved authority
  -> reconcile copies and per-target evidence
  -> update metric and document uncertainty
  -> prevent recurrence at source and add regression tests
~~~

### 30.3. Không auto-delete khi thấy count vượt budget

Một snapshot được giữ vì legal hold hoặc DR không được xóa để bảng KPI đẹp hơn. Cần manifest được phê duyệt, kiểm dependencies và vendor-specific semantics. Ưu tiên ngăn copy mới không được phép và hạn quyền trước khi xóa.

### 30.4. Không tạo raw dump để điều tra metric

Khi một source dataset có 40 copies, không nhất thiết tải 40 bản raw data để so hash. Dùng object metadata, version IDs, source lineage, events, approved content fingerprints và limited protected inspection nếu thật sự cần. Investigation cũng có purpose/retention và có thể tạo thêm copy.

### 30.5. Sửa lại báo cáo khi số liệu sai

Nếu count thay đổi vì discovery bug hoặc identity dedup, ghi issue/correction, measurement contract/version và affected historical windows. Không xóa dấu vết số cũ hoặc mô tả như deletion success khi thực tế là lỗi đếm.

## 31. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Không định nghĩa “copy” | Các teams đếm khác nhau | Measurement contract version |
| Đếm mỗi row là một dataset copy | Inflated counts | Tách row count và location count |
| Đếm share link là stored copy | Overcount | Access footprint metric riêng |
| Coi mỗi PITR timestamp là full backup | Overcount cực lớn | Restore point/window metric |
| Bỏ qua versions/replicas | Undercount | Provider-aware inventory |
| Đếm incremental blocks như full datasets | Sai physical/logical semantics | Tách version/physical views |
| Dedupe bằng hash nội dung duy nhất | Gộp các recipients khác nhau | Canonical location identity |
| Đếm mỗi connector record | Double count | Cross-system ID mapping |
| Dùng mutable filename làm identity | Rename làm count nhảy | Stable resource refs |
| Count export request thay copy materialized | False positive | Verify existence |
| Trừ created−deleted làm current | Drift/events missing | Reconciled inventory stock |
| API delete accepted là đã xóa | Underreport retained copies | Per-target verification |
| Xóa source là xóa vendor copy | External retention còn | Recipient register |
| Vendor count=1 là mọi physical replicas | Overclaim | Downstream scope unknown |
| Không đăng ký local dev copies | Shadow copies | Synthetic/managed dev policy |
| Docker container stopped là xóa volume | Stale DB state | Volume inventory |
| File bị xóa khỏi Git HEAD là xóa toàn | History/forks remain | Copy lineage review |
| Logs/APM không xem là data copy | PII đi vào telemetry | Egress and log inventory |
| Masked production data coi là anonymous | Linkability risk | Classification/risk review |
| RAG embeddings coi không liên quan | Sensitive derivatives còn | AI data lineage |
| Backup retention lock coi “rác” | Phá legal/DR obligations | Hold-aware review |
| Dọn shared multi-tenant snapshot | Xóa nhầm B | Granular dependency decisions |
| Scan fail → count=0 | False deletion success | Coverage health/unknown |
| Quét 80% targets rồi báo tổng tuyệt đối | Misleading KPI | Known count + coverage |
| Không tách historical discovery | Trend hiểu sai | Discovery vs creation |
| Thay định nghĩa không annotate | False trend | Version/restate |
| Trộn stock và flow | Công thức không đúng | Gauge/counters riêng |
| Đưa copy_ref/customer ID vào metric labels | Cardinality và lộ dữ liệu | Bounded labels |
| Tăng count là breach đã xác nhận | False severity | Assess audience/access |
| Giảm count là privacy cải thiện | Có thể chỉ mất sensor | Risk and quality checks |
| Tối thiểu hóa bằng xóa DR backups | Availability failure | Recovery guard |
| Một tenant thấy cross-tenant copy refs | Information leak | Trusted tenant auth |
| Chỉ báo tổng count | Không biết copy nào cần xử lý | Breakdown theo purpose/status |
| Metric report raw file URLs | New exposure | Protected opaque refs |
| Không test restore | Deleted data resurfacing | Restore ledger barrier |
| Chỉ tối ưu storage cost | Bỏ risk/retention | Multi-objective governance |

## 32. Checklist triển khai Data copy count

### 32.1. Định nghĩa và inventory

- [ ] Có metric contract, owner, version, observation timestamp và scope.
- [ ] Định nghĩa rõ logical, physical/version, subject footprint và access count.
- [ ] Công bố source-inclusive hay non-source.
- [ ] Có canonical copy identity và dedupe rule theo provider/recipient.
- [ ] Phân biệt virtual reference/view với materialized copy.
- [ ] Có registry gồm source lineage, parent copy, representation và recipient.
- [ ] Có classification, purpose, owner, tenant, retention, hold và evidence ref.
- [ ] Có mapping shared multi-tenant copy không đếm trùng global.
- [ ] Có discovery cho DB, cloud storage, snapshots, object versions, CI, Git, logs, Kafka, SaaS và AI.
- [ ] Historical vendors/offboarded integrations được xem xét.
- [ ] Local dev copies được quản lý trong phạm vi thiết bị được phép.
- [ ] Dữ liệu masked/pseudonymized không tự bị loại khỏi classification/risk review.

### 32.2. Đo lường và chất lượng

- [ ] Metrics dùng stock snapshot đã reconcile, không chỉ cộng events.
- [ ] Có distinct copy identity cho group/count queries.
- [ ] Có copy creation/delete lifecycle events, idempotent handling.
- [ ] Có periodic reconciliation, pagination và provider scan health.
- [ ] Missing provider scan không tự thành zero copy.
- [ ] Có `first_observed_at` riêng với `created_at` khi cần.
- [ ] Scan started/finished/observation times và lags được ghi rõ.
- [ ] Có measurement version hoặc historical restatement khi contract đổi.
- [ ] Báo known copy count kèm coverage, unknown target groups và freshness.
- [ ] Có separately reported external subprocessor scope.
- [ ] Counters và gauges đúng ý nghĩa, không trộn stock với flow.
- [ ] Không đưa identifiers nhạy cảm vào metrics labels.
- [ ] Evidence không chứa raw PII, credentials hoặc signed URLs.
- [ ] Có negative tests cho duplicate events, version drift, API outage và missing pagination.

### 32.3. Retention và tối thiểu hóa

- [ ] Tách approved, unapproved, expired, orphan, held và pending copies.
- [ ] Không xóa DR/legal hold copies chỉ vì count tăng.
- [ ] Có policy cho purpose expiry, TTL, owner reviews và exception.
- [ ] Có approval/manifest cho deletion irreversible.
- [ ] Pending delete không bị trừ khỏi retained metric quá sớm.
- [ ] Object versions, replicas, backups và vendor copies được đối soát.
- [ ] Restore/replay áp current deletion ledger/ACL trước serving.
- [ ] Có follow-up cho third-party deletion confirmations.
- [ ] Có prevention tại source cho exports/logs/AI/QA copies không cần.
- [ ] Không tải raw dataset để chạy metric inventory nếu metadata đủ.
- [ ] Review external recipients, copy access và data sharing policies.
- [ ] Đánh giá cost metrics riêng với số logical copies.

### 32.4. Dashboard, cảnh báo và governance

- [ ] Dashboard cho thấy scope, owner, contract version và last scan.
- [ ] Có trends theo classification, recipient, environment và purpose.
- [ ] Có breakdown newly created vs newly discovered old copies.
- [ ] Coverage denominator và stale/partial status được hiển thị.
- [ ] Alerts dựa risk, không chỉ total copies > arbitrary N.
- [ ] Alerts không chứa raw file paths, secret URLs hoặc customer records.
- [ ] Có owner/escalation khi xuất hiện missing inventory hoặc external copies.
- [ ] Có rule theo dõi unexpected decrease of DR backups.
- [ ] Có phân quyền đọc dashboard/asset drilldown theo tenant và role.
- [ ] Có response runbook khi count thay đổi do sensor failure.
- [ ] Tests synthetic chứng minh dedup, deletion state, shared tenant và provider gaps.
- [ ] Có evidence giải thích tình trạng chưa xác minh thay vì all-deleted claim.
- [ ] Data governance, privacy, security, platform, vendors và DR cùng sở hữu các phần liên quan.
- [ ] Báo cáo copy reduction gắn với việc **giữ đúng những bản sao cần thiết** và không tái tạo dữ liệu ngoài purpose.

## 33. Tổng kết: Data copy count là phép đo có định nghĩa, không phải một con số tuyệt đối

**Data copy count** giúp tổ chức trả lời **có bao nhiêu bản sao dữ liệu đã được biết, chúng ở đâu, tồn tại cho mục đích gì, ai được truy cập, khi nào hết hạn và bản nào cần xử lý**. Nhưng số đếm chỉ có ý nghĩa khi có **copy identity, measurement grain, data lineage, classification, inventory coverage và verification states** rõ ràng.

~~~text
Source inventory + purpose + classification
  -> canonical copy entities and lineage graph
  -> creation/transfer/delete lifecycle events
  -> provider inventory and periodic reconciliation
  -> logical count + physical/version/subject views
  -> retention, risk, owner and recipient breakdown
  -> coverage/freshness/unknowns alongside metrics
  -> approved reduction and deletion workflows
  -> per-target verification and restore safeguards
  -> trustworthy dashboard, alerts and continuous improvement
~~~

**Điểm cần ghi nhớ:** *Một bản sao được biết không đại diện cho mọi bản sao có thể tồn tại; một bản được yêu cầu xóa không đồng nghĩa đã xóa; và ít copies không luôn là ít rủi ro.* Thiết kế chỉ số tốt phải **phân biệt stored copy với link và physical replica, tách source/tenant memberships với unique entities, ghi trạng thái giữ/xóa và công bố độ bao phủ/độ mới của số liệu**. Mục tiêu cuối cùng không phải làm tổng count nhỏ bằng mọi giá, mà là **giảm bản sao không cần thiết, giữ đúng bản phục vụ nghiệp vụ/DR/records và quản trị minh bạch toàn bộ đường đi của dữ liệu**.







