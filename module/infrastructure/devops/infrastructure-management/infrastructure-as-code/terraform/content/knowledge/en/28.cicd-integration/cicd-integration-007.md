# Phân quyền riêng cho job plan và job apply khi nền tảng cho phép

Trong quy trình CI/CD cho Terraform, job `plan` và job `apply` có mục đích khác nhau nên cần danh tính và quyền hạn khác nhau. Job plan đọc state, truy vấn hạ tầng hiện tại và tạo bản kế hoạch thay đổi. Job apply thực hiện các thao tác tạo, cập nhật hoặc xóa tài nguyên, sau đó ghi state mới. Khi nền tảng hỗ trợ, hãy cấp cho plan một role chỉ đọc hạ tầng và cho apply một role có quyền thay đổi trong phạm vi được phê duyệt.

Tách quyền giúp giảm tác động nếu một pull request, runner hoặc bước kiểm tra bị xâm nhập. Mã nguồn chưa được tin cậy không nên có quyền triển khai. Một plan được review chỉ nên được áp dụng bởi job có quyền apply sau khi qua approval và policy gate.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, CI/CD kết nối các thay đổi HCL với quy trình plan/apply có kiểm soát. Bài thuộc chương **Tích hợp CI/CD**, tập trung vào ranh giới quyền giữa hai job, cách cấp credential ngắn hạn, quyền truy cập backend state, bảo vệ plan artifact, approval, xử lý plan cũ và các giới hạn khi nền tảng không hỗ trợ credential riêng cho từng giai đoạn.

## 1. Vì sao cần tách quyền plan và apply?

Terraform thực hiện nhiều thao tác khác nhau trong một quy trình triển khai:

- Đọc cấu hình, module và provider.
- Đọc state hiện tại từ backend.
- Refresh resource bằng cách gọi API đọc của provider.
- Đọc data source và các dependency bên ngoài.
- Tính toán thay đổi dự kiến và tạo plan.
- Sau khi được phê duyệt, gọi API để tạo, cập nhật hoặc xóa resource.
- Ghi state mới và giải phóng lock.

Một job chỉ tạo plan không cần quyền tạo hoặc xóa hạ tầng trong điều kiện thiết kế cho phép tách quyền. Job apply cần quyền thay đổi resource và cập nhật state. Nếu cả hai job dùng chung một role có quyền quản trị rộng, một bước kiểm tra source code hoặc plan bị khai thác có thể dẫn đến thay đổi trực tiếp hạ tầng.

### 1.1. Mục tiêu của từng job

| Job | Mục tiêu | Quyền chính |
|---|---|---|
| Plan | Đọc cấu hình, state và remote infrastructure; tính toán thay đổi | Đọc API provider, đọc state, thao tác lock theo backend |
| Policy/review | Đánh giá plan và kiểm tra quy tắc | Đọc plan artifact và policy metadata |
| Approval | Xác nhận thay đổi được phép triển khai | Quyền phê duyệt theo protected environment |
| Apply | Thực thi đúng plan đã được phê duyệt | Đọc API, thay đổi resource, đọc/ghi state và thao tác lock |

Plan job không nên có quyền provider để create/update/delete resource. Apply job không nên chạy trên mọi pull request; nó chỉ được kích hoạt sau khi plan đã được review và điều kiện triển khai được đáp ứng.

### 1.2. Ranh giới quyền cần tách

Có ít nhất ba mặt phẳng quyền:

1. **Provider permissions:** quyền gọi API của cloud hoặc dịch vụ mà Terraform quản lý.
2. **Backend permissions:** quyền đọc state, ghi state, tạo/xóa lock hoặc truy cập backend object.
3. **Pipeline permissions:** quyền đọc repository, nhận OIDC token, tải artifact, phê duyệt environment và khởi chạy job.

Tách provider role mà vẫn để plan job có quyền ghi/xóa resource thông qua một credential khác sẽ làm mất ý nghĩa của phân quyền. Tương tự, tách provider role nhưng cấp cho pull request quyền đọc/ghi state production vẫn tạo ra rủi ro lớn.

## 2. Xác định quyền cần thiết cho plan

Plan cần biết trạng thái hiện tại để tính toán hành động. Theo mặc định, Terraform refresh các resource đã quản lý và đọc data source cần thiết trước khi lập kế hoạch.

Plan role thường cần:

- Quyền đọc các resource thuộc phạm vi module hoặc stack.
- Quyền gọi API describe/list/get cần cho provider refresh.
- Quyền đọc data source mà cấu hình sử dụng.
- Quyền đọc state từ backend.
- Quyền lấy và giải phóng state lock theo cơ chế backend.
- Quyền giải mã state nếu backend dùng encryption key riêng.
- Quyền đọc các dependency bên ngoài mà plan cần tham chiếu.

Plan role không nên có:

- Quyền tạo, cập nhật hoặc xóa resource.
- Quyền thay đổi IAM policy hoặc role assignment.
- Quyền ghi secret value nếu plan không cần thao tác đó.
- Quyền xóa state hoặc thay đổi backend configuration.
- Quyền assume role quản trị không liên quan tới stack.

### 2.1. Plan không chỉ là đọc HCL

Một lệnh `terraform plan` có thể gọi provider để refresh resource và truy vấn data source. Ví dụ, module network có thể cần đọc VPC, subnet, route table và security group. Module compute có thể đọc image, subnet hoặc thông tin cluster.

Nếu một data source gọi API cần quyền đặc biệt, plan role cũng cần quyền đọc đó. Vì vậy, không thể suy ra đầy đủ quyền plan chỉ bằng cách đọc danh sách resource trong HCL; cần xét cả provider, data source, module và backend.

### 2.2. Plan có thể cần ghi lock metadata

Quyền đọc state và quyền ghi lock là hai việc khác nhau. Backend có thể cần plan job tạo, cập nhật hoặc xóa lock metadata để ngăn hai thao tác Terraform đồng thời trên cùng state.

Ví dụ với S3 backend sử dụng lock file, plan role có thể cần:

- Đọc object state.
- Đọc, tạo và xóa object lock file.
- Liệt kê đúng prefix trong bucket nếu backend cần.
- Giải mã state bằng KMS nếu được cấu hình.

Quyền ghi lock file không có nghĩa job được quyền ghi state object. Cần giới hạn resource ARN và prefix riêng cho state key và lock file. Backend khác có cơ chế lock khác; hãy cấp quyền theo đúng backend đang dùng.

### 2.3. Tránh giảm quyền plan bằng cách bỏ refresh mặc định

Không nên mặc định dùng `-refresh=false` chỉ để làm cho plan role có vẻ dễ cấp quyền hơn. Bỏ refresh có thể khiến plan không phản ánh thay đổi ngoài Terraform và tạo quyết định dựa trên state cũ.

Nếu cần plan offline cho một mục đích đặc biệt, phải ghi rõ giới hạn và không dùng nó thay cho plan triển khai thông thường trên môi trường thật.

## 3. Xác định quyền cần thiết cho apply

Apply job thực thi hành động đã được duyệt. Ngoài các quyền đọc mà provider cần để refresh và kiểm tra resource, apply role cần quyền thay đổi đúng loại resource trong đúng phạm vi.

Apply role thường cần:

- Create/update/delete cho resource được quản lý.
- Read/describe/list để provider xác minh trạng thái và hoàn tất thao tác.
- Quyền liên kết resource với IAM role hoặc service identity nếu cấu hình yêu cầu.
- Quyền cập nhật state backend.
- Quyền tạo và giải phóng lock.
- Quyền mã hóa/giải mã state nếu backend dùng KMS hoặc cơ chế tương đương.

Không cấp quyền quản trị toàn account chỉ vì một module cần tạo một số resource. Giới hạn action, resource ARN, tag condition, project, subscription, folder hoặc resource group khi dịch vụ hỗ trợ.

### 3.1. Hạn chế quyền nguy hiểm

Một số API action có tác động lớn dù chỉ xuất hiện trong một module nhỏ:

- Gán role hoặc policy cho principal khác.
- Tạo access key hoặc credential.
- Thay đổi trust relationship.
- Xóa database, volume hoặc bucket chứa dữ liệu.
- Sửa route, firewall hoặc security group.
- Thay đổi encryption key hoặc key policy.
- Xóa state object hoặc version backup.

Với quyền có thể cấp escalation như `iam:PassRole`, role assignment hoặc service account impersonation, chỉ cho phép các role đã xác định. Tránh wildcard trên toàn bộ role hoặc resource nếu không có lý do cụ thể.

### 3.2. Apply không được tự tạo lại plan sau approval mà không review

Khi dùng saved plan, apply job nên áp dụng chính artifact đã được review. Nếu apply job tạo một plan mới bằng credential hoặc input khác, thay đổi có thể không còn giống nội dung đã phê duyệt.

Nếu plan không còn hợp lệ, hãy tạo plan mới và yêu cầu review lại. Không âm thầm chuyển sang apply không có saved plan chỉ để pipeline hoàn tất.

## 4. Tách provider role khỏi backend role

Provider role quản lý resource trên cloud. Backend role quản lý state và lock. Hai vai trò có thể được cấp riêng, kể cả khi cùng được sử dụng trong một job.

Ví dụ:

| Danh tính | Plan job | Apply job |
|---|---|---|
| Provider plan role | Đọc remote resource và data source | Không cần |
| Provider apply role | Không cần | Đọc và thay đổi resource được duyệt |
| Backend plan role | Đọc state, thao tác lock | Không cần |
| Backend apply role | Không cần | Đọc/ghi state, thao tác lock |
| Artifact reader | Ghi plan artifact theo pipeline policy | Đọc đúng artifact được phê duyệt |

Một số nền tảng dùng một backend identity cố định hoặc quản lý state access thay cho việc cấp role riêng theo job. Khi đó, phải xem backend permission như một ranh giới riêng và bảo đảm các job không tin cậy không thể truy cập state production.

### 4.1. Ví dụ quyền cho S3 backend

Giả sử state object có key `network/terraform.tfstate` trong bucket state riêng và dùng lock file. Quyền có thể được giới hạn theo nguyên tắc:

| Tác vụ | Plan backend role | Apply backend role |
|---|---|---|
| Đọc state object | Có | Có |
| Ghi state object | Không | Có |
| Đọc lock file | Có | Có |
| Tạo lock file | Có | Có |
| Xóa lock file khi unlock | Có | Có |
| Liệt kê bucket | Chỉ prefix cần thiết | Chỉ prefix cần thiết |
| KMS decrypt | Có nếu state dùng KMS | Có |
| KMS Encrypt/GenerateDataKey | Có thể cần để ghi lock file nếu lock file dùng SSE-KMS; plan thuần không ghi state object | Có nếu backend dùng SSE-KMS cho state hoặc lock file |

Đây là mô hình khái niệm. Quyền chính xác phụ thuộc phiên bản Terraform, tùy chọn lock file, cấu hình workspace key, encryption và hành vi backend. Với backend dùng DynamoDB hoặc dịch vụ khác, lock permissions sẽ khác.

### 4.2. Không dùng chung một state role có quyền rộng cho mọi pipeline

Một role đọc/ghi toàn bộ bucket state có thể làm lộ hoặc phá hủy state của nhiều môi trường. Nên giới hạn:

- Bucket hoặc container dành riêng cho Terraform.
- Prefix hoặc key theo stack và môi trường.
- Quyền list theo prefix cần thiết.
- KMS key theo môi trường.
- Quyền đọc state tách khỏi quyền quản trị resource nếu nền tảng cho phép.

State chứa dữ liệu nội bộ và có thể chứa giá trị nhạy cảm. Không cấp quyền state chỉ vì người dùng có quyền đọc repository.

## 5. Cấp credential riêng cho từng job bằng OIDC hoặc dynamic credentials

Cách ưu tiên là để mỗi job nhận một credential ngắn hạn từ identity provider. Job plan nhận role chỉ đọc; job apply nhận role có quyền thay đổi sau khi được phê duyệt.

Luồng tổng quát:

```mermaid
flowchart TD
    A["Pull request hoặc commit được bảo vệ"]
    B["Plan job"]
    C["OIDC token của plan job"]
    D["Cloud IAM cấp plan role"]
    E["Terraform plan và policy checks"]
    F["Review và approval"]
    G["Apply job"]
    H["OIDC token của apply job"]
    I["Cloud IAM cấp apply role"]
    J["Terraform apply saved plan"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

OIDC token cần được ràng buộc với repository, branch, workflow, environment và audience phù hợp. Không cho job từ fork hoặc branch không được bảo vệ nhận apply role production.

### 5.1. Trust policy cho plan role và apply role

Có thể tạo hai trust relationship riêng:

- Plan role chỉ chấp nhận identity từ workflow/job plan được phép.
- Apply role chỉ chấp nhận identity từ protected environment hoặc job apply sau approval.
- Mỗi role giới hạn audience và subject claim.
- Apply role không được assume chỉ vì một commit tồn tại trong repository.
- Role production không chấp nhận token từ pull request không tin cậy.

Không chỉ dựa vào tên job. Cần ràng buộc claim mà identity provider thực sự ký và cloud IAM thực sự kiểm tra.

### 5.2. Credential ngắn hạn không thay thế kiểm soát pipeline

Một token chỉ sống vài phút vẫn có thể gây thiệt hại lớn nếu được cấp cho job không tin cậy với quyền rộng. Hãy kết hợp:

- Branch protection.
- Protected environment và approval.
- OIDC trust condition.
- Runner isolation.
- Permission tối thiểu cho từng job.
- Audit log và artifact provenance.

### 5.3. Truyền credential qua SDK chain

Provider thường có thể lấy credential từ environment hoặc SDK credential chain. Runner/platform thực hiện federation và cung cấp credential ngắn hạn cho job trước khi chạy Terraform.

Ví dụ provider AWS chỉ khai báo phạm vi và account mong đợi:

```hcl
provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]
}
```

Credential được cấp cho job thông qua OIDC federation và cơ chế credential chain của AWS SDK. HCL không cần chứa access key hoặc secret key. Cùng một cấu hình provider có thể được chạy bởi plan role hoặc apply role tùy credential mà nền tảng cấp cho job.

Với AzureRM và Google provider, sử dụng OIDC/Workload Identity Federation hoặc Application Default Credentials theo cơ chế được provider hỗ trợ. Không lưu client secret hay service account key trong source code.

## 6. Phân quyền theo nền tảng CI/CD

Mỗi nền tảng có cách biểu diễn job, environment, approval và OIDC khác nhau. Nguyên tắc không đổi: chỉ job apply được phê duyệt mới nhận credential có quyền thay đổi.

### 6.1. GitHub Actions hoặc nền tảng CI dùng OIDC

Một thiết kế workflow có thể chia thành:

- Job kiểm tra source: fmt, validate, lint và unit tests; không có cloud credential.
- Job plan: có quyền lấy OIDC token để assume plan role; lưu saved plan dưới dạng artifact hạn chế truy cập.
- Job policy: đọc plan artifact và đánh giá policy; không có provider mutation role.
- Job apply: chỉ chạy sau approval; nhận OIDC token khác và assume apply role.
- Job hậu kiểm: chạy health checks và ghi nhận kết quả.

Nếu nền tảng yêu cầu khai báo quyền cấp token ở workflow/job, chỉ cấp quyền OIDC cho job cần assume role. Không cấp quyền token cho toàn bộ workflow khi các job khác không cần.

### 6.2. GitLab CI, Azure Pipelines và các runner tương tự

Dùng workload federation hoặc service connection hỗ trợ OIDC nếu có. Tách service connection/role theo stage plan và apply. Protected branch, protected environment và approval rule phải ràng buộc job apply.

Nếu nền tảng chỉ cung cấp một service connection chung, xem xét tạo connection riêng với scope quyền khác nhau. Không cho job lint/test sử dụng connection có quyền apply.

### 6.3. HCP Terraform hoặc Terraform Enterprise

Một số nền tảng Terraform quản lý remote execution, workspace, approval và dynamic provider credentials. Nếu nền tảng hỗ trợ credential riêng cho plan và apply, cấu hình hai role hoặc hai credential profile tương ứng.

Nếu nền tảng chỉ cung cấp một credential cho toàn bộ run, không thể tuyên bố đã tách provider permission hoàn toàn chỉ bằng cách tạo hai stage hiển thị. Có thể dùng workspace, execution environment hoặc pipeline riêng nếu nền tảng hỗ trợ; nếu không, ghi rõ giới hạn và áp dụng các lớp kiểm soát thay thế như Sentinel/OPA, approval, workspace scope và giới hạn IAM.

Không đưa secret hoặc credential vào Terraform variable nếu nền tảng có dynamic credential integration phù hợp.

## 7. Bảo vệ saved plan giữa hai job

Saved plan là đầu vào của apply job. Nó cần được xem như artifact nhạy cảm vì có thể chứa giá trị cấu hình, input và dữ liệu mà Terraform đã tính toán.

Quy trình cơ bản:

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

Sau review và approval:

```shell
terraform apply tfplan
```

Apply với saved plan thực hiện các hành động trong plan đã lưu thay vì tự tạo plan tương tác mới. Job apply cần dùng đúng artifact được tạo từ commit và cấu hình đã review.

### 7.1. Metadata cần gắn với plan artifact

Mỗi plan artifact nên gắn với:

- Commit SHA và pull request hoặc release ID.
- Terraform CLI version.
- Provider lock file và module source/ref.
- Workspace và backend key.
- Môi trường và cloud account/project.
- Plan job run ID.
- Thời điểm tạo plan.
- Policy evaluation và approval record.
- Checksum hoặc provenance của artifact.

Các metadata này giúp xác nhận apply job đang dùng đúng plan. Không dùng artifact chỉ dựa trên tên file như `tfplan` nếu có thể tải nhầm từ một pipeline hoặc commit khác.

### 7.2. Bảo vệ nội dung plan

Plan file có thể chứa dữ liệu nhạy cảm, ngay cả khi CLI che một số giá trị. Vì vậy:

- Lưu artifact trong kho có access control.
- Chỉ cho apply job và reviewer được phép tải.
- Không đính kèm plan vào ticket hoặc log công khai.
- Đặt retention ngắn theo nhu cầu review.
- Không commit plan vào Git.
- Không chia sẻ plan JSON rộng rãi.
- Xóa artifact theo chính sách sau khi triển khai hoặc hết hạn.

### 7.3. Kiểm tra tính toàn vẹn và nguồn gốc

Apply job cần xác nhận artifact đến từ đúng pipeline run và commit đã được phê duyệt. Có thể dùng checksum, artifact attestation hoặc tính năng provenance của CI platform.

Checksum giúp phát hiện artifact bị thay đổi, nhưng không chứng minh nội dung plan an toàn. Review và policy gate vẫn cần thiết.

## 8. Xử lý plan hết hạn hoặc không còn hợp lệ

Plan phản ánh state và remote infrastructure tại thời điểm tạo. Trong lúc chờ approval, một người hoặc pipeline khác có thể apply, state có thể thay đổi, hoặc resource bên ngoài có thể drift.

Nếu state serial hoặc lineage không còn phù hợp, Terraform có thể từ chối apply saved plan. Ngay cả khi apply được, plan cũ có thể không còn đại diện cho thay đổi mà người review đã thấy.

Khi plan không còn hợp lệ:

1. Dừng apply artifact cũ.
2. Lấy state và remote infrastructure mới nhất.
3. Tạo plan mới bằng plan role.
4. Chạy lại policy checks.
5. Review lại các hành động mới.
6. Yêu cầu approval mới nếu nội dung thay đổi.
7. Chỉ sau đó mới chạy apply role.

Không tự động tạo plan mới và apply ngay bằng apply role khi artifact cũ thất bại. Điều đó bỏ qua bước review.

### 8.1. Concurrency và state lock

Dùng CI concurrency group hoặc cơ chế queue để tránh nhiều pipeline cùng apply vào một state. State locking của backend giúp điều phối thao tác Terraform, nhưng không thay thế branch protection, pipeline queue hoặc kiểm soát các công cụ bên ngoài.

Plan job cũng có thể cần lock trong thời gian refresh/plan. Không tắt locking chỉ để cho phép nhiều job chạy song song trên cùng state.

## 9. Policy gate và approval trước apply

Approval cần gắn với nội dung thay đổi cụ thể. Người phê duyệt phải xem plan và đánh giá các hành động rủi ro.

Các policy có thể chặn:

- Xóa hoặc replace resource chứa dữ liệu.
- Tạo public endpoint hoặc storage công khai.
- Security group mở cổng quản trị từ mọi địa chỉ.
- IAM role có quyền rộng hoặc trust policy không giới hạn.
- Thay đổi encryption, backup hoặc retention.
- Thay đổi backend, state key hoặc workspace.
- Thay đổi ngoài phạm vi module hoặc ticket.

Policy-as-code có thể được triển khai bằng Sentinel, OPA hoặc công cụ tương đương. Policy cần được kiểm thử với plan mẫu để tránh false positive và phải có quy trình exception được phê duyệt.

### 9.1. Phân biệt approval và quyền apply

Approval là quyết định trong pipeline. Nó không tự giới hạn quyền API của cloud. Apply role vẫn phải có IAM policy giới hạn phạm vi resource và action.

Tương tự, role apply không nên được cấp cho reviewer chỉ vì người đó có quyền approve. Pipeline chịu trách nhiệm chuyển từ approval thành job nhận credential đúng thời điểm.

### 9.2. Bằng chứng cần lưu

Với mỗi lần apply, lưu:

- Commit và pull request/release.
- Saved plan identifier/checksum.
- Policy result.
- Người phê duyệt và thời điểm.
- OIDC subject hoặc role được assume.
- Workspace, backend và môi trường.
- Kết quả apply và hậu kiểm.

Không lưu token hoặc secret value trong audit record. Chỉ lưu danh tính, role, request ID và thông tin truy nguyên cần thiết.

## 10. Ví dụ ma trận quyền theo job

Một ma trận tham khảo cho stack cloud có remote backend:

| Năng lực | Source checks | Plan | Policy review | Apply |
|---|---:|---:|---:|---:|
| Đọc repository | Có | Có | Không nhất thiết | Có |
| Lấy OIDC token cloud | Không | Có | Không | Có sau approval |
| Đọc provider resource | Không | Có | Không | Có |
| Tạo/cập nhật/xóa provider resource | Không | Không | Không | Có trong scope |
| Đọc backend state | Không | Có | Không | Có |
| Tạo/xóa backend lock | Không | Có | Không | Có |
| Ghi state object | Không | Không | Không | Có |
| Đọc saved plan | Không | Có thể tạo | Có | Có |
| Phê duyệt deployment | Không | Không | Theo vai trò | Không |
| Ghi kết quả audit | CI metadata | Có | Có | Có |

Ma trận cần được điều chỉnh theo backend và nền tảng. Ví dụ, một hệ thống remote execution có thể quản lý state access thay cho việc CI job trực tiếp đọc object. Một số policy engine chạy bên trong nền tảng Terraform và không cần cấp quyền cloud.

## 11. Các lỗi thường gặp khi tách quyền

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Plan job bị AccessDenied khi refresh | Thiếu quyền describe/list hoặc data source read | Bổ sung đúng API read và resource scope |
| Plan không lấy được state | Backend role thiếu quyền đọc state | Cấp quyền đọc đúng key và kiểm tra workspace |
| Plan không tạo được lock | Thiếu quyền ghi/xóa lock metadata | Bổ sung lock permissions riêng cho backend |
| Apply tạo resource được nhưng không lưu state | Backend role thiếu quyền ghi state | Cấp state write cho apply role và kiểm tra KMS |
| Plan role có thể xóa resource | Provider policy có quyền mutation quá rộng | Loại bỏ create/update/delete và audit role |
| Apply role không đọc được data source | Chỉ cấp quyền mutation, thiếu quyền read | Giữ các quyền đọc cần thiết cho apply |
| Apply job dùng nhầm plan artifact | Artifact không gắn commit/run ID | Ràng buộc provenance và checksum |
| Apply bị từ chối vì state đã đổi | Plan stale hoặc pipeline khác đã apply | Tạo plan mới và review lại |
| PR từ fork nhận production role | OIDC trust policy quá rộng | Giới hạn repository, branch, audience và environment |
| Plan và apply dùng chung quyền quản trị | Pipeline credential không được tách | Tạo role/credential riêng hoặc ghi nhận giới hạn nền tảng |
| Backend state bị đọc bởi reviewer không cần thiết | Dùng chung role state với role artifact | Tách backend identity khỏi quyền đọc plan |
| Hai apply chạy đồng thời | Thiếu queue/concurrency và lock | Dùng pipeline concurrency cùng backend locking |

## 12. Quy trình triển khai phân quyền plan/apply

Có thể triển khai theo trình tự:

1. **Liệt kê các mặt phẳng quyền:** provider, backend, pipeline, artifact và approval.
2. **Xác định phạm vi stack:** account/project, workspace, backend key, provider và resource.
3. **Thiết kế plan role:** chỉ đọc provider resources, đọc state và thao tác lock cần thiết.
4. **Thiết kế apply role:** quyền đọc và mutation tối thiểu, ghi state, thao tác lock.
5. **Thiết kế trust policy:** chỉ nhận OIDC token từ job, branch và environment được phép.
6. **Cấu hình credential ngắn hạn:** runner nhận role phù hợp tại thời điểm chạy job.
7. **Tổ chức pipeline:** source checks, plan, policy/review, approval và apply.
8. **Bảo vệ plan artifact:** ràng buộc commit, run, workspace, checksum và retention.
9. **Kiểm soát concurrency:** một state không có nhiều apply đồng thời.
10. **Kiểm thử quyền:** xác nhận plan đọc được nhưng không mutation; apply chỉ mutation trong scope.
11. **Diễn tập lỗi:** thử token sai subject, plan stale, thiếu lock permission và apply bị từ chối.
12. **Audit và rà soát:** theo dõi role assumption, API actions, state access và approval.

## Checklist

- [ ] Đã tách provider permissions, backend permissions và pipeline permissions.
- [ ] Plan role chỉ có quyền đọc provider resource cần thiết.
- [ ] Plan role có quyền đọc state và thao tác lock theo backend.
- [ ] Plan role không có quyền create/update/delete resource.
- [ ] Apply role có quyền đọc cần thiết và mutation trong đúng resource scope.
- [ ] Apply role có quyền ghi state và thao tác lock.
- [ ] Quyền IAM escalation như PassRole/role assignment được giới hạn.
- [ ] OIDC trust policy giới hạn issuer, audience, repository, branch và environment.
- [ ] Job kiểm tra source không nhận cloud credential.
- [ ] Apply chỉ chạy sau policy gate và approval.
- [ ] Apply dùng saved plan artifact đã được review.
- [ ] Artifact gắn commit, run ID, workspace và checksum/provenance.
- [ ] Plan và state được bảo vệ như dữ liệu nhạy cảm.
- [ ] Plan stale phải được tạo lại và review lại.
- [ ] Concurrency và state locking được cấu hình.
- [ ] Đã kiểm tra quyền plan thất bại khi thử mutation.
- [ ] Đã kiểm tra apply không thể thay đổi resource ngoài phạm vi.
- [ ] Có audit record cho role, actor, approval và kết quả apply.
- [ ] Đã ghi nhận rõ giới hạn nếu nền tảng không hỗ trợ credential riêng cho plan/apply.

## Tài liệu tham khảo

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform: State Backends](https://developer.hashicorp.com/terraform/language/state/backends)
- [Terraform: S3 Backend](https://developer.hashicorp.com/terraform/language/backend/s3)
- [Terraform: Remote Operations](https://developer.hashicorp.com/terraform/cloud-docs/run/remote-operations)
- [Terraform: Dynamic Provider Credentials](https://developer.hashicorp.com/terraform/cloud-docs/dynamic-provider-credentials)
- [GitHub Actions: OpenID Connect](https://docs.github.com/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect)
- [GitLab CI/CD: OIDC authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/)
