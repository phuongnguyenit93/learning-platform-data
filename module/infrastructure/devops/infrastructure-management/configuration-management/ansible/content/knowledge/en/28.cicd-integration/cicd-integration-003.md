# Chuẩn bị dependency và inventory thử nghiệm tái lập được trong CI/CD

## 1. Mục tiêu: cùng mã, cùng môi trường chạy, cùng tập host thử nghiệm

Khi tích hợp Ansible vào CI/CD, một playbook chạy được trên máy của kỹ sư chưa đủ để chứng minh nó chạy được trên runner CI. Hai nơi có thể sử dụng phiên bản `ansible-core`, collection, Python, role và inventory khác nhau. Chỉ một sự khác biệt cũng có thể khiến cùng một tác vụ cho kết quả không giống nhau.

Hãy xét hai lần chạy cùng một commit:

- Trên máy lập trình viên, Ansible đã cài sẵn collection `ansible.posix` theo một phiên bản cũ và đọc inventory development từ thư mục cá nhân.
- Trên CI runner mới, `ansible-galaxy` tải collection mới nhất, còn lệnh không truyền `-i` vô tình dùng inventory mặc định khác.

Lỗi khi đó không nhất thiết nằm trong playbook. Nguyên nhân có thể là **môi trường thực thi chưa được kiểm soát** hoặc **tập máy đích không đúng**. Đối với tự động hóa cấu hình nhiều máy bằng Ansible, hai điều cần tái lập cùng nhau là:

1. **Dependency:** phiên bản Ansible engine, Python, các thư viện cần thiết, collections, roles và các công cụ kiểm thử.
2. **Inventory thử nghiệm:** tập host, nhóm, biến cấu hình, connection plugin và phạm vi secrets mà CI được phép sử dụng.

Sau bài học, bạn có thể tạo một môi trường CI Ansible tương đối độc lập, cài dependencies theo manifest rõ ràng, thiết kế inventory `ci` chỉ chạy trên controller, kiểm tra các điều kiện đầu vào và phân biệt bài kiểm thử tĩnh với bài kiểm thử tích hợp trên thiết bị thật.

> **Nguyên tắc:** Tái lập được nghĩa là có thể dựng lại *môi trường và dữ liệu đầu vào đã chọn* bằng quy trình đã kiểm soát. Nó không có nghĩa lần chạy trên các host thật luôn trả kết quả giống hệt nhau: trạng thái dịch vụ, mạng, thời gian và hệ điều hành vẫn có thể thay đổi.

## 2. Xác định những lớp dependency cần quản lý

Nói 'đã pin Ansible' thường mới là bước đầu. Ansible có nhiều lớp phụ thuộc:

| Lớp | Ví dụ | Cách quản lý | Hệ quả nếu bỏ qua |
|---|---|---|---|
| Runtime và Python | Python interpreter, `ansible-core` | Virtual environment, file pip có phiên bản cố định, image | Module hoặc cú pháp YAML/Jinja2 hoạt động khác nhau |
| Công cụ kiểm tra | `yamllint`, `ansible-lint` | File dependencies CI, cấu hình lint trong Git | CI pass/fail khác máy cá nhân |
| Collections | `ansible.posix`, `community.general`, `cisco.ios` | `requirements.yml` của Ansible Galaxy | FQCN không tìm thấy, thay đổi hành vi plugin/module |
| Roles ngoài repository | Role từ Galaxy hoặc Git | Galaxy requirements pin phiên bản/commit | Thay đổi tasks, handlers, defaults mà không sửa playbook |
| Python SDK | `boto3`, `pywinrm`, thư viện của plugin | Pip/Execution Environment; xem môi trường cần SDK | Module hoặc inventory plugin không chạy dù collection đã cài |
| Hệ thống | SSH client, `git`, gói OS, CA certificates | Base image/Execution Environment, manifest system deps | Khác biệt TLS, kết nối, API hệ thống |
| Inventory và secrets | Host, groups, vars, Vault ID, credential | Inventory CI tách biệt, quyền theo môi trường | Chạy nhầm máy, biến thiếu hoặc lộ dữ liệu |

Một collection là **mã Ansible và metadata**, không tự bảo đảm mọi thư viện Python mà module cần đã có. Ngoài ra, một số module yêu cầu thư viện ở **managed node**, trong khi lookup và inventory plugin có thể cần thư viện trên **controller**. Phải đọc phần `Requirements` của module cụ thể để đặt dependency đúng nơi.

Đối với hệ thống production, cần ghi lại cả **phiên bản được yêu cầu** và **phiên bản đã cài thực tế**. Ghim một dependency cấp cao chưa chắc ghim mọi dependency bắc cầu mà bộ giải gói đã chọn.

## 3. Mẫu repository có thể dựng lại từ một checkout sạch

Ta xây dựng một ví dụ kiểm thử tối thiểu, chạy an toàn trên controller Linux. Các file dưới đây là **mẫu để người học tạo trong một repository thử nghiệm**; ví dụ không yêu cầu máy production hoặc mật khẩu thật.

```text
ansible-demo/
├── ansible.cfg
├── requirements-ci.txt
├── collections/
│   └── requirements.yml
├── inventories/
│   ├── ci/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   ├── staging/
│   │   └── hosts.yml                 # inventory thật có quyền riêng
│   └── production/
│       └── hosts.yml                 # không cấp quyền cho job CI thử nghiệm
├── playbooks/
│   └── verify.yml
├── templates/
│   └── app.yml.j2
└── .gitignore
```

Mẫu này giữ những thứ sau trong Git: manifest dependency, cấu hình Ansible, inventory CI với dữ liệu giả, playbook kiểm tra và template dùng chung. **Không commit** virtual environment, collections đã tải vào thư mục cài đặt, output kiểm thử hoặc secrets đã giải mã.

Khi triển khai thật, có thể bổ sung `roles/`, `group_vars` cho các môi trường khác và kiểm thử tích hợp trên máy lab được ủy quyền. Ta tập trung trước vào việc dựng dependency và chạy inventory CI xác định.

## 4. Ghim Python và `ansible-core` bằng manifest của controller

Một file `requirements-ci.txt` có thể khai báo phiên bản công cụ cần cho job CI:

```text
# requirements-ci.txt — bộ phiên bản minh họa đã tồn tại trên PyPI
ansible-core==2.18.8
yamllint==1.35.1
ansible-lint==25.2.1
```

Các con số trên **chỉ minh họa cách pin**, không phải đề xuất dùng các bản cũ này trong production năm 2026. Với dự án thực, hãy chọn phiên bản còn được hỗ trợ, kiểm tra tính tương thích giữa Python, `ansible-core`, collection, linter và chính sách cập nhật bảo mật; sau đó commit các phiên bản đã kiểm thử.

Ví dụ khởi tạo virtual environment trên Linux/macOS bằng Python 3.11 trở lên (tương thích với `ansible-core` 2.18.8 trong ví dụ):

```bash
# Chạy tại gốc repository ansible-demo/
python3 -m venv .venv
. .venv/bin/activate

python -m pip install -r requirements-ci.txt

python --version
ansible --version
ansible-lint --version
yamllint --version
```

**Giới hạn của cách pin này:** chỉ các package được ghi trực tiếp là phiên bản cố định; thư viện phụ thuộc bắc cầu có thể được pip giải quyết khác vào lần cài khác. Nếu cần tái lập nghiêm ngặt, hãy sử dụng **lock file bao gồm dependency bắc cầu** được sinh/kiểm chứng bằng công cụ quản lý gói, có thể kèm checksum/hash của artifacts, hoặc dùng image bất biến đã được xây dựng và thử nghiệm.

Để so sánh kết quả giữa hai runner, lưu lại danh sách package sau khi cài bằng `python -m pip freeze` trong **artifact kiểm thử được kiểm soát**, hoặc thông tin SBOM của image. `pip freeze` phản ánh môi trường đã cài nhưng không tự thay thế quy trình quản lý lock hoặc bằng chứng nguồn gói đáng tin cậy.

Không nên dùng `pip install --upgrade ansible-core` tùy thời điểm trong job production: lần chạy sau có thể nhận bản khác. Việc nâng cấp nên diễn ra qua commit cập nhật manifest/lock, kiểm thử và review.

## 5. Khai báo collection bằng `requirements.yml`

Ansible Galaxy dùng manifest riêng với pip. Đặt tệp trong `collections/requirements.yml`:

```yaml
# collections/requirements.yml
---
collections:
  - name: ansible.posix
    version: '==2.1.0'
```

Ở đây `ansible.posix` là collection minh họa cách ghim phiên bản. Playbook thử nghiệm trong bài chỉ dùng `ansible.builtin.*`, nên **không bắt buộc phải tải collection này để chạy các task demo**; thao tác cài nhằm học cách quản lý dependency của project có module ngoài core. Khi đưa vào sản phẩm, chỉ giữ những collections thật sự được dùng và chọn phiên bản đã xác nhận tương thích với `ansible-core`.

Từ thư mục gốc repository, chạy:

```bash
# Cài collection vào root RIÊNG của dự án
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./collections

# Xem phiên bản thực sự đã cài ở root này
ansible-galaxy collection list -p ./collections

# Kiểm tra controller nhận biết module ở collection đã cài
ansible-doc -t module ansible.posix.sysctl
```

Tham số `-p ./collections` là **đường dẫn gốc**. Galaxy tự tạo `./collections/ansible_collections/<namespace>/<collection>`. Đừng trỏ đường dẫn đến thư mục chứa mã của một collection đơn lẻ. Các thư mục cài đặt được tạo lại từ manifest, không nên xem là source code của repository.

Một cấu hình `ansible.cfg` để controller tìm collection tại cùng root:

```ini
# ansible.cfg
[defaults]
collections_path = ./collections
roles_path = ./roles
retry_files_enabled = False
```

Giá trị tương đối của `collections_path` trong `ansible.cfg` được tính theo vị trí file cấu hình đang dùng. Nếu pipeline chạy từ thư mục khác hoặc bị biến `ANSIBLE_CONFIG` ghi đè, kết quả tìm collection có thể khác. Có thể ép rõ môi trường của job bằng:

```bash
export ANSIBLE_CONFIG="$PWD/ansible.cfg"
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"
ansible-config dump --only-changed
```

`ANSIBLE_COLLECTIONS_PATH` ghi đè thiết lập `collections_path` trong config, vì vậy dùng cùng root để tránh nhầm lẫn. Không tự động thêm `~/.ansible/collections` vào search path của CI nếu mục tiêu là phát hiện dependency thiếu thay vì âm thầm dùng bản cài chung.

### 5.1. Collections không phải là tất cả dependencies

Nếu dự án dùng role trên Galaxy, role có thể được quản lý bằng một manifest riêng:

```yaml
# roles/requirements.yml — ví dụ cú pháp; tạo khi dự án dùng role ngoài
---
roles:
  - name: organization.sample_role
    version: '1.0.0'
```

`organization.sample_role` là **tên minh họa**, cần thay bằng role có thật. Khi có role requirements, cài bằng `ansible-galaxy role install -r roles/requirements.yml -p ./roles`; role và collection có cú pháp manifest tương tự nhưng không nên giả định luôn có thể cài cả hai qua cùng một lệnh với mọi lựa chọn `-p`.

Nếu collection/role được lấy từ Git, ghim một **tag được kiểm thử hoặc commit SHA** thay vì một branch di chuyển. Kiểm soát cả nguồn cung cấp (Galaxy/Automation Hub/repository nội bộ) và metadata xác thực gói theo chính sách tổ chức.

### 5.2. Tránh sai lệch khi cài vào thư mục có sẵn

Thay đổi `version` trong manifest **không chứng minh** thư mục cài cũ đã thay phiên bản tương ứng. Tùy trạng thái hiện tại và tùy chọn `--upgrade`/`--force`, `ansible-galaxy` có thể giữ lại gói đã cài. CI nên bắt đầu từ môi trường làm việc mới, cài vào root riêng sạch và luôn chạy `ansible-galaxy collection list -p ./collections` để đối chiếu kết quả. Nếu sử dụng cache, cache phải được khóa theo manifest, phiên bản tool và nền tảng, tránh dùng chung cache giữa hai dependency set khác nhau.

## 6. Thiết kế inventory CI cô lập với staging/production

Mục tiêu của **inventory thử nghiệm** trong bài là kiểm tra playbook, biến và template bằng một host logic chạy trên chính controller, không cần SSH tới máy thật. Đây là loại test có tính quyết định cao và có thể chạy trong runner dùng một lần.

```yaml
# inventories/ci/hosts.yml
---
all:
  children:
    app:
      hosts:
        ci-app-01:
          ansible_connection: local
```

`ci-app-01` là **alias trong inventory**. `ansible_connection: local` yêu cầu task chạy trên controller; nó không cần bản ghi DNS `ci-app-01`, không cần SSH key và không đụng tới một host production nào. **Không ghi `ansible_host` trỏ tới địa chỉ thật** trong inventory CI này.

Các biến cho tất cả host của inventory CI:

```yaml
# inventories/ci/group_vars/all.yml
---
app_environment: ci
app_port: 18080
app_log_level: INFO
app_feature_flag: true
```

Những giá trị trên là **dữ liệu giả**, không chứa mật khẩu, URL nội bộ hoặc địa chỉ database thực. Nhóm `app` và các biến tên `app_*` mô phỏng giao diện của một playbook thật; khi chạy staging/production, chỉ thay inventory và nguồn biến được cấp phép tương ứng.

Đặc điểm của inventory CI có thể tái lập:

| Thành phần | Quy ước | Lý do |
|---|---|---|
| Host | Chỉ `ci-app-01` | Tập target nhỏ và xác định |
| Connection | `local` | Không cần network/SSH tới thiết bị bên ngoài |
| Group | `app` | Phản ánh nhóm mục tiêu mà playbook ứng dụng sử dụng |
| Biến | Giá trị giả, có kiểu dữ liệu rõ | Cho phép kiểm tra template và điều kiện mà không cần secrets |
| Quyền | Không dùng `become` | Không cần quyền root để kiểm tra cấu hình tại controller |
| Output | Thư mục tạm, không commit | Không làm bẩn source và có thể xóa cùng workspace CI |

**Cẩn thận:** `ansible_connection: local` là một lựa chọn có chủ đích chỉ dành cho inventory CI. Đừng sao chép nguyên nó vào inventory production: nếu làm vậy, task của playbook production sẽ chạy trên controller thay vì máy đích.

### 6.1. Vì sao không lấy inventory production rồi thêm `--check`?

`--check` dự đoán thay đổi trên hệ thống thật và **vẫn có thể mở kết nối** tới host đích; nhiều module không hỗ trợ check mode hoàn toàn. Job kiểm tra pull request không có lý do gì phải mang SSH key production hay quyền đọc secrets production. Hãy tách:

- **CI nhanh:** inventory giả/local, dữ liệu giả, cú pháp và kiểm tra kết quả render.
- **Integration test:** host/VM/container lab gần với môi trường thật, chỉ dùng credentials lab.
- **Pre-production:** inventory staging riêng, kiểm tra kết nối, role, hành vi và quá trình rollout.
- **Production:** job riêng có quyền, phê duyệt và cơ chế giám sát/rollback.

Một bài kiểm thử localhost không thay thế kiểm thử service, filesystem hay network thật trên managed node. Nó chỉ xác minh **phần logic được thiết kế để có thể kiểm tra độc lập**.

## 7. Viết template cấu hình Jinja2 dùng trong kiểm thử

Ví dụ ứng dụng giả định đọc YAML có các giá trị môi trường. Template chỉ sử dụng biến, không nhúng bí mật:

```jinja2
# templates/app.yml.j2
application:
  environment: {{ app_environment | to_json }}
  listen_port: {{ app_port | int }}
  log_level: {{ app_log_level | to_json }}
  feature_enabled: {{ (app_feature_flag | bool) | to_json }}
```

`to_json` giúp chuỗi được trích dẫn và escape đúng khi đầu ra là YAML vì chuỗi JSON hợp lệ trong YAML; với boolean, filter tạo `true`/`false` rõ ràng. `app_port | int` bảo đảm cổng được render dạng số, còn tính hợp lệ của cổng sẽ được kiểm tra riêng trong playbook.

Không đặt biến chứa mật khẩu vào template kiểm thử này. Trong môi trường thật, cấu hình có secret cần lấy từ Vault/secret manager, bật bảo vệ log khi render và giới hạn quyền truy cập tệp kết quả.

## 8. Playbook kiểm thử khép kín: xác minh inventory, render và đối chiếu kết quả

Ví dụ `playbooks/verify.yml` chỉ thực thi trên controller thông qua inventory CI. Nó kiểm tra tính xác định của tập host, render cấu hình vào thư mục `.ci-output/` và xác minh nội dung YAML đã tạo.

```yaml
# playbooks/verify.yml
---
- name: Kiểm tra dependency và cấu hình ứng dụng trong CI
  hosts: app
  gather_facts: false
  become: false

  vars:
    test_output_dir: "{{ playbook_dir }}/../.ci-output"

  pre_tasks:
    - name: Chỉ chấp nhận inventory CI và một host local đã định nghĩa
      ansible.builtin.assert:
        that:
          - inventory_hostname == 'ci-app-01'
          - ansible_connection == 'local'
          - groups['all'] | length == 1
          - app_environment == 'ci'
          - app_port | int >= 1024
          - app_port | int <= 65535
          - app_log_level is defined
          - app_feature_flag is defined
        fail_msg: 'Inventory CI hoặc đầu vào kiểm thử không đúng'

  tasks:
    - name: Tạo thư mục output chỉ tài khoản runner được truy cập
      ansible.builtin.file:
        path: "{{ test_output_dir }}"
        state: directory
        mode: '0700'

    - name: Sinh cấu hình ứng dụng thử nghiệm
      ansible.builtin.template:
        src: ../templates/app.yml.j2
        dest: "{{ test_output_dir }}/{{ inventory_hostname }}.yml"
        mode: '0600'

    - name: Đọc lại output không chứa bí mật
      ansible.builtin.slurp:
        src: "{{ test_output_dir }}/{{ inventory_hostname }}.yml"
      register: rendered_artifact

    - name: Đối chiếu YAML được sinh ra với dữ liệu CI mong đợi
      ansible.builtin.assert:
        that:
          - (rendered_artifact.content | b64decode | from_yaml).application.environment == 'ci'
          - (rendered_artifact.content | b64decode | from_yaml).application.listen_port == 18080
          - (rendered_artifact.content | b64decode | from_yaml).application.log_level == 'INFO'
          - (rendered_artifact.content | b64decode | from_yaml).application.feature_enabled == true
        success_msg: 'Render và kiểm tra schema cấu hình CI đạt yêu cầu'
```

Với dữ liệu đã khai báo, kết quả được render tương đương:

```yaml
application:
  environment: "ci"
  listen_port: 18080
  log_level: "INFO"
  feature_enabled: true
```

`from_yaml` phân tích cú pháp đầu ra rồi kiểm tra **giá trị và kiểu dữ liệu**, không chỉ so sánh chuỗi ký tự. Như vậy bài test có thể phát hiện việc template đổi `listen_port` thành chuỗi hoặc đổi sai giá trị môi trường. `slurp` chỉ đọc một tệp **không có secret**; không áp dụng kiểu đọc/đưa output tương tự cho file cấu hình chứa mật khẩu thật.

Mẫu này giả định Ansible controller và workspace có quyền ghi `.ci-output`. File output chỉ tồn tại trong workspace của job và nên được bỏ qua trong Git:

```gitignore
# .gitignore
.venv/
.ci-output/
.ansible/
collections/ansible_collections/
```

Đây là danh sách minh họa cho cấu trúc hiện tại. Đừng bỏ qua `collections/requirements.yml`, vì đó là manifest cần commit. Cũng không nên bỏ qua toàn bộ `inventories/ci`: đây là dữ liệu test phải được review.

## 9. Chạy thử từ một checkout sạch

Thứ tự kiểm tra được đề xuất cho job CI:

```bash
# Bước 1: tạo Python environment riêng trong workspace mới
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-ci.txt

# Bước 2: cố định nguồn Ansible config và collection root
export ANSIBLE_CONFIG="$PWD/ansible.cfg"
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"

# Bước 3: cài collection theo manifest
ansible-galaxy collection install \
  -r collections/requirements.yml -p ./collections

# Bước 4: xác minh phiên bản đã cài
ansible --version
ansible-galaxy collection list -p ./collections
ansible-config dump --only-changed

# Bước 5: xem tập host mà CI thực sự được phép kiểm tra
ansible-inventory -i inventories/ci/hosts.yml --graph
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --list-hosts

# Bước 6: syntax check và chạy bài kiểm thử local
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --syntax-check
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml
```

Trong phần `--graph`, bạn phải thấy nhóm `app` chứa **duy nhất alias `ci-app-01`**. Ở `--list-hosts`, playbook chỉ nhắm đến host này. Nếu host khác xuất hiện, dừng job để kiểm tra inventory và tham số đã truyền.

Các task tạo thư mục, render và đọc file là hành động trên **controller CI**, nên không cần credential SSH hay `become`. Phần biến `ansible_connection: local` và guard ở `pre_tasks` tạo thêm một lớp kiểm tra, nhưng **quyền CI và loại inventory vẫn phải được bảo vệ bằng cấu hình runner**, vì người có quyền sửa pipeline/playbook có thể bỏ guard.

### 9.1. Kiểm tra chạy lặp lại và idempotency

Sau khi lần chạy đầu đạt, chạy lại cùng lệnh mà không sửa input:

```bash
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml
```

Trong điều kiện filesystem và đầu vào không thay đổi, task `file` và `template` thường trả `ok` thay vì `changed` ở lần chạy thứ hai. Đây là bài kiểm tra idempotency **trong phạm vi render file trên controller**. Nó không chứng minh các role cài gói, cấu hình service hoặc network modules trên host thật đều idempotent.

Nếu đổi `app_log_level` từ `INFO` sang `DEBUG` trong inventory CI nhưng giữ assertion kỳ vọng `INFO`, bài kiểm thử phải thất bại. Nếu bạn chủ đích sửa yêu cầu thành `DEBUG`, cần cập nhật dữ liệu kiểm thử/assertion trong cùng commit và review thay đổi.

### 9.2. Phân biệt chạy bình thường với check mode

Lần chạy đầu của ví dụ **cần tạo thư mục rồi mới render file**. Với một workspace sạch, chạy ngay bằng `--check` có thể khiến Ansible chỉ dự đoán task tạo thư mục, sau đó task template không tìm thấy thư mục đích và thất bại. Đây là giới hạn thực tế khi check mode được dùng cho luồng có nhiều phụ thuộc trạng thái.

Vì vậy, job CI local trong bài chạy thật **trên workspace tạm**, nơi chỉ tạo output vô hại; có thể chạy thêm `--check --diff` sau khi đã có output nếu muốn quan sát dự đoán của module. Không đưa `--check` thành cách duy nhất để kiểm thử mọi workflow.

## 10. Thế nào là tái lập được? Các mức bảo đảm

| Cấp độ | Những gì đã kiểm soát | Điều có thể vẫn khác |
|---|---|---|
| A. Manifest có phiên bản | `ansible-core==...`, `collection ==...`, inventory CI trong Git | Dependency bắc cầu, OS/Python, dữ liệu từ dịch vụ ngoài |
| B. Lock và môi trường sạch | Toàn bộ Python graph được lock, Galaxy dependencies kiểm tra, clean workspace | Base image, kiến trúc CPU, hệ điều hành, nguồn artifact |
| C. Execution Environment bất biến | Runtime, collections, Python và system packages đóng trong image được kiểm thử, pin bằng digest | Inventory động, secrets, endpoint bên ngoài, trạng thái managed nodes |
| D. Test fixture xác định | Inventory/vars giả, host local hoặc lab được dựng/khởi tạo lại theo kịch bản | Chênh lệch kernel, network/timing, các yếu tố bên ngoài nếu test phụ thuộc vào chúng |

Đối với một bài kiểm thử syntax và template, cấp A hoặc B thường đủ hữu ích. Khi chạy integration test có network plugin, API cloud, thư viện hệ thống hoặc bộ role phức tạp, cấp C kết hợp fixture được kiểm soát giúp tái lập mạnh hơn.

**Cần phân biệt ba kết quả kiểm thử:**

- **Pass syntax:** Ansible đọc và phân tích nội dung theo các dependency đã nạp được.
- **Pass offline/local:** dữ liệu test và logic render/assert cho ra kết quả mong đợi trên controller.
- **Pass integration:** module thực sự tạo trạng thái mong đợi trên máy/thiết bị thử nghiệm có quyền truy cập và hệ điều hành tương thích.

Không được suy luận từ kết quả thứ nhất hoặc thứ hai rằng playbook triển khai production đã an toàn.

## 11. Inventory của các môi trường thật và cách ngăn nhầm phạm vi

Trong dự án, `inventories/staging/hosts.yml` và `inventories/production/hosts.yml` có thể cùng dùng nhóm `app`, nhưng phải khác **nguồn host, quyền và credentials**. Ví dụ cấu trúc:

```text
inventories/
├── ci/hosts.yml             # alias local, không chứa host thật
├── staging/hosts.yml        # máy thử nghiệm tích hợp, credential staging
└── production/hosts.yml     # máy production, credential được bảo vệ riêng
```

Nếu chạy:

```bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --limit app --check
```

thì **`--limit app` không chuyển môi trường sang CI**: nó chỉ lọc nhóm `app` của inventory đã chọn là production. Check mode vẫn có thể truy cập những host thật. Vì vậy, các bước lint hoặc test pull request không nên được cấp quyền sử dụng inventory production và phải truyền `-i inventories/ci/hosts.yml` rõ ràng.

Trong pipeline có tham số `TARGET_ENV`, hãy kiểm tra giá trị đó bằng danh sách cho phép rồi xây dựng đường dẫn inventory từ một tập giá trị được kiểm soát. Không dùng trực tiếp một chuỗi đường dẫn tùy ý do người tạo pull request nhập vào. Ví dụ ngắn:

```bash
case "${TARGET_ENV:?TARGET_ENV bắt buộc}" in
  ci)        INVENTORY='inventories/ci/hosts.yml' ;;
  staging)   INVENTORY='inventories/staging/hosts.yml' ;;
  production) INVENTORY='inventories/production/hosts.yml' ;;
  *) echo 'TARGET_ENV không hợp lệ' >&2; exit 2 ;;
esac

ansible-inventory -i "$INVENTORY" --graph
```

Đây chỉ là ví dụ ánh xạ môi trường. Trong CI thật, **job dùng staging/production phải có chính sách phê duyệt và credential riêng**; một dòng `case` trong shell không phải cơ chế phân quyền.

## 12. Tái lập inventory động và môi trường tích hợp

Môi trường dùng cloud inventory plugin (như AWS, Azure, vSphere) thay đổi liên tục khi VM được thêm hoặc xóa. Khi đó, cùng một tệp cấu hình inventory plugin không đồng nghĩa cùng danh sách host vào hai thời điểm khác nhau.

Một chiến lược test phù hợp:

1. **CI unit/offline:** dùng `inventories/ci/hosts.yml` tĩnh và dữ liệu giả như mục 6.
2. **Integration:** dựng VM/container/thiết bị lab theo một manifest đã version control; chờ trạng thái sẵn sàng rồi tạo inventory lab từ output thực tế của provisioning.
3. **Đối chiếu trước chạy:** dùng `ansible-inventory --graph`/`--list` và `ansible-playbook --list-hosts` để xác nhận nhóm/tập host; lưu snapshot đã biên tập an toàn nếu cần debug.
4. **Cleanup:** hủy resource tạm theo quy trình, thu hồi credential và xóa secret/output trong workspace theo chính sách CI.

Để kiểm tra dữ liệu từ inventory plugin mà không kích hoạt playbook, dùng:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts
```

Những lệnh này là **đọc inventory**, nhưng inventory plugin vẫn có thể gọi API của nhà cung cấp và nạp thông tin nhạy cảm. Không chạy chúng bằng credential production trên pipeline pull request không đáng tin cậy. `ansible-inventory --list` có thể in host variables chứa secrets; cần bảo vệ log và tránh xuất raw inventory công khai.

Để tăng độ tái lập với dynamic inventory, hãy đóng khung **thời điểm tạo fixture**, query/tag/account cho môi trường thử, cache lifecycle và cách tạo danh sách host. Tuy vậy, snapshot JSON từ dynamic inventory chỉ phù hợp khi dữ liệu đã được kiểm tra, làm sạch và bảo vệ; không commit snapshot có mật khẩu, token hoặc thông tin không được phép chia sẻ.

## 13. Execution Environment: đóng gói dependency để CI giống runner triển khai

Với pipeline phức tạp, có thể đóng gói `ansible-core`, collections, Python SDK và system dependencies vào **Ansible Execution Environment (EE)**. `ansible-builder` hỗ trợ tệp định nghĩa môi trường và sinh container image.

Ví dụ cấu trúc mô tả phụ thuộc (mẫu, không phải bộ phiên bản production được đề xuất):

```yaml
# execution-environment.yml — ví dụ để nghiên cứu Ansible Builder
---
version: 3
dependencies:
  ansible_core:
    package_pip: ansible-core==2.18.8
  ansible_runner:
    package_pip: ansible-runner
  galaxy: collections/requirements.yml
  python:
    - jmespath
```

Tệp này cho thấy EE có thể mô tả cả Ansible engine, Ansible Runner, Galaxy collections và Python libraries. Đây mới là **bản khai**, chưa tự đảm bảo tái lập hoàn toàn: bản Ansible Runner trong ví dụ chưa được ghim, `jmespath` chưa được ghim, base image và system packages cũng cần quản lý. Với production, hãy thay tất cả bằng bộ phiên bản được duyệt, xây dựng trên image nguồn đáng tin cậy và pin image được triển khai bằng **digest** đã kiểm thử.

Ví dụ workflow khái niệm:

```text
Commit dependency manifest
    ↓
Build Execution Environment image
    ↓
Kiểm tra ansible --version và collection list trong image
    ↓
Chạy inventory CI + playbook kiểm thử bằng image vừa xây
    ↓
Đánh dấu image digest được phê duyệt
    ↓
Dùng cùng digest cho job kiểm thử tích hợp/triển khai thích hợp
```

Nếu một job CI sử dụng image A nhưng production runner sử dụng image B, kết quả CI chỉ phản ánh A. Image digest mang đến định danh bất biến của image đã xây, nhưng vẫn cần pin và giám sát dependencies bên ngoài image như vault credentials, inventory và API endpoints.

## 14. Mô hình pipeline khuyến nghị

```mermaid
flowchart TD
  A[Checkout commit] --> B[Dựng controller hoặc EE đã ghim]
  B --> C[Cài collection và role theo manifest]
  C --> D[Đối chiếu versions và collection paths]
  D --> E[Đọc inventory CI chỉ chứa local host]
  E --> F[Lint và syntax check]
  F --> G[Chạy verify playbook trên localhost]
  G --> H{Kết quả assertion đạt?}
  H -->|Không| I[Fail job và sửa source hoặc fixture]
  H -->|Có| J[Cho phép integration test trên lab]
  J --> K[Review và stage deploy theo quyền môi trường]
```

Tại mỗi bước, nếu dependency không có hoặc inventory không đúng, **fail sớm** trước khi có tác vụ thay đổi host thật. Không nên bật auto-upgrade dependency trong chính job kiểm thử: nâng cấp nên được thực hiện có chủ đích, tạo commit riêng và có thể rollback phiên bản.

Một shell script ví dụ thực hiện **phần kiểm thử local** ở môi trường Linux (repository phải có các file đã minh họa):

```bash
#!/usr/bin/env bash
set -euo pipefail

# Job phải bắt đầu từ root của repository, trong workspace mới.
export ANSIBLE_CONFIG="$PWD/ansible.cfg"
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-ci.txt

ansible-galaxy collection install \
  -r collections/requirements.yml -p ./collections

ansible --version
ansible-galaxy collection list -p ./collections

# Kiểm tra YAML của những file đã chọn (nếu dự án có cấu hình yamllint).
yamllint inventories/ci/hosts.yml inventories/ci/group_vars/all.yml playbooks/verify.yml

ansible-inventory -i inventories/ci/hosts.yml --graph
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --list-hosts
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --syntax-check
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml
```

Đây là **mẫu CI độc lập nhà cung cấp**; nó không có quyền gửi thông báo hay triển khai production. Trước khi dùng trực tiếp, cần kiểm tra sự tương thích của các phiên bản mẫu, tạo đầy đủ file và chuẩn bị runner Linux phù hợp. Trên dự án có `.ansible-lint`, có thể bổ sung một bước `ansible-lint -c .ansible-lint` cho playbook/roles; nếu chưa thiết lập, đừng giả định `ansible-lint` quét và hiểu toàn bộ loại YAML bằng một lệnh đơn lẻ.

### Ghi nhận bằng chứng tái lập

Trong log hoặc artifact có quyền phù hợp, lưu các thông tin **không chứa secret**:

- Commit/revision đang kiểm thử và mã nhận diện image/digest (nếu dùng EE).
- Python/Ansible/linter versions, cấu hình path hiệu lực và danh sách collection versions sau khi cài.
- Inventory name, **số host và alias được phép** của môi trường test; không xuất hostvars chứa secrets.
- Kết quả syntax check, assert, idempotency hoặc các integration checks được chọn.

Nếu CI dùng cache virtual environment/collection, khóa cache theo nội dung manifest và phiên bản runtime. Cache là tối ưu tốc độ, không phải nguồn chân lý của dependency.

## 15. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Cùng commit nhưng CI chạy khác laptop | Phiên bản Ansible/collection/Python khác, config khác | Ghim dependencies, in versions và `ansible-config dump --only-changed` trong môi trường đã dựng sạch |
| `couldn't resolve module/action` | Collection chưa cài, sai root hoặc FQCN | Kiểm tra `ansible-galaxy collection list -p`, `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, `ansible-doc` |
| Có `requirements.yml` nhưng module vẫn dùng bản cũ | Thư mục cài tồn tại trước đó hoặc search path trỏ vào root dùng chung | Dựng workspace sạch, dùng root riêng và đối chiếu versions thực tế |
| `ansible-inventory` có host production trong CI | Dùng nhầm `-i`, ghép nhiều nguồn inventory, biến môi trường ghi đè | Chỉ truyền `inventories/ci/hosts.yml`, chạy `--graph`/`--list-hosts`, bỏ credential production khỏi job |
| `ansible_connection: local` nhưng task chạy không như mong muốn | Playbook ghi đè connection, dùng alias sai, hoặc inventory bị thay | Kiểm tra source, guard tại `pre_tasks`, xem output Ansible; dùng runner không có quyền host thật |
| Template báo undefined variable | Thiếu biến trong `group_vars/all.yml`, đường dẫn inventory sai | Kiểm tra cấu trúc `inventories/ci` và tên biến; không bù bằng biến production |
| Syntax check pass, chạy test thì fail | Lỗi chỉ xuất hiện khi evaluate biến hoặc làm việc với filesystem | Thêm assertion và kiểm tra output thực tế; syntax check chỉ là lớp đầu |
| Chạy `--check` ngay trên workspace mới bị lỗi | Thư mục output chưa được tạo thật | Với test local an toàn, chạy task tạo fixture thật trong workspace tạm; chỉ dùng check mode ở nơi phù hợp |
| Chạy lại playbook vẫn báo `changed` | Template chứa timestamp/random, input khác hoặc file mode thay đổi | Loại giá trị không xác định, kiểm tra `changed` theo từng task và version môi trường |
| Dynamic inventory CI có số host khác nhau mỗi lần | API cloud, tag, thời điểm hoặc cache thay đổi | Dựng fixture riêng, khóa nguồn query và kiểm tra snapshot/tập host trước chạy |
| Test được trên local nhưng production thất bại | Local không đại diện network, service account, OS hoặc thiết bị thật | Bổ sung integration test trên môi trường tương đồng với production trước khi triển khai |
| Dữ liệu bí mật lộ trong artifact | In `hostvars`, lưu kết quả render có secret, lạm dụng `--diff` | Dùng dữ liệu giả trong CI, Vault/secret manager cho môi trường thật, `no_log` và giới hạn quyền log |

## 16. Bài tập thực hành

### Bài 1 — Dựng lại toàn bộ test từ đầu

Tạo repository theo cây thư mục ở mục 3. Thêm `requirements-ci.txt`, `collections/requirements.yml`, `ansible.cfg`, inventory và `playbooks/verify.yml` theo bài. Dựng virtual environment mới, cài packages/collection, chạy `--graph`, `--list-hosts`, syntax check và playbook. Ghi lại những phiên bản đã cài và xác nhận **chỉ `ci-app-01`** được chọn.

### Bài 2 — Phát hiện sai lệch input

Thay `app_port: 18080` thành `19090` trong inventory CI nhưng chưa sửa assertion. Dự đoán kết quả kiểm thử. Chạy lại và giải thích vì sao assertion nên báo lỗi. Sau đó cập nhật cả expectation và tài liệu yêu cầu của cấu hình, kiểm tra lại để test đạt.

### Bài 3 — Kiểm tra idempotency

Chạy `playbooks/verify.yml` hai lần với cùng input và thư mục output còn nguyên. Ghi lại task nào báo `changed` ở lần thứ nhất và thứ hai. Nếu task `template` vẫn báo `changed`, hãy kiểm tra template, quyền file, nội dung và các biến chứa giá trị không xác định.

### Bài 4 — Phân tích rủi ro thiếu dependency

Giả sử playbook dùng `ansible.posix.sysctl`, nhưng CI chỉ cài `ansible-core` mà không chạy `ansible-galaxy collection install`. Hãy giải thích vì sao syntax check có thể thất bại. Đề xuất manifest cần bổ sung, đường dẫn collection phù hợp và lệnh kiểm tra phiên bản cài thực tế.

### Bài 5 — Thiết kế integration test thật

Thiết kế một job staging riêng cho role cấu hình ứng dụng Linux: dựng VM dùng một lần, tạo inventory staging chỉ chứa VM vừa tạo, cung cấp credential staging, chạy role, kiểm tra service, chạy lần hai để đánh giá idempotency và dọn môi trường sau test. Chỉ rõ những thành phần nào có thể dựng lại qua manifest và những thành phần nào vẫn phụ thuộc vào trạng thái của OS/network thực tế.

**Câu hỏi tự kiểm tra:** Nếu cùng playbook có `hosts: app`, tại sao lệnh `--limit app` chưa đủ để đảm bảo CI không tác động production?

**Đáp án:** `--limit` chỉ lọc host **trong inventory đã được chọn**. Nếu `-i` trỏ production thì `app` là nhóm app production. Muốn job CI an toàn, phải chọn inventory CI rõ ràng, bảo vệ pipeline và không cấp credential production cho job thử nghiệm.

## 17. Checklist trước khi coi CI Ansible có thể tái lập

- [ ] Đã chọn runtime Python/`ansible-core`/linter và quản lý phiên bản bằng manifest hoặc lock được review.
- [ ] Collections/roles được khai báo, ghim phiên bản hoặc commit, kiểm tra tương thích và cài vào root riêng của project.
- [ ] `ANSIBLE_CONFIG`, `collections_path` và đường dẫn Galaxy thực tế đã được kiểm tra nhất quán.
- [ ] Job tạo workspace/virtual environment sạch hoặc dùng EE có image digest được kiểm thử.
- [ ] CI dùng inventory riêng với host local hoặc lab giả lập; không trộn với staging/production.
- [ ] Inventory test chứa dữ liệu giả có thể công khai trong nội bộ, không có thông tin xác thực production.
- [ ] `ansible-inventory --graph` và `ansible-playbook --list-hosts` hiển thị đúng tập host trước khi test.
- [ ] Có syntax check và một bài kiểm thử chạy thật, khẳng định giá trị biến và cấu hình render.
- [ ] Đã nhận biết ranh giới giữa test local, integration test và triển khai production.
- [ ] Secrets, output, credential và cache được quản lý bằng quyền phù hợp; không đưa bản mã giải mã vào log/artifact.
- [ ] Có quy trình nâng cấp dependency qua commit, kiểm thử và rollback thay vì tự động lấy bản mới nhất.

## Tài liệu tham khảo chính thức

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): cấu trúc `ansible_collections`, `-p`, requirements, phiên bản và source.
- [Ansible — Inventory guide](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): nhóm, host, `group_vars`, nhiều nguồn inventory và precedence.
- [Ansible — `ansible-inventory`](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): đọc/kiểm tra inventory, `--graph`, `--list` và cảnh báo về dữ liệu hiển thị.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): cách tổ chức inventory động và nguồn dữ liệu theo plugin.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `collections_path` và độ ưu tiên của cấu hình.
- [Ansible — Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): khả năng và giới hạn của mô phỏng thay đổi.
- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/stable/definition/): cách khai báo `ansible_core`, collections, Python và dependencies hệ thống trong EE.
- [Ansible — Template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): Jinja2 template, `mode`, check mode và idempotency.
