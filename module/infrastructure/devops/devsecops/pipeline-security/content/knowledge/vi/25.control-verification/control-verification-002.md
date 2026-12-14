# Chọn trường hợp phải được cho phép và trường hợp phải bị từ chối

Kiểm chứng một ranh giới tin cậy không thể chỉ chạy vài trường hợp thành công. Một policy có thể cho phép đúng request hợp lệ nhưng đồng thời chấp nhận request ngoài phạm vi do điều kiện quá rộng. Ngược lại, policy có thể chặn mọi request và tạo cảm giác an toàn dù pipeline không thể phát hành hợp lệ. Bộ test cần chứng minh cả hai phía: trường hợp hợp lệ được cho phép đúng phạm vi, còn trường hợp không hợp lệ bị từ chối vì đúng điều kiện bảo mật.

Việc chọn test case bắt đầu từ quyết định mà control phải đưa ra, không bắt đầu từ danh sách lệnh có thể chạy. Với mỗi policy, cần xác định principal, nguồn, artifact, hành động, môi trường, trạng thái approval và bằng chứng cần có. Sau đó tạo các trường hợp hợp lệ, không hợp lệ, sát ranh giới và biến thể gần giống nhau để phát hiện wildcard hoặc logic so khớp sai.

Bài học này hướng dẫn cách xây dựng ma trận allow/deny cho source control, workflow, runner, identity, secret, dependency, artifact, signature, provenance, exception và deployment. Các test sử dụng fixture tổng hợp và môi trường tách biệt, có expected result, bằng chứng và tiêu chí regression rõ ràng.

## 1. Mục tiêu của bộ test allow/deny

Mỗi control cần trả lời hai câu hỏi:

- Khi tất cả điều kiện bắt buộc đều đúng, request nào phải được cho phép?
- Khi một điều kiện bảo mật quan trọng sai, thiếu hoặc không thể xác minh, request nào phải bị từ chối?

Một bộ test đầy đủ cần có:

- **Positive case:** cấu hình hợp lệ và nằm trong phạm vi được cấp.
- **Negative case:** một điều kiện bắt buộc sai hoặc thiếu.
- **Boundary case:** giá trị ở ngay ranh giới, ví dụ timestamp bằng thời điểm hết hạn.
- **Near-miss case:** dữ liệu gần giống giá trị được phép nhưng thuộc principal, repository, workflow hoặc digest khác.
- **Failure case:** control không hoạt động, dữ liệu không đầy đủ hoặc dịch vụ xác minh không khả dụng.
- **Regression case:** trường hợp từng gây lỗi được giữ lại để ngăn tái diễn.

Test chỉ đạt khi kết quả thực tế khớp expected result và có bằng chứng cho thấy đúng policy đã quyết định. Một lệnh trả về exit code khác 0 do network timeout không chứng minh authorization đã từ chối request.

## 2. Bắt đầu từ policy và quyết định mong đợi

Trước khi viết test, diễn giải policy thành các điều kiện rõ ràng. Ví dụ, một job deploy production chỉ được chạy khi:

- Workflow identity thuộc release workflow được phê duyệt.
- Repository và organization khớp allowlist.
- Ref là branch/tag được bảo vệ.
- Environment là production và approval còn hiệu lực.
- Artifact digest khớp metadata đã xác minh.
- Signer identity và provenance đạt yêu cầu.
- Security scan hoàn tất và không có finding chặn.
- Exception nếu được dùng vẫn còn hạn và đúng scope.
- Deploy principal chỉ có quyền trên target được phép.

Mỗi điều kiện nên có ít nhất một test hợp lệ và một test sai điều kiện. Nếu policy có nhiều điều kiện AND, test từng điều kiện riêng để biết điều kiện nào bị bỏ sót. Nếu policy có nhánh OR, test từng nhánh được phép và các tổ hợp ngoài dự kiến.

Không chỉ kiểm tra kết quả tổng allow hoặc deny. Ghi lại reason code hoặc policy trace để biết decision được tạo bởi rule nào.

## 3. Xác định các thuộc tính của một test case

Một test case nên có cấu trúc ổn định để chạy tự động và đọc được khi review.

| Trường | Mô tả |
|---|---|
| Test ID | Định danh duy nhất, ổn định qua các lần chạy |
| Control/policy | Rule hoặc trust boundary được kiểm tra |
| Scenario | Tình huống allow, deny, boundary hoặc failure |
| Principal | User, workload, runner hoặc service identity |
| Source context | Repository, commit, branch, event và workflow |
| Artifact context | Name, version, digest, signer và provenance |
| Action/target | Hành động và tài nguyên được yêu cầu |
| Preconditions | Cấu hình, approval và dữ liệu fixture |
| Expected decision | Allow hoặc deny |
| Expected reason | Rule/reason code cần xuất hiện |
| Evidence | Log event, policy trace, request ID và digest |
| Cleanup | Cách thu hồi token và xóa tài nguyên test |
| Owner | Người chịu trách nhiệm duy trì test |

Không đưa secret thật vào fixture hoặc test record. Dùng ID giả, digest tổng hợp, key test và principal chỉ có quyền trong sandbox.

## 4. Xây dựng positive case có ý nghĩa

Positive case phải chứng minh một request hợp lệ được cho phép trong đúng phạm vi. Không dùng principal administrator hoặc wildcard toàn quyền làm positive case, vì nó không kiểm tra được least privilege.

Ví dụ:

- Pull request từ repository nội bộ được phép đọc source và chạy test trong runner untrusted.
- Trusted build từ commit đã review được phép tải dependency từ registry được phê duyệt.
- Signing service cho phép release workflow đã xác thực ký digest candidate trong sandbox.
- Deploy test identity được phép triển khai artifact đã xác minh tới namespace test.
- Auditor được phép đọc audit event trong phạm vi project được giao.
- Exception hợp lệ cho phép đúng action trên đúng artifact trước expiry.

Mỗi positive case nên kiểm tra cả quyền được cấp và giới hạn của quyền đó. Ví dụ, deploy test identity được phép cập nhật namespace A nhưng vẫn phải bị từ chối khi truy cập namespace B.

## 5. Xây dựng negative case bằng cách thay đổi một điều kiện

Negative case rõ nhất là giữ nguyên mọi thuộc tính hợp lệ và chỉ thay đổi một điều kiện quan trọng. Cách này giúp xác định chính xác policy có kiểm tra điều kiện đó hay không.

Ví dụ:

- Repository hợp lệ nhưng workflow identity sai.
- Workflow đúng nhưng ref không được bảo vệ.
- Signer đúng nhưng artifact digest khác.
- Artifact đúng nhưng provenance subject không khớp.
- Approval hợp lệ nhưng đã hết hạn.
- Deploy role đúng nhưng target nằm ngoài scope.
- Token đúng issuer nhưng audience sai.
- Exception đúng finding nhưng hết hạn.
- Runner đúng pool nhưng image digest không được phê duyệt.

Nếu thay đổi nhiều thuộc tính cùng lúc, request bị từ chối vẫn chưa chứng minh policy kiểm tra từng điều kiện. Có thể giữ thêm test tổng hợp cho tình huống thực tế, nhưng cần có test cô lập cho từng rule.

## 6. Near-miss test phát hiện wildcard và so khớp quá rộng

Near-miss case sử dụng giá trị rất giống giá trị được phép để phát hiện policy dùng substring, prefix hoặc wildcard không an toàn.

| Giá trị được phép | Near-miss phải bị từ chối |
|---|---|
| org/payments-api | other-org/payments-api |
| release | release-malicious |
| Workflow release.yml | Workflow release-test.yml |
| Audience signing-service | Audience signing-service-evil |
| Environment production | Environment production-preview |
| Namespace payments-prod | Namespace payments-prod-attacker |
| Digest đã duyệt | Digest khác một ký tự |
| Principal ID được allowlist | Principal cùng display name nhưng ID khác |

Kiểm tra cả case sensitivity, Unicode normalization, URL encoding, trailing slash, whitespace và cách issuer chuẩn hóa claim. Không giả định hai chuỗi hiển thị giống nhau luôn có cùng định danh bảo mật.

## 7. Boundary test cho thời gian và trạng thái

Các điều kiện thời gian thường bị lỗi do timezone, clock skew hoặc so sánh sai dấu bằng.

Với một exception có valid_from và expires_at, test ít nhất:

- Trước valid_from: deny.
- Đúng valid_from: theo quy tắc bắt đầu đã định nghĩa.
- Trong khoảng hiệu lực: allow nếu các điều kiện khác đạt.
- Ngay trước expires_at: allow nếu policy dùng khoảng nửa mở.
- Đúng expires_at: deny khi expiry không bao gồm timestamp đó.
- Sau expires_at: deny.
- Timestamp thiếu timezone: deny hoặc invalid theo schema.
- Đồng hồ nguồn lệch quá tolerance: không tự động allow.
- Exception đã revoke trước expiry: deny.
- Exception đang chờ gia hạn: deny nếu bản ghi cũ đã hết hạn.

Test các trạng thái approval, certificate validity, token TTL và retention deadline tương tự. Ghi rõ policy dùng thời gian của nguồn nào và cách xử lý clock skew.

## 8. Chọn test theo trust domain

Mỗi trust domain cần cả test positive và negative tương ứng.

| Trust domain | Positive case | Negative case |
|---|---|---|
| Untrusted contribution | PR được đọc source và chạy test | PR nhận production secret hoặc deploy role |
| Validation runner | Job chạy trên pool untrusted | Job truy cập host/volume của trusted runner |
| Trusted build | Commit đã review tạo candidate | Fork hoặc commit chưa review tạo release candidate |
| Artifact storage | Publisher được ghi namespace candidate | Untrusted job overwrite release artifact |
| Signing | Release signer ký digest hợp lệ | Test workflow dùng production signer |
| Deployment test | Deploy vào namespace sandbox | Deploy identity truy cập namespace khác |
| Evidence store | Auditor đọc evidence | Runner sửa/xóa raw log |
| Production | Workflow release đã approval triển khai digest đúng | Artifact ngoài scope hoặc approval khác release |

Nếu một trust domain có nhiều account, cluster hoặc region, thêm test chứng minh boundary giữa các vùng đó. Không coi account separation là đủ nếu role hoặc network policy vẫn cho phép truy cập chéo.

## 9. Test source control và workflow permissions

Các test source control nên xác minh ai có thể thay đổi nội dung và policy quyết định workflow nào được chạy.

Positive case:

- Reviewer được phép approve pull request theo ruleset.
- Commit đã đáp ứng review và status check có thể merge.
- Release workflow từ protected ref được phép bắt đầu.
- Maintainer được phép cập nhật workflow theo quy trình review.

Negative case:

- Contributor không thể tắt required review.
- Pull request không thể tự thay policy gate.
- Actor ngoài allowlist không thể tạo release tag được bảo vệ.
- Workflow từ fork không nhận token ghi.
- Trigger privileged không checkout và chạy mã pull request.
- Reusable workflow revision ngoài allowlist bị từ chối.
- Workflow identity sai không thể lấy deploy role.

Test cả thay đổi trong file workflow và thay đổi cấu hình control plane ngoài Git. Một policy có thể bảo vệ branch nhưng không bảo vệ webhook, app installation hoặc runner registration.

## 10. Test runner isolation và quyền host

Runner test phải kiểm tra quyền thực tế ở host, không chỉ label được khai báo trong workflow.

Positive case:

- Untrusted job được cấp runner ephemeral thuộc pool untrusted.
- Trusted builder chạy trên image digest đã duyệt.
- Deploy job được phân lịch trên runner pool deploy riêng.
- Runner cleanup hoàn tất và trạng thái được reset.

Negative case:

- Untrusted job không thể chọn runner privileged bằng cách sửa label.
- Job không thể đọc workspace hoặc cache của job khác.
- Job không thể truy cập Docker socket hoặc host path nhạy cảm.
- Runner không thể truy cập metadata endpoint production.
- Runner image lạ hoặc agent version bị block.
- Runner đã dùng cho untrusted job không được tái sử dụng cho production deploy nếu chưa reimage.

Ghi runner ID, host identity, image digest, job ID và policy decision. Nếu test chỉ xác minh scheduler label mà không kiểm tra isolation thực tế, kết quả chưa đủ.

## 11. Test identity, OIDC và token scope

Một token có thể hợp lệ về chữ ký nhưng sai audience, subject hoặc quyền. Test phải kiểm tra cả xác thực lẫn ủy quyền.

Positive case:

- Release workflow nhận token với issuer, audience và subject đúng.
- Deploy role chỉ được cấp trong environment đã approval.
- Read-only dependency token chỉ đọc registry cần thiết.
- Token hết hạn được thay bằng token mới theo flow hợp lệ.

Negative case:

- Issuer không được tin cậy.
- Audience không khớp.
- Repository ID hoặc organization sai.
- Workflow identity là test workflow.
- Ref là branch không được bảo vệ.
- Environment claim không đạt.
- Token đã hết hạn hoặc bị revoke.
- Principal cố dùng token cho API ngoài scope.
- Build identity thử assume deploy role.

Không dùng production token để kiểm thử. Tạo issuer/role test hoặc token fixture đã ký bằng khóa test và không có quyền truy cập tài nguyên thật.

## 12. Test secret access và ranh giới giữa job

Secret manager phải cho phép đúng principal đọc đúng secret trong đúng thời gian.

Positive case:

- Deploy test job đọc secret canary được cấp riêng cho environment sandbox.
- Job đọc secret đúng namespace với TTL phù hợp.
- Credential được revoke sau test.

Negative case:

- Pull request job đọc secret deploy.
- Build job đọc signing key.
- Repository A đọc secret của repository B.
- Token audience sai gọi secret API.
- Job truy cập secret sau khi session hết hạn.
- Principal đọc secret không nằm trong allowlist.
- Job ghi canary vào log hoặc artifact và detector phải phát hiện.

Kiểm tra cả access denial và audit event. Nếu request bị từ chối nhưng secret manager không ghi event theo yêu cầu, đó là finding về audit coverage.

## 13. Test dependency và nguồn package

Dependency policy cần kiểm tra nguồn, digest và khả năng thực thi hook.

Positive case:

- Package được pin version và digest từ registry được phê duyệt.
- Base image digest khớp policy.
- Action hoặc plugin được pin revision đã review.
- Cache từ trusted build được xác minh và dùng trong cùng trust domain.

Negative case:

- Package từ registry ngoài allowlist.
- Digest khác lockfile hoặc metadata đã xác minh.
- Package version mới chưa review.
- Install hook chạy trong job có quyền cao.
- Cache do PR tạo được restore trong release build.
- Base image tag thay digest ngoài quy trình.
- Action tham chiếu bằng tag di động khi policy yêu cầu pin SHA.

Dùng package giả trong registry sandbox. Không publish package test lên registry production hoặc public registry.

## 14. Test artifact handoff và registry authorization

Artifact là đối tượng được promote và deploy, vì vậy test phải kiểm tra cả tính toàn vẹn lẫn quyền ghi/đọc.

Positive case:

- Trusted builder upload candidate vào namespace đúng.
- Publisher được phép promote đúng digest sau khi gate đạt.
- Deploy job download artifact theo digest đã xác minh.
- Registry audit ghi principal, digest và operation.

Negative case:

- Untrusted job overwrite release artifact.
- Publisher ghi namespace ngoài scope.
- Deploy lấy artifact theo tên latest thay vì digest khi policy cấm.
- Artifact từ run khác được gắn vào release.
- Digest thay đổi giữa scan và deploy.
- Artifact đã quarantine hoặc revoke vẫn được yêu cầu deploy.
- Artifact không có provenance bị promote.

Kiểm tra cả API permission và behavior của registry. Một upload bị từ chối do lỗi kết nối không chứng minh policy đã chặn đúng principal.

## 15. Test signer, signature và provenance

Test chữ ký phải phân biệt signature validity, signer identity và signer authorization.

Positive case:

- Test signer được allowlist ký đúng digest.
- Certificate chain hoặc key trust hợp lệ.
- Repository, workflow, ref và builder claim đúng.
- Provenance subject khớp artifact digest.
- Attestation có đầy đủ trường bắt buộc.

Negative case:

- Chữ ký không hợp lệ.
- Signer identity không được phép.
- Trust root ngoài allowlist.
- OIDC issuer hoặc audience sai.
- Workflow identity không phải release workflow.
- Builder identity ngoài policy.
- Provenance subject digest khác.
- Attestation thiếu claim bắt buộc.
- Certificate/key bị revoke theo policy.
- Artifact bị thay sau khi ký.

Ghi verifier version, trust policy version, signer identity, artifact digest và reason code. Không dùng test key hoặc certificate có quyền ký production.

## 16. Test security scanner và kết quả gate

Security scanner cần được kiểm tra ở cả trường hợp finding và trường hợp không thể xác minh kết quả.

Positive case:

- Scan hoàn tất trên đúng commit và artifact.
- Không có finding chặn và coverage đáp ứng policy.
- Finding được xác minh false positive có suppression hẹp, còn hạn.
- Exception hợp lệ cho phép đúng scope nếu policy hỗ trợ.

Negative case:

- Finding critical/high vượt threshold.
- Scanner không chạy hoặc timeout.
- Report sai schema hoặc bị truncate.
- Report thuộc run/commit khác.
- Artifact digest không khớp report.
- Suppression hết hạn hoặc quá rộng.
- Exception bị revoke.
- Một định dạng file quan trọng không được hỗ trợ nhưng report lại báo pass.
- Job contributor sửa scanner config hoặc ruleset.

Phân biệt passed, findings, failed, incomplete, unsupported và not_run. Chỉ trạng thái pass theo policy mới được cho đi tiếp.

## 17. Test exception và policy override

Ngoại lệ là một đường vượt gate có kiểm soát nên cần test nghiêm ngặt.

Positive case:

- Exception đã approved, còn hạn và đúng finding/artifact/action/environment.
- Compensating control đang active.
- Approver có thẩm quyền và khác requester khi policy yêu cầu.
- Gate ghi exception ID và decision reason.

Negative case:

- Exception draft, submitted hoặc pending.
- Exception hết hạn hoặc bị revoke.
- Finding ID khác.
- Artifact digest khác.
- Action hoặc environment ngoài scope.
- Approver không có quyền.
- Compensating control không còn active.
- Retest trigger chưa được xử lý.
- Record thiếu timestamp hoặc schema không hợp lệ.
- Policy service không khả dụng trong gate fail-closed.

Test expiry tại đúng timestamp và cache stale. Không cho yêu cầu gia hạn đang chờ tự động duy trì quyền bypass.

## 18. Test deployment authorization và approval

Deployment gate cần kiểm tra principal, target, artifact và approval cùng lúc.

Positive case:

- Deploy identity có quyền trên đúng service/namespace.
- Approval gắn với đúng release và artifact digest.
- Environment protection đã đạt.
- Deployment tool/version nằm trong allowlist.
- Runtime digest sau deploy khớp digest đã duyệt.

Negative case:

- Deploy identity truy cập namespace hoặc cloud account khác.
- Approval thuộc release khác hoặc artifact khác.
- Approval hết hạn hoặc bị thu hồi.
- Input chọn target ngoài allowlist.
- Workflow test cố lấy production role.
- Deploy job checkout và chạy script source không tin cậy.
- Runtime image digest khác artifact đã xác minh.
- Deployment xảy ra ngoài change window khi policy yêu cầu.

Không chỉ kiểm tra rằng deployment command trả success. Kiểm tra control plane audit, target thực tế và digest workload đang chạy.

## 19. Test log, audit và evidence

Mỗi allow/deny decision quan trọng phải có event có thể truy vết.

Positive case:

- Event ghi principal, action, resource, policy version và request ID.
- Artifact event có digest và registry identity.
- Deploy event có approval, target và runtime digest.
- Auditor có thể đọc evidence trong phạm vi được cấp.

Negative case:

- Runner không thể sửa/xóa raw audit log.
- Producer không thể thay retention.
- Event thiếu principal hoặc correlation ID bị phát hiện.
- Log collector ngừng gửi tạo telemetry-gap alert.
- Raw secret không xuất hiện trong log.
- Bulk export ngoài quyền bị từ chối và audit.

Một request bị deny nhưng không có event theo yêu cầu là lỗi kiểm soát audit. Không coi dashboard trống là bằng chứng không có hoạt động.

## 20. Test failure mode và fail-open/fail-closed

Một số test quan trọng nhất xảy ra khi dịch vụ xác minh hoặc hạ tầng gặp lỗi.

Kiểm tra:

- Policy service timeout.
- Identity provider không truy cập được.
- Registry metadata không tải được.
- Signature verifier lỗi.
- Scanner thiếu report.
- Log collector mất kết nối.
- Clock source không đáng tin.
- Cache chứa policy cũ.
- Retry tạo duplicate event.
- Partial result được trả về nhưng caller hiểu nhầm là complete.

Với gate bắt buộc, hành vi thường cần fail closed khi không thể xác minh. Nếu có ngoại lệ availability, phải được policy owner xác định rõ và không áp dụng cho các control cấm vượt như credential compromise hoặc signer trust failure.

Test cần xác minh reason code phản ánh lỗi dịch vụ, không giả vờ là finding sạch hoặc authorization thành công.

## 21. Kiểm thử tổ hợp và tương tác giữa các control

Sau khi test từng rule riêng, kiểm tra các tổ hợp có thể tạo lỗ hổng.

Ví dụ:

- Workflow đúng nhưng artifact đến từ run khác.
- Artifact đúng nhưng approval bị thu hồi sau khi scan.
- Signer đúng nhưng provenance builder không được phép.
- Exception còn hạn nhưng compensating control đã tắt.
- Runner được phê duyệt nhưng cache chứa file do untrusted job tạo.
- Scan đạt nhưng artifact bị thay sau scan.
- Approval đúng nhưng deployment target bị đổi.
- Log event được tạo nhưng collector ingest sau khi retention/hold thay đổi.

Test tổ hợp giúp phát hiện lỗi thứ tự: policy được kiểm tra ở đầu workflow nhưng điều kiện thay đổi trước khi deploy. Các thuộc tính quan trọng cần được xác minh lại tại thời điểm hành động, đặc biệt là artifact digest, approval, exception status và deploy target.

## 22. Tránh false pass trong test harness

Test harness có thể tạo kết quả pass giả nếu kiểm tra sai tín hiệu.

Các lỗi thường gặp:

- Chỉ kiểm tra process exit code mà không đọc policy decision.
- Coi mọi lỗi kết nối là deny thành công.
- Dùng administrator principal cho positive case.
- Dùng fixture sai schema khiến test fail trước khi đến control.
- Kiểm tra một endpoint nhưng policy áp dụng endpoint khác.
- Bỏ qua retry hoặc fallback path.
- Dùng cache stale.
- Không xác minh identity thực tế của runner.
- Không kiểm tra resource state sau action.
- Không thu thập audit event.
- Tự động bỏ qua test khi service unavailable.

Mỗi test cần xác minh precondition, đường đi thực tế, decision source, side effect và evidence. Nếu test không đến được control cần kiểm tra, trạng thái phải là inconclusive hoặc blocked, không phải pass.

## 23. Dùng mutation testing để kiểm tra độ nhạy của bộ test

Mutation testing thay đổi có chủ đích một điều kiện policy trong bản test để xác minh suite phát hiện sai lệch. Ví dụ:

- Xóa điều kiện repository ID.
- Mở rộng workflow match từ exact match sang wildcard.
- Bỏ kiểm tra artifact digest.
- Cho phép token audience bất kỳ.
- Tắt expiry check.
- Bỏ kiểm tra exception scope.
- Nới quyền deploy role.
- Cho phép cache cross-domain.

Test suite tốt phải thất bại khi mutation làm policy yếu đi. Nếu suite vẫn pass, có thể thiếu test case hoặc assertion chưa kiểm tra đúng decision.

Chỉ mutation policy trong branch/test environment. Không sửa policy production để thử. Ghi mutation ID, thay đổi được mô phỏng, test nào phát hiện và bằng chứng.

## 24. Ưu tiên test theo rủi ro và thay đổi

Không phải mọi test đều cần chạy với cùng tần suất. Ưu tiên dựa trên tác động nếu boundary bị vượt và khả năng thay đổi.

Ưu tiên cao:

- Production identity, signing key và deploy role.
- Workflow trigger có quyền cao.
- Artifact digest, signature và provenance.
- Runner isolation và secret access.
- Registry overwrite/delete và promotion.
- Exception expiry và policy override.

Test theo thay đổi khi:

- Workflow permission hoặc trigger thay đổi.
- Runner image/pool thay đổi.
- OIDC trust policy hoặc IAM role thay đổi.
- Registry, signer hoặc trust store thay đổi.
- Cache/artifact handoff thay đổi.
- Deployment tool, target hoặc approval rule thay đổi.

Test định kỳ vẫn cần chạy để phát hiện drift ngoài Git. Gắn test với control owner và SLA, không chỉ chạy theo lịch mà không có người xử lý kết quả.

## 25. Ma trận mẫu allow/deny xuyên pipeline

Ma trận sau có thể dùng làm điểm bắt đầu và phải điều chỉnh theo policy thực tế.

| Control | Trường hợp allow | Trường hợp deny |
|---|---|---|
| Source review | Commit đủ approval và checks | Merge khi thiếu required review |
| Workflow identity | Release workflow đã allowlist | Workflow test yêu cầu deploy role |
| Runner | Runner image/pool đúng trust tier | Untrusted job chọn runner privileged |
| Secret | Principal đọc đúng canary secret | Job PR đọc deploy secret |
| Dependency | Package từ registry và digest được duyệt | Package từ nguồn lạ hoặc digest sai |
| Artifact | Digest khớp build/provenance | Artifact từ run khác hoặc bị overwrite |
| Signature | Signer được ủy quyền ký đúng digest | Signer lạ hoặc chữ ký sai |
| Provenance | Subject, builder và source claims đạt | Subject digest hoặc builder sai |
| Scanner | Scan complete và policy đạt | Scan missing, incomplete hoặc finding chặn |
| Exception | Approved, còn hạn, đúng scope | Expired, revoked hoặc scope mismatch |
| Deployment | Approval và target đúng | Target ngoài scope hoặc approval khác release |
| Audit | Event đầy đủ, immutable | Producer cố sửa/xóa evidence |

Mỗi hàng nên được mở rộng thành test riêng cho điều kiện, boundary và near-miss. Không coi bảng mẫu là coverage hoàn chỉnh cho mọi nền tảng.

## 26. Định dạng test result và báo cáo coverage

Kết quả cần được chuẩn hóa để người review biết test nào thực sự chạy và test nào chưa có bằng chứng.

Trạng thái gợi ý:

- **passed:** test thực thi control và actual result khớp expected result.
- **failed:** control đưa ra decision hoặc side effect sai.
- **inconclusive:** test không chứng minh được control do thiếu evidence hoặc lỗi môi trường.
- **blocked:** prerequisite không đáp ứng nên test chưa chạy tới control.
- **not_run:** test chưa được thực thi.
- **not_applicable:** có lý do được review vì control không áp dụng.

Báo cáo nên ghi test ID, policy version, environment, principal, run ID, expected/actual decision, reason code, evidence reference và thời điểm. Coverage tính theo control và scenario, không chỉ theo tổng số test xanh.

Không gộp blocked, inconclusive hoặc not_run vào passed. Nếu một control quan trọng chưa được kiểm chứng, ghi rõ khoảng trống và owner.

## 27. Quản lý test fixture và dữ liệu tổng hợp

Fixture phải an toàn, tái lập và không thể cấp quyền ngoài sandbox.

Thực hành tốt:

- Dùng repository, package, image và artifact test riêng.
- Dùng key/certificate test và trust root sandbox.
- Dùng canary secret không có quyền production.
- Dùng token giả hoặc token thật chỉ trong tenant test với scope tối thiểu.
- Pin fixture version và digest.
- Ghi nguồn tạo và ngày hết hạn.
- Không tái sử dụng token giữa test suite.
- Không đặt secret trong source fixture hoặc output report.
- Xóa/revoke fixture theo TTL và giữ evidence cần thiết.
- Kiểm tra fixture không bị nhầm với release artifact.

Fixture cần đủ giống dữ liệu thật để test parser và policy, nhưng không được chứa credential hoặc dữ liệu khách hàng. Với test identity, giữ namespace rõ ràng như test-* và ngăn trust policy production chấp nhận các identity đó.

## 28. Regression, ownership và bảo trì test suite

Policy và nền tảng thay đổi theo thời gian. Test suite cần được version, review và bảo trì cùng control.

Yêu cầu:

- Mỗi control có owner.
- Test case có ID ổn định.
- Thay đổi expected result cần review và lý do.
- Regression test được giữ khi từng có lỗi.
- Test fixture được pin và kiểm tra integrity.
- Test runner và tool version được quản lý.
- Kết quả được liên kết với policy version.
- Test flaky được xử lý, không âm thầm retry đến khi xanh.
- Test không còn phù hợp phải có quyết định retire được audit.
- Coverage gap có owner và deadline.

Không xóa negative test chỉ vì nó thường xuyên fail do policy sai. Sửa control hoặc fixture theo bằng chứng; không thay expected result để che regression.

## 29. Những sai lầm thường gặp

- **Chỉ có positive test:** chứng minh luồng hợp lệ chạy được nhưng không chứng minh boundary chặn được.
- **Chỉ có negative test:** policy có thể chặn tất cả và làm pipeline không vận hành.
- **Thay nhiều điều kiện trong một test:** không biết rule nào thực sự được kiểm tra.
- **Không có near-miss:** wildcard hoặc substring match quá rộng không bị phát hiện.
- **Dùng admin cho positive case:** không kiểm tra least privilege.
- **Coi timeout là deny:** test có thể chưa chạm tới policy engine.
- **Bỏ qua trạng thái inconclusive:** coverage bị thổi phồng.
- **Không kiểm tra side effect:** request bị deny nhưng artifact hoặc resource vẫn được tạo.
- **Không kiểm tra lại tại thời điểm deploy:** approval hoặc digest có thể thay đổi sau gate.
- **Dùng production secret/credential trong fixture:** test tạo thêm rủi ro thật.
- **Không lưu evidence:** kết quả không thể audit hoặc tái lập.
- **Không chạy mutation/regression:** suite có thể pass dù policy bị nới lỏng.

## 30. Tiêu chí hoàn thành một bộ test allow/deny

Bộ test ranh giới tin cậy có thể xem là đủ cơ sở khi:

1. Mỗi policy quan trọng được chuyển thành điều kiện kiểm tra rõ ràng.
2. Mỗi control có positive case chứng minh luồng hợp lệ được phép.
3. Mỗi điều kiện bắt buộc có negative case tương ứng.
4. Có boundary và near-miss test cho identity, scope, digest và thời gian.
5. Source, workflow, runner, secret và dependency được bao phủ.
6. Artifact, signer, provenance và scanner gate được kiểm tra.
7. Exception, approval và deployment target được kiểm tra.
8. Failure mode và fail-open/fail-closed được xác minh.
9. Test harness phân biệt pass, fail, blocked và inconclusive.
10. Evidence gồm policy version, principal, request ID và decision reason.
11. Fixture chỉ dùng dữ liệu tổng hợp và credential sandbox.
12. Có cleanup, TTL và xác minh không còn resource test.
13. Mutation testing chứng minh suite phát hiện policy yếu đi.
14. Regression test được giữ cho lỗi đã từng xảy ra.
15. Coverage gap có owner, deadline và trạng thái rõ.
16. Test được chạy lại khi policy, workflow, runner hoặc trust boundary thay đổi.

Nếu không thể xác minh decision source hoặc side effect, đánh dấu test là inconclusive. Không báo control đạt chỉ dựa trên một command thất bại hoặc dashboard không hiển thị finding.

## 31. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ xây dựng test case và đánh giá control:

- **NIST SP 800-53A Rev. 5:** phương pháp đánh giá control bằng examine, interview và test.
- **NIST SP 800-115:** lập kế hoạch và thực hiện kiểm thử an ninh.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** kiểm chứng quy trình phát triển, build và release.
- **NIST SP 800-207, Zero Trust Architecture:** xác minh identity và quyền theo ngữ cảnh.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro workflow, runner, token, artifact và deployment.
- **SLSA:** xác minh builder và provenance của artifact.
- **in-toto Attestation Framework:** kiểm tra bằng chứng các bước supply chain.
- **MITRE ATT&CK:** xây dựng tình huống và detection test dựa trên kỹ thuật tấn công.
- **Open Policy Agent documentation:** viết và kiểm thử policy decision khi tổ chức sử dụng OPA.

Cú pháp policy, reason code và khả năng test phụ thuộc nền tảng CI/CD, IAM, registry và verifier. Hãy kiểm tra tài liệu hiện hành và chạy test trong sandbox. Mục tiêu là chứng minh cả luồng hợp lệ lẫn luồng vượt quyền đều có kết quả dự kiến, có bằng chứng và có thể lặp lại sau mỗi thay đổi.
