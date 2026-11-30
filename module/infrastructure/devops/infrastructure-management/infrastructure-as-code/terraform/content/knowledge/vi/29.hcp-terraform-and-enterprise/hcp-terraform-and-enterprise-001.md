# Phân biệt Terraform CLI, HCP Terraform và Terraform Enterprise

**Chương: HCP Terraform và Enterprise**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi triển khai Terraform trong một nhóm hoặc tổ chức, cần phân biệt công cụ chạy Terraform với nền tảng điều phối cộng tác. Terraform CLI, HCP Terraform và Terraform Enterprise có liên hệ chặt chẽ nhưng giải quyết các lớp nhu cầu khác nhau.

Terraform CLI là công cụ dòng lệnh để khởi tạo cấu hình, phân giải provider/module, lập kế hoạch, áp dụng thay đổi, quản lý state và thực hiện các thao tác liên quan. HCP Terraform là dịch vụ SaaS cung cấp môi trường làm việc cộng tác, quản lý workspace/state, điều phối run và các chức năng quản trị. Terraform Enterprise là phiên bản self-managed dành cho tổ chức cần triển khai nền tảng cộng tác Terraform trong hạ tầng do mình kiểm soát.

Không nên xem ba thành phần này là ba bản Terraform thay thế trực tiếp cho nhau. CLI là công cụ và giao diện thao tác; HCP Terraform và Terraform Enterprise cung cấp nền tảng để quản lý quy trình Terraform ở quy mô nhóm và tổ chức. Bài học này so sánh phạm vi, cách thực thi, workspace, state, bảo mật, governance và tiêu chí lựa chọn từng phương án.

## 1. Ba thành phần nằm ở những lớp khác nhau

Có thể hình dung kiến trúc theo ba lớp:

~~~text
Người vận hành / CI-CD / VCS
            |
            v
       Terraform CLI
            |
            | local execution hoặc gửi yêu cầu run
            v
   HCP Terraform hoặc Terraform Enterprise
            |
            | workspace, state, policy, run orchestration
            v
      Terraform providers
            |
            v
  Cloud APIs / nền tảng hạ tầng
~~~

Terraform CLI có thể chạy độc lập trên máy developer hoặc CI runner và sử dụng backend phù hợp để lưu state. Khi kết nối với HCP Terraform hoặc Terraform Enterprise, CLI vẫn là giao diện quen thuộc để khởi tạo, plan, apply và thao tác cấu hình; nền tảng sẽ quản lý workspace và có thể thực thi run ở môi trường từ xa.

HCP Terraform và Terraform Enterprise không loại bỏ vai trò của provider. Provider vẫn là thành phần giao tiếp với API của AWS, Azure, Google Cloud, Kubernetes hoặc dịch vụ khác. Nền tảng cộng tác điều phối run, state và quyền truy cập xung quanh quy trình đó.

## 2. Terraform CLI là gì?

Terraform CLI là chương trình dòng lệnh mà người vận hành sử dụng để làm việc với cấu hình Terraform. Các lệnh thường gặp gồm:

~~~bash
terraform init
terraform fmt
terraform validate
terraform plan
terraform apply
terraform destroy
terraform state list
terraform import
terraform test
~~~

CLI chịu trách nhiệm đọc cấu hình HCL, tải provider/module theo yêu cầu, xây dựng dependency graph, lập execution plan và điều phối thao tác với provider. CLI cũng cung cấp các lệnh quản lý state, workspace cục bộ và kiểm thử.

Ở mô hình local execution, CLI chạy trên máy người dùng hoặc CI runner. Backend quyết định nơi lưu state và cách khóa state. Với local backend, state thường nằm trong working directory; với remote backend, state được lưu ở dịch vụ bên ngoài như object storage hoặc nền tảng hỗ trợ Terraform.

Terraform CLI có thể dùng mà không cần HCP Terraform hoặc Terraform Enterprise. Tuy nhiên, khi chỉ dùng CLI và backend cơ bản, nhóm phải tự xây dựng nhiều quy trình xung quanh như phân quyền, review plan, phối hợp run, audit, lưu trữ artifact và quản lý credential.

## 3. Quy trình local execution với Terraform CLI

Trong local execution, người vận hành làm việc trực tiếp trên máy hoặc runner:

1. Checkout repository chứa HCL.
2. Chọn đúng Terraform version và provider lock file.
3. Khởi tạo cấu hình bằng init.
4. Cung cấp biến và credential.
5. Chạy plan và review thay đổi.
6. Apply plan đã được chấp thuận.
7. Kiểm tra state và tài nguyên sau triển khai.

~~~bash
terraform init
terraform plan -out=production.tfplan
terraform show production.tfplan
terraform apply production.tfplan
~~~

Ví dụ trên minh họa quy trình lưu plan rồi áp dụng đúng artifact đã review. File plan có thể chứa dữ liệu nhạy cảm, vì vậy phải giới hạn quyền truy cập, thời gian lưu và nơi truyền file.

Trong mô hình này, tổ chức phải tự đảm bảo:

- Người chạy lệnh dùng đúng account, subscription, project và region.
- State được lưu an toàn và có cơ chế khóa phù hợp.
- Không có hai pipeline cùng ghi một state ngoài ý muốn.
- Plan được review trước apply.
- Credential không bị ghi vào repository, log hoặc artifact.
- Có audit trail cho thay đổi quan trọng.

CLI cung cấp cơ chế kỹ thuật để thực hiện các thao tác; quy trình tổ chức phải được xây dựng thêm bằng CI/CD, backend, IAM/RBAC và công cụ quản trị.

## 4. HCP Terraform là gì?

**HCP Terraform** là dịch vụ SaaS của HashiCorp, trước đây được biết đến với tên Terraform Cloud. Dịch vụ cung cấp nền tảng cộng tác để nhiều người và pipeline cùng quản lý các Terraform workspace, state và run.

Thay vì mỗi developer tự quản lý state và tự điều phối quy trình plan/apply, tổ chức có thể dùng HCP Terraform để:

- Lưu và quản lý state tập trung theo workspace.
- Điều phối run từ VCS, CLI hoặc API.
- Thực thi plan/apply theo execution mode được cấu hình.
- Quản lý biến, biến môi trường và credential theo workspace.
- Kiểm soát quyền truy cập theo tổ chức, team và workspace.
- Review, approve và theo dõi run.
- Chia sẻ module qua private registry.
- Áp dụng policy và các bước kiểm tra theo khả năng của gói dịch vụ.
- Theo dõi lịch sử run và state version.

HCP Terraform do nhà cung cấp vận hành như một dịch vụ. Tổ chức quản lý cấu hình, workspace, quyền, repository và quy trình sử dụng; nhà cung cấp chịu trách nhiệm vận hành nền tảng SaaS theo cam kết dịch vụ và gói sử dụng.

HCP Terraform vẫn sử dụng Terraform CLI engine và provider để lập kế hoạch, thực thi cấu hình. Sự khác biệt nằm ở nơi điều phối, nơi chạy run, nơi quản lý state và các chức năng cộng tác xung quanh.

## 5. Terraform Enterprise là gì?

**Terraform Enterprise** là phiên bản self-managed của nền tảng cộng tác Terraform dành cho tổ chức cần triển khai trong môi trường do mình quản lý. Tổ chức có thể vận hành nền tảng trong hạ tầng được kiểm soát theo yêu cầu mạng, bảo mật, quản trị và kiến trúc nội bộ.

Terraform Enterprise cung cấp các khả năng cộng tác và điều phối Terraform tương tự nhóm chức năng của HCP Terraform, với phạm vi cụ thể phụ thuộc phiên bản, giấy phép và cấu hình triển khai.

Tổ chức lựa chọn Terraform Enterprise thường cần:

- Kiểm soát nơi nền tảng và dữ liệu vận hành được triển khai.
- Kết nối với mạng riêng, hệ thống nội bộ hoặc dịch vụ chỉ có thể truy cập từ môi trường tổ chức.
- Tích hợp với hệ thống định danh, chứng thư, logging và vận hành nội bộ.
- Chủ động quản lý lịch nâng cấp và quy trình thay đổi nền tảng.
- Đáp ứng yêu cầu kiến trúc, quản trị hoặc tuân thủ cần mô hình self-managed.

Đổi lại, tổ chức phải chịu trách nhiệm vận hành nền tảng: capacity, availability, backup, disaster recovery, certificate, DNS, kết nối mạng, nâng cấp, giám sát và xử lý sự cố. Self-managed không có nghĩa là không cần quản trị; nó chuyển thêm trách nhiệm vận hành nền tảng về phía tổ chức.

## 6. Bảng so sánh tổng quan

| Tiêu chí | Terraform CLI | HCP Terraform | Terraform Enterprise |
|---|---|---|---|
| Vai trò chính | Công cụ dòng lệnh | Nền tảng SaaS cộng tác | Nền tảng cộng tác self-managed |
| Nơi vận hành | Máy developer hoặc CI runner | Dịch vụ do HashiCorp vận hành | Hạ tầng do tổ chức vận hành |
| Thực thi plan/apply | Thường local; có thể kết nối remote platform | Local, remote hoặc agent tùy cấu hình | Local, remote hoặc agent tùy phiên bản/cấu hình |
| Quản lý state | Backend được cấu hình | Workspace state tập trung | Workspace state trong triển khai Enterprise |
| Cộng tác nhóm | Cần ghép thêm công cụ/quy trình | Tích hợp sẵn các chức năng cộng tác | Tích hợp chức năng cộng tác trong môi trường self-managed |
| Run queue và review | Tổ chức tự thiết kế | Có run workflow và cơ chế review | Có run workflow và cơ chế review |
| Quản trị quyền | IAM/backend/CI và quy trình bên ngoài | Organization, team, workspace và tính năng gói dịch vụ | Tích hợp hệ thống định danh và quyền theo triển khai |
| Private networking | Phụ thuộc máy/runner đang chạy | Có thể dùng agent để truy cập mạng riêng | Có thể triển khai trong mạng nội bộ và dùng agent theo hỗ trợ |
| Vận hành nền tảng | Quản lý CLI/backend/runner | Nhà cung cấp vận hành SaaS | Tổ chức vận hành nền tảng |
| Phù hợp | Developer, pipeline đơn giản hoặc môi trường cần CLI trực tiếp | Nhóm muốn dùng dịch vụ quản lý tập trung | Tổ chức cần self-managed control |

Các tính năng cụ thể của HCP Terraform và Terraform Enterprise thay đổi theo phiên bản, gói dịch vụ và cấu hình. Khi thiết kế thật, cần kiểm tra tài liệu sản phẩm và hợp đồng hiện hành thay vì giả định mọi tính năng đều có trong mọi gói.

## 7. Workspace trong Terraform CLI và HCP Terraform khác nhau

Một nhầm lẫn phổ biến là coi CLI workspace và HCP Terraform workspace là cùng một khái niệm.

### 7.1. CLI workspace

CLI workspace là cơ chế quản lý nhiều state instance cho cùng một working directory và cấu hình. Người dùng có thể tạo, liệt kê và chuyển workspace:

~~~bash
terraform workspace list
terraform workspace new staging
terraform workspace select production
terraform workspace show
~~~

Mỗi CLI workspace có state riêng theo quy tắc của backend. CLI workspace không tự cung cấp team permissions, run queue, VCS integration hoặc governance.

### 7.2. HCP Terraform workspace

HCP Terraform workspace là đơn vị quản lý cấu hình và quy trình run trong tổ chức. Workspace thường gắn với:

- Một root configuration hoặc repository working directory.
- State và state history.
- Terraform version và provider execution context.
- Input variables và environment variables.
- Execution mode và agent pool nếu sử dụng.
- VCS/API/CLI workflow.
- Quyền truy cập và lịch sử run.
- Policy, run task hoặc các bước governance tùy cấu hình.

Do đó, HCP Terraform workspace rộng hơn CLI workspace. Nó là ranh giới vận hành và cộng tác, không chỉ là một tên state.

## 8. Kết nối Terraform CLI với HCP Terraform hoặc Enterprise

Terraform CLI có thể kết nối nền tảng bằng cấu hình cloud trong khối terraform.

Ví dụ HCP Terraform:

~~~hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-production"
    }
  }
}
~~~

Với Terraform Enterprise, có thể chỉ định hostname của instance self-managed:

~~~hcl
terraform {
  cloud {
    hostname     = "tfe.example.internal"
    organization = "platform"

    workspaces {
      name = "network-production"
    }
  }
}
~~~

Tên organization và workspace trong ví dụ chỉ mang tính minh họa. Khi chạy thật, hostname, organization và workspace phải khớp với cấu hình của tổ chức.

Sau khi cấu hình, CLI có thể khởi tạo kết nối và thực hiện các lệnh quen thuộc. Run sẽ được xử lý theo execution mode của workspace. Nếu workspace dùng remote execution, plan/apply được thực hiện trong môi trường của nền tảng thay vì trực tiếp trên máy developer.

Khối cloud là cách cấu hình kết nối HCP Terraform/Terraform Enterprise. Không khai báo đồng thời cloud block và backend block trong cùng một cấu hình root như hai cơ chế backend độc lập.

## 9. Các execution mode thường gặp

HCP Terraform và Terraform Enterprise hỗ trợ những cách tổ chức nơi thực thi run khác nhau, tùy sản phẩm và cấu hình.

### 9.1. Local execution

Terraform CLI chạy plan/apply trên máy developer hoặc CI runner. Nền tảng có thể quản lý state và workspace, nhưng tiến trình Terraform chạy ở môi trường local.

Phù hợp khi runner cần dùng tool, network hoặc credential đã được kiểm soát tại nơi thực thi. Tổ chức vẫn cần quản lý runner và bảo vệ môi trường local.

### 9.2. Remote execution

Nền tảng nhận yêu cầu run và thực hiện plan/apply trong môi trường thực thi do dịch vụ quản lý. Kết quả, log và trạng thái run được hiển thị trong workspace.

Remote execution giúp chuẩn hóa Terraform version, provider cache, biến và môi trường chạy theo cấu hình workspace. Developer có thể khởi tạo run bằng CLI hoặc VCS mà không cần cài đặt toàn bộ môi trường provider trên máy cá nhân.

### 9.3. Agent-based execution

Agent cho phép run được điều phối bởi nền tảng nhưng thực thi trong môi trường riêng có thể truy cập mạng nội bộ. Agent thường kết nối outbound tới nền tảng, nhận công việc và chạy trong network boundary do tổ chức chuẩn bị.

Agent phù hợp khi provider cần truy cập private API, private endpoint, hệ thống on-premises hoặc dịch vụ không được mở ra internet công cộng.

Agent không tự tạo quyền truy cập. Môi trường agent vẫn cần network route, DNS, credential, provider permissions, patching và giám sát phù hợp.

## 10. VCS-driven workflow và CLI/API-driven workflow

HCP Terraform và Terraform Enterprise có thể tổ chức run theo nhiều cách.

**VCS-driven workflow** liên kết workspace với repository. Một thay đổi pull request có thể tạo speculative plan để review. Khi thay đổi được merge, nền tảng có thể tạo run chính thức theo cấu hình workspace và quy trình approval.

**CLI-driven workflow** bắt đầu từ lệnh Terraform CLI. CLI gửi yêu cầu tới workspace và nền tảng thực hiện run theo execution mode đã chọn.

**API-driven workflow** cho phép hệ thống CI/CD hoặc công cụ nội bộ tạo, đọc và điều phối run bằng API.

Một luồng VCS-driven điển hình:

~~~text
Developer tạo branch
        |
        v
Pull request / merge request
        |
        v
Speculative plan
        |
        v
Review diff và policy result
        |
        v
Merge thay đổi đã duyệt
        |
        v
Run chính thức
        |
        v
Approval (nếu được yêu cầu)
        |
        v
Apply và ghi state
~~~

Workflow này giúp gắn thay đổi hạ tầng với commit, review và lịch sử run. Tuy nhiên, tổ chức vẫn cần thiết kế branch protection, reviewer, quyền apply và quy tắc xử lý emergency change.

## 11. Quản lý state tập trung

State là dữ liệu nhạy cảm và là nguồn thông tin Terraform dùng để liên kết resource address với tài nguyên thực tế. HCP Terraform và Terraform Enterprise cung cấp quản lý state theo workspace, bao gồm lịch sử phiên bản và cơ chế truy cập theo quyền của nền tảng.

Các lợi ích khi quản lý state tập trung:

- Nhiều thành viên không phải trao đổi file state thủ công.
- State được gắn với workspace và run tương ứng.
- Có lịch sử state version để xem xét hoặc phục hồi theo quy trình.
- Quyền truy cập có thể được kiểm soát qua team/workspace permissions.
- Run queue và locking giúp điều phối các thao tác ghi state.

State vẫn có thể chứa password, token, connection string hoặc thuộc tính nhạy cảm. Không chia sẻ quyền đọc state rộng hơn nhu cầu. Cần bảo vệ saved plan, log, variable và backup theo cùng tư duy bảo mật.

Nếu dùng CLI với remote backend độc lập, nhóm phải kiểm tra backend có hỗ trợ locking, versioning, encryption, audit và quyền truy cập như mong muốn. Không giả định mọi backend đều cung cấp cùng một mức khả năng.

## 12. Run queue và phối hợp thay đổi

Nhiều người hoặc pipeline có thể cùng muốn thay đổi một workspace. Nếu hai apply chạy đồng thời trên cùng state, chúng có thể xung đột hoặc làm kết quả khó dự đoán.

Nền tảng cộng tác có thể điều phối run theo workspace và áp dụng cơ chế xếp hàng, hủy run cũ hoặc từ chối run theo trạng thái. Chi tiết phụ thuộc workflow và cấu hình.

Run queue giải quyết việc phối hợp các run của Terraform trên workspace. Nó không khóa mọi thay đổi trực tiếp trên cloud API. Một quản trị viên vẫn có thể thay đổi resource ngoài Terraform nếu IAM cho phép.

Để giảm xung đột:

- Một workspace nên có ownership rõ ràng.
- Hạn chế nhiều pipeline cùng apply một state.
- Phân biệt speculative plan và apply run.
- Dùng concurrency controls cho workflow CI/CD bên ngoài.
- Có quy trình cho emergency changes và drift reconciliation.

## 13. Quản lý biến và credential

HCP Terraform và Terraform Enterprise cho phép quản lý input variables và environment variables theo workspace hoặc phạm vi phù hợp. Cách này giúp giảm việc truyền giá trị nhạy cảm qua command line hoặc commit file biến vào repository.

Một số nguyên tắc:

- Không commit access key, password hoặc token vào repository.
- Đánh dấu biến nhạy cảm theo khả năng nền tảng, nhưng vẫn xem state và log là dữ liệu có thể chứa secret.
- Dùng workload identity hoặc credential ngắn hạn khi provider hỗ trợ.
- Tách backend/platform identity khỏi provider identity nếu cần giới hạn quyền.
- Giới hạn ai được đọc hoặc sửa workspace variables.
- Xoay vòng credential và thu hồi quyền khi thay đổi thành viên hoặc pipeline.

CLI local cũng có thể dùng environment variables, credential helper hoặc workload identity. Việc chuyển sang nền tảng cộng tác không tự động làm credential an toàn nếu workspace được cấp quyền quá rộng hoặc secret bị in vào log.

## 14. Team, RBAC và quyền truy cập

Khi nhiều nhóm cùng sử dụng Terraform, cần phân quyền theo trách nhiệm.

Ví dụ vai trò:

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Workspace owner/admin | Quản lý cấu hình workspace, quyền và biến |
| Developer | Tạo thay đổi HCL và đề xuất run |
| Reviewer | Đánh giá plan, policy và rủi ro |
| Operator | Apply thay đổi đã được phê duyệt |
| Platform administrator | Quản trị tổ chức hoặc nền tảng |
| Auditor | Xem lịch sử và bằng chứng theo quyền được cấp |

Tên vai trò và quyền thực tế phụ thuộc sản phẩm, phiên bản và gói sử dụng. Hãy thiết kế theo least privilege, tách người đề xuất khỏi người phê duyệt khi rủi ro yêu cầu và rà soát quyền định kỳ.

CLI thuần không có hệ thống team/RBAC tích hợp cho repository và backend nói chung. Tổ chức cần kết hợp quyền của Git provider, CI/CD, cloud IAM và backend. HCP Terraform và Enterprise cung cấp lớp quản trị tập trung hơn nhưng vẫn cần cấu hình đúng.

## 15. Policy as code và governance

Policy as code giúp áp dụng quy tắc tổ chức trước khi hạ tầng được triển khai. Ví dụ:

- Production không được tạo resource public ngoài danh sách cho phép.
- Database phải bật encryption và backup.
- Resource phải có owner và environment tags.
- IAM policy không được cấp wildcard action/resource ngoài ngoại lệ được duyệt.
- Region phải thuộc danh sách tổ chức cho phép.
- Kích thước hoặc loại resource phải nằm trong giới hạn chi phí.

HCP Terraform và Terraform Enterprise có các khả năng policy/governance như policy sets và tích hợp policy engine theo sản phẩm, gói và phiên bản. Tổ chức có thể sử dụng Sentinel hoặc các cách tích hợp OPA theo khả năng hiện hành.

Policy check có thể được cấu hình với mức cảnh báo hoặc enforcement tùy cơ chế. Cần hiểu rõ policy nào chặn run, policy nào chỉ cảnh báo và ai có quyền override.

Nếu chỉ dùng CLI, có thể tích hợp OPA/Conftest, Checkov, TFLint hoặc scanner khác trong CI/CD. Điều quan trọng là policy được chạy nhất quán và kết quả được gắn với đúng commit/plan.

## 16. Private module registry và tái sử dụng cấu hình

Module registry giúp nhóm chia sẻ module có version và tài liệu rõ ràng. HCP Terraform và Terraform Enterprise có thể cung cấp private registry để tổ chức công bố module nội bộ.

Lợi ích:

- Consumer tìm và gọi module theo source/version rõ ràng.
- Team platform quản lý module dùng chung.
- Có thể gắn release, tài liệu và ví dụ với module.
- Giảm sao chép HCL giữa repository.
- Dễ quản lý thay đổi contract qua version.

Private registry không thay thế review module. Trước khi dùng module production, cần xem input/output contract, provider requirements, state implications, changelog và compatibility.

Với CLI thuần, module có thể được lấy từ registry công khai, Git repository hoặc nguồn hỗ trợ khác. Nhóm phải tự tổ chức quyền truy cập, versioning và quy trình phát hành module nội bộ nếu không dùng registry quản lý tập trung.

## 17. Run tasks, cost estimation và các bước kiểm soát bổ sung

Nền tảng cộng tác có thể hỗ trợ tích hợp các bước kiểm tra ngoài Terraform trong lifecycle của run. Run tasks có thể gọi hệ thống bên ngoài để đánh giá plan hoặc thực hiện kiểm tra theo workflow được cấu hình.

Các ứng dụng thường gặp:

- Security scan.
- Kiểm tra policy nội bộ.
- Đánh giá tuân thủ.
- Kiểm tra ticket hoặc change record.
- Ước lượng chi phí.
- Xác minh cấu hình theo tiêu chuẩn platform engineering.

Khả năng cost estimation và run task phụ thuộc gói, phiên bản và tích hợp. Không giả định mọi run đều có sẵn mọi loại kiểm tra.

Nếu dùng CLI thuần, các bước này có thể được ghép trong CI pipeline. Dù đặt ở nền tảng hay CI, kết quả kiểm tra phải gắn với đúng plan artifact, commit và workspace.

## 18. Private network và agent

Một số provider cần truy cập API chỉ có thể kết nối từ mạng nội bộ, chẳng hạn private Kubernetes API, private cloud endpoint hoặc hệ thống on-premises.

Với HCP Terraform SaaS, agent có thể chạy trong network do tổ chức kiểm soát và nhận run từ dịch vụ. Cách này cho phép giữ kết nối API nội bộ trong network boundary của tổ chức, trong khi việc điều phối workspace/run vẫn được thực hiện qua nền tảng SaaS.

Với Terraform Enterprise self-managed, tổ chức có thể triển khai nền tảng trong mạng nội bộ hoặc môi trường cloud do mình quản lý. Cách bố trí cần đáp ứng yêu cầu kết nối từ nền tảng hoặc agent đến provider APIs, registry, VCS và các dịch vụ phụ trợ.

Với local CLI, developer hoặc CI runner phải có network route trực tiếp đến API cần thiết. Điều này có thể đơn giản trong môi trường nhỏ, nhưng khó chuẩn hóa nếu nhiều nhóm dùng các máy và runner khác nhau.

Dù chọn cách nào, hãy kiểm tra DNS, proxy, firewall, certificate, egress rules và quyền provider. Agent hoặc self-hosted platform không tự động giải quyết mọi vấn đề kết nối.

## 19. Bảo mật và audit

Một nền tảng Terraform ở quy mô tổ chức cần bảo vệ nhiều loại dữ liệu:

- State và state versions.
- Saved plan và plan JSON.
- Workspace variables và environment variables.
- API tokens và credential.
- Run logs và audit records.
- Module source và provider packages.
- VCS connection và webhook secrets.

Các kiểm soát nên có:

1. SSO và MFA theo chính sách định danh.
2. Team/workspace permissions theo least privilege.
3. Token có phạm vi và thời hạn phù hợp.
4. Workload identity hoặc credential ngắn hạn khi khả dụng.
5. Audit log cho thay đổi quyền, biến và run.
6. Bảo vệ state/plan/log như dữ liệu nhạy cảm.
7. Quy trình thu hồi token và offboarding.
8. Rà soát quyền truy cập định kỳ.

HCP Terraform cung cấp dịch vụ quản lý theo mô hình SaaS; Terraform Enterprise đặt thêm trách nhiệm vận hành và bảo vệ nền tảng trong tay tổ chức. Cả hai đều cần cấu hình định danh, quyền và mạng phù hợp.

## 20. Khả năng sẵn sàng, backup và phục hồi

Khi dùng Terraform CLI với backend tự quản lý, tổ chức chịu trách nhiệm kiểm tra backup, versioning, encryption, locking và disaster recovery của backend.

HCP Terraform quản lý state và lịch sử theo dịch vụ. Tổ chức vẫn cần hiểu cách truy cập state version, quyền restore và quy trình phục hồi workspace theo khả năng sản phẩm.

Terraform Enterprise self-managed cần kế hoạch vận hành nền tảng, gồm:

- Backup dữ liệu và cấu hình nền tảng.
- Kiểm tra restore định kỳ.
- Theo dõi health và capacity.
- Lập kế hoạch nâng cấp.
- Quản lý certificate, DNS và secrets.
- Kế hoạch disaster recovery.
- Quy trình xử lý lỗi storage, database hoặc agent.

Không nhầm backup Terraform state với backup dữ liệu ứng dụng. State giúp Terraform theo dõi resource; nó không chứa bản sao đầy đủ dữ liệu trong database, object storage hoặc volume.

## 21. Chọn phương án theo nhu cầu tổ chức

### Dùng Terraform CLI độc lập khi:

- Một developer hoặc nhóm nhỏ cần thực hiện cấu hình đơn giản.
- Workflow CI/CD đã có kiểm soát tốt cho plan, approval và apply.
- Backend/state service được quản lý phù hợp.
- Tổ chức chấp nhận tự xây dựng phần lớn collaboration và governance.
- Không cần nền tảng quản lý run tập trung.

### Dùng HCP Terraform khi:

- Nhiều team cần một nơi quản lý workspace và state.
- Muốn run workflow gắn với VCS, CLI hoặc API.
- Cần review, approval, run queue và lịch sử tập trung.
- Muốn giảm trách nhiệm vận hành nền tảng self-managed.
- Có thể sử dụng SaaS và đáp ứng yêu cầu mạng, bảo mật, dữ liệu của tổ chức.

### Dùng Terraform Enterprise khi:

- Có yêu cầu triển khai nền tảng self-managed.
- Cần kiểm soát nơi nền tảng được vận hành và kết nối mạng.
- Có hệ thống nội bộ hoặc yêu cầu kiến trúc khó đáp ứng bằng SaaS.
- Tổ chức có đội ngũ vận hành để quản lý availability, backup, upgrade và security.
- Yêu cầu quản trị hoặc tuân thủ cần mô hình triển khai riêng.

Không chọn sản phẩm chỉ theo số lượng workspace. Hãy đánh giá tổng thể quy mô team, mức độ governance, network, identity, data handling, vận hành nền tảng và tổng chi phí sở hữu.

## 22. Các câu hỏi cần làm rõ trước khi lựa chọn

| Nhóm câu hỏi | Nội dung cần đánh giá |
|---|---|
| Quy mô | Có bao nhiêu team, workspace, run và provider configuration? |
| Workflow | Dùng VCS-driven, CLI-driven hay API-driven? |
| Execution | Run cần chạy local, remote hay trong private network qua agent? |
| State | Ai được đọc state, ai được restore và state version được giữ bao lâu? |
| Identity | Có SSO, SCIM, workload identity và credential rotation không? |
| Governance | Cần policy enforcement, approval, cost checks và audit ở mức nào? |
| Network | Provider APIs có private endpoint hoặc yêu cầu on-prem connectivity không? |
| Operations | Ai chịu trách nhiệm upgrade, backup, monitoring và disaster recovery? |
| Compliance | Có yêu cầu data residency hoặc kiểm soát môi trường self-managed không? |
| Cost | Tổng chi phí license, vận hành, runner, agent và hỗ trợ là bao nhiêu? |

Các câu hỏi này giúp tránh chọn nền tảng quá phức tạp cho nhu cầu nhỏ hoặc chọn mô hình SaaS khi yêu cầu tổ chức đòi hỏi self-managed control.

## 23. Lộ trình chuyển từ CLI độc lập sang nền tảng cộng tác

Khi nhóm đã có các root module chạy bằng CLI, có thể chuyển từng phần sang HCP Terraform hoặc Terraform Enterprise.

Một lộ trình tham khảo:

1. Kiểm kê repository, root module, backend, workspace và provider version.
2. Xác định owner cho từng state và resource.
3. Chuẩn hóa Terraform CLI version, lock file và biến đầu vào.
4. Tạo organization/project và workspace tương ứng.
5. Thiết kế team permissions, variables, execution mode và credential.
6. Xác định VCS-driven, CLI-driven hoặc API-driven workflow.
7. Thử nghiệm migration state trên một workspace không quan trọng.
8. Dùng quy trình migration backend được Terraform hỗ trợ và review mọi prompt/kết quả.
9. Chạy plan để xác nhận state và cấu hình vẫn hội tụ.
10. Chuyển pipeline và approval workflow.
11. Theo dõi các run đầu tiên, audit và state history.
12. Mở rộng theo từng nhóm sau khi quy trình ổn định.

Khi chuyển backend, Terraform CLI có thể hỗ trợ quy trình migrate state qua init với tùy chọn phù hợp. Không chạy migration trực tiếp trên production nếu chưa có backup, ownership rõ ràng, cửa sổ thay đổi và kế hoạch phục hồi.

Không gom nhiều state độc lập vào một workspace chỉ để giảm số lượng workspace. Giữ ranh giới state theo ownership, vòng đời và trust boundary.

## 24. Ví dụ cấu hình HCP Terraform cho một workspace

Ví dụ sau minh họa cấu hình root module kết nối tới một HCP Terraform workspace:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-staging"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"

  tags = {
    Name        = "network-staging"
    Environment = "staging"
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
~~~

Trong cấu hình này, cloud block liên kết root module với organization và workspace. Provider AWS vẫn dùng để gọi AWS API. Khi workspace được cấu hình remote execution, lệnh CLI có thể tạo run trên nền tảng và provider thực thi trong môi trường run đã chọn.

Ví dụ chỉ nhằm minh họa cách kết nối. Trong môi trường thật, cần cấu hình biến, credential, quyền workspace, provider identity và execution mode theo chính sách tổ chức. Không đưa token hoặc secret trực tiếp vào HCL.

## 25. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế | Cách nhìn đúng |
|---|---|---|
| HCP Terraform thay thế Terraform CLI | CLI vẫn là công cụ làm việc với cấu hình và run | CLI có thể kết nối nền tảng |
| Terraform Enterprise là một provider | Đây là nền tảng cộng tác self-managed | Provider vẫn giao tiếp với API đích |
| CLI workspace giống HCP workspace | CLI workspace chủ yếu tách state trong working directory | HCP workspace còn quản lý run, variables và permissions |
| Remote execution nghĩa là không cần provider | Provider vẫn thực hiện API operations | Nền tảng cung cấp môi trường chạy |
| Agent tự cấp quyền vào private network | Agent chỉ là runtime trong network đã cấu hình | Cần route, DNS, credential và IAM |
| HCP Terraform tự động làm mọi thay đổi an toàn | Quyền, policy và approval phải được cấu hình | Nền tảng hỗ trợ governance, không thay thế thiết kế quy trình |
| Enterprise không cần đội vận hành | Self-managed cần nâng cấp, backup và giám sát | Tính trách nhiệm vận hành thuộc tổ chức |
| State không chứa secret vì đã đánh dấu sensitive | Sensitive chủ yếu kiểm soát hiển thị | Vẫn bảo vệ state, plan và log |
| Run queue ngăn mọi thay đổi cloud | Run queue điều phối các run trong workspace | IAM và audit kiểm soát thay đổi ngoài Terraform |
| Mọi tính năng giống nhau ở mọi gói | Tính năng thay đổi theo plan và version | Xác minh tài liệu/hợp đồng hiện hành |

## 26. Checklist đánh giá nền tảng Terraform

- [ ] Đã phân biệt nhu cầu công cụ CLI và nhu cầu nền tảng cộng tác.
- [ ] Đã xác định execution mode cho từng nhóm workspace.
- [ ] Đã phân biệt CLI workspace với HCP/Enterprise workspace.
- [ ] State có ownership, quyền đọc và quy trình restore rõ ràng.
- [ ] Terraform version và provider versions được pin.
- [ ] VCS, CLI hoặc API workflow có review và approval phù hợp.
- [ ] Run queue/concurrency được cấu hình theo state identity.
- [ ] Team permissions tuân theo least privilege.
- [ ] Credential được quản lý an toàn và có rotation.
- [ ] Private networking và agent requirements đã được đánh giá.
- [ ] Policy, security scan và cost checks có phạm vi rõ.
- [ ] Saved plan, state và run logs được bảo vệ.
- [ ] Có audit trail và quy trình xử lý emergency change.
- [ ] Nếu dùng Enterprise, có owner vận hành, backup, upgrade và disaster recovery.
- [ ] Đã xác minh tính năng theo sản phẩm, version và gói dịch vụ.

## 27. Kết luận

Terraform CLI là công cụ thực thi và quản lý cấu hình Terraform. HCP Terraform là nền tảng SaaS giúp tổ chức quản lý workspace, state, run và cộng tác tập trung. Terraform Enterprise cung cấp mô hình self-managed cho tổ chức cần vận hành nền tảng trong hạ tầng do mình kiểm soát.

CLI có thể hoạt động độc lập hoặc kết nối HCP Terraform/Enterprise. Khi dùng nền tảng cộng tác, workspace trở thành đơn vị quản lý run, state, biến và quyền; execution có thể chạy local, remote hoặc qua agent tùy cấu hình. Các khả năng như VCS workflow, policy, private registry, run tasks và cost estimation giúp chuẩn hóa quy trình, nhưng cần kiểm tra phạm vi hỗ trợ theo gói và phiên bản.

Hãy lựa chọn dựa trên nhu cầu cộng tác, governance, network, identity, data handling và trách nhiệm vận hành. Dù dùng CLI, HCP Terraform hay Terraform Enterprise, các nguyên tắc cốt lõi vẫn là state an toàn, quyền tối thiểu, plan được review, apply có kiểm soát và ownership rõ ràng cho từng hạ tầng.
