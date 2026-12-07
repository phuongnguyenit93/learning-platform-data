# Theo dõi thay đổi chính sách và lưu dấu quyết định phát hành

## 1. Vì sao một quality gate “xanh” chưa đủ để chứng minh quyết định phát hành?

Trong pipeline DevSecOps, một **quality gate** quyết định có cho phép hợp nhất pull request (PR), tạo bản phát hành hay triển khai hay không. Gate có thể sử dụng kết quả **SAST (Static Application Security Testing)** từ **Semgrep, CodeQL**, kết quả **DAST (Dynamic Application Security Testing)** từ **OWASP ZAP**, cùng các bài kiểm tra phân quyền, cấu hình, dữ liệu và nghiệp vụ. Nhưng kết quả `PASS` chỉ có ý nghĩa nếu có thể trả lời:

1. **Quy tắc nào** đã đưa ra kết luận? Chính sách có phiên bản nào, có được phê duyệt không?
2. **Ai đã thay đổi** điều kiện chặn, tập quy tắc quét, mức độ rủi ro hoặc ngoại lệ; thay đổi có hiệu lực lúc nào?
3. **Source commit, artifact digest và deployment** nào được đánh giá?
4. **Bằng chứng nào** thực sự được sử dụng: report, phạm vi quét, các bài test, thời gian và độ tin cậy?
5. **Ai/điều gì** phê duyệt phát hành, có override không, hạn và trách nhiệm ra sao?
6. Nếu quay lại sau ba tháng, có thể **tái dựng hoặc giải thích** vì sao quyết định đó được đưa ra hay không?

Ví dụ: ngày T1, quality gate chặn mọi finding `HIGH + CONFIRMED`. Ngày T2, một PR sửa policy để `HIGH` chỉ tạo warning. Ngày T3, bản release được thông qua dù ZAP phát hiện vấn đề phân quyền đã xác minh. Nếu hồ sơ chỉ ghi `security_scan: success`, người điều tra **không biết lỗi đã biến mất, ngoại lệ đã được duyệt hay chính sách đã bị nới lỏng**.

**Theo dõi thay đổi chính sách** là quản lý lịch sử, nguyên nhân, người phê duyệt, hiệu lực và tác động của các quy tắc quality gate. **Lưu dấu quyết định phát hành** là tạo bản ghi bền vững liên kết **release candidate + môi trường + phiên bản chính sách + bằng chứng + quyết định + người/chương trình quyết định**. Hai hoạt động bổ sung nhau: thay đổi policy có thể giải thích vì sao cùng một bộ scan cho kết quả khác; decision record cho biết policy đó đã được áp vào bản build nào.

Trong mô-đun **DEVSECOPS_SAST_DAST**, mục tiêu không chỉ chạy Semgrep, CodeQL và ZAP mà còn **đọc, xác minh findings, xử lý cảnh báo sai và tích hợp quyết định bảo mật có thể kiểm toán vào CI/CD**. Bài này viết theo hướng thực hành an toàn với dữ liệu tổng hợp và môi trường có quyền kiểm thử.

## 2. Mục tiêu học tập và sản phẩm đầu ra

Hoàn thành bài, người học có thể:

- Phân biệt **security policy**, **scanner ruleset/query pack**, **baseline**, **exception**, **runtime configuration** và **release decision**.
- Thiết kế một quy trình thay đổi chính sách: **đề xuất → phân tích semantic diff → review/phê duyệt → thử nghiệm → kích hoạt → giám sát/rollback**.
- Chốt **policy revision** tại thời điểm đánh giá để tránh thay đổi giữa khi quét và khi phê duyệt.
- Tạo **scan manifest, gate decision record, release approval record** gắn với source SHA, image digest, môi trường và evidence.
- Phân biệt kết luận `PASS`, `FAIL`, `NEEDS_REVIEW`, `BLOCKED`, `WAIVED` mà không coi cảnh báo biến mất là lỗi đã sửa.
- Thiết kế kiểm soát tính toàn vẹn, phân quyền, audit log, thời hạn lưu và cách xử lý emergency override.
- Thử **replay/shadow evaluation** để biết policy mới thay đổi quyết định phát hành thế nào.
- Viết kịch bản kiểm chứng có thể đưa vào CI/CD, bao gồm Semgrep/CodeQL/SARIF, ZAP và bài test theo nghiệp vụ.

**Sản phẩm cuối của một triển khai mẫu** nên có: repository policy được version hóa, lịch sử phê duyệt thay đổi, test suite cho evaluator, scan manifests đã làm sạch, decision records bất biến theo run, dashboard giải thích kết quả và quy trình kiểm tra tính toàn vẹn.

## 3. Bốn lớp phiên bản thường bị gộp nhầm

| Lớp | Định danh nên giữ | Quyết định phần nào? |
|---|---|---|
| **Gate policy** | `policy_id`, `policy_revision`, commit/hash | Ngưỡng chặn, trạng thái, ngoại lệ, các bước bắt buộc |
| **SAST/DAST configuration** | Semgrep ruleset commit, CodeQL pack version, ZAP policy/add-on versions | Công cụ kiểm tra gì và cách phát hiện |
| **Application candidate** | Full source commit, build run ID, image digest | Những bytes ứng dụng nào được phát hành |
| **Runtime environment** | Deployment ID, config revision, flags, route/tenant context | Ứng dụng thực tế được kiểm tra trong điều kiện nào |

Một bản policy `security-policy-12` có thể dùng Semgrep rules `rules-18`, CodeQL queries `query-pack-4` và ZAP scan policy `zap-context-7`. Nâng query pack có thể tạo finding mới dù **gate policy không đổi**. Ngược lại, đổi ngưỡng `HIGH` từ `FAIL` sang `WARN` có thể đổi quyết định dù **không một dòng code hoặc query nào thay đổi**.

### 3.1. Không dùng tên nhánh/tag động làm định danh duy nhất

`main`, `latest`, `staging` hay tên file `policy-current.yml` có thể trỏ tới phiên bản khác. Đối với quyết định cần tái hiện, phải lưu **commit SHA/digest chính xác** của policy và **nội dung policy đã được evaluator nạp**. Tương tự, dùng image digest khi cần chứng minh artifact nào chạy; image tag không đủ.

### 3.2. Scope là thành phần của quy tắc

Thay `include`/`exclude`, bỏ service khỏi `required_modules`, tắt một ZAP context, hoặc thay role dùng để test BOLA có thể làm scan “xanh” mà không sửa code. **Scope/rule configuration changes** phải được xem như thay đổi bảo mật, được version hóa và đưa vào diff review cùng policy.

## 4. Sự kiện chính sách và quyết định phát hành là hai bản ghi khác nhau

**Policy-change record** trả lời: *“Ai sửa điều gì, vì sao, khi nào được duyệt và có hiệu lực?”*. **Release-decision record** trả lời: *“Ở lần đánh giá này, policy nào xét artifact nào, dùng bằng chứng gì và cho kết quả gì?”*.

| Thuộc tính | Policy-change record | Release-decision record |
|---|---|---|
| Danh tính | `policy_change_id` | `decision_id` |
| Đối tượng | Policy repository, config, rule packs | Release candidate và môi trường |
| Version | Old/new policy digest | Policy digest **đã áp** |
| Mốc thời gian | Proposed/reviewed/approved/effective | Evaluated/approved/deployed |
| Người có trách nhiệm | Author, reviewers, policy owner | Automation, security/risk/release approver |
| Evidence | Diff, rationale, tests, shadow evaluation | Reports, scan manifests, triage, exceptions |
| Quyết định | Approve/reject/defer policy change | PASS/FAIL/NEEDS_REVIEW/BLOCKED/WAIVED |
| Audit | Lịch sử và phê duyệt thay đổi | Bằng chứng cho một bản build/đợt triển khai |

Không sửa lại một decision record cũ chỉ vì policy sau này đổi. Bản ghi ở T1 phải tiếp tục cho biết **ở T1 chính sách nào đã được thực thi**, ngay cả khi hiện tại policy đã chuyển từ revision 12 sang 13.

## 5. Chuỗi liên kết cần bảo toàn trong CI/CD

```mermaid
flowchart LR
    P["Policy commit / digest + approval"] --> E["Policy evaluator run"]
    R["Semgrep rules + CodeQL queries + ZAP scan config"] --> S["Scan runs + manifests"]
    C["Source commit + build provenance"] --> A["Immutable artifact digest"]
    A --> D["Deployment + config revision"]
    D --> S
    S --> E
    X["Finding triage + scoped exceptions"] --> E
    E --> O["Decision ID + reason codes + evidence references"]
    O --> U["Release approval / deployment action"]
    U --> L["Audit log + immutable evidence index"]
    P --> L
    S --> L
```

Những mối liên kết phải có **nguồn xác thực phù hợp**. Một manifest tự ghi `image_digest=d2` không đủ nếu deployment controller thực tế chạy `d1`. Báo cáo ZAP nói đã quét staging nhưng không ghi auth context, scope và deployment window thì không đủ cho kết luận một bug phân quyền trên `d2` đã sửa.

**Nguyên tắc:** chụp và lưu **danh tính của input thực tế** ngay trong mỗi job, không dùng biến `CURRENT_POLICY` hoặc `LATEST_REPORT` được tra lại sau nhiều tuần để suy đoán lịch sử.

## 6. Những thay đổi nào phải được quản lý như thay đổi chính sách?

Không chỉ một file `policy.yml` mới ảnh hưởng gate.

| Nhóm thay đổi | Ví dụ | Nguy cơ nếu không lưu vết |
|---|---|---|
| **Ngưỡng và trạng thái** | `HIGH + CONFIRMED` từ FAIL sang WARN | Phát hành lỗi đã xác minh |
| **Mức bằng chứng** | Không còn yêu cầu DAST verification | Kết luận fix dựa chỉ vào SAST |
| **Coverage bắt buộc** | Bỏ `billing-api` khỏi CodeQL | Output 0 findings vì không quét |
| **Baseline** | Tự thêm findings mới vào debt baseline | Hợp thức hóa nợ mới không triage |
| **Rule/query pack** | Tắt Semgrep SQLi rule, đổi CodeQL suite | Mất detection mà dashboard trông sạch |
| **DAST context** | Bỏ authenticated spider hoặc role admin | Không đến được route nhạy cảm |
| **Risk classification** | Đổi data class hoặc ánh xạ severity | Hạ rủi ro không có căn cứ |
| **Exception behavior** | Không kiểm `expires_at` | Ngoại lệ tồn tại vĩnh viễn |
| **CI permissions** | PR được ghi vào policy store | Tự nới gate để tự PASS |
| **Audit/retention** | Xóa sớm report, tắt log quyết định | Không thể giải thích release cũ |
| **Deployment condition** | Bỏ digest/rollout preflight | DAST có thể quét image cũ |

Nên định nghĩa **security-sensitive paths** trong repository và cơ chế ownership phù hợp. Tài liệu về chính sách cũng cần cập nhật khi quyết định thay đổi, nhưng bản thân mô tả không thay enforcement.

## 7. Quy trình thay đổi chính sách có thể kiểm toán

```mermaid
flowchart TD
    A["Đề xuất change ID + lý do"] --> B["Policy diff và đánh giá ảnh hưởng"]
    B --> C["Unit tests + replay/shadow trên scan fixtures"]
    C --> D{"Thay đổi nới điều kiện an toàn?"}
    D -- "Có" --> E["Security/risk owner review độc lập"]
    D -- "Không" --> F["Review theo policy ownership"]
    E --> G{"Approval hợp lệ?"}
    F --> G
    G -- "Không" --> X["REJECTED / NEEDS_CHANGES"]
    G -- "Có" --> H["Publish signed/verified policy revision"]
    H --> I["Effective window và staged rollout"]
    I --> J["CI pin exact revision khi đánh giá"]
    J --> K["Monitor decisions và drift"]
    K --> L["Audit evidence, revert revision nếu cần"]
```

Ở mỗi bước, có thể cần loại phê duyệt khác nhau tùy mức thay đổi. Nới điều kiện bảo vệ của hệ thống chứa dữ liệu nhạy cảm không nên được tự duyệt bởi chính tác giả PR. **Sự phân tách nhiệm vụ** và quy trình khẩn cần được thiết kế theo quyền thực của tổ chức.

### 7.1. Một policy change tối thiểu nên có

1. Mã yêu cầu thay đổi, tác giả, người bảo trợ và phạm vi service/environment.
2. Lý do: giảm false positive, thay tool, sửa bug evaluator, đáp ứng policy mới hay tạm khắc phục sự cố.
3. Diff **ngữ nghĩa**: finding/trạng thái nào đổi PASS ↔ FAIL ↔ REVIEW ↔ BLOCKED?
4. Bằng chứng kiểm thử policy cùng input cũ/mới.
5. Ảnh hưởng tới PR gate, release gate, runtime DAST, baseline và exceptions.
6. Phê duyệt có quyền, thời gian hiệu lực, kế hoạch rollout/rollback.
7. Các việc theo dõi sau: owner, ngưỡng bất thường, ngày review.

## 8. Diff văn bản và diff ngữ nghĩa không giống nhau

Một diff:

```diff
- fail_on:
-   - risk: HIGH
-     confidence: CONFIRMED
+ review_on:
+   - risk: HIGH
+     confidence: CONFIRMED
```

nhìn chỉ vài dòng nhưng thay đổi **FAIL → NEEDS_REVIEW** cho một nhóm findings. Ngược lại, thay thứ tự YAML keys có thể tạo diff văn bản lớn nhưng **không đổi cách quyết định** nếu parser xử lý tương đương.

**Semantic diff** nên trả lời:

- Các input findings mẫu nào thay kết quả gate?
- Trạng thái nào trở nên dễ thông qua hơn hoặc nghiêm ngặt hơn?
- Module/role/route mới được thêm hay loại khỏi coverage?
- Policy change có ảnh hưởng riêng cho staging, production hoặc một artifact family không?
- Có ngoại lệ mới, TTL dài hơn hoặc owner approval bị nới không?
- Rule/query changes khiến một số logical findings không còn được thấy không?

### 8.1. Ví dụ bảng semantic diff

| Ca test | Policy rev 12 | Policy rev 13 | Rà soát |
|---|---|---|---|
| `HIGH + CONFIRMED`, production | FAIL | NEEDS_REVIEW | **Nới điều kiện**, yêu cầu phê duyệt |
| `CRITICAL + CONFIRMED`, production | FAIL | FAIL | Không đổi |
| `HIGH + NEEDS_VALIDATION` | NEEDS_REVIEW | NEEDS_REVIEW | Không đổi |
| CodeQL thiếu module bắt buộc | BLOCKED | PASS | **Không chấp nhận** nếu không có giải thích và kiểm soát tương đương |
| Low confirmed ở public asset | PASS + ticket | PASS + ticket | Không đổi |

Chính sách tốt không chỉ có thay đổi ở mã nguồn mà còn có **bảng khác biệt kết quả** trên fixtures có phiên bản, được lưu trong record thay đổi.

## 9. Xác định “ngày có hiệu lực” đúng theo hệ thống triển khai

Một policy có thể được merge, approved, publish, loaded và **có hiệu lực** ở các thời điểm khác nhau:

| Mốc | Ý nghĩa |
|---|---|
| `proposed_at` | Yêu cầu được tạo |
| `approved_at` | Reviewer có quyền đã chấp thuận |
| `published_at` | Artifact policy được đưa vào kho được tin cậy |
| `effective_from` | Thời điểm hoặc điều kiện hệ thống bắt đầu sử dụng revision |
| `evaluated_at` | Quality gate thực sự dùng policy để đánh giá |
| `superseded_at` | Revision bị thay bởi revision mới |
| `revoked_at` | Revision bị thu hồi theo quy trình |

Ghi thời gian UTC theo ISO-8601 và **revision hash thực được load**, không chỉ lấy `effective_from` dự kiến. Đồng hồ của CI và các hệ thống có thể lệch; audit nên bảo toàn timestamp từng hệ thống và nguồn tin cậy, không chỉ dựa vào thứ tự chuỗi log.

### 9.1. Tại sao cần pin policy trong một quyết định?

Giả sử scan bắt đầu theo policy rev 12, nhưng trước khi evaluator chạy thì `policy-current.yml` trỏ sang rev 13. Nếu CI không pin revision, một report có thể bị xét bằng chính sách **khác với chính sách được preview khi bắt đầu release**. Một quyết định phải ghi chính xác **policy digest** mà evaluator đã sử dụng, và pipeline nên xác định quy tắc chọn policy cho toàn bộ release attempt.

## 10. Chính sách có hiệu lực và release candidate phải được đóng băng hợp lý

Một cơ chế thực tế:

1. CI nhận **release candidate ID** và Git source SHA.
2. Build tạo artifact digest; deployment staging xác minh đúng digest và config revision.
3. Pipeline lấy **approved policy revision** từ nguồn đáng tin và ghi digest/approval reference.
4. Các scanner chạy với **version config/ruleset xác định**.
5. Gate đánh giá bộ evidence và policy đã chụp; bản ghi kết quả lưu chính các revision đó.
6. Nếu policy hoặc candidate đổi trong quá trình xử lý, **không sửa âm thầm record cũ**: tạo lần đánh giá mới, ghi quan hệ `supersedes` nếu hợp lệ.

**Lưu ý:** chính sách có thể có yêu cầu khẩn mới xuất hiện giữa một đợt phát hành. Tổ chức cần định nghĩa trường hợp phải **re-evaluate** theo policy mới, đặc biệt khi có lỗ hổng Critical hoặc incident. Pin revision giúp minh bạch lịch sử, **không có nghĩa bỏ qua quy định bảo mật mới có hiệu lực**.

## 11. Tách policy-as-code khỏi code ứng dụng không đáng tin

Nếu một PR có thể cùng lúc:

- thêm một sink nguy hiểm,
- thay `risk_tier=HIGH` thành `LOW` trong policy,
- tắt Semgrep rule liên quan,
- sửa script import SARIF,
- sửa `exceptions.yml` để tự phê duyệt,

thì quality gate có nguy cơ bị vô hiệu hóa ngay trong PR mà lẽ ra nó phải kiểm tra.

**Mô hình quyền nên có:**

| Thành phần | Nguồn/kiểm soát |
|---|---|
| Policy chuẩn | Protected branch/repository hoặc approved immutable artifact |
| Ruleset | Commit/tag có kiểm soát, pin SHA/digest/version |
| Policy evaluator | Trusted CI job/runner, version cố định |
| Approval store | Kênh có phân quyền, không tin nội dung PR tự khai |
| PR scan | Quyền tối thiểu, không tiếp cận credential production |
| Release decision | Job có quyền xác thực evidence, ghi record append-only |
| Artifact/deployment provenance | CI registry + deployment controller/attestation |

**CODEOWNERS**, branch protection và review workflows có thể là các lớp hỗ trợ; phải kiểm tra chúng **thực sự được enforcement**. Một file có tên `CODEOWNERS` mà branch vẫn cho bypass không đủ bảo vệ chính sách.

## 12. Tách thay đổi policy khỏi thay đổi scanner ruleset

Semgrep, CodeQL và ZAP cung cấp **bằng chứng**, còn gate policy quyết định **cách xử lý**. Có ba kiểu thay đổi:

1. **Policy-only:** thay `HIGH + CONFIRMED` từ FAIL sang REVIEW; cùng report nhưng decision khác.
2. **Detector-only:** thêm CodeQL query hoặc Semgrep rule; cùng code xuất hiện finding mới.
3. **Combined:** đổi ruleset và ngưỡng gate cùng lúc; khó phân biệt nguyên nhân nếu không dual-run.

Khi detector thay đổi, phải ghi **old/new tool và rule versions**, coverage, kết quả so trên cùng source commit và phân loại `NEWLY_DETECTED` (lần đầu công cụ thấy) với `NEWLY_INTRODUCED` (code mới tạo). Không gán mọi cảnh báo mới do rule upgrade cho developer của PR hiện tại.

### 12.1. Quy tắc vàng cho lần chuyển đổi lớn

**Giữ một biến thay đổi tại một thời điểm khi có thể**: chạy policy mới trên evidence cũ, hoặc chạy ruleset mới trên cùng code nhưng giữ policy hiện tại, rồi đối chiếu. Nếu bắt buộc thay cùng lúc, lưu kết quả theo ma trận bốn tổ hợp để người review biết nguyên nhân đổi quyết định.

## 13. Shadow evaluation: thử policy mới mà chưa ảnh hưởng release thật

**Shadow evaluation** chạy **policy đề xuất trên cùng evidence** với policy đang có hiệu lực, nhưng **không dùng kết quả shadow để thông qua bản phát hành**. Điều này giúp phát hiện việc nới hoặc siết gate ngoài dự kiến.

```text
evidence set E-1042 (được chụp và kiểm tra hash)
  ├─ evaluator(policy rev 12, E-1042) → FAIL [SEC-201]
  └─ evaluator(policy rev 13, E-1042) → PASS
                                      └─ delta phải được review
```

Các số liệu cần xem:

- Bao nhiêu decisions chuyển `FAIL → PASS`, `BLOCKED → PASS` hoặc `NEEDS_REVIEW → PASS`?
- Bao nhiêu finding Critical/High được phép đi qua vì thay ngưỡng?
- Bao nhiêu false positives được giảm nhưng có **evidence và scope**?
- Thời gian review, tỉ lệ blocked scans, độ bao phủ có thay đổi không?
- Ảnh hưởng riêng theo service, dữ liệu nhạy cảm, môi trường và policy exceptions.

**Không replay những báo cáo thiếu integrity hoặc scope** rồi coi delta là thực trạng. Shadow evaluation chứng minh **tác động của policy trên tập evidence đó**, không bảo đảm policy mới an toàn với tất cả tình huống tương lai.

## 14. Bộ test hồi quy cho chính sách cần nằm cùng policy revision

Một policy change không nên chỉ có reviewer xem diff. Cần **unit/contract tests cho evaluator**:

| Test ID | Evidence đầu vào | Kỳ vọng |
|---|---|---|
| `POL-01` | `CRITICAL + CONFIRMED`, không ngoại lệ | FAIL |
| `POL-02` | `HIGH + CONFIRMED`, production | FAIL theo policy mẫu |
| `POL-03` | `HIGH + NEEDS_VALIDATION` | NEEDS_REVIEW/hold |
| `POL-04` | Semgrep báo cáo lỗi hoặc report hash sai | BLOCKED |
| `POL-05` | CodeQL database thiếu module bắt buộc | BLOCKED |
| `POL-06` | ZAP chỉ tới `/login`, route cần auth chưa test | BLOCKED nếu DAST required |
| `POL-07` | Exception đúng scope nhưng hết hạn | Không được waive; xử lý finding |
| `POL-08` | Exception của staging áp cho production | Không hợp lệ |
| `POL-09` | Legacy Critical có baseline nhưng chưa accepted risk | Không tự PASS release |
| `POL-10` | Same finding sau refactor đổi line number | Matching review, không coi đã fixed |
| `POL-11` | Scanner ruleset thay đổi, xuất finding mới trên code cũ | Phân loại newly detected |
| `POL-12` | Policy chưa approved hoặc revoked | BLOCKED khi evaluator cố dùng |
| `POL-13` | Trong lần đánh giá policy digest đổi ngoài dự kiến | Re-evaluate, không ghi đè kết quả |
| `POL-14` | Low/Info không vi phạm hard policy, đầy đủ bằng chứng | PASS + ticket theo SLA |

Ngưỡng và xử lý `NEEDS_REVIEW` phải phù hợp **phạm vi PR/release**; bảng chỉ là **hợp đồng minh họa**, không phải mặc định của mọi tổ chức. Trong triển khai thật, evaluator phải đọc policy revision chứ không hard-code một hệ quy tắc khác.

## 15. Mẫu policy-as-code có version và điều kiện hiệu lực

```yaml
# Schema chính sách NỘI BỘ minh họa, không phải config trực tiếp của CI.
policy_id: devsecops-security-gates
revision: security-policy-13
source_commit: "<FULL_POLICY_COMMIT_SHA>"
content_digest: "sha256:<POLICY_DIGEST>"
owner: appsec-policy-team
scope:
  stages: [pull_request, release]
  services: [orders-api, billing-api, customer-ui]
  environments: [isolated-staging, production]
effective:
  from: "2026-12-10T00:00:00Z"
  mode: approved_revision_only
required:
  - source_sha_verified
  - scanner_execution_and_coverage_valid
  - report_integrity_verified
release_required:
  - artifact_build_provenance_verified
  - deployed_digest_verified
  - stable_rollout
  - authorized_dast_context_and_api_tests
rules:
  - when: {risk: CRITICAL, confidence: CONFIRMED}
    then: FAIL
  - when: {risk: HIGH, confidence: CONFIRMED}
    then: FAIL
  - when: {risk: HIGH, confidence: NEEDS_VALIDATION}
    then: NEEDS_REVIEW
on_missing_identity_or_required_scan: BLOCKED
exceptions:
  approved_store_only: true
  require_scope_and_expiry: true
audit:
  record_policy_digest: true
  record_decision_and_reasons: true
  record_report_digests: true
```

**Đây là một schema tự thiết kế để học**, không phải chính sách mà Semgrep, CodeQL, ZAP hay một CI provider hiểu ngay. Muốn hoạt động phải có **parser, schema validator, policy evaluator và enforcement**. Các trường `content_digest` và `source_commit` do pipeline có quyền xác minh tạo/đối chiếu; không tin một digest tự khai nếu không kiểm tra bytes tương ứng.

## 16. Ví dụ hồ sơ yêu cầu thay đổi policy

```yaml
change_id: POL-CHANGE-204
policy_id: devsecops-security-gates
from_revision: security-policy-12
to_revision: security-policy-13
old_policy_digest: "sha256:<OLD_POLICY_DIGEST>"
new_policy_digest: "sha256:<NEW_POLICY_DIGEST>"
author: platform-security-engineer
reason: "Reduce reviewed false positives without reducing required coverage."
affected_scope:
  stage: pull_request
  services: [customer-ui]
semantic_diff:
  decisions_changed:
    fail_to_pass: 0
    fail_to_review: 0
    review_to_pass: 12
  source_evidence_set: "policy-fixtures/E-1042"
  evidence_digest: "sha256:<EVIDENCE_SET_DIGEST>"
security_review:
  reviewer: appsec-policy-owner
  approval_ref: "approvals/POL-CHANGE-204"
  status: APPROVED
effective_from: "2026-12-10T00:00:00Z"
rollback_revision: security-policy-12
monitor_until: "2026-12-17T00:00:00Z"
```

**Lưu ý:** các số lượng và timestamp chỉ là ví dụ; không phải kết quả kiểm thử thật. `status: APPROVED` trong YAML tự khai **không đủ chứng minh** có người phê duyệt: evaluator phải đối chiếu với nguồn approval có quyền, revision/digest và điều kiện phát hành.

## 17. Manifest của một lần scan: dữ liệu phải gắn với đúng nguồn

SAST và DAST có đặc tính khác nhau:

| Thuộc tính | Semgrep/CodeQL (SAST) | OWASP ZAP/API/browser tests (DAST) |
|---|---|---|
| Đối tượng gốc | Source tree/commit, language, build DB | URL/runtime, artifact digest, deployment |
| Version detector | Semgrep rules/CodeQL packs | ZAP version/add-ons/config/context |
| Phạm vi | Files/modules/queries | Origins, endpoints, methods, auth role/tenant |
| Bằng chứng | Rule ID, locations, taint/call trace, SARIF/JSON | Request/response, HTTP behavior, oracle |
| Rủi ro thiếu dữ liệu | Excluded module, missing CodeQL DB | Login failed, crawler không đi tới route |
| Định danh báo cáo | `scan_run_id` + hash + source SHA | `scan_run_id` + hash + target/deploy identity |

**Không dùng một file kết quả không có provenance** để xác nhận chính sách release đã áp đúng. Cần manifest đi kèm kết quả (có thể do CI tạo), được đối chiếu với nguồn thực.

### 17.1. Ví dụ scan manifest JSON

```json
{
  "schemaVersion": "1.0",
  "scanRunId": "security-scan-1042",
  "service": "orders-api",
  "sourceSha": "<SOURCE_COMMIT_SHA>",
  "sourceTreeClean": true,
  "build": {
    "runId": "build-1042",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "provenanceRef": "build-attestations/build-1042"
  },
  "deployment": {
    "id": "staging-deploy-1042",
    "environment": "isolated-staging",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "configRevision": "cfg-47",
    "rolloutVerified": true
  },
  "scanners": [
    {
      "name": "Semgrep",
      "version": "<PINNED_SEMGREP_VERSION>",
      "rulesetRef": "security-rules-18",
      "status": "completed",
      "requiredCoverageMet": true,
      "reportRef": "reports/semgrep-1042.json",
      "reportSha256": "<SEMGREP_REPORT_HASH>"
    },
    {
      "name": "CodeQL",
      "version": "<PINNED_CODEQL_VERSION>",
      "queryPackRef": "codeql-java-security-4",
      "status": "completed",
      "requiredCoverageMet": true,
      "reportRef": "reports/codeql-1042.sarif",
      "reportSha256": "<CODEQL_REPORT_HASH>"
    },
    {
      "name": "OWASP ZAP",
      "version": "<PINNED_ZAP_VERSION>",
      "scanContextRef": "staging-context-7",
      "status": "completed",
      "requiredCoverageMet": true,
      "reportRef": "reports/zap-1042.json",
      "reportSha256": "<ZAP_REPORT_HASH>"
    }
  ]
}
```

**Manifest không là sự thật chỉ vì đã được lưu trong JSON.** Cần kiểm tra report hash, artifact/provenance, trạng thái deployment, ruleset, scope và kết quả actual của jobs. Với release chỉ có SAST, không gắn `requiredCoverageMet=true` cho DAST chưa chạy; ghi rõ DAST là `NOT_ASSESSED` nếu chưa đến stage.

## 18. SARIF và finding IDs: cần lưu cả kết quả lẫn bối cảnh

**SARIF** là định dạng trao đổi kết quả static analysis, thường được dùng trong hệ sinh thái CodeQL và có thể được Semgrep xuất tùy mode/version. Các trường như `ruleId`, `locations`, `partialFingerprints` và code flows (nếu có) giúp đọc findings.

Tuy nhiên:

- Một SARIF file thường **không tự chứa mọi thông tin policy và deployment**.
- `baselineState` của một producer/host có thể theo baseline **khác** debt baseline nội bộ.
- Line/path/fingerprint có thể đổi sau refactor; không tự coi finding “mất” là đã sửa.
- Một finding có thể được gộp với DAST observation thành logical issue, nhưng cần đối chiếu **source–sink, build identity, route/actor và bằng chứng**, không chỉ tên rule.
- Nhãn severity hoặc confidence từ scanner là **input cho triage**, không thay risk policy.

Quyết định phát hành nên tham chiếu **logical finding ID** do hệ thống triage quản lý và **occurrence IDs** từ từng scan, để không xóa lịch sử khi source file/line đổi.

## 19. Mô hình quyết định phát hành: một record tối thiểu phải có gì?

Một **release decision record** nên đủ trả lời **ai/điều gì đã quyết định, theo policy nào, trên candidate nào, vào lúc nào, dựa trên evidence nào, có exceptions nào**.

| Nhóm thông tin | Trường nên lưu |
|---|---|
| Identity | Decision ID, release candidate ID, source SHA, artifact digest |
| Environment | Stage, deployment ID, config revision, target URL/scope đã kiểm tra |
| Policy | Policy ID, revision, content digest, effective window, approval ref |
| Scanners | Tool/ruleset versions, scan run IDs, report hashes, statuses, coverage |
| Findings | Blocking issue IDs, risk/confidence, baseline state, dispositions |
| Exceptions | Exception IDs, scope, approver, expiration, residual risk |
| Decision | PASS/FAIL/NEEDS_REVIEW/BLOCKED/WAIVED, lý do, rule IDs |
| Actors | Evaluator identity/version, approver, separation-of-duties validation |
| Timing | Evaluated at, approved at, deployed at, policy effective context |
| Integrity | Record digest/signature reference, storage location, supersession links |

### 19.1. Khác nhau giữa gate result, approval và deployment

**Gate `PASS`** chứng minh input và điều kiện chính sách của stage được thỏa ở thời điểm đánh giá. **Release approval** là quyền cho phát hành theo quy trình (có thể đòi product/ops sign-off). **Deployment completed** chứng minh bước thực thi rollout ở môi trường đích đã hoàn tất. Ba sự kiện này nên được ghi riêng, liên kết bằng ID và digest, không trộn thành một trường `released=true`.

## 20. Ví dụ bản ghi kết luận release

```json
{
  "schemaVersion": "1.0",
  "decisionId": "release-decision-2026-1042",
  "candidate": {
    "service": "orders-api",
    "sourceSha": "<FULL_SOURCE_SHA>",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "buildRunId": "build-1042"
  },
  "target": {
    "environment": "isolated-staging",
    "deploymentId": "staging-deploy-1042",
    "configRevision": "cfg-47"
  },
  "policy": {
    "id": "devsecops-security-gates",
    "revision": "security-policy-13",
    "contentDigest": "sha256:<POLICY_DIGEST>",
    "approvalRef": "approvals/POL-CHANGE-204"
  },
  "evidence": {
    "manifestRef": "security-scan-1042",
    "manifestDigest": "sha256:<SCAN_MANIFEST_HASH>",
    "requiredCoverageMet": true
  },
  "result": {
    "status": "FAIL",
    "reasonCodes": ["CONFIRMED_CROSS_TENANT_ACCESS"],
    "blockingFindingIds": ["SEC-201"],
    "exceptionIdsApplied": [],
    "nextAction": "Fix owner/tenant guard, rebuild and rerun security tests"
  },
  "evaluator": {
    "identity": "trusted-ci-policy-evaluator",
    "version": "evaluator-4",
    "evaluatedAt": "2026-12-11T09:40:00Z"
  },
  "audit": {
    "recordDigest": "sha256:<DECISION_RECORD_HASH>",
    "appendOnlyEventRef": "audit/events/decision-1042"
  }
}
```

Tất cả ID, SHA placeholder và timestamps là **dữ liệu giả**. `recordDigest` cần tính trên biểu diễn canonical có quy tắc rõ (ví dụ trước khi thêm trường digest hoặc sử dụng enveloping signature), tránh **hash tự tham chiếu**. Nếu tính hash của JSON chứa chính `recordDigest` mà không có quy ước, sẽ không xác định được bytes nào đã được ký/hash.

**Đặc biệt:** đây là record **FAIL**, vì finding đã được xác minh; nó không phải “bản phát hành thành công”. Các quyết định sau có thể tạo record riêng sau khi sửa, không chỉnh record FAIL cũ để thành PASS.

## 21. Lưu dấu bất biến: append-only và chữ ký giải quyết những gì?

Một kho record cần đủ tin cậy để ngăn hoặc phát hiện chỉnh sửa âm thầm:

| Cơ chế | Giúp gì? | Giới hạn |
|---|---|---|
| **Hash report/manifest** | Phát hiện bytes đổi khi so với hash đã tin | Ai có quyền sửa cả file và hash có thể sửa đồng thời |
| **Signature/attestation** | Ràng buộc dữ liệu với danh tính khóa/người ký đã xác minh | Cần quản lý khóa, trust root, rotation |
| **Append-only audit store** | Giữ lịch sử thay vì ghi đè | Quyền admin có thể vẫn cần kiểm soát/giám sát |
| **WORM/object lock** | Hạn chế xóa/sửa trong retention window | Cần cấu hình đúng, quyền phù hợp |
| **External timestamp/log** | Hỗ trợ chứng minh sự kiện đã tồn tại tại mốc thời gian | Cần xem độ tin cậy và cơ chế đồng bộ |
| **RBAC/separation of duties** | Hạn chế người thay policy tự duyệt release | Phải kiểm tra permission thực, break-glass |
| **Audit integrity checks** | Phát hiện thiếu/đứt chuỗi evidence | Không bảo đảm bản ghi đầu tiên đã đúng sự thật |

**Hash không chứng minh nguồn gốc.** Một kết quả có thể giữ nguyên bytes nhưng đã được tạo từ scanner chạy sai commit. Vì vậy tính toàn vẹn phải đi cùng **provenance, quyền và kiểm chứng đối tượng**.

### 21.1. Có thể dùng hash chain nhưng phải hiểu mô hình đe dọa

Trong một event log append-only, mỗi sự kiện có thể chứa `previous_event_digest` và `event_digest`. Việc sửa/xóa ở giữa sẽ phá chuỗi **nếu đầu mút tin cậy được giữ ở nơi độc lập**. Nếu kẻ tấn công có thể sửa toàn bộ log và thay luôn root/latest hash, hash chain tự thân không ngăn được tấn công. Không nên tuyên bố “chống sửa tuyệt đối”.

## 22. Timestamp, race condition và sự thay đổi trong lúc đánh giá

Một release decision không phải sự kiện diễn ra tức thời:

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as Trusted CI
    participant Pol as Policy registry
    participant Dep as Deployment controller
    participant Scan as SAST/DAST jobs
    participant Audit as Audit store
    Dev->>CI: Request release candidate c2
    CI->>Pol: Resolve approved policy digest P13
    Pol-->>CI: P13 + approval/effective metadata
    CI->>CI: Build image digest d2 + provenance
    CI->>Dep: Deploy d2 to isolated staging
    Dep-->>CI: Verified stable rollout d2/config k2
    CI->>Scan: Run Semgrep/CodeQL/ZAP with pinned configs
    Scan-->>CI: Reports + scan manifests + integrity hashes
    CI->>CI: Evaluate evidence with exact P13
    CI->>Audit: Append decision ID, P13, d2, evidence, status
    Audit-->>CI: Durable audit reference
    CI-->>Dev: Gate result + reasons + next action
```

### 22.1. Các kiểu race cần ngăn

1. **Policy drift:** evaluator đọc file policy mutable sau khi scan xong.
2. **Artifact drift:** image tag trỏ sang digest khác giữa khi kiểm tra và deploy.
3. **Deployment drift:** DAST chạy trong rolling update, scan nhiều replicas khác bản.
4. **Evidence drift:** report bị ghi đè từ job rerun và gate vô tình đọc report mới.
5. **Exception drift:** ngoại lệ hết hạn hoặc bị revoke trong lúc release đang chờ duyệt.
6. **Approval drift:** approver đã duyệt policy cũ nhưng pipeline áp digest mới.

Đối sách là **pin/digest inputs**, kiểm tra khoảng thời gian và điều kiện hiệu lực, dùng IDs cho từng attempt, kiểm tra trạng thái ngay trước promotion và tạo **evaluation/approval mới khi input có ý nghĩa thay đổi**. Không “sửa trực tiếp” record cũ để che drift.

## 23. Quy tắc quyết định an toàn: preflight trước risk

Một evaluator phải phân biệt:

| Trạng thái | Tại sao phát sinh? | Hành động |
|---|---|---|
| **PASS** | Required evidence hợp lệ, policy được duyệt, không có finding chặn không được miễn | Cho qua stage tương ứng, lưu evidence |
| **FAIL** | Có finding vi phạm ngưỡng hoặc hard policy được xác minh | Chặn và tạo remediation action |
| **NEEDS_REVIEW** | Độ tin cậy/risk/exception chưa đủ để tự động kết luận | Review bắt buộc hoặc hold theo policy |
| **BLOCKED** | Source/digest/policy/coverage/report integrity/scan không hợp lệ | Không dùng output để cho qua |
| **WAIVED** | Ngoại lệ có hiệu lực đúng scope và được phê duyệt | Chỉ cho qua điều kiện cụ thể, không coi bug đã sửa |
| **NOT_ASSESSED** | Route/module/role không được kiểm tra | Hiển thị là gap, không coi “0 vulnerabilities” |

Nếu policy chưa được approve, CodeQL DB thiếu module, ZAP chỉ nhận `401` cho route bắt buộc hoặc scan báo cáo sai digest, **không có bằng chứng để PASS**; tình huống là `BLOCKED`. Một lỗi thực được xác minh là `FAIL`. Reviewer chưa thể kết luận một alert mơ hồ là `NEEDS_REVIEW`, với deadline và hành động cụ thể.

## 24. Pseudocode chọn policy được tin cậy và tạo decision

```python
# Pseudocode có chủ đích: các registry/stores là dịch vụ tin cậy
# mà CI dự án phải triển khai; KHÔNG phải script chạy độc lập.
def evaluate_release(candidate, evidence, policy_registry, approval_store,
                     deployment_controller, audit_store):
    policy = policy_registry.resolve_effective_approved(
        candidate.service,
        candidate.environment,
        candidate.evaluation_time,
    )
    if policy is None:
        return audit_store.record_blocked(
            candidate, reason="NO_APPROVED_EFFECTIVE_POLICY"
        )

    if not policy_registry.verify_digest_and_approval(policy):
        return audit_store.record_blocked(
            candidate, reason="POLICY_INTEGRITY_OR_APPROVAL_FAILED"
        )

    if not deployment_controller.verify_digest_and_config(
        candidate.deployment_id,
        candidate.artifact_digest,
        candidate.config_revision,
    ):
        return audit_store.record_blocked(
            candidate, reason="RUNTIME_TARGET_MISMATCH"
        )

    if not evidence.reports_valid or not evidence.required_coverage_met:
        return audit_store.record_blocked(
            candidate, reason="INVALID_OR_INCOMPLETE_SECURITY_EVIDENCE"
        )

    # Đọc finding dispositions và exceptions từ nguồn được phân quyền.
    dispositions = approval_store.verified_dispositions(
        evidence.logical_finding_ids, candidate, policy.revision
    )
    result = policy.evaluate(evidence, dispositions)

    # Bản ghi chứa đúng digest/revision của mọi input đã được nạp.
    # Audit store thực tế phải bảo đảm durability, access control, integrity.
    decision = audit_store.append_decision(
        candidate=candidate,
        policy_id=policy.id,
        policy_revision=policy.revision,
        policy_digest=policy.digest,
        evidence_manifest_digest=evidence.manifest_digest,
        result=result,
    )
    return decision
```

**Không dùng code này làm policy engine production.** Ví dụ chưa xử lý race/revocation khi ghi, chữ ký, clock skew, multi-replica, tất cả trạng thái approval, multi-tenant contexts và retry idempotency. Production cần **schema validation, policy tests, authorization, durable audit writes và revalidation trước promotion**.

### 24.1. Không được “đổi PASS” nếu ghi audit thất bại

Nếu chính sách đòi **audit decision trước khi phê duyệt release**, việc policy evaluator trả PASS nhưng kho audit không ghi được phải dẫn tới **BLOCKED theo quy tắc**, không âm thầm triển khai. Trình tự transaction và retry/idempotency phải được thiết kế; không sinh hai record khác nghĩa cho cùng attempt nếu chỉ retry network.

## 25. Ngoại lệ: thay đổi quyết định mà không giả vờ đã sửa lỗ hổng

**Accepted risk** khác **false positive** và khác **temporary bypass**:

| Loại | Bản chất | Điều cần ghi |
|---|---|---|
| `FALSE_POSITIVE` | Giả định scanner sai trong phạm vi đã review | Code/runtime evidence, reviewer, scope, review expiry |
| `ACCEPTED_RISK` | Lỗ hổng thật còn tồn nhưng có phê duyệt rủi ro | Owner có quyền, business rationale, residual risk, TTL |
| `TEMPORARY_BYPASS` | Một yêu cầu gate không thể áp trong tình huống khẩn có kiểm soát | Phạm vi, approval, TTL rất rõ, kiểm tra bù và retest |
| `MITIGATED` | Có biện pháp giảm rủi ro nhưng root cause còn | Mitigation, effectiveness, hạn sửa nguyên nhân |
| `FIXED_VERIFIED` | Fix đã được kiểm tra trên đúng source/artifact và behavior | Tests, deployments, scan evidence, closure |

**Lưu ý:** mỗi exception là một quyết định có thể ảnh hưởng release. Cần coi **tạo/sửa/hủy exception** là sự kiện cần audit và phê duyệt đúng vai trò. Không cho một actor của PR thay đổi record ngoại lệ đã duyệt rồi tự dùng nó để bypass gate.

### 25.1. Ví dụ bản ghi ngoại lệ

```yaml
exception_id: SEC-EX-042
type: ACCEPTED_RISK
finding_id: SEC-417
scope:
  service: orders-api
  environment: isolated-staging
  allowed_artifact_lineage: "reviewed-staging-builds"
  affected_endpoint: "GET /api/legacy-report"
reason: "Staging-only legacy report is isolated pending replacement."
residual_risk: "Confirmed access weakness remains inside isolated workflow."
mitigations:
  - "feature disabled for unapproved roles"
approver: authorized-risk-owner
approval_ref: "risk-approvals/SEC-EX-042"
approved_at: "2026-12-11T08:00:00Z"
expires_at: "2026-12-20T08:00:00Z"
revalidate_if:
  - external_route_enabled
  - data_classification_changed
  - auth_model_changed
```

Đây là ví dụ **không có hiệu lực thật**. Dòng `approver: authorized-risk-owner` không đủ chứng minh phê duyệt; gate phải kiểm tra approval reference, phạm vi, thời gian và **trạng thái thu hồi** từ hệ thống có quyền. Ngoại lệ staging **không tự áp dụng production**.

## 26. Quy trình emergency override và break-glass

Có tình huống khẩn như khắc phục một sự cố nghiêm trọng cần phát hành nóng, trong khi một scanner hoặc audit service đang lỗi. **Break-glass không phải tắt vĩnh viễn gate**; quy trình nên bao gồm:

1. **Sự kiện đủ điều kiện**: incident ID, mức khẩn, vì sao không thể chờ pipeline bình thường.
2. **Phạm vi tối thiểu**: service, artifact digest, environment, một release attempt hoặc khoảng thời gian ngắn.
3. **Đồng ý có thẩm quyền**: người/nhóm được ủy quyền; có thể yêu cầu hai người phê duyệt tùy quy định.
4. **Kiểm soát bù trừ**: review bằng tay, scan khác, staged deployment, hạn chế rollout, giám sát.
5. **Dấu vết không thể bỏ qua**: audit event chứa lý do, approver, điều kiện bị bypass, hạn, reference.
6. **Post-release verification**: chạy lại phép kiểm bị bỏ qua và xử lý findings.
7. **Tự hết hiệu lực**: không mang override sang release khác hay environment khác.

### 26.1. Nếu chính audit store lỗi thì sao?

Một chính sách có thể yêu cầu **không phát hành khi không thể lưu bằng chứng**. Nếu doanh nghiệp có đường emergency riêng, cần **kênh ghi sự kiện thay thế đã được phê duyệt và có khả năng đối soát sau**, chứ không tự cho `PASS` khi service log không hoạt động. Khi không có con đường đáng tin và được ủy quyền, gate phải **BLOCKED**.

## 27. Cùng một policy revision nhưng khác môi trường có thể khác quyết định

Policy thường chứa các điều kiện theo **stage, asset và environment**:

| Candidate | Bằng chứng | Policy condition | Kết quả minh họa |
|---|---|---|---|
| PR của customer-ui | New `MEDIUM + NEEDS_VALIDATION` | PR review theo SLA | NEEDS_REVIEW |
| Release staging | DAST thiếu session nhưng DAST required | Coverage mandatory | BLOCKED |
| Release production | `HIGH + CONFIRMED` trên API khách hàng | Ngưỡng production | FAIL |
| Release staging có `SEC-EX-042` hợp lệ | Finding nằm đúng scope ngoại lệ | Approved exception | WAIVED cho điều kiện đó |
| Release production với cùng `SEC-EX-042` | Ngoại lệ chỉ cho staging | Scope mismatch | Không được waive; xét theo risk |
| Canary rollout d2 | DAST chỉ quét một replica d1 | Deployment identity incomplete | BLOCKED hoặc scan riêng từng phiên bản |

Một bản **release decision** phải ghi environment và stage đầy đủ. Không được dùng `PASS` của PR source-only để suy `PASS` production runtime, hoặc dùng report từ staging có auth/config khác để khẳng định mọi tác động production đều đã kiểm tra.

## 28. Rollback cũng là một quyết định có dấu vết

Trong vận hành, không chỉ **triển khai lên phiên bản mới** cần record; **rollback** cũng có rủi ro:

- Bản rollback có thể chứa lỗ hổng đã được sửa trong bản mới.
- Database migration có thể không tương thích với image cũ.
- Policy/ruleset có thể đã thay đổi kể từ lần release trước.
- Feature flag và secret rotation có thể làm bối cảnh khác.

Vì vậy rollback record cần **from/to artifact digest**, lý do, operator, timestamp, target config và risk review theo chính sách. Không đơn giản lấy `old release PASSED` làm bằng chứng mọi điều kiện hiện tại vẫn đúng.

### 28.1. “Quyết định cũ” không phải phê duyệt vĩnh viễn

Một finding Critical mới được công bố hoặc một ranh giới tenant vừa thay đổi có thể khiến bản image từng được thông qua không còn phù hợp. Cần có cơ chế kích hoạt **re-evaluation** dựa trên sự kiện có ý nghĩa, trong đó quyết định cũ vẫn được lưu và không bị viết lại.

## 29. Những sự kiện phải được ghi trong audit trail

| Event type | Khi nào phát sinh? | Dữ liệu tối thiểu |
|---|---|---|
| `POLICY_CHANGE_PROPOSED` | Có PR/đề xuất chính sách | Change ID, author, old/new refs |
| `POLICY_CHANGE_APPROVED` | Được reviewer đủ quyền chấp thuận | Approver, approval ref, digest |
| `POLICY_REVISION_EFFECTIVE` | Revision được kích hoạt | Policy digest, effective time, scope |
| `RULESET_CHANGED` | Cấu hình SAST/DAST thay đổi | Old/new rule/query/context refs |
| `SCAN_STARTED/COMPLETED` | Công cụ chạy | Scan ID, source/deployment identity, status |
| `GATE_EVALUATED` | Evaluator đưa ra kết luận | Decision ID, policy, evidence, reasons |
| `GATE_REVIEWED` | Người có quyền review kết luận | Reviewer, disposition, rationale |
| `EXCEPTION_APPROVED/REVOKED` | Ngoại lệ thay đổi | Exception ID, scope, TTL, approver |
| `RELEASE_APPROVED/REJECTED` | Quyết định phát hành | Candidate, decision ref, owner |
| `DEPLOYMENT_STARTED/COMPLETED` | Thực thi release | Environment, digest, deployment ID |
| `ROLLBACK_EXECUTED` | Quay về bản cũ | From/to digest, reason, risk review |
| `EVIDENCE_ACCESS/EXPORT` | Truy cập bằng chứng nhạy cảm khi policy yêu cầu | Actor, resource, purpose |

Không phải mọi event đều cần chứa toàn bộ report. **Tham chiếu bất biến + digest + nguồn tin cậy** thường tốt hơn sao chép raw HTTP payload hoặc SARIF vào audit log. Nếu phải giữ raw evidence, sử dụng kho riêng có quyền hạn chế và retention.

## 30. Tối thiểu hóa dữ liệu và thời hạn lưu

Bằng chứng bảo mật có thể chứa:

- Snippet source có secret hard-coded.
- Header `Authorization`, `Cookie`, session IDs, signed URL.
- Body HTTP chứa PII, tài khoản hoặc dữ liệu thanh toán.
- Thông tin hạ tầng nội bộ từ lỗi/debug output.
- Tên người phê duyệt và metadata công việc.

**Không đưa các dữ liệu trên trực tiếp vào public CI summary.** Chọn mức dữ liệu phù hợp:

| Nơi lưu | Nên chứa | Hạn chế |
|---|---|---|
| PR check summary | Status, reason code, finding ID, link | Không có token, PII, raw request |
| Decision record | Digests, source/policy refs, owner, outcome | Không cần toàn bộ source snippet |
| Sanitized evidence artifact | Trường HTTP đã redact, synthetic marker, method/path pattern | Kiểm tra signed URLs, cookies, credentials |
| Restricted raw evidence store | Dữ liệu điều tra tối thiểu khi thật sự cần | Quyền truy cập, audit, retention/TTL |
| Long-term audit index | Record IDs, digest, timestamps, provenance | Không lưu lại payload đã hết nhu cầu |

**Thời hạn lưu** phải theo yêu cầu tổ chức và pháp lý áp dụng, có cơ chế legal hold nếu phù hợp; không tự gán một số năm cố định. Việc xóa evidence cần bảo toàn tính nhất quán của decision index và ghi dấu xử lý theo policy.

## 31. Trường hợp scanner kết thúc bất thường: phải giữ lý do BLOCKED

Một anti-pattern trong CI:

```bash
# KHÔNG NÊN: che scanner crash/config error thành exit success.
semgrep scan --config rules/security.yml . || true
```

Semgrep có thể lỗi khi config không tải được; CodeQL có thể thiếu database; ZAP có thể thiếu session khiến không quét được API. Một file rỗng hoặc exit code được bỏ qua **không cho phép** kết luận `0 vulnerabilities`.

Quy trình đúng cần tách:

1. **Tool execution health:** job thật sự chạy thành công theo phiên bản đã pin?
2. **Report integrity/schema:** report hợp lệ và hash đúng?
3. **Mandatory coverage:** modules, routes, actors và queries bắt buộc được kiểm?
4. **Risk evaluation:** các findings được phân loại và exceptions có hiệu lực?

Trong decision record, ghi `BLOCKED` kèm `reasonCode=SCANNER_FAILED` hoặc `MANDATORY_COVERAGE_MISSING`, scan run ID, owner và cách chạy lại. Không sửa lại `BLOCKED` cũ sau khi rerun; lần chạy mới tạo decision mới liên kết tới lần trước.

## 32. Chính sách baseline, false positive và suppression phải có lịch sử

Một kho legacy có thể dùng **SAST debt baseline** để ngăn nợ mới mà không chặn mọi PR vì những vấn đề đã biết. Nhưng baseline không đồng nghĩa **mọi finding cũ đều chấp nhận được**.

### 32.1. Sự kiện baseline nên lưu

- Snapshot ban đầu, source SHA, scope, tool/ruleset và report hashes.
- Triage/owner của từng logical finding, false-positive review, accepted-risk decisions.
- Các lần nâng ruleset và phân loại `NEWLY_DETECTED` so với `NEWLY_INTRODUCED`.
- Các lần sửa/retest, việc thay file/line/fingerprint và matching review.
- Mỗi baseline revision mới, người phê duyệt, lý do và các candidate newly introduced được kiểm.

**Không tự nâng baseline sau mỗi merge**; một lỗi mới có thể bị “rửa” thành lỗi cũ mà không được review. Nếu suppression được thêm, cần giới hạn scope/hạn và audit lý do; thêm `nosemgrep` vào code **không sửa lỗ hổng**.

### 32.2. Khi thay chính sách legacy debt

Chẳng hạn policy trước đây chỉ chặn new `CRITICAL`, revision mới chặn cả new `HIGH`. Cần shadow-evaluate trên tập PR gần đây, đo tỉ lệ false positives và thời gian review, chuẩn bị owner/triage, không chỉ đổi dòng cấu hình rồi buộc mọi team xử lý một backlog không có phân loại.

## 33. CI/CD pipeline với hai loại approval độc lập

Một mô hình thao tác:

```yaml
# Pseudocode workflow, KHÔNG phải syntax runnable của GitHub/GitLab/Jenkins.
workflow: audited-security-release
trusted_inputs:
  policy: approved_revision_and_digest
  scanners: pinned_semgrep_codeql_zap
stages:
  - name: policy_resolution
    require_approved_and_effective: true
    output: [policy_digest, approval_reference]
  - name: sast
    tools: [Semgrep, CodeQL]
    input: source_commit_sha
    output: [scan_manifest, sarif_json_reports, report_hashes]
    on_failed_or_incomplete: BLOCKED
  - name: build
    output: [image_digest, build_provenance]
  - name: isolated_staging
    input: image_digest
    require_stable_rollout: true
  - name: dast
    tools: [OWASP_ZAP, authenticated_api_tests]
    fixtures: synthetic_only
    output: [scan_manifest, sanitized_runtime_evidence]
    on_wrong_target_or_missing_auth: BLOCKED
  - name: policy_evaluation
    inputs: [policy_digest, scan_manifests, approved_exceptions]
    output: [decision_id, status, reason_codes]
  - name: release_approval
    require_valid_gate_decision: true
    require_release_owner_authorization: true
  - name: audit_and_promotion
    require_durable_decision_record: true
    require_exact_artifact_digest: true
    output: [deployment_id, audit_reference]
```

Đây chỉ là **đặc tả học tập**: phải implement từng stage, quyền và error handling thực trong nền tảng CI. Đừng coi các key `require_*` là bảo vệ đang chạy nếu chưa có evaluator và test xác minh chúng.

### 33.1. Hai loại phê duyệt không nên nhập làm một

**Policy-change approval** phê duyệt việc thay quy tắc; **release approval** phê duyệt sử dụng **quy tắc đã có hiệu lực** với một candidate cụ thể. Một security-policy reviewer không mặc nhiên được quyết định phát hành production và ngược lại. Cấu trúc quyền tùy tổ chức, nhưng mọi quyết định cần ghi ai đã thực sự phê duyệt.

## 34. Kiểm toán sau sự cố: tái dựng một release như thế nào?

Giả sử có thông báo “bản release `d2` đã được phát hành mặc dù có finding `SEC-201`”. Người điều tra có thể theo chuỗi:

1. Tìm **release candidate ID** và deployment ID tại thời điểm nghi vấn; xác minh image digest `d2` thực được deploy.
2. Đọc **release decision ID** được release controller dùng; không chỉ check UI status hiện tại.
3. Xác định **policy revision/digest** đã được evaluator nạp cùng `effective_at` và approval reference.
4. Tìm **scan manifests** của Semgrep/CodeQL/ZAP và API tests; xác minh report hash, tool versions, scope và user/tenant fixtures.
5. Xem triage state `SEC-201`: risk/confidence, last seen, baseline, false-positive/accepted-risk disposition và điều kiện expiry.
6. Nếu có `WAIVED`, đối chiếu ngoại lệ có hiệu lực **đúng environment và candidate lineage** hay không.
7. Đọc **policy-change events** xem ngưỡng chặn đã bị nới trước release hay không, ai duyệt và shadow results ra sao.
8. Đọc deployment/rollback events và config drift; có canary/rolling update khiến ZAP quét bản cũ không?
9. Tách **lỗi policy**, **lỗi thực thi pipeline**, **lỗi detector/coverage**, **lỗi triage** và **lỗi con người**; lập remediation/preventive actions.

**Không kết luận chỉ từ dashboard hiện tại.** Bảng điều khiển có thể dùng policy/ruleset mới, dữ liệu đã re-triage hoặc findings đã đóng sau release. Audit phải cho phép xem **trạng thái đã biết tại thời điểm ra quyết định**, cùng thay đổi sau đó.

## 35. Bài tập tình huống: thay policy làm một release đổi trạng thái

Một môi trường staging giả định có các record:

```text
P12 — approved policy security-policy-12:
  HIGH + CONFIRMED => FAIL
  Missing mandatory DAST coverage => BLOCKED

P13 — proposed policy security-policy-13:
  HIGH + CONFIRMED => NEEDS_REVIEW
  Missing mandatory DAST coverage => BLOCKED
  Approved? No

C2 — source commit c2; built image digest d2
D2 — isolated-staging currently runs image digest d2/config cfg-8

S1 — CodeQL on c2: finding SEC-417, risk HIGH, confirmed in review
Z1 — ZAP on d2: scan completed, but only /login was reachable
R1 — release summary from a script:
  "passed=true", "policy=latest", "scanner_alert_count=0"

EX1 — accepted-risk exception:
  finding SEC-417, environment=dev-only, expires in 2 days
```

### 35.1. Nhiệm vụ

1. Chỉ ra ít nhất **bốn mâu thuẫn hoặc dữ liệu không đủ** trong R1.
2. Policy revision nào có hiệu lực để đánh giá và vì sao `latest` không đủ?
3. `SEC-417` là finding High đã confirmed; quyết định theo P12 là gì?
4. Nếu ZAP required coverage không đạt, kết quả tổng hợp nên là gì **trước khi tranh luận về severity**?
5. EX1 có được dùng để waive finding cho staging không?
6. Nếu P13 được approval sau đó, có được **sửa R1 cũ** thành một quyết định theo P13 không?
7. Xây record decision mới có reason codes, digest/source, scan refs và reviewer action.
8. Đề xuất policy unit tests và shadow evaluation để xem sự chuyển `FAIL → NEEDS_REVIEW` có được phê duyệt đúng không.
9. Mô tả kênh break-glass nếu đây là incident thực và DAST không thể chạy đúng.

### 35.2. Hướng giải

- **P13 chưa approved**, không được nạp chỉ vì `policy=latest`. Cần đối chiếu policy registry để biết P12 có đúng hiệu lực ở stage/time đó.
- **S1** có `HIGH + CONFIRMED`, ứng viên **FAIL** theo P12.
- **Z1** chưa tới route bắt buộc nên **mandatory DAST coverage không đạt**; theo thứ tự preflight, release evaluation là **BLOCKED** với reason cụ thể, đồng thời ghi finding High chưa được xử lý.
- **R1** tự tuyên `passed=true` nhưng không có source/policy digest, provenance, coverage, reason hay approval; `scanner_alert_count=0` mâu thuẫn với S1 và không giải thích các run.
- **EX1** chỉ `dev-only`, không áp cho isolated staging khi hai scope khác nhau; còn phải kiểm approval nguồn tin cậy.
- **P13** nếu được phê duyệt phải tạo một evaluation mới trên evidence hợp lệ; không ghi đè bản ghi cũ hoặc coi việc nới policy là sửa vulnerability.
- Release candidate d2 chỉ có thể được thông qua theo policy khi đủ bằng chứng/coverage và không có finding mức chặn chưa được giải quyết hoặc exception hợp lệ.

## 36. Gherkin: kiểm chứng thay đổi policy và audit release

```gherkin
Feature: Theo dõi policy changes và lưu dấu quyết định phát hành

  Scenario: Không sử dụng policy revision chưa phê duyệt
    Given policy revision P12 đã approved và có hiệu lực
    And policy revision P13 đã được đề xuất nhưng chưa approved
    When CI đánh giá release candidate d2
    Then evaluator dùng đúng digest của P12 theo registry đáng tin
    And decision record ghi policy revision/digest và approval reference

  Scenario: Policy thay đổi không được sửa lịch sử quyết định
    Given decision D100 được tạo bằng policy P12 cho digest d2
    And policy P13 được phê duyệt có hiệu lực sau đó
    When cùng candidate cần đánh giá lại
    Then hệ thống tạo một decision ID mới dùng P13
    And D100 vẫn giữ nguyên dữ liệu và liên kết lịch sử

  Scenario: Thiếu DAST coverage không được coi an toàn
    Given staging chạy digest d2 đã được xác nhận
    And ZAP chỉ crawl được trang login, không tới API bắt buộc
    When release gate đánh giá scan manifest
    Then trạng thái là BLOCKED với reason MANDATORY_DAST_COVERAGE_MISSING
    And không được ghi PASS vì ZAP không có alert

  Scenario: Ngoại lệ staging không được sử dụng cho production
    Given finding SEC-417 có accepted risk được duyệt chỉ cho staging
    When pipeline xét phát hành production
    Then exception không áp dụng cho production
    And finding vẫn được đánh giá theo policy production

  Scenario: Thay ngưỡng HIGH cần semantic diff và reviewer
    Given policy P12 quy định HIGH CONFIRMED là FAIL
    And policy P13 đề xuất chuyển thành NEEDS_REVIEW
    When policy change được xem xét
    Then shadow evaluation hiển thị các decisions bị thay đổi
    And policy không có hiệu lực trước approval đủ quyền

  Scenario: Không hoàn tất release khi audit record bắt buộc không được lưu
    Given security decision tạm thời là PASS
    And quy tắc yêu cầu append audit record trước promotion
    When audit store không xác nhận đã lưu record
    Then promotion dừng ở trạng thái BLOCKED
    And hệ thống ghi hoặc báo lỗi để thực hiện retry có kiểm soát

  Scenario: Không đánh dấu lỗ hổng đã sửa bằng suppression
    Given SAST có finding SQL Injection đã confirmed
    And developer thêm comment suppression thay vì sửa SQL binding
    When scan không báo finding đó
    Then audit triage không tự chuyển finding thành FIXED_VERIFIED
    And reviewer yêu cầu kiểm tra source–sink và regression test
```

Các scenario là **acceptance criteria**; muốn chạy cần step definitions, policy registry giả lập hoặc sandbox, stable report fixtures, approval store, audit store và assertions. Không coi văn bản Gherkin tự thực thi điều kiện phát hành.

## 37. Checklist thiết kế, vận hành và kiểm toán

- [ ] Phân biệt policy version, scanner ruleset/query pack, application artifact và runtime config.
- [ ] Có `policy_id`, immutable revision/digest, owner và approval reference được xác minh.
- [ ] Nhánh policy có review/permission/ownership thực, không cho PR không tin cậy tự nới gate.
- [ ] Các thay đổi ngưỡng, scope, exclusions, baselines, exceptions và CI permissions được quản trị.
- [ ] Mỗi policy change có yêu cầu, lý do, old/new digest, tác giả, reviewer và effective window.
- [ ] Có **semantic diff** và unit tests cho FAIL/NEEDS_REVIEW/BLOCKED/PASS, không chỉ Git textual diff.
- [ ] Shadow evaluation ghi rõ evidence set, versions, decision deltas và reviewer.
- [ ] Không dùng tên `latest`/`main`/tag mutable làm danh tính policy trong decision.
- [ ] CI ghi **đúng policy digest đã load**; thay policy giữa scan/release tạo re-evaluation nếu cần.
- [ ] Source SHA, tool versions, ruleset/query versions, scan run IDs và report hashes được ghi.
- [ ] CodeQL/Semgrep coverage được xác minh; thiếu database/module không tự tạo PASS.
- [ ] ZAP có target, deployment digest, authenticated context, routes/methods và coverage thực.
- [ ] DAST chỉ chạy trên môi trường/đường được duyệt với fixture tổng hợp và giới hạn phù hợp.
- [ ] Phân biệt scan report valid, no findings in scope và scanner failure/partial.
- [ ] Baseline legacy không tự đồng nghĩa accepted risk; baseline update có phê duyệt.
- [ ] False positives, suppressions và accepted risks có reviewer, evidence, scope và expiry.
- [ ] Exception staging không áp nhầm sang production; revocation được xét khi đánh giá.
- [ ] Gate result `PASS` khác release approval và deployment success; ghi sự kiện riêng.
- [ ] Decision record chứa candidate digest, policy digest, evidence references, trạng thái và reason codes.
- [ ] Kết quả `BLOCKED`/`FAIL` không bị xóa khi rerun; tạo record mới liên kết `supersedes`.
- [ ] Audit store có quyền, append-only/retention/integrity controls theo threat model.
- [ ] Hash report/manifest được đối chiếu; không xem hash là bằng chứng nguồn gốc độc lập.
- [ ] Record digest/hash canonical không có vòng tự tham chiếu.
- [ ] Việc fail audit store khi bắt buộc không được bỏ qua để phát hành.
- [ ] Có idempotency/retry design để không tạo kết luận mâu thuẫn sau network error.
- [ ] Rollout/canary/rollback giữ đúng artifact digest và audit event theo environment.
- [ ] Có quy trình emergency override: incident, người phê duyệt, scope, TTL, residual risk và retest.
- [ ] Audit/log/report đã redact token, cookie, secret, signed URL và PII; quyền/retention rõ.
- [ ] Dashboard hiển thị scan coverage, blocked runs, policy drift, rule changes và exceptions hết hạn.
- [ ] Có bài tập/audit drill tái dựng một release bằng policy, source, artifact và report đã dùng.

## 38. Tổng kết

**Theo dõi thay đổi chính sách và lưu dấu quyết định phát hành** là phần không thể thiếu của một quality gate đáng tin. Một kết quả `PASS` không đủ nếu không biết **policy revision nào có hiệu lực**, scanner/ruleset và phạm vi nào được chạy, **artifact nào thực sự được kiểm tra**, ai đã duyệt ngoại lệ và vì sao release được phép đi tiếp. Policy cần **version, semantic diff, review/approval, effective window và rollback plan**; mỗi lần đánh giá cần **decision ID, reason codes, bằng chứng có integrity/provenance và audit trail không ghi đè**.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để tìm và truy vết findings từ source, **OWASP ZAP cùng API/browser tests** để có bằng chứng runtime trên đúng build và môi trường; liên kết chúng với policy-as-code đã được phê duyệt trong CI/CD. **Không biến scanner failure, thiếu coverage, policy drift, exception hết hạn hoặc báo cáo rỗng thành bằng chứng an toàn.** Một quyết định phát hành tốt không chỉ đúng tại thời điểm đó mà còn có thể **được giải thích, kiểm tra và truy cứu trách nhiệm** về sau.
