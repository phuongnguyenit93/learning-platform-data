# Pull request

## Mục tiêu bài học

Sau bài này, bạn có thể xác định các điểm có thể bị khai thác trong vòng đời pull request (PR); đánh giá độ tin cậy của source branch, fork, contributor, workflow và runner; thiết kế branch protection, review và approval phù hợp; giới hạn quyền của CI token, secrets và deployment identity; đồng thời bảo vệ dependency, cache, artifact và kết quả kiểm thử. Bạn cũng sẽ biết cách kiểm soát mã không đáng tin trong pipeline, phát hiện thay đổi workflow nhạy cảm, điều tra sự cố và kiểm thử PR security trong phạm vi được phê duyệt.

## 1. Pull request là gì và vì sao thuộc attack surface?

**Pull request (PR)** là đề xuất đưa thay đổi từ một branch hoặc repository nguồn vào branch đích. PR thường kích hoạt các hoạt động như checkout mã, chạy build/test, lint, SAST, secret scanning, dependency scanning, tạo artifact, review và cuối cùng là merge.

PR là một ranh giới tin cậy quan trọng vì nội dung thay đổi có thể đến từ contributor bên ngoài, fork, bot, dependency update hoặc tài khoản nội bộ bị chiếm. Khi CI chạy mã từ PR, mã đó có thể thực thi trong môi trường runner với quyền truy cập file, network, token, cache và secrets mà workflow được cấp.

Các thành phần thuộc PR attack surface gồm:

- Repository, branch nguồn, branch đích và fork.
- Người tạo PR, reviewer, CODEOWNERS, bot và service identity.
- Workflow CI, action/plugin, script build và test.
- Runner, container, VM, workspace và cache.
- Token/API credential, secret, OIDC identity và deployment environment.
- Dependency, package registry, submodule và Git LFS.
- Artifact, test report, coverage, build provenance và attestation.
- Required status checks, branch protection, merge queue và bypass permission.
- Webhook, repository app, integration và notification.

Một PR nhỏ vẫn có thể thay đổi workflow, dependency, test script hoặc cấu hình build để chiếm runner. Vì vậy, review cần đánh giá cả mã ứng dụng lẫn cách pipeline xử lý mã đó.

## 2. Luồng PR và các trust boundary

Một quy trình thường gặp:

```mermaid
flowchart TD
    C[Contributor / fork] --> P[Pull request]
    P --> G[Repository policy and permissions]
    G --> R[Review / CODEOWNERS / approvals]
    G --> CI[CI workflow]
    CI --> W[Runner executes code]
    W --> T[Tests and security checks]
    T --> A[Artifact and reports]
    R --> M[Merge gate]
    T --> M
    M --> B[Protected branch]
    B --> D[Trusted build and deployment]
```

Các ranh giới tin cậy quan trọng:

- **Contributor → repository:** ai được mở PR, sửa branch và thay workflow?
- **Fork → base repository:** mã từ fork được chạy với quyền nào?
- **PR code → CI runner:** script và dependency có thể thực thi lệnh gì?
- **Runner → secrets/token:** workflow có thể đọc hoặc sử dụng credential nào?
- **Workflow → artifact/cache:** dữ liệu do PR tạo ra có được workflow đặc quyền tin cậy không?
- **Review → merge:** approval có gắn với đúng commit cuối cùng không?
- **Merged code → deployment:** chỉ mã từ branch/release đáng tin mới được triển khai chứ?

Không coi việc PR được tạo trong repository nội bộ là bằng chứng rằng mã an toàn. Tài khoản nội bộ có thể bị chiếm; branch có thể chứa mã do bên thứ ba đóng góp; dependency script cũng có thể thực thi trong CI.

## 3. Inventory PR security

Lập inventory cho repository và pipeline để biết ai có thể thay đổi gì, mã được thực thi ở đâu và quyền nào được cấp.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Repository | Tên, owner, visibility và mức độ quan trọng |
| Target branch | Branch được bảo vệ và branch release |
| PR sources | Internal branch, fork, bot hoặc automation |
| Contributors | Quyền tạo branch, push, approve và merge |
| Review policy | CODEOWNERS, số approval, stale approval và dismissal |
| Workflow triggers | `pull_request`, `pull_request_target`, `workflow_run`, push hoặc trigger khác |
| Workflow permissions | Token scope, job permissions và secret access |
| Runner | Hosted/self-hosted, ephemeral/persistent, labels và network access |
| Secrets/identity | Repository/org/environment secret, OIDC role và token lifetime |
| Dependencies | Registry, lockfile, action, submodule và native tool |
| Cache/artifacts | Key, scope, retention, provenance và consumer workflow |
| Required checks | Check name, source workflow/app và merge policy |
| Merge/deploy | Merge queue, bypass, environment approval và deployment identity |
| Audit | PR event, review, workflow, permission và branch changes |
| Owner | Repository, platform/security và application team |

Nguồn khám phá gồm repository settings, branch/ruleset configuration, CODEOWNERS, workflow YAML, runner group, environment policy, organization permissions, audit log, dependency manifest và CI execution history. Kiểm kê cả repository template và reusable workflow vì một cấu hình sai có thể ảnh hưởng nhiều dự án.

## 4. Xác định độ tin cậy của PR source

PR có thể đến từ branch cùng repository, fork công khai, fork riêng, bot hoặc hệ thống tự động. Mỗi nguồn có trust level và quyền khác nhau.

Các câu hỏi cần trả lời:

- Contributor có quyền ghi vào repository hay chỉ có quyền tạo fork?
- Ai kiểm soát branch nguồn và commit được đề xuất?
- Có commit từ nhiều tác giả hoặc bot trong cùng PR không?
- PR có thay đổi workflow, build script, dependency hoặc test fixture không?
- Có submodule, Git LFS pointer hoặc package được tải từ nguồn mới không?
- CI có chạy mã trước khi review hay trước khi approval không?
- Mã từ fork có thể truy cập runner persistent hoặc network nội bộ không?

### 4.1. Fork và mã không đáng tin

Fork có thể do bất kỳ người nào kiểm soát. Mã trong fork phải được coi là không đáng tin ngay cả khi PR được mở bởi contributor quen thuộc. CI nên chạy với quyền tối thiểu, không có production secret, không có quyền ghi repository và không có đường mạng đến hệ thống nội bộ nhạy cảm.

Một workflow test thông thường có thể cần đọc source và chạy test. Điều đó không có nghĩa nó cần quyền tạo release, sửa branch, đọc deployment key hoặc truy cập cloud production.

### 4.2. Bot và dependency update

Bot như dependency updater hoặc release automation vẫn là identity có quyền. Kiểm tra app installation permission, token scope, repository selection và khả năng bot sửa workflow hoặc lockfile. PR do bot tạo cần review theo policy; không tự động tin mọi dependency update chỉ vì tác giả là bot.

### 4.3. PR nội bộ

PR từ branch cùng repository có thể được chạy với quyền khác PR từ fork tùy nền tảng và cấu hình. Không dùng nhãn “internal” để bỏ qua review. Tài khoản có quyền push có thể bị chiếm hoặc bị lạm dụng; workflow và runner vẫn cần least privilege.

## 5. Branch protection và merge policy

Branch protection hoặc repository ruleset giúp bảo đảm thay đổi chỉ được merge khi đáp ứng điều kiện đã định.

Các kiểm soát thường cần:

- Yêu cầu pull request thay cho push trực tiếp vào branch quan trọng.
- Số lượng approval phù hợp với mức rủi ro.
- CODEOWNERS review cho thư mục workflow, IAM, deployment, security policy và thành phần nhạy cảm.
- Dismiss stale approvals khi commit mới được thêm.
- Yêu cầu approval từ người khác với người tạo hoặc người push cuối nếu nền tảng hỗ trợ.
- Yêu cầu status check đáng tin cậy trước merge.
- Yêu cầu branch cập nhật với base hoặc dùng merge queue.
- Chặn force push và xóa branch bảo vệ.
- Giới hạn quyền bypass cho admin, bot và automation.
- Yêu cầu signed commit/tag nếu phù hợp với chính sách provenance.

### 5.1. Approval phải gắn với commit được merge

Nếu reviewer phê duyệt một commit nhưng contributor tiếp tục push thay đổi quan trọng, approval cũ có thể không còn phản ánh nội dung cuối cùng. Dùng stale approval dismissal hoặc yêu cầu review lại sau thay đổi. Kiểm tra nền tảng xử lý approval của người push cuối và các trường hợp rebase/squash như thế nào.

### 5.2. CODEOWNERS

CODEOWNERS giúp định tuyến review đến người hiểu rõ phần code hoặc cấu hình. Cần bảo vệ chính file CODEOWNERS và bảo đảm ruleset thực sự yêu cầu review từ code owner. Chỉ thêm tên vào file mà không bật enforcement không tạo ra gate bắt buộc.

Đặt owner cho:

- CI workflow, reusable workflow và action pinning.
- Build/release/deploy scripts.
- IaC, IAM policy, secret handling và network configuration.
- Authentication, authorization và cryptography.
- Database migration, data export và backup logic.
- Dependency policy, package publishing và artifact signing.

### 5.3. Bypass và emergency merge

Quyền bypass có thể vô hiệu hóa các điều kiện review/check. Giới hạn người hoặc role được bypass; yêu cầu lý do, ticket và audit; cảnh báo mọi lần sử dụng. Emergency merge cần có review sau sự kiện và không được biến thành con đường triển khai thông thường.

## 6. Review nội dung PR

Review cần tập trung vào tác động bảo mật và thay đổi trust boundary, không chỉ kiểm tra code style.

Reviewer nên chú ý:

- Thay đổi authentication, authorization, session hoặc tenant boundary.
- Thêm endpoint, listener, port, webhook hoặc egress destination.
- Thay đổi secret, token, key, certificate hoặc IAM permission.
- Thêm dependency, package registry, action hoặc native binary.
- Thay đổi workflow trigger, job permission, runner label hoặc environment.
- Thay đổi test script, build hook, post-install script hoặc shell command.
- Thay đổi Dockerfile, base image, build context hoặc entrypoint.
- Thêm upload/download, archive extraction, file parser hoặc deserializer.
- Thay đổi logging, tracing, telemetry hoặc data retention.
- Thay đổi artifact path, cache key, signing và release process.

### 6.1. Đánh giá diff theo ngữ cảnh

Một diff nhỏ có thể kích hoạt script lớn hoặc thay đổi dependency được chạy ở build time. Xem các file được tham chiếu, package scripts, reusable workflow và action version. Kiểm tra lockfile cùng manifest; chỉ review `package.json` hoặc `pyproject.toml` mà bỏ qua lockfile có thể không thấy dependency graph thực tế.

### 6.2. Generated file và binary

Binary, generated file, vendored code và minified asset khó review bằng diff văn bản. Yêu cầu provenance, checksum, source mapping hoặc quy trình tái tạo. Không chấp nhận binary mới chỉ vì PR có file source đi kèm; cần xác minh artifact được tạo từ source nào và bằng toolchain nào.

### 6.3. Review automation

AI reviewer, bot comment và static analyzer có thể hỗ trợ phát hiện vấn đề nhưng không nên tự động cấp approval cho thay đổi đặc quyền nếu chưa có policy và kiểm chứng phù hợp. Người review chịu trách nhiệm đánh giá nội dung cuối cùng và bằng chứng kiểm thử.

## 7. CI workflow và quyền token

CI workflow thường dùng token để checkout source, đọc metadata, tải artifact, cập nhật status hoặc tương tác repository. Token có quyền vượt nhu cầu có thể biến một PR độc hại thành đường chiếm repository.

Nguyên tắc:

- Đặt permission mặc định ở mức tối thiểu, ví dụ chỉ đọc nội dung repository nếu job chỉ cần checkout/test.
- Cấp quyền ghi riêng ở job cần publish comment, update release hoặc deploy.
- Không dùng token có quyền admin hoặc organization-wide cho workflow test.
- Tách workflow kiểm thử PR khỏi workflow release/deployment.
- Giới hạn token theo repository, environment, audience và thời gian.
- Không truyền token vào process hoặc action không cần thiết.
- Không in token, header authorization hoặc secret ra log.
- Review quyền của reusable workflow và action được gọi.

Ví dụ cấu hình minh họa với GitHub Actions:

```yaml
name: pull-request-checks
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
      - name: Run tests
        run: ./scripts/test.sh
```

`<REVIEWED_FULL_COMMIT_SHA>` là placeholder, cần thay bằng full commit SHA đã review và xác minh từ action upstream. Không dùng chuỗi placeholder như giá trị triển khai thực tế. Cú pháp và quyền cụ thể phụ thuộc nền tảng CI; áp dụng cùng nguyên tắc least privilege ở hệ thống tương ứng.

### 7.1. Pin action và reusable workflow

Tag như `@v1` có thể được cập nhật để trỏ đến commit khác. Pin action hoặc reusable workflow bằng immutable commit SHA khi nền tảng hỗ trợ; ghi lại nguồn, version và lý do nâng cấp. Theo dõi security advisory và review diff của action trước khi cập nhật.

Pinning không tự chứng minh code an toàn. Cần kiểm tra repository nguồn, maintainer, quyền action yêu cầu, script chạy và dependency của action.

### 7.2. Tránh quyền ghi trong workflow không tin cậy

Workflow xử lý PR từ fork không nên có `contents: write`, `packages: write`, quyền tạo release hoặc quyền truy cập environment production. Nếu cần comment/status, dùng cơ chế riêng với permission hẹp và không thực thi mã PR trong job giữ token ghi.

## 8. Rủi ro của `pull_request_target` và workflow đặc quyền

Một số nền tảng có trigger chạy workflow theo ngữ cảnh base repository nhưng nhận event từ PR, ví dụ `pull_request_target` trong GitHub Actions. Trigger này có thể chạy với quyền và secret của repository đích tùy cấu hình.

Rủi ro xuất hiện khi workflow đặc quyền checkout hoặc thực thi mã từ PR/fork. Một script build, test, package hook hoặc action trong mã không tin cậy có thể đọc token/secret và gửi ra ngoài.

Nguyên tắc:

- Không checkout rồi chạy code từ fork trong workflow có secret hoặc token ghi.
- Không chạy `npm install`, build script, test script hoặc Makefile do PR kiểm soát trong job đặc quyền.
- Không truyền PR title, branch name, commit message hoặc payload event trực tiếp vào shell command.
- Nếu cần comment hoặc label PR, chỉ xử lý metadata đã validate; không thực thi source code PR trong job đó.
- Tách job xử lý mã không tin cậy khỏi job dùng token có quyền ghi.
- Review mọi thay đổi trigger, permission, checkout ref và artifact handoff.

Không phải mọi workflow dùng trigger này đều nguy hiểm; rủi ro phụ thuộc vào việc workflow sử dụng context, token, secret và mã PR như thế nào. Cần review toàn bộ luồng dữ liệu và quyền runtime.

### 8.1. Shell injection từ metadata PR

PR title, branch name, commit message và tên file có thể chứa ký tự điều khiển shell. Tránh chèn expression trực tiếp vào script:

```yaml
# Không an toàn: dữ liệu PR được nội suy trực tiếp vào shell script
- run: echo "${{ github.event.pull_request.title }}"
```

Đưa dữ liệu vào environment variable rồi sử dụng như một biến được quote phù hợp:

```yaml
- name: Print pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
```

Đây là ví dụ cho shell kiểu POSIX. Với PowerShell hoặc shell khác, dùng cú pháp quote tương ứng. Không dùng `eval` hoặc nối chuỗi để tạo command từ metadata PR.

## 9. Secrets và credential trong CI

PR code có thể thực thi lệnh tùy ý trong runner. Nếu job cung cấp secret, mã PR có thể đọc secret từ environment, file, process memory hoặc credential helper và gửi ra network.

Kiểm soát:

- Không cấp production secret cho job chạy mã từ fork hoặc contributor chưa tin cậy.
- Tách secret test giả lập khỏi secret production.
- Dùng short-lived credential và workload identity/OIDC khi phù hợp.
- Ràng buộc OIDC trust theo repository, branch/tag, workflow, environment và audience.
- Không cho mọi branch hoặc mọi PR assume deployment role.
- Chỉ expose secret trong step thực sự cần, không ở toàn job nếu có thể.
- Mask log là lớp hỗ trợ, không phải cơ chế ngăn mã đọc secret.
- Rotate secret nếu có khả năng đã bị truy cập trong runner.
- Không đưa secret vào artifact, cache, test report hoặc crash dump.

### 9.1. OIDC và cloud role

OIDC giúp workflow lấy credential ngắn hạn thay cho lưu access key dài hạn. Nhưng trust policy phải giới hạn identity claim cụ thể. Nếu mọi branch hoặc workflow đều có thể assume role production, OIDC chỉ thay đổi cách cấp credential chứ không giảm quyền.

Tách role cho test, staging và production. Deployment role chỉ nên được cấp cho workflow chạy từ branch/tag/environment đã được bảo vệ và đáp ứng approval. Kiểm tra `sub`, `aud` và claim mà provider hỗ trợ.

### 9.2. Secret scanning

Secret scanning có thể phát hiện token hoặc private key trong diff và lịch sử repository. Kết hợp push protection, pre-commit scan và CI scan. Khi phát hiện secret, revoke/rotate trước, sau đó mới xử lý lịch sử Git nếu cần. Xóa secret khỏi diff không làm credential cũ mất hiệu lực.

## 10. Runner isolation và thực thi mã không tin cậy

Runner là môi trường thực thi code và thường có quyền đọc workspace, cache, token và network. Self-hosted runner persistent có nguy cơ bị nhiễm bẩn giữa các job nếu không được làm sạch và tái tạo.

Biện pháp:

- Ưu tiên runner ephemeral cho PR không tin cậy.
- Tách runner group theo trust level và repository.
- Không chạy PR công khai trên runner có quyền truy cập production network hoặc secret.
- Không để runner không tin cậy dùng chung host, workspace hoặc Docker socket với job đặc quyền.
- Hủy VM/container sau job và xóa workspace/cache tạm thời.
- Giới hạn outbound network theo dependency cần thiết.
- Không mount host credential, cloud metadata hoặc socket quản trị vào job.
- Cập nhật runner image và kiểm soát toolchain.
- Giới hạn CPU, memory, disk, process và job duration.
- Audit runner registration, label và permission thay đổi.

### 10.1. Container không tự tạo sandbox mạnh

Chạy job trong container không tự bảo đảm cô lập nếu container dùng privileged mode, host networking, hostPath rộng, Docker socket hoặc credential của host. Đánh giá kernel boundary, user namespace, capability, seccomp/AppArmor và quyền mount theo nền tảng.

### 10.2. Runner persistence và cross-job contamination

Một job có thể để lại file, process nền, credential helper hoặc thay đổi toolchain cho job tiếp theo. Với runner persistent, cần cleanup và kiểm tra integrity sau mỗi job; tuy nhiên, runner dùng cho mã không tin cậy nên được tái tạo từ image sạch trước khi chạy workload tin cậy.

## 11. Cache poisoning và artifact handoff

CI cache giúp tăng tốc build nhưng có thể trở thành kênh truyền dữ liệu giữa job hoặc branch. Nếu job không tin cậy ghi cache mà job đặc quyền đọc lại, attacker có thể thay package, binary hoặc script được sử dụng ở bước sau.

Kiểm soát cache:

- Tách cache theo repository, branch và trust level.
- Không để job PR ghi cache được job release/production tin cậy dùng trực tiếp.
- Dùng cache key bao gồm lockfile/toolchain và version phù hợp.
- Không cache secret, credential hoặc file chứa token.
- Xác minh artifact/cache trước khi sử dụng ở workflow đặc quyền.
- Có thể bỏ qua cache cho job nhạy cảm nếu không thể bảo đảm provenance.

### 11.1. Artifact do PR tạo

Build artifact, test report, coverage và package có thể chứa dữ liệu do PR kiểm soát. Workflow sau không nên tải artifact rồi thực thi chỉ vì artifact được upload từ cùng repository.

Gắn artifact với run ID, commit SHA, workflow identity và source branch. Kiểm tra provenance và checksum; chỉ promotion artifact được tạo từ source đã được merge vào branch bảo vệ và qua pipeline tin cậy.

### 11.2. Test report và HTML artifact

HTML report hoặc log có thể chứa script/markup do test output tạo. Khi xem artifact, dùng viewer an toàn hoặc tải về môi trường cô lập; không host HTML không tin cậy dưới origin có cookie/token đặc quyền. Redact secret và dữ liệu cá nhân trước khi upload.

## 12. Dependency và package supply chain trong PR

PR có thể thêm dependency mới, thay lockfile, đổi package source hoặc thêm script cài đặt. Package có thể chạy code ở install/build time hoặc cung cấp mã độc khi ứng dụng import.

Review:

- Package name, namespace, maintainer và registry.
- Version, lockfile, checksum/integrity field và transitive dependency.
- Install/post-install/build script và native binary.
- License, support status và security advisory.
- Typosquatting, dependency confusion và package takeover risk.
- Registry URL, mirror và fallback behavior.
- Submodule, Git URL, LFS pointer và vendored source.
- Thay đổi package manager hoặc toolchain.

### 12.1. Lockfile và reproducible build

Lockfile giúp cố định dependency graph nhưng không tự bảo đảm package an toàn. Kiểm tra package nguồn, integrity hash và khả năng tái lập. Build production nên dùng dependency đã được xác minh và registry được quản lý.

### 12.2. Dependency update PR

Bot tạo PR cập nhật dependency vẫn có thể kéo theo thay đổi behavior hoặc mã độc nếu upstream bị compromise. Chạy test, scan, review release note và kiểm tra diff của dependency quan trọng. Với thư viện authentication, cryptography, parser, build plugin và CI action, cần review sâu hơn.

## 13. Required checks và tính toàn vẹn của merge gate

Required status check chỉ hữu ích nếu check đó đến từ workflow/app đáng tin, chạy trên commit cần merge và không thể bị giả mạo hoặc bỏ qua.

Kiểm tra:

- Check name có ổn định và không bị trùng giữa workflow không?
- Nguồn phát check là GitHub App, CI integration hay workflow nào?
- Check có chạy trên đúng head/base/merge commit không?
- Workflow có bị PR thay đổi để luôn báo success không?
- Có cách tạo status check cùng tên từ nguồn khác không?
- Admin/bot có thể bypass required check không?
- Check có bị bỏ qua do path filter hoặc điều kiện `if` không?
- Check security scan có fail closed khi tool hoặc service lỗi không?

Đừng chỉ dựa vào tên check như `security-scan`. Ràng buộc check với nguồn đáng tin và xác minh nó chạy trên đúng revision. Nếu workflow kiểm thử nằm trong chính PR, contributor có thể thay đổi workflow; cần một gate độc lập hoặc policy được bảo vệ cho các kiểm tra bắt buộc.

### 13.1. Path filter và file nhạy cảm

Path filter có thể bỏ qua workflow khi PR chỉ thay file được coi là không quan trọng. Attacker có thể lợi dụng việc phân loại sai hoặc thay workflow config để né kiểm tra. Thay đổi `.github/workflows`, reusable workflow, Dockerfile, build script, IaC và policy cần được kiểm tra bởi gate đáng tin ngay cả khi các job thông thường bị skip.

## 14. Merge queue và kiểm tra merge result

Khi nhiều PR cùng cập nhật một branch, mỗi PR có thể pass check riêng nhưng tổ hợp merge cuối cùng lại gây lỗi hoặc thay đổi behavior. Merge queue tạo một candidate merge và chạy check trên kết quả đó trước khi cập nhật branch đích.

Kiểm soát:

- Required check phải hỗ trợ và chạy trên merge group/candidate commit.
- Không bỏ qua security check khi merge queue chạy.
- Revalidate approval và branch policy theo semantics của nền tảng.
- Không dùng artifact từ PR khác nếu không xác minh commit/provenance.
- Theo dõi queue bypass và merge ngoài queue.

Merge queue giảm rủi ro integration conflict nhưng không thay thế review, test và provenance.

## 15. Build provenance, artifact signing và release

Sau merge, pipeline tin cậy nên tạo artifact từ commit đã được chấp nhận, ghi nhận source và build environment. Artifact cần có checksum hoặc chữ ký/attestation phù hợp để downstream xác minh.

Thông tin provenance có thể gồm:

- Repository và commit SHA.
- Workflow identity và run ID.
- Builder image/toolchain version.
- Dependency lockfile/SBOM reference.
- Build parameters và source branch/tag.
- Artifact digest.
- Chữ ký hoặc attestation từ identity được kiểm soát.

Không promotion artifact chỉ dựa trên tên file hoặc tag mutable. Dùng digest bất biến và xác minh attestation theo policy. Signing key không nên có sẵn trong job chạy mã PR không tin cậy.

## 16. Deployment gate và environment protection

PR test không nên có quyền triển khai production. Tách CI validation khỏi CD release/deployment.

Các kiểm soát:

- Deployment chỉ chạy từ branch/tag/release đã được bảo vệ.
- Environment production yêu cầu approval hoặc policy phù hợp.
- OIDC role ràng buộc workflow, branch, environment và audience.
- Artifact được lấy từ trusted build, xác minh digest/provenance trước deploy.
- Không rebuild từ source không xác định trong bước deploy.
- Deployment identity có quyền tối thiểu và tách theo môi trường.
- Có audit cho approval, role assumption, artifact promotion và rollout.
- Có rollback và kiểm tra sau deploy.

Approval ở environment không cứu được một workflow đã thực thi mã độc trước khi chờ approval. Cần xem thứ tự step, job dependency và nơi secret được cấp; không để job chạy code PR giữ sẵn credential production rồi mới chờ người phê duyệt.

## 17. Webhook và automation liên quan PR

Repository app, webhook và automation có thể tự động gắn label, tạo comment, chạy scan, merge hoặc publish. Mỗi integration cần identity và quyền riêng.

Kiểm soát:

- Chỉ cấp app permission cần thiết và giới hạn repository được cài.
- Xác minh webhook signature và chống replay.
- Không thực thi command từ PR title, branch name, comment hoặc label mà không validate.
- Giới hạn bot token và thời hạn credential.
- Audit thao tác auto-merge, label, approval và release.
- Không để một bot có quyền merge mọi PR chỉ vì nó cập nhật metadata.
- Kiểm tra app installation và webhook secret khi offboard integration.

## 18. Static analysis, secret scanning và security test

PR là thời điểm tốt để phát hiện lỗi trước khi merge. Các kiểm tra có thể gồm:

- SAST và rule kiểm tra insecure coding pattern.
- Secret scanning và push protection.
- Dependency/SCA và license scan.
- IaC/container/Kubernetes manifest scan.
- DAST hoặc API test trong môi trường preview cô lập.
- Test authentication/authorization và tenant isolation.
- Fuzzing có giới hạn cho parser hoặc protocol ở môi trường test.
- SBOM và provenance validation.

Các công cụ scan cần chạy với quyền tối thiểu và xử lý kết quả không đáng tin. Một PR có thể thay đổi config scanner, ignore file hoặc workflow để làm giảm coverage. Bảo vệ policy/rule set, yêu cầu review cho suppression và ghi lý do/expiry cho exception.

### 18.1. Fail open hay fail closed

Nếu scanner không khả dụng, timeout hoặc trả kết quả không xác định, quyết định có cho merge hay không cần được định nghĩa theo mức rủi ro. Với gate bắt buộc cho secret, dependency critical hoặc policy bảo vệ production, không nên âm thầm coi lỗi scanner là pass. Nếu cần exception khẩn cấp, yêu cầu owner, lý do, thời hạn và audit.

### 18.2. False positive và suppression

Suppression cần gắn với finding cụ thể, người phê duyệt, lý do và ngày hết hạn. Tránh ignore toàn bộ thư mục hoặc rule rộng chỉ để làm pipeline xanh. Review định kỳ exception và kiểm tra suppression không che lấp thay đổi mới.

## 19. Audit và phát hiện hành vi bất thường

Ghi nhận các sự kiện:

- PR được mở, sửa, đóng, reopen hoặc merge.
- Contributor, reviewer, approver và actor bypass.
- Force push, branch protection/ruleset/CODEOWNERS thay đổi.
- Workflow file, reusable workflow hoặc action thay đổi.
- Permission/token/secret/environment thay đổi.
- Runner registration, label, image và group thay đổi.
- Dependency, lockfile, registry và package source thay đổi.
- Required check, merge queue và deployment gate thay đổi.
- Artifact được upload, tải, ký, promote hoặc deploy.
- Bot/app installation, permission và webhook configuration thay đổi.

Các tín hiệu đáng chú ý:

- PR sửa workflow rồi workflow mới được chạy với quyền rộng.
- Fork PR cố truy cập secret hoặc metadata service.
- Runner job có outbound đến destination không thuộc baseline.
- PR thay đổi CODEOWNERS, branch protection hoặc scanner suppression.
- Required check bị bỏ qua, đổi nguồn hoặc luôn báo pass.
- Artifact được tạo từ branch/commit không được merge nhưng đưa vào release.
- Deployment role được assume từ workflow/branch không dự kiến.
- Bypass được sử dụng ngoài incident/change window.

Liên kết repository audit, CI log, runner telemetry, identity provider, cloud audit và artifact registry để điều tra. Không lưu token, secret hoặc payload nhạy cảm nguyên dạng trong audit log.

## 20. Kiểm thử PR security có kiểm soát

Kiểm thử cần xác định repository, branch, fork/test account, workflow, runner group, secrets giả, artifact và môi trường. Không dùng PR thử nghiệm để truy cập production secret, network nội bộ hoặc runner của dự án khác.

Quy trình tham khảo:

1. **Xác nhận scope:** ghi repository, target branch, CI provider, runner và owner.
2. **Review repository policy:** kiểm tra branch protection, CODEOWNERS, approval, bypass và required checks.
3. **Review workflow trigger:** xác định trigger nào chạy cho fork/internal PR và context/permission tương ứng.
4. **Review token permission:** xác minh job chỉ có quyền tối thiểu; dùng token giả trong test.
5. **Review secret exposure:** xác minh PR untrusted không nhận production secret hoặc deployment identity.
6. **Review runner isolation:** xác minh ephemeral runner, network egress, workspace cleanup và runner group separation.
7. **Review shell input:** dùng chuỗi test vô hại trong PR title/branch metadata để xác minh không bị thực thi như command.
8. **Review action/dependency:** kiểm tra immutable pin, lockfile, registry, provenance và advisory.
9. **Review cache/artifact:** xác minh artifact/cache từ PR không được workflow đặc quyền tin cậy trực tiếp.
10. **Review required checks:** xác minh check đến từ nguồn tin cậy và chạy trên đúng commit/merge candidate.
11. **Review deployment:** xác minh PR không thể assume production role hoặc deploy ngoài environment gate.
12. **Kiểm tra audit:** xác minh review, bypass, workflow permission và artifact promotion được ghi nhận.
13. **Retest:** xác minh policy sau thay đổi bằng PR test account và runner cô lập.

Ưu tiên review cấu hình, test repository riêng và credential giả. Không cố lấy secret thật, phá runner, gửi dữ liệu ra ngoài hoặc bypass branch protection trên repository production nếu chưa có phê duyệt cụ thể. Nếu cần thử tình huống độc hại, dùng fork/repository sandbox và network egress được giới hạn.

## 21. Ghi nhận phát hiện và ưu tiên xử lý

Một finding PR security nên ghi repository, branch/PR context, workflow/job, runner, permission, secret/identity, artifact hoặc check liên quan, bằng chứng và owner. Không đưa token, secret hoặc dữ liệu nội bộ vào báo cáo.

| Phát hiện | Tác động có thể có | Hướng khắc phục |
|---|---|---|
| PR từ fork chạy với secret production | Đánh cắp credential và chiếm hệ thống | Tách workflow, bỏ secret và dùng test credential |
| Workflow dùng `pull_request_target` rồi chạy code PR | Mã không tin cậy chạy với quyền base repo | Chỉ xử lý metadata; tách job đặc quyền |
| Token CI có quyền ghi rộng | Sửa branch, release hoặc workflow | Least privilege theo job |
| Self-hosted runner persistent chạy fork PR | Chiếm runner và pivot vào network | Runner ephemeral, tách trust group và giới hạn egress |
| Action dùng tag mutable | Thay đổi code chạy trong CI ngoài review | Pin full commit SHA và review update |
| Cache/artifact PR được job release tin cậy | Cache poisoning hoặc artifact substitution | Provenance, scope separation và digest verification |
| Required check do workflow PR kiểm soát | Bỏ qua gate bằng sửa workflow | Gate độc lập và source binding |
| Approval không bị stale khi có commit mới | Merge code chưa được review | Dismiss stale approval và review lại |
| OIDC role trust quá rộng | PR branch assume deployment role | Ràng buộc claim, branch, workflow và environment |
| Suppression scanner không có owner/expiry | Lỗ hổng bị che giấu lâu dài | Exception có scope, approval và thời hạn |

Ưu tiên theo quyền CI, khả năng truy cập secret/network, độ tin cậy của source, mức quan trọng branch và khả năng phát hành artifact. Một workflow có quyền deploy production trên runner persistent có blast radius lớn hơn job lint chạy trên runner cô lập không có secret.

## 22. Ví dụ: bảo vệ PR cho dịch vụ SaaS

Một repository SaaS nhận PR từ nhân viên và contributor bên ngoài. CI cần chạy unit test, SAST và dependency scan. Sau merge vào `main`, pipeline tạo artifact và deploy staging; production cần approval riêng.

Thiết kế kiểm soát:

- `main` yêu cầu PR, CODEOWNERS review cho workflow/IaC/auth code và hai approval cho thay đổi nhạy cảm.
- Stale approval bị hủy khi có commit mới; force push và bypass bị giới hạn.
- Workflow PR dùng token chỉ đọc, không nhận production secret và chạy trên runner ephemeral.
- Action/reusable workflow được pin full commit SHA đã review.
- PR fork không chạy trong self-hosted runner có quyền truy cập network nội bộ.
- Job test không được dùng cache ghi bởi job PR khác trust level.
- Artifact PR chỉ phục vụ kiểm tra; release pipeline build lại từ commit đã merge hoặc xác minh provenance trước promotion.
- OIDC staging role chỉ chấp nhận workflow/branch đã xác định; production role yêu cầu environment protection.
- Required security checks chạy từ workflow/gate được bảo vệ, không thể bị PR thay đổi để bỏ qua.
- Audit ghi nhận review, bypass, token permission, artifact digest và deployment approval.

Trong review, nhóm phát hiện workflow dùng `pull_request_target` để đọc PR title và gọi shell command, đồng thời checkout source của fork. Họ tách công việc: job đặc quyền chỉ đọc metadata đã validate và tạo comment; job chạy test dùng trigger PR với quyền read-only, không có secret và runner ephemeral. Nhóm cũng pin action theo SHA và chặn artifact từ PR được dùng trực tiếp cho release.

Sau thay đổi, nhóm dùng repository sandbox để kiểm tra fork PR, shell metadata, token scope, runner cleanup, required check và OIDC claim. Họ xác minh production secret không xuất hiện trong environment, log, cache hoặc artifact.

## 23. Theo dõi thay đổi PR security

PR attack surface thay đổi khi thêm contributor, repository app, workflow, runner, dependency, secret, environment hoặc branch rule. Nên theo dõi:

- Repository visibility, fork policy và permission của collaborator.
- Branch protection, ruleset, CODEOWNERS, approval và bypass.
- Workflow trigger, job permission, action pin và reusable workflow.
- Secret, OIDC trust policy, environment protection và deployment role.
- Runner image, group, label, persistence và network egress.
- Dependency, lockfile, package registry, submodule và build tool.
- Cache key/scope, artifact retention và provenance.
- Required check source, merge queue và path filter.
- Scanner config, suppression và exception expiry.
- Bot/app installation, webhook secret và permission.

Đưa policy và workflow vào version control, review thay đổi đặc quyền bằng owner phù hợp và dùng policy-as-code để chặn cấu hình nguy hiểm. Exception cần owner, lý do, thời hạn và cảnh báo trước khi hết hạn.

Chỉ số hữu ích:

- Tỷ lệ repository quan trọng có branch protection và CODEOWNERS enforcement.
- Tỷ lệ PR từ fork chạy với quyền read-only và không có secret.
- Tỷ lệ action/reusable workflow được pin immutable.
- Tỷ lệ runner cho PR không tin cậy là ephemeral và isolated.
- Số workflow có quyền ghi/deploy vượt nhu cầu.
- Số required check không có trusted source binding.
- Số cache/artifact cross-trust được dùng mà không xác minh provenance.
- Số exception/suppression quá hạn.
- Số bypass và deployment từ workflow/branch ngoài baseline.

## 24. Những hiểu lầm thường gặp

- **“PR chỉ là diff nên không thể thực thi mã.”** CI có thể chạy script, package hook và test do PR kiểm soát.
- **“PR nội bộ luôn đáng tin.”** Tài khoản hoặc branch nội bộ có thể bị chiếm.
- **“Mask secret trong log là đủ.”** Mã chạy trong runner có thể đọc secret và gửi qua network.
- **“`pull_request_target` chỉ là trigger khác.”** Nó có thể chạy trong context base repository có quyền cao; checkout/execute mã PR tạo rủi ro.
- **“Container runner là sandbox hoàn chỉnh.”** Privileged mode, host mount và Docker socket có thể phá ranh giới.
- **“Action dùng tag version là bất biến.”** Tag có thể thay đổi; immutable SHA giúp cố định code được chạy.
- **“Bot dependency update đáng tin.”** Bot có thể đề xuất package hoặc version độc hại.
- **“Required check có tên đúng là đủ.”** Cần xác minh nguồn check và commit mà nó kiểm tra.
- **“Approval cũ vẫn hợp lệ sau mọi commit mới.”** Thay đổi mới có thể chưa được reviewer xem.
- **“Artifact cùng repository luôn đáng tin.”** Artifact có thể được tạo từ PR không tin cậy hoặc cache bị đầu độc.
- **“OIDC loại bỏ mọi rủi ro credential.”** Trust policy rộng vẫn cho workflow không tin cậy lấy role.
- **“Merge queue thay thế review.”** Nó kiểm tra integration result, không đánh giá ý nghĩa bảo mật của thay đổi.
- **“Scanner pass nghĩa code an toàn.”** Scanner có giới hạn và policy có thể bị thay đổi hoặc suppression.

## 25. Checklist pull request security review

- [ ] Repository, branch đích, fork policy và contributor permission đã được inventory chưa?
- [ ] PR có review phù hợp, CODEOWNERS enforcement và stale approval handling không?
- [ ] Bypass/force push có bị giới hạn và audit không?
- [ ] Workflow trigger có phân biệt fork/internal PR và trust context không?
- [ ] `pull_request_target` hoặc workflow đặc quyền có tránh checkout/execute mã PR không?
- [ ] CI token chỉ có permission tối thiểu theo job không?
- [ ] PR không tin cậy không nhận production secret hoặc deployment identity chứ?
- [ ] OIDC trust policy có ràng buộc repository, branch, workflow, environment và audience không?
- [ ] Runner cho PR không tin cậy có ephemeral, isolated và không truy cập network/credential nhạy cảm không?
- [ ] Shell command không nội suy trực tiếp PR title, branch, commit message hoặc comment không?
- [ ] Action/reusable workflow được pin immutable và có review nguồn không?
- [ ] Dependency, lockfile, package registry, submodule và native artifact được kiểm tra không?
- [ ] Cache/artifact từ PR có bị tách khỏi job release đặc quyền và xác minh provenance không?
- [ ] Required checks có trusted source, chạy trên đúng commit và không bị path filter bỏ qua không?
- [ ] Merge queue kiểm tra candidate merge và không bỏ qua security gate không?
- [ ] Artifact release có digest/provenance/signature và được promotion từ source tin cậy không?
- [ ] Deployment chỉ chạy từ branch/tag/environment được bảo vệ và có approval cần thiết không?
- [ ] Secret scanning, SAST, SCA, IaC và container checks được bảo vệ khỏi suppression trái phép không?
- [ ] Audit ghi nhận PR, review, workflow, runner, token, bypass và deployment không?
- [ ] Kiểm thử dùng sandbox, test secret và runner cô lập trong scope được phê duyệt chưa?

## Kết luận

Pull request là điểm giao nhau giữa mã nguồn chưa được tin cậy, review, CI runner, credential, dependency và quy trình phát hành. Khi phân loại trust của source, bảo vệ branch và approval, giới hạn quyền workflow, cô lập runner, giữ secrets ngoài job không tin cậy, xác minh dependency/cache/artifact và ràng buộc required checks với nguồn đáng tin, đội ngũ có thể giảm nguy cơ chiếm CI, đánh cắp credential, đầu độc artifact và đưa thay đổi chưa được kiểm tra vào production.
