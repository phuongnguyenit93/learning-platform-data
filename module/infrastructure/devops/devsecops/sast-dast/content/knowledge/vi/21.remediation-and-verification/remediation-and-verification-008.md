# Chạy lại SAST và DAST trên phiên bản đã khắc phục

Một nhóm phát triển xử lý cảnh báo SQL injection bằng cách thay nối chuỗi SQL thành truy vấn có tham số. Pull request được merge, Semgrep báo không còn finding, OWASP ZAP chạy lại trên staging và cho kết quả `0 alerts`. Nhóm muốn chuyển ticket sang **Verified Fixed**. Tuy nhiên, kiểm tra lại cho thấy ZAP đang gọi bản triển khai của tuần trước, còn CodeQL phân tích database tạo từ một commit khác. Tình huống này minh họa lỗi thường gặp: **kết quả quét sạch không phải bằng chứng sửa lỗi thành công nếu chưa xác minh đối tượng và điều kiện kiểm thử**.

Trong module **DEVSECOPS_SAST_DAST**, **SAST** (như Semgrep, CodeQL) dùng bằng chứng về mã, dữ liệu đi qua hàm và sink; **DAST** (như OWASP ZAP) quan sát hành vi của ứng dụng đang chạy. Sau một bản vá, hai kỹ thuật bổ trợ nhau nhưng **không thay thế nhau**. SAST có thể cho thấy kiểu xây dựng SQL đã được sửa ở đúng callsite; DAST có thể chứng minh một luồng HTTP hợp lệ vẫn hoạt động và các negative controls không gây tác dụng ngoài ý muốn. Cả hai đều có giới hạn về rule, code coverage, session, môi trường và khả năng tái hiện hành vi.

Bài thuộc chương **Khắc phục và xác minh** và hướng dẫn quy trình từ **finding đã được xác nhận → bản sửa được review → chạy lại SAST → triển khai đúng artifact → chạy lại DAST trong phạm vi được phép → kiểm tra hồi quy → lưu bằng chứng và quyết định đóng finding**. Mọi ví dụ dùng repository giả định, dữ liệu synthetic và lab/staging đã được cấp quyền; không quét mục tiêu ngoài phạm vi hay cố tạo tải/tác động phá hủy trong môi trường thật.

> **Nguyên tắc:** “Finding không còn xuất hiện” là một **quan sát**. “Đã khắc phục và xác minh” là một **kết luận có điều kiện**, cần bằng chứng về sửa nguyên nhân, đúng phiên bản, kiểm thử hợp lệ, không hồi quy và các giới hạn còn lại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **fix implemented**, **merged**, **built**, **deployed**, **SAST retested**, **DAST retested** và **verified fixed**.
2. Tạo chuỗi truy vết **finding ID → nguyên nhân → fix commit → build/container digest → staging deployment → SAST/DAST run IDs → quyết định đóng**.
3. Chạy lại Semgrep/CodeQL đúng **mã và ruleset**, đối chiếu finding gốc cùng kết quả phân tích toàn bộ/đích danh; nhận biết rule drift và extraction incomplete.
4. Kiểm tra ZAP chạy trên **bản triển khai đã sửa**, đúng URL, route, role, tenant, phiên, dữ liệu và business state.
5. Xây bộ **positive, negative, regression và safety controls** để tách rủi ro đã sửa khỏi request bị chặn sớm hoặc công cụ không kiểm tra đúng nhánh.
6. Diễn giải các trường hợp SAST/DAST **đồng thuận, bất đồng hoặc thiếu độ bao phủ** mà không nhầm false positive, false negative và not tested.
7. Xác minh những nhóm sửa lỗi cụ thể: SQL injection, XSS, BOLA/IDOR, CSRF, cấu hình và dependency-related issues.
8. Thiết kế **quality gate CI/CD** và hồ sơ bằng chứng tái kiểm tra phục vụ reviewer, release owner và kiểm toán.

## 2. Quy trình retest: thay đổi mã không phải đồng nghĩa sửa lỗi đã được xác minh

### 2.1. Sáu trạng thái cần tách bạch

| Trạng thái | Câu hỏi cần trả lời | Bằng chứng điển hình | Chưa chứng minh được gì? |
| --- | --- | --- | --- |
| **FIX_PROPOSED** | Đã có phương án sửa nguyên nhân? | PR, threat hypothesis, code diff | Bản vá chưa chắc đúng |
| **FIX_IMPLEMENTED** | Đã sửa code/config và thêm test? | Fix commit, code review, test output | Code chưa chắc được deploy |
| **FIX_MERGED** | Commit đã nằm trên nhánh/release đúng? | Merge commit, release tag | Deployment chưa chắc dùng commit ấy |
| **SAST_RETESTED** | Scanner phân tích bản đã sửa với rule/context phù hợp? | Semgrep JSON, CodeQL SARIF, build/extraction metadata | Runtime có thể chưa được thử |
| **DAST_RETESTED** | Ứng dụng bản sửa đã được kiểm tra trong ngữ cảnh có ý nghĩa? | Image digest, ZAP History, auth canary, assertions | Mã và cấu hình khác ngoài scope có thể còn lỗi |
| **VERIFIED_FIXED** | Có đủ bằng chứng nguyên nhân đã được xử lý và không phá luồng hợp lệ theo policy? | Bản vá + test + scan + reviewer decision | Không bảo đảm toàn bộ ứng dụng không còn lỗ hổng |

Ở một số tổ chức, kiểm chứng loại lỗi có thể hoàn tất bằng SAST và integration test nếu không tồn tại đường DAST tương ứng. Tuy nhiên, khi **mục tiêu bài học là chạy lại cả SAST và DAST**, cần ghi rõ lớp nào đã chạy, lớp nào không áp dụng hoặc chưa đủ điều kiện. Không ép một trạng thái `PASS` cho kỹ thuật chưa thực thi.

### 2.2. Sơ đồ chuỗi xác minh

```mermaid
flowchart TD
    A[Finding đã triage / hypothesis rõ] --> B[Root cause + phạm vi ảnh hưởng]
    B --> C[Fix commit + security regression tests]
    C --> D[Build / test artifact có digest]
    C --> E[Semgrep / CodeQL rerun đúng revision]
    D --> F[Deploy staging cô lập, xác minh image digest]
    F --> G[DAST preflight: health, auth, fixture, route]
    G --> H{Preflight đạt?}
    H -->|Không| X[INCOMPLETE: sửa setup, không claim fixed]
    H -->|Có| I[ZAP scoped scan + functional/security assertions]
    E --> J[Đối chiếu baseline và source-to-sink]
    I --> K[Kiểm tra state, health, cleanup]
    J --> L[Evidence bundle + findings triage]
    K --> L
    L --> M{Đủ oracle và không hồi quy?}
    M -->|Có| N[VERIFIED_FIXED theo scope và policy]
    M -->|Không| O[NEEDS_REVIEW / REOPEN / COVERAGE_GAP]
```

Những mũi tên thể hiện mối phụ thuộc logic, không có nghĩa phải chạy tuần tự mọi job. SAST và build có thể chạy song song; quan trọng là các artefact **đều tham chiếu đúng revision và run context**.

### 2.3. Ba loại câu hỏi khi retest

1. **Code-level:** đường xử lý nguy hiểm trong mã đã được loại bỏ/thay bằng biện pháp đúng sink chưa?
2. **Runtime-level:** trên deployed build tương ứng, request hợp lệ có đi tới tính năng cần thử và ứng dụng phản ứng đúng trước biến thể input/role hay không?
3. **Release-level:** thay đổi đã được kiểm tra hồi quy, giám sát, rollback và phê duyệt cho phạm vi release chưa?

Ví dụ, sửa SQL injection bằng parameter binding là bằng chứng mạnh ở tầng code. Nhưng nếu chạy ZAP bằng user đã hết hạn session và nhận trang login, **DAST chưa kiểm tra được SQL sink**. Ngược lại, một endpoint trả 200 với keyword bình thường **không chứng minh** driver đã bind an toàn.

## 3. Chuẩn bị finding trước khi chạy lại

### 3.1. Hồ sơ finding gốc phải đủ cụ thể

Không thể thiết kế retest tốt cho mô tả chung như “API có lỗi bảo mật”. Tối thiểu cần:

| Thuộc tính | Ví dụ giả định | Vai trò |
| --- | --- | --- |
| Finding ID | `F-SQL-042` | Khóa liên kết tất cả lần chạy |
| Loại/hypothesis | Request keyword vào SQL text | Biết oracle phải xác minh |
| Source | `POST /api/reports/preview`, `filter.keyword` | Vị trí input được thử |
| Sink | `JdbcTemplate.queryForList(sql)` | Điểm thực thi cần kiểm chứng |
| Điều kiện | Alice, REPORT-A, tenant A, trạng thái ACTIVE | Tránh scan không vào nhánh |
| Bằng chứng trước sửa | SAST trace + DAST/coded integration test | So sánh hợp lý |
| Môi trường/build trước | Commit/artefact cũ, scan run IDs | Xác định baseline |
| Expected remediation | SQL cố định + bind parameter | Tiêu chí sửa nguyên nhân |
| Related paths | Report export, scheduled preview nếu cùng helper | Tránh sửa một endpoint bỏ sót callsite |
| Owner và hạn xử lý | Team được giao | Có trách nhiệm |

Đừng lưu raw credential, response người dùng thật hoặc payload nhạy cảm trong bảng chung. Nếu bằng chứng request cần được giữ, dùng artifact storage hạn chế và bản redacted liên kết qua ID.

### 3.2. Xác định nguyên nhân gốc trước khi chọn test

Ví dụ DAST báo SQL injection ở `POST /reports/preview`. Nguyên nhân có thể là **nối keyword vào SQL text**, không phải chỉ “không filter ký tự dấu nháy”. Nếu fix đơn thuần xóa một số ký tự đặc biệt, có thể không xử lý mọi đường mã hoặc input khác.

**Tiêu chí sửa** nên xuất phát từ **cơ chế sink**:

- SQL value được truyền bằng **bind parameter**, không nối vào cấu trúc query;
- SQL identifier như tên cột/sort dùng **allowlist mapping** vì không thể bind identifier như một value thông thường;
- HTML text dùng output encoding/DOM API phù hợp thay vì thay ngẫu nhiên chuỗi;
- file/path được ràng trong thư mục/chính sách và xác minh resource;
- permission dựa trên **authenticated subject, tenant và object policy**, không dựa hoàn toàn client ID.

Lúc kiểm chứng, xem **toàn bộ đường source → validation → service → sink**, không chỉ đoạn diff có tên hàm gợi ý “safe”.

### 3.3. Lập kế hoạch test trước khi sửa code để tránh thiên kiến

Viết trước:

1. **Positive control:** request và identity hợp lệ vẫn hoàn thành nghiệp vụ sau fix.
2. **Security negative control:** hành vi không được phép phải bị chặn hoặc dữ liệu phải được xử lý như giá trị, không đổi ý nghĩa điều khiển.
3. **Boundary cases:** đầu vào hợp lệ đặc biệt, role/tenant khác, edge schema và workflow state.
4. **Regression:** endpoint lân cận/shared helper không bị hỏng, khả năng tương thích cần giữ.
5. **Evidence oracle:** điều kiện nào đủ để nói “đã xử lý nguyên nhân”, điều kiện nào báo incomplete.
6. **Stop/cleanup:** giới hạn rate, không làm hỏng dữ liệu, sandbox cho thao tác có tác dụng phụ.

Một test viết sau khi biết scanner “0 alerts” dễ bị lựa chọn chỉ những trường hợp đẹp. Kế hoạch test và owner approval được ghi từ sớm giúp reviewer thấy những trường hợp không thuận lợi đã được cân nhắc.

## 4. Chứng minh SAST đã phân tích đúng phiên bản sửa

### 4.1. Khóa revision và ruleset

Để so trước/sau, cần ghép những thứ:

```text
Before:
  source_commit = C_old
  semgrep_version = S_old
  semgrep_rules_digest = R_old
  codeql_version = Q_old
  codeql_query_pack = P_old
  source/module scope = SRC_old

After:
  source_commit = C_fix
  semgrep_version = S_fix
  semgrep_rules_digest = R_fix
  codeql_version = Q_fix
  codeql_query_pack = P_fix
  source/module scope = SRC_fix
```

Nếu ruleset/tool/scope thay đổi, kết quả **không còn so sánh trực tiếp** chỉ bằng số alert. Ghi sự thay đổi, có thể chạy một **đối chứng cùng ruleset trên cả hai revisions** nếu cần so sánh riêng hiệu quả fix; việc này phải được phép và không ghi đè bản report trước.

### 4.2. Semgrep: tìm lại cùng rule và cùng sink

Ví dụ trong repository lab có file rule nội bộ đã xác minh:

```bash
# Lệnh minh họa, không phải lệnh đã chạy trong bài.
# Output nằm ở vùng bảo vệ; không chứa secret trong đường dẫn.
semgrep scan \
  --config .semgrep/security.yml \
  --json \
  --output semgrep-after.raw.json \
  .
```

Khi đọc report, kiểm tra **rule ID gốc**, file/callsite bị ảnh hưởng, các finding tương đồng còn ở helper khác, lỗi parse, file exclusions và scanner version. Việc finding ID/fingerprint thay sau refactor không nhất thiết nghĩa nguy cơ đã biến mất: có thể chỉ dời dòng, đổi tên file hoặc thay biểu diễn source/sink.

**Một kết quả Semgrep không còn match** là một điểm dữ liệu; muốn xác nhận, đọc code sau fix và kiểm tra rule còn phân tích được đúng cấu trúc. Nếu rule chỉ nhận dạng mẫu cú pháp cũ mà chưa mô hình wrapper mới, detector có thể bỏ sót đường nguy hiểm.

### 4.3. CodeQL: xác minh database/extraction và data flow

CodeQL thường cần database được tạo từ đúng source và build mode phù hợp ngôn ngữ. Với Java, chỉ xuất SARIF từ một database cũ có thể tạo cảm giác scan thành công mà thực tế là phân tích **mã trước fix**. Cần ghi **database creation/build log, source commit và modules được extract**.

Ví dụ khi database đã được tạo **đúng C_fix**:

```bash
# Ví dụ, đường database và query suite được chuẩn bị riêng.
codeql database analyze ./codeql-db-fix \
  ./queries/security-suite.qls \
  --format=sarif-latest \
  --output=codeql-after.raw.sarif
```

Không mặc định file suite, database hoặc các dependency có sẵn. Nếu extraction chỉ bao phủ một phần modules, báo **ANALYSIS_INCOMPLETE** chứ không gắn `0 results` là pass.

### 4.4. Tìm chính xác source-to-sink đã được cắt đứt thế nào

Ví dụ trước fix, CodeQL thấy:

```text
request.filter.keyword
  → ReportController.preview
  → ReportService.search
  → string concatenation into SQL statement
  → JDBC execution
```

Sau fix, cần xác minh:

- query text **không còn nhận cấu trúc từ keyword** ở đường đó;
- database driver nhận keyword như **bind value**;
- caller khác dùng chung helper không còn gọi phiên bản cũ;
- không chuyển injection sang tầng khác bằng string format/template;
- query dùng dynamic sort/table vẫn được allowlist riêng.

Nếu SAST vẫn báo, **không tự suppress chỉ để release xanh**. Đọc lý do: rule chưa nhận barrier mới (có thể false positive), hoặc có một đường thật chưa sửa (confirmed/needs review). Nếu scan không báo nhưng code review vẫn thấy chuỗi SQL bị nối, ưu tiên **bằng chứng mã** và cải thiện rule.

### 4.5. Kiểm tra mức độ bao phủ thay vì chỉ đếm alert

| Dấu hiệu | Diễn giải đúng |
| --- | --- |
| Semgrep 0 findings ở file đã được quét với rule phù hợp | Không còn match của rule trong phạm vi này; vẫn cần code review |
| Semgrep 0 findings vì exclude module | **Not analyzed**, không phải fixed |
| CodeQL 0 results khi database extraction fail | **Analysis incomplete** |
| CodeQL vẫn báo raw query ở helper khác | Cần triage/khắc phục đường còn sót |
| CodeQL báo query đã bind values nhưng rule không nhận wrapper | Có thể **false positive cụ thể**, cần bằng chứng API/driver |
| Trước/sau dùng rulepack khác nhau | Cần ghi rule drift, không dùng số alerts để suy fix |

## 5. Chứng minh DAST chạy trên đúng artifact đã sửa

### 5.1. Phân biệt source commit và deployed build

Với DAST, thông tin quyết định là **server đang thực thi artifact nào**. Một commit đã merge không chứng minh cluster/staging đã triển khai phiên bản tương ứng; rolling deployment hoặc nhiều replicas cũng có thể khiến các request vào nhiều revisions.

Chuỗi cần đối chiếu:

```mermaid
flowchart LR
    C[Fix commit C_fix] --> B[CI build ID + immutable digest D_fix]
    B --> R[Artifact registry]
    R --> DEP[Staging deployment/replica IDs]
    DEP --> GW[Approved gateway/ingress]
    GW --> H[DAST target hostname]
    H --> Z[ZAP requests + request/trace IDs]
```

Nếu không có bằng chứng liên kết commit→digest→deployment→request, **không được tự ghi “DAST verified C_fix”**. Một số hệ thống dùng release version endpoint hoặc deployment metadata an toàn; tránh tiết lộ nội bộ công khai chỉ để lộ build ID.

### 5.2. Preflight cho ZAP sau fix

| Kiểm tra | Ví dụ | Vì sao |
| --- | --- | --- |
| Host và môi trường | `orders.staging.example.test` thuộc allowlist | Tránh quét nhầm production/host ngoài quyền |
| Build/artifact | Image digest thật khớp D_fix | Đảm bảo code sửa đang chạy |
| Health | Readiness và dependency trong trạng thái chuẩn | Phản hồi 500/timeout không làm sai test |
| User/role/tenant | Alice test trong tenant A | Đúng nhánh quyền |
| Authentication | `GET /api/me` trả subject/role đúng | Tránh redirect login 200 |
| Fixture | REPORT-A ACTIVE, dữ liệu giả | Tránh 404/409 trước SQL sink |
| Request contract | Method/Content-Type/JSON schema đúng | Tránh 400/415/422 trước service |
| Scope/active profile | Route, rate, concurrency, limits được duyệt | Không gây tác động ngoài ý muốn |
| Baseline | Positive control trả đúng schema và dữ liệu giả | Chứng minh chức năng còn hoạt động |
| Postflight | Health, integrity, cleanup | Phát hiện side effect/hỏng fixture |

Nếu một điều kiện thiết yếu sai, **không chạy active scan tiếp cho endpoint đó**. Một lượt ZAP có exit code 0 và `0 alerts` khi thiếu phiên chỉ chứng minh công cụ đã thực thi theo cấu hình hiện có, không chứng minh injection đã được thử.

### 5.3. ZAP History và trạng thái quét

Khi đọc History, phân biệt:

- request **đã gửi** theo method/URL/header;
- request **đến route đúng** hay bị rewrite/login/fallback;
- request **authenticated** có role/tenant như kế hoạch;
- request **tới nhánh cần kiểm tra** bằng response/assertion/trace được phép;
- một loại phép kiểm tra **passive, active hoặc kiểm thử đối chứng** đã thực sự chạy.

ZAP Sites tree có path không chứng minh mọi parameter được kiểm tra. Trình duyệt/API runner đi qua ZAP proxy tạo lịch sử traffic thật, nhưng history tự nó không đồng nghĩa scanner đã xác minh điểm yếu ở sink.

### 5.4. Retest không có nghĩa tăng cường khai thác

Mục tiêu là kiểm chứng **control đã được sửa** trong môi trường có quyền và không gây tác động ngoài ý muốn. Không cần cố “bẻ” ứng dụng tới mức có khai thác thật trên production mới được đóng finding. Có thể dùng:

- integration test với repository/driver assertions;
- browser DOM assertions cho XSS;
- fixture tenant A/B cho authorization;
- request thiếu/sai CSRF token với state integrity;
- ZAP kiểm tra trong scope và rate được duyệt;
- telemetry/traces minh họa nhánh gọi đã đi qua.

Khi biết có lỗi nghiêm trọng ở staging, có thể **dừng quét và sửa theo code evidence**, không cần tăng tải hoặc mở rộng payload.

## 6. Trường hợp xuyên suốt: sửa SQL injection trong Spring JDBC

### 6.1. Mô hình lỗi trước sửa

Ứng dụng demo có endpoint `POST /api/reports/preview`. User Alice được phép tạo bản preview cho REPORT-A thuộc tenant A. Request hợp lệ dùng JSON:

```http
POST /api/reports/preview HTTP/1.1
Host: reports.staging.example.test
Content-Type: application/json
Cookie: SESSION=<lab-session-handled-securely>
X-CSRF-TOKEN: <lab-token-if-required>

{
  "reportId": "REPORT-A",
  "filter": {
    "keyword": "hàng mẫu",
    "startDate": "2026-01-01",
    "endDate": "2026-12-31"
  }
}
```

Giả sử khi đạt authentication, authorization, schema, owner và workflow state, service gọi:

```java
// Code rủi ro trước sửa (chỉ để học cách nhận diện).
public List<Map<String, Object>> preview(long tenantId, String keyword) {
    String sql = "SELECT id, name FROM catalog WHERE tenant_id = "
        + tenantId + " AND name LIKE '%" + keyword + "%'";
    return jdbcTemplate.queryForList(sql);
}
```

Vấn đề là `keyword` (input không tin cậy) được đưa vào **SQL text** bằng phép nối. Nếu ZAP dùng `REPORT-UNKNOWN` không tồn tại, request bị 404 trước khi service được gọi; `0 alerts` khi ấy không chứng minh nhánh SQL an toàn.

### 6.2. Bản sửa đúng sink

```java
public List<Map<String, Object>> preview(long tenantId, String keyword) {
    String sql = "SELECT id, name FROM catalog "
        + "WHERE tenant_id = ? AND name LIKE ?";
    return jdbcTemplate.queryForList(
        sql, tenantId, "%" + keyword + "%");
}
```

Ở đây `tenantId` và `keyword` là **giá trị bind**, không được nối thành cấu trúc SQL; nếu có phần **tên cột hoặc sort** động thì cần allowlist riêng. Ký tự `%`/`_` vẫn có ý nghĩa wildcard của `LIKE`, nên có thể cần escaping theo yêu cầu literal search; đây là vấn đề semantics khác với SQL injection.

### 6.3. Các oracle cần kết hợp

| Oracle | Bằng chứng | Giới hạn |
| --- | --- | --- |
| **Code review** | Không nối input vào SQL text; dùng JDBC bind API | Phải xem wrapper/caller khác |
| **SAST** | Rule/path liên quan source→sink không còn match; không có extraction lỗi | Không chứng minh runtime |
| **Unit/integration** | Với keyword hợp lệ, query dùng placeholder/binding; dữ liệu đúng | Test có thể không đi qua gateway |
| **DAST baseline** | Alice REPORT-A trả preview JSON, không login/404 | Không tự chứng minh an toàn injection |
| **DAST scoped checks** | Giá trị test nằm trong miền hợp lệ, không làm thay đổi ngữ nghĩa điều khiển trong kiểm tra đã duyệt | Chỉ phạm vi check/rules/payload/flow đã thực thi |
| **Regression** | Filter, sort, phân trang, tenant isolation và preview vẫn hoạt động | Không thay toàn bộ kiểm thử chất lượng |

**Một cột “SAST 0, DAST 0” không thay được 6 hàng bằng chứng.** Người review nên nêu phần nào đã kiểm và phần nào chưa.

### 6.4. Test dương và âm phân biệt validation với sink

Ba request:

```text
P1: Alice + REPORT-A + keyword bình thường
    → 200 JSON preview đúng schema và dữ liệu giả

N1: Alice + REPORT-UNKNOWN + keyword bình thường
    → 404 hoặc lỗi nghiệp vụ theo contract trước query
    → chứng minh nhánh resource check, KHÔNG thử SQL sink

S1: Alice + REPORT-A + keyword hợp lệ đặc biệt trong phạm vi lab
    → xác minh SQL vẫn dùng bind và preview hoạt động đúng
    → evidence gồm code/driver assertion + response an toàn
```

Nếu P1 không đạt, **S1 không có nền so sánh hợp lệ**. Khi test S1, không cần cung cấp một chuỗi khai thác nguy hiểm; có thể dùng sentinel/literal đặc biệt hợp lệ trong schema và test-double xác nhận lời gọi DB sử dụng placeholder. ZAP chủ động chỉ chạy theo kế hoạch và giới hạn được phê duyệt.

### 6.5. Đừng vô tình sửa triệu chứng nhưng giữ nguyên nhân

Các cách chưa đủ:

- chỉ blacklist một số ký tự trong `keyword` thay vì bind;
- thay một code path nhưng route export hoặc job nền vẫn gọi helper cũ;
- cho SAST rule ignore file/line thay vì xử lý sink;
- cho DAST trả 403 bằng cách vô hiệu endpoint hợp lệ dù sản phẩm cần hỗ trợ;
- thay response 500 bằng 400 mà vẫn giữ raw concatenation ở nhánh khác;
- chuyển cùng logic nguy hiểm từ Java controller sang stored procedure sinh SQL động.

Retest phải **đi theo threat hypothesis ban đầu** và các path cùng nguyên nhân, không chỉ cố tạo kết quả scanner xanh.

## 7. Kiểm thử hồi quy theo loại lỗ hổng: oracle phải khớp biện pháp sửa

Mọi finding không thể xác minh bằng cùng một payload hoặc cùng status HTTP. Điều cần xác nhận là **đường xử lý đã thực thi đúng biện pháp tại sink/ranh giới quyền** và **chức năng hợp lệ vẫn hoạt động**.

### 7.1. Ma trận loại lỗi và phép kiểm chứng

| Nhóm finding | Bản sửa điển hình | SAST/code evidence | DAST/integration oracle |
| --- | --- | --- | --- |
| **SQL injection** | Query có bind parameters; allowlist identifiers | Source không còn nối SQL text; driver API đúng | Endpoint tới query thật trong fixture; input là giá trị; chức năng vẫn đúng |
| **Stored/Reflected XSS** | Encoding theo output context, DOM text API, sanitizer được thiết kế cho HTML nếu cần | Taint path không đi tới HTML/JS execution sink chưa xử lý | Browser render dữ liệu giả như text/nội dung được phép, không thực thi markup không tin cậy |
| **BOLA/IDOR** | Kiểm tra owner/tenant/object policy ở server | Controller/service/repository áp quyền đúng nguồn danh tính | Alice đọc A; Bob/tenant B không đọc hoặc thay đổi A |
| **CSRF** | CSRF token verify, kiểm tra origin, chính sách cookie phù hợp | Filter chain và route state-changing có barrier | Cùng phiên: POST có token hợp lệ thành công, thiếu/sai token bị từ chối và state không đổi |
| **Open redirect** | Route mapping hoặc exact origin allowlist | Tham số không trực tiếp chi phối Location ngoài policy | `Location` nội bộ/allowlisted với positive; đích ngoài không được dùng |
| **Host header trust** | Trusted proxy headers, canonical public origin | Không lấy host client làm URL authority không kiểm tra | Host/forwarded lạ không thay origin link giả, đúng gateway |
| **Path traversal** | Server-controlled resource mapping, canonical path + root containment | File path không bị nối từ input tùy ý | Chỉ đọc file test trong sandbox; không truy cập ngoài vùng cho phép |
| **Command injection** | Process API dùng argv không qua shell; allowlist khi cần | Input không được nối thành shell command | Test double/spy xác nhận arguments, không gọi lệnh hệ thống nguy hiểm |
| **Mass assignment** | DTO allowlist field; server quản lý role/owner/state | Mapping chỉ nhận field được phép | Thử field giả không được cấp quyền, state nhạy cảm không đổi |
| **Sensitive data exposure** | DTO/output filtering; proper cache policy | Serializer/response model không lộ field cấm | Schema và response chỉ gồm dữ liệu được phép theo role |

**Ghi chú về DAST:** không phải mọi biện pháp có thể quan sát trực tiếp chỉ từ HTTP response. Với SQL parameterization hoặc process argv, code/driver/test-double assertions thường là bằng chứng rõ hơn việc chỉ thấy response 200. DAST giúp xác nhận luồng runtime và các hành vi có thể nhìn thấy; hai kỹ thuật bổ trợ.

### 7.2. XSS: kiểm tra cả output context

Giả sử trước fix frontend đặt tên sản phẩm từ API vào DOM bằng `innerHTML` mà không có chính sách xử lý HTML phù hợp. Bản sửa dùng:

```javascript
// Dữ liệu của sản phẩm được hiển thị như text.
const productName = await fetchProductNameFromTestApi();
document.querySelector('#product-name').textContent = productName;
```

Người review cần xác minh `textContent` thật sự là đường hiển thị của **tất cả các view liên quan**, không chỉ một component. Một luồng “export HTML”, email template hoặc client cũ có thể còn dùng sink khác.

Trong browser test, dùng **chuỗi kiểm thử không nguy hại** chứa ký tự có ý nghĩa trong HTML như dấu ngoặc nhọn hoặc dấu nháy, rồi khẳng định nội dung được render **như text** và DOM không có thêm node/handler ngoài ý muốn. Không cần chạy script phá hoại hoặc gửi dữ liệu độc hại ra khỏi lab để xác minh encoding context.

**Cẩn thận:** dữ liệu được trả nguyên chuỗi trong JSON không phải XSS. Phải kiểm tra **nơi browser đưa dữ liệu vào HTML/DOM**. Ngược lại, chỉ xem mã frontend mà không chạy browser có thể bỏ qua behavior của template hoặc hydration.

### 7.3. BOLA: test hai user/tenant trên tài nguyên tồn tại

Giả sử trước fix `GET /api/orders/{id}` chỉ kiểm tra session, không kiểm tra tài nguyên có thuộc người gọi hay không. Sau fix service phải ràng object-level authorization.

Ma trận lab:

| Test | Danh tính | Resource | Kỳ vọng |
| --- | --- | --- | --- |
| Positive A | Alice, tenant A | ORDER-A của Alice | Thành công, schema đúng |
| Negative same-tenant | Bob, tenant A | ORDER-A của Alice | Không lộ dữ liệu A |
| Negative cross-tenant | Chloe, tenant B | ORDER-A của Alice | Không lộ dữ liệu A |
| Positive B | Bob, tenant A | ORDER-B của Bob | Thành công |
| Unknown ID | Alice | ORDER-UNKNOWN | 404 hoặc lỗi đúng contract; **không thay thế negative quyền** |

Không nên so v1 request với resource có thật và v2 request với resource không tồn tại: đó là **thay đổi điều kiện thử**, không chứng minh fix. Tách cookie jar/session cho Alice, Bob, Chloe và so sánh quyền trên **cùng ID test**. Server có thể trả 403 hoặc 404 theo chính sách; điều quan trọng là **không trả dữ liệu/tạo side effect ngoài quyền**.

### 7.4. CSRF: kiểm chứng token chứ không nhầm với authentication

Khi sửa một endpoint cookie-session thiếu CSRF, cần giữ session hợp lệ trong cả hai ca:

```text
P1: Alice authenticated + valid CSRF token + valid form
    → update test record succeeds

N1: Same Alice session + missing CSRF token + same valid form
    → rejected before state change

N2: Same Alice session + invalid CSRF token + same valid form
    → rejected, state unchanged

N3: Guest without session
    → rejected, nhưng KHÔNG đủ để khẳng định CSRF fixed
```

Nếu N1 bị 403 do thiếu quyền hoặc session hết hạn, test chưa chứng minh CSRF. Cần positive control thành công và evidence security filter/handler của bản fix. Kiểm tra `SameSite` trên browser là lớp khác, không thay kiểm tra token ở server.

### 7.5. Cấu hình và dependency: sửa có thể nằm ngoài source controller

Một finding do TLS policy, CORS, CSP, HSTS, reverse proxy, container base image hoặc package dependency không nhất thiết sửa trong Java code. Khi đó cần:

- đúng **deployment config/manifest/ingress revision** được áp dụng;
- kết quả runtime ở edge (header, protocol, route, package version) theo phạm vi;
- kiểm chứng những service/replica đang dùng **cấu hình mới**;
- compatibility và rollback plan.

SAST trong repository có thể kiểm tra source/config nhưng không biết hạ tầng đã reload hay chưa. DAST trên ingress chỉ thấy hành vi **tại một đường truy cập**, không nói về mọi internal listener; report phải nêu giới hạn.

## 8. Test tự động xác minh một bản vá Spring

### 8.1. Unit/integration test ở service và repository

Đối với SQL injection, có thể viết integration test kiểm chứng **ngữ nghĩa query** và mapping dữ liệu. Một test chỉ khẳng định keyword bình thường trả 200 không đủ; thêm kiểm tra code gọi API binding đúng là cần thiết.

Ví dụ pseudocode theo phong cách JUnit:

```java
@Test
void reportPreviewUsesBoundQueryParameters() {
    // Mô hình giả lập, không phải repository code có sẵn.
    // Arrange: tenant A, keyword test hợp lệ, database fixture.

    reportService.preview(TENANT_A, "hàng mẫu");

    // Verify: query text cố định chứa placeholders,
    // input đi qua API bind values của driver;
    // service không tự nối keyword thành SQL statement.
    verify(jdbcTemplate).queryForList(
        eq("SELECT id, name FROM catalog " +
           "WHERE tenant_id = ? AND name LIKE ?"),
        eq(TENANT_A),
        eq("%hàng mẫu%"));
}
```

**Giới hạn:** đây là ví dụ định hướng test-double; signature/overload của `JdbcTemplate.queryForList`, Mockito setup, dependency injection và kiểu trả về thực phải được điều chỉnh theo project. Việc spy chính xác một chuỗi SQL quá chặt cũng có thể làm test dễ vỡ khi refactor vô hại; với codebase thực, ưu tiên test **biện pháp binding tại wrapper/driver** và behavior nghiệp vụ theo contract.

### 8.2. Playwright APIRequestContext làm smoke test sau triển khai

Giả sử staging đã cấu hình `baseURL` cho Playwright, account Alice dùng auth state/token từ **test fixture được cấp quyền**, report A tồn tại. Ví dụ:

```typescript
import { test, expect } from '@playwright/test';

test('fixed build still serves valid report preview', async ({ request }) => {
  // request context phải được cấu hình session test hợp lệ từ setup.
  const res = await request.post('/api/reports/preview', {
    maxRedirects: 0,
    data: {
      reportId: 'REPORT-A',
      filter: {
        keyword: 'hàng mẫu',
        startDate: '2026-01-01',
        endDate: '2026-12-31'
      }
    }
  });

  expect(res.status()).toBe(200);
  expect(res.headers()['content-type']).toContain('application/json');
  const payload = await res.json();
  expect(payload.reportId).toBe('REPORT-A');
  expect(Array.isArray(payload.items)).toBe(true);
});
```

Lệnh test này xác minh **tính sẵn sàng của baseline hợp lệ**, không kiểm chứng trọn vẹn SQL injection. Cần liên kết với kiểm tra bind parameters và ZAP scoped checks/test oracles khác.

### 8.3. Identity canary và deployment canary

Hai loại canary phục vụ mục đích khác nhau:

```text
Deployment canary:
  expected_image_digest == actual_deployed_image_digest
  expected_config_revision == actual_config_revision

Authentication canary:
  /api/me subject == customer-a-test
  /api/me role/tenant == role/tenant dự kiến
  expected media type == application/json
```

Một `GET /api/me` trả 200 HTML login không phải authenticated canary thành công. Một build metadata từ pipeline cũng không tự khẳng định **mọi replica** đang chạy image mới; cần chính sách deployment rollout/consistency, request trace hoặc mesh telemetry khi liên quan.

### 8.4. Negative controls không nhất thiết dùng payload nguy hiểm

Retest có thể chứng minh boundary bằng **giá trị synthetic, role sai, input schema hợp lệ đặc biệt hoặc test-double**. Với security test không thể chạy an toàn trên staging, dùng isolated integration fixture hoặc contract test được owner duyệt. Mục tiêu là **kiểm tra kiểm soát**, không tối đa hóa tác động.

### 8.5. Khi dùng ZAP trong bộ thử tự động

Một luồng thực tế:

```text
Start local/controlled ZAP proxy
  → API/browser tests gửi valid journeys qua proxy
  → assert baseline và authenticated context
  → ZAP passive analysis của traffic đã thu
  → optional approved active checks, scope/rate được giới hạn
  → export reports + coverage + execution status
  → verify fixture integrity and cleanup
```

Không nên tự chạy **active scan trên mọi endpoint** chỉ vì proxy đã ghi request. Một số route tạo đơn, reset mật khẩu, upload hoặc gọi đối tác có side effects; profile phải có exclusion và sandbox. Tài khoản đăng nhập cho scan có thể hết hạn hoặc bị công cụ refresh sai; cần canary trong suốt run.

## 9. Cách đọc kết quả SAST và DAST khi chúng không đồng thuận

Một lần retest thường gặp bốn nhóm kết quả; không nên gom chúng thành câu hỏi “tool nào đúng?”.

### 9.1. Ma trận quyết định

| SAST sau fix | DAST sau fix | Giải thích có thể | Hướng xử lý |
| --- | --- | --- | --- |
| Không thấy cùng đường code nguy hiểm; coverage hợp lệ | Không có alert; request tới đúng nhánh và controls đạt | **Hỗ trợ kết luận đã sửa** trong scope | Review test/regression, ghi VERIFIED_FIXED nếu đủ policy |
| Vẫn báo source→sink đáng ngờ | Không alert | DAST thiếu coverage hoặc finding SAST false positive | Xem code/driver/barrier, fixture, request, không tự đóng |
| Không báo | DAST thấy hành vi trái policy | Rule SAST thiếu model/đường khác, cấu hình runtime hoặc finding mới | Điều tra, giữ DAST evidence, mở/tiếp tục finding |
| Không báo | DAST không tới được route (401/404/429) | **Không thể đánh giá runtime** | Ghi COVERAGE_INCOMPLETE và sửa setup |
| Scanner thất bại/extraction lỗi | DAST hợp lệ và không alert | Chỉ có một phần bằng chứng | Chạy lại SAST hoặc nêu kỹ thuật không áp dụng với lý do |
| SAST hợp lệ và không báo | ZAP gặp 5xx/scan interrupted | Lỗi vận hành hoặc phản hồi bất thường chưa phân loại | Stop nếu ảnh hưởng, ghi partial và điều tra |

### 9.2. SAST vẫn báo sau khi code sửa

Đừng vội giả định sửa sai hoặc rule sai. Có thể là:

1. Finding thực sự còn ở một callsite, helper hoặc code path khác.
2. Rule không mô hình được một **sanitizer/parameter binding wrapper** mới.
3. Scanner phân tích **commit cũ**, database CodeQL stale hoặc file generated.
4. Fingerprint của finding mới trùng/sai do đổi file/line.
5. Rulepack đổi và xuất hiện **một hypothesis mới** khác với finding ban đầu.

Lập bảng **old source/sink, fix diff, new source/sink, barrier, rule version và reviewer evidence**. Nếu false positive có căn cứ, ghi lý do và phạm vi suppress hẹp; không tắt cả rule hoặc module chỉ để xóa một alert.

### 9.3. ZAP vẫn báo sau khi đã sửa

Các khả năng:

- **Fix chưa được triển khai**: gateway/replica vẫn chạy image cũ.
- **Fix chỉ có ở một route**: endpoint cũ/phiên bản khác vẫn dễ bị tác động.
- **Bằng chứng DAST nhầm**: response chứa dữ liệu phản xạ nhưng ở context an toàn, hoặc scanner so nhầm lỗi backend.
- **Biện pháp fix chưa đầy đủ**: validation mới chặn một số giá trị nhưng đường khác vẫn tới sink.
- **Caching/async state**: response hoặc task cũ không phản ánh request hiện tại.
- **Rule đổi**: alert mới không cùng giả thuyết ban đầu.

Không chỉ nhìn ZAP alert count; đọc request/response **đã che dữ liệu nhạy cảm**, rule/plugin ID, confidence, path, request ID, build và thời gian. Khi có cảnh báo liên quan hoạt động nguy hiểm, không tăng scan intensity để thỏa mãn nhu cầu “chứng minh”.

### 9.4. Cả hai không báo nhưng fix vẫn chưa được chứng minh

Hai tool cùng không báo có thể do **cùng bỏ lỡ một điều kiện**. Ví dụ:

- Semgrep bỏ module bằng exclude, CodeQL không extract module;
- ZAP không đăng nhập và không có traffic của endpoint;
- cả hai nhìn nhầm revision/build;
- rule SAST chỉ phát hiện một dạng cú pháp, DAST không có fixture để tới nhánh;
- active scan không được chạy do policy nhưng report hiển thị như đã hoàn tất.

Vì vậy phải có **preflight validity**, evidence nguồn, business positive control và giới hạn được ghi rõ. “Convergence” chỉ đáng tin khi mỗi kỹ thuật có **phạm vi hợp lệ và độc lập phù hợp**.

### 9.5. False positive, false negative và analysis incomplete

| Thuật ngữ | Định nghĩa vận hành | Ví dụ |
| --- | --- | --- |
| **False positive** | Tool báo một giả thuyết mà bằng chứng xác minh bác bỏ trong scope đã nêu | CodeQL báo injection nhưng driver dùng bind API đúng tại sink đó |
| **False negative** | Có điểm yếu được xác minh nhưng kỹ thuật kỳ vọng phát hiện không báo trong điều kiện thuộc scope | Rule SAST bỏ sót một đường raw SQL concatenation đã được xác nhận |
| **Analysis incomplete** | Tool không hoàn tất việc phân tích/scan dự kiến | CodeQL extraction fail; ZAP timeout giữa run |
| **Not tested** | Một target/path/role chưa nằm trong test hợp lệ | Không có user admin/fixture để đi qua route |
| **Not reachable under test** | Request theo điều kiện thử không tới handler/sink | Dùng ID không tồn tại nên trả 404 |
| **No matching findings** | Không có alert khớp checks được thực thi | Không đồng nghĩa không có vulnerabilities |
| **Verified fixed** | Biện pháp sửa và các test xác minh đạt theo policy | Có code evidence, artifact và runtime assertions |

Một false negative của **một detector cụ thể** không đồng nghĩa mọi công cụ đều sai; cũng không được phát biểu “false negative” khi bạn chưa biết có điểm yếu thật hay không. Trong retest, nhiều chỗ thiếu kết quả nên gọi **coverage gap**, tránh overclaim.

## 10. Chạy lại không được làm mất tín hiệu hồi quy

### 10.1. Security regression và functional regression là hai mục tiêu

Sửa authorization có thể vô tình làm user hợp lệ không đọc được tài nguyên; sửa CSRF có thể phá SPA; dùng strict output encoding có thể làm nội dung rich text hiển thị sai; đổi dependency có thể gây thay đổi API. Vì thế cần **hai chiều**:

```text
Security negative tests:
  forbidden behavior remains forbidden
  vulnerable source-to-sink path no longer exists

Functional positive tests:
  authorized behavior still works
  expected output/schema/state remains correct
```

Nếu một bản vá “sửa” SQL injection bằng cách luôn trả 403 cho mọi preview, security test có thể không thấy injection nhưng **tính năng đã hỏng**. Một release reviewer nên phân loại đó là regression hoặc invalid baseline, không tuyên bố Verified Fixed chỉ bằng cách chặn endpoint.

### 10.2. Kiểm tra những đường chia sẻ code

Một helper `buildReportQuery(...)` có thể phục vụ:

- preview trong UI;
- export CSV/Excel;
- API v1 vẫn được hỗ trợ;
- job tạo báo cáo định kỳ;
- trang admin với role khác;
- tenant có feature flag riêng.

Nếu sửa helper, chọn regression tests **theo callsites và input semantics**, không chỉ request báo finding. DAST có thể bao phủ một số đường HTTP; job nền có thể cần integration tests riêng. Ghi trong evidence **đường nào không thuộc DAST và được kiểm chứng bằng phương pháp nào**.

### 10.3. Môi trường, phiên và dữ liệu không được lệch giữa trước/sau

Độ tin cậy giảm khi:

- trước fix thử Alice có quyền; sau fix dùng guest;
- trước fix có REPORT-A ACTIVE; sau fix dữ liệu bị reset mất;
- trước fix gọi host API thật; sau fix gọi mock gateway;
- trước fix rule query pack A; sau fix đổi sang tập rule ít hơn;
- trước fix dùng DB X; sau fix dùng in-memory stub không mô hình sink;
- sau fix một replica cũ vẫn nhận request.

Một số thay đổi test environment là cần thiết để an toàn/đại diện; **không buộc phải giữ mọi thứ giống hệt**. Nhưng phải ghi khác biệt và chứng minh nó **không làm mất khả năng kiểm tra giả thuyết**.

### 10.4. Có cần chạy toàn bộ active DAST sau mỗi patch?

Không nhất thiết. Có thể dùng chiến lược phân lớp:

1. **Mỗi PR:** SAST, unit/integration security regressions, lint/build.
2. **Staging cho bản vá:** authenticated smoke + targeted DAST với fixture và safety policy.
3. **Trước release:** broader passive/active scans theo scope, nguồn lực và nguy cơ được duyệt.
4. **Sau rollout:** verify artifact/config, monitor các tín hiệu an toàn, smoke test theo chính sách (không khai thác production).

Việc chọn mức quét phải dựa trên **criticality, ảnh hưởng sửa code và khả năng gây tác động**, không phải “quét càng nhiều càng tốt”. Nếu DAST chưa chạy khi policy yêu cầu, ghi **PENDING_RETEST** chứ không đánh dấu hoàn tất.

## 11. Thu thập bằng chứng retest để reviewer có thể xác minh

### 11.1. Một finding nên có evidence chain

```text
Finding ID: F-SQL-042
Before run IDs: semgrep-old / codeql-old / zap-old
Root cause: raw SQL concatenation in ReportService
Fix commit: C_fix
Build/image digest: D_fix
Deployment: staging deployment ID, verified D_fix
After SAST runs: semgrep-fix / codeql-fix
After DAST run: zap-fix
Contract: POST /api/reports/preview, Alice, REPORT-A ACTIVE
Controls: P1 valid preview, S1 sink check, regression others
Results: source-to-sink barrier checked; functional behavior verified
Gaps: role/admin/export or environment not tested, if any
Reviewer decision + date + owner + reason
```

Không điền các ký hiệu trên bằng giá trị giả rồi đưa vào hồ sơ thật. Mọi ID/digest trong report sản xuất phải được lấy từ run/artefact thực tế và có đường tham chiếu được quyền truy cập.

### 11.2. Raw và derived evidence nên lưu riêng

Các artefact cần cân nhắc:

| Nhóm | Ví dụ | Quy tắc |
| --- | --- | --- |
| Raw SAST | Semgrep JSON, CodeQL SARIF | Giữ nguyên source output theo policy; bảo vệ mã nội bộ |
| Raw DAST | ZAP JSON/HTML, History/session nếu được phép | Có thể chứa cookie/token; vùng restricted |
| Execution | CI log, tool versions, build/extraction, health | Ghi status và incomplete reasons |
| Deployment | Commit, image digest, config hash, rollout state | Gắn runtime với bản fix |
| Controls | Positive/negative test results, fixture ID, oracle assertions | Không lưu credential/bản ghi người dùng thật |
| Derived | Normalized findings, coverage, redacted request IDs | Có reference tới raw, transformer version |
| Decision | Reviewer, fixed status, confidence, residual risk | Append history, không xóa finding gốc |

Nếu lưu hash SHA-256 cho report, cần hiểu hash giúp kiểm tra **bytes không đổi so với digest đã ghi**, không chứng minh ai đã tạo report. Khi cần bảo đảm nguồn gốc, dùng signed manifest/trusted evidence storage theo chính sách; không để runner không tin cậy tự sửa cả report và manifest.

### 11.3. Tránh tiết lộ dữ liệu khi cần bản request gốc

ZAP History/HAR có thể chứa `Cookie`, `Authorization`, CSRF token, password reset link, email test và request body. Chỉ dùng **synthetic fixtures**, hạn chế thu, lưu raw trong vùng có ACL, mã hóa và retention phù hợp; tạo **bản redacted** cho ticket. Một fix retest không yêu cầu mọi developer tải đầy đủ session ZAP.

Khi phát hiện secret bị đưa vào artifact sai quyền, theo quy trình **cô lập, revoke/rotate, điều tra và cleanup**. Không sửa báo cáo tóm tắt rồi quên bản raw đã phát tán.

### 11.4. Mẫu kết luận có phạm vi

Ví dụ một kết luận đầy đủ:

> “Trên build `D_fix` tại staging, CodeQL và Semgrep chạy với ruleset/DB đã ghi, đường nối keyword vào SQL text của finding `F-SQL-042` không còn tồn tại theo code review và DB binding test. Với session Alice và REPORT-A ACTIVE, request baseline hợp lệ tới report service; ZAP scoped retest hoàn tất, không thấy alert khớp trong những checks đã chạy. Các luồng export và admin được kiểm tra riêng như bảng coverage. Finding được chuyển VERIFIED_FIXED cho **đúng bản build và scope đã nêu**.”

Ví dụ thiếu:

> “Đã sửa. SAST/DAST 0 alerts, an toàn 100%.”

Một report audit phải ưu tiên **kiểm chứng và giới hạn**, không phải câu chữ bảo đảm tuyệt đối.

## 12. Ma trận bao phủ retest: theo finding và đường chức năng

### 12.1. Đơn vị coverage

Đơn vị mục tiêu phải **liên quan hypothesis**, có thể là:

```text
Retest target =
  (finding ID + fix build + entry point + role/tenant +
   input field + workflow state + security boundary/sink)
```

Một đường code có thể được gọi từ nhiều endpoint và nhiều role; một DAST request GET vào homepage không tăng coverage cho SQL sink trong report preview.

### 12.2. Bảng theo dõi minh họa

| Target | Build | Baseline hợp lệ? | SAST/code oracle | DAST/runtime oracle | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| Report preview, Alice/REPORT-A/keyword | D_fix | Có | Bound SQL | Đúng JSON và checks hợp lệ | Verified trong scope |
| Report preview, Bob/REPORT-A | D_fix | Không (403 theo quyền) | AuthZ code checked | Chỉ kiểm tra quyền, không tới SQL | Security denial; SQL not tested ở case này |
| Report export, Alice/REPORT-A | D_fix | Có | Dùng helper đã sửa | Integration export test; không ZAP active | Verified bằng test khác, DAST N/A theo plan |
| Report admin, support role | D_fix | Không có fixture/session | Chưa đầy đủ | Chưa kiểm tra | Coverage gap |
| Job async report | D_fix | Không áp dụng HTTP baseline | Helper bound SQL | Job integration test | Non-HTTP path covered |
| API v1 preview | D_fix | Chưa kiểm tra retired/supported policy | Có route legacy | Không có request v1 | Needs review |

Không đánh giá tỷ lệ coverage chỉ bằng **số HTTP requests**. Có thể gửi 1.000 request thiếu quyền nhưng tất cả không chạm sink; coverage của hypothesis injection vẫn bằng 0 ở đường đó.

### 12.3. Phân biệt “N/A” và “chưa test”

**N/A** cần lý do: ví dụ job nền không có HTTP endpoint nên **ZAP HTTP DAST không phải kỹ thuật thích hợp**, nhưng integration test vẫn kiểm tra sink. **NOT_TESTED** có nghĩa một kỹ thuật hoặc mục tiêu lẽ ra thuộc plan nhưng chưa được thực hiện. **OUT_OF_SCOPE** nghĩa mục tiêu không nằm trong quyền/hợp đồng kiểm thử, không được tự mở rộng. Ba nhãn này tránh làm dashboard giả “100% tested”.

### 12.4. Quét nhiều environment không tự tăng tính đại diện

Nếu staging thiếu SSO, feature flags khác production hoặc DB mock khiến query handler thay đổi, cần ghi **environment parity gaps**. Quét sandbox đúng và đủ là quan trọng, nhưng khi claim retest cho release production phải có bằng chứng artifact/config mapping và đánh giá chênh lệch có thể ảnh hưởng rủi ro. Không tự quét production để bù khoảng trống khi chưa được cấp quyền.

## 13. Thiết kế CI/CD chạy lại SAST và DAST

### 13.1. Chia hai pipeline để giảm thời gian và giảm rủi ro

Một kiến trúc hợp lý:

**Pipeline mã nguồn (PR/merge):**

- khóa source commit, version scanner/ruleset;
- chạy unit/integration security regression;
- chạy Semgrep và CodeQL với extraction hợp lệ;
- review source-to-sink và những findings còn tồn tại;
- build artefact có định danh/digest không thể nhầm.

**Pipeline sau triển khai staging:**

- triển khai artefact đúng digest từ pipeline mã nguồn;
- xác minh deployment image/config trên các replicas theo policy;
- seed tài khoản/fixture giả và chạy health/auth canaries;
- chạy API/browser positive controls qua đúng gateway;
- chạy ZAP passive và targeted active tests **được cấp quyền**;
- đánh giá auth state, coverage, health và side effects sau scan;
- gắn kết quả runtime lại với fix commit và SAST run.

Không nên chạy active ZAP theo mã PR không tin cậy trên URL do người tạo PR tự chọn. Phải dùng **allowlist mục tiêu, network egress restrictions và runner tách quyền**. Tương tự, không cấp secret production cho một build tùy ý để test login.

### 13.2. Pipeline đồ họa

```mermaid
flowchart TD
    PR[Fix PR / commit] --> SRC[Pin source revision / scan config]
    SRC --> UNIT[Build + security unit/integration tests]
    SRC --> SAST[Semgrep + CodeQL extraction/analysis]
    UNIT --> IMG[Build image + immutable digest]
    IMG --> DEP[Deploy authorized staging]
    DEP --> PREF[Verify digest, health, auth, fixtures]
    PREF --> DEC{Preflight hợp lệ?}
    DEC -->|Không| INC[INCOMPLETE / NO-GO, không chạy active]
    DEC -->|Có| TEST[Valid journeys + ZAP scoped checks]
    TEST --> POST[Verify health, fixture, cleanup]
    SAST --> MERGE[Link findings, review and compare before/after]
    POST --> MERGE
    INC --> MERGE
    MERGE --> EVD[Evidence manifest + normalized coverage]
    EVD --> GATE{Security + completeness gate}
    GATE -->|PASS| REL[Approve policy-defined release]
    GATE -->|FAIL / INCOMPLETE| FIX[Owner triage / fix / rerun]
```

Sự hiện diện của node `PASS` không bảo đảm mọi finding đều phải có hai tool phát hiện trước/sau. Nó nói **các điều kiện chính sách xác minh đã được đáp ứng**, với bằng chứng và những ngoại lệ được ghi.

### 13.3. Pseudocode cấu hình CI

Đây là **bản thiết kế**, không phải YAML có thể chạy nguyên trạng. Các script `./ci/...` được đặt tên minh họa và **không phải file đã tồn tại**:

```yaml
# Pseudocode: triển khai chi tiết theo CI và scanner phiên bản thực tế.
steps:
  - name: Resolve fix commit and pin tools/rules
    run: ./ci/capture-revision-and-scanner-versions.sh
  - name: Build and run security unit/integration tests
    run: ./ci/build-and-test-fixed-code.sh
  - name: Scan exactly the fixed revision with Semgrep
    run: ./ci/semgrep-retest.sh
  - name: Extract and analyze fixed Java build with CodeQL
    run: ./ci/codeql-retest.sh
  - name: Create deployable immutable artifact
    run: ./ci/build-image-and-capture-digest.sh
  - name: Deploy fixed artifact to approved staging
    run: ./ci/deploy-fixed-build.sh
  - name: Verify deployed digest and configuration
    run: ./ci/verify-staging-revision.sh
  - name: Seed test users and safe business fixtures
    run: ./ci/seed-retest-fixtures.sh
  - name: Verify health, session, route and baseline
    run: ./ci/dast-retest-preflight.sh
  - name: Execute scoped browser/API journeys through ZAP
    run: ./ci/capture-retest-journeys.sh
  - name: Run approved, bounded ZAP security checks
    run: ./ci/zap-targeted-retest.sh
  - name: Verify postflight health and side effects
    run: ./ci/retest-postflight.sh
  - name: Publish protected raw, sanitized evidence and manifest
    run: ./ci/publish-retest-evidence.sh
  - name: Evaluate policy gates and reviewer decisions
    run: ./ci/evaluate-security-retest-gate.sh
  - name: Cleanup accounts, tokens and fixtures even on failure
    run: ./ci/cleanup-retest-lab.sh
```

Trong workflow thực, **cleanup, thu logs lỗi và bảo toàn artefact partial** cần cơ chế `always()/finally/post` của CI. Nếu step lỗi và pipeline bỏ luôn việc tạo manifest thì không thể báo “audit evidence complete”. Ngược lại, không cho cleanup thất bại âm thầm nếu nó để lại dữ liệu thử hoặc phiên còn hiệu lực.

### 13.4. Quality gate phải xét nhiều mặt

| Gate | PASS khi | FAIL/INCOMPLETE khi |
| --- | --- | --- |
| **Artifact identity** | C_fix ↔ digest D_fix ↔ staging service đã xác minh | Sai artifact hoặc replicas hỗn hợp ngoài policy |
| **SAST execution** | Semgrep/CodeQL trên C_fix, đúng rules, extraction đầy đủ | Config/extraction lỗi, module/rule bị bỏ ngoài plan |
| **Source-level remediation** | Nguyên nhân/source→sink đã sửa đúng | Chỉ đổi thông báo lỗi hoặc suppress alert |
| **DAST setup** | Host, auth, role, fixture, method và schema hợp lệ | 401/login/404/422 trước nhánh cần thử |
| **Targeted checks** | Thực hiện checks được phép và oracle phù hợp loại finding | ZAP 0 alerts nhưng test không tới sink |
| **Functional regression** | Use case hợp lệ còn hoạt động | Tính năng hỏng hoặc response không đúng contract |
| **Security regression** | Không có side effect/truy cập sai policy | Dữ liệu nhạy cảm lộ hoặc policy bị bypass |
| **Health/safety** | Rate, data integrity và cleanup đạt | Quá tải, tác vụ ngoài scope, mất fixture |
| **Evidence integrity** | Có run metadata, raw/derived và refs/manifest hợp lệ | Output thiếu, stale, sai hash hoặc mất context |
| **Triage/approval** | Có reviewer/owner, residual risk xử lý theo policy | Finding quan trọng chưa xác minh hoặc exception không có phê duyệt |

### 13.5. Tránh hai kiểu “fail-open” giả

**Thứ nhất:** dùng `|| true` với lệnh scanner để luôn trả exit status 0 rồi lấy CI xanh làm bằng chứng. Điều này có thể che lỗi công cụ hoặc finding nếu không có bước kiểm tra tình trạng riêng.

**Thứ hai:** tự tạo report rỗng khi scanner thất bại để những bước sau vẫn parse được. File `[]` hoặc `{"results": []}` **không đại diện cho một lượt phân tích** nếu engine không sinh ra nó hợp lệ.

Cách tốt hơn: xuất các trạng thái tách biệt như `SCAN_COMPLETED`, `FINDINGS_PRESENT`, `ANALYSIS_INCOMPLETE` và `EVIDENCE_MISSING`; dùng chúng trong gate để tránh hiểu sai. Một finding đã xác nhận vẫn có thể khiến release fail dù scanner tiến trình kết thúc bình thường.

### 13.6. Không gộp tất cả lỗi vào “critical alert count”

Một pipeline có thể không thấy critical alerts nhưng bị thiếu 40% target bảo vệ; nó **không nên PASS** chỉ vì số cảnh báo 0. Gating cần xét **coverage và preflight** tương xứng mục tiêu finding. Nếu policy chấp nhận ngoại lệ do không thể scan một đường đặc thù, phải có **owner, lý do và kiểm tra thay thế**.

## 14. Tái kiểm tra sau triển khai, canary release và rollback

### 14.1. Staging đạt không tự chứng minh production đã sửa

Sau khi retest thành công ở staging, deploy production có thể dùng một config khác, có nhiều region/replica, cache, feature flag, hoặc ảnh hưởng từ một proxy chưa được thử. Vì vậy release workflow cần:

1. Xác nhận **artifact digest** dự định được promote không bị build lại không kiểm soát.
2. Ghi **config changes** liên quan fix và môi trường.
3. Kiểm tra các replicas/regions đã được nâng cấp theo policy.
4. Theo dõi health, auth error, business error rate và các security indicators hợp pháp.
5. Thực hiện **smoke checks không gây hại** theo quyền/phạm vi trên deployment thật, nếu được phê duyệt.
6. Có rollback plan và xác định rollback có thể **đưa lỗi cũ trở lại** hay không.

Không tự chạy active injection tests trên production chỉ vì staging đã PASS. Nếu cần production validation, chọn phép kiểm tra ít tác động, phê duyệt scope và lập kế hoạch an toàn riêng.

### 14.2. Rollback có thể khôi phục cả lỗ hổng

Giả sử image D_fix đã loại bỏ SQL concatenation, nhưng deployment gặp regression nghiệp vụ và phải quay về image D_old. Khi đó finding **không thể giữ trạng thái “đã sửa trên production”** chỉ dựa vào retest của D_fix. Cần:

- xác định image/region đang phục vụ thực tế;
- đổi trạng thái/impact finding theo môi trường;
- ghi thời điểm rollback và risk owner;
- kích hoạt biện pháp bù hoặc phiên bản vá thay thế;
- retest lại sau khi áp dụng hotfix.

Nếu fix là một proxy rule tạm thời, rollback proxy config cũng có thể làm mất biện pháp bảo vệ dù source code không đổi. Vì vậy **version hóa cả code và cấu hình** trong hồ sơ.

### 14.3. Canary rollout và phiên bản hỗn hợp

Trong rolling/canary deployment, một số request có thể tới D_old và một số tới D_fix. Nếu ZAP chỉ gửi một request thành công, không chứng minh toàn bộ fleet đã cập nhật. Tùy kiến trúc, có thể dùng **deployment controller state, replica digest inventory hoặc trace ID** để kiểm chứng phân phối phiên bản.

Không cần gửi hàng triệu request để suy tỉ lệ theo kiểu thống kê nếu hệ thống vận hành đã có bằng chứng rollout đáng tin; ưu tiên **metadata từ nền tảng triển khai** và các smoke tests hợp lệ.

### 14.4. Kiểm tra tính sẵn sàng của bản vá

Một bản sửa security có thể làm tăng độ trễ truy vấn, thay cache key hoặc chặn người dùng hợp lệ. Điều này không biện minh cho việc trở lại lỗ hổng cũ vô thời hạn. Nên có kế hoạch:

- đo metric trước/sau trên staging có dữ liệu đại diện;
- đặt ngưỡng health và rollback theo policy;
- chuẩn bị hotfix không loại bỏ biện pháp bảo mật;
- giám sát việc client bị chặn sai khi chính sách thay đổi;
- phân loại regression như **functional/availability issue**, không đánh đổi bằng kết luận “security finding false positive”.

### 14.5. Hoàn tất finding theo môi trường

Một bản sửa có thể là **Verified Fixed trên staging** nhưng **Pending Deployment trên production**. Hệ thống tracking nên hỗ trợ trạng thái theo môi trường hoặc linked release, thay vì dùng một ô `FIXED` chung che sự khác biệt. Release owner cần hiểu rõ **bản nào đang phục vụ user và đường nào đã được retest**.

## 15. Chẩn đoán lỗi trong lượt rerun

| Triệu chứng | Giả thuyết cần xét | Cách xác minh an toàn |
| --- | --- | --- |
| Semgrep alert vẫn ở vị trí cũ | Fix chưa áp, stale source, sink vẫn nguy hiểm, rule false positive | Commit, diff, rule, data flow |
| Semgrep đột nhiên 0 alerts trên toàn repo | Exclude/rules/config/parse error | File counts, config digest, execution logs |
| CodeQL báo code trước fix | Database cũ, sai source checkout | Extraction/build metadata, source revision |
| CodeQL không tìm thấy handler | Module không được extract hoặc query thiếu model | Coverage, dependencies, language/build mode |
| ZAP 0 alerts, History chỉ có login HTML | Phiên sai/hết hạn | Auth canary, URL cuối, Content-Type |
| ZAP toàn 400/422 | JSON schema, media type, required fields sai | API contract và valid baseline |
| ZAP toàn 404 | Host/route/ID/tenant sai; route đã nghỉ | Positive control và fixture tồn tại |
| ZAP 403 ở thao tác cần role admin | Role/CSRF/WAF hoặc bảo vệ đúng | Xác định tầng từ chối, user test được duyệt |
| ZAP 429/5xx | Rate/quota, dependency, lỗi môi trường | Health/stop policy và logs |
| Test trên staging vẫn thấy lỗi cũ | Deployed image cũ, replica mix, cache, fix chưa đủ | Digest, rollout state, trace, affected route |
| Test positive hỏng sau fix | Fix làm mất chức năng hoặc setup sai | So contract, status, business fixture |
| Test negative PASS nhưng không chạm sink | Gate auth/validation dừng request | Trace và positive baseline của cùng nhánh |
| ZAP còn alert do cache/stale response | Cached asset, gateway khác hoặc finding thực | Cache headers, build id, response/trace |
| SAST sạch nhưng ZAP thấy rủi ro | Config/deployment layer hoặc SAST model thiếu | Rà runtime path, plugin ID, tool scope |
| DAST sạch nhưng CodeQL vẫn báo | DAST thiếu path hoặc SAST false positive | Source→sink, binding, fixture, role |
| Retest thất bại khi cleanup | Side effects hoặc scripts chưa idempotent | Isolated fixture, postflight và owner review |

### 15.1. Khi một scan bị dừng giữa chừng

Ví dụ ZAP chạy 20 phút rồi session hết hạn:

```text
Run state: ABORTED_AUTH
Target build: verified D_fix
Auth canary: PASS at T0; FAIL at T1
Valid observations: before T1 if individually confirmed
Affected routes after T1: NOT_TESTED / INCOMPLETE
Raw reports: PARTIAL, protected and labeled
Next action: fix auth handling and retest incomplete targets
```

Không tự xóa finding quan sát trước T1; cũng không lấy response login sau T1 làm bằng chứng endpoint không còn lỗ hổng. Nếu scan bị dừng do health/overload, **ưu tiên dừng hoạt động có khả năng gây tác động** rồi điều tra.

### 15.2. Khi kết quả trước/sau không so sánh được

Nếu một run dùng Semgrep ruleset A và run sau dùng B, hoặc một lần CodeQL extract 8 modules còn lần sau chỉ 4, hãy ghi:

```text
Comparison status: NOT_DIRECTLY_COMPARABLE
Reason: rulepack drift / extraction scope change
Code-level remediation: reviewed separately
DAST runtime evidence: evaluated independently
Next: re-run comparable baseline where justified
```

Không nhất thiết phải giữ scanner cũ mãi; nâng cấp công cụ có thể cải thiện phát hiện. Nhưng tóm tắt **xu hướng findings trước/sau** phải phản ánh thay đổi phương pháp, không tuyên bố “giảm 50% lỗ hổng” khi chỉ đổi rule.

### 15.3. Vì sao kết quả test quá ổn định cũng đáng kiểm tra?

Nếu mọi request từ ZAP đều trả 200 HTML giống nhau, có thể browser đang nhận SPA shell, trang login, mock hay cache. Nếu mọi biến thể trả 403, có thể role hoặc CSRF setup sai. Một baseline có **business marker/schema/test data** giúp phân biệt endpoint thực với fallback.

Không chỉ dựa vào status code hoặc response length: hai nhánh khác nhau có thể trả cùng kích thước; một status 200 có thể chứa GraphQL `errors`. Hãy dùng **oracle phù hợp contract và sink**, kèm trace nếu được cấp quyền.

## 16. Mẫu báo cáo đóng finding và tài liệu bàn giao

### 16.1. Hồ sơ retest có thể kiểm toán

```markdown
# Remediation Verification Record — <FINDING_ID>

## Original finding
- Type / threat hypothesis:
- Affected route, role, tenant, input and sink:
- Before source commit/build:
- Original Semgrep/CodeQL/ZAP references:
- Expected security and business invariants:

## Change under review
- Root cause:
- Fix commit / PR / code reviewer:
- Changed modules and related callsites:
- Expected safe primitive or authorization control:
- New regression tests:

## Verification scope and provenance
- Tested source commit:
- Scanner engine/ruleset/query-pack versions:
- CodeQL database/extraction result:
- Deployed image digest and configuration revision:
- Staging environment, ingress, allowed hosts:
- Test users, fixtures and workflow state:
- Date/time UTC, runner/job IDs:

## Before/after evidence
- Semgrep results and status:
- CodeQL SARIF results and status:
- DAST preflight: health, auth canary, fixture:
- ZAP mode/profile, coverage and scan status:
- Positive control assertions:
- Security negative/targeted assertions:
- Functional/business regression results:
- Postflight health/cleanup:
- Raw and redacted artifact refs + integrity manifest:

## Decision
- Confirmed fixed condition:
- Any residual findings and coverage gaps:
- Confidence and limitations:
- Severity/risk changes (if justified):
- Reviewer/approver and timestamp:
- Release decision, environment and owner:
- Follow-up/rollback trigger and retest:
```

Đây là **mẫu tài liệu**, không phải một bản ghi đã xác nhận. Nếu giá trị còn thiếu, dùng `NOT_CAPTURED`/`PENDING` cùng owner, không điền một câu “PASS” chung. Các liên kết thô chỉ dành cho người có quyền, không lưu raw token/PII trong báo cáo.

### 16.2. Phân biệt quyết định đóng và chấp nhận rủi ro

| Trạng thái | Ý nghĩa | Điều kiện chứng minh |
| --- | --- | --- |
| **OPEN / CONFIRMED** | Lỗ hổng được xác nhận đang cần sửa | Finding gốc và scope |
| **FIX_IMPLEMENTED** | Code/config đã sửa nhưng chưa đủ runtime verification | Fix commit và review |
| **PENDING_RETEST** | Đang chờ hoặc retest chưa đầy đủ | Scope/gap/owner |
| **VERIFIED_FIXED** | Có bằng chứng đủ theo policy cho bản sửa trong scope | Code/runtime/test/evidence/reviewer |
| **FALSE_POSITIVE** | Giả thuyết finding bị bác bỏ có căn cứ | Code/barrier/behavior phù hợp |
| **ACCEPTED_RISK** | Rủi ro còn tồn tại nhưng được duyệt có điều kiện | Owner, approver, scope, expiry, control bù |
| **REOPENED** | Rủi ro tái xuất hiện hoặc fix thất bại | Evidence mới, build, trigger |

Không gọi accepted risk là verified fixed; không gọi scan incomplete là false positive. Khi một bản sửa rollback, finding đã đóng phải được **xem xét mở lại** theo deployment thực tế.

### 16.3. Mẫu tóm tắt phát hành

Ví dụ dữ liệu dựng:

```text
Release: reports-api/demo-v2
Fix: F-SQL-042 / commit C_fix / image digest D_fix

SAST:
  Semgrep: completed, pinned rules, no matching source finding
  CodeQL: completed, database extracted planned Java modules
  Code review: query uses bound values at affected sink

DAST:
  Staging artifact: verified D_fix
  Auth canary: customer-a-test PASS
  Targeted route: POST /api/reports/preview PASS baseline
  ZAP scoped checks: complete, no matching alerts in tested scope
  Retest target coverage: 5/6; 1 admin role path pending

Regression:
  Functional preview and tenant tests: PASS
  Postflight health and cleanup: PASS

Decision:
  Finding F-SQL-042: verified for named route/callsites only
  Admin role path: PENDING_RETEST (owner + plan)
  Release security approval: policy decision required
```

Những chuỗi `C_fix`/`D_fix` là placeholder, không phải digest thật. Tóm tắt giữ **coverage gap rõ ràng**, để người phê duyệt xem nó có chấp nhận được theo risk policy hay không thay vì lặng lẽ nâng thành 100%.

## 17. Bài tập thực hành có đáp án

Các bài sau dùng tình huống giả định, tài khoản và dữ liệu test. Nhiệm vụ của người học là phân loại **đã xác minh, chưa đủ bằng chứng, phát hiện còn mở, false positive, regression hoặc lỗi môi trường** và đề xuất bước xử lý an toàn.

### Bài 1 — Merge rồi nhưng DAST quét bản cũ

Developer merge fix ở commit `C_fix`. Semgrep trên `C_fix` không còn alert. ZAP chạy trên staging và báo vẫn thấy lỗi, nhưng deployment metadata cho biết staging đang dùng image `D_old`, không phải `D_fix`.

**Câu hỏi:** có thể kết luận bản sửa thất bại không?

**Đáp án:** **chưa thể kết luận về bản sửa**, vì DAST không kiểm tra artifact đã sửa. Cần build/deploy đúng `D_fix`, xác minh digest ở workload và ingress, chạy auth/fixture preflight rồi retest. Giữ finding trước đó mở hoặc `PENDING_RETEST` tùy workflow; không tự đóng cũng không quy lỗi cho mã C_fix khi chưa thử.

### Bài 2 — CodeQL sạch nhưng database stale

CodeQL xuất SARIF không có kết quả, trong khi database được tạo từ commit trước khi developer sửa. Team nói “database không quan trọng vì chỉ cần chạy analyze lần nữa”.

**Đáp án:** CodeQL analyze dùng dữ liệu đã được **extract vào database**; nếu database stale thì kết quả không phản ánh C_fix. Phải tạo/làm mới database từ đúng revision/build, xác minh extraction đủ modules rồi analyze và lưu provenance. Đánh dấu run cũ là **không hợp lệ cho việc xác minh fix**.

### Bài 3 — ZAP 0 alerts nhưng backend toàn 404

ZAP thử `POST /api/reports/preview` với `REPORT-UNKNOWN` nên mọi request bị 404 trước SQL. Code review cho thấy bản fix đã dùng parameter binding.

**Câu hỏi:** tình trạng retest?

**Đáp án:** có **code-level evidence về binding**, nhưng phần DAST injection đối với report preview **chưa được kiểm tra đúng sink**. Seed REPORT-A hợp lệ, xác minh session/role/schema, positive control tới service và chạy phép thử an toàn theo scope. Không lấy 404 làm bằng chứng SQL an toàn; có thể ghi SAST/code verification đã có, DAST `INCOMPLETE`.

### Bài 4 — SAST vẫn báo dù driver dùng bind

Semgrep rule báo input `keyword` đi tới `JdbcTemplate.queryForList`. Reviewer thấy SQL cố định với dấu `?` và keyword truyền vào bind argument, không bị nối vào SQL text; integration test chứng minh lời gọi đúng.

**Đáp án:** có thể là **false positive của rule cụ thể** nếu đã xác minh đầy đủ helper, driver overload và path; ghi rule ID, code và test evidence, không tắt rule toàn repository. Đừng đồng nhất false positive tại query đó với câu “ứng dụng không thể bị SQL injection ở đường nào khác”.

### Bài 5 — API bị khóa hoàn toàn sau fix

Để xử lý một cảnh báo authorization, developer thay endpoint thành luôn trả 403. DAST không còn thấy dữ liệu vượt quyền, nhưng Alice cũng không đọc được ORDER-A của mình.

**Đáp án:** **functional regression / invalid positive baseline**. Cần giữ phân quyền chính xác: Alice đọc A, Bob/tenant B không được đọc A. Luồng hợp lệ bị hỏng nên không thể coi bản sửa đã đáp ứng đầy đủ acceptance criteria, trừ khi owner chủ đích retired endpoint theo một policy riêng.

### Bài 6 — Scanner trước/sau dùng ruleset khác

Trước fix có 12 Semgrep alerts. Sau fix chỉ có 2 alerts nhưng team đã tắt nhiều rules và exclude một module.

**Đáp án:** không thể tuyên bố “giảm 83% lỗ hổng” từ hai con số. Phải ghi ruleset/config/module drift, chạy test đối chứng cùng scope/rulepack nếu cần và phân tích **từng hypothesis** liên quan fix. Các phần bị exclude là **coverage gap**, không được coi đã sửa.

### Bài 7 — BOLA: dữ liệu sai tenant không được trả nhưng fixture cũng sai

Alice gọi ORDER-A của mình, nhận 404. Bob gọi ORDER-A, cũng 404. Team ghi BOLA fixed vì Bob không đọc được đơn của Alice.

**Đáp án:** **chưa đủ đối chứng**. Có thể ORDER-A đã bị xóa, request sai API version hoặc backend chưa có fixture. Seed ORDER-A thuộc Alice, xác minh Alice đọc được rồi so Bob/Chloe; lưu user/tenant và kiểm tra state trước/sau. Chỉ một negative 404 không chứng minh object authorization.

### Bài 8 — CSRF: thiếu token trả 401

Trước fix POST cookie-session thiếu CSRF token vẫn đổi state. Sau fix tester gửi POST thiếu cả token lẫn cookie; server trả 401. Tester muốn đóng finding.

**Đáp án:** 401 chứng minh **authentication từ chối** một request guest; chưa kiểm chứng CSRF. Phải dùng **cùng session authenticated**: positive với token đúng thành công, negative thiếu/sai token bị chặn và **state không đổi**. Test phải xác minh đúng filter chain.

### Bài 9 — XSS: backend trả chuỗi lạ nhưng browser không render

SAST cho biết chuỗi user input trước đây đi vào DOM `innerHTML`. Sau fix server vẫn trả chuỗi đó trong JSON; ZAP thấy trong response nhưng không biết browser dùng `textContent` ở UI mới.

**Đáp án:** sự hiện diện của dữ liệu trong JSON **không tự là XSS**. Cần browser test theo output context, DOM assertions và source evidence rằng dữ liệu được dùng như text hoặc được xử lý đúng khi HTML được cho phép. Kiểm tra cả view/callsite khác, không đóng chỉ vì scanner ngừng alert.

### Bài 10 — DAST retest bị dừng vì ứng dụng mất sức khỏe

Trong khi ZAP đang active scan theo scope, readiness lỗi, queue lag tăng và số response 500 tăng. Một thành viên đề xuất tăng concurrency để sớm kết thúc.

**Đáp án:** áp dụng **stop policy ngay**. Giữ timestamp, request IDs và artefact partial trong vùng hạn chế, đánh dấu `SCAN_INTERRUPTED/ENVIRONMENT_ISSUE`, điều tra và khôi phục lab. Không tăng tải để “đủ bằng chứng”, không lấy các response 500 làm chứng cứ khai thác injection khi chưa biết nguyên nhân.

### Bài 11 — Sửa ở staging nhưng rollback production

Bản vá được xác minh trên staging `D_fix`, sau đó promote lên production. Một regression khiến team rollback production về `D_old`.

**Đáp án:** status **Verified Fixed ở staging D_fix** vẫn mô tả đúng lượt thử cũ, nhưng **production có thể lại mang lỗ hổng**. Cần ghi event rollback, image hiện đang phục vụ, owner/risk, biện pháp bù/đề xuất hotfix và retest sau deploy mới. Không xóa lịch sử verification; cập nhật scope/environment trạng thái hiện hành.

### Bài 12 — Semgrep sạch, CodeQL còn đường nguy hiểm ở export

Fix SQL injection đã sửa preview. Semgrep và targeted ZAP cho preview đều không báo. CodeQL xác định một helper cũ vẫn được gọi bởi export CSV.

**Đáp án:** chưa khắc phục đầy đủ **root cause trên các đường liên quan** nếu export vẫn nhận input không tin cậy vào raw SQL text. Rà CodeQL path và xác minh API/wrapper; sửa shared helper/export hoặc khoanh vùng finding riêng theo policy. Không suppress CodeQL vì DAST chỉ test preview.

### Bài 13 — Retest có 0 alerts nhưng ZAP tự refresh token

Nhóm muốn xác minh fix CSRF. ZAP được cấu hình để tự nhận diện và đưa token hợp lệ vào mọi request POST, nên quét không tạo được ca “thiếu CSRF token”.

**Đáp án:** cơ chế tự giữ token hợp lệ hữu ích khi scan **các lỗi khác**, nhưng không phải negative control cho CSRF. Cần thiết kế test riêng trong lab với authenticated session, request thiếu/sai token và state assertions; ghi mode/config của ZAP để người đọc hiểu giới hạn.

### Bài 14 — ZAP không còn alert sau khi endpoint retired

Owner đã gỡ API v1 như một phần thay đổi sản phẩm được phê duyệt. Original finding trên v1 không còn DAST alert; service v2 giữ chức năng tương đương và có quyền dữ liệu mới.

**Đáp án:** xác minh **retirement contract** ở ingress, đúng method/version selector và không còn gọi handler/tạo side effect cũ. Đánh giá v2 với owner/tenant policy đúng; phân loại finding v1 theo workflow `RESOLVED_BY_REMOVAL` hoặc tên tương đương có bằng chứng. Không nói “SQL sink v1 đã được sửa bằng parameterization” nếu chỉ **gỡ đường truy cập**; root cause của code vẫn phải được quản lý nếu có đường gọi khác.

### Bài 15 — Tạo hồ sơ retest hoàn chỉnh

Điền biểu mẫu dưới đây cho một finding lab do bạn sở hữu:

```text
Finding / source / sink / root cause:
Expected safe behavior and functional behavior:
Before commit + scanner/ruleset/profile:
Fix commit / PR / reviewer:
New unit/integration regression tests:
Build image digest and actual deployed digest:
Staging host, ingress, auth canary:
Role/tenant, valid fixture, business state:
SAST Semgrep run + results + parse status:
SAST CodeQL database/extraction + SARIF:
DAST ZAP run + scan mode + target coverage:
Positive control and negative security controls:
Health, side effects, cleanup and scan completion:
New findings and untested paths:
Raw/derived evidence refs, manifest/digest:
Decision (verified/pending/false positive/etc.):
Confidence, limits, owner and retest date:
```

**Tiêu chí đạt:** một reviewer độc lập có thể trả lời **đã sửa gì, chạy trên phiên bản nào, điều kiện test có hợp lệ không, biện pháp an toàn được kiểm chứng bằng oracle gì và phần nào chưa được kiểm tra**. Không đạt nếu chỉ ghi “Semgrep PASS / ZAP PASS”.

## 18. Checklist kỹ thuật trước khi đánh dấu VERIFIED_FIXED

### Finding và bản sửa

- [ ] Có ID finding, hypothesis, root cause, source/sink và phạm vi ảnh hưởng rõ ràng?
- [ ] Bản sửa xử lý **nguyên nhân tại sink/security boundary**, không chỉ che alert hoặc status lỗi?
- [ ] Có commit/PR, code review, mô tả biện pháp và regression tests?
- [ ] Đã xem các callsites/helpers, API version, export, job nền hoặc vai trò dùng chung?
- [ ] Có kiểm tra security fix không phá luồng hợp lệ theo contract?
- [ ] Không thay finding cũ bằng một “suppress” rộng nếu chưa có lý do/approval?

### SAST trên bản đã sửa

- [ ] Semgrep thực sự chạy đúng source commit?
- [ ] Có tool version, config/ruleset digest và file/module scope?
- [ ] Có kiểm tra parse errors, skipped files, exclusions và output hoàn chỉnh?
- [ ] CodeQL database được tạo từ **đúng source/build**, không dùng stale extraction?
- [ ] CodeQL query pack, source coverage, build/extraction status được ghi rõ?
- [ ] Đã đối chiếu finding gốc theo source/sink/rule ID thay vì chỉ tổng alert?
- [ ] Nếu ruleset/tool thay đổi, có ghi drift và giới hạn so sánh?
- [ ] Finding còn xuất hiện đã được triage bằng implementation/test evidence?
- [ ] False positive được xác minh cụ thể, không tắt toàn bộ detector để có kết quả sạch?

### DAST và runtime provenance

- [ ] Có bằng chứng fix commit → build → immutable artifact digest → deployed service?
- [ ] Đã kiểm tra ingress/host, build/config và trạng thái replicas/rollout phù hợp?
- [ ] Target nằm trong **scope cấp quyền**, không quét nhầm production/đối tác?
- [ ] Health/readiness và dependency baseline thành công?
- [ ] User/session/role/tenant phù hợp, canary xác nhận đúng identity?
- [ ] Fixture/resource tồn tại, workflow state và schema/method/Content-Type hợp lệ?
- [ ] Positive control chứng minh luồng nghiệp vụ thật hoạt động?
- [ ] Test negative giữ điều kiện khác ổn định để kiểm chứng đúng security boundary?
- [ ] ZAP History và scan mode cho thấy route/field/sink hoặc oracle đúng đã được kiểm tra?
- [ ] Không dùng HTTP 401/403/404/422 hoặc 302→200 login để tuyên bố injection đã sửa?
- [ ] Active DAST được duyệt, có rate/concurrency/time giới hạn và stop policy?
- [ ] Có postflight health, fixture integrity và cleanup, kể cả khi scan fail?

### Oracle và hồi quy

- [ ] Với SQL: xác minh binding/allowlist ở đúng sink, không chỉ response không lỗi?
- [ ] Với XSS: kiểm tra output context, DOM rendering và những view liên quan?
- [ ] Với BOLA: positive owner và negative other-owner/tenant trên resource có thật?
- [ ] Với CSRF: cùng phiên authenticated, token đúng thành công, token thiếu/sai bị chặn và state không đổi?
- [ ] Với redirect/Host: Location/URL builder và trust proxy policy đúng trên ingress được thử?
- [ ] Với config/dependency: đúng config/image/version đã được áp dụng ở runtime?
- [ ] Đã kiểm tra những paths dùng shared code hoặc phương thức khác thay vì chỉ nơi có alert?
- [ ] Những kỹ thuật N/A được giải thích và có test thay thế phù hợp?

### Kết quả, bằng chứng và quyết định

- [ ] Có run ID cho mỗi scanner, source/build/version metadata, timestamp UTC?
- [ ] Có raw report, execution log và derived report đã xử lý dữ liệu nhạy cảm?
- [ ] Có evidence refs/hashes hoặc manifest theo chính sách?
- [ ] Không đưa token, cookie, reset link, secret, PII hoặc session raw lên ticket rộng?
- [ ] Phân biệt **NO_MATCHING_FINDINGS**, **FALSE_POSITIVE**, **FALSE_NEGATIVE**, **NOT_TESTED**, **ANALYSIS_INCOMPLETE** và **VERIFIED_FIXED**?
- [ ] Coverage gắn finding/role/field/state, có mẫu số và các gaps?
- [ ] SAST/DAST bất đồng đã được giải thích bằng source/runtime evidence?
- [ ] Reviewer và approver ghi lý do, thời điểm và giới hạn kết luận?
- [ ] Accepted risk (nếu có) có owner, biện pháp bù, expiry và quyền phê duyệt?
- [ ] Retest status theo **môi trường và artifact**, không gộp staging/prod?
- [ ] Có kế hoạch rollout, smoke check, rollback và cơ chế mở lại finding nếu lỗi quay lại?
- [ ] Quality gate không biến scan fail hoặc thiếu coverage thành PASS?

## 19. Kết luận

**Chạy lại SAST và DAST trên phiên bản đã khắc phục** là quá trình kiểm chứng **đúng vấn đề, đúng mã, đúng bản triển khai và đúng điều kiện thử**. Semgrep/CodeQL giúp kiểm tra sự thay đổi của đường source→sink và biện pháp bảo vệ trong mã; ZAP và test HTTP/browser giúp xác minh bản chạy thực tế, phiên, quyền, dữ liệu và hành vi sau sửa. Không công cụ nào tự bảo đảm toàn bộ ứng dụng an toàn, và **hai báo cáo không có alert không thay được bằng chứng bản sửa đã xử lý nguyên nhân gốc**.

Quy trình đáng tin cậy gồm **finding/root cause rõ → fix commit có review → SAST trên revision/ruleset được ghi → build artifact có digest → triển khai staging đúng digest → DAST preflight hợp lệ → positive/negative controls và regression tests → kiểm tra health/cleanup → evidence + triage + reviewer decision → rollout được kiểm soát**. Khi scanner không đến đúng sink, database CodeQL lỗi, role/fixture sai hoặc phiên bản deployed không khớp, hãy ghi **INCOMPLETE/PENDING_RETEST** thay vì cho release “xanh” giả.

Một finding chỉ nên được đánh dấu **VERIFIED_FIXED cho phạm vi đã thử** khi reviewer có thể chỉ rõ **đã sửa kiểm soát nào, với bằng chứng mã nào, trên build nào, bằng oracle runtime nào và còn giới hạn gì**. Đây là điểm khác biệt giữa việc “chạy lại scanner” và việc thực hành DevSecOps có trách nhiệm, có thể kiểm toán và thực sự giúp giảm rủi ro.
