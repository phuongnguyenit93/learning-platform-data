# Kiểm tra cấu hình pipeline và mẫu cấp quyền không phù hợp

Trong module `DEVSECOPS_PIPELINE_SECURITY`, cấu hình CI/CD quyết định mã nào được thực thi, sự kiện nào có thể khởi chạy job, runner nào nhận job, token nào được cấp và artifact nào có thể được phát hành. Một workflow có thể dùng công cụ quét bảo mật tốt nhưng vẫn tạo rủi ro lớn nếu cấp quyền ghi repository cho mọi job, cho mã pull request không tin cậy truy cập runner có secret hoặc cho phép một workflow bên ngoài gọi signing/deployment identity.

Rà soát cấu hình pipeline cần đánh giá đồng thời **trigger và nguồn mã**, **quyền token/secret**, **danh tính workload**, **runner**, **action/plugin**, **dữ liệu giữa các job** và **điều kiện phát hành**. Mỗi job chỉ nên nhận quyền đủ để hoàn thành nhiệm vụ. Các quyền nhạy cảm như ghi source, publish package, yêu cầu OIDC token, ký artifact và deploy phải được giới hạn theo repository, workflow, ref, environment và approval. Bài này sử dụng GitHub Actions để minh họa cú pháp cụ thể; các nguyên tắc tương đương cần được áp dụng cho GitLab CI, Jenkins, Azure Pipelines và nền tảng CI khác.

## 1. Vì sao phải review cấu hình pipeline?

Workflow là mã điều khiển hạ tầng build. Nó không chỉ mô tả các lệnh chạy mà còn khai báo trust boundary và quyền truy cập của job. Một thay đổi nhỏ trong YAML có thể làm job chạy trên sự kiện khác, lấy code từ ref khác, nhận thêm secret hoặc có quyền ghi vào tài nguyên quan trọng.

Các lỗi cấu hình thường dẫn đến:

- **Credential exposure:** token, secret hoặc OIDC credential bị đưa vào job chạy mã không tin cậy.
- **Privilege escalation:** job test có quyền ghi source, publish package hoặc deploy dù không cần.
- **Workflow injection:** dữ liệu từ pull request, issue, comment hoặc dispatch input được đưa trực tiếp vào shell.
- **Runner compromise:** mã PR chạy trên self-hosted runner lâu dài, có thể đọc workspace hoặc credential tồn dư.
- **Supply-chain substitution:** action, reusable workflow hoặc container được tham chiếu bằng tag có thể thay đổi.
- **Artifact poisoning:** job không tin cậy tạo output được job phát hành tiêu thụ mà không xác minh nguồn và digest.
- **Unauthorized release:** workflow có thể ký hoặc deploy từ branch/ref không được bảo vệ.
- **Audit gap:** thiếu liên kết giữa commit, workflow revision, approval, identity, artifact digest và deployment.

Review cần xem workflow hiệu lực cùng cấu hình repository/organization, branch protection, environment protection, runner group, OIDC trust policy và registry permission. Chỉ đọc file YAML không đủ nếu các quyền thực tế được quyết định ở lớp quản trị bên ngoài.

## 2. Xây dựng mô hình tin cậy cho từng trigger

Trigger quyết định khi nào workflow chạy và dữ liệu nào có thể ảnh hưởng đến nó. Không phải mọi sự kiện đều có cùng mức tin cậy.

| Trigger/sự kiện | Nguồn dữ liệu | Cách xử lý an toàn |
|---|---|---|
| `pull_request` | Mã và metadata của PR; có thể đến từ fork | Chạy test/scan với quyền đọc tối thiểu, không secret phát hành, runner cô lập |
| `push` vào branch được bảo vệ | Commit đã qua quy trình review/branch protection | Build tin cậy theo ref cụ thể; quyền chỉ cấp theo nhiệm vụ |
| `push` vào tag release | Tag và commit được dùng để phát hành | Bảo vệ tag, xác minh commit, yêu cầu approval và ràng buộc signer/deployer |
| `workflow_dispatch` | Input do người khởi chạy cung cấp | Kiểm tra input, giới hạn ref và yêu cầu environment approval cho thao tác nhạy cảm |
| `issue_comment` / `pull_request_review` | Nội dung do người dùng gửi | Xem mọi text là untrusted; không nội suy trực tiếp vào shell hoặc command |
| `pull_request_target` | Workflow chạy trong ngữ cảnh repository đích với quyền có thể cao | Chỉ dùng cho thao tác metadata có kiểm soát; không checkout/chạy mã PR chưa tin cậy |
| `workflow_run` | Kết quả từ workflow khác, có thể gồm artifact do workflow không tin cậy tạo | Xác minh nguồn run, commit và artifact; không thực thi artifact PR trong job có secret |
| Schedule/webhook bên ngoài | Dữ liệu từ hệ thống hoặc lịch chạy | Xác thực nguồn, kiểm tra input và giới hạn quyền của job |

Với pull request từ fork, nội dung code, test, build script và dependency có thể do contributor kiểm soát. Người gửi PR có thể không có quyền trực tiếp đọc secret của repository, nhưng nếu workflow đưa secret vào job hoặc chạy mã PR trong job đặc quyền thì ranh giới đó bị phá vỡ. Hãy phân loại theo nguồn code và trust level, không chỉ theo việc event có được nền tảng xác thực hay không.

## 3. Cấp quyền GITHUB_TOKEN theo nguyên tắc tối thiểu

GitHub Actions cấp `GITHUB_TOKEN` cho workflow để gọi API. Quyền của token được điều khiển bằng `permissions` ở cấp workflow hoặc job, đồng thời chịu ảnh hưởng bởi cài đặt repository/organization. Khi khai báo `permissions`, các quyền không được liệt kê sẽ bị đặt về `none` theo hành vi của GitHub Actions; đây là cơ sở tốt để bắt đầu từ quyền rỗng rồi cấp từng quyền cần thiết.

Ví dụ baseline:

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions: {}

jobs:
  test:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - run: ./ci/test.sh
```

`<APPROVED_FULL_COMMIT_SHA>` là placeholder; cần thay bằng commit SHA đầy đủ đã được review. Job test chỉ đọc source và không cần quyền ghi repository, publish package hoặc yêu cầu OIDC token. Nếu test không cần gọi API repository sau checkout, `persist-credentials: false` tránh để credential checkout được lưu lại trong cấu hình Git của workspace.

Các quyền thường gặp:

| Permission | Khả năng | Chỉ cấp khi |
|---|---|---|
| `contents: read` | Đọc repository/content | Job cần checkout hoặc đọc source |
| `contents: write` | Ghi nội dung, commit/tag hoặc release tùy API | Job release/bot cần ghi đúng repository và có approval phù hợp |
| `pull-requests: write` | Tạo/sửa comment hoặc thao tác PR | Bot review/report cần cập nhật PR |
| `issues: write` | Tạo/sửa issue/comment | Job tạo ticket hoặc ghi nhận finding |
| `packages: write` | Publish package lên GitHub Packages | Chỉ job publish artifact đã được xác minh |
| `id-token: write` | Yêu cầu OIDC token | Job cần workload identity cho đúng dịch vụ đích |
| `actions: write` | Quản lý workflow run/artifact hoặc hành động CI có quyền ghi | Chỉ automation quản trị được phê duyệt |
| `security-events: write` | Upload security analysis result | Job xuất SARIF hoặc kết quả bảo mật vào repository |

Không cấp `write-all` hoặc đặt quyền ghi ở cấp workflow chỉ vì một job cần nó. Cấp quyền ở job cụ thể để các job khác không kế thừa quyền không cần thiết. Nếu job có nhiều bước, hãy nhớ mọi action/script chạy trong job có thể sử dụng token mà job nhận được; tách step không tạo ra ranh giới bảo mật.

## 4. Nhận diện các mẫu cấp quyền nguy hiểm

Các cấu hình sau cần được xem là finding khi không có lý do và biện pháp bảo vệ rõ ràng.

| Mẫu cấu hình | Rủi ro | Cách sửa |
|---|---|---|
| `permissions: write-all` | Mọi permission có thể được cấp rộng hơn nhu cầu | `permissions: {}` ở workflow, khai báo quyền theo job |
| `contents: write` ở workflow-level | Job test/PR có thể nhận quyền ghi repository | Chuyển `contents: write` xuống đúng job release/bot |
| `id-token: write` cho toàn workflow | Nhiều job có thể yêu cầu OIDC token không cần thiết | Chỉ cấp ở job cần workload identity |
| `packages: write` trong job test | Mã test có thể publish/thay package | Tách job publish và xác minh artifact trước khi ghi |
| `secrets: inherit` cho reusable workflow | Truyền rộng secret caller sang workflow được gọi | Khai báo từng secret cần thiết và pin workflow theo SHA |
| Secret ở cấp workflow/environment chung | Bước không cần secret vẫn có thể truy cập ngữ cảnh đó | Cấp secret ở job/environment nhỏ nhất có thể |
| Token ghi dùng cho checkout/test | Script hoặc action có thể dùng token để sửa repository | Dùng token đọc hoặc không persist credential |
| Self-hosted runner lâu dài cho PR từ fork | Mã PR có thể tác động host và job sau | Runner tạm thời, pool riêng và không secret |
| Action/reusable workflow tham chiếu tag di động | Mã thực thi có thể thay đổi mà diff workflow không đổi | Pin commit SHA đầy đủ hoặc digest |
| Security gate dùng `continue-on-error: true` | Job vẫn có thể xanh dù scanner phát hiện lỗi | Giữ trạng thái fail; ngoại lệ đi qua approval riêng |

Một quyền được cấp nhưng chưa thấy sử dụng vẫn là bề mặt tấn công. Review nên yêu cầu owner chứng minh quyền đó cần thiết, phạm vi tài nguyên được giới hạn và có log/audit tương ứng.

## 5. Phân biệt quyền của workflow và quyền của từng job

Quyền ở cấp workflow có thể trở thành mặc định cho các job nếu không có cấu hình cụ thể. Với pipeline nhiều giai đoạn, một job test không nên có cùng quyền với job publish hoặc deploy.

Một cách tổ chức hợp lý:

| Job | Quyền tối thiểu thường cần | Quyền không nên có |
|---|---|---|
| Lint/test PR | `contents: read` | `contents: write`, `packages: write`, `id-token: write` |
| SCA/SAST | Đọc source; `security-events: write` nếu upload SARIF | Ghi source, publish, deploy |
| Build artifact | Đọc source/dependency; ghi artifact vào vùng tạm | Signing key, production role |
| Verify provenance | Đọc artifact và attestation | Sửa artifact hoặc dùng signing key |
| Sign | `id-token: write` hoặc quyền gọi signer theo policy | Quyền ghi source, quyền deploy tùy tiện |
| Publish | `packages: write` hoặc quyền ghi registry đích | Quản trị toàn registry, ký nội dung tùy ý |
| Deploy | OIDC role giới hạn environment và tài nguyên | Quyền quản trị toàn cloud hoặc ghi source |

Ví dụ release job chỉ cấp quyền publish và OIDC ở đúng nơi:

```yaml
permissions: {}

jobs:
  publish:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify release input
        run: ./ci/verify-release-input.sh
      - name: Publish verified digest
        run: ./ci/publish-by-digest.sh
```

Đây là ví dụ minh họa. Nếu registry không phải GitHub Packages, `packages: write` có thể không cần; quyền thực tế phụ thuộc dịch vụ đích và OIDC trust policy. Tag `v*` phải được bảo vệ bằng ruleset, commit được xác minh và environment `release` phải có protection rule. Script publish cần lấy artifact theo digest đã xác minh, không tự build lại hoặc resolve tag di động.

## 6. Kiểm soát OIDC và workload identity

`id-token: write` cho phép job yêu cầu OIDC token từ nền tảng. Token có thể được dùng để nhận credential ngắn hạn từ cloud provider, registry hoặc signing service. Quyền này không tự cấp quyền cloud; trust policy của dịch vụ đích quyết định token nào được chấp nhận và role nào được cấp.

Các claim cần ràng buộc theo dịch vụ hỗ trợ:

- Issuer: chỉ chấp nhận issuer dự kiến của CI platform.
- Audience: token phải dành cho đúng dịch vụ đích.
- Subject: giới hạn repository, branch/tag, environment hoặc workflow identity.
- Repository/owner: không chấp nhận repository khác cùng organization nếu không cần.
- Ref/event: không cho pull request/fork nhận role phát hành.
- Workflow identity: chỉ workflow đã được bảo vệ mới có thể yêu cầu role nhạy cảm.
- Environment: deployment role chỉ được cấp sau protection rule/approval tương ứng.

Không chỉ kiểm tra rằng job chạy trong organization nội bộ. Một workflow có thể nằm trong repository nội bộ nhưng chạy mã từ PR hoặc gọi reusable workflow không được kiểm soát. Trust policy nên ràng buộc cả danh tính workflow và ngữ cảnh ref/environment.

Không cấp `id-token: write` cho toàn workflow để “dự phòng”. Nếu job test chỉ cần đọc source, nó không cần OIDC. Nếu job publish cần identity, chỉ job đó nhận quyền và chỉ được cấp role ghi đúng namespace. Kiểm tra log cloud/STS để xác nhận role session gắn với repository, workflow, run ID và environment.

## 7. Kiểm soát secrets và cách truyền secret

Secret có thể được cấp ở repository, organization hoặc environment. Cấu hình workflow quyết định job nào có thể tham chiếu chúng; protection rule quyết định khi nào secret của environment được mở.

Nguyên tắc:

- Không cấp secret cho job chạy pull request từ fork hoặc mã chưa tin cậy.
- Cấp secret trong job cần dùng, không khai báo rộng ở workflow nếu không cần.
- Dùng environment riêng cho staging/production và required reviewers cho thao tác nhạy cảm.
- Dùng token ngắn hạn, scope hẹp; ưu tiên OIDC thay cho cloud key tĩnh.
- Không đưa secret vào command-line argument, artifact, cache hoặc output giữa job.
- Tắt shell tracing/debug khi xử lý credential; không dump toàn bộ environment.
- Không cho action bên thứ ba chưa được đánh giá chạy trong cùng job có secret.
- Thu hồi/rotate credential khi nghi ngờ lộ; không dựa riêng vào log masking.

Truyền secret cho reusable workflow cần giới hạn rõ. `secrets: inherit` có thể làm workflow được gọi nhận nhiều secret hơn nhu cầu. Ưu tiên khai báo từng secret theo tên và chỉ truyền secret thật sự cần thiết. Workflow được gọi phải được pin theo commit SHA và review như mã thực thi có quyền.

## 8. Tránh workflow injection từ dữ liệu sự kiện

Nội dung pull request, issue title/body, comment, branch name và dispatch input là dữ liệu không tin cậy. Nếu nội suy trực tiếp expression vào shell, attacker có thể chèn ký tự điều khiển và làm shell thực thi lệnh ngoài dự kiến.

Mẫu nguy hiểm:

```yaml
steps:
  - name: Process PR title
    run: echo "PR title: ${{ github.event.pull_request.title }}"
```

Mẫu an toàn hơn là đưa dữ liệu qua environment variable và sử dụng như dữ liệu, đồng thời xác thực nội dung theo yêu cầu:

```yaml
steps:
  - name: Process PR title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    run: |
      set -euo pipefail
      printf '%s\n' "$PR_TITLE" > pr-title.txt
      ./ci/validate-pr-title.sh pr-title.txt
```

Việc dùng environment variable và quote giúp tránh nội suy trực tiếp vào cú pháp shell, nhưng không làm dữ liệu trở nên đáng tin. Script cần giới hạn độ dài, encoding, ký tự và định dạng theo nghiệp vụ. Không dùng giá trị này làm tên file/command/URL/role mà không kiểm tra. Không in dữ liệu nhạy cảm ra log.

Đặc biệt cẩn trọng với `github.event.issue.title`, `github.event.comment.body`, `github.event.pull_request.head.ref` và input từ `workflow_dispatch`. Nếu cần chọn environment hoặc deployment target, dùng allowlist cố định thay vì dùng chuỗi người gọi tự cung cấp.

## 9. Sử dụng `pull_request_target` và `workflow_run` đúng cách

Hai trigger này thường gây nhầm lẫn vì workflow có thể chạy trong ngữ cảnh repository đích hoặc có quyền cao hơn workflow PR thông thường.

### `pull_request_target`

`pull_request_target` chạy workflow từ nhánh mặc định của repository đích và có thể có quyền/secret của repository đích theo cấu hình. Nó phù hợp với thao tác metadata có kiểm soát như gắn label hoặc phản hồi trạng thái PR. Rủi ro xuất hiện khi workflow checkout mã từ PR head rồi chạy script, test hoặc action trong đó.

Không dùng `pull_request_target` để chạy `npm install`, build script, test hoặc bất kỳ mã nào từ PR head trong job có secret/write token. Nếu cần kiểm tra code PR, dùng `pull_request` với quyền đọc tối thiểu và runner phù hợp. Nếu phải lấy metadata từ PR trong `pull_request_target`, không thực thi nội dung PR và giới hạn permission.

### `workflow_run`

Workflow được kích hoạt bởi `workflow_run` có thể chạy với quyền của repository đích. Artifact từ workflow trước có thể do PR/fork tạo. Không tải artifact rồi thực thi script/binary trong job có secret hoặc write permission. Xác minh run ID, repository, event, commit SHA, artifact digest và provenance; xử lý dữ liệu như input chưa tin cậy.

Nếu cần chuyển report giữa workflow, dùng định dạng dữ liệu đã xác định, validate schema và không diễn giải report như lệnh. Tách job đọc/parse dữ liệu khỏi job có quyền ghi hoặc deploy.

## 10. Bảo vệ reusable workflow và action bên thứ ba

Reusable workflow và action là mã được pipeline thực thi. Chúng có thể truy cập token, secret, workspace và network của job theo quyền đã cấp.

Các yêu cầu:

- Pin action/reusable workflow bên ngoài theo commit SHA đầy đủ; tag có thể di chuyển.
- Review source, release history, dependency và quyền mà action yêu cầu.
- Dùng phiên bản được phê duyệt; cập nhật qua pull request có review.
- Không dùng `secrets: inherit` nếu chỉ cần một vài secret cụ thể.
- Giới hạn permission của caller và callee; reusable workflow không được nhận quyền rộng hơn caller cần cấp.
- Tránh action chạy trong job có signing/deploy credential nếu chức năng không cần quyền đó.
- Theo dõi advisory và thay đổi maintainer; pinning không thay thế cập nhật bảo mật.
- Ưu tiên action nội bộ đã kiểm duyệt cho tác vụ nhạy cảm.

Không dùng tag `@v4` như bằng chứng bất biến. SHA đầy đủ giúp cố định nội dung được gọi; tổ chức vẫn cần quy trình rà soát và nâng SHA khi có bản vá. Nếu dùng action được mirror nội bộ, bảo vệ quy trình đồng bộ và ghi lại upstream commit.

## 11. Chọn runner theo mức độ tin cậy

Runner là nơi mã workflow thực sự chạy. Cấu hình `runs-on` hoặc label chỉ định tuyến job; nó không tự chứng minh runner an toàn hoặc cô lập.

| Job | Runner phù hợp | Yêu cầu |
|---|---|---|
| PR/fork test | Hosted runner hoặc ephemeral runner riêng | Không secret phát hành; workspace sạch; egress hạn chế khi cần |
| Build từ branch được bảo vệ | Runner pool build tin cậy | Image/toolchain kiểm soát, quyền đọc, cache phân vùng |
| Publish/sign | Runner hoặc service chuyên dụng | Identity ngắn hạn, quyền ghi hẹp, artifact đã xác minh |
| Deploy | Runner/deployment controller riêng | Environment approval, role theo môi trường và audit |
| Quản trị runner | Pool quản trị tách biệt | Không chạy mã ứng dụng không tin cậy; quyền admin hạn chế |

Không chạy PR từ fork trên self-hosted runner lâu dài có quyền truy cập mạng nội bộ, secret hoặc workspace dùng chung. Nếu cần self-hosted runner, tạo pool riêng cho PR không tin cậy, dùng instance tạm thời và giới hạn repository/workflow được phép sử dụng runner group.

Đừng coi label như `trusted`, `release` hoặc `production` là cơ chế xác thực. Bảo vệ runner group, provisioning, instance identity và quyền quản trị. Người mở PR không được tự điều khiển job chạy trên runner release bằng cách sửa label trong YAML.

## 12. Bảo vệ artifact và dữ liệu giữa các job

Job downstream không nên tin artifact chỉ vì job upstream báo thành công. Artifact có thể đến từ run khác, commit khác hoặc job không tin cậy; nó cũng có thể bị thay đổi giữa upload và download.

Khi truyền artifact:

1. Ghi nhận repository, event, workflow/run ID và source commit tạo artifact.
2. Tính digest và lưu trong build record/provenance được bảo vệ.
3. Downstream tải đúng artifact từ đúng run/reference.
4. Xác minh digest, provenance và policy trước khi dùng.
5. Không thực thi script/binary từ PR artifact trong job có secret hoặc quyền ghi.
6. Tách report/test evidence khỏi package phát hành.
7. Publish và deploy theo digest bất biến, không chỉ theo tên/tag.

Cache cũng là kênh dữ liệu giữa job. Phân vùng cache theo repository, lockfile, toolchain và trust level; không cho PR từ fork ghi cache mà release job tin cậy đọc. Không cache secret hoặc credential file. Nếu không xác minh được nguồn cache, build lại từ nguồn đã kiểm soát.

## 13. Kiểm soát điều kiện phát hành và triển khai

Job release/deploy cần có điều kiện kích hoạt và approval rõ ràng. Một workflow chạy trên `push` không có nghĩa mọi branch/tag đều được phép phát hành.

Các lớp bảo vệ cần phối hợp:

- Branch protection/ruleset yêu cầu review và required status checks.
- Tag ruleset giới hạn ai có thể tạo, sửa hoặc xóa release tag.
- Environment protection giới hạn branch/tag được deploy và yêu cầu reviewer khi cần.
- OIDC trust policy chỉ cấp role cho repository/workflow/ref/environment được phép.
- Security gate bắt buộc phải pass trên đúng artifact digest.
- Signer chỉ ký artifact có provenance và approval hợp lệ.
- Registry policy bảo vệ namespace, immutable tag và quyền ghi/xóa.
- Deployment record lưu digest, environment, approver, workflow và thời điểm.

Không dùng điều kiện `if` trong YAML làm lớp bảo vệ duy nhất nếu người đóng góp có thể sửa workflow. Các policy quan trọng cần được bảo vệ bằng branch rules, environment rules, runner group, trust policy và quyền quản trị ở lớp nền tảng.

## 14. Những mẫu security gate làm mất hiệu lực kiểm soát

Một số cấu hình khiến scanner có chạy nhưng kết quả không còn chặn được phát hành.

| Mẫu | Vấn đề | Cách sửa |
|---|---|---|
| `continue-on-error: true` cho scanner bắt buộc | Finding hoặc lỗi scanner không làm pipeline thất bại | Chỉ dùng cho job advisory; gate bắt buộc phải trả trạng thái fail khi không đạt |
| `scanner ... || true` | Nuốt exit code của scanner | Giữ exit code và xử lý report theo policy |
| Upload report với `if: always()` rồi không giữ trạng thái gate | Report được lưu nhưng workflow có thể vẫn xanh | Upload evidence riêng; không thay đổi kết quả gate |
| Gate chỉ kiểm tra file report tồn tại | Report rỗng, sai commit hoặc sai digest vẫn được chấp nhận | Validate schema, run ID, revision, digest và policy |
| Bỏ qua scan khi database lỗi | Không có dữ liệu nhưng được coi là sạch | Trạng thái `error/incomplete`; fail closed hoặc exception có approval |
| Dùng `needs` không đầy đủ | Publish không phụ thuộc job security bắt buộc | Khai báo dependency và required check rõ ràng |
| Điều kiện skip sai | Gate bị bỏ qua trong một số event/ref | Test matrix event và kiểm tra default status semantics |

Nếu một gate được thiết kế chỉ để cảnh báo, ghi rõ nó không phải release gate. Không gắn tên `security-check` cho job không có khả năng chặn hoặc không kiểm tra đúng artifact.

## 15. Ví dụ cấu hình PR và release với quyền tách biệt

Ví dụ dưới đây minh họa job PR chỉ đọc source và job release có quyền publish riêng. Các action SHA là placeholder cần thay bằng commit SHA đầy đủ đã được review.

```yaml
name: pipeline-security-boundaries

on:
  pull_request:
  push:
    tags:
      - "v*"

permissions: {}

jobs:
  pr-check:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Validate and test
        run: ./ci/test-and-scan.sh

  release:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify source, artifact and required gates
        run: ./ci/verify-release-evidence.sh
      - name: Publish by immutable digest
        run: ./ci/publish-by-digest.sh
```

Đây là khung minh họa, không phải cấu hình phát hành đầy đủ. Trong workflow thực tế, job release phải khai báo `needs` tới các job build, verify và security gate tin cậy; các job đó phải xác minh artifact từ đúng run. Không cho release job build lại tùy tiện hoặc nhận artifact từ PR. Tag phải được bảo vệ, environment `release` có rules phù hợp, OIDC trust policy phải ràng buộc workflow/ref, và quyền `packages: write` chỉ cần nếu publish vào GitHub Packages. Nếu dùng registry ngoài, cấu hình role/token tương ứng với quyền ghi tối thiểu.

## 16. Review reusable workflow và truyền secret có giới hạn

Một reusable workflow có thể gom logic build, scan hoặc deploy để nhiều repository dùng chung. Nhưng nó cũng trở thành thành phần có thể nhận token và secret từ caller.

Ví dụ caller truyền secret cụ thể:

```yaml
jobs:
  deploy:
    uses: acme/platform-workflows/.github/workflows/deploy.yml@<APPROVED_FULL_COMMIT_SHA>
    with:
      environment: staging
      artifact-digest: ${{ needs.verify.outputs.digest }}
    secrets:
      deploy_token: ${{ secrets.STAGING_DEPLOY_TOKEN }}
```

SHA là placeholder. Workflow được gọi phải được review, pin theo commit SHA và chỉ khai báo/đọc secret cần thiết. Caller phải giới hạn permission và chỉ truyền token staging vào job staging. Không truyền token production khi deploy staging; không dùng `secrets: inherit` chỉ để giảm số dòng YAML.

Nếu reusable workflow có thể được gọi từ repository khác, kiểm tra caller identity, allowed repositories và OIDC subject. Không giả định workflow nội bộ là đáng tin trong mọi ngữ cảnh; ref/commit được gọi và quyền caller mới quyết định nội dung thực thi.

## 17. Kiểm tra cấu hình tự động và policy-as-code

Static analysis giúp phát hiện cấu hình nguy hiểm trước khi merge. Công cụ có thể kiểm tra cú pháp, permission, trigger, action pinning, expression injection và một số mẫu rủi ro. Tuy nhiên, công cụ không thể thay thế đánh giá trust policy, runner group, environment protection hoặc quyền thực tế ở cloud/registry.

Các lớp kiểm tra gợi ý:

- **Lint YAML/workflow:** phát hiện lỗi cú pháp, expression và cấu trúc job.
- **Workflow security scanner:** tìm `write-all`, quyền rộng, action không pin, trigger nguy hiểm và script injection.
- **Policy-as-code:** yêu cầu workflow-level permission rỗng, job-level permission allowlist, action SHA và runner pool được phép.
- **Repository ruleset audit:** kiểm tra branch/tag protection và required checks.
- **Environment audit:** kiểm tra reviewer, allowed ref và secret scope.
- **OIDC trust policy audit:** xác minh issuer/audience/subject và role scope.
- **Runner inventory:** xác minh loại runner, image version, ephemeral behavior và group access.
- **Registry audit:** xác minh token scope, immutable artifact và quyền publish/delete.

Ví dụ policy kiểm tra khái niệm:

```text
for each workflow:
    require workflow.permissions is empty_or_read_only
    reject permissions.write_all
    reject unpinned_external_actions

for each job:
    require permissions are explicitly_declared
    reject write_permissions unless job_role is approved
    reject id_token_write unless job_role is federated_sign_or_deploy
    reject production_secrets on pull_request_or_untrusted_ref
    reject persistent_self_hosted_runner for untrusted_pull_request

for each release_job:
    require protected_release_ref
    require approved_environment
    require artifact_digest_and_provenance_verification
    require mandatory_security_gates
```

Đây là pseudocode mô tả policy, không phải cấu hình của một scanner cụ thể. Khi triển khai, parser phải hiểu cấu trúc YAML và ngữ nghĩa của CI platform; regex đơn giản có thể bỏ sót anchor, reusable workflow, expression, default permission hoặc cấu hình kế thừa.

Có thể dùng `actionlint` để lint GitHub Actions và một workflow security scanner như `zizmor` để bổ sung kiểm tra bảo mật. Pin phiên bản công cụ, cập nhật rule set và kiểm thử false positive/negative. Không coi việc scanner không tìm thấy finding là bằng chứng workflow an toàn nếu các lớp quản trị bên ngoài chưa được kiểm tra.

## 18. Quy trình review thay đổi pipeline

Mọi thay đổi workflow hoặc file cấu hình CI cần được review như thay đổi mã có quyền truy cập hạ tầng.

Quy trình review gợi ý:

1. **Xác định mục đích:** job mới làm gì, trigger nào cần thiết và đầu ra là gì?
2. **Phân loại nguồn:** code có thể đến từ fork, branch nội bộ, tag release hay workflow khác?
3. **Liệt kê quyền:** token permission, secret, OIDC, registry, cloud, filesystem và network.
4. **Đánh giá runner:** hosted/self-hosted, ephemeral/persistent, group/label và quyền host.
5. **Review dependency thực thi:** action, reusable workflow, container image, plugin và script tải động.
6. **Kiểm tra dữ liệu:** event input, artifact, cache, output, report và secret đi qua job nào?
7. **Kiểm tra gate:** job nào bắt buộc, lỗi scanner được xử lý ra sao và publish có phụ thuộc gate không?
8. **Xác minh release:** ref/tag, environment, approval, signer, registry và deployment identity.
9. **Chạy static checks:** lint, workflow security scanner và policy-as-code.
10. **Phê duyệt và audit:** owner nền tảng/bảo mật review thay đổi nhạy cảm; lưu commit, reviewer và policy result.

Các file cần bảo vệ có thể gồm `.github/workflows/**`, action nội bộ, reusable workflow, script build/deploy, Dockerfile, runner provisioning và policy OIDC. Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu review từ owner phù hợp. Không để người tạo PR tự vô hiệu hóa required check hoặc policy bảo vệ bằng cách sửa workflow trong cùng PR.

## 19. Xử lý finding và ngoại lệ cấu hình

Khi phát hiện quyền rộng hoặc trigger nguy hiểm, đánh giá cả khả năng khai thác và tác động thực tế. Không tự động bỏ qua chỉ vì workflow “đã chạy lâu” hoặc chưa có sự cố.

Một finding nên ghi:

- Repository, workflow path, job/step và commit chứa cấu hình.
- Trigger/ref có thể kích hoạt job.
- Permission, secret, identity, runner và tài nguyên có thể truy cập.
- Mã nguồn hoặc input nào không được tin cậy.
- Hành động có thể xảy ra: đọc secret, ghi source, publish, sign hoặc deploy.
- Bằng chứng từ scanner, log, repository settings hoặc cloud audit.
- Remediation, owner và ngày hoàn tất dự kiến.

Ngoại lệ cần có owner, lý do nghiệp vụ, phạm vi cụ thể, biện pháp bù trừ, approver độc lập và ngày hết hạn. Ví dụ, một bot cần `pull-requests: write` để tạo comment có thể được chấp nhận nếu chạy trên workflow tin cậy, token chỉ có quyền cần thiết và không thực thi mã PR trong job đó. Không dùng ngoại lệ cho toàn repository nếu chỉ một job cần quyền.

Nếu phát hiện token hoặc secret đã bị cấp cho workflow không tin cậy, thu hồi/rotate credential, kiểm tra audit log và xác định run/runner/artifact bị ảnh hưởng. Nếu workflow có quyền ghi source hoặc publish, rà soát commit/tag/package được tạo trong khoảng thời gian rủi ro.

## 20. Những lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không khai báo `permissions` | Token có thể nhận quyền mặc định rộng theo cài đặt repository/org | Bắt đầu bằng `permissions: {}` và cấp quyền ở từng job |
| Dùng `write-all` | Tăng quyền cho toàn workflow | Allowlist permission tối thiểu |
| Cấp `id-token: write` cho mọi job | Mở đường yêu cầu workload identity không cần thiết | Chỉ cấp cho signer/deployer được phê duyệt |
| Dùng `pull_request_target` để chạy code PR | Code không tin cậy có thể chạy trong ngữ cảnh quyền cao | Dùng `pull_request` quyền thấp; không execute PR head trong target context |
| Dùng `workflow_run` rồi chạy artifact upstream | Artifact PR có thể thực thi trong job đặc quyền | Xác minh run/digest; chỉ parse dữ liệu đã validate |
| Nội suy event input vào shell | Command injection | Truyền qua env, quote và validate theo schema |
| Dùng `secrets: inherit` | Reusable workflow nhận secret rộng hơn cần thiết | Truyền từng secret cụ thể |
| Action dùng tag di động | Mã thực thi có thể đổi ngoài review | Pin full commit SHA và cập nhật có kiểm soát |
| PR chạy trên self-hosted runner lâu dài | Host, workspace và credential có thể bị xâm nhập | Ephemeral runner/pool riêng, không secret phát hành |
| Dùng `continue-on-error` cho gate bắt buộc | Release có thể tiếp tục dù scan fail | Fail closed; exception phải được phê duyệt riêng |
| Chỉ dựa vào label `trusted` | Label không xác thực máy hoặc người gọi | Bảo vệ runner group/provisioning/identity |
| Deploy theo tag di động | Nội dung có thể thay đổi sau approval | Deploy digest đã ký và xác minh |

## 21. Checklist rà soát cấu hình pipeline

- [ ] Workflow có `permissions: {}` hoặc baseline read-only ở cấp workflow.
- [ ] Mỗi job khai báo quyền tối thiểu và không dùng `write-all`.
- [ ] `contents: write`, `packages: write`, `id-token: write` và quyền quản trị chỉ xuất hiện ở job cần thiết.
- [ ] PR/fork không nhận secret phát hành, signing key hoặc deploy role.
- [ ] `pull_request_target` không checkout/chạy mã PR chưa tin cậy.
- [ ] `workflow_run` không thực thi artifact từ workflow không tin cậy.
- [ ] Event input được xử lý như dữ liệu; không nội suy trực tiếp vào shell.
- [ ] Reusable workflow/action được pin SHA đầy đủ và review source/dependency.
- [ ] Secret truyền tường minh; tránh `secrets: inherit` nếu không cần.
- [ ] `persist-credentials` được cân nhắc và tắt khi job không cần Git credential sau checkout.
- [ ] PR không tin cậy chạy trên hosted/ephemeral runner phù hợp, không dùng persistent release runner.
- [ ] Runner group, provisioning và identity được bảo vệ; label không được coi là trust control.
- [ ] Cache/artifact được phân vùng và xác minh nguồn/digest trước khi downstream sử dụng.
- [ ] Security gate bắt buộc không bị nuốt exit code hoặc `continue-on-error`.
- [ ] Release/deploy yêu cầu protected ref, environment approval và OIDC trust policy hẹp.
- [ ] Publish/sign/deploy dùng đúng artifact digest đã xác minh.
- [ ] Static lint/security scan và policy-as-code chạy trên thay đổi workflow.
- [ ] CODEOWNERS/branch rules bảo vệ workflow, script và policy nhạy cảm.
- [ ] Audit liên kết commit, workflow revision, run ID, permission, approver, signer và deployment digest.
- [ ] Ngoại lệ có owner, phạm vi, biện pháp bù trừ, approver và ngày hết hạn.

Rà soát cấu hình pipeline là việc kiểm tra quyền và ranh giới tin cậy trong toàn bộ đường đi từ trigger đến deployment. Bắt đầu bằng quyền rỗng, cấp quyền theo job, tách job không tin cậy khỏi job có secret, ràng buộc OIDC với workflow/ref/environment và chỉ phát hành artifact đã xác minh. Kết hợp static analysis với kiểm tra repository rules, runner group, environment, cloud trust policy và registry permission để phát hiện cả lỗi trong YAML lẫn quyền thực tế bên ngoài workflow.
