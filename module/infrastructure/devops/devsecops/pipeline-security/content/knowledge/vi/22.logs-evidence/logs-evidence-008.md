# Cảnh báo hành vi bất thường thay vì chỉ báo mọi lần chạy thất bại

Một pipeline CI/CD thất bại có thể do lỗi test, timeout, dependency registry tạm ngừng hoặc runner hết tài nguyên. Những sự kiện này quan trọng cho vận hành nhưng không phải lúc nào cũng là sự cố bảo mật. Ngược lại, một lần chạy thành công vẫn có thể đáng ngờ nếu actor lạ truy cập secret, workflow đột ngột yêu cầu quyền ghi, runner kết nối đến host chưa từng dùng, artifact được publish từ nhánh không được phép hoặc bước deploy bỏ qua approval. Nếu hệ thống chỉ gửi cảnh báo khi job thất bại, các hành vi nguy hiểm nhưng hoàn tất thành công có thể không được phát hiện.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xây dựng cảnh báo dựa trên hành vi và ngữ cảnh của pipeline. Phát hiện cần xem ai hoặc workload nào thực hiện hành động, repository/workflow nào bị tác động, quyền nào được dùng, runner và network có thay đổi không, artifact nào được tạo và môi trường nào được triển khai. Kết hợp baseline, tương quan nhiều sự kiện và mức độ quan trọng của tài sản để phát hiện bất thường có ý nghĩa. Mục tiêu là cảnh báo về hành động có rủi ro và yêu cầu điều tra cụ thể, không biến mọi lỗi vận hành thành cảnh báo an ninh.

## 1. Phân biệt lỗi vận hành với hành vi bất thường

Lỗi vận hành mô tả một bước không hoàn thành như mong đợi. Hành vi bất thường mô tả một hành động, danh tính, quyền hoặc luồng dữ liệu lệch khỏi quy tắc tin cậy đã thiết lập. Hai nhóm có thể trùng nhau, nhưng không nên đánh đồng.

| Sự kiện | Có thể là lỗi vận hành | Có thể là tín hiệu bảo mật |
|---|---|---|
| Test thất bại | Regression hoặc môi trường test không ổn định | Test bị bỏ qua, bị sửa kết quả hoặc job bảo mật bị vô hiệu hóa bất thường |
| Runner timeout | Thiếu tài nguyên hoặc lỗi hạ tầng | Runner bị chiếm, bị cô lập mạng hoặc tiến trình bị dừng có chủ đích |
| Workflow bị hủy | Người dùng dừng nhầm hoặc timeout | Actor không thường lệ hủy scan/approval trước bước phát hành |
| Publish thất bại | Registry không sẵn sàng | Token bị thu hồi, quyền publish bị thay đổi hoặc registry từ chối nội dung bất thường |
| Build thành công | Kết quả bình thường | Build từ fork/nhánh lạ, runner lạ, quyền mới hoặc dependency được tải từ nguồn ngoài allowlist |
| Deploy thành công | Release bình thường | Deploy ngoài cửa sổ, không có approval, digest không khớp hoặc actor dùng danh tính bất thường |

Không nên gửi một cảnh báo bảo mật cho mọi test fail. Tuy nhiên, cần phát hiện việc tắt test/security gate, thay đổi policy, bypass approval hoặc hủy workflow có chọn lọc. Một sự kiện thành công không đồng nghĩa với sự kiện đáng tin.

## 2. Xác định hành vi bình thường và ranh giới tin cậy

Phát hiện bất thường cần biết hoạt động hợp lệ của từng repository, workflow, runner pool và môi trường. Không có một baseline chung phù hợp cho mọi pipeline: workflow build tài liệu có thể chạy thường xuyên từ pull request, trong khi workflow ký artifact hoặc deploy production cần hiếm hơn và quyền chặt hơn.

Thiết lập baseline theo các chiều:

- **Danh tính:** user, service account, workload identity, issuer, audience và nhóm được phép kích hoạt workflow.
- **Nguồn:** repository, protected branch, tag, pull request source, workflow definition và commit được duyệt.
- **Quyền:** permission scope, secret reference, environment approval và role cloud/registry.
- **Runner:** pool, image digest, OS, architecture, label, vùng mạng và trạng thái ephemeral.
- **Network:** domain/endpoint, registry, package mirror, cloud API và vùng đích thường được truy cập.
- **Artifact:** loại, repository, digest, signing identity, provenance và quy trình promotion.
- **Deploy:** environment, lịch, approver, deployer identity, change/ticket và rollout pattern.
- **Thời gian:** tần suất, thời lượng, giờ hoạt động và quan hệ giữa các job theo loại workflow.

Baseline nên được xây dựng từ hoạt động đã được xác minh là hợp lệ, có owner và được review. Không tự động coi mọi hoạt động lặp lại là an toàn; nếu một hành vi độc hại diễn ra nhiều lần, baseline học từ dữ liệu chưa được kiểm chứng có thể hợp thức hóa nó.

## 3. Thu thập telemetry đủ ngữ cảnh

Một cảnh báo hữu ích cần có dữ liệu để trả lời ai làm gì, ở đâu, khi nào, bằng quyền nào và tác động đến artifact/môi trường nào. Chỉ ghi `job failed` hoặc `workflow completed` không đủ cho phân tích hành vi.

Các nguồn telemetry thường cần liên kết:

| Nguồn | Sự kiện nên thu thập | Trường liên kết quan trọng |
|---|---|---|
| CI platform | Workflow dispatch, run, attempt, job, step, cancel, rerun, permission change | Repository, workflow revision, run ID, attempt, actor, trigger |
| Source control | Branch/tag protection, PR approval, code owner, workflow file change, token use | Commit SHA, PR ID, actor, branch/ref, review event |
| Identity provider | OIDC token issuance, role assumption, login, MFA, credential revocation | Subject, issuer, audience, role, source IP, session ID |
| Secret manager | Secret read, version change, policy change, rotation, denied access | Secret reference, principal, workload, request ID, result |
| Runner/orchestrator | Runner provision, image, registration, job assignment, network and process metadata | Runner ID, image digest, pool, job/run ID, host identity |
| Network/proxy/DNS | Outbound connection, DNS lookup, denied request, unusual transfer | Runner/job identity, destination, port, bytes, timestamp |
| Registry/artifact store | Pull, push, overwrite, delete, tag move, attestation access | Repository, digest, tag, actor, run ID, operation |
| Deploy platform | Approval, rollout, rollback, policy evaluation, runtime image pull | Environment, digest, deployer, approver, change ID |

Chuẩn hóa timestamp theo UTC và dùng correlation ID để nối sự kiện từ CI, identity, runner, registry và deployment. Đồng bộ thời gian của hệ thống; nếu clock lệch, thứ tự sự kiện có thể sai và việc điều tra khó chính xác.

## 4. Các nhóm hành vi cần theo dõi

### Danh tính và nguồn kích hoạt

- User/service account mới hoặc ít khi dùng kích hoạt workflow nhạy cảm.
- Workflow release được chạy thủ công từ ref không được bảo vệ.
- Token/OIDC subject không khớp repository, workflow, branch hoặc environment được phép.
- Một danh tính truy cập nhiều repository hoặc project không liên quan trong thời gian ngắn.
- Workflow bị rerun, cancel hoặc dispatch lặp lại bởi actor không thường lệ.

### Quyền và secret

- Permission của workflow/job tăng từ read sang write hoặc thêm quyền quản trị.
- Job mới bắt đầu yêu cầu secret production hoặc token có scope rộng.
- Secret được đọc bởi workflow/runner chưa từng sử dụng secret đó.
- Nhiều secret khác nhau được truy cập trong một run mà không có nhu cầu đã phê duyệt.
- Secret manager policy, trust relationship hoặc OIDC audience bị thay đổi bất ngờ.
- Token bị dùng sau khi run kết thúc hoặc từ một nguồn không thuộc runner đã cấp token.

### Runner và môi trường thực thi

- Runner mới, image digest lạ hoặc pool không được phép chạy workflow release.
- Job nhạy cảm chạy trên self-hosted runner dùng chung với workload không tin cậy.
- Runner xuất hiện tiến trình, service, mount hoặc quyền hệ thống khác baseline.
- Runner không được hủy sau job tạm thời hoặc có workspace/cache tồn tại bất thường.
- Job release chạy trên architecture/region/network segment khác cấu hình được duyệt.

### Network và tải dependency

- Runner kết nối đến domain/IP chưa có trong allowlist hoặc domain mới đăng ký.
- Một job tải binary/script trực tiếp từ URL không thuộc registry được phê duyệt.
- Egress tăng đột ngột hoặc có truyền dữ liệu lớn đến endpoint không liên quan.
- DNS lookup, redirect hoặc proxy route thay đổi ngoài kế hoạch.
- Job scanner/build mở kết nối đến metadata endpoint hoặc mạng production không cần thiết.

### Artifact và triển khai

- Artifact được publish từ workflow/ref không được phép.
- Tag phát hành bị di chuyển hoặc artifact digest bị ghi đè/thay đổi.
- Attestation thiếu, chữ ký không hợp lệ hoặc subject digest không khớp.
- Cùng một release version được publish bởi nhiều producer run không có liên kết.
- Deploy dùng digest khác với digest đã qua gate hoặc không có decision record.
- Bypass approval, rollback hoặc thay đổi môi trường ngoài quy trình đã định.

## 5. Phát hiện dựa trên quy tắc và tương quan nhiều sự kiện

Một sự kiện đơn lẻ thường chưa đủ để kết luận có sự cố. Tương quan giúp phân biệt hành động bình thường với chuỗi hành động đáng ngờ.

Ví dụ chuỗi tín hiệu cần điều tra:

1. Workflow definition được thay đổi để thêm permission ghi.
2. Một actor ít khi dùng kích hoạt workflow từ ref không được bảo vệ.
3. Job nhận token có quyền rộng hoặc đọc secret mới.
4. Runner kết nối đến domain ngoài allowlist.
5. Artifact được publish mà không có provenance hợp lệ.
6. Một deployment production sử dụng digest vừa được tạo.

Từng sự kiện có thể có giải thích riêng, nhưng sự kết hợp trong cùng run hoặc cùng khoảng thời gian làm tăng mức rủi ro. Hệ thống phát hiện nên liên kết bằng run ID, attempt, runner ID, identity subject, artifact digest và deployment ID.

### Ví dụ quy tắc phát hiện khái niệm

```yaml
rule:
  id: release-workflow-unusual-credential-access
  description: Secret access outside the approved release workflow context
  match:
    event_type: secret.read
    secret_class: production
  context:
    require_repository: approved-release-repository
    require_workflow: protected-release-workflow
    require_environment: production
  alert_when:
    any:
      - workflow_not_in_allowlist
      - actor_not_expected_for_release
      - runner_pool_not_approved
      - oidc_subject_mismatch
  severity: high
  response: investigate_and_restrict_credential
```

Đây là ví dụ logic, không phải schema của một SIEM cụ thể. Cần ánh xạ event field thực tế, xác minh dữ liệu không thể bị job không tin cậy tự khai báo và thử rule trên log lịch sử trước khi bật cảnh báo production.

## 6. Đánh giá độ bất thường theo ngữ cảnh và mức quan trọng

Không phải mọi sai lệch baseline đều có mức rủi ro như nhau. Một runner mới dùng cho job tài liệu có thể chỉ cần xác minh; một runner lạ chạy job ký artifact production cần cảnh báo cao.

Đánh giá theo các yếu tố:

- Mức quan trọng của repository, artifact và environment.
- Quyền của actor/workload và secret mà job có thể đọc.
- Nguồn trigger và mức độ tin cậy của branch/ref.
- Tính mới của runner, image, network destination hoặc identity.
- Khả năng thực thi mã không tin cậy trong cùng context.
- Tác động có thể xảy ra nếu hành động thành công.
- Sự kết hợp với các sự kiện khác và lịch sử gần đây.

Một mô hình risk score có thể kết hợp severity của rule với asset criticality, privilege và confidence. Không nên để một điểm số tự động quyết định mọi trường hợp; với các hành động nhạy cảm như đọc secret production, ký artifact hoặc deploy, policy có thể yêu cầu xác minh/approval rõ ràng ngay cả khi anomaly score thấp.

## 7. Cảnh báo theo thay đổi quyền và cấu hình pipeline

Workflow file và cấu hình runner là một phần của bề mặt bảo mật. Cần theo dõi thay đổi có thể mở rộng quyền hoặc làm yếu gate:

- Thay đổi permission mặc định hoặc job token scope.
- Thêm secret vào environment/job mới.
- Thay runner label, image, container privilege hoặc volume mount.
- Thay đổi action/plugin reference hoặc reusable workflow revision.
- Tắt SAST/SCA/secret scan, đổi threshold hoặc bỏ required check.
- Thêm điều kiện skip, continue-on-error hoặc bypass approval.
- Thay protected branch, environment reviewer hoặc deployment policy.
- Thay registry destination, signing identity hoặc provenance requirement.

Liên kết thay đổi với pull request, reviewer, commit và policy. Một thay đổi được merge qua quy trình review vẫn có thể rủi ro; cảnh báo cần giúp reviewer hiểu tác động quyền và đường triển khai, không chỉ thông báo file YAML đã đổi.

## 8. Phát hiện bất thường ở hành vi runner

Runner là nơi mã pipeline thực thi và có thể tiếp cận token, secret, workspace, cache và network. Telemetry runner giúp phát hiện thay đổi trong môi trường thực thi.

Những tín hiệu có thể theo dõi:

- Runner registration hoặc deregistration ngoài quy trình provisioning.
- Image digest, boot configuration hoặc agent version thay đổi.
- Job đặc quyền được phân công cho runner pool không đúng.
- Process tree chứa executable không nằm trong toolchain được duyệt.
- Container chạy privileged, mount host path hoặc truy cập socket quản trị ngoài policy.
- Workspace/cache còn dữ liệu sau khi runner tạm thời kết thúc.
- Runner không gửi heartbeat hoặc log trong khi job vẫn được đánh dấu thành công.
- Một runner xử lý liên tiếp workload từ trust zone khác nhau.

Không thu thập toàn bộ nội dung process hoặc file có thể chứa secret. Chọn metadata đủ để nhận diện hành vi, giới hạn retention và quyền truy cập. Nếu cần điều tra sâu, bảo toàn snapshot/log theo quy trình sự cố và tránh làm lộ dữ liệu nhạy cảm trong alert.

## 9. Phát hiện bất thường trong truy cập secret và danh tính

Một số hành vi cần được coi là nhạy cảm dù request được cấp quyền thành công:

- Secret production được đọc bởi workflow không thuộc allowlist.
- OIDC token được yêu cầu từ branch/subject không phù hợp trust policy.
- Role cloud được assume từ runner hoặc repository chưa được phê duyệt.
- Secret được đọc nhiều lần hoặc từ nhiều job ngoài pattern thông thường.
- Credential được dùng sau khi job kết thúc hoặc từ IP/agent khác.
- Policy secret manager hoặc trust relationship bị sửa trước một lần publish/deploy.

Alert nên chứa secret reference đã khử giá trị, principal, workload/run ID, scope, thời điểm và kết quả. Không đưa secret value, token, authorization header hoặc private key vào alert. Nếu có khả năng credential đã bị truy cập trái phép, ưu tiên thu hồi/rotate và đánh giá các tài nguyên mà credential có thể truy cập.

## 10. Phát hiện bất thường trong network và luồng dữ liệu

Network telemetry có thể cho biết runner đang liên hệ với registry, package mirror, API cloud hay endpoint không mong đợi. Kết hợp DNS, proxy, firewall và runner metadata để biết kết nối nào thuộc job nào.

Các mẫu cần điều tra:

- Job build/scanner kết nối đến host không có trong allowlist.
- Một workflow bắt đầu truy cập dịch vụ nội bộ hoặc cloud metadata mà trước đây không cần.
- Lượng outbound data tăng đột ngột so với cùng loại job.
- Kết nối đến endpoint paste/file-sharing hoặc storage cá nhân không liên quan quy trình.
- Nhiều lần DNS lookup thất bại, redirect hoặc đổi endpoint bất thường.
- Runner truy cập registry ngoài namespace được phê duyệt.

Không kết luận exfiltration chỉ từ một kết nối mới. Xác minh owner, mục đích, thay đổi dependency và cấu hình. Tuy nhiên, nếu job có secret/credential và truyền dữ liệu lớn đến endpoint chưa được phê duyệt, nâng mức ưu tiên điều tra.

## 11. Phát hiện bất thường ở artifact, registry và deploy

Một build thành công chỉ nên được tin khi output khớp với nguồn và policy đã duyệt. Theo dõi:

- Publish ngoài workflow hoặc repository allowlist.
- Push/overwrite/delete trên tag hoặc digest của release đã tồn tại.
- Cùng version label nhưng digest thay đổi.
- Artifact không có SBOM, provenance hoặc chữ ký theo policy.
- Provenance subject không khớp digest trong registry.
- Builder identity hoặc source commit không được phép.
- Promote sang production không có decision record/approval tương ứng.
- Runtime image digest khác với digest trong deployment request.
- Rollback đến artifact bị thu hồi hoặc có cảnh báo compromise.

Các sự kiện registry cần được liên kết với producer run và deployment. Cảnh báo về tag thay đổi nên cung cấp digest cũ/mới, actor, repository và release/environment bị ảnh hưởng để nhóm xác định có cần chặn pull hoặc rollback hay không.

## 12. Giảm false positive và alert fatigue

Nếu mỗi sai lệch nhỏ đều tạo cảnh báo có mức khẩn cấp cao, đội ngũ sẽ khó nhận ra tín hiệu quan trọng. Tuning cần giảm nhiễu mà không xóa bỏ khả năng phát hiện.

- Bắt đầu ở chế độ quan sát để thu thập baseline và xem rule hoạt động trên dữ liệu thật.
- Tách cảnh báo vận hành khỏi cảnh báo bảo mật; route đến đúng owner.
- Dùng allowlist có owner, lý do và thời hạn; không tạo wildcard rộng chỉ để giảm alert.
- Gộp sự kiện liên quan theo run ID/attempt, runner, identity và digest.
- Đặt cooldown hoặc deduplication cho cùng một sự kiện lặp, nhưng giữ số lần và lịch sử.
- Điều chỉnh ngưỡng theo loại workflow và mức quan trọng của tài sản.
- Review false positive định kỳ cùng người sở hữu pipeline và security.
- Không suppress hành vi chỉ vì actor là admin; tài khoản đặc quyền cũng cần được giám sát.
- Đo tỷ lệ alert được xác nhận, thời gian triage và sự cố bị bỏ sót trong diễn tập.

Mọi ngoại lệ trong detection rule cần có owner, phạm vi, ngày hết hạn và bằng chứng. Một allowlist vĩnh viễn có thể trở thành lỗ hổng nếu runner, account hoặc endpoint bị chiếm quyền.

## 13. Phân loại cảnh báo và quy trình phản hồi

Phân loại theo tác động tiềm tàng và độ tin cậy của tín hiệu. Có thể dùng bốn mức nội bộ, miễn là định nghĩa rõ:

| Mức | Ví dụ | Phản hồi gợi ý |
|---|---|---|
| Critical | Secret production bị đọc từ workflow không tin cậy; artifact production bị thay digest; deploy trái phép | Kích hoạt incident response, hạn chế identity/runner, bảo toàn bằng chứng và đánh giá artifact/môi trường |
| High | Quyền job tăng bất thường, runner lạ chạy release, network egress đáng ngờ kết hợp credential | Điều tra ưu tiên, tạm dừng workflow hoặc revoke quyền theo policy |
| Medium | Thay đổi workflow/runner ngoài pattern nhưng có PR hợp lệ hoặc chưa rõ tác động | Xác minh với owner, review change và tăng giám sát |
| Low/Informational | Sai lệch baseline có giải thích, sự kiện policy hoặc thay đổi thông thường cần lưu | Ghi log, theo dõi xu hướng và không tạo incident khẩn cấp |

Alert cần nêu rõ hành động tiếp theo. Ví dụ, “runner lạ” chưa đủ; cần nêu runner ID, pool, job/run ID, repository, image digest, actor, quyền đang có và lý do bị coi là bất thường.

## 14. Playbook điều tra một cảnh báo CI/CD

Khi nhận cảnh báo:

1. Xác định alert ID, rule/version, severity, confidence và thời điểm.
2. Tìm CI run ID/attempt, workflow revision, repository, commit và actor.
3. Xác minh trigger, branch/ref, PR approval và thay đổi workflow gần nhất.
4. Kiểm tra workload identity, token issuance, secret access và permission scope.
5. Đối chiếu runner ID/image digest, process metadata, network/DNS và cache.
6. Kiểm tra artifact digest, registry operation, provenance, signing và deploy event.
7. Xác định hành động nào đã hoàn tất, dữ liệu/tài nguyên nào có thể bị truy cập và môi trường nào bị ảnh hưởng.
8. Nếu có dấu hiệu compromise, cô lập runner, dừng pipeline liên quan, revoke/rotate credential và bảo toàn log/artifact theo quy trình sự cố.
9. Ghi kết luận, owner, containment, khắc phục và detection tuning sau khi sự cố được xử lý.

Không xóa runner, cache hoặc artifact đáng ngờ trước khi bảo toàn bằng chứng cần thiết, trừ khi cần hành động khẩn cấp để ngăn tác động đang diễn ra. Ghi lại hành động containment và thời điểm thực hiện.

## 15. Thiết kế alert có thể hành động

Một alert hữu ích cần chứa ngữ cảnh tối thiểu để analyst bắt đầu điều tra mà không phải tìm thủ công qua nhiều hệ thống.

Trường nên có:

- Alert/rule ID, phiên bản rule, severity, confidence và lý do kích hoạt.
- Thời điểm UTC, nguồn telemetry và correlation ID.
- Repository/project, workflow ID/revision, run ID/attempt/job.
- Actor/workload identity, issuer/audience và quyền liên quan.
- Runner ID/pool/image digest và network destination nếu có.
- Secret reference đã khử giá trị, artifact digest hoặc environment bị ảnh hưởng.
- Baseline so sánh và sự kiện liên quan trước/sau.
- Link đến log/report gốc với quyền truy cập phù hợp.
- Hành động đề xuất, owner/queue và SLA triage.

Không đưa secret value, token, private key, raw request chứa dữ liệu nhạy cảm hoặc code snippet không cần thiết vào notification. Alert nên tham chiếu đến kho bằng chứng được bảo vệ.

## 16. Ví dụ luồng phát hiện và xử lý

```mermaid
flowchart TD
    A[Collect CI, identity, runner, network, registry and deploy events] --> B[Normalize timestamps and identities]
    B --> C[Correlate by run, attempt, runner and digest]
    C --> D[Compare with approved baseline and policy]
    D --> E{Suspicious behavior?}
    E -->|No| F[Retain telemetry and update baseline under review]
    E -->|Yes| G[Enrich alert with asset and privilege context]
    G --> H[Route to responsible owner/SOC]
    H --> I{Potential compromise?}
    I -->|No| J[Validate change and tune rule with expiry]
    I -->|Yes| K[Contain runner/identity and preserve evidence]
    K --> L[Investigate artifacts, secrets and deployments]
    L --> M[Remediate and verify clean state]
    M --> N[Update detection and audit record]
```

Baseline chỉ được cập nhật sau khi owner xác minh hoạt động mới là hợp lệ. Không tự động học từ mọi sự kiện để tránh biến hành vi độc hại thành hành vi bình thường.

## 17. Checklist cảnh báo hành vi bất thường

- [ ] Có baseline riêng theo repository, workflow, runner pool và environment quan trọng.
- [ ] CI run, identity, secret manager, runner, network, registry và deploy events được liên kết.
- [ ] Timestamp UTC, run ID/attempt, runner ID, artifact digest và correlation ID được chuẩn hóa.
- [ ] Theo dõi actor/trigger, workflow change, permission escalation và bypass.
- [ ] Theo dõi secret access, OIDC subject/audience và role assumption bất thường.
- [ ] Theo dõi runner image/pool/process/network và cleanup bất thường.
- [ ] Theo dõi egress, DNS, registry access và tải binary ngoài allowlist.
- [ ] Theo dõi publish/overwrite/tag move, provenance mismatch và deploy digest không khớp.
- [ ] Cảnh báo được phân loại theo asset criticality, privilege, exposure và confidence.
- [ ] Lỗi vận hành thông thường được route riêng; hành vi nguy hiểm có thể được phát hiện dù run thành công.
- [ ] Rule được thử trên dữ liệu lịch sử hoặc chế độ quan sát trước khi bật enforcement.
- [ ] Allowlist/suppression có owner, lý do, phạm vi và ngày hết hạn.
- [ ] Alert chứa ngữ cảnh, bằng chứng tham chiếu và hành động tiếp theo nhưng không lộ secret.
- [ ] Có playbook containment, credential rotation, artifact quarantine và evidence preservation.
- [ ] Định kỳ đo false positive, actionable rate, thời gian triage và kết quả diễn tập.

## 18. Hồ sơ cần lưu để kiểm toán

Với mỗi cảnh báo hoặc quyết định không cảnh báo, lưu:

1. **Detection:** alert ID, rule/version, severity, confidence, điều kiện kích hoạt và thời điểm.
2. **Baseline/policy:** phạm vi baseline, phiên bản policy, allowlist, owner và lịch sử thay đổi.
3. **CI context:** platform, repository, workflow revision, run ID, attempt, job, trigger và commit.
4. **Identity/secret:** actor/workload, issuer/audience, role, secret reference đã khử giá trị và audit event.
5. **Runner/network:** runner ID, pool, image digest, process metadata, DNS/egress và destination.
6. **Artifact/deploy:** artifact digest, registry action, provenance/signature, environment, approver và runtime digest.
7. **Triage/response:** analyst, owner, kết luận, incident/ticket, containment, credential rotation và khắc phục.
8. **Tuning:** false positive rationale, rule change, suppression scope, approver và expiry.
9. **Retention:** log/report reference, digest, quyền truy cập, thời hạn lưu và hold liên quan.

Rà soát lại khi thay CI platform, runner architecture, identity provider, registry, network path hoặc quy trình deploy. Cảnh báo tốt tập trung vào thay đổi hành vi có ý nghĩa trong ranh giới tin cậy, liên kết được nhiều nguồn bằng chứng và chỉ rõ hành động tiếp theo. Mục tiêu là phát hiện cả hành vi nguy hiểm trong lần chạy thành công, đồng thời giữ lỗi vận hành thông thường ở đúng luồng xử lý.
