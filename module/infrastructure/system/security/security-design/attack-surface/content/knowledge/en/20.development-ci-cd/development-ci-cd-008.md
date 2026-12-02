# Infrastructure as code: bề mặt tấn công của hạ tầng được quản lý bằng mã

**Infrastructure as code (IaC)** là cách mô tả, cấp phát và quản lý hạ tầng bằng tệp cấu hình, mã nguồn và pipeline tự động. Thay vì tạo thủ công từng máy chủ, mạng, danh tính, database, bucket hoặc policy trên giao diện cloud, đội ngũ khai báo trạng thái mong muốn rồi dùng công cụ để lập kế hoạch và áp dụng thay đổi. Các hệ sinh thái thường gặp gồm Terraform/OpenTofu, AWS CloudFormation/CDK, Azure ARM/Bicep, Google Cloud deployment tooling, Pulumi và các công cụ tự động hóa cấu hình như Ansible.

IaC giúp thay đổi hạ tầng có thể review, lặp lại và truy vết. Tuy nhiên, mã IaC có thể tạo ra quyền truy cập, đường mạng và kho dữ liệu ở quy mô lớn. Một thay đổi sai có thể mở bucket ra Internet, cấp quyền quản trị rộng, tắt logging, tạo secret trong state hoặc thay đổi firewall trên nhiều môi trường. Pipeline có quyền apply cũng là một đường vào control plane cloud. Nếu repository, module, provider, state backend hoặc CI identity bị chiếm, attacker có thể biến một commit thành thay đổi hạ tầng thực tế.

Trong quản lý development và CI/CD attack surface, cần kiểm kê mã IaC, module/provider phụ thuộc, state và plan artifact, danh tính pipeline, runner, policy kiểm tra, approval, cloud account/project, tài nguyên được quản lý và quy trình phát hiện drift. Mục tiêu là bảo đảm mọi thay đổi hạ tầng có nguồn gốc tin cậy, được kiểm tra và phê duyệt, chỉ có quyền cần thiết, có thể truy vết và được phục hồi theo kế hoạch.

## IaC hoạt động như thế nào?

Một workflow IaC thường gồm mã khai báo, provider hoặc API adapter, state lưu ánh xạ giữa cấu hình với tài nguyên thật, plan mô tả thay đổi dự kiến và thao tác apply gửi thay đổi đến control plane của nền tảng.

~~~mermaid
flowchart LR
    DEV[Developer] --> REPO[Version-controlled IaC]
    REPO --> REVIEW[Pull request and review]
    REVIEW --> CI[CI runner]
    CI --> SCAN[Lint, validate, secret and IaC scan]
    SCAN --> POLICY[Policy as code]
    POLICY --> PLAN[Plan / change set]
    PLAN --> APPROVAL[Protected approval]
    APPROVAL --> APPLY[Apply identity]
    APPLY --> CLOUD[Cloud control plane]
    CLOUD --> RESOURCES[Network, compute, data and IAM]
    STATE[(Remote state)] <--> CI
    STATE <--> APPLY
    CLOUD --> DRIFT[Drift detection]
    DRIFT --> REPO
    CI --> EVIDENCE[Logs, artifact and provenance]
    APPLY --> EVIDENCE
~~~

Đây là mô hình khái quát. CloudFormation change set, Bicep what-if, Terraform plan và các cơ chế tương tự có chi tiết khác nhau. Điểm chung là mã nguồn và pipeline có khả năng tác động đến hạ tầng thật, còn state/plan và credential của pipeline là tài sản nhạy cảm cần bảo vệ.

### Các thành phần chính

- **IaC source:** file cấu hình, template, script, biến, module và policy.
- **Module/component:** phần cấu hình có thể tái sử dụng, nội bộ hoặc từ registry bên ngoài.
- **Provider/plugin:** thành phần giao tiếp với cloud API hoặc nền tảng đích.
- **State:** dữ liệu ánh xạ resource trong cấu hình với tài nguyên được quản lý, có thể chứa thuộc tính nhạy cảm.
- **Plan/change set:** mô tả thay đổi sẽ được thực hiện, có thể chứa giá trị nhạy cảm và thông tin hạ tầng.
- **Pipeline/runner:** môi trường chạy validate, scan, plan, approval và apply.
- **Identity/credential:** danh tính và quyền mà runner dùng để đọc state hoặc thay đổi cloud.
- **Policy as code:** quy tắc chặn hoặc yêu cầu phê duyệt cho cấu hình không phù hợp.
- **Cloud control plane:** API quản lý resource, IAM, network, storage, database và logging.
- **Drift detection:** so sánh trạng thái thực tế với trạng thái được khai báo/quản lý.

## Vì sao IaC thuộc attack surface?

IaC không chỉ mô tả máy chủ. Nó có thể tạo hoặc sửa các ranh giới bảo mật:

- **Identity and access:** IAM role, service account, trust policy, key, permission và workload identity.
- **Network exposure:** VPC/VNet, route, firewall, security group, load balancer, private endpoint và DNS.
- **Data protection:** bucket, database, encryption key, backup, snapshot và retention.
- **Logging and monitoring:** audit trail, log sink, alert, metric và quyền truy cập log.
- **Compute and runtime:** VM, container cluster, serverless function, image, metadata service và bootstrap script.
- **Secrets and configuration:** secret manager, parameter store, environment variable và deployment config.
- **Supply chain:** module, provider, plugin, package, container image và script bên ngoài.
- **Change authority:** repository permission, branch protection, CI workflow, runner identity và approval.

Một file IaC có thể trông như cấu hình đơn giản nhưng khi apply lại tạo nhiều resource và quyền liên kết. Vì vậy, đánh giá phải lần theo tác động cuối cùng trên cloud API và dữ liệu, không chỉ đọc từng dòng cấu hình.

## Ranh giới tin cậy trong IaC workflow

Các ranh giới cần nhận diện:

| Ranh giới | Dữ liệu hoặc quyền đi qua | Rủi ro |
|---|---|---|
| Developer workstation → repository | Code, credential, commit và review | Secret bị commit, tài khoản developer bị chiếm |
| Repository → CI runner | Source, workflow, dependency và script | Code không tin cậy chạy trong runner có quyền |
| Runner → module/provider registry | Plugin, module và package | Dependency bị thay thế hoặc tải từ nguồn giả |
| Runner → state backend | State, lock và credential | Đọc/sửa state, lộ secret hoặc phá hỏng state |
| Plan → reviewer/approval | Proposed change và plan artifact | Reviewer không thấy tác động hoặc plan bị thay sau review |
| Apply runner → cloud control plane | Short-lived identity và API request | Pipeline có quyền quá rộng hoặc bị điều khiển |
| IaC → provisioner/external program | Shell command, file và network | Thực thi lệnh hoặc truy cập mạng ngoài dự kiến |
| Cloud control plane → resource | IAM, network, storage và configuration | Tạo public exposure hoặc privilege escalation |
| Actual cloud state → drift workflow | Resource thay đổi ngoài repository | Cấu hình không được review hoặc bị ghi đè sai |

Không nên giả định mọi bước trong workflow đều tin cậy như nhau. Ví dụ, pull request từ fork có thể chứa workflow hoặc module đã sửa; runner xử lý nó không nên tự động nhận credential production. Tương tự, người có quyền sửa workflow và người phê duyệt apply có thể tạo thành một đường kiểm soát tập trung nếu không có separation of duties.

## Repository, module và provider supply chain

### Bảo vệ repository IaC

Repository IaC thường là nguồn sự thật cho hạ tầng. Quyền ghi vào repository có thể tương đương quyền đề xuất thay đổi mạng, IAM hoặc dữ liệu production.

Kiểm soát:

- Dùng branch protection và yêu cầu review cho nhánh triển khai.
- Yêu cầu code owner hoặc reviewer có chuyên môn cho thư mục IAM, network, data và security policy.
- Không cho một người tự sửa, tự phê duyệt và tự apply thay đổi nhạy cảm.
- Bật secret scanning và kiểm tra commit history; xóa secret khỏi file không làm secret đã lộ mất hiệu lực.
- Giới hạn quyền admin, bot token và deploy key.
- Bắt buộc MFA chống phishing cho tài khoản có quyền ghi hoặc quản trị.
- Giữ workflow CI trong phạm vi được review; hạn chế quyền sửa file pipeline.
- Gắn commit, pull request, reviewer và release với bằng chứng triển khai.
- Không dùng nhánh hoặc tag có thể bị di chuyển làm định danh duy nhất cho release quan trọng.

### Module và provider bên ngoài

Module có thể tạo nhiều resource và quyền hơn phần gọi module nhìn thấy. Provider là mã thực thi trong môi trường runner, có thể gửi API request bằng credential của pipeline. Một dependency bị thay thế có thể tác động trực tiếp đến cloud account.

Nguyên tắc:

1. Chỉ dùng registry hoặc source được tổ chức tin cậy và có owner.
2. Pin version của module; với Git source, ưu tiên commit SHA bất biến thay cho branch trôi nổi.
3. Khai báo constraint provider có kiểm soát và commit lock file của provider khi công cụ hỗ trợ.
4. Xem xét checksum/signature/provenance theo khả năng của registry và hệ sinh thái.
5. Review source, release note, permission và script đi kèm trước khi nâng version.
6. Scan dependency và theo dõi advisory bảo mật.
7. Không tải module/provider tùy ý từ URL do input hoặc ticket cung cấp.
8. Dùng private registry/mirror khi cần kiểm soát nguồn và tính sẵn sàng.
9. Loại bỏ dependency không còn sử dụng.

Với Terraform, file .terraform.lock.hcl ghi nhận lựa chọn provider và checksum để các lần init nhất quán hơn; nó không tự pin version của mọi module. Module cần được pin riêng bằng version hoặc source ref. Lock file cũng không chứng minh provider an toàn; vẫn cần kiểm soát nguồn và cập nhật có review.

### Provisioner, script và external data source

Một số IaC tool cho phép chạy script hoặc gọi chương trình bên ngoài. Trong Terraform, local-exec và remote-exec provisioner có thể chạy lệnh trong quá trình apply; external data source có thể gọi chương trình khi cần đọc dữ liệu. Những tính năng này mở thêm bề mặt thực thi:

- Lệnh shell có thể bị ảnh hưởng bởi interpolation hoặc dữ liệu đầu vào không tin cậy.
- Script có thể đọc environment, file credential hoặc metadata của runner.
- Chương trình bên ngoài có thể gọi network hoặc cloud API ngoài phạm vi dự kiến.
- Provisioner có thể không idempotent và làm trạng thái thực tế khó dự đoán.
- Một module có thể che giấu script chạy với quyền của pipeline.

Ưu tiên resource/provider native thay cho provisioner khi có thể. Nếu cần script, review nội dung, pin dependency, giới hạn network và filesystem, truyền tham số an toàn, không nối input vào shell command và chạy trên runner cô lập. Không cho PR không tin cậy thực thi script với credential production.

## State backend: tài sản cần bảo vệ

State lưu thông tin để công cụ biết resource nào thuộc quyền quản lý và thuộc tính của chúng. State có thể chứa hostname nội bộ, account ID, network topology, resource identifier, user data, connection detail và secret tùy provider/resource.

### Vì sao state nhạy cảm?

- Có thể chứa password, token hoặc secret được cung cấp qua resource argument/data source.
- Có thể tiết lộ tên resource, subnet, private endpoint, role và cấu trúc môi trường.
- Nếu bị sửa, state có thể khiến công cụ liên kết nhầm resource hoặc đề xuất thay đổi sai.
- Nếu bị xóa hoặc rollback sai version, pipeline có thể mất khả năng quản lý an toàn.
- Nếu nhiều workspace chia sẻ quyền state rộng, người đọc một state có thể thấy dữ liệu môi trường khác.

Thuộc tính được đánh dấu sensitive thường được che trong một số output giao diện, nhưng giá trị vẫn có thể tồn tại trong state hoặc plan. Không coi sensitive flag là encryption hoặc cơ chế ngăn lưu trữ secret.

### Bảo vệ remote state

- Dùng backend remote được hỗ trợ và bảo vệ bằng encryption at rest.
- Bảo vệ kết nối bằng TLS và xác minh endpoint.
- Cấp quyền đọc/ghi state theo workspace/environment và pipeline identity.
- Tách state production khỏi development bằng backend, account/project hoặc ranh giới quyền phù hợp.
- Bật versioning/recovery nếu backend hỗ trợ và bảo vệ cả các phiên bản cũ.
- Bật locking/concurrency control để tránh nhiều writer cùng lúc.
- Theo dõi truy cập, download, update, delete và thay đổi policy của state store.
- Giới hạn retention và xử lý bản backup theo cùng mức bảo vệ.
- Không chia sẻ state file qua chat, email hoặc artifact công khai.
- Không commit state, plan file hoặc thư mục làm việc có chứa cache/credential vào repository.

State locking ngăn một số cập nhật đồng thời; nó không xác thực người dùng, không mã hóa dữ liệu và không thay thế authorization ở backend.

### State recovery

Khi state bị hỏng hoặc bị sửa, không tự xóa state rồi chạy apply để “làm lại”. Trước tiên cần xác định backend, workspace, version cuối cùng còn tin cậy, thay đổi cloud đã xảy ra và các lock còn tồn tại. Dùng quy trình recovery có review, backup và người chịu trách nhiệm. Nếu resource thực tế đã thay đổi ngoài state, cần reconcile/import theo công cụ và quy trình chính thức thay vì đoán mapping.

## Plan file và change set

Plan hoặc change set là bằng chứng về thay đổi dự kiến và là đầu vào cho approval. Nó có thể chứa giá trị nhạy cảm, tên resource, địa chỉ nội bộ và chi tiết quyền.

Kiểm soát:

- Tạo plan từ commit đã review và workspace/environment xác định.
- Lưu plan artifact trong nơi có ACL, encryption, retention và audit.
- Không đăng plan JSON đầy đủ vào log công khai hoặc comment PR nếu có secret/resource detail.
- Rà soát cả create, update, replace, delete, IAM change, network exposure và data policy.
- Yêu cầu approval riêng cho production và thay đổi có tác động lớn.
- Gắn approval với đúng commit, state/workspace, biến đầu vào, policy result và plan artifact.
- Bảo vệ tính toàn vẹn của artifact giữa plan và apply.
- Đặt thời hạn cho plan; tạo lại nếu code, state hoặc điều kiện môi trường đã thay đổi.
- Không apply plan cũ chỉ vì đã được phê duyệt trước đó.

Với Terraform, saved plan có thể chứa thông tin nhạy cảm và cần được bảo vệ tương tự state. Lệnh hiển thị plan ở dạng JSON cũng có thể làm lộ giá trị. Cần redaction trước khi chia sẻ, và không giả định trường sensitive đã bị loại khỏi artifact.

## CI/CD identity và quyền cloud

Pipeline thường cần đọc state, truy vấn cloud để lập plan và có thể tạo/sửa/xóa resource khi apply. Nếu dùng một credential quản trị dài hạn cho mọi bước, bất kỳ workflow hoặc dependency nào bị chiếm cũng có thể có quyền tương đương.

### Tách quyền theo giai đoạn

| Giai đoạn | Quyền nên có | Quyền cần tránh |
|---|---|---|
| Lint/format | Đọc repository và chạy tool cục bộ | Cloud credential |
| Validate/unit test | Đọc code, dependency đã pin và fixture | Quyền ghi cloud hoặc đọc state production |
| IaC security scan | Đọc cấu hình và plan đã redaction phù hợp | Secret production không cần thiết |
| Plan | Quyền đọc tài nguyên/API cần thiết và state tương ứng | Quyền apply rộng nếu không cần |
| Apply | Quyền thay đổi đúng account/project và resource scope | Quyền quản trị toàn tổ chức không giới hạn |
| Drift detection | Quyền đọc trạng thái thực tế và state | Quyền tự sửa mọi resource nếu workflow chỉ báo cáo |
| Break-glass | Quyền khẩn cấp theo incident và thời hạn | Credential dùng thường xuyên hoặc không audit |

Một số provider cần quyền đọc bổ sung để lập plan; cần xác định theo API thực tế. Apply role nên được cấp theo environment và workload. Khi nền tảng hỗ trợ, dùng workload identity federation/OIDC để cấp token ngắn hạn thay cho access key tĩnh.

### Giới hạn trust của OIDC federation

OIDC không tự làm pipeline an toàn. Trust policy cần ràng buộc issuer, audience và claims như repository, organization, branch/tag, workflow hoặc protected environment theo khả năng nền tảng. Không cho mọi workflow hoặc mọi branch trong tổ chức đổi token thành role production. Quyền của token phải giới hạn theo account/project và mục đích.

### Runner isolation

- Ưu tiên runner ephemeral hoặc được tái tạo sạch giữa job.
- Không dùng chung workspace có thể đọc artifact hoặc credential của job khác.
- Tách runner production apply khỏi runner xử lý PR không tin cậy.
- Giới hạn outbound network theo nhu cầu của provider/registry.
- Không chạy job đặc quyền trong Docker/container mode có quyền host không cần thiết.
- Xóa workspace, credential cache và temporary file sau job.
- Hạn chế quyền của runner service account trên chính máy runner.
- Ghi nhận image/version của runner và toolchain.

Pull request từ fork hoặc contributor không tin cậy có thể sửa workflow, script và module. Không cấp secret production hoặc cloud write identity cho job chạy code chưa được review.

## Pipeline an toàn: plan, review và apply

Một pipeline có thể tổ chức theo trình tự:

1. Kiểm tra nguồn commit, branch protection và người review.
2. Chạy format, syntax validation và unit test cho module.
3. Quét secret, dependency, IaC misconfiguration và license theo policy.
4. Khởi tạo provider/module từ nguồn đã pin và xác minh lock/checksum.
5. Tạo plan với identity có quyền phù hợp.
6. Chạy policy-as-code trên source và plan.
7. Hiển thị summary thay đổi đã redaction để reviewer đánh giá.
8. Yêu cầu approval phù hợp với environment và mức rủi ro.
9. Apply đúng plan artifact đã được phê duyệt bằng identity giới hạn.
10. Kiểm tra post-deploy, audit event, security posture và drift.

~~~mermaid
flowchart TD
    PR[Pull request] --> TRUST{Trusted source and protected branch?}
    TRUST -->|No| SAFE[Unprivileged validation only]
    TRUST -->|Yes| CHECK[Format, validate, tests and scans]
    SAFE --> CHECK
    CHECK -->|Fail| BLOCK[Block and report]
    CHECK -->|Pass| PLAN[Plan with read-scoped identity]
    PLAN --> POLICY[Policy evaluation]
    POLICY -->|Deny| BLOCK
    POLICY -->|Pass| REVIEW[Review exact change summary]
    REVIEW --> APPROVE{Required approval?}
    APPROVE -->|No| BLOCK
    APPROVE -->|Yes| APPLY[Apply approved artifact]
    APPLY --> VERIFY[Post-deploy verification and audit]
    VERIFY --> DRIFT[Drift and exposure monitoring]
~~~

Pipeline không nên chỉ dựa vào một lệnh scan. Format/validate giúp phát hiện lỗi cú pháp hoặc cấu trúc; IaC scanner tìm pattern rủi ro; policy-as-code kiểm soát yêu cầu tổ chức; review con người đánh giá ngữ cảnh và tác động; post-deploy kiểm tra trạng thái thực tế.

## Policy as code và guardrail

Policy-as-code biến yêu cầu bảo mật thành quy tắc tự động đánh giá source hoặc plan. Ví dụ:

- Không tạo storage công khai nếu chưa có exception được duyệt.
- Không mở SSH/RDP hoặc management port ra Internet.
- Không cấp wildcard admin permission cho workload thông thường.
- Database production phải bật encryption, backup và audit phù hợp.
- Workload Internet-facing phải có TLS và logging.
- Không cho resource production dùng image hoặc module chưa được phê duyệt.
- Không cho thay đổi IAM trust policy hoặc key policy nếu thiếu reviewer chuyên trách.
- Không cho tắt logging, encryption hoặc public access block mà không có exception.

Policy nên:

- Có owner, version và test case.
- Có rule deny rõ ràng cho cấu hình bị cấm.
- Có exception gắn ticket, người duyệt, phạm vi và expiry.
- Áp dụng nhất quán giữa source scan, plan review và post-deploy control khi phù hợp.
- Tránh false positive khiến đội ngũ tìm cách bypass.
- Ghi lý do deny và remediation có thể thực hiện.
- Có quy trình cập nhật khi nền tảng hoặc yêu cầu thay đổi.

Policy scan không chứng minh toàn bộ hệ thống an toàn. Một resource có cấu hình đúng vẫn có thể bị truy cập qua IAM, network path hoặc ứng dụng khác. Cần kết hợp policy với kiến trúc và runtime monitoring.

## Secure-by-default cho cloud resource

### Identity và permission

- Tạo role riêng cho service và environment.
- Dùng action/resource scope cụ thể thay vì wildcard.
- Giới hạn trust relationship và điều kiện assume role.
- Tránh long-lived access key; ưu tiên workload identity.
- Không cấp quyền tạo role, policy hoặc credential cho workload nếu không cần.
- Tách quyền quản trị identity khỏi quyền deploy application.
- Kiểm soát service account token và metadata endpoint.

### Network

- Mặc định private; chỉ công bố public endpoint khi có lý do và owner.
- Dùng security group/firewall theo nguồn, đích và port cụ thể.
- Hạn chế management port và egress không cần thiết.
- Tách subnet/zone và environment theo trust boundary.
- Kiểm tra route, peering, transit gateway, NAT và private endpoint.
- Không giả định private subnet đồng nghĩa không thể bị truy cập.
- Bảo vệ DNS, load balancer, ingress và API gateway.

### Storage và database

- Chặn public access mặc định.
- Bật encryption at rest và TLS in transit.
- Dùng KMS key và key policy phù hợp với data classification.
- Bật versioning/backup/retention khi cần và kiểm soát quyền xóa.
- Không lưu secret trong user data, tag, output hoặc log.
- Giới hạn bucket/container/database permission theo workload.
- Tách backup identity khỏi runtime identity.

### Logging và recovery

- Bật audit log cho control plane và data access quan trọng.
- Gửi log đến nơi lưu trữ độc lập, hạn chế quyền sửa/xóa.
- Thiết lập retention và alert cho IAM/network/storage change.
- Kiểm tra backup restore, key recovery và disaster recovery.
- Không để pipeline có quyền tắt hoặc xóa bằng chứng mà không có guardrail.

## Ví dụ Terraform: tạo bucket riêng tư và bắt buộc TLS

Ví dụ dưới đây minh họa một bucket lưu artifact nội bộ. Nó bật public access block, versioning, encryption at rest và policy từ chối request không dùng TLS.

~~~hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "org-prod-build-artifacts-example"

  # Không bật force_destroy cho bucket production.
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket                  = aws_s3_bucket.artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_policy" "require_tls" {
  bucket = aws_s3_bucket.artifacts.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource = [
        aws_s3_bucket.artifacts.arn,
        "${aws_s3_bucket.artifacts.arn}/*"
      ]
      Condition = {
        Bool = {
          "aws:SecureTransport" = "false"
        }
      }
    }]
  })
}
~~~

Đây là ví dụ cấu hình minh họa; cần kiểm tra version AWS provider, naming convention, ownership, logging, lifecycle/retention và yêu cầu mã hóa của tổ chức. Với dữ liệu nhạy cảm, có thể cần customer-managed KMS key, key policy, access logging hoặc Object Lock theo yêu cầu. Bucket policy chỉ là một lớp; IAM identity policy, organization policy, access point và cấu hình tài khoản vẫn có thể ảnh hưởng quyền truy cập. Không đưa dữ liệu thật hoặc secret vào tên bucket, tag hay output.

## Secret trong IaC và runtime configuration

IaC thường cần tham chiếu secret để tạo integration, database hoặc service. Cách đưa secret vào cấu hình quyết định secret xuất hiện ở đâu.

Không nên:

- Hardcode password, token, API key hoặc private key trong .tf, YAML, JSON, template hay script.
- Đặt secret trong default variable, tfvars được commit, output hoặc tag.
- Truyền secret qua command-line argument nếu process list hoặc log có thể lộ.
- In environment hoặc toàn bộ plan để debug.
- Lưu secret trong user data hoặc cloud-init nếu có thể đọc từ metadata/config.
- Dùng data source lấy plaintext secret vào Terraform state nếu không cần.
- Dùng cùng một secret cho nhiều account, service và environment.

Nên:

- Tạo secret trong secret manager hoặc hệ thống quản lý key chuyên dụng.
- Dùng IaC tạo policy/reference để workload lấy secret lúc runtime.
- Dùng workload identity để workload xác thực với secret manager.
- Tách quyền tạo/rotate secret khỏi quyền đọc secret.
- Giới hạn secret theo environment và workload.
- Bật audit access, rotation và revocation.
- Kiểm tra state/plan/log trước khi chia sẻ hoặc lưu.

Trường sensitive trong Terraform giúp che giá trị ở một số output nhưng không bảo đảm secret không nằm trong state hoặc plan. Các tính năng ephemeral/write-only có thể giảm việc lưu giá trị trong state ở những trường hợp và phiên bản hỗ trợ; cần xác minh semantics của resource/provider cụ thể. Không thay thế secret manager và quyền truy cập state.

## Environment separation và blast radius

Không nên dùng một state, một credential hoặc một cloud account duy nhất cho mọi môi trường nếu điều đó làm tăng phạm vi ảnh hưởng.

Phân tách theo:

- Development, test, staging và production.
- Cloud account/subscription/project.
- State backend và workspace.
- Apply identity và secret namespace.
- Network boundary và data classification.
- Approval policy và người chịu trách nhiệm.
- Logging, backup và key management.

Terraform workspace có thể giúp quản lý nhiều instance cấu hình, nhưng không tự tạo ranh giới bảo mật nếu mọi workspace dùng chung backend credential, cloud role hoặc quyền đọc state. Khi cần cách ly mạnh, dùng backend/account/project và identity policy riêng.

## Drift detection và thay đổi ngoài IaC

Drift là khác biệt giữa cấu hình được quản lý và trạng thái thực tế. Drift có thể do thao tác thủ công, auto-scaling, dịch vụ cloud thay đổi mặc định, incident response hoặc một pipeline khác.

Rủi ro:

- Cấu hình thực tế public hơn mã nguồn.
- Người vận hành sửa IAM hoặc firewall ngoài review.
- Pipeline apply sau đó ghi đè thay đổi khẩn cấp.
- State không phản ánh resource thực tế.
- Attacker thay đổi cloud resource qua console/API và tránh repository review.

Kiểm soát:

- Chạy drift detection bằng identity read-only theo lịch.
- Alert cho thay đổi IAM, network, storage, logging và key.
- Phân loại drift: thay đổi được phép, thay đổi ngoài quy trình hay dấu hiệu compromise.
- Không auto-apply mọi drift mà chưa hiểu nguyên nhân.
- Với thay đổi khẩn cấp, ghi incident/change record và đưa trạng thái cuối về IaC sau review.
- Dùng cloud audit log để xác định actor, API action và thời điểm.
- Reconcile state và resource bằng quy trình có kiểm soát.

Drift detection chỉ nhìn thấy những resource và thuộc tính mà công cụ/provider có thể đọc. Cần kết hợp cloud configuration monitoring và audit trail để phát hiện thay đổi ngoài phạm vi state.

## Destructive change, rollback và recovery

IaC có thể xóa resource hoặc thay thế resource khi thuộc tính bất biến thay đổi. Một plan có thể chứa nhiều thao tác delete/create; reviewer cần nhận diện tác động dữ liệu và downtime.

Kiểm soát:

- Đọc kỹ resource replacement và delete trong plan.
- Dùng deletion protection, retention hoặc lifecycle guardrail cho tài nguyên quan trọng.
- Không coi prevent_destroy hoặc flag tương tự là ranh giới bảo mật tuyệt đối; người có quyền sửa cấu hình có thể bỏ guardrail.
- Backup/restore và test recovery trước thay đổi rủi ro cao.
- Yêu cầu approval bổ sung cho database, key, network core và logging.
- Có maintenance window và communication plan.
- Chuẩn bị forward-fix hoặc restore plan; không giả định apply có thể rollback tự động.
- Sau apply, xác minh health, data integrity, access policy và audit.

IaC apply có thể thành công một phần trước khi lỗi. Cần xác định resource nào đã thay đổi và trạng thái state tương ứng trước khi chạy lại hoặc revert. Không xóa state hoặc chạy destroy để xử lý lỗi không hiểu rõ.

## IaC testing và security scanning

Một pipeline kiểm tra tốt có nhiều lớp:

| Lớp kiểm tra | Ví dụ | Giới hạn |
|---|---|---|
| Format/lint | Formatter, linter, naming rule | Không chứng minh cấu hình an toàn |
| Syntax/validate | Parse template, provider schema validation | Không kiểm tra toàn bộ quyền và runtime behavior |
| Unit/module test | Kiểm tra input/output, resource contract | Cần fixture và assertion có ý nghĩa |
| Static IaC scan | Public storage, wildcard IAM, unencrypted DB | Có thể bỏ sót context hoặc sinh false positive |
| Secret scan | Secret trong source/history/config | Không bảo đảm phát hiện mọi secret runtime |
| Dependency scan | Provider/module version và advisory | Không chứng minh artifact có nguồn gốc tin cậy |
| Policy-as-code | Quy tắc organization/security | Phải được test, có owner và exception |
| Plan review | Tác động thực tế dự kiến | Phụ thuộc chất lượng plan và reviewer |
| Integration/post-deploy | Kiểm tra resource thật và access path | Cần phạm vi test và quyền read-only phù hợp |
| Drift/config monitoring | Khác biệt runtime với IaC | Có thể không thấy resource ngoài phạm vi quản lý |

### Test case quan trọng

- Bucket/storage không thể truy cập public ngoài policy.
- Security group/firewall không mở management port cho toàn Internet.
- IAM role không có wildcard admin ngoài ngoại lệ.
- Database bật encryption, backup và network restriction theo phân loại.
- Log/audit không thể bị workload thường xóa hoặc tắt.
- Secret không nằm trong source, state artifact công khai hoặc pipeline log.
- Pipeline từ PR không tin cậy không thể lấy cloud production credential.
- Apply chỉ thay đổi account/project và resource trong scope.
- Plan artifact được giữ nguyên giữa approval và apply.
- Drift ở IAM/network/storage tạo alert.
- Thay đổi phá hủy có approval và recovery evidence.

Không chỉ dựa vào kết quả scanner. Với tài nguyên quan trọng, cần kiểm tra bằng API/read-only query sau triển khai và xác minh đường truy cập thực tế.

## Thiết kế IaC inventory

Mỗi stack hoặc module cần một bản ghi để xác định owner, quyền và tác động triển khai.

| Trường | Nội dung cần ghi |
|---|---|
| IaC stack ID | Định danh stack, root module hoặc deployment unit |
| Repository/path | Repository, folder và source reference |
| Owner | Team chịu trách nhiệm và reviewer |
| Toolchain | IaC tool, version, provider và plugin |
| Modules/dependencies | Registry/source, version, commit/checksum và owner |
| Environment | Account, subscription, project, region và workspace |
| State backend | Backend reference, encryption, locking, versioning và access policy |
| Plan artifact | Storage, retention, integrity và approval reference |
| CI workflow | Workflow ID, runner pool, trigger và protected environment |
| Pipeline identity | OIDC subject/audience, role và permission scope |
| Apply authority | Ai/điều kiện được apply và separation of duties |
| Resource scope | IAM, network, compute, data, key, log và backup |
| Secret handling | Secret manager reference, runtime delivery và rotation |
| Policy/scanning | Rule set, scanner, exception và last result |
| Drift monitoring | Cadence, read identity, alert và owner |
| Recovery | Backup, restore, state recovery và rollback/forward-fix plan |
| Evidence/lifecycle | Commit, approval, apply record, test, status và review date |

Không lưu secret value, state nguyên bản hoặc plan chưa redaction vào inventory. Dùng reference đến backend và artifact store có quyền truy cập phù hợp.

## Quy trình khám phá và đánh giá Infrastructure as code

### 1. Xác định phạm vi IaC

Liệt kê repository, stack, root module, template, toolchain, environment, cloud account/project, owner và resource được quản lý. Bao gồm module dùng chung, provider, script, state backend, pipeline và hệ thống policy.

### 2. Truy vết dependency và nguồn cung ứng

Xác định module/provider đến từ đâu, version/ref có pin không, lock file có được commit không, checksum/provenance có được kiểm tra không và ai có quyền publish dependency. Rà soát provisioner, external data source và script chạy trong pipeline.

### 3. Đánh giá state, plan và secret

Xác định state backend, quyền đọc/ghi, encryption, TLS, locking, versioning, backup và audit. Kiểm tra secret trong source, variables, state, plan, log, output và artifact. Không tải hoặc sao chép state nhạy cảm ngoài phạm vi được phép.

### 4. Đánh giá pipeline identity và runner

Kiểm tra trigger, branch protection, PR từ fork, runner isolation, OIDC trust, token lifetime, cloud role và separation giữa plan/apply. Xác minh workflow không trao production credential cho code chưa review.

### 5. Đánh giá plan, approval và policy

Kiểm tra plan artifact được gắn với commit/environment, reviewer có xem được create/update/delete/replacement và policy có chặn public exposure, wildcard permission, encryption/logging downgrade không. Rà soát exception và expiry.

### 6. Đánh giá resource và blast radius

Lần theo tác động đến IAM, network, storage, database, key, compute, logging, backup và runtime. Kiểm tra environment isolation, permission boundary, resource deletion và khả năng truy cập từ Internet hoặc workload khác.

### 7. Kiểm thử và quan sát

Dùng sandbox hoặc plan không apply. Kiểm tra scanner/policy, artifact integrity, permission deny, state access, drift alert và post-deploy query. Thử các tình huống malformed input hoặc dependency trong runner cô lập, không áp dụng thay đổi phá hủy vào production.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi stack, source, dependencies, state, plan, identity, runner, policy, resource, owner, evidence và mức ưu tiên. Theo dõi remediation và cập nhật khi đổi toolchain, provider, module, pipeline, cloud account hoặc quyền.

## Ví dụ: pipeline Terraform triển khai storage production

Một nhóm ứng dụng dùng Terraform để tạo storage bucket lưu build artifact. Repository có branch protection; CI chạy format, validate, secret scan và IaC scan cho mọi pull request. Pull request từ fork chỉ chạy kiểm tra không có cloud credential. Sau khi được review, pipeline dùng identity chỉ đọc để tạo plan. Policy kiểm tra public access, encryption và TLS. Plan artifact được lưu trong protected artifact store và approval gắn với commit cùng environment.

Khi được phê duyệt, apply job chạy trên runner ephemeral trong protected environment. Job lấy token ngắn hạn qua OIDC với subject giới hạn cho repository, branch và workflow được phép; role chỉ có quyền cần thiết trong account production. Sau apply, pipeline kiểm tra bucket policy, encryption, versioning và audit event. Drift job định kỳ chỉ có quyền đọc và cảnh báo khi có thay đổi ngoài repository.

| Tình huống | Kết quả mong đợi |
|---|---|
| PR từ fork sửa workflow để lấy secret | Job không có production secret hoặc cloud write identity |
| Module source dùng branch không pin | Review/policy yêu cầu pin version hoặc commit |
| Plan đề xuất public bucket | Policy chặn trước approval |
| Plan artifact bị thay sau review | Integrity/binding check thất bại |
| Apply token yêu cầu account khác | Trust policy từ chối |
| Người dùng thường đọc production state | Backend authorization từ chối |
| Cloud console thay public access ngoài IaC | Drift/config monitoring cảnh báo |
| Resource quan trọng bị đề xuất destroy | Approval và recovery review bổ sung |

Ví dụ này cho thấy bảo vệ IaC cần kết hợp repository, dependency, state, CI identity, plan artifact, approval, cloud policy và drift monitoring. Một lớp đơn lẻ không đủ để bảo vệ toàn bộ chuỗi.

## Ưu tiên rủi ro Infrastructure as code

Các yếu tố cần xem xét khi xếp hạng:

- Ai có quyền sửa repository, workflow, module registry và provider source?
- Runner có quyền production hoặc đọc secret/state nào?
- State/plan có thể chứa secret hoặc thông tin hạ tầng nào?
- Apply identity có quyền trên account/project nào và có wildcard không?
- Module/provider có pin version và nguồn tin cậy không?
- Plan artifact có được bảo vệ và gắn với approval không?
- Có resource public, IAM wildcard hoặc logging/encryption downgrade không?
- Có thể chạy script/provisioner hoặc external program bằng quyền runner không?
- Có drift monitoring và cloud audit log không?
- Thay đổi có thể xóa dữ liệu, key, backup hoặc network boundary không?

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Pipeline/credential bị chiếm có quyền admin production; state/secret bị lộ; IaC mở dữ liệu nhạy cảm công khai | Thu hồi identity/session, chặn apply liên quan, điều tra cloud audit và xử lý exposure |
| Cao | Apply role quá rộng, dependency không tin cậy, PR không tin cậy có credential hoặc plan không gắn approval | Tách quyền, cô lập runner, pin dependency và bảo vệ artifact |
| Trung bình | Drift, scan coverage, state recovery, policy exception hoặc review chưa đầy đủ | Hoàn thiện guardrail, audit và quy trình theo thời hạn |
| Thấp | Repository, dependency, state, identity và apply có owner, policy và bằng chứng rõ | Duy trì review và cập nhật định kỳ |

Mức ưu tiên thực tế phụ thuộc tài nguyên bị quản lý, quyền pipeline, dữ liệu, khả năng truy cập và tác động của thay đổi. Một module dùng chung cho nhiều production account có thể có blast radius lớn hơn một stack độc lập dù số dòng code ít hơn.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử nên chứng minh cả chuỗi từ commit đến resource thật:

- Branch protection và code owner được áp dụng cho thay đổi nhạy cảm.
- Provider/module được pin và tải từ nguồn được phê duyệt.
- Lock file/checksum được kiểm tra theo toolchain.
- Secret scan phát hiện secret fixture và pipeline không in secret.
- State backend có encryption, TLS, access control, locking và audit.
- PR từ fork không truy cập cloud production credential.
- OIDC trust giới hạn repository, branch/workflow/environment và audience.
- Plan role không thể apply thay đổi ngoài quyền được cấp.
- Apply role chỉ tác động đúng account/project/resource scope.
- Plan artifact không thể bị thay sau approval mà không bị phát hiện.
- Policy chặn public storage, wildcard admin và logging/encryption downgrade.
- Provisioner/script không nhận input không tin cậy hoặc quyền runner vượt nhu cầu.
- Drift change tạo alert và có actor/source trong audit.
- Destructive change yêu cầu approval và recovery evidence.
- Post-deploy kiểm tra encryption, network exposure, IAM, logging và backup.
- State recovery được diễn tập bằng bản sao trong môi trường thử nghiệm.

Dùng sandbox hoặc plan-only cho kiểm tra. Không chạy apply/destroy hoặc cố tình mở public resource trên production để chứng minh scanner. Khi test quyền, dùng role thử nghiệm và resource giả lập có owner.

## Duy trì IaC inventory theo vòng đời

IaC attack surface thay đổi khi thêm resource, module, provider, pipeline hoặc cloud account. Cần cập nhật inventory khi:

- Thêm repository, root module, template hoặc deployment stack.
- Thay IaC tool, provider, module, plugin hoặc version.
- Thay source registry, Git ref, lock file hoặc signing/provenance policy.
- Thay state backend, workspace, encryption, locking hoặc permission.
- Thay plan artifact store, approval flow hoặc protected environment.
- Thay runner image, network, isolation hoặc credential delivery.
- Thay OIDC trust, cloud role, permission boundary hoặc apply scope.
- Thêm resource IAM, network, storage, database, key, logging hoặc backup.
- Thay policy-as-code, scanner, exception hoặc drift cadence.
- Phát hiện secret leak, unauthorized apply, dependency compromise hoặc drift.

Đưa IaC scan, secret scan, dependency review, policy check và plan review vào CI/CD. Rà soát quyền repository, registry, runner và state backend định kỳ. Khi ngừng stack, xác định resource cần giữ/xóa, backup state và dữ liệu, thu hồi identity, xóa artifact theo retention và xác minh không còn pipeline hoặc role có thể apply.

Các chỉ số hữu ích gồm tỷ lệ stack có owner, tỷ lệ provider/module được pin, số state backend chưa bật encryption/locking, số secret phát hiện trong repo/plan, tỷ lệ apply dùng short-lived identity, số production apply có approval, số policy exception quá hạn, thời gian phát hiện drift và tỷ lệ post-deploy security check thành công.

## Những nhầm lẫn thường gặp

- **IaC chỉ là file cấu hình.** IaC còn gồm provider/plugin, module, script, state, plan, pipeline identity và cloud API.
- **Mã nguồn đã review thì apply an toàn.** Dependency, state, runner, biến đầu vào và môi trường thực tế vẫn có thể thay đổi.
- **Sensitive flag bảo vệ secret khỏi state.** Nó thường chỉ che một số output; giá trị vẫn có thể tồn tại trong state hoặc plan.
- **State locking bảo vệ state khỏi attacker.** Lock chỉ điều phối writer; cần encryption, authorization, audit và recovery.
- **Plan artifact có thể đăng công khai vì chỉ là diff.** Plan có thể chứa secret và chi tiết topology/resource.
- **Pin module/provider là đủ tin cậy.** Pin version tăng tính lặp lại nhưng không chứng minh nguồn phát hành an toàn.
- **OIDC federation loại bỏ mọi rủi ro credential.** Trust policy rộng vẫn có thể cấp token production cho workflow không tin cậy.
- **PR validation có thể dùng chung runner production.** Code từ PR có thể chạy script/provider; cần cô lập và không cấp credential nhạy cảm.
- **Plan role chỉ đọc không có rủi ro.** Nó vẫn có thể đọc state, dữ liệu metadata hoặc secret nếu quyền quá rộng.
- **Drift nên tự động apply để đưa cloud về code.** Drift có thể là thay đổi khẩn cấp hoặc dấu hiệu compromise; cần xác định nguyên nhân trước.
- **prevent_destroy bảo đảm resource không bị xóa.** Người có quyền sửa IaC hoặc thay policy có thể bỏ guardrail; cần approval và cloud-side protection.
- **IaC scanner PASS nghĩa là cloud an toàn.** Scanner không thấy mọi runtime path, identity mapping, dữ liệu và thay đổi ngoài state.
- **Rollback luôn khôi phục được hạ tầng.** Apply có thể thành công một phần và một số thao tác xóa dữ liệu không thể đảo ngược.

## Tự kiểm tra

1. IaC attack surface gồm những thành phần nào ngoài file cấu hình?
2. Vì sao module/provider là một phần của software supply chain?
3. State và plan có thể tiết lộ thông tin gì?
4. Sensitive flag trong Terraform có giới hạn bảo vệ nào?
5. Phân biệt quyền plan và apply; vì sao cần tách?
6. OIDC trust policy cần giới hạn những thuộc tính nào?
7. Vì sao PR từ fork không nên có production credential?
8. Policy-as-code có thể chặn những cấu hình rủi ro nào?
9. Drift detection khác post-deploy security monitoring như thế nào?
10. Vì sao rollback IaC không luôn khôi phục được trạng thái trước đó?

## Kết luận

Infrastructure as code biến thay đổi hạ tầng thành thay đổi phần mềm có thể review và tự động triển khai, đồng thời đưa repository, dependency, state, plan, runner và CI identity vào attack surface. Quản lý an toàn cần bảo vệ chuỗi cung ứng module/provider, state và plan; tách quyền plan/apply; dùng workload identity ngắn hạn; cô lập runner; kiểm tra policy trước apply; giới hạn quyền và exposure của resource; đồng thời theo dõi drift và audit sau triển khai. Inventory có owner, approval gắn với đúng artifact và quy trình recovery được kiểm thử giúp giảm blast radius khi mã hoặc pipeline bị lạm dụng.
