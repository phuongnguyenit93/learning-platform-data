# Chuẩn hóa khác biệt giữa các bản phân phối bằng biến và facts

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích các Ansible facts về hệ điều hành: `ansible_facts['os_family']`, `distribution`, `distribution_major_version`, `pkg_mgr` và `service_mgr`.
- Phân biệt nhận diện nền tảng với chuẩn hóa cấu hình: cùng một phần mềm có thể có tên gói, tên dịch vụ và đường dẫn khác nhau.
- Xây dựng mapping cấu hình theo họ hệ điều hành, sau đó dùng biến chuẩn hóa trong task chung.
- Kết hợp `when`, `assert`, `set_fact`, `group_vars` và `host_vars` để xử lý ngoại lệ theo bản phân phối hoặc từng máy.
- Kiểm tra facts và profile trước khi cài gói, quản lý dịch vụ hoặc render template.
- Thiết kế playbook có thể mở rộng sang Debian/Ubuntu và Red Hat family, đồng thời dừng rõ ràng khi gặp hệ điều hành chưa được hỗ trợ.

## 1. Vì sao cần chuẩn hóa khác biệt giữa các bản phân phối?

Một playbook có thể cần cài đặt cùng một ứng dụng trên Ubuntu, Debian, Rocky Linux và Red Hat Enterprise Linux. Những hệ điều hành này cùng là Linux nhưng không nhất thiết có tên package, service hay bố cục file giống nhau.

Ví dụ với Apache HTTP Server:

| Thành phần | Debian / Ubuntu | RHEL và nhiều hệ dẫn xuất |
| --- | --- | --- |
| Tên package | `apache2` | `httpd` |
| Tên service | `apache2` | `httpd` |
| File cấu hình chính thường gặp | `/etc/apache2/apache2.conf` | `/etc/httpd/conf/httpd.conf` |
| Package manager thường gặp | APT / `apt` | DNF / `dnf` hoặc YUM trên hệ cũ |
| Ansible OS family | `Debian` | `RedHat` |

Nếu playbook luôn cài `apache2` thì task có thể lỗi trên RHEL vì package đó không có trong repository. Nếu luôn cài `httpd` thì cách đó không phù hợp với Ubuntu/Debian.

**Chuẩn hóa** là bước chuyển thông tin riêng của từng bản phân phối thành một bộ biến thống nhất cho phần còn lại của playbook. Ví dụ:

- `web_package_name`: tên gói phần mềm.
- `web_service_name`: tên dịch vụ.
- `web_config_path`: đường dẫn cấu hình chính.

Các giá trị này được chọn theo hệ điều hành; task cài đặt, quản lý dịch vụ và render template chỉ viết một lần.

```text
        Ansible facts tren tung managed host
       os_family / distribution / version
                       |
                       v
                Chon OS profile
                 /          \
             Debian         RedHat
                |              |
       package=apache2    package=httpd
       service=apache2    service=httpd
       config path        config path
                \              /
                 \            /
                  v          v
             Bo bien chuan hoa
       web_package_name / web_service_name
                  web_config_path
                       |
                       v
             Cac task Ansible dung chung
        package / service / template / validation
```

Sự tách biệt này đặc biệt hữu ích khi vận hành nhiều máy: khác biệt nằm trong dữ liệu cấu hình nền tảng, còn logic triển khai được tái sử dụng.

## 2. Ansible facts về hệ điều hành

Facts là thông tin Ansible thu thập từ managed node bằng module `ansible.builtin.setup`. Trong play thông thường, `gather_facts: true` là mặc định. Có thể truy cập facts qua dictionary `ansible_facts`.

| Fact | Ý nghĩa | Giá trị minh họa |
| --- | --- | --- |
| `ansible_facts['system']` | Loại hệ điều hành | `Linux`, `Windows` |
| `ansible_facts['os_family']` | Họ hệ điều hành | `Debian`, `RedHat`, `Suse` |
| `ansible_facts['distribution']` | Tên bản phân phối cụ thể | `Ubuntu`, `Debian`, `Rocky`, `AlmaLinux` |
| `ansible_facts['distribution_version']` | Phiên bản đầy đủ | Ví dụ `22.04`, `9.4` |
| `ansible_facts['distribution_major_version']` | Phiên bản chính | Ví dụ `22`, `9` |
| `ansible_facts['pkg_mgr']` | Package manager được nhận diện | `apt`, `dnf`, `yum`, `zypper` |
| `ansible_facts['service_mgr']` | Service manager được nhận diện | `systemd`, `service` |
| `ansible_facts['architecture']` | Kiến trúc máy | `x86_64`, `aarch64` |

Đây là các giá trị ví dụ, không phải danh sách đầy đủ. Giá trị thực tế phụ thuộc hệ điều hành, phiên bản và môi trường mà Ansible có thể khảo sát.

### 2.1. Xem facts thực tế

Tạo playbook:

```yaml
---
- name: Inspect operating system facts
  hosts: all
  gather_facts: true

  tasks:
    - name: Show platform facts
      ansible.builtin.debug:
        msg:
          - "system={{ ansible_facts['system'] | default('unknown') }}"
          - "family={{ ansible_facts['os_family'] | default('unknown') }}"
          - "distribution={{ ansible_facts['distribution'] | default('unknown') }}"
          - "version={{ ansible_facts['distribution_version'] | default('unknown') }}"
          - "major={{ ansible_facts['distribution_major_version'] | default('unknown') }}"
          - "pkg_mgr={{ ansible_facts['pkg_mgr'] | default('unknown') }}"
          - "service_mgr={{ ansible_facts['service_mgr'] | default('unknown') }}"
```

Chạy:

```bash
ansible-playbook -i inventory.yml inspect-os.yml
```

Muốn xem facts phân phối trên một host cụ thể:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'
```

Có thể giới hạn tập facts được thu thập:

```yaml
- name: Gather distribution facts only
  ansible.builtin.setup:
    gather_subset:
      - "!all"
      - "!min"
      - distribution
      - os_family
```

Giới hạn subset giúp giảm dữ liệu thu thập, nhưng cần bảo đảm tất cả facts mà logic phía sau sử dụng đều có mặt.

### 2.2. Phân biệt `os_family` và `distribution`

- `os_family` gom các hệ điều hành có nền tảng tương tự. Ubuntu và Debian thường thuộc họ `Debian`; Rocky Linux và AlmaLinux thường thuộc họ `RedHat`.
- `distribution` xác định tên bản phân phối cụ thể. Dùng nó khi một hệ dẫn xuất có ngoại lệ riêng dù cùng họ.
- `distribution_major_version` dùng khi package, đường dẫn hoặc chính sách phụ thuộc phiên bản chính.
- `pkg_mgr` cho biết công cụ quản lý package được phát hiện; nó không tự cho biết tên package cần cài.
- `service_mgr` hữu ích để chẩn đoán service manager, nhưng không thay thế việc xác minh tên unit/service cụ thể.

Nếu chỉ có khác biệt ở cấp họ hệ điều hành, dùng `os_family` thường đủ. Khi cần ngoại lệ, bổ sung điều kiện theo `distribution` hoặc phiên bản đã kiểm chứng.

### 2.3. Facts khác inventory variables

Inventory variables do người vận hành khai báo, ví dụ:

```yaml
ansible_user: deploy
web_service_port: 8080
```

Facts được thu thập từ host:

```yaml
ansible_facts:
  os_family: Debian
  distribution: Ubuntu
```

Không nên đặt biến nghiệp vụ trùng tên facts. Dùng tên riêng như `platform_profile`, `web_package_name`, `app_config_path` để phân biệt dữ liệu phát hiện với quyết định cấu hình.

## 3. Chuẩn hóa bằng mapping theo họ hệ điều hành

### 3.1. Khai báo bảng cấu hình nền tảng

Một mapping tập trung giúp lưu các giá trị riêng của từng OS family:

```yaml
vars:
  platform_profiles:
    Debian:
      web_package_name: apache2
      web_service_name: apache2
      web_config_path: /etc/apache2/apache2.conf
    RedHat:
      web_package_name: httpd
      web_service_name: httpd
      web_config_path: /etc/httpd/conf/httpd.conf
```

Đây là profile minh họa cho Apache trên Debian và RedHat family. Đường dẫn có thể còn khác theo phiên bản, image hoặc cách cài đặt tùy chỉnh; không xem bảng này là danh mục bao phủ mọi Linux distribution.

### 3.2. Kiểm tra nền tảng được hỗ trợ

Trước khi truy cập khóa trong mapping, xác nhận OS family có mặt:

```yaml
- name: Verify that the OS family is supported
  ansible.builtin.assert:
    that:
      - "ansible_facts['os_family'] is defined"
      - "ansible_facts['os_family'] in platform_profiles"
    fail_msg: >-
      Unsupported OS family:
      {{ ansible_facts['os_family'] | default('unknown') }}.
      Add a verified platform profile before deployment.
```

Nếu không có profile, assertion dừng với thông báo rõ ràng. Cách này tốt hơn việc tự chọn một profile gần giống rồi triển khai trên host chưa được kiểm chứng.

### 3.3. Chọn profile cho host hiện tại

Sau khi xác nhận family hợp lệ:

```yaml
- name: Select the profile for this host
  ansible.builtin.set_fact:
    platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"
```

Task cài package và quản lý service dùng biến chuẩn hóa:

```yaml
- name: Install the platform-specific web package
  ansible.builtin.package:
    name: "{{ platform_profile['web_package_name'] }}"
    state: present
  become: true

- name: Ensure web service is enabled and running
  ansible.builtin.service:
    name: "{{ platform_profile['web_service_name'] }}"
    enabled: true
    state: started
  become: true

- name: Show configuration path
  ansible.builtin.debug:
    msg: "{{ platform_profile['web_config_path'] }}"
```

`ansible.builtin.package` cung cấp giao diện chung cho package manager; `ansible.builtin.service` cung cấp giao diện chung cho dịch vụ. Hai module này **không tự chuẩn hóa tên package, service hoặc đường dẫn**. Profile phải cung cấp giá trị đúng cho nền tảng.

### 3.4. Playbook hoàn chỉnh

```yaml
---
- name: Configure Apache across supported Linux distributions
  hosts: web
  gather_facts: true

  vars:
    platform_profiles:
      Debian:
        web_package_name: apache2
        web_service_name: apache2
        web_config_path: /etc/apache2/apache2.conf
      RedHat:
        web_package_name: httpd
        web_service_name: httpd
        web_config_path: /etc/httpd/conf/httpd.conf

  pre_tasks:
    - name: Ensure that the OS family is supported
      ansible.builtin.assert:
        that:
          - "ansible_facts['os_family'] is defined"
          - "ansible_facts['os_family'] in platform_profiles"
        fail_msg: >-
          Unsupported OS family:
          {{ ansible_facts['os_family'] | default('unknown') }}.

    - name: Select platform-specific values
      ansible.builtin.set_fact:
        platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"

    - name: Validate selected profile
      ansible.builtin.assert:
        that:
          - "platform_profile['web_package_name'] is string"
          - "platform_profile['web_service_name'] is string"
          - "platform_profile['web_config_path'] is string"
          - "(platform_profile['web_package_name'] | length) > 0"
          - "(platform_profile['web_service_name'] | length) > 0"
          - "(platform_profile['web_config_path'] | length) > 0"

  tasks:
    - name: Install Apache
      ansible.builtin.package:
        name: "{{ platform_profile['web_package_name'] }}"
        state: present
      become: true

    - name: Ensure Apache is running
      ansible.builtin.service:
        name: "{{ platform_profile['web_service_name'] }}"
        state: started
        enabled: true
      become: true

    - name: Report configuration path
      ansible.builtin.debug:
        msg: "{{ platform_profile['web_config_path'] }}"
```

Playbook này yêu cầu inventory có nhóm `web` và host thật thuộc Debian family hoặc RedHat family. Nó sẽ **cài package và bật dịch vụ** trên host được chọn. Hãy kiểm tra inventory, quyền `become`, repository và phạm vi trước khi chạy; không dùng địa chỉ IP minh họa cho deployment.

## 4. Dùng facts nào cho từng quyết định?

| Nhu cầu | Fact phù hợp | Cách dùng |
| --- | --- | --- |
| Chọn nhánh lớn Debian/RedHat/SUSE | `os_family` | Chọn profile mặc định |
| Ngoại lệ theo distro cụ thể | `distribution` | Nhận diện Ubuntu, Debian, Rocky, AlmaLinux... |
| Phân nhánh theo phiên bản chính | `distribution_major_version` | Bật tính năng khi đạt mức hỗ trợ |
| Xem package manager | `pkg_mgr` | Chẩn đoán backend hoặc xử lý trường hợp đặc biệt |
| Xem service manager | `service_mgr` | Chẩn đoán systemd/service |
| Chọn binary theo kiến trúc | `architecture` | Chọn artifact x86_64/aarch64 |

### 4.1. Không phân nhánh theo version khi chỉ cần OS family

Không cần viết nhánh riêng cho từng phiên bản Ubuntu hoặc Debian nếu profile và hành vi đều giống nhau. Gom theo `os_family` giúp giảm lặp.

Nếu bản phân phối cụ thể có ngoại lệ, thêm override tập trung:

```yaml
- name: Apply a verified Ubuntu-specific setting
  ansible.builtin.set_fact:
    platform_profile: >-
      {{
        platform_profile
        | ansible.builtin.combine({
            'web_config_path': '/etc/apache2/apache2.conf'
          })
      }}
  when: "ansible_facts['distribution'] == 'Ubuntu'"
```

Chỉ thêm override khi đã xác minh trên phiên bản mục tiêu. Không rải nhiều điều kiện theo distro ở từng task.

### 4.2. So sánh phiên bản chính

Fact `distribution_major_version` thường được biểu diễn dưới dạng chuỗi. Khi cần so sánh số học, chuyển đổi có chủ đích:

```yaml
- name: Require a supported major release
  ansible.builtin.assert:
    that:
      - "ansible_facts['distribution_major_version'] is defined"
      - "(ansible_facts['distribution_major_version'] | int) >= 8"
  when: "ansible_facts['os_family'] == 'RedHat'"
```

Điều kiện từ phiên bản 8 trở lên chỉ là chính sách giả định của ví dụ. Yêu cầu thực tế phụ thuộc phần mềm và chính sách hỗ trợ. Không suy ra rằng mọi hệ dẫn xuất có vòng đời giống nhau chỉ vì chung số phiên bản.

### 4.3. `pkg_mgr` không thay thế profile tên package

`pkg_mgr` cho biết công cụ được nhận diện, như `apt` hoặc `dnf`. Nó không tự nói Apache cần package tên `apache2` hay `httpd`.

```yaml
- name: Show detected package manager
  ansible.builtin.debug:
    var: ansible_facts['pkg_mgr']
```

Đừng suy luận “pkg_mgr là apt thì OS chắc chắn là Ubuntu”; Debian family gồm nhiều distribution. Dùng `os_family`/`distribution` cho lựa chọn nền tảng và `pkg_mgr` cho thông tin backend.

## 5. Xử lý ngoại lệ theo distribution và version

### 5.1. Gộp profile chung và override cụ thể

Có thể lưu profile cơ bản theo family và một mapping override riêng:

```yaml
vars:
  platform_profiles:
    Debian:
      web_package_name: apache2
      web_service_name: apache2
      web_config_path: /etc/apache2/apache2.conf
    RedHat:
      web_package_name: httpd
      web_service_name: httpd
      web_config_path: /etc/httpd/conf/httpd.conf

  distribution_overrides:
    Ubuntu:
      web_config_path: /etc/apache2/apache2.conf
```

Sau khi chọn profile family, gộp override nếu có:

```yaml
- name: Select family profile
  ansible.builtin.set_fact:
    platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"

- name: Apply distribution override
  ansible.builtin.set_fact:
    platform_profile: >-
      {{
        platform_profile
        | ansible.builtin.combine(
            distribution_overrides[ansible_facts['distribution']] | default({})
          )
      }}
```

Filter `combine` tạo mapping mới; giá trị ở mapping thứ hai ghi đè khóa trùng trong mapping đầu. Cấu trúc này hữu ích khi phần lớn host dùng mặc định theo family, còn một số distro cần giá trị riêng.

### 5.2. Override theo major version

Nếu một phiên bản cụ thể có đường dẫn riêng, dùng điều kiện rõ ràng:

```yaml
- name: Apply a version-specific override
  ansible.builtin.set_fact:
    platform_profile: >-
      {{
        platform_profile
        | ansible.builtin.combine({
            'web_config_path': '/etc/example/httpd.conf'
          })
      }}
  when:
    - "ansible_facts['distribution'] == 'Rocky'"
    - "ansible_facts['distribution_major_version'] == '9'"
```

Đường dẫn ở đây chỉ là giá trị minh họa; cần xác nhận trên đúng phiên bản trước khi đưa vào profile chính thức.

### 5.3. Tránh quá nhiều nhánh `when`

Một playbook có nhiều task riêng cho từng OS family dễ bị lặp logic. Nếu task chỉ khác tên package, service hoặc config path, hãy đưa khác biệt vào mapping. Chỉ dùng nhánh `when` riêng khi hành vi thực sự khác, ví dụ một package chỉ có trên một hệ hoặc một bước cần chạy với công cụ riêng.

## 6. Dùng `group_vars` và `host_vars` cho cấu hình theo môi trường

Không phải mọi khác biệt đều suy ra được từ facts. Tổ chức có thể dùng repository nội bộ, đường dẫn tùy chỉnh hoặc tên service khác. Đây là cấu hình môi trường, không phải thông tin hệ điều hành.

Ví dụ bố cục:

```text
inventory/
  production/
    hosts.yml
    group_vars/
      web.yml
    host_vars/
      web-custom-01.yml
```

Trong `group_vars/web.yml`:

```yaml
---
web_package_name: httpd
web_service_name: httpd
web_config_path: /etc/httpd/conf/httpd.conf
```

Trong `host_vars/web-custom-01.yml`:

```yaml
---
web_config_path: /opt/web/conf/httpd.conf
```

Có thể tạo biến phát hiện riêng và biến hiệu lực từ profile hoặc inventory:

```yaml
- name: Store detected platform defaults
  ansible.builtin.set_fact:
    detected_web_package_name: "{{ platform_profile['web_package_name'] }}"
    detected_web_service_name: "{{ platform_profile['web_service_name'] }}"
    detected_web_config_path: "{{ platform_profile['web_config_path'] }}"

- name: Resolve effective values
  ansible.builtin.set_fact:
    effective_web_config:
      package_name: "{{ web_package_name | default(detected_web_package_name) }}"
      service_name: "{{ web_service_name | default(detected_web_service_name) }}"
      config_path: "{{ web_config_path | default(detected_web_config_path) }}"
```

Ở đây, inventory variable được dùng nếu có; nếu không, playbook dùng giá trị profile. Tên biến `detected_*` và `effective_*` giúp phân biệt dữ liệu phát hiện với giá trị cuối cùng.

Lệnh kiểm tra inventory:

```bash
ansible-inventory -i inventory/production/hosts.yml --host web-custom-01
```

Lệnh này cho thấy biến đã được gộp từ inventory. Nó không tự đánh giá kết quả mọi biểu thức `set_fact` trong playbook. Muốn xem profile cuối cùng, dùng `debug` có kiểm soát trên host thử nghiệm và không in bí mật.

## 7. Dùng profile trong task cài gói, dịch vụ và template

### 7.1. Cài package

```yaml
- name: Install the platform package
  ansible.builtin.package:
    name: "{{ effective_web_config['package_name'] }}"
    state: present
  become: true
```

Module `ansible.builtin.package` chọn backend phù hợp, nhưng package name vẫn phải đúng với distro và repository.

### 7.2. Quản lý service

```yaml
- name: Ensure the platform service is running
  ansible.builtin.service:
    name: "{{ effective_web_config['service_name'] }}"
    enabled: true
    state: started
  become: true
```

Module service cung cấp giao diện chung, nhưng không bảo đảm service tồn tại. Cần cài package và kiểm tra tên unit trước đó.

### 7.3. Render template vào đúng đường dẫn

```yaml
- name: Deploy application configuration
  ansible.builtin.template:
    src: apache.conf.j2
    dest: "{{ effective_web_config['config_path'] }}"
    owner: root
    group: root
    mode: "0644"
    validate: "apachectl -t -f %s"
  become: true
  notify: Restart web service
```

`apachectl` chỉ là lệnh minh họa. Đường dẫn binary và cách validate có thể khác theo cách cài đặt. Trước khi dùng `validate`, xác nhận lệnh có trên managed node và hoạt động với file tạm mà Ansible truyền vào.

Handler dùng cùng biến đã chuẩn hóa:

```yaml
handlers:
  - name: Restart web service
    ansible.builtin.service:
      name: "{{ effective_web_config['service_name'] }}"
      state: restarted
    become: true
```

Nhờ vậy task và handler không bị lệch tên service.

### 7.4. Xác thực profile trước tác vụ thay đổi

```yaml
- name: Validate effective platform configuration
  ansible.builtin.assert:
    that:
      - "effective_web_config is mapping"
      - "effective_web_config['package_name'] is string"
      - "effective_web_config['service_name'] is string"
      - "effective_web_config['config_path'] is string"
      - "(effective_web_config['package_name'] | length) > 0"
      - "(effective_web_config['service_name'] | length) > 0"
      - "effective_web_config['config_path'] is match('^/')"
    fail_msg: "The platform profile is missing valid package, service or path values."
```

Điều kiện `match('^/')` chỉ xác nhận đường dẫn bắt đầu bằng `/`; nó không chứng minh file tồn tại. Muốn kiểm tra tài nguyên thật, dùng `ansible.builtin.stat` hoặc module phù hợp.

## 8. Hệ điều hành chưa được hỗ trợ và nhánh Windows

### 8.1. Fail rõ khi thiếu profile

Không nên âm thầm mặc định một hệ điều hành lạ về Debian hoặc RedHat:

```yaml
- name: Stop when the OS family is unsupported
  ansible.builtin.assert:
    that:
      - "ansible_facts['os_family'] in platform_profiles"
    fail_msg: >-
      OS family {{ ansible_facts['os_family'] | default('unknown') }}
      is not supported by this playbook.
```

Nếu Ansible không thể thu thập facts do kết nối hoặc thiếu Python, lỗi có thể xảy ra trước assertion. Cần xử lý tầng kết nối/runtime riêng.

### 8.2. Thêm profile mới có kiểm chứng

Trước khi thêm SUSE, Alpine hoặc distribution khác, hãy xác minh:

- Tên package có trong repository phù hợp không?
- Tên system service có giống các hệ khác không?
- Đường dẫn cấu hình và thư mục include có khác không?
- Lệnh kiểm tra cấu hình có tồn tại không?
- User/group và quyền file có khác không?
- Phiên bản phần mềm có đáp ứng yêu cầu không?

Ví dụ profile SUSE dưới đây chỉ để minh họa cách mở rộng; phải xác minh trên phiên bản thật:

```yaml
platform_profiles:
  Debian:
    web_package_name: apache2
    web_service_name: apache2
    web_config_path: /etc/apache2/apache2.conf
  RedHat:
    web_package_name: httpd
    web_service_name: httpd
    web_config_path: /etc/httpd/conf/httpd.conf
  Suse:
    web_package_name: apache2
    web_service_name: apache2
    web_config_path: /etc/apache2/httpd.conf
```

### 8.3. Windows là nhánh nền tảng riêng

Không ép Windows vào mapping package/service POSIX. Cần dùng connection plugin phù hợp và module Windows, ví dụ `ansible.windows.win_package`, `ansible.windows.win_service` hoặc `ansible.windows.win_template`. Package, service, đường dẫn và cơ chế kết nối của Windows khác Linux; thường nên tổ chức play hoặc role riêng.

## 9. Facts có thể thiếu, cũ hoặc chưa được thu thập

### 9.1. `gather_facts` bị tắt

Nếu play đặt:

```yaml
gather_facts: false
```

thì `ansible_facts['os_family']` có thể chưa tồn tại, trừ khi facts đã được thu thập hoặc được cache. Có thể bật gathering hoặc gọi module:

```yaml
- name: Gather platform facts explicitly
  ansible.builtin.setup:
    gather_subset:
      - distribution
      - os_family
```

Không tự gán facts giả chỉ để điều kiện vượt qua. Hãy lấy dữ liệu từ host hoặc cung cấp profile có chủ đích qua inventory.

### 9.2. Fact cache

Fact cache có thể lưu facts giữa các lần chạy. Nếu máy được nâng cấp hoặc đổi image, dữ liệu cache cũ có thể khiến profile không phản ánh trạng thái mới. Với thay đổi nền tảng quan trọng, cần làm mới facts theo chính sách cache của tổ chức.

### 9.3. Fact gathering phụ thuộc môi trường

Một số facts có thể thiếu hoặc nhận giá trị mặc định nếu gói/công cụ hỗ trợ chưa được cài. Khi logic phụ thuộc một fact cụ thể:

1. Kiểm tra giá trị thật bằng `ansible.builtin.setup`.
2. Dùng `default('unknown')` khi chỉ hiển thị hoặc chẩn đoán, không coi giá trị giả là profile hợp lệ.
3. Nếu fact bắt buộc nhưng thiếu, dừng bằng `assert`.
4. Xác minh dependency hoặc chọn cách phát hiện thay thế đã kiểm chứng.

## 10. Bài thực hành: chuẩn hóa Apache trên localhost

Bài này đọc facts của máy đang chạy Ansible, chọn profile và hiển thị giá trị. Nó **không cài package hoặc thay đổi service**, vì vậy có thể thực hành mà không cần server từ xa. Hệ điều hành cục bộ phải thuộc Debian hoặc RedHat family để qua assertion.

Tạo file `os-profile-demo.yml`:

```yaml
---
- name: Normalize Apache settings by OS family
  hosts: localhost
  connection: local
  gather_facts: true

  vars:
    platform_profiles:
      Debian:
        web_package_name: apache2
        web_service_name: apache2
        web_config_path: /etc/apache2/apache2.conf
      RedHat:
        web_package_name: httpd
        web_service_name: httpd
        web_config_path: /etc/httpd/conf/httpd.conf

  pre_tasks:
    - name: Show detected operating system facts
      ansible.builtin.debug:
        msg:
          - "OS family: {{ ansible_facts['os_family'] }}"
          - "Distribution: {{ ansible_facts['distribution'] }}"
          - "Major version: {{ ansible_facts['distribution_major_version'] }}"
          - "Package manager: {{ ansible_facts['pkg_mgr'] | default('unknown') }}"

    - name: Require a supported OS family
      ansible.builtin.assert:
        that:
          - "ansible_facts['os_family'] in platform_profiles"
        fail_msg: "This demonstration supports Debian and RedHat families only."

    - name: Select the OS profile
      ansible.builtin.set_fact:
        platform_profile: "{{ platform_profiles[ansible_facts['os_family']] }}"

    - name: Validate profile fields
      ansible.builtin.assert:
        that:
          - "platform_profile['web_package_name'] is string"
          - "platform_profile['web_service_name'] is string"
          - "platform_profile['web_config_path'] is string"

  tasks:
    - name: Display normalized configuration values
      ansible.builtin.debug:
        msg:
          - "Package: {{ platform_profile['web_package_name'] }}"
          - "Service: {{ platform_profile['web_service_name'] }}"
          - "Config: {{ platform_profile['web_config_path'] }}"
```

Kiểm tra cú pháp và chạy:

```bash
ansible-playbook -i 'localhost,' os-profile-demo.yml --syntax-check
ansible-playbook -i 'localhost,' os-profile-demo.yml
```

Dấu phẩy sau `localhost` tạo inventory inline. `connection: local` không cần SSH. Nếu máy cục bộ thuộc hệ điều hành không có trong mapping, assertion dừng — đó là hành vi mong đợi vì ví dụ không khai báo profile cho hệ khác.

### 10.1. Xem cả hai mapping mà không giả facts

Có thể xem các profile cùng lúc mà không giả lập fact của hệ điều hành:

```yaml
- name: Inspect platform mapping entries
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    platform_profiles:
      Debian:
        web_package_name: apache2
        web_service_name: apache2
        web_config_path: /etc/apache2/apache2.conf
      RedHat:
        web_package_name: httpd
        web_service_name: httpd
        web_config_path: /etc/httpd/conf/httpd.conf

  tasks:
    - name: Show every supported profile
      ansible.builtin.debug:
        msg: "{{ item.key }} => {{ item.value }}"
      loop: "{{ platform_profiles | ansible.builtin.dict2items }}"
```

Đây chỉ là kiểm tra dữ liệu mapping, không chứng minh package hoặc service tồn tại trên host.

### 10.2. Mở rộng sang inventory nhiều host

Inventory thực tế có thể chứa các host cùng nhóm chức năng:

```yaml
all:
  children:
    web:
      hosts:
        debian-web01:
          ansible_host: 192.0.2.31
        rhel-web01:
          ansible_host: 192.0.2.41
```

Các IP trong ví dụ thuộc dải dùng cho tài liệu, không phải máy có thể kết nối. Với hạ tầng thật, thay bằng địa chỉ hợp lệ và bảo đảm SSH/Python/quyền phù hợp.

Trước khi chạy:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml configure-web.yml --list-hosts
```

Sau khi thay `hosts: localhost` bằng `hosts: web` trong playbook dùng thật, Ansible thu thập facts từng host và chọn profile tương ứng. Hãy thử một host mỗi họ, dùng `--check --diff` nếu module hỗ trợ, xem kỹ kế hoạch thay đổi trước khi áp dụng thật.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `ansible_facts['os_family']` undefined | Tắt fact gathering hoặc chưa chạy setup | Bật `gather_facts` hoặc gọi `ansible.builtin.setup` |
| Host RedHat nhưng chọn package `apache2` | Profile nhầm family hoặc bị override | Xem facts và mapping hiệu lực |
| Cài package được nhưng service không tồn tại | Tên service khác package hoặc profile sai | Kiểm tra unit/service thực tế trên host |
| Template ghi sai vị trí | Đường dẫn khác distro/version | Xác minh profile theo facts và override |
| `pkg_mgr` không như dự kiến | Backend khác hoặc fact chưa được thu thập đúng | Xem setup facts và repository |
| Ubuntu bị xem nhầm là RedHat | Dùng nhầm fact hoặc dữ liệu tự gán | Dùng facts thật `os_family` và `distribution` |
| Profile thiếu một khóa bắt buộc | Mapping chưa đầy đủ | Dùng assert kiểm tra cấu trúc trước task thay đổi |
| Facts cũ sau khi nâng cấp OS | Fact cache chưa được làm mới | Thu thập facts mới theo chính sách |
| Module package hoạt động nhưng tên gói không tồn tại | Module package không dịch tên package | Khai báo package name theo profile |
| Chạy được trên một distro nhưng lỗi trên hệ cùng family | Chưa mô hình hóa ngoại lệ distro/version | Thêm override sau khi kiểm chứng |

Quy trình điều tra:

1. Xem facts thật bằng `ansible.builtin.setup`.
2. Kiểm tra `os_family`, `distribution`, version, `pkg_mgr` và `service_mgr`.
3. Hiển thị profile đã chọn trên host kiểm thử.
4. Xác thực profile có đủ package, service, config path và kiểu dữ liệu.
5. Kiểm tra package/service/file thực tế trên distro cụ thể.
6. Sau đó mới áp dụng trên nhóm host cần quản lý.

Không in secrets trong `debug`. Nếu profile chứa dữ liệu nhạy cảm, dùng Ansible Vault và chính sách logging phù hợp.

## 12. Nguyên tắc thiết kế cho nhiều bản phân phối

- **Dùng facts để nhận diện, không suy đoán từ hostname.** Tên máy không bảo đảm OS đang chạy.
- **Chuẩn hóa dữ liệu trước, dùng task chung sau.** Tập trung package name, service name, path và ngoại lệ trong profile.
- **Dùng abstraction vừa đủ.** `ansible.builtin.package` và `ansible.builtin.service` giảm khác biệt backend nhưng không tự chuẩn hóa tên resource.
- **Phân biệt family và distribution.** Chỉ thêm nhánh version khi có khác biệt đã kiểm chứng.
- **Fail rõ với platform chưa hỗ trợ.** Không tự chọn profile gần giống.
- **Giữ override có chủ đích.** Dùng `group_vars` cho nhóm và `host_vars` cho ngoại lệ host; tránh hard-code trong task.
- **Kiểm thử trên từng họ.** Playbook chạy trên Ubuntu không có nghĩa chạy nguyên vẹn trên mọi RHEL derivative.
- **Chốt môi trường thực thi.** Ansible, Python, collection, package manager và service manager đều ảnh hưởng kết quả.

## 13. Câu hỏi tự kiểm tra

**1. Khác nhau giữa `os_family` và `distribution` là gì?**  
`os_family` gom hệ điều hành theo họ; `distribution` cho biết tên bản phân phối cụ thể. Dùng family cho mặc định chung, distribution cho ngoại lệ.

**2. Vì sao chỉ dùng `ansible.builtin.package` chưa giải quyết mọi khác biệt Ubuntu/RHEL?**  
Module chuẩn hóa giao diện cài đặt, nhưng tên package, service và config path vẫn có thể khác.

**3. Khi nào cần `distribution_major_version`?**  
Khi package, tính năng hoặc chính sách phụ thuộc phiên bản chính; cần chuyển kiểu có chủ đích khi so sánh số học.

**4. Nếu `gather_facts: false` nhưng task đọc `ansible_facts['os_family']` thì sao?**  
Fact có thể chưa tồn tại; phải bật gathering hoặc gọi `ansible.builtin.setup` trước.

**5. `pkg_mgr: dnf` có nghĩa package chắc chắn là `httpd` không?**  
Không. `pkg_mgr` chỉ biểu thị package manager; tên package phụ thuộc distribution/repository.

**6. Vì sao cần assertion khi chưa có profile cho OS family?**  
Để dừng sớm và tránh cài package, quản lý service hoặc ghi file bằng cấu hình không tương thích.

**7. Nên đặt ngoại lệ của một server ở đâu?**  
Dùng `host_vars` nếu đó là cấu hình riêng của host; dùng profile theo distribution/version nếu đó là khác biệt của nền tảng.

**8. Fact cache có thể gây lỗi chuẩn hóa như thế nào?**  
Facts cũ sau khi nâng cấp/đổi image có thể khiến Ansible chọn profile sai; cần làm mới dữ liệu.

**9. Profile có package name đúng nhưng service name sai thì sao?**  
Cài package có thể thành công nhưng task quản lý dịch vụ thất bại. Phải xác minh cả hai.

**10. Có nên ép Windows vào profile Debian/RedHat?**  
Không. Windows có cơ chế kết nối, package, service và đường dẫn riêng; tổ chức nhánh/role tương ứng với module Windows.

## Tài liệu chính thức

- [Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html): facts, cách truy cập `ansible_facts` và fact caching.
- [Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): sử dụng `os_family`, `distribution` và version trong điều kiện.
- [ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html): thu thập facts và `gather_subset`.
- [ansible.builtin.package module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_module.html): giao diện package manager chung và lưu ý tên package có thể khác nhau.
- [ansible.builtin.service module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_module.html): quản lý service qua giao diện chung.
- [ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): xác thực profile trước task thay đổi.
- [Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): tổ chức và sử dụng biến.
- [Variable precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): thứ tự ưu tiên giữa inventory, play và extra-vars.
