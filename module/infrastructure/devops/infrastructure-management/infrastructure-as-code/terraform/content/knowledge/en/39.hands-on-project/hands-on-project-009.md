# Xây dựng pipeline có kiểm thử, duyệt plan và apply đúng artifact

Một pipeline Terraform an toàn phải chứng minh được ba điều trước khi thay đổi hạ tầng: cấu hình đã qua kiểm thử; người có thẩm quyền đã xem và chấp thuận đúng kế hoạch; lệnh apply sử dụng chính artifact đã được duyệt. Nếu pipeline tạo một plan để review rồi tạo plan khác khi apply, kết quả thực tế có thể khác nội dung người duyệt đã xem.

Bài thực hành này xây dựng quy trình từ commit đến triển khai: kiểm tra HCL và module, chạy test, khởi tạo đúng backend, tạo saved plan, xuất bản bản đọc được để review, chờ approval trên environment được bảo vệ, rồi apply binary plan đã lưu. Pipeline cũng gắn artifact với commit, provider lock file, Terraform version và state identity để có thể truy vết.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Tách kiểm tra source code khỏi các bước cần quyền truy cập cloud.
- Chạy format, validate, unit/module test và policy checks trước khi triển khai.
- Tạo saved plan bằng lệnh terraform plan -out.
- Xuất nội dung plan để người review hiểu resource sẽ được tạo, thay đổi, thay thế hoặc xóa.
- Lưu binary plan và metadata thành artifact có thể truy vết.
- Dùng protected environment hoặc approval gate trước production apply.
- Tải và apply đúng artifact đã được duyệt, không tạo lại plan trong apply job.
- Phát hiện plan stale, state lock conflict và artifact không khớp commit.
- Giới hạn quyền của plan runner và apply runner.

Pipeline mẫu sử dụng GitHub Actions và AWS OIDC để minh họa một cách triển khai cụ thể. Các nguyên tắc về saved plan, review, approval và artifact áp dụng tương tự cho GitLab CI, Azure DevOps hoặc hệ thống CI khác.

## 2. Luồng triển khai tổng thể

~~~text
Pull request
    |
    v
Format / Validate / Unit tests
    |
    v
Policy và security checks trên source
    |
    v
Merge vào nhánh được bảo vệ
    |
    v
Checkout commit đã merge
    |
    v
Init đúng backend + workspace
    |
    v
terraform plan -out=tfplan
    |
    +----> terraform show ----> Review plan text
    |
    +----> Manifest + checksum
    |
    v
Đóng gói artifact của cùng workflow run
    |
    v
Protected environment approval
    |
    v
Download đúng artifact
    |
    v
Kiểm tra commit / version / checksum
    |
    v
Init cùng backend + workspace
    |
    v
terraform apply tfplan
    |
    v
Smoke test / readiness / deployment evidence
~~~

Điểm quan trọng là bước apply nhận binary plan từ bước plan. Không chạy terraform plan lần nữa trong apply job rồi apply kết quả mới.

## 3. Phân biệt kiểm thử source và kiểm thử kế hoạch

Các kiểm tra trong pipeline có phạm vi khác nhau:

| Kiểm tra | Thời điểm | Mục tiêu |
|---|---|---|
| terraform fmt -check | Pull request | Phát hiện HCL sai định dạng |
| terraform init -backend=false | Pull request | Tải module/provider mà không truy cập remote state |
| terraform validate | Pull request | Kiểm tra cấu trúc và kiểu cấu hình |
| terraform test | Pull request hoặc CI | Kiểm thử module, validation và behavior theo test files |
| Static security/policy checks | Pull request | Phát hiện cấu hình rủi ro trước khi plan |
| terraform plan | Sau merge hoặc trong môi trường tin cậy | Tính toán thay đổi dựa trên state và provider |
| Policy checks trên plan | Sau plan | Đánh giá thay đổi thực tế trong artifact |
| Approval | Sau khi plan sẵn sàng | Chấp thuận đúng kế hoạch và phạm vi |
| Apply saved plan | Sau approval | Thực thi chính xác kế hoạch đã review |
| Smoke test/readiness | Sau apply | Xác nhận dịch vụ hoạt động theo tiêu chí |

Kiểm thử source không chứng minh cloud API sẽ chấp nhận mọi thay đổi. Ngược lại, plan thành công cũng không thay thế unit test, policy check hoặc smoke test sau triển khai.

## 4. Tổ chức repository cho pipeline

Một cấu trúc đơn giản có thể như sau:

~~~text
terraform-project/
  .github/
    workflows/
      terraform-production.yml
  infra/
    production/
      backend.tf
      providers.tf
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
      .terraform.lock.hcl
      tests/
        module.tftest.hcl
  modules/
    network/
    compute/
    application/
  policies/
    production/
~~~

Root module trong infra/production đại diện cho một state identity. Nếu có nhiều environment hoặc root module, mỗi phần cần backend key, quyền truy cập và pipeline mapping rõ ràng. Không để hai pipeline cùng quản lý một resource bằng hai state khác nhau.

Không commit thư mục .terraform/, state file, plan binary hoặc credential vào repository. Commit .terraform.lock.hcl để pin provider selection; pin module version hoặc source reference để có thể tái lập cấu hình.

## 5. Pin Terraform và provider version

Pipeline plan và apply phải dùng cùng Terraform CLI version và cùng provider selections. Ví dụ:

~~~hcl
terraform {
  required_version = "~> 1.9"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Các version trong ví dụ chỉ minh họa. Dùng version constraint đã được dự án kiểm thử và commit file .terraform.lock.hcl. Trong CI, khởi tạo với -lockfile=readonly để pipeline không âm thầm cập nhật provider lock file.

Không dùng terraform init -upgrade trong apply job thông thường. Nâng provider là một thay đổi dependency cần review riêng, cập nhật lock file, chạy test và tạo plan mới.

## 6. Xác định môi trường và backend trước khi plan

Plan chỉ có ý nghĩa khi nó được tạo cho đúng:

- Repository commit và root module.
- Terraform version và provider lock file.
- Account/project/subscription và region.
- Backend và state key.
- Workspace hoặc state identity.
- Input variables và environment configuration.

Nên dùng root module/backend key riêng cho production và các môi trường khác. Ví dụ key có thể mang cấu trúc:

~~~text
terraform/production/terraform.tfstate
terraform/staging/terraform.tfstate
~~~

Đây là tên minh họa. Backend cần được cấu hình locking, versioning, mã hóa và IAM theo khả năng của dịch vụ. Credential backend phải được cấp qua identity hoặc secret mechanism của CI, không ghi vào file cấu hình công khai.

Nếu dùng workspace, pipeline phải chọn đúng workspace trước khi plan và lưu tên workspace trong metadata. Không giả định workspace mặc định luôn là production.

## 7. Thiết kế quyền cho plan và apply

Plan và apply không nhất thiết cần cùng một mức quyền:

| Runner | Quyền cần thiết | Quyền nên tránh |
|---|---|---|
| Pull request validation | Checkout source, tải provider/module, chạy test không cần cloud | Quyền ghi cloud hoặc đọc state production |
| Plan runner | Đọc state, lấy lock theo backend, đọc resource/API cần refresh và tạo plan | Thay đổi resource cloud nếu provider có thể hoạt động ở read-only mode |
| Apply runner | Đọc state và thực thi đúng thay đổi đã duyệt | Quyền quản trị rộng không liên quan tới root module |

Một số provider cần quyền bổ sung khi plan, ví dụ đọc thông tin dịch vụ hoặc kiểm tra data source. Backend cũng có thể cần quyền ghi lock dù plan không tạo resource. Thiết kế role theo yêu cầu thực tế của provider/backend và kiểm thử bằng quyền tối thiểu.

Ưu tiên OIDC/workload identity để CI nhận credential ngắn hạn. Tránh access key dài hạn trong repository hoặc biến môi trường dùng chung. Apply role nên được bảo vệ bởi environment approval và chỉ nhận từ workflow/branch tin cậy.

## 8. Kiểm thử trước khi tạo plan

Một bộ kiểm tra cơ bản:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test
~~~

terraform test có thể dùng mock provider cho unit test không cần tạo hạ tầng thật. Integration test có thể tạo resource tạm thời và cần account/project riêng, quyền giới hạn, naming convention, cleanup và ngân sách. Không chạy integration test phá hủy trong account production.

Có thể bổ sung:

- Kiểm tra secret và credential bị commit nhầm.
- Static analysis cho public exposure, encryption, IAM và network rule.
- Policy-as-code cho resource type, region, tag và naming.
- Kiểm tra module version và dependency lock.
- Kiểm tra thay đổi file backend hoặc provider config.

Đối với pull request từ fork không tin cậy, chỉ chạy các bước không cần secret hoặc cloud credentials. Không cấp OIDC role production cho workflow code do người ngoài kiểm soát.

## 9. Tạo saved plan

Sau khi source đã merge vào nhánh được bảo vệ, plan job checkout đúng commit và khởi tạo đúng backend:

~~~bash
terraform init -input=false -lockfile=readonly
terraform plan \
  -input=false \
  -lock-timeout=5m \
  -out=tfplan
~~~

-out=tfplan ghi kế hoạch nhị phân vào file. Đây là artifact cần được apply sau approval. Nếu bỏ -out, Terraform chỉ hiển thị plan ra terminal và apply job không thể sử dụng chính kế hoạch đó.

Không đặt -target hoặc -refresh=false như mặc định của pipeline để làm plan ngắn hơn. Nếu cần xử lý đặc biệt, phải có lý do, review phạm vi bị bỏ qua và chạy lại full plan sau đó.

## 10. Tạo bản plan dễ review

Binary plan không thuận tiện để con người đọc. Dùng terraform show để xuất nội dung:

~~~bash
terraform show -no-color tfplan > tfplan.txt
~~~

Reviewer cần kiểm tra:

- Resource được tạo, cập nhật, thay thế hoặc xóa.
- Thuộc tính quan trọng thay đổi như CIDR, IAM, encryption, public access và network exposure.
- Resource có forces replacement hoặc destroy/create.
- Thay đổi có nằm trong đúng environment và phạm vi yêu cầu không.
- Output và dependency có thay đổi ảnh hưởng consumer không.
- Có giá trị unknown hoặc computed cần lưu ý không.

Plan text là tài liệu review; binary tfplan mới là đầu vào cho lệnh apply. Không dùng file text thay cho binary plan.

## 11. Plan và state có thể chứa dữ liệu nhạy cảm

Saved plan có thể chứa giá trị cấu hình, dữ liệu nhạy cảm và thông tin resource, kể cả giá trị được đánh dấu sensitive trong HCL. Việc đánh dấu sensitive chủ yếu kiểm soát cách Terraform hiển thị; không biến plan hoặc state thành kho lưu trữ an toàn tự động.

Do đó:

- Hạn chế quyền tải artifact.
- Dùng retention ngắn phù hợp với thời gian approval.
- Không upload plan lên nơi công khai hoặc PR comment công khai.
- Không in toàn bộ plan JSON hoặc binary vào log.
- Không đính kèm state snapshot vào artifact.
- Không dùng plan artifact làm kho lưu secret.
- Xóa hoặc hết hạn artifact theo policy của CI.

Nếu cần policy engine đọc terraform show -json tfplan, xử lý JSON trong runner tin cậy, tránh log toàn bộ document và xóa file tạm sau khi hoàn tất.

## 12. Đóng gói artifact cùng metadata

Artifact nên chứa tối thiểu:

~~~text
tfplan
tfplan.txt
tfplan.sha256
plan-manifest.txt
~~~

Manifest ghi nhận context đã tạo plan, ví dụ:

~~~text
commit_sha=<git commit>
terraform_version=<terraform version>
root_module=infra/production
workspace=default
backend_identity=production-state-key
lockfile_sha256=<hash of .terraform.lock.hcl>
plan_sha256=<hash of tfplan>
workflow_run=<CI run identifier>
~~~

Giá trị backend identity nên là tên key hoặc alias không chứa credential. Không đưa access token, secret hoặc nội dung state vào manifest.

Checksum giúp phát hiện artifact bị hỏng hoặc thay đổi trong quá trình truyền. Checksum một mình không chứng minh nguồn gốc nếu người tấn công có thể thay cả file và checksum; cần kết hợp artifact từ đúng workflow run, quyền truy cập CI, commit identity và provenance/signature nếu hệ thống hỗ trợ.

## 13. Review và approval đúng thời điểm

Approval nên diễn ra sau khi plan hoàn tất và bản đọc được đã sẵn sàng. Người duyệt cần thấy:

- Commit SHA và pull request đã merge.
- Environment, root module, backend identity và workspace.
- Tóm tắt create/update/replace/destroy.
- Plan text đầy đủ trong vùng truy cập được bảo vệ.
- Policy/security/cost check result.
- Các resource nhạy cảm hoặc destructive action.
- Người chịu trách nhiệm và change window.

Dùng protected environment của CI để yêu cầu reviewer trước khi apply job bắt đầu. Approval phải gắn với artifact trong cùng workflow run. Nếu có commit mới hoặc plan mới, approval cũ không được tự động áp dụng cho kế hoạch mới.

## 14. Apply đúng binary plan đã duyệt

Apply job cần checkout cùng commit, khởi tạo cùng backend/workspace và tải artifact từ đúng workflow run:

~~~bash
terraform init -input=false -lockfile=readonly
sha256sum --check tfplan.sha256
terraform apply -input=false -lock-timeout=5m tfplan
~~~

Khi truyền file saved plan vào terraform apply, Terraform thực thi kế hoạch đã lưu và không tạo một plan mới để thay thế. Không gọi terraform apply không có tên file trong bước này vì lệnh đó sẽ tạo hoặc yêu cầu một kế hoạch khác.

Trước apply, kiểm tra manifest khớp commit hiện tại, Terraform version, lock file hash, root module, workspace và backend identity. Nếu một trong các yếu tố không khớp, dừng pipeline và tạo plan mới.

## 15. Ví dụ workflow GitHub Actions

Workflow dưới đây minh họa luồng PR validation và production plan/apply. Nó dùng AWS OIDC làm ví dụ cho bước xác thực; nếu dùng cloud khác, thay bước đó bằng workload identity tương ứng. Thay Terraform version, role ARN, region, environment và root module theo cấu hình đã kiểm thử của dự án.

~~~yaml
name: terraform-production

on:
  pull_request:
    paths:
      - "infra/production/**"
      - "modules/**"
      - "policies/**"
      - ".github/workflows/terraform-production.yml"
  push:
    branches: ["main"]
    paths:
      - "infra/production/**"
      - "modules/**"
      - "policies/**"
      - ".github/workflows/terraform-production.yml"

permissions:
  contents: read

concurrency:
  group: terraform-production
  cancel-in-progress: false

jobs:
  validate:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: infra/production
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Format
        run: terraform fmt -check -recursive
        working-directory: .
      - name: Initialize without backend
        run: terraform init -backend=false -input=false -lockfile=readonly
      - name: Validate
        run: terraform validate
      - name: Unit tests
        run: terraform test

  plan:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: validate
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    defaults:
      run:
        working-directory: infra/production
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - name: Authenticate with plan role
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.TF_PLAN_ROLE_ARN }}
          aws-region: ap-southeast-1
      - name: Initialize
        run: terraform init -input=false -lockfile=readonly
      - name: Create saved plan
        run: terraform plan -input=false -lock-timeout=5m -out=tfplan
      - name: Render review file
        run: terraform show -no-color tfplan > tfplan.txt
      - name: Create manifest and checksum
        shell: bash
        run: |
          sha256sum tfplan > tfplan.sha256
          {
            echo "commit_sha=$GITHUB_SHA"
            echo "terraform_version=$(terraform version -json | jq -r .terraform_version)"
            echo "root_module=infra/production"
            echo "workspace=$(terraform workspace show)"
            echo "backend_identity=production-state-key"
            echo "lockfile_sha256=$(sha256sum .terraform.lock.hcl | cut -d' ' -f1)"
            echo "plan_sha256=$(sha256sum tfplan | cut -d' ' -f1)"
            echo "workflow_run=$GITHUB_RUN_ID"
          } > plan-manifest.txt
      - uses: actions/upload-artifact@v4
        with:
          name: production-tfplan
          path: |
            infra/production/tfplan
            infra/production/tfplan.txt
            infra/production/tfplan.sha256
            infra/production/plan-manifest.txt
          if-no-files-found: error
          retention-days: 2

  apply:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: plan
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    defaults:
      run:
        working-directory: infra/production
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: "1.9.8"
      - uses: actions/download-artifact@v4
        with:
          name: production-tfplan
          path: infra/production
      - name: Verify plan provenance
        shell: bash
        run: |
          test "$(sed -n 's/^commit_sha=//p' plan-manifest.txt)" = "$GITHUB_SHA"
          test "$(sed -n 's/^workflow_run=//p' plan-manifest.txt)" = "$GITHUB_RUN_ID"
          test "$(sed -n 's/^terraform_version=//p' plan-manifest.txt)" = "$(terraform version -json | jq -r .terraform_version)"
          test "$(sed -n 's/^root_module=//p' plan-manifest.txt)" = "infra/production"
          test "$(sed -n 's/^workspace=//p' plan-manifest.txt)" = "default"
          test "$(sed -n 's/^backend_identity=//p' plan-manifest.txt)" = "production-state-key"
          test "$(sed -n 's/^lockfile_sha256=//p' plan-manifest.txt)" = "$(sha256sum .terraform.lock.hcl | cut -d' ' -f1)"
          test "$(sed -n 's/^plan_sha256=//p' plan-manifest.txt)" = "$(sha256sum tfplan | cut -d' ' -f1)"
          sha256sum --check tfplan.sha256
      - name: Authenticate with apply role
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.TF_APPLY_ROLE_ARN }}
          aws-region: ap-southeast-1
      - name: Initialize same backend
        run: terraform init -input=false -lockfile=readonly
      - name: Verify selected workspace
        run: test "$(terraform workspace show)" = "default"
      - name: Apply reviewed plan
        run: terraform apply -input=false -lock-timeout=5m tfplan
~~~

Workflow là khung minh họa cần được kiểm thử và điều chỉnh trước khi dùng. Backend của root module phải được cấu hình sẵn; OIDC trust policy phải giới hạn repository, branch và environment. Role plan cần quyền đọc resource/state phù hợp; role apply mới có quyền thay đổi resource. Artifact có chứa plan nhạy cảm nên phải giới hạn quyền truy cập và retention. Trong repository production, nên pin các action bên thứ ba bằng commit SHA đầy đủ và cập nhật có kiểm soát thay vì phụ thuộc vào tag di động.

Trong ví dụ, apply job chạy cùng workflow run và tải artifact theo tên. Nếu hệ thống CI lưu artifact theo run ID hoặc yêu cầu định danh khác, phải khóa việc tải đúng artifact từ đúng run, không tải artifact mới nhất theo tên chung từ một run khác.

## 16. Vì sao không tạo lại plan trong apply job?

Giả sử reviewer xem plan A, nhưng apply job chạy terraform plan lần nữa và tạo plan B. State, data source, cloud resource hoặc input có thể đã thay đổi giữa hai thời điểm. Người duyệt đã chấp thuận A nhưng pipeline lại thực thi B.

Quy trình đúng:

1. Plan job tạo binary tfplan.
2. Review job hoặc người duyệt đọc tfplan.txt.
3. Approval gắn với artifact của cùng workflow run.
4. Apply job tải binary đó.
5. Apply job kiểm tra manifest và checksum.
6. Terraform apply nhận đúng file tfplan.

Nếu plan stale, Terraform có thể từ chối apply vì state đã thay đổi. Khi đó phải tạo plan mới, chạy lại policy/review và xin approval mới. Không bỏ qua kiểm tra stale để cố áp dụng kế hoạch cũ.

## 17. Plan artifact stale và state thay đổi giữa plan/apply

Saved plan là snapshot của cấu hình, provider selections, input và state serial tại thời điểm tạo. Trong thời gian chờ approval:

- Một pipeline khác có thể apply vào cùng state.
- Người vận hành có thể thay đổi resource ngoài Terraform.
- Backend state có thể được cập nhật hoặc migrate.
- Commit hoặc provider lock file có thể thay đổi.
- Plan artifact có thể hết hạn.

Nếu state đã thay đổi, apply saved plan thường bị từ chối vì plan không còn tương thích với state hiện tại. Đây là bảo vệ cần thiết. Tạo plan mới và review lại thay vì dùng -lock=false, tắt refresh hoặc thay đổi state thủ công để ép apply.

## 18. State locking và pipeline concurrency

Remote backend locking ngăn nhiều thao tác ghi state đồng thời trong cùng state identity. Pipeline concurrency group giúp hạn chế các run cạnh tranh ngay từ CI. Hai cơ chế bổ sung nhau:

- CI concurrency điều phối run theo repository/environment.
- Backend lock bảo vệ state kể cả khi có người chạy Terraform ngoài CI.
- Cloud API quota cần cơ chế điều phối riêng; state lock không giới hạn API request từ state khác.

Không tắt state locking trong pipeline production. Nếu lock timeout, xác minh process giữ lock và workflow đang chạy. Không force-unlock khi operation cũ vẫn có thể ghi state.

## 19. Approval phải bảo vệ đúng environment

Protected environment có thể yêu cầu reviewer, giới hạn branch được deploy và kiểm soát secret/environment variable. Cấu hình:

- Chỉ cho phép nhánh đã bảo vệ hoặc workflow tin cậy.
- Chỉ định reviewer có trách nhiệm với môi trường.
- Không cho người khởi tạo workflow tự phê duyệt nếu policy yêu cầu separation of duties.
- Gắn deployment với đúng commit và plan artifact.
- Có change window hoặc ticket reference khi tổ chức yêu cầu.

Approval của GitHub Environment là một gate vận hành. Nếu tổ chức cần phê duyệt theo change management bên ngoài, lưu reference và bằng chứng vào manifest hoặc deployment record.

## 20. Policy checks trên saved plan

Policy cần đánh giá thay đổi thực tế chứ không chỉ source code. Có thể chuyển binary plan thành JSON trong runner tin cậy:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

Policy engine có thể kiểm tra:

- Không tạo public IP hoặc public endpoint ngoài phê duyệt.
- Storage/database phải bật encryption.
- IAM policy không cấp quyền rộng ngoài tiêu chuẩn.
- Resource production có tag owner và cost center.
- Không xóa database, volume hoặc backup quan trọng.
- Region, SKU và network range nằm trong allowlist.

tfplan.json có thể chứa dữ liệu nhạy cảm. Chỉ lưu tạm trong runner, hạn chế output, không upload công khai và xóa sau khi policy evaluation kết thúc. Nếu policy thất bại, không tạo approval gate cho apply.

## 21. Kiểm thử sau apply

Apply thành công chỉ cho biết provider đã hoàn thành các thao tác theo phản hồi nhận được. Pipeline cần smoke test phù hợp với dịch vụ:

- Kiểm tra endpoint hoặc health check.
- Xác minh resource quan trọng ở trạng thái ready.
- Kiểm tra DNS, TLS hoặc network connectivity nếu thay đổi có liên quan.
- Xác nhận application response hoặc synthetic transaction.
- Kiểm tra metric/error rate trong khoảng quan sát.

Smoke test nên có timeout và retry giới hạn cho eventual consistency. Nếu test thất bại, đánh dấu deployment cần điều tra và chạy runbook. Không tự động destroy toàn bộ resource vừa apply vì rollback có thể gây mất dữ liệu hoặc mở rộng sự cố.

## 22. Lưu deployment evidence

Sau mỗi run, lưu metadata đủ để tái dựng quyết định:

| Bằng chứng | Mục đích |
|---|---|
| Commit SHA | Xác định source đã triển khai |
| Terraform version | Tái lập CLI behavior |
| Provider lock file hash | Xác định provider selections |
| Root module/backend/workspace | Xác định state identity |
| Plan artifact ID và checksum | Xác định chính artifact được review/apply |
| Reviewer/approval time | Truy vết quyết định |
| Apply run ID và result | Truy vết thao tác |
| Smoke test result | Xác nhận hậu kiểm |

Không lưu credential hoặc state snapshot trong deployment evidence. Lưu artifact và manifest theo retention, access control và audit policy của tổ chức.

## 23. Xử lý khi pipeline thất bại

| Điểm thất bại | Hành động |
|---|---|
| Format/validate/test fail | Sửa source và gửi commit mới |
| Init fail | Kiểm tra backend, network, identity và provider lock |
| Plan fail | Đọc provider error, state lock, quota và resource status |
| Policy fail | Sửa cấu hình hoặc xin exception theo quy trình |
| Approval bị từ chối | Không apply; cập nhật thiết kế hoặc change request |
| Artifact không tồn tại/hết hạn | Tạo plan mới và review lại |
| Checksum/manifest không khớp | Dừng apply, điều tra provenance |
| Plan stale | Tạo plan mới, chạy policy và xin approval mới |
| Apply fail một phần | Kiểm tra state và cloud inventory, tạo plan mới trước khi tiếp tục |
| Smoke test fail | Điều tra service/network, thực hiện rollback có chủ đích nếu phù hợp |

Không tự động lặp lại toàn bộ workflow sau lỗi apply mà chưa kiểm tra state. Một số resource đã được tạo thành công dù job thất bại ở bước sau; plan mới sẽ cho biết trạng thái cần hội tụ.

## 24. Bài tập thực hành

Tạo một root module nhỏ trong môi trường sandbox có remote backend và một resource ít rủi ro, ví dụ bucket hoặc network component không chứa dữ liệu thật. Thực hiện:

1. Pin Terraform/provider version và commit lock file.
2. Viết một module/resource cùng variable validation và output.
3. Tạo ít nhất một test file dùng mock provider nếu phù hợp.
4. Tạo pull request và làm cho fmt, init, validate, test chạy tự động.
5. Merge vào nhánh được bảo vệ trong repository thực hành.
6. Tạo saved plan và bản text review.
7. Kiểm tra manifest gồm commit, version, backend identity và checksum.
8. Chờ approval trên environment sandbox được bảo vệ.
9. Tải artifact và apply đúng binary plan.
10. Chạy smoke test và lưu deployment evidence.
11. Thay đổi một thuộc tính để tạo plan mới và quan sát quy trình review.
12. Tạo một thay đổi khác trong state trước khi apply saved plan để quan sát stale-plan protection trong môi trường thử nghiệm an toàn.

Không thử stale-plan bằng cách chỉnh sửa state JSON hoặc tắt locking. Dùng một lần apply hợp lệ khác trên cùng state để tạo tình huống state serial thay đổi, sau đó quan sát Terraform từ chối plan cũ.

## 25. Tiêu chí nghiệm thu

- [ ] Pull request chạy fmt, init, validate và test.
- [ ] Pull request không cần cloud write credentials.
- [ ] Plan job checkout đúng commit đã merge.
- [ ] Plan job dùng đúng backend và workspace.
- [ ] Binary saved plan được tạo thành công.
- [ ] Bản text plan sẵn sàng cho reviewer trong vùng bảo mật.
- [ ] Artifact chứa plan, manifest và checksum.
- [ ] Manifest gắn artifact với commit, Terraform version và lock file hash.
- [ ] Protected environment yêu cầu approval trước apply.
- [ ] Apply job tải artifact từ đúng workflow run.
- [ ] Apply job xác minh manifest và checksum.
- [ ] Apply job khởi tạo cùng backend/workspace và dùng lock.
- [ ] Lệnh apply nhận binary plan đã duyệt.
- [ ] Không tạo lại plan trong apply job.
- [ ] Plan stale dẫn tới dừng và yêu cầu plan/review mới.
- [ ] Smoke test và deployment evidence được lưu.

## 26. Thực hành tốt

Tách pipeline thành kiểm thử source, tạo plan, review/approval, apply và hậu kiểm. Plan được tạo sau khi commit đã merge vào nhánh tin cậy; artifact phải gắn với commit, Terraform version, provider lock file và state identity. Reviewer đọc bản plan text trong vùng bảo mật, còn apply job sử dụng binary plan từ chính workflow run đó.

Giữ plan artifact như dữ liệu nhạy cảm, giới hạn quyền và thời gian lưu. Dùng OIDC/workload identity và quyền riêng cho plan/apply; bảo vệ production bằng protected environment và state locking. Nếu state thay đổi, artifact hết hạn hoặc metadata không khớp, tạo plan mới và review lại.

Một pipeline đạt yêu cầu không chỉ kết thúc ở terraform apply thành công. Nó còn phải chứng minh cấu hình đã được kiểm thử, kế hoạch đã được chấp thuận, đúng artifact đã được thực thi và kết quả sau triển khai đã được kiểm tra, lưu bằng chứng.
