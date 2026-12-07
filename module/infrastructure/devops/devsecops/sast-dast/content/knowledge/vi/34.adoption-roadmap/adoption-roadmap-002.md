# Chọn ứng dụng thí điểm cùng tiêu chí thành công đo được

Một tổ chức quyết định đưa SAST và DAST vào CI/CD. Đội bảo mật đề nghị quét ngay hệ thống thanh toán lớn nhất vì “nơi rủi ro cao nhất sẽ tạo tác động lớn nhất”. Đội vận hành phản đối vì ứng dụng này chỉ có môi trường production, dữ liệu nhạy cảm và chuỗi triển khai phức tạp. Một nhóm khác muốn chọn trang giới thiệu sản phẩm gần như chỉ có HTML tĩnh vì có thể làm dashboard xanh trong vài giờ. **Cả hai lựa chọn đều thiếu một phần quan trọng**: chương trình thí điểm cần đủ tính đại diện để học được điều hữu ích, nhưng cũng phải có quyền, dữ liệu, môi trường, người chịu trách nhiệm và cách đo kết quả đáng tin.

Thí điểm DevSecOps không phải một cuộc thi tạo nhiều cảnh báo. Mục tiêu là kiểm chứng rằng **Semgrep, CodeQL, OWASP ZAP và quy trình xử lý phát hiện có thể hoạt động đáng tin trong một luồng phát triển thực**, từ source commit đến build, deployment, phiên quét, triage, sửa lỗi và kiểm tra lại. Nếu scanner trả “0 findings” vì ứng dụng không chạy, ZAP chỉ thấy trang đăng nhập hoặc CodeQL không extract được module, việc tích hợp đó **chưa thành công**.

Bài thuộc chương **Lộ trình áp dụng** của module **DEVSECOPS_SAST_DAST**, hướng tới khả năng phân biệt SAST/DAST, kiểm chứng kết quả và triển khai các công cụ trong CI/CD. Ta sẽ xây dựng một **quy trình chọn ứng dụng thí điểm**, bộ **tiêu chí thành công có định nghĩa, mẫu số, baseline và người sở hữu**, cùng một phương pháp ra quyết định **mở rộng, điều chỉnh hay dừng** sau thí điểm. Số liệu và tên hệ thống trong bài đều giả định để học cách lập kế hoạch, không phải bằng chứng của một doanh nghiệp thật.

> **Ranh giới an toàn:** chỉ kiểm thử source, ứng dụng, tài khoản, đường mạng và dữ liệu đã được cấp quyền. Không dùng active DAST để dò endpoint production hoặc tải dữ liệu người dùng thật khi chưa được phép. Các positive fixtures cố ý có điểm yếu chỉ được đặt trong lab cô lập; không tạo lỗ hổng cố ý trên hệ thống vận hành để “thử scanner”. Nếu chưa có môi trường hợp lệ, đưa dự án vào trạng thái **CHƯA SẴN SÀNG**, không tìm cách lách các kiểm soát truy cập hay WAF.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Giải thích sự khác biệt giữa **ứng dụng có rủi ro cao** và **ứng dụng phù hợp để thí điểm có kiểm soát**.
2. Định nghĩa các **điều kiện bắt buộc** để ứng dụng đủ điều kiện: owner, scope, source/build, staging, dữ liệu giả, tài khoản thử, CI, quyền công cụ và cleanup.
3. Dùng **thang điểm có trọng số** để so sánh các ứng viên mà không để điểm cao che mất điều kiện an toàn bắt buộc.
4. Chọn ứng dụng đại diện cho tối thiểu một số weakness và workflow thực: source code, build, authenticated API, server-side authorization hoặc input validation.
5. Tạo **pilot charter** ghi mục tiêu, phạm vi, đối tượng, trách nhiệm, giới hạn và giả thuyết cải thiện.
6. Xây baseline từ **run hợp lệ**, không từ số alerts đơn thuần; phân biệt coverage gap, false positive, false negative và kết quả chưa được review.
7. Viết tiêu chí **SMART** với metric, công thức, mẫu số, ngưỡng, thời gian quan sát, nguồn dữ liệu và owner.
8. Phân tầng **outcome metrics, quality/validity metrics, adoption metrics và guardrails**, tránh tối ưu số đẹp bằng cách bỏ qua scans.
9. Thiết kế thí điểm Semgrep/CodeQL/ZAP trong CI/CD theo các giai đoạn **observe → calibrate → enforce → review**, có logic rollback.
10. Quyết định **go / revise / pause / stop** dựa trên bằng chứng: chất lượng phát hiện, chi phí xử lý, độ phủ, vận hành và rủi ro còn lại.

**Kết quả đầu ra mong đợi:** một nhóm triển khai có thể trình bày trước engineering lead, security owner và vận hành: *vì sao chọn ứng dụng này, chính xác những phép kiểm nào được phép chạy, thành công được đo bằng gì, dữ liệu đo nào đáng tin, và cần đạt điều kiện nào trước khi nhân rộng*.

## 2. Thí điểm giải quyết vấn đề gì?

### 2.1. Không phải “cài đủ ba công cụ”

Việc cài Semgrep, tạo CodeQL database và chạy ZAP chỉ chứng minh một số thành phần **có thể khởi động**. Một thí điểm thành công cần kiểm chứng được chuỗi:

```mermaid
flowchart TD
    A["Ứng dụng có owner + scope được duyệt"] --> B["Source revision & build có provenance"]
    B --> C["Semgrep / CodeQL phân tích hợp lệ"]
    B --> D["Deploy đúng artifact lên staging cô lập"]
    D --> E["Health + fixture + auth + scope preflight"]
    E --> F["DAST/HTTP checks được phép, có oracle"]
    C --> G["Thu raw evidence + triage"]
    F --> G
    G --> H["Sửa root cause hoặc ghi quyết định review"]
    H --> I["Retest đúng bản sửa"]
    I --> J["Đo KPI + quyết định mở rộng"]
```

Nếu một mắt xích không được kiểm chứng, “CI xanh” không đủ chứng minh tổ chức đã có năng lực DevSecOps. Chọn thí điểm phải giúp đội **đọc được từng mắt xích**, chứ không chỉ tạo một file SARIF hoặc HTML report.

### 2.2. Bốn giả thuyết cần kiểm tra

Ví dụ giả thuyết thí điểm:

- **Tính kỹ thuật:** scanner xử lý được các ngôn ngữ, framework, modules và workflow thật của đội.
- **Tính hợp lệ:** kết quả SAST có source coverage phù hợp, DAST tới được route/role/fixture theo test plan.
- **Tính hành động:** findings có thể được reviewer xác minh, assign owner và sửa trong thời gian hợp lý.
- **Tính vận hành:** thời gian build, runner load, chi phí triage và false positives có thể chấp nhận được.

Một ứng dụng phù hợp phải đủ phức tạp để đo bốn giả thuyết nhưng đủ kiểm soát để **thất bại không gây rủi ro không tương xứng**.

### 2.3. Pilot success khác deployment success

| Câu hỏi | Ví dụ câu trả lời chưa đủ | Bằng chứng cần có |
| --- | --- | --- |
| Công cụ chạy được chưa? | “Job Semgrep success” | Tool/version, files/rules đã xử lý, raw result |
| Phân tích đúng build chưa? | “CodeQL SARIF có dữ liệu” | Commit, extraction modules, query pack, source mapping |
| Quét được ứng dụng chưa? | “ZAP 2.000 requests” | Planned cases, origin-reached/auth/fixture validity |
| Phát hiện có hữu ích không? | “Có 80 alerts” | TP/FP/UNRESOLVED đã review, duplicates, effort |
| Có cải thiện quy trình không? | “Đã thêm quality gate” | Time-to-triage, retest, blocker accuracy, developer adoption |
| Có an toàn khi mở rộng không? | “Không ảnh hưởng pipeline hôm nay” | p95 CI time, retries/timeouts, evidence ACL, rollback |

### 2.4. Phạm vi thí điểm phải đủ hẹp để học

Không nên ngay từ tuần đầu gộp hàng chục repositories và tất cả môi trường. Một scope khả thi có thể là:

- **Một service** có repository, build và team owner rõ.
- **Một đến hai ngôn ngữ/framework** để kiểm chứng query/rule support.
- Vài **weakness families ưu tiên** theo threat model, ví dụ SQL injection, object-level authorization và sensitive output.
- Các **read-only API routes** và một số write operations chỉ có fixture/approval riêng.
- Một số **critical regression cases** đã được xác minh.
- **Một CI workflow** và một staging namespace hoặc môi trường kiểm thử tương đương.

Thí điểm hẹp không đồng nghĩa đo ít: cần **độ sâu và chất lượng bằng chứng** trên những trường hợp đã chọn.

## 3. Phân biệt ứng dụng “quan trọng” và “phù hợp thí điểm”

### 3.1. Ứng dụng quan trọng chưa chắc là lựa chọn đầu tiên

Một hệ thống lõi có thể chứa dữ liệu tài chính hoặc hoạt động không cho phép test state-changing. Bắt đầu trực tiếp trên đó khi chưa có sandbox và owner không giúp chứng minh năng lực; ngược lại, có thể tạo biến cố vận hành. **Không có nghĩa được phép bỏ qua rủi ro của hệ thống lõi**: lập kế hoạch cải thiện điều kiện kiểm thử cho giai đoạn tiếp theo trong khi chọn một thí điểm an toàn hơn.

### 3.2. Ứng dụng quá đơn giản cũng làm sai kết luận

Một website tĩnh có thể thích hợp để thử lint, baseline security headers và thao tác CI. Nhưng nếu mục tiêu là **SAST + authenticated DAST + triage + retest**, nó không chứa các flows để đo:

- database/object authorization;
- authenticated API role/tenant;
- input→sink paths;
- data fixtures và cleanup;
- build/extraction đa module;
- sự khác biệt giữa những false positives và bugs thật.

Thí điểm trên trang tĩnh có thể xanh nhanh nhưng **không đại diện** cho vấn đề triển khai trên API nghiệp vụ.

### 3.3. Chọn “có tính đại diện, nhưng quản lý được”

Một ứng viên tốt thường có:

- Team có **service ownership** và sẵn lòng xử lý findings.
- CI/CD hiện có, source và build artifact có thể pin.
- Staging chạy được đúng artifact, có test dataset **synthetic**.
- Test accounts có role/tenant, biết đường đăng nhập hoặc auth harness.
- Routing, gateway/WAF và app logs đủ để giải thích kết quả DAST.
- Stack được Semgrep/CodeQL hỗ trợ ở mức thích hợp.
- API inventory và vài workflows cụ thể có business oracle.
- Đủ phức tạp để đo code/security behavior nhưng không phụ thuộc toàn bộ production.
- Có cách rollback, reset dữ liệu và giới hạn scan load.

Nếu một điều kiện chưa có, phân loại **gap và kế hoạch xử lý**, không tự thêm giả định rằng hệ thống “chắc là đủ”.

## 4. Điều kiện bắt buộc trước khi cho phép thí điểm

### 4.1. Những điều kiện không được bù bằng điểm cao

| Điều kiện (*hard gate*) | Tiêu chí đạt | Nếu chưa đạt |
| --- | --- | --- |
| Chủ sở hữu | App owner, security reviewer, CI/platform owner có thẩm quyền | **NO-GO** cho triển khai tự động |
| Phạm vi pháp lý/vận hành | Source, host, methods, window, account/data được phép | **NO-GO** cho scan ngoài scope |
| Build/provenance | Có commit và cách nhận dạng artifact đang chạy | Chuẩn bị trước DAST |
| Test environment | Staging/lab phù hợp, không chỉ production | **NO-GO active DAST** |
| Dữ liệu | Synthetic hoặc data theo phê duyệt, có lifecycle | Không thử ghi/xóa trạng thái |
| Identity | Test accounts/roles/tenant và oracle cho protected routes | Chưa chấm authenticated DAST |
| Quan sát | Có thể xác minh target/fixture/auth và thu raw reports | Không tuyên bố end-to-end assurance |
| Giới hạn tải | Rate, concurrency, timeout, stop/health policy | Không chạy quét có thể gây tác động |
| Bảo vệ chứng cứ | Quyền truy cập, redaction và retention | Chưa chia sẻ raw reports |
| Khả năng ứng phó | Triage owner, rollback, kill switch và cleanup | Chưa bật blocking gate diện rộng |

**Hard gate là điều kiện an toàn hoặc tính hợp lệ**, không phải trọng số trong một công thức xếp hạng. Một ứng viên rất đại diện nhưng chỉ có production và dữ liệu thật vẫn không tự đủ điều kiện chạy active scans.

### 4.2. Có thể thí điểm từng lớp nếu chưa đủ toàn bộ

Nếu staging/auth chưa sẵn nhưng repository đủ điều kiện:

- Bắt đầu **SAST shadow/observe** trên source theo quyền.
- Hoàn thiện build/extraction, code ownership và triage workflow.
- Dựng isolated runtime lab với synthetic fixtures.
- Chỉ sau khi có approval/preflight mới thêm DAST và các quality gates tương ứng.

Gọi đúng **phạm vi thí điểm SAST-first**; không đưa nhãn “đã triển khai SAST/DAST đầy đủ” khi DAST còn NOT_TESTED.

### 4.3. Tài liệu kiểm tra quyền tối thiểu

```yaml
# Ví dụ pilot permission manifest, không phải permission cấp tự động.
pilot_id: "PILOT-ORDERS-01"
application_ref: "orders-api-staging"
owners:
  app: "<authorized-app-owner>"
  security: "<authorized-security-reviewer>"
  platform: "<authorized-ci-platform-owner>"
approved_assets:
  repositories: ["<approved-repo-ref>"]
  environments: ["isolated-staging"]
  test_methods: ["GET", "approved-fixture-PATCH"]
  active_dast: "<explicit-approval-reference-or-NOT_APPROVED>"
data:
  type: "synthetic"
  cleanup_owner: "<owner>"
limits:
  concurrency: "<approved-max>"
  rate: "<approved-rps>"
  timeout: "<approved-duration>"
  stop_on_app_degradation: true
evidence:
  raw_store: "<restricted-reference>"
  retention: "<approved-period>"
```

Những placeholder phải được thay bằng tài liệu thực và approval từ kênh tin cậy. **Một PR tự đặt `active_dast: true` không cấp quyền chạy active scan**. CI runner cần cưỡng chế target allowlist và trust boundary độc lập với input không tin cậy.

## 5. Ma trận chấm điểm lựa chọn ứng viên

### 5.1. Chấm điều kiện bắt buộc trước điểm số

Một cách tổ chức cuộc họp lựa chọn:

1. Lập danh sách hai đến năm ứng viên theo sản phẩm/workload đang thực sự vận hành.
2. Chấm từng **hard gate** là `PASS`, `FAIL` hoặc `UNKNOWN` với evidence ref.
3. Chỉ xếp hạng cho **pilot end-to-end** những ứng viên có các gate bắt buộc đạt.
4. Nếu một gate UNKNOWN, giao owner xác minh; **không tự suy PASS**.
5. Chấm điểm có trọng số trên các ứng viên đủ điều kiện.
6. Xem riêng **độ đại diện** và rủi ro, không chỉ tổng điểm.
7. Ghi quyết định và lý do, kể cả vì sao không chọn ứng viên có điểm cao hơn.

Một ứng dụng bị loại vì chưa có staging có thể trở lại danh sách sau khi điều kiện thay đổi; “NO-GO lúc này” không phải phán xét chất lượng nhóm phát triển.

### 5.2. Rubric 100 điểm minh họa

| Tiêu chí | Trọng số | Quan sát để chấm 0–5 |
| --- | ---: | --- |
| Có owner/sponsor và thời gian dành cho triage | 15 | Cam kết bằng lịch, người review và quyền quyết định |
| Build/CI có provenance và tính tái lập | 15 | Commit, dependency lock, artifact digest, test job |
| Kiểm soát staging và rollback | 20 | Cô lập, deploy đúng build, reset, rate/stop policy |
| Telemetry/diagnostics | 15 | Tool logs, gateway/WAF, origin trace, report refs |
| Fixture/identity readiness | 15 | Synthetic data, test users, roles, canary/cleanup |
| Tính đại diện cho các ứng dụng sau này | 10 | Ngôn ngữ, API, auth, data flow, architecture |
| Khả năng hành động và sửa/retest | 10 | SLA owner, backlog, môi trường verify |
| **Tổng** | **100** | Mỗi tiêu chí chấm từ 0 đến 5 |

**Quy ước ví dụ:** 0 = chưa có, 1 = rất yếu, 2 = thiếu lớn, 3 = có nhưng phải xử lý vài khoảng trống, 4 = sẵn sàng đa số, 5 = đã chứng minh bằng evidence. Rubric cần được **chấp thuận trước** khi chấm, không chỉnh trọng số sau khi biết ứng viên mình muốn thắng.

### 5.3. Công thức điểm

\[
\mathrm{PilotScore}
=\sum_{i=1}^{7}\frac{s_i}{5}\times w_i,
\quad 0\le s_i\le 5,\quad \sum_i w_i=100.
\]

Điểm giúp **trao đổi có cấu trúc** chứ không cấp permission. Không có staging mà vẫn đạt 80 điểm từ các trục khác **không được bật active DAST**.

### 5.4. Ví dụ ba ứng viên

Giả sử nhóm cân nhắc:

- **A – public catalog API:** CI và staging rất tốt, ít nghiệp vụ authenticated.
- **B – orders-api:** Java/Spring, authenticated REST, database, ownership; điều kiện test tương đối tốt.
- **C – payments-core:** rất quan trọng, nhưng hiện chỉ production và chưa có synthetic test data.

| Tiêu chí (trọng số) | A: Catalog | B: Orders | C: Payments |
| --- | ---: | ---: | ---: |
| Sponsor (15) | 5 | 5 | 3 |
| Build/CI (15) | 5 | 4 | 3 |
| Staging/rollback (20) | 5 | 4 | 0 |
| Telemetry (15) | 4 | 4 | 3 |
| Fixtures/test identities (15) | 5 | 4 | 0 |
| Đại diện (10) | 3 | 5 | 5 |
| Remediation/retest (10) | 4 | 4 | 2 |
| **Điểm tính theo công thức** | **91** | **85** | **41** |
| Hard gates cho end-to-end | PASS giả định | PASS giả định | **FAIL**: không staging/test data |

Kiểm tra phép tính:

```text
A = 15 + 15 + 20 + 12 + 15 + 6 + 8 = 91
B = 15 + 12 + 16 + 12 + 12 + 10 + 8 = 85
C = 9 + 9 + 0 + 9 + 0 + 10 + 4 = 41
```

### 5.5. Vì sao có thể chọn B dù A đạt điểm cao hơn?

Nếu mục tiêu thí điểm là **authenticated API scanning và object-level authorization**, A không đủ đại diện cho role/tenant/fixture. Nhóm có thể đặt điều kiện **độ đại diện tối thiểu 4/5** cho mục tiêu này. Khi đó A (3/5) không đáp ứng mục tiêu; B (5/5, điểm 85) phù hợp hơn. C chưa đạt hard gates.

Điều kiện đại diện tối thiểu phải được **xác định trước** trong pilot charter. Không tự đặt thêm tiêu chí sau khi xem số để hợp thức hóa lựa chọn B. Nếu tổ chức mới bắt đầu và mục tiêu chỉ là kiểm tra pipeline SAST cơ bản, A có thể là ứng viên hợp lý cho **giai đoạn chuẩn bị**, sau đó chuyển sang B cho end-to-end.

### 5.6. Sensitivity analysis với trọng số

Nếu ban điều hành muốn tăng trọng số rủi ro/đại diện, điểm có thể đổi. Vì vậy:

- Công khai rubric và căn cứ.
- Thử một hoặc hai bộ trọng số hợp lý **trước khi chốt**, xem kết quả có ổn định không.
- Nếu hai ứng viên gần điểm nhau, ưu tiên capability cần học và dữ liệu đo có thể tin.
- Ghi **điều kiện khiến lựa chọn phải xem lại**, ví dụ staging B bị loại hoặc owner không còn thời gian.
- Không quảng cáo điểm 91 là “an toàn hơn điểm 85”: đó là **mức sẵn sàng pilot** theo rubric, không phải posture security của ứng dụng.

### 5.7. Chọn nhóm ứng dụng kế tiếp ngay từ đầu

Thí điểm nên để lại một **đường nhân rộng**: từ Java/Spring REST của B, bước sau có thể là Node API cùng loại, rồi multi-tenant service phức tạp hơn; sau khi có sandbox an toàn mới cân nhắc payments-core. Ghi những **đặc điểm không đại diện** của B như mobile app, GraphQL, event-driven workers hoặc legacy monolith để không áp nguyên thresholds/scan plan.

## 6. Từ “muốn cải thiện” sang giả thuyết SMART

### 6.1. SMART phải có đơn vị đo và mốc thời gian

Một mục tiêu như “tăng hiệu quả bảo mật” chưa đo được. Mục tiêu tốt hơn:

> “Trong 8 tuần thí điểm trên orders-api, sau khi xác minh đúng commit và build, đạt ít nhất 27/30 planned DAST target cases có business oracle hợp lệ ở ít nhất ba release-candidate runs liên tiếp, với không có scope violation hoặc dữ liệu thật trong artifacts.”

Câu này nêu **what** (DAST coverage), **how** (27/30), **where** (orders-api), **when** (8 tuần), **validity** (đúng build/oracle) và **guardrails** (scope/data).

Không nên dùng mục tiêu “giảm alert count 50%” làm tiêu chí chính: có thể đạt bằng cách tắt rules hoặc mất source/route coverage.

### 6.2. Mỗi KPI phải có metric contract

Ghi tối thiểu:

| Trường | Nội dung |
| --- | --- |
| ID/tên KPI | Ví dụ `DAST_VALID_CASE_COVERAGE` |
| Câu hỏi | Các checks bắt buộc có thực sự được đánh giá? |
| Đơn vị | Case thuộc target matrix đã đóng băng |
| Tử số | Số cases được đánh giá security check hợp lệ |
| Mẫu số | Số planned cases in-scope theo bản plan được duyệt |
| Điều kiện lọc | Cùng build, fixture, role/session, scan profile, target/permission |
| Baseline | Quan sát trước pilot, có thời gian và n |
| Target | Ngưỡng và mốc đánh giá |
| Nguồn | CI manifest, scanner logs, request/origin evidence |
| Owner | Ai chịu trách nhiệm metric và xử lý khi fail |
| Cách xử lý missing | INCOMPLETE/N/A, không tự biến thành 0 hay PASS |
| Chú thích giới hạn | Độ đại diện, sampling, hỗn hợp versions |

Một metric **không định nghĩa denominator và missing-data policy** dễ bị game hoặc hiểu sai nhất.

### 6.3. Phân nhóm KPI theo nhân quả

```mermaid
flowchart TD
    I["Inputs: scope, đội ngũ, rules, fixtures, budget"] --> P["Process: build, scan, triage, fix, retest"]
    P --> V["Validity/Coverage: cases thực sự được đánh giá"]
    V --> Q["Detection quality: TP/FP/FN trên validated corpus"]
    Q --> O["Outcomes: fix verified, giảm thời gian xử lý"]
    P --> C["Cost/Guardrails: p95 CI, load, data exposure, permissions"]
    C --> D["Decision: expand / revise / pause"]
    O --> D
```

**Leading indicators** như tỷ lệ scans hợp lệ cho thấy khả năng quy trình sắp phát huy tác dụng. **Lagging outcomes** như fix verification phản ánh giá trị tích lũy nhưng chịu ảnh hưởng bởi số defects phát sinh, độ khó và release cadence. Cần đo cả hai, không dùng một trục thay tất cả.

## 7. Baseline: đo “trước” một cách trung thực

### 7.1. Chốt khoảng baseline và cách lấy mẫu

Trước khi đặt ngưỡng:

1. Chọn khoảng baseline tương đối ổn định, ví dụ **hai đến bốn tuần** hoặc số runs đủ đánh giá theo cadence thực tế.
2. Gắn mỗi run với **source commit, build digest, tool/rules version và môi trường**.
3. Ghi mọi runs **scheduled**, kể cả failed, skipped, timed out hoặc aborted.
4. Xác định target matrix và expected modules/source files, không lấy số routes ZAP khám phá làm denominator.
5. Thực hiện triage sampling theo kế hoạch nếu alert volume lớn; giữ unknowns chưa review.
6. Lưu raw/sanitized evidence có provenance và access control.
7. Ghi những thay đổi lớn trong baseline như framework upgrade hoặc WAF policy.

Nếu chưa từng chạy DAST hợp lệ, **baseline = not established**, không viết “current DAST recall 0%”. Trong trường hợp ấy, mục tiêu đầu tiên là **thiết lập khả năng đo đúng**, không ép phần trăm.

### 7.2. Ví dụ baseline orders-api

Giả sử ứng dụng B được duyệt và nhóm đã thu một bộ số liệu **minh họa**:

| KPI | Baseline ví dụ | Cách hiểu |
| --- | --- | --- |
| Planned DAST cases | 30 | Route × method × role × fixture × check |
| Valid/evaluated cases | 18/30 (60%) | 12 cases chưa có oracle hợp lệ |
| Scheduled DAST runs | 20 | Toàn bộ runs trong khoảng đo |
| Fully valid runs | 12/20 (60%) | 8 runs invalid/partial được giữ mẫu số |
| Golden SAST positives/negatives | 10/20 | Bộ mẫu đã được reviewer xác minh |
| SAST TP/FN/FP/TN | 7/3/5/15 | Case-level, trên corpus hợp lệ |
| Precision trên corpus | 7/(7+5) = 58,33% | Không đại diện tự động production |
| Recall trên corpus | 7/(7+3) = 70% | Bỏ sót ba positive cases |
| PR SAST lane p95 duration | 22 phút | Từ n runs và thời kỳ xác định |
| Triage effort | 10 giờ/tuần | Hours thực ghi theo scope |
| Median confirmed-to-actionable | 5 ngày | Chỉ những cases có timestamps hợp lệ |
| Verified-fix median | 14 ngày | Patch đã deploy và retested |

**Tất cả con số là giả định**, không phải đánh giá thực của Semgrep, CodeQL hoặc ZAP. Metric phải kèm **số mẫu, distribution và chất lượng evidence** khi trình bày với chủ dự án.

### 7.3. Tại sao baseline 0 alerts là yếu?

Nếu baseline `ZAP: 0 alerts`, nhưng WAF chặn 50% routes và auth session hết hạn ở số còn lại, không biết detector có phát hiện được bao nhiêu lỗ hổng. Cần tách:

```text
Execution status: COMPLETED
Target/build/role/fixture validity: PARTIAL
Security-evaluated coverage: 18/30
Raw alerts: 0
Confirmed findings: none in evaluated subset
Unassessed: 12 planned cases
Conclusion: INCOMPLETE for full required scope
```

Một baseline rõ về **khả năng kiểm tra** là bước tiến thực, ngay cả khi không có finding để báo cáo.

### 7.4. Không thay “baseline bị thiếu” bằng 0

Ví dụ CodeQL không tạo database vì build mode sai. Trong data model:

```text
codeql_run_status = EXTRACTION_FAILED
required_modules_analyzed = 0 / 4
valid_case_measurement = NOT_AVAILABLE
finding_count = UNKNOWN
```

Viết `finding_count=0` sẽ làm sai số liệu và tạo động cơ cho việc bỏ qua bước khó. Cần sửa extraction, chạy lại trên đúng commit và lưu kết quả thật.

### 7.5. Đừng so các mốc thời gian khác điều kiện

Một tuần có 2 hotfix nhỏ và một tuần có 20 feature changes sẽ có alert volume khác; một run ZAP passive-only không thể so coverage injection với active scan. Khi so trước–sau, cố gắng giữ **cùng corpus, scan plan, tool/rules version, application scope và definitions**, hoặc công bố rõ confounders. Chỉ số theo ngày không đi kèm n/denominator dễ bị hiểu quá mức.

## 8. Bộ tiêu chí thành công đo được cho pilot

### 8.1. Thí dụ scorecard 8 tuần

Sau khi thống nhất baseline, nhóm đặt mục tiêu minh họa:

| Mã | Metric | Baseline giả định | Target cuối tuần 8 | Owner |
| --- | --- | --- | --- | --- |
| K1 | Valid/evaluated DAST target cases | 18/30 (60%) | **≥27/30 (90%)** trên ít nhất 3 run liên tiếp | App + security |
| K2 | Fully valid DAST runs | 12/20 (60%) | **≥18/20 (90%)** trong cửa sổ 20 scheduled runs | CI/platform |
| K3 | Golden SAST positive recall | 7/10 (70%) | **≥9/10 (90%)**, không regress critical case | Security tooling |
| K4 | Golden SAST false positives | 5/20 negatives | **≤3/20**, cùng corpus và rule matching | Security tooling |
| K5 | Median time to actionable conclusion | 5 ngày | **≤2 ngày** cho cohort được xác minh | Triage owner |
| K6 | Median confirmed-to-verified fix | 14 ngày | **≤10 ngày** theo window/cohort định nghĩa | App owner |
| K7 | Triage effort | 10 giờ/tuần | **≤7 giờ/tuần** với scope gần tương đương | App + security |
| K8 | PR SAST p95 end-to-end duration | 22 phút | **≤30 phút** theo cùng cách đo | CI/platform |
| K9 | Quyền, dữ liệu, nguồn gốc | 0 incident giả định | **0 out-of-scope requests, 0 exposed secrets**, đủ manifest | Security + privacy |
| K10 | Khả năng tự vận hành | Chưa có runbook chứng minh | **≥3/4 maintainer** tái chạy, triage, rollback đúng | Engineering lead |

**KPI K1 và K2 là ví dụ hai thước đo khác nhau:** K1 tính *case coverage trong một run*; K2 tính *tỷ lệ runs hợp lệ trên scheduled runs*. Không cộng 27/30 vào 18/20 như cùng loại mẫu số. Nếu pilot không có đủ 20 scheduled runs vào tuần 8, báo **n thực tế và uncertainty**; không bịa 20 để đạt target.

### 8.2. Phân biệt target và ngưỡng chấp nhận phát hành

Một **mục tiêu pilot** như đạt 90% coverage không tự cho phép release với 10% còn thiếu. Nếu ba target thiếu thuộc nhóm admin/authorization critical, chính sách release có thể yêu cầu **100% mandatory critical cases** trước gate PASS.

Nên có hai nhóm:

- **Mục tiêu cải tiến:** giảm invalid runs, tăng recall, giảm triage effort.
- **Hard guardrails:** không vi phạm scope, không mất kiểm tra mandatory critical, không tạo confirmed critical FN mới, không làm hỏng app hoặc lộ secrets.

Ngưỡng cải tiến có thể cần nhiều lần đo; guardrail an toàn **không được đánh đổi** để đạt tỷ lệ KPI đẹp.

### 8.3. Một scorecard kết quả thử nghiệm minh họa

| Metric | Baseline | Sau pilot giả định | Đạt mục tiêu? |
| --- | ---: | ---: | --- |
| DAST evaluated coverage | 18/30 | 28/30, 3 runs liên tiếp | Đạt K1; cần xem 2 cases thiếu |
| Fully valid runs / 20 scheduled | 12/20 | 18/20 | Đạt K2 |
| SAST TP/FN trên 10 positives | 7/3 | 9/1 | Đạt K3 nếu không critical regression |
| SAST FP/TN trên 20 negatives | 5/15 | 3/17 | Đạt K4 |
| Median actionable time | 5 ngày | 1,8 ngày | Đạt K5 nếu dữ liệu timestamps tin cậy |
| Median verified-fix time | 14 ngày | 9 ngày | Đạt K6 nếu đủ cohort |
| Triage effort | 10 giờ/tuần | 6,5 giờ/tuần | Cần kiểm case mix; dự kiến đạt K7 |
| PR SAST p95 duration | 22 phút | 26 phút | Đạt K8 |
| Scope/secrets incidents | 0 | 0 theo logs và review | Đạt K9 trong scope được quan sát |
| Maintainers có thể tự vận hành | 0/4 | 3/4 | Đạt K10 |

Con số này **giả định phục vụ học tập**. Không nói “pilot thành công toàn diện” cho tới khi xác minh **hai target còn thiếu có critical hay không, dữ liệu đủ độ tin cậy và không có hard guardrail bị vi phạm**. Một KPI được đánh dấu đạt không xóa uncertainty ở KPI khác.

### 8.4. Một KPI phải có nhiều mức trạng thái

```text
PASS:
  metric measured under valid conditions and met target

BELOW_TARGET:
  valid data, target not yet met

INCOMPLETE:
  required runs/cases/labels missing or invalid

NOT_APPLICABLE:
  not relevant to this architecture, approved with rationale

NEEDS_REVIEW:
  metric available but context/attribution uncertain
```

Một field `metrics.pass=true` trong YAML do PR tự khai không chứng minh KPI đạt; nên được **tính từ bằng chứng đáng tin**. Không dùng `NOT_APPLICABLE` để che `NOT_TESTED`.

## 9. Cách tính các KPI trọng tâm

### 9.1. Độ bao phủ DAST hợp lệ

Định nghĩa trước *target unit*:

```text
(deployment/build, method, normalized route, API version,
 principal/role/tenant, fixture/workflow state, intended check)
```

\[
\mathrm{ValidCoverage}
=\frac{N_{\mathrm{validSecurityEvaluatedCases}}}
{N_{\mathrm{plannedRequiredCases}}}.
\]

**Không dùng số HTTP requests hoặc số routes xuất hiện trong ZAP Sites tree làm mẫu số.** Một request tới login page hoặc một route được import từ OpenAPI chưa chắc đã tới business logic.

### 9.2. Tỷ lệ runs hợp lệ

\[
\mathrm{ValidRunRate}
=\frac{N_{\mathrm{fullyValidRuns}}}
{N_{\mathrm{scheduledRequiredRuns}}}.
\]

Nếu có 20 runs được lên lịch, 18 hợp lệ, 1 thiếu fixture và 1 scanner crash thì tỷ lệ là **18/20 = 90%**, không phải 18/18 = 100%. Định nghĩa rõ canceled-by-policy, outage và voluntary rerun; giữ mọi lần chạy bắt buộc trong dữ liệu, không chỉ các lần thành công.

### 9.3. SAST precision và recall trên bộ mẫu có nhãn

Với corpus 10 confirmed positives và 20 confirmed negatives, baseline:

```text
TP=7; FN=3; FP=5; TN=15
Precision=7/(7+5)=58.33%
Recall=7/(7+3)=70%
False-positive rate=5/(5+15)=25%
```

Sau một thay đổi rulepack giả định:

```text
TP=9; FN=1; FP=3; TN=17
Precision=9/(9+3)=75%
Recall=9/(9+1)=90%
False-positive rate=3/(3+17)=15%
```

Các số này chỉ có ý nghĩa khi **cùng corpus version, matching policy, scanner validity, source/engine context và nhãn đã được xác minh**. Với chỉ 10 positive cases, một case thay đổi làm recall biến động **10 điểm phần trăm**; cần báo n và từng critical case, không suy độ chính xác đại diện toàn production.

### 9.4. False positive không phải mọi alert đã bị đóng

Ticket closed vì đã fix **không phải FP**. Ticket closed vì exception có approver cũng **không phải FP**. Có ít nhất:

- **Confirmed vulnerability:** finding thật, cần remediation hoặc quyết định rủi ro.
- **Confirmed false positive:** hypothesis bị bác bỏ bằng source/runtime oracle.
- **Accepted risk:** finding có thể thật, có approval và expiry.
- **Duplicate:** nhiều alerts cho cùng root cause.
- **Unresolved:** cần thêm evidence.
- **Invalid scan:** request/source chưa được phân tích hợp lệ.

Nếu review chỉ 20 alerts dễ nhất rồi báo “precision = 80%”, đó là **precision trên nhóm đã review**, không nhất thiết đại diện toàn queue. Ghi sampling method và unexplored backlog.

### 9.5. Thời gian tới kết luận có thể hành động

Ví dụ:

```text
Finding first appears: Mon 09:00
Reviewer confirms root cause and owner: Tue 14:00
Developer receives actionable issue: Tue 15:00
```

Nếu metric là `time-to-actionable`, phải định nghĩa **timestamp bắt đầu và kết thúc** nhất quán, không đổi từ “thời gian scanner chạy” sang “thời gian reviewer xử lý” giữa hai giai đoạn. Báo median và p90/p95 theo khả năng mẫu; dùng business days hay calendar days phải nhất quán.

### 9.6. Verified fix khác resolved ticket

Một ticket được mark `Done` sau khi merge code chưa chứng minh lỗ hổng đã sửa trong runtime. Đo:

```text
Confirmed vulnerability → owner assigned
 → patch merged → artifact digest built
 → deployment observed → regression test re-executed
 → fix verified on intended build
```

Nếu chưa retest được vì WAF/fixture, tình trạng là **FIX_PENDING_VERIFICATION**, không phải `VERIFIED`. KPI thời gian sửa cần bao gồm thời gian chờ xác minh nếu tên metric phản ánh verified fix; nếu chỉ đo “time to merge”, đặt tên khác.

### 9.7. Latency và overhead

Đo p95 cho **lane có scope rõ**:

- PR SAST lint/scan, có thể cùng commit với build.
- CodeQL extraction nếu cần build mode phù hợp.
- Nightly/release DAST authenticated lane.
- Review queue processing (không tính là thời gian pipeline).

Không cộng durations của hai jobs song song để ước lượng critical path. Một PR gate tốn 26 phút có thể chấp nhận được nếu baseline 22 phút và budget 30 phút, nhưng nếu làm developers thường xuyên bypass gate thì adoption có vấn đề cần xử lý.

### 9.8. Guardrails có thể đo

Đặt những tiêu chí zero-tolerance phù hợp:

- Không có active DAST request ngoài approved scope (kiểm bằng egress/trace logs).
- Không có production secrets/PII trong raw exports dùng chung.
- Không có một **critical verified positive case** bị scanner bỏ sót mới do rule regression nếu đã đặt hard gate.
- Không có scanner-induced state change ngoài fixture được duyệt.
- Không có pipeline pass khi thiếu mandatory evidence.

Zero events trên một thời kỳ **không bảo đảm rủi ro bằng không**; cần chứng minh logging/telemetry đủ để biết event có thể được quan sát. “0 incidents” mà không có cơ chế phát hiện không phải bằng chứng mạnh.

## 10. Soạn pilot charter trước khi bắt đầu

### 10.1. Charter một trang cần những trường nào?

```yaml
# MẪU NỘI BỘ, không phải CI/ZAP/Semgrep configuration.
pilot_id: "PILOT-ORDERS-01"
application: "orders-api"
chapter_goal: "Evaluate SAST and DAST integration for representative API"
scope:
  repository_ref: "<approved-repo>"
  source_revision_policy: "immutable-commit-per-run"
  stage_environment_ref: "<isolated-staging>"
  allowed_routes_ref: "<approved-route-matrix>"
  test_identities: ["alice-lab", "bob-lab"]
  test_data: "synthetic-only"
  excluded_actions: ["payment", "real-user-data", "production-active-scan"]
owners:
  executive_sponsor: "<sponsor>"
  application_owner: "<app-owner>"
  security_owner: "<security-owner>"
  ci_platform_owner: "<platform-owner>"
  test_data_owner: "<fixture-owner>"
timeline: "8 weeks including baseline and decision"
baseline_ref: "<reviewed-baseline>"
kpis:
  evaluated_dast_cases: ">=27/30 for 3 consecutive valid runs"
  valid_run_ratio: ">=18/20 scheduled runs"
  golden_sast_recall: ">=9/10 positive cases"
  max_golden_sast_fp: "<=3/20 negative cases"
guardrails:
  no_scope_violation: true
  no_critical_new_fn: true
  mandatory_critical_cases_evaluated: true
  restrict_raw_evidence: true
decisions:
  checkpoint_week: [2, 4, 6, 8]
  final_approvers: ["<security-owner>", "<app-owner>"]
```

**Điểm cần lưu ý:** đây là bản mẫu để minh họa cách viết charter, **không tạo approval hoặc cho phép scanner chạy**. Những giới hạn/thresholds phải được thực sự thống nhất bởi owners. Một YAML có đường dẫn staging không chứng minh môi trường đó cô lập, có dữ liệu giả hay đã được quyền truy cập.

### 10.2. Khẳng định những gì nằm ngoài scope

Ví dụ thí điểm chỉ bao gồm:

| Trong scope | Ngoài scope |
| --- | --- |
| Java/Spring source của orders-api | Frontend và service không thuộc orders-api |
| Semgrep/CodeQL rules/query packs đã review | Toàn bộ rules từ nguồn tùy ý |
| Staging order read APIs | Production customer orders |
| Synthetic Alice/Bob và ORDER-A/B | Người dùng/PII/transactions thật |
| Passive DAST và targeted active theo approval | Load test, brute force, scan diện rộng |
| Security fixes/retest trên đúng build | Tuyên bố toàn enterprise đã đạt chuẩn |

Một thí điểm có scope cụ thể giúp **đo lường trung thực**; đưa mọi thứ vào scope thường làm thiếu người xử lý, thiếu oracle và tạo quyết định khó biện hộ.

### 10.3. Pilot exit criteria khác backlog completion

Không cần mọi finding nhỏ đều được sửa ngay trong 8 tuần để chứng minh pipeline hoạt động. Nhưng cần:

- Các finding nghiêm trọng được triage, assign owner và xử lý theo risk policy.
- Những critical regressions có gate ngăn release theo yêu cầu.
- Có khả năng retest chính xác trên build fix.
- Các unknown/accepted risks có danh sách, approver, expiry và rationale.
- DAST/SAST validity được công bố minh bạch.

**Không đạt KPI remediation** dù integration chạy được vẫn có thể làm pilot **REVISE**, không phải một thành công đã hoàn tất.

## 11. Lộ trình 8 tuần: từ preflight đến quyết định nhân rộng

### 11.1. Nguyên tắc giai đoạn hóa

Một timeline minh họa có thể điều chỉnh theo size/team:

| Giai đoạn | Thời gian | Mục tiêu | Exit evidence |
| --- | --- | --- | --- |
| **0 – Đủ điều kiện** | Trước tuần 1 | Scope, hard gates, owners, budget, dữ liệu | Charter và approvals |
| **1 – Baseline** | Tuần 1–2 | Source/CI/staging inventory, số đo hiện tại | Baseline manifest, missing gaps |
| **2 – SAST shadow** | Tuần 3 | Semgrep + CodeQL analysis hợp lệ, không chặn PR vội | Reports, extraction, 1st triage |
| **3 – SAST calibration** | Tuần 4 | Rulepack, suppressions, golden corpus | Per-case TP/FP/FN, rollback |
| **4 – DAST preflight** | Tuần 5 | Test identities, fixtures, WAF/network, API matrix | Owner/negative controls, readiness |
| **5 – DAST observe** | Tuần 6 | ZAP passive/targeted active theo quyền, event/evidence | Planned vs valid coverage, raw refs |
| **6 – Gates & coaching** | Tuần 7 | Staged enforcement, runbook, maintainer rehearsal | Gate fault tests, owner sign-off |
| **7 – Evaluate & decide** | Tuần 8 | Scorecard/retro, quyết định expand/revise | Signed decision record |

Không ép mốc tám tuần bằng cách bỏ qua preflight: nếu tuần 5 chưa có môi trường test identity hợp lệ, để DAST **INCOMPLETE** và điều chỉnh kế hoạch. Một thí điểm có value khi **cho biết chính xác blocker** và cách khắc phục.

### 11.2. Tuần 1–2: inventory và baseline

Đầu việc:

1. Xác minh repository/language/build, application owner, CI workflows.
2. Ghi source/build provenance, deployed artifact identity và environment diagram.
3. Inventory endpoints, methods, API versions, roles, WAF/CDN/gateway paths.
4. Kiểm kê synthetic fixtures/test identities và cách reset.
5. Chọn weakness families và critical regression cases từ threat model.
6. Đo current pipeline duration và review effort.
7. Tạo raw report store restricted và schema manifest.
8. Chốt target matrix/case IDs **trước** khi tính coverage.

**Đầu ra:** baseline có references đủ để so về sau. Nếu DAST chưa chạy được, báo `DAST_BASELINE_NOT_ESTABLISHED`, không tự điền zeros.

### 11.3. Tuần 3: SAST chạy chế độ quan sát

Mục tiêu không phải lập tức block mọi PR. Nhóm phải biết:

- Semgrep rulepacks được load, parser hỗ trợ files và exceptions nào.
- CodeQL database/extraction bao phủ modules của Java/Spring.
- Findings có source/sink context, severity/confidence nào.
- Những finding bị trùng root cause giữa rules/tools.
- Tỷ lệ alerts reviewer có thể xử lý trong ngân sách thực.
- Raw JSON/SARIF có được lưu đúng quyền và phiên bản.

**Exit:** ít nhất một run đủ validity, một tập cases được triage và các lỗ hổng nghiêm trọng có owner/next action. Không lấy “sinh 0 alerts” làm exit khi source coverage chưa được xác minh.

### 11.4. Tuần 4: hiệu chỉnh rules và workflow triage

- Dùng fixture **positive và hard negative** cho rule/query được thay đổi.
- Ghi reviewer decision: TP, FP, accepted risk, duplicate, unknown.
- Đặt suppression có rationale, owner và expiry, không xóa raw evidence.
- Xem per-case regressions, đặc biệt critical positive bị mất.
- Thử quality gate **ở chế độ report-only/shadow** trước.
- Thống nhất owner response time và cách reopen findings.

**Exit:** baseline v1 và candidate rulepack đều đo trên **cùng validated corpus**, không có gate tự báo PASS khi report thiếu.

### 11.5. Tuần 5: làm DAST có nghĩa trước khi chạy active

Đây là phần dễ bị “đốt cháy giai đoạn”. Phải chuẩn bị:

```text
Verified deployment image digest D
  → app health/readiness + downstream DB
  → synthetic ORDER-A/B seed committed
  → Alice/Bob test identity with role/tenant canary
  → GET own-order positive controls
  → approved routes/methods/scope
  → network/WAF/origin reachability
  → safe scan profile and stop policy
```

Nếu WAF chặn runner, không tự né chính sách. Làm việc với WAF/platform owner để có **staging-only approved lane** hoặc isolated origin lab đủ bảo vệ. Ghi chính xác các API chưa được kiểm tra.

### 11.6. Tuần 6: DAST quan sát và hiệu chỉnh

Một chiến lược ít rủi ro:

- Bắt đầu **passive observation** trên traffic API hợp lệ.
- Đo routes và operation/case coverage với **mẫu số từ plan**, không từ crawler.
- Xem response status, Content-Type, schema và origin source.
- Khi được phép, dùng **targeted active checks** trên fixture an toàn, có rate/stop limits.
- Thu raw ZAP reports và request history ở restricted store.
- Gắn finding với app build, route, role, parameter và reviewer disposition.
- Kiểm tra postflight app health, DB/queue side effects và cleanup.

**Exit:** có DAST validity/coverage report để biết scanner đã thử gì và những gì còn thiếu. DAST có thể không phát hiện finding nhưng vẫn đạt **độ tin cậy về phép kiểm** khi conditions hợp lệ.

### 11.7. Tuần 7: kiểm thử chính quality gate

Trước khi enforce, tạo một số **fault-injection cases trong lab được phép**:

| Failure injection | Kết quả gate bắt buộc |
| --- | --- |
| Semgrep config bị lỗi hoặc scan target rỗng | INCOMPLETE, không PASS |
| CodeQL database thiếu required module | INCOMPLETE |
| Deployment image digest khác build dự kiến | INCOMPLETE/BLOCK theo policy |
| Auth canary nhận 200 HTML login | INCOMPLETE |
| Fixture positive GET trả 404 | INCOMPLETE |
| WAF challenge route bắt buộc | INCOMPLETE |
| ZAP report JSON bị thiếu/hỏng | INCOMPLETE |
| Một confirmed critical finding | BLOCK hoặc exception có approval |
| Cleanup không thành công | Operational gate theo policy, owner xử lý |

Chỉ sau khi gate xử lý đúng các lỗi này mới cân nhắc **enforcement cho các điều kiện có độ tin cậy cao**. Không block PR vì hàng chục findings chưa review hoặc vì tester không có quyền truy cập staging.

### 11.8. Tuần 8: quyết định có bằng chứng

Nhóm trình:

1. Scorecard KPI với baseline, observed, target, n và confidence.
2. Các findings confirmed, false positives, unresolved, duplicates và accepted risks.
3. Coverage/module/route gaps và invalid runs.
4. Tác động CI latency, cost, flakiness, triage effort.
5. Kết quả fault injections và rollback rehearsal.
6. Đánh giá developer/operator usability.
7. Các hard guardrails, incidents, unresolved approvals.
8. Kiến nghị expand, revise/pause hoặc stop có owner và deadline.

Nếu mục tiêu không đạt, **một bài học cụ thể và kế hoạch cải thiện vẫn có giá trị**; không tô xanh scorecard để gọi thành công.

## 12. Công việc SAST thí điểm: Semgrep và CodeQL

### 12.1. Phân vai hai công cụ theo câu hỏi

| Công cụ | Vai trò trong thí điểm | Bằng chứng tính hợp lệ |
| --- | --- | --- |
| **Semgrep** | Pattern/ruleset kiểm tra mã nhanh, phản hồi PR | Đúng source revision, rules load, parsed files, errors/exclusions |
| **CodeQL** | Queries và data-flow analysis cho các ngôn ngữ hỗ trợ | Database/extraction build, modules, query pack, result validity |
| **Developer tests** | Xác minh framework semantics và regression của fixes | Oracle, unit/integration results, build identity |
| **Reviewer** | Phân biệt TP/FP/unknown, mức rủi ro | Evidence/source path và quyết định có owner |

Không có công cụ nào tự đảm bảo **mọi lỗ hổng** trong codebase được phát hiện. SAST là một lớp bằng chứng, cần bổ sung runtime controls và review.

### 12.2. Điểm kiểm tra Semgrep

Một chạy thử CLI trên source đã có quyền, cú pháp **mang tính minh họa**:

```bash
semgrep scan \
  --config ./security/semgrep-rules \
  --json \
  --output semgrep-results.json \
  ./src
```

Trong pipeline thật, pin/ghi engine version, rulepack digest và path; kiểm tra option theo phiên bản cài đặt. Đừng chỉ đọc file output:

- Có parse errors, missing files hoặc exclusions ngoài ý định?
- Ruleset có những rules kỳ vọng không?
- Output JSON có đủ source/context để triage?
- Có dynamic/generated code bị bỏ qua? Điều đó có nằm trong scope không?
- Có exceptions làm ẩn alerts mà reviewer chưa duyệt?
- Có tool error được adapter tự biến thành 0 findings?

**KPI đầu tiên** thường là *valid SAST source coverage* và số findings được triage có evidence, không phải số rules chạy càng nhiều càng tốt.

### 12.3. Điểm kiểm tra CodeQL

Với Java/Spring hoặc stack compiled, CodeQL database thường phụ thuộc cách xây dựng/thu thập source tương ứng. Bài thí điểm cần:

```text
Source commit C
  → build mode + dependency/toolchain
  → CodeQL database creation/extraction
  → expected modules/source roots validation
  → approved query pack execution
  → SARIF/raw result + diagnostics
  → reviewer triage / case-level matching
```

Một query SARIF rỗng trên database thiếu modules **không phải một true negative**. Nếu code thay đổi sau database build, kết quả đó không được gắn như evidence của commit mới.

### 12.4. Chọn rule/query set theo threat model

Không nhất thiết bật mọi rule severity từ ngày đầu. Ưu tiên:

- SQL injection và unsafe string construction trên database paths quan trọng;
- command/file/process operations nếu stack có;
- output encoding và XSS contexts khi có HTML/templating;
- secret handling trên source được cấp quyền;
- authorization patterns/risky repository access để review;
- những regression cases từng gây incident.

**Không nhầm rule tồn tại với khả năng detector chứng minh mọi case**: business logic/BOLA cần oracle riêng. Bắt đầu từ tập phù hợp, sau đó mở rộng khi đo được FP/FN và effort.

### 12.5. Dùng một corpus đã xác minh thay alert count

Để đo cải thiện ruleset:

```text
Corpus:
  10 confirmed positive cases
  20 confirmed negative/hard-negative cases

Baseline:
  TP=7, FN=3, FP=5, TN=15

Candidate:
  TP=9, FN=1, FP=3, TN=17

Evaluation:
  same corpus + rules matching policy
  no new critical FN
  positive/negative labels independently reviewed
```

Nếu chỉ nhìn raw alerts, một rule có thể tạo ít alerts vì ignore file hoặc suppression. **Case-level TP/FP/FN/TN** và source validity mới trả lời câu hỏi detector cải thiện hay không.

### 12.6. Tách detection khỏi triage

Một finding có thể:

1. Được Semgrep và CodeQL cùng phát hiện (duplicate root cause).
2. Là một **true vulnerability** trong source nhưng chưa reachable trong staging.
3. Là một **false positive** do wrapper đã check permissions.
4. Là một **unresolved hypothesis** cần source/runtime evidence.
5. Là một **accepted risk** có approver/expiry, không phải FP.

Đo **volume**, **unique root causes**, **case-level detection**, **triage time** riêng. Thí điểm không nên đưa mục tiêu “giảm số lượng alerts” để rồi động cơ là xóa rules.

## 13. Công việc DAST thí điểm: OWASP ZAP và API oracle

### 13.1. DAST đòi hỏi runtime có thể kiểm chứng

Một ZAP scan hợp lệ cần xác nhận:

```mermaid
flowchart TD
    A["Approved staging target"] --> B{"Observed build matches?"}
    B -->|"Không"| X["TARGET_INVALID"]
    B -->|"Có"| C{"App + dependencies healthy?"}
    C -->|"Không"| Y["ENVIRONMENT_INVALID"]
    C -->|"Có"| D{"Synthetic fixtures committed?"}
    D -->|"Không"| Z["FIXTURE_INVALID"]
    D -->|"Có"| E{"Test role/session canaries valid?"}
    E -->|"Không"| W["AUTH_INVALID"]
    E -->|"Có"| F{"Approved scope/traffic and origin reachability?"}
    F -->|"Không"| V["NETWORK / WAF / SCOPE_INCOMPLETE"]
    F -->|"Có"| G["Run safe passive/targeted checks"]
    G --> H["Validate per-case responses, findings and cleanup"]
```

Không dùng `ZAP exit code 0` hoặc `HTTP 200` làm thay *business oracle*. ZAP có thể chỉ nhận HTML login hoặc WAF block page; vẫn phát report không có alerts.

### 13.2. Một DAST target matrix cho orders-api

| Case | Actor | Method + route | Fixture | Security hypothesis |
| --- | --- | --- | --- | --- |
| D-01 | Guest | GET `/api/catalog` | Synthetic catalog | Public baseline + passive checks |
| D-02 | Alice/customer | GET `/api/me` | Test identity Alice | Auth canary |
| D-03 | Bob/customer | GET `/api/me` | Test identity Bob | Auth canary |
| D-04 | Alice/customer | GET `/api/orders/ORDER-A` | Owned ORDER-A | Positive owner control |
| D-05 | Bob/customer | GET `/api/orders/ORDER-B` | Owned ORDER-B | Positive owner control |
| D-06 | Bob/customer | GET `/api/orders/ORDER-A` | Alice owns A | Horizontal authorization |
| D-07 | Alice/customer | GET `/api/orders/ORDER-B` | Bob owns B | Horizontal authorization |
| D-08 | Alice/customer | GET `/api/orders` | A and B exist | List filtering |
| D-09 | Bob/customer | GET `/api/orders` | A and B exist | List filtering |
| D-10 | Test actor | Approved validation route | Safe synthetic input | Input validation under scope |

Đây là **10 minh họa** trong kế hoạch 30 cases, không phải một API inventory đầy đủ. Với object authorization, Bob nhận 403/404 chỉ có ý nghĩa nếu Alice đọc A được và Bob đọc B được. Nếu WAF chặn mọi request của Bob, **negative control chưa được kiểm tra**.

### 13.3. Passive và active DAST không giống nhau

- **Passive checks** quan sát HTTP messages đã được capture; không tự chứng minh mọi route được gọi.
- **Active checks** tạo request/payload theo scan profile, có thể tác động hệ thống; yêu cầu explicit permission và test state an toàn.
- **Business authorization checks** cần principal/object relationship, không tự phát sinh chỉ vì ZAP crawler thấy một ID.

Thí điểm nên có **lanes**: PR SAST nhanh, DAST passive/release hoặc nightly theo phép, targeted security regression riêng. Không chạy active scanner trên production hoặc host ngoài scope chỉ để đạt KPI coverage.

### 13.4. Cách quản lý WAF và identity

Nếu staging có WAF/SSO:

1. Đo legitimate request canary qua edge.
2. Correlate WAF event và origin logs để biết request có tới app.
3. Không đồng nhất 403 WAF với server authorization denial.
4. Nếu edge chặn scanner, ghi **EDGE_BLOCKED/INCOMPLETE**.
5. Làm việc với WAF owner để tạo **isolated origin staging** hoặc policy testing được phê duyệt, thời hạn hẹp, có rollback.
6. Không xoay IP, giả fingerprint hay dùng header do client tự khai để bypass production.

Một WAF đang bảo vệ theo policy có thể hoạt động đúng, nhưng **application DAST vẫn có coverage gap**. Hai loại kết quả cần báo riêng.

### 13.5. Một case đạt “đã kiểm tra” cần gì?

Ví dụ D-06 Bob đọc ORDER-A của Alice:

```text
Scope / build match: PASS
Health / fixture: PASS
Alice GET ORDER-A: 200 JSON owner=Alice
Bob GET ORDER-B: 200 JSON owner=Bob
Bob auth canary: 200 JSON subject=Bob
Bob GET ORDER-A: 403 or 404 per approved contract
No Alice data in response; no unintended side effect
Origin path attribution: VERIFIED

Case security outcome: PASS in this scenario
```

Nếu Bob response 200 HTML login, đánh **AUTH_CONTEXT_INVALID**, không PASS. Nếu Bob nhận 200 JSON chứa dữ liệu của Alice, đó có thể là **confirmed BOLA** với bằng chứng đầy đủ. Nếu ORDER-A chưa tồn tại, không gọi 404 là authorization PASS.

### 13.6. Scanner coverage và test coverage khác nhau

Một run có 4.000 HTTP messages nhưng chỉ kiểm được 18/30 case-level plans có thể bị thiếu:

- authenticated paths;
- route/method/version combinations;
- fixture state;
- intended active checks;
- data flow/origin reachability;
- authorization relationship.

**Mẫu số phải là approved planned cases**. Không lấy số requests hoặc alerts làm chỉ số bao phủ security. Trong dashboard, báo *attempted*, *origin-reached*, *valid*, *security-evaluated* và *not-tested* riêng.

## 14. Thiết kế CI/CD từ thí điểm tới vận hành thật

### 14.1. Một sơ đồ dependency có thể kiểm chứng

```mermaid
flowchart TD
    A["Trusted checkout: source commit C"] --> B["Semgrep source analysis"]
    A --> C["CodeQL database / extraction"]
    A --> D["Build artifact digest D"]
    C --> E["CodeQL queries + validity"]
    D --> F["Deploy D to isolated staging"]
    F --> G["Observed digest + health check"]
    G --> H["Seed fixtures + auth test identities"]
    H --> I["Scope / origin / role / fixture canaries"]
    I --> J{"Preflight valid?"}
    J -->|"No"| K["INCOMPLETE, skip active checks"]
    J -->|"Yes"| L["Approved ZAP / API security regressions"]
    L --> M["Postflight / cleanup"]
    K --> M
    B --> N["Trusted evidence / policy evaluator"]
    E --> N
    M --> N
    N --> O["PASS / WARN / BLOCK / INCOMPLETE"]
```

Đây là cấu trúc khái niệm, không phải pipeline syntax của một nhà cung cấp CI cụ thể. Có thể tối ưu parallel branches nhưng không được chạy DAST **trước khi deployment/fixture/auth preconditions hợp lệ**.

### 14.2. Chọn nơi chặn cho phù hợp độ tin cậy

| Giai đoạn | Trigger | Hành vi | Vì sao |
| --- | --- | --- | --- |
| Observe | PR/CI | Báo kết quả, chưa block do rule noise | Thu baseline/triage |
| Validate | PR/release | Block nếu scanner config thiếu/invalid | Không cho “không scan cũng xanh” |
| Targeted enforce | PR/release | Block confirmed critical regressions theo policy | High confidence và có owner |
| Nightly DAST | Schedule/staging | Chạy approved scope, issue/triage, report validity | Không làm chậm mọi PR |
| Release-candidate DAST | Release gate | Required critical cases phải có evidence | Bảo vệ release decision |
| Expand | Dịch vụ mới | Onboard theo chuẩn + calibrate per stack | Không copy blind thresholds |

Không bật ngay “block mọi high severity alert” khi false-positive triage và exceptions chưa hoạt động. Ngược lại, việc chạy ở shadow **không được che confirmed critical issues**: chúng vẫn cần owner và risk decision theo chính sách.

### 14.3. Tách execution, validity, findings và policy

```text
Execution:
  COMPLETED / FAILED / TIMEOUT / CANCELLED

Validity:
  VALID / PARTIAL / INVALID_BUILD / INVALID_AUTH
  / INVALID_FIXTURE / INVALID_SCOPE / INVALID_ANALYSIS

Findings:
  CONFIRMED / NEEDS_REVIEW / FALSE_POSITIVE
  / ACCEPTED_RISK / DUPLICATE / NOT_TESTED

Policy:
  PASS / WARN / BLOCK / INCOMPLETE
```

Một ZAP run có **execution COMPLETED** nhưng **validity PARTIAL** vì WAF chặn critical route; security gate tổng phải **INCOMPLETE** cho mandatory scope. Một Semgrep JSON thiếu vì parser crash cũng không tự trở thành “0 alerts”.

### 14.4. Pseudocode cho trusted gate

```text
evidence = collect_from_trusted_jobs()
reasons = []

if missing_required_report_or_invalid_schema:
    reasons += ["EVIDENCE_MISSING"]
if source_commit_or_image_digest_mismatch:
    reasons += ["PROVENANCE_MISMATCH"]
if missing_required_sast_modules_or_rules:
    reasons += ["SAST_COVERAGE_INCOMPLETE"]
if invalid_auth_or_fixture_or_origin_preflight:
    reasons += ["DAST_PRECONDITION_INVALID"]
if required_critical_dast_targets_not_evaluated:
    reasons += ["CRITICAL_DAST_COVERAGE_GAP"]
if unapproved_target_or_active_method_detected:
    reasons += ["SCOPE_VIOLATION"]
if confirmed_critical_finding_without_valid_exception:
    reasons += ["CRITICAL_SECURITY_RISK"]
if cleanup_or_resource_reconciliation_failed:
    reasons += ["CLEANUP_INCOMPLETE"]

decision = approved_policy_evaluate_all(reasons, reviewed_findings)
publish(decision, reasons, covered_scope, evidence_references)
```

**Pseudocode minh họa**, không phải một policy engine. Các conditions phải được kiểm tra **độc lập và đầy đủ**, tránh `if/else` loại một lỗi nghiêm trọng chỉ vì một lỗi khác xuất hiện trước. Precedence giữa `BLOCK`, `INCOMPLETE` và exceptions phải do security/release owners phê duyệt. Không cho một PR chưa được tin cậy sửa labels, targets, thresholds hoặc approval để tự pass.

### 14.5. Gate xử lý cả upstream job bị skip

Nhiều nền tảng CI có thể **skip downstream job nếu dependency fail**. Nếu job tổng hợp gate cũng bị skip, dashboard có thể trông xanh vì không có quyết định. Cần thiết kế collector/final job theo cơ chế nền tảng để:

- đọc trạng thái required jobs kể cả FAILED/SKIPPED/CANCELLED;
- ghi reason codes và đúng manifest;
- không cho release promotion tiếp tục khi gate chưa quyết định;
- thử failure injection trên staging/repo lab;
- vẫn lưu partial findings/diagnostics có giá trị;
- đảm bảo cleanup best-effort cùng TTL watchdog nếu runner bị kill.

Không viết “gate vẫn chạy khi fail” rồi coi như đã kiểm chứng; cần **thử trường hợp fail thật trong lab**.

### 14.6. Version và provenance xuyên các job

Mỗi raw report nên gắn:

```text
pilot_id
ci_run_id
source_commit
build_artifact_digest
deployed_observed_digest (for DAST)
scanner_name + engine_version
ruleset/querypack/add-on/scanplan digest
corpus/target_matrix_version
scope_approval_reference
start/end timestamps + execution status
raw_report_hash + restricted evidence reference
```

Không ghép “latest Semgrep report” của commit C1 với “latest ZAP report” của image từ C2 rồi tính chất lượng release. **Tính toàn vẹn và cùng một nguồn** quan trọng hơn việc có đủ ba logo tool trên dashboard.

### 14.7. Quyền CI và dữ liệu kiểm thử

- PR từ nguồn chưa tin cậy không có production secrets và không được quyết định target quét.
- SAST PR job chỉ cần quyền đọc source và rules đã review.
- Deployment test job dùng scoped credentials cho staging, không cluster-admin toàn hệ thống.
- Test identities ngắn hạn, có rotation/revocation theo chính sách.
- ZAP runner bị giới hạn network egress tới approved host/method scope ở mức hạ tầng nếu có thể.
- Raw proxy history có thể chứa cookies/Authorization/PII; lưu restricted, dashboard chỉ dùng sanitized derived summary.
- Fixture cleanup chỉ xóa resources **run-owned**; có orphan ledger và TTL.

Một báo cáo pilot mất token hoặc làm lộ origin production là **thất bại guardrail** cho dù precision/recall cao.

## 15. Từ findings tới remediation có thể đo được

### 15.1. Một finding không tự chuyển thành backlog hữu ích

Quy trình:

```mermaid
flowchart TD
    A["Raw finding từ Semgrep/CodeQL/ZAP"] --> B["Normalize + link run/case evidence"]
    B --> C{"Có đủ source/runtime context?"}
    C -->|"Không"| D["NEEDS_REVIEW / collect evidence"]
    C -->|"Có"| E{"Reviewer xác minh hypothesis?"}
    E -->|"False positive"| F["Record FP + rule feedback"]
    E -->|"Duplicate"| G["Link parent root cause"]
    E -->|"Confirmed"| H["Assess impact + assign owner"]
    E -->|"Unresolved"| D
    H --> I["Fix or approved risk decision"]
    I --> J["Build/deploy fix + regression test"]
    J --> K{"Fix verified on correct build?"}
    K -->|"No"| L["Reopen / pending verification"]
    K -->|"Yes"| M["VERIFIED_FIX + close"]
```

Triage cần evidence tối thiểu:

- file/line/source→sink hoặc method/path/role/fixture;
- root cause hypothesis và counter-evidence;
- source/build/scan config identity;
- reviewer, confidence, impact, owner;
- raw restricted reference và sanitized summary;
- kết luận TP/FP/duplicate/accepted risk/unknown;
- next action và retest requirement.

### 15.2. Tách severity khỏi confidence

Một finding có **impact tiềm tàng cao** nhưng evidence yếu có thể cần điều tra sớm; không tự gọi confirmed critical. Một finding dễ tái hiện nhưng ảnh hưởng thấp vẫn phải ghi đúng severity theo threat model. Công cụ có thể gán severity/confidence ban đầu; **owner/reviewer** cần đối chiếu business context.

### 15.3. Không đặt KPI “fix tất cả findings”

Vì:

- raw alerts có false positives, duplicates và unresolved;
- severity không đồng đều;
- một số findings đã được chấp nhận rủi ro có thời hạn;
- số alerts tăng có thể do coverage tốt lên;
- việc “close” hàng loạt không chứng minh remediation.

Thay bằng KPI như:

```text
Confirmed high-risk findings assigned within approved SLA
Percentage of fixes with verification on deployed artifact
Median/p90 time-to-actionable triage
Median/p90 confirmed-to-verified fix time
Unknown/unreviewed backlog with explicit aging
Critical regressions blocked by trusted gate
```

Đặt mẫu số, cohort và cửa sổ thời gian. Một finding chưa đến ngày đáo hạn không nên bị coi là “fix overdue” chỉ vì thuộc pipeline pilot.

### 15.4. KPI không được khuyến khích che false negatives

Một rulepack phát **ít FP** có thể làm reviewer vui nhưng bỏ sót nhiều lỗ hổng thật. Bộ mẫu golden cần có positives và hard negatives; đo **recall và precision cùng nhau**. Với BOLA/business logic, dùng positive/negative authorization regression để bổ sung vì scanner chung không thể tự suy ownership contract.

### 15.5. Gắn lessons learned vào backlog có owner

Ví dụ bảng:

| Phát hiện từ pilot | Chủ sở hữu | Hành động | Bằng chứng hoàn tất |
| --- | --- | --- | --- |
| CodeQL bỏ module `billing-shared` | Build/platform | Sửa extraction + module manifest | Database có đủ required roots |
| ZAP vào HTML login | App/test identity | Sửa session harness | `/api/me` đúng role/tenant |
| WAF chặn staging scanner | WAF/platform | Tạo approved isolated test lane | Origin canary + WAF policy evidence |
| Semgrep báo sai JDBC bind | Security tooling | Hard negative + rule review | FP case không còn, critical recall giữ |
| Findings không có assignee | Engineering lead | Thiết lập routing/RACI | Assignment SLA đo được |
| Fix chỉ merge chưa retest | Release owner | Link verified build + tests | Recorded verified-fix state |

**Không để backlog cải thiện hạ tầng lẫn với vulnerabilities đã confirmed** mà mất ưu tiên. Hai nhóm đều cần người chịu trách nhiệm và ngày đánh giá.

## 16. Phân công trách nhiệm và chi phí thí điểm

### 16.1. RACI giản lược

Các chữ **R** (thực hiện), **A** (chịu trách nhiệm cuối), **C** (tham vấn), **I** (được thông báo) dùng trong bảng minh họa:

| Hoạt động | App owner | Security | CI/platform | WAF/test-data | Sponsor |
| --- | --- | --- | --- | --- | --- |
| Chọn service/scope | R | C | C | C | **A** |
| Threat model + critical cases | R | **A** | I | C | I |
| Semgrep/CodeQL rule choice | C | **A/R** | R | I | I |
| Build/deploy provenance | C | C | **A/R** | I | I |
| Test identities/fixture setup | R | C | C | **A/R** | I |
| DAST scope/active approval | C | **A** | C | R/C | I |
| Finding adjudication | R | **A/R** | I | C | I |
| Remediation implementation | **A/R** | C | C | I | I |
| Quality gate implementation | C | **A** | R | C | I |
| Pilot go/no-go | R | R | C | C | **A** |

Một tổ chức có thể gán khác; nguyên tắc là **mỗi quyết định có đúng một accountable owner**, người thực hiện có quyền sửa và bằng chứng được giao tới đúng người. Không để “security owns all alerts” nếu developer mới là người hiểu service và chịu trách nhiệm sửa.

### 16.2. Dự toán nguồn lực trước khi chọn service

Một pilot charter cần ước lượng:

- Engineering hours để tích hợp runner/rules và điều chỉnh build.
- Thời gian security review/triage những findings chưa rõ.
- Platform time để dựng staging, network, secrets, artifact storage.
- Test-data/identity effort: synthetic fixtures, auth canary, reset/cleanup.
- CI runner minutes và license/tooling cost nếu có.
- Opportunity cost khi developer chờ gate hoặc xử lý false positives.
- Công duy trì sau pilot: upgrades, rule tuning, exception review, evidence retention.

Không lấy “Semgrep/ZAP dùng miễn phí” làm kết luận toàn chương trình không tốn chi phí. **Chi phí thực thường nằm ở tích hợp, triage, hạ tầng và vận hành**.

### 16.3. Cách đo chi phí không làm méo khuyến khích

```text
PilotWeeklyOpsEffort =
  security_triage_hours
  + developer_reproduction_hours
  + CI/tooling_maintenance_hours
  + fixture/environment_recovery_hours
```

Đây là **metric effort minh họa**, không phải tiền tệ hay công thức ROI. Khi so pilot trước–sau cần ghi phạm vi work và severity mix; nếu tuần sau có major incident mới, effort tăng không tự chứng minh scanner kém.

### 16.4. Developer adoption là tín hiệu quan trọng

Đo bằng bài kiểm tra vận hành:

- Maintainer độc lập có thể chạy SAST local/CI trên đúng source.
- Maintainer biết đọc evidence/source→sink, không chỉ severity.
- Maintainer hiểu false positive vs test invalid vs accepted risk.
- Maintainer biết tái tạo ZAP authorized test context và kiểm positive controls.
- Maintainer biết cách yêu cầu exception hợp lệ và hạn hết hiệu lực.
- Maintainer biết dừng scan, thu log và rollback khi gây ảnh hưởng.

“Đã mở workshop 2 tiếng” là **activity metric**; “3/4 maintainers đã thực hiện được một drill” là **capability outcome** đáng tin hơn.

## 17. Quyết định go / revise / pause / stop sau pilot

### 17.1. Không chỉ có nhãn thành công hoặc thất bại

| Quyết định | Khi nào phù hợp | Hành động |
| --- | --- | --- |
| **GO / EXPAND** | Hard guards đạt, metrics đủ evidence, maintainers tự vận hành, gaps không critical | Nhân rộng có kiểm soát sang service cùng stack |
| **REVISE / EXTEND** | Có giá trị nhưng chưa đạt một số mục tiêu hoặc n thấp | Sửa fixture, scanner plan, metrics và đo thêm |
| **PAUSE** | Thiếu quyền/staging, scope chưa rõ, data exposure hoặc telemetry mất | Tạm dừng phần rủi ro, xử lý prerequisite |
| **STOP / ROLLBACK** | Vi phạm hard guardrail, ảnh hưởng hệ thống, leak secrets, gate không đáng tin | Tắt/rollback phần mới, điều tra và khắc phục |

**Không đồng nhất STOP thí điểm với ngưng tất cả bảo mật**: các remediation đã confirmed và kiểm soát hiện hành vẫn phải được xử lý. STOP ở đây là dừng rollout/scan mode không an toàn.

### 17.2. Điều kiện GO phải đồng thời có bằng chứng

Ví dụ một bộ yêu cầu:

1. Không có scope/data/privilege incident trong phạm vi đã quan sát.
2. Required critical SAST/DAST cases có validity và no-new-FN theo policy.
3. K1/K2 coverage và valid-run targets đạt hoặc exception đã duyệt có giới hạn rõ.
4. KPIs triage/fix không xấu đi nghiêm trọng khi đã điều chỉnh case mix.
5. PR/release latency nằm trong ngân sách thỏa thuận.
6. Tool failure/missing report tạo INCOMPLETE hoặc BLOCK, không PASS.
7. Raw evidence protected, retention/cleanup hoạt động.
8. Maintainers có thể tiếp nhận mà không cần một cá nhân “hero”.
9. Có backlog/rủi ro còn lại và đội ngũ nhận trách nhiệm.
10. Decision record được owners có thẩm quyền ký duyệt.

**GO không có nghĩa mọi vulnerability đã được sửa hoặc ứng dụng an toàn tuyệt đối**. Nó có nghĩa **quy trình được thí điểm đủ tin cậy để mở rộng trong scope tương tự**.

### 17.3. Khi KPI xung đột

Tình huống:

```text
Golden SAST recall: 70% → 90% (better)
PR SAST p95: 22 → 38 minutes (over budget)
Critical new FN: 0
Developer triage effort: 10 → 12 hours/week
```

Không chọn “PASS” chỉ vì recall tăng. Kết quả có thể là **REVISE**: tối ưu caching/parallelism hợp lệ, loại duplicates, điều chỉnh vị trí CI lane hoặc chỉ áp targeted queries trong PR; nhưng phải kiểm tra lại recall trên corpus. Đừng đơn giản disable rules để giảm thời gian nếu bỏ mất critical cases.

### 17.4. Khi metrics đạt nhưng evidence thiếu

Giả sử dashboard:

```text
DAST coverage: 30/30 (claimed)
ZAP raw report: exists
Auth canary: missing
Observed deployment digest: unknown
WAF/origin attribution: unknown
```

Đây là **INCOMPLETE**, không phải GO. Con số 30/30 chỉ có ý nghĩa khi từng case hợp lệ trên đúng build và đúng route. Cần sửa metric collector/preflight rồi đánh giá lại.

### 17.5. Mẫu biên bản quyết định

```yaml
# MẪU INTERNAL DECISION RECORD
pilot: "PILOT-ORDERS-01"
decision_date: "<actual-date>"
decision: "GO | REVISE | PAUSE | STOP"
scope_evaluated: "<service-and-test-scope>"
source_build_range: "<verified-builds>"
metrics_ref: "<reviewed-scorecard>"
hard_guardrails_ref: "<guardrail-checks>"
unresolved_risks:
  - "<case-id / reason / owner / due-date>"
open_coverage_gaps:
  - "<target-id / why-not-tested / criticality>"
decision_rationale: "<evidence-grounded-explanation>"
expand_to: "<only-if-approved-next-target>"
rollback_plan_ref: "<approved-runbook>"
approved_by:
  - "<security-owner>"
  - "<engineering-or-release-owner>"
```

Tài liệu này giúp người sau hiểu vì sao triển khai được nhân rộng. Không sửa ngược KPI baseline hoặc xóa các runs thất bại để hợp lý hóa quyết định.

### 17.6. Quyết định GO nên có điều kiện hậu kiểm

Khi mở rộng:

- giữ 1–2 tuần **shadow on new service** để xác nhận assumptions;
- test lại parser/language/extraction và auth/fixture compatibility;
- có reviewer/owner cho critical findings;
- monitor valid-run coverage, false-positive overhead và p95 runtime;
- định nghĩa stop/rollback triggers cho service mới;
- chỉ sao chép **cấu trúc hợp đồng đo**, không sao chép vô điều kiện **ngưỡng và active scan plan**.

## 18. Tình huống xuyên suốt: chọn orders-api và bảo vệ quyết định

### 18.1. Buổi họp đầu tiên

Ba nhóm đề xuất:

- Product muốn bắt đầu từ **payments-core** vì dữ liệu có rủi ro cao.
- Platform muốn chọn **catalog API** vì staging/CI rất sạch.
- Security muốn chọn **orders-api** vì có authentication, database, BOLA controls và source flows để đo SAST/DAST.

Thay vì bỏ phiếu theo cảm giác, họ đi qua **hard gates và rubric đã duyệt**. Payments-core không đạt yêu cầu staging/data nên chưa được phép active-test; catalog được 91/100 nhưng tính đại diện chỉ 3/5 cho mục tiêu authenticated API. Orders-api 85/100, đại diện 5/5 và đủ quyền/staging nên được chọn.

### 18.2. Công việc còn lại dù đã chọn ứng viên

Chọn xong **không có nghĩa môi trường đã sẵn sàng**. Đội ghi:

```text
App owner: team-orders
Security owner: appsec-pilot
Platform owner: dev-platform
Target: isolated orders staging
Roles: Alice/customer, Bob/customer, admin if explicitly approved
Fixtures: synthetic ORDER-A and ORDER-B
Source/build: immutable commit and image digest
WAF: staging policy and owner required
Scan plan: Semgrep/CodeQL + ZAP approved target matrix
Baseline: 2 weeks and all scheduled run outcomes
Critical regression cases: business-auth and data access
```

Thông tin owner và tên ở đây đều giả định. Trong tổ chức thật, cần có **tên nhóm/kênh liên hệ thật và người có quyền duyệt**.

### 18.3. Phát hiện baseline làm thay đổi kế hoạch

Ở tuần 2, nhóm thấy:

```text
CodeQL:
  Build passed
  Extraction covers 3 of 4 expected Java modules
  Validity: INCOMPLETE

ZAP:
  Process success and report created
  18/30 security cases evaluated
  12 protected cases fail auth or WAF origin-reachability
  Validity: PARTIAL

Semgrep:
  Rules load, files parsed
  14 alerts, 5 awaiting reviewer
  Validity: VALID for declared source scope
```

Đây là một kết quả baseline **hữu ích**: biết chính xác extraction và DAST preflight cần sửa. Không nói CodeQL “không phát hiện lỗi ở module thứ tư” hoặc ZAP “12 cases an toàn vì không có alert”.

### 18.4. Tuần 3–4: chất lượng không chỉ là giảm alerts

Đội sửa CodeQL extraction, version hóa query pack, bổ sung hard negatives cho một rule Semgrep báo nhầm JDBC parameter binding. Golden corpus được reviewer xác minh:

```text
10 positives + 20 negatives
Old: TP=7, FN=3, FP=5, TN=15
New: TP=9, FN=1, FP=3, TN=17
```

Người phụ trách không tuyên bố “ứng dụng giảm 40% vulnerabilities”. Chỉ có thể nói **detector performance cải thiện trên bộ mẫu này**, với counts và uncertainty rõ. Một actual vulnerability chỉ được gọi FIXED sau khi patch và test trên build mới.

### 18.5. Tuần 5–6: WAF chặn canary ZAP

Tại staging, Alice GET ORDER-A qua hostname quét nhận 200 HTML “browser verification” thay vì JSON. ZAP vẫn chạy và sinh 0 alerts.

Nếu team theo lối cũ: “No high alerts → PASS”. Theo kế hoạch pilot, logic đúng:

```text
Execution: COMPLETED
Network endpoint: reachable
WAF challenge: observed
Business positive oracle: FAILED
Origin security evaluated: NOT_EVALUATED for affected cases
Final: INCOMPLETE, coordinate WAF/platform owner
```

Đội làm việc với WAF owner để có **staging test lane được phê duyệt**, không tìm cách giả traffic để lách WAF production. Sau khi test đúng origin/roles và data, đạt 28/30 valid cases; hai cases còn thiếu được phân loại và review theo criticality.

### 18.6. Tuần 7: quality gate tự được kiểm tra

Team cố ý tạo trong repo/lab được phép:

- Một missing SARIF file.
- Một wrong image digest.
- Một login response 200 HTML.
- Một fixture `ORDER-A` không tồn tại.
- Một confirmed critical regression test case.

Kết quả:

| Lỗi giả lập | Expected result | Observed cần ghi |
| --- | --- | --- |
| Missing SARIF | INCOMPLETE | Gate không pass khi thiếu bằng chứng |
| Wrong image digest | INCOMPLETE/BLOCK | Gate không kiểm nhầm build |
| HTML login | INCOMPLETE | Auth canary kiểm schema |
| Missing fixture | INCOMPLETE | No false authz PASS |
| Critical regression | BLOCK | Có reviewer/exception workflow |

Không cần tạo lỗ hổng trên production để chứng minh gate. Fixtures và source vulnerable patterns nếu sử dụng phải đặt **trong lab cô lập, kiểm soát được và có cleanup**.

### 18.7. Tuần 8: quyết định có điều kiện

Nếu scorecard đạt đa số targets nhưng hai DAST cases chưa đánh giá là **optional thấp rủi ro**, owners có thể xem xét **GO có giới hạn** kèm backlog, deadline và monitoring. Nếu hai cases là **critical authorization routes**, hard gate yêu cầu phải đạt trước release; kết quả **REVISE/INCOMPLETE**, không được dùng 28/30 làm lý do bỏ kiểm tra quan trọng.

Kết luận cần ghi **những gì đã chứng minh, chưa chứng minh và các assumptions**. Một thí điểm chất lượng không yêu cầu mọi chuyện đều suôn sẻ; nó yêu cầu **dữ liệu đủ tốt để quyết định bước tiếp theo**.

## 19. Các anti-pattern làm pilot trông thành công giả

### 19.1. Chọn ứng dụng “dễ xanh nhất”

**Dấu hiệu:** service không có authenticated routes/database, CI rất đơn giản, chỉ chọn vì report sạch. **Vấn đề:** không kiểm chứng được những năng lực quan trọng sẽ dùng cho ứng dụng nghiệp vụ. **Khắc phục:** đặt đại diện theo threat model là một tiêu chí lựa chọn công khai và kiểm sample flows trước.

### 19.2. Chọn ứng dụng “đáng sợ nhất”

**Dấu hiệu:** payment production-only, thiếu synthetic data và rollback, nhưng vẫn yêu cầu active scan. **Vấn đề:** không có permission và safe test boundary. **Khắc phục:** tách giai đoạn source/architecture review, đầu tư staging sandbox rồi mới đưa ứng dụng đó vào DAST pilot.

### 19.3. Dùng raw alert count làm kết quả chính

**Dấu hiệu:** goal “giảm Semgrep findings 50%” mà không có labeled corpus. **Vấn đề:** dễ đạt bằng exclude/suppression, tăng false negatives. **Khắc phục:** báo TP/FP/FN/TN trên corpus, source coverage, triage effort và verified fixes.

### 19.4. Không cố định test scope và mẫu số

**Dấu hiệu:** tháng này đo trên 10 endpoints, tháng sau chỉ còn 5 endpoints nhưng ghi coverage tăng. **Vấn đề:** selection/denominator drift. **Khắc phục:** version hóa target matrix, ghi cases thêm/bớt và chỉ so paired scope hoặc công bố scope change.

### 19.5. Chạy ZAP với session không hợp lệ

**Dấu hiệu:** reports có 200 responses nhưng phần lớn là login HTML, 0 alerts. **Vấn đề:** scanner chưa tới business flows. **Khắc phục:** auth+fixture positive canaries, response schema/origin attribution, fail-closed gate và runbook.

### 19.6. CodeQL thiếu modules nhưng được tính pass

**Dấu hiệu:** build success, SARIF rỗng, extraction bỏ module theo cấu hình. **Vấn đề:** missing evidence bị gắn zero findings. **Khắc phục:** expected module manifest, extraction validation và result INCOMPLETE.

### 19.7. Block mọi alert trước khi có triage process

**Dấu hiệu:** developer gặp nhiều false positives, tìm cách disable scanner. **Vấn đề:** adoption và năng lực phát hiện suy yếu. **Khắc phục:** shadow mode, reviewer routing, suppression governance, targeted high-confidence gates và đo developer effort.

### 19.8. Mọi decision do một “hero” nắm

**Dấu hiệu:** chỉ một người biết refresh token, đọc ZAP Context, sửa extractor và approve exceptions. **Vấn đề:** không thể nhân rộng, failure khi người đó vắng. **Khắc phục:** runbook, RACI, rehearsal, maintainer drill và review quyền.

### 19.9. Đóng finding khi PR được merge

**Dấu hiệu:** ticket Done nhưng build fix chưa deploy hoặc WAF chỉ đang chặn reproduction. **Vấn đề:** chưa verified remediation. **Khắc phục:** build digest, deployment proof, regression test theo owner và finding state FIX_PENDING_VERIFICATION.

### 19.10. Đặt thresholds sau khi nhìn kết quả

**Dấu hiệu:** thấy recall 80%, liền sửa target thành 78%; thấy p95 40 phút, sửa budget lên 45. **Vấn đề:** mục tiêu bị biến thành chứng cứ vòng tròn. **Khắc phục:** baseline/targets được ký trước pilot; thay đổi chính sách cần change record, rationales và đánh giá mới.

### 19.11. Bỏ failed runs khỏi dashboard

**Dấu hiệu:** “20/20 scans đạt” nhưng đã lọc mất 10 runs timeout và 5 runs thiếu fixture. **Vấn đề:** valid-run ratio bị tăng giả. **Khắc phục:** mẫu số là **scheduled required runs**, phân loại tất cả outcomes.

### 19.12. Tuyên bố đã “phủ toàn công ty”

**Dấu hiệu:** một Java service pilot PASS rồi áp same rules/querypacks/DAST plan cho Node, Go, desktop và worker không có HTTP. **Vấn đề:** detector support và test unit khác. **Khắc phục:** rollout theo lớp ứng dụng, kiểm hard gates mỗi service, hiệu chỉnh per-stack và đánh giá NOT_APPLICABLE có căn cứ.

## 20. Bài tập lựa chọn và nghiệm thu pilot có đáp án

Mọi bài đều dùng **ứng viên, số liệu và tên nhóm giả định**. Hãy giải thích không chỉ kết quả cuối mà còn **nguồn bằng chứng, hard gates và những điều chưa được phép kết luận**. Các câu hỏi không yêu cầu scan host thật hoặc tạo lỗ hổng trên hệ thống vận hành.

### Bài 1 — Ứng viên đạt 92 điểm nhưng không có staging

Một hệ thống thanh toán được 92/100 theo rubric, có sponsor mạnh và đội security sẵn sàng. Tuy nhiên, chỉ có production với giao dịch thật và chưa có approved active-scan scope.

**Đáp án:** **NO-GO cho end-to-end active DAST pilot** dù điểm rất cao. Hard gates về quyền, staging và dữ liệu không được bù bằng trọng số. Có thể bắt đầu source review/SAST theo quyền, đầu tư isolated staging và synthetic data, rồi đánh giá lại. Không tự chọn production origin hoặc dùng thanh toán thật để hoàn thành KPI.

### Bài 2 — Chọn A hay B?

Catalog API A đạt 91/100 nhưng độ đại diện cho authenticated API là 3/5. Orders API B đạt 85/100, độ đại diện 5/5, mọi hard gates PASS. Charter đã đặt độ đại diện tối thiểu 4/5.

**Đáp án:** chọn **B** cho mục tiêu authenticated SAST/DAST và object authorization. A không đạt điều kiện đại diện đã chốt. Nếu mục tiêu ban đầu chỉ là thí điểm PR SAST đơn giản, A có thể hợp lý ở **một giai đoạn khác**; không đổi mục tiêu sau khi tính điểm.

### Bài 3 — Tự tính điểm ứng viên

Một ứng viên có điểm 0–5 theo các trọng số 15, 15, 20, 15, 15, 10, 10 là `4, 5, 3, 4, 5, 4, 3`. Tính điểm tổng.

**Đáp án:**

```text
15*(4/5) = 12
15*(5/5) = 15
20*(3/5) = 12
15*(4/5) = 12
15*(5/5) = 15
10*(4/5) = 8
10*(3/5) = 6
TOTAL = 80/100
```

Điểm 80 chỉ xếp hạng readiness. Vẫn phải kiểm mọi **hard gates** và điều kiện đại diện theo charter.

### Bài 4 — Coverage 27/30 có nghĩa gì?

ZAP đã kiểm tra hợp lệ 27/30 planned security cases. Ba cases còn lại bị WAF block. Một stakeholder nói “đã chứng minh 90% ứng dụng an toàn”.

**Đáp án:** valid case coverage = 27/30 = **90% kế hoạch**, **không phải 90% ứng dụng an toàn**. Ba cases bị block là NOT_EVALUATED; nếu critical, có thể làm release gate INCOMPLETE dù KPI cải tiến 90% đã đạt.

### Bài 5 — Phân biệt số request và case coverage

ZAP gửi 4.000 HTTP requests, thu 0 high alerts. Target matrix có 40 cases, chỉ 12 được xác minh origin-reached, đúng auth/fixture và đã chạy checks.

**Đáp án:** valid evaluated coverage = 12/40 = **30%**. Report “0 high” chỉ phản ánh phần thực sự đánh giá theo detector coverage; 28 cases chưa có kết luận. Không lấy 4.000 làm mẫu số, không trao PASS cho full scope.

### Bài 6 — Tỷ lệ run hợp lệ

Trong 20 scheduled DAST runs, 17 hợp lệ, 2 thiếu test fixture và 1 tool timeout. Team chỉ tính 17/17 runs “thành công”.

**Đáp án:** valid-run rate = 17/20 = **85%**; chưa đạt target K2 18/20. Hai fixture failures và một timeout vẫn trong mẫu số; ghi reason codes để điều tra, không lọc đi.

### Bài 7 — Dữ liệu không đủ 20 runs

Trong tám tuần, nhóm chỉ thực hiện 13 scheduled runs, 12 run hợp lệ. Target ban đầu yêu cầu ≥18/20 trong một cửa sổ 20 runs.

**Đáp án:** báo observed **12/13 ≈ 92,31%**, nhưng **chưa đánh giá được target 18/20 đúng như định nghĩa**; không tự điền bảy runs giả. Đề xuất kéo dài cửa sổ hoặc đổi chính sách có change record và owner approval, nêu rõ uncertainty.

### Bài 8 — SAST confusion matrix

Trên 10 positives và 20 negatives đã được xác minh, một rulepack có TP=9, FN=1, FP=3, TN=17. Tính precision, recall và FPR.

**Đáp án:** precision = 9/(9+3)=**75%**; recall = 9/(9+1)=**90%**; FPR = 3/(3+17)=**15%**. Một corpus 30 cases còn nhỏ; báo counts, validity và per-critical-case outcome.

### Bài 9 — Không có labels âm

Bộ mẫu có 12 positive cases, scanner phát hiện 10. Team tuyên bố FPR 0% vì không thấy false positive.

**Đáp án:** recall = 10/12 ≈ **83,33%**. FPR **không xác định** vì không có negative cases. Cần hard negatives có nhãn; không mặc định FPR 0 hoặc precision 100%.

### Bài 10 — Cảnh báo giảm sau khi tắt rule

Semgrep giảm từ 80 alerts xuống 15 sau khi exclude thư mục `auth/`. KPI “giảm alerts” đạt.

**Đáp án:** đây có thể là **mất source coverage và tăng FN**, không phải cải thiện. Kiểm exclusions, file manifest và required critical cases; đưa result INCOMPLETE nếu thiếu module bắt buộc, chạy lại đúng source/ruleset. Không dùng số alerts làm KPI chất lượng một mình.

### Bài 11 — CodeQL có report nhưng thiếu module

CodeQL sinh SARIF rỗng, process exit 0, nhưng database không chứa một trong bốn required Java modules. Người review muốn tính TN cho các cases ở module bị thiếu.

**Đáp án:** **EXTRACTION_INCOMPLETE**, không được tính các cases đó là TN/FN của detector vì **NOT_EVALUATED**. Sửa build/extraction và xác minh module manifest, sau đó chạy lại. Missing source evidence không thể được biến thành bảo đảm an toàn.

### Bài 12 — ZAP trả 200 HTML login

Alice test account gọi `GET /api/orders/ORDER-A` qua ZAP, nhận HTTP 200 nhưng Content-Type là HTML, title “Sign in”; tài khoản Bob cũng vậy.

**Đáp án:** **AUTH_CONTEXT_INVALID/INCOMPLETE**. Chưa có positive business oracle; kiểm session, redirect chain, role/tenant, WAF/SSO và fixture. Không ghi DAST check PASS hoặc application security “zero findings”.

### Bài 13 — Median triage giảm do chọn case dễ

Baseline đo 40 cases ở mọi severity. Pilot chỉ review 8 alerts dễ nhất rồi báo median triage time giảm từ 5 ngày xuống 1 ngày.

**Đáp án:** có **selection bias**, không so được hai nhóm. Ghi review sample method, unresolved queue, per-severity/root-cause mix. Đo trên cohort tương đương hoặc dùng stratified sampling đã xác định trước; không gọi KPI đạt từ mẫu dễ.

### Bài 14 — Ticket đã đóng, chưa retest

Developer merge patch cho một confirmed BOLA, issue được chuyển “Done”. Build fix chưa deploy staging, ZAP vẫn thấy WAF challenge.

**Đáp án:** **FIX_PENDING_VERIFICATION**. Không tính verified fix; cần build artifact identity, deploy đúng digest, canary Alice/Bob và regression authorized checks trong môi trường hợp lệ. Một lệnh merge không chứng minh đã sửa vulnerability.

### Bài 15 — False positive hay accepted risk?

Một finding thật đã được chứng minh, business owner duyệt tạm thời không sửa vì có compensating control và ngày hết hạn. Team đổi trạng thái thành false positive để giảm FP count.

**Đáp án:** sai phân loại. Đây là **accepted risk** theo approval, không phải FP. Giữ finding/root cause, approver, scope, expiry, compensating controls và review date. Không đổi ground truth hoặc precision để cải thiện KPI.

### Bài 16 — SAST tốt hơn, CI chậm quá budget

Rulepack mới tăng recall 70→90%, không có critical FN, nhưng PR p95 từ 22 lên 38 phút so với budget 30 phút.

**Đáp án:** detection KPI cải thiện, **operational K8 chưa đạt**. Chọn REVISE: tối ưu caching/build mode, tách targeted PR vs scheduled deep scans, xử lý duplicate rules, đo lại trên cùng corpus. Không tự tắt required critical rules hoặc nâng target sau khi nhìn kết quả.

### Bài 17 — Ba run liên tiếp có đủ không?

K1 yêu cầu ≥27/30 valid DAST cases **trên ít nhất ba run liên tiếp**. Ba lần mới nhất lần lượt là 28, 26, 29; tất cả đúng build.

**Đáp án:** **chưa đạt K1** vì run thứ hai chỉ 26/30. Cần điều tra missing cases, rerun theo policy và đạt ba run liên tiếp đáp ứng ngưỡng. Không lấy trung bình (28+26+29)/3≈27,67 rồi nói đã đạt tiêu chí **mỗi run**.

### Bài 18 — App owner muốn block mọi high alert

Trong tuần SAST shadow đầu tiên, 50 alerts được phát, 30 chưa review. App owner muốn block mọi PR có severity HIGH ngay hôm sau.

**Đáp án:** cần cân nhắc **triage maturity** và khả năng báo sai. Có thể enforce **scanner validity, confirmed critical regressions và high-confidence policies** trước; tiếp tục đo FP/triage backlog, điều chỉnh rules/exception workflow theo owner. Một raw severity HIGH không luôn là confirmed vulnerability, nhưng cũng không được bỏ qua những finding thật nghiêm trọng.

### Bài 19 — Mở rộng từ Java API sang worker không có HTTP

Pilot Java/Spring REST đạt yêu cầu. Đội muốn copy nguyên ZAP authenticated HTTP plan sang batch worker chỉ nhận queue messages.

**Đáp án:** **không đại diện trực tiếp**. SAST source/data-flow vẫn có thể phù hợp nếu tool hỗ trợ stack; nhưng HTTP DAST có thể **NOT_APPLICABLE** theo kiến trúc, thay bằng queue/message integration security tests và runtime controls có oracle. Chọn scope/corpus/KPI riêng cho worker; không ghi “ZAP PASS = 0 alerts” nếu không có HTTP ingress.

### Bài 20 — Xây pilot charter và quyết định cuối

Chọn một service lab/staging bạn được quyền quản lý. Hoàn thành biểu mẫu:

```text
Service / stack / repository / app owner:
Business importance and security hypotheses:
Approved scope, environment and test accounts:
Synthetic fixtures, roles/tenants and cleanup ownership:
Build provenance, source commit and deployed artifact:
Hard gates PASS/FAIL/UNKNOWN with evidence:
Seven readiness scores and weighted total:
Required representativeness threshold and rationale:
Semgrep rulepack and source-file validity:
CodeQL extraction/query-pack validity:
ZAP target matrix and auth/fixture/origin canaries:
Baseline period, sample sizes and unknown outcomes:
3 primary KPIs with numerator, denominator and targets:
2 operational KPIs and 2 hard guardrails:
Triage, remediation, retest and exception owners:
CI/CD lanes, gate statuses, rollback and runbook:
Weeks 2/4/6/8 checkpoints and evidence refs:
Final GO/REVISE/PAUSE/STOP decision with rationale:
Next application archetype and revalidation requirements:
```

**Tiêu chí đạt:** một reviewer khác nhìn vào charter có thể **tính lại điểm sẵn sàng, xác minh các KPI từ raw evidence, thấy những gaps không đạt preflight, kiểm tra scope an toàn và hiểu vì sao quyết định được đưa ra**. Không cần triển khai trên production hay đưa dữ liệu thật vào scanner để làm bài.

## 21. Workshop nhóm: chốt ứng viên và ký tiêu chí nghiệm thu

### 21.1. Agenda 90 phút tham khảo

| Phần | Thời lượng | Vai trò dẫn dắt | Kết quả |
| --- | ---: | --- | --- |
| Mục tiêu business và threat model | 15 phút | Sponsor + security | Ba giả thuyết pilot trọng tâm |
| Hard-gate review | 20 phút | Platform + data + app owner | PASS/FAIL/UNKNOWN kèm evidence |
| Weighted candidate scoring | 15 phút | Engineering lead | So sánh đã áp rubric |
| Baseline và metric dictionary | 20 phút | Security + CI analyst | K1–K10, denominator và owner |
| Safety/CI rollout and decision | 15 phút | Release/CI owner | Timeline, stop/rollback |
| Commit actions | 5 phút | Accountable sponsor | Task, owner, deadline |

Thời lượng chỉ gợi ý. Với hệ thống nhiều bên thứ ba hoặc dữ liệu nhạy cảm, việc review quyền có thể cần họp riêng; **không cắt bớt approval để khớp 90 phút**.

### 21.2. Câu hỏi cần hỏi khi owner nói “ứng dụng sẵn sàng”

- Commit nào, CI build nào và artifact digest nào sẽ được quét?
- Staging có chạy đúng **artifact** ấy hay dùng một bản cấu hình khác?
- Có test accounts hợp lệ và synthetic data cho protected APIs không?
- Positive control nào chứng minh route đi qua auth/WAF tới business handler?
- Những routes nào có thể tạo side effects? Ai reset được?
- Security rules/query packs có hỗ trợ stack/versions thực không?
- Scanner fail/timeout sẽ được gate xử lý thế nào?
- Có bao nhiêu reviewer hours mỗi tuần và ai trả lời findings?
- Nếu pilot phát hiện critical vulnerability thật thì release decision do ai?
- Mở rộng ra service khác cần kiểm lại hard gates nào?

Nếu câu trả lời chỉ là “chắc có”, ghi **UNKNOWN** và owner phải cung cấp evidence trước checkpoint tương ứng.

### 21.3. Biên bản đồng thuận chống metric gaming

Một buổi kickoff nên thống nhất:

1. Rubric và hard gates được **khóa phiên bản** khi chọn ứng viên.
2. Denominator của KPI dựa trên **approved scope** và không được tự giảm.
3. Failed/invalid/skipped runs vẫn xuất hiện trên dashboard.
4. Nhãn TP/FP/FN do reviewer/validated corpus, không phải người muốn KPI đẹp tự sửa.
5. Một finding được “fixed” khi có code/deployment/regression evidence.
6. Exception có owner, thẩm quyền và hạn; không gọi accepted risk là FP.
7. Những gì ngoài scope được báo riêng, không biến thành NOT_APPLICABLE tùy tiện.
8. Thay đổi mục tiêu phải có lý do, ngày hiệu lực và thẩm quyền duyệt.

Một agreement rõ ràng tiết kiệm nhiều công tranh luận sau khi dashboard bắt đầu hiện những số không thuận lợi.

### 21.4. Đầu ra một buổi kickoff đáng kiểm toán

```text
Pilot charter: reviewed + versioned
Candidate list: with hard-gate evidence
Selected application and selection rationale
Threat model & critical regression cases
Baseline plan with sampling window
Metric dictionary with targets, denominator and owner
CI/DAST permission, safety and rollback references
Milestones, owner assignments and risks
Next checkpoint date and acceptance evidence
```

Không cần đính raw secrets/logs vào bản ghi buổi họp. Thay bằng restricted references theo quyền.

## 22. Checklist thí điểm trước, trong và sau khi triển khai

### A. Chọn ứng dụng có chủ đích

- [ ] Đã xác định câu hỏi muốn học từ pilot, không chỉ “cài scanner”?
- [ ] Có ít nhất hai ứng viên để xem đánh đổi?
- [ ] Đã kiểm hard gates trước khi tính điểm?
- [ ] Có app/security/platform owners và sponsor thực?
- [ ] Scope source/host/method/role/data được duyệt bằng cơ chế tin cậy?
- [ ] Không thí điểm active DAST trên production-only mà thiếu quyền/môi trường?
- [ ] Ứng dụng có CI build có thể tái lập và artifact identity?
- [ ] Có staging/lab phù hợp và rollback?
- [ ] Có synthetic fixtures và test identities/roles/tenants cần thiết?
- [ ] Có WAF/gateway/identity owners và telemetry để điều tra?
- [ ] Rubric có trọng số, thang điểm và evidence công khai?
- [ ] Độ đại diện cho weakness/workflow mục tiêu đã được kiểm tra?
- [ ] Không chọn ứng dụng quá dễ chỉ để tạo dashboard xanh?
- [ ] Không chọn ứng dụng quá rủi ro khi chưa có sandbox?
- [ ] Ứng viên bị loại có kế hoạch cải thiện prereqs khi cần?

### B. Pilot charter và baseline

- [ ] Đã ghi pilot ID, service, owner, threat model và mục tiêu SMART?
- [ ] Có scope **trong/ngoài** rõ ràng?
- [ ] Có source revision/build digest và CI workflow reference?
- [ ] Baseline period, số runs, số cases và sampling method được ghi?
- [ ] Failed/skipped/timeout/invalid runs không bị xóa khỏi mẫu số?
- [ ] Baseline thiếu được ghi NOT_ESTABLISHED, không tự làm tròn về 0?
- [ ] Có planned target matrix cho SAST/DAST?
- [ ] Metrics có tử số/mẫu số/đơn vị/nguồn/owner?
- [ ] Có targets trước khi chạy experiment?
- [ ] Có hard guardrails và critical no-regression checks?
- [ ] Có ngày checkpoint, lịch review và decision owners?
- [ ] Có chi phí/triage/retest capacity được phân bổ?
- [ ] Có lịch sử version của corpus/scan plan/rules?

### C. SAST Semgrep/CodeQL

- [ ] Semgrep engine/version và rulepack digest được ghi?
- [ ] Rules load và expected source files được parse?
- [ ] Parse errors, skipped files, exclude/suppressions được review?
- [ ] CodeQL database đúng source commit và language/build mode?
- [ ] Extraction bao phủ expected modules/source roots?
- [ ] Query pack và SARIF/raw results có provenance?
- [ ] CodeQL/Semgrep tool error không biến thành 0 findings?
- [ ] Có positive và hard-negative regression corpus phù hợp?
- [ ] TP/FP/FN/TN theo case và matching policy thống nhất?
- [ ] Raw alerts, duplicates, unresolved và accepted risks được tách?
- [ ] Critical new false negatives được xem riêng khỏi aggregate F1?
- [ ] Reviewer có thể tái hiện và phân loại findings bằng evidence?

### D. DAST ZAP và runtime validity

- [ ] Staging đúng expected và observed artifact digest?
- [ ] App/gateway/database health đạt trước và sau scan?
- [ ] Test fixture được seed/commit/read-after-write có oracle?
- [ ] Auth canary kiểm đúng subject, role, tenant và JSON schema?
- [ ] Có positive own-object control trước negative authorization?
- [ ] Scope/ZAP Context/method/scan type được giới hạn?
- [ ] Có rate/concurrency/time budget và stop policy?
- [ ] Passive và active scan roles được tách?
- [ ] WAF/SSO/login challenge được phát hiện, không chấm 200 HTML là PASS?
- [ ] Planned vs attempted vs valid/security-evaluated cases được đo?
- [ ] Có phân loại EDGE_BLOCKED, AUTH_INVALID, FIXTURE_INVALID, NOT_TESTED?
- [ ] Không gọi imported OpenAPI operations là tất cả đã tested?
- [ ] Request/response có restricted evidence và sanitized summary?
- [ ] State-changing tests chỉ dùng fixtures có khả năng cleanup?
- [ ] Khi scan partial, findings hợp lệ vẫn được giữ/triage?
- [ ] Không mở rộng traffic ra IdP/CDN/host ngoài quyền?

### E. CI/CD quality gate và bảo vệ dữ liệu

- [ ] Jobs có input/output contracts và run provenance?
- [ ] Gate nhận cả required jobs FAILED/SKIPPED/CANCELLED/TIMEOUT?
- [ ] Invalid scanner/config/report tạo INCOMPLETE, không tự PASS?
- [ ] Source/artifact/deployment mismatch được chặn?
- [ ] Missing mandatory critical case không bị che bởi 90% coverage chung?
- [ ] Confirmed critical risk không bị raw “0 alerts” ghi đè?
- [ ] Policy exceptions có owner/approver/expiry và evidence?
- [ ] Untrusted PR không thể tự sửa scope, approvals hoặc gates?
- [ ] PR secrets/credentials không có quyền production không cần thiết?
- [ ] Raw reports/logs được xử lý để tránh lộ tokens/PII?
- [ ] Có rollback, cancellation handler, TTL cleanup và orphan owner?
- [ ] CI p95/cost và test flakiness được quan sát?
- [ ] Có fault-injection tests cho missing report/auth/fixture/build/critical finding?

### F. Kết quả pilot và mở rộng

- [ ] Scorecard có baseline, target, observed, n, evidence ref và status?
- [ ] Không gọi alert count giảm là cải thiện chất lượng tự động?
- [ ] Precision/recall được đo trên validated corpus đúng scope?
- [ ] Time-to-actionable và verified-fix có timestamps/definitions nhất quán?
- [ ] Có đo reviewer workload, developer effort và duplicate overhead?
- [ ] Có thống kê valid-run ratio trên scheduled runs?
- [ ] Có per-weakness/framework/role/critical coverage khi cần?
- [ ] Unknown, invalid và not-applicable được công bố riêng?
- [ ] Maintainers khác có thể thực hiện runbook và triage độc lập?
- [ ] Outstanding findings/accepted risks có owner và kế hoạch?
- [ ] Quyết định GO/REVISE/PAUSE/STOP được ký theo thẩm quyền?
- [ ] Nếu GO, có criteria và rollback cho service tiếp theo?
- [ ] Không suy một pilot PASS đồng nghĩa toàn tổ chức an toàn?
- [ ] Có lưu lessons learned và cập nhật chuẩn onboarding?

## 23. Kết luận

**Chọn ứng dụng thí điểm cùng tiêu chí thành công đo được** là bước quyết định chất lượng của một chương trình DevSecOps mới. Chọn hệ thống lớn nhất nhưng chưa có quyền, sandbox và test identities có thể tạo rủi ro; chọn website dễ xanh nhất lại không cho biết tổ chức có thể kiểm thử ứng dụng nghiệp vụ thực hay không. Cách làm phù hợp là **kiểm hard gates trước, chấm readiness/representativeness bằng rubric minh bạch sau**, rồi ghi rõ lý do chọn và những ứng viên chưa đủ điều kiện.

Một pilot tốt không dừng ở việc Semgrep, CodeQL và OWASP ZAP tạo reports. Nó xác minh **đúng source, build và rules/querypacks; đúng staging, roles/fixtures và routes; đúng data/evidence contracts; findings được review, sửa và retest trên bản build thực**. Thiếu những điều kiện ấy, “0 alerts” hoặc “job xanh” chỉ là tín hiệu vận hành hẹp, không phải bằng chứng ứng dụng an toàn.

Tiêu chí thành công nên có **baseline, target, thời gian, n, mẫu số, nguồn dữ liệu và owner**. Hãy đo đồng thời **validity/coverage, chất lượng phát hiện, thời gian triage/remediation, developer adoption và chi phí CI/CD**, kèm hard guardrails về scope, dữ liệu và critical regressions. Không cho target 90% DAST coverage che 10% còn lại nếu đó là các route quan trọng; không giảm false positives bằng cách tắt những rules đang phát hiện điểm yếu thật.

Sau một lộ trình tăng dần **observe → calibrate → enforce → evaluate**, nhóm cần đưa ra quyết định **GO, REVISE, PAUSE hoặc STOP** bằng evidence, không bằng cảm giác. Nếu pilot chưa đạt nhưng đã chỉ ra CodeQL thiếu module, ZAP bị WAF chặn hoặc auth/fixture chưa hợp lệ, đó vẫn là dữ liệu quan trọng để sửa quy trình. Chỉ nhân rộng khi **con người, công cụ và quality gate** có thể hoạt động đáng tin, có người chịu trách nhiệm và có rollback.

Thông điệp cốt lõi của bài: **thí điểm thành công không phải là thí điểm có nhiều dấu tích xanh, mà là thí điểm tạo được bằng chứng đủ chất lượng để quyết định cách triển khai bảo mật tiếp theo**.
