# Phát hiện sai lệch cấu hình và xác nhận bằng chạy thực trên môi trường thử

## Mục tiêu bài học

Trong Ansible, playbook mô tả trạng thái cấu hình mong muốn; máy chủ có thể đang ở trạng thái khác do chỉnh sửa thủ công, một lần triển khai trước hoặc công cụ khác. Khoảng cách giữa trạng thái mong muốn và trạng thái thực tế được gọi là **configuration drift** (sai lệch cấu hình).

Sau bài học, bạn có thể:

- Giải thích desired state, actual state và predicted change.
- Dùng **check mode** (`--check`) để mô phỏng những thay đổi mà module hỗ trợ.
- Dùng **diff mode** (`--diff`) để xem nội dung dự kiến thay đổi.
- Kết hợp `stat`, `assert`, `copy` và `template` để phát hiện drift.
- Nhận biết giới hạn của check mode với command/shell, module không hỗ trợ, register, when và handler.
- Thực hiện quy trình baseline → check/diff → review → apply trên môi trường thử → verify → chạy lại để xác nhận idempotence.
- Bảo vệ secret khỏi diff, log và báo cáo.

Nội dung này thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, nơi Ansible được dùng để tự động hóa cấu hình hạ tầng qua inventory, playbook, module, biến Jinja2, roles, collections và Vault.

## 1. Configuration drift là gì?

Configuration drift xảy ra khi cấu hình của managed node khác trạng thái mà tổ chức đã định nghĩa. Ví dụ:

- File `/etc/example/app.conf` bị sửa trực tiếp trên máy chủ.
- Port hoặc tham số dịch vụ bị thay đổi ngoài playbook.
- Permission file đổi từ `0640` thành `0644`.
- Package đã được nâng cấp thủ công, không còn đúng phiên bản yêu cầu.
- Một host có tài khoản hoặc SSH key khác chính sách.
- Các máy cùng nhóm có nội dung cấu hình không đồng nhất.

```text
Nguồn sự thật / trạng thái mong muốn
 (inventory, vars, playbook, roles)
                  |
                  v
            Desired state
                  |
                  | so sánh
                  v
       Actual state trên host
                  |
           +------+------+
           |             |
          Khớp         Sai lệch
           |             |
        No change     Configuration drift
                         |
                         v
                   Check / diff
                         |
                         v
                       Review
                         |
                         v
                Apply trên môi trường thử
                         |
                         v
                       Verify
```

Cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Desired state | Trạng thái được khai báo trong code và dữ liệu Ansible | `mode: "0640"` |
| Actual state | Trạng thái hiện có trên managed node | Mode thực tế `0644` |
| Predicted change | Thay đổi module dự đoán trong check mode | Đổi mode về `0640` |

Check mode cho biết Ansible **dự định làm gì theo module và dữ liệu có thể đánh giá**. Nó không phải bản chụp toàn diện hệ thống và không chứng minh lần chạy thật chắc chắn thành công.

## 2. Check mode và diff mode khác nhau thế nào?

### 2.1. Check mode: mô phỏng thay đổi

Chạy:

```bash
ansible-playbook -i inventory.ini site.yml --check
```

Check mode yêu cầu Ansible chạy playbook theo chế độ mô phỏng. Với module hỗ trợ, Ansible cố xác định task sẽ báo `changed` hay `ok` mà không áp dụng thay đổi thông thường lên managed node.

Ví dụ:

```yaml
- name: Dua file cau hinh len host
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
```

Trong check mode, module copy có thể so sánh nội dung và metadata nguồn/đích để dự đoán trạng thái.

### 2.2. Diff mode: hiển thị nội dung khác biệt

Chạy kết hợp:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

- `--check`: mô phỏng thay đổi.
- `--diff`: yêu cầu module hỗ trợ hiển thị khác biệt giữa nội dung hiện tại và nội dung dự kiến.

Với file cấu hình, diff có thể cho thấy dòng được thêm, xóa hoặc sửa. Đây là cách review hữu ích cho template Jinja2, cấu hình proxy, dịch vụ hoặc ứng dụng.

**Lưu ý:** `--diff` riêng lẻ không phải dry run. Khi chạy `--diff` mà không có `--check`, playbook vẫn có thể áp dụng thay đổi thật và đồng thời hiển thị diff. Muốn xem trước phải dùng cả hai.

| Lệnh | Mô phỏng? | Có thể thay đổi host? | Mục đích |
| --- | --- | --- | --- |
| `ansible-playbook site.yml` | Không | Có | Thực thi thật |
| `ansible-playbook site.yml --check` | Có | Module hỗ trợ mô phỏng; task bị ép chạy thật vẫn có thể có side effect | Xem task dự kiến thay đổi |
| `ansible-playbook site.yml --diff` | Không | Có | Thực thi thật và hiển thị diff nếu hỗ trợ |
| `ansible-playbook site.yml --check --diff` | Có | Các module hỗ trợ mô phỏng | Review trạng thái và nội dung dự kiến |

## 3. Module hỗ trợ check mode ở các mức khác nhau

Tài liệu module Ansible khai báo khả năng hỗ trợ check mode. Có thể gặp các dạng:

1. **Full support:** module có thể mô phỏng thay đổi tương đối đầy đủ.
2. **Partial support:** một phần trạng thái có thể dự đoán, nhưng kết quả còn phụ thuộc dữ liệu hoặc task trước đó.
3. **No support:** module không mô phỏng theo cách thông thường; task có thể bị bỏ qua trong check mode.

| Module/action | Hành vi cần hiểu |
| --- | --- |
| `ansible.builtin.copy` | Hỗ trợ check/diff cho file được quản lý |
| `ansible.builtin.template` | Có thể mô phỏng file render và diff |
| `ansible.builtin.file` | Có thể dự đoán thay đổi directory, permission, owner hoặc link trong phạm vi hỗ trợ |
| `ansible.builtin.stat` | Đọc metadata, không thay đổi file; hữu ích cho baseline |
| `ansible.builtin.assert` | Đánh giá điều kiện trên dữ liệu thật sự có trong lượt check |
| `ansible.builtin.command` / `shell` | Không thể suy ra tác động tùy ý; có giới hạn, trừ cơ chế như `creates`/`removes` |
| `ansible.builtin.service` | Không xem check mode là bằng chứng service đã reload hoặc chạy tốt |
| Custom/collection module | Phải đọc tài liệu module và phiên bản đang dùng |

Không lấy bảng trên làm cam kết cho mọi version. Với task quan trọng, hãy xem documentation chính thức của đúng module và collection trong execution environment.

## 4. Xác định baseline trước khi so sánh

Muốn phát hiện drift, cần biết trạng thái hiện tại và trạng thái nào được xem là đúng.

Ví dụ đọc metadata:

```yaml
- name: Doc metadata file cau hinh hien tai
  ansible.builtin.stat:
    path: /etc/example/app.conf
    get_checksum: true
  register: current_config

- name: Hien thi trang thai khong nhay cam
  ansible.builtin.debug:
    msg:
      - "exists={{ current_config.stat.exists }}"
      - "mode={{ current_config.stat.mode | default('missing') }}"
      - "checksum={{ current_config.stat.checksum | default('missing') }}"
```

Các trường thường dùng của `stat`:

| Trường | Ý nghĩa |
| --- | --- |
| `stat.exists` | Đường dẫn tồn tại hay không |
| `stat.isreg` | Đối tượng có phải file thường |
| `stat.isdir` | Đối tượng có phải thư mục |
| `stat.mode` | Permission dạng chuỗi, ví dụ `0640` |
| `stat.uid` / `stat.gid` | UID/GID sở hữu |
| `stat.pw_name` / `stat.gr_name` | Tên user/group nếu phân giải được |
| `stat.checksum` | Checksum nội dung khi được yêu cầu và có thể tính |
| `stat.size` | Kích thước file |

Không phải mọi khác biệt đều là drift cần sửa. Timestamp thay đổi có thể bình thường; UID/GID có thể khác giữa các OS nếu tổ chức không cố định ID; nội dung có trường động có thể thay đổi mỗi lần render. Desired state cần nêu rõ thuộc tính nào bắt buộc: nội dung, permission, owner, group, package, service hay network.

## 5. Phát hiện drift bằng stat và assert

Ví dụ kiểm tra file phải tồn tại và là file thường:

```yaml
- name: Kiem tra file cau hinh
  ansible.builtin.stat:
    path: /etc/example/app.conf
  register: app_config_stat

- name: Chan neu file khong ton tai
  ansible.builtin.assert:
    that:
      - app_config_stat.stat.exists
      - app_config_stat.stat.isreg
    fail_msg: "File cau hinh khong ton tai hoac khong phai file thuong."
```

Kiểm tra permission:

```yaml
- name: Kiem tra permission
  ansible.builtin.assert:
    that:
      - app_config_stat.stat.mode == '0640'
    fail_msg: "Configuration drift: mode cua app.conf khong phai 0640."
```

Đây là **kiểm tra phát hiện drift**, không tự sửa file. Muốn đưa file về mode mong muốn, dùng module quản lý trạng thái:

```yaml
- name: Dam bao permission mong muon
  ansible.builtin.file:
    path: /etc/example/app.conf
    state: file
    owner: root
    group: root
    mode: "0640"
  become: true
```

Nếu mục đích chỉ báo cáo thì dừng ở bước kiểm tra. Nếu mục đích sửa drift, cho check mode dự đoán trước, review rồi apply trên môi trường thử.

## 6. Phát hiện drift nội dung bằng copy và template

### 6.1. Copy file tĩnh

```yaml
- name: Dua file chuan len host
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
    backup: true
  become: true
```

Nếu nội dung hoặc metadata khác desired state, check mode có thể báo `changed`; diff mode có thể hiển thị nội dung chênh lệch. Khi chạy thật, copy áp dụng nội dung theo cấu hình.

### 6.2. Template phụ thuộc biến và môi trường

Template `templates/app.conf.j2`:

```jinja2
environment={{ deployment_environment }}
listen_port={{ app_port }}
server_name={{ inventory_hostname }}
```

Task:

```yaml
- name: Render cau hinh theo host
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
    backup: true
  become: true
```

Nếu biến `app_port` hoặc `deployment_environment` khác nhau, nội dung dự kiến khác nhau. Khi review diff, hãy kiểm tra:

- Biến được nạp từ inventory, group_vars, host_vars hay extra vars.
- Variable precedence có ghi đè ngoài ý muốn không.
- Kết quả Jinja2 sau render có đúng host/môi trường không.
- Host pattern có chọn đúng nhóm máy không.
- Diff có chứa secret không.

Check mode không xác nhận logic nghiệp vụ của template. Nó chỉ dự đoán module sẽ áp dụng nội dung được render với các biến Ansible đã giải quyết.

## 7. Quy trình chạy --check --diff

Lệnh cơ bản:

```bash
ansible-playbook -i inventory.ini deploy.yml \
  --limit test01 \
  --check \
  --diff
```

Quy trình review:

1. Xác nhận đúng inventory và môi trường.
2. Xem host được chọn bằng `--list-hosts`.
3. Kiểm tra cú pháp bằng `--syntax-check`.
4. Chạy `--check --diff` trên một host thử.
5. Đọc task `changed`, `ok`, `skipped`, `failed` và cảnh báo.
6. Đối chiếu diff với yêu cầu thay đổi.
7. Kiểm tra task có `check_mode: false` hoặc module không hỗ trợ.
8. Chỉ sau khi review mới chạy thật trên môi trường thử.

Lệnh tổng hợp:

```bash
ansible-playbook -i inventory.ini deploy.yml --list-hosts
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini deploy.yml --limit test01 --check --diff
```

Kết quả là **báo cáo dự đoán**, không phải chứng nhận rằng lần chạy thật chắc chắn thành công.

## 8. Giới hạn của check mode

### 8.1. Module không hỗ trợ

Module không hỗ trợ check mode có thể bị bỏ qua hoặc không cung cấp dự đoán đáng tin cậy. Nếu task sau phụ thuộc output của task đó, kết quả ở check mode có thể khác chạy thật.

### 8.2. command và shell không suy ra được tác động tùy ý

Ansible không thể biết một script tùy ý sẽ sửa file, restart service, tạo user hay gọi API:

```yaml
- name: Chay script cap nhat cau hinh
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-config
      - apply
```

Command/shell có giới hạn trong check mode, trừ khi module có thể dùng các tham số như `creates` hoặc `removes` để suy luận trạng thái.

Ví dụ:

```yaml
- name: Tao artifact neu chua ton tai
  ansible.builtin.command:
    argv:
      - /usr/local/bin/build-artifact
    creates: /opt/app/build/artifact.tar
```

`creates` giúp Ansible biết lệnh không cần chạy khi file đã tồn tại. Nhưng check mode không xác nhận artifact được tạo ra có nội dung đúng.

Có thể dùng `removes` khi chỉ cần chạy lệnh nếu một file đang tồn tại:

```yaml
- name: Xoa artifact cu neu no dang ton tai
  ansible.builtin.command:
    argv:
      - /usr/local/bin/cleanup-artifact
    removes: /opt/app/build/obsolete.tar
```

Trong check mode, Ansible có thể dự đoán lệnh sẽ được chạy nếu file được chỉ định tồn tại, hoặc bỏ qua nếu file không tồn tại. Khi apply thật, lệnh vẫn cần được kiểm tra trên môi trường thử; `removes` không chứng minh script xóa đúng tài nguyên ngoài đường dẫn được kiểm tra.

### 8.3. Task có thể bị ép chạy thật

Một task đặt:

```yaml
- name: Task doc du lieu duoc phep chay trong check
  ansible.builtin.command:
    argv:
      - /usr/local/bin/read-only-report
  check_mode: false
```

có thể thực thi ngay cả khi playbook được gọi với `--check`. Đây là lý do check mode **không phải sandbox bảo mật**. Chỉ dùng `check_mode: false` khi đã xác minh lệnh thực sự chỉ đọc và an toàn.

### 8.4. when và register có thể khác lần chạy thật

Ví dụ:

```yaml
- name: Chuan bi artifact
  ansible.builtin.command:
    argv:
      - /usr/local/bin/prepare-artifact
  register: prepare_result

- name: Kiem tra ket qua chuan bi
  ansible.builtin.debug:
    msg: "Preparation succeeded"
  when: prepare_result.rc == 0
```

Nếu command bị skip hoặc không chạy trong check mode, `prepare_result` có thể không có dữ liệu như lượt chạy thật. Điều kiện và task phụ thuộc phía sau có thể bị skip hoặc lỗi. Với luồng phụ thuộc, hãy thiết kế mô phỏng tương thích hoặc kiểm tra riêng trong môi trường thử.

### 8.5. Handler chỉ phản ứng theo trạng thái changed

Handler được notify khi task báo `changed`. Trong check mode, trạng thái này là dự đoán. Handler có thể được xếp hàng, nhưng module handler cũng có giới hạn mô phỏng. Kết quả không chứng minh service đã reload thật.

### 8.6. Không phải transaction

Check mode:

- Không bảo đảm mọi task được mô phỏng.
- Không bảo đảm task không có side effect.
- Không rollback nếu task `check_mode: false` đã thực thi.
- Không khóa host khỏi thay đổi thủ công giữa check và apply.
- Không bảo đảm nhiều host giữ nguyên trạng thái trong suốt quy trình.

Có thể xảy ra `time-of-check to time-of-use`: hệ thống thay đổi sau khi review nhưng trước khi apply. Vì thế check và apply nên diễn ra gần nhau, có kiểm soát thay đổi và trên đúng host đã được xác nhận.

## 9. Dùng ansible_check_mode trong playbook

`ansible_check_mode` là magic variable cho biết lượt chạy hiện tại có ở check mode không:

```yaml
- name: Hien thi che do chay
  ansible.builtin.debug:
    msg: >-
      {{
        'CHECK MODE'
        if ansible_check_mode
        else 'REAL EXECUTION'
      }}
```

Có thể dùng để điều chỉnh logic, nhưng không nên làm hai luồng khác nhau đến mức check mode mất giá trị.

Một lệnh chỉ đọc có thể được chủ động chạy trong cả hai chế độ:

```yaml
- name: Doc phien ban ung dung
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app
      - --version
  register: app_version
  changed_when: false
  check_mode: false
```

Chỉ đặt `check_mode: false` nếu lệnh thực sự không thay đổi hệ thống. Đọc tài liệu chương trình và thử trên môi trường lab trước.

Ngược lại, có thể chỉ chạy một hành động ngoài khi thực thi thật:

```yaml
- name: Chi thuc thi hanh dong ngoai khi chay that
  ansible.builtin.command:
    argv:
      - /usr/local/bin/external-change
  when: not ansible_check_mode
```

Nếu task bị loại khỏi check mode, hãy ghi rõ và xác minh riêng bằng thử nghiệm; không che một tác động quan trọng khỏi người review.

## 10. Phát hiện drift trên nhiều loại tài nguyên

| Tài nguyên | Module thường dùng | Thuộc tính cần kiểm tra |
| --- | --- | --- |
| File cấu hình | `copy`, `template` | Nội dung, owner, group, mode |
| Directory | `file` | Tồn tại, type, owner, group, permission |
| Package | `package`, `apt`, `dnf` | Phiên bản hoặc trạng thái cài đặt |
| Service | `service`, `systemd_service` | Running/enabled và hành động reload/restart |
| User/group | `user`, `group` | UID/GID, shell, group membership |
| SSH key | `ansible.posix.authorized_key` | Key được phép có hoặc không có |
| Firewall | Module collection tương ứng | Rule thực tế và rule mong muốn |
| Cloud resource | Module provider | State, cấu hình và thay đổi dự kiến |

Mỗi module có mức hỗ trợ check mode khác nhau. Với resource ngoài máy chủ, việc đọc trạng thái có thể cần quyền API riêng; hãy kiểm tra tài liệu module và môi trường thật.

## 11. Lab: phát hiện drift rồi xác nhận bằng chạy thực

Lab chạy trên localhost, tạo file dưới `/tmp/ansible-check-mode-lab`. Quy trình gồm baseline sai lệch, mô phỏng, apply thật, verify và chạy lại.

Chỉ chạy trong môi trường POSIX có quyền ghi `/tmp`.

### 11.1. Chuẩn bị baseline sai lệch

Tạo `prepare-lab.yml`:

```yaml
---
- name: Tao baseline co sai lech
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-check-mode-lab

  tasks:
    - name: Tao thu muc lab
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0755"

    - name: Tao file sai lech
      ansible.builtin.copy:
        content: |
          environment=dev
          listen_port=8000
          log_level=debug
        dest: "{{ lab_dir }}/app.conf"
        mode: "0644"
```

Chạy:

```bash
ansible-playbook -i localhost, prepare-lab.yml
```

Baseline cố tình đặt môi trường dev, port 8000 và log level debug.

### 11.2. Khai báo desired state

Tạo `deploy-lab.yml`:

```yaml
---
- name: Dat cau hinh mong muon
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-check-mode-lab
    desired_config: |
      environment=staging
      listen_port=8080
      log_level=info

  tasks:
    - name: Doc metadata truoc cap nhat
      ansible.builtin.stat:
        path: "{{ lab_dir }}/app.conf"
        get_checksum: true
      register: before_config

    - name: Hien thi baseline
      ansible.builtin.debug:
        msg:
          - "exists={{ before_config.stat.exists }}"
          - "mode={{ before_config.stat.mode | default('missing') }}"
          - "checksum={{ before_config.stat.checksum | default('missing') }}"

    - name: Dua file ve desired state
      ansible.builtin.copy:
        content: "{{ desired_config }}"
        dest: "{{ lab_dir }}/app.conf"
        mode: "0640"
        backup: true

    - name: Doc metadata sau task copy
      ansible.builtin.stat:
        path: "{{ lab_dir }}/app.conf"
        get_checksum: true
      register: after_config

    - name: Xac nhan file co metadata dung
      ansible.builtin.assert:
        that:
          - after_config.stat.exists
          - after_config.stat.isreg
          - after_config.stat.mode == '0640'
        fail_msg: "File chua dat metadata mong muon."
```

Trong check mode, task `copy` dự đoán thay đổi, nhưng task `stat` sau đó vẫn đọc **trạng thái thực tế hiện có**, không đọc trạng thái tương lai sau copy mô phỏng. Assertion cuối có thể thất bại nếu baseline đang sai mode. Đây là ví dụ có chủ đích để nhận ra task sau không nhìn thấy mọi thay đổi dự kiến của task trước.

Trong quy trình review thật, tách bước xem trước khỏi bước verify sau apply. Không diễn giải assertion đọc trạng thái cũ là bằng chứng copy đã áp dụng sai.

### 11.3. Chạy check và diff

```bash
ansible-playbook -i localhost, deploy-lab.yml --check --diff
```

Quan sát:

- Task `copy` có thể báo `changed` vì nội dung và permission khác desired state.
- Diff dự kiến đổi dev/8000/debug thành staging/8080/info.
- Task `stat` vẫn đọc file hiện có vì check mode không ghi file mới xuống đĩa.
- Assertion cuối có thể thất bại vì nó xác minh trạng thái hiện tại chưa được apply.

Nếu chỉ muốn review dự đoán, có thể tạm tách phần copy/stat/assert ra playbook riêng. Giữ assertion sau apply trong một lượt chạy thật để kiểm chứng trạng thái.

### 11.4. Apply thật trên môi trường thử

Sau khi review diff và chấp nhận thay đổi, chạy:

```bash
ansible-playbook -i localhost, deploy-lab.yml
```

Lần này copy thực sự áp dụng desired state. Task stat đọc trạng thái sau thay đổi; assertion phải đạt nếu file được tạo đúng.

Kiểm tra thủ công:

```bash
cat /tmp/ansible-check-mode-lab/app.conf
stat -c '%a %U %G %n' /tmp/ansible-check-mode-lab/app.conf
```

Nội dung dự kiến:

```ini
environment=staging
listen_port=8080
log_level=info
```

Permission dự kiến là `640`. Owner/group phụ thuộc tài khoản chạy lab; ví dụ không ép root để người học có thể thực hành bằng tài khoản thường.

### 11.5. Chạy lại xác nhận idempotence

Chạy lần nữa:

```bash
ansible-playbook -i localhost, deploy-lab.yml
```

Nếu nội dung và permission đã đúng, task copy thường trả `ok`, `changed: false`. Đây là dấu hiệu playbook không tạo thay đổi lặp khi hệ thống đã đạt desired state.

Có thể dọn lab sau khi hoàn thành:

```bash
rm -rf /tmp/ansible-check-mode-lab
```

Chỉ xóa đúng thư mục lab đã tạo.

## 12. Xác nhận thực tế trên môi trường thử

Check mode giúp review trước, nhưng chỉ chạy thật trên test environment mới kiểm tra được mọi tương tác mà chế độ mô phỏng không đánh giá.

| Bước | Hành động | Bằng chứng cần giữ |
| --- | --- | --- |
| Baseline | Thu thập trạng thái bằng stat/facts/module read | Host, path, metadata và thời điểm |
| Syntax | `--syntax-check` | Kết quả cú pháp |
| Scope | `--list-hosts` | Danh sách host được chọn |
| Simulation | `--check --diff` | Task changed/ok/skipped và diff |
| Review | Xác nhận nội dung, permission, host và secret | Quyết định review |
| Test apply | Chạy thật trên host thử | Output task và kết quả |
| Verify | Stat/assert/health check | Trạng thái sau apply |
| Idempotence | Chạy lại cùng playbook | Không còn changed ngoài dự kiến |
| Expand | Rollout theo batch/serial | Tỷ lệ thành công theo host |

Sau apply, xác minh file tồn tại, đúng nội dung, owner/group/mode, service health và các thuộc tính nghiệp vụ cần thiết. `assert` chỉ xác nhận biểu thức bạn viết; nếu bỏ sót một thuộc tính quan trọng thì playbook vẫn có thể pass trong khi cấu hình chưa đúng.

## 13. Drift report trên nhiều host

Một nhóm host có thể có các trạng thái khác nhau:

| Host | Nội dung | Mode | Kết luận |
| --- | --- | --- | --- |
| `web01` | Giống desired | `0640` | Khớp |
| `web02` | Khác desired | `0644` | Drift nội dung và permission |
| `web03` | Giống desired | `0644` | Drift permission |
| `web04` | Không tồn tại | — | Thiếu file |

Chạy check mode với group có thể cho thấy host nào dự kiến changed. Đọc kết quả theo từng host; không kết luận toàn nhóm đúng chỉ vì một số host trả ok.

Có thể giới hạn một host:

```bash
ansible-playbook -i production.ini site.yml --limit web02 --check --diff
```

Sau khi review và test apply, có thể rollout theo batch:

```yaml
- name: Apply configuration gradually
  hosts: web
  serial: 1
  tasks:
    - name: Ensure application configuration
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
        mode: "0640"
      notify: Reload application

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

`serial: 1` giảm số host được xử lý cùng lúc, nhưng không tự tạo rollback và không thay thế health check. Với dịch vụ quan trọng, xác minh sau từng batch và dừng nếu health không đạt.

## 14. Bảo mật diff, log và secret

Diff có thể hiển thị các dòng thêm hoặc xóa. Nếu file chứa password, token, private configuration hoặc dữ liệu nhạy cảm, output có thể trở thành nơi rò rỉ bí mật.

Cách giảm nguy cơ:

- Không đưa secret dạng rõ vào repository.
- Dùng Ansible Vault hoặc secret manager phù hợp.
- Đặt `diff: false` cho task copy/template có nội dung nhạy cảm.
- Dùng `no_log: true` cho task cần tránh ghi kết quả nhạy cảm vào log.
- Kiểm soát người xem output CI/CD và artifact run.
- Không debug toàn bộ `hostvars` hoặc `ansible_facts` nếu có bí mật.
- Đánh giá bản backup vì file cũ cũng có thể chứa secret.

Ví dụ:

```yaml
- name: Deploy secret-bearing config without diff
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example/secret.conf
    owner: root
    group: root
    mode: "0600"
  become: true
  diff: false
  no_log: true
```

Tắt diff làm giảm khả năng review nội dung trực tiếp; với secret hãy thay bằng kiểm tra metadata, fingerprint hoặc xác minh từ ứng dụng mà không in giá trị bí mật.

`no_log` chỉ áp dụng cho task tương ứng; nó không tự che output từ task khác, shell history, file tạm hoặc hệ thống ngoài Ansible.

## 15. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `--check` báo task skipped | Module/action không hỗ trợ hoặc task phụ thuộc trạng thái chưa có | Đọc docs; test riêng trong môi trường thử |
| Check báo changed nhưng apply thật không đổi | Trạng thái đổi giữa check và apply hoặc dự đoán có giới hạn | Kiểm tra lại actual state, chạy gần nhau |
| Check báo ok nhưng apply thật thất bại | Check không xác nhận connection, quyền hay mọi điều kiện runtime | Test apply trên host thử |
| Không có diff | Module không hỗ trợ diff, task bị skip hoặc không khác biệt | Kiểm tra support và desired state |
| Diff chứa secret | Task cho phép xuất nội dung | Dùng diff false, no_log, Vault |
| Assertion sau copy fail trong check | Stat đọc trạng thái thực, không đọc trạng thái mô phỏng tương lai | Tách review và verify sau apply |
| Command không chạy trong check | Module không thể suy ra tác động tùy ý | Dùng module chuyên dụng hoặc creates/removes |
| When sai trong check | Register từ task trước thiếu output | Thiết kế flow tương thích và test riêng |
| Handler không chạy như dự kiến | Task không báo changed, bị skip hoặc fail sau notify | Kiểm tra task result và handler policy |
| Chạy diff tưởng dry run nhưng file đã đổi | Chỉ dùng --diff mà không dùng --check | Dùng cả --check --diff |
| Permission vẫn drift | Chưa khai báo owner/group/mode hoặc thiếu become | Khai báo rõ và xác minh quyền |
| Lượt chạy sau vẫn changed | Nội dung động hoặc công cụ khác tiếp tục sửa file | Ổn định template, tìm nguồn drift |
| Một số host không có kết quả | Unreachable hoặc host không thuộc phạm vi | Xem recap, pattern, limit và connection |

## 16. Checklist trước khi apply

1. Inventory và host pattern có đúng không?
2. Desired state có nguồn rõ ràng và biến đầu vào đã được xác thực chưa?
3. Module nào hỗ trợ check mode và diff mode?
4. Có command, shell, custom module hoặc `check_mode: false` nào có thể tạo side effect không?
5. Điều kiện when có phụ thuộc register/facts chỉ có lúc chạy thật không?
6. Diff có thể chứa secret không?
7. Permission, owner, group và backup đã được review chưa?
8. Có task skipped hoặc host unreachable ngoài dự kiến không?
9. Môi trường thử có tương đồng OS, package, service và quyền với production không?
10. Có verification sau apply và chạy lại để xác nhận idempotence không?
11. Có kế hoạch dừng/rollback nếu health check thất bại không?
12. Kết quả được lưu lại theo host, inventory và phiên bản playbook chưa?

## 17. Bài tập tự kiểm tra

### Bài tập 1: phân biệt check và diff

Giải thích sự khác nhau giữa:

- `ansible-playbook site.yml --check`
- `ansible-playbook site.yml --diff`
- `ansible-playbook site.yml --check --diff`

Nêu lệnh nào có thể áp dụng thay đổi thật.

### Bài tập 2: phát hiện drift metadata

File cần mode `0640` nhưng stat trả `0644`. Viết task assert để báo drift và task file để sửa mode. Giải thích vì sao assert không tự sửa file.

### Bài tập 3: giới hạn check mode

Một playbook chạy command thay cấu hình rồi đọc output qua register. Giải thích vì sao check mode có thể không có output như lần chạy thật. Đề xuất dùng module chuyên dụng, `creates`/`removes` hoặc phép kiểm tra chỉ đọc.

### Bài tập 4: review diff

Cho diff:

```diff
-environment=dev
-listen_port=8000
-log_level=debug
+environment=production
+listen_port=8080
+log_level=info
```

Kiểm tra host có đúng production không, port có trùng dịch vụ khác không, log level có ảnh hưởng điều tra sự cố không, file có secret không và có cần validate/health check không.

### Bài tập 5: quy trình hoàn chỉnh

Thiết kế quy trình cho nhóm web server: baseline, syntax-check, list-hosts, check/diff trên một host thử, review, apply trên test environment, verify nội dung/mode/service, chạy lại và rollout theo serial.

### Câu hỏi tự kiểm tra

1. Configuration drift là gì?
2. Vì sao check mode không phải transaction?
3. `--diff` riêng lẻ có thể thay đổi hệ thống không?
4. Khi nào module không thể dự đoán trạng thái trong check mode?
5. Vì sao stat sau copy trong check mode vẫn có thể đọc nội dung cũ?
6. `check_mode: false` tác động thế nào khi chạy `--check`?
7. Vì sao command/shell không thể mô phỏng tổng quát?
8. `creates` và `removes` giúp Ansible suy luận điều gì?
9. Vì sao cần chạy thật trên môi trường thử sau khi review diff?
10. Làm thế nào xác nhận playbook idempotent?
11. Diff có thể làm lộ dữ liệu nào?
12. Khi host có drift nhưng host khác đã đúng, cần đọc kết quả theo cách nào?

**Tiêu chí hoàn thành:** Bạn xác định được drift theo desired state, dùng `--check --diff` đúng mục đích, giải thích giới hạn mô phỏng, apply trên môi trường thử, xác minh trạng thái thực và chứng minh lần chạy tiếp theo không tạo thay đổi ngoài dự kiến.

## Tài liệu tham khảo

- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)

