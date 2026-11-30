# Hiểu workspace của nền tảng quản lý và khác biệt với CLI workspace

Trong HCP Terraform, workspace là đơn vị quản trị một lần triển khai hạ tầng: nó gắn cấu hình Terraform với state, lịch sử runs, biến, quyền truy cập và các thiết lập vận hành. Workspace của nền tảng vì vậy có vai trò rộng hơn một tên state.

Terraform CLI cũng có khái niệm workspace, nhưng CLI workspace chủ yếu tạo nhiều state độc lập từ cùng một root module và backend. Nó không tự tạo một không gian quản trị riêng với VCS connection, variable sets, run history hay RBAC. Hiểu đúng hai khái niệm giúp chọn đúng cách tổ chức môi trường, phân quyền và điều phối plan/apply.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích workspace của HCP Terraform là đơn vị quản trị cấu hình, state và quy trình runs.
- Phân biệt HCP Terraform workspace với Terraform CLI workspace.
- Hiểu mối quan hệ giữa organization, project và workspace.
- Nhận diện các cách kích hoạt run qua VCS, CLI và API.
- Phân biệt remote, agent và local execution mode.
- Quản lý workspace variables, environment variables và variable sets.
- Thiết kế quyền truy cập workspace theo team và trách nhiệm.
- Hiểu state versions, locking, run queue và workspace locking.
- Chia sẻ dữ liệu giữa các workspace và điều phối thay đổi liên workspace.
- Chọn mô hình workspace phù hợp với môi trường, ownership và ranh giới bảo mật.

## 2. Workspace trong HCP Terraform là gì?

### 2.1. Một đơn vị quản trị triển khai

Một HCP Terraform workspace đại diện cho một phạm vi hạ tầng được quản lý bằng một cấu hình Terraform và state tương ứng. Workspace tập hợp nhiều thông tin vận hành:

- Cấu hình nguồn: repository VCS và working directory, hoặc cấu hình được gửi qua CLI/API.
- State hiện tại và các state versions trước đó.
- Lịch sử runs: plan, policy checks, apply và kết quả.
- Terraform version và provider dependency lock file theo workflow.
- Terraform variables và environment variables.
- Variable sets được áp dụng cho workspace.
- Execution mode, agent pool và các thiết lập run.
- Quyền của team/user và một số policy/settings liên quan.

Workspace giúp nhóm quản lý vòng đời của một phần hạ tầng từ một giao diện và API thống nhất.

### 2.2. Workspace thường quản lý một state

Ví dụ tổ chức có các workspace:

```text
Organization: acme-platform
  Project: production
    Workspace: network-prod
    Workspace: orders-prod
    Workspace: identity-prod
  Project: nonproduction
    Workspace: network-dev
    Workspace: orders-dev
    Workspace: preview-branch-42
```

Mỗi workspace có state riêng. `orders-prod` và `orders-dev` có thể dùng cùng một module source nhưng theo dõi các resource instance khác nhau, có variables, credentials và quyền truy cập khác nhau.

Project giúp nhóm các workspace có liên quan. Nó không gộp state của chúng thành một state chung.

### 2.3. Workspace không phải thư mục source code

Workspace có thể trỏ đến repository và working directory, nhưng bản thân workspace không phải một bản sao thư mục trên máy developer. Nhiều workspace có thể dùng cùng repository và cùng working directory, chỉ khác variables, credentials, execution settings hoặc state.

Ngược lại, một repository có thể chứa nhiều root module. Các workspace khác nhau có thể trỏ đến các working directory khác nhau nếu thiết kế triển khai yêu cầu.

### 2.4. Workspace không phải cloud account

Tạo workspace `prod` không tự tạo AWS account, Azure subscription hoặc Google Cloud project. Identity và quyền cloud đến từ credentials, workload identity hoặc role được cấu hình cho run.

Muốn production có ranh giới bảo mật rõ, phải kết hợp workspace permissions, backend/state access, provider identity, project/team access và approval policy.

## 3. Phân cấp organization, project và workspace

### 3.1. Organization

Organization là vùng quản trị cấp cao trong HCP Terraform. Nó chứa projects, workspaces, teams, variable sets, policies và các thiết lập dùng chung theo khả năng của gói dịch vụ.

Organization thường phản ánh một đơn vị doanh nghiệp hoặc ranh giới quản trị. Quyền ở cấp organization có thể ảnh hưởng nhiều workspace nên cần được cấp có chủ đích.

### 3.2. Project

Project nhóm các workspace theo sản phẩm, môi trường, nhóm sở hữu hoặc domain. Ví dụ:

- `network-platform`: các workspace quản lý mạng dùng chung.
- `commerce`: các workspace của hệ thống thương mại.
- `sandbox`: workspace thử nghiệm có vòng đời ngắn.

Project giúp tổ chức inventory và áp dụng một số thiết lập hoặc quyền ở phạm vi nhóm. Nó không thay thế state riêng của từng workspace.

### 3.3. Workspace

Workspace là nơi cấu hình một lần triển khai cụ thể: source, variables, state, run settings, permissions và history. Đây thường là đơn vị để theo dõi ai đã plan/apply hạ tầng nào và run đó sử dụng input nào.

### 3.4. Bảng phân biệt

| Thành phần | Vai trò | Phạm vi điển hình |
|---|---|---|
| Organization | Ranh giới quản trị cấp cao | Teams, policies, projects, workspaces |
| Project | Nhóm các workspace liên quan | Domain, sản phẩm hoặc môi trường |
| Workspace | Đơn vị quản lý một cấu hình triển khai và state | Runs, variables, state, permissions, settings |
| Root module | Bộ cấu hình Terraform được chạy | HCL, modules, providers, resources |
| CLI workspace | Một state instance trong root module/backend | State context được chọn bằng Terraform CLI |

## 4. HCP Terraform workspace khác CLI workspace như thế nào?

### 4.1. CLI workspace

Terraform CLI workspace tạo nhiều state trong cùng một root module và backend. Các workspace dùng chung source HCL và provider configuration; giá trị input có thể được cấp khác nhau.

```bash
terraform workspace list
terraform workspace new dev
terraform workspace select prod
terraform workspace show
```

CLI workspace chủ yếu giải quyết việc tách state cho các bản sao của cùng cấu hình. Nó không tự cung cấp RBAC độc lập, VCS integration, run queue hoặc variable sets.

### 4.2. HCP Terraform workspace

HCP Terraform workspace là một đối tượng trên nền tảng. Ngoài state, nó còn có thể quản lý:

- Kết nối VCS và working directory.
- Variables và variable sets.
- Run history, plan logs và apply approvals.
- Execution mode và agent pool.
- Team permissions.
- Run triggers, auto-apply và các thiết lập workspace khác.

Vì vậy, hai HCP workspaces có thể dùng cùng HCL nhưng có quyền, credentials, state và quy trình phê duyệt riêng.

### 4.3. So sánh trực tiếp

| Tiêu chí | Terraform CLI workspace | HCP Terraform workspace |
|---|---|---|
| Đối tượng | State context trong một working directory/backend | Đối tượng quản trị trên nền tảng |
| State | Một state riêng cho mỗi CLI workspace | State và state history riêng của workspace |
| HCL | Dùng chung root module | Có thể dùng chung repo/working directory hoặc cấu hình riêng |
| Variables | Cấp qua tfvars, environment hoặc CLI | Workspace variables, variable sets và environment |
| VCS integration | Không tự quản lý | Có thể kết nối repo và tạo runs theo commit |
| Run history | Chủ yếu ở terminal/CI bên ngoài | Có lịch sử runs và kết quả trên nền tảng |
| Permissions | Phụ thuộc filesystem/backend/cloud credentials | Có workspace/project/team permissions |
| Approval/policy | Tự tổ chức trong CI hoặc quy trình ngoài | Có workflow approvals/policy theo cấu hình và gói dịch vụ |
| Execution | CLI chạy tại nơi người dùng gọi lệnh | Có remote, agent hoặc local execution mode |

### 4.4. Một HCP workspace không đồng nghĩa một CLI workspace

HCP Terraform workspace là đơn vị quản trị. CLI workspace là một khái niệm của Terraform CLI. Khi dùng remote backend/cloud integration, CLI có thể ánh xạ workspace context tới workspace trên HCP Terraform theo cấu hình backend hoặc `cloud` block.

Việc ánh xạ đó không làm hai khái niệm trở thành một. Quyền truy cập, run history và settings vẫn thuộc HCP workspace; CLI workspace vẫn là cách Terraform CLI chọn state context.

## 5. Cấu hình kết nối HCP Terraform

### 5.1. Dùng `cloud` block

Root module có thể khai báo organization và workspace cụ thể:

```hcl
terraform {
  cloud {
    organization = "acme-platform"

    workspaces {
      name = "orders-prod"
    }
  }
}
```

Trong mô hình này, cấu hình root module được liên kết với workspace `orders-prod` trong organization `acme-platform`.

### 5.2. Ánh xạ bằng workspace prefix

Khi muốn dùng cùng một root configuration với nhiều workspace HCP có chung prefix, có thể dùng dạng prefix:

```hcl
terraform {
  cloud {
    organization = "acme-platform"

    workspaces {
      prefix = "orders-"
    }
  }
}
```

CLI workspace context có thể được ánh xạ sang workspace HCP có tên bắt đầu bằng prefix theo quy tắc của cấu hình cloud integration. Cần xác minh tên workspace đích trước khi chạy; không suy đoán mapping từ tên môi trường.

### 5.3. Không trộn cấu hình backend và cloud block

`cloud` block là cách cấu hình HCP Terraform integration trong các phiên bản CLI hỗ trợ. `backend "remote"` là một cách cấu hình backend khác. Không khai báo đồng thời hai cấu hình backend cho cùng root module.

Khi chuyển từ local backend hoặc backend khác sang HCP Terraform, dùng quy trình `terraform init` và migration được hướng dẫn cho phiên bản CLI hiện hành. Backup state trước khi di chuyển.

### 5.4. HCP workspace được cấu hình trên nền tảng

Ngoài HCL, workspace còn có các thiết lập được quản lý trên UI/API như VCS repository, working directory, variables, execution mode và permissions. Cần xác định rõ thiết lập nào là source of truth trong Git và thiết lập nào do administrator quản lý trên nền tảng.

## 6. Các cách kích hoạt runs

### 6.1. VCS-driven workflow

Workspace được kết nối với repository. Khi có commit hoặc pull request phù hợp, HCP Terraform có thể tạo run để plan cấu hình tương ứng.

Quy trình thường gồm:

1. Developer mở pull request.
2. VCS gửi webhook đến HCP Terraform.
3. Workspace tạo speculative plan hoặc run theo cấu hình.
4. Team review plan và policy results.
5. Sau khi merge, workspace tạo run chính thức.
6. Apply diễn ra theo auto-apply hoặc approval.

VCS-driven workflow tạo liên kết giữa commit, plan và apply. Nó phù hợp khi Git là nơi quản lý thay đổi HCL chính.

### 6.2. CLI-driven workflow

Developer hoặc CI dùng Terraform CLI để khởi tạo run với workspace HCP được cấu hình:

```bash
terraform init
terraform plan
terraform apply
```

Với remote execution, CLI gửi cấu hình và yêu cầu run lên HCP Terraform; nền tảng thực hiện plan/apply theo execution mode. Cách gọi lệnh trông giống workflow local nhưng run logs, state và policy được quản lý tập trung.

### 6.3. API-driven workflow

Pipeline hoặc hệ thống tự động có thể gọi HCP Terraform API để tạo configuration version, upload cấu hình và khởi tạo run.

API-driven phù hợp khi cấu hình được tạo bởi hệ thống khác hoặc cần tích hợp với release orchestrator. Token API phải được bảo vệ, giới hạn scope và luân chuyển theo policy.

### 6.4. Chọn workflow

| Workflow | Nguồn kích hoạt | Phù hợp khi |
|---|---|---|
| VCS-driven | Commit, branch hoặc pull request | Git là source of truth của cấu hình |
| CLI-driven | Người dùng hoặc CI gọi Terraform CLI | Cần trải nghiệm CLI và HCP quản lý run/state |
| API-driven | Release system hoặc platform API | Cần tích hợp sâu vào hệ thống tự động |

Không nên để nhiều workflow cùng có quyền apply lên một workspace mà không có quy tắc ownership và concurrency rõ ràng.

## 7. Execution modes

HCP Terraform hỗ trợ các mô hình thực thi khác nhau. Tên và chi tiết có thể thay đổi theo sản phẩm/phiên bản, nhưng ba mô hình thường gặp là remote, agent và local.

### 7.1. Remote execution

Với remote execution, HCP Terraform chạy Terraform trong môi trường thực thi do nền tảng quản lý.

Ưu điểm:

- CLI và máy developer không cần giữ toàn bộ môi trường apply.
- Run logs, state và workflow tập trung.
- Dễ kết hợp policy, approval và run history.
- Có thể chuẩn hóa Terraform version và biến theo workspace.

Cần bảo đảm runner remote có network access đến API của provider và các dịch vụ phụ thuộc.

### 7.2. Agent execution

Agent execution dùng agent do tổ chức vận hành để chạy Terraform trong network riêng. Đây là lựa chọn khi runner cần truy cập private endpoints, private cloud APIs hoặc dịch vụ chỉ có thể truy cập từ mạng nội bộ.

Agent cần được cập nhật, giám sát và cấp quyền tối thiểu. Agent pool nên được gắn với workspace/project phù hợp; không dùng một agent identity toàn quyền cho mọi môi trường nếu không cần.

### 7.3. Local execution

Local execution chạy Terraform trên máy hoặc runner do người dùng/CI quản lý. HCP Terraform vẫn có thể quản lý state và workspace metadata, nhưng môi trường chạy, network, binary và credentials phụ thuộc runner local.

Local execution cần quy trình bảo vệ credentials và log tương tự CI truyền thống. Tránh cho developer laptop có quyền apply production nếu quy trình yêu cầu apply tập trung.

### 7.4. Chọn execution mode theo network và trust

| Yêu cầu | Mode thường cân nhắc |
|---|---|
| API public, muốn HCP quản lý runner | Remote |
| Cần truy cập private network từ môi trường tổ chức | Agent |
| Có runner CI đặc thù và muốn thực thi tại đó | Local |

Execution mode không tự quyết định cloud permissions. Provider identity và backend/state access vẫn phải được cấu hình riêng.

## 8. Workspace variables và variable sets

### 8.1. Terraform variables

Terraform variables là input khai báo trong HCL bằng `variable` block. Giá trị có thể được cấp tại workspace hoặc qua các cơ chế khác.

```hcl
variable "environment" {
  type        = string
  description = "Môi trường triển khai"
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}
```

Workspace có thể lưu giá trị Terraform variables để cung cấp cho runs của workspace đó.

### 8.2. Environment variables

Environment variables được đặt trong môi trường thực thi của Terraform. Chúng có thể dùng cho provider authentication, Terraform CLI behavior hoặc các công cụ được gọi trong run.

Ví dụ một provider có thể nhận credentials từ biến môi trường do workload identity hoặc secret integration cung cấp. Không commit credential vào HCL hoặc variable file.

### 8.3. Sensitive variables

Workspace variables có thể được đánh dấu sensitive để che giá trị trong giao diện và log theo khả năng nền tảng. Sensitive flag không phải cơ chế mã hóa thay thế backend security; cần bảo vệ quyền đọc, state, plan và output.

Không dùng workspace variable để chia sẻ secret giữa nhiều workspace nếu điều đó tạo quyền truy cập rộng hơn nhu cầu. Dùng secret manager hoặc dynamic credentials khi phù hợp.

### 8.4. Variable sets

Variable set cho phép tái sử dụng một nhóm Terraform variables hoặc environment variables trên nhiều workspace trong phạm vi được chỉ định.

Ví dụ một variable set có thể chứa region mặc định, naming prefix hoặc thông tin cấu hình chung không nhạy cảm. Variable set khác có thể chứa cấu hình credentials/dynamic identity theo chính sách tổ chức.

Variable set giúp tránh nhập lại cùng một giá trị ở nhiều workspace, nhưng cũng có thể mở rộng phạm vi ảnh hưởng khi cập nhật. Trước khi gắn set cho nhiều workspace, xác định owner, scope và cách xử lý biến trùng tên.

### 8.5. Quản lý precedence

Khi cùng một biến được đặt ở nhiều nơi, giá trị cuối cùng phụ thuộc quy tắc precedence của HCP Terraform và loại variable set/workspace variable được dùng. Không dựa vào giả định thứ tự nếu chưa kiểm tra tài liệu phiên bản hiện hành.

Giữ một nguồn chuẩn cho mỗi biến quan trọng. Tránh khai báo cùng một secret ở organization, project, workspace và CI environment nếu không có lý do rõ ràng.

### 8.6. Biến dùng chung và biến riêng

| Loại dữ liệu | Nơi phù hợp |
|---|---|
| Region hoặc naming convention dùng chung | Variable set có scope phù hợp |
| Instance size riêng của ứng dụng | Workspace variable hoặc tfvars |
| Environment name | Workspace variable hoặc input từ pipeline |
| Secret ngắn hạn | Dynamic credentials/workload identity |
| Secret tĩnh bắt buộc | Secret integration hoặc sensitive variable được bảo vệ |

## 9. Permissions và RBAC

### 9.1. Quyền cần được thiết kế theo vai trò

Không phải mọi người cần truy cập workspace đều cần quyền apply. Tách vai trò:

- Người xem: đọc workspace metadata, run history hoặc output được phép.
- Người tạo plan: khởi tạo và xem plan, không nhất thiết có quyền apply.
- Người apply: có quyền phê duyệt/thực hiện thay đổi theo workflow.
- Workspace administrator: quản lý variables, settings và permissions.
- Organization/project administrator: quản lý cấu trúc và quyền ở phạm vi rộng hơn.

Tên permission cụ thể phụ thuộc loại token, team access và tính năng/gói dịch vụ. Thiết kế theo hành động cần thiết thay vì cấp quyền rộng theo chức danh.

### 9.2. Team access

Teams có thể được cấp quyền vào organization, project hoặc workspace theo mô hình quản trị. Ưu tiên gán quyền qua team thay vì thêm user riêng lẻ nếu tổ chức đã quản lý membership tập trung.

Review định kỳ thành viên team, quyền workspace và token tồn tại lâu. Khi một người chuyển nhóm hoặc rời tổ chức, quyền cần được thu hồi đồng bộ.

### 9.3. Tách quyền dev và prod

Ví dụ:

| Team | Workspace dev | Workspace prod |
|---|---|---|
| Application developers | Plan và quản lý dev theo policy | Read/plan giới hạn hoặc không có quyền |
| Production operators | Read/plan | Apply theo approval |
| Platform administrators | Admin theo phạm vi platform | Admin có kiểm soát |
| Security auditors | Read-only/audit | Read-only/audit |

Production cần protected workflow, approval và provider identity riêng. Đặt tên workspace `prod` không tự bảo đảm các quyền này.

### 9.4. API tokens

User, team và organization tokens có phạm vi và vòng đời khác nhau. Dùng loại token phù hợp với automation, giới hạn quyền, đặt expiration/rotation và lưu trong secret store.

Không đặt token trong repository, command line history hoặc log. Ưu tiên workload identity hoặc cơ chế xác thực không cần token dài hạn nếu môi trường hỗ trợ.

## 10. State, state versions và locking trong HCP Terraform

### 10.1. State versions

HCP Terraform lưu lịch sử state versions cho workspace. Lịch sử giúp theo dõi thay đổi và hỗ trợ recovery theo khả năng nền tảng.

State version có thể chứa secret và topology nội bộ. Quyền xem state version cần được giới hạn tương tự quyền đọc backend state.

### 10.2. State locking và run queue

Workspace điều phối runs để tránh nhiều thao tác đồng thời gây ghi state xung đột. Runs có thể chờ trong queue hoặc bị hủy theo trạng thái/thiết lập workflow.

Locking không thay thế phân quyền. Người không có quyền apply vẫn không nên có quyền thay đổi state; người có quyền đọc state vẫn cần được kiểm soát riêng.

### 10.3. Workspace locking

Workspace có thể được khóa để ngăn các run mới trong thời gian bảo trì hoặc migration. Workspace lock là cơ chế vận hành ở cấp workspace, khác với state lock bên trong backend.

Trước khi khóa, thông báo cho team và xác định run đang hoạt động. Khi mở khóa, kiểm tra trạng thái state và run queue để tránh kích hoạt một loạt thay đổi chưa review.

### 10.4. Khôi phục state

Khi cần phục hồi, xác định đúng workspace và state version, đánh giá các apply xảy ra sau version đó và phối hợp owner. Không khôi phục snapshot cũ một cách máy móc nếu remote infrastructure đã thay đổi kể từ thời điểm backup.

State recovery cần audit trail và approval theo policy của tổ chức.

## 11. Run lifecycle và approvals

### 11.1. Run là một lần đánh giá cấu hình

Một run thường đi qua các giai đoạn như:

1. Nhận cấu hình/commit và input variables.
2. Khởi tạo môi trường Terraform và provider plugins.
3. Refresh state và tạo plan.
4. Chạy policy checks hoặc cost estimation nếu được cấu hình.
5. Chờ review/approval nếu workflow yêu cầu.
6. Apply plan.
7. Ghi state version và kết quả run.

Chi tiết stage phụ thuộc execution mode, workspace settings và tính năng được bật.

### 11.2. Speculative plan

Speculative plan thường dùng để xem tác động của thay đổi trước khi merge hoặc apply. Nó giúp reviewer đánh giá resource changes mà không thực hiện apply.

Plan có thể chứa sensitive data; không chia sẻ log hoặc plan artifact ra ngoài nhóm có quyền.

### 11.3. Auto-apply

Auto-apply cho phép workspace apply sau khi plan và các kiểm tra liên quan đạt điều kiện theo cấu hình. Chỉ bật cho workspace có rủi ro phù hợp, policy và quyền rõ ràng.

Production thường cần approval riêng để người chịu trách nhiệm xem plan, policy results và tác động trước apply.

### 11.4. Policy checks

Organization có thể áp dụng policy để kiểm tra plan, ví dụ region được phép, encryption, public exposure hoặc loại instance. Policy enforcement có thể advisory hoặc mandatory tùy nền tảng/cấu hình.

Không coi policy check là thay thế mọi validation trong module. Variable validation và pre/postconditions vẫn cần cho contract của module; policy tập trung cho yêu cầu xuyên nhiều workspace.

## 12. Run triggers và phụ thuộc giữa workspace

### 12.1. Run trigger

Run trigger có thể khởi tạo run ở workspace consumer sau khi workspace producer có thay đổi được áp dụng, theo cấu hình và khả năng nền tảng.

Ví dụ `network-prod` apply xong có thể kích hoạt plan ở `orders-prod` để đánh giá thay đổi network output.

### 12.2. Run trigger không phải transaction liên workspace

Run trigger không biến nhiều workspace thành một state hoặc một transaction atomic. Producer có thể đã apply trong khi consumer plan thất bại; mỗi workspace vẫn có state và run lifecycle riêng.

Pipeline cần xử lý thứ tự, retry, approval và compatibility của outputs. Không giả định trigger bảo đảm toàn bộ hệ thống triển khai thành công cùng lúc.

### 12.3. Remote state và output sharing

Consumer có thể dùng `terraform_remote_state` để đọc root outputs của producer, nếu backend permissions cho phép. Nhưng quyền đọc state có thể rộng hơn output cần thiết.

Khi cần chia sẻ vài giá trị không nhạy cảm, cân nhắc Parameter Store, DNS, service registry hoặc API contract có quyền đọc hẹp. Không truyền secret value qua state outputs.

### 12.4. Tránh dependency vòng

Không thiết kế workspace A cần output mới của B trong khi B cần output mới của A để apply. Chia contract theo một hướng, tạo bootstrap layer hoặc dùng một registry độc lập để tránh vòng phụ thuộc.

## 13. Chọn mô hình workspace cho nhiều môi trường

### 13.1. Một HCP workspace cho mỗi môi trường

Mô hình thường dễ kiểm soát khi mỗi môi trường cần:

- State riêng.
- Variables hoặc credentials riêng.
- Team permissions và approval khác nhau.
- Run history và audit độc lập.
- Vòng đời hoặc lịch triển khai khác nhau.

Ví dụ `orders-dev`, `orders-staging`, `orders-prod` có thể dùng cùng source repository nhưng mỗi workspace có variables, identity và state riêng.

### 13.2. Một workspace với CLI workspaces

CLI workspaces có thể phù hợp khi nhiều bản sao dùng chung root configuration, cùng mô hình quyền và cùng quy trình vận hành; khác biệt chủ yếu là state và input values.

Nếu môi trường cần RBAC, approval, VCS settings hoặc provider identity độc lập, chỉ tách CLI workspace có thể chưa đủ.

### 13.3. Tách root module và workspace

Có thể dùng root module riêng cho network, identity, database và application, mỗi root module được quản lý bởi HCP workspace riêng. Các module reusable vẫn có thể được chia sẻ qua registry hoặc repository.

Thiết kế này tạo ranh giới ownership rõ hơn nhưng tăng số workspace, pipeline và contract cần quản lý. Chỉ tách khi lifecycle, quyền hoặc blast radius thực sự khác.

### 13.4. Ma trận lựa chọn

| Tiêu chí | CLI workspaces | HCP workspaces riêng |
|---|---|---|
| Cùng HCL và cùng quyền | Phù hợp | Có thể dùng nhưng nhiều quản trị hơn |
| Credentials khác nhau | Cần tự cấu hình và bảo vệ | Có thể cấu hình theo workspace |
| Approval khác nhau | Tự tổ chức ngoài CLI workspace | Có thể cấu hình workflow riêng |
| Run history riêng trên nền tảng | Không tự có | Có |
| VCS integration riêng | Không tự có | Có |
| Team permissions khác nhau | Không tự có | Có |
| State riêng | Có | Có |

## 14. Quy trình tạo và vận hành workspace

### Bước 1: xác định owner và phạm vi

Xác định workspace quản lý resource nào, nhóm nào chịu trách nhiệm, environment nào và provider identity nào sẽ được dùng.

### Bước 2: chọn project và naming

Đặt workspace vào project phù hợp. Dùng tên thể hiện domain, environment hoặc service để dễ tìm kiếm và audit.

Ví dụ:

```text
network-prod
orders-dev
orders-staging
orders-prod
```

### Bước 3: cấu hình source

Chọn VCS repository và working directory, hoặc chọn CLI/API workflow. Kiểm tra đúng root module và nhánh/commit được phép.

### Bước 4: cấu hình Terraform version và execution mode

Pin Terraform CLI version phù hợp với module. Chọn remote, agent hoặc local mode theo network access và trust requirements.

### Bước 5: cấu hình variables và credentials

Đặt Terraform variables, environment variables và variable sets. Đưa secret vào secret integration hoặc dynamic credential mechanism; tránh lưu secret trong file `.tf` hoặc repo.

### Bước 6: cấu hình permissions và approval

Chỉ cấp plan/apply/admin permissions cho team cần thiết. Production nên có approval và identity riêng.

### Bước 7: chạy plan và review

Kiểm tra workspace name, source commit, working directory, variables, provider account và plan actions. Không apply khi chưa xác nhận đúng state và identity.

### Bước 8: apply và theo dõi

Apply theo workflow, theo dõi logs, state version và kết quả. Sau apply, xác nhận outputs/contract cần thiết cho consumer.

### Bước 9: quản lý lifecycle

Khi ngừng môi trường, xác định resource ownership và destroy policy. Workspace deletion không nên được hiểu là tự động xóa hạ tầng; cần kiểm tra quy trình destroy/state retention theo cấu hình và chính sách.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Run không khởi tạo | Sai VCS connection, token hoặc configuration version | Kiểm tra source integration và quyền repository |
| Workspace dùng sai cấu hình | Working directory hoặc branch sai | Xác minh workspace settings và commit |
| Plan dùng giá trị biến ngoài dự kiến | Variable trùng tên hoặc variable set scope | Kiểm tra nguồn biến và precedence |
| Provider authentication thất bại | Credential/role không có trong execution environment | Kiểm tra identity, trust và permission policy |
| Agent không kết nối | Agent pool/network hoặc token | Kiểm tra agent health và network access |
| Run chờ lâu | Queue, lock, approval hoặc concurrency | Kiểm tra run đang hoạt động và workspace state |
| Consumer không thấy output mới | Producer chưa apply hoặc contract chưa được publish | Kiểm tra state version, output và run trigger |
| CLI chọn nhầm workspace | Mapping name/prefix hoặc CLI context sai | Kiểm tra cloud/backend config và workspace name |
| Không có quyền apply | Team/token chỉ có quyền plan/read | Kiểm tra project/workspace permissions và approval |

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm HCP workspace với CLI workspace | Thiết kế sai ranh giới state và permissions | Xác định workspace platform và CLI state context riêng |
| Dùng CLI workspace làm RBAC boundary | Người có quyền backend/provider vẫn có thể tác động môi trường khác | Dùng HCP permissions, backend policy và identity riêng |
| Dùng chung workspace cho nhiều owner độc lập | Run queue và state ownership xung đột | Tách workspace theo ownership/lifecycle |
| Tạo workspace riêng cho mọi resource nhỏ | Quá nhiều state và dependency liên workspace | Nhóm theo domain và lifecycle |
| Cấp admin token cho mọi CI job | Mở rộng quyền vượt nhu cầu | Tách plan/apply identities và token scopes |
| Lưu secret trong output | Secret lan sang state/consumer | Công bố secret reference và dùng secret manager |
| Auto-apply production không review | Thay đổi rủi ro cao có thể triển khai ngay | Protected workflow và approval |
| Dùng run trigger như transaction | Consumer có thể thất bại sau khi producer đã apply | Thiết kế retry, compatibility và rollback |
| Không pin Terraform version | Plan/apply behavior có thể khác nhau | Pin version và nâng cấp có kiểm soát |

## 17. Checklist review workspace

- [ ] Workspace có owner, purpose và project rõ ràng.
- [ ] Workspace quản lý đúng root module và working directory.
- [ ] VCS/CLI/API workflow được chọn có chủ đích.
- [ ] Terraform CLI version và provider lock file được quản lý.
- [ ] Execution mode phù hợp với network và trust boundary.
- [ ] Agent pool chỉ có quyền cần thiết nếu dùng agent execution.
- [ ] Workspace variables và variable sets có scope/owner rõ.
- [ ] Secret không nằm trong repository hoặc root outputs.
- [ ] Team permissions tách plan, apply và administration.
- [ ] Production có provider identity và approval riêng.
- [ ] State versions, locking và recovery được hiểu rõ.
- [ ] Run queue và concurrency được theo dõi.
- [ ] Run triggers không bị hiểu nhầm là transaction liên workspace.
- [ ] Consumer chỉ nhận output cần thiết qua contract phù hợp.
- [ ] Workspace naming phản ánh domain/environment.
- [ ] Quy trình decommission và state retention được tài liệu hóa.

## 18. Câu hỏi tự đánh giá

1. HCP Terraform workspace quản lý những thành phần nào ngoài state?
2. CLI workspace khác HCP workspace ở mục đích và khả năng quản trị nào?
3. Organization, project và workspace có quan hệ phân cấp ra sao?
4. Một HCP workspace có thể dùng cùng repository với workspace khác không?
5. VCS-driven, CLI-driven và API-driven workflow khác nhau thế nào?
6. Khi nào nên dùng remote, agent hoặc local execution mode?
7. Variable set giải quyết vấn đề gì và có rủi ro precedence nào?
8. Vì sao workspace name không tự tạo cloud account hoặc security boundary?
9. Run queue, state locking và workspace locking khác nhau thế nào?
10. Run trigger có tạo transaction atomic giữa hai workspace không?
11. Khi nào CLI workspaces đủ dùng và khi nào nên tạo HCP workspaces riêng?
12. Cần kiểm tra gì trước khi apply một run production?

Người học sẵn sàng thiết kế workspace trên HCP Terraform khi có thể phân biệt state context của CLI với đơn vị quản trị trên nền tảng, tổ chức workspace theo ownership và lifecycle, cấp variables/permissions đúng phạm vi và điều phối runs giữa các workspace mà không giả định chúng chia sẻ một state hoặc một transaction.
