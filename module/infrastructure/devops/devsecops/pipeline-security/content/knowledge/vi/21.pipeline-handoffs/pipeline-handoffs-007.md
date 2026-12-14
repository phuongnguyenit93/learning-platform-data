# Ngăn pipeline đặc quyền trở thành bên thực hiện thay yêu cầu không tin cậy

Một pipeline CI/CD có thể được cấp quyền đọc repository riêng tư, lấy secret, ký artifact, ghi registry hoặc triển khai production. Khi pipeline nhận yêu cầu từ một nguồn ít tin cậy, nó có nguy cơ trở thành **confused deputy**: một thành phần có quyền hợp lệ bị lợi dụng để thực hiện hành động mà caller không được phép tự làm. Ví dụ, pull request từ fork gửi một tham số yêu cầu deploy; webhook được xác thực bằng secret dùng chung yêu cầu broker triển khai một digest tùy ý; hoặc pipeline dùng chung nhận tên repository do caller cung cấp rồi dùng service account có quyền đọc toàn tổ chức.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần ngăn pipeline đặc quyền hành động chỉ dựa trên việc request đã được nhận hoặc token đã được xác thực. Hệ thống phải giữ nguyên danh tính và ngữ cảnh của caller, tự đánh giá authorization theo nguồn–hành động–đích, giới hạn capability được ủy quyền, xác minh artifact và yêu cầu approval độc lập khi cần. Mỗi job chỉ nhận quyền cần thiết cho đúng bước; pipeline nhận không được tự suy rộng quyền của service account sang mọi yêu cầu đến từ bên ngoài.

## 1. Hiểu mô hình confused deputy trong CI/CD

Confused deputy xuất hiện khi một thành phần có quyền cao thực hiện hành động theo yêu cầu của caller mà không kiểm tra caller có quyền yêu cầu hành động đó hay không. Thành phần trung gian có thể hoạt động đúng theo credential của nó nhưng vẫn vi phạm ranh giới quyền của tổ chức.

Ví dụ trong CI/CD:

- Một webhook receiver có token trigger production. Request hợp lệ về chữ ký nhưng đến từ repository thử nghiệm; receiver vẫn gọi pipeline deploy production.
- Một reusable workflow có quyền đọc nhiều repository. Caller truyền `repository` tùy ý và workflow dùng token của chính nó để checkout repository đó.
- Một pipeline xử lý pull request nhận secret ký artifact vì job dùng chung cho cả scan và release.
- Một broker có quyền deploy nhận `environment=production` từ payload mà không xác minh source identity hoặc approval.
- Pipeline downstream tin `success=true` và `artifact_url` do upstream gửi, rồi dùng credential riêng để tải và triển khai nội dung không được xác minh.

Trong các tình huống này, credential của deputy có thể hợp lệ. Lỗi nằm ở việc deputy không giới hạn hành động theo quyền của caller và chính sách của tài sản đích.

## 2. Xác định caller, deputy và tài sản đích

Trước khi thiết kế kiểm soát, xác định ba thành phần:

- **Caller:** user, repository, workflow, service hoặc hệ thống gửi yêu cầu. Caller có thể là mã không tin cậy, một workflow được review hoặc một workload identity.
- **Deputy:** pipeline, broker, reusable workflow, trigger service hoặc deployment controller có quyền thực hiện hành động thay caller.
- **Target:** repository, artifact, signing service, registry, cloud resource, namespace hoặc environment mà hành động sẽ tác động.

Không đồng nhất người khởi tạo với danh tính thực thi. Ví dụ, một user mở pull request có thể khiến CI job chạy; job sử dụng workload identity riêng; sau đó deployment controller dùng service account khác. Hồ sơ cần giữ được cả initiator, caller workflow, effective principal và target.

| Thành phần | Câu hỏi cần xác minh | Bằng chứng thường dùng |
|---|---|---|
| Caller | Ai gửi yêu cầu và từ nguồn nào? | User ID, repository/project ID, workflow ID, run ID/attempt, OIDC claims |
| Deputy | Thành phần nào sẽ dùng quyền để thực hiện? | Service identity, job identity, runner, workflow revision |
| Action | Hành động cụ thể là gì? | Trigger, checkout, read, publish, sign, promote, deploy, delete |
| Target | Hành động tác động đến tài sản nào? | Repository, artifact digest, registry namespace, environment/resource ID |
| Context | Điều kiện nào làm yêu cầu hợp lệ? | Protected ref, review, approval, policy revision, change ticket |

Nếu không thể xác định một trong các thành phần trên, không nên cho deputy thực hiện hành động nhạy cảm.

## 3. Authentication không thay thế authorization

Authentication xác minh danh tính hoặc nguồn gửi. Authorization quyết định danh tính đó được phép thực hiện hành động nào trên target nào trong điều kiện nào.

Một webhook HMAC hợp lệ chỉ cho biết request được ký bằng secret tương ứng. Nó không tự chứng minh repository nguồn được phép deploy production. Một OIDC token có issuer và audience đúng cũng chưa đủ nếu subject claim cho phép mọi workflow trong organization.

Quy trình authorization nên kiểm tra:

1. Principal đã được xác thực bằng cơ chế được phê duyệt.
2. Repository/project và workflow thuộc allowlist phù hợp.
3. Trigger/ref/source revision đáp ứng mức tin cậy yêu cầu.
4. Action được phép đối với caller đó.
5. Target cụ thể nằm trong phạm vi caller được phép yêu cầu.
6. Artifact hoặc dữ liệu đầu vào đã được xác minh.
7. Approval hoặc policy gate bổ sung đã đạt nếu cần.
8. Quyền của deputy chỉ đủ để thực hiện đúng hành động đã được duyệt.

Không dùng một kiểm tra `token_valid`, `signature_valid` hoặc `run_success` làm điều kiện duy nhất cho deploy, signing hoặc thay đổi hạ tầng.

## 4. Viết policy theo bộ ba nguồn–hành động–đích

Một cách hữu ích để ngăn confused deputy là mô hình hóa authorization theo bộ ba **source–action–target**, bổ sung điều kiện ngữ cảnh và giới hạn thời gian.

| Source identity | Action | Target | Điều kiện bổ sung |
|---|---|---|---|
| Repository ứng dụng trên protected branch | Build và scan | Runner CI cô lập | Workflow revision đã review |
| Release workflow đã xác minh | Request signing | Signing service | Digest và provenance hợp lệ |
| Release controller | Promote artifact | Registry release | Security gate pass, digest không đổi |
| Workload identity được phê duyệt | Deploy | Staging service | Artifact đã xác minh và policy staging đạt |
| Production release identity | Deploy | Production namespace cụ thể | Protected environment, approval và change record |
| Fork pull request | Lint/test/scan không secret | Runner tạm thời | Không có quyền ghi, ký hoặc deploy |

Không tạo policy kiểu “mọi repository trong organization được gọi mọi pipeline”. Nếu nhiều source được phép, liệt kê hoặc biểu diễn bằng nhóm có owner và điều kiện rõ. Với target động, dùng server-side mapping từ service/repository đã xác minh sang resource được phép; không cho caller tự chọn resource tùy ý.

## 5. Tránh ambient authority và quyền kế thừa quá rộng

Ambient authority là quyền có sẵn trong môi trường thực thi mà code có thể sử dụng dù không được truyền rõ cho tác vụ hiện tại. Trong CI/CD, quyền này có thể đến từ token mặc định, environment secret, runner credential, cloud instance role, Docker socket, mounted kubeconfig hoặc credential helper.

Giảm ambient authority bằng cách:

- Đặt permission mặc định thấp nhất; chỉ mở quyền cho job cần thiết.
- Không đưa secret production vào toàn bộ workflow hoặc runner environment.
- Không mount credential của host, Docker socket hoặc kubeconfig vào job xử lý mã không tin cậy.
- Tắt hoặc giới hạn cloud instance metadata access từ runner khi không cần.
- Không dùng service account admin làm identity mặc định cho mọi pipeline.
- Tách quyền đọc source, đọc dependency, upload report, publish, sign và deploy.
- Cấp token ngắn hạn theo job và thu hồi khi job kết thúc.
- Kiểm tra quyền thực tế của runner, action/plugin và reusable workflow.

Nếu một bước cần quyền ghi registry, hãy cấp quyền đó cho đúng job publish. Job scan trước đó không cần giữ token ghi. Nếu một pipeline có cả scan và deploy, nên tách job hoặc workflow để giảm thời gian credential nhạy cảm tồn tại.

## 6. Ủy quyền capability cụ thể thay vì chuyển credential tổng quát

Khi caller cần nhờ deputy thực hiện hành động, hãy ủy quyền một capability hẹp: hành động nào, trên tài sản nào, trong khoảng thời gian nào và theo điều kiện nào. Tránh chuyển một token có thể thực hiện nhiều hành động không liên quan.

Capability được ủy quyền nên ràng buộc:

- Caller identity và deputy identity.
- Action cụ thể, ví dụ `request-staging-deploy` thay vì `admin`.
- Target ID hoặc tập target allowlist.
- Artifact digest hoặc release ID nếu hành động liên quan artifact.
- Environment và policy revision.
- Thời điểm cấp, thời điểm hết hạn và nonce/request ID.
- Approval reference và điều kiện thu hồi.

Nếu nền tảng không hỗ trợ token capability riêng, dùng broker kiểm tra policy rồi phát hành credential ngắn hạn có scope hẹp. Broker không được trở thành service account admin dùng chung; quyền của nó cũng cần giới hạn và audit.

## 7. Giữ nguyên danh tính caller qua các bước trung gian

Khi request đi qua webhook receiver, queue, broker và downstream pipeline, đừng thay caller bằng một danh tính chung mà không giữ provenance của yêu cầu. Nếu chỉ lưu service account của broker, điều tra sẽ không biết ai đã yêu cầu hành động.

Giữ các trường:

- Initiating user/service và nguồn xác thực.
- Repository/project ID, workflow ID/revision, run ID/attempt.
- Issuer, audience, subject và claims đã xác minh.
- Event/request ID và correlation ID.
- Deputy/service identity thực hiện action.
- Target, action và policy decision.
- Approval/authorization reference.

Downstream cần phân biệt **initiator** (ai khởi tạo), **requesting workload** (workflow gửi yêu cầu), **effective principal** (identity thực sự dùng quyền) và **approver** (người duyệt ngoại lệ/hành động). Không cho phép caller tự khai báo các trường danh tính này trong payload mà không đối chiếu với token hoặc control plane.

## 8. Xác minh workflow và source trước khi dùng quyền deputy

Pipeline đặc quyền không nên tin một workflow chỉ vì tên hoặc đường dẫn có vẻ đúng. Cần xác minh nguồn và phiên bản của logic thực thi.

- Pin reusable workflow/action vào commit SHA hoặc revision bất biến.
- Kiểm tra repository ID, owner, workflow ID/path và workflow revision.
- Xác minh trigger và ref: protected branch/tag hay pull request/fork.
- Kiểm tra commit SHA đầy đủ và trạng thái review/required checks.
- Phân biệt source revision với revision của workflow dùng chung.
- Theo dõi thay đổi permission, secret mapping, runner và deploy logic.
- Không checkout branch hiện tại thay cho commit đã được event xác định.
- Lưu workflow/source claims vào provenance và decision record.

Workflow đã review vẫn có thể nhận input độc hại. Xác minh workflow là bước đầu; authorization và validation của từng request vẫn cần thiết.

## 9. Validate input và không để caller điều khiển command

Payload, workflow input, event field và artifact metadata là dữ liệu không tin cậy cho đến khi được xác thực và kiểm tra ngữ nghĩa.

Kiểm tra:

- Schema version, kiểu dữ liệu, độ dài, kích thước và số lượng phần tử.
- Repository, branch, tag, environment, namespace và registry theo allowlist.
- Action nằm trong enum được hỗ trợ; không nhận command hoặc script tự do.
- Target được suy ra hoặc xác minh từ server-side mapping.
- Artifact reference có repository, run/attempt và digest cụ thể.
- URL/host chỉ thuộc endpoint đã được cho phép.
- Path được chuẩn hóa và giới hạn trong workspace dự kiến.
- Giá trị nhạy cảm không được nhận từ input thường như secret, signing key hoặc role name.

Không ghép trực tiếp input vào shell command, URL, SQL, file path hoặc tên resource. Ưu tiên API có tham số và argument array; quote đúng shell nếu bắt buộc gọi process. Kiểm tra cả semantic authorization: một `environment=production` có thể đúng kiểu dữ liệu nhưng caller không có quyền chọn môi trường đó.

## 10. Xác minh artifact trước khi deputy ký, publish hoặc deploy

Không cho deputy dùng quyền signing hoặc deployment chỉ vì caller gửi một URL hoặc tag. Artifact cần được liên kết với producer run và xác minh nội dung.

1. Lấy artifact từ repository/run/attempt được xác định trong handoff.
2. Xác minh producer identity, workflow revision, source commit và trigger.
3. Tính lại digest nội dung sau khi tải.
4. So sánh digest với handoff manifest và provenance subject.
5. Xác minh chữ ký/attestation theo trust root độc lập.
6. Kiểm tra SBOM, scan result và policy decision tham chiếu đúng digest.
7. Kiểm tra artifact chưa bị thu hồi hoặc quarantine.
8. Chỉ cấp capability sign/promote/deploy sau khi các điều kiện đạt.

Tag như `latest`, `stable` hoặc `release` là nhãn có thể di chuyển. Dùng digest bất biến làm định danh nội dung. Nếu artifact được đóng gói lại, ghi digest đầu vào, digest đầu ra và quan hệ biến đổi.

## 11. Cô lập mã không tin cậy khỏi job đặc quyền

Một trong những lỗi phổ biến là để job xử lý pull request dùng chung runner, workspace hoặc environment với job ký/deploy. Mã PR có thể sửa script, build hook, package lifecycle hoặc file cấu hình mà job đặc quyền sẽ chạy.

- Chạy lint/test/scan cho fork trên runner tạm thời không có secret production.
- Không cho job không tin cậy truy cập signing key, token ghi registry hoặc cloud deploy role.
- Không thực thi script từ artifact do PR tạo trong job privileged.
- Nếu cần chuyển report sang job tin cậy, validate schema và xử lý như dữ liệu, không chạy nội dung.
- Dùng runner pool và cache tách biệt giữa PR/fork và release.
- Dọn workspace, process, credential helper và cache sau job.
- Chỉ job release trên protected source mới được yêu cầu capability ký/publish theo policy.
- Tách upload report khỏi scan khi upload cần credential mà scan xử lý source không tin cậy.

Một artifact PR có thể được scan và lưu để review, nhưng không được tự động nâng mức tin cậy chỉ vì pipeline nguồn hoàn tất thành công.

## 12. Thiết kế broker hoặc trigger receiver an toàn

Broker thường nhận request từ nhiều caller rồi gọi hệ thống downstream bằng quyền riêng. Đây là vị trí dễ trở thành confused deputy nếu broker chỉ kiểm tra authentication.

Broker cần:

- Xác minh nguồn request bằng webhook signature, OIDC, mTLS hoặc cơ chế chính thức.
- Ánh xạ authenticated principal sang allowlist source/action/target.
- Validate payload và từ chối field không thuộc contract.
- Tạo capability hoặc downstream request với scope hẹp.
- Giữ source identity, event ID và correlation ID trong message.
- Kiểm tra approval/policy trước hành động nhạy cảm.
- Dùng idempotency để chống duplicate/replay.
- Revalidate quyền khi message được xử lý sau thời gian chờ.
- Ghi audit cả quyết định chấp nhận lẫn từ chối.
- Không trả về thông tin nội bộ hoặc token trong response lỗi.

Broker không nên nhận `target`, `role` hoặc `command` tùy ý rồi dùng quyền của chính nó. Hãy dùng mapping cố định và policy server-side.

## 13. Giới hạn quyền của reusable workflow và pipeline dùng chung

Reusable workflow được gọi từ repository khác cần kiểm tra caller và giới hạn quyền theo từng job.

- Pin workflow/action theo revision bất biến.
- Allowlist caller repository/project bằng ID ổn định.
- Kiểm tra workflow ID/path, ref và trigger của caller.
- Khai báo input schema và output schema.
- Truyền secret tường minh; tránh kế thừa toàn bộ secret.
- Không cho callee dùng token của nó để truy cập repository do caller tùy ý chọn.
- Tách job build/scan khỏi job sign/publish/deploy.
- Ghi caller identity và callee revision trong provenance.
- Kiểm tra thay đổi permission và secret mapping qua review.

Nếu callee được phép chạy cho nhiều caller, xác định mức quyền tối đa của từng caller. Không dùng một quyền chung bằng caller có đặc quyền cao nhất cho tất cả.

## 14. Kiểm soát OIDC và workload federation

OIDC có thể loại bỏ secret dài hạn, nhưng trust policy quá rộng vẫn tạo confused deputy. Service đích cần ràng buộc token với workload cụ thể.

Kiểm tra:

- Issuer chính xác và được quản lý.
- Audience dành riêng cho service đích.
- Subject/claims xác định repository, workflow, ref và environment.
- Token có thời hạn ngắn; không lưu vào artifact/cache.
- Trust policy chỉ cho phép các action/resource cần thiết.
- Không chấp nhận token chỉ vì issuer thuộc CI platform.
- Không cho caller tự đặt claim hoặc audience theo ý muốn.
- Revalidate target và action ở service đích.

Một OIDC token xác thực workload, nhưng authorization vẫn là quyết định của service đích. Không dùng cùng một trust rule cho signing, registry admin và production deploy nếu các quyền này có phạm vi khác nhau.

## 15. Approval và protected environment phải gắn với đúng digest

Approval chỉ có ý nghĩa khi người duyệt biết họ đang cho phép hành động nào trên tài sản nào. Nếu approval gắn với tag có thể di chuyển hoặc request chung chung, artifact có thể đổi sau khi duyệt.

Approval record nên gắn:

- Caller/source identity và workflow run.
- Action cụ thể, ví dụ deploy hoặc promote.
- Environment/resource đích.
- Artifact digest và source commit.
- Policy decision, scan/provenance evidence và change ticket.
- Approver identity, thời điểm, lý do và thời hạn.
- Điều kiện thu hồi khi digest, target hoặc source thay đổi.

Nếu artifact digest thay đổi sau approval, yêu cầu đánh giá/approval mới theo policy. Không tái sử dụng approval cũ cho nội dung mới chỉ vì version label không đổi.

## 16. Chống replay, confused deputy qua queue và xử lý bất đồng bộ

Một event có thể hợp lệ khi enqueue nhưng không còn hợp lệ khi consumer xử lý. Branch có thể bị xóa, token bị revoke, approval hết hạn hoặc artifact bị quarantine trong lúc message chờ.

- Gắn event ID, issued time, expiry và correlation ID.
- Lưu trạng thái idempotency và kết quả xử lý.
- Giới hạn TTL message và retry budget.
- Xác minh lại source/action/target trước khi thực thi action nhạy cảm.
- Không cho event cũ ghi đè trạng thái mới hơn.
- Revalidate approval, policy và artifact trust khi dequeue.
- Dùng dead-letter queue có quyền truy cập/retention riêng.
- Không để message tự chọn consumer, queue hoặc role đặc quyền.

Nếu consumer không thể xác minh lại quyền hoặc trạng thái artifact, giữ ở trạng thái pending/blocked để điều tra thay vì tiếp tục theo quyền cũ.

## 17. Phân tách trigger, signing, promotion và deployment

Quyền kích hoạt pipeline không nên đồng nghĩa với quyền ký artifact hoặc deploy production. Mỗi bước có rủi ro và điều kiện authorization khác nhau.

Một kiến trúc tham khảo:

```mermaid
flowchart TD
    A[Untrusted or approved caller] --> B[Authenticated trigger receiver]
    B --> C[Authorize source, action and target]
    C --> D{Request allowed?}
    D -->|No| X[Reject and audit]
    D -->|Yes| E[Unprivileged build/scan job]
    E --> F[Validate artifact digest and provenance]
    F --> G[Policy and approval gate]
    G --> H{Approved for release?}
    H -->|No| X
    H -->|Yes| I[Short-lived signing/publish capability]
    I --> J[Promote exact digest]
    J --> K[Deployment controller with target-scoped identity]
    K --> L[Verify runtime digest and record audit]
```

Trigger receiver chỉ nhận và xác thực yêu cầu. Build/scan job xử lý source với quyền thấp. Signing service chỉ ký digest đáp ứng policy. Deployment controller tự kiểm tra approval và target, dùng identity riêng để thay đổi đúng môi trường.

## 18. Ví dụ policy authorization cho broker

Đoạn YAML sau minh họa cấu trúc policy; không phải schema của một CI provider cụ thể:

```yaml
delegationPolicy:
  caller:
    repository_id: "approved-service-repository"
    workflow_id: "release-workflow"
    ref: "refs/heads/main"
    require_protected_ref: true
  action: "request-staging-deploy"
  target:
    environment: "staging"
    service_id: "service-api"
  artifact:
    require_digest: true
    require_verified_provenance: true
    require_security_gate: true
  capability:
    scope: "deploy:staging/service-api"
    max_lifetime_seconds: 300
    single_use: true
  approval:
    required: false
  audit:
    preserve_initiator: true
    record_effective_principal: true
```

Policy production nên có target riêng và approval bắt buộc theo quy định của tổ chức. Không cho caller tự ghi đè `action`, `target`, `scope` hoặc `approval.required`. Broker lấy policy từ nguồn được quản trị, không nhận policy từ payload.

## 19. Xử lý từ chối và trạng thái không xác định

Một deputy an toàn cần có kết quả rõ ràng cho các trường hợp không đủ bằng chứng:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `ACCEPTED` | Request đã được xác thực và authorization; downstream được tạo | Trả event/job ID, chưa khẳng định action hoàn tất |
| `REJECTED_AUTHN` | Danh tính, chữ ký hoặc token không hợp lệ | Không thực hiện; audit và cảnh báo phù hợp |
| `REJECTED_AUTHZ` | Caller không được phép action/target | Không thực hiện; lưu policy reason |
| `INVALID_INPUT` | Payload/schema/target không hợp lệ | Từ chối trước khi gọi downstream |
| `REPLAYED` | Event/token đã dùng hoặc quá hạn | Không thực hiện lại |
| `PENDING_APPROVAL` | Cần approval bổ sung | Giữ trạng thái, không nâng quyền |
| `INCOMPLETE` | Không thể xác minh artifact/policy/identity | Không thực hiện action nhạy cảm |
| `FAILED` | Downstream action thất bại | Ghi partial effect và reconcile |
| `UNKNOWN` | Không xác định được action đã xảy ra hay chưa | Tra cứu downstream; không retry mù |

`ACCEPTED` chỉ có nghĩa yêu cầu đã được tiếp nhận. Không diễn giải thành deploy thành công. Khi response bị mất sau khi downstream đã thực hiện, dùng idempotency key và query trạng thái trước khi retry.

## 20. Kiểm thử để chứng minh deputy không bị lợi dụng

Kiểm thử cần bao gồm cả positive case và negative case. Mục tiêu là chứng minh một caller hợp lệ chỉ làm được hành động trong phạm vi được cấp.

- Caller được allowlist yêu cầu đúng action/target và được chấp nhận.
- Repository khác hoặc workflow khác bị từ chối dù token issuer hợp lệ.
- Protected branch được chấp nhận; fork/unprotected ref không được dùng quyền production.
- Caller yêu cầu target ngoài allowlist bị từ chối.
- Caller gửi role, command, URL hoặc secret name tùy ý bị từ chối.
- Token đúng issuer nhưng sai audience/subject bị từ chối.
- Artifact digest không khớp hoặc provenance không hợp lệ bị cách ly.
- Job scan không thể đọc secret ký hoặc token deploy.
- Event replay/duplicate không tạo side effect trùng.
- Approval cũ không áp dụng cho digest mới.
- Queue message được revalidate sau khi approval/token hết hạn.
- Broker log đúng initiator và effective principal mà không lộ token.
- Khi policy service/identity provider unavailable, trạng thái là incomplete/blocked theo policy.

Chạy thử bằng token canary và target staging. Không dùng quyền production thật để kiểm tra việc vượt quyền. Lưu kết quả test, policy revision và người review.

## 21. Phản ứng khi pipeline đặc quyền bị lợi dụng

Khi nghi ngờ confused deputy hoặc credential bị dùng sai:

1. Xác định caller, deputy, effective principal, action và target.
2. Tạm dừng trigger hoặc workflow liên quan; thu hồi capability/token nếu cần.
3. Kiểm tra event, payload, OIDC claims, broker decision và downstream run.
4. Liệt kê artifact được đọc, publish, ký hoặc promote; xác minh digest/provenance.
5. Kiểm tra deployment, resource và dữ liệu có thể bị tác động.
6. Cô lập runner hoặc service identity có dấu hiệu compromise.
7. Rotate credential và sửa trust policy/allowlist bị mở rộng.
8. Rollback hoặc quarantine artifact/resource theo quyết định incident response.
9. Bảo toàn log, decision record, queue message và audit event.
10. Kiểm thử negative cases sau khi sửa trước khi mở lại luồng.

Không chỉ sửa workflow để từ chối request mới. Cần xác định các action đã được thực hiện bằng quyền deputy trong khoảng thời gian bị ảnh hưởng.

## 22. Checklist ngăn confused deputy trong CI/CD

- [ ] Caller, deputy, effective principal, action và target được định danh riêng.
- [ ] Authentication và authorization là hai bước độc lập.
- [ ] Policy dùng bộ ba source–action–target và điều kiện context rõ ràng.
- [ ] Không dùng service account admin hoặc token group-wide làm quyền mặc định.
- [ ] Ambient authority trên runner/job được loại bỏ hoặc giới hạn.
- [ ] Capability được ủy quyền có scope, target, TTL và request ID cụ thể.
- [ ] Caller identity được giữ xuyên qua webhook, broker, queue và downstream.
- [ ] Workflow/reusable workflow được pin và xác minh revision.
- [ ] Inputs được validate schema, semantic và allowlist; không nhận command/role tùy ý.
- [ ] Artifact được tải theo ID/run và xác minh digest, signature, provenance, SBOM.
- [ ] Mã PR/fork không chạy trong job có secret, signing key hoặc deploy role.
- [ ] Trigger, build, scan, sign, promote và deploy được phân tách quyền.
- [ ] OIDC trust policy ràng buộc issuer, audience, subject, repository, workflow và ref.
- [ ] Approval gắn với digest và target cụ thể; thay đổi digest cần đánh giá lại.
- [ ] Queue/event được chống replay, duplicate và revalidate trước action nhạy cảm.
- [ ] Từ chối/incomplete được audit; không fallback hoặc fail-open ngầm.
- [ ] Có negative tests cho caller/target/token/artifact không hợp lệ.
- [ ] Có playbook thu hồi credential, quarantine artifact và điều tra downstream effects.

## 23. Hồ sơ cần lưu để kiểm toán

Với mỗi yêu cầu được deputy thực hiện hoặc từ chối, lưu:

1. **Caller:** user/workload identity, repository/project ID, workflow ID/revision, run ID/attempt, trigger và issuer/audience/subject.
2. **Deputy:** service identity, workflow/job, runner ID/pool, credential/capability ID và quyền hiệu lực.
3. **Request:** event/request ID, correlation ID, timestamp, schema version, action và payload digest.
4. **Target:** repository, artifact digest, registry namespace, environment/resource ID và phạm vi tác động.
5. **Authorization:** policy ID/revision, allowlist, điều kiện source–action–target và decision reason.
6. **Artifact evidence:** producer run, source commit, workflow revision, digest, signature, provenance, SBOM và scan result.
7. **Approval:** approver identity, thời điểm, lý do, change ticket, digest/target được duyệt và expiry.
8. **Execution:** downstream job/deployment ID, effective principal, trạng thái cuối, partial effects và idempotency key.
9. **Response:** từ chối, replay, exception, incident, credential rotation, quarantine và remediation.
10. **Integrity/retention:** vị trí lưu, digest/chữ ký của record, quyền đọc/sửa/xóa, retention và hold.

Rà soát lại khi thêm broker, reusable workflow, cross-repository trigger, cloud federation hoặc deployment controller. Pipeline đặc quyền chỉ nên thực hiện hành động mà caller có quyền yêu cầu và policy cho phép; danh tính deputy không được dùng để mở rộng quyền của caller. Giữ được caller context, giới hạn capability, xác minh artifact và kiểm toán toàn bộ chuỗi là điều kiện để bàn giao giữa pipeline an toàn.
