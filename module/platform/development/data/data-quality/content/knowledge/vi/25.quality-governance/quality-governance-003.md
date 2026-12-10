# Quản lý danh mục dữ liệu trọng yếu và quy tắc liên quan

## Mục tiêu bài học

Không phải mọi trường dữ liệu đều có mức độ rủi ro như nhau. Một trường mô tả hàng hóa sai chính tả có thể được sửa trong kỳ cập nhật tiếp theo; nhưng **số tiền thanh toán, mã định danh khách hàng hoặc quyền truy cập** sai có thể ảnh hưởng trực tiếp đến đối soát, báo cáo, an toàn và nghĩa vụ vận hành. Vì thế, **DATA_QUALITY** cần một **danh mục dữ liệu trọng yếu** được quản trị có chủ sở hữu, hợp đồng sử dụng, quy tắc chất lượng, bằng chứng đo lường và vòng đời thay đổi.

Bài thuộc chương **Quản trị chất lượng**, chủ đề **“Quản lý danh mục dữ liệu trọng yếu và quy tắc liên quan”**. Mục tiêu không phải lập một bảng tên cột rồi gắn nhãn “critical”, mà là biến danh mục thành **cơ chế ra quyết định có kiểm chứng**: phần tử nào quan trọng, vì sao, ai chịu trách nhiệm, quy tắc nào áp dụng, mẫu số nào đúng, khi nào phải chặn, khi nào được sửa, và làm thế nào biết một thay đổi không làm hỏng consumer.

Nội dung bám sát phạm vi module **DATA_QUALITY**: đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; thực hành data profiling, thiết lập quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline, quality gate với **PostgreSQL và Java 17**.

Sau bài học, người học có thể:

1. Định nghĩa **Critical Data Element (CDE)** như một **khái niệm dữ liệu nghiệp vụ có hợp đồng**, không chỉ một cột vật lý.
2. Thiết lập tiêu chí **đưa vào danh mục**, phân tầng trọng yếu `P0/P1/P2`, phê duyệt và loại khỏi danh mục.
3. Lưu **owner, steward, nguồn thẩm quyền, grain, đối tượng sử dụng, phân loại bảo mật, SLA, hiệu lực và lineage**.
4. Liên kết một CDE với nhiều **quy tắc theo chiều chất lượng** có ID/version, phạm vi áp dụng, điều kiện kiểm tra, mẫu số, mức nghiêm trọng và hành động.
5. Phân biệt **phần tử trọng yếu**, **phát hiện lỗi**, **cảnh báo**, **ngoại lệ được phê duyệt** và **quyền công bố dữ liệu**.
6. Kiểm soát quy trình **đề xuất → review → phê duyệt → triển khai → giám sát → thay đổi → nghỉ dùng**.
7. Tái lập ví dụ **4 CDE, 6 quy tắc, 2 kỳ, 12 phép đo** trong PostgreSQL với kiểm tra scope, denominator, policy và hard gate.
8. Viết Java 17 áp dụng cùng quy tắc và đối chiếu quyết định với kết quả SQL.
9. Thiết kế kiểm thử, giám sát, runbook, audit trail, quyền phê duyệt và xử lý lỗi không làm mất lịch sử.
10. Thực hành các tình huống tranh chấp ownership, thiếu ground truth, thay ngưỡng, ảnh hưởng downstream, exception, waiver và lifecycle.

**Lưu ý:** Tên bảng, phiên bản, đơn vị, số lượng, thời gian và ngưỡng trong bài là **dữ liệu giả định để học**. “P0/P1/P2” là hệ phân tầng minh họa, không phải quy định chung. Mọi quy tắc dùng trong production cần được owner và bên sử dụng dữ liệu chấp thuận theo hợp đồng thực tế.

---

## 1. CDE là gì và vì sao cần một danh mục được quản trị?

**Critical Data Element (CDE)** là một phần tử dữ liệu có **vai trò quan trọng đối với một quyết định, quy trình nghiệp vụ, kiểm soát rủi ro hoặc nghĩa vụ báo cáo**; sai sót của nó có thể gây hậu quả lớn hoặc cần kiểm soát có chứng cứ. Khái niệm “critical” do nghiệp vụ và các consumer xác định, **không thể suy chỉ từ tên cột** hoặc tỷ lệ NULL.

Ví dụ:

- **`payment.amount`**: số tiền thanh toán; cần đúng miền, đơn vị tiền và đối soát với nguồn authoritative.
- **`customer.customer_id`**: khóa định danh dùng cho liên kết; cần đầy đủ, duy nhất và tham chiếu nhất quán.
- **`order.currency`**: đơn vị tiền của đơn hàng; phải thuộc mã hợp lệ, đúng ngữ cảnh giao dịch.
- **`catalog.sku`**: mã hàng dùng cho định danh sản phẩm; cần kiểm soát trùng theo đúng namespace.

Một khái niệm nghiệp vụ như **“mã khách hàng dùng để đối soát”** có thể được biểu diễn ở nhiều nơi:

| Hệ thống | Tên trường vật lý | Ý nghĩa |
| --- | --- | --- |
| API nhận đơn | `customerId` | Định danh của customer trong request. |
| Stream event | `buyer_id` | Alias đã được chuẩn hóa theo producer contract. |
| Data warehouse | `dim_customer.customer_key` | Khóa liên kết analytics, có thể là surrogate key. |
| Bảng đối soát | `customer_external_ref` | Mã có thẩm quyền từ nguồn đối tác. |

**Không nên mặc định** bốn trường này là cùng một CDE hoặc cho phép thay thế nhau. Cần **mapping có version, namespace, effective time, cardinality và source-of-truth**. Một data owner có thể công nhận chúng biểu diễn cùng khái niệm, hoặc tách thành CDE khác nhau nếu yêu cầu nghiệp vụ khác.

### 1.1. Danh mục CDE không phải data dictionary thu nhỏ

| Data dictionary/schema registry | Danh mục CDE và kiểm soát |
| --- | --- |
| Biết các fields/tables/types tồn tại. | Biết **vì sao một khái niệm quan trọng**, phạm vi và consumer nào phụ thuộc. |
| Liệt kê nullable, type, enum. | Có **impact tier, owner, steward, SLA, business meaning, authoritative source**. |
| Mô tả producer schema version. | Liên kết **các physical mappings và lineage across systems**. |
| Có thể tự sinh từ metadata. | Phải có **nghiệp vụ duyệt**, evidence và change governance. |
| Phát hiện sai định dạng. | Giám sát **sáu chiều chất lượng**, unknown/evidence và quality gates. |
| Thay schema tạo version kỹ thuật. | Thay ngữ nghĩa CDE hoặc rule cần **phê duyệt ảnh hưởng downstream**. |

CDE registry và data catalog nên **liên kết** nhau bằng IDs/version; không tạo hai nguồn sự thật đối nghịch. Danh mục CDE là **lớp trách nhiệm và kiểm soát**, còn data dictionary cung cấp thông tin kỹ thuật.

### 1.2. Đâu là đơn vị đúng để quản trị?

Một CDE nên có:

- **Stable CDE ID**: không đổi vì rename một cột.
- **Tên nghiệp vụ và định nghĩa ngữ nghĩa**.
- **Business scope**: tenant, vùng, sản phẩm, source, loại giao dịch.
- **Business grain**: một lần thanh toán, một customer master row, một order item hay một SKU trong namespace.
- **Authoritative source** và **physical mappings** có version.
- **Data owner** quyết định hợp đồng, ưu tiên và risk acceptance.
- **Data steward** duy trì định nghĩa, issue workflow và evidence.
- **Consumer contracts**: ai dùng, làm gì, deadline và hậu quả nếu sai.
- **DQ dimensions và rule IDs** phù hợp.
- **Quality gate/alert ownership**, exception policy, correction path.
- **Security classification, retention, access control** và audit.
- **Lifecycle/effective dates**: candidate, approved, change-controlled, retired.
- **Evidence references**: decision record, policy version, steward approval.

**Một phần tử có thể có nhiều physical mappings.** Đừng chốt CDE theo tên field duy nhất mà không kiểm tra grain và ngữ nghĩa: cùng tên `amount` có thể là gross amount, net amount, minor units hay giá trị đã chuyển đổi tiền tệ.

## 2. Quy trình chọn dữ liệu trọng yếu có cơ sở

### 2.1. Năm câu hỏi ưu tiên

Một ứng viên CDE cần được đánh giá theo năm hướng:

1. **Hậu quả khi sai:** tiền, quyền truy cập, báo cáo bắt buộc, an toàn, gian lận, ảnh hưởng khách hàng.
2. **Phạm vi lan truyền:** bao nhiêu dataset, consumer, quyết định, sản phẩm phụ thuộc.
3. **Độ khó phát hiện/sửa:** có nguồn kiểm chứng độc lập không; backfill có an toàn/idempotent không.
4. **Thời hạn sử dụng:** có SLA hoặc quyết định không thể trì hoãn không.
5. **Dư địa kiểm soát:** hiện có profiling/rule/manifest/ownership gì, khoảng trống là gì.

Có thể dùng ma trận chấm điểm nội bộ để **ưu tiên điều tra**, nhưng không nên biến nó thành sự thật khách quan nếu weights chưa được duyệt. Một điều kiện cứng — ví dụ mã truy cập dùng trong phân quyền — có thể cần **P0** dù tổng weighted score chưa cao.

### 2.2. Minh họa phân tầng P0/P1/P2

| Tier | Ý nghĩa minh họa | Hệ quả quản trị |
| --- | --- | --- |
| **P0 – Critical** | Sai có thể gây mất tiền, sai quyền, tổn thất trọng yếu hoặc vi phạm kiểm soát quan trọng. | Bắt buộc owner, steward, evidence mạnh, hard quality gate, on-call/correction quy định rõ. |
| **P1 – High** | Ảnh hưởng đáng kể tới quy trình hoặc consumer nhưng có đường xử lý có kiểm soát. | Rule có numerator/denominator rõ, ngưỡng review, ticket/SLA, contract cho quarantine/partial publish. |
| **P2 – Standard controlled** | Quan trọng với một consumer/use case nhưng hậu quả thường thấp hơn P0/P1. | Theo dõi, owner và giới hạn lỗi được duyệt; không bỏ mặc dữ liệu dưới ngưỡng paging. |

**Tier thuộc nghiệp vụ và use case, không thuộc datatype.** Một `boolean` “có quyền rút tiền” có thể P0; một `decimal` trang trí hình ảnh có thể P2. Nếu cùng field phục vụ hai consumer có nghĩa khác nhau, có thể có **criticality theo contract** hoặc phân tách registry theo semantic scope.

### 2.3. Khi nào nên từ chối hoặc trì hoãn đề xuất CDE?

Ví dụ:

- Chưa biết **ngữ nghĩa chính xác**, hai teams dùng từ “khách hàng” khác nhau.
- Chưa có **business owner** chấp nhận trách nhiệm.
- Không xác định **authoritative source** và cách xác minh đúng/sai.
- Không xác định được **grain**, population hoặc denominator.
- Danh mục đã có CDE tương đương nhưng thiếu mapping, dễ tạo duplicate registry.
- Chưa có lý do rõ vì sao trường là trọng yếu theo một quy trình hoặc consumer.
- Candidate chứa thông tin nhạy cảm nhưng chưa có classification/access policy.

Không nhất thiết bỏ đề xuất; có thể để **CANDIDATE / NEEDS_EVIDENCE**, giao owner xử lý và **không giả mạo trạng thái APPROVED**.

## 3. Metadata bắt buộc của một CDE

### 3.1. Một bản ghi registry có thể kiểm toán

| Nhóm | Thuộc tính | Câu hỏi kiểm soát |
| --- | --- | --- |
| Nhận diện | `cde_id`, display name, business definition, taxonomy | Đây là khái niệm nào và khác CDE khác ở đâu? |
| Phạm vi | Domain, tenant/source/region, physical mappings, grain | Rule chạy trên tập bản ghi nào? |
| Quan trọng | `criticality` và justification | Sai gây tác động gì, ai quyết định tier? |
| Trách nhiệm | owner, steward, producer, consumer, on-call | Ai phê duyệt, xử lý và nhận sửa? |
| Thẩm quyền | authoritative source, approved reference, evidence quality | Truth được xác định ra sao? |
| Chất lượng | Rule IDs, dimensions, thresholds, numerator/denominator | Kiểm tra gì, điều kiện đủ bằng chứng là gì? |
| Vận hành | SLA, lineage, gate, quarantine, reprocessing | Ai bị chặn và được sửa thế nào? |
| Bảo mật | privacy class, access roles, retention | Có PII/secret không, ai xem được evidence? |
| Version | CDE version, policy effective interval, change ticket | Nghĩa/kiểm soát nào có hiệu lực lúc xử lý? |
| Governance | status, approval, exception, review cadence | Bản ghi được duyệt chưa và có cần review lại không? |

**Định nghĩa CDE** và **định nghĩa rule** là hai version streams khác nhau. Ví dụ ý nghĩa nghiệp vụ của `ORDER_CURRENCY` có thể giữ nguyên, nhưng rule whitelist mở rộng từ VND/USD sang thêm EUR. Đổi rule không nên ghi đè lịch sử đo của whitelist cũ.

### 3.2. RACI: tách quyền quyết định và quyền thực thi

| Hoạt động | Data owner | Data steward | Producer/engineer | Consumer/QA |
| --- | --- | --- | --- | --- |
| Chấp thuận semantic definition, tier | **Accountable** | Tham vấn, chuẩn bị hồ sơ | Tham vấn | Xác nhận tác động |
| Khởi tạo/quản lý registry | Phê duyệt | **Responsible** | Cung cấp mappings | Review |
| Thiết kế rule và mẫu số | Chấp thuận business policy | **Responsible về nghiệp vụ** | **Responsible về triển khai** | Xác minh acceptance |
| Kiểm thử và source profiling | Nhận kết quả | Xác minh evidence | Cài/kiểm tra pipeline | QA, review samples |
| Incident/remediation | Ưu tiên và quyết định risk | Điều phối/kiểm chứng | Sửa nguồn/pipeline | Xác nhận corrected data |
| Thay ngưỡng/waiver | **Approve với căn cứ** | Đánh giá/ghi nhận | Triển khai có version | Đồng ý nếu hợp đồng bị ảnh hưởng |
| Retire/merge CDE | **Approve** | Đánh giá lineage | Migration/backfill | Xác minh không còn consumer |

**Một người có thể kiêm nhiều vai** ở tổ chức nhỏ, nhưng trách nhiệm vẫn phải được ghi riêng. Trong các trường hợp rủi ro cao, có thể yêu cầu **separation of duties**: người viết rule không phải người duy nhất duyệt nới threshold hoặc chấp nhận critical exception.

### 3.3. Rule ownership ≠ pipeline ownership

Giả sử `R_CUST_FK` phát hiện customer_id không nối được tới customer master:

- **Data steward** chịu trách nhiệm định nghĩa “tham chiếu hợp lệ” và exception policy.
- **Master-data owner** chịu trách nhiệm bản tham chiếu có thẩm quyền và hiệu lực.
- **Producer engineer** chịu trách nhiệm gửi khóa theo contract.
- **Platform engineer** chịu trách nhiệm phép join, watermark, rule execution và quarantine.
- **Consumer** chịu trách nhiệm xác nhận bản sửa đủ dùng.

Nếu một rule ra FAIL, không kết luận owner của CDE đồng thời là người gây ra lỗi. **Ownership để phối hợp khắc phục, không phải kết luận trách nhiệm nhân quả.**

## 4. Liên kết CDE với các chiều chất lượng và quy tắc

### 4.1. Sáu chiều chất lượng trên danh mục

| Dimension | Ví dụ liên quan CDE | Bằng chứng đúng | Cạm bẫy |
| --- | --- | --- | --- |
| **Completeness** | customer_id bắt buộc, manifest expected/source. | Eligible records, required fields và expected IDs từ authority. | Dùng received làm expected, bỏ qua bản ghi không đến. |
| **Validity** | amount > 0 theo transaction type; currency in allowlist. | Domain policy có version, amount units và source type. | Chỉ regex mà bỏ ngữ nghĩa. |
| **Accuracy** | payment amount khớp settlement authority. | Chứng từ/ledger có thẩm quyền, reconciliation as-of. | Coi score/model prediction là ground truth. |
| **Consistency** | customer_id tham chiếu đúng namespace, có hiệu lực. | Reference snapshot, tenant scope, effective time. | Dùng current reference cho historical events. |
| **Uniqueness** | SKU không trùng theo catalog namespace, product grain. | Business keys, revision/tombstone, duplicate groups. | Coi mọi retry là duplicate business. |
| **Timeliness** | CDE sẵn sàng trước deadline của consumer. | Event/ingest/publish time, final watermark, SLA. | Sửa muộn rồi xóa lịch sử breach. |

Không phải mọi CDE cần **cùng một bộ sáu rule**. Danh mục cần **coverage matrix có lý do**: dimension nào bắt buộc, không áp dụng, chưa kiểm chứng hoặc cần kiểm soát ở dataset level. **Thiếu rule** trên một dimension không tự động nghĩa quality PASS.

### 4.2. Một CDE có thể có nhiều rule ở các grain khác nhau

Ví dụ `CUSTOMER_ID`:

- `R_CUST_REQ`: record-level, fail khi thiếu ID ở dòng cần có ID.
- `R_CUST_FK`: relationship-level, chỉ **eligible** khi ID đã có/đã chuẩn hóa; fail khi key không tồn tại trong master đúng scope/as-of.
- `R_CUST_UNQ`: dataset-level, kiểm uniqueness trên namespace đã định nghĩa.
- `R_CUST_SLA`: pipeline/window-level, kiểm thời hạn sẵn sàng.
- `R_CUST_CORRECTION`: workflow-level, xác nhận tất cả quarantine critical được resolve trước publish.

Các rule này có **mẫu số khác nhau**. Nếu W2 có **500 records**, trong đó 3 thiếu customer_id, thì:

- Required rule đánh giá **500 eligible**, **3 fail**.
- FK rule có **497 eligible**, **2 fail** trong các ID có thể tra cứu và **3 NOT_APPLICABLE** do không có khóa.
- Không được gán ba record thiếu khóa thành **FK PASS**, cũng không nhân ba record đó thành **ba lỗi orphan độc lập**.
- Không được cộng `3 required fail + 2 FK fail` để suy unique affected nếu chưa có record-level evidence xác minh tập hai nhóm không chồng.

### 4.3. Định nghĩa rule contract trước khi triển khai

Mỗi rule nên ghi:

1. `rule_id` ổn định, `rule_version` và `cde_id`.
2. `dimension`, `severity/criticality`, type of control.
3. `applicability`: source, tenant, transaction type, eligible grain.
4. `predicate` và chuẩn hóa: ví dụ amount > 0 cho settled payment.
5. `reference/as-of` và source authority, nếu rule dùng lookup.
6. `denominator`: total population, eligible, expected source, delivered…
7. `numerator`: số distinct failed logical units, không raw retries.
8. `UNKNOWN` / `NOT_APPLICABLE` semantics, không gộp vào PASS.
9. `threshold_pct`, `min_fail_count`, hard veto và hành động.
10. `owner/steward`, SLA, notification, quarantine/retry/correction.
11. `effective_from/to`, approval, reference và config versions.
12. `golden tests`, negative cases, mutation tests và monitoring metrics.

**Quy tắc nghiêm trọng (hard gate)** có thể chặn ngay khi có **một lỗi đã xác minh**; một **soft alert rule** có thể yêu cầu **cả số lượng tuyệt đối và tỷ lệ** để giảm noise. **Không dùng ngưỡng soft alert để mặc định cho phép publish các record sai.**

## 5. Vòng đời quản trị danh mục và quy tắc

### 5.1. Từ đề xuất đến phê duyệt

*Sơ đồ sau mô tả luồng quyền quyết định; trạng thái dữ liệu và trạng thái rule cần được version hóa riêng.*

~~~mermaid
flowchart TD
    A["CDE candidate proposed"] --> B["Confirm semantic definition, scope and grain"]
    B --> C{"Owner, authority and consumers known?"}
    C -->|No| D["NEEDS_EVIDENCE: assign steward and follow-up"]
    D --> B
    C -->|Yes| E["Assess criticality, lineage, sensitivity and impact"]
    E --> F["Draft rule catalog, metric denominators and gates"]
    F --> G["Golden tests, data profiling and consumer review"]
    G --> H{"Business owner approves?"}
    H -->|No| I["REJECT / REVISE with rationale"]
    I --> B
    H -->|Yes| J["APPROVED with effective version and controls"]
    J --> K["Deploy with shadow/canary and monitored evidence"]
    K --> L{"Change or retirement requested?"}
    L -->|Change| M["Impact analysis and new version approval"]
    M --> F
    L -->|Retire| N["Verify no active critical consumer or migrate mappings"]
    N --> O["RETIRED with historical audit retained"]
~~~

**Không** đổi trạng thái candidate thành approved chỉ vì đã có SQL rule hoạt động. Phê duyệt phải bao gồm **business meaning**, scope, impact, owner và mức kiểm soát. Tương tự, một rule có test pass không tự chứng minh nó phù hợp nghiệp vụ.

### 5.2. Các trạng thái tối thiểu

**CDE lifecycle**:

- `CANDIDATE`: đề xuất, chưa được phép coi là hợp đồng chính thức.
- `NEEDS_EVIDENCE`: thiếu owner/source/grain/consumer details.
- `APPROVED`: nghĩa nghiệp vụ và ownership được duyệt.
- `UNDER_REVIEW`: có change request hoặc risk finding.
- `DEPRECATED`: chuẩn bị migration khỏi CDE/mapping, vẫn theo dõi consumer.
- `RETIRED`: không áp dụng cho hoạt động mới, giữ audit.

**Rule lifecycle**:

- `DRAFT`: logic chưa có approval.
- `TESTED`: qua kỹ thuật/golden tests, chưa được duyệt production.
- `APPROVED`: version có hiệu lực với scope.
- `SHADOW`: đánh giá không điều khiển publication/alert chính thức.
- `SUSPENDED`: rule có vấn đề; cần replacement control/waiver có hạn.
- `RETIRED`: không áp dụng về sau, giữ lịch sử.

Một rule `SUSPENDED` không có nghĩa các CDE liên quan tự PASS; cần chỉ rõ control bù trừ và thời điểm kết thúc suspension.

### 5.3. Thay đổi có version và effective time

Tình huống: `R_ORDER_CCY:v1` báo REVIEW nếu **≥10 bản ghi sai** và **≥2% eligible**, nhưng muốn đổi thành **≥10 và ≥4%**.

Phải làm:

1. Xác định mục đích: giảm noise, thay phân bố nguồn hay hợp đồng thay đổi?
2. Giữ **cùng input snapshot** và rule logic để so kết quả v1/v2.
3. Xem các **bản ghi thực sự sai** có còn bị cách ly không.
4. Đánh giá impact tới tất cả consumer, không chỉ dashboard tổng.
5. Lấy phê duyệt owner, steward, consumer và rủi ro liên quan.
6. Tạo `rule_version=v2`, `effective_from`, change ticket; **không sửa v1 lịch sử**.
7. Chạy shadow/canary, kiểm tra FP/FN và điều kiện publish.
8. Rollback nếu kết quả v2 vượt risk tolerance.
9. Theo dõi số rule violations đã xác minh **tách khỏi alert volume**.
10. Cập nhật data catalog và hướng dẫn runbook.

Ở W2, `12/400 = 3%`. Theo v1 (ngưỡng 2%) trả **REVIEW**; nếu v2 có ngưỡng 4% thì có thể chuyển **WATCH**, **nhưng 12 bản ghi sai không biến thành đúng**, strict publication gate vẫn cần xử lý.

### 5.4. Waiver/exception là đối tượng được quản trị

Một **waiver có hạn** khác với xóa rule. Hồ sơ tối thiểu:

- CDE, rule, version và affected keys/partitions.
- Business justification và lý do vì sao không thể sửa ngay.
- Risk acceptance: người/nhóm có thẩm quyền, phạm vi và hậu quả.
- Evidence về tác động tới consumer, source authority và criticality.
- Start/end effective dates, expiration và review trigger.
- **Compensating control**: đối soát thủ công, quarantine, partial publish.
- Audit ID, approval signature và trạng thái.
- Correction owner và deadline.
- Theo dõi khi waiver hết hạn để trả hard gate về mặc định.

**Không** chấp nhận waiver vĩnh viễn, wildcard trên toàn bộ P0 hoặc approval của chính rule author nếu tổ chức yêu cầu tách trách nhiệm. **Không** xóa failed records khỏi metrics gốc: báo rõ gross violations, waived subset và unwaived violations, không đổi nghĩa chất lượng lịch sử.

---

## 6. Case study xuyên suốt: bốn CDE, sáu rule, hai kỳ

### 6.1. Danh mục đã phê duyệt của hệ thống giả định

| CDE ID | Khái niệm | Tier | Data owner | Steward | Consumers |
| --- | --- | --- | --- | --- | ---: |
| `PAYMENT_AMOUNT` | Số tiền giao dịch đã chốt | **P0** | finance | payment-steward | 4 |
| `CUSTOMER_ID` | ID khách hàng dùng cho liên kết | **P0** | customer-platform | identity-steward | 3 |
| `ORDER_CURRENCY` | Mã tiền tệ trong đơn hàng | **P1** | commerce | order-steward | 2 |
| `CATALOG_SKU` | Mã SKU sản phẩm theo namespace | **P2** | catalog | catalog-steward | 1 |

Consumer counts là **catalog dependency counts giả định**, **không** chứng minh từng consumer đã thật sự sử dụng dữ liệu sai. Để tính realized impact, cần delivery/sink logs và xác nhận của consumer.

### 6.2. Bảng rule đã được duyệt

| Rule | CDE | Dimension | Loại | Ngưỡng / cách xử lý |
| --- | --- | --- | --- | --- |
| `R_AMT_POS` | PAYMENT_AMOUNT | Validity | **P0 hard** | Amount không hợp miền: **1 FAIL đã xác minh ⇒ BLOCK**. |
| `R_AMT_RECON` | PAYMENT_AMOUNT | Accuracy | **P0 hard** | Ledger reconciliation mismatch đã xác minh: **1 FAIL ⇒ BLOCK**. |
| `R_CUST_REQ` | CUSTOMER_ID | Completeness | **P0 hard** | ID required bị thiếu: **1 FAIL ⇒ BLOCK**. |
| `R_CUST_FK` | CUSTOMER_ID | Consistency | **P0 hard** | FK không tồn tại/hiệu lực ở authority: **1 FAIL ⇒ BLOCK**. |
| `R_ORDER_CCY` | ORDER_CURRENCY | Validity | **P1 soft** | **≥10 FAIL và ≥2% eligible ⇒ REVIEW**; dưới ngưỡng vẫn WATCH. |
| `R_SKU_UNQ` | CATALOG_SKU | Uniqueness | **P2 soft** | **≥3 FAIL và ≥1% eligible ⇒ REVIEW**; dưới ngưỡng vẫn WATCH. |

**Timeliness** được theo dõi qua source manifests, pipeline windows, publish SLA và một rule khác ở cấp luồng (ví dụ `R_PAYMENT_PUBLISH_SLA`); bài tập có yêu cầu mở rộng catalog. Không tự khẳng định sáu rule đã kiểm soát đủ toàn bộ sáu dimension của mọi CDE.

**Quy ước SKU uniqueness:** `fail_count` ở `R_SKU_UNQ` là **số logical records thuộc duplicate groups**, không phải số duplicate key groups hoặc extra copies. Ví dụ bốn records trong hai duplicate groups vẫn là **4 violated records**; rule cần giữ namespace và record IDs để tái hiện.

### 6.3. Hai kỳ số liệu

Kỳ W1 = **09/12/2026**, W2 = **10/12/2026**; cùng logical grain, cùng rule versions và mỗi window có source manifest đã finalized.

| Window | Rule | Population | Eligible | FAIL | UNKNOWN | N/A | FAIL / Eligible |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | R_AMT_POS | 1.000 | 1.000 | 0 | 0 | 0 | 0,00% |
| W1 | R_AMT_RECON | 1.000 | 1.000 | 0 | 0 | 0 | 0,00% |
| W1 | R_CUST_REQ | 500 | 500 | 0 | 0 | 0 | 0,00% |
| W1 | R_CUST_FK | 500 | 500 | 0 | 0 | 0 | 0,00% |
| W1 | R_ORDER_CCY | 400 | 400 | 2 | 0 | 0 | **0,50%** |
| W1 | R_SKU_UNQ | 200 | 200 | 4 | 0 | 0 | **2,00%** |
| W2 | R_AMT_POS | 1.000 | 1.000 | **1** | 0 | 0 | **0,10%** |
| W2 | R_AMT_RECON | 1.000 | 1.000 | **2** | 0 | 0 | **0,20%** |
| W2 | R_CUST_REQ | 500 | 500 | **3** | 0 | 0 | **0,60%** |
| W2 | R_CUST_FK | 500 | **497** | **2** | 0 | **3** | **0,40%** |
| W2 | R_ORDER_CCY | 400 | 400 | **12** | 0 | 0 | **3,00%** |
| W2 | R_SKU_UNQ | 200 | 200 | **1** | 0 | 0 | **0,50%** |

**Quy tắc mẫu số:** `population = eligible + unknown + not_applicable` ở **cùng rule/window**. `fail_count ≤ eligible`. Với `R_CUST_FK/W2`, ba records thiếu customer_id từ required rule được **N/A đối với FK** (không có khóa để tra), nên **2/497** mới là tỷ lệ lỗi FK trên những records có thể đánh giá. **UNKNOWN** dành cho records thiếu evidence dù có thể thuộc scope (reference chưa finalized…), phải được báo và xử lý riêng, không gộp thành PASS.

### 6.4. Kết quả cần tái hiện

Quy ước outcome cấp rule:

- **BLOCK:** rule hard của P0 có ít nhất một FAIL đã xác minh.
- **REVIEW:** rule soft vượt **cả min_count và trigger_pct**.
- **WATCH:** có FAIL đã xác minh nhưng chưa vượt ngưỡng alert; record vẫn cần xử lý.
- **PASS:** không có FAIL, evidence đủ và rule áp dụng.
- **HOLD_EVIDENCE:** thiếu manifest/phiên bản, invariant sai hoặc có UNKNOWN cần xác minh.
- **NO_ELIGIBLE:** không có record đủ điều kiện, không phải PASS 100%.

| Window | PAYMENT_AMOUNT (2 rules) | CUSTOMER_ID (2 rules) | ORDER_CURRENCY | CATALOG_SKU |
| --- | --- | --- | --- | --- |
| **W1** | PASS, PASS | PASS, PASS | **WATCH** | **REVIEW** |
| **W2** | BLOCK, BLOCK | BLOCK, BLOCK | **REVIEW** | **WATCH** |

Tổng 12 rule evaluations: **4 PASS, 4 BLOCK, 2 REVIEW, 2 WATCH**.

**Strict gate theo CDE/window** (một policy minh họa cần owner duyệt):

| Window | PAYMENT_AMOUNT | CUSTOMER_ID | ORDER_CURRENCY | CATALOG_SKU |
| --- | --- | --- | --- | --- |
| **W1** | PASS_FULL | PASS_FULL | HOLD_RECORD_QUARANTINE | HOLD_RECORD_QUARANTINE |
| **W2** | BLOCK_PUBLISH | BLOCK_PUBLISH | HOLD_RECORD_QUARANTINE | HOLD_RECORD_QUARANTINE |

**Alert threshold khác quyền publish:** W1 currency có 2 fail/400 = 0,5%, không đủ REVIEW theo soft rule; nhưng 2 records **vẫn sai mã tiền tệ** và không được auto-pass vào output “full quality” theo strict gate. W2 currency 12/400=3% vượt ngưỡng REVIEW. Với P0, một lỗi đã xác minh có thể BLOCK dù chỉ **1/1.000 = 0,1%**.

---

## 7. PostgreSQL: dựng registry CDE có kiểm tra metadata

Ví dụ dùng **PostgreSQL 14+**; các bảng và view đều là **TEMP**, chạy tuần tự trong **cùng một session**. Dữ liệu chỉ để minh họa cách liên kết danh mục/quy tắc/evidence.

### 7.1. Bảng CDE registry

~~~sql
CREATE TEMP TABLE gov_cde (
    cde_id text PRIMARY KEY,
    display_name text NOT NULL,
    business_domain text NOT NULL,
    criticality text NOT NULL
        CHECK (criticality IN ('P0','P1','P2')),
    data_owner text NOT NULL CHECK (BTRIM(data_owner)<>''),
    data_steward text NOT NULL CHECK (BTRIM(data_steward)<>''),
    producer_dataset text NOT NULL,
    business_grain text NOT NULL,
    privacy_class text NOT NULL
        CHECK (privacy_class IN ('INTERNAL','CONFIDENTIAL')),
    lifecycle text NOT NULL CHECK (
        lifecycle IN (
            'CANDIDATE','NEEDS_EVIDENCE','APPROVED',
            'UNDER_REVIEW','DEPRECATED','RETIRED'
        )
    ),
    consumer_count integer NOT NULL CHECK (consumer_count >= 0),
    cde_version text NOT NULL,
    effective_from timestamptz NOT NULL
);

INSERT INTO gov_cde VALUES
    ('PAYMENT_AMOUNT','Số tiền thanh toán','finance',
     'P0','finance','payment-steward','payment_events',
     'one settled payment','CONFIDENTIAL',
     'APPROVED',4,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CUSTOMER_ID','Mã định danh khách hàng','identity',
     'P0','customer-platform','identity-steward','customer_events',
     'one customer-bearing event','CONFIDENTIAL',
     'APPROVED',3,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('ORDER_CURRENCY','Mã tiền tệ đơn hàng','commerce',
     'P1','commerce','order-steward','order_events',
     'one order','INTERNAL',
     'APPROVED',2,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CATALOG_SKU','Mã SKU sản phẩm','catalog',
     'P2','catalog','catalog-steward','catalog_items',
     'one SKU record in catalog namespace','INTERNAL',
     'APPROVED',1,'cde-v1',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

Trong production:

- ID phải **không phụ thuộc tên vật lý**; rename field qua migration không tạo CDE business mới nếu nghĩa không đổi.
- `display_name` là mô tả UI, **không** là khóa join.
- Phân loại dữ liệu cần áp theo **hợp đồng pháp lý và quyền truy cập thực tế**.
- Owner/steward được map vào directory/identity có hiệu lực; tránh tên nhóm đã ngừng hoạt động.
- Một mapping vật lý có thể là quan hệ **many-to-many**, có schema version và valid time.
- Consumer counts là thống kê phụ; nên lưu **quan hệ consumer lineage riêng** thay vì chỉ một con số không xác minh được.

### 7.2. Chất lượng của chính registry cũng cần được đo

~~~sql
SELECT
    cde_id,
    criticality,
    data_owner,
    data_steward,
    privacy_class,
    lifecycle,
    consumer_count,
    effective_from
FROM gov_cde
ORDER BY cde_id;

-- Registry test: P0 đã duyệt nhưng thiếu owner/steward
-- hoặc không có consumer dependency được công nhận.
SELECT cde_id
FROM gov_cde
WHERE criticality='P0'
  AND lifecycle='APPROVED'
  AND (
      data_owner IS NULL
      OR BTRIM(data_owner)=''
      OR data_steward IS NULL
      OR BTRIM(data_steward)=''
      OR consumer_count=0
  );
~~~

Truy vấn kiểm tra cuối trả **0 dòng** với fixture. **Không** có nghĩa “mọi CDE P0 phải có ít nhất một consumer count” trong mọi kiến trúc; ở đây đó là **quy tắc registry phụ trợ giả định** và cần được doanh nghiệp thống nhất. Bản CDE mới chưa có consumer vẫn có thể ở `CANDIDATE`.

## 8. PostgreSQL: rule catalog có owner, dimension và hiệu lực

### 8.1. Tạo bảng rule có FK tới CDE

~~~sql
CREATE TEMP TABLE gov_rules (
    rule_id text PRIMARY KEY,
    cde_id text NOT NULL REFERENCES gov_cde(cde_id),
    quality_dimension text NOT NULL CHECK (
        quality_dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    rule_version text NOT NULL,
    hard_block boolean NOT NULL,
    min_fail_count integer NOT NULL CHECK (min_fail_count >= 1),
    trigger_pct numeric(7,4) NOT NULL
        CHECK (trigger_pct BETWEEN 0 AND 100),
    eligibility_definition text NOT NULL,
    rule_owner text NOT NULL CHECK (BTRIM(rule_owner)<>''),
    rule_state text NOT NULL CHECK (
        rule_state IN (
            'DRAFT','TESTED','APPROVED',
            'SHADOW','SUSPENDED','RETIRED'
        )
    ),
    effective_from timestamptz NOT NULL
);

INSERT INTO gov_rules VALUES
    ('R_AMT_POS','PAYMENT_AMOUNT','VALIDITY',
     'rule-v1',TRUE,1,0,
     'settled payments; verified amount domain',
     'finance','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_AMT_RECON','PAYMENT_AMOUNT','ACCURACY',
     'rule-v1',TRUE,1,0,
     'settled payments with authoritative ledger evidence',
     'finance','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CUST_REQ','CUSTOMER_ID','COMPLETENESS',
     'rule-v1',TRUE,1,0,
     'customer-bearing events requiring ID',
     'customer-platform','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_CUST_FK','CUSTOMER_ID','CONSISTENCY',
     'rule-v1',TRUE,1,0,
     'events with nonblank ID and finalized master reference',
     'customer-platform','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_ORDER_CCY','ORDER_CURRENCY','VALIDITY',
     'rule-v1',FALSE,10,2,
     'orders requiring ISO-like approved business currency code',
     'commerce','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('R_SKU_UNQ','CATALOG_SKU','UNIQUENESS',
     'rule-v1',FALSE,3,1,
     'distinct SKU records in effective catalog namespace',
     'catalog','APPROVED',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

Với **hard rules** ở P0, `trigger_pct=0` chỉ là giá trị placeholder trong catalog; evaluator cần ưu tiên `hard_block` khi `fail_count>=1`. Không dùng tỷ lệ 0% để quyết định review.

Mỗi `rule_id` trong fixture chỉ có **một version**. Production nên có **composite key `(rule_id,rule_version)` và non-overlapping effective intervals**, cộng bảng `rule_assignment` để xác định version nào chạy trên CDE/scope/window. Không nên UPDATE row v1 để ghi v2.

### 8.2. Coverage matrix theo CDE × dimension

~~~sql
SELECT
    c.cde_id,
    c.criticality,
    r.quality_dimension,
    STRING_AGG(
        r.rule_id||':'||r.rule_version,
        ', ' ORDER BY r.rule_id
    ) AS approved_rules
FROM gov_cde c
JOIN gov_rules r ON r.cde_id=c.cde_id
WHERE c.lifecycle='APPROVED'
  AND r.rule_state='APPROVED'
GROUP BY c.cde_id,c.criticality,r.quality_dimension
ORDER BY c.cde_id,r.quality_dimension;
~~~

CDE `PAYMENT_AMOUNT` có hai rules ở Validity/Accuracy; `CUSTOMER_ID` có hai ở Completeness/Consistency; `ORDER_CURRENCY` có Validity; `CATALOG_SKU` có Uniqueness.

**Không được diễn giải các ô trống là PASS.** Có thể dùng checklist riêng: `REQUIRED_CONTROLLED`, `NOT_APPLICABLE_APPROVED`, `PENDING_DESIGN`, `COVERED_BY_DATASET_CONTROL`; người duyệt phải lý giải dimension chưa có rule và định kỳ review lại.

## 9. PostgreSQL: window, manifest và version của bằng chứng

### 9.1. Hai cửa sổ đánh giá

Trong ví dụ, W1 và W2 là hai cửa sổ event-time 5 phút của hai ngày khác nhau:

- **W1:** `[09/12/2026 09:00, 09:05)` theo UTC+07; manifest finalized 09:12; đánh giá 09:15.
- **W2:** `[10/12/2026 09:00, 09:05)` theo UTC+07; manifest finalized 09:12; đánh giá 09:15.

~~~sql
CREATE TEMP TABLE gov_windows (
    window_id text PRIMARY KEY,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    source_finalized_at timestamptz NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    CHECK (window_start < window_end),
    CHECK (source_finalized_at >= window_end),
    CHECK (assessment_as_of >= window_end)
);

INSERT INTO gov_windows VALUES
    ('W1',
     TIMESTAMPTZ '2026-12-09 09:00:00+07',
     TIMESTAMPTZ '2026-12-09 09:05:00+07',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-09 09:15:00+07'),
    ('W2',
     TIMESTAMPTZ '2026-12-10 09:00:00+07',
     TIMESTAMPTZ '2026-12-10 09:05:00+07',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:15:00+07');
~~~

**Finalized không đồng nghĩa PASS.** Nó chỉ nói nguồn có cơ chế xác nhận phạm vi; nếu manifest final nhưng mất records, source gap phải được điều tra. Với stream watermark, cần theo dõi cả allowed lateness, partition idleness và source manifest độc lập, không tự suy rằng một window đã đóng nghĩa dữ liệu đã đầy đủ.

### 9.2. Manifest theo CDE × window

~~~sql
CREATE TEMP TABLE gov_source_manifests (
    cde_id text NOT NULL REFERENCES gov_cde(cde_id),
    window_id text NOT NULL REFERENCES gov_windows(window_id),
    expected_count bigint NOT NULL CHECK (expected_count >= 0),
    finalized_at timestamptz NOT NULL,
    source_snapshot_id text NOT NULL,
    PRIMARY KEY (cde_id,window_id)
);

INSERT INTO gov_source_manifests VALUES
    ('PAYMENT_AMOUNT','W1',1000,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','payment-W1-v1'),
    ('CUSTOMER_ID','W1',500,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','customer-W1-v1'),
    ('ORDER_CURRENCY','W1',400,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','order-W1-v1'),
    ('CATALOG_SKU','W1',200,
     TIMESTAMPTZ '2026-12-09 09:12:00+07','catalog-W1-v1'),
    ('PAYMENT_AMOUNT','W2',1000,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','payment-W2-v1'),
    ('CUSTOMER_ID','W2',500,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','customer-W2-v1'),
    ('ORDER_CURRENCY','W2',400,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','order-W2-v1'),
    ('CATALOG_SKU','W2',200,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','catalog-W2-v1');
~~~

Bảng này mô phỏng manifest **có thẩm quyền độc lập**, không lấy `expected_count` từ chính bảng kết quả DQ. **Expected count=0** không tự có nghĩa là lỗi hay PASS: cần contract giải thích empty window, source status và deadline.

Vì một CDE có thể được dùng trong nhiều datasets, production cần thêm `source_system`, `tenant_id`, `partition_key`, `semantic_mapping_version`, `manifest_checksum`, phạm vi source IDs và snapshot/payload digest. Fixture chỉ gồm một source logical scope cho mỗi CDE/window, nên không cần phức tạp hóa khóa ví dụ.

## 10. PostgreSQL: nạp phép đo của từng rule

### 10.1. Bảng rule measurement giữ đầy đủ population

~~~sql
CREATE TEMP TABLE gov_rule_measurements (
    rule_id text NOT NULL REFERENCES gov_rules(rule_id),
    window_id text NOT NULL REFERENCES gov_windows(window_id),
    population_count bigint NOT NULL CHECK (population_count >= 0),
    eligible_count bigint NOT NULL CHECK (eligible_count >= 0),
    failed_count bigint NOT NULL CHECK (failed_count >= 0),
    unknown_count bigint NOT NULL CHECK (unknown_count >= 0),
    not_applicable_count bigint NOT NULL
        CHECK (not_applicable_count >= 0),
    measured_at timestamptz NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (rule_id,window_id)
);

INSERT INTO gov_rule_measurements VALUES
    ('R_AMT_POS','W1',1000,1000,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:amtpos-W1'),
    ('R_AMT_RECON','W1',1000,1000,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:recon-W1'),
    ('R_CUST_REQ','W1',500,500,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:required-W1'),
    ('R_CUST_FK','W1',500,500,0,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:fk-W1'),
    ('R_ORDER_CCY','W1',400,400,2,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:currency-W1'),
    ('R_SKU_UNQ','W1',200,200,4,0,0,
     TIMESTAMPTZ '2026-12-09 09:15:00+07','evidence:unique-W1'),

    ('R_AMT_POS','W2',1000,1000,1,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:amtpos-W2'),
    ('R_AMT_RECON','W2',1000,1000,2,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:recon-W2'),
    ('R_CUST_REQ','W2',500,500,3,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:required-W2'),
    ('R_CUST_FK','W2',500,497,2,0,3,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:fk-W2'),
    ('R_ORDER_CCY','W2',400,400,12,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:currency-W2'),
    ('R_SKU_UNQ','W2',200,200,1,0,0,
     TIMESTAMPTZ '2026-12-10 09:15:00+07','evidence:unique-W2');
~~~

Cần hiểu rõ những gì **chưa được chứng minh chỉ bằng bảng tổng hợp**:

- `R_AMT_RECON` có 2 FAIL là số mismatch đã có nguồn authority riêng. Không suy chúng là cùng một record với 1 FAIL của `R_AMT_POS` hoặc chắc chắn khác nhau.
- `R_CUST_FK` có 3 N/A theo logic “thiếu ID thì không thể tra FK”, **không phải 3 orphan**.
- `R_SKU_UNQ` có 4 records thuộc duplicate groups W1; không suy được số duplicate groups từ aggregate này.
- `UNKNOWN` bằng 0 trên fixture; nếu reference authority trễ trong production thì phải tạo UNKNOWN/HOLD, **không** gán FALSE cho lookup thiếu evidence.
- `evidence_ref` là **tham chiếu giả định**, không phải chứng từ thực. Production phải bảo vệ record-level evidence bằng ACL, snapshot và retained hashes.

### 10.2. Kiểm tra coverage: cặp rule/window nào bị thiếu?

Nếu dùng `INNER JOIN` trực tiếp measurements, một rule không chạy có thể **biến mất khỏi dashboard**, làm quality pass rate giả. Trước tiên cần sinh **các cặp mong đợi** từ danh mục đang có hiệu lực.

~~~sql
WITH expected AS (
    SELECT
        r.rule_id,r.cde_id,w.window_id
    FROM gov_rules r
    CROSS JOIN gov_windows w
    JOIN gov_cde c ON c.cde_id=r.cde_id
    WHERE r.rule_state='APPROVED'
      AND c.lifecycle='APPROVED'
      AND r.effective_from<=w.window_start
      AND c.effective_from<=w.window_start
)
SELECT
    e.rule_id,e.cde_id,e.window_id,
    CASE WHEN m.rule_id IS NULL
         THEN 'MISSING_MEASUREMENT' END AS measurement_issue,
    CASE WHEN src.cde_id IS NULL
         THEN 'MISSING_SOURCE_MANIFEST' END AS manifest_issue
FROM expected e
LEFT JOIN gov_rule_measurements m
  ON m.rule_id=e.rule_id
 AND m.window_id=e.window_id
LEFT JOIN gov_source_manifests src
  ON src.cde_id=e.cde_id
 AND src.window_id=e.window_id
WHERE m.rule_id IS NULL OR src.cde_id IS NULL
ORDER BY e.window_id,e.rule_id;
~~~

Kết quả fixture: **0 dòng thiếu**. Mong đợi **6 rules × 2 windows = 12 assessments**, cùng **4 CDE × 2 windows = 8 manifests**. Production phải mở rộng expected pairs theo **tenant/source partition** và **version policy**; nếu chỉ tạo expected từ các records đã nhận thì sự thiếu hụt sẽ tiếp tục bị ẩn.

### 10.3. Kiểm tra invariant, thời điểm và policy

~~~sql
CREATE TEMP VIEW gov_measurement_evidence AS
SELECT
    m.rule_id,
    m.window_id,
    r.cde_id,
    r.quality_dimension,
    r.rule_version,
    r.hard_block,
    r.min_fail_count,
    r.trigger_pct,
    r.rule_owner,
    r.rule_state,
    c.criticality,
    c.data_owner,
    c.data_steward,
    c.consumer_count,
    c.lifecycle AS cde_lifecycle,
    c.cde_version,
    w.window_start,
    w.window_end,
    w.assessment_as_of,
    src.expected_count,
    src.finalized_at,
    src.source_snapshot_id,
    m.population_count,
    m.eligible_count,
    m.failed_count,
    m.unknown_count,
    m.not_applicable_count,
    m.measured_at,
    m.evidence_ref,
    CASE
        WHEN r.rule_state<>'APPROVED'
          OR c.lifecycle<>'APPROVED'
            THEN 'HOLD_REGISTRY'
        WHEN r.effective_from>w.window_start
          OR c.effective_from>w.window_start
            THEN 'HOLD_VERSION'
        WHEN src.finalized_at>m.measured_at
          OR w.source_finalized_at>m.measured_at
          OR m.measured_at<w.window_end
          OR m.measured_at>w.assessment_as_of
            THEN 'HOLD_EVIDENCE_TIME'
        WHEN m.population_count<>src.expected_count
            THEN 'BLOCK_POPULATION_MISMATCH'
        WHEN m.eligible_count+m.unknown_count
                 +m.not_applicable_count<>m.population_count
          OR m.failed_count>m.eligible_count
            THEN 'BLOCK_COUNT_INVARIANT'
        ELSE 'EVALUABLE'
    END AS evidence_state
FROM gov_rule_measurements m
JOIN gov_rules r ON r.rule_id=m.rule_id
JOIN gov_cde c ON c.cde_id=r.cde_id
JOIN gov_windows w ON w.window_id=m.window_id
JOIN gov_source_manifests src
  ON src.cde_id=r.cde_id
 AND src.window_id=m.window_id;
~~~

Ở đây:

- `population_count` từ manifest có authority và rule assessment phải **đúng grain**. Trường hợp source manifest có count nhưng missing IDs, cần reconcile set/checksum, không chỉ count.
- `eligible + unknown + not_applicable = population` là hợp đồng **của fixture này**, nơi mọi source event được gán đúng một nhóm applicability/evidence.
- `failed≤eligible` bảo vệ numerator, nhưng chưa chứng minh mọi FAIL là unique business IDs; source profiling cần evidence chi tiết.
- `EVALUABLE` chỉ nói **số đo đủ chứng cứ/đúng version/timing**, **không** có nghĩa quality PASS.
- Một trạng thái `BLOCK_*` ở cấp đo phải chặn phát hành dù chưa biết fail-rate, không được tự đổi thành 0.

~~~sql
SELECT
    window_id,rule_id,cde_id,
    expected_count,population_count,eligible_count,
    failed_count,unknown_count,not_applicable_count,
    evidence_state
FROM gov_measurement_evidence
ORDER BY window_id,rule_id;
~~~

Kỳ vọng: cả **12 dòng đều EVALUABLE**; `R_CUST_FK/W2` có `500 = 497 + 0 + 3`. Nếu không đủ manifest hoặc referenced master chưa finalized, không được tuyên bố `EVALUABLE` trong production dù SQL đã chạy.

## 11. PostgreSQL: quyết định rule, ngưỡng và publication gate

### 11.1. Tính tỷ lệ trên **eligible** và xác định outcome

~~~sql
CREATE TEMP VIEW gov_rule_decisions AS
SELECT
    e.*,
    ROUND(
        100.0*e.failed_count
            /NULLIF(e.eligible_count,0),2
    ) AS failure_pct,
    CASE
        WHEN e.evidence_state<>'EVALUABLE'
            THEN 'HOLD_EVIDENCE'
        WHEN e.unknown_count>0
            THEN 'HOLD_EVIDENCE'
        WHEN e.eligible_count=0
            THEN 'NO_ELIGIBLE'
        WHEN e.failed_count=0
            THEN 'PASS'
        WHEN e.hard_block
            THEN 'BLOCK'
        WHEN e.failed_count>=e.min_fail_count
         AND e.failed_count::numeric*100
                >= e.eligible_count::numeric*e.trigger_pct
            THEN 'REVIEW'
        ELSE 'WATCH'
    END AS rule_outcome,
    CASE
        WHEN e.evidence_state<>'EVALUABLE'
            THEN e.evidence_state
        WHEN e.unknown_count>0
            THEN 'UNKNOWN_EVIDENCE_REQUIRES_REVIEW'
        WHEN e.eligible_count=0
            THEN 'NO_ELIGIBLE_POPULATION'
        WHEN e.failed_count=0
            THEN 'NO_CONFIRMED_FAILURE'
        WHEN e.hard_block
            THEN 'P0_HARD_RULE_VIOLATION'
        WHEN e.failed_count>=e.min_fail_count
         AND e.failed_count::numeric*100
                >= e.eligible_count::numeric*e.trigger_pct
            THEN 'SOFT_THRESHOLD_EXCEEDED'
        ELSE 'CONFIRMED_FAILURE_BELOW_ALERT_THRESHOLD'
    END AS decision_reason
FROM gov_measurement_evidence e;
~~~

**Thứ tự điều kiện không được đổi tùy tiện.**

- Nếu count invariant sai hoặc source chưa finalized, trả **HOLD_EVIDENCE** trước khi kiểm fail-rate.
- Nếu UNKNOWN>0, không bỏ nó ra khỏi population rồi công bố overall PASS; có thể cần policy riêng dựa trên severity, nhưng phải khai báo rõ.
- Nếu `eligible=0`, tỷ lệ FAIL không xác định và outcome **NO_ELIGIBLE**, không phải PASS 100%.
- Nếu `failed=0` với evidence đầy đủ và eligible>0, rule **PASS**.
- Nếu **hard rule** có một FAIL ⇒ **BLOCK**, không bị làm loãng bởi tỷ lệ thấp.
- Soft rule chỉ REVIEW khi **đồng thời** đạt `min_fail_count` và `trigger_pct`, phép so **chưa làm tròn**.
- Soft rule có FAIL dưới ngưỡng ⇒ **WATCH**, chưa được xóa/tự động bỏ qua record lỗi.

### 11.2. Xem kết quả của 12 measurements

~~~sql
SELECT
    window_id,
    cde_id,
    criticality,
    rule_id,
    eligible_count,
    failed_count,
    unknown_count,
    not_applicable_count,
    failure_pct,
    rule_outcome,
    decision_reason,
    data_owner
FROM gov_rule_decisions
ORDER BY window_id,cde_id,rule_id;
~~~

Kỳ vọng:

| Rule | W1 | W2 |
| --- | --- | --- |
| R_AMT_POS | **PASS (0/1000)** | **BLOCK (1/1000)** |
| R_AMT_RECON | **PASS (0/1000)** | **BLOCK (2/1000)** |
| R_CUST_REQ | **PASS (0/500)** | **BLOCK (3/500)** |
| R_CUST_FK | **PASS (0/500)** | **BLOCK (2/497)** |
| R_ORDER_CCY | **WATCH (2/400)** | **REVIEW (12/400)** |
| R_SKU_UNQ | **REVIEW (4/200)** | **WATCH (1/200)** |

Một lỗi số tiền confirmed ở `R_AMT_RECON` có thể gây BLOCK dù CDE liên quan chỉ 2/1000=0,20%. Đó là **business criticality + verified evidence**, không phải mức độ nghiêm trọng suy từ tỷ lệ.

### 11.3. Tổng hợp về CDE/window mà không nhân đôi record

~~~sql
CREATE TEMP VIEW gov_cde_publication_gates AS
WITH per_cde AS (
    SELECT
        window_id,
        cde_id,
        criticality,
        data_owner,
        data_steward,
        consumer_count,
        COUNT(*) AS approved_rules_evaluated,
        SUM(failed_count) AS rule_failure_occurrences,
        COUNT(*) FILTER (WHERE rule_outcome='BLOCK')
            AS blocked_rules,
        COUNT(*) FILTER (WHERE rule_outcome='REVIEW')
            AS reviewed_rules,
        COUNT(*) FILTER (WHERE rule_outcome='WATCH')
            AS watched_rules,
        COUNT(*) FILTER (
            WHERE rule_outcome IN ('HOLD_EVIDENCE','NO_ELIGIBLE')
        ) AS evidence_hold_rules
    FROM gov_rule_decisions
    GROUP BY
        window_id,cde_id,criticality,data_owner,
        data_steward,consumer_count
)
SELECT
    p.*,
    CASE
        WHEN blocked_rules>0
            THEN 'BLOCK_PUBLISH'
        WHEN evidence_hold_rules>0
            THEN 'HOLD_EVIDENCE'
        WHEN reviewed_rules>0 OR watched_rules>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM per_cde p;

SELECT
    window_id,cde_id,criticality,
    approved_rules_evaluated,
    rule_failure_occurrences,
    blocked_rules,reviewed_rules,watched_rules,
    publication_gate
FROM gov_cde_publication_gates
ORDER BY window_id,cde_id;
~~~

**Không** gọi `rule_failure_occurrences` là số **unique affected records**. Hai rules trên cùng CDE có thể cùng FAIL một event. Để đếm distinct affected keys, cần record-level evidence với `(source,tenant,logical_event_id,rule_version)` và phép union/dedup phù hợp, không lấy `SUM(failed_count)`.

Kết quả strict gate:

| CDE | W1 gate | W2 gate |
| --- | --- | --- |
| PAYMENT_AMOUNT | **PASS_FULL** | **BLOCK_PUBLISH** |
| CUSTOMER_ID | **PASS_FULL** | **BLOCK_PUBLISH** |
| ORDER_CURRENCY | **HOLD_RECORD_QUARANTINE** | **HOLD_RECORD_QUARANTINE** |
| CATALOG_SKU | **HOLD_RECORD_QUARANTINE** | **HOLD_RECORD_QUARANTINE** |

**Ý nghĩa `HOLD_RECORD_QUARANTINE`:** một policy giả định **chưa cho phép full dataset publish** cho tới khi record lỗi được sửa/cách ly và consumer chấp thuận phần còn lại. Nó **không** có nghĩa tất cả 400 orders phải bị xóa hoặc giữ vô hạn. Nếu muốn `PASS_PARTIAL`, cần tiêu chuẩn rõ về excluded key set, completeness sau loại, giao kết với consumers và correction/replay.

### 11.4. So số lượng outcome theo kỳ

~~~sql
SELECT
    window_id,rule_outcome,
    COUNT(*) AS rule_evaluations
FROM gov_rule_decisions
GROUP BY window_id,rule_outcome
ORDER BY window_id,rule_outcome;

-- Kiểm tra bảo toàn số phép đánh giá trong fixture:
SELECT
    COUNT(*) AS assessments,
    COUNT(DISTINCT rule_id) AS catalog_rules,
    COUNT(DISTINCT cde_id) AS catalog_cdes
FROM gov_rule_decisions;
~~~

- W1: **4 PASS, 1 REVIEW, 1 WATCH**.
- W2: **4 BLOCK, 1 REVIEW, 1 WATCH**.
- Toàn bộ: **12 assessments, 6 rules, 4 CDEs**.

Không cộng 12 assessment rows thành “12 business records”: mỗi assessment là **một rule trên một cửa sổ**, có population và eligibility riêng. Khi so giữa các kỳ, giữ nguyên policy versions và mẫu số để tránh nhầm đổi chính sách với thay đổi dữ liệu thật.

## 12. Phân tách phát hiện lỗi, cảnh báo và quyết định công bố

### 12.1. Năm lớp dữ liệu quản trị

| Lớp | Ví dụ | Cách lưu |
| --- | --- | --- |
| **Registry** | `CUSTOMER_ID` P0 do customer-platform sở hữu. | CDE semantic version, owner/steward, source mappings. |
| **Rule configuration** | `R_CUST_FK:v1` kiểm orphan trên eligible IDs. | Rule version, eligibility, threshold, test/approval. |
| **Evidence** | W2: 497 eligible, 2 orphan, 3 N/A. | Immutable measure + source/reference snapshot. |
| **Decision** | `BLOCK`, reason `P0_HARD_RULE_VIOLATION`. | Derived with effective policy version, không ghi đè. |
| **Response** | Incident, quarantine, correction và consumer ACK. | Audit log có owner, SLA, status, revision. |

Cần có **lineage** từ mỗi decision về evidence và rule đúng version. Nếu rule thay ngưỡng, chạy shadow v2 thì phải tạo **decision version mới**, không ghi đè evidence v1.

### 12.2. Vì sao severity alert và publication gate khác nhau?

Giả sử P1 `ORDER_CURRENCY` W1 lỗi **2/400=0,5%**:

- Soft alert rule chỉ **WATCH** (không đủ ngưỡng review 10 records và 2%).
- Bảng đo và incident trail vẫn phải ghi 2 failed records.
- Nếu consumer yêu cầu **đúng mã tiền** cho mọi record được xuất, thì hai records phải được sửa hoặc quarantine.
- Nếu owner cho phép công bố phần hợp lệ, dùng **partial publish manifest** và thông báo excluded IDs.
- Không dùng WATCH để gắn PASS cho cả 400 records.

Ngược lại, `PAYMENT_AMOUNT` W2 chỉ 1 record sai miền là đủ hard BLOCK vì **điều kiện nghiệp vụ có trọng số rủi ro cao**, không phải vì rule có nhiều FAIL.

### 12.3. Lỗi rule không chạy không thể thành trạng thái PASS

Nếu `R_CUST_FK` không chạy do reference service timeout:

- 3 N/A vì thiếu customer_id (đã biết) vẫn có thể được xác định.
- Nhưng 497 records còn lại **không đủ evidence để phân loại FK**.
- Chúng phải là `UNKNOWN`/`NOT_EVALUATED`, không phải FK PASS.
- Quality gate nên `HOLD_EVIDENCE` hoặc BLOCK theo policy, không phát hành dựa trên “không có FAIL”.
- Incident cần phân biệt **DATA_QUALITY_FAILURE** và **DQ_CONTROL_EXECUTION_FAILURE**.

Không được tự đặt `failed_count=0` khi job timeout; việc đó tạo false quality assurance và phá kết quả giám sát.

## 13. SQL: kiểm tra thay đổi ngưỡng mà không ghi đè kết quả chính thức

Giả sử owner đề xuất `R_ORDER_CCY:v2` nới ngưỡng percentage từ **2% lên 4%**, giữ `min_fail_count=10`. Trên **cùng W1/W2 measurements**:

~~~sql
WITH original AS (
    SELECT
        window_id,rule_id,
        eligible_count,failed_count,
        rule_outcome AS official_v1_outcome
    FROM gov_rule_decisions
    WHERE rule_id='R_ORDER_CCY'
),
shadow AS (
    SELECT
        *,
        CASE
            WHEN failed_count=0 THEN 'PASS'
            WHEN failed_count>=10
             AND eligible_count>0
             AND failed_count::numeric*100
                    >= eligible_count::numeric*4
                THEN 'REVIEW'
            ELSE 'WATCH'
        END AS shadow_v2_outcome
    FROM original
)
SELECT
    window_id,rule_id,eligible_count,failed_count,
    official_v1_outcome,shadow_v2_outcome
FROM shadow
ORDER BY window_id;
~~~

| Window | FAIL/Eligible | Official v1 | Shadow v2 |
| --- | --- | --- | --- |
| W1 | 2/400 = 0,50% | WATCH | WATCH |
| W2 | 12/400 = 3,00% | **REVIEW** | **WATCH** |

**Kết luận đúng:** v2 sẽ **giảm mức thông báo** trong fixture W2, **không giảm số failed records**. Chính sách strict hold trên affected records **không tự đổi**.

Các đánh giá cần làm trước khi phê duyệt v2:

- Vì sao muốn nới ngưỡng, và consumer nào có thể mất tín hiệu?
- Có false-positive adjudication hay chỉ có số alert nhiều?
- Tỷ lệ lỗi và base rate có thay do source/tenant mix không?
- Có kiểm toán các records dưới ngưỡng để tránh bỏ sót lỗi nghiêm trọng không?
- Ngưỡng có tính đủ trên nhiều kỳ, dữ liệu holdout và unknown coverage không?
- Đã có `effective_from`, approval, change request, rollback và monitoring chưa?
- Nếu rule gắn P0, có được nới soft alert mà vẫn giữ hard veto hay không?
- Snapshot/reference/test evidence được giữ và ký thế nào?

**Không sửa bảng `gov_rules` v1 trực tiếp** trong bài để giả lập v2; dùng shadow query riêng. Production cần một **registry lưu nhiều version** và bảng liên kết version hiệu lực theo date/scope.

## 14. Java 17: cùng một policy, cùng đầu vào và cùng quyết định

Ví dụ sau sử dụng Java 17 và thư viện chuẩn, mô phỏng chính xác **4 CDE, 6 rules, 2 windows, 12 measurements** ở SQL. Code trình bày **typed registry → rule evaluation → per-CDE publication gate**. Nó **không trực tiếp truy cập PostgreSQL** và **không xác minh tính đúng nghiệp vụ của source evidence**; đó là trách nhiệm của owner, manifest, reference authority và quá trình audit.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class GovernedCriticalDataElements {

    enum Tier { P0, P1, P2 }

    enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    enum Outcome {
        PASS, WATCH, REVIEW, BLOCK,
        HOLD_EVIDENCE, NO_ELIGIBLE
    }

    enum Gate {
        PASS_FULL, HOLD_RECORD_QUARANTINE,
        HOLD_EVIDENCE, BLOCK_PUBLISH
    }

    record Cde(
        String id, Tier tier,
        String owner, String steward,
        int consumerCount, String lifecycle
    ) {}

    record Rule(
        String id, String cdeId,
        Dimension dimension, boolean hardBlock,
        int minFailCount, BigDecimal triggerPct,
        String ruleVersion, String state
    ) {}

    record Window(
        String id, Instant start,
        Instant end, Instant finalizedAt
    ) {}

    record Measure(
        String ruleId, String windowId,
        long population, long eligible,
        long failed, long unknown,
        long notApplicable,
        Instant measuredAt
    ) {}

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static Map<String,Cde> cdes() {
        return Map.of(
            "PAYMENT_AMOUNT",
            new Cde(
                "PAYMENT_AMOUNT",Tier.P0,
                "finance","payment-steward",4,"APPROVED"
            ),
            "CUSTOMER_ID",
            new Cde(
                "CUSTOMER_ID",Tier.P0,
                "customer-platform","identity-steward",
                3,"APPROVED"
            ),
            "ORDER_CURRENCY",
            new Cde(
                "ORDER_CURRENCY",Tier.P1,
                "commerce","order-steward",2,"APPROVED"
            ),
            "CATALOG_SKU",
            new Cde(
                "CATALOG_SKU",Tier.P2,
                "catalog","catalog-steward",1,"APPROVED"
            )
        );
    }

    static List<Rule> catalog() {
        return List.of(
            new Rule(
                "R_AMT_POS","PAYMENT_AMOUNT",
                Dimension.VALIDITY,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_AMT_RECON","PAYMENT_AMOUNT",
                Dimension.ACCURACY,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_CUST_REQ","CUSTOMER_ID",
                Dimension.COMPLETENESS,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_CUST_FK","CUSTOMER_ID",
                Dimension.CONSISTENCY,true,1,
                BigDecimal.ZERO,"rule-v1","APPROVED"
            ),
            new Rule(
                "R_ORDER_CCY","ORDER_CURRENCY",
                Dimension.VALIDITY,false,10,
                new BigDecimal("2"),"rule-v1","APPROVED"
            ),
            new Rule(
                "R_SKU_UNQ","CATALOG_SKU",
                Dimension.UNIQUENESS,false,3,
                new BigDecimal("1"),"rule-v1","APPROVED"
            )
        );
    }

    static Map<String,Window> windows() {
        return Map.of(
            "W1",
            new Window(
                "W1",
                Instant.parse("2026-12-09T02:00:00Z"),
                Instant.parse("2026-12-09T02:05:00Z"),
                Instant.parse("2026-12-09T02:12:00Z")
            ),
            "W2",
            new Window(
                "W2",
                Instant.parse("2026-12-10T02:00:00Z"),
                Instant.parse("2026-12-10T02:05:00Z"),
                Instant.parse("2026-12-10T02:12:00Z")
            )
        );
    }

    static Measure m(
        String ruleId, String windowId,
        long population, long eligible,
        long failed, long unknown,
        long notApplicable
    ) {
        String day = windowId.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        return new Measure(
            ruleId,windowId,population,eligible,
            failed,unknown,notApplicable,
            Instant.parse(day + "T02:15:00Z")
        );
    }

    static List<Measure> measurements() {
        return List.of(
            m("R_AMT_POS","W1",1000,1000,0,0,0),
            m("R_AMT_RECON","W1",1000,1000,0,0,0),
            m("R_CUST_REQ","W1",500,500,0,0,0),
            m("R_CUST_FK","W1",500,500,0,0,0),
            m("R_ORDER_CCY","W1",400,400,2,0,0),
            m("R_SKU_UNQ","W1",200,200,4,0,0),

            m("R_AMT_POS","W2",1000,1000,1,0,0),
            m("R_AMT_RECON","W2",1000,1000,2,0,0),
            m("R_CUST_REQ","W2",500,500,3,0,0),
            m("R_CUST_FK","W2",500,497,2,0,3),
            m("R_ORDER_CCY","W2",400,400,12,0,0),
            m("R_SKU_UNQ","W2",200,200,1,0,0)
        );
    }

    static Map<String,Long> sourceManifestCounts() {
        // CDE + window -> expected logical records.
        return Map.of(
            "PAYMENT_AMOUNT|W1",1000L,
            "CUSTOMER_ID|W1",500L,
            "ORDER_CURRENCY|W1",400L,
            "CATALOG_SKU|W1",200L,
            "PAYMENT_AMOUNT|W2",1000L,
            "CUSTOMER_ID|W2",500L,
            "ORDER_CURRENCY|W2",400L,
            "CATALOG_SKU|W2",200L
        );
    }

    static Outcome evaluate(
        Measure x, Rule r, Cde c,
        Window w, Long expectedSourcePopulation
    ) {
        if (x == null || r == null || c == null
                || w == null || expectedSourcePopulation == null
                || !"APPROVED".equals(r.state())
                || !"APPROVED".equals(c.lifecycle())
                || !r.cdeId().equals(c.id())
                || !r.id().equals(x.ruleId())
                || !w.id().equals(x.windowId())) {
            return Outcome.HOLD_EVIDENCE;
        }

        if (x.population() < 0
                || x.eligible() < 0
                || x.failed() < 0
                || x.unknown() < 0
                || x.notApplicable() < 0
                || x.population() != expectedSourcePopulation
                || x.failed() > x.eligible()
                // Dùng phép trừ để tránh overflow khi cộng long.
                || x.eligible() > x.population()
                || x.unknown() > x.population()-x.eligible()
                || x.notApplicable()
                     != x.population()-x.eligible()-x.unknown()
                || x.measuredAt().isBefore(w.finalizedAt())
                || x.measuredAt().isBefore(w.end())) {
            return Outcome.HOLD_EVIDENCE;
        }

        if (x.unknown() > 0) return Outcome.HOLD_EVIDENCE;
        if (x.eligible() == 0) return Outcome.NO_ELIGIBLE;
        if (x.failed() == 0) return Outcome.PASS;
        if (r.hardBlock()) return Outcome.BLOCK;

        boolean countExceeded =
            x.failed() >= r.minFailCount();

        // So chưa làm tròn, tránh khác biệt SQL integer division.
        boolean ratioExceeded =
            BigDecimal.valueOf(x.failed())
                .multiply(BigDecimal.valueOf(100))
                .compareTo(
                    BigDecimal.valueOf(x.eligible())
                        .multiply(r.triggerPct())
                ) >= 0;

        return countExceeded && ratioExceeded
            ? Outcome.REVIEW : Outcome.WATCH;
    }

    static Gate publicationGate(List<Outcome> outcomes) {
        if (outcomes.isEmpty())
            return Gate.HOLD_EVIDENCE;

        if (outcomes.contains(Outcome.BLOCK))
            return Gate.BLOCK_PUBLISH;

        if (outcomes.contains(Outcome.HOLD_EVIDENCE)
                || outcomes.contains(Outcome.NO_ELIGIBLE))
            return Gate.HOLD_EVIDENCE;

        if (outcomes.contains(Outcome.REVIEW)
                || outcomes.contains(Outcome.WATCH))
            return Gate.HOLD_RECORD_QUARANTINE;

        return Gate.PASS_FULL;
    }

    static String rate(Measure x) {
        if (x.eligible() == 0) return "N/A";
        return String.format(
            Locale.ROOT,"%.2f%%",
            100.0*x.failed()/x.eligible()
        );
    }

    public static void main(String[] args) {
        Map<String,Cde> cdeMap = cdes();
        Map<String,Window> windowMap = windows();
        Map<String,Long> expectedPopulations =
            sourceManifestCounts();

        Map<String,Rule> ruleMap = new HashMap<>();
        for (Rule r : catalog()) {
            require(
                ruleMap.putIfAbsent(r.id(),r)==null,
                "DUPLICATE_RULE_ID"
            );
            require(
                cdeMap.containsKey(r.cdeId()),
                "UNKNOWN_CDE_" + r.id()
            );
        }

        List<Measure> rows = measurements();
        require(cdeMap.size()==4,"EXPECTED_4_CDES");
        require(ruleMap.size()==6,"EXPECTED_6_RULES");
        require(rows.size()==12,"EXPECTED_12_MEASUREMENTS");
        require(
            expectedPopulations.size()==8,
            "EXPECTED_8_MANIFEST_PAIRS"
        );

        List<Outcome> expectedOutcomes = List.of(
            Outcome.PASS,
            Outcome.PASS,
            Outcome.PASS,
            Outcome.PASS,
            Outcome.WATCH,
            Outcome.REVIEW,

            Outcome.BLOCK,
            Outcome.BLOCK,
            Outcome.BLOCK,
            Outcome.BLOCK,
            Outcome.REVIEW,
            Outcome.WATCH
        );

        Map<String,List<Outcome>> byCdeWindow =
            new HashMap<>();
        Map<Outcome,Integer> outcomeCounts =
            new EnumMap<>(Outcome.class);

        for (int i=0;i<rows.size();i++) {
            Measure x = rows.get(i);
            Rule r = ruleMap.get(x.ruleId());
            Cde c = cdeMap.get(r.cdeId());
            Window w = windowMap.get(x.windowId());
            String key = c.id() + "|" + x.windowId();

            Outcome actual = evaluate(
                x,r,c,w,expectedPopulations.get(key)
            );
            require(
                actual==expectedOutcomes.get(i),
                "WRONG_OUTCOME_" + x.ruleId()
                    + "_" + x.windowId()
            );

            byCdeWindow
                .computeIfAbsent(key,k->new ArrayList<>())
                .add(actual);
            outcomeCounts.merge(actual,1,Integer::sum);

            System.out.printf(
                "%s/%s cde=%s failed=%d eligible=%d "
                + "rate=%s outcome=%s%n",
                x.windowId(),r.id(),c.id(),
                x.failed(),x.eligible(),rate(x),actual
            );
        }

        require(
            outcomeCounts.getOrDefault(Outcome.PASS,0)==4,
            "PASS_TOTAL"
        );
        require(
            outcomeCounts.getOrDefault(Outcome.BLOCK,0)==4,
            "BLOCK_TOTAL"
        );
        require(
            outcomeCounts.getOrDefault(Outcome.REVIEW,0)==2,
            "REVIEW_TOTAL"
        );
        require(
            outcomeCounts.getOrDefault(Outcome.WATCH,0)==2,
            "WATCH_TOTAL"
        );
        require(byCdeWindow.size()==8,"GATE_SCOPE_SIZE");

        Map<String,Gate> expectedGates = Map.of(
            "PAYMENT_AMOUNT|W1",Gate.PASS_FULL,
            "CUSTOMER_ID|W1",Gate.PASS_FULL,
            "ORDER_CURRENCY|W1",Gate.HOLD_RECORD_QUARANTINE,
            "CATALOG_SKU|W1",Gate.HOLD_RECORD_QUARANTINE,
            "PAYMENT_AMOUNT|W2",Gate.BLOCK_PUBLISH,
            "CUSTOMER_ID|W2",Gate.BLOCK_PUBLISH,
            "ORDER_CURRENCY|W2",Gate.HOLD_RECORD_QUARANTINE,
            "CATALOG_SKU|W2",Gate.HOLD_RECORD_QUARANTINE
        );

        for (Map.Entry<String,Gate> entry :
                expectedGates.entrySet()) {
            Gate actual = publicationGate(
                byCdeWindow.get(entry.getKey())
            );
            require(
                actual==entry.getValue(),
                "WRONG_GATE_" + entry.getKey()
            );
            System.out.println(
                "GATE " + entry.getKey() + " = " + actual
            );
        }

        // Shadow thay tỷ lệ từ 2% thành 4%,
        // không xóa FAIL=12 hoặc đổi gate nguồn chính thức.
        Rule r1 = ruleMap.get("R_ORDER_CCY");
        Rule proposedV2 = new Rule(
            r1.id(),r1.cdeId(),r1.dimension(),
            false,10,new BigDecimal("4"),
            "rule-v2","APPROVED"
        );
        Measure orderW2 = rows.get(10);
        Outcome shadow = evaluate(
            orderW2,proposedV2,
            cdeMap.get("ORDER_CURRENCY"),
            windowMap.get("W2"),
            expectedPopulations.get("ORDER_CURRENCY|W2")
        );
        require(shadow==Outcome.WATCH,"SHADOW_V2_MISMATCH");

        // Thiếu source/reference evidence không biến thành PASS.
        Measure withUnknown = m(
            "R_ORDER_CCY","W1",
            400,399,2,1,0
        );
        require(
            evaluate(
                withUnknown,r1,
                cdeMap.get("ORDER_CURRENCY"),
                windowMap.get("W1"),
                expectedPopulations.get("ORDER_CURRENCY|W1")
            )==Outcome.HOLD_EVIDENCE,
            "UNKNOWN_MUST_HOLD"
        );

        // Không có eligible => không phải 100% PASS.
        Measure noEligible = m(
            "R_ORDER_CCY","W1",
            400,0,0,0,400
        );
        require(
            evaluate(
                noEligible,r1,
                cdeMap.get("ORDER_CURRENCY"),
                windowMap.get("W1"),
                expectedPopulations.get("ORDER_CURRENCY|W1")
            )==Outcome.NO_ELIGIBLE,
            "NO_ELIGIBLE_IS_NOT_PASS"
        );

        System.out.println(
            "CDE_REGISTRY_RULE_AND_GATE_CHECKS_PASS"
        );
    }
}
~~~

### 14.1. Cách đọc output đúng nghĩa

Java kỳ vọng:

- `R_AMT_POS` và `R_AMT_RECON` W1 PASS; W2 lần lượt **BLOCK với 1/1000** và **BLOCK với 2/1000**.
- `R_CUST_REQ` W2 BLOCK 3/500; `R_CUST_FK` W2 BLOCK **2/497**, ba records thiếu ID **N/A** đối với FK.
- `R_ORDER_CCY` W1 WATCH 2/400=0,50%, W2 REVIEW 12/400=3,00%.
- `R_SKU_UNQ` W1 REVIEW 4/200=2%, W2 WATCH 1/200=0,50%.
- Tổng các outcome **PASS4 / BLOCK4 / REVIEW2 / WATCH2**, tám publication gates khớp SQL.
- Trong phép thử shadow, W2 R_ORDER_CCY từ **REVIEW v1 → WATCH v2** khi tăng threshold 2%→4%, nhưng **12 FAIL vẫn còn**.
- Một measurement có `unknown_count=1` và một measurement `eligible_count=0` không được mặc định PASS.

**Giới hạn Java:** Không đọc source manifests thực, không kiểm semantic mappings, không chứng minh reviewer/ledger authority, không quản lý rule effective intervals, transaction writes hoặc correction receipts. Thư viện trong ví dụ mô phỏng cấu trúc và logic, **không thay thế quy trình duyệt CDE và rule**. Trong production cần tách `Policy Registry`, `Evidence Store`, `Decision Engine`, `Incident/Exception Workflow` và `Publishing Control`.

### 14.2. So SQL/Java khi có số thập phân hoặc NULL

SQL dùng `numeric` và `NULLIF`; Java dùng `BigDecimal` khi so ngưỡng. Không nên:

- Dùng `(failed/eligible)*100` với integer division.
- Dùng phần trăm đã `ROUND(...,2)` làm predicate.
- Đổi thứ tự kiểm `UNKNOWN` và `failed_count=0`.
- Coi `null` từ reference lookup là `false` hay là PASS.
- Giả định Java `trim()` và SQL `BTRIM` có semantics Unicode giống nhau.
- Bỏ kiểm tra owner/rule version trong kỳ đánh giá.
- Dùng timestamp local không có offset khi xét hiệu lực.

Một suite tốt có **golden cases ở biên**, cả SQL lẫn Java chạy trên cùng snapshot version, rồi so từng outcome và evidence reason. **Không** chỉ so tổng 12 outcomes vì các sai số có thể bù nhau.

## 15. Quản trị ngoại lệ, khắc phục và quyền phát hành

### 15.1. Exception có thể hợp lệ, nhưng phải có bằng chứng

Các trường hợp phổ biến:

- **Source đang chuyển schema**; cần cửa sổ migration chính thức.
- **Reference master update trễ**; các khóa mới chưa đến đúng snapshot.
- **Promotional price** hợp lệ theo chứng từ, nhưng rule legacy gắn cảnh báo sai.
- **Một partition đến muộn** nhưng consumer có deadline được sửa theo thỏa thuận.
- **Catalog SKU duplicate** do hai biến thể sản phẩm có namespace khác nhau.
- **Record từ test tenant** không thuộc phạm vi production rule.

Mỗi trường hợp cần xác định đó là **rule exception**, **data correction**, **policy clarification** hay **bản ghi không thuộc scope**. Không gọi mọi cảnh báo sai là exception; có thể cần **sửa rule và hồi quy**. Không gán `GOOD` cho một record P0 thiếu evidence chỉ vì owner muốn kịp deadline.

### 15.2. Thực hành: bảng waiver không được tự áp dụng vào gate

~~~sql
CREATE TEMP TABLE gov_waiver_requests (
    waiver_id text PRIMARY KEY,
    cde_id text NOT NULL REFERENCES gov_cde(cde_id),
    rule_id text NOT NULL REFERENCES gov_rules(rule_id),
    window_id text NOT NULL REFERENCES gov_windows(window_id),
    affected_key_count bigint NOT NULL
        CHECK (affected_key_count >= 0),
    requested_by text NOT NULL,
    reason text NOT NULL,
    request_state text NOT NULL
        CHECK (request_state IN (
            'PENDING','APPROVED','REJECTED','EXPIRED'
        )),
    approved_by text,
    valid_until timestamptz,
    compensating_control text
);

INSERT INTO gov_waiver_requests VALUES (
    'WAIVER-ORDER-001',
    'ORDER_CURRENCY','R_ORDER_CCY','W1',2,
    'commerce-oncall',
    'Review currency-code exception before partial publish',
    'PENDING',NULL,NULL,NULL
);

SELECT
    w.waiver_id,w.cde_id,w.rule_id,w.window_id,
    w.affected_key_count,w.request_state,
    w.approved_by,w.valid_until,
    d.rule_outcome
FROM gov_waiver_requests w
JOIN gov_rule_decisions d
  ON d.rule_id=w.rule_id
 AND d.window_id=w.window_id;
~~~

Kết quả: `WAIVER-ORDER-001` còn **PENDING**, còn `R_ORDER_CCY/W1` là **WATCH**; strict gate ở `gov_cde_publication_gates` **không thay đổi**. Chỉ vì đã có “waiver request” không có nghĩa được publish.

**Production preflight cần thêm:** kiểm tra `waiver.cde_id == rule.cde_id`, distinct affected IDs, approvals/permissions, validity interval, compensating control, consumer ACK và effective scope. Fixture không sử dụng waiver để giảm fail_count hoặc đổi publication gate. Nếu waiver được phê duyệt, phải tạo **quyết định publish có version/audit riêng**, không sửa số đo gốc.

### 15.3. P0 có thể có exception không?

Không có câu trả lời chung. Tùy luật, contract và risk appetite:

- Có control **tuyệt đối không được waiver**, ví dụ một số vi phạm quyền truy cập hoặc điều kiện safety.
- Có tình huống chỉ cho **quarantine tất cả affected keys**, không cho partial publish.
- Có tình huống owner cấp exception có hạn cùng **kiểm soát bù trừ có bằng chứng**.
- Có trường hợp “lỗi” là false positive do reference sai; cần sửa nguồn authority/rule và re-evaluate, không làm waiver giả.

**Không nên dùng waiver để vượt qua việc thiếu source evidence**. Khi hệ thống chưa biết record đúng hay sai, approval phải nêu mức bất định chứ không thay unknown thành pass.

### 15.4. Quarantine phải có lineage và đường sửa

Một record bị giữ cần có:

- `logical_event_id`, `source_system`, `tenant` và `source_revision`.
- `cde_id`, `rule_id/version`, reason code và severity.
- Dấu thời gian event/ingest/check, source/reference snapshots.
- `original_payload_ref` bảo vệ theo ACL.
- `quarantine_state`: OPEN/REVIEWED/CORRECTED/REJECTED.
- `correction_version`, người approve, thời hạn và re-run result.
- `sink_delivery_state`, consumer ACK, nếu đã publish trước đó.
- `dedup/idempotency key` để không tạo nghiệp vụ mới khi replay.

Một CDE có nhiều rules failing trên cùng record: quarantine **theo record identity** nhưng vẫn giữ **nhiều reason codes**. Không xóa dấu vết rule failures để dashboard trông tốt sau correction. Công bố revision mới, đối chiếu source manifest và lưu bản gốc.

### 15.5. Phân biệt bốn nhóm trạng thái

| Nhóm | Ví dụ | Không được nhầm với |
| --- | --- | --- |
| **CDE lifecycle** | APPROVED/RETIRED | Rule đã chạy PASS. |
| **Rule version state** | APPROVED/SHADOW/SUSPENDED | Dataset đã đủ chất lượng. |
| **Measurement outcome** | PASS/WATCH/REVIEW/BLOCK/UNKNOWN | Quyền cho consumer xem dữ liệu. |
| **Publication decision** | PASS_FULL/HOLD/BLOCK/PASS_PARTIAL (nếu được duyệt) | Cảnh báo notification đã được ACK. |

Một incident đã ACK không chứng minh dữ liệu đã được sửa. Một rule được tắt không biến dữ liệu thành đúng. Một CDE retired không được xóa audit lịch sử nếu consumer còn cần tái lập.

## 16. Quản lý lineage và phạm vi ảnh hưởng của CDE

### 16.1. Đừng chỉ đếm consumers — hãy xác minh dependency

Ví dụ `PAYMENT_AMOUNT` có bốn consumer đăng ký. Một vi phạm `R_AMT_RECON` ở W2 được xác minh trên hai events. Muốn đánh giá blast radius cần:

1. Xác định nguồn thẩm quyền và các source IDs.
2. Ghim `window/source_snapshot/producer_version`.
3. Xác định toàn bộ derived datasets, reports và APIs dùng `PAYMENT_AMOUNT`.
4. Kiểm tra consumer nào nhận W2 và **revision nào**.
5. Kiểm tra aggregate/sum/materialized views có bị ảnh hưởng.
6. Xác nhận đã có **actual realized impact** hay mới chỉ potential.
7. Phối hợp correction/retraction với consumer owners.
8. Giữ SLA breaches và thông báo đã gửi, dù dữ liệu sửa sau đó.

**Hai mismatches** là confirmed rule failures; **bốn consumers** là potential lineage dependents. Không được nói “tám giao dịch sai” hoặc “bốn hệ thống đã sai” chỉ từ phép nhân hay count metadata.

### 16.2. Lineage cho phép biết điều gì sẽ xảy ra nếu retire một CDE

Nếu chuẩn bị retire `ORDER_CURRENCY` để thay bằng một field mới:

- Liệt kê mọi mapping physical đã publish.
- Phân loại consumer đang hoạt động, dormant và chưa xác minh.
- Xác nhận migration path cho phiên bản mới; support backfill/historical reads.
- Chạy kiểm thử consistency giữa field cũ và field mới trên cùng source IDs.
- Kiểm tra các rules `R_ORDER_CCY` đã có bản thay thế hay chưa.
- Hỏi consumer có yêu cầu currency conversion/FX rate snapshot khác không.
- Cấm retire nếu consumer critical chưa chấp thuận hoặc không có fallback.
- Tạo `DEPRECATED` với effective window, lưu historical rule outcomes.
- Chỉ `RETIRED` khi lineage và migration kiểm chứng đầy đủ.

Nếu field mới cùng tên nhưng đổi ý nghĩa từ ISO currency code sang currency symbol, đó là **semantic breaking change**, không phải một rename đơn giản.

### 16.3. Impact tier có thể biến động theo consumer

Một CDE `CATALOG_SKU` P2 trong website catalog có thể trở thành P0 ở quy trình xuất kho có robot dùng SKU để nhận diện vật lý. Khi use case mới xuất hiện:

- Review criticality với consumer mới.
- Cập nhật semantic scope hoặc tạo CDE con theo use case.
- Bổ sung source contract, uniqueness namespace, safety validation.
- Thay alert/quality gates phù hợp, không chỉ đổi label P2→P0.
- Ghi `effective_from`, owner, tests và phê duyệt release.
- Giữ lịch sử P2 để so metric đúng version.

Criticality phải được **review khi dòng dữ liệu được dùng vào quyết định mới**, không chỉ hàng năm theo lịch.

## 17. Dashboard quản trị và chỉ số hiệu quả kiểm soát

Một dashboard chỉ có cột “DQ score” không đủ trả lời câu hỏi **“CDE nào chưa được bảo vệ và phải làm gì?”**. Nên tách **tình trạng danh mục**, **khả năng thực thi kiểm soát**, **chất lượng dữ liệu thực tế** và **hiệu quả phản ứng**.

### 17.1. Bốn nhóm KPI

| Nhóm | Chỉ số | Cách diễn giải đúng |
| --- | --- | --- |
| **Registry governance** | `approved_cde_count`, `owner_assignment_rate`, `steward_review_overdue_count`, `critical_consumer_mapping_coverage` | Đo **mức độ quản trị danh mục**, không phải tỷ lệ record đúng. |
| **Rule coverage & execution** | `required_dimension_coverage`, `approved_rule_coverage`, `rule_execution_coverage`, `unknown_evidence_rate` | CDE thiếu rule hoặc job không chạy không được tính như PASS. |
| **Data outcomes** | `failed_unique_count`, `failed_rate_by_eligible`, `hard_block_count`, `source_gap`, `quality_gate_state` | Đúng mẫu số/grain, có version/as-of. |
| **Remediation & impact** | `quarantine_age`, `critical_issue_resolution_time`, `corrected_replay_count`, `consumer_ack_lag`, `SLA_breach_count` | Đo khả năng sửa và giảm tác động thực, không xóa lịch sử lỗi. |

### 17.2. KPI “rule coverage” phải có mẫu số chính thức

Giả sử trong registry có 6 approved rules, và cả 6 chạy ở W1:

\[
\mathrm{RuleExecutionCoverage}_{W1}
=\frac{6}{6}=100\%.
\]

Nhưng W1 vẫn có **WATCH/REVIEW** và hai CDE bị **HOLD_RECORD_QUARANTINE**. **Rule execution coverage=100% không phải data quality=100%.**

Ngược lại, nếu W2 thiếu measurement `R_AMT_RECON`, có thể chỉ còn 5/6 thực thi; không được tính 0 FAIL cho rule bị mất. `gov_expected_combinations` nên phát **MISSING_MEASUREMENT** và risk gate theo criticality.

**Dimension coverage** cũng phải có danh sách expectation được owner phê duyệt. Không áp dụng `6 dimensions × 4 CDE = 24 bắt buộc` nếu từng CDE có dimension không có nghĩa; nhưng cũng không cho “không áp dụng” không có lý do/approval.

### 17.3. Báo cáo version/scope ở mỗi snapshot

Một báo cáo có thể mang:

~~~text
DATA_QUALITY / CDE_GOVERNANCE_REVIEW
report_id=CDE-DEMO-W2
window=W2:2026-12-10T09:00:00+07:00/09:05:00+07:00
assessment_as_of=2026-12-10T09:15:00+07:00
manifest_finalized_at=2026-12-10T09:12:00+07:00
cde_registry_version=cde-v1
rule_catalog_version=rule-v1
approved_cdes=4
approved_rules=6
expected_rule_assessments=6
observed_rule_assessments=6
evaluation_states=EVALUABLE:6
rule_outcomes=BLOCK:4,REVIEW:1,WATCH:1
customer_id_required=3/500_FAIL
customer_fk=2/497_FAIL,3_NOT_APPLICABLE
order_currency=12/400_FAIL
catalog_sku=1/200_FAIL
payment_amount_domain=1/1000_FAIL
payment_reconciliation=2/1000_FAIL
CDE_PAYMENT_AMOUNT_gate=BLOCK_PUBLISH
CDE_CUSTOMER_ID_gate=BLOCK_PUBLISH
CDE_ORDER_CURRENCY_gate=HOLD_RECORD_QUARANTINE
CDE_CATALOG_SKU_gate=HOLD_RECORD_QUARANTINE
waiver_requests_pending=1_demo_W1_not_effective_W2
production_impact=NOT_ASSESSED_IN_FIXTURE
next_action=notify_owners_quarantine_and_verify_authority
~~~

Đây là **bản báo cáo giả định từ fixture**, không phải evidence production. Các tên CDE/rule/version ở dashboard phải trỏ tới registry snapshot có thể đọc lại; thay ngưỡng hoặc đổi owner cần record revision riêng.

### 17.4. Tại sao quality score trung bình có thể gây hiểu nhầm?

Giả sử bạn lấy tổng (eligible-fail)/eligible của 12 assessments, trọng số theo số lần đánh giá rule, rồi gọi là “chất lượng toàn hệ thống”. Kết quả có thể **rất cao** vì PAYMENT có 1.000 rows/rule, dù:

- Có **verified accuracy mismatch** ở P0.
- `R_CUST_REQ` thiếu khóa trên 3/500 records.
- `R_ORDER_CCY` có 12 invalid currency codes.
- SKU uniqueness bị vi phạm ở cả hai kỳ.
- Tổng các denominators **đếm cùng logical events nhiều lần** khi một CDE có nhiều rules.

Một composite score chỉ có ích khi **có hợp đồng grain, weights, missing/unknown, rule version và veto flags**. Không được biến soft score tốt thành quyền vượt **P0 hard gate**.

### 17.5. Thiết kế cảnh báo governance thực dụng

Có thể có các loại alert riêng:

- **MISSING_OWNER_OR_STEWARD**: CDE quan trọng không có owner hiệu lực.
- **RULE_NOT_EXECUTED**: expected rule/window không có measurement.
- **INCOMPLETE_MANIFEST**: thiếu source population/authority.
- **HARD_RULE_FAILURE**: rule P0 có confirmed failure.
- **HIGH_RATE_SOFT_RULE**: vượt count+rate threshold.
- **WAIVER_EXPIRING**: waiver có hiệu lực sắp hết hạn.
- **UNAPPROVED_RULE_CHANGE**: production outcome sinh từ policy chưa duyệt.
- **CRITICAL_CONSUMER_ADDED**: dependency mới làm thay đổi tier hoặc SLA.
- **RETIREMENT_BLOCKED**: CDE deprecated nhưng consumer chưa migration.
- **CORRECTION_BACKLOG_OVER_SLA**: quarantine chưa resolve.
- **REFERENCE_STALENESS**: không có reference đúng business as-of.

**Notification** có thể được dedup theo CDE/rule/incident episode để giảm noise, nhưng **finding evidence và quality gate không được silence**. Một incident ACK cũng không đồng nghĩa rule PASS.

## 18. Runbook xử lý ba tình huống quản trị

### 18.1. Tình huống A: P0 amount sai sau deploy

**Dấu hiệu:** W2 có 1 invalid amount và 2 ledger mismatches; cả `R_AMT_POS` và `R_AMT_RECON` trả BLOCK.

Runbook:

1. Xác minh `rule-v1` và nguồn manifest W2 đã finalized theo as-of.
2. Chụp affected event IDs và original/corrected payload refs dưới ACL.
3. Kiểm tra sự khác biệt giữa **domain invalid** và **accuracy mismatch**; không tự gộp thành 3 distinct affected events.
4. Xác nhận ledger authority/version, transaction currency và rounding.
5. Xác định dữ liệu đã được consumer nào nhận, với phiên bản nào.
6. Giữ `BLOCK_PUBLISH` cho affected scope theo contract; phối hợp owner finance.
7. Nếu sai do code/config/reference, tạo RCA, không ép amount thành số dương giả.
8. Reprocess/backfill có idempotency và corrected revision, đối soát sums/counts.
9. Xác minh hard-rule errors đã hết, các rule khác và source manifest không suy giảm.
10. Có consumer ACK, sign-off của owner và giữ lịch sử incidents/timeliness.

**Không** nới ngưỡng hard vì tổng quality score vẫn cao. Sai một trường được xác minh có thể ảnh hưởng nghiệp vụ mà phần trăm không thể phản ánh hết.

### 18.2. Tình huống B: P1 currency invalid vượt ngưỡng REVIEW

**Dấu hiệu:** W2 12/400=3% invalid, threshold v1 là >=10 và >=2%, owner commerce.

Runbook:

1. Xác minh 12 records là distinct logical order IDs thuộc eligible population.
2. Đối chiếu domain currency code với policy/version được duyệt và source exchange context.
3. Kiểm tra có campaign/market mới dùng currency vừa được legal/finance phê duyệt không.
4. Nếu codes hợp lệ nhưng rule lạc hậu, sửa rule qua change request và golden tests.
5. Nếu codes sai, quarantine 12 records và kiểm tra downstream đã dùng chưa.
6. Không tự làm ngưỡng 4% chỉ để alert biến mất; shadow v2 cần impact review.
7. Ghi exception/waiver theo từng record hoặc scope có hạn nếu được phép.
8. Đối chiếu data completeness sau quarantine; không gọi partial là full.
9. Theo dõi correction SLA, reviewer evidence và consumer ACK.
10. Giữ outcome chính thức v1 cho W2; đánh giá v2 như shadow revision.

### 18.3. Tình huống C: FK master trễ so với ID source

**Dấu hiệu:** `CUSTOMER_ID/W2` có 3 missing IDs, 2 FK failures, 497 eligible.

Phải tách:

- **Missing customer_id**: record thực sự không có ID bắt buộc ⇒ fail required.
- **FK not found/invalid**: đã có ID nhưng source master confirmed không có hoặc không hiệu lực đúng event time ⇒ confirmed FK fail.
- **UNKNOWN_REFERENCE**: master chưa finalized/đến trễ; không thể kết luận orphan.
- **N/A**: không có khóa để thử FK, ví dụ 3 records missing ID.
- **Reference conflict**: nhiều active rows đúng cùng namespace, cần ambiguity status.

Hành động:

1. Ghim source event IDs, tenant, source revision.
2. Ghim master data snapshot, CDC offset, business valid time và recorded time.
3. Xác minh hai FK failures có thật dưới authority đã finalized.
4. Nếu master chưa có evidence, chuyển những records ấy thành **UNKNOWN**, không report FAIL giả.
5. Sửa ID thiếu ở source/producer hoặc quarantine; không dùng default ID chung.
6. Rejoin sau correction với effectivity, kiểm unique parent và cross-tenant scope.
7. Không lấy current master snapshot để ghi đè lịch sử lookups.
8. Cập nhật rule measurements và decision revision có lineage; giữ bản gốc.
9. Xác nhận consumer không tạo orphan/duplicate business entity sau replay.

**Rule required và FK có eligibility khác nhau** là điểm quan trọng nhất của ví dụ. Một reporting system cộng cả hai denominator thành 1.000 customer events sẽ đánh tráo grain và làm sai dashboard.

## 19. Kiểm thử registry/rule trước khi phê duyệt

### 19.1. Golden cases cho logic rule và CDE gate

| Case | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| G01 | P0 amount, eligible1000, fail0, evidence final. | PASS. |
| G02 | P0 amount, eligible1000, confirmed fail1. | BLOCK. |
| G03 | P0 recon, confirmed fail2/1000. | BLOCK, không phụ thuộc tỷ lệ. |
| G04 | P1 currency, fail9/400=2,25%. | WATCH vì count chưa đạt 10. |
| G05 | P1 currency, fail10/500=2,00%. | REVIEW tại biên inclusive. |
| G06 | P1 currency, fail10/600≈1,67%. | WATCH vì tỷ lệ chưa đạt 2%. |
| G07 | P1 currency, fail12/400=3,00%. | REVIEW. |
| G08 | P1 currency shadow v2, fail12/400, threshold4%. | WATCH; 12 violations vẫn còn. |
| G09 | P2 SKU, fail3/300=1,00%. | REVIEW tại biên inclusive. |
| G10 | P2 SKU, fail2/100=2,00%. | WATCH vì count thiếu. |
| G11 | P2 SKU, fail1/200=0,50%. | WATCH, strict gate vẫn HOLD. |
| G12 | FK population500, eligible497, N/A3, fail2. | BLOCK; rate=2/497. |
| G13 | FK population500, eligible497, N/A0. | HOLD_EVIDENCE vì count invariant sai. |
| G14 | Population500, eligible500, fail501. | HOLD_EVIDENCE/BLOCK_INVARIANT, không tính tỷ lệ. |
| G15 | Population400, eligible399, unknown1, fail0. | HOLD_EVIDENCE, không PASS. |
| G16 | Population400, eligible0, N/A400, fail0. | NO_ELIGIBLE, không PASS. |
| G17 | Manifest chưa finalized tại assessed as-of. | HOLD_EVIDENCE, không quality PASS. |
| G18 | Rule `DRAFT` xuất hiện ở production path. | HOLD_REGISTRY/không thành official gate. |
| G19 | CDE `CANDIDATE` nhưng có rule đã viết. | Chưa thành approved CDE. |
| G20 | Thiếu measurement của P0 recon. | Coverage failure, không kết luận pass. |
| G21 | W1 P1 WATCH 2/400. | Strict gate HOLD_RECORD_QUARANTINE. |
| G22 | W2 P0 BLOCK và rule khác PASS. | CDE gate BLOCK_PUBLISH. |
| G23 | Waiver request PENDING. | Không tự đổi gate. |
| G24 | Consumer mới quan trọng được thêm. | Impact review/tier recalibration. |

Đây là **danh sách trường hợp cần được kiểm thử**, không tuyên bố toàn bộ 24 case đã được viết thành tests có thể chạy trong fixture. Java minh họa một phần, PostgreSQL thể hiện số đo chính; production cần bộ golden tests độc lập, review người sở hữu và automation CI có đầy đủ trường hợp.

### 19.2. Property, mutation và contract tests

- **Rule identity:** mỗi `(rule_id,version,scope,effective_time)` xác định đúng một policy.
- **Population conservation:** eligible + unknown + N/A = population theo contract; failed ≤ eligible.
- **Hard-rule veto:** confirmed P0 violation không thể thành PASS/REVIEW do tỷ lệ thấp.
- **Monotonicity count:** với cùng eligible và threshold, tăng FAIL không được làm REVIEW chuyển WATCH hoặc BLOCK chuyển PASS.
- **Applicability independence:** record N/A không thể được gán PASS để cải thiện rate.
- **Unknown independence:** missing evidence phải tạo trạng thái không xác định, không tự điền FALSE.
- **Policy versioning:** thay ngưỡng sinh version mới và giữ chính sách cũ có thể replay.
- **Owner approval:** thiếu chữ ký/role/effective time không thể phát hành rule mới.
- **Coverage:** rule expected nhưng không chạy không được biến mất khỏi dashboard.
- **Dedup:** raw retry không tăng logical failed_count, và CDC update không bị mất.
- **Privacy:** không hiển thị payment/customer raw PII trong alert.
- **Quarantine idempotency:** cùng source revision và rule version không sinh nhiều bản nghiệp vụ mới.
- **Source/reference as-of:** historical event dùng đúng source/authority effective-dated.
- **Rollback:** hoàn tác rule v2 không thay đổi lịch sử v1; canary metric có thể so từ cùng snapshot.
- **Waiver expiration:** hết hạn phải trả về gate mặc định, không để allowlist không giới hạn.
- **Retirement control:** CDE có active critical consumers không được retire khi chưa migration.

Mutation tests hữu ích:

- Thay `>=` thành `>` ở ngưỡng 2%/1% ⇒ G05/G09 phải FAIL test.
- Bỏ `min_fail_count` ⇒ G04/G10 phát REVIEW sai.
- Xóa hard veto ⇒ G02/G03 thành outcome sai.
- Đổi `eligible_count` thành `population_count` cho FK ⇒ G12 có denominator sai.
- Gộp `UNKNOWN` thành 0 FAIL ⇒ G15 bị báo PASS sai.
- Chấp nhận waiver PENDING ⇒ G23 đổi publication gate sai.
- Dùng rule v2 trên window W1 khi effective_from sau W1 ⇒ test fail.
- Dùng current reference thay event as-of ⇒ temporal contract test fail.

**Tests của code và quy tắc chưa chứng minh ground truth đúng.** Cần nguồn authority độc lập để xác minh “confirmed FAIL” thực sự là vi phạm nghiệp vụ, không chỉ là output của cùng một predicate.

## 20. Những sai lầm thường gặp khi quản trị CDE

| Sai lầm | Tác động | Cách phòng tránh |
| --- | --- | --- |
| Gắn nhãn critical cho mọi field. | Quá tải, không phân biệt rủi ro. | Criticality có business justification/consumer. |
| CDE chỉ là một tên cột vật lý. | Rename/schema migration làm mất ngữ nghĩa. | Stable semantic CDE ID và mapping version. |
| Không xác định grain. | Tỷ lệ bị đếm trùng hoặc áp sai. | Namespace/event identity/source window. |
| Không có owner/steward thực. | Không ai phê duyệt/correct. | RACI, assignment và review. |
| Owner của hệ thống bị coi là data truth authority. | Nguồn kỹ thuật quyết định nghĩa nghiệp vụ sai. | Business owner và authoritative reference. |
| CDE APPROVED đồng nghĩa dữ liệu PASS. | Bỏ kiểm tra thực tế. | Lifecycle khác outcome. |
| Rule TESTED tự có quyền publish. | Không có business approval. | Rule state/effective version riêng. |
| Kết quả rule không có source snapshot. | Không tái lập được. | Manifest/as-of/evidence lineage. |
| Không có measurement được hiểu là fail0. | Control outage bị che. | Expected rule-window coverage. |
| UNKNOWN hoặc N/A bị tính thành PASS. | Quality rate giả. | Nhóm trạng thái và mẫu số riêng. |
| Dùng population thay eligible. | Sai tỷ lệ FK và applicability. | Điều kiện eligible được ghi rõ. |
| Soft threshold tạo PASS cho record lỗi dưới ngưỡng. | Dữ liệu sai rò xuống downstream. | WATCH + quarantine/gate độc lập. |
| P0 dùng weighted average để tự bỏ qua lỗi. | Critical defect bị che. | Hard veto, consumer approval. |
| SUM(failed_count) gọi là unique affected records. | Nhân đếm cùng record qua rules. | Union record-level affected IDs. |
| Change rule version bằng UPDATE v1. | Mất khả năng replay lịch sử. | Append-only versioned registry. |
| Thay whitelist mà không báo consumer. | Breaking contract âm thầm. | Contract change review/canary. |
| Waiver không hạn và không approval. | Kiểm soát không còn hiệu lực. | Scope/expiry/compensating controls. |
| Sửa/ẩn failed count sau waiver. | Audit sai, báo cáo đẹp giả. | Gross, waived và unwaived riêng. |
| Retire CDE khi vẫn có consumer. | Hỏng downstream và historical reports. | Lineage/migration/ACK. |
| Chỉ giám sát DQ score. | Không thấy thiếu rule/owner/source. | Governance + execution + data + remediation KPIs. |
| Không bảo vệ source/consumer evidence. | Rò dữ liệu nhạy cảm. | ACL, masking, retention, audit. |
| Backfill xóa lịch sử SLA breach. | Timeliness báo sai. | Original/corrected publish timestamps. |
| Đo quality chỉ trên bản đã nhận. | Không thấy source records thiếu. | Independent source manifest/expected IDs. |
| Nới ngưỡng vì số alert cao. | Giảm notification nhưng giữ lỗi thật. | Independent adjudication, shadow/holdout và review. |

## 21. Bài tập thực hành

Dùng các bảng `gov_cde`, `gov_rules`, `gov_windows`, `gov_source_manifests`, `gov_rule_measurements`, `gov_waiver_requests` và các view `gov_measurement_evidence`, `gov_rule_decisions`, `gov_cde_publication_gates`. **Không** chạm vào danh mục/đường dẫn ngoài bài học; các phép thử chỉ dùng fixture riêng.

1. **Khái niệm:** vì sao `payment.amount` và `customer.customer_id` có thể là CDE?
2. **Data dictionary:** nêu ba điểm khác nhau giữa schema registry và danh mục CDE.
3. **Semantic ID:** đổi `buyer_id` thành `customer_id` ở pipeline có nhất thiết phải đổi CDE ID không? Điều kiện gì?
4. **Grain:** nêu grain đúng của `CATALOG_SKU` khi nhiều cửa hàng dùng cùng SKU.
5. **Criticality:** phân biệt `P0/P1/P2` và ai có thẩm quyền duyệt.
6. **Candidate:** trường hợp nào phải giữ `NEEDS_EVIDENCE` thay vì tự APPROVED?
7. **Owner:** phân biệt data owner, data steward, producer và consumer.
8. **Mapping:** tạo ví dụ một CDE có hai physical columns với version/effective interval.
9. **RACI:** ai chịu trách nhiệm business truth của `R_AMT_RECON`?
10. **Authority:** source score do model sinh có phải ground truth của accuracy không?
11. **Six dimensions:** cho ví dụ kiểm tra completeness, validity, accuracy, consistency, uniqueness và timeliness.
12. **Coverage:** tại sao không có rule trên một dimension không thể tự ghi PASS?
13. **Rule contract:** nêu sáu trường bắt buộc để tái lập phép đánh giá.
14. **P0 hard:** vì sao 1/1000 invalid amount vẫn BLOCK?
15. **Soft gate:** tại sao phải kiểm cả min_count và ratio?
16. **Catalog SQL:** xác nhận có đúng 4 CDE với tier P0/P0/P1/P2.
17. **Rule SQL:** đếm số rules APPROVED, tổng rules trên mỗi CDE.
18. **Window SQL:** phân biệt W1/W2 bằng ngày và source finalized at.
19. **Manifest:** vì sao expected_count không được lấy từ query đếm target?
20. **Measurement:** tính tổng 12 assessments và 8 manifest pairs.
21. **FK eligibility:** tại W2 vì sao 500 population, 497 eligible và 3 N/A?
22. **FK rate:** tính 2/497 dưới dạng phần trăm hai chữ số.
23. **Required rate:** tính 3/500 và phân biệt với tỷ lệ lỗi FK.
24. **Order W1:** 2/400 có outcome gì, vì sao?
25. **Order W2:** 12/400 có outcome gì, vì sao?
26. **SKU W1:** 4/200 có outcome gì? Fail_count có nghĩa là số nhóm trùng không?
27. **SKU W2:** 1/200 có outcome gì? Có được auto PASS_FULL không?
28. **Accuracy W2:** `R_AMT_RECON` có 2 confirmed FAIL; điều kiện tối thiểu để coi chúng verified?
29. **Coverage:** nếu measurement W2 của `R_CUST_FK` không tồn tại, query preflight trả gì?
30. **Evidence:** nếu source manifest chưa finalized tại measurement as-of, outcome nên là gì?
31. **Unknown:** nếu một FK cần reference chưa tới, có được gán fail=0 và pass=true không?
32. **Zero eligible:** nếu population500 nhưng eligible0 và N/A500, có phải 100% PASS không?
33. **Count invariant:** nếu eligible+unknown+N/A khác population, quality metric có đáng tin không?
34. **Boundary:** với order soft rule fail10/eligible500, ngưỡng 2%, kết quả là gì?
35. **Min count:** fail9/eligible400=2,25% có đủ REVIEW không?
36. **Percent below:** fail10/eligible600≈1,67% có đủ REVIEW không?
37. **SKU boundary:** fail3/eligible300=1% với min count3 ⇒ outcome?
38. **Aggregation:** chứng minh W1 có 4 PASS, 1 WATCH, 1 REVIEW.
39. **Aggregation:** chứng minh W2 có 4 BLOCK, 1 REVIEW, 1 WATCH.
40. **Publication:** liệt kê tám CDE/window gate trong fixture.
41. **Sum counts:** vì sao `SUM(failed_count)` từ hai P0 rules không thể gọi là unique affected records?
42. **Soft alert vs publish:** giải thích W1 ORDER_CURRENCY WATCH nhưng strict gate HOLD_RECORD_QUARANTINE.
43. **Shadow:** đổi order threshold 2%→4%; W2 outcome v1/v2 khác nhau thế nào?
44. **Rule version:** vì sao không UPDATE v1 trực tiếp nếu muốn so lại lịch sử?
45. **Waiver:** `WAIVER-ORDER-001` đang PENDING có quyền làm gate PASS không?
46. **Waiver approval:** cần những trường nào ngoài request_state để áp dụng exception?
47. **Quarantine:** thiết kế record-level correction log không nhân đôi nghiệp vụ.
48. **Lineage:** bốn consumers PAYMENT_AMOUNT có chắc đều bị ảnh hưởng thực tế không?
49. **Security:** trong evidence cần bảo vệ thông tin nào của PAYMENT_AMOUNT và CUSTOMER_ID?
50. **Lifecycle:** trước khi retire ORDER_CURRENCY, cần những chấp thuận và test nào?
51. **Risk tier change:** catalog SKU được hệ thống xuất kho quan trọng dùng, cần review lại gì?
52. **Monitoring:** thiết kế dashboard gồm registry, execution, DQ outcomes và remediation.
53. **Mutation:** bỏ `min_fail_count` khỏi Java/SQL; golden cases nào bắt lỗi?
54. **Java:** chạy `GovernedCriticalDataElements` và đối chiếu 12 outcomes + 8 gates với SQL.
55. **Timeliness:** bổ sung rule `R_PAYMENT_PUBLISH_SLA` có owner, eligible population, event/publish time và deadline, không làm sai grain của amount.
56. **Incident P0:** trình bày 10 bước xử lý mismatch amount, giữ source/consumer evidence.
57. **Governance cuối:** viết một hồ sơ quản trị hoàn chỉnh cho CUSTOMER_ID gồm semantic definition, owner/steward, mapping, rules, source authority, impact, status, evidence, version và correction path.

### Đáp án kiểm tra nhanh

- **CDE catalog:** `PAYMENT_AMOUNT` P0, `CUSTOMER_ID` P0, `ORDER_CURRENCY` P1, `CATALOG_SKU` P2. Mỗi CDE có data owner/steward, grain, privacy class, consumer count và effective version.
- **Rule catalog:** 6 rules APPROVED, thuộc 5 chiều có rule trong fixture: Completeness, Validity, Accuracy, Consistency, Uniqueness. **Timeliness** là dimension cần rule mở rộng theo contract ở cấp window.
- **Source evidence:** hai kỳ mỗi kỳ có 4 manifests theo CDE, cùng source finalization trước measurement; **8 manifest pairs**. Có **12 expected rule-window assessments**, không thiếu.
- **FK W2:** `500 = 497 eligible + 0 UNKNOWN + 3 N/A`, FAIL=2 ⇒ tỷ lệ lỗi **2/497≈0,40%**, nhưng **P0 hard BLOCK**. `R_CUST_REQ/W2` là 3/500=0,60%.
- **W1 outcomes:** P0 amount 2 PASS, P0 customer 2 PASS, order **WATCH 2/400=0,50%**, SKU **REVIEW 4/200=2,00%**. Tổng **PASS4, WATCH1, REVIEW1**.
- **W2 outcomes:** P0 amount **BLOCK 1/1000 và 2/1000**; P0 customer **BLOCK 3/500 và 2/497**; order **REVIEW 12/400=3,00%**; SKU **WATCH 1/200=0,50%**. Tổng **BLOCK4, REVIEW1, WATCH1**.
- **Hai kỳ:** 12 assessments = **4 PASS, 4 BLOCK, 2 REVIEW, 2 WATCH**.
- **Publication gates:** W1 PAYMENT_AMOUNT và CUSTOMER_ID **PASS_FULL**, ORDER_CURRENCY và CATALOG_SKU **HOLD_RECORD_QUARANTINE**; W2 PAYMENT_AMOUNT và CUSTOMER_ID **BLOCK_PUBLISH**, hai CDE còn lại **HOLD_RECORD_QUARANTINE**.
- **Shadow ngưỡng currency 4%:** W1 WATCH→WATCH; W2 **REVIEW→WATCH**, trong khi **12/400 failed** vẫn không thay đổi, strict quality gate vẫn giữ.
- **Waiver PENDING:** không tự thay đổi rule outcome hoặc publication gate; cần owner approval, scope/keys, effective dates, expiry và compensating controls.
- **Missing/UNKNOWN/N/A:** không phải tự động PASS. Source manifest hoặc reference chưa final ⇒ HOLD_EVIDENCE; eligible=0 ⇒ NO_ELIGIBLE.
- **Record-level impacted counts:** không cộng số failures của nhiều rule để suy unique affected; phải làm union trên logical event IDs ở cùng grain/scope.
- **RCA/correction:** giữ original source và rule version, sửa đúng thẩm quyền, quarantine/backfill idempotent, có consumer ACK và lịch sử SLA.
- **Criticality governance:** business owner và consumers quyết định tier/acceptance; engineer chịu trách nhiệm thực thi nhưng không tự nới criticality để giảm alert.

## Ghi nhớ

**Danh mục dữ liệu trọng yếu là hệ thống quản trị có trách nhiệm và bằng chứng, không phải danh sách cột mang nhãn “critical”.** Mỗi CDE cần **định nghĩa nghiệp vụ, phạm vi/grain, owner, steward, authority, consumer impact, version và quality contracts**; mỗi rule cần **applicability, mẫu số, threshold, severity, approval và evidence lineage**. Hãy tách **registry lifecycle, rule lifecycle, data-quality outcomes và publication gates**. Một record dưới ngưỡng alert không tự trở thành đúng; một rule không chạy không tự được PASS; và một waiver chưa phê duyệt không làm dữ liệu hợp lệ. Khi quản trị CDE bằng SQL/Java, source manifests, kiểm thử, giám sát và correction có phiên bản, **DATA_QUALITY** mới bảo vệ được các quyết định phụ thuộc vào dữ liệu quan trọng.
