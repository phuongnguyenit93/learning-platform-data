# Quản lý bản vá, kiểm toán thay đổi và thu hồi quyền tự động hóa

Tự động hóa cấu hình hạ tầng bằng Ansible giúp quản lý nhiều máy nhất quán, nhưng cũng tạo ra một khả năng tác động lớn: một playbook chạy bằng tài khoản có đặc quyền có thể cài bản vá, khởi động lại dịch vụ hoặc thay đổi quyền truy cập trên hàng trăm máy. Nếu thiếu quy trình bảo mật, chính khả năng tự động hóa ấy có thể biến một thay đổi nhỏ thành gián đoạn diện rộng hoặc khiến quyền truy cập cũ tiếp tục tồn tại sau khi người dùng rời nhóm.

Bài thuộc chương **Bảo mật** của lộ trình Ansible. Nội dung kết nối inventory, kết nối, playbook, modules, biến Jinja2, roles/collections, Ansible Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy một cách nhất quán. Trọng tâm gồm ba năng lực bổ sung cho nhau: **quản lý bản vá có kiểm soát**, **kiểm toán và truy vết thay đổi**, **thu hồi quyền tự động hóa khi không còn cần thiết**.

> **Nguyên tắc xuyên suốt:** Có quyền chạy Ansible không có nghĩa được phép thay đổi mọi host. Mỗi lần vá lỗi hoặc thu hồi quyền cần xác định **phạm vi, sự phê duyệt, thời điểm, người chịu trách nhiệm, bằng chứng thực thi và cách khôi phục**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết kế chu trình vá lỗi từ kiểm kê, đánh giá rủi ro đến phê duyệt, triển khai theo đợt và xác minh.
- Phân biệt cập nhật package thông thường, cập nhật được đánh dấu bảo mật và cài bản vá Windows theo danh mục.
- Viết playbook vá Debian/Ubuntu, hệ dùng DNF và Windows với cơ chế kiểm soát phạm vi, xác thực điều kiện và reboot thích hợp.
- Hiểu giới hạn của `--syntax-check`, `--check --diff`, `serial` và việc chỉ dựa vào trạng thái `changed`.
- Thu thập chuỗi bằng chứng **Git/PR → phiên bản playbook/EE → AWX job → task/host → trạng thái sau triển khai**.
- Bảo vệ log, Vault secrets và thông tin nhạy cảm trong kiểm toán.
- Liệt kê các loại quyền cần thu hồi: RBAC trong AWX, API tokens, CI credentials, SSH keys, `sudo`, Vault password và quyền ở secret manager.
- Thu hồi khóa SSH cụ thể bằng Ansible mà không vô tình xóa khóa quản trị khác.
- Thiết kế quy trình khẩn cấp khi tài khoản tự động hóa bị lộ hoặc không còn được phép hoạt động.

## 2. Ba trụ cột liên quan thế nào?

```mermaid
flowchart LR
    A["Nguồn cấu hình mong muốn<br/>Git + PR + inventory"] --> B["Phê duyệt thay đổi"]
    B --> C["Ansible áp dụng bản vá<br/>theo phạm vi/đợt"]
    C --> D["Xác minh phiên bản,<br/>dịch vụ và sức khỏe"]
    D --> E["Bằng chứng kiểm toán<br/>job ID + revision + kết quả"]
    E --> F["Rà soát quyền định kỳ<br/>và thu hồi quyền dư"]
    F --> A
```

| Trụ cột | Câu hỏi trọng tâm | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Patch management** | Máy nào có lỗ hổng, bản vá nào được áp dụng, khi nào, với tác động gì? | Lỗ hổng tồn đọng hoặc downtime do vá đồng loạt |
| **Change audit** | Ai yêu cầu, ai phê duyệt, phiên bản mã nào đã chạy, host/task nào đổi? | Không thể giải thích hoặc điều tra một sự cố |
| **Access revocation** | Ai/công cụ nào vẫn có thể khởi chạy và thực thi automation? | Tài khoản cũ hoặc token bị lộ vẫn có thể tác động hạ tầng |

Ba quy trình không đồng nghĩa: **vá thành công không chứng minh hệ thống hết mọi lỗ hổng**; **job có log không chứng minh quyền truy cập tối thiểu**; **xóa một API token không bảo đảm các khóa SSH và credentials khác đã mất hiệu lực**.

## 3. Xác định phạm vi và trách nhiệm trước khi vá

Một kế hoạch vá lỗi cần có bản kê đối tượng:

- **Asset:** hostname, nhóm inventory, môi trường, OS và phiên bản, ứng dụng/dịch vụ, chủ sở hữu.
- **Phơi nhiễm:** máy có Internet, dịch vụ quan trọng, dữ liệu nhạy cảm, phụ thuộc vào load balancer/database.
- **Bản vá:** advisory/CVE hoặc KB, mức độ nghiêm trọng, package và phiên bản dự kiến sau vá.
- **Điều kiện:** repository/WSUS, kết nối, quyền nâng cấp, dung lượng, snapshot/backup, cửa sổ bảo trì.
- **Tổ chức:** người đề xuất, reviewer, người phê duyệt, người theo dõi khi triển khai và người có quyền rollback.

Đừng suy ra rằng vì một CVE nghiêm trọng nên **mọi host đều cần đúng một phiên bản package**. Khả năng ảnh hưởng phụ thuộc bản phát hành OS, tính năng đã bật, backport của vendor và môi trường ứng dụng. Hãy đối chiếu advisory của nhà cung cấp và kết quả quét lỗ hổng được phê duyệt.

### Tách inventory theo môi trường và loại OS

```text
ansible-security/
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       ├── debian_patch.yml
│   │       ├── rhel_patch.yml
│   │       └── windows_patch.yml
│   └── production/
│       └── hosts.yml
├── playbooks/
│   ├── patch-debian.yml
│   ├── patch-rhel.yml
│   ├── patch-windows.yml
│   └── revoke-ssh-key.yml
└── collections/
    └── requirements.yml
```

Đây là cấu trúc minh họa. Sử dụng **inventory staging thật thuộc quyền kiểm soát của nhóm** khi thực hành. Nếu đặt nhóm `debian_patch`, `rhel_patch`, `windows_patch` ở inventory, hãy bảo đảm chúng phản ánh OS của host và có owner; tên nhóm tự đặt không khiến Ansible tự nhận dạng OS.

Ví dụ `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    debian_patch:
      hosts:
        ubuntu-lab-01:
          ansible_host: 192.0.2.10
    rhel_patch:
      hosts:
        rhel-lab-01:
          ansible_host: 192.0.2.20
    windows_patch:
      hosts:
        win-lab-01:
          ansible_host: 192.0.2.30
```

Các địa chỉ `192.0.2.x` dành cho tài liệu, **không phải máy thật có thể kết nối**. Với Windows, còn phải khai báo `ansible_connection: ansible.builtin.winrm` hoặc `psrp` cùng giao thức, tài khoản và yêu cầu bảo mật riêng; không dùng cấu hình SSH Linux cho Windows một cách máy móc.

## 4. Chu trình quản lý bản vá có kiểm soát

Một chu trình đầy đủ gồm:

1. **Discover:** kiểm kê máy, phiên bản OS và các package/bản vá cần thiết.
2. **Assess:** xác định CVE/KB, mức độ ưu tiên, rủi ro tương thích và phạm vi ảnh hưởng.
3. **Plan:** chọn package/bản vá, phiên bản mục tiêu, danh sách host, cửa sổ bảo trì, điều kiện dừng và phục hồi.
4. **Review:** đưa playbook, inventory, biến và kế hoạch thay đổi lên Git/PR; kiểm tra chính sách phê duyệt.
5. **Preflight:** lint, syntax, xác nhận hosts, kiểm tra kết nối và dùng check mode ở nơi hỗ trợ.
6. **Pilot:** vá máy thử nghiệm/canary, đo health checks, logs, metrics.
7. **Rollout:** chạy theo đợt `serial` hoặc giới hạn host, theo dõi từng batch.
8. **Verify:** xác minh phiên bản/package, reboot status, trạng thái dịch vụ và kết quả quét lỗ hổng.
9. **Record:** lưu job ID, phiên bản mã/config, gói đã đổi, host, thời điểm, kết quả và sai lệch.
10. **Close:** cập nhật change ticket, xử lý host thất bại, theo dõi exception và thu hồi quyền tạm thời.

**Không có một “lệnh vá tất cả” an toàn cho mọi loại host.** Dịch vụ có state như database, firewall, switch hoặc cluster có quorum đòi hỏi trình tự nâng cấp và rollback phù hợp với nền tảng. Một playbook dùng `serial: 1` mới chỉ hạn chế số host được chạy một lúc; nó chưa tự hiểu cân bằng tải, quorum hay khả năng phục hồi ứng dụng.

## 5. Kiểm kê và đánh giá trước khi áp dụng bản vá

Trước khi thực thi thay đổi, có thể thu thập thông tin với các module:

```yaml
---
- name: Kiểm kê package và hệ điều hành Linux
  hosts: linux_patch_candidates
  gather_facts: true
  tasks:
    - name: Thu thập thông tin package đã cài
      ansible.builtin.package_facts:
        manager: auto

    - name: Báo loại hệ điều hành và số package đã được nhận diện
      ansible.builtin.debug:
        msg:
          - "OS={{ ansible_facts.distribution }} {{ ansible_facts.distribution_version }}"
          - "Packages discovered={{ ansible_facts.packages | length }}"
```

Inventory thử nghiệm phải có nhóm `linux_patch_candidates` nếu dùng ví dụ này. `package_facts` thu thập **các package đã cài**, không tự khẳng định package nào dễ bị tấn công hoặc bản vá nào bắt buộc. Dữ liệu package và versions là tài sản nội bộ cần kiểm soát quyền xem.

Việc đánh giá bản vá phải dựa thêm trên:

- Security advisories của distro/vendor và scanner được tổ chức chấp thuận.
- Mức độ và khả năng khai thác, bao gồm host có phơi nhiễm Internet không.
- Các gói bị hold, pin hoặc chính sách repository.
- Kết quả preflight khả năng tương thích và kế hoạch kiểm thử sau cập nhật.

Không đặt `security: true` cho APT với giả định nó giống DNF: các module và package manager có cơ chế lọc bản vá khác nhau.

## 6. Debian/Ubuntu: cập nhật package với `ansible.builtin.apt`

Đối với Debian/Ubuntu, `ansible.builtin.apt` quản lý package và repository cache. Một thay đổi **thu hẹp phạm vi** hơn nâng cấp toàn bộ hệ điều hành có thể là cập nhật danh sách package được phê duyệt:

```yaml
---
- name: Cập nhật package đã được phê duyệt trên Debian/Ubuntu
  hosts: debian_patch
  become: true
  gather_facts: true
  serial: 1
  max_fail_percentage: 0

  vars:
    patch_approved: false
    patch_packages:
      - openssl
      - openssh-server

  pre_tasks:
    - name: Xác nhận đúng hệ OS và có phê duyệt thay đổi
      ansible.builtin.assert:
        that:
          - ansible_facts.os_family == "Debian"
          - patch_approved | bool
        fail_msg: "Chỉ chạy trên Debian/Ubuntu sau khi phê duyệt."

  tasks:
    - name: Cập nhật các package trong phạm vi
      ansible.builtin.apt:
        name: "{{ patch_packages }}"
        state: latest
        update_cache: true
        cache_valid_time: 3600
      register: apt_patch_result

    - name: Kiểm tra dấu hiệu hệ thống yêu cầu reboot
      ansible.builtin.stat:
        path: /var/run/reboot-required
      register: reboot_required_file

    - name: In trạng thái tóm tắt không chứa bí mật
      ansible.builtin.debug:
        msg:
          - "Patch task changed={{ apt_patch_result.changed }}"
          - "Reboot marker exists={{ reboot_required_file.stat.exists }}"
```

### Cách đọc playbook

- `hosts: debian_patch` giới hạn nhóm inventory; `serial: 1` xử lý từng host.
- `max_fail_percentage: 0` yêu cầu dừng khi batch có host thất bại, không thay cho runbook xử lý host đang cập nhật dở.
- `patch_approved: false` khiến ví dụ **mặc định không được phép áp dụng**. Chỉ người được ủy quyền mới cung cấp giá trị phê duyệt trong pipeline/change process; đây là cờ bảo vệ minh họa, không thay RBAC hoặc approval của tổ chức.
- `state: latest` chọn phiên bản mới nhất **theo repository đang cấu hình** cho các package nêu tên; phụ thuộc của chúng cũng có thể thay đổi.
- `update_cache` cập nhật metadata, `cache_valid_time` tránh làm mới quá thường xuyên.
- `stat` tìm dấu hiệu reboot phổ biến ở một số Debian/Ubuntu; không phải cách kiểm tra reboot áp dụng cho mọi hệ Linux và mọi loại bản vá.

**Thận trọng:** ví dụ này là cập nhật *package được chỉ định*, không bảo đảm chỉ cài bản vá bảo mật và cũng không bảo đảm xử lý hết CVE. Nếu cần `upgrade: safe`, `upgrade: full` hoặc `upgrade: dist`, hãy tìm hiểu khả năng thay đổi các package và dependency; đây là phạm vi lớn hơn và cần change approval riêng (xem tài liệu `ansible.builtin.apt` ở cuối bài).

### Khi nào reboot?

Không nên reboot mọi host vô điều kiện vì `apt_patch_result.changed` là `true`. Cần dựa vào dấu hiệu/khuyến cáo OS và yêu cầu ứng dụng. Sau khi có phê duyệt reboot riêng, một task điển hình là:

```yaml
- name: Reboot Linux khi chính sách cho phép và OS yêu cầu
  ansible.builtin.reboot:
    reboot_timeout: 1800
    post_reboot_delay: 15
  when:
    - reboot_allowed | default(false) | bool
    - reboot_required_file.stat.exists
```

Đây là **một đoạn task bổ sung**, đặt sau task `stat` trong playbook Debian; `reboot_allowed` mặc định false. Module `ansible.builtin.reboot` chờ host khởi động lại và phản hồi, nhưng **không tự chứng minh ứng dụng đã khỏe mạnh**. Cần kiểm tra service, endpoint hoặc cluster riêng sau reboot.

## 7. Hệ dùng DNF: lọc security updates

Các hệ RHEL/Rocky/AlmaLinux/Fedora hoặc distro dùng DNF có module `ansible.builtin.dnf`. Khác với APT, DNF hỗ trợ tham số `security` để lọc các advisory được đánh dấu liên quan bảo mật khi cập nhật.

```yaml
---
- name: Cập nhật security advisories theo DNF
  hosts: rhel_patch
  become: true
  gather_facts: true
  serial: 1
  max_fail_percentage: 0

  vars:
    patch_approved: false

  pre_tasks:
    - name: Chỉ chạy sau khi phê duyệt trên OS có DNF
      ansible.builtin.assert:
        that:
          - ansible_facts.pkg_mgr in ['dnf', 'dnf5']
          - patch_approved | bool
        fail_msg: "Cần OS dùng DNF và phê duyệt bản vá."

  tasks:
    - name: Cập nhật package đã cài có security advisory
      ansible.builtin.dnf:
        name: "*"
        state: latest
        security: true
        update_only: true
        update_cache: true
      register: dnf_patch_result

    - name: Tóm tắt kết quả cập nhật
      ansible.builtin.debug:
        msg: "Security patch transaction changed={{ dnf_patch_result.changed }}"
```

Lưu ý:

- `security: true` áp dụng cho `state: latest` và phụ thuộc vào **metadata/advisory của repository**. Nếu repository không cung cấp thông tin advisory chính xác, kết quả lọc có thể không phản ánh đầy đủ tình trạng bảo mật.
- `update_only: true` chỉ cập nhật các package đã cài, không chủ động cài thêm mọi package mới; việc giải quyết dependency vẫn tuân theo hành vi package manager.
- `name: "*"` có phạm vi toàn bộ package đã cài, sau đó mới được lọc theo `security`. Không dùng trên production khi chưa hiểu repository/policy.
- Đối với hệ dùng DNF5, backend và mức hỗ trợ của module cụ thể phải phù hợp với bản `ansible-core`/distro đang sử dụng. Hãy kiểm tra `ansible-doc ansible.builtin.dnf` và playbook trên lab trước.

`ansible.builtin.dnf` hỗ trợ check/diff mode cho những trường hợp được tài liệu hóa, nhưng **một kết quả mô phỏng không thay thế thử cài đặt trên một máy đại diện**; transaction thực tế vẫn có thể gặp lỗi repository, dependency, dung lượng hoặc post-install script.

## 8. Windows: tìm và cài bản vá theo danh mục

Windows dùng `ansible.windows.win_updates` từ collection `ansible.windows`. Máy đích cần được chuẩn bị WinRM/PSRP, account phù hợp và Windows Update service (bao gồm WSUS nếu tổ chức dùng server quản lý bản vá).

### Bước kiểm kê không cài đặt

```yaml
---
- name: Tìm bản vá Windows trên lab
  hosts: windows_patch
  gather_facts: false
  tasks:
    - name: Tìm security và critical updates chưa cài
      ansible.windows.win_updates:
        category_names:
          - SecurityUpdates
          - CriticalUpdates
        state: searched
      register: available_updates

    - name: Hiển thị số lượng bản vá tìm thấy
      ansible.builtin.debug:
        msg: "Updates found={{ available_updates.found_update_count }}"
```

`state: searched` chỉ tìm bản vá; đây là lựa chọn thích hợp khi lập kế hoạch. Máy được quản lý cần đúng tài khoản có quyền theo tài liệu của module, và policy Windows Update/WSUS có thể ảnh hưởng các bản vá trả về.

### Cài bản vá sau phê duyệt

```yaml
---
- name: Vá Windows theo từng host
  hosts: windows_patch
  gather_facts: false
  serial: 1
  max_fail_percentage: 0

  vars:
    patch_approved: false

  pre_tasks:
    - name: Dừng nếu thay đổi chưa được phê duyệt
      ansible.builtin.assert:
        that:
          - patch_approved | bool
        fail_msg: "Chỉ cài Windows updates sau khi phê duyệt."

  tasks:
    - name: Cài security và critical updates
      ansible.windows.win_updates:
        category_names:
          - SecurityUpdates
          - CriticalUpdates
        state: installed
        reboot: true
        reboot_timeout: 3600
      register: windows_patch_result

    - name: Kiểm tra lại khả năng chạy Windows module
      ansible.windows.win_ping:

    - name: Báo số update cài thành công
      ansible.builtin.debug:
        msg: "Updates installed={{ windows_patch_result.installed_update_count }}"
```

**Khác biệt quan trọng với Linux:** `win_updates` có thể quản lý nhiều lần reboot bên trong cùng một task khi `reboot: true`. Không cần thêm một `win_reboot` mặc định cho mọi lần cập nhật. `reboot: true` không tương thích với cách chạy async của module; một lượt vá có thể mất nhiều thời gian. Nếu `reboot: false`, module có thể trả `reboot_required` và bạn phải có quy trình reboot riêng.

Module hỗ trợ check mode, trong trường hợp đó tương đương `state: searched`, **không có nghĩa đã kiểm thử quá trình cài/reboot thật**. Hãy kiểm tra tình trạng WSUS, dung lượng, snapshot, giờ bảo trì, nghiệp vụ và thời gian hệ thống khởi động lại trên staging trước khi mở rộng.

## 9. Triển khai từng đợt, kiểm tra sức khỏe và điều kiện dừng

`serial` giúp giới hạn số host đồng thời:

```yaml
---
- name: Rollout thay đổi theo từng máy
  hosts: staging_web
  serial: 1
  max_fail_percentage: 0
  gather_facts: false

  tasks:
    - name: Kiểm tra Ansible kết nối được tới máy
      ansible.builtin.ping:

    - name: Kiểm tra health endpoint của ứng dụng qua loopback host
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: false
      register: health_result
      retries: 5
      delay: 5
      until: health_result.status == 200
      changed_when: false
```

Ví dụ này **chỉ kiểm tra hậu điều kiện**, không có task vá. Ghép nó vào một workflow/role áp dụng bản vá và health check trên host phù hợp. URL `127.0.0.1:8080/health` là placeholder giả định ứng dụng lắng nghe trong cùng host; nếu health check chỉ khả dụng từ load balancer hoặc network khác, cần đổi cách kiểm tra.

Với cluster database, control plane hoặc ứng dụng nhiều bản sao:

- Chọn batch theo **quorum và khả năng chịu lỗi**, không chỉ số lượng host.
- Rút một host khỏi load balancer nếu quy trình yêu cầu trước khi reboot.
- Chỉ đưa host trở lại phục vụ sau khi test ứng dụng/replication thành công.
- **Dừng rollout** nếu không đạt ngưỡng health, lỗi package, mất kết nối hoặc metrics xấu.
- Có snapshot/backup và phương án roll back tương thích với dữ liệu thực tế.

**Reboot thành công không chứng minh lỗ hổng đã hết.** Xác minh phiên bản package/kernel hoặc KB đã áp dụng, trạng thái dịch vụ và thông tin từ scanner/vendor sau đợt vá.

## 10. Preflight: kiểm tra thay đổi trước khi chạy

Với một PR được đề xuất, nên có các bước:

```bash
# Chạy trong repository đã chuẩn bị Ansible và inventory thật.
git diff --check
ansible-lint playbooks/patch-debian.yml

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/patch-debian.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/patch-debian.yml --list-hosts

# Chỉ mô phỏng trên host thử nghiệm khi đã xác minh logic và có quyền.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/patch-debian.yml --check --diff \
  --limit ubuntu-lab-01
```

Vì ví dụ Debian có cờ `patch_approved: false`, bước check mode sẽ **dừng tại assert** nếu chưa có giá trị được phê duyệt. Đừng bỏ assert chỉ để khiến CI xanh; xây dựng workflow kiểm tra riêng hoặc truyền **cờ chấp thuận chạy mô phỏng** trong lab được phép, và bảo đảm cờ đó không tự động kích hoạt production.

| Công cụ | Kiểm tra được | Không bảo đảm |
| --- | --- | --- |
| `git diff --check` | Một số lỗi định dạng trong diff | Bản vá an toàn hay playbook đúng logic |
| `ansible-lint` | Quy tắc chất lượng và một số lỗi cấu trúc | Dịch vụ chạy tốt sau vá |
| `--syntax-check` | Lỗi cú pháp và phân giải playbook trong phạm vi hỗ trợ | Quyền và kết nối runtime |
| `--list-hosts` | Phạm vi host theo inventory/limit | Host sẽ thật sự phản hồi khi chạy |
| `--check` | Dự đoán thay đổi từ module hỗ trợ | Cài package/reboot/health thật |
| `--diff` | Chi tiết trước/sau khi module hỗ trợ | Không phải mọi module đều có diff, có thể lộ secret |

**Cảnh báo:** task cố tình đặt `check_mode: false` có thể tác động thật dù playbook gọi với `--check`. Hãy rà soát logic trước khi mô phỏng. Khi có `register`, `when`, dependency tasks và dynamic includes, check mode có thể dự đoán khác thực tế.

## 11. Kiểm toán thay đổi cần những nguồn bằng chứng nào?

Một chuỗi kiểm toán đủ tin cậy không chỉ là file log cuối cùng:

```mermaid
flowchart LR
    R["Yêu cầu thay đổi / ticket"] --> P["Git PR<br/>review + approval"]
    P --> M["Commit SHA<br/>playbook + inventory"]
    M --> J["AWX/CI job ID<br/>actor + EE digest"]
    J --> E["Task/host events<br/>changed/failed"]
    E --> V["Phiên bản package<br/>health + scanner"]
    V --> A["Báo cáo và audit log<br/>lưu trữ đúng chính sách"]
```

| Nguồn | Cung cấp gì | Giới hạn |
| --- | --- | --- |
| Change ticket | Lý do, mức độ rủi ro, thời gian, người chịu trách nhiệm | Không xác nhận lệnh thực tế đã chạy |
| Git PR/commit | Diff của playbook, inventory và config mong muốn, reviewer | Merge không đồng nghĩa deploy |
| CI/AWX Job | ID, launch type, thời điểm, EE/runtime và kết quả | Job successful có thể thiếu kiểm tra ứng dụng |
| Task/host events | Host/task nào thay đổi, lỗi hoặc unreachable | Không phải mọi module trả danh sách package/CVE chi tiết |
| Package manager/Windows Update | Transaction, lịch sử cài package/KB | Phụ thuộc log retention của máy đích |
| Monitoring/vulnerability scanner | Health và tình trạng lỗ hổng sau vá | Scanner có thể trễ hoặc thiếu quyền/coverage |
| Activity/audit stream | Ai đổi template, credential, schedule hoặc phân quyền | Không thay cho job event của bản vá |

Ví dụ các trường tối thiểu cho một bản ghi:

```json
{
  "change_id": "CHG-EXAMPLE-001",
  "environment": "staging",
  "scope": "debian_patch",
  "source_revision": "commit-sha-placeholder",
  "execution_environment": "ee-image-digest-placeholder",
  "job_id": "example-job-id",
  "requested_by": "authorized-requester",
  "approved_by": "authorized-reviewer",
  "started_at": "2030-01-15T02:00:00Z",
  "status": "example-completed",
  "verification": "post-patch-health-and-version-check"
}
```

Đây là **schema ghi nhận minh họa**, không phải AWX API response thật. Không tạo dữ liệu giả này rồi xem là bằng chứng đã vá. Trường `source_revision`, `job_id` và kết quả xác minh phải lấy từ hệ thống thực trong từng lần chạy.

## 12. Kiểm toán bằng AWX/Automation Controller

Trong AWX, các đối tượng giúp điều tra thay đổi gồm:

- **Job Template:** thiết lập cách chạy, Project, Inventory, Credential, Execution Environment và biến.
- **Job instance:** một lần chạy cụ thể, có ID, thời gian, trạng thái, revision và thông tin launch.
- **Job stdout/events:** chi tiết plays, tasks, hosts, trạng thái `ok`, `changed`, `failed`, `unreachable`.
- **Activity Stream:** lịch sử thay đổi đối tượng quản trị AWX như Job Template, user, role, schedule hoặc credential (phạm vi và quyền xem tùy phiên bản).
- **Notification records:** thông tin đã gửi cảnh báo thành công hay chưa; đây là dữ liệu riêng với job status.

Các endpoint **đọc thông tin** thường gặp ở AWX API v2:

```text
GET /api/v2/jobs/
GET /api/v2/jobs/{id}/
GET /api/v2/jobs/{id}/stdout/?format=txt
GET /api/v2/jobs/{id}/job_events/
GET /api/v2/jobs/{id}/job_host_summaries/
GET /api/v2/activity_stream/
```

Muốn đánh giá một đợt vá, cần trả lời:

1. **Job ID nào** ứng với đợt đó và ai/điều gì launch nó?
2. **SCM revision** và EE image/digest nào được dùng? Inventory và variables nào?
3. **Những host nào** được chọn, host nào báo changed/failed/unreachable?
4. **Sau job** có health check và kiểm tra phiên bản hoặc scanner result không?
5. AWX Activity Stream có ghi thay đổi template/quyền/credentials trước khi chạy không?

Không xem `successful` là bằng chứng hoàn tất bản vá cho toàn bộ đội máy nếu một số host không thuộc inventory hoặc đã bị loại khỏi `--limit`. Hệ thống phải kiểm tra **coverage so với asset inventory** và những ngoại lệ không được vá.

### Kiểm soát log và bằng chứng

Không dán nguyên output `--diff` của config có secrets lên pull request. Dùng `no_log: true` hoặc `diff: false` khi phù hợp:

```yaml
- name: Ghi cấu hình chứa secret
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

Các tùy chọn này giúp hạn chế lộ dữ liệu từ Ansible, nhưng **không thay thế** bí mật được quản lý trong Vault/secret manager, kiểm soát artifact, hạn chế quyền đọc log, và chính sách retention.

Với log tập trung:

- Gắn metadata change ticket, commit SHA, job ID, môi trường và phiên bản EE.
- Chỉ log những dữ liệu cần thiết cho audit, tránh token, key hoặc output nhạy cảm.
- Dùng phân quyền, encryption in transit/at rest, retention và backup theo chính sách.
- Phân biệt **event của job**, **activity quản trị AWX**, **hệ điều hành** và **log ứng dụng**; một nguồn không đủ thay thế toàn bộ.

## 13. Truy xuất quyền tự động hóa: không chỉ một SSH key

Quyền chạy Ansible có thể đến từ nhiều tầng:

| Tầng | Ví dụ quyền/secret | Cần thu hồi ở đâu |
| --- | --- | --- |
| Danh tính con người | User SSO, tổ chức/team, group membership | Identity provider và AWX/Controller |
| Quyền trong AWX | Execute trên Job Template, Use trên Credential, Admin trên Inventory | RBAC/role assignments, inheritance |
| API access | OAuth token, integration token, application credential | AWX token/application quản trị |
| CI/CD | Runner identity, pipeline secret, deploy key, service connection | Hệ CI/CD và secret manager |
| SSH tới Linux | Public key trong `authorized_keys`, certificate, account | Trên managed host và CA/identity nếu áp dụng |
| Quyền nâng cấp | `sudo`/`become`, group quản trị, PAM policy | Hệ điều hành/identity service |
| Windows | Local/domain account, WinRM/PSRP rights, certificate | Windows/AD/Entra/identity service |
| Vault | Vault password, key file, password client | Secret manager, Vault ID/password lifecycle |
| Cloud/network | IAM role, API key, router account, token | Cloud IAM, thiết bị hoặc nền tảng liên quan |
| Schedule/workflow | Job Template schedule, event trigger, webhook | AWX, CI, event-driven automation |
| Execution environment | Registry pull permission, runtime service account | Registry/container runtime/automation platform |

Một người có thể bị xóa khỏi team nhưng **vẫn có quyền qua vai trò cấp Organization**, hoặc token vẫn còn hiệu lực. Tương tự, xóa thông tin credential khỏi AWX không làm public key biến mất khỏi `authorized_keys` của hàng trăm máy.

**Thu hồi quyền là một chuỗi thao tác có xác minh**, không phải một nút “Remove user” duy nhất.

## 14. Nguyên tắc thu hồi: xác định scope, vô hiệu hóa và chứng minh

Khi nhân sự rời dự án, tài khoản dịch vụ bị lộ hoặc thay CI system, quy trình nên là:

1. **Xác định danh tính:** user/service account, token IDs, SSH public key fingerprint, credential IDs, scopes.
2. **Lập bản đồ quyền:** quyền trực tiếp, quyền kế thừa qua Team/Organization, quyền trên OS, cloud, Git, secrets.
3. **Đánh giá phụ thuộc:** schedules, jobs đang chạy, pipelines, webhook, ứng dụng phụ thuộc credential.
4. **Dừng đường kích hoạt mới:** tắt/cập nhật schedule, token, CI integration theo thẩm quyền.
5. **Thu hồi từng loại quyền:** RBAC, OAuth tokens, SSH keys, sudo/WinRM, secret manager, cloud IAM.
6. **Xoay vòng bí mật:** nếu credential có thể đã bị xem/sao chép; không chỉ xóa bản lưu trong UI.
7. **Xác minh:** không thể launch job/đăng nhập bằng danh tính cũ và các dịch vụ hợp lệ vẫn hoạt động.
8. **Ghi bằng chứng:** ai phê duyệt, loại quyền, asset, thời điểm, kết quả và ngoại lệ.

**Vấn đề thời gian:** xóa token có thể ngăn request mới, nhưng không chắc dừng một job đã chạy hoặc phiên SSH đang tồn tại. Khi có dấu hiệu lộ quyền nghiêm trọng, cần quy trình xử lý sự cố: chặn phiên đang hoạt động theo chính sách, xem logs, đánh giá ảnh hưởng và khôi phục service hợp lệ.

Đừng bắt đầu thu hồi bằng cách xóa ngay **credential duy nhất mà Ansible đang cần để kết nối và thu hồi quyền trên managed host**. Nếu làm vậy, đội vận hành có thể tự khóa đường xử lý. Hãy chuẩn bị một đường quản trị thay thế được cấp phép và kiểm tra được.

## 15. Thu hồi một SSH public key cụ thể bằng Ansible

Module `ansible.posix.authorized_key` thuộc collection `ansible.posix`, cho phép thêm hoặc xóa SSH key của một user. Nó đặc biệt hữu ích khi thu hồi quyền automation trên nhiều Linux hosts.

Ví dụ `playbooks/revoke-ssh-key.yml`:

```yaml
---
- name: Thu hồi đúng một SSH public key không còn được phép
  hosts: ssh_revoke_targets
  become: true
  gather_facts: false
  serial: 1

  vars:
    revoke_approved: false
    revoked_account: deploy_bot
    revoked_public_key: "ssh-ed25519 AAAA_PLACEHOLDER_PUBLIC_KEY revoked-example"

  pre_tasks:
    - name: Yêu cầu quyết định thu hồi được phê duyệt
      ansible.builtin.assert:
        that:
          - revoke_approved | bool
          - revoked_account | length > 0
          - revoked_public_key.startswith('ssh-ed25519 ')
        fail_msg: "Không thu hồi khóa khi chưa có phê duyệt."

  tasks:
    - name: Xóa đúng public key khỏi authorized_keys của user
      ansible.posix.authorized_key:
        user: "{{ revoked_account }}"
        key: "{{ revoked_public_key }}"
        state: absent
        exclusive: false
```

**Ví dụ không thể sử dụng nguyên xi:** `AAAA_PLACEHOLDER_PUBLIC_KEY` không phải khóa SSH hợp lệ. Trong môi trường được cấp quyền, nhập **toàn bộ public key thật đã xác minh fingerprint** từ nguồn được duyệt, không tự suy từ comment hay tên người dùng.

Vì sao cấu hình quan trọng:

- `state: absent` chỉ định gỡ một key; tránh dùng các lệnh shell thiếu kiểm soát xóa cả file.
- `exclusive: false` giúp tránh thao tác loại bỏ các khóa khác do cùng module quản lý. Mặc định `exclusive` có thể thay đổi theo phiên bản; **luôn chỉ rõ** khi thu hồi từng key.
- `user: deploy_bot` xác định tài khoản Linux chứa `authorized_keys`, không phải user AWX hay người phê duyệt.
- `serial: 1` giảm phạm vi tác động và giúp kiểm tra không mất đường quản trị.
- Cần **một credential quản trị độc lập** đủ quyền trên host; nếu chính credential đang dùng bị thu hồi, lượt Ansible sau có thể mất kết nối.

Trước khi chạy thật:

```bash
ansible-galaxy collection list
ansible-doc ansible.posix.authorized_key

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/revoke-ssh-key.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/revoke-ssh-key.yml --list-hosts
```

Sau phê duyệt, test trên một host staging, xác minh khóa đã mất khỏi `authorized_keys` và **đường quản trị còn lại vẫn hoạt động** trước khi triển khai rộng. Việc xóa public key không tự làm một session SSH **đang mở** lập tức kết thúc.

### Nếu muốn thu hồi cả tài khoản?

Không xóa tài khoản ngay nếu có file, cron job, systemd services hay nhiệm vụ đang phụ thuộc nó. Các lựa chọn gồm khóa account, hết hạn account, thu hồi sudo, chuyển ownership, cập nhật service và cuối cùng mới xóa khi đã kiểm soát tác động. Mỗi bước cần playbook/role và chính sách kiểm chứng riêng.

## 16. Thu hồi quyền trong AWX/Automation Controller

AWX dùng **Role-Based Access Control (RBAC)**. Một user có thể nhận quyền trực tiếp trên Job Template hoặc thông qua Team/Organization. Để thực sự cắt khả năng khởi chạy automation:

1. Liệt kê resource và role user đang có, bao gồm quyền **Execute**, **Admin**, **Use credential** và vai trò kế thừa.
2. Xóa role assignment trực tiếp và membership của team không còn phù hợp.
3. Kiểm tra user có role cấp Organization hoặc System Administrator/Auditor hay không.
4. Rà soát các service accounts hoặc machine identities tạo job bằng API thay vì UI.
5. Kiểm tra lại bằng tài khoản quyền thấp hoặc danh tính đã bị thu hồi theo quy trình test được phê duyệt, không sử dụng tài khoản production trong test giả lập.

AWX có thay đổi mô hình RBAC qua từng phiên bản; một số phiên bản có **DAB RBAC** với endpoint role assignments riêng, trong khi hệ cũ dùng API role association. **Đừng áp dụng cứng endpoint xóa role của một bản AWX sang bản khác** khi chưa xem API browser/tài liệu chính hệ thống đang chạy.

### Xóa role không đồng nghĩa xóa credential

Một credential có thể đang được nhiều Job Templates hợp lệ dùng chung. Thu hồi quyền **một user** không nhất thiết phải xóa credential chung; nếu secret đã lộ hoặc người đó từng đọc được secret qua kênh khác, cần **rotate secret** và cập nhật những job hợp lệ. Ngược lại, chỉ đổi mật khẩu trong credential mà vẫn giữ quyền Execute/Admin quá rộng cũng chưa hoàn thành thu hồi.

## 17. Thu hồi AWX API tokens và quyền CI

Token có thể cho phép launch job mà không cần người dùng bấm UI. Khi token bị lộ, không còn chủ sở hữu hoặc không còn mục đích sử dụng:

- Xác định token ID, ứng dụng liên quan, user owner, scope (`read`/`write`) và jobs gần đây được khởi tạo.
- Vô hiệu hóa hoặc xóa token từ cơ chế quản trị AWX được phê duyệt.
- Kiểm tra token cũ không còn truy cập API; không in token thật vào log hoặc chụp màn hình.
- Xoay vòng credentials bên ngoài nếu token được sử dụng cùng secrets khác.
- Kiểm tra pipeline đã chuyển sang identity mới và quyền tối thiểu.

AWX API v2 hỗ trợ **DELETE** resource `/api/v2/tokens/{id}/` để thu hồi token theo ID khi caller có quyền, ngoài các cơ chế revoke OAuth tương ứng. Đây là **thao tác phá hủy quyền truy cập**, không có lệnh DELETE thực thi trong bài học; người vận hành phải chọn chính xác token ID và người có quyền theo change procedure.

Với CI/CD, việc thu hồi cần đi xa hơn AWX:

| Vị trí | Ví dụ cần thay đổi |
| --- | --- |
| Git provider | Revoke deploy key, app installation/token, branch permissions |
| CI/CD | Xóa hoặc rotate secrets, thay service connection, chặn runner/workflow cũ |
| Secret manager | Thu hồi policy/role, token lease, rotate mật khẩu/keys đã chia sẻ |
| Container registry | Thu hồi quyền pull/push image EE không còn được phép |
| Managed hosts | Gỡ public keys, hạn chế account và sudoers/WinRM |
| Cloud/Network | Revoke IAM role, API token, thiết bị quản trị |
| AWX | RBAC, OAuth/API token, schedule, credentials, webhooks |

**Vô hiệu hóa một schedule khác với thu hồi quyền execute.** Người có quyền vẫn có thể launch thủ công hoặc qua API nếu RBAC/token chưa thay đổi.

## 18. Ansible Vault: rekey khác rotation của secret

Ansible Vault bảo vệ nội dung mã hóa khi lưu trong Git. Tuy nhiên, phải phân biệt:

| Hành động | Kết quả | Không tự làm gì? |
| --- | --- | --- |
| `ansible-vault rekey` | Đổi mật khẩu/khóa dùng mã hóa file Vault | Không đổi mật khẩu SSH/DB/API đang nằm bên trong file |
| Rotate password/API key thực tế | Thay secret được hệ thống đích chấp nhận | Không tự cập nhật mọi Vault file và CI credential |
| Cập nhật Vault file và CI secret | Đồng bộ dữ liệu mới cho job hợp lệ | Không tự thu hồi quyền người dùng hoặc token khác |

Ví dụ cú pháp rekey trong môi trường được phép:

```bash
ansible-vault rekey \
  --vault-id old@prompt \
  --new-vault-id new@prompt \
  group_vars/all/vault.yml
```

**Chỉ là ví dụ thao tác thay đổi file đã mã hóa.** Kiểm tra phiên bản Ansible, cách cấp Vault IDs và vị trí file trước khi thực thi. Sau rekey, các pipelines cần được cấu hình nhận mật khẩu Vault mới; nếu không, chúng sẽ mất khả năng đọc dữ liệu mã hóa. Không đặt Vault password trong CLI argument, Git hoặc stdout.

Nếu một service account bị lộ mật khẩu SSH, bạn phải thay **mật khẩu SSH thật** ở identity system rồi cập nhật bí mật mà Ansible dùng. Chỉ rekey Vault sẽ không khiến mật khẩu SSH cũ mất hiệu lực trên managed node.

## 19. Quy trình ứng phó khi quyền automation bị lộ

Một tình huống khẩn cấp có thể cần hành động nhanh nhưng vẫn truy vết:

```mermaid
flowchart TD
    A["Phát hiện token/key/credential<br/>có nguy cơ bị lộ"] --> B["Ghi nhận incident<br/>và phạm vi nghi ngờ"]
    B --> C["Chặn đường kích hoạt mới<br/>token, schedule, CI"]
    C --> D["Bảo toàn bằng chứng<br/>job logs, activity, access logs"]
    D --> E["Thu hồi quyền tại nguồn<br/>RBAC, SSH, IAM, secrets"]
    E --> F["Rotate secrets và cấp<br/>identity thay thế có kiểm soát"]
    F --> G["Xác minh access cũ thất bại<br/>dịch vụ hợp lệ vẫn ổn"]
    G --> H["Theo dõi và cập nhật<br/>incident/change record"]
```

Một số biện pháp cần phối hợp chặt với đội bảo mật/ứng cứu:

- Nếu token đang bị khai thác, việc **ngăn truy cập mới ngay** có thể ưu tiên hơn thu thập đầy đủ mọi log; quy trình tổ chức quyết định trình tự.
- Bảo toàn job history, API access logs, Git/CI audit logs và bản ghi thay đổi quyền trước khi retention/cleanup xóa chúng.
- Xác định những jobs đã chạy trong thời gian nghi ngờ và các host có thể bị tác động, kiểm tra drift/IOC theo công cụ phòng thủ của tổ chức.
- Không xóa tài khoản hoặc image vô điều kiện khiến mất chứng cứ cần điều tra.
- Có thể cần hủy phiên đang hoạt động, vô hiệu hóa host account hoặc cô lập runner bên cạnh việc revoke token.

**Thu hồi xong không đồng nghĩa hệ thống đã sạch.** Nếu quyền bị lộ đã dùng để thay đổi cấu hình, phải đánh giá trạng thái máy và triển khai lại cấu hình đáng tin cậy hoặc phục hồi theo playbook ứng phó được phê duyệt.

## 20. Tình huống thực tế: vá 30 máy và thu hồi deploy bot cũ

Giả sử đội vận hành cần cập nhật các package quan trọng trên **30 máy staging Linux**, đồng thời thay thế một CI bot cũ `deploy_bot_old` bằng bot mới có quyền tối thiểu.

### Trước thay đổi

- Tạo change record, inventory chính xác 30 host và danh sách package/advisory.
- Rà soát Git/PR: playbook vá, biến `patch_approved`, logic reboot/health, quyền CI.
- Dựng bot mới; xác nhận bot mới kết nối staging và AWX Job Template theo nguyên tắc least privilege.
- Xác định public key fingerprint, AWX API token, CI secret, Vault references và lịch chạy của bot cũ.

### Trong cửa sổ thay đổi

1. Chạy lint/syntax/`--list-hosts`, xác nhận tên 30 host.
2. Vá một máy canary với `--limit` và health checks sau reboot.
3. Triển khai theo batch, dừng nếu health hoặc package transaction không đạt.
4. Kiểm tra lỗ hổng và service, ghi lại các host chưa vá được.
5. Tắt schedule/tokens của bot cũ, chuyển pipeline sang bot mới.
6. Thu hồi `authorized_keys` của bot cũ trên các host sau khi đã kiểm tra đường truy cập thay thế.
7. Rà soát sudo, AWX RBAC, cloud IAM, registry và secret manager; rotate các bí mật có nguy cơ lộ.

### Sau thay đổi

Ghi nhận tối thiểu:

| Cần xác nhận | Bằng chứng dự kiến |
| --- | --- |
| Đủ 30 host trong phạm vi? | So khớp asset inventory với AWX job/host summaries |
| Bản vá thực sự đã cài? | Package/KB versions và scanner hoặc vendor verification |
| Dịch vụ phục hồi? | Health endpoints, metrics, alert status |
| AI đã phê duyệt? | Change record và PR reviewers, launch identity |
| Bot cũ còn launch job? | RBAC/token check cho identity cũ |
| Bot cũ còn SSH được? | Kiểm tra key/account theo phương pháp được ủy quyền |
| Bot mới hoạt động? | Job thử trên staging với quyền tối thiểu |
| Có host/secret nào ngoại lệ? | Exception list, owner và thời hạn xử lý |

Nếu bot cũ không launch được AWX Job Template nhưng vẫn còn khóa SSH trên 30 máy, **thu hồi chưa hoàn tất**. Nếu 28 máy đã vá nhưng 2 máy unreachable, **đợt vá chưa đạt 100% coverage** dù playbook kết thúc thành công trên các máy còn lại.

## 21. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`state: latest` chỉ cài bản vá bảo mật.” | APT/DNF có cơ chế khác nhau; `latest` thường là bản mới nhất theo repository, không mặc nhiên chỉ security advisories. |
| “`security: true` áp dụng được với mọi package module.” | Đây là option của DNF theo tài liệu, không chuyển nguyên sang APT/Windows. |
| “`--check --diff` pass nghĩa là reboot an toàn.” | Check mode dự đoán một phần; reboot và health thật cần test riêng. |
| “`serial: 1` bảo vệ mọi cluster.” | Phải hiểu quorum, phụ thuộc, load balancer và kịch bản thất bại. |
| “AWX job successful nghĩa là mọi CVE đã được vá.” | Cần đối chiếu asset coverage, phiên bản thực, advisories và scanner. |
| “Git revert đã rollback bản vá.” | Git revert chỉ thay đổi mã nguồn mong muốn; rollback package/OS có thể khó hoặc cần backup/restore. |
| “Bật `no_log` làm mọi secret luôn an toàn.” | Còn logs khác, CI artifacts, secrets manager, host files và quyền truy cập. |
| “Xóa AWX user là thu hồi toàn bộ quyền automation.” | Cần kiểm tra API tokens, SSH, CI, IAM, Vault, RBAC kế thừa và sessions. |
| “`ansible-vault rekey` làm password service cũ vô hiệu.” | Rekey đổi mã hóa Vault, không rotate credential đang được service đích chấp nhận. |
| “Đã tắt schedule thì bot không thể chạy playbook nữa.” | Bot vẫn có thể chạy qua API/UI/CI nếu token và RBAC còn hiệu lực. |

## 22. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — Kế hoạch vá security updates

Một nhóm có 12 máy Rocky Linux dùng DNF, 8 máy Ubuntu và 5 máy Windows. Lịch bảo trì chỉ cho phép mất một host của ứng dụng tại một thời điểm.

**Nhiệm vụ:** xác định cách chia playbook và tiêu chí đóng change.

**Gợi ý đáp án:** Chia nhóm theo OS với `dnf` (có thể lọc `security: true` nếu có advisory metadata), `apt` (chọn package theo kế hoạch) và `win_updates` (theo category). Dùng canary và batch phù hợp với ứng dụng, đánh giá reboot, health check và số host thành công so với asset list. Đóng change khi có bằng chứng version/KB và sức khỏe ứng dụng, đồng thời ghi nhận các exception còn tồn tại.

### Bài tập B — Job thành công nhưng chưa đủ bằng chứng

AWX có job báo `successful` sau khi chạy một playbook apt trên 20 máy. Báo cáo CVE hôm sau vẫn liệt kê 3 host chưa vá.

**Câu hỏi:** nên kiểm tra những điểm nào trước?

**Gợi ý đáp án:** Xem inventory/`--limit`/host summaries, host unreachable/skipped, phiên bản package thực, trạng thái repository, thời điểm scanner cập nhật và có job chạy đúng commit/EE hay không. Không kết luận scanner sai hoặc vá thành công tuyệt đối chỉ từ status.

### Bài tập C — Thu hồi bot

Nhóm xóa API token AWX của `legacy_ci_bot`, nhưng user đó vẫn còn SSH public key trong `authorized_keys` và quyền dùng secret manager.

**Câu hỏi:** có thể tuyên bố đã thu hồi quyền hoàn toàn chưa?

**Gợi ý đáp án:** Chưa. Cần rà soát từng lớp quyền, xóa khóa SSH cụ thể với đường quản trị thay thế, revoke secret manager policy/tokens và kiểm tra RBAC/team inheritance, CI integrations, sessions. Kiểm chứng bằng danh mục quyền trước/sau.

### Bài tập D — Nguy cơ tự khóa khi thu hồi

Playbook thu hồi `deploy_bot` hiện đang dùng **chính khóa SSH cần xóa** để truy cập 100 host.

**Câu hỏi:** rủi ro và hướng xử lý?

**Gợi ý đáp án:** Sau khi xóa trên những host đầu, các lượt kết nối sau hoặc bước xác minh có thể không thành công. Phải chuẩn bị tài khoản/credential quản trị khác đã được kiểm thử, thu hồi theo batch, xác minh quyền quản trị còn hoạt động và chỉ mở rộng khi canary thành công.

### Câu hỏi nhanh

1. Vì sao nên lưu cả commit SHA, job ID và kết quả kiểm tra package sau vá?
2. Vì sao module `win_updates` có thể kéo dài lâu hơn task Ansible thông thường?
3. `ansible.posix.authorized_key` với `state: absent` nên xác định cụ thể những tham số nào để giảm nguy cơ xóa nhầm?
4. Xóa Vault password có tự đổi mật khẩu database không?
5. Điều gì cần làm nếu một job đang chạy khi API token dùng để khởi chạy nó bị revoke?

**Đáp án:** (1) Mỗi nguồn chứng minh một lớp: mã nguồn, lần thực thi và trạng thái thật. (2) Có download, cài đặt nhiều KB và có thể reboot nhiều lượt. (3) `user`, `key` thực đã xác minh và `exclusive: false`, cùng inventory/limit chính xác. (4) Không; cần rotate database credential riêng. (5) Theo quy trình sự cố, xem job/host và trạng thái session, quyết định hủy job hoặc cô lập quyền; việc revoke token không tự đảm bảo job đang chạy bị dừng.

## 23. Checklist trước khi đóng một đợt vá và thu hồi quyền

- [ ] Có asset inventory được xác minh và scope chính xác theo staging/production.
- [ ] Có advisory/CVE/KB, mức độ ưu tiên, thời hạn và người chịu trách nhiệm.
- [ ] Có PR/review, change approval, thời gian triển khai và điều kiện dừng.
- [ ] Đã đọc logic `hosts`, `--limit`, `serial`, `become` và các task có thể reboot.
- [ ] Đã chạy lint/syntax, xác minh hosts, check/diff khi an toàn và phù hợp.
- [ ] Đã vá canary, đo trạng thái ứng dụng và xác nhận có thể hồi phục.
- [ ] Bản vá được rollout theo batch với coverage và exception được ghi nhận.
- [ ] Có kết quả kiểm tra phiên bản package/KB, reboot và scanner sau thay đổi.
- [ ] Có commit SHA, job ID, host/task events, bản ghi phê duyệt và log phù hợp.
- [ ] Logs, Vault files và dữ liệu nhạy cảm có giới hạn quyền/retention.
- [ ] Đã lập bản đồ RBAC, tokens, SSH keys, sudo/WinRM, CI, cloud IAM và secret manager.
- [ ] Có đường quản trị thay thế trước khi xóa credential/key đang sử dụng.
- [ ] Đã tắt đường kích hoạt mới và revoke quyền cũ theo từng hệ thống.
- [ ] Đã rotate credentials có nguy cơ bị lộ, không nhầm rekey Vault với rotate secret.
- [ ] Đã xác minh identity cũ không còn launch/đăng nhập được trong phạm vi yêu cầu.
- [ ] Đã xác minh các job/service hợp lệ vẫn hoạt động và không còn ngoại lệ không có owner.

## Ghi nhớ

- **Patch management** là quy trình có kiểm chứng: khám phá → đánh giá → phê duyệt → canary → rollout → xác minh → ghi nhận.
- **APT, DNF và Windows Update không có cùng hành vi.** Chọn module và cách lọc cập nhật theo OS, metadata của repository và chính sách tổ chức.
- **Kiểm toán cần nối nhiều lớp bằng chứng:** Git/PR, AWX/CI job, host/task events, package history, health và scanner.
- **Thu hồi quyền phải bao phủ cả control plane lẫn managed nodes:** AWX RBAC/tokens, CI, SSH, sudo, WinRM, Vault và cloud IAM.
- **Rekey Vault khác rotate secret**, disable schedule khác revoke execution permission, và revert Git khác phục hồi bản vá đã cài trên host.
- **An toàn của tự động hóa đến từ giới hạn phạm vi, phê duyệt, quyền tối thiểu và hậu kiểm**, không phải từ một flag hay module duy nhất.

### Tài liệu tham khảo

- [Ansible — ansible.builtin.apt](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html): cập nhật Debian/Ubuntu và các chế độ upgrade.
- [Ansible — ansible.builtin.dnf](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dnf_module.html): `security`, `update_only` và package metadata.
- [Ansible — ansible.windows.win_updates](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_updates_module.html): categories, search, reboot, quyền và giới hạn check mode.
- [Ansible — ansible.builtin.reboot](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/reboot_module.html): reboot và kiểm tra kết nối lại.
- [Ansible — ansible.posix.authorized_key](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/authorized_key_module.html): thu hồi key cụ thể và cảnh báo `exclusive`.
- [Ansible — Validating tasks with check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): khả năng và giới hạn của mô phỏng.
- [Ansible AWX — Role-Based Access Controls](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/rbac.html): phân quyền và mô hình role assignment.
- [Ansible AWX — Token-Based Authentication](https://docs.ansible.com/projects/awx/en/24.6.1/administration/oauth2_token_auth.html): API tokens, scopes và revoke.
- [Ansible AWX — Activity Stream](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/main_menu.html): thông tin thay đổi đối tượng quản trị.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): mã hóa và quản lý mật khẩu Vault.
