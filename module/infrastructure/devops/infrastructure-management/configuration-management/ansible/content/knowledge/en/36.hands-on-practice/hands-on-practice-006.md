# Chứng minh tính lặp lại không đổi và phát hiện sai lệch cấu hình

## 1. Mục tiêu của bài thực hành

Trong quản lý cấu hình bằng Ansible, một playbook tốt không chỉ chạy thành công một lần. Khi hệ thống đã ở trạng thái mong muốn, **chạy lại cùng playbook với cùng đầu vào không nên tạo thêm thay đổi**. Đồng thời, nếu ai đó sửa cấu hình ngoài quy trình Ansible, đội vận hành cần **phát hiện được sai lệch (configuration drift)**, xác định mức ảnh hưởng, rồi đưa hệ thống về trạng thái chuẩn sau khi được phép.

Ví dụ: playbook triển khai tệp cấu hình `/etc/ansible-idempotence-lab/catalog.conf` với `log_level=info`. Lần chạy đầu tạo tệp; lần thứ hai phải giữ nguyên. Nếu một người sửa tệp thành `log_level=debug`, lần kiểm tra kế tiếp phải báo **không còn tuân thủ** mà không cần thay đổi hệ thống. Chạy playbook hội tụ sau đó sẽ khôi phục `log_level=info`.

Bài nằm trong chương **Thực hành** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Bài kết hợp các kỹ năng inventory, kết nối SSH, playbook, module `file`/`template`, biến Jinja2, tổ chức role, xử lý secret bằng Vault và cách vận hành nhiều máy Linux nhất quán.

Hoàn thành bài này, bạn có thể:

1. Phân biệt **idempotence**, **drift detection** và **drift remediation**.
2. Viết một role Ansible có trạng thái đích rõ, đầu vào xác định và sử dụng các modules khai báo.
3. Chứng minh bằng **lần chạy thực thứ hai** rằng các tasks không báo thêm `changed`.
4. Dùng `check_mode`/`diff_mode` và assertions để phát hiện drift mà **không tự sửa cấu hình**.
5. Đối chiếu nội dung và metadata của tệp bằng phép kiểm tra độc lập, không chỉ tin cờ `changed`.
6. Cố ý tạo hai loại drift trong lab, xác minh phát hiện, khôi phục rồi thử lại.
7. Thiết kế quy trình kiểm tra định kỳ/CI và xử lý các trường hợp giả dương, giả âm.

> **Giới hạn an toàn:** Toàn bộ ví dụ ghi vào `/etc/ansible-idempotence-lab/` trên **Linux VM/container lab có quyền quản trị và không phục vụ production**. Không chạy playbook cố ý tạo drift trên máy đang vận hành thật. Địa chỉ IP trong tài liệu thuộc dải dùng cho ví dụ, phải thay bằng máy lab của bạn.

## 2. Ba khái niệm không được đánh đồng

| Khái niệm | Câu hỏi trả lời | Dấu hiệu mong muốn | Có thay đổi hệ thống không? |
| --- | --- | --- | --- |
| **Idempotence (tính lặp lại không đổi)** | Chạy lặp cùng khai báo trên trạng thái đã chuẩn có tiếp tục thay đổi không? | Lần chạy hội tụ đầu có thể `changed`; lần tiếp theo `changed=0` và trạng thái không đổi | Lần đầu có thể có; lần thứ hai không nên |
| **Drift detection** | Hiện trạng có khác trạng thái chuẩn đã phê duyệt không? | Audit dự báo khác biệt, trả trạng thái không tuân thủ | **Không** nếu dùng phương pháp kiểm tra phù hợp |
| **Drift remediation** | Có thể đưa hiện trạng lệch trở lại chuẩn không? | Playbook chỉnh đúng các giá trị lệch, sau đó audit PASS | **Có**, và phải có quyền/change policy |

Về mô hình, gọi `D` là trạng thái mong muốn, `S` là trạng thái quan sát và `T(S, D)` là kết quả của một lần hội tụ Ansible. Khi đầu vào và môi trường không thay đổi, tính idempotent mong muốn:

\[
T(T(S,D),D)=T(S,D)
\]

Đối với tài nguyên đã hội tụ, một lần chạy tiếp theo không nên làm thay đổi trạng thái hệ thống. Tuy nhiên, `changed: false` do Ansible báo cáo là **thông tin từ module**, không phải bằng chứng toán học rằng không có side effect. Một task `command` được đặt `changed_when: false` vẫn có thể sửa dữ liệu. Vì vậy, bài thực hành kết hợp:

- **Bằng chứng điều phối:** lần chạy thứ hai không báo thay đổi.
- **Bằng chứng trạng thái:** nội dung, quyền và loại tệp được đọc lại từ host.
- **Bằng chứng phát hiện:** sau khi cố ý làm lệch, audit phát hiện và cho kết quả thất bại, nhưng không tự sửa.
- **Bằng chứng khôi phục:** chạy lại role đưa giá trị về đúng chuẩn, audit trở lại PASS.

### Thay đổi trạng thái mong muốn chưa chắc là drift

Nếu người quản trị đổi biến trong Git từ `log_level: info` sang `log_level: warning` theo yêu cầu đã phê duyệt, lần chạy tiếp theo báo `changed: true` là **hành vi đúng**, không phải mất idempotence. Drift là khi **trạng thái thực tế khác với trạng thái mong muốn hiện hành**; muốn phân biệt thay đổi có chủ đích và ngoài luồng phải biết commit, inventory, biến và phiên bản runtime đang là nguồn sự thật.

## 3. Sơ đồ vòng đời của lab

```mermaid
flowchart TD
    A["Chốt inventory + vars + role template"] --> B["Lần 1: site.yml hội tụ"]
    B --> C["Lần 2: site.yml và assert-repeat.yml"]
    C --> D{"Có task changed?"}
    D -- Có --> X["Điều tra tính lặp lại"]
    D -- Không --> E["audit.yml + verify-state.yml PASS"]
    E --> F["drift.yml: sửa 1 host lab ngoài chuẩn"]
    F --> G["audit.yml --check/diff"]
    G --> H{"Phát hiện lệch?"}
    H -- Không --> Y["Kiểm tra lại coverage của audit"]
    H -- Có --> I["Đánh giá nguyên nhân + phê duyệt remediation"]
    I --> J["site.yml --limit lab-01"]
    J --> K["audit và phép đo độc lập PASS"]
```

**Quan trọng:** Mũi tên từ phát hiện drift sang remediation là **quyết định vận hành**, không phải hành động tự động mặc định. Trong production có thể cần mở ticket, chờ phê duyệt, kiểm tra health và rollback trước khi sửa.

## 4. Môi trường và điều kiện an toàn

Lab dùng hai Linux hosts giả định, quản trị qua SSH:

| Host | Địa chỉ tài liệu | Vai trò | Phạm vi kiểm tra |
| --- | --- | --- | --- |
| `lab-01` | `192.0.2.11` | VM Linux thử nghiệm | Được phép cố ý tạo drift và khôi phục |
| `lab-02` | `192.0.2.12` | VM Linux thử nghiệm | Làm máy đối chứng, không bị chỉnh ngoài luồng |

Cần chuẩn bị:

- Một **control node** có `ansible-core` phù hợp, kết nối SSH tới hai VM và đã xác minh host keys.
- Tài khoản `automation` trên VM có quyền `become` theo chính sách. Ví dụ ghi tệp dưới `/etc`, nên cần quyền phù hợp.
- Một repository lab được phép chỉnh sửa; không dùng credentials production hoặc toàn bộ inventory tổ chức.
- Không có service thật nào phụ thuộc thư mục `/etc/ansible-idempotence-lab`; tên `catalog` chỉ minh họa.
- Đồng bộ đầu vào: cùng playbook, role, inventory, biến, Ansible/collection versions trong các lần đo.

Không cần cài ứng dụng web hay mở HTTP port để thực hành tệp cấu hình này. Bài cố tình tách bài toán **hội tụ tệp** khỏi bài toán **restart/availability** để bằng chứng đơn giản và kiểm tra được.

### Tài khoản và bí mật

Dùng SSH key hoặc SSH agent của lab. Nếu `become` cần password, nhập từ nguồn an toàn như `--ask-become-pass` hoặc credential injection của Controller/CI. **Không** đặt `ansible_password` hay `ansible_become_password` plaintext trong Git.

Ansible Vault có thể mã hóa biến bí mật của inventory, nhưng bài này **không cần secret để chứng minh idempotence**. Tránh đưa secrets vào các file thử drift, vì `--diff` có thể hiển thị khác biệt rõ nội dung cấu hình ra log.

## 5. Cấu trúc project thực hành

Để mọi playbooks sử dụng **cùng role làm nguồn trạng thái chuẩn**, ta tổ chức như sau:

```text
ansible-idempotence-lab/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── lab_linux.yml
├── roles/
│   └── catalog_lab/
│       ├── tasks/
│       │   └── main.yml
│       └── templates/
│           └── catalog.conf.j2
├── site.yml
├── assert-repeat.yml
├── audit.yml
├── verify-state.yml
└── drift.yml
```

Những tệp trong sơ đồ là **tệp mà người học sẽ tự tạo tại project lab**. Chúng không phải là các file khác của module đang được sửa. Trong workflow thực tế, đặt project dưới Git, review thay đổi template và group vars, đồng thời pin Ansible runtime trong Execution Environment nếu tổ chức dùng CI/AWX.

## 6. Inventory và biến trạng thái mong muốn

### 6.1. Inventory giới hạn đúng lab

`inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    lab_linux:
      hosts:
        lab-01:
          ansible_host: 192.0.2.11
        lab-02:
          ansible_host: 192.0.2.12
```

Thay IP bằng các Linux VM mà bạn **được phép quản trị**. Trước mỗi lệnh thực thi, kiểm tra danh sách host và dùng `--limit` khi cần. Không chạy các thao tác làm drift trên inventory mặc định của một máy quản trị dùng chung.

### 6.2. Cấu hình Ansible

`ansible.cfg`:

```ini
[defaults]
inventory = inventories/lab/hosts.yml
host_key_checking = True
interpreter_python = auto
```

Giữ host key verification để tránh gửi credentials vào máy không tin cậy. Nếu chạy qua execution environment, xác định đúng file `ansible.cfg` và đường dẫn inventory **bên trong container**.

### 6.3. Group vars ổn định, không chứa timestamp hay ngẫu nhiên

`inventories/lab/group_vars/lab_linux.yml`:

```yaml
---
app_environment: lab
app_log_level: info
app_port: 8080
app_feature_enabled: false
ansible_user: automation
```

Đây là **trạng thái mong muốn**. Không đưa các biểu thức như `lookup('pipe', 'date ...')`, `now()` hay giá trị `random` vào nội dung cấu hình mỗi lần chạy trừ khi thật sự cần thay đổi mỗi lần. Một giá trị được sinh lại liên tục làm module `template` nhìn thấy dữ liệu khác và báo `changed`, dù người dùng không thay yêu cầu nghiệp vụ.

### 6.4. Template deterministic

`roles/catalog_lab/templates/catalog.conf.j2`:

```jinja2
# Managed by Ansible; do not edit manually.
environment={{ app_environment }}
log_level={{ app_log_level }}
port={{ app_port | int }}
feature_enabled={{ 'true' if app_feature_enabled | bool else 'false' }}
```

Với các biến ở trên, tệp được tạo trên host sẽ có nội dung:

```ini
# Managed by Ansible; do not edit manually.
environment=lab
log_level=info
port=8080
feature_enabled=false
```

Mỗi dòng có đầu vào cố định. Các giá trị như port được ép kiểu rõ ràng; cờ boolean dùng chuỗi `true`/`false` theo format của file lab. Tệp này không chứa credential.

## 7. Role chuẩn hóa thư mục và tệp

`roles/catalog_lab/tasks/main.yml`:

```yaml
---
- name: Đảm bảo thư mục cấu hình tồn tại với quyền chuẩn
  ansible.builtin.file:
    path: /etc/ansible-idempotence-lab
    state: directory
    owner: root
    group: root
    mode: "0755"
  register: catalog_dir_result

- name: Đảm bảo tệp cấu hình khớp template đã duyệt
  ansible.builtin.template:
    src: catalog.conf.j2
    dest: /etc/ansible-idempotence-lab/catalog.conf
    owner: root
    group: root
    mode: "0644"
  register: catalog_config_result
```

Hai module này đều mô tả **trạng thái đích**, không ra lệnh “tạo lại tệp mỗi lần”. Module `file` so sánh existence, owner, group và mode; `template` so sánh nội dung được render cùng metadata, chỉ cập nhật khi cần.

Các điểm cần hiểu:

- `state: directory` bảo đảm thư mục có mặt, không nhất thiết tạo lại khi đã đúng.
- `mode: "0755"` và `mode: "0644"` được đặt trong dấu nháy để tránh cách diễn giải số bát phân khác nhau giữa YAML parsers.
- `src: catalog.conf.j2` tự được Ansible tìm trong thư mục `templates/` của role.
- `register` lưu kết quả `changed` để các playbook kiểm tra dùng lại; biến được lưu trong context của host sau khi task chạy.
- Không có task `shell: echo ... > /etc/...` vì lệnh thủ công dễ không có thông tin trạng thái rõ, khó dự đoán trong check mode và khó kiểm soát idempotence.

**Giới hạn của lab:** quyền file `0644` là phù hợp vì dữ liệu mẫu không nhạy cảm. Nếu tệp chứa mật khẩu hoặc token, phải chọn mode phù hợp hơn, cân nhắc Vault/secret manager và tắt hiển thị diff với nội dung bí mật.

## 8. Playbook hội tụ trạng thái lần đầu

`site.yml`:

```yaml
---
- name: Đưa cấu hình lab về trạng thái mong muốn
  hosts: lab_linux
  become: true
  gather_facts: false
  strategy: linear
  serial: 1
  roles:
    - catalog_lab
```

`serial: 1` giúp học viên quan sát từng host trong lab và thu hẹp ảnh hưởng. Nó **không phải điều kiện bắt buộc để role idempotent**. Độ đồng thời của play không làm thay đổi định nghĩa trạng thái chuẩn, dù có thể ảnh hưởng hiệu năng và các dịch vụ chia sẻ khác.

### 8.1. Preflight

Chạy từ thư mục gốc `ansible-idempotence-lab/`:

```bash
ansible --version
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/lab/hosts.yml site.yml --syntax-check

# Nếu VM đã có Python và hỗ trợ module ping:
ansible -i inventories/lab/hosts.yml lab_linux -m ansible.builtin.ping
```

`ansible.builtin.ping` kiểm tra khả năng Ansible chạy Python module qua kết nối, **không phải ICMP ping**. `--syntax-check` xác minh cấu trúc playbook, nhưng không chứng minh credentials, tệp đích và quyền `become` đã đúng. Với VM chưa có Python hoặc thiếu quyền truy cập, cần xử lý môi trường lab trước.

Nếu tài khoản lab cần nhập mật khẩu sudo thay vì có cơ chế credential injection hợp lệ, người vận hành có thể thêm `--ask-become-pass`; tuyệt đối không chèn mật khẩu trực tiếp vào ví dụ command.

### 8.2. Lần chạy thứ nhất: tạo trạng thái chuẩn

```bash
ansible-playbook -i inventories/lab/hosts.yml site.yml
```

Trên VM mới chưa có thư mục và tệp, kỳ vọng **mỗi host có hai task thay đổi**:

```text
TASK [catalog_lab : Đảm bảo thư mục cấu hình tồn tại ...]
changed: [lab-01]

TASK [catalog_lab : Đảm bảo tệp cấu hình khớp template ...]
changed: [lab-01]

PLAY RECAP
lab-01 : ok=2 changed=2 unreachable=0 failed=0
lab-02 : ok=2 changed=2 unreachable=0 failed=0
```

Đây là **kết quả minh họa**, không phải output đã chạy trên máy thật. Nếu một VM đã có đúng thư mục/tệp từ trước, số `changed` có thể ít hơn. Nếu kết quả có `failed` hoặc `unreachable` thì chưa có bằng chứng cấu hình đã hội tụ.

### 8.3. Lần chạy thứ hai: chứng minh không đổi

Ngay sau lần đầu thành công, **không sửa Git, inventory, vars, Python hoặc VM**, chạy lại:

```bash
ansible-playbook -i inventories/lab/hosts.yml site.yml
```

Kỳ vọng:

```text
PLAY RECAP
lab-01 : ok=2 changed=0 unreachable=0 failed=0
lab-02 : ok=2 changed=0 unreachable=0 failed=0
```

Đây là bằng chứng quan sát rằng modules không báo thay đổi khi đã có cùng trạng thái và đầu vào. **Chưa dừng ở đây**: cần kiểm tra độc lập nội dung/permissions và khả năng phát hiện sai lệch. `changed=0` cũng có thể xuất hiện khi task bị `skip` do điều kiện sai hoặc khi ai đó cố tình viết `changed_when: false` cho task thực sự sửa hệ thống.

## 9. Một phép thử thứ ba: assertion cho lần chạy lặp

Thay vì chỉ đọc `PLAY RECAP` bằng mắt, tạo `assert-repeat.yml` để một lần chạy **thực** lặp lại role và thất bại nếu role còn cập nhật gì:

```yaml
---
- name: Chứng minh role không thay đổi khi trạng thái đã chuẩn
  hosts: lab_linux
  become: true
  gather_facts: false
  serial: 1
  roles:
    - catalog_lab
  tasks:
    - name: Khẳng định cả thư mục và tệp không cần thay đổi
      ansible.builtin.assert:
        that:
          - not catalog_dir_result.changed
          - not catalog_config_result.changed
        success_msg: "Idempotence PASS: không có thay đổi ở hai tài nguyên"
        fail_msg: "Idempotence FAIL: có tài nguyên vẫn được cập nhật"
```

Lệnh:

```bash
# Chỉ chạy sau khi site.yml đã thành công lần đầu.
ansible-playbook -i inventories/lab/hosts.yml assert-repeat.yml
```

Nếu trạng thái đã đúng, role chạy lại và hai biến `catalog_dir_result.changed` cùng `catalog_config_result.changed` đều là `false`. Task `assert` trả PASS; đây là một **cổng kiểm tra idempotence tự động**.

**Phân biệt với audit:** nếu hiện trạng đã lệch, `assert-repeat.yml` sẽ **sửa drift trước**, rồi assertion báo FAIL do đã có `changed`. Vì thế **không dùng playbook này làm phương thức phát hiện không thay đổi hệ thống**. Muốn phát hiện mà không sửa, dùng `audit.yml` trong mục tiếp theo.

## 10. Audit drift ở chế độ không ghi

Một cách tái sử dụng nguồn trạng thái chuẩn là **import cùng role trong check mode**, ghi nhận mỗi task có dự báo thay đổi hay không, rồi dùng assertion quyết định PASS/FAIL. Trong lab này role chỉ gồm các module `file` và `template`, đều hỗ trợ check mode.

`audit.yml`:

```yaml
---
- name: Đối chiếu thực tế với trạng thái mong muốn mà không sửa
  hosts: lab_linux
  become: true
  gather_facts: false
  serial: 1
  tasks:
    - name: Kiểm tra thư mục gốc đang tồn tại
      ansible.builtin.stat:
        path: /etc/ansible-idempotence-lab
      register: audit_directory

    - name: Không tiếp tục render nếu thư mục gốc bị mất
      ansible.builtin.assert:
        that:
          - audit_directory.stat.isdir | default(false)
        fail_msg: "Drift: thư mục cấu hình không còn tồn tại"

    - name: So sánh bằng cùng role nhưng ở check mode
      ansible.builtin.import_role:
        name: catalog_lab
      check_mode: true
      diff: true

    - name: Báo không tuân thủ nếu bất kỳ tài nguyên nào lệch
      ansible.builtin.assert:
        that:
          - not catalog_dir_result.changed
          - not catalog_config_result.changed
        success_msg: "Audit PASS: nội dung và metadata đúng chuẩn"
        fail_msg: >-
          Audit FAIL: có drift ở directory hoặc catalog.conf;
          kiểm tra diff và yêu cầu phê duyệt trước remediation
```

Ở `audit.yml`, keyword `check_mode: true` đặt trên `import_role` sẽ áp vào các tasks được import. Chúng **dự báo** thay đổi nhưng không ghi lại file. `diff: true` giúp hiển thị khác biệt mà module `template`/`file` có thể cung cấp; chỉ dùng với **tệp không nhạy cảm của lab**.

Task `stat` và `assert` trước khi import giúp kết quả rõ ràng khi thư mục cha bị xóa. Nếu bỏ kiểm tra, việc template dự báo tạo file dưới một thư mục chưa được tạo thực tế trong check mode có thể gây lỗi khó hiểu.

Chạy audit khi trạng thái đã chuẩn:

```bash
ansible-playbook -i inventories/lab/hosts.yml audit.yml --diff
```

Kỳ vọng: `Audit PASS`, `catalog_dir_result.changed=false` và `catalog_config_result.changed=false`. Khi có drift, các task `file`/`template` có thể hiển thị `changed` dự đoán, và task `assert` làm play kết thúc lỗi. **`changed` trong check mode không nghĩa là đã thật sự ghi file**.

### Cảnh báo về check mode

`check_mode` không phải sandbox cho mọi module/role. Một số modules không hỗ trợ đầy đủ, có task bị skip, có API trả kết quả mô phỏng không chính xác, còn `command`/`shell` dùng không đúng vẫn có thể gây side effects nếu ép chạy. Trước khi dùng audit cho role khác, hãy kiểm tra **mức hỗ trợ check mode của từng module** và tuyệt đối không đưa các task tự ý vượt check mode vào quy trình audit.

Nếu role có task cần tạo resource cha rồi sử dụng ngay trong một lần chạy `--check`, audit có thể thất bại vì resource cha chưa thật sự được tạo. Bài mẫu giải quyết điều này bằng việc yêu cầu baseline tồn tại và kiểm tra thư mục trước.

## 11. Đọc trực tiếp trạng thái: thêm một phép kiểm chứng độc lập

Một role báo `changed=false` có thể vẫn sai nghiệp vụ nếu bản thân template chứa lỗi. Để tránh tin duy nhất vào cơ chế so sánh của role, ta kiểm tra **file thực tế từ host** bằng `ansible.builtin.stat` và `ansible.builtin.slurp`.

`verify-state.yml`:

```yaml
---
- name: Xác minh dữ liệu và quyền file thực tế trên VM lab
  hosts: lab_linux
  become: true
  gather_facts: false
  tasks:
    - name: Đọc metadata file và checksum SHA-256
      ansible.builtin.stat:
        path: /etc/ansible-idempotence-lab/catalog.conf
        checksum_algorithm: sha256
      register: observed_file

    - name: Xác nhận đây là regular file, đúng owner và mode
      ansible.builtin.assert:
        that:
          - observed_file.stat.isreg | default(false)
          - observed_file.stat.pw_name == 'root'
          - observed_file.stat.gr_name == 'root'
          - observed_file.stat.mode == '0644'

    - name: Đọc nội dung file thực tế từ host
      ansible.builtin.slurp:
        src: /etc/ansible-idempotence-lab/catalog.conf
      register: observed_content
      no_log: true

    - name: Đối chiếu một số giá trị nghiệp vụ quan trọng
      ansible.builtin.assert:
        that:
          - "'environment=lab' in (observed_content.content | b64decode).splitlines()"
          - "'log_level=info' in (observed_content.content | b64decode).splitlines()"
          - "'port=8080' in (observed_content.content | b64decode).splitlines()"
          - "'feature_enabled=false' in (observed_content.content | b64decode).splitlines()"
        success_msg: "Trạng thái nghiệp vụ và permissions PASS"
        fail_msg: "Giá trị cấu hình thực tế không đạt yêu cầu"
      no_log: true

    - name: Chỉ thông báo mã kiểm tra, không xuất nội dung file
      ansible.builtin.debug:
        msg: >-
          host={{ inventory_hostname }}
          file_sha256={{ observed_file.stat.checksum }}
          permissions={{ observed_file.stat.mode }}
```

Đây là **kiểm tra đọc trạng thái**: `stat` không cập nhật metadata, `slurp` đọc nội dung rồi trả về dạng Base64. Dù dữ liệu lab không nhạy cảm, `no_log: true` ở task đọc/so sánh giúp minh họa nguyên tắc không đẩy toàn bộ file cấu hình vào log.

Điều kiện so khớp ở ví dụ xác nhận **các dòng quan trọng**, không bảo đảm toàn bộ file không có dòng dư. `audit.yml` so sánh toàn bộ nội dung theo template, còn `verify-state.yml` xác minh một số yêu cầu nghiệp vụ và metadata bằng phương pháp khác. Dùng cả hai giúp giảm nguy cơ bỏ sót.

### Checksum giúp gì và không giúp gì?

`observed_file.stat.checksum` là dấu vân tay của nội dung file, hữu ích để so sánh trước/sau. Nếu checksum thay đổi giữa hai lần kiểm tra trong khi template mong muốn không đổi, có dấu hiệu nội dung bị sửa. Nhưng checksum **không đo** owner/mode và không chứng minh nguồn thay đổi; cần kết hợp `stat` metadata, template diff và audit logs.

Chạy:

```bash
ansible-playbook -i inventories/lab/hosts.yml verify-state.yml
```

## 12. Cố ý tạo drift nội dung trên một host lab

Sau khi hoàn thành lần chạy thứ hai và `audit.yml` PASS, ta giả lập một chỉnh sửa ngoài quy trình chuẩn. Không sửa source trong Git; thay vào đó tạo lệch **trên file đích của đúng một VM lab**.

`drift.yml`:

```yaml
---
- name: Cố ý tạo content drift trên một VM lab duy nhất
  hosts: lab-01
  become: true
  gather_facts: false
  tasks:
    - name: Sửa log_level ngoài trạng thái mong muốn
      ansible.builtin.lineinfile:
        path: /etc/ansible-idempotence-lab/catalog.conf
        regexp: '^log_level='
        line: log_level=debug
        create: false
```

`lineinfile` ở đây **không phải cách triển khai trạng thái chuẩn**; nó mô phỏng một thao tác ngoài nguồn sự thật khiến file bị đổi từ `info` sang `debug`. Lệnh này chạy trên **lab-01**, không đụng `lab-02`.

### 12.1. Thực hiện drift có kiểm soát

```bash
# Phải kiểm tra đúng phạm vi trước.
ansible-playbook -i inventories/lab/hosts.yml drift.yml --list-hosts

# Chỉ trên host lab đã chỉ định.
ansible-playbook -i inventories/lab/hosts.yml drift.yml
```

Trạng thái mong muốn vẫn là `app_log_level: info` trong `group_vars`, nhưng file trên `lab-01` giờ có `log_level=debug`. Trên `lab-02` file vẫn là `log_level=info`. Đây là **content drift thực sự** đối với trạng thái mong muốn hiện tại.

### 12.2. Phát hiện nhưng không sửa

```bash
# Audit chỉ host đã được cố ý làm lệch.
ansible-playbook -i inventories/lab/hosts.yml \
  audit.yml --limit lab-01 --diff

# Kiểm tra nội dung nghiệp vụ độc lập, cũng chỉ đọc.
ansible-playbook -i inventories/lab/hosts.yml \
  verify-state.yml --limit lab-01
```

Kỳ vọng:

- Task `file` trong role audit báo không cần đổi thư mục.
- Task `template` ở check mode **dự báo thay đổi** và `--diff` có thể hiển thị `log_level=debug` → `log_level=info`.
- Assertion cuối `audit.yml` báo **FAIL**; process `ansible-playbook` trả exit code khác 0.
- `verify-state.yml` báo FAIL vì file thực tế không có dòng `log_level=info`.
- **Quan trọng:** sau khi audit, file trên `lab-01` **vẫn là `debug`** vì không chạy remediation.

Nếu audit báo PASS dù file vẫn `debug`, phải điều tra ngay: có thể đang dùng sai inventory/host, sai role/template, task bị skip, check mode không được hỗ trợ hoặc nguồn biến đã thay đổi ngoài dự kiến.

### 12.3. Khôi phục về chuẩn sau khi đã xác nhận nguyên nhân

```bash
# Lệnh này CÓ THAY ĐỔI hệ thống: chỉ dùng sau khi được phép.
ansible-playbook -i inventories/lab/hosts.yml \
  site.yml --limit lab-01

# Chứng minh đã về trạng thái chuẩn.
ansible-playbook -i inventories/lab/hosts.yml \
  audit.yml --limit lab-01 --diff
ansible-playbook -i inventories/lab/hosts.yml \
  verify-state.yml --limit lab-01
ansible-playbook -i inventories/lab/hosts.yml \
  assert-repeat.yml --limit lab-01
```

Lần `site.yml` đầu tiên sau drift được **mong đợi `changed=1` ở task template** trên `lab-01`, vì đó là remediation có chủ đích. Các lần audit và kiểm tra tiếp theo phải PASS, `assert-repeat.yml` không báo thay đổi nữa.

## 13. Tạo drift metadata và phát hiện sai lệch quyền

Drift không chỉ là nội dung. Một tệp có thể có đúng các dòng cấu hình nhưng quyền `0600` thay vì `0644`, chủ sở hữu khác chuẩn, hoặc bị chuyển thành symlink. Vì thế role đặt `owner`, `group` và `mode` tường minh.

### 13.1. Cố ý đổi quyền file trong lab

Không cần thêm file playbook mới; dùng ad-hoc module trên `lab-01`:

```bash
# CÓ THAY ĐỔI quyền file trên lab-01, không dùng production.
ansible -i inventories/lab/hosts.yml lab-01 \
  -b -m ansible.builtin.file \
  -a 'path=/etc/ansible-idempotence-lab/catalog.conf mode=0600'
```

Lần này nội dung file vẫn đúng, nhưng metadata `mode` lệch chuẩn. Chạy:

```bash
ansible-playbook -i inventories/lab/hosts.yml audit.yml \
  --limit lab-01 --diff

ansible-playbook -i inventories/lab/hosts.yml verify-state.yml \
  --limit lab-01
```

`audit.yml` có thể báo task `template` cần sửa metadata dù nội dung Jinja2 không đổi; `verify-state.yml` báo FAIL tại `observed_file.stat.mode == '0644'`. Trạng thái file vẫn `0600` sau audit.

Khôi phục:

```bash
ansible-playbook -i inventories/lab/hosts.yml site.yml \
  --limit lab-01
ansible-playbook -i inventories/lab/hosts.yml audit.yml \
  --limit lab-01
```

**Lưu ý về mức độ nghiêm trọng:** Mode `0600` thay cho `0644` trong file ví dụ chủ yếu là vi phạm chuẩn đã khai báo; với file chứa secrets, `0600` đôi khi là quyền an toàn hơn. Không tự động “mở rộng quyền để đúng template” khi chính sách bảo mật hoặc loại dữ liệu thực tế yêu cầu hạn chế hơn. Trạng thái chuẩn phải được thiết kế đúng trước khi áp dụng hàng loạt.

### 13.2. Nếu role không khai báo metadata thì sao?

Nếu template chỉ đặt `dest` và `src` mà không chỉ rõ `mode`, `owner` và `group`, module có thể không kiểm soát những thuộc tính đó theo mong đợi. Một drift về quyền có thể **không được phát hiện** vì chưa có tiêu chí chuẩn để so sánh.

Đây là khác biệt giữa **“playbook chạy không đổi”** và **“trạng thái được quản lý đầy đủ”**. Cần định nghĩa chính sách cho các thuộc tính quan trọng, không chỉ chạy lặp là xong.

## 14. Sai lệch nội dung, sai lệch khai báo và thay đổi ngoài luồng

| Tình huống | Có phải drift? | Hành động phù hợp |
| --- | --- | --- |
| Người quản trị đổi `app_log_level` từ `info` sang `warning` trong Git, PR được duyệt | **Không nhất thiết**; trạng thái mong muốn đã đổi | Chạy rollout theo change plan, kiểm tra và ghi nhận phiên bản |
| Ai đó SSH sửa file đang được role quản lý thành `debug` nhưng không đổi Git | **Có** | Audit, xác định nguyên nhân, xem xét remediation |
| Một công cụ khác được phép quản lý cùng file và thay đổi mỗi giờ | Tùy ranh giới ownership; có thể xảy ra **tranh chấp quản lý** | Quy định lại chủ sở hữu file/field, không tạo vòng tự sửa lẫn nhau |
| Template dùng `now()` và tạo dòng `generated_at` mỗi lần | Thay đổi từ **đầu vào không ổn định**, dễ tạo changed liên tục | Bỏ dữ liệu động hoặc chỉ cập nhật khi có trigger nghiệp vụ |
| Một task `shell` sửa file rồi đặt `changed_when: false` | Báo cáo trạng thái **sai** | Thay bằng module khai báo hoặc xác minh độc lập |
| Task bị skip do `when` sai; recap `changed=0` | Chưa đủ chứng minh đạt desired state | Kiểm tra số skipped và điều kiện, chạy audit/readback |
| Inventory trỏ nhầm host khác nhưng audit báo PASS | Không chứng minh host mục tiêu đã tuân thủ | Kiểm tra inventory, host IDs, `--list-hosts` và đường kết nối |
| Một tài nguyên do cloud/controller khác tự bổ sung fields | Có thể là thay đổi hợp lệ của controller khác | Xác định field ownership, chọn module/state thích hợp, tránh ép đổi |

### Một nguồn sự thật cho mỗi thuộc tính

Trong lab, role `catalog_lab` sở hữu **toàn bộ nội dung** file `catalog.conf` và metadata của file. Tránh cho một tool khác tự sửa một dòng trong file đó nếu không có cơ chế phối hợp. Trong hạ tầng thực, có thể phải phân định rõ: Ansible quản lý package và service file, còn ứng dụng tự quản lý dữ liệu động; Kubernetes controller quản lý `status`; cloud provider quản lý computed fields.

Nếu hai hệ thống cùng ép những giá trị khác nhau, audit có thể liên tục thấy drift và remediation lặp lại mãi. Đây là dấu hiệu của **conflicting desired state**, không phải lỗi nên chữa bằng cách tăng lịch chạy Ansible.

## 15. Check mode, diff mode và giới hạn chứng minh

### 15.1. `--check` so với chạy thật

`ansible-playbook --check` yêu cầu các modules hỗ trợ dự báo điều gì sẽ thay đổi, mà không thực sự áp dụng. Nó hữu ích để:

- Xem trước một thay đổi được lập kế hoạch.
- Dò xem file/metadata hiện tại lệch template hay không.
- Hỗ trợ review trong CI trước bước triển khai thật.

Nhưng:

- Có modules hỗ trợ check mode đầy đủ, một phần hoặc không hỗ trợ.
- Một số thao tác cần tài nguyên được tạo ở task trước, khiến check mode không có hiện trạng cần thiết để tiếp tục.
- Có external API không trả đủ dữ liệu, hoặc module dự báo khác với thực thi thật.
- Chạy `--check` không thay thế **lần chạy thực thứ hai** để chứng minh module thật sự hội tụ ổn định.

`audit.yml` đặt `check_mode: true` trực tiếp lên việc import role để tránh người dùng vô tình quên `--check` khi gọi audit; đây là một lựa chọn thiết kế **phù hợp với role hai module đã kiểm tra trong bài**, không phải cách thần kỳ làm mọi task trong mọi role đều read-only.

### 15.2. `--diff` có thể lộ dữ liệu nhạy cảm

`--diff` có thể hiển thị dòng bị xóa/thêm và nội dung file. Không bật mặc định trên file chứa password, token, private key, keytab hoặc thông tin cá nhân. Với task nhạy cảm:

```yaml
- name: Áp dụng cấu hình nhạy cảm mà không công khai diff
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example/secret.conf
    owner: root
    group: root
    mode: "0600"
  diff: false
  no_log: true
```

`secret.conf.j2` và `/etc/example/secret.conf` chỉ minh họa cho một hệ thống khác, **không thuộc lab hiện tại**. `no_log: true` giảm rò rỉ qua output của task nhưng không thể bảo vệ secrets khỏi mã độc đã có quyền chạy trên controller.

Khi cần báo drift của secret, có thể dựa vào trạng thái compliance/metadata, một digest được quản lý có kiểm soát hoặc hệ thống secret manager, không in giá trị rõ vào CI log. Chú ý: hash của dữ liệu ít entropy cũng có thể làm lộ thông tin qua dò đoán, vì vậy không công khai bừa checksum của secrets.

### 15.3. Những tình huống có thể gây giả dương

- Template có ngày giờ/timestamp/random được sinh mỗi lần.
- Task dùng `force`, `update` hoặc tham số không phù hợp khiến tài nguyên được ghi lại luôn.
- Whitespace, thứ tự dòng hoặc newline được sinh không ổn định.
- Một daemon tự sửa tệp do Ansible quản lý sau mỗi lần restart.
- Interpreter, module hoặc phiên bản collection thay đổi giữa hai lần thử.
- Hệ thống có nhiều controllers cùng quản lý một resource nhưng khác desired state.

### 15.4. Những tình huống có thể gây giả âm

- Module báo `changed=false` nhưng lệnh có side effect.
- Role quản lý quá ít thuộc tính, bỏ qua owner/mode, service health hoặc API fields quan trọng.
- Một task bị `skipped` nên không kiểm tra tài nguyên mong đợi.
- Audit kiểm tra sai host/namespace/account/region.
- `check_mode` không được hỗ trợ hoặc bỏ qua task thực sự cần thiết.
- Bài kiểm tra chỉ nhìn hash file nhưng bỏ qua quyền, symlink hoặc trạng thái dịch vụ.

Vì vậy **PASS có ý nghĩa phải gồm đúng mục tiêu, đúng nguồn sự thật và đúng tiêu chí kiểm tra**, không chỉ một con số recap.

## 16. Idempotence khi có handlers, services và nhiều host

Role ví dụ không restart dịch vụ, nên dữ liệu trạng thái dễ cô lập. Trong thực tế, `template` thường có `notify` gọi handler khi cấu hình thay đổi:

```yaml
- name: Cập nhật cấu hình web
  ansible.builtin.template:
    src: web.conf.j2
    dest: /etc/example-web/web.conf
    mode: "0644"
  notify: Restart web service

handlers:
  - name: Restart web service
    ansible.builtin.service:
      name: example-web
      state: restarted
```

Đây là **đoạn khái niệm**, không phải playbook chạy được với `example-web` nếu service/file không tồn tại. Nếu `template` không thay đổi, handler **không** được kích hoạt từ task đó. Nếu task luôn báo changed, service có thể bị restart mỗi lần chạy, làm gián đoạn người dùng dù nội dung cấu hình không khác.

Khi áp dụng lên nhiều hosts:

1. Chọn inventory và `--limit` chính xác.
2. Với thay đổi ảnh hưởng khả dụng, dùng `serial` theo capacity.
3. Đặt health checks sau khi handler thực sự chạy, có thể cần `meta: flush_handlers`.
4. Phân biệt **file idempotent** với **dịch vụ ổn định**: một tệp không đổi không chứng minh HTTP readiness hoặc backend capacity.
5. Đảm bảo các task chạy một lần toàn hệ thống, như database migration, không bị lặp **một lần mỗi batch** do `run_once` kết hợp `serial`.

Một lần role PASS trên hai VM không chứng minh mọi API, filesystem, package manager và OS version ngoài lab đều idempotent. Khi chuyển sang production, cần test staging, monitoring và rollback tương ứng.

## 17. Đưa kiểm tra vào CI/CD và lịch vận hành

### 17.1. Phân tách kiểm thử mã và kiểm thử trạng thái

| Giai đoạn | Công cụ / tác vụ | Có kết nối hệ thống đích? | Có sửa hệ thống đích? |
| --- | --- | --- | --- |
| Pull request chưa được tin cậy | `ansible-lint`, `--syntax-check` với dữ liệu thử nghiệm | Không nhất thiết | Không |
| Staging được phê duyệt | `site.yml` hội tụ lần đầu | Có | Có thể có |
| Kiểm tra idempotence staging | `assert-repeat.yml` | Có | Có thể có nếu phát hiện drift — và sẽ báo FAIL |
| Audit định kỳ | `audit.yml` dùng check mode | Có | Không trong phạm vi modules của bài |
| Kiểm tra độc lập | `verify-state.yml` | Có | Không |
| Phục hồi drift được duyệt | `site.yml --limit ...` | Có | Có |

Không chạy **hội tụ staging** trên mỗi PR từ fork không đáng tin, vì playbook, templates hoặc plugins do người gửi PR sửa có thể chạy code trên controller/managed hosts. Chỉ cấp SSH/Vault credentials cho job có nguồn code đã được review và có phạm vi quyền phù hợp.

### 17.2. Script thủ công tương đương CI gate trên staging

Các lệnh dưới đây là **chuỗi công việc**, không phải script đã được tạo trong repository:

```bash
# 1. Xác minh nguồn và phạm vi.
ansible-playbook -i inventories/lab/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml site.yml --list-hosts

# 2. Hội tụ theo thay đổi được phê duyệt.
ansible-playbook -i inventories/lab/hosts.yml site.yml

# 3. Chạy thật lần tiếp theo và fail nếu còn changed.
ansible-playbook -i inventories/lab/hosts.yml assert-repeat.yml

# 4. Audit không ghi và kiểm tra trạng thái độc lập.
ansible-playbook -i inventories/lab/hosts.yml audit.yml
ansible-playbook -i inventories/lab/hosts.yml verify-state.yml
```

Trong CI thực, job cần **dừng nếu một lệnh trả mã lỗi**; không chạy tiếp và vẫn đánh dấu pipeline xanh. Nếu tách mỗi lệnh thành một CI step, cấu hình fail-fast hoặc điều kiện tương đương. Các lệnh demo không tự cấp credentials; bảo đảm runner nhận đúng inventory, SSH identity và quyền `become` khi đã qua bước phê duyệt.

### 17.3. Audit định kỳ không đồng nghĩa tự sửa ngay

Một automation controller có thể lên lịch `audit.yml` hàng ngày hoặc sau sự kiện. Khi audit thất bại:

- Tạo cảnh báo với host, commit trạng thái mong muốn, loại sai lệch và thời điểm.
- Tìm nguyên nhân: chỉnh tay, cập nhật package, agent khác, job Ansible trước đó, thay đổi biến hoặc quyền.
- Phân loại mức độ: drift trên file chứa bí mật, policy firewall hoặc cấu hình routing có thể nghiêm trọng hơn một comment khác biệt.
- Thực hiện remediation có phê duyệt, theo batch nhỏ nếu ảnh hưởng dịch vụ.
- Xác minh lại bằng audit, kiểm tra trạng thái độc lập và health monitoring.

Việc lịch kiểm tra “chỉ audit” giúp phát hiện sớm mà không tạo vòng thay đổi liên tục khi nhiều hệ thống cùng quản lý một tài nguyên.

## 18. Troubleshooting: khi kết quả không như kỳ vọng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh / sửa |
| --- | --- | --- |
| Lần chạy thứ hai vẫn `changed=1` ở `template` | Template dùng giá trị động, metadata thay đổi, line endings không ổn định hoặc agent khác viết file | Xem diff trên lab, xác định input và tiến trình chỉnh file |
| Task `file` thay đổi mode mỗi lần | Quyền bị daemon/user khác thay đổi hoặc nhiều role dùng mode khác nhau | `stat` owner/group/mode, tìm nguồn sở hữu |
| `assert-repeat.yml` báo FAIL sau khi đã có drift | Playbook đã sửa drift rồi phát hiện `changed` | Đây là hành vi dự kiến; dùng `audit.yml` nếu không muốn sửa |
| `audit.yml` lỗi vì thư mục cha không có | Chưa tạo baseline hoặc thư mục bị xóa ngoài luồng | Điều tra; audit sẽ fail trước khi template check mode |
| Audit báo `changed` nhưng nội dung file không đổi | Metadata owner/group/mode khác, hoặc nội dung render có whitespace khác | Dùng `stat` và `--diff` đúng phạm vi không nhạy cảm |
| `verify-state.yml` báo FAIL nhưng audit PASS | Assertions kiểm tra giá trị cứng khác desired vars, hoặc role/template sai | Đối chiếu nguồn sự thật, giá trị mong muốn và tiêu chí nghiệp vụ |
| Audit PASS dù sửa tay một key khác | Role không quản lý key đó hoặc audit không chạy đúng host/file | Xác định ownership, dùng source template đầy đủ và kiểm tra path |
| `--check` báo lỗi sau khi bỏ thư mục lab | Check mode không tạo thư mục để task kế tiếp sử dụng | Xác nhận preconditions, dùng `stat`/assert hoặc audit riêng |
| `Permission denied` khi template ghi dưới `/etc` | Không có quyền `become` hoặc thư mục/file bị chặn | Kiểm tra tài khoản, sudo policy, SELinux/AppArmor, filesystem |
| SSH `UNREACHABLE` | IP tài liệu chưa thay, SSH keys hoặc mạng chưa hoạt động | Sửa inventory lab và đường kết nối, không hạ bảo mật host key |
| Thay đổi trên `lab-02` dù chỉ muốn thử `lab-01` | Chạy `site.yml` không có `--limit` hoặc inventory sai | Dùng `--list-hosts` và `--limit lab-01` |
| Pipeline xanh nhưng thực tế file sai | Kiểm tra skipped, `changed_when: false`, asserts quá yếu hoặc CI bỏ qua exit code | Bổ sung verify-state và fail đúng khi không tuân thủ |
| Diff xuất hiện secrets trong CI logs | Chạy `--diff` trên tệp nhạy cảm | Dừng job, hạn chế log, thu hồi secret nếu lộ, đặt `diff: false`/`no_log` |

### Kỹ thuật khoanh vùng sự cố

1. Chụp trạng thái mong muốn: commit, inventory, group_vars, role/template, phiên bản Ansible.
2. Xác nhận host thật bằng `ansible-inventory --graph` và `--list-hosts`.
3. Đọc `PLAY RECAP`: `changed`, `failed`, `unreachable`, `skipped`.
4. Chạy audit chỉ đọc trên **một** host, dùng diff khi không có secrets.
5. Đọc metadata và nội dung có chọn lọc bằng `stat`/`slurp`.
6. Kiểm tra tiến trình/tool khác có khả năng chỉnh tài nguyên.
7. Nếu cần sửa, chạy hội tụ với `--limit` rồi kiểm tra lại; nếu ảnh hưởng dịch vụ, có rollback và health gate.

## 19. Bài tập mở rộng

### Bài tập 1 — Chứng minh lần chạy lặp

Tạo project theo mục 5–8 trên hai VM lab. Ghi số task `changed` trong lần đầu và lần thứ hai. Dùng `assert-repeat.yml` để biến tiêu chí `changed=0` thành điều kiện PASS/FAIL tự động. Đừng thay `app_log_level` hoặc template giữa hai lần thử.

### Bài tập 2 — Drift nội dung và kiểm chứng không ghi

Chạy `drift.yml` trên `lab-01`. Trước khi khôi phục, dùng `audit.yml --limit lab-01 --diff` và `verify-state.yml --limit lab-01`. Xác nhận cả hai phát hiện sai lệch; sau audit file vẫn là `log_level=debug`. Giải thích vì sao audit phải có exit code lỗi.

### Bài tập 3 — Drift metadata

Đổi mode của file thành `0600` trên `lab-01`. Dự đoán kết quả của `template` trong check mode và của `stat`. Chạy audit, sau đó khôi phục bằng `site.yml` và xác nhận `mode=0644`.

### Bài tập 4 — Thêm một thuộc tính được quản lý

Mở rộng template và group vars bằng `max_connections: 150`, xuất ra dòng `max_connections=150`. Từ baseline cũ, audit dự báo thay đổi; thực thi `site.yml` để áp dụng. Sau đó chạy lại hai lần và chứng minh ổn định. Phân biệt **thay đổi desired state có chủ đích** với drift.

### Bài tập 5 — Tạo một lỗi không idempotent

Trong một **bản sao role lab**, thêm vào template dòng `generated_at={{ now() }}`. Chạy hai lần và quan sát `template` thường báo thay đổi. Xóa trường thời gian động, hội tụ lại và chứng minh `changed=0`. Giải thích vì sao dữ liệu biến đổi liên tục không nên đặt vào file cấu hình cần trạng thái ổn định.

### Bài tập 6 — Chứng minh cờ changed có thể đánh lừa

Trong lab riêng, tạo một task `command` hoặc `shell` có side effect nhưng đặt `changed_when: false`. Giải thích vì sao `PLAY RECAP changed=0` không đủ chứng minh idempotence, và sử dụng `stat`/`slurp` để nhận ra thực tế đã thay đổi. Sau đó loại bỏ task sai, không dùng mẫu đó trong production.

### Bài tập 7 — Thiết kế audit không rò rỉ bí mật

Giả sử file thực tế chứa API token hoặc password. Đề xuất các thay đổi với `diff: false`, `no_log: true`, credential injection và quyền đọc log. Hãy nêu rõ điều gì được phép gửi vào ticket (resource, trạng thái compliant/noncompliant, thời điểm) và điều gì không được gửi (nội dung secret).

### Bài tập 8 — Audit nhiều host với rollback

Giả sử có 20 backend Linux, audit phát hiện drift trên 3 host. Thiết kế quy trình để xác minh root cause, chọn `--limit` phù hợp, đánh giá tác động và hội tụ từng batch với `serial`, health checks và rollback. Không tự động sửa toàn bộ inventory khi mới thấy một cảnh báo.

### Câu hỏi tự đánh giá

1. Vì sao `changed=0` trong một lần chạy **chưa đủ** chứng minh idempotence?
2. Hai lần chạy đầu trên VM mới dự kiến có số `changed` như thế nào?
3. Khác nhau giữa `assert-repeat.yml` và `audit.yml` ở khả năng sửa trạng thái là gì?
4. Vì sao `check_mode: true` trên `import_role` phù hợp với role `file`/`template` nhưng không bảo đảm mọi role đều read-only?
5. `--diff` hữu ích cho drift, nhưng có rủi ro nào?
6. Vì sao `stat` phải kiểm tra cả owner, group và mode ngoài nội dung?
7. Nếu đổi `app_log_level` trong Git được phê duyệt, lần chạy kế tiếp báo `changed=1` có phải mất idempotence không?
8. Một agent khác luôn sửa cùng file sau Ansible. Vấn đề cốt lõi là gì?
9. Vì sao `assert-repeat.yml` không phù hợp để làm audit read-only?
10. Khi nào remediation tự động có thể nguy hiểm hơn việc phát cảnh báo?

## 20. Kết luận: bằng chứng nào mới có ý nghĩa?

Bài thực hành đã xây dựng một **nguồn cấu hình chuẩn duy nhất** bằng role `catalog_lab`, chạy hội tụ lần đầu, chạy lại để chứng minh không có thay đổi, dùng audit check mode để phát hiện sai lệch **mà không ghi**, và kiểm tra nội dung cùng metadata thực tế bằng `stat`/`slurp`. Khi cố ý tạo drift ngoài luồng trên một VM, audit phải báo FAIL; sau khi khôi phục có chủ đích, audit và lần chạy lặp phải PASS.

Đối với vận hành nhiều máy, kết hợp bốn tiêu chí:

1. **Đúng nguồn sự thật:** Git commit, inventory, biến Jinja2, role và EE đã được xác định.
2. **Đúng trạng thái:** nội dung, quyền và những thuộc tính cần quản lý thật sự khớp khai báo.
3. **Đúng hành vi lặp:** sau hội tụ, chạy lại không tạo thay đổi ngoài ý muốn.
4. **Đúng cơ chế kiểm soát drift:** phát hiện không ghi, truy vết nguyên nhân, phê duyệt remediation và xác minh độc lập.

Đó là cách chuyển “playbook chạy được” thành **quy trình tự động hóa cấu hình đáng tin, có thể chứng minh và có thể kiểm toán**.

### Tài liệu tham khảo chính thức

- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — `ansible.builtin.file` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html)
- [Ansible — `ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — `ansible.builtin.lineinfile` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/lineinfile_module.html)
- [Ansible — `ansible.builtin.stat` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — `ansible.builtin.slurp` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
- [Ansible — `ansible.builtin.assert` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Roles và reuse](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Error handling và fatal errors](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Inventory và biến](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Vault và bảo vệ secrets](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
