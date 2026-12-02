# Tạo tài nguyên, chờ sẵn sàng và cập nhật inventory khi cần với Ansible

## 1. Bài toán cloud và container: tạo được chưa có nghĩa dùng được

Khi quản lý hạ tầng bằng Ansible, một workflow thường cần **tạo tài nguyên** trên cloud hoặc nền tảng container, **chờ tài nguyên sẵn sàng** rồi mới **cấu hình hoặc triển khai ứng dụng**. Chẳng hạn, API cloud trả về một instance ID nhưng hệ điều hành vẫn đang khởi động; Docker daemon xác nhận container đã chạy nhưng HTTP server chưa nhận kết nối; Kubernetes chấp nhận một Deployment mới nhưng Pod chưa đạt điều kiện Ready.

Nếu nối các bước không có kiểm tra, playbook có thể thất bại ngẫu nhiên: task SSH chạy khi port 22 chưa mở, lệnh cài gói bắt đầu khi cloud-init còn giữ khóa apt, hoặc health check chạy trước khi ứng dụng thực sự trả về kết quả mong đợi.

Trong chương **Cloud và container** của lộ trình Ansible, bài học này giúp bạn:

- Chia một quy trình thành **provision → wait → discover/target → configure → verify**.
- Phân biệt trạng thái tài nguyên của cloud provider, cổng mạng, kết nối Ansible và trạng thái ứng dụng.
- Dùng `ansible.builtin.add_host`, inventory động và `ansible.builtin.meta: refresh_inventory` đúng tình huống.
- Tổ chức **hai play** khi tạo host mới và cấu hình host đó trong cùng một lần chạy.
- Xây dựng ví dụ AWS EC2, Docker và Kubernetes với điều kiện sẵn sàng phù hợp.
- Giảm rủi ro qua IAM, Vault, inventory scope, check mode, idempotency và kiểm tra sau triển khai.

Các ví dụ đặt trọng tâm vào cách tổ chức playbook và có thể cần collection/credentials riêng. Chỉ triển khai tài nguyên thực trên môi trường được phép vì cloud có thể phát sinh chi phí.

## 2. Bốn cấp độ sẵn sàng không được đánh đồng

Một workflow tạo tài nguyên cần trả lời **chính xác điều kiện nào đã đạt**:

| Cấp độ | Ý nghĩa | Công cụ kiểm chứng | Chưa bảo đảm điều gì? |
| --- | --- | --- | --- |
| **API accepted / resource exists** | Cloud/Kubernetes/Docker tiếp nhận yêu cầu tạo tài nguyên. | Kết quả từ module provision, trạng thái đối tượng. | Hệ điều hành, mạng và ứng dụng chưa chắc sẵn sàng. |
| **Network ready** | Controller nhìn thấy địa chỉ và cổng kết nối mở. | `ansible.builtin.wait_for` trên controller, port 22/5986 hoặc HTTP. | Port mở chưa bảo đảm đăng nhập được hoặc thực thi module. |
| **Ansible connection ready** | Ansible đăng nhập qua connection plugin và chạy module kiểm tra được. | `ansible.builtin.wait_for_connection`, sau đó `setup`. | Ứng dụng hoặc thành phần phụ thuộc chưa chắc hoạt động. |
| **Application ready** | Endpoint, health status hoặc điều kiện nghiệp vụ được thỏa mãn. | `ansible.builtin.uri`, Docker healthcheck, Kubernetes Ready/Available. | Một endpoint thành công chưa xác nhận toàn bộ trải nghiệm người dùng. |

Ví dụ EC2:

1. `amazon.aws.ec2_instance` tạo được VM và trả IP.
2. Trạng thái VM là `running`, thậm chí status checks của EC2 đạt.
3. Controller có thể kết nối SSH, Ansible chạy `ping`.
4. Nginx đã khởi động, HTTP health endpoint trả mã 200.

**Bước 1 và 2 không thay thế bước 3, 4.** Với container, đôi khi không có bước SSH/Ansible trên từng container: ta quản lý container qua Docker API và chờ ứng dụng bằng HTTP probe.

```mermaid
flowchart TD
    A["Xác định desired state và quyền truy cập"] --> B["Tạo / cập nhật resource bằng module"]
    B --> C{"Provider báo resource đã tồn tại?"}
    C -->|Không| E["Dừng, xử lý lỗi provider"]
    C -->|Có| D{"Cần quản lý host qua Ansible?"}
    D -->|Có| F["Đăng ký host / refresh inventory"]
    F --> G["Đợi network + wait_for_connection"]
    G --> H["Cấu hình role / playbook"]
    D -->|Không| I["Đợi container/Deployment và endpoint"]
    H --> J["Kiểm tra sức khỏe ứng dụng"]
    I --> J
    J --> K{"Readiness đạt?"}
    K -->|Có| L["Ghi nhận kết quả / bàn giao"]
    K -->|Không| M["Dừng rollout / điều tra"]
```

Thay một lệnh `sleep 60` cố định bằng điều kiện thật giúp workflow không chờ quá lâu khi host lên nhanh, và không chạy quá sớm khi host lên chậm.

## 3. Inventory tĩnh, inventory động và inventory trong bộ nhớ

Ansible cần một tập host đích trước khi thực hiện các task của từng play. Tuy nhiên host có thể xuất hiện **sau** khi playbook tạo instance. Có ba cách quản lý:

| Phương án | Cơ chế | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Inventory tĩnh | INI/YAML mô tả host đã biết. | Dễ kiểm soát và review với số lượng nhỏ. | Phải cập nhật khi địa chỉ, instance hoặc số lượng host thay đổi. |
| **`add_host`** | Thêm host và biến vào **inventory trong bộ nhớ** của lần chạy hiện tại. | Hợp lý khi module vừa trả IP/ID và muốn quản lý ngay trong play sau. | Không tự ghi vào inventory bền vững; host mới không trở thành mục tiêu của play hiện tại. |
| **Dynamic inventory plugin** | Đọc trạng thái từ cloud/API dựa trên tag, region và bộ lọc. | Phù hợp với fleet thay đổi liên tục; cloud là nguồn phát hiện host. | Cần quyền API, bộ lọc chính xác, xử lý caching và nhất quán dữ liệu. |
| **`meta: refresh_inventory`** | Nạp lại những inventory source đã cấu hình, chạy lại plugin/script inventory khi thích hợp. | Cho phép phát hiện host mới sau khi provision. | Không thay danh sách host của play đang chạy; cache ngoài Ansible có thể vẫn cũ. |

**Phân biệt:** `add_host` chủ động thêm host từ dữ liệu một task trả về. `refresh_inventory` yêu cầu Ansible **đọc lại nguồn inventory** (ví dụ plugin `amazon.aws.aws_ec2`) để nguồn đó tự phát hiện host. Hai cơ chế không đồng nghĩa, dù có thể dùng trong cùng dự án.

Lưu ý quan trọng theo tài liệu `meta` hiện hành: `refresh_inventory` giữ lại host thêm bằng `add_host` và nhóm tạo bằng `group_by` trong bộ nhớ. Nhưng **cả hai cơ chế đều không thêm host vào danh sách mà play hiện tại đang lặp qua**. Để chạy task trên host mới theo cách thông thường, hãy chuyển sang **play kế tiếp** hoặc dùng `delegate_to` một cách có chủ đích.

## 4. Cấu trúc project và các bước chuẩn bị

Một dự án quản lý môi trường cloud/container có thể tổ chức:

```text
ansible-cloud-lab/
├── ansible.cfg
├── inventories/
│   ├── lab.ini
│   └── lab.aws_ec2.yml
├── playbooks/
│   ├── 01-local-inventory-demo.yml
│   ├── 02-ec2-create-and-configure.yml
│   ├── 03-ec2-refresh.yml
│   ├── 04-docker-web.yml
│   └── 05-k8s-deployment.yml
└── roles/
    └── app_baseline/
        └── tasks/main.yml
```

Các đường dẫn trên là cấu trúc học tập, không phải file đã tồn tại sẵn. Khi thử AWS, Docker hoặc Kubernetes, cần thêm quyền và môi trường cụ thể; ví dụ local trong phần 5 không phát sinh cloud resource.

Trên **controller**:

```bash
ansible --version
ansible-galaxy collection list amazon.aws
ansible-galaxy collection list community.docker
ansible-galaxy collection list kubernetes.core

# Chỉ cài các collection thực sự dùng, trong môi trường Ansible phù hợp.
ansible-galaxy collection install amazon.aws
ansible-galaxy collection install community.docker
ansible-galaxy collection install kubernetes.core
```

Các collection trên không thuộc `ansible-core`. Bên cạnh collection cần cài SDK theo **Requirements** của phiên bản tương ứng, chẳng hạn AWS dùng `boto3`/`botocore`, Kubernetes dùng Kubernetes Python client và Docker cần API/socket của daemon có thể truy cập. Khi cài thư viện, dùng đúng Python environment thực thi các module (thường là controller với `hosts: localhost` hoặc `delegate_to: localhost`).

Với cloud, hãy dùng IAM role/temporary credential hoặc profile được phép, không ghi access key vào playbook. Với Kubernetes, `kubeconfig` và quyền RBAC của danh tính thực thi phải phù hợp; với Docker, quyền dùng Docker socket tương đương quyền quản trị mạnh trên host có daemon, nên phải hạn chế.

## 5. Lab không cần cloud: thêm host và đi qua hai play

Ví dụ này **không tạo VM thật**. Nó mô phỏng một host mới được khám phá bằng alias `local-demo-node`, trỏ về controller qua `ansible_connection: local`. Mục tiêu là kiểm chứng chính xác thứ tự **thêm host → play kế tiếp → kết nối → task** mà không dùng tài khoản cloud.

Tạo `playbooks/01-local-inventory-demo.yml`:

```yaml
---
- name: Play 1 - Đăng ký host mới trong inventory bộ nhớ
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Thêm host demo vào nhóm vừa tạo
      ansible.builtin.add_host:
        name: local-demo-node
        groups: just_created
        ansible_host: 127.0.0.1
        ansible_connection: local
        ansible_python_interpreter: "{{ ansible_playbook_python }}"

    - name: Kiểm tra host đã có trong inventory tạm
      ansible.builtin.assert:
        that:
          - "'local-demo-node' in groups['just_created']"

- name: Play 2 - Thực thi trên host vừa thêm
  hosts: just_created
  gather_facts: false

  tasks:
    - name: Đợi Ansible kết nối hoạt động
      ansible.builtin.wait_for_connection:
        timeout: 30
        sleep: 2

    - name: Hiển thị host đích
      ansible.builtin.debug:
        msg: "Đã cấu hình được {{ inventory_hostname }}"
```

Từ thư mục `ansible-cloud-lab`:

```bash
ansible-playbook -i localhost, playbooks/01-local-inventory-demo.yml
```

Dấu phẩy sau `localhost,` quan trọng: đây là **host-list inventory**, không phải tên file. Khi Play 1 chạy, Ansible thêm alias vào bộ nhớ. Sau đó Play 2 mới có thể chọn nhóm `just_created`. Ở lần chạy độc lập tiếp theo, host này sẽ được tạo lại nhờ Play 1; `add_host` không ghi lại một file inventory tĩnh.

**Lưu ý về `--limit`:** nếu chỉ cho phép `localhost` bằng `--limit localhost`, host `local-demo-node` không thuộc phạm vi giới hạn nên Play 2 sẽ bị bỏ qua. Host thêm trong bộ nhớ **không vượt được** giới hạn `--limit` đã đặt khi chạy lệnh. Đừng sử dụng `--limit` theo thói quen khi workflow cần tạo thêm mục tiêu động.

## 6. Ví dụ AWS EC2: tạo instance rồi cấu hình bằng Ansible

Ví dụ thực tế minh họa một instance Ubuntu trong subnet riêng. Nó giả định:

- VPC, subnet, security group, EC2 key pair và AMI đã được đội hạ tầng chuẩn bị; AMI có Python 3 cho Ansible.
- Controller có IAM quyền cần thiết để quản lý EC2 và có **đường mạng tới private IP** của instance (ví dụ chạy trong VPC hoặc qua VPN/bastion đã cấu hình).
- Security group chỉ cho phép SSH từ nguồn quản trị được phê duyệt, không mở `0.0.0.0/0` cho quản trị chỉ để thử bài.
- Có các biến đầu vào `aws_ami_id`, `aws_subnet_id`, `aws_security_group_id`, `aws_key_name`, `aws_ssh_private_key_path`, `aws_instance_type`. Giá trị phải phù hợp vùng và tài khoản AWS thật; không sử dụng các ID giả dưới đây để provision.

`playbooks/02-ec2-create-and-configure.yml`:

```yaml
---
- name: Play 1 - Tạo EC2 và đưa host mới vào inventory tạm
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    aws_region: ap-southeast-1
    aws_vm_name: ansible-learning-web

  tasks:
    - name: Kiểm tra đầu vào trước khi gọi AWS API
      ansible.builtin.assert:
        that:
          - aws_ami_id | default('') | length > 0
          - aws_subnet_id | default('') | length > 0
          - aws_security_group_id | default('') | length > 0
          - aws_key_name | default('') | length > 0
          - aws_ssh_private_key_path | default('') | length > 0
          - aws_instance_type | default('') | length > 0
        fail_msg: "Cần cung cấp đủ AMI, subnet, SG, key pair và instance type."

    - name: Đảm bảo instance trong lab đang chạy
      amazon.aws.ec2_instance:
        name: "{{ aws_vm_name }}"
        region: "{{ aws_region }}"
        image_id: "{{ aws_ami_id }}"
        instance_type: "{{ aws_instance_type }}"
        vpc_subnet_id: "{{ aws_subnet_id }}"
        security_group: "{{ aws_security_group_id }}"
        key_name: "{{ aws_key_name }}"
        state: started
        wait: true
        tags:
          ManagedBy: ansible
          Environment: lab
      register: created_ec2

    - name: Bảo đảm tìm được đúng một instance với private IP
      ansible.builtin.assert:
        that:
          - created_ec2.instances | default([]) | length == 1
          - created_ec2.instances[0].private_ip_address | default('') | length > 0
        fail_msg: "Không tìm được đúng một EC2 instance có private IP."

    - name: Đăng ký host mới để Play 2 có thể kết nối
      ansible.builtin.add_host:
        name: "{{ created_ec2.instances[0].instance_id }}"
        groups: newly_provisioned
        ansible_host: "{{ created_ec2.instances[0].private_ip_address }}"
        ansible_connection: ssh
        ansible_user: ubuntu
        ansible_ssh_private_key_file: "{{ aws_ssh_private_key_path }}"
        ansible_python_interpreter: /usr/bin/python3

- name: Play 2 - Đợi hệ điều hành và áp dụng baseline
  hosts: newly_provisioned
  gather_facts: false

  tasks:
    - name: Chờ SSH và module Ansible thực sự hoạt động
      ansible.builtin.wait_for_connection:
        timeout: 600
        sleep: 10
        connect_timeout: 10

    - name: Thu thập fact sau khi kết nối đã sẵn sàng
      ansible.builtin.setup:

    - name: Kiểm tra bản phân phối của ảnh máy
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
        fail_msg: "Ví dụ lab chỉ dự kiến AMI Ubuntu."

    - name: Đảm bảo gói ca-certificates được cài
      become: true
      ansible.builtin.apt:
        name: ca-certificates
        state: present
```

**Điểm cần đọc kỹ:**

- `amazon.aws.ec2_instance` chạy trong play `localhost`, gọi AWS API từ controller. `state: started` với `wait: true` chờ EC2 vào trạng thái khởi động và các status check theo cách module hỗ trợ; nó **không kiểm tra SSH hoặc readiness ứng dụng**.
- Kết quả `created_ec2.instances` chứa dữ liệu instance. Mẫu yêu cầu chỉ **một** instance để không vô ý cấu hình nhầm máy. Trong thực tế, tiêu chí tìm/định danh phải được thiết kế idempotent, tránh tạo thêm VM trùng khi tag, AMI hoặc filter thay đổi.
- `add_host` thêm ID làm tên host nội bộ, và private IP làm `ansible_host` để tránh đổi danh tính khi IP thay đổi. Nó tồn tại **chỉ trong lần chạy playbook**.
- `wait_for_connection` trong Play 2 dùng connection plugin và kiểm tra module Ansible end-to-end. Nếu AMI chưa có Python, cần bootstrap trước bằng `raw` hoặc chọn image được chuẩn hóa phù hợp.
- Lệnh ví dụ có thể tạo resource và phát sinh chi phí. Không chạy nguyên trạng trong production; IAM, network, AMI và owner phải được phê duyệt.

Với cloud-init, còn một điều kiện khác: SSH có thể sẵn sàng khi các bước khởi tạo package/user của image chưa hoàn tất. Nếu ứng dụng phụ thuộc cloud-init, bổ sung bước đợi phù hợp, ví dụ dùng `cloud-init status --wait` qua `command` có kiểm soát trước task `apt`. Không mặc định mọi image có công cụ cloud-init hoặc cùng cơ chế bootstrap.

## 7. Chờ đúng tầng: wait_for, wait_for_connection và health check

Ba lệnh chờ thông dụng có ý nghĩa khác nhau:

| Công cụ | Điều kiện quan sát | Nơi chạy | Khi nào dùng |
| --- | --- | --- | --- |
| `ansible.builtin.wait_for` | Cổng TCP, file hoặc pattern log tùy tham số. | Trên host chạy module; có thể `delegate_to: localhost`. | Đợi SSH/WinRM port hoặc dịch vụ mở cổng. |
| `ansible.builtin.wait_for_connection` | Ansible thực sự kết nối và chạy module kiểm tra tương ứng. | Action plugin theo connection của host đích. | Đợi host mới đủ điều kiện chạy role/playbook. |
| `ansible.builtin.uri` + `until` | HTTP status/body/header đúng kỳ vọng. | Host thực hiện task, hoặc controller khi delegate. | Đợi readiness ứng dụng/API ở endpoint. |

Ví dụ chờ SSH port **trước khi** Ansible kết nối vào host mới, khi controller định tuyến tới private IP:

```yaml
- name: Đợi TCP 22 có thể kết nối từ controller
  ansible.builtin.wait_for:
    host: "{{ created_ec2.instances[0].private_ip_address }}"
    port: 22
    state: started
    delay: 10
    timeout: 300
  delegate_to: localhost
```

Task này nên nằm trong **Play 1** trên localhost, hoặc một play đã có host hợp lệ để delegate. Đừng đặt `wait_for` bình thường trong task của host mới chưa thể SSH được, vì Ansible sẽ cố kết nối tới host đó trước khi chạy module. `wait_for_connection` giải quyết chính tình huống chưa thiết lập được phiên Ansible.

Sau khi đã kết nối và dịch vụ web được cấu hình:

```yaml
- name: Chờ endpoint trả kết quả khỏe mạnh
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    return_content: false
  register: health_result
  retries: 20
  delay: 5
  until: health_result.status | default(0) == 200
```

Ví dụ giả định endpoint `/health` thật sự tồn tại **trên host chạy task**; nếu kiểm tra từ controller hoặc load balancer, thêm `delegate_to: localhost` và dùng địa chỉ reachable tương ứng. Một số ứng dụng cần kết nối DB, cache hoặc migration hoàn tất mới nên trả HTTP 200; kiểm tra TCP 8080 mở là chưa đủ.

**Tránh `ignore_errors: true` hoặc `failed_when: false` cho mọi bước đợi.** Nếu quá thời gian dự kiến, workflow nên thất bại rõ ràng và dừng bước cấu hình/rollout tiếp theo để điều tra, thay vì biến một lỗi readiness thành “thành công giả”.

## 8. Dynamic inventory AWS EC2: để cloud trở thành nguồn phát hiện host

Với số lượng máy thay đổi liên tục, lưu tên từng EC2 trong `hosts.ini` dễ tạo drift. Collection `amazon.aws` cung cấp inventory plugin `amazon.aws.aws_ec2`: plugin đọc instance theo region và filter, sau đó tạo host, nhóm và host variables theo thông tin cloud.

Tạo file **đúng quy tắc tên** `inventories/lab.aws_ec2.yml` (đuôi phải là `aws_ec2.yml` hoặc `aws_ec2.yaml`):

```yaml
---
plugin: amazon.aws.aws_ec2

regions:
  - ap-southeast-1

filters:
  "tag:ManagedBy": ansible
  "tag:Environment": lab
  instance-state-name: running

hostnames:
  - instance-id

compose:
  ansible_host: private_ip_address
  ansible_user: "'ubuntu'"
  ansible_connection: "'ssh'"

keyed_groups:
  - key: ec2_tags.Environment
    prefix: env

cache: false
```

Ý nghĩa những phần cần lưu ý:

- `filters` giới hạn các instance **đúng môi trường lab** với tag `ManagedBy=ansible` và `Environment=lab`, trạng thái `running`. Không chỉ lọc `running` trên toàn region, vì có thể vô tình chọn hệ thống của nhóm khác.
- `hostnames: instance-id` tạo tên host theo instance ID ổn định hơn địa chỉ IP; `compose.ansible_host` cho Ansible biết IP để kết nối. Điều kiện: controller có đường mạng tới **private IP**.
- `keyed_groups` tạo nhóm dựa trên tag môi trường. Với tag `Environment=lab`, nhóm dự kiến là `env_lab`.
- `ec2_tags` là biến chứa EC2 tags trong các phiên bản collection mới. Cấu hình mới nên dùng `ec2_tags`, tránh phụ thuộc biến host `tags` đã được đánh dấu deprecated trong collection hiện hành.
- `cache: false` yêu cầu plugin không dùng cache dữ liệu nguồn; hữu ích khi muốn phát hiện resource mới trong bài lab. Khi sử dụng cache trên production, cần thiết kế TTL và cách làm mới, không giả định `refresh_inventory` có thể vô hiệu hóa mọi tầng cache bên ngoài.

Kiểm tra khả năng đọc inventory **trước khi chạy bất kỳ playbook nào**:

```bash
ansible-inventory -i inventories/lab.aws_ec2.yml --graph

# Kiểm tra hostvars khi cần điều tra (không chia sẻ output tùy tiện).
ansible-inventory -i inventories/lab.aws_ec2.yml --list
```

Controller cần quyền AWS `DescribeInstances` và các quyền mô tả liên quan theo plugin. IAM profile phải thuộc đúng tài khoản/region được phép; không đưa access key vào file inventory. Dùng `--graph` để kiểm tra nhóm `env_lab` trước khi thiết kế playbook gắn với nhóm này.

> **Phạm vi hỗ trợ là theo phiên bản:** các trường như `ec2_tags`, `keyed_groups` và bộ lọc phụ thuộc bản collection `amazon.aws` đang cài. Dùng `ansible-doc -t inventory amazon.aws.aws_ec2` để đối chiếu trường và giá trị thay vì sao chép cấu hình từ môi trường cũ.

## 9. Khi nào dùng refresh_inventory sau khi tạo instance?

Thông thường, Ansible tải inventory lúc bắt đầu chạy. Khi một task trong Play 1 vừa tạo EC2 mới, dữ liệu ban đầu chưa chắc có host mới. Lệnh:

```yaml
- name: Làm mới các nguồn inventory để phát hiện EC2 mới
  ansible.builtin.meta: refresh_inventory
```

yêu cầu Ansible nạp lại nguồn inventory. Với `amazon.aws.aws_ec2`, nó kích hoạt quá trình đọc EC2 inventory lại theo cấu hình đang dùng. **Không có host mới nào được thêm vào chính Play 1 đang chạy**. Vì vậy vẫn cần Play 2 chọn nhóm nhận host sau khi refresh.

Ví dụ phiên bản dùng inventory plugin thay cho `add_host`:

```yaml
---
- name: Play 1 - Tạo resource và yêu cầu nạp lại inventory
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    aws_region: ap-southeast-1

  tasks:
    - name: Kiểm tra các biến AWS đầu vào
      ansible.builtin.assert:
        that:
          - aws_ami_id | default('') | length > 0
          - aws_subnet_id | default('') | length > 0
          - aws_security_group_id | default('') | length > 0
          - aws_instance_type | default('') | length > 0
          - aws_key_name | default('') | length > 0

    - name: Đảm bảo EC2 lab đã được khởi động
      amazon.aws.ec2_instance:
        name: ansible-learning-web
        region: "{{ aws_region }}"
        image_id: "{{ aws_ami_id }}"
        instance_type: "{{ aws_instance_type }}"
        vpc_subnet_id: "{{ aws_subnet_id }}"
        security_group: "{{ aws_security_group_id }}"
        key_name: "{{ aws_key_name }}"
        state: started
        wait: true
        tags:
          ManagedBy: ansible
          Environment: lab

    - name: Tải lại inventory để cập nhật host và nhóm
      ansible.builtin.meta: refresh_inventory

- name: Play 2 - Cấu hình nhóm EC2 phát hiện qua cloud tags
  hosts: env_lab
  gather_facts: false

  tasks:
    - name: Đợi kết nối Ansible hoạt động trên từng host
      ansible.builtin.wait_for_connection:
        timeout: 600
        sleep: 10

    - name: Đọc hệ điều hành sau khi host sẵn sàng
      ansible.builtin.setup:
```

Cách chạy mẫu yêu cầu file inventory động từ phần 8 và thông tin kết nối (đặc biệt SSH private key path) đã được cấu hình an toàn:

```bash
ansible-playbook -i inventories/lab.aws_ec2.yml \
  playbooks/03-ec2-refresh.yml
```

Các biến `aws_ami_id`, `aws_subnet_id`, `aws_security_group_id`, `aws_instance_type`, `aws_key_name` phải được cung cấp qua nguồn biến được quản lý. Một file biến được Git review có thể chứa ID tài nguyên **không bí mật**; secret cấp qua IAM role/secret store. Bản inventory `compose.ansible_user` đang giả định AMI Ubuntu. Nếu không có SSH key tương ứng, Play 2 sẽ không kết nối được dù host đã được tìm thấy.

Hai giới hạn thực tế:

1. **Cloud có độ trễ nhất quán dữ liệu:** EC2 có thể đã tồn tại nhưng API inventory chưa nhìn thấy tag/trạng thái mong đợi ngay lập tức. `refresh_inventory` là một lần tải lại, không phải cơ chế retry vô hạn; nên đặt retry ở bước quan sát cloud hoặc dùng `add_host` với IP vừa trả về nếu cần cấu hình ngay.
2. **Inventory cache:** khi inventory script/plugin hoặc proxy có cache, dữ liệu có thể vẫn cũ. Kiểm tra `cache`, cache plugin, TTL và kết quả `ansible-inventory`. Không giả định `refresh_inventory` tự xóa mọi cache của hệ thống ngoài Ansible.

Chỉ nên chọn mô hình này khi inventory plugin đã là nguồn host chính thức. Nếu bạn vừa tạo **một** instance và đã có IP trả về, `add_host` thường đơn giản hơn cho vòng chạy hiện tại.

## 10. Chọn đúng cơ chế: add_host, refresh_inventory hay delegate_to?

| Yêu cầu cụ thể | Hướng xử lý phù hợp | Vì sao? |
| --- | --- | --- |
| Vừa tạo một VM, đã có địa chỉ và cần chạy role ngay | `add_host` vào nhóm tạm rồi chuyển Play 2. | Không phụ thuộc việc plugin inventory cập nhật tức thì. |
| Mỗi lần chạy phát hiện tất cả instance từ tag/cloud API | Dynamic inventory plugin. | Ít phải duy trì file host tĩnh, thuận tiện cho fleet đàn hồi. |
| Play đang tạo nhiều VM, muốn cloud API trả lại danh sách mới | `meta: refresh_inventory` rồi dùng Play 2. | Nạp lại inventory source đã cấu hình. |
| Cần kiểm tra một endpoint bên ngoài từ controller nhưng không cần quản lý host | `delegate_to: localhost` với `uri`/`wait_for`. | Không cần thêm endpoint vào inventory host. |
| Docker container chỉ phục vụ HTTP trên cùng host | Quản lý qua Docker daemon và probe HTTP. | Không cần SSH vào từng container; không cần `add_host`. |
| Kubernetes Deployment/Pod được quản lý bằng API | Dùng `kubernetes.core.k8s` và readiness của cluster. | Pod không cần được biến thành Ansible host chỉ để khai báo resource. |
| Cần quản lý container như một host có connection plugin riêng | Thiết kế inventory/connection của container cụ thể. | Chỉ phù hợp khi container có môi trường thực thi module và plugin hỗ trợ. |

**Phạm vi play và `--limit`:** `add_host` không vượt được `--limit`; kể cả nhóm động đã được refresh, play hiện tại vẫn giữ danh sách host của nó. Trong workflow tạo host rồi cấu hình host, hãy giới hạn **nguồn tài nguyên** bằng filter/tag và kiểm tra play targeting. Tránh chỉ truyền `--limit localhost` rồi kỳ vọng Play 2 xử lý instance mới.

**Không viết lại file inventory tĩnh trong mỗi lần tạo resource** nếu hệ thống đã có dynamic inventory. Việc ghi file tĩnh từ kết quả API dễ gây race condition giữa các pipeline, dẫn đến host cũ và IP không còn đúng. Khi cần quản lý tồn tại bền vững hoặc quyền ownership, hãy cập nhật nguồn thông tin chính thức (tag, CMDB, inventory plugin), không coi `add_host` là database.

## 11. Docker: tạo container và chờ HTTP sẵn sàng

Docker minh họa rõ sự khác biệt giữa **container running** và **application ready**. Collection `community.docker` hỗ trợ `community.docker.docker_container` để khai báo trạng thái container. Ví dụ này chạy trên controller **có Docker daemon hợp lệ tại localhost** (Docker Desktop/Engine hoặc môi trường CI được phê duyệt) và Docker socket truy cập được. Nó có thể pull image và sử dụng một cổng local, vì vậy cần tránh xung đột cổng hiện có.

Tạo `playbooks/04-docker-web.yml`:

```yaml
---
- name: Chạy website HTTP trong container Docker cho bài lab
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Đảm bảo container Nginx đang chạy
      community.docker.docker_container:
        name: ansible-learning-web
        image: nginx:stable-alpine
        state: started
        ports:
          - "127.0.0.1:18080:80"

    - name: Đợi cổng HTTP lắng nghe trên host Docker
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: 18080
        delay: 2
        timeout: 120

    - name: Đợi Nginx trả mã HTTP 200
      ansible.builtin.uri:
        url: http://127.0.0.1:18080/
        status_code: 200
        return_content: false
      register: nginx_response
      retries: 12
      delay: 5
      until: nginx_response.status | default(0) == 200
```

`docker_container` với `state: started` chỉ đảm bảo container tồn tại và đã được khởi động theo Docker daemon. Task `wait_for` kiểm tra port 18080 trên **máy chạy task**; `uri` kiểm tra HTTP endpoint thật. Nếu Nginx lỗi cấu hình và container thoát ngay, bước probe thất bại thay vì Ansible báo thành công giả.

Chạy trên lab có Docker:

```bash
ansible-playbook -i localhost, playbooks/04-docker-web.yml

# Kiểm tra thủ công nếu có Docker CLI trên controller.
docker ps --filter name=ansible-learning-web
curl -I http://127.0.0.1:18080/
```

Nếu Docker daemon chạy trên **máy khác**, bạn cần thiết lập Docker API/TLS hoặc quản lý host daemon qua Ansible đúng phạm vi, rồi sửa địa chỉ trong probe tương ứng. Không thể dùng `localhost:18080` trên controller để kiểm tra cổng của remote Docker host trừ khi đã cấu hình tunneling/port forwarding phù hợp.

**Healthcheck của Docker:** nếu image khai báo `HEALTHCHECK`, một số phiên bản `community.docker.docker_container` hỗ trợ `state: healthy` và `healthy_wait_timeout` để đợi Docker báo `healthy`. Image không có healthcheck thì không nên dựa vào trạng thái này; có thể khai báo healthcheck đúng hoặc probe ứng dụng bằng `uri` như ví dụ.

**Tính tái lập của image:** tag `stable-alpine` phù hợp minh họa nhưng có thể trỏ tới image mới theo thời gian; production nên pin phiên bản/digest được duyệt. Một thay đổi cấu hình container có thể buộc Docker tái tạo container, gây mất dữ liệu nếu dữ liệu không nằm trên volume bền vững. Luôn xác định rõ volume, port, restart policy và quy trình rollout trước khi áp dụng cho dịch vụ thật.

**Không có bước thêm container vào inventory ở ví dụ này.** Ta quản lý container bằng API, không SSH vào nó. Đưa mỗi container vào inventory Ansible chỉ hợp lý khi thật sự cần chạy task **bên trong** và có connection plugin/phụ thuộc tương thích.

## 12. Kubernetes: dùng readiness của tài nguyên thay vì chờ SSH vào Pod

Trong Kubernetes, workflow chuẩn thường dùng **Kubernetes API** để khai báo Deployment, Service, ConfigMap, v.v. Ansible không cần tạo một inventory host cho từng Pod có vòng đời ngắn. Collection `kubernetes.core` có module `kubernetes.core.k8s`, hỗ trợ `wait: true` cho những loại resource nhất định (ví dụ Deployment, DaemonSet, Pod khi `state: present`).

Ví dụ giả định đã có cluster/kubeconfig, namespace `lab` được tạo trước, quyền RBAC cho phép tạo/cập nhật Deployment trong namespace đó và cluster có thể pull image:

`playbooks/05-k8s-deployment.yml`:

```yaml
---
- name: Tạo Deployment và đợi controller Kubernetes báo khả dụng
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Đảm bảo Deployment Nginx tồn tại và đạt điều kiện chờ
      kubernetes.core.k8s:
        state: present
        namespace: lab
        definition:
          apiVersion: apps/v1
          kind: Deployment
          metadata:
            name: ansible-learning-web
          spec:
            replicas: 1
            selector:
              matchLabels:
                app: ansible-learning-web
            template:
              metadata:
                labels:
                  app: ansible-learning-web
              spec:
                containers:
                  - name: nginx
                    image: nginx:stable-alpine
                    ports:
                      - containerPort: 80
        wait: true
        wait_timeout: 300
```

Ở đây, `wait: true` khiến module chờ điều kiện mong muốn được Kubernetes báo cho Deployment theo cơ chế module hỗ trợ. Nếu API chỉ tiếp nhận resource nhưng Pod chưa chạy, task không đơn giản kết thúc ngay như khi không đặt `wait`. Tuy nhiên **Deployment Available chưa bảo đảm endpoint bên ngoài cluster truy cập được**: còn cần Service/Ingress, DNS/TLS và health probe ở góc nhìn người dùng nếu workflow yêu cầu.

Với custom resource hoặc loại resource chưa có logic `wait` mặc định, sử dụng `wait_condition` theo kiểu condition thật của resource, hoặc đọc lại trạng thái bằng `kubernetes.core.k8s_info` rồi kiểm tra `status`. Không đặt một `wait_condition` chung cho mọi loại object; các condition khác nhau theo Kubernetes API và custom controller.

Điều kiện readiness của ứng dụng thường cần probe **readinessProbe** ngay trong Pod spec nếu ứng dụng không sẵn sàng tức thời. Kubernetes sử dụng readinessProbe để quyết định endpoint nào đủ điều kiện nhận lưu lượng; Ansible chỉ nên coi việc apply thành công là một bước trong quy trình kiểm chứng.

## 13. Idempotency, check mode và chi phí provisioning

Playbook đáng tin cậy phải chạy lại được mà không tự tạo tài nguyên trùng lặp. Nhưng idempotency với cloud phức tạp hơn một lệnh `state: present` thông thường:

- **Danh tính bền vững:** đặt tag/tên/ID nhất quán, scope theo account/region/subnet, kiểm soát filters. Một instance mới với tag gần giống instance cũ có thể không phải cùng tài nguyên.
- **Desired state:** `state: started`, `state: present` hoặc `state: running` mang nghĩa khác nhau tùy module. Chẳng hạn `ec2_instance state: started` kết hợp kiểm tra EC2 khi `wait=true`; `docker_container state: started` chỉ xét trạng thái Docker.
- **Tham số mutable/immutable:** đổi AMI, image, network hoặc volume có thể tạo resource mới/tái tạo container, ảnh hưởng dịch vụ và dữ liệu.
- **Tái thử sau lỗi:** nếu API tạo thành công nhưng task sau thất bại, chạy lại phải tìm đúng resource vừa tạo thay vì tạo thêm bản mới.
- **Nguồn sự thật:** với VM thường là cloud API/tags; với container là Docker API hoặc Kubernetes API; còn inventory là góc nhìn **để lựa chọn host**, không phải cơ sở dữ liệu lifecycle hoàn chỉnh.

Các lệnh kiểm tra trước khi chạy thật:

```bash
ansible-playbook -i localhost, playbooks/01-local-inventory-demo.yml --syntax-check

ansible-inventory -i inventories/lab.aws_ec2.yml --graph

ansible-playbook -i inventories/lab.aws_ec2.yml \
  playbooks/03-ec2-refresh.yml --syntax-check

# Đánh giá thay đổi khi module và collection có hỗ trợ check mode.
ansible-playbook -i localhost, playbooks/04-docker-web.yml --check --diff
```

**Giới hạn:** `--syntax-check` không chứng minh credentials hoặc API sẽ hoạt động; `--check` chỉ mô phỏng theo mức hỗ trợ của module. Provision task ở check mode có thể không tạo VM, vì vậy kết quả `register` có thể thiếu IP/ID cho các task `add_host` hoặc wait về sau. Bản thân `add_host` vẫn có thể thay đổi **inventory trong bộ nhớ** ở check mode; đừng coi run có check mode là chứng cứ của quy trình provision → connect chạy thật.

Trước một lượt chạy cloud thực, hãy thống nhất giới hạn chi phí/instance, kế hoạch dọn dẹp tài nguyên và người sở hữu. Đừng tự động `state: terminated` trên nhóm resource diện rộng khi chưa xác định chính xác instance ID và dữ liệu cần giữ lại.

## 14. Quyền truy cập, mạng và secret ở từng tầng

Một workflow provisioning có ít nhất ba lớp quyền khác nhau:

| Lớp | Danh tính/quyền cần có | Nguy cơ nếu cấu hình sai |
| --- | --- | --- |
| **Cloud/API controller** | IAM role hoặc short-lived credentials đủ tạo/đọc EC2, Docker socket hoặc Kubernetes RBAC. | Có thể tạo/xóa tài nguyên ngoài phạm vi, lộ credential, phát sinh chi phí. |
| **Transport đến managed host** | SSH key, WinRM/PSRP credential, bastion/VPN, host key/TLS. | Kết nối nhầm host, SSH mở quá rộng, bị từ chối hoặc bị giả mạo. |
| **Tác vụ trên host/container** | User có quyền cần thiết, `become` hợp lệ, secret ứng dụng, ACL. | Task có thể thành công khi kết nối nhưng thất bại khi ghi file/cài service; secret bị log hoặc lộ trong image. |

Các thực hành cần áp dụng:

1. Cấp **least privilege** cho IAM, Kubernetes RBAC, Docker API và tài khoản SSH. Chạy collection cần gì thì cấp đúng quyền đó.
2. Dùng private subnet và kết nối quản trị đã phê duyệt; không mở SSH/WinRM từ internet chỉ để vượt qua lỗi wait.
3. Kiểm chứng SSH host key hoặc TLS certificate trước khi chạy module; không tắt kiểm chứng để “chữa” lỗi.
4. Đặt token/password trong Ansible Vault hoặc secret manager, không ghi thẳng vào inventory công khai; dùng `no_log: true` cho task có nguy cơ in bí mật.
5. Kiểm tra cloud-init và quyền tài khoản đăng nhập được AMI cung cấp. SSH ready không có nghĩa `become` hay package manager sẵn sàng.
6. Với container, cân nhắc quyền Docker socket, image digest, registry credentials, port mapping và volume. Với Kubernetes, cân nhắc namespace, service account, network policy và secrets.
7. Lưu run ID, resource ID, tag sở hữu và kết quả health check vào log **không chứa secret** để điều tra hoặc bàn giao.

## 15. Lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `ec2_instance` báo tạo xong nhưng Play 2 không có host | Chưa có `add_host`, inventory chưa refresh, nhóm `hosts` sai hoặc `--limit` loại host. | Kiểm tra nhóm trong memory/dynamic inventory và đối chiếu play boundary. |
| Host chưa xuất hiện sau `refresh_inventory` | Cloud API/tag chưa nhất quán, plugin bị cache hoặc filter không khớp. | Kiểm tra tag, region, IAM, `ansible-inventory --graph` và chính sách cache. |
| `wait_for_connection` timeout dù EC2 `running` | SSH port/network, host key, user/key, Python hoặc cloud-init chưa sẵn sàng. | Kiểm tra từ controller, thứ tự network → auth → module; không tăng timeout vô hạn. |
| `wait_for` báo không kết nối cổng | Kiểm tra từ sai máy (host chưa reachable) hoặc port/firewall không mở. | Đặt `delegate_to: localhost` khi kiểm tra từ controller; kiểm tra địa chỉ/tuyến mạng. |
| TCP 22 mở nhưng `ping` Ansible thất bại | Authentication, khóa host, Python, shell hoặc quyền truy cập. | Dùng `wait_for_connection` và log ở mức phù hợp; xử lý host key/credential đúng cách. |
| Docker container `started` nhưng web không trả HTTP | Ứng dụng đang khởi động hoặc crash, port map sai, image không có endpoint. | Xem Docker status/log, probe `uri` từ đúng network namespace, xem healthcheck. |
| `k8s` apply thành công nhưng Deployment chưa Ready | Image pull lỗi, resource limit, thiếu Secret/ConfigMap hoặc readinessProbe. | Đọc Deployment/Pod status và events; kiểm tra `wait_timeout` và probe. |
| Chạy lại tạo nhiều instance mới | Bộ lọc/name/tag không ổn định, tham số tạo thay đổi hoặc không chọn đúng resource cũ. | Định nghĩa danh tính/ID và chính sách idempotency theo module/provider. |
| Role chạy nhầm staging/production | Inventory plugin filter quá rộng, host ở nhiều nhóm hoặc `--limit` sai. | Áp tag môi trường, kiểm tra graph/hostvars, dùng tài khoản IAM tách biệt. |
| Cấu hình chạy được ở lab nhưng CI thất bại | SDK khác phiên bản, IAM thiếu, không có đường mạng private subnet hoặc cache khác. | Khóa phiên bản collection, kiểm tra identity/region, chạy cùng môi trường controller. |
| Kết quả `--check` khác chạy thật | Module không thể dự đoán IP hoặc readiness nếu resource chưa được tạo. | Kiểm thử trên sandbox thực, đánh giá chi phí và giới hạn phạm vi, không suy luận quá check mode. |

Khi một bước chờ thất bại, đừng tự động bỏ qua để đi tiếp. Cần phân biệt **provider lỗi**, **network chưa sẵn sàng**, **connection plugin lỗi**, hay **application unhealthy** vì mỗi tầng có hướng khắc phục và người sở hữu khác nhau.

## 16. Quy trình vận hành nhiều máy sau khi resource sẵn sàng

Khi mới bắt đầu, việc thêm một VM rồi cài một package có thể đủ cho bài lab. Trên fleet nhiều máy, nên thiết kế quy trình có kiểm soát:

1. **Định danh resource:** tag môi trường, workload, owner, cloud account và region. Đảm bảo IAM và network scope đúng.
2. **Provision theo lượng đã duyệt:** tạo resource theo desired state, giữ ID để truy vết, tránh dùng danh sách host tự viết không cập nhật.
3. **Đợi và kiểm chứng:** chờ provider, kết nối Ansible, cloud-init và các dependency; lỗi nào vượt timeout phải được báo rõ.
4. **Cấu hình theo nhóm:** dùng role và biến theo inventory, giới hạn `serial`, canary hoặc nhóm nhỏ phù hợp với HA/quorum.
5. **Health check:** probe dịch vụ từ vị trí có ý nghĩa (host, controller, load balancer hoặc client). Trạng thái transport sẵn sàng chỉ là một phần.
6. **Cập nhật dữ liệu sở hữu:** ghi resource ID, inventory group, phiên bản playbook/role, runbook và người chịu trách nhiệm.
7. **Dọn dẹp có kiểm soát:** khi resource không còn cần, theo chính sách retention/backup và phê duyệt tương ứng; không gom việc terminate toàn bộ vào workflow cấu hình thông thường.

Trên các host đã tồn tại, có thể áp dụng cấu hình theo lô:

```yaml
---
- name: Cấu hình fleet sau khi inventory đã được cập nhật
  hosts: env_lab
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  tasks:
    - name: Đợi từng host sẵn sàng cho Ansible
      ansible.builtin.wait_for_connection:
        timeout: 600
        sleep: 10

    - name: Thu thập facts sau kết nối
      ansible.builtin.setup:

    - name: Kiểm tra chỉ nhắm đến môi trường lab
      ansible.builtin.assert:
        that:
          - "'env_lab' in group_names"
        fail_msg: "Host này không thuộc nhóm lab đã duyệt."
```

`serial: 1` giới hạn một host mỗi lô; `any_errors_fatal: true` giúp dừng rollout tiếp theo khi gặp lỗi không được xử lý. Hai tùy chọn này **không hoàn tác** các host đã cập nhật, nên cần thêm backup, rollback/replace và health check tùy workload.

## 17. Bài thực hành có hướng dẫn

**Bài A – Inventory trong bộ nhớ.** Chạy `01-local-inventory-demo.yml`. Ghi nhận kết quả Play 1 và Play 2, sau đó thử `--limit localhost` và giải thích vì sao Play 2 không chạy. Tại sao `add_host` không làm host trở thành mục tiêu ngay trong Play 1?

**Bài B – Phân loại các mức độ sẵn sàng.** Với một VM mới, thiết kế bốn kiểm tra: provider state, port 22, `wait_for_connection` và HTTP health endpoint. Cho biết lỗi ở tầng nào thì cần liên hệ đội cloud, mạng, hệ điều hành hay ứng dụng.

**Bài C – Dynamic inventory.** Dùng một tài khoản AWS lab được cấp phép `DescribeInstances`. Gắn tag `ManagedBy=ansible`, `Environment=lab` cho instance mẫu; chạy `ansible-inventory --graph` bằng file `lab.aws_ec2.yml`. Đánh giá điều gì xảy ra khi tag đổi, instance stopped hoặc `cache` được bật. Không cần tạo thêm EC2 nếu chỉ học cách khám phá.

**Bài D – add_host và refresh_inventory.** Thiết kế hai workflow: (1) cấu hình ngay instance vừa được tạo qua kết quả module, (2) tìm lại toàn bộ instance lab qua inventory plugin. Nêu vì sao mỗi workflow chọn `add_host` hoặc `refresh_inventory`, và vì sao đều cần Play 2.

**Bài E – Docker readiness.** Trên host Docker lab, chạy `04-docker-web.yml` và ghi thời gian cho ba thời điểm: container được báo started, cổng 18080 mở, HTTP trả 200. Thử dừng service trong container thử nghiệm để quan sát probe lỗi. Khôi phục lab sau khi học xong.

**Bài F – Kubernetes Deployment.** Dùng cluster lab có namespace `lab` và RBAC phù hợp, áp dụng `05-k8s-deployment.yml`. Quan sát trạng thái Deployment/Pod trước và sau `wait`. Vì sao Deployment Available vẫn chưa chứng minh URL bên ngoài hoạt động?

**Câu hỏi tự kiểm tra:**

1. `ec2_instance wait: true`, `wait_for`, `wait_for_connection` và `uri` kiểm tra những điều kiện khác nhau thế nào?
2. Tại sao `add_host` không được xem là cách ghi inventory bền vững?
3. Khi nào nên dùng `refresh_inventory` và vì sao cache của inventory plugin có thể ảnh hưởng?
4. Vì sao chạy `--limit localhost` có thể ngăn Play 2 chọn host vừa tạo?
5. Một Docker container đang `running` có cần được thêm vào inventory Ansible không?
6. Kubernetes `wait: true` có tự đảm bảo Ingress và DNS phục vụ người dùng không?
7. Cần những điều kiện nào để controller SSH vào private IP của EC2?
8. Vì sao idempotency trên cloud phải gắn với danh tính resource thay vì chỉ kiểm tra `changed` của task?

## 18. Tài liệu tham khảo chính thức

- [Ansible – `ansible.builtin.add_host`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/add_host_module.html): thêm host vào inventory trong bộ nhớ và phạm vi `--limit`.
- [Ansible – `ansible.builtin.meta`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html): `refresh_inventory`, hành vi khi reload và giới hạn play hiện tại.
- [Ansible – `ansible.builtin.wait_for`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): chờ port, file hoặc điều kiện trên host thực thi.
- [Ansible – `ansible.builtin.wait_for_connection`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): đợi kết nối Ansible và module kiểm tra end-to-end.
- [Ansible – `amazon.aws.ec2_instance`](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_module.html): khai báo EC2 instance, `state`, `wait` và kết quả trả về.
- [Ansible – `amazon.aws.aws_ec2` inventory](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html): lọc instance, `compose`, `keyed_groups`, cache và yêu cầu tên file.
- [Ansible – `community.docker.docker_container`](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): trạng thái container, khả năng healthcheck và rủi ro recreate.
- [Ansible – `kubernetes.core.k8s`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_module.html): quản lý resource Kubernetes, `wait` và `wait_condition`.
- [Ansible – `kubernetes.core.k8s_info`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_info_module.html): đọc thông tin đối tượng để kiểm tra điều kiện thực tế.

**Ghi nhớ:** Trong cloud và container, **tạo tài nguyên**, **kết nối được** và **ứng dụng sẵn sàng** là ba kết quả khác nhau. Hãy mô tả điều kiện chờ cụ thể cho từng tầng; dùng `add_host` để nhắm vào host vừa tạo trong lần chạy, hoặc dynamic inventory và `refresh_inventory` để phát hiện từ API, rồi chuyển sang play kế tiếp khi cần cấu hình host mới.
