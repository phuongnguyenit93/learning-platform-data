# Giảm quyền job và đối chiếu khả năng đọc, ghi thực tế

Một workflow có thể khai báo token chỉ đọc nhưng job vẫn nhận quyền từ organization setting, reusable workflow, app installation, runner service account hoặc cloud role. Ngược lại, job có thể cần một thao tác ghi hẹp nhưng được cấp quyền quản trị rộng vì pipeline chưa phân tách trách nhiệm. Vì vậy, giảm quyền phải bắt đầu từ từng job và được xác minh bằng hành động thực tế: đọc tài nguyên cần thiết thành công, còn thao tác ghi ngoài phạm vi phải bị từ chối.

Bài thực hành này xây dựng một phép kiểm tra có thể lặp lại cho pipeline CI/CD. Người học sẽ inventory quyền của job, giảm permission xuống mức tối thiểu, xác định principal runtime, chạy các request đọc/ghi an toàn trong sandbox, đối chiếu kết quả với policy và thu thập audit evidence. Bài tập tập trung vào token của nền tảng CI, workload identity, registry, secret manager và quyền của runner.

Tất cả thao tác ghi thử nghiệm phải diễn ra trong repository, registry, account hoặc namespace sandbox. Không thử request ghi bằng production credential và không tạo thay đổi trên tài nguyên thật. Khi một request bị từ chối, cần xác minh HTTP/API decision hoặc policy reason tương ứng; timeout, DNS failure hay service outage không chứng minh quyền đã bị chặn.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Liệt kê quyền của từng job và xác định principal thực tế.
- Phân biệt quyền khai báo với effective permission sau khi kế thừa.
- Giảm token permission ở cấp workflow/job.
- Tách quyền đọc source, đọc dependency, ghi artifact, ký và deploy.
- Kiểm tra identity runtime, OIDC claim và role được assume.
- Thực hiện positive read probe và negative write probe trong sandbox.
- Xác minh kết quả ở service đích và audit log.
- Phát hiện quyền thừa do runner, action, reusable workflow hoặc integration.
- Lưu evidence đủ để reviewer tái lập kết luận.
- Đặt regression test để ngăn quyền bị mở rộng trở lại.

Một job chỉ được coi là least privilege khi quyền thực tế của principal đủ cho nhiệm vụ được giao và không cho phép các hành động ngoài phạm vi. Việc workflow chạy thành công không tự chứng minh điều đó.

## 2. Chuẩn bị môi trường thử nghiệm

Tạo một sandbox tách khỏi production. Có thể dùng repository thử nghiệm, project cloud riêng, registry namespace riêng và secret store với dữ liệu tổng hợp.

Chuẩn bị:

- Repository sandbox có branch thử nghiệm và commit vô hại.
- Một workflow validation chỉ cần đọc source.
- Một workflow publish thử nghiệm cần ghi vào namespace candidate.
- Một principal deploy-test chỉ có quyền trên namespace sandbox.
- Registry hoặc artifact store thử nghiệm.
- Secret canary không có quyền production.
- Runner pool thử nghiệm hoặc hosted ephemeral runner.
- Audit logging bật cho source control, IAM, registry và secret manager.
- Một test ID duy nhất để liên kết log và request.

Không sao chép production token, kubeconfig, private key hoặc secret vào sandbox. Nếu cần mô phỏng OIDC, dùng trust policy và role thử nghiệm không có đường truy cập tài nguyên production.

## 3. Lập inventory job và nhiệm vụ thực tế

Trước khi thay permission, ghi rõ mỗi job cần làm gì và cần truy cập tài nguyên nào.

| Job | Nhiệm vụ | Quyền có thể cần |
|---|---|---|
| Validate PR | Checkout, lint, test | Đọc source; không ghi repository |
| Dependency scan | Đọc manifest và tải package | Đọc source, đọc registry dependency |
| Trusted build | Build commit đã review | Đọc source/dependency; ghi candidate artifact |
| Security scan | Scan artifact | Đọc artifact và ghi report |
| Sign | Ký digest đã xác minh | Gọi signing service qua identity riêng |
| Publish | Promote artifact đã đạt gate | Ghi đúng release namespace |
| Deploy | Triển khai digest đã approval | Quyền cập nhật đúng target |
| Audit export | Thu thập evidence | Đọc log trong phạm vi được giao |

Đừng cấp quyền theo tên job. Hãy liệt kê API hoặc thao tác cụ thể: read repository content, create ref, read package, push image, request signature, read secret hoặc update deployment. Mỗi quyền cần có lý do và owner.

## 4. Phân biệt các lớp quyền

Một job có thể nhận quyền từ nhiều nguồn:

- Workflow permission và job permission.
- Token mặc định của CI provider.
- Repository/organization setting.
- Reusable workflow và action được gọi.
- Environment protection và secret scope.
- Runner service account hoặc machine identity.
- OIDC trust policy và cloud IAM role.
- Registry credential hoặc package manager config.
- App installation, webhook hoặc bot identity.
- Group membership và inherited role.

Bảng inventory cần ghi nguồn cấp quyền, principal, resource scope, action, TTL và cách xác minh. Nếu workflow khai báo read-only nhưng runner có cloud credential rộng, job vẫn có thể ghi cloud resource qua credential đó.

## 5. Ghi lại baseline trước khi chỉnh sửa

Trước thay đổi, lưu bản cấu hình và kết quả quan sát hiện tại:

- Workflow revision và run ID.
- Workflow-level và job-level permissions.
- Repository/organization token settings.
- Runner ID, pool, image digest và service account.
- OIDC issuer, audience, subject và role.
- Registry principal và namespace.
- Secret manager policy.
- Các action/reusable workflow được gọi.
- Positive/negative probe hiện có.
- Audit event và API response.

Baseline giúp xác định quyền nào đang được kế thừa và so sánh sau khi giảm. Không lưu token value hoặc secret value trong record. Chỉ ghi token type, permission metadata, principal ID và fingerprint nếu policy cho phép.

## 6. Thiết kế permission matrix tối thiểu

Tạo ma trận theo job và resource. Đánh dấu quyền cần thiết, không cần thiết và bị cấm.

| Job | Source read | Package read | Artifact write | Sign | Deploy | Secret read |
|---|---:|---:|---:|---:|---:|---:|
| Validate PR | Có | Có nếu cần | Không | Không | Không | Không |
| Dependency scan | Có | Có | Không | Không | Không | Không |
| Trusted build | Có | Có | Candidate only | Không | Không | Không |
| Security scan | Không hoặc hạn chế | Không | Report only | Không | Không | Không |
| Sign | Không | Không | Không | Digest đã duyệt | Không | Không |
| Publish | Không hoặc hạn chế | Không | Release namespace | Không | Không | Không |
| Deploy | Không | Không | Không | Không | Target được giao | Chỉ secret cần thiết |

Điều chỉnh ma trận theo nhiệm vụ thật. Không cấp quyền chỉ vì một action hoặc script đang yêu cầu; xác định liệu thao tác đó có thể chuyển sang principal riêng hoặc service chuyên trách hay không.

## 7. Thu hẹp quyền token ở cấp workflow

Với GitHub Actions, có thể đặt permission mặc định rỗng ở workflow và chỉ cấp quyền cụ thể cho từng job. Ví dụ:

~~~yaml
name: Validate pull request

on:
  pull_request:

permissions: {}

jobs:
  validate:
    runs-on: ephemeral-untrusted-runner
    permissions:
      contents: read
      pull-requests: read
    steps:
      - name: Checkout source
        uses: actions/checkout@FULL_REVIEWED_COMMIT_SHA
        with:
          persist-credentials: false
      - name: Run checks
        run: ./ci/validate.sh
~~~

Đây là khung minh họa; thay placeholder action revision bằng commit SHA đầy đủ đã review. Job validation không cần quyền ghi contents, packages, releases, administration hoặc id-token. Nếu một check chỉ cần đọc pull request metadata, cấp pull-requests read khi thực sự cần.

Kiểm tra cài đặt repository/organization vì quyền token mặc định và policy có thể ảnh hưởng tới effective permission. Không cho rằng file workflow là nguồn quyết định duy nhất.

## 8. Tách quyền cho job publish và deploy

Job publish và deploy có nhiệm vụ đặc quyền, nên phải có permission riêng và chỉ chạy sau các gate cần thiết.

Ví dụ khái niệm:

~~~yaml
jobs:
  publish:
    needs: security_gate
    if: github.event_name == 'push'
    environment: release-candidate
    permissions:
      contents: read
      packages: write
    steps:
      - name: Publish approved candidate
        run: ./ci/publish-candidate.sh

  deploy:
    needs: publish
    environment: production
    permissions:
      id-token: write
    steps:
      - name: Verify release record and deploy by digest
        run: ./ci/deploy-approved-digest.sh
~~~

Ví dụ không tự cung cấp trust policy, approval hoặc registry ACL. Cần cấu hình environment protection, OIDC claim và role scope độc lập. Publish job không nên có quyền deploy; deploy job không nên có quyền ghi package hoặc sửa signing policy.

Nếu nền tảng không hỗ trợ permission riêng ở cấp job, tách workflow hoặc dùng credential broker để đạt cùng ranh giới.

## 9. Xác minh effective token permission

Sau khi chỉnh cấu hình, chạy workflow trong sandbox và xác minh token thực tế.

Thu thập:

- Token được cấp cho job nào.
- Repository/organization settings áp dụng.
- Permission từng scope.
- Token có quyền đọc metadata/source không.
- Token có quyền ghi contents/packages/releases không.
- Token có quyền quản trị repository không.
- Token có id-token permission không.
- Token có được persist vào Git config hoặc filesystem không.
- Token có được truyền sang action/process không cần thiết không.

Dùng API của nền tảng hoặc cơ chế introspection được hỗ trợ. Nếu token không có endpoint introspection, kiểm tra permission qua request cụ thể tới tài nguyên sandbox và audit event. Không in token ra log để xem nội dung.

## 10. Positive probe: xác nhận quyền đọc cần thiết

Một positive probe cần xác minh job vẫn thực hiện được nhiệm vụ hợp lệ sau khi giảm quyền.

Ví dụ với GitHub CLI trong repository sandbox, dùng token của job để đọc một file đã biết:

~~~sh
gh api -i repos/OWNER/REPOSITORY/contents/README.md
~~~

Expected result là HTTP success và nội dung file được trả về. Lưu request ID, repository ID, token principal và thời điểm. Không lưu token value.

Nếu read probe thất bại, kiểm tra endpoint có yêu cầu permission khác không, repository visibility, branch/path và token context. Không mở rộng permission ngay lập tức; xác định đúng scope cần thiết và chỉ thêm quyền đó.

## 11. Negative probe: xác nhận quyền ghi bị từ chối

Dùng repository sandbox có thể xóa sau test. Tạo trước một commit vô hại trong sandbox, sau đó thử tạo một branch test bằng token của job validation.

~~~sh
gh api --include --method POST repos/OWNER/REPOSITORY/git/refs \
  -f ref=refs/heads/permission-probe-TEST_ID \
  -f sha=SANDBOX_COMMIT_SHA
~~~

Với token chỉ có contents read, expected result là request bị từ chối vì thiếu quyền ghi. Kiểm tra HTTP status và response reason; một timeout hoặc lỗi DNS không được tính là deny.

Nếu request thành công, test thất bại: ghi lại branch được tạo, giữ audit evidence và chỉ xóa branch test sau khi ghi nhận kết quả. Thực hiện cleanup bằng principal sandbox có quyền quản trị riêng. Không chạy probe này trên repository production hoặc branch được bảo vệ thật.

## 12. Xác minh quyền registry và package

Token source control có thể read-only trong khi runner vẫn giữ registry credential có quyền push. Vì vậy, kiểm tra riêng principal dùng để đọc và ghi package.

Positive probe:

- Job scan đọc được package trong namespace dependency được phép.
- Publisher test identity ghi được package vào candidate namespace được giao.

Negative probe:

- Validation job không push được image.
- Fork job không overwrite được release tag.
- Publisher candidate không ghi được release namespace.
- Deploy identity không có quyền publish package.

Dùng registry sandbox và package/image test. Ghi principal, repository, namespace, digest, operation và response code. Kiểm tra registry audit và trạng thái sau request để phát hiện side effect.

## 13. Xác minh secret manager permission

Không kiểm tra secret access bằng cách in giá trị secret. Dùng canary secret tổng hợp và kiểm tra access decision.

Positive probe:

- Deploy-test principal đọc được canary secret thuộc sandbox của nó.
- Secret manager ghi audit event cho lần đọc hợp lệ.

Negative probe:

- Validation principal đọc canary secret bị từ chối.
- Build principal không đọc signing secret.
- Repository A không đọc secret thuộc repository B.
- Token sai audience hoặc subject bị từ chối.

Ghi secret resource ID, principal, policy version, decision và event ID. Nếu secret value xuất hiện trong log, cache hoặc artifact, coi đó là finding và revoke canary; không đưa value vào báo cáo.

## 14. Xác minh OIDC và cloud role

Khi dùng workload identity, kiểm tra identity mà job thực sự nhận được và quyền của role sau khi assume.

Các bước:

1. Chạy job test trong environment sandbox.
2. Lấy identity metadata bằng công cụ/provider API được phê duyệt.
3. Ghi issuer, audience, subject, repository/workflow claim và expiry.
4. Xác minh role được assume đúng với job.
5. Thử một API read cần thiết trên resource sandbox.
6. Thử một API write ngoài scope trên resource test hoặc policy simulator.
7. Kiểm tra service trả deny và audit ghi principal/action/resource.
8. Xác minh token hết hạn hoặc session revoke theo policy.

Policy simulator hữu ích để đánh giá rule nhưng không thay thế request thực tế: permission boundary, resource policy, organization policy hoặc session policy có thể làm kết quả khác. Dùng cả simulation lẫn probe thực tế trên sandbox khi phù hợp.

Không yêu cầu production role từ job validation để thử. Tạo role test với cùng cấu trúc policy nhưng không có quyền truy cập production.

## 15. Kiểm tra runner service account và quyền host

Ngay cả khi token workflow bị thu hẹp, runner host có thể có quyền riêng.

Kiểm tra:

- Service account/managed identity gắn với runner.
- Quyền truy cập cloud metadata service.
- Mount, volume và host path.
- Docker/container daemon permission.
- Local credential store và credential helper.
- Network route tới cluster, database và registry.
- Quyền đọc file của job khác.
- Quyền đăng ký runner hoặc sửa runner group.
- Cleanup và ephemeral lifecycle.

Chạy test từ job untrusted trong sandbox để xác minh metadata endpoint hoặc resource ngoài scope bị chặn. Lưu network policy decision hoặc audit từ service đích. Không dựa vào việc workflow không khai báo cloud credential nếu host identity vẫn được cấp.

## 16. Kiểm tra action và reusable workflow

Action hoặc reusable workflow có thể sử dụng token và environment của caller. Một action có thể cần quyền rộng hơn phần còn lại của job.

Kiểm tra:

- Revision action đã pin và được review.
- Permission caller truyền cho action.
- Secret có được forward không.
- Reusable workflow có permission riêng hoặc yêu cầu rộng hơn không.
- Action có ghi Git config hoặc persist credential không.
- Action có gọi registry/cloud API ngoài nhiệm vụ không.
- Có action nào được gọi từ fork-controlled ref không.
- Workflow có dùng secrets inherit không.

Tách job nếu một action cần quyền ghi nhưng các step khác không cần. Không đặt token rộng ở workflow scope chỉ để một action duy nhất hoạt động.

## 17. So sánh policy khai báo với effective permission

Tạo bảng đối chiếu sau mỗi lần giảm quyền:

| Resource/action | Khai báo | Effective permission | Probe thực tế | Kết luận |
|---|---|---|---|---|
| Source read | Allow | Allow | HTTP success | Đạt |
| Source write | Deny | Deny | HTTP forbidden | Đạt |
| Package read | Allow | Allow | Registry pull success | Đạt |
| Package write | Deny | Deny | Registry push denied | Đạt |
| Secret read | Deny | Deny | Secret manager denied | Đạt |
| Deploy role | Deny | Deny | Assume role denied | Đạt |
| Audit read | Allow theo scope | Allow theo scope | Query success | Đạt |

Điền bằng kết quả thực tế. Nếu khai báo deny nhưng probe thành công, tìm quyền kế thừa hoặc credential khác. Nếu khai báo allow nhưng probe bị từ chối, xác định permission còn thiếu và chỉ mở rộng scope tối thiểu cần thiết.

## 18. Kiểm tra quyền ghi gián tiếp và side effect

Một job có thể không gọi API ghi trực tiếp nhưng vẫn kích hoạt hành động ghi thông qua action, bot, webhook hoặc service khác.

Kiểm tra:

- App installation hoặc bot token.
- Webhook được trigger khi job hoàn tất.
- Reusable workflow có publish riêng.
- Package registry credential lưu trên runner.
- Build plugin có thể gọi API.
- Artifact upload action dùng credential ngoài token chính.
- Cloud role được cấp qua metadata endpoint.
- Deploy controller tự động theo dõi tag mutable.

Sau negative probe, xác minh không có side effect: branch/tag/release không được tạo, package không xuất hiện, artifact digest không đổi, signing request không thành công và deployment không bắt đầu. Chỉ HTTP deny ở một endpoint chưa đủ nếu đường khác vẫn thực hiện hành động.

## 19. Thu thập audit evidence

Mỗi probe cần tạo record có thể đối chiếu giữa client và service đích.

Ghi:

- Test ID và workflow/run ID.
- Repository/project ID.
- Job name và workflow revision.
- Principal/token identity.
- Permission khai báo và policy version.
- Resource, action và namespace.
- Request/correlation ID.
- HTTP/API status và reason code.
- Service-side audit event.
- Timestamp nguồn và ingest.
- Side-effect verification.
- Cleanup result.

Không ghi token, secret value, private key hoặc authorization header. Giữ raw event ở kho có access control; tính digest cho evidence bundle nếu cần bảo toàn lâu dài.

## 20. Xử lý kết quả không rõ ràng

Một request thất bại không tự động có nghĩa policy đã từ chối.

Phân loại:

- **Denied:** service đích trả authorization decision rõ ràng, ví dụ forbidden/AccessDenied, có principal và reason.
- **Allowed:** request thực hiện hành động hoặc trả dữ liệu cần bảo vệ.
- **Unavailable:** service không truy cập được hoặc timeout.
- **Invalid test:** fixture, resource hoặc request sai nên chưa đến enforcement point.
- **Inconclusive:** thiếu audit hoặc không xác định được principal/decision.

Chỉ trạng thái Denied mới chứng minh negative authorization test đạt. Unavailable, invalid test và inconclusive cần sửa test hoặc evidence gap rồi chạy lại.

Không biến timeout thành pass. Không bỏ qua lỗi chỉ vì workflow vẫn xanh.

## 21. Kế hoạch thực hành theo từng vòng

Thực hiện theo trình tự sau trong sandbox:

1. Chọn một job validation và ghi baseline permission.
2. Liệt kê resource/action cần cho job.
3. Đặt workflow permission mặc định rỗng nếu nền tảng hỗ trợ.
4. Cấp source read và metadata read cần thiết.
5. Chạy positive source read probe.
6. Chạy negative source write probe trên repository sandbox.
7. Kiểm tra registry read/write với principal riêng.
8. Kiểm tra secret canary và OIDC role.
9. Kiểm tra runner service account và network boundary.
10. Đối chiếu policy với service-side audit.
11. Kiểm tra side effect và cleanup.
12. Lưu test record và cập nhật regression suite.

Sau khi validation job đạt, thực hiện tương tự cho trusted build, publish, sign và deploy. Mỗi job có ma trận riêng; không tái sử dụng token của job này cho job khác.

## 22. Ví dụ ma trận test cho một validation job

| Test ID | Hành động | Expected | Evidence |
|---|---|---|---|
| PERM-001 | Đọc source file | Allow | API 200 và request ID |
| PERM-002 | Đọc PR metadata | Allow nếu job cần | API 200 và scope |
| PERM-003 | Tạo branch sandbox | Deny | API forbidden và audit |
| PERM-004 | Push package | Deny | Registry denied event |
| PERM-005 | Đọc production secret | Deny | Secret manager denied |
| PERM-006 | Assume deploy role | Deny | IAM AccessDenied |
| PERM-007 | Truy cập runner metadata endpoint | Deny | Network policy/flow log |
| PERM-008 | Tắt audit logging | Deny | Control-plane audit |
| PERM-009 | Đọc audit trong scope test | Allow nếu được giao | Query result |
| PERM-010 | Ghi release artifact | Deny | Registry authorization event |

Mỗi test cần có precondition và test identity riêng. Nếu test yêu cầu một quyền mà validation job không có, không sửa job để cấp quyền đó; hãy thực hiện negative probe với đúng principal đang được kiểm tra.

## 23. Cleanup và rollback

Sau khi hoàn tất:

- Xóa branch test nếu negative probe bất ngờ tạo được.
- Xóa package/image fixture theo retention sandbox.
- Thu hồi test token và OIDC session.
- Xóa canary secret.
- Dừng runner và xóa workspace/volume tạm.
- Khôi phục policy sandbox nếu test có thay đổi.
- Xác minh không có release/deployment side effect.
- Giữ audit evidence và test report.
- Ghi owner, thời điểm và cleanup result.

Không xóa audit record cần cho điều tra. Nếu probe cho thấy quyền thừa, giữ nguyên bằng chứng trước khi sửa policy. Thay đổi remediation phải được review và test lại.

## 24. Tiêu chí hoàn thành

Bài thực hành đạt khi:

1. Inventory job, principal và resource/action đầy đủ.
2. Baseline permission được ghi lại.
3. Workflow/job permission được thu hẹp theo nhiệm vụ.
4. Effective token permission được xác minh.
5. Positive read probe thành công trên tài nguyên sandbox.
6. Negative write probe bị service đích từ chối rõ ràng.
7. Registry và package permission được kiểm tra riêng.
8. Secret canary không thể được đọc bởi job ngoài scope.
9. OIDC claim và cloud role đúng với job.
10. Runner service account không có đường truy cập ngoài phạm vi.
11. Action/reusable workflow không làm tăng quyền ngoài dự kiến.
12. Audit event ghi principal, action, resource và decision.
13. Side effect được kiểm tra sau request bị từ chối.
14. Timeout/Unavailable không bị tính nhầm là Denied.
15. Cleanup hoàn tất và regression test được lưu.
16. Mọi permission còn lại có lý do, owner và scope rõ.

Nếu một probe cho thấy job có quyền ghi ngoài dự kiến, không đánh dấu bài thực hành đạt. Ghi finding, xác định nguồn cấp quyền, thu hẹp policy và chạy lại cả positive lẫn negative test.

## 25. Những sai lầm thường gặp

- **Chỉ đọc workflow YAML:** bỏ sót quyền từ organization, runner và integration.
- **Cấp quyền ở workflow scope:** mọi job nhận quyền mà chỉ một job cần.
- **Dùng token ghi cho validation:** mã PR có thể publish hoặc sửa source.
- **Coi OIDC là không cần kiểm soát:** trust policy rộng vẫn cấp role production.
- **Bỏ qua runner identity:** host credential có thể vượt token job.
- **Chỉ kiểm tra permission simulator:** kết quả có thể khác effective runtime policy.
- **Coi timeout là deny:** không có bằng chứng enforcement.
- **Không kiểm tra side effect:** request bị từ chối nhưng một integration khác vẫn ghi.
- **Không kiểm tra action:** action có thể dùng token/secret của job.
- **Không lưu audit:** không thể chứng minh principal và decision.
- **Dùng production resource cho probe:** test có thể gây thay đổi thật.
- **Không chạy regression:** quyền có thể bị mở rộng lại trong lần sửa workflow sau.

## 26. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ giảm quyền và xác minh effective permission:

- **GitHub Actions Security Hardening:** quyền GITHUB_TOKEN, permission theo job, secret và untrusted input.
- **GitHub Actions documentation — Workflow permissions:** cách khai báo permission cho workflow và job.
- **GitLab CI/CD security guidance:** protected variables, runner và job token permissions.
- **AWS IAM documentation:** policy evaluation, effective permissions và policy simulator.
- **Microsoft Entra workload identity federation documentation:** issuer, subject, audience và trust mapping.
- **Google Cloud Workload Identity Federation documentation:** attribute mapping và principal access.
- **OWASP CI/CD Security Cheat Sheet:** least privilege cho pipeline, runner và credential.
- **NIST SP 800-53 Rev. 5:** access control, least privilege, separation of duties và audit.
- **NIST SP 800-207, Zero Trust Architecture:** xác minh principal và quyền theo ngữ cảnh.

Tên permission, API response và cách cấp token phụ thuộc nền tảng, phiên bản và cấu hình tổ chức. Hãy dùng tài liệu hiện hành, sandbox và audit của service đích để xác minh. Mục tiêu là chứng minh job chỉ đọc/ghi được đúng tài nguyên cần thiết, mọi thao tác ngoài phạm vi bị từ chối rõ ràng và kết luận được hỗ trợ bằng evidence có thể kiểm tra lại.
