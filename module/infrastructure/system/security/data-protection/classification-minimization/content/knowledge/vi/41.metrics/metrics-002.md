# Classification coverage (bổ sung 2): Đo độ bao phủ phân loại dữ liệu đúng phạm vi và chất lượng

Một nền tảng thương mại có 900 bảng hoặc tài sản dữ liệu đã gắn nhãn trong catalog. Dashboard công bố **classification coverage = 99%**. Nhưng một topic DLQ mới có dữ liệu khách hàng chưa đăng ký, một cột free-text trong bảng cũ có thông tin nhạy cảm chưa được kiểm tra, object storage giữ hàng nghìn exports không có owner, và các job AI/RAG sao chép customer notes sang vector store. Mẫu số trên dashboard chỉ lấy những tài sản đã có trong catalog — các tài sản chưa được phát hiện không được đếm. Ngoài ra nhiều nhãn là giá trị mặc định **INTERNAL** được gán tự động, không có chứng cứ và đã quá thời hạn review.

Số **99%** vẫn có thể đúng theo công thức cũ nhưng **không chứng minh hạ tầng đã được phân loại đúng**. Nếu con số được dùng để quyết định masking, retention, hạn quyền, xóa dữ liệu hoặc chấp thuận một bên nhận, định nghĩa metric thiếu chặt chẽ sẽ gây ra cảm giác an toàn giả.

**Classification coverage** là thước đo phần dữ liệu hoặc tài sản trong **phạm vi phải phân loại** đã có **quyết định phân loại hợp lệ, đúng cấp chi tiết, còn hiệu lực và có provenance được chấp nhận**. Cần đo riêng **inventory/discovery coverage, label presence, verified classification coverage, classification accuracy, freshness, policy propagation, enforcement coverage** và những vùng **UNKNOWN**. Một nhãn hiện diện không tự chứng minh nhãn đúng hay controls đã chạy.

Bài là phần **bổ sung 2** cho chủ đề **Classification coverage** trong chương **Metrics** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu module là thiết kế phân loại và tối thiểu hóa dữ liệu từ kiểm kê/gắn nhãn, mục đích xử lý/phạm vi chia sẻ tới masking, hạn chế thu thập, retention, xóa và bảo vệ logs, backups, dữ liệu test. Vì vậy bài tập trung vào **thiết kế hệ thống đo, mẫu số trung thực, nguồn dữ liệu, toán học KPI, rủi ro, tự động hóa, kiểm thử và diễn giải evidence**, chứ không chỉ hiển thị phần trăm đã có nhãn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế **đơn vị đo (asset, field, record group, data flow, copy)** và ranh giới **scope, snapshot time, policy version, environment, owner** của một metric.
- Phân biệt **discovered, inventory-eligible, labeled, reviewed/verified, fresh, correct, inherited, unresolved, unknown và out-of-scope**.
- Xây công thức **coverage cơ bản, verified coverage, stale-adjusted coverage, weighted risk coverage, sink/flow coverage, accuracy và discovery gap** với mẫu số minh bạch.
- Phát hiện bẫy **đổi mẫu số, sample bias, tỷ lệ trung bình sai, label default, inheritance không kiểm chứng và coverage “xanh” khi nguồn dữ liệu mù**.
- Xây pipeline từ database/catalog, schema scanner, cloud asset discovery, queue/bucket/BI/CI inventory và owner approvals đến **metadata-only metrics**.
- Dùng **PostgreSQL SQL, PromQL, Java/Spring Boot Micrometer, YAML contract, JSON evidence, Mermaid và pseudocode** để đo/kiểm thử.
- Liên kết nhãn với **masking, RBAC/ABAC, DLP, logs, sharing, retention, deletion và backup/restore** mà không nhầm coverage với hiệu quả enforcement.
- Định nghĩa **alert về nhãn thiếu, nhãn cũ, drift, nguồn discovery lỗi, critical path chưa phân loại** và runbook có owner.
- Thực hiện **100 tình huống kiểm thử**, một case study đa tenant, bài tập và checklist; báo cáo những khu vực **PARTIAL/UNKNOWN** thay vì đưa ra một khẳng định an toàn tuyệt đối.

> **Nguyên tắc cốt lõi:** Coverage là thước đo trạng thái **với phạm vi và phương pháp cụ thể**, không phải chứng chỉ an toàn hay tuân thủ luật. Các trọng số, ngưỡng, deadline, nhãn và tên policy trong ví dụ là **giả lập**; phải được data owner/privacy/security xác nhận theo thực tế. Không sao chép raw PII, keys, free text hoặc dữ liệu production sang công cụ metrics để tính coverage.

## 1. Vì sao cần phần bổ sung 2 về coverage?

Một dashboard theo dõi “có nhãn hay chưa” thường gặp ba vấn đề:

1. **Mẫu số thiếu:** Chỉ đếm assets catalog đã khám phá; một S3 bucket mới hoặc DLQ ngoài catalog không được tính.
2. **Tử số quá rộng:** Bất kỳ nhãn nào, kể cả UNKNOWN/UNCLASSIFIED hoặc nhãn tự tạo theo default, đều được ghi “classified”.
3. **Không kiểm chất lượng:** Nhãn được gắn trước khi schema thay đổi, chưa được owner review, hoặc thuộc mức thấp hơn nội dung thực.

Bổ sung 2 mở rộng sang **mức độ tin cậy, vòng đời, nguồn gốc và quan hệ với data flow/control**, là điều kiện để một KPI có thể điều khiển hành động.

### 1.1. Điều bài này không giả định

Không giả định người học đã hoàn thành một bài “bổ sung 1”; kiến thức nền được trình bày đủ để sử dụng độc lập. Không suy đoán một taxonomy pháp lý hay khung retention áp dụng chung mọi doanh nghiệp.

### 1.2. Một con số cần có câu giải thích

Thay vì:

> Classification coverage = 99%

Nên báo:

> Trong ảnh chụp inventory đã hợp nhất lúc T, 920/1.000 assets in-scope có nhãn được công nhận; 780 được xác minh trong thời hạn review, 140 nhãn thiếu evidence hoặc quá hạn; 60 chưa có nhãn và 20 trường hợp UNKNOWN/DISPUTED. Discovery gồm 6/7 connectors healthy; một vùng object archive chưa xác minh. **Verified classification coverage trên các assets đã biết = 78%; coverage toàn môi trường còn PARTIAL**.

Con số trong ví dụ giả định, không phải thống kê thực tế.

## 2. Hệ thuật ngữ: classification khác controls

| Thuật ngữ | Định nghĩa | Có được tính là verified? |
|---|---|---|
| DISCOVERED | Asset được một nguồn discovery phát hiện | Chưa |
| INVENTORIED | Asset có canonical ref, source, owner hoặc trạng thái quản trị | Chưa chắc |
| IN_SCOPE | Asset nằm trong chính sách cần đo | Điều kiện mẫu số |
| LABEL_PRESENT | Có giá trị classification không rỗng | Chưa chắc |
| UNCLASSIFIED | Chưa có nhãn được chấp nhận | Không |
| UNKNOWN | Không rõ class hoặc nguồn không đủ chứng cứ | Không |
| AUTO_CANDIDATE | Nhãn máy gợi ý, chưa qua quy tắc acceptance | Thường chưa |
| INHERITED | Nhãn được kế thừa từ parent/source | Chỉ khi policy lineage cho phép và còn đúng |
| REVIEWED | Owner/reviewer đã kiểm theo quy trình | Có thể, nếu còn hiệu lực |
| VERIFIED | Nhãn được chấp nhận, đúng granularity, provenance và freshness | Có |
| STALE | Nhãn hoặc evidence quá hạn / thay schema mà chưa recheck | Không tính vào verified-current |
| DISPUTED | Có xung đột giữa nguồn/owner/scanner | Không, cần review |
| OUT_OF_SCOPE | Loại trừ với lý do và người duyệt | Không thuộc mẫu số; vẫn phải inventory |
| CONTROL_ENFORCED | Chính sách downstream đã áp dụng đúng ở runtime | Metric riêng |

### 2.1. Có nhãn ≠ nhãn chính xác

Một cột chứa contact email nhưng được gắn PUBLIC là **labeled**, có thể được **reviewed** bởi người nhầm lẫn, nhưng **không đúng**. Vì vậy phải đo thêm **accuracy/quality sampling** và xử lý misclassification severity cao.

### 2.2. Đã phân loại ≠ đã hạn quyền

Một dataset CONFIDENTIAL có thể bị S3 ACL public, một field SECRET có thể đi vào log hoặc CI artifact. Classification coverage chỉ đo **knowledge and decision metadata**. Policy enforcement, access risk và observed exposures cần metric khác.

### 2.3. Thứ tự ưu tiên trạng thái

Nếu nhãn từng VERIFIED nhưng schema thêm sensitive field, status có thể trở thành NEEDS_REVIEW/STALE; không giữ nguyên verified-current do nhãn cũ còn lưu. Một default INTERNAL mới tạo không được “điểm cộng” nếu policy yêu cầu field-level review.

## 3. Thiết kế đơn vị đo: không lấy mọi thứ làm một asset

Một hệ có thể chứa:
- Business data product.
- Database/schema/table/column.
- Kafka topic và từng message field.
- Object bucket/prefix/object/data set.
- File export và attachment.
- Log source, event attribute, trace baggage.
- Search index, document, RAG chunk, embedding collection.
- Cache namespace/key pattern.
- CI fixture, test dump và report artifact.
- Replica, backup, vendor data copy.

### 3.1. Đếm asset-level

Phù hợp để đánh giá **inventory governance**: mỗi table/dataset/topic/bucket có nhãn được phê duyệt. Nhưng một table có 200 cột và một table 2 cột đều có trọng lượng 1.

### 3.2. Đếm field-level

Phù hợp với **masking, property authorization, schema contracts**: một cột mới rất nhạy cảm phải được xem xét dù table đã labeled. Nhưng fields trong JSON động, unstructured note hoặc file có thể không có schema cố định.

### 3.3. Đếm flow-level và copy-level

Phù hợp cho **data-sharing, DLP, retention và deletion**: một source đã classified không làm Kafka retry/DLQ, BI export hoặc vendor copy tự đúng. Cần **copy lineage**, recipient, class inheritance và policy propagation.

### 3.4. Tránh trộn đơn vị trong một mẫu số

Nếu cộng 1.000 columns, 20 buckets và 50 topics vào “1.070 assets”, số tăng/giảm khi chỉ đổi cách đếm. Tách:
- Asset classification coverage.
- Field classification coverage.
- Critical data-flow coverage.
- Copy classification coverage.
- Owner/purpose/retention metadata completeness.

Bảng tổng hợp phải nêu rõ đơn vị và denominator.

## 4. Inventory/discovery coverage là metric đầu vào

Không có **known inventory**, không có mẫu số đáng tin. Một catalog có thể bỏ sót shadow S3 bucket, unregistered app, new Kafka topic, cloud log sink hoặc third-party subprocessor.

~~~mermaid
flowchart LR
    A["DB schema crawlers"] --> G["Canonical inventory"]
    B["Cloud resources / IAM"] --> G
    C["Kafka topics + consumers"] --> G
    D["Files / BI / search"] --> G
    E["CI / test / log assets"] --> G
    F["Vendor and data-flow register"] --> G
    G --> H["Dedup + scope + owner validation"]
    H --> I["Classification decisions and provenance"]
    I --> J["Coverage and quality calculator"]
    K["Connector health/lag"] --> J
    L["Approved policies/taxonomy"] --> J
    J --> M["Metrics/alerts/safe evidence"]
~~~

### 4.1. Discovery sensor health

Một connector SQL crawler chưa chạy 7 ngày có thể khiến coverage “ổn định” vì không phát hiện cột mới. Cần đo **lastSuccessfulScan, scanScope, errors, expected sources, missing sources và schema drift**, không chỉ số assets.

### 4.2. Phạm vi đã biết vs phạm vi thực

Không thể chứng minh 100% coverage toàn tổ chức nếu không thể khám phá mọi nơi. Có thể nói:
- **Known-inventory coverage:** tỷ lệ trên các tài sản trong snapshot inventory đã biết.
- **Discovery health:** tỷ lệ sources/connectors expected đang quan sát và độ mới.
- **Unassessed scope:** những nguồn/region/vendors chưa có evidence.

Không nhân hai tỷ lệ rồi gọi là global truth nếu hai mẫu số không tương thích.

### 4.3. Canonical asset identity

Một table được thấy bởi JDBC crawler và ETL registry không được đếm hai lần. Cần canonical ref ổn định theo **environment, account/project, region, system, namespace, object type, resource identity/version**. Nhưng identity key vẫn phải tránh raw customer identifiers.

### 4.4. Không lấy catalog hiện tại che lịch sử

Nếu asset bị drop/renamed hoặc team bỏ asset chưa classified khỏi catalog, denominator giảm và KPI tăng giả tạo. Ghi **inventory snapshot delta, additions, removals, rename/move mappings và approved out-of-scope reasons**.

## 5. Chốt mẫu số (denominator) theo hợp đồng metric

Định nghĩa tại thời điểm T:

- **E(T)**: tập canonical assets được discovery, nằm trong phạm vi chính sách và còn áp dụng tại T.
- **C(T)**: tập assets thuộc E(T) có label được hệ thống công nhận.
- **V(T)**: tập assets thuộc E(T) có classification **được xác minh và còn hiệu lực**.

Với mẫu số không rỗng:

~~~text
Label presence coverage(T) = 100 * |C(T)| / |E(T)|

Verified classification coverage(T) = 100 * |V(T)| / |E(T)|

Unverified / unknown count(T) = |E(T) \ V(T)|

Missing label count(T) = count(assets in E without label)

Stale or disputed count(T) =
    count(assets in E with invalid / outdated / disputed decision)
~~~

Phép trừ tập hợp ở đây là toán học. Nếu denominator = 0, kết quả là **N/A/NO_IN_SCOPE_ASSETS**, không mặc định 100% hoặc 0%; cần kiểm inventory có thực sự rỗng.

### 5.1. Nhãn UNKNOWN không được tính như classified

Một giá trị string **UNKNOWN** hoặc **UNCLASSIFIED** trong database là trạng thái chờ phân loại, không là classification có tác dụng bảo vệ. Nếu tính tất cả non-null labels, coverage tăng giả.

### 5.2. In-scope exclusions phải minh bạch

Một asset public brochure có thể nằm ngoài metric sensitive-data classification khi chính sách yêu cầu, nhưng phải có **approved scope rule, owner, reason, expiration/review**; không để developer tự exclude assets nhiều PII vì khó phân loại.

### 5.3. Không thay đổi scope giữa hai chu kỳ mà không chú thích

T1: 80/100 verified = 80%. T2: 90/200 = 45%. Đây có thể là tăng phát hiện cloud assets chứ không phải giảm hiệu quả classification. Muốn so trend:
- So cùng frozen cohort.
- Báo cohort mới thêm và độ mới classification.
- Báo coverage theo loại hệ thống/risk.
- Gắn inventory/metric spec version.

### 5.4. Dedupe trước khi đếm

Một S3 object có 3 event records từ discovery không được tính 3 assets. Nếu một canonical asset có nhiều conflicting decisions, giữ status **DISPUTED** thay chọn một label tiện lợi.

### 5.5. Current view và historical snapshot

Dashboard hiện tại cho biết trạng thái tại T; audit cần biết **chính sách và labels đã tồn tại ở lúc request/export xảy ra**. Không dùng latest label để tự viết lại lịch sử các quyết định trước đó.

## 6. Tử số (numerator): định nghĩa verified không được lỏng

Một asset được tính vào **V(T)** khi đồng thời đạt các điều kiện được phê duyệt:

1. Asset thuộc scope và có canonical identity.
2. Classification label nằm trong taxonomy phiên bản được công nhận.
3. Decision có provenance: rule/scanner version, reviewer, source lineage hoặc reviewed inheritance path.
4. Đủ độ hạt theo policy: asset-level, field-level hoặc copy-level.
5. Bằng chứng còn hiệu lực: schema/version/last-reviewed/freshness theo data class.
6. Không có unresolved conflict hoặc suspicious reclassification.
7. Data owner/authority được xác định theo governance.
8. Đã xử lý trường hợp field mới, unstructured content hoặc derived data theo rule.

### 6.1. Tính đúng không chỉ là một timestamp review

Một reviewer có thể chấp nhận nhãn PUBLIC sai; chỉ vì có **reviewedAt** chưa đảm bảo accuracy. Có thể tính verified coverage theo acceptance protocol rồi **quality assurance sampling** và **critical misclassification rate** riêng.

### 6.2. Review cần độc lập khi nhãn nhạy cảm

Rule gắn PUBLIC cho unstructured data có thể không nên auto-approve; tăng classification level hoặc demote SECRET xuống INTERNAL có thể yêu cầu reviewer khác. Acceptance theo risk và approval policy, không một quy trình chung cố định.

### 6.3. Decision với evidence stale

Một column được scan vào T0, schema thêm cột ở T1, dashboard ở T2 không được giữ nguyên verified count nếu policy yêu cầu re-evaluation. Dùng **schemaFingerprint/sourceVersion, policyVersion, reviewedAt, expiresAt**.

### 6.4. Granularity đúng phạm vi

Một bucket tagged CONFIDENTIAL không tự chứng minh mọi object được phân loại theo data category/retention đúng. Coverage asset-level có thể pass trong khi field/copy coverage vẫn partial.

## 7. Đếm cái gì cho asset, field, flow và copy?

| Metric | Mẫu số | Tử số | Dùng để |
|---|---|---|---|
| Asset coverage | In-scope canonical assets | Verified current asset decisions | Catalog governance |
| Table coverage | In-scope tables/views | Valid table classifications | DB visibility |
| Field coverage | In-scope columns/paths | Valid field decisions | Masking/projection |
| Unstructured coverage | Files/docs/corpus units theo manifest | Reviewed content class | DLP/file handling |
| Flow coverage | Registered in-scope source→sink edges | Valid inherited/re-evaluated class + recipient | Sharing control |
| Copy coverage | Known in-scope copies | Verified compatible classification | Retention/deletion |
| Owner coverage | Assets needing owner | Valid accountable owner | Governance |
| Purpose coverage | Assets/flows needing purpose | Approved purpose ref | Minimization |
| Retention mapping | Copies needing lifecycle policy | Correct policy ref & T0 rule | Expiry/deletion |
| Freshness coverage | Required decisions | Valid review within window | Schema drift |
| Discovery coverage | Expected connectors/assets from authoritative baseline | Healthy/observed | Denominator confidence |

### 7.1. Một phần trăm không thay được nhiều metrics

Asset coverage 100% và field coverage 70% cùng đúng nếu phần lớn tables có nhãn nhưng các cột mới chưa phân loại. Báo cả hai với định nghĩa, không chọn số đẹp hơn.

### 7.2. Số lượng bản ghi không phải quality weight mặc định

Một table có hàng tỷ rows nhưng nhãn thấp sai có thể rủi ro lớn; dùng row count để weight không trực tiếp phản ánh độ nhạy hoặc reachability. Có thể dùng volume như **một chiều risk** sau khi owner phê duyệt, không mặc định.

### 7.3. Khi asset nở ra thành nhiều copies

Không chỉ nói “source table verified”. Cần record **main topic, DLQ, backups, BI staging, APM logs, vendor storage** có classification inherited/review và lifecycle riêng. Metric lineage edges giúp tìm vùng phân loại không truyền tới.

## 8. Weighted coverage: đo rủi ro thay vì đếm đồng đều

Một metadata topic public và một raw customer database không nhất thiết có cùng risk. Tạo **risk weight** cho từng in-scope asset theo policy owner.

~~~text
Weighted verified coverage =
    100 * sum(weight_i for eligible asset i with verified label)
        / sum(weight_i for every eligible asset i)

Weighted unverified risk share =
    100 * sum(weight_i for eligible asset i not verified)
        / sum(weight_i for every eligible asset i)
~~~

Ví dụ trong inventory synthetic:

| Asset | Weight giả định | Verified |
|---|---:|---|
| Public marketing page | 1 | Có |
| Application feature flags | 1 | Có |
| Booking table | 8 | Có |
| Customer notes export | 10 | Không |
| Support DLQ | 8 | Không |
| Security audit aggregate | 3 | Có |

Unweighted verified = 4/6 ≈ 66,7%; weighted verified = (1+1+8+3)/(1+1+8+10+8+3) = **13/31 ≈ 41,9%**. Bộ trọng số là minh họa, không phải thang chuẩn.

### 8.1. Weight phải do governance xác nhận

Một mô hình có thể xét:
- Classification severity/sensitivity.
- Data subject volume và khả năng liên kết.
- Access reachability và recipient exposure.
- Control criticality hoặc regulator/contract obligations.
- Data persistence/backup/vendor proliferation.
- Business impact nếu underclassification.

Không dùng biến volume đơn độc để đếm risk. Không cho phép team đổi weights không có review chỉ để làm KPI xanh.

### 8.2. Weight unknown không được bỏ khỏi mẫu số

Nếu asset chưa classified, **risk weight không nên tự bằng 0**. Có thể dùng conservative risk tier tạm theo source/environment và báo **weight uncertainty**; critical unknown nên được review, không tạo incentive không khám phá tài sản nhạy cảm.

### 8.3. Một tỷ lệ risk-weighted không thể thay critical gaps

Nếu weighted coverage = 98% nhưng đúng một SECRET data flow external vẫn UNKNOWN, release gate có thể phải FAIL theo policy. Dùng **critical veto metrics** và danh sách high-risk unverified paths.

### 8.4. Không nhân ratios từ hai bộ dữ liệu khác nhau

Weighted coverage và discovery-health ratio có thể dùng tập nguồn khác nhau. Nhân 99% × 95% ra “94,05% toàn doanh nghiệp” không đáng tin nếu không định nghĩa xác suất/mẫu số tương thích. Báo từng metric và confidence context.

## 9. Classification freshness: nhãn có thể đã đúng nhưng nay stale

Khi schema và data flow đổi, classifier cần re-evaluate. Một nhãn 2 năm tuổi có thể vẫn đúng trên immutable document, trong khi nhãn 2 ngày tuổi có thể stale nếu cột mới xuất hiện.

### 9.1. Freshness dựa sự kiện

- New column/JSON path/unstructured document format.
- New data class/purpose hoặc label taxonomy version.
- New consumer/recipient/region, transfer route.
- New access pattern và retention obligations.
- Data sample/profile drift qua scanner có quyền.
- AI/RAG ingestion hoặc embedding model/process mới.
- Incident finding hoặc misclassification confirmed.

### 9.2. Review deadline theo rủi ro

Không đặt một TTL review chung cho mọi class. Owner phê duyệt window theo criticality/rate of change. Một nhãn critical cần re-verify ngay sau schema change dù chưa tới deadline lịch.

### 9.3. Freshness formula

~~~text
Current verified(asset, T) =
    label accepted
    AND owner and evidence valid
    AND schemaVersion compatible
    AND taxonomy/policyVersion compatible
    AND reviewDeadline >= T
    AND no blocking drift/conflict
~~~

Đây là tiêu chí kiểm chất lượng. Nếu chính sách quy định review deadline exclusive, cần nhất quán inclusive/exclusive; không mặc định cùng một quy tắc mọi doanh nghiệp.

### 9.4. Không xóa nhãn cũ khỏi lịch sử

Mark STALE và retain decision lineage tối thiểu theo policy, để auditor hiểu quyết định tại thời điểm trước khi drift; không dùng nhãn mới áp ngược cho một transfer cũ.

## 10. Classification accuracy: coverage cao có thể sai nhiều

Accuracy thường không quan sát trực tiếp toàn bộ dữ liệu. Cần **review sample và error taxonomy**:

- **False negative:** Sensitive content bị gắn PUBLIC/INTERNAL quá thấp.
- **False positive:** Public content gắn CONFIDENTIAL/SECRET quá cao.
- **Correct classification:** Khớp reference determination đã review.
- **Ambiguous/unknown:** Không đủ evidence, taxonomy thiếu lớp, conflicting reviewers.
- **Granularity error:** Asset-level label đúng tổng quát nhưng field-path sai/thiếu.
- **Propagation error:** Source đúng nhưng copy/flow mất nhãn.

### 10.1. Không trộn accuracy với completeness

100/100 assets đều có nhãn = 100% label presence; nếu 10 bị gắn nhầm → accepted accuracy có thể thấp hơn, còn critical false negatives đặc biệt đáng quan tâm. Đo các trục độc lập.

### 10.2. Reference review cũng có sai số

Con người không phải absolute oracle. Với contentious labels, áp dual review/appeal, sampling stratified và policy authority. Chấp nhận sample benchmark có limitations, không tuyên bố detector recall toàn dữ liệu từ một lần scan.

### 10.3. Sampling theo rủi ro

Lấy random sample đồng đều có thể bỏ sót ít assets SECRET; nên có stratified samples theo data class, source, environment, owner, automation method, age và label conflict. Nếu oversample high risk, weighted estimates phải điều chỉnh sampling probabilities khi tính population-level accuracy.

### 10.4. “Unknown” là signal, không nên bị trừng phạt sai cách

Nếu KPI phạt UNKNOWN hơn mislabeled PUBLIC, team có incentive gắn nhãn thấp để “đạt coverage”. Điều chỉnh incentives: chấp nhận **REVIEW_PENDING** có owner/SLA; chặn high-risk use theo policy; không để unknown bị hiểu như PUBLIC.

## 11. Taxonomy và propagation theo data lineage

Một hệ có labels PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED/SECRET; một hệ khác có taxonomy riêng. Điều quan trọng là **một classification taxonomy được governance công nhận** với semantics, precedence và version.

### 11.1. Inheritance không phải “copy label rồi xong”

Nguồn CONFIDENTIAL sang một export có thể giữ nhãn tương đương nếu nội dung giống; một aggregate đã được de-identify đúng có thể đủ điều kiện classification khác, nhưng phải có **transformation proof và approval**. Ngược lại, join nhiều source có thể nâng độ nhạy.

### 11.2. Label inheritance theo flow

~~~mermaid
flowchart TD
    A["Customer source: CONFIDENTIAL"] --> B["Approved field projection"]
    A --> C["Raw CDC / outbox"]
    C --> D["Main broker topic"]
    D --> E["Retry / DLQ"]
    B --> F["Monthly aggregate"]
    F --> G{"Approved reclassification?"}
    G -- "Yes with evidence" --> H["Derived classification"]
    G -- "No/unknown" --> I["Preserve source sensitivity / review"]
    D --> J["Vendor recipient"]
    K["Lineage, purpose, policy and version"] --> G
    K --> J
    L["Coverage auditor"] --> B
    L --> C
    L --> E
    L --> H
    L --> I
    L --> J
~~~

### 11.3. Unknown parent/classification

Nếu source field UNKNOWN, downstream copy không được auto đánh PUBLIC. Có thể apply conservative classification và restrict/owner review theo chính sách, ghi source provenance.

### 11.4. Multi-source joins

Một view kết hợp email, location và timestamps có thể nhạy cảm hơn từng source. Chỉ lấy “min source label” là lỗi; dùng approved propagation/combination rules, kiểm bằng synthetic cases.

### 11.5. Retention và recipient không đồng nhất label

Copy classification kế thừa có thể đúng nhưng retention trigger/recipient authorization khác. **Classification coverage** không chứng minh copy đã có approved purpose, masking, RLS, DLP hay deletion schedule; dashboard liên kết metrics khác để không overclaim.

## 12. Kết nối coverage với data minimization và lifecycle

Thước đo hữu ích khi hỗ trợ quyết định:

| Domain | Cần classification coverage ở mức nào? | Metric kiểm soát bổ sung |
|---|---|---|
| Collection minimization | Form/input paths, source assets | Unnecessary fields collected |
| Processing minimization | ETL columns, query/feature paths | Purpose scope conformance |
| Sharing minimization | Source→recipient edges | Approved recipient/field contract |
| RBAC/ABAC | Table/record/field labels | Access-denial/enforcement tests |
| Masking/redaction | Sensitive field paths | Runtime masking test pass |
| Logging | Event/log attributes, traces | Raw PII leakage findings |
| Test data | Fixtures, preview DBs, CI artifacts | Production-derived data provenance |
| Retention | Every persisted copy, T0/policy | Expired-purpose use/disposal |
| Deletion | Source and derived copy inventory | Per-sink verified disposition |
| AI/RAG | Documents/chunks/embeddings/prompts | Source ACL/prompt egress tests |
| Backup/restore | Snapshot/archive and copy lineage | Restore reappearance barrier |
| Vendor processing | Outbound flow, recipient copy | Contract/attestation status |

### 12.1. Ví dụ hai KPI cùng cần

**Field classification coverage = 96%** nhưng **masking enforcement coverage = 78%**. Điều này có thể nghĩa là biết dữ liệu nào nhạy cảm nhưng chưa bảo vệ tất cả runtime paths. Hai metric cần dùng với nhau, không suy masking từ classification.

### 12.2. Mối quan hệ với retention

Một record được labeled đúng nhưng không có T0/retention policy vẫn là lỗ hổng vòng đời. Classification giúp chọn retention policy, nhưng KPI phải tách **classification verified** khỏi **copy retention mapping completeness**.

### 12.3. Tránh scan quá mức để tăng coverage

Không thu raw PII vào catalog/dashboards chỉ để tìm loại dữ liệu. Ưu tiên metadata, schema tags, restricted scanning tại nguồn, sampled synthetic fixtures và safe decision outputs. Coverage improvement không được tạo new data exposure.

## 13. Thiết kế data model: canonical inventory và verdict

Một hệ thống đo coverage không nên lấy mọi tag trong cloud làm “classification truth”. Có hai lớp dữ liệu:

**Lớp inventory:** đã phát hiện tài sản nào, thuộc scope nào, owner nào, source/region/environment nào, schema version và discovery health ra sao.

**Lớp classification verdict:** có quyết định nào được công nhận, do ai/rule nào, dựa trên evidence nào, áp dụng cho granularity nào, khi nào hết hiệu lực và có xung đột không.

### 13.1. Metadata tối thiểu cho asset

| Field | Ý nghĩa | Lưu ý |
|---|---|---|
| assetRef | Canonical opaque identity | Không chứa subject/customer ID |
| assetKind | TABLE, COLUMN, TOPIC, FILE_SET... | Enum được chuẩn hóa |
| environment | PROD, STAGING, TEST | Không dùng arbitrary string |
| sourceSystemRef | DB/Cloud/Broker owner | Bắt buộc provenance |
| dataOwnerRef | Team chịu trách nhiệm | Có thể UNKNOWN, tạo ticket |
| discoveredAt | Lần đầu phát hiện | Không tự có verified label |
| lastSeenAt | Lần cuối nguồn nhìn thấy | Phải hiểu connector health |
| inventorySnapshotRef | Phiên bản census | Không thay lịch sử |
| inScope | Áp chính sách tại snapshot | Exclusion có approval |
| schemaFingerprint | Hash schema có policy | Không băm raw PII values |
| sourceVersion | Version của object/schema | Cho drift tests |
| riskTier | Tier tạm có approval | UNKNOWN không mặc định weight 0 |

### 13.2. Metadata tối thiểu cho decision

| Field | Ý nghĩa |
|---|---|
| targetRef | Canonical asset/field/copy ref |
| taxonomyRef | Taxonomy/levels phiên bản đã review |
| label | Public/Internal/Confidential... hoặc UNKNOWN |
| decisionStatus | PROPOSED/ACCEPTED/DISPUTED/STALE/REVOKED |
| decisionSource | MANUAL, RULE, APPROVED_INHERITANCE, SCANNER |
| classifierVersion | Rule/model/engine ref khi có |
| decisionVersion | Số/ID để truy lịch sử |
| reviewerRef | Data owner/reviewer hoặc policy acceptance authority |
| approvedAt | Thời điểm quyết định có hiệu lực |
| reviewDueAt | Thời hạn review nếu policy áp dụng |
| evidenceRef | Safe link tới restricted evidence, không raw sample |
| sourceFingerprint | Schema/content-class fingerprint theo policy |
| lineageRef | Ref tới quyết định parent nếu inherited |
| conflictState | No conflict hoặc unresolved disagreement |

### 13.3. Sự khác nhau giữa decision events và current verdict

Một asset có thể được scanner gán CONFIDENTIAL, owner gán PUBLIC, rồi review sửa thành RESTRICTED. Lưu lịch sử **append-only decision events** khi cần audit, nhưng metric dùng một **current resolved verdict** theo authority, có conflict detection. Không lấy record cuối cùng bất kỳ làm truth khi nhiều nguồn bất đồng.

### 13.4. Versioned snapshot giúp so sánh công bằng

Khi inventory cập nhật liên tục, query coverage có thể đếm asset vừa xuất hiện mà verdict chưa kịp tạo; không phải bug nếu lifecycle cho phép delay, nhưng phải ghi **snapshot watermark và reconciliation lag**. Không trộn asset count lúc T1 với verdict count lúc T2 rồi gọi là snapshot chính xác.

## 14. Thiết kế trạng thái và nguyên tắc reclassification

Một state machine hỗ trợ kiểm toán:

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> UNCLASSIFIED
    UNCLASSIFIED --> PROPOSED: scanner / rule
    PROPOSED --> VERIFIED: accepted with valid evidence
    PROPOSED --> DISPUTED: conflicting sources
    DISPUTED --> VERIFIED: reviewed resolution
    VERIFIED --> STALE: schema / taxonomy drift
    VERIFIED --> REVIEW_DUE: review deadline
    REVIEW_DUE --> VERIFIED: successful recheck
    STALE --> VERIFIED: accepted re-evaluation
    STALE --> DISPUTED: contradictory result
    VERIFIED --> REVOKED: decision invalidated
    REVOKED --> PROPOSED: new evaluation
~~~

### 14.1. Các transition có ý nghĩa với KPI

- DISCOVERED tăng denominator, chưa tăng verified numerator.
- PROPOSED có thể tăng pending-review queue, không tăng verified.
- ACCEPTED/VERIFIED tăng numerator nếu current.
- STALE/REVIEW_DUE giảm current verified numerator nhưng giữ lịch sử.
- REVOKED/DISPUTED không được ghi verified.
- OUT_OF_SCOPE chỉ đổi denominator sau approved change.
- DELETE asset phải có snapshot/delta records để tránh gaming.

### 14.2. Data class tăng và giảm không đối xứng

Một scanner phát hiện số điện thoại trong field PUBLIC có thể trigger restrictive classification ngay nếu policy yêu cầu. Hạ từ CONFIDENTIAL xuống PUBLIC thường cần proof rằng transformation/de-identification có hiệu lực, approved purpose và downstream copies không còn dữ liệu cũ.

### 14.3. Inherited label có chain-of-trust

Nếu parent verdict chuyển STALE, inherited child cần re-evaluate; không giữ child verified chỉ vì cached label string vẫn đúng. Dùng versioned lineage dependencies và invalidation events.

### 14.4. Reclassification phải cập nhật control mapping

Thay label chưa đủ: nếu owner nâng class thì masking, IAM/ABAC, DLP, retention, sharing/egress, backup/restore và AI/RAG policies có thể cần cập nhật. Đo **policy propagation completion** như metric riêng; không inflate classification coverage bằng các downstream changes chưa làm.

## 15. PostgreSQL schema mẫu cho metrics có thể audit

Mô hình sau mang tính **đào tạo, dùng synthetic metadata**; không phải schema production hoàn chỉnh. Cần thêm RBAC/RLS, partition/retention, conflict review và per-source ETL trong hệ thực.

~~~sql
CREATE TABLE inventory_asset_snapshot (
    snapshot_ref TEXT NOT NULL,
    asset_ref TEXT NOT NULL,
    asset_kind TEXT NOT NULL,
    environment_code TEXT NOT NULL,
    source_system_code TEXT NOT NULL,
    owner_ref TEXT,
    in_scope BOOLEAN NOT NULL,
    scope_reason_code TEXT,
    risk_weight NUMERIC(12, 3) NOT NULL,
    source_fingerprint TEXT NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_ref, asset_ref),
    CHECK (risk_weight > 0)
);

CREATE TABLE classification_current_verdict (
    snapshot_ref TEXT NOT NULL,
    asset_ref TEXT NOT NULL,
    taxonomy_ref TEXT NOT NULL,
    label_code TEXT NOT NULL,
    decision_state TEXT NOT NULL,
    accepted_at TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ,
    source_fingerprint TEXT NOT NULL,
    evidence_ref TEXT,
    reviewer_ref TEXT,
    provenance_code TEXT NOT NULL,
    conflict_state TEXT NOT NULL,
    PRIMARY KEY (snapshot_ref, asset_ref),
    FOREIGN KEY (snapshot_ref, asset_ref)
        REFERENCES inventory_asset_snapshot(snapshot_ref, asset_ref)
);

CREATE TABLE inventory_discovery_source_health (
    snapshot_ref TEXT NOT NULL,
    connector_code TEXT NOT NULL,
    expected BOOLEAN NOT NULL,
    scan_state TEXT NOT NULL,
    last_success_at TIMESTAMPTZ,
    scope_region_code TEXT NOT NULL,
    PRIMARY KEY (snapshot_ref, connector_code)
);
~~~

### 15.1. Vì sao PRIMARY KEY là snapshot + asset?

Không dùng một row mutable làm lịch sử. Mỗi snapshot khóa canonical assets tại thời điểm đo; current_verdict trong snapshot là resolved state. Classification event history có thể lưu riêng. Đừng để retries tự tạo duplicate denominator.

### 15.2. Không lưu raw dữ liệu để tính coverage

Bảng metadata chỉ cần **source_fingerprint**, nhãn, state, owner, versions. Không lưu original email, phone, message body, SQL bound literals hoặc source file content. Evidence restricted links cần ACL/retention riêng.

### 15.3. Risk weight không thể âm hoặc zero tùy ý

Check > 0 chỉ tránh biến UNKNOWN thành weight zero, nhưng không quyết định **weight đúng**. Weight tier phải đến từ authority/model ref; nếu chưa xác minh, mark uncertainty và reviewer, không thổi phồng risk-adjusted result.

### 15.4. Schema chưa biểu diễn field-level

Đây là asset-level example. Field/flow/copy có thể dùng separate canonical tables hoặc một typed target identity kèm validated relationships, tránh nhồi tất cả vào assetKind mà không giữ source lineage.

## 16. SQL: tính label coverage, verified coverage, backlog

Query PostgreSQL dưới dùng **một snapshot** và evaluation time do caller có thẩm quyền truyền vào. Quy ước ví dụ: verdict chỉ được coi verified khi ACCEPTED, label hợp lệ, evidence/reviewer hiện diện, fingerprint khớp, không conflict và review_due_at nằm trong tương lai. Policy thật có thể chấp nhận cách review khác; phải cập nhật query theo acceptance contract.

~~~sql
WITH scoped AS (
    SELECT
        a.asset_ref,
        a.asset_kind,
        a.risk_weight,
        a.source_fingerprint,
        v.label_code,
        v.decision_state,
        v.source_fingerprint AS verdict_fingerprint,
        v.evidence_ref,
        v.reviewer_ref,
        v.review_due_at,
        v.conflict_state
    FROM inventory_asset_snapshot AS a
    LEFT JOIN classification_current_verdict AS v
      ON v.snapshot_ref = a.snapshot_ref
     AND v.asset_ref = a.asset_ref
    WHERE a.snapshot_ref = :snapshot_ref
      AND a.in_scope = TRUE
),
scored AS (
    SELECT *,
      COALESCE((
        label_code IS NOT NULL
        AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
      ), FALSE) AS has_label,
      COALESCE((
        label_code IS NOT NULL
        AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
        AND decision_state = 'ACCEPTED'
        AND conflict_state = 'NONE'
        AND evidence_ref IS NOT NULL
        AND reviewer_ref IS NOT NULL
        AND verdict_fingerprint = source_fingerprint
        AND review_due_at > CAST(:as_of AS TIMESTAMPTZ)
      ), FALSE) AS is_verified
    FROM scoped
)
SELECT
    COUNT(*) AS eligible_assets,
    COUNT(*) FILTER (WHERE has_label) AS labeled_assets,
    COUNT(*) FILTER (WHERE is_verified) AS verified_assets,
    COUNT(*) FILTER (WHERE NOT is_verified) AS not_verified_assets,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE has_label)
      / NULLIF(COUNT(*), 0), 2
    ) AS label_coverage_pct,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE is_verified)
      / NULLIF(COUNT(*), 0), 2
    ) AS verified_coverage_pct
FROM scored;
~~~

### 16.1. NULL và điều kiện boolean trong SQL

Với LEFT JOIN không có verdict, một số điều kiện Boolean SQL có thể là NULL. Trong PostgreSQL, **COUNT FILTER WHERE null** không được đếm; nhưng **WHERE NOT is_verified** với is_verified=NULL cũng không được đếm, làm mất assets. Vì vậy CTE scored phía trên đã chuẩn hóa Boolean bằng COALESCE(..., FALSE), kể cả khi asset chưa có verdict. Logic trọng tâm là:

~~~sql
-- Minh họa phần quan trọng trong SELECT của CTE scored:
COALESCE((
    label_code IS NOT NULL
    AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
), FALSE) AS has_label,

COALESCE((
    label_code IS NOT NULL
    AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
    AND decision_state = 'ACCEPTED'
    AND conflict_state = 'NONE'
    AND evidence_ref IS NOT NULL
    AND reviewer_ref IS NOT NULL
    AND verdict_fingerprint = source_fingerprint
    AND review_due_at > CAST(:as_of AS TIMESTAMPTZ)
), FALSE) AS is_verified
~~~

Test orphan/no-verdict assets phải có mặt trong denominator và NOT_VERIFIED. Không dùng **COUNT(is_verified)** để đếm TRUE vì COUNT nhận cả FALSE.

### 16.2. Denominator zero

NULLIF(COUNT(*), 0) làm tỷ lệ NULL khi không có assets. UI phải hiển thị **N/A**, không parse null thành 100%, 0% hoặc bỏ hết cảnh báo inventory.

### 16.3. Đọc metric và tình trạng sensor cùng lúc

Query kết quả không biết connector bị down. Một báo cáo verified_coverage_pct=95 chỉ có nghĩa trên snapshot; cần join/đính kèm discovery health và outstanding source gaps.

### 16.4. No reviewDueAt?

Nếu policy có nhãn không yêu cầu expiry nhưng cần event-driven revalidation, schema phải biểu diễn **freshness rule type**, không tự coi NULL review_due_at là permanently valid. Mẫu đơn giản yêu cầu deadline; tránh implicit exemption.

## 17. SQL: weighted verified coverage và high-risk backlog

Dùng cùng logic CTE **scored** đã chuẩn hóa is_verified; sau đó:

~~~sql
WITH scored AS (
    SELECT
      a.asset_ref,
      a.risk_weight,
      a.asset_kind,
      COALESCE((
          v.decision_state = 'ACCEPTED'
          AND v.conflict_state = 'NONE'
          AND v.label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
          AND v.evidence_ref IS NOT NULL
          AND v.reviewer_ref IS NOT NULL
          AND v.source_fingerprint = a.source_fingerprint
          AND v.review_due_at > CAST(:as_of AS TIMESTAMPTZ)
      ), FALSE) AS verified
    FROM inventory_asset_snapshot AS a
    LEFT JOIN classification_current_verdict AS v
      ON v.snapshot_ref = a.snapshot_ref
     AND v.asset_ref = a.asset_ref
    WHERE a.snapshot_ref = :snapshot_ref
      AND a.in_scope
)
SELECT
    asset_kind,
    COUNT(*) AS assets,
    COUNT(*) FILTER (WHERE verified) AS verified_assets,
    SUM(risk_weight) AS risk_weight_total,
    SUM(risk_weight) FILTER (WHERE verified) AS risk_weight_verified,
    ROUND(
      100.0 * COALESCE(
        SUM(risk_weight) FILTER (WHERE verified), 0
      ) / NULLIF(SUM(risk_weight), 0),
      2
    ) AS weighted_verified_pct,
    COUNT(*) FILTER (WHERE NOT verified) AS review_backlog
FROM scored
GROUP BY asset_kind
ORDER BY weighted_verified_pct NULLS FIRST, asset_kind;
~~~

### 17.1. Numeric weights phải cùng mô hình

Nếu một team đổi từ weight 1–10 sang 1–100 giữa hai snapshots, trend bị gãy. Gắn weight_model_version và báo công thức/denominator; không trung bình tỷ lệ từ các mô hình khác nhau.

### 17.2. High-risk veto metric riêng

Có thể query **COUNT high-risk unverified assets** theo approved riskTier hoặc weight cutoff; đừng chỉ nhìn weighted percent. Một missing label ở outbound SECRET consumer có thể kích hoạt release blocker dù tổng coverage cao.

### 17.3. Chống gaming mẫu số

Theo dõi counts **new, removed, moved, approved excluded**. Nếu thiếu nhãn bị “archive/remove” khỏi inventory để KPI tăng, delta review sẽ báo thay đổi và owner.

## 18. Field-level và data-flow coverage: không trộn parent với child

Tạo two-layer contract:

~~~text
asset: postgres/booking/customers
asset_label: CONFIDENTIAL
field_paths:
  customer_ref: INTERNAL_LINKABLE
  email: PERSONAL_CONTACT
  phone: PERSONAL_CONTACT
  support_notes: SENSITIVE_FREE_TEXT
  last_login_at: INTERNAL_LINKABLE
asset_field_coverage: 5/5 if every required field is current verified
asset_label_coverage: 1/1
flow:
  customers.email -> reminder-service -> approved-vendor
flow_classification: PERSONAL_CONTACT
flow_purpose: BOOKING_REMINDER
recipient_policy_version: V3
copy:
  kafka:reminder-retry -> restricted-dlq
copy_label_inherited: PERSONAL_CONTACT
copy_review_state: NEEDS_REVIEW
~~~

### 18.1. Nếu table label đúng nhưng field mới UNKNOWN

Asset-level có thể vẫn PASS nếu policy chấp nhận table label và fingerprint giữ compatible; field-level không được tự PASS. Nếu policy yêu cầu all sensitive field paths, asset verdict phải STALE/REVIEW khi schema change.

### 18.2. JSON nested và unstructured files

Một JSON column có path **customer.contacts[].secondaryEmail** chưa được scan có thể yêu cầu field-path review. Một PDF/file unstructured không có column schema cần measurement unit khác: document classification decision, detected content categories và review status.

### 18.3. Flow denominator cần lineage discovery

Nếu chỉ đếm flows đã đăng ký, shadow job/vendor transfer bị bỏ. Data-flow register phải được bổ sung từ **runtime egress, cloud config, CDC, topic consumers và export jobs** theo scope được phép. Một unknown edge làm coverage partial.

### 18.4. Correct inheritance có thể được verified

Không bắt mọi child copy review thủ công nếu source lineage đủ và policy cho phép inherited classification. Tuy nhiên lineage phải có version, transformation type, destination/recipient và invalidation rule; không gắn nhãn thấp mặc định.

### 18.5. Copy-level có thể khác retention-level

DLQ đã có nhãn CONFIDENTIAL nhưng chưa có lifecycle owner/retention trigger vẫn là classification verified (nếu hợp lệ) và **retention mapping incomplete**. Không nhân đôi một failure vào tử số của classification nếu logic riêng đã đo.

## 19. Prometheus/PromQL: metrics aggregate an toàn

Đưa **aggregate snapshot counts**, không xuất một time series theo assetRef/customerRef. Ví dụ exporter định kỳ publish những gauge sau:

~~~text
data_classification_inventory_assets{
  environment="production",
  asset_kind="table",
  scope="in_scope"
} 1200

data_classification_assets{
  environment="production",
  asset_kind="table",
  state="verified"
} 960

data_classification_assets{
  environment="production",
  asset_kind="table",
  state="unclassified"
} 80

data_classification_assets{
  environment="production",
  asset_kind="table",
  state="stale"
} 160

data_classification_connector_health{
  environment="production",
  connector_type="database",
  outcome="healthy"
} 1

data_classification_snapshot_timestamp_seconds{
  environment="production",
  asset_kind="table"
} 1796060000
~~~

Các con số là synthetic demonstration. Labels như **environment, asset_kind, state, connector_type** phải lấy từ allowlist enums. Không dùng raw table names có user data, email, subject ID, full object path hoặc per-asset identity trong TSDB.

### 19.1. Verified coverage theo asset kind

~~~promql
100 *
sum by (environment, asset_kind) (
  data_classification_assets{state="verified"}
)
/
clamp_min(
  sum by (environment, asset_kind) (
    data_classification_inventory_assets{scope="in_scope"}
  ),
  1
)
~~~

**Caveat:** clamp_min bảo vệ chia zero nhưng nếu denominator=0 mà verified count không hợp lý, giá trị vẫn có thể đánh lừa. Monitor inventory consistency và hiển thị N/A/UNKNOWN khi denominator zero, không suy 0%/100% từ biểu thức này.

### 19.2. Bài toán missing series

Nếu **data_classification_assets{state="verified"}** không được emit khi count=0, ratio có thể không trả series thay vì 0. Exporter tốt nên emit **gauge zero** cho mọi allowed state/asset_kind combination trong snapshot; hoặc dùng join logic có test, không tự coi missing series là zero.

### 19.3. Chỉ hiển thị khi inventory có mẫu số

~~~promql
(
  100 * sum by (environment, asset_kind) (
    data_classification_assets{state="verified"}
  )
  /
  sum by (environment, asset_kind) (
    data_classification_inventory_assets{scope="in_scope"}
  )
)
and on (environment, asset_kind)
(
  sum by (environment, asset_kind) (
    data_classification_inventory_assets{scope="in_scope"}
  ) > 0
)
~~~

Biểu thức trên giả định hai gauge cùng snapshot và đúng labels. Nếu sensor mất tín hiệu, không có kết quả phải thành **NO_DATA/UNKNOWN**, không thành PASS.

### 19.4. Snapshot age

~~~promql
time() - max by (environment, asset_kind) (
  data_classification_snapshot_timestamp_seconds
)
~~~

Khi age vượt approved freshness SLO, báo **stale metrics** và không dùng coverage như current. Metric timestamp là timestamp của inventory/classification snapshot, không phải thời gian exporter scrape.

### 19.5. Discovery sensor health

~~~promql
data_classification_connector_health{
  environment="production",
  outcome="healthy"
} == 0
~~~

Nếu metric biến mất hoàn toàn, rule này có thể không firing. Bổ sung **up/absent, expected connector inventory**; không dùng connector label có hàng triệu dynamic values.

### 19.6. Không dùng Counter cho số assets hiện tại

Verified asset count có thể giảm khi nhãn stale hoặc inventory tăng. **Gauge** mới phù hợp current count. Counter phù hợp **classification decisions total, scan attempts total, reclassification events total**; đừng giả vờ counter luôn tăng để biểu diễn số assets current.

## 20. Java/Spring Boot Micrometer: aggregate gauges

Đoạn code minh họa dùng **Micrometer MeterRegistry** và snapshot đã được tính từ repository authoritative; không truy raw PII. Đây là skeleton cần bổ sung ingestion error handling, scheduled refresh, tests và security trong ứng dụng thực.

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

enum ClassificationMetricState {
    VERIFIED,
    UNCLASSIFIED,
    STALE,
    DISPUTED,
    REVIEW_PENDING
}

@Component
public final class ClassificationCoverageMetrics {

    private final EnumMap<ClassificationMetricState, AtomicLong> values =
        new EnumMap<>(ClassificationMetricState.class);

    public ClassificationCoverageMetrics(MeterRegistry registry) {
        for (ClassificationMetricState state
                : ClassificationMetricState.values()) {

            AtomicLong gaugeValue = new AtomicLong(0);
            values.put(state, gaugeValue);

            Gauge.builder(
                    "data_classification_assets",
                    gaugeValue,
                    AtomicLong::get)
                .description("Current assets by decision state")
                .tag("environment", "production")
                .tag("asset_kind", "table")
                .tag("state", state.name().toLowerCase())
                .strongReference(true)
                .register(registry);
        }
    }

    public void updateFromVerifiedSnapshot(
            Map<ClassificationMetricState, Long> snapshotCounts) {

        // Caller must verify snapshot source/health/consistency.
        for (ClassificationMetricState state
                : ClassificationMetricState.values()) {

            long newValue = snapshotCounts.getOrDefault(state, 0L);
            if (newValue < 0) {
                throw new IllegalArgumentException("Negative count");
            }
            values.get(state).set(newValue);
        }
    }
}
~~~

### 20.1. Skeleton cố ý không ghi assetRef

Metrics chỉ có state enum và aggregate. Để tìm asset cụ thể cần restricted catalog query theo quyền, không dùng label từng customer/table trong Prometheus.

### 20.2. Không update gauges từ snapshot chưa hoàn tất

Nếu một ETL trả 0 vì connection timeout, **không publish “0 assets verified” như sự thật**. Giữ previous snapshot và đánh status/age/collector health riêng, để operator thấy stale/unknown. Trường hợp dữ liệu có thật là 0 phải có receipt xác minh.

### 20.3. Gauge states phải bao phủ mẫu số

Nếu chỉ publish VERIFIED/UNCLASSIFIED/STALE nhưng bỏ DISPUTED/REVIEW_PENDING, tổng state counts có thể không bằng eligible. Thêm reconciliation assertion và một metric denominator authoritative riêng, không suy numerator chỉ từ trạng thái ứng dụng.

### 20.4. Cấu hình environment trong ví dụ cố định

Trong production, environment/asset_kind có thể đến từ validated deployment config (allowlisted) thay string fixed; phải kiểm cardinality và tránh dynamic untrusted values. Exporter naming/registry version cần test actual output.

### 20.5. Java không tự chứng minh chất lượng nhãn

Micrometer chỉ truyền data đã tính. SQL, inventory, reviewer acceptance, class policy, freshness và quality audit mới tạo ý nghĩa numerator; monitoring cần capture provenance và confidence separate.

## 21. YAML metric contract: định nghĩa để team không hiểu khác nhau

Ví dụ YAML dưới đây là **schema giả định phục vụ đào tạo**, không phải cấu hình native Spring, Prometheus, OpenMetadata hay một sản phẩm DLP. Để dùng thực, cần implement validator, data pipeline, quyền và review của tổ chức.

~~~yaml
metric_id: CLASSIFICATION_COVERAGE_SUPPLEMENT_2
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Classification coverage (bổ sung 2)
metric_spec_version: 2
status: APPROVED_EXAMPLE

governance:
  data_governance_owner_ref: team/data-governance
  privacy_records_reviewer_ref: team/privacy-records
  security_reviewer_ref: team/security
  platform_owner_ref: team/data-platform
  analytics_owner_ref: team/metrics
  unknown_owner: REVIEW_REQUIRED

authority:
  inventory_registry_ref: CANONICAL_DATA_INVENTORY_V5
  taxonomy_ref: ENTERPRISE_DATA_CLASSES_V4
  classification_verdict_registry_ref: ACCEPTED_CLASSIFICATIONS_V4
  lineage_ref: DATA_FLOW_GRAPH_V3
  owner_registry_ref: ACCOUNTABLE_DATA_OWNERS_V2
  purpose_registry_ref: PROCESSING_PURPOSES_V4
  retention_registry_ref: DATA_LIFECYCLE_POLICIES_V3
  risk_weight_model_ref: CLASSIFICATION_RISK_WEIGHTS_V2

measurement:
  population: CURRENT_KNOWN_IN_SCOPE_ASSETS
  unit: CANONICAL_ASSET
  snapshot_time_source: VERIFIED_SNAPSHOT_WATERMARK
  metric_denominator_policy: ALL_ELIGIBLE_IN_SCOPE_ASSETS
  zero_denominator: NOT_APPLICABLE_WITH_INVENTORY_REVIEW
  unknown_labels_count_as_verified: false
  unclassified_labels_count_as_verified: false
  proposed_labels_count_as_verified: false
  disputed_labels_count_as_verified: false
  stale_labels_count_as_verified: false
  approved_inherited_labels_allowed: true
  require_valid_lineage_for_inheritance: true
  require_current_schema_or_source_fingerprint: true
  require_taxonomy_version_compatibility: true
  require_reviewer_or_approved_automatic_acceptance: true
  require_evidence_ref: true
  require_owner_scope: true
  one_current_resolved_verdict_per_asset: true
  no_silent_exclusions: true

measurement_variants:
  - LABEL_PRESENCE_COVERAGE
  - VERIFIED_CURRENT_COVERAGE
  - RISK_WEIGHTED_VERIFIED_COVERAGE
  - FIELD_PATH_COVERAGE
  - FLOW_CLASSIFICATION_COVERAGE
  - COPY_CLASSIFICATION_COVERAGE
  - REVIEW_FRESHNESS_COVERAGE
  - CLASSIFICATION_ACCURACY_SAMPLE
  - HIGH_RISK_UNVERIFIED_ASSET_COUNT
  - DISCOVERY_CONNECTOR_HEALTH

discovery:
  expected_connectors_registry_ref: EXPECTED_DISCOVERY_SOURCES_V3
  missing_connector: COVERAGE_PARTIAL_WITH_OWNER
  late_snapshot: MARK_STALE_AND_ESCALATE
  discovery_scope_not_assessed: UNKNOWN_NOT_ZERO
  canonical_dedup_required: true
  detect_new_and_removed_assets: true
  review_excluded_assets: true
  exclude_has_owner_reason_and_expiry: true

classification_quality:
  review_window_policy_ref: CLASSIFICATION_FRESHNESS_V3
  drift_detection:
    - SCHEMA_FINGERPRINT_CHANGE
    - UNKNOWN_NEW_FIELD
    - TAXONOMY_VERSION_CHANGE
    - NEW_RECIPIENT_OR_FLOW
    - CONTENT_PROFILE_CLASSIFICATION_DRIFT
    - SOURCE_LINEAGE_VERSION_CHANGE
    - EXTERNAL_SENSITIVE_DATA_FINDING
  underclassification_is_high_risk: true
  unresolved_conflict: NOT_VERIFIED
  accuracy_uses_reviewed_reference_sample: true
  sampling_plan_ref: RISK_STRATIFIED_QA_V2
  do_not_infer_full_accuracy_from_coverage: true

risk:
  weight_model_has_version_and_approval: true
  unclassified_risk_weight_not_zero: true
  high_risk_unknown_has_separate_alert: true
  critical_unverified_flow_can_block_release: true
  exclude_control_maturity_from_classification_numerator: true

telemetry:
  metric_labels_allowlist:
    - environment
    - asset_kind
    - state
    - risk_tier
    - data_source_category
    - connector_type
  disallowed_metric_labels:
    - customer_email
    - customer_ref
    - raw_object_path
    - free_text_notes
    - access_token
    - full_url
  safe_evidence_store_ref: RESTRICTED_CLASSIFICATION_METRICS_V2
  raw_record_value_in_evidence: false
  snapshot_age_monitored: true
  collector_health_monitored: true
  require_total_state_reconciliation: true
  publication_requires_completed_snapshot: true

reporting:
  display_numerator_denominator: true
  display_snapshot_time: true
  display_scope_and_unit: true
  display_connector_health: true
  display_unknown_and_review_backlog: true
  display_critical_veto_gaps: true
  trends_require_metric_spec_and_weight_model_version: true
  no_all_enterprise_safe_claim_from_known_inventory_only: true

change_triggers:
  - NEW_ASSET_OR_FIELD
  - NEW_BACKUP_OR_SAAS_COPY
  - NEW_DATA_FLOW_OR_RECIPIENT
  - TAXONOMY_POLICY_CHANGE
  - CLASSIFICATION_DEMOTION
  - RETENTION_OR_SHARING_PURPOSE_CHANGE
  - CONNECTOR_OUTAGE
  - CONFIRMED_MISCLASSIFICATION
  - DATA_EXPOSURE_FINDING
~~~

### 21.1. Metric contract không tự tạo governance

Nếu YAML nói **require evidence** nhưng pipeline vẫn count một nhãn default trong numerator, metric sai. Cần kiểm SQL, classifier acceptance rules, actual exports và synthetic regression tests.

### 21.2. Không dùng field CUSTOMER_PERSONAL làm label per asset

Metric labels là **category enums**, không phải dữ liệu cá nhân. Một **safe evidenceRef** có thể dẫn tới restricted registry nhưng không cần xuất trong Prometheus.

### 21.3. Review logic theo metric version

Khi thay acceptance criteria hoặc risk weights, tăng metric_spec_version/weight_model_version; không ghép line chart cũ-mới rồi diễn giải như performance tăng đều.

## 22. JSON evidence: một báo cáo coverage đủ căn cứ

Ví dụ một báo cáo aggregate cho synthetic snapshot:

~~~json
{
  "reportRef": "classification-coverage-demo-2026w48",
  "metricSpecVersion": 2,
  "snapshotRef": "inventory-demo-snapshot-118",
  "asOf": "2026-11-30T09:00:00Z",
  "environment": "isolated-training",
  "unit": "CANONICAL_ASSET",
  "scope": "KNOWN_IN_SCOPE_ASSETS",
  "taxonomyRef": "ENTERPRISE_DATA_CLASSES_V4",
  "riskWeightModelRef": "RISK_MODEL_V2",
  "counts": {
    "eligible": 1000,
    "verified": 780,
    "acceptedButStaleOrUnproven": 140,
    "missing": 60,
    "unknownOrDisputed": 20,
    "labelPresent": 920
  },
  "indicators": {
    "verifiedCoveragePct": 78.0,
    "labelPresencePct": 92.0,
    "allHighRiskFlowsVerified": false
  },
  "discovery": {
    "healthyExpectedConnectors": 6,
    "expectedConnectors": 7,
    "unassessedAreas": [
      "legacy-archive-connector"
    ]
  },
  "quality": {
    "referenceSampleReviewed": 80,
    "criticalUnderclassificationFindings": 2,
    "accuracyEstimate": "NOT_GENERALIZED_TO_FULL_POPULATION"
  },
  "status": "PARTIAL_WITH_DISCOVERY_GAP",
  "rawSensitiveValuesStored": false,
  "evidenceScope": "SYNTHETIC_KNOWN_INVENTORY",
  "limitations": [
    "Vendor copies outside sampled connector scope",
    "Accuracy sample has risk-stratified selection",
    "Classification coverage does not measure policy enforcement"
  ]
}
~~~

### 22.1. Phân rã counts phải nhất quán

Trong ví dụ: **780 + 140 + 60 + 20 = 1.000**. LabelPresence 920 = 780 verified + 140 labeled but stale/unproven. UNKNOWN/DISPUTED không được tính như labeled nếu policy định nghĩa loại đó là trạng thái pending. Không dùng một state count cho nhiều nhóm chồng lấn khi xuất report tổng.

### 22.2. Evidence scope còn phải nói rõ nơi nào thiếu

Một archive connector mất tín hiệu khiến known inventory incomplete. Báo coverage **78% trên inventory đã biết**, đồng thời overall **PARTIAL**. Không tự scale 78% thành tỷ lệ tất cả assets toàn công ty.

### 22.3. Accuracy estimate có giới hạn lấy mẫu

Hai underclassification findings trong sample 80 không cho phép tự suy 2,5% toàn hệ nếu sample được stratified/risk-weighted mà chưa điều chỉnh. Báo số case và method; tránh false precision.

### 22.4. Retention của evidence

Một report metadata có thể chứa source/owner/policy refs nhạy cảm về cấu trúc hệ thống. Hạn ACL/retention, tránh gửi raw catalogs cho public dashboards hoặc recipients chưa được duyệt.

## 23. Alerting: thiếu nhãn, stale, critical gaps và sensor outage

Một chương trình coverage phải phát hiện **sự thay đổi nguy hiểm**, không chỉ page khi tỷ lệ dưới một ngưỡng.

### 23.1. Các loại alert riêng

| Alert class | Tín hiệu | Hành động phù hợp |
|---|---|---|
| New unclassified sensitive flow | In-scope source→recipient edge chưa có current verdict | Restrict/review trước transfer |
| Verified coverage decreased | Numerator giảm, denominator/scope cùng report | Triage new assets vs stale |
| Critical unverified asset | High-risk path thiếu nhãn được chấp nhận | Assigned owner and gate |
| Classification review overdue | reviewDueAt qua cutoff | Revalidation |
| Unexpected demotion | CONFIDENTIAL→PUBLIC không có approval | Investigate/revert pending review |
| Conflicting classifier decisions | Owner/scanner disagreement | Disputed review queue |
| Missing discovery connector | Expected source not scanned | Sensor health incident |
| Snapshot stale | No recent complete census | Mark dashboard not-current |
| Risk-weighted gap widened | Unverified high-weight assets tăng | Prioritize owners |
| New field in verified dataset | schemaFingerprint drift | Force field/asset review |
| Lineage parent invalidated | Inherited descendants stale | Propagate invalidation |
| Coverage numerator/denominator mismatch | States do not sum to eligible | Metric correctness incident |
| Approved scope exception expired | Out-of-scope exclusion stale | Re-add/review |
| Known misclassification on high-risk asset | False negative security impact | Incident or correction workflow |

### 23.2. Prometheus alert rules (ví dụ)

~~~yaml
groups:
  - name: classification-coverage-example
    interval: 1m
    rules:
      - alert: ClassificationSnapshotStale
        expr: |
          time() - max by (environment, asset_kind) (
            data_classification_snapshot_timestamp_seconds
          ) > 7200
        for: 5m
        labels:
          severity: warning
          category: data-governance
        annotations:
          summary: "Classification inventory snapshot is stale"
          description: "Review approved discovery SLO and connector health."

      - alert: ClassificationCoverageBelowTargetExample
        expr: |
          (
            100 * sum by (environment, asset_kind) (
              data_classification_assets{state="verified"}
            )
            /
            sum by (environment, asset_kind) (
              data_classification_inventory_assets{scope="in_scope"}
            )
          ) < 90
        for: 15m
        labels:
          severity: warning
          category: data-governance
        annotations:
          summary: "Verified classification coverage below example target"
          description: "Check snapshot consistency and high-risk gaps."

      - alert: ClassificationDiscoveryConnectorUnhealthy
        expr: |
          data_classification_connector_health{
            environment="production",
            outcome="healthy"
          } == 0
        for: 10m
        labels:
          severity: high
          category: monitoring-health
        annotations:
          summary: "Classification discovery connector unhealthy"
          description: "Known-inventory coverage may be incomplete."
~~~

Các ngưỡng **7200s, 90%, 15m** chỉ minh họa; phải lấy policy/SLO thật. Rule không xử lý missing-series hoàn chỉnh; triển khai cần expected connector inventory, **up/absent** và test evaluator khi target biến mất.

### 23.3. Không để một báo động thấp che asset critical

90% overall có thể là mục tiêu theo một team, nhưng một SECRET outbound flow chưa xác minh có thể cần blocking policy riêng. Lập **critical_missing_classification_count** và escalation path ngay cả khi overall >90%.

### 23.4. Suppression có hạn

Nếu một import tạo 50 assets mới chưa reviewed, có thể dùng expected onboarding window; không suppress toàn vùng vô hạn. Mọi exception phải có owner, approval, effective/expiry, risk impact và re-test.

### 23.5. Alert body cũng là dữ liệu cần tối thiểu

Không gửi raw file path chứa họ tên, PII sample hoặc tokens trong notification. Gửi source category, safe assetRef ở restricted case link, state/reason, policyRef và assigned owner.

## 24. Dashboard: cần nhìn cả độ phủ, chất lượng và lỗ hổng

Dashboard phù hợp cho data owner hoặc SOC phải trả lời:
- Mẫu số là gì, snapshot lúc nào, spec version nào?
- Có bao nhiêu assets mới hoặc đã biến mất?
- % labeled, % verified-current, % stale, % pending, % disputed?
- Số high-risk unknown unclassified assets/flows là bao nhiêu?
- Discovery connectors đang hoạt động bao nhiêu và vùng nào mù?
- Các teams/data domains nào có backlog?
- Underclassification findings trong reviewed sample?
- Source→sink propagation và retention mapping có gaps?
- Report đã có owner và remediation ETA không?

### 24.1. Dashboard không chỉ có một vòng donut

Một KPI lớn được hỗ trợ bằng:
1. **Verified/eligible** và xu hướng với version.
2. Counts trạng thái breakdown.
3. Coverage by source/system/assetKind/criticality.
4. Top prioritized high-risk gaps.
5. Data-flow/lineage copy propagation.
6. Connector health và snapshot age.
7. Sampling accuracy/freshness/conflicts.
8. Owner backlog aging và policy exceptions.

### 24.2. Cẩn thận khi drill down

Dashboard aggregate có thể public nội bộ theo quyền, nhưng drill down tới exact tables/fields có dữ liệu bí mật phải có read authorization. Không đưa raw customer identifier/email vào chart tooltip hoặc metrics label.

### 24.3. Phân biệt “còn thiếu” và “quá hạn”

Một asset mới được phát hiện và chưa phân loại, một nhãn đã quá hạn review, và một nhãn bị disputed đều là unverified; nhưng remediation khác nhau: classify, re-verify, conflict resolution. Bar chart tách queue giúp ownership rõ.

### 24.4. Không vẽ trend khi pipeline thay metric semantics

Nếu team đổi asset-level sang field-level, số phần trăm không so được. Ghi version change marker và dùng hai chuỗi metric riêng; có thể backfill thống kê theo contract mới nếu dữ liệu/provenance đủ.

## 25. Data-quality checks cho coverage pipeline

Một pipeline metrics cũng cần **data validation tests**, không chỉ unit tests công thức.

### 25.1. Những invariant dữ liệu

- Mỗi canonical asset xuất đúng một lần trong snapshot.
- Mỗi asset thuộc scope có exactly one resolved current verdict (hoặc no verdict).
- Resolved verdict có taxonomy version/label code hợp lệ.
- **Verified ⊆ labeled ⊆ eligible** theo định nghĩa.
- Missing + verified + stale + disputed + pending + other exhaustive statuses = eligible.
- Risk weights > 0 cho mọi eligible assets trong weighted model.
- No raw PII values in metric labels/evidence common sinks.
- Snapshot watermark không vượt trusted source scan time.
- Owners và approved scope exceptions có provenance.
- Khi một connector unhealthy, overall evidence status không là COMPLETE.

### 25.2. Reconciliation query

~~~sql
WITH scoped AS (
    SELECT a.asset_ref, v.asset_ref AS verdict_asset_ref
    FROM inventory_asset_snapshot AS a
    LEFT JOIN classification_current_verdict AS v
      ON v.snapshot_ref = a.snapshot_ref
     AND v.asset_ref = a.asset_ref
    WHERE a.snapshot_ref = :snapshot_ref
      AND a.in_scope
)
SELECT
    COUNT(*) AS eligible,
    COUNT(*) FILTER (WHERE verdict_asset_ref IS NOT NULL)
      AS verdict_present,
    COUNT(*) FILTER (WHERE verdict_asset_ref IS NULL)
      AS no_verdict
FROM scoped;
~~~

Dựa vào constraints UNIQUE/PK và joins để tránh duplicate. Một pipeline lỗi đôi khi có orphan verdicts không xuất trong scoped; cần query check orphan/reference integrity ở staging trước publish và reject snapshot chưa reconcile.

### 25.3. Invariant theo trạng thái rời nhau

Nếu một asset vừa STALE vừa DISPUTED ở nhiều bảng và exporter count cả hai, totals > eligible. Cần **resolved primary state** để cộng totals, còn **secondary flags** có thể chồng lấn nhưng phải báo riêng, không dùng để cộng denominator.

### 25.4. No data phải phân biệt zero assets thật và missing event

Nếu SQL/job lỗi và trả empty result, không update gauges = 0 như complete snapshot. Giữ previous data với timestamp cũ, alarm về stale/missing sources. Test này rất quan trọng vì coverage có thể “100%” khi denominator rỗng.

## 26. Quality sampling: ước lượng nhãn sai không đánh lừa người xem

### 26.1. Thiết kế mẫu đại diện có chủ đích

Tùy data class, hệ thống và risk:
- Stratify theo assetKind/system/owner/label/age.
- Oversample CONFIDENTIAL/SECRET, unstructured và newer fields để tìm lỗi nguy hiểm.
- Có random controls để đo độ chính xác chung.
- Sample reviews phải blind hoặc có second reviewer khi có tranh chấp.
- Sample includes unknown/stale assets, không chỉ verified labels.

### 26.2. Sai số và confidence interval

Nếu lấy 100 items ngẫu nhiên độc lập và thấy 95 đúng, không được báo population accuracy chính xác tuyệt đối 95%. Có sampling uncertainty và selection bias; nếu stratified hoặc clustered thì phải tính weights/standard errors phù hợp.

### 26.3. Underclassification rate cần riêng

Một PUBLIC label sai trên record chứa secret có impact khác một CONFIDENTIAL label quá cao trên public brochure. Báo **false negatives by severity**, không chỉ overall F1/accuracy đẹp.

### 26.4. Evaluation không được lưu raw PII trong metrics

Authorized classifier có thể cần restricted sample theo purpose, nhưng evidence common store nên giữ **assetRef (scope-limited), expected/actual label, reviewer, decision reason, classifier version**. Không gắn full email/notes vào JUnit XML hoặc Slack.

### 26.5. Sampling không thay field-level inspection

Một table sample 10 rows không thể đảm bảo không có PII trong row thứ 11 triệu hoặc một attachment hiếm. Đo methodology coverage và known blind spots; tránh claim full correctness.

## 27. Drift detection: schema, contents, classifier và purpose

### 27.1. Schema drift

Thêm field **secondary_email** có thể không làm đổi table label nhưng làm field-level coverage giảm. Dùng schema fingerprint và field-path inventory, trigger reclassification khi newly observed fields thuộc policy scope.

### 27.2. Content drift

Free-text/chat logs có thể bắt đầu chứa identifiers mới. Một scanner restricted có thể báo **class evidence summary**, không copy sample PII vào central catalog. Content drift detector có false positives/negatives; test synthetic known cases.

### 27.3. Classifier model drift

Thay regex, ML classifier, scanner version có thể đổi labels. Pin model/rule version trong verdict; so differential review và gate khi high-risk demotion.

### 27.4. Business purpose/recipient drift

Một field từng chỉ dùng trong booking reminder nay được gửi tới BI/vendor mới. Classification label có thể giữ nguyên, nhưng data-flow copy review phải cập nhật. Đo **flow classification freshness** và **recipient authorization** riêng.

### 27.5. Renames/migrations

Table/column rename có thể tạo asset mới trong catalog mà mất label hoặc đếm hai lần. Có mapping reviewed source identity, version và migration history. Không tự inherit nhãn nếu transformation/nội dung thay đổi đáng kể.

## 28. Ownership và quy trình xử lý backlog

| Nhóm chịu trách nhiệm | Đầu ra quan trọng |
|---|---|
| Business/data owner | Classification meaning, purpose và acceptance |
| Data catalog/platform | Canonical inventory, snapshots, dedup, connector health |
| Security | Risk weight model, critical gaps, DLP/ABAC integration |
| Privacy/records | Categories, legal/retention/data sharing implications |
| DBA | Table/field schema inventory, roles/views |
| Messaging/platform | Topic/headers/retry/DLQ classification lineage |
| Cloud/platform | Buckets, cross-account copies, backups/regions |
| BI/search/AI | Derived datasets, RAG chunks và transformations |
| QA | Synthetic fixtures, status/metric tests và sampling |
| Service owner | Classification events/schema changes, runtime enforcement |
| Vendor owner | Third-party data copies and classification compatibility |
| Audit/reviewer | Evidence and limitations, not raw record dumps |

### 28.1. Assign theo loại thiếu sót

- Missing label → classification owner.
- Stale verdict → current owner/reviewer.
- Disputed source → governance decision.
- Connector offline → platform/inventory owner.
- New high-risk flow → security + recipient/data owner.
- Unowned asset → accountable data management.
- Unsafe telemetry (PII labels) → observability + security incident path.
- Missing downstream copy retention → lifecycle/vendor owner.

### 28.2. Không dùng metric để ép team gắn nhãn qua loa

Nếu thưởng nhóm theo 100% presence mà không đánh chất lượng, default INTERNAL sẽ tăng. Kết hợp verified, quality and critical-risk metrics; thời hạn review và exceptions cần thẩm quyền.

### 28.3. SLA và escalation cần thực tế

Thời gian xử lý một unclassified test file có thể khác live external SECRET flow. Không chọn 7 ngày cho mọi asset; severity/approval được áp theo risk, exposure và business purpose. Metrics báo overdue với owner nhưng không tự chứng minh violation pháp lý.

## 29. Classification của bản sao trong logs, test, backups và vendors

### 29.1. Log/trace/metrics cần field coverage

Logger có thể tạo bản sao trực tiếp từ DTO; trace baggage chứa customer email dù source classified. Đo **allowed log attribute schema coverage** và detector finding; không giữ raw values để tính.

### 29.2. Test/staging copies

CI fixture, screenshot, JUnit XML, DB snapshot và preview environment có thể chứa dữ liệu production-derived hoặc synthetic. Cần classification/provenance theo asset/copy, không đánh “TEST=PUBLIC” tự động.

### 29.3. Backup classification inheritance

Backup kế thừa data sensitivity của source phù hợp content, nhưng có scope/retention/region độc lập. Source được gắn nhãn sau khi backup tạo thì old copy cần reconciliation theo inventory; không dùng dashboard source-only để tuyên bố backup đã classified.

### 29.4. Vendor/third-party

Một external processor giữ dữ liệu phân loại theo hợp đồng và thể hiện provenance/recipient category. Nếu không thể inspect provider internal files, ghi **EXTERNAL_COPY_REVIEW_PENDING/UNKNOWN** với owner/evidence; không tự đếm provider copy là verified.

### 29.5. AI/RAG source lineage

Chunks/embeddings có thể giữ linkable sensitive content. Propagation cần mapping document→chunks→index→prompt/provider, labels không tự biến PUBLIC vì là vector. Classification coverage của RAG corpus khác source document coverage, và prompt delivery cần data-sharing control riêng.

### 29.6. Retention và deletion không thể đo chỉ từ class

Một backup đã verified CONFIDENTIAL có thể đang giữ theo approved DR policy, một DLQ còn PII quá hạn; classification đúng không chứng minh lifecycle đúng. Metrics dashboard nên hiển thị **retention mapping coverage** và **copy cleanup statuses** tách biệt.

## 30. CI/CD và data-quality gate cho classification metrics

Một hệ metrics dùng trong quyết định release cần được kiểm như một **data product**. Nếu một migration thêm field nhạy cảm nhưng catalog chưa refresh, pipeline phải phát hiện coverage gap hoặc tạm hạn luồng theo policy.

### 30.1. Build-time checks

- New column/JSON path và API schema diff.
- New Kafka topic/header schema.
- New object prefix/CI artifact store.
- New enum/risk label trong taxonomy.
- Nguồn owner/purpose/retention metadata thiếu.
- Classification decision source version không khớp.
- Unsafe metric label mới hoặc unbounded dimensions.
- Unapproved classification demotion.
- Unit tests cho coverage formula và zero denominator.

### 30.2. Integration checks

- Chạy isolated catalog + database test snapshot với synthetic assets.
- Tạo duplicate inventory records và kiểm dedup.
- Simulate connector outage; metric status phải PARTIAL.
- Tạo label UNKNOWN, PROPOSED, DISPUTED, STALE; tất cả không verified.
- Tạo accepted label nhưng schemaFingerprint đổi; verified giảm.
- Tạo inheritance chain parent→copy; invalidating parent phải ảnh hưởng child.
- Tạo missing field in table; field coverage giảm dù table label còn.
- Ingest snapshot incomplete; exporter không thay dữ liệu trước đó bằng zero.
- So KPI SQL với aggregate gauges/PromQL output.
- Kiểm report fields không chứa raw sensitive values.

### 30.3. Release gate có điều kiện

Một product mới có SECRET outbound egress chưa verified có thể cần block/review theo classification governance. Nhưng một thiếu sót ở public demo fixture có thể được phép follow-up. **Policy decides critical gates**, không hardcode mọi environment 100% mới deploy.

### 30.4. No-data/error test

Nếu collector lỗi, expected connector scan không hoàn tất hoặc SQL timeout, result nên là **NO_VALID_SNAPSHOT/BLOCKED/STALE**, không phải coverage 0% hoặc 100%. Đây là negative test quan trọng hơn nhiều phép chia số.

## 31. So sánh trend: làm rõ cohort, thời gian và biến động inventory

### 31.1. Tại sao tỷ lệ có thể giảm khi hệ thống tốt hơn?

Tuần 1: discovery chỉ có 100 assets, 90 verified → 90%. Tuần 2: tìm được 100 assets shadow mới, verified vẫn 90 → 45%. Hệ thống **đã phát hiện được nhiều data hơn**, nhưng chưa phân loại hết; tỷ lệ giảm không đồng nghĩa nhóm phân loại làm việc kém.

### 31.2. Phân rã biến động

~~~text
New denominator = previous eligible
                  + newly discovered
                  + newly in scope
                  - approved removed
                  - approved excluded

New verified = previous verified
               + newly verified
               + reverified stale
               - newly stale/disputed
               - approved removed verified
               + accepted classified new assets
~~~

Các groups có thể chồng lấn nếu không chuẩn hóa event transition; production pipeline cần mutually exclusive transition codes và reconciliation.

### 31.3. Frozen cohort vs dynamic cohort

- **Frozen cohort:** Theo cùng tập assets tồn tại ở baseline; đo team làm tốt hơn ra sao trên những assets đó.
- **Dynamic cohort:** Theo current inventory; đo mức covered hiện tại.
- **New asset SLA:** Assets mới được phân loại trong approved onboarding window không?
- **Critical unknown backlog:** Có phát sinh đường dữ liệu rủi ro cao chưa xử lý không?

Cần hiển thị cả frozen và dynamic khi đánh giá tiến bộ, không chỉ chọn số tăng.

### 31.4. Version break

Khi taxonomy, acceptance criteria, metric unit hoặc risk weights đổi, gắn **semantic version break** trong dashboard. Có thể backfill history nếu có versioned evidence và cùng công thức, nhưng không silently redraw historical scores.

### 31.5. Input freshness không bằng update time của dashboard

Một UI có updatedAt hiện tại nhưng inventory dùng snapshot 3 ngày trước vẫn stale. Hiển thị **snapshotAsOf, lastSuccessfulConnectorScan và metricComputedAt** riêng.

## 32. Blind spots của value/content classification

Schema-based classification nhận biết cột **phone_number**, nhưng free-text note có thể chứa số tài khoản, ảnh hoặc dữ liệu bệnh lý. Value/content scanner cần risk-based sampling và quyền.

### 32.1. Phân loại từ tên trường có giới hạn

Một cột **id** có thể là customer ID hoặc public product ID. Một cột **notes** có thể chứa nhiều classes. Classification cần context, lineage, access và đôi khi restricted content profiling.

### 32.2. Sampling safety

- Chỉ scan content ở environment/source có quyền.
- Ưu tiên on-source processing, output aggregate findings.
- Không đưa raw matching substrings về common log/catalog.
- Không gửi PII sang external classifier chưa được approved.
- Có retention/ACL cho scanner artifacts.
- Test bằng synthetic canaries trước khi bật trên production paths.

### 32.3. Confidence ≠ permission

Một classifier confidence 0,98 gán PUBLIC không có nghĩa được auto-share nếu policy yêu cầu manual approval. Ngược lại confidence thấp trên high-risk source có thể kích hoạt conservative class/review.

### 32.4. Phân biệt category discovery và policy classification

Scanner phát hiện email pattern, nhưng label thực có thể **PERSONAL_CONTACT** và yêu cầu masking/retention khác theo business purpose. Một table chứa nhiều categories nên có field-level/structured classification, không tự phân loại cả table một cách đơn giản nếu downstream control cần chi tiết.

### 32.5. Sai số với data transformation

Hash, tokenization, aggregation, truncation, embeddings, de-identification không tự làm dữ liệu anonymous. Để hạ classification cần approved evidence về linkability/inference và recipients, không chỉ “không còn ký tự @”.

## 33. Pseudocode: tính coverage với bằng chứng và sự không chắc chắn

~~~text
buildClassificationSnapshot(asOf, requestedScope):
    expectedConnectors = connectorAuthority.expectedSources(requestedScope)
    scans = discovery.collectAtConsistentWatermark(asOf)

    if anyCriticalConnectorMissing(scans, expectedConnectors):
        discoveryStatus = PARTIAL_WITH_COVERAGE_GAPS
    else:
        discoveryStatus = COMPLETE_FOR_KNOWN_SCOPE

    inventory = canonicalizeAndDeduplicate(scans.assets)
    eligible = applyApprovedScopePolicy(inventory, asOf)

    for asset in eligible:
        verdicts = classificationRegistry.decisionsFor(
            asset.canonicalRef, asOf
        )
        resolved = resolveByReviewedAuthority(verdicts)

        if resolved is missing:
            classifyState(asset, UNCLASSIFIED)
            continue

        if resolved has unresolvedConflict:
            classifyState(asset, DISPUTED)
            continue

        if resolved is proposedOnly:
            classifyState(asset, REVIEW_PENDING)
            continue

        if labelUnknownOrTaxonomyInvalid(resolved):
            classifyState(asset, UNKNOWN)
            continue

        if not ownerEvidenceAndGranularityValid(resolved, asset):
            classifyState(asset, REVIEW_PENDING)
            continue

        if schemaOrLineageOrPolicyChanged(asset, resolved):
            classifyState(asset, STALE)
            continue

        if not reviewFreshUnderPolicy(resolved, asOf):
            classifyState(asset, STALE)
            continue

        classifyState(asset, VERIFIED)

    counts = reconcileExclusiveStates(eligible)
    if counts.sum != eligible.size:
        return INVALID_SNAPSHOT

    indicators = {
        labelPresence: ratio(validLabels, eligible.size),
        verified: ratio(verifiedAssets, eligible.size),
        riskWeightedVerified: weightedRatio(
            verifiedAssets, eligible, approvedRiskWeightModel
        ),
        highRiskUnverified: countCriticalUnverified(eligible)
    }

    if eligible.size == 0:
        indicators.coverage = N_A_WITH_DENOMINATOR_ZERO

    validateNoRawSensitiveValuesInMetricsAndReport()
    publishOnlyCompleteReconciledSnapshot(
        indicators, counts, discoveryStatus,
        asOf, metricSpecVersion, limitations
    )
~~~

### 33.1. Chính xác một quyết định hiện tại

Khi có nhiều classifier sources, cần resolved verdict với authority và conflict status. Không lấy **max(label enum)** hoặc most recent timestamp tùy tiện; source với timestamp mới có thể kém thẩm quyền.

### 33.2. Inheritance và source invalidation

Một copy inherited CONFIDENTIAL chỉ được VERIFIED khi parent/lineage/current transformation hợp lệ. Khi parent stale hoặc data changed, phải chuyển child sang REVIEW theo policy, không coi unchanged tag là đủ.

### 33.3. Zero denominator không được làm toán 0/0

Một scope thực sự trống có thể N/A; một scope trống do connector failure phải PARTIAL/BLOCKED. **Zero denominator và missing inventory có hai ý nghĩa khác nhau.**

### 33.4. Stale snapshot không được xuất như current

Snapshot có thể vẫn dùng cho trend lịch sử nhưng dashboard current phải hiển thị STALE_DATA/UNKNOWN. Không overwrite with 0 và không nâng confidence vì producer có heartbeat nhưng source scan fail.

## 34. Threat model: KPI sai có thể dẫn đến quyết định sai

| Rủi ro | Nguyên nhân | Biện pháp/test |
|---|---|---|
| 100% coverage trên catalog thiếu | Shadow assets không discovered | Expected connectors/asset discovery |
| False 100% khi denominator=0 | NULL→100 default | Explicit N/A/health test |
| Nhãn UNKNOWN được tính | Non-null label counting | Valid taxonomy states |
| Reviewer-only check không thấy sai | No accuracy QA | Stratified independent review |
| Default INTERNAL để đạt KPI | Incentive pressure | Verified quality gate |
| Stale label vẫn counted | Schema/lineage changed | Version/fingerprint freshness |
| Duplicate asset đẩy tỷ lệ | Multiple discovery sources | Canonical dedup |
| Asset rename làm mất lineage | Migration mapping missing | Identity/version review |
| Removed unclassified assets để tăng KPI | Silent exclusions | Snapshot delta/audit |
| Numeric average sai | Average team percentages | Sum numerator/sum denominator |
| Risk weight giảm để tăng score | Weight model không review | Model version/approval |
| Unknown asset có weight=0 | Misclassification risk | Conservative weight/review |
| High-risk missing bị tổng score che | Aggregate hides critical gap | High-risk veto |
| Sensitive field chưa đo | Only dataset-level unit | Field-path coverage |
| DLQ/backup copy chưa đo | Source-only tags | Copy/flow inventory |
| Inherited tag sai sau transform | No lineage proof | Propagation tests |
| Category classifier FP | Regex matches public sample | QA precision review |
| Category classifier FN | New identifier format | Synthetic known positives |
| Sample bias báo accuracy quá cao | Review only easy cases | Stratified weighted sampling |
| Production PII được copy vào metrics | Value-based scanner logs | Metadata-only event contract |
| Metric label có customer ID | High-cardinality dimension | Label allowlist |
| No sensor nhưng no alerts | Missing series = zero | Collector health/absent tests |
| Metric snapshots race | Half inventory/half verdict | Consistent watermark |
| Mismatched taxonomy versions | Old label accepted | Taxonomy compatibility |
| Owner rời team | Stale approvals | Current owner registry |
| Critical out-of-scope exception vô hạn | No approval expiry | Exception review |
| Egress mới chưa classified | Missing flow discovery | Destination/source policy gate |
| RAG embedding mặc định PUBLIC | Derived data semantics | Lineage/inference review |
| Misclassification dẫn masking thiếu | Class→control drift | Runtime enforcement tests |
| Retention không có T0 | Label-only policy mapping | Lifecycle completeness metric |
| Deletion không được propagate | Copy inventory missing | Per-sink copy status |
| External SaaS không thể inspect | Unknown provider copies | Explicit PARTIAL + owner |
| CI artifact chứa PII | Test data provenance missing | CI/test classification gates |
| Report giả định compliant | Classification ≠ compliance | Separate claims and evidence |
| Query/log lộ raw data khi tính KPI | Audit query SELECT * | Restricted metadata pipeline |
| KPI không giải thích được | No numerator denominator in UI | Metric contract review |

### 34.1. Data quality là security control gián tiếp

Classification quyết định masking, ACL, retention và data-sharing behavior. Một label sai có thể khiến downstream control không kích hoạt. Vì vậy classification coverage/accuracy là **leading indicators**, không là proof controls thực thi đúng.

### 34.2. Không dùng KPI thay incident investigation

Một event PUBLIC→SECRET có thể do classifier tiến bộ, không tự có breach; nhưng nếu data từng external-share dưới PUBLIC, cần lineage/recipient review theo authority. Metric trigger triage, không khẳng định exposure nếu chưa có evidence.

### 34.3. Nhiều số có thể cùng đúng nhưng mang nghĩa khác

Asset verified=90%, field verified=72%, flow verified=61%, high-risk weighted=84%, estimated accuracy=unknown. Không cộng/trung bình năm số thành “compliance 76,4%”. Báo riêng scope/method và các critical gaps.

## 35. Ma trận 100 kiểm thử Classification coverage (bổ sung 2)

Bộ ca này dùng **synthetic inventory/fields/copies, mock discovery connectors, reviewed test verdicts và fake snapshot time**. Không cần đọc raw dữ liệu người thật để test công thức, aggregation, drift hoặc metric event. Test kết quả **PASS_FOR_TESTED_SCOPE**, không suy coverage/correctness production nếu chưa có runtime evidence.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | Canonical asset chưa từng được discovered | Không tự tính đã classified |
| T02 | DB crawler và cloud inventory thấy cùng table | Dedupe một asset |
| T03 | Kafka topic mới xuất hiện ngoài catalog | Denominator cập nhật/coverage gap |
| T04 | DLQ mới lưu original message | Copy asset/flow review |
| T05 | S3 bucket mới thiếu classification | New unknown in-scope asset |
| T06 | Cloud archive connector chưa chạy | Overall PARTIAL, không 100% |
| T07 | Connector trả empty do authentication failure | NO_VALID_SNAPSHOT |
| T08 | Expected connector bị xóa khỏi config không review | Discovery contract drift |
| T09 | Asset bị rename và mất ref mapping | Migration/reconciliation review |
| T10 | Asset excluded không có owner/reason/expiry | Exclusion rejected |
| T11 | Asset có label NULL | NOT_VERIFIED |
| T12 | Label string UNKNOWN | NOT_VERIFIED |
| T13 | Label string UNCLASSIFIED | NOT_VERIFIED |
| T14 | Auto scanner proposed label chưa accepted | REVIEW_PENDING, không verified |
| T15 | Accepted label có evidence/reviewer hợp lệ | VERIFIED nếu đủ điều kiện khác |
| T16 | Label code không thuộc taxonomy hiện hành | Invalid verdict |
| T17 | Decision source conflicts | DISPUTED, not verified |
| T18 | Accepted decision thiếu evidence ref | NOT_VERIFIED |
| T19 | Accepted decision thiếu required owner/reviewer | NOT_VERIFIED |
| T20 | Label demotion không approval | Restricted review |
| T21 | Eligible=100, verified=80 | Verified coverage=80% |
| T22 | Eligible=0 thực sự vì scope rỗng | N/A, không 100% |
| T23 | Eligible=0 vì connector lỗi | BLOCKED/PARTIAL |
| T24 | LEFT JOIN thiếu verdict tạo SQL NULL | Count as unverified |
| T25 | Duplicate verdict events | One resolved verdict per asset |
| T26 | Missing label count tính sai do NULL | State reconciliation test |
| T27 | Accepted 80/100, stale thêm 10 | Verified-current giảm đúng |
| T28 | New 100 assets discovered nhưng none classified | Dynamic cohort coverage giảm |
| T29 | Approved removal của unclassified asset | Delta report, không silently hide |
| T30 | 2 teams 1/1 và 10/100 verified | Global = 11/101, không average 55% |
| T31 | Six assets weighted example | Weighted=13/31≈41,9% |
| T32 | Unknown riskWeight=0 từ source | Reject/assign conservative review |
| T33 | Negative risk weight | Schema validation fails |
| T34 | Risk weight model version đổi | Trend semantic break |
| T35 | High-risk unverified 1 asset, overall 99% | Critical veto signal |
| T36 | New external SECRET flow chưa classified | Gate/review |
| T37 | Weight theo volume quá lớn áp đảo class | Governance model review |
| T38 | Group weighted numerator NULL khi 0 verified | COALESCE to zero |
| T39 | Weighted denominator zero | N/A |
| T40 | Team tự giảm weight để tăng KPI | Approval/version drift |
| T41 | Fingerprint table schema thay | Existing label STALE/review |
| T42 | Field secondary_email thêm vào table | Field coverage giảm/review |
| T43 | ReviewDueAt qua cutoff | No verified-current |
| T44 | ReviewDueAt NULL không có exemption rule | NOT_VERIFIED/REVIEW |
| T45 | Taxonomy version thay level semantics | Re-evaluate verdict |
| T46 | Content scanner model mới | Detector drift/QA |
| T47 | Label PUBLIC sai trên fake SECRET value | False negative finding |
| T48 | Label SECRET quá cao trên public content | False positive finding |
| T49 | Risk-stratified sample không adjust weights | No unjustified population accuracy |
| T50 | Reviewer disagreement/appeal pending | DISPUTED evidence |
| T51 | Source dataset verified nhưng field path UNKNOWN | Field coverage not 100% |
| T52 | Nested JSON array new property | New path in denominator |
| T53 | PDF unstructured source chỉ có table label | Document-level coverage gap |
| T54 | Source→Kafka topic inheritance valid | Verified with lineage if policy permits |
| T55 | Parent label stale nhưng child cached accepted | Child invalidated/review |
| T56 | Join email + location/timestamp | Combined class re-evaluation |
| T57 | Approved de-identification aggregate | Reclassify only with evidence |
| T58 | Hash stable customerRef called PUBLIC | Linkability review |
| T59 | RAG embedding copy lacks source lineage | Copy coverage gap |
| T60 | DLQ copy label valid but retention rule missing | Class can pass, lifecycle metric fails |
| T61 | SQL COUNT(is_verified) includes FALSE | Regression test catches overcount |
| T62 | SQL LEFT JOIN drops orphan verdicts | Inventory count preserved |
| T63 | Snapshot inventory T1, verdict T2 | Watermark/reconciliation FAIL |
| T64 | State totals > eligible because overlapping flags | Reject published snapshot |
| T65 | Snapshot assets count 100 but metrics reports 0 due error | Keep stale snapshot + health alert |
| T66 | Gauge metric states unclassified/stale absent | Export zero for states / test no-series |
| T67 | Classification count decreases on stale recheck | Gauge not Counter |
| T68 | PromQL denominator=0 | N/A/no-data handling |
| T69 | Metric label contains synthetic customer email | Reject/sanitize unsafe label |
| T70 | Cardinality explodes by raw object path | Label allowlist/rate limit |
| T71 | Alert rule name differs exporter series | Rule integration test FAIL |
| T72 | Discovery heartbeat OK but scan failed | Snapshot freshness still stale |
| T73 | Sensor target missing entirely | absent/up/expected source alert |
| T74 | Classification coverage drops due new assets | Cohort decomposition |
| T75 | Coverage drops due decision stale | Freshness backlog assignment |
| T76 | Exception suppresses all unknown flows | Policy suppression rejected |
| T77 | Exclusion approval expired | Reopen scope review |
| T78 | Critical missing label alert suppressed by global 99% | Veto rule still fires |
| T79 | Unsafe email in alert annotation | Sanitization FAIL |
| T80 | Metric spec version changed without chart note | Trend comparability failure |
| T81 | CI screenshot includes production-like PII fixture | Test data classification/provenance |
| T82 | JUnit XML report has raw fake secret accepted credential | QA artifact policy |
| T83 | Backup holds old CONFIDENTIAL rows | Copy inherits sensitivity |
| T84 | Object version older than source label update | Version-aware copy review |
| T85 | New SaaS subprocessor retains copy | Recipient/copy inventory gap |
| T86 | Vendor only ACKs classification update | Not verified downstream propagation |
| T87 | Logs/APM trace baggage contains email | Classification/field-contract gap |
| T88 | BI raw Parquet staging despite aggregate report | Raw copy classification needed |
| T89 | Restore creates new copy in another region | Snapshot/copy inventory delta |
| T90 | Marketing flow has correct label but wrong purpose | Separate purpose control fails |
| T91 | JSON report verified 780 + stale 140 + missing 60 + unknown 20 | Totals 1000 |
| T92 | JSON label presence claims 920 | Verified+stale=920 |
| T93 | JSON verified 780/1000 | 78% exactly |
| T94 | Source connector 6/7 healthy | PARTIAL_WITH_DISCOVERY_GAP |
| T95 | Snapshot asOf T but metric computed T+3 days | Report stale context |
| T96 | Accuracy sample 2/80 critical errors | Findings only; no naive population estimate |
| T97 | Low-risk tests 99 pass, 1 high-risk unlabeled external flow | Gate/review remains |
| T98 | Tester no permission to inspect actual copy | UNKNOWN, not verified |
| T99 | Report uses latest taxonomy to rewrite old decisions | Audit temporal correctness FAIL |
| T100 | Asset coverage PASS, field/copy/flow UNKNOWN | Overall PARTIAL with owner |

### 35.1. Nhóm test và outcome rõ

- **T01–T10:** Inventory discovery, dedup, expected connectors và exclusions.
- **T11–T20:** Label states, taxonomy, provenance, conflicts và reviewer acceptance.
- **T21–T30:** Arithmetic, numerator/denominator, NULL, zero, cohort và averaging.
- **T31–T40:** Risk weights, veto rules, model governance.
- **T41–T50:** Freshness, drift, accuracy, sampling và disputes.
- **T51–T60:** Field/flow/copy lineage, inheritance, transformations.
- **T61–T70:** SQL reconciliation, gauges/PromQL, cardinality và safe telemetry.
- **T71–T80:** Alerting, discovery health, exceptions và versioned trends.
- **T81–T90:** Test/backup/vendor/log/BI/restore copies và purpose separation.
- **T91–T100:** Evidence consistency, limitations, quality uncertainty.

### 35.2. Một test cần cả positive và negative control

Ví dụ T12 kiểm nhãn UNKNOWN không được verified. Dùng cùng snapshot có một asset ACCEPTED + valid evidence để chắc chắn metric pipeline hoạt động; nếu tất cả assets trả null vì connector down, result là BLOCKED/INVALID_SNAPSHOT, không PASS đơn giản.

### 35.3. Test actual published series

Một SQL query đúng chưa bảo đảm PromQL/metric gauge đúng. Với isolated test pipeline, xác minh real exporter labels, schema versions, snapshot age và alert rule evaluation; tránh fake source report chỉ qua unit test.

### 35.4. Không làm phát tán data khi test

Tạo fake assets/copies, field paths và synthetic labels; không tải raw production customer table về CI. Một field chứa fake marker trong test vẫn có lifecycle; report failures chỉ ghi safe assetRef, state, source and reason.

### 35.5. Một hundred tests không chứng minh world completeness

Với shadow services, vendor backups và user downloads ngoài inventory, coverage có unknown. Báo rõ **đã kiểm những connector nào, timeline, scope, denominator, status và owner**, không ghi “100% phân loại dữ liệu toàn doanh nghiệp” từ test-only fixtures.

## 36. Runbook: phản ứng khi Classification coverage đáng ngờ

Một alert coverage không nên tự kích hoạt thao tác xóa dữ liệu hoặc cấp quyền rộng cho đội monitoring. Cần phân loại là **metric correctness, inventory/discovery gap, classification quality, critical exposure risk hoặc evidence uncertainty**.

### 36.1. Runbook A — Coverage đột ngột tăng từ 80% lên 100%

1. Xác minh metric spec version, denominator, snapshotRef và source timestamps.
2. Kiểm connector health: có crawler nào ngừng phát hiện assets không?
3. So inventory delta: new, removed, renamed, approved excludes.
4. Kiểm SQL JOIN, NULL handling và state totals; không dùng COUNT(Boolean).
5. Kiểm default INTERNAL/UNKNOWN có bị tính accepted không.
6. Đối chiếu một synthetic known-unverified asset vẫn trong denominator.
7. Kiểm scope filter, risk weights và cohort selection có đổi không.
8. Nếu snapshot sai, mark INVALID/STALE, không công bố 100%.
9. Sửa pipeline, backfill nếu đủ versioned evidence.
10. Báo nguyên nhân, phiên bản ảnh hưởng và owner/limitations.

### 36.2. Runbook B — Coverage giảm do discovery phát hiện nhiều assets mới

1. Phân biệt tăng denominator với giảm numerator vì stale.
2. Xác định source/region/account mới được khám phá, data category ước tính.
3. Chạy dedup/canonical identity để không đếm tài sản trùng.
4. Kiểm source scanner có còn healthy và không scan out-of-scope trái phép.
5. Gán data owner và approved classification review workflow.
6. Ưu tiên external/raw PII/SECRET paths theo risk, không xử lý FIFO mù.
7. Có thể áp conservative class và restrict sensitive flows khi policy yêu cầu.
8. Theo dõi onboarding/review SLA được duyệt.
9. Báo dynamic cohort giảm nhưng frozen cohort tiến độ tách biệt.
10. Không remove new assets khỏi catalog chỉ để phục hồi KPI.

### 36.3. Runbook C — Một field chứa PII bị gắn PUBLIC

1. Triage event classification sai từ scanner/QA/incident trong phạm vi được phép.
2. Hạn route/export/recipient chưa được review theo classification policy.
3. Kiểm nguồn rule/model/taxonomy, reviewer và evidence cũ.
4. Không copy raw email/notes vào metrics hoặc incident ticket.
5. Xác định scope impacted: API, DB views, cache, queue/DLQ, logs, BI, RAG, vendor.
6. Xem có actual unauthorized processing/transfer hay chỉ potential exposure.
7. Gắn current classification đúng theo authority, preserve lịch sử decision.
8. Đồng bộ downstream masking/ABAC/DLP/retention/egress policies.
9. Chạy synthetic regression và targeted high-risk sampling.
10. Báo **misclassification corrected** tách khỏi incident remediation copies cũ.

### 36.4. Runbook D — Nhãn được kế thừa nhưng parent đổi

1. Xác định source parent verdict, lineageRef và transformation.
2. Kiểm các children: Kafka topics, ETL outputs, BI, backups, object versions, AI chunks.
3. Đánh dấu derived decisions STALE khi dependency invalid.
4. Không gán PUBLIC tự động cho copies không còn provenance.
5. Re-evaluate class, recipient purpose và transformation evidence.
6. Chặn demotion không approved, dùng conservative class tạm nếu policy cho phép.
7. Cập nhật lineage version và downstream control mapping.
8. Kiểm cases partial, multi-source joins và transformations đã đổi schema.
9. Re-run field/flow/copy coverage tests.
10. Report extent affected và known unknown copies.

### 36.5. Runbook E — Connector discovery bị ngừng nhưng dashboard vẫn xanh

1. Tìm expected connector inventory và last successful scan.
2. Kiểm auth/permissions, schema parser, rate limit, collector health.
3. Ghi **PARTIAL/STALE**, không đưa zero new assets thành full coverage.
4. Không bật full data dump để khôi phục visibility.
5. Chạy isolated synthetic source/known-positive scan.
6. Đối chiếu snapshots trước/sau outage, tìm missed assets.
7. Reconcile canonical refs, dedup và verdict invalidation.
8. Thêm absent/heartbeat/scan success alert với owner.
9. Đánh giá high-risk operations trong blind window theo authority.
10. Closure chỉ khi scan/evidence đạt ở known scope, không hứa world completeness.

### 36.6. Runbook F — Risk weighted coverage tăng dù high-risk backlog tăng

1. Kiểm risk_weight_model_version và tier assignments.
2. Review changes in model/weights với governance.
3. Đối chiếu high-risk unverified absolute counts và source paths.
4. Kiểm unknown weights có bị zero/suppress không.
5. Kiểm group numerator/denominator, SQL SUM FILTER NULL handling.
6. Tách missing vs stale vs disputed high-risk cases.
7. Rà external SECRET/PII flows cần critical veto.
8. Ưu tiên remediation theo exposure/persistence/recipient, không chỉ tỷ lệ.
9. Bổ sung alert high-risk gap độc lập.
10. Báo weighted percent kèm critical backlog và model assumptions.

### 36.7. Runbook G — Nhãn cũ vẫn verified sau schema migration

1. Xác định table/column/copy version và sourceFingerprint.
2. Kiểm CI schema diff đã trigger classification recheck chưa.
3. Gỡ VERIFIED_CURRENT nếu current policy yêu cầu re-evaluation.
4. Gán field paths mới vào denominator.
5. Đối chiếu current taxonomy và reviewer authority.
6. Chạy controlled synthetic content detection/owner review khi cần.
7. Đồng bộ serializer/masking/retention/egress mapping.
8. Kiểm shadow materialized views và downstream copies.
9. Thêm test schema drift/reviewDueAt boundary.
10. Chốt với scope, sample quality và rollout status.

### 36.8. Runbook H — CI artifact hoặc vendor copy thiếu phân loại

1. Xác nhận new asset/copy trong inventory, source lineage và data class.
2. Kiểm test data provenance, có production-derived data hoặc credentials không.
3. Nếu lộ secret thật, kích hoạt revoke/rotate theo incident workflow.
4. Không tải raw artifact/vendor data vào common dashboard để phân loại.
5. Hạn permissions/recipient theo policy khi chưa rõ class.
6. Phân loại source/copy đúng mức và owner/retention registry.
7. Kiểm artifact retention/backup/region/subprocessors.
8. Dùng synthetic fixtures trong QA để test pipeline.
9. Ghi UNKNOWN nếu vendor internal copy không quan sát được.
10. Báo coverage theo known copies và limitations, không tự tính external provider verified.

### 36.9. Runbook I — Data quality sampler phát hiện nhiều nhãn sai

1. Xác nhận sampling design, strata và reviewer protocol.
2. Phân tách false negative critical và false positive excessive restriction.
3. Không suy population error rate từ oversampled high-risk cases nếu chưa weight.
4. Kiểm classifier model/rule version mới, confidence thresholds.
5. Xem training/test data provenance và privacy authorization nếu ML scanner.
6. Thêm independent reviewers cho contentious findings.
7. Điều chỉnh acceptance gates và targeted reclassification.
8. Ưu tiên source/recipient paths có actual enforcement impact.
9. Chạy holdout synthetic cases và reviewed sample regression.
10. Báo coverage vs accuracy riêng; ghi confidence/limitations.

### 36.10. Runbook J — Người vận hành yêu cầu “xóa các UNKNOWN cho KPI xanh”

1. Từ chối thay đổi classification/scope không có bằng chứng/approval.
2. Giải thích UNKNOWN là trạng thái quản trị, không phải dữ liệu phải xóa.
3. Xác minh asset còn active/in scope và có preservation/retention obligations.
4. Gán data owner và review classification đúng thứ tự priority.
5. Không purge production row, backup hoặc legal-hold content chỉ để giảm denominator.
6. Có thể restrict processing of unknown-sensitive flows theo policy.
7. Chỉ out-of-scope khi có chính sách, owner, lý do và expiry rõ.
8. Tách governance KPI khỏi lifecycle disposition.
9. Đo honest backlog reduction bằng accepted verdicts, không xóa số liệu.
10. Escalate incentive issue và ghi metric-contract review.

### 36.11. Kết luận runbook phải có phạm vi

> Snapshot inventory V118 có 1.000 tài sản in-scope đã biết, 780 nhãn verified-current (78%) và 220 chưa verified. Một trong bảy expected discovery connectors không healthy, một số external copies chưa kiểm; vì vậy đây là **coverage trên known inventory**, overall **PARTIAL**. Chúng tôi chưa có đủ evidence kết luận mọi dữ liệu trong doanh nghiệp đã được phân loại đúng hoặc các controls masking/retention đang thực thi.

## 37. Case study: KPI phân loại cho nền tảng đặt lịch đa tenant

**Kiến trúc giả định:** Spring Boot booking API, PostgreSQL, Kafka outbox/retry/DLQ, Redis, object storage, BI warehouse, AI/RAG support search, monitoring logs/APM và notification SaaS. Dữ liệu có booking/customer records, contact fields, support notes, events, audit metadata và test artifacts.

### 37.1. Data-flow map

~~~mermaid
flowchart LR
    A["PostgreSQL booking/customer"] --> B["Spring Boot API"]
    A --> C["Outbox/CDC"]
    C --> D["Kafka main topics"]
    D --> E["Retry/DLQ"]
    D --> F["Notification vendor"]
    A --> G["BI staging/aggregate"]
    A --> H["Backups/replicas"]
    B --> I["Redis/cache and exports"]
    B --> J["Logs/APM"]
    A --> K["Support RAG/documents"]
    K --> L["Vector store/provider"]
    M["Discovery/canonical inventory"] --> N["Classification metric evaluator"]
    A --> M
    D --> M
    E --> M
    G --> M
    H --> M
    J --> M
    K --> M
    L --> M
    O["Owner, taxonomy, purpose and lineage"] --> N
    N --> P["Safe dashboard/QA alerts"]
~~~

### 37.2. Tập synthetic assets (đơn vị chỉ là ví dụ)

| Ref giả lập | Kind | Risk weight | Nhãn current | Verdict |
|---|---|---:|---|---|
| booking.table | Table | 8 | CONFIDENTIAL | VERIFIED |
| booking.status | Column | 2 | INTERNAL | VERIFIED |
| customer.email | Column | 9 | PERSONAL_CONTACT | VERIFIED |
| customer.secondary_email | Column | 9 | UNKNOWN | UNCLASSIFIED |
| support.notes | Field | 10 | CONFIDENTIAL | STALE |
| booking.events | Topic | 6 | CONFIDENTIAL | VERIFIED |
| reminder.retry | Topic | 8 | PERSONAL_CONTACT | VERIFIED |
| reminder.dlq | Topic | 9 | UNKNOWN | DISPUTED |
| customer.csv.exports | File set | 10 | INTERNAL | REVIEW_PENDING |
| monitoring.traces | Log stream | 8 | INTERNAL | VERIFIED |
| booking.backup | Backup | 9 | CONFIDENTIAL | VERIFIED |
| support.vector | Index | 9 | UNCLASSIFIED | UNCLASSIFIED |

**Lưu ý:** Bảng này **trộn các assetKinds để minh họa risk inventory**, không thay cho KPI field-level/asset-level từng lớp. Khi tính một tỷ lệ, chỉ sử dụng rõ **một scope/measurement unit = canonical resource entries trong tập synthetic** và không giả định table/field/topic tương đương ý nghĩa ngoài phép đếm đã công bố.

### 37.3. Tính toán không trọng số và có trọng số

Có **12 resources**, **7 VERIFIED** (booking.table, booking.status, customer.email, booking.events, reminder.retry, monitoring.traces, booking.backup):

~~~text
Verified resource coverage = 7 / 12 = 58.33%

Total risk weight =
  8 + 2 + 9 + 9 + 10 + 6 + 8 + 9 + 10 + 8 + 9 + 9
= 97

Verified risk weight =
  8 + 2 + 9 + 6 + 8 + 8 + 9
= 50

Risk-weighted verified coverage =
  50 / 97 ≈ 51.55%

Unverified resource count = 5
Risk weight unverified = 47
~~~

Các trọng số/nhãn là giả lập. Không lấy tỷ lệ này làm “percentage data safe” vì chưa đánh value correctness, enforcement hay discovery outside inventory.

### 37.4. Tình huống sai lầm đầu tiên

Một developer thêm **secondary_email** vào Customer entity nhưng table booking đã labeled CONFIDENTIAL. Dashboard asset-only không thay đổi, nhưng field-level coverage giảm. Correct action:
1. Discovery schema diff tạo new fieldRef.
2. Label absent/UNKNOWN; status REVIEW_REQUIRED.
3. Tăng denominator field-level, không tăng verified.
4. Field owner/classifier review với synthetic evidence.
5. Sau acceptance và downstream contract check, chuyển VERIFIED.
6. Theo dõi masking/export/retention mapping riêng.

### 37.5. Tình huống sai lầm thứ hai

Kafka DLQ chứa original contact payload nhưng được inherited label PUBLIC từ một message wrapper sai. Reviewer phát hiện conflict giữa source PERSONAL_CONTACT và copy PUBLIC. Correct action:
- Mark copy DISPUTED; không count verified.
- Chặn/giới hạn unauthorized consumer access theo policy.
- Re-evaluate source→DLQ lineage + data categories/retention.
- Test schema keys/headers/value và old replay.
- Report per-copy classification, not assuming source verdict proves downstream.

### 37.6. Tình huống sai lầm thứ ba

Một object export có label INTERNAL nhưng chứa raw customer notes. Risk-weighted metric tính nó như covered nếu chỉ check LABEL_PRESENT; **verified criteria** yêu cầu independent acceptance và critical misclassification review. Khi asset validated wrong, không cộng vào VERIFIED và tạo risk/high-priority ticket.

### 37.7. Tình huống sai lầm thứ tư: missing connector

Cloud archive connector bị down, không phát hiện 200 objects mới. Tỷ lệ trên known resources có thể tăng vì 3 resources đã review, nhưng overall status = **PARTIAL_DISCOVERY**. Dashboard phải ghi connector gap; không ước lượng hidden objects là zero.

### 37.8. Test pipeline bằng metadata synthetic

~~~mermaid
sequenceDiagram
    participant QA as Test suite
    participant Disc as Discovery mocks
    participant Cat as Catalog snapshot
    participant Ver as Classification verdicts
    participant Calc as Coverage calculator
    participant Met as Prometheus exporter
    participant Review as Governance reviewer

    QA->>Disc: Seed 12 synthetic resources
    Disc->>Cat: Canonical inventory at T
    QA->>Ver: Seed accepted/stale/disputed/unknown verdicts
    QA->>Calc: Evaluate current policy and version
    Calc->>Ver: Resolve current decisions
    Calc->>Cat: Reconcile in-scope denominator
    Calc-->>QA: 7 verified / 12 eligible
    Calc->>Met: Publish low-cardinality aggregate gauges
    QA->>Met: Assert count and snapshot labels
    QA->>Disc: Simulate connector outage
    Calc->>Review: Report PARTIAL discovery and owner
~~~

### 37.9. Sau remediation thì metric thay đổi thế nào?

Giả sử source owner xác minh secondary_email, support.notes, reminder.dlq; 3 assets chuyển VERIFIED, không có asset/weight change:

~~~text
Verified resources: 7 + 3 = 10
Eligible resources: 12
Resource verified coverage: 10 / 12 = 83.33%

Added verified risk weight: 9 + 10 + 9 = 28
Weighted verified: (50 + 28) / 97 = 78 / 97 ≈ 80.41%

Remaining unverified: customer.csv.exports, support.vector
High-risk gaps still exist.
~~~

Đây là cải thiện classification decision status, **không chứng minh** old DLQ events đã bị purged, CSV exports đã được masked hoặc RAG ACL đang đúng. Release reviews phải xem các metrics tương ứng.

### 37.10. Report cuối không dùng một điểm số duy nhất

~~~json
{
  "caseRef": "booking-classification-metrics-demo",
  "snapshot": "synthetic-snapshot-v2",
  "metricSpecVersion": 2,
  "unit": "CANONICAL_RESOURCE_ENTRY",
  "knownEligible": 12,
  "verifiedBefore": 7,
  "verifiedAfter": 10,
  "riskWeightModel": "TEST_WEIGHTS_V1",
  "weightedPctBefore": 51.55,
  "weightedPctAfter": 80.41,
  "fieldCoverage": "PARTIAL_NOT_FULLY_ASSESSED",
  "flowCopyCoverage": "PARTIAL",
  "connectorHealth": "ONE_ARCHIVE_SOURCE_UNHEALTHY",
  "externalVendorCopies": "UNKNOWN",
  "controlEnforcement": "NOT_ASSESSED_BY_THIS_METRIC",
  "overallAssurance": "PARTIAL_WITH_OWNER",
  "rawPersonalValuesStored": false
}
~~~

### 37.11. Hai câu hỏi cho nhóm quản trị

- Có **dữ liệu mới chưa biết** xuất hiện ngoài catalog không?
- Những dữ liệu **đã biết** có current classification đúng, và downstream copies có đủ owner/purpose/retention policy không?

Câu đầu thuộc discovery, câu sau thuộc classification quality/propagation, không thể suy cái này từ cái kia.

## 38. KPI và SLI của chương trình classification coverage

| Chỉ số | Cách đo | Hạn chế/điều kiện |
|---|---|---|
| Inventory known coverage | Discovered expected sources/assets | External shadow area có thể unknown |
| Connector health | Healthy/expected connectors, scan ages | Heartbeat alone không đủ |
| Label presence | Valid label codes / known eligible | Không phản ánh accuracy |
| Verified-current coverage | Accepted fresh valid / known eligible | Cần evidence/owner/version |
| Field-level coverage | Verified field paths / required field paths | Unstructured cần unit khác |
| Flow-level coverage | Verified source→sink edges / known edges | Unknown flow discovery |
| Copy-level coverage | Verified copies / known copies | Vendor/backups limitations |
| Risk-weighted coverage | Weighted verified / weighted eligible | Weight model review |
| Critical unverified count | Count critical gaps | Gating tùy policy |
| Stale label age | Time since revalidation due | Event-driven triggers vẫn quan trọng |
| Taxonomy conflict backlog | Disputed decisions count/age | Reviewer authority |
| Underclassification findings | High-impact mislabels in QA sample | Sampling bias |
| Sample accuracy | Reviewed correct / reviewed sample | Không tự globalize |
| Reclassification throughput | Accepted decisions over interval | Tránh incentive approve sai |
| New asset classification lead time | First seen → accepted verdict | Scope/purpose SLO |
| Verified lineage propagation | Current child/parent verdicts | Depends on transformation |
| Masking control coverage | Runtime masked sensitive fields | Metric riêng |
| Purpose mapping coverage | Approved purposes / required flows | Metric riêng |
| Retention mapping coverage | Copies with approved lifecycle policy | Metric riêng |
| Known unknown-copy backlog | Copies without evidence | Discovery incompleteness |
| Safe telemetry conformance | No unapproved labels/PII in metrics | Needs real tests |
| Snapshot quality | Reconciliation + timestamp freshness | Missing source status |
| Exclusion governance | Approved/in-date scope exclusions | Prevent denominator gaming |

### 38.1. SLO phải có phiên bản và data owner

Ví dụ “critical datasets 100% current verified before production sharing” có thể là policy doanh nghiệp; nhưng không tự áp cho mọi tình huống/hợp đồng. Ghi risk class, scope, deadline và exception workflow.

### 38.2. Metric khi source thiếu dữ liệu

Nếu assetKind có no-data vì collector down, đừng hiển thị 100% hoặc 0% như performance. Hiển thị N/A/STALE/PARTIAL và alert source health.

### 38.3. Trend cần giải thích nguyên nhân

Tỷ lệ giảm vì tăng discovery có thể là thành công inventory; tỷ lệ tăng vì xóa assets chưa classified là cảnh báo governance. Biểu đồ nên có new/removed/stale/reverified deltas và policy version markers.

### 38.4. Severity quan trọng hơn điểm trung bình

Một SECRET external flow unclassified có thể nghiêm trọng hơn 300 test fixtures chưa được review. Không dùng overall average để tự phê duyệt mọi luồng dữ liệu.

### 38.5. Người kiểm toán cần evidence khác dashboard

Dashboard aggregate cho vận hành; auditor có thể cần restricted snapshot, versioned verdicts, owner decisions, sample QA, exceptions, connector gaps và traceability. Không đưa raw customer content vào báo cáo chỉ để tạo “bằng chứng”.

## 39. Năm mươi sai lầm thường gặp khi đo Classification coverage

1. **Công bố 100% mà không nói mẫu số là known assets hay toàn hệ.**
2. **Chỉ đếm assets có trong catalog và bỏ shadow copies không được khám phá.**
3. **Đếm label UNKNOWN/UNCLASSIFIED như classified.**
4. **Coi một nhãn default INTERNAL là reviewed và accurate.**
5. **Coi nhãn PROPOSED của scanner là accepted mà không có policy.**
6. **Coi owner review là chứng cứ tuyệt đối nhãn không sai.**
7. **Giữ nhãn VERIFIED khi schema đã thêm fields hoặc content drift.**
8. **Không tính classification freshness và reviewDueAt.**
9. **Đổi taxonomy mà không version verdict và report.**
10. **Lấy decision có timestamp mới nhất bất kể authority/conflict.**
11. **Không dedup assets được thấy bởi nhiều crawlers.**
12. **Đếm cùng bảng ở hai regions hai lần mà không định nghĩa copy unit.**
13. **Bỏ missing source khỏi denominator khi connector lỗi.**
14. **Biến denominator=0 thành 100%.**
15. **Báo zero unclassified khi scanner offline, nhưng lại coi green.**
16. **Dùng SQL COUNT(Boolean) để đếm TRUE.**
17. **LEFT JOIN NULL rồi NOT verified làm lọt assets khỏi backlog.**
18. **Average team percentages thay tổng numerator/denominator.**
19. **So trend khi một kỳ đo tables, kỳ sau đo columns.**
20. **Không báo source snapshotAsOf và version của metric spec.**
21. **Xóa unclassified assets khỏi catalog để tăng KPI.**
22. **Gán out-of-scope không có owner/expiry/approval.**
23. **Để risk weight của unknown assets bằng zero.**
24. **Tự giảm weights để weighted coverage tăng.**
25. **Bỏ alert critical unverified path vì overall >95%.**
26. **Đánh đồng volume-based weighting với actual sensitivity.**
27. **Một table có label rồi coi mọi nested JSON fields được cover.**
28. **Không kiểm Kafka headers, retry/DLQ và consumer flows.**
29. **Coi classification của source tự áp đúng lên mọi backup/vendor copy.**
30. **Không invalidate inherited labels khi source/lineage đổi.**
31. **Join nhiều sources nhưng lấy nhãn thấp nhất làm kết quả.**
32. **Hạ class sau hashing hoặc embedding không có linkability review.**
33. **Coi aggregate small group tự anonymous.**
34. **Lấy label từ file name/column name mà không đánh quality.**
35. **Lưu raw PII sample trong metadata catalog/metric label.**
36. **Dùng customer email, exact asset path như Prometheus labels.**
37. **Xuất Counter cho current classified asset count rồi không thể giảm.**
38. **Không test absent series và exporter name/label drift.**
39. **Publish partial snapshot như complete khi pipeline scan lỗi.**
40. **Không reconcile state counts với eligible denominator.**
41. **Dùng sample review chọn toàn assets dễ để báo accuracy cao.**
42. **Suy false-negative rate toàn hệ từ 20 synthetic cases.**
43. **Không nêu confidence/limitations của stratified sampling.**
44. **Không test schema change và field-level regression trước merge.**
45. **Không có owner cho disconnected source hoặc disputed verdict.**
46. **Coi classification coverage là đã bật masking/RBAC/DLP.**
47. **Coi classification verified là đã mapping retention và xóa đúng.**
48. **Tuyên bố legal/privacy compliance từ một metric duy nhất.**
49. **Đóng incident vì label được sửa mà không đánh historical copies.**
50. **Dùng KPI đẹp để thay thế inventory/quality review thật.**

### 39.1. KPI dễ bị tối ưu sai khi không có chất lượng

Nếu chỉ thưởng team theo label presence, họ có thể điền INTERNAL hàng loạt. Verified-current criteria, sampling accuracy, critical false negatives và reviewer acceptance giúp giảm incentive gaming.

### 39.2. Một nhãn có thể đúng nhưng vẫn chưa đủ

Customer email có nhãn PERSONAL_CONTACT chính xác, nhưng BI export không có approved purpose, DLQ chưa có retention và RAG index thiếu ACL. Classification coverage có thể 100% trên những assets này nhưng business/security controls vẫn fail. Báo riêng.

### 39.3. Mẫu số là một phần của chính sách

Ai được đưa asset vào hoặc loại khỏi denominator thực chất quyết định KPI. Mọi scope change cần version, review và audit, không chỉ sửa một filter SQL.

## 40. Bài tập thực hành: xây Classification coverage metrics có thể tin

**Bối cảnh:** Nhóm phát triển Spring Boot đa tenant có PostgreSQL, Kafka, Redis, object storage, BI, backup, CI artifacts, RAG/AI và SaaS vendor. Data catalog mới chỉ đếm table tags. Nhiệm vụ là xây **bộ metrics bổ sung 2** dựa trên snapshot có nguồn gốc, kiểm chất lượng nhãn và ghi rõ giới hạn.

### Bài tập 1 — Định nghĩa hai loại coverage

Viết metric contracts cho label presence và verified-current. Liệt kê trạng thái label UNKNOWN, PROPOSED, STALE, DISPUTED và cách chúng ảnh hưởng numerator.

### Bài tập 2 — Thiết kế denominator

Xác định eligible canonical assets và out-of-scope approvals. Giải thích khi nào denominator=0 là N/A, khi nào là discovery failure.

### Bài tập 3 — Inventory discovery

Thiết kế nguồn dữ liệu cho PostgreSQL schemas, Kafka topics/DLQs, S3 buckets/exports, log collectors, BI, test/CI, RAG và vendor recipients. Gắn owner và scan health.

### Bài tập 4 — Dedupe nguồn catalog

Dùng synthetic records mô phỏng một asset xuất hiện từ hai scanners; xây canonical identity, tránh tính hai lần và giữ provenance của từng nguồn.

### Bài tập 5 — State machine

Vẽ transitions DISCOVERED → PROPOSED → VERIFIED → STALE/DISPUTED → REVERIFIED. Kiểm policy change và label demotion review.

### Bài tập 6 — Field-level paths

Table có 7 fields; một nested contact field mới UNKNOWN. Tính asset coverage và field coverage riêng, giải thích vì sao một số không thay số kia.

### Bài tập 7 — Copy-level classification

Cho source PERSONAL_CONTACT đi qua Kafka main, retry, DLQ, APM logs và vendor. Xác định copy nào có inherited valid label, copy nào cần independent review.

### Bài tập 8 — Risk weights

Dùng sáu synthetic assets ở mục 8, tính 4/6 và 13/31. Tạo case high-risk unverified 1 asset trong tổng 500 assets và quyết định có veto signal hay không.

### Bài tập 9 — SQL coverage

Viết PostgreSQL query với LEFT JOIN inventory/verdict, COUNT FILTER và COALESCE. Test asset chưa có verdict không biến mất khỏi denominator hoặc NOT_VERIFIED group.

### Bài tập 10 — Weighted SQL

Thêm riskWeight; dùng SUM FILTER, NULLIF và approved weight model version. Test 0 verified items và denominator zero.

### Bài tập 11 — Snapshot reconciliation

Tạo 100 synthetic assets, nhưng state aggregate thành 102 vì STALE và DISPUTED được double count. Thiết kế validation để reject incomplete/invalid snapshot.

### Bài tập 12 — Label freshness

Đưa schemaFingerprint mới và reviewDueAt quá hạn; xác minh current verified giảm, historical decision vẫn còn cho audit.

### Bài tập 13 — Taxonomy migration

Đổi tên/meaning của class INTERNAL/CONFIDENTIAL. Lập compatibility map và reclassification workflow, không âm thầm coi các nhãn cũ luôn hợp lệ.

### Bài tập 14 — Prometheus gauges

Dùng aggregate gauges verified/unclassified/stale/disputed và authoritative denominator. Đảm bảo không đưa raw source IDs hoặc email vào labels.

### Bài tập 15 — No-data/absent series

Giả lập exporter không phát verified=0, sau đó collector dừng. Kiểm PromQL và alert logic không biến missing series thành 0% hay 100% có nghĩa.

### Bài tập 16 — Alert rules

Thiết kế alerts cho high-risk unknown outbound flow, stale snapshot, connector down, drastic coverage drop và approved exclusion expiry. Gán owner/runbook.

### Bài tập 17 — Risk-stratified QA

Tạo synthetic reference sample gồm PUBLIC, INTERNAL, PERSONAL và SECRET. Tính accepted accuracy theo sample, nêu vì sao oversampling SECRET không được suy population accuracy bằng average thô.

### Bài tập 18 — False negatives trong free text

Một cột notes không tên nhạy cảm nhưng chứa synthetic contact marker. Thiết kế restricted on-source scan và safe evidence, không gửi raw sample vào metrics.

### Bài tập 19 — Lineage invalidation

Thay source label/taxonomy version, kiểm Kafka retry/DLQ/BI copies inherited verdict bị re-evaluate theo policy. Test transformation-approved class reduction.

### Bài tập 20 — Cohort trend

Tuần 1 có 90/100 verified, tuần 2 khám phá thêm 100 assets. Tính dynamic 90/200 và frozen 90/100; giải thích hai số không mâu thuẫn.

### Bài tập 21 — Owner backlog

Gán unclassified/stale/disputed assets cho data owners, SLA theo severity, review/expiry của exclusions. Xây bảng priority không chỉ FIFO.

### Bài tập 22 — Classification vs controls

Một dataset verified CONFIDENTIAL nhưng cache và BI export lộ raw email. Viết separate masking/access/sharing metrics và giải thích classification không chứng minh runtime enforcement.

### Bài tập 23 — Data retention mapping

Tạo classification/copy registry cho logs, DLQ, exports, backups, vendor; kiểm owner/purpose/T0/retention mapping. Đừng gọi classification coverage là copy deletion verified.

### Bài tập 24 — End-to-end 100-case plan

Chọn tối thiểu 30 trong T01–T100, có critical cases về denominator zero, SQL NULL, missing connector, inherited stale, field new, risk weights, sampling bias, PromQL missing series, PII in metric label, backup/vendor unknown. Ghi environment, versions, expected evidence.

### Bài tập 25 — Governance acceptance memo

Viết memo nêu scope, metric spec version, taxonomy, denominator/numerator, connector health, current verified/label presence, risk-weight model, high-risk gaps, sample QA, snapshot freshness, unknown copies, release gating và owners. Không tuyên bố “toàn doanh nghiệp đã an toàn” từ catalog snapshot.

### 40.1. Rubric đánh giá

| Hạng mục | Điều kiện đạt |
|---|---|
| Định nghĩa | Mẫu số, tử số, state/units, version minh bạch |
| Discovery | Source/connectors có health và canonical refs |
| Label quality | Verified ≠ present; stale/disputed không tự đếm |
| Time | Snapshot watermark và review freshness đúng |
| Lineage | Field/flow/copy propagation có version |
| Risk | Weight model approved; high-risk veto riêng |
| SQL | COALESCE NULL, COUNT FILTER, denominator zero |
| Metrics | Gauges, safe cardinality, missing series handling |
| Alerting | Threshold/health/critical gaps với runbook |
| Quality | Stratified sample, underclassification review |
| Governance | Owner, exclusions, audit và remediation |
| Honesty | PARTIAL/UNKNOWN thay false “all data safe” |

### 40.2. Phạm vi kiểm thử an toàn

Dùng **synthetic inventory**, không đọc full production customer data bằng tài khoản monitoring không được phép. Không gắn PII thật trong metrics labels hoặc CI logs; không gửi canary tới external endpoint chưa duyệt. Nếu provider/backup/tenant data không đủ quyền đánh giá, kết luận **UNKNOWN/PARTIAL** và giao owner, không tự thao tác phá dữ liệu hoặc nâng quyền để làm KPI xanh.

## 41. Checklist nghiệm thu Classification coverage (bổ sung 2)

Checklist phù hợp để reviewer đánh giá **tính trung thực của KPI, khả năng phát hiện rủi ro phân loại thiếu/sai và chất lượng bằng chứng**. Các ô đã đánh dấu chỉ có hiệu lực với scope, snapshot, metric/policy version và method thực sự được kiểm.

### 41.1. Metric contract, scope và denominator

- [ ] Metric có tên, mục đích, owner và version.
- [ ] Measurement unit được định nghĩa: asset, field, flow hoặc copy.
- [ ] Canonical asset identity rõ và đã deduplicate.
- [ ] In-scope population có policy/owner và snapshot watermark.
- [ ] Mọi exclusion có approval, lý do và review/expiry.
- [ ] Denominator không bỏ assets chưa có verdict.
- [ ] Denominator zero được báo N/A và xem inventory health.
- [ ] Unknown/unclassified không được tính như verified.
- [ ] Có current/dynamic cohort và frozen-cohort trend khi cần.
- [ ] New, removed, renamed và moved assets có delta audit.
- [ ] Assets ở regions/accounts/environments khác nhau có copy semantics rõ.
- [ ] Không trộn table, field, flow, copy trong một tỷ lệ không giải thích.
- [ ] Report nêu scope “known inventory”, không tự gọi all enterprise.
- [ ] Mọi công thức được xác nhận bằng synthetic arithmetic fixtures.

### 41.2. Discovery, lineage và source health

- [ ] Danh sách expected DB/cloud/Kafka/BI/log/CI/vendor connectors có authority.
- [ ] Mỗi connector có lastSuccessfulScan, scope và owner.
- [ ] Scan failures không được coi “không có asset”.
- [ ] Missing source tạo PARTIAL/UNKNOWN và review ticket.
- [ ] Crawler duplicate/late arrival được canonicalize.
- [ ] Một snapshot chỉ được publish khi reconciliation pass.
- [ ] Snapshot age, source scan time và computedAt được hiển thị riêng.
- [ ] Lineage source→derived→copy được version hóa.
- [ ] Parent label stale làm dependent copies re-evaluate theo policy.
- [ ] Kafka retry/DLQ, object versions, backups và AI/RAG được inventory.
- [ ] External vendor/subprocessor có owner và unknown-copy status.
- [ ] Mọi shadow data flow mới có discovery/trust boundary review.
- [ ] New schema/recipient/region/source triggers updated classification review.

### 41.3. Classification decision và accuracy

- [ ] Taxonomy labels hợp lệ theo taxonomy version current.
- [ ] Một asset có một current resolved verdict hoặc no verdict.
- [ ] Label PROPOSED chưa accepted không được verified.
- [ ] Nhãn DISPUTED/REVOKED/STALE không được verified.
- [ ] Evidence/reviewer/approved automation provenance đạt yêu cầu.
- [ ] ReviewDueAt và event-driven freshness được kiểm.
- [ ] Schema/sourceFingerprint match với verdict hoặc recheck.
- [ ] Field paths mới/nested JSON/unstructured documents có granularity phù hợp.
- [ ] Source and copy inherited labels có transformation/lineage proof.
- [ ] Lowering classification cần approval và linkability/inference review.
- [ ] Underclassification và false-positive findings được báo riêng.
- [ ] Accuracy QA có sample design/independent reviewer.
- [ ] Stratified sample được diễn giải đúng; không suy global từ oversampling.
- [ ] Secret/PII finding critical được prioritization theo risk, không che bằng score.

### 41.4. Formula, SQL và risk weighting

- [ ] Verified is subset of valid labeled; valid labeled subset eligible.
- [ ] SQL LEFT JOIN giữ assets không có verdict trong denominator.
- [ ] SQL Boolean NULL được normalize để NOT_VERIFIED không bị mất.
- [ ] Không dùng COUNT(boolean) để đếm các giá trị TRUE.
- [ ] State breakdown exhaustive và mutually exclusive khi cộng totals.
- [ ] Zero denominator không auto xuất 100%.
- [ ] Ratio tính tổng counts, không average percentages không cùng denominator.
- [ ] Weighted numerator/denominator dùng same eligible population.
- [ ] Risk weights có approved model version và không âm/zero tùy tiện.
- [ ] Unknown risk assets không bị bỏ bằng weight=0.
- [ ] Risk weights/model migration được đánh dấu khi so trend.
- [ ] High-risk unverified count/veto được báo riêng weighted percent.
- [ ] Asset-level, field-level, flow-level và copy-level KPIs được tách rõ.
- [ ] Classification coverage không bị nhân tùy tiện với discovery/accuracy ratio.
- [ ] Kết quả case study/SQL/PromQL đã được đối chiếu cùng synthetic snapshot.

### 41.5. Telemetry, dashboard và alert quality

- [ ] Prometheus dùng gauges cho current asset counts.
- [ ] Counters chỉ dùng cho event totals thích hợp.
- [ ] Labels là low-cardinality controlled enums, không raw asset path/customer IDs.
- [ ] Không có email, phone, tokens hoặc raw data trong metrics/alert annotations.
- [ ] Zero-state gauges và missing-series behavior được integration test.
- [ ] Các series exporter thực khớp PromQL/rule naming.
- [ ] Connector health và snapshot freshness có alerts độc lập.
- [ ] UI phân biệt stale/no-data/unknown/zero assets.
- [ ] Dashboard hiện numerator, denominator, metric spec version và snapshot time.
- [ ] Dashboard có state breakdown, critical gaps và owner backlog.
- [ ] Threshold/SLI/SLO do owner/policy phê duyệt, không hardcode tùy tiện.
- [ ] Alert suppression/exclusion có owner, scope, approval và expiry.
- [ ] Alerts route đúng app/data governance/security/platform owners.
- [ ] Drill-down asset details được RBAC/ABAC bảo vệ.
- [ ] Trend có marker khi taxonomy/metric unit/weight model đổi.
- [ ] Không dùng dashboard xanh làm bằng chứng không còn data exposure.

### 41.6. Mục đích, bản sao, controls và lifecycle

- [ ] Data classification liên kết đúng approved purpose và processing scope.
- [ ] Cross-tenant/record ownership được kiểm ở runtime nếu dữ liệu nhạy cảm.
- [ ] Masking/redaction enforcement coverage được đo riêng.
- [ ] Data-sharing/recipient approval được đo riêng classification.
- [ ] Retention mapping/T0/lifecycle completeness được đo riêng.
- [ ] Copies trong logs/APM, CI/test, exports, DLQ và backups có classification.
- [ ] RAG documents/chunks/embeddings và provider prompt flows được review.
- [ ] Pseudonymized/aggregate/hashed data không mặc định PUBLIC.
- [ ] Corrected/deleted data có per-sink propagation/lifecycle evidence.
- [ ] Vendor ACK không tự đồng nghĩa downstream classification/disposal verified.
- [ ] Source label đúng không tự chứng minh copies đã xóa hoặc access được hạn.
- [ ] Unknown sensitive data may require conservative restriction theo policy.
- [ ] Data owner và privacy/security review những đường mới trước sharing.

### 41.7. Kiểm thử, evidence và báo cáo

- [ ] Synthetic fixtures là default cho unit/integration tests.
- [ ] T01–T100 được chọn theo risk và test coverage denominator rõ.
- [ ] Test labels UNKNOWN, PROPOSED, STALE, DISPUTED và no-verdict.
- [ ] Test new field/schema drift và inheritance invalidation.
- [ ] Test risk weights, critical veto và false score improvements.
- [ ] Test connector outage, partial snapshot và positive health control.
- [ ] Test SQL NULL, zero denominator, state reconciliation và duplicates.
- [ ] Test weighted example và case study arithmetic.
- [ ] Test real metric exporter, missing series, rule evaluation.
- [ ] Test source-only metric vs field/flow/copy-level gaps.
- [ ] Test underclassification QA với independent synthetic sample.
- [ ] Evidence chỉ gồm safe refs, method, policy/version, time và limitations.
- [ ] Mọi BLOCKED/UNKNOWN/PARTIAL được báo đúng, không tự PASS.
- [ ] Classification registry/metric report có ACL, retention và audit riêng.
- [ ] Không đính raw PII/secret vào CI logs, dashboards hoặc incident tickets.
- [ ] Findings có owner, priority và remediation strategy.
- [ ] Review kỹ thuật và QA học thuật chuyên môn được thực hiện ở đúng bước.

**Ghi nhớ:** **Classification coverage (bổ sung 2)** không phải phép đếm bao nhiêu bảng đã có một ô “nhãn”. Muốn chỉ số đáng tin, phải đo **đúng mẫu số tài sản trong scope, một tử số verified-current có provenance, taxonomy, freshness và đúng granularity**, đồng thời nêu **discovery health, chất lượng nhãn, fields/flows/copies, risk weights, critical unknown gaps và owner của vùng chưa biết**. Tỷ lệ 99% trên catalog không chứng minh thế giới ngoài catalog đã được phát hiện, nhãn PUBLIC là đúng, hoặc masking, retention, sharing và deletion đều được thực thi. Hãy dùng **SQL NULL-safe, snapshot reconciliation, gauge metrics với labels an toàn, synthetic QA, alerting sensor health, lineage invalidation và evidence theo phạm vi**. Khi catalog/backup/vendor/AI/test copies chưa quan sát được, báo **PARTIAL/UNKNOWN** với trách nhiệm xử lý cụ thể; đừng dùng một phần trăm đẹp để che khoảng trống phân loại hoặc phơi lộ dữ liệu.
