# Chuẩn hóa bootstrap, cập nhật định kỳ và bàn giao quyền sở hữu bằng Ansible

## 1. Vì sao quản lý môi trường cần một quy trình xuyên suốt?

Một máy chủ mới được cấp phát chưa chắc đã sẵn sàng để nhận cấu hình ứng dụng. Máy có thể thiếu Python, chưa có tài khoản vận hành, cấu hình SSH khác chuẩn, chưa đồng bộ các gói hệ điều hành hoặc chưa có người chịu trách nhiệm khi xảy ra sự cố. Sau khi đưa vào sử dụng, môi trường tiếp tục cần cập nhật bản vá, kiểm tra trạng thái, thay đổi cấu hình và chuyển giao cho nhóm vận hành tiếp theo.

Trong quản lý cấu hình hạ tầng bằng **Ansible**, ba hoạt động này tạo thành một chu trình:

1. **Bootstrap:** đưa máy mới từ trạng thái ban đầu về một cấu hình nền được định nghĩa, có thể lặp lại.
2. **Cập nhật định kỳ:** áp dụng thay đổi, bản vá và kiểm tra sau thay đổi trên nhiều máy theo đợt có kiểm soát.
3. **Bàn giao quyền sở hữu:** xác định rõ nhóm chịu trách nhiệm, tài khoản/quyền truy cập, nguồn cấu hình, quy trình vận hành, thông tin kiểm chứng và điểm liên hệ khi có sự cố.

Một playbook chạy thành công chưa đủ để kết luận môi trường đã sẵn sàng vận hành. Người tiếp nhận còn cần biết **máy nào được quản lý**, **phiên bản cấu hình nào đang áp dụng**, **ai duyệt thay đổi**, **làm sao phát hiện lỗi**, **cách quay lại trạng thái an toàn** và **ai có quyền sử dụng các bí mật**.

Sau bài này, bạn có thể xây dựng cấu trúc inventory/playbook/role để chuẩn hóa máy Linux, tổ chức quy trình patch theo nhóm máy, phân biệt kiểm tra dự kiến với chạy thật, và lập hồ sơ bàn giao có thể kiểm chứng. Ví dụ sử dụng Ubuntu/Debian; với RHEL, Windows, thiết bị mạng hoặc nền tảng khác, cần điều chỉnh module và chính sách bootstrap tương ứng.

## 2. Tư duy trạng thái mong muốn và vòng đời một môi trường

Ansible chủ yếu mô tả **trạng thái mong muốn** bằng module như `package`, `apt`, `user`, `file`, `template`, `service` và so sánh với trạng thái thực tế. Một task đúng chuẩn thường có tính **idempotent**: chạy lại với cùng đầu vào không tạo thay đổi không cần thiết.

Ví dụ, `ansible.builtin.user` với `state: present` chỉ tạo tài khoản nếu tài khoản đó chưa tồn tại; `ansible.builtin.apt` với `state: present` không cài lại cùng gói ở mỗi lần chạy.

```mermaid
flowchart TD
    A["Máy mới được cấp phát"] --> B["Kiểm tra kết nối, quyền và Python"]
    B --> C["Bootstrap: tài khoản, gói nền, cấu hình chuẩn"]
    C --> D["Kiểm chứng và ghi nhận trạng thái"]
    D --> E["Vận hành thường ngày"]
    E --> F["Đánh giá bản vá và phê duyệt"]
    F --> G["Canary → triển khai từng đợt"]
    G --> H["Health check và đối chiếu kết quả"]
    H --> E
    E --> I["Chuyển giao chủ sở hữu"]
    I --> J["Kiểm tra quyền truy cập và hồ sơ bàn giao"]
    J --> E
```

Ba khái niệm nên được ghi thành chính sách riêng:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Baseline** | Mỗi máy thuộc lớp này phải có những gì? | Python 3, đồng bộ thời gian, package chuẩn, quyền truy cập theo vai trò. |
| **Change policy** | Thay đổi được phép diễn ra khi nào và theo đợt nào? | Kiểm thử staging, duyệt cửa sổ bảo trì, canary một host rồi mở rộng. |
| **Ownership** | Ai chịu trách nhiệm và ai được phép làm gì? | Nhóm nền tảng quản lý OS; nhóm ứng dụng kiểm tra chức năng; trực vận hành xử lý cảnh báo. |

Hãy dùng Git làm nguồn phiên bản cho playbook/role và dữ liệu cấu hình **không nhạy cảm**. Mật khẩu, token và private key cần được bảo vệ bằng Ansible Vault hoặc hệ thống quản lý bí mật được phép. Trạng thái thực tế của máy vẫn phải được kiểm tra; Git chỉ nói lên trạng thái **dự kiến**, không tự bảo đảm mọi host đã áp dụng.

## 3. Thiết kế cấu trúc quản lý nhiều môi trường

Một cấu trúc dễ kiểm soát gồm inventory tách theo môi trường, playbook theo mục đích và role theo trách nhiệm:

```text
ansible-operations/
├── ansible.cfg
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           ├── all.yml
│           └── vault.yml            # Tùy chọn, mã hóa bằng Ansible Vault
├── playbooks/
│   ├── 00_bootstrap.yml
│   ├── 10_baseline.yml
│   ├── 20_patch.yml
│   └── 30_handover_audit.yml
└── roles/
    └── os_baseline/
        ├── defaults/main.yml
        └── tasks/main.yml
```

Tách staging và production giúp người vận hành chỉ rõ mục tiêu khi gọi `-i`. Không suy đoán môi trường dựa trên tên host hoặc thư mục hiện hành của terminal.

Ví dụ `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    managed_nodes:
      hosts:
        app-stg-01:
          ansible_host: 192.0.2.11
        app-stg-02:
          ansible_host: 192.0.2.12
```

Các địa chỉ `192.0.2.0/24` là dải dành cho tài liệu, phải thay bằng IP thật trong lab. Ví dụ `inventories/staging/group_vars/all.yml`:

```yaml
---
ansible_user: bootstrap_admin
ansible_python_interpreter: /usr/bin/python3

environment_name: staging
managed_owner_team: platform
managed_runbook_ref: "runbooks/staging-linux"
managed_service_account: svc_example
managed_service_group: svc_example

baseline_packages:
  - ca-certificates
  - curl
  - git

approved_patch_packages:
  - ca-certificates
  - curl
```

Tài khoản `bootstrap_admin` giả định đã được cấp bằng cơ chế provisioning và có khả năng SSH/sudo. Không dùng ví dụ này để mặc định cho mọi host tài khoản quản trị hoặc một password giống nhau. Có thể cung cấp user qua inventory, cấu hình kết nối hoặc tham số lúc chạy; ưu tiên xác thực bằng khóa và quản lý quyền truy cập tập trung.

Để bảo đảm `roles/os_baseline` được tìm thấy khi playbook ở `playbooks/`, có thể đặt đường dẫn role trong `ansible.cfg` tại thư mục gốc dự án:

```ini
[defaults]
roles_path = ./roles
```

Lệnh chạy trong bài giả định terminal ở `ansible-operations/`, Ansible dùng cấu hình dự án này và người dùng đã có khóa/ủy quyền SSH phù hợp. Đừng commit mật khẩu kết nối hoặc biến `ansible_become_password` dạng văn bản thuần vào inventory.

## 4. Bootstrap theo hai giai đoạn: trước và sau khi có Python

### 4.1. Kiểm tra những điều kiện có sẵn

Để Ansible quản lý một máy qua SSH, controller phải có đường truyền phù hợp, một tài khoản xác thực và quyền thực hiện các thay đổi được phép. Hầu hết module Ansible chạy trên Linux cần Python ở host đích. Tuy nhiên một máy Ubuntu/Debian tối giản có thể chưa có Python 3, nên task dùng `apt`, `user` hay `setup` có thể chưa chạy được.

Quy trình hợp lý:

- Xác nhận IP, nhóm inventory, SSH host key, tài khoản khởi tạo và quyền `become` theo thủ tục cấp phát.
- Với máy chưa có Python, dùng `ansible.builtin.raw` để cài Python theo lệnh hệ điều hành. `raw` không cần Python trên host đích.
- Sau khi Python có sẵn, thu thập fact và thực hiện cấu hình chuẩn bằng module thay vì tiếp tục dùng shell tùy ý.

Trước tiên quan sát inventory:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/00_bootstrap.yml --list-hosts
```

### 4.2. Playbook khởi tạo Python trên Ubuntu/Debian

`playbooks/00_bootstrap.yml`:

```yaml
---
- name: Giai đoạn 1 - Bảo đảm có Python 3 trên host Ubuntu/Debian
  hosts: managed_nodes
  gather_facts: false
  become: true
  serial: 1

  tasks:
    - name: Cài Python khi máy tối giản chưa có
      ansible.builtin.raw: |
        if ! command -v python3 >/dev/null 2>&1; then
          apt-get update -qq &&
          DEBIAN_FRONTEND=noninteractive apt-get install -y python3 &&
          echo ANSIBLE_BOOTSTRAP_PYTHON_INSTALLED
        fi
      register: bootstrap_python
      changed_when: "'ANSIBLE_BOOTSTRAP_PYTHON_INSTALLED' in bootstrap_python.stdout"
      when: not ansible_check_mode

- name: Giai đoạn 2 - Xác nhận module Python hoạt động
  hosts: managed_nodes
  gather_facts: true
  become: true
  serial: 1

  tasks:
    - name: Kiểm tra hệ điều hành được hỗ trợ
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "Bài lab chỉ định bootstrap cho Debian/Ubuntu."

    - name: Xác nhận Ansible thực thi module trên host
      ansible.builtin.ping:
```

Ở lần chạy đầu, thực hiện playbook bootstrap **trên máy lab đã xác định rõ hệ điều hành**. Task `raw` giả định host dùng bộ quản lý gói `apt-get`, có shell POSIX và tài khoản đã đủ quyền `become`; không chạy nguyên lệnh này trên Windows, RHEL hoặc host không thuộc họ Debian. Task `raw` chỉ thông báo `changed` khi nó thực sự cài Python và in dấu hiệu xác định.

Khi chạy `--check`, task `raw` được bỏ qua theo điều kiện, nhưng play thứ hai vẫn cần Python để thu thập fact. Vì vậy **dry run không thể thay thế lần bootstrap ban đầu nếu Python chưa được cài**. Trước lần chạy đầu, xác nhận quyền và phạm vi máy; sau khi host có Python, các vòng cấu hình tiếp theo mới dùng `--check --diff` như thông lệ.

Một lệnh chạy thử một host:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/00_bootstrap.yml --limit app-stg-01
```

Sau khi canary thành công, mở rộng sang các máy còn lại. `serial: 1` thực thi play theo từng lô một host; cách này giúp giới hạn ảnh hưởng khi xác thực SSH, quyền và Python chưa được kiểm chứng.

## 5. Áp dụng baseline bằng role thay cho thao tác thủ công

Bootstrap Python là bước mở đường; trạng thái nền cần được mô tả bằng role để có thể tái sử dụng và kiểm tra tính nhất quán.

`roles/os_baseline/defaults/main.yml`:

```yaml
---
baseline_packages:
  - ca-certificates
  - curl

managed_service_group: svc_example
managed_service_account: svc_example
managed_app_dir: /srv/example
```

Các giá trị mặc định có thể ghi đè từ inventory của staging hoặc production, giảm việc sửa mã role theo môi trường.

`roles/os_baseline/tasks/main.yml`:

```yaml
---
- name: Cài các gói hệ điều hành chuẩn
  ansible.builtin.apt:
    name: "{{ baseline_packages }}"
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Bảo đảm nhóm tài khoản dịch vụ tồn tại
  ansible.builtin.group:
    name: "{{ managed_service_group }}"
    state: present

- name: Bảo đảm tài khoản dịch vụ tồn tại
  ansible.builtin.user:
    name: "{{ managed_service_account }}"
    group: "{{ managed_service_group }}"
    shell: /usr/sbin/nologin
    create_home: false
    state: present

- name: Tạo thư mục dữ liệu ứng dụng với chủ sở hữu xác định
  ansible.builtin.file:
    path: "{{ managed_app_dir }}"
    state: directory
    owner: "{{ managed_service_account }}"
    group: "{{ managed_service_group }}"
    mode: "0750"
```

`playbooks/10_baseline.yml`:

```yaml
---
- name: Đưa các máy Ubuntu/Debian về cấu hình nền
  hosts: managed_nodes
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Chỉ chạy role trên hệ điều hành đã kiểm chứng
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'

  roles:
    - os_baseline
```

Khác với cập nhật gói lên bản mới nhất, `state: present` chỉ bảo đảm gói tồn tại; nó không có nghĩa máy đã nhận mọi bản vá mới. Cách tách này giúp **baseline** và **patch định kỳ** có vòng đời phê duyệt khác nhau.

Các task tạo nhóm, tài khoản và thư mục minh họa **quyền sở hữu tài nguyên trong hệ điều hành**. Đây chỉ là một phần của việc bàn giao ownership; nhóm trực vận hành, người phê duyệt, quyền sử dụng secret và repository vẫn cần được định nghĩa tường minh.

Kiểm tra trước khi áp dụng baseline:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/10_baseline.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/10_baseline.yml --check --diff --limit app-stg-01
```

Trên host mới chưa có gói/tài khoản/thư mục, một số task trong check mode có thể giả lập thay đổi mà chưa tạo đủ điều kiện cho các task phụ thuộc phía sau. Kết quả check mode là **dự đoán theo mức hỗ trợ của module**, không phải xác nhận hệ thống chắc chắn chạy thành công.

## 6. Cập nhật định kỳ: chọn chính sách trước khi chọn module

Không phải hệ thống nào cũng được phép nâng tất cả gói một lúc. Trước khi thiết kế patch playbook, cần thống nhất phạm vi:

| Chính sách | Cách tiếp cận | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Danh sách gói đã duyệt | `apt` với `name: [...]` và `state: latest` | Có thể xuất hiện thay đổi phụ thuộc hoặc phiên bản khác dự kiến từ repository. |
| Nâng cấp toàn hệ điều hành | Tùy hệ: `apt upgrade`, `dist-upgrade` hay công cụ tương ứng | Tác động rộng đến kernel, service và dependency; cần quy trình kiểm thử/rollback rõ. |
| Cập nhật ảnh máy hoặc image bất biến | Xây dựng image mới, thay máy theo lô | Cần phối hợp hạ tầng cấp phát, lưu dữ liệu và chuyển lưu lượng. |
| Bản vá khẩn cấp | Đánh giá mức nghiêm trọng, tập máy bị ảnh hưởng, lịch triển khai rút gọn | Dù khẩn vẫn cần quan sát, người phê duyệt và kiểm chứng sau thay đổi. |

Ví dụ sau chọn **danh sách gói đã được duyệt**. Không đặt `state: latest` cho mọi package vào baseline mặc định: những thay đổi đó nên thuộc một lịch patch có kiểm soát.

Các điều kiện tiên quyết cho một đợt patch:

1. Inventory, nguồn repository và cửa sổ bảo trì được xác nhận.
2. Có bản sao lưu/snapshot hoặc phương án phục hồi phù hợp với loại máy; Ansible tự nó không cung cấp rollback nguyên tử cho việc nâng package.
3. Chủ dịch vụ phê duyệt thời điểm gián đoạn và cách health check.
4. Bản vá đã được thử trên staging hoặc một nhóm canary tương ứng.
5. Có người quan sát cảnh báo, đường liên hệ khi sự cố và quyền dừng rollout.

## 7. Playbook vá gói định kỳ theo từng đợt

`playbooks/20_patch.yml`:

```yaml
---
- name: Cập nhật các gói đã duyệt trên Ubuntu/Debian
  hosts: managed_nodes
  become: true
  gather_facts: true
  serial: 1
  any_errors_fatal: true

  pre_tasks:
    - name: Xác nhận hệ điều hành hỗ trợ apt
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "Dừng patch: host không thuộc Debian/Ubuntu."

    - name: Xác nhận có ít nhất một package được duyệt
      ansible.builtin.assert:
        that:
          - approved_patch_packages | default([]) | length > 0
        fail_msg: "Cần khai báo approved_patch_packages trong inventory."

  tasks:
    - name: Cập nhật package từ danh sách đã duyệt
      ansible.builtin.apt:
        name: "{{ approved_patch_packages }}"
        state: latest
        update_cache: true
        cache_valid_time: 3600
      register: package_update_result

    - name: Kiểm tra tín hiệu hệ thống yêu cầu reboot
      ansible.builtin.stat:
        path: /var/run/reboot-required
      register: reboot_marker

    - name: Khởi động lại host nếu hệ thống báo cần reboot
      ansible.builtin.reboot:
        reboot_timeout: 600
        test_command: whoami
      when:
        - reboot_marker.stat.exists
        - not ansible_check_mode

    - name: Kiểm tra host tiếp tục nhận lệnh Ansible
      ansible.builtin.ping:
      when: not ansible_check_mode

    - name: Health check ứng dụng nếu đã cấu hình URL nội bộ
      ansible.builtin.uri:
        url: "{{ maintenance_health_url }}"
        status_code: 200
        return_content: false
      register: maintenance_health
      retries: 5
      delay: 5
      until: maintenance_health.status == 200
      when:
        - maintenance_health_url is defined
        - not ansible_check_mode
```

**Giải thích các điểm kiểm soát:**

- `serial: 1` triển khai theo từng host: phù hợp với nhóm nhỏ hoặc canary khi có đủ dự phòng dịch vụ, dù đổi lại thời gian chạy dài hơn. Với hệ thống lớn có thể dùng lô nhỏ, ví dụ `serial: 10%`, nếu kiến trúc cho phép.
- `any_errors_fatal: true` yêu cầu Ansible dừng toàn bộ đợt thực thi khi phát hiện lỗi không được xử lý, hữu ích để tránh tiếp tục patch nhiều host sau khi canary gặp vấn đề. Nó không tự hoàn tác những host đã cập nhật.
- `apt.state: latest` chỉ cập nhật **gói trong danh sách**, không phải tất cả package. Tuy nhiên apt có thể cần xử lý các dependency liên quan; vẫn phải xem thay đổi thực tế.
- `/var/run/reboot-required` là dấu hiệu thường có trên Ubuntu/Debian để báo cần reboot; không phải quy tắc phổ quát cho mọi distro hoặc mọi loại cập nhật.
- `reboot` đợi kết nối trở lại và kiểm tra lệnh trên máy. Trong check mode, task reboot được bỏ qua theo điều kiện để tránh khởi động lại host.
- `ping` chỉ kiểm tra Ansible có thể thực thi module qua kết nối, **không** thay cho health check dịch vụ. URL `maintenance_health_url` là tham số tùy chọn: chỉ khai báo sau khi xác định endpoint thật của dịch vụ.

Danh sách `approved_patch_packages` được đọc từ `inventories/staging/group_vars/all.yml` hoặc `inventories/production/group_vars/all.yml` theo inventory của lần chạy. `default([])` trong bước `assert` giúp báo lỗi dễ hiểu khi chưa khai báo biến. Tránh đặt thêm `vars: approved_patch_packages: []` trong play vì biến ở cấp play có độ ưu tiên cao hơn `group_vars` và sẽ vô tình thay thế danh sách đã duyệt.

### Chạy theo thứ tự an toàn

Tại thư mục dự án:

```bash
# Xem chính xác host nằm trong inventory.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Kiểm tra cú pháp và các host đích.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --list-hosts

# Đánh giá thay đổi dự kiến trên một canary.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --check --diff --limit app-stg-01

# Sau khi được phép bảo trì: chạy canary rồi xác minh.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --limit app-stg-01

# Sau khi canary đạt yêu cầu, chạy phần host còn lại theo serial.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --limit app-stg-02
```

Trong môi trường nhiều host, có thể dùng một nhóm canary riêng trong inventory và chọn `--limit` thích hợp. Các lệnh minh họa hai host lab, không ngầm giả định môi trường production cũng chỉ có hai máy.

Đừng đánh giá patch chỉ qua `changed=0` hay `failed=0` trong recap. Cần kiểm tra phiên bản package, kết nối sau reboot, health check ứng dụng, cảnh báo, lưu lượng và các tác động sau thay đổi theo tiêu chí đã duyệt. Nếu có lỗi, dừng rollout để xử lý; Ansible không tự khôi phục mọi dependency hoặc dữ liệu liên quan.

## 8. Định kỳ không đồng nghĩa tự động cập nhật bất chấp điều kiện

Có thể dùng lịch trong AWX/Ansible Automation Platform, hệ thống CI/CD hoặc bộ lập lịch khác để thực hiện playbook. Nhưng lịch chạy chỉ giải quyết **khi nào bắt đầu**, không thay thế phê duyệt, thay đổi được phép, readiness hay điều kiện dừng.

Một lịch vận hành ví dụ:

| Thời điểm | Hoạt động | Đầu ra cần lưu |
| --- | --- | --- |
| Đầu chu kỳ | Kiểm tra thông báo bảo mật và gói cần cập nhật. | Danh sách host/gói bị ảnh hưởng và mức ưu tiên. |
| Trước cửa sổ bảo trì | Kiểm tra inventory, syntax, check mode, backup/khả năng phục hồi. | Bằng chứng kiểm tra, danh sách package và người duyệt. |
| Đầu cửa sổ | Chạy một canary hoặc nhóm nhỏ. | Recap, log đã loại secret, health check. |
| Sau khi canary đạt | Mở rộng rollout theo `serial` và giám sát. | Kết quả từng lô, cảnh báo và sự cố phát sinh. |
| Sau thay đổi | Đối chiếu cấu hình, cập nhật runbook, ghi nhận ngoại lệ. | Phiên bản đã chạy, trạng thái cuối và người chịu trách nhiệm. |

Không đặt secrets vào log pipeline, callback plugin tùy ý hay output `debug`. Nếu task sử dụng password/token trong tham số hoặc sinh file cấu hình bí mật, dùng `no_log: true` và quyền file phù hợp; các biện pháp này đi cùng Vault, không thay thế Vault.

Với hệ thống không cho phép reboot tự động, hãy tách bước `reboot` thành workflow phê duyệt riêng hoặc yêu cầu biến điều khiển được kiểm tra; không giữ nguyên logic reboot trong ví dụ khi chính sách tổ chức khác. Cần đánh giá phụ thuộc giữa các service trước khi chọn thứ tự host: database leader, load balancer, quorum và nhóm application có yêu cầu riêng.

## 9. Bàn giao quyền sở hữu: hai lớp trách nhiệm khác nhau

Trong chủ đề quản lý môi trường, **ownership** có hai lớp, không nên nhập làm một:

**Lớp kỹ thuật trên host.** Tài khoản, nhóm Unix, chủ sở hữu file/thư mục, quyền đọc/ghi, sudo và khả năng truy cập SSH. Ansible có thể kiểm soát nhiều thuộc tính bằng module `user`, `group`, `file`, `copy`, `template` và các collection chuyên dụng.

**Lớp trách nhiệm vận hành.** Nhóm/đơn vị chịu trách nhiệm dịch vụ, người on-call, quyền phê duyệt thay đổi, chủ sở hữu inventory và repository, quy trình cấp/thu hồi secrets, tài liệu vận hành và trách nhiệm khi hệ thống gián đoạn. Các yếu tố này cần được thỏa thuận và ghi nhận ngoài playbook, đồng thời có thể liên kết metadata trong inventory.

Ví dụ ma trận trách nhiệm (cần tùy chỉnh theo tổ chức):

| Hoạt động | Nhóm nền tảng | Nhóm ứng dụng | Nhóm bảo mật | Trực vận hành |
| --- | --- | --- | --- | --- |
| Quản lý inventory, kết nối, role baseline | Chịu trách nhiệm chính | Cung cấp nhu cầu | Tư vấn chính sách | Nhận thông báo thay đổi |
| Đánh giá bản vá OS và lập lịch | Triển khai kỹ thuật | Xác nhận tác động dịch vụ | Xác định yêu cầu vá | Phối hợp giám sát |
| Kiểm thử chức năng sau patch | Hỗ trợ hạ tầng | Chịu trách nhiệm chính | Tham gia nếu có yêu cầu | Kiểm tra cảnh báo |
| Phân quyền và quản lý secret | Quản lý quyền hạ tầng | Quản lý secret ứng dụng | Đặt yêu cầu kiểm soát | Dùng quyền được cấp theo ca |
| Bàn giao sự cố và runbook | Bàn giao nền tảng | Bàn giao ứng dụng | Xem xét rủi ro | Nhận trách nhiệm vận hành theo phân công |

Ma trận là ví dụ để thảo luận. Trong hệ thống thực, mỗi quyết định quan trọng nên có **một người/nhóm chịu trách nhiệm cuối cùng rõ ràng** cùng kênh liên lạc cập nhật. Thay người trực không tự thay đổi quyền truy cập; phải có quy trình cấp và thu hồi quyền tương ứng.

## 10. Gắn metadata ownership vào inventory và xác minh bằng Ansible

Có thể khai báo metadata không nhạy cảm trong inventory, ví dụ:

```yaml
# inventories/staging/group_vars/all.yml — trích đoạn
---
environment_name: staging
managed_owner_team: platform
managed_runbook_ref: "runbooks/staging-linux"
managed_service_account: svc_example
managed_service_group: svc_example
```

Những biến này giúp playbook xác minh dữ liệu bàn giao đã được ghi nhận. `playbooks/30_handover_audit.yml`:

```yaml
---
- name: Kiểm tra thông tin bàn giao tối thiểu trên từng máy
  hosts: managed_nodes
  gather_facts: false
  become: true

  tasks:
    - name: Bảo đảm đã khai báo metadata trách nhiệm
      ansible.builtin.assert:
        that:
          - managed_owner_team | default('') | length > 0
          - managed_runbook_ref | default('') | length > 0
          - managed_service_account | default('') | length > 0
        fail_msg: "Thiếu thông tin chủ sở hữu hoặc tài khoản dịch vụ."

    - name: Kiểm tra tài khoản dịch vụ đã tồn tại
      ansible.builtin.getent:
        database: passwd
        key: "{{ managed_service_account }}"
        fail_key: true

    - name: Kiểm tra quyền sở hữu thư mục ứng dụng
      ansible.builtin.stat:
        path: /srv/example
      register: app_dir

    - name: Xác nhận thư mục ứng dụng do đúng user và group sở hữu
      ansible.builtin.assert:
        that:
          - app_dir.stat.exists
          - app_dir.stat.isdir
          - app_dir.stat.pw_name == managed_service_account
          - app_dir.stat.gr_name == managed_service_group
        fail_msg: "Cần kiểm tra owner/group thực tế của /srv/example."

    - name: Hiển thị metadata không nhạy cảm để đối chiếu
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          owner={{ managed_owner_team }},
          runbook={{ managed_runbook_ref }}
```

Playbook audit này thực sự kiểm tra metadata, tồn tại tài khoản và chủ sở hữu thư mục, nhưng **không chứng minh** on-call đã nhận bàn giao hoặc quyền Git/secret manager đã được cập nhật. Những mục đó cần xác nhận từ hệ thống quản lý quyền, biên bản bàn giao và người tiếp nhận.

Nếu dùng `ansible.builtin.getent`, hãy chắc chắn hệ điều hành đích hỗ trợ lệnh `getent` và cơ chế tra cứu tài khoản tương ứng. Có thể điều chỉnh cách kiểm tra cho môi trường không dùng NSS/Linux chuẩn.

## 11. Bảng kiểm bàn giao trước khi đổi đội chịu trách nhiệm

Một gói bàn giao đủ dùng trong vận hành thường có:

| Nhóm thông tin | Bằng chứng/đầu ra | Người xác nhận |
| --- | --- | --- |
| Phạm vi tài sản | Inventory host, môi trường, vai trò ứng dụng, owner từng máy. | Nhóm hạ tầng và người nhận bàn giao. |
| Nguồn cấu hình | Repository, branch/tag hoặc commit đã áp dụng, phiên bản role/collection, cách chạy. | Người quản lý Ansible. |
| Quyền và khóa | Danh sách quyền cần cấp/thu hồi, quyền repo, SSH, sudo, nguồn Vault/secret manager. | Chủ sở hữu quyền truy cập và người nhận. |
| Trạng thái hệ thống | Kết quả baseline/patch, package quan trọng, cấu hình dịch vụ, kiểm tra kết nối. | Kỹ sư thực hiện và chủ dịch vụ. |
| Bảo trì | Lịch vá, cửa sổ thay đổi, quy tắc canary, danh sách host phải tránh reboot đồng thời. | Nhóm vận hành và chủ dịch vụ. |
| Giám sát, sự cố | Dashboard, cảnh báo, runbook, on-call, cách mở sự cố, escalation. | Trực vận hành. |
| Phục hồi | Backup/snapshot, điều kiện khôi phục, bước kiểm thử restore, người phê duyệt rollback. | Chủ hạ tầng và chủ ứng dụng. |
| Ngoại lệ và nợ kỹ thuật | Host chưa đạt chuẩn, package bị pin, quyền tạm thời, cảnh báo chưa xử lý. | Người giao và người nhận. |

**Bàn giao được coi là hoàn tất khi người tiếp nhận thực hiện được các thao tác kiểm chứng**, không chỉ khi file hướng dẫn đã được gửi. Một buổi diễn tập ngắn có thể gồm: liệt kê host bằng `ansible-inventory`, chạy một `--syntax-check`, xem kế hoạch `--check --diff`, tìm log gần nhất và xác định nơi yêu cầu quyền/khôi phục.

Phải thu hồi quyền của người/nhóm cũ theo chính sách tổ chức. Nếu một bí mật từng được chia sẻ cho người không còn được phép sử dụng, cân nhắc **xoay bí mật thực** và khóa Vault/secret manager phù hợp; chỉ xóa người khỏi repository chưa chắc vô hiệu hóa secret họ đã biết.

## 12. Kiểm soát drift và tính nhất quán nhiều máy

Drift xảy ra khi trạng thái host khác trạng thái được khai báo. Ví dụ một kỹ sư sửa `/etc/...` trực tiếp trên production nhưng không cập nhật role; các lần chạy Ansible sau có thể ghi đè sửa đổi đó. Ngược lại, một host bị bỏ qua nhiều chu kỳ patch có thể lệch phiên bản so với nhóm.

Các cơ chế giảm drift:

1. Tập trung source of truth cho inventory, role và biến không nhạy cảm vào repository có review.
2. Xem chênh lệch bằng `ansible-playbook --check --diff` theo lịch; bảo vệ output nếu có thông tin nhạy cảm.
3. Sử dụng các task idempotent và handler cho thao tác restart/reload cần thiết.
4. Chạy kiểm tra thực tế trên host: phiên bản package, trạng thái service, cấu hình, owner file, endpoint ứng dụng.
5. Ghi lại ngoại lệ có thời hạn và người chịu trách nhiệm; không âm thầm tắt toàn bộ kiểm tra chỉ vì một host cũ.
6. Khi xử lý sự cố bằng thay đổi thủ công, đồng bộ thay đổi hợp lệ trở lại playbook/role hoặc hoàn nguyên rõ ràng.

**Không nên** sử dụng `--check` như bằng chứng tuyệt đối rằng máy đã đúng trạng thái. Một số module không mô phỏng đầy đủ, các lệnh shell có thể thay đổi hành vi, và health check ở runtime là phép đo khác. Kết hợp nhiều tín hiệu giúp quyết định rollout an toàn hơn.

## 13. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Bootstrap báo thiếu Python trước khi cài được | `gather_facts: true` hoặc module Python chạy trước task `raw`. | Bắt đầu bằng play `gather_facts: false`, cài Python bằng `raw`, rồi mới thu thập fact. |
| `raw` chạy trên nhầm distro | Playbook giả định `apt-get` nhưng host dùng hệ khác. | Phân nhóm inventory từ provisioning và dùng bootstrap riêng theo hệ điều hành; không chạy rộng khi chưa xác minh. |
| SSH/sudo lỗi hàng loạt | Sai tài khoản, khóa, host key, quyền `become`. | Kiểm tra SSH và quyền trên canary, giới hạn `--limit`, xử lý chính sách cấp quyền trước. |
| Role không tìm được | `roles_path` sai hoặc cấu trúc project không khớp. | Kiểm tra `ansible.cfg`, vị trí role và chạy `--syntax-check`. |
| Baseline thay đổi package ngoài dự kiến | Dùng `state: latest` không kiểm soát hoặc inventory không đúng. | Tách baseline khỏi patch; chọn danh sách gói và inventory cụ thể. |
| Patch không lấy danh sách từ inventory | Trùng tên biến trong `vars` của play ghi đè `group_vars`. | Bỏ biến mặc định ở play, dùng `default([])` chỉ trong phép kiểm tra khi cần. |
| Host reboot nhưng ứng dụng chưa phục hồi | `reboot` xác nhận kết nối, không kiểm tra nghiệp vụ. | Thêm health check phù hợp, quan sát log/monitoring và có tiêu chí rollback. |
| Chạy `--check` báo thành công nhưng chạy thật lỗi | Module hỗ trợ dry-run khác nhau; dependency chỉ xuất hiện khi thay đổi thật. | Thử ở staging, chạy canary, kiểm tra kết quả và lỗi thực tế. |
| Nhóm mới không vận hành được dù user Unix đúng | Thiếu quyền repo/Vault, runbook hoặc trách nhiệm on-call. | Bàn giao cả access, metadata, lịch sử thay đổi, dashboard và người chịu trách nhiệm. |
| Thông tin inventory cập nhật nhưng host vẫn drift | Playbook chưa chạy hoặc task bị skip/tag/limit. | Đối chiếu log lần chạy, scope host, kết quả `changed`/health check và trạng thái host. |

## 14. Bài thực hành có thể làm theo

### Bài A — Thiết kế inventory và bootstrap

Tạo một máy Ubuntu VM thử nghiệm đã có tài khoản SSH/sudo được cấp hợp lệ. Xây dựng `inventory` chỉ gồm VM này, chạy `ansible-inventory --graph` và `00_bootstrap.yml`. Quan sát khác biệt giữa lần chạy đầu và lần chạy lại. Giải thích tại sao phải dùng `gather_facts: false` trước khi có Python và vì sao không nên bắt đầu bằng `--check` trên host chưa cài Python.

### Bài B — Tạo baseline có thể chạy lại

Tạo role `os_baseline` theo phần 5. Chạy `10_baseline.yml` hai lần trên VM lab, ghi lại những task `changed` ở mỗi lần. Sửa `managed_app_dir` trong inventory thành một thư mục lab khác, chạy `--check --diff` rồi giải thích thay đổi dự kiến.

### Bài C — Thử quy trình patch từng lô

Chỉ chạy playbook `20_patch.yml` trên máy lab, lựa chọn package ít rủi ro trong `approved_patch_packages` của inventory và có thể kiểm tra phiên bản trước/sau. Thử `--syntax-check`, `--check --diff`, canary và kiểm chứng sau cập nhật. Mô tả việc gì phải xảy ra nếu health check thất bại. Không cần cố tạo lỗi thật trên máy production.

### Bài D — Đóng gói hồ sơ bàn giao

Chạy `30_handover_audit.yml` sau khi baseline hoàn tất. Viết một trang runbook minh họa gồm chủ sở hữu dịch vụ, inventory, nguồn role, lịch patch, health check, nơi lưu secrets (chỉ nêu tên hệ thống, không ghi giá trị) và phương án phục hồi. Đóng vai người nhận bàn giao: liệu bạn có thể tự xác định host cần kiểm tra và liên hệ khi lỗi mà không hỏi người viết role?

### Câu hỏi tự đánh giá

1. Khi nào cần `raw` và vì sao không nên dùng `raw` cho mọi task quản lý cấu hình?
2. Sự khác biệt giữa `state: present` trong baseline và `state: latest` trong đợt patch là gì?
3. `serial: 1` và `any_errors_fatal: true` giải quyết những rủi ro nào, và chúng **không** thay thế điều gì?
4. Vì sao `--syntax-check`, `--check --diff`, `ansible.builtin.ping` và health check ứng dụng là bốn phép kiểm tra khác nhau?
5. Quyền sở hữu thư mục trong Unix có đồng nghĩa với ownership của một dịch vụ không? Cần thêm bằng chứng nào khi chuyển giao?
6. Nếu một bí mật từng bị lộ cho nhóm cũ, tại sao xóa quyền truy cập Git chưa chắc đủ?

## 15. Tài liệu tham khảo

- [Ansible — How to build your inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html): nhóm host, biến theo môi trường và phạm vi chạy.
- [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html): cấu trúc role và tái sử dụng baseline.
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html): đánh giá thay đổi trước khi thực thi.
- [Ansible — `ansible.builtin.raw`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/raw_module.html): thực thi lệnh trước khi host có Python.
- [Ansible — `ansible.builtin.apt`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/apt_module.html): cài và cập nhật package Debian/Ubuntu.
- [Ansible — `ansible.builtin.reboot`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/reboot_module.html): reboot có kiểm tra kết nối sau khởi động.
- [Ansible — Managing Vault content](https://docs.ansible.com/ansible/latest/vault_guide/vault.html): bảo vệ dữ liệu bí mật trong cấu hình.

**Ghi nhớ:** Một môi trường được quản lý tốt phải có điểm bắt đầu có thể tái lập, chu kỳ cập nhật có kiểm soát và nhóm chịu trách nhiệm rõ ràng. Ansible cung cấp công cụ để mô tả và áp dụng trạng thái mong muốn; việc phê duyệt thay đổi, đánh giá sức khỏe dịch vụ và bàn giao quyền vận hành cần được thiết kế thành quy trình có bằng chứng, không chỉ một lần chạy playbook thành công.
