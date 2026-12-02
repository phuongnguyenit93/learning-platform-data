# Vai trò của execution environment trong tái lập Ansible

> **Chương:** Môi trường thực thi  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — tự động hóa cấu hình hạ tầng bằng Ansible, bao gồm inventory, kết nối, playbook, module, biến Jinja2, roles, collections, bảo vệ bí mật bằng Vault, kiểm tra thay đổi và vận hành nhiều máy nhất quán.

## 1. Vấn đề: cùng playbook nhưng chạy khác kết quả

Hãy hình dung đội Platform có một role cấu hình máy chủ Linux, một playbook lấy danh sách EC2 qua AWS API và một job trong CI chạy cùng repository. Trên máy cá nhân, playbook hoạt động. Trong CI, Ansible báo không tìm thấy collection. Trên controller production, module AWS lỗi vì thiếu `boto3`. Người khác dùng phiên bản `ansible-core` mới hơn nên một tham số module đã đổi hành vi.

Các hệ thống có thể dùng **cùng mã YAML**, nhưng không dùng cùng môi trường thực thi:

- Python interpreter và phiên bản `ansible-core` khác nhau.
- Các collection như `ansible.posix`, `amazon.aws`, `ansible.windows` khác phiên bản hoặc không tồn tại.
- Thư viện Python như `boto3`, `pywinrm` hay `jmespath` thiếu trong môi trường chạy module.
- Công cụ hệ điều hành như `ssh`, `git`, `rsync` không giống nhau.
- Biến môi trường, đường dẫn cấu hình, chứng chỉ CA, inventory và nguồn xác thực khác nhau.

**Execution environment (EE)** của Ansible giải quyết phần lớn vấn đề **môi trường chạy Ansible ở phía điều khiển** bằng cách đóng gói công cụ và phụ thuộc vào **một container image có thể phân phối**. Thay vì yêu cầu từng developer, CI runner và controller tự cài đúng hàng chục gói, nhóm xây dựng một image đã kiểm thử và sử dụng image đó để chạy automation.

> **Luận điểm cốt lõi:** EE tăng khả năng *tái lập môi trường điều khiển*; nó **không tự bảo đảm toàn bộ hệ thống đích hội tụ giống nhau**. Trạng thái máy, API cloud, quyền truy cập, dữ liệu inventory và bí mật tại runtime vẫn phải được quản trị.

### Kết quả học tập

Sau bài học, bạn sẽ:

1. Giải thích vì sao EE quan trọng với Ansible trên máy developer, CI/CD và Automation Controller/AWX.
2. Phân biệt EE với virtualenv, collection, Docker image ứng dụng và máy đích.
3. Liệt kê các lớp dependency mà EE nên đóng gói và những thứ phải cấp ở runtime.
4. Khai báo một `execution-environment.yml` theo schema Ansible Builder v3.
5. Xây dựng, kiểm tra và chạy playbook bằng `ansible-builder` và `ansible-navigator`.
6. Thiết kế quy trình pin phiên bản, quản lý image digest, kiểm thử và phát hành EE có thể truy vết.
7. Phân tích lỗi khác biệt môi trường mà không lạm dụng quyền root hoặc đưa bí mật vào image.

## 2. EE nằm ở đâu trong kiến trúc Ansible?

Ansible gồm một **control node / controller**, nơi chọn playbook, inventory và điều phối task, và các **managed nodes** hoặc API bên ngoài nhận tác vụ. EE chứa bộ công cụ cần thiết để phần điều phối hoạt động trong một môi trường nhất quán.

~~~mermaid
flowchart LR
    SOURCE["Repository\nplaybook, inventory, roles"] --> RUN["ansible-navigator / runner / controller"]
    IMAGE["EE image\nPython + ansible-core + collections\nPython SDK + OS packages"] --> RUN
    SECRET["Runtime\ncredential, Vault, CA, network"] --> RUN
    RUN -->|"SSH / WinRM"| HOSTS["Linux và Windows managed nodes"]
    RUN -->|"Cloud API"| CLOUD["AWS / Azure / GCP / Kubernetes"]
    RUN -->|"Log và trạng thái"| RESULTS["Kết quả automation"]
~~~

Ví dụ cùng image `registry.example.net/automation/platform-ee:1.0` có thể được dùng trên máy phát triển, runner CI và Automation Controller, miễn nền tảng container/runtime hỗ trợ và các nguồn cần thiết được cấp vào đúng lúc chạy.

### 2.1. EE thường đóng gói những gì?

| Lớp | Ví dụ | Vì sao cần trong EE? |
|---|---|---|
| **Base image / OS** | Linux RPM-based, system libraries | Cung cấp nền tảng cho Python và các gói hệ thống |
| **Python interpreter** | Python hỗ trợ `ansible-core` | Chạy Ansible và plugin từ phía controller |
| **Ansible runtime** | `ansible-core`, `ansible-runner` | Điều phối playbook, mở module/plugin và tích hợp hệ thống chạy job |
| **Collections** | `ansible.posix`, `amazon.aws` | Cung cấp modules, filters, lookup, inventory/connection plugins |
| **Python dependencies** | `jmespath`, `boto3`, `pywinrm` khi cần | Cho phép module/plugin gọi SDK hoặc xử lý dữ liệu |
| **System dependencies** | `openssh-clients`, `git`, `rsync` khi cần | Công cụ kết nối và thực thi ở phía controller |
| **Chứng chỉ/thiết lập tin cậy của tổ chức** | Public CA bundle hoặc cấu hình cài từ nguồn tin cậy | Cho phép xác minh TLS khi truy cập API nội bộ |
| **Metadata image** | Version, image digest, thông tin build | Truy vết image đã dùng để chạy một job |

Một EE nên **chỉ chứa các phụ thuộc cần thiết** cho nhóm tác vụ mà nó phục vụ. Không nhất thiết đưa SDK của mọi nhà cung cấp cloud, mọi collection và mọi CLI vào một image khổng lồ.

### 2.2. EE không phải những thứ sau

| Khái niệm | Điểm khác biệt |
|---|---|
| **Python virtualenv** | Cô lập gói Python; không đóng gói đầy đủ OS packages, image runtime hoặc quy trình phân phối như EE |
| **Collection** | Đóng gói nội dung Ansible có FQCN; bản thân collection không cung cấp toàn bộ môi trường Python/OS |
| **Container chạy ứng dụng** | Là nơi ứng dụng production hoạt động; EE là môi trường **chạy Ansible** để quản trị hệ thống |
| **Managed node** | Linux/Windows host được cấu hình; image EE không được tự “cài đặt” vào mọi máy đích |
| **Inventory** | Nguồn chọn host và biến; thường được cung cấp từ project/runtime, không phải đóng cứng vào image |
| **Ansible Vault** | Mã hóa bí mật lưu trữ; không thay thế image và không nên dùng để nhúng credential dài hạn vào image |
| **Cơ chế xác thực cloud/SSH** | Quyết định quyền thực tế của job; phải cấp đúng danh tính và bí mật ở runtime |

Ví dụ, `ansible.builtin.package` quản lý gói trên máy Linux đích; các gói mà task ấy cài **không tự trở thành gói trong EE**. Ngược lại, `amazon.aws.ec2_instance_info` thường chạy từ controller và cần AWS SDK trong Python interpreter của môi trường thực thi tác vụ (thường là EE).

## 3. “Tái lập” có nghĩa gì, và giới hạn đến đâu?

Một hình ảnh dễ hiểu:

~~~text
Automation run =
  playbook/role/collection code
+ controller runtime (EE)
+ inventory/variables
+ credentials/permissions
+ target state and external API state
+ network and runtime settings
~~~

EE giúp cố định một thành phần quan trọng của công thức trên: **controller runtime**. Nhưng nếu inventory trỏ sang host khác, IAM role đổi quyền, target thay đổi dữ liệu hoặc API cloud trả về kết quả khác, thì output vẫn có thể khác nhau.

### 3.1. Bốn mức tái lập cần phân biệt

1. **Tái lập công cụ:** cùng `ansible-core`, collection, Python, thư viện SDK và executable.
2. **Tái lập artifact:** cùng một image bằng **digest**, không chỉ cùng tên tag.
3. **Tái lập cấu hình chạy:** cùng repository revision, playbook, inventory logic, biến đầu vào và cấu hình Ansible.
4. **Tái lập kết quả quản lý:** module đủ idempotent, target có tiền điều kiện phù hợp và hệ thống bên ngoài ổn định.

Một đội có thể đạt ba mức đầu mà vẫn cần kiểm tra mức thứ tư bằng Molecule, `--check`, canary và kiểm thử sau triển khai.

### 3.2. Vì sao chỉ có `requirements.yml` là chưa đủ?

Giả sử repository khai báo:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "2.2.2"
~~~

Điều này chốt được **một collection**, nhưng không chốt Python, `ansible-core`, thư viện `jmespath` hoặc package của Linux chạy controller. Nếu developer dùng Python 3.12, CI Python 3.13 và một job khác dùng collection được cài sẵn ngoài project, vẫn có sự khác biệt.

EE cho phép gom các lớp này vào một artifact được quản lý, rồi dùng **cùng image đã kiểm thử** thay vì cài lại tùy tiện trong mỗi job.

### 3.3. Vì sao pin version chưa bảo đảm byte-for-byte?

Khai báo `ansible-core==2.19.15` và `ansible.posix==2.2.2` giúp ổn định lựa chọn trực tiếp, nhưng:

- Base image kiểu `:latest` hoặc ngay cả tag `:42` có thể bị nhà phát hành cập nhật.
- Package manager có thể lấy bản RPM mới hơn từ repository.
- Transitive Python dependencies có thể được resolver chọn khác nếu chưa khóa.
- Docker/Podman, CPU architecture và registry mirror có thể khác.
- Nguồn gói bị gỡ hoặc metadata thay đổi có thể khiến build mới thất bại.

Do đó, hãy phân biệt **build lại từ cùng bản khai báo** với **chạy lại đúng image digest đã phát hành**. Cách thứ hai ổn định hơn đối với môi trường thực thi của một đợt phát hành.

## 4. Quy trình chuẩn để thiết kế EE

Một nhóm quản lý Ansible thường làm theo luồng:

~~~mermaid
flowchart TD
    A["Phân tích playbook, roles, FQCN"] --> B["Liệt kê dependency: Python / collection / OS"]
    B --> C["Khai báo execution-environment.yml"]
    C --> D["Build EE bằng ansible-builder"]
    D --> E["Smoke test module + inventory + connectivity"]
    E --> F{"Tất cả kiểm thử đạt?"}
    F -->|Không| C
    F -->|Có| G["Scan / ký / phát hành image theo digest"]
    G --> H["Dùng cùng digest ở CI, AWX, canary"]
    H --> I["Theo dõi, nâng phiên bản và rebuild có kiểm soát"]
~~~

Không nên bắt đầu bằng việc cài mọi package đang có trên laptop vào EE. Hãy truy ngược dependency từ **tác vụ thật**:

- Nếu chỉ chạy `ansible.builtin.copy` qua SSH: cần Ansible core, thư viện SSH/transport phù hợp và một image cơ bản.
- Nếu dùng `ansible.posix.synchronize`: cần collection `ansible.posix` và công cụ `rsync` ở các đầu kết nối phù hợp.
- Nếu gọi `amazon.aws.ec2_instance_info` trên localhost: cần `amazon.aws`, `boto3`/`botocore` trên Python môi trường thực thi module và một nguồn credential AWS được cấp ở runtime.
- Nếu quản lý Windows qua WinRM: cần collection Windows, `pywinrm` ở controller và cấu hình WinRM/PowerShell trên máy đích.
- Nếu render Jinja2 bằng filter có dependency riêng: package Python hỗ trợ filter phải nằm ở nơi plugin/filter được chạy.

**Câu hỏi quan trọng nhất là “mã này chạy ở đâu?”** Đặt SDK trên EE khi module chạy controller. Nếu task thực thi Python trên managed node, chỉ thêm SDK vào EE sẽ không giải quyết thiếu dependency ở máy đích.

## 5. Ví dụ đầy đủ: định nghĩa một EE bằng Ansible Builder v3

Ví dụ dành cho **môi trường lab** với một playbook POSIX đơn giản và các bộ lọc Jinja2. Ta chủ động giữ dependency nhỏ để thể hiện cách định nghĩa, xây dựng và kiểm tra image.

### 5.1. Cấu trúc project

~~~text
ansible-platform/
├── execution-environment.yml
├── requirements.yml
├── inventory/
│   └── hosts.yml
└── playbooks/
    ├── smoke.yml
    └── configure.yml
~~~

`execution-environment.yml` là bản khai báo tạo image. `requirements.yml` là danh sách collection Ansible. `inventory/` và `playbooks/` là **nội dung automation chạy bằng image**, không mặc nhiên được đóng gói vào image.

### 5.2. Định nghĩa image

~~~yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: registry.fedoraproject.org/fedora:42

dependencies:
  python_interpreter:
    package_system: python3

  ansible_core:
    package_pip: "ansible-core==2.19.15"

  ansible_runner:
    package_pip: "ansible-runner==2.4.3"

  galaxy: requirements.yml

  python:
    - "jmespath==1.0.1"

  system:
    - openssh-clients
    - git
~~~

Schema này dành cho **Ansible Builder 3.x**; khóa `version: 3` là schema của definition file, **không phải phiên bản Ansible**. Các trường có ý nghĩa:

| Trường | Vai trò |
|---|---|
| `images.base_image.name` | Chọn image Linux nền chứa OS/package manager; ví dụ dùng Fedora 42 |
| `dependencies.python_interpreter` | Chỉ định Python được cài bằng package manager của image |
| `dependencies.ansible_core` | Chốt bộ thực thi Ansible |
| `dependencies.ansible_runner` | Chốt runner phục vụ cách chạy và tích hợp EE |
| `dependencies.galaxy` | Tham chiếu danh sách collection cần được cài vào image |
| `dependencies.python` | Cài các gói Python cần cho plugin, filter hoặc SDK |
| `dependencies.system` | Cài executable và package OS theo package manager của image |

**Thông tin về version:** số `2.19.15`, `2.4.3`, `2.2.2` bên dưới là những phiên bản cụ thể dùng để minh họa *pinning*. Trước khi dùng production, phải xác nhận chúng đáp ứng yêu cầu bảo mật, tính tương thích và thời điểm phát hành được tổ chức chấp nhận. Việc chúng hiện diện trong bài không có nghĩa tổ chức phải dùng đúng bộ này.

**Lưu ý về base image:** `registry.fedoraproject.org/fedora:42` phù hợp ví dụ học tập theo tài liệu Ansible, nhưng tag không phải digest bất biến và bản Fedora có vòng đời hỗ trợ riêng. Khi phát hành thật, hãy chọn base image đang được hỗ trợ, có bản cập nhật bảo mật, được nhóm kiểm thử và lưu lại digest sử dụng.

Ansible Builder hiện hành hỗ trợ các base image RPM-based có `dnf`/`microdnf`; đừng thay thành Alpine hay Ubuntu và kỳ vọng cùng build definition v3 tự hoạt động. Nếu muốn đổi base image, phải kiểm tra package manager, tên các gói và phiên bản Python thực tế.

### 5.3. Danh sách collection

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: "2.2.2"
~~~

Đây là version được chọn cụ thể, thay vì `*` hoặc phiên bản mới nhất. Ví dụ lệnh sử dụng một module từ collection:

~~~yaml
- name: Ví dụ có FQCN rõ ràng
  ansible.posix.sysctl:
    name: net.ipv4.ip_forward
    value: "0"
    state: present
~~~

Task `sysctl` **thay đổi thiết lập kernel** nếu chạy trên host, do đó chỉ minh họa cách dùng FQCN và dependency. Bài thực hành chính sẽ không áp dụng nó trên máy thật. Để sử dụng trong production, cần xác định quyền, OS, mục đích cấu hình và kiểm thử đầy đủ.

### 5.4. Ba lớp dependency và nguyên tắc đặt đúng chỗ

| Loại dependency | Đặt trong file nào? | Ví dụ |
|---|---|---|
| Ansible collection | `requirements.yml` → `dependencies.galaxy` | `ansible.posix` |
| Python library chạy trong EE | `dependencies.python` hoặc file requirements Python được tham chiếu | `jmespath` |
| OS package trên image | `dependencies.system` hoặc file bindep được tham chiếu | `openssh-clients`, `git` |

Một collection có thể đi kèm metadata yêu cầu Python/system dependency để Builder thu thập, nhưng **không nên mặc định mọi collection đã cung cấp đầy đủ requirements** cho mọi plugin và OS. Đọc tài liệu FQCN/module và thêm dependency còn thiếu rõ ràng khi cần.

## 6. Build, xem metadata và phát hành image

### 6.1. Chuẩn bị máy build

Máy build cần có:

- Một phiên bản `ansible-builder` hỗ trợ schema v3.
- Podman hoặc Docker, và quyền truy cập container runtime.
- Kết nối tới registry chứa base image, nguồn package và Ansible Galaxy/Automation Hub.
- Chính sách tin cậy TLS và proxy/registry phù hợp.
- Quyền tạo image local; **không cần đưa mật khẩu SSH hay API token production vào image**.

Kiểm tra lệnh phiên bản trên máy build:

~~~bash
ansible-builder --version
podman --version
~~~

Không nên đưa toàn bộ gói Python của host vào image bằng cách “sao chép virtualenv” thiếu kiểm soát. Builder tạo context và Dockerfile/Containerfile từ bản khai báo để có thể kiểm tra điều gì được cài.

### 6.2. Build image

Từ thư mục `ansible-platform/`:

~~~bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/platform-ee:1.0 \
  --container-runtime podman
~~~

Lệnh `build` tạo build context, các hướng dẫn build và image. Để **xem cấu trúc build mà chưa build image**, có thể chạy:

~~~bash
ansible-builder create --file execution-environment.yml
~~~

Mặc định Builder tạo thư mục `context/` chứa dữ liệu và `Containerfile`/`Dockerfile` tương ứng. Không sửa file sinh ra rồi quên cập nhật definition; khi build lại, nguồn sự thật nên là `execution-environment.yml` và các dependency files.

**Quan trọng:** lệnh ở đây là ví dụ cho người học, không phải kết quả đã được thực thi. Nếu network/registry không truy cập được hoặc phiên bản base/collection không còn khả dụng, build có thể thất bại dù cú pháp YAML đúng.

### 6.3. Kiểm tra image đã build

~~~bash
podman images

# Lấy thông tin image local và digest nếu đã có metadata từ registry
podman image inspect localhost/platform-ee:1.0
~~~

Một tag như `localhost/platform-ee:1.0` chỉ là **tên tham chiếu có thể gắn lại vào image khác**. Với môi trường nhiều người, hãy phát hành vào registry đã phê duyệt, ghi nhận image digest (`sha256:...`) từ registry, và yêu cầu CI/controller dùng cùng digest đã kiểm thử.

Không dùng chuỗi digest giả từ tài liệu làm giá trị thật. Digest phải được lấy từ artifact đã build/push, xác minh theo registry và nền tảng kiến trúc sẽ chạy.

### 6.4. Kiểm tra dependency bên trong container

Ví dụ một cách kiểm tra trực tiếp:

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/platform-ee:1.0 \
  -c 'ansible --version && ansible-galaxy collection list && python3 -c "import jmespath; print(jmespath.__version__)"'
~~~

Mục tiêu là xác minh:

- Python được Ansible gọi là Python dự kiến.
- `ansible-core` khớp phiên bản đã khóa.
- Collection `ansible.posix` hiện diện ở đường dẫn loader tìm được.
- Python package `jmespath` import thành công.

Một số EE image có entrypoint hoặc quyền user mặc định khác nhau; `--entrypoint /bin/sh` ở đây nhằm gọi một lệnh kiểm tra trong image. Nếu image không có shell tương ứng hoặc policy runtime không cho phép, hãy dùng lệnh kiểm tra được tổ chức hỗ trợ, ví dụ `ansible-navigator exec` với image đó.

## 7. Chạy playbook bằng cùng EE trên máy phát triển

### 7.1. Smoke test không đụng managed node

Tạo playbook nhỏ:

~~~yaml
# playbooks/smoke.yml
---
- name: Kiểm tra EE có thể thực thi Ansible và collection
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Kiểm tra module ping chạy trên localhost trong EE
      ansible.builtin.ping:

    - name: Kiểm tra phiên bản Python dependency
      ansible.builtin.command:
        argv:
          - python3
          - -c
          - "import jmespath; print(jmespath.__version__)"
      register: jmespath_version
      changed_when: false

    - name: Hiển thị kết quả
      ansible.builtin.debug:
        msg:
          - "jmespath: {{ jmespath_version.stdout }}"
          - "Môi trường đang thực thi playbook từ image EE"
~~~

Chạy trong EE bằng `ansible-navigator`:

~~~bash
ansible-navigator run playbooks/smoke.yml \
  --execution-environment true \
  --execution-environment-image localhost/platform-ee:1.0 \
  --mode stdout \
  --pull-policy missing
~~~

Tùy version `ansible-navigator`, có thể dùng dạng ngắn `--ee true --eei localhost/platform-ee:1.0`. Lệnh `--mode stdout` phù hợp CI hoặc terminal không dùng giao diện tương tác. `--pull-policy missing` ưu tiên image local nếu có; khi muốn đảm bảo **đúng bản đã phát hành từ registry**, nên tham chiếu image bằng digest đã kiểm chứng.

**Điều cần hiểu:** `hosts: localhost` với `connection: local` chạy các task trong **container EE**, không phải trên hệ điều hành host đang chạy Podman. Vì vậy `ansible_facts`, filesystem, Python interpreter hay `/etc/os-release` được đọc sẽ là của container, không nhất thiết của máy developer. Đây là nguyên nhân nhiều lệnh thử nghiệm “localhost” cho output khác với khi chạy Ansible bên ngoài EE.

### 7.2. Ví dụ kiểm tra inventory và kết nối managed node

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    demo_linux:
      hosts:
        lab-node-01.example.net:
          ansible_user: automation
~~~

~~~yaml
# playbooks/configure.yml
---
- name: Kiểm tra kết nối tới Linux managed node
  hosts: demo_linux
  gather_facts: false

  tasks:
    - name: Xác minh có thể chạy module trên host
      ansible.builtin.ping:

    - name: In tên host đã chọn
      ansible.builtin.debug:
        msg: "Host được Ansible quản lý: {{ inventory_hostname }}"
~~~

Chạy kiểm tra phạm vi và sau đó mới kết nối:

~~~bash
ansible-navigator run playbooks/configure.yml \
  --inventory inventory/hosts.yml \
  --ee true \
  --eei localhost/platform-ee:1.0 \
  --mode stdout \
  -- --list-hosts

# Chạy thật trong lab khi SSH, user và network đã được cấu hình phù hợp
ansible-navigator run playbooks/configure.yml \
  --inventory inventory/hosts.yml \
  --ee true \
  --eei localhost/platform-ee:1.0 \
  --mode stdout
~~~

Ở lệnh đầu, `--list-hosts` được chuyển xuống `ansible-playbook` qua dấu `--` theo cú pháp navigator được hỗ trợ; nếu CLI/version cụ thể khác, hãy xem `ansible-navigator run --help`. Trong môi trường lab, chỉ dùng máy có quyền truy cập hợp lệ.

**EE không cung cấp khóa SSH hoặc quyền sudo**. Controller container cần được cung cấp đường truy cập mạng, trust của SSH host key và cơ chế xác thực phù hợp (SSH agent hoặc mount bí mật được phép). Không copy private key thật vào `Containerfile`/image. Máy Linux đích vẫn cần Python interpreter tương thích để thực thi module thông thường.

### 7.3. Phân biệt nơi chạy Python

| Lời gọi | Chạy ở đâu? | Python/SDK cần ở đâu? |
|---|---|---|
| Jinja2 filter và phần lớn logic điều phối | Bên controller / EE | Trong EE |
| `ansible.builtin.ping` tới Linux qua SSH | Trên managed node, điều phối từ EE | Python trên managed node |
| `amazon.aws.ec2_instance_info` với `hosts: localhost` hoặc `delegate_to: localhost` | Trong EE | `boto3`/`botocore` trong EE |
| `ansible.windows.win_ping` qua WinRM | EE điều phối, Windows thực thi module | `pywinrm` ở EE; PowerShell trên Windows |
| `ansible.posix.synchronize` | Điều phối kết nối rsync | `rsync` ở những đầu kết nối cần thiết |

Đừng cài `boto3` lên host EC2 chỉ vì một module thông tin AWS chạy trên `localhost` bị lỗi import. Ngược lại, đừng chỉ cài Python SDK trong EE nếu module được thực thi trên một host remote không có SDK.

## 8. Mang EE vào CI/CD và Automation Controller/AWX

### 8.1. Quy trình chung cho nhiều nơi chạy

Mục tiêu là để cùng một image đã kiểm thử được **tham chiếu bởi digest**:

~~~mermaid
flowchart TD
    DEF["Git: EE definition + requirements"] --> CI["Pipeline build EE"]
    CI --> TEST["Smoke test + ansible-lint/Molecule"]
    TEST --> SCAN["Scan, xác minh nguồn gói, ký nếu áp dụng"]
    SCAN --> REG["Registry: image@sha256:digest"]
    REG --> DEV["Developer + ansible-navigator"]
    REG --> RUNNER["CI/CD runner"]
    REG --> AWX["AWX / Automation Controller"]
    AWX --> TARGET["Linux / Windows / cloud APIs"]
~~~

Các hệ thống cần tuân thủ những quy ước chung:

- **Developer:** pull đúng image và chạy qua navigator, không cài collection bản khác lên laptop rồi dùng nhầm ngoài EE.
- **CI:** chạy container image đã được chọn, mount project/inventory và cấp credential qua secret store; kiểm tra các version trong image.
- **AWX/Automation Controller:** cấu hình Execution Environment resource trỏ đến image registry đã được phê duyệt, cấu hình pull policy và quyền registry, gắn EE với job template phù hợp.
- **Production:** kiểm soát revision playbook, inventory, credential và EE digest của mỗi job để có thể truy vết.

### 8.2. Tag, digest và rollback

| Tham chiếu | Đặc tính | Khuyến nghị |
|---|---|---|
| `platform-ee:latest` | Có thể bị cập nhật bất kỳ lúc nào | Không phù hợp để xác nhận một đợt release ổn định |
| `platform-ee:1.0` | Dễ hiểu với con người, nhưng vẫn có thể bị gắn lại | Dùng làm nhãn release, đồng thời ghi digest |
| `platform-ee@sha256:<digest>` | Tham chiếu nội dung image đã phát hành | Dùng cho job cần tái lập cao, với digest thật từ registry |
| `execution-environment.yml` trong Git | Mô tả **cách build** | Phải kết hợp version lock và kiểm chứng artifact |

Rollback **EE** nghĩa là đưa job quay về image digest đã biết hoạt động, không nhất thiết rollback trạng thái máy đích. Nếu một playbook mới đã thay cấu hình DB hay nâng version ứng dụng, dùng EE cũ không tự hoàn tác những thay đổi đó. Luôn phân biệt rollback công cụ chạy Ansible với rollback hạ tầng/ứng dụng.

### 8.3. Có nên làm một EE cho mọi team?

Một EE chung giúp giảm trùng lặp và dễ quản lý, nhưng càng nhiều dependency càng tăng kích thước, bề mặt lỗ hổng và nguy cơ xung đột phiên bản.

Phương án thường hợp lý:

- **Base EE chuẩn:** ansible-core/runner, collection thiết yếu, chính sách CA và công cụ cơ bản.
- **EE chuyên AWS/cloud:** SDK, cloud collections cần thiết.
- **EE chuyên Windows:** `pywinrm`/`pypsrp` cùng Windows collections.
- **EE chuyên network:** vendor collections/SDK phù hợp thiết bị mạng.
- **EE kiểm thử:** Molecule, lint/test utilities khi cần; không nhất thiết giống hệt image tối thiểu production.

Các EE có thể được quản lý bởi nhóm Platform với lịch cập nhật, kiểm thử và inventory sử dụng rõ ràng.

## 9. Những thứ nên cấp ở runtime thay vì đóng vào EE

Image có thể được tải về, sao chép và dùng lại ở nhiều nơi. Vì thế, **không đặt secret và dữ liệu riêng từng môi trường trong các layer của image**.

| Nguồn dữ liệu | Có nên bake vào image? | Cách quản lý phù hợp |
|---|---|---|
| `ansible-core`, collection, SDK | Có | Pin version, build/test và quét lỗ hổng |
| Inventory host production | Thường không | Mount/project inventory hoặc inventory plugin được quản trị |
| SSH private key, token AWS, mật khẩu WinRM | **Không** | Credential store, workload identity, SSH agent, secret mount |
| Mật khẩu dùng mở Ansible Vault | **Không** | Password client/credential manager ở runtime |
| CA public/internal đã phê duyệt | Có thể, hoặc mount | Theo vòng đời PKI và chính sách image |
| `ansible.cfg` | Có thể, nhưng cân nhắc context | Phân biệt cấu hình chung với cấu hình riêng từng project |
| Playbook, roles nội bộ | Thường nằm ở project | Mount workspace hoặc artifact playbook revision cụ thể |
| Registry login token | Không | Credential của Podman/registry hoặc platform secret store |

**Cảnh báo build-time secrets:** ngay cả khi xóa secret bằng lệnh `RUN rm ...` ở bước sau, secret có thể vẫn tồn tại trong một layer trước hoặc build log/cache. Không đưa secret thật qua `COPY`, `ARG` hoặc các biến build được ghi lại. Dùng cơ chế secret mount/build credential phù hợp khi thực sự cần tải dependency từ registry nội bộ, và kiểm tra lịch sử image.

### 9.1. Khác biệt giữa bảo vệ mã nguồn và bảo vệ môi trường chạy

Ansible Vault giúp mã hóa biến nhạy cảm trong repository. EE giúp đóng gói toolchain. IAM/RBAC, SSH/WinRM và account quyền tối thiểu giúp giới hạn điều job được phép làm. Đây là **ba lớp khác nhau**, không thay thế cho nhau.

Ví dụ credential cloud có thể được giữ kín trong Vault, nhưng nếu IAM policy của nó có quyền Administrator, EE vẫn có thể thực thi một tác vụ nguy hiểm bằng credential đó. Ngược lại, một image sạch không tự bảo vệ nội dung `--diff` nếu task làm lộ secret ra CI log.

### 9.2. Về đường dẫn và mạng

- Container EE có filesystem và network namespace theo runtime. Project path trên host phải được bind mount hoặc do navigator/runner chuyển vào container.
- Certificate nội bộ phải nằm trong trust store mà **chương trình bên trong EE** thực sự đọc, không chỉ trust store laptop.
- DNS/route/proxy của môi trường chạy job ảnh hưởng SSH, WinRM và cloud API.
- Trên kiến trúc CPU khác nhau (`amd64`/`arm64`), digest của manifest list và image thực thi có thể liên quan nhiều image nền khác nhau; kiểm tra platform được phê duyệt.
- Hành vi user/root trong container ảnh hưởng quyền đọc file mount, không có nghĩa tự động có quyền root trên managed node.

## 10. Kiểm thử khả năng tái lập trước khi phát hành

Một EE chỉ thực sự hữu ích khi nhóm có **quy trình xác minh rõ ràng**.

### 10.1. Ma trận kiểm thử gợi ý

| Cấp kiểm tra | Câu hỏi | Cách xác minh |
|---|---|---|
| Definition | Schema đúng và path dependency hợp lệ? | `ansible-builder create` và review `context/Containerfile` |
| Build | Image có thể dựng từ source được phê duyệt? | `ansible-builder build` trên builder được quản trị |
| Component | Đúng Python, Ansible, collection và SDK? | `ansible --version`, `ansible-galaxy collection list`, import library |
| Syntax | Playbook/role dùng FQCN và cấu trúc hợp lệ? | `--syntax-check` trên project thực |
| Smoke | Module có thực thi trong EE? | `smoke.yml` trên localhost |
| Integration | Inventory, SSH/WinRM, cloud SDK chạy với quyền thử nghiệm? | Canary/lab với credential quyền tối thiểu |
| Idempotence | Chạy lại role không đổi trạng thái ngoài dự kiến? | Molecule hoặc hội tụ lặp trên máy thử |
| Supply chain | Image/dependency có nguồn tin cậy và không có lỗi nghiêm trọng chưa xử lý? | Scan, provenance, kiểm tra signature/digest theo chính sách |
| Production readiness | CI/AWX dùng đúng digest, config, credential và network? | Job thử được ghi nhận đầy đủ revision và kết quả |

`--syntax-check` không bảo đảm SDK có thể gọi API thật. `--check` chỉ mô phỏng những module hỗ trợ. `--diff` có thể lộ nội dung nhạy cảm; với dữ liệu bí mật cần hạn chế log và `no_log` thích hợp.

### 10.2. Kiểm thử drift của dependency

Giả sử developer chỉ cài thêm Python library trên laptop rồi job chạy thành công, trong khi CI vẫn dùng EE cũ. Đó là **dependency drift**, không phải bằng chứng image cần thiết đã hoàn chỉnh.

Để phát hiện:

1. Chạy smoke và test tích hợp **trong image EE**, không dựa vào Python global trên host.
2. Kiểm tra `ansible --version` và `ansible-galaxy collection list` **từ bên trong image**.
3. Nếu thiếu Python SDK, thêm nó vào definition, rebuild và tạo image digest mới.
4. Dùng cùng digest đó cho developer/CI/AWX trước khi kết luận lỗi đã sửa.
5. Không giải quyết bằng cách `pip install` thủ công vào container đang chạy; thay đổi ấy sẽ mất khi tạo container mới.

### 10.3. Kiểm thử quyền tối thiểu

Cần tối thiểu một job được chạy với **danh tính lab**:

- Cloud API read-only phải hoạt động bằng role chỉ có quyền đọc cần thiết.
- Nếu cần SSH, user và private key được cấp ở runtime phải chỉ có quyền trên host đã chọn.
- Job cần truy cập secret manager được cấp đúng namespace/path.
- Cố gắng gọi API ngoài phạm vi cho phép phải bị từ chối, nếu chính sách thử nghiệm cho phép kiểm tra âm tính.

EE giúp giữ dependency đồng nhất, nhưng **không tự giới hạn API permissions**. Quyền của job phải được kiểm soát qua IAM/RBAC và credential configuration.

## 11. Các lỗi phổ biến và cách xử lý

| Triệu chứng | Lớp cần kiểm tra | Hướng xử lý |
|---|---|---|
| `ansible-builder` báo schema không hợp lệ | Definition/schema | Kiểm tra `version: 3` và tên khóa hỗ trợ của bản Builder |
| Build lỗi `No package matching ...` | OS image/package manager | Kiểm tra base image, dnf repository, tên system package |
| `pip` báo phiên bản Python không tương thích | Python + ansible-core/SDK | Kiểm tra base interpreter và metadata hỗ trợ phiên bản |
| `ansible-galaxy` không tải collection | Galaxy/Hub network hoặc credential | Kiểm tra URL, proxy, CA, version và quyền truy cập |
| Playbook báo `couldn't resolve module/action` | Collection/FQCN/search path | Kiểm tra collection trong **image chạy job**, không chỉ host |
| `ModuleNotFoundError: boto3` | Python dependency tại nơi module chạy | Xác định task chạy localhost/EE hay managed node; cài SDK đúng chỗ |
| Job local thành công, CI lỗi | Image/config/inventory/secret khác nhau | So sánh image digest, revision repo, mounts, Ansible settings và credential |
| EE chạy `localhost` trả facts khác laptop | Namespace container | Đây có thể là đúng thiết kế; phân biệt host OS và container |
| `Permission denied` đọc SSH key hoặc project | User/mount và SELinux context | Kiểm tra quyền file, mount, container options và policy |
| SSH timeout dù collection đúng | Network/runtime/host | Kiểm tra route, DNS, firewall và SSH authentication |
| WinRM không kết nối được | Controller dependency + Windows endpoint | Kiểm tra `pywinrm`, HTTPS, cert, account và PowerShell trên máy Windows |
| Image tag đúng nhưng hành vi đổi | Tag bị thay image | Kiểm tra digest và build metadata, không chỉ tag |
| Build lại cùng YAML nhưng hash khác | Base/package/transitive dependency thay | Pin đầy đủ hơn, lưu lock/provenance hoặc dùng artifact cũ đã kiểm thử |
| `--check` pass nhưng chạy thật thất bại | Giới hạn mô phỏng | Test thực trên canary và kiểm chứng state/application |
| Image quá lớn, nhiều CVE | Cài quá nhiều dependency | Tách EE theo mục đích, cập nhật base và loại bỏ gói không cần |

### 11.1. Quy trình xử lý lỗi “works on my machine”

~~~text
1. Cùng commit playbook/role/collection?
2. Cùng image digest, hay chỉ cùng tag?
3. Cùng Python, ansible-core, collection và SDK bên trong image?
4. Cùng inventory/variables/ansible.cfg và đường dẫn mount?
5. Cùng quyền IAM/SSH/WinRM, CA và network?
6. Cùng managed node, trạng thái API và dữ liệu đầu vào?
7. Cùng check-mode, verbosity và giới hạn host?
~~~

Nếu lỗi chỉ xuất hiện trên CI, hãy xác minh những điểm này theo thứ tự. Đừng đẩy quyền Administrator lên CI hay thay image bằng `latest` chỉ vì build/playbook đang lỗi.

## 12. Bài tập thực hành: đưa Ansible vào một EE có thể chia sẻ

**Tình huống:** Nhóm có một role cấu hình Linux dùng `ansible.posix` và Jinja2. Developer A chạy đúng, developer B báo thiếu collection, CI báo lỗi Python dependency; production controller lâu nay được cấu hình thủ công.

### Yêu cầu

1. Mô tả ba nguyên nhân khiến cùng playbook chạy khác nhau dù không sửa YAML.
2. Tạo project theo mục 5, có `execution-environment.yml` v3 và `requirements.yml` chốt collection.
3. Giải thích vai trò của `ansible-core`, `ansible-runner`, collection, Python package và system package trong image.
4. Chạy `ansible-builder create` và kiểm tra build context. Xác định lớp nào cài `jmespath` và lớp nào cài `ansible.posix`.
5. Build image lab bằng `ansible-builder build`, kiểm tra metadata và chạy `ansible --version`/`ansible-galaxy collection list` từ bên trong image.
6. Chạy `smoke.yml` qua `ansible-navigator` trên localhost rồi giải thích vì sao fact của localhost trong EE không nhất thiết giống fact của laptop.
7. Dùng một host Linux lab đã được cho phép truy cập; kiểm tra inventory bằng `--list-hosts` và chạy `ansible.builtin.ping` qua EE.
8. Thử xóa `jmespath` khỏi definition, build image thử khác tên và quan sát lỗi import trong smoke. Sau đó đưa dependency trở lại và kiểm tra.
9. Dùng cùng image đã kiểm thử ở CI và môi trường phát triển. Phân biệt tag và digest; nêu cách chứng minh chúng đang chạy cùng artifact.
10. Thiết kế cách cấp SSH key hoặc token cloud **ở runtime** mà không ghi nó vào image layer hoặc log.
11. Thêm scenario Molecule hoặc kiểm tra role lặp lại để đo idempotence; giải thích vì sao EE không tự bảo đảm `changed=0`.
12. Lập kế hoạch nâng bản EE khi có cập nhật bảo mật: rebuild, scan, test, phát hành digest mới, chạy canary và rollback khi cần.

### Câu hỏi kiểm tra

- Tại sao một `requirements.yml` chỉ liệt kê collection chưa đủ để tái lập toàn bộ controller?
- EE có chứa inventory và mật khẩu production theo mặc định không?
- Nếu `amazon.aws.ec2_instance_info` chạy trên `localhost`, boto3 phải được cài ở đâu?
- Nếu `ansible.builtin.ping` gọi Linux host bị lỗi Python, nên kiểm tra EE hay Python trên managed node?
- Vì sao image tag `platform-ee:1.0` không phải bằng chứng tuyệt đối rằng hai job dùng cùng bytes?
- Khi cập nhật image, ai chịu trách nhiệm cập nhật credential, CA và quyền truy cập runtime?
- Tại sao rollback image EE không tự rollback thay đổi đã áp dụng lên hệ thống đích?

**Tiêu chí đạt:** Người học giải thích được ranh giới EE, tạo definition v3 có dependency rõ ràng, kiểm tra image và module chạy bên trong, biết sử dụng cùng artifact cho developer/CI/AWX, bảo vệ bí mật ngoài image và phân biệt tái lập runtime với kết quả hội tụ của hạ tầng.

## 13. Tổng kết và nguồn tham khảo

**Execution environment là “bộ điều khiển Ansible có thể đóng gói”**: cùng Python, Ansible core, runner, collections, SDK và gói OS cần thiết. Nó giảm phụ thuộc vào cấu hình laptop/CI host và tạo đơn vị triển khai có thể kiểm thử, scan, ký, phát hành và dùng lại trên nhiều hệ thống.

**Tái lập đầy đủ đòi hỏi nhiều hơn một container.** Hãy quản lý phiên bản/digest của EE, revision của playbook, inventory, variables, bí mật runtime, quyền tối thiểu và trạng thái managed node. Kết hợp EE với roles, collections, Vault, `--check --diff`, Molecule và canary để vừa duy trì môi trường chạy nhất quán, vừa kiểm chứng thay đổi trên hạ tầng thật.

Tài liệu chính thức để đối chiếu với phiên bản đang sử dụng:

- [Ansible Builder — Introduction](https://docs.ansible.com/projects/builder/en/latest/index.html): khái niệm, phạm vi và cách build EE.
- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/latest/definition/): schema v3, `dependencies`, `images` và tùy chọn build.
- [Ansible Builder — CLI usage](https://docs.ansible.com/projects/builder/en/stable/usage/): `build`, `create`, `--tag` và `--container-runtime`.
- [Ansible Community — Building your first EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): mẫu thực hành.
- [Ansible Community — Running your EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): chạy bằng `ansible-navigator` trên localhost/managed node.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): `--ee`, `--eei`, `--mode` và các tùy chọn runtime.

