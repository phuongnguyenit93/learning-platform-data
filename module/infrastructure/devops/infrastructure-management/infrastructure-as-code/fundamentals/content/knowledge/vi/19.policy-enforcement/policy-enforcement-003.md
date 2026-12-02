# Kiểm tra chính sách trên mã, bản xem trước và tài nguyên thực

Infrastructure as Code (IaC) giúp nhóm mô tả và thay đổi hạ tầng bằng mã, nhưng một cấu hình hợp lệ về cú pháp chưa chắc đáp ứng yêu cầu bảo mật, vận hành hoặc tuân thủ của tổ chức. Một module có thể tạo được máy chủ nhưng mở cổng quản trị ra Internet; một plan có thể hợp lệ nhưng cấp quyền IAM quá rộng; một tài nguyên sau khi triển khai có thể bị sửa trực tiếp và không còn đáp ứng tiêu chuẩn ban đầu.

**Policy enforcement là việc chuyển các yêu cầu của tổ chức thành quy tắc có thể kiểm tra và áp dụng tại những điểm phù hợp trong vòng đời hạ tầng.** Chính sách có thể kiểm tra mã IaC trước khi tạo plan, đánh giá các hành động dự kiến trong plan, ngăn một số thay đổi khi triển khai hoặc liên tục kiểm tra tài nguyên đang tồn tại. Kiểm tra ở nhiều lớp giúp phát hiện vấn đề sớm và duy trì trạng thái tuân thủ sau khi triển khai.

Trong module DEVOPS_IAC_FUNDAMENTALS, policy enforcement hỗ trợ việc mô tả trạng thái mong muốn, rà soát kế hoạch thay đổi, quản lý bí mật và tích hợp CI/CD an toàn. Một quy trình tốt cần xác định rõ quy tắc nào là bắt buộc, quy tắc nào chỉ cảnh báo, ai có quyền chấp thuận ngoại lệ và bằng chứng nào được lưu lại để kiểm toán.

## Chính sách hạ tầng là gì?

Chính sách hạ tầng là tập hợp yêu cầu và giới hạn mà tài nguyên, cấu hình hoặc hoạt động triển khai phải tuân theo. Chính sách có thể xuất phát từ tiêu chuẩn bảo mật, yêu cầu pháp lý, kiến trúc nền tảng, quy định chi phí hoặc quy trình vận hành nội bộ.

Ví dụ:

- Máy chủ production chỉ được triển khai trong các region đã phê duyệt.
- Cổng quản trị không được mở cho toàn bộ Internet.
- Volume và database phải bật mã hóa theo chuẩn của tổ chức.
- Tài khoản dịch vụ chỉ được cấp những quyền cần thiết.
- Tài nguyên phải có nhãn `Environment`, `Owner` và `CostCenter` hợp lệ.
- Image máy chủ phải đến từ registry hoặc image catalog được kiểm duyệt.
- Bucket lưu trữ dữ liệu nhạy cảm không được public.
- Tài nguyên có dữ liệu phải có chính sách backup và retention phù hợp.
- Thay đổi production phải đi qua review và approval của nhóm sở hữu.

Một chính sách cần đủ cụ thể để có thể kiểm tra. Câu “hạ tầng phải an toàn” chưa phải một quy tắc thực thi. Câu “security group production không được cho phép TCP/22 từ `0.0.0.0/0` hoặc `::/0`” có điều kiện rõ và có thể được kiểm tra tự động.

## Ba điểm kiểm tra trong vòng đời IaC

Chính sách có thể được kiểm tra ở ba lớp chính. Mỗi lớp nhìn thấy một loại thông tin và có giới hạn riêng.

| Điểm kiểm tra | Đầu vào | Có thể phát hiện | Giới hạn |
|---|---|---|---|
| Mã nguồn IaC | HCL, YAML, JSON, module và biến | Cấu hình nguy hiểm, secret trong mã, thiếu thuộc tính bắt buộc, nguồn module không được phép | Có thể chưa biết giá trị cuối cùng được provider tính toán hoặc tài nguyên thực tế |
| Bản xem trước (plan) | Kế hoạch thay đổi và dữ liệu resource trước/sau | Hành động create/update/replace/destroy, thay đổi quyền, network, encryption và phạm vi tài nguyên | Giá trị có thể chưa biết đến apply; plan không phản ánh mọi hệ thống ngoài phạm vi provider/state |
| Tài nguyên thực tế | API cloud, inventory, configuration service hoặc cluster | Sai lệch sau triển khai, thay đổi thủ công, cấu hình runtime và tài nguyên ngoài IaC | Có độ trễ, phụ thuộc quyền đọc và khả năng quan sát của nền tảng |

```mermaid
flowchart TD
    A[Mã IaC và module] --> B[Kiểm tra mã và policy tĩnh]
    B --> C[Terraform plan hoặc preview]
    C --> D[Đánh giá policy trên plan]
    D --> E{Được phép triển khai?}
    E -- Không --> F[Sửa mã hoặc xin ngoại lệ]
    F --> A
    E -- Có --> G[Approval và apply]
    G --> H[Tài nguyên thực tế]
    H --> I[Kiểm tra compliance liên tục]
    I --> J{Đạt chính sách?}
    J -- Không --> K[Cảnh báo, điều tra và khắc phục]
    J -- Có --> L[Theo dõi định kỳ]
    K --> L
```

Kiểm tra mã giúp tìm lỗi sớm và ít tốn kém. Kiểm tra plan đánh giá hành động cụ thể mà công cụ dự kiến thực hiện. Kiểm tra tài nguyên thực tế xác nhận trạng thái sau triển khai và phát hiện drift. Ba lớp bổ sung cho nhau, không nên coi một lớp là thay thế hoàn toàn cho hai lớp còn lại.

## Kiểm tra chính sách trên mã nguồn IaC

Kiểm tra mã nguồn thường chạy trong pull request trước khi cần quyền truy cập vào hạ tầng. Các công cụ có thể phân tích HCL, YAML, JSON, Dockerfile, Kubernetes manifest hoặc mẫu cấu hình cloud để tìm cấu hình không phù hợp.

Các loại quy tắc thường gặp:

- **Bảo mật:** cấm public storage, yêu cầu mã hóa, giới hạn cổng mạng, phát hiện secret và kiểm soát IAM.
- **Kiến trúc:** chỉ cho phép region, loại instance, image, provider hoặc module đã được phê duyệt.
- **Vận hành:** yêu cầu health check, backup, log, monitoring và nhãn ownership.
- **Chi phí:** giới hạn loại tài nguyên đắt tiền, kích thước hoặc số lượng tài nguyên theo môi trường.
- **Quản trị mã:** yêu cầu version constraint, module source tin cậy và không tham chiếu dependency không cố định.

Một số công cụ phổ biến:

| Công cụ | Vai trò thường gặp |
|---|---|
| Checkov | Quét cấu hình IaC và cloud configuration theo bộ quy tắc bảo mật, có hỗ trợ nhiều định dạng |
| Trivy config | Phân tích cấu hình IaC, container và một số dạng cấu hình triển khai để tìm vấn đề bảo mật |
| TFLint | Kiểm tra lỗi, quy ước và một số vấn đề đặc thù Terraform/provider |
| OPA và Conftest | Đánh giá dữ liệu cấu hình hoặc plan bằng policy viết bằng Rego |
| Terraform Sentinel | Policy as code tích hợp với các workflow Terraform Cloud/Enterprise phù hợp |
| Công cụ policy native của cloud | Áp dụng giới hạn tổ chức hoặc quy tắc quản trị tại nền tảng cloud |

Các công cụ có bộ quy tắc và mức độ hỗ trợ khác nhau. Cần kiểm tra phiên bản, định dạng đầu vào, phạm vi tài nguyên và chất lượng rule trước khi đưa vào pipeline bắt buộc. Một scanner báo “pass” không chứng minh cấu hình đáp ứng mọi chính sách nội bộ nếu bộ rule chưa bao phủ yêu cầu đó.

### Ví dụ kiểm tra mã bằng scanner

Một pipeline có thể chạy các bước cơ bản:

```bash
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
checkov -d . --framework terraform
tflint --recursive
```

Lệnh trên minh họa cách tích hợp format, validate, scanner và lint. Cấu hình thực tế cần pin phiên bản tool, plugin và rule bundle; `terraform init -backend=false` phù hợp cho một số bước kiểm tra mã không cần truy cập backend, nhưng dự án có thể cần cấu hình init khác cho module hoặc provider cụ thể.

Quét mã nên chạy nhanh và không cần credential production nếu có thể. Với pull request từ fork hoặc nguồn không đáng tin cậy, không cấp bí mật triển khai chỉ để chạy scanner. Các kiểm tra tĩnh thường có thể chạy trong sandbox với quyền thấp.

## Kiểm tra chính sách trên plan

Mã nguồn cho biết cấu hình được viết ra sao, còn plan cho biết Terraform dự kiến thực hiện hành động gì sau khi đối chiếu mã với state và provider. Vì vậy, policy trên plan có thể đánh giá những điều mà quét mã tĩnh không biết, chẳng hạn resource nào sẽ bị thay thế, thuộc tính nào sắp thay đổi và tài nguyên nằm trong account hoặc region nào.

Terraform có thể xuất plan sang JSON để policy engine phân tích:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

JSON plan chứa thông tin cấu hình, thay đổi resource và các giá trị liên quan. Tệp này có thể chứa dữ liệu nhạy cảm hoặc chi tiết hạ tầng; cần bảo vệ như một artifact nhạy cảm, không commit vào Git và không công khai trong log.

Một quy trình dùng Conftest có thể có dạng:

```bash
conftest test tfplan.json --policy policy/
```

Conftest đánh giá JSON đầu vào bằng các policy Rego trong thư mục được chỉ định. Policy cần được viết cho đúng cấu trúc Terraform plan JSON và phiên bản OPA/Rego mà pipeline sử dụng.

### Ví dụ policy từ chối SSH mở ra Internet

Ví dụ Rego sau minh họa cách tìm security group trong phần `resource_changes` của plan và từ chối rule ingress mở TCP/22 cho IPv4 hoặc IPv6 toàn cục:

```rego
package terraform.security

deny contains message if {
  some resource in input.resource_changes
  resource.type == "aws_security_group"
  resource.change.after != null
  some rule in resource.change.after.ingress
  rule.from_port <= 22
  rule.to_port >= 22
  (
    "0.0.0.0/0" in object.get(rule, "cidr_blocks", [])
    or
    "::/0" in object.get(rule, "ipv6_cidr_blocks", [])
  )
  message := sprintf("%s cho phép SSH từ mọi địa chỉ", [resource.address])
}
```

Đây là ví dụ minh họa policy Rego phiên bản mới. Trong môi trường thật, cần kiểm thử với plan JSON được tạo từ phiên bản provider đang dùng, kể cả trường hợp `ingress` hoặc danh sách CIDR không tồn tại. Cần kiểm tra cả resource rule riêng nếu provider biểu diễn ingress bằng resource khác, và không giả định một policy duy nhất bao phủ mọi cách cấu hình network.

Policy có thể được mở rộng để kiểm tra:

- `actions` trong `change` có chứa `delete` hoặc `replace` đối với tài nguyên được bảo vệ hay không.
- Resource có nằm trong region hoặc account được phê duyệt không.
- IAM policy có quyền wildcard hoặc quyền quản trị quá rộng không.
- Tài nguyên lưu trữ có bật mã hóa và public access block không.
- Tài nguyên production có đủ nhãn, backup và logging không.
- Thay đổi có xóa security control hoặc làm giảm mức bảo vệ hiện tại không.

Plan policy nên đánh giá cả trạng thái sau thay đổi (`after`) và loại hành động. Chỉ kiểm tra cấu hình cuối có thể bỏ sót một thao tác destroy hoặc replace nguy hiểm. Ngược lại, chỉ kiểm tra action mà không kiểm tra thuộc tính mới cũng không đủ để đánh giá bảo mật.

## Kiểm tra chính sách trên tài nguyên thực tế

Sau khi apply, tài nguyên có thể bị thay đổi bởi người vận hành, controller, dịch vụ cloud hoặc công cụ khác. Kiểm tra plan trong pipeline không phát hiện được mọi thay đổi xảy ra sau đó. Vì vậy, cần có cơ chế kiểm tra trạng thái thực tế.

Các nguồn dữ liệu thường dùng:

- Cloud asset inventory hoặc API để truy vấn tài nguyên và thuộc tính.
- Dịch vụ configuration compliance của cloud, chẳng hạn AWS Config, Azure Policy hoặc Google Cloud Organization Policy/Asset Inventory tùy chức năng.
- Audit log để xác định danh tính và API đã thay đổi tài nguyên.
- Công cụ CSPM (Cloud Security Posture Management) để tổng hợp cấu hình rủi ro trên nhiều tài khoản.
- Kubernetes admission controller và continuous compliance scanner để kiểm tra workload đang được tạo hoặc đang chạy.
- Drift scan định kỳ bằng Terraform plan hoặc công cụ chuyên dụng.

Kiểm tra tài nguyên thực tế cần phân biệt **preventive control** và **detective control**:

- Preventive control chặn một thay đổi không đáp ứng chính sách ngay tại thời điểm yêu cầu được gửi tới API hoặc admission endpoint.
- Detective control quan sát trạng thái và phát hiện vi phạm sau khi tài nguyên được tạo hoặc thay đổi.

Ví dụ, một cloud organization policy có thể từ chối tạo tài nguyên ở region không được phép. Một scanner định kỳ có thể phát hiện tài nguyên cũ đang tồn tại ở region đó. Hai cơ chế phục vụ hai thời điểm khác nhau.

## Policy as Code: quản lý chính sách bằng mã

Policy as Code là cách biểu diễn chính sách bằng ngôn ngữ hoặc cấu trúc có thể kiểm tra tự động, quản lý trong Git và thay đổi qua quy trình review tương tự mã ứng dụng hoặc IaC.

Một policy nên có:

- **Định danh:** mã hoặc tên duy nhất, ví dụ `NET-SSH-001`.
- **Mục đích:** yêu cầu rủi ro nào cần kiểm soát và lý do tồn tại.
- **Phạm vi:** loại resource, môi trường, account hoặc nhóm workload áp dụng.
- **Điều kiện:** biểu thức rõ ràng xác định pass, deny, warn hoặc exception.
- **Mức độ:** critical, high, medium hoặc low theo tác động.
- **Thông điệp:** mô tả vi phạm và cách sửa để người phát triển hành động được.
- **Chủ sở hữu:** nhóm chịu trách nhiệm duy trì rule.
- **Phiên bản và kiểm thử:** lịch sử thay đổi, test case dương/âm và bằng chứng triển khai.

Ví dụ cấu trúc thư mục:

```text
policy/
  terraform/
    security/
      ssh_ingress.rego
      storage_encryption.rego
    governance/
      approved_regions.rego
      required_tags.rego
  tests/
    fixtures/
      allowed-plan.json
      denied-public-ssh-plan.json
  exceptions/
    approved-exceptions.yml
```

Đây là cấu trúc minh họa. Có thể tổ chức policy chung trong repository nền tảng hoặc repository riêng. Điều quan trọng là policy bundle được version hóa, có owner và có thể truy lại phiên bản đã đánh giá một plan cụ thể.

### Kiểm thử policy

Policy cũng có thể sai. Một rule quá rộng có thể chặn workload hợp lệ; một rule thiếu điều kiện có thể bỏ lọt cấu hình nguy hiểm. Cần kiểm thử ít nhất:

- Trường hợp hợp lệ phải được chấp nhận.
- Trường hợp vi phạm phải bị từ chối hoặc cảnh báo đúng mức.
- Giá trị thiếu, `null`, unknown hoặc cấu trúc resource khác nhau được xử lý an toàn.
- Resource không thuộc phạm vi policy không bị đánh giá nhầm.
- Thay đổi schema từ provider hoặc công cụ IaC không làm rule âm thầm mất hiệu lực.
- Thông điệp vi phạm chỉ rõ resource, thuộc tính và hướng khắc phục.

Khi nâng cấp OPA, Conftest, Sentinel hoặc scanner, cần chạy lại bộ test policy và fixture đại diện. Không nên cập nhật engine trong pipeline production mà chưa xác minh tính tương thích của policy bundle.

## Các mức thực thi: deny, warn và exception

Không phải mọi quy tắc đều cần chặn pipeline. Mức thực thi nên dựa trên rủi ro và độ trưởng thành của chính sách.

| Kết quả | Ý nghĩa | Cách dùng |
|---|---|---|
| Deny / Block | Thay đổi không được phép tiếp tục | Vi phạm nghiêm trọng, yêu cầu bắt buộc hoặc rủi ro đã xác định rõ |
| Warn | Cho phép tiếp tục nhưng ghi nhận vấn đề | Quy tắc đang được triển khai, rủi ro thấp hoặc cần thời gian điều chỉnh |
| Informational | Cung cấp thông tin để cải thiện | Gợi ý tối ưu, metadata hoặc khuyến nghị không bắt buộc |
| Exception | Cho phép trường hợp cụ thể có kiểm soát | Nhu cầu hợp lệ có lý do, owner, phê duyệt và thời hạn |

Một quy trình trưởng thành có thể bắt đầu bằng chế độ audit để đo số lượng vi phạm, sau đó chuyển dần các quy tắc rõ ràng sang deny. Không nên duy trì warn vô thời hạn cho những yêu cầu bảo mật quan trọng vì nhóm sẽ quen bỏ qua cảnh báo.

### Quản lý ngoại lệ

Ngoại lệ là một phần có kiểm soát của governance, không phải cách vô hiệu hóa policy tùy tiện. Một ngoại lệ nên ghi:

- Policy ID và resource hoặc phạm vi được miễn.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Chủ sở hữu chịu trách nhiệm.
- Người phê duyệt theo mức rủi ro.
- Biện pháp bù trừ hoặc giới hạn bổ sung.
- Ngày bắt đầu và ngày hết hạn.
- Ticket/change reference và bằng chứng liên quan.

Ví dụ, một máy thử nghiệm cần mở SSH từ dải IP của bastion trong thời gian migration. Ngoại lệ phải giới hạn đúng resource, đúng CIDR, có thời hạn và được đóng khi migration kết thúc. Không tạo ngoại lệ toàn tài khoản hoặc không thời hạn chỉ để tránh pipeline bị chặn.

Pipeline cần kiểm tra ngày hết hạn và phạm vi ngoại lệ. Khi ngoại lệ hết hạn, policy trở lại áp dụng bình thường và vi phạm còn tồn tại phải được cảnh báo. Lịch sử ngoại lệ cần được giữ để kiểm toán.

## Kết hợp công cụ policy với Terraform

Có nhiều cách đặt policy vào quy trình Terraform:

### Kiểm tra trước plan

Chạy format, validate, lint và scanner trên mã nguồn. Bước này tìm lỗi cú pháp, cấu hình rủi ro và vi phạm có thể phát hiện từ mã mà chưa cần đọc state.

### Kiểm tra sau plan

Xuất plan JSON và chạy policy engine. Đây là nơi đánh giá resource changes, action và thuộc tính trước/sau. Nếu policy deny, pipeline không cho phép chuyển sang bước approval/apply.

### Kiểm tra trong nền tảng thực thi

Một số nền tảng Terraform cung cấp policy framework tích hợp như Sentinel trong Terraform Cloud/Enterprise phù hợp với gói và cấu hình sử dụng. Policy có thể được gắn với workspace hoặc policy set và đánh giá plan trong workflow. Cần xác định enforcement level và cách xử lý policy failure theo cấu hình nền tảng.

### Kiểm tra sau triển khai

Cloud policy, configuration recorder, CSPM hoặc drift scan định kỳ xác nhận trạng thái thực tế. Nếu phát hiện vi phạm, hệ thống tạo finding hoặc incident và chuyển tới nhóm sở hữu.

## Policy ở lớp cloud và Kubernetes

IaC policy không phải điểm thực thi duy nhất. Nền tảng đích có thể cung cấp guardrail để ngăn thay đổi không phù hợp ngay cả khi một pipeline khác hoặc người vận hành gọi API trực tiếp.

| Nền tảng | Cơ chế ví dụ | Mục đích |
|---|---|---|
| AWS | Service Control Policies (SCP), IAM policy, AWS Config rules | Giới hạn hành động trong organization/account và phát hiện cấu hình không tuân thủ |
| Microsoft Azure | Azure Policy với effect như deny, audit hoặc modify tùy policy | Kiểm soát tài nguyên theo subscription, management group hoặc scope khác |
| Google Cloud | Organization Policy constraints và các công cụ posture/configuration | Đặt giới hạn ở cấp organization/folder/project và theo dõi trạng thái |
| Kubernetes | Admission policy, OPA Gatekeeper, Kyverno | Kiểm tra hoặc từ chối object khi tạo/cập nhật; một số công cụ còn hỗ trợ kiểm tra định kỳ |

Tên và khả năng cụ thể phụ thuộc dịch vụ, phiên bản và cấu hình. Ví dụ, SCP giới hạn quyền tối đa có thể được cấp trong account nhưng không thay thế IAM permission policy cho workload. Azure Policy có nhiều effect và không phải mọi policy đều chặn theo cùng một cách. Cần hiểu semantics trước khi thiết kế enforcement.

### Ví dụ chính sách Kubernetes

Một admission policy có thể yêu cầu container không chạy với quyền root hoặc phải khai báo resource requests/limits. Gatekeeper và Kyverno cho phép nhóm quản lý các quy tắc này dưới dạng policy và áp dụng khi Kubernetes API nhận object.

Điểm khác với Terraform plan là admission controller nhìn thấy object Kubernetes ở thời điểm tạo/cập nhật. Nó có thể từ chối Deployment không đáp ứng yêu cầu ngay cả khi manifest được gửi từ kubectl, Helm, GitOps controller hoặc pipeline khác.

Tuy nhiên, admission policy không tự kiểm soát toàn bộ hạ tầng cloud bên dưới như VPC, IAM cloud hoặc storage account. Cần phối hợp policy ở lớp IaC, cloud và Kubernetes.

## Tích hợp policy enforcement vào CI/CD

Một pipeline có thể chia thành các giai đoạn:

```mermaid
flowchart TD
    A[Pull request] --> B[Format và validate]
    B --> C[Static IaC scan và secret scan]
    C --> D[Terraform plan]
    D --> E[Export plan JSON]
    E --> F[OPA/Conftest hoặc policy engine]
    F --> G{Policy đạt?}
    G -- Không --> H[Block hoặc yêu cầu exception]
    H --> I[Sửa mã hoặc xin phê duyệt ngoại lệ]
    I --> A
    G -- Có --> J[Review diff và plan]
    J --> K[Approval môi trường]
    K --> L[Apply saved plan]
    L --> M[Live compliance và drift monitoring]
    M --> N[Finding, remediation hoặc audit]
```

Trình tự tham khảo:

1. **Pull request:** nhận thay đổi mã và metadata yêu cầu.
2. **Kiểm tra tĩnh:** format, validate, lint, quét secret và IaC scanner.
3. **Plan:** dùng backend, provider và đầu vào đúng môi trường để tạo plan.
4. **Policy evaluation:** đánh giá plan JSON theo policy bundle đã pin phiên bản.
5. **Review:** người có trách nhiệm đọc diff, plan, policy result và các cảnh báo.
6. **Approval:** yêu cầu phê duyệt riêng cho môi trường hoặc thay đổi rủi ro cao.
7. **Apply:** áp dụng plan đã review nếu nó còn hợp lệ.
8. **Post-deployment:** kiểm tra compliance trên tài nguyên thực tế và lưu audit record.

Nếu plan thay đổi sau khi review hoặc không còn hợp lệ vì state/đầu vào đã đổi, cần tạo plan mới và chạy policy lại. Không áp dụng một plan mới mà chưa qua kiểm tra và phê duyệt tương ứng.

### Fail closed và fail open

Khi policy engine không chạy được, pipeline cần có hành vi đã được quyết định trước:

- **Fail closed:** không cho phép triển khai khi không thể xác minh chính sách. Phù hợp với policy bảo mật trọng yếu hoặc môi trường production.
- **Fail open:** cho phép tiếp tục trong điều kiện ngoại lệ đã định nghĩa, thường chỉ dành cho kiểm tra tư vấn hoặc hệ thống ít rủi ro; phải ghi nhận lỗi và có biện pháp bù trừ.

Không nên vô tình fail open chỉ vì job policy bị lỗi, hết timeout hoặc không tải được policy bundle. Với policy bắt buộc, lỗi đánh giá phải được xem là không thể xác minh tuân thủ và chặn bước apply cho tới khi xử lý.

## Bảo vệ dữ liệu trong policy evaluation

Plan JSON, state và log có thể chứa thông tin nhạy cảm như địa chỉ nội bộ, tên tài nguyên, cấu hình mạng, định danh tài khoản hoặc secret. Dù Terraform đánh dấu một output là `sensitive`, giá trị vẫn có thể xuất hiện trong state hoặc plan file.

Khi triển khai policy engine:

- Giới hạn quyền đọc plan artifact cho job và reviewer cần thiết.
- Không upload plan JSON vào artifact công khai hoặc paste toàn bộ vào pull request.
- Chỉ đưa các trường cần thiết vào log và thông điệp vi phạm.
- Không ghi giá trị secret trong policy result, exception hoặc fingerprint.
- Bảo vệ policy bundle và fixture nếu chúng chứa chi tiết kiến trúc nội bộ.
- Dùng danh tính riêng cho scanner và policy evaluator; không cấp quyền apply nếu không cần.
- Xóa artifact theo thời hạn lưu trữ và yêu cầu kiểm toán của tổ chức.

Policy engine nên nhận dữ liệu đã được kiểm soát và chạy trong môi trường có quyền tối thiểu. Một policy chỉ đọc plan JSON thường không cần quyền gọi API cloud.

## Xử lý vi phạm chính sách

Khi một policy thất bại, thông báo cần giúp người phát triển sửa đúng vấn đề. Một kết quả hữu ích nên có policy ID, mức độ, resource address, thuộc tính vi phạm, lý do và hướng khắc phục.

Quy trình xử lý:

1. Xác định policy ID và resource bị ảnh hưởng.
2. Đọc điều kiện vi phạm và kiểm tra dữ liệu đầu vào mà policy đã đánh giá.
3. Xác định đây là lỗi cấu hình, thay đổi ngoài ý muốn hay trường hợp cần ngoại lệ.
4. Nếu cấu hình sai, sửa mã và tạo plan mới.
5. Nếu cần ngoại lệ, cung cấp lý do, owner, phạm vi, thời hạn và biện pháp bù trừ để người có thẩm quyền review.
6. Chạy lại policy trên đúng plan sau chỉnh sửa.
7. Lưu kết quả, quyết định và bằng chứng để kiểm toán.

Không nên sửa policy để làm một PR cụ thể chuyển sang pass nếu không có thay đổi yêu cầu chính sách được phê duyệt. Thay đổi policy có phạm vi ảnh hưởng rộng và cần được review độc lập như một thay đổi mã quan trọng.

## Ví dụ tổng hợp: chặn storage public và yêu cầu mã hóa

Giả sử tổ chức quy định bucket lưu trữ production không được public và phải mã hóa dữ liệu. Quy trình có thể gồm:

1. Scanner mã kiểm tra cấu hình bucket và các resource public access block/encryption liên quan.
2. Terraform plan cho biết bucket mới được tạo, policy nào được gắn và public access block có bị xóa hay không.
3. Policy engine đánh giá thuộc tính plan để từ chối cấu hình public hoặc thiếu encryption theo schema provider.
4. Reviewer xác nhận resource nằm đúng account/region, policy không bị hạ cấp và plan không xóa cấu hình bảo vệ hiện có.
5. Sau approval, pipeline apply saved plan.
6. Dịch vụ compliance của cloud tiếp tục kiểm tra bucket thực tế. Nếu người vận hành thay đổi policy hoặc tắt mã hóa sau đó, finding được gửi tới owner.
7. Owner điều tra audit log, khôi phục cấu hình qua IaC và chạy lại kiểm tra.

Ở ví dụ này, kiểm tra mã phát hiện vấn đề trước plan; policy trên plan đánh giá hành động cụ thể; cloud compliance phát hiện thay đổi sau triển khai. Nếu chỉ có một bước kiểm tra, có thể còn khoảng trống ở các thời điểm khác nhau.

## Đo lường hiệu quả policy enforcement

Policy enforcement cần được đo bằng khả năng giảm rủi ro và hỗ trợ phát triển, không chỉ bằng số lượng rule hoặc số lần pipeline bị chặn.

Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa |
|---|---|
| Policy coverage | Tỷ lệ tài nguyên, module hoặc môi trường quan trọng được policy bao phủ |
| Violation rate | Tỷ lệ plan hoặc tài nguyên thực tế có vi phạm |
| Block rate | Tỷ lệ thay đổi bị chặn bởi policy bắt buộc |
| False positive rate | Tỷ lệ cảnh báo không phản ánh vi phạm thực tế |
| Exception count and age | Số ngoại lệ đang hiệu lực và thời gian tồn tại |
| Remediation time | Thời gian từ phát hiện vi phạm đến khi xử lý và xác minh |
| Repeat violation rate | Tỷ lệ vi phạm tái diễn sau khi đã khắc phục |
| Policy test coverage | Tỷ lệ rule có test case hợp lệ, vi phạm và biên |

Nếu số lần block cao nhưng phần lớn là false positive, policy cần được điều chỉnh hoặc làm rõ thông điệp. Nếu ngoại lệ tăng liên tục, có thể chính sách không phù hợp với thực tế hoặc quy trình thiết kế chưa tính đến trường hợp hợp lệ. Nếu coverage thấp, cần bổ sung kiểm tra ở những lớp còn thiếu.

## Những sai lầm thường gặp

- **Chỉ quét mã nguồn:** không thấy được hành động cụ thể sau khi tính state/provider và không phát hiện thay đổi xảy ra sau triển khai. Bổ sung plan và live compliance.
- **Chỉ kiểm tra plan:** không phát hiện drift xuất hiện sau apply hoặc tài nguyên ngoài state. Dùng audit log và kiểm tra tài nguyên thực tế.
- **Policy không có owner:** rule nhanh chóng lỗi thời hoặc tạo false positive. Gắn chủ sở hữu và quy trình review.
- **Không kiểm thử policy:** một thay đổi nhỏ trong Rego hoặc schema có thể làm rule không còn phát hiện vi phạm. Dùng fixture và test dương/âm.
- **Dùng warn cho mọi vi phạm:** cảnh báo mất ý nghĩa và không ngăn rủi ro trọng yếu. Phân loại deny/warn/info theo mức độ.
- **Ngoại lệ không thời hạn:** ngoại lệ trở thành đường vòng vĩnh viễn. Yêu cầu owner, phạm vi và expiry.
- **Fail open khi policy engine lỗi:** thay đổi có thể được apply mà không được đánh giá. Chọn hành vi lỗi rõ ràng theo mức rủi ro.
- **Lộ plan JSON:** artifact có thể chứa dữ liệu nhạy cảm. Bảo vệ quyền truy cập, log và thời gian lưu.
- **Policy chỉ kiểm tra một dạng resource:** cùng một cấu hình có thể được biểu diễn bằng resource hoặc module khác. Bao phủ các cách triển khai thực tế.
- **Sửa policy để bỏ qua một lần vi phạm:** làm suy yếu chuẩn chung. Dùng exception có kiểm soát hoặc thay đổi policy qua review riêng.
- **Không kiểm tra sau triển khai:** tài nguyên có thể bị thay đổi thủ công sau khi pipeline thành công. Kết hợp cloud policy, audit và drift scan.

## Checklist triển khai policy enforcement

Trước khi đưa chính sách vào pipeline bắt buộc, hãy xác nhận:

- Yêu cầu được viết thành điều kiện rõ, có phạm vi và lý do.
- Có policy ID, severity, owner và thông điệp khắc phục.
- Xác định policy chạy trên mã, plan, tài nguyên thực tế hay nhiều lớp.
- Policy bundle và engine được version hóa, khóa phiên bản và kiểm thử.
- Có test case cho pass, deny, dữ liệu thiếu và cấu trúc resource liên quan.
- Pipeline dùng đúng commit, biến, provider, module và môi trường.
- Policy được chạy lại khi plan thay đổi.
- Quy tắc deny/warn/info và hành vi fail closed/open được quyết định rõ.
- Ngoại lệ có owner, lý do, phạm vi, approval, biện pháp bù trừ và ngày hết hạn.
- Plan JSON, state, log và policy artifacts được bảo vệ.
- Có guardrail ở cloud hoặc Kubernetes khi cần chặn thay đổi ngoài CI/CD.
- Có cơ chế kiểm tra compliance sau triển khai và xử lý drift.
- Có chỉ số coverage, false positive, exception age và remediation time.

## Kết luận

Kiểm tra chính sách trên mã, plan và tài nguyên thực tế tạo thành một hệ thống kiểm soát nhiều lớp cho IaC. Quét mã giúp phát hiện lỗi sớm; policy trên plan đánh giá hành động cụ thể trước apply; guardrail và compliance monitoring ở nền tảng phát hiện hoặc ngăn thay đổi ngoài pipeline.

Khi policy được quản lý như mã, có owner, phiên bản, kiểm thử và ngoại lệ có thời hạn, nhóm có thể áp dụng quy tắc nhất quán mà vẫn xử lý được nhu cầu hợp lệ. Kết hợp kiểm tra tự động với review, quyền tối thiểu, bảo vệ artifact và giám sát sau triển khai giúp quy trình CI/CD ngăn thay đổi rủi ro, truy vết quyết định và duy trì hạ tầng phù hợp với yêu cầu của tổ chức.
