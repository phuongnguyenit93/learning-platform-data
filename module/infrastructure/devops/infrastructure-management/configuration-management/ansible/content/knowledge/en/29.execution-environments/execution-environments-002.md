# Phân biệt Python virtual environment và execution environment dạng container

Trong quá trình tự động hóa hạ tầng bằng Ansible, một playbook có thể chạy thành công trên laptop của người viết nhưng thất bại khi chuyển sang máy CI/CD hoặc Automation Controller: nơi này thiếu collection, nơi khác dùng Python không tương thích, hoặc module cần một thư viện hệ điều hành chưa được cài. Hai cách phổ biến để quản lý môi trường chạy Ansible là **Python virtual environment (venv)** và **Ansible execution environment (EE) dạng container**.

Cả hai đều giúp hạn chế sai khác giữa các môi trường phát triển, nhưng phạm vi cô lập hoàn toàn khác nhau:

- **Python venv:** chủ yếu tách **gói Python** được cài bằng `pip` cho một interpreter trên máy điều khiển. Hệ điều hành, thư viện hệ thống và nhiều công cụ dòng lệnh vẫn do host cung cấp.
- **Container-based EE:** dùng **container image** chứa Ansible, collections, các gói Python và các dependency hệ điều hành phía môi trường thực thi, cùng cách chạy tương ứng bằng Podman/Docker và công cụ như `ansible-navigator` hoặc `ansible-runner`.

Bài thuộc chương **Môi trường thực thi**, hướng dẫn thiết kế và thực hành hai cách trên trong bối cảnh dùng inventory, playbook, roles, collections và Ansible Vault để cấu hình nhiều host một cách nhất quán. **EE không thay thế việc quản lý Python và phần mềm trên máy đích**: đó là ranh giới quan trọng cần hiểu trước khi triển khai.

## 1. Hiểu đúng nơi Ansible và các module chạy

Trong một lần thực thi, có ít nhất hai phía:

1. **Control node / execution side:** nơi chạy `ansible-playbook`, đọc inventory, nạp role/collection, thực hiện template và lookup/filter/controller-side plugin, rồi tạo kết nối.
2. **Managed node / target:** Linux, Windows hoặc thiết bị mạng được quản lý. Tùy module và connection plugin, một phần code chạy trên target, trên controller hoặc thông qua API/CLI của thiết bị.

```mermaid
flowchart LR
    A["Git: playbook, inventory,<br/>roles, requirements"] --> B["Môi trường chạy Ansible"]
    B --> C["Plugin + module action<br/>+ SSH / WinRM / API"]
    C --> D["Managed node Linux"]
    C --> E["Managed node Windows"]
    C --> F["Network device"]
    subgraph CONTROL["Control node"]
      B
    end
```

Ví dụ, `ansible.builtin.template` kết xuất Jinja2 ở phía controller, rồi chuyển file đến target. Một module Python chạy qua SSH thường cần Python phù hợp **trên máy đích**; nếu EE chứa `requests` nhưng module cần `python3-apt` trên Ubuntu đích, thư viện trong container **không tự xuất hiện** trên Ubuntu đó.

### Hai lớp cô lập và mối quan hệ

```text
Máy phát triển / máy CI
│
├─ Phương án A: Python virtual environment
│   ├─ Python interpreter được chọn trên host
│   └─ site-packages riêng: ansible-core, ansible-lint, pywinrm...
│      (các thư viện OS và executable phần lớn vẫn lấy từ host)
│
└─ Phương án B: container execution environment
    └─ Image có OS user-space riêng
        ├─ Python + ansible-core / ansible-runner
        ├─ Ansible collections + roles được đóng gói phù hợp
        ├─ Python libraries
        └─ System libraries, OpenSSH, các chương trình cần thiết
        (kernel, container runtime, network và quyền truy cập vẫn liên quan host)
                |
                v
          SSH / WinRM / HTTP API đến các target
```

Phân biệt rõ: khi chạy Ansible trong EE, **Ansible control process chạy bên trong container**; thiết bị quản lý ở ngoài container trừ khi ta chủ động chọn kiểu test localhost/container. Container không phải là bản sao của mọi target.

## 2. Bảng so sánh venv và EE

| Tiêu chí | Python virtual environment | Execution environment dạng container |
| --- | --- | --- |
| Đối tượng cô lập chính | Thư viện Python và lệnh Python cài trong venv. | User-space của môi trường chạy Ansible: Python, collections, thư viện hệ thống, tool CLI, file trong image. |
| Cần công cụ gì? | Python với `venv`, `pip`; `ansible-core` cài vào venv. | Container runtime (Podman/Docker), container image; thường dùng `ansible-builder` để build, `ansible-navigator` hoặc `ansible-runner` để chạy. |
| Hệ điều hành được mang theo? | Không; dùng OS của host. | Có filesystem/user-space từ base image nhưng dùng kernel của host/container infrastructure. |
| Gói OS | Cài ngoài venv trên host (ví dụ `ssh`, thư viện native, compiler). | Có thể đưa vào image bằng package manager trong quá trình build. |
| Python dependencies | `requirements.txt` và `pip install`. | Khai báo trong `execution-environment.yml` hoặc file Python requirements, rồi build thành image. |
| Collections/roles | Cài riêng bằng `ansible-galaxy`; thường **không được `pip freeze` ghi lại**. | Khai báo Galaxy requirements; builder đưa collections và dependency phù hợp vào image. |
| Khả năng mang sang máy khác | Cần tạo lại venv trên host với Python/OS phù hợp. | Phân phối image tới runtime tương thích; dùng digest để cố định đúng image. |
| Chia sẻ giữa developer và CI | Tạo venv lại trên từng máy; có thể khác thư viện OS. | Cùng một image digest chạy trên developer/CI/controller, giảm khác biệt user-space. |
| Mức độ vận hành | Nhẹ, phù hợp local development và bước kiểm tra. | Cần build, registry, quét bảo mật, quản lý image và container engine. |
| Bảo vệ secret | Phụ thuộc quyền host, secret manager, Vault và log. | Vẫn phụ thuộc quyền host, volume mount, credential injection, Vault và log; image **không tự cấp quyền hoặc che secret**. |
| Managed node | Vẫn phải kiểm tra dependency trên target. | Vẫn phải kiểm tra dependency trên target. |

**Kết luận lựa chọn:** venv thường đủ khi mục tiêu là cô lập `ansible-core` và vài Python package để phát triển/thử nghiệm nhanh trên một host đã chuẩn hóa. EE phù hợp khi cần đóng gói cả các dependency không phải Python, đưa môi trường chạy Ansible lên registry và tái sử dụng nhất quán giữa CI, automation platform và nhiều đội vận hành.

## 3. Thực hành A — Tạo Python virtual environment cho Ansible

Giả sử control node là Linux, macOS hoặc WSL đã có Python phù hợp với phiên bản Ansible muốn chạy. Ví dụ dùng Python 3.13 với `ansible-core` 2.22.0; trước khi áp dụng ở môi trường thật, hãy đối chiếu [bảng hỗ trợ Python của Ansible](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html) và chính sách phiên bản của tổ chức.

### 3.1. Tạo và kích hoạt venv

```bash
python3.13 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install 'ansible-core==2.22.0'
ansible --version
python -m pip show ansible-core
```

Nếu dùng PowerShell với Python cho công việc Python chung, cách kích hoạt venv thường là `.venv\Scripts\Activate.ps1`. **Ansible control node không được hỗ trợ chạy trực tiếp trên Windows gốc** như môi trường Linux; hãy dùng WSL/Linux container hoặc một controller Linux phù hợp khi vận hành Ansible.

Khi venv hoạt động, lệnh `ansible-playbook` trỏ đến bản Ansible đã cài trong venv. Nhưng lệnh `ssh`, thư viện OpenSSL do host cung cấp, chứng chỉ CA của host, các driver native và nhiều tiện ích khác **không được `venv` đóng gói**.

### 3.2. Cài collection riêng và xác nhận

Ví dụ dự án cần `ansible.posix`:

**`requirements.yml`**:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
```

**`ansible.cfg`** tại gốc dự án:

```ini
[defaults]
collections_path = ./.ansible/collections
```

Lệnh cài:

```bash
mkdir -p .ansible/collections
ansible-galaxy collection install -r requirements.yml \
  -p ./.ansible/collections

ansible-galaxy collection list -p ./.ansible/collections
ansible-doc ansible.posix.sysctl
```

Phiên bản collection trong ví dụ cần được xác minh tương thích với `ansible-core` và nguồn Galaxy đang dùng. Ansible cài vào `.ansible/collections/ansible_collections/<namespace>/<collection>`; đường dẫn `collections_path` phải chỉ tới **thư mục cha của `ansible_collections`**.

Điểm dễ quên: `python -m pip freeze` **không ghi lại danh sách collections** và cũng không ghi lại các package OS ngoài `pip`. Muốn tái tạo môi trường venv, tối thiểu phải quản lý hai nhóm: `requirements.txt` (Python) và `requirements.yml` (Galaxy), kèm tài liệu về Python, OS và dependency hệ thống.

### 3.3. Lưu phiên bản và tái tạo

```bash
python -m pip freeze > requirements-python.lock.txt

# Trên máy thứ hai có Python tương thích:
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-python.lock.txt
ansible-galaxy collection install -r requirements.yml \
  -p ./.ansible/collections
```

Đây là hướng minh họa cách lưu danh sách package từ môi trường đã dùng. **Không sao chép nguyên thư mục `.venv` qua hệ điều hành hoặc đường dẫn khác rồi kỳ vọng hoạt động**, vì executable và metadata môi trường có thể trỏ tới Python/đường dẫn của máy cũ. Cần tạo lại từ dependency đã phê duyệt.

Ngay cả khi `pip freeze` và `requirements.yml` giống hệt, hai máy khác OS, CPU architecture, chứng chỉ, SSH client hoặc system library vẫn có thể chạy khác nhau. Venv là lớp cô lập Python, **không phải snapshot đầy đủ của môi trường Ansible**.

## 4. Thực hành B — Tạo execution environment dạng container

**Ansible Builder** xây dựng container image cho một EE từ file định nghĩa `execution-environment.yml`. Theo tài liệu **Builder 3.x**, file dùng `version: 3` và có thể khai báo base image, `ansible-core`, `ansible-runner`, collections, Python requirements và system requirements.

### 4.1. Chuẩn bị công cụ

Trên Linux control node, cần:

- Podman hoặc Docker đã cài, có quyền build/run container;
- `ansible-builder` phiên bản hỗ trợ schema 3 (ví dụ nhánh 3.x);
- `ansible-navigator` để thao tác với EE khi chạy playbook;
- Kết nối tới registry/container image và Galaxy (hoặc nguồn nội bộ đã cấu hình).

Ví dụ tạo môi trường **chỉ để chạy builder/navigator**:

```bash
python3.13 -m venv .tools-venv
source .tools-venv/bin/activate
python -m pip install 'ansible-builder>=3,<4' ansible-navigator

ansible-builder --version
ansible-navigator --version
podman --version
```

Ở đây chính **Ansible Builder** và **Navigator** có thể được cài trong một venv trên host, còn **nội dung Ansible dùng thực thi playbook** sẽ nằm trong container image. Hai phương pháp **có thể kết hợp**, không loại trừ nhau.

Các lệnh được viết cho host có Podman. Nếu dùng Docker, cấu hình `--container-runtime docker` và đảm bảo daemon/permission đã được thiết lập.

### 4.2. Cấu trúc thư mục

```text
ansible-ee-lab/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── inventory.ini
└── lab.yml
```

Các file đầu vào được giữ trong Git. Image được build từ chúng và base image đã chọn; bản build hoàn chỉnh có thể được đưa lên registry và dùng lại trên nhiều runner.

### 4.3. Định nghĩa EE theo schema version 3

**`execution-environment.yml`**:

```yaml
---
version: 3

images:
  base_image:
    name: registry.fedoraproject.org/fedora:43

dependencies:
  ansible_core:
    package_pip: "ansible-core==2.22.0"
  ansible_runner:
    package_pip: "ansible-runner"
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

**`requirements.yml`**:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
```

**`requirements.txt`**:

```text
requests==2.32.5
```

**`bindep.txt`**:

```text
openssh-clients [platform:rpm]
```

Giải thích:

- `version: 3` là phiên bản **schema của Ansible Builder**, không phải version của Ansible hay image.
- `images.base_image.name` chọn hệ điều hành user-space cho EE. Ví dụ Fedora 43 được chọn vì dùng `dnf` và Python đủ mới cho bản Ansible minh họa. Base image ở tag có thể được cập nhật; bản production nên khóa **digest** và kiểm tra chính sách vòng đời của image.
- `ansible_core` xác định Ansible được cài **trong image**. `ansible_runner` hỗ trợ một số công cụ điều phối chạy EE.
- `galaxy` lấy collections từ `requirements.yml`; `python` lấy Python libraries; `system` lấy gói hệ điều hành theo định dạng **bindep**.
- `openssh-clients` là ví dụ gói OS để có SSH client trong image, nếu base image chưa cung cấp. Những gói phụ thuộc thực tế sẽ tùy connection plugin và nội dung playbook.

Đây là **ví dụ xây dựng EE**, không phải image hoặc dependency đã được build trong bài. Trước khi dùng thật, xác nhận tag Fedora còn tồn tại, phiên bản core/collection/runner tương thích, và các phiên bản Python/system đáp ứng yêu cầu. Có thể khóa cả `ansible-runner` và image digest để nâng mức tái lập; `ansible-runner` trong ví dụ chưa được khóa phiên bản nên chưa đạt mức reproducibility nghiêm ngặt.

**Lưu ý về base image:** theo yêu cầu hiện hành của **Ansible Builder 3.x**, base image phải thuộc họ **RPM và có `dnf`/`microdnf`**. Không lấy một image Ubuntu/Debian/Alpine tùy ý làm base cho builder rồi giả định sẽ thành công. Đây là **yêu cầu của công cụ builder**, không phải giới hạn về OS của các **managed nodes** mà Ansible trong EE có thể quản lý. EE xây trên Fedora vẫn có thể kết nối và quản lý Ubuntu hoặc thiết bị mạng từ xa.

### 4.4. Build, xem kết quả và kiểm tra image

Trong thư mục `ansible-ee-lab`:

```bash
# Chỉ tạo build context để kiểm tra Dockerfile/Containerfile
ansible-builder create

# Build image thực sự bằng Podman
ansible-builder build \
  --tag localhost/ansible-lab-ee:1.0 \
  --container-runtime podman

# Xác nhận image đã có trên máy
podman images localhost/ansible-lab-ee

# Kiểm tra phiên bản Ansible từ chính image
podman run --rm \
  --entrypoint ansible \
  localhost/ansible-lab-ee:1.0 \
  --version
```

`ansible-builder create` tạo build context và `Containerfile`, **không build image**. `ansible-builder build` xây image từ cùng định nghĩa và phụ thuộc. Việc build thực sự cần mạng hoặc registry nội bộ có sẵn, quyền Podman/Docker và khả năng cài các gói hệ thống. Không nhầm việc **tạo build context thành công** với việc image đã sẵn sàng.

Tùy cấu hình registry và container runtime, tên `localhost/ansible-lab-ee:1.0` là tag cục bộ. Để chia sẻ với CI hoặc Automation Controller, cần gắn tag registry, push image qua một pipeline có quyền và dùng reference/digest được phê duyệt. **Không coi tag mutable là một khóa bất biến.**

### 4.5. Chạy playbook bằng EE

**`inventory.ini`**:

```ini
[lab]
localhost ansible_connection=local
```

**`lab.yml`**:

```yaml
---
- name: Kiểm tra Ansible chạy trong execution environment
  hosts: lab
  gather_facts: false

  tasks:
    - name: Xác nhận phiên bản core trong image
      ansible.builtin.assert:
        that:
          - ansible_version.full is version('2.22.0', '>=')
          - ansible_version.full is version('2.23.0', '<')
        success_msg: "Đã chạy đúng nhánh ansible-core 2.22"

    - name: In thông tin phiên bản đang thực thi
      ansible.builtin.debug:
        var: ansible_version.full
```

Chạy:

```bash
ansible-navigator run lab.yml \
  -i inventory.ini \
  --mode stdout \
  --execution-environment true \
  --execution-environment-image localhost/ansible-lab-ee:1.0 \
  --container-engine podman
```

`ansible-navigator` điều phối quá trình chạy Ansible trong EE. `--mode stdout` phù hợp CI và terminal không tương tác; `--execution-environment-image` chỉ đúng image cần dùng. Với `localhost` trong inventory, lệnh `connection: local` chạy **bên trong container**; nó **không cấu hình host Linux bên ngoài container** trừ khi ta thiết kế kết nối và mount phù hợp. Playbook trên chỉ đọc phiên bản và chạy `assert`/`debug`, không sửa hệ thống.

Để điều khiển máy từ xa, thay inventory bằng host thật và cấu hình SSH/WinRM/network_cli, credential, chứng chỉ, network routes và `become` theo nhu cầu. Khi chạy từ EE, **đường dẫn file trong playbook phải có mặt trong container**: Navigator/Runner thường xử lý mount dự án theo cơ chế của chúng, nhưng thư mục tùy ý, tệp vault password, SSH key/agent, inventory ngoài dự án, certificate bundle hoặc socket phải được cấu hình truyền vào **có chủ đích**. Đừng mặc định toàn bộ filesystem của host luôn hiển thị trong EE.

## 5. Điều gì thật sự được tái lập?

Một trong những lợi thế chính của EE là có thể kiểm soát user-space của môi trường chạy Ansible. Tuy nhiên, tính tái lập có nhiều mức:

| Mức | Ví dụ | Điều còn có thể thay đổi |
| --- | --- | --- |
| Chỉ dùng venv | `pip install ansible-core` trên từng laptop. | Python/OS, dependency ngoài Python, package version chưa khóa. |
| Venv có version pin | `ansible-core==2.22.0` và Python lockfile. | System packages, SSH, CA, CPU/OS, collections nếu cài riêng. |
| EE theo tag | `localhost/ansible-lab-ee:1.0`. | Image có thể build lại hoặc tag bị ghi đè với nội dung khác. |
| EE theo image digest | `registry.example.invalid/team/ansible-ee@sha256:...`. | Kernel/runtime host, network, secret, inventory và managed nodes vẫn biến đổi. |
| EE + quy trình CI chuẩn | Digest cố định, dependency review, test, image scanning, chữ ký. | Trạng thái hạ tầng thực tế và nguồn dữ liệu/secret bên ngoài. |

**Khóa phiên bản `requirements.yml` và `requirements.txt` không đủ** nếu base image được trỏ tới tag di động. Muốn định danh chắc chắn image được dùng trong một lượt deploy, lưu **digest** của image đã build và bảo đảm registry không xóa artifact trong thời gian cần tái triển khai/điều tra.

Một EE vẫn có thể bị ảnh hưởng bởi network, DNS, proxy, certificate, quyền Podman rootless, host architecture và hệ thống mục tiêu. Cùng image digest nhưng user credential hoặc inventory khác có thể dẫn đến kết quả khác nhau; EE tạo môi trường control node nhất quán, **không bảo đảm tất cả playbook idempotent hoặc đúng hành vi nghiệp vụ**.

## 6. Trường hợp sử dụng: chọn venv, EE hay kết hợp?

### Phát triển nhanh một role trên laptop

Nếu đang học một role chỉ dùng `ansible.builtin.copy`, `template` và kết nối đến máy lab, venv là lựa chọn nhẹ. Bạn cài Ansible riêng cho dự án, thêm `ansible-lint`, kiểm tra cú pháp và debug nhanh.

Chọn venv khi OS và công cụ hệ thống của máy phát triển đã được quản lý tốt; nếu gặp dependency native hoặc cần chia sẻ môi trường cho nhiều thành viên, chuyển sang EE có thể giảm sai khác.

### Chạy CI/CD qua nhiều project và runner

EE hữu ích khi pipeline phải chạy nhiều repository với bộ collection/Python dependency khác nhau. CI lấy image đã qua kiểm thử, mount checkout dự án và chạy playbook qua Runner/Navigator. Cùng một EE digest có thể dùng ở staging và production để giữ ổn định phía controller.

Vẫn cần quản lý inventory, credential, Vault ID, chính sách truy cập và phê duyệt triển khai riêng; **không đưa mật khẩu production vào image**.

### Dùng Ansible Automation Platform hoặc automation controller

Nhiều nền tảng điều phối Ansible chạy job thông qua execution environment image. Team đóng gói image chứa collections, custom plugins và dependencies; platform chọn image phù hợp với job template. Nếu role cần chương trình hoặc thư viện native, khai báo chúng ở EE giúp tránh việc mỗi worker node phải cài thủ công.

Khả năng lựa chọn image, mount và truyền credential phụ thuộc phiên bản/sản phẩm cụ thể; cần tuân thủ tài liệu của controller đang triển khai.

### Cần hai môi trường cùng tồn tại

Một người có thể dùng **venv để chạy `ansible-builder`/`ansible-lint`** trên laptop, và dùng **EE để chạy playbook**. Sự kết hợp này thường hợp lý: tools được quản lý bằng venv; runtime Ansible được đóng gói trong container. Khi debug, phải nhìn rõ lỗi phát sinh ở **tool trên host**, **quá trình build image**, **quá trình chạy trong EE**, hay **managed node**.

## 7. Phụ thuộc đặt sai nơi là lỗi phổ biến nhất

Giả sử playbook dùng một module Python để gọi API bên ngoài hoặc module kết nối máy Windows. Phải xác định nơi đoạn code cần thư viện:

| Dependency | Thường cần ở đâu? | Ghi chú |
| --- | --- | --- |
| `ansible-core`, plugin phía controller | Venv hoặc EE | Phải tương thích Python control. |
| Collection `cisco.ios`, `ansible.posix` | Đường collection của controller/EE | Có thể đóng gói trong image hoặc cài cho venv; cần kiểm tra `requires_ansible`. |
| `pywinrm` / `pypsrp` | Controller/EE khi sử dụng connection tương ứng | Thư viện kết nối Windows thường cần ở phía Ansible control node. |
| `openssh-clients` | Host control hoặc trong EE | Dùng khi connection cần executable SSH. |
| `python3-apt` | Managed Ubuntu/Debian cho module apt trong trường hợp cần | Cài trong EE **không tự làm nó có mặt trên target**. |
| Python interpreter cho remote Linux | Managed node | Kiểm tra `ansible_python_interpreter` và khả năng tự phát hiện interpreter. |
| Chương trình `systemctl` | Managed Linux dùng systemd | Đưa `systemctl` vào EE không biến một target không có systemd thành có. |
| Credential SSH, CA certificate, Vault password | Nguồn bí mật/host platform cấp vào runtime | Không đưa cố định vào image hoặc Git. |

Ví dụ minh họa: cài `pywinrm` trong venv/EE có thể giải quyết lỗi controller không có thư viện cần cho kết nối Windows. Nhưng nếu target Ubuntu không có Python hoặc thiếu `python3-apt` mà module yêu cầu, phải sửa **trạng thái target**, không phải thêm package đó vào EE một cách mù quáng.

Một số network module chạy phần lớn logic ở phía controller thông qua `network_cli`, `httpapi` hoặc `netconf` và có dependency riêng. Luôn kiểm tra trang `Requirements` của module/connection plugin để biết chính xác yêu cầu nằm ở controller hay thiết bị.

## 8. Quản lý bí mật và quyền khi dùng EE

Container không phải kho bí mật và **không tự là ranh giới phân quyền đáng tin cho mọi trường hợp**. Các điểm cần kiểm soát:

- **Trong quá trình build:** không viết mật khẩu Galaxy, token registry hoặc SSH private key vào `execution-environment.yml`, `Dockerfile`/`Containerfile`, các lớp image hay file được commit. Dùng secret mount/build mechanism được platform hỗ trợ và kiểm tra không để sót credential trong build context/layer.
- **Khi chạy:** inject credential và Vault password qua secret manager của automation platform hoặc mount/cơ chế truyền có quyền hạn chế; cấp đúng file, path, socket/SSH agent và chứng chỉ cần thiết.
- **Với log:** `--diff`, `debug`, exception hoặc plugin có thể in giá trị đã được Vault giải mã; dùng `no_log: true` cho task nhạy cảm và kiểm soát artifact logs.
- **Với identity:** người được phép chạy một image không tự động được phép lấy password prod, chạy job prod hoặc `become` trên host. Quyền thực hiện do IAM/secret manager/CI policy và thông tin đăng nhập target quyết định.
- **Với mạng:** image có OpenSSH không bảo đảm container truy cập được thiết bị. Network namespace, firewall, DNS, proxy và danh sách egress vẫn phải được cấu hình.
- **Với image:** dùng registry tin cậy, quét lỗ hổng, cập nhật bản vá và ký/xác minh image khi có yêu cầu; kiểm soát ai có quyền push/retag.

Ansible Vault giải quyết việc mã hóa secret ở trạng thái lưu trữ, còn EE giải quyết packaging runtime. Hai cơ chế phục vụ các nhu cầu khác nhau và cần được vận hành cùng chính sách truy cập cụ thể.

## 9. Kiểm tra EE trước khi đưa vào vận hành

Sau khi build, chạy theo thứ tự để phân loại đúng lỗi:

1. **Build:** builder đọc schema v3, tải base image, cài collections/Python/system packages không lỗi.
2. **Inspect:** xác nhận image thực sự chứa bản `ansible-core` và collection mong đợi; ghi lại image digest và build metadata.
3. **Syntax:** chạy `--syntax-check` với inventory/playbook trong EE tương ứng.
4. **Check mode:** khi module hỗ trợ, xem `--check --diff` trên host staging và che secret.
5. **Converge:** chạy thật trên host lab đã được cấp quyền và xác nhận kết nối.
6. **Verify:** quan sát file/package/service/API/thiết bị mạng thực sự đạt yêu cầu.
7. **Idempotency:** chạy lại với cùng input, đánh giá `changed` không mong đợi.
8. **Promotion:** dùng cùng image digest và pipeline có phê duyệt khi chuyển từ staging sang production.

Một pipeline chỉ chạy thành công `ansible-builder build` chưa kiểm chứng playbook; một pipeline chỉ chạy syntax check chưa chứng minh image có đủ credential, dependency target hay khả năng kết nối đến production.

### Ma trận thử nghiệm hai cách chạy

| Ca thử | Venv | EE | Kỳ vọng |
| --- | --- | --- | --- |
| Nạp playbook chỉ dùng `ansible.builtin` | Có | Có | Cả hai chạy nếu Ansible đủ phiên bản. |
| Module cần Python package phía controller | Cài bằng pip vào venv | Build package vào image | Không có lỗi `ModuleNotFoundError` ở controller. |
| Module cần package OS trên controller | Cài trên host | Cài vào image qua bindep | Process Ansible tìm thấy package/executable đúng nơi. |
| Module cần Python trên managed Linux | Target phải có | Target vẫn phải có | EE không che lỗi thiếu Python trên target. |
| Chạy trên runner khác với cùng cấu hình | Có thể lệch system deps | Giảm lệch khi cùng image digest | Cần test kết nối, mạng, mount và secret riêng. |
| Plugin/collection thay phiên bản | Cài lại ở venv hoặc đường collections | Build image mới | Có thể so sánh image cũ/mới để phát hiện regression. |

## 10. Xử lý lỗi theo vị trí phát sinh

| Triệu chứng | Nguyên nhân cần xem | Hướng xử lý |
| --- | --- | --- |
| `ansible-playbook: command not found` sau khi cài vào venv | Chưa kích hoạt venv, `PATH` khác hoặc cài vào Python khác. | Kiểm tra `which ansible-playbook`, `python -m pip show ansible-core`, kích hoạt đúng venv. |
| `couldn't resolve module/action` | Thiếu collection hoặc đường tìm collections không khớp. | Kiểm tra `ansible-galaxy collection list` trong **đúng runtime** (venv/EE) và FQCN. |
| EE build lỗi ở stage system package | Base image không hỗ trợ, thiếu `dnf`, tên package sai hoặc repo lỗi. | Dùng base RPM được Builder hỗ trợ; rà `bindep.txt` và mạng. |
| EE build lỗi khi cài pip | Python base image không hỗ trợ bản core/package hoặc native wheel thiếu. | Kiểm tra Python và ma trận compatibility; thêm build/system deps được hỗ trợ. |
| Image build thành công nhưng Navigator không chạy | Image tag sai, container runtime chưa sẵn sàng, quyền rootless hoặc mount lỗi. | Kiểm tra `podman images`, `ansible-navigator --version` và engine; xem log runtime. |
| EE không tìm thấy file inventory, template hoặc Vault password | File nằm ngoài mount được phép hoặc đường dẫn khác giữa host/container. | Cấu hình bind mount/runner private data directory và xác minh path trong container. |
| SSH thất bại dù venv trước đó thành công | Agent/socket, key, known_hosts, CA hoặc route không được truyền vào EE. | Xem cách container được cấp SSH credential và network; không bake key vào image. |
| Module remote Linux thiếu Python/library | Package chỉ có trong EE, target thiếu dependency. | Kiểm tra Python interpreter, package và quyền trên managed node. |
| Cùng image digest nhưng hai job ra kết quả khác | Inventory, `--extra-vars`, secrets, network hoặc trạng thái target khác. | So sánh input, host, log đã che bí mật và thông tin deployment. |
| Lỗi chỉ xảy ra sau khi nâng base image | Package hoặc CA/OpenSSL/SSH đã thay đổi. | So sánh image digest, SBOM, phiên bản gói; chạy regression test trước rollout. |

Đặc biệt, **`ModuleNotFoundError` không tự nói thư viện thiếu ở controller hay target**. Đọc traceback, tên module và nơi task chạy (local action, remote Python module, connection plugin) rồi mới quyết định thêm dependency vào venv, EE hay host đích.

## 11. Checklist chọn và vận hành môi trường thực thi

- [ ] Đã xác định Ansible control node và managed nodes, cùng nơi từng module/plugin thực thi.
- [ ] Hiểu venv cô lập Python packages nhưng sử dụng nhiều dependency OS của host.
- [ ] Hiểu EE là container user-space cho Ansible runtime; không tự cài package trên managed node.
- [ ] Phiên bản Python, `ansible-core` và collections được kiểm tra tương thích.
- [ ] Với venv, đã quản lý Python requirements, Galaxy requirements và dependency OS riêng.
- [ ] Với EE, đã dùng schema `version: 3` phù hợp Ansible Builder 3.x.
- [ ] Base image thuộc nền tảng được Builder hỗ trợ, có lifecycle và nguồn tin cậy.
- [ ] Đã khóa dependency quan trọng và lưu image digest để tái lập bản dùng triển khai.
- [ ] Image đã build, có lệnh xác minh `ansible --version` và module/collection cần thiết.
- [ ] Playbook trong EE truy cập được inventory, templates, SSH/WinRM/HTTP API và secret theo quyền.
- [ ] Không đưa token, mật khẩu Vault hay private key vào Git hoặc image layer.
- [ ] Đã chạy syntax, check mode khi phù hợp, converge và verify hành vi trên môi trường lab.
- [ ] Đã chạy thử nhiều phiên bản OS/Python/dependency nếu phạm vi hỗ trợ yêu cầu.
- [ ] Có quy trình quét lỗ hổng, cập nhật base image, thử nghiệm và phát hành EE mới.

**Điểm cần nhớ:** Python virtual environment giúp dự án Ansible quản lý môi trường Python riêng với chi phí thấp; execution environment dạng container giúp đóng gói nhiều lớp dependency hơn và phân phối môi trường điều khiển có thể tái sử dụng. Chọn đúng công cụ phụ thuộc vào nhu cầu cô lập, khả năng vận hành container và yêu cầu tái lập của CI/CD. Dù dùng cách nào, cấu hình hạ tầng chỉ đáng tin khi inventory, biến, roles, collections, bí mật, kết nối và **trạng thái thực trên managed nodes** đều được kiểm chứng.

### Tài liệu chính thức

- [Ansible Builder — Introduction and quickstart](https://docs.ansible.com/projects/builder/en/latest/)
- [Ansible Builder — Execution environment definition (schema version 3)](https://docs.ansible.com/projects/builder/en/latest/definition/)
- [Ansible Builder — CLI usage, create và build](https://docs.ansible.com/projects/builder/en/latest/usage/)
- [Ansible Builder — Installation và yêu cầu base image](https://docs.ansible.com/projects/builder/en/latest/installation/)
- [Ansible Navigator — Configuration, image và container engine](https://docs.ansible.com/projects/navigator/settings/)
- [Ansible Navigator — Installation and execution environments](https://docs.ansible.com/projects/navigator/installation/)
- [Ansible — Release and maintenance / Python compatibility](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
