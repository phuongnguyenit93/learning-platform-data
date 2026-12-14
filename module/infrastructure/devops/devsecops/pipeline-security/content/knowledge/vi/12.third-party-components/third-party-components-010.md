# Thử nghiệm cập nhật ở phạm vi giới hạn trước khi dùng rộng rãi

Trong `DEVSECOPS_PIPELINE_SECURITY`, một bản cập nhật của action, plugin, thư viện, scanner, compiler, builder image hoặc reusable workflow có thể thay đổi cách pipeline xử lý mã, dependency, secret và artifact. Dù bản phát hành mới sửa lỗi bảo mật hoặc cải thiện hiệu năng, thay đổi đó vẫn có thể gây lỗi tương thích, thêm quyền, đổi endpoint, làm sai kết quả scan hoặc tác động tới artifact. Vì vậy, cần thử nghiệm bản cập nhật trong phạm vi giới hạn trước khi áp dụng cho toàn bộ repository, runner pool và môi trường phát hành.

Thử nghiệm có kiểm soát (staged rollout/canary rollout) đưa phiên bản mới vào một nhóm nhỏ, đo lường hành vi và chỉ mở rộng khi các điều kiện đã định trước được đáp ứng. Quy trình này cần giữ được khả năng quay lui, xác định rõ phiên bản ở từng nhóm và ngăn phiên bản chưa được chấp nhận đi vào job có quyền publish hoặc deploy. Việc thử nghiệm không thay thế review nguồn phát hành, xác minh digest, phân tích dependency hay security gate; nó bổ sung bằng chứng về cách thành phần hoạt động trong điều kiện thực tế của pipeline.

## 1. Vì sao cần thử nghiệm trong phạm vi giới hạn

Một thành phần bên thứ ba có thể được dùng bởi hàng trăm workflow hoặc runner. Nếu cập nhật đồng loạt, một lỗi trong phiên bản mới có thể làm hỏng nhiều build, làm chậm release, tạo kết quả scan sai hoặc mở rộng quyền trên toàn hệ thống trước khi nhóm vận hành nhận ra.

Thử nghiệm theo từng giai đoạn giúp:

- Phát hiện lỗi tương thích với runtime, runner image, workflow schema hoặc dependency trước khi ảnh hưởng diện rộng.
- Đo hiệu năng, tỷ lệ lỗi, thời gian job, mức tiêu thụ tài nguyên và độ ổn định trong tải đại diện.
- Quan sát thay đổi về network egress, process, filesystem, quyền token và hành vi truy cập secret.
- So sánh kết quả scan, test, build và artifact giữa phiên bản cũ với phiên bản mới.
- Giới hạn phạm vi ảnh hưởng nếu package, action hoặc image mới có lỗi hay bị compromise.
- Kiểm chứng quy trình rollback và khả năng quay lại phiên bản đã phê duyệt.
- Thu thập bằng chứng để quyết định mở rộng, giữ thử nghiệm hoặc từ chối cập nhật.

Một bản cập nhật chạy thành công trên một job mẫu không chứng minh nó phù hợp với mọi workflow. Cần chọn nhóm thử nghiệm đại diện cho cách sử dụng thực tế và mở rộng theo các tiêu chí có thể đo lường.

## 2. Phân loại cập nhật và xác định mức rủi ro

Trước khi chọn phạm vi thử nghiệm, xác định thành phần thay đổi, nơi nó chạy và quyền mà nó nhận. Cùng một action có thể có rủi ro thấp khi chạy trong job đọc mã, nhưng rủi ro cao khi job đó có token ghi registry hoặc quyền deploy.

| Nhóm thành phần | Rủi ro cần đánh giá | Nhóm thử nghiệm ban đầu phù hợp |
|---|---|---|
| Thư viện ứng dụng | API, hành vi runtime, dependency bắc cầu, hiệu năng và lỗ hổng | Test suite riêng, nhánh thử nghiệm hoặc một dịch vụ ít rủi ro. |
| CI action/plugin | Quyền token, secret access, file/process/network behavior và output contract | Workflow sandbox với quyền tối thiểu, không có secret phát hành. |
| Reusable workflow/template | Job graph, trigger, permission, runner selection và gate | Repository thử nghiệm hoặc một nhóm workflow có owner tham gia. |
| Scanner/security tool | Coverage, rule set, false positive/negative, format report và exit code | Bộ dự án đại diện có baseline finding đã biết. |
| Compiler/build tool | Tính tương thích, reproducibility, artifact output và resource usage | Build matrix nhỏ, không có quyền publish. |
| Container/builder image | OS package, entrypoint, user, capability, network và agent compatibility | Runner pool canary riêng, không dùng chung với job đặc quyền. |
| Package manager/plugin | Dependency resolution, lifecycle script, lockfile và nguồn tải | Job cài đặt trong sandbox, registry/mirror được quản lý. |

Có thể xếp mức rủi ro theo các yếu tố: mức đặc quyền, phạm vi sử dụng, độ nhạy cảm của dữ liệu, mức thay đổi so với phiên bản cũ, độ tin cậy của publisher, lịch sử sự cố và khả năng rollback. Thành phần có quyền đọc secret, ký artifact, ghi registry hoặc truy cập production cần thử nghiệm nghiêm ngặt hơn và có phê duyệt độc lập.

## 3. Xác định phiên bản ứng viên trước khi thử nghiệm

Thử nghiệm chỉ có giá trị nếu mọi job trong nhóm canary dùng đúng cùng một phiên bản đã được review. Không dùng tag trôi nổi như `latest`, `stable` hoặc một nhánh chưa khóa làm định danh ứng viên.

Ghi nhận tối thiểu:

- Tên thành phần, publisher, repository/registry và hệ sinh thái.
- Phiên bản hiện tại và phiên bản ứng viên.
- Commit SHA, package integrity hash hoặc image digest bất biến.
- Release note, security advisory và lý do nâng cấp.
- Dependency graph/SBOM và thay đổi so với bản đang dùng.
- Workflow, repository, runner pool và môi trường sẽ tham gia thử nghiệm.
- Quyền, secret, network endpoint và tài nguyên mà thành phần có thể truy cập.
- Phiên bản trước đã được xác minh để có thể quay lui.

Với action hoặc reusable workflow, ưu tiên tham chiếu commit SHA đầy đủ theo policy của nền tảng. Với container image, dùng digest. Với package, cập nhật lockfile và integrity metadata. Nếu thành phần mới không có định danh bất biến hoặc nguồn phát hành không thể xác minh, không đưa nó vào canary có quyền cao.

### Tách cập nhật khỏi thay đổi không liên quan

Pull request nâng cấp nên thay đổi dependency/configuration cần thiết và các test liên quan. Tránh gộp nâng cấp nhiều thành phần độc lập, refactor lớn và thay đổi logic ứng dụng vào cùng một lần rollout. Khi có lỗi, thay đổi nhỏ giúp xác định nguyên nhân và rollback chính xác hơn.

Nếu phải nâng cấp nhiều thành phần phụ thuộc nhau, ghi rõ quan hệ và thử nghiệm như một bộ phiên bản được khóa. Không để resolver tự chọn phiên bản mới trong mỗi lần chạy canary.

## 4. Chuẩn bị trước khi mở canary

Trước khi cho phiên bản ứng viên chạy trong CI, cần hoàn tất kiểm tra tĩnh và chuẩn bị phương án vận hành.

### Kiểm tra nguồn và nội dung

- Xác minh publisher, repository, tag/commit, digest và chữ ký/provenance theo policy.
- Đọc release note, changelog và security advisory.
- Review source diff, install script, entrypoint, dependency mới và thay đổi permission.
- So sánh SBOM hoặc dependency graph trước/sau.
- Kiểm tra thay đổi endpoint, telemetry, process, file access và hành vi xử lý input.
- Xác định API/output/schema có thay đổi không tương thích hay không.

### Chuẩn bị thử nghiệm

- Chọn runner hoặc workflow có thể cô lập và không có credential production.
- Tạo baseline từ phiên bản cũ: tỷ lệ thành công, thời gian chạy, finding, artifact digest và tài nguyên.
- Xác định tiêu chí PASS/FAIL, cửa sổ quan sát, số lượng mẫu và người chịu trách nhiệm.
- Chuẩn bị test dữ liệu giả và các tình huống âm tính.
- Ghim phiên bản cũ để rollback và bảo đảm artifact/metadata của bản cũ vẫn có thể truy xuất.
- Kiểm tra rollback có tương thích với lockfile, cache, schema và output do phiên bản mới tạo ra.
- Thông báo cho owner của workflow/repository sẽ tham gia canary.

Không dùng runner production hoặc job có quyền cao để “thử xem có chạy được không” trước khi đánh giá nguồn và quyền. Canary là một phần của quy trình kiểm soát, không phải cách thay thế bước review.

## 5. Các giai đoạn rollout

Một mô hình thường dùng gồm sandbox, canary nội bộ, nhóm đại diện, mở rộng theo đợt và áp dụng rộng rãi. Có thể thay đổi số giai đoạn theo mức rủi ro, nhưng cần có cổng quyết định rõ giữa các giai đoạn.

| Giai đoạn | Phạm vi | Mục tiêu | Điều kiện chuyển tiếp |
|---|---|---|---|
| 0. Sandbox | Môi trường thử nghiệm riêng, dữ liệu giả, quyền tối thiểu | Xác minh cài đặt, API, process/network behavior và test cơ bản | Không có lỗi nghiêm trọng; nguồn và digest đã xác minh. |
| 1. Canary nội bộ | Một runner pool hoặc một vài workflow do nhóm sở hữu | Quan sát hành vi trên workload thực nhưng phạm vi nhỏ | Chỉ số chức năng, bảo mật và vận hành đạt ngưỡng. |
| 2. Nhóm đại diện | Một tập repository/job đại diện cho các cách sử dụng | Kiểm tra tương thích, tải, loại runner và dependency đa dạng | Không có regression vượt ngưỡng; owner xác nhận. |
| 3. Mở rộng theo đợt | Tăng dần số pool/repository theo batch | Kiểm tra khả năng mở rộng và phát hiện vấn đề theo nhóm | Mỗi batch đạt gate; có thể dừng mà không ảnh hưởng nhóm chưa nâng cấp. |
| 4. Áp dụng rộng rãi | Các nhóm còn lại theo kế hoạch | Chuẩn hóa phiên bản và loại bỏ phiên bản cũ theo lịch | Có bằng chứng rollout, rollback window và owner chấp thuận. |

Không cần đưa phiên bản mới vào production chỉ để hoàn tất rollout. Với scanner hoặc công cụ chỉ ảnh hưởng CI, có thể thử nghiệm rộng hơn trên các repository nhưng vẫn giữ quyền phát hành tách biệt. Với thành phần có quyền ký/deploy, chỉ cấp quyền tương ứng sau khi phiên bản đã qua các giai đoạn và policy yêu cầu.

## 6. Chọn nhóm canary đại diện

Nhóm canary cần đủ nhỏ để giới hạn tác động nhưng đủ đa dạng để phát hiện khác biệt thực tế. Chỉ chọn một repository đơn giản có thể bỏ sót lỗi xảy ra với monorepo, project đa ngôn ngữ hoặc runner khác hệ điều hành.

Nên cân nhắc các chiều:

- Ngôn ngữ/runtime và phiên bản SDK.
- Hệ điều hành, kiến trúc CPU và runner image.
- Kiểu workflow: pull request, push, scheduled, release và reusable workflow.
- Kích thước build, số lượng dependency và thời gian chạy.
- Cách sử dụng thành phần: read-only, build, scan, publish hoặc deploy.
- Mức độ quan trọng của repository và khả năng rollback.
- Loại dữ liệu/secret mà job có thể tiếp cận.

Không đưa toàn bộ nhóm có quyền cao vào canary đầu tiên. Bắt đầu với môi trường cô lập và quyền thấp; chỉ mở rộng tới workflow nhạy cảm sau khi có bằng chứng và phê duyệt phù hợp.

## 7. Định nghĩa tiêu chí thành công trước khi chạy

Không nên quyết định dựa trên cảm giác hoặc một lần chạy thành công. Đặt trước các chỉ số, ngưỡng, cửa sổ quan sát và điều kiện dừng.

| Nhóm tiêu chí | Chỉ số/bằng chứng | Ví dụ điều kiện |
|---|---|---|
| Chức năng | Job success rate, test pass rate, output/schema compatibility | Không giảm dưới ngưỡng baseline đã định; không có test bắt buộc bị bỏ qua. |
| Hiệu năng | Median/p95 duration, CPU/memory, queue time | Không tăng vượt ngân sách hoặc ngưỡng regression được phê duyệt. |
| Ổn định | Crash, timeout, retry, runner restart, flaky test | Không có lỗi nghiêm trọng mới; tỷ lệ retry không tăng bất thường. |
| Bảo mật | CVE, secret access, permission diff, egress, process/file behavior | Không có quyền hoặc endpoint mới ngoài policy; không phát hiện lộ secret. |
| Chất lượng scan | Finding count/severity, rule coverage, report completeness | Kết quả không mất rule bắt buộc; thay đổi finding được giải thích. |
| Artifact | Digest, provenance, SBOM, signature và reproducibility | Artifact được định danh và bằng chứng khớp; không có mismatch. |
| Vận hành | Rollback success, support ticket, owner feedback | Có thể dừng và quay lui trong thời gian mục tiêu. |

Các ngưỡng cụ thể phải dựa trên baseline của tổ chức, mức rủi ro và số lượng mẫu. Không đặt một con số chung cho mọi loại thành phần. Với scanner, ví dụ số finding tăng có thể là cải thiện phát hiện chứ không phải regression; cần phân biệt thay đổi coverage với lỗi report.

### Cửa sổ quan sát và kích thước mẫu

Một lần chạy thành công không đủ để đánh giá một thành phần có hành vi thay đổi theo loại job hoặc tải. Chọn cửa sổ đủ bao phủ loại trigger và workload đại diện. Với job chạy định kỳ, chờ ít nhất một số chu kỳ phù hợp. Với release tool ít được sử dụng, có thể cần test suite chuyên biệt thay vì chờ sự kiện release thật.

Nếu số mẫu quá nhỏ, không kết luận tỷ lệ lỗi thấp chỉ từ việc chưa thấy lỗi. Ghi số lần chạy, loại job, thời gian quan sát và giới hạn của kết quả.

## 8. Theo dõi bảo mật trong giai đoạn thử nghiệm

Canary không chỉ kiểm tra chức năng. Thành phần mới có thể thay đổi cách sử dụng quyền hoặc giao tiếp mạng mà không làm job thất bại.

Theo dõi tối thiểu:

- Permission/scope được yêu cầu và quyền hiệu lực so với phiên bản cũ.
- Secret nào được truy cập, bởi job identity nào và ở thời điểm nào; không ghi secret value.
- Process mới, child process, service, file access và thay đổi runner state.
- DNS query, outbound destination, protocol và lượng dữ liệu truyền.
- Script tải động, binary mới, dependency mới và nguồn phân phối.
- Thay đổi scanner policy, gate status, report format hoặc kết quả bị thiếu.
- Artifact digest, provenance subject, signer identity và SBOM.
- Hành vi khi lỗi, timeout, mất kết nối hoặc thiếu dữ liệu.

Nếu phiên bản mới yêu cầu thêm quyền, secret hoặc endpoint, dừng mở rộng và yêu cầu đánh giá riêng. Không tự cấp quyền rộng hơn để làm canary pass. Một phiên bản chạy được nhờ quyền vượt quá policy không phải là một lần thử nghiệm thành công.

## 9. So sánh với phiên bản hiện tại

Để đánh giá tác động, chạy cùng bộ test hoặc workload tương đương trên phiên bản hiện tại và phiên bản ứng viên. So sánh kết quả trên cùng source commit, runner class, dependency set và tham số khi có thể.

| Thuộc tính | Phiên bản hiện tại | Phiên bản ứng viên | Cách đánh giá |
|---|---|---|---|
| Version/digest | Định danh đã phê duyệt | Định danh ứng viên | Xác minh không dùng tag trôi nổi. |
| Job outcome | Baseline thành công/thất bại | Kết quả canary | Phân loại lỗi mới và lỗi đã tồn tại. |
| Duration/resource | Median/p95 và CPU/memory | Chỉ số cùng loại | So sánh theo workload tương đương. |
| Permissions | Token scope, filesystem/runtime rights | Scope mới | Bất kỳ mở rộng nào cần lý do và phê duyệt. |
| Network | Destination và protocol | Destination mới/thay đổi | Đánh giá endpoint và dữ liệu trao đổi. |
| Findings | Kết quả scanner/test | Kết quả mới | Phân tích coverage, rule và false positive/negative. |
| Artifact | Digest, SBOM, provenance | Digest, SBOM, provenance mới | Xác minh đầu ra và nguồn gốc. |
| Vận hành | Retry, crash, support issue | Chỉ số canary | Dừng nếu vượt ngưỡng đã đặt. |

Nếu output khác nhau, không mặc định đó là lỗi. Có thể thay đổi là có chủ đích, ví dụ scanner phát hiện thêm lỗ hổng hoặc compiler tạo binary khác do tối ưu hóa. Cần xác định nguyên nhân, tác động và tiêu chí chấp nhận trước khi mở rộng.

## 10. Ví dụ rollout theo nhóm runner

Ví dụ dưới đây minh họa nâng cấp scanner trong một runner pool. Tên trường là cấu hình khái niệm, không phải schema chuẩn của một CI provider.

```yaml
component:
  name: approved-security-scanner
  current_version: "5.8.2"
  candidate:
    version: "5.9.0"
    digest: "sha256:<candidate-digest>"
    source: "approved-registry/team/scanner"

rollout:
  stage_0:
    scope: isolated_sandbox
    credentials: none
    checks:
      - signature_and_digest
      - scanner_rule_compatibility
      - report_schema
  stage_1:
    scope: canary_runner_pool
    percentage: small_cohort
    credentials: read_only_test_scope
    checks:
      - job_success_rate
      - duration_regression
      - report_completeness
      - network_and_permission_diff
  stage_2:
    scope: representative_repositories
    checks:
      - security_gate_consistency
      - false_positive_review
      - runner_resource_usage
  stage_3:
    scope: staged_batches
    promotion_requires: approved_gate

rollback:
  version: "5.8.2"
  digest: "sha256:<previous-approved-digest>"
  stop_on:
    - critical_security_regression
    - unauthorized_secret_access
    - unapproved_egress
    - invalid_or_missing_report
    - failure_rate_over_threshold
```

Ví dụ cần được chuyển thành cơ chế thật của nền tảng: runner pool, version pin, policy gate, metric collection và rollback phải được hệ thống thực thi. Các giá trị `small_cohort` và `<candidate-digest>` là placeholder; không phải cấu hình có thể chạy nguyên trạng.

## 11. Tổ chức canary để không làm nhiễm dữ liệu dùng chung

Trong giai đoạn thử nghiệm, cần tránh để phiên bản ứng viên ghi dữ liệu mà job đang dùng phiên bản ổn định sẽ đọc. Điều này đặc biệt quan trọng với cache, artifact, workspace, registry và metadata.

- Dùng runner pool hoặc label riêng cho canary; không trộn phiên bản agent/toolchain trong cùng một nhóm mà không có định danh.
- Tách cache key/namespace theo version ứng viên và trust tier.
- Không dùng chung workspace giữa job canary và job production.
- Artifact thử nghiệm phải nằm trong staging namespace; không ghi đè release tag hoặc package chính thức.
- Báo cáo scan thử nghiệm phải gắn với candidate digest và được đánh dấu rõ, tránh nhầm với kết quả chính thức.
- Secret test riêng; không chia sẻ secret production với canary.
- Nếu thử nghiệm yêu cầu quyền publish hoặc deploy thật, dùng tài nguyên thử nghiệm và danh tính giới hạn; không cấp quyền production chỉ để đo.

Khi chuyển từ canary sang giai đoạn tiếp theo, dùng artifact hoặc kết quả đã được xác minh theo đúng digest. Không lấy file từ cache hoặc workspace canary làm đầu vào release chỉ vì thử nghiệm đã thành công.

## 12. Gate quyết định mở rộng

Mỗi giai đoạn cần có một quyết định rõ: tiếp tục, giữ nguyên phạm vi để điều tra, rollback hoặc từ chối bản cập nhật. Gate nên được thực thi tự động cho tiêu chí đo được và yêu cầu owner phê duyệt cho các đánh giá cần chuyên môn.

Một gate có thể bao gồm:

1. **Integrity gate:** version/digest/signature/provenance hợp lệ.
2. **Compatibility gate:** test, output schema và workflow contract đạt.
3. **Reliability gate:** tỷ lệ lỗi, timeout, retry và crash nằm trong ngưỡng.
4. **Performance gate:** thời gian và tài nguyên không vượt giới hạn.
5. **Security gate:** không có quyền, secret access, egress hoặc process bất thường chưa được phê duyệt.
6. **Quality gate:** scan report đầy đủ, rule coverage và finding được giải thích.
7. **Artifact gate:** digest, SBOM, provenance và chữ ký khớp.
8. **Approval gate:** owner/security/release approver chấp thuận trước khi mở rộng tới nhóm nhạy cảm.

Nếu dữ liệu metric hoặc report không có, gate phải trả trạng thái chưa xác định/không đạt theo policy; không mặc định PASS. Nếu một tiêu chí cần điều tra, giữ nguyên cohort hiện tại và không tự động chuyển sang giai đoạn rộng hơn.

## 13. Điều kiện dừng và rollback

Xác định trước điều kiện phải dừng rollout. Không đợi tới khi toàn bộ tổ chức bị ảnh hưởng mới quay lui.

Các điều kiện dừng thường gặp:

- Lỗi nghiêm trọng hoặc crash mới làm gián đoạn job.
- Tỷ lệ thất bại, timeout hoặc retry vượt ngưỡng đã đặt.
- Permission scope mở rộng ngoài dự kiến hoặc job truy cập secret không cần thiết.
- Kết nối tới endpoint chưa được phê duyệt hoặc thay đổi luồng dữ liệu nhạy cảm.
- Scanner bỏ sót report, đổi exit code hoặc làm gate không còn fail-closed.
- Artifact digest/provenance/signature không khớp.
- Dependency mới có cảnh báo compromise hoặc nguồn phát hành bị nghi ngờ.
- Rollback không hoạt động hoặc phiên bản mới tạo trạng thái không tương thích với bản cũ.

### Quy trình rollback

1. Dừng promotion và không đưa thêm runner/repository vào cohort mới.
2. Ghim lại phiên bản/digest đã phê duyệt trước đó trong cấu hình được quản lý.
3. Khôi phục runner image, action/plugin reference hoặc lockfile theo kế hoạch.
4. Xử lý cache và dữ liệu trung gian do phiên bản ứng viên tạo; không để job ổn định khôi phục cache không tương thích.
5. Xác minh workflow chạy lại với phiên bản cũ và các gate vẫn hoạt động.
6. Đánh giá artifact đã được tạo trong thời gian canary; không tự động coi chúng hợp lệ chỉ vì rollback thành công.
7. Thu hồi credential nếu phiên bản mới có thể đã truy cập hoặc làm lộ secret.
8. Ghi nhận nguyên nhân, phạm vi ảnh hưởng, người quyết định và bằng chứng rollback.

Rollback không nhất thiết chỉ là đổi version string. Một bản cập nhật có thể đã thay schema, cache format, dữ liệu hoặc trạng thái bên ngoài. Cần đánh giá tính tương thích ngược và có phương án phục hồi dữ liệu nếu cần.

## 14. Phân biệt rollback, pause và forward fix

Không phải sự cố nào cũng nên xử lý bằng cùng một hành động.

| Hành động | Khi phù hợp | Kiểm soát |
|---|---|---|
| Pause rollout | Có tín hiệu bất thường nhưng chưa xác định nguyên nhân | Giữ cohort hiện tại, ngừng mở rộng và thu thập bằng chứng. |
| Rollback | Phiên bản mới gây regression và bản cũ vẫn an toàn/tương thích | Khôi phục version/digest cũ, kiểm tra cache/output và đánh giá artifact phát sinh. |
| Forward fix | Bản cũ có lỗ hổng đã biết hoặc thay đổi mới cần thiết để khắc phục | Tạo bản ứng viên mới, review, test và rollout theo quy trình; không bỏ gate. |
| Disable component | Thành phần không thể tin cậy hoặc gây tác động nghiêm trọng | Chặn sử dụng, chuyển sang giải pháp dự phòng đã được phê duyệt. |
| Quarantine | Có dấu hiệu compromise hoặc hành vi trái phép | Cách ly runner/artifact/credential và mở điều tra bảo mật. |

Không rollback về phiên bản đã biết có lỗ hổng nghiêm trọng chỉ để khôi phục tốc độ build. Khi bản cũ không còn an toàn, giữ rollout ở trạng thái dừng và chọn phiên bản sửa lỗi hoặc biện pháp thay thế đã được xác minh.

## 15. Quản lý phiên bản song song trong thời gian chuyển đổi

Trong một rollout nhiều giai đoạn, phiên bản cũ và mới có thể cùng tồn tại. Cần làm rõ phiên bản nào được phép chạy ở đâu và artifact/cache nào tương thích với phiên bản nào.

Các kiểm soát:

- Duy trì version/digest pin riêng cho từng cohort.
- Gắn runner metadata với image digest và component version để scheduler không phân phối nhầm job.
- Tách cache theo version khi định dạng cache có thể thay đổi.
- Đảm bảo reusable workflow hoặc action không âm thầm dùng phiên bản mới qua tag di động.
- Giữ output schema tương thích hoặc version hóa rõ ràng.
- Không để job downstream đọc artifact/report được tạo bởi phiên bản chưa được chấp nhận nếu format hoặc semantics đã thay đổi.
- Theo dõi số runner/repository còn dùng phiên bản cũ và ngày dự kiến kết thúc hỗ trợ.

Nếu phiên bản cũ và mới tạo ra output khác nhau, xác định rõ consumer nào hỗ trợ từng schema. Không gộp kết quả từ hai phiên bản trong một báo cáo mà không ghi nguồn tạo.

## 16. Ví dụ chiến lược canary cho các loại thành phần

| Thành phần | Cách thử nghiệm | Chỉ số cần theo dõi | Điều kiện trước khi mở rộng |
|---|---|---|---|
| Scanner | Chạy song song trên một tập artifact đại diện; chưa thay gate chính ở giai đoạn đầu | Report completeness, rule coverage, finding delta, duration và exit code | Finding thay đổi được giải thích; không thiếu report/rule bắt buộc; gate semantics được xác minh. |
| CI action | Dùng workflow sandbox với quyền read-only và dữ liệu giả | Process/network/file behavior, permission requests, output contract và job success | Không có truy cập secret/endpoint ngoài policy; output tương thích. |
| Builder image | Tạo runner pool canary riêng | Boot/registration, package inventory, resource use, build success và provenance | Image digest được phê duyệt; không có drift hoặc quyền mới. |
| Thư viện | Nâng cấp một nhóm service hoặc branch thử nghiệm | Test, error rate, performance, dependency graph và runtime behavior | Không có regression chưa giải thích; lockfile/SBOM được review. |
| Reusable workflow | Áp dụng cho một nhóm repository owner tham gia | Job graph, permission, runner selection, artifact flow và gate result | Permission và trigger đúng; không bỏ qua required check. |
| Package manager | Thử trong sandbox trên lockfile đại diện | Integrity, dependency resolution, lifecycle scripts và network | Chế độ locked/frozen hoạt động; không tải nguồn ngoài policy. |

Với scanner, có thể chạy phiên bản mới ở chế độ quan sát để so sánh kết quả, nhưng không được để hai kết quả mâu thuẫn tạo ra trạng thái gate mơ hồ. Quy định rõ kết quả nào có quyền quyết định và khi nào phiên bản mới được phép thay thế gate chính.

## 17. Giám sát sau khi mở rộng

Sau khi áp dụng rộng, tiếp tục theo dõi vì lỗi có thể chỉ xuất hiện ở workload hiếm, tải cao hoặc trigger khác. Theo dõi trong một khoảng thời gian phù hợp với chu kỳ sử dụng và duy trì khả năng quay lại phiên bản ổn định.

Nên giám sát:

- Job success/failure, timeout, retry và runner restart theo version.
- Thời gian chạy median/p95 và tài nguyên theo loại workload.
- Permission/secret access, network destination và process behavior.
- Scanner findings, report completeness, gate status và thay đổi coverage.
- Artifact digest, provenance, SBOM và signing result.
- Incident, support ticket, user feedback và rollback event.
- Số runner/repository còn dùng phiên bản cũ hoặc dùng sai digest.

Phân nhóm số liệu theo version và cohort. Nếu chỉ xem số liệu tổng, lỗi ở nhóm canary nhỏ có thể bị che khuất bởi số lượng job ổn định từ phiên bản cũ.

## 18. Bằng chứng và audit rollout

Mỗi đợt nâng cấp cần có bản ghi cho phép truy lại quyết định và phạm vi áp dụng.

| Bằng chứng | Nội dung cần lưu |
|---|---|
| Change request | Lý do, owner, component, version/digest cũ và mới, mức rủi ro. |
| Source verification | Publisher, repository, commit/tag, signature, checksum và provenance. |
| Impact review | Source diff, release note, dependency/SBOM delta, permission/network/secret changes. |
| Canary plan | Cohort, runner pool, repository, cửa sổ quan sát, số mẫu và tiêu chí PASS/FAIL. |
| Test evidence | Functional/security/performance results, report completeness và artifact digest. |
| Gate decision | Metric, threshold, policy version, allow/deny, lý do và approver. |
| Rollout record | Cohort đã nâng cấp, thời điểm, version/digest thực tế và trạng thái. |
| Rollback/exception | Lý do dừng, phiên bản phục hồi, credential/cache/artifact xử lý và owner. |

Audit cần liên kết CI run ID, runner identity, component digest và quyết định promotion. Không ghi secret/token vào log. Bảo vệ bản ghi khỏi sửa/xóa bởi job đang chạy phiên bản ứng viên.

## 19. Các lỗi rollout thường gặp

### Nâng cấp đồng loạt rồi mới theo dõi

Khi lỗi xuất hiện, nhiều repository và runner đã bị ảnh hưởng; rollback mất thời gian và khó xác định phạm vi. Chia cohort, đặt gate giữa các giai đoạn và giữ phiên bản cũ sẵn sàng.

### Canary không đại diện

Một workflow đơn giản có thể không dùng tính năng gây lỗi. Chọn nhóm theo runtime, OS, loại trigger, kích thước build và cách sử dụng quyền.

### Dùng tag trôi nổi trong thời gian thử nghiệm

Các job khác nhau có thể tải nội dung khác nhau dù cùng tên tag. Ghim version/digest bất biến và ghi nhận đúng nội dung được thực thi.

### Chỉ đo job success

Job có thể thành công nhưng gửi dữ liệu tới endpoint mới, đọc secret ngoài phạm vi hoặc thay đổi kết quả scanner. Theo dõi security telemetry và quyền hiệu lực cùng với chỉ số chức năng.

### Không có baseline hoặc ngưỡng

Nhóm vận hành không thể biết thay đổi có đáng kể hay không. Thu thập baseline trước khi nâng cấp và định nghĩa ngưỡng trước khi chạy canary.

### Không kiểm tra rollback

Đổi version trở lại có thể không khôi phục cache, schema hoặc trạng thái đã thay đổi. Thử rollback trong sandbox và đánh giá dữ liệu/compatibility trước khi rollout.

### Dùng canary để cấp thêm quyền

Nếu phiên bản mới chỉ chạy khi cấp thêm secret, token scope hoặc network access rộng, canary đã phát hiện một thay đổi rủi ro. Dừng và review permission change; không mở rộng quyền mặc định.

## 20. Checklist triển khai

- [ ] Xác định component, publisher, version/digest hiện tại và ứng viên.
- [ ] Review source diff, release note, advisory, dependency và thay đổi permission/network/secret.
- [ ] Xác minh signature, checksum, provenance hoặc integrity metadata trước khi thực thi.
- [ ] Ghim version/digest bất biến cho từng cohort; không dùng tag trôi nổi.
- [ ] Có baseline và tiêu chí PASS/FAIL cho chức năng, bảo mật, hiệu năng và artifact.
- [ ] Sandbox/canary dùng runner cách ly, dữ liệu giả và quyền tối thiểu.
- [ ] Nhóm canary đại diện cho OS, runtime, workflow type và cách sử dụng thành phần.
- [ ] Cache, workspace, artifact staging và secret được tách khỏi luồng release chính thức.
- [ ] Theo dõi permission, secret access, process, filesystem, network egress và scanner report.
- [ ] Gate không tự PASS khi metric/report thiếu hoặc không xác định.
- [ ] Mỗi giai đoạn có owner, cửa sổ quan sát và quyết định mở rộng rõ ràng.
- [ ] Rollback đã được chuẩn bị và thử; phiên bản cũ/digest cũ còn truy xuất được.
- [ ] Dừng rollout khi có lỗi nghiêm trọng, quyền ngoài policy, egress lạ hoặc artifact/provenance mismatch.
- [ ] Sau mở rộng, tiếp tục theo dõi theo version/cohort và lưu audit đầy đủ.

Thử nghiệm cập nhật ở phạm vi giới hạn giúp xác định tác động thực tế trước khi một thành phần bên thứ ba trở thành phụ thuộc chung của pipeline. Khi phiên bản được ghim bất biến, nhóm canary đại diện, tiêu chí đo lường được đặt trước, security gate fail-closed và rollback đã chuẩn bị, tổ chức có thể mở rộng cập nhật theo từng đợt với phạm vi ảnh hưởng được kiểm soát và bằng chứng rõ ràng.
