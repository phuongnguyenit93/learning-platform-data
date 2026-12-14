# Cập nhật tài liệu, bài kiểm chứng và hướng dẫn cho đội phát triển

Trong module **DEVSECOPS_PIPELINE_SECURITY**, tài liệu là một phần của hệ thống kiểm soát pipeline. Workflow, runner, identity, secret, dependency, artifact và deployment policy có thể thay đổi thường xuyên; nếu hướng dẫn cho đội phát triển không theo kịp, người dùng sẽ tiếp tục làm theo quy trình cũ, cấu hình sai hoặc bỏ qua bước bảo vệ. Một runbook lỗi thời có thể khiến incident responder thao tác nhầm. Một hướng dẫn secure coding không còn đúng với framework hiện tại có thể khuyến khích cách xử lý không an toàn. Một bài kiểm chứng không được cập nhật có thể cho kết quả pass dù control đã thay đổi.

Vì vậy, tài liệu cần được quản trị theo vòng đời tương tự code và policy: có owner, nguồn sự thật, phiên bản, điều kiện cập nhật, review, kiểm chứng và ngày đánh giá lại. Khi thay đổi một control hoặc quy trình CI/CD, đội thực hiện phải xác định tài liệu, bài lab, test case và hướng dẫn developer nào bị ảnh hưởng. Việc cập nhật không chỉ là sửa câu chữ; cần xác minh rằng ví dụ, lệnh, quyền, đường dẫn, screenshot, expected result và quy trình khôi phục vẫn đúng trong môi trường hiện tại.

Bài học trình bày cách duy trì tài liệu kỹ thuật và bài kiểm chứng để developer có thể áp dụng đúng các yêu cầu bảo vệ pipeline. Mục tiêu là giảm khoảng cách giữa policy được phê duyệt, cách pipeline thực thi và cách đội phát triển hiểu cũng như vận hành các control đó.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định tài liệu và bài kiểm chứng cần cập nhật khi pipeline/control thay đổi.
- Phân biệt policy chuẩn tắc, hướng dẫn triển khai, runbook, tutorial và evidence.
- Thiết lập owner, reviewer, nguồn sự thật, version và lịch review cho từng tài liệu.
- Cập nhật ví dụ workflow, permission, identity, secret, dependency và deployment theo cấu hình hiện hành.
- Thiết kế bài kiểm chứng có mục tiêu, prerequisite, expected result và negative case rõ ràng.
- Xác minh lệnh, code sample, template và hướng dẫn trong môi trường thử nghiệm an toàn.
- Quản lý thay đổi tài liệu bằng pull request, review và release note.
- Phát hiện nội dung lỗi thời, mâu thuẫn, trùng lặp hoặc không còn được sử dụng.
- Đo mức độ sử dụng, tỷ lệ thành công và hiệu quả của tài liệu đối với đội phát triển.

## 1. Vì sao phải cập nhật tài liệu cùng với control?

Một control chỉ có hiệu quả khi những người cần tuân thủ hiểu được yêu cầu và có hướng dẫn đủ chính xác để thực hiện. Nếu policy yêu cầu workload identity nhưng tutorial vẫn hướng dẫn tạo access key dài hạn, developer có thể làm theo tài liệu cũ để unblock công việc. Nếu runner image đổi nhưng runbook vẫn chỉ đến đường dẫn tool cũ, incident responder có thể mất thời gian hoặc chạy lệnh sai.

Các tình huống cần cập nhật:

- Workflow permission thay đổi từ quyền repository rộng sang quyền theo job.
- OIDC trust policy hoặc secret broker thay đổi claim, audience, scope hay TTL.
- Runner image, toolchain, shell hoặc cách cache thay đổi.
- Dependency policy thêm nguồn package được phép hoặc thay cách pin version.
- Artifact registry thay đổi namespace, immutable tag hoặc signing requirement.
- Scanner cập nhật rule, threshold, report schema hoặc cách triage.
- Deployment thêm approval, canary, rollback hoặc pre-deploy verification.
- Audit/evidence service thay đổi format, retention hoặc cách truy xuất.
- Incident response thay đổi quy trình quarantine runner hoặc thu hồi credential.
- Một bài lab, test fixture hoặc hướng dẫn đã dùng API/tool không còn hỗ trợ.

Tài liệu lỗi thời tạo ra một loại drift khác: control thực tế đã thay đổi nhưng hành vi của con người vẫn dựa trên hướng dẫn cũ. Vì vậy, mỗi change có ảnh hưởng tới developer phải xem xét cả technical control và nội dung hướng dẫn.

## 2. Phân loại tài liệu cần quản lý

Không phải mọi nội dung đều có cùng mục đích hoặc yêu cầu phê duyệt. Phân loại giúp chọn owner, mức kiểm soát và chu kỳ review phù hợp.

| Loại tài liệu | Mục đích | Ví dụ trong pipeline security |
|---|---|---|
| Policy/standard | Nêu yêu cầu bắt buộc và phạm vi áp dụng | Quy tắc branch protection, runner isolation, secret access. |
| Architecture/design | Giải thích thành phần, trust boundary và data flow | Sơ đồ CI control plane, identity broker và artifact registry. |
| Developer guide | Hướng dẫn thao tác hằng ngày | Cách dùng workflow template, pin action và xử lý scan finding. |
| Secure coding guide | Hướng dẫn tránh lỗi trong source/build script | Không nội suy input vào shell; quản lý dependency an toàn. |
| Runbook | Hướng dẫn xử lý tình huống vận hành | Runner compromise, secret leak, evidence collector outage. |
| Tutorial/lab | Bài thực hành có bước và expected result | Mô phỏng permission boundary hoặc provenance verification. |
| Reference/API | Mô tả schema, field, endpoint và contract | Evidence manifest, deployment request, scanner report. |
| Troubleshooting | Giúp chẩn đoán lỗi có kiểm soát | OIDC audience mismatch, artifact signature invalid. |
| FAQ/decision record | Giải thích lựa chọn và câu hỏi thường gặp | Vì sao workflow cần job-level permission. |
| Release/change note | Tóm tắt thay đổi và ảnh hưởng người dùng | Thay runner image hoặc required security gate. |

Một trang có thể kết hợp nhiều loại nội dung, nhưng phải phân biệt đâu là yêu cầu bắt buộc, đâu là khuyến nghị và đâu là ví dụ. Không để ví dụ tạm thời bị hiểu thành policy chính thức.

## 3. Xác định nguồn sự thật và thứ tự ưu tiên

Tài liệu nên phản ánh cấu hình có thẩm quyền. Khi các nguồn mâu thuẫn, người đọc cần biết nguồn nào quyết định.

Ví dụ về nguồn sự thật:

- Repository được bảo vệ chứa workflow template và policy-as-code.
- CI control plane chứa trạng thái workflow, runner group và environment protection.
- Identity provider/secret broker chứa trust policy và credential lease policy.
- Registry chứa artifact digest, signature và provenance.
- Scanner service chứa rule/profile version và report schema.
- Service catalog chứa owner, tier và môi trường của service.
- Change management system chứa approval và change record.
- Incident management system chứa quy trình và escalation contact.

Tài liệu nên liên kết tới nguồn sự thật thay vì sao chép các giá trị thường xuyên thay đổi. Nếu cần hiển thị một ví dụ, ghi rõ đó là ví dụ minh họa và nêu cách tra cứu giá trị hiện hành.

Khi hai tài liệu đưa ra hướng dẫn khác nhau:

1. Xác định nội dung là policy, implementation detail hay ví dụ.
2. Kiểm tra revision và owner của từng nguồn.
3. Đối chiếu với cấu hình/control plane hiện tại.
4. Ưu tiên policy/standard được phê duyệt và nguồn kỹ thuật có thẩm quyền.
5. Sửa tài liệu sai và ghi nhận link tới quyết định/change record.
6. Thông báo cho nhóm bị ảnh hưởng nếu hướng dẫn cũ có thể gây rủi ro.

Không giải quyết mâu thuẫn bằng cách chọn trang mới nhất theo ngày nếu trang đó không có owner hoặc chưa qua review.

## 4. Gắn owner và reviewer cho từng tài liệu

Mỗi tài liệu quan trọng cần có người chịu trách nhiệm về tính chính xác. Một trang không có owner thường bị bỏ quên khi hệ thống thay đổi.

Thông tin quản trị nên có:

- Document ID hoặc đường dẫn ổn định.
- Owner chịu trách nhiệm nội dung.
- Technical reviewer theo lĩnh vực.
- Security reviewer khi có thay đổi trust, permission hoặc control.
- Audience và phạm vi áp dụng.
- Source-of-truth links.
- Version/revision và ngày cập nhật.
- Last verified date và next review date.
- Trạng thái: draft, current, deprecated hoặc archived.
- Các tài liệu/test/lab phụ thuộc.

Phân vai tham khảo:

| Vai trò | Trách nhiệm |
|---|---|
| Author | Soạn hoặc cập nhật nội dung, dẫn nguồn và ghi thay đổi. |
| Document owner | Đảm bảo nội dung có audience, phạm vi và được review đúng hạn. |
| Technical reviewer | Kiểm tra lệnh, API, cấu hình và expected behavior. |
| Security reviewer | Kiểm tra permission, trust boundary, secret handling và policy. |
| Service owner | Xác nhận hướng dẫn phù hợp với cách service được build/deploy. |
| Enablement/training owner | Đảm bảo bài học, lab và onboarding khớp tài liệu. |

Một người có thể giữ nhiều vai trò với tài liệu rủi ro thấp. Với hướng dẫn có thể cấp production privilege hoặc thay đổi security control, nên có review độc lập.

## 5. Xác định trigger cập nhật

Không nên chỉ dựa vào lịch review định kỳ. Nhiều thay đổi cần cập nhật tài liệu ngay trước khi developer hoặc operator sử dụng lại hướng dẫn.

Các trigger thường gặp:

- Pull request thay đổi workflow template, policy hoặc reusable workflow.
- Change record thay đổi runner image, permission, identity hoặc secret flow.
- API/schema/tool version bị deprecate hoặc đổi behavior.
- Incident hoặc postmortem phát hiện hướng dẫn gây nhầm lẫn.
- Developer feedback báo lệnh không chạy hoặc expected result không đúng.
- Bài lab thất bại do môi trường/tool version thay đổi.
- Security review phát hiện ví dụ không an toàn.
- Scanner/rule update làm thay đổi cách phân loại finding.
- New service/environment cần thêm hướng dẫn hoặc ownership.
- Review định kỳ phát hiện link hỏng, nội dung trùng hoặc chưa có người xác nhận.

Mỗi change có thể tạo danh sách tài liệu bị ảnh hưởng. Ví dụ, thay OIDC trust policy cần rà soát architecture, developer guide, deployment tutorial, troubleshooting và negative test. Không chỉ sửa một trang tổng quan rồi giả định mọi hướng dẫn downstream tự cập nhật.

## 6. Impact analysis cho tài liệu

Trước khi sửa, xác định ai sử dụng nội dung, bước nào phụ thuộc và rủi ro nếu thông tin sai.

Một impact analysis nên trả lời:

- Thành phần kỹ thuật nào thay đổi?
- Tài liệu nào mô tả thành phần hoặc quy trình đó?
- Có code sample, command, screenshot, schema hoặc link nào bị ảnh hưởng?
- Bài lab/test case nào dùng cùng cấu hình?
- Nhóm nào đang dùng hướng dẫn này?
- Có service/environment nào có ngoại lệ riêng?
- Hướng dẫn cũ có thể dẫn tới lộ secret, cấp quyền quá rộng hoặc deploy sai không?
- Cần cập nhật trước, đồng thời hay sau khi rollout kỹ thuật?
- Có cần migration guide hoặc thông báo deprecation?
- Cách xác nhận developer đã nhận được thay đổi là gì?

Ưu tiên cập nhật nội dung có rủi ro vận hành/bảo mật cao trước khi bật control mới hoặc loại bỏ cách cũ. Nếu control đã được triển khai khẩn cấp, phát hành hướng dẫn tạm thời có owner và expiry rồi thay bằng tài liệu chuẩn sau.

## 7. Quản lý tài liệu như code

Tài liệu quan trọng nên được review qua quy trình có lịch sử thay đổi. Doc-as-code giúp phát hiện diff, yêu cầu owner review, chạy link/lint checks và liên kết nội dung với release.

Thực hành:

- Lưu tài liệu trong repository hoặc hệ thống có version history.
- Dùng pull request cho thay đổi có tác động.
- Bảo vệ đường dẫn policy/security bằng reviewer phù hợp.
- Giữ commit history và link tới change/issue.
- Dùng format có thể review bằng diff.
- Kiểm tra link, heading, code fence và metadata tự động.
- Lưu hình ảnh/sơ đồ cùng version hoặc dùng link ổn định.
- Gắn tài liệu với release tag khi cần tái dựng trạng thái lịch sử.
- Không force-push hoặc rewrite history của evidence đã được phê duyệt.

Không phải mọi typo đều cần quy trình phê duyệt nặng. Có thể phân loại thay đổi editorial và thay đổi kỹ thuật, nhưng thay đổi trong command, permission, policy, expected result hoặc security advice cần technical review.

## 8. Cấu trúc chuẩn cho developer guide

Một hướng dẫn thao tác nên trả lời rõ ai cần làm gì, trong điều kiện nào và kiểm tra kết quả ra sao.

Khung đề xuất:

1. Mục đích và audience.
2. Phạm vi áp dụng và trường hợp không áp dụng.
3. Prerequisite, quyền và tool version.
4. Source of truth và link liên quan.
5. Các bước thực hiện.
6. Ví dụ tối thiểu và cấu hình hoàn chỉnh khi cần.
7. Expected result sau từng bước.
8. Negative case và hành vi bị từ chối.
9. Troubleshooting và escalation.
10. Cleanup/rollback.
11. Security considerations.
12. Owner, version và ngày kiểm chứng.

Hướng dẫn không nên chỉ liệt kê lệnh. Cần giải thích lệnh tác động tới tài nguyên nào, dùng identity nào và có thể tạo side effect gì. Nếu một lệnh có quyền ghi hoặc xóa, ghi rõ prerequisite và cách kiểm tra target trước khi chạy.

## 9. Cập nhật ví dụ workflow và code sample

Code sample thường được sao chép trực tiếp vào repository. Một ví dụ sai có thể lan rộng hơn một đoạn mô tả sai.

Trước khi phát hành ví dụ:

- Xác minh cú pháp với phiên bản tool/runner được hỗ trợ.
- Pin action/plugin/module theo revision đã review khi phù hợp.
- Dùng permission tối thiểu và chỉ cấp quyền ở job cần thiết.
- Không đặt secret thật, token hoặc private key trong ví dụ.
- Không dùng credential dài hạn nếu có workload identity.
- Không nội suy input không tin cậy vào shell hoặc expression.
- Đặt placeholder rõ ràng và giải thích cách lấy giá trị thực.
- Nêu target/environment của ví dụ.
- Ghi expected output và lỗi có thể gặp.
- Chạy thử trong repository/lab không có quyền production.

Không dùng chuỗi placeholder trông giống credential hợp lệ. Dùng tên như EXAMPLE_TOKEN hoặc SECRET_REFERENCE và ghi rõ phải lấy từ secret manager/broker. Không đưa hostname/account thật nếu không cần thiết cho bài học.

### Ví dụ workflow an toàn cần thể hiện

- Workflow/job permission được khai báo rõ.
- Action/tool được pin theo policy.
- Checkout không lưu credential nếu không cần.
- Build/test job không có production secret.
- Deployment dùng identity riêng.
- Approval và artifact digest được xác minh.
- Input được truyền như data, không ghép thành command.
- Evidence/report được lưu và gắn với run/commit.
- Cleanup và revoke được mô tả cùng giới hạn của cleanup hook.

Một code sample phải có ngữ cảnh. Nếu nó là pseudocode hoặc placeholder, ghi rõ và không trình bày như cấu hình production đã được kiểm chứng.

## 10. Cập nhật bài kiểm chứng và lab

Bài kiểm chứng cần chứng minh người học hiểu và có thể thực hiện control, không chỉ nhớ thuật ngữ.

Một lab nên có:

- Learning objective và control ID.
- Môi trường thử nghiệm và phạm vi quyền.
- Prerequisite/tool version.
- Fixture/input đã chuẩn bị.
- Step-by-step procedure.
- Expected result cho từng bước.
- Negative case chứng minh hành vi bị chặn.
- Evidence cần thu thập.
- Cách reset/cleanup.
- Tiêu chí hoàn thành.
- Hướng dẫn khi kết quả khác mong đợi.

Không dùng production credential hoặc dữ liệu thật trong lab thông thường. Dùng sandbox, test account, synthetic data và credential ngắn hạn. Nếu bài cần mô phỏng privileged action, tạo target giả lập hoặc môi trường riêng có giới hạn.

### Positive và negative test

Positive test xác nhận cấu hình hợp lệ hoạt động. Negative test xác nhận hành vi không được phép bị từ chối.

Ví dụ cho identity federation:

- Positive: workflow được allowlist, đúng audience và ref nhận được token giới hạn.
- Negative: fork PR, subject sai hoặc audience sai bị broker từ chối.
- Evidence: issuance record, deny reason, token claims đã redacted và audit event.

Ví dụ cho artifact provenance:

- Positive: artifact digest và attestation khớp policy.
- Negative: digest sai, signer không được tin cậy hoặc subject mismatch bị chặn.
- Evidence: verification report và gate decision.

Một lab chỉ có positive test có thể chứng minh đường hợp lệ hoạt động nhưng không chứng minh boundary chặn được request sai.

## 11. Đồng bộ tài liệu với test automation

Khi có thể, biến các hướng dẫn có cấu trúc thành test tự động để giảm drift.

Ví dụ:

- Validate YAML/JSON snippet theo schema.
- Kiểm tra action/module reference đã pin.
- Chạy shellcheck hoặc lint phù hợp trên script mẫu.
- Chạy unit test cho policy snippet.
- Xác minh link và anchor.
- Kiểm tra code fence đóng/mở và metadata bắt buộc.
- Chạy lab smoke test trên runner sandbox.
- So sánh expected output với output thực tế.
- Quét ví dụ để phát hiện secret hoặc endpoint nhạy cảm.

Không tự động thực thi mọi command trong tài liệu. Test phải chạy trong sandbox với quyền tối thiểu, input cố định và timeout. Các bước có side effect cần được mô phỏng hoặc dùng test target riêng.

## 12. Kiểm chứng lệnh và prerequisite

Lệnh trong runbook/tutorial cần được thử trên phiên bản hệ điều hành, shell và tool phù hợp.

Mỗi command sample nên nêu:

- Shell/OS được hỗ trợ.
- Tool name và version hoặc cách kiểm tra version.
- Quyền cần thiết.
- Working directory.
- Input và output.
- Có thay đổi state hay không.
- Cách kiểm tra trước/sau.
- Cách undo/cleanup nếu có.

Không giả định lệnh PowerShell, Bash và POSIX shell có cú pháp tương đương. Không dùng đường dẫn máy cá nhân hoặc token trong command sample. Nếu cần biến môi trường, mô tả cách set an toàn và không yêu cầu in toàn bộ environment để debug.

## 13. Cập nhật runbook và hướng dẫn xử lý sự cố

Runbook được dùng trong điều kiện áp lực thời gian. Nội dung cần rõ, có thứ tự, có điều kiện dừng và tránh lệnh gây tác động ngoài dự kiến.

Một runbook nên có:

- Trigger/triệu chứng và phạm vi.
- Severity/impact và người cần thông báo.
- Điều kiện an toàn trước khi thao tác.
- Cách xác minh identity và target.
- Lệnh chẩn đoán read-only trước.
- Decision point và điều kiện escalation.
- Hành động containment/mitigation.
- Cách bảo toàn log/evidence.
- Revoke/cleanup.
- Recovery/rollback.
- Post-incident verification.
- Owner và ngày kiểm chứng gần nhất.

Ưu tiên các bước read-only trước khi có thao tác ghi/xóa. Lệnh có thể revoke credential, terminate runner, đổi policy hoặc rollback deployment phải có xác nhận target và điều kiện sử dụng rõ ràng.

### Ví dụ: cập nhật runbook khi runner image đổi

1. Xác nhận image digest và phiên bản agent mới từ nguồn build có thẩm quyền.
2. Kiểm tra tool, shell, certificate store và log collector.
3. Cập nhật prerequisite và lệnh chẩn đoán.
4. Chạy lab với runner sandbox mới.
5. Cập nhật expected output và known issue.
6. Kiểm tra quy trình quarantine/replace runner.
7. Technical reviewer xác nhận; security reviewer kiểm tra trust/permission.
8. Phát hành tài liệu cùng change note của runner image.

Không chỉ thay số version trong trang nếu behavior, path hoặc cách xác thực cũng thay đổi.

## 14. Cập nhật secure coding và build guidance

Hướng dẫn developer nên phản ánh cách code được build, test, scan và đóng gói trong pipeline hiện hành.

Các chủ đề thường cần duy trì:

- Input validation và output encoding.
- Không ghép dữ liệu không tin cậy vào shell/SQL/template.
- Quản lý secret và workload identity.
- Pin dependency và kiểm tra nguồn package.
- Không chạy lifecycle script không cần thiết.
- Xử lý artifact theo digest và provenance.
- Tạo log hữu ích nhưng không lộ secret.
- Viết test cho authorization và error handling.
- Quản lý generated code và vendored dependency.
- Không tắt security check để unblock build.

Khi framework hoặc build tool thay đổi, ví dụ cần được kiểm tra lại. Một API bảo vệ input trong phiên bản trước có thể deprecated hoặc thay đổi semantics trong phiên bản mới. Tài liệu nên chỉ rõ phiên bản áp dụng và liên kết tới reference chính thức.

## 15. Cập nhật hướng dẫn dependency và artifact

Dependency guidance cần trả lời developer lấy package từ đâu, pin thế nào, xử lý advisory ra sao và artifact được xác minh bằng cách nào.

Nội dung cần có:

- Registry/package source được phép.
- Lockfile và version constraint.
- Cách review dependency update.
- Cách xử lý transitive dependency.
- Cách đọc SCA finding và xác định reachability.
- Quy trình exception có expiry.
- Cách tạo SBOM và liên kết với artifact digest.
- Cách kiểm tra signature/provenance.
- Quy tắc immutable tag và promotion.
- Cách tránh tải lại artifact khác với artifact đã scan.

Không hướng dẫn developer bỏ lockfile hoặc dùng tag mutable để giải quyết lỗi build. Nếu cần update package, tạo thay đổi có review, test và evidence.

## 16. Cập nhật hướng dẫn secret và identity

Secret/identity guidance có rủi ro cao vì nội dung sai có thể khiến credential bị lưu lâu dài hoặc cấp cho workflow không tin cậy.

Hướng dẫn cần giải thích:

- Khi nào dùng workload identity/federation.
- Issuer, audience và subject claim lấy từ đâu.
- Cách yêu cầu lease/token ngắn hạn.
- Scope, TTL và renewal policy.
- Cách truyền secret tới process cần dùng.
- Cách tránh log, command line, artifact và cache.
- Cách revoke và xác minh revoke.
- Hành vi khi job cancel, timeout hoặc runner crash.
- Quy trình xử lý credential bị lộ.
- Break-glass và hậu kiểm.

Không để ví dụ yêu cầu developer copy secret vào repository variable nếu cơ chế JIT đã được cung cấp. Nếu vẫn còn hệ thống legacy, ghi rõ phạm vi ngoại lệ, owner, rotation plan và thời điểm chuyển đổi.

## 17. Cập nhật hướng dẫn release và deployment

Developer cần biết điều kiện để artifact được publish và deploy. Tài liệu nên mô tả các gate theo đúng thứ tự và chỉ ra nguồn quyết định.

Nội dung nên có:

- Source branch/ref và review requirement.
- Build identity và workflow revision.
- Scan scope, threshold và cách triage.
- Artifact digest, SBOM, provenance và signature.
- Approval/change record.
- Target/environment mapping.
- JIT deployment credential và scope.
- Canary/staged rollout.
- Post-deploy verification.
- Rollback/roll-forward và evidence.

Không mô tả gate chỉ bằng một badge xanh hoặc trạng thái success chung. Giải thích gate nào đã chạy, subject nào được kiểm tra và điều kiện nào còn phải đáp ứng trước deployment.

## 18. Versioning, deprecation và tương thích

Tài liệu cần giúp người dùng biết hướng dẫn nào hiện hành và khi nào cách cũ không còn được hỗ trợ.

Quản lý:

- Version hoặc revision rõ ràng.
- Effective date cho policy/standard.
- Deprecation date và removal date cho cách cũ.
- Migration path và mapping giữa phiên bản.
- Compatibility notes theo runner/tool/API.
- Link tới release note và change record.
- Trạng thái current/deprecated/archived.

Khi thay workflow template hoặc API, có thể cần giai đoạn chuyển tiếp. Trong thời gian đó, ghi rõ phiên bản nào được phép, điều kiện bảo vệ và deadline. Không duy trì hai cách làm song song vô thời hạn nếu một cách đã có rủi ro.

### Deprecation notice tối thiểu

Một thông báo deprecation nên nêu:

- Thành phần/cách làm bị deprecate.
- Lý do và rủi ro.
- Phiên bản thay thế.
- Các bước migration.
- Thời hạn hỗ trợ và ngày ngừng.
- Người hỗ trợ/escalation.
- Cách xác minh đã chuyển đổi thành công.

## 19. Review nội dung theo mức rủi ro

Không cần cùng một vòng review cho mọi thay đổi. Mức review nên tương xứng với tác động nếu hướng dẫn sai.

| Mức | Nội dung thay đổi | Review đề xuất |
|---|---|---|
| Editorial | Chính tả, format, link không ảnh hưởng hành vi | Document owner hoặc peer review. |
| Technical | Command, API, tool version, expected output | Technical reviewer chạy thử. |
| Security-sensitive | Permission, secret, identity, policy, trust boundary | Technical + security reviewer độc lập. |
| Operationally critical | Incident runbook, production rollback, key recovery | Owner vận hành, security và người chịu trách nhiệm dịch vụ. |

Review phải kiểm tra cả phần bị xóa. Việc xóa một cảnh báo, prerequisite hoặc negative case có thể làm hướng dẫn nguy hiểm hơn dù phần thêm mới đúng.

## 20. Kiểm tra link, ví dụ và hình ảnh

Link hỏng hoặc screenshot cũ có thể khiến người đọc đi theo quy trình sai.

Kiểm tra:

- Link nội bộ trỏ tới trang còn tồn tại và đúng phiên bản.
- Link ngoài dùng domain chính thức và không chuyển qua URL không tin cậy.
- Anchor/heading còn khớp.
- Screenshot không chứa token, email cá nhân hoặc dữ liệu production.
- UI screenshot phản ánh phiên bản hiện tại; nếu không, ghi rõ.
- Code block có ngôn ngữ và fence đúng.
- Placeholder được giải thích.
- Hình/sơ đồ có text thay thế hoặc caption đủ ngữ cảnh.
- Nội dung không phụ thuộc vào một màu hoặc biểu tượng duy nhất để truyền đạt trạng thái.

Không để screenshot chứa secret hoặc nội dung nhạy cảm chỉ vì đó là môi trường thử nghiệm. Dùng dữ liệu giả và account test.

## 21. Rollout tài liệu và thông báo cho developer

Thay đổi tài liệu có thể cần rollout giống thay đổi kỹ thuật, đặc biệt khi hướng dẫn cũ không còn an toàn.

Quy trình:

1. Hoàn tất technical change hoặc xác định ngày hiệu lực.
2. Cập nhật policy, guide, runbook, lab và FAQ liên quan.
3. Review nội dung và chạy validation.
4. Phát hành tài liệu cùng change/release note.
5. Thông báo audience qua kênh chính thức.
6. Cập nhật onboarding/template để người mới nhận hướng dẫn mới.
7. Đánh dấu trang cũ deprecated và liên kết sang trang thay thế.
8. Theo dõi feedback, lỗi thao tác và adoption.
9. Gỡ nội dung cũ khi hết thời gian chuyển tiếp.

Với thay đổi có nguy cơ cao, có thể cần banner hoặc notice trên trang cũ để ngăn người dùng copy hướng dẫn lỗi thời. Không xóa ngay tài liệu cũ nếu cần lịch sử audit; chuyển trạng thái archived và giữ link tới phiên bản thay thế.

## 22. Đo hiệu quả của tài liệu

Page view không đủ để kết luận tài liệu hữu ích. Cần kết hợp usage, task success, feedback và security outcome.

Chỉ số gợi ý:

- Tỷ lệ task hoàn tất theo hướng dẫn.
- Tỷ lệ lab pass ở lần đầu và sau khi xem hướng dẫn.
- Số lần mở ticket do thiếu/khó hiểu tài liệu.
- Tỷ lệ lỗi do dùng command/config cũ.
- Thời gian từ technical change tới tài liệu được cập nhật.
- Số tài liệu quá hạn review.
- Số link hỏng và code sample validation failure.
- Tỷ lệ developer dùng workflow template hiện hành.
- Số exception phát sinh do hướng dẫn không rõ.
- Tỷ lệ feedback được xử lý và thời gian xử lý.
- Số incident/postmortem có nguyên nhân liên quan đến tài liệu.

Phân tích theo audience, service, loại tài liệu và mức rủi ro. Một tài liệu ít lượt xem có thể vẫn quan trọng nếu chỉ được dùng trong incident hiếm. Không xóa runbook quan trọng chỉ vì page view thấp.

## 23. Thu thập feedback có cấu trúc

Feedback nên giúp owner biết nội dung nào sai, thiếu hoặc khó thực hiện.

Thông tin nên thu:

- Trang/section và revision.
- Vai trò người dùng và task đang làm.
- Môi trường/tool version.
- Bước gây lỗi hoặc gây hiểu nhầm.
- Expected result và actual result.
- Error message đã redacted.
- Mức độ ảnh hưởng và workaround.
- Đề xuất sửa.

Không yêu cầu người dùng gửi secret, token, production log đầy đủ hoặc source code nhạy cảm qua form feedback. Nếu cần evidence, dùng hệ thống được phê duyệt và reference có quyền truy cập phù hợp.

Owner nên phân loại feedback thành bug nội dung, thiếu prerequisite, lỗi ví dụ, gap policy, usability hoặc request tính năng. Gắn issue và deadline cho nội dung có ảnh hưởng bảo mật.

## 24. Phát hiện và xử lý tài liệu lỗi thời

Tài liệu có thể stale ngay cả khi không có ai báo lỗi. Cần có cơ chế chủ động phát hiện.

Tín hiệu:

- Tool/API version đã hết hỗ trợ.
- Link trả lỗi hoặc redirect tới trang không còn đúng.
- Code sample không còn chạy trong CI sandbox.
- Screenshot không khớp UI hiện tại.
- Tên role, secret path, runner label hoặc registry namespace không còn tồn tại.
- Hướng dẫn mâu thuẫn với policy mới.
- Không có owner hoặc last verified date quá hạn.
- Trang không được tham chiếu nhưng vẫn chứa command đặc quyền.
- Postmortem cho thấy operator đã dùng bước lỗi thời.

Xử lý:

1. Đánh dấu nội dung nghi stale và xác định mức rủi ro.
2. Nếu có thể gây thao tác nguy hiểm, thêm notice tạm thời hoặc gỡ khỏi navigation theo quy trình.
3. Xác minh với source of truth.
4. Cập nhật hoặc thay thế.
5. Chạy lại lab/code sample.
6. Review và phát hành.
7. Lưu quan hệ supersedes và lịch sử.

Không sửa nội dung nhạy cảm chỉ dựa trên một báo cáo chưa xác minh. Nhưng cũng không để hướng dẫn nguy hiểm tiếp tục được trình bày như hiện hành trong khi chờ điều tra; dùng trạng thái cảnh báo có owner và thời hạn.

## 25. Quản lý tài liệu theo service và audience

Module bảo vệ pipeline có nhiều nhóm người dùng:

- Developer viết source và workflow.
- Build/release engineer quản lý build, artifact và promotion.
- Platform engineer quản lý runner, identity và control plane.
- Security engineer quản lý scanner, policy và risk exception.
- SRE/operations xử lý deployment, rollback và incident.
- Auditor/reviewer cần truy nguyên evidence.

Mỗi nhóm cần hướng dẫn theo nhiệm vụ, nhưng các tài liệu phải nhất quán về thuật ngữ, source of truth và control ID. Không tạo bản sao riêng cho từng team nếu nội dung giống nhau và không có lý do về quyền truy cập. Dùng trang chuẩn và liên kết tới phần liên quan; nếu có biến thể service-specific, ghi rõ phạm vi và owner.

## 26. Ví dụ checklist cập nhật tài liệu sau một thay đổi control

Giả sử workflow deployment chuyển từ static cloud key sang workload identity và secret broker. Danh sách cập nhật có thể gồm:

1. Architecture: cập nhật trust flow, issuer, audience và broker.
2. Policy: nêu điều kiện workload identity và scope tối thiểu.
3. Developer guide: hướng dẫn cấu hình workflow và request lease.
4. Example workflow: bỏ static key, thêm permission và identity flow.
5. Troubleshooting: thêm lỗi audience/subject mismatch và revoke failure.
6. Runbook: cập nhật xử lý token leak, job cancel và runner crash.
7. Lab: có positive/negative identity test và evidence expected.
8. FAQ: giải thích vì sao không lưu cloud key trong CI variable.
9. Migration note: nêu deadline và bước chuyển từ credential cũ.
10. Test automation: validate snippet và chạy lab smoke test.
11. Release note: ghi audience, ngày hiệu lực và owner hỗ trợ.
12. Deprecation: đánh dấu hướng dẫn static key cũ và cách thay thế.

Trước khi đóng change, kiểm tra tất cả tài liệu có cùng thuật ngữ, target, permission scope và TTL. Một trang không nên hướng dẫn token audience khác với policy hoặc ví dụ workflow.

## 27. Mẫu metadata quản trị tài liệu

Một record quản trị có thể dùng cấu trúc sau:

~~~yaml
document:
  id: pipeline-deployment-identity-guide
  title: Huong dan workload identity cho deployment
  owner: platform-security
  technical_reviewers:
    - platform-engineering
    - devsecops
  audience:
    - application-developers
    - release-engineers
  status: current
  version: 3
  last_verified: 2026-12-01
  next_review: 2027-03-01
  sources:
    - workflow-template-repository
    - identity-provider-policy
    - secret-broker-contract
  related_controls:
    - ID-FED-03
    - DEP-APP-08
  related_tests:
    - oidc-positive-negative-lab
    - deployment-lease-smoke-test
~~~

Đây là ví dụ minh họa. Identifier, owner và ngày cần lấy từ hệ thống quản lý thực tế. Metadata phải được validate bằng schema; không để nội dung do người dùng tùy ý nhập quyết định reviewer hoặc trạng thái phê duyệt.

## 28. Mẫu cấu trúc bài kiểm chứng

Một lab có thể dùng khung:

~~~text
Title:
Control ID:
Audience:
Objective:
Environment:
Prerequisites:
Required permissions:
Tool versions:
Input/fixtures:

Procedure:
  Step 1:
  Expected result:
  Evidence:
  Step 2:
  Expected result:
  Evidence:

Negative cases:
  Case:
  Expected denial:
  Evidence:

Cleanup:
Troubleshooting:
Completion criteria:
Owner:
Last verified:
~~~

Mỗi bước nên có expected result quan sát được. Nếu lab cần approval hoặc credential, mô tả rõ cách cấp trong sandbox và cách thu hồi. Không để lab tạo resource thật mà không có cleanup và owner.

## 29. Validation tự động cho tài liệu

Một pipeline docs có thể kiểm tra:

- Markdown lint và heading hierarchy.
- Link nội bộ, external link allowlist và anchor.
- YAML/JSON front matter theo schema.
- Code fence balance và language tag.
- Secret scanning trên toàn bộ tài liệu/sample.
- Placeholder chưa được giải thích.
- Command/code sample syntax trong sandbox.
- Workflow sample lint và permission policy.
- API/schema example compatibility.
- Hình ảnh có tồn tại và không vượt kích thước policy.
- Metadata owner, version và review date.

Validation tự động không thay thế technical review. Một command có thể hợp lệ cú pháp nhưng sai target hoặc yêu cầu quyền quá rộng. Cần người có chuyên môn kiểm tra semantics, security impact và expected behavior.

Nếu validator thất bại, báo rõ file, line/section và lý do. Không tự động sửa nội dung kỹ thuật bằng formatter nếu có thể thay đổi semantics của code sample.

## 30. Release note và change communication

Khi tài liệu thay đổi ảnh hưởng tới cách developer build/deploy, release note cần nói rõ điều gì thay đổi và người đọc phải làm gì.

Nội dung:

- Tóm tắt thay đổi.
- Audience bị ảnh hưởng.
- Ngày hiệu lực.
- Hành động bắt buộc hoặc khuyến nghị.
- Cách migration từ hướng dẫn cũ.
- Deadline/deprecation nếu có.
- Link tới tài liệu chuẩn và lab.
- Owner/contact để escalation.

Không chỉ gửi link tới một trang mới mà không nêu tác động. Với thay đổi bảo mật khẩn cấp, thông báo phải làm rõ hướng dẫn cũ nào cần ngừng dùng và bước an toàn tạm thời.

## 31. Checklist cập nhật tài liệu, bài kiểm chứng và hướng dẫn cho đội phát triển

- [ ] Tài liệu có owner, audience, phạm vi, version và last verified date.
- [ ] Source of truth được xác định; giá trị dễ đổi được liên kết thay vì sao chép tùy tiện.
- [ ] Change impact analysis liệt kê policy, guide, runbook, lab, FAQ và test liên quan.
- [ ] Tài liệu phân biệt yêu cầu bắt buộc, khuyến nghị, ví dụ và placeholder.
- [ ] Workflow/code sample đã kiểm tra cú pháp, tool version, permission và secret handling.
- [ ] Command có shell/OS, prerequisite, quyền, target, expected result và cleanup.
- [ ] Lab có objective, environment, positive/negative case, evidence và reset.
- [ ] Runbook có trigger, read-only checks, decision point, escalation, containment và recovery.
- [ ] Hướng dẫn dependency/artifact bao gồm pinning, registry, SBOM, digest và provenance.
- [ ] Hướng dẫn identity/secret bao gồm scope, TTL, safe delivery, revoke và failure handling.
- [ ] Hướng dẫn release/deploy khớp approval, security gate, target và post-deploy verification.
- [ ] Technical/security review phù hợp với mức rủi ro; thay đổi đặc quyền có reviewer độc lập.
- [ ] Link, screenshot, diagram và code fence được xác minh.
- [ ] Docs validation chạy trong sandbox với quyền tối thiểu; không thực thi command tùy ý từ nội dung.
- [ ] Deprecation có replacement, migration path, expiry và owner.
- [ ] Developer được thông báo về thay đổi có ảnh hưởng tới thao tác hoặc deadline.
- [ ] Feedback được phân loại, gắn issue và xử lý theo mức rủi ro.
- [ ] Có cơ chế phát hiện tài liệu stale và nội dung không còn owner.
- [ ] Metric đo task success, lab pass, ticket, stale docs và thời gian cập nhật.
- [ ] Lịch sử, release note và quan hệ supersedes được giữ để phục vụ audit.

Nếu một mục chưa đạt, ghi rõ tài liệu, audience, control bị ảnh hưởng, mức rủi ro, owner và thời hạn khắc phục. Ưu tiên cập nhật hướng dẫn có thể khiến developer lưu secret dài hạn, cấp quyền rộng, bỏ qua security gate hoặc triển khai artifact không được xác minh.

## Kết luận

Tài liệu, bài kiểm chứng và hướng dẫn developer phải thay đổi cùng nhịp với control của pipeline. Mỗi nội dung quan trọng cần owner, source of truth, version, trigger cập nhật và review phù hợp với rủi ro. Khi workflow, runner, identity, secret, scanner, registry hoặc deployment policy thay đổi, hãy phân tích ảnh hưởng tới developer guide, code sample, lab, runbook và troubleshooting; sau đó xác minh ví dụ và expected result trong môi trường an toàn. Quản lý deprecation, feedback, validation tự động và chỉ số task success giúp phát hiện nội dung stale trước khi nó dẫn tới thao tác sai. Khi hướng dẫn phản ánh đúng control đang có hiệu lực, đội phát triển có thể áp dụng yêu cầu bảo mật nhất quán và giảm lỗi vận hành trong CI/CD.
