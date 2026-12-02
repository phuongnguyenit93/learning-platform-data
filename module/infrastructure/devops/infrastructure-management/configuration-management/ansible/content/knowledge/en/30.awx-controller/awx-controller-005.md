# Tạo job template với playbook và execution environment

> **Chương:** AWX và Controller  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible: inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault, kiểm tra thay đổi và vận hành nhiều máy nhất quán.

## 1. Tình huống: biến playbook thành công việc có thể chạy và kiểm soát

Một nhóm DevOps đã có repository chứa playbook cấu hình Linux và role triển khai ứng dụng. Trên laptop của tác giả, lệnh `ansible-playbook -i inventory ...` chạy thành công. Tuy nhiên, khi nhiều người cùng vận hành, nhóm cần trả lời các câu hỏi:

- Ai được phép chạy playbook, trên những máy nào, bằng tài khoản nào?
- Người chạy có chọn đúng phiên bản mã nguồn, collection và thư viện Python không?
- Kết nối SSH/WinRM và mật khẩu Vault được cấp như thế nào mà không lộ vào Git?
- Có thể chạy thử ở một host canary, xem log và xác nhận trước khi mở rộng không?
- Có lưu được lịch sử công việc để điều tra lỗi hoặc thực hiện lại một lượt triển khai không?

**AWX** là dự án điều phối Ansible với giao diện web và API; **Red Hat Ansible Automation Controller** là thành phần controller thương mại trong Ansible Automation Platform. Các phiên bản và nhãn UI có thể khác nhau, nhưng cùng áp dụng mô hình **Project → Inventory → Credentials + Execution Environment → Job Template → Job**.

**Job Template** là bản khai báo *cách chạy một playbook*: sử dụng project nào, inventory nào, playbook nào, execution environment (EE) nào, credential nào và các tùy chọn thực thi ra sao. Mỗi lần bấm **Launch**, controller tạo ra một **Job** cụ thể với trạng thái, log, thời gian và kết quả riêng.

> **Điểm mấu chốt:** Job Template không phải bản thân playbook, cũng không phải container image. Nó **liên kết** mã automation với môi trường thực thi, danh sách máy và quyền truy cập để những người được ủy quyền chạy công việc một cách nhất quán.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Organization, Project, Inventory, Credential, Execution Environment, Job Template và Job.
2. Chuẩn bị playbook trong source control và một EE image chứa dependency cần thiết.
3. Tạo Job Template bằng giao diện AWX/Controller, chọn đúng Project, Inventory, Playbook và EE.
4. Gắn Machine Credential, Vault Credential hoặc cloud credential theo đúng mục đích.
5. Chạy thử read-only, dùng giới hạn host/canary và check mode cho task thay đổi.
6. Đọc kết quả Job, xác định SCM revision, host được chọn, trạng thái `changed` và nguyên nhân lỗi.
7. Quản lý RBAC, biến đầu vào, prompt-on-launch, logs và quyền tối thiểu.
8. Hiểu cách quản lý Job Template theo kiểu khai báo qua collection `awx.awx` khi quy mô hệ thống tăng.

## 2. Hiểu đối tượng của AWX/Controller trước khi tạo Template

~~~mermaid
flowchart TD
    ORG["Organization / Team / RBAC"] --> PROJECT["Project\nGit repository + SCM revision"]
    ORG --> INVENTORY["Inventory\nHosts, groups, sources"]
    ORG --> CREDS["Credentials\nMachine, Vault, cloud, SCM"]
    IMAGE["Execution Environment\nContainer image + dependencies"] --> JT["Job Template"]
    PROJECT --> JT
    INVENTORY --> JT
    CREDS --> JT
    JT -->|"Launch"| JOB["Job cụ thể\nTrạng thái + Job Events + logs"]
    JOB --> HOSTS["Managed nodes / cloud APIs"]
~~~

| Đối tượng | Vai trò chính | Ví dụ |
|---|---|---|
| **Organization** | Phân tách phạm vi sở hữu và cấp quyền trong controller | `Platform Engineering` |
| **Project** | Liên kết mã Ansible với repository SCM hoặc nguồn project khác được cho phép | `infra-config` từ Git |
| **Inventory** | Tập hợp host, group, biến inventory hoặc dynamic inventory sources | `Linux Lab` |
| **Credential** | Cấp danh tính/kênh xác thực cho SCM, host, Vault hoặc cloud | `Linux Lab SSH`, `Lab Vault` |
| **Execution Environment (EE)** | Container image chứa Ansible, collections, Python SDK và tiện ích điều khiển | `platform-ee-linux:1.0` |
| **Job Template** | Cấu hình tái sử dụng để gọi một playbook với các đối tượng trên | `Verify Linux - Lab` |
| **Job** | Một lần thực thi cụ thể của Job Template | Job ID, trạng thái, output, thời gian |
| **Schedule/Workflow** | Đặt lịch hoặc phối hợp nhiều công việc và điều kiện | Kiểm tra định kỳ, approval rồi deploy |

**Quan hệ một-nhiều:** Một Project có thể chứa nhiều playbook; một EE phục vụ nhiều Job Template; một Job Template có thể được Launch nhiều lần và tạo ra nhiều Job. Không cần nhân bản repository cho từng host.

### 2.1. Project khác với Inventory

**Project** trả lời: “Lấy mã playbook/role từ đâu?”. **Inventory** trả lời: “Chạy trên host nào?”. Trong AWX, Inventory có thể được nhập thủ công hoặc đồng bộ từ một nguồn động; không được giả định rằng mọi file inventory trong Git sẽ tự trở thành đối tượng Inventory của AWX.

Ví dụ playbook khai báo `hosts: linux_lab` nhưng Inventory được chọn trong Job Template không có group `linux_lab`. Controller có thể báo “no hosts matched” dù Git Project và EE đều hợp lệ. Vì vậy cần kiểm tra cả **tên group trong playbook** và **các host thuộc inventory mà job thực sự sử dụng**.

### 2.2. Project, Job Template và Job khác nhau ở thời điểm nào?

- **Project:** đại diện mã nguồn được đồng bộ từ SCM, có thể ghi lại trạng thái/lần đồng bộ và revision.
- **Job Template:** lưu lựa chọn playbook, inventory, EE, credentials và cấu hình cho các lần chạy sau.
- **Job:** là ảnh chụp cấu hình có hiệu lực của một lượt thực thi cụ thể và trạng thái thực hiện. Job có thể thành công hoặc thất bại mà không làm thay đổi định nghĩa Job Template.

Cần kiểm tra **SCM revision của Job**, không chỉ tên branch trong Project, khi muốn biết một job đã chạy từ mã nguồn nào.

## 3. Ví dụ xuyên suốt: kiểm tra host Linux trước khi cấu hình

Giả sử nhóm muốn tạo Job Template **Verify Linux - Lab** để kiểm tra kết nối đến các máy Linux qua SSH, rồi tạo một template riêng cho tác vụ thay đổi cấu hình.

Ví dụ repository:

~~~text
infra-config/
├── playbooks/
│   ├── verify-linux.yml
│   └── prepare-app-dir.yml
├── roles/
│   └── app_config/
│       ├── defaults/
│       └── tasks/
└── collections/
    └── requirements.yml
~~~

Repository này được đồng bộ thành **Project `infra-config`** trong AWX. Hai playbook nằm tương đối so với thư mục gốc của Project: `playbooks/verify-linux.yml` và `playbooks/prepare-app-dir.yml`.

### 3.1. Playbook kiểm tra chỉ đọc

~~~yaml
# playbooks/verify-linux.yml
---
- name: Kiểm tra máy Linux trong lab
  hosts: linux_lab
  gather_facts: false

  tasks:
    - name: Xác minh Ansible chạy được module trên host
      ansible.builtin.ping:

    - name: Đọc danh tính đang thực thi task
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      register: remote_user
      changed_when: false

    - name: Hiển thị thông tin kiểm tra không nhạy cảm
      ansible.builtin.debug:
        msg:
          - "Inventory host: {{ inventory_hostname }}"
          - "User thực thi: {{ remote_user.stdout }}"
~~~

`ansible.builtin.ping` **không phải ICMP ping**; nó xác minh Ansible kết nối và có thể thực thi module trên máy Linux, thường cần Python phù hợp ở managed node. Task `id -un` là read-only nên đặt `changed_when: false`.

Bài thử này không cài gói, không ghi file và không khởi động service. Nó rất phù hợp cho **Job Template đầu tiên** vì phân biệt lỗi kết nối/credential với lỗi cấu hình ứng dụng.

### 3.2. Một playbook thay đổi cấu hình để dùng ở giai đoạn sau

~~~yaml
# playbooks/prepare-app-dir.yml
---
- name: Tạo thư mục ứng dụng có kiểm soát
  hosts: linux_lab
  gather_facts: false
  become: true

  tasks:
    - name: Bảo đảm thư mục ứng dụng tồn tại
      ansible.builtin.file:
        path: /opt/demo-app
        state: directory
        owner: root
        group: root
        mode: "0755"
~~~

Đây là ví dụ task khai báo có tính idempotent: lần đầu có thể tạo thư mục; các lần sau với cùng trạng thái phải không cần tạo lại. Nó **có thay đổi máy đích**, do đó chỉ dùng sau khi đã xác minh nhóm host, quyền nâng đặc quyền và quy trình phê duyệt.

**Không nhét hai playbook vào cùng một nút Launch.** Một Job Template chuẩn chọn **một playbook**. Nhóm có thể tạo một template riêng cho `prepare-app-dir.yml`, hoặc dùng Workflow Job Template để phối hợp nhiều template.

### 3.3. Inventory tương ứng

Trong AWX, người quản trị tạo Inventory `Linux Lab` và group `linux_lab` có các host:

~~~yaml
# Minh họa nội dung inventory tương đương
all:
  children:
    linux_lab:
      hosts:
        lab-web-01.example.net:
        lab-web-02.example.net:
~~~

Hostname là ví dụ. Nếu nhóm sử dụng dynamic inventory, phải đồng bộ inventory source và kiểm tra tập host được tạo ra. Không dùng Inventory production cho bài lab.

Tên group `linux_lab` trong Inventory phải khớp biểu thức `hosts: linux_lab` trong hai playbook. Khi người dùng chọn `Limit: lab-web-01.example.net`, job chỉ chạy trên giao của playbook host pattern, Inventory được chọn và Limit được áp dụng.

## 4. Chuẩn bị Execution Environment có thể tái lập

### 4.1. EE là gì trong một Job Template?

EE là **container image dùng để chạy Ansible**. Nó thường gồm các thành phần:

- `ansible-core`/Ansible Runner tương thích với controller.
- Collections được dùng bởi playbook và các plugin kết nối/inventory.
- Python packages như `boto3`, `pywinrm` hoặc `jmespath` khi module cần.
- OS packages và công cụ như SSH client, Git hoặc thư viện hệ thống phù hợp.

**EE không phải container chạy ứng dụng `demo-app`** trên máy đích. Controller dùng EE để điều phối các task. Một task Linux chạy từ xa vẫn cần điều kiện trên managed node, ví dụ Python interpreter và quyền truy cập filesystem.

Nếu dùng cloud module `amazon.aws.ec2_instance_info` với `hosts: localhost`, AWS SDK thường cần có trong EE. Nếu dùng WinRM để quản lý Windows, `pywinrm` cần ở EE còn PowerShell/WinRM endpoint ở Windows host.

### 4.2. Chọn image đã được kiểm thử

Ví dụ đội Platform đã phát hành image:

~~~text
registry.example.net/automation/platform-linux-ee:1.0
~~~

Đây chỉ là **tên image minh họa**, không phải registry có thể truy cập mặc định. Trong môi trường thật, ưu tiên image có nguồn đáng tin cậy, được quản trị, quét lỗ hổng và kiểm thử tương thích. Lý tưởng là lưu và sử dụng image theo **digest bất biến**:

~~~text
registry.example.net/automation/platform-linux-ee@sha256:<DIGEST_THAT_WAS_VERIFIED>
~~~

Phần trong ngoặc nhọn là placeholder, **không phải digest hợp lệ để sao chép chạy**. Tag `:1.0` có thể bị ghi đè; digest xác định nội dung image đã phát hành. Chọn platform/architecture đúng với execution node sẽ chạy job.

### 4.3. Khi tự xây EE bằng Ansible Builder

Một definition tham khảo theo schema Builder v3:

~~~yaml
# execution-environment.yml (nguồn xây EE, không phải Job Template)
---
version: 3

images:
  base_image:
    name: registry.example.net/automation/base-ee:approved

dependencies:
  galaxy: collections/requirements.yml
  python:
    - jmespath

# Các package/phiên bản ansible-core, runner, Python và OS
# cần được khóa phù hợp bởi image nền hoặc definition của nhóm.
~~~

Image nền nội bộ trong ví dụ phải tồn tại và chứa môi trường thích hợp; đoạn này không phải công thức production hoàn chỉnh. Nhóm cần khóa các phiên bản Ansible, Python, collection, SDK và base image, rồi xác minh bằng smoke test. Với bộ Builder v3, một cách xây image mẫu là:

~~~bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/platform-linux-ee:test \
  --container-runtime podman
~~~

Sau khi kiểm tra image, nhóm được ủy quyền đẩy image lên registry và cấu hình controller dùng image đã phát hành. **Job Template không tự build EE** từ `execution-environment.yml` mỗi lần chạy.

### 4.4. Kiểm tra trước khi đăng ký EE

Kiểm chứng tối thiểu trên môi trường có quyền chạy container:

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/platform-linux-ee:test \
  -c 'ansible --version && ansible-galaxy collection list'
~~~

Với image dùng cho AWS/Windows, có thể thêm kiểm tra import SDK và tài liệu module FQCN. Đừng cài thư viện thủ công vào container đang chạy rồi cho rằng đã sửa image: lần chạy sau tạo container mới sẽ mất thay đổi. Sửa **definition**, rebuild, kiểm thử và phát hành digest mới.

## 5. Chuẩn bị các đối tượng trong Controller theo thứ tự

Một thứ tự thực tế để tránh chọn thiếu dữ liệu khi tạo Job Template:

~~~mermaid
flowchart TD
    A["Organization và RBAC"] --> B["Execution Environment: image registry"]
    B --> C["Credential lấy source code (nếu repo private)"]
    C --> D["Project: SCM + update"]
    D --> E["Inventory + groups + hosts"]
    E --> F["Machine/Vault/Cloud Credentials"]
    F --> G["Job Template: chọn project/playbook/inventory/EE"]
    G --> H["Launch read-only trên canary"]
    H --> I["Review, mở rộng hoặc tạo template thay đổi riêng"]
~~~

Trên giao diện AWX/Automation Controller, menu và cách trình bày có thể khác nhau theo phiên bản. Các nhóm chức năng phổ biến là **Resources / Projects / Inventories / Credentials / Templates / Execution Environments**. Khi thao tác, tìm chức năng tương ứng thay vì phụ thuộc tuyệt đối vào tên menu của một bản UI.

### 5.1. Organization và quyền của người tạo

Ví dụ có Organization `Platform Engineering`. Người quản trị cấp quyền quản lý Project, Inventory, Credentials, EE và Job Template cho nhóm tương ứng. Một người chỉ được phép **Launch** job không nhất thiết được phép sửa template, xem bí mật hoặc gắn credential mới.

Trước khi tạo Template, cần xác định:

- Ai sở hữu Project và chịu trách nhiệm review mã playbook?
- Ai quản lý Inventory và danh sách host được phép thay đổi?
- Ai cấp/thu hồi Machine và Vault credentials?
- Ai được chỉnh Job Template, ai chỉ được launch, ai được xem kết quả?
- Những tài nguyên nào thuộc lab, staging, production?

Tách organization/team và role theo chức năng để tránh việc bất kỳ thành viên nào cũng có quyền sửa template production hoặc chạy job với credential rộng.

### 5.2. Đăng ký Execution Environment

Trong phần quản lý **Execution Environments**, tạo một EE mới với thông tin:

| Thuộc tính | Giá trị minh họa |
|---|---|
| **Name** | `platform-linux-ee-1.0` |
| **Image** | `registry.example.net/automation/platform-linux-ee:1.0` hoặc digest đã xác minh |
| **Organization** | `Platform Engineering` nếu controller hỗ trợ phạm vi này |
| **Pull policy** | Theo chiến lược registry/cache đã được phê duyệt |
| **Registry credential** | Credential chỉ để pull image private, nếu cần |

**Registry credential khác Machine credential.** Credential dùng pull image cho execution node không tự cấp SSH vào host Linux. Nếu một node không thể pull image do TLS, DNS hoặc authentication, job có thể thất bại **trước khi playbook chạy**.

Chọn EE trực tiếp trên Job Template khi nhóm cần thể hiện rõ dependency được sử dụng. Một số controller có thể kế thừa EE mặc định ở cấp tổ chức, Project hoặc cấu hình toàn cục; kế thừa làm tiện vận hành nhưng cần kiểm tra **EE hiệu lực của Job** để bảo đảm tái lập.

### 5.3. Tạo Project từ repository Git

Trong **Projects**, tạo:

~~~text
Name:           infra-config
Organization:   Platform Engineering
Source Control: Git
Source URL:     https://git.example.net/platform/infra-config.git
SCM Credential: <chỉ khi repo cần xác thực>
Branch/Tag:     <release hoặc nhánh được quản trị>
~~~

Đây là các giá trị minh họa. Khi lưu, **Sync** Project và kiểm tra trạng thái cập nhật trước khi tạo Template. Controller cần đọc được playbook `playbooks/verify-linux.yml` tại revision đã đồng bộ.

Một Project Sync bị lỗi có thể do repository URL sai, credential Git thiếu quyền, TLS CA không tin cậy, nhánh không tồn tại hoặc dependency không tải được. Không khắc phục bằng cách đặt SSH private key Git trực tiếp trong repository.

**Tính tái lập:** nếu Project luôn lấy đầu nhánh `main` ở mỗi lần Launch, các lần chạy cùng Job Template có thể dùng những commit khác nhau. Với môi trường quan trọng, dùng quy trình release/nhánh hoặc tag được bảo vệ, ghi rõ **SCM revision trong Job Details** và thiết lập chính sách cập nhật Project phù hợp.

### 5.4. Tạo Inventory và group host

Trong **Inventories**, tạo `Linux Lab` thuộc organization tương ứng. Tạo group `linux_lab` và hai host minh họa. Nếu dùng dynamic inventory source, Sync trước và kiểm tra các host thực tế.

Với playbook `hosts: linux_lab`, khi group rỗng hoặc không tồn tại, Job không có host để chạy. Điều này khác với SSH thất bại: ở lỗi không khớp host, playbook chưa thử kết nối tới bất kỳ managed node nào.

Tránh lưu `ansible_password` bản rõ trong biến inventory; đặt thông tin xác thực ở Credential. Các biến không nhạy cảm như `ansible_python_interpreter`, `app_env` hoặc cổng dịch vụ có thể đặt ở group/host vars khi cần và phải kiểm soát ưu tiên biến.

### 5.5. Tạo Machine Credential

Trong **Credentials**, tạo credential loại **Machine** cho máy Linux lab:

~~~text
Name:        Linux Lab SSH
Type:        Machine
Username:    automation
SSH key:     <được nhập bằng cơ chế bí mật của controller>
Privilege escalation: chỉ cấu hình nếu task thực sự cần
~~~

SSH private key, passphrase và become password nếu có được lưu trong hệ thống credential của controller; không đặt trong `verify-linux.yml` hay `group_vars` bản rõ.

Một số tác vụ đọc như `ansible.builtin.ping` không cần `become`. Playbook `prepare-app-dir.yml` dùng `become: true` sẽ cần tài khoản được ủy quyền nâng quyền và chính sách sudo phù hợp trên managed node.

### 5.6. Thêm Vault Credential hoặc cloud credential khi cần

Nếu Project chứa file mã hóa bằng Ansible Vault, tạo **Vault Credential** theo Vault ID và password source phù hợp. Controller cấp mật khẩu để Ansible mở file Vault trong Job; mật khẩu Vault **khác với** mật khẩu SSH hoặc secret của ứng dụng chứa bên trong tệp Vault.

Nếu playbook cần gọi AWS API, dùng cloud credential/workload identity theo mô hình controller hỗ trợ và giới hạn IAM role tương ứng. Không cấp credential Administrator cloud cho Job Template chỉ cần kiểm tra SSH.

**Không phải mọi Job Template cần nhiều credential.** Bài thử `verify-linux.yml` chỉ cần Machine Credential, trừ khi inventory hoặc project có cơ chế đặc thù yêu cầu nguồn xác thực khác.

## 6. Tạo Job Template trên giao diện AWX/Controller

Sau khi Project đã Sync, Inventory có host, EE truy cập được và Credential đã sẵn sàng, vào **Templates → Add → Job Template** (tên thao tác có thể thay đổi theo bản UI). Điền các trường theo mẫu:

| Trường trong Job Template | Giá trị minh họa | Mục đích |
|---|---|---|
| **Name** | `Verify Linux - Lab` | Tên công việc rõ môi trường và nhiệm vụ |
| **Job Type** | `Run` | Thực thi playbook kiểm tra read-only |
| **Organization** | `Platform Engineering` nếu hiện trường này | Phạm vi quản trị |
| **Inventory** | `Linux Lab` | Danh sách host được phép chọn |
| **Project** | `infra-config` | Nguồn playbook từ Git |
| **Playbook** | `playbooks/verify-linux.yml` | Một playbook cụ thể trong Project |
| **Execution Environment** | `platform-linux-ee-1.0` | Image Ansible đã kiểm thử |
| **Credentials** | `Linux Lab SSH` | Xác thực tới máy Linux |
| **Limit** | `lab-web-01.example.net` | Chạy trên một canary trước |
| **Verbosity** | `0` hoặc `1` khi thử | Giảm output và nguy cơ log nhạy cảm |
| **Job Tags/Skip Tags** | Để trống cho bài này | Chỉ lọc task khi playbook có tag rõ |
| **Extra Variables** | Không cần cho `verify-linux.yml` | Chỉ thêm biến có hợp đồng rõ |
| **Timeout/Forks** | Theo chính sách lab | Kiểm soát thời gian và mức song song |

Ở bản controller không có trường Organization trực tiếp trong form Job Template, quan hệ tổ chức có thể được suy từ Project/Inventory hoặc chính sách của hệ thống. Tên field và thứ tự form thay đổi theo phiên bản; nguyên tắc là **Job phải có đúng Project, Inventory, Playbook, EE và Credential cần thiết**.

### 6.1. Một lần Launch thực sự dùng những gì?

Giả sử có ba lớp chọn host:

~~~text
Playbook hosts:        linux_lab
Inventory Linux Lab:   lab-web-01, lab-web-02
Template Limit:        lab-web-01

Kết quả: chỉ lab-web-01 thuộc tập host được chạy.
~~~

`Limit` làm giảm host được chọn **trong phạm vi inventory và playbook**, không tự tạo quyền truy cập host hoặc cho phép tác vụ chạy ngoài inventory. Đối với production, đặt Limit cụ thể và quy trình phê duyệt trước khi mở rộng.

### 6.2. Job Type: Run và Check

- **Run:** gọi playbook thực sự; task có thể thay đổi hệ thống nếu module và quyền cho phép.
- **Check:** yêu cầu Ansible mô phỏng thay đổi theo check mode. Các module không hỗ trợ đầy đủ check mode có thể bỏ qua hoặc cho kết quả không phản ánh hoàn toàn lúc chạy thật.

Một Job Template có thể dùng `Job Type: Check` cho giai đoạn xem trước; sau khi review, nên có cơ chế vận hành rõ để chạy thật, chẳng hạn Template `Run` riêng hoặc thay đổi Job Type theo quy trình được phép.

**Job Type Check không thay thế kiểm tra an toàn trên canary.** Có module cần kết nối, đọc dữ liệu từ host hoặc cloud API; log vẫn có thể chứa thông tin nhạy cảm. Nếu bật diff hoặc verbosity cao, cần xem xét nguồn secret và `no_log`.

### 6.3. Prompt on Launch và Survey

Một số trường có thể được phép **Prompt on Launch**: Inventory, Credentials, Limit, Extra Variables, Tags hoặc Job Type tùy chức năng và phiên bản. Không nên bật tất cả vì nó làm thay đổi bản hợp đồng của Job Template ở mỗi lượt.

Ví dụ khi nhóm muốn người vận hành chọn môi trường:

~~~yaml
# Extra Variables minh họa cho playbook có hỗ trợ biến này
app_environment: staging
app_release: "2026.12.01"
~~~

Trong bài `verify-linux.yml`, các biến trên **chưa được sử dụng**. Không thêm biến chỉ để làm đẹp UI. Nếu dùng Survey, khai báo câu hỏi, kiểu dữ liệu, choices, required và mặc định phù hợp; validate lại trong playbook/role bằng `assert` khi có thể.

**Bảo mật Prompt:** Extra Vars có độ ưu tiên cao trong Ansible và có thể ghi đè biến từ inventory/role. Hạn chế ai được cung cấp Extra Vars, không cho tùy ý đổi các biến nguy hiểm như đường dẫn xóa, endpoint production hoặc user quản trị. Cần xem xét vai trò/permission của người Launch và thiết kế hợp đồng đầu vào chặt chẽ.

### 6.4. Tags, forks và concurrency

`Job Tags`/`Skip Tags` chỉ có ý nghĩa khi task/role được gắn tag có chủ đích. Nếu tất cả task không được gắn tag, nhập tag tùy tiện có thể làm Job chạy ít hoặc không chạy task mong đợi.

`Forks` kiểm soát số host Ansible xử lý song song; mức quá cao có thể gây áp lực SSH, API hoặc dịch vụ đích. Một số controller còn có tùy chọn concurrent jobs, instance groups hoặc job slicing; đây là các khía cạnh nâng cao, phải dựa trên khả năng execution node và giới hạn quyền/tài nguyên. Đừng tăng concurrency để khắc phục lỗi kết nối.

## 7. Chạy thử Job Template theo từng vòng

### 7.1. Vòng đầu: read-only trên canary

Thực hiện:

1. Kiểm tra Project Sync báo thành công, đúng Git source/branch/revision.
2. Kiểm tra Inventory có group `linux_lab` và `lab-web-01.example.net`.
3. Kiểm tra Machine Credential `Linux Lab SSH` thuộc lab.
4. Kiểm tra Job Template chọn đúng EE và Playbook `verify-linux.yml`.
5. Bấm **Launch** và nhập Limit/biến nếu được phép prompt, rồi xác nhận phạm vi.
6. Mở Job mới trong danh sách Jobs để xem status và stdout/events.

Kết quả mong đợi trên canary:

~~~text
TASK [Xác minh Ansible chạy được module trên host] ******
ok: [lab-web-01.example.net]

TASK [Đọc danh tính đang thực thi task] *****************
ok: [lab-web-01.example.net]

PLAY RECAP **********************************************
lab-web-01.example.net : ok=3 changed=0 unreachable=0 failed=0
~~~

Số `ok` thực tế có thể khác tùy phiên bản, callback và cách tính task. Điều cần xem là **host được chọn đúng, kết nối chạy được, task read-only không gây thay đổi và Job kết thúc thành công**.

### 7.2. Vòng hai: xem trước playbook có thay đổi

Tạo Job Template thứ hai, ví dụ `Prepare App Directory - Lab`:

~~~text
Project:                infra-config
Inventory:              Linux Lab
Playbook:               playbooks/prepare-app-dir.yml
Execution Environment:  platform-linux-ee-1.0
Credentials:            Linux Lab SSH
Job Type:               Check
Limit:                  lab-web-01.example.net
~~~

Chạy trong **check mode** để xem liệu Ansible dự kiến tạo `/opt/demo-app` hay không. Nếu giao diện cho phép bật Diff và chính sách bảo mật đồng ý, kiểm tra output dự kiến; không bật Diff với dữ liệu có chứa mật khẩu, token hoặc khóa riêng.

Sau review, dùng template dành cho **Run** theo quy trình thay đổi được phê duyệt. Lần chạy thật đầu có thể báo `changed=1`. Chạy lại với cùng đầu vào, nếu không có drift, task `file` thường báo `ok` và không thay đổi nữa. Đây là kiểm tra idempotence ở phạm vi lab.

### 7.3. Mở rộng ra host khác

Chỉ sau khi canary đạt:

- Kiểm tra host thứ hai có cùng điều kiện kết nối/OS.
- Giữ đúng Project revision, EE image digest và credential.
- Mở rộng Limit từng bước hoặc tạo Workflow/Template có `serial` trong playbook khi cần.
- Theo dõi task failures và trạng thái ứng dụng, không chỉ recap.
- Không chọn Inventory production chỉ vì job lab chạy thành công.

Nếu playbook thay đổi dịch vụ, cần cơ chế health check và rollback/forward fix riêng. Job thành công không tự chứng minh hệ thống ứng dụng đáp ứng yêu cầu nghiệp vụ.

## 8. Cách đọc kết quả Job và truy vết một lượt chạy

Một Job thường cung cấp các thông tin phục vụ kiểm toán:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| **Status** | Pending, Waiting, Running, Successful, Failed, Canceled hay trạng thái tương ứng |
| **Started/Finished** | Job chạy lúc nào, mất bao lâu? |
| **Launched by** | Ai hoặc lịch/workflow nào khởi tạo? |
| **Job Template** | Template nào được dùng? |
| **Project / SCM Revision** | Commit nào chứa playbook đã chạy? |
| **Inventory / Limit** | Nhóm máy nào và host nào thực sự được chọn? |
| **Execution Environment** | Image nào, version/digest nào đang hiệu lực? |
| **Credentials** | Loại credential nào được gắn, không hiển thị secret |
| **Extra Variables** | Giá trị đầu vào nào được cung cấp (cẩn trọng với dữ liệu nhạy cảm)? |
| **Job Events / stdout** | Task nào ok, changed, skipped, failed, unreachable và lý do? |

### 8.1. Các trạng thái thường gặp

- **Pending/Waiting:** job chưa được thực thi; có thể đang chờ execution capacity, dependency, hoặc điều kiện điều phối.
- **Running:** Ansible đang thực hiện tác vụ.
- **Successful:** quá trình kết thúc không có lỗi làm Job thất bại theo cấu hình hiện tại.
- **Failed:** có task hoặc bước điều phối thất bại.
- **Canceled:** bị người dùng hoặc cơ chế quản lý hủy.

Một Job có `Successful` nhưng không chạy task nào vì host pattern không khớp vẫn chưa đạt mục tiêu vận hành. Vì vậy kiểm tra **Host Summary** và các task thực sự thực thi, không chỉ nhìn màu trạng thái.

### 8.2. Dữ liệu log nhạy cảm

Biến nhạy cảm có thể lộ qua `ansible.builtin.debug`, thông báo lỗi module, stdout command hoặc `--diff`. Với task xử lý secret, dùng `no_log: true` đúng nơi; đồng thời cấu hình quyền xem Job output, thời gian lưu log và bộ phận được truy cập.

Không cho người dùng có quyền xem log toàn bộ production nếu họ không được phép tiếp cận dữ liệu nhạy cảm. `no_log` giảm thông tin hiện trong kết quả task, nhưng không thay thế quản lý an toàn cho nội dung pipeline, callback, file tạm, lịch sử và hệ thống thu thập log.

## 9. Tạo Job Template bằng mã khai báo với collection `awx.awx`

Khi tổ chức có nhiều template, cấu hình hoàn toàn bằng thao tác GUI dễ sinh khác biệt giữa môi trường. Collection `awx.awx` cung cấp module để quản lý đối tượng của AWX/Controller thông qua API, trong đó có module `awx.awx.job_template`.

**Ví dụ cấu hình theo mã** (chạy từ môi trường quản trị có quyền thao tác controller, không phải một job vô danh tự cấp quyền):

~~~yaml
# playbooks/manage-controller-template.yml
---
- name: Đảm bảo Job Template lab tồn tại
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo hoặc cập nhật Template kiểm tra Linux
      awx.awx.job_template:
        name: "Verify Linux - Lab"
        organization: "Platform Engineering"
        project: "infra-config"
        inventory: "Linux Lab"
        playbook: "playbooks/verify-linux.yml"
        job_type: run
        execution_environment: "platform-linux-ee-1.0"
        credentials:
          - "Linux Lab SSH"
        state: present
~~~

**Điều kiện:** collection `awx.awx` và Python client/dependency cần thiết phải có ở môi trường chạy playbook quản trị. Controller endpoint và API token/credential phải được cung cấp theo cơ chế cấu hình được collection hỗ trợ (chẳng hạn controller config/environment hoặc credential manager), **không hardcode token vào YAML**. Trước khi dùng, kiểm tra tham số `ansible-doc awx.awx.job_template` của đúng phiên bản collection.

Module này giúp đưa cấu hình Job Template vào quy trình code review và idempotence. Nhưng **nó không tự tạo** Project, Inventory, EE, Machine Credential nếu chưa tồn tại. Có thể khai báo các đối tượng phụ thuộc ở bước riêng, bảo đảm thứ tự và quyền tạo tài nguyên rõ ràng.

### 9.1. Tránh tự chạy template quản trị bằng quyền quá rộng

Nếu dùng một Job Template để tự quản lý chính controller, phải kiểm soát:

- Danh tính API có quyền quản trị **chỉ những đối tượng cần thiết**.
- Danh sách tổ chức/tên template mà code được phép sửa.
- Người được phép thay đổi source code và Launch job.
- Khả năng khóa/chỉnh credential và quyền chạy job production.
- Thay đổi có kiểm thử, review, history và kế hoạch phục hồi.

Một tài khoản có quyền sửa Template production và gắn credential mạnh có thể gây tác động lớn. Phân quyền ở controller phải được xem là một phần của bảo mật hạ tầng, không chỉ là cài đặt UI.

## 10. Security model: RBAC, credentials và giới hạn biến đầu vào

**Job Template giúp tiêu chuẩn hóa lựa chọn, nhưng an toàn còn phụ thuộc các quyền xung quanh nó.**

### 10.1. Phân chia trách nhiệm

| Vai trò | Có thể làm | Không nên mặc nhiên được làm |
|---|---|---|
| **Platform admin** | Quản lý EE, registry, tổ chức và quyền | Không nhất thiết sử dụng credential production cho mọi job |
| **Project maintainer** | Review/sync source automation theo chính sách | Không tự ý đổi inventory/credential production |
| **Inventory owner** | Quản lý nhóm host và nguồn inventory | Không mặc nhiên sửa playbook |
| **Credential owner** | Cấp/thu hồi credential đúng mục đích | Không đưa secret vào Git hoặc job output |
| **Job operator** | Launch và theo dõi template được cấp quyền | Không tự đổi EE, Project, credential, Limit hoặc Extra Vars ngoài phạm vi cho phép |
| **Auditor** | Xem lịch sử, trạng thái, dữ liệu được phép | Không được mặc nhiên xem plaintext secrets |

**Quyền Launch/Execute cần được giới hạn theo môi trường.** Tránh thiết kế một template chung có thể thay Inventory, Credential và Extra Vars tùy ý để người dùng chỉ có quyền vận hành lab chuyển sang production.

### 10.2. Bảo vệ bí mật đúng lớp

| Bí mật/đầu vào | Nên nằm ở đâu? | Lưu ý |
|---|---|---|
| Git private repository credential | SCM credential | Chỉ phục vụ Project Sync |
| SSH key hoặc mật khẩu kết nối host | Machine Credential | Không lưu trong playbook |
| Password mở file Ansible Vault | Vault Credential | Khác với mật khẩu trong Vault |
| Token cloud | Cloud credential/workload identity | Giới hạn IAM/RBAC theo job |
| Registry token | Registry credential | Chỉ để pull EE image |
| Biến config thông thường | Inventory vars/Extra Vars có kiểm soát | Xác minh kiểu và giá trị |
| Dữ liệu nhạy cảm của ứng dụng | Vault hoặc secret manager | Không đưa vào stdout/diff |

Bật khảo sát `Survey` cho input của người vận hành khi cần, nhưng tránh dùng nó như kênh cấp secret không kiểm soát. Với tham số nhạy cảm hoặc nguy hiểm, nên có validation, allowlist, ràng buộc môi trường và review riêng.

### 10.3. Kiểm soát thay đổi nguồn và EE

**Tái lập một Job cần ít nhất hai định danh:** SCM revision của Project và image digest của EE. Một branch Git hoặc image tag `latest` có thể thay đổi độc lập, khiến một Job Template chạy khác nhau theo thời gian.

Đối với production, thiết lập policy cho việc đổi revision, nâng version collection, cập nhật Python SDK và thay EE image. Sau khi thay đổi, chạy smoke test trên lab rồi canary production trước khi mở rộng.

## 11. Sự cố thường gặp khi tạo và chạy Job Template

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| Không thấy playbook trong dropdown | Project chưa Sync, YAML không phải playbook hợp lệ hoặc đường dẫn chưa đúng | Sync Project, xem repository revision và đường dẫn tương đối |
| Project Sync thất bại | Git URL/branch sai, thiếu SCM credential hoặc lỗi mạng/TLS | Xem output của Project Update và quyền repository |
| Không chọn được Inventory | Thiếu quyền hoặc Inventory ở phạm vi tổ chức khác | Kiểm tra Organization/RBAC và quyền trên đối tượng |
| Job không chạy host nào | `hosts` không khớp group hoặc Limit quá hẹp | Xem Inventory host/group và Host Summary |
| Job báo `UNREACHABLE` | SSH/WinRM credential, DNS, firewall, host key hoặc connection vars sai | Chạy read-only canary và xem lỗi kết nối |
| Job thất bại trước khi bắt đầu playbook | EE image pull lỗi, execution capacity, registry hoặc runtime lỗi | Kiểm tra Job Details, execution node, registry credential và event đầu |
| `couldn't resolve module/action` | Collection chưa có trong EE hoặc FQCN sai | Kiểm tra collection trong image Job thực sự dùng |
| `ModuleNotFoundError` | Python package thiếu ở EE hoặc managed node | Xác định module chạy nơi nào, thêm dependency đúng chỗ |
| `sudo/become password is required` | Task cần đặc quyền, credential không cấp đủ hoặc sudo policy hạn chế | Kiểm tra Machine Credential và quyền user trên host |
| `Failed to decrypt` Vault | Thiếu Vault Credential, sai password/Vault ID | Đối chiếu file Vault, credential và nhãn |
| Job có status Successful nhưng không có cấu hình mong đợi | Task bị skip, check mode, tag filter hoặc no hosts matched | Đọc Job Events, Job Type, tag/limit và Verify thực tế |
| Check Job báo pass nhưng Run thất bại | Module không mô phỏng đầy đủ hoặc thiếu điều kiện runtime | Thử trên canary, kiểm tra tài liệu check mode và trạng thái host |
| Job khác kết quả dù cùng Template | Project Sync revision, EE tag, inventory hoặc credentials thay đổi | So sánh SCM revision, EE digest và input từng Job |
| Job chờ lâu ở trạng thái pending | Thiếu capacity, instance group/queue hoặc phụ thuộc chưa sẵn sàng | Kiểm tra trạng thái execution nodes và điều phối controller |
| Output làm lộ nội dung cấu hình | Debug/diff/verbosity hoặc task không bảo vệ secret | Sửa task `no_log`, hạn chế log và quyền xem lịch sử |

### 11.1. Chẩn đoán theo luồng trước–trong–sau Job

~~~mermaid
flowchart TD
    A["Launch Job Template"] --> B{"Project có playbook đúng revision?"}
    B -->|Không| P["Kiểm tra SCM Project Sync"]
    B -->|Có| C{"EE image kéo và chạy được?"}
    C -->|Không| E["Kiểm tra registry/EE/execution node"]
    C -->|Có| D{"Inventory chọn được host?"}
    D -->|Không| I["Kiểm tra group, hosts và Limit"]
    D -->|Có| F{"Kết nối và xác thực thành công?"}
    F -->|Không| K["SSH/WinRM, credentials, network"]
    F -->|Có| G{"Playbook chạy đúng và Verify PASS?"}
    G -->|Không| T["Module/vars/permission/check mode"]
    G -->|Có| H["Ghi nhận revision, image và kết quả"]
~~~

Đi theo luồng này tránh sửa nhầm nơi: không tăng quyền SSH khi lỗi thật là image thiếu Python SDK; không thay EE khi lỗi là Inventory group sai.

## 12. Checklist xác nhận trước khi triển khai

### Checklist khi tạo Job Template

- [ ] Project đã Sync thành công và playbook tồn tại ở đường dẫn chọn.
- [ ] Inventory có đúng group `linux_lab` và host lab, không chọn nhầm production.
- [ ] EE image có Ansible, collections, SDK phù hợp và truy cập được từ execution node.
- [ ] Machine Credential cấp đúng user/quyền cho các host lab.
- [ ] Vault/SCM/registry/cloud credentials được phân biệt, không có secret trong Git.
- [ ] Job Template chọn đúng Project, Playbook, Inventory, EE và Job Type.
- [ ] Limit mặc định chỉ một canary cho lượt thử đầu tiên.
- [ ] Prompt on Launch/Survey chỉ cho phép những trường thật sự cần và đã được validate.
- [ ] RBAC giới hạn người sửa template, người Launch và người xem output.
- [ ] Có người chịu trách nhiệm xem Job Events và xác minh trạng thái sau chạy.

### Checklist khi một Job vừa hoàn tất

- [ ] Status thành công và các host mong đợi **thực sự có task chạy**.
- [ ] Không có unexpected `failed`, `unreachable`, `skipped` hoặc `changed`.
- [ ] SCM revision, EE image và cấu hình input được ghi nhận để tái lập.
- [ ] Không lộ mật khẩu hoặc token trong stdout/Job Events.
- [ ] Với playbook thay đổi, có bằng chứng verify trạng thái máy hoặc ứng dụng.
- [ ] Nếu chạy canary, có quyết định rõ ràng trước khi mở rộng host.
- [ ] Nếu có lỗi, đã phân loại đúng lớp Project/EE/Inventory/Connection/Task.

## 13. Bài tập thực hành: tạo template từ đầu đến khi chạy thành công

**Bối cảnh:** Nhóm Platform có hai host Linux lab trong group `linux_lab`. Repository `infra-config` chứa `playbooks/verify-linux.yml` và `playbooks/prepare-app-dir.yml`. Controller có một EE image đã được Platform kiểm thử và một Machine Credential chỉ truy cập hai host lab.

**Yêu cầu thực hành:**

1. Vẽ sơ đồ các đối tượng Project, Inventory, Machine Credential, EE, Job Template và Job, chỉ ra mối liên hệ của chúng.
2. Tạo Project `infra-config` từ repository Git và xác nhận đúng playbook được đồng bộ.
3. Tạo Inventory `Linux Lab`, group `linux_lab` và hai host lab, xác nhận playbook chọn được host.
4. Đăng ký EE `platform-linux-ee-1.0`, kiểm tra registry credential khi image không public và mô tả lý do cần ghi digest.
5. Tạo Machine Credential `Linux Lab SSH` cho user `automation`; không đưa SSH key vào repository.
6. Tạo Job Template `Verify Linux - Lab` với `Job Type: Run`, playbook `verify-linux.yml` và Limit một host.
7. Launch job, tìm trong Job Details các mục status, SCM revision, Inventory, EE và stdout; xác nhận `changed=0`.
8. Cố tình dùng group `does_not_exist` trong một bản playbook thử riêng và mô tả kết quả “no hosts matched”. Giải thích vì sao không nên quy lỗi đó cho SSH.
9. Tạo Template thứ hai `Prepare App Directory - Lab` với `Job Type: Check` và Limit canary; giải thích giới hạn của check mode trước khi Run.
10. Thiết kế một Survey chỉ cho chọn môi trường `lab`/`staging` bằng allowlist; nêu cách tránh để biến Extra Vars tự ý chọn production.
11. Nêu các yêu cầu RBAC nếu nhóm Helpdesk chỉ được Launch Template kiểm tra nhưng không được sửa Inventory hoặc xem secrets.
12. Viết playbook dùng `awx.awx.job_template` để bảo đảm Template thử nghiệm tồn tại; mô tả cách cấp API credential mà không commit token.
13. Giả sử job chạy thành công tuần trước nhưng hôm nay thiếu module: nêu cách kiểm tra Project revision, EE digest, collection và Python dependencies.

### Câu hỏi tự kiểm tra

- Job Template khác Job ở điểm nào?
- Tại sao một Project Sync thành công chưa bảo đảm playbook sẽ kết nối được managed node?
- Điều gì xảy ra nếu `hosts: linux_lab` không tồn tại trong Inventory được chọn?
- Vì sao credential pull image không thay thế Machine Credential?
- EE có tự cung cấp mật khẩu Vault hoặc SSH key cho job không?
- Vì sao `Job Type: Check` không thể thay thế hoàn toàn canary?
- Điều gì khác nhau giữa giới hạn host bằng `Limit` và giới hạn quyền tài khoản SSH/IAM?
- Khi một Job báo Successful, cần đọc thêm thông tin gì để chứng minh mục tiêu đã hoàn thành?
- Vì sao SCM revision và EE digest quan trọng cho một lượt triển khai có thể tái lập?

**Tiêu chí đạt:** Người học tạo được Job Template với đối tượng liên kết đúng, chạy thành công `verify-linux.yml` trên một host lab, đọc được log và cấu hình thực thi, phân biệt các lớp lỗi, và biết tách read-only validation khỏi task thay đổi trạng thái.

## 14. Kết luận

**Job Template là giao diện vận hành của playbook trong AWX/Controller.** Nó buộc người tạo xác định rõ nguồn mã (Project), danh sách máy (Inventory), cách xác thực (Credentials), công cụ chạy (Execution Environment) và chính sách thực thi. Một lần Launch tạo Job có log và lịch sử để theo dõi, không sửa trực tiếp nội dung playbook trong Git.

Muốn dùng Job Template nhất quán trên nhiều máy, hãy bắt đầu từ **read-only trên canary**, kiểm tra SCM revision và EE image digest, quản lý credentials theo quyền tối thiểu và chỉ mở rộng sau khi đọc Job Events/Verify. Kết hợp RBAC, Vault, roles, collections, dynamic inventory và check mode đúng cách giúp Ansible automation chuyển từ lệnh chạy thủ công thành quy trình vận hành có thể tái lập, kiểm soát và kiểm toán.

