# Quét đầy đủ định kỳ để bổ sung cho quét phần thay đổi

Một pull request (PR) chỉ sửa vài dòng nhưng có thể làm thay đổi **luồng dữ liệu và ranh giới bảo mật của cả hệ thống**. Chẳng hạn, PR thêm một route gọi lại helper đã có lỗi từ trước, thay một annotation phân quyền, đổi cấu hình reverse proxy hoặc nâng phiên bản một thư viện khiến quy tắc phân tích tìm thấy đường dẫn mới. Nếu pipeline chỉ quét file hoặc dòng được sửa, một số lỗ hổng vẫn có thể nằm trong những phần mã **không đổi**. Ngược lại, nếu chạy toàn bộ SAST và DAST sâu ở mọi commit, thời gian phản hồi và chi phí tài nguyên có thể vượt khả năng của nhóm.

Giải pháp thường là **hai vòng kiểm thử bổ sung**:

- **Vòng nhanh theo thay đổi (change-focused):** chạy khi mở/cập nhật PR, ưu tiên kết quả gần phần code được sửa, giữ phản hồi ngắn để developer có thể sửa ngay.
- **Vòng đầy đủ định kỳ (scheduled full scan):** quét **phạm vi nguồn và ứng dụng đã phê duyệt** theo lịch, tìm cả lỗ hổng nằm ngoài diff, áp dụng bộ rule mới và kiểm tra những đường nghiệp vụ mà PR scan không bao phủ.

Bài thuộc chương **Tích hợp CI/CD** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là dùng **Semgrep và CodeQL** để phân tích bảo mật mã nguồn (SAST), **OWASP ZAP** để kiểm thử ứng dụng đang chạy (DAST), rồi **đọc, xác minh và xử lý cảnh báo**, quản lý false positive và đưa cả hai vòng vào pipeline với điều kiện chạy, bằng chứng và quality gate rõ ràng.

**Sau bài này, bạn có thể:**

1. Giải thích vì sao quét thay đổi nhanh nhưng không đủ thay cho đánh giá toàn bộ repository và ứng dụng đang chạy.
2. Thiết kế lịch quét đầy đủ theo rủi ro, không chỉ chạy một cron rồi gọi là hoàn thành.
3. Chọn scope và profile cho Semgrep, CodeQL và ZAP ở PR, nhánh chính, lịch định kỳ và trước release.
4. Tách **độ rộng phạm vi** khỏi **độ sâu phân tích** và tách quét ZAP thụ động khỏi quét chủ động có tác động.
5. Tạo manifest phiên quét, báo cáo coverage, scanner health, auth health và dữ liệu so sánh kết quả qua các đợt.
6. Dedupe finding, xác định finding mới/cũ/đã sửa và phân biệt baseline/suppression với quyết định chấp nhận rủi ro.
7. Xử lý lỗi job, thiếu coverage, ứng dụng staging không sẵn sàng và findings có độ tin cậy khác nhau bằng cổng chất lượng minh bạch.
8. Thiết kế CI/CD có secrets, permissions, resource budget và cơ chế cleanup phù hợp; không biến quét định kỳ thành một nguồn rò rỉ hoặc gián đoạn dịch vụ.

> **Phạm vi an toàn:** Các lệnh và workflow sau là ví dụ có điều kiện, dành cho repository và staging đã được cấp quyền. Không chạy active DAST trên production, hệ thống có người dùng thật, đối tác ngoài scope hoặc nơi không có cơ chế reset dữ liệu. Quét đầy đủ **không đồng nghĩa** với thử mọi payload/hành động nguy hiểm; “đầy đủ” chỉ có ý nghĩa trong phạm vi và policy đã công bố.

## 1. Hiểu đúng “quét phần thay đổi” và “quét đầy đủ”

### Quét phần thay đổi có nhiều biến thể

Một số đội dùng cùng một tên nhưng nói về kỹ thuật khác nhau:

| Kiểu | Đơn vị chọn | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Changed-line gating** | Chỉ chặn finding gắn với dòng mới/sửa | Giảm nhiễu từ nợ bảo mật cũ | Finding bị ảnh hưởng bởi PR nhưng nằm ở dòng không đổi có thể không bị chặn |
| **Changed-file scan** | Chạy rule trên file có trong diff | Tốn ít tài nguyên | Bỏ sót đường gọi/source/sink ở file khác; thay đổi build/config có thể bị bỏ qua |
| **Incremental engine analysis** | Engine tận dụng kết quả/trạng thái đã phân tích trước | Có thể phân tích rộng hơn mà không tính lại mọi thứ | Phụ thuộc engine, bộ nhớ đệm, model, phiên bản và cấu hình |
| **Full scan, PR-scoped reporting** | Quét rộng nhưng báo hoặc gate findings mới của PR | Kết quả codeflow rộng, developer không bị ngập bởi nợ cũ | Tốn tài nguyên hơn và cách xác định “mới” cần baseline đáng tin |
| **API smoke / guided journey** | Một số route và hành trình chính | Phát hiện regression nhanh | Không bao phủ tất cả endpoint, role, state và DOM sink |

**Không đồng nhất** “quét chỉ những dòng thay đổi” với “engine thật sự chỉ phân tích những dòng đó”. Ví dụ, một hệ thống có thể chạy phân tích **toàn repository** nhưng chỉ trình bày findings mới do PR. Đây là sự khác biệt quan trọng khi đánh giá false negative và chi phí.

### Quét đầy đủ nghĩa là gì?

Với SAST, “full” thường là:

- Phân tích **toàn bộ source/target scope** của dịch vụ trên commit được chọn, không loại file vì không có trong diff.
- Bao gồm languages, modules, generated source cần thiết, build/extraction và bộ rule/query được duyệt.
- Có metadata cho những phần bị loại trừ có lý do: vendored code, generated files, test fixtures hoặc third-party snapshots.
- Đảm bảo quality của build/indexing: không chỉ thấy tool exit code thành công.

Với DAST, “full” nên được định nghĩa theo **API operations, routes, UI states, roles, authentication contexts, môi trường và chính sách kiểm thử**. Nó không có nghĩa “scanner tự thử tất cả mọi thứ trên Internet” hoặc “quét vô hạn từng URL”.

### So sánh nhanh

| Tiêu chí | PR/change-focused | Scheduled full |
|---|---|---|
| Thời điểm | Khi PR/commit thay đổi | Theo cron, manual trigger, trước release hoặc theo sự kiện rủi ro |
| Đối tượng chính | Thay đổi vừa đưa vào và luồng liên quan | Toàn scope nguồn/ứng dụng được duyệt |
| Mục tiêu | Phản hồi nhanh, ngăn thêm nợ mới | Tìm nợ cũ, regression, findings từ rule mới và khoảng trống coverage |
| SAST | Semgrep/CodeQL profile phù hợp và baseline PR | Toàn module, rule/query profile đầy đủ hơn, build chính xác |
| DAST | Smoke API/browser, passive scan hợp lý | Discovery đầy đủ hơn, nhiều role/state, active scan **nếu được phép** |
| Thời gian | Ngắn, phù hợp vòng review | Có thể dài, cần budget và capacity |
| Gate | Ưu tiên high-confidence mới/chạm trực tiếp | Phân loại theo severity, owner, exploitability, SLA và backlog |
| Báo cáo | PR comment hoặc status check đã giảm dữ liệu | Dashboard, trends, ticket, release risk assessment |
| Rủi ro vận hành | Thấp nếu giới hạn phạm vi | Cao hơn với crawl sâu/active DAST, phải cô lập và kiểm soát |

## 2. Vì sao quét diff có thể bỏ sót lỗi?

### 2.1. Luồng source-to-sink xuyên tệp

Giả sử controller mới gọi một helper đã có từ lâu:

```java
// NewController.java - thay đổi trong PR
@GetMapping("/api/search")
public List<Result> search(@RequestParam String q) {
    return legacySearchService.search(q);
}
```

```java
// LegacySearchService.java - không thay đổi trong PR
public List<Result> search(String q) {
    String sql = "SELECT * FROM items WHERE name = '" + q + "'";
    return jdbcTemplate.query(sql, mapper);
}
```

Nếu chỉ quét file mới, tool có thể không thấy SQL sink nằm ở file không đổi. Một phân tích dataflow rộng hơn hoặc full scan có thể xác định source mới được nối với sink cũ.

**Khắc phục thật:** prepared statements và parameter binding, không phải thay regex validation trên `q`.

### 2.2. Rule/query thay đổi nhưng code không đổi

Khi đội bảo mật cập nhật Semgrep rule pack, CodeQL query suite, framework model hoặc sanitizer logic, các cảnh báo mới có thể xuất hiện trên code **không được sửa từ lâu**. Nếu chỉ chạy rule khi file thay đổi, lỗ hổng có thể không bao giờ được kiểm tra.

### 2.3. Dependencies và cấu hình làm thay đổi rủi ro

- Một thư viện hoặc runtime được nâng cấp/đổi cấu hình; đường code cũ trở nên reachable hoặc behavior khác.
- Route mới trong gateway làm lộ endpoint trước đây chỉ nội bộ.
- Thay IAM/feature flag cho phép gọi handler cũ từ vai trò khác.
- Một thay đổi cache/reverse proxy ảnh hưởng tất cả controller.
- Credential/secret cũ được phát hiện bởi detector mới.
- Một service khác đổi contract khiến input trước đây đã được kiểm soát trở thành dữ liệu không đáng tin.

Không phải mọi trường hợp là lỗ hổng do PR tạo ra, nhưng chúng vẫn cần đánh giá theo **tình trạng hiện tại của sản phẩm**, không chỉ lịch sử thay đổi file.

### 2.4. DAST có trạng thái và authentication

Một PR chỉ thay template nhưng lỗi có thể nằm ở một endpoint quản trị cũ, một SPA route chỉ xuất hiện sau khi login, hoặc API cần chuỗi create → submit → approve. Smoke test không tới đúng state/role sẽ không phát hiện lỗi đó.

### 2.5. Findings có “địa điểm” khác với “nguyên nhân”

Một PR thay đổi method xác thực có thể làm cho dữ liệu không đáng tin đi đến một dòng `innerHTML` cũ. Finding nằm ở **dòng không đổi** nhưng lỗi chỉ phát sinh khi luồng mới được bật. Vì thế quality gate phải cân nhắc **nguồn gốc thay đổi, đường dữ liệu và bề mặt bị ảnh hưởng**, không dựa duy nhất vào so sánh số dòng.

**Quy tắc:** Không có alert trong PR scan chỉ chứng minh “không tìm thấy trong phạm vi PR scan đã chạy thành công”, chứ không phải “repository hiện an toàn”.

## 3. Hai vòng quét, một mô hình quản trị kết quả

```mermaid
flowchart TD
    A["PR / push"] --> B["Fast SAST + contract/authorization tests"]
    B --> C["PR-scoped triage / quality gate"]
    C --> D["Merge vào nhánh chính"]
    D --> E["Build + deploy staging"]
    E --> F["Lightweight DAST smoke/passive"]
    D --> G["Scheduled / manual full SAST"]
    E --> H["Scheduled full DAST trong staging cô lập"]
    G --> I["Normalize + dedupe findings"]
    H --> I
    F --> I
    I --> J["Triage: confirmed / FP / needs verification"]
    J --> K["Ticket + owner + SLA + test regression"]
    K --> L["PR fix + xác minh trên artifact mới"]
```

Cả hai vòng nên dùng **một bộ nhận diện finding và chính sách xử lý nhất quán**, nhưng không bắt buộc có **cùng quality gate**.

- PR có thể chặn một lỗi high-confidence mới.
- Full scan có thể phát hiện nợ bảo mật tồn tại lâu và tạo ticket/plan theo SLA.
- Một lỗi nghiêm trọng, reachable, có khả năng ảnh hưởng thực vẫn có thể cần chặn release/rollout, dù tìm thấy trong full scan.
- Việc “không chặn PR vì nợ cũ” **không phải** quyết định bỏ qua nợ cũ; nó chỉ tách mục tiêu phản hồi developer và quản trị rủi ro.

### Đừng đánh đồng status với severity

Một finding có severity HIGH từ scanner chưa chắc khai thác được: cần kiểm tra nguồn, sink, điều kiện auth, environment và các biện pháp kiểm soát. Ngược lại, một cảnh báo MEDIUM trên route public, có tác động cross-tenant, có thể ưu tiên cao hơn sau khi xác minh.

Cần giữ các nhãn:

```text
CONFIRMED
NEEDS_VERIFICATION
FALSE_POSITIVE
FIXED
ACCEPTED_RISK (có owner + expiry)
SCAN_INCOMPLETE
SCAN_FAILED
OUT_OF_SCOPE
```

Một finding **không xuất hiện ở đợt quét mới** chỉ nên đánh dấu `FIXED` sau khi đảm bảo tool/query/scope vẫn chạy đúng và có regression test, không chỉ vì file hay target bị loại trừ.

## 4. Chọn lịch quét đầy đủ theo rủi ro

Không tồn tại một cron đúng cho mọi doanh nghiệp. Hãy dựa trên:

- **Mức phơi nhiễm:** Internet-facing, dữ liệu nhạy cảm, thanh toán, quyền quản trị hoặc multi-tenant.
- **Tần suất thay đổi:** số PR, deployment, hotfix và release.
- **Tính biến động rule và dependency:** cập nhật detector, framework, runtime và external integrations.
- **Chi phí quét:** CodeQL database/build, Semgrep interfile scan, ZAP browser crawl/active scan, tài nguyên staging.
- **Tác động:** request rate, transaction side effects, queue/email, cache, rate limiter và khả năng reset fixture.
- **Mức độ cần mới của bằng chứng:** SLA nội bộ, audit window, lịch release, alerting từ sản phẩm.

### Ma trận lịch ví dụ

| Lớp bảo vệ | Trigger gợi ý | Scope | Kết quả sử dụng |
|---|---|---|---|
| PR SAST | Mỗi PR/cập nhật | Đánh giá thay đổi, tùy khả năng engine | Gating mã mới và phản hồi developer |
| PR unit/integration | Mỗi PR | Validation/authz/SQL/DOM đã biết | Regression trước merge |
| Post-deploy DAST smoke | Sau deploy staging | API chính, auth, vài browser journeys | Xác nhận bản deploy còn kiểm tra được |
| Full Semgrep | Hàng ngày hoặc vài lần/tuần theo risk | Toàn repository/module ưu tiên | Backlog toàn diện, rule changes |
| Full CodeQL | Hàng ngày/tuần theo build cost | Full extraction + bộ query được duyệt | Dataflow rộng và code scanning trends |
| ZAP passive/discovery | Sau deploy hoặc định kỳ | Staging, role/route trong allowlist | Coverage HTTP, headers và baseline |
| ZAP active (phân đoạn) | Hàng tuần/đợt release **nếu được phê duyệt** | Staging cô lập, endpoint có tác động được kiểm soát | Xác minh sâu bề mặt động |
| On-demand full | Sau incident, nâng rule, đổi auth/proxy lớn | Theo vùng ảnh hưởng, có thể toàn hệ thống | Đánh giá thay đổi rủi ro ngoài diff |

Tần suất trong bảng là **gợi ý để thiết kế**, không phải quy định bắt buộc. Có hệ thống cần full SAST mỗi ngày, có nhóm phải chia theo service; với active DAST, độ an toàn và phạm vi quan trọng hơn việc ép chạy hàng đêm.

### Ngoài cron cần trigger theo sự kiện

- Release candidate hoặc trước khi chuyển sang production.
- Nâng major version của framework, proxy, authentication provider.
- Bổ sung API route/tenant model/role mới.
- Thay rule pack, CodeQL model hoặc ZAP add-on/policy.
- Một phát hiện nghiêm trọng từ production, red team hoặc bug bounty.
- Sau khi một full scan đã bị lỗi, bị bỏ qua hoặc quá hạn.
- Sau khi thay cách extract/build làm CodeQL scope khác đi.

**Lịch quét không bảo đảm job thực sự chạy và có kết quả hữu ích.** Phải theo dõi lần cuối chạy thành công, độ tươi kết quả và trạng thái coverage. Không có báo cáo vì cron bị trì hoãn hoặc runner thiếu capacity không phải “0 finding”.

## 5. Xác định mẫu số coverage trước khi đo

Trong SAST, “quét tất cả” là một tuyên bố không rõ nếu không có **inventory**:

| Thành phần | Câu hỏi coverage |
|---|---|
| Repository và branch | Đã quét commit SHA nào, nhánh nào? |
| Modules/services | Có đủ backend, frontend, worker, shared libraries? |
| Languages | Java/Kotlin, JavaScript/TypeScript, Python, IaC hoặc ngôn ngữ khác trong scope? |
| Build extraction | CodeQL đã tạo database đúng theo build thật hay bỏ qua generated/compiled paths? |
| Rule/query suites | Những nhóm CWE nào được bật, rule nào bị disable có lý do? |
| Include/exclude | Có bỏ qua `src/test`, generated code, vendor, submodule hay file đặc thù? |
| Detector health | Số rule chạy được, errors, unsupported syntax, timeout, parser errors |
| Secrets/reporting | Credential và code snippets có được xử lý trước khi publish? |

Trong DAST, mẫu số nên đến từ **API contract (OpenAPI), router inventory, UI states và owner xác nhận**:

| Thành phần | Câu hỏi coverage |
|---|---|
| Origin/hosts | Đúng staging host và API subdomains đã được cho phép? |
| API operations | GET/POST/PATCH/DELETE và path templates quan trọng có được chạm? |
| Roles/tenants | Anonymous, buyer, admin, support hoặc các vai trò trong policy? |
| Business states | Draft, submitted, approved, error, empty state, pagination? |
| Authentication | Session và token có hiệu lực trong suốt scan? |
| SPA routes | Dynamic pages, modal, lazy loading và API call do JavaScript tạo? |
| Input classes | Query, path, JSON body, headers, upload, redirect, cookie policy? |
| Output contexts | HTML text, attribute, JSON, DOM, URL, error pages? |
| Scan exclusions | Endpoint ghi/xóa, external origins và tích hợp thật có được ghi rõ? |
| HTTP health | Bao nhiêu 401/404/409/429/500 làm scan không tới mục tiêu? |

### Coverage bằng số request có thể đánh lừa

Một spider gửi 12.000 request nhưng 90% trả `401` không có nghĩa đã kiểm thử chức năng protected. Tương tự, Semgrep quét 100% file có thể **không** phân tích được codeflow cần modeling framework; CodeQL build thành công không đảm bảo mọi module được extract.

**Kết luận coverage luôn có phạm vi:** “Đã phân tích 100% module trong danh mục full-SAST ở commit X bằng rule profile Y”, chứ không phải “100% lỗ hổng đã bị tìm ra”.

## 6. Chọn profile Semgrep, CodeQL và ZAP theo vòng quét

### Semgrep

Ở PR:

- Rule nhanh/high-signal cho code mới: injection, dangerous DOM APIs, secrets trong code, auth/permission patterns.
- Tùy engine/product, có thể chỉ report finding mới so baseline hoặc scan changed files có giới hạn.
- Cần test detector bằng fixture để biết rule có bắt được source/sink qua wrapper không.

Ở full scan:

- Chạy bộ rule review rộng hơn, gồm quy tắc tùy biến theo framework, controllers, DTO, raw SQL, template output, file upload và logging.
- Quét cả code cũ trong scope, phát hiện khi rule/rulepack thay đổi.
- Ghi rõ rule pack version; nếu baseline thay đổi, phân loại new-by-detector thay vì mặc nhiên “PR mới tạo”.

**Cẩn trọng:** Quy tắc Semgrep có thể là pattern-only hoặc taint mode; khả năng xử lý dataflow liên file/phức tạp phụ thuộc engine và phiên bản. Không coi một quy tắc mẫu là phân tích toàn chương trình.

### CodeQL

Ở PR:

- Có thể chạy CodeQL extraction rộng rồi dùng kết quả code scanning để ưu tiên alerts liên quan PR.
- Với ngôn ngữ yêu cầu build, cần mô hình build/extraction đúng; không bỏ qua module vì tối ưu thời gian mà không ghi coverage.
- Không đồng nhất **PR-scoped alerts** với **PR-scoped database extraction**.

Ở full scan:

- Tạo database/extract từ toàn bộ source scope cần thiết.
- Chạy security query suite được phê duyệt, có thể thêm security-extended/custom queries theo budget.
- Ghi commit, language, database/extraction/build health, queries và tool version.
- Phân tích những thay đổi mô hình framework mà query mới bắt được trên code cũ.

CodeQL/SARIF có thể lưu vị trí source, codeflow và snippets nhạy cảm; phải áp dụng chính sách xử lý evidence trước khi xuất lên nơi có quyền đọc rộng.

### ZAP

Ở PR hoặc sau deploy:

- Guided API/browser smoke cho route và role cốt lõi, passive analysis của traffic được phép.
- Không tự active scan mọi API mutation chỉ vì có OpenAPI.
- Cần tạo dữ liệu fixture và đăng nhập đúng, kiểm tra scanner không chỉ thấy trang login.

Ở full scheduled:

- Import OpenAPI và duyệt UI routes/SPA states theo allowlist.
- Bao phủ những vai trò, tenants và workflow được phép kiểm thử.
- Có thể chạy passive scan và **active scan riêng** cho vùng staging cô lập, có budget, session handling và rollback.
- Tách kết quả scanner không tới operation với lỗ hổng bảo mật đã được kiểm chứng.

“Full ZAP scan” theo tên một mode của công cụ **không đảm bảo toàn bộ ứng dụng đã được bao phủ**. Chọn strategy dựa trên permission, route inventory, trạng thái và hành vi thật.

## 7. Mô hình dữ liệu cho hai vòng: findings, baseline và trạng thái

Cần thống nhất đầu ra từ các tool để có thể so và triage. Một finding nên có:

```yaml
finding_id: SEC-ORDER-017
tool: CodeQL
rule_id: java/sql-injection
category: SQL_INJECTION
cwe: CWE-89
service: orders-api
artifact: "approved-commit-digest"
environment: staging
source_class: HTTP_QUERY
sink_class: JDBC_RAW_SQL
location_ref: "restricted-source-location"
route_template: "/api/orders/search"
first_seen: "YYYY-MM-DD"
last_seen: "YYYY-MM-DD"
scanner_scope: FULL_SAST
status: NEEDS_VERIFICATION
owner: orders-team
evidence_ref: "EV-RESTRICTED-017"
```

Đây là schema **minh họa**; không phải finding thật. Trường source/sink chỉ điền khi có bằng chứng. Không chép bearer token, full request, source snippets chứa bí mật hoặc object data vào dashboard.

### Baseline có ít nhất hai nghĩa

1. **Baseline kỹ thuật so sánh:** tập finding hoặc commit/scan dùng làm mốc xem alert xuất hiện mới hay đã tồn tại.
2. **Baseline chấp nhận nợ bảo mật:** tập finding cũ được ghi nhận, có owner/risk treatment/SLA, không nhất thiết chặn mỗi PR.

Không đồng nhất hai thứ. Nếu một finding từng tồn tại trong baseline kỹ thuật nhưng hiện reachable trên route public với impact cao, vẫn phải xử lý theo rủi ro. **Bỏ qua vì không mới** không tương đương **chấp nhận rủi ro**.

### Trường nào làm fingerprint?

Một ID hoặc fingerprint có thể dùng:

- Tool/rule identity và loại vulnerability.
- Service/route hoặc package/framework context.
- Vị trí code đã normalized, source/sink signature.
- Đường callflow/parameter có tính ổn định.
- Phiên bản rule/model để hiểu alert mới do detector đổi.

**Tránh chỉ ghép line number hoặc URL thô**: di chuyển code hoặc ID động có thể tạo duplicate; hash dữ liệu cá nhân hay token lại có nguy cơ làm rò khả năng đối chiếu. Với DAST, dùng **route template + method + input class + issue type + auth context**, không dùng session ID làm khóa.

### Đọc thay đổi giữa các phiên

| Scan trước | Scan mới | Nhãn sơ bộ | Hành động |
|---|---|---|---|
| Không có | Có finding | `NEW_DETECTED` | Triage, xem đổi code/rule/coverage |
| Có | Vẫn có | `PERSISTING` | Đánh giá SLA, trạng thái khắc phục |
| Có | Không còn | `NOT_REOBSERVED` | Đảm bảo scope/rule/fixtures đạt rồi xác minh fix |
| Có nhưng tool không chạy | Không có report | `SCAN_FAILED` | Không đánh dấu fixed |
| Có nhưng route không tới do login | Không quan sát | `SCAN_INCOMPLETE` | Sửa auth/journey |
| Một rule ID đổi tên | Alert mới có vẻ trùng | `POSSIBLE_REKEY` | Map rule migration |
| Lỗ hổng chỉ thấy khi rule mới bật | Không có ở baseline | `NEW_BY_DETECTOR` | Triage, không mặc định do code mới |
| Đã fix nhưng regression test fail | Không có alert scanner | `REOPEN_OR_REVIEW` | Ưu tiên behavior thật |

**Không dùng “alert biến mất” làm điều kiện đóng tự động.** Cần biết detector còn hoạt động, location vẫn trong scope và code đã thay đổi đúng root cause hay chưa.

## 8. Lập manifest để quét có thể tái hiện

Một scheduled scan nên có một manifest **không chứa secret** làm bằng chứng:

```yaml
scan_id: full-sec-2026w49-orders-api
trigger: schedule
scan_profile: FULL
service: orders-api
source:
  commit_sha: "approved-commit-digest"
  branch: main
  repo_scope: "all approved source modules"
  rule_pack_ref: "approved-security-rules-version"
sast:
  semgrep:
    mode: full
    ruleset: "team-approved"
    health: PENDING
  codeql:
    mode: full-database
    languages: [java-kotlin, javascript-typescript]
    query_suite: "approved-security-suite"
    extraction_health: PENDING
dast:
  environment: isolated-staging
  deployment_digest: "approved-image-digest"
  tools: [ZAP]
  policy: "approved-passive-and-scoped-active"
  expected_roles: [anonymous, buyer-A, buyer-B]
  expected_api_operations: "API contract reference"
  session_health: PENDING
quality:
  report_schema: "security-scan-summary-v1"
  coverage_status: PENDING
  scanner_status: PENDING
  publication_status: BLOCKED_UNTIL_VALIDATED
owner: appsec-team
```

**Không dùng literal version từ manifest minh họa làm mặc định production.** Hệ thống thực cần lưu digest/version có thể kiểm tra của tool binaries, query pack, containers và API contract.

### Snapshot matters

Để so hai lần quét, phải biết khác biệt đến từ:

- Code/commit.
- Thư viện/runtime/container.
- Cấu hình feature flags/proxy.
- Rule pack/query suite/model.
- Authentication/seed fixture.
- ZAP spider/scan policy và add-on versions.
- Đường mạng, WAF, rate limiter.
- Target environment và deploy digest.

Nếu tất cả đều đổi, một finding “mới” có thể do nhiều nguyên nhân; cần triage theo provenance, không tự quy trách nhiệm cho PR gần nhất.

## 9. Quản lý độ sâu/chi phí và phân đoạn full scan

Không bắt buộc một job duy nhất quét cả monorepo và toàn bộ web app ở mức tối đa.

### Phân nhóm theo risk và cost

| Nhóm | Ví dụ | Tần suất gợi ý | Điều kiện |
|---|---|---|---|
| Internet-facing/high risk | Auth, payment, multi-tenant APIs | Full SAST thường xuyên, DAST có lịch riêng | Staging an toàn, owner và SLA rõ |
| Core services | API nghiệp vụ thông thường | Full SAST định kỳ, targeted DAST | Có API inventory và session |
| Internal tools | Công cụ nội bộ | Phù hợp mức phơi nhiễm | Không bỏ qua chỉ vì “nội bộ” |
| Heavy builds | Monorepo Java/multi-language | Chia matrix/runner budget | Đảm bảo không sót module khi chia |
| Stateful workflows | Order approval, batch jobs | Staging riêng, fixture và giới hạn | Không chạy trên dữ liệu thật |
| Risky active checks | Upload, payment, delete, outbound webhook | Chỉ lab cô lập theo phê duyệt | Không tự đặt trong cron mặc định |

**Sharding phải có hợp đồng:** nếu chia job theo service, phải có một manifest tổng xác nhận **mọi shard bắt buộc đã hoàn thành**. Một job thất bại không được diễn giải là “service không có finding”.

### Ngân sách tài nguyên

- SAST: CPU, RAM, disk cho CodeQL database/extraction, thời gian build và query.
- DAST: số request/phút, đồng thời, crawl depth, max URLs, login cycles, API mutations, job polling.
- Staging: dữ liệu giả, seed/reset, quotas, rate limiting và bảo vệ các tích hợp ngoài.
- Repository: khả năng fetch lịch sử git, submodule, lockfile, ignore config và ruleset.
- Alert pipeline: số findings cần triage, dedupe và policy notification.

### Không làm quá tải pipeline

- Dùng **concurrency controls** để tránh hai full DAST active scan đè lên cùng fixture.
- Không để scheduled job trùng release deployment làm sai kết quả hoặc gây downtime.
- Chọn time budget và resource limits; hết budget phải ghi `SCAN_INCOMPLETE`.
- Nếu runner thiếu tài nguyên, phân đoạn theo module/service/role; không đơn giản bỏ đi rules quan trọng mà không ghi coverage gap.
- Có guard để không chạy full scan sau khi artifact staging thay đổi giữa chừng.

## 10. Chuẩn bị full SAST đúng artifact

Trước khi chạy Semgrep/CodeQL:

1. Chọn **commit SHA cụ thể** của nhánh chính hoặc release candidate; không quét một working tree đang thay đổi.
2. Xác nhận source inventory, languages, modules và các excludes có lý do.
3. Chọn rule pack và query suite với version/digest.
4. Với CodeQL, thiết lập build/extraction đúng cho từng ngôn ngữ; không bỏ compilation errors khi chúng làm mất module.
5. Kiểm soát third-party dependencies, package registries và build secrets.
6. Chạy Semgrep/CodeQL; ghi raw output trong vùng lưu trữ restricted nếu cần.
7. Validate files đầu ra, errors, number of rules, parser failures, query status và module coverage.
8. Chuẩn hóa findings theo schema và loại bỏ snippets/credentials trước khi publish.
9. Dedupe với lần full scan trước **có cùng hoặc tương thích scope**, không với một PR scan quá hẹp.
10. Gắn owner/risk treatment và alerting theo policy.

### Semgrep: minh họa lệnh quét toàn bộ

```bash
# Chỉ dùng trong repository và rulepack đã được phê duyệt.
# "rules/security" là thư mục ví dụ: phải tồn tại trong repo thật.
semgrep scan \
  --config rules/security \
  --json \
  --output semgrep-full.json \
  .
```

Để dùng trong CI thật, cần **pin phiên bản Semgrep**, xác minh engine/rules phù hợp và xử lý exit status. Một số chế độ chỉ trả lỗi cho findings khi dùng cấu hình/flag thích hợp; **không được hiểu exit code 0 mặc nhiên là zero findings**. Hãy đọc schema JSON và policy gate riêng. File `semgrep-full.json` có thể chứa code snippets; không đẩy thẳng lên artifact công khai.

### CodeQL: coverage không chỉ là query chạy xong

Trong kiến trúc minh họa, CodeQL có các pha:

```mermaid
flowchart LR
    A["Checkout đúng commit"] --> B["Detect languages/modules"]
    B --> C["CodeQL extraction/database creation"]
    C --> D["Build phù hợp / index health"]
    D --> E["Approved security queries"]
    E --> F["SARIF/findings + diagnostics"]
    F --> G["Sanitize + baseline/dedupe"]
```

Một SARIF được tạo ra nhưng **chỉ phân tích 1 trong 6 module** không phải full scan đạt yêu cầu. Phải kiểm tra chất lượng extraction, build, query diagnostics và expected modules. Không sao chép nguyên `.sarif` chứa source snippets/paths vào ticket rộng quyền.

## 11. Thiết kế full DAST không làm ảnh hưởng dữ liệu thật

Full DAST khó hơn full SAST ở chỗ scanner **tương tác với ứng dụng đang chạy** và có thể tạo side effect.

### Điều kiện trước khi quét

- **Môi trường:** staging cô lập, deploy digest cố định, không kết nối thanh toán/email/webhook thực.
- **Permission:** host/origin/paths, role, endpoints được phép, scan policy, rate budget và người chịu trách nhiệm.
- **Fixtures:** tài khoản giả cho anonymous, buyer-A/B, support/admin nếu hợp đồng cần; tài nguyên hợp lệ.
- **Stateful journeys:** login → list → detail → create/test → verify → cleanup theo quy trình.
- **Observability:** request correlation ID, edge/origin logs có giảm dữ liệu, metrics và kill switch.
- **Token/session handling:** refresh phù hợp, không để token thật ở report/HAR.
- **Exclusions:** endpoints xóa, gửi email, thanh toán, external redirect, jobs gây tác động ngoài scope.
- **Cleanup:** reset test namespace/database kể cả khi scanner crash.

### ZAP passive và active không giống nhau

| Profile | Bản chất | Rủi ro | Khi dùng |
|---|---|---|---|
| Proxy + passive analysis | Phân tích response từ traffic đã tạo | Thấp hơn, nhưng traffic tạo từ browser vẫn có thể gây tác động | Smoke/CI thường xuyên |
| Spider/AJAX/Client discovery | Duyệt để tìm route, form, API | Có thể kích hoạt GET có side effect, session, logout hoặc crawl trap | Scope và depth được kiểm soát |
| API import | Tạo danh mục operations từ OpenAPI | Type-correct request vẫn có thể thiếu dữ liệu/state | Bổ sung contract và fixture |
| Active scan | Chủ động gửi request/payload biến thể | Có thể ghi dữ liệu, gây tải, lock account hoặc tác động bên ngoài | Chỉ staging cô lập được phê duyệt |
| Manual validation | Chọn một finding và tái hiện có đối chứng | Phụ thuộc thao tác test | Confirm/false positive sau scanner |

**Không coi tên “ZAP full scan” là giấy phép tự động thực hiện mọi mutation.** DAST phải được định nghĩa theo scope của hệ thống, chứ không theo một nút bấm.

### Browser-driven discovery

SPA có thể chỉ gọi endpoint sau khi login, bấm tab hoặc chuyển state. Full DAST cần browser journeys thực tế:

```text
anonymous:
  GET / -> public pages -> authentication entry

buyer-A:
  login (test only)
  GET /api/orders -> select own order ID
  GET /api/orders/{id} -> inspect response
  open detail tab -> JS fetch on-demand
  logout

buyer-B:
  login separately
  GET /api/orders/{id-of-A} -> DENY (authorization control)
```

Không dùng ID đoán và không test BOLA bằng đối tượng không tồn tại. Nếu các request protected đều trả 401 do session hết hạn, scan là **auth coverage failure**, không phải một kết quả tốt.

### Kiểm soát vòng đời active scan

Một kế hoạch được duyệt cần ghi **thời gian, rate limit, request cap, concurrency, exclusions, rollback và người có quyền dừng**. Nếu gặp 429/503, login lỗi hoặc response của user khác, dừng và đánh giá; không tăng số request để “scan cho đủ”.

## 12. Lịch theo múi giờ và điều kiện chạy thực tế

Các hệ thống CI khác nhau có semantics khác nhau cho lịch chạy. Với **GitHub Actions** (minh họa), `schedule` dùng biểu thức cron theo UTC; workflow cần tồn tại trên default branch để được kích hoạt theo cơ chế của nền tảng. Các job theo lịch có thể bị trễ hoặc không chạy như dự tính khi có giới hạn nền tảng; vì vậy cần **freshness monitoring**, không chỉ đặt cron.

Ví dụ bảng lịch cho nhóm làm việc ở Việt Nam:

| Lịch mục tiêu | Biểu thức UTC ví dụ | Ý nghĩa |
|---|---|---|
| Chủ nhật 09:17 giờ Việt Nam (UTC+7) | `17 2 * * 0` | Full SAST hàng tuần |
| Thứ tư 10:23 giờ Việt Nam | `23 3 * * 3` | Full staging DAST profile |
| Mỗi ngày 08:31 giờ Việt Nam | `31 1 * * *` | Lightweight validation/report health |

Đây là ví dụ **không xét nhu cầu đổi giờ do khu vực khác**. Với một công ty nhiều múi giờ, nên ghi timezone/UTC conversion rõ trong runbook và dùng scheduler/notification theo nhu cầu thực, không viết “chạy 9 giờ” thiếu múi giờ.

### Điều kiện kích hoạt bổ sung

- `workflow_dispatch` hoặc trigger thủ công để chạy lại sau lỗi.
- Trước release hoặc sau thay đổi proxy/auth/schema có rủi ro.
- Sau nâng rule pack/query suite.
- Khi scan freshness quá hạn.
- Khi một đợt quét chủ động phải được owner phê duyệt.

**Không khởi động lại job chủ động bằng mọi giá.** Nếu staging đang dùng chung, cần kiểm tra approval/capacity; resume chỉ sau khi xác nhận state và cleanup.

## 13. GitHub Actions: skeleton full SAST định kỳ

Workflow ví dụ sau cho thấy **một job Semgrep full scan có kết quả dẫn xuất ở chặng sau**. Nó không tự bảo đảm production-ready: version/action cần được pin theo chính sách supply-chain, local ruleset phải tồn tại và sanitizer/report gate do tổ chức cung cấp.

```yaml
name: scheduled-full-security

on:
  schedule:
    - cron: "17 2 * * 0"    # UTC: Chủ nhật 09:17 tại VN
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: full-security-main
  cancel-in-progress: false

jobs:
  full-semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - name: Checkout default branch snapshot
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install approved Semgrep CLI
        run: |
          # Minh họa: pin version cụ thể trong pipeline thật.
          python -m pip install semgrep

      - name: Run full SAST for approved repository scope
        run: |
          mkdir -p restricted-output
          semgrep scan --config rules/security --json \
            --output restricted-output/semgrep-full.json .

      - name: Validate scan/report in restricted step
        run: |
          # Mẫu chính sách: không publish raw report.
          # Tích hợp parser/sanitizer/gate của tổ chức tại đây.
          test -s restricted-output/semgrep-full.json
```

### Những lưu ý bắt buộc về workflow

- `actions/checkout@v4`, `actions/setup-python@v5` và `pip install semgrep` **chưa pin digest/version immutable** trong snippet; ở pipeline sản xuất phải pin/allowlist versions đã thẩm định.
- `rules/security` là **đường dẫn ví dụ**, không được giả định đã tồn tại trong repo người học.
- Job chỉ minh họa full Semgrep; **chưa có CodeQL, DAST, sanitizer và publish gate thật**.
- `test -s` chỉ xác nhận file tồn tại, **không chứng minh scan health, schema hợp lệ hay không có secret**; phải bổ sung validation và policy.
- Khi `semgrep scan` gặp lỗi, step sẽ fail mặc định; nếu có yêu cầu giữ partial report để điều tra, phải xử lý lỗi trong **vùng restricted** và không đánh dấu job scan pass.
- Để gate theo findings, cần parser và severity/confidence policy; không suy “semgrep exit 0 = zero findings”.
- Nếu quét monorepo, cần xác nhận ruleset, includes/excludes và repository metadata không bỏ module.
- Không upload `restricted-output` bằng `upload-artifact` cho tất cả người có quyền đọc repo khi nó chứa snippets/secrets; chỉ publish summary được duyệt.
- Scheduled runs có thể không trùng commit của PR vừa merge. Mỗi finding cần ghi `github.sha` hoặc digest thực đã scan.

Đoạn workflow là ví dụ về **cấu trúc điều phối**, không phải một giải pháp hoàn thiện chỉ bằng copy-paste.

## 14. CodeQL full analysis: database/extraction và quyền upload

Khi thêm CodeQL vào lịch quét đầy đủ, phải giải quyết **hai vấn đề khác nhau**: database/extraction có thực sự bao phủ module không, và kết quả phân tích sẽ được **lưu/xuất lên đâu**.

### Sơ đồ tác vụ minh họa

```text
Checkout đúng default-branch commit SHA
    ↓
Detect languages/modules theo inventory
    ↓
Setup CodeQL CLI/action và query packs được phê duyệt
    ↓
Build/extract mỗi module theo project thực tế
    ↓
Check database/extractor health, build errors, skipped modules
    ↓
Analyze toàn scope với security query suite
    ↓
Create SARIF (restricted), validate finding/schema
    ↓
Sanitize hoặc publish qua approved code-scanning boundary
    ↓
Normalize + dedupe + triage + coverage report
```

Một repository có Java/Spring và JavaScript/TypeScript có thể yêu cầu **hai CodeQL databases hoặc job matrix**. Khả năng tạo database mà không build và lựa chọn build mode khác nhau theo ngôn ngữ, framework và phiên bản CodeQL; không dùng cùng build-mode cho mọi repository khi chưa kiểm chứng.

### Job mẫu để thảo luận với nhóm CI

```yaml
# TRÍCH ĐOẠN MINH HỌA, không phải workflow độc lập.
# Gắn dưới jobs: trong workflow đã cấu hình schedule.
full-codeql:
  runs-on: ubuntu-latest
  timeout-minutes: 120
  permissions:
    contents: read
    # Nếu thật sự dùng GitHub code scanning upload, quyền bổ sung
    # và đường phát hành SARIF phải được duyệt riêng.
  strategy:
    fail-fast: false
    matrix:
      language: [java-kotlin, javascript-typescript]
  steps:
    - uses: actions/checkout@v4
      with:
        persist-credentials: false

    - name: Initialize analysis
      uses: github/codeql-action/init@v3
      with:
        languages: ${{ matrix.language }}
        queries: security-extended

    # Mô hình build chỉ là ví dụ; cần cấu hình phù hợp từng language.
    - name: Build/extract
      uses: github/codeql-action/autobuild@v3

    - name: Analyze without automatic general publication
      uses: github/codeql-action/analyze@v3
      with:
        upload: false
        output: restricted-output/codeql
```

**Giải thích trước khi sử dụng:**

- Đây là trích đoạn để hiểu các pha; syntax, inputs và build behavior của action phải được **đối chiếu với phiên bản được tổ chức pin** khi triển khai. Đặc biệt việc upload và cách lưu SARIF phải được xác minh bằng test của workflow thật.
- Tham chiếu action `@v3`/`@v4` chưa immutable; pin trusted commit SHAs/digests theo quy tắc supply-chain của nhóm.
- `autobuild` có thể không đáp ứng project nhiều module, custom generated code hoặc build đặc biệt. Khi đó dùng manual build đúng dependency.
- `upload: false` minh họa yêu cầu **không phát hành kết quả rộng quyền trước bước review**. Code scanning platform được cấp quyền cũng có thể là kho restricted được duyệt, nhưng không tự giả định mọi thành viên repo đều được phép xem snippets/PII.
- Nếu job matrix có một ngôn ngữ lỗi, không tổng hợp full SAST như đã hoàn tất.
- Kết quả CodeQL có thể được upload theo một pipeline bảo mật riêng sau validation; **đừng dùng `continue-on-error: true` để che lỗi** của query/extractor.
- Nếu CodeQL không phù hợp với ngôn ngữ hoặc build mode hiện tại, ghi `COVERAGE_GAP` và có kiểm soát bù, không cố đánh dấu 100%.

### Điều kiện PASS cho full CodeQL

- Đúng commit và rule pack.
- Tất cả languages/modules trong inventory hoặc có ngoại lệ đã được review.
- Build/extraction hoàn thành theo yêu cầu, không có critical extractor errors bị bỏ qua.
- Query suite đã chạy đầy đủ, artifacts có thể parse được.
- SARIF/finding summary không phát tán secret ngoài quyền.
- Finding mới và tồn tại được liên kết owner.
- Có thời điểm quét thành công và trạng thái fresh.

Quy trình không nên dựa vào **số lượng SARIF results > 0** để suy health. Một codebase an toàn vẫn có thể không có alert; ngược lại một database rỗng vì extraction lỗi cũng cho 0 alert nếu thiếu kiểm tra.

## 15. ZAP full profile: tách discovery, passive và active bằng policy

Đối với DAST, nên có profile rõ ràng cho từng lớp:

```yaml
# Cấu hình chính sách khái niệm, không phải cú pháp ZAP Automation Framework.
profiles:
  post_deploy_smoke:
    target: isolated-staging
    authenticated_roles: [buyer-A]
    operations: critical-read-only
    passive_scan: true
    active_scan: false
    request_budget: "small"
  scheduled_discovery:
    target: isolated-staging
    authenticated_roles: [anonymous, buyer-A, buyer-B]
    discovery: [approved-api-import, approved-browser-journeys]
    passive_scan: true
    active_scan: false
    request_budget: "bounded"
  scheduled_scoped_active:
    target: isolated-staging
    approval_required: true
    authenticated_roles: [approved-test-roles]
    discovery: approved-operations
    passive_scan: true
    active_scan: approved-nonproduction-policy
    reset_fixture_required: true
    request_budget: "explicitly approved"
```

**Đây không phải file có thể chạy trực tiếp với ZAP.** Muốn triển khai, chuyển policy đã được owner duyệt thành ZAP Automation Framework plan hoặc script phiên bản cụ thể và xác minh tương thích add-ons. Đặt cấu hình bảo mật tại **pipeline và ZAP context**, không dựa vào comment.

### Giai đoạn A — Scope và readiness

- Xác định hostname/origin thuộc quyền, không chấp nhận redirect ra môi trường khác.
- Kiểm tra deployment digest của staging trùng artifact dự định.
- Khởi tạo tài khoản test và fixture riêng cho từng run.
- Xác minh login/session và quyền để truy cập route mục tiêu.
- Đảm bảo external integrations đã được mock/disable.

### Giai đoạn B — Discovery có giới hạn

- Import OpenAPI contract và xác minh các operations có dữ liệu đủ để chạy.
- Duyệt UI qua browser journey đã định nghĩa, bao gồm JS-rendered routes.
- Giới hạn depth, số trang, số requests và thời gian.
- Không để spider tự nhấn hành động ghi/xóa hoặc logout ngoài ý định.
- Ghi **operation templates** và vai trò đã chạm; không lấy URL động làm mẫu số coverage.

### Giai đoạn C — Passive analysis

- Quan sát HTTP response và security headers, cookies, content types, cache policy, reflection.
- Lấy kết quả từ traffic đúng authentication context.
- Kiểm tra scanner có chạy passive rule set và chờ hoàn tất theo chính sách.
- Không đánh dấu pass chỉ vì zero alerts khi toàn bộ request trả 401.

### Giai đoạn D — Active scan được duyệt

- Chạy **chỉ** trên staging cô lập, dữ liệu giả và operation scope đã duyệt.
- Chọn scanner policy theo input/action; tránh mutation có side effect ngoài scope.
- Đặt max requests/concurrency/rate/budget và kill switch.
- Đăng ký owner chịu trách nhiệm, giám sát errors, queue và downstream calls.
- Dừng khi có 429/503 tăng, traffic ngoài origin, session invalid, dữ liệu cross-user hoặc mất kiểm soát.
- Cleanup/reset fixture ngay cả khi scanner fail.

### Giai đoạn E — Triage và báo cáo

- Dedupe finding theo rule + route template + input + role/state.
- Một alert cần manual verification trước khi gọi confirmed, đặc biệt injection/XSS/authz.
- Báo cáo phải phân biệt **not tested**, **no finding**, **finding present** và **scan failed**.
- Không xuất raw HAR, cookie hoặc bearer token vào issue và artifact chung.

### Không mặc định “scan active sâu” tốt hơn “scan an toàn”

Một active scanner gửi nhiều request có thể phá vỡ state, tạo hàng trăm 409/400, làm lock account và không bao giờ chạm nhánh nghiệp vụ hợp lệ. **Quét ít request nhưng đúng state/role và đo đúng oracle** có thể đáng tin hơn rất nhiều.

## 16. Đối chiếu PR scan và scheduled full scan

Quét hai vòng có ích nhất khi tìm được **lỗ hổng chỉ xuất hiện ở một vòng** và biến điều đó thành cải tiến bộ quét.

### Bốn trường hợp điển hình

| PR scan | Full scan | Khả năng | Hành động |
|---|---|---|---|
| Có finding | Có finding | Mới/đã tồn tại, cả hai vòng thấy | Dedupe, xác minh, sửa và thêm regression |
| Không có | Có finding | Diff scope thiếu, rule mới, cross-file, code cũ | Triage nguyên nhân và cải thiện fast profile nếu hợp lý |
| Có finding | Không có | PR chưa merge, logic đã đổi, model/rule khác, full scope thiếu | So commit, rule version, extraction, exclusions |
| Không có | Không có | Chưa phát hiện trong coverage đã ghi | Kiểm tra scan health/độ tươi, không tuyên bố không có lỗ hổng |

Một bảng so sánh chỉ có ý nghĩa khi cùng **artifact hoặc đã hiểu khác biệt giữa commit/staging**. Không so PR scan trên commit A với full scan trên commit B rồi tự kết luận scanner nào đúng.

### So sánh có điều kiện

```text
if full_scan.health != PASS:
    report FULL_SCAN_INCOMPLETE_OR_FAILED
    do_not_mark_missing_findings_fixed

if pr_scan.health != PASS:
    report PR_SCAN_INCOMPLETE_OR_FAILED

if comparable_artifacts_and_scopes:
    normalize_findings()
    identify_detected_by_both()
    identify_only_in_pr()
    identify_only_in_full()
else:
    mark COMPARISON_UNRELIABLE
    compare_for_investigation_only
```

**Cần xem detector version:** Khi Semgrep/CodeQL rule pack thay đổi, một finding full-only có thể là **new-by-rule**, không do code ở PR; một finding PR-only có thể đến từ một query đã tắt trong full profile.

### Từ full-only finding đến cải thiện PR

Đừng phản ứng bằng cách chạy full scan nặng trên mọi PR. Trước hết tìm nguyên nhân:

1. PR đã đưa source mới kết nối với sink cũ? Cân nhắc dataflow analysis rộng hơn.
2. Rule chỉ tồn tại ở full profile? Có thể chuyển rule high-signal vào fast profile.
3. Có module bị bỏ vì changed-file logic? Sửa dependency impact selection hoặc fallback full khi thay shared code.
4. Có state/route cần login để DAST chạm? Thêm guided journey smoke.
5. Finding là false positive? Cải thiện sanitizer/model hoặc suppression hẹp, không tăng độ rộng một cách mù quáng.
6. Thời gian PR scan vượt ngưỡng? Chia thành fast gate và asynchronous deeper feedback sau merge, nhưng vẫn có full coverage định kỳ.

## 17. Chính sách triage: nợ cũ không được ẩn sau baseline

Một nợ bảo mật tồn tại trước khi bật scheduled full scan có thể tạo ra nhiều cảnh báo. Nếu **chặn mọi PR vì tất cả lỗi cũ**, nhóm có thể ngừng dùng scanner. Nếu **bỏ qua toàn bộ findings cũ**, rủi ro sẽ tồn tại vĩnh viễn.

### Phân luồng quản trị

**PR/new findings:** tập trung lỗi mới, high-confidence, có đường reachable, ảnh hưởng bảo mật rõ; chặn merge theo severity và policy.

**Scheduled full findings:** tạo backlog với owner, bằng chứng, mức ảnh hưởng, SLA, lịch khắc phục và quy trình xác nhận fix. Những lỗi nghiêm trọng cần xử lý khẩn cấp, không đợi chu kỳ kế tiếp.

**False positive:** có lý do và test/scope chứng minh; suppression càng hẹp càng tốt, gắn rule ID/context và ngày review. Không dùng global ignore cho cả CWE để làm report sạch.

**Accepted risk:** cần owner có thẩm quyền, scope, tác động, kiểm soát bù và hạn hết hiệu lực; không đổi nhãn thành false positive.

**Needs verification:** tạo công việc có thời hạn và dữ liệu cần bổ sung; không để mãi trong dashboard mà không xử lý.

### Ma trận xử lý theo rủi ro

| Finding | Chính sách ví dụ | Vì sao |
|---|---|---|
| Confirmed, reachable auth bypass cross-tenant | Chặn release/triage khẩn theo quy trình | Tác động thực, không chỉ do scanner tự chấm |
| High-confidence SQL injection mới trong PR | Chặn merge và sửa parameter binding | Có khả năng gây lỗi nghiêm trọng |
| XSS alert có input nhưng output đã HTML-escape | Needs verification/FP sau test context | Reflection không tự là XSS |
| CodeQL new-by-detector trên module cũ | Triage theo exploitability | Không gán lỗi cho PR gần nhất |
| Semgrep rule inventory match constant `innerHTML` | Review, có thể FP | Sink có thể chỉ dùng trusted markup |
| ZAP báo lỗi cookie flags nhưng kiểm tra sai domain/path | Reproduce trong browser/staging | Cần xác nhận cookie thực sự bị ảnh hưởng |
| Full scan không tới authenticated API | SCAN_INCOMPLETE | Không kết luận auth route an toàn |
| Alert không còn vì bỏ file khỏi scan | COVERAGE_REGRESSION | Không đóng finding là FIXED |

### Không để severity là dữ liệu duy nhất

Dùng thêm yếu tố: asset exposure, business criticality, authentication required, attacker control, reachable source-to-sink, dữ liệu ảnh hưởng, existence of compensating control, confidence và khả năng tái hiện. Thang độ ưu tiên phải theo quy định tổ chức, không một con số hardcode cho mọi sản phẩm.

## 18. Quality gate phải kiểm tra health trước số finding

Một pipeline có thể “xanh” vì **không chạy thành công scanner**. Do đó, điều kiện đầu tiên không phải `alerts == 0` mà là:

```mermaid
flowchart TD
    A["Scan job kết thúc"] --> B{"Có output đúng schema?"}
    B -->|Không| X["SCAN_FAILED"]
    B -->|Có| C{"Modules/routes/rules đủ phạm vi?"}
    C -->|Không| Y["SCAN_INCOMPLETE"]
    C -->|Có| D{"Auth/fixtures/deploy đúng?"}
    D -->|Không| Y
    D -->|Có| E{"Bằng chứng đã sanitize?"}
    E -->|Không| Z["REPORT_BLOCKED"]
    E -->|Có| F{"Có confirmed/high-risk violations?"}
    F -->|Có| G["Security triage / policy gate"]
    F -->|Không| H["PASS trong scope đã kiểm"]
```

### Quality gate hai lớp

**Lớp A — Scan integrity (bắt buộc):**

- Tool chạy đúng phiên bản và có exit status/diagnostic hợp lệ.
- Không thiếu module, query hoặc shard bắt buộc.
- Output parse được và schema đúng.
- DAST scope/credentials/fixture hợp lệ.
- Snapshot commit/deployment được xác nhận.
- Không vượt thời gian/ngân sách mà không ghi trạng thái incomplete.
- Báo cáo không chứa dữ liệu nhạy cảm ngoài quyền.
- Kết quả đã được phát hành tới kho/dashboard theo chính sách.

**Lớp B — Security policy:**

- Có finding mới nào phải chặn PR/release không?
- Có confirmed critical/high đang quá SLA?
- Có suppression/accepted risk hết hạn không?
- Có regression trên lỗi đã fix không?
- Có rủi ro chưa được phân loại vượt thời gian cho phép không?

**Thực tế:** Việc scan integrity FAIL có thể chặn promote hoặc chuyển job về trạng thái cần người duyệt, tùy policy. Tuyệt đối không chuyển `SCAN_FAILED` thành “no security findings”.

### Trạng thái dễ bị hiểu nhầm

| Trạng thái | Nghĩa | Có thể coi an toàn? |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Job đầy đủ và không vi phạm policy trong scope | Chỉ trong scope đã kiểm |
| `FAIL_SECURITY_POLICY` | Có finding hoặc regression trái gate | Không |
| `SCAN_FAILED` | Tool/parser/job lỗi | Chưa có kết luận |
| `SCAN_INCOMPLETE` | Thiếu targets, auth, roles, module hoặc request budget | Chưa có kết luận cho phần thiếu |
| `REPORT_UNVERIFIED` | Artifact chưa sanitize/validate | Không được publish |
| `MANUAL_REVIEW_REQUIRED` | Bằng chứng/exception cần người duyệt | Chưa tự động promote |
| `ACCEPTED_RISK_ACTIVE` | Ngoại lệ còn hiệu lực trong scope cụ thể | Không đồng nghĩa lỗ hổng đã sửa |
| `STALE_RESULT` | Lần quét cuối quá hạn | Không thể dựa vào kết quả cũ |

### Ví dụ policy logic

```yaml
# Policy mô tả, không phải cú pháp của một sản phẩm CI cụ thể.
gate:
  require_scan_health: true
  require_manifest: true
  require_approved_scope: true
  require_auth_health_for_protected_routes: true
  require_clean_public_report: true
  require_all_required_shards: true
  reject_expired_suppressions: true
  on_unknown_status: BLOCK
  pr:
    block_confirmed_new_high_risk: true
    preexisting_findings: TRACK_WITH_OWNER
  scheduled:
    missing_scan: ALERT_AND_BLOCK_RELEASE_IF_POLICY_REQUIRES
    confirmed_critical: ESCALATE
    overdue_high_risk: ESCALATE
    new_findings: TRIAGE_WITH_DEADLINE
```

Một policy thật phải xác định severity scale, deadline, risk acceptance authority và chế độ xử lý false positives theo quy trình tổ chức; ví dụ trên chỉ làm rõ **logic đánh giá**.

## 19. Theo dõi độ tươi: lịch được đặt không có nghĩa quét đã xong

Trong nhiều CI systems, cron là **cơ chế kích hoạt**, không phải bằng chứng thành công. Scheduled runs có thể bị hủy, trễ, skipped, không có runner hoặc không tới môi trường staging.

### Các mốc thời gian cần có

| Mốc | Ý nghĩa |
|---|---|
| `scheduled_at` | Thời điểm dự kiến chạy |
| `started_at` | Khi runner bắt đầu thực sự |
| `finished_at` | Khi job kết thúc |
| `last_successful_full_sast_at` | Full SAST hoàn tất scope/health gần nhất |
| `last_successful_full_dast_at` | Full DAST hoàn tất scope/health gần nhất |
| `last_validated_report_at` | Report đã qua publication gate |
| `last_baseline_refresh_at` | Mốc baseline được cập nhật có kiểm soát |
| `next_due_at` | Hạn quét tiếp theo theo chính sách |
| `staleness_threshold` | Ngưỡng quá hạn cần alert/khóa promote |

**Không cập nhật `last_successful_full_*` khi job chỉ khởi động rồi fail.** Phải qua health/coverage validation.

### Sơ đồ monitor

```text
Scheduler → Full scan run → Manifest + results + health
                                ↓
                      Validate / publish
                                ↓
                    Last successful timestamp
                                ↓
            Freshness monitor độc lập kiểm tra
                                ↓
               Alert nếu quá hạn / thiếu scan
```

Không đặt freshness monitor vào chính job có thể bị scheduler bỏ qua mà không có giám sát độc lập. Một cron thứ hai trong cùng hệ thống có thể hữu ích nhưng không giải quyết mọi nguyên nhân chung; cần chọn kênh monitoring theo vận hành thực.

### Điều nên có khi cảnh báo

- Service/scope, expected schedule và lần thành công gần nhất.
- Lý do job không hoàn thành: runner, build, auth, target, quota, schema, query.
- Có hay không gap ảnh hưởng release.
- Owner tiếp nhận, link tới diagnostics đã giảm dữ liệu.
- Hành động khắc phục, re-run thủ công khi môi trường an toàn.

Không đăng nguyên raw ZAP session, scanner stderr chứa token hoặc source snippets lên kênh thông báo.

## 20. Bảo vệ secrets và supply chain của chính job quét

Scheduled security jobs có thể có **quyền mạnh**: đọc repository, gọi API staging, truy cập CodeQL upload, ZAP credentials và artifact stores. Vì vậy chúng cũng là đối tượng cần kiểm soát.

### Quyền CI tối thiểu

- Mặc định read-only source, chỉ thêm quyền upload/report ở job thật sự cần.
- Dùng **test credentials có scope/TTL ngắn** cho DAST staging, tránh token production.
- Không để secret được cấp cho code PR không tin cậy hoặc workflow fork không cần.
- Token/secret injection phải theo cơ chế bảo mật của CI platform; không viết vào YAML/commit.
- Không truyền nguyên environment bằng `printenv`, không bật command tracing có secrets.
- Không export raw SARIF/HAR/ZAP session vào public artifacts.
- Không tự copy evidence vào PR comments/email; publish bản đã sanitize và review.
- Tạo/quản lý file output trong vùng restricted với retention có hạn.

### Supply-chain của scanner

Semgrep rules, CodeQL query packs, ZAP add-ons, runner images và GitHub Actions cũng là **phụ thuộc thực thi code**. Một job “quét bảo mật” có thể trở thành đường thực thi mã bên thứ ba nếu tải tùy ý phiên bản không được quản lý.

- Pin actions/tool versions hoặc immutable digests khi có thể.
- Chỉ dùng rule packs và add-ons từ nguồn được duyệt.
- Review khi đổi detector version: vừa có thể thay kết quả, vừa có thể ảnh hưởng an toàn runner.
- Kiểm soát network egress từ runner và staging scanner.
- Tách tài khoản build và tài khoản active DAST.
- Quét/report thông qua artifact validation, không gửi raw evidence sang third-party service ngoài hợp đồng.

### Vì sao baseline không được chứa secret?

Một baseline file có thể chứa **raw source location, payload, code snippet hoặc URL truy vấn**. Khi commit vào repo để dễ so sánh, nó có thể trở thành bản sao bí mật. Chỉ lưu normalized fingerprints/metadata phù hợp và review khả năng tái định danh; giữ evidence gốc trong kho hạn chế quyền.

## 21. Định nghĩa thành công bằng một mẫu báo cáo có coverage

Một report định kỳ nên đọc được mà **không cần mở raw JSON/SARIF/HAR**. Ví dụ:

```yaml
report_id: FULL-SEC-ORDERS-2026W49
service: orders-api
trigger: schedule
artifact_ref: approved-commit-and-image-digests
scan_profiles:
  semgrep: FULL
  codeql: FULL
  zap: SCHEDULED_DISCOVERY_PASSIVE
scan_health:
  semgrep: PASS
  codeql: PASS
  zap: SCAN_INCOMPLETE
coverage:
  source_modules_expected: 6
  source_modules_scanned: 6
  api_operations_expected: 24
  api_operations_observed: 18
  authenticated_roles_expected: 3
  authenticated_roles_observed: 2
findings:
  new_detected: 2
  persisting: 4
  not_reobserved: 1
  confirmed: 0
  needs_verification: 3
  false_positive: 1
publication:
  summary_sanitized: true
  evidence_store: restricted
  ready_for_external_distribution: false
quality_gate: SCAN_INCOMPLETE
owner: appsec-team
```

**Tất cả số liệu là ví dụ giả lập**, không phải kết quả thực. Dù Semgrep và CodeQL PASS, ZAP chỉ tới 18/24 API operations và 2/3 roles, nên trạng thái **full combined security assessment không được PASS**.

### Cách đọc báo cáo trên

- `source_modules_scanned=6` có thể đạt mục tiêu SAST nếu 6 module là inventory đầy đủ và query/extraction health đạt.
- `api_operations_observed=18` không đủ nếu 24 operation là phạm vi bắt buộc; cần ghi rõ 6 operation thiếu và nguyên nhân.
- `not_reobserved=1` **không** tự là `fixed=1`: route có thể nằm ngoài 18 operation đã test.
- `confirmed=0` có thể chỉ là chưa xác minh 3 finding mới; phải có lịch triage.
- `ready_for_external_distribution=false` có thể phản ánh policy publication/coverage; không tự đính kèm raw file để bù.
- `quality_gate=SCAN_INCOMPLETE` phản ánh **chất lượng kiểm tra**, không phải điểm bảo mật của app.

### Chỉ số có ích khi theo dõi nhiều tuần

| Metric | Công thức/ý nghĩa | Rủi ro khi diễn giải sai |
|---|---|---|
| Full scan completion | Full runs đủ scope / full runs tới hạn | Không biết module nào thiếu nếu chỉ đếm job |
| Scan freshness | Thời gian từ full scan thành công cuối | Lịch đặt nhưng job chưa chạy |
| SAST module coverage | Modules được extract và analyze / modules trong inventory | Module có mặt nhưng extraction sai |
| DAST operation coverage | Operations có request hợp lệ / operations mục tiêu | Request trả 401/404 do setup vẫn bị đếm |
| Auth journey health | Roles/state đạt được / roles/state ưu tiên | Session expired bị hiểu thành kiểm soát tốt |
| Full-only finding rate | Findings chỉ thấy full / findings đã xác minh | Có thể tăng vì rule mới, không phải PR thiếu hoàn toàn |
| Time to triage | Từ first seen đến phân loại có bằng chứng | Backlog không có owner |
| False positive rate | FP đã xác minh / findings đã triage | Chưa triage có thể làm mẫu số lệch |
| Regression rate | Fixed findings xuất hiện lại trong scope | Không thể suy nếu query/rules thay đổi |
| Report publication health | Reports qua sanitization gate / reports cần publish | Không đảm bảo raw artifacts ở nơi khác đã sạch |

## 22. Lộ trình áp dụng trong đội phát triển

Một nhóm đang chỉ quét Semgrep trong PR có thể mở rộng theo các bước mà không làm gián đoạn toàn bộ delivery.

### Giai đoạn 1 — Xác định hiện trạng

- Liệt kê service, repo, ngôn ngữ, API contracts, roles và staging owners.
- Ghi rõ PR scan hiện phân tích **changed files**, **changed lines**, **full scan + new-issue filter** hay incremental engine.
- Lấy số liệu health/coverage thực, không tin nhãn “full” trong tên job.
- Thống nhất severity/risk gate, triage workflow và exception policy.

### Giai đoạn 2 — Thêm full SAST có đo lường

- Chọn commit nhánh chính, rule pack đã phê duyệt.
- Chạy Semgrep full; xác nhận parser, config, includes/excludes.
- Với CodeQL, thêm extraction/build đúng các modules được hỗ trợ.
- Ghi manifests, normalized finding summary và baseline metadata.
- Bắt đầu ở chế độ quan sát/triage trước, chuyển sang gating khi đã kiểm soát noise và ownership.

### Giai đoạn 3 — Thêm DAST an toàn

- Staging cô lập, API/UI inventory, test identity và fixture resettable.
- Đầu tiên chạy authenticated smoke/passive; đo tình trạng 401/404 và operation coverage.
- Sau đó mở rộng discovery theo role/state và chỉ dùng active scan khi được phê duyệt.
- Tạo Playwright/API tests cho BOLA, validation, XSS/SQLi đã từng gặp, vì scanner tổng quát không hiểu mọi business policy.

### Giai đoạn 4 — Vận hành như hệ thống kiểm soát

- Gắn cron + on-demand triggers và freshness monitor.
- Xây quality gate cho scope, health, severity/risk, missing shards và report sanitization.
- Có owner/SLA, dedupe và weekly triage.
- Sau khi phát hiện full-only finding, đánh giá khả năng cải thiện PR profile.
- Định kỳ review chi phí runner, tình trạng staging và những exclusions/risk acceptances quá hạn.

**Không nhảy thẳng sang “active scan hàng đêm” khi chưa có environment, auth và cleanup đúng.** Mức độ trưởng thành được đo bằng kết quả đáng tin và hành động xử lý, không phải số requests.

## 23. Bài thực hành: thiết kế hai vòng quét cho một dịch vụ Spring + SPA

**Bối cảnh giả định:** Dịch vụ `orders-api` có backend Spring Boot, frontend React, API OpenAPI với 24 operations, ba vai trò `anonymous`, `buyer`, `support`. Repository chứa 6 modules; staging có test tenant, mock payment và reset fixtures. Nhóm đang chạy Semgrep trên changed files khi PR, chưa có CodeQL full hoặc DAST định kỳ.

### Nhiệm vụ 1 — Phân loại đường quét

Tạo bảng:

| Trigger | SAST | DAST | Ngân sách/điều kiện |
|---|---|---|---|
| PR | Semgrep fast profile và policy unit tests | Không bắt buộc active; API contract tests | Phản hồi nhanh |
| Merge/main | Fast SAST + integration | Authenticated smoke/passive trên staging | Deploy digest đúng |
| Weekly | Full Semgrep + CodeQL full extraction | Full discovery/passive đã phê duyệt | Có inventory |
| Scheduled riêng | Không bắt buộc | Active DAST một phân đoạn staging | Owner approval + fixtures |
| Before release | Review full results/freshness | Regression các finding quan trọng | Không có stale scan trái policy |

Giải thích vì sao **full SAST** có thể chạy thường xuyên hơn **active DAST**.

### Nhiệm vụ 2 — Thay đổi code tạo full-only finding

Giả định PR thêm một controller mới gọi `LegacySearchService` cũ có raw SQL. Quét only changed files không nhìn thấy helper cũ, nhưng full scan hoặc cross-file analysis có cảnh báo SQLi.

Hãy ghi:

- Source request ở controller.
- Sink SQL trong service cũ.
- Vì sao vị trí sink không thuộc diff.
- Hướng sửa bằng parameter binding.
- Regression test cần thêm và cách cải thiện fast scanning.

### Nhiệm vụ 3 — Thiết kế coverage inventory

Đặt mẫu số SAST: 6 modules; DAST: 24 operations, 3 roles, 4 workflow states ưu tiên. Định nghĩa cách đo **operation reached with valid preconditions**, không chỉ URL count.

### Nhiệm vụ 4 — Thiết kế lịch

Đặt weekly full SAST vào giờ ít tải, một lịch DAST riêng an toàn ở staging, và manual trigger sau khi đổi auth/proxy. Ghi timezone, owner, resource budget, kill switch, cảnh báo khi job quá hạn.

### Nhiệm vụ 5 — Thử đọc báo cáo incomplete

Giả định Semgrep/CodeQL quét đủ 6 modules, ZAP quan sát 18/24 operations và 2/3 roles. Cần ghi `SCAN_INCOMPLETE` cho DAST. Không được đóng một finding cũ chỉ vì ZAP không nhìn thấy lại ở đợt scan này.

### Nhiệm vụ 6 — Xử lý noise và findings

Giả sử full Semgrep cho 30 alerts, gồm 8 cảnh báo cũ, 5 rule changes, 10 false positives cần xác minh và 7 chưa rõ. Hãy lập backlog có owner, loại trừ duplicate, ưu tiên theo exploitability và giữ trạng thái triage. **Không** tự tạo số `confirmed` bằng cách suy từ severity.

### Nhiệm vụ 7 — Thiết kế gate

- Fail khi full SAST thiếu module.
- Fail/incomplete khi DAST session hết hạn.
- Chặn publish raw HAR/SARIF chưa làm sạch.
- Chặn PR khi high-confidence vulnerability mới theo chính sách.
- Escalate confirmed critical từ full scan bất kể alert có nằm trong diff hay không.
- Ghi `last_successful_full_scan` chỉ khi health PASS.

### Bảng nộp bài

```yaml
service: orders-api
pr_policy:
  profile: change-focused
  required_checks: [fast-sast, unit-security, integration]
full_policy:
  schedule: "weekly + on-demand"
  sast_scope: "6 approved modules"
  dast_scope: "24 approved operations; 3 roles"
  active_dast: "staging only, requires explicit approval"
evidence:
  snapshot: "commit + deployment digest"
  scanner_versions: "pin per organization"
  ruleset_version: "approved rule pack"
  publication: "sanitized summary only"
gate:
  scanner_health: required
  coverage: required
  stale_result: escalate
  confirmed_critical: escalate_or_block_per_policy
owner: appsec-team
status: DESIGN_ONLY
```

`DESIGN_ONLY` nghĩa là bài tập chưa chạy thật; không báo `PASS` hoặc `COMPLETED` dựa trên bản kế hoạch.

## 24. Câu hỏi tự kiểm tra và giải thích

1. **Quét changed lines có bằng quét changed files không?** Không. Chúng khác phạm vi phân tích/gating; cần đọc cách engine và integration hoạt động.
2. **Full SAST chạy nhưng chỉ báo những finding mới có còn là full?** Có thể, nếu **engine thực sự phân tích toàn scope**, dù reporting được lọc.
3. **Vì sao lỗ hổng có thể nằm ở file không đổi sau một PR?** Source/callflow mới có thể chạm sink cũ hoặc cấu hình thay đổi reachability.
4. **Rule pack cập nhật có thể phát hiện code chưa đổi không?** Có. Đó có thể là `NEW_BY_DETECTOR`.
5. **Quét 100% URL spider tìm thấy có chứng minh DAST đủ không?** Không. Spider có thể chưa thấy API operations, roles hoặc UI states.
6. **Một job cron đã trigger nhưng fail có được cập nhật last-successful không?** Không.
7. **ZAP passive scan có bao phủ mọi logic phân quyền?** Không; cần role/state journeys và kiểm chứng object-level rights.
8. **ZAP active scan có nên tự động chạy trên production để quét “đầy đủ”?** Không mặc định; cần staging cô lập và phê duyệt, tránh tác động.
9. **Tại sao CodeQL database health quan trọng?** Extraction thiếu module có thể tạo 0 alerts giả.
10. **Một SARIF không có finding nghĩa là ứng dụng sạch?** Chỉ nếu scan thành công và trong scope; vẫn không bảo đảm tất cả lỗi bị phát hiện.
11. **Baseline cũ có nghĩa lỗi cũ được chấp nhận?** Không. Risk acceptance cần owner và policy riêng.
12. **Finding biến mất khỏi báo cáo mới đã chắc fixed?** Không. Có thể do exclude, rule đổi, auth fail hoặc thiếu route.
13. **Full scan có nên block mọi PR vì nợ cũ?** Không nhất thiết; tách PR new-issue gating và full-scan backlog nhưng vẫn xử lý rủi ro nghiêm trọng.
14. **Semgrep pattern match `innerHTML` là confirmed XSS?** Không. Xem dữ liệu nguồn và browser context.
15. **Làm sao biết full DAST thật sự login được?** Kiểm tra authenticated endpoints trả dữ liệu fixture đúng và đo session/role health.
16. **Job report đã upload raw HAR cho người không cần quyền thì cần làm gì?** Hạn chế/thu hồi, đánh giá credential, khắc phục publication pipeline.
17. **Vì sao scheduled scan cần trigger thủ công?** Để re-run sau lỗi hoặc đánh giá incident/release/rule changes.
18. **Chạy đủ 6 modules nhưng CodeQL sai query suite có xem là full đạt?** Không nếu thiếu các query theo policy đã định.
19. **Khi hai đợt quét khác commit, có nên tự dùng số lượng alert để kết luận regression?** Không. Cần so artifact, scope, tool/rules và coverage.
20. **Chỉ số giá trị nhất của full scan là số request cao?** Không. Quan trọng hơn là coverage đúng, health, findings được xác minh và thời gian xử lý.

## 25. Checklist trước khi vận hành quét đầy đủ định kỳ

- [ ] Đã ghi rõ **PR scan chọn changed lines, changed files, incremental engine hay full scan + changed alerts**.
- [ ] Đã xác định vì sao vòng full cần bổ sung cho khoảng trống của vòng nhanh.
- [ ] Có inventory service, modules, languages, API operations, roles và states được duyệt.
- [ ] Có commit SHA và deployment digest cho mỗi đợt quét.
- [ ] Rule pack, query suite, tool/add-on versions và exclusions có provenance.
- [ ] Full Semgrep phân tích toàn bộ scope thay vì chỉ các file trong diff.
- [ ] CodeQL extraction/database/query health được xác minh theo module/language.
- [ ] DAST có staging cô lập, test identities, fixtures và authenticated journeys.
- [ ] Discovery/passive/active ZAP được tách theo **permission và mức tác động**.
- [ ] Active DAST có rate budget, kill switch, reset và owner; không quét ngoài phạm vi.
- [ ] Cron dùng timezone/UTC rõ, có manual re-run và theo dõi độ tươi.
- [ ] Có concurrency/runner budget và tránh scan trùng trên cùng fixture.
- [ ] Mọi scan job lỗi, shard thiếu, route không tới hoặc session lỗi được ghi `SCAN_FAILED/INCOMPLETE`.
- [ ] Có schema kết quả chung, dedupe/fingerprint không chứa secret/PII.
- [ ] Baseline kỹ thuật không bị nhầm với risk acceptance.
- [ ] `NOT_REOBSERVED` không được tự động đổi thành `FIXED` nếu scope/rules/auth chưa xác minh.
- [ ] Có policy ưu tiên finding mới, nợ cũ, false positives và accepted risks có hạn.
- [ ] Report gửi ra CI artifacts, ticket và dashboard đã sanitize; raw evidence có quyền/retention phù hợp.
- [ ] Security gate kiểm tra health/coverage trước severity/finding count.
- [ ] Có last successful full scan, freshness alert và escalation khi kết quả quá hạn.
- [ ] Full-only findings được xem xét để cải thiện fast profile, không chỉ tăng tải toàn bộ PR.
- [ ] Các finding đã sửa có regression test trên artifact mới, gồm ca chức năng hợp lệ và security boundary.
- [ ] Quét định kỳ không tự được coi là Content QA hoặc bảo đảm ứng dụng hoàn toàn an toàn.

**Kết luận:** **Quét phần thay đổi** và **quét đầy đủ định kỳ** giải quyết hai vấn đề khác nhau: vòng nhanh giúp developer không đưa lỗi mới vào PR, còn vòng đầy đủ giúp phát hiện lỗ hổng ở code cũ, luồng xuyên tệp, rule/model mới và những API/UI paths chưa được quét. SAST bằng **Semgrep, CodeQL** cần coverage source, query và build/extraction; DAST bằng **ZAP** cần scope, danh tính, trạng thái và môi trường an toàn. Một chiến lược CI/CD trưởng thành phải có **lịch theo rủi ro, manifest tái hiện, health/coverage gate, dữ liệu bằng chứng đã giảm nhạy cảm, triage và theo dõi độ tươi**. Nhờ đó, quét định kỳ thực sự bổ sung cho vòng PR thay vì chỉ tạo thêm nhiều request và cảnh báo thiếu bối cảnh.
