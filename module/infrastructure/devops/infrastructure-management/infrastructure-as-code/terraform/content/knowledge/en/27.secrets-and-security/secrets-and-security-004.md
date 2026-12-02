# Ưu tiên thông tin xác thực ngắn hạn và giới hạn phạm vi thực thi

## 1. Vì sao Terraform cần danh tính có thời hạn và quyền tối thiểu?

Terraform thường chạy với quyền đọc và thay đổi hạ tầng: tạo network, cập nhật IAM, triển khai máy chủ, quản lý database hoặc xóa tài nguyên. Nếu một access key hoặc token có quyền rộng bị lộ trong repository, log CI hay máy của developer, người khác có thể sử dụng nó để tác động đến môi trường trong thời gian dài.

Hai nguyên tắc giúp giảm rủi ro:

- **Thông tin xác thực ngắn hạn (short-lived credentials):** cấp quyền trong một khoảng thời gian giới hạn, sau đó credential tự hết hạn hoặc phải được cấp lại.
- **Quyền tối thiểu (least privilege):** chỉ cấp đúng các hành động và phạm vi tài nguyên mà một danh tính cần cho nhiệm vụ cụ thể.

Kết hợp hai nguyên tắc giúp giảm cả thời gian lẫn phạm vi mà credential bị lạm dụng nếu runner, máy phát triển hoặc pipeline bị xâm nhập.

Trong Terraform, cần phân biệt danh tính dùng để truy cập cloud provider với danh tính dùng để truy cập state backend. Chúng có thể là hai vai trò khác nhau, có quyền và vòng đời khác nhau. Việc cấu hình provider không tự động cấp quyền cho backend.

## 2. Thông tin xác thực dài hạn và ngắn hạn

Thông tin xác thực dài hạn thường là access key, secret key hoặc token tồn tại cho đến khi bị thu hồi hoặc xoay vòng. Chúng có thể được lưu trong máy developer, secret store hoặc biến CI.

Thông tin xác thực ngắn hạn thường được cấp từ một hệ thống danh tính sau khi xác minh người dùng, workload hoặc pipeline. Credential có expiration rõ ràng và thường gắn với một session hoặc role cụ thể.

| Tiêu chí | Credential dài hạn | Credential ngắn hạn |
|---|---|---|
| Thời hạn | Có thể tồn tại lâu cho đến khi rotate/revoke | Hết hạn sau thời lượng session |
| Cấp phát | Thường tạo thủ công hoặc qua key management | Cấp động sau khi xác minh danh tính |
| Rủi ro khi lộ | Có thể bị sử dụng trong thời gian dài | Cửa sổ sử dụng thường ngắn hơn |
| Vận hành | Cần rotate và thu hồi chủ động | Cần cơ chế cấp mới hoặc refresh |
| Ví dụ | Static cloud access key | STS session, OIDC federation, workload identity |
| Phù hợp | Chỉ khi hệ thống cũ chưa hỗ trợ federation và có kiểm soát bổ sung | CI/CD, workload, developer session và automation |

Credential ngắn hạn không tự động an toàn. Nếu trust policy cho phép bất kỳ repository hoặc workload nào nhận role quyền quản trị, thời hạn ngắn không khắc phục được quyền cấp quá rộng.

Mục tiêu là xác minh đúng danh tính, cấp đúng role, giới hạn thời lượng và thu hồi quyền khi không còn cần.

## 3. Phân biệt identity, credential, role và permission

Các thuật ngữ thường đi cùng nhau nhưng có ý nghĩa khác nhau:

- **Identity:** danh tính được hệ thống nhận diện, ví dụ developer, CI job, service account hoặc workload.
- **Credential:** bằng chứng dùng để chứng minh danh tính, ví dụ OIDC token, certificate hoặc session credential.
- **Role:** tập quyền có thể được một identity đảm nhận trong một phạm vi và thời hạn nhất định.
- **Permission/policy:** quy định các hành động được phép trên những resource cụ thể.
- **Session:** phiên làm việc được cấp sau khi identity được xác minh và nhận role.

Một pipeline có thể nhận OIDC token từ CI platform, đổi token lấy session của cloud role, rồi dùng session đó để chạy Terraform.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant IDP as Identity Provider
    participant STS as Cloud STS / Federation
    participant TF as Terraform
    participant API as Cloud API
    CI->>IDP: Yêu cầu OIDC token
    IDP-->>CI: Token có issuer, audience và claims
    CI->>STS: Đổi token để nhận session
    STS->>STS: Kiểm tra trust policy và điều kiện
    STS-->>CI: Credential ngắn hạn
    CI->>TF: Chạy Terraform với credential
    TF->>API: Gọi API theo role permissions
    API-->>TF: Kết quả được cho phép
~~~

Terraform không tự quyết định pipeline nào đáng tin. Việc xác minh issuer, audience, subject và các claims nằm ở hệ thống identity/federation và trust policy của cloud.

## 4. OIDC và workload identity federation

OpenID Connect (OIDC) cho phép một workload nhận token có thông tin về issuer và danh tính. Cloud provider có thể tin cậy issuer đó và đổi token lấy credential của một role hoặc service account.

Workload identity federation là cách kết nối danh tính từ một nền tảng bên ngoài với danh tính được cloud tin cậy mà không cần lưu access key dài hạn trong CI.

Ví dụ luồng CI:

1. Job chạy trong repository đã được phép.
2. CI platform cấp OIDC token cho job.
3. Token chứa claims mô tả repository, branch, environment hoặc workflow.
4. Cloud identity provider kiểm tra issuer và audience.
5. Trust policy kiểm tra subject/claims có được phép không.
6. Cloud cấp session credential với thời hạn giới hạn.
7. Terraform dùng credential đó để gọi provider API.
8. Session hết hạn sau thời lượng được cấp.

Điều kiện trust nên xác định chính xác repository và nguồn chạy. Chỉ kiểm tra issuer chung là chưa đủ nếu nhiều repository hoặc nhiều branch cùng có thể xin token từ issuer đó.

## 5. Ràng buộc trust policy theo repository và môi trường

Trust policy xác định workload nào được phép đảm nhận role. Nên giới hạn theo nhiều thuộc tính khi nền tảng hỗ trợ:

- Issuer phải đúng identity provider đã đăng ký.
- Audience phải đúng dịch vụ nhận token.
- Subject phải đúng repository, branch hoặc environment.
- Workflow hoặc ref phải thuộc phạm vi đã được phê duyệt.
- Production role chỉ được cấp cho môi trường triển khai được bảo vệ.
- Pull request từ fork hoặc mã chưa tin cậy không được nhận production credential.

Ví dụ với GitHub Actions và AWS, trust relationship có thể giới hạn audience và subject cho một repository cùng branch:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:acme/platform-infra:ref:refs/heads/main"
        }
      }
    }
  ]
}
~~~

Đây là ví dụ minh họa. Thay account, repository và điều kiện theo môi trường thật. Nếu dùng GitHub Environment, subject claim có dạng khác; trust policy phải khớp chính xác claims thực tế do CI cấp.

Không dùng wildcard rộng như mọi repository trong tổ chức cho role production nếu không có nhu cầu và kiểm soát tương ứng.

## 6. Phân biệt trust policy và permission policy

Trust policy trả lời câu hỏi: **Ai được phép đảm nhận role?**

Permission policy trả lời câu hỏi: **Sau khi đảm nhận role, danh tính được phép làm gì?**

Hai lớp này phải được kiểm soát độc lập.

Ví dụ:

- Trust policy chỉ cho phép workflow triển khai từ nhánh release được bảo vệ nhận role.
- Permission policy chỉ cho phép role tạo hoặc cập nhật các resource thuộc account và phạm vi ứng dụng đã định.
- Permission boundary hoặc organization policy có thể giới hạn thêm các quyền tối đa.
- Resource policy có thể giới hạn principal được truy cập một dịch vụ cụ thể.

Nếu trust policy quá rộng, người không mong muốn có thể nhận role. Nếu permission policy quá rộng, một workflow hợp lệ vẫn có thể gây ảnh hưởng quá lớn khi bị khai thác.

## 7. Dùng session credential của AWS STS

AWS Security Token Service (STS) có thể cấp session credential tạm thời khi một identity đảm nhận IAM role hoặc trao đổi OIDC token.

Session credential thường gồm:

- Access key ID tạm thời.
- Secret access key tạm thời.
- Session token.
- Thời điểm hết hạn.

Terraform AWS provider có thể dùng credential chain của AWS SDK. Trong CI, sau khi job thực hiện OIDC federation và nhận role session, provider có thể sử dụng credential từ môi trường runner:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

Không cần viết access key hoặc secret key vào block provider. Runner và AWS credential chain chịu trách nhiệm cung cấp session credential.

Nếu dùng provider `assume_role` để chuyển từ một role nguồn sang role đích, role nguồn phải có quyền assume role và trust policy của role đích phải cho phép principal đó. Đây là một bước delegation khác với việc trực tiếp dùng OIDC web identity.

### Thời lượng session

Chọn thời lượng ngắn nhất nhưng vẫn đủ cho công việc. Một plan/apply kéo dài có thể vượt thời hạn session nếu cấu hình quá ngắn và cơ chế refresh không hoạt động.

Cần cân nhắc:

- Thời gian chạy thực tế của pipeline.
- Thời lượng session tối thiểu/tối đa của dịch vụ.
- Khả năng refresh credential của SDK/provider.
- Việc Terraform có thực hiện nhiều lần gọi API trong cùng một phiên hay không.
- Quy trình cấp lại credential nếu job cần chạy lâu.

Không đặt session dài tối đa chỉ để tránh xử lý refresh. Hãy đo thời gian job, kiểm tra khả năng refresh và giới hạn session theo rủi ro.

## 8. Azure và Google Cloud cũng hỗ trợ federation

Mô hình tương tự có thể áp dụng trên các cloud khác:

| Nền tảng | Cơ chế thường dùng | Kết quả |
|---|---|---|
| AWS | IAM OIDC provider và STS AssumeRoleWithWebIdentity | Temporary role session |
| Microsoft Azure | Entra ID federated identity credential và workload identity | Access token cho service principal/managed identity |
| Google Cloud | Workload Identity Federation | Short-lived access token hoặc service account impersonation |
| HCP Terraform | Dynamic provider credentials/OIDC integration tùy provider và cấu hình | Credential được cấp động cho run |

Tên gọi và cấu hình cụ thể phụ thuộc nền tảng, phiên bản provider và execution environment. Cần xác minh issuer, audience, subject, thời hạn token và quyền của service identity.

Với Azure, federated identity credential cần ràng buộc đúng issuer, subject và audience. Với Google Cloud, workload identity pool/provider cần điều kiện attribute mapping/condition phù hợp, và service account chỉ được impersonate bởi principal đã xác định.

Không nên copy trust configuration từ một repository hoặc environment sang production mà chưa đối chiếu claims thực tế.

## 9. Terraform provider credentials và backend credentials là hai luồng riêng

Đây là điểm dễ gây lỗi khi triển khai Terraform trong CI.

- **Provider credentials** cho phép Terraform gọi API để đọc, tạo, cập nhật hoặc xóa resource.
- **Backend credentials** cho phép Terraform đọc/ghi state, lấy lock và mở khóa state theo cơ chế backend.

Backend được khởi tạo trong `terraform init`. Terraform không thể lấy credential backend từ một resource do provider tạo trong cùng lần chạy. Provider configuration cũng không tự cấp quyền cho backend.

Ví dụ, một root module có thể dùng AWS provider để quản lý resource trên AWS, nhưng state được lưu trong S3. Khi đó cần phân biệt:

- Quyền đọc/ghi object state và quyền locking trên bucket/table.
- Quyền quản lý VPC, EC2, IAM hoặc các resource khác.
- Role/session nào được dùng cho từng luồng.
- Các quyền này có cùng account hay khác account.

Nếu dùng cùng một role cho cả hai luồng, vẫn nên hiểu rõ permission nào phục vụ state và permission nào phục vụ hạ tầng. Nếu dùng role riêng, cần bảo đảm cả hai được cấp credential đúng thời điểm.

## 10. Quyền tối thiểu cho state backend

State backend thường chứa mapping resource, thuộc tính cấu hình và có thể cả dữ liệu nhạy cảm. Quyền đọc state vì vậy cần được bảo vệ như quyền truy cập dữ liệu nhạy cảm.

Một backend role có thể cần:

- Đọc state object.
- Ghi state object khi apply hoặc cập nhật state.
- Liệt kê hoặc truy cập đúng key/prefix theo backend.
- Tạo, đọc và xóa lock record nếu backend dùng cơ chế locking riêng.
- Truy cập encryption key nếu backend mã hóa bằng customer-managed key.

Không cấp quyền quản trị toàn bộ bucket hoặc storage account nếu chỉ cần một prefix hoặc workspace. Tách quyền theo state key, project hoặc môi trường khi backend hỗ trợ.

Ví dụ phân chia:

| Identity | Phạm vi state |
|---|---|
| Plan role của dev | Đọc và lock state dev theo yêu cầu backend |
| Apply role của dev | Đọc/ghi state dev và thao tác lock |
| Apply role của prod | Đọc/ghi đúng state production được giao và thao tác lock |
| Auditor | Đọc metadata hoặc audit record cần thiết; hạn chế đọc raw state |

Một số backend cần quyền ghi lock hoặc state ngay cả khi đang chạy plan. Vì vậy, không nên giả định plan role có thể chỉ được cấp quyền read-only trên backend. Hãy kiểm tra yêu cầu quyền của backend và phiên bản Terraform đang sử dụng.

## 11. Tách quyền plan và apply

Plan và apply có nhu cầu quyền khác nhau:

- Plan thường cần đọc state, refresh resource và truy vấn data source.
- Apply cần thêm quyền tạo/cập nhật/xóa resource theo plan.
- Cả hai có thể cần thao tác locking và ghi metadata backend tùy backend.
- Một plan có thể chứa thao tác thay đổi lớn; plan thành công không có nghĩa identity apply đã được phê duyệt.

Có thể thiết kế hai role riêng:

| Role | Mục đích | Quyền cloud |
|---|---|---|
| Terraform plan | Tạo plan và đọc trạng thái cần thiết | Chủ yếu read/list/describe, cùng quyền bổ sung thực sự cần |
| Terraform apply | Thực hiện thay đổi đã được duyệt | Chỉ create/update/delete trên phạm vi được giao |
| Terraform break-glass | Xử lý sự cố được phê duyệt riêng | Quyền khẩn cấp, thời hạn ngắn, có audit |

Không phải provider nào cũng có thể chạy plan với quyền chỉ đọc tuyệt đối. Một số API kiểm tra hoặc data source có thể cần quyền bổ sung. Hãy quan sát API calls và điều chỉnh theo thực tế thay vì cấp quyền quản trị rộng.

Với pipeline dùng saved plan, apply job cần nhận đúng artifact plan đã được review và có quyền backend/provider tương ứng. Saved plan cũng cần được bảo vệ vì có thể chứa dữ liệu nhạy cảm và chi tiết hạ tầng.

## 12. Thiết kế permission theo resource và action

Least privilege không chỉ là chọn một role tên `TerraformReadOnly` hoặc `TerraformAdmin`. Cần xác định hành động thực sự mà module và pipeline cần.

Một quy trình thiết kế:

1. Liệt kê resource type mà root module quản lý.
2. Liệt kê API action provider cần để plan/refresh.
3. Liệt kê action create/update/delete mà apply có thể thực hiện.
4. Xác định ARN, resource ID, project, subscription, region hoặc tag có thể giới hạn.
5. Tách quyền state backend khỏi quyền cloud resource.
6. Xác định quyền bổ sung cho KMS, secrets manager, registry hoặc artifact store.
7. Kiểm thử pipeline với policy hẹp.
8. Theo dõi lỗi AccessDenied và chỉ bổ sung quyền có căn cứ.

Không phải mọi API action đều hỗ trợ resource-level permission. Với action chỉ hỗ trợ `*`, cần giới hạn bằng condition, account boundary, permission boundary hoặc policy cấp tổ chức nếu có thể.

Tránh tạo policy quá rộng chỉ để khắc phục lỗi permission đầu tiên. Hãy xác định action bị từ chối và lý do provider cần action đó.

## 13. Phân tách quyền theo môi trường

Dev, staging và production thường có mức rủi ro khác nhau. Không nên dùng một credential có thể sửa mọi môi trường cho tất cả pipeline.

Ví dụ:

~~~text
CI job cho dev
  -> OIDC subject của nhánh development
  -> role terraform-dev
  -> dev account/project
  -> dev state

CI job cho staging
  -> OIDC subject của nhánh release candidate
  -> role terraform-staging
  -> staging account/project
  -> staging state

CI job cho production
  -> OIDC subject của protected environment
  -> role terraform-prod
  -> production account/project
  -> production state
~~~

Production role nên yêu cầu điều kiện mạnh hơn như protected branch, protected environment, approval và runner đáng tin cậy.

Không để job pull request từ fork nhận credential có thể đọc hoặc ghi state production. Cần kiểm tra event type, branch/ref, environment protection và quyền cấp OIDC token của workflow.

## 14. Hạn chế quyền trong CI/CD workflow

Một workflow có thể có quyền xin OIDC token. Hãy cấp quyền đó ở phạm vi job cần thiết thay vì bật rộng cho toàn bộ workflow.

Ví dụ minh họa với GitHub Actions:

~~~yaml
jobs:
  terraform-plan:
    runs-on: ubuntu-latest
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      # Các bước cấu hình OIDC và chạy Terraform
~~~

Ví dụ này cho thấy job cần quyền đọc repository và xin OIDC token. Nó không phải workflow hoàn chỉnh; cần pin action theo chính sách tổ chức, cấu hình role trust phù hợp và kiểm soát environment.

Một số thực hành:

- Chỉ cấp `id-token: write` cho job thực sự cần federation.
- Không dùng `pull_request_target` để chạy mã không tin cậy với secret hoặc production credential.
- Bảo vệ branch và environment.
- Tách plan job khỏi apply job.
- Yêu cầu approval trước production apply.
- Giới hạn quyền runner và artifact access.
- Không chạy Terraform từ mã PR chưa review với quyền production.

Nếu cần plan cho pull request từ fork, hãy dùng mock provider hoặc một pipeline không có cloud credential; hoặc thiết kế quyền đọc riêng sau khi đánh giá rủi ro. Không cho mã không tin cậy đọc state nhạy cảm chỉ để tạo plan.

## 15. Không đặt credential trong HCL hoặc tfvars

Không hard-code access key, secret key, password hoặc bearer token trong:

- Provider block.
- Backend block.
- Variable default.
- `.tfvars` hoặc `.auto.tfvars`.
- Module source URL có chứa token.
- Provisioner hoặc `user_data`.
- Script được gọi từ `local-exec`.
- Test fixture hoặc ví dụ tài liệu.

Ví dụ không nên dùng:

~~~hcl
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "AKIA_EXAMPLE_STATIC_KEY"
  secret_key = "example-secret"
}
~~~

Nên để SDK credential chain hoặc federation cung cấp credential từ môi trường runner:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

Không truyền credential qua input variable chỉ để module chuyển tiếp cho provider. Module nên nhận cấu hình cần thiết, còn xác thực nên được quản lý ở execution environment hoặc credential chain phù hợp.

Nếu cần cung cấp một secret ứng dụng cho resource, hãy dùng secret manager hoặc cơ chế secret injection được bảo vệ. Không nhầm secret ứng dụng với credential mà Terraform dùng để xác thực cloud API.

## 16. Credential trong backend configuration

Backend configuration có thể được khởi tạo trước khi provider được cấu hình. Vì vậy, không thể dùng `var`, `local` hoặc output của provider trong backend block để lấy credential.

Ví dụ:

~~~hcl
terraform {
  backend "s3" {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}
~~~

Backend nên nhận credential từ cơ chế xác thực của AWS SDK, environment hoặc execution platform. Không đặt secret trực tiếp vào backend block hoặc file backend config được commit.

Không truyền token qua command-line argument nếu nó có thể xuất hiện trong shell history, process list hoặc log CI. Ưu tiên identity federation, environment injection được bảo vệ hoặc cơ chế xác thực native của backend.

Cũng cần nhớ rằng provider `assume_role` không tự áp dụng cho S3 backend. Backend cần được xác thực riêng và có thể cần role riêng.

## 17. Local development: dùng SSO hoặc credential chain

Trên máy developer, ưu tiên cơ chế đăng nhập có MFA và session hết hạn thay vì tạo access key dài hạn.

Một số lựa chọn:

- Cloud CLI SSO hoặc login theo tổ chức.
- Credential process do công cụ identity quản lý.
- Workload identity khi phát triển trong môi trường được hỗ trợ.
- Session role được cấp qua identity center.
- Credential chain mặc định của SDK/provider.

Ví dụ AWS CLI profile dùng SSO có thể được cấu hình ngoài repository. Terraform AWS provider có thể sử dụng profile hoặc credential chain của SDK theo cấu hình máy.

Không commit tệp credential cá nhân vào Git. Không chia sẻ profile hoặc token giữa các developer. Khi đổi nhóm hoặc rời dự án, thu hồi session và quyền liên quan theo quy trình tổ chức.

## 18. Không để credential tồn tại trong artifact và log

Ngay cả khi credential ban đầu ngắn hạn, pipeline vẫn có thể vô tình lưu nó vào artifact hoặc log.

Các vị trí cần rà soát:

- Terraform debug log với `TF_LOG`.
- Shell tracing như `set -x`.
- Output của CLI login hoặc federation action.
- Environment dump.
- Saved plan và JSON plan.
- State file và backup.
- Cache của runner.
- Artifact lưu từ job.
- Crash log hoặc diagnostic bundle.

Không upload state, plan hoặc debug log lên nơi công khai. Hạn chế retention, encryption và quyền đọc artifact. Khi cần chia sẻ để debug, phải loại bỏ token, secret, account metadata nhạy cảm và thông tin cá nhân theo quy trình.

`sensitive = true` giúp Terraform che giá trị trong một số output hiển thị, nhưng không phải cơ chế mã hóa state. Dữ liệu nhạy cảm có thể vẫn được lưu trong state hoặc plan.

## 19. Quyền truy cập secret manager

Terraform có thể đọc secret từ dịch vụ quản lý bí mật thông qua data source hoặc provider integration. Cần phân biệt:

- Credential để Terraform gọi secret manager.
- Secret ứng dụng mà workload sẽ sử dụng.
- Secret được truyền qua resource configuration.
- Secret có thể xuất hiện trong state hoặc plan.

Nếu Terraform đọc một secret rồi gán vào thuộc tính resource, giá trị đó có thể được ghi vào state tùy resource/provider. Dùng data source không tự động khiến secret biến mất khỏi state.

Nên ưu tiên workload tự lấy secret khi chạy bằng identity riêng, nếu kiến trúc cho phép. Khi Terraform cần thao tác với secret, giới hạn quyền đọc theo đúng secret path/ARN/version và bảo vệ state tương ứng.

Không cấp quyền đọc toàn bộ secret store cho mọi plan/apply role chỉ vì một module cần một secret.

## 20. Session duration, refresh và job chạy dài

Credential ngắn hạn cần thời gian sống đủ cho tác vụ nhưng không dài hơn mức cần thiết.

Nếu session hết hạn giữa lúc Terraform đang apply, một số API call tiếp theo có thể thất bại. Điều này không nhất thiết có nghĩa toàn bộ apply được rollback; một phần resource có thể đã được tạo hoặc cập nhật trước đó.

Cần thiết kế:

- Session duration phù hợp với thời gian job.
- SDK/provider có khả năng refresh khi cần.
- CI có thể cấp lại credential đúng cách.
- Retry có kiểm soát cho lỗi tạm thời.
- State và lock được xử lý an toàn nếu job bị gián đoạn.
- Quy trình resume dựa trên state và plan mới, không chạy lại mù.

Không giả định mọi provider hoặc execution environment đều tự refresh mọi loại token. Hãy xác minh behavior của credential source đang dùng và thử nghiệm với job có thời lượng thực tế.

## 21. Thu hồi và xử lý credential bị lộ

Khi phát hiện credential bị lộ:

1. Xác định loại credential và identity/role liên quan.
2. Thu hồi hoặc vô hiệu hóa credential/session theo khả năng của nền tảng.
3. Tắt trust relationship hoặc quyền federation nếu nguồn cấp phát bị xâm nhập.
4. Kiểm tra audit log để tìm hoạt động bất thường.
5. Xác định resource/state/backend có thể bị truy cập.
6. Khôi phục cấu hình trust và permission an toàn.
7. Cấp credential mới nếu vẫn cần.
8. Kiểm tra pipeline, runner, log và artifact để loại bỏ nguồn rò rỉ.
9. Ghi nhận sự cố và cập nhật quy trình.

Với session credential đã được cấp, xóa key nguồn không phải lúc nào cũng chấm dứt mọi session đang hoạt động ngay lập tức. Dùng cơ chế revoke session, deny policy hoặc thu hồi trust theo khả năng của cloud. Kiểm tra audit log và thời điểm hết hạn thực tế.

Credential ngắn hạn giảm thời gian phơi nhiễm, nhưng vẫn cần quy trình incident response.

## 22. Audit và quan sát hoạt động của Terraform identity

Mỗi lần pipeline nhận role và gọi API nên có thể truy vết:

- Repository, workflow và commit.
- Branch hoặc protected environment.
- Identity/role được đảm nhận.
- Session name hoặc source identity.
- Account/project/subscription đích.
- Thời điểm bắt đầu/kết thúc.
- Các API action quan trọng.
- Terraform run hoặc deployment record.
- Người phê duyệt apply nếu có.

Dùng session name hoặc session tags để liên kết hoạt động cloud với CI job. Không đưa secret hoặc token vào session name, tag hay log.

Audit giúp trả lời ai hoặc workload nào đã thực hiện thay đổi, từ đâu và trong thời điểm nào. Hãy bật logging phù hợp trên cloud và CI platform, giới hạn quyền đọc log và giữ retention theo chính sách.

## 23. Mô hình quyền đề xuất cho pipeline Terraform

Một mô hình tham khảo:

~~~mermaid
flowchart TD
    A["Protected CI workflow"] --> B["OIDC token"]
    B --> C["Federation trust checks"]
    C --> D["Short-lived plan identity"]
    D --> E["Read cloud + state access"]
    E --> F["Plan artifact được bảo vệ"]
    F --> G{"Approval"}
    G -->|Approved| H["Short-lived apply identity"]
    H --> I["Narrow write permissions"]
    I --> J["Apply vào đúng environment"]
    J --> K["Audit + state update"]
    G -->|Rejected| L["Không apply"]
~~~

Các điểm kiểm soát:

- OIDC trust giới hạn repository/ref/environment.
- Plan identity có quyền đọc cloud và truy cập backend cần thiết.
- Saved plan được mã hóa và giới hạn người tải.
- Approval được gắn với environment.
- Apply identity chỉ có quyền thay đổi phạm vi được giao.
- Audit record liên kết commit, plan, approval và session.

Tùy pipeline, plan và apply có thể dùng cùng role nhưng với điều kiện trust và approval được thiết kế phù hợp. Tách role giúp ranh giới quyền rõ hơn, nhưng cũng làm tăng số identity và policy cần vận hành. Chọn mô hình theo mức rủi ro và khả năng kiểm soát thực tế.

## 24. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách cải thiện |
|---|---|---|
| Dùng static access key trong CI | Key có thể bị lộ và tồn tại lâu | Dùng OIDC/workload identity |
| Một role quản trị cho mọi môi trường | Blast radius lớn | Tách role theo environment và nhiệm vụ |
| Trust policy cho mọi repository | Mã không tin cậy có thể nhận role | Ràng buộc issuer, audience, subject và protected ref |
| Chỉ giới hạn session nhưng giữ quyền admin | Credential ngắn hạn vẫn gây thiệt hại lớn | Giảm permission theo resource/action |
| Dùng provider role cho backend mà không kiểm tra | `terraform init` có thể không xác thực được | Thiết kế backend credential riêng |
| Plan role chỉ có read-only backend nhưng cần lock | Plan thất bại khi backend cần ghi lock | Cấp đúng quyền state/locking theo backend |
| Cho pull request từ fork dùng production OIDC | Mã chưa tin cậy có thể lấy credential | Chặn OIDC/secret và dùng workflow bảo vệ |
| In toàn bộ environment vào log | Token có thể bị lộ | Không dump environment; mask và lọc log |
| Cho mọi module đọc toàn bộ secret store | Rò rỉ vượt phạm vi | Giới hạn secret path và identity |
| Nghĩ sensitive đồng nghĩa encrypted | State/plan vẫn có thể chứa giá trị | Mã hóa backend và giới hạn quyền |
| Session quá ngắn không có refresh | Apply có thể dừng giữa chừng | Kiểm tra duration và refresh behavior |
| Không có audit role assumption | Khó truy vết thay đổi | Bật cloud audit và gắn session metadata |

## 25. Checklist triển khai short-lived credentials và least privilege

**Identity và federation**

- CI/workload có issuer đáng tin cậy chưa?
- Audience có đúng dịch vụ nhận token không?
- Subject có giới hạn repository, branch hoặc environment không?
- Pull request từ fork có bị chặn khỏi production credential không?
- Role trust có điều kiện rõ ràng và được review không?

**Thời hạn**

- Credential có expiration rõ ràng không?
- Session duration có đủ cho job nhưng vẫn giới hạn không?
- SDK/provider có refresh được credential không?
- Có quy trình xử lý session hết hạn giữa apply không?

**Permission**

- Provider role có quyền đúng resource/action không?
- Plan và apply có cần tách role không?
- Backend identity có quyền state/lock đúng phạm vi không?
- Quyền đọc secret manager có bị giới hạn theo secret cần dùng không?
- Có tránh wildcard và quyền quản trị rộng không?

**CI/CD và bảo mật dữ liệu**

- Credential có được lấy từ federation/credential chain không?
- Có tránh hard-code trong HCL, tfvars, URL và script không?
- Saved plan, state, log và artifact có được bảo vệ không?
- Workflow có protected branch/environment và approval không?
- Audit log có liên kết được CI run với cloud session không?

## 26. Ghi nhớ

Terraform cần hai lớp bảo vệ: danh tính chỉ được cấp credential trong thời gian cần thiết và permission chỉ cho phép hành động trong phạm vi được giao. OIDC/workload identity federation giúp CI hoặc workload nhận session credential mà không lưu static access key. Trust policy phải giới hạn issuer, audience, repository/ref hoặc environment; permission policy phải giới hạn resource và action.

Provider credentials và backend credentials là hai luồng riêng. Plan thường cần quyền đọc cloud cùng quyền truy cập/locking state theo backend; apply cần thêm quyền thay đổi resource. Hãy tách role theo môi trường và nhiệm vụ khi rủi ro yêu cầu, bảo vệ saved plan/state/log, dùng secret manager có scope hẹp và ghi audit cho mỗi lần assume role.

Credential ngắn hạn làm giảm cửa sổ sử dụng khi bị lộ, nhưng không thay thế trust policy chặt, least privilege, bảo vệ runner và quy trình thu hồi. Một pipeline an toàn cần kiểm soát cả ai được nhận role, role được làm gì, credential tồn tại bao lâu và hoạt động được truy vết ra sao.
