# Cấu hình tham số kernel, firewall và SELinux theo phạm vi quản lý

## 1. Vì sao phải xác định phạm vi trước khi cấu hình hệ điều hành?

Tự động hóa hệ điều hành bằng Ansible thường tác động đến những thành phần có ảnh hưởng rộng: tham số kernel, bảng luật firewall, chính sách SELinux và nhãn bảo mật trên file. Một thay đổi nhỏ có thể ảnh hưởng mọi tiến trình trên máy, làm mất kết nối quản trị hoặc khiến dịch vụ không thể đọc dữ liệu dù quyền Unix đã đúng.

Vì thế, trước khi viết task, cần xác định **phần nào của hệ thống mà playbook được phép quản lý**. Ví dụ, nhóm nền tảng có thể sở hữu file cấu hình `sysctl` do mình tạo, nhưng firewall của máy chủ có thể được điều phối bởi một vai trò mạng trung tâm. Tắt SELinux để khắc phục lỗi permission cũng có thể phá vỡ chính sách bảo mật do nhóm an toàn thông tin quản lý.

Bài này tập trung vào Linux server và ba lớp:

- **Kernel parameters:** điều chỉnh hành vi kernel ở runtime và cấu hình bền vững sau reboot.
- **Firewall:** quản lý cổng, service, zone và chính sách truy cập theo đúng firewall daemon đang dùng.
- **SELinux:** giữ chế độ thực thi và policy phù hợp, quản lý boolean và nhãn file theo ngữ cảnh bảo mật.

Sau bài học, người học có thể:

1. Phân biệt cấu hình runtime với cấu hình persistent.
2. Quản lý tham số kernel bằng module `ansible.posix.sysctl`, kèm kiểm chứng giá trị hiệu lực.
3. Chọn một backend firewall phù hợp như firewalld hoặc UFW, giới hạn rule theo nguồn và tránh khóa phiên SSH.
4. Duy trì SELinux enforcing, boolean và file context bằng module thích hợp thay vì tắt cơ chế bảo vệ.
5. Phối hợp các thay đổi theo thứ tự, kiểm tra sau áp dụng, triển khai theo đợt và chuẩn bị phương án khôi phục.

**Nguyên tắc:** chỉ tự động hóa những tài nguyên đã có chủ sở hữu và hợp đồng cấu hình rõ ràng. Kernel, firewall và SELinux cần được kiểm tra như ba lớp riêng, vì một lớp cho phép lưu lượng không có nghĩa lớp khác cho phép tiến trình truy cập tài nguyên.

## 2. Bản đồ các lớp cấu hình và nguồn sự thật

```mermaid
flowchart TD
    A["Inventory + biến theo host/group"]
    B["Playbook Ansible: phạm vi host, become, serial"]
    C["Kernel parameters"]
    D["Firewall rules / zone / service"]
    E["SELinux mode / boolean / file context"]
    F["Dịch vụ và ứng dụng"]
    G["Kiểm chứng: runtime state + persistent state + health"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F --> G
```

Ba lớp có quan hệ với nhau nhưng không thay thế nhau:

| Lớp | Câu hỏi cần trả lời | Cấu hình thường gặp |
| --- | --- | --- |
| Kernel | Kernel đang dùng giá trị nào, và giá trị có còn sau reboot không? | `sysctl` runtime, file trong `/etc/sysctl.d/` |
| Firewall | Lưu lượng nào được phép đi vào/ra, trên interface và zone nào? | firewalld permanent/runtime, UFW rules |
| SELinux | Tiến trình nào được phép truy cập tài nguyên với label/type nào? | enforcing/permissive, policy boolean, file context |

**Nguồn sự thật (source of truth)** cần được thống nhất. Một tham số `net.ipv4.ip_forward` không nên vừa được Ansible ghi vào `/etc/sysctl.d/90-platform.conf`, vừa bị cloud-init hoặc một agent khác ghi ở nơi khác mà không có quy tắc precedence. Tương tự, firewall rule tạo thủ công và rule do Ansible quản lý có thể va chạm. Nếu một nhóm khác sở hữu lớp đó, hãy tích hợp qua API/hợp đồng của họ thay vì ghi đè cấu hình trực tiếp.

## 3. Xác định hệ điều hành, quyền và công cụ trước khi thay đổi

### 3.1. Kiểm tra facts và nền tảng mục tiêu

Các module và tên package khác nhau theo distribution. Hãy xác nhận hệ điều hành trước khi gọi module:

```yaml
---
- name: Kiểm tra nền tảng trước khi cấu hình hệ điều hành
  hosts: linux
  gather_facts: true
  become: true
  tasks:
    - name: Chỉ chấp nhận họ Debian hoặc RedHat trong ví dụ này
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: "Host không thuộc nền tảng đã được playbook hỗ trợ."

    - name: Ghi nhận phân phối và phiên bản
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['distribution'] }}
          {{ ansible_facts['distribution_version'] }}
```

Đây mới là kiểm tra họ hệ điều hành tổng quát; không chứng minh một phiên bản cụ thể đã hỗ trợ module/collection hoặc package mong muốn. Trước khi chạy thật, kiểm tra phiên bản `ansible-core`, collection `ansible.posix` hoặc `community.general`, package manager, systemd service và công cụ quản trị hiện diện trên managed node.

### 3.2. Tài khoản và privilege escalation

Thay tham số kernel, firewall hoặc SELinux thường cần quyền quản trị. Có thể dùng:

```yaml
- name: Cấu hình hệ điều hành
  hosts: linux
  become: true
  become_method: sudo
  become_user: root
  tasks:
    # Các task quản trị
```

`become: true` chỉ yêu cầu Ansible nâng quyền. Tài khoản kết nối phải được máy đích cho phép sudo, và thông tin xác thực (nếu cần) phải được cấp qua cơ chế bảo mật phù hợp. Không ghi mật khẩu sudo vào inventory hoặc playbook.

### 3.3. Phân chia theo distribution bằng điều kiện

Không nên chạy mọi module trên mọi Linux host:

```yaml
- name: Quản lý firewall trên RedHat có firewalld
  ansible.posix.firewalld:
    service: https
    permanent: true
    immediate: true
    state: enabled
  when: ansible_facts['os_family'] == 'RedHat'

- name: Quản lý firewall UFW trên Debian/Ubuntu
  community.general.ufw:
    rule: allow
    port: "443"
    proto: tcp
  when: ansible_facts['os_family'] == 'Debian'
```

Hai đoạn trên là **hai lựa chọn theo hệ sinh thái**, không phải hai firewall cần bật cùng lúc. Một máy Debian có thể dùng nftables hoặc firewall khác thay cho UFW; một máy RedHat cũng có thể có chính sách firewall khác firewalld. Inventory và facts chỉ giúp chọn nhánh, còn nhóm vận hành phải xác nhận backend thực tế.

## 4. Kernel parameters: runtime và persistent với sysctl

### 4.1. Hai trạng thái cần phân biệt

`sysctl` cho phép đọc và điều chỉnh các tham số kernel đang có hiệu lực. Ví dụ:

```bash
# Đọc giá trị hiện tại
sysctl net.ipv4.ip_forward

# Thay đổi runtime (chỉ là ví dụ; không áp dụng tùy tiện)
sysctl -w net.ipv4.ip_forward=1
```

Thay đổi bằng `sysctl -w` có hiệu lực ngay nhưng thông thường **không tự tồn tại sau reboot**. Để duy trì, quản lý một file dưới `/etc/sysctl.d/` hoặc vị trí cấu hình phù hợp với distribution rồi nạp lại sysctl. Một cách làm rõ ràng là dùng module `ansible.posix.sysctl` với `sysctl_file`:

```yaml
- name: Bảo đảm IPv4 forwarding theo chính sách router nội bộ
  ansible.posix.sysctl:
    name: net.ipv4.ip_forward
    value: "1"
    state: present
    sysctl_file: /etc/sysctl.d/90-platform-network.conf
    sysctl_set: true
    reload: true
```

Module quản lý dòng trong file chỉ định và có thể đặt giá trị kernel đang chạy. Trong ví dụ:

- `state: present` bảo đảm tham số có trong file cấu hình.
- `sysctl_file` chỉ định file persistent do nhóm nền tảng sở hữu.
- `sysctl_set: true` yêu cầu cập nhật giá trị runtime.
- `reload: true` yêu cầu nạp lại các thiết lập sysctl sau thay đổi theo hành vi của module.

`net.ipv4.ip_forward=1` thay đổi hành vi định tuyến IPv4; chỉ dùng khi máy thực sự cần chuyển tiếp gói tin (router, gateway, một số node mạng). Bật nó trên máy ứng dụng thông thường có thể mở thêm đường lưu lượng mà nhóm vận hành không dự kiến.

### 4.2. Quản lý nhiều tham số và validate input

Có thể quản lý nhiều tham số trong các task tách biệt để biết rõ task nào tạo thay đổi:

```yaml
- name: Áp dụng giới hạn socket backlog đã được duyệt
  ansible.posix.sysctl:
    name: net.core.somaxconn
    value: "4096"
    state: present
    sysctl_file: /etc/sysctl.d/90-platform-performance.conf
    sysctl_set: true
    reload: true
```

`net.core.somaxconn` giới hạn backlog của socket listen ở tầng kernel; giá trị hữu ích phụ thuộc ứng dụng, load balancer và giới hạn hệ thống. Không nên sao chép một con số benchmark thành chuẩn chung cho mọi host.

Với biến nhập từ inventory, nên xác minh miền giá trị trước khi ghi:

```yaml
- name: Kiểm tra tham số cổng backlog trước khi dùng
  ansible.builtin.assert:
    that:
      - kernel_somaxconn is integer
      - kernel_somaxconn >= 128
      - kernel_somaxconn <= 65535
    fail_msg: "kernel_somaxconn không nằm trong miền được phê duyệt."

- name: Ghi tham số backlog
  ansible.posix.sysctl:
    name: net.core.somaxconn
    value: "{{ kernel_somaxconn }}"
    state: present
    sysctl_file: /etc/sysctl.d/90-platform-performance.conf
    sysctl_set: true
    reload: true
```

Các giới hạn trong `assert` là chính sách minh họa của nhóm, không phải miền giá trị tổng quát bắt buộc của kernel. Với từng tham số thật, hãy tra tài liệu kernel/distribution và xác nhận đơn vị, miền, tác động.

### 4.3. Xác minh trạng thái đang chạy và sau reboot

Sau khi Ansible chạy thành công, kiểm tra riêng hai lớp:

```yaml
- name: Đọc tham số kernel có hiệu lực
  ansible.builtin.command: sysctl -n net.ipv4.ip_forward
  register: ip_forward_runtime
  changed_when: false

- name: Đọc giá trị runtime phải khớp mong muốn
  ansible.builtin.assert:
    that:
      - ip_forward_runtime.stdout | trim == '1'

- name: Kiểm tra dòng cấu hình persistent
  ansible.builtin.command: grep -E '^[[:space:]]*net\.ipv4\.ip_forward[[:space:]]*=' /etc/sysctl.d/90-platform-network.conf
  register: ip_forward_file
  changed_when: false
  failed_when: ip_forward_file.rc != 0
```

Kiểm tra file xác nhận có cấu hình dự kiến tại đúng nơi; nó không chứng minh không có file khác ghi đè khi khởi động. Muốn kiểm tra persistence, cần kiểm thử reboot trong môi trường lab/đợt bảo trì, sau đó xác nhận runtime và thứ tự nạp file sysctl của distribution. Tham số có thể bị dịch vụ hoặc script khởi động sửa lại.

## 5. Firewall: chọn đúng backend và giới hạn rule

### 5.1. Firewall runtime và permanent

Firewall có thể quản lý trạng thái hiện tại và trạng thái sẽ tồn tại sau reload/reboot. Với firewalld:

- **Runtime configuration:** luật hiện có trong daemon đang chạy.
- **Permanent configuration:** luật lưu trong cấu hình firewalld để dùng sau reload/restart.

Nếu chỉ sửa runtime, rule có thể mất khi reload. Nếu chỉ sửa permanent, rule có thể chưa có hiệu lực cho đến khi reload. Module `ansible.posix.firewalld` cho phép quản lý hai trạng thái theo các tham số `immediate` và `permanent`.

### 5.2. Ví dụ mở HTTPS bằng firewalld

Ví dụ này giả định host RedHat-like đã dùng firewalld, zone đang áp dụng là `public` và nhóm nền tảng cho phép HTTPS từ các nguồn phù hợp:

```yaml
- name: Đảm bảo firewalld đang hoạt động
  ansible.builtin.service:
    name: firewalld
    state: started
    enabled: true

- name: Cho phép HTTPS trong zone public
  ansible.posix.firewalld:
    service: https
    zone: public
    state: enabled
    permanent: true
    immediate: true
```

Task đầu bảo đảm daemon chạy. Task sau cập nhật cả runtime và permanent state theo cấu hình zone đã chọn. Tên zone phải tương ứng với zone thực sự gắn vào interface/source của host; cấu hình `public` trong ví dụ không phải mặc định an toàn cho mọi server.

Nếu chỉ cần mở cho một subnet quản trị, dùng rule giới hạn nguồn (ví dụ rich rule phù hợp phiên bản firewalld) thay vì mở toàn mạng. Hãy xác nhận cấu trúc rule và thứ tự ưu tiên với chính sách mạng trước khi triển khai.

### 5.3. UFW trên Debian/Ubuntu

Nếu môi trường sử dụng UFW và module `community.general.ufw`, có thể khai báo rule như sau:

```yaml
- name: Cho phép SSH từ subnet quản trị
  community.general.ufw:
    rule: allow
    from_ip: 10.20.0.0/16
    to_port: "22"
    proto: tcp

- name: Cho phép HTTPS
  community.general.ufw:
    rule: allow
    port: "443"
    proto: tcp
```

Ví dụ trên giới hạn SSH vào subnet quản trị thay vì cho phép từ mọi nguồn. Nếu định bật UFW trên máy từ xa, **phải bảo đảm rule SSH cần thiết được cài trước**, xác nhận session đang dùng thuộc nguồn được phép và có console/out-of-band access hoặc cơ chế khôi phục. Kích hoạt firewall sai có thể cắt chính phiên Ansible/SSH.

### 5.4. Không quản lý hai firewall chồng lấn

Trước khi thay đổi, xác định máy đang dùng firewalld, UFW, nftables, iptables hoặc một agent quản lý network policy khác. Không để nhiều công cụ cùng chỉnh một ruleset mà không có hợp đồng. Một số distribution dùng nftables làm backend phía dưới firewalld/UFW; điều đó không có nghĩa nên đồng thời gọi tất cả công cụ để thay đổi.

### 5.5. Kiểm chứng firewall

Với firewalld:

```yaml
- name: Xem zone và service đã cấu hình
  ansible.builtin.command: firewall-cmd --zone=public --list-all
  register: firewalld_public
  changed_when: false

- name: Kiểm tra HTTPS hiện diện trong zone
  ansible.builtin.assert:
    that:
      - "'https' in firewalld_public.stdout"
```

Với UFW:

```yaml
- name: Xem trạng thái và numbered rules
  ansible.builtin.command: ufw status numbered
  register: ufw_status
  changed_when: false
```

Kiểm tra command output là một bước xác minh, nhưng kiểm thử thực tế còn phải đến từ **nguồn mạng dự kiến**. Firewall có thể cho phép port tại host nhưng security group/cloud firewall hoặc network ACL bên ngoài vẫn chặn; ngược lại, host firewall có thể không chặn nhưng dịch vụ chưa listen.

## 6. SELinux: giữ enforcement và điều chỉnh policy đúng cách

### 6.1. Chế độ SELinux

SELinux là hệ thống kiểm soát truy cập bắt buộc (MAC), bổ sung cho permission Unix. Trên hệ thống hỗ trợ SELinux, ba trạng thái thường gặp:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `enforcing` | Policy được áp dụng; thao tác vi phạm bị chặn và có thể ghi audit event |
| `permissive` | Policy được đánh giá và ghi nhận vi phạm, nhưng không chặn theo cách enforcing |
| `disabled` | SELinux không hoạt động; thay đổi trạng thái có thể yêu cầu cấu hình boot và reboot |

Trong hệ thống production, mục tiêu phổ biến là **enforcing**. Nếu ứng dụng lỗi vì SELinux, cần tìm nguyên nhân qua audit log, kiểm tra label và policy rồi cấp đúng quyền. Không nên phản xạ bằng cách chuyển toàn máy sang `permissive` hoặc `disabled` để “chạy cho được”.

### 6.2. Duy trì enforcing bằng module ansible.posix.selinux

`ansible.posix.selinux` quản lý chế độ SELinux và policy:

```yaml
- name: Duy trì SELinux enforcing với targeted policy
  ansible.posix.selinux:
    policy: targeted
    state: enforcing
```

Ví dụ giả định distribution dùng policy `targeted` và đã cài đủ thành phần SELinux. Việc đổi từ disabled sang enabled có thể cần reboot và có thể yêu cầu relabel filesystem; module có thể báo cần khởi động lại hoặc không thể hoàn tất ngay ở runtime tùy trạng thái hệ thống. Không chạy thao tác enable/relabel trên diện rộng mà không có quy trình bảo trì và kiểm thử trước.

Không thể coi `state: enforcing` là thay thế cho việc thiết kế policy phù hợp. Nếu service bị chặn, kiểm tra log AVC:

```bash
getenforce
sestatus
ausearch -m AVC -ts recent
```

`ausearch` cần auditd/audit log hoạt động và đủ quyền đọc. Dữ liệu log có thể chứa đường dẫn, tên user và thông tin nội bộ; chỉ chia sẻ ở nơi được phép.

### 6.3. Boolean: bật đúng quyền truy cập được policy hỗ trợ

SELinux boolean cho phép bật/tắt một số hành vi của policy đã được định nghĩa. Ví dụ web server cần kết nối tới backend qua network; nếu policy cung cấp boolean phù hợp, có thể cấu hình:

```yaml
- name: Cho phép httpd khởi tạo kết nối mạng theo policy
  ansible.posix.seboolean:
    name: httpd_can_network_connect
    state: true
    persistent: true
```

`persistent: true` yêu cầu lưu giá trị để tồn tại qua reboot (thông qua cơ chế SELinux boolean persistent). Tên boolean và hậu quả phụ thuộc policy/module version; phải xác nhận bằng công cụ/tài liệu trên distribution. Chỉ bật boolean cần thiết, tránh bật tất cả quyền mạng hoặc quyền ghi chỉ vì ứng dụng báo permission denied.

### 6.4. File context: sửa nhãn thay vì chmod quá rộng

Một ứng dụng web có thể cần đọc nội dung từ `/srv/www`. Dù owner/mode Unix cho phép, SELinux vẫn có thể chặn nếu file type không phù hợp. Thay vì vô hiệu hóa SELinux, quản lý mapping file context và áp nhãn:

```yaml
- name: Đặt SELinux file context cho nội dung web tùy chỉnh
  ansible.posix.sefcontext:
    target: '/srv/www(/.*)?'
    setype: httpd_sys_content_t
    state: present

- name: Áp file context đã khai báo vào filesystem hiện có
  ansible.builtin.command: restorecon -irv /srv/www
  register: restorecon_result
  changed_when: restorecon_result.stdout | length > 0
```

`ansible.posix.sefcontext` quản lý quy tắc persistent (tương đương phần mapping của `semanage fcontext`); `restorecon` áp lại label theo policy lên các file hiện hữu. Đường dẫn và type `httpd_sys_content_t` chỉ phù hợp ví dụ web content đọc bởi httpd. Nội dung cần ghi có thể cần type khác được policy hỗ trợ, không nên dùng type cho quyền đọc để thay thế nhu cầu ghi.

Lệnh `restorecon -irv` trong ví dụ lưu output để báo `changed` khi lệnh cho biết có đường dẫn được relabel. Cần xác nhận output của phiên bản công cụ trên distribution đang dùng; nếu wrapper hoặc môi trường phát ra thông tin không liên quan, hãy điều chỉnh điều kiện thay đổi theo output thực tế. Với hệ thống lớn, có thể kiểm tra label trước khi restore hoặc dùng cơ chế quản lý phù hợp với phiên bản collection và quy trình của tổ chức. Quan trọng là **mapping persistent và label hiện tại là hai trạng thái riêng**: thêm mapping không tự bảo đảm mọi file hiện có đã được relabel ngay.

### 6.5. Xác minh SELinux

```yaml
- name: Đọc trạng thái SELinux
  ansible.builtin.command: getenforce
  register: selinux_mode
  changed_when: false

- name: Xác nhận enforcing
  ansible.builtin.assert:
    that:
      - selinux_mode.stdout | trim == 'Enforcing'

- name: Xem nhãn trên thư mục web
  ansible.builtin.command: ls -Zd /srv/www
  register: web_context
  changed_when: false
```

Kết quả `getenforce` xác nhận mode runtime. Để xác nhận rule file context persistent, dùng `semanage fcontext -l` hoặc kiểm tra bằng module/nguồn cấu hình; để xác nhận label hiện tại, dùng `ls -Z`. Hai kết quả không thay thế nhau. Nếu file context mapping đúng nhưng label cũ, chạy `restorecon` trong phạm vi được phép.

## 7. Playbook mẫu phối hợp ba lớp

Ví dụ sau cho một nhóm máy web trên distribution RedHat-like dùng firewalld và SELinux. Chỉ áp dụng khi nhóm nền tảng đã xác nhận yêu cầu IPv4 forwarding, firewall zone, policy SELinux và đường dẫn dữ liệu. Với web server thông thường không làm routing, hãy bỏ task `ip_forward`.

```yaml
---
- name: Thiết lập baseline OS cho web nodes RedHat-like
  hosts: web_redhat
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Xác nhận distribution được hỗ trợ
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'RedHat'

  tasks:
    - name: Đặt kernel parameter nếu node có chức năng routing được duyệt
      ansible.posix.sysctl:
        name: net.ipv4.ip_forward
        value: "1"
        state: present
        sysctl_file: /etc/sysctl.d/90-platform-network.conf
        sysctl_set: true
        reload: true
      when: enable_ipv4_forwarding | default(false) | bool

    - name: Đảm bảo firewalld đang chạy
      ansible.builtin.service:
        name: firewalld
        state: started
        enabled: true

    - name: Cho phép HTTPS ở zone đã thống nhất
      ansible.posix.firewalld:
        service: https
        zone: "{{ firewalld_zone | default('public') }}"
        state: enabled
        permanent: true
        immediate: true

    - name: Duy trì SELinux enforcing
      ansible.posix.selinux:
        policy: targeted
        state: enforcing

    - name: Kiểm tra trạng thái SELinux runtime
      ansible.builtin.command: getenforce
      register: current_selinux
      changed_when: false

    - name: Bảo đảm chế độ SELinux đã đạt yêu cầu
      ansible.builtin.assert:
        that:
          - current_selinux.stdout | trim == 'Enforcing'

    - name: Kiểm tra firewall service HTTPS đã hiện diện
      ansible.builtin.command: "firewall-cmd --zone={{ firewalld_zone | default('public') }} --query-service=https"
      register: https_rule
      changed_when: false
      failed_when: https_rule.rc != 0
```

Play mẫu dùng `serial: 1` để xử lý từng host theo đợt một máy, hạn chế phạm vi thay đổi đồng thời. Tuy nhiên, playbook này **chưa phải baseline dùng chung cho mọi môi trường**:

- Không bật forwarding trên mọi web node nếu chức năng routing không được duyệt.
- `public` không mặc nhiên là zone đúng; zone cần khớp interface/source thực tế.
- Module SELinux có thể yêu cầu reboot khi hệ thống đang disabled; phải lên kế hoạch trước.
- Cài collection `ansible.posix` và đáp ứng dependencies trên control node.
- Không có thao tác mở SSH trong ví dụ vì giả định rule SSH đã tồn tại và được quản lý ở nơi khác. Trước khi thay firewall production, xác minh rule quản trị.

## 8. Triển khai an toàn: kiểm tra, batch và rollback

### 8.1. Trình tự nên áp dụng

1. **Xác nhận chủ sở hữu:** nhóm nền tảng, mạng, bảo mật và ứng dụng thống nhất ai quản lý từng file/service/ruleset.
2. **Thu thập trạng thái ban đầu:** facts hệ điều hành, mode SELinux, sysctl hiện tại, firewall daemon/zone/rules và dịch vụ đang listen.
3. **Validate đầu vào:** kiểm tra miền tham số kernel, zone/service/port, boolean và file context type.
4. **Xem trước:** kiểm tra inventory/host list, cú pháp playbook, `--check --diff` với các module hỗ trợ. Một số thao tác có điều kiện runtime hoặc không hỗ trợ check mode; cần hiểu kết quả mô phỏng.
5. **Thử một host đại diện:** xác nhận console/OOB access, backup cấu hình và phương án khôi phục trước khi đổi firewall, kernel hoặc SELinux.
6. **Triển khai theo đợt:** dùng `serial` hoặc `--limit` để giảm blast radius, theo dõi từng host trước khi tiếp tục.
7. **Xác minh hai trạng thái:** runtime và persistent. Test kết nối/health check từ đúng nguồn, kiểm tra audit/log SELinux, và thử qua reboot ở môi trường/phạm vi bảo trì phù hợp.

### 8.2. Những thay đổi có thể làm mất khả năng quản trị

| Thay đổi | Rủi ro | Biện pháp giảm thiểu |
| --- | --- | --- |
| Firewall bật default deny hoặc xóa rule SSH | Mất phiên điều khiển/không kết nối lại được | Cho phép đúng nguồn quản trị trước, dùng console/OOB, thay theo batch |
| Thay network sysctl | Thay đổi routing/forwarding, kết nối hoặc hiệu năng | Chỉ bật tham số theo vai trò máy, đo trước/sau |
| Chuyển SELinux mode từ disabled sang enabled | Cần reboot/relabel, dịch vụ có thể lỗi context | Lab, backup, xác minh policy và kế hoạch khôi phục |
| Đổi file context/boolean sai | Ứng dụng bị chặn hoặc được cấp quyền quá rộng | Phân tích AVC, cấp đúng type/boolean, kiểm tra theo application |
| Hai agent cùng sửa sysctl/firewall | Trạng thái dao động, khó truy vết | Một nguồn sự thật, loại bỏ ownership chồng lấn |

Rollback nên dựa trên file cấu hình được quản lý, bản backup có thời hạn, giá trị runtime trước thay đổi và cách khôi phục riêng của từng backend. `backup: true` hoặc một bản sao file không hoàn tác được rule firewall, sysctl runtime và SELinux boolean nếu những trạng thái đó đã thay đổi ở nơi khác.

## 9. Chẩn đoán theo lớp

| Triệu chứng | Lớp nghi vấn | Cách kiểm tra |
| --- | --- | --- |
| Kernel value đúng trước reboot, sai sau reboot | Persistent sysctl | Kiểm tra file trong `/etc/sysctl.d`, thứ tự nạp, cloud-init và agent ghi đè |
| `sysctl` file đúng nhưng runtime sai | Runtime kernel | `sysctl -n <key>`, quyền, reload và module result |
| Port không truy cập được từ bên ngoài | Firewall/network/service | Host firewall, zone/interface, cloud security group, route và service listen |
| Firewalld rule hiển thị nhưng traffic vẫn bị chặn | Zone/source hoặc lớp firewall khác | Interface-zone mapping, rich rules, upstream firewall và packet path |
| UFW vừa bật thì SSH mất | Rule quản trị/nguồn sai | Console/OOB, status numbered, chính sách remote access |
| File readable theo mode Unix nhưng app bị SELinux AVC | SELinux context/policy | `ausearch -m AVC`, `ls -Z`, `matchpathcon`, file context mapping |
| SELinux boolean bật nhưng không hết lỗi | Boolean không đúng hoặc lỗi khác | Audit AVC cụ thể, policy/module, Unix permissions và service logs |
| Mapping `semanage fcontext` đúng nhưng file vẫn label cũ | Chưa restorecon hoặc path không khớp | `semanage fcontext -l` và `restorecon -n -v` trước khi áp dụng |
| Ansible đổi giá trị lại mỗi lần | Writer khác hoặc regex/file ownership không thống nhất | Truy nguồn cloud-init, package, agent, role khác hoặc script khởi động |

Không dùng `setenforce 0` hay tắt firewall như một cách chẩn đoán mặc định. Nếu cần một thử nghiệm tạm thời trong lab, phải hiểu rõ phạm vi, thời gian, quyền phê duyệt và cách khôi phục. Trên production, ưu tiên log, audit, query trạng thái và tái hiện có kiểm soát.

## 10. Bài tập tự kiểm tra

**Câu 1.** Một server web thông thường không thực hiện routing. Vì sao không nên bật `net.ipv4.ip_forward=1` chỉ vì thấy nhiều tutorial đặt giá trị đó?

**Câu 2.** Task `ansible.posix.sysctl` ghi cấu hình vào `/etc/sysctl.d/90-platform-network.conf` nhưng runtime vẫn cũ. Hãy liệt kê các trạng thái và bước kiểm tra cần phân biệt.

**Câu 3.** Một nhóm định bật UFW qua Ansible trên máy từ xa. Điều gì phải được bảo đảm trước khi bật firewall để tránh khóa kênh quản trị?

**Câu 4.** Ứng dụng có quyền Unix đọc `/srv/www/index.html` nhưng log SELinux ghi AVC denial. Vì sao tăng chmod thành `0777` không giải quyết đúng nguyên nhân?

**Câu 5.** `ansible.posix.sefcontext` đã thêm mapping nhưng `ls -Z` vẫn cho thấy nhãn cũ. Bước nào cần thực hiện và vì sao mapping persistent khác label trên file hiện hữu?

**Câu 6.** Vì sao không nên để Ansible, cloud-init và một agent khác cùng ghi tham số kernel hoặc firewall mà không có hợp đồng ownership?

**Câu 7.** Trong một play dùng `serial: 1`, điều đó giảm rủi ro thế nào và vẫn còn giới hạn gì khi firewall sai khiến một host mất kết nối?

**Gợi ý đáp án:** (1) Forwarding thay đổi vai trò mạng và có thể mở đường chuyển tiếp ngoài ý muốn; chỉ bật khi kiến trúc yêu cầu. (2) Tách runtime value, persistent file, thứ tự nạp và writer khác; kiểm tra `sysctl -n`, file, reload/log. (3) Cho phép SSH từ đúng nguồn trước, xác minh session/console/OOB và thử một host. (4) SELinux MAC độc lập với DAC Unix; cần sửa file context/policy đúng. (5) Chạy `restorecon` trên phạm vi được phê duyệt, vì mapping quy định label mong đợi nhưng không tự relabel mọi inode đã tồn tại. (6) Writer có thể ghi đè nhau, tạo drift và trạng thái không dự đoán được. (7) Một host được xử lý mỗi đợt và có thể dừng/đánh giá trước đợt kế; nhưng host vừa mất kết nối vẫn cần OOB hoặc quy trình cứu hộ.

## Tài liệu tham khảo

- [Ansible — ansible.posix.sysctl module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/sysctl_module.html)
- [Ansible — ansible.posix.firewalld module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/firewalld_module.html)
- [Ansible — community.general.ufw module](https://docs.ansible.com/projects/ansible/latest/collections/community/general/ufw_module.html)
- [Ansible — ansible.posix.selinux module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/selinux_module.html)
- [Ansible — ansible.posix.seboolean module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/seboolean_module.html)
- [Ansible — ansible.posix.sefcontext module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/sefcontext_module.html)
- [Ansible — Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
