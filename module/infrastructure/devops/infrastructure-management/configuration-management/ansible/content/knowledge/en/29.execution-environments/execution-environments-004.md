# Đóng gói ansible-core, collections, thư viện Python và gói hệ thống

Một playbook Ansible có thể chạy tốt trên laptop nhưng thất bại khi chuyển sang CI/CD hoặc máy điều khiển khác: thiếu collection, khác phiên bản `ansible-core`, thiếu thư viện Python, hoặc không có chương trình hệ thống như SSH client. Ngay cả khi hai máy dùng cùng repository Git, **môi trường thực thi khác nhau có thể làm kết quả khác nhau**. Đó là lý do Ansible có **Execution Environment (EE)**: một image container đóng gói các thành phần cần để **chạy nội dung Ansible từ phía điều khiển**.

Bài này thuộc chương **Môi trường thực thi** của lộ trình quản lý cấu hình hạ tầng bằng Ansible. Nó kết nối inventory, connection plugins, playbook, modules, biến Jinja2, roles, collections, Ansible Vault, quy trình kiểm tra thay đổi trước khi chạy và vận hành nhất quán trên nhiều máy. Trọng tâm là **đóng gói đúng bốn lớp phụ thuộc: ansible-core, collections, thư viện Python và gói hệ thống**, sau đó tạo, kiểm tra, sử dụng và quản lý phiên bản EE trong môi trường thực tế.

> **Nguyên tắc:** EE đóng gói môi trường **Ansible controller/runtime**; nó không tự biến mọi managed node thành cùng một hệ điều hành, không tự cài Python trên máy đích, không chứa sẵn credential an toàn và không tự bảo đảm playbook idempotent.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích EE là gì, tại sao nó giúp giảm tình trạng “chạy được trên máy tôi”.
- Phân biệt **môi trường build image**, **môi trường chạy EE container** và **managed node** được Ansible quản lý.
- Sử dụng `ansible-builder` với file `execution-environment.yml` theo **schema version 3**.
- Khai báo `ansible_core`, `ansible_runner`, `galaxy`, `python` và `system` đúng chức năng.
- Viết và giải thích `requirements.yml` của Galaxy, `requirements.txt` của pip và `bindep.txt` của hệ điều hành.
- Xác minh dependency được collection khai báo, xử lý xung đột phiên bản và thiếu package.
- Build image qua Podman hoặc Docker, kiểm tra các thành phần bên trong và chạy playbook qua `ansible-navigator`.
- Đưa EE vào Git/CI/CD với các kiểm soát về tính tái lập, secrets, registry và vòng đời cập nhật bảo mật.

## 2. Execution Environment là gì?

**Ansible Execution Environment** là một container image chứa môi trường cần thiết để chạy Ansible automation, thường gồm Python, `ansible-core`, `ansible-runner`, collections và dependencies liên quan.

Trong mô hình dùng EE:

```mermaid
flowchart LR
    A["Git / CI / Người vận hành"] --> B["Runtime: Podman hoặc Docker"]
    B --> C["EE container<br/>Python + ansible-core<br/>ansible-runner + collections<br/>Python libs + system tools"]
    C -->|"SSH / WinRM / API"| D["Managed node Linux"]
    C -->|"WinRM / PSRP"| E["Managed node Windows"]
    C -->|"API / network_cli / netconf"| F["Cloud hoặc thiết bị mạng"]
```

EE container **đảm nhiệm vai trò control node logic** khi automation chạy. Công cụ như `ansible-navigator` hoặc một automation controller có thể khởi tạo container, truyền inventory/project/credentials theo cấu hình, gọi Ansible bên trong rồi thu thập kết quả.

Điều quan trọng: **image** là artifact bất biến theo digest; còn một **container** là instance chạy từ image. Có thể có nhiều EE container dùng cùng một image cho nhiều job khác nhau. Nếu các job thực sự sử dụng **cùng image digest**, chúng có nền tảng dependencies giống nhau hơn so với việc cài Ansible thủ công trên từng máy.

### EE giải quyết vấn đề gì?

| Không dùng EE có kiểm soát | Khi dùng EE phù hợp |
| --- | --- |
| Laptop A dùng `ansible-core` khác laptop B | Chọn cùng bản runtime trong image |
| CI thiếu `community.general` hoặc collection của hãng | Khai báo collections trong image |
| Một filter plugin cần `jmespath` nhưng runner chưa cài | Đóng gói Python dependency vào image |
| Một connection plugin cần SSH client hoặc Kerberos tools | Đóng gói gói hệ điều hành tương ứng |
| Nâng cấp dependencies không có dấu vết | Version image và định nghĩa build được review qua Git/PR |
| Lỗi chỉ xuất hiện trên controller cụ thể | Có thể tái hiện bằng image/container runtime tương đương |

EE **giảm khác biệt môi trường**, không loại bỏ mọi khác biệt về mạng, DNS, inventory, credential, quyền hệ điều hành, cấu hình máy đích hay phiên bản API bên ngoài.

## 3. Ba nơi dễ nhầm: build host, EE runtime, managed node

### Build host

Là máy hoặc CI runner chạy `ansible-builder`. Máy này cần Python phù hợp với phiên bản Builder, cùng **Podman hoặc Docker** để xây dựng image. Nó không nhất thiết là máy sẽ chạy playbook sau này.

### EE runtime host

Là máy hoặc nền tảng điều phối có container engine để chạy **image EE đã build**. Khi dùng `ansible-navigator`, project/inventory thường được mount vào container và Ansible chạy bên trong. Nền tảng điều phối có thể là máy phát triển, CI runner hoặc automation controller.

### Managed node

Là máy hoặc dịch vụ **chịu tác động từ Ansible**: Linux host, Windows Server, router, switch, cloud API, Kubernetes cluster, v.v. Những đối tượng này không tự động được cài Python/collection chỉ vì EE có các package đó.

| Thành phần | Cần ở đâu? | Ghi chú |
| --- | --- | --- |
| `ansible-builder` | **Build host** | Sinh build context và dùng engine build image |
| Podman/Docker để build | **Build host** | Không đồng nghĩa managed node phải chạy Docker |
| `ansible-core` | **EE image/runtime** | Thực thi playbook và plugins khi job chạy |
| `ansible-runner` | **EE image/runtime** | Thành phần chuẩn của nhiều workflow EE |
| Collections | **EE image/runtime** | Modules/plugins để Ansible phân giải FQCN |
| Python libraries dành cho controller | **EE image/runtime** | Ví dụ `jmespath`, `pywinrm`, `boto3` khi nội dung sử dụng |
| System tools dành cho controller | **EE image/runtime** | Ví dụ `ssh`, `git`, thư viện Kerberos |
| Python trên Linux managed host | **Managed node** nếu module yêu cầu | Không được tự cài khi build EE |
| PowerShell/WinRM trên Windows | **Windows managed node** | EE chỉ chứa phần client/controller cần thiết |
| Quyền truy cập Docker daemon của máy đích | **Managed node hoặc API endpoint** | EE không tự cấp quyền runtime ngoài |

Một trường hợp đặc biệt là task `delegate_to: localhost` hoặc module cloud/API chạy ở controller. Khi ấy **localhost có thể là bên trong EE container**, không phải máy tính vật lý đang điều khiển CLI. Đây là lý do thư viện API và Python packages dùng bởi những task đó phải có trong EE. Ngược lại, một module Python chạy qua SSH trên Linux managed host vẫn cần interpreter và những dependencies cần thiết **ở máy đích**.

## 4. Bốn lớp phụ thuộc và vai trò của ansible-runner

### Lớp 1 — `ansible-core`

Là engine của Ansible: xử lý inventory, tasks, playbooks, variables, Jinja2, connection/action plugins và các module builtin. Chọn version `ansible-core` phải dựa trên phiên bản Python của EE, collections đang sử dụng và các managed platform được hỗ trợ.

### Lớp 2 — Collections

Ví dụ `ansible.posix`, `community.general`, `community.docker`, `ansible.windows` hoặc collection của hãng mạng. Một collection chứa các modules/plugins và metadata, **không phải một bản `ansible-core` riêng**.

Khi playbook gọi `community.general.json_query`, Ansible cần tìm đúng collection; khi filter này thực thi, Python còn cần `jmespath`. **Có collection chưa chắc đã có đầy đủ dependencies ngoài collection.**

### Lớp 3 — Thư viện Python

Gồm Python packages được module, filter, connection plugin hoặc client API sử dụng: `jmespath` cho `json_query`, `pywinrm` cho kết nối WinRM, `boto3`/`botocore` cho một số tác vụ AWS, `ncclient` cho NETCONF, v.v. Cài đúng Python **interpreter mà Ansible trong EE thực sự sử dụng**, không chỉ pip của build host.

### Lớp 4 — Gói hệ thống

Gồm executable và thư viện do package manager của hệ điều hành cung cấp: `openssh-clients`, `git-core`, Kerberos libraries, compiler/header packages khi cần build Python wheels, v.v. Trong Ansible Builder, các phụ thuộc dạng này dùng **bindep**.

### Vai trò bổ sung của `ansible-runner`

EE chuẩn thường chứa **`ansible-runner`** để tích hợp với hệ thống chạy automation. Nó không thay thế `ansible-core` và không phải một collection. Trong định nghĩa Builder v3, `ansible_core` và `ansible_runner` được khai báo qua những khóa riêng.

| Lớp | Công cụ quản lý | File/khóa ví dụ |
| --- | --- | --- |
| Ansible engine | pip do Builder điều phối | `dependencies.ansible_core.package_pip` |
| Runner | pip do Builder điều phối | `dependencies.ansible_runner.package_pip` |
| Collections | `ansible-galaxy` | `dependencies.galaxy: requirements.yml` |
| Python packages | pip | `dependencies.python: requirements.txt` |
| System packages | dnf/microdnf và bindep | `dependencies.system: bindep.txt` |
| Nền OS/Python | Base image + Builder | `images.base_image`, `dependencies.python_interpreter` |

## 5. Ansible Builder và schema `version: 3`

**`ansible-builder`** nhận một file định nghĩa EE rồi tạo build context và `Containerfile`/`Dockerfile`. Lệnh `ansible-builder create` chỉ tạo context; lệnh `ansible-builder build` làm cả hai bước **tạo context và build image**.

Với Ansible Builder **3.x**, file `execution-environment.yml` phải khai báo `version: 3` để dùng schema v3. Nếu bỏ `version: 3`, Builder có thể hiểu file theo schema cũ; đừng sao chép một ví dụ v1/v2 rồi giả định các khóa tương thích với v3.

Schema v3 có các nhóm khóa cấp cao: `version`, `images`, `dependencies`, `options`, `additional_build_files`, `additional_build_steps` và `build_arg_defaults`. Không phải project nào cũng cần đủ cả bảy.

**Lưu ý tương thích tại thời điểm viết:** tài liệu Builder bản mới yêu cầu dùng **base image hệ RPM có dnf/microdnf**, như UBI/Rocky/Fedora phù hợp. Debian, Ubuntu hoặc Alpine không phải lựa chọn base image được Builder hiện hành hỗ trợ trực tiếp. Điều này nói về **image EE để build**, không có nghĩa Ansible không được quản lý Ubuntu/Alpine làm managed node.

## 6. Ví dụ hoàn chỉnh: cấu trúc một project EE

Ta tạo một EE thử nghiệm có:

- `ansible-core` và `ansible-runner`.
- Collections `community.general` và `ansible.posix`.
- Python `jmespath` để thử filter `community.general.json_query`; có thêm `pywinrm` như ví dụ chuẩn bị kết nối Windows.
- System packages `openssh-clients` và `git-core` trên base image thuộc họ RPM.

Cấu trúc đề xuất:

```text
ansible-ee-lab/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
└── playbooks/
    └── smoke-ee.yml
```

Các tên file là ví dụ minh họa. Khi thực hành, cần tạo đúng những file này trong **một thư mục làm việc dành cho lab**. Chỉ cài `ansible-builder` trên build host chưa tạo ra các file hoặc image; cần khai báo và thực thi bước build.

## 7. File chính: `execution-environment.yml`

Nội dung minh họa theo **schema v3**:

```yaml
---
version: 3

images:
  base_image:
    name: docker.io/redhat/ubi9:latest

dependencies:
  python_interpreter:
    package_system: python3.11
    python_path: /usr/bin/python3.11

  ansible_core:
    package_pip: "ansible-core>=2.17,<2.20"

  ansible_runner:
    package_pip: ansible-runner

  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

### Giải thích các khóa

| Khóa | Ý nghĩa |
| --- | --- |
| `version: 3` | Chọn schema định nghĩa của Ansible Builder 3 |
| `images.base_image.name` | Chọn base image RPM-based để build EE |
| `python_interpreter.package_system` | Yêu cầu package Python từ hệ thống của base image |
| `python_interpreter.python_path` | Đường dẫn interpreter dùng cho Python trong EE |
| `ansible_core.package_pip` | Ràng buộc phiên bản Ansible engine |
| `ansible_runner.package_pip` | Khai báo gói runner |
| `galaxy` | File yêu cầu collections |
| `python` | File yêu cầu thư viện Python |
| `system` | File yêu cầu gói OS theo định dạng bindep |

**Hai lưu ý quan trọng:**

1. Ví dụ này **có ràng buộc dải version**, nhưng chưa pin `ansible-core`, `ansible-runner`, collection và base image tới một bản/digest duy nhất. Nó dành cho bài thực hành, **chưa phải bản đặc tả tái lập hoàn toàn cho production**.
2. Package `python3.11` chỉ được cài nếu base image và repository tương ứng cung cấp. Nếu base image khác hoặc chính sách nội bộ yêu cầu Python khác, phải chọn lại **bộ Python + ansible-core + dependencies** tương thích. Builder gần đây có yêu cầu Python riêng trên **build host**; điều đó cũng cần kiểm tra theo phiên bản `ansible-builder` cụ thể.

Đừng đặt `ansible-core` và tên collection vào cùng `requirements.txt` rồi hy vọng Builder tự hiểu vai trò: schema đã có khóa riêng giúp quản lý từng lớp minh bạch hơn.

## 8. Đóng gói collections bằng `requirements.yml`

File `requirements.yml`:

```yaml
---
collections:
  - name: community.general
  - name: ansible.posix
```

Mỗi mục là một **collection**, được Ansible Galaxy cài vào EE. Trong ví dụ, `community.general` cung cấp filter `community.general.json_query`; `ansible.posix` là ví dụ thêm một collection độc lập, có thể được sử dụng bởi các role/playbook khác của project.

Trước khi phát hành image cho CI/production, **chọn và khóa version đã kiểm chứng**:

```yaml
---
# Bản mẫu minh họa cú pháp pin; thay số giả định bằng release thật.
collections:
  - name: community.general
    version: "==X.Y.Z"
  - name: ansible.posix
    version: "==A.B.C"
```

`X.Y.Z` và `A.B.C` là ký hiệu placeholder, **không phải version hợp lệ để cài ngay**. Cần thay bằng version tồn tại, đáp ứng yêu cầu `ansible-core` và đã được thử với các module sử dụng. Khi một collection phụ thuộc vào collection khác, Builder/Galaxy có thể giải quyết dependencies, nhưng phải kiểm tra bộ phiên bản cuối cùng và khả năng xây dựng lại.

Không dùng `galaxy: requirements.yml` để cài thư viện Python như `jmespath`. Việc đó thuộc `requirements.txt` hoặc metadata Python dependency của collection.

## 9. Đóng gói Python packages bằng `requirements.txt`

File `requirements.txt`:

```text
jmespath==1.0.1
pywinrm==0.5.0
```

Đây là **Python dependencies dành cho môi trường controller bên trong EE**:

- `jmespath` phục vụ bộ lọc `community.general.json_query` trong smoke test.
- `pywinrm` là thư viện client để kết nối WinRM khi Ansible quản lý Windows bằng connection plugin phù hợp. Smoke test localhost trong bài **không cần Windows host** và sẽ không dùng `pywinrm`; gói này minh họa một phụ thuộc runtime khác.

Nếu tự động hóa cloud AWS, có thể cần `boto3` và `botocore`; nếu dùng NETCONF có thể cần `ncclient`; nếu dùng một plugin Python khác, cần đọc **Requirements** của module/connection plugin chính xác. Đừng cài mọi SDK chỉ vì project từng nhắc đến cloud hoặc mạng.

**Không nhầm Python package trong EE với Python trên managed node.** Thư viện dùng bởi controller-side filters/API plugins thường nằm trong EE; thư viện mà một module thực thi **trực tiếp trên remote Linux node** cần ở remote node nếu module yêu cầu. Khi một task dùng `delegate_to: localhost`, địa chỉ localhost khi chạy EE thường chính là **EE container**.

### Vì sao phải quan tâm Python interpreter?

Một image có thể chứa nhiều Python interpreter. Nếu cài `jmespath` vào Python 3.11 nhưng Ansible thực tế chạy bằng Python khác, filter vẫn có thể báo `No module named jmespath`.

Vì vậy khi kiểm tra image, nên xác minh:

```bash
ansible --version
python3.11 -c "import jmespath; print(jmespath.__version__)"
```

Hai lệnh trên cần chạy **bên trong EE**, không chỉ trên build host.

## 10. Đóng gói gói hệ thống bằng `bindep.txt`

File `bindep.txt`:

```text
openssh-clients [platform:rpm]
git-core [platform:rpm]
```

**Bindep** là định dạng mô tả system requirements, có thể thêm các điều kiện/phân nhóm cho nền tảng và giai đoạn build. Trong ví dụ:

- `openssh-clients` cung cấp những công cụ client như `ssh`, `scp` dùng cho các kết nối Ansible thích hợp.
- `git-core` hỗ trợ những workflow thực sự cần `git` tại runtime/build.
- `[platform:rpm]` mô tả nhóm nền tảng RPM của package.

Tên package hệ thống **phụ thuộc base image và repository**. Không thể dùng cùng danh sách package của Ubuntu `apt` cho UBI9 `dnf` mà không kiểm tra. Nếu project không sử dụng `git` hoặc công cụ khác trong EE, có thể bỏ package dư thừa để giảm dung lượng và bề mặt bảo mật.

Một phụ thuộc cần **biên dịch Python extension** có thể cần package như compiler hoặc header ở giai đoạn build. Bindep hỗ trợ profile `[compile]` để phân biệt build-time requirements với runtime requirements. Ví dụ minh họa cú pháp, **chỉ thêm nếu thực sự cần và base image cung cấp**:

```text
gcc [compile platform:rpm]
python3.11-devel [compile platform:rpm]
```

Các gói dạng `compile` không phải ứng dụng bắt buộc phải có trong final EE. Builder có thể sử dụng chúng ở giai đoạn dựng Python dependencies, rồi giảm thành phần không cần thiết trong image cuối. Nếu Python package đã có wheel tương thích, không nhất thiết phải có compiler.

**Không hardcode mật khẩu registry, SSH private key hoặc token vào `bindep.txt`, `requirements.txt` hay `execution-environment.yml`.** Các file này sẽ nằm trong repository/build context, có khả năng được chia sẻ qua CI logs hoặc artifact.

## 11. Collection có thể tự khai báo dependencies

Một collection có thể kèm metadata phụ thuộc cho execution environment, chẳng hạn `meta/execution-environment.yml` trỏ đến file requirements Python/system của **chính collection**. Ansible Builder có cơ chế **introspection** để thu thập các dependencies đó khi build.

Ví dụ về metadata **bên trong một collection do bạn phát triển**:

```yaml
---
dependencies:
  python: meta/ee-requirements.txt
  system: meta/ee-bindep.txt
```

Nếu collection không khai báo file metadata này, Builder có thể tìm `requirements.txt` và `bindep.txt` tại root collection theo quy ước. Điều kiện là các file metadata/phụ thuộc phải **được đóng gói trong artifact collection được cài**; một file chỉ tồn tại trong Git repository nhưng bị loại khi build collection sẽ không được Builder thấy.

Phân biệt:

- `requirements.yml` của **project EE**: collection nào cần cài.
- `requirements.txt` của **project EE**: Python packages do người build yêu cầu.
- `requirements.txt` hoặc metadata **bên trong collection**: dependencies do tác giả collection cung cấp.
- `meta/runtime.yml` của collection (nếu có): có thể mô tả yêu cầu tương thích Ansible, **không thay cho danh sách pip/system packages**.

Builder có thể gộp dependencies trực tiếp và dependencies thu được từ collections, nhưng **không bảo đảm không có xung đột version**. Nếu một package bị yêu cầu với hai ràng buộc không tương thích, build phải được xử lý như một lỗi thiết kế dependency, không nên tự ép bằng `pip install --force-reinstall` sau build để che xung đột.

## 12. Builder tạo image qua những giai đoạn nào?

Về ý tưởng, `ansible-builder` làm việc theo các stage:

```mermaid
flowchart LR
    D["execution-environment.yml<br/>+ requirements files"] --> C["Builder tạo<br/>build context"]
    C --> B["Base<br/>Python, ansible-core, runner"]
    C --> G["Galaxy<br/>tải collections"]
    C --> P["Builder<br/>chuẩn bị Python/system deps"]
    B --> F["Final<br/>ghép dependencies vào image"]
    G --> F
    P --> F
    F --> I["EE image<br/>được gắn tag/digest"]
```

| Stage | Mục đích chính |
| --- | --- |
| **Base** | Bắt đầu từ base image, thiết lập Python và các thành phần Ansible cơ bản |
| **Galaxy** | Thu thập collections được khai báo |
| **Builder** | Thu thập/cài các thành phần phụ thuộc Python/system cần thiết |
| **Final** | Kết hợp các thành phần vào image có thể dùng để chạy automation |

Builder sinh `Containerfile` khi dùng Podman hoặc `Dockerfile` khi dùng Docker, cùng build context (thường trong thư mục `context/`). Việc chia stage giúp kiểm soát việc cài dependencies và cách tạo final image.

Khi cần thao tác build đặc biệt, schema v3 hỗ trợ `additional_build_steps` và `additional_build_files`. Ví dụ chỉ minh họa cú pháp:

```yaml
additional_build_steps:
  append_final:
    - RUN echo "EE build complete"
```

Không cần thêm mục này cho ví dụ chính. Đừng đưa trực tiếp `RUN echo $TOKEN` hoặc `COPY private-key` vào image: secret có thể bị lộ trong image layer, build cache, metadata hoặc log. Với proxy/private Galaxy/registry, sử dụng cơ chế truyền credential tạm được công cụ build hỗ trợ.

## 13. Build image EE bằng Podman hoặc Docker

### Chuẩn bị build host

Cần một môi trường có container engine cùng Python/`ansible-builder` tương thích:

```bash
python3 --version
ansible-builder --version
podman --version
```

Trong trường hợp chưa cài `ansible-builder`, có thể cài qua `pip` trong môi trường Python thích hợp; phiên bản Builder mới có thể yêu cầu Python mới hơn các bản cũ. Ví dụ một phiên bản Builder hiện hành yêu cầu **Python 3.11 trở lên ở build host**. Phải đối chiếu hướng dẫn installation của **phiên bản đang cài**, không suy từ Python bên trong EE.

### Bước 1 — Chỉ tạo build context để xem

Từ thư mục `ansible-ee-lab/`:

```bash
ansible-builder create -f execution-environment.yml \
  --container-runtime podman
```

Lệnh này tạo build context/`Containerfile`, **chưa tạo EE image**. Có thể đọc file sinh ra để kiểm tra có stage cài `ansible-core`, collections và Python/system dependencies tương ứng.

### Bước 2 — Build image bằng Podman

```bash
ansible-builder build \
  -f execution-environment.yml \
  --tag localhost/ansible-ee-lab:0.1 \
  --container-runtime podman
```

Nếu build host dùng Docker:

```bash
ansible-builder build \
  -f execution-environment.yml \
  --tag ansible-ee-lab:0.1 \
  --container-runtime docker
```

`ansible-builder build` vừa tạo context vừa gọi engine để build image. Build **chỉ thành công** khi base image, repositories, Python packages, collections và các công cụ cần thiết đều có thể truy cập và giải quyết dependencies. Những lệnh trên là hướng dẫn thực hành, **không có nghĩa bài viết này đã chạy một phiên build thực tế**.

### Bước 3 — Kiểm tra danh sách image

```bash
podman images

# Hoặc với Docker:
docker images
```

Không coi việc có tên image trong danh sách là bằng chứng image **có đúng phiên bản và module bạn cần**. Phải kiểm tra nội dung ở bước tiếp theo.

## 14. Xác minh bốn lớp phụ thuộc bên trong image

Chạy những lệnh chỉ đọc **trong EE image mới build**:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'ansible --version && ansible-galaxy collection list'
```

Kiểm tra Python dependencies trong cùng image:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'python3.11 -c "import jmespath; print(jmespath.__version__)"'
```

Kiểm tra OS tools:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'command -v ssh && command -v git'
```

Kiểm tra runner:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'python3.11 -m pip show ansible-runner'
```

Nếu câu lệnh `python3.11 -m pip` không khả dụng trong một base image cụ thể, thay bằng cách kiểm tra package bằng interpreter đã cấu hình hoặc `python3.11 -c "import ansible_runner"`. Mục tiêu là xác minh **package có trong interpreter mà runtime sử dụng**, không phụ thuộc một cách gọi `pip` cố định.

**Một build chỉ được coi là đạt yêu cầu sau khi xác minh được:** `ansible-core` chạy, collections xuất hiện đúng phiên bản mong đợi, Python import hoạt động, system tool cần có tìm được, và các module/filters sử dụng trong playbook chạy được.

## 15. Smoke test chứng minh collection và Python package hoạt động

Để không cần kết nối máy thật, tạo `playbooks/smoke-ee.yml`:

```yaml
---
- name: Smoke test Ansible Execution Environment
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    servers:
      - name: web-a
        environment: staging
      - name: web-b
        environment: production

  tasks:
    - name: Use a filter from community.general and jmespath
      ansible.builtin.set_fact:
        server_names: "{{ servers | community.general.json_query('[].name') }}"

    - name: Assert the expected filter result
      ansible.builtin.assert:
        that:
          - server_names == ['web-a', 'web-b']
        fail_msg: "Collection/filter or jmespath dependency is incorrect"

    - name: Summarize the EE smoke test
      ansible.builtin.debug:
        msg: "Execution Environment đã chạy filter và assertion thành công"
```

Chức năng của smoke test:

- `community.general.json_query` xác nhận collection được load.
- `jmespath` phải import được trong runtime cho bộ lọc hoạt động.
- `ansible.builtin.assert` xác nhận kết quả của logic thay vì chỉ in thông điệp.
- `localhost`/`connection: local` đảm bảo không cần inventory production, SSH credential hoặc máy đích.

Smoke test này **không kiểm tra** WinRM, Docker daemon, network devices, Vault, SSH tới remote host hay tương thích của role thực. Nó chỉ là **bài kiểm tra thành phần EE tối thiểu**.

## 16. Dùng EE với `ansible-navigator`

`ansible-navigator` có thể chạy playbook bên trong EE image. Cần cài navigator và một container runtime tương ứng trên **máy đang chạy navigator**.

Từ thư mục gốc project:

```bash
ansible-navigator run playbooks/smoke-ee.yml \
  --execution-environment-image localhost/ansible-ee-lab:0.1 \
  --mode stdout \
  --pull-policy never
```

`--pull-policy never` giúp tránh việc navigator cố tải image từ registry ngoài khi image đã build cục bộ. Nếu dùng Docker thay Podman, chọn container engine tương ứng trong cấu hình navigator. Với một số nền tảng, image được gọi bằng tên đầy đủ hoặc `localhost/...` tùy engine và cách tag.

**Khi thực thi với EE, `localhost` là môi trường Ansible đang chạy trong container.** Nếu playbook chạy `ansible.builtin.command: hostname` với `hosts: localhost`, bạn đang quan sát hostname trong EE container, không nhất thiết là hostname của máy build.

### Chạy trên managed node thật

Khi có inventory và credential hợp lệ:

```bash
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --execution-environment-image localhost/ansible-ee-lab:0.1 \
  --mode stdout \
  --pull-policy never
```

Lệnh minh họa ở trên chỉ chạy thành công nếu project đã có `playbooks/site.yml` và `inventories/staging/hosts.yml` hợp lệ, EE có connection dependencies và có đường kết nối/credentials đúng. **Đừng dùng inventory production** cho bài tập thử EE nếu chưa có quyền triển khai và phê duyệt.

Các file project/inventory được mount vào container theo cấu hình navigator/runtime; khi dùng đường dẫn ngoài project, socket hoặc file credential đặc biệt, có thể cần cấu hình volume mounts. Không giả định EE tự thấy toàn bộ filesystem của host hoặc tự kế thừa SSH agent, proxy và môi trường secrets.

## 17. Đọc đúng lỗi: thiếu collection, Python hay gói hệ thống?

Khi playbook thất bại, nên xác định loại dependency trước:

| Dấu hiệu | Nguyên nhân thường gặp | Vị trí sửa |
| --- | --- | --- |
| `couldn't resolve module/action 'community.general....'` | Chưa cài đúng collection, collection path sai, version không phù hợp | `requirements.yml` và build EE |
| `No module named 'jmespath'` | Thiếu Python dependency hoặc cài sai interpreter | `requirements.txt`, `python_interpreter` |
| `No module named 'winrm'` | Thiếu `pywinrm` trong môi trường client | `requirements.txt` và Python environment |
| `ssh: command not found` | Thiếu executable SSH client ở EE | `bindep.txt`/system package |
| `Package openssh-clients not found` | Base image/repository không có gói hoặc package name sai | Base image, repo, `bindep.txt` |
| Builder báo không thể cài dependencies | Version ràng buộc xung đột, repo bị chặn hoặc thiếu tool build | Các requirements và cấu hình build |
| Image build xong nhưng Ansible dùng version khác | Chạy nhầm image/tag, cache hoặc interpreter khác | Kiểm tra image digest, `ansible --version` trong EE |
| Filter chạy được nhưng remote Linux module lỗi thiếu Python | Máy đích thiếu interpreter/library | Chuẩn bị **managed node**, không chỉ EE |
| Job không kết nối SSH/WinRM/cloud | Network, credential, proxy, CA hoặc plugin | Runtime, secrets, inventory và managed endpoint |
| Chạy local thành công, CI lỗi | Image không cùng digest, runtime permissions/volumes khác | Khóa image và cấu hình runner |

### Ví dụ chẩn đoán đúng hướng

Một task dùng:

```yaml
- name: Read an API with a controller-side Python library
  ansible.builtin.debug:
    msg: "{{ data | community.general.json_query('[].name') }}"
```

Nếu lỗi thiếu `jmespath` xảy ra khi task/filter thực thi trong EE, cần sửa Python dependencies của **EE**, build lại image rồi thử lại. Cài `jmespath` trên remote Linux host hoặc trên laptop ngoài container **không chữa được** lỗi interpreter trong EE.

Ngược lại, task remote dùng module `ansible.builtin.apt` hoặc một module Python cần interpreter trên managed host thì không đủ nếu chỉ cài thêm Python vào EE. Phải chuẩn bị đúng target OS và interpreter phía managed node.

## 18. Quản lý tính tái lập và phiên bản

Để một EE có thể được dùng nhất quán trên laptop, CI và automation controller, cần có thêm kiểm soát ngoài việc lưu file `execution-environment.yml`.

1. **Base image:** tránh dùng tag di động `latest` ở production; ưu tiên registry và image digest đã duyệt.
2. **`ansible-core` và `ansible-runner`:** chốt version tương thích với Python, collections và nền tảng điều khiển.
3. **Collections:** pin từng version và theo dõi phụ thuộc transitive; kiểm tra release notes khi nâng cấp.
4. **Python packages:** pin version; với yêu cầu tái lập cao, dùng lockfiles, hashes và artifact registry được phê duyệt khi công cụ hỗ trợ.
5. **System packages:** dùng base image/repository được kiểm soát; package tên giống nhau vẫn có thể đổi bản giữa các lần build nếu repo thay đổi.
6. **Image artifact:** publish image theo tag phiên bản rõ ràng và ghi **digest** trong release/deployment record.
7. **Chính sách tương thích:** thử playbook/role/collection với image mới trước khi thay image production.

**Pin version không tự bảo đảm image bất biến tuyệt đối.** Nếu base tag, package repository, image registry hoặc transitive dependencies thay đổi, hai lần build từ cùng một định nghĩa có thể cho ra kết quả khác. Cần kiểm soát build inputs, nguồn phân phối và digest image phát hành.

Ví dụ hai nhãn với mục đích khác nhau:

```text
registry.example.test/automation/ansible-ee:1.4.0
registry.example.test/automation/ansible-ee@sha256:<digest-thuc>
```

`<digest-thuc>` ở đây là placeholder; khi triển khai, lấy digest thật từ registry sau khi push. Tag hữu ích cho người vận hành, còn digest hỗ trợ xác định chính xác image.

## 19. Security: EE không phải kho chứa bí mật

Một EE có thể bị phân phối rộng đến developer, runner và registry. Do đó:

- **Không bake secrets vào image.** Tránh đưa Vault password, SSH private keys, API tokens, cloud credentials hoặc registry passwords vào `COPY`, `RUN`, `ENV` và bất kỳ layer nào.
- **Không dùng secrets như build arguments thông thường** nếu chúng có thể xuất hiện trong lịch sử image/cache/log. Sử dụng secret mounts hoặc cơ chế của nền tảng build được phê duyệt.
- **Không nhúng inventory production nhạy cảm** chỉ vì image cần modules; tách runtime data/project khỏi image dependency.
- **Giảm surface area:** không cài compiler, debug tools và SDK không cần thiết trong final image; chọn base image bảo trì tốt.
- **Quét lỗ hổng và kiểm tra nguồn:** định kỳ scan image, kiểm tra thư viện Python/system/collections và provenance/signature theo hệ thống đang dùng.
- **Quản lý user và quyền runtime:** tránh chạy container privileged, mount toàn bộ host filesystem hoặc gắn Docker socket không cần thiết. Mức quyền của EE trên runtime có thể tác động đến máy điều khiển.
- **Vault và credentials:** cấp lúc chạy job từ secret manager/Ansible Vault password client hoặc cơ chế credential của nền tảng. Kiểm soát `no_log: true` và artifact logs.

Image EE không tự làm các playbook “an toàn” hay “không thể gây thay đổi ngoài ý muốn”. Một playbook có `hosts: all`, tài khoản đặc quyền cao hoặc task dùng `delegate_to` vẫn cần review tác động, giới hạn inventory và quy trình phê duyệt riêng.

## 20. Quy trình Git/PR và CI cho EE

Một thay đổi yêu cầu cài collection mới hoặc nâng `ansible-core` nên đi qua review như thay đổi mã nguồn:

```mermaid
flowchart LR
    A["PR sửa định nghĩa EE<br/>và requirements"] --> B["Lint / kiểm tra cấu trúc"]
    B --> C["ansible-builder build"]
    C --> D["Kiểm tra versions<br/>và smoke test"]
    D --> E["Test role/playbook<br/>trong staging"]
    E --> F["Scan / review / phê duyệt"]
    F --> G["Push image<br/>ghi nhận digest"]
    G --> H["Triển khai image EE<br/>có kiểm soát"]
```

### Trong pull request cần xem gì?

| Nội dung thay đổi | Câu hỏi reviewer cần hỏi |
| --- | --- |
| Base image hoặc Python | Có đổi hệ điều hành, Python runtime và requirements của Builder không? |
| `ansible-core` | Collections hiện có còn tương thích không? Có deprecations quan trọng không? |
| Collection mới/nâng version | Module/action/connection plugins trong playbooks còn hoạt động không? |
| Python dependency | Gói này cần trên EE hay trên managed node? Có version conflicts hoặc lỗ hổng không? |
| System package | Cần tại runtime hay chỉ lúc build? Base image có repository tương ứng không? |
| Build steps | Có chứa secret, thêm repo không tin cậy, chạy lệnh mạng tùy ý không? |
| Job runtime | Đang sử dụng image digest nào? SSH/Vault/registry credentials được mount/cấp ra sao? |
| Test | Có build thành công, smoke test, test role và kiểm tra trên staging phù hợp không? |
| Rollback | Có thể quay lại EE image trước và version playbook/collection tương ứng không? |

Một pipeline lý tưởng gồm lint/check YAML, build trong runner có quyền phù hợp, xác minh dependencies trong final image, chạy smoke test, chạy thử role/playbook trên inventory sandbox, scan image, sau đó mới publish vào registry dùng cho production. **Không bật production credentials trong job xử lý PR không đáng tin**.

Ví dụ mã nguồn EE nằm trong Git, nhưng output `context/` và layer cache không nhất thiết phải commit. Git quản lý **công thức build**; registry quản lý **artifact image**. Lưu metadata commit SHA, tag, digest và kết quả kiểm tra để truy vết sự cố.

## 21. Bài thực hành có kiểm soát

Giả sử bạn có một máy Linux được phép dùng Podman và môi trường Python phù hợp với Ansible Builder. Nhiệm vụ là tạo EE để chạy filter `community.general.json_query` mà không phải cài `jmespath` vào Python của host sau mỗi lượt chạy.

### Nhiệm vụ

1. Tạo `ansible-ee-lab/` với bốn file định nghĩa theo các mục 6–10 và smoke playbook ở mục 15.
2. Kiểm tra Python/Builder/Podman version trên build host; xác định base image có package `python3.11` và công cụ RPM package manager phù hợp.
3. Chạy `ansible-builder create` để sinh và đọc build context.
4. Chạy `ansible-builder build` để tạo image với tag `localhost/ansible-ee-lab:0.1`.
5. Vào image bằng `podman run --rm --entrypoint /bin/sh` và xác minh `ansible --version`, collection list, import `jmespath`, `command -v ssh`.
6. Chạy smoke test qua `ansible-navigator`; xác nhận task `assert` thành công.
7. Thử bỏ `jmespath` khỏi file requirements rồi **build một image tag khác**, xem smoke test còn pass không; sau đó phục hồi dependency.
8. Viết PR giả định nâng collection, nêu rõ rủi ro phiên bản, thay đổi Python/system dependencies, bằng chứng kiểm tra và rollback image.

**Lưu ý với bước 7:** `community.general` có thể tự khai báo dependencies ở một số phiên bản, nên Builder introspection **có thể vẫn cài `jmespath` dù bạn xóa dòng trực tiếp**. Khi đó không nên coi thử nghiệm là thất bại: hãy kiểm tra dependency metadata và giải thích rằng package đến từ collection. Muốn chứng minh một lỗi dependency thiếu, cần môi trường kiểm thử đã kiểm soát đầy đủ nguồn dependency.

### Tiêu chí đạt

Một bài thực hành đạt yêu cầu khi:

- Cấu trúc EE schema v3 đúng; có phân biệt các file Galaxy/Python/system.
- Build hoàn tất bằng Podman/Docker trong môi trường có quyền phù hợp.
- Các dependency được kiểm tra **bên trong final image**, không chỉ trên build host.
- Smoke playbook thực thi thành công và xác minh được collection/filter hoạt động.
- Người học phân biệt rõ dependency của EE với dependency của managed node.
- Không đưa credential hoặc thông tin hạ tầng nhạy cảm vào image và build logs.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Cài `community.general` trong `requirements.yml` nhưng filter `json_query` báo thiếu `jmespath`. Nên kiểm tra gì đầu tiên?

**Đáp án:** Python interpreter trong EE và dependency `jmespath` đã được cài vào đúng interpreter chưa; kiểm tra cả collection metadata có khai báo dependency hay không. Cài package trên laptop ngoài EE không trực tiếp giải quyết lỗi trong EE.

**Câu 2.** Một task dùng `ansible.builtin.copy` qua SSH đến máy Linux, nhưng remote host không có Python phù hợp. Chỉ cần thêm Python vào `execution-environment.yml` có đủ không?

**Đáp án:** Không. Python trong EE và Python trên managed node là hai môi trường. Remote module có thể cần Python trên máy đích; phải kiểm tra và chuẩn bị managed node theo phiên bản Ansible và module.

**Câu 3.** Lệnh `ansible-builder create` khác `ansible-builder build` thế nào?

**Đáp án:** `create` sinh build context và `Containerfile`/`Dockerfile`; `build` cũng sử dụng Podman/Docker để xây dựng image.

**Câu 4.** Có nên ghi mật khẩu Ansible Vault vào `additional_build_steps` rồi xóa ở bước sau để bảo đảm image “sạch” không?

**Đáp án:** Không. Secrets có thể còn trong image layer/cache/metadata/log dù file bị xóa ở một layer sau. Cần cung cấp bí mật lúc chạy từ nguồn an toàn và dùng cơ chế build secret phù hợp nếu thực sự phải xác thực lúc build.

**Câu 5.** Vì sao pin version trong `requirements.txt` vẫn chưa bảo đảm hai bản build hoàn toàn giống nhau?

**Đáp án:** Vì base image, OS package repositories, transitive dependencies, collection artifacts và môi trường build có thể khác nhau. Cần quản lý và kiểm chứng cả image digest, nguồn artifacts và quá trình build.

**Câu 6.** Khi dùng `ansible-navigator run` với EE, task `delegate_to: localhost` chạy ở đâu?

**Đáp án:** Trong ngữ cảnh Ansible đang chạy **bên trong EE container**. Vì vậy thư viện/controller tools cần thiết cho task phải sẵn có trong EE; không tự suy rằng localhost chính là build host.

## 23. Checklist trước khi phát hành một EE

- [ ] Đã xác định **mục tiêu automation** và controller-side dependencies thực sự cần.
- [ ] `execution-environment.yml` dùng schema Builder đúng phiên bản.
- [ ] Base image là loại được Builder hỗ trợ và đã được kiểm chứng.
- [ ] Python runtime tương thích `ansible-core`, `ansible-runner` và các collections.
- [ ] Galaxy `requirements.yml` có collections và versions được phê duyệt.
- [ ] Pip `requirements.txt` có Python libraries cho các module/plugins cần dùng.
- [ ] `bindep.txt` có tên system packages hợp lệ cho base image.
- [ ] Đã kiểm tra dependencies được collections khai báo và xung đột transitive.
- [ ] Build host có Builder/Python/Podman hoặc Docker tương thích.
- [ ] Build thành công và kiểm tra trực tiếp các components trong **final image**.
- [ ] Đã chạy smoke test/role test và xác minh idempotence hoặc hậu điều kiện khi phù hợp.
- [ ] Managed nodes vẫn được chuẩn bị interpreter, kết nối và quyền riêng.
- [ ] Không chứa mật khẩu, SSH key, token và thông tin bí mật trong image/layers/log.
- [ ] Đã scan và kiểm soát provenance, tag, digest, registry và quyền pull image.
- [ ] Đã review Git/PR, lưu kết quả build/test và có kế hoạch rollback.

## Ghi nhớ

- **EE là container image làm môi trường Ansible controller/runtime**, không phải image hệ điều hành của các managed nodes.
- **Bốn lớp quan trọng:** `ansible-core`, collections, Python libraries và system packages; `ansible-runner` thường là thành phần runtime bổ sung.
- **Builder schema v3** dùng `execution-environment.yml` với `dependencies.ansible_core`, `galaxy`, `python`, `system` và `images.base_image`.
- **Galaxy ≠ pip ≠ system package manager**: dùng đúng file và công cụ cho đúng loại dependency.
- **Build → kiểm tra trong image → chạy smoke test → thử staging → publish có kiểm soát** là một chuỗi đáng tin cậy hơn chỉ chạy `ansible-builder build`.
- **Pin version và quản lý digest** giúp tái lập, nhưng phải kiểm soát cả base image, dependencies transitive và nguồn artifacts.
- **Không đưa secrets vào EE**; bảo vệ runtime credentials và phân biệt rõ controller với managed node.

### Tài liệu tham khảo

- [Ansible Community — Getting started with Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/): tổng quan EE và vai trò của image.
- [Ansible Community — Building your first EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): file định nghĩa, build và kiểm tra image.
- [Ansible Community — Running your EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): chạy playbook trong EE qua `ansible-navigator`.
- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/latest/definition/): schema v3 và cách khai báo dependencies/images.
- [Ansible Builder — CLI Usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `create`, `build`, `--tag`, `--container-runtime`.
- [Ansible Builder — Installation](https://docs.ansible.com/projects/builder/en/latest/installation/): yêu cầu build host và base image.
- [Ansible Builder — Collection-level dependencies](https://docs.ansible.com/projects/builder/en/latest/collection_metadata/): introspection của Python/system dependencies từ collections.
- [Ansible Navigator — Configuration](https://docs.ansible.com/projects/navigator/settings/): lựa chọn EE image, container runtime và volume mounts.
- [Ansible — Using collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using.html): collection FQCN, version và sử dụng modules/plugins.
