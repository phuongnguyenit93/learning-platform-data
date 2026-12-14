# Lưu kết quả thử nghiệm và chạy lại khi cấu hình bảo vệ thay đổi

Trong module **DEVSECOPS_PIPELINE_SECURITY**, kiểm chứng kiểm soát bảo mật không kết thúc khi một job trả về trạng thái success. Kết quả thử nghiệm chỉ có giá trị khi biết chính xác cấu hình nào đã được kiểm tra, bộ test nào đã chạy, môi trường nào được sử dụng và bằng chứng có còn tương ứng với trạng thái hiện tại hay không. Một bộ test từng pass có thể trở nên lỗi thời sau khi branch protection, workflow permission, runner image, identity federation, secret policy, scanner rule hoặc deployment approval được thay đổi.

Pipeline cần lưu kết quả kiểm chứng cùng fingerprint của cấu hình và các dependency có ảnh hưởng. Khi cấu hình bảo vệ thay đổi, hệ thống phải xác định test nào bị ảnh hưởng và chạy lại trước khi dựa vào kết quả để publish hoặc deploy. Nếu không thể xác định phạm vi ảnh hưởng một cách đáng tin cậy, chạy lại toàn bộ bộ kiểm chứng liên quan. Không dùng kết quả pass cũ chỉ vì cùng branch, cùng tên workflow hoặc cùng artifact version.

Mục tiêu là tạo được chuỗi bằng chứng có thể truy nguyên: cấu hình đã kiểm tra, test đã chạy, kết quả quan sát, quyết định gate và cấu hình được dùng ở bước triển khai. Điều này giúp phát hiện control drift, tránh tái sử dụng kết quả stale và chứng minh rằng quyết định phát hành dựa trên trạng thái bảo vệ hiện hành.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định những thành phần cấu hình bảo vệ ảnh hưởng đến kết quả kiểm chứng CI/CD.
- Lưu kết quả test cùng phiên bản, fingerprint và snapshot của cấu hình được kiểm tra.
- Phân biệt test result, evidence completeness và trạng thái hiện tại của control.
- Xác định thay đổi nào làm mất hiệu lực kết quả kiểm chứng cũ.
- Thiết kế mapping từ control/configuration change tới test suite cần chạy lại.
- Chọn targeted rerun hoặc full rerun theo tác động và mức độ chắc chắn.
- Ngăn cache hoặc trạng thái success cũ được dùng cho cấu hình mới.
- Bảo vệ tính toàn vẹn, quyền truy cập, retention và audit của test evidence.
- Kiểm tra lại cấu hình trước deployment để tránh race condition và TOCTOU.

## 1. Vì sao kết quả thử nghiệm cần gắn với cấu hình?

Một bài test bảo mật chỉ chứng minh hành vi quan sát được trong điều kiện cụ thể. Ví dụ, test xác nhận pull request không thể lấy production secret chỉ có ý nghĩa nếu nó đã chạy với workflow permission, identity trust policy, runner và secret access policy được ghi nhận. Nếu một trong các thành phần này thay đổi, kết quả cũ có thể không còn phản ánh rủi ro hiện tại.

Các ví dụ thường gặp:

- Branch protection bỏ một required check; test trước đó không còn chứng minh gate vẫn bắt buộc.
- Workflow permission được mở rộng từ read sang write; test cũ không kiểm tra quyền mới.
- OIDC trust policy thêm subject pattern rộng hơn; workflow mới có thể nhận credential mà test trước chưa bao phủ.
- Runner image thay đổi tool, shell, certificate store hoặc network route.
- Secret policy đổi path, role hoặc điều kiện truy cập.
- Scanner rule/database cập nhật làm thay đổi cách phát hiện finding.
- Artifact registry đổi quyền ghi, retention hoặc immutable tag setting.
- Signing policy đổi trusted issuer hoặc key.
- Deployment environment giảm yêu cầu approval.
- Policy exception mới làm thay đổi kết quả gate.

Nếu chỉ lưu PASS và timestamp, pipeline không biết kết quả đó áp dụng cho cấu hình nào. Khi cấu hình đổi, hệ thống có thể tiếp tục dùng trạng thái pass cũ và tạo ra cảm giác an toàn sai lệch.

## 2. Xác định phạm vi cấu hình bảo vệ

Trước khi thiết kế lưu trữ và rerun, lập danh mục cấu hình có ảnh hưởng tới trust boundary, đặc quyền, security gate và deployment.

| Nhóm cấu hình | Thành phần cần ghi nhận | Ví dụ thay đổi có thể ảnh hưởng |
|---|---|---|
| Source governance | Branch/tag protection, CODEOWNERS, required review, merge policy | Bỏ reviewer, thay required check, cho phép force push. |
| Workflow | Workflow file, reusable workflow, action version, trigger, condition | Thay job dependency, expression, action hoặc điều kiện chạy. |
| Permission | Job/workflow token scope, repository/app permission | Thêm quyền write, package admin hoặc deployment permission. |
| Identity federation | Issuer, audience, subject condition, trust relationship | Mở rộng repository/ref/workflow được phép nhận cloud role. |
| Runner | Runner image, group, labels, agent version, network egress | Chuyển sang runner có quyền hoặc network khác. |
| Secret management | Secret path, policy, role, lease TTL, rotation setting | Mở quyền đọc secret hoặc thay đổi credential lifetime. |
| Build/dependency | Toolchain, lockfile, build image, package source, cache policy | Thay compiler, dependency hoặc nguồn tải package. |
| Artifact registry | Namespace permission, immutable tag, retention, replication | Cho phép overwrite, delete hoặc publish từ producer khác. |
| Signing/provenance | Signer identity, key policy, attestation requirement | Thay trusted issuer, key, subject hoặc verification policy. |
| Security scanning | Scanner version, rules, database, profile, threshold | Thay severity gate, coverage hoặc rule set. |
| Deployment | Environment protection, approver set, target mapping, concurrency | Giảm approval hoặc mở rộng target. |
| Security policy | Policy bundle, exception, deny rule, admission policy | Thay allow/deny decision hoặc phạm vi ngoại lệ. |
| Network/control plane | Firewall, proxy, DNS, TLS trust, API endpoint | Thay đổi đường truy cập registry, secret manager hoặc cloud API. |
| Test harness | Test code, fixtures, validator, schema, assertion | Làm thay đổi cách test quan sát hoặc kết luận control. |

Không chỉ theo dõi file trong repository. Branch protection, organization policy, runner group, identity provider, registry permission và deployment environment có thể được cấu hình ngoài Git. Cần lấy snapshot từ API/control plane có thẩm quyền khi có thể.

## 3. Phân biệt test result với trạng thái control hiện tại

Test result là bằng chứng về lần chạy. Control state là cấu hình đang có hiệu lực ở hệ thống đích. Hai thông tin này liên quan nhưng không đồng nhất.

Ví dụ, một test xác nhận workflow token chỉ có quyền đọc tại thời điểm chạy. Sau đó repository administrator thay đổi permission mặc định thành write. Test record vẫn là PASS cho fingerprint cũ; nó không chứng minh control hiện tại vẫn đúng.

Nên theo dõi riêng:

- **Test result:** pass, fail, skipped, inconclusive hoặc error.
- **Evidence state:** complete, partial, unavailable hoặc invalid.
- **Configuration state:** fingerprint hiện tại, snapshot time và nguồn có thẩm quyền.
- **Freshness state:** current, stale, expired hoặc unknown.
- **Gate decision:** allow, deny, hold hoặc require-rerun.

Không gộp các trạng thái này thành một boolean. Ví dụ, test có thể PASS nhưng evidence upload bị thiếu; hoặc test PASS với evidence đầy đủ nhưng fingerprint hiện tại đã đổi. Cả hai trường hợp đều không đủ điều kiện để sử dụng kết quả cũ cho deployment.

## 4. Thiết kế test evidence record

Mỗi lần kiểm chứng cần tạo một record có thể truy nguyên và xác minh độc lập.

Các trường nên có:

- Evidence ID duy nhất và schema version.
- Control ID hoặc nhóm control được kiểm tra.
- Test suite ID, version, commit và test case IDs.
- Kết quả từng test và kết quả tổng hợp.
- Cấu hình snapshot ID, canonical fingerprint và thời điểm thu thập.
- Nguồn cấu hình: repository commit, control-plane API hoặc policy registry.
- Workflow/run/attempt/job ID và trigger type.
- Runner identity, runner image digest và toolchain version.
- Target/environment ID và loại môi trường.
- Source commit, artifact digest hoặc deployment plan digest nếu liên quan.
- Dependency/rule database version có ảnh hưởng đến kết quả.
- Start/end time, event time và collector receive time.
- Log/report/attestation references cùng checksum.
- Evidence completeness và lý do nếu partial.
- Policy version, gate decision và reason code.
- Signer/collector identity và signature reference.

Không lưu secret value, token hoặc private key trong record. Dùng secret reference/version và workload identity metadata khi cần liên kết sự kiện. Nếu report có dữ liệu nhạy cảm, lưu ở kho riêng với access policy phù hợp và chỉ đưa reference vào evidence index.

## 5. Snapshot và fingerprint cấu hình

Fingerprint giúp xác định test result có áp dụng cho cấu hình hiện tại hay không. Không nên chỉ hash một file workflow vì nhiều control quan trọng nằm ngoài repository.

Một configuration snapshot có thể gồm:

- Workflow definitions và reusable workflow revisions.
- Action/plugin commit references.
- Effective workflow/job permissions.
- Branch protection và required check settings.
- Runner group, image digest, agent/tool versions.
- Identity trust policy và relevant issuer/audience/subject rules.
- Secret access policy và lease configuration.
- Scanner rules/database/profile.
- Artifact registry permissions và immutability settings.
- Signing/attestation verification policy.
- Deployment environment approval settings.
- Policy bundle, exception references và expiry.
- Network/TLS trust configuration liên quan.

Quy trình tạo fingerprint:

1. Lấy cấu hình từ nguồn có thẩm quyền.
2. Chuẩn hóa biểu diễn theo schema/version đã định nghĩa.
3. Loại bỏ trường biến động không ảnh hưởng semantics như request timestamp hoặc display ordering nếu được chứng minh an toàn.
4. Giữ lại mọi field ảnh hưởng đến quyết định hoặc hành vi control.
5. Serialize theo canonical format.
6. Tính digest trên snapshot đã chuẩn hóa.
7. Lưu snapshot, digest, source reference và thời điểm thu thập.
8. Ký manifest hoặc ghi vào evidence store có integrity protection.

Không tự ý bỏ field khỏi fingerprint để giảm số lần rerun. Nếu một field không ảnh hưởng đến control, ghi lý do và version của canonicalization rule. Thay đổi canonicalization rule cũng có thể làm mất hiệu lực các fingerprint cũ.

### Hash file không đồng nghĩa hash effective configuration

Một workflow file có thể không đổi trong khi repository permission, organization policy hoặc runner group đã đổi. Ngược lại, comment hoặc formatting thay đổi có thể làm file hash đổi nhưng không thay đổi semantics. Dùng cả source digest và effective configuration snapshot; xác định rõ mỗi loại test phụ thuộc vào loại fingerprint nào.

## 6. Liên kết test case với control

Mỗi test nên xác định control mà nó chứng minh, điều kiện đầu vào và bằng chứng mong đợi.

| Control ID | Mục tiêu | Test case gợi ý | Cấu hình phụ thuộc |
|---|---|---|---|
| SCM-PR-01 | Bảo vệ nhánh release | PR không đủ review bị chặn | Branch protection, reviewer rules, repository policy. |
| CI-PERM-02 | Job validation không có quyền ghi | Token write attempt bị từ chối | Workflow/job permission, token policy. |
| ID-FED-03 | Chỉ workflow tin cậy nhận cloud role | Fork/ref sai bị broker deny | OIDC trust policy, subject/audience, broker policy. |
| RUN-ISO-04 | Job untrusted không dùng lại workspace đặc quyền | Runner identity/workspace isolation test | Runner group, image, lifecycle, workspace policy. |
| SEC-SCAN-05 | Security gate dùng rule set được phê duyệt | Finding vượt threshold làm gate fail | Scanner version, rule database, severity threshold. |
| ART-IMM-06 | Artifact release không bị overwrite | Push cùng immutable digest/tag bị từ chối | Registry permission, immutable setting. |
| SIGN-VER-07 | Artifact có provenance hợp lệ | Signer không được tin cậy bị reject | Trust store, signer policy, attestation rule. |
| DEP-APP-08 | Production cần approval đúng scope | Thiếu approver hoặc approval hết hạn bị chặn | Environment protection, approver group, expiry policy. |

Control-to-test mapping nên được quản lý như dữ liệu có version. Khi một cấu hình thay đổi, hệ thống có thể xác định tập test phụ thuộc thay vì phải suy đoán từ tên file hoặc tên job.

## 7. Khi nào phải chạy lại?

Rerun trigger phải được định nghĩa theo ảnh hưởng đến control. Bảng dưới đây là ví dụ; tổ chức cần điều chỉnh theo kiến trúc thực tế.

| Thay đổi | Test tối thiểu cần chạy lại |
|---|---|
| Branch protection hoặc required checks | PR enforcement, required status, bypass/admin exception. |
| Workflow trigger, condition hoặc dependency graph | Workflow execution, skip/bypass, untrusted event handling. |
| Workflow/job permission | Token scope, unauthorized API action, secret access boundary. |
| Reusable workflow/action revision | Workflow trust, action pinning, permission inheritance và behavior tests. |
| OIDC trust policy | Issuer/audience/subject negative tests, role assumption boundary. |
| Runner image/group/network | Isolation, tool integrity, filesystem, egress và credential cleanup tests. |
| Secret access policy/lease TTL | Unauthorized read, scope, expiry, revoke và renewal tests. |
| Scanner rule/profile/database | Re-run scan trên cùng subject digest và gate threshold tests. |
| Artifact registry permission/immutability | Unauthorized push/delete/overwrite và digest retrieval tests. |
| Signer/trust store/provenance policy | Valid/invalid signer, subject binding, provenance verification. |
| Deployment approval/target mapping | Missing/expired approval, target mismatch, bypass tests. |
| Policy bundle/exception/deny rule | Policy unit, positive/negative và integration tests liên quan. |
| Test harness/parser/assertion | Toàn bộ test bị ảnh hưởng; đánh giá lại độ tin cậy của evidence cũ. |
| Không xác định được tác động | Full control-verification suite liên quan. |

Một thay đổi có thể làm mất hiệu lực nhiều test. Ví dụ, đổi runner image có thể ảnh hưởng scanner, signing client, secret helper, shell behavior và evidence collector. Không chỉ rerun test trực tiếp có tên runner.

## 8. Phân biệt thay đổi trọng yếu và thay đổi không ảnh hưởng

Không phải mọi thay đổi byte đều cần chạy lại toàn bộ suite. Tuy nhiên, miễn rerun phải dựa trên phân tích semantics có thể kiểm tra và audit.

Phân loại:

- **Material change:** có thể làm thay đổi quyền, trust, execution, security decision, evidence hoặc target. Bắt buộc invalidation test phụ thuộc.
- **Non-material change:** chỉ thay đổi nội dung đã chứng minh không ảnh hưởng hành vi/control, ví dụ comment hoặc formatting trong một file không được dùng làm input. Có thể giữ kết quả nếu canonicalization rule và dependency mapping hỗ trợ.
- **Unknown change:** không đủ thông tin để xác định tác động. Đánh dấu freshness unknown và chạy full suite.

Không tự đánh dấu một thay đổi là non-material chỉ vì diff nhỏ. Một ký tự trong permission condition, subject pattern hoặc required-check name có thể làm thay đổi đáng kể security posture.

## 9. Xây dựng dependency graph cho test invalidation

Mapping control-to-test nên thể hiện dependency giữa cấu hình, thành phần thực thi, test case và quyết định gate.

~~~mermaid
flowchart TD
  A[OIDC trust policy] --> B[Workload identity broker]
  C[Workflow revision] --> B
  D[Runner image] --> E[Deployment job]
  B --> E
  F[Approval policy] --> E
  G[Artifact provenance policy] --> H[Release gate]
  E --> I[Deployment control tests]
  H --> J[Release verification tests]
~~~

Nếu OIDC trust policy thay đổi, rerun test về identity issuance, broker authorization và deployment job. Không nhất thiết rerun unrelated UI formatting tests. Nhưng nếu mapping không đầy đủ hoặc dependency dùng chung không được mô hình hóa, chọn full suite.

Graph cần có owner và version. Khi thêm một control hoặc test mới, cập nhật mapping trong cùng change để không tạo khoảng trống invalidation.

## 10. Chọn targeted rerun hay full rerun

Targeted rerun tiết kiệm thời gian khi tác động được xác định chính xác. Full rerun giảm nguy cơ bỏ sót dependency khi thay đổi có phạm vi rộng hoặc không rõ.

Chọn targeted rerun khi:

- Snapshot mới xác định được chính xác field/resource thay đổi.
- Dependency graph đầy đủ và có version.
- Test case phụ thuộc trực tiếp/gián tiếp đã được liệt kê.
- Runner/toolchain và test harness không bị ảnh hưởng ngoài dự kiến.
- Các test không chạy lại có bằng chứng rằng dependency của chúng không đổi.

Chọn full rerun khi:

- Cấu hình control plane không thể snapshot đầy đủ.
- Runner image, test harness, policy engine hoặc canonicalization thay đổi.
- Nhiều control dùng chung một dependency vừa thay đổi.
- Có drift không rõ nguồn hoặc evidence thiếu.
- Dependency graph không đầy đủ hoặc không tin cậy.
- Có incident, suspected compromise hoặc exception vừa được thay đổi.

Ghi lý do chọn phạm vi rerun. Không dùng targeted rerun như một cách bỏ qua test đang fail.

## 11. Không tái sử dụng kết quả stale từ cache

Cache có thể tăng tốc pipeline nhưng không được làm mất liên kết giữa kết quả test và cấu hình đã kiểm tra.

Một cache key cho control verification nên bao gồm tối thiểu:

- Test suite ID/version và test case set.
- Configuration fingerprint liên quan.
- Control/policy bundle version.
- Runner image/toolchain digest nếu ảnh hưởng.
- Target/environment identity.
- Artifact/source digest nếu test phụ thuộc subject.
- Relevant scanner/rule/database version.
- Schema/canonicalization version.

Không dùng branch name, job name hoặc key cố định làm cache key duy nhất. Không lấy latest successful result nếu không kiểm tra fingerprint và freshness. Cache hit chỉ có nghĩa dữ liệu được tìm thấy; consumer vẫn phải xác minh record, signature, completeness và configuration fingerprint.

### TTL chỉ là lớp bổ sung

Một kết quả có thể stale ngay sau một thay đổi trọng yếu dù mới tạo vài phút trước. Ngược lại, kết quả có thể còn hợp lệ lâu hơn nếu cấu hình không đổi và policy cho phép. Dùng fingerprint làm điều kiện chính; TTL là giới hạn tuổi tối đa bổ sung, không thay thế invalidation theo thay đổi.

## 12. Quy trình kiểm chứng trước và sau test

Để tránh cấu hình đổi trong lúc test chạy, lấy snapshot trước khi test và kiểm tra lại sau test.

Quy trình:

1. Resolve đúng source, workflow, artifact và target.
2. Thu thập configuration snapshot từ các nguồn có thẩm quyền.
3. Tính fingerprint và ghi evidence run context.
4. Chọn test suite theo dependency mapping.
5. Chạy test trong runner/toolchain đã pin.
6. Thu thập log, report, assertion và evidence receipt.
7. Thu thập lại fingerprint sau test.
8. So sánh fingerprint trước/sau.
9. Nếu có material change trong lúc chạy, đánh dấu kết quả stale và rerun.
10. Chỉ phát hành gate decision khi evidence complete và fingerprint ổn định.

Kiểm tra sau test giúp phát hiện control thay đổi trong khoảng thời gian test. Nếu control plane không cung cấp snapshot nhất quán, ghi rõ giới hạn và sử dụng cơ chế lock/change freeze hoặc xác minh lại ngay trước deployment.

## 13. Tránh race condition và TOCTOU

TOCTOU xảy ra khi pipeline kiểm tra một cấu hình nhưng thực thi deployment sau khi cấu hình đã thay đổi. Ví dụ, test xác nhận approval policy yêu cầu hai approver; sau đó policy bị sửa để chỉ cần một approver trước khi deploy.

Biện pháp:

- Gắn test result với configuration fingerprint cụ thể.
- Gắn approval với cùng snapshot/change ID.
- Kiểm tra fingerprint lại ngay trước khi cấp credential hoặc deploy.
- Nếu fingerprint khác, invalidate result và approval theo policy.
- Dùng lock/change freeze cho control plane nhạy cảm khi phù hợp.
- Triển khai từ immutable configuration revision hoặc policy version.
- Ghi thời điểm snapshot, thời điểm approval và thời điểm thực thi.
- Không resolve lại tag/config reference mutable ở downstream.

Nếu không thể khóa cấu hình, yêu cầu pre-deploy verification lấy trạng thái mới nhất từ control plane. Không coi lần kiểm tra đầu pipeline là bảo đảm cho toàn bộ thời gian chạy.

## 14. Lưu test results và evidence an toàn

Kho evidence cần giữ được tính toàn vẹn và truy xuất theo control, fingerprint, run và artifact.

Yêu cầu:

- Dùng object ID bất biến hoặc versioned storage.
- Tách quyền ghi, đọc, xóa và quản trị retention.
- Ký manifest hoặc lưu digest trong hệ thống độc lập.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Áp dụng access policy theo project, environment và sensitivity.
- Ghi audit mọi lần đọc/export/delete.
- Không cho job được kiểm tra quyền sửa/xóa kết quả của chính nó.
- Giữ raw report nhạy cảm ở kho hạn chế; chia sẻ bản redacted khi cần.
- Có retention và incident/legal hold.
- Lưu receipt chứng minh object đã được nhận đầy đủ.

Không đưa secret, token hoặc raw environment dump vào evidence. Nếu cần liên kết một secret access event, lưu secret reference, lease ID, identity và timestamp.

## 15. Bảo vệ tính toàn vẹn và nguồn gốc kết quả

Một file JSON có trường result PASS không đủ để chứng minh test đã chạy. Consumer cần xác minh ai tạo record, suite nào chạy, input nào được kiểm tra và record có bị thay đổi không.

Evidence manifest nên có:

- Evidence ID và schema version.
- Test suite/test case version.
- Configuration snapshot ID và fingerprint.
- Workflow/run/attempt/job và runner identity.
- Subject digest/target/environment.
- Result summary và từng test status.
- Log/report references cùng checksum.
- Collector/storage receipt.
- Signer identity, signature và signing time.
- Policy version và gate decision.

Signer phải là identity được policy chấp nhận. Không để script trong repository tự ký kết quả bằng key production mà job đó có thể đọc. Có thể dùng evidence service hoặc workload identity được giới hạn quyền ký đúng loại record.

## 16. Trạng thái test và xử lý kết quả không đầy đủ

Không ép mọi kết quả về PASS/FAIL. Một bộ kiểm chứng có thể bị gián đoạn hoặc không có điều kiện chạy.

| Trạng thái | Ý nghĩa | Gate handling |
|---|---|---|
| PASS | Assertion bắt buộc đạt và evidence đầy đủ | Có thể dùng nếu fingerprint còn current. |
| FAIL | Control không đạt hoặc hành vi vi phạm được xác nhận | Block theo policy; tạo finding/change request. |
| SKIPPED | Test không chạy theo điều kiện | Không coi là PASS; kiểm tra lý do và prerequisite. |
| INCONCLUSIVE | Kết quả không đủ để kết luận | Hold hoặc rerun. |
| ERROR | Test harness, runner hoặc dependency lỗi | Evidence incomplete; không đánh đồng với control pass. |
| PARTIAL | Chỉ một phần test/evidence hoàn tất | Không dùng cho gate yêu cầu full coverage. |
| NOT APPLICABLE | Control không áp dụng theo scope được phê duyệt | Lưu lý do, owner và policy reference. |
| STALE | Fingerprint hoặc dependency không còn khớp | Invalidate và rerun trước khi sử dụng. |

Một test bị skip do cấu hình sai có thể che giấu control không được kiểm tra. NOT APPLICABLE phải có lý do và phạm vi được xác minh; không dùng để bỏ qua test khó hoặc đang fail.

## 17. Xác minh thay đổi cấu hình ngoài Git

Nhiều control được quản lý qua giao diện hoặc API của nhà cung cấp. Pipeline cần phát hiện thay đổi không đi qua repository.

Nguồn kiểm tra:

- SCM audit log cho branch protection, required check, repository permission.
- Organization audit log cho app installation, token permission và policy.
- CI control plane cho workflow/job permission, environment protection và runner group.
- Cloud audit cho IAM policy, role trust, network và KMS.
- Identity provider cho issuer, audience, claim mapping và federation trust.
- Secret manager cho policy, secret version, lease TTL và access grant.
- Registry audit cho push/delete/retag/immutability setting.
- Scanner service cho rule/profile/database version.

Định kỳ hoặc trước deployment, so sánh actual configuration với approved baseline. Nếu phát hiện drift ngoài change record, đánh dấu configuration state unknown/changed, chặn sử dụng kết quả cũ và tạo alert. Không tự động ghi đè drift bằng baseline mà chưa xác định nguồn và tác động.

## 18. Quản lý test suite và test harness như dependency bảo mật

Test code cũng có thể sai, bị thay đổi hoặc mất khả năng phát hiện. Vì vậy, phải version hóa và kiểm tra integrity của test suite.

Kiểm soát:

- Pin test harness và dependency theo version/digest.
- Review thay đổi assertion, fixture và expected result.
- Bảo vệ test path bằng reviewer phù hợp.
- Có mutation/negative tests để chứng minh test phát hiện vi phạm.
- Tách quyền sửa test khỏi quyền approve kết quả production.
- Ghi test suite commit và tool version vào evidence.
- Kiểm tra test không bị skip hoặc disable bởi input từ PR.
- Có lịch đánh giá coverage và test effectiveness.

Nếu test harness thay đổi, kết quả cũ cần được đánh giá lại theo mapping. Một sửa đổi chỉ đổi thông báo có thể không ảnh hưởng assertion, nhưng thay parser, threshold hoặc test condition có thể làm thay đổi kết luận.

## 19. Test negative và mutation testing

Test positive xác nhận cấu hình hợp lệ hoạt động. Test negative chứng minh cấu hình sai bị chặn. Mutation testing có thể giúp xác minh bộ test có phát hiện khi control bị cố ý làm yếu trong môi trường thử nghiệm.

Ví dụ:

- Bỏ required review và xác nhận PR gate fail.
- Mở rộng workflow token permission và xác nhận permission test phát hiện.
- Nới OIDC subject condition và xác nhận identity negative test fail.
- Cho runner untrusted dùng lại workspace và xác nhận isolation test phát hiện.
- Tắt artifact immutability và xác nhận overwrite test fail.
- Giảm approval requirement và xác nhận deployment test fail.
- Hạ scanner severity threshold và xác nhận gate test phát hiện.
- Tắt audit event forwarding và xác nhận evidence completeness test fail.

Chỉ thực hiện mutation trên môi trường kiểm thử có kiểm soát. Khôi phục cấu hình baseline sau test và xác minh fingerprint đã trở về trạng thái mong đợi. Không chạy mutation trực tiếp trên production control plane.

## 20. Rerun có kiểm soát và idempotency

Khi cấu hình thay đổi, nhiều event có thể kích hoạt cùng một bộ test: commit mới, webhook, scheduled scan và config drift detector. Cần tránh chạy trùng không cần thiết nhưng vẫn bảo đảm không bỏ sót.

Thiết kế:

- Tạo rerun request ID duy nhất.
- Gắn request với old fingerprint, new fingerprint và change event.
- Dùng idempotency key từ control ID, new fingerprint, suite version và target.
- Khóa hoặc serialize test nếu chúng cùng thay đổi một môi trường.
- Không để rerun mới ghi đè evidence của rerun cũ.
- Ghi lý do rerun và test selection.
- Retry lỗi hạ tầng mà không đổi input snapshot.
- Nếu input snapshot đổi trong lúc retry, tạo request mới.
- Sau khi rerun, cập nhật freshness state của từng control/test.

Không đánh dấu một test là current chỉ vì có một run mới hơn. Run mới phải hoàn tất, evidence phải đầy đủ và fingerprint phải khớp cấu hình hiện tại.

## 21. Ví dụ evidence record

Một record có thể được lưu dưới dạng JSON theo schema nội bộ:

~~~json
{
  "schemaVersion": "1",
  "evidenceId": "EVIDENCE_ID",
  "controlId": "CI-PERM-02",
  "testSuite": {
    "id": "pipeline-control-suite",
    "version": "SUITE_VERSION",
    "commit": "TEST_SUITE_COMMIT"
  },
  "configuration": {
    "snapshotId": "CONFIG_SNAPSHOT_ID",
    "fingerprint": "sha256:CONFIG_FINGERPRINT",
    "sourceReferences": [
      "SCM_POLICY_REVISION",
      "CI_CONTROL_PLANE_SNAPSHOT"
    ]
  },
  "execution": {
    "repositoryId": "REPOSITORY_ID",
    "workflowRevision": "WORKFLOW_REVISION",
    "runId": "RUN_ID",
    "attempt": 1,
    "jobId": "JOB_ID",
    "runnerImageDigest": "sha256:RUNNER_IMAGE_DIGEST"
  },
  "subject": {
    "artifactDigest": "sha256:ARTIFACT_DIGEST",
    "environment": "staging"
  },
  "result": {
    "status": "PASS",
    "evidenceState": "COMPLETE",
    "testCasesPassed": 18,
    "testCasesFailed": 0,
    "testCasesSkipped": 0
  },
  "policy": {
    "version": "POLICY_VERSION",
    "decision": "ALLOW"
  },
  "evidenceReferences": [
    "LOG_OBJECT_REFERENCE",
    "REPORT_OBJECT_REFERENCE"
  ],
  "signatureReference": "EVIDENCE_SIGNATURE_REFERENCE"
}
~~~

Các giá trị trong ví dụ là placeholder. Consumer phải xác minh fingerprint, source references, signer và subject digest với nguồn có thẩm quyền. Không tin trường status hoặc decision chỉ vì chúng có trong JSON. Schema thực tế nên giới hạn field, kiểu dữ liệu, kích thước và version compatibility.

## 22. Ví dụ logic quyết định rerun

Pseudocode minh họa:

~~~text
current = collect_authoritative_configuration()
current_fingerprint = fingerprint(current)

record = find_latest_evidence(control_id, target)

if record is missing:
    schedule_full_suite()
elif record.evidence_state != COMPLETE:
    schedule_required_suite()
elif record.test_suite_version != approved_suite_version:
    schedule_affected_suite()
elif record.configuration_fingerprint != current_fingerprint:
    changes = compare_snapshots(record.snapshot, current)
    affected = dependency_map.tests_for(changes)
    if affected is complete and trustworthy:
        schedule(affected)
    else:
        schedule_full_suite()
else:
    if record.status == PASS and record.is_within_max_age:
        reuse_verified_evidence()
    else:
        schedule_required_suite()
~~~

Đây là logic khái niệm. reuse_verified_evidence chỉ hợp lệ sau khi kiểm tra signature, storage integrity, source identity, target, suite version và policy. Nếu current configuration không thể thu thập đầy đủ, không kết luận fingerprint giống nhau; trạng thái phải là unknown và cần rerun theo policy.

## 23. Ví dụ workflow kiểm tra fingerprint trước deployment

Pipeline có thể tách snapshot, test và pre-deploy verification:

~~~yaml
jobs:
  snapshot:
    permissions:
      contents: read
    steps:
      - name: Collect approved control snapshot
        run: trusted-tools/collect-control-snapshot
      - name: Store snapshot fingerprint
        run: trusted-tools/store-snapshot-manifest

  verify-controls:
    needs: snapshot
    permissions:
      contents: read
    steps:
      - name: Run mapped control tests
        run: trusted-tools/run-control-suite
      - name: Publish signed evidence
        run: trusted-tools/publish-evidence

  pre-deploy:
    needs: verify-controls
    permissions:
      contents: read
    steps:
      - name: Recheck current control fingerprint
        run: trusted-tools/verify-current-fingerprint
      - name: Confirm evidence freshness
        run: trusted-tools/require-current-evidence
      - name: Request deployment authorization
        run: trusted-tools/request-deployment-approval
~~~

Tên tool là placeholder. Trong hệ thống thực, credential để đọc control plane và publish evidence cần được cấp theo workload identity với scope hẹp. Deployment authorization phải kiểm tra cùng fingerprint và artifact digest. Nếu fingerprint thay đổi giữa verify-controls và pre-deploy, workflow phải dừng và chạy lại test bị ảnh hưởng.

## 24. Gate khi kết quả cũ không còn hợp lệ

Khi evidence stale, thiếu hoặc không xác minh được, pipeline cần có trạng thái rõ:

- REQUIRE_RERUN: có thay đổi trọng yếu và biết test phụ thuộc.
- FULL_RERUN: không xác định đầy đủ tác động hoặc dependency graph không tin cậy.
- HOLD: chờ cấu hình snapshot, control plane hoặc evidence store phục hồi.
- BLOCK: test mới xác nhận control không đạt hoặc có mismatch nghiêm trọng.
- ALLOW: evidence complete, signed, current và mọi gate bắt buộc đạt.

Không tự động cho phép deploy khi test service lỗi hoặc evidence store không truy cập được. Policy có thể cho một số job không đặc quyền tiếp tục với trạng thái incomplete, nhưng thao tác ký, publish hoặc deploy production cần evidence bắt buộc.

## 25. Retention, freshness và lịch sử thay đổi

Giữ evidence đủ lâu để phục vụ audit, incident response và truy nguyên artifact. Retention nên phân biệt:

- Test summary và gate decision.
- Configuration snapshot/fingerprint.
- Raw log và detailed report.
- Signed evidence manifest.
- Rerun request và invalidation event.
- Exception/waiver và approval record.

Không xóa record cũ khi có rerun mới. Lưu quan hệ supersedes/invalidates để biết vì sao một kết quả không còn được dùng. Khi có incident hoặc audit hold, giữ snapshot và evidence liên quan theo quy trình.

Freshness policy nên quy định tuổi tối đa theo loại control và mức rủi ro. Tuy nhiên, material configuration change phải invalidate evidence ngay cả khi record vẫn nằm trong TTL. Ngược lại, việc hết TTL yêu cầu rerun dù fingerprint không đổi nếu policy yêu cầu xác minh định kỳ.

## 26. Audit và chỉ số vận hành

Audit cần tái dựng được chuỗi thay đổi và quyết định rerun:

- Change event ID và nguồn phát hiện.
- Old/new configuration fingerprint.
- Snapshot references và diff classification.
- Control/test dependency mapping version.
- Test suite/test case version và phạm vi rerun.
- Rerun request ID, workflow/run/attempt/job.
- Runner/toolchain identity.
- Test result, evidence completeness và signature.
- Gate decision, reason code và người/identity phê duyệt.
- Thời điểm pre-deploy fingerprint check.
- Deployment/artifact digest được phép sử dụng.

Chỉ số gợi ý:

- Số lần configuration change làm invalidated test result.
- Thời gian từ change event tới rerun hoàn tất.
- Tỷ lệ rerun targeted so với full suite.
- Tỷ lệ test result bị stale khi pre-deploy check.
- Số lần cache trả evidence sai fingerprint.
- Số control không có mapping test hoặc snapshot source.
- Tỷ lệ evidence complete/signed.
- Số thay đổi ngoài Git được phát hiện qua control-plane audit.
- Số deployment bị hold vì evidence stale hoặc unknown.
- Tỷ lệ negative/mutation tests phát hiện control regression.

Không tối ưu bằng cách giảm rerun bất kể tác động. Mục tiêu là chạy đúng test bị ảnh hưởng đủ nhanh và không cho kết quả stale vượt qua gate.

## 27. Checklist lưu kết quả thử nghiệm và chạy lại khi cấu hình bảo vệ thay đổi

- [ ] Danh mục control/configuration bao phủ SCM, workflow, permission, identity, runner, secret, scanner, artifact, signing, deployment và policy.
- [ ] Snapshot lấy từ repository và control plane có thẩm quyền, bao gồm cả cấu hình ngoài Git.
- [ ] Fingerprint được tạo từ canonical snapshot có version; không bỏ field ảnh hưởng semantics.
- [ ] Test evidence ghi control ID, suite/test version, config fingerprint, run/runner/target và subject digest.
- [ ] Test result, evidence completeness, configuration state và freshness state được lưu riêng.
- [ ] Mapping control-to-test có version, owner và dependency đầy đủ.
- [ ] Material change tự động invalidate test phụ thuộc; unknown change kích hoạt full rerun.
- [ ] Thay đổi branch protection, workflow permission, OIDC trust, runner, secret, scanner, registry, signing và approval có test tương ứng.
- [ ] Targeted rerun chỉ dùng khi impact mapping đầy đủ và đáng tin cậy.
- [ ] Cache key bao gồm fingerprint, suite version, target và dependency; không dùng branch/job name đơn lẻ.
- [ ] Cache hit vẫn xác minh signature, completeness, fingerprint và freshness.
- [ ] Snapshot được kiểm tra trước và sau test; thay đổi trong lúc chạy làm evidence stale.
- [ ] Pre-deploy kiểm tra fingerprint hiện tại và artifact digest trước khi cấp quyền.
- [ ] Evidence store có immutable/versioned object, digest/signature, least privilege và access audit.
- [ ] Raw log/report được phân loại, redaction và retention phù hợp; không lưu secret value.
- [ ] PASS, FAIL, SKIPPED, INCONCLUSIVE, ERROR, PARTIAL, NOT APPLICABLE và STALE được xử lý riêng.
- [ ] Test harness và dependency được pin/version hóa; thay đổi assertion làm đánh giá lại evidence.
- [ ] Có negative/mutation tests cho việc control bị làm yếu trong môi trường thử nghiệm.
- [ ] Rerun request có idempotency, không ghi đè evidence cũ và xử lý concurrency.
- [ ] Có audit old/new fingerprint, invalidation reason, test selection, result và gate decision.

Nếu một mục chưa đạt, ghi rõ control, cấu hình, test phụ thuộc, evidence còn thiếu, owner và điều kiện cần hoàn tất trước khi dùng kết quả cho release/deployment. Ưu tiên control có thể cấp credential, bỏ qua review, thay đổi runner trust, làm yếu security gate hoặc mở đường triển khai production.

## Kết luận

Kết quả kiểm chứng chỉ có giá trị đối với cấu hình, test suite, runner, target và artifact đã được ghi nhận. Pipeline cần lưu snapshot/fingerprint có nguồn gốc, liên kết từng test với control và invalidation dependency, rồi chạy lại khi có thay đổi trọng yếu. Cache và TTL không thay thế kiểm tra fingerprint; unknown change cần full rerun; targeted rerun chỉ phù hợp khi impact mapping đầy đủ. Kiểm tra fingerprint sau test và ngay trước deployment giúp ngăn TOCTOU, còn evidence store bất biến, chữ ký và audit bảo vệ khả năng truy nguyên. Khi kết quả stale hoặc evidence không đầy đủ, pipeline phải hold hoặc rerun thay vì tiếp tục dựa trên một trạng thái PASS cũ.
