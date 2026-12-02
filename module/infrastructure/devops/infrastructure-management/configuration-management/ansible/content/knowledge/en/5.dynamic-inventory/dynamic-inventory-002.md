# Lựa chọn collection cung cấp nguồn inventory phù hợp

## Mục tiêu bài học

Khi triển khai Ansible trên hạ tầng có máy ảo tăng giảm thường xuyên, địa chỉ IP thay đổi hoặc tài nguyên nằm trên nhiều nền tảng, việc duy trì danh sách máy thủ công dễ gây sai lệch. **Dynamic inventory** giúp Ansible lấy danh sách host, thuộc tính và nhóm từ một nguồn dữ liệu đang được quản lý, chẳng hạn AWS EC2, Azure Resource Manager, Google Compute Engine, VMware vSphere, OpenStack hoặc CMDB.

Tuy nhiên, không có một collection inventory dùng tối ưu cho mọi nguồn. Bài này hướng dẫn cách **chọn collection và inventory plugin theo nguồn dữ liệu thật**, xác định yêu cầu kết nối, xác thực, bộ lọc, tên host và khả năng vận hành; sau đó kiểm tra danh sách host trước khi chạy playbook thay đổi cấu hình.

Sau bài học, bạn có thể:

- Phân biệt **inventory source**, **inventory plugin**, **collection**, **connection plugin** và các module Ansible.
- Chọn đúng inventory plugin cho cloud, môi trường ảo hóa hoặc hệ thống quản lý tài sản.
- Thiết lập ví dụ nguồn AWS EC2 và Azure, kiểm tra host/group bằng `ansible-inventory`.
- Đánh giá quyền đọc API, phụ thuộc, hiệu năng, độ ổn định của host identity và rủi ro chọn nhầm môi trường.
- Ghi lại một quyết định lựa chọn plugin có thể kiểm chứng và vận hành nhất quán giữa máy cá nhân và CI.

## 1. Dynamic inventory khác gì inventory tĩnh?

Với inventory tĩnh, người vận hành tự ghi danh sách máy:

```ini
[web]
web01 ansible_host=10.20.1.11
web02 ansible_host=10.20.1.12
```

Khi cloud tự động tạo thêm `web03` hoặc đổi IP của `web02`, file trên có thể bị lỗi thời. Inventory động truy vấn một hệ thống đã biết tài nguyên hiện tại và dựng ra danh sách host tại thời điểm Ansible tải inventory.

```text
                       Control node chạy Ansible
                                  |
                                  | (1) Đọc tệp nguồn inventory
                                  v
                         Inventory plugin
                                  |
                                  | (2) API / SDK / credentials
                                  v
                     Nguồn dữ liệu có thẩm quyền
                        cloud / vCenter / CMDB
                                  |
                                  | (3) Trả VM, tag, vùng, IP, metadata
                                  v
                       Host / group / hostvars
                                  |
                                  | (4) Play chọn hosts theo nhóm
                                  v
                      Connection plugin (SSH,
                     WinRM, network_cli, ...)
                                  |
                                  v
                          Managed nodes
```

**Phân biệt trách nhiệm:**

| Khái niệm | Công dụng | Ví dụ |
| --- | --- | --- |
| **Inventory source** | Tệp/đường dẫn đưa vào tùy chọn `-i` | `inventory.aws_ec2.yml` |
| **Inventory plugin** | Đọc nguồn, gọi API và tạo host/group/hostvars | `amazon.aws.aws_ec2` |
| **Collection** | Gói phân phối plugin, module, role và tài liệu | `amazon.aws` |
| **Connection plugin** | Quyết định cách đi từ controller đến managed node | `ansible.builtin.ssh`, `ansible.builtin.winrm` |
| **Module/action** | Thực hiện công việc trên đích hoặc qua API | `ansible.builtin.package`, `ansible.builtin.ping` |

Ví dụ, collection `amazon.aws` cung cấp plugin để **liệt kê máy EC2**. Nhưng muốn cấu hình Linux trong EC2, Ansible vẫn cần thông tin SSH user, khóa, mạng/bastion và module phù hợp. Việc tìm ra host trong AWS **không chứng minh host đó kết nối SSH được**.

Ansible cũng hỗ trợ inventory script xuất JSON. Với nguồn được cộng đồng hỗ trợ, **inventory plugin** thường phù hợp hơn vì tích hợp sẵn cơ chế parse, tạo nhóm, cấu hình và cache. Script tự viết là phương án dành cho nguồn không có plugin phù hợp hoặc yêu cầu chuyển đổi đặc biệt; người viết phải tự bảo trì giao diện và xử lý lỗi.

## 2. Chọn collection từ nguồn dữ liệu, không từ hệ điều hành máy đích

Khi chọn inventory plugin, câu hỏi đầu tiên là: **hệ thống nào sở hữu danh sách tài nguyên chính xác nhất?** Một máy Linux chạy trên Azure nên được phát hiện từ Azure Resource Manager nếu Azure là nguồn quản lý vòng đời; không phải vì máy chạy Linux mà chọn một inventory plugin SSH.

Bảng đối chiếu những nguồn phổ biến:

| Nguồn dữ liệu | Collection | Inventory plugin FQCN | Dữ liệu lấy được / lưu ý |
| --- | --- | --- | --- |
| AWS EC2 | `amazon.aws` | `amazon.aws.aws_ec2` | Instance, vùng, trạng thái, IP, tags; xác thực AWS và quyền đọc EC2 |
| Microsoft Azure VMs | `azure.azcollection` | `azure.azcollection.azure_rm` | VM, resource group, IP, metadata từ Azure Resource Manager |
| Google Compute Engine | `google.cloud` | `google.cloud.gcp_compute` | Instance Compute Engine, zone, nhãn và địa chỉ từ GCP |
| VMware vCenter / ESXi | `vmware.vmware` | `vmware.vmware.vms` | Máy ảo từ vCenter/ESXi; xác thực và API của môi trường VMware |
| OpenStack | `openstack.cloud` | `openstack.cloud.openstack` | Server instance trong project/cloud được cấp quyền |
| ServiceNow CMDB | `servicenow.servicenow` | `servicenow.servicenow.now` | Bản ghi máy chủ theo phạm vi và dữ liệu CMDB |
| Dữ liệu host đã tải từ nguồn khác | `ansible.builtin` | `ansible.builtin.constructed` | Tạo nhóm/biến bổ sung; **không tự truy vấn cloud** |

Mỗi plugin có quy định về tên file cấu hình, thư viện Python và các tùy chọn riêng. Đối với VMware, dùng plugin mới `vmware.vmware.vms` khi đáp ứng được yêu cầu môi trường: plugin cũ `community.vmware.vmware_vm_inventory` đã bị loại khỏi `community.vmware` phiên bản mới. Với dự án cũ, kiểm tra hướng dẫn di chuyển trước khi nâng cấp.

Những tên trên là **FQCN** (Fully Qualified Collection Name), giúp chỉ rõ collection và plugin mà không phụ thuộc vào việc trùng tên giữa các gói. Cần kiểm tra tài liệu của **phiên bản collection thực tế đã cài** thay vì mặc định rằng ví dụ của một phiên bản cũ luôn dùng được.

### Vì sao cài `ansible-core` chưa đủ?

`ansible-core` có các thành phần lõi như parser, connection plugin SSH và inventory plugin `ansible.builtin.constructed`, nhưng những plugin cloud ở bảng trên thường thuộc **collection cài thêm**. Gói phân phối `ansible` có thể kèm nhiều community collections, song phiên bản và phạm vi phụ thuộc bản phát hành.

Kiểm tra ngay trên controller:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t inventory -l
ansible-doc -t inventory amazon.aws.aws_ec2
```

Lệnh `ansible-doc` cho biết tùy chọn, yêu cầu thư viện và quy tắc tên tệp của plugin. Nếu không thấy plugin, hãy kiểm tra collection đã được cài ở môi trường mà chính lệnh `ansible-inventory` đang dùng và có tương thích với `ansible-core` hay không.

## 3. Bộ tiêu chí chọn inventory plugin cho dự án

Khi có nhiều lựa chọn, đánh giá theo những trục dưới đây:

| Tiêu chí | Câu hỏi cần xác nhận | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| **Nguồn có thẩm quyền** | Đâu là hệ thống quyết định VM/host đang tồn tại? | Thiếu host, trùng host, dùng dữ liệu đã cũ |
| **Phạm vi hỗ trợ** | Plugin có hỗ trợ loại tài nguyên, vùng, tài khoản, dự án, resource group đang dùng? | Không lấy đủ tài nguyên hoặc lấy nhầm phạm vi |
| **Tính tương thích** | Phiên bản collection tương thích với `ansible-core`, Python và SDK của controller? | Không tải được plugin, lỗi import/deprecation |
| **Xác thực và quyền** | Có cơ chế identity cho người vận hành/CI và quyền API chỉ đọc thích hợp? | Lỗi 401/403, lộ bí mật hoặc cấp quyền quá rộng |
| **Kết nối controller → API** | Controller/CI truy cập endpoint quản lý được không? | Lỗi DNS/TLS/network dù máy đích vẫn hoạt động |
| **Định danh host** | Có ID ổn định, không trùng giữa các account/project/region? | Mất hostvars, ghi đè host hoặc chạy nhầm máy |
| **Địa chỉ quản trị** | Dùng private IP, public IP hay DNS? Có đường mạng qua VPN/bastion? | Inventory có host nhưng SSH/WinRM không tới được |
| **Lọc và nhóm** | Có hỗ trợ filter, `keyed_groups`, `groups`, `compose`? | Nhóm máy sai theo môi trường/role |
| **Tần suất cập nhật** | API có quota/rate limit; plugin có hỗ trợ cache TTL phù hợp? | Inventory chậm, lỗi API hoặc nhìn dữ liệu đã lỗi thời |
| **Bảo trì** | Plugin còn được duy trì? Có ghi chú thay thế, yêu cầu migration không? | Dự án khó nâng cấp và tái tạo trong CI |

Một quyết định tốt cần **đáp ứng cả việc phát hiện host và việc chọn đúng các host được phép thao tác**. Ví dụ, plugin trả toàn bộ VM trong subscription nhưng playbook cần riêng máy có tag `Environment=staging`. Phải lọc theo nguồn, kiểm tra tên nhóm, kết hợp quyền API giới hạn phạm vi và dùng `--limit` khi chạy nếu cần.

### Phân biệt quyền đọc inventory và quyền quản lý host

Có ít nhất hai lớp quyền độc lập:

1. **Controller → API nguồn:** identity được phép liệt kê tài nguyên, đọc tags và IP. Với AWS là quyền EC2 mô tả instance; với Azure là quyền đọc tài nguyên trong subscription/resource group.
2. **Controller → managed node:** SSH key, WinRM credential, kết nối mạng và quyền `become` trên máy đích.

Quyền đọc inventory không cấp quyền đăng nhập host. Ngược lại, có SSH key hợp lệ cũng không có nghĩa API inventory được phép liệt kê máy. Tách hai lớp này giúp chẩn đoán lỗi và áp dụng nguyên tắc quyền tối thiểu.

## 4. Ví dụ: lựa chọn `amazon.aws.aws_ec2` cho AWS

**Bối cảnh:** đội DevOps quản lý các máy ứng dụng EC2 được tạo/hủy tự động trong vùng `ap-southeast-1`. Máy có tag `Environment=staging` và `Role=web` hoặc `Role=worker`. Controller có đường mạng đến IP private của EC2 (chẳng hạn qua VPC, VPN hoặc bastion).

### Bước 1: cài collection và phụ thuộc

Trong môi trường Python dùng để chạy Ansible:

```bash
ansible-galaxy collection install amazon.aws

# Thư viện Python do plugin AWS cần trên controller
python -m pip install boto3 botocore

ansible-doc -t inventory amazon.aws.aws_ec2
```

Với dự án thật, dùng phiên bản collection và các thư viện Python **đã kiểm thử**, lưu ràng buộc trong tệp requirements phù hợp và cài cùng phiên bản ở CI. Lệnh cài bên trên minh họa cách bắt đầu, không đặt phiên bản cố định để tránh giả định phiên bản nào cũng tương thích với Python/Ansible của bạn.

### Bước 2: chuẩn bị quyền API

Identity trên controller cần quyền đọc danh sách instance/metadata của phạm vi sử dụng. Ví dụ có thể dùng AWS profile đã được cấp quyền, IAM role của workload hoặc cơ chế chứng thực ngắn hạn phù hợp. Không ghi `AWS_ACCESS_KEY_ID` và `AWS_SECRET_ACCESS_KEY` trực tiếp vào file inventory hoặc commit chúng lên Git.

Trong shell dành riêng cho buổi thực hành, khi có profile hợp lệ:

```bash
export AWS_PROFILE=ansible-inventory-readonly
```

Tên profile ở đây là ví dụ; hệ thống thật phải tạo và cấp quyền profile hoặc role trước.

### Bước 3: tạo nguồn `staging.aws_ec2.yml`

```yaml
---
plugin: amazon.aws.aws_ec2

regions:
  - ap-southeast-1

# Chỉ chọn instance chạy và được gắn tag staging
filters:
  instance-state-name: running
  tag:Environment: staging

# Dùng instance ID để phân biệt các host trong một nguồn
hostnames:
  - instance-id

# Gom nhóm từ giá trị tag Role: role_web, role_worker, ...
keyed_groups:
  - key: ec2_tags.Role
    prefix: role

# Nếu controller có đường mạng tới private IP
compose:
  ansible_host: private_ip_address
```

Các lựa chọn có ý nghĩa:

- `plugin` chỉ định rõ inventory plugin cần thực thi.
- `regions` giới hạn nơi truy vấn, giảm độ trễ và tránh kéo máy ngoài phạm vi.
- `filters` chuyển điều kiện lọc instance tới API AWS; cần kiểm tra tên tags và trạng thái thực tế.
- `hostnames` giúp chọn một định danh host. Với nhiều account, hãy đánh giá nguy cơ trùng và bổ sung chiến lược đặt tên phù hợp.
- `keyed_groups` đưa host vào nhóm từ metadata `ec2_tags.Role`. Một host thiếu tag `Role` sẽ không vào nhóm role đó.
- `compose.ansible_host` gán địa chỉ mà connection plugin sẽ dùng để kết nối. **Đường mạng tới private IP phải tồn tại**, nếu không cần phương án public DNS/SSH bastion phù hợp.

Lưu ý về phiên bản: với các phiên bản `amazon.aws` mới, nên sử dụng biến `ec2_tags`; một số ví dụ cũ dùng biến `tags` đã bị đánh dấu ngừng hỗ trợ. Việc cập nhật collection có thể yêu cầu điều chỉnh biểu thức tạo nhóm.

### Bước 4: kiểm tra trước khi chạy playbook

```bash
# Xem toàn bộ host và hostvars; không thay đổi hạ tầng
ansible-inventory -i staging.aws_ec2.yml --list

# Quan sát cây nhóm
ansible-inventory -i staging.aws_ec2.yml --graph

# Nếu không thấy dữ liệu, tăng mức log để tìm lỗi plugin/API
ansible-inventory -i staging.aws_ec2.yml --graph -vvv

# Xem các host mà Ansible sẽ chọn
ansible -i staging.aws_ec2.yml role_web --list-hosts
```

Trước khi thực hiện bất kỳ playbook nào, hãy xác nhận **vùng, account, số lượng host, tên nhóm và ansible_host** có đúng với phạm vi được giao. Nếu thiếu quyền API, không thấy máy hoặc nhận máy ở môi trường khác, dừng ở bước kiểm tra inventory để giải quyết nguồn dữ liệu.

Dùng `--limit role_web` khi triển khai thử chỉ là thêm lớp giới hạn; không thay thế việc lọc nguồn inventory và phân quyền chính xác.

## 5. Ví dụ đối chiếu: Azure, GCP, VMware và OpenStack

Cách chọn và kiểm tra tương tự AWS nhưng **cú pháp plugin, yêu cầu SDK và cơ chế xác thực khác nhau**. Không nên sao chép các khóa `filters`, `regions` hay `hostnames` của AWS sang plugin khác.

### Azure Resource Manager

Phù hợp khi VM được quản lý trong Azure subscription/resource group. Collection và plugin tương ứng:

```bash
ansible-galaxy collection install azure.azcollection
ansible-doc -t inventory azure.azcollection.azure_rm
```

Tạo `staging.azure_rm.yml`:

```yaml
---
plugin: azure.azcollection.azure_rm

# Ví dụ cho buổi thực hành có phiên Azure CLI hợp lệ
auth_source: cli

# Chỉ lấy các nhóm tài nguyên thuộc phạm vi cần quản lý
include_vm_resource_groups:
  - rg-app-staging
```

```bash
ansible-inventory -i staging.azure_rm.yml --graph
```

Plugin có quy định tên file kết thúc `azure_rm.yml` hoặc `azure_rm.yaml`; với ví dụ này phải có Azure CLI đã xác thực và thư viện phụ thuộc của collection theo phiên bản đang dùng. Trong CI, ưu tiên cơ chế identity không lưu mật khẩu tĩnh (managed/workload identity hoặc service principal theo quy định). Plugin có thể dùng public IP hoặc private IP tùy metadata VM; **luôn kiểm tra `ansible_host`** trước khi dựa vào kết nối.

### Google Compute Engine

Với VM Compute Engine, chọn `google.cloud.gcp_compute` từ `google.cloud`; plugin chấp nhận cấu hình có tên kết thúc `gcp_compute.yml`/`gcp_compute.yaml` hoặc `gcp.yml`/`gcp.yaml`. Xác định project, zone, nhãn và danh tính Google Cloud dùng để truy vấn. Các thư viện controller và cơ chế xác thực phải theo tài liệu đúng phiên bản plugin.

### VMware vSphere

Với máy ảo do vCenter/ESXi quản lý, chọn `vmware.vmware.vms` từ `vmware.vmware`. Tệp cấu hình của plugin mới chấp nhận hậu tố `vms.yml` hoặc `vmware_vms.yml` (và biến thể `.yaml`). Xác minh quyền API, chứng chỉ TLS, khả năng phát hiện IP và khả năng trùng tên VM giữa datacenter/folder.

**Chú ý di chuyển:** những dự án cũ dùng `community.vmware.vmware_vm_inventory` phải kiểm tra lại tài liệu migration; plugin đó đã bị loại khỏi collection `community.vmware` trong phiên bản mới. Đừng tiếp tục dùng tên cũ trong cấu hình mới chỉ vì gặp trong hướng dẫn cũ.

### OpenStack và CMDB

Với OpenStack, chọn `openstack.cloud.openstack` và quản lý credential theo cơ chế cấu hình clouds của OpenStack, xác định cloud/project cần đọc. Với CMDB như ServiceNow, có thể xem xét `servicenow.servicenow.now` nếu chính CMDB là nguồn thẩm quyền. Đối chiếu dữ liệu CMDB có phản ánh chính xác host hiện còn được quản lý hay không: dữ liệu tài sản cập nhật chậm có thể khiến inventory động vẫn chứa bản ghi hết hiệu lực.

## 6. Quy tắc cấu hình: tên file, collection và nơi chạy plugin

Các inventory plugin có cấu hình YAML thường được tải thông qua plugin `ansible.builtin.auto`, dựa trên khóa `plugin` trong file. Nhưng điều kiện cần là **tên file phải đúng mẫu mà plugin yêu cầu**. Ví dụ:

| File nguồn | Giá trị `plugin:` phù hợp |
| --- | --- |
| `staging.aws_ec2.yml` | `amazon.aws.aws_ec2` |
| `staging.azure_rm.yml` | `azure.azcollection.azure_rm` |
| `inventory.gcp_compute.yml` | `google.cloud.gcp_compute` |
| `prod.vmware_vms.yml` | `vmware.vmware.vms` |
| `openstack.yml` | `openstack.cloud.openstack` |

Một file tên `inventory.yml` chứa `plugin: amazon.aws.aws_ec2` có thể **không được plugin AWS chấp nhận** do không đúng hậu tố `aws_ec2.yml`. Khi đó Ansible có thể thử parser khác và báo không đọc được inventory. Luôn làm theo ràng buộc tên file ghi trong `ansible-doc -t inventory <FQCN>`.

Tệp nguồn inventory **không phải playbook**. Nó mô tả cách lấy host và biến, được đưa vào `-i`:

```bash
ansible-inventory -i staging.aws_ec2.yml --list
ansible-playbook -i staging.aws_ec2.yml site.yml --syntax-check
```

Lệnh `--syntax-check` trên playbook kiểm tra cú pháp, không bảo đảm inventory đã chọn đúng host hay kết nối tới được host. Luôn kiểm tra `ansible-inventory` và mẫu host mục tiêu.

### Collection được tìm thấy ở đâu?

Nếu collection được cài trong thư mục riêng của dự án, hãy bảo đảm Ansible biết đường dẫn của nó qua cấu hình collection paths. Đường dẫn không đồng nhất giữa shell phát triển và runner CI là nguyên nhân phổ biến của lỗi `plugin not found`.

Một cách tổ chức dự án:

```text
ansible-project/
  inventory/
    staging.aws_ec2.yml
  group_vars/
    role_web.yml
  requirements-collections.yml
  requirements-controller.txt
  ansible.cfg
  site.yml
```

Thành phần của `requirements-collections.yml` có thể là:

```yaml
---
collections:
  - name: amazon.aws
```

```bash
ansible-galaxy collection install -r requirements-collections.yml
ansible-galaxy collection list
```

Khi đưa vào CI hoặc môi trường sản xuất, thêm trường `version:` với **phiên bản chính xác đã kiểm thử**, đồng thời cố định các thư viện Python controller tương ứng trong requirements của Python. Chỉ ghi tên collection như ví dụ trên không đủ để tái tạo trọn vẹn môi trường sau một lần phát hành mới.

## 7. Xây dựng nhóm và biến kết nối một cách nhất quán

Một inventory plugin có thể cung cấp hostvars như region, tags, IP, trạng thái, tên VM. Đội vận hành cần đưa dữ liệu đó thành những nhóm dễ dùng trong playbook:

- **Theo môi trường:** `env_staging`, `env_prod`.
- **Theo vai trò:** `role_web`, `role_worker`, `role_database`.
- **Theo vị trí:** region, zone, datacenter.
- **Theo hệ điều hành hoặc connection:** Linux qua SSH, Windows qua WinRM.

Các tính năng như `keyed_groups`, `groups` và `compose` có trong nhiều plugin nguồn; tên trường dữ liệu cần lấy phải đúng theo plugin và phiên bản đang dùng. Với nguồn không hỗ trợ trực tiếp kiểu dựng nhóm mong muốn, bạn có thể cân nhắc plugin `ansible.builtin.constructed` để tạo nhóm **từ những hostvars đã được load**. Nó không truy vấn API thay cho plugin cloud và cần sắp xếp thứ tự parse nguồn inventory đúng.

Ví dụ một playbook cần quản lý nhóm `role_web`:

```yaml
---
- name: Xác minh máy web staging
  hosts: role_web
  gather_facts: false

  tasks:
    - name: Kiểm tra Linux có thể thực thi module qua SSH
      ansible.builtin.ping:
```

Playbook này chỉ chạy được nếu:

1. Plugin nguồn thực sự tạo ra nhóm `role_web`.
2. Nhóm gồm các máy Linux có Python và được phép quản lý.
3. Controller có đường mạng tới `ansible_host` qua SSH/bastion.
4. SSH user/key/host key và chính sách nâng quyền được cấu hình đúng.

Nếu cùng nhóm chứa Windows, hãy tách nhóm hoặc gắn biến kết nối/platform phù hợp; **inventory plugin và connection plugin là hai quyết định độc lập**. Metadata cloud không tự chứng minh loại connection cần sử dụng.

## 8. Vận hành nhiều nguồn và kiểm soát thay đổi

Một hệ thống có thể sử dụng đồng thời AWS, VMware và inventory tĩnh. Ansible chấp nhận nhiều nguồn `-i`:

```bash
ansible-inventory -i inventory/staging.aws_ec2.yml -i inventory/lab.ini --graph
```

Trước khi ghép nguồn, cần thống nhất:

- **Tên host duy nhất:** hai nguồn có cùng tên inventory host có thể dẫn tới kết hợp hostvars/nhóm không như kỳ vọng; nên chọn cách đặt tên có namespace hoặc ID ổn định.
- **Độ ưu tiên và thứ tự:** hostvars từ nhiều nguồn/nhóm có thể ghi đè. Kiểm tra kết quả thực tế bằng `ansible-inventory --host <inventory_hostname>` và đặt nguồn theo thứ tự có chủ đích.
- **Phạm vi môi trường:** tách credentials và nguồn production khỏi staging; lọc có kiểm soát.
- **Khả năng quan sát:** kiểm tra số host, số nhóm, số host không có IP và số host đổi trạng thái; xác minh thay đổi ngoài dự kiến trước khi vận hành.
- **Thời điểm nạp:** inventory thường được đọc lúc bắt đầu một lượt chạy. Instance mới xuất hiện giữa chừng không mặc nhiên được đưa vào những host đã chọn cho play hiện tại; có cơ chế `meta: refresh_inventory` khi cần nạp lại, nhưng không tự mở rộng tập host của play đang chạy.
- **API và caching:** cache giảm số lần gọi API nhưng có thể giữ thông tin cũ; chọn TTL theo độ thường xuyên thay đổi của hạ tầng và khả năng chịu lỗi của quy trình.

Khi plugin hỗ trợ caching, có thể cấu hình cache plugin và thời hạn phù hợp. Tránh suy luận rằng mọi inventory plugin đều có hỗ trợ cache giống nhau; đọc `ansible-doc` cho từng plugin. Không sử dụng cache quá dài với môi trường co giãn nhanh hoặc thao tác có ảnh hưởng lớn mà thiếu bước kiểm chứng hiện trạng.

### Quy trình trước khi chạy thay đổi thật

```text
1. Xác nhận API identity và account/project/subscription
2. ansible-inventory --graph / --list
3. Soát hostnames, ansible_host, nhóm, tags và số lượng host
4. ansible-playbook --syntax-check
5. Kiểm tra kết nối trên một nhóm nhỏ đã được cấp quyền
6. ansible-playbook --check --diff (khi module hỗ trợ)
7. Chạy triển khai có --limit và giám sát kết quả
```

`--check` mô phỏng thay đổi khi module hỗ trợ và `--diff` hiển thị khác biệt khi thích hợp; chúng **không bảo đảm mọi module đều mô phỏng đầy đủ**. Đặc biệt, khi dùng inventory động, thay đổi nguồn dữ liệu giữa lúc kiểm tra và lúc chạy thật có thể làm tập host khác nhau. Với thao tác nhạy cảm, cần quy trình phê duyệt và ghi nhận tập host cụ thể được lựa chọn.

## 9. Bảo mật và độ tin cậy của nguồn inventory

Dynamic inventory thường cần quyền API để đọc metadata hạ tầng; metadata có thể chứa hostname, IP private, tags, account/project và những giá trị nội bộ khác. Vì vậy:

- Dùng identity chuyên biệt với quyền đọc tối thiểu, giới hạn account, subscription, project hoặc resource group; thu hồi khi không còn sử dụng.
- Ưu tiên role/managed identity/workload identity hoặc token ngắn hạn. Không commit mật khẩu, access key hay token trong tệp `*.aws_ec2.yml`, `*.azure_rm.yml` hoặc CI logs.
- Bảo vệ đường kết nối HTTPS/TLS tới API. Với hệ thống tự quản lý như vCenter/CMDB, xác minh chứng chỉ và CA; không bỏ xác minh TLS để chữa lỗi lâu dài.
- Chú ý `ansible-inventory --list` có thể in đầy đủ hostvars, đôi khi chứa metadata nhạy cảm. Chỉ lưu/chia sẻ output ở nơi được phép truy cập.
- Kiểm soát tags/labels do người dùng được quyền chỉnh sửa: chúng có thể ảnh hưởng nhóm host Ansible và do đó ảnh hưởng phạm vi playbook. Hãy kết hợp tag filtering, RBAC và kiểm tra kết quả inventory.
- Đánh giá retry, timeout, quota API và chế độ xử lý khi nguồn trả dữ liệu rỗng. Trong pipeline quan trọng, cần phát hiện trường hợp danh sách máy bỗng ít/nhiều bất thường trước khi chạy tác vụ.

Dùng Ansible Vault hoặc kho bí mật được tổ chức phê duyệt khi có biến nhạy cảm. Vault không tự xử lý quyền API và không thay thế cách cấp quyền tối thiểu cho tài khoản inventory.

## 10. Chẩn đoán lỗi lựa chọn collection và inventory plugin

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `Failed to parse inventory`, `plugin not found` | Chưa cài collection, plugin không tương thích hoặc tên file không đúng mẫu | `ansible-galaxy collection list`, `ansible-doc -t inventory <FQCN>`, kiểm tra hậu tố tên file và log `-vvv` |
| Lỗi `ModuleNotFoundError` cho SDK cloud | Thiếu Python package trong interpreter chạy Ansible | Kiểm tra `ansible --version` và cài phụ thuộc theo tài liệu collection vào đúng Python controller |
| API trả `401/403` | Không có credential, sai account/project hoặc thiếu quyền đọc | Xác thực lại identity, quyền API và phạm vi; không mở rộng quyền vô tội vạ |
| Inventory rỗng | Sai region, filter/tag, thiếu quyền hoặc không có tài nguyên khớp | Kiểm tra vùng, giá trị tag, trạng thái, source identity, log và dữ liệu thật trên nền tảng |
| Có host nhưng `UNREACHABLE` | `ansible_host` là IP không tới được, sai connection, user/key/bastion | Soát hostvars, route, SSH/WinRM và inventory group vars |
| Hai máy bị gộp thành một host | Cấu hình `hostnames` không đủ duy nhất giữa nguồn | Chọn instance ID/định danh ổn định có namespace, kiểm tra trùng trước khi chạy |
| Nhóm `role_web` không xuất hiện | Tag `Role` thiếu/sai chính tả, biến plugin đổi tên, `keyed_groups` sai | Xem `--list` và `--graph`, đối chiếu field thật (ví dụ `ec2_tags.Role`) |
| Chạy chậm, báo rate limit | Truy vấn quá nhiều region/account hoặc API quota thấp | Giới hạn phạm vi, xem cache/timeout/retry và phân lịch truy vấn |
| Kết quả CI khác máy cá nhân | Collection/Python SDK, credentials hoặc config path khác nhau | Pin dependencies, dùng cùng cấu hình inventory, xác minh identity và đường dẫn collection |
| VMware plugin cũ không hoạt động | Plugin cũ đã bị thay thế hoặc removed trong collection mới | Kiểm tra `vmware.vmware.vms` và thực hiện migration theo tài liệu |

### Chẩn đoán theo thứ tự

```bash
# 1. Phiên bản runtime và collection
ansible --version
ansible-galaxy collection list
ansible-doc -t inventory -l

# 2. Đọc hướng dẫn chính plugin đang dùng
ansible-doc -t inventory amazon.aws.aws_ec2

# 3. Xem kết quả inventory mà chưa SSH tới host
ansible-inventory -i staging.aws_ec2.yml --graph -vvv
ansible-inventory -i staging.aws_ec2.yml --list
```

Nếu inventory đã tải đúng host mà playbook vẫn kết nối thất bại, chuyển sang kiểm tra **connection plugin và quyền quản lý máy đích**. Không nên đổi inventory plugin chỉ vì SSH timeout khi dữ liệu host/IP đã đúng.

## 11. Bài thực hành: bảo vệ một quyết định chọn inventory

Hãy chọn một trong ba tình huống:

| Tình huống | Gợi ý collection/plugin | Câu hỏi kiểm chứng chính |
| --- | --- | --- |
| EC2 tự tăng giảm, chỉ thao tác VM staging có tag `Role=web` | `amazon.aws.aws_ec2` | Filters có loại trừ production? Group role tạo đúng? |
| VM ứng dụng nằm trong resource group riêng của Azure | `azure.azcollection.azure_rm` | Scope subscription/resource group và loại IP có đúng? |
| VM nội bộ do vCenter quản lý | `vmware.vmware.vms` | Danh tính VM duy nhất? Controller có quyền API và kết nối tới IP quản trị? |

Thực hiện:

1. Ghi tên **hệ thống nguồn có thẩm quyền**, FQCN plugin và collection; giải thích vì sao nó đúng hơn một nguồn inventory tĩnh.
2. Kiểm tra yêu cầu Python, Ansible, SDK, quyền API và quy tắc tên file bằng `ansible-doc`; chọn phương án xác thực không lộ bí mật.
3. Tạo file nguồn YAML ở môi trường thử nghiệm đã được cấp quyền; giới hạn phạm vi bằng account/project, region/resource group và filter.
4. Chạy `ansible-inventory --graph`, `--list` và kiểm tra các giá trị `ansible_host`, nhóm, số lượng máy.
5. Giải thích cách controller kết nối tới host sau khi tải inventory và đề xuất cách kiểm tra thay đổi trước khi triển khai.
6. Đề xuất cách cố định version collection, SDK và chiến lược cache/quan sát khi đưa vào CI.

**Tiêu chí hoàn thành:** bạn chọn được plugin phù hợp với nguồn dữ liệu thực tế, hiểu rõ yêu cầu cài đặt và quyền truy cập, nhận diện host/group được sinh ra và có bằng chứng rằng inventory chỉ bao gồm các đối tượng dự kiến trước khi chạy playbook quản lý cấu hình.

## Tài liệu tham khảo

- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): kiến trúc inventory plugin và script.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): cú pháp file YAML, `keyed_groups`, `compose`, cache và trình tự tải nhiều nguồn.
- [Ansible — AWS EC2 inventory](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html): quy tắc tên file, tùy chọn cấu hình và yêu cầu nguồn AWS.
- [Ansible — Azure Resource Manager inventory](https://docs.ansible.com/projects/ansible/latest/collections/azure/azcollection/azure_rm_inventory.html): xác thực, lọc resource groups, cấu trúc hostvars.
- [Ansible — Google Compute inventory](https://docs.ansible.com/projects/ansible/latest/collections/google/cloud/gcp_compute_inventory.html): yêu cầu và tên file nguồn GCP.
- [Ansible — VMware VM inventory](https://docs.ansible.com/projects/ansible/latest/collections/vmware/vmware/vms_inventory.html): plugin VMware được hỗ trợ và ghi chú migration.
- [Ansible — OpenStack inventory](https://docs.ansible.com/projects/ansible/latest/collections/openstack/cloud/openstack_inventory.html): lấy hosts từ OpenStack.
