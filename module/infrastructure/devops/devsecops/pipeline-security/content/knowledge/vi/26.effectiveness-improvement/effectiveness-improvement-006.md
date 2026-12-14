# Triển khai chính sách mới theo giai đoạn và theo dõi tác động

Một chính sách bảo mật mới có thể đúng về mặt thiết kế nhưng gây gián đoạn khi áp dụng đồng loạt. Ví dụ, quy tắc chỉ chấp nhận artifact có provenance hợp lệ có thể chặn release của những repository chưa phát hành attestation; thay đổi OIDC trust policy có thể làm job production không nhận được role; yêu cầu runner image đã được xác minh có thể khiến pool cũ không còn nhận job; một security gate mới có thể chặn cả những pipeline đang xử lý release khẩn cấp. Nếu bật policy trên toàn bộ tổ chức cùng lúc, nhóm vận hành khó phân biệt lỗi cấu hình, lỗi tích hợp, dữ liệu inventory thiếu và hành vi tấn công thực tế.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, policy cần được triển khai theo giai đoạn có kiểm soát, với phạm vi pilot rõ ràng, tiêu chí tiến/lùi được xác định trước và telemetry đủ để đo tác động. Cần thử nghiệm chế độ quan sát hoặc cảnh báo khi phù hợp, sau đó enforce trên nhóm nhỏ đại diện, mở rộng theo tier và mức rủi ro, rồi xác nhận trạng thái ổn định. Việc rollout phải gắn với policy version, owner, evidence và khả năng rollback. Không được để chế độ quan sát trở thành ngoại lệ vô thời hạn hoặc để rollback vô tình mở lại một đường phát hành không an toàn.

## 1. Vì sao cần rollout theo giai đoạn?

Policy mới thường phụ thuộc vào nhiều thành phần: CI provider, runner, identity provider, registry, scanner, artifact verifier, deployment controller và quy trình approval. Mỗi môi trường có thể có mức tích hợp và chất lượng dữ liệu khác nhau.

Rollout đồng loạt có thể gây:

- Hàng loạt pipeline fail do thiếu metadata hoặc claim chưa được chuẩn hóa.
- Release bị chặn vì evidence cũ, không gắn digest hoặc không truy xuất được.
- Runner pool không đáp ứng policy image/signature mới.
- Job production mất quyền do trust policy chưa bao phủ workflow hợp lệ.
- Security team nhận quá nhiều cảnh báo chưa được phân loại.
- Người dùng tìm cách tắt gate hoặc tạo credential ngoài quy trình để khôi phục tiến độ.
- Không xác định được policy rule nào tạo ra lỗi khi nhiều thay đổi được bật cùng lúc.

Rollout theo giai đoạn giảm blast radius, cho phép phát hiện lỗi trước khi áp dụng trên hệ thống quan trọng và tạo bằng chứng về hiệu quả thực tế. Mỗi giai đoạn phải có mục tiêu, phạm vi, người chịu trách nhiệm, thời lượng quan sát và điều kiện quyết định.

## 2. Xác định loại thay đổi policy và blast radius

Trước khi triển khai, mô tả chính xác policy thay đổi điều gì và có thể ảnh hưởng đến đâu:

| Nhóm policy | Ví dụ | Blast radius cần đánh giá |
|---|---|---|
| Source/workflow | Protected ref, trigger allowlist, action pinning | Repository, branch, reusable workflow và event |
| Identity/federation | Issuer, audience, subject, role binding | Job, repository, cloud account và service |
| Runner/execution | Runner image, isolation, network egress | Runner pool, trust tier và job đang chạy |
| Dependency | Package source, lockfile, vulnerability threshold | Build, package manager, cache và artifact |
| Artifact/provenance | Signature, attestation, SBOM, digest verification | Registry, promotion path và consumer |
| Security gate | Severity threshold, exception expiry, fail-closed | Pull request, release và deployment |
| Deployment | Approval, target allowlist, concurrency | Environment, cluster, account và service |
| Audit/telemetry | Event schema, retention, alert routing | Log pipeline, dashboard và incident response |

Xác định cả ảnh hưởng trực tiếp và gián tiếp. Một policy áp dụng cho reusable workflow hoặc shared runner có thể ảnh hưởng nhiều repository hơn danh sách repository được cấu hình trực tiếp. Một rule registry có thể tác động pipeline không thuộc cùng nhóm quản lý nếu chúng dùng chung mirror hoặc namespace.

## 3. Xác định baseline và trạng thái hiện tại

Không thể đo tác động nếu không biết trạng thái trước thay đổi. Trước rollout:

- Inventory repository, workflow, runner pool, identity, registry, artifact và deployment target trong scope.
- Ghi policy version hiện tại và các rule đang enforce.
- Thu tỷ lệ pass/fail, thời gian pipeline, queue time và số lần retry.
- Ghi nhận exception, suppression và đường bypass đang được phê duyệt.
- Đo evidence freshness, tỷ lệ thiếu provenance/SBOM và lỗi truy xuất.
- Liệt kê release path Tier 0/1 và owner.
- Lưu snapshot cấu hình hoặc reference tới revision đã được review.
- Xác định các pipeline đang chạy dở và release đã được phê duyệt nhưng chưa deploy.

Baseline cần có thời điểm, nguồn dữ liệu và định nghĩa metric. Không so sánh số lượng finding trước/sau nếu scanner version, rule set hoặc phạm vi scan thay đổi mà không ghi nhận.

## 4. Chia rollout thành các giai đoạn có quyết định rõ

Một mô hình tổng quát:

| Giai đoạn | Mục tiêu | Trạng thái policy | Điều kiện chuyển tiếp |
|---|---|---|---|
| 0. Chuẩn bị | Inventory, owner, test và rollback plan | Chưa áp dụng | Phạm vi và tiêu chí được duyệt |
| 1. Validate | Kiểm tra cấu hình bằng test/fixture | Test environment | Positive/negative test đạt |
| 2. Observe | Thu kết quả nhưng chưa chặn luồng hợp lệ | Audit/shadow | False positive và coverage được hiểu rõ |
| 3. Pilot | Enforce trên nhóm nhỏ đại diện | Enforce có giới hạn | Guardrail đạt trong thời gian quan sát |
| 4. Expand | Mở rộng theo cohort và tier | Enforce theo đợt | Mỗi cohort đạt tiêu chí |
| 5. General availability | Enforce toàn bộ scope đã duyệt | Enforce đầy đủ | Evidence ổn định, owner tiếp nhận |
| 6. Operate | Theo dõi drift và hiệu quả lâu dài | Enforce + monitoring | Review theo lịch và theo event |

Không phải policy nào cũng cần chế độ observe. Với thay đổi có thể làm lộ secret hoặc cấp quyền rộng, cần ưu tiên containment và có thể phải enforce ngay theo incident process. Chế độ observe chỉ phù hợp khi việc ghi nhận không tạo rủi ro mới và không trì hoãn một control bắt buộc đang thiếu.

## 5. Giai đoạn 0: chuẩn bị và phê duyệt rollout

Chuẩn bị trước khi sửa policy production:

1. Viết mục tiêu bảo mật và threat scenario mà policy xử lý.
2. Xác định control owner, platform owner, service owner và risk approver.
3. Liệt kê resource, repository, workflow và target thuộc phạm vi.
4. Chọn cohort pilot và giải thích vì sao đại diện cho các kiểu tích hợp.
5. Chuẩn bị positive/negative test và fixture không chứa secret thật.
6. Xác định metric baseline, guardrail, thời gian quan sát và ngưỡng dừng.
7. Chuẩn bị rollback/disable procedure có quyền hạn và audit.
8. Xác định release freeze, change window hoặc quy tắc xử lý pipeline đang chạy.
9. Thông báo owner và support channel trước khi bật enforcement.
10. Lưu policy revision, change ID và approval.

Không bắt đầu rollout nếu chưa biết ai có quyền dừng, ai chịu trách nhiệm xử lý lỗi và cách xác minh rollback thành công.

## 6. Giai đoạn 1: kiểm thử policy trước môi trường thật

Chạy policy trên fixture và môi trường thử nghiệm:

- Identity hợp lệ phải được chấp nhận.
- Repository, workflow, audience, environment hoặc target sai phải bị từ chối.
- Claim thiếu hoặc sai định dạng phải fail closed.
- Artifact thiếu signature/provenance phải bị block theo policy.
- Evidence hết hạn hoặc không gắn đúng digest phải bị từ chối.
- Exception hết hạn phải quay về trạng thái block.
- Timeout scanner/verifier không được coi là pass.
- Policy mới không được tạo credential hoặc side effect ngoài dự kiến.

Kiểm tra cả tương thích ngược và hành vi khi dữ liệu bất thường. Dùng policy unit test để bao phủ logic và end-to-end test để xác nhận claim mapping, API enforcement, audit và resource state thực tế.

## 7. Giai đoạn 2: chế độ observe hoặc shadow

Ở chế độ observe, hệ thống đánh giá policy và ghi lại quyết định giả định, nhưng chưa dùng kết quả đó để chặn hành động. Chỉ bật khi control hiện tại vẫn đủ bảo vệ trong giai đoạn này.

Observe cần:

- Ghi policy version và rule ID đã đánh giá.
- Ghi principal, repository, workflow, artifact digest và target ở dạng an toàn.
- Phân biệt WOULD_ALLOW, WOULD_DENY, ERROR và INDETERMINATE.
- Ghi lý do rule match hoặc dữ liệu bị thiếu.
- Không ghi secret/token thô.
- Không cấp thêm quyền hoặc tạo side effect trong quá trình đánh giá.
- Có thời hạn kết thúc và owner quyết định chuyển sang enforce.

Observe không phải là bằng chứng rằng policy đã bảo vệ pipeline. Dashboard phải hiển thị trạng thái “chỉ quan sát” rõ ràng. Nếu hệ thống hiện tại không có control tương đương, không dùng shadow mode để trì hoãn bảo vệ một đường đặc quyền đang mở.

## 8. Phân tích false positive và trường hợp không xác định

Kết quả WOULD_DENY hoặc INDETERMINATE cần được phân loại:

- Policy đúng và pipeline thực sự không đạt.
- Dữ liệu inventory hoặc claim mapping thiếu.
- Workflow hợp lệ nhưng chưa được đưa vào allowlist.
- Evidence có thật nhưng không đúng schema hoặc reference.
- Scanner/verifier lỗi hoặc không truy cập được.
- Policy expression có lỗi hoặc xử lý sai kiểu dữ liệu.
- Có một đường tích hợp ngoài dự kiến.

Không nới rule chỉ vì một pipeline quan trọng bị chặn. Xác minh source identity, workflow revision, artifact digest và target từ nguồn độc lập trước khi thêm ngoại lệ. Nếu cần exception, gắn owner, rationale, scope, compensating control và expiry.

## 9. Chọn cohort pilot đại diện

Pilot quá nhỏ hoặc chỉ gồm pipeline dễ nhất có thể tạo kết quả sai. Chọn nhóm có thể kiểm tra các kiểu tích hợp khác nhau nhưng vẫn giới hạn blast radius:

- Ít nhất một service có release path production nhưng có owner sẵn sàng hỗ trợ.
- Một workflow dùng runner hosted và một workflow dùng self-hosted nếu cả hai nằm trong scope.
- Một pipeline có dependency/container build và một pipeline có artifact/package promotion.
- Một nhóm có OIDC federation và một nhóm dùng identity khác nếu policy tác động tới cả hai.
- Một pipeline có reusable workflow/shared action nếu policy kiểm soát thành phần dùng chung.
- Các trường hợp có exception hoặc tích hợp cũ cần được xử lý riêng, không âm thầm loại khỏi mẫu.

Không chọn pilot chỉ vì team dễ phối hợp hoặc ít finding. Mục tiêu là kiểm tra tính đại diện của policy trong điều kiện kiểm soát được.

## 10. Thiết lập guardrail cho pilot

Trước khi enforce pilot, định nghĩa các guardrail có thể đo:

| Guardrail | Ví dụ tín hiệu cần theo dõi |
|---|---|
| Pipeline reliability | Tỷ lệ run fail do policy mới, tỷ lệ retry và thời gian phục hồi |
| Security decision | Số request sai bị block, số request hợp lệ bị deny |
| Privileged access | Token/role được cấp, quyền mới và access bất thường |
| Artifact integrity | Digest mismatch, provenance/signature failure |
| Deployment safety | Deploy fail, rollback, drift giữa desired và actual state |
| Developer impact | Thời gian feedback, queue time và ticket hỗ trợ |
| Observability | Event thiếu, log trễ, evidence không truy xuất được |
| Bypass/exception | Số override, lý do, owner và thời hạn |

Đặt ngưỡng dựa trên baseline và mức độ nghiêm trọng. Không đặt ngưỡng tùy tiện sau khi đã nhìn thấy kết quả để làm pilot có vẻ đạt.

## 11. Giai đoạn 3: enforce trên pilot

Khi test và observe đạt, bật enforcement trên cohort đã duyệt:

1. Xác nhận policy revision đúng và deployment/change approval còn hiệu lực.
2. Bật rule cho cohort bằng cơ chế có thể truy vết.
3. Chạy một positive control để xác nhận pipeline hợp lệ tiếp tục hoạt động.
4. Chạy negative control an toàn để xác nhận request sai bị block.
5. Theo dõi guardrail liên tục trong cửa sổ pilot.
6. Đối chiếu log của policy engine với CI, identity provider và resource đích.
7. Triage mọi unexpected deny, unexpected allow và error.
8. Chỉ mở rộng khi control owner và service owner xác nhận tiêu chí đạt.

Enforce phải diễn ra tại điểm có thẩm quyền. Một cảnh báo trong dashboard không thay thế authorization check tại registry, signing service hoặc deployment controller.

## 12. Giai đoạn 4: mở rộng theo cohort và tier

Không mở rộng theo tỷ lệ phần trăm ngẫu nhiên nếu các pipeline có blast radius rất khác nhau. Một thứ tự thường hợp lý:

1. Pipeline nội bộ không có quyền production để kiểm tra tích hợp cơ bản.
2. Pipeline Tier 2 có owner và evidence tốt.
3. Pipeline Tier 1 sau khi xác nhận runner, identity và artifact path.
4. Pipeline Tier 0 hoặc shared control plane với review độc lập và change window.
5. Các tích hợp legacy/exception sau khi có kế hoạch xử lý riêng.

Mỗi cohort là một quyết định rollout riêng. Ghi danh sách chính xác, policy version, thời điểm bật, metric trước/sau và owner. Không để một thay đổi cấu hình toàn cục vô tình đưa tất cả pipeline vào enforcement trước khi cohort review.

## 13. Dùng feature flag hoặc policy scope an toàn

Feature flag có thể giúp bật policy theo nhóm, nhưng flag cũng là một đường bypass nếu quyền thay đổi quá rộng:

- Chỉ platform/security owner được sửa scope enforcement.
- Flag phải có audit, revision và thời điểm hiệu lực.
- Scope nên dựa trên stable ID của repository/project/service/environment.
- Không cho contributor tự gửi input để bỏ qua policy.
- Không dùng wildcard hoặc tên gần giống để chọn cohort.
- Flag observe/enforce phải hiển thị rõ trên dashboard.
- Flag tạm thời cần expiry và tự cảnh báo khi quá hạn.
- Thay đổi flag production cần review và approval tương ứng với blast radius.

Nếu policy engine hỗ trợ versioned policy set hoặc staged deployment, ưu tiên dùng cơ chế đó thay vì thêm nhiều nhánh logic ad hoc trong workflow.

## 14. Theo dõi tác động trong thời gian rollout

Theo dõi đồng thời security outcome và developer/operational outcome:

- Số request được allow, deny, error và indeterminate.
- Tỷ lệ deny đúng so với deny nhầm được xác minh.
- Tỷ lệ unexpected allow hoặc bypass.
- Tỷ lệ pipeline thành công trước/sau policy.
- Thời gian chạy, queue time, retry và thời gian chờ approval.
- Số release bị block và thời gian xử lý.
- Số finding mới được phát hiện trước release.
- Số artifact thiếu hoặc sai provenance/signature.
- Số deployment fail, rollback và mismatch digest.
- Số ticket hỗ trợ, exception và thời gian xử lý.
- Tình trạng log/evidence freshness và độ đầy đủ.

Phân tách dữ liệu theo cohort, tier, policy version, stage và loại lỗi. Một tỷ lệ fail tăng không tự động có nghĩa policy xấu: có thể policy đang chặn hành vi vốn không an toàn. Cần phân loại nguyên nhân và đo xem request bị chặn có thực sự vi phạm policy hay không.

## 15. Phân biệt false positive, policy regression và hành vi tấn công

Khi policy deny một request, phân tích bằng evidence:

| Kết quả | Dấu hiệu | Cách xử lý |
|---|---|---|
| False positive | Identity/target hợp lệ nhưng claim mapping hoặc inventory thiếu | Sửa integration hoặc policy sau review |
| Policy regression | Một thay đổi policy làm sai hành vi đã được test | Roll back policy revision hoặc hotfix rule |
| Pipeline drift | Workflow/permission đã thay đổi ngoài inventory | Cập nhật inventory và điều tra change |
| Misuse/attack attempt | Request sai identity, audience, ref hoặc target | Giữ deny, bảo toàn evidence và mở incident nếu cần |
| Service failure | Scanner/IdP/API unavailable hoặc timeout | Giữ gate theo fail policy, khôi phục dịch vụ |
| Unknown | Thiếu dữ liệu để xác định | Không tự allow; bổ sung evidence hoặc chuyển reviewer |

Không biến unexpected allow thành một “false positive”. Nếu request không hợp lệ được chấp nhận, đó là lỗi kiểm soát cần containment và điều tra.

## 16. Tiêu chí tiến sang cohort tiếp theo

Trước khi mở rộng, đánh giá:

- Positive control vẫn pass.
- Negative control bị từ chối tại resource có thẩm quyền.
- Không có unexpected allow hoặc đường bypass chưa giải thích.
- False positive đã được phân loại và xử lý theo change control.
- Evidence đầy đủ, truy xuất được và gắn đúng policy version.
- Không có lỗi nghiêm trọng ảnh hưởng release/deployment chưa có mitigation.
- Exception có owner, scope và expiry.
- Guardrail nằm trong ngưỡng đã phê duyệt suốt cửa sổ quan sát.
- Support/on-call có runbook và khả năng xử lý.
- Rollback đã được kiểm tra hoặc diễn tập trong môi trường phù hợp.

Nếu một guardrail chưa đạt, giữ cohort hiện tại hoặc rollback theo tiêu chí đã định. Không mở rộng chỉ vì đã hết thời gian pilot.

## 17. Khi nào phải dừng hoặc rollback?

Định nghĩa stop condition trước rollout. Ví dụ:

- Request không hợp lệ nhận được role, token hoặc credential đặc quyền.
- Artifact không có provenance/signature hợp lệ vẫn được promote.
- Deployment sai environment hoặc sai digest được thực hiện.
- Policy chặn nhầm toàn bộ release path critical và không có workaround an toàn.
- Audit/evidence bị mất đến mức không thể xác định quyết định allow/deny.
- Tỷ lệ lỗi vận hành vượt guardrail trong khoảng thời gian xác định.
- Một đường bypass mới xuất hiện hoặc flag enforcement bị sửa ngoài quy trình.
- Policy engine thực thi khác với policy revision đã duyệt.

Rollback không phải lúc nào cũng là tắt toàn bộ policy. Có thể quay về revision trước, thu hẹp cohort, chuyển một rule sang observe hoặc áp dụng compensating control. Nhưng nếu policy mới đang sửa một lỗ hổng nghiêm trọng, quay lại trạng thái cũ có thể mở lại rủi ro; khi đó cần containment tạm thời và hotfix an toàn thay vì disable hoàn toàn.

## 18. Thiết kế rollback không tạo bypass mới

Rollback plan cần xác định:

- Ai có quyền thực hiện và cần approval nào?
- Policy revision nào là last-known-good?
- Cohort nào sẽ bị ảnh hưởng?
- Có thể rollback một rule hoặc một cohort riêng không?
- Control cũ có còn đáp ứng threat model hiện tại không?
- Credential hoặc session đã được cấp trong lúc rollout có cần revoke không?
- Có release đang chạy dở cần cancel/reconcile không?
- Làm sao xác minh trạng thái thực tế sau rollback?

Nếu policy mới đã cấp hoặc thu hồi credential, rollback cấu hình có thể không khôi phục session/token cũ. Cần xử lý identity state riêng. Nếu policy mới liên quan artifact quarantine, rollback không được tự động bỏ quarantine hoặc cho phép artifact chưa xác minh được phát hành.

## 19. Versioning và khả năng tái dựng quyết định

Mọi quyết định policy cần gắn với version:

- Policy bundle/version và commit.
- Rule ID và configuration revision.
- Policy engine/verifier version.
- Input identity, repository, workflow, artifact digest và target.
- Thời điểm đánh giá, kết quả và reason code.
- Cohort/stage rollout và feature flag state.
- Approval/change ID và người thực hiện.

Khi điều tra một deployment cũ, phải tái dựng được policy nào đã cho phép hoặc từ chối nó. Không ghi đè policy file mà không giữ lịch sử. Dùng version control, signed release hoặc cơ chế integrity phù hợp cho policy bundle.

## 20. Ví dụ rollout policy theo cohort

Pseudocode minh họa một bộ điều phối rollout:

~~~text
rollout(policy_version, cohorts):
  assert policy_tests_pass(policy_version)
  assert rollback_plan_approved(policy_version)
  baseline = capture_metrics(cohorts.all)

  for cohort in cohorts.ordered_by_risk:
      enable_policy(policy_version, cohort)
      run_positive_control(cohort)
      run_negative_control_without_side_effect(cohort)
      observe_for(cohort.approved_window)

      metrics = collect_metrics(cohort, policy_version)
      if metrics.has_unexpected_allow:
          stop_rollout()
          contain_and_investigate()
          return BLOCKED

      if metrics.violates_guardrails:
          pause_or_rollback(cohort, policy_version)
          return NEEDS_REVIEW

      require_owner_signoff(cohort)

  mark_rollout_complete(policy_version)
  schedule_continuous_review(policy_version)
~~~

Đây là pseudocode, không phải công cụ triển khai trực tiếp. Thao tác bật policy, đo metric và rollback cần được ghi audit; không để cùng một principal vừa thay policy vừa tự phê duyệt kết quả mà không có kiểm soát phù hợp.

## 21. Ví dụ ma trận theo dõi rollout

| Cohort | Tier | Mode | Positive test | Negative test | Guardrail | Quyết định |
|---|---|---|---|---|---|---|
| Internal sandbox | 3 | Enforce | Pass | Deny | Trong ngưỡng | Mở rộng |
| Service nội bộ | 2 | Enforce | Pass | Deny | Trong ngưỡng | Mở rộng |
| Service production | 1 | Pilot enforce | Pass | Deny | Đang theo dõi | Chờ sign-off |
| Shared release platform | 0 | Chưa bật | Chưa chạy | Chưa chạy | Chưa đo | Chờ review độc lập |
| Legacy integration | 1/2 | Observe có thời hạn | Đã ghi nhận | Đã ghi nhận | False positive đang triage | Chưa mở rộng |

Trạng thái trong bảng phải dựa trên evidence, không phải đánh giá cảm tính. Cohort chưa enforce không được báo cáo là đã được policy bảo vệ.

## 22. Truyền thông và hỗ trợ trong rollout

Người dùng cần biết:

- Policy nào thay đổi và lý do.
- Repository/workflow/environment nào thuộc đợt rollout.
- Thời điểm bật observe và enforce.
- Các lỗi thường gặp và cách cung cấp evidence.
- Ai là owner xử lý false positive hoặc exception.
- Điều kiện nào khiến release bị block.
- Cách yêu cầu review/exception và thời hạn xử lý.
- Nơi theo dõi trạng thái rollout.

Thông báo trước giúp giảm thao tác bypass vì bất ngờ. Tuy nhiên, không công bố chi tiết nhạy cảm như secret, token, private key hoặc toàn bộ trust policy có thể bị lạm dụng.

## 23. Đo hiệu quả sau rollout

So sánh trước/sau theo cùng định nghĩa và cùng phạm vi:

| Chỉ số | Điều cần biết |
|---|---|
| Adoption/coverage | Bao nhiêu pipeline/cohort đã enforce policy? |
| Correct deny rate | Bao nhiêu request vi phạm thực sự bị chặn? |
| Unexpected allow | Có request không hợp lệ nào vẫn được chấp nhận? |
| False-positive rate | Bao nhiêu request hợp lệ bị block nhầm? |
| Pipeline success rate | Tỷ lệ run thành công thay đổi ra sao? |
| Lead time | Thời gian từ commit tới feedback/release thay đổi thế nào? |
| Gate latency | Policy/scanner/verifier thêm bao nhiêu thời gian? |
| Exception debt | Có bao nhiêu exception, bao nhiêu quá hạn? |
| Security outcome | Finding/bypass/release không đủ evidence giảm ra sao? |
| Recovery time | Khi policy gây lỗi, mất bao lâu để xác định và khắc phục? |
| Evidence completeness | Quyết định có thể truy ngược theo policy version và digest không? |

Không kết luận policy hiệu quả chỉ vì số lần deny tăng; có thể do test sai hoặc false positive. Kết hợp test case có nhãn, audit review, sampling và incident data để xác định request bị chặn có thực sự nguy hiểm.

## 24. Checklist rollout chính sách theo giai đoạn

- [ ] Mục tiêu, threat scenario, policy owner và blast radius đã được xác định.
- [ ] Inventory và baseline trước rollout có nguồn, thời điểm và owner.
- [ ] Policy version, test suite, change approval và rollback plan đã sẵn sàng.
- [ ] Positive/negative test bao phủ identity, artifact, environment và target liên quan.
- [ ] Observe mode có thời hạn, không tạo quyền hoặc side effect và không thay thế control bắt buộc.
- [ ] Cohort pilot đại diện cho các kiểu tích hợp và mức rủi ro.
- [ ] Guardrail về security, reliability, latency, evidence và exception được đặt trước.
- [ ] Enforce diễn ra tại điểm có thẩm quyền, không chỉ ở dashboard.
- [ ] Mỗi cohort có sign-off trước khi mở rộng.
- [ ] Unexpected allow, false positive, service failure và unknown được phân loại riêng.
- [ ] Stop condition và rollback authority đã được xác định.
- [ ] Rollback không mở lại đường phát hành nguy hiểm hoặc khôi phục credential đã bị revoke.
- [ ] Policy decision gắn với version, input, target, time và reason code.
- [ ] Metrics trước/sau dùng cùng định nghĩa và được phân rã theo cohort/tier.
- [ ] Có lịch review drift, exception expiry và regression test sau rollout.

## Kết luận

Triển khai policy mới theo giai đoạn giúp giảm blast radius và phát hiện lỗi tích hợp trước khi áp dụng rộng. Bắt đầu bằng inventory, baseline, test và rollback plan; quan sát khi phù hợp; enforce trên cohort đại diện; sau đó mở rộng theo tier với guardrail và sign-off rõ ràng. Theo dõi cả security outcome, false positive, pipeline reliability, latency, exception và evidence quality. Mọi quyết định phải gắn với policy version và đối tượng cụ thể. Rollback cần khôi phục khả năng vận hành mà không vô tình mở lại đường bypass hoặc quyền đã bị thu hồi. Chỉ coi rollout hoàn tất khi enforcement được xác minh, owner tiếp nhận và việc theo dõi drift được duy trì.
