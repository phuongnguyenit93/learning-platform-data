# Quản lý state từ xa và lựa chọn nơi thực thi Terraform

Khi nhiều người và pipeline cùng quản lý hạ tầng, state cần được lưu ở nơi có kiểm soát truy cập, versioning và locking; quá trình plan/apply cũng cần chạy trong môi trường có credential và network phù hợp. HCP Terraform và Terraform Enterprise cung cấp một control plane tập trung để quản lý workspace, state, run, quyền truy cập và quy trình triển khai. Người vận hành có thể chọn chạy Terraform trên nền tảng từ xa, trên máy/runner của mình hoặc qua agent nằm trong mạng riêng.

Hai quyết định cần được tách rõ: **state được lưu ở đâu** và **Terraform được thực thi ở đâu**. Dùng remote state không bắt buộc phải dùng remote execution. Một workspace có thể lưu state trên HCP Terraform nhưng chạy Terraform CLI ở máy local hoặc CI runner. Ngược lại, remote execution có thể chạy trên HCP Terraform-managed worker hoặc agent do tổ chức vận hành, trong khi state vẫn thuộc workspace tập trung.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài thuộc chương **HCP Terraform và Enterprise**, tập trung vào cách tổ chức workspace, quản lý state từ xa, locking và state versions, chọn remote/local/agent execution, cấu hình CLI và VCS workflow, phân quyền, migration và vận hành an toàn.

## 1. Phân biệt remote state và execution mode

Terraform có hai phần độc lập:

- **State location:** nơi lưu state snapshot và quản lý lịch sử, locking, quyền truy cập.
- **Execution location:** nơi chạy Terraform CLI, tải provider/module, gọi API của cloud và tạo plan/apply.

HCP Terraform có thể đảm nhiệm cả hai, nhưng không bắt buộc. Việc chọn một nơi lưu state không tự quyết định nơi chạy lệnh Terraform.

| Mô hình | State được lưu ở đâu? | Terraform chạy ở đâu? | Trường hợp thường dùng |
|---|---|---|---|
| Local state + local execution | File state trên máy/runner | Máy local hoặc CI runner | Lab cá nhân, thử nghiệm nhỏ |
| HCP/TFE remote state + remote execution | Workspace trên HCP Terraform/TFE | Worker do nền tảng quản lý | Team muốn tập trung run, state và governance |
| HCP/TFE remote state + local execution | Workspace trên HCP Terraform/TFE | Máy local hoặc CI runner | Cần giữ state tập trung nhưng muốn kiểm soát runner |
| HCP/TFE remote state + agent execution | Workspace trên HCP Terraform/TFE | Agent do tổ chức vận hành | Resource nằm trong private network hoặc cần egress riêng |

Remote state giúp các thành viên dùng chung một nguồn state có kiểm soát. Execution mode quyết định máy nào cần có Terraform CLI, provider binaries, credential và kết nối tới API đích.

### 1.1. HCP Terraform và Terraform Enterprise

**HCP Terraform** là dịch vụ Terraform do HashiCorp vận hành trên nền tảng SaaS. Tổ chức sử dụng control plane được quản lý, tạo organization/project/workspace, cấu hình VCS, biến, quyền và run.

**Terraform Enterprise (TFE)** là phiên bản self-managed dành cho tổ chức triển khai và vận hành nền tảng trong hạ tầng của mình. Tổ chức chịu trách nhiệm nhiều hơn về triển khai, nâng cấp, backup, availability, network và vận hành hệ thống.

Hai sản phẩm chia sẻ nhiều khái niệm về workspace, remote state và run workflow, nhưng tính năng cụ thể, giới hạn và cách tích hợp có thể khác theo phiên bản và gói dịch vụ. Khi thiết kế, kiểm tra tài liệu và entitlement của đúng môi trường HCP Terraform hoặc TFE đang sử dụng.

### 1.2. Control plane và execution environment

Control plane quản lý organization, project, workspace, run queue, policy, quyền và metadata. Execution environment là nơi Terraform CLI thực sự chạy và gọi provider.

Tách hai khái niệm giúp xác định đúng ranh giới mạng và bảo mật:

- Control plane cần được truy cập để tạo run, tải cấu hình và gửi kết quả.
- Execution environment cần truy cập registry/provider source, module source, backend và API của cloud.
- Với agent mode, agent thường khởi tạo kết nối outbound tới control plane; không mặc định mở inbound từ HCP Terraform vào mạng nội bộ.
- Credential phải được cấp cho execution environment theo cơ chế phù hợp và giới hạn theo workspace/run.

## 2. Workspace là ranh giới quản lý state

Trong HCP Terraform và TFE, workspace là đơn vị trung tâm cho một cấu hình Terraform được thực thi. Workspace giữ state hiện tại và lịch sử state, run history, variables, settings và quyền liên quan.

Một workspace thường đại diện cho một stack và một lifecycle quản lý. Ví dụ:

- Network production.
- Network staging.
- Database production.
- Cluster development.
- Một ứng dụng trong một môi trường.

Không nên tạo workspace cho mọi branch tạm thời nếu không có quy trình dọn dẹp và cách ly rõ ràng. Cũng không nên gộp các stack có vòng đời, quyền hoặc nhịp triển khai khác nhau vào cùng một state chỉ để giảm số workspace.

### 2.1. Workspace và project

Project giúp nhóm workspace theo ứng dụng, nhóm sở hữu hoặc môi trường. Workspace vẫn là ranh giới state và run cụ thể.

Một cách tổ chức có thể là:

```text
Organization: acme-platform
├── Project: shared-network
│   ├── Workspace: network-dev
│   ├── Workspace: network-staging
│   └── Workspace: network-prod
└── Project: payments
    ├── Workspace: payments-dev
    ├── Workspace: payments-staging
    └── Workspace: payments-prod
```

Cấu trúc thực tế cần phản ánh quyền sở hữu và ranh giới thay đổi. Nếu hai stack cần triển khai độc lập, state riêng giúp giảm xung đột và giới hạn tác động của một run.

### 2.2. Một workspace tương ứng một state lifecycle

Workspace không chỉ là một thư mục mã nguồn. Nó chứa state và lịch sử run của stack. Khi chọn workspace, cần xác nhận:

- Workspace thuộc organization và project nào.
- Workspace được gắn với repository, branch hoặc working directory nào.
- State có đúng stack và môi trường không.
- Ai có quyền plan, apply, đọc state và thay đổi variables.
- Workspace dùng execution mode nào.
- Workspace có đang tham gia run queue hoặc run đang chờ approval không.

Tên workspace dễ hiểu giúp người vận hành nhận biết môi trường, nhưng tên không phải cơ chế bảo mật. Quyền truy cập cần được cấu hình bằng team/project/workspace permissions.

## 3. Cấu hình HCP Terraform trong Terraform CLI

Với cấu hình mới, có thể dùng khối `cloud` trong khối `terraform` để kết nối CLI với HCP Terraform hoặc TFE.

Ví dụ cấu hình workspace cụ thể:

```hcl
terraform {
  required_version = ">= 1.1.0"

  cloud {
    organization = "acme-platform"

    workspaces {
      name = "network-prod"
    }
  }
}
```

Khi chạy `terraform init`, Terraform xác định organization và workspace được cấu hình. Credential đăng nhập được cung cấp theo cơ chế CLI credentials hoặc quy trình xác thực của nền tảng.

Khối `cloud` và khối `backend` không được khai báo đồng thời trong cùng cấu hình root module. Với repository cũ đang dùng remote backend, cần đọc cấu hình hiện có và lập kế hoạch chuyển đổi trước khi thay block.

### 3.1. Ánh xạ workspace bằng tags

Khi một root configuration phục vụ nhiều workspace có cùng pattern, có thể dùng tags thay vì chỉ định một tên workspace duy nhất, nếu mô hình workspace của tổ chức hỗ trợ.

Ví dụ:

```hcl
terraform {
  cloud {
    organization = "acme-platform"

    workspaces {
      tags = ["network", "production"]
    }
  }
}
```

Workspace matching phải được thiết kế sao cho chỉ chọn đúng workspace mong muốn. Không dùng tags chung chung có thể khớp nhiều workspace ngoài dự kiến. Kiểm tra lựa chọn workspace trước khi plan/apply.

### 3.2. Remote backend block trong cấu hình cũ

Một số cấu hình dùng remote backend:

```hcl
terraform {
  backend "remote" {
    organization = "acme-platform"

    workspaces {
      name = "network-prod"
    }
  }
}
```

Remote backend là cách tích hợp lịch sử với Terraform Cloud/HCP Terraform. Với cấu hình mới, khối cloud thường là lựa chọn trực tiếp hơn. Khi duy trì hệ thống cũ, không đổi backend chỉ vì cú pháp khác; hãy cân nhắc phiên bản CLI, workflow hiện tại và hướng dẫn migration.

### 3.3. Xác thực CLI

Terraform CLI cần xác thực để truy cập organization/workspace. Người dùng có thể đăng nhập tương tác bằng CLI theo hướng dẫn của nền tảng; CI nên sử dụng token hoặc dynamic credentials phù hợp.

Không commit token vào repository, HCL hoặc file variables. Giới hạn quyền token theo nhu cầu, lưu trong secret store của CI nếu cần, và ưu tiên workload identity/OIDC khi nền tảng hỗ trợ.

## 4. Quản lý state từ xa, locking và state versions

State ánh xạ resource address trong cấu hình với remote object và lưu các thuộc tính mà provider đã quan sát. Nếu nhiều người cùng thay đổi một state mà không có locking, một lần ghi có thể ghi đè kết quả của lần khác.

HCP Terraform và TFE lưu state tập trung theo workspace và quản lý lịch sử state versions. Nền tảng cũng điều phối run để giảm nguy cơ nhiều thao tác thay đổi cùng workspace đồng thời.

### 4.1. State locking và run queue

Locking ngăn nhiều tiến trình Terraform đồng thời ghi vào cùng state khi backend hỗ trợ. Run queue của workspace điều phối các run được gửi tới nền tảng.

Cần phân biệt:

- **State lock:** bảo vệ thao tác state trong một khoảng thời gian.
- **Run queue:** sắp xếp thứ tự run trên workspace.
- **CI concurrency:** giới hạn số job pipeline chạy đồng thời.
- **Cloud API control:** quyền và cơ chế đồng bộ của chính nền tảng cloud.

State lock không ngăn người dùng sửa resource trực tiếp trên cloud console hoặc controller bên ngoài Terraform. CI concurrency cũng không thay thế backend locking. Nên dùng các lớp phù hợp cho từng phạm vi.

### 4.2. State versions và khả năng truy nguyên

State version giúp xem lịch sử state sau các lần apply hoặc thao tác được nền tảng ghi nhận. Nó hỗ trợ điều tra khi cần xác định state đã thay đổi lúc nào và run nào tạo ra phiên bản đó.

Quy trình vận hành nên:

- Xác định ai có quyền xem và tải state.
- Giữ state version history theo retention phù hợp.
- Ghi nhận run ID, commit, workspace và người khởi chạy.
- Bảo vệ state download và backup như dữ liệu nhạy cảm.
- Kiểm tra state version trước khi thực hiện thao tác phục hồi.
- Không sửa state trực tiếp nếu chưa có kế hoạch và review.

State version không thay thế backup và recovery plan của toàn bộ nền tảng, đặc biệt với Terraform Enterprise self-managed.

### 4.3. State chứa dữ liệu nhạy cảm

State có thể chứa password, token hoặc giá trị provider đọc được, ngay cả khi HCL đánh dấu biến là `sensitive`. Vì vậy:

- Hạn chế quyền đọc state ở cấp organization/project/workspace.
- Không chia sẻ state file qua chat, ticket hoặc repository.
- Không coi sensitive là mã hóa hoặc cơ chế loại bỏ dữ liệu khỏi state.
- Bật encryption, TLS và backup theo khả năng nền tảng.
- Xem xét output và data source có thể làm lộ dữ liệu.
- Dùng secret manager và runtime identity để tránh đưa secret value qua Terraform khi có thể.

## 5. Chọn nơi thực thi Terraform

HCP Terraform và TFE hỗ trợ các mô hình execution khác nhau. Lựa chọn cần xét network, quyền, dependency, kiểm soát runner và nhu cầu vận hành.

### 5.1. Remote execution

Trong remote execution, Terraform CLI chạy trên worker do HCP Terraform/TFE cung cấp. Người dùng hoặc CI gửi run tới workspace; nền tảng chuẩn bị cấu hình, provider, biến và thực thi plan/apply.

Phù hợp khi:

- Runner không cần truy cập trực tiếp mạng private của tổ chức.
- Muốn tập trung run history, logs, approval và state.
- Có thể dùng dynamic credentials hoặc variables được quản lý trên nền tảng.
- Provider và module source có thể được tải từ registry hoặc nguồn được phép truy cập.
- Tổ chức muốn giảm vận hành runner riêng.

Điểm cần kiểm tra:

- Worker có thể truy cập API endpoint của cloud hay không.
- Provider/module source có thể tải được hay cần private registry/mirror.
- Credential có được cấp đúng workspace và thời hạn không.
- Provider version và Terraform CLI version được pin phù hợp.
- Chính sách outbound network có đáp ứng yêu cầu không.

### 5.2. Local execution với remote state

Trong local execution, Terraform CLI chạy trên máy developer hoặc CI runner, nhưng state vẫn được lưu trên HCP Terraform/TFE.

Mô hình này phù hợp khi:

- Tổ chức đã có CI runner được quản lý.
- Runner cần dùng toolchain hoặc network đặc thù.
- Muốn kiểm soát hệ điều hành, binaries hoặc bước pre/post processing.
- Chưa thể chuyển toàn bộ thực thi sang remote worker.

Local execution có nghĩa execution environment chịu trách nhiệm về Terraform CLI, provider cache, module download, credential và network. Cần đảm bảo runner dùng đúng workspace và không tạo local state ngoài dự kiến.

Remote state vẫn tập trung, nhưng người có quyền truy cập runner có thể có khả năng thao tác với state hoặc artifact tùy credential. Hãy bảo vệ runner và log như một phần của trust boundary.

### 5.3. Agent execution

Agent execution chạy Terraform trên agent do tổ chức vận hành, được liên kết với agent pool. Agent thường nằm trong private network và kết nối outbound tới HCP Terraform/TFE để nhận công việc và gửi kết quả.

Phù hợp khi:

- Resource nằm trong private subnet hoặc private endpoint.
- API đích không thể truy cập từ worker SaaS.
- Cần truy cập private module/provider mirror.
- Cần egress IP hoặc network route được kiểm soát.
- Có yêu cầu kết nối tới hệ thống nội bộ.

Cần vận hành agent như một execution runner có quyền cao:

- Chạy agent trong môi trường cô lập.
- Cập nhật agent và hệ điều hành.
- Giới hạn outbound network.
- Không chạy workload không tin cậy trên cùng host.
- Cấp credential ngắn hạn theo job/workspace.
- Bảo vệ agent token và không chia sẻ giữa môi trường.
- Theo dõi agent health, capacity và job logs.
- Tránh lưu secret hoặc state lâu dài trên filesystem agent.

Agent pool là tài nguyên dùng chung cần được quản trị. Chỉ gắn workspace vào pool phù hợp và giới hạn ai có quyền thay đổi cấu hình pool.

## 6. So sánh remote, local và agent execution

| Tiêu chí | Remote | Local | Agent |
|---|---|---|---|
| Nơi chạy Terraform | Worker do HCP/TFE quản lý | Máy local hoặc CI runner | Agent do tổ chức quản lý |
| State | Workspace remote | Workspace remote | Workspace remote |
| Truy cập private network | Cần cấu hình kết nối phù hợp; worker SaaS không tự vào mạng riêng | Runner phải có route | Agent đặt trong mạng có route |
| Vận hành runner | Nền tảng quản lý | Tổ chức quản lý runner | Tổ chức quản lý agent |
| Toolchain | Theo môi trường execution của nền tảng | Kiểm soát trực tiếp | Kiểm soát trên agent |
| Credential | Dynamic credentials/variables của run | Credential của runner | Credential cấp cho agent/run |
| Trường hợp phù hợp | Hạ tầng có endpoint truy cập được từ worker | CI runner hiện hữu hoặc toolchain đặc thù | Private API, private network hoặc egress riêng |

Không có một execution mode tốt nhất cho mọi workspace. Một tổ chức có thể dùng remote execution cho stack cloud công khai, agent execution cho stack nội bộ và local execution cho một số workflow chuyên biệt.

## 7. VCS-driven và CLI-driven workflow

HCP Terraform/TFE có thể nhận cấu hình từ VCS hoặc từ Terraform CLI/API.

### 7.1. VCS-driven workflow

Workspace kết nối với repository và branch. Khi có commit hoặc pull request, nền tảng có thể khởi tạo run theo cấu hình VCS.

Một luồng phổ biến:

1. Developer mở pull request.
2. HCP Terraform/TFE tạo speculative plan để review.
3. Reviewer xem plan và kết quả policy.
4. Pull request được merge theo quy trình.
5. Workspace tạo run chính thức.
6. Apply được thực hiện sau khi các điều kiện approval phù hợp được đáp ứng.

VCS-driven workflow giúp liên kết thay đổi hạ tầng với commit và pull request. Cần bảo vệ branch, review quyền thay đổi workspace settings và hạn chế ai có thể kích hoạt apply.

### 7.2. CLI-driven workflow

Trong CLI-driven workflow, người dùng hoặc pipeline chạy Terraform CLI để gửi cấu hình/run tới workspace.

Mô hình này phù hợp với repository có pipeline riêng hoặc khi cần tích hợp công cụ orchestration. Cần gắn run với commit, workspace và artifact đúng; tránh chạy từ working tree không sạch hoặc nguồn không được review.

### 7.3. Speculative plan và apply run

Speculative plan thường phục vụ review và không phải lệnh apply. Apply run là lần thực thi có thể thay đổi hạ tầng theo chính sách workspace.

Không dùng kết quả speculative plan như một cam kết rằng apply sau đó sẽ có cùng nội dung. State hoặc remote infrastructure có thể thay đổi trong thời gian chờ. Hãy để nền tảng tạo plan chính thức và yêu cầu review lại nếu hành động khác đáng kể.

## 8. Variables, variable sets và dynamic credentials

Workspace có thể chứa Terraform variables và environment variables. Variable set giúp chia sẻ cấu hình cho nhiều workspace, chẳng hạn region, naming convention hoặc credential configuration phù hợp.

### 8.1. Phân biệt Terraform variables và environment variables

- Terraform variables cung cấp input cho HCL, ví dụ CIDR, instance size hoặc feature flag.
- Environment variables ảnh hưởng tới Terraform CLI, provider SDK hoặc quy trình thực thi, ví dụ biến cấu hình xác thực được provider hỗ trợ.
- Sensitive variables được nền tảng che trong một số giao diện, nhưng giá trị vẫn có thể được ghi vào state hoặc plan nếu được truyền vào resource argument lưu trữ.

Không đưa secret vào variable set rộng cho toàn organization nếu chỉ một workspace cần nó. Hạn chế ai có quyền đọc, sửa hoặc gán variable set.

### 8.2. Dynamic provider credentials

Nếu nền tảng và provider hỗ trợ dynamic credentials, có thể cấp credential tạm thời cho run thay vì lưu access key dài hạn.

Thiết kế cần:

- Liên kết đúng workspace/project với identity role.
- Giới hạn audience, subject và trust claims.
- Cấp quyền plan và apply theo nhu cầu.
- Giới hạn thời gian sống credential.
- Không in token trong run log.
- Thu hồi quyền khi workspace hoặc role không còn dùng.

Dynamic credentials giúp giảm số secret tĩnh cần lưu, nhưng trust policy và IAM permissions vẫn phải được thiết kế chặt chẽ.

## 9. RBAC và quản lý quyền truy cập

HCP Terraform/TFE cung cấp các cấp quyền ở organization, project và workspace. Tổ chức nên cấp quyền theo trách nhiệm thay vì thêm mọi người vào nhóm có quyền quản trị.

Ví dụ phân vai:

| Vai trò | Trách nhiệm |
|---|---|
| Organization admin | Quản lý organization, authentication và cấu hình cấp cao |
| Project admin | Quản lý workspace và quyền trong project |
| Workspace admin | Quản lý cấu hình, variables, execution mode và quyền workspace |
| Operator | Khởi chạy/review run và apply theo quyền được cấp |
| Reviewer | Đọc plan, policy result và run output theo phạm vi |
| Read-only user | Theo dõi trạng thái, run và output được phép |

Tên và mức quyền cụ thể có thể khác theo phiên bản/gói dịch vụ. Dùng team permissions và project/workspace scope để giới hạn quyền; kiểm tra ai có quyền đọc state, sửa variable, thay VCS connection hoặc đổi execution mode.

### 9.1. API token và service identity

Token người dùng, team hoặc workspace có phạm vi khác nhau tùy loại token và nền tảng. Dùng token phù hợp với automation, giới hạn scope, lưu trong secret store và rotation theo chính sách.

Không dùng token cá nhân của quản trị viên cho CI lâu dài nếu có cơ chế team/workspace token hoặc OIDC phù hợp. Khi nhân sự rời nhóm hoặc pipeline thay đổi, phải thu hồi token không còn cần thiết.

## 10. Chia sẻ dữ liệu giữa các workspace

Một stack có thể cần output từ workspace khác, ví dụ module compute cần subnet IDs do workspace network quản lý.

Có thể sử dụng data source `terraform_remote_state` khi backend và quyền truy cập cho phép. Tuy nhiên, cần hiểu rủi ro bảo mật: người dùng hoặc danh tính có thể đọc remote state để lấy output thường cũng cần quyền truy cập state snapshot, trong đó có thể chứa nhiều thuộc tính nhạy cảm hơn các output được công bố.

Ví dụ:

```hcl
data "terraform_remote_state" "network" {
  backend = "remote"

  config = {
    organization = "acme-platform"

    workspaces = {
      name = "network-prod"
    }
  }
}

locals {
  private_subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

Chỉ dùng khi consumer thực sự được phép truy cập state của producer. Nếu consumer chỉ cần một vài giá trị, cân nhắc cơ chế công bố output/service discovery có phạm vi hẹp hơn như Parameter Store, Secret Manager, DNS, registry hoặc API nội bộ.

Không dùng remote state để chuyển secret value giữa workspace. Secret nên được lưu trong secret manager và workload lấy bằng identity phù hợp.

### 10.1. Quản lý dependency giữa workspace

Workspace riêng tạo ranh giới state, nhưng dependency giữa chúng vẫn cần được điều phối. Ví dụ network phải sẵn sàng trước compute.

Có thể:

- Dùng pipeline orchestration để triển khai theo thứ tự.
- Công bố output contract có version và owner.
- Dùng data source/service discovery cho consumer.
- Xác định quy trình khi producer đổi output hoặc bị destroy.
- Tránh chuỗi workspace phụ thuộc vòng tròn.

Workspace dependency không tự thay thế dependency graph bên trong một root module.

## 11. Migration state từ local sang HCP Terraform/TFE

Chuyển state là thao tác quan trọng vì state chứa mapping resource và dữ liệu nhạy cảm. Trước khi migration, xác định đúng workspace đích và bảo đảm không có pipeline hoặc operator khác đang apply.

Quy trình khuyến nghị:

1. Chọn organization, project và workspace đích.
2. Kiểm tra workspace đích chưa có state của stack khác.
3. Tạm dừng các pipeline và thao tác Terraform trên state nguồn.
4. Sao lưu state hiện tại ở nơi an toàn.
5. Thêm cấu hình `cloud` hoặc backend remote phù hợp.
6. Chạy `terraform init -migrate-state` theo hướng dẫn CLI.
7. Xem kỹ xác nhận migration và workspace được chọn.
8. Xác nhận state mới có đúng resource addresses và lineage.
9. Chạy plan để kiểm tra Terraform không đề xuất recreate hoặc destroy ngoài dự kiến.
10. Chỉ mở lại pipeline sau khi migration được xác nhận.

Không dùng workspace đang chứa state của stack khác làm đích migration. Không xóa file state nguồn hoặc backup ngay sau khi migrate; giữ theo chính sách recovery và retention.

### 11.1. Thay đổi execution mode sau migration

Sau khi state đã ở HCP Terraform/TFE, có thể đổi execution mode theo yêu cầu mà không nhất thiết phải di chuyển state lần nữa. Tuy vậy, cần xác minh:

- Provider credentials có sẵn ở execution environment mới.
- Network path tới cloud API và private endpoints.
- Provider/module versions và lock file.
- Environment variables và Terraform variables.
- Agent pool hoặc runner capacity.
- Quyền backend và quyền apply.
- Các run đang chờ hoặc đang thực thi.

Chạy plan kiểm tra sau thay đổi execution mode và review output trước khi apply.

## 12. Chọn HCP Terraform hay Terraform Enterprise

Quyết định phụ thuộc vào yêu cầu vận hành, network, tuân thủ và năng lực quản trị nền tảng.

| Tiêu chí | HCP Terraform | Terraform Enterprise |
|---|---|---|
| Mô hình triển khai | SaaS do HashiCorp vận hành | Self-managed |
| Vận hành control plane | Nhà cung cấp quản lý phần lớn nền tảng | Tổ chức quản lý triển khai và nâng cấp |
| Kết nối private network | Có thể dùng agent hoặc tích hợp được hỗ trợ | Có thể đặt nền tảng và execution trong network riêng |
| Backup/availability | Theo dịch vụ và gói sử dụng | Tổ chức thiết kế và vận hành theo kiến trúc |
| Kiểm soát môi trường | Theo khả năng dịch vụ và cấu hình | Kiểm soát hạ tầng triển khai sâu hơn |
| Trách nhiệm vận hành | Quản trị organization/workspace/policy | Thêm trách nhiệm ứng dụng, database, storage, backup và capacity |

Không chọn TFE chỉ vì cần agent; HCP Terraform cũng hỗ trợ agent execution theo khả năng dịch vụ. Ngược lại, yêu cầu data residency, network isolation hoặc vận hành self-managed có thể khiến TFE phù hợp hơn. Cần xác minh tính năng và điều khoản của phiên bản/gói hiện tại.

## 13. Vận hành, giám sát và xử lý sự cố

Một nền tảng quản lý Terraform tập trung vẫn cần quy trình vận hành rõ.

Theo dõi:

- Workspace nào có run đang queued, planning, policy checking, awaiting approval hoặc applying.
- Run nào thất bại do credential, provider, quota, network hoặc state lock.
- State version gần nhất và run đã tạo ra version đó.
- Agent pool có đủ capacity và agent đang healthy.
- Workspace có liên kết đúng VCS branch, directory và execution mode.
- Variable set hoặc credential có bị hết hạn hoặc thay đổi.
- Quyền truy cập state và workspace có đúng team.
- API token và dynamic credentials có được rotation/thu hồi đúng hạn.

### 13.1. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| CLI không tìm thấy workspace | Sai organization, tên workspace hoặc mapping tags | Kiểm tra cloud/backend block và workspace |
| Không thể khởi tạo HCP Terraform | CLI credential thiếu hoặc hết hạn | Xác thực lại theo cơ chế được phép |
| Run bị queued lâu | Workspace đang có run khác hoặc queue bị chặn | Kiểm tra run đang hoạt động và quyền apply |
| Remote worker không truy cập được API | Network endpoint, egress hoặc provider endpoint bị chặn | Kiểm tra network và credential của execution environment |
| Agent không nhận run | Agent offline, token sai hoặc pool không gắn workspace | Kiểm tra agent health, token và pool assignment |
| Local execution dùng sai state | CLI chọn sai workspace hoặc cấu hình cloud | Kiểm tra workspace hiện tại trước plan/apply |
| Apply không ghi được state | Backend permission hoặc run bị gián đoạn | Kiểm tra run logs, state version và backend health |
| Consumer không đọc được remote state | Chưa chia sẻ workspace hoặc thiếu quyền state | Kiểm tra state sharing và IAM/RBAC |
| Remote state data source lộ quá nhiều dữ liệu | Consumer được cấp quyền đọc state snapshot | Giảm quyền, dùng output channel hẹp hơn |
| Plan thay đổi sau khi chờ approval | State hoặc remote infrastructure đã đổi | Tạo plan mới và review lại |
| Migration đề xuất recreate resource | Chọn sai workspace/state hoặc mapping không khớp | Dừng apply, kiểm tra backup, lineage và resource addresses |
| Agent host còn dữ liệu tạm | Cleanup hoặc isolation chưa phù hợp | Xem xét filesystem, logs, cache và quy trình cleanup |

### 13.2. Quy trình phản ứng khi nghi ngờ sai state

Nếu workspace hiển thị resource không đúng hoặc plan bất thường:

1. Dừng apply và ngăn pipeline mới chạy vào workspace.
2. Xác nhận organization, project, workspace và execution mode.
3. Kiểm tra run gần nhất và state version tương ứng.
4. Xác nhận backend mapping và cấu hình root module.
5. Kiểm tra resource addresses và provider account/project.
6. Tải state chỉ khi người điều tra được phép và lưu trong vùng an toàn.
7. Xác định nguyên nhân trước khi dùng state push, force unlock hoặc migration lại.
8. Tạo plan mới sau khi state và cấu hình được xác nhận.

Không dùng thao tác ghi state thủ công để làm cho plan biến mất. Mọi state repair cần backup, người review và audit.

## 14. Quy trình thiết kế state và execution model

Có thể thực hiện theo thứ tự:

1. **Phân rã stack:** xác định resource nào có lifecycle và owner riêng.
2. **Chọn workspace boundary:** một state cho mỗi stack/environment có vòng đời rõ.
3. **Chọn nơi lưu state:** HCP Terraform/TFE remote workspace hay backend khác được hỗ trợ.
4. **Thiết kế quyền:** team/project/workspace RBAC, state access và token scope.
5. **Chọn execution mode:** remote, local hoặc agent theo network, toolchain và vận hành.
6. **Cấp credential:** dùng dynamic credentials hoặc token ngắn hạn theo workspace/run.
7. **Cấu hình workflow:** VCS-driven hoặc CLI-driven; xác định speculative plan, approval và apply.
8. **Thiết kế state sharing:** chỉ công bố output cần thiết và kiểm soát quyền consumer.
9. **Migration có backup:** chuyển local state vào workspace đúng và kiểm tra plan.
10. **Thiết lập giám sát:** run queue, state versions, agent health, token và audit.
11. **Diễn tập recovery:** xử lý plan stale, state version bất thường, agent offline và credential hết hạn.
12. **Rà soát định kỳ:** workspace ownership, RBAC, execution mode, state retention và dependency.

## Checklist

- [ ] Đã phân biệt state location và execution location.
- [ ] Đã xác định HCP Terraform hay Terraform Enterprise phù hợp với yêu cầu vận hành.
- [ ] Workspace được chia theo stack, lifecycle và môi trường.
- [ ] Đã xác nhận organization, project, workspace và repository mapping.
- [ ] Dùng cloud block hoặc remote backend theo đúng cấu hình và phiên bản.
- [ ] Không khai báo cloud block và backend block đồng thời.
- [ ] State được lưu tập trung, có locking và state version history.
- [ ] Quyền đọc state được giới hạn và state được xem là dữ liệu nhạy cảm.
- [ ] Execution mode remote/local/agent được chọn theo network và toolchain.
- [ ] Agent pool được cô lập, cập nhật và giám sát nếu sử dụng.
- [ ] Provider credentials ngắn hạn và gắn với workspace/run phù hợp.
- [ ] VCS/CLI workflow có review, approval và apply rõ ràng.
- [ ] Saved plan và run metadata được bảo vệ.
- [ ] Remote state sharing chỉ cấp cho consumer thực sự cần.
- [ ] Migration có backup, dừng concurrent apply và kiểm tra plan sau chuyển đổi.
- [ ] Có quy trình xử lý plan stale, run queue, agent failure và state recovery.
- [ ] RBAC, API token và variable sets được rà soát định kỳ.
- [ ] Không chạy apply khi workspace, state hoặc provider account chưa được xác minh.

## Tài liệu tham khảo

- [HCP Terraform: Workspaces](https://developer.hashicorp.com/terraform/cloud-docs/workspaces)
- [HCP Terraform: Remote Operations](https://developer.hashicorp.com/terraform/cloud-docs/run/remote-operations)
- [Terraform: The cloud Block](https://developer.hashicorp.com/terraform/language/terraform)
- [Terraform: Remote Backend](https://developer.hashicorp.com/terraform/language/backend/remote)
- [Terraform: State](https://developer.hashicorp.com/terraform/language/state)
- [Terraform: State Locking](https://developer.hashicorp.com/terraform/language/state/locking)
- [HCP Terraform: Agents](https://developer.hashicorp.com/terraform/cloud-docs/agents)
- [HCP Terraform: VCS-driven Workflow](https://developer.hashicorp.com/terraform/cloud-docs/run/ui)
- [HCP Terraform: Variable Sets](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/variables)
- [Terraform Enterprise](https://developer.hashicorp.com/terraform/enterprise)
