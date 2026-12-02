# Kiểm soát phụ thuộc SDK, quyền truy cập và vòng đời tài nguyên thử nghiệm

Khi dùng Ansible để quản lý cloud hoặc container, một playbook có thể đúng cú pháp nhưng vẫn thất bại vì **thiếu Python SDK trên máy thực thi module**, **collection không tương thích**, **tài khoản không đủ quyền**, **nhầm cloud account hoặc Kubernetes context**, hoặc **tài nguyên thử nghiệm chưa được dọn dẹp**. Các lỗi này thường không liên quan trực tiếp đến cú pháp YAML; chúng xuất hiện ở ranh giới giữa môi trường chạy automation và API của nền tảng.

Bài học thuộc chương **Cloud và container** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Mục tiêu là vận dụng inventory, playbook, module, biến Jinja2, roles/collections, Vault và các bước kiểm tra trước thay đổi để tạo một quy trình có thể lặp lại, có giới hạn quyền và quản lý trọn vòng đời tài nguyên lab.

Sau bài học, bạn cần có khả năng:

1. Xác định **Ansible module chạy trên máy nào**, SDK hoặc thư viện nào cần được cài ở đó.
2. Cố định và xác minh các phiên bản **ansible-core, collections, Python SDK** trước khi thực thi.
3. Kiểm tra **danh tính, phạm vi tài khoản/project/cluster, namespace và quyền tối thiểu**.
4. Tạo, kiểm tra và xóa **tài nguyên thử nghiệm có định danh**, không tác động nhầm dữ liệu sản xuất.
5. Thu thập bằng chứng **preflight, post-check và cleanup**, đồng thời kiểm soát secrets, chi phí, quota và tài nguyên tồn đọng.

## 1. Ba lớp thường gây lỗi khi tự động hóa cloud/container

Một bước gọi API cloud qua Ansible thường trải qua nhiều lớp:

~~~mermaid
flowchart LR
    A[Playbook và inventory] --> B[Ansible collection / module]
    B --> C[Python SDK hoặc HTTP/API client]
    C --> D[Credential và API endpoint]
    D --> E[Cloud, Kubernetes hoặc Docker]
    E --> F[Tài nguyên được quản lý]
~~~

Mỗi lớp có một kiểu lỗi và cách xác minh riêng:

| Lớp | Ví dụ | Dấu hiệu lỗi điển hình | Cách kiểm tra |
| --- | --- | --- | --- |
| Ansible | **ansible-core**, Python interpreter | Không tìm thấy module, interpreter sai | **ansible-playbook --version**, inventory |
| Collection | **amazon.aws**, **kubernetes.core**, **community.docker** | Không phân giải FQCN, tham số không hỗ trợ | **ansible-galaxy collection list**, **ansible-doc** |
| SDK/API client | **boto3/botocore**, Python **kubernetes** | **ModuleNotFoundError**, xung đột phiên bản | **python -m pip show**, tài liệu module |
| Xác thực | Cloud identity, kubeconfig, Docker socket | Unauthorized, AccessDenied, 401/403 | Kiểm tra identity và API read-only |
| Phân quyền | IAM, Kubernetes RBAC, quyền socket | Đọc được nhưng không tạo/xóa được | Kiểm tra từng action/resource cần thiết |
| Đích thực thi | Cloud account, region, cluster/context | Tạo nhầm môi trường | Đối chiếu account/context/region trước khi ghi |
| Vòng đời | Owner, TTL, cleanup | Resource tồn đọng, phát sinh phí, vướng quota | Inventory/tag/label, kiểm tra sau xóa |

**Không gộp tất cả lỗi thành “thiếu SDK”.** Một SDK đã cài đúng vẫn nhận 403 nếu tài khoản thiếu quyền; một tài khoản có quyền tạo resource vẫn nguy hiểm khi playbook chọn nhầm cluster hoặc region.

## 2. Xác định module chạy ở đâu trước khi cài SDK

Không phải mọi Ansible module đều chạy trên managed node. Các module điều khiển cloud API thường được thực thi **trên control node hoặc execution environment**, rồi gửi yêu cầu đến API qua mạng. Ngược lại, module quản lý hệ điều hành của một máy chủ thường chạy trên managed node qua kết nối tương ứng.

Ví dụ:

| Tác vụ | Nơi module thường thực thi | Phụ thuộc chính cần xét |
| --- | --- | --- |
| Tạo/đọc EC2 với **amazon.aws** | Control node/runner khi dùng **hosts: localhost** | Collection AWS, boto3/botocore, credential, region và IAM |
| Truy vấn Kubernetes với **kubernetes.core.k8s_info** | Control node/runner khi chạy local | Collection Kubernetes, Python Kubernetes client, kubeconfig, RBAC |
| Quản lý container Docker bằng **community.docker.docker_container** | Host được chọn làm Docker API client | Collection tương thích, Docker API/socket và thư viện module thực sự yêu cầu |
| Cài Docker engine lên VM | VM được quản lý nếu dùng module OS thích hợp | Python/module trên VM, package manager và quyền hệ điều hành |
| Cấu hình trong container qua SSH/connection | Đích kết nối cụ thể | Interpreter và quyền của đích, tùy module |

**Không mặc định mọi module Docker đều cần cài Docker SDK for Python.** Một số module trong collection **community.docker** sử dụng mã API client riêng, trong khi module khác có dependency khác. Cần xem **Requirements** trong **ansible-doc** của chính module và phiên bản collection đang cài.

Với playbook chạy cloud API trên control node, mẫu thường dùng:

~~~yaml
---
- name: Gọi API bằng thư viện trên control node
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Kiểm tra phiên bản Python thực thi Ansible
      ansible.builtin.debug:
        msg: "Python: {{ ansible_playbook_python }}"
~~~

Trong ví dụ này, **ansible_playbook_python** là Python chạy **ansible-playbook**. Cấu hình interpreter như vậy giúp SDK được nhập từ cùng môi trường Python mà người vận hành đã chuẩn bị. Nếu dùng **delegate_to: localhost** từ play có host khác, vẫn cần xác nhận interpreter và biến của host được delegate; đừng suy luận rằng một gói pip được cài trên máy đích sẽ có mặt ở runner.

Với **Ansible Execution Environment** chạy trong container, SDK phải nằm **bên trong image của execution environment**. Cài thư viện ở máy laptop bên ngoài không tự làm image có thư viện đó.

## 3. Kiểm soát phiên bản Ansible, collections và Python SDK

### 3.1. Ba loại phiên bản cần ghi nhận

- **ansible-core:** cung cấp executor, connection plugins, inventory và các cơ chế thực thi.
- **Ansible collection:** phân phối module, plugin, role hoặc tài nguyên tích hợp nền tảng.
- **Python SDK/thư viện:** do module tương ứng import khi giao tiếp API.

Một phiên bản collection có thể yêu cầu dải phiên bản ansible-core và Python SDK khác một phiên bản trước. Vì vậy, chỉ ghi “đã cài Ansible” trong tài liệu deployment là không đủ.

Ví dụ tệp **requirements.yml** để **điền các phiên bản đã được kiểm thử**:

~~~yaml
---
collections:
  - name: kubernetes.core
    version: "REPLACE_WITH_TESTED_VERSION"
  - name: amazon.aws
    version: "REPLACE_WITH_TESTED_VERSION"
  - name: community.docker
    version: "REPLACE_WITH_TESTED_VERSION"
~~~

Các chuỗi **REPLACE_WITH_TESTED_VERSION** là placeholder, **không phải phiên bản cài đặt hợp lệ**. Trước khi chạy, thay bằng version thực tồn tại và được xác minh tương thích. Nếu không dùng AWS hoặc Docker trong project, bỏ collection không cần thiết để giảm bề mặt dependency.

Tương tự, một bản kê Python dependencies nên có version cụ thể đã được chấp nhận, ví dụ theo mẫu:

~~~text
ansible-core==<version-da-kiem-thu>
kubernetes==<version-da-kiem-thu>
PyYAML==<version-da-kiem-thu>
boto3==<version-da-kiem-thu>
botocore==<version-da-kiem-thu>
~~~

Đây là **mẫu mô tả**, chưa phải file cho pip vì dấu ngoặc nhọn và tên phiên bản chưa được thay. Thực tế nên lưu **requirements có phiên bản hợp lệ hoặc lockfile**, được giải quyết phụ thuộc và thử trong CI. Không tự chọn đồng thời boto3/botocore các bản không tương thích; hãy dùng resolver và xác nhận với yêu cầu của **amazon.aws**.

### 3.2. Kiểm tra môi trường đã được cài

Sau khi tạo virtual environment và cài từ các requirements **đã điền phiên bản hợp lệ**, kiểm tra:

~~~bash
ansible-playbook --version
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s_info
ansible-doc -t module amazon.aws.ec2_instance_info

python -m pip show ansible-core kubernetes PyYAML boto3 botocore
python -c "import sys; print(sys.executable)"
~~~

Các lệnh **ansible-doc** giúp xem module đã cài có những options nào và yêu cầu SDK tương ứng. Nếu playbook sử dụng FQCN khác, kiểm tra đúng FQCN đó.

Đối với dự án, có thể ghi lại bộ phiên bản đã kiểm thử dưới dạng ma trận:

| Thành phần | Cần ghi | Bằng chứng |
| --- | --- | --- |
| Python | Phiên bản và interpreter path | **python --version**, **sys.executable** |
| ansible-core | Phiên bản cụ thể | **ansible-playbook --version** |
| Collections | Tên, version, nguồn cài | **ansible-galaxy collection list** |
| SDK | Package/version đã resolve | Lockfile, **pip show**, CI log |
| Nền tảng API | Cluster/Kubernetes version, cloud region, Docker API version | API read-only, báo cáo môi trường |
| Execution environment | Image digest/tag bất biến | Digest image và pipeline build |

Việc **pin version** giúp tái hiện môi trường nhưng không thay kiểm tra cập nhật bảo mật. Khi nâng phiên bản, cần thử lại module quan trọng, quyền API và quy trình cleanup.

## 4. Xác thực danh tính và đích môi trường trước khi thay đổi

Một playbook có thể gọi đúng API nhưng dùng sai tài khoản hoặc sai context. Vì thế, preflight phải xác định được **ai đang thực thi** và **thao tác sẽ đi đến đâu**.

### 4.1. Cloud: account, region và IAM

Với AWS, có thể kiểm tra danh tính bằng công cụ CLI đã được cấu hình trong môi trường đáng tin cậy:

~~~bash
aws sts get-caller-identity
aws configure list
~~~

Lệnh **get-caller-identity** giúp xác định account và ARN của principal hiện tại. **aws configure list** hỗ trợ tìm nguồn cấu hình CLI, nhưng không chứng minh bộ credential mà một module Ansible cụ thể đang dùng là giống hệt nếu môi trường và profile của module khác nhau. Kiểm tra **profile, region, biến môi trường và identity thực sự trong bước Ansible** khi cần.

Ví dụ một playbook chỉ đọc danh sách EC2 theo tag:

~~~yaml
---
- name: Truy vấn EC2 lab không thay đổi tài nguyên
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_region: "ap-southeast-1"

  tasks:
    - name: Kiểm tra vùng được phép trong lab
      ansible.builtin.assert:
        that:
          - lab_region == 'ap-southeast-1'

    - name: Xem instance đã gắn nhãn lab
      amazon.aws.ec2_instance_info:
        region: "{{ lab_region }}"
        filters:
          "tag:managed-by": "ansible-lab"
      register: lab_instances

    - name: Chỉ hiển thị số lượng instance tìm thấy
      ansible.builtin.debug:
        msg: "Lab instances: {{ lab_instances.instances | length }}"
~~~

Ví dụ chỉ thực hiện **read-only query**. Nó cần identity đọc được EC2 instances, SDK và collection AWS tương thích. Tài khoản, region và tag chỉ là giá trị minh họa; không sử dụng số lượng trả về để kết luận rằng không có tài nguyên lab ngoài bộ lọc.

**IAM least privilege:** tài khoản audit/read-only nên có quyền đọc phù hợp; tác vụ tạo/sửa/xóa dùng principal riêng, chỉ cấp action/resource/condition cần thiết. Một số action dạng **Describe** có đặc điểm phân quyền khác action tạo/xóa, nên phải thiết kế policy theo tài liệu AWS và ràng buộc thực tế của action đó. Không dùng quyền administrator chỉ để tránh lỗi AccessDenied trong lab.

### 4.2. Kubernetes: kubeconfig, context, namespace và RBAC

Đối với Kubernetes, xác định context trước khi dùng playbook:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl --context training-lab auth can-i get configmaps -n ansible-lab
kubectl --context training-lab auth can-i create configmaps -n ansible-lab
kubectl --context training-lab auth can-i delete configmaps -n ansible-lab
~~~

Các lệnh trên dùng **training-lab** và **ansible-lab** như tên minh họa; thay bằng context và namespace thật. **kubectl auth can-i** là một bước kiểm tra quyền hữu ích, nhưng kết quả có thể phụ thuộc danh tính, impersonation và các cơ chế authorization khác; thao tác thực tế vẫn có thể thất bại do admission policy, quota hoặc lỗi API.

Trong Kubernetes, tài khoản tạo **Namespace** có thể cần quyền ở phạm vi cluster. Để thực hành theo **least privilege**, nên nhờ nhóm quản trị tạo sẵn namespace lab, sau đó cấp cho người học quyền chỉ trên loại resource cần thao tác trong namespace đó.

Ví dụ **Role** minh họa để quản lý riêng ConfigMap trong namespace **ansible-lab**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ansible-lab-configmaps
  namespace: ansible-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "create", "patch", "update", "delete"]
~~~

Role mới chỉ định nghĩa **tập quyền**. Nó cần được liên kết bằng **RoleBinding** tới service account hoặc user cụ thể; việc cài một Role không tự cấp quyền cho bất kỳ identity nào. Khi dùng **kubeconfig**, cần chắc chắn tài khoản xác thực chính là đối tượng được cấp quyền. Không cấp quyền **secrets**, **pods/exec**, **namespaces/delete** hoặc **cluster-admin** nếu bài lab không sử dụng chúng.

### 4.3. Docker: API socket cũng là ranh giới đặc quyền

Đối với Docker, file socket như **/var/run/docker.sock** hoặc endpoint **DOCKER_HOST** có thể cấp khả năng điều khiển container, mount filesystem và chạy workload ở mức đặc quyền cao. Quyền truy cập Docker daemon thường tương đương với quyền rất mạnh trên máy Docker host.

Khi thực hành, cần xác định Docker endpoint, nhóm tài khoản được phép kết nối, cấu hình TLS cho daemon từ xa, network/volume được phép sử dụng và cách dọn container. Đừng mặc định rằng “container chỉ là lab” nên có thể gắn Docker socket production vào runner không tin cậy.

## 5. Thiết kế vòng đời cho tài nguyên thử nghiệm

Một tài nguyên lab cần có **điểm bắt đầu**, **điểm kiểm tra**, **ngày hết hạn** và **điểm kết thúc** có thể chứng minh được. Nếu chỉ tự động tạo mà không dọn, tài nguyên tồn đọng có thể phát sinh phí cloud, chiếm địa chỉ IP, quota, storage hoặc kéo dài rủi ro truy cập.

~~~mermaid
flowchart TD
    A[Xác định lab ID và chủ sở hữu] --> B[Kiểm tra identity, quyền, SDK và đích]
    B --> C{Preflight đạt?}
    C -- Không --> X[Dừng trước khi tạo]
    C -- Có --> D[Tạo resource gắn nhãn]
    D --> E[Kiểm tra resource và chức năng]
    E --> F[Thu bằng chứng đã che bí mật]
    F --> G[Cleanup đúng ID và phạm vi]
    G --> H{Resource đã biến mất?}
    H -- Không --> I[Báo tồn đọng, xử lý tiếp]
    H -- Có --> J[Ghi nhận lab hoàn tất]
~~~

Các nhãn/metadata tối thiểu nên có:

| Thuộc tính | Ví dụ | Lý do |
| --- | --- | --- |
| **managed-by** | ansible-lab | Nhận diện nguồn automation |
| **owner** | training-team | Có người hoặc nhóm chịu trách nhiệm |
| **environment** | lab | Tránh nhầm với production |
| **run-id** | lab-20261201-001 | Phân biệt nhiều lượt chạy |
| **expires-on** | 2026-12-08 | Hạn dọn resource |
| **purpose** | ansible-training | Kiểm toán nguyên nhân tạo |

Tag/label **expires-on** chỉ là metadata: **Kubernetes, Docker và đa số nền tảng cloud không tự xóa resource chỉ vì có tag đó**. Phải có job cleanup định kỳ hoặc quy trình xóa có kiểm soát, với quyền và danh sách resource được xác minh.

Khi tạo nhiều loại resource, ghi thêm quan hệ phụ thuộc để cleanup theo đúng thứ tự. Ví dụ cloud VM có volume, IP tĩnh, security group và snapshot; xóa VM không bảo đảm mọi tài nguyên liên quan và mọi khoản phí đã biến mất.

## 6. Ví dụ hoàn chỉnh: vòng đời ConfigMap trong Kubernetes lab

Phần thực hành sau sử dụng **ConfigMap chứa dữ liệu giả**, tránh tạo VM hay workload tính phí. **Namespace ansible-lab phải tồn tại trước**, do quản trị cluster chuẩn bị; principal chạy playbook chỉ cần quyền quản lý ConfigMap trong namespace. Ví dụ được thiết kế có thể lặp lại trên một lab cluster được phép.

### 6.1. Chuẩn bị SDK, context và cấu trúc project

Tệp project minh họa:

~~~text
cloud-container-lab/
├── requirements.yml
├── requirements-python.txt
├── create-and-verify.yml
└── cleanup.yml
~~~

Trên một môi trường shell Bash, dùng Python virtual environment để cài Ansible và SDK theo bộ phiên bản đã được tổ chức kiểm thử:

~~~bash
python3 -m venv .venv
source .venv/bin/activate

# Sau khi thay các placeholder bằng phiên bản được duyệt:
python -m pip install -r requirements-python.txt
ansible-galaxy collection install -r requirements.yml

ansible-playbook --version
ansible-doc -t module kubernetes.core.k8s
python -m pip show kubernetes PyYAML
~~~

Tệp **requirements-python.txt** là tệp đã được chuẩn bị và pin phiên bản, dựa trên mẫu ở mục 3; phải tạo tệp đó nếu dùng các lệnh cài đặt này. Trên Windows hoặc trong CI, cách kích hoạt virtual environment khác; nguyên tắc vẫn là chạy Ansible từ **cùng Python environment có SDK**.

Trước khi dùng playbook, chỉ định **một tệp kubeconfig của lab** cùng context được phê duyệt:

~~~bash
export KUBECONFIG="$HOME/.kube/training-lab.yaml"
kubectl --context training-lab get namespace ansible-lab
kubectl --context training-lab auth can-i create configmaps -n ansible-lab
~~~

**KUBECONFIG** trong ví dụ phải trỏ đến **một file hợp lệ** để tham số **kubeconfig** của module Kubernetes xử lý trực tiếp. Nếu hệ thống đang dùng chuỗi nhiều tệp kubeconfig, cần giải quyết lại theo quy trình của tool/collection trước khi truyền vào module. Không đưa kubeconfig chứa credential hoặc token vào Git.

### 6.2. Tạo và xác nhận một ConfigMap chỉ dành cho lab

Tạo **create-and-verify.yml**:

~~~yaml
---
- name: Tạo và xác nhận ConfigMap tạm thời
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_context: "training-lab"
    lab_namespace: "ansible-lab"
    lab_resource_name: "ansible-lab-marker-demo-001"
    lab_owner: "training-team"
    lab_expires_on: "2026-12-08"
    lab_kubeconfig: "{{ lookup('ansible.builtin.env', 'KUBECONFIG') }}"

  pre_tasks:
    - name: Chặn thao tác trên môi trường ngoài phạm vi lab
      ansible.builtin.assert:
        that:
          - lab_context == 'training-lab'
          - lab_namespace == 'ansible-lab'
          - lab_resource_name is match('^ansible-lab-[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$')
          - lab_resource_name | length <= 63
          - lab_kubeconfig | length > 0
        fail_msg: Context, namespace, resource name hoặc kubeconfig không hợp lệ.

    - name: Xác nhận kubeconfig tồn tại trên control node
      ansible.builtin.stat:
        path: "{{ lab_kubeconfig }}"
      register: kubeconfig_stat

    - name: Yêu cầu kubeconfig là file thực
      ansible.builtin.assert:
        that:
          - kubeconfig_stat.stat.exists
          - kubeconfig_stat.stat.isreg

  tasks:
    - name: Xem ConfigMap hiện có trước khi ghi
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: existing_configmap

    - name: Nếu resource đã có, phải đúng owner của lab
      ansible.builtin.assert:
        that:
          - existing_configmap.resources[0].metadata.labels.owner | default('') == lab_owner
          - existing_configmap.resources[0].metadata.labels['managed-by'] | default('') == 'ansible-lab'
        fail_msg: Resource tồn tại nhưng không thuộc phạm vi quản lý của bài lab.
      when: existing_configmap.resources | length > 0

    - name: Tạo hoặc cập nhật ConfigMap lab
      kubernetes.core.k8s:
        state: present
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
        definition:
          apiVersion: v1
          kind: ConfigMap
          metadata:
            name: "{{ lab_resource_name }}"
            namespace: "{{ lab_namespace }}"
            labels:
              managed-by: ansible-lab
              owner: "{{ lab_owner }}"
              environment: lab
              expires-on: "{{ lab_expires_on }}"
          data:
            purpose: ansible-training
            sample-value: non-secret-demo

    - name: Đọc lại resource từ Kubernetes API
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: created_configmap

    - name: Xác nhận dữ liệu và nhãn đúng
      ansible.builtin.assert:
        that:
          - created_configmap.resources | length == 1
          - created_configmap.resources[0].metadata.labels.owner == lab_owner
          - created_configmap.resources[0].metadata.labels['managed-by'] == 'ansible-lab'
          - created_configmap.resources[0].data.purpose == 'ansible-training'

    - name: Ghi kết quả không chứa credential
      ansible.builtin.debug:
        msg:
          context: "{{ lab_context }}"
          namespace: "{{ lab_namespace }}"
          resource: "{{ lab_resource_name }}"
          verified: true
~~~

Ví dụ tạo **một ConfigMap không chứa dữ liệu nhạy cảm**, trên context/namespace được chốt. Module **kubernetes.core.k8s_info** kiểm tra resource trước và sau; **kubernetes.core.k8s** áp dụng khai báo để tạo/cập nhật. Điều kiện về owner giúp tránh vô tình ghi đè một resource trùng tên mà không thuộc nhóm thực hành.

**Lưu ý bảo mật:** việc để context/namespace cố định trong ví dụ giúp dễ kiểm tra, nhưng không đủ chống lại một kubeconfig cố tình đặt sai hoặc một context cùng tên trỏ sang cluster khác. Trong sản xuất phải có cơ chế đối chiếu identity/cluster ID, review kubeconfig và chính sách cấp quyền độc lập.

### 6.3. Chạy và xác minh

~~~bash
ansible-playbook create-and-verify.yml --syntax-check
ansible-playbook create-and-verify.yml
kubectl --context training-lab -n ansible-lab \
  get configmap ansible-lab-marker-demo-001 \
  -o jsonpath='{.metadata.labels.owner}'
~~~

Giá trị kỳ vọng ở cuối là **training-team**. Nếu kubeconfig không tồn tại, kết nối cluster lỗi, SDK thiếu, namespace không tồn tại hoặc identity thiếu quyền, quy trình sẽ báo lỗi. Không tự nâng quyền lên cluster-admin để làm cho ví dụ chạy qua; cần sửa phụ thuộc hoặc cấp đúng phạm vi.

Chạy lại cùng playbook thông thường sẽ thấy resource đã có, trùng nhãn owner, và module **k8s** có thể xác nhận không cần thay đổi. Nếu nhãn hoặc dữ liệu bị chỉnh thủ công, playbook có thể cập nhật lại giá trị khai báo; điều này minh họa **idempotency** và quản lý trạng thái mong muốn, không có nghĩa được phép ghi đè tài nguyên của người khác.

## 7. Cleanup có guard và xác minh resource đã biến mất

Tạo **cleanup.yml**. Không đưa cleanup vào một khối **always** xóa toàn bộ tài nguyên bất kể tên/owner, vì khi lỗi xảy ra bạn cần giữ khả năng điều tra và tránh tác động nhầm ngoài phạm vi.

~~~yaml
---
- name: Dọn ConfigMap của lần thực hành
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_context: "training-lab"
    lab_namespace: "ansible-lab"
    lab_resource_name: "ansible-lab-marker-demo-001"
    lab_kubeconfig: "{{ lookup('ansible.builtin.env', 'KUBECONFIG') }}"
    lab_cleanup_confirm: false

  tasks:
    - name: Xác nhận được phép xóa đúng resource lab
      ansible.builtin.assert:
        that:
          - lab_cleanup_confirm | bool
          - lab_context == 'training-lab'
          - lab_namespace == 'ansible-lab'
          - lab_resource_name is match('^ansible-lab-[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$')
          - lab_resource_name | length <= 63
          - lab_kubeconfig | length > 0
        fail_msg: Cleanup chỉ được chạy sau khi xác nhận đúng lab.

    - name: Kiểm tra resource trước khi xóa
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: cleanup_target

    - name: Yêu cầu resource tồn tại và đúng owner
      ansible.builtin.assert:
        that:
          - cleanup_target.resources | length == 1
          - cleanup_target.resources[0].metadata.labels.owner | default('') == 'training-team'
          - cleanup_target.resources[0].metadata.labels['managed-by'] | default('') == 'ansible-lab'
        fail_msg: Không xóa resource vắng mặt hoặc không thuộc bài lab.

    - name: Xóa đúng một ConfigMap theo tên và namespace
      kubernetes.core.k8s:
        state: absent
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"

    - name: Đọc lại trạng thái sau cleanup
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: after_cleanup

    - name: Xác nhận resource đã biến mất
      ansible.builtin.assert:
        that:
          - after_cleanup.resources | length == 0
        fail_msg: Cleanup chưa hoàn tất; kiểm tra lại API và quyền xóa.
~~~

Chạy khi lab kết thúc:

~~~bash
ansible-playbook cleanup.yml \
  --extra-vars '{"lab_cleanup_confirm": true}'

kubectl --context training-lab -n ansible-lab \
  get configmap ansible-lab-marker-demo-001
~~~

Lệnh **kubectl get** cuối cùng dự kiến báo resource không còn tồn tại. Chỉ dùng một lệnh **get** riêng sau cleanup để xác minh, không dùng nó làm lý do xóa thêm namespace hoặc resource khác.

Trong production, quyền xóa phải được cấp cho principal được phê duyệt; tách principal tạo và dọn có thể phù hợp khi cần phân nhiệm. **Cleanup theo nhãn hàng loạt** chỉ nên thực hiện khi query đã hiển thị danh sách và kiểm chứng tất cả resource đều thuộc phạm vi được phép.

**Tài nguyên Kubernetes không luôn biến mất ngay lập tức.** Với Pod, Namespace, PVC hoặc tài nguyên có finalizer, xóa có thể chuyển sang trạng thái terminating, cần chờ và xác minh thực tế. ConfigMap trong ví dụ thường đơn giản hơn; nếu API trả kết quả bất thường, không được giả định đã dọn xong chỉ dựa vào task delete.

## 8. Quản lý chi phí, quota và tài nguyên cloud thật

ConfigMap là bài thực hành ít tốn tài nguyên, nhưng cloud VM, database, load balancer, IP tĩnh, storage hoặc Kubernetes workload thực có chi phí và phụ thuộc phức tạp hơn.

Với lab cloud, nên thiết lập trước:

| Nhóm kiểm soát | Câu hỏi bắt buộc |
| --- | --- |
| Ngân sách | Tổng chi phí và thời gian tối đa cho một lượt lab là bao nhiêu? |
| Region/account/project | Có đúng sandbox được cấp hay không? |
| Quota | Mức VM, storage, IP, load balancer còn đủ và được giới hạn? |
| Network | Resource có bị mở Internet, tạo public IP hoặc security rule rộng? |
| Dữ liệu | Có volume, snapshot, database hoặc secret cần lưu lại trước khi dọn? |
| Owner/TTL | Tài nguyên gắn owner/run-id/expires-on và có job cleanup thật không? |
| Phụ thuộc | Xóa theo thứ tự nào để không vướng hoặc bỏ sót resource? |
| Bằng chứng | Có manifest tạo/xóa, cost report hoặc inventory sau cleanup? |

Trên AWS, tag **expires-on** không tự kích hoạt xóa EC2. Trên Kubernetes, label **expires-on** cũng không tự thu gom resource. Một automation định kỳ có thể đọc tag và đề xuất/dọn resource quá hạn **sau khi kiểm tra account, owner, nguồn tạo, exemption và trạng thái phụ thuộc**. Không cho một rule có quyền xóa rộng dựa duy nhất vào chuỗi tag do bất kỳ ai có thể sửa.

Trong lab Docker, xóa container chưa chắc đã xóa volume dữ liệu, image cache hoặc network liên quan. Với Kubernetes, xóa namespace có thể xóa nhiều tài nguyên thuộc namespace, nhưng PV, external database, load balancer hoặc resource cluster-scoped có thể có vòng đời khác. Luôn kiểm tra đồ thị phụ thuộc và hành vi retention của từng nền tảng.

## 9. Kiểm tra trước, trong và sau khi chạy playbook

Có thể áp dụng một quy trình ba cổng cho mọi môi trường cloud/container.

### Cổng 1: preflight không thay đổi tài nguyên

- Xác định **identity**, account/project/region hoặc cluster/context/namespace.
- Xác nhận version **ansible-core, collection, Python SDK** và interpreter được sử dụng.
- Kiểm tra **RBAC/IAM** theo nhóm thao tác sắp thực hiện, không mặc định quyền admin.
- Kiểm tra tên resource, owner, nhãn, TTL, quota và dependency.
- Chạy **ansible-playbook --syntax-check**, kiểm tra inventory và review kế hoạch thay đổi.
- Khi API/module hỗ trợ check mode, dùng **--check** để bổ sung tín hiệu; không xem nó là mô phỏng đầy đủ mọi side effect.

### Cổng 2: tạo và xác minh

- Chạy trên **một resource canary** hoặc một namespace/sandbox được phép.
- Module trả thành công chưa đủ: gọi lại API để xác minh resource tồn tại, thuộc đúng owner, chứa cấu hình và thuộc đúng account/cluster.
- Ghi lại **run-id**, phiên bản automation, resource ID/UID, context và kết quả check.
- Nếu task xử lý secrets, dùng **no_log: true** và bảo vệ artifact/log CI.
- Không tự chuyển sang môi trường production nếu bước lab chưa đạt.

### Cổng 3: cleanup và đối chiếu

- Tìm đúng resource theo **ID/name + owner + environment**, tránh xóa theo nhãn quá rộng.
- Nếu có dữ liệu cần giữ, chụp snapshot hoặc xuất dữ liệu theo quy trình trước khi xóa.
- Thực hiện cleanup có guard; chờ nếu API xóa bất đồng bộ.
- Query lại để xác nhận resource thực sự không còn tồn tại.
- Kiểm tra các tài nguyên phụ như volume, IP, snapshot, log hoặc load balancer.
- Ghi trạng thái **cleaned**, **pending** hoặc **failed** với lý do và người chịu trách nhiệm.

### Biểu mẫu manifest tối thiểu

Có thể ghi một bản tóm tắt không chứa credential như sau:

~~~yaml
---
lab_run_id: "lab-20261201-001"
owner: "training-team"
environment: "lab"
platform: "kubernetes"
context: "training-lab"
namespace: "ansible-lab"
resource_kind: "ConfigMap"
resource_name: "ansible-lab-marker-demo-001"
expires_on: "2026-12-08"
automation_revision: "REPLACE_WITH_GIT_COMMIT"
create_verification: "passed"
cleanup_verification: "passed"
~~~

Dòng Git commit là placeholder, cần thay bằng revision thực của playbook/collection configuration trước khi lưu bằng chứng chính thức. Manifest không được chứa kubeconfig, access token, mật khẩu Vault hoặc body API nhạy cảm.

## 10. Xử lý sự cố theo đúng lớp nguyên nhân

| Hiện tượng | Nguyên nhân hay gặp | Hướng kiểm tra |
| --- | --- | --- |
| **couldn't resolve module/action** | Collection chưa cài hoặc FQCN sai | Collection list, ansible-doc, execution environment |
| **No module named kubernetes/boto3** | SDK thiếu trong Python thực thi module | ansible_playbook_python, pip show, interpreter của delegated host |
| Có thư viện nhưng module vẫn lỗi import | Version collection/SDK xung đột hoặc môi trường Python khác | Lockfile, package versions, kiểm thử cùng runner |
| HTTP 401 / Unauthenticated | Token/credential sai hoặc hết hạn | Kiểm tra cơ chế xác thực, nguồn credential, clock khi phù hợp |
| HTTP 403 / AccessDenied | IAM/RBAC không đủ hoặc deny bởi policy | Identity thực tế, policy/resource/namespace, admission |
| Resource tạo ở nhầm nơi | Context, region, account hoặc project sai | Preflight identity và đích trước task ghi |
| Resource không tạo được vì quota | Giới hạn resource/namespace hoặc policy của môi trường | Quota và sự kiện API, không tự mở quota rộng |
| Chạy lại làm thay đổi liên tục | Biến động metadata, timestamp hoặc module có hành vi khác | Kiểm tra idempotency và thuộc tính bị thay đổi |
| Resource không xóa được | Thiếu delete, finalizer, volume phụ hoặc API async | Kiểm tra quyền, owner, dependents và trạng thái thực |
| Dọn xong nhưng vẫn còn phí | IP/volume/snapshot/load balancer tồn đọng | Liệt kê resource liên quan và cost report |
| Kubeconfig bị commit lên Git | Secret vô tình đi vào repo/log | Thu hồi/rotate credential và xử lý lịch sử theo chính sách |
| Label có expires-on nhưng resource vẫn tồn tại | Không có controller/job cleanup | Bổ sung lịch dọn và xác minh sau xóa |

**Đừng sửa lỗi bằng cách mở rộng quyền bừa bãi.** Nếu cần quyền cao hơn, phải xác định action nào thực sự cần, resource nào chịu tác động và vì sao principal hiện tại không được phép. Nâng quyền không giải quyết lỗi SDK, context hoặc kế hoạch vòng đời.

## 11. Bài tập thực hành

**Bài 1 – Xác định nơi cài SDK.** Một playbook chạy **amazon.aws.ec2_instance_info** với **hosts: localhost** nhưng báo thiếu boto3. SDK đã được cài trên một EC2 instance. Giải thích vì sao vẫn lỗi và cách xác định Python interpreter phải cài SDK.

**Bài 2 – Đọc ma trận dependency.** Một runner có ansible-core, kubernetes.core và Python Kubernetes SDK ở các phiên bản khác nhau giữa dev và CI. Thiết kế bảng ghi version, phương thức pin, cách xác minh và điều kiện coi một bộ phiên bản đã được hỗ trợ.

**Bài 3 – Quyền tối thiểu.** Người học chỉ cần tạo/xem/xóa ConfigMap trong namespace **ansible-lab**. Viết Role/RoleBinding phù hợp, giải thích vì sao không cần **cluster-admin** và vì sao quyền tạo Namespace khác quyền tạo ConfigMap trong namespace.

**Bài 4 – Phát hiện nhầm môi trường.** Kubeconfig hiện trỏ sang context production nhưng playbook có biến **lab_namespace: ansible-lab**. Đề xuất những kiểm tra cần thêm trước khi thực hiện bất kỳ task **state: present** nào.

**Bài 5 – Idempotency và ownership.** Một ConfigMap tên **ansible-lab-marker-demo-001** đã tồn tại với label **owner: another-team**. Dự đoán kết quả của **create-and-verify.yml**, giải thích vì sao không nên ghi đè dù có quyền update.

**Bài 6 – Cleanup.** Sau khi xóa container thử nghiệm, vẫn còn volume 10 GiB và IP được cấp riêng. Hãy lập checklist xác nhận đã dọn hết tài nguyên có chi phí, với guard ngăn xóa nhầm tài nguyên chung.

**Bài 7 – Secrets.** Một automation in toàn bộ kubeconfig và response API vào log để debug lỗi 403. Nêu rủi ro, cách xác định thiếu quyền mà không lộ token và cách sử dụng Vault/secret manager an toàn hơn.

**Bài 8 – TTL.** Tài nguyên cloud có tag **expires-on=2026-12-08** nhưng đến ngày hết hạn vẫn chưa biến mất. Hãy giải thích vì sao và thiết kế một quy trình kiểm tra resource quá hạn, owner, exemptions, dry run, thao tác dọn và hậu kiểm.

## 12. Ghi nhớ khi quản lý cloud và container bằng Ansible

- **SDK phải có ở nơi module thực thi.** Với API cloud/Kubernetes thường là control node hoặc execution environment; xác định interpreter rồi mới cài dependency.
- **Pin và kiểm thử đồng thời ansible-core, collections và Python SDK.** Đừng xem import thành công là đủ để cam kết tương thích với mọi API/platform.
- **Kiểm tra danh tính và đích thực sự trước khi ghi.** Account/region, kubeconfig/context/namespace, IAM/RBAC và Docker endpoint là những ranh giới quan trọng.
- **Least privilege là mặc định.** Dùng read-only principal để khám phá, chỉ cấp quyền tạo/xóa đúng resource cần thiết cho lượt thực hành.
- **Tài nguyên lab phải có owner, run-id và hạn dọn.** Tag/label TTL không tự xóa tài nguyên; cần cleanup job hoặc quy trình vận hành thật.
- **Kiểm chứng cả ba giai đoạn:** preflight, xác nhận sau tạo và xác nhận sau xóa. Task Ansible báo thành công chưa đồng nghĩa API hoặc chi phí đã về trạng thái mong muốn.
- **Giữ secrets ngoài Git, manifest và log.** Áp dụng Vault/secret manager, kiểm soát artifact và vòng đời credential.

Khi các bước này được chuẩn hóa, Ansible có thể quản lý hạ tầng cloud và container nhất quán giữa các môi trường, tái hiện được các bài thử nghiệm và giảm rủi ro phát sinh từ SDK, đặc quyền quá rộng hoặc tài nguyên tồn đọng.
