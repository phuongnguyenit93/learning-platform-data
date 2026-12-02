# Kiểm thử role bằng Molecule rồi tích hợp vào CI

Một role Ansible có thể vượt qua kiểm tra YAML và cú pháp nhưng vẫn triển khai sai: file cấu hình có mode quá rộng, Jinja2 render sai giá trị, handler chạy không đúng lúc hoặc một task luôn báo thay đổi mỗi lần thực thi. Khi role được dùng trên hàng chục hay hàng trăm máy, những lỗi này có thể gây gián đoạn đáng kể. Cần kiểm thử **hành vi thật** trong môi trường ngắn hạn trước khi đưa thay đổi vào staging và production.

**Molecule** hỗ trợ kiểm thử Ansible roles và collections qua các **scenarios**. Một scenario có thể tạo instance thử nghiệm, chạy role (*converge*), kiểm tra tính lặp lại (*idempotence*), xác minh trạng thái sau chạy (*verify*) và dọn instance. Tích hợp Molecule vào CI giúp pull request có bằng chứng tự động về tính đúng của role.

Bài thuộc chương **Thực hành** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Kiến thức sử dụng inventory, kết nối, playbook, module, Jinja2, roles, collections, Vault, kiểm tra thay đổi trước khi chạy và triển khai trên nhiều máy đều được vận dụng.

**Kết quả học tập:** bạn sẽ tạo một role mẫu quản lý file cấu hình, thiết kế scenario Molecule với Docker driver, viết hậu kiểm bằng Ansible, phát hiện lỗi idempotence và xây một workflow CI riêng không có quyền truy cập production.

> **Phạm vi:** Ví dụ dùng container thử nghiệm chỉ quản lý file, không yêu cầu systemd, quyền privileged hay credential thật. CLI và driver plugin Molecule có thể thay đổi theo phiên bản; hãy pin bộ phiên bản đã kiểm tra và đối chiếu trợ giúp CLI khi áp dụng vào dự án.

## 1. Vai trò của Molecule trong chuỗi kiểm thử

Mỗi tầng kiểm tra giải quyết một loại rủi ro khác nhau:

| Tầng kiểm tra | Mục đích | Điều không tự chứng minh |
| --- | --- | --- |
| **yamllint** | Kiểm tra cú pháp và style YAML | Role tạo cấu hình đúng |
| **ansible-lint** | Phát hiện nhiều anti-pattern Ansible | Mọi task chạy đúng trên OS đích |
| **--syntax-check** | Parse playbook, kiểm tra cấu trúc và một số module resolution | File/config thực đã thay đổi đúng |
| **Molecule converge** | Chạy role trên instance test | Nội dung file đúng theo contract |
| **Molecule idempotence** | Phát hiện thay đổi thừa khi chạy lại | Role thực sự hội tụ về giá trị nghiệp vụ đúng |
| **Molecule verify** | Đọc trạng thái sau deploy, assert điều kiện độc lập | Môi trường test giống mọi đặc tính của production |
| **Staging/canary** | Kiểm tra ứng dụng, hệ điều hành, network và tích hợp thật | Không thể loại bỏ mọi rủi ro runtime |

Một pipeline tốt không xem **converge PASS** hoặc **exit code 0** là bằng chứng cuối cùng. Kết quả còn phải đạt kiểm tra owner, mode, nội dung, health và idempotence theo phạm vi role.

## 2. Các khái niệm cốt lõi

| Thành phần | Giải thích | Ví dụ |
| --- | --- | --- |
| **Scenario** | Tập cấu hình và playbooks của một kịch bản test | **molecule/default/** |
| **Driver** | Tạo, điều khiển và hủy môi trường thử | Docker, Podman, delegated/default tùy plugin |
| **Platform** | Định nghĩa instance/OS/image được test | Container Python |
| **Provisioner** | Công cụ áp dụng role lên platform | Ansible |
| **Verifier** | Công cụ kiểm chứng hậu triển khai | Ansible với stat/assert |
| **Create** | Khởi tạo instance | Tạo container |
| **Converge** | Thực thi role | Tạo file cấu hình |
| **Idempotence** | Chạy lại role và kiểm tra changed | Không thay đổi khi input không đổi |
| **Verify** | So sánh trạng thái thực với yêu cầu | Mode, nội dung, owner |
| **Destroy** | Dọn instance thử | Xóa container test |

Vòng đời tổng quát:

~~~mermaid
flowchart TD
    A[Chốt source commit và dependencies] --> B[Lint và syntax]
    B --> C[Create test instance]
    C --> D[Converge role]
    D --> E{Converge đạt?}
    E -- Không --> F[Thu log lỗi đã lọc]
    E -- Có --> G[Chạy lại để kiểm tra idempotence]
    G --> H{Không còn thay đổi thừa?}
    H -- Không --> F
    H -- Có --> I[Verify trạng thái]
    I --> J{Đạt yêu cầu?}
    J -- Không --> F
    J -- Có --> K[Ghi kết quả PASS]
    F --> L[Destroy / cleanup]
    K --> L
~~~

Bài này dùng **Ansible verifier**, nghĩa là kịch bản hậu kiểm cũng là playbook. Có thể sử dụng framework test khác khi tổ chức có lý do cụ thể, nhưng không cần thêm lớp dependency không cần thiết cho một role nhỏ.

### Driver và ranh giới đặc quyền

Docker daemon thường có quyền rất lớn đối với Docker host. Vì thế, job Molecule của pull request phải chạy trên **runner cách ly**, không dùng Docker socket production và không mount các thư mục chứa secrets lên container. Role kiểm thử chỉ thao tác file không cần **privileged: true**.

Nếu role quản lý kernel, firewall, systemd hoặc network stack, container Python tối giản không thể đại diện đầy đủ. Hãy chọn máy ảo hoặc môi trường tích hợp phù hợp thay vì mở rộng đặc quyền Docker tùy tiện.

## 3. Bài thực hành: hợp đồng của role app_config

Tạo role **app_config** với mục đích quản lý một file cấu hình giả. Hợp đồng đầu ra:

| Hạng mục | Giá trị |
| --- | --- |
| Thư mục | **/etc/example-molecule** |
| File | **/etc/example-molecule/app.conf** |
| Owner và group | **root:root** trong container thử |
| Quyền thư mục | **0755** |
| Quyền file | **0644**, vì chỉ dùng dữ liệu không nhạy cảm |
| Nội dung bắt buộc | **name=demo-app**, **port=8080**, **environment=lab** |
| Chạy lần thứ hai | Không báo thay đổi khi đầu vào giữ nguyên |
| Secrets | Không có |
| Phạm vi | Chỉ một container test do Molecule quản lý |

**Không áp dụng 0644 cho file chứa password hoặc private key.** Khi ứng dụng dùng secrets thật, phải thiết kế owner/group/mode riêng, dùng Vault/secret manager và kiểm tra không rò dữ liệu.

Cấu trúc project:

~~~text
ansible-project/
├── .github/
│   └── workflows/
│       └── molecule-role.yml
├── requirements-molecule.in
├── requirements-molecule.lock
└── roles/
    └── app_config/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── templates/
        │   └── app.conf.j2
        └── molecule/
            └── default/
                ├── molecule.yml
                ├── converge.yml
                └── verify.yml
~~~

Các đường dẫn là **cấu trúc thực hành** để người học có thể tạo các file trong dự án riêng. Trong nhiệm vụ biên soạn bài học, không cần tạo hoặc chạy các file mẫu đó.

## 4. Chuẩn bị công cụ và phiên bản

Cần có Python, Ansible, Molecule, Docker driver plugin và một Docker daemon được phép sử dụng. Trên Linux/macOS:

~~~bash
python3 -m venv .venv
. .venv/bin/activate

python --version
docker version
~~~

Tệp **requirements-molecule.in** liệt kê nhu cầu đầu vào:

~~~text
ansible-core
molecule
molecule-plugins[docker]
ansible-lint
yamllint
~~~

Tệp **.in** trên chưa pin phiên bản. Trong lab cô lập, có thể dùng nó để khám phá công cụ:

~~~bash
python -m pip install -r requirements-molecule.in

ansible-playbook --version
molecule --version
ansible-lint --version
yamllint --version
~~~

**CI không nên cài các package nổi mới nhất không kiểm soát mỗi lần chạy.** Dùng một bộ **requirements-molecule.lock** đã được resolve, review và kiểm thử hoặc dùng Execution Environment/runner image có digest bất biến. Nếu dùng thêm collections/SDK, pin chúng theo ma trận tương thích với ansible-core.

Một số phiên bản Docker driver có dependencies bổ sung, như Docker SDK và Ansible connection plugin. Khi gặp lỗi thiếu library hoặc driver, hãy kiểm tra phiên bản đã pin, metadata của driver và lệnh **ansible-doc** thay vì tự cài các gói ngẫu nhiên trên runner.

## 5. Khai báo defaults của role

**roles/app_config/defaults/main.yml**:

~~~yaml
---
app_config_name: demo-app
app_config_port: 8080
app_config_environment: lab
app_config_dir: /etc/example-molecule
~~~

Role nhận biến từ Ansible inventory/playbook nhưng defaults cung cấp giá trị an toàn cho lab. Kiểm thử không nên dựa vào secret hoặc hostvars của production. Nếu thay đổi biến vào một scenario khác, cần xác định rõ đầu ra kỳ vọng tương ứng.

## 6. Viết tasks của role

**roles/app_config/tasks/main.yml**:

~~~yaml
---
- name: Kiểm tra đầu vào của app_config
  ansible.builtin.assert:
    that:
      - app_config_name is string
      - app_config_name is match('^[a-z][a-z0-9-]*$')
      - app_config_port is integer
      - app_config_port >= 1
      - app_config_port <= 65535
      - app_config_environment in ['lab', 'staging', 'production']
      - app_config_dir == '/etc/example-molecule'
    fail_msg: Dữ liệu đầu vào cho app_config không hợp lệ.

- name: Tạo thư mục cấu hình
  ansible.builtin.file:
    path: "{{ app_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: '0755'

- name: Render cấu hình ví dụ
  ansible.builtin.template:
    src: app.conf.j2
    dest: "{{ app_config_dir }}/app.conf"
    owner: root
    group: root
    mode: '0644'
~~~

**Ansible file/template** có hợp đồng trạng thái mong muốn. Nếu thư mục/file đã đúng, lần chạy sau thông thường không báo changed. Role không sử dụng **become** do container test dự kiến chạy dưới root; nếu đổi user/container, cần đánh giá lại quyền và test.

**mode** được ghi dạng chuỗi có dấu nháy, giúp tránh YAML diễn giải sai kiểu số. Đường dẫn được ràng buộc cố định theo lab để hạn chế nguy cơ test vô tình ghi vào một path khác.

### Template Jinja2

**roles/app_config/templates/app.conf.j2**:

~~~jinja2
# Managed by Ansible. Non-secret training data.
[app]
name={{ app_config_name }}
port={{ app_config_port }}
environment={{ app_config_environment }}
~~~

Template cố ý **không dùng timestamp, random ID hoặc lookup không ổn định**. Nếu dữ liệu đầu vào không đổi, file render phải như cũ. Với ứng dụng thật, cần lệnh validate cú pháp trước khi thay file, kiểm soát handler và kiểm tra dịch vụ sau deploy.

## 7. Khai báo Molecule scenario

**roles/app_config/molecule/default/molecule.yml**:

~~~yaml
---
driver:
  name: docker

platforms:
  - name: app-config-instance
    image: docker.io/library/python:3.12-slim
    pre_build_image: true
    command: sleep infinity

provisioner:
  name: ansible

verifier:
  name: ansible

scenario:
  test_sequence:
    - dependency
    - destroy
    - syntax
    - create
    - converge
    - idempotence
    - verify
    - destroy
~~~

**Giải thích:**

- **driver: docker** dùng driver của **molecule-plugins[docker]**.
- **image** là image Python phù hợp với role chỉ quản lý file, không cần systemd.
- **pre_build_image: true** sử dụng image đã được xây, không yêu cầu Molecule tạo image từ Dockerfile riêng.
- **command: sleep infinity** giữ instance chạy để Ansible thực thi task.
- **provisioner/verifier: ansible** dùng playbooks cho triển khai và hậu kiểm.
- **test_sequence** mô tả rõ những cổng được yêu cầu, gồm idempotence/verify và destroy.

Image **python:3.12-slim** chưa pin digest, phù hợp minh họa nhưng không bảo đảm build tái lập trong dài hạn. Trước khi dùng trong CI chính thức, chốt digest được phê duyệt; kiểm tra kiến trúc CPU và tính tương thích Python với ansible-core.

Một số bản Molecule có default sequences hoặc driver capabilities khác nhau. Nếu công cụ của bạn không nhận một action hoặc cú pháp, kiểm tra **molecule --help** và tài liệu tương ứng version đã pin. **Không âm thầm bỏ idempotence hoặc verify** chỉ để làm test xanh.

### Vì sao không dùng privileged?

Role chỉ sửa filesystem nội bộ của container. Không cần truy cập kernel, Docker socket của host, network namespace đặc quyền hay volume ngoài. Việc bật privileged làm tăng rủi ro mà không cải thiện giá trị kiểm thử của role này.

## 8. Playbook converge

**roles/app_config/molecule/default/converge.yml**:

~~~yaml
---
- name: Áp dụng role lên container Molecule
  hosts: all
  gather_facts: false

  roles:
    - role: app_config
~~~

Playbook chạy role trên inventory instance Molecule tạo ra. Nếu role không được tìm thấy, kiểm tra layout project, đường dẫn roles, tên role và log Molecule. Không thay bằng **hosts: production** hoặc cố đưa SSH key production vào scenario.

**Converge PASS** nghĩa là Ansible đã thực thi role trong điều kiện thử. Nó **không chứng minh nội dung file đúng**; ví dụ template render sai port nhưng không gây lỗi cú pháp vẫn có thể khiến converge thành công.

## 9. Playbook verify: kiểm tra trạng thái thật

**roles/app_config/molecule/default/verify.yml**:

~~~yaml
---
- name: Xác minh file do app_config tạo
  hosts: all
  gather_facts: false

  tasks:
    - name: Đọc metadata thư mục
      ansible.builtin.stat:
        path: /etc/example-molecule
        follow: false
      register: dir_state

    - name: Đọc metadata file
      ansible.builtin.stat:
        path: /etc/example-molecule/app.conf
        follow: false
        get_checksum: true
      register: file_state

    - name: Kiểm tra owner, group và mode
      ansible.builtin.assert:
        that:
          - dir_state.stat.exists
          - dir_state.stat.isdir
          - dir_state.stat.mode == '0755'
          - file_state.stat.exists
          - file_state.stat.isreg
          - file_state.stat.pw_name == 'root'
          - file_state.stat.gr_name == 'root'
          - file_state.stat.mode == '0644'
          - file_state.stat.size > 0
        fail_msg: File hoặc thư mục không đúng policy.

    - name: Đọc nội dung DEMO nhỏ từ file test
      ansible.builtin.slurp:
        src: /etc/example-molecule/app.conf
      register: file_data
      no_log: true

    - name: Xác nhận nội dung cấu hình
      ansible.builtin.assert:
        that:
          - "'[app]' in config_text"
          - "'name=demo-app' in config_text"
          - "'port=8080' in config_text"
          - "'environment=lab' in config_text"
        fail_msg: Cấu hình sau render không đạt.
      vars:
        config_text: "{{ file_data.content | b64decode }}"
      no_log: true
~~~

Ở đây dùng **slurp** vì file demo nhỏ và không nhạy cảm. Với file production có secret hoặc nội dung lớn, nên xác minh quyền, checksum, parser hoặc trạng thái dịch vụ bằng cách **không trả plaintext về runner**. **no_log** hạn chế ghi dữ liệu vào log Ansible, không thay thế quyền filesystem.

Verify có các giá trị mong đợi độc lập với template: **demo-app/8080/lab**. Nếu cùng một công thức sai được sao chép từ role sang verify, cả hai có thể sai giống nhau mà test vẫn PASS. Do đó, test cần so trạng thái thực với **hợp đồng nghiệp vụ**, không chỉ với chính biến nội bộ của role.

## 10. Chạy Molecule theo từng bước

Từ thư mục role:

~~~bash
cd roles/app_config

molecule --version
molecule list -s default

# Tạo container thử
molecule create -s default

# Áp dụng role
molecule converge -s default

# Kiểm tra lần chạy lại không phát sinh thay đổi
molecule idempotence -s default

# Kiểm tra trạng thái sau triển khai
molecule verify -s default

# Xóa môi trường thử
molecule destroy -s default
~~~

Để chạy toàn bộ sequence:

~~~bash
molecule test -s default
~~~

Lệnh **molecule test** dựa trên test_sequence của scenario. Khi học hoặc debug, tách bước giúp quan sát tài nguyên trước khi destroy; trong CI, nên chạy toàn bộ để có kết quả rõ ràng và dọn instance.

Phân biệt lỗi:

| Bước lỗi | Diễn giải chính | Kiểm tra đầu tiên |
| --- | --- | --- |
| **create** | Driver/daemon/image/container lỗi | Docker daemon, quyền socket, image pull |
| **converge** | Role không áp dụng được | Biến, module, Python, owner/path, task error |
| **idempotence** | Chạy lại còn changed không mong đợi | Template timestamp, command, handlers |
| **verify** | Trạng thái thực không đúng | Nội dung, quyền, owner, cấu hình |
| **destroy** | Tài nguyên test tồn đọng | Container state, cleanup, quyền runner |

Khi chạy thủ công, cần đảm bảo **destroy** được thực hiện sau khi điều tra. Với runner tự quản, thiết lập thêm quy trình dọn tài nguyên quá hạn phòng trường hợp job bị hủy hoặc máy mất nguồn.

## 11. Đọc đúng ý nghĩa idempotence

Mục tiêu là lần chạy thứ hai không tạo thay đổi khi trạng thái đã đạt:

~~~text
Lần 1:
  directory  changed=true
  template   changed=true

Lần 2:
  directory  changed=false
  template   changed=false
~~~

Những lỗi thường khiến idempotence FAIL:

- Template có **now()**, UUID mới hoặc timestamp mỗi lần render.
- Task **command/shell** luôn báo changed dù không sửa gì.
- Module/package cập nhật phiên bản trôi nổi mà không pin.
- Task ghi file với thứ tự dữ liệu không ổn định.
- Handler được kích hoạt từ task báo changed thừa.

**Đừng sửa bằng changed_when: false ở mọi task.** Cách đó che tín hiệu thay đổi thật, khiến Molecule không phát hiện drift. Ưu tiên module khai báo, so sánh trạng thái và điều kiện thay đổi đúng.

Một module hoặc plugin tự phát triển cũng có thể báo **changed=false** dù đã ghi. Vì vậy, **idempotence PASS không chứng minh verify PASS** và càng không chứng minh không có side effect bên ngoài.

## 12. Phân biệt syntax, check mode và idempotence

| Kiểm tra | Câu hỏi | Hạn chế |
| --- | --- | --- |
| **--syntax-check** | Playbook parse được không? | Không áp dụng trạng thái thật |
| **--check** | Module dự đoán thay đổi mà không ghi được không? | Không phải module nào cũng hỗ trợ mô phỏng đầy đủ |
| **idempotence** | Sau apply, lần chạy lại còn thay đổi không? | Không bảo đảm output đúng nghiệp vụ |
| **verify** | Kết quả sau apply đúng contract không? | Phụ thuộc chất lượng assertions |

Ví dụ role có task tạo thư mục rồi task tiếp theo đọc file vừa tạo: **check mode** có thể báo lỗi ở bước đọc vì bước tạo chưa thật sự ghi file. Đây là giới hạn mô phỏng, không phải bằng chứng role apply thật sẽ lỗi.

Molecule có thể hỗ trợ hành động kiểm tra check mode theo version/cấu hình, nhưng **không đồng nhất nó với idempotence**. Khi cần một gate **--check**, hãy thực hiện trên một instance/lab thích hợp và xác minh test không gây tác động.

## 13. Bổ sung test cho đầu vào sai và drift

Scenario mặc định mới kiểm tra **happy path**. Một role đáng tin cậy cần cả trường hợp âm tính:

| Trường hợp | Dữ liệu/tình huống | Kỳ vọng |
| --- | --- | --- |
| Hợp lệ | port=8080, name=demo-app | Converge và verify PASS |
| Sai port | port=70000 | Assert FAIL trước khi tạo file |
| Sai kiểu | port là chuỗi **"8080"** | FAIL nếu contract yêu cầu integer |
| Sai tên | name chứa ký tự ngoài allowlist | FAIL |
| Sai environment | environment=unknown | FAIL |
| Drift mode | File bị sửa thành 0666 trong lab | Verify FAIL |
| Drift content | port trong file bị sửa thành 9000 | Verify FAIL |
| Chạy lại với input cũ | Trạng thái đã đúng | Idempotence PASS |

Test âm tính có **expected failure**: một assertion fail có chủ đích chỉ được tính test PASS khi test runner xác nhận **đúng điều kiện lỗi**. Không đưa playbook cố tình FAIL thẳng vào required test_sequence mà không có bộ kiểm tra expected status.

### Thử phát hiện drift

Sau converge trên container lab, thay mode file bằng một thao tác test đã kiểm soát rồi chạy verify. Nếu verify vẫn PASS, có nghĩa bài test đang thiếu kiểm tra quan trọng. Sau đó chạy converge để phục hồi mode 0644 và kiểm tra idempotence một lần nữa.

**Không thử thay permission trên production** hoặc sử dụng volume host thật để tái hiện lỗi. Tất cả diễn ra trong instance thử do Molecule quản lý.

## 14. CI với GitHub Actions

Workflow tham khảo đặt tại **.github/workflows/molecule-role.yml**. Nó giả định có **requirements-molecule.lock** hợp lệ đã được tạo, pin/review bởi nhóm, role và scenario như bài trên, Docker daemon của runner sử dụng được.

~~~yaml
name: Molecule role tests

on:
  pull_request:
    paths:
      - "roles/app_config/**"
      - "requirements-molecule.lock"
      - ".github/workflows/molecule-role.yml"
  push:
    branches:
      - main
    paths:
      - "roles/app_config/**"
      - "requirements-molecule.lock"
      - ".github/workflows/molecule-role.yml"

permissions:
  contents: read

jobs:
  test-role:
    runs-on: ubuntu-latest
    timeout-minutes: 30

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install reviewed toolchain
        run: |
          python -m pip install -r requirements-molecule.lock

      - name: Report runtime versions
        run: |
          ansible-playbook --version
          molecule --version
          docker version

      - name: Static checks
        run: |
          yamllint roles/app_config
          ansible-lint roles/app_config

      - name: Molecule test
        working-directory: roles/app_config
        run: molecule test -s default
~~~

**Cần hoàn thiện khi dùng thật:**

- **requirements-molecule.lock** không phải placeholder: phải chứa phiên bản/hashes đã resolve và được kiểm thử.
- **actions/checkout@v4** và **actions/setup-python@v5** dùng tag cho mục đích học; nên pin các actions theo **full commit SHA** đã được duyệt để tăng khả năng kiểm soát supply chain.
- **ubuntu-latest** có thể đổi runner image theo thời gian; với yêu cầu tái lập chặt, pin runner image/công cụ phù hợp.
- Chốt Docker image bằng digest được phê duyệt.
- Nếu role dùng collections ngoài **ansible.builtin**, cài từ **requirements.yml** có version pin hoặc đóng gói vào Execution Environment.
- **Branch protection/required status checks** cần được cấu hình trên GitHub, workflow tự chạy không đồng nghĩa merge sẽ bị chặn nếu FAIL.
- Nên thêm workflow lint/test cho thay đổi ngoài đường dẫn role nhưng ảnh hưởng shared variables, collections hoặc custom plugins; **paths filter** quá hẹp có thể bỏ sót những thay đổi có liên quan.

### Không đưa credentials production vào PR job

PR có thể chứa code chưa tin cậy. Docker daemon trên CI runner là quyền mạnh; job Molecule cần:

1. Chạy trên runner cô lập, tốt nhất ephemeral và không có kết nối tới mạng production.
2. Không cấp SSH key, mật khẩu Vault hay cloud token production.
3. Không dùng self-hosted runner chung với các job có secrets/đặc quyền production cho code PR.
4. Không mount **~/.ssh**, **/var/run/docker.sock** của host production hay thư mục nhạy cảm vào container thử.
5. Giữ GitHub token permission tối thiểu **contents: read**.
6. Không dùng cấu hình quyền cao chạy nội dung PR chưa được kiểm soát, đặc biệt tránh lạm dụng **pull_request_target** cùng checkout code PR.

Chỉ sau khi PR checks PASS và được review/merge, pipeline triển khai riêng mới xét đến staging và approval production.

## 15. Test matrix: khi một container chưa đủ

Role chỉ tạo file có thể được kiểm tra trên một Python container, nhưng role quản lý package, service, network hoặc OS-specific paths cần thêm scenarios.

| Nhóm test | Khi cần | Môi trường phù hợp |
| --- | --- | --- |
| File/template | Test nhanh trên PR | Container Python có Ansible connection phù hợp |
| Package/service | Khác distro và init system | Container hỗ trợ thật hoặc VM |
| systemd | Cần lifecycle dịch vụ | VM/systemd test được quản lý |
| Firewall/kernel | Phụ thuộc kernel, network namespace | VM sandbox |
| Windows/WinRM | Hành vi Windows/NTFS | Windows VM lab |
| Network devices | CLI/firmware/connection plugin | Lab/simulator vendor phù hợp |
| Cloud API | SDK, IAM, region, quotas | Mock API hoặc cloud sandbox riêng |

Có thể tạo các thư mục **molecule/debian**, **molecule/enterprise-linux**, **molecule/negative-tests** với cấu hình và verifier riêng. **Tên scenario không tự thay đổi OS**: mỗi scenario phải khai báo platform/driver/biến phù hợp và có bằng chứng chạy.

Để kiểm tra nhiều phiên bản ansible-core, dùng môi trường riêng và lock khác nhau. Không cài hai version chồng lên nhau trong một virtual environment. Trong PR có thể chỉ chạy **smoke matrix** nhỏ, còn nightly/release suite thử nhiều OS và platform hơn.

## 16. Quan sát và lưu bằng chứng kiểm thử

Một kết quả Molecule PASS có giá trị nhất khi có thể xác định **nó kiểm tra revision nào, ở môi trường nào**.

| Trường | Giá trị nên lưu |
| --- | --- |
| Git revision | Commit SHA của role |
| Toolchain | ansible-core, Python, Molecule, driver plugin |
| Collections | Tên/version đã dùng |
| Scenario | default hoặc tên test matrix |
| Instance | Driver, OS/image digest |
| Steps | syntax, converge, idempotence, verify, destroy |
| Assertions | File content, mode, owner và các quy tắc liên quan |
| Result | Passed/failed theo từng giai đoạn |
| Security | Không chứa secrets, log có quyền/retention |

Manifest không nhạy cảm minh họa:

~~~yaml
---
role_test:
  commit: "REPLACE_WITH_REAL_COMMIT"
  scenario: default
  driver: docker
  image_digest: "REPLACE_WITH_REAL_DIGEST"
  ansible_core: "REPLACE_WITH_TESTED_VERSION"
  molecule: "REPLACE_WITH_TESTED_VERSION"
  result: "REPLACE_WITH_ACTUAL_RESULT"
  checks:
    - lint
    - syntax
    - converge
    - idempotence
    - verify_content
    - verify_permissions
~~~

Những chuỗi **REPLACE_WITH...** chưa phải kết quả thật. Pipeline phải thu dữ liệu từ test đã chạy, không tự ghi **passed** trước khi hậu kiểm hoàn tất.

**Không tăng verbose và dump toàn bộ hostvars/credentials** chỉ để có log nhiều hơn. Khi cần điều tra, lưu task failure, stdout đã lọc, version và đủ metadata để tái hiện; dùng **no_log** ở các task có secret.

## 17. Một số lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| **Unknown driver docker** | Thiếu plugin hoặc mismatch version | Kiểm tra **molecule-plugins[docker]** và bộ dependency |
| Docker daemon unavailable | Runner thiếu socket/quyền/service | **docker version**, quyền runner, Docker service |
| Image không pull được | Registry/auth/TLS/network | Kiểm tra image ref/digest và chính sách registry |
| Container thoát ngay | Command/entrypoint không giữ tiến trình | Kiểm tra **sleep infinity** và logs container |
| Python interpreter lỗi | Image thiếu Python phù hợp | Kiểm tra runtime image, interpreter và Ansible support |
| Role not found | Sai layout hoặc working directory | Kiểm tra role path, molecule scenario, log Molecule |
| Converge FAIL | Module, biến, ownership hoặc quyền file | Đọc task failure, không tự bật privileged |
| Idempotence FAIL | Task luôn changed hoặc file render không ổn định | So sánh task results giữa hai lần |
| Verify FAIL | Content/mode/owner không đạt | Đọc trạng thái thật trước khi sửa assertion |
| CI PASS local nhưng FAIL CI | Version/runner/image khác | Pin dependencies, ghi version và image digest |
| Check mode PASS nhưng apply FAIL | Module không mô phỏng toàn bộ | Test converge và verify thực |
| CI không chạy khi cần | Paths filter thiếu thay đổi liên quan | Bổ sung trigger cho shared dependencies/plugins |
| CI chạy nhưng không chặn merge | Chưa bật required checks | Branch protection |
| Container còn tồn đọng | Job bị hủy hoặc destroy lỗi | Cleanup runner, dọn theo label/run ID |
| systemd test trên image slim | Image không có service manager | Chọn môi trường VM phù hợp |
| Test in token vào log | Thiếu no_log, debug thừa | Test với token giả, bảo vệ artifacts |

**Tránh sửa lỗi bằng cách bỏ bước verify/idempotence, cấp privileged rộng hoặc đánh dấu changed=false vô điều kiện.** Các cách đó khiến test mất giá trị.

## 18. Vòng phát triển và triển khai an toàn

Một quy trình đề xuất:

~~~mermaid
flowchart TD
    A[Sửa role và tests] --> B[Lint + syntax]
    B --> C[Molecule test local]
    C --> D{PASS?}
    D -- Không --> A
    D -- Có --> E[Mở PR]
    E --> F[CI chạy trên runner cách ly]
    F --> G{Required checks PASS?}
    G -- Không --> A
    G -- Có --> H[Review và merge]
    H --> I[Test tích hợp trên staging]
    I --> J{Hậu kiểm đạt?}
    J -- Không --> K[Điều tra và sửa]
    J -- Có --> L[Approval production]
    L --> M[Canary + verify]
    M --> N{Canary đạt?}
    N -- Không --> K
    N -- Có --> O[Rollout theo batch]
~~~

Molecule giúp cắt ngắn vòng phản hồi **trước staging**, nhưng không phải một công cụ phê duyệt production. Khi một role thay đổi firewall, access control, sudo, SSH hoặc database, cần giữ bản cấu hình/phiên bản trước và kiểm tra khả năng rollback trên môi trường đại diện.

Một bộ test có giá trị phải đáp ứng đồng thời **tính đúng, tính lặp lại, kiểm soát phạm vi và bảo mật**.

## 19. Bài tập thực hành

**Bài 1 — Khác biệt converge và verify.** Nêu tình huống converge PASS nhưng nội dung app.conf sai. Viết một assert phát hiện sai sót.

**Bài 2 — Tự viết scenario.** Tạo molecule.yml cho Docker driver, image có Python, không privileged, test sequence có create, converge, idempotence, verify, destroy. Giải thích vì sao không cần mount Docker socket vào container test.

**Bài 3 — Chặn quyền sai.** Sau converge, sửa mode file thử thành 0666. Chạy verify, quan sát FAIL; sau đó chạy converge để phục hồi 0644.

**Bài 4 — Idempotence.** Thêm timestamp vào template và dự đoán lần chạy thứ hai. Tại sao **changed_when: false** không phải cách sửa đúng?

**Bài 5 — Negative tests.** Viết trường hợp **app_config_port=70000** và xác định thế nào là test PASS khi role phải FAIL có chủ đích trước khi ghi file.

**Bài 6 — CI.** Viết workflow có checkout, Python setup, cài lockfile, yamllint/ansible-lint và molecule test. Chỉ ra ba cách có thể vô tình cấp secrets production cho job PR.

**Bài 7 — Khác biệt OS.** Role quản lý systemd nhưng scenario dùng python:3.12-slim. Hãy chọn VM hoặc image thích hợp và giải thích hạn chế của Docker container.

**Bài 8 — Mở rộng matrix.** Lập bảng kiểm thử role trên hai ansible-core versions và hai OS, ghi rõ dependency/image phải pin.

**Bài 9 — Tái hiện lỗi CI.** Local PASS nhưng CI FAIL ở create. Liệt kê cách kiểm tra Docker daemon, plugin version, image pull, network và giới hạn resource.

**Bài 10 — Kiểm tra secrets.** Một role tạo file chứa token. Thiết kế verify kiểm tra owner/mode/health mà không đưa plaintext token vào logs hoặc artifacts.

**Bài 11 — Bằng chứng.** Tạo manifest mô tả commit, scenario, image digest, toolchain và trạng thái từng cổng. Giải thích tại sao không tự điền **passed** khi chưa chạy test.

**Bài 12 — Gate production.** Một role đã PASS Molecule nhưng fail readiness trên staging. Nêu lý do không được triển khai canary production và các bước điều tra.

## 20. Checklist nghiệm thu

- [ ] Role có cấu trúc defaults/tasks/templates rõ ràng.
- [ ] Scenario dùng driver/plugin tương thích với Molecule đã pin.
- [ ] Môi trường test dùng dữ liệu giả, không cần secrets production.
- [ ] Converge tạo file và trạng thái đúng.
- [ ] Idempotence không có changed ngoài dự kiến.
- [ ] Verify kiểm tra nội dung, owner/group/mode và tiêu chí nghiệp vụ.
- [ ] Có ít nhất một negative test và một test phát hiện drift.
- [ ] Toolchain và image được pin, có thể tái hiện local/CI.
- [ ] CI chạy lint/syntax phù hợp cùng Molecule test.
- [ ] GitHub token chỉ có quyền cần thiết; không dùng production credential.
- [ ] Docker daemon/runner được cách ly cho code PR.
- [ ] Có cleanup/destroy instance thử, cơ chế xử lý container tồn đọng.
- [ ] Có branch protection và required status checks thực tế.
- [ ] Biết rõ những thành phần chưa được test trên OS/production thật.
- [ ] Staging và canary vẫn yêu cầu hậu kiểm độc lập trước rollout.

## 21. Ghi nhớ

- **Molecule cho phép kiểm thử role bằng vòng đời đầy đủ:** tạo instance, áp dụng role, kiểm tra idempotence, verify và dọn.
- **Lint, syntax, converge, idempotence và verify có ý nghĩa khác nhau**; không bỏ một cổng chỉ vì cổng khác đã PASS.
- **Scenario nhỏ, có thể tái hiện và không có secrets thật** phù hợp cho CI PR.
- **Verify phải đọc trạng thái thực**, không chỉ tin vào kết quả changed của module.
- **Pin dependencies và container image** để giảm khác biệt giữa local và CI.
- **Không tạo quyền privileged hoặc Docker socket mount không cần thiết** để sửa test.
- **CI phải có branch protection và ranh giới tin cậy riêng**; Molecule không thay phê duyệt triển khai.
- **Staging/canary vẫn cần thiết** với OS services, firewall, network hoặc tích hợp nghiệp vụ ngoài khả năng mô phỏng của container.

Khi được đưa vào CI đúng cách, Molecule giúp role Ansible có hợp đồng kiểm thử rõ ràng: **tạo đúng trạng thái, chạy lại không gây thay đổi thừa, phát hiện được sai lệch và không vượt ranh giới bảo mật**. Đó là nền tảng để triển khai cấu hình nhất quán trên nhiều máy mà không phụ thuộc vào việc thử thủ công trên production.
