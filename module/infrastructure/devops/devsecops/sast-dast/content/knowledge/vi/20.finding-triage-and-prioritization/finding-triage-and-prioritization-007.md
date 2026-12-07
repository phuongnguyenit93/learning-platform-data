# Gộp phát hiện trùng nhưng bảo toàn đường đi và tài sản bị ảnh hưởng

## 1. Vấn đề: giảm nhiễu mà không xóa mất bằng chứng

Một hệ thống DevSecOps có thể chạy đồng thời **Semgrep**, **CodeQL**, **OWASP ZAP**, kiểm thử tích hợp và các công cụ kiểm tra cấu hình. Trên cùng một ứng dụng, một điểm yếu có thể tạo ra nhiều cảnh báo:

- Semgrep phát hiện một mẫu gọi hàm không an toàn ở controller.
- CodeQL lần được đường đi dữ liệu từ request tới sink qua service.
- ZAP quan sát response bất thường từ API đang chạy.
- Hai lần quét cùng rule ở các nhánh hoặc build khác nhau báo lại điểm ấy.
- Cùng một mẫu code được dùng bởi nhiều endpoint, tenant hoặc dịch vụ.

Nếu mỗi alert tạo một ticket độc lập, nhóm xử lý có thể **đếm trùng, giao việc trùng, thổi phồng backlog và sửa một nguyên nhân nhiều lần**. Nhưng nếu gộp chỉ vì alert cùng **CWE**, cùng tên rule, cùng file hoặc cùng endpoint, nhóm có thể **ẩn đi đường khai thác khác, tài sản khác, vai trò bị ảnh hưởng khác và trách nhiệm khắc phục khác**.

Chủ đề của chương **Phân loại và ưu tiên** là **deduplication có bảo toàn bằng chứng**: tạo một hồ sơ vấn đề chuẩn (*canonical issue*) cho những quan sát cùng nguyên nhân cần sửa, trong khi **giữ tất cả occurrence, đường source→sink, endpoint, tài sản, phiên bản và trạng thái xác minh**. Mục tiêu không phải làm con số alert nhỏ nhất bằng mọi giá; mục tiêu là **một kế hoạch sửa đúng phạm vi với bằng chứng truy nguyên được**.

Bài nằm trong module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt phân tích bảo mật tĩnh **SAST** và kiểm thử động **DAST**, xác minh cảnh báo sai, sử dụng **Semgrep, CodeQL và ZAP**, đưa các phép kiểm tra vào **CI/CD**. Việc gộp finding nối trực tiếp các hoạt động đó: công cụ khác nhau nhìn thấy **mảnh chứng cứ khác nhau** của cùng hoặc nhiều vấn đề.

### Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **raw alert, observation, occurrence, trace, asset, canonical issue, root cause và remediation unit**.
2. Thiết kế tiêu chí **gộp/không gộp** dựa trên nguyên nhân, đường đi, asset, build, identity và chính sách quyền.
3. Dùng **fingerprint** cho tương quan kỹ thuật mà không coi hash hoặc rule ID là chân lý tuyệt đối.
4. Lưu **toàn bộ source→propagation→sink**, HTTP request/response, vai trò/tenant và affected assets khi gộp.
5. Xác minh kết quả từ **Semgrep/CodeQL/ZAP** bằng evidence, phân biệt duplicate, true positive và false positive.
6. Giao **owner, severity, SLA, trạng thái fix và regression coverage** mà không làm rủi ro bị giảm sai vì số issue ít đi.
7. Thực hiện **merge, split, reopen, relink và audit** có kiểm soát khi phát hiện thêm bằng chứng.
8. Thiết kế **pipeline CI/CD** với fingerprint ổn định, báo cáo raw/unique counts, kiểm tra assets và các đường sau sửa.

**Giới hạn kiểm thử:** mọi ví dụ thực hành dùng môi trường **lab/staging được cấp quyền**, token/tenant và dữ liệu tổng hợp. Không truy cập tài sản ngoài phạm vi, không chạy payload gây tác động thực tế và không đưa secret/PII vào bản ghi hay tài liệu triage.

## 2. Mô hình dữ liệu: không nhầm alert với issue

| Khái niệm | Định nghĩa sử dụng trong bài | Ví dụ |
| --- | --- | --- |
| **Raw alert** | Một kết quả do một lần chạy công cụ xuất ra | ZAP alert ở /api/orders/42 |
| **Observation** | Điều công cụ hoặc người kiểm thử thực sự thấy | Response 200, trace từ input tới SQL sink |
| **Occurrence** | Một vị trí/đường/phạm vi cụ thể nơi dấu hiệu xuất hiện | Controller A → Repository B, build X |
| **Trace/path** | Chuỗi bước dữ liệu, quyền hoặc request dẫn đến sink/hành vi | Query q → helper → SQL execute |
| **Asset** | Tài nguyên có giá trị và chủ sở hữu được bảo vệ | Orders API, đơn hàng tenant A, admin UI |
| **Canonical issue** | Hồ sơ theo dõi thống nhất cho một nguyên nhân/vấn đề cần xử lý | SEC-LAB-204 |
| **Root cause** | Thiếu kiểm soát cụ thể ở một điểm thiết kế/triển khai | Shared query builder ghép chuỗi SQL |
| **Remediation unit** | Đơn vị thay đổi/test có owner và tiêu chí đóng | Sửa builder + kiểm tra các caller |
| **Duplicate link** | Liên kết observation/issue vào hồ sơ chuẩn | Raw alert A được linked to SEC-LAB-204 |
| **Finding disposition** | Kết luận đã triage ở scope cụ thể | Confirmed, False positive, Needs verification |

**Canonical issue không thay thế occurrence.** Một issue có thể chứa nhiều occurrence khác nhau; mỗi occurrence vẫn có **danh tính, bằng chứng, trạng thái, tài sản và phép thử hồi quy** của riêng nó.

### 2.1. Đồ thị một-vấn-đề-nhiều-bằng-chứng

~~~mermaid
flowchart TD
    A["Canonical issue SEC-LAB-204"] --> R["Root cause: unsafe shared query builder"]
    A --> O1["Occurrence 1: Orders API /search"]
    A --> O2["Occurrence 2: Reports API /export"]
    A --> O3["Occurrence 3: Admin dashboard filter"]
    O1 --> S1["Semgrep raw alert #A"]
    O1 --> C1["CodeQL path #B"]
    O1 --> Z1["ZAP HTTP evidence #C"]
    O2 --> C2["CodeQL path #D"]
    O3 --> Z2["ZAP evidence #E"]
    O1 --> T1["Asset: orders in tenant A"]
    O2 --> T2["Asset: report export data"]
    O3 --> T3["Asset: admin dashboard"]
~~~

Giảm từ **năm raw alerts còn một canonical issue** không có nghĩa còn **một đường khai thác** hoặc **một tài sản**. Nếu sửa query builder nhưng quên endpoint export, kết luận fix có thể sai. Vì vậy số lượng issue là **thước đo công việc sửa**, còn số occurrence/path/asset là **thước đo phạm vi cần xác minh**.

### 2.2. Hai phép đếm phải cùng tồn tại

Ví dụ giả định:

~~~text
Raw alerts            : 12
Distinct observations : 10
Affected occurrences  : 6
Canonical issues      : 2
Unique assets         : 4
Verified vulnerable paths: 3
Paths requiring verification: 3
~~~

Tất cả con số trên là **dữ liệu giảng dạy**, không phải số liệu thực của repository. Báo cáo chỉ ghi “2 findings” mà bỏ **6 occurrences/4 assets/3 paths chưa xác minh** sẽ làm người đọc đánh giá sai phạm vi.

## 3. Nguyên tắc xác định điều gì thật sự trùng

### 3.1. Câu hỏi bắt buộc trước khi merge

1. **Có cùng nguyên nhân gốc không?** Một validation/authorization/escaping/crypto policy thiếu ở cùng component hay hai lỗi độc lập?
2. **Có cùng đơn vị khắc phục hợp lý không?** Một thay đổi chung được triển khai có giải quyết các đường liên quan không?
3. **Cùng phiên bản/build và điều kiện dùng không?** Một alert ở release cũ có thể đã sửa; một alert ở main branch mới có thể là regression.
4. **Các source, propagation, sink có quan hệ ra sao?** Khác source tới cùng sink, hay cùng CWE nhưng sink khác?
5. **Có tài sản/tenant/role khác không?** Phải giữ từng tác động và điều kiện, kể cả sau khi merge.
6. **Bằng chứng được xác minh tới mức nào?** Không lấy một occurrence confirmed để tự xác nhận tất cả occurrence còn lại.
7. **Ai là owner?** Nếu hai đội và hai bản triển khai độc lập, có cần tách issue để sửa/quản lý SLA?
8. **Sửa như thế nào để nghiệm thu được?** Có ma trận regression cho từng route/asset không?

Hai finding chỉ được xem là **duplicate đã xác nhận** khi có cơ sở rằng chúng đại diện **cùng vấn đề cần theo dõi**, và việc gộp **không bỏ sót trách nhiệm, đường tác động hoặc tiêu chí xác minh**.

### 3.2. Các dấu hiệu yếu không đủ để merge

| Dấu hiệu giống nhau | Vì sao chưa đủ? |
| --- | --- |
| Cùng **CWE-89** | Có thể là nhiều câu SQL độc lập tại nhiều service |
| Cùng **CWE-79** | Có thể là các template hoặc DOM sink khác nhau |
| Cùng rule ID Semgrep | Rule có thể match hàng trăm vị trí khác nhau |
| Cùng query ID CodeQL | Query định nghĩa loại điểm yếu, không chỉ một root cause |
| Cùng ZAP plugin ID | Plugin có thể phát hiện issue ở nhiều host/endpoint |
| Cùng file source | Một file có thể chứa nhiều sink, nhiều guard hoặc nhiều lỗi |
| Cùng dòng sau format | Line number có thể dịch chuyển hoặc tái sử dụng |
| Cùng URL path pattern | Method, tenant, role, payload và flow có thể khác |
| Cùng **HTTP 500/403/200** | Status có thể do nhiều nguyên nhân |
| Cùng CVSS score | Điểm đánh giá không định danh root cause |
| Cùng nội dung message/title | Tool dùng thông báo mẫu cho rất nhiều alert |
| Cùng hostname/IP | Một host chứa nhiều virtual host và application |

**Similarity gợi ý đưa vào cùng hàng đợi triage; nó không tự cấp quyền xóa hoặc đóng một cảnh báo.**

### 3.3. Khi nên gộp, khi nên tách

| Tình huống | Xử lý gợi ý | Điều phải lưu |
| --- | --- | --- |
| Semgrep và CodeQL đều báo cùng phép nối chuỗi ở một shared SQL builder | Có thể **gộp** sau review | Cả trace, query/rule ID và mọi caller |
| ZAP phát nhiều request cho cùng endpoint, cùng tham số và cùng lỗi đã xác minh | **Nhóm các observation** theo occurrence | Request samples, scope, biến thể input, role |
| Hai endpoint dùng cùng helper không an toàn | Có thể **một issue, nhiều occurrences** | Cả hai endpoint, tài sản và regression |
| Hai module dùng bản sao code không chung deployment/fix | Có thể **tách remediation issues**, liên kết root-cause pattern | Owner, module, release và từng patch |
| Hai cảnh báo SQLi ở hai sink độc lập | **Tách issue** dù cùng CWE | Source/sink và ảnh hưởng riêng |
| Một finding ở user route, một ở admin route cùng sink | Có thể gộp nếu cùng root cause, **giữ role/asset khác** | Guard, privilege, đường truy cập |
| Một cảnh báo FP do test fixture, một TP cùng rule ở production | **Không gộp disposition** | Bằng chứng FP/TP theo occurrence |
| Cùng CVE của một thư viện trong nhiều service | Có thể nhóm theo campaign/CVE, thường **tracking riêng từng service** | Version, deployment, reachability, owner |

## 4. Ba tầng gộp: chính xác, quan hệ và nguyên nhân

Không phải hệ thống nào cũng dùng một kiểu “dedup”:

| Tầng | Mục tiêu | Tiêu chí chính | Kết quả |
| --- | --- | --- | --- |
| **T1 — Exact repeat** | Loại alert lặp từ cùng công cụ/lần quét | Cùng source identity, scope và instance key ổn định | Một observation với nhiều lần xuất hiện |
| **T2 — Related evidence** | Nhóm bằng chứng khác công cụ hoặc gần nhau | Cùng endpoint, component, sink, loại lỗi | Một **candidate cluster**, chờ xác minh |
| **T3 — Root-cause merge** | Theo dõi một lỗi có chung remediation unit | Nguyên nhân gốc và cách sửa có cơ sở | Một canonical issue, nhiều occurrences |

~~~mermaid
flowchart TD
    A["Raw SAST/DAST alerts"] --> B["T1: exact repeat + history"]
    B --> C["T2: candidate clusters theo similarity"]
    C --> D{"Manual/verified root-cause check"}
    D -->|Cùng root cause và fix unit| E["T3: merge canonical issue"]
    D -->|Khác hoặc chưa đủ| F["Separate / related / pending"]
    E --> G["Giữ occurrences, traces, assets và test cases"]
    F --> G
~~~

**Một cluster để người triage xem không đồng nghĩa đã merge.** Đối với cảnh báo có hậu quả tiềm năng lớn, cần đặc biệt tránh tự động **T3 merge** chỉ dựa trên tương đồng tiêu đề hoặc URL.

### 4.1. Quy tắc phản ví dụ: quan hệ “giống” không nhất thiết bắc cầu

Giả sử:

- A và B cùng sink nhưng khác source.
- B và C cùng CWE nhưng khác sink.
- A và C thực ra khác root cause.

Nếu thuật toán gộp theo quy tắc “A giống B, B giống C → gộp cả A/B/C”, một chuỗi nối dài có thể nuốt **nhiều lỗ hổng độc lập** vào một ticket. Đó là vấn đề **bắc cầu giả** khi dùng clustering dựa trên ngưỡng similarity.

Để chuyển từ related cluster sang canonical issue, mỗi occurrence cần được so với **định nghĩa root cause của chính issue**; không chỉ dựa vào một cặp hàng xóm đã được gộp trước đó.

## 5. Source-to-sink: vì sao không được xóa đường đi sau merge?

Trong **SAST taint analysis**, một finding có thể chứa các bước:

~~~text
Source: GET /api/search?q=<input>
  -> SearchController.search(q)
  -> SearchService.normalize(q)
  -> QueryBuilder.whereCategory(q)
  -> JdbcTemplate.execute(sql)
Sink: SQL execution
~~~

Một occurrence khác:

~~~text
Source: POST /api/reports/export {filter: ...}
  -> ReportsController.export(filter)
  -> ReportService.compose(filter)
  -> QueryBuilder.whereCategory(filter)
  -> JdbcTemplate.execute(sql)
Sink: SQL execution
~~~

Hai đường có thể dùng **QueryBuilder** chung, nhưng khác **người gọi, quyền, dữ liệu và tài sản**. Nếu merge và chỉ giữ path thứ nhất, đội sửa có thể quên kiểm tra **export** hoặc thấy một endpoint đã sửa thì đóng issue trong khi endpoint khác vẫn reachable.

### 5.1. Tối thiểu phải lưu trên mỗi path

| Trường | Giải thích |
| --- | --- |
| **path_id** | Định danh ổn định trong issue |
| **source** | HTTP field, message, file input hoặc entry method |
| **propagation** | Các function/service/serializer qua đó dữ liệu đi |
| **sink** | API/hàm/DOM/query/redirect hoặc quyết định quyền |
| **guard/validator** | Kiểm tra hiện có, đường bypass và lý do guard đủ/chưa đủ |
| **code location** | Repository, commit, file, symbol, line range |
| **runtime endpoint** | Host/service, route, method, protocol, version |
| **identity context** | Role, subject, client, tenant test và scope |
| **affected asset** | Dataset/resource, owner, confidentiality class |
| **evidence/limit** | Tool trace, response, confidence, phần chưa xác minh |
| **test case** | Positive/negative và regression theo path |
| **status** | Confirmed, FP, needs verification, fixed verified... cho occurrence |

SAST đôi khi **không nối được đường qua database/queue hoặc các microservice**; trong trường hợp đó, lưu **source và sink ở mỗi ranh giới** cùng correlation ID/giả thuyết, ghi rõ phần chưa được chứng minh. Không tự lấp chỗ trống bằng một trace “đầy đủ” tưởng tượng.

### 5.2. Phân biệt đường trong mã và đường HTTP

Một điểm yếu có thể có:

- **Code path:** controller → service → repository.
- **Runtime route:** HTTP GET /api/orders/{id} hoặc GraphQL field.
- **Workflow path:** login → chọn tenant → truy cập object → export.
- **Deployment path:** gateway → service A → message bus → service B.

**Đường đi** trong tiêu đề bài không chỉ là chuỗi dòng code. Việc sửa cần biết **người gọi nào, cơ chế nào và tài sản nào** đã đi qua ranh giới tin cậy.

## 6. Tài sản bị ảnh hưởng: không gộp mất ranh giới tác động

**Asset** có thể là ứng dụng, dịch vụ, route, tenant, dataset, loại thông tin, tài khoản, chức năng nghiệp vụ hoặc cơ sở hạ tầng có owner. Một canonical issue có thể tác động nhiều asset với **mức severity khác nhau theo điều kiện**.

| Asset ID | Tài sản giả định | Exposure | Owner | Dữ liệu/hành động | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| AS-01 | Orders API /search | User authenticated | Orders team | Chỉ dữ liệu đơn của tenant A | Confirmed path |
| AS-02 | Reports API /export | Support operator | Reporting team | File tổng hợp nhiều đơn | Needs verification |
| AS-03 | Admin dashboard /filter | Admin lab | Internal tools | Dữ liệu giám sát nhạy cảm | Untested |
| AS-04 | Legacy worker service | Internal queue | Platform team | Batch records | Out of current scope |

Nếu gộp **AS-01/AS-02/AS-03** thành một issue, vẫn phải có **owner cho từng remediation/test**, và **AS-04** phải được ghi như phụ thuộc chưa được phép thử chứ không tự gắn confirmed.

### 6.1. Severity theo asset khác severity tổng

Giả sử lỗi đọc dữ liệu không kiểm soát:

- Endpoint public chỉ trả **metadata đã công khai**: tác động có thể thấp hơn.
- Endpoint support trả dữ liệu cá nhân của khách hàng: tác động có thể cao.
- Endpoint admin hỗ trợ xuất nhiều tenant: có thể có hậu quả lớn, nhưng chỉ được đánh giá khi **quyền/đường thực sự kiểm chứng hoặc được mô hình hóa đáng tin**.

Đừng lấy **trung bình severity** để giảm mức ưu tiên issue. Một cách báo cáo hữu ích là giữ **severity per occurrence/asset**, rồi trình bày **overall triage priority dựa trên trường hợp đáng quan tâm nhất được hỗ trợ bằng chứng**, có ghi giả định và người đánh giá. Nếu một asset chưa được xác minh, có thể ghi **provisional impact** thay vì tự gán đã confirmed.

### 6.2. Ràng buộc chủ sở hữu và SLA

Một thay đổi ở shared library có thể do **Platform team** thực hiện, còn API consumers do **Orders/Reporting teams** kiểm thử và deploy. Canonical issue cần **coordinating owner**, nhưng các asset vẫn có **responsible owner, due date, deployed version và acceptance criteria**.

Gộp không được xóa deadline riêng hoặc tạo một người chịu trách nhiệm “chung chung” trong khi một team chưa rollout. Nếu chính sách cần SLA riêng theo môi trường/tài sản, giữ các **SLA obligation** ở asset/occurrence và báo cáo sự quá hạn riêng.

## 7. Fingerprint: khóa tương quan không phải phán quyết bảo mật

**Fingerprint** là khóa giúp nhận ra một occurrence hoặc issue trong những lần quét khác nhau. Công cụ có thể cung cấp fingerprint, stable alert ID hoặc các thuộc tính giúp tính khóa. Nhưng một khóa dù trông “duy nhất” vẫn có thể bị **collision ngữ nghĩa**: hai tình huống khác root cause có cùng dữ liệu fingerprint; hoặc một tình huống bị đổi khóa sau refactor.

### 7.1. Nên có nhiều loại identity

| ID | Phạm vi | Công dụng |
| --- | --- | --- |
| **raw_alert_id** | Một alert của một scan | Truy vết kết quả nguyên bản |
| **observation_key** | Cùng rule/target/variant trong các lượt scan | Giảm lặp thuần túy |
| **occurrence_id** | Một path và tài sản cụ thể | Bảo toàn đường bị ảnh hưởng |
| **candidate_cluster_id** | Nhóm alert giống nhau chờ triage | Hỗ trợ review nhưng không tự close |
| **canonical_issue_id** | Một root cause/remediation unit đã xác minh | Ticket chính |
| **asset_id** | Một tài sản trong inventory có owner | Xác định phạm vi tác động |
| **regression_test_id** | Một phép kiểm tra riêng | Kiểm tra từng path/asset sau sửa |

Lưu các ID như **quan hệ**, không thay hết bằng một giá trị fingerprint duy nhất. Một **raw alert** có thể được tái gán sang canonical issue khác khi evidence thay đổi; **raw ID và audit history phải giữ nguyên**.

### 7.2. Các thành phần fingerprint cho SAST

| Thuộc tính | Có nên đưa vào? | Lý do |
| --- | --- | --- |
| Repo/project identity | Có | Cùng đường dẫn trong hai repo không phải một instance |
| Tool + rule/query ID | Có để nhận diện observation | Không đủ để gộp root cause |
| File path đã chuẩn hóa | Hữu ích | Path có thể đổi khi move/refactor |
| Function/symbol/semantic location | Rất hữu ích | Ít bị ảnh hưởng bởi thay đổi số dòng |
| Sink type và callsite | Rất hữu ích | Phân biệt các lỗi trong cùng file |
| Source/taint flow signature | Hữu ích khi có | Một sink nhận nhiều source khác nhau |
| Commit SHA | Lưu như phiên bản observation | Nếu nhét vào fingerprint ổn định sẽ thay mỗi commit |
| Line number | Metadata, không nên là identity duy nhất | Line dịch khi format |
| Severity và confidence | **Không dùng làm identity gốc** | Các nhãn có thể đổi mà issue không đổi |

Với **Semgrep**, các thuộc tính match và fingerprint cụ thể phụ thuộc loại scan/engine/format. Với **CodeQL**, **SARIF fingerprints/partialFingerprints**, query ID, locations và code flow có thể hỗ trợ tracking. Không tự tuyên bố một trường cụ thể luôn có hoặc ổn định ở mọi version.

### 7.3. Các thành phần fingerprint cho DAST

| Thuộc tính | Công dụng | Cạm bẫy |
| --- | --- | --- |
| App/service identity | Gắn đúng owner | Hostname có thể dùng chung gateway |
| Environment/deploy version | Phân biệt staging/prod và bản build | Không dùng làm bằng chứng cùng root cause |
| Protocol + method + route template | Tương quan operation | GET và POST cùng URL có thể khác kiểm soát |
| Parameter/field/message type | Phân biệt nguồn input | Query và body có policy khác |
| Rule/plugin ID | Nhận diện loại alert | Không định danh một instance |
| Auth role/tenant/client | Phân biệt quyền và asset | Không được loại khỏi evidence |
| Asset/resource type | Gắn tác động | Path ID khác nhau có thể là object khác quyền |
| Request/response marker đã redact | Lưu bằng chứng, không làm ID bền vững | Secret/token/ID ngẫu nhiên sẽ đổi |
| Redirect chain/workflow step | Phân biệt trạng thái business | Quên login/MFA dẫn tới kết luận sai |

**Không chuẩn hóa toàn bộ các ID số trong URL thành {id} rồi coi mọi request là một occurrence**. Ví dụ **/api/orders/101** của user A và **/api/orders/202** của tenant B có thể cùng route template nhưng kiểm tra **hai ranh giới phân quyền khác nhau**; route normalization chỉ giúp nhóm candidate, còn **asset và authorization context** phải được giữ.

## 8. Chuẩn hóa dữ liệu mà không làm mất ngữ nghĩa

### 8.1. Canonicalization và normalization có giới hạn

Một số chuẩn hóa hữu ích:

- Dùng **repository-relative path** và chuẩn separator để đối chiếu file giữa Windows/Linux.
- Với URL, tách **scheme/host/port/path/query**, không dùng so sánh substring.
- Ghi **route template** theo router thực thay vì suy từ regex tùy tiện.
- Ghi **method, content type, protocol, auth context** riêng.
- Với SQL/DOM, gắn loại **sink** và **symbol** thay vì chỉ dùng line number.
- Ghi **build/deployment, commit, tool version và thời điểm** như thuộc tính của occurrence.

Một số thao tác **không an toàn khi chuẩn hóa**:

| Thao tác | Vì sao có thể làm sai |
| --- | --- |
| Xóa tất cả query parameters | Tham số bị ảnh hưởng có thể là nguồn lỗ hổng |
| Gộp toàn bộ HTTP methods | GET/read và POST/write có tác động khác |
| Xóa tenant/role khỏi record | Mất bằng chứng crossing trust boundary |
| Xóa host vì cùng IP | Nhiều ứng dụng/vhost và owner khác nhau |
| Chỉ giữ một trong nhiều source→sink trace | Không biết hết caller/entry point phải sửa |
| Chỉ giữ finding severity cao nhất, xóa finding còn lại | Mất evidence và lịch sử scan |
| Dùng dòng code như khóa duy nhất | Refactor làm alert “mới” giả hoặc gộp sai |
| Tự xóa credential để “ổn định URL” sau khi đã log nó | Secret đã xuất hiện ở pipeline trước đó; cần ngăn ghi từ đầu |

### 8.2. Ví dụ route pattern giống nhau, quyền khác nhau

~~~text
Request A:
  GET /api/orders/101
  actor=user-a-lab, tenant=A
  order=101, owner=user-a-lab
  expected=ALLOW

Request B:
  GET /api/orders/101
  actor=user-b-lab, tenant=A
  order=101, owner=user-a-lab
  expected=DENY unless shared

Request C:
  GET /api/orders/202
  actor=user-c-lab, tenant=B
  order=202, owner=user-c-lab
  expected=ALLOW
~~~

Ba request có thể cùng **GET /api/orders/{id}**, nhưng **B** là phép thử BOLA, còn A/C là positive controls khác. Nếu dashboard chỉ giữ “GET /api/orders/{id} → 200”, không còn dữ kiện để kết luận quyền đã đúng hay sai.

## 9. Định nghĩa điều kiện merge bằng root-cause contract

Trước khi gộp nhiều occurrences vào một issue, người triage nên viết một **root-cause contract**:

~~~text
Canonical issue: SEC-LAB-204
Root cause:
  Shared QueryBuilder.whereCategory concatenates caller-controlled
  category values into SQL syntax.

Affected code location:
  module shared-query, function whereCategory, build abc123.

Known callers:
  Orders search, Reports export, Admin filter.

Required fix:
  Refactor builder to use bind parameters for values
  and an explicit allowlist for structural identifiers.

Acceptance:
  All recorded caller paths reject unsafe structure
  and valid searches/exports still work.
~~~

Khi có alert mới, hỏi: **nó có phụ thuộc vào đúng QueryBuilder.whereCategory không, và cùng bản sửa có giải quyết được không?** Nếu không chắc, link vào **candidate cluster**, không tự đánh dấu duplicate.

### 9.1. Khi một remediation unit không đủ

Một lỗ hổng có thể cần nhiều patch:

- Shared library được sửa.
- Hai service cập nhật dependency và **deploy** version mới.
- Một service còn có local bypass cần sửa riêng.
- Một endpoint vẫn nhận input ở một sink khác.

Có thể giữ một **parent issue/campaign** với các **child remediation tasks**, hoặc tách **canonical issues riêng theo root cause thực**, liên kết chúng. Quy tắc chọn phụ thuộc owner, release process và SLA; **không được đóng parent khi bất kỳ asset bắt buộc nào chưa được kiểm tra/rollout**.

### 9.2. Merge chỉ là thay đổi quan hệ, không phải xóa dữ liệu

Một thao tác merge tốt phải:

1. Ghi **source issue ID**, **target canonical issue ID** và người phê duyệt.
2. Giữ toàn bộ raw alert IDs và scan history.
3. Giữ tất cả occurrences, paths, assets, roles, methods, tenant và tests.
4. Hợp nhất comment/evidence theo **timestamp**, không ghi đè metadata gốc.
5. Không tự ghi **CONFIRMED** cho occurrence đang **NEEDS_VERIFICATION**.
6. Giữ owner và due date riêng của tài sản nếu khác nhau.
7. Cập nhật các liên kết ticket/PR/report đến canonical issue.
8. Có khả năng **unmerge/split** và lưu bản ghi audit.

## 10. Đọc finding từ Semgrep, CodeQL và ZAP để tương quan

### 10.1. Semgrep: match và đường taint có ý nghĩa riêng

Một raw finding Semgrep có thể mô tả:

~~~text
tool: Semgrep
rule_id: training.java.raw-query-review
file: src/main/java/lab/QueryBuilder.java
line: 88
message: Request-derived data used in query construction
severity: WARNING
scan_commit: abc123
~~~

**WARNING là metadata rule**, không tự có nghĩa “Medium business risk”. Một rule pattern có thể chỉ khớp một hàm, còn rule taint có thể đưa trace source→sink tùy engine/cấu hình. Không gộp mọi finding của **training.java.raw-query-review**; mỗi callsite/path cần occurrence riêng cho tới khi root cause được kiểm chứng.

### 10.2. CodeQL: query, location và code flow

CodeQL có thể đưa ra path:

~~~text
rule/query: java/example-sql-injection
source: ReportsController.export(filter)
propagation: ReportService.compose(filter)
sink: QueryBuilder.whereCategory(filter)
location: QueryBuilder.java:88
commit: abc123
~~~

Nếu Semgrep thấy chính **line 88** còn CodeQL cho path **ReportsController → QueryBuilder**, đây là **bằng chứng liên quan**. Nhưng path từ **OrdersController** cũng có thể tồn tại và cần lưu riêng, vì role và asset khác. Query precision/metadata không thay thế tình trạng xác minh của team.

### 10.3. ZAP: HTTP evidence có thể xác minh caller

ZAP có thể quan sát:

~~~text
alert_plugin: training-example-id
request: GET /api/orders/search?q=<lab-input>
response: HTTP 500 with sanitized error marker
context: orders-user-lab, tenant A
environment: staging build abc123
~~~

**HTTP 500 không tự chứng minh SQL injection**; có thể là validation exception khác. Một CodeQL path và ZAP response cùng endpoint **chưa đủ để gộp thành confirmed root cause** nếu chưa chứng minh behavior do cùng sink. DAST cần **đối chứng và thông tin code/log đã được phép xem**, không chạy khai thác dữ liệu thật.

### 10.4. SAST và DAST có thể ở bản build khác nhau

~~~text
Semgrep build commit:  abc123
CodeQL build commit:   abc123
ZAP staging image:     build-previous-xyz
~~~

Nếu code đã sửa ở **abc123** nhưng staging còn **xyz**, DAST có thể vẫn thấy lỗi cũ. Không đếm cảnh báo này là regression trên code mới khi chưa xác minh **image digest/deploy version**. Ngược lại, đừng đóng vấn đề runtime chỉ vì patch đã merge mà chưa được deploy.

## 11. Ma trận tương quan: điều gì khớp, điều gì còn thiếu

| Quan sát A | Quan sát B | Quan hệ khả dĩ | Chứng cứ bổ sung |
| --- | --- | --- | --- |
| Semgrep match QueryBuilder.java:88 | CodeQL trace tới QueryBuilder.java:88 | Có thể cùng sink/root cause | Mở code, xem exact expression và build |
| CodeQL trace từ Orders API | CodeQL trace từ Reports API | Chung helper nhưng khác entry/asset | Kiểm tra helper/version, ownership, cả hai paths |
| ZAP SQLi heuristic ở Orders search | CodeQL trace từ Orders search | Có thể cùng issue | Positive/negative fixture, response/log correlation |
| ZAP 2 alerts cùng URL/parameter trên hai scan | Cùng plugin/rule và điều kiện | Exact repeat candidate | So build, identity, request marker và rule version |
| ZAP báo XSS ở comment UI | Semgrep báo innerHTML ở admin UI | Có thể là cùng stored input | Chứng minh dữ liệu đi qua storage và đúng renderer |
| ZAP báo 403 ở endpoint A | CodeQL báo missing object guard ở A | Có thể không cùng lỗi | Xem role, fixture, 403 xảy ra trước/lúc object check |
| Hai findings cùng CWE trên hai services | Không có shared component | Chỉ related weakness class | Tách issues/owner để sửa |
| Hai alerts có severity High | Không có bằng chứng path | Không đủ merge | Tìm root cause và asset |

**CWE và severity hữu ích để lọc hàng đợi, không phải khóa định danh root cause.**

## 12. Schema đề xuất: canonical issue, occurrences và assets

Ví dụ YAML **chỉ là mô hình dữ liệu giảng dạy**, không phải định dạng xuất chính thức của Semgrep, CodeQL, ZAP hay schema của kho nội bộ:

~~~yaml
canonical_issue:
  id: SEC-LAB-204
  title: Unsafe SQL query construction in shared QueryBuilder
  root_cause:
    component: shared-query
    symbol: QueryBuilder.whereCategory
    confirmed: true
    description: Caller-controlled value enters SQL syntax
  coordination:
    owner: platform-lab
    status: REMEDIATION_IN_PROGRESS
    overall_priority: HIGH_PROVISIONAL
  occurrences:
    - id: OCC-001
      entrypoint: GET /api/orders/search
      service: orders-api-lab
      code_path_id: PATH-ORDERS-01
      asset_ids: [AS-ORDERS-A]
      verification: CONFIRMED
      test_ids: [REG-ORDERS-01, REG-ORDERS-02]
    - id: OCC-002
      entrypoint: POST /api/reports/export
      service: reports-api-lab
      code_path_id: PATH-REPORTS-01
      asset_ids: [AS-REPORTS]
      verification: NEEDS_VERIFICATION
      test_ids: [REG-REPORTS-01]
  raw_observations:
    - id: RAW-SEMGREP-008
      occurrence_id: OCC-001
    - id: RAW-CODEQL-010
      occurrence_id: OCC-001
    - id: RAW-CODEQL-011
      occurrence_id: OCC-002
    - id: RAW-ZAP-003
      occurrence_id: OCC-001
  affected_assets:
    - id: AS-ORDERS-A
      owner: orders-lab
      classification: synthetic-order-data
      risk_assessment: HIGH_IN_TEST_SCOPE
    - id: AS-REPORTS
      owner: reporting-lab
      classification: synthetic-report-export
      risk_assessment: NOT_YET_VERIFIED
  audit:
    merged_by: appsec-lab-reviewer
    merge_reason: Same reviewed builder and patch unit
    merge_time: recorded-by-workflow
~~~

Trường **confirmed: true** cho root cause được đánh giá từ phần có bằng chứng **OCC-001**, không có nghĩa **OCC-002** đã được xác minh; vì vậy occurrence vẫn giữ **NEEDS_VERIFICATION**. Tương tự, **overall_priority** là mức sắp thứ tự cần owner đánh giá, không thay thế risk assessment từng asset.

### 12.1. Trường bắt buộc để bảo toàn lineage

Ngoài schema tóm tắt, hệ thống thật nên lưu:

| Đối tượng | Trường quan trọng |
| --- | --- |
| Raw observation | Tool, rule, scan ID, timestamp, original severity/confidence, raw evidence reference |
| Path | source, propagation, sink, guard, code location, commit, limitations |
| Runtime observation | URL, method, sanitized request/response, auth identity, role, tenant, workflow state |
| Asset | Stable asset ID, service, owner, classification, exposure, environment |
| Occurrence | Root-cause link, path IDs, asset IDs, verification state, test coverage |
| Canonical issue | Root-cause contract, coordinating owner, remediation plan, overall priority |
| Audit | Old/new canonical link, actor, reason, time, evidence and rollback pointer |

**Bản chứng cứ nguyên bản có thể chứa secret**, nên chỉ lưu trong hệ thống bảo mật có quyền phù hợp; dashboard phổ thông nên hiển thị bản **redacted**, không sao chép Authorization header, session cookie, key hoặc PII.

## 13. Thuật toán tương quan: tự động đề xuất, xác minh trước khi gộp

Một pipeline có thể giúp giảm việc lặp thủ công, nhưng nên tách **dedup kỹ thuật chính xác** khỏi **quyết định tương đương nguyên nhân gốc**.

### 13.1. Các bước đề xuất

~~~mermaid
flowchart TD
    A["Nhập raw alerts và metadata scan"] --> B["Validate schema, scan health, scope"]
    B --> C["Lưu immutable raw observation và redacted evidence"]
    C --> D["Tạo observation key và nhận diện exact repeats"]
    D --> E["Sinh candidate clusters: code sink / endpoint / component"]
    E --> F["Triage: root cause, guard, asset, deployment, owner"]
    F --> G{"Cùng root cause và remediation?"}
    G -->|Có chứng cứ| H["Merge link vào canonical issue"]
    G -->|Không| I["Issue riêng hoặc related-link"]
    G -->|Chưa đủ| J["Pending relation, giữ occurrences"]
    H --> K["Cập nhật path/assets/tests/owner/priority"]
    I --> K
    J --> K
    K --> L["Audit, report và CI/CD gates"]
~~~

**Nguyên tắc:** một raw alert không biến mất vì việc correlation. Chỉ có **quan hệ trỏ tới một issue chuẩn** và cách dashboard nhóm hiển thị thay đổi.

### 13.2. Pseudocode tách hai tầng

~~~python
# MÃ GIẢ CHO QUY TRÌNH, không phải script chạy trên repository.

def ingest(alert, scan_context):
    validate_scan_context(scan_context)
    raw_id = store_immutable_raw_observation(
        redact(alert), scan_context
    )
    key = compute_observation_key(alert, scan_context)
    occurrence = get_or_create_occurrence(key, alert, scan_context)
    link_raw_to_occurrence(raw_id, occurrence.id)

    candidates = find_related_canonical_issues(
        component=alert.component,
        sink=alert.sink,
        route=alert.route,
        weakness_category=alert.category,
    )

    # Candidate chỉ để reviewer xem, không tự merge theo CWE/rule.
    queue_review(occurrence.id, candidates)
    return occurrence.id

def approve_merge(occurrence_id, canonical_id, reviewer, evidence):
    issue = load_canonical_issue(canonical_id)
    occ = load_occurrence(occurrence_id)

    assert reviewer_is_authorized(reviewer)
    assert evidence.supports_same_root_cause(occ, issue)
    assert evidence.supports_shared_remediation_unit(occ, issue)
    assert paths_and_assets_are_preserved(occ, issue)

    record_audit_before_change(occ, issue, reviewer, evidence)
    link_occurrence_to_canonical(occ, issue)
    recalculate_coverage_and_owner_obligations(issue)
~~~

**Không được coi đây là code thực thi**: các hàm mô tả trách nhiệm, chưa định nghĩa database/authorization. Nếu công cụ dùng **machine learning hoặc similarity score**, đầu ra vẫn là **candidate**; quyết định merge security findings cần quy tắc và audit, đặc biệt khi thay đổi trạng thái SLA và ownership.

### 13.3. Exact repeat nên ổn định nhưng không “xóa lịch sử”

Giả sử một Semgrep rule báo cùng callsite trên ba PR:

~~~text
PR-1: RAW-001 -> OCC-001
PR-2: RAW-013 -> OCC-001
PR-3: RAW-027 -> OCC-001
~~~

Nếu code không đổi về mặt rủi ro, chúng có thể là **cùng occurrence lặp theo thời gian**, nhưng phải giữ **first seen, last seen, scan run, rule version, build**. Nếu PR-3 sửa logic sang code an toàn và scanner vẫn báo, occurrence có thể chuyển sang **FP trong build mới** hoặc cần so sánh; không được mặc nhiên kế thừa tình trạng confirmed của build cũ cho mọi commit tương lai.

### 13.4. Fingerprint “đổi” sau refactor

Một lần refactor di chuyển **QueryBuilder.java:88** sang **QueryService.java:130** có thể khiến tool tạo fingerprint mới dù root cause còn. Để xử lý:

- So **symbol identity**, callsite/taint path và commit history khi có quyền.
- Xem thay đổi code và hành vi thực, không chỉ file line.
- Nếu cùng root cause, thêm một **alias/lineage** vào occurrence/canonical issue.
- Nếu refactor đã sửa root cause nhưng sinh vấn đề khác, **tạo issue riêng**, không nối chỉ vì tên helper giống.
- Không xóa lịch sử của issue cũ để thống kê “0 new findings” giả.

## 14. Giới hạn của so khớp hash và similarity

### 14.1. Một hash tốt vẫn có thể biểu diễn khóa sai

Ví dụ:

~~~text
hash(rule_id + file_path + line_number)
~~~

Hash đó ổn định chỉ khi **rule/path/line không thay đổi**. Một dòng thêm phía trên làm khác khóa; một file có **hai nguồn input tới cùng sink** có thể bị gộp vì cùng line; cùng file path trong hai repo cũng dễ lẫn nếu thiếu project ID. Tính chất chống va chạm của hàm hash **không khắc phục lựa chọn thành phần khóa sai**.

### 14.2. Quy tắc thiết kế fingerprint thực tế

1. Quy định **version của fingerprint algorithm** và lưu dữ liệu gốc để tái tính.
2. Dùng **asset/project/service identity** trước khi rút ngắn ngữ cảnh.
3. Tạo **observation key** khác **root-cause identity**.
4. Giữ **semantic code location** khi có; fallback theo path/line với mức tin cậy thấp hơn.
5. Với DAST, không bỏ **method, parameter, protocol, tenant context**.
6. Không cho **severity/risk confidence** tự thay đổi identity.
7. Khi phát hiện collision hoặc đổi key, có chức năng **relink/split**.
8. Kiểm tra thuật toán với các fixture **positive/negative** và regression qua refactor.

### 14.3. Khi similarity score cao vẫn phải tách

Hai endpoints đều dùng **CWE-79** và một frontend framework:

~~~text
Occurrence A:
  user profile → React component dangerouslySetInnerHTML

Occurrence B:
  admin report template → server-side raw HTML renderer
~~~

Tên CWE, mô tả XSS, thậm chí component UI có thể rất giống; nhưng nếu cần **hai bản sửa và hai owner**, chúng nên là **hai canonical issues** hoặc hai child issues tách nhiệm vụ, không merge tự động. Có thể liên kết “same vulnerability class” để phục vụ campaign/tuning rule.

## 15. Triage trạng thái từng occurrence

Một canonical issue có thể chứa:

| Occurrence | Source/sink/asset | Verification | Remediation |
| --- | --- | --- | --- |
| OCC-001 | Orders search, query builder, orders data | **CONFIRMED** | Fix staged |
| OCC-002 | Reports export, query builder, report dataset | **NEEDS_VERIFICATION** | Pending reviewer |
| OCC-003 | Admin filter, query builder, admin UI | **BLOCKED** vì chưa có account test | Pending access |
| OCC-004 | Old test fixture, không deploy | **FALSE_POSITIVE** cho production hypothesis | No product fix |

Không được ghi mọi occurrence **CONFIRMED** chỉ vì OCC-001 đã được xác minh. Nếu OCC-004 là FP, nó có thể **liên quan về pattern** nhưng không tự là một asset bị ảnh hưởng thật. Chọn cách hiển thị:

~~~text
Canonical issue SEC-LAB-204:
  Root cause: confirmed in shared library
  Affected paths confirmed: 1
  Related paths requiring verification: 1
  Blocked paths: 1
  Not affected / FP observations: 1
  Overall remediation status: IN_PROGRESS
~~~

### 15.1. Duplicate không phải verification status thay cho TP/FP

Một raw alert có thể là:

~~~text
Relation: DUPLICATE_OF SEC-LAB-204
Original finding hypothesis: Possible SQL injection
Verification of OCC-002: NEEDS_VERIFICATION
Remediation: Pending deployment
~~~

**DUPLICATE_OF** mô tả quan hệ quản lý, không nói giả thuyết là thật hay sai. Nếu issue tracker có một trường status duy nhất, cần thiết kế **label/association riêng** để không mất trạng thái xác minh khi chuyển thành duplicate.

### 15.2. Gộp finding FP vào issue TP có rủi ro gì?

Nếu một rule báo SQLi ở **test helper dùng query binding an toàn**, còn CodeQL báo SQLi thật ở **shared builder**, gộp hai alert vào cùng issue mà không phân biệt occurrence có thể khiến người đọc:

- Tưởng test helper cũng có lỗ hổng.
- Đếm số asset bị ảnh hưởng cao hơn thực tế.
- Tưởng bản sửa phải thay cả code test không liên quan.
- Bỏ qua cơ hội **tune rule** cho cảnh báo sai.

Tốt hơn: giữ **FP observation với rationale** và liên kết dưới dạng **related finding**, hoặc occurrence với tình trạng rõ ràng nếu schema hỗ trợ; không đưa FP vào danh sách confirmed affected assets.

## 16. Chuyển trạng thái, merge và split phải có audit

### 16.1. Vòng đời một issue có liên kết occurrence

~~~mermaid
flowchart LR
    A["NEW observations"] --> B["Candidate correlation"]
    B --> C["Reviewer approves root-cause merge"]
    C --> D["Canonical issue + linked occurrences"]
    D --> E["Remediation và regression theo asset"]
    E --> F{"Tất cả required paths verified?"}
    F -->|Chưa| G["Keep open / partial rollout"]
    F -->|Có| H["FIX_VERIFIED / close theo policy"]
    D --> I["New evidence invalidates merge"]
    I --> J["SPLIT / RELINK + audit"]
    J --> B
~~~

### 16.2. Khi phải split

Các nguyên nhân:

- Tìm thấy **sink độc lập** mà shared patch không sửa.
- Một occurrence là **FP** khác với các path confirmed.
- Ownership/triển khai tách thành **service releases không đồng bộ**.
- Thay đổi code khiến hai branch có **root cause khác nhau**.
- Sự khác biệt auth/tenant cho thấy **hai kiểm soát độc lập**.
- Một path đã fixed verified, path khác vẫn có thể khai thác bằng cơ chế khác.

**Split không xóa lịch sử merge**. Cần giữ mapping **old canonical → new canonicals**, quyết định reviewer và tình trạng test/asset chuyển đi.

### 16.3. Mẫu audit event

~~~json
{
  "eventType": "FINDING_RELATION_CHANGED",
  "when": "2026-12-07T10:00:00Z",
  "actor": "appsec-lab-reviewer",
  "observationIds": ["RAW-008", "RAW-011"],
  "oldCanonicalIssue": "SEC-LAB-204",
  "newCanonicalIssue": "SEC-LAB-219",
  "reason": "Different sink and independent remediation",
  "pathIds": ["PATH-REPORTS-02"],
  "assetIds": ["AS-REPORTS"],
  "reviewEvidence": "redacted-internal-evidence-reference"
}
~~~

Đây là **record minh họa**, không phải event schema tiêu chuẩn hay một thao tác đã xảy ra. Timestamp và actor chỉ là ví dụ. Trong hệ thống thật cần kiểm soát quyền **merge/split**, audit bất biến theo policy, và ngăn merge race khi nhiều người triage đồng thời.

## 17. Quy trình nghiệp vụ: từ nhận alert đến close

### 17.1. Một workflow thực tế

1. **Ingest:** thu raw results và kiểm tra công cụ chạy thành công trên đúng build/scope.
2. **Normalize:** trích tool ID, fingerprint, code location/HTTP context, assets, evidence đã redact.
3. **Group exact repeats:** link những bản lặp của cùng observation, giữ các scan runs.
4. **Generate candidate clusters:** theo component, sink, endpoint, rule class, không tự merge.
5. **Triage root cause:** review source/guard/deployment và thực hiện test lab có đối chứng.
6. **Approve merge:** ghi root-cause contract và remediation unit, quyền reviewer, audit.
7. **Preserve occurrences:** lưu source→sink, assets, roles, tenants, endpoint/build và trạng thái riêng.
8. **Prioritize:** xét severity theo asset, exposure, confidence, business owner và chính sách SLA.
9. **Assign owners:** một coordinating owner và responsible owner của từng deployable asset.
10. **Remediate:** code/config change, update dependencies, deploy từng service theo kế hoạch.
11. **Regression:** xác minh từng occurrence và path trong môi trường được phép.
12. **Close/reopen:** chỉ đóng khi điều kiện cần đạt; reopen/split nếu evidence mới xuất hiện.

### 17.2. Tiêu chí nghiệm thu khi close

| Tiêu chí | Ý nghĩa |
| --- | --- |
| Root cause được sửa | Code/config đã thay đổi đúng điểm yếu |
| Build được triển khai | Version chứa fix thực sự chạy ở tài sản cần xử lý |
| Mọi **confirmed occurrence** có regression pass | Không bỏ quên endpoint/role/tenant |
| Occurrence **needs verification** được xử lý theo policy | Không im lặng coi là fixed |
| Assets thuộc phạm vi remediation đã được kiểm | Owner xác nhận đủ dữ liệu/đường chịu ảnh hưởng |
| Suppression/risk acceptance hợp lệ | Có lý do, owner, thời hạn nếu còn rủi ro |
| New alerts được so với existing root cause | Không bỏ sót regression hoặc issue mới |
| DAST data cleanup được kiểm chứng | Không còn test payload gây tác động trong môi trường lab |
| Audit và report đủ | Có thể truy vết từ issue đến raw findings và từng path |

**“Shared library fix merged” không tự là “all consumers fixed.”** Nếu service B chưa nâng phiên bản dependency hoặc chưa được deploy, issue nên còn open hoặc có child issue/obligation chưa hoàn thành.

## 18. Case study A — Một root cause SQLi, ba đường vào, ba tài sản

### 18.1. Bối cảnh lab

Một repository giả định có một **shared SQL query builder** và ba caller:

~~~text
Service orders-api-lab:
  GET /lab/orders/search?q=...
  Actor: user-a-lab
  Asset: synthetic orders of tenant A

Service reporting-api-lab:
  POST /lab/reports/export
  Actor: support-operator-lab
  Asset: synthetic report archive

Service admin-api-lab:
  GET /lab/admin/filter?q=...
  Actor: admin-lab
  Asset: synthetic moderation/report metadata

Shared code:
  QueryBuilder.whereCategory(input)
~~~

**Giới hạn an toàn:** cả ba endpoint chỉ tồn tại trong mô hình lab; không thử data thật, không tạo báo cáo gửi người nhận thật hoặc query một DB ngoài quyền.

### 18.2. Các alert được nhận

| Raw ID | Tool | Observation | Status lúc nhận |
| --- | --- | --- | --- |
| RAW-001 | Semgrep | Ghép chuỗi SQL ở QueryBuilder.java:88 | New |
| RAW-002 | CodeQL | OrdersController → QueryBuilder.java:88 | New |
| RAW-003 | CodeQL | ReportingController → QueryBuilder.java:88 | New |
| RAW-004 | CodeQL | AdminController → QueryBuilder.java:88 | New |
| RAW-005 | ZAP | Search route trả lỗi SQL heuristic | New |
| RAW-006 | ZAP | Reports export trả lỗi HTTP 500 | New |

**RAW-005/006 chưa chứng minh SQL injection** vì có thể do validation hoặc một lỗi nghiệp vụ khác. **RAW-002/003/004** cho ba call paths tới cùng sink theo mô hình phân tích. **RAW-001** chỉ match sink/source pattern, chưa diễn giải mọi context.

### 18.3. Tạo canonical issue mà không làm biến mất path

Sau code review, nhóm xác định **QueryBuilder.whereCategory** không dùng bind parameter cho input value ở bản build lab. Kế hoạch:

~~~text
SEC-LAB-SQL-01 (canonical issue)
Root cause:
  Shared QueryBuilder concatenates untrusted value into SQL syntax.

Occurrences:
  OCC-ORDERS:
    path: OrdersController -> SearchService -> QueryBuilder
    asset: AS-ORDERS
    status: CONFIRMED after controlled lab test

  OCC-REPORTS:
    path: ReportsController -> ExportService -> QueryBuilder
    asset: AS-REPORTS
    status: NEEDS_VERIFICATION

  OCC-ADMIN:
    path: AdminController -> FilterService -> QueryBuilder
    asset: AS-ADMIN
    status: UNTESTED (admin lab account pending)
~~~

Một issue có thể được **xếp ưu tiên High** từ OCC-ORDERS với bối cảnh rủi ro đã kiểm, nhưng **không tự khẳng định** Reports/Admin đã bị khai thác. Các nhóm vẫn phải chuẩn bị **regression theo từng caller**.

### 18.4. Khắc phục và kiểm tra lại

~~~java
// Ví dụ an toàn hơn cho giá trị trong câu SQL:
String sql = "SELECT id FROM orders WHERE category = ?";
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, category);
    return stmt.executeQuery();
}
~~~

Phải xem **binding trong shared helper thực**, chứ không sửa một query test trong controller. Nếu một caller dùng **ORDER BY column** do user kiểm soát, cần **allowlist identifier** riêng; đó có thể là **root cause khác** dù cùng QueryBuilder.

| Path | Positive regression | Negative/security regression | Trách nhiệm |
| --- | --- | --- | --- |
| Orders search | Query category hợp lệ trả data fixture đúng | Input không được đổi cấu trúc SQL | Orders team |
| Reports export | Export test đúng dữ liệu được phép | Filter không tạo query syntax ngoài policy; không gửi file ra ngoài | Reporting team |
| Admin filter | Admin lab lọc đúng role/tenant | Không đi qua query execution sai; các role khác bị từ chối | Admin tools |

**Không đóng SEC-LAB-SQL-01** nếu chỉ Orders service triển khai bản sửa, Reports vẫn dùng thư viện cũ. Có thể ghi **partial remediation** và child task riêng.

## 19. Case study B — Cùng rule ZAP nhưng khác lỗi và tài sản

### 19.1. Hai route có cùng plugin ID

~~~text
ZAP alert #1:
  plugin_id: example-open-redirect
  URL: /login?next=...
  role: anonymous -> user-lab
  destination: receiver lab ngoài allowlist app
  policy: chỉ route nội bộ sau login

ZAP alert #2:
  plugin_id: example-open-redirect
  URL: /partner?partnerId=docs
  role: authenticated
  destination: registered partner docs
  policy: partner đã được duyệt
~~~

Hai alert có thể cùng plugin ID, hostname và risk level, nhưng:

- **#1** có thể là **confirmed open redirect** nếu input làm thay đổi host ngoài policy và có browser evidence trong lab.
- **#2** có thể **không phải lỗ hổng** vì chuyển đến partner có đăng ký là chức năng mong đợi.

Nếu gộp bằng **plugin ID + hostname**, dashboard có thể:

1. Gán cả hai là **CONFIRMED**, phóng đại số lỗi.
2. Gán cả hai là **FP**, che mất open redirect sau login.
3. Gửi một bản sửa sai cho team đối tác.

**Xử lý đúng:** đặt vào candidate cluster “redirect behavior”, sau triage giữ **canonical issue cho login redirect**; alert partner được đóng FP/theo expected behavior với bằng chứng policy riêng. Hai finding vẫn giữ raw IDs và request/response đã redact.

### 19.2. Tách route khỏi asset

Cùng một URL có thể phục vụ nhiều tenant:

~~~text
GET /lab/continue?page=help
  tenant A: chỉ route nội bộ, có host app-A
  tenant B: có đăng ký host help-B được phê duyệt
~~~

Nếu policy tenant khác nhau, việc “giống route” chưa đủ để merge remediation. Cần ghi **tenant configuration, host allowlist, role, build và expected destination**; không cố dùng một kết luận cho mọi tenant.

## 20. Case study C — BOLA cùng endpoint, nhiều object và role

### 20.1. Ma trận kiểm tra quyền

Giả sử:

~~~text
User A, tenant A -> order A1
User B, tenant A -> order B1
User C, tenant B -> order C1
Admin D, tenant A -> quyền admin có giới hạn
API: GET /lab/orders/{id}
~~~

Các phép thử:

| Test | Actor | Object | Expected | Dấu hiệu nếu sai |
| --- | --- | --- | --- | --- |
| T1 | User A | A1 | Allow | Positive control |
| T2 | User B | A1 | Deny nếu không chia sẻ | BOLA cùng tenant |
| T3 | User C | A1 | Deny | BOLA xuyên tenant |
| T4 | Admin D | A1 | Theo quyền admin đã định | Chưa chắc lỗi nếu policy cho phép |
| T5 | User B | B1 | Allow | Positive control khác |

Nếu T2 và T3 đều trả dữ liệu riêng của A1 trái policy, có thể là cùng root cause **loadById không ràng buộc owner/tenant**. Nhưng sự khác nhau **cross-user** và **cross-tenant** phải được lưu như hai occurrences/test cases; severity, impact và owner vẫn có thể khác.

### 20.2. Không dùng status để gộp máy móc

Hai request cùng trả **200** có thể là:

- Một body trả **order A1 thật** trái quyền.
- Một body trả **error object** nhưng dùng 200 theo hợp đồng.
- Một body trả **public summary** mà ai cũng được xem.
- Một response đến từ **cache** hoặc **mock**.

Chỉ merge vào confirmed BOLA khi có **evidence về data/side effect** và đúng **actor/object policy**. Nếu user B có quyền share order A1, T2 không phải violation; không lấy T3 để “chứng minh” T2.

### 20.3. Một patch, nhiều assertions

Một fix ví dụ ở service:

~~~java
public OrderView getOrder(String id, Principal principal) {
    Order order = repository.findById(id)
        .orElseThrow(() -> new NotFoundException("order"));
    authorizationPolicy.assertCanRead(principal, order);
    return mapper.toView(order);
}
~~~

Đây là **mã minh họa**, không tự bảo đảm đúng cho mọi hệ thống; phải xác minh **assertCanRead** xét user/tenant/share/role, route khác không bỏ guard, và tránh time-of-check/time-of-use nếu operation có side effect. Sau sửa, test **T1–T5** chứ không chỉ một lần GET đã trả 403.

## 21. Case study D — Một CVE thư viện trên nhiều service

Một lỗ hổng thư viện đã có CVE xuất hiện trong nhiều image:

~~~text
service-a image v1: dependency vulnerable version X
service-b image v2: dependency vulnerable version X
service-c image v1: dependency patched version Y
~~~

Các findings có thể cùng **CVE**, nhưng:

- **service-a** expose API internet-facing.
- **service-b** là worker nội bộ với input từ queue.
- **service-c** có thể là **false positive** nếu scanner đọc manifest cũ, image deployed đã patched.

**CVE không định danh một lần triển khai.** Nhóm có thể tạo một **vulnerability campaign** tổng hợp theo CVE, nhưng các **service occurrences** cần có image digest, dependency version, exposure, reachability, owner, patch/deploy và mức ưu tiên riêng.

### 21.1. Tách campaign khỏi remediation issue

~~~mermaid
flowchart TD
    V["Campaign: CVE-EXAMPLE"] --> A["Service A remediation issue"]
    V --> B["Service B remediation issue"]
    V --> C["Service C evidence review"]
    A --> AA["Asset A: external API"]
    B --> BB["Asset B: internal worker"]
    C --> CC["Asset C: patched image verification"]
~~~

Mẫu này tránh **đóng toàn bộ campaign** khi chỉ service A nâng dependency, hoặc **gán severity đồng loạt** không xét cách mỗi service sử dụng thư viện. Nếu tất cả service dùng chung base image và cùng một rollout, có thể chọn một canonical parent với child deployment tasks; các nghĩa vụ từng service vẫn phải hiển thị.

## 22. Case study E — Stored XSS và đường dữ liệu qua nhiều service

Một nội dung từ user có thể đi:

~~~text
POST /lab/comments
  -> comments-db
  -> outbox event
  -> search index
  -> moderator web dashboard
  -> HTML template / DOM renderer
~~~

Các cảnh báo:

| Source | Alert | Đường quan sát |
| --- | --- | --- |
| Semgrep backend | User comment được lưu vào DB | Request → repository |
| CodeQL frontend | API response đi vào innerHTML | GET dashboard → DOM sink |
| ZAP | Browser thấy marker trên dashboard | HTTP/browser render |
| Test harness | Xác minh một tín hiệu JS vô hại trong browser lab | Stored value → execution |

Không tự nối tất cả bằng chứng thành **một trace liên tục** chỉ vì cùng marker xuất hiện; phải xác minh **dữ liệu từ record được tạo thực sự đi qua event/index/API tới DOM sink**, nhất là khi có cache hoặc nguồn dữ liệu khác.

### 22.1. Gộp đúng có thể gồm nhiều đường render

Giả sử cùng comment đi đến:

- Trang user dùng **textContent** an toàn.
- Trang moderator dùng **innerHTML** không kiểm soát.
- Trang export HTML dùng renderer server-side khác.

Cùng source nhưng **sink khác**. Nếu một patch chung **áp sanitizer có kiểm chứng tại data rendering layer** cho mọi view, có thể là một remediation unit; nếu hai renderer độc lập cần hai bản sửa, nên tách canonical issues hoặc quản lý child remediation độc lập. Phải giữ **path-specific verification**: trang user an toàn không tự bác bỏ lỗ hổng ở moderator.

### 22.2. Cleanup là một trách nhiệm trong triage

Một thử nghiệm stored XSS có thể để lại dữ liệu ở DB/index/queue/cache. Dedup có thể gom 10 alerts thành một issue, nhưng không được quên **10 test records/fixtures** nếu chúng được tạo riêng.

~~~text
Issue: SEC-LAB-XSS-07
Raw alerts: 10
Test records created: 6
Cleaned and verified: 5
Pending index cleanup: 1
Finding verification: CONFIRMED
Test-run cleanup: PARTIAL
~~~

**Không được ghi “run completed”** khi payload có thể vẫn được trình duyệt lab khác render sau quét. Cần theo dõi cleanup IDs riêng, có owner, không để việc gộp finding xóa manifest dữ liệu thử.

## 23. Bảng ưu tiên xử lý sau khi merge

### 23.1. Dữ liệu cần đặt cạnh nhau

| Canonical issue | Số raw | Số occurrence | Assets | Severity/impact | Verification | Remediation |
| --- | ---: | ---: | --- | --- | --- | --- |
| SEC-LAB-SQL-01 | 6 | 3 | Orders, Reports, Admin | High confirmed ở Orders; phần còn lại provisional | 1 confirmed, 1 pending, 1 blocked | Shared patch pending rollout |
| SEC-LAB-REDIR-02 | 3 | 2 | Login, Partner | Medium/high theo context | 1 confirmed, 1 FP | Login route mapping needed |
| SEC-LAB-BOLA-03 | 5 | 2 | Orders tenant A/B | High nếu cross-tenant được xác minh | 2 confirmed | Authz fix in progress |
| SEC-LAB-XSS-07 | 10 | 3 | Comments, Moderator, Export | High ở moderator, export pending | 1 confirmed, 2 pending | Renderer fix + cleanup |

Con số là **ví dụ**, không phải dữ liệu thực. Một issue chỉ có **một raw alert** nhưng ảnh hưởng dữ liệu nhạy cảm có thể ưu tiên hơn issue có **mười alerts** ít tác động. **Raw count không phải severity, confidence hay xác suất bị khai thác**.

### 23.2. Không đánh tụt severity vì gộp

Sai lầm:

~~~text
Before merge:
  Finding A: High
  Finding B: Medium
  Finding C: Low
After merge:
  Average severity = Medium -> release allowed
~~~

Một cách đúng hơn:

~~~text
After merge:
  Overall priority: High, dựa trên path A đã xác minh và asset liên quan.
  Occurrence A: High / Confirmed
  Occurrence B: Medium provisional / Needs verification
  Occurrence C: Low / Confirmed, separate asset
  Notes: Không lấy trung bình làm giảm risk của asset A.
~~~

Nếu một occurrence sau review được phân loại FP, không đưa nó vào **confirmed affected assets** hoặc dùng severity của nó để tăng/giảm đánh giá issue một cách mù quáng.

### 23.3. Đừng nhân severity với số occurrences

Có mười URL cùng đi qua một sink không tự tạo impact gấp mười. Nhưng nhiều entry points có thể **mở rộng attack surface**, tăng người dùng bị ảnh hưởng hoặc khả năng gặp lỗi. Khi đánh giá, cần xem **dữ liệu và quyền thực tế** của từng asset, không dùng phép nhân giản đơn **severity × count** mà thiếu định nghĩa.

## 24. Tích hợp dedup vào CI/CD mà không tạo “xanh giả”

### 24.1. Các tầng pipeline

| Tầng | Công việc | Tiêu chí kiểm soát |
| --- | --- | --- |
| **Preflight** | Kiểm tra repo/commit, image/build, targets, rules, auth và scope | Không quét sai đích, không bỏ qua lỗi scanner |
| **SAST ingest** | Nhận Semgrep/CodeQL JSON/SARIF, ruleset/tool versions | Preserve raw source/sink locations và parse diagnostics |
| **DAST ingest** | Nhận ZAP alerts, HTTP evidence, role/tenant, scan health | Redact secret, ghi coverage và app build |
| **Observation correlation** | Tính observation keys, gộp exact repeats | Không xóa raw history |
| **Candidate clustering** | Nhóm theo sink/component/route/weakness | Không tự gắn confirmed duplicate |
| **Triage gate** | Review root cause, assets và verification | Merge cần bằng chứng/owner |
| **Canonical issue sync** | Tạo/link issue, giữ occurrence relationships | Không mất path/asset/SLAs |
| **Regression** | Chạy test theo mỗi affected path và asset | Không pass nếu required occurrence còn untested |
| **Cleanup/report** | Dọn fixture DAST, báo cáo counts và limits | Không đóng khi cleanup/scan health thất bại |

### 24.2. Sơ đồ pipeline

~~~mermaid
flowchart TD
    A["Commit/deploy/scheduled scan"] --> B["Preflight: tool, auth, scope và build"]
    B --> C{"Scan healthy?"}
    C -->|Không| X["SCAN_FAILURE / PARTIAL_COVERAGE"]
    C -->|Có| D["Semgrep + CodeQL + ZAP raw results"]
    D --> E["Lưu raw evidence và fingerprint theo version"]
    E --> F["Exact repeats + related candidates"]
    F --> G["Root-cause triage / owner approval"]
    G --> H["Canonical issues và occurrences/assets"]
    H --> I{"Required paths verified after fix?"}
    I -->|Không| J["Keep open / hold theo policy"]
    I -->|Có| K["Verify cleanup + publish complete report"]
~~~

### 24.3. YAML chính sách minh họa, không phải file chạy trực tiếp

~~~yaml
# Mẫu quản trị nội bộ, KHÔNG phải YAML cấu hình GitHub Actions/ZAP.
security_finding_correlation:
  preflight:
    require_valid_app_build: true
    require_scanner_health: true
    require_dast_auth_context: true
    require_target_inventory_and_coverage: true
  ingest:
    preserve_raw_observation: true
    redact_secret_evidence: true
    store_tool_rule_and_fingerprint_versions: true
    store_code_and_deploy_identity: true
  correlation:
    allow_exact_repeat_grouping: true
    propose_related_clusters: true
    root_cause_merge_requires_review: true
    do_not_merge_on_cwe_or_severity_alone: true
    preserve_source_to_sink_paths: true
    preserve_endpoint_method_role_and_tenant: true
    preserve_affected_assets_and_owners: true
    keep_merge_split_audit: true
  remediation:
    require_owner_for_each_affected_asset: true
    require_regression_for_each_confirmed_path: true
    forbid_automatic_status_propagation_to_untested_paths: true
    require_deployment_verification: true
  gate:
    fail_on_unaccepted_confirmed_policy_violation: true
    hold_unreviewed_high_risk_alerts_when_policy_requires: true
    fail_on_required_scan_or_coverage_failure: true
    fail_on_required_dast_cleanup_failure: true
    do_not_treat_duplicates_as_removed_evidence: true
~~~

**Các trường này chỉ mô tả mục tiêu kiểm soát**. Để triển khai thật, phải dùng pipeline scripts, API issue tracker, secret store, artifact ACL, approved asset inventory và cơ chế reviewer. Không tự nhận kết quả đã được thực thi chỉ vì đã viết policy YAML.

### 24.4. Kết quả CI cần phân biệt

| Kết quả | Ý nghĩa |
| --- | --- |
| **PASS_WITH_COVERAGE** | Các kiểm tra bắt buộc hoàn tất; issue/occurrences đáp ứng gate, cleanup đạt |
| **SECURITY_FAIL** | Có vi phạm đã xác minh vượt policy, chưa được xử lý/chấp thuận hợp lệ |
| **NEEDS_TRIAGE / HOLD** | Alert rủi ro tiềm năng cao chưa đủ evidence; chờ người có thẩm quyền |
| **SCAN_FAILURE** | Công cụ/bộ parser/database/auth gặp lỗi, kết quả không đáng dùng để pass |
| **PARTIAL_COVERAGE** | Chưa scan đủ required paths/roles/assets |
| **MERGE_REVIEW_REQUIRED** | Candidate cluster chưa đủ chứng minh một root cause |
| **FIX_PENDING_DEPLOY** | Patch có ở source nhưng asset vẫn dùng bản cũ |
| **CLEANUP_FAIL** | Test data có thể còn tác động sau DAST |

Không chuyển **SCAN_FAILURE** thành “0 new findings” và không chuyển **duplicate count giảm** thành “security risk giảm” nếu chưa thực hiện khắc phục.

## 25. Kiểm thử chất lượng thuật toán dedup

Một hệ thống gộp finding cũng cần **unit tests và regression fixtures**, giống một thư viện bảo mật.

### 25.1. Positive fixtures

| Test | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| D1 | Cùng Semgrep finding ở hai scan, cùng callsite và semantic path | Exact repeat link vào một occurrence; giữ hai scan runs |
| D2 | Semgrep match và CodeQL path tới một sink có root cause đã review | Candidate → reviewer-approved canonical link |
| D3 | Hai endpoint gọi chung helper lỗi cùng patch unit | Một canonical issue, hai path IDs và assets |
| D4 | Line đổi do format nhưng symbol và flow không đổi | Relink sau review, không tự sinh issue mới sai |
| D5 | Issue đã fix trên code nhưng một consumer chưa deploy | Canonical vẫn còn outstanding asset |

### 25.2. Negative fixtures quan trọng

| Test | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| N1 | Hai SQLi cùng CWE nhưng khác sink/module | Không tự merge root cause |
| N2 | Hai ZAP alerts cùng plugin ID nhưng khác endpoint và policy | Chỉ candidate group |
| N3 | Same route template, actor và tenant khác, có BOLA test | Không xóa actor/asset context |
| N4 | Một occurrence TP, occurrence khác FP | Không tự copy verification status |
| N5 | Một hash giống do khóa thiếu repo ID | Từ chối exact dedup sai project |
| N6 | A tương tự B, B tương tự C nhưng A khác C | Không merge theo bắc cầu giả |
| N7 | Build staging cũ và source branch mới | Không đánh dấu fix verified từ source alone |
| N8 | Risk High đã review và suppression có hạn, asset mới xuất hiện | Không áp suppression cũ tự động ngoài scope |
| N9 | DAST scan không đăng nhập, trả toàn 401 | Không coi 0 alerts là PASS |
| N10 | Merge làm mất một asset/test association | Kiểm tra toàn vẹn thất bại |

### 25.3. Kiểm tra bất biến tập hợp path/asset

Một bất biến cần giữ: **mọi path và asset có bằng chứng trước merge phải vẫn truy xuất được sau merge**, có thể nằm ở canonical issue, issue con hoặc related links với status rõ.

~~~python
# Pseudocode assertion, không phải script chạy trực tiếp.
before_path_ids = collect_path_ids(source_issues)
before_asset_ids = collect_asset_ids(source_issues)
before_raw_ids = collect_raw_observation_ids(source_issues)

merged = approve_and_merge(source_issues)

assert before_path_ids.issubset(collect_path_ids(merged))
assert before_asset_ids.issubset(collect_asset_ids(merged))
assert before_raw_ids.issubset(collect_raw_observation_ids(merged))
assert all_occurrences_have_verification_state(merged)
assert all_affected_assets_have_owner_or_owner_gap(merged)
assert merge_has_authorized_audit_event(merged)
~~~

**Quan trọng:** các hàm chỉ minh họa trách nhiệm. Trong hệ thống thật, một link đến issue con/related evidence vẫn cần được tính vào **tập dữ liệu có thể truy xuất**; không ép lưu mọi tài liệu nhạy cảm trực tiếp trong một object JSON lớn.

### 25.4. Test rollback/split

Giả sử merge ban đầu A/B/C vì cùng helper. Sau đó phát hiện C dùng một **query builder độc lập**, cần split:

1. Xác định path/asset IDs chuyển từ canonical cũ sang issue mới.
2. Bảo toàn raw alerts, scan runs, verification và owner.
3. Ghi audit **merge decision changed** cùng bằng chứng mới.
4. Tái tính counts/priority và SLA.
5. Kiểm tra **link tới PR, regression và accepted risk** có bị mất hoặc áp sai không.
6. Đảm bảo issue cũ không bị đóng khi còn path cần sửa.

Một hệ thống không có split/relink dễ dẫn tới **gộp sai vĩnh viễn** và buộc analyst tạo ticket mới mất lịch sử.

## 26. Báo cáo cho kỹ sư, AppSec và lãnh đạo: cùng dữ liệu, mức chi tiết khác

### 26.1. Báo cáo kỹ thuật

Với kỹ sư sửa lỗi, nên có:

~~~text
Canonical issue: SEC-LAB-SQL-01
Root cause: Shared QueryBuilder concatenates untrusted input.
Remediation owner: platform-lab

Occurrences:
  OCC-ORDERS (Confirmed)
    Source: GET /lab/orders/search?q
    Sink: QueryBuilder.whereCategory
    Asset: AS-ORDERS; Owner: orders-lab
    Regression: REG-ORDERS-01/02

  OCC-REPORTS (Needs verification)
    Source: POST /lab/reports/export body.filter
    Sink: QueryBuilder.whereCategory
    Asset: AS-REPORTS; Owner: reporting-lab
    Regression: REG-REPORTS-01 pending

  OCC-ADMIN (Blocked)
    Source: GET /lab/admin/filter?q
    Sink: QueryBuilder.whereCategory
    Asset: AS-ADMIN; Owner: admin-tools-lab
    Blocker: admin-lab identity not prepared

Raw observations:
  Semgrep RAW-001, CodeQL RAW-002/003/004,
  ZAP RAW-005/006

Decision:
  Fix shared builder; do not close until each required
  service deployment and regression is verified.
~~~

### 26.2. Báo cáo quản trị

Ở cấp quản lý:

| Chỉ số | Ý nghĩa nên trình bày |
| --- | --- |
| **Raw alerts / deduplicated** | Hiệu quả giảm nhiễu của pipeline |
| **Canonical issues** | Số root-cause remediation units đang theo dõi |
| **Confirmed vulnerable paths** | Số đường bị ảnh hưởng đã xác minh |
| **Pending/blocked paths** | Khối lượng kiểm chứng còn thiếu |
| **Affected assets by criticality** | Rủi ro thực gắn với tài sản |
| **Assets pending deployment** | Những nơi chưa nhận bản sửa |
| **Time to verify/fix** | SLA triage và remediation |
| **Suppression/risk acceptance expiry** | Ngoại lệ cần giám sát |
| **Scan health and coverage** | Độ tin cậy của số liệu báo cáo |

Ví dụ diễn giải đúng:

> “12 raw alerts được liên kết thành 3 canonical issues; 7 occurrences trên 4 tài sản vẫn được theo dõi. Trong đó 3 paths đã confirmed, 2 đang chờ kiểm chứng và 2 bị chặn bởi thiếu fixture. Việc giảm số ticket không có nghĩa 9 rủi ro đã được sửa.”

Không diễn giải “75% alerts đã biến mất” như một tỷ lệ khắc phục lỗ hổng; **dedup thay đổi phép đếm, không thay đổi bảo mật runtime**.

## 27. Bài thực hành: lập bảng gộp finding mà không mất asset

### 27.1. Bối cảnh

Ứng dụng **retail-lab** có ba dịch vụ và các test identities:

~~~text
Orders service:
  GET  /lab/orders/search?q=...
  GET  /lab/orders/{id}
  User A và B, tenant A và B, các đơn tổng hợp

Reports service:
  POST /lab/reports/export
  Operator-lab, báo cáo tổng hợp giả

Web portal:
  POST /lab/comments
  GET  /lab/moderation/comments
  Moderator-lab, kho dữ liệu comment giả
~~~

Mọi host/path là **hệ thống giả định do nhóm sở hữu**, không gửi email hoặc thanh toán thật. Các phép DAST ghi dữ liệu phải có **cleanup manifest**, quota và owner. Không cần chứng minh bằng cách truy cập dữ liệu thật hay chạy payload ngoài lab.

### 27.2. Bộ raw findings

| Raw | Công cụ | Mô tả ngắn | Source/sink | Asset |
| --- | --- | --- | --- | --- |
| A1 | Semgrep | SQL concatenation trong QueryBuilder | category → SQL | Orders |
| A2 | CodeQL | Trace OrdersController → QueryBuilder | q → SQL | Orders |
| A3 | CodeQL | Trace ReportsController → QueryBuilder | filter → SQL | Reports |
| A4 | ZAP | Search trả HTTP 500 khi input không đúng định dạng | q → HTTP response | Orders |
| B1 | ZAP | Token B đọc order A có HTTP 200 | actor B → order A | Order ownership |
| B2 | CodeQL | API load order theo ID mà thiếu guard trong service | id → repository | Order ownership |
| C1 | Semgrep | innerHTML tại moderation component | API body → DOM | Moderator UI |
| C2 | ZAP | Marker lưu trong comment được render | stored input → browser | Comments & Moderator |
| D1 | ZAP | Partner redirect hợp lệ bị rule nghi vấn | partnerId → Location | Partner docs |
| D2 | ZAP | Login next được đưa thẳng vào Location | next → Location | Login flow |

### 27.3. Nhiệm vụ

1. **Tạo inventory**: asset IDs, owners, môi trường, build, role/tenant và mức quyền của mỗi operation.
2. **Đánh dấu exact repeats** giữa các scan runs nếu có; không tự gộp tất cả alert cùng CWE.
3. **Tạo candidate clusters** cho A1–A4, B1–B2, C1–C2, D1–D2, nhưng chưa chốt root cause.
4. **Viết root-cause contract** cho những nhóm có thể merge; nêu phần evidence còn thiếu.
5. **Vẽ path** của Orders search và Reports export, giữ hai source→sink khác nhau.
6. **Lập bảng asset**: Orders, Reports, Order ownership, Moderator, Login, Partner; có owner và mức ảnh hưởng dự kiến.
7. **Xác minh A4**: HTTP 500 có thực sự do SQL construction không, hay validation? Chỉ dùng fixture và log lab.
8. **Xác minh B1**: token B còn hạn, order thuộc A và body có dữ liệu riêng trái policy? Không suy từ status 200.
9. **Xác minh C2**: marker được lưu/render chưa đồng nghĩa XSS execution; dọn comment/index sau test.
10. **Xác minh D1/D2**: partner được đăng ký có thể là tính năng đúng, login redirect ngoài policy có thể là lỗi; không merge vì chung plugin ID.
11. **Quyết định merge/split**: lập mapping raw alert → occurrence → canonical issue hoặc related/FP.
12. **Định nghĩa regression** cho từng occurrence confirmed/pending, phân biệt test đã chạy và chưa chạy.
13. **Thiết kế CI gate**: fail khi scan health/coverage không đạt, không đóng khi còn asset chưa deploy.
14. **Trình bày báo cáo**: raw count, unique issues, affected assets, confirmed/pending paths, blockers.

### 27.4. Mẫu bảng nghiệm thu

| Canonical ID | Raw IDs | Occurrence ID | Source → sink | Asset/owner | Verification | Regression/cleanup |
| --- | --- | --- | --- | --- | --- | --- |
| SEC-LAB-? | ... | OCC-? | ... | ... | ... | ... |
| SEC-LAB-? | ... | OCC-? | ... | ... | ... | ... |
| SEC-LAB-? | ... | OCC-? | ... | ... | ... | ... |

**Không có một đáp án merge cố định** trước khi kiểm tra code và lab: A4 có thể không liên quan A1, C1/C2 có thể khác renderer, và D1 có thể là FP độc lập. Bài làm tốt phải đưa ra **điều kiện chứng minh**, chứ không ép một số canonical issues đặt trước.

### 27.5. Tiêu chí chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Raw evidence không mất | Tất cả A1–D2 có thể truy ngược về tool/version/build |
| Root cause rõ | Có thành phần và remediation unit được kiểm tra |
| Tách candidate/approved | Không merge chỉ bằng CWE/rule/plugin ID |
| Path đầy đủ | Source, propagation, sink và guard được lưu theo occurrence |
| Assets đầy đủ | Owner, role/tenant, exposure và status riêng |
| Xác minh có đối chứng | SQLi/BOLA/XSS/redirect có điều kiện test được phép |
| Severity/priority hợp lý | Không hạ mức vì số alert giảm, không thổi phồng impact |
| False positive đúng | FP có rationale, không copy FP sang occurrence confirmed |
| Đóng issue đúng | Từng asset có regression sau deploy |
| CI trung thực | Scan failure/partial coverage không là PASS |
| Cleanup an toàn | DAST fixtures được dọn và xác minh |
| Audit | Merge/split có reviewer, lý do, thời điểm |

## 28. Những lỗi tư duy thường gặp khi dedup

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Cùng CWE nghĩa cùng lỗi.” | CWE phân loại kiểu điểm yếu, không xác định root cause. |
| “Cùng file và dòng là một finding.” | Một sink có thể nhận nhiều source, guard và quyền khác nhau. |
| “Cùng plugin ID ZAP thì merge được.” | Plugin có thể báo ở nhiều endpoint, host và asset khác. |
| “Hai scanner trùng phát hiện thì chắc chắn exploitable.” | Chúng có thể cùng bị lệch mô hình; cần xác minh có đối chứng. |
| “Một alert High, năm alert Low, sau merge lấy trung bình Medium.” | Severity phải theo impact/asset; không tính trung bình để che rủi ro. |
| “Gộp từ 100 alert còn 10 issue là đã sửa 90 lỗ hổng.” | Dedup chỉ thay phép đếm, không thay code/runtime. |
| “Cùng route template nghĩa cùng quyền.” | User/role/tenant/object quyết định authorization. |
| “Một root cause đã confirmed thì mọi path đều confirmed.” | Verification là thuộc tính của từng occurrence. |
| “Một occurrence FP nghĩa issue chính FP.” | Root cause có thể đúng ở path khác, FP có phạm vi cụ thể. |
| “Đã merge thì xóa raw alerts để tiết kiệm.” | Phải giữ lineage, evidence và scan history theo policy. |
| “Chỉ giữ một source→sink path tiêu biểu là đủ.” | Những caller khác có thể còn vulnerable sau fix. |
| “Fix shared library rồi thì mọi service đã an toàn.” | Consumer có thể chưa update/deploy hoặc còn bypass riêng. |
| “Similarity score cao thì auto merge không cần review.” | Similarity không chứng minh cùng root cause, dễ gộp bắc cầu giả. |
| “Hash giống nhau không bao giờ là merge sai.” | Hash của **khóa thiếu ngữ cảnh** vẫn gộp sai dù không collision số học. |
| “Mỗi PR có commit khác thì luôn là issue mới.” | Commit là phiên bản; semantic occurrence có thể là một. |
| “Severity/Confidence thay đổi thì cần tạo issue mới.” | Đó là metadata đánh giá; identity root cause có thể không đổi. |
| “DUPLICATE là một dạng FALSE_POSITIVE.” | Duplicate là quan hệ theo dõi; finding gốc vẫn có verification riêng. |
| “Không thấy alert sau sửa nghĩa mọi asset đều đã fix.” | Có thể thiếu scan/auth/coverage hoặc consumer chưa deploy. |
| “Một CVE ở nhiều image chỉ cần một trạng thái fixed.” | Mỗi service/image cần ghi version, exposure, rollout và owner. |
| “Chỉ cần báo số canonical issues.” | Cần cả raw alerts, paths, affected assets và trạng thái chưa xác minh. |

## 29. Câu hỏi tự đánh giá

**Câu 1.** Raw alert, occurrence và canonical issue khác nhau ở đâu?

**Câu 2.** Vì sao cùng **CWE-89** chưa đủ để gộp hai cảnh báo SQL injection?

**Câu 3.** Semgrep và CodeQL báo chung một sink, nhưng CodeQL có hai source từ hai endpoint. Có thể bỏ một path khi merge không?

**Câu 4.** Một ZAP plugin báo hai URL cùng hostname. Cần kiểm tra những yếu tố nào trước khi kết luận duplicate?

**Câu 5.** Vì sao **commit SHA** nên là metadata của observation thay vì luôn nằm trong fingerprint bền vững?

**Câu 6.** Một fingerprint gồm **rule ID + file line** có thể sai trong những trường hợp nào?

**Câu 7.** “Candidate cluster” khác “root-cause-approved merge” thế nào?

**Câu 8.** Khi A tương tự B, B tương tự C nhưng A khác C, vì sao union/merge bắc cầu có nguy cơ?

**Câu 9.** Một finding BOLA ở **GET /orders/{id}** có test user A và B. Vì sao không được xóa role/tenant khi chuẩn hóa route?

**Câu 10.** Một canonical SQLi issue có **OCC-001 confirmed**, **OCC-002 needs verification**. Có nên ghi cả hai confirmed?

**Câu 11.** Hai assets chịu ảnh hưởng cùng root cause nhưng thuộc hai team và deployment khác. Hệ thống cần giữ những thông tin nào?

**Câu 12.** Severity cao nhất trong các occurrence có thể dùng để quyết định priority tổng không? Cần lưu ý gì?

**Câu 13.** Một lần merge giảm từ 10 raw alerts còn 1 canonical issue. Có thể khẳng định rủi ro giảm 90% không?

**Câu 14.** Dùng CVE làm khóa duy nhất cho một finding triển khai có nhược điểm gì?

**Câu 15.** Vì sao HTTP 500 của ZAP không đủ chứng minh một CodeQL SQLi path đã khai thác được?

**Câu 16.** Một patch cho shared library đã merge nhưng Reports service chưa nâng version. Có thể đóng canonical issue không?

**Câu 17.** Một occurrence được review là FP, occurrence khác đã confirmed. Hệ thống cần làm gì với trạng thái của mỗi cái?

**Câu 18.** Khi phát hiện hai occurrence đã merge thực ra thuộc hai root cause khác, nên thao tác thế nào?

**Câu 19.** Một CodeQL path ở source commit X, ZAP chạy trên staging commit Y. Làm gì trước khi gộp?

**Câu 20.** Bảng báo cáo dedup tối thiểu cần những phép đếm nào ngoài canonical issue count?

**Câu 21.** Tại sao một test sau sửa trả HTTP 403 không tự chứng minh lỗ hổng BOLA đã được xử lý toàn diện?

**Câu 22.** Nếu ZAP quét toàn bộ endpoint protected nhưng session test đã hết hạn, số 0 alerts có giá trị gì?

**Câu 23.** Vì sao stored XSS cần cleanup manifest độc lập với canonical issue?

**Câu 24.** Suppression một finding ở asset A có tự áp cho asset B mới được liên kết không?

**Câu 25.** Một raw alert bị đổi fingerprint sau khi di chuyển file. Nên tạo issue mới ngay hay kiểm tra lineage?

**Câu 26.** Những bất biến dữ liệu nào nên được unit test khi merge?

**Câu 27.** Vì sao “duplicate” không thay thế việc xác minh true positive/false positive?

**Câu 28.** Trong CI/CD, khi nào một canonical issue được phép đóng sau remediation?

### Đáp án gợi ý

1. Raw alert là kết quả từ một lần scan; occurrence là đường/vị trí cụ thể; canonical issue theo dõi root cause và remediation unit.
2. CWE chỉ định loại điểm yếu; hai sink/code paths độc lập có thể cần hai bản sửa.
3. Không. Mỗi source/entrypoint cần path ID, asset, verification và regression riêng.
4. Route, method, parameter, identity, role/tenant, asset, policy, build, evidence và nguyên nhân gốc.
5. Commit thay đổi theo phiên bản; nhét vào khóa dài hạn có thể sinh duplicate mới giả mỗi lần scan.
6. Refactor đổi line, hai source cùng sink, cùng file/line ở hai repo, thiếu version hoặc semantics.
7. Candidate chỉ là nhóm nghi vấn để review; merge được duyệt cần evidence cùng root cause và shared fix unit.
8. Similarity không nhất thiết là quan hệ bắc cầu; gộp theo chuỗi có thể xóa ranh giới giữa lỗi độc lập.
9. Vì BOLA phụ thuộc actor/object/tenant, cùng route vẫn có positive và negative authorization paths.
10. Không. Root cause có thể confirmed tại OCC-001 nhưng OCC-002 vẫn needs verification.
11. Owner từng asset, deploy version, path, role/tenant, SLA, remediation task và regression evidence.
12. Có thể dùng trường hợp đáng quan tâm nhất đã được bằng chứng hỗ trợ để đánh giá ưu tiên, nhưng không lấy max mù quáng hoặc gán confirmed cho path chưa test.
13. Không. Số ticket giảm do correlation, không có bằng chứng rủi ro được sửa.
14. CVE không xác định reachability, version, asset, deployment hay owner của từng service.
15. 500 có thể do validation, lỗi app khác, proxy hoặc input; phải chứng minh cùng sink và behavior có đối chứng.
16. Không nên đóng toàn bộ khi required asset vẫn chạy bản cũ; giữ parent/child task outstanding.
17. Giữ trạng thái riêng và evidence; đừng áp FP cho confirmed path hoặc ngược lại.
18. Split/relink có audit, giữ raw/path/asset/history và tái đánh giá priority/ownership.
19. Đồng bộ build/commit hoặc ghi rõ evidence thuộc phiên bản khác, xác minh root cause có còn cùng.
20. Raw observations, occurrences, affected assets, confirmed/pending/blocked paths, scan coverage và deployed assets.
21. Có thể 403 do hết token hoặc thiếu scope trước guard; phải có controls, token đúng, các role/tenant/object và side effects được kiểm tra.
22. Nó phản ánh scan auth/setup failure hoặc partial coverage, không chứng minh API an toàn.
23. Nhiều payload/record/index/queue vẫn tồn tại dù alerts được gộp; cleanup theo từng run/record ID.
24. Không. Suppression có scope, owner, rationale và thời hạn; asset mới cần đánh giá riêng.
25. Kiểm tra semantic path/symbol, history và build trước khi quyết định relink hoặc new issue.
26. Giữ tất cả raw IDs, source→sink paths, asset IDs, verification states, owner và audit history.
27. Duplicate là quan hệ giữa observation/issue; TP/FP là kết luận về giả thuyết bảo mật trong điều kiện đã kiểm.
28. Khi bản sửa đã triển khai trên từng required asset, positive/negative regression của mọi path liên quan đạt, pending paths được xử lý theo policy, scan health/cleanup đạt và có bằng chứng owner/reviewer.

## 30. Checklist ngắn khi quyết định merge

Trước khi bấm **Merge/Duplicate**, người triage nên trả lời:

1. **Cùng nguyên nhân gốc?** Có evidence code, config hoặc behavior đủ không?
2. **Cùng đơn vị sửa?** Một patch/rollout có khắc phục mọi path không?
3. **Tất cả raw IDs có được giữ?** Không xóa scan history hoặc rule metadata.
4. **Tất cả đường đi đã được liệt kê?** Source, propagation, sink, method và workflow.
5. **Tất cả tài sản đã có ID và owner?** Kể cả role, tenant, dataset, image/service.
6. **Verification theo occurrence có độc lập?** Confirmed không tự lan sang pending/FP.
7. **Build/deployment có tương ứng?** SAST commit và DAST app version được đối chiếu.
8. **Priority không bị hạ sai?** Severity theo asset và impact vẫn được ghi.
9. **Regression có đủ cho từng path?** Không chỉ test một endpoint đại diện.
10. **Có thể unmerge và audit?** Reviewer, lý do, thời gian và liên kết cũ được lưu.
11. **Scan health và cleanup đạt?** Không dùng dedup để che kiểm thử chưa chạy.
12. **Báo cáo raw/occurrence/asset/canonical counts riêng?** Người đọc hiểu đúng phạm vi.

**Kết luận:** Gộp phát hiện trùng là một kỹ thuật **quản trị bằng chứng và công việc khắc phục**, không phải thao tác xóa cảnh báo. Dữ liệu cần bảo toàn qua mọi lần merge gồm **raw alerts → các đường source/propagation/sink hoặc HTTP workflow → môi trường/build/role/tenant → từng tài sản bị ảnh hưởng và owner → trạng thái xác minh → regression sau sửa**. Dùng **Semgrep và CodeQL** để liên kết code/sink, **ZAP** để bổ sung hành vi runtime có đối chứng, rồi xác nhận root cause trước khi tạo canonical issue. Khi một issue đại diện nhiều paths hoặc nhiều assets, chỉ được coi là xử lý xong khi **từng đường và tài sản bắt buộc được kiểm chứng trên bản sửa đã triển khai**, không phải khi số ticket trên dashboard đã giảm.
