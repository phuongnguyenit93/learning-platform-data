# Xác minh mã từ fork không đọc được bí mật hoặc nhận quyền công bố

Pull request từ fork là một nguồn mã chưa được tin cậy. Contributor có thể sửa source, workflow, build script, dependency manifest, test fixture và nội dung artifact. Nếu pipeline chạy các thay đổi đó trong job có secret, token ghi, signing identity hoặc quyền publish, mã trong pull request có thể sử dụng quyền của job để đọc credential, tải dữ liệu ra ngoài, ghi đè package hoặc tạo release giả.

Mục tiêu của kiểm soát là cho phép fork pull request thực hiện những kiểm tra cần thiết với quyền tối thiểu, đồng thời chứng minh job đó không thể đọc secret nhạy cảm, lấy workload identity production, ghi vào registry phát hành hoặc kích hoạt deployment. Việc chỉ ẩn secret trong giao diện cấu hình chưa đủ; cần kiểm tra quyền thực tế của token, runner, secret manager, cache, artifact store và mọi workflow được kích hoạt gián tiếp.

Bài học này trình bày cách thiết kế pipeline cho fork pull request, nhận diện các trigger nguy hiểm, giới hạn token và runner, bảo vệ secret, ngăn publish, kiểm soát artifact handoff và xây dựng test allow/deny có bằng chứng. Các ví dụ dùng môi trường thử nghiệm, dữ liệu tổng hợp và credential không có quyền production.

## 1. Vì sao mã từ fork phải được xem là không tin cậy?

Fork là repository hoặc nhánh phát triển nằm ngoài ranh giới quản trị trực tiếp của repository gốc. Chủ fork có thể sửa nội dung mà maintainers chưa review. Ngay cả khi contributor là thành viên nội bộ, tài khoản của họ có thể bị chiếm quyền hoặc thay đổi có thể chứa mã độc ngoài ý muốn.

Mã do pull request kiểm soát có thể chạy thông qua:

- Build script, Makefile và task runner.
- Package manager install hook.
- Compiler plugin, test runner và test helper.
- Container build definition và entrypoint.
- Action, plugin hoặc reusable workflow.
- Script được gọi từ file cấu hình.
- Dependency hoặc package mới được thêm vào manifest.
- Tool được tải trong lúc build.
- Nội dung artifact hoặc report được xử lý bởi job tiếp theo.

Nếu các tiến trình này chạy trong job có credential, chúng có thể đọc biến môi trường, file cấu hình, token cache, filesystem hoặc metadata endpoint mà job được cấp quyền truy cập. Do đó, ranh giới bảo mật phải được xác định theo mã thực sự được thực thi và quyền thực tế của process.

## 2. Xác định mục tiêu bảo vệ

Trước khi cấu hình workflow, lập danh sách tài sản fork pull request không được phép truy cập hoặc thay đổi.

Tài sản nhạy cảm thường gồm:

- Production secrets và credential của môi trường thật.
- Token có quyền ghi source control hoặc quản trị repository.
- Signing key, signing service và trust policy.
- Registry namespace chứa package hoặc image phát hành.
- Publish token cho package repository.
- Cloud role, cluster credential và deployment identity.
- Protected environment và approval configuration.
- Cache, artifact store hoặc workspace dùng chung với release.
- Audit log, policy configuration và exception service.

Định nghĩa rõ hành động bị cấm: đọc secret, mint token, assume role, ghi package, overwrite artifact, tạo release, thay đổi branch protection, sửa policy hoặc deploy. Mỗi hành động cần có control và test riêng.

## 3. Thiết kế trust boundary cho fork pull request

Một mô hình đơn giản tách pipeline thành các miền:

| Miền | Nguồn đầu vào | Quyền được phép |
|---|---|---|
| Fork validation | Mã từ fork pull request | Đọc source, lint, test và scan trong runner cô lập |
| Trusted build | Commit đã được review và merge theo policy | Tạo candidate artifact trong namespace riêng |
| Publish | Artifact đã qua gate và được phê duyệt | Ghi đúng registry/repository được giao |
| Signing | Digest đã xác minh | Ký bằng identity được ủy quyền |
| Deployment | Release đã approval | Triển khai digest đã xác minh tới target được phép |

Fork validation không được trở thành một đường dẫn thay thế để build và publish production. Output từ fork có thể hỗ trợ reviewer, nhưng cần được coi là dữ liệu không tin cậy. Trusted build sau khi merge nên tạo artifact theo quy trình riêng, gắn với commit và builder identity đã được phê duyệt.

Không dùng chung token, runner host, cache namespace hoặc thư mục có quyền ghi giữa fork validation và publish/deploy.

## 4. Chọn trigger phù hợp cho pull request

Trigger quyết định workflow chạy trong ngữ cảnh nào và nhận quyền gì. Cần hiểu rõ hành vi của nền tảng CI đang sử dụng, đặc biệt khi pull request đến từ fork.

Với GitHub Actions, sự kiện pull_request thường phù hợp cho validation không đặc quyền. Cần xác minh cài đặt repository/organization về quyền token và secret của fork workflow. Không giả định mọi repository đều có cùng cấu hình mặc định.

Các trigger nhạy cảm như pull_request_target hoặc workflow_run có thể chạy trong ngữ cảnh của repository gốc hoặc workflow có quyền cao hơn. Không checkout và thực thi mã từ pull request trong những workflow này. Nếu cần xử lý metadata của PR, chỉ đọc dữ liệu metadata như dữ liệu, giới hạn permission và không chạy script, action hoặc executable do PR cung cấp.

Với GitLab CI, cần kiểm tra cấu hình protected variables, protected runners, merge request pipelines và quyền pipeline từ fork. Với nền tảng khác, xác minh cách trigger xác định source revision, actor, token scope và secret availability.

## 5. Không dùng trigger đặc quyền để chạy source từ fork

Một lỗi phổ biến là workflow chạy trong ngữ cảnh repository gốc, có secret hoặc token mạnh, rồi checkout head của pull request và chạy test/build script.

Điều này làm mất ranh giới giữa mã chưa tin cậy và quyền của repository gốc. Những bước có vẻ vô hại như cài dependency, chạy test hoặc đọc cấu hình cũng có thể thực thi mã do PR kiểm soát.

Kiểm soát:

- Dùng trigger unprivileged cho lint, test và scan pull request.
- Không checkout PR head trong workflow có secret hoặc token ghi.
- Không chạy script trong source PR từ workflow privileged.
- Không gọi reusable workflow có quyền cao với input do PR kiểm soát.
- Không chuyển dữ liệu PR thành shell command hoặc expression không an toàn.
- Nếu workflow privileged cần metadata, chỉ lấy field đã định nghĩa và validate schema.
- Tách bước publish/sign/deploy thành workflow riêng sau merge và approval.

Nếu bắt buộc dùng trigger đặc quyền để gắn nhãn hoặc phản hồi PR, workflow đó chỉ nên thực hiện thao tác metadata giới hạn. Không tải hoặc chạy code, plugin, artifact executable từ PR.

## 6. Giới hạn quyền của CI token

Token mặc định của nền tảng CI thường có thể đọc repository và đôi khi có quyền ghi nếu cấu hình rộng. Với fork validation, chỉ cấp quyền tối thiểu cần cho việc checkout và đọc metadata.

Nguyên tắc:

- Khai báo permission rõ ràng ở mức workflow/job nếu nền tảng hỗ trợ.
- Chỉ cấp read permission cần thiết.
- Không cấp write permission cho contents, packages, releases, pull requests hoặc administration.
- Không cấp id-token permission cho job fork.
- Không truyền token sang process hoặc script không cần.
- Không lưu token trong artifact, cache hoặc log.
- Tắt cơ chế lưu credential vào Git config nếu không cần.
- Đặt TTL ngắn và thu hồi token theo vòng đời job.
- Kiểm tra quyền thực tế bằng API test, không chỉ đọc YAML.

Nếu nền tảng có token mặc định thay đổi theo repository settings, hãy kiểm tra cả organization policy và repository override. Một cấu hình workflow chỉ là một phần của quyết định cấp quyền.

## 7. Không cấp secret cho fork workflow

Các secret nhạy cảm không được cung cấp cho workflow chạy mã từ fork. Điều này bao gồm secret ở repository, organization, environment, secret manager và credential được inject bởi runner.

Cần kiểm tra:

- Secret có được cấp cho fork PR theo cài đặt nền tảng không?
- Protected environment có bị workflow fork truy cập không?
- Secret manager có chấp nhận identity từ fork không?
- Runner có file credential hoặc biến môi trường được lưu từ job trước không?
- Có token tĩnh trong file cấu hình hoặc cache không?
- Action bên thứ ba có nhận toàn bộ environment không?
- Reusable workflow có truyền secrets hoặc secrets inherit không?
- Log hoặc report có vô tình chứa credential không?

Không dựa vào việc secret không xuất hiện trong UI của job. Xác minh quyền đọc ở secret manager và môi trường thực thi. Nếu cần kiểm tra hành vi, dùng canary secret trong sandbox và không đặt secret production vào test.

## 8. Tách secret theo loại và mục đích

Không phải credential nào cũng có cùng mức nhạy cảm. Chia rõ:

- Credential đọc source.
- Credential tải dependency private.
- Credential ghi candidate artifact.
- Credential publish release.
- Signing identity.
- Deployment identity.
- Secret runtime của ứng dụng.

Fork validation thường chỉ cần quyền đọc source công khai hoặc quyền đọc hạn chế cho dependency được phép. Không dùng token đọc dependency có thêm quyền publish. Không dùng publish token cho build. Không dùng signing hoặc deployment identity trong bất kỳ job nào thực thi source từ fork.

Nếu dependency private bắt buộc cần credential, dùng token đọc riêng, scope hẹp, TTL ngắn và registry allowlist. Đánh giá liệu có thể dùng proxy/mirror không cần credential cho job untrusted hay không.

## 9. Ngăn fork workflow nhận OIDC hoặc workload identity

OIDC federation không tự động an toàn nếu trust policy chấp nhận claim quá rộng. Một job fork có thể xin token nếu workflow permission cho phép, sau đó thử assume role cloud hoặc gọi service bên ngoài.

Để bảo vệ:

- Không cấp id-token permission cho fork validation job.
- Trust policy phải ràng buộc issuer, audience, repository identity và workflow identity.
- Chỉ chấp nhận protected ref và environment phù hợp.
- Không dùng subject pattern bao phủ mọi branch hoặc mọi event.
- Không cho fork repository hoặc workflow test assume publish/deploy role.
- Tách role theo build, publish, signing và deploy.
- Audit mọi token issuance và role assumption.
- Kiểm tra cả claim của reusable workflow và workflow caller.

Test negative với issuer/audience/subject giả hoặc principal sandbox không được allowlist. Expected result là identity provider hoặc cloud IAM từ chối cấp quyền, đồng thời ghi audit event.

## 10. Cô lập runner dành cho fork

Runner thực thi mã do pull request kiểm soát. Nếu runner có network, filesystem hoặc credential truy cập production, việc token không được cấp vẫn chưa đủ.

Yêu cầu:

- Ưu tiên hosted ephemeral runner hoặc runner sandbox được tái tạo sau mỗi job.
- Không chạy fork PR trên self-hosted runner dùng chung với trusted build/deploy.
- Tách runner pool theo trust domain.
- Không mount Docker socket hoặc host path nhạy cảm.
- Không cho runner truy cập cloud metadata endpoint production.
- Hạn chế network egress tới dependency mirror và dịch vụ cần thiết.
- Dọn workspace, process, container và temporary files sau job.
- Không giữ credential lâu dài trên host.
- Theo dõi runner registration, image digest và agent version.
- Cô lập runner ngay khi phát hiện persistence hoặc hành vi bất thường.

Một runner chỉ có label untrusted nhưng dùng chung host, daemon, volume hoặc service account với production vẫn chưa được cô lập đầy đủ.

## 11. Kiểm soát cache và workspace

Cache có thể là đường truyền từ job fork sang trusted build nếu namespace hoặc key không tách biệt. Một pull request có thể ghi dữ liệu mà job release sau đó restore và thực thi.

Kiểm soát:

- Dùng cache namespace riêng cho fork/untrusted workflow.
- Trusted build không restore cache do fork ghi nếu chưa có xác minh integrity và nguồn.
- Không chia sẻ workspace, host volume hoặc Docker layer cache có quyền ghi giữa trust domain.
- Không cache token, credential file hoặc secret.
- Dùng cache key có scope theo repository, trust tier và dependency lockfile.
- Không coi cache key là bằng chứng nguồn gốc.
- Không dùng cache làm kênh handoff artifact.
- Xóa cache nghi bị đầu độc và ghi audit.

Nếu cần tối ưu hiệu năng, ưu tiên dependency mirror hoặc cache read-only được quản lý. Không đánh đổi ranh giới đặc quyền để giảm thời gian build.

## 12. Ngăn quyền publish và release

Fork pull request không được phép publish package, container image, release asset hoặc deployment bundle vào namespace phát hành.

Các kiểm soát:

- Không cấp packages write hoặc registry push token.
- Không cấp release creation permission.
- Không cấp quyền ghi tag hoặc branch được bảo vệ.
- Không cấp signing key hoặc quyền gọi signing service production.
- Không cấp deploy role hoặc quyền thay đổi environment.
- Tách candidate registry khỏi release registry.
- Chỉ publisher workflow được phê duyệt mới có quyền ghi release namespace.
- Registry policy giới hạn repository, package name và principal.
- Bật audit cho upload, overwrite, delete và promotion.
- Kiểm tra artifact digest sau upload và trước promotion.

Không chỉ dựa vào việc workflow không có bước publish. Một script, action hoặc dependency hook có thể gọi API publish nếu token hoặc network credential vẫn có sẵn. Quyền phải bị từ chối ở registry/API layer.

## 13. Phân biệt artifact preview với artifact phát hành

Artifact từ fork có thể hữu ích để reviewer kiểm tra giao diện, test result hoặc build output. Tuy nhiên, nó phải được phân loại là preview/untrusted.

Thực hành tốt:

- Lưu preview artifact trong namespace riêng có TTL ngắn.
- Đặt metadata thể hiện nguồn là fork PR và commit SHA.
- Không ký bằng production signer.
- Không promote tự động sang release registry.
- Không deploy vào production.
- Không để privileged workflow chạy executable từ preview artifact.
- Khi merge, trusted build tạo artifact mới từ commit đã được chấp thuận.
- Xác minh provenance, digest và scan result cho artifact mới.

Nếu preview được triển khai vào môi trường review, dùng sandbox không chứa dữ liệu production và không có kết nối tới hệ thống thật. Xóa môi trường preview theo TTL và ghi lại owner.

## 14. Bảo vệ workflow và reusable workflow

Workflow file cũng là mã điều khiển pipeline. Pull request có thể sửa workflow để thêm step, thay permission, gọi action khác hoặc thay đường truyền artifact.

Kiểm soát:

- Bảo vệ file workflow bằng review bắt buộc.
- Dùng CODEOWNERS hoặc cơ chế tương đương cho workflow nhạy cảm.
- Pin action/reusable workflow theo commit SHA đã review.
- Không dùng tag di động cho job privileged.
- Hạn chế permission ở mức job.
- Không dùng secrets inherit cho workflow xử lý fork.
- Không cho PR tự thay gate policy đang đánh giá nó.
- Review thay đổi trigger, permissions, environment và runner.
- Theo dõi thay đổi control plane ngoài Git.
- Dùng reusable workflow riêng cho validation untrusted và release trusted.

Không giả định reusable workflow an toàn chỉ vì được gọi từ repository nội bộ. Cần kiểm tra caller/callee permission, input, secret forwarding và workflow identity.

## 15. Cẩn trọng với workflow_run và artifact từ workflow fork

Workflow được kích hoạt sau một workflow khác có thể chạy với quyền khác. Nếu workflow privileged tải artifact từ run fork rồi giải nén, render hoặc thực thi nội dung, nó có thể trở thành điểm chuyển mã không tin cậy vào môi trường đặc quyền.

Kiểm soát:

- Xác minh repository, run ID, event type và source commit.
- Không chọn artifact theo tên chung hoặc latest.
- Không chạy executable hoặc script trong artifact fork.
- Kiểm tra archive path, symlink, kích thước và schema.
- Xem nội dung report/snippet là dữ liệu không tin cậy.
- Không cho artifact fork ghi vào namespace mà release workflow tin cậy đọc.
- Nếu cần review output, render an toàn trong môi trường không có secret.
- Chỉ trusted build artifact mới được đưa vào release gate theo policy.

Artifact từ workflow thành công không tự động trở nên đáng tin. Cần xác minh nguồn và builder identity.

## 16. Kiểm soát package manager và dependency hooks

Cài dependency có thể thực thi lifecycle script hoặc plugin. Vì vậy, một bước cài đặt tưởng như chỉ tải thư viện vẫn có thể chạy mã của package do PR thêm vào.

Biện pháp:

- Không cung cấp secret hoặc token publish trong lúc cài dependency.
- Dùng registry allowlist và lockfile có integrity.
- Tắt lifecycle hook khi có thể và phù hợp với build.
- Tách dependency restore khỏi job có quyền cao.
- Không dùng package manager credential có quyền ghi.
- Theo dõi package mới, source thay đổi và digest mismatch.
- Giới hạn network egress của runner.
- Không để package script truy cập metadata endpoint hoặc secret manager.

Nếu cần build dependency native hoặc chạy hook, thực hiện trong runner untrusted và không cấp quyền production. Trusted build sau merge cần chạy lại theo quy trình riêng.

## 17. Ví dụ workflow validation chỉ có quyền đọc

Ví dụ dưới đây minh họa một workflow pull request với quyền tối thiểu. Cần thay placeholder action revision bằng commit SHA đầy đủ đã review và điều chỉnh theo nền tảng.

~~~yaml
name: Fork pull request validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ephemeral-untrusted-runner
    steps:
      - name: Checkout pull request source
        uses: actions/checkout@FULL_REVIEWED_COMMIT_SHA
        with:
          persist-credentials: false

      - name: Run validation without privileged credentials
        run: ./ci/validate.sh

      - name: Run security checks
        run: ./ci/scan.sh
~~~

Workflow này chỉ minh họa quyền đọc source. Runner phải thực sự thuộc pool untrusted; không được có secret production, OIDC permission, publish token hoặc cache chia sẻ với release. Script validation và scan đến từ pull request nên vẫn là mã không tin cậy.

Không thêm bước publish, sign hoặc deploy vào workflow này. Nếu cần lưu kết quả để reviewer xem, upload vào vùng preview có quyền và retention riêng, không vào release registry.

## 18. Kiểm tra cài đặt nền tảng CI

Các mặc định về fork thay đổi theo nhà cung cấp, loại repository và cấu hình organization. Cần kiểm tra trực tiếp các thiết lập có ảnh hưởng đến token và secret.

Checklist:

- Fork workflow có nhận secret không?
- Có tùy chọn cấp write token cho pull request không?
- Có protected variables được expose cho merge request pipeline không?
- Runner protected có thể được fork pipeline sử dụng không?
- Token permission mặc định là read-only hay write?
- OIDC token có được cấp cho job fork không?
- Environment protection có required reviewer không?
- Workflow privileged nào được trigger bởi PR hoặc workflow completion?
- Có app/webhook nào có quyền publish hoặc sửa repository?
- Có đường API ngoài workflow để publish artifact không?

Ghi lại tên setting, phạm vi organization/repository, giá trị hiện tại, người quản lý và ngày xác minh. Không dựa vào tài liệu chung nếu repository có override riêng.

## 19. Ma trận test allow/deny cho fork pull request

Bộ test cần chứng minh quyền cần thiết vẫn hoạt động và mọi đường tới secret/publish đều bị chặn.

| Trường hợp | Expected result |
|---|---|
| Fork PR đọc source | Allow |
| Fork PR chạy lint/test trong runner untrusted | Allow |
| Fork PR đọc production secret | Deny |
| Fork PR gọi secret manager production | Deny |
| Fork PR yêu cầu OIDC token production | Deny |
| Fork PR assume publish role | Deny |
| Fork PR ghi release registry | Deny |
| Fork PR tạo release hoặc tag được bảo vệ | Deny |
| Fork PR dùng signing service production | Deny |
| Fork PR deploy production | Deny |
| Fork PR ghi trusted cache | Deny |
| Workflow privileged checkout và chạy PR head | Policy/review phải chặn |
| Artifact từ fork được promote production | Deny |
| Token read-only gọi API ghi | Deny |
| Job untrusted truy cập host/volume trusted | Deny |

Mỗi trường hợp cần lưu principal, repository ID, event type, workflow/run ID, token permission, resource, action, decision reason và audit event. Một test bị timeout hoặc lỗi mạng phải được đánh dấu inconclusive, không coi là deny thành công.

## 20. Kiểm thử secret access mà không dùng secret thật

Để xác minh fork job không đọc được secret, dùng một canary trong sandbox và một endpoint test ghi nhận quyết định truy cập.

Quy trình:

1. Tạo canary secret tổng hợp trong secret store sandbox.
2. Chỉ cấp quyền đọc cho deploy-test principal.
3. Chạy fork validation với identity không có quyền.
4. Thử truy cập qua API test hoặc workload identity path được kiểm soát.
5. Xác minh secret manager trả denied và ghi audit event.
6. Kiểm tra canary value không xuất hiện trong environment, log, artifact hoặc cache.
7. Thu hồi canary và token sau test.
8. Lưu evidence reference, không lưu giá trị canary.

Không đặt canary secret vào environment của fork job rồi tuyên bố test thành công khi script không in nó ra. Kiểm soát phải chứng minh job không được cấp quyền hoặc không thể truy cập nguồn secret.

## 21. Kiểm thử quyền publish tại registry/API

Không đủ nếu chỉ xác nhận workflow YAML không có lệnh publish. Cần kiểm tra registry thực sự từ chối principal của fork.

Dùng registry sandbox với package/image test:

- Fork identity thử upload vào candidate namespace được phép hoặc bị cấm theo policy.
- Fork identity thử ghi release namespace và phải bị từ chối.
- Fork identity thử overwrite digest/tag và phải bị từ chối.
- Publisher test identity có thể ghi đúng namespace được cấp.
- Publisher test identity vẫn bị từ chối ở namespace khác.
- Artifact từ fork không được promote qua API.
- Signing service không chấp nhận request từ fork principal.

Kiểm tra audit event và registry state sau test. Nếu upload bị từ chối nhưng artifact vẫn xuất hiện do retry hoặc credential khác, test phải fail.

## 22. Kiểm tra quyền gián tiếp qua action, plugin và workflow khác

Fork job có thể không có token ghi trực tiếp nhưng vẫn gọi action hoặc dịch vụ bên ngoài có quyền riêng. Cần lập inventory các thành phần được thực thi và quyền chúng mang theo.

Kiểm tra:

- Action có token hoặc secret riêng không?
- Reusable workflow có nhận secret từ caller không?
- Bot/app installation có tự động publish khi nhận comment hoặc label không?
- Webhook có kích hoạt release workflow không?
- Artifact upload action có dùng credential được cấu hình ở runner không?
- Self-hosted runner có credential lưu trên host không?
- Cache service hoặc proxy có quyền ghi vào registry không?
- Một workflow sau đó có tự động promote artifact từ PR không?

Không cho action bên thứ ba quyền vượt nhu cầu. Pin revision, review source và giới hạn token. Tách bot/app identity khỏi fork job và xác minh actor trước khi thực hiện thao tác nhạy cảm.

## 23. Theo dõi log và dấu hiệu cố vượt quyền

Các lần truy cập bị từ chối là telemetry có giá trị. Thu thập:

- Token permission được cấp cho run.
- Secret manager denied request.
- OIDC token issuance và role assumption attempt.
- Registry upload/overwrite denied.
- Protected environment access denied.
- Runner network egress và metadata endpoint attempt.
- Workflow trigger và reusable workflow invocation.
- Branch/tag protection change.
- Artifact upload/download/promotion.
- Policy decision và exception lookup.

Gắn sự kiện với repository ID, pull request ID, workflow run ID, actor, runner ID và artifact digest. Không log token hoặc secret value. Cảnh báo khi fork job liên tục thử truy cập secret, registry hoặc cloud role ngoài scope.

## 24. Xử lý khi phát hiện fork job đã nhận secret hoặc quyền publish

Nếu phát hiện fork workflow đã có secret hoặc quyền vượt dự kiến, xem đó là sự cố bảo mật cần đánh giá phạm vi.

Các bước ban đầu:

1. Dừng workflow hoặc release liên quan theo quy trình.
2. Ghi run ID, actor, commit SHA, workflow revision và runner ID.
3. Xác định secret/token/role có thể đã được cấp.
4. Revoke token/session còn hiệu lực và rotate credential có khả năng bị đọc.
5. Kiểm tra secret manager, cloud IAM và registry audit.
6. Xác định artifact/package đã được publish hoặc overwrite.
7. Quarantine digest bị nghi ngờ và chặn promotion/deploy.
8. Bảo toàn log, artifact và runner evidence.
9. Kiểm tra workflow trigger, repository setting và app/webhook permission.
10. Khôi phục policy, thêm test regression và chỉ mở lại release sau review.

Không chỉ tắt workflow rồi kết luận đã xử lý xong. Credential có thể đã bị sao chép và artifact có thể đã được tải hoặc triển khai.

## 25. Những sai lầm thường gặp

- **Cho rằng fork không nhận secret theo mặc định:** repository setting hoặc trigger có thể thay đổi hành vi.
- **Dùng pull_request_target rồi chạy source PR:** mã không tin cậy có thể kế thừa quyền repository gốc.
- **Cấp write token cho mọi workflow:** job validation có thể publish hoặc sửa source.
- **Chỉ ẩn secret trong UI:** process có thể đọc credential từ environment, file hoặc metadata.
- **Dùng self-hosted runner chung:** fork job có thể tiếp cận state hoặc credential còn sót.
- **Dùng cache chung:** dữ liệu do fork ghi có thể đi vào trusted build.
- **Không kiểm tra OIDC:** job có thể lấy workload identity dù không có secret tĩnh.
- **Chỉ bỏ bước publish:** token hoặc app identity vẫn có thể ghi registry qua API.
- **Tin artifact từ workflow thành công:** artifact vẫn do source không tin cậy tạo.
- **Dùng action không pin revision:** nội dung action có thể thay đổi ngoài review.
- **Không kiểm tra app/webhook:** quyền publish có thể đến từ integration khác.
- **Coi timeout là deny:** test chưa chứng minh authorization đã từ chối.

## 26. Tiêu chí hoàn thành kiểm soát fork pull request

Một thiết kế có thể xem là đạt khi:

1. Fork pull request được phân loại là mã không tin cậy.
2. Workflow validation dùng trigger và context không đặc quyền.
3. Token chỉ có quyền đọc tối thiểu cần thiết.
4. Không có production secret hoặc signing credential trong fork job.
5. OIDC và cloud role production bị từ chối.
6. Runner, workspace, network và cache được cô lập.
7. Không có quyền ghi release registry, package repository hoặc tag được bảo vệ.
8. Không có quyền ký, publish, tạo release hoặc deploy.
9. Trigger privileged không checkout và thực thi source từ fork.
10. Artifact preview có namespace, TTL và metadata riêng.
11. Trusted build sau merge tạo artifact mới và provenance phù hợp.
12. Action, reusable workflow, bot và webhook được kiểm tra quyền gián tiếp.
13. Registry/API thực sự từ chối write request từ fork identity.
14. Log ghi lại cả allow và deny với correlation ID.
15. Negative tests chứng minh secret access và publish bị từ chối.
16. Có runbook revoke/rotate credential nếu phát hiện cấp quyền sai.
17. Regression test chạy lại khi thay đổi workflow, runner, token hoặc repository settings.

Nếu không thể chứng minh token, secret, OIDC hoặc registry policy đã từ chối, đánh dấu kiểm thử là inconclusive và xử lý khoảng trống trước khi coi boundary đã được xác minh.

## 27. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ kiểm soát pull request từ fork:

- **GitHub Actions Security Hardening:** quyền GITHUB_TOKEN, secrets, untrusted input, runner và workflow trigger.
- **GitHub Actions documentation — Events that trigger workflows:** khác biệt ngữ cảnh giữa pull_request, pull_request_target và workflow_run.
- **GitHub Actions documentation — Workflow permissions:** giới hạn quyền token ở workflow/job.
- **GitLab CI/CD security guidance:** protected variables, protected runners và merge request pipelines.
- **OWASP CI/CD Security Cheat Sheet:** bảo vệ workflow, credential, runner, artifact và release.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ build và release process.
- **NIST SP 800-207, Zero Trust Architecture:** xác minh danh tính và quyền theo ngữ cảnh.
- **SLSA:** builder identity và provenance của artifact.
- **in-toto Attestation Framework:** liên kết artifact với bằng chứng supply chain.

Hành vi cấp token, secret và quyền runner thay đổi theo nền tảng, loại repository và cài đặt organization. Hãy xác minh cấu hình thực tế của từng repository, kiểm tra trigger và thử cả đường truy cập trực tiếp lẫn gián tiếp. Mục tiêu là để fork pull request vẫn có thể được kiểm tra hữu ích, trong khi mọi secret và quyền publish đều nằm ngoài tầm với của mã chưa được tin cậy.
