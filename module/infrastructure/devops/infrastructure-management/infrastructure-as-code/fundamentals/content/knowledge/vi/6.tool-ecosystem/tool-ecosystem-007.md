# Công cụ có tệp trạng thái và công cụ lưu trạng thái theo cách khác

Các công cụ Infrastructure as Code (IaC) đều giúp mô tả, tạo hoặc điều chỉnh hạ tầng bằng mã, nhưng chúng không quản lý trạng thái theo cùng một cách. Một số công cụ duy trì state riêng để ánh xạ tài nguyên trong mã với đối tượng thực tế. Một số lưu trạng thái triển khai trong dịch vụ quản lý. Một số dựa vào kho dữ liệu của nền tảng đích. Cũng có công cụ thực thi tác vụ và kiểm tra trạng thái trực tiếp trên máy đích mà không duy trì một state mapping tập trung tương tự Terraform.

Hiểu cách mỗi công cụ lưu và sử dụng trạng thái giúp chọn đúng công cụ, thiết kế backend, phân chia quyền sở hữu và tránh xung đột khi nhiều hệ thống cùng quản lý một môi trường.

Bài viết tập trung vào bốn nhóm:

- Công cụ có state riêng, thường được biểu diễn bằng tệp state và có thể lưu ở máy cục bộ hoặc backend từ xa.
- Công cụ có state snapshot nhưng giao việc lưu trữ cho dịch vụ hoặc backend của công cụ.
- Công cụ dựa vào dịch vụ quản lý hạ tầng hoặc kho dữ liệu của nền tảng để giữ trạng thái.
- Công cụ thực thi cấu hình không duy trì một bản ánh xạ tài nguyên tập trung kiểu Terraform.

## 1. State giải quyết vấn đề gì?

Mã IaC mô tả trạng thái mong muốn. Nền tảng cloud hoặc hệ thống đích chứa trạng thái thực tế. Công cụ cần một cách để biết các khai báo trong mã tương ứng với đối tượng nào đang tồn tại.

Ví dụ, mã có thể khai báo một máy chủ tên application. Khi máy chủ được tạo, nền tảng trả về một định danh như instance ID. Ở lần chạy sau, công cụ cần biết khai báo application đang đại diện cho instance ID nào để đọc thuộc tính, phát hiện thay đổi, cập nhật hoặc hủy đúng đối tượng.

State có thể chứa:

- Địa chỉ tài nguyên trong cấu hình và định danh thực tế trên nền tảng.
- Thuộc tính tài nguyên mà provider đã đọc hoặc nhận được.
- Thông tin liên quan đến phụ thuộc và thứ tự quản lý.
- Thông tin về phiên bản, workspace, stack hoặc phạm vi triển khai.
- Một số dữ liệu nhạy cảm do provider hoặc công cụ trả về.

Có thể hình dung quan hệ giữa mã, state và hạ tầng như sau:

~~~mermaid
flowchart TD
    CONFIG["Mã IaC: trạng thái mong muốn"] --> ENGINE["Công cụ IaC"]
    STATE["State hoặc dữ liệu quản lý triển khai"] <--> ENGINE
    API["API của nền tảng / máy đích"] <--> ENGINE
    ENGINE --> PLAN["Đối chiếu và lập kế hoạch"]
    PLAN --> APPLY["Thực hiện thay đổi"]
    APPLY --> API
    APPLY --> STATE
~~~

State không phải lúc nào cũng là một file nằm trong thư mục dự án. Điều quan trọng là công cụ có một cơ chế xác định danh tính và trạng thái của đối tượng mà nó quản lý. Cơ chế đó có thể là file cục bộ, object storage, dịch vụ SaaS, cơ sở dữ liệu của nền tảng hoặc chính API server của hệ thống đích.

## 2. Nhóm công cụ dùng tệp state riêng

### Terraform và OpenTofu

Terraform và OpenTofu duy trì state để ánh xạ địa chỉ tài nguyên trong cấu hình với định danh của tài nguyên thực tế. Khi sử dụng backend local, state thường được lưu trong file terraform.tfstate tại thư mục làm việc.

Ví dụ cấu hình:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
  }
}
~~~

Sau khi áp dụng, state ghi nhận tài nguyên aws_instance.application tương ứng với máy chủ được tạo trên AWS. Lần chạy sau, công cụ đọc state và hỏi provider về trạng thái hiện tại để tính toán khác biệt.

Các lệnh thường dùng:

~~~bash
terraform init
terraform plan
terraform apply
terraform state list
terraform state show aws_instance.application
~~~

OpenTofu có mô hình sử dụng state và workflow tương tự. Cần quản lý tương thích phiên bản công cụ, provider và backend khi chia sẻ hoặc di chuyển state giữa các hệ thống.

### State cục bộ và state từ xa

Dùng state cục bộ phù hợp khi học tập, thử nghiệm hoặc làm việc cá nhân trên môi trường nhỏ. Tuy nhiên, khi nhiều người hoặc pipeline cùng quản lý một môi trường, file chỉ nằm trên máy của một người tạo ra các vấn đề:

- Thành viên khác không có state mới nhất.
- Máy bị mất hoặc hỏng có thể làm mất bản state.
- Hai người có thể chạy apply với các bản state khác nhau.
- Khó kiểm soát quyền truy cập, sao lưu và lịch sử thay đổi.
- Pipeline CI/CD khó dùng chung trạng thái với máy phát triển.

Với môi trường dùng chung, state thường được lưu trong backend từ xa như object storage, dịch vụ Terraform chuyên dụng hoặc backend do nền tảng hỗ trợ. Backend có thể cung cấp khóa state, versioning, mã hóa và kiểm soát quyền truy cập.

~~~mermaid
flowchart TD
    DEV["Máy phát triển"] --> BACKEND["Backend state dùng chung"]
    CI["Pipeline CI/CD"] --> BACKEND
    OPS["Máy vận hành"] --> BACKEND
    BACKEND --> LOCK["Cơ chế khóa / kiểm soát ghi"]
    LOCK --> STATE["Một state được quản lý theo phạm vi"]
    STATE --> PROVIDER["Provider đọc và cập nhật hạ tầng"]
~~~

Mỗi môi trường hoặc phạm vi quản lý cần có state riêng theo thiết kế. Ví dụ, development, staging và production có thể dùng các backend key hoặc workspace khác nhau. Với ranh giới quan trọng, tách root configuration và backend riêng thường giúp phân quyền, sao lưu và giới hạn ảnh hưởng rõ ràng hơn. Không nên xem workspace như một ranh giới bảo mật độc lập nếu quyền backend vẫn cho phép đọc hoặc ghi toàn bộ state.

### Ưu điểm và giới hạn

| Khía cạnh | Công cụ có state riêng |
|---|---|
| Ánh xạ tài nguyên | State liên kết địa chỉ trong mã với ID tài nguyên thực tế |
| Lập kế hoạch | Có thể so sánh mã, state và dữ liệu từ provider để tạo plan |
| Di chuyển tài nguyên | Có cơ chế state move, import hoặc tách quyền quản lý |
| Cộng tác | Cần backend dùng chung và khóa ghi khi có nhiều người hoặc pipeline |
| Bảo mật | State có thể chứa dữ liệu nhạy cảm; cần mã hóa và phân quyền |
| Phục hồi | Cần sao lưu, versioning và quy trình khôi phục state |
| Rủi ro chính | State mất, lỗi thời, xung đột hoặc không còn khớp với hạ tầng |

Một điểm cần nhớ: state là dữ liệu vận hành quan trọng. Không nên commit file state thật vào Git cùng mã nguồn. Nếu cần kiểm tra cấu trúc, hãy dùng dữ liệu mẫu đã loại bỏ bí mật. State có thể chứa mật khẩu, token, thuộc tính nhạy cảm hoặc dữ liệu mà giao diện đánh dấu là sensitive; nhãn sensitive thường không đồng nghĩa dữ liệu đã được mã hóa trong state.

## 3. Nhóm công cụ lưu state snapshot trong backend hoặc dịch vụ

### Pulumi

Pulumi cho phép mô tả hạ tầng bằng các ngôn ngữ lập trình như TypeScript, Python, Go, C# hoặc Java. Pulumi vẫn cần lưu trạng thái triển khai để biết stack đã quản lý những tài nguyên nào và các thuộc tính tương ứng.

State của Pulumi được lưu dưới dạng snapshot trong backend. Backend có thể là Pulumi Cloud, backend tự quản lý hoặc backend file cục bộ. Vì vậy, Pulumi không phải công cụ không có state; điểm khác biệt là người vận hành chọn nơi lưu và cách truy cập snapshot theo mô hình của Pulumi.

Một dự án Pulumi thường được tổ chức theo stack, ví dụ development, staging và production. Mỗi stack có cấu hình và state riêng. Khi triển khai, Pulumi so sánh chương trình với snapshot và trạng thái từ provider để xác định thao tác cần thực hiện.

Cần quản lý quyền truy cập backend, mã hóa, lịch sử snapshot, khóa hoặc cơ chế chống xung đột và bí mật được lưu trong state. Khi dùng Pulumi Cloud, một phần trách nhiệm vận hành backend do dịch vụ đảm nhận; khi dùng backend tự quản lý, nhóm phải thiết kế sao lưu, quyền truy cập và khả năng phục hồi.

### AWS CloudFormation và AWS CDK

CloudFormation lưu trạng thái stack và thông tin tài nguyên do stack quản lý trong dịch vụ AWS. Người dùng duy trì template mô tả tài nguyên mong muốn; CloudFormation thực hiện thay đổi và theo dõi trạng thái các resource trong stack.

Ví dụ template rút gọn:

~~~yaml
Resources:
  ApplicationBucket:
    Type: AWS::S3::Bucket
    Properties:
      VersioningConfiguration:
        Status: Enabled
~~~

Khi stack được triển khai, CloudFormation lưu thông tin về stack, resource, trạng thái thao tác và các thuộc tính mà dịch vụ quản lý. Người dùng không cần duy trì một file terraform.tfstate tương ứng trong repository.

AWS CDK là lớp phát triển ở phía trên CloudFormation: mã CDK được tổng hợp thành CloudFormation template, sau đó CloudFormation thực hiện triển khai và quản lý stack. Vì vậy, khi nói về state của ứng dụng CDK, cần phân biệt mã CDK và dịch vụ CloudFormation chịu trách nhiệm quản lý stack.

CloudFormation hỗ trợ phát hiện drift cho những loại tài nguyên và thuộc tính được hỗ trợ. Tuy nhiên, không nên hiểu rằng mọi thay đổi thủ công đều tự động được sửa ngay. Nhóm cần chủ động chạy quy trình phát hiện, xem kết quả và quyết định cách đưa cấu hình về đúng trạng thái.

### Azure Bicep và Azure Resource Manager

Bicep là ngôn ngữ khai báo để mô tả tài nguyên Azure. Bicep được biên dịch thành ARM template; Azure Resource Manager (ARM) tiếp nhận template và thực hiện triển khai trong phạm vi subscription hoặc resource group.

Người viết Bicep không cần tạo một file state riêng kiểu Terraform để ánh xạ từng tài nguyên. Azure Resource Manager và các resource provider của Azure quản lý tài nguyên, trạng thái triển khai và thông tin cần thiết cho các thao tác tiếp theo.

Cần phân biệt lịch sử deployment với một bản state snapshot đầy đủ theo nghĩa Terraform. ARM có mô hình quản lý tài nguyên và lịch sử triển khai riêng. Việc kiểm tra drift, quản lý quyền và phạm vi triển khai cần dựa trên tính năng cụ thể của Azure và cách nhóm tổ chức resource group, subscription, deployment stack.

### So sánh nhóm lưu state bằng backend/service

| Công cụ | Cách mô tả | Nơi lưu trạng thái quản lý | Đơn vị thường quản lý |
|---|---|---|---|
| Pulumi | Chương trình bằng ngôn ngữ lập trình | Pulumi Cloud, backend tự quản lý hoặc file backend | Stack |
| CloudFormation | Template YAML/JSON | Dịch vụ CloudFormation | Stack |
| AWS CDK | Mã TypeScript, Python, Java... được synth thành template | CloudFormation quản lý stack sau khi triển khai | Stack |
| Azure Bicep | File Bicep được biên dịch thành ARM template | ARM và các resource provider của Azure quản lý tài nguyên/triển khai | Resource group, subscription hoặc deployment scope |

Các công cụ này vẫn có dữ liệu trạng thái, nhưng người dùng không vận hành một file state độc lập giống backend local của Terraform. Trách nhiệm lưu trữ và truy vấn được chuyển sang dịch vụ hoặc backend mà công cụ sử dụng.

## 4. Nhóm công cụ dựa vào trạng thái của nền tảng đích

### Kubernetes và mô hình khai báo

Kubernetes lưu các đối tượng API của cluster trong kho dữ liệu của control plane, thường là etcd. Người vận hành gửi manifest mô tả trạng thái mong muốn, chẳng hạn Deployment cần ba replica. Kubernetes controllers liên tục đối chiếu trạng thái mong muốn với trạng thái thực tế và thực hiện hành động để đưa hệ thống về trạng thái mong muốn.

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
          image: registry.example.com/team/web@sha256:...
~~~

Khi manifest được áp dụng, API server lưu đối tượng Deployment. Deployment controller quan sát đối tượng và tạo hoặc điều chỉnh ReplicaSet; ReplicaSet controller bảo đảm số Pod phù hợp. State nằm trong dữ liệu của cluster và các controller, không phải một file terraform.tfstate mà người vận hành phải tự đồng bộ.

Kubernetes là ví dụ điển hình của cơ chế hội tụ liên tục. Nếu một Pod bị xóa, controller có thể tạo Pod thay thế để đạt số replica mong muốn. Tuy nhiên, cluster state chỉ phản ánh những đối tượng được gửi vào API server; nó không tự quản lý tài nguyên cloud bên ngoài nếu không có controller hoặc công cụ tương ứng.

Helm bổ sung cơ chế đóng gói và quản lý release cho Kubernetes. Theo cấu hình lưu trữ mặc định hiện nay, Helm 3 lưu metadata release trong Kubernetes Secrets; một số storage driver khác có thể dùng ConfigMaps hoặc backend phù hợp. Do đó, Helm cũng duy trì thông tin trạng thái release trong cluster, dù không dùng file state Terraform.

### Công cụ quản lý cấu hình như Ansible

Ansible thường hoạt động theo mô hình task: đọc inventory, kết nối đến máy đích, kiểm tra trạng thái hiện tại và gọi module để đưa cấu hình về trạng thái mong muốn. Ansible không duy trì một state mapping tập trung tương đương Terraform cho toàn bộ tài nguyên hạ tầng.

Ví dụ playbook:

~~~yaml
- name: Configure web servers
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx is running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
~~~

Khi playbook chạy lại, module package kiểm tra gói đã cài chưa và module service kiểm tra dịch vụ đã chạy hay chưa. Nếu trạng thái đã đúng, task thường báo không có thay đổi. Tính lặp an toàn đến từ cách module kiểm tra và điều chỉnh trạng thái trên máy đích.

Ansible có thể lưu inventory, fact cache, log hoặc kết quả thực thi. Các dữ liệu đó hữu ích cho vận hành, nhưng không phải state mapping quản lý vòng đời cloud resource như Terraform. Nhóm cần phân biệt fact cache với state của tài nguyên: fact cache lưu dữ kiện thu thập từ host để dùng lại, không thay thế một hệ thống quản lý quyền sở hữu và vòng đời hạ tầng.

### Khác biệt trong mô hình vận hành

| Công cụ / hệ thống | Nơi lưu trạng thái chính | Cách phát hiện sai lệch |
|---|---|---|
| Kubernetes | API server và kho dữ liệu cluster | Controllers liên tục đối chiếu desired state với trạng thái cluster |
| Helm | Metadata release trong cluster hoặc backend theo storage driver | So sánh release, chart và tài nguyên Kubernetes |
| Ansible | Không có state mapping tập trung bắt buộc; đọc trực tiếp máy đích | Module kiểm tra trạng thái khi task chạy |
| Terraform quản lý Kubernetes resource | State của Terraform và trạng thái Kubernetes | Terraform plan so sánh state/provider; Kubernetes vẫn có controller riêng |

Một cluster Kubernetes có thể đồng thời được quản lý bởi Terraform, Helm và controller. Điều đó không có nghĩa ba công cụ nên cùng sở hữu một tài nguyên. Cần xác định rõ ai quản lý cluster, ai quản lý namespace, ai quản lý release và ai quản lý từng object để tránh các hệ thống ghi đè cấu hình của nhau.

## 5. So sánh tổng thể các mô hình lưu trạng thái

| Mô hình | Ví dụ | State nằm ở đâu? | Ai chịu trách nhiệm vận hành state? |
|---|---|---|---|
| File state cục bộ | Terraform/OpenTofu local backend | File trong thư mục làm việc | Người chạy công cụ |
| File state qua backend từ xa | Terraform/OpenTofu với remote backend | Object storage hoặc dịch vụ backend | Đội vận hành backend và người quản lý quyền |
| Snapshot qua backend | Pulumi | Pulumi Cloud, backend tự quản lý hoặc file backend | Nhà cung cấp dịch vụ hoặc đội tự quản lý |
| State do dịch vụ IaC lưu | CloudFormation | Dịch vụ CloudFormation | AWS quản lý hạ tầng dịch vụ; người dùng quản lý quyền và stack |
| Trạng thái trong control plane | Kubernetes | API server và etcd của cluster | Đội vận hành cluster |
| Đối chiếu trực tiếp trên máy đích | Ansible | Trạng thái trên host; có thể có fact cache và log | Đội quản lý inventory, máy đích và quy trình chạy |

Không nên xếp mọi công cụ thành hai nhóm đơn giản “có state” và “không có state”. Câu hỏi chính xác hơn là: state nào được duy trì, ai sở hữu nó, được lưu ở đâu, được cập nhật lúc nào và dùng để quyết định hành động nào?

## 6. Lựa chọn mô hình theo nhu cầu

Việc lựa chọn công cụ nên bắt đầu từ loại tài nguyên và cách nhóm vận hành chúng.

| Nhu cầu | Mô hình phù hợp | Lý do |
|---|---|---|
| Quản lý vòng đời tài nguyên trên nhiều cloud | Terraform/OpenTofu với backend từ xa | Có state mapping, plan và hệ sinh thái provider rộng |
| Viết hạ tầng bằng ngôn ngữ lập trình | Pulumi | Dùng abstraction và ngôn ngữ quen thuộc, quản lý theo stack |
| Hạ tầng chủ yếu trên AWS | CloudFormation hoặc CDK | Dịch vụ AWS quản lý stack và trạng thái tài nguyên |
| Hạ tầng Azure theo mô hình khai báo | Bicep và ARM | Tích hợp với mô hình resource provider và deployment scope của Azure |
| Duy trì trạng thái ứng dụng trong cluster | Kubernetes manifest và controllers | Control plane lưu đối tượng và liên tục hội tụ |
| Cấu hình hệ điều hành, package và dịch vụ trên máy | Ansible | Module kiểm tra trực tiếp trạng thái host, phù hợp tác vụ cấu hình |
| Phối hợp cấp phát cloud và cấu hình máy chủ | IaC quản lý hạ tầng kết hợp Ansible | Mỗi công cụ đảm nhiệm ranh giới phù hợp |

Ví dụ, Terraform có thể tạo mạng, máy chủ và load balancer. Sau khi máy chủ sẵn sàng, Ansible cài package và cấu hình dịch vụ. Kubernetes có thể tiếp tục quản lý ứng dụng chạy trong cluster. Khi đó, ranh giới trách nhiệm nên được xác định như sau:

- Terraform quản lý vòng đời tài nguyên cloud đã khai báo trong state của Terraform.
- Ansible quản lý cấu hình hệ điều hành và dịch vụ trên host thông qua các module.
- Kubernetes quản lý đối tượng workload trong cluster.
- Helm quản lý release của ứng dụng được cài trong cluster.

Cách phối hợp này chỉ ổn định khi các công cụ không cùng ghi vào một thuộc tính hoặc tài nguyên mà không có quy ước bàn giao rõ ràng.

## 7. Quy tắc bảo vệ state và dữ liệu trạng thái

Dù state nằm trong file, dịch vụ SaaS hay kho dữ liệu của nền tảng, nó đều cần được bảo vệ. Người có thể sửa state hoặc dữ liệu quản lý có thể ảnh hưởng đến quyết định tạo, cập nhật hoặc hủy tài nguyên.

Các nguyên tắc nên áp dụng:

**Giới hạn quyền truy cập.** Chỉ cấp quyền đọc hoặc ghi state cho người và pipeline cần thiết. Tách quyền theo môi trường và phạm vi quản lý. Không dùng chung một danh tính quản trị rộng cho mọi công việc.

**Mã hóa khi truyền và khi lưu.** Dùng TLS cho kết nối backend và mã hóa dữ liệu lưu trữ. Xem xét chính sách quản lý khóa, luân chuyển khóa và quyền giải mã.

**Dùng locking hoặc cơ chế chống ghi đồng thời.** Backend cần ngăn các lần apply cùng ghi một state tại một thời điểm. Nếu dịch vụ không cung cấp locking, phải có cơ chế điều phối ở pipeline.

**Bật sao lưu và versioning.** Có thể phục hồi phiên bản state trước đó khi gặp lỗi. Cần kiểm tra khả năng phục hồi định kỳ, vì một bản sao lưu chưa từng thử khôi phục chưa chứng minh được quy trình hoạt động.

**Kiểm soát log và artifact.** File plan, state export, báo cáo và log có thể chứa dữ liệu nhạy cảm. Không tải chúng lên nơi công khai hoặc đính kèm vào ticket không có phân quyền phù hợp.

**Không sửa state bằng tay khi chưa có quy trình.** Dùng lệnh hoặc chức năng state management được công cụ hỗ trợ để import, move hoặc remove binding. Trước thao tác cần sao lưu, hiểu rõ tác động và xác minh sau đó.

## 8. Di chuyển hoặc thay đổi cách lưu state

Khi đổi backend, đổi công cụ hoặc chuyển quyền quản lý, dữ liệu trạng thái cần được xử lý cẩn thận. Một sai sót có thể khiến công cụ nghĩ tài nguyên không tồn tại và đề xuất tạo lại hoặc xóa nhầm đối tượng.

Một quy trình di chuyển nên có các bước:

1. Xác định chính xác tài nguyên và phạm vi state hiện tại.
2. Tạm dừng pipeline hoặc thao tác khác có thể ghi state trong lúc chuyển.
3. Tạo bản sao lưu state và lưu ở nơi có quyền truy cập được kiểm soát.
4. Chuẩn bị backend hoặc hệ thống quản lý mới, xác nhận quyền truy cập và locking.
5. Dùng cơ chế migrate/import được công cụ hỗ trợ để chuyển state hoặc nhận quyền quản lý tài nguyên.
6. Kiểm tra ánh xạ giữa địa chỉ trong mã và ID thực tế.
7. Tạo plan hoặc bước đối chiếu tương đương để xác nhận không có thao tác tạo, thay thế hoặc hủy ngoài dự kiến.
8. Chỉ mở lại pipeline sau khi đã xác minh và ghi nhận chủ sở hữu mới.

Không nên để hai công cụ cùng nhận quyền quản lý một tài nguyên chỉ vì quá trình di chuyển chưa hoàn tất. Nếu cần chuyển quyền sở hữu, phải có bước bàn giao rõ ràng: công cụ cũ ngừng quản lý trước khi công cụ mới bắt đầu quản lý, theo đúng cơ chế import hoặc state migration của từng công cụ.

## 9. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Commit state thật vào Git | Lộ dữ liệu nhạy cảm và tạo nhiều bản state cạnh tranh | Lưu state trong backend có kiểm soát |
| Mỗi người dùng một state local cho cùng production | Các bản state lệch nhau, plan không phản ánh cùng trạng thái | Dùng backend dùng chung và locking |
| Cho rằng Pulumi không có state vì không có file tfstate | Bỏ qua việc bảo vệ snapshot và backend | Quản lý Pulumi backend và quyền truy cập |
| Nhầm CloudFormation deployment history là toàn bộ state file | Hiểu sai cách dịch vụ quản lý stack và drift | Xem stack/resource status và tính năng drift tương ứng |
| Nhầm Ansible fact cache là state mapping | Dùng cache như nguồn quyền sở hữu tài nguyên | Hiểu cache là dữ kiện host; task/module vẫn kiểm tra trạng thái đích |
| Terraform và Helm cùng quản lý một Kubernetes object | Hai công cụ có thể ghi đè hoặc xóa cấu hình của nhau | Phân định ranh giới resource và release |
| Không sao lưu trước khi migrate state | Khó phục hồi khi ánh xạ bị sai | Sao lưu và kiểm tra kế hoạch trước/sau migration |
| Cấp quyền đọc state quá rộng | Người không cần thiết có thể xem dữ liệu nhạy cảm | Phân quyền tối thiểu, tách môi trường |
| Dùng chung một state cho nhiều phạm vi không liên quan | Tăng blast radius và khó phân quyền | Chia state theo ranh giới vòng đời và trách nhiệm |

## Danh sách kiểm tra khi chọn công cụ và thiết kế state

- [ ] Xác định công cụ có state mapping riêng, state snapshot qua backend hay dựa vào trạng thái nền tảng.
- [ ] Biết rõ state nằm ở file, object storage, dịch vụ quản lý hay control plane.
- [ ] Xác định ai chịu trách nhiệm sao lưu, khóa, versioning và khôi phục.
- [ ] Phân chia state, stack, workspace hoặc resource group theo ranh giới quản lý hợp lý.
- [ ] Không commit state thật, plan nhạy cảm hoặc dữ liệu bí mật vào repository.
- [ ] Cấp quyền đọc/ghi state theo người dùng, pipeline và môi trường.
- [ ] Bảo đảm mỗi tài nguyên có một chủ sở hữu quản lý vòng đời rõ ràng.
- [ ] Phân biệt state mapping, deployment history, fact cache và trạng thái thực tế trên máy đích.
- [ ] Có quy trình phát hiện drift và xử lý thay đổi ngoài IaC.
- [ ] Có quy trình migration/import và kiểm tra plan sau khi chuyển quyền quản lý.
- [ ] Xác minh pipeline dùng đúng backend, stack, workspace, subscription hoặc cluster.
- [ ] Ghi nhận công cụ, phiên bản, backend và phạm vi quản lý trong tài liệu vận hành.

Cách lưu state là một phần cốt lõi trong thiết kế hệ sinh thái IaC. File state giúp công cụ duy trì ánh xạ tài nguyên rõ ràng; backend hoặc dịch vụ quản lý giảm gánh nặng lưu trữ trực tiếp; control plane hỗ trợ cơ chế hội tụ; còn công cụ cấu hình như Ansible kiểm tra trạng thái ngay trên máy đích. Khi hiểu rõ ai giữ trạng thái, ai có quyền thay đổi và mỗi công cụ sở hữu phần nào của hạ tầng, nhóm có thể phối hợp công cụ an toàn và duy trì môi trường nhất quán.

