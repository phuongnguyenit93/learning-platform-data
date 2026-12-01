# Quản lý gói bằng `package`, `apt` hoặc `dnf` theo hệ điều hành trong Ansible

Khi tự động hóa cấu hình hạ tầng bằng Ansible, cài đặt và duy trì phần mềm là một trong những công việc phổ biến nhất: cài Nginx hoặc Apache, bảo đảm `curl` và `git` hiện diện, cập nhật một gói có lỗ hổng, hoặc gỡ một thành phần không còn cần thiết. Tuy nhiên, cùng một ý định “bảo đảm gói đã được cài” có thể phải thực hiện qua **APT** trên Debian/Ubuntu hoặc **DNF** trên các hệ thống RHEL/Rocky/AlmaLinux hiện đại.

Ansible giải quyết bài toán này bằng các module khai báo **trạng thái mong muốn**, thay vì buộc bạn viết những câu lệnh shell như `apt-get install -y ...` hay `dnf install -y ...`. Ba module quan trọng:

- **`ansible.builtin.package`**: giao diện chung, tự chọn trình quản lý gói phù hợp nếu có thể.
- **`ansible.builtin.apt`**: thao tác chuyên biệt với APT trên Debian và các hệ điều hành tương thích.
- **`ansible.builtin.dnf`**: thao tác chuyên biệt với DNF trên hệ thống có backend DNF được module hỗ trợ.

Bài thuộc chương **Hệ điều hành** của module Ansible. Bạn sẽ nắm cách chọn module theo facts, xử lý khác biệt tên gói, làm mới metadata, quản lý phiên bản, bảo vệ repository và xây playbook hoạt động có kiểm soát trên nhiều máy.

## 1. Phân biệt trạng thái gói và trình quản lý gói

Trên máy Linux, **package manager** thực hiện thao tác thật: đọc metadata của repository, giải quyết dependency, tải gói, kiểm tra chữ ký và cài đặt. Ansible gửi yêu cầu tới package manager qua module phù hợp.

```text
                 Control node / Ansible
                           │
                  Inventory + facts
                           │
                    Playbook task
                           │
          ┌────────────────┼────────────────┐
          │                │                │
       package            apt              dnf
          │                │                │
    Chọn backend       APT backend      DNF backend
          │                │                │
          └────────────────┼────────────────┘
                           ▼
              Package manager trên host
                           │
                           ▼
                  Trạng thái gói thực tế
```

Ví dụ:

```yaml
- name: Bảo đảm curl hiện diện
  ansible.builtin.package:
    name: curl
    state: present
```

Đây là mô tả **đích đến**: gói `curl` phải được cài. Nếu gói đã hiện diện và các điều kiện khác không đổi, module thường báo `ok`; nếu phải cài thêm, nó báo `changed`.

So với lệnh shell:

```bash
# Minh họa thao tác thủ công; không dùng làm mẫu playbook đa OS.
sudo apt-get install -y curl
```

module chuyên dụng có cách báo trạng thái và xử lý lỗi tích hợp hơn. `command` hoặc `shell` vẫn có vai trò trong những trường hợp đặc biệt, nhưng không phải lựa chọn đầu tiên để quản lý gói thông thường.

### Những phần Ansible không tự thống nhất

Một playbook dùng `package` không có nghĩa mọi Linux đều có cùng:

- Tên gói: ví dụ Apache thường là `apache2` ở Debian/Ubuntu nhưng là `httpd` trên nhiều hệ thống RHEL.
- Tên dịch vụ, file cấu hình và đường dẫn.
- Repository đang bật, phiên bản khả dụng, cơ chế khóa phiên bản hoặc chính sách GPG.
- Backend package manager và tính năng riêng của nó.
- Độ tương thích với Python, kiến trúc và phiên bản hệ điều hành.

Vì vậy, **trạng thái mong muốn** có thể dùng chung, nhưng **dữ liệu và chính sách từng hệ điều hành** vẫn cần được mô tả rõ.

## 2. Chọn `package`, `apt` hay `dnf` khi nào?

| Tiêu chí | `ansible.builtin.package` | `ansible.builtin.apt` | `ansible.builtin.dnf` |
| --- | --- | --- | --- |
| Mục tiêu chính | Thao tác gói ở mức tổng quát | Quản lý gói bằng APT | Quản lý gói bằng DNF |
| Hệ điều hành | Phụ thuộc backend Ansible phát hiện/hỗ trợ | Debian, Ubuntu và hệ thống tương thích APT | RHEL/Rocky/AlmaLinux và hệ thống có DNF phù hợp |
| Tham số phổ biến | `name`, `state` | `name`, `state` | `name`, `state` |
| Làm mới metadata | Không có giao diện hoàn toàn thống nhất cho mọi backend | `update_cache`, `cache_valid_time` | `update_cache` |
| Tính năng riêng | Chỉ dùng tham số được backend hỗ trợ; không đảm bảo đồng nhất | Ví dụ `install_recommends`, `purge`, `lock_timeout` | Ví dụ `enablerepo`, `disablerepo`, `update_only` |
| Khi phù hợp | Một task cài/gỡ gói với hành vi chung | Cần kiểm soát sâu APT | Cần kiểm soát sâu DNF |
| Giới hạn cần nhớ | Không xóa khác biệt tên gói hoặc repository | Không phù hợp với DNF | Không phù hợp với APT |

**Quy tắc lựa chọn:** bắt đầu bằng `package` nếu yêu cầu chỉ là `present`/`absent` hoặc `latest` trên những backend hỗ trợ và tên gói đã đúng. Chuyển sang `apt` hay `dnf` khi cần hành vi riêng của repository, cache, dependency hoặc chính sách quản lý gói.

Không nên viết cả `package` và `apt`/`dnf` để **cài cùng một gói hai lần** trong cùng playbook. Hãy chọn một chiến lược rõ ràng cho tác vụ tương ứng.

## 3. Các trạng thái `present`, `absent` và `latest`

Ba module đều sử dụng ý tưởng chung về `state`, dù backend có chi tiết khác nhau:

| `state` | Ý nghĩa hướng đến | Rủi ro/điểm cần kiểm tra |
| --- | --- | --- |
| `present` | Gói phải được cài; không bắt buộc nâng lên bản mới nhất | Phiên bản thực tế phụ thuộc host và repository hiện có |
| `absent` | Gói phải được gỡ | Dependency, file cấu hình hoặc dịch vụ có thể bị ảnh hưởng |
| `latest` | Gói ở phiên bản mới nhất mà package manager cho phép từ nguồn hiện tại | Có thể thay đổi mỗi lần repository cập nhật; cần kiểm thử |

Ví dụ an toàn để diễn đạt một gói hiện diện:

```yaml
- name: Duy trì công cụ đọc log
  ansible.builtin.package:
    name: jq
    state: present
```

Ví dụ về việc yêu cầu nâng cấp:

```yaml
- name: Yêu cầu phiên bản nginx mới nhất từ repository đang bật
  ansible.builtin.package:
    name: nginx
    state: latest
```

**`latest` không đồng nghĩa “phiên bản mới nhất trên Internet”**. Nó phụ thuộc repository, pin/lock, metadata, kiến trúc và trạng thái của package manager. Một commit playbook giữ nguyên vẫn có thể cài bản khác sau khi repository phát hành gói mới. Đó là lý do `latest` trên production cần chính sách cập nhật, kiểm thử và kế hoạch khôi phục rõ ràng.

`absent` cũng không tự bảo đảm “xóa sạch mọi file và dependency”. Với APT, việc xóa file cấu hình hoặc tự động gỡ dependency có các lựa chọn riêng, phải được sử dụng có chủ đích.

### Idempotence trong quản lý gói

Một task quản lý gói thường hỗ trợ **idempotence**: chạy lại với cùng trạng thái package và repository không gây thay đổi thừa. Tuy nhiên, `changed=0` không chứng minh ứng dụng chạy đúng; cài gói là một bước, còn cấu hình, bật service và health check là những bước khác.

Ngoài ra, **làm mới metadata** của repository có thể là một thay đổi/tác động riêng, ngay cả khi gói đã cài. Vì vậy, phải đọc kết quả từng task thay vì chỉ đếm số `changed` trong recap.

## 4. Facts giúp chọn module và dữ liệu theo hệ điều hành

Ở đầu play, Ansible thường thu thập facts (nếu `gather_facts: true`). Ba giá trị hữu ích cho bài này:

```jinja2
{{ ansible_facts['os_family'] }}
{{ ansible_facts['distribution'] }}
{{ ansible_facts['pkg_mgr'] }}
```

Ví dụ có thể gặp:

| Host | `os_family` | `distribution` | `pkg_mgr` (ví dụ) |
| --- | --- | --- | --- |
| Ubuntu | `Debian` | `Ubuntu` | `apt` |
| Debian | `Debian` | `Debian` | `apt` |
| Rocky Linux hiện đại | `RedHat` | `Rocky` | `dnf` |
| RHEL hiện đại | `RedHat` | `RedHat` | `dnf` |

Đây là những **ví dụ giá trị thường gặp**, không phải quy định tuyệt đối. Một số máy cũ dùng YUM; có hệ thống dùng backend DNF5 hoặc cách đóng gói khác. Module `ansible.builtin.dnf` không được phép giả định là hỗ trợ mọi backend tương lai. Nếu facts trả về giá trị khác, hãy tra module tương thích với phiên bản `ansible-core` và môi trường đó.

### Kiểm tra nhanh trên một host

```bash
ansible -i inventories/lab/hosts.yml linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_pkg_mgr' \
  --limit web01
```

Trong playbook, có thể in những giá trị cần thiết:

```yaml
- name: Hiển thị thông tin package manager
  ansible.builtin.debug:
    msg:
      - "OS: {{ ansible_facts['distribution'] }}"
      - "Family: {{ ansible_facts['os_family'] }}"
      - "Package manager: {{ ansible_facts['pkg_mgr'] }}"
```

Cần thu thập facts trước khi dùng biểu thức trên. Khi `gather_facts: false`, chúng có thể chưa có; có thể dùng `ansible.builtin.setup` ở bước thích hợp hoặc fact cache đã được quản lý rõ ràng.

### `package` phát hiện backend thế nào?

`ansible.builtin.package` sử dụng thông tin package manager của host để chọn backend tương ứng. Khi chưa có facts, module có thể yêu cầu lấy thông tin cần thiết qua cơ chế setup. Nhưng khả năng phát hiện backend **không thay thế kiểm tra hệ điều hành được hỗ trợ**, và một số tùy chọn chuyên biệt sẽ không có hành vi đồng nhất giữa backend.

Đừng ép `use: apt` hoặc `use: dnf` chỉ vì tên group inventory. Nếu group bị gán sai, điều đó có thể khiến module cố chạy bằng package manager không có trên máy.

## 5. Dùng `ansible.builtin.package` cho trường hợp đa hệ điều hành

Giả sử cả Debian và RHEL đều có gói `curl` và `git` trong các repository được phê duyệt. Đây là một task có thể dùng chung:

```yaml
- name: Bảo đảm công cụ quản trị hiện diện
  ansible.builtin.package:
    name:
      - curl
      - git
    state: present
  become: true
```

Truyền **cả list** vào tham số `name` thường hiệu quả hơn lặp một task trên từng gói, vì package manager có thể xử lý các gói trong một transaction hoặc một lượt giải quyết dependency. Tùy backend, số lượt giao dịch và tác dụng phụ có thể khác.

### Tên gói khác nhau: dùng mapping

Ví dụ Apache HTTP Server có tên gói khác nhau:

```yaml
web_package_by_family:
  Debian: apache2
  RedHat: httpd

web_service_by_family:
  Debian: apache2
  RedHat: httpd
```

Task dùng mapping:

```yaml
- name: Cài web server với tên gói phù hợp
  ansible.builtin.package:
    name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
    state: present
```

`package` chọn backend, còn mapping chọn **tên gói nghiệp vụ**. Đây là hai trách nhiệm khác nhau. Nếu thêm một OS chưa có trong mapping, biểu thức có thể lỗi undefined; nên kiểm tra danh sách hệ điều hành hỗ trợ bằng `assert` trước.

Nếu tên gói phụ thuộc **bản phân phối cụ thể** chứ không chỉ họ OS, dùng mapping theo `distribution` hoặc thêm một lớp version phù hợp. Không mở rộng giả định “mọi hệ điều hành thuộc họ RedHat đều có cùng gói và service” ra ngoài các phiên bản đã được kiểm thử.

### Không nên truyền mọi tham số backend cho `package`

Một số lập trình viên cố viết:

```yaml
# Cấu hình minh họa KHÔNG nên dùng chung mọi backend.
- name: Không giả định update_cache đồng nhất
  ansible.builtin.package:
    name: curl
    state: present
    update_cache: true
```

`package` có thể chuyển tiếp các tham số backend-specific nếu backend hỗ trợ, nhưng **không có bảo đảm** mọi package manager đều hiểu `update_cache` hoặc diễn giải giống nhau. Cách rõ ràng hơn là tách các task cần `update_cache` theo backend bằng `when`, như phần 8.

## 6. Dùng `ansible.builtin.apt` trên Debian và Ubuntu

`apt` cho phép diễn đạt những thao tác đặc trưng của APT mà `package` không chuẩn hóa.

### Cài danh sách gói và làm mới package metadata

```yaml
- name: Cài công cụ nền tảng trên Debian/Ubuntu
  ansible.builtin.apt:
    name:
      - curl
      - git
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true
```

Giải thích:

- `name`: gói hoặc danh sách gói cần quản lý.
- `state: present`: bảo đảm chúng có mặt.
- `update_cache: true`: yêu cầu APT làm mới danh mục gói khi cần.
- `cache_valid_time: 3600`: chỉ làm mới cache APT nếu cache đã cũ hơn thời gian cho phép, giúp tránh gọi cập nhật metadata ở mỗi lượt chạy.
- `become: true`: thực thi với quyền cần thiết để quản lý gói trên host.

`cache_valid_time` có đơn vị **giây**. Tùy điều kiện cache, việc cập nhật metadata có thể làm task báo thay đổi, dù không có phiên bản gói nào được cài thêm.

**Điều kiện tiên quyết:** repository cần hoạt động, máy có mạng hoặc mirror nội bộ, và module có môi trường Python/hỗ trợ APT thích hợp trên managed node. Một image tối giản thiếu Python hoặc thư viện phục vụ module có thể cần bước bootstrap trước; không nên dùng `shell` tràn lan để “sửa nhanh” mà không hiểu nguyên nhân.

### Những tùy chọn APT đặc trưng

| Tham số | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `update_cache` | Cập nhật package index | Trước khi cài/cập nhật qua repository vừa thay đổi |
| `cache_valid_time` | Giới hạn thời gian cache APT | Tránh cập nhật metadata quá thường xuyên |
| `install_recommends` | Kiểm soát cài recommended packages | Khi muốn giảm hoặc giữ dependency được đề xuất |
| `purge` | Yêu cầu xóa cấu hình liên quan khi gỡ gói | Chỉ khi có chủ đích loại bỏ cấu hình |
| `autoremove` | Gỡ dependency không còn cần thiết theo APT | Phải review vì có thể gỡ nhiều gói |
| `lock_timeout` | Thời gian chờ lock của APT/dpkg | Khi hệ thống có tác vụ package manager đồng thời |

Ví dụ yêu cầu không cài recommended packages:

```yaml
- name: Cài gói nhưng không cài recommended packages
  ansible.builtin.apt:
    name: curl
    state: present
    install_recommends: false
```

Điều này **không có nghĩa bỏ dependency bắt buộc**; APT vẫn phải giải quyết dependency cần thiết để cài gói hợp lệ.

Gỡ một gói và yêu cầu purge:

```yaml
- name: Gỡ gói thử nghiệm cùng cấu hình gói theo APT
  ansible.builtin.apt:
    name: example-package
    state: absent
    purge: true
```

Ví dụ này chỉ để đọc cú pháp; `example-package` không nhất thiết tồn tại trên host. Dù `purge: true`, các file dữ liệu do ứng dụng tạo ngoài sự quản lý của package manager có thể vẫn còn. **Không xóa dữ liệu ứng dụng** chỉ vì nghĩ rằng gỡ gói sẽ dọn dẹp toàn bộ.

### Cập nhật gói và tránh nâng cấp ngoài ý muốn

```yaml
- name: Yêu cầu bản mới nhất của một gói từ APT repository
  ansible.builtin.apt:
    name: nginx
    state: latest
    update_cache: true
    cache_valid_time: 3600
```

`latest` có thể nâng phiên bản theo trạng thái repository đang bật. Nếu tổ chức chỉ cho phép bản đã kiểm thử, nên dùng repository snapshot, image/bản build được chốt hoặc chính sách chọn phiên bản cụ thể. Phiên bản APT có thể được chỉ định qua chuỗi dạng `nginx=VERSION`, nhưng **VERSION thực tế khác giữa các distro/repository**. Không sao chép số phiên bản ví dụ mà chưa kiểm tra phiên bản có sẵn.

Không nên gộp “update package metadata”, “nâng toàn bộ hệ thống” và “cài một gói” thành cùng một thay đổi lớn khi chưa đánh giá phạm vi. Cập nhật toàn hệ thống có thể đòi hỏi reboot, tương thích kernel/service và kế hoạch khôi phục riêng.

## 7. Dùng `ansible.builtin.dnf` trên hệ thống có DNF

DNF là trình quản lý gói phổ biến trong RHEL/Rocky/AlmaLinux hiện đại và các hệ thống tương thích. Module `ansible.builtin.dnf` dùng backend phù hợp mà phiên bản Ansible hỗ trợ để quản lý những gói trong repository của host.

### Cài danh sách gói

```yaml
- name: Cài công cụ nền tảng trên host dùng DNF
  ansible.builtin.dnf:
    name:
      - curl
      - git
    state: present
  become: true
```

Về **ý định trạng thái**, ví dụ này tương đương đoạn APT cài `curl` và `git`. Điểm khác là backend giải quyết transaction và repository.

### Cập nhật metadata và chọn repository

```yaml
- name: Bảo đảm httpd hiện diện và làm mới metadata
  ansible.builtin.dnf:
    name: httpd
    state: present
    update_cache: true
```

Tùy chọn `update_cache: true` yêu cầu cập nhật cache metadata của DNF theo hành vi backend. Đừng mặc nhiên áp dụng `cache_valid_time` của APT cho DNF; đây không phải tùy chọn chung có hành vi tương đương.

Trong trường hợp một gói nằm ở repository bổ sung đã được cấu hình và phê duyệt, DNF có thể bật repository **cho transaction đó**:

```yaml
- name: Cài gói từ repository đã được cấu hình trước
  ansible.builtin.dnf:
    name: example-package
    state: present
    enablerepo:
      - approved-extras
```

Ví dụ giả định host có repository `approved-extras` được định nghĩa đúng và tin cậy. `enablerepo` không tự tạo repository mới. Muốn khai báo repository, phải dùng module hoặc công cụ quản lý repository tương ứng, cùng khóa và chính sách xác minh chữ ký thích hợp.

### Những tùy chọn DNF đáng biết

| Tham số | Ý nghĩa | Điều cần thận trọng |
| --- | --- | --- |
| `update_cache` | Làm mới metadata | Cần repository có thể truy cập |
| `enablerepo` | Tạm bật repository đã định nghĩa cho transaction | Không tự tạo repository |
| `disablerepo` | Tạm tắt repository cho transaction | Có thể làm gói không còn khả dụng |
| `update_only` | Chỉ cập nhật các gói đã có khi thực hiện cập nhật | Không nhầm với cài gói mới |
| `security` | Giới hạn thao tác update theo security advisory khi backend hỗ trợ | Phụ thuộc metadata advisory của repository |
| `exclude` | Loại một số gói khỏi transaction | Cần review xung đột dependency |

Với môi trường yêu cầu cập nhật bảo mật có kiểm soát, **không chỉ dựa vào `security: true` mà bỏ qua kiểm chứng advisory và repository**. Các bản phân phối và mirror có thể không cung cấp metadata bảo mật như mong đợi; tính năng phụ thuộc backend và phiên bản.

### Về DNF5 và các hệ thống cũ

Không giả định `ansible.builtin.dnf` chạy trên mọi phiên bản Fedora/RHEL hoặc các hệ thống có package manager tên tương tự. DNF5 có backend và module hỗ trợ riêng trong các môi trường Ansible phù hợp; máy cũ có thể dùng YUM. Hãy kiểm tra `ansible_facts['pkg_mgr']`, phiên bản `ansible-core`, module được hỗ trợ và trạng thái thực tế của host trước khi triển khai.

## 8. Ví dụ playbook: chọn `apt` hoặc `dnf` theo facts

Mục tiêu: quản lý Apache HTTP Server trên hai nhóm máy Linux, một nhóm Debian/Ubuntu và một nhóm RHEL/Rocky. Playbook sẽ:

1. Thu thập facts để nhận diện package manager.
2. Từ chối host có OS/backend chưa được thử nghiệm.
3. Chọn **APT hoặc DNF**, không gọi cả hai trên cùng host.
4. Chọn tên package/service phù hợp với họ OS.
5. Bảo đảm dịch vụ hiện diện, đang chạy và được bật khi boot.
6. Xử lý theo lô nhỏ thay vì cùng lúc toàn bộ fleet.

### 8.1. Inventory thử nghiệm

Tạo `inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    linux_web:
      hosts:
        web-debian-lab:
          ansible_host: 192.0.2.11
        web-rhel-lab:
          ansible_host: 192.0.2.21
      vars:
        ansible_user: deploy
```

Đây là địa chỉ IP dành cho **ví dụ tài liệu**; chúng không phải máy sẵn có để bạn SSH. Thay bằng các host thực được phép quản lý. Mỗi host cần có quyền `become` thích hợp. Nếu tên group hoặc môi trường thật khác, thay `linux_web` và đường dẫn inventory theo dự án.

### 8.2. Playbook hoàn chỉnh

Tạo `playbooks/manage-webserver.yml`:

```yaml
---
- name: Quản lý Apache theo package manager của host
  hosts: linux_web
  gather_facts: true
  become: true
  serial: 2

  vars:
    web_package_by_family:
      Debian: apache2
      RedHat: httpd
    web_service_by_family:
      Debian: apache2
      RedHat: httpd

  pre_tasks:
    - name: Xác minh họ OS và backend đã được kiểm thử
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in web_package_by_family
          - >-
            (ansible_facts['os_family'] == 'Debian'
             and ansible_facts['pkg_mgr'] == 'apt')
            or
            (ansible_facts['os_family'] == 'RedHat'
             and ansible_facts['pkg_mgr'] == 'dnf')
        fail_msg: >-
          Host này chưa có nhánh package manager được kiểm thử.
          Kiểm tra os_family, pkg_mgr và phiên bản Ansible.

    - name: In lựa chọn package/service của host
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "OS: {{ ansible_facts['distribution'] }}"
          - "Backend: {{ ansible_facts['pkg_mgr'] }}"
          - "Gói: {{ web_package_by_family[ansible_facts['os_family']] }}"

  tasks:
    - name: Cài Apache bằng APT trên Debian/Ubuntu
      ansible.builtin.apt:
        name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
        state: present
        update_cache: true
        cache_valid_time: 3600
      when: ansible_facts['os_family'] == 'Debian'

    - name: Cài Apache bằng DNF trên hệ RedHat hỗ trợ DNF
      ansible.builtin.dnf:
        name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
        state: present
        update_cache: true
      when: ansible_facts['os_family'] == 'RedHat'

    - name: Bảo đảm dịch vụ Apache chạy và khởi động cùng hệ thống
      ansible.builtin.service:
        name: "{{ web_service_by_family[ansible_facts['os_family']] }}"
        state: started
        enabled: true
```

**Cách hoạt động:**

- `gather_facts: true` bảo đảm các thông tin OS/backend được thu thập trước `pre_tasks`.
- `assert` chặn **host ngoài phạm vi hỗ trợ**. Đây là chủ đích: một host mới có `pkg_mgr=dnf5` hoặc phiên bản YUM cũ không bị “thành công” giả do các task đều skip.
- Mapping phân biệt tên package/service theo họ OS.
- `when` chọn đúng **một nhánh cài đặt** trên mỗi host.
- `serial: 2` giới hạn số host trong một lô; nó không bảo đảm zero downtime và không kiểm soát từng transaction gói.
- Task `service` bảo đảm dịch vụ chạy; việc cài package và kiểm tra HTTP endpoint là **hai khía cạnh khác nhau**. Nếu cần an toàn khi triển khai production, thêm health check và xử lý load balancer phù hợp.

**Giới hạn của ví dụ:** Apache có thể xung đột với một web server đang chiếm cổng 80; repository có thể chưa sẵn sàng; tên dịch vụ hoặc backend có thể khác ở những bản OS chưa được kiểm thử. Không chạy nguyên mẫu lên host production đang phục vụ khách hàng mà chưa xác minh điều kiện và phương án khôi phục.

### 8.3. Khi nào thay hai nhánh bằng `package`?

Nếu bạn không cần các tham số riêng của APT/DNF, thay **hai task cài đặt** bằng một task:

```yaml
- name: Cài Apache bằng package manager được phát hiện
  ansible.builtin.package:
    name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
    state: present
```

Giữ lại `assert` cho các OS được hỗ trợ, và **bỏ** hai task APT/DNF cũ để không cài trùng. Bạn cũng cần quyết định chính sách làm mới metadata ở bước riêng khi repository vừa đổi. Đây là đánh đổi giữa **ít nhánh và ít cấu hình chuyên biệt** với **quyền kiểm soát rõ hành vi backend**.

## 9. Phiên bản gói, repository và khả năng tái lập

`state: present` chỉ đảm bảo package tồn tại. Nó không đủ để tái lập **đúng phiên bản** giữa hai ngày triển khai nếu repository thay đổi. `state: latest` càng phụ thuộc metadata tại thời điểm chạy.

### Ba mức kiểm soát thường gặp

| Mức | Cách làm | Đánh đổi |
| --- | --- | --- |
| Không ghim phiên bản | `state: present` và repository hiện tại | Đơn giản, nhưng các host có thể giữ bản khác nhau |
| Yêu cầu bản mới nhất khả dụng | `state: latest` | Dễ cập nhật, nhưng kết quả thay đổi theo thời gian |
| Chốt gói/phiên bản và nguồn | Chỉ định phiên bản được kiểm thử, repository snapshot hoặc image chuẩn | Tái lập tốt hơn, cần vận hành kho/versioning |

Trong APT, một chuỗi package có thể gồm thông tin phiên bản dạng `name=version`. Trong DNF, cú pháp đặc tả gói/phiên bản chịu quy tắc của backend, ví dụ tên, version, release và architecture (*NEVRA*). Các **chuỗi version không dùng chung nguyên vẹn giữa Debian và RedHat**. Vì vậy, khi viết playbook đa OS, lưu yêu cầu phiên bản riêng cho từng hệ điều hành hoặc chuẩn hóa bằng artifact/repository được kiểm soát.

Ví dụ mapping có cấu trúc:

```yaml
approved_packages:
  Debian:
    name: apache2
    # version: được chọn theo repository Debian/Ubuntu đã kiểm thử
  RedHat:
    name: httpd
    # version: được chọn theo repository RHEL/Rocky đã kiểm thử
```

Đây là phần dữ liệu định hướng, **chưa phải một giá trị phiên bản hợp lệ để cài**. Nên kiểm tra chính xác version khả dụng trên repository, phụ thuộc, chữ ký và chính sách cập nhật trước khi khóa bản cài.

### Không biến pinning thành mục tiêu duy nhất

Ghim phiên bản giúp tăng khả năng tái lập nhưng có thể khiến host bỏ lỡ bản sửa lỗi bảo mật nếu không có quy trình nâng version. Thiết kế cập nhật phù hợp thường cần: phát hiện advisory, thử nghiệm trên staging, cập nhật nguồn đã chấp nhận, review thay đổi, canary rồi triển khai có kiểm soát.

## 10. Repository, chữ ký và bí mật

Package manager chỉ hoạt động đúng khi nguồn gói hợp lệ. Một playbook chuyên nghiệp cần phân biệt **quản lý repository** và **quản lý package**:

- Debian/Ubuntu: có thể quản lý nguồn APT qua module hỗ trợ (ví dụ `ansible.builtin.apt_repository` hoặc phương án quản lý file định dạng sources theo yêu cầu hệ thống).
- RHEL/Rocky: có thể quản lý cấu hình repository theo backend (ví dụ `ansible.builtin.yum_repository` trên môi trường phù hợp).
- Cần xác minh khóa ký gói, tin cậy CA/TLS, endpoint mirror và cách rotation/thu hồi khóa.
- Repository nội bộ hoặc private có thể cần credential: cấp qua Vault/secret manager, không commit token ở dạng plaintext trong URL, file cấu hình hoặc lệnh shell.

**Không tắt kiểm tra chữ ký GPG hoặc bỏ qua TLS** chỉ để xử lý lỗi repository. Nếu một package chưa được ký hoặc chữ ký không khớp, cần xác định nguồn đáng tin và quy trình tiếp nhận artifact, chứ không giảm xác minh trên môi trường production.

Khi phải thêm repository, cách tổ chức có kiểm soát là:

```text
1. Cấu hình nguồn package và khóa tin cậy
2. Làm mới metadata theo backend
3. Kiểm tra gói/phiên bản có sẵn
4. Cài đặt hoặc nâng cấp gói
5. Kiểm tra dịch vụ và health
6. Lưu kết quả, version và khả năng khôi phục
```

Repository và khóa thay đổi cũng là **thay đổi hạ tầng** cần review. Nếu chỉ nhìn task `package`, bạn có thể bỏ qua rủi ro do nguồn gói gây ra.

## 11. Kiểm tra gói đã cài và xử lý khác biệt dữ liệu

Nếu muốn ra quyết định dựa trên những gói thực sự có trên host, Ansible có module `ansible.builtin.package_facts`:

```yaml
- name: Thu thập thông tin gói đã cài
  ansible.builtin.package_facts:
    manager: auto

- name: Thông báo nếu git đã có
  ansible.builtin.debug:
    msg: "Git đã được cài trên host này"
  when: "'git' in ansible_facts['packages']"
```

`ansible_facts['packages']` là mapping với tên gói làm khóa; giá trị thường chứa danh sách thông tin về các bản gói. Các package manager/backends có thể yêu cầu thư viện Python bổ sung để đọc dữ liệu. `package_facts` **khác** `gather_facts`/`setup` mặc định; đừng mặc nhiên giả định danh sách package đã có.

Ví dụ xem bản gói đầu tiên (chỉ khi dữ liệu tồn tại):

```yaml
- name: In version của git nếu package_facts có dữ liệu
  ansible.builtin.debug:
    msg: "{{ ansible_facts['packages']['git'][0]['version'] }}"
  when:
    - "'git' in ansible_facts['packages']"
    - ansible_facts['packages']['git'] | length > 0
```

Một tên gói có thể trả nhiều phần tử cho các architecture/version khác nhau; không mặc nhiên phần tử đầu tiên là “bản duy nhất” hoặc “bản được dùng để chạy ứng dụng”. Để xác minh runtime thật, có thể cần kiểm tra executable hoặc API/service tương ứng.

### Khi nào nên dùng package_facts?

Phù hợp với audit, chẩn đoán và điều kiện cần biết trạng thái gói cụ thể. Tuy nhiên, **đừng biến mọi task `state: present` thành bước kiểm tra trước**: module quản lý gói đã được thiết kế để thực hiện đối chiếu trạng thái mong muốn; việc gọi `package_facts` quá nhiều có thể tăng thời gian chạy và tạo logic khó hiểu.

## 12. Quy trình kiểm tra thay đổi trước khi chạy

Một lệnh cài gói có thể kéo theo dependency, tạo service hoặc thay đổi file cấu hình. Trên nhiều máy, cần tổ chức các bước theo mức rủi ro tăng dần.

### 12.1. Kiểm tra inventory và facts

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible -i inventories/staging/hosts.yml linux_web \
  -m ansible.builtin.setup -a 'filter=ansible_pkg_mgr'

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml --list-hosts
```

Hai lệnh đầu xác minh host và backend, lệnh thứ ba xác định tập host được playbook chọn. Các lệnh đọc thông tin không có nghĩa cài package lên máy đích.

### 12.2. Kiểm tra cú pháp và xem trước

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml \
  --limit web-debian-lab --check --diff
```

`--syntax-check` phát hiện lỗi cấu trúc playbook nhưng không xác minh repository/package thực tế trên host. `--check` chỉ **mô phỏng trong phạm vi module hỗ trợ**; nếu gói chưa được cài, task service phía sau có thể thất bại hoặc có kết quả khác chạy thật. `--diff` không phải module package nào cũng cung cấp chênh lệch có ý nghĩa.

Đối với pipeline có secret, tránh ghi nội dung nhạy cảm vào log; các task quản lý repository/private credential cần được thiết kế để không in bí mật, dùng `no_log` tại nơi cần.

### 12.3. Triển khai thử trên một host rồi mở rộng

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml --limit web-debian-lab
```

Sau khi xác nhận gói và dịch vụ hoạt động, chạy tiếp trên nhóm đã được phê duyệt. `serial: 2` trong playbook giúp phân lô host; nó không tự xử lý drain/load balancer, health check hoặc rollback. Với dịch vụ đang phục vụ người dùng, cần bổ sung những bước đó theo kiến trúc thật.

### 12.4. Chạy lại để đánh giá idempotence

Nếu không có thay đổi bên ngoài và package/repository vẫn phù hợp, task cài đặt thường báo `ok` lần chạy tiếp theo. Nếu repository metadata hết hạn, bước làm mới cache có thể báo thay đổi; đó không nhất thiết có nghĩa Apache được cài lại.

Kiểm tra recap theo **từng task, từng host**. Nếu một host cài thành công và host khác thất bại do repo, đừng cố chạy lệnh package trên toàn fleet liên tục mà chưa hiểu nguyên nhân.

## 13. Các lỗi thường gặp khi quản lý gói đa OS

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `apt` thất bại trên host Rocky | Dùng module không đúng OS/backend | Kiểm tra `os_family`, `pkg_mgr`, thêm `when` phù hợp |
| `dnf` không hoạt động trên một host cùng họ RedHat | Host có YUM/DNF5 hoặc backend không tương thích | Kiểm tra phiên bản host/Ansible và chọn module thực sự hỗ trợ |
| `package` báo không tìm thấy package | Tên gói khác giữa distro hoặc repo không chứa gói | Dùng mapping tên package và kiểm tra repository |
| `update_cache` lỗi mạng | Mirror, proxy, DNS, repo hoặc CA có vấn đề | Xác minh kết nối và nguồn gói, không tắt xác minh tùy tiện |
| APT bị khóa | Có tác vụ APT/dpkg khác đang chạy | Kiểm tra tiến trình hợp lệ; cân nhắc `lock_timeout` |
| Không cài được do thiếu quyền | Chưa dùng `become` hoặc tài khoản không có quyền | Cấp quyền tối thiểu phù hợp và chạy có phê duyệt |
| Gói hiện diện nhưng dịch vụ không chạy | Cài gói không đồng nghĩa service đang chạy | Dùng task `service` riêng và health check |
| `state: latest` gây cập nhật không lường trước | Repo có bản mới so với lần trước | Chốt version/nguồn hoặc quy trình nâng cấp có kiểm thử |
| Host giữ bản cũ dù dùng `present` | `present` không yêu cầu upgrade | Chọn chính sách nâng version rõ ràng |
| Playbook skip toàn bộ nhánh APT/DNF nhưng báo thành công | Host nằm ngoài điều kiện `when` | Dùng `assert` chặn OS/backend chưa hỗ trợ |
| Module package thiếu Python/SDK | Managed node tối giản hoặc dependency thiếu | Kiểm tra Python, bootstrap có kiểm soát và môi trường module |
| `--check` khác chạy thật | Dependency/service chưa xuất hiện ở check mode | Thử trên staging và xác nhận trạng thái thật |

### Trình tự điều tra hiệu quả

```text
Inventory đúng host?
       ↓
Facts os_family / distribution / pkg_mgr có đúng?
       ↓
Module được chọn có hỗ trợ backend của host?
       ↓
Tên gói + version có tồn tại trong repository?
       ↓
Repository, chữ ký, network, lock và quyền đã hợp lệ?
       ↓
Module cài đặt có kết quả gì?
       ↓
Service + health check đã đạt trạng thái mong muốn?
```

Việc đổi từ `apt` sang `shell: apt-get ...` thường không giải quyết nguyên nhân gốc như repo sai hoặc quyền chưa đủ; nó chỉ làm mất khả năng biểu đạt trạng thái và kiểm soát kết quả theo cách chuẩn của Ansible.

## 14. Bài thực hành

### Bài 1: chọn module theo phạm vi bài toán

Với từng yêu cầu, hãy giải thích nên ưu tiên `package`, `apt` hay `dnf`:

| Yêu cầu | Lựa chọn gợi ý | Lý do |
| --- | --- | --- |
| Bảo đảm `curl` trên Debian và Rocky có mặt | `package` | Hành vi chung, tên gói giống nhau trong lab giả định |
| Làm mới APT metadata theo TTL rồi cài `git` | `apt` | Cần `cache_valid_time` đặc thù APT |
| Bật tạm repository DNF đã phê duyệt để cài một gói | `dnf` | Cần `enablerepo` đặc thù |
| Cài Apache trên Debian và Rocky | `package` + mapping, hoặc hai nhánh APT/DNF | Tên gói khác nhau |
| Nâng gói security theo advisory trên host DNF | `dnf` với chính sách kiểm thử | Phụ thuộc metadata và tính năng backend |
| Cài gói không có trong repository hiện tại | Chưa cài vội | Cần kiểm tra nguồn gói và chính sách tin cậy |

### Bài 2: kiểm tra backend trên lab

1. Tạo inventory có một máy Debian/Ubuntu và một máy RHEL/Rocky được phép quản lý.
2. Chạy `ansible.builtin.setup` để đọc `os_family`, `distribution` và `pkg_mgr` cho từng máy.
3. Viết một playbook `debug` in ra module được chọn mà **chưa cài gói**.
4. Thêm `assert` để từ chối những host có package manager ngoài các trường hợp đã thử.
5. Chạy `--list-hosts` và kiểm tra danh sách đúng trước khi thực thi.

### Bài 3: thực hành trạng thái mong muốn

1. Dùng `ansible.builtin.package` bảo đảm `curl` và `git` hiện diện trên các host lab.
2. Chạy lại playbook để quan sát `ok`/`changed`. Ghi nhận khi cần làm mới package metadata.
3. Thêm nhánh APT `update_cache: true, cache_valid_time: 3600`; chỉ cho chạy ở Debian/Ubuntu.
4. Thêm nhánh DNF `update_cache: true`; chỉ cho chạy trên host có DNF tương thích.
5. Dùng mapping để chuyển từ `apache2` sang `httpd` theo OS, kiểm tra kết quả bằng `debug` trước khi cài.
6. Thực hiện `--check --diff` trên một host và so sánh với kết quả chạy thật, ghi lại những giới hạn nhìn thấy.
7. Viết tài liệu ngắn về phiên bản package đã cài, nguồn repository, health check và cách hoàn tác theo chính sách lab.

### Câu hỏi tự kiểm tra

**1. `package` khác `apt` và `dnf` thế nào?**  
`package` cung cấp giao diện tổng quát và lựa chọn backend phù hợp; `apt` và `dnf` cho phép điều khiển tính năng riêng của từng package manager.

**2. `state: present` có bảo đảm cài bản mới nhất không?**  
Không. Nó bảo đảm gói hiện diện. Việc nâng cấp cần chính sách và trạng thái phù hợp.

**3. Vì sao không nên mặc định dùng `state: latest` trên toàn production?**  
Vì repository có thể thay đổi theo thời gian, khiến playbook không đổi nhưng phiên bản cài đặt thay đổi mà chưa kiểm thử.

**4. Làm sao chọn tên gói Apache đúng trên Debian và RHEL?**  
Dùng facts về hệ điều hành và mapping, ví dụ `Debian: apache2`, `RedHat: httpd`, rồi kiểm tra trên các bản OS được hỗ trợ.

**5. Có thể dùng `cache_valid_time` của APT như một tham số chuẩn cho mọi backend không?**  
Không. Đây là tùy chọn chuyên biệt của `apt`; những backend khác có cách quản lý cache riêng.

**6. Vì sao phải có `assert` ở đầu playbook đa OS?**  
Để host chưa được hỗ trợ thất bại với thông báo rõ ràng, thay vì mọi task điều kiện bị skip mà nhìn như đã cấu hình thành công.

**7. Cài package thành công đã đủ chứng minh ứng dụng sẵn sàng chưa?**  
Chưa. Cần kiểm tra service, cấu hình, cổng/endpoint, health check và điều kiện nghiệp vụ.

**8. Khi APT bị lock hoặc DNF không tìm thấy repository, nên làm gì?**  
Điều tra tiến trình package manager, quyền, kết nối, nguồn gói và metadata; không chuyển vội sang shell hoặc tắt các biện pháp xác minh.

Quản lý gói nhất quán bằng Ansible bắt đầu từ việc **chọn đúng package manager theo host, diễn đạt trạng thái mong muốn, kiểm soát repository và phiên bản, rồi xác minh kết quả thực tế**. Dùng `package` để chia sẻ logic đơn giản; dùng `apt` hoặc `dnf` khi cần điều khiển hành vi riêng của backend. Kết hợp facts, mapping Jinja2, playbook, roles, inventory và kiểm tra trước khi chạy sẽ giúp việc quản lý nhiều hệ điều hành vừa dễ bảo trì vừa có thể đánh giá bằng bằng chứng.

## Tài liệu tham khảo chính thức

- [Ansible — ansible.builtin.package module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_module.html)
- [Ansible — ansible.builtin.apt module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html)
- [Ansible — ansible.builtin.dnf module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dnf_module.html)
- [Ansible — ansible.builtin.package_facts module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_facts_module.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Discovering facts and variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
