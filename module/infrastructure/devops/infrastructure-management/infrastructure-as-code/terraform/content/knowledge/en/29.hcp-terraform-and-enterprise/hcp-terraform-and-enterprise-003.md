# Lựa chọn luồng làm việc qua VCS, CLI hoặc API

HCP Terraform và Terraform Enterprise cung cấp workspace, remote state, run orchestration, policy controls và khả năng kết nối với hệ thống phát triển. Khi đưa Terraform vào quy trình nhóm, cần chọn cách một thay đổi được đưa vào run: thông qua Version Control System (VCS), qua Terraform CLI hay qua API. Mỗi luồng phù hợp với một cách tổ chức source, mức độ tự động hóa và trách nhiệm vận hành khác nhau.

VCS-driven workflow phù hợp khi Git repository là nguồn sự thật và mỗi commit hoặc pull request cần được kiểm tra, review trước khi apply. CLI-driven workflow phù hợp khi kỹ sư hoặc pipeline muốn khởi chạy run bằng các lệnh Terraform quen thuộc nhưng vẫn dùng workspace, state và remote execution của HCP Terraform/Enterprise. API-driven workflow phù hợp khi một hệ thống điều phối khác cần tạo configuration version, khởi chạy run, theo dõi trạng thái và xử lý approval theo quy trình riêng.

Ba cách khởi chạy này là một trục lựa chọn. Execution mode là một trục khác: run có thể thực thi trên remote worker, local CLI hoặc agent trong mạng riêng tùy cấu hình workspace và khả năng triển khai. Không nên đồng nhất VCS/CLI/API với remote/local/agent.

Sau bài học này, người học có thể:

- Phân biệt VCS-driven, CLI-driven và API-driven workflow.
- Chọn workflow theo nguồn sự thật, quy trình review và mức độ tự động hóa.
- Kết nối workspace với repository, branch và working directory.
- Cấu hình Terraform CLI để làm việc với workspace HCP Terraform/Enterprise.
- Hiểu cách API tạo configuration version, run và theo dõi trạng thái.
- Phân biệt workflow trigger với execution mode remote, local và agent.
- Quản lý API token, VCS connection và provider credentials đúng mục đích.
- Tổ chức approval, policy checks, concurrency và audit.
- Thiết kế quy trình chuyển đổi workflow mà không làm mất state hoặc thay đổi quyền sở hữu resource.

## 1. Ba luồng làm việc giải quyết cùng một bài toán

Một Terraform run cần source configuration, input variables, provider credentials, backend state và một quyết định có thực hiện apply hay không. HCP Terraform/Enterprise có thể tiếp nhận các thành phần này qua nhiều cách.

| Luồng | Cách khởi chạy | Nguồn cấu hình thường gặp | Phù hợp khi |
| --- | --- | --- | --- |
| VCS-driven | Push/merge commit hoặc pull request trong VCS kích hoạt run. | Git repository được kết nối với workspace. | Git là nguồn sự thật, cần speculative plan và review theo pull request. |
| CLI-driven | Người dùng hoặc pipeline chạy `terraform plan`/`apply`. | Working directory trên máy hoặc CI runner. | Muốn giữ trải nghiệm CLI, script hiện có và điều khiển run từ pipeline. |
| API-driven | Hệ thống gọi Terraform Cloud/Enterprise API. | Configuration version được upload hoặc nguồn cấu hình được API tham chiếu. | Cần orchestration từ portal, release system hoặc platform automation. |

Các luồng có thể cùng tồn tại trong một tổ chức nhưng mỗi workspace nên có workflow owner và quy tắc kích hoạt rõ ràng. Tránh để VCS webhook, pipeline CLI và một service API cùng khởi chạy thay đổi trên một state mà không có concurrency và ownership policy.

## 2. Workspace là đơn vị vận hành chính

Trong HCP Terraform/Enterprise, workspace thường gắn với một root module và state riêng. Workspace chứa hoặc tham chiếu các cấu hình như:

- Terraform version và provider requirements.
- Execution mode và agent pool nếu sử dụng agent.
- VCS repository, branch, working directory và trigger patterns nếu VCS-driven.
- Variables và variable sets.
- Run settings như auto-apply, speculative plan và apply requirements.
- Policy sets, run tasks và notifications nếu được cấu hình.
- Permissions, team access và project membership.
- State history, run history và audit information.

Workspace không chỉ là một thư mục Git. Nó là ranh giới vận hành gắn với state, quyền truy cập và run history. Trước khi chọn workflow, cần xác định ai sở hữu workspace, state nào được quản lý và cách thay đổi được đưa vào đó.

### Không nhầm workspace với execution mode

Workflow xác định cách cấu hình mới được gửi tới workspace. Execution mode xác định nơi Terraform thực thi:

| Execution mode | Nơi chạy Terraform | Trường hợp thường dùng |
| --- | --- | --- |
| Remote | Worker do HCP Terraform/Enterprise quản lý. | Muốn chạy tập trung, lưu log/run history và quản lý execution trong nền tảng. |
| Local | Máy kỹ sư hoặc CI runner chạy Terraform CLI. | Cần thực thi tại runner nhưng vẫn dùng workspace/state từ nền tảng. |
| Agent | Agent do tổ chức vận hành trong mạng riêng. | Runner cần truy cập private network, endpoint nội bộ hoặc môi trường hạn chế outbound. |

Một workspace CLI-driven có thể chạy remote execution; VCS-driven cũng thường chạy trên remote worker hoặc agent; API-driven có thể tạo run dùng execution mode đã cấu hình cho workspace. Hãy quyết định hai trục riêng biệt.

## 3. VCS-driven workflow hoạt động như thế nào?

VCS-driven workflow kết nối workspace với repository. Khi có commit hoặc pull request phù hợp, HCP Terraform/Enterprise nhận thay đổi, tạo run và cung cấp kết quả plan cho nhóm review.

```mermaid
flowchart TD
    A[Developer changes Terraform] --> B[Push branch / open pull request]
    B --> C[VCS integration event]
    C --> D[Workspace selects configuration]
    D --> E[Speculative plan]
    E --> F[Policy / run tasks / review]
    F --> G{Merge and approval?}
    G -- No --> H[Revise or close change]
    G -- Yes --> I[Queue confirmed run]
    I --> J[Apply after required checks]
    J --> K[State and run history updated]
```

Quy trình điển hình:

1. Kỹ sư tạo branch và thay đổi HCL.
2. Pull request được mở.
3. VCS gửi event tới HCP Terraform/Enterprise.
4. Workspace tạo speculative plan để dự đoán thay đổi.
5. Reviewer xem plan, policy checks và run tasks.
6. Pull request được merge theo branch protection.
7. Workspace tạo confirmed run từ commit đã merge.
8. Apply được thực hiện tự động hoặc sau approval tùy cấu hình.
9. State và run history được cập nhật.

### Ưu điểm

- Git commit và pull request tạo audit trail rõ ràng.
- Review code và plan trong cùng quy trình.
- Có thể yêu cầu branch protection và required status checks.
- Workspace tự nhận biết thay đổi trong repository.
- Dễ chuẩn hóa module, naming, review và release.

### Hạn chế và điểm cần quản lý

- Cần duy trì VCS integration, OAuth/app authorization và webhook.
- Repository layout, working directory và branch phải khớp workspace.
- Monorepo cần trigger patterns hoặc workspace mapping để tránh chạy thừa.
- Pull request từ fork và branch không tin cậy cần được giới hạn quyền.
- Thay đổi cấu hình ngoài Git, ví dụ workspace variables, vẫn cần audit riêng.

## 4. Kết nối workspace với VCS

VCS-driven workspace thường cần cấu hình:

- VCS provider và repository.
- Branch được theo dõi.
- Working directory chứa root module.
- Terraform version.
- Trigger patterns hoặc path filters nếu repository có nhiều module.
- Pull request speculative plan.
- Auto-apply hoặc yêu cầu approval.
- VCS connection permissions và webhook status.

Ví dụ repository:

```text
infrastructure/
├── modules/
│   ├── network/
│   └── application/
└── environments/
    ├── dev/network/
    │   ├── main.tf
    │   └── variables.tf
    ├── staging/network/
    └── production/network/
```

Workspace `network-production` có thể theo dõi branch `main` và working directory `infrastructure/environments/production/network`. Nếu working directory sai, Terraform có thể không tìm thấy root module hoặc workspace có thể lập plan từ cấu hình khác dự kiến.

### Monorepo và trigger patterns

Trong monorepo, một commit có thể thay đổi nhiều root module. Có thể tạo workspace riêng cho từng environment/component và cấu hình trigger patterns để chỉ chạy workspace liên quan.

Ví dụ:

| Workspace | Working directory | Trigger path |
| --- | --- | --- |
| `network-dev` | `infrastructure/environments/dev/network` | `infrastructure/modules/network/**`, `infrastructure/environments/dev/network/**` |
| `network-prod` | `infrastructure/environments/production/network` | `infrastructure/modules/network/**`, `infrastructure/environments/production/network/**` |
| `app-prod` | `infrastructure/environments/production/application` | `infrastructure/modules/application/**`, `infrastructure/environments/production/application/**` |

Trigger patterns cần phản ánh dependency của module. Nếu một shared module thay đổi, mọi workspace tiêu thụ nó có thể cần plan. Nếu filter thiếu đường dẫn, một thay đổi quan trọng có thể không kích hoạt workspace cần thiết.

### VCS connection khác API token

VCS connection dùng cơ chế OAuth hoặc Git app integration để HCP Terraform/Enterprise đọc repository và nhận event. API token dùng để xác thực client gọi Terraform platform API hoặc Terraform CLI. Hai loại credential có mục đích khác nhau và không nên thay thế lẫn nhau.

## 5. Speculative plan và review pull request

Speculative plan là plan phục vụ review, thường được tạo từ pull request hoặc thay đổi chưa được xác nhận để apply. Nó giúp reviewer thấy resource nào có thể được tạo, cập nhật, thay thế hoặc hủy trước khi merge.

Một quy trình review nên kiểm tra:

- Workspace và environment có đúng không?
- Plan có đọc đúng state không?
- Có resource nào bị destroy hoặc replace ngoài dự kiến không?
- Thay đổi IAM, network, database và encryption có được review kỹ không?
- Policy checks có pass không?
- Run tasks hoặc cost estimation có cảnh báo không?
- Các input variables có đúng môi trường không?

Speculative plan không tự thay đổi state và không tương đương một confirmed apply. Sau khi merge, workspace cần tạo confirmed run từ source revision được chọn theo workflow.

### Không dùng plan cũ sau khi source hoặc state thay đổi

Plan gắn với cấu hình, state và ngữ cảnh tại thời điểm tạo. Nếu commit, variables, state hoặc dependency thay đổi, kết quả cũ có thể không còn phù hợp. Tạo plan mới và review lại trước khi apply.

## 6. Auto-apply và approval trong VCS workflow

Workspace có thể được cấu hình tự động apply khi run đủ điều kiện, hoặc yêu cầu người có quyền xác nhận apply. Lựa chọn phụ thuộc rủi ro và quy trình change management.

| Cách apply | Phù hợp | Kiểm soát cần có |
| --- | --- | --- |
| Auto-apply | Dev hoặc thay đổi rủi ro thấp có kiểm thử tốt. | Branch protection, policy checks, quyền workspace và concurrency. |
| Manual apply | Production hoặc thay đổi có ảnh hưởng lớn. | Reviewer, approval, run visibility và quy trình change record. |
| Policy-gated | Tổ chức có quy tắc bắt buộc về security/cost/compliance. | Policy set, exception process và audit. |

Auto-apply không có nghĩa bỏ review code. Manual apply cũng không đảm bảo an toàn nếu reviewer không kiểm tra plan hoặc người approve có quyền quá rộng. Cần kết hợp quyền, policy và quy trình thay đổi.

## 7. CLI-driven workflow là gì?

CLI-driven workflow cho phép kỹ sư hoặc pipeline dùng Terraform CLI để khởi chạy run cho workspace HCP Terraform/Enterprise. Thay vì workspace tự khởi chạy từ commit VCS, lệnh CLI gửi cấu hình và yêu cầu plan/apply tới workspace.

Một cấu hình cloud block điển hình:

```hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-staging"
    }
  }
}
```

Hoặc có thể chọn workspace theo tags nếu tổ chức dùng quy tắc mapping phù hợp:

```hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      tags = ["network", "staging"]
    }
  }
}
```

Không cấu hình đồng thời `name` và `tags` trong cùng một workspace selection. Dùng một cách chọn phù hợp và đảm bảo kết quả là workspace dự kiến.

Khởi tạo và chạy:

```bash
terraform init
terraform workspace show
terraform plan
terraform apply
```

Với remote execution, CLI gửi yêu cầu tới workspace; plan và apply được thực hiện trên worker của nền tảng. Kỹ sư vẫn dùng các lệnh quen thuộc nhưng state và run history được quản lý tập trung.

### CLI-driven không có nghĩa state local

Khi cấu hình Terraform cloud block hoặc remote backend phù hợp, workspace HCP Terraform/Enterprise quản lý state. CLI là phương thức kích hoạt run; execution mode quyết định Terraform thực sự chạy ở local, remote worker hay agent.

### Chọn workspace rõ ràng

Nếu dùng workspace tags, phải đảm bảo chỉ có một workspace phù hợp với tag selection. Nếu có nhiều workspace cùng khớp, việc chọn workspace có thể không rõ ràng hoặc không đạt kết quả mong muốn. Với production, tên workspace cố định thường giúp dễ review và audit hơn.

## 8. Xác thực Terraform CLI với HCP Terraform/Enterprise

Terraform CLI cần API token để tương tác với HCP Terraform/Enterprise. Trên máy cá nhân, `terraform login` có thể mở luồng xác thực để lưu credential vào CLI credentials file.

```bash
terraform login
```

Trên CI, tránh tương tác browser. Cấp token qua secret manager hoặc cơ chế CI secret được bảo vệ và truyền vào môi trường theo cách CLI hỗ trợ. Với HCP Terraform, có thể dùng biến môi trường `TF_TOKEN_app_terraform_io`; Terraform Enterprise dùng hostname tương ứng theo quy tắc token environment variable của CLI.

Token cần được:

- Giới hạn theo user/team và quyền workspace cần thiết.
- Lưu trong secret store, không commit vào Git.
- Không in ra log hoặc đưa vào artifact.
- Xoay vòng và thu hồi khi workflow/user không còn cần.
- Tách token cho automation khỏi token cá nhân khi có thể.

API token xác thực CLI với nền tảng Terraform. Nó không thay thế provider credential dùng để gọi AWS/Azure/GCP API. Provider credentials có thể được cấu hình riêng hoặc được nền tảng cấp qua dynamic credentials/OIDC nếu workspace và provider hỗ trợ.

## 9. CLI workflow trong CI/CD

CLI-driven workflow phù hợp khi tổ chức đã có pipeline chuẩn hóa các bước format, validate, test, plan, approval và apply.

Ví dụ pipeline khái niệm:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Setup Terraform
    uses: hashicorp/setup-terraform@v3

  - name: Terraform init
    run: terraform init -input=false

  - name: Terraform validate
    run: terraform validate

  - name: Terraform plan
    run: terraform plan -input=false

  - name: Wait for approval
    run: echo "Approval is handled by the protected deployment environment"

  - name: Terraform apply
    run: terraform apply -input=false -auto-approve
```

Đây chỉ là skeleton. Với HCP Terraform/Enterprise, approval và apply có thể được thực hiện qua run UI/API hoặc CLI tùy workspace settings và quy trình. Không thêm `-auto-approve` nếu quy trình yêu cầu người review xác nhận apply. CI cần dừng và chờ approval thật, không dùng lệnh placeholder thay thế.

### Khi nào CLI-driven phù hợp?

- Pipeline hiện có đã quản lý release và approval.
- Muốn dùng cùng một bộ script cho nhiều môi trường.
- Cần chạy Terraform từ runner nội bộ hoặc agent.
- Cần khởi chạy run theo lịch hoặc theo một hệ thống build khác.
- Muốn chuyển dần từ local state sang remote workspace mà vẫn giữ CLI workflow.

### Điểm cần tránh

- Dùng API token cá nhân không giới hạn trong CI.
- Vô tình chạy local execution khi kỳ vọng remote execution.
- Chạy `apply -auto-approve` bỏ qua policy/approval cần thiết.
- Chạy đồng thời nhiều pipeline trên cùng workspace mà không có concurrency control.
- Dùng workspace selection mơ hồ.
- Lưu plan/state hoặc CLI credentials trong artifact công khai.

## 10. API-driven workflow là gì?

API-driven workflow để một hệ thống khác điều khiển vòng đời run bằng Terraform platform API. Ví dụ portal nội bộ nhận yêu cầu tạo môi trường, release orchestrator triển khai nhiều workspace theo thứ tự hoặc một service tự động khởi chạy run sau khi artifact được phê duyệt.

Một API-driven workflow thường gồm:

1. Xác định workspace đích.
2. Tạo hoặc chọn configuration version.
3. Upload source configuration nếu cần.
4. Tạo run gắn với configuration version và workspace.
5. Theo dõi trạng thái plan, policy checks và run tasks.
6. Chờ approval nếu run cần xác nhận.
7. Apply hoặc discard run theo quy trình.
8. Lưu run ID, commit, actor và kết quả vào hệ thống gọi API.

```mermaid
sequenceDiagram
    participant P as Platform portal / orchestrator
    participant API as HCP Terraform API
    participant W as Workspace
    participant R as Run worker
    P->>API: Create/select configuration version
    API-->>P: Configuration version ID and upload URL
    P->>API: Upload configuration archive
    P->>API: Create run for workspace
    API->>W: Queue run
    W->>R: Execute plan
    R-->>API: Plan and policy results
    API-->>P: Run status / plan summary
    P->>API: Confirm apply or discard after approval
    API->>R: Apply approved run
    R-->>API: Final status and state update
    API-->>P: Completion result
```

API-driven không nhất thiết phải upload source mỗi lần. Hệ thống có thể dùng configuration version được tạo từ VCS hoặc một quy trình upload đã có. Điều quan trọng là run được tạo, theo dõi và điều phối qua API thay vì dựa vào tương tác CLI trực tiếp.

## 11. Các đối tượng API cần hiểu

Tên resource API cụ thể có thể thay đổi theo API version, nhưng các khái niệm chính thường gồm:

| Đối tượng | Vai trò |
| --- | --- |
| Organization | Ranh giới quản trị và tài nguyên của tổ chức. |
| Project | Nhóm workspace theo ứng dụng hoặc đơn vị vận hành nếu được sử dụng. |
| Workspace | State, variables, settings, permissions và run history của một root module. |
| Configuration version | Phiên bản source configuration được gắn với run. |
| Run | Một chu kỳ plan/policy/apply cho workspace. |
| Plan | Kết quả đánh giá thay đổi dự kiến. |
| Apply | Giai đoạn thực hiện thay đổi sau khi đủ điều kiện. |
| Variable / variable set | Input cho workspace hoặc nhóm workspace. |
| Policy check / run task | Kiểm tra bổ sung trong run lifecycle. |

API client nên lưu các ID trả về thay vì suy đoán ID từ tên. Workspace name và workspace ID là hai khái niệm khác nhau; API endpoint thường cần ID.

## 12. Xác thực API và bảo vệ token

API client thường xác thực bằng bearer token trong header. Ví dụ cấu trúc request:

```bash
curl \
  --header "Authorization: Bearer $TFC_TOKEN" \
  --header "Content-Type: application/vnd.api+json" \
  https://app.terraform.io/api/v2/organizations/example-platform/workspaces
```

`TFC_TOKEN` là placeholder được cấp qua secret manager hoặc môi trường bảo mật. Không đặt token literal trong script, command history, repository hoặc log.

### Chọn loại token

Nền tảng có thể cung cấp user token, team token hoặc token dành cho automation tùy edition/cấu hình. Nên chọn token theo actor và scope:

- User token phù hợp thao tác cá nhân có audit theo user.
- Team token phù hợp automation đại diện cho team nếu quyền được cấp đúng phạm vi.
- Token automation/service account nếu nền tảng và chính sách tổ chức hỗ trợ.

Không dùng token cá nhân của quản trị viên cho mọi service. Token nên có thời hạn/chính sách xoay vòng, quyền tối thiểu và owner rõ ràng.

### Không nhầm API token với provider credentials

API token cho phép gọi Terraform platform API hoặc CLI. Nó không nhất thiết cho phép provider tạo resource trong cloud. HCP Terraform/Enterprise có thể dùng workspace credentials, dynamic provider credentials hoặc agent identity để cấp quyền provider riêng.

## 13. Tạo configuration version và run

Với API-driven workflow, client có thể tạo configuration version cho workspace, nhận thông tin upload, gửi source archive và tạo run tham chiếu configuration version đó.

Quy trình khái niệm:

```text
1. POST /workspaces/{workspace_id}/configuration-versions
2. Upload source archive to the returned upload URL
3. POST /runs with workspace and configuration-version references
4. GET /runs/{run_id} until a terminal status is reached
5. Confirm apply or discard according to approval policy
```

Các endpoint trên là dạng minh họa để mô tả chu trình, không phải script hoàn chỉnh. Client cần tuân theo JSON:API schema, upload URL, content type và trạng thái trả về của API version đang dùng.

### Source archive cần chứa gì?

Archive nên chứa root module và các local module/file cần thiết, nhưng không chứa:

- `.terraform/` cache.
- State file hoặc backup state.
- Saved plan.
- API token, provider secret hoặc private key.
- File local không thuộc source configuration.

Nếu module source nằm trong repository khác hoặc dùng registry, cấu hình cần tham chiếu đúng version và credential cần thiết. Không đóng gói secret vào archive.

### Idempotency và retry

API client có thể gặp timeout sau khi server đã nhận yêu cầu. Nếu gửi lại request tạo run một cách mù quáng, có thể tạo hai run cho cùng một thay đổi. Client nên lưu request/run identifiers, kiểm tra trạng thái trước khi retry và dùng cơ chế idempotency nếu API endpoint hỗ trợ.

Không retry tự động các thao tác apply hoặc approval khi chưa biết trạng thái run hiện tại. Trước hết truy vấn run và xác định nó đang queued, planning, policy checking, awaiting confirmation, applying hay đã kết thúc.

## 14. Theo dõi run và điều phối approval qua API

Hệ thống gọi API nên xử lý run như một state machine, không chỉ chờ một HTTP response thành công.

Các trạng thái tổng quát có thể gồm:

- Run được tạo hoặc đang chờ queue.
- Plan đang thực hiện.
- Policy checks hoặc run tasks đang chạy.
- Run chờ xác nhận apply.
- Apply đang thực hiện.
- Run hoàn tất hoặc bị hủy.
- Run thất bại hoặc bị discard.

Tên trạng thái chính xác phụ thuộc API và phiên bản nền tảng. Client nên đọc trạng thái thực tế, plan/apply status và diagnostics liên quan thay vì hard-code một danh sách thiếu.

### Approval phải gắn với run cụ thể

Approval record nên bao gồm:

- Workspace ID và environment.
- Run ID.
- Commit/configuration version.
- Plan summary hoặc artifact reference.
- Người approve và thời điểm.
- Change request/ticket.
- Quyết định confirm hoặc discard.

Nếu một run mới được tạo sau approval, không tái sử dụng approval cũ. Plan mới có thể chứa thay đổi khác.

## 15. Chọn workflow theo nhu cầu

| Tiêu chí | VCS-driven | CLI-driven | API-driven |
| --- | --- | --- | --- |
| Nguồn kích hoạt | Commit/PR event | Lệnh CLI | Hệ thống điều phối |
| Source of truth | Git repository | Working directory/CI artifact hoặc repo | Configuration version được API quản lý |
| Review chính | Pull request và run UI | CI job, CLI output và run UI | Portal/orchestrator và run API |
| Tự động hóa | Tích hợp sẵn với VCS | Script/pipeline | Tùy biến cao |
| Phù hợp monorepo | Có, cần mapping/trigger patterns | Có, pipeline chọn root module | Có, orchestrator chọn workspace/config version |
| Phức tạp vận hành | Thấp đến trung bình sau khi tích hợp | Trung bình | Cao hơn, cần quản lý API lifecycle và retry |
| Audit | Commit, PR và run history | CI run, actor và workspace run | API caller, run ID và hệ thống điều phối |
| Trường hợp điển hình | Infrastructure as code review qua Git | Pipeline hiện có muốn dùng Terraform CLI | Self-service portal hoặc multi-workspace orchestration |

### Chọn VCS-driven khi

- Git là nguồn sự thật của Terraform configuration.
- Mỗi thay đổi cần pull request và review.
- Muốn speculative plan gắn với commit.
- Muốn HCP Terraform/Enterprise theo dõi branch và tự kích hoạt run.
- Đội ngũ có thể quản lý VCS app/OAuth connection và branch protections.

### Chọn CLI-driven khi

- Đội ngũ đã có pipeline chuẩn và muốn giữ orchestration bên ngoài.
- Có script tạo nhiều cấu hình hoặc chọn workspace theo logic riêng.
- Kỹ sư cần chạy lệnh Terraform trực tiếp nhưng muốn remote state/run management.
- Cần dùng runner hoặc agent trong mạng nội bộ.
- Muốn chuyển đổi từng bước từ quy trình local sang workspace quản lý tập trung.

### Chọn API-driven khi

- Portal nội bộ tạo workspace hoặc yêu cầu hạ tầng theo form.
- Một release orchestrator cần triển khai nhiều workspace theo dependency order.
- Hệ thống cần cập nhật run status vào ticket hoặc service catalog.
- Cần điều khiển configuration version và approval bằng logic riêng.
- Số lượng run lớn cần tích hợp với platform automation.

Không chọn API chỉ vì muốn gọi `terraform plan` từ script. Nếu CLI đáp ứng đủ nhu cầu, CLI-driven thường ít thành phần phải tự duy trì hơn.

## 16. Kết hợp nhiều workflow mà không mất ownership

Một tổ chức có thể dùng VCS-driven cho module sản phẩm, CLI-driven cho các pipeline legacy và API-driven cho self-service. Tuy nhiên, mỗi workspace cần xác định rõ workflow chính để tránh nhiều nguồn cùng thay đổi state.

Ví dụ:

| Workspace | Workflow chính | Actor | Quyền apply |
| --- | --- | --- | --- |
| `network-dev` | VCS-driven | GitHub Actions integration | Auto-apply sau checks. |
| `network-prod` | VCS-driven | GitHub Actions integration | Manual approval. |
| `sandbox-request` | API-driven | Internal platform service | Approval trong portal. |
| `legacy-database` | CLI-driven | Release pipeline | Protected deployment job. |

Nếu cần chuyển một workspace từ CLI-driven sang VCS-driven:

1. Xác nhận root module hiện tại và commit tương ứng.
2. Xác nhận state/backend và resource ownership.
3. Kết nối repository, branch và working directory.
4. Tắt hoặc ngăn pipeline CLI cũ khởi chạy run trong giai đoạn chuyển đổi.
5. Tạo speculative plan từ VCS và so sánh với trạng thái mong đợi.
6. Xác nhận không có state migration hoặc resource replacement ngoài ý muốn.
7. Chuyển quyền kích hoạt run sang VCS workflow.
8. Ghi lại owner và quy trình rollback.

Không tạo workspace mới rồi import lại toàn bộ resource chỉ để đổi workflow nếu workspace/state hiện tại có thể được giữ nguyên. Workflow là cách khởi chạy run; thay đổi workflow không tự yêu cầu chuyển state.

## 17. Execution mode: remote, local và agent

Sau khi chọn workflow, cần chọn nơi Terraform chạy.

### Remote execution

HCP Terraform/Enterprise worker thực hiện init, plan và apply. Ưu điểm:

- Môi trường chạy tập trung và được quản lý.
- Run logs, state và policy checks liên kết với workspace.
- Không cần mỗi kỹ sư cài cùng một bộ công cụ để apply.
- Dễ áp dụng version, variables, team permissions và run controls.

Hạn chế:

- Worker cần truy cập provider APIs và module sources.
- Kết nối tới private endpoint có thể cần agent hoặc network integration.
- Cần quản lý provider credentials trong workspace/dynamic credentials.

### Local execution

Terraform CLI chạy trên máy người dùng hoặc CI runner, trong khi workspace vẫn có thể quản lý remote state. Cần đảm bảo runner có đúng Terraform/provider version, credential và network access. Local execution không có cùng isolation như remote worker do tổ chức quản lý.

### Agent execution

Agent chạy trong hạ tầng do tổ chức kiểm soát, có thể truy cập private network hoặc dịch vụ nội bộ. HCP Terraform/Enterprise điều phối run tới agent pool theo cấu hình workspace.

Agent cần:

- Được cài đặt và đăng ký đúng organization/agent pool.
- Có network access tối thiểu tới platform và API cần thiết.
- Có credential theo workload identity/secret management.
- Được vá, giám sát và cô lập khỏi workload không tin cậy.
- Có capacity/concurrency phù hợp số run.

Agent không phải một workflow trigger riêng. Workspace vẫn có thể được khởi chạy từ VCS, CLI hoặc API rồi thực thi trên agent.

## 18. Variables và secrets trong mỗi workflow

Variables có thể được truyền từ VCS/CLI/API hoặc quản lý trực tiếp trong workspace/variable sets. Cần xác định nguồn nào là authoritative để tránh cùng một biến có nhiều giá trị cạnh tranh.

Ví dụ phân loại:

| Loại biến | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Terraform input | `environment`, `region`, `instance_type` | Workspace variables hoặc variable sets. |
| Environment-specific value | `vpc_cidr`, `account_id` | Variable set theo project/environment. |
| Provider credential | Cloud role federation, workload identity | Dynamic credentials/OIDC hoặc secret manager. |
| Terraform platform token | CLI/API token | CI secret store hoặc token credentials helper. |
| Sensitive application value | Database password, API key | Secret manager; hạn chế đưa vào Terraform state. |

Đánh dấu biến `sensitive` giúp che một số hiển thị nhưng không loại bỏ giá trị khỏi state hoặc plan. Tránh đưa secret vào VCS, source archive, command line hoặc API request log.

### VCS, CLI và API không thay đổi yêu cầu bảo vệ secrets

VCS-driven workspace vẫn cần provider credentials. CLI-driven workspace vẫn cần API token và provider identity. API-driven workflow cần platform API token và provider identity cho run. Hãy tách các credential này theo mục đích và quyền.

## 19. Policy, run tasks và approval

HCP Terraform/Enterprise có thể tích hợp các kiểm soát trước khi apply như policy enforcement, run tasks, cost estimation hoặc approval workflow tùy edition/cấu hình.

Các kiểm soát nên được đặt ở vị trí phù hợp:

- **Pull request review:** kiểm tra thay đổi HCL và speculative plan.
- **Policy checks:** kiểm tra yêu cầu security/compliance như encryption, public exposure hoặc resource type.
- **Run tasks:** gọi hệ thống ngoài để kiểm tra hoặc ghi nhận thông tin.
- **Cost estimation:** đánh giá tác động chi phí nếu tính năng được bật.
- **Manual confirmation:** yêu cầu người có quyền phê duyệt trước apply.
- **Post-apply checks:** xác minh dịch vụ sau khi thay đổi hoàn tất.

Không nên coi một policy pass là bảo đảm tuyệt đối. Policy chỉ kiểm tra những quy tắc đã định nghĩa và những dữ liệu có sẵn trong run context. Cần có exception process, test policy và audit.

## 20. Concurrency và run queue

Một workspace thường gắn với một state. Nhiều run có thể được tạo gần nhau từ commit, CLI và API. Nền tảng quản lý run queue và state locking, nhưng hệ thống gọi API/CI vẫn cần xử lý trạng thái và tránh tạo run trùng.

Nguyên tắc:

- Gắn concurrency group trong CI với workspace/state identity.
- Không khởi chạy apply thứ hai khi run trước chưa kết thúc.
- API client kiểm tra run hiện tại trước khi retry tạo run.
- Không discard run của team khác nếu không có quyền và lý do rõ ràng.
- Không dùng `-lock=false` để vượt qua state contention.
- Xác minh source revision của run đang chờ trước khi approve.
- Xử lý stale plan bằng cách tạo run mới.

Run queue bảo vệ state consistency nhưng không tự giải quyết xung đột logic giữa hai thay đổi. Nhóm vẫn cần review thứ tự release và dependency giữa workspace.

## 21. Bảo mật và phân quyền theo workflow

Mỗi workflow cần credential phù hợp:

| Workflow | Credential nền tảng | Provider credential | Rủi ro cần giới hạn |
| --- | --- | --- | --- |
| VCS-driven | VCS connection của workspace; token API nếu automation bổ sung | Workspace/dynamic credentials | Repository/branch được trust, quyền sửa workflow và VCS app. |
| CLI-driven | Terraform CLI API token | Credential từ runner hoặc dynamic credentials | Token trong CI, workspace selection và local runner. |
| API-driven | Team/service automation token | Credential được workspace cấp cho run | Token scope, API orchestration và retry/idempotency. |

Không cấp quyền organization admin cho pipeline chỉ để tạo run nếu team token hoặc quyền workspace đủ dùng. VCS connection cũng không nên cấp quyền ghi repository nếu chỉ cần đọc source và nhận event.

### Audit trail

Ghi nhận:

- Ai hoặc hệ thống nào khởi chạy run.
- Workflow trigger (VCS, CLI hay API).
- Workspace, project và environment.
- Commit/configuration version.
- Run ID, plan summary, policy results và apply status.
- Người review/approve.
- API caller/service identity nếu có.
- Thời điểm và change request liên quan.

## 22. Chuyển đổi giữa các workflow

Việc đổi workflow thường không yêu cầu thay đổi resource address hoặc state, nhưng có thể làm thay đổi source configuration, run trigger và quyền truy cập.

### Từ CLI sang VCS

- Xác định commit đại diện cho cấu hình đang được áp dụng.
- Kết nối repository và đúng working directory.
- Chọn branch và trigger patterns.
- Kiểm tra variables, provider credentials và Terraform version.
- Tạo speculative plan và so sánh với trạng thái mong đợi.
- Ngừng pipeline CLI cũ trước khi bật auto-trigger mới.
- Giữ nguyên workspace/state nếu ownership không đổi.

### Từ VCS sang API

- Xác định hệ thống API sẽ quản lý configuration version.
- Xác định source archive hoặc VCS configuration version được dùng.
- Tạo API token riêng cho orchestrator.
- Thiết kế retry, run polling, approval và audit.
- Đảm bảo VCS webhook và API orchestrator không tạo run trùng.
- Kiểm thử trên workspace staging trước production.

### Từ API sang CLI

- Xác định CLI runner có thể truy cập đúng workspace và state.
- Cấp API token CLI theo quyền tối thiểu.
- Chuyển logic approval và status tracking sang pipeline nếu cần.
- Xác minh CLI không trỏ vào local state hoặc workspace khác.
- Chỉ tắt API orchestrator khi pipeline mới đã được kiểm thử.

## 23. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| VCS commit không tạo run | Sai branch, working directory, webhook hoặc trigger patterns. | Kiểm tra VCS connection, branch và workspace trigger settings. |
| Pull request không có speculative plan | Workspace chưa bật VCS integration/PR runs hoặc quyền VCS thiếu. | Kiểm tra integration và quyền repository/app. |
| Run dùng nhầm root module | Working directory hoặc archive root sai. | Đối chiếu cấu trúc source với workspace configuration. |
| CLI không tìm thấy workspace | Cloud block/organization/name/tags sai hoặc token không có quyền. | Xác minh workspace selection và CLI credentials. |
| CLI chạy local thay vì remote | Workspace execution mode hoặc cấu hình backend không như kỳ vọng. | Kiểm tra execution mode; phân biệt trigger với nơi thực thi. |
| `terraform init` báo lỗi token | API token hết hạn, thiếu quyền hoặc hostname sai. | Xoay token và kiểm tra credential helper/environment. |
| API tạo run trùng | Client retry sau timeout mà không truy vấn run cũ. | Lưu request/run ID và kiểm tra trạng thái trước retry. |
| API upload configuration thất bại | Archive sai cấu trúc, upload URL hết hạn hoặc content type không phù hợp. | Tạo configuration version mới và upload đúng archive/schema. |
| Run chờ confirmation quá lâu | Approval chưa được thực hiện hoặc actor không có quyền. | Kiểm tra run status và quyền apply. |
| Run bị policy deny | Policy set hoặc run task không đạt. | Đọc diagnostics; sửa cấu hình hoặc dùng exception process được duyệt. |
| Hai workflow cùng tạo run | Không có ownership/concurrency rule giữa VCS, CLI và API. | Chọn workflow chính hoặc điều phối run theo workspace. |
| Agent không nhận run | Agent pool offline, capacity hoặc workspace mapping sai. | Kiểm tra agent health, pool và network connectivity. |

## 24. Quy trình lựa chọn và triển khai workflow

1. **Xác định source of truth:** Git repository, CI workspace hoặc configuration service.
2. **Xác định actor:** developer, CI pipeline, portal hoặc release orchestrator.
3. **Chọn trigger:** VCS, CLI hay API theo cách thay đổi được khởi chạy.
4. **Chọn execution mode:** remote, local hoặc agent theo network và vận hành.
5. **Tạo workspace:** xác định project, state owner, Terraform version và permissions.
6. **Cấu hình source:** repository/branch/working directory, CLI cloud block hoặc API configuration version.
7. **Cấu hình variables:** chọn workspace variables/variable sets và nguồn secrets.
8. **Cấu hình credentials:** VCS connection, Terraform platform token và provider identity riêng.
9. **Cấu hình review:** speculative plan, policy, run tasks và approval.
10. **Cấu hình concurrency:** tránh nhiều nguồn khởi chạy run cạnh tranh trên cùng state.
11. **Kiểm thử staging:** xác nhận run trigger, plan, policy và apply flow.
12. **Ghi audit:** commit, actor, workspace, run ID, approval và kết quả.
13. **Chuyển production:** bật workflow theo kế hoạch và ngừng trigger cũ có kiểm soát.
14. **Rà soát định kỳ:** quyền token, VCS app, agent pool, policy và workflow ownership.

## 25. Checklist review

**Workflow trigger**

- Workspace có một workflow owner rõ ràng không?
- VCS, CLI hay API là nguồn khởi chạy chính?
- Có workflow khác có thể tạo run trùng không?
- Source configuration và commit/version có thể truy vết không?

**Execution**

- Remote, local hay agent có phù hợp network và security không?
- Terraform version và provider lock file có được kiểm soát không?
- Agent pool có health, capacity và access scope phù hợp không?

**Security**

- VCS connection có quyền tối thiểu không?
- CLI/API token có scope và owner rõ ràng không?
- Provider credentials có tách khỏi platform token không?
- Pull request/fork không tin cậy có bị ngăn nhận production credentials không?
- State, plan và logs có được bảo vệ không?

**Run lifecycle**

- Speculative plan và confirmed run có được phân biệt không?
- Policy checks và approval có đặt đúng chỗ không?
- API retry có chống tạo run trùng không?
- Concurrency được gắn với workspace/state identity không?
- Có audit run ID, source revision và approver không?

## Kết luận

VCS-driven, CLI-driven và API-driven là ba cách đưa cấu hình vào run của HCP Terraform/Enterprise. VCS-driven gắn thay đổi với commit và pull request; CLI-driven giữ trải nghiệm Terraform CLI trong khi workspace quản lý state và run; API-driven cho phép hệ thống khác điều phối configuration version, run và approval. Sau khi chọn trigger, cần quyết định execution mode remote, local hoặc agent riêng biệt. Workflow chỉ vận hành an toàn khi workspace ownership, credential, policy, approval, concurrency và audit được thiết kế đồng bộ. Chọn cách đơn giản nhất đáp ứng được source of truth và quy trình review sẽ giúp giảm thành phần tự vận hành mà vẫn giữ run có thể truy vết và kiểm soát.
