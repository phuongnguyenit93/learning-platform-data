# Tách tác vụ lint, syntax, Molecule và kiểm thử tích hợp trong CI/CD Ansible

## 1. Mục tiêu: kiểm tra đúng vấn đề ở đúng giai đoạn

Một playbook có thể viết đúng YAML nhưng vẫn gọi sai module; có thể chạy được trong container thử nghiệm nhưng thất bại khi truy cập máy thật; và có thể cấu hình được một máy nhưng làm gián đoạn dịch vụ khi triển khai đồng thời hàng chục máy. Vì vậy, pipeline CI/CD cho Ansible nên **tách các lớp kiểm tra** để mỗi lớp trả lời một câu hỏi rõ ràng, cho phản hồi sớm và chỉ thực hiện thao tác có tác động lên hạ tầng khi các điều kiện trước đã đạt.

Bài học thuộc chương **Tích hợp CI/CD** trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Các kiến thức về inventory, kết nối, playbook, module, biến Jinja2, roles, collections và Ansible Vault sẽ được kết hợp thành quy trình kiểm tra thay đổi trước khi triển khai lên nhiều máy nhất quán.

Sau bài này, bạn có thể:

1. Phân biệt trách nhiệm của **lint**, **syntax check**, **Molecule** và **kiểm thử tích hợp**.
2. Đặt các bước kiểm tra thành những job có quan hệ phụ thuộc và điều kiện kích hoạt phù hợp.
3. Tạo ví dụ role, scenario Molecule và kiểm thử trên inventory staging.
4. Thiết kế cách cung cấp collections, dependency, inventory và credential riêng cho từng tầng kiểm tra.
5. Đọc nguyên nhân thất bại và xác định lớp nào cần sửa, thay vì chạy lại cả pipeline một cách mù quáng.
6. Bảo vệ credential production và quyết định khi nào được phép chạy Ansible lên hạ tầng thật.

## 2. Bốn lớp kiểm tra khác nhau như thế nào?

| Lớp | Câu hỏi cần trả lời | Công cụ/kiểu chạy | Có cần máy đích thật? |
|---|---|---|---|
| **Lint** | Mã Ansible có tuân theo quy ước, cấu trúc và các quy tắc chất lượng không? | `ansible-lint`, có thể kết hợp `yamllint` | Không |
| **Syntax** | Ansible có phân tích được playbook, role, import và tham số khai báo không? | `ansible-playbook --syntax-check` | Thường không cần kết nối host, nhưng có thể cần inventory, collection, plugin và biến được nạp lúc phân tích |
| **Molecule** | Role có thực sự đưa môi trường thử nghiệm về trạng thái mong muốn và chạy lặp lại ổn định không? | `molecule test` với driver/platform phù hợp | Cần môi trường thử nghiệm như container hoặc VM; không cần host production |
| **Integration** | Các thành phần kết hợp với nhau có hoạt động trong môi trường gần thực tế không? | Playbook/test chuyên dụng chạy trên staging, ephemeral VM hoặc tài nguyên cloud thử nghiệm | Có, hoặc cần môi trường tích hợp cung cấp dịch vụ và quyền tương ứng |

**Sự khác biệt quan trọng:** lint tìm các vấn đề theo quy tắc; syntax kiểm tra khả năng phân tích cú pháp và một phần cấu hình; Molecule kiểm tra hành vi của role trong môi trường cô lập; integration kiểm tra kết nối và hành vi giữa **inventory + credentials + collections + roles + dịch vụ thật**. Một lớp đạt không bảo đảm các lớp sau sẽ đạt.

Ví dụ role cấu hình file `/etc/demo-app/app.conf`:

- Lint có thể phát hiện tên task thiếu ý nghĩa, sử dụng module không có FQCN hoặc khai báo không đạt quy tắc dự án.
- Syntax check có thể phát hiện YAML không hợp lệ, tên module không tìm thấy hoặc lỗi nạp role/import.
- Molecule có thể phát hiện role không tạo tệp đúng nội dung, hoặc một lượt chạy lặp lại vẫn báo thay đổi.
- Integration có thể phát hiện tài khoản SSH staging không được phép ghi `/etc`, certificate registry không được tin cậy hoặc ứng dụng không đọc được cấu hình sau triển khai.

## 3. Kiến trúc pipeline có cổng kiểm soát

```mermaid
flowchart TD
    A[Pull request hoặc commit] --> L[Job lint]
    A --> S[Job syntax]
    A --> M[Job Molecule trên môi trường cô lập]
    L --> G{Tất cả kiểm tra đạt?}
    S --> G
    M --> G
    G -- Không --> F[Chặn merge hoặc triển khai]
    G -- Có --> R[Được phép chạy integration khi phù hợp]
    R --> I[Staging: inventory + credentials + dịch vụ]
    I --> V{Kiểm tra trạng thái cuối đạt?}
    V -- Không --> D[Chặn promotion và điều tra]
    V -- Có --> P[Phê duyệt bước production theo chính sách]
```

Các job lint, syntax và Molecule có thể chạy **song song** nếu dùng môi trường độc lập; chúng không cần sửa cùng một tài nguyên từ xa. Integration thường tốn thời gian, quyền truy cập và tài nguyên hơn nên chỉ chạy sau khi các lớp cơ bản đạt, hoặc được kích hoạt theo lịch/manual trên một môi trường đã chuẩn bị.

Không nên dùng production như môi trường test mặc định cho mọi pull request. Một pull request có thể chứa mã chưa được tin cậy, trong khi một job có quyền truy cập hạ tầng production có thể thực thi module Ansible tùy ý. Quyền kích hoạt, nguồn code và credential phải phù hợp chính sách của tổ chức.

## 4. Dự án ví dụ: role cấu hình một ứng dụng

Ta sử dụng một role nhỏ `demo_config` để minh họa. Role này chỉ tạo thư mục và tệp cấu hình; không cài dịch vụ thật nên chạy được trong container thử nghiệm có Python và quyền ghi phù hợp. Việc kiểm thử kết nối/dịch vụ ngoài container được dành cho integration trong môi trường tương ứng.

```text
ansible-project/
├── ci/
│   └── requirements.txt
├── inventories/
│   ├── ci.yml
│   └── staging/
│       └── hosts.yml
├── playbooks/
│   └── site.yml
├── tests/
│   └── integration.yml
├── roles/
│   └── demo_config/
│       ├── defaults/
│       │   └── main.yml
│       ├── tasks/
│       │   └── main.yml
│       ├── templates/
│       │   └── app.conf.j2
│       └── molecule/
│           └── default/
│               ├── molecule.yml
│               ├── converge.yml
│               └── verify.yml
└── .github/
    └── workflows/
        └── ansible-quality.yml
```

Những đường dẫn trong cây là **cấu trúc ví dụ được trình bày trong bài**, không phải các tệp khác được tạo trong workspace của học viên.

### 4.1. Role và template

```yaml
# roles/demo_config/defaults/main.yml
---
demo_app_port: 8080
demo_app_dir: /etc/demo-app
```

```yaml
# roles/demo_config/tasks/main.yml
---
- name: Create demo application configuration directory
  ansible.builtin.file:
    path: "{{ demo_app_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render demo application configuration
  ansible.builtin.template:
    src: app.conf.j2
    dest: "{{ demo_app_dir }}/app.conf"
    owner: root
    group: root
    mode: "0644"
```

```jinja2
# roles/demo_config/templates/app.conf.j2
managed_by=ansible
port={{ demo_app_port }}
```

Ví dụ dùng `ansible.builtin.file` và `ansible.builtin.template` để bảo đảm trạng thái. Nếu thư mục và nội dung tệp đã đúng, lần chạy tiếp theo thường không báo thay đổi. Đây là yêu cầu quan trọng khi kiểm tra **idempotency**.

### 4.2. Playbook cho ứng dụng

```yaml
# playbooks/site.yml
---
- name: Apply demo configuration
  hosts: appservers
  gather_facts: false
  become: true
  roles:
    - role: demo_config
```

Một inventory tối giản cho kiểm tra khả năng phân tích:

```yaml
# inventories/ci.yml
---
all:
  children:
    appservers:
      hosts:
        ci-placeholder:
          ansible_host: 192.0.2.10
```

Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu. Nó **không cần truy cập được** để thực hiện syntax check trong ví dụ, nhưng không phải đích để chạy integration.

## 5. Job lint: phát hiện vi phạm quy ước sớm

`ansible-lint` phân tích playbook, task, role và một số tệp YAML liên quan theo các quy tắc Ansible được cấu hình. Nó có thể thực hiện thêm các bước phân tích cú pháp khi cần; điều đó không làm mất giá trị của job syntax độc lập: việc tách job giúp kết quả, phạm vi kiểm tra và trách nhiệm lỗi rõ ràng.

Ví dụ chạy từ thư mục gốc dự án:

```bash
# Cau hinh toolchain truoc, sau do lint cac thanh phan can kiem tra.
ansible-lint playbooks/site.yml roles/demo_config
```

Những vấn đề lint có thể phát hiện tùy phiên bản và ruleset:

- Dùng tên module ngắn `file` thay vì `ansible.builtin.file` khi quy tắc FQCN được bật.
- Task thiếu tên rõ ràng, hoặc tên không đáp ứng naming convention của đội.
- Dùng `ansible.builtin.command`/ `shell` mà không mô tả điều kiện thay đổi phù hợp.
- Thực hành YAML dễ gây lỗi như thiếu dấu nháy ở giá trị đặc biệt.
- Cấu trúc role hoặc khai báo biến không khớp ruleset dự án.

**Lint không chứng minh host đích đáp ứng trạng thái mong muốn.** Một role có thể vượt qua toàn bộ lint nhưng vẫn thất bại vì thiếu package, quyền filesystem hoặc dịch vụ khác.

### Phân biệt `yamllint` và `ansible-lint`

`yamllint` chủ yếu kiểm tra cách viết và cấu trúc YAML. `ansible-lint` hiểu thêm khái niệm Ansible như task, module, role, tên module và những quy tắc riêng. Có thể dùng cả hai nếu tổ chức cần quy tắc YAML độc lập. Tránh đưa nhiều kiểm tra hoàn toàn giống nhau vào các job chỉ để tăng số cổng, vì khi thất bại sẽ khó phân biệt vấn đề thực tế.

Quy ước lint nên được phiên bản hóa cùng project khi cần cấu hình riêng. Không tắt toàn bộ một nhóm quy tắc chỉ để che một cảnh báo; nếu có ngoại lệ, ghi lý do và giới hạn đúng phạm vi cần thiết.

## 6. Job syntax: Ansible phải phân tích được playbook

`ansible-playbook --syntax-check` yêu cầu Ansible phân tích playbook mà không thực thi phần triển khai trên managed hosts. Nó giúp phát hiện các lỗi như YAML sai cấu trúc, tham chiếu role hoặc module không tồn tại, một số lỗi import hay cấu hình ở thời điểm phân tích.

```bash
# Chay tu thu muc goc du an.
ansible-playbook \
  -i inventories/ci.yml \
  playbooks/site.yml \
  --syntax-check
```

Đặc điểm cần hiểu:

1. Không cần kết nối tới `192.0.2.10` trong ví dụ khi chỉ kiểm tra syntax.
2. Nếu playbook dùng module trong `community.general`, `ansible.windows` hoặc collection khác, collection phù hợp cần tồn tại **trong môi trường chạy job** để Ansible giải quyết tên module.
3. Nếu playbook nạp inventory động, plugin đặc biệt hoặc biến qua lookup ở giai đoạn phân tích, syntax check vẫn có thể cần cấu hình và quyền truy cập liên quan. Do đó phải thiết kế fixture/test inventory phù hợp.
4. Syntax check không xác minh nội dung sinh từ template sau khi module thực thi, không xác minh quyền trên host thật và không bảo đảm kết nối SSH/WinRM sẽ thành công.
5. Task `include_tasks` được nạp động có thể chỉ biểu lộ một số lỗi khi runtime thực sự đi qua nhánh đó; dùng Molecule/integration để bổ sung.

Không thay `--syntax-check` bằng một lệnh parse YAML thông thường: YAML hợp lệ vẫn có thể không hợp lệ theo schema/semantics của Ansible.

## 7. Job Molecule: kiểm thử role trong môi trường cô lập

**Molecule** hỗ trợ các kịch bản thử nghiệm role, thường gồm tạo môi trường, converge (áp dụng role), kiểm tra idempotency và verify (xác nhận trạng thái cuối). Môi trường có thể là Docker container, VM hoặc một driver/platform khác, tùy plugin và phiên bản đã cài.

Trong ví dụ ta dùng Docker để kiểm tra **file và template**, không dùng systemd hay cài dịch vụ. Docker engine/daemon và quyền chạy container phải có trên runner. Driver Docker được cung cấp qua plugin/phụ thuộc tương thích với Molecule; không suy ra rằng chỉ cài `molecule` sẽ tự có Docker driver.

### 7.1. Khai báo scenario

```yaml
# roles/demo_config/molecule/default/molecule.yml
---
driver:
  name: docker
platforms:
  - name: instance
    image: python:3.12-slim
    pre_build_image: true
provisioner:
  name: ansible
verifier:
  name: ansible
```

Tệp này minh họa một scenario dùng image Python có sẵn để module Ansible có interpreter. Trong dự án thực tế, nên khóa image bằng digest hoặc dùng image thử nghiệm đã duyệt; tag `python:3.12-slim` có thể trỏ đến image cập nhật theo thời gian. Tùy bản Molecule và Docker driver, cần bổ sung tùy chọn platform/image phù hợp với môi trường chạy.

### 7.2. Converge: áp dụng role

```yaml
# roles/demo_config/molecule/default/converge.yml
---
- name: Converge demo_config role
  hosts: all
  gather_facts: false
  roles:
    - role: demo_config
```

Container ví dụ chạy dưới user root nên role có thể tạo `/etc/demo-app`. Nếu dùng image chạy non-root, phải điều chỉnh quyền hoặc cấu hình privilege escalation. Converge minh họa **role được áp dụng thành công**, không tự xác nhận giá trị nội dung.

### 7.3. Verify: kiểm tra kết quả có ý nghĩa

```yaml
# roles/demo_config/molecule/default/verify.yml
---
- name: Verify demo_config output
  hosts: all
  gather_facts: false
  tasks:
    - name: Read rendered configuration
      ansible.builtin.slurp:
        src: /etc/demo-app/app.conf
      register: rendered_config

    - name: Verify content from role defaults
      ansible.builtin.assert:
        that:
          - "'managed_by=ansible' in (rendered_config.content | b64decode)"
          - "'port=8080' in (rendered_config.content | b64decode)"
        fail_msg: The rendered configuration does not match the expected state
```

Đây là phép thử **trạng thái bên ngoài role**: nó đọc file ở môi trường đích rồi xác nhận nội dung được kết xuất, khác với việc chỉ kiểm tra rằng task tồn tại trong source. Nếu thêm tham số thay đổi cổng, nên bổ sung tình huống override `demo_app_port` và kiểm tra nội dung tương ứng.

### 7.4. Chạy Molecule

```bash
# Chay trong thu muc roles/demo_config.
molecule test -s default
```

Các phase Molecule có thể gồm dependency, syntax, create, prepare, converge, idempotence, verify, cleanup và destroy; **trình tự cụ thể phụ thuộc phiên bản và `test_sequence` được cấu hình**. Kiểm tra output để xác nhận idempotence thực sự đã được thực hiện trong scenario hiện tại, không chỉ suy ra từ thông báo `molecule test` thành công.

Khi cần thử một bước riêng trong lúc phát triển, có thể chạy:

```bash
molecule create -s default
molecule converge -s default
molecule verify -s default
molecule destroy -s default
```

Những lệnh này cần dùng đúng CLI/driver của phiên bản đã cài; nếu quá trình dừng ở giữa, kiểm tra và dọn tài nguyên thử nghiệm theo quy trình. Đối với việc kiểm tra idempotency, dùng phase idempotence/test sequence được hỗ trợ của phiên bản Molecule và xem `changed` ở lượt chạy lặp lại. Không tự viết một `assert: changed == 0` dựa trên output bị che bởi `changed_when: false` để làm giả kết quả.

### 7.5. Giới hạn của Molecule

- Docker container thường không hoạt động giống một VM đầy đủ: systemd, kernel feature, networking, privilege và reboot có thể khác máy production.
- Image có Python không đồng nghĩa có Nginx, systemd, Azure CLI, Docker daemon hoặc SDK cần thiết cho role phức tạp.
- Molecule có thể phát hiện lỗi của role nhưng không tự kiểm tra inventory production, chứng chỉ nội bộ, network route hoặc RBAC cloud thật.
- Nếu test phụ thuộc Internet và image/tag thay đổi theo thời gian, cùng source có thể cho kết quả khác nhau; nên khóa toolchain, image và dependency.

Với role cần quản lý service thật, có thể dùng VM test hoặc container có thiết kế hỗ trợ init phù hợp. Không sửa role production để bỏ những task thiết yếu chỉ nhằm làm bài test container vượt qua.

## 8. Kiểm thử tích hợp: dùng inventory và quyền thực tế của staging

Molecule trả lời câu hỏi role có hoạt động trong môi trường test được dựng hay không. **Integration** phải kiểm tra role trong bối cảnh triển khai thực: inventory hợp lệ, SSH/WinRM, `become`, đường mạng, collection/SDK, phụ thuộc hệ điều hành và khả năng kết hợp với role hoặc dịch vụ khác.

Ví dụ, staging có hai VM Linux đã được phép quản lý:

```yaml
# inventories/staging/hosts.yml
---
all:
  children:
    appservers:
      hosts:
        stage-app01.example.test:
          ansible_host: 192.0.2.21
        stage-app02.example.test:
          ansible_host: 192.0.2.22
      vars:
        ansible_user: ansible_deploy
```

Địa chỉ/tên máy trong ví dụ là placeholder cho môi trường học tập; cần thay bằng host staging thật và SSH identity được cấp quyền. Người dùng `ansible_deploy` phải có quyền trở thành root qua cấu hình `become` được tổ chức cho phép. Không dùng private key mẫu hoặc mật khẩu ghi trực tiếp vào inventory.

### 8.1. Playbook tích hợp có xác minh kết quả

```yaml
# tests/integration.yml
---
- name: Deploy and verify role on staging hosts
  hosts: appservers
  gather_facts: false
  become: true
  serial: 1
  roles:
    - role: demo_config
  post_tasks:
    - name: Read application configuration on staging
      ansible.builtin.slurp:
        src: /etc/demo-app/app.conf
      register: staging_config

    - name: Check rendered configuration on real hosts
      ansible.builtin.assert:
        that:
          - "'managed_by=ansible' in (staging_config.content | b64decode)"
          - "'port=8080' in (staging_config.content | b64decode)"
        fail_msg: Staging configuration is incorrect
```

Integration dùng cùng role với Molecule, nhưng chạy **trên VM staging bằng giao thức và credential thực tế**. `serial: 1` giúp kiểm tra lần lượt từng máy, thuận tiện dừng khi một host có vấn đề; đây chỉ là biện pháp giới hạn phạm vi, chưa thay cho health check ứng dụng.

```bash
# Chay trong moi truong duoc phep ket noi staging.
ansible-playbook \
  -i inventories/staging/hosts.yml \
  tests/integration.yml

# Chay lai de quan sat thay doi va kiem tra idempotency tren staging.
ansible-playbook \
  -i inventories/staging/hosts.yml \
  tests/integration.yml
```

Hai lệnh trên giả định control node/runner đã được cấp SSH identity, tin cậy host key và có quyền `become`. Trong hệ thống thật, nên cấu hình timeout, mức song song, kế hoạch rollback và kiểm tra sức khỏe ứng dụng phù hợp. Nếu ứng dụng gọi database, registry hoặc API cloud, kiểm thử tích hợp còn phải xác nhận các dịch vụ phụ thuộc đó. **Kiểm tra tệp tồn tại chưa chứng minh dịch vụ đã sẵn sàng nhận lưu lượng.**

### 8.2. Phạm vi kiểm thử tích hợp hợp lý

Kiểm thử tích hợp nên có một tập **assertion về kết quả cuối**, không chỉ chạy playbook rồi xem exit code. Tùy ứng dụng có thể kiểm tra:

- Tệp cấu hình được kết xuất đúng từ `group_vars`/role defaults/Jinja2 và có quyền đọc phù hợp.
- Dịch vụ đang `started`, cổng kết nối hoặc endpoint health trả trạng thái kỳ vọng.
- Package, collection hoặc runtime phù hợp phiên bản đã chọn.
- Ansible Vault giải mã đúng biến cần thiết nhưng không ghi secret ra stdout.
- Tài nguyên cloud/Kubernetes được tạo hoặc cập nhật đúng và có thể truy vấn lại.
- Chạy lần hai không sinh thay đổi ngoài dự kiến.

Chỉ chạy những assertion cần thiết cho yêu cầu của role. Một test gửi yêu cầu HTTP tới endpoint không thể truy cập từ runner sẽ tạo lỗi giả; cần phân biệt vị trí kiểm tra: control node, delegated host hoặc ứng dụng trên managed host.

## 9. Chuẩn bị môi trường CI và phiên bản công cụ

Các job trong bài dùng những công cụ sau:

```text
# ci/requirements.txt -- danh sach minh hoa cho lab
ansible-core
ansible-lint
molecule
molecule-plugins[docker]
```

Danh sách trên minh họa dependency, **chưa khóa phiên bản**. Với pipeline vận hành, phải thay bằng lockfile hoặc constraints có phiên bản đã kiểm chứng tương thích với nhau, bao gồm Python, `ansible-core`, `ansible-lint`, Molecule, plugin Docker và SDK cần thiết. Nếu role sử dụng module từ collections khác `ansible.builtin`, thêm `requirements.yml` và cài bằng:

```bash
python -m pip install -r ci/requirements.txt
ansible-galaxy collection install -r requirements.yml
```

Chỉ dùng lệnh `ansible-galaxy ... -r requirements.yml` khi dự án thực sự có tệp đó. Role `demo_config` trong ví dụ chỉ dùng `ansible.builtin`, nên **không cần tạo một `requirements.yml` rỗng**.

### Phân tách môi trường chạy

| Job | Thành phần tối thiểu | Cần secrets không? | Cần kết nối staging không? |
|---|---|---|---|
| Lint | Python, `ansible-lint`, thư viện phụ thuộc | Thông thường không | Không |
| Syntax | `ansible-core`, collections/plugin để nạp playbook | Thông thường không, nếu dùng fixture/inventory tĩnh | Không |
| Molecule | `molecule`, driver, platform như Docker, Ansible | Chỉ khi lab thật sự cần; tránh secrets production | Không |
| Integration | Runtime Ansible, inventory staging, network, SSH/WinRM, quyền `become` | Có thể cần credential staging và Vault | Có |

Tách môi trường giúp giữ bí mật ngoài PR: job Molecule từ source chưa được phê duyệt chạy trong môi trường cô lập; integration chỉ chạy trên mã và runner đủ tin cậy. Nếu container chạy dưới quyền có thể điều khiển Docker daemon, cần coi runner đó là tài nguyên đặc quyền, giới hạn mã không đáng tin được phép chạy trên runner.

## 10. Ví dụ GitHub Actions với bốn job độc lập

Workflow dưới đây được thiết kế để có thể hình dung cách áp dụng trong dự án thật:

- `lint`, `syntax` và `molecule` chạy độc lập trên pull request, push vào `main` hoặc khi chạy thủ công.
- `integration` chỉ được cân nhắc với `workflow_dispatch` và phải chờ **cả ba job trước đạt**, đồng thời dùng environment `staging` để có thể áp dụng approval.
- Job integration dùng runner được tổ chức kiểm soát, có mạng tới staging; private key và danh sách host key tin cậy được cấp từ GitHub environment secrets.

```yaml
# .github/workflows/ansible-quality.yml
name: Ansible quality gates

on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  lint:
    name: Lint
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible test tools
        run: python -m pip install -r ci/requirements.txt

      - name: Run ansible-lint
        run: ansible-lint playbooks/site.yml roles/demo_config

  syntax:
    name: Syntax
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible test tools
        run: python -m pip install -r ci/requirements.txt

      - name: Parse playbook
        run: |
          ansible-playbook \
            -i inventories/ci.yml \
            playbooks/site.yml \
            --syntax-check

  molecule:
    name: Molecule
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible and Molecule Docker driver
        run: python -m pip install -r ci/requirements.txt

      - name: Test demo_config role
        working-directory: roles/demo_config
        run: molecule test -s default

  integration:
    name: Staging integration
    if: github.event_name == 'workflow_dispatch'
    needs: [lint, syntax, molecule]
    environment: staging
    runs-on: [self-hosted, linux, staging]
    timeout-minutes: 45
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible test tools
        run: python -m pip install -r ci/requirements.txt

      - name: Apply and verify staging hosts
        shell: bash
        env:
          STAGING_SSH_KEY: ${{ secrets.STAGING_SSH_KEY }}
          STAGING_KNOWN_HOSTS: ${{ secrets.STAGING_KNOWN_HOSTS }}
        run: |
          set -euo pipefail
          test -n "$STAGING_SSH_KEY"
          test -n "$STAGING_KNOWN_HOSTS"
          umask 077
          private_dir="$(mktemp -d)"
          trap 'rm -rf "$private_dir"' EXIT
          printf '%s\n' "$STAGING_SSH_KEY" > "$private_dir/id_ed25519"
          printf '%s\n' "$STAGING_KNOWN_HOSTS" > "$private_dir/known_hosts"

          export ANSIBLE_PRIVATE_KEY_FILE="$private_dir/id_ed25519"
          export ANSIBLE_HOST_KEY_CHECKING=True
          export ANSIBLE_SSH_COMMON_ARGS="-o UserKnownHostsFile=$private_dir/known_hosts -o StrictHostKeyChecking=yes"

          ansible-playbook \
            -i inventories/staging/hosts.yml \
            tests/integration.yml
```

### 10.1. Những giả định phải chuẩn bị trước

Workflow chỉ là **mẫu**. Muốn chạy nó, tổ chức phải có:

1. Các tệp ví dụ ở mục 4, Molecule ở mục 7, inventory và playbook ở mục 8.
2. `ci/requirements.txt` đã khóa phiên bản các công cụ phù hợp; nếu dùng collections ngoài builtin, có bước cài collections đúng bản.
3. Runner cho Molecule có Docker daemon sử dụng được và được phép tải image đã duyệt.
4. Một runner có nhãn `self-hosted`, `linux`, `staging` được cấp quyền mạng tới staging và được bảo vệ khỏi mã không tin cậy.
5. Environment `staging` được cấu hình protection rules, người phê duyệt, branch restrictions và secrets tương ứng.
6. `STAGING_SSH_KEY` là private key của tài khoản staging được phân quyền phù hợp, còn `STAGING_KNOWN_HOSTS` chứa host keys được xác minh qua kênh quản trị tin cậy, **không tự chấp nhận bằng cách lấy `ssh-keyscan` không xác thực trong job**.
7. Tài khoản staging có quyền `become` mà playbook cần. Nếu cần mật khẩu nâng quyền, hãy tích hợp credential được bảo vệ thay vì in vào câu lệnh.

Trong bước integration, `mktemp`, `umask 077` và `trap` giới hạn thời gian tồn tại của private key trong job shell. Chúng không bảo đảm xóa dấu vết khỏi đĩa vật lý; trên runner dùng chung hoặc tồn tại lâu dài, cần thêm chính sách isolation, dọn workspace và quản lý credential. Nếu tổ chức cho phép, credential ngắn hạn qua Controller hoặc dịch vụ quản lý SSH identity có thể phù hợp hơn.

**Không coi `workflow_dispatch` tự nó là hàng rào bảo mật.** Người có quyền chạy workflow có thể chọn ref/branch tùy cấu hình; cần bảo vệ environment, giới hạn branch được phép triển khai và kiểm tra quyền sửa workflow. Không để pull request từ fork được truy cập staging secrets hoặc runner nội bộ.

### 10.2. Quan hệ giữa các job

`needs: [lint, syntax, molecule]` khiến integration chỉ có thể chạy sau khi ba job phụ thuộc thành công. Nếu job lint hoặc Molecule thất bại, integration không bắt đầu. Với các job độc lập phía trước, nhà phát triển nhận được lỗi lint/syntax sớm trong khi Molecule còn đang chuẩn bị môi trường test.

Ví dụ tách các job còn giúp thiết lập **branch protection** bắt buộc các status check `Lint`, `Syntax` và `Molecule` trước khi merge. Tên check cần chọn ổn định trong cấu hình repository. Job integration có điều kiện chỉ chạy thủ công, vì vậy không nên đưa job luôn `skipped` vào danh sách required check cho mọi pull request nếu điều đó gây khóa luồng merge.

Nếu dự án lớn có nhiều roles, có thể dùng matrix để chạy Molecule riêng cho từng role/scenario hoặc workflow tái sử dụng. Tuy nhiên, job song song dùng chung staging DB, registry hoặc cloud resource có thể xung đột; cần cấp namespace/tài nguyên riêng hoặc kiểm soát concurrency.

## 11. Secrets, Ansible Vault và quyền truy cập ở từng giai đoạn

Việc chia job chỉ có giá trị bảo mật khi **mỗi job được cấp đúng quyền cần thiết**. Lint, syntax và các scenario Molecule thuần container thường không cần mật khẩu production. Nếu chúng chỉ cần biến bắt buộc để parse, nên tạo giá trị giả không nhạy cảm trong fixture, tránh cấp bí mật thật.

| Loại dữ liệu | Lint/Syntax | Molecule | Integration staging |
|---|---|---|---|
| Inventory | Fixture hoặc file tĩnh không chứa host thật | Inventory do Molecule dựng | Inventory staging được quản lý |
| Credentials SSH/WinRM | Không cần | Chỉ credential lab nếu driver yêu cầu | Credential staging có quyền tối thiểu |
| Ansible Vault password | Thường không cần; chỉ dùng fixture nếu bắt buộc | Chỉ secret lab riêng | Vault credential staging được cấp cho job đã duyệt |
| Token cloud/API | Không cần | Mock/fake token hoặc tài nguyên thử nghiệm | Token staging hoặc workload identity, hạn chế scope |
| Thông tin deploy production | Không cần | Không cần | Chỉ cấp ở workflow production riêng có phê duyệt |

### Cấp Vault password cho integration khi thực sự cần

Nếu playbook staging tham chiếu một tệp mã hóa bằng Ansible Vault, có thể đưa **Vault password đã được bảo vệ** vào bước job giống private key. Trong một shell step được cấp secrets, tạo tệp tạm dưới quyền hạn chế rồi truyền đường dẫn:

```bash
# Gia su STAGING_VAULT_PASSWORD do CI secret store cap vao environment.
set -euo pipefail
test -n "$STAGING_VAULT_PASSWORD"
umask 077
vault_tmp_dir="$(mktemp -d)"
trap 'rm -rf "$vault_tmp_dir"' EXIT
printf '%s\n' "$STAGING_VAULT_PASSWORD" > "$vault_tmp_dir/vault-pass"

ansible-playbook \
  -i inventories/staging/hosts.yml \
  tests/integration.yml \
  --vault-id "staging@$vault_tmp_dir/vault-pass"
```

Đoạn này minh họa **cách cấp Vault password**, không thay thế cách cấp SSH private key ở workflow trước. Nếu cần cả hai, đặt chúng trong **cùng một bước shell an toàn** hoặc dùng credential injection chuẩn của nền tảng CI/Controller. Tên Vault ID phải phù hợp tệp đã được mã hóa. Không đẩy mật khẩu vào biến `--extra-vars` theo dạng plaintext hoặc commit vào repository.

Nếu dùng Automation Controller/AWX, có thể chuyển các bước integration sang Job Template với inventory, Execution Environment, Machine Credential và Vault Credential tương ứng; workflow CI chỉ kích hoạt job được phê duyệt qua cơ chế của tổ chức. Quyền **chạy** một Job Template có thể dẫn đến quyền sử dụng credential dù không xem được giá trị rõ, nên vẫn phải áp dụng RBAC.

### Log và artifacts của job

- Giữ `no_log: true` cho task xử lý token, mật khẩu hoặc nội dung template nhạy cảm.
- Không bật `--diff` vô điều kiện cho playbook chứa secrets; file cấu hình đã giải mã có thể xuất hiện trong diff nếu task không được bảo vệ.
- Không upload workspace chứa private key, Vault password file hoặc log verbose có biến bí mật làm CI artifact.
- Chỉ xuất kết quả có ích cho reviewer: job status, số task thay đổi, tên bài test thất bại và log đã loại bỏ secrets.
- Không chỉ dựa vào tính năng “mask secret” của CI: biến đổi/encode một giá trị hoặc in nội dung từ API khác có thể vượt ngoài khả năng che log.

## 12. Cách đọc thất bại và biết bước nào cần sửa

| Job thất bại | Dấu hiệu thường gặp | Điều cần kiểm tra đầu tiên |
|---|---|---|
| Lint | Vi phạm `fqcn`, naming, YAML style, rule của đội | File và rule được báo; sửa nguồn hoặc giải thích ngoại lệ cụ thể |
| Syntax | Không tìm thấy role/module, YAML sai, import không nạp được | `ansible-core`, collections, paths, inventory fixture và vị trí lỗi |
| Molecule Create | Docker daemon, image hoặc driver lỗi | Quyền của runner, plugin Docker, image tag/digest, network pull |
| Molecule Converge | Role lỗi khi áp dụng vào instance | Module, quyền trong container, package và prerequisite |
| Molecule Idempotence | Lượt chạy thứ hai vẫn có task `changed` | Task dùng shell/command, template có dữ liệu thay đổi liên tục, handler và logic thay đổi |
| Molecule Verify | Task đã chạy nhưng assertion không khớp | Trạng thái thực trong instance, biến defaults và expectations của test |
| Integration connect | `UNREACHABLE`, lỗi SSH/WinRM, host key, DNS | Network từ runner, inventory, key, known hosts, authentication |
| Integration become | `sudo` bị từ chối hoặc thiếu đặc quyền | Quyền của tài khoản staging và cấu hình privilege escalation |
| Integration behavior | Service không chạy, HTTP health lỗi, API 403 | Dependency, config, network service, credential/RBAC và trạng thái cuối |
| Chỉ CI lỗi, local đạt | Runtime, image, Python, paths hoặc environment khác nhau | So sánh phiên bản toolchain, collection path, user, môi trường CI |

Điều tra theo **lớp đầu tiên gây lỗi thực sự**. Nếu Molecule thất bại vì Docker daemon không hoạt động, sửa role có thể không giải quyết vấn đề; nếu syntax đạt nhưng integration lỗi SSH, không cần tăng thêm quy tắc YAML. Tránh tắt một job chỉ vì nó thất bại không ổn định: hãy xác định nguồn nondeterminism như image `latest`, package không khóa phiên bản, API không ổn định hoặc tài nguyên staging dùng chung.

### Phản hồi chất lượng của pipeline

Một pipeline hữu ích nên:

1. Báo job thất bại rõ và giữ exit code khác 0 để cổng bảo vệ hoạt động.
2. Chỉ cấp quyền tối thiểu cần thiết cho job.
3. Có timeout và giới hạn retries khi phụ thuộc mạng/registry.
4. Sử dụng cùng toolchain đã kiểm chứng giữa laptop và CI, hoặc ghi rõ chỗ khác biệt.
5. Giữ kết quả đủ để điều tra mà không lộ credential.
6. Dừng promotion khi integration fail, thay vì dùng `continue-on-error` cho một test bảo vệ bắt buộc.

Đừng đánh đồng **pipeline xanh** với **bản phát hành sẵn sàng cho mọi hệ thống**: coverage của test phụ thuộc các scenario, inventory và điều kiện ứng dụng đã được chọn.

## 13. Những sai lầm thường gặp khi chia pipeline

### 13.1. Dùng syntax check thay cho Molecule

Playbook phân tích thành công không bảo đảm module thực thi đúng. Ví dụ `ansible.builtin.template` với biến chưa có có thể chỉ gây lỗi khi role thật sự chạy ở một nhánh nhất định. Molecule giúp đi qua role và kiểm tra file đã tạo.

### 13.2. Chạy Molecule nhưng không có verify thực chất

Nếu role không trả lỗi, `converge` có thể đạt dù cấu hình không đúng theo kỳ vọng của ứng dụng. Một `verify.yml` đọc file, truy vấn service hoặc gọi health endpoint sẽ cung cấp bằng chứng độc lập. Không viết test chỉ xác nhận đúng biểu thức mà code source cũng sử dụng, vì cả hai có thể cùng mắc lỗi.

### 13.3. Dùng Molecule Docker để chứng minh mọi thứ tương thích production

Một container không có systemd, SELinux policy hay các service phụ thuộc sẽ cho kết quả khác VM production. Molecule phù hợp kiểm tra logic role và các trạng thái trong môi trường đã chọn; integration trên staging giúp kiểm tra các phụ thuộc thật.

### 13.4. Dùng cùng credential production cho mọi job

Các kiểm tra tĩnh và scenario lab thường không cần quyền production. Cấp secrets production cho mọi pull request tăng rủi ro đáng kể và làm khó phân biệt lỗi môi trường với lỗi code. Tách inventory/credential theo lớp và đặt approval cho job có tác động thực.

### 13.5. Kiểm tra idempotence bằng việc che trạng thái thay đổi

Đặt `changed_when: false` lên task thực sự sửa cấu hình chỉ để làm Molecule idempotence đạt là cách che vấn đề. Cần dùng module trạng thái phù hợp, kiểm tra nội dung trước khi ghi hoặc khai báo `creates`/`removes` khi module hỗ trợ. Với thao tác bắt buộc thay đổi mỗi lần, ghi rõ lý do và thiết kế scenario riêng thay vì tuyên bố toàn role idempotent.

### 13.6. Chạy integration song song trên cùng staging

Hai job cùng sửa một service hoặc database có thể làm test fail ngẫu nhiên. Nếu cần song song, dùng namespace hoặc môi trường ephemeral riêng từng job. Nếu chung một tập staging servers, giới hạn concurrency và kiểm soát thứ tự promote.

### 13.7. Quên kiểm tra tác động của `--check`

`ansible-playbook --check` hỗ trợ xem trước nhiều thay đổi nhưng module có thể chỉ hỗ trợ một phần, đặc biệt task liên quan lệnh shell, API ngoài hoặc resource chưa tồn tại. Có thể thêm một job dry-run nếu hữu ích, nhưng nó **không thay cho Molecule hay integration** và cần xem giới hạn check mode theo module.

## 14. Bài tập tự kiểm tra

### Bài tập A — Một playbook đạt lint nhưng lỗi syntax

**Đề:** CI báo `Lint: pass`, `Syntax: failed` vì không tìm thấy `community.general.ufw`. Bạn sửa ở đâu?

**Gợi ý:** Kiểm tra collection đã được khai báo và cài đúng phiên bản trong môi trường job syntax chưa; kiểm tra FQCN và `requirements.yml`. Lint pass không chứng minh module tồn tại trong runtime của syntax.

### Bài tập B — Molecule converge đạt nhưng verify thất bại

**Đề:** Task `win_template` hoặc `template` chạy không lỗi, nhưng `verify` kiểm tra cổng 8080 lại thấy 9090. Điều này nói lên điều gì?

**Gợi ý:** Role đã thực thi nhưng kết quả khác kỳ vọng. Kiểm tra biến override, defaults, inventory của scenario và nguồn template. Chỉ đổi test expectation nếu giá trị mới thực sự là yêu cầu đã được duyệt.

### Bài tập C — Molecule báo không idempotent

**Đề:** Một task `command: date > /tmp/build-time` báo `changed` ở cả hai lượt converge. Bạn xử lý thế nào?

**Gợi ý:** Xác định tác vụ có thực sự cần cập nhật file mỗi lượt không. Nếu muốn ghi một lần, dùng module trạng thái thích hợp hoặc guard có cơ sở; nếu dữ liệu thay đổi có chủ đích, không coi task đó idempotent và tách điều kiện kiểm tra đúng.

### Bài tập D — Pull request cần chạy kiểm thử tích hợp staging

**Đề:** Một contributor gửi PR từ fork. Pipeline lint/syntax/Molecule đạt, nhưng họ yêu cầu job tự động lấy SSH key staging để chạy integration. Có nên cấp không?

**Gợi ý:** Không cấp credential staging cho mã chưa được tin cậy. Thiết kế bước review/approval và quy tắc branch/environment trước khi chạy job có quyền vào hạ tầng; có thể kiểm thử PR trong container hoặc môi trường ephemeral không có secrets nhạy cảm.

### Bài tập E — Vai trò của `needs`

**Đề:** Job integration chạy ngay trong lúc Molecule vẫn chưa xong, dẫn đến sửa staging rồi mới phát hiện role lỗi. Sửa điều phối thế nào?

**Gợi ý:** Đặt `needs: [lint, syntax, molecule]` cho integration và bảo đảm các job trước được cấu hình fail pipeline đúng cách. Job integration chỉ được phép chạy khi cổng kiểm tra thành công.

### Bài tập F — Local chạy đạt, CI chạy lỗi

**Đề:** `molecule test` thành công trên laptop nhưng job GitHub Actions không tìm thấy Docker driver. Bạn điều tra gì?

**Gợi ý:** So sánh phiên bản Molecule và `molecule-plugins[docker]` trong Python environment, trạng thái Docker daemon và cấu hình scenario. Khóa dependency thay vì dựa vào những package có sẵn trên máy cá nhân.

### Bài tập G — Integration đạt nhưng ứng dụng vẫn lỗi

**Đề:** Ansible báo tất cả task `ok`, tệp cấu hình đã đúng, nhưng API của ứng dụng trả `503`. Test nào cần bổ sung?

**Gợi ý:** Thêm kiểm tra sức khỏe ứng dụng, phụ thuộc database, network route hoặc service start và timeout phù hợp vào integration. Kiểm tra file chỉ là một phần của trạng thái cuối.

## 15. Checklist đưa bốn lớp kiểm tra vào CI/CD

- [ ] Lint có phạm vi rõ, ruleset được quản lý và job thất bại khi vi phạm bắt buộc.
- [ ] Syntax kiểm tra đúng entrypoint playbook, tìm được roles/collections và dùng inventory fixture phù hợp.
- [ ] Molecule có driver/platform đủ điều kiện, scenario `converge`, `verify` và kiểm tra idempotency có ý nghĩa.
- [ ] Integration thực thi trên staging/ephemeral environment với kết nối, credential và phụ thuộc gần production.
- [ ] Có assertion kiểm tra **kết quả cuối**, không chỉ kiểm tra Ansible exit code.
- [ ] Các job tĩnh/lab không được cấp credential production.
- [ ] Job integration được bảo vệ bằng `needs`, approval, branch policy và giới hạn runner đáng tin cậy.
- [ ] Toolchain, collections, Python dependencies và test image đã được khóa phiên bản phù hợp.
- [ ] CI logs, artifacts và `--diff` không tiết lộ secrets; Ansible Vault được cấp khóa giải mã từ nguồn an toàn.
- [ ] Các job có timeout, xử lý xung đột staging và phân loại lỗi theo lớp.
- [ ] Quy trình sau integration xác định ai phê duyệt production, cách triển khai theo nhóm và rollback khi cần.

## 16. Tài liệu tham khảo

- [Ansible — `ansible-playbook` CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html): cú pháp `--syntax-check`, `--check`, `--diff`.
- [Ansible Lint documentation](https://ansible.readthedocs.io/projects/lint/): cấu hình và quy tắc chất lượng mã Ansible.
- [Molecule documentation](https://ansible.readthedocs.io/projects/molecule/): scenarios, drivers, converge, verify và test lifecycle.
- [Ansible — Playbook best practices](https://docs.ansible.com/projects/ansible/latest/tips_tricks/ansible_tips_tricks.html): các gợi ý cấu trúc và vận hành playbook.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): jobs, `needs`, `if`, environment và runners.
- [GitHub Actions — Secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions): cách cấp và quản lý secrets cho workflow.

Tài liệu của Molecule, plugin Docker và Ansible có thể thay đổi giữa các phiên bản. Khi áp dụng, đối chiếu các tham số CLI, driver và Python dependencies với đúng bộ phiên bản mà CI thực sự cài.

**Kết luận:** Một pipeline Ansible đáng tin cậy chia công việc thành **lint để giữ chuẩn mã**, **syntax để xác nhận Ansible phân tích được**, **Molecule để kiểm tra hành vi role trong môi trường cô lập**, và **integration để xác minh kết nối cùng trạng thái ứng dụng trong môi trường thực tế**. Ghép các job bằng cổng phụ thuộc, cấp quyền theo giai đoạn và kiểm tra trạng thái cuối giúp phát hiện lỗi sớm, giảm rủi ro với secrets và triển khai cấu hình nhất quán trên nhiều máy.
