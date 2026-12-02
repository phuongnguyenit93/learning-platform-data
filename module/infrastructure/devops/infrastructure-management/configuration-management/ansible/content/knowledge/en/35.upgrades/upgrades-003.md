# Kiểm tra yêu cầu tương thích của collection và module khi nâng cấp Ansible

Một playbook chạy được hôm nay chưa chắc chạy được khi nhóm nâng phiên bản `ansible-core`, thay Execution Environment (EE) hoặc cập nhật collection từ Galaxy. Một collection có thể được tải và hiển thị trong `ansible-galaxy collection list`, nhưng module của nó đã đổi tên tham số, cần phiên bản Python mới hơn, không còn hỗ trợ thiết bị cũ hoặc phụ thuộc một SDK chưa được đóng gói vào môi trường chạy.

Khi vận hành nhiều máy bằng Ansible, **nâng cấp thành công không chỉ có nghĩa là lệnh cài đặt trả mã thoát 0**. Cần xác minh từ khâu nhận diện plugin, đọc API, nạp mã, kết nối, áp dụng trạng thái cho tới kết quả thực tế và khả năng chạy lại an toàn.

Bài học thuộc chương **Nâng cấp** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nó nối tiếp các kỹ năng inventory, playbook, module, biến Jinja2, roles, collections, Vault, kiểm tra thay đổi trước khi chạy và tự động hóa nhất quán trên nhiều host. Trọng tâm cụ thể là **kiểm tra các yêu cầu tương thích của collection và module trước, trong và sau khi nâng cấp**.

Sau bài này, bạn có thể:

- Nhận diện các lớp tương thích giữa `ansible-core`, collection, plugin/module, Python, SDK, hệ điều hành và API đích.
- Đọc vai trò của metadata `requires_ansible`, tài liệu module, plugin redirects, phiên bản và các cảnh báo deprecation.
- Dùng `ansible --version`, `ansible-galaxy collection list`, `ansible-doc`, `ansible-config` và `--syntax-check` để xác định **phiên bản thực đang chạy**.
- Phân biệt lỗi *không tìm được module*, *không tương thích tham số*, *thiếu dependency Python* và *không hỗ trợ nền tảng đích*.
- Thiết kế manifest phiên bản, EE, ma trận kiểm thử, canary, cách đánh giá hành vi thay đổi và quy trình khôi phục khi upgrade lỗi.
- Xây dựng bài lab đọc-only trên `localhost` để xác minh khả năng nạp module trước khi tác động máy thật.

## 1. “Tương thích” có nhiều tầng

Giả sử role dùng `community.general.ini_file` để cấu hình một tệp INI và dùng `ansible.builtin.service` để khởi chạy ứng dụng. Sau khi nâng cấp collection hoặc EE, có ít nhất sáu tầng cần xác nhận:

| Tầng | Câu hỏi | Lỗi điển hình |
| --- | --- | --- |
| **1. Phân giải tên** | FQCN của module có tồn tại trong collection hiện tại? | `couldn't resolve module/action` |
| **2. `ansible-core` ↔ collection** | Collection có công bố hỗ trợ phiên bản `ansible-core` đang chạy? | Cảnh báo `requires_ansible`, plugin không nạp được |
| **3. API module** | Tên, kiểu, giá trị của tham số và giá trị trả về còn giống trước? | `unsupported parameters`, kiểu dữ liệu không hợp lệ |
| **4. Runtime dependencies** | Python, SDK và thư viện có ở đúng nơi plugin/module thực thi? | `Failed to import required Python library` |
| **5. Nền tảng đích** | Module còn hỗ trợ OS, package manager, network OS/API hoặc cloud service đang quản lý? | Lệnh sai nền tảng, OS/API không được hỗ trợ |
| **6. Hành vi vận hành** | Check mode, idempotency, diff, handler, rollback và tác động thực tế có đúng không? | Playbook “xanh” nhưng thay đổi bất ngờ |

Nói cách khác, tương thích ở tầng 1–4 là **điều kiện kỹ thuật để chạy được**, còn tầng 5–6 quyết định **có nên đưa nâng cấp vào production**.

```mermaid
flowchart TD
    A["Bản ansible-core và EE dự kiến"] --> B["Collection + metadata hỗ trợ"]
    B --> C["Plugin/FQCN và API module"]
    C --> D["Python, SDK, runtime dependencies"]
    D --> E["Inventory, OS/API và quyền trên đích"]
    E --> F["Converge, idempotence và verify"]
    F --> G{"Tất cả tiêu chí đạt?"}
    G -->|Không| X["Giữ bản cũ, điều tra nguyên nhân"]
    G -->|Có| H["Canary rồi triển khai theo đợt"]
```

**Quy tắc:** không dùng kết quả `ansible-galaxy collection install` để thay thế kiểm tra bằng `ansible-doc` và bài thử thật trên môi trường đại diện.

## 2. Phân biệt ba thành phần thường bị gộp làm một

### 2.1. `ansible-core`

`ansible-core` cung cấp trình thực thi Ansible, CLI như `ansible-playbook`, một tập module/plugin `ansible.builtin`, cơ chế inventory, kết nối và xử lý playbook. Việc nâng `ansible-core` có thể thay đổi:

- Phiên bản Python được hỗ trợ ở **controller/Execution Environment**.
- Khả năng làm việc với Python trên **managed node**.
- Cách xử lý Jinja2, biến, warnings, plugin loader hoặc các option.
- Các API nền tảng mà collection bên ngoài dựa vào.

Do đó, nâng core là thay đổi có phạm vi rộng hơn nâng một module riêng lẻ.

### 2.2. Gói `ansible` và Ansible collections

Trong môi trường Python, gói cộng đồng `ansible` là một cách phân phối `ansible-core` cùng tập collections được chọn. Ngược lại, cài riêng `ansible-core` không có nghĩa mọi module trong `community.general`, `amazon.aws`, `cisco.ios` hoặc `ansible.posix` đã hiện diện.

Một playbook dùng:

```yaml
- name: Đảm bảo một thư mục tồn tại
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
```

thường không cần collection ngoài cho module `file`. Nhưng task:

```yaml
- name: Ghi tham số INI
  community.general.ini_file:
    path: /etc/example-app/app.ini
    section: main
    option: enabled
    value: "true"
```

cần collection `community.general` tương thích được cài và tìm thấy. Hai module có vòng đời phân phối và yêu cầu phụ thuộc khác nhau.

### 2.3. Execution Environment

Trong AWX/Automation Controller hoặc pipeline chạy container, **EE image** có thể quyết định phiên bản `ansible-core`, collections, Python libraries và hệ điều hành controller. Việc một developer vừa cài collection mới trên laptop **không làm thay đổi EE đã phát hành**.

Vì thế, một upgrade production thường bao gồm *một tổ hợp phiên bản*, không phải chỉ số phiên bản duy nhất:

```text
Controller / EE image digest
  ├── Python runtime trên controller
  ├── ansible-core
  ├── community.general / amazon.aws / cisco.ios / ...
  ├── boto3, botocore, jmespath, requests, ...
  └── các plugin và dependency khác

Managed nodes
  ├── Ubuntu / Debian / RHEL / Windows / network OS / ...
  └── Python hoặc API tại nơi module thực thi
```

## 3. Đọc `requires_ansible`: điều kiện cần, chưa phải toàn bộ hợp đồng

Nhiều Ansible collections công bố yêu cầu phiên bản core trong metadata `meta/runtime.yml` bằng khóa **`requires_ansible`**. Ví dụ cấu trúc minh họa:

```yaml
---
requires_ansible: ">=2.16.0"
```

Ý nghĩa: maintainer collection công bố phạm vi core được hỗ trợ theo cú pháp giới hạn phiên bản tương ứng. **Giá trị trên chỉ là ví dụ định dạng**, không phải yêu cầu của một collection cụ thể. Một collection có thể công bố khoảng phiên bản khác hoặc cập nhật chính sách hỗ trợ theo từng release.

### Quy trình đọc yêu cầu

1. Xác định tên và **phiên bản collection đang dùng**, không chỉ tên trong repository.
2. Xem metadata `requires_ansible` của đúng bản release, release notes và tài liệu hỗ trợ.
3. So sánh với `ansible-core` thực tế trong CLI/EE.
4. Kiểm tra cả những giới hạn khác: Python, operating system, SDK, cloud API/network OS.
5. Chạy bài thử đối với các module thực tế mà role đang gọi.

Một số bản Ansible có thể hiển thị cảnh báo khi collection tuyên bố không hỗ trợ phiên bản core đang chạy. **Không coi việc cài đặt vẫn hoàn tất hoặc playbook không in warning là bằng chứng tương thích tuyệt đối**. Quy tắc kiểm tra metadata và mức độ cưỡng chế có thể khác theo phiên bản và cấu hình; phải đối chiếu tài liệu của bộ công cụ đang sử dụng.

### Phân biệt khai báo hỗ trợ và kiểm chứng thực tế

| Bằng chứng | Kết luận được | Chưa kết luận được |
| --- | --- | --- |
| `requires_ansible` khớp | Bộ đôi core/collection nằm trong dải maintainer công bố | Mọi module sẽ đúng trên mọi managed OS |
| `ansible-galaxy collection list` thấy version | Môi trường đang kiểm tra có collection tại một search root | Plugin đã nạp được hoặc đúng EE của job |
| `ansible-doc` mở được FQCN | Plugin được loader tìm và đọc tài liệu trong môi trường hiện tại | Task sẽ thành công khi kết nối API/host |
| `--syntax-check` qua | Playbook parse được các phần kiểm tra tĩnh liên quan | Service/ứng dụng chạy và idempotent |
| Molecule/test integration qua | Những scenario và nền tảng được kiểm tra đã đáp ứng kỳ vọng | Tất cả loại host hoặc các nhánh chưa thử đều an toàn |
| Canary đạt | Có bằng chứng runtime trên phạm vi canary | Rollout toàn cụm không còn rủi ro |

## 4. Chụp lại hiện trạng trước khi thay phiên bản

Để so sánh trước/sau upgrade, đầu tiên cần xác định **cái gì đang thực thi**, không dựa vào trí nhớ “máy này đã cài Ansible 2.x”.

### 4.1. Bộ lệnh khảo sát

```bash
# Chạy trong chính terminal/runner/EE cần đánh giá
ansible --version
ansible-playbook --version
ansible-galaxy --version

# Đọc các cấu hình đã thay đổi so với mặc định
ansible-config dump --only-changed

# Liệt kê những collection mà môi trường này phát hiện
ansible-galaxy collection list

# Xem tài liệu đúng FQCN và đúng loại plugin
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module community.general.ini_file
```

Cần lưu **phiên bản, nguồn cài đặt, Python executable, config file, collections path và image digest** vào báo cáo thay đổi. Một bản `ansible-playbook` có thể nằm trong virtual environment khác với bản `ansible-galaxy` mà người vận hành vừa dùng để cài collection.

Nếu muốn kiểm tra một search root riêng:

```bash
ansible-galaxy collection list -p ./.ansible/collections
```

Kết quả từ `-p` chỉ chứng minh các collection có trong root đó; phải xác nhận **`ansible-playbook` thực sự dùng cùng root** qua cấu hình và môi trường.

### 4.2. Nên ghi gì trong “baseline compatibility record”?

| Thành phần | Giá trị cần ghi |
| --- | --- |
| Nguồn playbook/role | Git commit SHA đã duyệt |
| Python runtime của controller | Version và executable trong EE/venv |
| Ansible | `ansible-core` version và đường dẫn |
| Collections | Namespace, collection name, pinned version |
| EE | Image registry và immutable digest |
| Python dependencies | SDK/libs và versions dùng bởi plugin |
| Managed targets | OS/version, Python trên host, network OS/API |
| Playbook interface | Module FQCN + tham số/trạng thái sử dụng |
| Kết quả hiện tại | Syntax, check, converge, idempotence, verify |
| Quản trị | Owner, môi trường, thời điểm thử, kết quả |

Mục đích là có điểm đối chiếu khi upgrade thay đổi hành vi: “đã chạy hôm qua” không phải bằng chứng đủ khi không biết hôm qua dùng EE nào.

## 5. Module API: kiểm tra tham số chứ không chỉ tên

Sau khi thay collection, module có thể giữ nguyên FQCN nhưng **thay đổi hợp đồng API**, ví dụ:

- Một option bị đổi tên, bỏ alias cũ hoặc bị deprecate.
- Giá trị mặc định thay đổi, làm task chưa khai báo đầy đủ có hành vi khác.
- Kiểu dữ liệu của option hoặc các giá trị `choices` thay đổi.
- `state` có thêm/bớt giá trị hoặc thay đổi cách xử lý resource.
- Dạng trả về `register` có trường khác, làm task sau đọc sai.
- Cách module báo `changed`, xử lý check mode/diff mode và lỗi API thay đổi.

Ví dụ playbook:

```yaml
- name: Ghi mục cấu hình INI
  community.general.ini_file:
    path: /tmp/app.ini
    section: app
    option: mode
    value: production
    mode: "0600"
  register: ini_change
```

Trước nâng cấp, cần tra **bản module thực sự sẽ dùng**:

```bash
ansible-doc -t module community.general.ini_file

# Tóm tắt options nếu bản ansible-doc hỗ trợ
ansible-doc -t module -s community.general.ini_file
```

Đối chiếu tên `path`, `section`, `option`, `value`, `mode`, hành vi khi mục đã tồn tại và kết quả `ini_change.changed`. Tên module vẫn được nhận diện **không có nghĩa task dùng tham số hợp lệ** với version mới.

### Phân biệt cảnh báo deprecation và module bị xóa

| Quan sát | Diễn giải | Hướng xử lý |
| --- | --- | --- |
| Deprecated option warning | Cú pháp cũ có thể còn chạy nhưng sẽ bị bỏ về sau | Sửa option, kiểm thử trên cả version hiện tại và version mới |
| Plugin redirect/alias | Loader có thể điều hướng tên cũ sang tên mới | Cập nhật FQCN chuẩn theo tài liệu release |
| `couldn't resolve module/action` | Loader không tìm thấy plugin theo tên hiện tại | Kiểm tra FQCN, collection, search path, redirects |
| `Unsupported parameters` | Đã nhận module nhưng API không nhận tham số | Đọc `ansible-doc` đúng version, sửa playbook |
| Chạy được nhưng output khác | API hoặc hành vi runtime đổi | Kiểm tra release notes, assertions, idempotence |

Trong metadata collection, các định tuyến/redirect/plugin metadata có thể được khai báo qua `plugin_routing` trong `meta/runtime.yml`. Không nên dựa vào một redirect cũ sẽ tồn tại vĩnh viễn: nếu release mới loại bỏ redirect, mã dùng tên cũ có thể thất bại.

### FQCN giúp gì khi upgrade?

Một task ghi `community.general.ini_file` cho thấy rõ module phụ thuộc collection `community.general`. Nếu chỉ dùng short name `ini_file`, người review còn phải biết **ngữ cảnh tìm kiếm collections** mới xác định được module nào sẽ được nạp.

Sử dụng FQCN là khuyến nghị để giảm mơ hồ, nhưng **không tự xác minh provenance hoặc tính tương thích của mã**. Vẫn phải pin và kiểm tra collection thật sự được tải.

## 6. Python và SDK: kiểm tra đúng nơi module thực thi

Đây là nguyên nhân thường gặp khi upgrade core/collection và các plugins bỗng báo lỗi import.

### 6.1. Controller/EE và managed host là hai môi trường khác nhau

| Thành phần | Nơi thường cần dependency | Ví dụ |
| --- | --- | --- |
| Lookup/filter/action plugin | Controller hoặc EE | Filter cần thư viện Python ngoài core |
| Module Linux thực thi qua SSH | Managed host | Python/interpreter và library dùng bởi module trên host |
| Module cloud được delegate tới localhost | Controller/EE | AWS SDK như `boto3`, `botocore` |
| Network connection/plugin | Controller/EE | `ansible.netcommon`, SDK/network transport |
| Một module/action đặc thù | Theo tài liệu module | Có thể phối hợp cả controller và managed node |

**Không cài SDK vào tất cả máy chỉ để chữa một lỗi import.** Hãy đọc thông báo lỗi và xác nhận nơi module/plugin thật sự chạy.

Ví dụ tác vụ cloud chỉ đọc, thực thi ở controller:

```yaml
---
- name: Truy vấn tài nguyên cloud bằng module đã kiểm thử
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Lấy thông tin EC2 theo quyền cloud read-only
      amazon.aws.ec2_instance_info:
        region: ap-southeast-1
      register: ec2_info
      no_log: true
```

Đoạn này **không phải lab có thể chạy khi chưa chuẩn bị**: nó cần collection `amazon.aws`, SDK phù hợp trong Python thực thi module, danh tính AWS có quyền đọc và cấu hình vùng/địa chỉ mạng. Trong production, nên giới hạn filter và quyền IAM; không dùng API quản trị cloud để kiểm chứng một thay đổi Ansible nếu quyền đó không cần thiết.

### 6.2. Python controller khi nâng `ansible-core`

Các bản `ansible-core` có thể thay đổi dải Python mà **controller** hỗ trợ. Khi build EE mới, hãy xác nhận cả hai ràng buộc:

```text
Python của EE/controller
          ↓
ansible-core tương thích
          ↓
collection hỗ trợ bản core đó
          ↓
Python libraries mà collection cần
```

Nếu collection chỉ hỗ trợ một phạm vi core khác, việc nâng Python đơn lẻ không giải quyết được lỗi; cần chọn **tổ hợp phiên bản** tương thích.

### 6.3. Python trên managed node

Khi role quản lý Debian, RHEL, Ubuntu hoặc máy Linux cũ, Ansible có thể cần chạy module trên Python của **host đích**. Nâng core/collection có thể làm một phiên bản Python cũ không còn phù hợp.

```yaml
- name: Kiểm tra Python trên managed host Linux
  hosts: lab_linux
  gather_facts: true
  tasks:
    - name: Ghi nhận interpreter đang sử dụng
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} dùng
          {{ ansible_facts['python']['executable'] }}
```

Playbook trên cần quyền kết nối tới máy lab và Python đủ để thu thập facts. Nó không sửa host nhưng output có thể chứa đường dẫn nội bộ. Có thể dùng `ansible_python_interpreter` để trỏ tới interpreter phù hợp, **nhưng không dùng override như cách che việc OS/Python không được core hỗ trợ**; phải kiểm tra lifecycle của máy đích.

### 6.4. Phân tích lỗi qua tầng

```text
ERROR! couldn't resolve module/action 'amazon.aws.ec2_instance_info'
```

Tập trung vào collection, FQCN và search path.

```text
Failed to import the required Python library (boto3 or botocore)
```

Tập trung vào **Python runtime tại nơi module thực thi** và package tương ứng.

```text
Unsupported parameters for (...) module
```

Tập trung vào **hợp đồng tham số của module version hiện tại**.

```text
UNREACHABLE! ...
```

Tập trung vào inventory, connection, credential và network. Đây không mặc nhiên là lỗi collection, dù upgrade có thể đã làm thay đổi transport plugin hoặc mặc định kết nối.

## 7. Kiểm tra yêu cầu của nền tảng và API đích

Một collection hỗ trợ `ansible-core` mới không nhất thiết hỗ trợ mọi phiên bản:

- Ubuntu/Debian/RHEL/Windows và package manager đi kèm.
- Cisco IOS, Junos, firewall OS hoặc API network device.
- Kubernetes API và tài nguyên đang dùng.
- AWS/Azure/GCP API, SDK và chính sách xác thực.
- Hệ điều hành trong container, systemd hoặc môi trường không có Python.

Ví dụ: `cisco.ios.ios_interfaces` không tự hoạt động trên Junos chỉ vì cả hai là thiết bị mạng. Cần đúng network OS, collection và connection plugin. Hoặc một module quản lý package trên Linux có thể đổi backend khi distro đổi phiên bản, khiến tên gói hoặc tham số không còn phù hợp.

### Ma trận tương thích mẫu

| Nhóm đích | OS/API và Python cần kiểm tra | Môi trường chạy Ansible | Thử nghiệm bắt buộc |
| --- | --- | --- | --- |
| Ubuntu web servers | Ubuntu LTS được hỗ trợ, Python, apt, systemd | EE có core + collection của role | Package, template, service, idempotence |
| RHEL-based app servers | RHEL/Rocky được hỗ trợ, Python, DNF | Core + module cần thiết | Package names, service name, SELinux |
| Windows servers | Windows/PowerShell, WinRM hoặc PSRP | `ansible.windows`, connection plugins | Credential, module Windows, reboot behavior |
| Cisco IOS switches | IOS/IOS XE và thiết bị tương thích | `cisco.ios`, `ansible.netcommon`, `network_cli` | Show/read-only trước, change canary và management reachability |
| Cloud API automation | API, IAM, Python SDK | Collection cloud + SDK trong EE | Read-only API, check/diff, thay đổi trên resource lab |
| Kubernetes workload | K8s API, client library | Collection k8s + client tương thích | Apply trên namespace test, readiness, rollback |

Mỗi ô phải được điền bằng **phiên bản cụ thể của tổ chức**, không chỉ tên nền tảng. Ví dụ “Ubuntu LTS” không đủ nếu một role hỗ trợ 22.04 nhưng chưa kiểm thử 24.04.

## 8. Tạo dependency manifest có thể tái lập

Nâng cấp thiếu kiểm soát thường bắt đầu từ:

```bash
# Không phải quy trình production có thể tái lập
ansible-galaxy collection install community.general
```

Lệnh không chỉ định version có thể chọn bản khác ở các thời điểm khác nhau, tùy nguồn và trạng thái môi trường. Cách phù hợp là **ghi rõ collections và versions** cùng quy trình review.

### 8.1. `collections/requirements.yml`

Ví dụ cấu trúc manifest:

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
  - name: ansible.posix
    version: "1.6.2"
```

Đây là **các version minh họa cách pin**, không phải đề xuất về bản mới nhất hay ma trận tương thích được xác minh. Trước khi sử dụng, phải kiểm tra các release đó còn tồn tại ở nguồn của tổ chức, được phép dùng và phù hợp với `ansible-core` mục tiêu.

Lệnh cài vào root riêng của project:

```bash
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

ansible-galaxy collection list -p ./.ansible/collections
```

Đường dẫn collection search root cần trỏ tới **thư mục cha chứa `ansible_collections`**. Nếu cài vào `.ansible/collections`, bảo đảm `ansible.cfg` hoặc `ANSIBLE_COLLECTIONS_PATH` được cấu hình để `ansible-playbook` nhìn thấy chính root đó. Chỉ cài và list trong một root không chứng minh job CI/EE đang dùng nó.

### 8.2. Pin cả runtime và EE

Đối với dự án chạy AWX/Controller, nên ghi nhận:

```text
release manifest:
  source_commit: <commit đã review>
  execution_environment: <image>@sha256:<digest đã kiểm thử>
  ansible_core: <version đã kiểm thử>
  collections: <tập version đã kiểm thử>
  python_libraries: <các version cần thiết>
  targets: <OS/API matrix đã kiểm thử>
```

Cấu trúc trên là **danh mục kiểm soát**, không phải cú pháp mặc định của Ansible. Cách thực thi có thể dùng EE build pipeline, Python requirement constraints, manifest artifact và registry của tổ chức. Nên lưu digest/khóa phiên bản để tránh image tag `latest` thay đổi trong lúc triển khai.

### 8.3. Pin version chưa phải bảo vệ supply chain hoàn chỉnh

FQCN và exact version giúp giảm thay đổi không chủ đích, nhưng vẫn cần:

- Chỉ tải từ nguồn registry/repository được phép.
- Kiểm tra tính toàn vẹn artifact và provenance theo chính sách.
- Review thay đổi dependency và release notes.
- Giới hạn quyền cập nhật Execution Environment và plugin search path.
- Không chạy code chưa được review trong job được cấp secrets production.

Một collection là **mã thực thi**; nâng cấp nó cần quy trình bảo mật tương tự thay đổi role/playbook.

## 9. Lab: kiểm tra collection và module an toàn trên localhost

Lab này xác nhận **phiên Ansible thấy module, module nhận đúng tham số và hành vi file idempotent**. Nó không yêu cầu SSH, nâng quyền hoặc tài nguyên cloud.

### 9.1. Chuẩn bị cấu trúc

```text
upgrade-compat-lab/
├── ansible.cfg
├── inventory.ini
├── collections/
│   └── requirements.yml
├── compat.yml
└── .compat-output/       # Chỉ được tạo khi chạy playbook
```

**`inventory.ini`**

```ini
[compat_lab]
localhost ansible_connection=local
```

**`ansible.cfg`**

```ini
[defaults]
inventory = ./inventory.ini
collections_path = ./.ansible/collections
```

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
```

Version minh họa phải được thay bằng bản đã kiểm thử với core đang dùng, nếu môi trường của bạn không tương thích.

### 9.2. Playbook thực hành `compat.yml`

```yaml
---
- name: Kiểm tra module ngoài core trên localhost
  hosts: compat_lab
  gather_facts: false
  connection: local

  vars:
    test_dir: "{{ playbook_dir }}/.compat-output"
    test_file: "{{ test_dir }}/app.ini"

  tasks:
    - name: Tạo thư mục chỉ chứa artifact lab
      ansible.builtin.file:
        path: "{{ test_dir }}"
        state: directory
        mode: "0700"

    - name: Ghi key INI bằng module của community.general
      community.general.ini_file:
        path: "{{ test_file }}"
        section: app
        option: log_level
        value: info
        mode: "0600"
      register: compat_result

    - name: Kiểm tra file được tạo và quyền truy cập
      ansible.builtin.stat:
        path: "{{ test_file }}"
      register: result_stat

    - name: Xác nhận trạng thái mong muốn
      ansible.builtin.assert:
        that:
          - result_stat.stat.exists
          - result_stat.stat.isreg
          - result_stat.stat.mode == '0600'
        fail_msg: "Module không tạo tệp đúng hợp đồng lab."

    - name: Ghi trạng thái changed của module
      ansible.builtin.debug:
        msg: "ini_file.changed={{ compat_result.changed }}"
```

Playbook chỉ ghi `.compat-output/app.ini` trong thư mục bài lab. Nó không truy cập những máy khác. Với môi trường kiểm thử, dùng một workspace riêng và dữ liệu giả; không đặt thư mục lab trên vùng chia sẻ chứa secrets.

### 9.3. Chạy theo thứ tự

Trong thư mục `upgrade-compat-lab`:

```bash
# Khảo sát bản Ansible và config đang nạp
ansible --version
ansible-config dump --only-changed

# Cài collection được pin vào root của lab
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

# Xác nhận version/module và API của bản vừa cài
ansible-galaxy collection list -p ./.ansible/collections
ansible-doc -t module community.general.ini_file

# Kiểm tra playbook và host scope
ansible-playbook -i inventory.ini compat.yml --syntax-check
ansible-playbook -i inventory.ini compat.yml --list-hosts

# Thử thật nhưng chỉ trên localhost lab
ansible-playbook -i inventory.ini compat.yml
ansible-playbook -i inventory.ini compat.yml
```

Lần đầu có thể ghi `changed: true` ở task tạo tệp/INI. Lần hai, nếu trạng thái đã đúng và module giữ được idempotency với đầu vào này, task ghi INI **dự kiến** báo `changed: false`. Kết quả cụ thể cần kiểm tra ở output thật; đừng khẳng định mọi phiên bản sẽ giống nhau chỉ vì tên module không đổi.

### 9.4. Lab chứng minh gì?

| Kiểm tra | Bằng chứng | Giới hạn |
| --- | --- | --- |
| `ansible-galaxy collection list` | Collection có trong root lab | Không chứng minh module API phù hợp |
| `ansible-doc` | Plugin được nhận diện, tài liệu options truy cập được | Không thay kiểm thử runtime |
| `--syntax-check` | Playbook parse được | Chưa ghi/đọc file thật |
| Chạy lần đầu | Module hoạt động trên localhost lab | Chưa chứng minh kết quả trên production |
| Chạy lần hai | Quan sát khả năng idempotent ở một cấu hình | Chưa đại diện cho mọi option/module |

Nếu mục tiêu nâng cấp là module `cisco.ios` hoặc `amazon.aws`, lab này chỉ chứng minh **nguyên tắc kiểm tra**; cần thêm scenario tương ứng trên thiết bị/cloud test và dependency đặc thù.

## 10. Ma trận kiểm thử khi nâng cấp

Một phiên bản mới cần được thử với đủ các kết hợp mà hệ thống **cam kết hỗ trợ**. Tuy nhiên, không cần test mọi tổ hợp có thể tưởng tượng; hãy chọn matrix theo thực tế inventory, role và mức độ rủi ro.

### 10.1. Ví dụ ma trận theo vai trò

| Role/workload | Core cũ + collection cũ | Core mới + collection cũ | Core mới + collection mới |
| --- | --- | --- | --- |
| `baseline_linux` trên Ubuntu | Baseline đã hoạt động | Kiểm tra compatibility core | Kiểm tra tổng thể + runtime |
| `baseline_linux` trên RHEL | Baseline đã hoạt động | Kiểm tra interpreter/DNF | Kiểm tra package/SELinux |
| `network_backup` trên IOS | Baseline đọc-only | Kiểm tra connection plugins | Kiểm tra lệnh, facts và backup |
| `cloud_inventory` trên AWS | Baseline discovery | Kiểm tra EE/Python SDK | Kiểm tra plugin filters/grouping |

Đây là một *ma trận thiết kế*, không phải các tổ hợp đều được khẳng định tương thích. Nếu core mới + collection cũ **không nằm trong phạm vi `requires_ansible` công bố**, không nên ép chạy để “kiểm tra may rủi” trên production; chọn các bản mục tiêu hợp lệ hoặc thử trong môi trường cô lập nhằm đánh giá kế hoạch chuyển đổi.

### 10.2. Các loại kiểm thử và giới hạn

| Công cụ/phương pháp | Phát hiện tốt | Không đủ để kết luận |
| --- | --- | --- |
| `ansible-doc` | FQCN, tham số, tài liệu, module resolution | Nền tảng đích và API hoạt động |
| `ansible-playbook --syntax-check` | Cú pháp YAML/playbook, một số lỗi resolution | Runtime đầy đủ, dynamic includes, trạng thái thực |
| `ansible-lint` | Quy ước, FQCN, anti-pattern và một số lỗi tĩnh | Tương thích OS/API hoặc secret leakage ở runtime |
| `--check --diff` | Dự báo thay đổi ở module hỗ trợ | Mọi task đều mô phỏng được, không lộ secret |
| Molecule | Converge, idempotence, verify trên platform test | Các môi trường ngoài matrix được bảo đảm |
| `ansible-test sanity` | Kiểm tra code/plugin theo chuẩn dành cho tác giả collection | Tác động vận hành khi chạy qua inventory thật |
| Integration test staging | Module + runtime + OS/API tương ứng | Production topology, lưu lượng và dữ liệu thật |
| Canary | Tác động trên phạm vi nhỏ của môi trường thực | Toàn bộ cụm hoặc mọi nhánh ít gặp an toàn |

Đối với **tác giả collection**, `ansible-test` có thể cung cấp các kiểm tra sanity/unit/integration phù hợp. Đối với **người tiêu thụ collection bên thứ ba**, thông thường ưu tiên test role/playbook đang gọi module trên đúng phiên bản EE và nền tảng, không mặc định phải chạy toàn bộ test suite nội bộ của maintainer.

### 10.3. Chạy kiểm thử song song nhiều môi trường CI

Khi có hai ứng viên core/collection, CI có thể build hai môi trường **cô lập**, rồi chạy chung các scenario:

```text
CI matrix:
  env A: EE hiện tại, core và collections đã pin
  env B: EE ứng viên, core và collections mục tiêu

Mỗi env:
  1. ansible --version / collection list
  2. ansible-doc các FQCN đang dùng
  3. lint + syntax
  4. Molecule hoặc integration trên test host
  5. kiểm tra idempotence, assertions, logs
```

Không chia sẻ chung thư mục Python packages hoặc mutable collection directory giữa hai test job, vì việc cài vào cùng root có thể khiến kết quả phụ thuộc thứ tự chạy.

## 11. Khi nâng nhiều thứ cùng lúc: tránh đánh mất nguyên nhân

Nếu thay đồng thời:

- `ansible-core`,
- tất cả collections lên bản mới nhất,
- Python runtime,
- EE base image,
- OS của managed hosts,

thì khi một playbook lỗi sẽ rất khó xác định nguyên nhân. Một kế hoạch dễ chẩn đoán hơn là **thử những bước thay đổi được kiểm soát**, miễn các kết hợp trung gian nằm trong phạm vi hỗ trợ.

### Mẫu quy trình có kiểm soát

1. **Baseline:** chạy test với EE và versions hiện tại, ghi nhận output.
2. **Đánh giá metadata:** chọn phiên bản core và collection có dải hỗ trợ giao nhau; kiểm tra Python và SDK.
3. **Kiểm thử từng biến số trong môi trường cô lập:** đổi core hoặc collection theo thứ tự phù hợp ma trận support.
4. **Kiểm thử tổ hợp mục tiêu:** build EE hoàn chỉnh, chạy lint, syntax, Molecule và integration.
5. **Canary:** thử trên một host/nhóm có khả năng quan sát và phục hồi.
6. **Triển khai theo batch:** theo dõi health, `changed`, failures và metrics trước khi chuyển batch.
7. **Đóng thay đổi:** lưu versions, digest, bằng chứng và tài liệu rollback.

Một số nâng cấp bắt buộc thay nhiều thành phần cùng lúc vì bộ cũ/mới **không có cặp tương thích trung gian**. Trong trường hợp đó, vẫn dùng các EE cô lập và thử toàn bộ candidate trước khi áp dụng, thay vì buộc production chạy một tổ hợp không được hỗ trợ.

```mermaid
flowchart TD
    A["Baseline với EE hiện tại"] --> B["Đọc release notes và requires_ansible"]
    B --> C{"Có tổ hợp core/collection hợp lệ?"}
    C -->|Không| D["Đổi kế hoạch hoặc chọn bản tương thích khác"]
    C -->|Có| E["Build EE ứng viên được pin"]
    E --> F["Static checks + Molecule + integration"]
    F --> G{"Qua tất cả quality gates?"}
    G -->|Không| H["Giữ EE cũ, điều tra và sửa"]
    G -->|Có| I["Canary với host đại diện"]
    I --> J{"Health/idempotence/API đạt?"}
    J -->|Không| H
    J -->|Có| K["Rollout theo batch + audit"]
```

## 12. Lỗi nâng cấp phổ biến và hướng điều tra

| Triệu chứng | Khả năng gây lỗi | Cách xác minh |
| --- | --- | --- |
| `couldn't resolve module/action` | FQCN sai, collection thiếu, sai search path, plugin bị xóa | `ansible-doc`, `collection list`, effective config |
| `requires_ansible` warning | Collection công bố dải core khác bản đang chạy | Metadata bản release và `ansible --version` |
| `Unsupported parameters` | Thay đổi module API, redirect sang plugin khác | `ansible-doc` đúng version, release notes |
| `Failed to import boto3/botocore` | Python SDK thiếu trong nơi thực thi | Kiểm tra EE/interpreter và dependency manifest |
| Module không chạy trên Ubuntu/RHEL cũ | Interpreter hoặc package manager không còn tương thích | OS version/Python thực, matrix platform |
| Network task lỗi sau upgrade | Network collection hoặc connection plugin thay đổi | `ansible_network_os`, EE, protocol và thiết bị lab |
| Cloud dynamic inventory rỗng | Filter/API/IAM/plugin/SDK có thể thay đổi | `ansible-inventory`, sync log, vùng và quyền |
| `--syntax-check` qua nhưng runtime fail | Thiếu dependency, phiên bản API hoặc auth/host | Chạy test trên môi trường đúng và xét traceback |
| Idempotence fail lần hai | Thay đổi handling/default/changed reporting | Molecule, diff và trạng thái thực |
| AWX job lỗi, laptop chạy được | EE image, project revision hoặc path khác | Kiểm tra Job Template, digest, manifest EE |
| Kết quả `register` bị đổi | Collection/module trả các trường khác | Đối chiếu output không nhạy cảm từ bản cũ/mới |
| Một batch production lỗi sau canary | Distro/role/topology khác hoặc feature ít gặp | Dừng batch, đối chiếu compatibility matrix |

### Một lỗi có thể có nhiều lớp

Ví dụ `community.general.ini_file` không được tìm thấy sau khi nâng EE. Có thể do:

1. `community.general` không nằm trong image mới.
2. Collection đã được bundle nhưng search path trong job khác.
3. Module bị đổi/loại bỏ ở version mới.
4. Job thực sự chạy image digest cũ, không phải image vừa build.

Điều tra **tên, phiên bản, nơi cài và nơi chạy** trước khi kết luận chỉ cần thêm một dòng `ansible-galaxy collection install`.

## 13. Nâng cấp trong AWX/Automation Controller

AWX/Controller tách biệt **Project**, **Inventory**, **Credentials**, **Job Template** và **Execution Environment**. Một job production có thể tải playbook mới nhưng vẫn chạy với EE cũ; ngược lại, EE mới có thể chứa module khác với bản mà playbook đã kiểm thử.

### Các bước xác minh

1. Ghi lại **Project revision** và source repository đã được duyệt.
2. Xác định Job Template sử dụng **EE image/digest** nào; không chỉ xem tên hiển thị.
3. So sánh EE ứng viên và EE hiện tại: core, Python, collections, SDK và `ansible.cfg`.
4. Đối với Inventory Source động, kiểm tra **EE dùng để sync inventory**, vì nó có thể khác EE chạy Job Template.
5. Kiểm tra khả năng phân giải FQCN và plugin trong chính EE ứng viên.
6. Chạy Job Template lab/staging với cùng cấu hình credentials type nhưng quyền hạn thấp hơn.
7. Bật approval/khóa deployment khi nâng các jobs sản xuất; có rollback sang EE digest trước đó.
8. Giám sát job history và health trên host, không chỉ trạng thái `successful`.

Không nên sửa bằng cách cài trực tiếp Python package hoặc collection vào container EE đang chạy. Khi job mới dùng container khác, thay đổi tạm đó có thể biến mất. Hãy **cập nhật manifest, build lại EE, thử nghiệm rồi phát hành image bất biến**.

### Hai nguồn lỗi với inventory động

| Tình huống | Nơi kiểm tra |
| --- | --- |
| `amazon.aws.aws_ec2` không được nhận diện lúc Inventory Source Sync | Source EE có collection `amazon.aws`? Inventory plugin có được hỗ trợ bởi core version đó? |
| Inventory Source Sync thành công nhưng playbook dùng `amazon.aws.ec2_instance_info` lỗi import | Job EE hoặc Python nơi module chạy có `boto3` và SDK cần thiết không? |

Không suy rằng *một* job thành công chứng minh tất cả EE liên quan cùng tương thích.

## 14. Bảo mật trong quá trình thử nghiệm nâng cấp

Quá trình chẩn đoán thường đòi log chi tiết và hiển thị version. Tuy nhiên:

- Không in toàn bộ environment của runner; có thể chứa token/Vault password.
- Không chia sẻ private SSH key, cloud credentials hoặc tệp state để “kiểm tra dependency”.
- Không chạy PR chưa review với secrets production chỉ để xem syntax có qua không.
- Không sử dụng một collection mới không rõ nguồn trong EE giữ prod credentials.
- Không bật `--diff` vô điều kiện cho task render file chứa secret; dùng `diff: false`, `no_log: true` khi cần.
- Không tắt host-key checking hoặc nới IAM để che lỗi runtime sau nâng cấp.
- Không tiếp tục rollout nếu số host trong inventory thay đổi bất thường sau khi nâng plugin dynamic inventory.

### Phân biệt Vault và tính tương thích

Ansible Vault mã hóa dữ liệu **lúc lưu trữ**. Sau khi nâng core hoặc collection, lỗi giải mã có thể liên quan vault ID, secret nguồn hoặc cách job cấp credential; không phải cứ thay collection là có thể giải quyết. Cũng không nên giải mã toàn bộ `group_vars` ra plaintext để một plugin mới “đọc được”. Điều tra đúng lớp: version/credential/variable loader/role API, đồng thời giữ bí mật trong giới hạn quyền được phép.

## 15. Checklist nâng cấp có thể tái sử dụng

| Giai đoạn | Câu hỏi bắt buộc | Tiêu chí qua |
| --- | --- | --- |
| Khảo sát | Đã chụp core, Python, collections, EE và host matrix? | Baseline rõ và tái tạo được |
| Đánh giá metadata | `requires_ansible`, release notes và phiên bản API có phù hợp? | Không có tổ hợp ngoài support policy |
| Kiểm tra dependency | SDK/library nằm đúng nơi plugin chạy? | Import/module runtime hoạt động |
| Kiểm tra tên | FQCN/roles/plugin redirects có hợp lệ? | `ansible-doc` nhận diện plugin |
| Parse | Playbook/role có syntax và option hợp lệ? | `--syntax-check`, lint đạt |
| Chạy thử | Trạng thái mong muốn và idempotence có đúng? | Test lab/Molecule đạt |
| Môi trường | OS/API/thiết bị nằm trong matrix được hỗ trợ? | Test đại diện từng lớp |
| Canary | Host và service còn healthy? | Readiness/version/metrics đạt |
| Rollout | Có khóa triển khai, giới hạn batch, giám sát? | Không phát hiện lỗi vượt ngưỡng |
| Khôi phục | EE cũ, manifest cũ và runbook còn sẵn? | Có đường dừng/đảo thay đổi hợp lệ |
| Audit | Ghi nhận versions, actor, scope và kết quả? | Có bằng chứng không chứa secret |

## 16. Bài tập tình huống

**Tình huống 1 — `requires_ansible`.** Collection mới có metadata yêu cầu một phiên bản `ansible-core` cao hơn bản EE hiện tại. Nhưng lệnh `ansible-galaxy collection install` vẫn chạy xong. Có nên triển khai không?

> **Đáp án gợi ý:** Chưa. Cài đặt thành công không chứng minh collection nằm trong dải core được hỗ trợ. Phải chọn tổ hợp version phù hợp, build EE tương ứng và chạy test trước khi triển khai.

**Tình huống 2 — Module còn tên nhưng đổi option.** `ansible-doc` nhận được FQCN, `--syntax-check` hoặc runtime báo `Unsupported parameters`. Hãy xác định lớp lỗi.

> **Đáp án gợi ý:** Lỗi thuộc **API module**, không phải collection discovery thuần túy. Đọc options/release notes của đúng version, sửa task hoặc pin version tương thích.

**Tình huống 3 — Thiếu SDK.** `amazon.aws.ec2_instance_info` được loader tìm thấy nhưng lúc chạy báo thiếu `boto3`. Cần cài thư viện ở đâu?

> **Đáp án gợi ý:** Ở **môi trường Python nơi module thực sự chạy**. Nếu task delegate tới localhost trong EE, dependency cần nằm ở EE, không phải tự động trên EC2 target.

**Tình huống 4 — Laptop khác AWX.** Developer nâng collection trên laptop rồi thông báo “đã kiểm tra, mọi thứ ổn”; AWX Job Template vẫn dùng một EE cũ. Kết luận được gì?

> **Đáp án gợi ý:** Chỉ có bằng chứng từ laptop. Cần kiểm tra Project revision, image digest EE, collection versions/SDK và test trong đúng EE của job.

**Tình huống 5 — Bản core mới không nhận Python cũ.** Một nhóm host chạy Python rất cũ, trước đây được Ansible hỗ trợ. Sau nâng core, module remote lỗi. Có nên chỉ cài `boto3` lên controller?

> **Đáp án gợi ý:** Không. Đây có thể là vấn đề Python trên **managed node**; cần xác nhận dải Python mà core mới hỗ trợ, interpreter thực và kế hoạch nâng OS/Python hoặc giữ bộ công cụ tương thích.

**Tình huống 6 — FQCN đổi.** Một module từng được gọi bằng short name, sau nâng cấp loader chọn module ở collection khác. Nên làm gì?

> **Đáp án gợi ý:** Viết FQCN được phê duyệt, pin collection và kiểm tra plugin search path, sau đó thử lại API/semantics. Không dựa vào short name mơ hồ khi nâng cấp.

**Tình huống 7 — Idempotency.** Task nâng cấp cài đặt chạy thành công nhưng lần thứ hai vẫn báo `changed` và restart service, dù cấu hình không đổi. Có thể coi upgrade đã đạt chưa?

> **Đáp án gợi ý:** Chưa đạt tiêu chí idempotency mong muốn. Cần điều tra handler, `changed_when`, default hoặc hành vi module mới, đo tác động thực và điều chỉnh/test.

**Tình huống 8 — Inventory cloud.** Sau khi nâng `amazon.aws`, Inventory Source trả 0 host, trong khi AWS vẫn có 30 VM đang chạy. Có nên tự động tiếp tục triển khai trên inventory cũ?

> **Đáp án gợi ý:** Không. Xác minh plugin, filter, credential, IAM, region, EE và trạng thái sync. Số lượng host bất thường phải là điều kiện chặn deploy.

**Tình huống 9 — Thay tất cả trong một lượt.** Nhóm nâng core, tất cả collections, Python của EE và OS cùng lúc. Khi CI fail, khó biết nguyên nhân. Đề xuất quy trình nào?

> **Đáp án gợi ý:** Thu thập baseline; đối chiếu support constraints; xây dựng và thử các tổ hợp được hỗ trợ trong môi trường cô lập; triển khai ứng viên tổng thể qua canary rồi batch. Không buộc chạy tổ hợp trung gian ngoài phạm vi hỗ trợ trên production.

**Tình huống 10 — Rollback EE.** Một upgrade chỉ thay EE và collection, không thay DB schema hoặc format dữ liệu. Có thể rollback bằng cách đổi lại EE digest trước không?

> **Đáp án gợi ý:** Có thể là bước khôi phục khả thi, nhưng **phải xác minh** các thay đổi đã được playbook mới áp dụng lên host có tương thích với EE/role cũ không. Đổi EE không tự đảo mọi file/config/service hoặc thay đổi không thể đảo.

## 17. Ghi nhớ

1. **Tương thích là một chuỗi:** `ansible-core` → collection → module/plugin API → Python/SDK → OS/API đích → trạng thái vận hành.
2. **Metadata `requires_ansible` là tín hiệu quan trọng nhưng chưa đủ.** Cần đọc release notes và kiểm thử những module thực tế đang dùng.
3. **Đọc phiên bản từ đúng môi trường chạy:** laptop, venv, CI runner và AWX EE có thể khác nhau.
4. **`ansible-doc` kiểm tra phân giải tên/API; test runtime kiểm tra hành vi.** Không dùng một phép kiểm thay tất cả.
5. **Pin collections, Python dependencies và EE** để nâng cấp có thể tái tạo, so sánh và khôi phục.
6. **Kiểm tra đúng nơi Python/library được sử dụng.** Nạp plugin ở controller/EE khác với chạy module trên managed host.
7. **Nâng cấp theo matrix và canary**; ưu tiên giữ nguyên tác động cuối cùng, idempotency, health và quyền bảo mật.
8. **Rollback công cụ không tự rollback dữ liệu hay cấu hình đã thay đổi.** Chuẩn bị runbook khôi phục phù hợp trước khi đưa nâng cấp lên production.

Tài liệu tham khảo: [Ansible — Collection installation](https://docs.ansible.com/ansible/latest/collections_guide/collections_installing.html), [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html), [Ansible — Collection metadata structure](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections_structure.html), [Ansible — ansible-doc CLI](https://docs.ansible.com/ansible/latest/cli/ansible-doc.html), [Ansible — Python 3 Support](https://docs.ansible.com/ansible/latest/reference_appendices/python_3_support.html), [Ansible — Testing strategies](https://docs.ansible.com/ansible/latest/reference_appendices/test_strategies.html), [Ansible — Interpreter discovery](https://docs.ansible.com/ansible/latest/reference_appendices/interpreter_discovery.html).
