# Giảm vòng lặp gọi module bằng tham số danh sách khi module hỗ trợ

Khi Ansible cấu hình nhiều máy, một playbook có thể chạy hàng trăm hoặc hàng nghìn task. Không ít role dùng `loop` để cài từng package, dù module quản lý gói đã cho phép nhận **một danh sách tên package trong một lần gọi**. Về mặt trạng thái cuối cùng, hai cách có thể tương đương; về mặt hiệu năng, cách dùng danh sách thường giảm số lần Ansible chuẩn bị, truyền, gọi module và số lần trình quản lý gói phải xử lý một yêu cầu riêng lẻ.

Bài học thuộc chương **Hiệu năng** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nó tiếp nối kỹ năng viết playbook, module, biến Jinja2, roles, collections, inventory và triển khai nhiều host nhất quán. Mục tiêu không phải bỏ mọi vòng lặp mà là **nhận diện những thao tác có cùng ý định và cùng tham số để gộp vào một lần gọi module có hỗ trợ danh sách**, đồng thời giữ nguyên hành vi và khả năng kiểm soát lỗi.

Sau bài này, bạn có thể:

- Phân biệt số lần gọi module khi dùng `loop` so với khi truyền một danh sách vào tham số module.
- Tối ưu các tác vụ phù hợp như `ansible.builtin.apt`, `ansible.builtin.dnf`, `ansible.builtin.package` và `ansible.builtin.pip`.
- Xác định khi nào **không thể hoặc không nên gộp**: module chỉ nhận một đối tượng, điều kiện theo item, trạng thái khác nhau, cần kết quả/rollback từng phần tử.
- Hiểu sự khác nhau của `register`, `changed`, lỗi, handler và idempotency sau khi gộp.
- Đo hiệu năng có kiểm soát thay vì khẳng định “ít task hơn luôn nhanh hơn”.
- Thiết kế role dùng biến danh sách, kiểm tra đầu vào và kiểm thử kết quả trước khi áp dụng lên nhiều máy.

## 1. Vì sao một vòng lặp có thể tạo ra nhiều lần gọi module?

Với Ansible, `loop` lặp lại task cho từng phần tử. Ví dụ ba package `curl`, `jq`, `ca-certificates` được xử lý qua ba lần thực thi module trên **mỗi host**:

```yaml
---
- name: Cài công cụ cơ bản bằng vòng lặp
  hosts: debian_lab
  become: true
  gather_facts: false
  vars:
    baseline_packages:
      - curl
      - jq
      - ca-certificates

  tasks:
    - name: Cài từng package
      ansible.builtin.apt:
        name: "{{ item }}"
        state: present
      loop: "{{ baseline_packages }}"
```

Về mặt logic, Ansible xử lý tương tự:

```text
Host deb01:
  gọi apt module với name=curl
  gọi apt module với name=jq
  gọi apt module với name=ca-certificates

Host deb02:
  gọi apt module với name=curl
  gọi apt module với name=jq
  gọi apt module với name=ca-certificates
```

Lặp qua danh sách là hoàn toàn hợp lệ; nó còn cung cấp thông tin rõ ràng về kết quả từng item. Nhưng nếu cả ba package đều cần **cùng `state: present`, cùng package manager, cùng chính sách cache và cùng điều kiện**, `apt` hỗ trợ nhận cả ba tên trong `name` một lần:

```yaml
---
- name: Cài công cụ cơ bản bằng một danh sách
  hosts: debian_lab
  become: true
  gather_facts: false
  vars:
    baseline_packages:
      - curl
      - jq
      - ca-certificates

  tasks:
    - name: Cài các package trong cùng một lần gọi apt
      ansible.builtin.apt:
        name: "{{ baseline_packages }}"
        state: present
```

**Khác biệt cốt lõi:** ví dụ đầu Ansible gọi `apt` ba lần cho một host; ví dụ sau Ansible gọi `apt` **một lần** cho một host với tham số `name` là danh sách ba phần tử. Bộ quản lý gói có thể xử lý những package này trong một yêu cầu/transaction phù hợp, nhưng chi tiết bên trong vẫn phụ thuộc phiên bản module và hệ điều hành.

```mermaid
flowchart LR
    subgraph LOOP["Cách 1: loop"]
      L["Danh sách 3 tên"] --> L1["apt(curl)"]
      L --> L2["apt(jq)"]
      L --> L3["apt(ca-certificates)"]
    end
    subgraph LIST["Cách 2: tham số danh sách"]
      A["Danh sách 3 tên"] --> B["apt([curl, jq, ca-certificates])"]
    end
```

### Số lần gọi không đồng nghĩa số lần mở kết nối SSH

Ansible có thể tái sử dụng kết nối SSH (ControlPersist, pipelining hoặc connection plugin) và chạy nhiều host song song. Vì vậy không nên nói rằng 30 item nhất thiết tạo ra 30 phiên SSH mới. Điều giảm được trước hết là **số lần thực thi task/module và yêu cầu quản lý gói**, vốn có thể gây chi phí khởi tạo, truyền tham số, kiểm tra trạng thái và xử lý dependency.

Mức tăng tốc thực tế tùy vào package cache, tài nguyên controller, tốc độ host, kho package, kết nối và số host đang chạy đồng thời.

## 2. Mô hình chi phí: nhiều host nhân với nhiều item

Giả sử:

- \(H\) là số host nhận task.
- \(P\) là số package cần quản lý trên mỗi host.
- Không có điều kiện bỏ qua item, retry hoặc thay đổi phạm vi khác.

Số lần **gọi module dự kiến** khi dùng loop khoảng \(H \times P\); khi dùng một tham số danh sách khoảng \(H\).

| Số host | Số package/host | `apt` qua `loop` | `apt` nhận danh sách |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 3 lần | 1 lần |
| 10 | 10 | 100 lần | 10 lần |
| 40 | 30 | 1.200 lần | 40 lần |
| 100 | 20 | 2.000 lần | 100 lần |

Đây là **mô hình số lần gọi ở cấp Ansible**, không phải kết quả benchmark và không phải dự đoán thời gian tuyến tính. Package manager có thể mất thời gian giải phụ thuộc hoặc tải gói; một giao dịch có nhiều package cũng có thể dài hơn một giao dịch nhỏ.

Nếu viết một ước lượng đơn giản:

\[
T_{\text{loop}} \approx P \times t_{\text{module}} + \sum_{i=1}^{P} t_{\text{package},i}
\]

\[
T_{\text{list}} \approx t_{\text{module}} + t_{\text{package-list}}
\]

thì việc giảm từ \(P\) lần gọi xuống một lần **chủ yếu loại bỏ chi phí gọi module lặp lại**. Không được suy diễn rằng thời gian sẽ luôn nhanh gấp \(P\) lần, vì \(t_{\text{package-list}}\) không nhất thiết bằng tổng các thời gian riêng lẻ và có nhiều yếu tố chạy song song hoặc được cache.

## 3. Bước đầu tiên: xem module có thực sự hỗ trợ danh sách không

Không phải mọi tham số tên `name` của Ansible đều nhận danh sách. Hãy kiểm tra tài liệu của **module và phiên bản collection đang sử dụng**, thay vì đoán từ tên tham số.

Ví dụ tra cứu ngay trên controller đã cài Ansible:

```bash
ansible-doc ansible.builtin.apt
ansible-doc ansible.builtin.package
ansible-doc ansible.builtin.dnf
ansible-doc ansible.builtin.pip

# Chỉ xem mô tả tham số (khi phiên bản ansible-doc hỗ trợ -s)
ansible-doc -s ansible.builtin.apt
```

Cần xem rõ:

1. Tham số nào nhận `list` hoặc `str/list`?
2. Mỗi phần tử có cùng ý nghĩa như một lời gọi đơn lẻ không?
3. Tất cả phần tử dùng được **cùng trạng thái** `present`/`absent`/`latest` không?
4. Module có xử lý phần tử như **một giao dịch hoặc một kết quả chung** không?
5. `check_mode`, `diff_mode`, báo lỗi và `register` có khác khi dùng danh sách không?
6. Có giới hạn cụ thể của distro/package manager hoặc phiên bản collection không?

### Bảng định hướng

| Module | Ví dụ tham số nhận danh sách | Khi nên áp dụng | Lưu ý |
| --- | --- | --- | --- |
| `ansible.builtin.apt` | `name: ['curl', 'jq']` | Cài/gỡ các gói apt với cùng `state` | Dùng cho hệ Debian/Ubuntu; kiểm tra cache, dependency và phiên bản |
| `ansible.builtin.dnf` | `name: ['curl', 'jq']` | Quản lý nhiều gói trên distro dùng DNF | Không trộn với gói `state: absent` trong cùng task |
| `ansible.builtin.package` | `name: ['curl', 'jq']` | Role muốn dùng abstraction chọn package manager | Không bảo đảm tên package giống nhau giữa distro |
| `ansible.builtin.pip` | `name: ['requests', 'PyYAML']` | Cài nhiều thư viện Python trong cùng môi trường | Cần kiểm soát venv, dependency và versions |
| `ansible.builtin.file` | `path` là một đường dẫn | **Không** thay loop tạo nhiều file bằng `path` danh sách | Không nhận nhiều path tùy ý chỉ vì `path` là tham số |
| `ansible.builtin.user` | `name` là một user | **Không** gộp nhiều user vào `name` danh sách | Mỗi user có shell/home/groups khác nhau |
| `ansible.builtin.service` | `name` là một service | **Không** mặc định gộp service khác nhau | Từng service có trạng thái và phụ thuộc riêng |

Ví dụ trong bảng chỉ là **định hướng**, không phải cam kết API của mọi phiên bản. Module bên ngoài `ansible.builtin` phải kiểm tra tài liệu collection tương ứng.

## 4. Tối ưu `apt`: giữ nguyên trạng thái và giảm công việc lặp

### 4.1. Mẫu trước tối ưu

```yaml
---
- name: Cài dependency cho web server theo từng gói
  hosts: debian_lab
  become: true
  gather_facts: false

  vars:
    web_packages:
      - ca-certificates
      - curl
      - jq
      - nginx

  tasks:
    - name: Đảm bảo từng gói đã được cài
      ansible.builtin.apt:
        name: "{{ item }}"
        state: present
        update_cache: true
      loop: "{{ web_packages }}"
```

`update_cache: true` nằm trong mỗi lần gọi module; tùy package cache và cách module hoạt động, nhiều lần gọi có thể làm lặp công việc kiểm tra/cập nhật metadata. Một vòng lặp còn tạo output cho từng item, dài hơn khi số package lớn.

### 4.2. Mẫu sau tối ưu

```yaml
---
- name: Cài dependency cho web server theo danh sách
  hosts: debian_lab
  become: true
  gather_facts: false

  vars:
    web_packages:
      - ca-certificates
      - curl
      - jq
      - nginx

  tasks:
    - name: Đảm bảo danh sách gói đã được cài
      ansible.builtin.apt:
        name: "{{ web_packages }}"
        state: present
        update_cache: true
        cache_valid_time: 3600
```

Trong ví dụ:

- **Một lần gọi `apt` trên mỗi host** xử lý cả danh sách.
- `state: present` là yêu cầu thống nhất cho mọi package.
- `update_cache: true` kết hợp `cache_valid_time: 3600` chỉ yêu cầu làm mới metadata khi cache đủ cũ theo chính sách của module, tránh cập nhật không cần thiết trong những lần chạy gần nhau.
- Giá trị `web_packages` vẫn là danh sách YAML; không cần tự `join` thành một chuỗi shell.

Không thay thế task bằng `shell: "apt-get install -y {{ web_packages | join(' ') }}"`: cách này đánh mất một phần tính khai báo trạng thái và mở thêm rủi ro xử lý input, reporting, check mode hoặc quoting. Hãy ưu tiên module có API phù hợp.

### 4.3. Những thay đổi về ngữ nghĩa cần lưu ý

Gộp package thành một lần gọi có thể làm package manager **giải phụ thuộc, lên kế hoạch thay đổi và xử lý xung đột như một tập**. Nếu một package không tồn tại hoặc có phiên bản xung đột, cả task có thể fail; với loop, những item trước có thể đã thay đổi trước khi item lỗi.

Đó là khác biệt quan trọng về **tính nguyên tử và trạng thái sau lỗi**. Không nên hứa rằng giao dịch gộp luôn rollback toàn bộ hoặc rằng loop luôn tạo cùng trạng thái cuối cùng trong mọi tình huống.

## 5. `package`, `dnf` và `pip`: cùng nguyên tắc, khác môi trường

### 5.1. Module `ansible.builtin.package`

`package` cung cấp giao diện chung và lựa chọn backend package manager thích hợp khi môi trường và module hỗ trợ:

```yaml
---
- name: Cài nhóm công cụ chung
  hosts: app
  become: true
  gather_facts: true

  vars:
    common_packages:
      - curl
      - git

  tasks:
    - name: Cài các package cần thiết
      ansible.builtin.package:
        name: "{{ common_packages }}"
        state: present
```

Lợi ích là một role dùng danh sách chung. Tuy nhiên, **tên package và hành vi repository khác nhau giữa các bản phân phối**. Ví dụ package `python3-venv` có thể phù hợp ở một số bản Debian/Ubuntu nhưng không tương ứng trực tiếp với tên gói trên Rocky Linux. Dùng `package` không tự xử lý ma trận tên package nếu dữ liệu không tương thích.

Nếu role hỗ trợ nhiều distro, nên tạo danh sách package tương ứng theo OS, kiểm tra distro được hỗ trợ, rồi gọi module **một lần cho mỗi nhóm cần trạng thái giống nhau**.

### 5.2. Module `ansible.builtin.dnf`

Trên hệ điều hành có DNF tương thích:

```yaml
- name: Cài nhóm công cụ hệ RedHat
  ansible.builtin.dnf:
    name:
      - curl
      - git
      - jq
    state: present
```

Tránh thay bằng:

```yaml
# Cách có nhiều lần gọi module hơn khi không cần kết quả theo item
- name: Cài từng công cụ bằng dnf
  ansible.builtin.dnf:
    name: "{{ item }}"
    state: present
  loop:
    - curl
    - git
    - jq
```

Cả hai hợp lệ nếu mọi điều kiện như nhau. Việc gộp một list giúp giảm số lần gọi module và cho trình quản lý gói xử lý một tập dependency. Tuy vậy, khi `state: latest`, các package có thể được nâng phiên bản theo trạng thái repository lúc chạy; đây là **quyết định vận hành**, không phải một cách tăng tốc vô hại. Dùng `present` hoặc version pin khi hợp đồng triển khai yêu cầu tính ổn định.

### 5.3. Module `ansible.builtin.pip`

`pip` hỗ trợ danh sách package trong tham số `name`, ví dụ:

```yaml
- name: Cài các thư viện Python trong virtual environment
  ansible.builtin.pip:
    name:
      - "requests==2.32.3"
      - "PyYAML==6.0.2"
    virtualenv: /opt/example-app/venv
    state: present
```

Ví dụ giả định host có Python, công cụ tạo virtual environment và quyền ghi đường dẫn tương ứng. Các version là **giá trị minh họa**, phải được kiểm tra tương thích với ứng dụng và phiên bản Python đang dùng. Không trộn thư viện hệ thống và thư viện ứng dụng nếu cần tách môi trường; trong production, có thể phù hợp hơn khi quản lý dependencies bằng `requirements.txt` đã khóa phiên bản và hash theo chính sách chuỗi cung ứng.

Danh sách giúp giảm lần gọi module, nhưng **không bảo đảm** tổng thời gian tải/cài gói nhanh hơn trong mọi trường hợp. Vẫn phải đo thời gian của pip resolver, mạng package index và trạng thái cache.

## 6. Khi nào phải giữ `loop`?

Điều kiện tiên quyết để gộp là module **hỗ trợ list** và các phần tử **có thể chia sẻ một hợp đồng thao tác**. Không nên gộp nếu điều đó làm mất điều kiện riêng hoặc khiến một thay đổi lan rộng hơn.

### 6.1. Module quản lý một đối tượng mỗi lần

Ví dụ tạo nhiều user với shell và group riêng:

```yaml
- name: Tạo tài khoản dịch vụ
  ansible.builtin.user:
    name: "{{ item.name }}"
    shell: "{{ item.shell }}"
    groups: "{{ item.groups }}"
    append: true
    state: present
  loop:
    - name: app_writer
      shell: /usr/sbin/nologin
      groups: app
    - name: report_reader
      shell: /usr/sbin/nologin
      groups: reports
```

`ansible.builtin.user` không có một tham số `name` danh sách tương đương để đặt thuộc tính riêng của nhiều account. Cố chuyển thành `name: "{{ users }}"` là **sai API**, không phải tối ưu.

Tương tự, `ansible.builtin.file` tạo từng đường dẫn:

```yaml
- name: Tạo các thư mục với quyền riêng
  ansible.builtin.file:
    path: "{{ item.path }}"
    state: directory
    mode: "{{ item.mode }}"
  loop:
    - path: /opt/example-app
      mode: "0755"
    - path: /var/lib/example-app/private
      mode: "0700"
```

Mỗi thư mục có một `mode` khác nhau. Đây là vòng lặp chính đáng; không thể chỉ đổi `path` thành danh sách.

### 6.2. Cùng module nhưng `state` khác nhau

Một số package cần cài, một số package cần gỡ:

```yaml
vars:
  packages_present:
    - curl
    - ca-certificates
  packages_absent:
    - telnet
    - rsh-client

tasks:
  - name: Cài các package được phê duyệt
    ansible.builtin.apt:
      name: "{{ packages_present }}"
      state: present

  - name: Gỡ các package bị cấm theo chính sách
    ansible.builtin.apt:
      name: "{{ packages_absent }}"
      state: absent
```

Ở đây ta gộp thành **hai task**, mỗi task nhận một danh sách có trạng thái thống nhất. Không trộn package cần cài và gỡ trong một `name` list với `state: present`: module không thể biết phần tử nào phải gỡ.

### 6.3. Khi điều kiện riêng theo item

```yaml
- name: Chỉ cài package được bật theo chính sách
  ansible.builtin.apt:
    name: "{{ item.name }}"
    state: present
  loop: "{{ optional_packages }}"
  when: item.enabled | bool
```

Nếu thay `loop` bằng cả `optional_packages` mà không lọc, bạn có thể cài cả những gói đã bị đánh dấu tắt. Có thể chuẩn hóa dữ liệu thành danh sách chỉ chứa `name` được phép, **nhưng phải bảo toàn chính xác điều kiện**. Nếu điều kiện phụ thuộc host, OS, repo hoặc tài nguyên, thường nên xử lý chính sách trước rồi mới truyền danh sách đã xác minh vào module.

Ví dụ cấu trúc dữ liệu đã được chọn ở tầng vars, không đưa object `name`/`enabled` thẳng vào `apt.name`:

```yaml
vars:
  # Danh sách này được tạo từ chính sách đã kiểm duyệt, không phải toàn bộ object.
  enabled_packages:
    - curl
    - jq

tasks:
  - name: Cài các gói đã được cho phép
    ansible.builtin.apt:
      name: "{{ enabled_packages }}"
      state: present
```

### 6.4. Khi cần `register`, `retries` và xử lý lỗi từng item

Với loop:

```yaml
- name: Kiểm tra từng endpoint riêng lẻ
  ansible.builtin.uri:
    url: "{{ item }}"
    status_code: 200
  loop:
    - https://service-a.example.org/ready
    - https://service-b.example.org/ready
  register: endpoint_checks
```

Trong biến `endpoint_checks`, kết quả thường chứa mảng `results` gắn với từng item, giúp xác định endpoint nào lỗi. Module `uri` không có tham số `url` danh sách tương đương để kiểm tra mọi URL bằng một lần gọi. Nên giữ loop.

Một số workflow cần retry từng item, log có ngữ cảnh hoặc rollback từng đối tượng. Gộp nhiều phần tử thành một task sẽ thay đổi **độ chi tiết quan sát và phạm vi lỗi**. Đừng đánh đổi khả năng xác minh quan trọng chỉ để giảm số dòng YAML.

## 7. `register`, `changed` và `notify` thay đổi thế nào sau khi gộp?

Khi loop:

```yaml
- name: Cài package từng item
  ansible.builtin.apt:
    name: "{{ item }}"
    state: present
  loop: "{{ packages }}"
  register: install_loop_result
```

Thông thường dữ liệu đăng ký có `install_loop_result.results` với kết quả theo từng item. Điều này hữu ích để debug một package cụ thể, nhưng log cũng dài hơn và mỗi package là một lần gọi module.

Khi dùng danh sách:

```yaml
- name: Cài package cùng một lần gọi
  ansible.builtin.apt:
    name: "{{ packages }}"
    state: present
  register: install_list_result
```

`install_list_result` là **kết quả của một lần gọi module**. Nó có thể trả chi tiết package từ backend nhưng không nên giả định luôn có cấu trúc `results` theo từng item giống như `loop`. Khi cập nhật role, phải sửa cả các task **phụ thuộc vào kết quả register**; không chỉ thay hai dòng YAML rồi giữ nguyên các phép truy cập `.results`.

### Handler có bị restart nhiều lần không?

Ví dụ:

```yaml
- name: Cài package web
  ansible.builtin.apt:
    name: "{{ web_packages }}"
    state: present
  notify: Restart nginx
```

Một task báo `changed` có thể notify handler, và Ansible xử lý handler theo cơ chế thông thường. Khi loop nhiều item, có thể có nhiều lần thay đổi/notify, nhưng handler trùng tên thường chỉ được thực thi **một lần ở điểm flush handler tương ứng**. Vì vậy đừng mặc định gộp list là cách “giảm N lần restart handler”: Ansible vốn đã deduplicate nhiều notification trong một chu kỳ.

Tác động hiệu năng chính vẫn là số lần gọi module và thao tác với package manager, còn hành vi notify/restart cần được kiểm tra riêng.

### Idempotency vẫn là điều kiện cần

Cả loop và list có thể idempotent nếu module và đầu vào tương ứng: lần chạy thứ hai với cùng package và `state: present` thường không cài lại những package đã ở trạng thái mong muốn. Nhưng:

- Gộp list không biến một `shell` thêm dòng mỗi lần thành idempotent.
- `state: latest` có thể phát sinh thay đổi khi repository cập nhật.
- Một task có `changed_when` tự viết không chính xác có thể báo cáo sai.
- Một backend package manager có thể xử lý tập gói khác với xử lý từng gói về dependency; cần test thực tế.

Không dùng `changed_when: false` để “làm đẹp” kết quả khi module vẫn sửa hệ thống.

## 8. Một role gọn, tách biến cấu hình khỏi thao tác

Trong role `baseline`, ta muốn cài một nhóm công cụ trên Debian/Ubuntu và kiểm tra kết quả. Dùng biến danh sách làm đầu vào thay vì viết một task cho mỗi package.

**Cấu trúc ví dụ:**

```text
roles/
└── baseline/
    ├── defaults/
    │   └── main.yml
    └── tasks/
        └── main.yml
```

**`roles/baseline/defaults/main.yml`**

```yaml
---
baseline_debian_packages:
  - ca-certificates
  - curl
  - jq
```

**`roles/baseline/tasks/main.yml`**

```yaml
---
- name: Bảo đảm role chỉ chạy trên hệ Debian được hỗ trợ
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] == 'Debian'
    fail_msg: "Role demo chỉ hỗ trợ hệ Debian/Ubuntu đã được kiểm thử."

- name: Kiểm tra biến package giữ đúng kiểu danh sách
  ansible.builtin.assert:
    that:
      - baseline_debian_packages is defined
      - baseline_debian_packages | type_debug == 'list'
      - baseline_debian_packages | length > 0
    fail_msg: "baseline_debian_packages phải là một danh sách không rỗng."

- name: Cài các package baseline bằng một lần gọi apt
  ansible.builtin.apt:
    name: "{{ baseline_debian_packages }}"
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true

- name: Thu thập package facts sau khi cài
  ansible.builtin.package_facts:
    manager: auto

- name: Xác minh từng package đã có trong package facts
  ansible.builtin.assert:
    that:
      - item in ansible_facts.packages
    fail_msg: "Package {{ item }} không có trong package facts."
  loop: "{{ baseline_debian_packages }}"
```

**Playbook gọi role:**

```yaml
---
- name: Kiểm thử cài package baseline trên Debian lab
  hosts: debian_lab
  gather_facts: true
  roles:
    - baseline
```

Điểm đáng chú ý:

1. Task `apt` **không loop**; nó nhận một danh sách package.
2. Việc xác minh dùng `loop` vì muốn assertion cho **từng package**, còn `assert` không làm phát sinh một lần cài gói từ xa cho mỗi item. Tối ưu không có nghĩa xóa tất cả loop.
3. `gather_facts: true` cung cấp `ansible_facts['os_family']` trước khi role kiểm tra distro.
4. `package_facts` phụ thuộc backend và Python bindings trên managed node; nó kiểm tra trạng thái từ hệ quản lý gói, không phải “service đang hoạt động”.
5. Role cần được thử ở phiên bản Debian/Ubuntu cụ thể mà dự án hỗ trợ, không chỉ dựa vào `os_family`.

Nếu có package manager khác, tạo biến phù hợp từng distro và một task quản lý **mỗi danh sách cùng chính sách**. Không để máy Rocky Linux nhận thẳng danh sách tên Debian khi chưa xác minh tính tương thích.

## 9. Đo hiệu năng đúng cách

Tối ưu chỉ có giá trị khi kết quả tương đương và thời gian/tài nguyên thực sự cải thiện. Để đo được, cần kiểm soát **môi trường ban đầu**.

### 9.1. Chuẩn bị hai biến thể

- **Baseline:** task `apt` dùng `loop` với cùng các package.
- **Optimized:** task `apt` nhận cả list.
- Cùng inventory, quyền `become`, package versions, network repository, `forks`, `serial`, connection plugin, callback và chính sách cache.
- Không chạy cả hai lần nối tiếp trên **cùng một máy đã cài đầy đủ package** rồi kết luận bản chạy thứ hai nhanh hơn nhờ tối ưu: lần hai vốn không cần cài nữa.

Với lab, có thể dùng hai VM được tạo từ **cùng snapshot ban đầu**, hoặc khôi phục snapshot giữa các phép đo. Sau đó lặp nhiều lần với thứ tự được kiểm soát để giảm ảnh hưởng của tải hệ thống và bộ nhớ cache.

### 9.2. Ghi thời gian và số lần thực thi

Trên controller Linux:

```bash
# Ví dụ: baseline và optimized là hai playbook lab đã chuẩn bị
/usr/bin/time -p ansible-playbook -i inventory.yml baseline.yml
/usr/bin/time -p ansible-playbook -i inventory.yml optimized.yml
```

Nếu chạy nối tiếp như trên trên cùng hệ thống **không reset trạng thái**, đây chỉ là minh họa cách đo, **không phải benchmark công bằng**. Hãy dùng một môi trường test có thể khôi phục và đảm bảo cả hai lượt đo có cùng điều kiện.

Có thể bật callback profiler, ví dụ `ansible.posix.profile_tasks`, nếu collection `ansible.posix` và phiên bản Ansible đang dùng hỗ trợ:

```ini
# ansible.cfg của dự án lab (minh họa, không bắt buộc)
[defaults]
callbacks_enabled = ansible.posix.profile_tasks
```

Callback giúp quan sát thời gian task nhưng không thay thế phân tích package manager hoặc kiểm soát trạng thái lab. Nếu không có callback hoặc phiên bản không tương thích, vẫn có thể thu thập timestamp từ pipeline/CI và log task.

### 9.3. Ví dụ bảng kết quả cần thu thập

| Chỉ số | Vòng lặp | Tham số danh sách | Cách đánh giá |
| --- | --- | --- | --- |
| Số lần module apt được gọi mỗi host | Bằng số package | Một | Kiểm tra log và cấu trúc task |
| Tổng thời gian chạy | Đo từ runner | Đo từ runner | So sánh nhiều lần từ cùng trạng thái ban đầu |
| Thời gian package manager | Đo trên host | Đo trên host | Phân biệt resolve/download/install |
| Số package thực sự đã cài | Đối chiếu facts | Đối chiếu facts | Phải giống nhau |
| Kết quả chạy lại | Quan sát `changed` | Quan sát `changed` | Cả hai phải ổn định nếu hợp đồng idempotent |
| Trạng thái khi có package lỗi | Ghi package đã thay đổi | Ghi trạng thái sau transaction | Đánh giá khác biệt về xử lý lỗi |
| Tính dễ debug | Kết quả theo item | Kết quả gộp | Chọn độ chi tiết phù hợp |

Một kết quả hợp lệ có thể là **list giảm rõ thời gian task khi cài nhiều gói**, nhưng không thấy khác biệt đáng kể nếu gói đã tồn tại, package manager nhanh hoặc giới hạn nằm ở bước khác. Đừng tối ưu dựa trên giả định.

## 10. Tối ưu đúng phạm vi: đừng lẫn với các kỹ thuật khác

Một số kỹ thuật có thể bổ trợ nhưng giải quyết vấn đề khác:

| Kỹ thuật | Tác dụng chính | Quan hệ với việc gộp list |
| --- | --- | --- |
| `forks` | Tăng số host xử lý song song | Không giảm số lần gọi module trên **mỗi host** |
| `serial` | Chia host thành batch để giảm rủi ro hoặc tải | Không biến một loop package thành một lần gọi |
| SSH ControlPersist | Tái sử dụng kết nối | Giảm chi phí kết nối, không loại bỏ xử lý item |
| Pipelining | Giảm một số chi phí truyền/khởi động module | Có thể bổ trợ, không thay API module |
| Fact caching | Giảm chi phí thu thập facts trong bối cảnh phù hợp | Không làm một package loop thành giao dịch chung |
| `run_once` | Chạy task một lần trong phạm vi thực thi thích hợp | Chỉ đúng khi logic cần thực hiện một lần; sai nếu mỗi host phải cài package |
| `async`/`poll` | Điều phối task dài hoặc chạy bất đồng bộ | Không làm các item tương đương thành một API call |
| Module nhận danh sách | Gộp đối tượng có cùng thao tác trong một task | Trực tiếp giảm số lần module được gọi trên mỗi host |

**Cảnh báo với `run_once`:** không thay `apt` chạy trên 100 host bằng `run_once` chỉ để giảm số lần gọi; nó sẽ không cài phần mềm lên đủ 100 host. Cách tối ưu list vẫn giữ phạm vi host như cũ.

Với API cloud hoặc network module, một số thao tác hỗ trợ bulk/batch request, một số không. Chỉ sử dụng bulk nếu **module/collection thực sự công bố và hỗ trợ ngữ nghĩa đó**, đồng thời kiểm soát rate limit, partial failure và idempotency. Không tự suy ra rằng một tham số `name` có thể nhận danh sách từ ví dụ `apt`.

## 11. Khi lỗi xảy ra ở một phần tử trong danh sách

Giả sử list có 20 package, trong đó một package không tồn tại trong repository. Với `loop`, có thể thấy item nào thất bại trong output, và các item trước đã được xử lý. Với list, task có thể thất bại khi package manager giải dependency/transaction cho cả tập.

Chiến lược:

1. **Kiểm tra dữ liệu đầu vào**: loại bỏ tên package trùng, tên sai và giá trị không đúng kiểu trước khi chạy.
2. **Chọn nhóm phù hợp**: tách package bắt buộc khỏi optional; chia theo repo hoặc điều kiện nếu việc gộp làm mất tính rõ ràng.
3. **Ghi nhận kết quả phù hợp**: nếu task list fail, xem `msg`, `stdout`, `stderr` hoặc logs quản lý gói; không giả định `register.results` có dữ liệu per-item.
4. **Chỉ retry sau khi biết trạng thái thực**: có thể một phần thao tác đã hoàn tất, đặc biệt nếu backend và môi trường không cung cấp tính nguyên tử như mong đợi.
5. **Giữ idempotency**: sau khi sửa repo/đầu vào, chạy lại đúng task có state `present`/`absent` thay vì dùng shell không có kiểm tra trạng thái.
6. **Không che lỗi**: không gắn `ignore_errors: true` cho toàn bộ nhóm package để pipeline xanh dù package bắt buộc thiếu.

### Khi nào nên chia thành nhiều danh sách?

Ví dụ:

```yaml
vars:
  core_packages:
    - ca-certificates
    - curl
  observability_packages:
    - jq
    - rsyslog

tasks:
  - name: Cài nhóm công cụ nền tảng bắt buộc
    ansible.builtin.apt:
      name: "{{ core_packages }}"
      state: present

  - name: Cài nhóm quan sát chỉ trên host có chính sách
    ansible.builtin.apt:
      name: "{{ observability_packages }}"
      state: present
    when: enable_observability | default(false) | bool
```

Việc tách hai task ở đây **bảo toàn hợp đồng điều kiện** và giúp phân biệt lỗi nhóm nền tảng với lỗi nhóm quan sát. Tối ưu không có nghĩa gộp toàn bộ package của hệ thống vào **một danh sách khổng lồ** bất chấp nhu cầu vận hành.

## 12. Kiểm thử trước và sau refactor

Khi chuyển một role từ loop sang list, phải chứng minh việc refactor không đổi đầu ra mong muốn. Checklist:

| Bước | Kiểm tra |
| --- | --- |
| Đọc tài liệu module | `name` hỗ trợ list, đúng collection/version |
| Kiểm tra input | Là danh sách đúng kiểu, không có phần tử ngoài chính sách |
| Giữ nguyên state | Không trộn `present`, `absent`, `latest` |
| Giữ nguyên điều kiện | `when`, tags, `become`, delegate, retries, check mode không bị mất |
| Kiểm tra lỗi | Biết cách xử lý một package không tồn tại hoặc dependency conflict |
| So sánh sau chạy | Tập package, version và service chịu tác động như trước |
| Kiểm tra chạy lại | Cùng input không gây thay đổi ngoài mong muốn |
| Quan sát handlers | Không restart dịch vụ ở thời điểm khác ngoài ý định |
| So sánh log/register | Không còn tham chiếu sai tới `.results` nếu đã bỏ loop |
| Benchmark | Đo trên môi trường và trạng thái ban đầu tương đương |

### Lệnh kiểm thử lab

```bash
# Kiểm tra cú pháp và phạm vi host
ansible-playbook -i inventory.yml baseline-role.yml --syntax-check
ansible-playbook -i inventory.yml baseline-role.yml --list-hosts

# Mô phỏng khi module hỗ trợ (không thay thế test triển khai thật)
ansible-playbook -i inventory.yml baseline-role.yml --check --diff

# Thử thật trên một host lab đã kiểm tra quyền/ảnh hưởng
ansible-playbook -i inventory.yml baseline-role.yml --limit deb01
```

Ví dụ giả định `inventory.yml` có host `deb01` trong nhóm `debian_lab` và playbook `baseline-role.yml` gọi role demo ở mục 8. Trước khi chạy thật, xác nhận package repository, quyền `become` và các máy đích. Dùng Molecule hoặc VM snapshot để kiểm tra thay đổi trên một hệ Debian được hỗ trợ.

`--check` không hoàn hảo với mọi module hay mọi tình huống dependency, còn `--diff` có thể xuất thông tin cấu hình nhạy cảm nếu được dùng trên những task khác của role. Với package module không mang secret, nó thường hữu ích cho review; nhưng không mặc định bật diff toàn bộ playbook production.

## 13. Tình huống thực hành

**Tình huống 1.** Một role dùng `apt` và `loop` để cài 15 package với cùng `state: present`. Bạn nên tối ưu thế nào?

> **Gợi ý:** Thay `name: "{{ item }}"` và `loop` bằng `name: "{{ packages }}"`, giữ danh sách YAML và cùng trạng thái/điều kiện. Kiểm tra tài liệu phiên bản apt, chạy test trên lab và xác minh idempotency.

**Tình huống 2.** Có 40 host, mỗi host cài 30 package riêng từng item. Sau khi gộp, số lần module `apt` ở cấp Ansible theo mô hình đơn giản thay đổi thế nào?

> **Gợi ý:** Từ khoảng 1.200 lần gọi còn 40 lần gọi, nếu tất cả host và package đều được xử lý. Đó là số lần gọi module, không phải bảo đảm thời gian tăng tốc gấp 30 lần.

**Tình huống 3.** Một loop `ansible.builtin.user` tạo ba tài khoản với shell và group khác nhau. Có thể thay `name` bằng list không?

> **Gợi ý:** Không. `user` quản lý một tài khoản mỗi lần; cần giữ loop hoặc thiết kế module/API chuyên biệt thực sự hỗ trợ bulk.

**Tình huống 4.** Cùng một danh sách có package phải cài và package phải gỡ. Tại sao không thể chỉ dùng một `apt` với `state: present`?

> **Gợi ý:** Vì tất cả phần tử trong list phải chia sẻ cùng trạng thái; `present` sẽ không gỡ các package bị cấm. Hãy tách thành danh sách `present` và `absent`.

**Tình huống 5.** Sau khi bỏ loop, task phía sau vẫn tham chiếu `install_result.results[0]`. Điều gì có thể xảy ra?

> **Gợi ý:** Kết quả list không có cùng hình dạng dữ liệu loop; task phụ thuộc có thể lỗi hoặc đọc sai dữ liệu. Cần cập nhật logic `register`, xác minh bằng output thực tế của module.

**Tình huống 6.** Đo baseline lần đầu trên VM chưa cài package, sau đó optimized trên chính VM đã cài hết gói. Kết luận “optimized nhanh hơn” có đáng tin?

> **Gợi ý:** Không. Hai lượt chạy có trạng thái ban đầu khác nhau. Cần khôi phục snapshot/VM tương đương và kiểm soát cache, repository, tải, forks, connection trước khi so sánh.

**Tình huống 7.** Khi gộp package list, một package sai làm task fail. Có nên thêm `ignore_errors: true` để giữ CI xanh?

> **Gợi ý:** Không. Phải sửa dữ liệu/repository, phân nhóm package optional hoặc thiết kế failure policy phù hợp; không bỏ qua lỗi của nhóm bắt buộc.

**Tình huống 8.** Role kiểm tra từng URL bằng `ansible.builtin.uri` và `loop`. Có nên đổi `url` thành danh sách chỉ để “giảm vòng lặp”?

> **Gợi ý:** Không. `uri.url` không có hợp đồng danh sách tương đương để gọi nhiều URL; giữ loop và kết quả per-item khi kiểm thử nhiều endpoint.

**Tình huống 9.** Team muốn thay một task `package` dùng list bằng `run_once` để giảm thêm số lần gọi trên 100 host. Có đúng không?

> **Gợi ý:** Sai nếu mỗi host phải có package. `run_once` làm mất việc xử lý các host còn lại; cách gộp list chỉ giảm lần gọi **trên mỗi host** chứ không bỏ host cần cấu hình.

## 14. Những nguyên tắc cần nhớ

1. **`loop` làm một task chạy nhiều lần cho từng item; tham số list cho module một tập item trong một lần gọi.** Gộp là lựa chọn có chủ đích, không phải cú pháp viết gọn vô điều kiện.
2. **Ưu tiên module nhận danh sách khi mọi phần tử chia sẻ cùng thao tác và điều kiện.** Đây là lựa chọn đặc biệt phù hợp với package managers như `apt`, `dnf`, `package` và `pip` khi phiên bản hỗ trợ.
3. **Không suy từ tên `name` rằng module hỗ trợ list.** Đọc `ansible-doc`, kiểm tra API và thử trên môi trường tương thích.
4. **Bảo toàn ngữ nghĩa trước khi tối ưu:** `state`, `when`, register, failure policy, idempotency, handlers và phạm vi host phải giữ đúng.
5. **Giữ loop khi thật sự cần:** quản lý user/file/service riêng lẻ, điều kiện khác nhau, retry/verify theo item hoặc module không có bulk API.
6. **Đo hiệu năng công bằng:** số lần gọi module có thể giảm mạnh, nhưng tổng thời gian không tỷ lệ trực tiếp; phải đo từ cùng trạng thái ban đầu.
7. **Hiệu năng không vượt trên tính đúng và an toàn:** không bỏ qua lỗi, không dùng shell nối chuỗi và không loại bỏ bước kiểm tra chỉ để giảm số task.

Tài liệu tham khảo: [Ansible — Loops](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_loops.html), [Ansible — apt module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/apt_module.html), [Ansible — dnf module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/dnf_module.html), [Ansible — package module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/package_module.html), [Ansible — pip module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/pip_module.html), [Ansible — Playbook execution strategies](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html).
