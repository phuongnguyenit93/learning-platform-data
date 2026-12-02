# Phân biệt phụ thuộc collection với thư viện Python hoặc gói hệ thống

Khi xây dựng playbook Ansible để cấu hình nhiều máy, một lỗi rất thường gặp là **đã cài collection nhưng task vẫn không chạy được**. Nguyên nhân có thể là thiếu thư viện Python, thiếu lệnh hoặc dịch vụ của hệ điều hành, hay đã cài đúng gói nhưng ở **sai nơi thực thi**. Ba loại phụ thuộc này có vai trò riêng, cách cài đặt riêng và phải được quản lý riêng.

Trong chương **Collections**, bài học này giúp bạn xác định chính xác một thành phần Ansible cần gì, cần cài ở đâu và nên khai báo phụ thuộc thế nào để playbook, role, inventory, Vault, các module và plugin Jinja2 hoạt động nhất quán từ máy phát triển đến môi trường vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Ansible collection**, **thư viện Python** và **gói hệ thống** bằng chức năng và công cụ quản lý của chúng.
- Xác định phụ thuộc cần nằm trên **control node**, trong **Execution Environment (EE)** hay trên **managed node**.
- Đọc thông báo lỗi để tìm đúng lớp phụ thuộc bị thiếu, tránh cài nhầm bằng `ansible-galaxy`, `pip` hoặc `apt/dnf`.
- Tổ chức `requirements.yml` cho collection, `requirements.txt` cho Python và `bindep.txt` cho gói hệ thống của EE.
- Viết quy trình chuẩn bị hạ tầng có thể kiểm tra lại, giảm khác biệt giữa các máy và các lần triển khai.

## 2. Ba loại phụ thuộc: khác nhau ở đâu?

| Loại phụ thuộc | Cung cấp gì? | Ví dụ | Công cụ phổ biến |
| --- | --- | --- | --- |
| **Ansible collection** | Module, role, lookup plugin, filter plugin, inventory plugin, tài liệu… cho Ansible | `ansible.posix`, `community.general`, `kubernetes.core` | `ansible-galaxy collection install` |
| **Thư viện Python** | Mã Python mà module/plugin sử dụng để gọi API, xử lý dữ liệu hoặc giao tiếp dịch vụ | `kubernetes`, `hvac`, `requests`, `boto3` | `python -m pip install`, trình quản lý gói Python của OS, EE |
| **Gói hệ thống** | Lệnh thực thi, thư viện native, daemon, service, công cụ quản trị và các thành phần từ kho phần mềm OS | `firewalld`, `git`, `openssh-client`, các gói Python bindings do distro đóng gói | `apt`, `dnf`, `yum`, `ansible.builtin.package`, EE |

**Collection không phải gói Python.** Việc cài `kubernetes.core` bằng `ansible-galaxy` giúp Ansible tìm thấy các module của collection, nhưng không đồng nghĩa môi trường Python đã có thư viện `kubernetes`. Ngược lại, `pip install kubernetes` không cung cấp các module Ansible trong `kubernetes.core`.

**Thư viện Python không phải gói hệ thống.** Một gói hệ thống có thể chứa Python bindings (ví dụ `python3-firewall`) nhưng chúng được quản lý theo distro và được cài vào một môi trường Python cụ thể. Một gói Python cài qua `pip` không tự tạo hoặc khởi động dịch vụ hệ thống như `firewalld`.

> Quy tắc kiểm tra nhanh: «**Ansible có tìm thấy plugin không?**» là câu hỏi về collection; «**plugin có import được thư viện không?**» là câu hỏi về Python; «**máy có lệnh, thư viện native hoặc dịch vụ cần thiết không?**» là câu hỏi về hệ điều hành.

## 3. Quan trọng nhất: phụ thuộc phải có ở đúng nơi chạy

Hãy phân biệt **máy điều khiển** (*control node*) và **máy được quản lý** (*managed node*):

~~~text
                  CONTROL NODE
        +-------------------------------+
        | ansible-playbook / EE          |
        | - ansible-core                 |
        | - collections (module/plugin)  |
        | - Python của controller        |
        | - lookup/filter/action plugin  |
        +---------------+---------------+
                        |
          SSH/WinRM/connection plugin
                        |
          +-------------v-------------+
          |        MANAGED NODE       |
          | - interpreter đích        |
          | - Python dùng cho module  |
          | - package, binary, daemon |
          +---------------------------+
~~~

Một task Ansible không nhất thiết thực thi toàn bộ trên cùng một máy:

1. **Ansible đọc playbook và tìm module/plugin** từ các collection trong môi trường điều khiển.
2. **Lookup, filter và nhiều action plugin** xử lý phía controller; thư viện Python mà chúng nhập thường phải có trong Python của controller hoặc trong EE đang chạy Ansible.
3. **Đa số module Python điều khiển Linux qua SSH** được chuyển sang managed node để thực thi; các thư viện Python mà module cần thường phải tồn tại trong môi trường Python trên **managed node**.
4. **Lệnh hệ điều hành và dịch vụ** phải hiện diện tại máy thực sự sử dụng chúng. Một task dùng `become: true` vẫn chạy ở managed node, chỉ thay đổi quyền thực thi.
5. Với `delegate_to: localhost`, task được ủy quyền sang localhost; khi chạy trong EE, «localhost» thường là môi trường thực thi Ansible, không nhất thiết là máy vật lý bên ngoài container.

### Bảng xác định vị trí phụ thuộc

| Thành phần đang dùng | Phụ thuộc đặt ở đâu? | Vì sao? |
| --- | --- | --- |
| `ansible.posix.firewalld` (module) | Collection có trong môi trường Ansible của controller/EE | Ansible phải tìm được module qua tên FQCN |
| Python bindings cho `firewalld` | Python trên managed node nơi module thực thi | Module cần giao tiếp với firewalld ở máy đích |
| Gói và dịch vụ `firewalld` | Managed node | Tường lửa được cấu hình trên máy đích |
| `community.hashi_vault.hashi_vault` (lookup plugin) | Collection và thư viện Python cần thiết ở controller/EE | Lookup xử lý dữ liệu phía điều khiển |
| `kubernetes.core.k8s` với `delegate_to: localhost` | Collection ở controller/EE; Python Kubernetes client ở môi trường localhost thực thi module | Module gọi Kubernetes API từ máy được ủy quyền |
| Một module dùng lệnh `git` tại managed node | Binary `git` trên managed node, nếu module/tác vụ yêu cầu | Command chạy trên máy đích |

**Ngoại lệ cần nhớ:** mô hình module chạy trên managed node là nguyên tắc phổ biến với Linux qua SSH, không phải quy luật cho mọi plugin hoặc connection type. Luôn xem mục **Requirements** của đúng module/plugin và xác định task có `delegate_to`, `connection: local` hoặc chạy trong EE không.

## 4. Phụ thuộc collection: những gì `ansible-galaxy` quản lý

Collection là đơn vị phân phối nội dung Ansible theo **namespace.collection**. Một module nên được gọi với tên đầy đủ (*Fully Qualified Collection Name* – FQCN):

~~~yaml
- name: Bật cổng 8080 trong firewalld
  ansible.posix.firewalld:
    port: 8080/tcp
    permanent: true
    immediate: true
    state: enabled
~~~

Ở đây:

- `ansible` là namespace, `posix` là collection, `firewalld` là module.
- `ansible.builtin.package` là module có sẵn trong `ansible-core`, không cần tải một collection bên ngoài chỉ để dùng module đó.
- Những collection có trong bản phân phối cộng đồng `ansible` không nhất thiết đã có nếu bạn chỉ cài `ansible-core`. Hãy khai báo và kiểm tra collection thực sự cần cho dự án.

Tạo `requirements.yml` cho collection:

~~~yaml
---
collections:
  - name: ansible.posix
    version: ">=1.0.0"
  - name: community.hashi_vault
  - name: kubernetes.core
~~~

Cài collection vào môi trường Ansible:

~~~bash
ansible-galaxy collection install -r requirements.yml

# Xem collection Ansible tìm thấy
ansible-galaxy collection list

# Xem tài liệu module/plugin cụ thể
ansible-doc -t module ansible.posix.firewalld
ansible-doc -t lookup community.hashi_vault.hashi_vault
~~~

Giới hạn phiên bản như `>=1.0.0` chỉ mang tính minh họa cú pháp; dự án thật cần chọn dải tương thích và khóa phiên bản cụ thể theo quy trình phát hành. Nếu Ansible được chạy trong container/EE, phải bảo đảm collection cũng nằm trong môi trường đó hoặc đường dẫn collection mà nó sử dụng.

### 4.1. Phụ thuộc giữa các collection

Collection có thể khai báo **collection khác** trong metadata khi phát hành (ví dụ khóa `dependencies` của `galaxy.yml`). Khi cài collection qua công cụ hỗ trợ phân giải phụ thuộc, Ansible Galaxy có thể cài thêm các collection liên quan.

Tuy nhiên, điều đó **không** có nghĩa `ansible-galaxy` tự chạy `pip install` để cài SDK Python hay `dnf install` để cài daemon của hệ điều hành. Ba hệ sinh thái có công cụ giải phụ thuộc khác nhau.

### 4.2. Khi nào nghi ngờ thiếu collection?

Các triệu chứng thường gặp:

- Lỗi dạng «couldn't resolve module/action» khi Ansible phân tích task.
- `ansible-doc -t module namespace.collection.module` không tìm thấy module.
- Một playbook chạy tốt trên máy cá nhân nhưng trong CI báo không tìm thấy plugin.

Hướng xử lý: xác minh **FQCN**, phiên bản collection, cấu hình `collections_paths` / môi trường Ansible, sau đó cài collection đúng trong controller/EE. Không giải quyết lỗi «không tìm thấy module» bằng cách tự động cài Python package có tên tương tự.

## 5. Phụ thuộc thư viện Python: xét plugin và interpreter

Thư viện Python là mã mà một module/plugin import khi chạy. Việc nó cần nằm ở đâu phụ thuộc **địa điểm code Python được thực thi**.

### 5.1. Plugin chạy ở controller

Ví dụ, lookup plugin tích hợp HashiCorp Vault thông qua `community.hashi_vault` có thể cần thư viện Python `hvac` trong **Python của controller/EE**:

~~~bash
# Hai lớp phụ thuộc riêng
ansible-galaxy collection install community.hashi_vault
python -m pip install hvac

# Kiểm tra Python environment mà lệnh này đang dùng
python -m pip show hvac

# Xem yêu cầu cụ thể của lookup plugin
ansible-doc -t lookup community.hashi_vault.hashi_vault
~~~

Nếu `hvac` nằm trong một virtual environment khác môi trường Ansible đang chạy, plugin vẫn có thể báo thiếu thư viện. Không nên ép cài trực tiếp vào Python hệ thống được OS quản lý; ưu tiên virtual environment, EE hoặc cơ chế cài package do bản phân phối hỗ trợ.

**Lưu ý bảo mật:** ví dụ chỉ minh họa lớp phụ thuộc. Token truy cập Vault không nên ghi thẳng vào mã nguồn, `requirements.yml` hay lệnh shell được lưu trong lịch sử; hãy dùng Ansible Vault hoặc cơ chế cấp bí mật phù hợp và bảo vệ log.

### 5.2. Module chạy trên managed node

Một module có thể import thư viện Python trên **managed node**. Khi đó `pip install` trên controller không giúp được. Thậm chí nếu máy đích có thư viện, Ansible vẫn lỗi khi dùng **interpreter khác**.

Ví dụ:

~~~yaml
# inventory.yml
all:
  children:
    app_servers:
      hosts:
        app01.example.internal:
          ansible_python_interpreter: /usr/bin/python3
~~~

Nếu module chạy với `/usr/bin/python3`, thư viện mà module cần phải import được từ interpreter đó. Một package chỉ tồn tại trong `/opt/app/.venv/bin/python` không tự động sẵn có trong `/usr/bin/python3`.

Kiểm tra từ máy được quản lý theo đúng interpreter đã chọn:

~~~bash
/usr/bin/python3 -m pip show <ten-goi>
/usr/bin/python3 -c "import <ten_module>; print(<ten_module>.__file__)"
~~~

Các placeholder trong lệnh trên cần được thay bằng tên package và module import thực tế. `pip show` dùng tên package phân phối; tên `import` đôi khi khác tên package. Nếu môi trường Python hệ thống bị distro khóa quản lý gói (ví dụ cơ chế *externally managed environment*), hãy dùng package của OS hoặc thiết kế interpreter/virtual environment phù hợp thay vì ép `pip` ghi vào hệ thống.

### 5.3. `ansible.builtin.pip` cũng phải chạy đúng host

Ví dụ minh họa việc cài package Python ở managed node:

~~~yaml
- name: Cài thư viện Python phục vụ module trên máy đích
  hosts: app_servers
  become: true
  tasks:
    - name: Cài Python dependency trong virtual environment đã được chuẩn bị
      ansible.builtin.pip:
        name: requests
        virtualenv: /opt/automation/venv
        state: present
~~~

Điều kiện: virtual environment và các công cụ cần để tạo/quản lý nó phải khả dụng theo môi trường OS. Package nằm trong `/opt/automation/venv` chỉ hỗ trợ module sử dụng interpreter tương ứng; **không tự thay đổi** `ansible_python_interpreter`. Khi thiết kế triển khai thật, kiểm tra khả năng tương thích giữa interpreter, package và module trước khi chọn cách cài.

## 6. Phụ thuộc gói hệ thống: công cụ, bindings và dịch vụ

Phụ thuộc ở lớp OS có thể là:

- **Chương trình:** `git`, `rsync`, `tar` hoặc một CLI được task gọi.
- **Daemon/dịch vụ:** `firewalld`, `nginx`, `postgresql`…
- **Thư viện native hoặc Python bindings do distro cung cấp:** ví dụ `python3-firewall` trên một số hệ điều hành họ RHEL.
- **Thành phần hạ tầng:** chứng chỉ CA, tiện ích mạng, dịch vụ D-Bus hoặc thư viện hệ thống tương ứng với module.

Trong playbook, ưu tiên module package độc lập distro khi có thể:

~~~yaml
- name: Cài gói hệ điều hành cho các máy Linux được quản lý
  hosts: linux_servers
  become: true
  tasks:
    - name: Bảo đảm git đã có trên managed node
      ansible.builtin.package:
        name: git
        state: present
~~~

`ansible.builtin.package` gọi trình quản lý gói thích hợp ở máy đích. Tên gói có thể khác nhau giữa Debian, Ubuntu, RHEL, Fedora và các phiên bản OS; một số gói cần repository bổ sung. Khi đó hãy dùng biến theo OS family hoặc module package manager tương ứng thay vì giả định một danh sách tên gói chạy được ở mọi nơi.

**Không thể thay thế** một daemon OS bằng việc cài Python SDK có tên gần giống nó. Chẳng hạn, có Python bindings để điều khiển tường lửa vẫn chưa bảo đảm dịch vụ `firewalld` đang cài và chạy trên managed node.

## 7. Ví dụ end-to-end: mở cổng bằng `ansible.posix.firewalld`

Giả sử đội vận hành cấu hình nhiều máy **Rocky Linux / RHEL tương thích**, có kho phần mềm chứa `firewalld` và bindings Python tương ứng. Bài toán cần **hai lớp phụ thuộc trên hai phía**:

1. Controller/EE cần collection `ansible.posix` để Ansible tìm được module `ansible.posix.firewalld`.
2. Managed node cần service `firewalld` hoạt động và Python bindings mà module sử dụng (thường được distro cung cấp qua `python3-firewall`).

### 7.1. Khai báo và cài collection tại controller

~~~yaml
# requirements.yml
collections:
  - name: ansible.posix
~~~

~~~bash
ansible-galaxy collection install -r requirements.yml
~~~

### 7.2. Chuẩn bị gói và dịch vụ tại managed node

~~~yaml
# firewall.yml - Ví dụ cho distro có hai gói dưới đây
- name: Chuẩn bị và cấu hình tường lửa trên máy Linux phù hợp
  hosts: firewalls
  become: true
  gather_facts: true

  tasks:
    - name: Cài firewalld và Python bindings cho firewalld
      ansible.builtin.package:
        name:
          - firewalld
          - python3-firewall
        state: present

    - name: Bật và khởi động firewalld
      ansible.builtin.service:
        name: firewalld
        enabled: true
        state: started

    - name: Cho phép TCP 8080
      ansible.posix.firewalld:
        port: 8080/tcp
        permanent: true
        immediate: true
        state: enabled
~~~

Lệnh chạy thử sau khi đã có inventory kết nối hợp lệ:

~~~bash
ansible-playbook -i inventory.yml firewall.yml --syntax-check
ansible-playbook -i inventory.yml firewall.yml --check --diff
~~~

**Giải thích theo thứ tự task:**

- `ansible-galaxy` chuẩn bị **collection** trước khi Ansible phân tích playbook.
- `ansible.builtin.package` cài **OS packages** trên từng máy đích.
- `ansible.builtin.service` đảm bảo **dịch vụ OS** đã chạy.
- `ansible.posix.firewalld` dùng code Ansible của collection và khả năng firewalld trên máy đích để cập nhật cấu hình tường lửa.

Đây là minh họa dành cho distro tương thích; tên gói bindings, đường dẫn interpreter và dịch vụ cần đối chiếu với OS thực tế. Không nên suy luận từ việc `--check` chạy được rằng mọi bước cài package/khởi động service sẽ thành công khi áp dụng thật: check mode của từng module có giới hạn, và task sau có thể phụ thuộc trạng thái mà check mode chưa thay đổi.

## 8. Trường hợp ngược lại: Kubernetes module chạy trên controller

Khi quản trị Kubernetes từ máy điều khiển, có thể thực thi module `kubernetes.core.k8s` ở localhost và gọi Kubernetes API từ đó:

~~~yaml
- name: Kiểm tra quyền truy cập Kubernetes từ môi trường điều khiển
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Đọc thông tin namespace default
      kubernetes.core.k8s_info:
        api_version: v1
        kind: Namespace
        name: default
      register: namespace_result

    - name: Hiển thị số namespace trả về
      ansible.builtin.debug:
        msg: "{{ namespace_result.resources | length }}"
~~~

Với cách chạy này, cần phân biệt:

- **Collection:** `kubernetes.core` có trong môi trường Ansible đang chạy.
- **Python SDK:** gói Python `kubernetes` và các thư viện Python khác mà **đúng phiên bản module** yêu cầu phải có ở **Python thực thi module tại localhost/EE**.
- **Hạ tầng ngoài:** Kubernetes API endpoint truy cập được, có thông tin xác thực và quyền phù hợp. Không suy ra rằng cứ có SDK là đã có quyền truy cập cluster.

Thử kiểm tra các lớp:

~~~bash
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s_info
python -m pip show kubernetes
ansible-playbook -i localhost, kubernetes-info.yml --check
~~~

Nếu đổi task sang thực thi trực tiếp trên một remote host, vị trí Python SDK cần thay đổi theo **nơi module thực sự chạy**. Cùng một FQCN không bảo đảm phụ thuộc Python luôn phải cài ở controller hoặc luôn ở managed node.

## 9. Quản lý ba lớp phụ thuộc có thể lặp lại

Một dự án Ansible có thể dùng cấu trúc rõ ràng như sau:

~~~text
ansible-project/
├── inventory.yml
├── site.yml
├── requirements.yml          # Collections/roles của Ansible
├── requirements.txt          # Python packages của controller/EE
├── bindep.txt                # OS packages của controller/EE
└── execution-environment.yml # Công thức build EE (nếu sử dụng)
~~~

### 9.1. `requirements.yml` cho nội dung Ansible

~~~yaml
---
collections:
  - name: ansible.posix
  - name: kubernetes.core
  - name: community.hashi_vault
~~~

Nếu dự án còn tiêu thụ role độc lập trên Ansible Galaxy, file này cũng có thể có phần `roles`. Việc khai báo role/collection ở đây không thay thế khai báo phụ thuộc Python hoặc OS.

### 9.2. `requirements.txt` cho Python của controller/EE

~~~text
# Ví dụ: chỉ đưa các package thực sự cần bởi plugin/module ở EE
hvac
kubernetes
~~~

Tên và phiên bản package phải được chọn theo tài liệu của **phiên bản collection/module thực sự đang dùng**. Trong dự án sản xuất, dùng cơ chế khóa/constraints và quy trình cập nhật tương thích thay vì để tất cả package tự động lên bản mới nhất.

### 9.3. `bindep.txt` cho gói hệ thống của controller/EE

~~~text
# Ví dụ công cụ cần trong image điều khiển
git
~~~

`bindep` mô tả system packages cho môi trường build/EE. Nó **không tự cài `git` hoặc `firewalld` trên các managed node**. Hãy viết role hoặc playbook chuẩn bị host nếu máy đích cần các gói đó.

### 9.4. Gom phụ thuộc controller vào Execution Environment

Nếu dùng Ansible Builder phiên bản hỗ trợ định dạng cấu hình **version 3**, bạn có thể khai báo:

~~~yaml
# execution-environment.yml
version: 3
dependencies:
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

Và xây dựng image trong môi trường đã cài Ansible Builder cùng container runtime phù hợp:

~~~bash
ansible-builder build --tag infrastructure-ee:dev
~~~

Image kết quả giúp cố định bộ collection, thư viện Python và công cụ hệ thống **trong môi trường điều khiển**. Nó không bao gồm và không tự cài các gói phải có **bên trong managed node**; các gói của máy đích vẫn cần được quản lý bởi playbook/role hoặc công cụ cung cấp máy.

## 10. Quy trình chẩn đoán lỗi phụ thuộc

Khi playbook thất bại, đừng cài ngẫu nhiên nhiều loại package. Trước tiên xác định **thành phần lỗi** và **máy/interpreter thực thi**.

| Triệu chứng | Nghi ngờ đầu tiên | Cách kiểm tra/hướng sửa |
| --- | --- | --- |
| «couldn't resolve module/action» | Thiếu hoặc sai collection/FQCN | Kiểm tra `ansible-galaxy collection list`, `ansible-doc`, collection path của controller/EE |
| «No module named …» trong lookup/filter | Python package ở controller/EE | Xác định Python chạy Ansible; kiểm tra import bằng đúng interpreter |
| «Failed to import the required Python library … on … Python» ở module remote | Python package ở managed node hoặc sai interpreter | Kiểm tra `ansible_python_interpreter` và package trong chính interpreter đó |
| «command not found» hoặc thiếu executable | Binary hệ điều hành | Cài OS package trên máy gọi lệnh; kiểm tra `PATH` và quyền |
| «service not found», «could not connect to daemon» | Thiếu hoặc chưa chạy dịch vụ | Kiểm tra package, service manager, trạng thái service trên máy đích |
| Trên laptop chạy được nhưng CI/EE lỗi | Môi trường đóng gói khác nhau | So sánh collection, Python requirements, OS deps và phiên bản EE |
| Task được `delegate_to: localhost` rồi báo thiếu SDK | SDK không có tại host được delegate | Cài SDK trong môi trường thực thi của localhost/EE, kiểm tra connection/interpreter |
| Lỗi chỉ xảy ra ở một nhóm máy | OS family, phiên bản Python hoặc package repository khác | Phân nhóm host, xác minh facts, phiên bản và nguồn gói |

### Các bước kiểm tra thực tế

**Bước 1 – Xác định FQCN và loại plugin.** Đọc task bị lỗi, xem đó là module, lookup, filter, action hay inventory plugin. Module/phần mở rộng khác nhau có vị trí thực thi khác nhau.

**Bước 2 – Kiểm tra collection phía Ansible.**

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.posix.firewalld
~~~

`ansible --version` cho biết thông tin phiên bản và một số đường dẫn cấu hình của môi trường hiện tại; hãy chạy **bên trong cùng EE/venv** với pipeline bị lỗi.

**Bước 3 – Đọc mục Requirements của module/plugin đúng phiên bản.** Xác nhận thư viện Python và OS packages nào bắt buộc, các ràng buộc phiên bản và nơi cài. Không đoán bằng cách so tên package với tên collection.

**Bước 4 – Xác định nơi chạy và interpreter.** Xem `hosts`, `connection`, `delegate_to` và `ansible_python_interpreter`. Với execution environment, kiểm tra image thực sự được pipeline sử dụng.

**Bước 5 – Cài đúng lớp phụ thuộc tại đúng nơi.** Dùng `ansible-galaxy` cho collection; `pip`, virtual environment hoặc package do OS cung cấp cho Python; `package` và `service` cho các thành phần của managed node. Cập nhật file requirements/configuration để lần chạy sau tái lập được kết quả.

**Bước 6 – Chạy lại kiểm tra theo tầng.** `--syntax-check` giúp phát hiện nhiều lỗi phân tích playbook/module; `--check --diff` mô phỏng các thay đổi mà module hỗ trợ; thực hiện triển khai thử trên inventory kiểm soát trước khi vận hành rộng.

## 11. Những hiểu nhầm cần tránh

**Hiểu nhầm 1: «Cài collection sẽ tự cài mọi thứ liên quan».** Metadata của collection có thể giải quyết phụ thuộc **collection khác**, nhưng không có nghĩa tự cài Python SDK, CLI hay daemon. Hãy đọc tài liệu của từng module/plugin.

**Hiểu nhầm 2: «Chạy `pip install` trên laptop là mọi host đều dùng được».** Python package trên laptop không tự xuất hiện trên managed node. Ngoài ra, container EE và Python virtual environment có filesystem riêng.

**Hiểu nhầm 3: «Đặt `ansible_python_interpreter` sẽ tự cài Python package vào đó».** Biến này chọn interpreter cho các module liên quan; nó không cài dependencies.

**Hiểu nhầm 4: «Một file `requirements.yml` đủ cho mọi phụ thuộc».** File dành cho Ansible Galaxy không phải file `requirements.txt` của pip và cũng không phải danh sách OS packages. Cần quản lý từng lớp bằng công cụ tương ứng.

**Hiểu nhầm 5: «Có SDK là đủ để dùng dịch vụ».** SDK giúp tương tác, nhưng service/API có thể chưa chạy, không truy cập được, hoặc thiếu quyền. Phải kiểm tra cả network, credential, dịch vụ và trạng thái máy.

**Hiểu nhầm 6: «`--syntax-check` qua là phụ thuộc runtime đầy đủ».** Kiểm tra cú pháp không chạy mọi nhánh module và không xác thực được tất cả thư viện, binary, daemon hay quyền truy cập ngoài môi trường.

## 12. Áp dụng trong môi trường DevOps nhiều máy

Giả sử một nhóm vận hành dùng chung một dự án Ansible để cấu hình Linux servers, truy xuất bí mật từ Vault và quản trị Kubernetes:

1. Nhóm khai báo `ansible.posix`, `community.hashi_vault` và `kubernetes.core` trong file Galaxy requirements.
2. Nhóm đưa các SDK Python cần cho lookup Vault và task Kubernetes chạy ở controller vào Python requirements của EE.
3. Nhóm đưa công cụ OS dành cho controller vào `bindep.txt` và build EE có phiên bản được quản lý.
4. Với các máy cần firewalld, playbook cài service và Python bindings tương thích trên **từng managed node**, rồi mới chạy module firewalld.
5. Pipeline chạy linter/syntax check, kiểm tra môi trường thử và `--check --diff` ở nơi phù hợp trước khi áp dụng thật. Credentials được quản lý bằng Vault/cơ chế bí mật, không đóng gói cứng trong image hoặc file requirements.

Khi một máy fail, người vận hành có thể phân biệt đó là lỗi **nội dung Ansible**, **môi trường Python** hay **hệ điều hành**, từ đó sửa đúng nguồn cấu hình và tái sử dụng kết quả ở mọi host. Đây là một phần quan trọng để cấu hình hạ tầng nhất quán, thay vì khắc phục thủ công từng máy.

## 13. Bài tập thực hành

1. **Phân loại:** Với `ansible.posix`, `hvac`, `python3-firewall`, `firewalld`, `kubernetes.core`, `kubernetes` và `git`, hãy ghi chúng thuộc lớp collection, Python hay OS package và cần đặt ở máy nào trong một playbook cụ thể.
2. **Thiếu collection:** Trong một EE mới, giả lập tình huống có Python package `kubernetes` nhưng chưa có `kubernetes.core`; dự đoán lỗi khi Ansible đọc `kubernetes.core.k8s_info`.
3. **Sai Python environment:** Máy đích có `requests` trong virtual environment nhưng Ansible sử dụng `/usr/bin/python3`. Hãy đề xuất hai phương án sửa và giải thích rủi ro khi thay đổi interpreter.
4. **Tạo cấu hình EE:** Viết `requirements.yml`, `requirements.txt`, `bindep.txt` và `execution-environment.yml` cho dự án chạy lookup Vault và Kubernetes task ở controller. Giải thích vì sao các file này chưa xử lý package cần trên managed node.
5. **Điều tra lỗi:** Một playbook gọi `ansible.posix.firewalld` được Ansible tìm thấy nhưng báo thiếu Python bindings trên một số host. Hãy liệt kê cách xác định OS, interpreter, gói và dịch vụ để sửa lỗi theo hướng có thể lặp lại.

## 14. Câu hỏi tự kiểm tra

**Hỏi:** `ansible-galaxy collection install kubernetes.core` có thay thế `python -m pip install kubernetes` không?

**Đáp:** Không. Lệnh đầu cài nội dung Ansible, lệnh sau cài Python SDK. SDK cần có ở Python môi trường **thực sự thực thi** module tương ứng.

**Hỏi:** `requirements.txt` trong EE có cài Python package lên máy được quản lý không?

**Đáp:** Không. Nó cung cấp thư viện cho môi trường điều khiển được build. Muốn cài ở máy đích, phải quản lý ở máy đích hoặc có quy trình chuẩn bị host riêng.

**Hỏi:** Tại sao đã cài đúng Python package mà module vẫn báo thiếu?

**Đáp:** Vì package có thể nằm ở môi trường Python khác, trên máy khác, hoặc phiên bản không tương thích với module. Hãy xác định chính xác nơi thực thi và đường dẫn interpreter.

**Hỏi:** Gói `firewalld` khác `ansible.posix.firewalld` ở điểm nào?

**Đáp:** `firewalld` là dịch vụ/gói OS quản lý tường lửa; `ansible.posix.firewalld` là module Ansible trong collection giúp gửi yêu cầu cấu hình đến dịch vụ đó. Hai thành phần phục vụ các lớp khác nhau và thường phải cùng hiện diện ở đúng nơi.

**Ghi nhớ:** Với mỗi task Ansible, hãy hỏi theo thứ tự **«Module/plugin thuộc collection nào?»**, **«Code của nó chạy ở đâu và cần thư viện Python nào?»**, **«Máy đó cần binary, package hoặc dịch vụ hệ thống nào?»**. Trả lời đủ ba câu hỏi và ghi thành cấu hình có thể lặp lại sẽ giúp tự động hóa Ansible ổn định trên nhiều môi trường.
