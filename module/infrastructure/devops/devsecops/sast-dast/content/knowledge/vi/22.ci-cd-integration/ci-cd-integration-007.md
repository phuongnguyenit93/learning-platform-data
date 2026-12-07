# Tổ chức quét nhanh theo thay đổi và quét sâu theo lịch

## Mục tiêu bài học

Tích hợp SAST và DAST vào CI/CD không đơn giản là thêm lệnh chạy scanner vào mọi lần build. Nếu mỗi pull request (PR) phải chạy toàn bộ truy vấn CodeQL, duyệt hàng trăm màn hình có xác thực và active scan mọi endpoint bằng OWASP ZAP, thời gian chờ, chi phí và rủi ro gây tác động lên môi trường kiểm thử có thể tăng mạnh. Ngược lại, nếu chỉ quét vài dòng vừa thay đổi, đội phát triển dễ bỏ sót lỗi ở helper dùng chung, cấu hình, dependency, luồng xác thực hoặc một điểm yếu cũ vừa trở nên tiếp cận được.

Một kiến trúc thực dụng chia hoạt động thành **làn quét nhanh theo thay đổi (fast/change-aware lane)** và **làn quét sâu theo lịch hoặc mốc rủi ro (deep/scheduled lane)**. Hai làn có vai trò bổ sung, **không thay thế nhau**. Làn nhanh cung cấp phản hồi sớm cho developer; làn sâu đánh giá độ phủ rộng hơn, rà tác động liên hàm/liên dịch vụ và kiểm thử ứng dụng chạy trong môi trường có kiểm soát.

Bài học thuộc chương **Tích hợp CI/CD** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, chúng ta phân biệt SAST với DAST, chọn cách dùng **Semgrep, CodeQL và OWASP ZAP**, đọc và xác minh cảnh báo, xử lý false positive và vận hành các phép kiểm tra trong pipeline mà không gây quá tải hoặc lộ bí mật.

Sau bài học, bạn có thể:

- Thiết kế **hai nhịp quét** theo PR/commit và theo lịch/đợt phát hành, với mục tiêu và phạm vi khác nhau.
- Phân biệt **chỉ quét tệp đổi**, **chỉ hiển thị finding mới** và **phân tích toàn repository để tìm ảnh hưởng của thay đổi**.
- Quyết định khi nào phải **nâng cấp từ quét nhanh sang quét sâu** theo mức rủi ro của code, dependency hoặc chính sách.
- Lựa chọn Semgrep, CodeQL, ZAP và các bài kiểm thử API/authorization thích hợp cho mỗi làn.
- Lập lịch, cô lập staging, quản lý tài khoản thử, giới hạn DAST và bảo vệ secrets của CI.
- Đọc báo cáo có **revision, ruleset, scope, độ phủ, trạng thái hoàn thành và kết luận triage** thay vì chỉ xem tổng số cảnh báo.
- Xây dựng cổng phát hành không đánh đồng **“không có finding”** với **“scanner không chạy hoặc không vào được ứng dụng”**.

## 1. Vì sao không dùng một kiểu quét cho mọi sự kiện?

Có ba yếu tố kéo theo ba hướng khác nhau:

1. **Tốc độ phản hồi:** developer cần kết quả đủ nhanh để sửa ngay trong PR.
2. **Độ phủ:** lỗ hổng có thể nằm ở phần code không đổi, ở cấu hình runtime, hoặc trong đường dataflow bắt nguồn từ file khác.
3. **An toàn vận hành:** một số phép DAST chủ động có thể tạo dữ liệu, đổi trạng thái, kích hoạt webhook hoặc tiêu tốn tài nguyên; không thích hợp chạy tự động trên mọi bản preview.

| Phương án | Điểm mạnh | Điểm yếu |
| --- | --- | --- |
| Quét toàn bộ ở mọi commit | Có nhiều thông tin từ mỗi run | Chậm, tốn runner, DAST có thể tác động môi trường, dễ tạo queue |
| Chỉ quét file thay đổi | Phản hồi nhanh, chi phí thấp | Dễ bỏ sót quan hệ liên hàm, config, dependency và tác động ở file không đổi |
| Chỉ quét vào ban đêm | Ít ảnh hưởng tốc độ PR | Phát hiện muộn, khó biết commit nào tạo vấn đề |
| **Kết hợp fast + deep** | Fast phản hồi nhanh; deep phát hiện vấn đề rộng và kiểm tra độ phủ | Cần quản lý phiên bản, chính sách chuyển làn và báo cáo nhất quán |

**Mục tiêu không phải quét càng ít càng tốt.** Mục tiêu là đưa **tín hiệu có giá trị** tới developer đúng thời điểm, đồng thời bảo đảm những kiểm tra có độ phủ cao và độ tốn kém lớn vẫn được thực hiện đều đặn.

~~~mermaid
flowchart TD
    A["PR / commit / thay đổi cấu hình"] --> B["Làn nhanh: SAST + unit/contract smoke"]
    B --> C{"Có thay đổi nhạy cảm hoặc tín hiệu rủi ro?"}
    C -->|Không| D["Merge gate theo chính sách + lưu coverage"]
    C -->|Có| E["Tăng độ sâu: thêm kiểm thử mục tiêu / review"]
    F["Cron / release candidate / sự kiện rủi ro"] --> G["Làn sâu: SAST đầy đủ + DAST staging"]
    E --> G
    G --> H["Triage + issue + fix + retest"]
    H --> I["Cập nhật baseline và chính sách"]
~~~

## 2. So sánh hai làn quét

| Tiêu chí | **Quét nhanh theo thay đổi** | **Quét sâu theo lịch/mốc rủi ro** |
| --- | --- | --- |
| Trigger | PR mở/cập nhật, push lên nhánh tích hợp, merge, hotfix | Cron, trước release, thay đổi lớn, kiểm tra sau incident/rule update |
| Mục tiêu | Phát hiện rủi ro mới nhanh, giữ tốc độ review | Khám phá vấn đề còn tồn tại, đánh giá ảnh hưởng rộng và độ phủ |
| Phạm vi mã | Diff-aware rules, các tệp/module bị ảnh hưởng, rule quan trọng; có thể phân tích toàn dự án rồi lọc finding mới | Toàn repository/monorepo phù hợp, nhiều ngôn ngữ, rule packs và paths liên quan |
| Semgrep | Bộ rule nhanh/ưu tiên cao, tránh scan không cần thiết; chú ý scan root | Bộ rule mở rộng, taint/interfile khi được hỗ trợ và được cấu hình đúng |
| CodeQL | Phân tích bảo mật của PR theo workflow hỗ trợ, báo finding liên quan thay đổi | Phân tích đầy đủ theo ngôn ngữ/query suite, mở rộng query có chi phí cao |
| DAST | Smoke/HTTP contract, passive review có kiểm soát, một vài flow an toàn | Crawl/auth/API coverage, passive + active scan được phê duyệt trên staging |
| Môi trường | CI runner/PR sandbox và staging kiểm soát nếu cần | Staging cô lập với fixture, tài khoản nhiều role và reset state |
| Thời gian | Budget ngắn do tổ chức chọn | Budget riêng, thường dài hơn nhưng có giới hạn |
| Gate | Chặn lỗi tool, policy violation mới đã xác minh, test quan trọng | Tạo issues và điều kiện release theo rủi ro, mức độ phủ và remediation SLA |
| Đầu ra | Diff finding, test regression, coverage của PR | Danh sách hiện hữu, coverage rộng, xu hướng, rủi ro tồn đọng |

Ví dụ một đội có thể đặt mục tiêu nội bộ **5–10 phút cho fast** và **60–120 phút cho deep**, nhưng đây chỉ là **ngân sách minh họa**, không phải tốc độ mặc định của Semgrep, CodeQL hay ZAP. Hãy đo p50/p95 pipeline và điều chỉnh theo quy mô repository, runner và số route thực tế.

**Không đồng nhất “fast” với “scan đúng những dòng được sửa”**. Có công cụ cần hiểu cả mã không đổi để tìm một đường đi bắt đầu ở tệp cũ và kết thúc ở tệp mới. Làn nhanh có thể **phân tích rộng nhưng chỉ tạo tín hiệu/gate cho thay đổi liên quan**.

## 3. Sự kiện nào nên kích hoạt làn nào?

### 3.1. Ma trận trigger theo rủi ro

| Sự kiện | Fast lane | Deep lane | Ghi chú |
| --- | --- | --- | --- |
| PR thay logic nghiệp vụ thông thường | Có | Theo lịch, hoặc nếu rule/ảnh hưởng yêu cầu | Developer nhận phản hồi sớm |
| PR sửa authentication/authorization/session | Có | **Nâng mức kiểm thử mục tiêu** trước merge/release | Test quyền theo role/object, side effect |
| Thay input parsing, serialization, HTML rendering | Có | Đánh giá dataflow liên hàm và browser/API tests | Rủi ro injection/XSS/property exposure |
| Thay HTTP client/URL fetch, file upload, archive handling | Có | Test egress/path trên lab trước release | Kiểm soát SSRF/traversal không chỉ theo source |
| Thay gateway, CSP, cookie policy, WAF hoặc IAM | Có kiểm tra config | Có kiểm tra hành vi runtime phù hợp | Mã nguồn ứng dụng có thể không đổi |
| Thay dependency hoặc lockfile | Có SCA/rule thích hợp | Full affected-module tests, có thể deep scan | Một dependency có thể đổi risk của code cũ |
| Merge lên nhánh chính | Có ít nhất build/gate theo chính sách | Không nhất thiết mỗi merge, tùy risk | Lưu baseline/revision |
| Lịch đêm/tuần | Không bắt buộc PR fast | Có, bao phủ toàn scope đã duyệt | Quét vấn đề tồn đọng và mới phát sinh |
| Release candidate | Có các test quan trọng | Có thể bắt buộc full/targeted deep | Chạy trên đúng artifact chuẩn bị phát hành |
| Thay rule pack hoặc phiên bản scanner | Chạy thử và so sánh baseline | Nên chạy lại diện rộng | Số alerts có thể đổi dù code không đổi |
| Phát hiện nghiêm trọng/incident | Có hotfix checks | Deep/targeted điều tra có phạm vi duyệt | Không tự chạy active scan trên production |

Một cron hàng tuần **không bù được** cho PR nguy hiểm được phát hành trong ngày. Ngược lại, deep scan sau khi merge có thể phát hiện một lỗ hổng lịch sử mà fast lane chỉ lọc finding mới. Phải có **SLA triage cho cả hai nguồn**.

### 3.2. Trigger theo thay đổi thay vì chỉ tên thư mục

~~~text
Thay đổi: src/web/components/notice.ts
  → SAST DOM/XSS + UI unit tests + browser regression phù hợp

Thay đổi: src/server/authz/PermissionService.java
  → SAST + role/object authorization integration tests

Thay đổi: src/server/net/RemoteImporter.java
  → SAST SSRF + mock redirect/DNS/egress integration tests

Thay đổi: deployment/gateway/policies.yaml
  → Config analysis + staging verification, dù app code không đổi

Thay đổi: package-lock.json hoặc pom.xml
  → Dependency/SCA + affected module build + đánh giá nâng sâu
~~~

Các đường dẫn là **ví dụ minh họa**, không phải cấu trúc bắt buộc của mọi dự án. Đội cần một bảng **owner/module/dependency graph/risk classification** để chọn test phù hợp.

## 4. “Change-aware” có nhiều nghĩa, cần phân biệt rõ

Ba kỹ thuật thường bị gọi nhầm là “incremental scanning”:

| Cách làm | Thực chất | Rủi ro khi diễn giải |
| --- | --- | --- |
| **Scan only changed files** | Đưa chỉ các tệp diff vào scanner | Có thể thiếu source, sink hoặc config ở tệp khác |
| **Full analysis, show new alerts** | Phân tích phạm vi rộng nhưng chỉ đánh dấu findings mới với baseline/PR | Không phải “chỉ quét diff”; baseline phải đúng |
| **Risk/impact-based selection** | Dùng dependency/ownership để chạy thêm test cho module bị ảnh hưởng | Graph thiếu có thể làm bỏ sót một phụ thuộc quan trọng |

### 4.1. Ví dụ lỗi xuyên tệp

~~~mermaid
flowchart LR
    A["Controller.java (không đổi): nhận request"] --> B["Service.java (mới thay): ghép chuỗi"]
    B --> C["Repository.java (không đổi): query sink"]
    C --> D["Database"]
~~~

Nếu scanner chỉ đọc **Service.java**, nó có thể thiếu cả nguồn HTTP từ Controller và sink JDBC ở Repository. Một **taint analysis liên hàm** cần phạm vi mã và models tương ứng; không thể giả định ba file được thay mới cùng nhau.

Vì vậy:

- Rule pattern đơn giản có thể chạy nhanh trên file đổi nếu mục tiêu chỉ là phát hiện **mẫu tại vị trí đổi**.
- Rule taint/dataflow nên quét **phạm vi cần thiết để tạo đường source→sink**, không cắt theo patch một cách mù quáng.
- Một hệ thống code scanning có thể phân tích **toàn repository** trên PR nhưng chỉ **hiển thị alerts mới/ảnh hưởng bởi thay đổi**. Đó là tối ưu **phản hồi**, không nhất thiết tối ưu thời gian phân tích.
- Khi thay shared library, middleware, authz policy, interface, schema, configuration hoặc dependency, phải **mở rộng phạm vi impacted tests** và cân nhắc trigger deep lane.

### 4.2. Baseline đúng hay sai quyết định “finding mới”

Baseline là tập findings đã biết/được triage ở một revision/phạm vi/ruleset. Khi so:

1. Xác định **base commit/branch** chính xác của PR.
2. Lưu **tool version, ruleset/query suite và scope** của hai run.
3. So fingerprint/sink/root cause khi phù hợp, không chỉ số dòng.
4. Phân biệt **new, existing, fixed, moved, unknown**; có thể cần review thủ công.
5. Không cho phép baseline được cập nhật tùy ý trong một PR chưa được review để “xóa” finding.

Một warning biến mất vì file bị exclude, rule bị tắt hoặc build lỗi **không phải fixed finding**.

## 5. Chiến lược Semgrep: nhanh trước, bao phủ rộng sau

Semgrep hỗ trợ nhiều cách tìm mẫu mã, và tùy rule/engine có thể hỗ trợ phân tích taint/dataflow. Thiết kế hai lớp ruleset:

### 5.1. Fast rule profile

- Rule chất lượng cao, có **false-positive rate được đo**, ưu tiên source/sink nguy hiểm quen thuộc.
- Pattern/rule chạy nhanh trên source/module phù hợp, không quét thư mục build artifacts không cần.
- Kiểm tra config, secrets và những kiểu thay đổi rủi ro nếu nằm trong phạm vi được phép.
- Mỗi finding có rule ID, file/line, commit và message giúp developer sửa.
- Không loại toàn bộ rule quan trọng chỉ vì đang chạy fast; có thể giữ một nhóm rule **must-run** toàn repository nếu thời gian chấp nhận được.

### 5.2. Deep rule profile

- Rule pack rộng hơn, bao gồm các pattern ít phổ biến và phân tích luồng dữ liệu khi được hỗ trợ.
- Mở rộng tới các service, module, generated interfaces có liên quan và paths ít thay đổi.
- Review false positives, tuning rule và kiểm thử custom rules.
- So findings toàn scope với lịch sử, không chỉ finding trong diff hiện tại.

### 5.3. Ví dụ lệnh mang tính khung

~~~bash
# Lệnh minh họa khi đã tạo ruleset và thư mục output thích hợp.
semgrep scan --config ./security/rules-fast \
  --json --output ./security-reports/semgrep-fast.json

# Deep profile dùng ruleset rộng hơn, trên đúng source root được cấu hình.
semgrep scan --config ./security/rules-deep \
  --json --output ./security-reports/semgrep-deep.json
~~~

Hai thư mục rule và thư mục report trong ví dụ là **giả định phải được tạo/cấu hình bởi dự án**, không phải cấu hình có sẵn của Semgrep. Kiểm tra CLI, flags, quyền truy cập ruleset và version đang cài trong môi trường tổ chức trước khi dùng thật. Việc đổi profile không có nghĩa deep chắc chắn nhanh/chậm hơn theo tỷ lệ cố định.

**Nhớ:** một kết quả Semgrep dạng pattern không chứng minh khả năng khai thác; nếu rule taint chỉ báo source→sink theo mô hình, vẫn cần xem sanitizer, authorization và đường thực thi.

## 6. CodeQL: phân biệt phân tích PR và tập alerts của PR

Đây là điểm dễ nhầm trong thiết kế CI/CD:

> **CodeQL báo cảnh báo trên PR không có nghĩa CodeQL chỉ phân tích các dòng trong diff.**

Với các ngôn ngữ/phương thức phân tích được hỗ trợ, CodeQL xây mô hình chương trình từ source/build rồi chạy query; hệ thống code scanning có thể **so sánh findings giữa base và head** để làm nổi bật ảnh hưởng của PR. Mức phân tích thật phụ thuộc cách tạo database, build mode, query suite và CI setup.

### Fast lane có thể dùng CodeQL thế nào?

1. Trên PR, chạy configuration CodeQL của dự án với ngôn ngữ/query suite phù hợp, sử dụng build mode được hỗ trợ.
2. Đánh dấu findings mới hoặc liên quan PR, nhưng **không gọi đó là “quét chỉ diff”** nếu database vẫn chứa code toàn dự án.
3. Tách lỗi build/extractor khỏi trạng thái không có lỗ hổng.
4. Đặt runner/time budget phù hợp; nếu không thể chạy CodeQL trên mọi PR với SLA đã chọn, có thể dùng Semgrep/units cho fast và CodeQL khi merge/theo lịch hoặc cho PR rủi ro cao.
5. Ghi rõ công cụ nào **thực sự chạy** trên event cụ thể; không viết “SAST PASS” nếu CodeQL bị skip ngoài policy.

### Deep lane nên mở rộng gì?

- Quét toàn **phạm vi repository/ngôn ngữ** được yêu cầu.
- Dùng các query suites được duyệt; đánh giá query custom hoặc có chi phí cao.
- Kiểm tra lại model cho framework, source/sink và thư viện nội bộ.
- So kết quả với lần quét trước, kể cả các finding tồn đọng ngoài diff.
- Xem tỷ lệ module được trích xuất thành công và thời gian từng query/worker.

### Ví dụ tình huống

~~~text
PR #demo: sửa 3 dòng ở CustomerService.java
CodeQL query: Java SQL injection
Source: CustomerController.java (không đổi)
Propagation: CustomerService.java (đổi)
Sink: CustomerRepository.java (không đổi)

PR view: hiển thị finding mới liên quan PR.
Analysis scope: có thể gồm cả ba tệp và nhiều tệp khác.
~~~

Nếu scan CodeQL quá chậm, có thể tối ưu **build, database caching hợp lệ, query suite, runner hoặc cadence**, nhưng không được tự tạo “scan diff-only” cho dataflow rồi coi kết quả tương đương full analysis.

## 7. DAST: quick smoke và deep authorized scan

**OWASP ZAP** làm việc với ứng dụng chạy, nên thời gian, dữ liệu và tác động phụ thuộc network, login, crawler, state và rule. Việc gọi một scan là “baseline”, “passive” hoặc “quick” **không đồng nghĩa sẽ không phát request**:

- **Passive scan** đọc những HTTP messages đã thu thập; bản thân quy tắc passive không gửi request tấn công chủ động.
- **Spider/AJAX spider/API import/browser navigation** có thể phát request để khám phá, kể cả với HTTP GET có side effect do thiết kế ứng dụng lỗi.
- **Active scan** chủ động gửi thêm input thử để kiểm tra lỗ hổng, có thể làm đổi dữ liệu hoặc gây tải.

### 7.1. Quick DAST trên PR hoặc nhánh tích hợp

Chỉ chọn các phép ít tác động, ví dụ:

- HTTP/API contract test cho các route **được thay đổi** bằng tài khoản và dữ liệu thử.
- Kiểm tra status, CORS, CSP, cookie flags, security headers và JSON response schemas.
- Browser smoke cho luồng đăng nhập, render text an toàn, role/permission test đã viết rõ.
- Ghi message qua ZAP proxy và cho passive analyzer xử lý nếu pipeline cấu hình như vậy.
- Chỉ crawler trong context nhỏ đã được duyệt, với request budget rõ.

**Không dùng ZAP active scan mặc định trên mọi PR** nếu staging chia sẻ hoặc endpoint có thao tác ghi mà chưa có sandbox và chính sách an toàn.

### 7.2. Deep DAST theo lịch

Trên **staging cô lập/được phê duyệt** có thể:

1. Deploy đúng build đã chọn; xác nhận health, route, DB fixture.
2. Import OpenAPI/GraphQL operation inventory hoặc dùng browser flows được chuẩn bị.
3. Xác minh authentication với nhiều principal/role/tenant thử.
4. Crawl các trang/operation nằm trong scope; ghi URL/method/parameter coverage.
5. Thu thập passive findings từ traffic.
6. Chạy **active scan được duyệt** cho các target/operation an toàn và giới hạn request, RPS, concurrency, thời gian.
7. Chạy test phân quyền/API business logic riêng: ZAP **không tự biết** owner/tenant được phép đối với từng object.
8. Xuất báo cáo đã khử token/PII, dọn fixture/quét lại tình trạng side effect.

**Deep không có nghĩa “quét bừa toàn bộ ứng dụng”**. Scope vẫn là tập host, route, method và operation được duyệt. Một API thanh toán/nhắn tin/webhook không nên bị active scan chỉ vì tới lượt cron.

### 7.3. Phối hợp nhịp

| Nguồn thay đổi | Quick DAST | Deep DAST |
| --- | --- | --- |
| UI hiển thị dữ liệu người dùng | DOM smoke và marker vô hại cho màn hình đổi | Authenticated crawl + XSS checks đã phê duyệt |
| API phân quyền | Test denied/allowed + side effect ở fixture | Role/tenant matrix trên inventory operation |
| HTTP headers/cookies | Header assertion trên route đổi | Soát nhiều route, proxy/gateway config cuối |
| URL fetch/upload | Mock destination/file tests | Staging egress, DNS/redirect và file fixture checks |
| Không đổi app code | Có thể skip quick DAST nếu policy cho phép | Deep theo lịch vẫn kiểm tra drift/cấu hình |

## 8. Thiết kế lịch quét sâu hợp lý

Chọn cadence theo **rủi ro, tần suất phát hành, số module và chi phí**, không theo một số ngày cố định cho mọi đội:

| Nhóm phạm vi | Cadence khởi đầu minh họa | Lý do |
| --- | --- | --- |
| SAST mở rộng toàn repository | Hằng đêm hoặc vài lần/tuần | Tìm findings ngoài diff và ảnh hưởng rule/dependency |
| DAST passive + crawl staging | Hằng đêm/tuần, tùy số route | Quan sát runtime drift, header/config và coverage |
| DAST active trên staging | Hằng tuần hoặc trước release lớn | Cần isolation, fixture, rate budget và cleanup |
| Authorization matrix xuyên role/tenant | Theo lịch và mỗi khi authz đổi | Kiểm chứng nghiệp vụ không thể suy từ status code |
| Full retest sau fix nghiêm trọng | Ngay trên bản sửa theo phạm vi liên quan | Không đợi cron nếu sắp phát hành |
| Rebaseline sau rule upgrade | Khi ruleset thay đổi | Tách alert mới do rule với lỗi code mới |

Các chu kỳ trên là **ví dụ thiết kế**, không phải yêu cầu chuẩn áp dụng cho mọi tổ chức. Với sản phẩm thay đổi hàng giờ và phơi lộ cao, cadence có thể dày hơn; với môi trường lớn, tách lịch từng service để tránh tất cả quét cùng lúc.

### 8.1. Chọn khung thời gian và chống chồng job

- Chọn giờ ít ảnh hưởng staging; kiểm tra **timezone** của hệ thống lịch (nhiều CI dùng cron theo UTC).
- Phân bổ job theo service hoặc nhóm route, không khởi chạy tất cả bộ active scan trên cùng host.
- Dùng **concurrency control** và giới hạn số deep jobs chạy đồng thời.
- Chặn hoặc hoãn nếu staging đang thực hiện migration, load test, release rehearsal hoặc incident response.
- Cấp thời gian tối đa và điều kiện stop; có cleanup trong cả trường hợp job fail/cancel.
- Theo dõi tình trạng scan **missed/late**: cron không chạy vì runner unavailable không được coi là “không có findings”.

### 8.2. Deep scan phải quét đúng bản build

~~~text
Source revision:          commit-example-c18
CI build:                 build-example-812
Artifact/image digest:    sha256:example-digest
Staging deployment:       release-candidate-example
DAST scan target:         staging.example.test
Scan start / end:         timestamp trong báo cáo
Ruleset / auth profile:   phiên bản được phê duyệt
~~~

Tất cả ID là **giá trị minh họa**, không phải dữ liệu thực. Nếu code được merge trong khi deep scan đang chạy, phải biết scanner đã đánh giá **artifact nào**. Không gán finding runtime cho commit mới nhất chỉ vì đó là HEAD ở thời điểm xuất báo cáo.

## 9. Mẫu kiến trúc staging, tài khoản thử và chính sách an toàn

**DAST yêu cầu ứng dụng đang chạy**, nhưng không nhất thiết phải quét production. Có thể dùng một môi trường staging chuyên dụng có dữ liệu tổng hợp, được reset và kiểm soát network.

~~~mermaid
flowchart LR
    A["Scheduler / CI orchestrator"] --> B["Build đã gắn digest"]
    B --> C["Isolated security staging"]
    D["Synthetic DB + tài khoản role/tenant"] --> C
    E["Mock webhook / mock network destinations"] --> C
    F["Egress policy + rate budgets"] --> C
    C --> G["ZAP và browser/API tests có scope"]
    G --> H["Redacted evidence + coverage"]
    H --> I["Cleanup fixture và báo triage"]
~~~

### Đề bài xác thực cho DAST

- Tạo các account test riêng: anonymous, USER A, USER B, SUPPORT/ADMIN khi cần.
- Có dữ liệu fixture gắn tenant/owner để xác minh **allowed và denied**.
- Định rõ session lifecycle, CSRF token, OAuth refresh và test token expiry.
- Kiểm tra trước scan rằng principal thực sự đăng nhập và gọi được route mong muốn.
- Nếu 401/403/redirect login do cấu hình sai, đánh dấu **INCOMPLETE_AUTH**, không báo route “không có lỗ hổng”.
- Không dùng production credentials hoặc export dữ liệu khách hàng sang staging.
- Có restore/reset database, queue và mock services sau phép active scan.

### Đặt điều kiện dừng

| Nhóm | Ví dụ điều kiện |
| --- | --- |
| Request budget | Tổng request và số request/phút vượt giới hạn hợp đồng |
| Tải | Tỷ lệ 5xx/429, latency hoặc CPU vượt ngưỡng đã thỏa thuận |
| Dữ liệu | Phát hiện object thật hoặc side effect ngoài fixture |
| Mạng | Redirect/egress ra host không thuộc allowlist |
| Phiên | Scanner mất auth, bị route sang login |
| Thời gian | Job vượt timeout hoặc staging bị thay deployment |

Khi dừng, cần ghi **STOPPED_FOR_SAFETY/INCOMPLETE** có nguyên nhân. Không tự retry active scan liên tục khi nguyên nhân là giới hạn tài nguyên hoặc route ngoài phạm vi.

## 10. Chọn phép kiểm tra theo lớp thay vì gắn nhãn “scan”

Một pipeline có thể có nhiều loại kiểm thử bổ sung. Cần phân biệt rõ ai phát request và kiểm tra điều gì.

| Loại kiểm tra | Input | Fast lane | Deep lane |
| --- | --- | --- | --- |
| Semgrep pattern | Source code/rules | Có, ruleset ưu tiên | Có, ruleset rộng |
| Semgrep taint khi phù hợp | Source code và model | Chạy cho modules rủi ro nếu budget cho phép | Mở rộng theo coverage |
| CodeQL | CodeQL DB/build + query suite | Trên PR theo cấu hình/khả năng runner hoặc risk trigger | Trên toàn scope và query suite đã duyệt |
| Dependency/SCA | Manifest/lockfile/SBOM | Khi dependency đổi và theo policy | Định kỳ vì advisory có thể xuất hiện dù code không đổi |
| Unit tests bảo mật | Hàm/parser/mapper | Chạy theo impacted modules | Chạy full suite |
| Authorization/contract tests | App+fixture hoặc mock service | Tests cho operation đổi | Role/tenant matrix rộng |
| ZAP passive | HTTP traffic đã thu thập | Chỉ scope smoke đã duyệt | Thu thập traffic từ crawl/test rộng |
| ZAP active | Running app, auth, target scope | Mặc định không; chỉ bài test mục tiêu được phép | Có trên staging cô lập và trong ngân sách |
| Config/IaC checks | Gateway/k8s/IAM/headers | Khi policy đổi | Định kỳ kiểm tra drift |

**Không tất cả những mục trong bảng đều là SAST/DAST.** SCA, unit test, IaC scan và business authorization tests là bổ sung thiết yếu nhưng cần được ghi đúng loại, để báo cáo không ghi “ZAP đã xác minh phân quyền” chỉ vì có một rule HTTP được bật.

## 11. Mẫu workflow GitHub Actions minh họa hai làn

Ví dụ dưới đây biểu diễn **cách chia trigger và quyền chạy**, không phải một pipeline có thể sao chép nguyên xi để chạy: các script trong thư mục **ci/security** là **điểm tích hợp giả định do đội phát triển phải triển khai**, môi trường và các scanner phải được cài đặt/ghim phiên bản trước.

~~~yaml
name: security-two-lanes

on:
  pull_request:
  push:
    branches: [main]
  schedule:
    - cron: "23 2 * * 2"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  fast:
    if: github.event_name == 'pull_request' || github.event_name == 'push'
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Change-aware static checks and regression tests
        run: ./ci/security/run-fast.sh
      - name: Verify scan status and create gate decision
        if: always()
        run: ./ci/security/verify-fast-status.sh

  deep:
    if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'
    runs-on: ubuntu-latest
    timeout-minutes: 180
    environment: security-staging
    steps:
      - uses: actions/checkout@v4
      - name: Prepare isolated security staging
        run: ./ci/security/prepare-staging.sh
      - name: Full static and approved dynamic checks
        run: ./ci/security/run-deep.sh
      - name: Verify coverage and policy
        if: always()
        run: ./ci/security/verify-deep-status.sh
      - name: Cleanup synthetic state
        if: always()
        run: ./ci/security/cleanup-staging.sh
~~~

### 11.1. Ý nghĩa của workflow

- **pull_request/push:** kích hoạt fast lane; không tự chạy deep DAST trên từng PR.
- **schedule:** kích hoạt deep lane theo cron. Với GitHub Actions, lịch cron được hiểu theo **UTC**; cần đối chiếu lịch vận hành thực tế.
- **workflow_dispatch:** cho phép chạy deep khi có nhu cầu/phê duyệt, chẳng hạn trước release.
- **environment: security-staging:** minh họa một ranh giới cấp quyền/cấp secrets cho môi trường được kiểm soát; trong hệ thống thật cần bảo vệ environment bằng reviewers/rules phù hợp.
- **if: always():** giúp job xác minh và dọn dẹp chạy dù bước trước lỗi; script kiểm tra phải ghi trạng thái chính xác, không ghi PASS khi scanner chưa chạy.
- **timeout-minutes:** là ngân sách minh họa để không treo runner vô hạn; các bài active DAST còn cần request/side-effect budget riêng.

**Lưu ý an toàn:** cú pháp uses: actions/checkout@v4 là cách thể hiện dễ đọc, nhưng production pipeline nên cân nhắc **pin third-party actions và tool images theo commit SHA/digest đã kiểm tra**, kiểm soát quyền sửa workflow, chống dependency drift. Nếu triển khai báo cáo lên code scanning service cần quyền ghi kết quả chuyên biệt; không tự mở rộng toàn bộ quyền token cho mọi job.

### 11.2. Không chạy code từ PR không tin cậy với secrets

Fast job của PR có thể chạy mã do người đóng góp gửi. Vì vậy:

1. **Không cấp production token, admin credential hoặc secret staging cho PR từ fork hoặc nhánh không tin cậy.**
2. Không dùng workflow sự kiện quyền cao để checkout và chạy trực tiếp mã PR không đáng tin.
3. Tách **phân tích source** khỏi **triển khai/mở network có credential**.
4. Dùng quyền mặc định tối thiểu: read source, chỉ thêm quyền cần thiết theo job.
5. Nếu muốn DAST trên preview, deploy trong **sandbox không có quyền nội bộ**, tài khoản fixture và network bị giới hạn; chỉ cho trigger theo cơ chế phê duyệt.
6. Không log environment variables chứa secret, không lưu token trong raw HTTP history và artifact.

Đây là ranh giới bảo mật của **CI pipeline**, độc lập với việc Semgrep hoặc CodeQL có tìm thấy lỗ hổng trong mã sản phẩm hay không.

## 12. Mỗi script của pipeline cần có hợp đồng rõ

Nếu chỉ đặt tên run-fast.sh và run-deep.sh, đội không biết **đã chạy kiểm tra nào** hoặc **thế nào là hoàn thành**. Nên viết contract cho từng job:

### 12.1. run-fast.sh có trách nhiệm gì?

~~~text
INPUT
  - source revision + base revision
  - changed files + impacted modules
  - security rule/profile version
  - scan policy + time budget

WORK
  - xác định thay đổi nhạy cảm
  - chạy Semgrep fast trên scope hợp lệ
  - chạy CodeQL PR profile nếu được quy định và đủ khả năng
  - chạy unit/contract tests cho impacted modules
  - chạy browser/API smoke an toàn nếu environment đủ điều kiện
  - thu kết quả tool và coverage

OUTPUT
  - result per tool: completed / incomplete / failed
  - findings new/existing + scan fingerprint
  - file/language/module coverage
  - security tests passed/failed
  - recommended deep escalation, nếu cần
~~~

**Nếu CodeQL bị skip có chủ đích** do chiến lược chỉ chạy theo lịch, phải xuất **not-scheduled-by-policy**, không giả ghi CodeQL PASS. Nếu job timeout, trạng thái phải là **INCOMPLETE/FAILED**, không diễn giải “0 findings”.

### 12.2. run-deep.sh có trách nhiệm gì?

~~~text
INPUT
  - trusted source revision + image digest
  - isolated staging deployment + auth profiles
  - approved target inventory (URL/method/role/tenant)
  - full ruleset/query suite, network/scan budget

WORK
  - xác minh staging đã deploy đúng image
  - quét SAST full scope theo cấu hình
  - kiểm tra DAST auth/crawler/API import coverage
  - chạy passive + approved active checks
  - chạy role/tenant/side-effect tests và browser flows
  - đối chiếu baseline/ruleset/revision, triage findings

OUTPUT
  - SAST report toàn phạm vi + extraction errors
  - DAST report + route/method/role coverage
  - alerts, false positives, needs-information, confirmed issues
  - tool failure/timeout/safety stop và lý do
  - cleanup result, artifact retention và next actions
~~~

Với các API tạo job, gửi email, chuyển tiền, xóa dữ liệu hoặc gọi webhook, **đừng cho active scanner tự do thử mọi method**. Chỉ dùng fixtures có thể hoàn nguyên, mock destinations và test plan được phê duyệt.

### 12.3. Phân biệt mã thoát lệnh với trạng thái đánh giá

Exit code của tool và **verdict bảo mật** là hai vấn đề:

- Tool hoàn thành, có findings: scan có thể **thành công về kỹ thuật nhưng không đạt security gate**.
- Tool không hoàn thành vì syntax/ruleset/build lỗi: **scan failure**, không có kết luận “không có lỗ hổng”.
- Scan bị dừng vì vượt phạm vi hoặc quá tải: **safety stop**, cần xử lý trước khi thử lại.
- Scan hoàn thành nhưng chỉ vào được login page: **coverage incomplete**, không thể đóng kiểm tra authenticated API.
- Không có finding trong phần được kiểm tra: **completed without findings**, không phải bảo đảm toàn bộ hệ thống an toàn.

Tầng orchestration cần đọc **report và metadata**, không chỉ nhìn lệnh trả exit 0 hay nonzero.

## 13. Khi nào cần nâng cấp fast thành deep có mục tiêu?

Làn nhanh không chỉ trả **pass/fail**. Nó còn có thể đề xuất **targeted deep investigation** khi thay đổi vượt ngưỡng rủi ro đã định.

### Một cây quyết định thực dụng

~~~mermaid
flowchart TD
    A["PR mới"] --> B["Inventory diff + module dependencies"]
    B --> C{"Có thay đổi authz, SSRF, serializer, query builder, crypto, gateway?"}
    C -->|Có| D["Must-run targeted SAST/contract/integration tests"]
    C -->|Không| E["Fast standard checks"]
    D --> F{"Bằng chứng đủ và test đạt?"}
    E --> F
    F -->|Không| G["Triaged finding hoặc needs information"]
    F -->|Có| H{"Có rule mới, dependency drift, logic ảnh hưởng rộng?"}
    H -->|Có| I["Schedule targeted deep hoặc release gate"]
    H -->|Không| J["Merge theo policy, vẫn có full scan định kỳ"]
    G --> I
~~~

Các dấu hiệu cần tăng độ sâu:

- **Đường taint/source–sink mới** đi qua nhiều modules hoặc sink có tác động cao.
- Thay middleware auth, phân quyền theo tenant/role, token/session, khóa ký hoặc secret management.
- Thay **request deserialization, SQL/NoSQL query builder, HTML raw rendering**, file upload hoặc URL importer.
- Thay **gateway/network policy/IAM** làm thay đổi phạm vi truy cập dù source không đổi.
- Thay dependency có lỗ hổng mới được công bố hoặc thay major version của security library.
- Scan nhanh thiếu coverage hoặc rule không hiểu framework mới.
- Phát hiện từ DAST hoặc vận hành cần xác minh trước một release quan trọng.

**Không phải mọi PR đều phải chờ full deep scan**, nhưng các thay đổi trọng yếu không nên được mặc định cho qua chỉ vì pipeline fast chuẩn không có rule phù hợp.

## 14. Lập ngân sách quét: thời gian, tài nguyên và an toàn

Tổng chi phí không chỉ là thời gian CPU của scanner:

\[
T_{\text{security feedback}} =
T_{\text{queue}} + T_{\text{setup}} + T_{\text{analysis}} +
T_{\text{tests}} + T_{\text{report}}
\]

Với DAST, cần thêm ngân sách **request, concurrency, dữ liệu fixture, cleanup** và tải lên server. Tốc độ quét phụ thuộc số endpoint, framework, DB, CSP/auth, mạng và sự ổn định của staging.

### Ví dụ ngân sách nội bộ giả định

| Hạng mục | Fast lane | Deep lane |
| --- | --- | --- |
| Thời gian mục tiêu | 8 phút | 90 phút |
| Semgrep | Rule ưu tiên/impacted scope | Full repository ruleset |
| CodeQL | PR profile nếu runner đáp ứng, nếu không scheduled/risk-triggered | Full configured analysis |
| Browser/API | 10–20 smoke cases an toàn | Ma trận route/role/tenant theo inventory |
| ZAP | Passive trên traffic smoke | Passive và active được duyệt theo scope |
| Tác động | Không chủ động thay dữ liệu ngoài fixture | Fixture riêng + reset + approval |
| Khi vượt budget | Báo INCOMPLETE và lý do, có escalation | Stop có kiểm soát, không tự retry gây tải |

**Các con số 8/90 phút và 10–20 cases chỉ là ví dụ để học cách đặt ngân sách**, không phải tiêu chuẩn hiệu suất hay yêu cầu của công cụ. Đội nên đo **thời gian queue, p50/p95 runtime, cache hit/miss, rate limit và tỷ lệ job lỗi**.

### Không tối ưu bằng cách “cắt mất bảo mật”

Có thể tối ưu:

- Cache dependencies và artifacts tin cậy khi không gây sai lệch security scan.
- Chia monorepo thành impacted modules nhưng giữ test xuyên service quan trọng.
- Chạy song song các job độc lập theo ngân sách runner.
- Tối ưu thứ tự quick rules để developer thấy vấn đề rõ sớm.
- Phân lịch deep jobs theo service, tránh dồn vào cùng staging.
- Giảm duplicate work bằng cách reuse artifact digest và inventory đã xác minh.

Không nên:

- Tắt các rule có giá trị cao chỉ vì chạy chậm, không có kế hoạch chạy bù.
- Coi bỏ qua CodeQL trên PR là “CodeQL đã pass”.
- Đánh dấu scan xanh khi test environment không sẵn sàng.
- Trộn kết quả từ revision khác vào một báo cáo mà không ghi provenance.
- Dùng dependency cache chưa được kiểm tra từ nhánh không tin cậy cho deep job có secrets.

## 15. Chính sách security gate: nhanh nhưng không đánh lừa

Một gate tốt phải xem **tình trạng thực thi**, **độ phủ** và **rủi ro đã triage**, không chỉ số lượng alerts.

### 15.1. Ma trận điều kiện

| Trạng thái run | Ý nghĩa | Gate mẫu |
| --- | --- | --- |
| **COMPLETED_NO_NEW_FINDINGS** | Scan đầy đủ theo profile, không có finding mới | Có thể PASS nếu các test/policy khác cũng đạt |
| **COMPLETED_WITH_FINDINGS** | Có findings cần triage, chưa chắc đã exploitable | Xử lý theo rule quality, severity và verdict |
| **VERIFIED_HIGH_RISK_ISSUE** | Vi phạm rủi ro cao đã được xác minh | BLOCK/APPROVAL theo release policy |
| **NEEDS_INFORMATION** | Còn thiếu evidence về một finding quan trọng | Yêu cầu review hoặc targeted testing |
| **INCOMPLETE_SAST** | Parse, extractor, ngôn ngữ, rule hoặc source scope thiếu | Không coi scan là PASS |
| **INCOMPLETE_DAST_AUTH** | Scanner không đăng nhập hoặc chỉ tới login | Chạy lại sau khi sửa fixture/session |
| **INCOMPLETE_DAST_SCOPE** | Route/method/role chưa được kiểm tra | Bổ sung coverage theo policy |
| **FAILED_TOOL_OR_ENV** | Scanner/runner/staging lỗi | Ghi failure, không suy “0 findings” |
| **STOPPED_FOR_SAFETY** | Vượt ngân sách, egress hoặc side effect ngoài dự kiến | Dừng, thông báo owner và xử lý trước retry |
| **RISK_ACCEPTED** | Ngoại lệ có quyền phê duyệt và hạn hiệu lực | Có thể có conditional pass theo policy |

**Không nhất thiết mọi WARNING của Semgrep đều chặn merge.** Một rule chỉ pattern innerHTML có thể tạo false positives; đội cần hiệu chuẩn rule và triage. Nhưng việc không muốn false positives không phải lý do **tắt tất cả high-confidence findings**.

### 15.2. Ví dụ policy ưu tiên

~~~text
PR fast lane:
  - Mọi scanner bắt buộc phải chạy thành công hoặc được đánh dấu
    skipped-by-approved-policy một cách rõ ràng.
  - Must-run regression/authorization tests không được fail.
  - Findings bảo mật mới đủ điều kiện chặn cần được review hoặc sửa.
  - Nếu thay authz/network boundary → chạy targeted tests theo ma trận.

Scheduled deep lane:
  - Phải đạt yêu cầu coverage đã phê duyệt, nếu không tạo coverage gap.
  - Findings thực được triage, gán owner và remediation SLA.
  - Những issue có ảnh hưởng release cần chặn mốc phát hành tiếp theo.
  - Những issue còn lại theo dõi thời hạn, không âm thầm bỏ qua.
~~~

**Đây là policy minh họa**, không phải chuẩn cố định. Tổ chức phải định nghĩa điều gì được xem là **high-confidence, critical, release-blocking và ngoại lệ hợp lệ** trước khi để pipeline tự đưa quyết định.

## 16. Báo cáo: một lần quét cần nhiều hơn số alerts

Mỗi run nên có **run manifest** hoặc metadata đủ để đối chiếu:

~~~yaml
security_run:
  id: "sec-demo-2026-014"
  mode: "fast"
  trigger: "pull-request"
  repository: "demo-platform"
  source_revision: "example-commit-sha"
  base_revision: "example-base-sha"

  tools:
    semgrep:
      status: "completed"
      profile: "fast-example-v2"
      scope: "impacted-modules"
      findings_new: 2
    codeql:
      status: "not-scheduled-by-policy"
      profile: "scheduled-deep"
    zap:
      status: "not-scheduled-by-policy"

  coverage:
    languages_expected: ["javascript", "java"]
    languages_scanned: ["javascript", "java"]
    changed_modules_checked: ["web", "customer-api"]
    required_tests_passed: true
    omitted_checks: ["full authenticated DAST"]

  triage:
    verdict: "review-required"
    confirmed_issues: 0
    needs_information: 2
    owner: "security-review"
    next_action: "Review two new Semgrep findings"
~~~

**Đây là schema nội bộ minh họa, không phải cấu hình native của Semgrep, CodeQL, ZAP hoặc GitHub Actions.** Tất cả ID, profile và số finding đều là dữ liệu giả. Trường **confirmed_issues: 0** ở đây không có nghĩa hai findings đã được kết luận false positive; chúng vẫn ở **needs_information**.

### Với deep run, thêm

- Staging deployment, image digest và source revision tương ứng.
- Danh sách target/operation, host và method được duyệt.
- Role/tenant/session profile đã dùng (không lưu credential).
- Thời điểm start/end, ZAP rule/config version, giới hạn request/concurrency.
- Số URL, operation và role **planned vs reached vs tested**.
- Scanner errors, timeouts, auth failures, policy stop và cleanup outcome.
- Report artifacts đã redacted, retention TTL và quyền truy cập.
- Issue IDs, owner, thời hạn sửa, bằng chứng retest và khác biệt so với lần trước.

### Không trộn dữ liệu của hai phiên bản

Nếu Semgrep/CodeQL chạy trên commit A nhưng ZAP chạy trên staging chứa commit B, có thể lưu chung một dashboard nhưng phải ghi rõ **hai nguồn dữ liệu khác phiên bản**. Không tự kết luận “SAST và DAST đều xác minh lỗi cùng chỗ” nếu chưa kiểm chứng mapping deployment → source.

## 17. Độ phủ và chất lượng kết quả

Chỉ số “500 endpoint được quét” có thể gây hiểu lầm nếu có 450 endpoint đều chuyển về login page. Cần đo độ phủ theo **đơn vị được phê duyệt và có ý nghĩa**.

### 17.1. Các mẫu số nên nêu rõ

| Chỉ số | Tử số | Mẫu số | Lưu ý |
| --- | --- | --- | --- |
| **SAST module coverage** | Module được phân tích thành công | Module bắt buộc theo plan | Không tính một module parse lỗi là covered |
| **Language coverage** | Ngôn ngữ được hỗ trợ và quét | Ngôn ngữ hiện có trong scope | Không suy số file từ tên extension một cách mù |
| **DAST operation coverage** | Operation/method đã kiểm thử đủ điều kiện | Operation/method theo inventory trong scope | Một URL có nhiều HTTP methods |
| **Role coverage** | Principal/role scenarios được chạy thành công | Scenarios cần kiểm thử | Chỉ login admin không đại diện USER |
| **Scheduled completion** | Deep runs hoàn tất đủ điều kiện | Deep runs dự kiến trong kỳ | Missed cron/timeout không tính hoàn tất |
| **Triage completion** | Findings đã có verdict | Findings phải review | Không gộp needs information vào false positive |

Một tỷ lệ minh họa:

\[
\text{Operation coverage} =
\frac{\text{Số operation đã kiểm thử hợp lệ}}
{\text{Số operation trong scope được phê duyệt}} \times 100\%
\]

Ví dụ có 80 operations được phê duyệt nhưng chỉ 56 tới được với đúng auth/test, coverage hợp lệ là **70%**, không phải 100% chỉ vì ZAP trả “scan completed”.

**Coverage không phải xác suất không có lỗ hổng.** Nó chỉ cho biết **phạm vi nào đã được chạm tới** theo cách đo đã định nghĩa. Cần thêm khả năng phát hiện của rule, chất lượng fixture và độ sâu test.

### 17.2. Chỉ số vận hành đáng theo dõi

- **Fast feedback p50/p95:** từ PR update tới kết quả gate.
- **Scan completion rate:** số runs thành công trên tổng số runs dự kiến.
- **Finding triage latency:** thời gian từ alert tới verdict.
- **Time to remediate:** thời gian từ xác minh issue tới fix đã retest.
- **False-positive rate:** tỷ lệ alerts kết luận false positive trong tập đã triage có đủ thông tin.
- **Coverage gaps:** module/role/operation bị bỏ sót và số ngày chưa được kiểm tra.
- **Risk exposure age:** thời gian issue còn mở theo mức tác động.
- **Cost per useful finding:** runner time và thời gian review đối chiếu issue đã xác minh, dùng thận trọng.

**Không dùng duy nhất số lượng finding giảm** làm KPI: alert có thể giảm khi ruleset bị tắt, files bị exclude, build lỗi hoặc DAST không còn đăng nhập được.

## 18. Phân loại cảnh báo sai trong hai làn

Fast lane thường ưu tiên rule ít nhiễu; deep lane có thể chấp nhận một số rule rộng hơn để khám phá. Tuy nhiên cần **đường xử lý chung**:

1. Lưu rule ID, tool/version, commit, file/line hoặc URL/method/role, message và evidence.
2. Xác định nguồn dữ liệu, sink và các biện pháp kiểm soát trước đó.
3. Với SAST, xem taint/source/sink path, framework models và sanitizer.
4. Với DAST, xem HTTP request/response, auth state, fixture, side effect và độ phủ.
5. Phân loại **true positive / false positive / needs information / duplicate / not applicable** với lý do.
6. Nếu false positive lặp lại, cải thiện rule, custom model hoặc suppression **hẹp, có owner và expiry khi phù hợp**.
7. Nếu true positive, sửa nguyên nhân gốc và thêm regression test.
8. Sau sửa, so kết quả trên commit/deploy mới với **cùng profile và phạm vi** khi có thể.

### Một số tình huống

| Kết quả | Kết luận không hợp lệ | Điều cần kiểm chứng |
| --- | --- | --- |
| Semgrep báo innerHTML ở file vừa đổi | “Chắc chắn exploitable XSS” | Giá trị có từ user không? Có sanitizer? DOM context gì? |
| CodeQL báo source→SQL sink | “Đường này chắc đã chạy trên staging” | Revision/route/permission, parameter binding thực |
| ZAP thấy marker trong response | “Đã có XSS” | Marker được escape hay parse thành HTML? |
| ZAP active không báo SQLi | “CodeQL là false positive” | Test có tới đúng sink, role/fixture/rule có phù hợp? |
| Quét sâu tạo 50 alerts mới sau rule upgrade | “50 lỗi code mới xuất hiện” | Alerts mới do query/ruleset hay thay code? |
| Fast run không có alert nhưng parse lỗi | “PR sạch” | Phải báo incomplete và xử lý scanner failure |

**False positive khác risk accepted**. Một vấn đề thật được đội phê duyệt chấp nhận rủi ro vẫn phải có owner, điều kiện, hạn và theo dõi; không được sửa trạng thái thành false positive để làm dashboard đẹp.

## 19. Quy trình retest và quan hệ giữa fast/deep

Một finding nghiêm trọng có thể được phát hiện trong deep scan hôm thứ Ba. Developer sửa vào PR hôm thứ Tư. **Không chờ đến lịch thứ Ba tuần sau** nếu fix cần được xác minh trước release.

~~~mermaid
flowchart LR
    A["Deep finding được xác minh"] --> B["Issue + root cause + owner"]
    B --> C["PR fix + fast SAST/unit"]
    C --> D["Targeted integration/browser/DAST retest"]
    D --> E{"Đúng code và runtime behavior đã sửa?"}
    E -->|Không| C
    E -->|Có| F["Verified fixed, giữ audit trail"]
    F --> G["Deep scheduled tiếp tục phát hiện hồi quy"]
~~~

### Retest phải kiểm tra ít nhất ba điều

1. **Code condition:** source/sink hoặc policy sai đã được thay bằng biện pháp thực, không phải chỉ né rule.
2. **Runtime behavior:** ở đúng endpoint/role/tenant và dữ liệu thử, hành vi vi phạm không còn.
3. **Coverage/provenance:** tool chạy đủ, trên đúng **commit và deployment của fix**, không phải bản cũ.

Ví dụ lỗi phân quyền dọc: sau khi thêm check quyền cho POST /api/admin/reports/jobs, retest USER không chỉ yêu cầu HTTP 403, mà còn phải xác minh **không job nào được tạo trong queue**; ADMIN hợp lệ vẫn tạo được đúng job fixture.

### Nếu fix liên quan helper chung

Một helper tạo HTML, query SQL, import URL hoặc kiểm tra permission có thể được nhiều route dùng chung. Retest **tất cả caller/operations trong phạm vi ảnh hưởng** chứ không chỉ URL đầu tiên tìm thấy.

## 20. Bài tập tình huống: PR nhỏ, phạm vi tác động lớn

Một nhóm phát triển dịch vụ thương mại có các thay đổi sau:

| Thay đổi | Mô tả | Gợi ý kiểm thử |
| --- | --- | --- |
| C-01 | Sửa CSS màu nút ở web frontend | Fast SAST theo policy + UI smoke nhỏ |
| C-02 | Sửa helper HTML render thông báo | Fast XSS rule + DOM regression; có thể mở rộng browser flows |
| C-03 | Sửa middleware role/tenant trong API | Fast + **must-run authorization matrix** và side effect checks |
| C-04 | Thay shared JDBC query builder | Fast + CodeQL/taint khi khả dụng + integration tests trên caller |
| C-05 | Sửa API import ảnh từ URL | Fast + mocked redirect/DNS/egress tests; targeted deep trước release |
| C-06 | Đổi API gateway cookie settings | Config scan + staging header/session tests |
| C-07 | Update dependency authentication library | SCA + regression + risk-based deep scope |

Giả định đội có lịch deep SAST hằng đêm và deep DAST hằng tuần trên staging cô lập.

### Câu hỏi

1. C-01 có cần full ZAP active scan cho mọi route ngay trong PR không?
2. C-03 chỉ chạy Semgrep trên file middleware vừa đổi có đủ không?
3. C-04 có thể chỉ quét các dòng được sửa nếu CodeQL cần đường xuyên nhiều tệp không?
4. C-05 có thể chờ cron tuần sau nếu release diễn ra ngày mai không?
5. C-06 không sửa source code Java nên có thể bỏ toàn bộ bảo mật không?
6. Nếu scheduled ZAP mất auth và báo 0 alerts, pipeline nên ghi gì?
7. Khi cập nhật ruleset Semgrep làm số finding tăng, có nên coi tất cả là lỗi vừa được developer tạo không?

### Đáp án tham khảo

**1.** Không mặc định. C-01 có thể dùng fast profile; full active DAST nên theo lịch/mốc rủi ro và phạm vi có quyền, không phụ thuộc mọi PR CSS.

**2.** Không đủ. Thay auth middleware có thể làm thay đổi quyền của nhiều endpoint dù route code không đổi. Cần kiểm thử role/tenant/operation, bao gồm side effect của thao tác bị cấm.

**3.** Không nên cắt mù. CodeQL và các phân tích dataflow cần mô hình các tệp nguồn, lan truyền và sink; có thể phân tích toàn scope rồi hiển thị finding ảnh hưởng bởi PR.

**4.** Nếu release sắp diễn ra và thay đổi liên quan SSRF/network boundary, nên chạy **targeted deep** trên mock lab trước release, không dùng cron tuần sau làm lý do bỏ qua.

**5.** Không. Cookie attributes/header có thể được đặt ở gateway; cần kiểm tra configuration và runtime response.

**6.** Ghi **INCOMPLETE_DAST_AUTH** hoặc failure phù hợp, không ghi completed-no-findings/PASS cho phần cần authenticated scanning.

**7.** Không. Phải so cùng ruleset/version/scope, phân biệt alerts mới do quy tắc với lỗi do code mới, triage từng finding.

### Bài tập mở rộng: viết policy theo nhịp

Tạo bảng với các cột:

~~~text
Trigger | Changed scope | Risk tier | Fast checks | Required targeted checks
Deep schedule | Staging prerequisite | Timeout/RPS budget
Coverage acceptance | Owner | Failure state | Retest policy
~~~

Với mỗi trigger, hãy mô tả **vì sao** chọn phép kiểm tra và **khi nào bắt buộc nâng mức**. Một bài làm tốt sẽ không coi “chỉ chạy vào ban đêm” là lý do cho qua thay đổi authz hoặc đích mạng có tác động cao.

## 21. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chạy full active ZAP cho mọi PR | Chậm, gây side effect hoặc tải ngoài phạm vi | Quick safe tests; deep DAST được duyệt |
| Chỉ quét changed files cho mọi loại rule | Mất source/sink ở file cũ | Phân biệt scan diff, analyze full và diff alerts |
| Coi PR alerts là CodeQL chỉ phân tích diff | Hiểu sai giới hạn/coverage | Ghi analysis scope và UI filtering riêng |
| Bỏ qua authz tests khi chỉ một middleware đổi | Rò quyền ở nhiều endpoints | Impact/risk-based test selection |
| Bỏ scheduled deep nếu fast scan xanh | Lỗ hổng lịch sử và drift không được kiểm tra | Lịch deep độc lập |
| Coi 0 findings là bảo mật hoàn hảo | Bỏ qua rule gaps hoặc auth failure | Báo coverage, trạng thái tool và triage |
| CodeQL build fail mà gate vẫn xanh | Không phân tích được code | INCOMPLETE_SAST/TOOL_FAILURE |
| ZAP mất phiên nhưng báo đủ URL | Quét login page thay chức năng | Kiểm tra role/session và authenticated coverage |
| Deep scan trên staging chung đang migration | Kết quả nhiễu, tác động dữ liệu | Isolated staging, schedule và reset |
| Không ghim revision/deploy | Ghép sai SAST/DAST của hai bản | Commit ↔ image digest ↔ deployment |
| Dùng production token trong PR job | Rò credentials qua untrusted code | Token tối thiểu, tách job/approval |
| Chỉ so số alert mà không so rule version | Tưởng code tốt/xấu do scanner thay đổi | Lưu ruleset/tool version và baseline |
| Tự cập nhật baseline để làm xanh PR | Hợp thức hóa vấn đề chưa triage | Review/approval và baseline bất biến |
| Tắt rule quá nhiễu mà không thay thế | False negatives | Tuning và theo dõi coverage |
| Fast pass nhưng không kiểm tra cron deep lỗi | Lỗi tồn đọng không bị phát hiện | Scheduled completion alert/owner |
| Fix khẩn cấp nhưng chờ lịch tuần sau để retest | Release khi chưa được xác minh | Trigger targeted retest ngay trên bản sửa |
| Lưu raw ZAP history chứa session trong artifact | Lộ secret | Redact, access control, TTL retention |

## 22. Checklist trước khi vận hành hai làn quét

**Kiến trúc và trigger**

- [ ] Có mục tiêu và SLA phản hồi riêng cho **fast** và **deep**.
- [ ] Đã xác định PR, merge, schedule, release và risk-triggered events.
- [ ] Có danh sách thay đổi nhạy cảm bắt buộc targeted tests/deep escalation.
- [ ] Phân biệt scan changed files, full analysis và chỉ hiển thị alerts mới.
- [ ] Có ownership/module mapping, dependency graph và những vùng shared code.
- [ ] Lịch theo timezone chính xác; có concurrency, timeout và missed-run alerts.

**SAST**

- [ ] Semgrep có fast/deep profiles, rule IDs và versions rõ.
- [ ] CodeQL có ngôn ngữ/build/query scope phù hợp từng event.
- [ ] Không bỏ code path liên hàm chỉ vì sink/source ở file không đổi.
- [ ] Có baseline/fingerprint và lịch sử triage được kiểm soát.
- [ ] Errors, exclusions, module coverage và parse/extractor status được lưu.

**DAST**

- [ ] Fast DAST chỉ gồm API/browser smoke và passive observation trong scope an toàn.
- [ ] Deep DAST có staging cô lập, dữ liệu tổng hợp và phê duyệt cho active scan.
- [ ] Có API inventory, role/tenant matrix, session validation và request budget.
- [ ] Mọi redirect ra ngoài scope được kiểm soát; side effects có fixture và cleanup.
- [ ] Có bằng chứng operation/method/role thực sự được kiểm tra, không chỉ số URL.
- [ ] Tool failure, lost authentication và safety stop không được coi là kết quả sạch.

**CI security và báo cáo**

- [ ] Quyền CI tối thiểu, PR không tin cậy không lấy được secrets.
- [ ] Tool/actions/images được ghim phiên bản và bảo vệ cấu hình workflow.
- [ ] Báo cáo gắn commit, image digest, deployment, ruleset và scan profile.
- [ ] Findings, coverage, triage verdict và remediation status được lưu riêng.
- [ ] Có owner/alert khi deep job không chạy hoặc không đạt độ phủ.
- [ ] Artifacts và HTTP traffic đã khử token/PII, có RBAC và retention policy.
- [ ] Security gate phân biệt scan success, findings, incomplete và accepted risk.
- [ ] Issue quan trọng được targeted retest ngay sau fix, không phải chờ cron.

## Ghi nhớ

**Quét nhanh theo thay đổi** giúp phát hiện sớm và giảm độ trễ PR; **quét sâu theo lịch** bổ sung độ phủ toàn mã, nhiều role/operation và những rủi ro có thể xuất hiện dù file không đổi. Với **Semgrep**, cần phân biệt pattern, taint và ruleset nhanh/sâu; với **CodeQL**, phân biệt phân tích chương trình với cách PR chỉ hiển thị finding mới; với **ZAP**, phân biệt passive scan với crawl/active traffic và luôn đặt ranh giới staging, dữ liệu, quyền cùng ngân sách. Không thể kết luận an toàn chỉ từ “0 findings”, đặc biệt khi scanner lỗi, scan thiếu file hoặc DAST mất xác thực. Một CI/CD có trách nhiệm sẽ lưu **revision, phạm vi, kết quả, độ phủ, trạng thái hoàn thành và bằng chứng retest**, biết nâng sâu khi thay đổi nhạy cảm và xử lý findings theo tác động thực thay vì chỉ theo số lượng cảnh báo.
