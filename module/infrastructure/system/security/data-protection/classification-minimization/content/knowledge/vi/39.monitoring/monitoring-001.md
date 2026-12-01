# Classification coverage

Trong chương **Monitoring** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Classification coverage** (mức độ bao phủ phân loại dữ liệu) là tập hợp các chỉ số, bằng chứng và quy trình giám sát cho biết **những tài sản/trường/bản sao dữ liệu nào trong phạm vi đã được xác định, gắn nhãn phân loại hợp lệ, được xác minh đủ mới và được áp các kiểm soát thích hợp**, đồng thời chỉ ra phần **chưa phát hiện, chưa phân loại, chưa chắc chắn, lỗi thời hoặc không thể quan sát**.

Mục tiêu của module là thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** xuyên suốt kiểm kê, gắn nhãn, xác định mục đích sử dụng, phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử. Vì vậy, coverage không phải một con số trang trí trên dashboard. Nó là **tín hiệu về mức độ hiểu biết và khả năng điều khiển vòng đời dữ liệu**: source database có nhãn nhưng API trả raw contact sang vendor, hay warehouse đã gắn nhãn nhưng backup/CI export chưa được kiểm kê, đều là những lỗ hổng mà tỷ lệ “100% datasets tagged” dễ che khuất.

Ví dụ: một đội báo cáo “100% bảng đã classified” vì cả 30 bảng chính đều có thuộc tính classification. Sau một thay đổi, event topic mới chứa recipientPhone không có nhãn, một S3 object chứa CSV khách hàng không thuộc data catalog và Log Analytics tự capture supportNote. Chỉ số 100% dựa trên 30 bảng **vẫn đúng về phép đếm cũ**, nhưng không phản ánh phạm vi thực tế. Hệ thống giám sát tốt phải nêu **denominator, nguồn inventory, đơn vị đếm, độ mới bằng chứng, độ tin cậy, kênh chưa quét và mối liên kết với enforcement**.

> **Nguyên tắc cốt lõi:** **“Có nhãn” khác “đã phân loại đúng”, “đã kiểm kê” khác “đã bao phủ”, và “đã phân loại” khác “kiểm soát truy cập/retention đang thực thi”.** Mỗi kết quả coverage phải trả lời được: **Trong phạm vi nào? Tại thời điểm nào? Theo chính sách phiên bản nào? Trên đơn vị đo nào? Có bao nhiêu nguồn Unknown/không quan sát được? Những bằng chứng nào xác nhận kết quả?**

Các tên field, data labels, dashboard, mã ví dụ, SLO, ngưỡng và retention references trong bài đều **minh họa**, không phải policy của một tổ chức hoặc yêu cầu pháp lý chung. Khi áp dụng thực tế cần lấy nguồn từ catalog, owners và các quy định có thẩm quyền.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa classification coverage theo **asset, dataset, table, column, field, record, object, document, event, API, copy và data flow**.
2. Phân biệt **inventory coverage, label assignment coverage, valid/verified classification coverage, field completeness, policy enforcement coverage và copy lifecycle coverage**.
3. Xây numerator/denominator đúng scope, **không làm mất UNKNOWN, unscanned, unreachable hoặc failed connectors**.
4. Hiểu vì sao **coverage theo số lượng** khác coverage **theo volume/sensitivity/risk/business criticality**, và tránh các chỉ số đánh lừa.
5. Xác định **nhãn trực tiếp, kế thừa, tự động, thủ công, bị override, hết hạn, thiếu nguồn và mâu thuẫn**.
6. Đánh giá các nhãn **C/I/A**, data obligations, mục đích, owner, retention và data lineage mà không gộp các chiều khác nhau.
7. Thiết kế inventory coverage cho **database, cloud object storage, SaaS, file share, logs, backups, CI/test, API, event bus, analytics và AI/RAG**.
8. Tính **coverage snapshot, freshness, scan lag, time-to-classify, unclassified exposure duration và unknown coverage**.
9. Thiết kế **SQL metrics, PromQL, JSON evidence, policy YAML, Java/Spring Boot aggregation** với định nghĩa đo rõ.
10. Xây **monitoring pipeline, alerting, incident triage, owner remediation và exception governance**.
11. Bảo vệ **metric labels, metadata, dashboard, exports và evidence** khỏi tự tạo thêm bản sao dữ liệu nhạy cảm.
12. Kiểm thử cả **false positives, false negatives, connector outage, schema drift, label inheritance, derived data và restore/replay**.

## 2. Classification coverage là gì và không phải gì?

**Classification coverage** theo nghĩa hẹp trả lời tỷ lệ đơn vị dữ liệu *đã biết* được gán một nhãn theo taxonomy. Theo nghĩa vận hành có ích, nó phải phân tách ít nhất **ba tầng**:

| Tầng | Câu hỏi | Không tự chứng minh |
|---|---|---|
| **Inventory/discovery coverage** | Bao nhiêu nguồn/tài sản nằm trong khả năng phát hiện và được scan? | Mọi dữ liệu trên thế giới đã được phát hiện |
| **Valid classification coverage** | Bao nhiêu đối tượng đủ điều kiện có nhãn hợp lệ, mới, có nguồn? | Nhãn chắc chắn phản ánh mọi nội dung thực |
| **Control application coverage** | Bao nhiêu đối tượng có policy bảo vệ phù hợp nhãn được áp và kiểm chứng? | Không còn leak qua mọi đường phụ |

### 2.1. Có nhãn không đồng nghĩa đúng nhãn

Một đối tượng được đánh PUBLIC mặc định có thể chứa contact, credentials hoặc free-text regulated data. Nếu báo “100% tagged” mà không xem độ tin cậy, ownership và review, metric có thể khuyến khích gắn nhãn tùy tiện.

### 2.2. Phạm vi là một phần của metric

“95% coverage” thiếu ý nghĩa nếu không biết đó là 95% databases, columns, files hay bytes; production hay nonprod; source hiện có hay cả retained copies; scan trong bao lâu và theo taxonomy phiên bản nào.

### 2.3. Monitoring không tự là enforcement

Một scanner có thể nhận diện object Restricted, nhưng nếu cloud ACL vẫn public thì data chưa được bảo vệ. Báo **classification status** và **effective control status** tách biệt, liên kết finding để xử lý.

### 2.4. Coverage phải hỗ trợ quyết định

Một dashboard tốt cho biết **đội nào có việc cần làm, mức độ khẩn cấp, dữ liệu có thể bị ảnh hưởng, độ chắc chắn của kết quả và đường xử lý**, không chỉ hiển thị phần trăm màu xanh.

## 3. Đơn vị đếm: asset, field, record, byte và flow

Cùng một hệ thống có thể có nhiều cách tính coverage, mỗi cách trả lời câu hỏi khác.

| Đơn vị | Ví dụ | Ưu điểm | Hạn chế |
|---|---|---|---|
| Source/system | PostgreSQL cluster, SaaS CRM | Nhìn connector và nền tảng | Một source có nhiều assets |
| Data asset | orders table, bucket, topic | Governance/catalog dễ | Chênh kích thước và rủi ro |
| Dataset/table | 30 tables | Dễ theo dõi vận hành | Bỏ qua columns mới/JSON |
| Field/column/path | recipientPhone, payload.contact | Phù hợp field-level control | Nested/unstructured khó |
| Record/object | Một file hoặc một bản ghi | Sát đối tượng xử lý | Cardinality lớn, chi phí |
| Bytes | Volume labeled/eligible bytes | Thấy exposure lớn | Raw bytes khác nhau về nhạy cảm |
| Row/event count | N records/events | Theo volume flow | Một record có fields khác nhau |
| Processing flow/edge | API → partner, event → warehouse | Phát hiện chuyển giao chưa review | Đòi lineage đáng tin |
| Copy/replica | Backup, export, DLQ, test snapshot | Lifecycle và duplication | Một data asset có nhiều copies |
| Access surface | Export endpoint, download link | Gắn classification với control | Không thay asset inventory |

### 3.1. Không trộn đơn vị trong một tỷ lệ

Không chia số *labeled fields* cho số *datasets*. Không so 2026 field coverage với 2025 asset coverage rồi gọi xu hướng tăng. Mỗi time series phải có metric contract và unit.

### 3.2. Một object lớn có thể nặng hơn nghìn files nhỏ

Một bucket CSV chứa hàng triệu khách có thể chỉ tính là một asset, trong khi hàng nghìn configuration files đều tagged. Asset-count coverage cao có thể che một exposure lớn.

### 3.3. Không mặc định byte-weighting là tốt nhất

Volume bytes bị ảnh hưởng bởi compression, backup replication, encoding và log growth. Với regulated secrets, một token trong file nhỏ có thể rủi ro hơn gigabytes data public. Dùng nhiều góc nhìn và risk tier, không một score duy nhất.

### 3.4. Dataset-level label có thể chưa đủ cho field access

Bảng orders được gắn Confidential nhưng consumer cần xuất masked status, raw phone và paymentRef theo quyền khác nhau. Coverage ở field/profile level giúp kiểm soát minimization tốt hơn.

## 4. Các trạng thái phân loại cần tách bạch

Một đơn vị dữ liệu không chỉ có “classified/unclassified”. Mô hình trạng thái vận hành gợi ý:

| Trạng thái | Ý nghĩa | Tác động lên coverage đáng tin |
|---|---|---|
| DISCOVERED | Được inventory nhận diện | Thuộc denominator nếu eligible |
| UNCLASSIFIED | Chưa có nhãn hợp lệ | Không vào valid numerator |
| UNKNOWN_CONTENT | Không biết dữ liệu bên trong | Không vào valid numerator |
| LABEL_PROPOSED | Detector/AI gợi ý nhãn | Chưa được duyệt nếu policy yêu cầu |
| LABEL_ASSIGNED | Có nhãn và provenance | Tính assignment, chưa chắc verified |
| INHERITED | Nhãn lấy từ parent/source | Xem inheritance policy/conflicts |
| VERIFIED | Được xác minh theo rule và freshness | Có thể vào valid numerator |
| CONFLICTED | Nhiều labels/contexts bất nhất | Cần review, không tự pass |
| STALE | Quá freshness threshold/scope thay | Không vào current valid numerator |
| INVALID | Nhãn ngoài taxonomy hoặc provenance sai | Không vào valid numerator |
| EXEMPT_APPROVED | Ngoại lệ có owner/scope/expiry | Báo riêng, không cộng là classified |
| UNREACHABLE | Scanner/connector không đọc được | Unknown coverage, không pass |
| PARTIAL_SCAN | Thiếu trang/path/nội dung | Ghi giới hạn, không full verified |
| DECOMMISSIONED | Không còn hoạt động nhưng có thể còn copies | Xác minh lifecycle trước loại |
| HELD | Có hold/disposition restriction | Không tự nói classification complete |

### 4.1. Unknown không giống Public

Một scanner không thấy pattern phone trong file không chứng minh file Public. Free text, images, encrypted documents, Unicode, encoded data và nội dung được tổ hợp có thể bị bỏ sót.

### 4.2. Expired label không nên tính ngang label mới

Khi field schema, owner, producer version, purpose hoặc source classification thay, nhãn inherited/manual cũ có thể không còn đáng tin. Báo labeled-at-some-time tách current-valid.

### 4.3. Exemption là kết quả quản trị, không lấp đầy numerator

Một object được loại khỏi yêu cầu scanning theo phê duyệt có thể vẫn thuộc inventory. Định nghĩa denominator và excluded scope có version; báo số excluded/expiry riêng, không bỏ âm thầm để coverage tăng.

## 5. Định nghĩa metric và hợp đồng chỉ số

Trước dashboard, mỗi chỉ số phải có:

- **Metric ID và version**: ví dụ CLASSIFICATION_VALID_FIELD_COVERAGE_V1.
- **Population**: toàn bộ *eligible fields* production thuộc approved inventory snapshot.
- **Đơn vị**: distinct fieldRef ở version/source đã định nghĩa.
- **Denominator**: số unique eligible fields, kể cả Unknown/unclassified/stale.
- **Numerator**: eligible fields có label hợp lệ, trusted provenance, đủ mới và review đúng mức.
- **Exclusions**: policy-supported, reason, owner, expiry; công bố riêng.
- **Snapshot time/freshness**: event-time, scan-time và watermark.
- **Taxonomy version**: label dictionary/C-I-A policy.
- **Coverage scope**: business units, environments, data stores và discovery sources.
- **Evidence**: scannerRef, classificationRef, lastVerifiedAt, policyRef.
- **Unknown/partial**: connector fail, unreadable, unobserved locations.
- **Result handling**: zero denominator → N/A, không tự coi 100%.
- **Quality constraints**: no duplicates, unique identities, maximum lag và exception rules.

### 5.1. Hai báo cáo cùng tên có thể không so sánh được

Nếu tuần trước coverage gồm 5 databases, tuần này thêm cloud drive, tỷ lệ có thể giảm dù thêm nhiều nhãn. Không kết luận đội “làm kém hơn” nếu denominator/scope thay; phải có scope delta.

### 5.2. Stable definitions trước incentives

Nếu đội bị chấm điểm bằng một con số, họ có thể gán PUBLIC hàng loạt hoặc loại dữ liệu chưa scan khỏi inventory. Dùng nhiều chỉ số, sampling QA, owner review và minh bạch unknown.

### 5.3. Snapshot vs event stream

Một event “LabelAssigned” chỉ chứng minh thao tác đã xảy ra. Tỷ lệ current coverage cần đối chiếu actual asset state, label validity và pending events; không tăng numerator vĩnh viễn theo event count.

## 6. Công thức coverage cốt lõi

Ký hiệu:

- \(U_t\): tập các đơn vị eligible được kiểm kê tại thời điểm \(t\), đã loại duplicate theo identity/version được duyệt.
- \(V_t\subseteq U_t\): các đơn vị có **classification valid theo metric contract**, provenance và freshness.
- \(A_t\subseteq U_t\): đơn vị *có nhãn được gán* dù chưa verify.
- \(E_t\subseteq U_t\): đơn vị có policy enforcement thực tế được xác minh cho các controls applicable.
- \(D_t\): tập nguồn/kết nối dự kiến phải discover/scan (không chỉ nguồn đã thành công).

Các tỷ lệ có thể biểu diễn:

\[
C_{\mathrm{assigned}}(t)=\frac{|A_t|}{|U_t|},\qquad
C_{\mathrm{valid}}(t)=\frac{|V_t|}{|U_t|}
\]

\[
C_{\mathrm{enforced}}(t)=\frac{|E_t|}{|U_t|}
\]

Để tránh gộp nhãn với control, có thể đo **enforced-among-valid** riêng:

\[
C_{\mathrm{enforced\mid valid}}(t)
=\frac{|E_t\cap V_t|}{|V_t|}
\]

Tất cả tỷ lệ chỉ xác định khi denominator lớn hơn 0. Khi denominator 0, trạng thái là **N/A với population size=0**, không phải đạt 100%.

### 6.1. Ví dụ số minh họa

Giả sử 100 fields đủ điều kiện trong inventory đã biết: 93 có nhãn, 82 nhãn còn hợp lệ và 65 có kiểm chứng control áp dụng phù hợp. Ta báo **assigned 93/100**, **valid 82/100**, **verified enforced 65/100**. Không gộp thành “93% data protection complete”. Nếu 65 nằm trong 82, enforced-among-valid=65/82.

### 6.2. Một tỷ lệ không thay thế source coverage

Nếu 20 SaaS apps chưa hề được scan, 100 fields đã biết chỉ là population của những nguồn quan sát được. Cần báo discovery/connector coverage và unknown location, không tuyên bố “82% toàn hệ thống” khi không biết thực tế denominator.

### 6.3. Tỷ lệ có thể đi xuống khi quản trị tốt hơn

Khi quét thêm kho dữ liệu mới, denominator tăng mạnh; percentage giảm tạm thời trong khi discovery thật sự cải thiện. Thể hiện scope delta và số newly discovered unclassified, không ép metric chỉ tăng.

## 7. Denominator: vấn đề quan trọng hơn phép chia

### 7.1. Denominator không phải “những thứ scanner trả về”

Nếu scanner bỏ sót source vì thiếu quyền, quota, API pagination hoặc encryption, việc chỉ dùng scan results làm denominator sẽ thổi phồng coverage. Thêm planned source inventory, scan health và unreachable counts.

### 7.2. Eligible theo policy, không theo khả năng thao tác

Một dữ liệu Restricted không thể quét vì vendor API không hỗ trợ vẫn là rủi ro chưa bao phủ, không tự biến thành “out of scope”. Nếu cần exclusion có thẩm quyền, giữ số riêng và lý do.

### 7.3. Định danh và deduplication

Một asset có nhiều URI/aliases, object versions hoặc mirrored topics. Chọn identity như sourceRef+assetRef+versionRef đúng use case; giải thích vì sao copies được đếm riêng hay aggregate. Không double count nếu metric đo logical source fields nhưng cũng không ẩn physical copies trong lifecycle metric.

### 7.4. Deleted vs retained

Một source record bị xóa có thể vẫn còn backup, snapshot hoặc exported CSV. Không loại khỏi coverage của retained copies khi bản sao còn hiện diện; xem lifecycle status và verified disposition.

### 7.5. Ephemeral assets

Temporary tables, CI artifacts, debug exports, staging workspaces và short-lived buckets vẫn có thể nhận dữ liệu nhạy cảm. Chọn discovery cadence/ephemeral tagging và time-weighted exposure để chúng không biến mất giữa hai scans.

## 8. Asset-level và field-level coverage

Một bảng có nhãn Confidential vẫn có thể có column mới paymentCredential chưa được review. Một JSON column có nested paths cũng cần xử lý theo data contract.

### 8.1. Asset-level dễ khởi đầu

Có thể tính số tables/buckets/topics có classification label valid. Hữu ích cho governance ownership, nhưng không nói tất cả field paths được hiểu.

### 8.2. Field-level có giá trị cho minimization

Cho mỗi output field, xác định label, meaning, purpose, raw/masked representation và allowed audience. Rà nguồn của field (physical column, JSON path, computed field, free text) và applicable controls.

### 8.3. Derived/computed fields

Một computed riskScore có thể không chứa raw phone nhưng vẫn là dữ liệu nhạy cảm vì suy luận về cá nhân. Không tự hạ nhãn do nó là output của phép tính/ML.

### 8.4. Structural field vs dynamic keys

Một Map<String,Object> hoặc arbitraryAttributes có thể nhận fields mới runtime. Nếu không xác định được key universe, classification coverage của declared schema không bao phủ actual payload. Có schema validation và UNKNOWN_UNREVIEWED_FIELDS.

### 8.5. API/consumer-specific views

Một source field Confidential có thể biến thành maskedPhone cho support, aggregateCount cho BI và raw contact cho partner được phê duyệt. Phân biệt **source label** và **output representation classification**; lưu lineage/transformation evidence.

## 9. Classification dimensions: C/I/A không phải một chiều

### 9.1. Confidentiality

Tác động khi truy cập/tiết lộ trái quyền. Ví dụ raw phone/contact, access token, internal financial report. Coverage cần xem field share paths và label confidentiality, nhưng không thay access control audit.

### 9.2. Integrity

Tác động nếu dữ liệu bị sửa sai, giả mạo hoặc stale. PaymentStatus có thể ít PII hơn supportNote nhưng integrity critical. Monitoring phải phát hiện data contract/validation và authorization của UPDATE/PUBLISH.

### 9.3. Availability

Tác động nếu data/key/backup không còn sẵn. Delete permission và KMS key access có thể high availability impact. Không xóa mọi backup hoặc hold data tùy tiện để cải thiện coverage.

### 9.4. Obligation tags

Data residency, purpose, recipient restrictions, retention schedule, hold, rights requests và contract conditions không tự suy ra từ nhãn Confidential. Nên đo **obligation metadata completeness** riêng với label coverage.

### 9.5. Unknown từng chiều

Có thể biết C=Confidential nhưng I/A=Unknown. Nếu metric chỉ yêu cầu C có nhãn, hãy gọi rõ “Confidentiality label coverage”, không nói “full C/I/A coverage”.

## 10. Sources of classification và provenance

Nhãn có thể đến từ:

- Data owner/steward xác minh thủ công.
- Schema/column metadata và field registry.
- Policy-based rules (ví dụ tên field + source lineage + trusted owner).
- Content inspection, DLP/regex/checksums.
- Exact data match/fingerprint/structured detector.
- ML classifier hoặc semantic analysis.
- Label inheritance từ source/parent/record.
- External producer-provided labels.
- Contract annotation trong OpenAPI/AsyncAPI/Proto.
- Consumer discovery và runtime schema observation.
- Incident/security finding dẫn đến override.

### 10.1. Trọng số tin cậy không chỉ dựa vào tên engine

Một ML classifier có confidence=0.98 không tự chứng minh class đúng trên distribution mới. Một regex phone có false positives/negatives. Trusted manual override cũng có thể stale. Nên lưu evidence type, coverage và verification process.

### 10.2. Manual override có governance

Nếu user đổi Restricted → Public để chia sẻ, phải cần authority, justification, scope, expiry hoặc re-review theo policy. Đừng đếm nhãn override như verified chỉ vì nó có timestamp mới.

### 10.3. Provenance bảo vệ chống nhãn giả

Không tin client gửi "classification":"PUBLIC" trong JSON làm authority. Bên kiểm soát phải resolve approved label policy từ catalog/data owner và validate producer identity.

### 10.4. Fallback khi classifier không chắc

Một detector không nhận diện được nội dung encrypted/scanned document là UnknownContent, không phải Public. Đưa vào manual review hoặc conservative controls tùy rủi ro.

## 11. Label inheritance và coverage giả tạo

Một thư mục/folder/bucket có nhãn Confidential có thể khiến 100.000 objects “được gán nhãn” theo inheritance. Điều này hữu ích nhưng không đồng nghĩa kiểm từng file.

### 11.1. Nhãn kế thừa dùng được khi nào?

Cần inheritance rule/version, source parent, freshness, owner, policy đối với child overrides và khả năng detect exceptions. Với nested objects hoặc derived views, parent label có thể là bảo vệ conservative nhưng không đủ field semantics.

### 11.2. Inheritance bị phá vỡ ở đâu?

- Copy file sang bucket không giữ tags.
- Convert PDF sang text index không giữ metadata.
- ETL tạo derived dataset với new columns/joins.
- Event mapping bỏ classification header.
- Backup snapshot giữ dữ liệu nhưng không giữ current label mapping.
- Client tải CSV và tạo local copy không được quản lý.
- RAG ingestion tạo chunks/embeddings thiếu ACL/label.
- Restore object version cũ sau khi taxonomy thay.

### 11.3. Báo inherited riêng

Một dashboard có thể tách DIRECT_VERIFIED, INHERITED_VALID, AUTO_PROPOSED, STALE, UNKNOWN. Nếu tất cả inherited được tính là valid, chứng minh policy cho phép và theo dõi inherited-rule drift, không giấu loại evidence.

### 11.4. Khi source bị nâng nhãn

Nếu source Internal → Restricted, downstream copies cần lineage reconciliation. Một bảng copied raw data còn nhãn Internal là classification drift; monitoring phải phát hiện và báo breach window.

## 12. Sơ đồ giám sát coverage theo lớp

~~~mermaid
flowchart LR
    A["Approved source inventory / owners"] --> B["Discovery connectors"]
    B --> C["Asset + field snapshot"]
    D["Trusted label/obligation registry"] --> E["Classification validation"]
    C --> E
    F["Source lineage + copy inventory"] --> E
    E --> G["Coverage fact table + quality flags"]
    H["Connector health, scan watermark"] --> G
    I["Runtime policy/enforcement evidence"] --> G
    G --> J["Metrics: discovered / assigned / valid / verified"]
    G --> K["Findings and owner remediation"]
    J --> L["Scoped dashboards and alerts"]
    K --> M["Approve, classify, repair, re-scan"]
    M --> B
~~~

### 12.1. Snapshot có phiên bản

Không tính một asset vừa bị xóa khỏi catalog như chưa từng tồn tại. Lưu snapshotAt, sourceVersion, taxonomyVersion và scope để so xu hướng và hỗ trợ audit.

### 12.2. Health signal tách data signal

Nếu connector mất quyền scan, số asset có nhãn có thể đứng yên hoặc biến mất. Alert “scanner unreachable” khác alert “data classification drift”, nhưng cả hai đều ảnh hưởng coverage confidence.

### 12.3. Không nạp raw business data vào metric store

Dashboard coverage cần stable opaque refs, labels và counts; không cần copy phone, address, supportNote hay file contents vào hệ thống metrics. Content inspection nên có boundary an toàn riêng.

## 13. Discovery coverage: thấy những gì và chưa thấy những gì

Coverage classification đáng tin bắt đầu từ **inventory của những nơi có thể chứa dữ liệu**. Một scanner chỉ biết các nguồn nó được cấp cấu hình; ngoài đó có thể tồn tại SaaS app, bản xuất file, local downloads hoặc test artifact.

### 13.1. Planned sources vs discovered assets

Định nghĩa danh sách nguồn cần quét \(D_t\), gồm accounts/projects, database instances, storage buckets, SaaS apps, drives, message topics, analytics stores, test environments và approved external recipients. Với mỗi source, lưu connector state, permissions, last successful scan và loại tài sản có thể được phát hiện.

### 13.2. Coverage connector không là coverage data

Nếu 9/10 connectors healthy, không thể suy “90% assets được quét” vì connector thứ 10 có thể chứa phần lớn dữ liệu Restricted. Báo hai số: **healthy connectors / planned connectors** và **eligible assets observed / expected assets** khi expected asset inventory có nguồn đáng tin.

### 13.3. Unmanaged/shadow sources

Một bucket không thuộc registry hoặc SaaS app được nhân viên tự kết nối có thể không xuất hiện trong catalog. Dùng infrastructure inventories, cloud account discovery, network/egress observations, procurement/SSO/OAuth lists và security review để tìm gap, nhưng không khẳng định đã phát hiện toàn bộ shadow data.

### 13.4. Không dùng phép đếm “không lỗi” thay scan success

API trả HTTP 200 với trang đầu nhưng pagination token bị bỏ, hoặc scanner chỉ đọc object metadata không đọc nội dung, phải là PARTIAL. Ghi exact coverage capabilities: metadata-only, content-sampled, content-full, field-scanned, ACL-scanned.

### 13.5. Nguồn không có quyền quan sát

Nếu connector bị 403, API quota exhausted, key decryption denied hoặc vendor không expose local file permissions, **không loại source khỏi denominator âm thầm**. Tạo coverage gap, owner và next action.

## 14. Coverage theo loại kho dữ liệu

| Nguồn | Đối tượng nên đếm | Bẫy riêng |
|---|---|---|
| Relational DB | Table, column, JSON path, view | SELECT * trong exports, derived views |
| NoSQL/document DB | Collection, document shape/path | Dynamic schema, sparse fields |
| Object storage | Bucket, object/version/prefix | Prefix tags không phản ánh mọi object |
| File share/cloud drive | Folder, file, link/copy | Sharing/link scope, local downloads |
| SaaS CRM/ticketing | Object type/field/export | API thiếu access vào unstructured attachments |
| Data warehouse/BI | Dataset, columns, materializations | Joins, inferred data, query results |
| Message broker | Topic, schema version, event payload paths | Multiple consumers, DLQ/replay |
| API/gRPC/GraphQL | Operations, response/request fields | Actual runtime payload khác schema |
| Logs/traces/metrics | Event schema, attributes, destinations | Raw request body, dynamic labels |
| Backups/snapshots | Snapshot/copy/restore capability | Không giữ metadata label hiện hành |
| CI/test/developer | Fixture, ephemeral DB, artifacts | Short lifetime, shadow copies |
| Search/vector/RAG | Index, chunk, embedding, source lineage | ACL lost, derived content inference |
| ML training/features | Dataset/feature/prompt/eval | Label reuse, vendor/model copies |
| Mobile/browser cache | Managed offline copy classes | Unmanaged device khó kiểm chứng |
| External partner | Recipient dataset/copy ref | Reported deletion khác verified |

### 14.1. Không thống nhất một unit giả tạo

Một bucket với một triệu objects không giống một column. Metric tổng có thể là executive view nhưng phải có drilldown theo sourceType, riskTier và unit. Không trộn bytes và count.

### 14.2. Theo dõi unknown schema paths

JSONB/Map, GraphQL dynamic fields, proto unknown fields, arbitrary log attributes và event payload extensions là những chỗ “schema declared” chưa bao phủ actual data. Runtime drift detector cần flag ngoài contract.

### 14.3. Bản sao có thể thay audience

Một database chỉ có data engineers đọc nhưng CSV export đi tới partner, hoặc event topic được mirror sang analytics, làm thay đổi receiver. Classification coverage không tự kiểm nhận thức của recipient; dùng downstream propagation + sharing coverage metric riêng.

## 15. Unstructured content: email, file, image, note, chat

Unstructured data là nguồn classification gaps lớn vì schema chỉ có một trường như bodyText, notes hoặc attachmentBlob, trong khi nội dung có thể chứa nhiều loại dữ liệu.

### 15.1. Classification ở document level

Một email file được scan thấy số tài khoản có thể cần nhãn Restricted, nhưng detector không đọc attachments hoặc images embedded. Ghi scan modality, coverage và confidence, không báo “document verified” khi chỉ xem subject line.

### 15.2. OCR và media

PDF scan, screenshots và images có thể chứa contact, ID documents, QR codes hoặc secrets. Nếu tool chỉ đọc text-layer, report content capability text_only, image_unscanned. OCR có false negatives, formats unsupported và chi phí; không quét vô hạn không có purpose.

### 15.3. Free-text note

supportNote có thể chứa thông tin sức khỏe, credentials hoặc dữ liệu khách khác. Không gán Public chỉ vì cột tên “note” hoặc regex không phát hiện. Có policy conservative, safe manual review và data minimization ở collection.

### 15.4. Encrypted archives/unsupported files

Scanner không giải mã được encrypted ZIP không làm content an toàn. Record UNREADABLE_WITH_POLICY, cần source owner và compensating controls, không tự bỏ khỏi scope.

### 15.5. Precision/recall và manual QA

Một DLP rule đánh phone dựa regex có thể match order number (false positive), và bỏ sót unusual formats (false negative). Coverage số lượng không nói classification accuracy; đo **labeled correctness** và **missed sensitive fields** trên mẫu có nguồn kiểm chứng.

### 15.6. Sampling không đánh đồng full inspection

Nếu chỉ scan 5% documents, có thể ước tính prevalence với phương pháp sampling phù hợp, nhưng không gắn “verified” cho 95% không quét. Lưu sampling frame, inclusion probability và confidence/limitations.

## 16. Classification coverage cho API data contract

Một API có thể khai schema đầy đủ nhưng runtime serializer trả thêm fields. Do đó kiểm ba tập:

1. **Declared fields** trong OpenAPI/JSON Schema/gRPC/GraphQL.
2. **Observed fields** ở runtime synthetic/prod-like traffic được phê duyệt.
3. **Approved field profiles** theo purpose, recipient và action.

### 16.1. Coverage cho output projection

Với mỗi endpoint/operation, fieldRef hợp đồng phải map tới trusted source label hoặc approved derivation, cùng allowed representation (raw/masked/aggregate/omitted). Unknown output fields là finding dù HTTP response thành công.

### 16.2. Input cũng cần phân loại

Một request có unknown free-text field hoặc GraphQL mutation cho overposting có thể thu data không cần. Tách request field classification coverage với response egress coverage.

### 16.3. Client-selected fields không tự tăng quyền

GraphQL query chỉ trả status ở test mẫu không chứng minh rawPhone field không thể được yêu cầu bởi client khác. Kiểm schema paths và field resolver authorization, không chỉ screenshot frontend.

### 16.4. Errors và debug endpoints

API error response, stack traces, development endpoint và query filter/sort có thể tiết lộ giá trị Restricted dù success schema đã có nhãn. Monitoring coverage nên có operation/error-path inventory.

### 16.5. Versioning thay đổi denominator

Thêm optional field là wire-compatible nhưng nếu field chứa PII và đã phát tới consumers cũ, privacy scope thay. Có alert khi field mới không có classification/purpose/recipient review.

## 17. Messaging và sự kiện: coverage theo schema version

Một broker topic có thể chứa nhiều phiên bản event trong cùng retention window; một schema registry “latest fully labeled” không tự bao phủ messages lịch sử.

### 17.1. Các đơn vị nên đo

- TopicRef + environment + tenant compartment.
- EventType + schemaVersion.
- Payload field paths + nested fields.
- Message header/key classifications.
- Consumer applications và mirror destinations.
- Outbox/DLQ/archive copies.
- Replay and retention policy version.

### 17.2. Event key cũng có thể là PII

Phone/email làm partition key có thể đi vào broker metrics/logs và bị nhiều consumer nhìn thấy. Classification coverage phải kiểm key/headers, không chỉ JSON body.

### 17.3. Producer vs consumer contract

Producer thêm field rawContact không mặc nhiên consumer analytics được nhận. Một topic có subscribed consumer chưa được review là **recipient coverage gap** dù event labels đủ.

### 17.4. DLQ/replay và stale labels

DLQ có thể chứa v1 events với fields đã cấm ở v3. Khi replay, cần current classification, deletion/correction tombstones và consumer permission checks, không tự lấy old labels để bypass policy.

### 17.5. Do not use event count as data asset count

Một triệu messages cùng eventType không tương đương một triệu unique schemas. Khi đo volume exposure, có thể đếm events/bytes riêng; khi đo field schema coverage, đếm unique eventType/version/path.

## 18. Logs, telemetry và CI artifacts: các vùng ngoài catalog truyền thống

### 18.1. Logger có thể tự tạo data asset

Một Spring controller log.info("request={}", dto) có thể copy raw phone sang stdout, sidecar và SIEM. API database đã classified không có nghĩa log event đã được phân loại và minimization.

### 18.2. APM attributes và baggage

Traces có thể chứa URL query, DB bind values, exception messages, AI prompts, tenantRef hoặc HTTP headers. Theo dõi instrumentation profiles, allowed structured fields, unreviewed attributes và vendors.

### 18.3. Metrics label cardinality

Nếu metric labels dùng customerEmail/orderRef, observability backend thành index có thể liên kết tới cá nhân. Đếm/suppress unapproved labels, không đưa chính giá trị raw vào dashboard để giải thích finding.

### 18.4. Dev/test artifact discovery

CI screenshot, HTTP fixture, build trace, heap dump, test DB snapshot và copied file trong remote dev workspace có thể giữ production-like data. Đưa chúng vào source inventory với type/lifetime/owner dù chúng có vòng đời ngắn.

### 18.5. Log retention và classification

Một log đã được gắn “Internal” có thể có raw JWT hoặc supportNote sau một feature change. Có synthetic canary tests, schema allowlist, scanning và review label policy; không xem một nhãn stream là proof mọi events đều sạch.

## 19. Backup, archives và versioned objects

### 19.1. Retained copies khác logical source

Một source table đã gắn nhãn nhưng backup snapshot không có mapping tới current classification/retention/hold thì **copy coverage chưa đủ**. Cần snapshotRef, sourceVersion/lineage, classificationRef, owner và access scope.

### 19.2. Immutable backup

Một backup giữ theo approved policy có thể không sửa/xóa chọn lọc ngay. Coverage monitoring phải biết label, retention expiry, hold, restores và privileged access, nhưng không tự phá recovery vì muốn “100% cleanup”.

### 19.3. Object versions

Một object current version được quét Public không chứng minh phiên bản cũ chứa raw contacts đã bị xóa. Với object versioning, định nghĩa unit và lifecycle per version; không chỉ scan latest object metadata.

### 19.4. Snapshot security mismatch

Restore production backup vào staging có thể mất IAM/RLS rules. Classification label phải được propagate và current authorization/tombstone gates chạy trước khi dữ liệu được serve.

### 19.5. Deletion không bằng classification complete

Một record đã xử lý xóa ở source có thể còn ở retained backups/outbox. Theo dõi disposition coverage riêng: bao nhiêu known copies có outcome VERIFIED/PENDING/HELD/UNKNOWN.

## 20. Data lineage và propagation coverage

Một label tốt ở source chỉ phát huy giá trị khi transformations/recipients áp chính sách tương ứng.

### 20.1. Một flow edge phải có gì?

sourceRef, destinationRef, fieldMapping, transformationRef, producerVersion, consumer owner, purpose, classificationPropagationRule và observedAt. Với external partner, cần recipient contract/scope và copy tracking.

### 20.2. Định nghĩa edge coverage

Cho tập edges eligible \(L_t\), đặt \(P_t\subseteq L_t\) là edges có source/destination classification mapping hợp lệ và current policy review:

\[
C_{\mathrm{lineage}}(t) = \frac{|P_t|}{|L_t|}
\]

Nếu lineage graph không phát hiện edges tới unmanaged SaaS, đây là **coverage trong observed graph**, không phải proof không có shadow flows.

### 20.3. Source and sink mismatch

Nếu source Restricted mà destination Internal, có thể có conflict. Nhưng classification không phải lúc nào cũng giữ nguyên: approved aggregation/redaction/declassification có thể thay sensitivity. Kiểm transformation evidence, inference risk và approver thay vì chỉ so string labels.

### 20.4. Mất metadata trong ETL

CSV export, JSON reshape, Protobuf conversion, Parquet transformation hoặc BI materialization có thể bỏ classification tags. Monitor source-to-sink label attachment, output columns/paths mới và unknown derived datasets.

### 20.5. Label propagation không tự đủ để protect

Một sink có Restricted tag nhưng viewer role cho toàn tổ chức đọc raw export vẫn rủi ro. Ràng buộc label coverage với applicable control evidence (RBAC/ABAC, masking, DLP, encryption, retention) nhưng không cộng chung thành “one number”.

## 21. Freshness: nhãn có còn đáng tin hôm nay?

Một nhãn được xác minh năm trước có thể vẫn chính xác với immutable content, nhưng nhãn một dynamic table được update hàng ngày có thể stale sau vài giờ. Không áp một TTL giống nhau cho tất cả data.

### 21.1. Những timestamp cần phân biệt

- discoveredAt: tài sản lần đầu được phát hiện.
- lastObservedAt: snapshot/metadata gần nhất.
- lastContentScannedAt: lần inspect nội dung thành công.
- labelAssignedAt: lần gắn nhãn.
- labelVerifiedAt: lần quyết định classification được kiểm.
- sourceSchemaChangedAt: thay schema/payload version.
- policyTaxonomyVersion: version được dùng đánh giá.
- lastEnforcementObservedAt: bằng chứng control hiện hành.
- connectorLastHealthyAt: quét từ source có còn đáng tin.
- retentionDecisionAt: lần rà lifecycle/hold nếu applicable.

### 21.2. Invalidation triggers

Một nhãn có thể cần reclassification khi new column, source content changed, new data purpose, external recipient, transformed dataset, upgraded detector, new policy version hoặc incident. Không chờ TTL nếu có explicit invalidation event.

### 21.3. Metric stale fraction

Định nghĩa:

\[
C_{\mathrm{stale}}(t)
=\frac{|\{u\in U_t : \mathrm{labelStale}(u,t)\}|}{|U_t|}
\]

Tách stale do time policy và stale do structural/source change. Nếu item chưa từng có label, nó là unclassified thay vì stale label.

### 21.4. Scan lag không là processing lag

Content scan có thể thành công hôm qua nhưng asset mới được tạo sau đó. Đo discovery delay, classification lag và event ingestion delay riêng để xác định root cause.

## 22. Time-to-classify và exposure window

Coverage theo snapshot không cho biết **mất bao lâu** trước khi dữ liệu mới được phân loại. Một Restricted export tồn tại 10 giờ rồi bị xóa giữa hai lần scan có thể không xuất hiện trong snapshot hằng ngày.

### 22.1. Time-to-classify

Với asset mới, lấy chênh lệch từ first eligible observed/discovered timestamp đến **first valid verified label**, có thể giới hạn theo policy. Báo p50/p95/p99, % within target và unresolved age. Không dùng createdAt nếu nguồn không ghi tin cậy.

### 22.2. Time spent unknown

\[
T_{\mathrm{unknown},u}
=\max(0, t_{\mathrm{resolved}}-t_{\mathrm{first\_seen}})
\]

Với item chưa resolved, đo current age thay vì loại khỏi metric. Có thể dùng duration/risk weight để ưu tiên khắc phục.

### 22.3. Exposure time không đồng nghĩa classification lag

Một unclassified public bucket có nguy cơ hiện tại khác một internal test table locked down. Cần correlate actual access/sharing controls, không khẳng định mọi Unknown từng bị lộ.

### 22.4. Ephemeral source monitoring

Cloud event logs, object-create notifications, CI artifact registry và batch scans kết hợp giúp bắt short-lived assets. Không chắc full coverage nếu event delivery có loss hoặc account không được kết nối.

## 23. Confidence, evidence và sampling QA

### 23.1. Hai câu hỏi độc lập

**Confidence của classifier**: khả năng detector đúng với một finding theo model assumption. **Confidence của coverage evidence**: liệu ta đã quan sát đúng toàn field/content/versions trong scope bằng nguồn đáng tin và đúng thời điểm hay chưa.

### 23.2. Evidence levels minh họa

| Level | Ví dụ | Có thể kết luận |
|---|---|---|
| CATALOG_ONLY | Catalog nói asset Confidential | Metadata declared |
| SOURCE_TAG_CONFIRMED | Provider tag readback | Label tồn tại tại source |
| RULE_CLASSIFIED | Approved rule với trusted lineage | Rule output có evidence |
| CONTENT_SAMPLED | Một mẫu có scan | Chỉ sampled subset inspected |
| CONTENT_FULL_SCOPE | Content/field scan trong scope | Inspected scope, không tuyệt đối |
| OWNER_VERIFIED | Data owner review content/rule | Approved decision trong scope |
| RUNTIME_FIELD_VERIFIED | Actual output schema fields checked | Path/version được test |
| ENFORCEMENT_VERIFIED | Access/masking/DLP checks | Control works trong tested context |
| PARTIAL_OR_UNKNOWN | 403, unsupported, timeout | Không kết luận sạch |

### 23.3. False positives/negatives và gold set

Một human-reviewed gold set với approved synthetic/de-identified examples giúp đo precision, recall theo data categories; tránh đưa raw PII làm benchmark công khai. Nếu dataset thay đổi, performance có thể drift.

### 23.4. Đừng nhầm confidence với probability calibrated

Một model output 0.9 không nhất thiết nghĩa là 90% đúng. Nếu dùng ngưỡng để auto approve, cần calibration, validation và cost of false-negative theo risk tiers.

### 23.5. Unknown phải có đường giải quyết

Unscannable PDF, encrypted archive, vendor API gap hoặc missing owner phải tạo finding với status, priority, owner và next review, không gắn nhãn tự động để tăng coverage.

## 24. Risk-weighted coverage và những cạm bẫy

Nếu mọi asset cùng trọng số, hàng nghìn file Public có thể che 1 dataset Restricted. Dùng risk-tier views và weights có governance.

### 24.1. Công thức minh họa

Cho mỗi đơn vị \(u\in U_t\) trọng số \(w_u>0\) theo risk policy được duyệt:

\[
C_{\mathrm{risk\ weighted}}(t)
=\frac{\sum_{u\in V_t}w_u}{\sum_{u\in U_t}w_u}
\]

Ví dụ risk tiers minh họa LOW=1, MODERATE=3, HIGH=10. Đây không phải thang pháp lý hoặc mức độ chính xác tuyệt đối; có thể gây gaming nếu weights không có owner.

### 24.2. Không bỏ raw HIGH risk để cải thiện tỷ lệ

Một metric 99% overall nhưng 0% Restricted fields là cảnh báo nghiêm trọng. Dashboard hiển thị per-tier numerator/denominator và unknown, không chỉ weighted composite.

### 24.3. Trọng số từ nhãn Unknown?

Nếu risk tier chỉ được biết sau classification, Unknown dễ bị mặc định LOW và metric đẹp giả. Dùng conservative prior/context-based risk hoặc unknown risk bucket riêng, có owner review.

### 24.4. Volume và risk đều cần bối cảnh

Dùng số records/bytes khi có inventory đủ và mục đích được phép; không đếm raw PII contents trong metric labels. Một token credential có exposure cao dù volume nhỏ, nên có top high-impact findings.

### 24.5. Không so sánh weights khác policy version

Khi risk weighting đổi, time series có thể nhảy mà không có actual classification change. Ghi policyVersion và rebaseline lịch sử nếu muốn so trends.

## 25. PostgreSQL: dữ liệu nền cho classification coverage

Để báo cáo lặp lại được, nên tạo **snapshot fact table** ở độ hạt thống nhất, bảng health theo source và bảng findings. DDL dưới đây là ví dụ học tập, không phải schema production. Production cần tenant-aware access, đúng identity/deduplication, indexes/partitioning, event ordering, retention và policy approvals.

~~~sql
CREATE TABLE classification_scope_sources (
    snapshot_ref             TEXT NOT NULL,
    source_ref               TEXT NOT NULL,
    environment_ref          TEXT NOT NULL,
    source_type              TEXT NOT NULL,
    owner_ref                TEXT,
    planned_in_scope         BOOLEAN NOT NULL,
    expected_scan_mode       TEXT NOT NULL,
    observed_scan_mode       TEXT,
    connector_state          TEXT NOT NULL,
    expected_asset_count     BIGINT,
    observed_asset_count     BIGINT,
    last_successful_scan_at  TIMESTAMPTZ,
    snapshot_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_ref, source_ref)
);

CREATE TABLE classification_coverage_facts (
    snapshot_ref             TEXT NOT NULL,
    unit_ref                 TEXT NOT NULL,
    source_ref               TEXT NOT NULL,
    environment_ref          TEXT NOT NULL,
    unit_kind                TEXT NOT NULL,
    risk_tier                TEXT NOT NULL,
    eligible                 BOOLEAN NOT NULL,
    label_ref                TEXT,
    classification_state     TEXT NOT NULL,
    label_provenance_ref     TEXT,
    evidence_ref             TEXT,
    taxonomy_version_ref    TEXT,
    last_observed_at         TIMESTAMPTZ,
    last_verified_at         TIMESTAMPTZ,
    weight_value             NUMERIC(12,3) NOT NULL DEFAULT 1,
    snapshot_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_ref, unit_ref),
    FOREIGN KEY (snapshot_ref, source_ref)
      REFERENCES classification_scope_sources(snapshot_ref, source_ref),
    CHECK (weight_value > 0)
);

CREATE TABLE classification_coverage_findings (
    finding_ref              TEXT PRIMARY KEY,
    snapshot_ref             TEXT NOT NULL,
    unit_ref                 TEXT,
    source_ref               TEXT NOT NULL,
    finding_category         TEXT NOT NULL,
    severity_tier            TEXT NOT NULL,
    owner_ref                TEXT,
    workflow_state           TEXT NOT NULL,
    first_detected_at        TIMESTAMPTZ NOT NULL,
    last_observed_at         TIMESTAMPTZ NOT NULL,
    next_action_due_at       TIMESTAMPTZ,
    evidence_ref             TEXT
);
~~~

### 25.1. snapshot_ref và unit_ref là references được kiểm soát

Không dùng customer email, phone, full object path chứa PII hoặc raw file name làm key metric. Khi cần drill-down, chỉ người có quyền mới tra mapping trong catalog được bảo vệ.

### 25.2. expected_asset_count có thể unknown

Không tự điền 0 khi connector không có khả năng ước tính. NULL biểu thị Unknown; việc nguồn planned nhưng chưa scan thành công phải hiển thị riêng thay vì dùng observed_asset_count làm expected.

### 25.3. Một row cho một unit trong một snapshot

Unique (snapshot_ref,unit_ref) giúp tránh double count do scanner retry. Nếu cùng một logical unit có physical copies, xác định canonical identity và copy dimension rõ trong metric contract.

### 25.4. label_ref NULL và classification_state

Không bắt một object chưa được phân loại phải có label. Chỉ state valid đã verify, taxonomy đúng, freshness hợp lệ mới vào numerator theo query; không cho "PUBLIC" giả thay NULL để thoát cảnh báo.

### 25.5. Bảo vệ inventory database

Một schema/table/topic name, tenantRef hoặc ownerRef cũng có thể nhạy cảm. Cần RBAC/ABAC, audit/export controls, retention theo evidence family và không copy raw content vào bảng coverage.

## 26. SQL: valid field coverage theo snapshot

Giả sử nguồn đã nhập facts cho toàn bộ **fields phát hiện được** trong snapshot, mỗi field thuộc eligible scope và có classification_state do trusted evaluator chuẩn hóa. Truy vấn minh họa:

~~~sql
WITH eligible AS (
    SELECT
        f.unit_ref,
        f.classification_state,
        f.last_verified_at,
        f.taxonomy_version_ref,
        f.risk_tier
    FROM classification_coverage_facts f
    WHERE f.snapshot_ref = :snapshot_ref
      AND f.environment_ref = 'production'
      AND f.unit_kind = 'field'
      AND f.eligible = TRUE
),
summary AS (
    SELECT
        risk_tier,
        COUNT(*) AS eligible_count,
        COUNT(*) FILTER (
          WHERE classification_state = 'VERIFIED'
            AND last_verified_at IS NOT NULL
            AND last_verified_at >= :freshness_cutoff
            AND taxonomy_version_ref = :current_taxonomy_version
        ) AS valid_count,
        COUNT(*) FILTER (
          WHERE classification_state IN (
            'UNCLASSIFIED',
            'UNKNOWN_CONTENT',
            'UNREACHABLE',
            'PARTIAL_SCAN',
            'CONFLICTED',
            'STALE',
            'INVALID'
          )
        ) AS unresolved_count
    FROM eligible
    GROUP BY risk_tier
)
SELECT
    risk_tier,
    eligible_count,
    valid_count,
    unresolved_count,
    ROUND(
      100.0 * valid_count / NULLIF(eligible_count, 0),
      2
    ) AS valid_coverage_pct
FROM summary
ORDER BY risk_tier;
~~~

### 26.1. Tại sao chỉ đếm state VERIFIED?

Bởi metric này tuyên bố **valid verified**. Nếu muốn "assigned label coverage", query state khác và đặt tên khác. Một inherited label có thể vào VERIFIED khi đã qua rule/freshness kiểm chứng; không tự loại hoặc tự bao gồm mọi inherited.

### 26.2. Freshness cutoff là policy có phiên bản

Ví dụ query dùng cùng cutoff cho đơn giản. Production cần per-source/per-risk/per-content-mode freshness rule, invalidation events, immutable object treatment và policyVersion, không dùng một TTL tùy tiện cho mọi data.

### 26.3. Bảng facts chưa đại diện nguồn bị 403

Nếu một source planned chưa scan, nó có thể không sinh field rows nên không vào denominator của query. Vì vậy luôn công bố **source discovery/connector coverage** cạnh field coverage; không gọi kết quả này full enterprise coverage.

### 26.4. Zero denominator

NULLIF tránh chia cho 0; kết quả NULL nghĩa N/A, không phải 0% hoặc 100%. Dashboard nên hiện population size và nhắc metric not applicable.

## 27. SQL: source coverage và scan health

Một source chỉ được gọi healthy nếu scan đúng scope/capability, không phải API trả thành công cho một trang dữ liệu.

~~~sql
SELECT
    source_type,
    COUNT(*) FILTER (
      WHERE planned_in_scope = TRUE
    ) AS planned_sources,
    COUNT(*) FILTER (
      WHERE planned_in_scope = TRUE
        AND connector_state = 'SUCCESS_COMPLETE'
        AND observed_scan_mode = expected_scan_mode
        AND last_successful_scan_at >= :source_freshness_cutoff
    ) AS fully_observed_sources,
    COUNT(*) FILTER (
      WHERE planned_in_scope = TRUE
        AND connector_state IN (
          'FAILED',
          'UNREACHABLE',
          'RATE_LIMITED',
          'PARTIAL',
          'UNKNOWN'
        )
    ) AS unhealthy_or_partial_sources
FROM classification_scope_sources
WHERE snapshot_ref = :snapshot_ref
GROUP BY source_type
ORDER BY source_type;
~~~

### 27.1. Scan mode là thứ bậc capability, không luôn equality

Ví dụ METADATA_ONLY, CONTENT_SAMPLED, CONTENT_FULL, FIELD_PATHS có thứ tự/quan hệ không nhất thiết tuyến tính. Việc so equality chỉ là sơ đồ minh họa; production định nghĩa capability sets và chấp nhận observed đủ điều kiện bằng policy.

### 27.2. Planned source mới không được biến mất

Nếu một connector không có row trong snapshot, truy vấn này cũng bỏ sót nó. Snapshot builder phải lấy danh sách planned sources **từ authoritative scope registry** và tạo row dù chưa scan.

### 27.3. Health count là một thước đo khác

9/10 sources hoàn thành không đồng nghĩa 90% bytes, 90% fields hoặc 90% high-risk data. Hiển thị cùng classification units/critical assets và unknown asset counts.

## 28. SQL: risk-weighted coverage và drift finding

### 28.1. Risk weights được duyệt

~~~sql
WITH scoped AS (
    SELECT
        risk_tier,
        weight_value,
        classification_state,
        taxonomy_version_ref,
        last_verified_at
    FROM classification_coverage_facts
    WHERE snapshot_ref = :snapshot_ref
      AND unit_kind = 'field'
      AND environment_ref = 'production'
      AND eligible = TRUE
)
SELECT
    SUM(weight_value) AS eligible_weight,
    SUM(weight_value) FILTER (
      WHERE classification_state = 'VERIFIED'
        AND taxonomy_version_ref = :taxonomy_version
        AND last_verified_at >= :freshness_cutoff
    ) AS valid_weight,
    ROUND(
      100.0 *
      COALESCE(
        SUM(weight_value) FILTER (
          WHERE classification_state = 'VERIFIED'
            AND taxonomy_version_ref = :taxonomy_version
            AND last_verified_at >= :freshness_cutoff
        ), 0
      ) /
      NULLIF(SUM(weight_value), 0),
      2
    ) AS risk_weighted_valid_pct
FROM scoped;
~~~

Weights phải có owner, risk definitions và policyVersion; query dùng weight_value đã chuẩn hóa theo một policy revision.

### 28.2. Phát hiện label bị hạ hoặc mất

~~~sql
SELECT
    old.unit_ref,
    old.label_ref AS previous_label,
    now.label_ref AS current_label,
    old.classification_state AS previous_state,
    now.classification_state AS current_state,
    now.source_ref
FROM classification_coverage_facts old
JOIN classification_coverage_facts now
  ON now.unit_ref = old.unit_ref
WHERE old.snapshot_ref = :previous_snapshot_ref
  AND now.snapshot_ref = :current_snapshot_ref
  AND (
      old.label_ref IS DISTINCT FROM now.label_ref
      OR old.classification_state IS DISTINCT
          FROM now.classification_state
  );
~~~

### 28.3. Không kết luận mọi label change là incident

Nhãn thay có thể là correction, approved declassification, taxonomy migration hoặc copy transformation. Review source, owner approval, affected downstream paths và exposure window.

### 28.4. New/missing units cũng cần diff

Inner join chỉ thấy units có ở cả hai snapshots. Production phải có full outer join/newly discovered/decommissioned analysis, nguồn/asset identity mapping và retention lifecycle. Nếu unit biến mất do connector failure, không coi là deletion.

## 29. Prometheus/PromQL: publish các chỉ số aggregate, không raw identifiers

Một monitoring exporter có thể xuất gauges theo **environment, unit_kind, risk_tier, state** với các nhãn bounded. Ví dụ series:

~~~text
classification_units{environment="production",unit_kind="field",risk_tier="high",state="valid_verified"} 820
classification_units{environment="production",unit_kind="field",risk_tier="high",state="unclassified"} 35
classification_units{environment="production",unit_kind="field",risk_tier="high",state="stale"} 22
classification_units{environment="production",unit_kind="field",risk_tier="high",state="unknown"} 15
classification_snapshot_timestamp_seconds{environment="production",unit_kind="field"} 1796000000
classification_source_scan_status{source_type="database",environment="production",state="healthy"} 5
classification_source_scan_status{source_type="database",environment="production",state="failed"} 1
~~~

### 29.1. Tỷ lệ valid verified trong observed eligible units

~~~promql
sum by (environment, unit_kind) (
  classification_units{state="valid_verified"}
)
/
sum by (environment, unit_kind) (
  classification_units
)
~~~

Query giả định mỗi eligible unit thuộc **đúng một state mutually exclusive** trong cùng một snapshot và exporter không publish unit ngoài scope. Nếu phân lớp không độc lập hoặc exporter trễ, denominator có thể double count.

### 29.2. Tỷ lệ theo risk tier

~~~promql
sum by (environment, unit_kind, risk_tier) (
  classification_units{state="valid_verified"}
)
/
sum by (environment, unit_kind, risk_tier) (
  classification_units
)
~~~

### 29.3. Giám sát staleness của snapshot

~~~promql
time()
-
classification_snapshot_timestamp_seconds{
  environment="production",
  unit_kind="field"
}
~~~

Đơn vị là giây. Đặt alert threshold theo approved monitoring freshness SLO, không tự suy 24h hay 1h là phổ quát. Timestamp ví dụ chỉ để minh họa format.

### 29.4. Prometheus không phải data catalog

Không đưa unitRef, fieldName, customerRef, tenantRef, object path, phone/email làm metric labels. Export **aggregate counts**; drill-down vào catalog/finding system có quyền.

### 29.5. PromQL phân số 0/0

Nếu không có series hoặc sum=0, PromQL có thể trả NaN/không có dữ liệu tùy expression/vector matching. Dashboard cần diễn giải N/A với source count, không làm thành 100%. Có alert exporter absent và stale timestamp.

### 29.6. Snapshot consistency

Metrics gauges từ nhiều nguồn cập nhật ở thời điểm khác nhau có thể tạo tỷ lệ vượt 100% hoặc thay đổi giả. Publish một immutable snapshot có version/watermark hoặc dùng một exporter đảm bảo atomic state đổi, kiểm tra numerator<=denominator.

## 30. YAML: metric contract và alert policy minh họa

YAML bên dưới **không tự được Prometheus, Grafana, OpenTelemetry hay Spring Boot áp dụng**. Đây là spec governance để chuyển hóa thành runtime metrics, tests và alerting theo hệ thống cụ thể.

~~~yaml
policy_id: CLASSIFICATION-COVERAGE-MONITORING-EXAMPLE
version: 3
approval_state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: Classification coverage

governance:
  data_catalog_owner_role: data_governance_owner
  security_monitor_role: data_security
  source_connector_owner_role: platform_owner
  data_owner_role: accountable_domain_owner
  policy_registry_ref: TRUSTED_CLASSIFICATION_TAXONOMY
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE

scope:
  environments: [production, approved_nonproduction]
  eligible_units: [dataset, field, object, event_field, copy]
  expected_source_registry: APPROVED_DATA_SOURCE_INVENTORY
  unknown_sources: report_and_escalate
  excluded_sources:
    require_owner_reason_and_expiry: true
    publish_separately: true
  no_auto_exclusion_when_connector_fails: true

classification:
  accepted_taxonomy_ref: CURRENT_APPROVED_VERSION
  label_provenance_required: true
  classification_owner_required: true
  inherited_label_requires_rule_evidence: true
  model_proposed_label: not_valid_until_policy_review
  conflicted_or_stale: not_in_valid_numerator
  unknown_content: not_equivalent_to_public
  manual_declassification:
    independent_approval_when_high_impact: true
    expiry_or_review_trigger: required
  freshness:
    rule_registry_ref: APPROVED_PER_SOURCE_FRESHNESS
    invalidation_events:
      - schema_changed
      - source_label_changed
      - new_derived_dataset
      - new_external_consumer
      - classification_policy_changed

metrics:
  inventory_source_health: required
  assigned_label_coverage: required
  verified_valid_coverage: required
  risk_tier_coverage: required
  field_level_coverage: required_for_sensitive_data
  lineage_propagation_coverage: required
  enforcement_coverage: independent_from_label_coverage
  unclassified_age_distribution: required
  unknown_and_partial_counts: required
  count_and_weighted_views: both_with_documented_weights
  zero_denominator: NA
  publish_snapshot_ref_and_taxonomy_version: true
  no_raw_data_in_metric_labels: true

alerts:
  high_risk_new_unknown_asset: owner_triage
  unexpected_public_or_external_sensitive_copy: security_incident_review
  high_risk_label_downgrade: independent_review
  scan_connector_unhealthy: coverage_unknown_alert
  old_verified_label_after_schema_change: stale_label_alert
  high_risk_purpose_or_recipient_drift: owner_triage
  repeated_failed_scans: platform_remediation
  alert_threshold_registry_ref: RISK_BASED_MONITORING_OBJECTIVES

data_protection:
  scanning_content_storage: no_raw_copy_by_default
  evidence_schema: metadata_only
  dashboard_access: role_and_tenant_scoped
  findings_export: separately_authorized
  metric_series_label_allowlist:
    - environment
    - source_type
    - unit_kind
    - risk_tier
    - classification_state
  no_field_values_or_secrets_in_alerts: true
  audit_and_retention_ref: GOVERNED_MONITORING_EVIDENCE_SCHEDULE

lifecycle:
  copies_in_scope: [logs, events, exports, backups, test, analytics, ai]
  deletion_and_restore_require_current_label_policy: true
  actual_disposition_outcomes: report_verified_pending_held_unknown
  unknown_external_copies: explicit_gap
~~~

### 30.1. Ngưỡng không được tự nâng thành yêu cầu pháp lý

Threshold/severity phải dựa trên risk, environment, contractual obligations và owner approval. Không dùng con số mẫu như 95% làm chuẩn áp dụng cho mọi dữ liệu/công ty.

### 30.2. Policy missing cũng là health issue

Nếu registry không trả taxonomy version hoặc retention schedule, evaluator nên báo POLICY_UNKNOWN/PARTIAL thay vì coi mọi nhãn cũ hợp lệ.

### 30.3. Data classification coverage khác control enforcement coverage

Cả hai cần được đo song song, nhưng việc thêm label không tự chứng minh ACL, DLP, encryption, masked API hay deletion đã hoạt động.

## 31. JSON: finding và snapshot evidence an toàn

Một finding phải đủ để owner xử lý mà **không copy raw dữ liệu nhạy cảm** vào alert stream.

~~~json
{
  "findingRef": "finding-demo-040",
  "snapshotRef": "snapshot-demo-2026-11-30",
  "sourceRef": "source-opaque-object-storage",
  "unitRef": "asset-opaque-4e8d",
  "unitKind": "object",
  "environment": "production",
  "riskTier": "high",
  "findingCategory": "LABEL_MISSING",
  "classificationState": "UNCLASSIFIED",
  "contentInspectionMode": "METADATA_ONLY",
  "taxonomyVersionRef": "TAXONOMY-V3",
  "ownerRef": "owner-role-ref",
  "firstDetectedAt": "2026-11-30T08:30:00Z",
  "lastObservedAt": "2026-11-30T09:00:00Z",
  "coverageLimitations": [
    "CONTENT_NOT_FULLY_INSPECTED",
    "EXTERNAL_COPIES_NOT_ENUMERATED"
  ],
  "severity": "HIGH_REVIEW",
  "workflowState": "OPEN",
  "evidenceRef": "evidence-controlled-ref",
  "nextAction": "OWNER_CLASSIFICATION_REVIEW"
}
~~~

### 31.1. Không cho raw data vào finding message

Tránh "Object contains phone +84..."; dùng category và controlledEvidenceRef. Một log/event của detector chứa matched string cũng là data copy, phải suppress/hạn chế và xử lý lifecycle.

### 31.2. EvidenceRef không phải credential

Ref chỉ dùng định tuyến tới evidence store có authorization; không phải bearer signed URL mở raw file cho bất kỳ ai có link.

### 31.3. Confidence và unknown

Ví dụ metadata-only nên không được đánh VERIFIED_CONTENT nếu không inspect. Có owner, nextAction, scan limitations và timestamp để hỗ trợ triage.

## 32. Java/Spring Boot: tính coverage từ fact đã chuẩn hóa

Mẫu dưới đây chỉ tính **coverage của các eligible units đã được đưa vào snapshot**. Nó không phát hiện hidden cloud sources, không tự chứng minh classification accuracy, và giả định evaluator đã chuẩn hóa evidence. Dùng records/enum cho code rõ hơn.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

enum QualityState {
    VERIFIED,
    ASSIGNED_UNVERIFIED,
    INHERITED_UNVERIFIED,
    UNCLASSIFIED,
    UNKNOWN_CONTENT,
    CONFLICTED,
    STALE,
    INVALID,
    UNREACHABLE,
    PARTIAL_SCAN
}

record ClassificationFact(
    String unitRef,
    boolean eligible,
    QualityState state,
    Instant lastVerifiedAt,
    String taxonomyVersionRef,
    boolean trustedProvenance
) {}

record CoverageResult(
    long eligibleUnits,
    long validVerifiedUnits,
    long unresolvedUnits,
    OptionalDouble validRatio
) {}

public final class ClassificationCoverageCalculator {
    public CoverageResult calculate(
        List<ClassificationFact> snapshot,
        String currentTaxonomyVersion,
        Instant evaluatedAt,
        Duration allowedEvidenceAge
    ) {
        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(currentTaxonomyVersion);
        Objects.requireNonNull(evaluatedAt);
        Objects.requireNonNull(allowedEvidenceAge);

        Set<String> uniqueRefs = new HashSet<>();
        long eligible = 0;
        long verified = 0;

        Instant cutoff = evaluatedAt.minus(allowedEvidenceAge);

        for (ClassificationFact fact : snapshot) {
            if (!uniqueRefs.add(fact.unitRef())) {
                throw new IllegalArgumentException("DUPLICATE_UNIT");
            }
            if (!fact.eligible()) {
                continue;
            }
            eligible++;

            boolean current = fact.state() == QualityState.VERIFIED
                && fact.trustedProvenance()
                && currentTaxonomyVersion.equals(
                    fact.taxonomyVersionRef()
                )
                && fact.lastVerifiedAt() != null
                && !fact.lastVerifiedAt().isBefore(cutoff)
                && !fact.lastVerifiedAt().isAfter(evaluatedAt);

            if (current) {
                verified++;
            }
        }

        return new CoverageResult(
            eligible,
            verified,
            eligible - verified,
            eligible == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of((double) verified / eligible)
        );
    }
}
~~~

### 32.1. Không lấy verified từ client-provided label

ClassificationFact phải đến từ trusted snapshot/evaluator, không nhận JSON do người dùng tự gửi với state VERIFIED. Source owner, version, evidence và provenance validation nằm upstream.

### 32.2. allowedEvidenceAge chỉ để minh họa

Production có thể cần per-source rule: immutable object và streaming table khác nhau. Tách policy resolver nếu freshness không đồng nhất, và invalidate khi schema/content/purpose thay đổi.

### 32.3. Duplicate là lỗi data pipeline

Không im lặng bỏ duplicate bằng Set rồi báo metric đẹp. Nếu một physical copy và một logical asset cùng dùng unitRef, sửa identity scheme thay vì chấp nhận double count.

### 32.4. No population không bằng 100%

OptionalDouble.empty biểu thị N/A. UI/service contract nên hiện population size=0 và source coverage status; không tự chuyển empty sang 1.0.

### 32.5. Unresolved bao gồm cả unverified

Mẫu tính eligible-verified, do đó unresolved có thể gồm Assigned-but-not-verified, Stale, Invalid và Unknown. Muốn phân loại nguyên nhân cần additional breakdown, không suy tất cả unresolved đều chưa có nhãn.

## 33. Pipeline đánh giá coverage theo snapshot

Một quy trình hoạt động được có thể theo các bước:

1. **Read approved scope registry:** danh sách sources, business areas, environments, expected scan modes, risk priorities, owner refs.
2. **Create snapshotRef:** cố định taxonomyVersion, policyVersion, snapshotAt và watermarks.
3. **Discover sources/assets:** enumerate theo provider pagination/quota với checkpoint/retry và permission awareness.
4. **Determine eligible units:** chuẩn hóa identities, dedup nhưng giữ physical copy dimension theo contract.
5. **Resolve labels:** source tags, catalog, inherited rules, content detector outputs, manually approved overrides.
6. **Validate evidence:** provenance/trust, taxonomy version, freshness, conflicts, content-mode limitations.
7. **Link lineage and copies:** downstream flows, outputs, event versions, backup/AI/exports.
8. **Check applicable controls:** field exposure, ACL/ABAC/masking/retention/deletion observations trong scope.
9. **Materialize fact table:** một unit/state mỗi snapshot, preserve unknown/partial.
10. **Publish aggregate metrics:** no raw PII in metric labels, snapshot consistency.
11. **Create findings:** unknown/unclassified/stale/downgrade/gap, owner/risk/nextAction.
12. **Triage and remediate:** data steward, platform/SRE, security, owner xử lý theo loại.
13. **Re-scan and verify:** actual field/label readback, monitor drift/regressions.
14. **Retain evidence:** approved schedule, access, no raw data copies by default.

### 33.1. Data pipeline có thể lỗi nhưng không được báo zero issues

Khi collector/connector outage, pipeline phải ghi scan health unknown. Một failed scan không thể cập nhật tất cả previously discovered assets thành “not found therefore deleted”.

### 33.2. Eventual consistency và watermark

Data catalog, IAM provider, SaaS sync và object events có độ trễ; snapshot tại T có thể chứa source states tại nhiều thời điểm. Ghi watermarks và partial labels, không hứa strong consistency nếu không có cơ chế.

### 33.3. Reconciliation sau structural change

Một database ALTER TABLE ADD COLUMN hoặc new API schema version phải tạo expected field và classification review trigger ngay, không chờ một content scan định kỳ.

## 34. Classification coverage và enforcement effectiveness

**Được phân loại** là biết sensitivity, **được bảo vệ** là control phù hợp đang thực thi. Một Restricted data source có nhãn hoàn chỉnh nhưng IAM public read vẫn không an toàn.

### 34.1. Bản đồ control theo nhãn

| Data class/obligation | Control có thể cần xét | Evidence minh họa |
|---|---|---|
| Confidential contact | Field-level masked/raw access | API negative/positive tests |
| Restricted credential | No raw logging/export, secret management | Runtime payload/log canaries |
| Tenant-bound data | Row/object scope authorization | Cross-tenant tests |
| Sensitive export | DLP/recipient/expiry | Broker/export policies + audit |
| Regulated data | Purpose/residency/retention | Approved policy/route/copy map |
| Business critical status | Integrity validation/SoD | Update/publish authorization tests |
| Recovery-critical backup | IAM/KMS/restore safeguards | Scoped restore evidence |
| Free-text Unknown | Conservative handling/manual review | Detector+review status |

### 34.2. Control applicability phải có owner

Một attribute yêu cầu masking có thể không áp cho storage encrypted blob giống UI output. Đừng lấy “control pass count” chia cho toàn controls checklist bất kể applicability.

### 34.3. Evidence là context-specific

Negative test 403 của user U trên resource R từ IP A chứng minh denial **trong context được test**, không chứng minh mọi principal khác đều bị chặn. Lưu verified scope và residual unknowns.

### 34.4. Effective access đa đường

Direct grant, group membership, role trust, OAuth app consent, signed URL, public link, vendor copy hoặc backup restore có thể bypass một test. Classification coverage metric chỉ là một input cho access review/DLP control monitoring.

### 34.5. Correctly labeled data vẫn có thể bị xử lý ngoài purpose

Một warehouse raw phone được gắn Restricted nhưng analytics consumer có quyền query và dùng cho marketing trái purpose. Phải đánh purpose/recipient control riêng, không coi gắn nhãn là hợp thức hóa xử lý.

## 35. Alerting: từ coverage gap đến hành động có thể kiểm chứng

Không alert chỉ vì một tỷ lệ thay vài điểm phần trăm; cảnh báo nên gắn **mức nhạy cảm, số lượng/volume, exposure path, độ mới, tính nghiêm trọng, owner và khả năng điều chỉnh**.

### 35.1. Nhóm alert

| Alert category | Điều kiện ví dụ | Hướng xử lý |
|---|---|---|
| NEW_HIGH_RISK_UNKNOWN | Asset high-risk xuất hiện chưa có nhãn | Owner triage ngay theo policy |
| LABEL_DOWNGRADE | Restricted → Internal/Public ngoài approval | Independent review |
| CONNECTOR_UNREACHABLE | Planned connector 403/timeout | Platform access repair |
| STALE_CLASSIFICATION | Label hết hiệu lực sau schema change | Reclassification |
| LINEAGE_LABEL_LOST | Raw fields copy sang sink không tag | Data flow review |
| NEW_EXTERNAL_RECIPIENT | API/vendor/topic subscriber mới | Recipient approval |
| PUBLIC_SENSITIVE_EXPOSURE | Classified Restricted public/share | Security incident process |
| UNCLASSIFIED_BACKUP_COPY | Snapshot không mapping labels | Infra/records review |
| CLASSIFIER_QUALITY_DROP | Recall QA giảm trên gold set | Detector calibration |
| COVERAGE_SNAPSHOT_STALE | Monitor không cập nhật | Observability health |
| DELETION_RESURRECTION | Restored deleted record active | Block serving + lifecycle incident |

### 35.2. Severity không chỉ dựa vào %, có thể dựa vào hiện trạng

Một object Restricted public mới, dù tổng coverage 99.99%, có thể là incident khẩn. Trong khi vài schema fields Internal mới có thể là backlog quản trị. Risk priority theo approved rules.

### 35.3. Tránh alert storms và gamification

Gộp findings theo source/owner/cause khi có thể, không chụp 50.000 screenshots raw labels. Maintain dedupe key, episode, suppressions có expiry và metrics alert acknowledgment vs actual remediation.

### 35.4. Triage không đồng nghĩa sửa ngay label

Nếu object Unknown nhưng public, containment theo authorized incident authority có thể cần trước nội dung classification. Không đợi AI classifier “chắc chắn 95%” trong khi exposure đang diễn ra.

### 35.5. Remediation verified vs requested

Một ticket yêu cầu reclassify chỉ là action planned; mark Resolved khi source label, propagation và applicable control readback đạt trong scope. Ghi Pending, Held, Unknown nếu thiếu evidence.

## 36. Dashboard và evidence phải tối thiểu hóa dữ liệu

Để giảm rủi ro, **coverage dashboard không nên biến thành catalog raw PII**.

### 36.1. Các cấp truy cập

- Executive: chỉ aggregate coverage, unknown share, high-risk counts và trends.
- Data steward: source/asset refs, label provenance, owners và remediation.
- Security: authorized risk/control evidence, scope.
- Platform: connector health, scan mode, retries và quotas.
- Incident/forensic: scoped case evidence, authorized direct source access khi thật cần.

### 36.2. Không dùng customer IDs làm metric labels

Các nhãn an toàn hơn gồm environment, source_type, unit_kind, risk_tier, label_state. Tránh raw object path, owner email, account number, tenant ID, phone, table keys có dữ liệu cá nhân. Ngay metadata cũng cần classification và access policy.

### 36.3. Finding không được chứa match text

DLP detector có thể phát hiện chuỗi giống card number/secret. Không đưa matched raw substring vào Slack/email alert; dùng detector category, count và evidenceRef ở kho bảo vệ.

### 36.4. Signed URLs và drill-down

Link dashboard tới raw file bằng presigned URL có thể trở thành bearer capability. Dùng app detail view với current authorization; kiểm TTL và logs nếu có presigned links.

### 36.5. Export coverage reports là data sharing

Một CSV chứa source paths, owner names, risk labels hoặc tenant mapping có thể nhạy cảm. Export cần actor, purpose, audience, permission, retention và audit; không coi dashboard read = bulk export right.

### 36.6. Retention của evidence

Source scanner logs, classification findings, approval overrides, snapshots và test canaries có lifecycle riêng. Có approved schedule/hold và disposal process, không giữ vĩnh viễn raw matches hoặc debug exports để tiện audit.

## 37. Quality assurance cho classification, không chỉ kiểm completeness

Một hệ thống có thể gắn nhãn cho 100% objects nhưng gắn **sai** trên 20% nội dung. Vì thế báo cáo cần song song **coverage của metadata** và **classification quality**.

### 37.1. Reference/gold set có nguồn rõ

Tạo tập samples được data owner/steward review theo classes/cases, ưu tiên synthetic hoặc approved de-identified examples; phân lớp free text, encrypted attachments, multilingual content, structured identifiers và derived records. Không dùng production PII làm benchmark công khai.

### 37.2. Precision và recall

Với một nhãn target (ví dụ Restricted content) trên tập test đã được xác minh:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

- TP: detector nhận diện đúng case thuộc class.
- FP: detector gán class nhưng thực tế không thuộc.
- FN: detector bỏ sót class.
- TN: case còn lại được phân loại đúng không thuộc class.

Khi mẫu số bằng 0, ghi N/A và sample size. Precision/recall của một detector không đồng nghĩa tỷ lệ coverage toàn hệ thống; chúng chỉ đánh giá accuracy trong population/test distribution.

### 37.3. Data labels nhiều lớp, nhiều mức độ

Một file có cả PII và business secret, nhãn có thể theo taxonomy multi-label hoặc most-restrictive propagation. Khi tính confusion matrix, xác định target class/rule trước; không gom mọi nhãn thành binary Public/Restricted mà bỏ Integrity/Availability.

### 37.4. Stratified sampling theo rủi ro

Sample high-risk data, new schemas và underrepresented sources nhiều hơn có thể tăng khả năng phát hiện failure, nhưng một stratified sample **không tự đại diện thống kê** cho toàn population. Nếu ước tính prevalence chung, áp inclusion probabilities/weights thích hợp và báo confidence/limitations.

### 37.5. Reviewer disagreement

Hai data stewards có thể bất đồng nhãn khi purpose không rõ. Ghi conflict, taxonomy rule, adjudicator và policyVersion; không “majority vote → Public” cho dữ liệu có rủi ro chưa giải quyết.

### 37.6. Drift detection

Một detector từng recall cao có thể giảm khi dữ liệu mới chứa QR code, nhiều ngôn ngữ, nested JSON hoặc encoded content. Theo dõi false negatives theo source/content type và trigger retraining/rule revision có version.

## 38. SLI/SLO cho classification monitoring

**SLI** là đại lượng đo; **SLO** là mục tiêu đã được phê duyệt; **alert threshold** là quy tắc phản ứng. Không suy SLA pháp lý từ ví dụ.

### 38.1. Bộ SLI khuyến nghị

- Source connector success/coverage trong planned scope.
- Time since last successful inventory scan.
- Eligible field count, valid verified count, unresolved count.
- High-risk valid coverage và unknown exposure age.
- Time-to-classify từ first seen đến verified.
- Label changes requiring approval và downgrade incidents.
- New field/version without source classification.
- Lineage propagation missing/stale.
- Control verification coverage theo applicable scope.
- Owner remediation latency và unowned findings.
- Classification QA recall/precision trên approved gold set.
- Data-copy classification/retention completeness.
- Monitoring exporter/queue error và missed-event count.

### 38.2. Ví dụ mục tiêu *minh họa*

Một đội có thể đề xuất: “Các new production Restricted assets phải được review trong window risk-tier target; mọi source connector lỗi được phát hiện trước next reporting window; không có unresolved publicly exposed Restricted object vượt incident response window.” Các giá trị thời gian thực phải do owners quyết định, có on-call coverage phù hợp.

### 38.3. Coverage SLO cần ngoại lệ rõ

Nếu planned SaaS connector luôn thiếu API field enumeration, mục tiêu phải ghi capability gap và compensating controls. Không silently exclude hoặc set asset_count=0 để đạt SLO.

### 38.4. SLO không được khuyến khích gán nhãn giả

Một nhóm áp lực đạt 99% có thể gắn Internal/Public hàng loạt. Bổ sung evidence validity, label QA, sensitive-source coverage và downgrade approval để giảm gaming.

### 38.5. Availability của monitoring

Nếu pipeline bị lỗi, các gauge metrics có thể giữ last known values; dashboard xanh trong lúc scanner chết. Theo dõi snapshot_age_seconds, source health, exporter heartbeat và data-quality checks riêng.

## 39. Trigger event-driven và lịch quét theo rủi ro

Batch quét hằng đêm/hằng tuần không đủ cho mọi dữ liệu. Một public Restricted object có thể được tạo/xóa giữa hai lần scan.

### 39.1. Trigger cần xem

| Trigger | Kiểm tra cần thực hiện |
|---|---|
| New table/column/JSON path | Classification + purpose + downstream API |
| New bucket/object/version | Label, ACL, content capability |
| New external share/public link | Sensitive class + effective recipients |
| New OAuth/SaaS integration | Fields, scopes, region, vendor retention |
| New API response field | Source label + output profile |
| New broker event/schema version | Payload/key/header labels, consumers |
| New CI artifact/test snapshot | Test data label + TTL |
| New log/APM attribute | Secret/PII/log minimization coverage |
| Data owner override/declassification | Approval + history + related copies |
| Source label upgraded | Downstream propagation/controls |
| New analytics/RAG index | Derived classification + ACL lineage |
| Restore/backfill/replay | Current label/tombstones/policy |
| Retention or hold changed | Copy disposition and access |
| Scanner failure/permission revoked | Unknown coverage + owner |
| Incident or policy taxonomy revision | Re-evaluate affected labels |

### 39.2. Không biến event arrival thành ground truth

Một event OBJECT_CREATED có thể không được gửi nếu provider config sai hoặc queue full. Dùng event-driven detection kết hợp periodic reconciliation, watermark và scan health.

### 39.3. Risk-based cadence

Streaming Restricted exports có thể cần near-real-time detection, static documentation ít thay đổi có thể quét thưa hơn. Cadence phải theo business impact, data change frequency, scan cost, provider quotas và operational SLO, không có một nhịp duy nhất cho mọi source.

### 39.4. Blast radius của taxonomy update

Khi định nghĩa nhãn thay đổi, một triệu inherited labels có thể phải re-evaluate. Tránh bùng nổ load bằng batch scheduling, dependency graph và incremental scans, nhưng luôn báo trạng thái stale/pending thay vì giả định valid.

## 40. Runbook sự cố: Restricted object xuất hiện không nhãn và public

### 40.1. Bối cảnh

Một object storage scanner phát hiện CSV xuất contact có public read permission, classification missing và lastModified sau lần scan. Dữ liệu có thể đang lộ, nhưng scanner chỉ đọc metadata, chưa được phép mở raw content.

### 40.2. Quy trình xử lý

1. **Xác thực finding:** sourceRef, object/versionRef, environment, scanner mode, label state, public policy signal, timestamp và confidence.
2. **Xác định authority:** storage/data owner, security on-call, incident workflow; không tự truy xuất nội dung Restricted nếu quyền không cho phép.
3. **Contain theo policy:** với exposure hiện tại, áp containment đúng scope/authorized change trước khi chờ full classification khi chính sách cho phép.
4. **Kiểm tra effective access:** public/bucket policy, signed URLs, object version, anonymous link và alternate paths trong phạm vi provider.
5. **Phân loại bằng phương pháp có quyền:** data owner/context + safe detectors; nếu thiếu bằng chứng, giữ Unknown/HighRiskReview.
6. **Ghi evidence metadata-only:** controlled objectRef, policyVersion, decision, time, scan mode và evidenceRef; không paste CSV/phone vào alert.
7. **Đánh giá data lineage:** nguồn export, event, CI job, partner transfers, retained logs và backups.
8. **Xem access logs nếu có:** nêu coverage và giới hạn; log trống không chứng minh chưa ai tải.
9. **Thu hồi/narrow sharing:** xác minh change accepted và actual effective denial trong test context.
10. **Xử lý copies:** nếu có data download/vendor recipient, liên kết lifecycle/incident workflow, không nói revoke = data erasure.
11. **Re-scan:** xác minh classification/ACL/current state, nguồn/child versions và regression.
12. **Root cause:** source export defaults, missing schema label propagation, IaC policy, scanner gaps; sửa nguồn.
13. **Báo kết quả:** Verified paths, Pending, Held, Unknown, risk owner và next action.

### 40.3. Không đọc raw data chỉ để tăng confidence

Nếu không cần raw content để contain, không copy CSV tới local laptop hoặc support chat. Classification có thể được xác định bởi trusted source schema/copy lineage trước, kèm mức độ tin cậy phù hợp.

### 40.4. Bằng chứng phải theo thời điểm

Object public lúc T nhưng bị sửa ACL lúc T+10 phút; một scan sau đó thấy private không chứng minh không có exposure trước T+10. Lưu observedAt, changeAt, verificationAt và log coverage.

### 40.5. Đường đi khác nhau cần đánh giá

Một direct object grant bị gỡ nhưng signed URL còn hạn, CDN cache hoặc downloaded file vẫn tồn tại. Report data access closure vs copy disposal tách biệt.

## 41. Runbook vận hành classification coverage định kỳ

### 41.1. Chuẩn bị snapshot

- Lấy approved source scope và taxonomyVersion.
- Xác định unit_kind, eligibility/exclusions có owner và validity.
- Kiểm connector credentials/permissions, pagination và scan capability.
- Chốt snapshotRef, time window, watermark và policyVersion.
- Đảm bảo không scan production raw content ngoài authority.

### 41.2. Collect và normalize

- Enumerate sources/assets/fields/versions, dedup identities.
- Resolve labels và provenance; tách direct/inherited/proposed.
- Áp freshness, conflicts và policy-driven invalidation.
- Link lineage and copies; rà missing tags ở sinks.
- Tách known eligible vs excluded/unknown source counts.
- Materialize fact table và validate totals.

### 41.3. Đánh giá kết quả

- Kiểm C_assigned, C_valid, high-risk, source health, unknown, stale và enforcement coverage.
- So sánh previous snapshot với stable scope, phân tích new assets.
- Rà label downgrade/conflicts và high-impact unclassified.
- QA sample theo risk và content modality.
- Phân biệt data changes với scanner outage.

### 41.4. Triaging

- Assign owner và next action cho từng source/field finding.
- Escalate public/high-risk exposure đúng incident path.
- Repair connector failures và unobserved sources.
- Route classification decision tới data owner/steward.
- Theo dõi provider/site limitations và approved exceptions.
- Không gắn nhãn Public để đóng ticket.

### 41.5. Verify

- Re-scan actual source tag/content profile trong scope.
- Rà runtime API/event/warehouse propagation.
- Confirm control evidence nếu yêu cầu.
- Ghi verifiedAt/policyVersion/evidenceRef.
- Không mark full coverage khi còn missing sources ngoài denominator.

## 42. Case study: hệ thống giao hàng có dashboard 97% nhưng rủi ro cao

### 42.1. Kiến trúc

Doanh nghiệp giả lập có Order Service (Spring Boot), PostgreSQL, MongoDB notes, Redis, Kafka, cloud object storage, support CRM, partner gateway, data warehouse, observability backend, nightly backup, CI test environments và RAG support bot.

Một số trường minh họa:

| Field/asset | Classification | Lưu ý |
|---|---|---|
| orderRef/status | Internal/linkable | Tenant/record authorization |
| recipientPhone/address | Confidential | Sharing/masking theo task |
| paymentCredentialRef | Restricted | Không export/log raw |
| supportNote | Unknown unstructured | May contain secrets/PII |
| deliveryStatistics | Derived, review-specific | Small cohort inference |
| event outbox/DLQ | Derived from source labels | Retained copies |
| backup snapshot | Inherited + obligations | Restore/tombstones |
| RAG chunks | Source lineage + current ACL | Not automatically Public |

### 42.2. Baseline giám sát

Có **12 planned connectors**. 10 healthy, 1 partial do pagination và 1 failed do 403. Trong **10 nguồn scan được tại snapshot**, có **1.000 eligible fields**. Classification states:

| Risk tier | Verified | Assigned chưa verified | Stale | Conflicted | Unknown | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| High | 100 | 50 | 25 | 10 | 15 | 200 |
| Other | 680 | 50 | 45 | 10 | 15 | 800 |
| **Tổng** | **780** | **100** | **70** | **20** | **30** | **1.000** |

Assigned label theo định nghĩa gồm Verified + Assigned-unverified + Stale + Conflicted = **970/1.000 = 97%**. Nhưng **valid verified chỉ 780/1.000 = 78%**, và trong high-risk chỉ **100/200 = 50%**. Đây mới là tình trạng có ý nghĩa để điều chỉnh risk.

### 42.3. Những gì không biết

Connector partial/failed có thể chứa thêm fields chưa nằm trong 1.000; do đó không gọi “78% of all enterprise data”. Metric chỉ là 78% trong known eligible observed fields với một số source coverage gaps.

### 42.4. Findings thực tế

- SupportNote dạng free text có content scan chưa bao phủ attachments.
- New API field rawRecipientPhone đã khai OpenAPI nhưng thiếu field profile.
- Object storage export CSV mới chưa có label và public link.
- Kafka event v2 bổ sung address trong payload, consumer registry chưa review.
- RAG chunks từ documents Restricted bị gắn Internal vì mất source tags.
- APM logger nhận supportNote dù schema diagnostic chỉ cho phép error category.
- Backup snapshot chứa source classification V1 nhưng hiện đã nâng Restricted.
- CI fixture bị seed bằng bản sao dữ liệu chưa được phê duyệt.

### 42.5. Quyết định và owner

| Finding | Ưu tiên | Remediation |
|---|---|---|
| Public CSV Restricted/Unknown | Incident priority | Contain + verify access + copy review |
| API raw field chưa review | High | Block/restrict output + data owner approval |
| Kafka payload expansion | High | Minimal event profile, recipient review |
| RAG lost label | High | Source lineage + ACL gate/reindex |
| APM free text | High | Source omission + vendor copy review |
| Backup stale classification | High/Medium by context | Tag/restore current policy gate |
| Support attachment scan gap | Review | Modality coverage, manual handling |
| Nonprod fixture | Review/incident per actual data | Synthetic replacement + cleanup |
| Partial/failed connector | Coverage unknown | Fix auth/pagination + rescan |

### 42.6. Biến động sau mở rộng inventory

Giả sử đội gắn nhãn/xác minh thêm **110 fields** thuộc snapshot cũ, nhưng cùng lúc scan nguồn mới phát hiện **120 eligible fields** chưa valid. Khi đó nếu chưa có thay đổi khác, valid numerator = 780+110=890; denominator = 1.000+120=1.120; valid coverage khoảng **79,46%**. Con số tăng nhẹ dù số valid fields tăng đáng kể và inventory rộng hơn; báo cả absolute improvements, discovery delta và high-risk scope.

### 42.7. Không lấy 97% làm OK để bỏ hiện trường

97% assigned không chứng minh API raw field được phép hoặc public CSV đã được contain. Dashboard nên ưu tiên high-risk unknown/public exposures ngay cả khi overall coverage không đổi đáng kể.

### 42.8. Kết quả bàn giao

Một báo cáo đúng nêu: observed field coverage, source health 10/12 healthy với one partial/one failed, classification quality caveats, high-risk backlog, control evidence, incident dispositions, owners và next scan. Không tuyên bố mọi backup/vendor copy đã xử lý khi actual evidence chưa có.

## 43. Chiến lược kiểm thử monitoring pipeline

### 43.1. Unit tests cho evaluator và metric contracts

- Phân loại đúng states Verified, Assigned, Proposed, Unknown, Stale, Conflict.
- Cập nhật taxonomy/label provenance invalidates state theo policy.
- Không chia cho 0 thành 100%.
- Dedup canonical identity và xử lý duplicate physical copies đúng unit contract.
- Label inheritance chỉ valid nếu rule/provenance/freshness được duyệt.
- High-risk weight/bucket không mặc định LOW cho Unknown.
- Snapshot timestamps và watermarks có thể so sánh.
- Manual override/exception có owner, expiry, reviewer.
- Findings có severity, sourceRef, owner và no raw matched text.
- Eligible filters không loại source fail âm thầm.

### 43.2. Java/JUnit minh họa phép tính kiểm chứng

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class ClassificationCoverageCalculatorTest {
    private final ClassificationCoverageCalculator calculator =
        new ClassificationCoverageCalculator();

    @Test
    void verifiedAndUnknownAreNotEquivalent() {
        Instant now = Instant.parse("2026-11-30T10:00:00Z");

        List<ClassificationFact> snapshot = List.of(
            new ClassificationFact(
                "field-safe-1", true, QualityState.VERIFIED,
                now.minusSeconds(3600), "taxonomy-v3", true
            ),
            new ClassificationFact(
                "field-safe-2", true, QualityState.UNKNOWN_CONTENT,
                null, null, false
            )
        );

        CoverageResult result = calculator.calculate(
            snapshot, "taxonomy-v3", now, Duration.ofDays(1)
        );

        assertEquals(2, result.eligibleUnits());
        assertEquals(1, result.validVerifiedUnits());
        assertEquals(1, result.unresolvedUnits());
        assertEquals(0.5, result.validRatio().orElseThrow(), 1e-9);
    }

    @Test
    void noEligiblePopulationIsNotFullCoverage() {
        CoverageResult result = calculator.calculate(
            List.of(),
            "taxonomy-v3",
            Instant.parse("2026-11-30T10:00:00Z"),
            Duration.ofDays(1)
        );
        assertEquals(0, result.eligibleUnits());
        assertTrue(result.validRatio().isEmpty());
    }

    @Test
    void staleEvidenceDoesNotEnterValidNumerator() {
        Instant now = Instant.parse("2026-11-30T10:00:00Z");
        CoverageResult result = calculator.calculate(
            List.of(
                new ClassificationFact(
                    "field-safe-3", true, QualityState.VERIFIED,
                    now.minus(Duration.ofDays(5)), "taxonomy-v3", true
                )
            ),
            "taxonomy-v3", now, Duration.ofDays(1)
        );
        assertEquals(0, result.validVerifiedUnits());
    }
}
~~~

### 43.3. Giới hạn của unit test

Một test calculator pass chỉ chứng minh logic trên facts đã chuẩn hóa. Nó không phát hiện scanner bị 403, missing SaaS, API pagination hoặc wrong provenance. Cần integration tests nguồn và E2E data-flow.

### 43.4. Integration tests cho connectors

- Database metadata read và column listing đúng authority.
- Cloud object enumeration gồm versions nếu policy yêu cầu.
- API pagination, rate limit, short reads, retries/checkpoints.
- SaaS permissions/unsupported field endpoints.
- Label readback/source mutation và conflict resolution.
- Broker event schema history và DLQ/replay paths.
- Files: encrypted, archive, text, image, unsupported formats.
- Backup snapshot label mapping và restore gates.
- RAG source label/ACL propagation.
- API response runtime new/unknown fields.

### 43.5. End-to-end tests với synthetic content

Tạo assets giả có Internal/Confidential/Restricted, nested fields và Unknown; chạy discovery → classification → evidence → materialized metrics → alert → remediation → rescan. Không dùng production phone/credentials để test metrics.

### 43.6. Positive và negative coverage

Không chỉ test “unclassified object được alert”, phải test “asset mới có nhãn và evidence hợp lệ được tính đúng”; “healthy connector không bị false failure”; “nhãn đã approved vẫn còn quyền xử lý business hợp lệ”; “mandatory audit không bị drop do sampling”.

## 44. Ma trận kiểm thử Classification coverage

| Tình huống | Kết quả mong đợi |
|---|---|
| 10 assets, 8 valid | Valid coverage 8/10 trong scope |
| 10 assets, 10 assigned nhưng 2 stale | Assigned 10/10; valid không quá 8/10 |
| Denominator = 0 | N/A, không báo 100% |
| Field không có label | Unclassified trong denominator |
| Field label=UNKNOWN | Không coi Public/Verified |
| Classifier chỉ đề xuất nhãn | Assigned proposed, không auto verified |
| Human owner override hợp lệ | Tính theo rule/version phù hợp |
| Owner tự hạ Restricted xuống Public | Independent review/policy violation |
| Nhãn hết validity window | Stale, không vào valid numerator |
| Schema/source thay sau verification | Invalidate/re-review |
| Policy taxonomy đổi version | Rebaseline/stale review |
| Label conflict giữa source/sink | CONFLICTED finding |
| Inherited label từ parent hợp lệ | Có provenance và rule |
| Inherited label không có sourceRef | Không verified |
| Parent label bị nâng | Reevaluate downstream |
| Derived aggregate nhỏ có inference | Classification review |
| ML model confidence 0.99, uncalibrated | Không auto assumed correct |
| Detector false-negative | QA recall test phát hiện |
| RegEx match phone giả | Precision/false-positive review |
| Encrypted ZIP không đọc được | Unknown content, not Public |
| PDF image không được OCR | Partial modality coverage |
| Email subject scan, attachment skip | Partial, not full |
| Raw phone nằm trong JSON dynamic key | Runtime field discovery/review |
| Table có label nhưng column mới thiếu | Field-level gap |
| OpenAPI v2 thêm raw field | Contract/classification drift |
| GraphQL nested field không scope | Field auth/control finding |
| Kafka schema registry chỉ latest version | Historical version gap |
| Kafka key chứa email | Classify metadata; privacy finding |
| Event mirror sang warehouse | Lineage and recipient review |
| DLQ còn raw old event | Copy/retention classification gap |
| API error log chứa token | Observability high-risk finding |
| APM exception attribute mới | Unknown attribute/detection alert |
| Metrics label chứa customerRef | Metric privacy regression fail |
| CI artifact chứa production snapshot | Test-data governance finding |
| Backup object version cũ thiếu nhãn | Copy coverage incomplete |
| Restore làm sống lại deleted record | Restore gate fail |
| SaaS connector trả 403 | Source UNREACHABLE, no false 100% |
| SaaS API trả 200 nhưng thiếu trang | PARTIAL_SCAN, not healthy |
| Scan source chỉ metadata | Không claim content verified |
| Planned source không tạo fact rows | Health metric vẫn báo missing |
| One source chứa phần lớn Restricted data fail | High risk despite connector count |
| Inventory mở rộng thêm 200 assets | Scope delta and denominator change |
| Duplicate scanner retries | Không double count |
| Physical copy khác source logical asset | Unit contract/copy metric rõ |
| Source asset biến mất do connector outage | Không coi đã deleted |
| Approval exception hết hạn | Coverage finding với owner |
| Data label valid nhưng ACL public | Enforcement finding separate |
| Negative read test 403 | Chỉ scope test, not universal deny |
| Public signed link tồn tại | Effective access separate |
| Vendor copy không enumerated | Unknown copy/recipient coverage |
| Deletion request Accepted | PENDING, not Verified |
| Active hold ngăn disposal | HELD, preserve lawful scope |
| Owner thiếu ở high-risk asset | Governance gap/escalation |
| Label do client gửi PUBLIC | Untrusted provenance rejected |
| 100% assignment do auto Public | QA/provenance fail |
| Snapshot age vượt threshold | Monitoring stale alert |
| Prometheus exporter mất dữ liệu | No data/health alert |
| Coverage gauge numerator > denominator | Pipeline consistency fail |
| Weighted policy thay nhưng không version | Noncomparable history |
| High-risk 50%, all 95% | Show risk-tier gap |
| Unclassified source chỉ tồn tại 2 phút | Event-driven discovery limitation |
| Metric store có raw object path | Evidence privacy violation |
| Finding alert chứa raw phone match | Privacy leak |
| Dashboard analyst query tenant khác | Denied |
| Classification ticket closed, no readback | Not verified |
| Source scan thành công nhưng labels wrong | QA accuracy finding |
| Multiple source names map same asset | Identity/dedup validation |
| Snapshot time không đồng nhất | Watermark/partial warning |
| Approved declassification có transformation | Validate inference/authority |
| New AI/RAG index mất source ACL | Propagation/control gap |
| Human reads high-risk object via backup | Privileged access review |
| Security scanner bị mất quyền đột ngột | Connector health alert |
| 0 Unknown do scanner offline | Never report clean |

### 44.1. Scope kiểm thử

Mỗi test ghi dữ liệu giả, connector/service version, tax/policy version, observation path, timestamp, expected and actual state. Không đưa raw source data vào report lỗi.

### 44.2. Tiêu chí xuất bản dashboard

Chỉ publish verified counts/coverage nếu snapshot và data-quality checks đạt. Nếu partial, hiển thị last known **với stale/partial banner hoặc state rõ**, không dùng dữ liệu cũ như tín hiệu real-time.

### 44.3. Không đòi “mọi thứ phải bằng 100%” bất chấp thực tế

Một nguồn chưa hỗ trợ full content inspection vẫn có thể được xử lý bằng conservative classification/compensating controls theo owner. Nhưng báo coverage type và unknown, không giả đầy đủ.

## 45. Anti-patterns làm sai lệch classification coverage

| Anti-pattern | Hậu quả | Cách tốt hơn |
|---|---|---|
| “Mọi asset có tag = 100%” | Sai/old tags vẫn được đếm | Valid+verified+freshness |
| Denominator chỉ là scan success | Nguồn lỗi biến mất | Planned source health riêng |
| Unreachable bị loại khỏi scope | Green dashboard giả | Explicit unknown coverage |
| Đánh Unknown là Public | Lộ sensitive data | Conservative review |
| Gán Public hàng loạt để đạt KPI | Metric gaming | Provenance/QA/SoD |
| Chỉ đo số tables | Bỏ field mới/dynamic paths | Field-level coverage |
| Chỉ đo bytes | Small critical credential bị che | Risk-tier and count |
| Trộn assets với fields | Tỷ lệ vô nghĩa | Stable unit definitions |
| Không version taxonomy | Trends không so được | Policy version + rebaseline |
| Đếm LABEL_ASSIGNED như VERIFIED | Overclaim | Separate metrics |
| inherited = direct verified | Bỏ propagation failures | Inheritance evidence |
| OCR không hỗ trợ mà coi empty | False Public | Scan modality limitations |
| ML confidence=90% nghĩa accuracy=90% | Miscalibration | Gold-set validation |
| Chỉ scan current object version | Old raw versions còn | Version-aware inventory |
| Chỉ scan DB chính | Logs/CI/backup/SaaS bị bỏ | Cross-copy inventory |
| Latest event schema đại diện mọi message | Old DLQ/replay bị bỏ | Versioned topic coverage |
| Scanner API 200 = full success | Pagination/capability miss | Completeness checks |
| 100% field labels = protected | ACL/exports vẫn mở | Control evidence riêng |
| One score để chấm mọi team | High-risk gap bị giấu | Risk buckets + unknown |
| Một freshness TTL cho mọi source | Inaccurate/stale | Per-source policy |
| Snapshot biến mất => asset deleted | Data outage nhầm xóa | Lifecycle verification |
| Label mismatch tự hạ source | Sensitive sink bị Public | Data owner/transform review |
| Alert chỉ báo % giảm | Không thấy public critical file | Risk/event triggers |
| Không theo dõi time-to-classify | Ephemeral exposure ẩn | Time-based metrics |
| Metrics labels là raw file paths | Metadata/PII leak | Aggregate labels |
| Finding lưu matched secret | Monitoring tự gây leak | Metadata-only evidence |
| Ticket Closed từ accepted API | Remediation chưa chắc | Provider readback |
| Positive tests bị bỏ | Monitoring quá hạn chế | Healthy data flow tests |
| Không thấy alert = không có issue | Pipeline có thể chết | Scan/exporter heartbeat |
| Ngưỡng ví dụ thành chuẩn pháp lý | Sai governance | Approved risk-based SLO |
| Exempt không có expiry | Permanent blind spot | Scoped exceptions |
| Không quan sát external vendor | False universal claim | Pending/Unknown recipient |

## 46. Bài tập tình huống và gợi ý

### A. 100/100 bảng đã gắn nhãn nhưng 15 cột mới chưa được review

**Hỏi:** Dashboard nào đúng?

**Gợi ý:** Asset-level label coverage có thể là 100% trong population đã biết, nhưng field-level valid coverage thấp hơn; báo rõ denominator và schema delta.

### B. SaaS connector trả 403, số asset giảm

**Hỏi:** Có thể coi những assets biến mất đã xóa?

**Gợi ý:** Không. Source unreachable; giữ last known snapshot với stale flag, report Unknown coverage và owner repair.

### C. Hệ thống gán PUBLIC hàng loạt để đạt 99%

**Hỏi:** Số này có chứng minh đúng classification?

**Gợi ý:** Không. Check provenance, owner approval, detector QA và downgrade governance.

### D. Một bucket nhỏ có Restricted credential chưa nhãn

**Hỏi:** Có cần ưu tiên dù weighted coverage cao?

**Gợi ý:** Có. High-risk finding/potential exposure cần xử lý theo incident policy, không chỉ nhìn %.

### E. Regex không tìm thấy PII trong file scan

**Hỏi:** Có thể ghi VERIFIED_PUBLIC?

**Gợi ý:** Chưa. Detector false negatives, scan modality, source context và owner review cần được xét.

### F. Email subject được quét nhưng attachment là hình

**Hỏi:** Scan complete chưa?

**Gợi ý:** Chưa nếu content inspection policy yêu cầu; report text-only/attachment-unscanned, Unknown.

### G. Bảng đã Confidential nhưng event mirror sang partner mất nhãn

**Hỏi:** Metric nào phát hiện?

**Gợi ý:** Lineage/label propagation coverage và recipient approval, tách source label metric.

### H. Cùng field được copy sang backup ba lần

**Hỏi:** Nên tính bốn lần không?

**Gợi ý:** Tùy unit contract. Logical source-field coverage đếm một, physical copy/lifecycle coverage có thể đếm bốn với clear identifiers.

### I. Schema registry báo event v2 compatible nhưng thêm raw phone

**Hỏi:** Có chấp nhận chỉ vì wire-compatible?

**Gợi ý:** Không. Privacy/recipient/classification review phải độc lập.

### J. Snapshot đạt 90% nhưng có 2 nguồn chưa từng scan

**Hỏi:** Có thể viết “90% dữ liệu công ty đã phân loại”?

**Gợi ý:** Không. Chỉ “90% eligible observed units” và source coverage gaps.

### K. Một nguồn mới làm denominator tăng gấp đôi

**Hỏi:** Coverage giảm là hiệu quả kém?

**Gợi ý:** Chưa chắc. Report discovery expansion, absolute verified count, scope changes và trends like-for-like.

### L. API status field valid nhưng mọi user có thể export raw CSV

**Hỏi:** Classification complete có nghĩa protected?

**Gợi ý:** Không. Enforcement/effective access và export action riêng.

### M. Dashboard Prometheus không có series nào

**Hỏi:** Nên báo 100% vì không có unclassified?

**Gợi ý:** Không. Missing telemetry/zero denominator phải là N/A/alert.

### N. Data owner approve declassification sau aggregation

**Hỏi:** Có tự coi output Public?

**Gợi ý:** Cần valid transform evidence, small-cell/inference risk và approved output classification.

### O. Outbox replay khôi phục deleted contact từ event cũ

**Hỏi:** Cần kiểm gì?

**Gợi ý:** Copy lineage/retention, current deletion registry, tombstones và restore/replay gates.

### P. Security scanner lưu matched phone nguyên văn trong Slack alert

**Hỏi:** Vấn đề?

**Gợi ý:** Alert tạo bản sao dữ liệu mới. Dùng category/count/opaque evidenceRef và access-controlled details.

## 47. Mô hình trưởng thành và lộ trình rollout

### 47.1. Cấp 0: Không có denominator đáng tin

Các team tự báo % từ spreadsheets hoặc scanner results, không biết planned sources, asset identities, versions, owner hay unknown. **Việc đầu tiên:** định nghĩa scope, metric contract và source inventory, không mua thêm dashboard màu đẹp.

### 47.2. Cấp 1: Inventory và labeled assignment

Có source registry, labels cơ bản và owners cho production tables/buckets. Báo assignment coverage và unknowns theo source. Bắt đầu phát hiện credentials/PII trong high-risk surfaces trước.

### 47.3. Cấp 2: Verified classification và freshness

Có taxonomy version, provenance, inherited rules, conflicts, stale invalidation, manual review, field-level QA và per-tier coverage. Metric không còn coi “có tag” là verified.

### 47.4. Cấp 3: Cross-copy propagation và control evidence

Mở rộng sang API, event, logs, backups, SaaS, nonprod và AI. Đo lineage, recipient/copy coverage, effective access/masking/DLP/retention verification; có on-call findings và time-to-classify.

### 47.5. Cấp 4: Event-driven/feedback learning

Có trigger theo schema/object/share, synthetic canary tests, classifier QA drift, incident integration, owner feedback, business risk prioritization, stable SLO và reconciling runtime data flows. Vẫn báo known limitations và không hứa perfect detection.

### 47.6. Thực hiện theo risk-first

Không cần quét từng file low-value trước khi giải quyết một public Restricted dataset. Bắt đầu từ high-risk sources và nơi export/share/restore, rồi mở rộng scope có kiểm soát.

## 48. Checklist thiết kế metric và báo cáo

### 48.1. Định nghĩa

- [ ] Mỗi metric có name/version, unit_kind, approved scope, population.
- [ ] Numerator và denominator ghi rõ bằng công thức.
- [ ] Zero denominator = N/A, không giả 100%.
- [ ] Snapshot time, taxonomyVersion, policyVersion và freshness có thể đối soát.
- [ ] Định nghĩa label assigned vs valid verified vs enforced riêng.
- [ ] Kế thừa/manual/auto-proposed/conflicted/stale/Unknown được phân biệt.
- [ ] Exempt có owner/scope/expiry và được báo riêng.
- [ ] Risk weights có owner/policy; không gán Unknown = LOW mặc định.

### 48.2. Inventory và chất lượng

- [ ] Có planned sources kể cả connector fail/403.
- [ ] Scan mode metadata/content/sampled/field được ghi đúng.
- [ ] Pagination/rate limit/partial scans có health evidence.
- [ ] Asset/field/version identity được dedup theo unit contract.
- [ ] Dynamic schema, free text, images, encrypted files có Unknown handling.
- [ ] High-risk fields được phân loại tại đúng độ hạt cần enforce.
- [ ] Labels có trusted provenance, review và invalidation triggers.
- [ ] Gold-set QA/false negatives được giám sát riêng với coverage.

### 48.3. Cross-copy và policy

- [ ] API/event/warehouse outputs có source-to-sink lineage.
- [ ] Kafka keys/headers/old schema/DLQ được review.
- [ ] Logs/APM/CI/test artifacts nằm trong source inventory thích hợp.
- [ ] Backups/object versions có label/retention/hold/copy refs.
- [ ] AI/RAG index/source ACL/derived classification có lineage.
- [ ] External partners/SaaS recipients và exports có review scope.
- [ ] Enforcement evidence được báo riêng classification metadata.
- [ ] Delete/restore/replay không biến mất khỏi tracking chỉ vì source row deleted.

### 48.4. Dashboard

- [ ] Hiển thị source scan health, eligible population, valid %, Unknown.
- [ ] Hiển thị high-risk tier và worst unclassified exposure age.
- [ ] Hiển thị trends với scope delta, không so snapshot khác unit/policy.
- [ ] Alerts về public sensitive exposure độc lập từ overall %.
- [ ] Metrics labels không chứa PII, raw paths, object names hay secrets.
- [ ] Dashboard drill-down có role/tenant/purpose scopes và export permission.
- [ ] Missing exporter/data không được tô xanh.
- [ ] Report nêu evidence coverage, uncertainty và next action.

## 49. Checklist vận hành và điểm kết luận

### 49.1. Trước khi chạy scan

- [ ] Scope registry, owner và taxonomy được xác nhận.
- [ ] Connector IAM và scan capabilities được kiểm tra.
- [ ] Phạm vi content inspection có authority, không copy raw tùy tiện.
- [ ] Sampling có thiết kế và được ghi rõ nếu dùng.
- [ ] SnapshotRef, watermark và source freshness objectives được chốt.
- [ ] Có fallback khi source unreachable/partial; không thu hẹp denominator giả.

### 49.2. Khi tính toán

- [ ] Canonical identity/duplicate/version và unit_kind hợp lệ.
- [ ] Classification states mutually exclusive theo metric contract.
- [ ] Nhãn không trusted/stale/conflicted không được tính valid.
- [ ] C/I/A và obligations thiếu được báo đúng chiều.
- [ ] Weighting, per-tier breakdown và raw count nhất quán.
- [ ] Zero/no data được xem N/A/Unknown, không 100%.
- [ ] SQL/PromQL kết quả khớp approved source snapshot.
- [ ] Numerator không vượt denominator và exporter heartbeat còn hoạt động.

### 49.3. Khi xử lý findings

- [ ] Public high-risk data được chuyển đúng incident priority.
- [ ] Connector scan failure có platform owner và remediation.
- [ ] Manual classification/declassification có authority/SoD.
- [ ] Source label changes trigger downstream re-evaluation.
- [ ] Enforced control (ACL, masking, DLP, retention) có evidence riêng.
- [ ] Reclassification ticket chưa được coi VERIFIED trước source readback.
- [ ] Expiring exceptions có owner/deadline và re-review.
- [ ] Không log raw match/phone/credential vào finding hoặc alert.

### 49.4. Khi báo cáo và đóng công việc

- [ ] Dùng cụm “trong phạm vi known eligible units” khi có source gaps.
- [ ] Nêu planned/healthy/partial/unreachable sources rõ.
- [ ] Có eligible denominator, numerator, unit, policy và snapshot version.
- [ ] Báo full assigned/valid/high-risk metrics thay vì một số duy nhất.
- [ ] Nêu detection QA limitations và confidence hợp lý.
- [ ] Phân biệt Verified, Pending, Held, Unknown cho các copies.
- [ ] Có runtime monitoring và trigger cho schema/vendor/label changes.
- [ ] Evidence/copy files có access, retention, deletion đúng policy.
- [ ] Chỉ kết luận những gì đã quan sát và kiểm chứng.

---

**Điểm cần ghi nhớ:** **Classification coverage** không đơn thuần là đếm bao nhiêu assets có một tag. Chỉ số đáng tin cần xác định **phạm vi và mẫu số, đơn vị đếm, nguồn inventory, độ hạt field, taxonomy/policy version, provenance, freshness, nhãn kế thừa, nguồn Unknown/partial và chất lượng detector**. Báo **assigned**, **valid verified**, **high-risk/risk-weighted**, **source discovery/scan health**, **lineage/copy propagation** và **effective control coverage** thành các thước đo liên quan nhưng **không đánh đồng**. Một dashboard “đạt 97%” không được che một Restricted object public hoặc một SaaS source chưa scan. Logs, backups, CI/test data, API/events, analytics, AI/RAG và bản sao ngoài tổ chức phải được xem trong data map và retention/deletion lifecycle. Mọi finding, metric, alert và evidence cũng phải **tối thiểu hóa dữ liệu nhạy cảm**. Cuối cùng, **chỉ nói “đã bao phủ” trong phạm vi có bằng chứng**, công khai Unknown/Pending/Partial và gắn owner với hành động, thời hạn cùng lần xác minh tiếp theo.

