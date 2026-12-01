# Record reconciliation trong migration: đối soát bản ghi, bảo toàn chính sách và vòng đời dữ liệu

## 1. Record reconciliation là gì và cần giải quyết điều gì?

**Record reconciliation** là quá trình đối chiếu có phương pháp các bản ghi và trạng thái liên quan giữa **nguồn dữ liệu, luồng chuyển đổi, hệ thống đích và các bản sao** trong hoặc sau migration, để xác định **đã chuyển đúng cái gì, thiếu/thừa/sai cái gì, vì sao sai và cần xử lý thế nào**. Mục tiêu không chỉ là so hai tổng số hàng. Một migration có thể đủ hàng nhưng **ghép sai tenant, làm mất nhãn Restricted, phục hồi dữ liệu đã xóa, mở rộng trường chia sẻ hoặc áp retention sai**.

Trong chương **Migration** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, reconciliation phải gắn với mục tiêu xây **chính sách phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm, mục đích xử lý và phạm vi chia sẻ, đến **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ logs/backups/test datasets** trong toàn bộ vòng đời. Khi di chuyển sang một data warehouse, SaaS, database version mới hoặc kiến trúc đa vùng, điều quan trọng là **không đánh đổi bảo vệ dữ liệu để lấy tỷ lệ copy thành công cao**.

Ví dụ: nguồn có 10.000 customer records; đích cũng có 10.000 records. Tuy nhiên 100 records của tenant A nhận nhầm tenant B, 50 records đã hết retention được migrate trở lại và 200 fields bị bỏ qua masking. **Row count parity = 100%** vẫn không có nghĩa reconciliation đạt.

### Kết quả học tập

Sau bài học, người học có thể:

1. Định nghĩa **đơn vị đối soát, source of truth, migration contract và cutover point**.
2. Phân biệt **count parity, identity parity, content/semantic parity, classification/policy parity và lifecycle parity**.
3. Chọn **khóa so khớp an toàn, tenant namespace, version và CDC watermark**.
4. Phát hiện **missing, extra, duplicate, mismatch, stale, wrong-tenant, incorrectly deleted và resurrected records**.
5. Đối chiếu **field-level minimization, masking, label inheritance, purpose-to-field, recipient restrictions và retention**.
6. Xây quy trình **snapshot + backfill + CDC + freeze/cutover + differential validation + repair**.
7. Thiết kế **failure states, reconciliation ledger, repair plan, risk-based triage, rollback/restore guards**.
8. Viết ví dụ **PostgreSQL SQL, Java/Spring Boot, YAML, JSON, Mermaid, Gherkin**.
9. Đánh giá **bản sao cloud/SaaS/logs/test/AI/search indexes** và những hạn chế của bằng chứng.
10. Thực hành với tình huống multi-tenant, bộ kiểm thử, bài tập và checklist vận hành.

## 2. Những khái niệm không được nhầm

| Khái niệm | Ý nghĩa | Ranh giới |
| --- | --- | --- |
| **Migration** | Chuyển dữ liệu/process từ hệ cũ sang hệ mới. | Có thể gồm schema transformation, re-key, change of storage/processor. |
| **Reconciliation** | Chứng minh/chỉ rõ chênh lệch theo contract và phạm vi. | Không tự sửa mọi chênh lệch. |
| **Validation** | Kiểm invariant, rule, quality, control. | Là một phần của đối soát, có thể pre/post-cutover. |
| **Matching/record linkage** | Xác định hai records có biểu diễn cùng một logical entity không. | Fuzzy match không phải quyền merge dữ liệu. |
| **Deduplication** | Giải quyết duplicate records/events theo rule. | Có thể làm giảm số hàng hợp lệ; phải giữ lineage. |
| **Transformation** | Đổi schema/format/field; có thể mask/tokenize/drop. | Expected difference cần contract, không mặc định lỗi. |
| **CDC (change data capture)** | Theo dõi insert/update/delete từ source sau snapshot. | Cần ordering, watermark, schema version và deletion semantics. |
| **Backfill** | Chuyển dữ liệu lịch sử theo batch. | Không thay CDC hoặc deletion ledger. |
| **Cutover** | Chuyển quyền đọc/ghi sang target. | Chỉ sau gates và phương án rollback đủ an toàn. |
| **Rollback** | Trở về hệ cũ/phiên bản trước theo kế hoạch. | Không tự phục hồi dữ liệu đã hết hạn hoặc đã có quyết định xóa. |
| **Retention reconciliation** | Kiểm lịch giữ/xóa/hold đúng sau migration. | Khác count reconciliation. |
| **Copy inventory** | Danh sách source, replica, cache, export, log, backup, downstream. | Một target database không bao trùm mọi data copy. |

### Reconciliation là kiểm *tương đương theo hợp đồng*, không nhất thiết byte-for-byte

Nếu migration có mục tiêu **loại date_of_birth vì không còn cần thiết**, source có field DOB còn target không có là **expected minimization**, không phải missing-data error. Nếu source lưu email plaintext nhưng đích chỉ giữ **tokenized contact route**, so raw strings sẽ sai về mặt thiết kế; cần kiểm **đúng mục tiêu transform và khả năng phục vụ mục đích được duyệt**, không khôi phục raw email vào target để đạt checksum.

### Không tự suy đúng từ một tín hiệu

Một record có **cùng ID** chưa chắc đúng tenant/version; có **cùng hash** chưa chắc có quyền chia sẻ đúng; **tất cả CDC offsets applied** chưa chứng minh không miss DDL hoặc vendor copies. Nhiều lớp bằng chứng phải bổ sung nhau.

## 3. Threat model: reconciliation thất bại có thể gây rủi ro gì?

Các kịch bản thường gặp:

| Failure mode | Ví dụ | Tác động |
| --- | --- | --- |
| **Missing record** | Một user order biến mất vì batch timeout. | Mất tính toàn vẹn, sai business/subject rights. |
| **Extra record** | Tệp đã hết hạn được backfill lần nữa. | Over-retention, data resurrection. |
| **Wrong tenant mapping** | Old IDs trùng giữa tenant A và B. | Truy cập chéo tenant, confidentiality breach. |
| **Duplicate entity** | Retry tạo hai customer profiles. | Sai consent/retention, repeated notifications, identity confusion. |
| **Field corruption** | Unicode normalization, timezone, decimal precision. | Mất ý nghĩa, sai nghiệp vụ/định danh. |
| **Classification downgrade** | Restricted → Internal do default label. | DLP/masking/encryption/access yếu hơn. |
| **Purpose/recipient drift** | Target data lake chia sẻ field cho analytics mới. | Vượt mục đích được phép. |
| **Masking failure** | CSV export mất redaction nhưng vẫn gắn test tag. | Raw sensitive data tại kênh mới. |
| **Delete/hold conflict** | Tombstone tới trễ, target giữ record đã bị xóa. | Over-retention, restoration trái policy. |
| **CDC ordering bug** | DELETE ở offset 200 bị INSERT cũ offset 180 áp sau. | Resurrected record. |
| **Audit gap** | Log collector offline trong cutover. | Không thể xác minh action/violation. |
| **Backup/derived copies** | Warehouse target đã xóa nhưng vector index/backup chưa. | Dữ liệu tiếp tục tồn tại ngoài target. |
| **Reconciliation data leak** | Tool dump raw PII vào report để diff. | Tự tạo thêm bản sao không được kiểm soát. |
| **False parity** | Đếm số hàng bằng nhau dù mapping 1:n sai. | Sai lệch bị che bởi aggregate. |

### Business integrity và data protection đi cùng nhau

Đối soát financial amount, booking time hoặc email delivery route ảnh hưởng tính toàn vẹn nghiệp vụ. Nhưng trong service này, **bảo mật không phải bước hậu kiểm tùy chọn**: một target có đủ amount mà sai tenant, label, retention hoặc public export policy phải được xem là **security/privacy blocker** trước cutover.

### Kênh ít được quan sát

Một migration có thể copy dữ liệu qua **temporary staging bucket, CDC stream, dead-letter queue, CI artifact, developer laptop, vendor diagnostic log, search index, AI embeddings hoặc backup snapshots**. Thiếu bản ghi telemetry ở một kênh là **coverage gap**, không phải bằng chứng kênh đó không có dữ liệu.

## 4. Định nghĩa đối tượng, phạm vi và source of truth

Trước khi viết query, phải thống nhất **đang đối soát cái gì**:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Logical entity? | Customer, order, support ticket, document, deletion request. |
| Source of truth tại mốc nào? | Source snapshot S + CDC through committed offset W. |
| Khóa định danh? | Composite (tenant_ref, source_system_ref, source_record_ref). |
| Target representation? | Re-key to immutable target UUID, split contact fields, no DOB. |
| Data in scope? | Active records with permitted purpose and retention eligibility. |
| Expected exclusions? | Deleted/expired/unapproved fields; valid hold handled separately. |
| Transform rules? | Canonicalized phone, tokenized contact, filtered note, tier propagation. |
| Policy versions? | Classification v6, purpose-field contract v3, retention v4. |
| Time zone/watermark? | UTC, snapshot cutoff and CDC confirmed commit sequence. |
| Copy scope? | Primary target + search/replica/cache/export/backup schedule. |

### Source of truth có thể khác cho từng chiều

Source relational DB có thể là **nguồn sự thật của customer status**, trong khi **consent service** là authority cho permitted purpose và **retention/deletion ledger** là authority cho quyền lưu/xóa. Không cho một source DB snapshot cũ ghi đè **latest deletion decision** hoặc **latest access restriction** chỉ vì nó từng chứa bản ghi.

### Snapshot phải có identity và version

Một reconciliation run cần **source_snapshot_ref, target_snapshot_ref, schema/policy version, extraction time range, watermark, source instance identity và evidence refs**. Nếu read source đang thay đổi liên tục mà không có repeatable snapshot/CDC contract, câu hỏi “hai bên có giống nhau không?” chưa đủ xác định.

### Data in scope không đồng nghĩa tất cả data trong source

Những records **đã hết retention, không có business purpose hiện hành, thuộc tenant không được chọn hoặc chờ deletion** có thể phải **không xuất hiện** ở target. Chỉ đối soát parity trên **expected eligible subset**; đồng thời đối soát exclusions để phát hiện **unexpected extra/over-retained target records**.

## 5. Invariant: các điều kiện phải đúng sau migration

Một invariant là tính chất cần giữ hoặc đạt sau chuyển đổi. Không chỉ có equality của row counts.

| Lớp invariant | Phát biểu ví dụ | Bằng chứng |
| --- | --- | --- |
| **Population** | Mọi eligible logical entity có exactly one expected target representation. | Source manifest, target keys, join cardinality. |
| **Identity** | Không có merge cross-tenant; source-to-target ID mapping ổn định. | Versioned ID map, uniqueness constraints. |
| **Content/semantic** | Required non-sensitive fields giữ nghĩa; transformed fields đúng spec. | Typed normalization, approved comparison methods. |
| **Classification** | No unauthorized sensitivity downgrade; labels/categories được gán đúng. | Source-target label policy test và content canaries. |
| **Purpose/field minimization** | Target không chứa fields ngoài allowlist cho purpose mới. | Schema/field inventory, projection contract tests. |
| **Authorization** | Tenant/record/field access không rộng hơn policy hiện hành. | PEP negative tests, RBAC/ABAC mapping. |
| **Retention** | TTL/hold/expiry version preserved or recalculated correctly. | Retention ledger/target scheduled expiry. |
| **Deletion** | Deleted/tombstoned source entities không còn accessible/active ở target. | Deletion watermark, anti-resurrection test. |
| **Copy lifecycle** | New replicas/cache/search/backup có owner, status, retention. | Copy registry and sampled proof. |
| **Audit/evidence** | Source/target transfer và repair actions có safe traceable evidence. | Protected audit chain/metrics. |
| **Availability/performance** | Cutover không tạo throughput failure/unsafe bypass. | Load, retry, queue/backpressure tests. |

### Không được “repair” bằng cách phá invariant quan trọng hơn

Nếu thiếu target customer do source record đã được xóa theo quyết định mới, **copy lại để đạt row count parity** là sai. Nếu target bị thiếu DOB do field deliberately dropped, **khôi phục DOB để đạt content checksum** là sai. Fix phải dựa **expected-state contract**, không dựa “hai bên giống nhau bằng mọi giá”.

### Phân loại gate

**Hard gates:** cross-tenant mapping, unauthorized Restricted disclosure, active deletion resurrection, purpose/recipient breach, raw sensitive logging, invalid current authorization. **Risk-accepted/tolerated differences** chỉ khi có authority, ví dụ mismatch low-risk field chờ repair trong thời hạn rất ngắn, có documented owner. Mọi quyết định chịu **legal/contract constraints**, không thể miễn bằng ngưỡng phần trăm.

## 6. Logical record identity và khóa ghép an toàn

Trong migration, source và target có thể dùng ID khác nhau. Quy tắc matching cần giải thích **identity, namespace, version, multiplicity**.

### Composite identity

~~~text
logical_record_key =
  verified_source_system
  + verified_tenant_scope
  + stable_entity_type
  + source_record_identifier

target_key =
  allocated_immutable_target_identifier

mapping_evidence =
  run_ref
  + source_snapshot
  + mapping_rule_version
  + decision_evidence_ref
~~~

Nếu customer_id=42 xuất hiện ở tenant A và B, join chỉ theo 42 sẽ gây **cross-tenant contamination**. Nếu source uses mutable emails làm primary key, đổi email có thể khiến migration coi một người là hai entities hoặc ghép hai người chung địa chỉ hộ gia đình.

### Các dạng matching

| Cách matching | Khi dùng | Bẫy |
| --- | --- | --- |
| **Exact immutable key** | Source record stable ID trong namespace rõ. | Tenant/source namespace trùng lặp. |
| **Versioned source→target map** | Re-key, split tables, vendor-generated IDs. | Mapping sửa sau cutover không audit. |
| **Composite business key** | Khi source không có immutable ID nhưng business uniqueness được chứng minh. | Business key có thể đổi hoặc reused. |
| **Deterministic normalization** | Case-fold/phone format/date normalization phù hợp. | Loss of significant distinctions, locale/Unicode. |
| **HMAC or scoped token match** | Hạn chế chia sẻ raw identifier trong workspace đối soát. | Key scope/collision/rotation and low entropy nuances. |
| **Probabilistic/fuzzy linkage** | Legacy records thiếu identifiers chắc chắn. | False merges, cross-person/cross-tenant privacy risk. |

### HMAC không tự là anonymization

HMAC với **secret key** và domain-separated scope có thể dùng tạo token cho matching, nhưng vẫn có khả năng **linkability** và là sensitive metadata. Đừng dùng SHA-256 thuần email/phone rồi coi đã ẩn danh: dữ liệu low-entropy có thể bị dictionary attack. Không lưu mapping key trong logs/SQL source code; phải quản lý **KMS/rotation, access control, retention và collision handling**.

### Fuzzy matching là quyết định cần kiểm chứng

Hai hồ sơ có cùng tên/ngày sinh không tự là cùng người. Dùng **candidate generation + match confidence + independent adjudication** cho ambiguous merges, đặc biệt với sensitive records. **Không tự merge** khi khác tenant, có deletion/consent conflict hoặc chỉ có weak similarity; ghi **AMBIGUOUS_MATCH** để human review theo quyền.

## 7. Cardinality: one-to-one, one-to-many và many-to-one

Migration thường không giữ một dòng nguồn tương ứng một dòng đích. Ví dụ **customer profile tách thành customer, contact_route, consent_ref**, hoặc nhiều source contact rows hợp nhất thành một entity mới. Reconciliation phải dùng **logical entity + expected transformation graph**.

| Source→target | Ví dụ | Điều kiện đối soát |
| --- | --- | --- |
| **1:1** | order row → order row, re-key. | Một source eligible tương ứng đúng một target active. |
| **1:n** | ticket → ticket + redacted note + attachment ref. | Đúng tập child objects theo contract, không orphan/duplicate. |
| **n:1** | Legacy duplicate contacts → canonical customer. | Merge đã thẩm định, provenance của từng source, consent/retention restrictions. |
| **n:m** | Events → normalized event and purpose mappings. | Explicit relation table, cardinality/field policy. |
| **1:0 intentional** | Expired/deleted record hoặc field bị loại. | Exclusion reason and deletion evidence, không đánh missing. |
| **0:1 intentional** | Target operational metadata được tạo mới. | Classified allowed target-only field và owner/retention. |

### Split/merge phải giữ lineage

Nếu hai source accounts hợp nhất, cần lưu **source identity references, dedup rule version, reviewer evidence, conflicts và effective policy**. Khi một trong hai có **revoked consent, stricter classification hoặc hold**, không tự chọn record mới nhất và bỏ qua restrictions. Đừng hợp nhất hai tenants để giảm số records.

### Count parity cần dùng đúng unit

Ví dụ 1.000 source tickets được tách thành **1.000 target ticket records + 1.000 redacted note objects + 300 attachment references**. Target count = 2.300 là **expected**, không phải duplication. Báo **logical ticket parity=1.000/1.000** và child-object coverage theo contract. Đối chiếu join/cardinality map trước khi tính variance.

## 8. Mốc dữ liệu: snapshot, watermark và consistency

Trong hệ đang hoạt động, source liên tục thay đổi. So các query lúc 09:00 và 09:03 có thể tạo missing/extra giả. Cần **snapshot consistency và CDC high-watermark**.

### Thuật toán migration tổng quát

1. **T0:** chốt source snapshot hoặc repeatable extraction boundary, ghi schema/policy/version.
2. **B0:** backfill dữ liệu eligible từ snapshot, thực hiện transformations.
3. **W0+:** phát/capture source changes sau boundary theo ordered log/CDC.
4. **Apply:** idempotent changes với source commit sequence, giữ tombstones và current policy.
5. **Catch-up:** target bắt kịp một **stable agreed watermark W**.
6. **Validate:** đối soát source expected state at W với target applied state at W, gồm lifecycle.
7. **Freeze/cutover:** phối hợp write routing, maintenance window hoặc proven consistency strategy.
8. **Post-cutover:** tiếp tục reconciliation, monitor access/copies, sửa gaps.

### Event time, commit time và received time

Một business event có **occurred_at**, source transaction có **commit sequence/LSN**, collector có **received_at**, target có **applied_at**. Khi quyết định thứ tự updates/deletes, thường cần **source commit ordering per key**, không dựa vào wall-clock hay HTTP arrival. NTP đồng bộ không bảo đảm causal ordering khi clocks skew hoặc queue reorder.

### Điểm cắt W phải có bằng chứng

Nếu source đã tới offset 500 nhưng target mới apply 490, count comparison có thể báo thiếu 10 rows dù pipeline vẫn đang catch up. Một manifest tốt ghi:

~~~text
source_snapshot_ref = snap_2026w48_demo
source_cdc_low_watermark = LSN_1000
agreed_cdc_high_watermark = LSN_1800
target_applied_watermark = LSN_1800
policy_version = label_and_retention_v6
source_schema_version = customer_v4
target_schema_version = customer_target_v5
reconciliation_state = READY_FOR_COMPARISON
~~~

Chỉ so records trên khoảng nhất quán theo spec. Các luồng có **multi-shard offsets** phải quản lý **vector of watermarks/shard boundaries**, không giả một số LSN toàn hệ nếu không tồn tại global order.

## 9. Dữ liệu đủ điều kiện migration và intentional exclusions

Không phải mọi source record đều nên copy. Trước extraction cần lập **eligibility predicate** dựa vào business purpose, retention, tenant scope, consent/authorization khi có, legal holds và object lifecycle.

| Trường hợp | Expected target state | Yêu cầu chứng minh |
| --- | --- | --- |
| **Active eligible** | Present in approved target scope. | Snapshot eligibility and identity mapping. |
| **Expired/no purpose** | Absent hoặc properly deleted/restricted theo policy. | Retention schedule and decision version. |
| **Deletion requested/fulfilled** | No active resurrection; propagation/copies managed. | Deletion ledger and anti-replay guard. |
| **Valid scoped hold** | Preserve specified evidence only, restricted purpose. | Hold authority/scope/review/release. |
| **Tenant excluded from migration** | No corresponding active target records. | Tenant boundary manifest. |
| **Field no longer necessary** | Field absent or transformed per contract. | Source→target field mapping tests. |
| **Unsupported format** | Quarantine/review or documented exclusion, not silently clean. | Inspection status/owner and risk treatment. |
| **Ambiguous matching** | Pending human review/isolated, not auto-merged. | Candidate evidence and refusal to cross tenant. |

### Deletion decisions cần ưu tiên hơn snapshot cũ

Giả sử snapshot ngày 1 chứa customer C; ngày 2 hệ nhận và xử lý quyết định xóa; ngày 3 batch snapshot chậm tới target. Nếu pipeline **INSERT C** theo snapshot mà không đối chiếu deletion ledger/CDC, C bị hồi sinh. Phải áp **current deletion authority/version**, tombstone ordering và **prevent older writes**.

### “Không migrate” chưa phải “đã xóa nguồn”

Loại record khỏi target chỉ làm giảm copies tại target. Source, backup và staging có thể vẫn giữ dữ liệu theo lịch riêng; cần **migration decommission/retention plan** để xử lý source sau cutover. Không tuyên bố data subject deletion hoàn tất chỉ từ target absence.

## 10. Đối soát từng field theo migration contract

**Field mapping contract** quy định expected transformation, purpose và classification chứ không chỉ tên cột:

| Source field | Target representation | Rule và lý do |
| --- | --- | --- |
| tenant_id | verified_tenant_ref | Preserve trusted namespace, no client override. |
| customer_id | target_customer_ref + ID map | Stable identity, protected mapping. |
| customer_email | contact_route_token | Remove plaintext for delivery purpose where approved. |
| phone | omitted from analytics target | Not needed for approved reporting. |
| order_amount | decimal exact + currency | Preserve financial meaning, no rounding drift. |
| created_at | UTC timestamp with documented precision | Avoid timezone ambiguity. |
| free_text_note | redacted_issue_summary | Minimized output with residual-sensitive content review. |
| sensitivity_label | effective classification and provenance ref | No unauthorized downgrade. |
| retention_until | target retention rule/version | Respect current applicable schedule. |
| deletion_state | deletion/tombstone ledger ref | Prevent resurrection and replay. |

### Phân biệt ba loại chênh lệch

1. **Expected transform:** lowercasing canonical email cho routing khi spec cho phép, bỏ DOB, tokenization, split table.
2. **Unexpected data mismatch:** amount sai, customer entity bị nối nhầm, redaction làm lộ raw note, missing required label.
3. **Not comparable / unknown:** raw source inaccessible, target vendor không cung cấp mapping, format unsupported, missing policy version.

Đánh **EXPECTED** chỉ khi có **approved rule version** và test; không dùng một fallback “known difference” quá rộng để che toàn bộ mismatches.

### Data normalization cần cẩn thận

Các lỗi thường gặp: leading zero trong account numbers, Unicode combining marks, locale-specific case folding, phone E.164 với extension, địa chỉ không thể chuẩn hóa chỉ bằng trim, timestamp DST, decimal vs floating point, NULL vs empty, JSON field order/array order, enum rename, encoding/invalid byte handling. **Normalize chỉ phần đã được contract định nghĩa**, không tự loại khác biệt có ý nghĩa.

## 11. Row hashes, checksums và khi nào chúng gây hiểu lầm

Checksums hữu ích phát hiện thay đổi nhanh, nhưng **cùng hash hoặc tổng checksum** không chứng minh chính sách đúng hay nguồn–đích phù hợp nghiệp vụ.

### Mô hình so

~~~text
canonical_compare_payload(record, contract_version) =
    approved_fields_only
  + normalized_types_and_nulls
  + stable_key_and_schema_version
  + explicit redacted_or_tokenized_placeholders

content_fingerprint =
    collision-resistant digest of canonical payload

not included in generic report:
    raw PII, secret, free-text sensitive body, full source dumps
~~~

### Phân biệt hash và HMAC

Hash của **phone/email/small categorical domains** có thể bị đoán; dùng HMAC với key được bảo vệ nếu cần tạo **comparison tokens** ngoài data boundary, nhưng HMAC **không biến identifier thành anonymous** và vẫn có linkability. Nếu hai hệ dùng key khác nhau, token không so trực tiếp; cần **trusted comparison service** thay vì đưa plaintext ra analytics.

### Limitations

| Vấn đề | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Order dependence** | CSV/JSON keys đảo thứ tự làm hash khác. | Versioned canonicalization. |
| **Numeric precision** | 1.0 vs 1.00, float rounding. | Typed decimal comparison. |
| **Semantic transform** | Source plaintext vs target token. | Transform-specific expected-value test. |
| **Null ambiguity** | NULL vs empty string. | Explicit contract for semantics. |
| **Hash collision** | Digest equality không là chứng minh toán học tuyệt đối. | Strong digest, independent checks/risk assumptions. |
| **Low entropy** | Hash email có thể reverse qua dictionary. | Protected HMAC/key and access controls. |
| **Data leakage** | Logs chứa canonical payload để debug. | Safe hashes/counters/evidence refs only. |
| **Wrong tenant** | Content identical nhưng owner mapping khác. | Include verified tenant/identity in invariant. |
| **Lost label** | Data bytes giống nhau, target Public. | Compare policy metadata separately. |

### Aggregated hash không đủ cho triage

Một Merkle tree/checksum theo partition có thể khoanh vùng chênh lệch nhanh, nhưng khi thất bại cần **key-level differential reconciliation** theo quyền, không dump toàn bucket. Nếu checksum matching mà record count/label/ACL/retention checks fail, migration vẫn không đạt.

## 12. Reconciliation states và phân loại sai lệch

Một run nên phân biệt **status kỹ thuật của job, trạng thái bản ghi và outcome đánh giá rủi ro**. Không gộp tất cả thành SUCCESS/FAILURE.

### Trạng thái bản ghi

| State | Ý nghĩa | Action |
| --- | --- | --- |
| **MATCHED_EXPECTED** | Source eligible và target đúng theo contract. | Mark verified with reference/version. |
| **MISSING_TARGET** | Expected active target record không có. | Verify CDC lag, repair if truly required. |
| **UNEXPECTED_TARGET** | Target record không có expected eligible source. | Quarantine/review deletion/tenant. |
| **DUPLICATE_TARGET** | Nhiều target active cho một logical source. | Analyze retries/re-key, remediate references. |
| **AMBIGUOUS_MATCH** | Candidate mapping chưa đủ evidence. | Human review, no unsafe auto-merge. |
| **CONTENT_MISMATCH** | Required semantic content khác contract. | Diff typed fields, verify transform. |
| **POLICY_MISMATCH** | Label, purpose, tenant rights, masking hoặc recipient sai. | Security/privacy blocker, contain access. |
| **RETENTION_MISMATCH** | TTL/hold/schedule sai. | Current lifecycle authority correction. |
| **DELETE_NOT_PROPAGATED** | Source deletion/tombstone chưa áp. | Stop active use, repair deletion/copy graph. |
| **RESURRECTED** | Old source/backup event phục hồi record đã phải xóa. | Immediate anti-replay containment. |
| **CDC_PENDING** | Target chưa đến agreed watermark. | Wait state/retry, không gọi missing cuối cùng. |
| **EXPECTED_EXCLUSION** | Record deliberately omitted per approved rule. | Proof of approved exclusion and target absence. |
| **UNSUPPORTED/UNKNOWN** | Thiếu scan/source/target evidence. | Quarantine/owner, no invented match. |

### Trạng thái run

~~~text
PLANNED
 -> SNAPSHOT_CAPTURED
 -> BACKFILLING
 -> CDC_CATCHING_UP
 -> READY_FOR_RECONCILIATION
 -> VALIDATING
 -> REVIEW_REQUIRED / REPAIRING / VALIDATED
 -> CUTOVER_ELIGIBLE
 -> CUTOVER_COMPLETED
 -> POST_CUTOVER_MONITORING
 -> CLOSED_WITH_EVIDENCE

Any stage -> SUSPENDED or FAILED
~~~

**VALIDATED** chỉ cho run/scope/watermark cụ thể; migration có thể cần tiếp tục **post-cutover/late data monitoring**. Nếu một security invariant fail, không được gọi CUTOVER_ELIGIBLE dù total mismatches thấp. Nếu evidence hết giới hạn, dùng **PARTIAL/UNKNOWN**.

## 13. Kiến trúc migration và reconciliation có điều kiện bảo mật

~~~mermaid
flowchart TD
    SRC[("Source data and versions")] --> SNAP["Consistent snapshot / eligibility filter"]
    SRC --> CDC["Authenticated change log / CDC"]
    POLICY[("Classification / purpose / retention / deletion authority")] --> SNAP
    POLICY --> NORMAL["Trusted transform / policy mapping"]
    SNAP --> NORMAL
    NORMAL --> TARGET[("Target primary store")]
    CDC --> ORDER["Deduplicate + order by commit sequence"]
    ORDER --> FILTER["Check deletion, hold, label, purpose at apply time"]
    FILTER --> TARGET
    TARGET --> COPY[("Search / cache / vendor / replica / backup targets")]
    SNAP --> MAN[("Versioned expected-state manifest")]
    ORDER --> MAN
    POLICY --> MAN
    MAN --> RECON["Reconcile identity / semantic / policy / lifecycle"]
    TARGET --> RECON
    COPY --> LIFECYCLE["Per-copy and recipient disposition"]
    LIFECYCLE --> RECON
    RECON --> TRIAGE["Variance findings with evidence and severity"]
    TRIAGE --> FIX["Scoped correction / delete / reclassify / replay"]
    FIX --> TARGET
    TRIAGE --> GATE{"All hard gates pass at agreed watermark?"}
    GATE -- "No" --> HOLD["Block cutover; contain or remediate"]
    GATE -- "Yes" --> CUT["Controlled cutover and continued monitoring"]
~~~

### Các trust boundary

**Source** không nhất thiết còn quyền quyết định hiện hành về **deletion, consent, legal holds hay recipient**. **Transform stage** phải đọc **trusted policy metadata**, không tin target field labels do client tự khai. **Reconciliation tool** chỉ nên nhận **minimal safe digests/metadata**; raw sensitive fields chỉ được so bằng restricted service khi cần và được phép. **Copy graph** có nhiều đích không hỗ trợ xác minh đầy đủ, nên báo **KNOWN/PARTIAL/UNKNOWN**.

### Tách control plane và data plane

Control plane: migration plan, approved contract versions, run manifest, decisions, owner và evidence. Data plane: snapshot reads, CDC, transforms, writes, egress/copy creation. Một change ở control plane **không tự sửa dữ liệu ở đích**; phải verify policy application và target access thực tế.

## 14. Snapshot + CDC: chống mất cập nhật và xóa trễ

Một design phổ biến kết hợp **consistent snapshot** với **CDC** để không dừng toàn bộ hệ thống trong nhiều giờ. Nhưng chính đoạn giao giữa snapshot và CDC là nơi dễ tạo duplicate, lost update hoặc resurrection.

### Các invariant về ordering

1. **Mỗi logical key** có source event sequence monotonic hoặc equivalent source transaction ordering.
2. Backfill có **snapshot version/LSN boundary**; event CDC cũ hơn current target applied version không ghi đè.
3. DELETE/TOMBSTONE có **version** và current deletion policy, không phải một null update có thể bị bỏ.
4. Replay/duplicate events phải **idempotent**, không tạo thêm copies/notifications.
5. Schema evolution được xử lý theo **version**, unknown sensitive fields không tự expose.
6. **Current access/retention decisions** được tái đánh giá khi apply, không tự giữ source policy quá hạn.
7. Nếu offset out of order/unknown, **pause/quarantine/repair**, không coi last-arrived-event luôn là latest state.

### Ví dụ chuỗi sai

~~~text
T0: snapshot says customer C active, version=10
T1: source C receives deletion, version=11
T2: CDC deletion version=11 reaches target
T3: delayed snapshot writer inserts C version=10

Incorrect outcome: target C active again
Correct outcome: version 10 cannot supersede delete version 11
~~~

### CDC không đồng nghĩa eventual correctness

CDC connector có thể bỏ qua **truncate/drop table, nonlogged fields, schema additions, retention job deletes, vendor-side changes** hoặc một shard mất log. Cần **source discovery, heartbeat/gap counts, checkpoint, DLQ reconciliation, schema contract tests và independent sampling**. Offset tiến không chứng minh dữ liệu đúng.

### Khi source và target đồng thời ghi

Dual writes dễ tạo **split-brain**: source customer mới, target customer cũ, hoặc cả hai có conflict. Phải xác định **one authoritative writer per field/time phase**, conflict resolution theo **version/causal metadata**, không auto use wall-clock last-write-wins cho PII/consent/deletion. Nếu không xác định được authoritative state, **CONFLICT_REVIEW_REQUIRED**.

## 15. Cutover gates và quyết định go/no-go

Cutover cần một **bộ điều kiện có bằng chứng**, không chỉ lời hứa “99.99% migrated”.

| Gate | Kiểm tra | Hành động khi fail |
| --- | --- | --- |
| **Snapshot+CDC completeness** | All relevant sources/shards at agreed watermarks, gaps known. | Delay cutover/reconcile. |
| **Logical entity coverage** | Expected eligible records mapped; splits/merges approved. | Investigate missing/duplicate. |
| **High-impact identity** | No wrong-tenant or unreviewed ambiguous sensitive merges. | Hard stop and containment. |
| **Critical fields** | Required purpose fields semantically correct. | Repair/retest before use. |
| **Minimization** | No unapproved fields copied; prohibited source data excluded. | Hard stop/delete unintended copies. |
| **Classification** | No unapproved downgrade/unknown sensitive metadata. | Fix labels/PEP and rescan. |
| **Authorization** | Current tenant/object/field/purpose rights enforced. | Hard stop, negative test. |
| **Retention/deletion** | No resurrection; hold/expiry/deletion state reconciled. | Hard stop and lifecycle repair. |
| **Downstream copies** | Owners/recipients/retention for new replica/export/log. | Restrict egress; track pending evidence. |
| **Audit** | Safe migration/reconciliation/repair logs healthy. | Fail-safe strategy/incident. |
| **Operational reliability** | Replays/retries/backpressure/rollback safe. | Canary/rehearsal before switch. |

### Zero-tolerance và tolerance phải khác nhau

Không đặt “dưới 0,1% wrong tenants thì PASS” hay “dưới 5% resurrected deletes thì chấp nhận”. **Certain security/privacy violations là hard blockers** tùy threat model/policy. Với chênh lệch low-risk như formatting display không tác động nghiệp vụ, tổ chức có thể chấp nhận **documented bounded remediation window**, nhưng cần **owner, deadline, compensating controls và evidence**.

### Không tự động chuyển read traffic theo một dashboard duy nhất

Go/no-go cần **sign-off đúng authority** từ data owner, platform, security/privacy và business operator theo risk. Tính điểm tổng không tự vượt hard gate. Nếu watermark/policy snapshot không còn current tại thời điểm cutover, cần re-evaluate.

## 16. Rollback, restore và migration decommission

Rollback có thể làm quay lại **source schema, older labels, old IAM roles hoặc data đã xóa**, nên không được coi là “undo sạch” theo nghĩa an toàn dữ liệu.

### Rollback plan tối thiểu

1. Xác định **cutover owner và trigger**: error rate, data variance, access violations, change-lag.
2. Định nghĩa **write authority** khi rollback: target writes sau cutover phải reconcile về source hoặc được queue/replay có version.
3. Giữ **current independent deletion/retention/hold/consent decision** khi quay lại source.
4. Cấm restore old **authorization policies, active tokens, expired sharing links hoặc stale classification**.
5. Kiểm target **downstream copies** đã phát sinh sau cutover; rollback code không xóa chúng.
6. Audit **rollback actions, affected objects/tenants, delivery/notification side effects**.
7. Reconcile lại ở **new agreed watermark** và verify current PEP controls.

### Source decommission

Sau cutover, source cũ có thể vẫn là **shadow database**. Kế hoạch decommission phải có **owner, access restriction, legal/operational retention, backup expiry, restore procedure, database snapshot deletion evidence**, không chỉ shutdown service. Một source archive có hold hợp lệ cần hạn chế dùng; không tự trở thành data lake cho analytics.

### Restore test không làm sống lại deleted data

Một thử nghiệm restore tốt tải backup vào **isolated environment**, áp **current deletion tombstones and revocation controls trước khi mở truy cập**, xác minh no forbidden egress, và chỉ ghi **safe evidence**. Không cần copy production plaintext vào dev laptop để chứng minh restore.

## 17. Data classification và label reconciliation

Migration làm thay đổi **data location, format, derived representation, default roles và schema names**. Label có thể bị mất hoặc bị áp sai khi CSV/JSON/Parquet/SaaS không hỗ trợ metadata gốc.

| Trường hợp | Lỗi thường gặp | Invariant |
| --- | --- | --- |
| **Column rename** | source confidential_note → target note mặc định Internal. | Preserve/re-evaluate effective classification. |
| **Schema split** | One Restricted field được tách thành nhiều columns. | Every derived field has classification/lineage. |
| **Merge** | Public và Restricted records thành shared object Public. | Apply protective tier and correct per-field access. |
| **File export** | Confidential label mất trong CSV. | Egress policy and recipient classification independent of metadata. |
| **Free-text transform** | PII bị redaction nhưng residual identifiers còn. | Validate actual output, not only transform job success. |
| **AI summary** | Generated inference nhạy hơn đầu vào đã mask. | Classify output independently. |
| **Search/vector index** | Source label không propagate tới index. | Restrict retrieval based on current source/derived policy. |
| **Test backup** | Production data gắn nhãn Synthetic. | Provenance/content review and isolation. |

### “Same label text” chưa đủ

Label name **Confidential** ở source taxonomy v2 có thể khác mapping rule ở target taxonomy v5. Cần **canonical classification ref, taxonomy version, policy mapping review, scope và effective time**. Nếu category SECRET ở source nhưng target chỉ còn Confidential, downstream secret policy có thể mất; so cả **tier và multi-label category**.

### Không hạ nhãn tự động sau masking

Một dataset có trường đã mask/tokenize vẫn có thể bị tái nhận dạng bằng **joins, quasi-identifiers, small cohorts hoặc key access**. Declassification nếu có phải dựa **approved transformation + residual risk/recipient review**, không mặc định mọi pseudonymized data là Public.

### Metrics

Theo dõi **label coverage, label accuracy theo sample conclusive, critical underclassification, unknown labels, propagation across derived copies và current policy control conformance**. Không suy policy pass chỉ từ source and target label equality.

## 18. Purpose-to-field reconciliation và data minimization

Đích migration chỉ nên chứa dữ liệu cần cho **mục đích đã được duyệt**. Nếu source gồm 120 fields mà target analytics chỉ cần 8, đúng mục tiêu là **8 expected fields**, không phải 120 fields parity.

### Purpose-to-field map ví dụ

~~~text
purpose = MONTHLY_DELIVERY_OPERATIONS_SUMMARY
target = restricted_reporting_dataset
allowed_fields:
  - scoped_tenant_ref
  - month_bucket
  - delivery_count
  - failed_delivery_count
  - average_delivery_latency
  - region_band
prohibited_source_fields:
  - full_name
  - raw_phone
  - raw_address
  - date_of_birth
  - internal_support_note
  - active_auth_token
~~~

### Kiểm ở cả schema và nội dung

Schema target không có cột phone chưa đủ nếu phone xuất hiện trong **free-text note, JSON blob, unstructured PDF, vendor diagnostic log hoặc AI output**. Kết hợp **schema allowlist, data discovery/content detection, targeted sampling, DLP/egress tests và source-side DTO projections**.

### Không dùng SELECT * và loại field ở client

Nếu migration job đọc full entity và ghi raw row vào general logs hoặc staging rồi mới drop fields ở target, đã tạo extra copies. Nên **project tại source boundary**, dùng **minimally scoped extraction credentials, secure transforms, encryption và logging allowlist**. Bản sao trung gian cần **owner/TTL/cleanup**.

### Field-drop là expected transformation, không phải data loss

Báo cáo reconciliation phải liệt kê **dropped_by_policy fields** riêng với **unexpected_missing_required fields**. Nếu target có forbidden DOB thì có lỗi over-collection, không thể đánh “all required fields present” rồi PASS.

## 19. Retention, deletion, DSAR và legal hold reconciliation

**Dữ liệu bị xóa** và **dữ liệu phải được giữ theo hold hợp lệ** là hai loại trạng thái phải xuất hiện trong expected-state manifest. Không dùng một cột deleted boolean duy nhất làm mô hình cho mọi nơi: có thể có **soft delete, logical tombstone, access restriction, purge pending, backup expiry, holds, subject request**.

### Xác định quyết định có hiệu lực

~~~text
effective_lifecycle_decision(record, time) =
    verified_identity_and_tenant
  + current_applicable_retention_rule
  + legitimate_processing_purpose
  + current_deletion_or_erasure_decision
  + valid_scoped_hold_if_any
  + target_copy_location_and_capabilities
~~~

Đây là biểu thức ý tưởng, không phải SQL. Quyết định phải phân biệt **cấm xử lý, hạn chế truy cập, xóa logic, xóa vật lý, trì hoãn do hold, backup hết hạn theo chu kỳ**. Không giả legal hold luôn có ưu tiên tuyệt đối hoặc mọi DSAR đều yêu cầu xóa ngay; phải theo nghĩa vụ pháp lý/hợp đồng và thông tin authority cụ thể.

### Tombstone ordering

Nếu DELETE ở version=15 sau UPDATE ở version=14, target không được chấp nhận lại UPDATE=14. Khi cần phục hồi bản ghi hợp lệ theo quyết định mới, phải tạo **new authorized lifecycle event/version** có review, không tái sử dụng stale INSERT.

### Lifecycle comparison table

| Source/policy fact | Target active state | Expected result |
| --- | --- | --- |
| Active eligible and not expired | Present with permitted fields. | MATCHED_EXPECTED. |
| Deletion committed at W | Still queryable active after W. | DELETE_NOT_PROPAGATED, block cutover. |
| Expired without hold | Restored via late batch. | RESURRECTED, contain and purge/restrict. |
| Scoped valid hold on evidence | Evidence absent from preserved restricted store. | Hold reconciliation mismatch. |
| Hold released, retention expired | Target still preserved without new basis. | Over-retention requiring lifecycle review. |
| Delete request accepted by vendor | Vendor backup status unknown. | PARTIAL/UNKNOWN; do not assert full erasure. |

### Subject identity mapping

Deletion reconciliation cần **đúng người/record/tenant**. Một email có thể đổi hoặc thuộc nhiều contacts, nên không dùng email-only matching để xác nhận DSAR đã được áp cho mọi logical subject. Sử dụng **trusted subject/entity linkage** và hạn chế expose identities trong dashboard.

### Chống phục hồi dữ liệu sau migration

Backup/restore và reindex jobs cần nhận **current deletion/hold ledger hoặc revocation watermark** trước khi phục vụ data. Một reconciliation run đã PASS vào ngày 1 không chứng minh snapshot restore ngày 10 vẫn phù hợp; cần kiểm **restore-specific anti-resurrection tests**.

## 20. Source→target permission/recipient reconciliation

Một migration có thể chuyển data sang platform có **mặc định ACL rộng hơn** hoặc làm mất tenant predicate trong query. Đây là policy mismatch ngay cả khi record content hoàn hảo.

| Chuyển đổi | Rủi ro | Test |
| --- | --- | --- |
| DB row-level security → object store prefixes | Tenant A liệt kê object B. | Negative list/read tests with trusted identities. |
| Internal API → SaaS workspace | Guest permissions hoặc public share mặc định. | Effective sharing ACL/recipient review. |
| Filesystem → cloud storage | Object ACL inherit public bucket. | Deny external/unmanaged access and inspect bucket policy. |
| Database → analytics view | New derived table includes unrestricted personal fields. | Field/row allowlist + masking tests. |
| Source crypto/key policy → new KMS | Decrypt permission rộng cho new ETL role. | KMS principals, audit and cryptographic separation checks. |
| Source label → search index | Search autocomplete leak Restricted text. | Query tenant/purpose restrictions and sensitive phrase canary. |
| Data → AI vendor | Prompt/output retention/training settings khác. | Recipient/data-use/region/access and copy contract. |

### Đánh giá effective quyền, không chỉ configured role names

Role tên **ReadOnly** có thể có quyền export toàn bộ dữ liệu. Role mapping phải kiểm **actual available actions** (read, list, search, download, share, update, decrypt, train, restore) và các **indirect paths** như service tokens, integrations và inherited groups.

### Không cho migration tool bypass business authorization mãi mãi

Migration workload có thể cần quyền đọc đặc biệt trong approved window. Cấp **short-lived least-privilege workload identity, exact source tables/tenant filters, no general logs, fixed destinations, egress monitoring**, thu hồi khi kết thúc. Không giữ ETL superuser token trong CI secrets hoặc old machine images.

### No unauthorized duplication

Nếu target chuyển data tới unapproved region/vendor account, đó không chỉ là mismatch metadata: có thể đã tạo **external copy** cần containment, deletion/vendor review và incident assessment theo bằng chứng. Retention có thể hợp lệ trong source nhưng không hợp lệ ở new processor.

## 21. Bảo vệ dữ liệu của chính công cụ reconciliation

Đối soát thường đòi quan sát hai bên để so sánh, nên nó dễ trở thành **shadow raw-data repository**. Thiết kế **compare near source/target** hoặc trusted service với **safe metadata and digests** thay vì export full source and target records ra spreadsheet.

### Dữ liệu được phép lưu trong general reconciliation ledger

~~~text
run_ref
source_system_ref
target_system_ref
verified_tenant_scope_ref
opaque_source_record_ref
opaque_target_record_ref
source_commit_version
target_applied_version
comparison_contract_version
data_classification_ref
diff_category
affected_field_category_ref
expected_or_observed_state
evidence_ref
owner_ref
repair_due_at
raw_customer_value = NOT_STORED
~~~

### Không ghi

Tránh **full address, national ID, raw email/phone, active credentials, customer notes, source/target JSON bodies, decrypted documents, user-provided SQL, AI prompts hoặc attachments** trong general logs/alert tickets. Nếu rất cần xem raw value để giải thích mismatch, mở **case-scoped restricted evidence**, có reviewer authority, TTL, audit-of-audit và access justification.

### So khớp an toàn

Với dữ liệu nhạy cảm, có thể sử dụng **targeted comparison service** đặt trong approved trust boundary, cho kết quả **MATCH/MISMATCH/UNKNOWN + field category/approved evidence ref**. Nếu cần HMAC tokens, key scope và rotation phải được quản lý; cùng token xuất hiện ở nhiều datasets vẫn có thể leak linkability.

### Không dùng dữ liệu thật cho test khi không cần

Kiểm migration transform bằng **synthetic fixtures**, including sensitive-pattern canaries giả, hostile strings, Unicode, nulls và deletion version races. Dữ liệu production cần đối soát tại boundary thực tế bằng **minimum necessary access**, không copy sang notebook cá nhân.

## 22. Source/target scan coverage và evidence gaps

Không thể đánh MATCHED mọi nguồn nếu comparator không đọc được những định dạng hoặc locations quan trọng. **Coverage** là phần của kết quả reconciliation.

| Coverage type | Câu hỏi | Khi không có bằng chứng |
| --- | --- | --- |
| **Inventory coverage** | Mọi source asset/tenant/partition trong scope đã được khám phá? | UNKNOWN_SOURCE_SCOPE. |
| **Extraction coverage** | Mọi eligible rows trong snapshot đã extract? | PARTIAL_BACKFILL. |
| **CDC coverage** | All shards/events/deletes through W applied? | CDC_GAP/BEHIND. |
| **Field coverage** | Nested/hidden/derived content được inspect? | UNSUPPORTED_CONTENT. |
| **Permission coverage** | All effective IAM/DLP/recipient paths test? | CONTROL_NOT_TESTED. |
| **Copy coverage** | Search/replica/cache/vendor/backups được kiểm kê? | COPY_STATE_UNKNOWN. |
| **Deletion coverage** | Tombstones/current ledger đã đối soát mọi target? | DELETION_UNVERIFIED. |
| **Audit coverage** | All compared/repair uses có safe evidence? | OBSERVABILITY_GAP. |

### Không đánh zero mismatch trên zero inspected

Nếu job scan 0 rows vì credentials lỗi hoặc source table không tồn tại, **mismatch_count=0** không phải PASS. Tính **compared_records, expected_records, eligible_sources, missing_shards, failed_partitions và watermark coverage**; thiếu denominator thì báo **NO_DATA**.

### Partial state là đầu ra có ích

Trong hệ lớn, một SaaS không có API để chứng minh backup erase; ledger có thể kết luận **primary object observed deleted, secondary copy DECLARED retained until expiry, offline copy UNKNOWN**. Đó là kết quả có giới hạn, không nên tạo trường FULLY_RECONCILED=true.

## 23. Differential reconciliation: phát hiện mismatch có kiểm soát

Thay vì mỗi lần đọc lại toàn bộ dữ liệu, có thể đối soát **changed keys since last validated watermark** rồi chạy **periodic full or stratified independent validation** để bắt skipped CDC events.

### Chiến lược theo lớp

1. **Partition aggregate:** source/target expected record counts theo tenant, entity, policy version, day.
2. **Key membership:** missing/extra/duplicate/cross-tenant mapping.
3. **Field-level semantics:** compare expected approved fields và derived representations.
4. **Classification/ACL:** labels, sensitivity categories, policy enforcement and tenant rights.
5. **Lifecycle:** delete/retention/hold state, future expiry, copy inventory.
6. **Independent sampling:** source and target read with restricted comparator including hard cases.
7. **Reconciliation ledger:** findings with owner, impact, proof, repair and closure state.

### Full scan và incremental scan đều có rủi ro

Full scan có thể **tạo nhiều data reads/logs, tốn performance, vi phạm data minimization nếu export raw values**. Incremental scan có thể bỏ **missed CDC, unlogged change, schema update, old backup restore**. Thiết kế kết hợp và kiểm **source health/replication checkpoints**.

### Defining done

Một run có thể **RECONCILED_WITHIN_SCOPE_AND_WATERMARK** khi expected records/actions/policy tests PASS và coverage đầy đủ theo contract. Không đồng nghĩa **không tồn tại unknown copies outside declared scope**. Dashboard phải hiện **scope and known unknowns**.

## 24. Error classification, triage và repair

Một mismatch phải có **risk, owner, evidence và repair plan**. Không sửa ngẫu nhiên cho tới khi counts bằng nhau.

~~~mermaid
flowchart TD
    FIND["Discovered source-target variance"] --> VALID["Verify snapshot, watermark, normalization, identity"]
    VALID --> EXPECT{"Approved intentional transform or exclusion?"}
    EXPECT -- "Yes" --> DONE["Record expected result with proof"]
    EXPECT -- "No" --> SEC{"Tenant, restricted data, delete/hold or purpose breach?"}
    SEC -- "Yes" --> CONTAIN["Contain/deny cutover, incident/privacy review"]
    SEC -- "No" --> TRIAGE["Classify missing / extra / duplicate / content / lag"]
    CONTAIN --> ROOT["Find root cause and affected copies"]
    TRIAGE --> ROOT
    ROOT --> PLAN["Versioned targeted repair with approval"]
    PLAN --> EXEC["Idempotent repair respecting latest policy"]
    EXEC --> VERIFY["Independent re-reconciliation and negative tests"]
    VERIFY --> PASS{"All applicable gates pass?"}
    PASS -- "No" --> ROOT
    PASS -- "Yes" --> CLOSED["Close finding with evidence and unresolved gaps"]
~~~

### Triage criteria

| Criterion | Priority |
| --- | --- |
| Wrong-tenant mapping, unexpected public exposure, active secret. | Critical, contain promptly. |
| Deleted record resurrected, unlawful retention, wrong hold. | High/critical according to impact, stop unsafe use. |
| Lost required financial data or payment status. | High integrity/business impact. |
| Missing allowed analytics aggregate due to CDC lag. | Investigate watermark, lower impact if bounded and safe. |
| Expected field dropped by minimization. | No error, document contract. |
| Unsupported format with unknown sensitive content. | Not auto-pass; route to review/quarantine. |

### Repairs phải có authority

Một operator thấy customer B thiếu email không được **copy email từ customer A có cùng tên**. Repair cần **trusted source key, tenant, business-purpose scope, current deletion state, approved field contract và audit**. Nếu target có over-collected PII, repair có thể là **delete/restrict**, không phải write more data.

### Reconciliation sau repair

Đánh **REPAIRED_VERIFIED** khi có **new source/target snapshot, versioned fix, independent comparator, no unintended copies, PEP tests và lifecycle outcome**. Không tự đóng finding sau khi SQL UPDATE trả affected_rows=1; nó chỉ là action receipt.

## 25. Metric dictionary: coverage, parity, mismatch và risk

Mỗi metric cần có **đơn vị đếm, tử số/mẫu số, source of truth, data snapshot, watermark, policy version, time window, confidence/evidence state**. Một tỷ lệ thành công đẹp trên tập đã inspect không có nghĩa 100% inventory được bảo vệ.

| Metric | Công thức hoặc đơn vị | Điều cần công bố |
| --- | --- | --- |
| **Discovery coverage** | Discovered in-scope assets / independently expected assets. | Asset inventory authority, unknown sources. |
| **Extraction coverage** | Successfully extracted eligible keys / expected eligible keys at S. | Snapshot W, failed partitions. |
| **CDC catch-up** | Applied source partitions to W / required source partitions. | Per-shard watermarks, gaps, DLQ. |
| **Logical identity parity** | Matched expected logical entities / eligible entities. | Exact key namespace and 1:n mapping rules. |
| **Unexpected missing rate** | Missing target logical entities / expected target entities. | Exclude approved intentional omissions. |
| **Unexpected extra rate** | Target entities not in eligible expected state / target in-scope entities. | Deletion/hold/tenant exceptions. |
| **Duplicate rate** | Duplicate logical keys / eligible expected keys. | Definition of duplicate and retry. |
| **Field semantic parity** | Verified required field comparisons / comparable required fields. | Transform contract, unknown/unscannable. |
| **Critical classification mismatch** | Count of unapproved sensitive label downgrades. | Hard blockers even if rare. |
| **Purpose-field contract violation** | Messages/target schemas containing prohibited fields. | Control scope and inspection coverage. |
| **Tenant isolation violation** | Verified wrong-tenant records/access attempts. | Observed vs potential exposure. |
| **Delete propagation completeness** | Tombstones applied at target / required tombstones through W. | Records may have legal holds/backup states. |
| **Resurrection count** | Previously deleted entity active after stale replay. | Hard stop if confirmed under policy. |
| **Retention conformance** | Targets with correct current schedule/hold / inspected targets. | Evaluation method and authority. |
| **Copy inventory coverage** | Known required copy destinations / independently discovered destinations. | Vendor/backup unknown locations. |
| **Repair verification rate** | Independently verified fixes / fixes due for review. | No success from UPDATE count alone. |
| **Cutover blockers** | Count of unresolved hard security/privacy/integrity failures. | Severity, owner, next action. |

### Không trộn metric semantics

**100% extraction coverage** không chứng minh **100% semantic parity**, **zero mismatches** trên một sample không chứng minh mọi record đúng, và **100% matched source IDs** không bảo đảm **non-eligible records không tồn tại tại target**. Cần đối chiếu theo các đường vừa **positive expectation** vừa **negative exclusion**.

### Ví dụ synthetic

~~~text
source_eligible_logical_entities = 10000
source_intentionally_excluded = 2000
target_matched_expected = 9950
target_missing_expected = 50
target_extra_unapproved = 8
target_duplicate_logical_keys = 3

identity_match_rate = 9950 / 10000 = 99.5%
missing_rate = 50 / 10000 = 0.5%
cutover_decision = BLOCKED
reason = 8 unexpected target records include deleted identities
~~~

Đây là **synthetic example**. Một “99,5%” có thể tốt về tiến độ nhưng vẫn bị chặn do **deleted data resurrection, wrong-tenant mapping hoặc active secret exposure**. Không dùng tỷ lệ tổng để bỏ các hard conditions.

## 26. YAML: reconciliation contract cho migration bảo vệ dữ liệu

Mẫu sau mô tả **expected state và safety gates**. Đây là **policy-as-data minh họa**, không phải file cấu hình đã kết nối với PostgreSQL, SaaS, CDC, IAM, KMS hay Spring Boot. Muốn có tác dụng phải triển khai và kiểm thử adapters/PEP.

~~~yaml
contract_ref: customer_migration_reconciliation_demo
contract_version: 6
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
topic: Record reconciliation
owners:
  business_data_owner_ref: customer_data_owner
  platform_owner_ref: migration_platform_owner
  security_owner_ref: data_security_owner
  privacy_owner_ref: data_protection_governance
  lifecycle_owner_ref: data_retention_owner
scope:
  source_system_ref: verified_customer_source
  target_system_ref: approved_customer_target
  tenant_scope_ref: approved_migration_tenant_cohort
  environment: controlled_production
  logical_entity: customer
  eligibility_ref: current_migration_eligibility_rule_v6
  purpose_ref: approved_customer_service_continuity
  exclude_unapproved_tenants: true
  reject_unknown_source_identity: true
identity:
  source_key_components:
    - verified_source_system
    - verified_tenant_ref
    - immutable_customer_ref
  target_key_ref: versioned_source_to_target_mapping
  ambiguous_fuzzy_matches: require_independent_review
  prohibit_cross_tenant_merge: true
  require_identity_map_uniqueness: true
consistency:
  source_snapshot_ref: approved_repeatable_snapshot
  source_schema_version: customer_schema_v4
  target_schema_version: customer_schema_v6
  require_cdc_commit_sequence: true
  capture_delete_and_tombstone_events: true
  target_watermark_must_cover_all_required_partitions: true
  do_not_compare_inconsistent_windows: true
  reject_out_of_order_stale_updates: true
  validate_current_deletion_authority_at_apply_time: true
transformation:
  field_contract_ref: customer_target_minimized_projection_v3
  required_semantic_fields:
    - tenant_ref
    - customer_ref
    - approved_contact_route
    - service_status
  expected_omissions:
    - raw_date_of_birth
    - unused_legacy_profile_notes
  prohibit_unexpected_new_fields: true
  no_source_full_entity_logging: true
  compare_tokenized_values_in_restricted_boundary: true
  normalization_contract_ref: typed_normalization_v3
classification:
  taxonomy_ref: approved_sensitivity_taxonomy_v6
  prohibit_unreviewed_restricted_downgrade: true
  require_field_category_propagation: true
  review_derived_ai_and_search_outputs: true
  unknown_content_state: BLOCK_OR_REVIEW
permissions:
  require_tenant_object_field_authorization: true
  deny_unapproved_recipients_and_public_links: true
  test_current_effective_roles_and_egress: true
  restrict_migration_workload_identity: true
lifecycle:
  retention_policy_ref: current_retention_schedule
  deletion_authority_ref: current_subject_and_record_deletion_ledger
  hold_authority_ref: scoped_authorized_hold_registry
  never_resurrect_from_stale_snapshot_or_backup: true
  distinguish_access_restriction_from_physical_erasure: true
  reconcile_copy_targets:
    - primary_target
    - replica
    - cache
    - search_index
    - cdc_queue
    - temporary_stage
    - logs_and_ci_artifacts
    - backup
    - approved_vendor_processor
reconciliation:
  unit_of_count: logical_entity_in_verified_tenant
  metric_definition_version: 6
  compare:
    - inventory_and_extraction_coverage
    - identity_and_cardinality
    - source_to_target_field_semantics
    - data_category_and_sensitivity_label
    - purpose_and_recipient_controls
    - retention_hold_and_deletion
    - downstream_copy_lifecycle
  expected_exclusions_are_not_missing_records: true
  support_states:
    - MATCHED_EXPECTED
    - MISSING_TARGET
    - UNEXPECTED_TARGET
    - DUPLICATE_TARGET
    - AMBIGUOUS_MATCH
    - CONTENT_MISMATCH
    - POLICY_MISMATCH
    - RETENTION_MISMATCH
    - DELETE_NOT_PROPAGATED
    - RESURRECTED
    - CDC_PENDING
    - EXPECTED_EXCLUSION
    - UNSUPPORTED
    - UNKNOWN
cutover:
  all_high_impact_tenant_and_deletion_gates_must_pass: true
  do_not_allow_unknown_sensitive_data_egress: true
  require_security_privacy_platform_data_owner_signoff: true
  require_rerun_at_agreed_final_watermark: true
  support_isolated_rollback_and_restore_guard: true
remediation:
  require_named_owner_and_due_date: true
  forbid_repairs_using_stale_deleted_snapshots: true
  independent_revalidation_after_fix: true
  preserve_immutable_versions_and_safe_evidence: true
privacy:
  general_ledger_excludes_raw_pii_and_secrets: true
  use_protected_comparison_service_for_sensitive_fields: true
  protect_pseudonymous_mapping_ids: true
  restrict_case_evidence_by_purpose_and_ttl: true
  audit_access_to_reconciliation_evidence: true
  enforce_small_cohort_dashboard_suppression: true
change_triggers:
  - new_field_or_nested_document_format
  - policy_or_classification_mapping_change
  - new_tenant_or_storage_region
  - vendor_or_subprocessor_change
  - cdc_schema_or_connector_change
  - deletion_hold_or_consent_version_change
  - restored_backup_or_replayed_queue
  - failed_cutover_or_independent_reconciliation
~~~

### Trạng thái policy DECLARED khác ENFORCED

Nếu YAML ghi **prohibit_cross_tenant_merge=true** nhưng migration SQL chỉ join theo customer_id, control chưa được thực thi. Mỗi gate cần **implementation ref, tests, evidence và current health**. Nếu target vendor không hỗ trợ per-object delete, không nên báo **all copies verified deleted**; thiết kế exception/retention route theo authority và công bố giới hạn.

## 27. JSON: migration run manifest và finding

### Manifest có policy, identity và watermark

~~~json
{
  "schema": "RecordReconciliationRun:v4",
  "run_ref": "recon-run-demo-2026w48",
  "source_ref": "customer-source-demo",
  "target_ref": "customer-target-demo",
  "logical_entity": "CUSTOMER",
  "tenant_scope_ref": "approved-tenant-cohort-demo",
  "source_snapshot_ref": "snapshot-demo-v4",
  "target_snapshot_ref": "target-snapshot-demo-v5",
  "source_schema_version": "v4",
  "target_schema_version": "v6",
  "contract_ref": "customer_migration_reconciliation_demo",
  "contract_version": 6,
  "classification_policy_version": "v6",
  "purpose_field_policy_version": "v3",
  "retention_policy_version": "v4",
  "source_cdc_watermark": "source-seq-demo-1800",
  "target_applied_watermark": "source-seq-demo-1800",
  "watermark_state": "ALIGNED_FOR_APPROVED_SCOPE",
  "sampling_method": "FULL_IDENTITY_AND_RISK_STRATIFIED_CONTENT",
  "expected_eligible_entities": 10000,
  "matched_expected_entities": 9950,
  "missing_expected_entities": 50,
  "unexpected_target_entities": 8,
  "duplicate_target_keys": 3,
  "critical_tenant_mismatches": 0,
  "confirmed_resurrected_records": 8,
  "unknown_copy_targets": 2,
  "cutover_state": "BLOCKED",
  "metric_definition_version": 6,
  "source_data_content_included": false,
  "owner_ref": "migration-data-owner",
  "evidence_refs": ["protected-snapshot-demo", "protected-diff-demo"],
  "limitations": [
    "two_vendor_backup_destinations_pending_confirmation",
    "content_fields_evaluated_on_risk_stratified_sample"
  ]
}
~~~

Đây là **synthetic data**, không phải trạng thái hệ thống thật. Với 8 resurrected records, cutover bị chặn dù identity match cao. Trường **critical_tenant_mismatches=0** chỉ đúng trên phạm vi đã đối soát và những phương pháp đã chạy; unknown sources/backup không được coi an toàn theo số 0.

### Safe variance finding

~~~json
{
  "schema": "RecordReconciliationFinding:v3",
  "finding_ref": "recon-finding-demo-008",
  "run_ref": "recon-run-demo-2026w48",
  "source_record_ref": "opaque-source-customer-demo-008",
  "target_record_ref": "opaque-target-customer-demo-008",
  "tenant_scope_ref": "tenant-demo-A",
  "finding_type": "RESURRECTED",
  "observed_target_state": "ACTIVE",
  "expected_lifecycle_state": "DELETED_OR_RESTRICTED",
  "source_commit_version": 14,
  "deletion_authority_version": 15,
  "classification_ref": "Confidential",
  "severity": "HIGH",
  "security_impact_state": "POTENTIAL_UNAUTHORIZED_RETENTION",
  "business_impact_state": "NOT_YET_ASSESSED",
  "copy_disposition_state": "PARTIAL",
  "evidence_ref": "protected-deletion-comparison-demo-008",
  "safe_diff_category": "LIFECYCLE_VERSION_CONFLICT",
  "raw_customer_value_included": false,
  "root_cause_ref": "stale-backfill-after-tombstone",
  "repair_owner_ref": "migration-platform-owner",
  "repair_state": "CONTAINMENT_PENDING",
  "recheck_required": true
}
~~~

### Closeout và evidence semantics

Một finding có thể sửa primary target nhưng vẫn cần kiểm **replica/cache/search/backup/vendor**. Kết quả nên tách **OBSERVED_ACTIVE, OBSERVED_DELETED, ACCESS_BLOCKED, DELETE_REQUEST_ACCEPTED, BACKUP_EXPIRY_PENDING, EXTERNAL_COPY_UNKNOWN, VALID_HOLD_DEFERRED**. Một result **RESTORED_TESTED_SAFE** không có nghĩa physical erasure trên mọi môi trường.

### JSON không tự chứng minh sự thật

Các chuỗi REF do client gửi phải được xác minh với **trusted system inventory/tenant authority**. Không dùng client-declared deletion_authority_version để xóa/hồi sinh một record. Evidence refs phải dẫn đến **protected audit/receipt**, không thể chỉ là random string do người thực thi tự nhập.

## 28. PostgreSQL: mô hình dữ liệu đối soát an toàn

Ví dụ SQL dưới dùng **PostgreSQL** và chỉ lưu **safe metadata**, không lưu PII/secret thật. Các bảng mô phỏng **run, source→target identity map, expected-state snapshot, observed target state, lifecycle authority, findings và copy destinations**. Đây không phải production migration có thể chạy độc lập: cần population extraction/normalization adapters, database permissions, immutable audit, retention, partitioning, indexing và validation đã triển khai.

~~~sql
CREATE SCHEMA IF NOT EXISTS migration_recon;

CREATE TABLE migration_recon.runs (
    run_ref VARCHAR(140) PRIMARY KEY,
    source_system_ref VARCHAR(120) NOT NULL,
    target_system_ref VARCHAR(120) NOT NULL,
    logical_entity_ref VARCHAR(80) NOT NULL,
    tenant_cohort_ref VARCHAR(120) NOT NULL,
    source_snapshot_ref VARCHAR(160) NOT NULL,
    target_snapshot_ref VARCHAR(160) NOT NULL,
    contract_version INTEGER NOT NULL,
    classification_policy_version VARCHAR(80) NOT NULL,
    retention_policy_version VARCHAR(80) NOT NULL,
    source_watermark_ref VARCHAR(160) NOT NULL,
    target_applied_watermark_ref VARCHAR(160) NOT NULL,
    comparison_status VARCHAR(40) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (comparison_status IN (
      'PLANNED', 'EXTRACTING', 'WAITING_FOR_CDC',
      'READY', 'VALIDATING', 'REVIEW_REQUIRED',
      'VALIDATED', 'CUTOVER_BLOCKED', 'CLOSED'
    ))
);

CREATE TABLE migration_recon.identity_map (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120) NOT NULL,
    source_system_ref VARCHAR(120) NOT NULL,
    source_record_ref VARCHAR(160) NOT NULL,
    target_record_ref VARCHAR(160) NOT NULL,
    mapping_rule_version VARCHAR(80) NOT NULL,
    mapping_state VARCHAR(40) NOT NULL,
    mapping_evidence_ref VARCHAR(160),
    PRIMARY KEY (
      run_ref, verified_tenant_ref,
      source_system_ref, source_record_ref
    ),
    CHECK (mapping_state IN (
      'CONFIRMED', 'AMBIGUOUS', 'REJECTED', 'REVIEW_PENDING'
    ))
);

-- Add a uniqueness invariant for 1:1 migrations only.
-- A genuine n:1 merge requires separate approved lineage semantics.
CREATE UNIQUE INDEX identity_map_one_to_one_target
  ON migration_recon.identity_map(
    run_ref, verified_tenant_ref, target_record_ref
  )
  WHERE mapping_state = 'CONFIRMED';

CREATE TABLE migration_recon.expected_entities (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120) NOT NULL,
    source_record_ref VARCHAR(160) NOT NULL,
    expected_target_record_ref VARCHAR(160),
    expected_state VARCHAR(40) NOT NULL,
    expected_tier VARCHAR(40),
    expected_purpose_ref VARCHAR(120),
    expected_retention_rule_ref VARCHAR(120),
    expected_deletion_version BIGINT,
    expected_transform_fingerprint VARCHAR(160),
    evidence_ref VARCHAR(160),
    PRIMARY KEY (run_ref, verified_tenant_ref, source_record_ref),
    CHECK (expected_state IN (
      'ACTIVE_ELIGIBLE', 'INTENTIONAL_EXCLUSION',
      'DELETED', 'HELD_RESTRICTED',
      'AMBIGUOUS', 'UNKNOWN'
    ))
);

CREATE TABLE migration_recon.observed_targets (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120) NOT NULL,
    target_record_ref VARCHAR(160) NOT NULL,
    observed_state VARCHAR(40) NOT NULL,
    observed_tier VARCHAR(40),
    observed_purpose_ref VARCHAR(120),
    observed_retention_rule_ref VARCHAR(120),
    applied_source_version BIGINT,
    observed_transform_fingerprint VARCHAR(160),
    evidence_ref VARCHAR(160),
    PRIMARY KEY (run_ref, verified_tenant_ref, target_record_ref),
    CHECK (observed_state IN (
      'ACTIVE', 'ACCESS_RESTRICTED', 'DELETED',
      'QUARANTINED', 'UNKNOWN'
    ))
);

CREATE TABLE migration_recon.deletion_authority (
    verified_tenant_ref VARCHAR(120) NOT NULL,
    source_record_ref VARCHAR(160) NOT NULL,
    deletion_version BIGINT NOT NULL,
    effective_decision VARCHAR(40) NOT NULL,
    legal_hold_ref VARCHAR(160),
    authority_evidence_ref VARCHAR(160) NOT NULL,
    PRIMARY KEY (verified_tenant_ref, source_record_ref),
    CHECK (effective_decision IN (
      'ACTIVE_ELIGIBLE', 'DELETE_REQUIRED',
      'RESTRICTED_HOLD', 'REVIEW_REQUIRED'
    ))
);

CREATE TABLE migration_recon.findings (
    finding_ref VARCHAR(160) PRIMARY KEY,
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    verified_tenant_ref VARCHAR(120),
    source_record_ref VARCHAR(160),
    target_record_ref VARCHAR(160),
    finding_type VARCHAR(60) NOT NULL,
    severity VARCHAR(40) NOT NULL,
    finding_state VARCHAR(40) NOT NULL,
    evidence_ref VARCHAR(160),
    root_cause_ref VARCHAR(160),
    remediation_owner_ref VARCHAR(120) NOT NULL,
    review_due_at TIMESTAMPTZ,
    CHECK (finding_state IN (
      'OPEN', 'CONTAINED', 'REPAIRING',
      'PENDING_REVALIDATION', 'VERIFIED_CLOSED',
      'UNKNOWN'
    ))
);

CREATE TABLE migration_recon.copy_dispositions (
    run_ref VARCHAR(140) NOT NULL
      REFERENCES migration_recon.runs(run_ref),
    copy_target_ref VARCHAR(160) NOT NULL,
    target_kind VARCHAR(60) NOT NULL,
    ownership_ref VARCHAR(120) NOT NULL,
    disposition VARCHAR(60) NOT NULL,
    evidence_method VARCHAR(40) NOT NULL,
    retention_schedule_ref VARCHAR(160),
    review_due_at TIMESTAMPTZ,
    PRIMARY KEY (run_ref, copy_target_ref),
    CHECK (evidence_method IN (
      'OBSERVED', 'TESTED', 'DECLARED', 'PARTIAL', 'UNKNOWN'
    ))
);
~~~

### Schema chỉ phù hợp với 1:1 khi dùng unique target key

Chỉ số **identity_map_one_to_one_target** không áp dụng máy móc cho **n:1 hợp nhất contacts**. Với n:1 được duyệt, phải có **mapping groups/merge evidence, group cardinality và source lineage**, đồng thời xử lý **consent/retention/tenant conflict**. Không bỏ index để mọi mapping tùy tiện; dùng đúng schema cho từng class transformation.

### SQL constraints chưa đủ chứng minh logic

**expected_entities** được tạo từ một expected-state builder có quyền dùng snapshot + current lifecycle policy; nếu builder sai, query có thể “pass” trên hai bảng cùng sai. **Observed target state** phải đến từ trusted extractor/PEP evidence, không do client tự khai. RLS/source identity, update ordering, row hash semantics, retention/hold, source-of-truth validation nằm ngoài định nghĩa bảng.

### Không bỏ quên unknown

Nếu một target record không có identity map, phải ghi **UNEXPECTED_TARGET/UNKNOWN_IDENTITY**, không tự bỏ khỏi query bằng inner join. Nếu một expected record không có mapping approved, đó là **AMBIGUOUS/UNMAPPED**, chưa được tính MATCHED.

## 29. PostgreSQL: đếm expected population, thiếu/thừa và duplicate

### 29.1. Expected/observed counts theo tenant và trạng thái

~~~sql
SELECT
    e.run_ref, e.verified_tenant_ref,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'ACTIVE_ELIGIBLE'
    ) AS expected_active,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'INTENTIONAL_EXCLUSION'
    ) AS intentionally_excluded,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'DELETED'
    ) AS expected_deleted,
    COUNT(*) FILTER (
      WHERE e.expected_state = 'UNKNOWN'
    ) AS unknown_eligibility
FROM migration_recon.expected_entities AS e
WHERE e.run_ref = :approved_run_ref
GROUP BY e.run_ref, e.verified_tenant_ref
ORDER BY e.verified_tenant_ref;
~~~

Một bảng target counts riêng:

~~~sql
SELECT
    o.run_ref, o.verified_tenant_ref,
    COUNT(*) FILTER (
      WHERE o.observed_state = 'ACTIVE'
    ) AS active_target,
    COUNT(*) FILTER (
      WHERE o.observed_state = 'ACCESS_RESTRICTED'
    ) AS restricted_target,
    COUNT(*) FILTER (
      WHERE o.observed_state = 'UNKNOWN'
    ) AS unknown_target
FROM migration_recon.observed_targets AS o
WHERE o.run_ref = :approved_run_ref
GROUP BY o.run_ref, o.verified_tenant_ref
ORDER BY o.verified_tenant_ref;
~~~

**Hai count cùng bằng 1.000 không chứng minh 1.000 entity giống nhau**. Sau counts phải chạy key-level matching/field/lifecycle/permission checks. Với target records partitioned by tenant, kiểm **tenant namespace from verified source**, không tin tenant_ref do một payload client nộp.

### 29.2. Tìm duplicate keys trong raw staging (minh họa)

Nếu job extractor đã dedup trước khi ghi expected table PRIMARY KEY, duplicate có thể bị che. Cần quan sát duplicate từ **source feed/raw safe key staging** (mẫu tên bảng giả định):

~~~sql
SELECT
    verified_tenant_ref,
    source_system_ref,
    source_record_ref,
    COUNT(*) AS duplicate_feed_rows
FROM migration_recon.raw_feed_key_events
WHERE run_ref = :approved_run_ref
GROUP BY verified_tenant_ref, source_system_ref, source_record_ref
HAVING COUNT(*) > 1;
~~~

**raw_feed_key_events** là **bảng minh họa bổ sung, không được tạo trong schema mục 28**. Production phải có separate safe ingest ledger và phân biệt **legitimate CDC updates/retries** với duplicate logical entity. Một ID xuất hiện 10 lần qua 10 versions không phải 10 duplicate customers.

### 29.3. Kiểm ID mapping trùng target giữa các source khi hợp đồng 1:1

~~~sql
SELECT
    run_ref,
    verified_tenant_ref,
    target_record_ref,
    COUNT(*) AS linked_source_keys
FROM migration_recon.identity_map
WHERE run_ref = :approved_run_ref
  AND mapping_state = 'CONFIRMED'
GROUP BY run_ref, verified_tenant_ref, target_record_ref
HAVING COUNT(*) > 1;
~~~

Nếu unique index 1:1 mục 28 hoạt động, query sẽ không trả duplicates vì DB đã reject inserts; đó là **preventive constraint**, không chứng minh không có unmatched source events. Mọi reject cần được ghi vào safe DLQ/findings ledger; **không tự tính rejected as matched**.

### 29.4. Unmapped expected eligible records

~~~sql
SELECT
    e.verified_tenant_ref,
    e.source_record_ref,
    e.expected_state
FROM migration_recon.expected_entities AS e
LEFT JOIN migration_recon.identity_map AS m
  ON m.run_ref = e.run_ref
 AND m.verified_tenant_ref = e.verified_tenant_ref
 AND m.source_record_ref = e.source_record_ref
 AND m.mapping_state = 'CONFIRMED'
WHERE e.run_ref = :approved_run_ref
  AND e.expected_state = 'ACTIVE_ELIGIBLE'
  AND m.source_record_ref IS NULL;
~~~

Đây có thể là **missing mapping**, không nhất thiết target data missing. Tránh tự repair bằng cách tạo target record mới nếu target đã có một instance khác chưa liên kết, vì sẽ tạo duplicate. Triage matching trước khi insert.

## 30. SQL: FULL OUTER JOIN đối soát khóa và trạng thái active

Trên bảng **expected_entities** đã được builder xác minh và **observed_targets** trích xuất đúng snapshot, có thể dùng full outer join để tìm **missing, extra và state mismatch**. Chỉ định **tenant + target ID** trong điều kiện join; không join customer ID đơn lẻ.

~~~sql
WITH expected AS (
    SELECT
        e.run_ref,
        e.verified_tenant_ref,
        e.source_record_ref,
        e.expected_target_record_ref AS target_record_ref,
        e.expected_state,
        e.expected_tier
    FROM migration_recon.expected_entities AS e
    WHERE e.run_ref = :approved_run_ref
      AND e.expected_target_record_ref IS NOT NULL
),
observed AS (
    SELECT
        o.run_ref,
        o.verified_tenant_ref,
        o.target_record_ref,
        o.observed_state,
        o.observed_tier
    FROM migration_recon.observed_targets AS o
    WHERE o.run_ref = :approved_run_ref
),
paired AS (
    SELECT
        COALESCE(e.run_ref, o.run_ref) AS run_ref,
        COALESCE(
          e.verified_tenant_ref, o.verified_tenant_ref
        ) AS tenant_ref,
        COALESCE(
          e.target_record_ref, o.target_record_ref
        ) AS target_record_ref,
        e.source_record_ref,
        e.expected_state,
        e.expected_tier,
        o.observed_state,
        o.observed_tier,
        CASE
          WHEN e.target_record_ref IS NULL
            THEN 'UNEXPECTED_TARGET'
          WHEN o.target_record_ref IS NULL
               AND e.expected_state = 'ACTIVE_ELIGIBLE'
            THEN 'MISSING_TARGET'
          WHEN e.expected_state IN (
            'DELETED', 'INTENTIONAL_EXCLUSION'
          ) AND o.observed_state = 'ACTIVE'
            THEN 'RESURRECTED_OR_EXCLUDED_STILL_ACTIVE'
          WHEN e.expected_state = 'ACTIVE_ELIGIBLE'
               AND o.observed_state <> 'ACTIVE'
            THEN 'STATE_MISMATCH'
          WHEN e.expected_state = 'ACTIVE_ELIGIBLE'
               AND (
                   e.expected_tier IS DISTINCT FROM o.observed_tier
               )
            THEN 'CLASSIFICATION_MISMATCH'
          WHEN e.expected_state = 'ACTIVE_ELIGIBLE'
               AND o.observed_state = 'ACTIVE'
            THEN 'MATCHED_EXPECTED_AT_THIS_LAYER'
          ELSE 'REVIEW_EXPECTED_LIFECYCLE'
        END AS comparison_result
    FROM expected AS e
    FULL OUTER JOIN observed AS o
      ON o.run_ref = e.run_ref
     AND o.verified_tenant_ref = e.verified_tenant_ref
     AND o.target_record_ref = e.target_record_ref
)
SELECT *
FROM paired
ORDER BY tenant_ref, target_record_ref;
~~~

### Những thứ query không bắt được tự nó

- **Unmapped expected row:** expected_target_record_ref NULL đã bị loại khỏi CTE, phải dùng query unmapped mục 29.
- **Wrong tenant source→target identity:** một target có thể chứa nội dung của tenant B nhưng metadata ghi A; phải so trusted identity lineage và test source/target authorization.
- **Semantic corruption:** cùng tier không bảo đảm content đúng; so typed expected transforms.
- **Purpose/retention/deletion:** cần query kiểm riêng với authoritative ledger.
- **Copy/backup:** primary observed_targets không bao phủ derived artifacts.

**FULL OUTER JOIN không phải chứng chỉ kiểm toán.** Nếu dữ liệu snapshot/identity map sai hoặc source extraction thiếu, query có thể báo MATCHED trên tập sai. Ghi coverage trước khi cho phép kết luận.

### Kết quả khác nil phải có owner

Không nên bỏ kết quả **REVIEW_EXPECTED_LIFECYCLE** khỏi dashboard; nó cần quyết định rõ đối với **held restricted, deleted but intentionally absent, quarantine, unsupported**. Bản ghi source-only đã được xóa có thể là **expected absence** chứ không phải missing; phải có bằng chứng.

## 31. SQL: chống resurrection, so version và policy fields

### 31.1. Bản ghi bị yêu cầu xóa nhưng vẫn ACTIVE

~~~sql
SELECT
    e.run_ref,
    e.verified_tenant_ref,
    e.source_record_ref,
    e.expected_target_record_ref,
    d.deletion_version,
    d.effective_decision,
    o.applied_source_version,
    o.observed_state
FROM migration_recon.expected_entities AS e
JOIN migration_recon.deletion_authority AS d
  ON d.verified_tenant_ref = e.verified_tenant_ref
 AND d.source_record_ref = e.source_record_ref
JOIN migration_recon.observed_targets AS o
  ON o.run_ref = e.run_ref
 AND o.verified_tenant_ref = e.verified_tenant_ref
 AND o.target_record_ref = e.expected_target_record_ref
WHERE e.run_ref = :approved_run_ref
  AND d.effective_decision = 'DELETE_REQUIRED'
  AND o.observed_state = 'ACTIVE';
~~~

Kết quả là **policy lifecycle mismatch**, bất kể applied_source_version cao hay thấp; version giúp phân tích **stale replay** nhưng không thay quyền xóa hiện hành. Nếu **RESTRICTED_HOLD**, cần kiểm **restricted evidence store và không dùng cho unrelated purposes**, không đối xử như DELETE_REQUIRED.

### 31.2. Target thấp version hơn authoritative deletion

~~~sql
SELECT
    e.verified_tenant_ref,
    e.source_record_ref,
    d.deletion_version,
    o.applied_source_version,
    o.observed_state
FROM migration_recon.expected_entities AS e
JOIN migration_recon.deletion_authority AS d
  ON d.verified_tenant_ref = e.verified_tenant_ref
 AND d.source_record_ref = e.source_record_ref
LEFT JOIN migration_recon.observed_targets AS o
  ON o.run_ref = e.run_ref
 AND o.verified_tenant_ref = e.verified_tenant_ref
 AND o.target_record_ref = e.expected_target_record_ref
WHERE e.run_ref = :approved_run_ref
  AND d.effective_decision = 'DELETE_REQUIRED'
  AND (
      o.applied_source_version IS NULL
      OR o.applied_source_version < d.deletion_version
  );
~~~

**Version comparison chỉ hợp lệ nếu source update sequence và deletion version nằm trong cùng miền ordering hoặc có approved mapping.** Nếu deletion service dùng own monotonically increasing sequence khác CDC LSN, so trực tiếp hai số là sai; phải kiểm **causal relation/acknowledged tombstone ledger** bằng source-specific logic.

### 31.3. Label mismatch là điều kiện cần nhưng không đủ

~~~sql
SELECT
    e.verified_tenant_ref,
    e.source_record_ref,
    e.expected_tier,
    o.observed_tier
FROM migration_recon.expected_entities AS e
JOIN migration_recon.observed_targets AS o
  ON o.run_ref = e.run_ref
 AND o.verified_tenant_ref = e.verified_tenant_ref
 AND o.target_record_ref = e.expected_target_record_ref
WHERE e.run_ref = :approved_run_ref
  AND e.expected_state = 'ACTIVE_ELIGIBLE'
  AND e.expected_tier IS DISTINCT FROM o.observed_tier;
~~~

Muốn biết **underclassification** cần **versioned tier rank mapping**, không so thứ tự lexical của string; category labels và recipient controls phải đánh giá riêng. Target gắn Confidential giống source nhưng public ACL vẫn là **policy violation**.

### 31.4. Schema field allowlist trên approved target

~~~sql
WITH allowed(column_name) AS (
    VALUES
      ('scoped_tenant_ref'),
      ('month_bucket'),
      ('delivery_count'),
      ('failed_delivery_count'),
      ('average_delivery_latency'),
      ('region_band')
)
SELECT c.column_name AS unapproved_schema_column
FROM information_schema.columns AS c
LEFT JOIN allowed AS a
  ON a.column_name = c.column_name
WHERE c.table_schema = 'reporting'
  AND c.table_name = 'monthly_delivery_summary'
  AND a.column_name IS NULL;
~~~

Query này **chỉ kiểm column names của schema ví dụ**, không xác minh business semantics, JSON nested fields, free text, view expansions, permissions, logs hoặc downstream recipients. Các system columns được dùng để kiểm soát vận hành có thể phải được allowlist riêng theo hợp đồng. Data minimization cần test **payload thực và purpose-to-field mapping**.

## 32. Java/Spring Boot: orchestration đối soát không lộ dữ liệu

Một service đánh giá reconciliation có thể lấy **verified run context**, đọc **safe comparable identity/field metadata**, tạo findings và chuyển cho gate/repair owner. **Không** nhận arbitrary source system URL, tenant_ref hay raw SQL từ client rồi cấp quyền query toàn database.

### Kiểu dữ liệu minh họa

~~~java
package com.example.reconciliation;

public enum ReconciliationCategory {
    MATCHED_EXPECTED,
    MISSING_TARGET,
    UNEXPECTED_TARGET,
    DUPLICATE_TARGET,
    AMBIGUOUS_MATCH,
    CONTENT_MISMATCH,
    POLICY_MISMATCH,
    RETENTION_MISMATCH,
    DELETE_NOT_PROPAGATED,
    RESURRECTED,
    CDC_PENDING,
    EXPECTED_EXCLUSION,
    UNSUPPORTED,
    UNKNOWN
}

public record SafeComparableEntity(
    String verifiedTenantRef,
    String sourceRecordRef,
    String targetRecordRef,
    String sourceSnapshotRef,
    String targetSnapshotRef,
    String expectedState,
    String observedState,
    String expectedClassificationRef,
    String observedClassificationRef,
    String comparisonContractRef,
    String safeFieldFingerprintRef,
    String sourceCommitVersionRef,
    String targetAppliedVersionRef
) {}

public record SafeReconciliationFinding(
    String runRef,
    String verifiedTenantRef,
    String sourceRecordRef,
    String targetRecordRef,
    ReconciliationCategory category,
    String evidenceRef,
    boolean hardSecurityGateFailed
) {}
~~~

### Service minh họa

~~~java
package com.example.reconciliation;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class RecordReconciliationService {

    private final TrustedMigrationRunRegistry runs;
    private final ReconciliationSnapshotReader snapshots;
    private final CurrentDataPolicyAuthority policies;
    private final BoundedSafeComparisonEngine comparisons;
    private final ReconciliationFindingsLedger findings;
    private final MigrationCutoverGate cutoverGate;

    public RecordReconciliationService(
        TrustedMigrationRunRegistry runs,
        ReconciliationSnapshotReader snapshots,
        CurrentDataPolicyAuthority policies,
        BoundedSafeComparisonEngine comparisons,
        ReconciliationFindingsLedger findings,
        MigrationCutoverGate cutoverGate
    ) {
        this.runs = runs;
        this.snapshots = snapshots;
        this.policies = policies;
        this.comparisons = comparisons;
        this.findings = findings;
        this.cutoverGate = cutoverGate;
    }

    public void reconcile(
        TrustedMigrationOperator operator,
        String approvedRunRef
    ) {
        VerifiedMigrationRun run =
            runs.requireAuthorizedRun(operator, approvedRunRef);

        runs.requireConsistentSnapshotsAndWatermarks(run);
        policies.requireCurrentAuthoritiesAndContract(run);

        List<SafeComparableEntity> items =
            snapshots.readSafeComparableItems(run);

        for (SafeComparableEntity item : items) {
            policies.requireTenantAndIdentityScope(run, item);
            ReconciliationDecision decision =
                comparisons.compareContractAndCurrentPolicy(
                    run, item
                );

            if (!decision.matchesExpectedState()) {
                findings.upsertIdempotentSafeFinding(
                    run, item, decision
                );
            }
        }

        // Missing sources, uninspected formats and copies must be included
        // in coverage results independently of individual item comparisons.
        cutoverGate.evaluateRecordedCoverageAndAllHardGates(run);
    }
}
~~~

### Code chưa triển khai một hệ đối soát thực

Các class **TrustedMigrationRunRegistry, ReconciliationSnapshotReader, CurrentDataPolicyAuthority, BoundedSafeComparisonEngine, ReconciliationFindingsLedger, MigrationCutoverGate, TrustedMigrationOperator, VerifiedMigrationRun, ReconciliationDecision** là abstractions. Phải triển khai **authenticated service identities, source/target extraction, durable watermarks, bounded paging, idempotency, protected compare, approval/SoD, access policy, monitoring, failure semantics, metrics và performance**.

### Không load tất cả records vào List ở production

Ví dụ dùng List để dễ đọc, nhưng với 100 triệu rows phải dùng **streaming/paged scans per partition, checkpointed progress, bounded memory, backpressure và per-tenant quotas**; tránh full sensitive objects trong memory hoặc debug logs. Không dùng exception generic để in raw mismatch payload khi có lỗi.

### Full coverage không thể suy từ số items đọc được

Nếu snapshots.readSafeComparableItems chỉ trả 10/20 shards, vòng lặp vẫn chạy thành công. Gate cần **independent expected inventory/partition counts, source and target watermarks, unsupported formats, missing data authorities và copy coverage**. Do đó method **evaluateRecordedCoverageAndAllHardGates** không được dựa duy nhất vào số findings.

## 33. Java/Spring Boot: apply CDC event an toàn với deletion guard

Reconciliation sau migration phụ thuộc data plane giữ đúng **source ordering và current lifecycle authority**. Dưới đây là abstraction minh họa cho event apply; cần có transaction/event store và adapters cụ thể.

### CDC event metadata không chứa raw values trong generic logs

~~~java
package com.example.reconciliation;

public record VerifiedCdcEnvelope(
    String verifiedSourceRef,
    String verifiedTenantRef,
    String sourceRecordRef,
    String sourceCommitOrderRef,
    String sourceSchemaVersion,
    String eventType,
    String protectedPayloadRef,
    String sourceEventRef,
    String targetContractVersion
) {}
~~~

### Apply gate

~~~java
package com.example.reconciliation;

import org.springframework.stereotype.Service;

@Service
public class SafeMigrationCdcApplyService {

    private final VerifiedCdcSourceRegistry sources;
    private final CurrentDeletionAndHoldAuthority lifecycle;
    private final SourceOrderedApplyLedger applied;
    private final PurposeBoundFieldProjector projector;
    private final RestrictedTargetWriter target;
    private final SafeMigrationAuditWriter audit;

    public SafeMigrationCdcApplyService(
        VerifiedCdcSourceRegistry sources,
        CurrentDeletionAndHoldAuthority lifecycle,
        SourceOrderedApplyLedger applied,
        PurposeBoundFieldProjector projector,
        RestrictedTargetWriter target,
        SafeMigrationAuditWriter audit
    ) {
        this.sources = sources;
        this.lifecycle = lifecycle;
        this.applied = applied;
        this.projector = projector;
        this.target = target;
        this.audit = audit;
    }

    public void apply(TrustedConnectorContext context,
                      VerifiedCdcEnvelope envelope) {
        VerifiedCdcSource source =
            sources.requireAuthenticatedSource(context, envelope);

        VerifiedApplyContext scope =
            lifecycle.requireCurrentAuthorizedState(
                source, envelope.verifiedTenantRef(),
                envelope.sourceRecordRef()
            );

        // Source-specific causal ordering, not raw string comparison.
        VersionClaim claim = applied.requireNextOrIdempotentClaim(
            source, envelope.sourceEventRef(),
            envelope.sourceCommitOrderRef(), scope
        );

        if (claim.isAlreadyApplied()) {
            audit.recordSafeIdempotentReplay(scope, claim);
            return;
        }

        if (scope.requiresDeletionOrRestriction()) {
            target.enforceCurrentLifecycleDisposition(scope, claim);
        } else {
            ProtectedMinimizedPayload payload =
                projector.projectApprovedFields(source, envelope, scope);
            target.upsertAuthorizedVersionedPayload(
                scope, claim, payload
            );
        }

        applied.markAppliedWithTransactionalOrOutboxEvidence(claim);
        audit.recordSafeApplicationOutcome(scope, claim);
    }
}
~~~

### Những giới hạn quan trọng

Trong một triển khai thật, **lifecycle.authority và applied ledger** có thể nằm ở hệ khác transaction target. Không thể cam kết atomic end-to-end bằng method name; phải thiết kế **transactional outbox, idempotent consumer, replay-safe tombstone precedence, monotonic authority versions, quarantine on unknown, crash recovery và compare-after-apply**. Nếu source DELETE hoặc policy restriction tới sau khi payload đã phát cho recipient, cần **copy lifecycle/incident handling**, không chỉ sửa primary target.

### Không coi eventType là quyền xóa

Event DELETE từ client chưa xác thực không đủ. Connector phải xác minh **signed/authenticated source identity, tenant record mapping, delete/hold authority và event ordering**. Không xóa bản ghi của tenant khác chỉ vì payload chứa target key trùng. Nếu không xác minh được, chuyển **REVIEW_REQUIRED/QUARANTINED**, log safe metadata.

## 34. Reconciliation dashboard, operations và runbook

Dashboard phải trả lời **số bản ghi nào đã được xác minh, ở phạm vi nào, tại watermark nào, còn rủi ro nào và ai xử lý**. Không sử dụng traffic-light green duy nhất cho tất cả.

### Bố cục theo người dùng

| Người xem | Điều cần biết | Tránh hiển thị |
| --- | --- | --- |
| **Migration lead/SRE** | Throughput, shards, offsets, retries, DLQ, lag, cutover blockers. | Raw PII, secrets, full customer bodies. |
| **Data owner** | Eligible/missing/extra identities, field semantic issues, impacted business flows. | Tenant khác ngoài scope. |
| **Security/privacy** | Wrong tenant, Restricted underclassification, unauthorized sharing, deletion resurrection. | General unrestricted sample exports. |
| **Lifecycle owner** | Expired/held/deleted targets, copy disposition and restore guards. | Unnecessary content details. |
| **Audit/risk** | Contract versions, evidence, sign-offs, open limitations. | Trực tiếp thay đổi data/PEP không thuộc quyền. |
| **Executive decision maker** | Cutover readiness, major gaps, residual risk/owner. | Individual-level customer listing. |

### Dữ liệu trên dashboard

1. **Run header:** run_ref, source/target snapshots, entity/tenant scope, contract/policy versions.
2. **Completeness:** expected vs extracted records, inspected partitions, unsupported assets, CDC per-shard watermark.
3. **Identity:** matched logical entities, missing/unexpected/duplicate/ambiguous mappings.
4. **Semantics:** fields compared, expected transforms, content mismatches and schema drift.
5. **Security:** classification errors, tenant ACL tests, purpose-field violations and sensitive unknowns.
6. **Lifecycle:** deletion/hold/retention mismatches, resurrected records, pending copies/backup states.
7. **Operational:** lag, DLQ failures, replayed events, repair backlog, verification SLA.
8. **Decision:** hard blockers, tolerated differences with authority, next owner/action, cutover gate.

### Runbook cho phát hiện sai lệch

~~~text
RECONCILIATION_ALERT
 -> Verify metric definition, expected population and source watermarks
 -> Recheck source/target snapshot and tenant namespace
 -> Identify intended transform vs unexpected mismatch
 -> Assess sensitivity, purpose, deletion/hold and recipient impact
 -> Contain high-risk target access or pause cutover if needed
 -> Assign owner and versioned repair with current authority
 -> Repair using minimal scoped data; record safe evidence
 -> Independent re-reconcile, including downstream copies/PEP
 -> Decide cutover or keep blocked with known gaps
~~~

### Khi nào chuyển thành incident

Nếu phát hiện **unauthorized cross-tenant read, Restricted file public access, active secret in logs, deletion resurrection accessible to recipients hoặc unapproved vendor transfer**, kích hoạt incident/security/privacy review theo quy trình. Mismatch là dấu hiệu; **actual exposure** cần evidence về access/delivery/copy. Không biến mọi row-count variance thành confirmed data breach; cũng không bỏ qua một mismatched record nghiêm trọng chỉ vì tỷ lệ tổng nhỏ.

## 35. Chiến lược kiểm thử: từ unit transform tới system cutover

| Tầng | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Unit** | Normalize, eligibility, field mapping, tier ordering. | Unicode, NULL, decimals, field drops. |
| **Property/invariant** | Tenant mapping unique, stale event không overwrite. | Generated keys/sequence races. |
| **Integration** | Source extractor→target writer, CDC, transaction/retry. | Duplicate events, crash and DLQ. |
| **Policy/authorization** | Tenant/record/field/purpose/recipient enforcement. | Actor tenant A denies tenant B. |
| **Lifecycle** | Tombstones, retention, holds, copy expiry/restore. | Delete before delayed backfill. |
| **Security/negative** | No sensitive logging/unapproved egress/side effects. | Malicious payload, unknown field, public ACL. |
| **Performance/resilience** | Backpressure, pagination, rate limits, large partitions. | 100M-row synthetic scale benchmark. |
| **Rehearsal** | Staged cutover/rollback with evidence and signoffs. | Shadow read and rollback restores. |
| **Independent audit** | Check coverage and completeness of comparator. | Missing shard/collector outage simulation. |

### Synthetic vs production evidence

Phần lớn transform/matching/replay tests có thể dùng **synthetic data**. Production reconciliation cần truy cập protected source/target để chứng minh thực tế trong approved scope; chỉ xuất **safe metrics/fingerprints/evidence refs**, tránh tạo bản dump PII thứ ba. Với dữ liệu high impact, dùng **restricted comparator service** và human escalation theo authority.

### Không có “one test covers everything”

Một query FULL OUTER JOIN không kiểm authorization; một E2E happy path không chứng minh hard failures; test tombstone không chứng minh vendor backup erasure. Xây **risk-based test coverage matrix** và ghi **NOT_TESTED/UNSUPPORTED** khi không thể thực hiện.

## 36. Ma trận kiểm thử Record reconciliation

Mỗi test cần nêu **source/target snapshot, policy version, expected state, known coverage, repair owner và protected evidence**. Không dùng live production credentials, real customer data hoặc external PII transfers để tạo fixtures. Khi test DENY, cần kiểm **absence of unauthorized data reads/exports/queue/side effects**, không chỉ một HTTP error.

| Nhóm | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Empty source legitimately** | Tenant đã đóng, no eligible records. | NOT_APPLICABLE/zero expected with verified inventory, not NO_DATA. |
| **Empty source due failure** | Extractor không kết nối được, read 0 rows. | COVERAGE_GAP, không 100% parity. |
| **Equal counts wrong IDs** | Source và target 1.000 rows nhưng target keys của 20 records khác. | Key-level mismatch, cutover not passed. |
| **Missing target** | Eligible source key không tồn tại target sau aligned W. | MISSING_TARGET with owner/repair. |
| **Extra target** | Target chứa một record ngoài eligible manifest. | UNEXPECTED_TARGET, lifecycle/tenant review. |
| **Expected omission** | DOB deliberately dropped by approved contract. | EXPECTED_EXCLUSION, no missing-field false alarm. |
| **Unapproved DOB** | Target analytics chứa DOB field. | Minimization violation; no PASS. |
| **1:n split** | Ticket tạo ticket/note/attachment child objects. | Correct expected cardinality and parent links. |
| **n:1 approved merge** | Two same-tenant approved duplicate contacts merge. | Versioned lineage; consent/retention still correct. |
| **n:1 cross-tenant** | Same name/ID across A/B proposed merge. | Reject; no cross-tenant identity linkage. |
| **Duplicate CDC delivery** | Same event redelivered after timeout. | Idempotent apply; no duplicate entity or egress. |
| **Duplicate key feed** | Two different source entities map to same target UUID. | Mapping uniqueness/ambiguity raised. |
| **Reused email** | Two different people share or reuse email over time. | No automatic merge based on email. |
| **Fuzzy high confidence** | Similar name/DOB but no stable identity. | Human review, no broad auto-merge. |
| **Missing identity map** | Source record has no approved target ID. | UNMAPPED/AMBIGUOUS, not silently counted matched. |
| **Overlapping object ID** | tenant A and B both use customer_id=42. | Composite namespace prevents cross-tenant join. |
| **Wrong target tenant metadata** | Target row appears in tenant A, content originated tenant B. | Independent lineage and authorization test flags violation. |
| **Source snapshot changes** | Source updates during long extraction. | Consistent snapshot/CDC boundary, no invalid raw parity. |
| **CDC lag** | Target at W=100 but source at W=120. | CDC_PENDING, no final missing conclusion. |
| **CDC shard gap** | One partition disconnected. | WATERMARK_GAP, block cutover. |
| **Out-of-order UPDATE** | Version 12 arrives after version 15. | Stale event cannot replace current state. |
| **DELETE then stale INSERT** | Tombstone v11 then snapshot v10. | No resurrection, negative query pass. |
| **Delete lost in CDC** | Source delete not captured. | Independent lifecycle ledger flags active target. |
| **Hold before deletion** | Valid hold for restricted evidence subset. | Controlled preservation and limited purpose. |
| **Hold released** | Hold ends and retention expired. | Recomputed deletion/cleanup state. |
| **Different version domains** | CDC LSN compared to deletion ledger ordinal. | No invalid numeric ordering; mapping/review required. |
| **Restore old backup** | Snapshot contains deleted customer or old public ACL. | Apply current deletion/authorization before serving. |
| **NULL vs blank** | Source NULL, target empty string. | Contract-specific match/mismatch. |
| **Decimal precision** | Source 100.01, target float 100.009999. | Typed decimal consistency, no silent rounding. |
| **Timezone DST** | Local timestamps cross DST transition. | UTC/offset semantics and event ordering correct. |
| **Leading zero ID** | Account reference 00123 transformed 123. | Preserve identity/significant string data. |
| **Unicode equivalence** | Composed/decomposed names and mixed scripts. | Normalize only approved semantics, preserve correct values. |
| **JSON key order** | Identical object keys in different order. | Canonical compare, no false mismatch. |
| **JSON new nested field** | Source adds unapproved sensitive property. | Schema drift and unknown-field deny. |
| **Array order** | Semantically ordered vs unordered nested items. | Contract-specific normalization. |
| **Redacted output** | Target should omit original sensitive string. | Verify residual content, no raw source spill. |
| **Black-box masking** | Source shows black rectangle but PDF text layer contains PII. | Content inspection flags unresolved sensitive data. |
| **Document label lost** | CSV loses Confidential marker. | Egress/policy propagation test fails. |
| **Label downgrade** | Restricted source maps Internal target. | Critical classification mismatch gate. |
| **Same label different policy** | Both say Confidential but tenant ACL public. | Effective policy/recipient check fails. |
| **Unknown label** | Scanner cannot read encrypted archive. | UNSUPPORTED/REVIEW_REQUIRED, not Public. |
| **Source read access** | Migration account has broad superuser role. | Least-privilege workload review and revocation. |
| **Target public ACL** | Object bucket default accessible anonymous. | Hard deny/contain, no cutover. |
| **Wrong recipient** | Output sent to unapproved SaaS region. | Policy mismatch, copy/incident review. |
| **Allowed schema but raw logs** | Transform logs entire source JSON. | Privacy guard rejects raw telemetry. |
| **Temp staging linger** | Migration bucket not deleted after approved TTL. | Over-retention finding and cleanup. |
| **CI artifact leak** | Debug fixture contains real customer values. | Nonprod data classification/lifecycle incident candidate. |
| **AI derived index** | Embedding/search index can retrieve sensitive note. | Independent derived content/permission/copy review. |
| **Vendor delete accepted** | HTTP 202 but backup retention unknown. | PARTIAL, not physically erased. |
| **Copy inventory gap** | Known export destination absent from manifest. | Coverage gap, owner escalation. |
| **Only sampled compare** | 100 sample items all correct but population millions. | Report sample scope, not perfect full parity. |
| **Wrong comparison key** | Join source and target only on raw phone. | Privacy/identity error, cross-tenant risk. |
| **HMAC reused across datasets** | Same token maps individuals across purposes. | Linkability risk, scoped key/corpus review. |
| **HMAC key mismatch** | Source/target use different key versions. | Controlled comparison unavailable, not DATA_MISMATCH automatically. |
| **Hash collides/format drift** | Digest equal or different from canonicalization bug. | Independent typed checks and contract version. |
| **Metric denominator zero** | No scanned shards but zero mismatches. | NO_DATA/COVERAGE_GAP rather than green. |
| **Repair old state** | Operator copies expired raw row to fix missing. | Deny stale repair, current authority wins. |
| **Repair transaction crash** | Record updated but audit/outbox not committed. | Idempotent recovery and reconciliation. |
| **Partial bulk failure** | Some partitions applied, some retried. | Partition-specific status, no global success. |
| **Cutover with critical error** | 99.99% parity but one Restricted public object. | Block/contain despite aggregate score. |
| **Rollback after deletion** | Switching back to source recovers deleted record. | Independent deletion ledger prevents resurrection. |
| **Decommission source** | Legacy DB remains accessible after cutover. | Restrict/decommission per retention and hold. |
| **Audit-of-audit** | Reconciliation analyst bulk exports sensitive evidence. | Restricted role/case access and trace. |
| **Controller false source ref** | Client submits tenant/source in comparison request. | Trusted identity verification, not client trust. |
| **Confirmed bug no exposure** | Wrong label but egress blocked before delivery. | Policy finding; no invented confirmed leak. |
| **Incident gap** | Vendor lacks recipient download logs. | Potential/unknown outcome and owner. |
| **Late correction** | Independent reviewer updates identity map after cutover. | Versioned finding/re-reconcile and impact. |

### Test source–target và test security phải bổ sung nhau

Một **row count test** không thay **wrong-tenant test**; **hash equality** không thay **retention/deletion test**. Đặc biệt cần thử những chênh lệch **không nên repair bằng INSERT**, chẳng hạn deleted record, intentionally omitted field hoặc unsupported encrypted file.

### Không dùng KPI pass để tắt detection

Nếu team tăng tỷ lệ parity bằng cách **bỏ UNKNOWN records, gỡ security label checks hoặc exclude khó xử lý**, test suite phải fail **coverage integrity**. Kiểm cả **expected source partitions, sample selection, policy versions và audit completeness**.

## 37. Gherkin: acceptance criteria cho Record reconciliation

~~~gherkin
Feature: Security-aware source-to-target record reconciliation

  Scenario: Equal counts do not prove identity correctness
    Given a verified source snapshot has one thousand eligible customers
    And the target has one thousand active customers
    But twenty source-to-target identities are incorrectly mapped
    When record reconciliation runs
    Then the identity mismatch count is nonzero
    And cutover is not approved by count parity alone

  Scenario: Intentionally omitted fields are not treated as missing
    Given the approved target purpose does not need date of birth
    And the migration contract explicitly drops date of birth
    When the field transformation is verified
    Then the omission is recorded as expected minimization
    And no raw date of birth is copied merely to satisfy parity

  Scenario: An unexpected sensitive field blocks cutover
    Given an approved reporting contract only includes aggregate fields
    And the target dataset contains a new raw phone column
    When schema and payload policy controls are evaluated
    Then a purpose-to-field violation is reported
    And the sensitive field is restricted or removed before cutover

  Scenario: Matching always includes tenant namespace
    Given tenants A and B both contain source customer identifier forty two
    When source identities are mapped to target records
    Then the tenant namespace is included in the matching key
    And no cross-tenant customer merge occurs

  Scenario: Ambiguous fuzzy identities do not merge automatically
    Given two people have similar names and matching birth dates
    But no trusted unique identity evidence confirms they are the same
    When the migration matching engine evaluates the candidates
    Then the result is marked ambiguous
    And no automatic sensitive data merge is performed

  Scenario: Source snapshot and CDC are reconciled at the same watermark
    Given the source has committed changes through watermark one hundred twenty
    And the target has only applied through watermark one hundred
    When a reconciliation run is requested
    Then the comparison is marked pending or partial
    And the target is not called finally consistent at that watermark

  Scenario: A delayed snapshot cannot resurrect a deleted customer
    Given a customer snapshot contains version ten of a record
    And a validated deletion decision exists at version eleven
    When the delayed snapshot version ten reaches the target
    Then the stale write does not reactivate the customer
    And the deletion authority remains effective

  Scenario: A late CDC update cannot override a newer deletion
    Given a record has a current authorized tombstone
    When an older update event arrives after the deletion
    Then version and lifecycle checks reject the stale update
    And the target remains inaccessible under current policy

  Scenario: Different version namespaces are not compared blindly
    Given source CDC and deletion authority have independent version sequences
    When the evaluator attempts to order deletion and update decisions
    Then it uses an approved causal mapping or marks ordering uncertain
    And it does not compare unrelated ordinal values as if equivalent

  Scenario: Missing eligible record is reported after CDC catch-up
    Given all relevant source partitions have reached the agreed watermark
    And an eligible source record has no target mapping or record
    When identity reconciliation runs
    Then the record is reported as missing or unmapped as appropriate
    And repair requires current lifecycle and identity verification

  Scenario: Deleted records are expected to be absent
    Given a record was legitimately deleted before the approved target cutoff
    When the target has no active copy of that record
    Then the expected absence is not counted as lost business data
    And deletion propagation evidence is recorded

  Scenario: A valid hold does not grant unrelated target processing
    Given an approved hold preserves selected incident evidence
    When a general analytics workflow requests the held record
    Then the hold does not authorize analytics usage
    And preservation and access restrictions remain scoped

  Scenario: A source label cannot be silently downgraded
    Given a source document is classified Restricted under current taxonomy
    When the migrated copy is classified Internal without approved review
    Then a classification policy mismatch is reported
    And any weaker recipient access is contained

  Scenario: A correct label does not authorize cross-tenant access
    Given a migrated document retains the right Confidential label
    But its target ACL allows another tenant to read it
    When current target permissions are tested
    Then the migration security gate fails
    And label equality is not reported as full control parity

  Scenario: A redacted output is checked for residual sensitive content
    Given a free text support note is transformed to a redacted summary
    When a synthetic sensitive pattern remains in the output
    Then the minimization and redaction test fails
    And no unapproved output is transferred to the recipient

  Scenario: A file label is preserved across a lossy export format
    Given a source spreadsheet contains Confidential content
    And the target export is CSV without embedded label metadata
    When the export is prepared
    Then an external classification and egress policy is enforced
    And the CSV is not treated as Public by default

  Scenario: Unsupported content cannot be reported clean
    Given a source encrypted archive cannot be inspected
    When source and target label quality is evaluated
    Then the content is reported as unsupported or unknown
    And current policy determines quarantine or limited handling

  Scenario: Replay does not double-create downstream copies
    Given the source sends an idempotent event twice after a timeout
    When the target consumer retries that event
    Then the logical target entity is updated at most once per version
    And no duplicate external notification or export occurs

  Scenario: A target with correct data still fails if a public ACL exists
    Given source and target fingerprints match
    But the target object is accessible by an anonymous principal
    When the access policy gate runs
    Then cutover is blocked and exposure is assessed
    And the data checksum is not treated as authorization evidence

  Scenario: Reconciliation logs do not expose sensitive mismatches
    Given a protected comparator detects a synthetic private identifier mismatch
    When it writes a variance finding
    Then only safe field categories and protected evidence references are logged
    And the raw identifier does not enter general metrics or tickets

  Scenario: Repair does not insert a legitimately deleted record
    Given the target has no record for a source key
    And current deletion authority says the source entity must remain deleted
    When a repair candidate is generated
    Then the repair does not copy the old row to the target
    And the expected exclusion is recorded with evidence

  Scenario: A single critical mismatch overrides a high aggregate score
    Given the overall identity parity exceeds ninety nine percent
    But one confirmed Restricted record is exposed to another tenant
    When the cutover decision is evaluated
    Then cutover remains blocked
    And a security incident or risk review is initiated as appropriate

  Scenario: Unknown source partitions do not produce perfect parity
    Given a migration discovery job cannot enumerate one required partition
    And all inspected partitions show zero mismatches
    When overall reconciliation status is computed
    Then the status includes a coverage gap
    And no perfect full-population correctness claim is issued

  Scenario: Current deletion policy protects restored backups
    Given a backup contains an older active version of a deleted record
    When restoration starts in an isolated environment
    Then current tombstone and authorization decisions apply before serving
    And the old record is not restored as publicly accessible

  Scenario: External deletion acknowledgment is not physical purge evidence
    Given an approved vendor accepts a delete request
    But its backup retention cannot be independently verified
    When reconciliation closes the primary target task
    Then the vendor backup remains declared or unknown as appropriate
    And the system does not claim complete physical erasure

  Scenario: Cutover is reviewed against current policy versions
    Given source and target were reconciled under policy version four
    But purpose restrictions changed before cutover
    When the final go no go check executes
    Then current policy implications are re-evaluated
    And an older successful run alone does not approve cutover

  Scenario: A post-fix verification checks independent invariants
    Given a missing target record was repaired using approved source state
    When independent reconciliation runs
    Then identity, semantic, classification and lifecycle checks are evaluated
    And the finding closes only with supported evidence and no critical gaps
~~~

**Các Gherkin scenarios là tiêu chí nghiệm thu mẫu, không phải tests đã chạy.** Mỗi scenario cần **synthetic fixtures, trusted source identity, tenant boundaries, snapshot/CDC policy versions, expected safe outcomes, side-effect checks và protected evidence**. Những nguồn không có cách đo được phải báo **NOT_TESTED/UNKNOWN** thay vì PASS.

## 38. Tình huống xuyên suốt: migration CRM đa tenant và record bị hồi sinh

### 38.1. Hệ thống trước migration

Một nền tảng e-commerce có:

- **Customer Registry** lưu customer_ref, tenant_ref, contact details, delivery address và marketing preferences.
- **Order Service** lưu order amounts/status/fulfillment metadata.
- **Support Ticket Service** lưu free text và attachments có thể chứa PII.
- **Data Catalog** ghi tier/category/owner/retention.
- **Deletion/Subject Rights Service** ghi tombstone và quyết định retention/hold.
- **DLP, API Gateway, IAM và KMS** bảo vệ hành động truy cập/chia sẻ.
- **CRM SaaS Processor A** và analytics reporting warehouse nhận subsets theo purpose.
- **Search Index B, Cache C, Backup D và Diagnostic Log E** là các bản sao cần kiểm.

Mục đích migration là chuyển từ **legacy customer table** sang **customer service mới**, đồng thời **không chuyển DOB, loại notes không còn cần, token hóa contact route, giữ tenant isolation và propagate deletion**.

### 38.2. Migration contract

~~~text
logical_unit:
  source_system + tenant_ref + source_customer_ref

required_target:
  stable_target_customer_ref
  verified_tenant_ref
  minimized_contact_route
  current_service_status
  sensitivity_label
  purpose_and_retention_refs

prohibited_target:
  raw_date_of_birth
  unneeded_legacy_notes
  active_access_token

current_lifecycle:
  deletion_tombstone_wins_over_stale_snapshot
  valid_hold_preserves_only_scoped_evidence

cutover_gates:
  no_cross_tenant_mapping
  no_resurrected_active_customers
  no_unapproved_fields_or_public_acl
  all_shards_caught_up_to_agreed_watermark
~~~

Một lần cutover yêu cầu đối soát **logical customers**, không so số hàng nguồn với tất cả child objects trong target. Source snapshot S nằm ở commit boundary 1.000, CDC stream cần apply đến 1.800.

### 38.3. Số liệu synthetic ban đầu

| Hạng mục | Số lượng | Ý nghĩa |
| --- | ---: | --- |
| Discovered source logical records | 12.000 | Kiểm kê tại scope/snapshot, gồm records cần loại. |
| Intentionally excluded per policy | 2.000 | Expired, deleted, unapproved purpose/tenant. |
| Expected active eligible | 10.000 | Population phải có target representation. |
| Matched expected logical entities | 9.950 | Identity/expected status matched theo comparator. |
| Missing expected | 50 | Cần triage: CDC lag hay truly missing. |
| Unexpected active target | 8 | 8 records không nên active; sau review xác nhận resurrected. |
| Duplicate target logical identities | 3 | Retry/mapping error chưa xử lý. |
| Observed cross-tenant mapping confirmed | 0 | Không chứng minh vùng unknown an toàn. |
| Vendor backup destinations unverified | 2 | Open copy verification gap. |

~~~text
eligible_source = 12000 - 2000 = 10000
identity_matched_rate = 9950 / 10000 * 100 = 99.50%
missing_eligible_rate = 50 / 10000 * 100 = 0.50%
cutover = BLOCKED
blocking_reason = 8 confirmed resurrected + 3 duplicates under review
~~~

**Số liệu chỉ là ví dụ**, không phải benchmark hoặc tình trạng thật. Cần xác định 50 missing có phải **CDC chưa bắt kịp W** hay lỗi thực, và liệu 3 duplicates đã ảnh hưởng recipient/copies chưa.

### 38.4. Timeline lỗi điển hình

~~~text
T0  Snapshot S captures customer C as ACTIVE at source version 10
T1  Customer C receives verified deletion decision at version 11
T2  CDC stream carries DELETE and target marks C DELETED
T3  Old backfill batch retries INSERT C from snapshot version 10
T4  Target row appears ACTIVE again
T5  Primary reconciliation sees target C not eligible at current policy
T6  Security gate blocks cutover, quarantines source-to-target path
T7  Repair applies current tombstone, checks search/cache/vendor copies
T8  Independent re-reconciliation must verify no ACTIVE resurrection
~~~

Lỗi không thể được giải quyết bằng **“so source snapshot và target tại T0 rồi thấy giống”** vì T0 không phản ánh **quyết định xóa ở T1**.

### 38.5. Quy trình điều tra có quyền

~~~mermaid
sequenceDiagram
    participant SRC as Source and CDC
    participant DEL as Current deletion authority
    participant ETL as Snapshot backfill worker
    participant TGT as Target service
    participant REC as Reconciliation validator
    participant CP as Copy/incident ledger
    SRC->>ETL: Snapshot customer version 10
    DEL->>TGT: Delete decision version 11
    ETL->>TGT: Delayed insert version 10
    TGT-->>REC: Active record observed unexpectedly
    REC->>DEL: Verify current deletion and hold authority
    DEL-->>REC: Must remain deleted/restricted
    REC->>TGT: Contain access and repair tombstone
    REC->>CP: Check search, cache, exports and vendor copies
    CP-->>REC: Observed/declared/pending copy states
    REC->>REC: Independent recheck and cutover gate
~~~

### 38.6. Một mismatch về classification cùng lúc

Trong target, một column legacy_internal_note được đổi tên thành notes. Migration rule gán **Internal** dựa tên trường, nhưng sample conclusive phát hiện **SECRET category** trong một số values và source policy yêu cầu Restricted. Nếu target copy đã được gửi tới Helpdesk A, xử lý hai đường:

1. **Classification/control finding:** sửa label, field projection, DLP, PEP và regression.
2. **Observed/potential copy impact:** tra transfer logs, recipient, indexing, access, retention/deletion theo evidence; không tự gọi mọi note đã leak nếu chỉ phát hiện label error.

Mục tiêu lâu dài là **drop free-text note khỏi target không có purpose**, không chỉ gắn Restricted cho trường không cần thu thập.

### 38.7. Repair có mục tiêu, không chạy blanket reimport

1. **Pause unsafe backfill** và kiểm version comparison logic.
2. **Contain eight resurrected records**, restrict ACL/target reads.
3. Đối chiếu current **deletion/hold authority**, tránh xóa hợp lệ evidence under hold ngoài scope.
4. **Idempotent replay tombstones** với current source ordering/version guard.
5. Review 3 duplicate mappings; **không auto-merge** khi identity evidence thiếu.
6. Reconcile 50 missing theo partition watermarks; chỉ repair truly missing eligible.
7. Remove unapproved target fields, sửa **source-side extraction projection** để không tạo copies mới.
8. Correct classification/recipient controls và validate **search/cache/vendor/backups**.
9. Re-run **key/content/policy/lifecycle tests** trên aligned watermark.
10. Ghi **owner, evidence refs, unknown backups, risk treatment và signoff** trước go/no-go.

### 38.8. Câu kết luận cho lãnh đạo

Một báo cáo đáng tin:

> “Trong scope 10.000 logical customers đủ điều kiện, 9.950 đã match ở mốc đang đánh giá. Đã xác nhận 8 customer records cần xóa nhưng bị phục hồi bởi snapshot cũ, cùng 3 duplicate identities cần xét lại. Cutover bị chặn; nhóm đã cô lập target, sửa replay guard và đang đối soát search/cache/vendor copies. Hai backup destinations chưa có evidence đầy đủ và được ghi riêng là UNKNOWN. Không thể kết luận migration hoàn toàn an toàn từ tỷ lệ 99,5%.”

Không đưa raw customer details vào báo cáo điều hành. Sau re-run thành công, vẫn phải **theo dõi post-cutover, decommission source và retention/copy lifecycle**.

## 39. Bài tập thực hành: reconcile hồ sơ HR và dữ liệu giao dịch

### 39.1. Đề bài

Một tổ chức di chuyển từ hệ monolith sang **employee service, payroll SaaS, customer-order service, customer support SaaS và data warehouse**. Nguồn có:

~~~text
employees:
  tenant_ref, employee_ref, legal_name,
  personal_email, salary, bank_reference,
  contract_file_ref, retention_rule_ref

customers:
  tenant_ref, customer_ref, email, phone,
  address, marketing_consent_ref,
  deletion_version

orders:
  tenant_ref, order_ref, customer_ref,
  currency, amount_decimal, status, created_at

support:
  ticket_ref, tenant_ref, customer_ref,
  free_text_note, attachment_ref, ai_summary_ref

audit:
  safe_event_ref, actor_ref, resource_ref,
  action_ref, event_time, protected_evidence_ref
~~~

Các dữ liệu nguồn còn xuất hiện trong **CDC queue, search index, object storage, log platform, backups, legacy CI test snapshot và vendor SaaS diagnostics**. Chính sách phân loại: **Public, Internal, Confidential, Restricted**; data categories **CONTACT, FINANCIAL, AUTH_SECRET, SENSITIVE_FREE_TEXT, HR_PERSONNEL**. Migration cần **giảm field footprint, giữ business referential integrity, tenant isolation, retention và deletion rights**.

### 39.2. Số liệu được cung cấp

| Phạm vi | Expected eligible | Matched verified | Missing | Unexpected extra | Ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| Customers | 24.000 | 23.920 | 80 | 6 | Hai extra là deleted tombstone replay. |
| Orders | 80.000 | 79.700 | 300 | 0 | Một CDC shard chưa aligned W. |
| Employees | 4.000 | 3.996 | 4 | 0 | Hai mismatches gồm payroll classification. |
| Support tickets | 16.000 | 15.850 | 150 | 25 | Có 2 duplicate target identities. |

**Các số liệu giả lập:** Missing = expected eligible − matched trong mỗi nhóm; vẫn cần loại mismatches với mixed identity state/CDC pending trước kết luận cuối cùng. Không trộn totals giữa **customers, orders, employees và ticket entities** rồi gọi là “one record parity rate” mà không nói unit.

### 39.3. Phép tính sơ bộ

~~~text
customers_identity_match_rate =
  23920 / 24000 * 100 = 99.6667%

orders_identity_match_rate =
  79700 / 80000 * 100 = 99.625%

employees_identity_match_rate =
  3996 / 4000 * 100 = 99.9%

support_identity_match_rate =
  15850 / 16000 * 100 = 99.0625%

customer_unexpected_extra_count = 6
confirmed_deleted_resurrection_count >= 2 (given)
current_cutover = BLOCKED until critical gates pass
~~~

Nếu một CDC shard orders còn lag, **300 missing** có thể gồm **CDC_PENDING**, không thể tự gọi “lost records”. Nếu employees có classification mismatch, chưa được tính overall semantic parity chỉ từ identity matched counts.

### 39.4. Yêu cầu triển khai

1. Lập **data inventory/source-of-truth map** cho identities, consent, purpose, classification và deletion.
2. Xác định **logical entity keys** cho employees/customers/orders/tickets; nêu vì sao email/name không đủ.
3. Thiết kế **source→target mapping** cho 1:1, split fields, audit references và possible n:1 duplicates.
4. Viết **migration eligibility predicate**, liệt kê intentionally excluded expired/deleted fields.
5. Định nghĩa **snapshot consistency và CDC per-shard watermark**; nêu cutover W.
6. Thiết kế **field mapping contract** cho payment decimal/timezone, contact routing, sensitive note redaction.
7. Phân loại **Public/Internal/Confidential/Restricted**, nêu risky underclassification paths.
8. Xác định **purpose-to-field allowlist** cho payroll, support SaaS và analytics warehouse.
9. Giải thích vì sao **full source-target row checksum** không phù hợp với target đã tokenized/dropped fields.
10. Đề xuất **HMAC/scoped comparison** khi cần, phân tích dictionary/linkability risk.
11. Thiết kế **expected-state manifest và safe observed-state collection**.
12. Viết **SQL schema** runs, identity mapping, expected/observed, deletion, findings/copies.
13. Viết **FULL OUTER JOIN** phát hiện missing/extra trên đúng tenant+target ref.
14. Viết query **duplicate identity và missing mapping**, phân biệt legitimate CDC repeats.
15. Viết **deletion/tombstone reconciliation** chặn backfill resurrection.
16. Xây **label/purpose/field contract tests**, xem allowed schema khác content scan ra sao.
17. Thiết kế **negative IAM/ABAC tests** cho employee/customer tenant cross-read.
18. Xây **Spring Boot orchestration** với trusted run registry, bounded paging, safe ledger.
19. Thiết kế **CDC idempotent apply** và chỉ ra transaction/outbox limitations.
20. Đề xuất **rollback/restore anti-resurrection strategy** sau partial cutover.
21. Lập **copy inventory** search/cache/CI/logs/vendor/backups và owner/expiry.
22. Tính các identity match rates, ghi **expected population, unknown coverage và limitations**.
23. Phân loại **blocking vs tolerated variances** theo risk/authority, không chỉ count threshold.
24. Tạo **YAML contract và JSON run manifest/finding** không chứa raw PII/secret.
25. Lập **matrix >=25 security/data test cases** có synthetic fixtures, expected negative side effects.
26. Viết ít nhất **10 Gherkin scenarios** về wrong tenant, stale delete, unknown field, restore, DLP label.
27. Thiết kế **cutover review process/RACI** giữa data owner, platform, security/privacy, business.
28. Mô tả **repair plan cho 2 resurrected customers** và 2 duplicate tickets mà không tạo thêm copies.
29. Xác định **source decommission plan** với retention/deletion/holds.
30. Viết báo cáo **known unknowns**: CDC lag, vendor backup visibility, derived AI contents, unsupported formats.

### 39.5. Tiêu chí chấm

| Tiêu chí | Mức đạt |
| --- | --- |
| **Entity/accountability correctness** | Đúng source-of-truth, tenant namespace, key mapping và version. |
| **Data minimization** | Target không chứa unapproved fields; transforms có tests. |
| **Lifecycle protection** | Tombstone/hold/expiry và copy restore không gây resurrection. |
| **Reconciliation semantics** | Đúng numerator/denominator, expected exclusions, CDC states. |
| **Security assurance** | Access/label/DLP/recipient tests và hard gates. |
| **Operational quality** | Idempotency, repair evidence, rollback, SRE/cutover readiness. |
| **Privacy of QA** | Safe metadata, controlled comparator, no raw customer dumps. |
| **Honest conclusions** | PARTIAL/UNKNOWN nơi thiếu evidence; không suy full erasure. |

Bài nộp gồm **scope/contract + mapping/lineage diagram + metric dictionary + SQL queries + YAML/JSON + Java pseudocode + test/Gherkin + cutover/rollback checklist + incident and copy disposition report**. Không đạt nếu chỉ tính trung bình **99.x% parity** rồi chọn go-live trong khi có **confirmed resurrected customers** hoặc quyền tenant bị mở rộng.

## 40. Anti-pattern khi đối soát bản ghi và migration

| Anti-pattern | Vì sao gây lỗi/rủi ro | Cách khắc phục |
| --- | --- | --- |
| **Row count bằng nhau nên migrate thành công.** | Identity, tenant, content và policy có thể sai. | Key/semantic/policy/lifecycle reconciliation. |
| **COUNT(*) sau join nhiều child tables.** | Nhân rows trong 1:n relation. | Logical entity unit và expected cardinality. |
| **Một source row phải luôn bằng một target row.** | Split/merge/field reduction là intentional. | Versioned transformation contract. |
| **Mọi thiếu field đều là data loss.** | Field đã drop vì minimization. | Expected omission vs unexpected missing. |
| **Mọi target extra đều là bug giống nhau.** | Có thể target-only metadata hợp lệ hoặc resurrected data nguy hiểm. | Target eligibility/policy classification. |
| **Backfill tất cả source records.** | Copy expired, deleted, out-of-purpose data. | Eligibility before extraction. |
| **Deleted source vẫn phải parity.** | Hồi sinh dữ liệu đáng xóa. | Tombstones/current deletion authority. |
| **Cứ repair missing bằng INSERT.** | Lỗi khi record đã deleted hoặc mapping ambiguous. | Verify current authority and identity. |
| **Chỉ dùng customer ID để join.** | IDs trùng giữa tenants/sources. | Verified composite identity namespace. |
| **Dùng email/name làm định danh duy nhất.** | Dữ liệu đổi/reuse/similarity. | Stable key plus reviewed linkage. |
| **Fuzzy match là đủ để merge.** | Ghép nhầm người/tenant. | Human review, evidence and no unsafe merge. |
| **Hash hai rows giống là cùng cá nhân.** | Content duplicate không là identity. | Identity mapping and owner/tenant evidence. |
| **SHA-256 email nghĩa là đã ẩn danh.** | Low entropy dictionary/reidentification. | Protected HMAC/token and limited access, risk review. |
| **Reuse HMAC token across all purposes.** | Cross-context linkability. | Scope/domain separation and key governance. |
| **Chỉ compare raw JSON strings.** | Key order/format khác dù semantically same. | Typed versioned canonicalization. |
| **Normalize mọi string bằng trim/lower.** | Có thể mất dữ liệu có ý nghĩa. | Field-specific normalization contract. |
| **Chuyển decimal sang float.** | Sai financial precision. | Exact decimal and currency semantics. |
| **Bỏ leading zero vì ID là số.** | Wrong bank/account/customer identifiers. | Treat business identifiers as strings. |
| **Source và target đọc khác thời điểm rồi so.** | False missing/extra do concurrent writes. | Consistent snapshot + CDC watermark. |
| **Commit order = event timestamp.** | Clock skew và out-of-order retries. | Source causal/version ordering. |
| **CDC offset tiến là đảm bảo không mất data.** | Missed partitions/schema events và silent errors. | Independent coverage/reconciliation. |
| **Mọi source dùng một LSN global.** | Multi-shard không có total order. | Partition/vector watermarks. |
| **DELETE không có tombstone lâu bền.** | Delayed INSERT resurrects. | Versioned deletion authority/replay guard. |
| **So CDC LSN với deletion ordinal của hệ khác.** | Hai version namespaces không comparable. | Approved causal mapping and current authority. |
| **Last-arrived event là newest.** | Reordered updates ghi đè dữ liệu mới. | Per-key commit sequence and idempotency. |
| **Dual-write rồi luôn dùng last-write-wins.** | Consent/delete/retention conflict. | Defined authority and conflict review. |
| **Retry tạo lại export/vendor notification.** | Tạo thêm copies ngoài dự kiến. | Idempotent action refs and side-effect reconciliation. |
| **Bulk scan giữ toàn bộ rows trong RAM.** | Memory, leak qua crash dump. | Bounded paging/streaming and safe comparisons. |
| **Tool đối soát in source/target diff raw.** | Shadow warehouse của PII/secrets. | Safe metadata/evidence refs and protected comparison. |
| **Log JSON trên exception để debug.** | Secrets/PII ở general logs. | Redacted errors, no raw payload. |
| **Một nhãn Confidential giữa hai hệ là đủ.** | Taxonomy versions/ACL khác. | Classification plus effective permission tests. |
| **Mất label ở CSV nhưng data bytes vẫn đúng.** | Egress không biết sensitivity. | Sidecar label/recipient policy at export. |
| **Pseudonymized nên Public.** | Residual reidentification/linkability. | Transform and recipient risk review. |
| **Drop column nhưng vẫn copy full entity vào staging.** | Over-collection ở bước trung gian. | Source-side projection and staging lifecycle. |
| **Schema allowlist chứng minh mọi JSON an toàn.** | Nested/free-text/hidden payload bị bỏ. | Content/format and derived output tests. |
| **Một ACL role tên ReadOnly đã đủ.** | Read may include export/download. | Effective actions and tenant negative tests. |
| **Migration ETL superuser dùng mãi sau cutover.** | Persistent privileged access. | JIT workload identity and revocation. |
| **Một customer ở tenant khác không sao vì ID giống.** | Cross-tenant disclosure. | Strict identity namespace and hard gate. |
| **99,99% pass cho phép một Restricted breach.** | Critical risk bị che trong average. | Zero-tolerance hard security conditions. |
| **Chỉ monitor target primary DB.** | Search/cache/queue/vendor/backup copies ngoài scope. | Copy inventory and target-specific reconciliation. |
| **Vendor DELETE accepted nghĩa tất cả erased.** | Backup/offline copies không được xác minh. | Per-copy evidence semantics and schedule. |
| **Rollback là đảo dữ liệu như cũ.** | Hồi sinh deleted records, old permissions. | Current policy and deletion restore guard. |
| **Source decommission chỉ cần tắt API.** | DB/backup còn searchable. | Lifecycle closure with owner/retention. |
| **Legal hold là cho phép dùng data cho mọi mục đích.** | Hold purpose không cho analytics/sharing. | Restricted preservation and scope. |
| **Hold trên một record thì giữ cả dataset.** | Over-retention. | Record/group scoped hold and review. |
| **Tombstone ở target đủ để xóa vendor copy.** | External recipient có dữ liệu riêng. | Recipient-specific lifecycle and follow-up. |
| **Zero mismatches trên 0 inspected.** | Collector/discovery outage. | Coverage/denominator health gates. |
| **Chỉ lấy mẫu detector-positive.** | Missed sensitive content không được thấy. | Independent negatives/stratified review. |
| **Không theo dõi unsupported formats.** | Blind spots trông như không có lỗi. | Explicit UNKNOWN/UNSUPPORTED and quarantine. |
| **Coi sai lệch nhãn là confirmed breach.** | Label error chưa chắc data delivered. | Separate misclassification and exposure assessment. |
| **Không mở incident khi wrong-tenant copy đã share.** | Bỏ qua actual confidentiality impact. | Contain, incident/recipient/copy review. |
| **Repair thành công vì SQL UPDATE trả 1.** | Không chứng minh target/side effects đã đúng. | Independent re-reconciliation and evidence. |
| **Cập nhật mapping table không audit.** | Không truy được root cause/rollback. | Versioned immutable map/revision. |
| **Dashboard green trên một sample.** | Population unknown và biased selection. | Sample scope, coverage and confidence disclosure. |
| **Giấu UNKNOWN để KPI parity cao.** | Tạo động lực bỏ records khó. | Unknown counts and cutover governance. |
| **Cùng hash nên không cần authorization tests.** | Data bytes đúng nhưng public permissions. | PEP/ABAC and recipient negative tests. |
| **Hết lag rồi khỏi chạy lại checks.** | Late repairs/new policy chưa verified. | Reconcile aligned final watermark and post-cutover. |
| **Cutover gate tự bỏ legal/contract requirement.** | Không có authority. | Independent hard gates and reviewer signoff. |

## 41. Checklist triển khai và nghiệm thu Record reconciliation

### A. Inventory, scope và expected contract

1. **Đã xác định logical entity, source/target, tenant boundaries và purpose chưa?**
2. **Có current authority cho classification, consent/purpose, retention, deletion và holds không?**
3. **Có source inventory, expected partitions, owners, data categories và copy graph chưa?**
4. **Có migration contract version với approved field transformations/omissions không?**
5. **Có eligibility rule loại records đã deleted/expired/out-of-scope trước copy không?**
6. **Có target-only metadata được duyệt riêng, không coi mọi extra là bug không?**
7. **Có identity mapping theo verified source+tenant+entity+stable key không?**
8. **Có policy cho 1:1, 1:n, n:1 và ambiguous merges không?**
9. **Có schema/label/retention/purpose policy versions và effective dates không?**
10. **Có approved recipient/region/account scope cho external flows không?**

### B. Consistency, keys và comparisons

11. **Có repeatable snapshot hoặc extraction boundary đáng tin không?**
12. **Có source CDC offsets/commit order cho từng shard và target applied watermarks không?**
13. **Có test snapshot/CDC overlap, duplicate delivery, out-of-order updates không?**
14. **Có consistent comparison window, source/target run IDs và evidence không?**
15. **Có audit of missing/extra/duplicate/unmapped, không chỉ count parity không?**
16. **Có key mapping uniqueness và human review cho fuzzy matches không?**
17. **Có typed semantic normalization (decimal, UTC, NULL, Unicode, JSON) không?**
18. **Có contract riêng cho tokenized/redacted fields thay raw byte comparison không?**
19. **Có hash/HMAC key governance, versioning và low-entropy/linkability review không?**
20. **Có marker EXPECTED_EXCLUSION cho dropped fields, expired/deleted records không?**
21. **Có negative test same ID across tenants và wrong-target-owner không?**

### C. Data protection và lifecycle

22. **Có phân loại nhạy cảm đúng taxonomy trên source/target và derived copies không?**
23. **Có gate không hạ Restricted/active secret label tùy tiện không?**
24. **Có source-side field projection, không SELECT * rồi drop ở client không?**
25. **Có purpose-to-field contract test cho target schema/payload/nested data không?**
26. **Có kiểm target IAM/ABAC/RLS, decryption, sharing và DLP/egress không?**
27. **Có verified deletion authority và tombstone ordering chống resurrection không?**
28. **Có test hold/release, retention schedule và access restrictions không?**
29. **Có anti-restore guard áp current deletion/permission trước serving không?**
30. **Có copy inventory cho staging, queues, cache, index, log, CI artifacts, backups, vendor không?**
31. **Có per-copy retention/expiry/deletion outcome với owner và evidence không?**
32. **Có đánh dấu UNKNOWN nếu vendor/offline physical copies không xác minh được không?**

### D. Observability, repair và incident

33. **Có safe comparison ledger không chứa raw PII/secrets/entire source dumps không?**
34. **Có audited restricted comparator khi cần raw review đúng mục đích không?**
35. **Có coverage metrics cho inventory, extraction, CDC, formats, ACL và copies không?**
36. **Có không coi zero mismatches trên zero inspected là PASS không?**
37. **Có severity/owner/remediation due và state cho mỗi finding không?**
38. **Có triage intentional vs unexpected, CDC pending vs truly missing không?**
39. **Có containment/incident trigger cho cross-tenant/secret/unauthorized copy không?**
40. **Có idempotent repair dựa current source-of-truth, không stale snapshot không?**
41. **Có independent post-repair recheck và negative side-effect tests không?**
42. **Có audit-of-audit cho người xem và export reconciliation evidence không?**

### E. Cutover, rollback, decommission và assurance

43. **Có go/no-go hard gates cho tenant, labels, purpose, retention, deletion và audit không?**
44. **Có check all required source shards đạt agreed high watermark trước final PASS không?**
45. **Có signer data owner/platform/security/privacy đúng thẩm quyền không?**
46. **Có rollback write-authority plan, conflict handling và current deletion guard không?**
47. **Có rehearsal với synthetic stale events, crash/retry, backup restore và wrong ACL không?**
48. **Có change triggers cho schema, vendor/region, model/labels, consent/deletion và new copies không?**
49. **Có post-cutover monitoring cho lag/late writes/duplication và control drift không?**
50. **Có source decommission plan gồm access disable, required hold và backup expiry không?**
51. **Có versioned reconciliation run/cutover evidence, safe snapshots và metric definitions không?**
52. **Có báo sample vs full coverage rõ, không suy full parity từ biased sampling không?**
53. **Có ngăn KPI bị cải thiện giả bằng cách bỏ UNKNOWN/unsupported sources không?**
54. **Có đánh giá từng repair sau khi source/target policy thay đổi không?**
55. **Có kiểm side effects của denied export (queue, vendor object, raw logs) không?**
56. **Có review actor/service migration credentials và revoke khi kết thúc không?**
57. **Có công bố remaining gaps và pending vendor/backup evidence trong signoff không?**
58. **Có phân biệt “source deleted”, “target absent”, “copy physically erased” không?**
59. **Có known limitations, reviewer, owner và next recheck date cho mọi PARTIAL/UNKNOWN không?**
60. **Có chứng minh migration không mở rộng data footprint ngoài purpose cần thiết không?**

## 42. Tổng kết

**Record reconciliation** trong migration là xác minh **logical identity, nội dung theo transformation contract, policy metadata, quyền truy cập, retention/deletion/hold và trạng thái bản sao** tại một **snapshot/watermark có căn cứ**. Nó không đơn thuần là so số hàng, chạy checksum hoặc đồng bộ mọi field từ source.

Một migration đúng có thể **giảm dữ liệu được chuyển**: bỏ field không còn purpose, dùng field projection, mask/tokenize contact, không copy deleted/expired records và giới hạn recipients. Vì vậy **expected omissions** cần phân biệt với **unexpected missing**, còn target extra/duplicate/wrong tenant phải được điều tra có quyền. Matching phải dựa **verified source + tenant namespace + stable identity**, không dựa fuzzy email/name và không tự merge các subjects nhạy cảm.

**Snapshot + CDC** phải kiểm ordering, watermarks, idempotency và replay. Đặc biệt, **tombstone/current deletion authority** phải ngăn delayed INSERT hoặc backup cũ làm sống lại dữ liệu đã bị xóa. Khi source và target khác schema, phải so **semantic equivalence under approved contract**; hash, HMAC và exact match chỉ là bằng chứng phụ, không thay kiểm **classification, purpose, ACL/DLP, retention và downstream copies**.

Với **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, migration thành công còn có nghĩa **không tạo kho dữ liệu phụ ở staging, logs, CI, search, SaaS/AI hoặc backup ngoài mục đích**. Reconciliation metadata phải tối thiểu, có **protected evidence refs, audit-of-audit, versioned findings, owner và per-copy disposition**. Chỉ sau **hard security/privacy gates và cutover signoff** mới có thể vận hành target; sau đó vẫn cần giám sát late data, restore và decommission source.

Một kết luận tốt không dừng ở “99,5% parity”. Nó nói rõ **số logical entities kỳ vọng, matched/missing/extra/duplicates, các intentional exclusions, mốc CDC, những lỗi classification/tenant/deletion, hành động sửa đã kiểm chứng và nguồn/bản sao chưa thể quan sát**. Khi thiếu bằng chứng, công bố **NO_DATA/PARTIAL/UNKNOWN với owner và hành động kế tiếp**. Không biến cutover success thành lời bảo đảm rằng mọi PII đã được xóa, mọi recipient an toàn hoặc không còn sai lệch ở ngoài phạm vi đánh giá.
