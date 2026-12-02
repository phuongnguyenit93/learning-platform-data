# Mục đích của trạng thái và sự khác nhau giữa các công cụ IaC

Infrastructure as Code (IaC) mô tả hạ tầng bằng mã để có thể tạo, thay đổi và tái tạo môi trường một cách có kiểm soát. Khi công cụ áp dụng cấu hình, nó cần biết tài nguyên nào đang được quản lý, tài nguyên đó tương ứng với đối tượng nào trên nền tảng và trạng thái hiện tại khác gì với trạng thái mong muốn. Thông tin này thường được gọi là **state** (trạng thái quản lý).

State giúp công cụ nhận diện tài nguyên, lập kế hoạch thay đổi, theo dõi kết quả và phối hợp các lần chạy. Tuy nhiên, mỗi công cụ IaC lưu trữ và sử dụng trạng thái theo cách khác nhau. Terraform và OpenTofu duy trì state riêng; Pulumi lưu checkpoint theo stack; CloudFormation quản lý trạng thái stack trên dịch vụ AWS; Ansible thường kiểm tra trạng thái trực tiếp trên máy đích; Kubernetes lưu đối tượng trong cơ sở dữ liệu của cluster và dùng controller để hội tụ.

Hiểu sự khác nhau này giúp chọn đúng công cụ, thiết kế nơi lưu state, bảo vệ dữ liệu nhạy cảm và tránh thao tác làm mất liên kết giữa mã với tài nguyên thực tế.

## 1. State là gì?

State là thông tin mà một công cụ quản lý để ghi nhận các đối tượng hạ tầng mà nó chịu trách nhiệm và những thuộc tính cần thiết cho các lần thực thi tiếp theo. Tùy công cụ, state có thể chứa định danh tài nguyên, thuộc tính do provider trả về, quan hệ phụ thuộc, output, metadata, phiên bản hoặc lịch sử cập nhật.

Ví dụ, mã Terraform khai báo một bucket lưu log. Sau khi tạo thành công, công cụ cần ghi nhận resource address trong cấu hình tương ứng với bucket có tên và ID cụ thể trên cloud. Nếu không có liên kết đó, công cụ khó xác định bucket nào cần cập nhật hoặc xóa khi cấu hình thay đổi.

Cần phân biệt ba khái niệm:

- **Desired state:** trạng thái mà mã và các đầu vào đã khai báo yêu cầu hệ thống đạt được.
- **Recorded state:** trạng thái và liên kết tài nguyên mà công cụ quản lý đã ghi nhận.
- **Actual state:** trạng thái thực tế đang tồn tại trên nền tảng hoặc máy chủ đích.

Trong điều kiện bình thường, công cụ đối chiếu các thông tin này để xác định hành động tiếp theo. Người vận hành có thể sửa tài nguyên trực tiếp trên console, một controller có thể thay đổi số lượng instance hoặc nhà cung cấp có thể cập nhật metadata. Khi đó actual state có thể khác recorded state hoặc desired state.

~~~mermaid
flowchart TD
    A["Mã IaC và đầu vào"] --> B["Desired state"]
    C["State của công cụ"] --> D["Recorded state"]
    E["Cloud API hoặc máy chủ đích"] --> F["Actual state"]
    B --> G["Đối chiếu và lập kế hoạch"]
    D --> G
    F --> G
    G --> H["Tạo, cập nhật, giữ nguyên hoặc thu hồi"]
    H --> I["Ghi nhận kết quả"]
    I --> C
~~~

State không thay thế mã nguồn và cũng không phải bản sao lưu dữ liệu ứng dụng. Mã mô tả điều nhóm muốn quản lý; state giúp công cụ theo dõi những đối tượng tương ứng; backup dữ liệu cần được thiết kế và kiểm thử theo quy trình riêng.

## 2. Vì sao công cụ IaC cần state?

### Nhận diện tài nguyên đã được quản lý

Tên resource trong mã thường là tên logic, không nhất thiết là ID mà nền tảng cấp. Ví dụ, **aws_instance.web** là địa chỉ trong cấu hình Terraform, còn instance ID có thể là một chuỗi do AWS tạo. State lưu mối liên hệ giữa hai định danh này.

Nếu thiếu liên kết, công cụ có thể không biết một tài nguyên đã tồn tại có phải là đối tượng mà cấu hình đang mô tả hay không. Việc tạo lại tài nguyên trong trường hợp đó có thể dẫn tới trùng lặp, chi phí hoặc gián đoạn.

### Tính toán thay đổi

Công cụ cần biết thuộc tính nào đã được cấu hình, thuộc tính nào do provider trả về và thay đổi nào có thể thực hiện tại chỗ hay cần thay thế tài nguyên. State cung cấp dữ liệu cho quá trình lập kế hoạch cùng với cấu hình và thông tin đọc từ hệ thống đích.

### Duy trì tham chiếu và phụ thuộc

Một tài nguyên có thể cần ID, địa chỉ hoặc thuộc tính của tài nguyên khác. State giúp công cụ giữ thông tin đã biết giữa các lần chạy, trong khi dependency graph xác định thứ tự tạo, cập nhật và xóa.

### Theo dõi kết quả sau thực thi

Khi một thao tác hoàn tất, công cụ cập nhật thông tin trạng thái để lần chạy tiếp theo biết điều gì đã được thực hiện. Điều này đặc biệt quan trọng khi một đợt triển khai có nhiều tài nguyên và một số thao tác thành công trước khi thao tác khác gặp lỗi.

### Phối hợp nhiều lần chạy

Trong môi trường nhóm, nhiều người hoặc pipeline có thể cùng thay đổi một tập tài nguyên. Backend và cơ chế khóa phù hợp giúp ngăn các lần ghi state xung đột. Cách khóa và phạm vi phối hợp khác nhau giữa các công cụ.

## 3. Terraform và OpenTofu: state ánh xạ địa chỉ resource với tài nguyên thực

Terraform và OpenTofu dùng mô hình khai báo, trong đó state là thành phần trung tâm để theo dõi tài nguyên mà một cấu hình quản lý.

Một state thường ghi nhận:

- Địa chỉ resource hoặc module trong cấu hình.
- Định danh tài nguyên thực trên nền tảng.
- Thuộc tính hiện tại mà provider đã đọc hoặc trả về.
- Metadata cần thiết cho provider và quá trình quản lý.
- Quan hệ giữa cấu hình và đối tượng đã được tạo.
- Outputs và một số thông tin phục vụ quản lý state.

Ví dụ:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "payments-prod-logs"

  tags = {
    Environment = "prod"
    ManagedBy   = "terraform"
  }
}

output "logs_bucket_name" {
  value = aws_s3_bucket.logs.bucket
}
~~~

Sau khi apply, Terraform lưu liên kết giữa **aws_s3_bucket.logs** và bucket thực tế. Lệnh **terraform state list** có thể liệt kê địa chỉ resource mà state đang quản lý. Lệnh **terraform state show** hiển thị thông tin của một địa chỉ cụ thể.

### State local và remote

Mặc định, Terraform có thể lưu state trong file local **terraform.tfstate**. Cách này thuận tiện khi học hoặc thử nghiệm cá nhân, nhưng không phù hợp để nhiều người cùng thao tác nếu không có quy trình phối hợp và bảo vệ file.

Với nhóm làm việc, state thường được lưu ở remote backend hoặc dịch vụ quản lý state. Backend có thể cung cấp lưu trữ tập trung, mã hóa, kiểm soát truy cập, versioning và locking tùy loại backend.

Ví dụ cấu hình backend S3:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "payments/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    use_lockfile = true
  }
}
~~~

Đây là ví dụ cấu hình backend; khả năng và cú pháp locking phụ thuộc phiên bản Terraform và backend đang dùng. Cần kiểm tra tài liệu phiên bản cụ thể, cấu hình quyền truy cập và khả năng khôi phục state. Không phải mọi backend đều cung cấp cùng một cơ chế khóa.

### Làm mới, drift và import

Trong quá trình plan, Terraform có thể đọc lại thuộc tính từ provider để so sánh với state và cấu hình. Khi tài nguyên bị sửa ngoài luồng, plan có thể cho thấy thay đổi cần khôi phục hoặc cập nhật mã.

Một số lệnh thường gặp:

~~~bash
terraform plan
terraform state list
terraform state show aws_s3_bucket.logs
terraform plan -refresh-only
~~~

**terraform plan -refresh-only** giúp xem những khác biệt từ nền tảng sẽ cập nhật vào state như thế nào. Nó không đưa tài nguyên về desired state. Sau khi đánh giá, cần quyết định có chấp nhận thay đổi vào state hay cập nhật mã rồi chạy plan thông thường.

Khi tài nguyên đã tồn tại nhưng chưa được state quản lý, có thể dùng import block hoặc quy trình import phù hợp. Import chỉ liên kết đối tượng với địa chỉ resource; cấu hình vẫn cần được hoàn thiện và plan phải được xem xét.

OpenTofu có mô hình state tương tự Terraform vì được phát triển từ mã nguồn Terraform trước đây. Tuy vậy, phiên bản, provider, backend, tính năng và chi tiết triển khai có thể khác theo thời gian. Không nên mặc định mọi hành vi hoặc tính năng mới của hai dự án luôn giống nhau; hãy kiểm tra tài liệu của đúng phiên bản đang triển khai.

## 4. Pulumi: checkpoint theo stack

Pulumi cũng quản lý hạ tầng theo mô hình khai báo, nhưng người dùng mô tả tài nguyên bằng ngôn ngữ lập trình như TypeScript, Python, Go, C# hoặc YAML. Trạng thái được lưu theo **stack**. Stack thường đại diện cho một bản triển khai độc lập, chẳng hạn một ứng dụng ở môi trường dev hoặc production.

Pulumi state lưu thông tin về các resource mà stack quản lý, gồm URN, định danh tài nguyên từ provider, thuộc tính đầu ra, quan hệ phụ thuộc và metadata cần cho các lần cập nhật tiếp theo. Sau mỗi thao tác cập nhật, Pulumi lưu checkpoint để tiếp tục quản lý stack.

Ví dụ TypeScript:

~~~typescript
import * as aws from "@pulumi/aws";

const logsBucket = new aws.s3.Bucket("logs", {
    tags: {
        Environment: "prod",
        ManagedBy: "pulumi",
    },
});

export const logsBucketName = logsBucket.bucket;
~~~

Pulumi dùng tên logic trong chương trình để tạo URN cho resource và lưu liên kết với bucket thực. Lệnh **pulumi preview** cho biết thay đổi dự kiến; **pulumi up** thực hiện cập nhật; **pulumi refresh** đối chiếu thông tin với nhà cung cấp và cập nhật state theo trạng thái được đọc.

### Backend và bảo vệ state

Pulumi có thể dùng Pulumi Cloud hoặc backend tự quản lý (DIY) như object storage được hỗ trợ. Backend quyết định nơi lưu checkpoint, lịch sử cập nhật và một số khả năng phối hợp, khôi phục hoặc khóa. Cần chọn backend theo yêu cầu về quyền truy cập, lưu giữ, audit và vận hành.

Pulumi hỗ trợ mã hóa secret trong state thông qua cơ chế secrets provider. Tuy nhiên, việc đánh dấu một giá trị là secret không thay thế việc bảo vệ backend, quyền truy cập, log và bản sao lưu. Người vận hành cần cấu hình secrets provider và bảo vệ khóa mã hóa phù hợp.

Các lệnh thường dùng:

~~~bash
pulumi stack
pulumi preview
pulumi up
pulumi refresh
pulumi stack export
~~~

**pulumi stack export** xuất dữ liệu state của stack; file xuất ra cần được bảo vệ như dữ liệu nhạy cảm. Chỉ thực hiện thao tác chỉnh sửa hoặc nhập state theo quy trình có backup và kiểm tra.

## 5. AWS CloudFormation: dịch vụ quản lý trạng thái stack

CloudFormation quản lý tài nguyên AWS theo stack. Người dùng cung cấp template mô tả tài nguyên và thuộc tính mong muốn; dịch vụ CloudFormation lưu thông tin về stack, trạng thái thao tác, resource trong stack, physical ID, parameters, outputs và sự kiện triển khai.

Khác với mô hình file state mà nhóm tự quản lý trong Terraform, trạng thái stack CloudFormation được dịch vụ AWS quản lý. Người dùng làm việc thông qua stack, template, change set, events và drift detection.

Ví dụ template:

~~~yaml
AWSTemplateFormatVersion: "2010-09-09"
Resources:
  LogsBucket:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: payments-prod-logs
      Tags:
        - Key: Environment
          Value: prod
        - Key: ManagedBy
          Value: cloudformation

Outputs:
  LogsBucketName:
    Value: !Ref LogsBucket
~~~

Khi tạo hoặc cập nhật stack, CloudFormation theo dõi trạng thái từng resource và tiến trình của stack. Change set giúp xem các thay đổi dự kiến trước khi thực thi. Stack events hỗ trợ xác định resource nào thành công hoặc thất bại.

CloudFormation có drift detection để so sánh một số thuộc tính hiện tại của tài nguyên với cấu hình stack. Khả năng phát hiện phụ thuộc loại resource và thuộc tính được hỗ trợ. Nếu tài nguyên được sửa thủ công, nhóm cần xem kết quả drift và quyết định cập nhật template, khôi phục tài nguyên hoặc xử lý ngoại lệ.

AWS CDK là một cách viết định nghĩa hạ tầng bằng ngôn ngữ lập trình rồi synthesize thành CloudFormation template. Khi triển khai theo mô hình CloudFormation, dịch vụ CloudFormation vẫn quản lý trạng thái stack và tài nguyên.

## 6. Ansible: kiểm tra trạng thái trên máy đích thay vì state file trung tâm

Ansible thường được dùng cho configuration management và automation. Playbook mô tả các task cần thực hiện trên nhóm máy trong inventory. Nhiều module Ansible có tính idempotent: chúng kiểm tra trạng thái hiện tại của máy đích và chỉ thay đổi khi cần.

Ví dụ:

~~~yaml
- name: Configure web servers
  hosts: web
  become: true

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure Nginx is running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
~~~

Khi chạy playbook, module kết nối tới máy đích, kiểm tra gói và service, rồi thực hiện thay đổi cần thiết. Ansible không yêu cầu một state file trung tâm ánh xạ mỗi resource address sang physical ID theo cách Terraform làm.

Ansible có inventory để xác định máy đích, facts để thu thập thông tin hệ thống và có thể dùng fact cache hoặc Automation Controller/AWX để lưu một số dữ liệu vận hành, lịch sử job và kết quả. Những dữ liệu này không đồng nghĩa với state quản lý vòng đời tài nguyên theo mô hình Terraform.

Điều đó không có nghĩa Ansible không quan tâm trạng thái. Trạng thái được kiểm tra trực tiếp trên máy đích qua module và tác vụ. Khả năng phát hiện drift, chạy lại an toàn và báo cáo phụ thuộc vào module được dùng, cách viết task và cơ chế lưu kết quả của môi trường automation.

## 7. Kubernetes: trạng thái đối tượng trong cluster và controller hội tụ

Kubernetes lưu các đối tượng API của cluster trong kho dữ liệu của control plane (etcd). Người dùng khai báo trạng thái mong muốn qua manifest hoặc API. Controller liên tục quan sát trạng thái hiện tại và thực hiện hành động để đưa cluster về trạng thái mong muốn.

Ví dụ Deployment yêu cầu ba replica:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
~~~

Kubernetes API server lưu đối tượng Deployment. Deployment controller tạo ReplicaSet và điều chỉnh số Pod. Nếu một Pod bị xóa, controller có thể tạo Pod khác để duy trì số replica, miễn là cluster có đủ tài nguyên và các điều kiện scheduling cho phép.

Đây là mô hình reconciliation liên tục. Trạng thái cluster được lưu trong etcd, còn controller chịu trách nhiệm hội tụ từng loại đối tượng. Người dùng không phải duy trì một state file riêng cho từng Pod.

### GitOps và ranh giới với IaC state

Trong mô hình GitOps, Git repository thường là nguồn mong muốn đã được review; agent trong cluster so sánh nội dung Git với đối tượng API hiện có và áp dụng thay đổi. Cluster vẫn lưu trạng thái đối tượng trong etcd.

Nếu Terraform quản lý tài nguyên Kubernetes qua provider, Terraform còn có state riêng để ánh xạ resource trong cấu hình Terraform tới đối tượng Kubernetes. Khi đó có hai lớp trạng thái với vai trò khác nhau: Terraform state theo dõi tài nguyên mà Terraform quản lý; etcd lưu các đối tượng API của cluster. Cần phân công rõ trường hoặc tài nguyên do Terraform, Helm, GitOps controller hay Kubernetes controller sở hữu để tránh nhiều công cụ cùng ghi đè.

## 8. So sánh mô hình state giữa các công cụ

| Công cụ/mô hình | Nơi hoặc cách lưu trạng thái | Đơn vị quản lý chính | Cách đối chiếu và cập nhật |
|---|---|---|---|
| Terraform | State file local hoặc remote backend | Resource address và module trong cấu hình | Plan/refresh so sánh cấu hình, state và dữ liệu provider; apply ghi kết quả |
| OpenTofu | State file local hoặc remote backend | Resource address và module | Mô hình gần Terraform; kiểm tra khác biệt theo phiên bản/backend |
| Pulumi | Checkpoint trong backend của stack | Resource URN trong stack | Preview, update, refresh; backend lưu checkpoint |
| AWS CloudFormation | Dịch vụ CloudFormation quản lý stack | Stack và các resource thuộc stack | Change set, stack events, drift detection và update |
| Ansible | Thường không có state file trung tâm kiểu Terraform; kiểm tra trên máy đích | Host, inventory và task | Module đọc trạng thái và áp dụng thay đổi khi cần |
| Kubernetes | Đối tượng API được lưu trong etcd | Object trong cluster | Controller liên tục reconcile desired state và actual state |

Điểm khác biệt quan trọng không đơn giản là công cụ nào “có state” và công cụ nào “không có state”. Tất cả đều làm việc với trạng thái theo cách nào đó. Cần xem công cụ lưu những gì, ai chịu trách nhiệm cập nhật, phạm vi trạng thái là một resource, stack, cloud stack, host hay cluster object, và cơ chế phối hợp ra sao.

## 9. Bảo vệ state vì có thể chứa dữ liệu nhạy cảm

State có thể chứa địa chỉ nội bộ, thuộc tính cấu hình, thông tin kết nối hoặc giá trị bí mật do provider trả về. Một số công cụ có thể lưu secret trong state dù giá trị đã được đánh dấu sensitive trong mã.

Trong Terraform, **sensitive = true** chủ yếu kiểm soát việc hiển thị giá trị trong output của CLI và một số giao diện. Nó không tự động loại bỏ secret khỏi state. Cần bảo vệ state như một tài sản nhạy cảm:

- Dùng remote backend được phê duyệt khi làm việc nhóm.
- Bật mã hóa khi truyền và khi lưu trữ.
- Giới hạn quyền đọc/ghi theo nguyên tắc tối thiểu.
- Bật versioning hoặc cơ chế backup phù hợp.
- Không commit **terraform.tfstate**, file backup hoặc plan có thể chứa dữ liệu nhạy cảm vào repository.
- Không gửi state qua chat hoặc lưu ở nơi chia sẻ không kiểm soát.
- Kiểm tra log, artifact CI và output trước khi chia sẻ.
- Có quy trình khôi phục và xử lý khi state bị lộ.

Pulumi có secrets provider để mã hóa giá trị secret trong state. Dù vậy, quyền truy cập backend và bản sao lưu vẫn cần được kiểm soát. CloudFormation giữ trạng thái stack trên dịch vụ AWS, nhưng quyền thao tác stack, template, parameters, outputs và secrets tham chiếu vẫn cần bảo vệ. Ansible có thể dùng Ansible Vault hoặc secrets manager để bảo vệ dữ liệu nhạy cảm trong inventory và playbook; log job cũng cần được kiểm soát.

## 10. Locking và phối hợp các lần cập nhật

Hai người cùng ghi state hoặc cùng cập nhật một stack có thể tạo ra kết quả không nhất quán. Cơ chế phối hợp phụ thuộc công cụ:

- **Terraform/OpenTofu:** backend có thể hỗ trợ state locking để ngăn nhiều tiến trình ghi cùng state đồng thời. Phải xác nhận backend cụ thể có hỗ trợ locking và cấu hình đúng. Không tự ý force-unlock khi chưa biết tiến trình giữ khóa đã dừng hay chưa.
- **Pulumi:** backend quản lý stack và quá trình update; khả năng khóa, lịch sử và phối hợp phụ thuộc backend. Dùng backend và quy trình update được tổ chức chuẩn hóa.
- **CloudFormation:** dịch vụ quản lý trạng thái operation của stack. Một stack đang ở trạng thái thao tác có thể không chấp nhận update mới cho đến khi operation trước kết thúc hoặc được xử lý.
- **Ansible:** không có state lock tương đương Terraform cho mọi playbook. Cần kiểm soát concurrency ở Automation Controller, CI/CD, inventory hoặc quy trình vận hành; chú ý khi nhiều job cùng sửa một host.
- **Kubernetes:** API server sử dụng cơ chế cập nhật đối tượng và resourceVersion để phát hiện xung đột cập nhật. Controller và client cần xử lý conflict/retry theo API; đây không phải state file lock của Terraform.

State locking không thay thế phân quyền. Người dùng vẫn cần quyền phù hợp và quy trình review để tránh một tiến trình hợp lệ nhưng không được phép thay đổi tài nguyên quan trọng.

## 11. Drift, refresh và khôi phục

Drift xuất hiện khi actual state khác với trạng thái mà công cụ hoặc mã mong đợi. Nguyên nhân có thể là thao tác thủ công, một công cụ khác, controller runtime hoặc thay đổi từ nhà cung cấp.

Cách phát hiện và xử lý tùy công cụ:

| Công cụ | Cách phát hiện thường gặp | Hướng xử lý |
|---|---|---|
| Terraform/OpenTofu | Plan có refresh, refresh-only, đọc state và kiểm tra provider | Xác định thay đổi hợp lệ hay sai lệch; cập nhật mã hoặc apply để hội tụ |
| Pulumi | Refresh và preview | Cập nhật checkpoint, chỉnh chương trình hoặc khôi phục tài nguyên theo ý định |
| CloudFormation | Drift detection cho resource/property được hỗ trợ | Cập nhật template, khôi phục cấu hình hoặc xử lý resource drift |
| Ansible | Chạy lại playbook và xem task changed/failed; kiểm tra trực tiếp target | Đưa máy đích về cấu hình được khai báo, bổ sung kiểm tra cho task đặc thù |
| Kubernetes | Quan sát object và trạng thái controller; công cụ GitOps có thể báo lệch Git/cluster | Sửa manifest hoặc để controller reconcile theo nguồn mong muốn có thẩm quyền |

Khi phát hiện drift, không nên áp dụng ngay mọi hành động khôi phục. Một thay đổi thủ công có thể đang là biện pháp ứng phó sự cố. Trước tiên, xác định ai đã thay đổi, vì sao, thuộc tính nào bị tác động và công cụ nào có quyền sở hữu thuộc tính đó.

### Quy trình xử lý an toàn

1. Thu thập plan, diff, audit log và trạng thái thực tế.
2. Xác định thay đổi là hợp lệ, ngoài ý muốn hay do controller runtime.
3. Xác định nguồn quản lý có thẩm quyền cho tài nguyên hoặc thuộc tính.
4. Nếu thay đổi hợp lệ và cần duy trì, cập nhật mã hoặc cấu hình mong muốn.
5. Nếu thay đổi không được phép, review kế hoạch khôi phục và tác động tới dữ liệu/dịch vụ.
6. Thực hiện qua công cụ chịu trách nhiệm, với quyền và khóa phù hợp.
7. Xác minh trạng thái sau cập nhật và ghi lại nguyên nhân.

## 12. Tách state theo môi trường và phạm vi sở hữu

Một tổ chức thường có dev, staging và production. Việc tách trạng thái giúp giới hạn phạm vi thay đổi và quyền truy cập. Cách tách có thể là workspace, stack, backend key, CloudFormation stack hoặc inventory/nhóm host tùy công cụ.

Các nguyên tắc nên xem xét:

- Mỗi môi trường cần ranh giới trạng thái và quyền truy cập rõ.
- Production nên có quyền triển khai hạn chế và quy trình phê duyệt phù hợp.
- Không để hai state độc lập cùng quản lý một tài nguyên.
- Tài nguyên dùng chung giữa môi trường cần có chủ sở hữu và giao diện chia sẻ rõ.
- Truyền dữ liệu giữa state qua outputs, remote-state interface hoặc dịch vụ cấu hình có kiểm soát; không đọc trực tiếp file state của nhóm khác nếu không có quy trình.
- Có kế hoạch backup, versioning và phục hồi riêng cho mỗi phạm vi.

Tách state quá nhỏ làm tăng số backend, khóa, pipeline và quan hệ phụ thuộc liên state. Tách quá rộng làm một thay đổi nhỏ có thể ảnh hưởng nhiều tài nguyên không liên quan. Ranh giới nên dựa trên quyền sở hữu, vòng đời, tần suất thay đổi và phạm vi sự cố.

## 13. Khi chọn công cụ, hãy xem mô hình trạng thái phù hợp với cách vận hành

Không nên chọn công cụ chỉ dựa vào ngôn ngữ hoặc cú pháp. Hãy xem nhóm cần quản lý loại đối tượng nào và muốn phối hợp thay đổi ra sao.

| Nhu cầu | Mô hình có thể phù hợp | Điều cần cân nhắc |
|---|---|---|
| Quản lý nhiều tài nguyên cloud qua provider và dependency graph | Terraform hoặc OpenTofu | Backend, locking, state backup, provider lifecycle |
| Dùng ngôn ngữ lập trình và abstraction quen thuộc để định nghĩa cloud resource | Pulumi | Stack boundary, backend, secrets provider, versioning |
| Quản lý tài nguyên AWS theo stack bằng dịch vụ AWS | CloudFormation hoặc AWS CDK triển khai qua CloudFormation | Change sets, stack events, drift support và giới hạn resource |
| Cấu hình hệ điều hành, package, user và service trên máy chủ | Ansible | Inventory, idempotent modules, job concurrency và secret handling |
| Duy trì trạng thái workload trong cluster | Kubernetes controllers và GitOps | etcd, RBAC, reconciliation và ownership giữa các controller |

Một tổ chức có thể kết hợp nhiều công cụ. Ví dụ, Terraform tạo mạng và cluster; Kubernetes/GitOps quản lý workload; Ansible cấu hình một số máy chủ truyền thống; secrets manager cung cấp credential. Khi kết hợp, cần ghi rõ công cụ nào sở hữu từng tài nguyên hoặc thuộc tính để tránh xung đột.

## 14. Những lỗi thường gặp

**Coi state là bản sao đầy đủ của hạ tầng.** State là dữ liệu quản lý mà công cụ cần, không nhất thiết chứa mọi chi tiết mới nhất của nền tảng. Hãy refresh hoặc đọc trạng thái thực tế khi cần.

**Coi state là mã nguồn mong muốn.** Thay đổi trực tiếp state không thay thế việc cập nhật cấu hình. Nếu thay đổi hợp lệ cần duy trì, hãy cập nhật mã hoặc nguồn mong muốn có thẩm quyền.

**Xóa state để sửa lỗi triển khai.** Xóa state có thể làm mất liên kết với tài nguyên đang tồn tại. Công cụ có thể đề xuất tạo lại hoặc không còn quản lý được tài nguyên cũ. Hãy backup, chẩn đoán và dùng import/move/state operation phù hợp.

**Commit state hoặc file export vào repository công khai.** State có thể chứa thông tin nhạy cảm. Cần bảo vệ quyền truy cập, mã hóa, backup và log.

**Cho rằng sensitive đồng nghĩa với mã hóa state.** Đánh dấu sensitive chủ yếu kiểm soát hiển thị; phải cấu hình bảo vệ state/backend riêng.

**Để nhiều công cụ quản lý cùng một tài nguyên hoặc thuộc tính.** Terraform, CloudFormation, Ansible, GitOps và người vận hành có thể ghi đè nhau. Hãy xác định một nguồn quản lý có thẩm quyền cho từng phạm vi.

**Nhầm inventory của Ansible với state của Terraform.** Inventory cho biết máy nào là mục tiêu của playbook; nó không tự động ánh xạ resource address tới physical resource và quản lý vòng đời theo mô hình Terraform.

**Bỏ qua locking hoặc concurrency.** Nhiều lần apply/update cùng ghi một trạng thái có thể tạo xung đột. Dùng backend và cơ chế điều phối phù hợp, không xóa khóa khi chưa điều tra.

**Không kiểm tra drift sau thay đổi thủ công.** Cấu hình thực tế có thể khác mã, làm môi trường mới không tái tạo được và lần triển khai tiếp theo có thể hoàn nguyên thay đổi quan trọng.

## 15. Ghi nhớ

State giúp công cụ IaC nhận diện đối tượng đang quản lý, tính toán thay đổi, duy trì liên kết và phối hợp các lần thực thi. Tuy nhiên, mỗi công cụ có mô hình riêng: Terraform/OpenTofu dùng state file hoặc remote backend; Pulumi dùng checkpoint theo stack; CloudFormation quản lý trạng thái stack trên dịch vụ AWS; Ansible kiểm tra trạng thái trực tiếp trên máy đích; Kubernetes lưu đối tượng trong etcd và dùng controller để hội tụ.

Khi thiết kế hệ thống, hãy xác định desired state, recorded state và actual state; chọn nơi lưu và cơ chế phối hợp phù hợp; bảo vệ state và bí mật; tách môi trường theo quyền sở hữu; và có quy trình phát hiện drift, backup, import và phục hồi. Quan trọng nhất là xác định rõ công cụ nào có thẩm quyền quản lý từng tài nguyên hoặc thuộc tính để các lớp tự động hóa phối hợp ổn định.
