# Pipeline cần phát hành khẩn cấp khi cổng bảo mật không đạt

## Mục tiêu học tập và tình huống trung tâm

Trong module **DEVSECOPS_SAST_DAST**, người học phân biệt **SAST** (kiểm tra mã nguồn trước khi chạy) và **DAST** (kiểm thử ứng dụng đang chạy), sử dụng bằng chứng từ **Semgrep, CodeQL, OWASP ZAP** để xác minh lỗ hổng và đưa kiểm tra vào **CI/CD**. Một tình huống khó không nằm ở việc cho scanner chạy, mà là **quyết định phải làm gì khi hệ thống cần bản vá khẩn nhưng security quality gate báo không đạt**.

Sau bài này, bạn có thể:

1. Phân biệt **gate thất bại vì thiếu bằng chứng kiểm thử** với **gate chặn do rủi ro bảo mật thực sự** và **gate lỗi do CI/configuration**.
2. Quyết định khi nào một yêu cầu “phát hành khẩn cấp” là **incident/change khẩn hợp lệ**, thay vì lý do tùy tiện để vượt kiểm soát.
3. Tổ chức triage liên chức năng giữa incident commander, engineering, security, SRE, release approver và business owner.
4. Đọc kết quả Semgrep, CodeQL, ZAP theo **source SHA, deployed artifact, rule profile, scope, authentication và coverage**, tránh “0 alert = an toàn”.
5. Đề xuất lựa chọn **giữ release, rollback có đánh giá, tắt feature, thu hẹp bản vá, sửa lỗi nhanh, tái chạy kiểm tra** trước khi cân nhắc cơ chế phát hành khẩn có điều kiện.
6. Thiết kế cơ chế **emergency change/break-glass có phê duyệt, giới hạn phạm vi và thời gian, kiểm soát tự động, audit và hậu kiểm**, không đồng nghĩa với tắt SAST/DAST.
7. Lập hồ sơ quyết định gồm **risk acceptance**, điều kiện giám sát/rollback, owner, thời hạn và nghĩa vụ follow-up, kể cả khi scanner bị lỗi.
8. Xây ma trận quyết định và thực hành những tình huống trái ngược: lỗi scanner, alert false positive, lỗ hổng CRITICAL, scan thiếu authentication và sai build.
9. Tính nhanh những chỉ số chất lượng release khẩn và xác định những báo cáo xanh giả do che giấu blocker hoặc đổi workflow.

### Vấn đề cốt lõi

Một cổng bảo mật không đạt **không có nghĩa lúc nào cũng có một lỗ hổng đã xác nhận**. Nó có thể nghĩa là:

- Công cụ không tạo đủ dữ liệu, nên **chưa thể kết luận**.
- Scanner chạy đúng và tìm thấy một vấn đề cần review hoặc đã xác nhận.
- Bản phát hành không cùng artifact với bản đã quét.
- Exception đã hết hiệu lực, sai phạm vi hoặc thiếu phê duyệt.
- CI đặt chính sách sai hoặc bị thay đổi ngoài quy trình.

Ngược lại, **mức độ khẩn cấp không làm một rủi ro biến mất**. Cần chọn cách khôi phục dịch vụ ít rủi ro tổng thể nhất, có quyết định đúng thẩm quyền và bằng chứng có thể kiểm toán.

## 1. Hồ sơ giả định: sự cố lúc gần thời điểm phát hành

### 1.1. Dịch vụ và phạm vi

Xét một doanh nghiệp giả định vận hành **Reports API** bằng Java/Spring Boot. Ứng dụng phục vụ báo cáo của nhiều tenant. Lỗi production hiện tại làm endpoint báo cáo trả 503 trong một phần yêu cầu; nhóm engineering đã chuẩn bị hotfix để giảm lỗi.

~~~text
Service: reports-api
Current production artifact: sha256:prod-old (source c410)
Emergency candidate artifact: sha256:hotfix-c411 (source c411)
Environment allowed for DAST: staging-test-ring
Illustrative API origin: https://reports.staging.example.test
Incident ticket: INC-2026-117 (giả định)
Release candidate: RC-411
Requesting owner: team-reports
Target: phục hồi API, không mở rộng quyền truy cập báo cáo
~~~

Địa chỉ thuộc vùng tên **example.test** được dùng làm ví dụ tài liệu, không phải một mục tiêu có thể tự ý quét. Các bước HTTP/ZAP trong bài chỉ được thực hiện trên **test ring thuộc quyền sở hữu hoặc được phê duyệt**, với tài khoản/dữ liệu giả.

### 1.2. Chính sách trước khi sự cố xảy ra

Doanh nghiệp đã quy định **release gate** trên main và môi trường production:

| Điều kiện | Yêu cầu ở đường phát hành chuẩn |
|---|---|
| Build/test | Build và unit/integration tests thành công trên source đã duyệt |
| Semgrep | Quét đúng commit/ruleset, report hợp lệ, xử lý blocker theo policy |
| CodeQL | Database/analysis hợp lệ, query pack được duyệt, không có blocker chưa xử lý |
| ZAP/DAST | Test đúng artifact trong staging; xác thực và coverage bắt buộc đạt |
| Findings | HIGH/CRITICAL đã xác minh được sửa hoặc xử lý theo policy; mức cấm ngoại lệ luôn chặn |
| Provenance | Artifact đang promote khớp artifact đã kiểm |
| Acceptance | Ngoại lệ có scope, thời hạn, người duyệt, mitigation và bằng chứng |
| Release controls | Protected environment, approvals, canary/rollback và audit |

**Đây là chính sách ví dụ cho bài học**, không phải chính sách mặc định của GitHub Actions, GitLab, CodeQL, Semgrep hay ZAP. Mỗi tổ chức phải định nghĩa severity thresholds, exception eligibility và quyền phê duyệt của mình.

### 1.3. Đường thời gian sự cố

| Thời điểm (giả định) | Sự kiện |
|---|---|
| 15:40 | Production tăng lỗi 503, on-call mở incident và thu thập metrics |
| 15:55 | Developer tìm được lỗi cấu hình timeout, tạo hotfix c411 |
| 16:05 | Build và unit tests đạt, RC-411 được tạo |
| 16:12 | Semgrep báo một dấu hiệu thiếu kiểm tra owner trong đường API |
| 16:16 | CodeQL không tạo được database vì job build extraction thất bại |
| 16:22 | ZAP trả 0 alerts nhưng không đăng nhập được vào API private |
| 16:25 | Quality gate trả **HOLD_EVIDENCE** và **HOLD_SECURITY/NEEDS_REVIEW** |
| 16:30 | Incident commander yêu cầu đánh giá phương án giảm thời gian gián đoạn |

Trong thực tế, các mốc có thể thay đổi và người liên quan không nhất thiết cùng có mặt. Tình huống minh họa cố ý có **nhiều lý do chặn độc lập**: sửa được lỗi CodeQL không tự làm Semgrep alert biến mất; xử lý Semgrep alert không tự chứng minh DAST đã authenticated.

### 1.4. Chi tiết phát hiện đang tranh luận

~~~text
SAST:
  Semgrep: "review authorization" tại ReportController
  CodeQL: ERROR before database analysis

DAST:
  ZAP process: completed, 0 alerts
  GET /api/me for MEMBER_B: 302 -> /login
  Verified private actor-route pairs: 0 / 12

Candidate:
  source SHA c411
  trusted build digest hotfix-c411
  deploy to staging: c411 (chưa verified đầy đủ)

Business pressure:
  API outages continue
  proposed change should only fix timeout/connection pool handling
~~~

Hai câu hỏi cần trả lời riêng:

1. **Có thể phát hành an toàn bản sửa giảm lỗi không?**
2. **Mức độ bảo đảm bảo mật hiện tại đã đủ cho quyết định đó chưa?**

Đáp án có thể là “chưa đủ nhưng có phương án cô lập/khẩn cấp được phê duyệt”, không tự động là “vượt gate và deploy mọi thay đổi”.

## 2. Phân loại đúng nguyên nhân cổng không đạt

### 2.1. Bốn nhóm kết quả quyết định

| Nhóm | Ý nghĩa | Ví dụ | Hướng xử lý đầu tiên |
|---|---|---|---|
| **HOLD_EVIDENCE** | Không có chứng cứ quét hợp lệ/đầy đủ | CodeQL extraction fail; ZAP auth 0/12 | Sửa điều kiện quét, rerun hoặc đánh giá đường thay thế có căn cứ |
| **HOLD_SECURITY** | Có rủi ro vượt chính sách hoặc thiếu quyết định risk review | Confirmed BOLA HIGH/CRITICAL; exception expired | Sửa, cô lập, hoặc xử lý theo risk policy có thẩm quyền |
| **HOLD_PROVENANCE** | Không chứng minh kiểm tra cùng bản cần phát hành | SAST c411, ZAP c409 | Ghép SHA/digest và kiểm lại |
| **HOLD_CONTROL** | CI/enforcement/approval không hợp lệ | Gate in HOLD nhưng job exit 0; người không có quyền approve | Khôi phục protected control và audit |

Nhãn này là **mô hình quyết định minh họa**. Một gate có thể đồng thời mang nhiều reason codes; **không được chọn một lý do dễ sửa nhất rồi bỏ qua các lý do còn lại**.

### 2.2. Phân biệt ba sự kiện thường bị gọi nhầm là “fail”

**Scanner infrastructure failure:** CodeQL không tạo database, không có SARIF mới. Không kết luận “CodeQL thấy 0 lỗ hổng”; phải xem đây là **không có dữ liệu phân tích**.

**Coverage/precondition failure:** ZAP không vào được private API. Dù có report với 0 alerts, không thể xác nhận owner authorization hay header trên endpoint private.

**Genuine finding or candidate:** Semgrep báo điểm thiếu guard. Đây có thể là false positive, cấu hình có lý do hoặc lỗi thật. **Triage với code path và policy** trước khi tuyên bố đã xác nhận, nhưng finding nghiêm trọng chưa xử lý có thể vẫn làm gate HOLD_REVIEW theo chính sách.

### 2.3. Decision tree đầu tiên

~~~mermaid
flowchart TD
    A[Emergency release requested] --> B{Incident/change khẩn được xác minh?}
    B -->|Không| C[Đi theo release path chuẩn]
    B -->|Có| D[Freeze candidate SHA và scope]
    D --> E{Gate inputs đầy đủ và cùng artifact?}
    E -->|Không| F[HOLD_EVIDENCE/PROVENANCE]
    E -->|Có| G{Finding vượt policy?}
    G -->|Không| H[Release chuẩn với monitor]
    G -->|Có hoặc chưa triage| I[HOLD_SECURITY/REVIEW]
    F --> J[Fix scanner, targeted safe verification, alternatives]
    I --> J
    J --> K{Có phương án an toàn hơn để phục hồi?}
    K -->|Có| L[Revert/flag/rollback/hotfix tối thiểu]
    K -->|Không| M[Authorized emergency risk decision]
    L --> N[Run required applicable checks]
    M --> N
    N --> O{Controls và approval theo policy đạt?}
    O -->|Không| P[Không promote; containment/escalation]
    O -->|Có| Q[Controlled canary + monitoring + follow-up]
~~~

Khi chính sách cấm release với loại rủi ro nhất định, **đường khẩn không thể tự ghi đè lệnh cấm**. Lựa chọn còn lại là containment, giảm scope, bản sửa khác hoặc quyết định ở cấp có thẩm quyền thay đổi chính sách chính thức—không phải chỉnh file gate cho xanh.

## 3. Xác minh yêu cầu khẩn cấp: áp lực không đồng nghĩa với quyền miễn kiểm tra

### 3.1. Một incident khẩn cần những thông tin nào?

Trước khi cân nhắc thay đổi quy trình release, người điều phối phải có:

- **Sự cố đã được xác minh:** triệu chứng, tác động người dùng, tỉ lệ lỗi, thời điểm bắt đầu, vùng ảnh hưởng.
- **Mức độ ưu tiên:** dựa trên incident policy; không phải vì “deadline marketing đã gần”.
- **Mục tiêu phục hồi:** service-level objective, khả năng khôi phục bằng config/feature flag hay phải deploy binary.
- **Rủi ro không hành động:** mức gián đoạn và tác động kinh doanh/kỹ thuật nếu trì hoãn bản vá.
- **Rủi ro khi hành động:** thay đổi security controls, exposure, dữ liệu, tenant boundary, deployment blast radius.
- **Các lựa chọn khác:** rollback, isolation, rate limiting, traffic shift, cấu hình lại, sửa từng phần.
- **Những điều chưa biết:** scanner failures, DAST blocked sessions, incomplete authorization tests.
- **Quyền ra quyết định:** incident commander, release owner, security/risk approver, owner của dịch vụ.

Nếu sự cố có thể được xử lý bằng một **feature flag có kiểm soát** hoặc một rollback đã được đánh giá an toàn, không cần tạo lý do để phát hành một candidate có nhiều điểm chưa kiểm.

### 3.2. Phân biệt hotfix tối thiểu với release gộp nhiều tính năng

Giả sử branch c411 có:

~~~text
Commit c411a: sửa timeout của report service
Commit c411b: thêm trường exportAll cho API
Commit c411c: thay đổi authorization logic
Commit c411d: nâng dependencies unrelated
~~~

Một “emergency release c411” như vậy **có phạm vi rộng hơn sự cố**. Trước khi đưa qua đường khẩn, nên tách commit sửa timeout có thể cherry-pick hoặc build **hotfix branch tối thiểu** từ bản production đã biết, rồi chạy đúng các phép kiểm áp dụng cho artifact mới.

Điều quan trọng là **đúng artifact mới được kiểm**. Cherry-pick tạo SHA/digest khác, nên không được tái sử dụng báo cáo SAST/DAST của c411 nếu mã/đường build không tương đương và không có bằng chứng được policy chấp nhận.

### 3.3. Khi nào được gọi là emergency?

Một bảng ví dụ:

| Tình huống | Có thể cần emergency change? | Lý do |
|---|---|---|
| Production 503 diện rộng, ảnh hưởng nghiệp vụ quan trọng | Có thể | Có incident thực, mục tiêu phục hồi cụ thể |
| Đang xảy ra khai thác lỗ hổng nghiêm trọng | Có thể | Cần containment/fix khẩn và phối hợp security |
| Bản release định kỳ sắp hết hạn sprint | Thường không | Áp lực tiến độ không phải incident |
| Customer demo chiều nay, muốn tắt scanner cho kịp | Thường không | Không thay đổi quyền risk acceptance |
| Một job CodeQL chậm 15 phút, đã có rollback an toàn | Chưa chắc | Ưu tiên sửa workflow, retry hoặc vận hành bản cũ |
| Chứng chỉ sắp hết hạn gây ngưng dịch vụ | Có thể | Xác minh tác động và cách thay đổi ít rủi ro nhất |

Đây là ví dụ mang tính đào tạo, không tự quyết incident severity của bất kỳ doanh nghiệp nào. Chỉ người có thẩm quyền theo quy trình mới xác lập trạng thái emergency.

### 3.4. Hai sai lầm đối lập

**Sai lầm A: “Dù production đang sập, gate đỏ thì tuyệt đối không được làm gì.”** Không đúng ở mức vận hành: còn nhiều hành động ngoài phát hành candidate như chuyển traffic, vô hiệu tính năng, rollback đã đánh giá, giảm tải, fix cấu hình. Quy trình khẩn cấp có thể là một cơ chế được thiết kế và phê duyệt từ trước.

**Sai lầm B: “Incident P1 thì bất cứ ai cũng được bỏ gate.”** Cũng không đúng: emergency không cấp mặc định quyền phê duyệt mọi rủi ro, đặc biệt khi vi phạm data isolation hoặc thay đổi authorization.

**Lựa chọn chuyên nghiệp:** giảm rủi ro tổng thể, giữ evidence, giới hạn thay đổi và yêu cầu đúng người quyết định.

## 4. Triage trong thời gian ngắn mà không đánh đổi bằng chứng

### 4.1. Giai đoạn đầu: tập hợp đúng người và khóa hiện trạng

Khi gate thất bại, incident commander không nên yêu cầu developer trực tiếp đổi policy. Thay vào đó:

1. **Ghi nhận incident/change ID**, cấp độ tác động, ứng dụng và môi trường.
2. **Freeze source SHA, artifact digest, ruleset, scanner versions, policy revision** của candidate đang xét.
3. Gắn ba nhánh phân tích song song: **ứng dụng/hotfix**, **SAST findings/scan-health**, **DAST auth/coverage**.
4. Đặt tiêu chí stop, rollback và mức quyền trong test ring trước khi rerun scanner.
5. Thu ý kiến từ security và service owner về **tính cần thiết, mức rủi ro và lựa chọn an toàn hơn**.
6. Không tự thay đổi các approval, exception hoặc dấu mốc scan để làm kết quả tốt lên.

### 4.2. Ma trận bằng chứng ở thời điểm 16:30

| Hạng mục | Dữ liệu hiện có | Kết luận hợp lệ | Chưa biết |
|---|---|---|---|
| Production impact | 503 tăng từ 15:40 | Có incident cần điều tra/phục hồi | Hotfix đã loại đúng root cause chưa? |
| Candidate | Source c411, digest hotfix-c411 | Có artifact xác định | Đã tương thích staging/prod config? |
| Unit tests | PASS | Các unit assertions đã chạy | Có đủ regression/security tests? |
| Semgrep | Một alert về owner guard | Có nghi vấn cần review | True positive? thuộc diff hotfix? |
| CodeQL | Database build ERROR | **Không có kết quả CodeQL hợp lệ** | Rủi ro mà CodeQL có thể thấy? |
| ZAP | 0 alerts, 0/12 private coverage | **Chưa kiểm được private API** | Có lỗ hổng authz/runtime? |
| Risk acceptance | Chưa có approval hợp lệ cho candidate | Không được tự coi có exception | Case có đủ điều kiện không? |
| Release gate | HOLD | Không đủ căn cứ promote chuẩn | Có thể dùng đường khẩn được duyệt? |

**Một câu tóm tắt chính xác:** “Sự cố production đã được ghi nhận; hotfix candidate cần đánh giá thêm. Có một cảnh báo SAST chưa triage, CodeQL không hoàn thành và DAST chưa kiểm được private API. Chưa có bằng chứng cho phép tuyên bố c411 đạt security gate.”

### 4.3. Hỏi đúng câu trước khi chạm vào pipeline

**Engineering:** Code diff hotfix chỉ sửa timeout hay chạm authentication/authorization, deserialization, SQL, file, secrets? Có thể revert hoặc giới hạn tính năng?

**Security:** Semgrep alert liên quan đường code nào? Confirmed, false positive hay inconclusive? Có cần code review gấp kết hợp test quyền?

**Platform:** CodeQL lỗi do runner, JDK, dependency, path extraction hay query suite? Có database/cache hợp lệ đúng SHA để rerun? Có thể tạo report mới theo policy mà không thay đổi source?

**Test/DAST:** ZAP login sai flow, session hết hạn, redirect tới IdP ngoài scope, thiếu fixture hay deployment sai? Cần kiểm GET /api/me, positive control A GET RPT-A và negative control B GET RPT-A trên đúng c411.

**Incident commander:** Tác động thực tế của chậm thêm một bước xác minh là gì? Có phương án giảm lỗi 503 không cần binary mới không?

### 4.4. Tránh “cách xử lý” bằng xóa bằng chứng

Những thao tác sau không phải triage hợp lệ:

- Xóa CodeQL job khỏi required checks vì “không có thời gian”.
- Đổi ZAP authenticated coverage thành PASS khi chỉ thấy login.
- Disable Semgrep rule mà không có review rồi coi finding đã sửa.
- Thay source SHA trong report cho bằng SHA candidate.
- Thêm wildcard ignore cho mọi HIGH/CRITICAL trong repo.
- Tạo exception không expiry hoặc tự ký approval thay risk owner.
- Dùng account admin cho DAST để mọi request trả 200 và gọi authorization coverage đầy đủ.

Nếu phải dùng emergency workflow, sự thiếu hụt bằng chứng phải **hiện trong hồ sơ risk decision**, không biến mất khỏi lịch sử.

## 5. Quy trình xác minh SAST khi thời gian hạn chế

### 5.1. Semgrep finding: xác định code path và tính liên quan

Giả sử Semgrep chỉ vào controller:

~~~java
// Ví dụ đáng nghi: lấy ID từ request rồi truy cập repository.
@GetMapping("/api/reports/{id}")
public ReportDto get(@PathVariable String id) {
    Report report = repository.findById(id)
        .orElseThrow(NotFoundException::new);
    return mapper.toDto(report);
}
~~~

Đây là **snippet chưa đầy đủ**: ứng dụng có thể kiểm quyền trong interceptor, method security hoặc repository filter; cũng có thể thiếu hoàn toàn owner/tenant guard. **Không kết luận BOLA chỉ từ đoạn này**. Người review cần xác định:

- Principal lấy từ đâu, có được xác minh không?
- Object/tenant ownership và sharing policy là gì?
- Có guard nằm trước data access/response hay có logic ở service/database không?
- Endpoint nằm trong filter chain nào, có default-deny không?
- Cấu hình của hotfix c411 có chạm đường này hay kế thừa vấn đề c410?
- Kết quả integration test cùng user/fixture/build thể hiện điều gì?

### 5.2. Nhận diện ba kết quả triage

| Triage | Bằng chứng điển hình | Việc cần làm |
|---|---|---|
| **FALSE_POSITIVE** | Guard thực sự áp với mọi path, review + test đúng build | Có thể xử lý alert theo policy, lưu reviewer/evidence |
| **CONFIRMED** | Người khác có thể đọc object trái policy trong fixture hợp lệ | Chặn/sửa/cô lập theo severity và risk policy |
| **INCONCLUSIVE/NEEDS_REVIEW** | Không đủ code context/DAST auth/fixtures | Không tự đổi thành false positive; giữ HOLD_REVIEW tùy policy |

Nếu alert xuất hiện ở c411 nhưng không có ở c410, cần so **rule profile, source scope, scanner version và code diff** trước khi gọi “new vulnerability”. Cùng một code path có thể được rule mới phát hiện. Tuy nhiên, một issue cũ chưa xử lý vẫn quan trọng đối với production.

### 5.3. CodeQL không hoàn thành: sửa scan-health, đừng gọi 0 findings

Một ví dụ pipeline:

~~~text
CODEQL_DB_CREATE=FAILED
CODEQL_ANALYZE=NOT_RUN
SARIF_ARTIFACT=NONE
EXIT_STATUS=NONZERO
REQUIRED_CHECK=HOLD_EVIDENCE
~~~

Kế hoạch khắc phục:

1. Xem **lỗi chính xác của command** và runner, xác minh JDK/build tool.
2. Kiểm SHA/source checkout và scope ngôn ngữ cần phân tích.
3. Nếu có database hợp lệ cho **cùng artifact**, dùng nó theo policy về reproducibility; không tái sử dụng report c409 cho c411.
4. Rerun extraction/analysis với query suite đã duyệt; lưu exit, logs, SARIF và metadata.
5. Nếu không thể chạy, ghi **CODEQL_UNAVAILABLE** trong hồ sơ quyết định khẩn. Một đợt manual review/targeted SAST có thể giảm rủi ro nhưng **không được gắn nhãn tương đương CodeQL đầy đủ** nếu coverage khác.

### 5.4. Lựa chọn kiểm chứng thay thế có giới hạn

Khi CodeQL vẫn không sẵn sàng, có thể làm:

- Review **changed files và các direct callers/callees**, đặc biệt auth, serialization, file, SQL, secrets.
- Chạy Semgrep ruleset đã duyệt trên **đúng c411**, kiểm toàn bộ source expected/inspected.
- Chạy unit/integration security regression tests có assertion rõ.
- Kiểm dependency delta và secrets exposure nếu commit liên quan.
- Đọc kết quả SAST gần nhất của c410 **để hiểu baseline**, không dùng làm chứng minh c411 đã được quét.

Tất cả là **compensating evidence**, không phải giấy phép tự động bỏ required scan. Chấp nhận đủ hay chưa phải là quyết định của **policy owner** trong đường khẩn hợp lệ, ghi rõ phần chưa kiểm được.

## 6. Xác minh DAST khi OWASP ZAP không đăng nhập được

### 6.1. Tại sao 0 alerts không đủ?

ZAP có thể hoàn thành một phiên baseline/passive scan nhưng **không truy cập được endpoint cần xác minh**. Trong case c411:

~~~http
GET /api/me HTTP/1.1
Host: reports.staging.example.test
Cookie: sid=<REDACTED_TEST_SESSION>
Accept: application/json
~~~

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Đây là tín hiệu **authentication không đạt** đối với một private API, không phải evidence cho rằng ứng dụng an toàn. Nếu các requests tiếp theo chỉ thấy trang login, việc “0 alert” chỉ mô tả điều scanner đã quan sát được trong phạm vi hẹp.

### 6.2. Preflight cần đạt trước khi tính DAST coverage

Giả sử test ring có ba người dùng giả:

~~~text
MEMBER_A — tenant T1, owns RPT-A
MEMBER_B — tenant T1, owns RPT-B
MEMBER_C — tenant T2, owns RPT-C
~~~

Kiểm tra theo thứ tự:

| Bước | Identity | Operation | Kỳ vọng |
|---|---|---|---|
| 1 | A | GET /api/me | Principal A, tenant T1 |
| 2 | A | GET /api/reports/RPT-A | 200 JSON, owner A |
| 3 | B | GET /api/me | Principal B, tenant T1 |
| 4 | B | GET /api/reports/RPT-B | 200 JSON, owner B |
| 5 | B | GET /api/reports/RPT-A | Không tiết lộ data A |
| 6 | C | GET /api/me | Principal C, tenant T2 |
| 7 | C | GET /api/reports/RPT-A | Không tiết lộ data T1 |

Nếu B GET RPT-A trả 401 vì B đã logout, **không tính là negative authorization PASS**. Nếu 403 là do WAF hoặc CSRF tại gateway trước service, cần xác nhận business guard bằng test hợp lệ khác. **200 HTML của login shell cũng không chứng minh API đã chạy**.

### 6.3. Những nguyên nhân DAST bị chặn và điều chỉnh đúng

| Triệu chứng | Khả năng | Cách điều tra không phá hoại |
|---|---|---|
| GET /api/me → 302 login | Session cookie chưa được gửi hoặc hết hạn | Kiểm ZAP Context, auth helper, cookie scope, session verification |
| 200 HTML ở /api/reports | Redirect được follow hoặc SPA fallback | Kiểm final URL, Content-Type, response schema |
| 401 liên tục trong scan dài | Token expiry/refresh không chạy | Cấu hình reauth test user, verify sau mỗi batch |
| 403 trước service | CSRF/WAF/gateway | Kiểm tầng trả lỗi, request hợp lệ và allowed methods |
| 404 với RPT-A | Fixture thiếu hoặc staging cũ | Xác minh fixture và deployed SHA |
| Không thấy request JSON | Browser crawler chỉ thấy shell SPA | Guided browser/API test harness qua ZAP proxy |
| 429/503 tăng | Scanner gửi quá nhanh hoặc target đang quá tải | Dừng theo budget, giảm tải sau approval |
| Request sang IdP bên ngoài | Redirect ngoài scope | Dừng, chỉnh allowlist; không tự quét IdP |

Một **active scan** không phải giải pháp cho thiếu authentication hoặc fixture. Bật active payloads trên shared staging có thể làm tăng tác động sự cố, đụng dữ liệu hoặc gây false negatives mới.

### 6.4. Phép kiểm có giá trị trong tình huống nóng

Nếu thời gian hạn chế, ưu tiên các assertion có tính quyết định đối với **vùng code thay đổi và rủi ro đã nêu**:

1. Đúng artifact c411 đang chạy trên test ring.
2. Các actor được xác minh bằng positive controls.
3. RPT-A/RPT-B có owner/tenant đúng fixture.
4. Nếu Semgrep nghi ngờ owner guard, chạy ca B→A và C→A **không tiết lộ dữ liệu**.
5. Tập endpoint được test khớp required subset được risk reviewer duyệt.
6. ZAP/passive findings được lưu, kèm **coverage đã đạt và coverage chưa đạt**.

Targeted verification như trên **có thể bổ sung bằng chứng quan trọng**. Tuy vậy, nó không tự thay thế mọi required DAST checks; khi chưa đạt coverage chuẩn phải ghi phần bị thiếu trong quyết định khẩn, có owner và hạn khắc phục.

### 6.5. DAST safety trong lúc production có incident

Không nên chỉ vì production lỗi 503 mà chuyển scanner sang production để tìm route/dữ liệu phong phú hơn. Môi trường đang gặp sự cố thường dễ tổn thương trước lưu lượng phụ. Ưu tiên:

- Test ring cô lập, dữ liệu giả và quyền đúng mức.
- Đọc source + integration test khi DAST không thể thực hiện an toàn.
- Traffic budget và stop condition được service owner phê duyệt.
- Không dùng request mutation/export/email để chứng minh route accessibility trên shared staging.
- Nếu cần kiểm trên production, chỉ thực hiện **health/telemetry hoặc phép kiểm cực hạn chế** đã được phê duyệt như vận hành bình thường, không tự ý active scan.

## 7. So sánh các phương án trước khi đề nghị vượt đường phát hành chuẩn

### 7.1. Nguyên tắc lựa chọn

Mục tiêu không phải “deploy bằng mọi giá” mà là **giảm tổng thiệt hại và exposure trong giới hạn chấp nhận rủi ro**. Khi chọn phương án, đánh giá đồng thời:

- Tác động sự cố nếu **không thay đổi**.
- Rủi ro bảo mật và regression khi **triển khai candidate**.
- Bề mặt thay đổi và số component/tenants bị ảnh hưởng.
- Khả năng **tự động đảo ngược** và độ tin cậy của rollback.
- Mức evidence có thể thu trong điều kiện hiện tại.
- Thời hạn và thẩm quyền cho một quyết định risk acceptance nếu cần.

### 7.2. Bảng phương án

| Phương án | Khi phù hợp | Điều phải xác minh | Điểm yếu |
|---|---|---|---|
| **Giữ bản hiện tại và giảm tải** | Sự cố có thể giảm bằng traffic shaping/config | SLO/error rates, không mở rộng quyền | Có thể chưa giải quyết root cause |
| **Feature flag tắt tính năng gây lỗi** | Flag có sẵn, đã test và ít side effects | Target flags, tenant scope, monitor | Có thể giảm chức năng |
| **Rollback có kiểm soát** | Bản trước an toàn hơn và tương thích data/schema | Migration, authorization posture, data integrity | Rollback có thể phục hồi lỗ hổng cũ |
| **Hotfix tối thiểu từ bản production** | Chỉ cần sửa một đường code/config | Diff nhỏ, regression tests, artifact SHA | Vẫn cần security evidence cho artifact mới |
| **Fix blocker trước khi deploy** | Finding liên quan trực tiếp hoặc rủi ro nghiêm trọng | Verified positive/negative controls | Có thể kéo dài incident |
| **Cô lập route/tenant/feature** | Có thể giảm exposure mà không deploy toàn bộ | Proxy/router/feature policy và thử nghiệm | Mitigation có thể không bao phủ mọi path |
| **Emergency change được phê duyệt** | Incident đã xác minh, lựa chọn ít rủi ro hơn không đủ | Policy eligibility, bounded approval, monitor/rollback | Có residual risk và debt kiểm thử |
| **Dừng phát hành, chuyển hướng incident** | Rủi ro không được ngoại lệ hoặc thiếu kiểm soát tối thiểu | Escalation/containment | Thời gian gián đoạn tăng |

Không có một thứ tự cứng cho mọi incident, nhưng **ưu tiên phương án ít thay đổi và có thể kiểm chứng hơn** thường giúp giảm blast radius.

### 7.3. Ví dụ thay vì phát hành c411 đầy đủ

Giả sử điều tra cho thấy lỗi 503 do cấu hình timeout đã thay đổi tại release trước. Nếu có thể khôi phục cấu hình ở một đường vận hành được kiểm soát mà không cần thay binary, nhóm có thể:

1. Xác nhận **giá trị cấu hình trước/sau** và mốc gây lỗi.
2. Test trong môi trường tương đương, kiểm timeout/connection usage.
3. Được incident/release owner phê duyệt thay đổi nhỏ.
4. Rollout từng nhóm và quan sát 5xx/latency/errors.
5. Giữ c411 đang HOLD để triage bảo mật thay vì dùng nó làm hotfix production.

Đây là **một phương án giả định**, không đảm bảo an toàn cho mọi loại cấu hình. Các thay đổi runtime vẫn cần change control và rollback plan.

### 7.4. Ví dụ cô lập route có BOLA

Nếu review xác nhận endpoint report detail có BOLA nhưng hotfix cần triển khai cho timeout ở một worker khác:

- Cân nhắc **tách release** để không mang thay đổi authorization mới vào cùng hotfix.
- Nếu route detail bị rủi ro, có thể **tạm vô hiệu hóa hoặc giới hạn quyền truy cập** qua một control đã được kiểm chứng, thay vì triển khai một endpoint chưa an toàn.
- Tránh một WAF rule chung gây chặn nhầm tất cả private API hoặc **nhầm một response 403 tại WAF với owner guard đã sửa**.
- Cần kiểm **mọi đường truy cập tương đương** (API, batch, alternate route, service-to-service) trong scope, nếu không mitigation có thể bị bypass bởi đường khác.

Một compensating control tốt phải có **owner, cấu hình, kiểm thử, monitoring, expiry và điều kiện thu hồi**. Không chỉ ghi “WAF enabled” là đủ.

### 7.5. Rollback không được mặc định là an toàn

Khi bản c410 có lỗi 503 hoặc chứa một lỗ hổng đã sửa ở c411, rollback có thể:

- Tái mở lỗ hổng cũ.
- Gặp schema migration không tương thích.
- Làm mất dữ liệu hoặc làm sai trạng thái giao dịch.
- Làm dồn traffic vào một vùng đang yếu.

Do đó rollback cũng cần **đánh giá thay đổi, dữ liệu và security posture**, không phải nút thoát khỏi mọi câu hỏi bảo mật.

## 8. Emergency release / break-glass không phải tắt cổng

### 8.1. Hai thứ cần phân biệt

**Emergency change path** là quy trình vận hành cho thay đổi khẩn: người có quyền, phạm vi, kiểm tra tối thiểu, approval, triển khai và hậu kiểm.

**Security exception/risk acceptance** là quyết định chấp nhận **rủi ro cụ thể** trong một phạm vi và thời hạn xác định. Một emergency change có thể cần nhiều risk decisions, nhưng **được phép mở emergency path không tự chứng minh mọi security exception đã được duyệt**.

Ví dụ, incident commander có thể xác nhận đây là incident P1 nhưng **không được phép tự phê duyệt ngoại lệ CRITICAL** nếu policy đòi independent security executive. Các quyền cần được phân biệt.

### 8.2. Điều kiện tối thiểu cho đường khẩn hợp lệ

Một đường phát hành khẩn được thiết kế trước nên có:

1. **Incident ID hợp lệ**, tác động và lý do không dùng đường chuẩn.
2. **Release candidate immutable** gắn source SHA/digest và danh sách thay đổi.
3. **Evidence của những kiểm tra đã thực hiện và đã thiếu**, không báo giả PASS.
4. **Risk review** từng finding/scan gap có owner và severity tương ứng.
5. **Điều kiện không được miễn** theo policy (ví dụ loại lỗi cực nghiêm trọng).
6. **Independent approvals** của người có thẩm quyền, hai-person control khi quy trình yêu cầu.
7. **Scope giới hạn**: đúng environment, component/route/tenant/traffic portion và thời hạn.
8. **Compensating controls đã xác minh**, telemetry/canary/kill switch/rollback nếu khả thi.
9. **Thời hạn xử lý nợ bảo mật**, rerun full scans sau incident, báo cáo postmortem.
10. **Audit không thể tự ý sửa**: ai quyết, khi nào, vì sao, đã deploy artifact nào.

Nếu thiếu điều kiện không thể bỏ qua theo policy, kết quả là **không được promote qua đường khẩn đó**. Không đặt thời gian hết hạn dài vô hạn chỉ vì incident khó xử lý.

### 8.3. Phê duyệt phải xác minh cả người lẫn ngữ cảnh

Trong phòng lab có thể giả định ma trận:

| Vai trò | Quyền hạn hợp lý | Không nên tự làm |
|---|---|---|
| **Incident commander** | Xác nhận incident priority, điều phối options và decision meeting | Tự ký mọi security acceptance |
| **Engineering lead/service owner** | Xác nhận diff, test, service impact, rollback | Sửa kết quả scanner để qua gate |
| **Security reviewer** | Triage findings, đánh giá compensating evidence | Tự tuyên bố một vấn đề chưa kiểm là đã sửa |
| **Authorized risk approver** | Chấp nhận rủi ro theo policy được phân quyền | Chấp nhận loại rủi ro bị policy cấm |
| **SRE/release owner** | Thực thi controlled promotion, canary, monitor, rollback | Deploy artifact khác artifact được duyệt |
| **Audit/change manager** | Lưu event, decision, lịch review và hậu kiểm | Xóa sự kiện HOLD cũ để báo cáo xanh |

Đây là **RACI ví dụ**, không giả định tổ chức nào cũng có đúng sáu chức danh. Trong team nhỏ, người có thể mang nhiều vai trò nhưng **separation of duties theo policy phải được duy trì**.

### 8.4. Quy trình phê duyệt có kiểm soát

~~~mermaid
flowchart TD
    A[Incident confirmed] --> B[Freeze release candidate and test evidence]
    B --> C{Lower-risk recovery option available?}
    C -->|Có| D[Use contained/standard recovery]
    C -->|Không| E[Document residual risks and unverified checks]
    E --> F{Eligible under emergency policy?}
    F -->|Không| G[Keep standard gate HOLD; contain and escalate]
    F -->|Có| H[Independent authorized risk + release reviews]
    H --> I{Required approvals complete?}
    I -->|Không| G
    I -->|Có| J[Time-limited emergency authorization]
    J --> K[Trusted controller verifies artifact, scope, conditions]
    K --> L{All non-waivable controls satisfied?}
    L -->|Không| G
    L -->|Có| M[Canary / staged rollout]
    M --> N[Monitor health and security guardrails]
    N --> O{Stop or rollback condition met?}
    O -->|Có| P[Contain/revert and incident escalation]
    O -->|Không| Q[Finish authorized rollout]
    P --> R[Full scans, fix gaps, retrospective]
    Q --> R
~~~

**Không sửa giá trị HOLD cũ thành PASS.** Hồ sơ cần phân biệt: **standard security gate = HOLD**, **emergency authorization = APPROVED/REJECTED**, **final promotion = CONDITIONAL_RELEASE hoặc DENIED**. Nhờ vậy auditor thấy rõ rủi ro nào đã được chấp nhận tạm thời và kiểm tra nào còn nợ.

### 8.5. Một quyết định có thể kiểm toán

~~~yaml
# Hồ sơ quyết định giả lập; không phải YAML cấu hình scanner/native CI.
decision_id: "EMG-2026-117-01"
incident_id: "INC-2026-117"
candidate:
  repository: reports-api
  source_sha: "c411"
  artifact_digest: "sha256:hotfix-c411"
  target_environment: "production"
requested_change:
  purpose: "Khắc phục 503 do timeout"
  allowed_components: ["reports-timeout-handling"]
standard_gate:
  result: "HOLD"
  reasons:
    - "CODEQL_ANALYSIS_INCOMPLETE"
    - "ZAP_AUTHENTICATED_COVERAGE_0_OF_12"
    - "SEMGREP_AUTHORIZATION_FINDING_NEEDS_REVIEW"
residual_risk:
  status: "PENDING_RISK_REVIEW"
  affected_routes: ["/api/reports/{id}"]
  mitigation: "REQUIRES_VALIDATION"
authorization:
  incident_confirmed_by: "INCIDENT_COMMANDER_ROLE"
  risk_approved_by: null
  release_approved_by: null
  expires_at: "2026-12-08T23:59:59+07:00"
deployment:
  allowed: false
  rollout: "canary"
  rollback_plan_ref: "restricted-plan/INC-2026-117"
follow_up:
  owner: "team-reports"
  rerun_full_sast_dast_required: true
  due_at: "2026-12-09T12:00:00+07:00"
~~~

Với những trường **PENDING**, null approvers và allowed=false, quyết định là **không cho phép phát hành**. Đây là mẫu minh họa **hồ sơ cần hoàn thiện**, không phải bản đã approved. Không thể chỉ đổi allowed thành true trong file do developer sở hữu; hệ thống tin cậy phải xác minh approval/conditions từ nguồn được bảo vệ.

### 8.6. Scope càng hẹp càng dễ bảo vệ

Một emergency authorization tốt xác định rõ:

~~~text
Specific candidate SHA and immutable digest
Production region/cluster or canary cohort approved
Approved set of changed components
Known findings, scan gaps and their risk levels
Maximum traffic share during first rollout
Monitoring owners and stop thresholds
Short expiry/review time
Post-release full verification deadline
Explicit prohibition on broader reuse
~~~

Không cấp một “emergency exception” cho toàn bộ repository, mọi branch, mọi scanner, mọi release. Khi candidate thay đổi từ c411 sang c412, **cần đánh giá lại scope và evidence**; approval c411 không tự áp cho c412.

### 8.7. Emergency approval khác sửa branch protection vĩnh viễn

Một đường thực thi phù hợp có thể dùng:

- **Protected environment** có reviewer khẩn cấp được phân quyền và audit.
- **Separate emergency-release workflow** chạy từ code/runner đáng tin, không thực thi policy do PR chưa tin cậy cung cấp.
- **Release attestation** chứa decision ID, đúng SHA/digest, người duyệt, hạn, scope và test debt.
- **Release controller** cho promotion theo một trạng thái có điều kiện đã được phê duyệt, đồng thời giữ check chuẩn HOLD trong lịch sử.
- **Automatic expiry và revoke** khả năng cấp quyền khẩn sau sự kiện.

Không chọn cách vô hiệu branch protection mặc định hoặc trực tiếp force-push để “nhanh hơn”, vì sẽ làm mờ toàn bộ kiểm soát tương lai. Quy trình khẩn phải được **thiết kế và test khi chưa có incident**, thay vì viết vội script bỏ qua scanner ngay trong sự cố.

### 8.8. Những dấu hiệu phải bác đề nghị emergency

Một số tín hiệu không tương thích với việc chấp nhận rủi ro có trách nhiệm:

- Không có incident thực hoặc bằng chứng về tác động cần phục hồi.
- Candidate không có SHA/digest cố định hoặc chứa thay đổi không liên quan chưa review.
- Không xác định được chủ sở hữu hệ thống và người có quyền phê duyệt.
- Loại lỗ hổng **được policy xác định không thể ngoại lệ**.
- Không có cách giới hạn blast radius, giám sát hoặc canary/rollback phù hợp cho loại thay đổi đó.
- Compensating control chỉ là giả định, chưa kiểm.
- Kế hoạch sau phát hành không có owner hoặc deadline.
- Đường khẩn tạo khả năng để người gửi PR tùy ý vượt tất cả required checks.

Khi đó phải tiếp tục containment, mở escalation và tìm phương án khác thay vì tự định nghĩa lại “PASS”.

## 9. Mô hình hóa điều kiện ra quyết định trong CI/CD

### 9.1. Cấu trúc ba quyết định tách rời

Một hệ thống release quản lý được khủng hoảng nên phân tách:

~~~text
STANDARD_GATE:
  PASS | HOLD_EVIDENCE | HOLD_SECURITY | HOLD_PROVENANCE | HOLD_CONTROL

EMERGENCY_AUTHORIZATION:
  NOT_REQUESTED | PENDING | REJECTED | APPROVED_BOUNDED | REVOKED

RELEASE_CONTROLLER:
  DENIED | STANDARD_RELEASE | EMERGENCY_CONDITIONAL_RELEASE
~~~

Khi standard gate HOLD và emergency approval còn PENDING, kết quả release **DENIED**. Chỉ khi emergency policy thực sự cho phép, có approvals hợp lệ và các **non-waivable controls** đạt thì controller mới phát **EMERGENCY_CONDITIONAL_RELEASE**. Không ép hệ thống báo STANDARD_GATE=PASS.

### 9.2. Input cho evaluator — bản rút gọn

~~~json
{
  "incident": {
    "id": "INC-2026-117",
    "severity": "SEV1",
    "confirmed": true
  },
  "candidate": {
    "source_sha": "c411",
    "artifact_digest": "sha256:hotfix-c411",
    "target_environment": "production"
  },
  "standard_gate": {
    "decision": "HOLD",
    "scan_gaps": [
      "CODEQL_ANALYSIS_INCOMPLETE",
      "ZAP_AUTHENTICATED_COVERAGE_0_OF_12"
    ],
    "security_review": "NEEDS_REVIEW"
  },
  "emergency": {
    "requested": true,
    "policy_eligible": false,
    "authorized_risk_decision": false,
    "authorized_release_decision": false,
    "expiry": "2026-12-08T23:59:59+07:00"
  },
  "release_controller": {
    "candidate_digest_verified": true,
    "mitigations_verified": false,
    "monitoring_and_rollback_ready": false
  }
}
~~~

**Kỳ vọng:** DENIED. Đây là dữ liệu giả cho bài tập, **không phải schema native** của Semgrep, CodeQL, ZAP hay một CI provider. Trong thực tế, các cờ approval phải do **nguồn tin cậy** cung cấp, không được do người gửi PR tự chỉnh trong JSON.

### 9.3. Pseudocode fail-closed

~~~python
# Pseudocode mang tính giáo dục, KHÔNG phải production gate.
def decide_release(event, trusted_policy):
    if not trusted_policy.validate_schema_and_provenance(event):
        return "DENIED", "INVALID_EVIDENCE"

    if not trusted_policy.immutable_artifact_matches(event):
        return "DENIED", "ARTIFACT_MISMATCH"

    if trusted_policy.has_non_waivable_violation(event):
        return "DENIED", "NON_WAIVABLE_SECURITY_BLOCKER"

    if event.standard_gate == "PASS":
        if trusted_policy.normal_release_controls_ready(event):
            return "STANDARD_RELEASE", "ALL_REQUIRED_CHECKS_PASS"
        return "DENIED", "RELEASE_CONTROLS_MISSING"

    if not trusted_policy.valid_confirmed_emergency(event):
        return "DENIED", "NO_VALID_EMERGENCY"

    if not trusted_policy.independent_approvals_valid(event):
        return "DENIED", "MISSING_OR_EXPIRED_APPROVALS"

    if not trusted_policy.all_relevant_gaps_reviewed(event):
        return "DENIED", "UNREVIEWED_SCAN_GAP_OR_FINDING"

    if not trusted_policy.mitigations_and_rollout_ready(event):
        return "DENIED", "SAFETY_CONTROLS_NOT_READY"

    return "EMERGENCY_CONDITIONAL_RELEASE", "AUDITED_BOUNDED_EXCEPTION"
~~~

Ví dụ trên **không phải script chạy được một mình**: các phương thức trusted_policy cố ý là giao diện để team triển khai bằng policy engine và nguồn dữ liệu đã xác thực. Nó minh họa **thứ tự phán quyết**, không cung cấp một lối tắt để vượt checks.

### 9.4. Một workflow CI mô hình để thảo luận

~~~yaml
# BẢN ĐỒ JOB KHÁI NIỆM, KHÔNG COPY THÀNH NATIVE CI YAML.
workflow: emergency-reports-release
trusted_source: protected_release_ref
jobs:
  - id: build_and_provenance
    emits: [source_sha, immutable_digest, build_tests]

  - id: static_security_checks
    needs: [build_and_provenance]
    runs: [semgrep, codeql]
    emits: [tool_health, canonical_findings]

  - id: staging_deploy
    needs: [build_and_provenance]
    target: authorized_test_ring

  - id: safe_dast_verification
    needs: [staging_deploy]
    runs: [zap_passive, api_authz_assertions]
    emits: [auth_health, actor_route_coverage, alerts]

  - id: standard_gate
    needs: [static_security_checks, safe_dast_verification]
    emits: [standard_decision, reasons]

  - id: authorized_emergency_review
    needs: [standard_gate]
    access: protected_approvers
    emits: [risk_decision, release_decision, expiry]

  - id: immutable_release_controller
    needs: [authorized_emergency_review]
    requires: [artifact_match, policy_eligibility, mitigations, rollout_plan]
    emits: [DENIED_or_CONDITIONAL_RELEASE]

  - id: canary_monitor
    needs: [immutable_release_controller]
    requires: [approved_deployment_only]

  - id: follow_up_and_cleanup
    runs_even_when_failed: true
    emits: [test_cleanup, evidence, post_release_tasks]
~~~

Trong một hệ thống thật, cần đảm bảo **standard_gate thất bại không bị workflow dependency engine bỏ qua khiến emergency_review không chạy được một cách an toàn**. Có thể cho một trusted controller nhận kết quả HOLD qua **result artifact** với job trạng thái chính xác và điều kiện riêng; vẫn phải enforce DENIED khi thiếu approval. Cách cấu hình cụ thể phụ thuộc CI provider và phải qua security review.

### 9.5. Giữ nguồn tin cậy và kết quả chi tiết

Hồ sơ tối thiểu cho mỗi thử nghiệm release:

~~~text
incident_id
source_sha / build_digest / target_environment
tool_versions / rule_profiles / scan_status
CodeQL extraction outcome
ZAP auth health and route/actor coverage
canonical findings and triage states
waivable vs non-waivable policy decisions
authorized risk/release approvers and expiry
rollout/rollback plan and monitoring ownership
final release-controller decision
post-release verification and deadline
~~~

Người nhận báo cáo cần thấy **bằng chứng có gì, thiếu gì và quyết định được phép theo quy tắc nào**. Một log “force deploy by admin” không đủ để chứng minh risk acceptance và phạm vi quyết định.

## 10. Diễn biến quyết định: ba nhánh khả thi cho cùng một incident

### 10.1. Nhánh A — Khôi phục scanner nhanh, phát hành theo đường chuẩn

Giả sử tại 16:40, platform team sửa được JDK/build extraction của CodeQL, và test team sửa ZAP auth helper. Tất cả chạy trên **đúng artifact c411**:

~~~text
Semgrep:
  complete, correct sources, one candidate -> reviewed
CodeQL:
  database/extraction COMPLETE, analysis COMPLETE
  query suite/version correct
ZAP:
  authenticated principal A/B/C verified
  12/12 required actor-route pairs verified
  no blocking finding after triage
Provenance:
  scanned source c411 == staged source c411
~~~

Nếu Semgrep candidate được đánh **false positive có bằng chứng** hoặc được sửa, không có blocker khác và standard gate đạt, nhóm có thể phát hành qua **đường chuẩn**, dù incident gấp. **Không dùng emergency path khi standard path đã đủ bằng chứng.**

Điểm đánh giá quan trọng: **sửa scanner không phải sửa lỗ hổng**. Chỉ khi các findings được triage và các test cần thiết đạt thì gate mới có cơ sở PASS.

### 10.2. Nhánh B — Thay đổi tối thiểu, phê duyệt conditional release

Giả sử CodeQL vẫn lỗi vì runner, ZAP generic workflow chưa login được, nhưng incident 503 tiếp tục ảnh hưởng lớn. Nhóm:

1. Tách bản sửa timeout thành **c411-hotfix-min**, loại các commit export/authorization không liên quan.
2. Xác minh source diff: không sửa auth, tenancy, controller routing, crypto, secret handling hoặc DB schema.
3. Chạy **Semgrep đầy đủ với ruleset được duyệt** trên đúng c411-hotfix-min; triage alert owner guard bằng source review, tìm thấy **guard service đang được áp** và test dương/âm độc lập đạt trên đúng artifact. Đánh finding **FALSE_POSITIVE** chỉ khi evidence đủ; nếu không thì vẫn NEEDS_REVIEW.
4. Tạo test ring với A/B/C fixture, chạy một **API authorization harness được phê duyệt** để xác minh một tập cặp actor–route trọng yếu; thu ZAP passive traffic nếu có thể nhưng báo **generic ZAP authenticated scan chưa đạt**, không đổi nó thành PASS.
5. Xác nhận **rủi ro còn lại là lỗ hổng ở bằng chứng kiểm thử**, không phát hiện một confirmed non-waivable blocker.
6. Đánh giá rollback/feature flag không khôi phục 503 đủ nhanh, có monitoring và canary thực dụng.
7. Risk approver và release owner theo **emergency policy được phê duyệt từ trước** xem evidence, định thời hạn, scope, traffic, loại test debt còn lại.
8. Trusted release controller chỉ cho **conditional release** trên digest được duyệt với những guardrails bắt buộc.

Nhánh này **chỉ hợp lệ nếu chính sách tổ chức cho phép nhận rủi ro từ những kiểm tra thiếu trong điều kiện khẩn**, và mọi điều kiện không được miễn đều đã đạt. Một số tổ chức có thể không cho phép skip CodeQL/DAST trong production dù trong incident; khi đó nhánh B phải **DENIED**.

### 10.3. Nhánh C — Finding thật vượt mức policy, không thể phát hành candidate

Giả sử test đúng session của MEMBER_B cho thấy:

~~~text
GET /api/me under B -> MEMBER_B/T1
GET /api/reports/RPT-B under B -> 200, owner B
GET /api/reports/RPT-A under B -> 200, full private data of A
No valid sharing grant exists
Security triage -> CONFIRMED CRITICAL under policy
~~~

Nếu CRITICAL loại này **không được chấp nhận ngoại lệ**, thì **không có đường break-glass hợp lệ cho candidate đang mang lỗi đó**. Các lựa chọn là cô lập/tắt route, sửa quyền, chọn bản vá khác không chứa đường lỗi, hoặc giảm tác động bằng cấu hình/traffic. Không đổi nó thành MEDIUM để “vượt cổng”.

Kể cả khi một lãnh đạo đề nghị bỏ qua, chỉ quy trình thay đổi quyết định rủi ro ở cấp được phép theo governance mới có quyền xem xét chính sách; engineer không được tự giả mạo approval. Trong lúc đó, dùng containment để bảo vệ dữ liệu.

### 10.4. Bảng so sánh ba nhánh

| Yếu tố | Nhánh A: chuẩn | Nhánh B: conditional | Nhánh C: deny |
|---|---|---|---|
| CodeQL | Đã hoàn tất | Chưa có, ghi gap và debt | Không đủ để chữa blocker |
| DAST | Full required coverage đạt | Targeted tests đạt một phần, gap vẫn công bố | Có evidence vi phạm quyền nghiêm trọng |
| Finding | Đã sửa/triage hợp lệ | Không có confirmed non-waivable blocker; residual uncertainty được review | Confirmed blocker không được miễn |
| Authority | Standard release approval | Emergency + risk + release approvals đúng policy | Không cho candidate này promote |
| Result | STANDARD_RELEASE | CONDITIONAL_RELEASE nếu đủ điều kiện | DENIED, containment/fix |
| Follow-up | Theo quy trình thường | Rerun full scans, expiry, hậu kiểm sớm | Remediate và retest trước release |

### 10.5. Minh họa một kết quả có điều kiện đã được phê duyệt

~~~json
{
  "incident_id": "INC-2026-117",
  "candidate_sha": "c411-hotfix-min",
  "candidate_digest": "sha256:hotfix-min-example",
  "standard_gate": "HOLD_EVIDENCE",
  "standard_gate_reasons": [
    "CODEQL_UNAVAILABLE",
    "GENERIC_ZAP_AUTH_FLOW_UNAVAILABLE"
  ],
  "security_review": "NO_CONFIRMED_NON_WAIVABLE_BLOCKER_IN_TESTED_SCOPE",
  "emergency_policy": "APPROVED_ELIGIBLE_CATEGORY",
  "emergency_risk_approval": "TRUSTED_APPROVAL_REF",
  "emergency_release_approval": "TRUSTED_RELEASE_APPROVAL_REF",
  "scope": {
    "environment": "production",
    "region": "canary-region-1",
    "initial_traffic_percent": 5,
    "allowed_component": "reports-timeout-handling"
  },
  "safety_controls": {
    "monitoring_ready": true,
    "rollback_plan_verified": true,
    "targeted_authz_tests_verified": true
  },
  "authorization_expires_at": "2026-12-08T23:59:59+07:00",
  "follow_up_deadline": "2026-12-09T12:00:00+07:00",
  "decision": "EMERGENCY_CONDITIONAL_RELEASE"
}
~~~

Đây là **kết quả giả lập sau khi các approval được xác minh từ hệ thống tin cậy**, không phải hướng dẫn tạo approval giả bằng JSON. Những trường 5%, region và thời hạn là số ví dụ, phải do owner quyết định theo khả năng canary và chính sách. Không đánh đồng câu **không phát hiện blocker trong phạm vi đã kiểm** với kết luận **không tồn tại blocker trong phạm vi chưa kiểm**.

## 11. Rollout có kiểm soát, quan sát và phương án dừng

### 11.1. Những điều phải biết trước khi promote

Một kế hoạch triển khai khẩn cần mô tả:

- **Artifact digest cụ thể** được authorized; không rebuild ngầm rồi dùng approval cũ.
- Đối tượng chịu tác động: tenant, region, cluster, route, traffic share.
- Health checks: 5xx, p95 latency, pool saturation, DB errors, queue backlog.
- Security checks: authentication error anomalies, authorization denies, audit anomalies, bất thường data-access.
- Điều kiện dừng/rollback định lượng **đã thống nhất trước**.
- Người phụ trách theo dõi trực, kênh liên lạc và quyền thực thi stop.
- Mức độ rollback an toàn đối với data/schema/permissions.
- Kế hoạch thu hẹp hoặc thu hồi emergency permission ngay sau rollout.

### 11.2. Canaries không tự chứng minh bảo mật

Giả sử một canary chỉ phục vụ 5% traffic:

~~~text
Canary phase:
  source SHA/digest attested
  initial traffic: 5%
  observe: 503 rate, latency, error budget, security telemetry
  require: human acknowledgement / automated stop threshold
  expand only after conditions remain within approved bounds
~~~

**Canary giảm blast radius**, nhưng không bảo đảm phát hiện một lỗi BOLA nếu traffic canary không gặp các tình huống phân quyền cần kiểm. Do đó các tests quyền chủ đích vẫn cần thực hiện trên môi trường test phù hợp, còn monitoring production phục vụ **phát hiện bất thường và bảo vệ**.

### 11.3. Ví dụ stop/rollback policy

~~~yaml
# MÔ TẢ GIÁM SÁT MINH HỌA, không phải config native.
deployment:
  digest: "sha256:hotfix-min-example"
  phase: "canary"
  first_traffic_percent: 5
monitors:
  - name: "http_5xx_error_rate"
    evaluation: "compare with pre-release incident baseline"
  - name: "p95_latency"
    evaluation: "compare with approved service threshold"
  - name: "authorization_anomaly"
    evaluation: "review unauthorized data access signals"
  - name: "unexpected_data_mutation"
    evaluation: "zero tolerance according to test plan"
stop_if:
  - "Security isolation regression detected"
  - "Error rate worsens beyond approved threshold"
  - "Unexpected cross-tenant access observed"
  - "Artifact/provenance mismatch detected"
rollback:
  owner: "oncall-release-owner"
  procedure_ref: "restricted-runbook/INC-2026-117"
~~~

Không bịa ra các ngưỡng số nếu chưa có SLO, tính chất traffic hoặc quyết định owner. **Rollback** cũng phải được kiểm về compatibility và rủi ro lỗ hổng cũ; khi rollback không an toàn, kế hoạch có thể là tắt feature, chuyển traffic hoặc containment khác.

### 11.4. Những gì phải ghi ngay sau mỗi pha

| Điểm kiểm | Evidence cần lưu |
|---|---|
| Before rollout | SHA/digest, approved decision, SLO/security baseline |
| At initial canary | Region/traffic %, start time, người authorize |
| During observation | Time windows, 5xx/latency, authz anomalies, incident notes |
| Expand traffic | Tiêu chí đạt, ai duyệt, thời gian và phạm vi mới |
| Stop/revert | Trigger, người thực hiện, hậu trạng thái, data validation |
| Finish rollout | Final digest/coverage, monitoring continuity, test-debt owners |

Một release khẩn hoàn thành deploy chưa có nghĩa incident được đóng hay mọi security debt đã được xử lý.

## 12. Hậu kiểm sau phát hành khẩn cấp

### 12.1. Checklist hậu phát hành có thời hạn

Nếu emergency path đã được dùng, lập các đầu việc:

1. **Khôi phục CodeQL** trên đúng artifact đã phát hành; xác minh database/analysis/query suite.
2. **Sửa ZAP authentication/fixtures** và chạy lại required DAST coverage trên bản tương ứng trong test ring.
3. **Triage toàn bộ findings còn mở**, không chỉ alert gây HOLD ban đầu.
4. Kiểm chứng **negative authorization** trên các actor/tenant tương ứng.
5. Đánh giá mitigation và bất thường production trong thời gian conditional release.
6. Thu hồi quyền emergency, đóng/chuyển các exceptional grants có audit.
7. Ghi **hạn sửa, owner, evidence và trạng thái**, kể cả điều kiện chưa đạt.
8. Tổ chức retrospective nhằm ngăn lặp lại lỗi runner/secret/auth flow.

Nếu scans hậu phát hành phát hiện CRITICAL thật, thực thi **incident escalation và containment ngay**, không chờ tới kỳ báo cáo hay cuối thời hạn exception.

### 12.2. Thời hạn nghĩa vụ và khả năng kiểm toán

Một case test debt:

~~~text
TD-411-CODEQL
  type: required scanner not run successfully
  source: c411-hotfix-min
  owner: platform-security
  due: 2026-12-09 12:00 Asia/Ho_Chi_Minh
  requirement: CodeQL DB + analysis PASS, SARIF and scope verified

TD-411-DAST
  type: incomplete authenticated DAST coverage
  source: c411-hotfix-min
  owner: application-security
  due: 2026-12-09 12:00 Asia/Ho_Chi_Minh
  requirement: required private actor-route matrix verified
~~~

Đây là **deadline minh họa**, không phải SLA mặc định. Nếu nợ kiểm thử đến hạn nhưng chưa hoàn tất, escalation theo policy, không xóa debt khi incident giảm severity.

### 12.3. “Fix merged” khác “fix verified”

Nếu CodeQL sau đó báo lỗ hổng ở c411:

~~~text
09:00: Developer merges remediation PR
10:00: Build and static scans PASS on new SHA
11:00: Staging deploy and authz regression PASS
13:00: Production deploy verified on new digest
~~~

Chỉ đóng finding theo **đúng milestone mà policy yêu cầu** (ví dụ verified production deployment), không dùng thời điểm merge để làm đẹp SLA. Một alert biến mất vì rule bị exclude hoặc ZAP mất session cũng **không phải verification**.

### 12.4. Postmortem tập trung vào hệ thống, không chỉ cá nhân

Những câu hỏi cần trả lời:

- Vì sao CodeQL database fail, preflight có thể bắt sớm không?
- Vì sao ZAP auth helper không kiểm được principal trước khi chạy baseline?
- Emergency hotfix có thể tách nhỏ từ đầu không?
- Những required checks nào thiếu evidence và ai chấp nhận rủi ro đó?
- Có cảnh báo nào chưa được triage trước khi cần phát hành?
- Emergency authorization có đúng scope/expiry và được thu hồi sau đó không?
- Gate có thực sự enforce, hay đã từng “HOLD nhưng exit 0”?
- Có công cụ/fixtures nào cần tối ưu để khôi phục khả năng chạy standard path nhanh hơn?

Trọng tâm là **thay đổi vận hành có thể đo**, không phải kết luận mọi sự cố đều phải tăng yêu cầu giấy tờ hoặc bỏ qua scanner vì quá chậm.

## 13. Đo lường chất lượng của quy trình phát hành khẩn

### 13.1. Đo kết quả, không thưởng cho việc bypass

Một dashboard chỉ có “số emergency releases thành công” dễ khuyến khích team dùng đường khẩn thay đường chuẩn. Cần nhìn song song **độ tin cậy vận hành, mức tuân thủ kiểm tra và nợ bảo mật**:

| Metric | Định nghĩa | Cách tránh hiểu sai |
|---|---|---|
| Emergency requests | Số đề nghị được mở trong kỳ | Không tự bằng số release đã xảy ra |
| Emergency conditional releases | Số artifact thực sự promoted qua đường khẩn có điều kiện | Không cộng các đề nghị bị từ chối |
| Standard gate still HOLD | Số lần standard gate không đạt trong các conditional releases | Giữ nguyên để audit, không đổi thành PASS |
| Evidence gap count | Số required checks không thể hoàn thành hoặc không đủ coverage | Đếm theo check và release, không che bằng exceptions |
| High-impact unresolved risks | Số canonical findings HIGH/CRITICAL còn mở sau release | Tránh đếm trùng Semgrep/CodeQL/ZAP |
| Follow-up on-time rate | Debt items verified closed đúng hạn / items đến hạn trong kỳ | Đưa cả những việc chưa xong vào mẫu số |
| Repeated emergency use | Các dịch vụ dùng emergency nhiều lần trên các kỳ liên tiếp | Tìm nguyên nhân pipeline chậm/hỏng |
| Emergency control failures | Sự kiện approval sai, artifact mismatch, gate bypass, cleanup fail | Không xem “deploy thành công” là an toàn |
| Post-release rollback rate | Emergency releases bị rollback/contain do vấn đề mới | Có thể phản ánh risk hoặc monitoring tốt; cần context |
| Time to restore service | Thời gian từ incident tới SLO phục hồi | Không đánh đổi bằng vi phạm bảo mật bị che |

Khi báo tỷ lệ, cần ghi **tử số, mẫu số, cohort, cutoff, timezone và policy version**. “Không có rollback” có thể là tín hiệu tốt hoặc dấu hiệu không monitor đủ; không suy từ một con số đơn lẻ.

### 13.2. Bài toán số minh họa

Giả sử trong một tháng có **10 emergency requests**:

~~~text
Requests opened: 10
Resolved via standard gate after retry/fix: 5
Conditional releases with valid approvals: 3
Denied/contained without release: 2

Follow-up debt items due in reporting month: 6
Verified completed on/before due: 4
Completed late: 1
Still open and overdue: 1
~~~

Tỷ lệ **đề nghị dẫn tới conditional release** là 3/10 = **30%**, nhưng **không phải “30% bypass an toàn”**. Tỷ lệ follow-up **đúng hạn theo due cohort** là 4/6 ≈ **66,7%**; không dùng 4/5 = 80% từ nhóm đã đóng để che khoản nợ còn mở.

Đơn vị đo ở trên là **request**, **release** và **debt item** khác nhau; không chia số debt items cho số emergency requests rồi gọi đó là compliance.

### 13.3. Đánh giá trải nghiệm developer và an toàn cùng lúc

Để giảm nhu cầu emergency không cần thiết:

- Theo dõi **p50/p90 thời gian scan**, số scanner infrastructure failures và nguyên nhân.
- Dùng **incremental/cached analysis có kiểm soát** nếu công cụ và policy hỗ trợ, bảo toàn provenance.
- Kiểm tra auth/fixtures của ZAP trước khi bắt đầu scan dài.
- Tách **PR fast feedback** khỏi các kiểm tra nặng hơn trước release theo policy.
- Rút ngắn thời gian **triage false positives** bằng code owners/rule tests.
- Duy trì **feature flag, canary, rollback** đã diễn tập sẵn để không phải phát hành code chưa kiểm dưới áp lực.
- Không thưởng KPI “số alerts càng ít càng tốt” khi có thể giảm bằng exclude hoặc bỏ quét.

### 13.4. Cảnh báo thao túng chỉ số

Một số biến động không phản ánh tiến bộ thực:

~~~text
Before: 2 confirmed HIGH blockers, 2 failed release attempts
After: 2 rules suppressed, pipeline green, 0 blocker count
Verified fixes: 0
~~~

Đây là **thay đổi cách nhìn**, không phải khắc phục. Dashboard phải vẫn theo dõi các canonical issues và risk acceptances từ nguồn tin cậy; suppression tool không được tự xóa obligation.

## 14. Các biến thể thực tế để luyện ra quyết định

### 14.1. Kịch bản A — Chỉ CodeQL gặp lỗi hạ tầng

~~~text
Incident SEV1 is confirmed.
Semgrep COMPLETE, policy OK.
CodeQL database creation ERROR on the exact SHA.
ZAP authenticated 12/12, no blocking finding.
Hotfix minimal, staging functional tests PASS.
~~~

**Phân loại:** HOLD_EVIDENCE. **Ưu tiên:** sửa CodeQL runner/extraction và rerun; có thể thử một trusted rerun trên runner dự phòng. Nếu chính sách cho phép emergency skip có điều kiện, phải ghi rõ thiếu CodeQL, manual code review và test thay thế, approval và thời hạn rerun. Không tạo SARIF rỗng giả để lách cổng.

### 14.2. Kịch bản B — Semgrep alert được xác minh false positive

~~~text
Semgrep flags broad permitAll pattern.
Security reviewer finds a verified deny-by-default service guard.
Integration tests A->A PASS; B->A DENY with valid session.
CodeQL and ZAP required checks also PASS.
~~~

**Phân loại:** SAST alert được triage **FALSE_POSITIVE có evidence** nếu policy/guard áp cho mọi đường liên quan. Khi mọi check chuẩn đạt, release theo **standard path**. Không cần xin exception để che false positive; cần rule tuning và reviewer notes.

### 14.3. Kịch bản C — Confirmed cross-tenant data exposure

~~~text
MEMBER_C/T2 reads RPT-A/T1 under valid session.
Business policy forbids this.
Data exposure assessed CRITICAL and non-waivable.
Incident still causes 503.
~~~

**Phân loại:** HOLD_SECURITY. **Phương án:** cô lập route, sửa owner/tenant guard, retest, hoặc phục hồi 503 bằng thay đổi không mang lỗi. Không dùng emergency approval cấp thấp để vượt quy tắc cấm.

### 14.4. Kịch bản D — ZAP scan đang làm staging quá tải

~~~text
Staging begins returning 429 and 503.
ZAP scanner concurrency unexpectedly high.
Production incident still ongoing.
Private coverage incomplete.
~~~

**Phân loại:** HOLD_EVIDENCE và điều kiện **STOP_SCAN**. Dừng/giảm traffic theo owner, kiểm tác động, dùng targeted read-only API tests ở mức được cấp phép khi môi trường hồi phục. Không gọi các response lỗi thành bằng chứng rằng request validation an toàn.

### 14.5. Kịch bản E — Phê duyệt cho nhầm digest

~~~text
Emergency approval is for sha256:hotfix-min-A.
Actual deployment tries sha256:hotfix-min-B.
Both images claim to be based on source c411.
~~~

**Phân loại:** HOLD_PROVENANCE/ARTIFACT_MISMATCH. Cùng source commit không chứng minh image identical: dependency, build args và layers có thể khác. Trusted controller phải dừng promote và yêu cầu phê duyệt/verification đúng immutable digest.

### 14.6. Kịch bản F — Emergency permission đã hết hạn

~~~text
Authorization valid until 20:00.
Canary started at 19:50 with approval.
At 20:05, operator requests expansion to 100% traffic.
No renewed approval exists.
~~~

**Phân loại:** Không tự mở rộng scope sau khi permission hết hiệu lực. Dừng expansion theo policy và xin quyết định mới đúng thẩm quyền; đồng thời đánh giá tình trạng canary đã được triển khai và nghĩa vụ containment nếu approval yêu cầu thu hồi. Không suy “đã deploy 5%” thành “được tiếp tục 100%”.

### 14.7. Kịch bản G — Bản rollback chứa lỗi đã vá

~~~text
Release c410 has a confirmed vulnerability fixed in c411.
Service c411 experiences a 503 regression.
Team proposes rollback to c410 without a risk review.
~~~

**Phân loại:** rollback là **một thay đổi cần xét security posture**, không mặc định an toàn. Xem khả năng tắt tính năng, sửa cấu hình hoặc chọn artifact khác; nếu rollback cần chấp nhận rủi ro, phải theo policy và kiểm phạm vi, không mặc định mọi rollback được miễn.

### 14.8. Kịch bản H — PR sửa gate policy rồi phát hành

~~~text
PR changes:
  removes CodeQL required status
  sets DAST coverage threshold to zero
  changes emergency_eligible to true
  edits evaluator to return exit 0 on HOLD
~~~

**Phân loại:** vi phạm **HOLD_CONTROL/UNTRUSTED_POLICY_CHANGE**. Gate phải đánh giá bằng trusted policy/release controller và review workflow changes độc lập; không lấy bản policy do PR chưa duyệt tạo làm nguồn quyết định cho chính PR đó.

### 14.9. Kịch bản I — Không thể rollback vì schema migration

~~~text
Hotfix candidate includes irreversible database schema change.
Rollback procedure restores binary but not data compatibility.
No isolated migration test has been completed.
~~~

**Phân loại:** rollout/rollback safety **không đạt**. Cần thiết kế forward-fix, compatibility strategy hoặc hoãn candidate; không khai “rollback plan ready” khi data compatibility chưa được kiểm. Emergency approval không tự làm thao tác rollback khả thi.

### 14.10. Kịch bản J — Finding HIGH đang chờ triage trong thời gian nóng

~~~text
Semgrep finds suspicious SQL construction in changed code.
CodeQL unavailable.
DAST cannot reach the endpoint due to incomplete fixture.
No reviewer can confirm sanitizer or safe parameter binding.
~~~

**Phân loại:** HOLD_REVIEW + HOLD_EVIDENCE. Nếu policy yêu cầu xử lý HIGH candidate trước release, phải giữ HOLD; nếu emergency path tồn tại, mọi uncertainty và phương pháp thay thế phải được reviewer đủ thẩm quyền đánh giá. Không ghi FALSE_POSITIVE chỉ vì không đủ thời gian chứng minh.

## 15. Bài thực hành: ra quyết định trong áp lực incident

### 15.1. Bối cảnh dùng chung

Các bài sau là **tình huống giả định** dựa trên case Reports API, không yêu cầu gửi request tới hệ thống thật. Chọn mốc **16:30 ngày 08/12/2026, Asia/Ho_Chi_Minh** cho phần so sánh deadline; các timestamp khác đều theo giờ địa phương khi không ghi khác.

~~~text
Incident: INC-2026-117, confirmed SEV1, production reports 503
Current production: c410
Candidate: c411, digest hotfix-c411
Semgrep: one authorization candidate NEEDS_REVIEW
CodeQL: extraction failed, no valid report
ZAP: 0 alerts; private actor-route coverage = 0/12
Required standard gate: Semgrep + CodeQL + authenticated DAST
Emergency policy: only pre-authorized incident class;
  independent risk/release approvals; no non-waivable blocker;
  immutable artifact, tested controls, expiry and follow-up
~~~

**Yêu cầu chung:** Mỗi câu cần ghi **điều quan sát được**, **điều chưa biết**, **quyết định phù hợp**, **chủ thể phụ trách** và **bằng chứng phải bổ sung**. Không xem emergency như đường tắt mặc định.

### 15.2. Bài A — Gắn reason codes đúng

Với ba lỗi Semgrep, CodeQL và ZAP trong bối cảnh chung, hãy:

1. Phân loại từng lỗi là **scan-health gap**, **candidate finding**, hay **confirmed vulnerability**.
2. Viết tối thiểu ba reason codes tương ứng.
3. Nêu liệu standard gate đã đủ điều kiện PASS chưa.
4. Nêu vì sao việc sửa riêng CodeQL chưa làm release đạt.

### 15.3. Bài B — Phân biệt incident thật với áp lực lịch

Hai nhóm gửi yêu cầu:

~~~text
Request 1:
  Production 503 in critical reporting, SLO impact confirmed,
  incident commander assigned, no user-data exposure known.

Request 2:
  Marketing demo starts in two hours, no service incident,
  developer wants to skip CodeQL and ZAP.
~~~

Yêu cầu nào có **cơ sở để đánh giá emergency path**? Cần hỏi thêm gì trước khi cho phép? Tại sao “có cơ sở đánh giá” không đồng nghĩa “được release ngay”?

### 15.4. Bài C — Chọn phương án phục hồi ít rủi ro

Cho ba lựa chọn:

| Option | Tác động kỳ vọng | Đặc điểm |
|---|---|---|
| C1 | Giảm lỗi 503 | Đổi runtime timeout config có rollback/monitor |
| C2 | Giảm lỗi 503 | Deploy c411 gộp timeout + exportAll + auth refactor |
| C3 | Giảm lỗi 503 | Tách timeout-only hotfix, build artifact mới |

Hãy xếp **thứ tự ưu tiên cần điều tra** (không phải kết luận chắc chắn), nêu điều kiện cần test cho mỗi option và cách tránh reuse scan report sai SHA của C3.

### 15.5. Bài D — Triage Semgrep owner-guard finding

Một controller trả data theo reportId, Semgrep nhắc review. Source review cho thấy service có hàm kiểm canReadReport(principal, reportId), nhưng chưa rõ hàm có được gọi trên mọi path hay không.

Thiết kế một bảng test với **A→A, B→B, B→A, C/T2→A**. Khi nào bạn có thể kết luận FALSE_POSITIVE? Khi nào phải giữ NEEDS_REVIEW hoặc CONFIRMED?

### 15.6. Bài E — CodeQL thất bại trước khi sinh SARIF

~~~text
CodeQL source SHA intended: c411
Build extraction: failed due to JDK error
SARIF on shared artifact store: source c409, no results
Semgrep c411: complete
~~~

Có thể dùng SARIF c409 để báo CodeQL c411 PASS không? Hãy đề xuất một **plan kiểm tra trước và sau khi rerun**. Nếu không rerun được, phải ghi nợ gì vào emergency decision record?

### 15.7. Bài F — ZAP 0 alerts và authentication gap

~~~text
Required authenticated actor-route pairs: 12
Verified under correct principals: 0
Sent requests with expired session: 9
Never reached: 3
ZAP alerts: 0
~~~

Tính **valid coverage**. Có thể tính 9 requests có status 401 vào tử số của negative authorization tests không? Với standard release, kết quả nào? Với emergency review, cần mô tả gap ra sao?

### 15.8. Bài G — Hai người đề nghị override khác nhau

Một developer nói “đổi gate exit code thành 0”. Một incident commander nói “mở emergency change request, tôi xác nhận SEV1; security reviewer và release approver cần quyết định riêng”.

So sánh hai đề nghị về **quyền hạn, audit, phạm vi và khả năng duy trì branch protection**. Nếu security policy cấm ngoại lệ CRITICAL, người nào có thể thay đổi lệnh cấm bằng một lần click thông thường?

### 15.9. Bài H — Decision record chưa hợp lệ

Cho record:

~~~json
{
  "incident_id": "INC-2026-117",
  "candidate_sha": "c411",
  "approved_by": "requester",
  "artifact_digest": null,
  "target": "all environments",
  "expiry": null,
  "risk_assessment": "no time",
  "scanner_status": "PASS"
}
~~~

Nêu tối thiểu **sáu lý do** không được chấp nhận record trên và liệt kê những trường/cơ chế phải bổ sung. Nếu người gửi tự đánh dấu approved_by, làm sao ngăn việc giả mạo?

### 15.10. Bài I — Phê duyệt hết hạn giữa canary và rollout

Giả sử emergency grant chỉ cho **5% traffic ở một region**, hết hiệu lực **20:00**. Tới **20:05** canary đã có tác dụng giảm 503; operator muốn mở **100% production**.

Có được mở 100% không? Ai cần được gọi? Đề xuất các hành động đối với canary hiện tại và một decision record mới nếu cần.

### 15.11. Bài J — Phát hiện CRITICAL BOLA trong test ring

MEMBER_B đã được xác nhận đăng nhập riêng, B GET RPT-B thành công, nhưng B GET RPT-A trả dữ liệu cá nhân thuộc A, không có sharing grant. Policy quy định **confirmed CRITICAL data isolation không được exception**.

Bạn có được phát hành c411 theo emergency path chỉ vì 503 vẫn nghiêm trọng không? Đề xuất **ba phương án thay thế** và phép test sau khi sửa/cô lập.

### 15.12. Bài K — Điều kiện rollback

Hotfix có migration tạo trường mới mà bản c410 không đọc được. Team viết “rollback plan: deploy lại c410”, chưa kiểm dữ liệu.

Giải thích vì sao **rollback_plan_verified=false**. Hãy đề xuất một checklist rollback an toàn hoặc phương án forward-fix/feature-off nếu rollback không khả thi.

### 15.13. Bài L — Chứng minh gate đang thực thi thật

Một workflow in:

~~~text
STANDARD_GATE = HOLD_SECURITY
EMERGENCY_AUTHORIZATION = NOT_REQUESTED
CI job exits 0
Deploy production job starts
~~~

Nêu lỗi control nào, cách khắc phục, và một integration test với **dummy artifact** chứng minh production deployment không diễn ra khi thiếu approval.

### 15.14. Bài M — Tính compliance nợ kiểm thử

Trong tháng có 10 emergency requests: 5 giải quyết chuẩn, 3 conditional releases, 2 bị từ chối. Có 6 follow-up items đến hạn: 4 verified đúng hạn, 1 hoàn tất muộn, 1 còn quá hạn.

Tính:

- Tỷ lệ requests dẫn tới conditional release.
- Tỷ lệ follow-up đúng hạn theo due cohort.
- Tỷ lệ đúng hạn nếu chỉ tính các items đã đóng.
- Giải thích vì sao metric thứ ba không được thay thế metric thứ hai.

### 15.15. Bài N — Tư vấn một quyết định cuối cùng

Bạn là security reviewer của case c411. Chọn **một trong ba trạng thái** tùy dữ liệu giả định bổ sung:

1. CodeQL và DAST đã phục hồi đủ; Semgrep finding được triage false positive với test chứng minh.
2. CodeQL/DAST vẫn incomplete, nhưng policy chấp nhận emergency evidence gap; có approvals độc lập, hotfix tối thiểu, targeted tests, canary/monitor/rollback và deadline rerun.
3. Targeted test xác nhận CRITICAL cross-tenant BOLA không được policy cho exception.

Viết một đoạn **decision memo ngắn** cho từng nhánh: standard gate, emergency authorization, release outcome, owner và điều kiện tiếp theo.

## 16. Đáp án gợi ý và lập luận

### 16.1. Đáp án A — Ba lý do HOLD không triệt tiêu nhau

| Quan sát | Phân loại | Reason |
|---|---|---|
| Semgrep báo điểm guard đáng ngờ | Candidate/NEEDS_REVIEW | SEMGREP_AUTHZ_FINDING_NEEDS_REVIEW |
| CodeQL không tạo database | Evidence/scan-health gap | CODEQL_ANALYSIS_INCOMPLETE |
| ZAP chỉ thấy login, 0/12 private pairs | Auth/coverage gap | ZAP_BLOCKED_AUTH / PARTIAL_DAST_COVERAGE |

**Standard gate = HOLD** vì thiếu CodeQL và DAST evidence, còn Semgrep chưa triage. Sửa CodeQL giúp bỏ một gap nhưng **không khôi phục ZAP session hay xử lý finding Semgrep**. Chỉ đánh “confirmed vulnerability” khi có đủ evidence vi phạm policy, không chỉ từ heuristic.

### 16.2. Đáp án B — Incident hợp lệ khác business deadline

Request 1 có **căn cứ để đánh giá emergency** vì có 503/SLO impact và incident commander. Vẫn phải xác minh blast radius, phương án rollback/config, đúng candidate, security blockers và authority. Request 2 chỉ là áp lực demo, không tự đủ điều kiện emergency; nên đi đường release chuẩn hoặc đổi kế hoạch demo.

Ngay cả request 1, **incident classification chỉ mở cuộc review**, không tự tạo risk acceptance hay làm non-waivable security requirements biến mất.

### 16.3. Đáp án C — Ưu tiên phương án ít thay đổi

Một thứ tự **điều tra trước**, khi chưa biết đầy đủ tính khả thi:

1. **C1:** xem runtime config có thể giải quyết 503 an toàn, có rollback và monitor không.
2. **C3:** nếu phải đổi binary, tách timeout-only patch từ bản production đã biết và quét/test đúng SHA mới.
3. **C2:** full release gộp auth refactor/export làm tăng vùng thay đổi, chỉ xét nếu thật sự cần và evidence đạt.

Thứ tự có thể thay đổi nếu C1 nguy hiểm hoặc không thể rollback. **Không reuse SAST/DAST report c411 cho c411-hotfix-min** khi code/artifact khác mà chưa có đánh giá theo policy. Cần trusted attestation và required checks tương ứng.

### 16.4. Đáp án D — Owner guard

| Ca | Principal hợp lệ | Object | Kỳ vọng |
|---|---|---|---|
| P1 | A/T1 | RPT-A của A | Cho phép |
| P2 | B/T1 | RPT-B của B | Cho phép |
| N1 | B/T1 | RPT-A của A | Không tiết lộ |
| N2 | C/T2 | RPT-A của A/T1 | Không tiết lộ |

**FALSE_POSITIVE** chỉ khi code review chứng minh guard luôn được áp, các test đúng build/identity/fixture đạt và không có bypass path trong scope liên quan. **NEEDS_REVIEW** khi thiếu context hoặc test không vào service. **CONFIRMED** khi B/C có session hợp lệ nhận dữ liệu A trái policy, sau khi loại trừ cache/fixture/sharing grant sai.

### 16.5. Đáp án E — CodeQL c409 không chứng minh c411

**Không.** Report c409 là bằng chứng cho revision c409 theo rule profile tương ứng, không đủ cho c411. Kế hoạch:

1. Kiểm JDK version, build command, dependency resolution và tool CLI log.
2. Xác nhận database source root/language và đúng c411.
3. Rerun create/analyze bằng query suite được duyệt.
4. Validate SARIF, run metadata và report freshness; so SHA.
5. Nếu vẫn lỗi, công bố **CODEQL_UNAVAILABLE** là scan debt, thực hiện review/unit/targeted analysis được phép, xin decision theo emergency policy và đặt deadline rerun.

Không tạo “empty SARIF c411” thủ công để đạt gate.

### 16.6. Đáp án F — DAST coverage

\[
\text{Valid coverage}=\frac{0}{12}\times100\%=0\%
\]

9 requests sau token expiry **không được tính** cho authenticated coverage, dù trả 401. Ba cặp chưa thử cũng không đạt. **Standard gate HOLD_EVIDENCE/BLOCKED_AUTH**. Trong emergency review, ghi đầy đủ 0/12, nguyên nhân và gap, không mô tả “ZAP found zero vulnerabilities”; nếu policy cho phép, targeted tests bổ sung phải được ghi phạm vi riêng, không sửa kết quả scan ban đầu.

### 16.7. Đáp án G — Override bằng script hay workflow được duyệt

Đổi exit status thành 0 che gate và có thể phá branch protection; không tạo risk assessment, không xác định người duyệt hoặc expiry. Emergency request hợp lệ cho phép **review có audit** và có thể đi qua một trusted release controller riêng sau approvals, trong khi standard gate vẫn HOLD.

Nếu policy cấm CRITICAL exceptions, **incident commander không thể tự click để bỏ quy tắc**, developer càng không. Chỉ cơ quan/người có thẩm quyền thay đổi governance theo chính sách tổ chức có thể xem xét thay đổi chính sách; không có quyền mặc định từ severity của incident.

### 16.8. Đáp án H — Record thiếu kiểm soát

Ít nhất sáu lỗi:

1. **artifact_digest null** nên không cố định chính xác binary.
2. **approved_by=requester** không xác minh thẩm quyền độc lập.
3. **target=all environments** mở rộng scope bất hợp lý.
4. **expiry null** cho approval vô hạn.
5. **risk_assessment=no time** không mô tả findings/scan gaps.
6. **scanner_status=PASS** mâu thuẫn CodeQL và ZAP chưa hoàn thành.
7. Thiếu mitigating controls/monitoring/rollback.
8. Thiếu requirement follow-up/owner/due.
9. Thiếu policy version, incident confirmation và audit references.

Phải có source/digest từ trusted build, approval từ **protected approval service**, scopes/time limits, evidence, mitigation, rollout và hậu kiểm. Không tin vào chuỗi approved_by trong file mà người gửi PR có thể tự sửa; release controller phải xác minh **identity, role, approval event và artifact binding**.

### 16.9. Đáp án I — Permission hết hạn

**Không được tự mở 100%** sau mốc 20:00. Approval chỉ bao phủ 5%/một region và đã hết hiệu lực, nên expansion cần quyết định mới đúng người đúng scope. Operator cần thông báo incident/release owner và risk approver, kiểm risk/health của canary hiện tại, áp điều kiện đã duyệt đối với việc giữ/thu hồi canary, và nếu cần tạo **decision record mới** với artifact digest, phạm vi 100%, telemetry, mitigation, expiry và approvals độc lập.

Không được tự kéo dài authorization bằng cách sửa expiry trong pipeline hoặc báo “canary successful” là đủ. Nếu policy buộc thu hồi sau expiry, thực hiện containment/rollback theo plan và ghi audit.

### 16.10. Đáp án J — CRITICAL BOLA không được miễn

**Không cho candidate đang mang confirmed non-waivable blocker promote.** Ba hướng thay thế khả dĩ:

1. **Fix owner/tenant guard**, chạy positive/negative tests trên đúng artifact rồi release hợp lệ.
2. **Cô lập/tắt affected API route** hoặc giảm quyền truy cập theo một mitigation đã được review và kiểm các alternate paths.
3. **Phục hồi 503 bằng config/feature flag/timeout-only patch** không kéo thay đổi authorization rủi ro vào cùng deployment.

Sau fix kiểm A→A allow, B→B allow, B→A deny, C/T2→A deny, anonymous→A no data, và kiểm service filter/gateway không chỉ status code thô. Không dùng 401 do hết session để tuyên bố guard đạt.

### 16.11. Đáp án K — Rollback cần khả năng tương thích

Chỉ “deploy lại c410” chưa kiểm tương thích data/schema nên **rollback_plan_verified=false**. Cần xem:

- Migration có reversible không? Có backup/restore đáng tin không?
- App c410 có đọc/ghi dữ liệu schema mới không?
- Có backfill/data transformation không thể đảo ngược?
- Các session/events/queues và secret/config có tương thích không?
- Có test trong môi trường lab tương tự production không?
- Ai phê duyệt và ai xác minh hậu rollback?

Nếu rollback không khả thi, cần thiết kế **expand-contract compatibility**, forward fix, flag-off hoặc traffic isolation theo approval và policy; không giả vờ rollback đã sẵn sàng.

### 16.12. Đáp án L — Gate phải thực thi

Gate **HOLD_SECURITY** nhưng CI job exit 0 và deploy vẫn chạy là lỗi **CONTROL_ENFORCEMENT_FAILURE**. Sửa bằng required status checks, propagation nonzero/deny, protected environment và trusted release controller kiểm approval/digest. Trong sandbox, đưa một dummy artifact kèm standard HOLD và emergency NOT_REQUESTED; kỳ vọng **không có production deployment event**, không chỉ “log hiển thị HOLD”. Cần kiểm cả branch merge và environment promotion paths.

### 16.13. Đáp án M — Không tính chỉ ticket đã đóng

- Conditional releases / requests = **3/10 = 30%**.
- Follow-up verified đúng hạn theo due cohort = **4/6 ≈ 66,7%**.
- Nếu chỉ tính các debt items đã đóng = **4/5 = 80%**.

Tỷ lệ 80% **bỏ case còn open và overdue** khỏi mẫu số, làm kết quả có vẻ tốt hơn. Với kiểm soát hậu phát hành, cần cohort **đã đến hạn**, bao gồm cả chưa đóng. Ngoài ra phải báo số **1 overdue còn open** và severity/risk impact, không chỉ một phần trăm.

### 16.14. Đáp án N — Ba mẫu decision memo

**Nhánh 1 — Đã khôi phục kiểm tra và triage:**

~~~text
Decision: STANDARD_RELEASE (nếu mọi release controls khác đạt).
Observed: CodeQL COMPLETE; ZAP authenticated required coverage PASS;
          Semgrep finding FALSE_POSITIVE có code/test evidence.
Emergency authorization: Không cần.
Owner: Release owner / service owner.
Next: Canary/monitor theo standard rollout; giữ triage evidence.
~~~

**Nhánh 2 — Đường conditional được policy cho phép:**

~~~text
Decision: EMERGENCY_CONDITIONAL_RELEASE nếu đủ approvals
          và không có non-waivable blocker.
Standard gate: HOLD_EVIDENCE được giữ nguyên trong audit.
Observed: Targeted tests và code review có giới hạn;
          CodeQL/generic ZAP chưa hoàn thành.
Authorization: Independent risk + release approvers,
               exact artifact digest, narrow scope, short expiry.
Owner: Incident commander, risk owner, SRE/release owner.
Next: Phased rollout, monitor/stop; rerun full required scans
      và xử lý test debt trước deadline đã duyệt.
~~~

**Nhánh 3 — Confirmed CRITICAL không được ngoại lệ:**

~~~text
Decision: DENIED for current candidate.
Standard gate: HOLD_SECURITY / NON_WAIVABLE_BLOCKER.
Emergency authorization: Not eligible under current policy.
Observed: B/T1 can read RPT-A of A/T1; no share grant.
Owner: Service owner and security incident response.
Next: Isolate/fix the route or use safe alternative recovery;
      run positive and negative authorization regression,
      then reconsider a verified candidate.
~~~

### 16.15. Tiêu chí tự chấm

Một câu trả lời đạt khi:

- Không đồng nhất scanner infrastructure error với 0 findings.
- Nói đúng **0/12 private actor–route coverage không phải DAST PASS**.
- Đánh giá điều kiện incident và phương án an toàn hơn trước emergency path.
- Phân biệt **standard gate** với **emergency approval** và **release-controller decision**.
- Biết release chỉ được chấp nhận đúng artifact, đúng scope, đúng thời hạn và theo non-waivable policy.
- Có kế hoạch canary/monitor/rollback/stop và xử lý test debt.
- Không dùng một permission hết hạn để mở rộng rollout.
- Báo quyết định DENIED cho confirmed CRITICAL không được phép ngoại lệ.
- Không thay đổi policy, source scan report hoặc branch protection tùy ý.
- Ghi đủ owner, approvers, evidence, expiry, hậu kiểm và audit.

## 17. Checklist điều hành một phát hành khẩn khi gate không đạt

### A. Trước cuộc họp quyết định

- [ ] Có incident/change ID và tác động sản xuất đã xác minh.
- [ ] Phân biệt **emergency thật** với áp lực deadline; có incident commander được phân công.
- [ ] Freeze source SHA, artifact digest, target environment, ruleset, policy và timestamp.
- [ ] Nhóm hiểu **standard gate đang HOLD do những reason codes cụ thể nào**.
- [ ] Không gọi CodeQL scan fail hoặc ZAP 0/12 coverage là security PASS.
- [ ] Có owner engineering, security/risk, release/SRE và người phê duyệt theo policy.
- [ ] Đã xem xét **feature flag, config revert, rollback, traffic shift, hotfix tối thiểu**.
- [ ] Candidate được đánh giá thay đổi thuộc hay không thuộc auth, tenant, data/secret controls.
- [ ] Không có PR/workflow untrusted có thể tự bỏ required check hoặc tự gắn source SHA giả.

### B. Review bằng chứng Semgrep, CodeQL, ZAP

- [ ] Semgrep đã quét đúng expected files/ruleset/source SHA.
- [ ] Semgrep findings được triage theo code context; false positive có reviewer/evidence.
- [ ] CodeQL database/analysis status và query suite được kiểm, không dùng SARIF của commit khác.
- [ ] Missing CodeQL được ghi **HOLD_EVIDENCE** kèm nguyên nhân và action.
- [ ] DAST có target build và origin đúng, không tự mở ra production/IdP.
- [ ] ZAP session xác minh đúng principal/tenant qua positive controls.
- [ ] Negative authorization có fixture owner/tenant rõ ràng.
- [ ] 401 do hết hạn phiên hoặc 403 do gateway không tự chứng minh owner authorization.
- [ ] Coverage có numerator/denominator theo actor–route, không chỉ số URL.
- [ ] Các phép test thay thế có giới hạn được **nêu tên và phạm vi**, không mạo nhận là quét đầy đủ.
- [ ] Không có confirmed non-waivable blocker theo policy.

### C. Phê duyệt đường khẩn

- [ ] Incident severity và emergency eligibility có xác nhận từ nguồn tin cậy.
- [ ] Security risk decision tách khỏi incident classification.
- [ ] Có phê duyệt của những người có quyền; không self-approve hoặc giả mạo approval trong JSON.
- [ ] Approval bao phủ đúng finding/gap, asset, environment, release digest và mức risk.
- [ ] Có thời hạn ngắn, điều kiện mitigation và trách nhiệm rõ.
- [ ] Không có wildcard exception cho toàn repo hoặc mọi môi trường.
- [ ] Non-waivable controls vẫn enforce; đường khẩn không xóa HOLD chuẩn.
- [ ] Release controller thật sự kiểm digest, approval, expiration và constraints.
- [ ] Mọi override có audit trail và có thể revoke.
- [ ] Người thực thi biết **mốc hết hạn quyền**, không tự expansion sau expiry.

### D. Rollout, monitoring và rollback

- [ ] Canary/rollout schedule và blast radius được định nghĩa trước.
- [ ] Health/error budgets và security telemetry có owner trực tiếp theo dõi.
- [ ] Có **stop conditions** cụ thể theo SLO, authorization anomalies, out-of-scope behavior.
- [ ] Rollback đã được đánh giá cả về migration/data/schema và security posture.
- [ ] Nếu rollback không an toàn, có phương án containment/forward-fix đã review.
- [ ] Không bật ZAP active scan trên production đang có sự cố chỉ để “có báo cáo”.
- [ ] Có kênh incident communications, điểm ra quyết định và trách nhiệm rõ.
- [ ] Deployment logs gắn đúng source SHA, immutable digest và decision record.

### E. Sau phát hành và khi đóng incident

- [ ] Các gap CodeQL/ZAP có test debt riêng, owner, due, verification criteria.
- [ ] Full required scans được rerun trên artifact tương ứng và report theo scope.
- [ ] Finding được đóng khi có **verified remediation**, không chỉ PR merged hoặc alert biến mất.
- [ ] Emergency permission/credentials được thu hồi hoặc hết hiệu lực theo policy.
- [ ] Test fixtures, token và raw session artifacts được cleanup/bảo vệ.
- [ ] Các khoản nợ quá hạn được escalate, không xóa khi incident severity giảm.
- [ ] Số conditional releases, missing checks, findings, original breaches được đo cùng denominator.
- [ ] Postmortem có action cải thiện scanner reliability và tránh lặp.
- [ ] Hồ sơ decision, approvals, mitigation, canary, rollback và evidence được lưu theo retention.

## 18. Thẻ quyết định nhanh cho on-call và release owner

| Câu hỏi | Nếu **Không** | Nếu **Có** |
|---|---|---|
| Có incident đủ điều kiện emergency theo policy? | Đi đường chuẩn hoặc dùng containment vận hành | Review phương án ít rủi ro nhất |
| Artifact/source SHA/digest đã được khóa? | HOLD_PROVENANCE | Đối chiếu scan, build, deploy |
| Scanner required đạt execution, scope và data validity? | HOLD_EVIDENCE; sửa hoặc ghi gap có thẩm quyền | Review findings |
| Findings nghiêm trọng đã được triage theo evidence? | HOLD_REVIEW | Áp security policy |
| Có non-waivable blocker? | Có thể xem xét phương án tiếp theo | **DENIED**, fix/contain |
| Có phương án ít thay đổi hơn vẫn khôi phục dịch vụ? | Emergency review nếu vẫn thực sự cần | Ưu tiên thử phương án ít rủi ro hơn |
| Emergency risk + release approvals đúng scope, hạn, artifact? | DENIED | Kiểm mitigation và rollout |
| Monitoring, rollback/containment và non-waivable controls sẵn sàng? | DENIED | Conditional canary theo policy |
| Canary vượt stop threshold? | Có thể tiếp tục trong scope còn được phê duyệt | Dừng/contain/rollback |
| Nợ kiểm thử hậu phát hành đã verified? | Giữ debt và escalation | Đóng theo evidence/policy |

**Lưu ý cách đọc bảng:** Ở hàng “Có non-waivable blocker?”, câu trả lời **Có** dẫn tới **DENIED**; hàng “Canary vượt stop threshold?”, câu trả lời **Có** dẫn tới dừng. Ở hàng “Có phương án ít thay đổi hơn”, câu trả lời Có dẫn tới ưu tiên phương án đó. Luôn đọc điều kiện ở từng hàng, không coi toàn bộ các câu trả lời Có đều là PASS.

## Tổng kết

**Pipeline cần phát hành khẩn cấp khi cổng bảo mật không đạt** là tình huống phải quản lý **hai loại rủi ro cùng lúc**: thiệt hại từ sự cố sản xuất nếu trì hoãn thay đổi và rủi ro bảo mật nếu phát hành khi kiểm thử chưa đầy đủ hoặc có lỗ hổng thật. Trong trường hợp minh họa, **Semgrep có finding cần triage, CodeQL không hoàn thành và ZAP không authenticated** là ba lý do độc lập khiến standard security gate không đạt; **0 alerts** từ một DAST scan 0/12 private coverage không chứng minh an toàn.

Một quyết định tốt bắt đầu bằng **xác nhận incident, đóng băng artifact, phân loại lỗi và tìm phương án phục hồi ít thay đổi**. Nếu có thể sửa scanner nhanh và kiểm đầy đủ, chọn **standard release**. Nếu thiếu bằng chứng nhưng chính sách cho phép emergency risk decision, dùng **separate, authorized, time-bounded conditional release** gắn SHA/digest, scope, approvals, mitigation, canary, monitoring, rollback và nghĩa vụ kiểm tra sau phát hành—**không sửa standard gate HOLD thành PASS**. Nếu đã xác nhận lỗ hổng thuộc loại **không được chấp nhận ngoại lệ**, phải **DENIED đối với candidate đó**, tiếp tục cô lập, sửa lỗi hoặc chọn phương án khác.

Với **DEVSECOPS_SAST_DAST**, Semgrep và CodeQL cung cấp góc nhìn mã nguồn, OWASP ZAP cung cấp góc nhìn ứng dụng đang chạy, còn **quality gate và emergency governance** biến bằng chứng đó thành quyết định có trách nhiệm. Thành công không phải “phát hành bất chấp cảnh báo”, mà là **khôi phục dịch vụ với rủi ro được kiểm soát, giữ được tính toàn vẹn của cổng bảo mật và hoàn tất mọi nghĩa vụ xác minh còn thiếu**.
