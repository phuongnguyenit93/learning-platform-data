# Đánh giá yêu cầu cập nhật, hỗ trợ và tính bền vững của công cụ

Một nhóm DevSecOps thử ba công cụ: **Semgrep** để kiểm tra quy tắc mã nguồn nhanh, **CodeQL** để phân tích luồng dữ liệu xuyên hàm và **OWASP ZAP** để đánh giá ứng dụng đang chạy. Trong buổi trình diễn, cả ba cho kết quả hữu ích. Sáu tháng sau, nhóm đổi Java framework, thêm OpenAPI mới, nâng runner CI và chuyển một phần hệ thống sang ứng dụng có đăng nhập SSO. Một số rule đột nhiên báo sai, CodeQL không trích xuất đủ mã nếu build sai, còn ZAP chỉ quan sát trang đăng nhập. Mặc dù tên công cụ vẫn có trong pipeline, **năng lực phát hiện thực tế đã giảm**.

Vấn đề không nhất thiết nằm ở chất lượng ban đầu của công cụ. Quyết định chọn công cụ bảo mật là quyết định **về vòng đời vận hành**, không phải cuộc thi quét một lần. Công cụ phải được cập nhật an toàn, tương thích với stack đang thay đổi, có người chịu trách nhiệm, có đường nhận hỗ trợ, tạo được bằng chứng kiểm thử đáng tin cậy và có phương án thay thế khi không còn phù hợp.

Trong module **DEVSECOPS_SAST_DAST**, người học cần phân biệt SAST với DAST, chọn đúng phương pháp để phát hiện điểm yếu trong **mã nguồn** lẫn **ứng dụng đang chạy**, biết đọc và xác minh cảnh báo, xử lý false positive và đưa **Semgrep, CodeQL, ZAP** vào CI/CD. Vì vậy, bài thuộc chương **Lựa chọn công cụ** này tập trung vào câu hỏi: *Một công cụ đã đáp ứng thử nghiệm hôm nay có thể duy trì chất lượng, an toàn và khả năng hỗ trợ trong các lần nâng cấp tiếp theo không?*

> **Nguyên tắc:** đánh giá **engine + rules/query packs + add-ons/integration + quy trình vận hành + con người hỗ trợ**, không đánh giá tên sản phẩm đơn lẻ. “Có bản mới” không đồng nghĩa “nâng cấp ngay không kiểm tra”; “đã pin phiên bản” cũng không có nghĩa được giữ phiên bản lỗi thời vô hạn.

Các lệnh, ví dụ phiên bản, chỉ số và đường dẫn trong bài có tính **minh họa trên lab hoặc staging được cấp quyền**. Khả năng hỗ trợ, thời hạn vòng đời, giấy phép và tính năng thương mại thực tế có thể thay đổi; khi ra quyết định mua hoặc triển khai, phải xác minh từ tài liệu và điều khoản chính thức tương ứng **đúng phiên bản, edition và ngày đánh giá**. Không coi dữ liệu mẫu là một cam kết hiện hành của nhà cung cấp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **khả năng phát hiện tại thời điểm chọn** với **khả năng duy trì hiệu quả theo thời gian** của công cụ SAST/DAST.
2. Lập danh mục các lớp cần cập nhật: **CLI/engine, rule/query pack, add-on, CI action/container, runtime, parser/extractor, API, báo cáo và cấu hình xác thực**.
3. Đánh giá vòng đời phiên bản, thông báo bảo mật, thời hạn hỗ trợ, compatibility và lịch bảo trì mà **không đoán EOL từ tên phiên bản**.
4. Phân biệt **cộng đồng hỗ trợ, hỗ trợ thương mại, SLA/hợp đồng, tài liệu và năng lực nội bộ**; chọn mô hình phù hợp với mức rủi ro.
5. Thiết kế quy trình **pin → kiểm chứng nguồn → shadow/compatibility tests → canary → rollout → quan sát → rollback** đối với cập nhật scanner.
6. Kiểm tra hiệu quả sau cập nhật bằng **positive/negative controls, source-to-sink fixtures, CodeQL extraction, ZAP authentication/coverage và chất lượng alert**.
7. Ước tính **total cost of ownership (TCO)** gồm giấy phép, runner, hạ tầng, tích hợp, rule tuning, triage, đào tạo, dữ liệu và vận hành.
8. Xây thang đánh giá có **điều kiện loại trừ bắt buộc, điểm số trọng số, bằng chứng, mức tin cậy và rủi ro tồn đọng**.
9. Lập kế hoạch governance, dự phòng, di chuyển và thay thế công cụ khi hỗ trợ kết thúc hoặc kiến trúc thay đổi.
10. Viết đề xuất lựa chọn có giới hạn rõ và chủ sở hữu quyết định, thay vì kết luận “công cụ tốt nhất” bằng một con số alert.

## 2. SAST/DAST và yêu cầu vận hành khác nhau

### 2.1. Vì sao cùng tiêu chí “cập nhật” nhưng khác rủi ro?

| Khía cạnh | SAST — Semgrep/CodeQL | DAST — OWASP ZAP |
| --- | --- | --- |
| Đối tượng | Repository/commit, build, mã nguồn, luồng dữ liệu | Deployment thật trong test environment, HTTP/browser/API state |
| Phụ thuộc chủ yếu | Ngôn ngữ, framework, parser/extractor, rule/query semantics | Giao thức, proxy, xác thực, session, API schema, crawler, add-ons |
| Mất hiệu lực thường gặp | Rule không nhận framework mới; module bị skip; CodeQL database stale | Login flow thay đổi; SPA route không được crawl; 429/403/404 trước sink |
| Dấu hiệu “0 findings” sai lệch | Tool chạy trên sai commit, query pack thiếu, extraction lỗi | Scanner chỉ thấy login/homepage hoặc không có role/fixture |
| Tác động tới CI | Tăng CPU/RAM/build time, annotation noise, job failures | Tăng thời gian staging, tải ứng dụng, side effects, phụ thuộc môi trường |
| Ranh giới an toàn | Source snippets/secret exposure, quyền runner/build | Scope host/route, credentials/test data, active scan rate và stop policy |
| Cần regression sau update | Rule positive/negative fixtures, extraction/build, report parser | Auth canary, API/browser journeys, scan completeness, safety postflight |

Không bắt buộc chọn **một** trong SAST hoặc DAST. Một bộ công cụ tối ưu có thể kết hợp hai kỹ thuật, thêm tests chuyên biệt khi cần và nêu rõ **đường nào không phù hợp với từng công cụ**. Ví dụ một batch worker không có HTTP ingress không nên bị ép chạy ZAP như cách chứng minh 100% coverage.

### 2.2. Công cụ không tồn tại độc lập với bối cảnh

Đánh giá chỉ có ý nghĩa khi biết:

- Ngôn ngữ và phiên bản runtime: Java/Kotlin, JavaScript/TypeScript, Python, Go hoặc stack khác.
- Framework, ORM, templating, build system và các wrapper nội bộ.
- Kiểu service: monolith, microservice, frontend, API, GraphQL, event-driven job.
- CI platform, runner OS/architecture, quyền network, thời gian build và dữ liệu bộ nhớ.
- Khả năng triển khai staging cô lập, test identities, tenant/role, API fixtures.
- Ràng buộc dữ liệu: source proprietary, PII, token, khu vực lưu trữ, thời hạn retention.
- Mức rủi ro và tiêu chí release của từng nhóm dịch vụ.

Một công cụ có tài liệu đầy đủ cho stack A nhưng không phân tích được những đường quan trọng của stack B **không thể được xếp cao chỉ vì nhiều rule**.

### 2.3. Bốn loại kết quả cần phân biệt

```text
Execution status: command finished / failed / timed out
Analysis validity: correct source/target, coverage, rules, auth?
Security findings: alerts and human-validated hypotheses
Policy decision: PASS / WARN / BLOCK / INCOMPLETE / EXCEPTION
```

Nếu một bản update khiến scanner **chạy nhanh hơn nhưng bỏ qua code/route**, kết quả “0 alerts” có thể chỉ phản ánh **mất khả năng quan sát**. Phải coi sự hợp lệ của scan là một **điều kiện kiểm định công cụ**, không đơn thuần là số liệu hiệu năng.

## 3. Hiểu “tính bền vững” như một chuỗi năng lực

### 3.1. Tám chiều của tính bền vững

| Chiều đánh giá | Câu hỏi trọng tâm | Bằng chứng nên yêu cầu |
| --- | --- | --- |
| **Kỹ thuật** | Còn phân tích được code và hành trình runtime khi stack đổi? | Compatibility matrix, fixtures trên stack thật |
| **An ninh supply chain** | Scanner và integration có đường nhận bản vá, xuất xứ đáng tin? | Version, changelog, advisory, image provenance |
| **Vận hành** | Có thể chạy ổn định và khôi phục khi tool/runner thất bại? | CI failure drills, runbook, rollback tests |
| **Chất lượng phát hiện** | Rule/query và DAST checks có duy trì precision/coverage? | Gold fixtures, alert/false positive trend |
| **Dữ liệu và kiểm toán** | Output, statuses, evidence có truy vết được qua bản nâng cấp? | SARIF/JSON schema contract, provenance manifest |
| **Con người và hỗ trợ** | Có ai hiểu và sửa được lỗi build/rule/auth? | Owner/RACI, knowledge transfer, support route |
| **Tài chính** | Chi phí ước tính khi repo, users, scans tăng ra sao? | TCO theo scenario, license/compute/triage |
| **Khả năng rút lui** | Có thể export dữ liệu và thay công cụ mà không mất quy trình? | Exit plan, adapter contract, migration pilot |

Tám chiều có thể dùng chung cho open source và dịch vụ thương mại. Đừng cho rằng **open source = không có chi phí** hoặc **mua license = được bảo đảm về chất lượng bảo mật**. Hỗ trợ vendor, năng lực cộng đồng, kiến trúc sản phẩm và đội nội bộ đều phải được kiểm tra riêng.

### 3.2. Các mối liên hệ dẫn đến mất hiệu quả

```mermaid
flowchart TD
    A[Thay đổi mã/framework/CI/ứng dụng] --> B{Scanner/integration còn tương thích?}
    B -->|Có| C[Run preflight + regression fixtures]
    B -->|Không| D[Parse/extract/auth/route failures]
    D --> E[Coverage giảm hoặc run incomplete]
    C --> F{Detection behavior và chi phí ổn định?}
    F -->|Có| G[Duy trì tool với update governance]
    F -->|Không| H[Rule tuning / hỗ trợ / rollback / bổ sung tool]
    E --> H
    H --> I[Revalidate và ghi quyết định có evidence]
```

Đừng dùng duy nhất **số alerts trước/sau** để quyết định tool update tốt hay không: thay rulepack có thể khiến số alerts tăng vì phát hiện nhiều đường nguy hiểm hơn, hoặc giảm vì mất coverage. Hai biến động cần được **giải thích bằng đối chứng và metadata**.

## 4. Kiểm kê các lớp phiên bản phải theo dõi

### 4.1. “Phiên bản của công cụ” là nhiều giá trị

Một pipeline SAST/DAST thường có các thành phần:

```text
Source revision / build system
    ↓
Scanner engine or CLI version
    + rules/query packs/add-ons and their versions
    + runtime / JDK / Node / Python / OS / architecture
    + CI action/plugin/container image digest
    + scanner config, exceptions and policies
    ↓
Raw report format + execution status + coverage
    ↓
Normalizer/SARIF/JSON parser + dedup + policy evaluator
    ↓
CI gate + evidence storage + reviewer workflow
```

Một thay đổi ở **bất cứ lớp nào** có thể tạo đứt gãy. Ví dụ update query pack làm thay đổi cấu trúc findings; adapter gắn fingerprint vào vị trí mới sai, khiến một finding cũ trông như finding mới và chặn PR không cần thiết. Hoặc update ZAP add-on thay authentication automation, khiến account test bị logout giữa scan.

### 4.2. Danh mục thành phần nên quản lý

| Thành phần | Mức pin/định danh đề xuất | Khi cập nhật cần thử |
| --- | --- | --- |
| Semgrep CLI/engine | Exact version hoặc immutable image digest | Rule execution, parsers, JSON schema, runtime |
| Semgrep ruleset | Repo commit, immutable digest hoặc version rõ | True/false positive fixtures, scan scope |
| CodeQL CLI/Action | Version/pinned action/image theo chính sách | Database create, build/extraction, analyze |
| CodeQL query packs | Pack lock/version và nguồn tải | Query results, rule IDs, SARIF/code flows |
| ZAP core | Exact version/image digest | Proxy, APIs, auth integration, report |
| ZAP add-ons/automation jobs | Danh mục versions và plan/profile | Job config, crawler/active/passive behavior |
| CI actions/plugins | Pinned commit/digest nếu phù hợp | Quyền, workflow semantics, artifact handling |
| Runtime/OS/build | Runner image/JDK/Node/architecture | Dependencies, memory, cache, TLS/network |
| Report adapter | Adapter commit/schema version | Parse, normalization, fingerprints/dedup |
| Policy evaluator | Policy version & approved change | PASS/WARN/BLOCK/INCOMPLETE/exception |
| Authentication fixture | Test-user setup, workflow version | Session refresh, role/tenant canary |

**Pinning** giúp tái hiện nhưng không nên biến thành chính sách “không cập nhật”. Cần song song có **lịch xem advisories và nâng version**, đo khả năng tương thích rồi triển khai có kiểm soát.

### 4.3. Phân biệt version, digest và configuration fingerprint

- **Version** như chuỗi release cho biết nhà phát hành gọi bản đó là gì; không tự bảo đảm bytes cố định nếu registry/tag bị thay.
- **Digest** định danh bytes của image hoặc tệp; dùng khi cần khẳng định artefact thực được chạy.
- **Configuration fingerprint** đại diện cho rules, exclusions, profile và flags; hai run cùng engine version vẫn có thể khác kết quả do config.
- **Commit SHA** định danh một revision mã nguồn nhưng không tự chứng minh DAST deployment đang chạy artefact build từ commit đó.
- **Query pack lock** hỗ trợ tái lập dependency/query combination; cần ghi chính xác cách resolve packs của workflow.

Một thông tin `scanner: latest` hoặc `version: stable` không đủ phục vụ audit hoặc so sánh false positive. Cần giá trị **thực được quan sát tại run time**.

### 4.4. Ví dụ manifest cấu hình của một lượt scan

```yaml
# Lược đồ nội bộ minh họa — chưa phải dữ liệu thu từ lần chạy thật.
run_id: "tool-life-demo-014"
source_commit: "<full-source-commit>"
ci_runner_image_digest: "<immutable-runner-image>"
engines:
  semgrep:
    version: "<captured-version>"
    image_digest: "<verified-if-containerized>"
    ruleset_ref: "<approved-ruleset-commit>"
    config_digest: "<sha256-of-real-config>"
  codeql:
    cli_version: "<captured-version>"
    query_pack_ref: "<resolved-query-pack-version>"
    database_source_commit: "<verified-source-commit>"
    extraction_status: "VALID_OR_PARTIAL_OR_FAILED"
  zap:
    core_version: "<captured-version>"
    addons_ref: "<captured-addon-inventory>"
    automation_plan_digest: "<sha256-of-real-plan>"
    target_image_digest: "<verified-test-deployment>"
integration:
  report_adapter_version: "<adapter-commit>"
  gate_policy_version: "<approved-policy-version>"
  evidence_schema_version: "tool-lifecycle-v1"
```

Đừng copy placeholder vào hồ sơ kiểm toán rồi trình bày như chứng cứ. Nếu một giá trị không được thu, ghi `NOT_CAPTURED` và chủ sở hữu hành động, thay vì đoán phiên bản từ môi trường hiện tại sau khi scan đã kết thúc.

### 4.5. Đo hash từ artefact thực, không đoán từ tag

Nếu nhận một tệp ruleset hoặc scanner binary đã được phê duyệt, có thể tính **SHA-256** trên bytes thực trước và sau khi chuyển vào kho nội bộ:

```bash
# Ví dụ trên hệ thống lab có sha256sum, với tệp được phép đọc.
sha256sum -- ./approved-scanner-bundle.tar.gz
```

Trên Windows PowerShell có thể dùng:

```powershell
Get-FileHash -LiteralPath '.\approved-scanner-bundle.tar.gz' -Algorithm SHA256
```

Digest giúp kiểm tra **nội dung file có khớp với giá trị tham chiếu**; nó không tự xác minh nhà phát hành nếu attacker có thể thay cả file và danh sách hash. Khi yêu cầu xác thực nguồn, phải kiểm tra **chữ ký, trust root hoặc kênh phân phối đáng tin**, đồng thời ghi exact version, thời điểm và cấu hình thực. Digest của bản đã nén không mặc định bằng digest của binary sau giải nén; mỗi dạng artefact có hash riêng.

## 5. Vòng đời hỗ trợ, cập nhật và trách nhiệm nhận bản vá

### 5.1. Những câu hỏi phải xác minh theo đúng phiên bản/edition

Trước khi quyết định chọn hoặc giữ công cụ, xác định:

1. Phiên bản đang dùng có nằm trong **kênh phát hành được hỗ trợ** không?
2. Có chính sách **bảo trì, bản vá bảo mật, EOL/EOS** áp dụng cho core, add-ons, actions và API hay không?
3. Ai phát hành advisories? Có feed, thông báo hoặc quy trình nhận CVE/security notice?
4. Trong trường hợp scanner có lỗ hổng bảo mật, **ai triage, phê duyệt patch, cập nhật và xác minh**?
5. Có release notes mô tả thay đổi parser, query semantics, dependency, output schema và config migration?
6. Có cách rollback nếu version mới khiến scanner invalid hoặc gây false blocks?
7. Với dịch vụ SaaS, chính sách thay đổi API/rules/default settings, thời hạn thông báo và lựa chọn phiên bản được quy định thế nào?
8. Nếu một plugin/add-on không có bảo trì, có giải pháp thay thế không?

**Không tự điền ngày EOL dựa trên dự đoán**. Thời hạn hỗ trợ và chính sách của công cụ có thể thay đổi; ghi **nguồn xác minh, ngày kiểm tra, version/edition, người chịu trách nhiệm** trong hồ sơ lựa chọn.

### 5.2. Các kiểu cập nhật và mức kiểm tra khác nhau

| Cập nhật | Lợi ích thường có | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Security patch scanner | Khắc phục lỗ hổng trong công cụ hoặc dependency | CLI/config tương thích, chữ ký/nguồn tải |
| Engine major/minor | Parser, hiệu năng, hỗ trợ ngôn ngữ mới | Scan failure, báo cáo khác, tốn tài nguyên |
| Semgrep ruleset | Phát hiện thêm pattern/framework | False positives, fingerprint drift |
| CodeQL query pack | Data flow models và query improvements | Query ID/severity/cost, database compatibility |
| ZAP core/add-on | Protocol, crawling, active/passive checks | Auth, scope, rate, side effects, report schema |
| CI plugin/action | Runner compatibility và API updates | Permissions/secret exposure, workflow behavior |
| Build/runtime dependency | Cập nhật Java/Node/OS | Extractor, tool boot, TLS, container support |
| Normalizer/policy | Dedup, decision quality | False blocks hoặc mất evidence |

Không áp tất cả nâng cấp cùng lúc nếu muốn phân biệt nguyên nhân biến động. Có thể cập nhật theo **lớp thay đổi có thể kiểm chứng**, trừ khi có nhu cầu bảo mật khẩn và kế hoạch giảm rủi ro tương ứng.

### 5.3. Lịch cập nhật và xử lý khẩn

Một chính sách thực tế nên có **hai đường**:

**Đường bình thường:** kiểm tra advisory/changelog định kỳ, xếp mức rủi ro, chọn version, test compatibility và detection regression, canary trên vài repo/staging, rollout, giám sát, cập nhật hồ sơ.

**Đường khẩn:** khi có lỗ hổng trong scanner/runner/integration đang có khả năng gây tác động đáng kể, phân loại asset/exposure, giảm quyền hoặc tạm vô hiệu tính năng nguy hiểm theo approval, kiểm chứng patch và triển khai có kiểm soát; ghi những kiểm tra không kịp chạy và kế hoạch hậu kiểm. Không bỏ qua đánh giá scope/secret vì cần cập nhật nhanh.

Lịch như “mỗi tuần” hoặc “mỗi quý” chỉ là **ví dụ của cadence**, không tự tạo nghĩa vụ chung. Tổ chức quyết định tần suất theo mức rủi ro, mức exposure và khả năng hỗ trợ.

## 6. Đánh giá năng lực hỗ trợ: cộng đồng, nhà cung cấp và đội nội bộ

### 6.1. “Có tài liệu” chưa đồng nghĩa xử lý được sự cố

Một công cụ có thể được hỗ trợ qua **documentation, issues, diễn đàn, cộng đồng, hợp đồng thương mại, đội triển khai nội bộ hoặc nhà tích hợp**. Đây là những hình thức khác nhau, không nên lấy một đường issue công khai làm cam kết khắc phục có thời hạn.

Ví dụ, khi cập nhật CodeQL khiến database creation không thành công ở một dự án Java phức tạp, người hỗ trợ phải đủ năng lực phân tích **build/extraction**. Khi ZAP không giữ session, người hỗ trợ cần hiểu **Context, Authentication, Session Management, proxy, SSO và test fixture**. Khi Semgrep báo sai một wrapper sanitizer nội bộ, người hỗ trợ cần hiểu **rule syntax, taint model và source→sink**, chứ không chỉ hướng dẫn “thêm ignore”.

### 6.2. Bảy tiêu chí đánh giá hỗ trợ

| Tiêu chí | Câu hỏi nên đặt | Bằng chứng có giá trị |
| --- | --- | --- |
| **Phạm vi hỗ trợ** | Edition, platform, integration, add-on nào được hỗ trợ? | Hợp đồng/tài liệu tương ứng đúng version |
| **Tiếp nhận yêu cầu** | Ai được mở ticket? Ngôn ngữ, kênh và khung giờ nào? | Quy trình support và escalation |
| **Mức phản hồi** | Khi scanner ngừng hoạt động hoặc tạo false blocks, xử lý thế nào? | SLA/SLO hoặc kỳ vọng có giới hạn rõ |
| **Chuyên môn** | Có hỗ trợ query/rule tuning, parser, CI, auth, protocol? | Tình huống thử nghiệm hỗ trợ |
| **Thay đổi sản phẩm** | API/report schema và tính năng bị loại bỏ được thông báo thế nào? | Changelog, migration guides, notices |
| **Bảo mật và dữ liệu** | Có đường báo cáo lỗ hổng sản phẩm, xử lý dữ liệu nhạy cảm khi debug? | Security policy, data-processing terms |
| **Khả năng độc lập** | Không liên hệ được vendor thì đội có thể khôi phục pipeline? | Runbook, trained owners, rollback |

Nếu hợp đồng cung cấp **thời gian phản hồi** nhưng không hứa **thời gian giải quyết**, phải phân biệt. Không được viết trong đề xuất rằng mọi bug sẽ được vá trong một khoảng nhất định nếu điều khoản chỉ quy định nhận ticket.

### 6.3. Ma trận mức ảnh hưởng để yêu cầu hỗ trợ

Một taxonomy nội bộ có thể là:

| Sự cố | Ảnh hưởng | Đường giải quyết đề xuất |
| --- | --- | --- |
| Scanner bị compromise hoặc lộ credentials | Sự cố bảo mật trực tiếp | Incident response, cô lập quyền, advisory/patch, escalation khẩn |
| CodeQL không extract được module thiết yếu | Mất SAST coverage | Dừng tuyên bố analysis complete; build/extractor specialist |
| Semgrep cập nhật tạo hàng loạt false blockers | CI bị gián đoạn | Canary rollback rule, triage, hỗ trợ rule author |
| ZAP mất authenticated session | DAST results không hợp lệ | Điều tra auth/SSO/Context/fixture; tạm ngưng active |
| Report parser không hiểu SARIF/JSON mới | Không xuất được evidence/gate | Revert adapter hoặc cập nhật schema mapping |
| Feature request ít ưu tiên | Không chặn công việc hiện tại | Backlog sản phẩm/extension roadmap |

Mức severity của **sự cố công cụ** khác severity của **finding ứng dụng**. Một scanner outage có thể gây chặn phát hành nhưng chưa khẳng định ứng dụng có lỗ hổng; tình trạng thích hợp là **ANALYSIS_INCOMPLETE/OPERATIONAL_INCIDENT**.

### 6.4. Câu hỏi cần thử trong proof of concept về hỗ trợ

Không chỉ hỏi “có hỗ trợ không?”. Có thể gửi ba **vấn đề lab có giới hạn** cho kênh hỗ trợ có quyền:

1. Một rule SAST có false positive đã tái hiện với mã giả và framework version rõ.
2. Một CodeQL extraction/compile issue có build logs đã che secret.
3. Một lỗi ZAP authentication trong staging dùng tài khoản giả, không gửi cookie/token thật.

Đánh giá chất lượng câu trả lời: **đã hiểu vấn đề chưa, có giải thích nguyên nhân, đề xuất bước xác minh, giới hạn trách nhiệm và kênh escalation rõ không?** Không tạo ticket rác hoặc đánh giá một cộng đồng tình nguyện theo nghĩa vụ như hợp đồng trả phí.

### 6.5. Đội nội bộ là một phần của “hỗ trợ”

Ngay cả khi có nhà cung cấp, cần ít nhất:

- **Tool owner:** quản lý version, pinning, runbook và policy.
- **Security rule owner:** điều chỉnh rules/query packs và triage false positives.
- **Platform/CI owner:** runner, secrets, caching, artifact storage, permissions.
- **Application owner:** build, test fixture, auth, route và remediation.
- **Risk/release approver:** quyết định exception, mức chặn và mức rủi ro còn lại.

Một người có thể kiêm nhiều vai trong nhóm nhỏ, nhưng các hành động nhạy cảm như **tự thay ngưỡng gate để vượt cảnh báo** hoặc **tự chấp nhận rủi ro** cần có kiểm soát phê duyệt phù hợp. Việc không xác định owner thường khiến công cụ “vẫn được cài nhưng không còn ai cập nhật”.

## 7. Quy trình cập nhật có kiểm soát: từ advisory đến rollout

### 7.1. Bảy cổng nhỏ của một đợt nâng cấp

```mermaid
flowchart TD
    A[Advisory / release note / stack change] --> B[Inventory exposure and owners]
    B --> C[Choose pinned candidate + verify source]
    C --> D[Compatibility lab / regression corpus]
    D --> E{Valid source, target, alerts and evidence?}
    E -->|Không| F[Fix config/rules or defer; record risk]
    E -->|Có| G[Shadow on representative repos / staging]
    G --> H[Canary on limited CI lanes]
    H --> I{Safety, signal and performance acceptable?}
    I -->|Không| J[Rollback and investigate, preserve findings]
    I -->|Có| K[Controlled rollout + monitor + document]
    J --> D
```

Một bản vá khẩn có thể rút ngắn một số pha, nhưng **không bỏ các kiểm soát bảo vệ dữ liệu, target scope và xác minh artefact**. Phần chưa kiểm tra phải được ghi và có kế hoạch hậu kiểm.

### 7.2. Bước 1: hiểu lý do cập nhật

Những trigger phổ biến:

- lỗ hổng bảo mật trong scanner, runtime hoặc CI dependency;
- hỗ trợ Java/framework/GraphQL/OpenAPI mới;
- bản sửa crash, memory leak, timeout hay false-positive pattern;
- bổ sung query/rule cho vulnerability class ưu tiên;
- thay đổi API/schema cần cho central dashboard;
- phiên bản cũ sắp hết hỗ trợ **theo nguồn đã xác minh**;
- yêu cầu compliance hoặc data residency đã được phê duyệt;
- service mới cần ngôn ngữ/kiến trúc mà scanner hiện tại không đáp ứng.

Xếp hạng **độ khẩn, rủi ro tiếp tục giữ bản cũ và rủi ro nâng cấp**. Có thể cần giải pháp bù ngắn hạn khi bản mới chưa tương thích: ví dụ chuyển một rule gây false blocks về WARN có owner/thời hạn, nhưng vẫn lưu findings; không âm thầm tắt toàn bộ kiểm tra.

### 7.3. Bước 2: xác minh nguồn artefact

Một scanner là chương trình có quyền đọc **source code, workspace, đôi khi network/secret test**. Nên:

1. Dùng kho hoặc registry được tổ chức phê duyệt.
2. Ghi exact version, immutable digest nếu có, checksum/signature theo cơ chế được tin.
3. Kiểm soát CI action/plugin và dependency chain, không chạy script tải động không kiểm tra nguồn trong runner có secret.
4. Áp quyền network/identity tối thiểu; tách PR không tin cậy khỏi publisher có quyền.
5. Kiểm tra changelog, release notes và bảo mật dependency.
6. Ghi metadata phục vụ khôi phục khi phiên bản mới có vấn đề.

**Checksum từ cùng một kênh không đáng tin** chỉ cho biết file khớp một chuỗi trong kênh đó; nếu cần xác thực nhà phát hành, phải sử dụng trust root/signature hoặc kho phân phối được kiểm soát.

### 7.4. Bước 3: dùng “golden corpus” để phát hiện regression

Một **golden corpus** là tập code/API test fixture nhỏ, đại diện có expected observations đã được reviewer xác minh:

- SAST positive: source→sink thực sự nguy hiểm theo hypothesis.
- SAST negative: code có biện pháp đúng, ví dụ SQL bind hoặc output encoding.
- SAST framework-specific: wrapper nội bộ, paths xuyên hàm, generated code.
- CodeQL extraction: Java module build thành công và thực sự được phân tích.
- DAST positive baseline: user/tenant đúng, resource tồn tại, API response JSON schema đúng.
- DAST security negative: role khác không truy cập object; CSRF token sai không đổi state.
- DAST guardrails: request ngoài scope bị từ chối, stop policy hoạt động.
- Output contracts: JSON/SARIF parser, code-flow references và finding fingerprint matching.

Corpus phải **được giữ cố định và version hóa**, không chỉ chạy trên app thật với dữ liệu thay đổi liên tục. Nếu scanner mới tạo finding thêm trong corpus, điều đó cần triage: có thể là cải thiện phát hiện, false positive hoặc thay đổi semantics.

### 7.5. Bước 4: shadow/canary thay vì chặn ngay

Trên cùng revision và cùng scope, chạy **bản đang dùng và bản ứng viên** độc lập:

```text
Candidate version A (current):
  source = commit C
  ruleset = R_A
  tool version = V_A

Candidate version B (proposed):
  source = commit C
  ruleset = R_B
  tool version = V_B

Compare:
  scan health / extraction / auth validity
  planned target coverage
  confirmed true-positive & false-positive fixtures
  alerts changed and why
  resources / runtime / cost
  raw report schema / annotation / policy behavior
```

Muốn biết **tác động riêng của engine update**, giữ ruleset cố định nếu khả thi. Muốn đánh giá **toàn bộ gói nâng cấp**, có thể đổi cả engine/rulepack nhưng phải ghi rõ không thể quy thay đổi alert cho một nguyên nhân duy nhất. Shadow run không được publish như gate enforcement thực nếu chưa có policy approval.

### 7.6. Bước 5: tiêu chí go/no-go cho rollout

Một bảng đánh giá:

| Nhóm kiểm tra | Ví dụ yêu cầu trước rollout | Khi không đạt |
| --- | --- | --- |
| Integrity và provenance | Candidate binary/image có nguồn/version rõ | Không triển khai |
| Semgrep config/parse | Rules load, files/languages trong plan được phân tích | Phân loại INVALID/PARTIAL |
| CodeQL extraction | Database mới thuộc đúng commit, modules/build hợp lệ | Không dùng SARIF “clean” làm bằng chứng |
| ZAP auth và route | Canary đúng identity; test targets đúng build/role | Dừng active scan phụ thuộc session |
| Positive/negative fixtures | Các checks cần thiết không mất khả năng nhận diện | Điều tra model/rule/config |
| False-positive impact | Noise không vượt khả năng triage đã duyệt | Tuning hoặc quay về WARN |
| CI resource budget | Runner RAM/CPU/duration phù hợp với policy | Tối ưu lane/runner trước |
| Report/gate compatibility | Raw parse, normalize, dedup và policy chạy đúng | Không nâng version production |
| Security/data handling | Không lộ source/token hoặc vượt scope network | BLOCK cập nhật, xử lý sự cố nếu có |
| Rollback readiness | Bản cũ và config tương ứng còn truy xuất được hợp lệ | Hoàn thiện recovery plan |

Không yêu cầu “candidate luôn có đúng số alerts như version cũ”: bản mới có thể phát hiện **lỗ hổng thật mới**. Điều cần thiết là **giải thích được biến động** và không làm giảm độ tin cậy/coverage ngoài mức chấp nhận.

### 7.7. Bước 6–7: triển khai, theo dõi và rollback

Sau khi canary:

- rollout theo nhóm repo, CI lane hoặc staging environment được chọn;
- ghi thời điểm, policy version và danh mục scanner/rulepack trước/sau;
- giám sát pipeline failures, execution time, false blocks, auth validity và missing evidence;
- giữ khả năng revert **engine, rulepack, add-ons, adapter và config** nhất quán;
- lập incident/rollback record có owner và lý do, không xóa raw findings;
- định thời điểm kiểm tra lại khi cập nhật bị hoãn hoặc rule tạm chuyển WARN.

**Rollback scanner không có nghĩa rollback remediation**. Code fix đã được xác minh ở một commit vẫn cần giữ, trong khi policy/tool có thể tạm dùng phiên bản khác. Ngược lại, nếu rollback deployment về build dễ tổn thương, trạng thái “verified fixed trên production” phải được xem xét lại độc lập với scanner version.

## 8. Bộ kiểm thử tương thích và khả năng phát hiện sau cập nhật

### 8.1. Ma trận SAST cho Semgrep và CodeQL

| Ca kiểm tra | Positive control | Negative/control | Kết quả cần ghi |
| --- | --- | --- | --- |
| SQL injection trong Java | Request input nối SQL text và tới driver sink | JDBC values đi qua bind API đúng | Rule IDs, source/sink, code flow, false alerts |
| XSS frontend | Input chưa tin cậy tới DOM/HTML sink nguy hiểm | Dùng text API/output encoding đúng context | Parser support, DOM/framework models |
| File/path traversal | Untrusted path tới file access không bị ràng | Server-controlled mapping/root containment | Data flow và path API models |
| Command execution | Input nối thành shell command | API argv an toàn, allowlist khi cần | Rule/path reachability, framework barriers |
| Authorization/API | Thiếu object policy ở service theo pattern test | Owner/tenant check ở boundary có thể xác minh | Tính phù hợp rule; DAST/integration để xác nhận |
| Multi-module extraction | Source A gọi sink ở module B | Build giả lập đúng dependencies | CodeQL extraction và cross-module resolution |
| Existing reviewed false positive | Wrapper sanitizer/bind hợp lệ | Không cần suppress rộng | Regression về precision |

Tập positive chứa **mã lab có điểm yếu mô phỏng**, không dùng trên production và không nhất thiết khai thác. Mỗi mẫu cần một **expected hypothesis** được reviewer xác định; nếu tool không hỗ trợ loại code/flow đó theo thiết kế, ghi **OUTSIDE_TOOL_CAPABILITY** thay vì bắt tool đạt điểm không thể có.

### 8.2. CodeQL cần kiểm tra database trước khi đọc findings

Một lỗi thường gặp:

```text
Before update:
  Database created from commit C
  Java extraction: 5/5 planned modules
  Query suite: security pack P

After update:
  Database created from commit C
  Java extraction: 2/5 modules due build change
  SARIF results: 0
```

Kết luận đúng là **ANALYSIS_INCOMPLETE**, không phải “CodeQL mới ít false positives hơn”. Cần sửa build/extraction, kiểm tra đúng source revision và chạy lại. Một SARIF hợp lệ về cú pháp **không bảo đảm completeness**.

### 8.3. DAST cần kiểm tra phiên và khả năng tới route

Với ZAP, lập test profile trên staging giả:

```text
Target host: orders.staging.example.test
Expected deployed image digest: D_test
Test identities: alice-test (tenant A), bob-test (tenant B)
Approved routes: GET /api/orders/{id}, POST /api/orders/{id}/cancel
Auth canary: GET /api/me → subject/tenant đúng + JSON
Positive baseline: Alice GET ORDER-A → 200 JSON owner=A
Negative authorization: Bob GET ORDER-A → no A data
Stop: 429 burst, 5xx health degradation, unexpected side effects
```

Sau update core/add-ons hoặc auth integration, xem **ZAP History, cookie/session refresh, final URL, Content-Type và route evidence**, không chỉ tổng alert. Nếu mọi protected request bị `302 /login → 200 HTML`, scanner có thể báo 0 alerts nhưng **protected coverage bằng 0**.

### 8.4. Một corpus không đủ nếu không có test ngoài mẫu

Golden corpus giúp phát hiện regression đã biết, nhưng một công cụ có thể **overfit** chỉ những mẫu đó. Bổ sung:

- mẫu theo những framework versions thực tế đang sử dụng;
- một số project/route đại diện ngoài golden corpus;
- kiểm tra trên đường cross-module/async/config mà corpus chưa mô phỏng;
- đánh giá độc lập code review và runtime test nơi phù hợp;
- triage findings mới trên canary bằng chuyên môn, không “bác bỏ cho bằng nhau”.

Không coi “đạt 20/20 golden fixtures” là “phát hiện 100% vulnerability classes”. Nó chỉ nói **không mất các kiểm tra đã định nghĩa** trong một phạm vi cụ thể.

### 8.5. So sánh trên hai trục: hiệu quả phát hiện và độ ổn định

Ví dụ số liệu giả:

| Chỉ số | Phiên bản đang dùng | Ứng viên | Diễn giải cần làm |
| --- | ---: | ---: | --- |
| Confirmed fixture positives detected | 18/20 | 19/20 | Có thể tốt hơn, xem ca còn sót |
| Clean fixture false positives | 2/20 | 5/20 | Nhiễu tăng, phải triage |
| Java modules extracted | 5/5 | 5/5 | Coverage tương đương trong test |
| Median CI scan time | 6 phút | 8 phút | Đánh giá budget/caching |
| Valid DAST protected targets | 9/10 | 7/10 | Auth/crawler regression cần điều tra |
| Output parser/normalizer contract | PASS | FAIL | Chưa đủ điều kiện rollout |

Tất cả là **giá trị minh họa**, không phải phép đo thực của Semgrep, CodeQL hay ZAP. Một ứng viên không nên được chọn chỉ vì 19/20 cao hơn 18/20, nếu đồng thời **mất protected DAST coverage, báo cáo bị parser lỗi hoặc quá hạn runner budget**.

## 9. Khả năng vận hành trong CI/CD và tính tái lập

### 9.1. “Dùng được trên máy tôi” không đủ

Trong CI, xem:

- OS/architecture/CPU/RAM phù hợp; đặc biệt CodeQL database extraction có thể nặng tài nguyên;
- thời gian thực thi PR vs full branch vs staging DAST;
- dependency download và cache có thể quản lý version/nguồn tải;
- khả năng chạy offline/restricted egress nếu tổ chức yêu cầu;
- quyền truy cập source/artefact/registry và secret test có thời hạn;
- runner cancellation, timeout, retry, cache invalidation và cleanup;
- format raw report, status logs và kết quả hợp lệ khi scanner trả nonzero;
- khả năng self-host nếu dữ liệu/architecture yêu cầu, với vận hành và bảo mật tương ứng;
- độ ổn định trên Linux/Windows/macOS hoặc kiến trúc container được chọn;
- khả năng sandbox active DAST và điều chỉnh rate/side effects.

Nếu một công cụ chỉ chạy được trên máy của người đã tự cấu hình thủ công, chi phí onboarding/recovery có thể cao hơn nhiều so với chỉ số phát hiện. Ưu tiên **cài đặt có version, cấu hình dạng code và runbook lặp lại được**.

### 9.2. Các lane khác nhau giảm áp lực tài nguyên

| Lane | Mục đích | Ví dụ kỹ thuật |
| --- | --- | --- |
| Local/developer | Phản hồi sớm, không làm chậm PR | Semgrep subset rule nhanh; unit security tests |
| Pull request | Chặn regressions mới có độ tin cậy | Semgrep/CodeQL phù hợp khả năng CI, changed-code policy |
| Protected branch/build | Phân tích đầy đủ planned modules | Full SAST, build/extraction verification |
| Staging release candidate | Xác minh deployed artifact + auth/fixture | ZAP passive + targeted active checks có quyền |
| Scheduled deep scan | Độ bao phủ rộng theo lịch | Query/rule suites mở rộng, browser/API role matrix |
| Production promotion | Quyết định dựa trên evidence | Verify digest, policy approvals, không tự chạy active scan phá hoại |

Đây là mẫu phân tầng, không bắt buộc mọi tool chạy mỗi PR. **Không chạy trong một lane khác** phải được policy mô tả rõ; **đáng lẽ chạy nhưng lỗi/skip** thì phải báo `INCOMPLETE`.

### 9.3. Thu status khác với “cho qua lỗi”

Ví dụ Bash minh họa bắt exit status:

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p evidence/raw-restricted evidence/status

if semgrep scan --config .semgrep/security.yml \
    --json --output evidence/raw-restricted/semgrep.raw.json . \
    > evidence/raw-restricted/semgrep.stdout.log \
    2> evidence/raw-restricted/semgrep.stderr.log; then
  scanner_rc=0
else
  scanner_rc=$?
fi

printf '{"tool":"semgrep","exit_code":%d}\n' "$scanner_rc" \
  > evidence/status/semgrep-execution.json

# Collector/validator chạy riêng ngay cả khi scanner fail,
# còn final security gate phải xem scan health và findings.
exit "$scanner_rc"
```

Lệnh này chỉ chứng minh cách **giữ exit code gốc**, không phân loại outcome. Trong pipeline thật, cần `always()/finally/post` ở CI để thu raw/status/error logs khi step fail, đồng thời xử lý tình huống runner chết (không hứa cleanup luôn được thực thi).

Một error code có thể phản ánh **finding theo flag fail-on-results**, lỗi config/parse hoặc hệ thống. Không được tự gán quy tắc “exit 0 = 0 lỗ hổng”.

### 9.4. Bảo toàn raw evidence khi format thay đổi

Semgrep JSON, CodeQL SARIF và ZAP JSON/HTML có schema và các trường metadata có thể khác theo phiên bản. Khi cập nhật tool hoặc adapter:

1. Giữ **raw output nguyên vẹn**, có run ID, hash/size và version tương ứng.
2. Chạy parser/normalizer theo **contract tests** trên fixtures cũ và mới.
3. Ghi trường nào bị mất/đổi tên và cách mapping (tool-native IDs, severity, confidence, code flow).
4. Không xóa raw result khi reviewer đánh dấu false positive.
5. Không tạo file “0 findings” giả khi scanner không xuất được report.
6. Nếu upload evidence fail, đánh dấu `EVIDENCE_CAPTURE_FAILED`; không tuyên bố audit-ready.

**Một format được parse thành công chưa chứng minh scanner đã kiểm tra đầy đủ**. Cần song song lưu execution, source/target provenance và coverage.

### 9.5. Security boundary của CI tool

Scanner chạy với nhiều quyền nhạy cảm: đọc source, tải dependencies, truy cập registry, ZAP dùng tài khoản test. Trước khi nâng version hoặc thêm plugin:

- kiểm soát supply chain, pin tool container/action theo policy;
- tách untrusted PR runner khỏi nơi giữ signing keys/publish credentials;
- tránh truyền secrets vào process arguments/log verbose;
- giới hạn outbound network và danh sách target DAST;
- không cho PR tự đổi host được phép thành external domain;
- không publish ZAP HAR/session hoặc report có cookie ở artifact công khai;
- dùng synthetic fixture; revoke test session và cleanup theo vòng đời;
- quản lý retention và quyền trên security evidence store.

Năng lực phát hiện cao không bù được rủi ro **scanner trở thành điểm rò source code/token hoặc công cụ truy cập ngoài scope**.

## 10. Chấm điểm công cụ: điều kiện bắt buộc trước, điểm trọng số sau

### 10.1. Vì sao chọn điểm tổng cao nhất có thể sai?

Một công cụ có thể được đánh giá rất cao nhờ nhiều rule, giao diện đẹp và thời gian quét thấp nhưng lại **không được phép gửi source code ra ngoài**, không hỗ trợ build framework trọng yếu, không lưu được trạng thái scan có thể kiểm toán hoặc không có cách bảo trì khi dependency hết hỗ trợ. Không thể lấy điểm hiệu năng cao để **bù một vi phạm dữ liệu** hoặc một điểm mù trong nhánh nghiệp vụ quan trọng.

Do đó cần **hai lớp**: (1) hard gates PASS/FAIL dựa trên ràng buộc bắt buộc và (2) chấm điểm có trọng số giữa các ứng viên đã đáp ứng hard gates. Mức độ bắt buộc tùy tổ chức và môi trường; cần ghi owner và lý do.

### 10.2. Các điều kiện loại trừ (hard gates)

| Điều kiện | Cách kiểm chứng | Nếu không đạt |
| --- | --- | --- |
| Phù hợp chính sách dữ liệu/secrets | Data flow, storage, điều khoản đúng edition, thử config | Không chọn phương án triển khai ấy |
| Chạy được trên kiến trúc được cấp quyền | CI runner, OS, registry, proxy và network lab | Không khả thi |
| Bao phủ ngôn ngữ/framework và critical path | Golden corpus và mẫu source/route đại diện | Cần bổ sung kỹ thuật/tool hoặc loại |
| Xuất raw/status/evidence có thể truy vết | JSON/SARIF/report, source/target/run provenance | Không đủ dữ liệu cho audit gate |
| Có khả năng cập nhật/vá bảo mật | Advisory route, version/support ownership, rollback | Cần biện pháp bù hoặc loại theo rủi ro |
| DAST kiểm soát scope/tác động | Host allowlist, auth canary, rate, stop/cleanup | Không cho phép active scan |
| Giấy phép/pháp lý được phê duyệt | Legal/procurement với đúng edition/deployment | Chưa được chọn sử dụng |

Một yêu cầu self-host hoàn toàn có thể là hard gate đối với dữ liệu đặc biệt nhạy cảm, nhưng không mặc định cho mọi nhóm. Trái lại, **không chạy active DAST ngoài quyền** là một ranh giới an toàn không thể bỏ qua.

### 10.3. Thang trọng số minh họa

| Tiêu chí | Trọng số | Ví dụ bằng chứng |
| --- | ---: | --- |
| Tương thích stack và coverage thực | 20% | Build, parser/extractor, role/route fixtures |
| Nâng cấp và khôi phục | 15% | Shadow update và rollback rehearsal |
| Hỗ trợ/vận hành | 15% | Support trial, owner, failure runbook |
| Chất lượng phát hiện/nhiễu | 15% | Reviewer-confirmed positives/false positives |
| CI/CD và evidence | 10% | Latency, report schema, invalid-run handling |
| Bảo vệ dữ liệu và supply chain | 10% | Privacy, runner permissions, provenance |
| TCO và mở rộng | 10% | Workload/triage/license scenarios |
| Exit strategy/portability | 5% | Export, adapters, migration pilot |
| **Tổng** | **100%** | |

Định nghĩa điểm 1–5 cho từng tiêu chí (1 không đáp ứng, 3 đáp ứng có giới hạn, 5 đã kiểm chứng tốt). Với **NOT_TESTED** nên giữ riêng và giảm độ tin cậy, không âm thầm cho 3 điểm. Có thể yêu cầu **mức tối thiểu** ở từng tiêu chí để ngăn tình huống một điểm quá thấp bị bù.

### 10.4. Công thức và ví dụ tính

Với trọng số `w_i` theo phần trăm và điểm `s_i` từ 1–5:

\[
\text{Điểm quy đổi}=\sum_{i=1}^{n}w_i\frac{s_i}{5},
\qquad \sum_i w_i=100.
\]

Hai phương án **A/B ẩn danh, dữ liệu hoàn toàn giả định**, đều đã qua hard gates:

| Tiêu chí (theo thứ tự bảng trên) | A | B |
| --- | ---: | ---: |
| Tương thích (20%) | 4 | 5 |
| Nâng cấp (15%) | 4 | 3 |
| Hỗ trợ (15%) | 3 | 5 |
| Phát hiện (15%) | 4 | 3 |
| CI/evidence (10%) | 4 | 4 |
| Dữ liệu (10%) | 5 | 4 |
| TCO (10%) | 3 | 2 |
| Portability (5%) | 3 | 4 |
| **Điểm / 100** | **76** | **77** |

Chênh lệch 1 điểm không tự chứng minh B tốt hơn trong thực tế. Cần kiểm tra **độ nhạy trọng số, sai số đo, kích thước mẫu, rủi ro chưa định lượng và mức tin cậy**. Không gắn hai phương án này với Semgrep/CodeQL/ZAP khi chưa có benchmark và điều khoản thật.

### 10.5. Các thang đo không được gộp tùy tiện

- **Alerts** không phải số lỗ hổng đã xác nhận.
- **Severity** không phải confidence; confidence không tự suy ra impact.
- **Coverage** cần mẫu số module hoặc route/method/role/fixture, không đếm số HTTP requests.
- **Support response time** khác thời gian giải quyết sự cố.
- **Vendor feature demo** khác tính năng đã được phê duyệt trong edition thực.
- **TCO thấp** không bảo đảm rủi ro bảo mật thấp.

Thang điểm giúp **trình bày trade-off**, không thay triage kỹ thuật và điều kiện tuân thủ.

## 11. Tổng chi phí sở hữu: miễn phí bản quyền vẫn có chi phí vận hành

### 11.1. Các hạng mục TCO

```text
Total cost of ownership (kỳ đánh giá):
  license / subscription / procurement
  + CI compute, RAM, runner minutes, network and storage
  + initial integration and migration engineering
  + rules/query packs and custom tests maintenance
  + false-positive triage, duplicate reconciliation
  + support/onboarding/training and rotation of owners
  + evidence storage, privacy, retention, access audit
  + upgrade/rollback drills and operational incidents
  + developer/release wait time due to flaky/blocking checks
```

Không phải mọi mục đều có thể quy đổi thành số tiền chính xác. Ghi **giả định, nguồn ước tính, khoảng biến động**, phân biệt chi phí triển khai một lần và chi phí duy trì.

### 11.2. Ví dụ định lượng runner và nhân lực

Giả sử **40 repository**, mỗi repository có **2 lần SAST scan/ngày làm việc**, mỗi lần **7 phút runner** và **20 ngày làm việc/tháng**:

\[
40\times 2\times7\times20=11\,200\text{ runner-minutes/tháng}.
\]

Giả sử tiếp **30 finding cần review/tuần**, trung bình **12 phút/finding**, riêng phần review là:

\[
30\times12=360\text{ phút}=6\text{ giờ/tuần}.
\]

Các số liệu hoàn toàn giả định, chưa tính concurrency, cache, CodeQL extraction, DAST staging, storage, chi phí phiên bản/edition hoặc chất lượng cảnh báo. Giá trị thực phải lấy từ **telemetry CI, mức nhân công và báo giá/điều khoản hiện hành đã kiểm chứng**.

### 11.3. Lập ba kịch bản

| Kịch bản | Câu hỏi chính |
| --- | --- |
| Hiện tại, ít repo | Có người vận hành, CI budget, data policy và quy trình hỗ trợ chưa? |
| Gấp đôi repo/nhóm | License tier, runner capacity, support SLA và reviewer workload thay đổi thế nào? |
| Stack phức tạp/SSO/multi-module | Phí build/extraction, custom rule, auth fixtures và tư vấn tăng bao nhiêu? |

Không giả định chi phí tăng tuyến tính: cần xem giới hạn đồng thời, pricing tiers, dữ liệu lưu, cross-region và các chi phí migration. **Một công cụ có nhiều alerts nhưng ít true positives** có thể gây review cost cao hơn công cụ chậm hơn nhưng cho tín hiệu tốt.

### 11.4. Chi phí chuyển đổi là một phần của khả năng bền vững

Khi thay tool có thể phải chuyển:

- baseline và finding IDs, decision history, suppressions;
- Semgrep custom rules hoặc CodeQL queries sang phương pháp khác;
- ZAP context, session scripts, crawlers và API imports;
- integration CI, report adapter, policy gates, access controls;
- golden corpus và các test fixtures;
- triage/runbooks và đào tạo;
- raw evidence đang giữ theo retention.

Nếu không xuất được dữ liệu hoặc chuẩn hóa kết quả, chi phí rút lui lớn và **vendor lock-in** tăng. Đánh giá exit strategy ngay từ đầu, không chỉ khi hợp đồng hoặc công nghệ sắp kết thúc.

## 12. Giấy phép, quyền dữ liệu và an toàn supply chain

### 12.1. Mô hình sử dụng phải đúng edition và điều khoản

Đừng đồng nhất **core engine**, **rule packs**, **query packs**, **managed cloud service**, **CI actions**, **add-ons**, **enterprise features** và **support contract**. Các bộ phận này có thể có giấy phép/đơn vị tính và mức hỗ trợ khác nhau, ngay cả khi cùng thương hiệu.

Khi làm việc với legal/procurement, lập bảng:

| Hạng mục xác minh | Câu hỏi cần có văn bản làm căn cứ |
| --- | --- |
| Edition/tier | Tính năng muốn dùng có thực sự nằm trong bản lựa chọn? |
| Phạm vi sử dụng | CI, số developers, repos, scans, code lines và môi trường theo điều khoản nào? |
| Customization | Có được viết/giữ/phân phối custom rules/queries/integrations không? |
| Source/data processing | Dữ liệu gì truyền/được lưu ở đâu, retention và deletion thế nào? |
| Hỗ trợ | Kênh, giờ, phạm vi, response SLAs và escalation có ghi rõ không? |
| Gia hạn và kết thúc | Thông báo thay đổi giá/điều khoản, export dữ liệu, thời gian chuyển tiếp? |
| Quyền audit/export | Raw findings, triage history, config và evidence có thể lưu độc lập? |
| Bên thứ ba | Actions/plugins/subprocessors và trách nhiệm liên quan? |

Đây là **bộ câu hỏi**, không phải tuyên bố về quyền sử dụng hiện tại của Semgrep, CodeQL hoặc ZAP. Khi đề xuất chọn sản phẩm, ghi **edition, phiên bản, tài liệu/hợp đồng chính thức và ngày đã xác minh**; không dùng thông tin đã cũ làm cam kết.

### 12.2. Kiểm tra đường đi của dữ liệu

```mermaid
flowchart LR
    A[Private repo / test traffic] --> B[Scanner in CI]
    B --> C{Có chuyển dữ liệu khỏi môi trường nội bộ?}
    C -->|Không| D[Restricted internal evidence store]
    C -->|Có, được phê duyệt| E[Approved managed service]
    E --> F[Retention / access / export / deletion requirements]
    D --> G[Derived redacted findings]
    F --> G
```

Không được mặc định một CLI **luôn hoàn toàn offline** hoặc một dịch vụ cloud **luôn tải toàn bộ mã nguồn**. Hành vi thực phụ thuộc edition, telemetry, config, API và tính năng đã bật. Phải kiểm tra **ở phiên bản/đường triển khai định chọn**, ghi loại dữ liệu, đích nhận, thời hạn, quyền truy cập và cách xóa.

### 12.3. Phân loại vùng dữ liệu theo rủi ro

| Vùng | Ví dụ nội dung | Biện pháp cần xem |
| --- | --- | --- |
| Source checkout/build | Source proprietary, dependency configs | Runner isolation, token scope, cache policy |
| DAST session/History/HAR | Cookie, JWT, reset URL, request/response | Staging synthetic fixtures, restricted raw, TTL |
| Semgrep/CodeQL raw report | Code path/snippet, source/sink, stack info | Repository-aligned ACL, encrypted store |
| Normalized findings | Rule ID, sanitized location, decision status | Least privilege, audit, linked source |
| Tool policy & exception | Allowlist, suppression, risk acceptance | Trusted review/approval, version history |
| Signing/attestation | Manifest hash/signature keys | Tách khỏi untrusted PR runner |

Một bản report có thể **chứa secret do chính ứng dụng làm lộ**; công cụ không nên khiến secret ấy lan sang PR comment, chat công cộng hay download link có quyền rộng. Giảm thu thập từ nguồn, phân quyền, redaction có kiểm thử và response khi lộ dữ liệu là yêu cầu **chọn công cụ/integration**, không phải việc xử lý sau.

### 12.4. Update là thay một dependency có quyền cao

Scanner có thể đọc mã nội bộ, chạy parser, gọi build tool, dùng network và credentials test. Trước khi đưa bản mới vào runner:

1. Xác minh registry/distribution source, digest hoặc signature theo chính sách.
2. Ghi artifact và dependency provenance; SBOM khi tổ chức áp dụng.
3. Pin CI action/plugin và container theo mức bất biến phù hợp.
4. Hạn chế quyền filesystem, secret và egress.
5. Chặn PR không tin cậy tự đổi policy, scanner target, hoặc publish raw artefact.
6. Theo dõi security advisories cho scanner và dependencies.
7. Thử rollback có thể tái tạo pipeline từ bản đã được phê duyệt.

Một **checksum tự tính từ file không tin cậy** không xác minh được tác giả; khi cần xác thực nhà phát hành phải có trust root/signature hoặc kho phân phối được kiểm soát. SBOM hỗ trợ kiểm kê và phản ứng CVE, không bảo đảm mọi component đều an toàn.

### 12.5. Lựa chọn active DAST phụ thuộc khả năng kiểm thử an toàn

Với ZAP hoặc một DAST tương tự, đánh giá:

- host, environment, route và method scope có allowlist cưỡng chế không;
- có thể giới hạn rate, concurrency, time và stop conditions không;
- có thể chạy **passive** riêng với **active** hay không;
- có fixture giả, cleanup, TTL và tài khoản role/tenant tách biệt không;
- có loại trừ payment thực, email ngoài, webhook hoặc hành vi không thể rollback không;
- khi session hết hạn hoặc app unhealthy có ngừng/chuyển trạng thái đúng không;
- report có hỗ trợ đánh dấu `PARTIAL/NOT_TESTED` và evidence coverage không.

Chọn scanner “mạnh nhất” về số requests hoặc active checks không giúp ích nếu nhóm **không thể vận hành an toàn, không có positive control và không biết lúc nào nó đã rơi về login**.

## 13. Governance: ai cập nhật, ai đánh giá và ai chịu rủi ro?

### 13.1. RACI vận hành gợi ý

| Hoạt động | Tool owner | Security reviewer | Platform/CI owner | App owner | Release/risk approver |
| --- | --- | --- | --- | --- | --- |
| Kiểm kê versions và advisories | **R** | C | C | I | I |
| Chọn candidate, pin source | **R** | C | **R** | C | I |
| Golden corpus và rule/query QA | C | **R** | C | **R** | I |
| CodeQL extraction/build compatibility | C | C | **R** | **R** | I |
| ZAP auth/route fixture validation | C | **R** | C | **R** | I |
| Triage false positives | C | **R** | I | **R** | I |
| CI security/secret data handling | C | C | **R** | I | A |
| Update rollout/rollback | **R** | C | **R** | C | A khi cần |
| Risk acceptance/exception | I | C | I | R | **A** |

Ký hiệu trong bảng: **R** thực hiện, **A** phê duyệt/chịu trách nhiệm cuối, **C** được tham vấn, **I** nhận thông báo. Bảng mang tính minh họa, cần phân định một **A rõ ràng cho mỗi quyết định** theo quy mô và chính sách. Một người có thể kiêm nhiệm ở nhóm nhỏ, nhưng quyền tự phê duyệt ngoại lệ trong PR của chính mình cần được kiểm soát.

### 13.2. Hồ sơ thay đổi của scanner

Mỗi lần nâng cấp có thể có:

```yaml
change_id: "tool-update-demo-042"
tool_scope: ["semgrep-cli", "rulepack"]
current_ref: "<verified-old-versions>"
candidate_ref: "<verified-new-versions>"
trigger: "compatibility-and-security-maintenance"
approval_ref: "<review-workflow-id>"
owners:
  tool: "security-platform-team"
  application: "orders-team"
test_evidence:
  golden_corpus: "<run-id>"
  shadow_comparison: "<run-id>"
  ci_contract: "<run-id>"
  secret_handling: "<validated-check>"
go_no_go: "PENDING_REVIEW"
rollback_ref: "<approved-previous-artifact-and-config>"
follow_up: "<owner-and-review-date>"
```

Đây là record giả, **không thay chữ ký phê duyệt hay kết quả thực**. Không dùng một dòng `approved: true` do PR tự tạo làm nguồn quyết định đáng tin; approval cần đi từ workflow kiểm soát danh tính và quyền.

### 13.3. Nhịp kiểm tra sức khỏe công cụ

Một báo cáo định kỳ nên thể hiện:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Engine/rulepack age và advisory status | Bản nào cần review cập nhật, nguồn nào theo dõi |
| Valid scan rate | Bao nhiêu lần quét đúng source/scope/target |
| CodeQL extraction coverage | Planned modules vs actual extracted |
| Semgrep parse/config failures | Mất rule hoặc file nào |
| ZAP auth/health/crawler validity | Các target cần login được thử đến đâu |
| Noise theo rule | Reviewed false positives/duplicates có mẫu số |
| PR/release latency | Cản trở developer và mức ổn định |
| Support incidents | Loại sự cố, thời gian phản hồi/khôi phục có bằng chứng |
| Security regressions found | Các lỗi thật được phát hiện trước release |
| Exceptional suppressions và expiry | Rủi ro tồn đọng chưa được xử lý |
| Evidence completeness | Raw/status/manifest và quyền truy cập |

**Số cảnh báo giảm không đủ chứng minh hiệu quả** nếu đồng thời tỷ lệ quét hợp lệ giảm. Không thưởng cho nhóm vì tắt rule hoặc bỏ module để làm KPI xanh; đặt **coverage và detection regression** cạnh số liệu nhiễu.

### 13.4. Tài liệu cần sở hữu lâu dài

Một công cụ được lựa chọn nên có bộ tài liệu:

- mục đích, phạm vi và những loại lỗi scanner không phù hợp;
- versions/pinning và inventory của rules/add-ons/CI integration;
- installation/recovery/rollback runbook;
- auth/fixture/scan plan và stop policy;
- report schema/normalizer, provenance và manifest;
- triage workflow/false-positive appeal/risk exception;
- nơi liên hệ support/advisories và lịch update;
- golden corpus/test contracts và tiêu chí promote;
- backup/restore/export/exit plan;
- owner/successor, onboarding và quyền truy cập.

Nếu tài liệu chỉ sống trong bộ nhớ một kỹ sư, **bus factor** thấp: khi người đó rời đội, scanner có thể dừng được cập nhật hoặc chạy mà không ai đọc kết quả đúng.

## 14. Runbook ngắn cho một bản nâng cấp scanner

### 14.1. Trước thay đổi

1. Chụp lại **đối tượng kiểm thử**: commit, deployed build, CI runner và test environment.
2. Chụp **tool inventory**: CLI, query/rule packs, add-ons, action/plugin và config digest.
3. Đọc release notes/advisories và mô tả **thay đổi dự kiến**.
4. Chọn một bộ golden corpus gồm positive và negative fixtures đúng stack.
5. Ghi tiêu chí go/no-go, stop conditions, budget và người chịu trách nhiệm.
6. Chuẩn bị phiên bản/config cũ có thể khôi phục, không dựa vào một tag `latest`.

### 14.2. Trong shadow và canary

```text
PRE:
  tool provenance and policy permissions valid
  source/target consistent between old and candidate

SAST:
  parser and config load
  CodeQL extraction and modules verified
  positive/negative detection corpus
  raw reports valid and mapper compatible

DAST:
  deployed digest and health verified
  login/session/role/tenant canary valid
  route/method/fixture targets reached
  passive/active scope and stop limits enforced
  no unauthorized side effects

OPERATIONS:
  CPU, RAM, job duration, CI queue and artifact size
  support/escalation path works
  rollback can restore pipeline with evidence
```

Nếu một thành phần cốt lõi hỏng, đánh dấu **INCOMPLETE/NO-GO** cho việc rollout, dù scanner mới vẫn tạo vài findings. Nếu chỉ có một rule mới gây false blocks, có thể **tạm giữ ở WARN** với thời hạn và owner, trong khi những rule đã xác nhận quan trọng tiếp tục hoạt động; đừng disable rộng toàn scanner.

### 14.3. Sau thay đổi

- lưu manifest/version và kết quả shadow/canary theo run ID;
- theo dõi detections, false blocks, support incidents và resource budget;
- xác minh action/policy engine thực sự **dùng trạng thái gốc**, không làm `continue-on-error` đổi failure thành PASS;
- cập nhật runbook, training và danh mục ownership;
- có post-change review với quyết định giữ/nâng/rollback;
- điều chỉnh baseline theo thay đổi rulepack có kiểm soát;
- ghi các ngoại lệ và những gaps chưa được xử lý.

Một rollback có thể là quyết định đúng khi CI adapter lỗi, nhưng phải giữ **raw finding history** và lên lịch thử lại update khi blocker được khắc phục; không được coi việc quay về version cũ là “rủi ro đã biến mất”.

## 15. Khi nào phải thay thế công cụ? Exit strategy và khả năng tiếp tục vận hành

### 15.1. Tín hiệu cần đánh giá lại quyết định lựa chọn

Không phải mọi lỗi nhỏ đều cần thay scanner. Nhưng nên mở lại quyết định khi:

- stack quan trọng đã vượt khả năng parser/extractor, nhiều module/route **không thể được kiểm tra hợp lệ**;
- thời hạn hỗ trợ hoặc security maintenance không còn đáp ứng mức rủi ro, được xác minh từ nguồn tương ứng;
- các phiên bản cập nhật liên tiếp gây scanner crash, false blocks hoặc thiếu evidence mà không có đường giải quyết;
- sản phẩm/bên hỗ trợ thay đổi điều khoản dữ liệu hoặc cách xử lý source không còn phù hợp;
- API/report schema bị thay đổi mà không thể duy trì adapter với chi phí chấp nhận;
- chi phí license/compute/triage vượt kịch bản ngân sách đã duyệt và có phương án tốt hơn;
- không thể thực thi DAST trong giới hạn an toàn và quyền của tổ chức;
- đội mất owner, không có người vận hành, không có runbook hoặc hỗ trợ thay thế;
- có rủi ro supply-chain chưa có bản vá/biện pháp bù phù hợp.

**Phải đánh giá tình trạng thật**, không chỉ nghe tin đồn “dự án đã chết” hay “vendor sắp EOL”. Một thay đổi chính sách sản phẩm không đồng nghĩa công cụ mất khả năng phân tích, và một release ít commit không tự chứng minh không còn hỗ trợ. Nên xác minh **nguồn, phiên bản, ngày và tác động tới use case cụ thể**.

### 15.2. Bốn lựa chọn thay vì chỉ giữ hoặc bỏ

| Phương án | Khi nào phù hợp | Giới hạn |
| --- | --- | --- |
| **Giữ, tăng monitoring** | Chưa có rủi ro lớn; các điều kiện chính vẫn đạt | Phải có owner/advisory tracking |
| **Nâng cấp/tuning** | Engine phù hợp nhưng rule, integration hoặc auth cần cập nhật | Tốn công regression/calibration |
| **Bổ sung phương pháp/tool** | Một scanner có điểm mù nhưng vẫn hữu ích ở use case khác | Tăng TCO và nhu cầu dedup |
| **Di chuyển/thay thế** | Không còn phù hợp hard gates/support/data policy | Rủi ro mất baseline/triage/evidence |

Ví dụ: Semgrep mạnh ở nhóm rule kiểm tra mã mới nhanh, CodeQL bổ trợ đường taint dài và ZAP quan sát runtime. Một cảnh báo CodeQL chưa được mô hình đúng **không nhất thiết khiến phải bỏ Semgrep hay ZAP**; vấn đề có thể là cấu hình hoặc thiếu test tương ứng.

### 15.3. Dữ liệu và quy trình nào cần chuyển?

Một kế hoạch exit nên liệt kê:

```text
Historical raw reports (Semgrep JSON, CodeQL SARIF, ZAP reports)
  → preserve as immutable references by original tool/version

Normalized logical findings
  → map native IDs, source/sink, location, severity and confidence

Triage/decision events
  → keep reviewer, reason, owner, approval and expiry

Baseline and suppression rules
  → revalidate, do not blindly bulk import ignores

CI policy and gates
  → recreate PASS/WARN/BLOCK/INCOMPLETE semantics

Test fixtures and scan plans
  → migrate source controls, auth/role and safe DAST coverage

Provenance/retention
  → carry audit links, hashes, data classification and deletion schedule
```

Một normalized finding không có equivalent rule/sink ở tool mới có thể trở thành **MANUAL_REVIEW/NOT_SUPPORTED**, không nên bị chuyển thành “resolved”. Không xóa raw evidence cũ chỉ vì sản phẩm không còn sử dụng, trừ khi đúng retention/privacy policy.

### 15.4. Dual-run trước khi chuyển hẳn

Ví dụ chuyển từ phiên bản cũ sang scanner mới hoặc đổi bộ SAST:

1. Chọn tập repo/commit đại diện và golden corpus.
2. Chạy tool cũ và ứng viên trên **cùng source revision** theo quyền và budget.
3. Kiểm tra scanner validity, parsing, extraction và scope thực.
4. So findings theo hypothesis/source/sink, không chỉ rule IDs và số alert.
5. Triage kết quả ứng viên không trùng: new capability, false positive, false negative, not supported?
6. Kiểm tra CI runtime, raw/schema/normalizer, support route và data handling.
7. Áp shadow policy, thử rollback và mất kết nối/tool outage.
8. Chuyển sang enforcement có policy approval và owner rõ.

Với ZAP hoặc DAST khác, dual-run **không có nghĩa cho hai active scanners đồng thời bắn vào cùng staging** không giới hạn; có thể chạy tuần tự trên fixture reset được hoặc dùng passive traffic capture và targeted checks được phê duyệt.

### 15.5. Mục tiêu kiến trúc giảm lock-in

Một interface logic trung lập có thể có:

```json
{
  "scan_run_id": "migration-lab-001",
  "tool": "example-scanner",
  "tool_version": "<verified>",
  "source_or_deploy_ref": "<commit-or-image>",
  "execution_status": "COMPLETED",
  "analysis_validity": "VALID",
  "scope_ref": "planned-scope-v1",
  "raw_report_ref": "restricted://example/raw-id",
  "normalized_findings_ref": "internal://example/findings-id",
  "coverage_ref": "internal://example/coverage-id",
  "policy_decision": "NEEDS_REVIEW"
}
```

Interface này **không phải chuẩn JSON của sản phẩm cụ thể**. Nó chỉ mô tả contract ở tầng tích hợp; vẫn phải bảo toàn trường tool-native và không bịa `confidence`/`severity` khi công cụ không có. Một adapter trung lập giúp thay scanner nhưng **không thể làm hai engine có năng lực phát hiện tương đương một cách tự động**.

### 15.6. Phương án dự phòng khi công cụ bất khả dụng

Với một scanner đang outage:

- ghi `ANALYSIS_INCOMPLETE/TOOL_UNAVAILABLE` nếu required scan không chạy;
- giữ các phép kiểm tra khác hợp lệ và không trình bày chúng thay thế toàn bộ coverage;
- kiểm tra **giải pháp thay thế được duyệt**: security regression tests, review thủ công, SAST/DAST tool khác;
- áp emergency exception theo policy với **scope, owner, approver, compensating controls và expiry** khi cần;
- thực hiện hậu kiểm trên đúng build/commit sau khi tool khôi phục;
- không tự tạo SARIF/JSON rỗng để pipeline xanh.

**High-impact confirmed finding** không tự được miễn vì một scanner khác không hoạt động. Sự cố công cụ là vấn đề vận hành; quyết định rủi ro ứng dụng vẫn phải do policy và người có thẩm quyền xử lý.

## 16. Tình huống xuyên suốt: chọn và duy trì bộ Semgrep–CodeQL–ZAP

### 16.1. Bối cảnh lab

Một đội giả định sở hữu:

| Thành phần | Đặc điểm | Nhu cầu bảo mật |
| --- | --- | --- |
| `orders-api` | Java/Spring Boot, multi-module, API theo role/tenant | SQL injection, authorization, dữ liệu nhạy cảm |
| `admin-web` | JavaScript/TypeScript frontend | DOM XSS, CSRF/session, browser behavior |
| `report-worker` | Batch job không có HTTP ingress | SQL, file/path, command execution |
| Staging gateway | Reverse proxy và test identity service | Headers, Host policy, auth, routing |

Team có runner hạn chế quyền, staging test fixtures và repo rules nội bộ. Mục tiêu là chọn bộ kiểm thử cho **12 tháng kế hoạch giả định**, không phải dự đoán các phiên bản sản phẩm thực trong tương lai.

### 16.2. Lần thử đầu tiên (dữ liệu dựng)

| Hạng mục | Quan sát lab | Đánh giá |
| --- | --- | --- |
| Semgrep | Chạy nhanh trên PR; 3 false positives do wrapper ORM chưa được mô hình | Có thể tuning rule; giữ tool ở nhóm fast feedback |
| CodeQL | Phát hiện cross-function path; extractor chỉ thấy 2/3 Java modules | **Chưa đạt validity**, sửa build trước khi so detection |
| ZAP | Có 0 alerts nhưng chỉ thu login page cho admin | **DAST AUTH_FAILURE**, không phải “web secure” |
| CI integration | Raw reports được upload vào artifact quyền rộng | **Data-handling blocker**, phân loại lại storage |
| Support | Owner mới chưa có runbook/đường escalation | Sustainability gap |

Nếu chỉ xếp điểm dựa trên “Semgrep ít alerts hơn CodeQL; ZAP 0 alerts”, quyết định sẽ sai vì **mất coverage và lộ dữ liệu**. Cần xử lý hard gates và validity trước khi so hiệu năng/precision.

### 16.3. Hành động cải thiện

1. **SAST source validity:** capture full commit; sửa CodeQL build/extraction để đạt cả ba Java modules.
2. **Semgrep precision:** thêm golden fixtures cho ORM wrapper, review custom rule và kiểm tra không làm mất true positive.
3. **ZAP auth:** cấu hình Context, test users, auth canary, API journeys cho admin/test tenant; chỉ active scan khi hợp lệ.
4. **Evidence protection:** tách raw SARIF/JSON/HAR vào restricted store; derived redacted vào PR dashboard.
5. **Version governance:** pin CLI/rules/query/add-ons, ghi change record và lịch review advisory.
6. **Support:** phân vai tool/CI/app/security owner, tạo runbook với thủ tục escalation/rollback.
7. **Exit plan:** export tool-native results, normalized contract và duplicate strategy.

Khi preflight đã hợp lệ, đội mới thực hiện thử nghiệm shadow phiên bản ứng viên và đo **true positive/false positive corpus, extraction coverage, authenticated DAST target coverage, scan times và số người review cần thiết**.

### 16.4. Đề xuất chọn theo nhiệm vụ thay vì “một công cụ thắng”

Một kết quả có thể là:

```text
PR fast feedback:
  Semgrep pinned local rules + unit security checks

Full Java analysis:
  CodeQL with verified database/extraction and query-pack lock

Staging runtime verification:
  ZAP approved passive + targeted active profile
  + browser/API positive/negative regression assertions

Non-HTTP report-worker:
  SAST and integration tests
  DAST HTTP: NOT_APPLICABLE with review

Central evidence and governance:
  raw reports + provenance + validity + reviewer decisions
  policy gate = PASS/WARN/BLOCK/INCOMPLETE
```

Đây là **kiến trúc minh họa**, không có nghĩa bộ ba công cụ luôn là lựa chọn tốt nhất cho mọi tổ chức. Nếu yêu cầu dữ liệu, giấy phép, support hoặc stack khác, có thể lựa chọn ứng viên khác hoặc chia phương pháp khác nhau.

### 16.5. Một quý sau: đánh giá duy trì dựa trên thay đổi thực

Giả sử team nâng Java framework và thay cấu trúc login:

- Semgrep rule cũ báo sai ORM wrapper nhiều hơn → mở issue tuning và test corpus, không chặn toàn bộ PR vô căn cứ.
- CodeQL extraction giảm từ 3/3 xuống 1/3 modules → mark **ANALYSIS_INCOMPLETE**, sửa build, không gọi 0 findings là an toàn.
- ZAP `/api/me` trả login HTML → mark **AUTH_FAILURE**, dừng active scan protected endpoints và cập nhật auth canary.
- Normalizer lỗi do một report schema thay đổi → bảo toàn raw, rollback adapter hoặc sửa contract.
- Security advisory cho một CI component → theo dõi exposure/ưu tiên patch, canary rollout.

Quyết định bền vững không phải “giữ nguyên version vì từng chạy tốt”, mà là **đổi có kiểm chứng, nhận ra chỗ mất hiệu quả sớm, có owner khôi phục và vẫn giữ được bằng chứng trung thực trong thời gian sự cố**.

### 16.6. Mẫu đề xuất gửi người phê duyệt

```markdown
# Tool Lifecycle Decision — <date and approved scope>

Service groups: <repos/deployments>
Required security test coverage: <SAST/DAST/other>
Candidates and exact editions/versions: <references>
Hard gates passed/failed: <evidence>
Compatibility and golden corpus: <run IDs>
False positive/false negative findings: <reviewed details>
Upgrade, support and advisories: <verified source/date>
CI costs, resources and growth scenarios: <assumptions>
Data processing/license/legal decision: <approval>
Support ownership and escalation: <RACI>
Migration/export/rollback plan: <reference>
Residual gaps, N/A, incomplete targets: <list>
Recommendation and rationale: <decision>
Approval, effective date and review trigger: <record>
```

Điền bằng **bằng chứng có nguồn và ngày**, không bằng các tuyên bố “vendor chắc chắn hỗ trợ vô thời hạn” hoặc “0 alerts = không có lỗ hổng”. Một đề xuất có độ tin cậy cao phải **nói rõ cả điều chưa biết** và kế hoạch xác minh.

## 17. Bài tập tình huống có đáp án tham khảo

Mọi bài thực hành đều dùng **môi trường lab, tài khoản giả và dữ liệu không nhạy cảm**, không yêu cầu truy cập hệ thống ngoài quyền. Với mỗi tình huống, hãy đưa ra: **bằng chứng hiện có, khoảng trống, quyết định nên làm và tiêu chí xác minh lại**.

### Bài 1 — Công cụ ít cảnh báo nhất có phải tốt nhất?

Hai scanner chạy trên cùng repository. Công cụ A báo 80 alerts, B báo 12. Team muốn chọn B vì “ít false positives”. Chưa có người review, chưa biết modules và rules được dùng.

**Đáp án:** không đủ bằng chứng. So sánh **source revision, rule scope, parse/extraction, coverage**, rồi lấy mẫu reviewer xác nhận true/false positives, duplicate và missed known fixtures. B có thể chính xác hơn, nhưng cũng có thể **chỉ quét ít hơn**. Không lấy raw alert count làm thước đo chất lượng duy nhất.

### Bài 2 — CodeQL mới cho SARIF rỗng

Sau khi nâng CodeQL CLI, file SARIF có `results: []`. Log build cho thấy extractor chỉ phân tích 1 trong 4 Java modules, trong khi trước update đạt 4/4.

**Đáp án:** đánh dấu **ANALYSIS_INCOMPLETE**; không tuyên bố giảm lỗ hổng. Kiểm tra database creation, build mode, compiler/dependency changes và runner resources, chạy lại đúng source revision. Đây là một **compatibility regression** quan trọng hơn con số findings.

### Bài 3 — ZAP 0 alerts sau thay đổi SSO

Sau khi ứng dụng bật SSO, ZAP trả 0 alerts. History chỉ có `302 /login` và trang HTML mặc dù 15 route bảo vệ thuộc scan plan.

**Đáp án:** **AUTH_FAILURE/COVERAGE_INCOMPLETE**. Cập nhật Context, method, session handling và tài khoản test theo quyền; dùng `/api/me` canary đúng identity và positive resource baseline. Chỉ chạy scoped active tests khi preflight đạt, không dùng số 0 làm bằng chứng an toàn.

### Bài 4 — Pin engine ổn định ba năm có đủ bền vững?

Một nhóm không cập nhật Semgrep CLI vì “phiên bản cũ không bao giờ crash”. Họ cũng không theo dõi security advisories và sử dụng rulepack bất biến từ nhiều năm trước.

**Đáp án:** pin hỗ trợ reproducibility nhưng **không bảo đảm còn được bảo trì hoặc nhận ra framework/vulnerability mới**. Cần kiểm tra phiên bản và đường hỗ trợ thực, advisory exposure, thử ứng viên trong corpus, đánh giá rule coverage và xây lịch update/rollback. Không suy “ba năm” tự động là EOL; phải kiểm chứng nguồn.

### Bài 5 — Vendor có SLA phản hồi nhưng sự cố kéo dài

Hợp đồng hỗ trợ ghi tiếp nhận ticket trong thời gian xác định; nhóm dịch câu đó thành “mọi lỗi extractor được sửa trong thời gian ấy”.

**Đáp án:** phân biệt **response/acknowledgment SLA** với **resolution/fix SLA**. Hỏi phạm vi và trách nhiệm hợp đồng, thủ tục escalation, workaround và recovery. Đánh giá khả năng đội tự sửa build/config/rollback, không gán một cam kết chưa có.

### Bài 6 — Nâng rulepack làm tăng true positives và false positives

Ruleset mới phát hiện thêm một SQL sink thực nhưng cũng báo sai nhiều wrapper bind API của tổ chức. Developer đề xuất rollback toàn bộ và xóa cảnh báo mới.

**Đáp án:** giữ **finding thật** và bằng chứng, có thể tuning wrapper model, giữ subset rule hiệu quả và chuyển rule nhiễu sang WARN có owner/expiry. Nếu rollback cần ghi quyết định, không xóa raw output hoặc coi rủi ro đã biến mất. Đo tác động trên corpus trước/sau.

### Bài 7 — Report JSON mới không tương thích adapter

Sau update engine, raw Semgrep JSON có thêm trường và đổi cấu trúc một field mà adapter dùng cho fingerprint. CI vẫn chạy scanner hoàn tất nhưng normalizer crash, gate báo PASS do không đọc được finding nào.

**Đáp án:** **EVIDENCE/ADAPTER_VALIDATION_FAILED**, không PASS. Lưu raw file/version, sửa contract tests, mapping và dedup; dùng adapter version trước nếu phù hợp. Gate phải tách **scanner execution** khỏi **policy/report validity**, không biến parser lỗi thành 0 vulnerabilities.

### Bài 8 — Công cụ có điểm tổng 90 nhưng gửi mã nguồn trái chính sách

Trong bảng chấm điểm, phương án X đạt 90/100; thử nghiệm cho thấy nó chuyển source chứa dữ liệu restricted ra một endpoint chưa được doanh nghiệp phê duyệt.

**Đáp án:** **hard gate FAIL** về data processing. Không cho phép điểm cao bù điều kiện bắt buộc. Xem có cấu hình/edition/triển khai khác thực sự đáp ứng không, kiểm tra lại với owner/legal; nếu không, loại phương án đó.

### Bài 9 — Batch job bị yêu cầu chạy ZAP HTTP

Một worker đọc queue và ghi file theo lịch, không có HTTP ingress. Scorecard chấm thấp vì “DAST coverage = 0”.

**Đáp án:** đánh giá DAST HTTP là **NOT_APPLICABLE có căn cứ** đối với worker này; thay bằng SAST và integration tests cho file/path, SQL, command, queue authorization và state. Không coi N/A là “security pass toàn diện”; ghi rõ kỹ thuật thay thế và phạm vi.

### Bài 10 — Cập nhật ZAP add-on làm active scan chậm gấp ba

Một add-on mới làm tăng scan time trên staging, đôi lúc chạm rate limit 429 và queue lag. Nhóm muốn tăng concurrency để hoàn thành sớm.

**Đáp án:** ưu tiên **stop policy và health**, không tăng tải khi target suy giảm. So profile/requests, điều chỉnh rate/scan window hoặc quay lại add-on version đã duyệt; đo coverage/alerts trên fixture reset được. Ghi performance regression và owner, không biến time budget thành lý do chạy ngoài giới hạn an toàn.

### Bài 11 — Nâng cấp đồng thời engine, rulepack và CI plugin

Sau một đợt nâng, số false positives tăng gấp đôi; không ai biết do parser, rule semantics hay adapter mapping.

**Đáp án:** cần phân tách **các thay đổi theo lớp** trong shadow lab hoặc chạy ma trận đối chứng giữa phiên bản phù hợp. Nếu không thể tách ngay, ghi rõ kết quả chỉ áp dụng cho **gói nâng cấp**, không quy lỗi cho riêng engine. Thiết lập thay đổi nhỏ, version/digest và release notes ở lần sau.

### Bài 12 — Quyền runner quá rộng

Một scanner CLI mới yêu cầu chạy trên untrusted pull requests. Workflow hiện cấp signing key và staging login secret dài hạn cho mọi PR.

**Đáp án:** đây là rủi ro supply-chain/secret exposure. Tách **untrusted scan/build** và **trusted publisher/attestor**, giảm quyền/egress, dùng test identities ngắn hạn ở lane được duyệt. Không cấp secret nhạy cảm chỉ để dùng tính năng mới trước khi kiểm tra boundary.

### Bài 13 — TCO không tính thời gian review

Một công cụ được quảng bá “không có phí bản quyền”, nhưng tạo 200 alerts/tuần; reviewer phải xử lý nhiều bản trùng và false positives, làm chậm release.

**Đáp án:** mô hình TCO phải tính **triage labor, dedup, lost developer time, CI compute, storage, hỗ trợ và bảo trì custom rules**. Đo trên mẫu đủ đại diện; không kết luận công cụ xấu chỉ từ số alerts nếu có nhiều finding thật. Đặt noise cùng **true-positive yield**.

### Bài 14 — Query pack đổi nên fingerprint baseline đổi

CodeQL query pack update tạo fingerprint khác cho một finding cùng root cause, khiến policy “no new findings” chặn nhiều PR không liên quan.

**Đáp án:** đánh giá **query/ruleset drift**, bảo toàn tool-native results, dùng matching strategy có version và reviewer xem code flow/source/sink. Điều chỉnh baseline theo thay đổi detector có kiểm soát, không auto suppress mọi finding mới. Tạo contract test cho normalizer/policy.

### Bài 15 — Dừng hỗ trợ theo thông báo chưa được kiểm chứng

Một đồng nghiệp truyền miệng “scanner sẽ EOL tháng sau”, đề nghị mua ngay công cụ khác. Không rõ bản core hay plugin, edition và thời điểm của thông báo.

**Đáp án:** chưa đủ thông tin. Xác minh **chính sách và thông báo chính thức**, đúng thành phần, edition, version, support channel và ngày; đánh giá exposure và kế hoạch nâng/đổi. Không trì hoãn ứng phó một lỗ hổng thật đã biết, nhưng tránh quyết định mua vội do một thông tin mơ hồ.

### Bài 16 — Raw artefact hết retention trong khi cần audit

Theo chính sách được phê duyệt, raw ZAP session đã xóa sau thời hạn ngắn nhưng dashboard vẫn ghi link raw “có thể tải” cho quý trước.

**Đáp án:** sửa snapshot/metadata với **retention state**; giữ những digest, derived sanitized evidence và triage history được phép lưu, nêu giới hạn tái xác minh. Không giữ session token vô hạn chỉ vì lo ngại kiểm toán; thiết kế retention theo nhu cầu thực từ đầu.

### Bài 17 — Khác biệt giữa hỗ trợ vendor và năng lực nội bộ

Team mua support plan nhưng không ai biết sửa lỗi CodeQL Java extraction hoặc chuyển ZAP plan khi SSO thay đổi.

**Đáp án:** bổ sung **owner, runbook, training, backup owner và thử xử lý ca lab**. Hợp đồng không thay năng lực vận hành tại chỗ; RACI phải nêu người triage build/auth vấn đề trước khi escalate.

### Bài 18 — Di chuyển sang công cụ khác làm mất lịch sử triage

Team thay scanner rồi xóa toàn bộ raw reports cũ và chỉ import 10 “open findings” sang dashboard mới, mất reviewer events, accepted risk expiry và fix evidence.

**Đáp án:** migration **chưa đạt audit readiness**. Cần bảo toàn raw và retention theo policy, export/import logical finding IDs, status transitions, approvals, evidence references, source/tool version; đánh dấu những mapping chưa thể chuyển là **NEEDS_REVIEW/NOT_MAPPED**, không tự xem như resolved.

### Bài 19 — Phát hiện có tên “High” nhưng thiếu khả năng tới sink

Một rule mới báo High ở module không được đóng gói vào sản phẩm, còn ZAP không thấy route tương ứng. Team muốn xếp scanner mới là kém vì “false positive”.

**Đáp án:** cần **xác minh build inclusion và route/source reachability**. Có thể là finding không áp dụng với artifact cụ thể hoặc rule false positive, nhưng không kết luận chỉ từ việc ZAP thiếu route. Ghi security hypothesis, tool-native evidence, excluded module/build và reviewer decision; nếu là lỗi coverage của SAST, phân loại riêng.

### Bài 20 — Lập kế hoạch đánh giá bền vững cho service lab

Chọn một repository hoặc staging API do bạn sở hữu và điền:

```text
Service owner, technologies, critical code paths:
SAST/DAST suitability and known blind spots:
Current engines, versions, rules/query packs/add-ons:
CI runner, artifact digest and deployment provenance:
Release channel, advisory sources, support terms verified at:
Golden corpus: positive/negative, frameworks, roles, fixtures:
Scanner validity and coverage acceptance criteria:
CI latency/memory and reviewer workload:
Data flow, raw/derived reports, secrets and retention:
Hard gates and weighted criteria:
TCO assumptions in current/growth scenarios:
Candidate source verification and supply-chain safeguards:
Shadow old/new comparison, canary and rollback:
Support escalation and internal RACI:
Policy version, exception/approval boundaries:
Migration/export test and exit conditions:
Residual unknowns, owner, next review trigger:
```

**Tiêu chí đạt:** từ kế hoạch này, reviewer độc lập có thể giải thích **vì sao tool phù hợp, bằng chứng version/scope nào đã có, cần update khi nào, hỗ trợ tìm ở đâu, chi phí/giới hạn nào được chấp nhận và có thể chuyển sang phương án khác ra sao**.

## 18. Checklist chọn công cụ có thể duy trì lâu dài

### Stack và năng lực phát hiện

- [ ] Đã phân loại source code, runtime, API, browser, background job và security boundaries cần kiểm tra?
- [ ] Đã phân biệt SAST và DAST áp dụng ở đâu, có đường nào cần test chuyên biệt khác?
- [ ] Semgrep/CodeQL có rule/query phù hợp ngôn ngữ và framework đang dùng?
- [ ] Đã kiểm tra parser, file exclusions và CodeQL database extraction trên **đúng source/build**?
- [ ] ZAP có vào đúng staging build, context, route, role, tenant và workflow state?
- [ ] Có golden corpus gồm true positives, negatives và reviewed false positives?
- [ ] Có giữ source-to-sink/HTTP evidence thay vì chỉ tổng số alerts?
- [ ] Có cảnh báo rõ khi tool thiếu coverage, không tự dùng 0 findings làm kết luận an toàn?

### Phiên bản và nâng cấp

- [ ] Có inventory engine, CLI, rule/query packs, add-ons, CI actions, runtime và adapter?
- [ ] Tool/image/action được pin/định danh theo chính sách để tái lập?
- [ ] Có đường kiểm tra security advisories và release notes?
- [ ] EOL/support status được xác minh theo đúng version/edition và ngày, không đoán?
- [ ] Có owner và nhịp đánh giá update thường lệ, quy trình cập nhật khẩn?
- [ ] Candidate đã qua nguồn tải/digest/signature kiểm soát?
- [ ] Có shadow comparison trên cùng commit/scope và báo cáo rule drift?
- [ ] Có kiểm tra Semgrep rules, CodeQL extraction và ZAP auth sau update?
- [ ] Có rollout canary, rollback và review sau thay đổi?
- [ ] Report parser, fingerprints/dedup và gate contract có regression tests?

### Hỗ trợ và nhân lực

- [ ] Đã phân biệt support community, commercial plan và năng lực nội bộ?
- [ ] Có biết phạm vi sản phẩm/add-ons được hỗ trợ và đường escalation?
- [ ] Response SLA và resolution commitment không bị gộp nhầm?
- [ ] Có tool owner, rule owner, CI owner, app owner, security/risk approver?
- [ ] Có runbook khôi phục scanner, auth context, extraction và incident handling?
- [ ] Có backup owner/onboarding để tránh phụ thuộc một người?
- [ ] Có thử ít nhất một sự cố lab qua đường support nội bộ hoặc nhà cung cấp phù hợp?

### CI/CD và vận hành

- [ ] Tool có hoạt động trong CI OS/architecture/network/runner permissions thực không?
- [ ] Có đo CPU/RAM/latency/storage và các kịch bản tăng số repo/scans?
- [ ] Lệnh scanner và policy gate tách execution, analysis validity, findings và final decision?
- [ ] Có thu diagnostics khi job fail mà không làm `continue-on-error` đổi thành PASS?
- [ ] Có xử lý cancellation/timeout/runner death mà không hứa cleanup tuyệt đối?
- [ ] ZAP active checks có allowlist, rate/concurrency/time/stop policy và synthetic fixture?
- [ ] Có test postflight health và cơ chế dọn test data/credentials?
- [ ] Có trạng thái `NOT_APPLICABLE` cho phương pháp không phù hợp, thay vì giả PASS?

### Dữ liệu, giấy phép và supply chain

- [ ] Edition/features/licensing được xác minh bằng tài liệu đúng thời điểm?
- [ ] Có kiểm soát data residency, data processing, telemetry và export/delete?
- [ ] Source code, ZAP History/HAR, tokens và CodeQL DB được phân loại đúng?
- [ ] Có restricted raw store, derived redacted reports, RBAC và access audit?
- [ ] Tool/update không mở secret hay signing key cho untrusted PR runner?
- [ ] Có kiểm tra dependency/source provenance và advisory response?
- [ ] Có retention, legal hold/exception và xóa bản sao/backup theo policy?
- [ ] Không dùng điểm số phát hiện để bù vi phạm hard gate về dữ liệu/giấy phép?

### Ra quyết định, tài chính và phương án thay thế

- [ ] Có hard gates và người chịu trách nhiệm phê duyệt từng tiêu chí?
- [ ] Điểm trọng số có định nghĩa, chứng cứ, mẫu số và phân tích độ nhạy?
- [ ] TCO bao gồm license, CI compute, rule tuning, triage, support, evidence, delays?
- [ ] Có mô hình chi phí cho hiện tại và khi stack/repositories tăng?
- [ ] False positives/duplicates được đo theo nhóm rule và reviewer evidence?
- [ ] Triage/accepted-risk decisions có owner, approval, scope và expiry?
- [ ] Có tiêu chí khi nào **giữ, nâng cấp, bổ sung hoặc thay** công cụ?
- [ ] Có export/migration test cho raw findings, triage, suppressions, evidence và policy?
- [ ] Có điều kiện rollback nhưng không xóa finding history?
- [ ] Đề xuất cuối ghi rõ **điều chưa biết, nguồn xác minh, ngày kiểm tra và review trigger**?

## 19. Kết luận

**Đánh giá yêu cầu cập nhật, hỗ trợ và tính bền vững của công cụ** là đánh giá một **hệ thống năng lực vận hành theo thời gian**, không chỉ xem scanner tìm được bao nhiêu alert trong buổi trình diễn. Với Semgrep, cần quan tâm engine/parser, rulepack, framework-specific models và hiệu quả trên mã thay đổi. Với CodeQL, phải xác minh database/extraction, query packs và source-to-sink evidence. Với ZAP, cần kiểm soát core/add-ons, authentication, đúng deployment, coverage và an toàn active scanning. Kết quả thiếu điều kiện thử không được chuyển thành tuyên bố “không có lỗ hổng”.

Một lựa chọn bền vững phải đáp ứng **hard gates về công nghệ, dữ liệu và quyền kiểm thử**, sau đó mới cân nhắc **chất lượng phát hiện, mức nhiễu, khả năng cập nhật, support, TCO, CI/CD và khả năng rút lui**. Quy trình nâng cấp nên dùng **version pinning, kiểm chứng nguồn, golden corpus, shadow comparison, canary, quan sát và rollback**; mọi quyết định giữ/chặn/ngoại lệ đều có owner và evidence.

Khi một công cụ ngừng phù hợp, đội có thể **tuning, nâng cấp, bổ sung kỹ thuật hoặc di chuyển** mà vẫn giữ kết quả, lịch sử xử lý và các giới hạn được công bố. Giá trị của lựa chọn công cụ SAST/DAST nằm ở khả năng **duy trì phát hiện đúng, kiểm chứng được, an toàn và có người chịu trách nhiệm qua nhiều lần thay đổi**, chứ không ở số lượng tính năng hoặc nhãn “PASS” của một pipeline hôm nay.
