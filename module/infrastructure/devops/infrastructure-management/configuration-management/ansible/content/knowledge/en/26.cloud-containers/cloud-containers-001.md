# Phân biệt cấp phát tài nguyên với cấu hình bên trong máy

Khi triển khai ứng dụng trên cloud, một nhóm kỹ sư cần tạo mạng, máy ảo, đĩa, firewall và load balancer; nhóm khác cần cài package, tạo tài khoản, đặt cấu hình và bật dịch vụ. Hai nhóm công việc thường diễn ra nối tiếp nên dễ bị gọi chung là “triển khai hạ tầng”, nhưng chúng có **đối tượng, vòng đời, cách kiểm tra và rủi ro riêng**.

Bài học thuộc chương **Cloud và container** trong lộ trình quản lý cấu hình hạ tầng bằng Ansible. Trọng tâm là phân biệt:

- **Cấp phát tài nguyên (*provisioning*):** tạo, thay đổi hoặc xóa tài nguyên như VM, VPC/subnet, security group, load balancer, block storage, Kubernetes cluster và một số dịch vụ cloud được quản lý.
- **Cấu hình bên trong máy (*configuration management*):** đưa OS và phần mềm trên host đã có về trạng thái mong muốn: user, package, file, service, quyền, cấu hình ứng dụng.
- **Đóng gói và vận hành container:** xây dựng image chứa ứng dụng, chuẩn hóa host/runtime và triển khai image qua nền tảng điều phối.

Ansible có thể tham gia **cả ba** bằng inventory, playbook, module, role và collection. Đây là cách phân biệt **trách nhiệm của thao tác**, không phải quy tắc “công cụ A chỉ tạo VM, công cụ B chỉ cài phần mềm”. Hiểu đúng ranh giới sẽ giúp tách code, quản lý bí mật qua Vault, chọn inventory và kiểm tra thay đổi trước khi vận hành nhiều máy.

## 1. Hai lớp trạng thái của một máy chủ cloud

Một máy ảo có ít nhất hai lớp trạng thái phải quản lý:

| Lớp | Đối tượng được điều khiển | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Tài nguyên cloud** | VM, CPU/RAM, image gốc, subnet, IP, đĩa, security group, identity | “Máy có tồn tại ở đúng nơi, đúng kích thước, đúng kết nối và quyền chưa?” |
| **Hệ điều hành bên trong VM** | Package, user/group, file, ứng dụng, service, firewall OS, chứng chỉ | “Máy đã được chuẩn hóa để chạy workload chưa?” |

Ví dụ một máy Linux phục vụ API:

**Ở lớp provisioning**, ta tạo VM trong private subnet, gắn security group chỉ mở các cổng cần thiết, cấp ổ đĩa đúng dung lượng và đặt tag sở hữu/môi trường.

**Ở lớp configuration**, ta cài runtime, tạo tài khoản dịch vụ ít quyền, render file cấu hình bằng Jinja2, bảo đảm systemd service đang chạy và kiểm tra API qua endpoint nội bộ.

```mermaid
flowchart TD
    A["Yêu cầu triển khai API"] --> B["Provisioning"]
    B --> C["Network / firewall / VM / disk / IP"]
    C --> D["Máy tồn tại và có đường quản trị"]
    D --> E["Bootstrap SSH/WinRM"]
    E --> F["Configuration management"]
    F --> G["Package / user / file / service"]
    G --> H["Health check và đưa vào phục vụ"]
```

**Bootstrap** là giai đoạn nối hai lớp: máy vừa được tạo phải đủ điều kiện cho Ansible kết nối và thực thi module, chẳng hạn SSH/WinRM hoạt động, tài khoản hợp lệ và Python phù hợp trên Linux.

## 2. Phân định theo đối tượng và giao diện điều khiển

| Tiêu chí | Provisioning | Configuration management |
| --- | --- | --- |
| Đối tượng | Resource trên cloud/hypervisor, tài nguyên nền tảng | OS, middleware, file và service bên trong guest |
| Giao diện | Cloud API, hypervisor API, API nền tảng | SSH/WinRM, module chạy trên host, API của dịch vụ |
| Thao tác mẫu | Tạo VM, attach disk, thay subnet, mở security group | Cài package, render template, quản lý service |
| Thời điểm | Tạo mới, scale, thay kiến trúc, hủy tài nguyên | Bootstrap, nâng cấp, vá cấu hình, vận hành định kỳ |
| Rủi ro | Xóa nhầm VM/disk, đổi IP, mở rule sai, tăng chi phí | Restart sai lúc, sai quyền file, cấu hình lỗi, lộ secret |
| Kiểm tra | So sánh state khai báo với resource thật qua API | Kiểm tra trạng thái host và thay đổi module dự kiến |

Một số yêu cầu nghe gần giống nhau nhưng thuộc các lớp khác nhau:

- “Mở TCP 443 trên **security group của VPC**” là quản lý tài nguyên cloud.
- “Cho phép TCP 443 trên **firewalld hoặc Windows Firewall trong VM**” là cấu hình OS.
- “Cho Nginx lắng nghe cổng 443 và dùng chứng chỉ” là cấu hình dịch vụ.
- “Tạo listener 443 trên **cloud load balancer**” là quản lý tài nguyên cloud.

Cùng một cổng mạng có thể phải được khai báo tại nhiều lớp. Mở một lớp chưa chứng minh ứng dụng đã có thể được truy cập.

## 3. Vai trò của Ansible và công cụ IaC

Một mô hình quen thuộc là dùng Terraform/OpenTofu hoặc một công cụ Infrastructure as Code (IaC) tương đương để quản lý mạng và VM; sau đó Ansible quản lý cấu hình trong host.

```mermaid
flowchart LR
    A["IaC: mô tả tài nguyên"] --> B["Cloud API: VM + mạng + disk"]
    B --> C["Địa chỉ và metadata host"]
    C --> D["Inventory"]
    D --> E["Ansible roles: cấu hình guest"]
    E --> F["Health check"]
```

Tuy nhiên, Ansible cũng có các collection chuyên kết nối cloud API, ví dụ `amazon.aws`, `azure.azcollection` hoặc `google.cloud`. Khi playbook Ansible gọi API để tạo VM, đó vẫn là **provisioning**. Khi cùng playbook sử dụng `ansible.builtin.package` để cài gói trong guest, đó là **configuration management**.

Sự phân biệt này quan trọng hơn tên công cụ. Nên xác định:

1. Ai sở hữu **vòng đời tài nguyên** VM/network/disk?
2. Ai chịu trách nhiệm **đưa cấu hình guest về trạng thái mong muốn**?
3. Source of truth nào được dùng để phát hiện sửa đổi thủ công (*drift*)?
4. Credential cloud API và credential SSH/WinRM được phân quyền thế nào?
5. Khi tài nguyên thay mới, ai cập nhật inventory hoặc cung cấp inventory động?

Tránh để hai công cụ quản lý cùng một thuộc tính mà không có hợp đồng rõ ràng. Ví dụ Terraform và một playbook Ansible cùng cập nhật một security group với hai bộ rule khác nhau sẽ dễ tạo hiện tượng “sửa lại” lẫn nhau.

## 4. Quy trình ví dụ: cấp phát hai VM rồi cấu hình bằng Ansible

Giả sử nhóm API staging cần hai VM Linux trong private subnet. Việc tạo VM và network là một giai đoạn; đưa cấu hình vào OS là giai đoạn khác.

### 4.1. Giai đoạn A — tạo tài nguyên cloud

Công cụ provisioning chịu trách nhiệm:

- Chọn image đã được phê duyệt và kích thước VM.
- Đặt VM trong subnet và zone phù hợp.
- Cấu hình security group, identity/role, đĩa và tag.
- Cấp địa chỉ truy cập cho hệ thống quản trị.
- Xuất thông tin host để giai đoạn cấu hình sử dụng.

Đoạn HCL dưới đây minh họa một VM AWS. Đây là **trích đoạn**, không phải file Terraform chạy độc lập: dự án thực phải cấu hình provider, variables, subnet, security group, access policy và state.

```hcl
resource "aws_instance" "api" {
  ami                    = var.approved_ami_id
  instance_type          = var.api_instance_type
  subnet_id              = var.private_subnet_id
  vpc_security_group_ids = [var.api_security_group_id]

  tags = {
    Name        = "staging-api-01"
    Environment = "staging"
    Role        = "api"
    ManagedBy   = "iac"
  }
}

output "api_private_ip" {
  value = aws_instance.api.private_ip
}
```

Đoạn code trên thể hiện **thay đổi trạng thái tài nguyên cloud**. Nó chưa cài ứng dụng, chưa tạo tệp cấu hình và chưa bảo đảm tiến trình API đang chạy.

Nếu cần hai VM, dự án IaC có thể dùng cơ chế lặp resource thích hợp và output danh sách IP. Giai đoạn Ansible chỉ bắt đầu khi output đã có và host đáp ứng yêu cầu kết nối.

### 4.2. Giai đoạn B — tạo inventory và biến theo môi trường

Ví dụ inventory sau dùng hai IP thuộc dải dành cho tài liệu; **không phải địa chỉ host đang hoạt động**.

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    api:
      hosts:
        staging-api-01:
          ansible_host: 192.0.2.21
        staging-api-02:
          ansible_host: 192.0.2.22
      vars:
        ansible_user: automation
```

**`inventories/staging/group_vars/api.yml`**

```yaml
---
api_service_name: demo-api
api_listen_port: 8080
api_log_level: info
api_config_dir: /etc/demo-api
```

`ansible_host` trỏ đến địa chỉ mà controller thực sự có thể kết nối. Trong private subnet có thể phải sử dụng VPN, bastion hoặc một hệ thống điều khiển nằm cùng mạng. Không suy luận VM có private IP thì controller mặc nhiên SSH được.

Với môi trường autoscaling, thông tin VM có thể thay đổi liên tục. Khi đó, dùng **inventory động từ cloud API** hoặc một quy trình đồng bộ inventory được kiểm soát, thay vì copy IP thủ công và quên cập nhật khi VM bị thay thế.

### 4.3. Giai đoạn C — cấu hình guest bằng role Ansible

Cấu trúc dự án:

```text
config-automation/
├── ansible.cfg
├── playbooks/
│   └── configure-api.yml
├── inventories/
│   └── staging/
│       ├── hosts.yml
│       └── group_vars/
│           └── api.yml
└── roles/
    └── api_base/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        └── templates/
            └── api.conf.j2
```

**`ansible.cfg`**

```ini
[defaults]
roles_path = ./roles
```

**`roles/api_base/defaults/main.yml`**

```yaml
---
api_service_name: demo-api
api_listen_port: 8080
api_log_level: info
api_config_dir: /etc/demo-api
```

**`roles/api_base/tasks/main.yml`**

```yaml
---
- name: Kiểm tra tham số cấu hình
  ansible.builtin.assert:
    that:
      - api_listen_port | int >= 1
      - api_listen_port | int <= 65535
      - api_config_dir is string
      - api_config_dir | length > 1
    fail_msg: "Đầu vào cấu hình API không hợp lệ"

- name: Tạo thư mục cấu hình
  ansible.builtin.file:
    path: "{{ api_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render file cấu hình
  ansible.builtin.template:
    src: api.conf.j2
    dest: "{{ api_config_dir }}/api.conf"
    owner: root
    group: root
    mode: "0644"
```

**`roles/api_base/templates/api.conf.j2`**

```jinja2
name = {{ api_service_name }}
listen_port = {{ api_listen_port }}
log_level = {{ api_log_level }}
```

**`playbooks/configure-api.yml`**

```yaml
---
- name: Chuẩn hóa cấu hình API trên các máy staging
  hosts: api
  become: true
  gather_facts: true
  serial: 1

  roles:
    - role: api_base
```

Các tác vụ này tạo **thư mục và file trong guest OS**, không thay số lượng VM, không đổi subnet hay security group.

Ví dụ chưa cài/chạy một dịch vụ `demo-api` thật vì không có package/executable cụ thể được cung cấp. Trong dự án thực, có thể mở rộng role bằng `ansible.builtin.package`, `ansible.builtin.user`, `ansible.builtin.systemd_service`, handlers và health check.

### 4.4. Kiểm tra trước khi áp dụng

Từ thư mục gốc `config-automation/`:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --check --diff --limit staging-api-01
```

Lệnh `--list-hosts` và `--syntax-check` không tự triển khai. `--check --diff` có thể cần kết nối/đặc quyền trên host và chỉ mô phỏng trong phạm vi module hỗ trợ. Với IP tài liệu, thao tác kết nối sẽ không thành công.

Sau khi đổi thành host lab thực tế và được cấp quyền, có thể chạy thật trên một máy:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --limit staging-api-01
```

**Ranh giới credential:** tạo VM cần quyền cloud API. Cấu hình OS cần SSH/WinRM và `become` hoặc cơ chế nâng quyền tương ứng. Hai loại credential nên tách quyền và vòng đời.

## 5. Bootstrap: bước cầu nối quan trọng

VM vừa được tạo có thể chưa đáp ứng các yêu cầu để Ansible chạy module:

- SSH/WinRM chưa hoạt động hoặc chưa được mở qua route/firewall.
- Tài khoản/khoá quản trị chưa được cấp.
- Image Linux thiếu Python tương thích với Ansible.
- Cloud-init hoặc trình quản lý gói đang chạy khiến package manager bị khóa.
- DNS, hostname hoặc CA trust chưa sẵn sàng.

**Bootstrap** đưa host tới trạng thái có thể quản lý. Có thể thực hiện qua image chuẩn, cloud-init/user data ở giai đoạn tạo VM hoặc cơ chế chuẩn hóa máy được tổ chức cho phép.

```mermaid
flowchart LR
    A["Tạo VM"] --> B["Image / cloud-init bootstrap"]
    B --> C["SSH hoặc WinRM sẵn sàng"]
    C --> D["Ansible role"]
    D --> E["Health check"]
```

Không nên đưa toàn bộ logic cấu hình của hệ thống vào một script user data rất dài. Khi đó khó kiểm thử và cập nhật độc lập, khó xem trước thay đổi và khó khôi phục một bước đơn lẻ. Hãy dành bootstrap cho những yêu cầu tối thiểu, rồi chuyển phần cấu hình thường xuyên thay đổi sang role/playbook.

Với Linux tối giản thiếu Python, `ansible.builtin.raw` có thể được dùng cho một lệnh bootstrap thích hợp với OS. Module `raw` có giới hạn về ngữ nghĩa idempotent và check mode so với module trạng thái, nên chỉ dùng ở giai đoạn cần thiết.

**Lưu ý an toàn:** tránh đưa mật khẩu, khoá cá nhân hoặc token vào user data không được bảo vệ; dữ liệu bootstrap có thể được lưu trong metadata/control plane hoặc log tùy nền tảng.

## 6. Trường hợp một yêu cầu có hai giai đoạn

Không phải công việc nào cũng chỉ nằm ở một lớp. Một số yêu cầu có chuỗi thao tác:

| Nhu cầu | Phần provisioning | Phần configuration |
| --- | --- | --- |
| Cấp đĩa dữ liệu | Tạo và attach volume cloud | Phân vùng/filesystem, mount, quyền OS |
| Cung cấp dịch vụ web | Tạo VM/LB/network | Cài Nginx/app, cấu hình service, chứng chỉ |
| Cấp môi trường database | Tạo managed database instance | Tạo schema, role DB, quyền và migration |
| Mở kết nối tới dịch vụ | Security group, route, listener | OS firewall, bind address, ứng dụng |
| Tăng năng lực xử lý | Tăng số/loại VM | Đảm bảo VM mới có cấu hình/ứng dụng |
| Cụm Kubernetes | Tạo cluster và node pools | Triển khai workload và chính sách qua Kubernetes API |

Ví dụ attach volume xong chưa có nghĩa ứng dụng có thể sử dụng đĩa. Guest vẫn phải nhận thiết bị, tạo filesystem nếu phù hợp và mount. Ngược lại, việc format đĩa phải tuân theo yêu cầu dữ liệu và có kiểm tra thiết bị để tránh xóa dữ liệu thật.

Tương tự, Terraform báo VM `running` không chứng minh application endpoint sẵn sàng. Sau cấu hình phải có bước kiểm tra process/service và health nghiệp vụ.

## 7. Container xuất hiện thì ranh giới thay đổi ra sao?

Trong hệ thống container hóa, có thêm hai lớp:

1. **Image:** thành phần ứng dụng và các dependency được đóng gói tại thời điểm build.
2. **Runtime/orchestrator:** cách chạy image, gắn volume, truyền cấu hình/secret, expose network, scale và kiểm tra readiness.

```mermaid
flowchart TD
    A["IaC tạo VM hoặc cluster"] --> B["Cấu hình host / runtime"]
    C["Dockerfile + source"] --> D["Build image"]
    D --> E["Registry: image theo tag/digest"]
    B --> F["Container runtime / scheduler"]
    E --> F
    F --> G["Workload và health check"]
```

Một lỗi phổ biến là SSH/exec vào container đang chạy để cài package, sửa file hoặc đưa mã ứng dụng mới vào. Các thay đổi như vậy có thể **mất khi container bị tạo lại**. Để triển khai có thể tái lập:

- Cần thêm thư viện, mã ứng dụng hoặc file nằm trong image → sửa source/Dockerfile, build và phát hành **image mới**.
- Cần đổi biến môi trường, cấu hình ngoài, secret hoặc volume → cập nhật định nghĩa workload và cơ chế inject cấu hình.
- Cần đổi kernel, host runtime hoặc đĩa vật lý → quản lý **host/nền tảng**, có thể bằng IaC và role Ansible.
- Cần đổi số lượng replicas hoặc policy Kubernetes → quản lý qua **Kubernetes API** hoặc công cụ GitOps.

Trong container, phần mềm thường không được quản lý bằng systemd **bên trong mỗi container**. Tiến trình chính do runtime/scheduler quản lý. Những thao tác Ansible với systemd vẫn có giá trị ở **host Linux** nếu bạn trực tiếp chịu trách nhiệm vận hành host đó.

## 8. Ví dụ xây dựng image thay vì sửa container đang chạy

Một ví dụ tối giản:

```text
container-demo/
├── Dockerfile
└── public/
    └── index.html
```

**`Dockerfile`**

```dockerfile
FROM nginx:stable-alpine
COPY public/ /usr/share/nginx/html/
```

**`public/index.html`**

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Ứng dụng mẫu</title></head>
  <body><h1>Ứng dụng được đóng gói trong image</h1></body>
</html>
```

Trên máy thử nghiệm có Docker:

```bash
docker build -t example-web:1.0.0 .
docker run --rm -p 127.0.0.1:8080:80 example-web:1.0.0
```

Thay nội dung HTML đồng nghĩa tạo và triển khai một **image mới**. Không cần dùng Ansible chép `index.html` vào filesystem tạm thời của container đã chạy.

Ví dụ sử dụng base tag `stable-alpine` để minh họa; tag này có thể đổi theo thời gian. Trong pipeline production, nên chốt base image bằng digest/phiên bản đã phê duyệt, kiểm thử, quét lỗ hổng và quản lý artifact bất biến.

**Không đưa secret production vào image:** một image thường được phân phối qua registry và có thể được sử dụng ở nhiều môi trường. Secret nên được truyền lúc chạy qua cơ chế quản lý bí mật được phê duyệt.

## 9. Ansible vẫn hữu ích trong hạ tầng container

Ansible có thể dùng để quản lý host chạy container:

```yaml
---
- name: Chuẩn bị thư mục dữ liệu cho container trên host
  hosts: container_hosts
  become: true

  tasks:
    - name: Tạo thư mục dữ liệu
      ansible.builtin.file:
        path: /srv/container-data
        state: directory
        owner: root
        group: root
        mode: "0750"
```

Task trên tác động lên **filesystem của host**, không vào image/container. Khi mount thư mục vào workload thật, phải kiểm tra UID/GID của tiến trình trong container, quyền POSIX/SELinux/AppArmor và phương án backup.

Ngoài cấu hình host, Ansible có các collection như `community.docker` và `kubernetes.core` để làm việc với container API hoặc Kubernetes API.

Ví dụ tạo một Kubernetes ConfigMap (giả định cluster và namespace đã tồn tại):

```yaml
---
- name: Khai báo ConfigMap cho ứng dụng demo
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Bảo đảm ConfigMap có dữ liệu mong muốn
      kubernetes.core.k8s:
        state: present
        definition:
          apiVersion: v1
          kind: ConfigMap
          metadata:
            name: example-web-config
            namespace: demo
          data:
            LOG_LEVEL: info
```

Bài lab này cần collection `kubernetes.core`, thư viện Kubernetes Python và kubeconfig/credential đủ quyền tại nơi chạy module. Namespace `demo` phải có sẵn.

Tác vụ đang **cập nhật tài nguyên Kubernetes qua API**, không sửa file trong pod. Nếu ứng dụng nhận cấu hình ConfigMap qua environment variables, pod hiện tại thường phải được rollout/recreate để nhận giá trị mới; thay ConfigMap đơn thuần không tự làm biến môi trường của container đang chạy thay đổi.

Với managed Kubernetes, nhà cung cấp cloud có thể sở hữu một phần vòng đời OS/node. Không mặc định SSH vào mọi node để áp dụng role nếu mô hình managed service không hỗ trợ hoặc không yêu cầu.

## 10. Inventory tĩnh và động khi tài nguyên thay đổi

**Inventory tĩnh** thích hợp khi host ít thay đổi, danh sách được quản lý và update cùng quá trình provisioning.

**Inventory động** thích hợp khi VM xuất hiện/biến mất do autoscaling, hoặc muốn lọc qua cloud API dựa trên tag, region, account và metadata.

```text
Cloud tag: Environment=staging, Role=api
                  |
                  v
       Dynamic inventory plugin
                  |
                  v
          Nhóm host staging_api
                  |
                  v
             Ansible role
```

Inventory động không tự bảo đảm an toàn. Một bộ lọc quá rộng có thể đưa cả production vào tập host. Cần kiểm soát credential API, bộ lọc đúng account/region/tag, loại host không sẵn sàng và kiểm tra `--list-hosts`.

Các collection cloud có inventory plugin với cấu hình riêng; phải đối chiếu phiên bản plugin và yêu cầu credential của môi trường. Không copy cấu hình từ một cloud provider rồi giả định tên option giống provider khác.

Trong autoscaling, thường không nên cấu hình thủ công từng máy đã thay bằng bản mới mà không có pipeline tự động: cần quy trình bootstrap + configuration ổn định để VM thay thế có thể sẵn sàng phục vụ.

## 11. Tách giá trị môi trường và secret theo đúng lớp

Cùng một ứng dụng có thể có:

| Cấu hình | Development | Staging | Production |
| --- | --- | --- | --- |
| Số VM | 1 | 2 | Theo yêu cầu tải |
| VM size | Nhỏ | Vừa | Theo benchmark/SLO |
| API log level | debug | info | warning |
| Endpoint database | DB dev | DB staging | DB production |
| Secret truy cập DB | Riêng dev | Riêng staging | Riêng production |
| Container replica | 1 | 2 | Theo mức tải |

**Số VM và kích thước** là input của provisioning. **Log level và endpoint** là input của configuration/runtime. **Replica** là tài nguyên ở tầng orchestrator. **Secret** cần được lưu và cấp qua hệ thống bí mật phù hợp.

Trong role Ansible, dùng `defaults/main.yml` cho giá trị dùng chung có mức ưu tiên thấp và `group_vars`/`host_vars` để ghi đè theo môi trường.

Ví dụ:

**`roles/api_base/defaults/main.yml`**

```yaml
---
api_log_level: info
```

**`inventories/development/group_vars/api.yml`**

```yaml
---
api_log_level: debug
```

Các trường như database password, private key hoặc API token không nên có mặc định dạng rõ trong role hoặc trong image. Có thể dùng **Ansible Vault**, secret manager, workload identity hoặc cơ chế cấp bí mật khi chạy theo chính sách tổ chức.

Ansible Vault bảo vệ file đã mã hóa khi lưu trữ; **log, diff, file được render trên host và quyền của workload** vẫn cần kiểm soát. Với task xử lý secret, cân nhắc `no_log: true` và bảo vệ quyền file phù hợp.

## 12. Idempotence và drift ở từng lớp

Cả provisioning và configuration đều hướng tới trạng thái mong muốn, nhưng phương pháp kiểm tra khác nhau:

- Ở lớp cloud, công cụ IaC so sánh resource thật qua API với khai báo và state. Thay đổi có thể cập nhật tại chỗ hoặc buộc **thay mới** VM/đĩa, tùy thuộc thuộc tính/provider.
- Ở lớp guest, module Ansible thường idempotent: file đúng nội dung, package đã có hoặc service đã chạy thì không cần thay đổi.
- Ở lớp image, tính tái lập dựa trên Dockerfile, source và artifact đã build; nên gắn định danh bất biến.
- Ở Kubernetes, desired state của workload được quản lý qua manifest/API và các controller đối chiếu trạng thái theo thời gian.

| Lớp | Drift ví dụ | Cách xác minh |
| --- | --- | --- |
| Cloud resource | Security group bị sửa bằng console | Plan/đối chiếu provider API với khai báo IaC |
| Guest OS | File `/etc/demo-api/api.conf` bị sửa thủ công | Ansible `template` với `--check --diff` |
| Container image | Tag trỏ đến nội dung khác trước đó | Pin image digest, kiểm tra artifact |
| Kubernetes | Deployment bị đổi replica hoặc image ngoài quy trình | Đối chiếu manifest/GitOps với trạng thái cluster |

**Một ứng dụng báo lỗi không nhất thiết do sai cấu hình host.** Hãy truy nguyên theo lớp: resource cloud → mạng/identity → bootstrap/kết nối → file/service → health ứng dụng.

Ansible task `changed: false` không chứng minh mọi yêu cầu nghiệp vụ đã đạt. Ví dụ file đúng nhưng service bị crash, hoặc VM đang chạy nhưng không thể kết nối tới database.

## 13. Phối hợp thứ tự và quyền giữa các giai đoạn

Một pipeline tham khảo:

```mermaid
flowchart TD
    A["Review yêu cầu thay đổi"] --> B["Plan / kiểm tra hạ tầng"]
    B --> C["Áp dụng provisioning"]
    C --> D["Xuất IP / tag / inventory"]
    D --> E["Đợi bootstrap và kết nối"]
    E --> F["Ansible syntax-check và check/diff"]
    F --> G["Triển khai ở staging / một host"]
    G --> H{"Health đạt?"}
    H -- "Có" --> I["Rollout theo đợt"]
    H -- "Không" --> J["Điều tra và phục hồi"]
```

Các điểm cần chú ý:

1. **Không chạy cấu hình quá sớm.** VM có thể ở trạng thái `running` trước khi SSH/WinRM hoạt động.
2. **Không suy luận IP tồn tại mãi.** Thay VM có thể thay địa chỉ hoặc danh tính host; inventory cần cập nhật.
3. **Không cấp quyền quá mức.** Quyền quản lý cloud API, quyền cấu hình guest và quyền secret ứng dụng là những phạm vi khác nhau.
4. **Không đồng loạt thay production.** Dùng batch/`serial`, `--limit`, health check và cơ chế cập nhật phù hợp nền tảng.
5. **Không coi check mode là mô phỏng tuyệt đối.** Các module và cloud API có giới hạn; phải thử trên môi trường đại diện.
6. **Không coi rollback cấu hình là restore dữ liệu.** Quay về image/role cũ chưa chắc phục hồi database, filesystem hoặc tài nguyên đã bị xóa.

Các bước có tác động hạ tầng và dữ liệu cần được kiểm tra trước khi chạy thật theo quy trình của tổ chức.

## 14. Phân biệt managed service với host tự quản lý

Cloud còn cung cấp managed database, managed Kubernetes, serverless và dịch vụ nền tảng. Với một dịch vụ được quản lý, bạn có thể không sở hữu OS bên trong.

Ví dụ:

- **Managed database:** provisioning tạo instance, vùng mạng, storage và policy; phần schema/user/database có thể được cấu hình qua DB API/client, nhưng không SSH vào OS database như máy tự quản lý.
- **Managed Kubernetes:** cloud cung cấp control plane và một phần node lifecycle; workload được quản lý qua Kubernetes API. Vai trò Ansible trên node chỉ được dùng khi mô hình nền tảng cho phép và thật sự cần.
- **Serverless:** cấu hình ứng dụng thường đi kèm artifact/deployment settings, environment variables và IAM; không tồn tại một VM bền vững để Ansible cấu hình package theo lối truyền thống.

Câu hỏi phù hợp là **“Ai sở hữu OS và API nào cho phép thay đổi trạng thái mong muốn?”**, thay vì “Mọi thứ chạy trên cloud đều cần Ansible SSH vào”.

## 15. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| VM có trong console nhưng Ansible không kết nối | Bootstrap SSH/WinRM, network, route hoặc identity chưa sẵn sàng | Kiểm tra image, access, firewall và thời điểm boot |
| IaC và Ansible liên tục sửa ngược security group | Hai công cụ cùng sở hữu một thuộc tính | Chỉ định một nguồn sự thật cho từng tài nguyên |
| Port đã mở trong OS nhưng người dùng vẫn không truy cập | Security group/LB/routing ở cloud chưa đúng | Kiểm tra nhiều lớp network |
| Inventory cũ chứa VM đã bị autoscaling thay | Danh sách tĩnh không đồng bộ | Dùng inventory động hoặc output provisioning có kiểm soát |
| Ansible chạy thành công nhưng app không phục vụ | Chưa start/reload/health hoặc dependency chưa sẵn sàng | Bổ sung handler và readiness probe |
| Sửa file trong container rồi mất dữ liệu khi restart | Thay đổi nằm trong container tạm thời | Build image mới hoặc dùng config/volume được quản lý |
| Image tag giống nhau nhưng nội dung khác | Tag không bất biến | Pin digest và theo dõi artifact |
| Secret lộ trong user data, log hoặc image | Trộn secret vào dữ liệu không được bảo vệ | Dùng Vault/secret manager và hạn chế output |
| Quay về mã IaC cũ nhưng dữ liệu không phục hồi | Rollback resource không tự restore stateful data | Có backup và kế hoạch phục hồi riêng |
| Thay đổi cloud nhỏ dẫn đến VM bị replace | Thuộc tính/provider yêu cầu thay mới | Xem plan, bảo vệ dữ liệu và phê duyệt thay đổi |

## 16. Bài tập thực hành

**Bài 1 — Phân loại thao tác.** Phân loại các yêu cầu “tạo subnet”, “mở security group”, “cài Python”, “tạo user deploy”, “tạo Kubernetes cluster”, “render ConfigMap” và “đổi số replica”. Với mỗi thao tác, chỉ ra đối tượng/API đang bị thay đổi.

**Bài 2 — Nối provisioning với inventory.** Giả sử công cụ IaC xuất hai địa chỉ tài liệu `192.0.2.21` và `192.0.2.22`. Tạo inventory staging nhóm `api` rồi kiểm tra bằng `ansible-inventory --graph`. Không thử kết nối tới IP minh họa.

**Bài 3 — Role dùng chung.** Tạo role `api_base` và playbook `configure-api.yml` như mục 4. Đặt mặc định `api_listen_port: 8080`; chỉ thay `api_log_level` trong `group_vars` của development. Giải thích vì sao role không cần biết cloud provider.

**Bài 4 — Bootstrap.** Liệt kê điều kiện một VM Linux mới cần có trước khi chạy module Ansible. Gắn mỗi điều kiện vào image, network, identity hoặc guest OS.

**Bài 5 — Image và container.** Build Dockerfile ở mục 8 trên lab. Thay HTML rồi build phiên bản mới. Giải thích vì sao tạo image mới tái lập tốt hơn việc dùng `docker exec` để sửa file trong container đang chạy.

**Bài 6 — Drift ở hai lớp.** Giả sử security group bị sửa tay, còn `api.conf` trong VM bị sửa khác template. Nêu công cụ kiểm tra và nguồn sự thật cho từng lớp.

**Bài 7 — Thiết kế pipeline.** Xây dựng chuỗi review IaC → provisioning → cập nhật inventory → chờ SSH → Ansible `--syntax-check`/`--check --diff` → rollout staging → health → production theo batch. Đánh dấu các bước có thể gây downtime hoặc mất dữ liệu.

### Câu hỏi tự đánh giá

1. Vì sao tạo VM và cài package trên VM là hai lớp công việc khác nhau?
2. Ansible có thể dùng để cấp phát cloud resource không? Điều gì quyết định bản chất của task?
3. Inventory nối provisioning với configuration như thế nào?
4. Vì sao VM báo `running` chưa đủ để Ansible cấu hình thành công?
5. Khi autoscaling thay VM, inventory tĩnh không được cập nhật sẽ gặp vấn đề gì?
6. Vì sao sửa trực tiếp file trong container đang chạy thường không bền vững?
7. Khi nào nên dùng role Ansible trên host, khi nào nên build image mới?
8. Vì sao cổng TCP có thể phải cấu hình ở cloud firewall, OS firewall và application?
9. Vì sao `--check --diff` không thay thế health check?
10. Rollback phiên bản role/container có tự khôi phục dữ liệu đã thay đổi không?

## Ghi nhớ

- **Provisioning** quản lý tài nguyên hạ tầng; **configuration management** chuẩn hóa OS và dịch vụ bên trong host.
- **Ansible có thể thực hiện cả hai**, nhưng cần phân định nguồn sự thật, credential, vòng đời và kiểm tra từng lớp.
- **Bootstrap và inventory** giúp nối máy vừa được cấp phát với role/playbook dùng chung.
- **Trong container**, thay đổi ứng dụng thường được đóng gói thành image mới; cấu hình workload nên quản lý qua API nền tảng thay vì sửa container đang chạy.
- **Kiểm tra theo chuỗi cloud API → kết nối → file/service → health**, kết hợp `--check --diff` và triển khai theo đợt, giúp vận hành nhiều máy an toàn và nhất quán.
