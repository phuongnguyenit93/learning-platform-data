# Kết hợp Ansible với đầu ra Terraform mà không chồng quyền sở hữu

Khi triển khai ứng dụng trên cloud, Terraform thường tạo hạ tầng như máy ảo, subnet, security group và địa chỉ mạng; Ansible tiếp tục cấu hình hệ điều hành, cài phần mềm, triển khai tệp và quản lý dịch vụ bên trong những máy đó. Hai công cụ bổ trợ cho nhau vì mỗi công cụ giải quyết một loại trạng thái khác nhau. Rủi ro xuất hiện khi **cả Terraform lẫn Ansible đều cho rằng mình là nơi quyết định giá trị cuối cùng của cùng một tài nguyên**: Terraform đặt cấu hình khi tạo máy, Ansible thay đổi nó, rồi lần `terraform apply` sau lại ghi đè hoặc tạo máy mới.

Bài học thuộc chương **Cloud và container** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Mục tiêu là kết nối những kiến thức về inventory, kết nối, playbook, module, biến Jinja2, roles, collections và quản lý bí mật với luồng triển khai hạ tầng do Terraform tạo ra. Trọng tâm là **sử dụng Terraform output như dữ liệu đầu vào cho Ansible**, đồng thời thiết lập ranh giới quyền sở hữu tài nguyên đủ rõ để áp dụng thay đổi nhiều lần một cách nhất quán.

Sau bài này, bạn có thể:

- Phân biệt Terraform quản lý *vòng đời tài nguyên hạ tầng* và Ansible quản lý *trạng thái cấu hình trên máy đích*.
- Thiết kế bảng quyền sở hữu để tránh hai công cụ cùng sửa một tài nguyên.
- Xuất thông tin host tối thiểu qua `terraform output -json` và chuyển thành inventory Ansible.
- Triển khai theo thứ tự `terraform apply → export inventory → validate → Ansible canary/rollout`.
- Nhận diện nguy cơ từ state, output chứa secret, `user_data`, remote provisioner và inventory cũ sau khi máy được thay thế.
- Chọn khi nào nên chuyển sang dynamic inventory hoặc công cụ quản lý workload container phù hợp.

## 1. Hai công cụ quản lý hai loại trạng thái

Terraform làm việc chủ yếu với API của nhà cung cấp hạ tầng để xác định, tạo, thay đổi và hủy **resource**. Nó so sánh cấu hình HCL, state và dữ liệu đọc từ nhà cung cấp để lập kế hoạch thay đổi. Ansible kết nối tới đích và thực hiện **task** nhằm đưa cấu hình máy, tệp, gói và dịch vụ về trạng thái mong muốn.

Ví dụ một ứng dụng web chạy trên hai EC2 instance:

```mermaid
flowchart TD
    I["Mã Terraform: VM, subnet, SG, tags"] --> T["Terraform plan / apply"]
    T --> C["Máy ảo và tài nguyên cloud"]
    T --> O["Terraform output: host + địa chỉ quản trị"]
    O --> G["Inventory sinh ra cho Ansible"]
    P["Playbook + roles Ansible"] --> A["Ansible controller"]
    G --> A
    A --> S1["Máy app01: package, file, service"]
    A --> S2["Máy app02: package, file, service"]
    C --> S1
    C --> S2
```

Terraform output **không phải cơ chế trao quyền cho Ansible**. Nó là dữ liệu mô tả những giá trị Terraform biết được, chẳng hạn địa chỉ IP và tên host sau khi tạo máy. Để chạy playbook, Ansible vẫn cần kết nối tới host, quyền thực thi phù hợp, module hoạt động đúng với OS và các bí mật cần thiết.

### Bảng quyền sở hữu tham khảo

| Tài nguyên hoặc trạng thái | Công cụ sở hữu trong ví dụ | Giải thích |
| --- | --- | --- |
| VPC, subnet, route table, cloud security group | **Terraform** | Đây là resource có vòng đời qua API cloud. |
| EC2 instance, image ID, instance type, volume và tag cloud | **Terraform** | Tạo/thay thế máy và thay đổi thuộc tính cloud. |
| Địa chỉ IP/hostname do cloud cấp | **Terraform xuất ra**, Ansible **chỉ đọc** | Dùng để xác định đích; không cập nhật IP cloud bằng Ansible. |
| Tài khoản SSH và Python tối thiểu khi máy mới khởi tạo | **Bootstrap được xác định trước** | Cloud image/cloud-init có thể chuẩn bị điều kiện để Ansible kết nối. |
| Gói Nginx, cấu hình web, tệp nội dung, dịch vụ trong guest OS | **Ansible** | Cấu hình được quản lý lặp lại bằng playbook/role. |
| Bí mật truy cập, DB password, token | **Secret manager/Ansible Vault và chính sách cấp quyền** | Terraform output không phải kho bí mật; owner của hệ thống phát hành secret cần rõ. |
| Triển khai workload Kubernetes | **Chọn một owner nhất quán** | Helm/GitOps/Ansible hoặc Terraform tùy kiến trúc, tránh cùng quản lý một Deployment. |

**Ranh giới không phụ thuộc tên công cụ:** về kỹ thuật, Terraform *có thể* thao tác một số tài nguyên ứng dụng và Ansible *có thể* tạo VM qua module cloud. Điều quan trọng là trong **một hệ thống cụ thể**, mỗi tài nguyên có **một nguồn chân lý** và các công cụ khác không âm thầm ghi lại trạng thái của nó.

## 2. Ví dụ chồng quyền sở hữu và cách tách

### Trường hợp xung đột: Terraform và Ansible cùng đặt cấu hình Nginx

Giả sử Terraform khai báo `user_data` cài Nginx và ghi `/etc/nginx/sites-available/default`, còn role Ansible cũng chỉnh cùng tệp này. Ngay sau lần `ansible-playbook`, server có thể đúng trạng thái Ansible muốn. Nhưng khi instance bị tạo lại, **cloud-init có thể ghi phiên bản khác** theo `user_data` trước khi Ansible chạy. Nếu hai định nghĩa tiếp tục khác nhau, tiến trình triển khai trở nên khó dự đoán và khó xác định ai chịu trách nhiệm khi cấu hình lệch.

Giải pháp là xác định rõ:

- Terraform chịu trách nhiệm **tạo máy và điều kiện bootstrap tối thiểu** để có thể điều khiển máy (ví dụ image đã có Python, người dùng SSH được cấp khóa).
- Ansible chịu trách nhiệm **cài và cấu hình Nginx**, không phải một script trong `user_data` có chức năng giống role.
- Nếu cần cấu hình trong image bất biến (*golden image*), hãy xác định cấu hình đó là trạng thái nền, không để Ansible và quá trình xây dựng image tiếp tục cùng thay đổi một file ngoài thỏa thuận.

Bootstrap chỉ nên làm những gì cần để Ansible hoặc agent quản trị có thể bắt đầu. Mẫu “để Terraform chạy `remote-exec` với hàng chục lệnh cấu hình rồi Ansible chạy lại chính các lệnh ấy” thường tạo ra hai nơi duy trì logic, khó lặp lại và khó phục hồi.

### Hai lớp khác nhau không nhất thiết là chồng quyền sở hữu

Terraform quản lý cloud security group và Ansible quản lý firewall bên trong Linux **có thể** cùng tồn tại, vì chúng là hai loại tài nguyên khác nhau. Tuy nhiên, chính sách cổng nào được phép phải nhất quán: security group mở cổng `443` nhưng host firewall chặn `443` vẫn khiến ứng dụng không truy cập được. Phân chia owner từng lớp đi kèm yêu cầu phối hợp thiết kế và kiểm thử luồng mạng.

## 3. Terraform output dùng để tạo inventory như thế nào?

Đầu ra Terraform là giao diện trao đổi dữ liệu giữa hai giai đoạn. Một output tốt nên chứa **đủ thông tin để chọn đích**, chẳng hạn tên host, IP hoặc DNS, group/role và thông tin định tuyến cần thiết; nó không nên chứa nguyên state, password, private key hoặc token.

### 3.1. Định dạng output

Terraform hỗ trợ đọc output có định dạng máy xử lý được:

```bash
terraform output
terraform output -json
terraform output -json ansible_inventory
```

- `terraform output`: hiển thị giá trị output dạng dễ đọc.
- `terraform output -json`: hiển thị đối tượng JSON cho **tất cả output** có trong state, kèm metadata liên quan.
- `terraform output -json ansible_inventory`: hiển thị **giá trị JSON của một output được đặt tên**; thích hợp để đưa thẳng sang bước sinh inventory.

Điểm cần nhớ: `terraform output` đọc các giá trị đã có trong **Terraform state**, không tự quét mọi VM hiện tại trong tài khoản cloud. Nếu tài nguyên đã thay đổi bên ngoài Terraform, output có thể không còn phản ánh thực tế cho đến khi Terraform đồng bộ lại state bằng quy trình thích hợp. Tránh dùng dữ liệu output cũ sau khi vừa thay thế máy.

### 3.2. Vì sao không đọc trực tiếp `terraform.tfstate`?

State lưu thông tin chi tiết về tài nguyên và **có thể chứa dữ liệu nhạy cảm**, kể cả giá trị mà giao diện CLI đánh dấu `sensitive`. Đọc hoặc phát tán nguyên state chỉ để lấy hai IP làm tăng phạm vi thông tin có thể lộ. Thay vào đó, Terraform module nên **xuất một hợp đồng dữ liệu nhỏ và rõ kiểu**:

```text
Terraform chịu trách nhiệm:
  - resource VM
  - tên host dùng trong inventory
  - địa chỉ truy cập của VM

Ansible chỉ nhận:
  - group: app
  - host: app01, app02
  - ansible_host: địa chỉ tương ứng
```

Trong hạ tầng thật, địa chỉ quản trị riêng, nhãn môi trường hoặc metadata host cũng có thể nhạy cảm; kiểm soát quyền đọc file inventory được tạo theo chính sách của tổ chức.

## 4. Lab: Terraform xuất inventory JSON để Ansible sử dụng

Ví dụ dưới đây minh họa **hai EC2 instance dùng image Ubuntu**, với giả định bạn đã có tài khoản AWS hợp lệ, subnet và security group sẵn có. Security group cho phép kết nối SSH **từ Ansible controller hoặc bastion phù hợp**. AMI do người chạy cung cấp phải phù hợp vùng triển khai, có SSH, Python 3 và tài khoản đăng nhập đã được cấu hình. Để tránh lẫn lộn quyền sở hữu, **Terraform trong ví dụ không cài Nginx**.

Đây là lab kiến trúc, không phải cấu hình bảo mật production hoàn chỉnh. Các lệnh sẽ tạo tài nguyên có chi phí nếu chạy trên AWS thật; chỉ thực hiện trong môi trường thử nghiệm được phép sử dụng.

### 4.1. Cấu trúc thư mục

```text
terraform-ansible-lab/
├── infra/
│   └── main.tf
├── roles/
│   └── web/
│       ├── tasks/main.yml
│       └── templates/index.html.j2
├── site.yml
└── .generated/
    └── inventory.json      # Tạo ra sau terraform apply, không commit
```

Thư mục `.generated/` chứa dữ liệu tạm do pipeline tạo. Thêm nó vào `.gitignore` nếu dữ liệu inventory không thuộc tài liệu cần lưu trong Git. Terraform state và tệp plan cũng cần backend/quyền truy cập phù hợp, không đưa vào repository.

### 4.2. Terraform tạo hạ tầng và khai báo output

**`infra/main.tf`**

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

variable "aws_region" {
  type = string
}

variable "ubuntu_ami_id" {
  type = string
}

variable "app_subnet_id" {
  type = string
}

variable "app_security_group_ids" {
  type = list(string)
}

variable "ssh_key_pair_name" {
  type = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_instance" "app" {
  for_each = toset(["app01", "app02"])

  ami                    = var.ubuntu_ami_id
  instance_type          = "t3.small"
  subnet_id              = var.app_subnet_id
  vpc_security_group_ids = var.app_security_group_ids
  key_name               = var.ssh_key_pair_name

  tags = {
    Name        = each.key
    Environment = "lab"
    ManagedBy   = "Terraform"
  }
}

output "ansible_inventory" {
  description = "Inventory tối thiểu dành cho Ansible"

  value = {
    all = {
      children = {
        app = {
          hosts = {
            for name, vm in aws_instance.app :
            name => {
              ansible_host = vm.private_ip
            }
          }
        }
      }
    }
  }
}
```

Điểm chính:

1. `aws_instance.app` là resource do **Terraform** sở hữu. Không tạo, xóa hoặc thay đổi cùng instance từ các task Ansible cloud.
2. `for_each` tạo các instance có tên logic ổn định `app01` và `app02`, ngay cả khi IP thay đổi sau một lần thay thế.
3. `output "ansible_inventory"` chỉ chứa nhóm host và `ansible_host`, dùng `private_ip` cho mạng quản trị nội bộ; controller phải có đường truy cập thích hợp (VPN, bastion hoặc chạy cùng mạng).
4. Output **không chứa** mật khẩu, SSH private key, cloud access key, dữ liệu user-data hay toàn bộ state.

`ubuntu_ami_id`, subnet, security group, EC2 key pair, quyền AWS và các điều kiện khác phải được cung cấp từ môi trường lab. Ví dụ cố ý không tự tạo lại các resource mạng vì chúng thuộc hạ tầng có thể đang được quản lý ở module Terraform khác. Quy trình thực tế cần quản lý provider version, state backend/locking, CIDR và quyền IAM theo tiêu chuẩn của tổ chức.

### 4.3. Apply rồi xuất đúng output

Từ thư mục gốc dự án, trên shell Unix:

```bash
# Khởi tạo provider/backend
terraform -chdir=infra init

# Xem và lưu kế hoạch thay đổi để review
terraform -chdir=infra plan -out=tfplan

# Áp dụng chính kế hoạch đã review
terraform -chdir=infra apply tfplan

# Xuất duy nhất giá trị output phục vụ Ansible
mkdir -p .generated
terraform -chdir=infra output -json ansible_inventory \
  > .generated/inventory.json

# Kiểm tra file không rỗng và Ansible đọc được cấu trúc inventory
test -s .generated/inventory.json
ansible-inventory -i .generated/inventory.json --list
ansible-inventory -i .generated/inventory.json --graph
```

Các lệnh `mkdir -p`, `test -s`, `\` nối dòng theo shell Unix; khi dùng PowerShell, cần chuyển sang cú pháp PowerShell tương ứng. Đường dẫn `.generated/inventory.json` là **artifact tạo sau apply**, không phải một resource cloud mới và không cần Terraform quản lý.

**Kết quả minh họa** sau khi Terraform xuất JSON (địa chỉ chỉ là ví dụ):

```json
{
  "all": {
    "children": {
      "app": {
        "hosts": {
          "app01": {
            "ansible_host": "10.20.1.11"
          },
          "app02": {
            "ansible_host": "10.20.1.12"
          }
        }
      }
    }
  }
}
```

Định dạng JSON trên cũng là dữ liệu YAML hợp lệ về mặt cú pháp, và được Ansible inventory loader xử lý khi nạp file phù hợp. Vì cơ chế plugin/phiên bản Ansible có thể khác nhau, **luôn chạy `ansible-inventory --list` hoặc `--graph` để xác nhận** rằng nhóm `app` và hai host đã được đọc đúng trước khi chạy playbook.

Đừng nhầm hai lệnh `terraform output -json` và `terraform output -json ansible_inventory`: lệnh đầu xuất đối tượng gồm nhiều output và metadata, còn lệnh sau lấy **giá trị** của output đã đặt tên. Ghi toàn bộ output không đúng dạng vào file inventory sẽ khiến cấu trúc khác dự kiến.

### 4.4. Ansible cấu hình hệ điều hành và ứng dụng

Terraform đã cung cấp địa chỉ host. Ansible chỉ cần dùng inventory đó để kết nối và quản lý Nginx bên trong hai máy Ubuntu.

**`site.yml`**

```yaml
---
- name: Cài trang demo trên máy do Terraform tạo
  hosts: app
  gather_facts: false
  become: true
  serial: 1

  pre_tasks:
    - name: Đợi SSH và Python trên host sẵn sàng
      ansible.builtin.wait_for_connection:
        delay: 3
        timeout: 180

    - name: Thu thập facts cho các role
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Chỉ chấp nhận Ubuntu cho role demo
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
        fail_msg: "Role demo chỉ được thiết kế cho Ubuntu."

  roles:
    - web
```

`serial: 1` làm cho Ansible xử lý từng host thay vì đồng thời cả nhóm; đây là lựa chọn phù hợp để dễ quan sát trong lab. `wait_for_connection` xử lý khoảng trễ giữa thời điểm API cloud báo VM đã tạo và lúc hệ điều hành cho phép đăng nhập. Việc kiểm tra này yêu cầu máy đích hỗ trợ module kết nối tương ứng, bao gồm Python trong ví dụ Linux. Nếu image chưa có Python, cần thiết kế bootstrap riêng trước khi chạy các module đó.

**`roles/web/tasks/main.yml`**

```yaml
---
- name: Cài Nginx trên Ubuntu
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Tạo trang chủ từ Jinja2
  ansible.builtin.template:
    src: index.html.j2
    dest: /var/www/html/index.html
    owner: root
    group: root
    mode: "0644"

- name: Bật và khởi chạy Nginx
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true

- name: Xác minh HTTP trên chính host
  ansible.builtin.uri:
    url: http://127.0.0.1/
    status_code: 200
    timeout: 5
```

**`roles/web/templates/index.html.j2`**

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Ansible Demo</title></head>
<body>
  <h1>Trang web được cấu hình bằng Ansible</h1>
  <p>Host: {{ inventory_hostname }}</p>
</body>
</html>
```

Role `web` cài gói, ghi file trong guest OS và bảo đảm service chạy. Nó **không tạo EC2**, không sửa security group cloud và không đổi các `tags` mà Terraform quản lý. Mẫu trên giả định image Ubuntu dùng bố cục Nginx mặc định với web root `/var/www/html` và một HTTP listener trên cổng 80; cần chỉnh role nếu OS/image khác. Phép kiểm tra `uri` chỉ chứng minh HTTP trả `200` từ chính host, chưa chứng minh load balancer hoặc đường truy cập người dùng cuối.

Đây là ví dụ theo mục tiêu idempotency: chạy lại playbook với cùng package và nội dung template thường không cần sửa file hoặc restart service. Task `apt` vẫn có thể cập nhật package index theo chính sách cache; dùng output `changed` và trạng thái thực tế để đánh giá tác động thay vì suy đoán mọi task luôn `ok`.

### 4.5. Kiểm tra trước khi triển khai toàn nhóm

```bash
# Kiểm tra cú pháp và phạm vi host
ansible-playbook -i .generated/inventory.json site.yml --syntax-check
ansible-playbook -i .generated/inventory.json site.yml --list-hosts

# Chạy canary trước (tài khoản SSH và key cần được cấu hình hợp lệ)
ansible-playbook -i .generated/inventory.json site.yml \
  -u ubuntu --limit app01

# Khi canary đạt, chạy trên nhóm app còn lại
ansible-playbook -i .generated/inventory.json site.yml -u ubuntu
```

Bạn có thể dùng `--check --diff` nếu các module và trạng thái máy đích hỗ trợ. Trên một VM mới hoàn toàn, check mode có thể không thực sự cài Nginx nhưng các task sau lại cần thư mục và service do package tạo; vì thế kết quả mô phỏng **không đảm bảo là một lần deploy thật sẽ thành công**. Kiểm thử trên canary đã được cấp quyền vẫn cần thiết.

Mật khẩu sudo/SSH, key và thông tin cloud auth phải được cấp từ nguồn bảo vệ phù hợp; không đưa private key hoặc token vào Terraform output. Trong production, nên dùng pipeline có danh tính riêng theo môi trường và giới hạn quyền đến đúng resource.

## 5. Ranh giới sở hữu trong quy trình chạy nhiều lần

Khi đổi cỡ instance, Terraform có thể điều chỉnh hoặc thay thế VM tùy thuộc thuộc tính và nhà cung cấp. Ansible **không được kỳ vọng giữ lại cấu hình nằm trên ổ đĩa đã bị hủy**. Sau khi hạ tầng thay đổi, quy trình phải tái xuất inventory và chạy lại playbook trên máy mới.

| Sự kiện | Terraform xử lý | Ansible xử lý |
| --- | --- | --- |
| Thêm `app03` | Tạo instance, cập nhật output | Nạp inventory mới, cấu hình host mới. |
| Thay image của `app01` | Lập plan; có thể thay instance tùy thuộc resource | Chờ host mới sẵn sàng, chạy lại role. |
| Nginx config bị sửa thủ công | Không quản lý file này | Lần Ansible chạy tiếp theo phát hiện và đưa về trạng thái role định nghĩa. |
| Security group cloud lệch | Terraform phát hiện/điều chỉnh theo cấu hình của nó | Chỉ kiểm tra khả năng kết nối, không sửa trực tiếp resource Terraform sở hữu. |
| IP đổi sau tạo lại VM | Output/state thay đổi sau apply | Sinh lại inventory, không dùng file cũ. |
| Host ngừng đáp ứng SSH | Terraform có thể vẫn thấy instance tồn tại | Ansible báo lỗi kết nối; cần điều tra, không tự sửa cloud resource ngoài phạm vi. |
| Môi trường cần ngừng sử dụng | Terraform xử lý xóa resource theo kế hoạch được phê duyệt | Ansible có thể làm bước dọn ứng dụng nếu hợp đồng đòi hỏi, nhưng không thay thế hủy hạ tầng. |

Điều phối nhiều giai đoạn không có nghĩa rằng Ansible và Terraform chia sẻ một transaction chung. `terraform apply` thành công nhưng Ansible thất bại là một **trạng thái triển khai chưa hoàn tất**; pipeline cần báo lỗi, giữ thông tin chẩn đoán và cho phép chạy lại hoặc khôi phục theo kế hoạch.

### Sự khác nhau giữa drift của cloud và drift trên máy

- **Drift Terraform:** cloud resource khác với cấu hình Terraform, ví dụ security group có rule mới được thêm thủ công.
- **Drift Ansible:** Nginx config trên guest OS khác với template hoặc trạng thái service mong muốn.

Quy trình tốt cho phép mỗi công cụ phát hiện drift trong **phạm vi được giao**. Nếu phát hiện drift lặp đi lặp lại giữa hai công cụ, hãy xem lại bảng quyền sở hữu: rất có thể cùng một đối tượng đang được cấu hình ở hai nơi.

## 6. Ba anti-pattern cần tránh

### 6.1. Terraform provisioner làm thay công việc của role

Terraform có `local-exec`/`remote-exec` provisioner hoặc các cơ chế gắn lệnh khi tài nguyên được tạo. Chúng phù hợp với một số tác vụ đặc biệt, nhưng không nên mặc định dùng chúng để cài package, quản lý file dịch vụ và triển khai ứng dụng dài hạn nếu đã có Ansible.

Ví dụ không nên dùng làm cấu trúc chính:

```hcl
# Anti-pattern minh họa: cấu hình app trong lúc tạo VM
provisioner "remote-exec" {
  inline = [
    "sudo apt-get update",
    "sudo apt-get install -y nginx",
    "sudo systemctl enable --now nginx"
  ]
}
```

Các lệnh trên bị gắn với vòng đời resource cloud, thay vì một quy trình quản lý cấu hình có khả năng chạy lại khi máy bị drift. Đừng thêm một role Ansible cũng quản lý Nginx mà không xác định rõ ai sở hữu nó. Nếu bắt buộc dùng provisioner cho một việc nhỏ, ghi rõ phạm vi, thời điểm chạy, tính lặp lại và hậu quả khi thất bại.

### 6.2. Ansible thay resource Terraform qua API cloud

Giả sử Ansible có task gọi API để đổi EC2 tags hoặc security group mà Terraform cũng đang khai báo. Lần `terraform plan` kế tiếp có thể báo khác biệt và `apply` đưa thuộc tính về giá trị Terraform, tạo vòng lặp “sửa qua lại”.

Giải pháp: sửa **cấu hình Terraform** để thay đổi thuộc tính Terraform sở hữu. Nếu Ansible cần chỉ đọc thông tin cloud, dùng API/facts theo quyền chỉ đọc khi có thể và không ghi lại trạng thái cùng resource. Nếu cố ý giao một thuộc tính cho bộ điều khiển khác, phải thiết kế hợp đồng và `ignore_changes` rất thận trọng; không dùng `ignore_changes` như cách che giấu xung đột chưa được giải quyết.

### 6.3. Dùng output Terraform chứa toàn bộ state hoặc secrets

Ví dụ rủi ro:

```hcl
# Không nên xuất giá trị bí mật chỉ để tạo inventory
output "app_connection_bundle" {
  value = {
    host     = aws_instance.app["app01"].private_ip
    password = var.database_password
  }
  sensitive = true
}
```

Đánh dấu `sensitive = true` giúp Terraform **ẩn giá trị trong một số cách hiển thị**; nó **không mã hóa riêng output để ngăn người có quyền đọc state**, và các chế độ xuất dữ liệu cho máy (như `terraform output -json`) vẫn có thể hiển thị giá trị nhạy cảm dưới dạng bản rõ. Tuyệt đối không coi `sensitive = true` là cơ chế cấp quyền.

Với Ansible, giữ output nhỏ: `ansible_host`, hostname, group hoặc các thuộc tính định tuyến cần thiết. Secret ứng dụng được quản lý độc lập bằng Ansible Vault hoặc secret manager, phân tách quyền theo môi trường.

## 7. Terraform state, secret và CI/CD

### Terraform state không phải file trao đổi tùy tiện

State có thể chứa thông tin nhạy cảm về tài nguyên, output và dữ liệu từ provider. Trong môi trường nhóm, nên sử dụng backend có kiểm soát truy cập, mã hóa, backup và cơ chế **state locking** phù hợp. Đừng commit `terraform.tfstate`, file plan chứa thông tin nhạy cảm hoặc trích xuất state nguyên bản vào Git.

**Không ghép pipeline bằng cách cho Ansible trực tiếp phân tích `terraform.tfstate`.** Dùng output có kiểu và tên rõ ràng, hoặc dynamic inventory phù hợp với môi trường cloud.

### Ansible Vault và thông tin kết nối

Ví dụ inventory sinh ra chỉ chứa `ansible_host`. Danh tính SSH có thể do runner cung cấp qua SSH agent, key/credential store hoặc cơ chế kết nối được phê duyệt. Mật khẩu ứng dụng có thể được giải mã khi Ansible chạy bằng Vault; lưu ý:

- Không xuất private key và password vào Terraform output.
- Không đặt `ansible_password` plaintext trong inventory commit lên Git.
- Không in biến đã giải mã qua `debug`, callback hoặc log CI; sử dụng `no_log: true` ở các task cần thiết.
- Không quên phân quyền file tạm, log và artifact trên cả runner lẫn managed node.
- Đừng gộp chung quyền giải mã dev và prod chỉ vì cả hai dùng một playbook.

### Pipeline hai giai đoạn với ranh giới rõ ràng

```mermaid
flowchart TD
    A["Commit HCL / playbook đã review"] --> B["Terraform init / validate / plan"]
    B --> C{"Plan được chấp thuận?"}
    C -->|Không| X["Dừng"]
    C -->|Có| D["Terraform apply với state lock"]
    D --> E["Xuất output allowlist"]
    E --> F["Validate inventory và host scope"]
    F --> G["Ansible canary"]
    G --> H{"Readiness / smoke test đạt?"}
    H -->|Không| R["Dừng rollout, điều tra, khôi phục"]
    H -->|Có| I["Ansible triển khai theo batch"]
    I --> J["Kiểm tra trạng thái và ghi nhận kết quả"]
```

Hãy xem các điều kiện quan trọng của pipeline:

| Điều kiện | Vì sao cần? |
| --- | --- |
| Chỉ một pipeline Terraform được phép thay đổi cùng state một lúc | Tránh plan/apply chồng chéo, state xung đột. |
| Không chạy Ansible trên inventory sinh từ apply cũ | Ngăn kết nối nhầm IP/instance đã bị thay thế. |
| Kiểm tra `ansible-inventory --list` và `--list-hosts` | Xác nhận đúng host/group, tránh mở rộng phạm vi ngoài ý định. |
| Kiểm tra canary và readiness | Terraform báo VM tạo xong không có nghĩa ứng dụng hoạt động. |
| Danh tính prod và secret prod chỉ cấp cho job prod | Ranh giới môi trường được cưỡng chế ở IAM, CI và mạng, không chỉ bằng tên inventory. |
| Chặn hai đợt cấu hình đồng thời lên cùng host | Tránh task của các phiên bản playbook khác nhau đan xen. |
| Artifact tạm có quyền đọc phù hợp và được dọn theo vòng đời job | Giảm lộ hostname, IP, cấu hình hoặc metadata nội bộ. |

Các hệ thống có thay đổi lớn có thể tách thành hai pipeline: pipeline hạ tầng phát hành **artifact inventory hoặc metadata phiên bản** sau apply, pipeline cấu hình chỉ nhận artifact đã xác minh và chạy dưới danh tính riêng. Thiết kế này tăng tính truy vết khi đội hạ tầng và đội ứng dụng có quyền hạn khác nhau.

## 8. Nếu VM thay đổi thường xuyên: cân nhắc dynamic inventory

Trong hệ thống autoscaling, IP và số máy thay đổi liên tục. Xuất inventory tĩnh sau mỗi `terraform apply` có thể không đủ: một autoscaling group có thể sinh host mới **không thông qua apply tiếp theo**.

Khi đó có thể:

1. Để Terraform sở hữu **autoscaling group, launch template, network và các cloud tags**.
2. Dùng plugin dynamic inventory của cloud provider, chẳng hạn `amazon.aws.aws_ec2`, để tìm các instance phù hợp theo tag và trạng thái hiện tại.
3. Để Ansible đọc inventory động và cấu hình những máy đúng phạm vi, hoặc chuyển cấu hình bootstrap cố định vào image/agent nếu VM thay đổi quá nhanh.

Trong cách này, **Terraform là owner của tag cloud**, còn Ansible chỉ dùng chúng để chọn host. Phải lọc tag đủ cụ thể và cấu hình IAM chỉ đọc phù hợp; lọc theo tag chung chung như `Environment=prod` có thể chọn thêm các máy ngoài phạm vi.

Dynamic inventory không giải quyết mọi vấn đề: nếu máy chỉ sống vài phút, một playbook kéo dài có thể kết nối tới host đã bị hủy trong lúc chạy. Khi đó cần cân nhắc image baking, bootstrap, instance lifecycle hooks hoặc mô hình agent/pull và công cụ triển khai phù hợp hơn.

### Khi hệ thống dùng Kubernetes hoặc container

Ranh giới tương tự cũng áp dụng cho cluster và workload:

| Đối tượng | Owner thường gặp | Điều cần tránh |
| --- | --- | --- |
| VPC, cluster Kubernetes, node pool, IAM cloud | Terraform | Ansible tự thay đổi resource đã được Terraform khai báo. |
| Image container | Pipeline build/registry | Nhiều công cụ ghi đè tag mutable mà không có định danh artifact rõ ràng. |
| Kubernetes Deployment/Service/ConfigMap | Chọn **một** công cụ triển khai (Helm/GitOps/Ansible/Terraform) | Terraform và Ansible cùng cập nhật một Deployment. |
| Cấu hình host dành cho worker node (nếu thực sự cần) | Image bootstrap/agent/Ansible theo hợp đồng | Ansible sửa thủ công các node được nhà cung cấp quản lý và có thể bị thay thế. |

Với managed Kubernetes, thường không cần Ansible SSH vào mỗi node để deploy workload. Có thể dùng Terraform tạo cluster và công cụ triển khai Kubernetes riêng quản lý workload. Nếu Ansible thực hiện deployment qua Kubernetes modules, hãy **chọn Ansible làm owner của đối tượng đó** và tránh khai báo chính Deployment/Service ở Terraform nữa.

## 9. Quy trình phát hiện xung đột quyền sở hữu

Khi gặp một thay đổi bị ghi đè sau mỗi lần chạy, hãy điều tra theo thứ tự:

1. **Xác định đối tượng bị thay đổi.** Là instance type, cloud tag, file `/etc/nginx/...`, service systemd hay Kubernetes Deployment?
2. **Tìm định nghĩa desired state.** Terraform resource/attribute nào khai báo nó? Ansible task/role nào ghi vào nó? Có cloud-init, image build hoặc controller thứ ba không?
3. **Đối chiếu thời điểm.** Khi nào object đổi: lúc `terraform apply`, lúc VM boot, lúc `ansible-playbook`, hay lúc controller reconciler chạy?
4. **Chỉ định owner cuối cùng.** Nếu là resource cloud, thường sửa Terraform. Nếu là file/service trên guest OS, thường sửa Ansible. Với Kubernetes, chọn một bộ điều khiển được phê duyệt.
5. **Loại bỏ đường ghi trùng.** Di chuyển logic khỏi `user_data`, provisioner hoặc task API cloud không thuộc owner; cập nhật tài liệu hợp đồng đầu vào.
6. **Kiểm tra lại nhiều chu kỳ.** Chạy plan, apply và Ansible phù hợp, xem hệ thống có phát sinh diff do công cụ kia hay không.

### Phân biệt “drift” với “thay thế mong muốn”

Nếu Terraform thay thế một VM sau khi đổi image, Ansible mất cấu hình trên VM cũ không phải bug của Ansible. Máy mới cần được cấu hình lại. Ngược lại, nếu Ansible đổi cloud tag và Terraform đưa tag về giá trị cũ, đó có thể là **xung đột cùng đối tượng**. Chọn owner đúng giúp quyết định phải sửa nơi nào.

## 10. Tình huống thực hành

**Tình huống 1.** Terraform tạo hai EC2 instance; sau khi apply, Ansible cần biết IP của chúng. Đội muốn cho Ansible đọc thẳng file `terraform.tfstate`. Bạn đề xuất gì?

> **Gợi ý:** Khai báo output có kiểu và phạm vi nhỏ (tên host + IP), lấy bằng `terraform output -json <tên_output>`, xác minh JSON dưới dạng inventory. State có thể chứa secret hoặc metadata không cần thiết và không nên chia sẻ nguyên bản.

**Tình huống 2.** Cả `user_data` của Terraform lẫn role Ansible đều tạo `/etc/nginx/sites-available/default`. Mỗi lần thay EC2 instance, cấu hình Nginx thay đổi bất ngờ. Sửa thế nào?

> **Gợi ý:** Chỉ định Ansible sở hữu file và service Nginx. Đưa cấu hình ứng dụng ra khỏi `user_data` nếu nó trùng trách nhiệm; Terraform chỉ bootstrap điều kiện cần để Ansible kết nối.

**Tình huống 3.** Một máy được Terraform thay thế nên có IP mới, nhưng pipeline dùng file `.generated/inventory.json` từ lần chạy trước. Nguy cơ là gì?

> **Gợi ý:** Ansible có thể kết nối nhầm máy, kết nối tới IP không còn hợp lệ hoặc bỏ sót máy mới. Tạo inventory mới từ output sau apply và kiểm tra danh sách host trước khi chạy.

**Tình huống 4.** Một team muốn dùng `community.aws.ec2_instance` trong Ansible để đổi instance type của VM đang có trong Terraform. Điều gì có thể xảy ra?

> **Gợi ý:** Cả hai công cụ cùng tác động một resource. Terraform plan sau đó có thể phát hiện khác biệt và áp lại cấu hình hoặc thay resource. Theo hợp đồng, yêu cầu đổi instance type cần được thực hiện trong Terraform.

**Tình huống 5.** `terraform output` được khai báo `sensitive = true`; nhóm cho rằng có thể xuất nó vào log CI mà không ai đọc được. Nhận định này đúng không?

> **Gợi ý:** Sai. Chế độ xuất JSON hoặc đọc state vẫn có thể bộc lộ giá trị nhạy cảm. Không xuất secret qua inventory/output; dùng secret manager hoặc Vault với quyền cấp phát riêng.

**Tình huống 6.** Hệ thống có autoscaling, mỗi ngày xuất hiện hàng chục VM mới. Có nên chỉ chạy lại Terraform để cập nhật inventory không?

> **Gợi ý:** Không nhất thiết. Terraform output có thể không liệt kê các instance mới sinh động theo autoscaling nếu chúng không là resource trực tiếp của Terraform. Cân nhắc dynamic inventory theo cloud tags, image/agent bootstrap và quy trình quản lý vòng đời host phù hợp.

**Tình huống 7.** Terraform tạo một Kubernetes Deployment và Ansible cũng chạy module cập nhật image của Deployment ấy. Sau lần apply tiếp theo, image trở về phiên bản cũ. Cách sửa?

> **Gợi ý:** Chọn một công cụ sở hữu Deployment. Có thể để Terraform quản lý cluster/IAM và giao Deployment cho một công cụ triển khai ứng dụng; bỏ định nghĩa Deployment khỏi Terraform khi chuyển quyền sở hữu và xử lý state cẩn thận để tránh vô tình xóa đối tượng thật.

## 11. Checklist trước khi kết hợp Terraform và Ansible

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Có bảng owner theo resource/attribute | Mỗi đối tượng có một nguồn chân lý. |
| Terraform output được giới hạn | Chỉ host, IP, group và metadata cần thiết; không có secret. |
| State và plan được bảo vệ | Có backend/quyền phù hợp, locking và chính sách backup. |
| Inventory được sinh sau apply | Không dùng dữ liệu IP từ chu kỳ triển khai cũ. |
| Inventory được kiểm tra | `ansible-inventory --list`, `--list-hosts` đúng nhóm và số host. |
| Máy mới đủ điều kiện Ansible kết nối | SSH/agent, Python nếu cần, quyền `become` và mạng quản trị đã sẵn sàng. |
| Role chỉ quản lý phạm vi của mình | Không sửa instance/SG/tag mà Terraform sở hữu. |
| Có canary và xác minh ứng dụng | Không coi VM được tạo xong là ứng dụng sẵn sàng. |
| Có giới hạn chạy đồng thời | Tránh Terraform apply hoặc nhiều playbook ghi chồng trong cùng môi trường. |
| Có kế hoạch thay thế/rollback | Biết cách áp lại cấu hình cho VM mới và xử lý deployment chưa hoàn tất. |
| Secret phân tách theo môi trường | Job dev không có khóa prod; output/log không tiết lộ bí mật. |

## 12. Những nguyên tắc cần ghi nhớ

1. **Terraform sở hữu vòng đời resource cloud, Ansible sở hữu cấu hình bên trong host** là ranh giới đơn giản và hữu ích cho nhiều dự án; phải công bố rõ ngoại lệ nếu có.
2. **Đầu ra Terraform là hợp đồng dữ liệu**: xuất một inventory JSON tối thiểu, sinh lại sau apply, không đọc toàn bộ state để tìm IP.
3. **Không để hai công cụ cùng sửa một đối tượng**: user-data/provisioner trùng role, Ansible cloud module sửa Terraform-managed resource hoặc hai công cụ cùng quản lý Kubernetes Deployment đều dễ tạo drift.
4. **Tự động hóa theo giai đoạn**: review Terraform plan, apply, export inventory, kiểm tra đích, chạy Ansible canary, xác minh rồi mới mở rộng.
5. **Bảo vệ secrets và quyền truy cập độc lập**: Terraform output không phải vault; Ansible Vault cũng không thay IAM, SSH, quyền CI hoặc bảo mật runtime.
6. **Chọn inventory theo vòng đời hạ tầng**: xuất tĩnh phù hợp host tương đối ổn định; autoscaling và container động có thể cần dynamic inventory hoặc phương pháp triển khai khác.

Tài liệu tham khảo: [Terraform — Output values](https://developer.hashicorp.com/terraform/language/values/outputs), [Terraform — Command: output](https://developer.hashicorp.com/terraform/cli/commands/output), [Terraform — State and sensitive data](https://developer.hashicorp.com/terraform/language/state/sensitive-data), [Ansible — How to build your inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html), [Ansible — Using dynamic inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_dynamic_inventory.html), [Ansible — Playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_intro.html).
