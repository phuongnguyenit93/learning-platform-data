# Xử lý pull request không tin cậy và tránh lộ bí mật cho mã bên ngoài

## Mục tiêu

Pull request (PR) là một đề xuất thay đổi mã nguồn, nhưng mã trong PR chưa mặc nhiên đáng tin cậy. PR có thể sửa HCL, script kiểm thử, workflow CI, provider requirements, module source hoặc lệnh build. Nếu pipeline chạy những thay đổi đó trong job có secret, token ghi repository, quyền đọc Terraform state hoặc credential cloud, mã do người gửi PR kiểm soát có thể sử dụng quyền của pipeline để đọc hoặc gửi dữ liệu ra ngoài.

Rủi ro này đặc biệt quan trọng với Terraform. `terraform init` có thể tải provider plugin; `validate` và `plan` cần làm việc với schema/provider; data source như `external` có thể chạy chương trình bên ngoài; plan có thể đọc state và gọi API; còn `apply` có thể thay đổi hạ tầng và chạy provisioner. Một workflow chỉ mang tên “validate” hoặc “plan” vẫn có thể thực thi mã và xử lý dữ liệu nhạy cảm.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Tích hợp CI/CD`, bài này tập trung xây dựng ranh giới tin cậy cho PR không tin cậy, bảo vệ secret và quyền của runner, rồi chỉ cho phép mã đã được review đi vào pipeline có quyền truy cập hạ tầng.

Sau khi hoàn thành, bạn có thể:

- Xác định những phần của PR có thể được người gửi kiểm soát, kể cả workflow, HCL và script.
- Phân biệt `pull_request`, `pull_request_target` và `workflow_run` trong GitHub Actions.
- Giải thích vì sao không được chạy mã PR không tin cậy trong job có secret hoặc token quyền cao.
- Tách kiểm tra tĩnh, Terraform validation, trusted plan và apply thành các vùng quyền khác nhau.
- Giới hạn `GITHUB_TOKEN`, cloud identity, OIDC và quyền đọc Terraform state.
- Tránh artifact poisoning, cache poisoning và tái sử dụng workspace của runner.
- Thiết kế runner cô lập cho mã bên ngoài.
- Bảo vệ plan, state, log và dữ liệu truyền giữa các job.
- Thiết lập review, CODEOWNERS, environment approval và audit cho workflow thay đổi hạ tầng.

## Mô hình đe dọa: PR là đầu vào không tin cậy

Một PR có thể thay đổi nhiều hơn file `.tf`:

- HCL resource, data source, module và provider configuration.
- `.terraform.lock.hcl`, provider source và version constraint.
- Script được gọi từ workflow, Makefile, shell hoặc test.
- Workflow YAML, composite action và reusable workflow.
- Dockerfile, build script, package manifest và dependency.
- Terraform test file, fixture và dữ liệu mock.
- Tên output, thông báo lỗi, lệnh ghi log hoặc upload artifact.

Người gửi PR có thể chủ động sửa workflow để in biến môi trường, đọc file runner, gửi token qua network, sửa cache hoặc tạo artifact có nội dung nguy hiểm. Việc PR đến từ cùng repository cũng không tự chứng minh người gửi có quyền nhận secret production. Hãy phân loại mức độ tin cậy theo danh tính, quyền review, nguồn nhánh và chính sách tổ chức; mặc định coi nội dung chưa được phê duyệt là không tin cậy.

### Tài sản cần bảo vệ

| Tài sản | Vì sao có giá trị |
|---|---|
| Repository secrets | Có thể cho phép truy cập cloud, registry, package hoặc hệ thống nội bộ |
| `GITHUB_TOKEN` hoặc CI job token | Có thể đọc/ghi source, tạo release, comment, quản lý workflow hoặc artifact |
| OIDC token và cloud role | Có thể đổi lấy credential cloud theo trust policy |
| Terraform state | Có thể chứa secret, topology, ID tài nguyên và thông tin nội bộ |
| Saved plan và plan JSON | Có thể chứa dữ liệu state/input và mô tả thay đổi hạ tầng |
| Runner filesystem | Có thể chứa credential, checkout, cache, log và artifact từ job trước |
| Cache/artifact | Có thể được tái sử dụng trong workflow có quyền cao hơn |
| Network nội bộ | Có thể truy cập backend, metadata service, registry hoặc control plane |

Mục tiêu của thiết kế CI là bảo đảm mã chưa tin cậy không thể lấy các tài sản này thông qua job, token, runner hoặc dữ liệu được chuyển tiếp.

## Hiểu đúng các loại sự kiện pull request

Trong GitHub Actions, sự kiện kích hoạt workflow ảnh hưởng tới commit chứa workflow, quyền token và khả năng truy cập secret. Cần thiết kế theo hành vi của từng sự kiện, không chỉ theo tên job.

### `pull_request`

`pull_request` chạy workflow gắn với hoạt động PR và thường là lựa chọn phù hợp cho kiểm tra mã do PR đề xuất. Với PR từ fork, GitHub mặc định hạn chế repository secrets và cấp `GITHUB_TOKEN` quyền đọc ở nhiều cấu hình thông thường. Tuy nhiên, PR từ nhánh trong cùng repository có thể có khả năng truy cập secret tùy thiết lập repository/organization và cách workflow được cấu hình.

Vì vậy:

- Dùng `pull_request` cho các kiểm tra không cần secret.
- Khai báo `permissions` tối thiểu, thường chỉ `contents: read` nếu cần checkout.
- Không cấp `id-token: write`, quyền ghi package, workflow hoặc repository cho job PR thông thường.
- Không đưa secret vào environment, command, Terraform variable hoặc step output.
- Kiểm tra chính sách repository đối với fork PR và PR nội bộ; không dựa hoàn toàn vào mặc định của nền tảng.

### `pull_request_target`

`pull_request_target` chạy workflow theo ngữ cảnh của nhánh đích/base repository. Sự kiện này thường có thể truy cập repository secrets và token với quyền của repository theo cấu hình. Nó hữu ích cho thao tác metadata như gắn label, thêm comment hoặc điều phối PR.

Nguy cơ lớn xuất hiện khi workflow dùng quyền của base repository nhưng checkout hoặc thực thi mã từ nhánh PR. Ví dụ nguy hiểm:

```yaml
on: pull_request_target

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}

      - run: ./scripts/validate-and-deploy.sh
```

Script trong PR có thể đọc token/secret của job và gửi ra ngoài. Không checkout rồi chạy mã PR trong workflow `pull_request_target` có quyền cao. Nếu chỉ cần gắn label hoặc comment, thao tác trên metadata từ event payload, không chạy script hoặc Terraform từ nhánh PR. Dữ liệu title/body của PR cũng là đầu vào không tin cậy; truyền qua environment và xử lý an toàn, tránh ghép trực tiếp expression vào shell command.

### `workflow_run`

`workflow_run` có thể khởi chạy một workflow khác sau khi workflow trước hoàn tất. Workflow downstream có thể chạy trong ngữ cảnh tin cậy hơn và có quyền truy cập secret/token. Nếu nó tải artifact do workflow PR tạo ra rồi thực thi, giải nén hoặc dùng nội dung artifact làm script/configuration, dữ liệu không tin cậy có thể đi vào job đặc quyền.

Không xem artifact của workflow PR là đáng tin chỉ vì nó được tải bằng API chính thức. Kiểm tra nguồn run, commit SHA, repository, event và quyền sở hữu artifact; tốt nhất không đưa artifact không tin cậy vào job có secret. Nếu cần hiển thị kết quả, parse dữ liệu theo schema hẹp, giới hạn kích thước và không thực thi nội dung.

### Bảng so sánh sự kiện

| Sự kiện | Ngữ cảnh thường dùng | Rủi ro cần kiểm soát |
|---|---|---|
| `pull_request` | Kiểm tra thay đổi PR | PR nội bộ có thể nhận quyền khác fork; mã PR vẫn có thể được thực thi |
| `pull_request_target` | Thao tác metadata trong base repository | Có thể có secrets/token quyền cao; tuyệt đối tránh chạy mã từ PR head |
| `workflow_run` | Điều phối sau workflow khác | Artifact/cache từ workflow trước có thể không tin cậy |
| `push` trên protected branch | Kiểm tra hoặc triển khai mã đã được merge | Chỉ tin khi branch protection, review và workflow permissions được kiểm soát |
| `workflow_dispatch` | Chạy thủ công | Phải giới hạn branch/ref, actor, environment và approval |

Tên sự kiện và hành vi chi tiết có thể thay đổi theo nền tảng hoặc thiết lập tổ chức. Với GitLab CI hoặc nền tảng khác, áp dụng cùng nguyên tắc: xác minh nguồn pipeline, quyền của job token, protected variables, runner và artifact trước khi cấp credential.

## Vì sao Terraform làm tăng rủi ro của PR?

Terraform không chỉ phân tích văn bản HCL. Tùy lệnh và cấu hình, pipeline có thể tải hoặc chạy thành phần thực thi:

| Thao tác | Hành vi có liên quan đến bảo mật |
|---|---|
| `terraform fmt` | Định dạng HCL; không cần cloud credential và không cần khởi tạo provider |
| `terraform init` | Tải provider/module; provider là plugin thực thi và module source có thể chứa cấu hình không tin cậy |
| `terraform validate` | Cần schema provider; Terraform có thể khởi chạy provider plugin để kiểm tra cấu hình |
| `terraform plan` | Có thể chạy provider/data source, gọi API, đọc state/backend và đánh giá chương trình ngoài như external data source |
| `terraform test` với `command = plan` | Có thể dùng provider/data source; test file và cấu hình vẫn là đầu vào không tin cậy |
| `terraform test` với `command = apply` | Có thể tạo tài nguyên thật và thực hiện thao tác provider; không chạy tùy tiện từ PR |
| `terraform apply` | Thay đổi hạ tầng; có thể chạy provisioner và sử dụng credential có quyền ghi |

`terraform plan` không chạy provisioner như một bước apply, nhưng điều đó không làm plan trở thành thao tác an toàn tuyệt đối. Provider plugin và một số data source có thể thực thi mã hoặc gọi API trong lúc plan. PR cũng có thể thay provider source, lock file, module source hoặc backend-related code để thay đổi dữ liệu mà job tiếp cận.

### Những điểm đặc biệt cần review

- Provider source và `.terraform.lock.hcl`: bảo đảm source được phê duyệt, checksum được review và version được khóa.
- `data "external"`: gọi chương trình bên ngoài trong quá trình đọc data source; không chạy với secret hoặc quyền nội bộ nếu mã chưa tin cậy.
- `terraform_remote_state`: truy cập backend state; khả năng đọc state có thể rộng hơn việc chỉ đọc một output được công bố.
- Provider configuration: có thể sử dụng credential chain hoặc identity mà runner cung cấp.
- Backend: có thể đọc/ghi state và lock; không cấp backend credential cho job PR.
- Provisioner: `local-exec`/`remote-exec` có thể chạy khi apply; không apply cấu hình PR chưa được review.
- Test file: kiểm tra `command = apply`, setup/teardown và script được gọi; test apply có thể tạo tài nguyên thật.

## Chia pipeline thành các vùng tin cậy

Không dùng một job có đầy đủ quyền cho mọi giai đoạn. Tách quy trình thành ít nhất ba vùng:

<table>
  <thead>
    <tr><th>Vùng</th><th>Đầu vào</th><th>Quyền</th><th>Kết quả</th></tr>
  </thead>
  <tbody>
    <tr><td>PR không tin cậy</td><td>Commit PR chưa merge</td><td>Không secret, token chỉ đọc tối thiểu, không state/cloud credential</td><td>Static checks, lint và báo cáo an toàn</td></tr>
    <tr><td>Trusted plan</td><td>Commit đã merge vào protected branch</td><td>OIDC/credential ngắn hạn, quyền đọc state và đọc cloud tối thiểu</td><td>Plan được bảo vệ để review</td></tr>
    <tr><td>Trusted apply</td><td>Plan từ commit tin cậy đã được duyệt</td><td>Quyền ghi resource/state theo môi trường, approval bắt buộc</td><td>Thay đổi hạ tầng và audit record</td></tr>
  </tbody>
</table>

Ranh giới này giúp PR có thể được kiểm tra mà không nhận quyền đọc state hoặc truy cập production. Khi PR được merge, pipeline trusted tạo plan mới từ commit đã được review, sau đó áp dụng approval gate và apply.

## Thiết kế PR validation an toàn

### Không cấp secret hoặc cloud identity

Job PR nên hoạt động mà không cần:

- Cloud access key, service principal secret hoặc kubeconfig.
- Backend credential hoặc quyền đọc Terraform state.
- Secret để truy cập production registry/private module nếu có thể tránh.
- OIDC token permission (`id-token: write`).
- Token ghi repository, package, release hoặc workflow.
- SSH key, deploy key hoặc credential trên runner.

Nếu kiểm tra cần một dependency private, hãy cân nhắc mirror/package được phép truy cập mà không cần secret, hoặc chuyển kiểm tra đó sang job trusted sau khi merge. Không trao credential rộng chỉ để một PR có thể hoàn tất `init` hoặc `plan`.

### Giới hạn token permissions

Ví dụ workflow PR chỉ cấp quyền đọc source:

```yaml
name: Terraform PR checks

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  static-checks:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout PR source
        uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>

      - name: Check formatting
        run: terraform fmt -check -recursive
```

`<PINNED_FULL_COMMIT_SHA>` là chỗ giữ chỗ trong ví dụ; workflow thật phải thay bằng commit SHA đầy đủ đã được tổ chức kiểm duyệt cho action. Không dùng tag động cho action bên thứ ba trong pipeline có quyền.

Ví dụ này chỉ chạy format check. Nếu thêm `init`, `validate` hoặc Terraform test, cần hiểu rằng provider/module/plugin và test configuration có thể được tải hoặc thực thi. Chỉ chạy trên runner tạm thời, không có secret, không có quyền state/cloud, với network egress và dependency source được kiểm soát. Không thêm credential để truy cập backend vào job PR.

### Terraform checks nào phù hợp với PR?

| Check | Có thể chạy trên PR không? | Điều kiện an toàn |
|---|---|---|
| `terraform fmt -check` | Có | Runner tạm thời, không secret; chỉ phân tích/định dạng source |
| HCL/static lint | Có | Công cụ và plugin đã được review; không cấp secret; giới hạn network |
| `terraform init -backend=false` | Có điều kiện | Không backend credential; provider/module source được kiểm soát; runner cô lập |
| `terraform validate` | Có điều kiện | Không credential/state; coi provider plugin là mã có thể thực thi |
| `terraform test` với mock và plan | Có điều kiện | Review test file; không dùng provider thật có credential; runner cô lập |
| `terraform plan` với remote state/cloud | Không nên cho PR không tin cậy | Chuyển sang trusted plan sau merge hoặc dùng môi trường sandbox với quyền được giới hạn chặt |
| `terraform test` với apply | Không nên cho PR không tin cậy | Chỉ chạy trong account test cô lập từ pipeline tin cậy và có budget/cleanup |
| `terraform apply` | Không | Chỉ chạy từ commit tin cậy sau review và approval |

Ngay cả job không có secret vẫn cần runner cô lập và kiểm soát network, bởi mã PR có thể cố đọc filesystem hoặc gọi endpoint nội bộ. Không dùng self-hosted runner lâu dài có credential hoặc dữ liệu công ty để chạy PR không tin cậy.

## Không dùng pull_request_target để chạy Terraform từ PR

`pull_request_target` có thể cần quyền ghi để gắn label hoặc comment. Hãy giữ workflow đó thật nhỏ:

- Không checkout PR head.
- Không chạy `terraform init`, `validate`, `plan`, `test` hoặc script trong PR.
- Không build Dockerfile, package hoặc action do PR cung cấp.
- Không chạy artifact hoặc cache được tạo từ PR.
- Không đưa title/body/branch name trực tiếp vào shell expression.
- Chỉ dùng token với quyền metadata tối thiểu và chỉ cho hành động cần thiết.

Nếu cần kiểm tra mã PR, dùng một workflow `pull_request` riêng với quyền thấp và runner tạm thời. Workflow metadata có thể hoạt động trên payload, nhưng payload vẫn là dữ liệu do người gửi PR kiểm soát. Dùng thư viện/API an toàn hoặc biến môi trường để xử lý, tránh shell injection.

## Trusted plan sau khi merge

Sau khi PR được review và merge vào protected branch, pipeline trusted có thể tạo plan bằng identity ngắn hạn. Trước khi cấp quyền:

1. Xác minh event là `push` trên protected branch hoặc một trigger trusted được allowlist.
2. Checkout đúng commit SHA đã merge; không lấy code từ PR head hoặc artifact PR.
3. Xác minh workflow và các action được dùng đã được review.
4. Chỉ cấp OIDC permission trong job trusted cần assume role.
5. Dùng cloud role chỉ có quyền đọc cần thiết cho plan và backend state theo đúng môi trường.
6. Dùng lock file đã review và provider/module source được phê duyệt.
7. Tạo plan, lưu artifact ở nơi hạn chế quyền và review diff trước apply.

Plan có thể chứa dữ liệu nhạy cảm từ state và input. Không đăng raw plan hoặc `terraform show -json` lên comment PR công khai. Report cho reviewer nên hiển thị resource address, hành động và phần diff đã được làm sạch.

### OIDC không tự làm pipeline an toàn

OIDC giúp tránh lưu cloud access key dài hạn trong CI. Tuy nhiên, nếu job không tin cậy có `id-token: write` và trust policy chấp nhận repository/ref đó, mã PR có thể yêu cầu token rồi assume role. Chỉ cấp `id-token: write` cho job chạy mã đã được review từ protected branch/environment; trust policy cần ràng buộc repository, branch, environment và audience theo khả năng của nền tảng.

Không cấp OIDC cho toàn bộ workflow chỉ vì một job trusted cần dùng. Đặt permission ở cấp job và không để job PR kế thừa quyền đó.

## Trusted apply và approval gate

Apply job có quyền thay đổi cloud resource và state. Chỉ cho phép nó nhận plan từ trusted plan job tương ứng:

- Commit SHA của plan phải khớp commit được phê duyệt.
- Plan artifact phải đến từ workflow run trusted, không phải PR run.
- Kiểm tra run ID, repository, branch, environment và artifact provenance.
- Không dùng artifact có tên trùng hoặc dễ bị ghi đè từ workflow không tin cậy.
- Giữ plan artifact trong kho có quyền đọc giới hạn và retention ngắn.
- Yêu cầu environment approval hoặc người duyệt theo mức rủi ro.
- Dùng apply identity riêng, quyền ghi đúng account/project và resource scope.
- Tuân thủ backend locking và concurrency để tránh apply đồng thời.

Nếu state, cấu hình hoặc input thay đổi sau khi tạo plan, tạo plan mới và review lại. Không dùng saved plan cũ chỉ vì nó đã được phê duyệt trước đó.

## Bảo vệ artifact và dữ liệu giữa các job

Artifact là một kênh chuyển dữ liệu giữa workflow/job. Với Terraform, saved plan, plan JSON, state export, test report và debug log đều có thể chứa dữ liệu nhạy cảm.

Quy tắc:

- Không tải artifact từ PR run vào job có secret hoặc cloud write permission.
- Không thực thi script, binary, module package hoặc Docker image từ artifact không tin cậy.
- Nếu cần đọc artifact để tạo report, parse theo schema rõ ràng, giới hạn kích thước và loại bỏ trường không cần thiết.
- Xác minh run ID, source repository, event type, commit SHA và actor trước khi dùng artifact.
- Không chỉ dựa vào tên artifact hoặc PR number để chứng minh nguồn gốc.
- Lưu plan artifact trusted ở storage riêng, mã hóa và giới hạn download.
- Không lưu raw state hoặc secret trong artifact PR.
- Đặt retention phù hợp và xóa cache/artifact theo quy trình.

### Tránh cache poisoning

Cache do PR tạo có thể chứa binary, dependency, generated file hoặc script bị thay đổi. Nếu job trusted sau đó khôi phục cache đó và thực thi nội dung, attacker có thể chuyển mã độc từ vùng PR sang vùng đặc quyền.

- Dùng cache key tách biệt giữa untrusted PR và trusted branch.
- Không cho job privileged restore cache được ghi bởi untrusted workflow.
- Không cache credential, `.terraform` chứa provider plugin chưa được tin cậy hoặc file state.
- Nếu cache provider/module, khóa theo lock file, CLI version, OS/architecture và trust domain.
- Có thể bỏ cache trong job nhạy cảm để giảm rủi ro.

Cache key có hash không tự chứng minh nội dung an toàn; nếu PR kiểm soát đầu vào của cache, nó có thể tạo nội dung độc hại với key hợp lệ.

## Runner cô lập cho PR không tin cậy

Runner xử lý PR cần được xem như môi trường chạy mã bên ngoài:

- Ưu tiên hosted runner tạm thời hoặc ephemeral self-hosted runner cho một job rồi hủy.
- Không giữ cloud credential, SSH key, token hoặc file cấu hình cá nhân trên runner.
- Không mount Docker socket hoặc thư mục host nhạy cảm cho job PR.
- Hạn chế network egress tới backend, metadata service, control plane và mạng nội bộ.
- Không chia sẻ workspace, process, cache ghi hoặc volume với job trusted.
- Dọn filesystem và credential sau job; không chỉ dựa vào checkout cleanup.
- Tách runner label/group cho PR không tin cậy và job triển khai.
- Theo dõi việc sử dụng runner, image và phiên bản tool.

Self-hosted runner lâu dài đặc biệt rủi ro nếu PR có thể chạy lệnh tùy ý. Mã độc có thể tồn tại sau khi job kết thúc, đọc file của job trước hoặc chờ credential được đưa vào ở job sau. Nếu phải dùng self-hosted runner, thiết kế ephemeral isolation và xác minh cleanup trước khi cho phép xử lý PR bên ngoài.

## Bảo vệ workflow và nguồn phụ thuộc

Workflow CI cũng là mã thực thi và cần quy trình review tương tự ứng dụng:

- Dùng branch protection, required review và CODEOWNERS cho `.github/workflows/**`, Terraform backend/provider config, script CI và lock file.
- Pin GitHub Actions và reusable workflow bằng full commit SHA đã kiểm tra.
- Giới hạn `permissions` ở workflow/job; không dùng quyền write mặc định rộng.
- Hạn chế action bên thứ ba; review source, release và quyền token mà action yêu cầu.
- Không truyền secret vào action không cần nó.
- Kiểm tra thay đổi provider source, module source, `.terraform.lock.hcl` và CLI configuration.
- Bảo vệ environment secrets bằng branch/ref restriction và required reviewers.
- Không cho phép PR thay workflow rồi tự cấp quyền mới cho chính nó.
- Ghi audit ai sửa workflow, ai phê duyệt và ai thực hiện deploy.

CODEOWNERS và review bắt buộc không thay thế sandbox, nhưng giúp bảo đảm thay đổi tới ranh giới tin cậy được người có trách nhiệm xem xét.

## Tránh shell injection từ metadata PR

Ngay cả khi workflow chỉ đọc title, branch name hoặc body, dữ liệu đó vẫn do người gửi PR kiểm soát. Không chèn trực tiếp expression vào shell:

```yaml
# Tránh cách nội suy trực tiếp dữ liệu PR vào shell.
- run: echo "PR title: ${{ github.event.pull_request.title }}"
```

Thay vào đó, truyền qua environment và xử lý như dữ liệu:

```yaml
- name: Read PR metadata
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
```

Ví dụ này chỉ minh họa cách tránh ghép trực tiếp expression vào cú pháp shell. Nếu dữ liệu được đưa vào lệnh khác, SQL, HTML, JSON hoặc API, vẫn phải escape/encode theo đúng ngữ cảnh. Không dùng metadata PR để tạo tên lệnh, đường dẫn file hoặc biểu thức có thể thực thi.

## Một kiến trúc workflow tham khảo

```text
                 Pull request (untrusted)
                           |
                           v
              PR checks: no secrets / no state
              - fmt and static analysis
              - isolated validate with no credentials
              - mock-based Terraform tests
                           |
                    Review / merge
                           |
                           v
              Protected branch (trusted commit)
                           |
                           v
              Trusted plan job
              - OIDC read-only role
              - read state / refresh resources
              - create protected plan artifact
                           |
                    Human approval
                           |
                           v
              Trusted apply job
              - verify commit and plan provenance
              - OIDC scoped write role
              - backend lock / concurrency
              - apply approved plan
                           |
                           v
                    Audit and report
```

PR job chỉ kiểm tra mã trong sandbox, không truy cập state/cloud secrets. Plan và apply chạy từ commit đã được merge và review, dùng identity riêng cùng approval. Nếu tổ chức cần plan trước merge, phải dùng sandbox không chứa secret/state production hoặc một thiết kế review riêng có ranh giới tin cậy rõ; không đơn giản cấp credential production cho PR để có plan sớm.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Fork PR không truy cập được secret | Nền tảng hạn chế secret/token cho fork PR | Thiết kế kiểm tra không cần secret; không bật chia sẻ secret chỉ để làm job pass |
| PR nội bộ có thể đọc repository secret | Cùng repository hoặc setting cho phép cấp secret | Phân loại contributor; tách workflow không secret và giới hạn environment/secret access |
| `pull_request_target` bị khai thác | Workflow có quyền cao nhưng checkout/chạy PR head | Gỡ checkout/execute PR code; chỉ xử lý metadata bằng workflow tối thiểu |
| `workflow_run` chạy mã từ artifact PR | Workflow privileged tải và thực thi artifact không tin cậy | Không execute artifact; xác minh provenance và parse dữ liệu theo schema hẹp |
| Terraform plan PR truy cập được production state | Job PR được cấp backend/cloud credential | Chuyển plan sang protected branch; thu hồi quyền state khỏi PR job |
| OIDC role bị assume từ PR | Job không tin cậy có `id-token: write` hoặc trust policy quá rộng | Bỏ OIDC khỏi PR job; ràng buộc trust policy với branch/environment/repository |
| Job trusted chạy binary từ cache PR | Cache key hoặc trust domain dùng chung | Tách cache, bỏ restore từ PR hoặc chỉ dùng cache đã xác minh |
| Self-hosted runner còn credential sau PR | Runner/workspace được tái sử dụng | Dùng ephemeral runner, cleanup và tách network/identity |
| Plan artifact chứa secret | Plan/state/input được lưu raw | Hạn chế quyền, mã hóa, retention ngắn; không đăng lên PR comment |
| `terraform validate` gọi provider dù không apply | Terraform cần provider schema/plugin | Chạy trong runner không secret, không state, network hạn chế và dependency được review |
| PR thay `.terraform.lock.hcl` hoặc provider source | Dependency nằm trong phạm vi mã PR | Review CODEOWNERS, pin source/version/checksum và không cấp credential khi init |
| Workflow comment bị shell injection | PR title/body được nội suy trực tiếp vào shell | Dùng environment, xử lý dữ liệu như input không tin cậy và escape theo ngữ cảnh |

## Checklist trước khi cho PR chạy CI

- [ ] Xác định PR đến từ fork, nhánh nội bộ hay nguồn tự động; không mặc định nội bộ là tin cậy.
- [ ] Workflow PR không nhận repository secret, cloud credential hoặc backend credential.
- [ ] `GITHUB_TOKEN` chỉ có quyền tối thiểu cần thiết, thường là read-only.
- [ ] PR job không có `id-token: write` hoặc quyền ghi ngoài nhu cầu.
- [ ] Không dùng `pull_request_target` để checkout hoặc thực thi PR head.
- [ ] Không thực thi artifact hoặc cache được tạo bởi workflow không tin cậy.
- [ ] Runner PR tạm thời, cô lập và không giữ credential giữa các job.
- [ ] Terraform init/validate/test được chạy không có secret/state và với dependency đã được review.
- [ ] Không chạy plan với production backend hoặc apply từ PR chưa merge.
- [ ] `data.external`, provider plugin, test apply và script được xem là mã có thể thực thi.
- [ ] Trusted plan chỉ chạy trên protected branch/commit đã review.
- [ ] OIDC trust policy ràng buộc repository, branch và environment phù hợp.
- [ ] Plan artifact được bảo vệ và gắn với commit/run ID cụ thể.
- [ ] Apply yêu cầu approval, quyền ghi giới hạn và backend locking.
- [ ] Workflow/action/lockfile/provider source được bảo vệ bằng review/CODEOWNERS.
- [ ] Log, output, artifact và cache không chứa secret hoặc raw state ngoài phạm vi.
- [ ] Có audit trail cho review, approval, plan và apply.

## Bài tự kiểm tra

1. Vì sao PR từ cùng repository vẫn có thể được xem là đầu vào không tin cậy?
2. `pull_request_target` khác `pull_request` ở ngữ cảnh quyền và rủi ro nào?
3. Vì sao không nên checkout PR head trong workflow `pull_request_target`?
4. `terraform plan` không chạy provisioner nhưng vẫn có thể thực thi thành phần nào?
5. Vì sao job PR không nên có quyền đọc Terraform state production?
6. OIDC có thể bị lạm dụng như thế nào nếu job PR được cấp `id-token: write`?
7. Artifact poisoning và cache poisoning xảy ra khi nào?
8. Vì sao self-hosted runner lâu dài không phù hợp cho PR không tin cậy?
9. Trusted plan và apply nên gắn với commit, artifact và approval nào?
10. Cần bảo vệ những file và thay đổi nào bằng CODEOWNERS hoặc required review?

Bạn hoàn thành bài khi có thể thiết kế một workflow PR kiểm tra mã mà không cấp secret/state, giải thích rõ ranh giới của từng event, và xây dựng pipeline trusted sau merge để plan/apply bằng identity ngắn hạn, approval cùng artifact provenance.

Trong module Terraform, mọi PR chưa được review đều có thể chứa mã hoặc workflow do người gửi kiểm soát. Hãy giữ secret, state và quyền cloud bên ngoài vùng PR; dùng runner cô lập cho kiểm tra; không thực thi PR code qua `pull_request_target` hoặc artifact không tin cậy; và chỉ cấp OIDC/plan/apply permissions cho commit đã được review trong protected environment. Ranh giới tin cậy cần được thể hiện bằng quyền thực tế, runner, artifact và audit, không chỉ bằng tên workflow.

## Tài liệu tham khảo

- [GitHub Actions: Events that trigger workflows](https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows)
- [GitHub Actions: Secure use reference](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)
- [GitHub Actions: Using secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions)
- [Terraform: CLI commands](https://developer.hashicorp.com/terraform/cli/commands)
