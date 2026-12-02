# Sử dụng cloud collections và xác thực bằng quyền tối thiểu

> **Chương:** Cloud và container  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible qua inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy nhất quán.

## 1. Tình huống và mục tiêu

Một đội DevOps dùng Ansible để cấu hình máy chủ Linux, cài ứng dụng Java và quản lý Windows. Khi đưa hệ thống lên cloud, đội cần thêm các tác vụ như **tra cứu máy ảo theo tag, quản lý network, lấy thông tin tài nguyên, triển khai Kubernetes workload**. Những tác vụ này không nhất thiết chạy trên máy đích qua SSH hoặc WinRM: nhiều thao tác được thực hiện bằng **API cloud từ controller**.

Đội có thể dùng cùng playbook ở môi trường lab và production, nhưng danh tính và quyền truy cập phải tách biệt. Nếu một job chỉ cần liệt kê EC2 để dựng inventory, cấp quyền tạo/xóa instance là quá rộng. Nếu pipeline có credential production dùng chung cho mọi job, một playbook viết sai có thể tác động ngoài phạm vi cần thiết.

Bài học giải quyết hai câu hỏi liên quan chặt chẽ:

1. **Dùng cloud collection thế nào?** Tìm đúng collection/plugin FQCN, cài dependency, đặt tác vụ API ở nơi thực thi phù hợp và kết hợp dynamic inventory với cấu hình máy.
2. **Xác thực quyền tối thiểu thế nào?** Chọn danh tính của automation, giới hạn API/resource/region/project, ưu tiên thông tin xác thực ngắn hạn, bảo vệ bí mật và xác minh quyền thực tế trước khi chạy.

Sau bài học, bạn sẽ có thể:

- Phân biệt cloud collection, module cloud API, dynamic inventory plugin và connection plugin.
- Viết `requirements.yml` và một playbook tra cứu tài nguyên AWS bằng `amazon.aws`.
- Tạo inventory động theo tag mà không nhầm **lọc inventory** với **kiểm soát quyền IAM**.
- Chọn nguồn credential phù hợp cho người phát triển và CI, ưu tiên role/federation thay cho access key tồn tại lâu.
- Phân tích ví dụ IAM read-only và mở rộng nguyên tắc sang Azure RBAC, Google Cloud IAM và Kubernetes RBAC.
- Kết hợp Vault, secret manager, kiểm tra trước thay đổi và rollout theo phạm vi nhỏ.
- Chẩn đoán các lỗi từ collection, SDK, token, authorization, region và môi trường thực thi.

Ví dụ xuyên suốt dùng **AWS EC2 tại region `ap-southeast-1`**, chỉ thực hiện tác vụ đọc thông tin để học cách quản trị an toàn. Các tên account/profile, tag và host đều là minh họa; khi áp dụng hãy thay bằng dữ liệu của tổ chức.

## 2. Cloud collection nằm ở đâu trong kiến trúc Ansible?

Ansible collection là gói có namespace và tên collection, chứa các thành phần như module, plugin, role và tài liệu. Cloud collection cung cấp các thành phần giao tiếp với API của cloud provider hoặc hạ tầng container.

| Thành phần | Cách sử dụng | Ví dụ | Thực thi chủ yếu ở đâu? |
|---|---|---|---|
| **Cloud API module** | Task trong playbook | `amazon.aws.ec2_instance_info` | Thường trên controller hoặc execution environment có SDK |
| **Dynamic inventory plugin** | File cấu hình inventory, được Ansible tải khi chạy | `amazon.aws.aws_ec2` | Controller, khi tra cứu danh sách host |
| **Connection plugin** | Cách Ansible kết nối đến máy đã tìm được | `ssh`, `winrm` (tùy nền tảng và cấu hình) | Controller tạo phiên tới host đích |
| **Kubernetes module** | Gọi Kubernetes API | `kubernetes.core.k8s_info` | Máy thực thi module có kubeconfig/credential |
| **Role** | Đóng gói chuỗi task có đầu vào ổn định | `namespace.collection.role_name` | Tùy task bên trong role |

Chú ý tên **WinRM**: khi quản lý Windows, giá trị `ansible_connection` thường là `winrm`. Không tự ghép một FQCN như `ansible.builtin.winrm` nếu plugin đó không tồn tại. **FQCN phải là tên thành phần thực có trong collection**, không thể tạo từ tên nhà cung cấp bằng cách đoán.

Một số collection thường gặp:

| Nền tảng | Collection | Ví dụ thành phần |
|---|---|---|
| Amazon Web Services | `amazon.aws` | `amazon.aws.ec2_instance_info`, `amazon.aws.aws_ec2` |
| Dịch vụ AWS bổ sung | `community.aws` | Các module cộng đồng cho dịch vụ tương ứng |
| Microsoft Azure | `azure.azcollection` | `azure.azcollection.azure_rm_resourcegroup_info` |
| Google Cloud | `google.cloud` | Các module cho tài nguyên GCP, phụ thuộc bộ SDK tương ứng |
| Kubernetes | `kubernetes.core` | `kubernetes.core.k8s_info`, `kubernetes.core.k8s` |
| Docker Engine | `community.docker` | Các module quản lý container/image Docker |

Danh sách module và version hỗ trợ có thể thay đổi qua từng bản collection. Luôn kiểm tra tài liệu của **đúng phiên bản đã cài** thay vì suy ra cú pháp chỉ từ tên module.

### 2.1. FQCN giúp phân biệt thành phần, không cấp quyền API

Một task như:

~~~yaml
- name: Liệt kê EC2
  amazon.aws.ec2_instance_info:
    region: ap-southeast-1
~~~

chỉ rõ namespace `amazon`, collection `aws`, module `ec2_instance_info`. Nhưng FQCN **không cung cấp credential**, không tự cấp quyền `ec2:DescribeInstances` và không thiết lập đường kết nối đến AWS. Bộ SDK trên controller và danh tính AWS hiệu lực vẫn phải được cấu hình.

### 2.2. Tách hai loại hoạt động

~~~mermaid
flowchart TB
    C["Ansible controller / execution environment"] -->|"API + credential cloud"| API["Cloud control-plane API"]
    API -->|"Mô tả instance/tag/IP"| INV["Dynamic inventory plugin"]
    INV --> HOSTS["Danh sách host cho playbook"]
    C -->|"SSH hoặc WinRM"| HOSTS
    API --> RESOURCE["Thao tác cloud resource từ module API"]
    SEC["IAM/RBAC/STS"] -->|"Kiểm tra quyền tại API"| API
~~~

**Tầng control plane:** task dùng module cloud API để xem hoặc thay tài nguyên cloud. **Tầng host configuration:** sau khi đã có IP/hostname, playbook có thể kết nối SSH/WinRM để cài package, render Jinja2 template và quản lý service trên máy đích.

Một dynamic inventory giúp khám phá host, **không thay thế SSH key, WinRM credential hoặc security group/firewall**. Ngược lại, kết nối SSH thành công không chứng minh controller có quyền gọi API EC2.

## 3. Thiết kế danh tính và quyền tối thiểu trước khi viết playbook

**Nguyên tắc đặc quyền tối thiểu (least privilege):** cấp đúng hành động cần thiết, trên tài nguyên phù hợp, trong khoảng thời gian phù hợp, cho đúng danh tính chạy job.

Một ma trận gợi ý:

| Job | Mục đích | Danh tính | Quyền cloud nên có |
|---|---|---|---|
| Khám phá inventory EC2 | Đọc instance/tag/IP | `ansible-discovery-lab` | Chỉ các API đọc tối thiểu cần cho inventory |
| Tạo hạ tầng lab | Tạo instance và gắn tag lab | `ansible-provision-lab` | API tạo/đọc/chỉnh sửa đã giới hạn region, tài nguyên và điều kiện |
| Triển khai cấu hình lên máy đã có | SSH/WinRM đến host | `ansible-config-lab` | Có thể **không cần quyền ghi cloud API** |
| Kiểm tra Kubernetes workloads | Liệt kê pod trong namespace chỉ định | `ansible-k8s-audit` | RBAC `get`/`list` (và `watch` khi cần) trong namespace |
| Job production | Thay đổi tài nguyên production đã được duyệt | Danh tính riêng cho prod | Chỉ API/resource cần cho workflow, theo quy trình phê duyệt |

Tách danh tính giữa lab và production giúp giới hạn tác động khi playbook hoặc pipeline bị cấu hình sai. Còn việc chỉ giới hạn `--limit` trong Ansible **không tự hạn chế những API mà credential có thể gọi**.

### 3.1. Bốn chiều kiểm soát quyền

1. **Hành động (action):** chỉ cấp `Describe`/`Get`/`List` nếu job chỉ đọc; không cấp quyền xóa hoặc quản lý IAM.
2. **Phạm vi (scope):** account, subscription, project, namespace, region, resource group, resource ARN hoặc tag khi hệ thống hỗ trợ.
3. **Thời gian:** ưu tiên credential ngắn hạn, có expiry và có thể thu hồi; tránh chia sẻ access key cố định cho nhiều người.
4. **Điều kiện và ranh giới bổ sung:** chính sách trust của role, workload identity, policy boundary, tổ chức/SCP, network controls, audit log và approval.

**Giới hạn cần hiểu:** không phải mọi API hỗ trợ ràng buộc quyền tới một resource ARN/tag cụ thể. Chẳng hạn, với `ec2:DescribeInstances`, AWS thường cần `Resource: "*"`. Bộ lọc tag trong inventory chỉ làm giảm **kết quả mà playbook lựa chọn**, không chứng minh API caller chỉ có thể đọc instance mang tag đó. Khi cần cách ly mạnh, xem xét account/project/subscription riêng thay vì dựa vào filter.

### 3.2. Chọn nguồn credential theo nơi chạy

| Nơi chạy | Nguồn xác thực nên ưu tiên | Điểm cần kiểm tra |
|---|---|---|
| Developer laptop | SSO/federation và profile có quyền đọc hoặc quyền lab giới hạn | Identity, account, session expiry, region |
| CI/CD | Workload identity/OIDC liên kết với role hoặc service principal được giới hạn | Trust policy giới hạn repository, branch, environment và audience |
| EC2 controller | IAM role gắn với compute nếu phù hợp | Quyền của instance profile, IMDS và audit |
| Automation Controller/AWX | Credential/identity của execution environment hoặc secret manager | Job template, quyền truy cập và vòng đời credential |
| Kubernetes controller | Workload identity theo service account hoặc cloud provider integration | Service account, namespace, trust và phạm vi cloud IAM |

Ví dụ AWS có thể dùng **STS AssumeRole** hoặc **OIDC federation** để nhận credential tạm thời. Trong Azure có **managed identity** hoặc **federated service principal**; Google Cloud có **Workload Identity Federation** và **service account impersonation**. Các cơ chế này giảm nhu cầu lưu API key dài hạn.

Thông tin xác thực **được cấp trong môi trường nào phải có hiệu lực tại môi trường thực thi module đó**. Nếu job chạy trong execution environment container, profile và SDK trên máy developer không tự xuất hiện trong container.

## 4. Ví dụ AWS: chuẩn bị collection và danh tính chỉ đọc

### 4.1. Cấu trúc project

~~~text
cloud-ansible/
├── requirements.yml
├── inventory/
│   └── lab.aws_ec2.yml
└── playbooks/
    └── discover-ec2.yml
~~~

Tệp `requirements.yml` khai báo đúng collection:

~~~yaml
# requirements.yml
---
collections:
  - name: amazon.aws
    version: "9.0.0"
~~~

**`9.0.0` là phiên bản minh họa** để thể hiện cách khóa version; dự án thực tế phải thay bằng phiên bản đã được kiểm thử với `ansible-core`, Python, boto3/botocore và chính sách hỗ trợ của mình. Version trong ví dụ không được hiểu là bản mới nhất.

Cài đặt và kiểm tra collection trên controller:

~~~bash
ansible --version
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list

# Kiểm tra tài liệu của module đã cài
ansible-doc -t module amazon.aws.ec2_instance_info

# Kiểm tra tài liệu inventory plugin
ansible-doc -t inventory amazon.aws.aws_ec2
~~~

Cloud modules AWS cần thư viện Python AWS SDK tại nơi module chạy, thường là `boto3` và `botocore` trên controller/execution environment:

~~~bash
# Cài vào đúng Python environment mà Ansible chạy
python3 -m pip install boto3 botocore
~~~

Nếu Ansible chạy từ virtualenv hoặc container khác, lệnh pip ngoài môi trường đó không giải quyết lỗi import. Cần cài dependency vào đúng execution environment. Trong hệ thống production, nên khóa phiên bản và quản trị dependency bằng manifest/image build thay vì cài thủ công mỗi lượt chạy.

### 4.2. Xác nhận danh tính AWS thực sự hiệu lực

Giả sử nhóm có AWS profile `ansible-lab-readonly` từ cơ chế đăng nhập tập trung hoặc AssumeRole đã cấu hình trước đó. Từ shell Linux:

~~~bash
# Kiểm tra account và role/identity hiện đang sử dụng
AWS_PROFILE=ansible-lab-readonly aws sts get-caller-identity
~~~

Lệnh dùng AWS CLI và yêu cầu CLI đã được cài, profile còn hiệu lực. Kết quả cho biết account ID và ARN danh tính AWS đang gọi; thông tin này không phải password nhưng vẫn nên tránh công bố log nội bộ nếu chính sách bảo mật hạn chế.

Một job ở **sai AWS account** có thể có cú pháp và credential hợp lệ nhưng làm việc với tài nguyên không mong muốn. Vì vậy preflight nên kiểm tra cả account, region, vai trò và mục đích job trước mọi tác vụ thay đổi.

**Không đưa access key trực tiếp vào playbook** như `aws_access_key: AKIA...` hoặc `aws_secret_key: ...`. Ưu tiên chuỗi cấp credential của SDK có thể lấy từ profile, role hoặc workload federation. Nếu bắt buộc dùng secret key được quản lý, cấp nó qua secret manager/credential facility với quyền và vòng đời chặt chẽ, không hardcode hay đưa vào stdout.

### 4.3. Chính sách IAM minh họa cho job tra cứu EC2

Một policy AWS dành cho việc đọc danh sách instance trong region xác định có thể trông như sau:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DescribeEC2InOneRegion",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "ap-southeast-1"
        }
      }
    }
  ]
}
~~~

Đây là **ví dụ policy cho vai trò chỉ cần `DescribeInstances`**. Nó không cấp quyền `RunInstances`, `TerminateInstances`, chỉnh security group hoặc quản lý IAM. `Resource: "*"` là hệ quả của mức hỗ trợ resource-level authorization của API đọc này, không phải quyền ghi lên mọi instance. Điều kiện `aws:RequestedRegion` hạn chế vùng request; vẫn cần xét các chính sách khác như SCP, permission boundary và policy gắn vào identity để biết quyền hiệu lực thực sự.

Một inventory plugin có thể cần thêm quyền `DescribeRegions` hoặc API khác nếu bật tùy chọn tự phát hiện nhiều vùng/tính năng bổ sung. **Không cấp các quyền đó theo thói quen**: chạy đúng use case, đọc lỗi quyền còn thiếu, rồi mở phạm vi ở mức tối thiểu có giải thích.

**Lưu ý:** policy không tự gán cho role hay xác định role trust. Người quản trị IAM phải gắn policy vào danh tính thích hợp và giới hạn ai/nguồn workload nào có thể nhận role. Với CI dùng OIDC, điều kiện `aud`/`sub` của trust policy cần được giới hạn theo repository, branch hoặc environment đã cho phép.

## 5. Playbook read-only gọi cloud API

Tạo `playbooks/discover-ec2.yml`:

~~~yaml
# playbooks/discover-ec2.yml
---
- name: Tra cứu EC2 được gắn tag lab
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    cloud_region: ap-southeast-1
    cloud_environment: lab

  tasks:
    - name: Liệt kê EC2 instance theo tag
      amazon.aws.ec2_instance_info:
        region: "{{ cloud_region }}"
        filters:
          "tag:Environment": "{{ cloud_environment }}"
      register: ec2_info
      changed_when: false

    - name: In ID các instance đã tìm thấy
      ansible.builtin.debug:
        msg: "{{ ec2_info.instances | map(attribute='instance_id') | list }}"
~~~

Thực thi:

~~~bash
# Chạy trên controller có profile AWS read-only hợp lệ
AWS_PROFILE=ansible-lab-readonly \
  ansible-playbook playbooks/discover-ec2.yml
~~~

**Điểm cần hiểu:**

- `hosts: localhost` và `connection: local` cho thấy task gọi AWS API chạy từ **controller**, không SSH vào EC2 instance.
- `amazon.aws.ec2_instance_info` là module **chỉ đọc**, lấy dữ liệu qua API. `changed_when: false` ghi rõ ngữ nghĩa của bước tra cứu.
- `filters` truyền vào API để lựa chọn instance theo tag `Environment=lab`, nhưng filter **không giới hạn quyền IAM** của identity.
- Vùng `ap-southeast-1` được chỉ định tường minh, tránh gọi nhầm default region.
- Chỉ in instance ID. Không in toàn bộ response nếu metadata có thông tin mà nhóm không muốn đưa vào log.
- Nếu không tìm thấy instance, kết quả có thể là danh sách rỗng; điều đó chưa chứng minh API không hoạt động. Cần phân biệt **zero results** và **AccessDenied**.

Cloud API có latency và sự nhất quán sau thay đổi có thể mang tính eventual consistency. Dù ví dụ chỉ đọc, các playbook provision hoặc delete cần thêm wait/retry hợp lý và kiểm tra trạng thái cuối thay vì giả định một API response là hoàn tất mọi tài nguyên phụ thuộc.

## 6. Dynamic inventory: phát hiện máy từ cloud theo tag

Ở hạ tầng cloud, danh sách instance và IP có thể thay đổi. Dynamic inventory plugin giúp dựng host list tại thời điểm chạy, dựa trên API thay vì lưu IP cố định.

Tạo `inventory/lab.aws_ec2.yml`:

~~~yaml
# inventory/lab.aws_ec2.yml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1

filters:
  "tag:Environment": lab

hostnames:
  - private-ip-address

keyed_groups:
  - key: tags.Environment
    prefix: env

compose:
  ansible_host: private_ip_address
~~~

Tên file phải phù hợp quy tắc nhận diện inventory plugin (ví dụ hậu tố `aws_ec2.yml`). File này giả định các instance có private IP và controller có đường mạng đến IP đó; trong thực tế có thể chọn một chiến lược hostname khác.

Kiểm tra inventory:

~~~bash
AWS_PROFILE=ansible-lab-readonly \
  ansible-inventory -i inventory/lab.aws_ec2.yml --graph

AWS_PROFILE=ansible-lab-readonly \
  ansible-playbook -i inventory/lab.aws_ec2.yml \
  playbooks/configure-linux.yml --list-hosts
~~~

`configure-linux.yml` là **playbook minh họa cho bước cấu hình máy ở giai đoạn sau**, chưa được tạo trong bài này. `--list-hosts` chỉ liệt kê máy mà một playbook sẽ chọn; không chạy tác vụ thay đổi hệ thống.

Một host được phát hiện qua plugin vẫn cần thông số thực thi như `ansible_user`, SSH private key/SSM hoặc cơ chế connection phù hợp, cùng security group/firewall. Tên group tự sinh từ tag không tự cấp quyền đăng nhập.

### 6.1. Tag filter không phải ranh giới bảo mật

Nếu IAM role có quyền đọc EC2 trên toàn region, một file inventory lọc `Environment=lab` không ngăn người có credential sử dụng API khác để đọc instance ngoài lab. Với thay đổi tài nguyên, IAM policy phải ràng buộc **API và resource** thực sự; hạn chế theo tag chỉ nên dùng khi hành động AWS đó hỗ trợ condition/resource authorization tương ứng.

Tag là cơ chế **lựa chọn và tổ chức tài nguyên**, không phải biện pháp phân quyền thay thế IAM. Nếu cần cách ly giữa lab và production, nên tách role/credential và cân nhắc account/project riêng.

### 6.2. Kết hợp hai play theo trách nhiệm

Một workflow có thể bao gồm:

1. Play `hosts: localhost` dùng cloud module để đọc hoặc quản lý cloud resources.
2. Play `hosts: env_lab` sử dụng dynamic inventory vừa phát hiện để áp dụng role cấu hình phần mềm trên máy.

Không suy ra rằng mọi cloud module phải chạy trên managed node. Ngược lại, `ansible.builtin.package` hay `ansible.builtin.template` để cấu hình host thường thực thi trên máy đích qua SSH/WinRM. Nếu gọi API cloud từ máy đích, credentials/SDK phải tồn tại trên máy đó; đây thường là điều cần tránh trừ khi có lý do kiến trúc rõ.

## 7. Mở rộng sang Azure, Google Cloud và Kubernetes

Nguyên tắc vẫn là: **định danh thành phần bằng collection FQCN, thực thi ở nơi có SDK/credential, và giới hạn quyền tại API của nền tảng**.

| Nền tảng | Collection và ví dụ | Nguồn danh tính nên ưu tiên | Ví dụ quyền đọc tối thiểu |
|---|---|---|---|
| **AWS** | `amazon.aws.ec2_instance_info` | IAM role, SSO, STS, OIDC federation | `ec2:DescribeInstances` ở vùng cần dùng |
| **Azure** | `azure.azcollection.azure_rm_resourcegroup_info` | Managed identity hoặc federated service principal | RBAC **Reader** trong resource group/subscription thực sự cần đọc |
| **Google Cloud** | `google.cloud` và module Compute tương ứng | Workload Identity Federation, service account impersonation | Quyền đọc Compute phù hợp, có thể từ `roles/compute.viewer` ở phạm vi thích hợp |
| **Kubernetes** | `kubernetes.core.k8s_info` | Service account/kubeconfig với token được cấp ngắn hạn | Namespace Role cho `get`/`list` trên loại tài nguyên cần đọc |
| **Docker Engine** | `community.docker` | Socket/TLS identity được quản lý | Giới hạn quyền truy cập daemon; quyền Docker có tác động rất cao trên host |

**Lưu ý Azure:** RBAC Reader ở resource group vẫn có thể rộng hơn nhu cầu của một module đọc duy nhất; nếu doanh nghiệp cần giới hạn chặt hơn, dùng custom role với action và scope cần thiết. Với Google Cloud, project-level viewer cũng có thể rộng; nên đánh giá và thu hẹp nếu cần.

### 7.1. Kubernetes: ví dụ tra cứu Pod chỉ đọc

Giả sử controller có collection `kubernetes.core`, Python Kubernetes client và một kubeconfig chỉ cho phép đọc Pods trong namespace `lab`:

~~~yaml
# playbooks/list-lab-pods.yml
---
- name: Tra cứu Pod trong namespace lab
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Lấy danh sách Pod
      kubernetes.core.k8s_info:
        api_version: v1
        kind: Pod
        namespace: lab
      register: lab_pods
      changed_when: false

    - name: In tên Pod
      ansible.builtin.debug:
        msg: "{{ lab_pods.resources | map(attribute='metadata.name') | list }}"
~~~

Kubernetes API sẽ quyết định credential có quyền liệt kê Pods trong namespace đó hay không. Một file kubeconfig có **cluster-admin** không trở nên ít quyền chỉ vì playbook dùng `namespace: lab`. Để áp dụng least privilege, cần Kubernetes Role/RoleBinding theo namespace và danh tính tương ứng.

Khi chạy trong cluster, có thể dùng Workload Identity/service account được cấp quyền phù hợp. Trong CI, kubeconfig cần được cấp theo policy, bảo vệ và thu hồi đúng vòng đời, không commit vào Git.

### 7.2. Docker: socket là ranh giới nhạy cảm

Một module trong `community.docker` có thể kết nối Docker daemon qua local socket hoặc TCP/TLS. Quyền truy cập Docker socket thường có khả năng điều khiển container và host ở mức rất cao. Không xem việc đưa user vào nhóm `docker` là một cách đơn giản để “cấp quyền tối thiểu”. Hãy tách runner theo trust domain, giới hạn daemon endpoint và cân nhắc nền tảng orchestration có RBAC rõ hơn nếu cần multi-tenant.

## 8. Quản lý bí mật: Vault bảo vệ dữ liệu, IAM quyết định quyền

Trong một automation cloud, có ít nhất ba loại thông tin cần phân biệt:

| Loại thông tin | Ví dụ | Cách bảo vệ/kiểm soát |
|---|---|---|
| Danh tính cloud của job | AWS role, Azure federated principal | IAM/RBAC + trust policy, cấp credential ngắn hạn |
| Bí mật để gọi API nếu không có federation | API token, access key | Secret manager/credential store hoặc Vault theo chính sách, không đưa vào mã nguồn |
| Bí mật ứng dụng triển khai | DB password, TLS private key | Ansible Vault hoặc secret manager, giới hạn người đọc và không lộ log |

**Ansible Vault mã hóa dữ liệu lưu trong file**; nó không định nghĩa IAM policy của AWS, Azure hoặc Kubernetes. Việc mật khẩu API được mã hóa bằng Vault không làm giảm quyền của account đó. Đồng thời Vault không tự xoay vòng bí mật tại hệ thống cloud hay bảo vệ plaintext sau khi một module sử dụng bí mật ở runtime.

Nếu có biến nhạy cảm bắt buộc trong project:

~~~yaml
# Đây là dạng dữ liệu giải mã để minh họa, KHÔNG commit plaintext
cloud_monitoring_api_token: "<PLACEHOLDER_ONLY>"
~~~

tạo file mã hóa bằng:

~~~bash
ansible-vault create inventory/group_vars/all/vault.yml
~~~

Cấp mật khẩu mở Vault cho job qua nguồn có quyền truy cập phù hợp (Vault ID/password client/credential manager). Tránh nhập credential thật vào `--extra-vars` dạng chuỗi trên command line, vì lịch sử shell, process logs và job output có thể lưu lại. Đối với task có xử lý bí mật, cân nhắc `no_log: true`, giới hạn verbosity và phân quyền truy cập artifact/log.

### 8.1. Ưu tiên credential ngắn hạn cho CI

Quy trình tham khảo cho job CI dùng cloud API:

~~~mermaid
flowchart LR
    CI["CI workflow được phép"] -->|"OIDC token có claims"| IDP["Cloud identity provider / role trust"]
    IDP -->|"Credentials ngắn hạn"| EE["Ansible execution environment"]
    EE -->|"API với IAM/RBAC"| CLOUD["Cloud resources được phép"]
    AUDIT["Audit logs"] <-->|"Ghi nhận API calls"| CLOUD
~~~

Trust policy phải kiểm tra đúng issuer, audience, repository/project, branch hoặc environment và chỉ cho role cần thiết. Không cấp mọi workflow cùng một quyền production vì có chung repository. Khi job hoàn tất, credential ngắn hạn hết hiệu lực theo cơ chế đã cấu hình; vẫn cần kiểm soát log, cache, runner và quyền truy cập vào artefact.

**Không sao chép một credential production vào môi trường staging** chỉ để các lệnh “dễ chạy hơn”. Cấp từng role phù hợp với môi trường và xác minh role/account trước khi chạy.

## 9. Kiểm tra trước thay đổi và vận hành nhiều máy nhất quán

Ở cloud, một playbook có thể tạo tài nguyên tính phí, cập nhật network hoặc xóa dữ liệu. Các bước kiểm soát cần áp dụng trước khi thao tác.

### 9.1. Trình tự trước khi gọi module thay đổi

1. **Xác nhận nguồn:** khóa phiên bản Ansible/collection/SDK và đọc đúng tài liệu FQCN module định dùng.
2. **Xác nhận danh tính:** account/subscription/project, role, region, namespace và môi trường thực thi.
3. **Xác nhận phạm vi:** dùng `--list-hosts` hoặc module `*_info` để xem danh sách tài nguyên có thể tác động; đối chiếu tag/ID rõ ràng.
4. **Kiểm tra chế độ dự kiến:** chạy `--syntax-check` và `--check --diff` khi module hỗ trợ; xem kỹ giá trị tham số, giá trị mặc định, thông tin xóa hoặc thay thế tài nguyên.
5. **Thử nhỏ:** chạy trên account/project lab và đối tượng canary đã xác nhận; giám sát API/log và trạng thái cuối.
6. **Mở rộng có kiểm soát:** thay đổi theo đợt, dùng approval, rollback plan và giám sát. Không dựa riêng vào success code của một API khi resource còn ở trạng thái chuyển tiếp.

Ví dụ preflight:

~~~bash
# Không tạo hay xóa tài nguyên
AWS_PROFILE=ansible-lab-readonly aws sts get-caller-identity

AWS_PROFILE=ansible-lab-readonly \
  ansible-playbook playbooks/discover-ec2.yml --syntax-check

AWS_PROFILE=ansible-lab-readonly \
  ansible-inventory -i inventory/lab.aws_ec2.yml --graph
~~~

**Giới hạn `--check`:** không phải cloud module nào cũng hỗ trợ check mode đầy đủ. Một số task sẽ bị bỏ qua hoặc chỉ mô phỏng một phần; một số thay đổi hạ tầng phụ thuộc trạng thái API bên ngoài và cần chạy thật ở môi trường thử nghiệm để xác minh. **`--diff` có thể xuất cấu hình nhạy cảm**, nên bảo vệ kết quả log và không áp dụng tràn lan khi secret xuất hiện.

### 9.2. Idempotence không có nghĩa không có rủi ro

Module khai báo của Ansible thường cố duy trì desired state, nhưng:

- Cấu hình sai desired state vẫn có thể làm thay đổi hoặc xóa tài nguyên đúng theo ý định sai.
- API cloud có eventual consistency, quota, giới hạn tốc độ và lỗi tạm thời.
- Tag, resource ID, account/region hoặc scope sai có thể hướng thao tác sang tài nguyên ngoài dự định.
- Tài nguyên phụ thuộc nhau có thể cần thứ tự và kiểm tra readiness.
- Một lần chạy lại có thể phát hiện drift và chủ động điều chỉnh trạng thái.

Vì vậy nên dùng tên tài nguyên cố định, tag ownership, dependency rõ ràng, module hỗ trợ idempotence, API retry có điều kiện và giám sát sau thay đổi. Đối với hoạt động xóa/hủy tài nguyên, nên áp dụng quy trình phê duyệt và bảo vệ riêng của cloud provider.

### 9.3. Phân biệt playbook quản lý cloud và cấu hình host

Một flow thực tế:

~~~text
Controller có IAM read-only
    |
    +--> amazon.aws.aws_ec2  (tìm instance theo tag)
                  |
                  v
           inventory động
                  |
                  v
        SSH/WinRM tới máy đích
                  |
                  v
       roles: cài package, template,
       config service, kiểm tra trạng thái
~~~

Nếu task chỉ cần cài package bên trong máy đã có, job có thể dùng dynamic inventory read-only và quyền SSH/WinRM riêng, **không cần cấp quyền terminate/create EC2**. Đây là cách tách cloud API permission khỏi host-level permission.

## 10. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân điển hình | Kiểm tra ưu tiên |
|---|---|---|
| `couldn't resolve module/action` | Collection chưa cài, path sai, FQCN không tồn tại | `ansible-galaxy collection list`, `ansible-doc` và requirements |
| `No module named boto3/botocore` | SDK thiếu tại Python environment thực thi | Ansible Python path, execution environment, dependency pin |
| `Unable to locate credentials` | SDK không tìm được profile/role/token | Nguồn credential, AWS_PROFILE, IAM role, CI federation |
| `ExpiredToken` hoặc session timeout | Credential ngắn hạn hết hiệu lực | Đăng nhập lại / cấp session mới đúng role, không kéo dài key tùy tiện |
| `AccessDenied`/`UnauthorizedOperation` | IAM thiếu action, trust/scope/condition, SCP deny | Xác minh identity hiệu lực, action, region, resource và policy |
| Inventory rỗng nhưng không báo lỗi | Sai region/tag, không có tài nguyên phù hợp hoặc plugin config | Tên region, filter, trường tag, nguồn account |
| Inventory tìm host nhưng SSH thất bại | Private IP không truy cập được, thiếu key hoặc firewall chặn | Routing, security group, ansible_user, connection vars |
| Tác vụ chạy vào account production | Credential/profile sai, không kiểm tra identity | `sts get-caller-identity` và guardrail account |
| Kube API trả `Forbidden` | RBAC role/service account chưa có quyền | Namespace, verb, resource, identity kubeconfig |
| Azure/GCP authorization thất bại | RBAC/IAM scope sai hoặc token đã hết hạn | Tenant/subscription/project, principal và role binding |
| Docker module không kết nối daemon | Socket/TLS endpoint hoặc quyền daemon sai | Docker endpoint, certificate và quyền process |
| Check mode “thành công” nhưng chạy thật lỗi | Module mô phỏng chưa đầy đủ hoặc API phụ thuộc runtime | Thử môi trường lab, inspect logs, xác minh trạng thái thực |
| Tài nguyên vừa tạo chưa xuất hiện trong inventory | Delay API/propagation, tag chưa áp dụng | Wait/retry hữu hạn, kiểm tra region/tag và trạng thái |

### 10.1. Xác định lỗi thuộc lớp nào

~~~mermaid
flowchart TD
    A["Playbook gọi cloud API thất bại"] --> B{"Tìm được module FQCN?"}
    B -->|Không| C["Collection/SDK/version/path"]
    B -->|Có| D{"Có danh tính hợp lệ?"}
    D -->|Không| E["Profile/role/federation/token"]
    D -->|Có| F{"Được phép API này?"}
    F -->|Không| G["IAM/RBAC/trust/scope/condition"]
    F -->|Có| H{"Đúng account/region/resource?"}
    H -->|Không| I["Inventory/tag/ID/region"]
    H -->|Có| J["API response, quota, dependency, eventual consistency"]
~~~

Không xử lý lỗi `AccessDenied` bằng cách gắn ngay `AdministratorAccess` hoặc `Owner`. Hãy xác định action cụ thể bị từ chối, chính sách deny ở cấp tổ chức, phạm vi tài nguyên và điều kiện của trust policy. Mở rộng quyền phải có lý do, chủ sở hữu, kiểm thử và kế hoạch rà soát.

## 11. Bài tập thực hành: khám phá cloud bằng quyền đọc

**Tình huống:** Nhóm có account AWS lab chứa nhiều EC2 ở `ap-southeast-1`. Một số instance mang tag `Environment=lab` và một số mang tag `Environment=production`. Nhóm chỉ muốn Ansible **liệt kê** instance lab và tạo inventory động cho bước cấu hình host sau này.

### Nhiệm vụ

1. Tạo cấu trúc thư mục `cloud-ansible/` và `requirements.yml` chỉ chứa collection thực sự cần.
2. Cài `amazon.aws` và AWS SDK vào đúng execution environment; xác nhận `ansible-doc` tìm được `ec2_instance_info` và `aws_ec2`.
3. Chuẩn bị profile/role `ansible-lab-readonly` được cấp credential ngắn hạn. Xác minh identity bằng `aws sts get-caller-identity`; không dùng access key thật trong repository.
4. Thiết kế IAM policy chỉ cho API đọc cần thiết. Giải thích vì sao `ec2:DescribeInstances` dùng `Resource: "*"` và filter tag không là ranh giới quyền.
5. Viết `playbooks/discover-ec2.yml` tra cứu EC2 theo `Environment=lab` tại một region rồi chỉ in danh sách instance ID.
6. Viết `inventory/lab.aws_ec2.yml` tạo nhóm theo tag, dùng private IP khi controller có mạng đến VPC.
7. Kiểm tra inventory bằng `ansible-inventory --graph` và mô tả vì sao một host được phát hiện chưa chắc SSH/WinRM truy cập được.
8. Giả sử CI cần cùng job: đề xuất cách nhận quyền ngắn hạn bằng OIDC/AssumeRole, giới hạn trust theo project/branch/environment.
9. Tạo một tình huống `AccessDenied` có kiểm soát bằng role không có `DescribeInstances`. Mô tả cách tìm action thiếu và tránh cấp quyền ghi toàn account.
10. Thiết kế mở rộng sang Kubernetes: chỉ cho service account đọc Pod tại namespace `lab`. So sánh Kubernetes Role/RoleBinding với AWS IAM.
11. Lập checklist trước khi một job khác được phép tạo/xóa tài nguyên: account, resource ID, tag, role, approval, check mode, canary và rollback.

### Câu hỏi tự kiểm tra

- Vì sao cần cài boto3/botocore ở execution environment thay vì mặc định trên EC2 managed node?
- Khác nhau giữa `amazon.aws.ec2_instance_info` và `amazon.aws.aws_ec2` là gì?
- Một file inventory lọc tag `lab` có ngăn IAM role đọc EC2 production cùng region không?
- Tại sao tài khoản chạy cấu hình Linux qua SSH không nhất thiết cần quyền `ec2:TerminateInstances`?
- Vault mã hóa mật khẩu nhưng tại sao vẫn phải thiết kế IAM policy?
- Nếu `--check` không hỗ trợ đủ cloud module, kiểm chứng thế nào trước production?

**Tiêu chí đạt:** Module cloud chạy read-only trên controller; tài khoản AWS đúng account/region; quyền cấp theo mục đích; inventory chỉ chọn host lab; các lỗi SDK/auth/IAM được phân biệt; không lưu access key hoặc credential thật trong YAML/console; có kế hoạch kiểm thử trước thay đổi.

## 12. Ghi nhớ

**Cloud collection** cho phép Ansible dùng FQCN để truy cập API của AWS, Azure, Google Cloud, Kubernetes hoặc Docker. Module cloud API thường chạy từ controller/execution environment có SDK và nguồn xác thực; dynamic inventory biến kết quả API thành danh sách host, sau đó connection plugin tiếp tục dùng SSH/WinRM nếu cần cấu hình hệ điều hành.

**Quyền tối thiểu** bắt đầu từ danh tính của job: đúng action, account/project/region/resource, điều kiện và thời hạn. Ưu tiên role, managed identity hoặc OIDC federation cho credential ngắn hạn; dùng Ansible Vault hoặc secret manager để bảo vệ bí mật còn cần lưu trữ, nhưng không xem mã hóa là thay thế IAM/RBAC. Kiểm tra version collection, danh tính hiệu lực, inventory và khả năng mô phỏng, rồi thử trên môi trường nhỏ trước khi vận hành nhiều máy một cách nhất quán.

