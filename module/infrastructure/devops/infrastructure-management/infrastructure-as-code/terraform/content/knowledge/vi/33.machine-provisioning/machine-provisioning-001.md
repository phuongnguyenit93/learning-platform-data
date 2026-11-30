# Phân biệt cấp phát hạ tầng với cài đặt và quản lý cấu hình bên trong máy

Khi triển khai một máy ảo, có hai nhóm công việc thường bị gộp làm một. Nhóm thứ nhất cấp phát tài nguyên bên ngoài máy: network interface, subnet, địa chỉ IP, disk, security group, instance và các quan hệ phụ thuộc trên cloud. Nhóm thứ hai chuẩn bị hệ điều hành và phần mềm bên trong máy: tạo user, cài package, cấu hình service, cập nhật file, triển khai agent và giữ cấu hình đúng theo thời gian.

Terraform chủ yếu quản lý nhóm thứ nhất thông qua provider và resource. Việc cài đặt, cấu hình hệ điều hành thường được thực hiện bằng cloud-init/user data, image đã được chuẩn bị trước hoặc công cụ configuration management như Ansible, Chef, Puppet và Salt. Hiểu ranh giới này giúp thiết kế quy trình dễ lặp lại, dễ phục hồi và tránh biến một lần apply thành một kịch bản cài đặt khó kiểm soát.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài học này tập trung vào việc phân biệt vòng đời tài nguyên hạ tầng với vòng đời cấu hình bên trong máy, lựa chọn công cụ phù hợp và phối hợp các bước để tạo ra một workload sẵn sàng phục vụ.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt infrastructure provisioning và machine configuration management.
- Xác định những gì Terraform quản lý qua resource và provider.
- Giải thích vai trò của cloud-init, user data và image baking.
- Mô tả cách Ansible hoặc công cụ tương đương cấu hình hệ điều hành sau khi máy được tạo.
- Hiểu vì sao Terraform state không phải inventory đầy đủ của package và file bên trong máy.
- Nhận diện giới hạn và rủi ro của creation-time provisioners.
- Thiết kế pipeline tách cấp phát, bootstrap, cấu hình và kiểm tra readiness.
- Xử lý thay đổi cấu hình theo hướng idempotent, có thể lặp lại và có thể kiểm chứng.
- Chọn mô hình immutable image hoặc mutable configuration phù hợp với workload.
- Quản lý credentials và network access giữa runner với máy đích an toàn.

## 1. Hai lớp công việc trong vòng đời máy

Một workload dạng máy ảo thường có ít nhất hai lớp:

| Lớp | Công việc | Công cụ thường dùng |
| --- | --- | --- |
| Cấp phát hạ tầng | Tạo VM/instance, NIC, subnet, disk, firewall, IAM role, load balancer và DNS | Terraform, provider cloud, API cloud |
| Cấu hình bên trong máy | Cài OS package, tạo user, chỉnh file, cấu hình daemon, agent, runtime và ứng dụng | cloud-init, Ansible, Chef, Puppet, Salt, image pipeline |

Ví dụ, khi tạo một web server:

1. Terraform tạo instance, subnet attachment, security group, disk và IAM role.
2. Cloud-init chạy ở lần boot đầu để tạo user quản trị, cài một số package cơ bản và thiết lập bootstrap.
3. Configuration management kết nối tới máy để cấu hình Nginx, TLS, log agent và service settings.
4. Readiness check xác nhận cổng dịch vụ mở, health endpoint hoạt động và máy đã được đưa vào load balancer.

Mỗi bước có mục tiêu và trạng thái riêng. Instance ở trạng thái running chưa chắc ứng dụng đã sẵn sàng. Ngược lại, Nginx chạy tốt cũng không chứng minh security group, route hoặc disk được quản lý đúng.

## 2. Infrastructure provisioning là gì?

Infrastructure provisioning là quá trình tạo, thay đổi và hủy các tài nguyên mà workload cần để tồn tại và kết nối với môi trường xung quanh.

Ví dụ với một EC2 instance, Terraform có thể quản lý:

- VPC và subnet.
- Route table và route.
- Security group và network interface.
- EC2 instance và EBS volume.
- IAM instance profile và role attachment.
- Load balancer, target group và listener.
- DNS record.

Ví dụ HCL:

```hcl
resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.web.id]

  tags = {
    Name        = "web"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Provider gọi API của cloud để tạo hoặc đọc resource. Terraform so sánh cấu hình, state và dữ liệu provider trả về để xây dựng plan cho các thay đổi.

Terraform quản lý vòng đời resource theo địa chỉ trong state. Khi cấu hình thay đổi, plan có thể đề xuất update, replace hoặc destroy tùy schema và semantics của provider.

## 3. Machine configuration management là gì?

Machine configuration management quản lý trạng thái mong muốn bên trong hệ điều hành sau khi máy đã tồn tại.

Các ví dụ:

- Đảm bảo package Nginx được cài và ở phiên bản được hỗ trợ.
- Tạo user service với UID, group và quyền thư mục phù hợp.
- Cấu hình file Nginx, SSH daemon, audit agent và log forwarding.
- Bảo đảm service được enable và running.
- Cập nhật certificate hoặc trust store.
- Cài runtime như Java, .NET hoặc container runtime.
- Loại bỏ package hoặc cấu hình không còn được phép.

Configuration management thường cần tính idempotency: chạy lại nhiều lần với cùng input phải đưa máy về cùng trạng thái mong muốn, không tạo thêm user trùng lặp hoặc ghi file khác nhau ở mỗi lần chạy.

Ansible, Chef, Puppet và Salt có các mô hình agent/agentless, catalog, state hoặc playbook khác nhau. Điểm chung là chúng tập trung vào trạng thái bên trong máy, thay vì quản lý toàn bộ cloud resource graph.

## 4. Ranh giới trách nhiệm: Terraform không phải công cụ quản lý mọi package

Terraform có thể gọi một số thao tác bên trong máy, nhưng không có nghĩa Terraform là lựa chọn tốt nhất để theo dõi mọi package, service và file cấu hình.

| Nhu cầu | Nơi quản lý phù hợp |
| --- | --- |
| Tạo instance và gắn network interface | Terraform resource |
| Gắn disk và security group | Terraform resource |
| Tạo DNS record | Terraform resource |
| Cài package lúc boot lần đầu | cloud-init/user data hoặc baked image |
| Duy trì package ở phiên bản mong muốn | Configuration management hoặc immutable image pipeline |
| Quản lý nội dung file cấu hình | Configuration management, image build hoặc artifact deployment |
| Theo dõi service health | Monitoring/health check |
| Cập nhật load balancer target membership | Terraform hoặc deployment controller tùy vòng đời |

Nếu dùng Terraform để chạy lệnh cài package qua SSH, state thường chỉ ghi nhận resource/provisioner relationship và trigger đã khai báo; nó không tự trở thành inventory đáng tin cậy về mọi package và file bên trong máy.

## 5. Terraform state ghi nhận điều gì?

Terraform state liên kết resource address với đối tượng thực tế mà provider quản lý. State chứa metadata và các thuộc tính resource mà provider schema/state cần lưu để refresh, plan và apply.

State có thể chứa một số thông tin liên quan đến cấu hình máy, chẳng hạn:

- Instance ID, subnet ID và private IP.
- AMI/image ID hoặc machine size.
- User data hoặc các thuộc tính cấu hình resource mà provider lưu.
- Thông tin liên kết volume, NIC, role và security group.

Nhưng state không phải inventory package đầy đủ. Terraform không tự biết một quản trị viên đã cài thêm package nào qua SSH nếu package đó không được mô hình hóa thành resource hoặc được một hệ thống khác theo dõi.

Điều này dẫn tới hai loại drift:

- **Infrastructure drift:** instance bị đổi size, security group bị sửa hoặc disk bị detach ngoài Terraform.
- **Configuration drift:** package, file, user hoặc service bên trong máy bị thay đổi ngoài công cụ quản lý cấu hình.

Muốn phát hiện configuration drift, cần dùng configuration management reporting, agent/inventory, compliance scanner hoặc kiểm tra runtime phù hợp. Một Terraform plan bình thường không thể chứng minh mọi file trong OS còn đúng.

## 6. Cloud-init và user data

Cloud-init là cơ chế khởi tạo instance thường dùng trên Linux cloud images. Nền tảng cloud cung cấp user data cho máy khi boot; cloud-init đọc dữ liệu đó và chạy các module theo cấu hình.

User data có thể dùng để:

- Tạo user hoặc SSH authorized key.
- Cài một số package ban đầu.
- Viết file cấu hình bootstrap.
- Khởi động service cơ bản.
- Đăng ký máy với configuration management hoặc monitoring system.

Ví dụ cloud-config:

```yaml
#cloud-config
package_update: true
packages:
  - nginx
  - curl

write_files:
  - path: /etc/nginx/conf.d/health.conf
    owner: root:root
    permissions: "0644"
    content: |
      server {
        listen 8080;
        location /health {
          return 200 "ok";
        }
      }

runcmd:
  - [systemctl, enable, nginx]
  - [systemctl, restart, nginx]
```

Terraform có thể truyền user data cho resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.application.id

  user_data = file("cloud-init.yaml")
}
```

Cloud-init phù hợp với bootstrap ban đầu và những cấu hình nhỏ, có kiểm soát. Khi logic cài đặt phức tạp, cần cập nhật thường xuyên hoặc cần báo cáo compliance, hãy cân nhắc image pipeline hoặc configuration management chuyên dụng.

## 7. User data không đồng nghĩa với cấu hình liên tục

Nhiều cloud image dùng cloud-init để xử lý user data trong lần khởi tạo instance. Việc thay đổi user data trong Terraform không bảo đảm mọi script bên trong máy sẽ tự chạy lại ngay trên instance đang hoạt động.

Hành vi cụ thể phụ thuộc:

- Cloud provider và loại instance.
- Image/OS và phiên bản cloud-init.
- Cách provider xử lý thuộc tính user data.
- Module cloud-init nào được cấu hình chạy một lần hoặc mỗi boot.
- Lifecycle setting như replace khi user data thay đổi.

Với AWS provider, thuộc tính liên quan tới việc thay đổi user data có thể ảnh hưởng tới replacement behavior tùy cấu hình và phiên bản provider. Cần đọc schema/version đang dùng trước khi dựa vào hành vi đó.

Không coi user data là hệ thống quản lý cấu hình liên tục. Nếu cần bảo đảm Nginx luôn ở phiên bản mong muốn sau nhiều tháng, cần cơ chế kiểm tra và hội tụ cấu hình định kỳ hoặc triển khai lại từ image bất biến.

## 8. Immutable image và mutable configuration

Có hai hướng phổ biến để chuẩn bị hệ điều hành:

### Immutable image

Tạo image đã được cài sẵn package, agent và cấu hình nền. Khi triển khai, Terraform chỉ tạo máy từ image đã kiểm thử.

Ưu điểm:

- Thời gian boot và bootstrap ngắn hơn.
- Kết quả triển khai dễ tái lập theo image version.
- Ít phụ thuộc vào việc tải package từ Internet lúc boot.
- Có thể kiểm thử image trước khi đưa vào production.

Hạn chế:

- Cần pipeline build, scan, test và phát hành image.
- Image cần được cập nhật khi OS/package có lỗ hổng.
- Có thể cần rollout instance thay vì sửa trực tiếp máy đang chạy.

Packer thường được dùng để xây machine image từ template và provisioner trong giai đoạn build.

### Mutable configuration

Máy được tạo từ base image, sau đó configuration management cài đặt và cập nhật cấu hình tại runtime.

Ưu điểm:

- Có thể cập nhật một phần cấu hình mà không build lại toàn bộ image.
- Dễ áp dụng cùng playbook/state lên nhiều máy đang tồn tại.
- Phù hợp với môi trường có yêu cầu cấu hình động.

Hạn chế:

- Máy có thể lệch trạng thái nếu không chạy hội tụ định kỳ.
- Thời gian triển khai phụ thuộc network/package repository.
- Cần bảo vệ credentials và kết nối tới từng máy.

Hai mô hình có thể kết hợp: image chứa baseline bảo mật và agent; configuration management áp dụng service-specific settings sau khi máy được cấp phát.

## 9. Packer trong quy trình provisioning

Packer tạo machine image có version. Image build pipeline có thể:

1. Chọn base image đã được phê duyệt.
2. Khởi chạy môi trường build tạm.
3. Cài package và agent.
4. Áp dụng hardening baseline.
5. Chạy test và vulnerability scan.
6. Tạo image artifact.
7. Gắn version, metadata và provenance.
8. Phát hành image để Terraform sử dụng.

Terraform tham chiếu image ID hoặc image version trong input variable:

```hcl
variable "ami_id" {
  type        = string
  description = "ID của image đã được kiểm thử và phê duyệt"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Không nên để mỗi Terraform apply tự build một image khác nhau nếu mục tiêu là plan có thể review và triển khai lặp lại. Image nên được build và phát hành như artifact độc lập, sau đó pin version/ID trong cấu hình triển khai.

## 10. Configuration management với Ansible

Ansible thường kết nối tới máy qua SSH hoặc WinRM và áp dụng playbook. Terraform có thể xuất địa chỉ máy qua output hoặc pipeline lấy inventory từ cloud API.

Ví dụ playbook:

```yaml
---
- name: Configure web servers
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
```

Module Ansible như package và service mô tả trạng thái mong muốn. Khi chạy lại, Ansible chỉ thực hiện thay đổi cần thiết để hội tụ trạng thái.

Một pipeline có thể:

1. Terraform tạo instance và network.
2. Terraform output instance IDs hoặc private IPs.
3. Pipeline tạo inventory cho Ansible.
4. Ansible cấu hình OS và service.
5. Smoke test xác nhận ứng dụng hoạt động.
6. Pipeline đánh dấu deployment hoàn tất.

Không đưa private key hoặc password vào output Terraform. Dùng SSH certificate, short-lived credential hoặc secret manager để cấp quyền cho bước configuration.

## 11. Các công cụ configuration management khác

| Công cụ | Mô hình khái quát | Phù hợp với |
| --- | --- | --- |
| Ansible | Agentless, playbook/task, thường dùng SSH/WinRM | Cấu hình fleet nhỏ tới lớn, automation theo workflow |
| Chef | Agent và recipe/cookbook | Quản lý cấu hình liên tục ở quy mô lớn |
| Puppet | Agent/catalog và desired state | Hội tụ cấu hình định kỳ, quản lý fleet lâu dài |
| Salt | State và remote execution, có thể dùng agent | Quản lý hệ thống và automation phân tán |
| cloud-init | Bootstrap theo cloud image và user data | Khởi tạo lần đầu khi instance boot |
| Packer | Build image trước khi deploy | Chuẩn hóa OS image và immutable infrastructure |

Lựa chọn công cụ dựa trên quy mô fleet, hệ điều hành, yêu cầu hội tụ, network access, mô hình vận hành và năng lực nhóm. Không cần dùng nhiều công cụ cho cùng một trách nhiệm nếu chúng làm trùng quyền quản lý cùng file hoặc package.

## 12. Vì sao provisioner không nên là lựa chọn mặc định?

Terraform có provisioners như local-exec và remote-exec để chạy lệnh khi tạo hoặc hủy resource. Chúng hữu ích trong một số tình huống đặc biệt nhưng có giới hạn:

- Terraform không mô hình hóa đầy đủ trạng thái bên trong máy do lệnh tùy ý tạo ra.
- Lệnh có thể không idempotent.
- Lỗi giữa chừng khó xác định máy đã thay đổi tới đâu.
- Kết nối SSH/WinRM, key và network path trở thành dependency của apply.
- Provisioner có thể chạy lại theo lifecycle trigger hoặc replacement, tạo side effect khó đoán.
- Debug và test thường khó hơn so với configuration management có cấu trúc.

HashiCorp khuyến nghị ưu tiên cloud-init hoặc image management thay cho provisioner khi có thể. Nếu cần dùng provisioner, giới hạn phạm vi, xử lý lỗi rõ ràng và không dựa vào nó để duy trì cấu hình liên tục.

## 13. Ví dụ remote-exec và các rủi ro

Ví dụ sau chỉ minh họa cú pháp, không phải mẫu triển khai mặc định:

```hcl
resource "aws_instance" "legacy" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  provisioner "remote-exec" {
    inline = [
      "sudo apt-get update",
      "sudo apt-get install -y nginx",
      "sudo systemctl enable nginx"
    ]

    connection {
      type        = "ssh"
      user        = "ubuntu"
      host        = self.private_ip
      private_key = var.bootstrap_private_key
    }
  }
}
```

Ví dụ này có các vấn đề cần giải quyết trước khi dùng:

- Runner phải route được tới private IP của instance.
- Security group phải cho phép SSH từ runner/bastion.
- Private key là dữ liệu nhạy cảm và có thể đi vào Terraform state hoặc log nếu xử lý sai.
- Package repository phải truy cập được từ máy đích.
- Lệnh cài đặt phải có thể chạy lại an toàn.
- Terraform không theo dõi chính xác package version sau khi lệnh kết thúc.

Nếu remote-exec thất bại sau khi instance đã được tạo, instance có thể vẫn tồn tại. Terraform không tự động xóa mọi side effect hoặc rollback toàn bộ cài đặt bên trong máy.

## 14. local-exec khác remote-exec như thế nào?

- local-exec chạy lệnh trên máy/runner thực thi Terraform.
- remote-exec chạy lệnh trên máy đích qua kết nối được khai báo.

local-exec thường dùng để gọi script hoặc công cụ ngoài, ví dụ tạo artifact hoặc thông báo cho hệ thống khác. Nó không tự chạy bên trong VM vừa tạo.

Ví dụ khái niệm:

```hcl
resource "terraform_data" "notify" {
  input = aws_instance.web.id

  provisioner "local-exec" {
    command = "echo instance-created"
  }
}
```

Không dùng echo/command ví dụ này làm cơ chế quản lý cấu hình. Nếu pipeline cần gọi Ansible hoặc deployment system, thường nên để pipeline orchestration gọi trực tiếp sau khi Terraform stage hoàn tất để có retry, log và status rõ ràng.

## 15. Terraform dependency graph và bước cấu hình máy

Terraform dependency graph điều phối resource operations trong một root module. Nó không tự điều phối một pipeline bên ngoài như Ansible hoặc Packer nếu pipeline không khai báo dependency.

Ví dụ luồng triển khai:

```mermaid
flowchart TD
    A[Build and scan machine image] --> B[Terraform plan]
    B --> C[Review and apply infrastructure]
    C --> D[Wait for instance readiness]
    D --> E[Generate inventory]
    E --> F[Run configuration management]
    F --> G[Run smoke and security tests]
    G --> H[Register workload in service]
```

Các bước cần có điều kiện hoàn thành rõ ràng. Không coi resource creation thành công là bằng chứng cloud-init đã chạy xong hoặc ứng dụng đã sẵn sàng.

## 16. Bootstrap và readiness

Bootstrap là bước chuẩn bị tối thiểu để máy có thể tham gia quy trình quản lý tiếp theo. Readiness là xác nhận máy đã đạt điều kiện phục vụ một workload.

Ví dụ bootstrap có thể:

- Đăng ký machine với inventory.
- Cài configuration management agent.
- Cấu hình trust store hoặc proxy.
- Lấy cấu hình bootstrap không nhạy cảm.
- Gửi heartbeat về control plane.

Readiness có thể yêu cầu:

- Instance health check pass.
- Cloud-init hoàn tất mà không có lỗi.
- SSH/WinRM hoặc agent management channel sẵn sàng.
- Package/service cần thiết đã được cài.
- Health endpoint trả kết quả đúng.
- Security baseline và monitoring agent đã hoạt động.

Readiness check cần chạy từ vị trí phù hợp. Một HTTP request thành công từ runner không chứng minh mọi client hoặc load balancer đều có đường truy cập.

## 17. Idempotency và convergence

Configuration management nên mô tả trạng thái mong muốn thay vì chỉ thực thi một chuỗi lệnh một lần.

Ví dụ lệnh không idempotent:

```bash
echo "server { listen 80; }" >> /etc/nginx/conf.d/site.conf
```

Nếu chạy nhiều lần, cùng một dòng có thể được nối thêm nhiều lần.

Ví dụ cách khai báo desired state bằng Ansible:

```yaml
- name: Ensure application configuration is present
  ansible.builtin.copy:
    src: files/site.conf
    dest: /etc/nginx/conf.d/site.conf
    owner: root
    group: root
    mode: "0644"
    backup: true
```

Task này mô tả file đích và metadata cần có. Khi nội dung đã đúng, lần chạy sau không cần thay đổi file.

Convergence là quá trình đưa hệ thống thực tế về trạng thái mong muốn. Với fleet lớn, cần xác định tần suất chạy, cách phát hiện drift, cách rollout và cách xử lý máy offline.

## 18. Quản lý secret khi cấu hình bên trong máy

Machine configuration thường cần credentials để truy cập package registry, secret manager, database hoặc hệ thống nội bộ. Không nhúng secret dài hạn vào:

- User data hoặc cloud-init script.
- Terraform source hoặc .tfvars được commit.
- Ansible playbook/inventory plaintext.
- Command line hoặc shell history.
- Log bootstrap hoặc cloud-init output.
- Image artifact dùng chung.

Ưu tiên:

- Instance role/managed identity hoặc workload identity.
- Secret manager cấp credential ngắn hạn.
- SSH certificate hoặc ephemeral access.
- Secret injection tại runtime với quyền tối thiểu.
- Mã hóa state và hạn chế người có quyền đọc state/plan.

User data có thể được lưu trong metadata hoặc state tùy nền tảng/provider. Hãy coi user data là dữ liệu có thể bị truy cập bởi người có quyền phù hợp trên cloud hoặc Terraform state; không đặt password/token trực tiếp vào đó.

## 19. Network access giữa runner và máy đích

Configuration management agentless như Ansible cần kết nối từ runner tới target. Các đường này khác với kết nối provider API.

Ví dụ:

| Kết nối | Nguồn | Đích | Mục đích |
| --- | --- | --- | --- |
| Provider API | Terraform runner | Cloud API | Tạo và đọc instance |
| Backend | Terraform runner | State backend | Đọc/ghi state và lock |
| SSH | Config runner/bastion | VM private IP | Cấu hình Linux |
| WinRM | Config runner/bastion | Windows VM | Cấu hình Windows |
| Agent control | VM | Configuration management service | Nhận policy/catalog hoặc báo cáo trạng thái |

Không mở SSH/WinRM từ toàn Internet chỉ để đơn giản hóa automation. Dùng private network, bastion, VPN, agent pull model hoặc service control plane phù hợp. Giới hạn source CIDR và quyền OS account.

## 20. Thay đổi cấu hình có cần thay instance không?

Không phải mọi thay đổi bên trong máy đều cần replace instance.

| Thay đổi | Hướng xử lý thường gặp |
| --- | --- |
| Sửa file cấu hình Nginx | Configuration management hoặc deployment |
| Cập nhật package nhỏ | Configuration management hoặc image rollout tùy policy |
| Nâng OS major version | Thường build image mới và replace/rollout |
| Thay instance type | Terraform update/replace tùy provider và thuộc tính |
| Thay subnet | Có thể cần thay network interface/instance tùy cloud và resource |
| Thay base image | Thường rollout instance mới từ image version mới |
| Cập nhật secret runtime | Secret manager/rotation, không nhất thiết replace máy |

Quyết định phụ thuộc khả năng update tại chỗ, yêu cầu bất biến, thời gian downtime và khả năng rollback. Với production, rollout theo nhóm nhỏ và health check trước khi thay toàn bộ fleet.

## 21. Lifecycle của instance và configuration drift

Terraform có thể phát hiện một số thay đổi của thuộc tính resource thông qua provider refresh. Nhưng thay đổi bên trong OS như package bị nâng phiên bản thủ công, file cấu hình bị sửa hoặc service bị disable có thể không xuất hiện trong plan.

Configuration management có thể phát hiện drift theo cách riêng:

- Chạy định kỳ và so sánh desired state với machine state.
- Agent gửi inventory và compliance status.
- Chạy audit script hoặc vulnerability scanner.
- Đánh dấu node không compliant và đưa khỏi load balancer.
- Reapply cấu hình hoặc replace node theo policy.

Không giả định Terraform refresh có thể thay thế agent/configuration inventory. Cần xác định hệ thống nào là source of truth cho từng loại trạng thái.

## 22. Tránh hai công cụ cùng quản lý một thuộc tính

Nếu Terraform, cloud-init và Ansible cùng sửa một file hoặc service, chúng có thể ghi đè lẫn nhau.

Ví dụ:

- cloud-init ghi /etc/ssh/sshd_config.
- Ansible thay cùng file theo baseline.
- Một script trong user data chạy lại và ghi đè giá trị Ansible.

Kết quả phụ thuộc thứ tự chạy và thời điểm reboot. Để tránh:

- Chỉ định một owner cho mỗi file/package/service.
- Dùng cloud-init cho bootstrap tối thiểu.
- Chuyển cấu hình lâu dài sang configuration management hoặc image.
- Ghi rõ thứ tự và điều kiện giữa các stage.
- Tránh user data thay đổi lặp lại cấu hình đã được công cụ khác quản lý.

## 23. Windows machine provisioning

Với Windows VM, Terraform vẫn quản lý hạ tầng như instance, NIC, disk, subnet và security group. Bên trong Windows có thể dùng:

- EC2Launch hoặc cơ chế bootstrap của image/cloud.
- PowerShell DSC.
- Ansible qua WinRM.
- Chef/Puppet agent.
- Golden image được build bằng Packer.

Quy trình cần tính tới WinRM certificate, firewall rule, domain join, service account và quyền local administrator. Không mở WinRM public để runner có thể kết nối trực tiếp.

Ví dụ DSC có thể khai báo trạng thái package/service hoặc Windows feature theo cấu hình mong muốn. Hãy dùng credential/domain identity được quản lý an toàn và không ghi plaintext vào Terraform variables hoặc user data.

## 24. Cập nhật OS và package theo vòng đời

OS patching là trách nhiệm vận hành liên tục. Có thể thực hiện bằng:

- Image pipeline định kỳ tạo image đã cập nhật.
- Configuration management chạy patch policy theo maintenance window.
- Cloud-native patch management service.
- Rolling replacement để đưa máy mới vào trước khi loại máy cũ.

Terraform có thể thay image ID hoặc cập nhật cấu hình launch template/instance group để tạo rollout. Nó không tự đảm bảo package bên trong máy đang chạy luôn được cập nhật nếu package không được quản lý như resource.

Hãy phân biệt patching với provisioning: provisioning tạo nền tảng để workload chạy; patching duy trì OS và package theo chính sách trong suốt vòng đời.

## 25. Ví dụ pipeline end-to-end

Một pipeline triển khai máy ứng dụng có thể chia thành:

| Stage | Hành động | Điều kiện hoàn tất |
| --- | --- | --- |
| Image build | Packer tạo image, scan và test | Image có version và được phê duyệt |
| Infrastructure plan | Terraform init/validate/plan | Plan được review |
| Infrastructure apply | Tạo network, instance, disk, IAM | Resource đã tồn tại và state được cập nhật |
| Bootstrap | cloud-init hoặc user data | Bootstrap status hoàn tất |
| Configuration | Ansible/DSC/agent | Desired state được áp dụng |
| Verification | Smoke test, compliance và monitoring | Health checks pass |
| Release | Đưa target vào load balancer/service | Traffic được chuyển theo rollout policy |

Nếu một stage thất bại, pipeline cần biết resource nào đã được tạo và cấu hình máy đã tới bước nào. Không chạy destroy tự động như một cách rollback mặc định nếu có dữ liệu hoặc resource dùng chung.

## 26. Rollback và phục hồi

Rollback hạ tầng và rollback cấu hình bên trong máy có thể là hai thao tác khác nhau.

- Hạ tầng: chuyển traffic về target cũ, khôi phục route hoặc launch template version trước.
- Image: triển khai lại image version trước nếu image mới có lỗi.
- Configuration: reapply version cấu hình đã biết tốt hoặc dùng backup file.
- Application: rollback artifact hoặc release version.
- Secret: rotate hoặc khôi phục version secret theo chính sách.

Trước rollout, cần có:

- Bản image/version trước đó còn khả dụng.
- Cấu hình version control và artifact có thể truy xuất.
- Snapshot/backup cho dữ liệu cần giữ.
- Health check và tiêu chí dừng rollout.
- Owner quyết định rollback.
- Cách xác minh state và remote infrastructure sau rollback.

Terraform state không tự lưu bản sao đầy đủ của OS hoặc file cấu hình để rollback máy. Cần quản lý image, configuration artifact và data backup riêng.

## 27. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Terraform apply pass nhưng ứng dụng chưa chạy | Instance đã tạo nhưng bootstrap/configuration chưa xong | Thêm readiness check và stage cấu hình riêng. |
| User data thay đổi nhưng package không cập nhật | Cloud-init chỉ chạy theo semantics của lần boot/instance | Dùng configuration management hoặc replace theo image policy. |
| Provisioner timeout | Runner không route tới target hoặc SSH/WinRM bị chặn | Kiểm tra network path từ runner, bastion và firewall. |
| Apply lỗi nhưng instance vẫn tồn tại | Resource đã tạo trước khi provisioner thất bại | Kiểm tra state/remote object, sửa cấu hình và chạy plan mới. |
| Package drift không xuất hiện trong Terraform plan | Package không được mô hình hóa bởi provider resource | Dùng configuration management/inventory/compliance scanner. |
| cloud-init và Ansible ghi đè cùng file | Không phân định ownership | Chỉ định một công cụ sở hữu file và tách bootstrap khỏi config lâu dài. |
| Secret xuất hiện trong user data | Credential được nhúng trực tiếp vào bootstrap | Thu hồi/rotate secret, dùng workload identity hoặc secret manager. |
| Máy mới không thể cài package | Package repository/DNS/proxy không truy cập được | Kiểm tra egress hoặc dùng image có package đã được chuẩn bị. |
| Máy chạy khác nhau giữa các lần deploy | Image hoặc package version không được pin | Pin image, package source và configuration version. |
| Destroy instance làm mất dữ liệu | Disk/data lifecycle không được tách | Dùng volume/data resource riêng, backup và review destroy plan. |

## 28. Checklist chọn công cụ

Trước khi quyết định dùng Terraform, cloud-init, image hay configuration management, hãy hỏi:

- Đây là tài nguyên cloud hay trạng thái bên trong OS?
- Trạng thái cần quản lý một lần hay phải hội tụ định kỳ?
- Có cần kiểm kê package/file/service sau triển khai không?
- Cấu hình có thể build trước thành image không?
- Máy có thể bị replace thường xuyên không?
- Runner có network access an toàn tới target không?
- Credentials được cấp phát và thu hồi thế nào?
- Công cụ có idempotent và có báo cáo trạng thái không?
- Có owner rõ cho từng package/file/service không?
- Khi rollout lỗi, có thể quay về image/configuration version trước không?

## 29. Bài thực hành

Thiết kế một web server trên cloud bằng Terraform và một công cụ cấu hình bên trong máy. Không cần tạo tài nguyên production; có thể hoàn thành bằng sơ đồ, HCL và playbook mẫu.

Yêu cầu:

- Terraform tạo subnet, security group, instance và IAM role.
- Image hoặc cloud-init chuẩn bị baseline OS.
- Ansible cài Nginx, ghi file cấu hình và bảo đảm service running.
- Readiness check xác nhận health endpoint.
- Pipeline chỉ đưa instance vào load balancer sau khi cấu hình hoàn tất.

Thực hiện:

1. Vẽ sơ đồ các resource Terraform quản lý và các bước chạy bên trong VM.
2. Viết input variables cho image ID, instance type, subnet và environment.
3. Viết HCL tạo instance và gắn user data bootstrap tối thiểu.
4. Viết playbook Ansible mô tả package và service desired state.
5. Xác định runner cần kết nối tới backend, provider API và target qua những endpoint nào.
6. Chỉ ra dữ liệu nào không được ghi vào user data, state, output hoặc log.
7. Thiết kế readiness check và điều kiện đưa máy vào load balancer.
8. Mô tả cách cập nhật Nginx mà không cần thay toàn bộ network resource.
9. Mô tả cách build image mới khi cần nâng major OS version.
10. Thiết kế rollback cho image/configuration và giải thích phần nào Terraform state không thể khôi phục.

### Câu hỏi phân tích

- Nếu Terraform tạo instance thành công nhưng Ansible thất bại, trạng thái hạ tầng và máy có thể ra sao?
- Nếu package được cài thủ công qua SSH, Terraform có phát hiện drift không?
- Khi nào nên chuyển cấu hình từ user data sang image pipeline?
- Làm thế nào bảo đảm cloud-init không ghi đè file do Ansible quản lý?
- Vì sao không nên dùng remote-exec cho mọi thao tác cài đặt?

## Tự kiểm tra

- Infrastructure provisioning khác machine configuration management ở điểm nào?
- Terraform quản lý những resource nào khi tạo một máy ảo?
- Cloud-init và user data phù hợp với loại công việc nào?
- Vì sao user data không phải cơ chế configuration management liên tục?
- Packer hỗ trợ mô hình immutable image ra sao?
- Ansible idempotency giúp ích gì khi cấu hình máy?
- Vì sao Terraform state không phải package inventory?
- Provisioner có những rủi ro nào đối với apply và state?
- Runner cần network access gì để cấu hình máy qua SSH/WinRM?
- Làm thế nào tách ownership để Terraform, cloud-init và Ansible không ghi đè lẫn nhau?
- Rollback image, configuration và infrastructure khác nhau như thế nào?

## Tài liệu tham khảo

- Terraform provisioners: https://developer.hashicorp.com/terraform/language/resources/provisioners/syntax
- Terraform remote-exec: https://developer.hashicorp.com/terraform/language/resources/provisioners/remote-exec
- AWS EC2 user data: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/user-data.html
- cloud-init documentation: https://cloudinit.readthedocs.io/
- Ansible documentation: https://docs.ansible.com/
- Packer documentation: https://developer.hashicorp.com/packer/docs
