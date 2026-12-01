# Đóng gói execution environment và chạy cùng nội dung trên nền tảng điều khiển

> **Chương:** Thực hành  
> **Module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — tự động hóa cấu hình hạ tầng bằng inventory, kết nối, playbook, module và biến Jinja2; tổ chức roles, collections, sử dụng Vault bảo vệ bí mật, kiểm tra trước thay đổi và vận hành nhiều máy nhất quán.

## 1. Đề bài thực hành: cùng Git, cùng EE, hai nơi chạy

Một đội Platform muốn chuyển từ chạy `ansible-playbook` thủ công trên laptop sang vận hành tập trung bằng **AWX/Automation Controller**. Trước khi cấp quyền chỉnh sửa nhiều máy, nhóm cần chứng minh rằng:

1. Một **playbook và role trong Git** chạy được bằng Ansible trên laptop **thông qua container execution environment (EE)**, không phụ thuộc thư viện Python cài sẵn trên laptop.
2. Chính **repository đó**, trên cùng một **Git revision**, có thể được nạp làm Project trong AWX/Controller.
3. AWX/Controller chọn **cùng image EE** đã kiểm thử, cùng bộ dữ liệu đầu vào và chạy cùng playbook.
4. Kết quả xác minh nghiệp vụ giống nhau; task chỉ đọc không báo thay đổi ngoài dự kiến.
5. Người vận hành có thể chứng minh bằng Job Details rằng playbook, EE và input nào thực sự được dùng, thay vì chỉ nhìn trạng thái **Successful**.

Bài này sử dụng **lab an toàn với một host `localhost`**. Khi dùng `connection: local` trong EE, `localhost` chỉ **container đang chạy Ansible**, không phải hệ điều hành laptop hay AWX server. Ta chủ động kiểm tra dữ liệu tĩnh và plugin của collection để kết quả không phụ thuộc filesystem hoặc OS của host vật lý.

Sau đó có **nhánh mở rộng tùy chọn** để chạy một playbook khác trên Linux managed node bằng cùng EE, minh họa sự khác biệt giữa bài kiểm tra bên trong controller và kiểm tra máy đích thật.

### Thành phẩm cần có

| Thành phẩm | Kiểm chứng được |
|---|---|
| Repository Git `ansible-ee-lab` | Playbook, role, inventory và EE definition được quản lý theo commit |
| `execution-environment.yml` (Builder v3) | Phiên bản `ansible-core`, runner, collection, Python library và nền OS có nguồn gốc |
| EE image `localhost/ansible-ee-lab:v1` | Image có thể chạy playbook trong container |
| Image trên registry được phê duyệt | AWX execution node có thể pull image theo digest |
| Project, Inventory, EE và Job Template trong AWX | Một Job gọi `verify.yml` từ Project bằng EE đó |
| Hai bản ghi kiểm chứng local/AWX | Có mã kết quả `CONTRACT_OK`, `changed=0` và revision/digest được đối chiếu |
| Checklist quyền truy cập và rollback | Secret không nằm trong image hoặc repository; rõ người sở hữu và quy trình khi có lỗi |

**Phạm vi an toàn:** phần chính không gọi API cloud, không sửa production host và không cần Machine Credential. Đừng chạy trực tiếp trên production chỉ để học. Bài mở rộng remote chỉ thực hiện với máy Linux lab được phép truy cập.

## 2. Chuẩn bị: công cụ, quyền và cách xác định “cùng nội dung”

### 2.1. Điều kiện môi trường

**Máy phát triển/build EE** cần:

- Linux có Podman hoặc Docker được phép dùng. Ví dụ sử dụng **Podman**.
- Python cùng `ansible-builder` 3.x và `ansible-navigator` phù hợp. Phiên bản cụ thể cần được nhóm chọn và kiểm thử.
- Kết nối tới nguồn image nền, Python package index và Ansible Galaxy/Automation Hub được phép.
- Git và quyền push repository tới một Git server AWX có thể truy cập.
- Registry container mà cả máy build và execution node AWX đều đọc được, và quyền push cho người phát hành.
- Quyền tạo Project, Inventory, Execution Environment và Job Template ở một tổ chức hoặc workspace **lab** trong AWX/Automation Controller.

**AWX/Controller** cần đã hoạt động, có execution node đủ capacity, có quyền pull image và có đường truy cập tới Git/registry. Bài **không hướng dẫn cài AWX, mở firewall hay cấp quyền Administrator production**. Nếu chưa có registry, có thể hoàn thành phần build/local và mô tả bước AWX dưới dạng checklist; không dùng tag `localhost/...` làm image mà AWX ở máy khác có thể tự pull.

Kiểm tra các công cụ có sẵn trên máy phát triển:

~~~bash
podman --version
ansible-builder --version
ansible-navigator --version
git --version
~~~

Các lệnh chỉ hiển thị version. Hãy ghi version vào biên bản lab; không kết luận EE đã đúng chỉ vì công cụ trên laptop có mặt.

### 2.2. Ba điều kiện bắt buộc để so sánh công bằng

Kết quả ở local và controller chỉ đáng so sánh nếu đã cố định:

| Thành phần | Local | AWX/Controller | Cách xác minh |
|---|---|---|---|
| **Mã Ansible** | `verify.yml` và role từ commit `C` | Project đang dùng đúng commit `C` | Git revision trong Job Details/Project |
| **EE image** | Image đã build và kiểm tra | Registry image cùng digest `D` | Image digest, không chỉ tag |
| **Đầu vào** | `inventory/lab.yml` có group `ee_lab` và host `localhost`; giá trị cố định trong play | Inventory AWX có group/host tương đương; play vars y hệt | Rà soát Inventory, Extra Vars, Limit và source vars |

**Không cần toàn bộ log giống từng byte.** AWX có Job ID, thời gian, callback, paths và các trường event khác với CLI. Điều cần trùng là **kết quả kiểm chứng nghiệp vụ** (chuỗi `CONTRACT_OK` và các assertion), không có thay đổi ngoài dự kiến, cùng mã và cùng image.

### 2.3. Sơ đồ luồng làm bài

~~~mermaid
flowchart TD
    A["Git: verify.yml + role + EE definition"] --> B["ansible-builder build"]
    B --> C["Local image: EE"]
    C --> D["ansible-navigator run cùng verify.yml"]
    C --> E["Push image lên registry"]
    E --> F["AWX đăng ký EE image theo digest"]
    A --> G["AWX Project Sync đúng commit"]
    G --> H["Job Template: Project + Inventory + EE"]
    F --> H
    H --> I["Launch trên inventory localhost trong EE"]
    D --> J["Đối chiếu CONTRACT_OK / changed=0"]
    I --> J
    J --> K["Ghi bằng chứng, tùy chọn mở rộng SSH lab"]
~~~

## 3. Tạo một repository Ansible tự chứa

Ta sử dụng cấu trúc:

~~~text
ansible-ee-lab/
├── execution-environment.yml
├── collections/
│   └── requirements.yml
├── inventory/
│   └── lab.yml
├── roles/
│   └── contract_check/
│       └── tasks/
│           └── main.yml
├── verify.yml
└── verify-remote.yml        # Chỉ ở bài mở rộng tùy chọn
~~~

Không cần tệp `ansible.cfg` riêng cho phần chính. Playbook ở **gốc repository** để Ansible tìm thấy role ở thư mục `roles/` theo cơ chế mặc định khi chạy từ project root.

**Không nhúng tài khoản/mật khẩu vào các tệp trên.** Ví dụ chỉ dùng dữ liệu thử được phép công bố.

### 3.1. Inventory local: một host chạy bên trong EE

~~~yaml
# inventory/lab.yml
---
all:
  children:
    ee_lab:
      hosts:
        localhost:
          ansible_connection: local
~~~

Nhóm `ee_lab` và host `localhost` là hợp đồng của bài kiểm chứng. Trong AWX, ta sẽ tạo một Inventory có **cùng cấu trúc logic**; tệp YAML trong Git không tự động xuất hiện thành Inventory object của AWX.

Với `ansible_connection: local`, Ansible không mở SSH ra một máy Linux khác. Khi chạy qua Navigator/AWX, module localhost thực thi **trong EE container**; đây là điều có chủ đích để kiểm tra đúng toolchain.

### 3.2. Một “hợp đồng” dữ liệu không phụ thuộc môi trường

Playbook `verify.yml` có dữ liệu bất biến cho cả local và AWX:

~~~yaml
# verify.yml
---
- name: Xác minh cùng nội dung Ansible trong EE
  hosts: ee_lab
  connection: local
  gather_facts: false

  vars:
    lab_contract:
      application: demo-service
      environment: lab
      release: v1
      services:
        - name: api
          enabled: true
        - name: worker
          enabled: true

  roles:
    - role: contract_check
~~~

**Lý do chọn `gather_facts: false`:** facts của container local và container AWX không nhất thiết trùng OS hostname, IP hay mount path. Ta muốn phép kiểm tra dựa trên *code + dependency + input* ổn định, không dựa vào thông số môi trường ngoài chủ đích.

**Không truyền Extra Vars tùy ý** khi so sánh hai Job; vì Extra Vars có độ ưu tiên cao, chúng có thể thay kết quả mặc dù source và EE không đổi. Bài này dùng giá trị cố định trong playbook để đơn giản hóa bằng chứng.

### 3.3. Role dùng collection và Python dependency thật

Để EE không chỉ là container chứa `ansible-core`, role sử dụng **filter từ collection `community.general`**, phụ thuộc **Python package `jmespath`** trên controller/EE. Điều này tạo một phép thử có ý nghĩa: nếu thiếu collection hoặc Python dependency, Job không thể chạy đúng.

~~~yaml
# roles/contract_check/tasks/main.yml
---
- name: Chọn danh sách service bằng community.general.json_query
  ansible.builtin.set_fact:
    selected_services: >-
      {{ lab_contract
         | community.general.json_query('services[].name')
         | sort }}

- name: Khẳng định dữ liệu và kiểu đúng
  ansible.builtin.assert:
    that:
      - lab_contract.application == 'demo-service'
      - lab_contract.environment == 'lab'
      - lab_contract.release == 'v1'
      - selected_services is sequence
      - selected_services is not string
      - selected_services == ['api', 'worker']
    fail_msg: "CONTRACT_FAIL: dữ liệu hoặc dependency sai."
    success_msg: "CONTRACT_OK: lab|v1|api,worker"

- name: Xuất marker không nhạy cảm để so sánh kết quả
  ansible.builtin.debug:
    msg: "CONTRACT_OK: lab|v1|api,worker"
~~~

Phân tích:

- `ansible.builtin.set_fact` thiết lập biến trong phạm vi Job; **không ghi file lên managed node** và thông thường không báo `changed`.
- `community.general.json_query` là filter plugin chạy khi Jinja2 được xử lý ở **controller/EE**. Nó lấy danh sách tên service bằng JMESPath.
- `| sort` làm thứ tự chuỗi ổn định nếu input có thứ tự khác, nhằm tạo so sánh dễ kiểm chứng.
- `assert` kiểm tra cả giá trị, cấu trúc list và điều kiện logic.
- `debug` chỉ in marker giả định không nhạy cảm, không in nguyên `hostvars` hay secret.
- Không có timestamp ngẫu nhiên, UUID, hostname container hoặc dữ liệu cloud thay đổi theo thời gian.

Nếu bỏ `community.general` khỏi EE, Ansible có thể báo không tìm thấy filter. Nếu bỏ `jmespath` khỏi EE, filter có thể lỗi import. Cả hai đều cho thấy **vai trò riêng của collection và dependency Python**.

### 3.4. Lần chạy lại có ý nghĩa gì?

Role chỉ đánh giá input và lưu fact tạm thời cho Job. Khi chạy lần thứ hai với cùng input, không có thay đổi hạ tầng thực tế; `changed=0` là kết quả mong đợi.

Tuy nhiên, **`changed=0` chưa chứng minh dữ liệu đúng** nếu role không chạy hoặc bị skip. Đó là lý do ta có `assert` và marker `CONTRACT_OK`.

Bài này là **smoke/regression check cho EE và orchestration**, không thay thế Molecule idempotence của một role quản lý file/package/service trên managed node.

## 4. Định nghĩa Execution Environment bằng Ansible Builder v3

### 4.1. Khai báo collection cần cài

~~~yaml
# collections/requirements.yml
---
collections:
  - name: community.general
    version: "13.4.0"
~~~

`community.general` **không nằm trong `ansible-core`**; phải khai báo rõ nếu EE không chứa sẵn. `json_query` yêu cầu `jmespath` ở Python environment nơi filter chạy.

Phiên bản `13.4.0` được chọn làm **mốc lab cụ thể**, không phải tuyên bố đây là phiên bản mới nhất hoặc bản tổ chức nên sử dụng production. Khi nâng phiên bản, kiểm tra compatibility với Ansible core và lưu lại bằng chứng test.

### 4.2. Khai báo Python, core, runner, base và OS package

~~~yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: registry.fedoraproject.org/fedora:43

dependencies:
  python_interpreter:
    package_system: python3

  ansible_core:
    package_pip: "ansible-core==2.20.11"

  ansible_runner:
    package_pip: "ansible-runner==2.4.3"

  galaxy: collections/requirements.yml

  python:
    - "jmespath==1.0.1"

  system:
    - openssh-clients
~~~

Đây là cấu hình theo **schema 3** của Ansible Builder 3.x. Mục tiêu của từng thành phần:

| Thành phần | Trách nhiệm | Cách chứng minh |
|---|---|---|
| `images.base_image` | OS và package manager của EE | `podman image inspect`, kiểm tra image provenance |
| `python_interpreter` | Python chạy module/plugin phía controller | `ansible --version` trong container |
| `ansible_core` | Engine chạy playbook, modules, Jinja2 | Version trong output Job |
| `ansible_runner` | Giao diện chạy Ansible dùng bởi nhiều công cụ orchestration | Package version trong EE |
| `galaxy` | Cài `community.general` từ requirements | `ansible-galaxy collection list` trong EE |
| `python` | Cài `jmespath` để filter `json_query` hoạt động | Import Python hoặc role assertion |
| `system` | SSH client phục vụ bài mở rộng remote | Kiểm tra `ssh` bên trong EE |

**Giải thích lựa chọn phiên bản:** Fedora 43 có Python thế hệ phù hợp với `ansible-core 2.20`; version core, runner và collection nêu trên đã tồn tại trước thời điểm viết. Tất cả là **đầu vào lab được cố định để minh họa**, vẫn cần xác nhận image còn được hỗ trợ và có bản vá khi sử dụng thực tế. Base image hiện dùng **tag có thể thay đổi**, nên build mới cùng YAML chưa chắc cho cùng digest.

**Quy tắc với production:** thay base bằng image RPM-based đã phê duyệt và nên tham chiếu digest được kiểm tra. Nếu tổ chức có EE image nền bảo trì riêng, có thể dùng image đó nhưng phải xác minh Python, Ansible, các packages và chính sách registry.

Ansible Builder v3 hiện dựa vào base image có `dnf`/`microdnf`; đừng thay thẳng bằng Ubuntu/Alpine và nghĩ cùng definition sẽ tự build. Muốn dùng base khác cần thiết kế lại dựa trên yêu cầu Builder/runtime thực tế.

### 4.3. Vì sao không chỉ chạy `pip install ansible` trên laptop?

Cài Ansible trên laptop không cố định:

- Interpreter và dependency của Linux controller.
- Các Python packages ngoài Ansible như `jmespath`.
- Collection cụ thể mà role yêu cầu.
- Công cụ SSH/WinRM hoặc system libraries.
- Khả năng AWX execution node tìm đúng bộ môi trường.
- Metadata image có thể phân phối và tham chiếu bằng digest.

Execution environment đưa phần lớn dependency **controller-side** vào artifact được phát hành. Nó không chứa Inventory production, Machine Credential hay bí mật Vault theo mặc định; các đầu vào này phải được cung cấp ở runtime khi cần.

## 5. Build image và kiểm tra nội dung trước khi chạy playbook

### 5.1. Xem build context

Từ **thư mục gốc `ansible-ee-lab/`**:

~~~bash
ansible-builder create \
  --file execution-environment.yml
~~~

Builder tạo build context (thường ở `context/`) cùng Containerfile/Dockerfile. Đây là **tệp sinh từ definition**, không nên sửa thủ công rồi bỏ quên definition; lần build sau có thể ghi đè.

Kiểm tra các lệnh cài `ansible-core`, `ansible-runner`, `community.general` và `jmespath` có mặt trong build context hay không. Không đưa password/token vào command line hoặc build layers để giải quyết lỗi tải dependency.

### 5.2. Build bằng Podman

~~~bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/ansible-ee-lab:v1 \
  --container-runtime podman
~~~

Sau build:

~~~bash
podman images
podman image inspect localhost/ansible-ee-lab:v1
~~~

Tag `v1` chỉ là nhãn thuận tiện để thao tác local; nó có thể được gắn lại vào image khác. Nếu build lỗi, hãy đọc nguyên nhân ở **base registry, Python package, Galaxy collection hay OS package** và sửa definition. Không giải quyết bằng cách cài tạm library thủ công vào container đang chạy rồi cho rằng image đã đổi.

**Điều kiện của lab:** máy build cần truy cập Internet hoặc các mirror được phê duyệt. Build thực tế có thể thất bại vì proxy, TLS CA, package index bị chặn hoặc image nền không tồn tại; điều đó chưa chứng minh YAML của role sai.

### 5.3. Smoke test công cụ bên trong EE

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-lab:v1 \
  -c 'ansible --version && ansible-galaxy collection list'
~~~

Kiểm tra Python package theo chính interpreter trong image:

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-lab:v1 \
  -c 'python3 -c "import jmespath; print(jmespath.__version__)"'
~~~

Các lệnh này giúp chứng minh image có các phụ thuộc chính, nhưng **chưa** kiểm tra rằng role chạy được. Bước `ansible-navigator run` sẽ thực thi role thật trong EE.

Nếu image dùng user không thể chạy shell, hoặc đường dẫn `python3` không đúng, điều chỉnh cách kiểm tra theo image đã xây và policy container. Đừng bật privileged container vô điều kiện để smoke test.

## 6. Chạy cùng playbook trong EE bằng Ansible Navigator

### 6.1. Lần chạy đầu

Chạy từ project root với inventory trong Git:

~~~bash
ansible-navigator run verify.yml \
  -i inventory/lab.yml \
  --execution-environment true \
  --execution-environment-image localhost/ansible-ee-lab:v1 \
  --mode stdout \
  --pull-policy missing
~~~

Các lựa chọn:

- `run verify.yml` gọi playbook đã được quản lý trong Git.
- `-i inventory/lab.yml` chọn một host `localhost` trong group `ee_lab`.
- `--execution-environment true` bật chạy bằng container image.
- `--execution-environment-image ...` chọn image vừa build.
- `--mode stdout` in kết quả theo kiểu CLI, tiện kiểm tra trong CI.
- `--pull-policy missing` ưu tiên dùng image local nếu đã có; khi kiểm tra artifact từ registry nên dùng digest có thể xác minh.

**Không được thay lệnh trên bằng `ansible-playbook verify.yml` chạy trực tiếp trên host** rồi kết luận EE hoạt động. Cần chắc chắn lệnh thực thi trong image.

### 6.2. Dấu hiệu thành công

Đầu ra kỳ vọng **minh họa**:

~~~text
TASK [contract_check : Chọn danh sách service ...] *************
ok: [localhost]

TASK [contract_check : Khẳng định dữ liệu và kiểu đúng] ******
ok: [localhost] => {
  "msg": "CONTRACT_OK: lab|v1|api,worker"
}

TASK [contract_check : Xuất marker ...] **********************
ok: [localhost] => {
  "msg": "CONTRACT_OK: lab|v1|api,worker"
}

PLAY RECAP ****************************************************
localhost : ok=3 changed=0 unreachable=0 failed=0
~~~

Số `ok` và formatting phụ thuộc callback, version và cấu hình môi trường. **Không cần so sánh đúng từng ký tự của banner hoặc dấu sao.** Điều cần:

- Hai `assert`/marker đạt giá trị mong đợi.
- `failed=0`, `unreachable=0`.
- `changed=0` vì không có task thay đổi trạng thái hệ thống.
- Filter `community.general.json_query` được gọi thành công trong EE.

### 6.3. Lần chạy thứ hai

Chạy lại **cùng lệnh**. Nếu không sửa repository, image hoặc input thì marker phải giống lần đầu và `changed=0`. Vì đây là bài toán đọc/kiểm chứng, việc giữ `changed=0` không chứng minh idempotence của role cấu hình production; đó là **một kiểm tra thuộc tính của lab**.

### 6.4. Kiểm tra âm tính về dependency

Có thể tạo **một image lab khác tên** từ definition đã xóa `jmespath` hoặc collection `community.general`, rồi thử chạy role; việc không chạy được giúp chứng minh dependency thật sự cần thiết.

**Không làm trên image đã phát hành**; không thay tag `v1` để tránh Job từ registry sử dụng nhầm. Không chạy các bước này khi chỉ có một registry/image dành cho production. Sau bài thử, phục hồi definition và kiểm chứng lại image chuẩn.

## 7. Đưa code lên Git và phát hành EE qua registry

### 7.1. Git revision là một phần của hợp đồng

Với thư mục project đã review và repository từ xa được cấp quyền:

~~~bash
git status
git add execution-environment.yml collections/requirements.yml \
  inventory/lab.yml roles/contract_check/tasks/main.yml verify.yml
git commit -m "Add reproducible Ansible EE lab"
git rev-parse HEAD
~~~

Lệnh `git commit` chỉ thực hiện sau khi người học đã tạo repository Git hợp lệ và review các file được thêm. Đừng dùng `git add .` nếu workspace còn credential, file log hoặc nội dung ngoài phạm vi. Bài mở rộng `verify-remote.yml` chỉ được thêm khi đã review.

Để Project của AWX truy cập được, push theo quy trình Git server của tổ chức:

~~~bash
# Ví dụ: remote origin đã được cấu hình sẵn.
git push origin HEAD
~~~

**Ghi lại commit SHA thực tế** để kiểm tra với AWX Project/Job. Nếu dùng branch thay đổi liên tục, mỗi lần Sync có thể lấy commit khác; cần tag/commit được bảo vệ hoặc quy trình release rõ.

### 7.2. Push image

Một registry minh họa:

~~~text
registry.example.net/automation/ansible-ee-lab:v1
~~~

Tên trên là **placeholder**, không phải registry đang tồn tại. Khi đã có registry thật, quyền push/pull và xác thực TLS phù hợp:

~~~bash
# Thay bằng tên registry/repository thật của tổ chức trước khi chạy.
podman tag \
  localhost/ansible-ee-lab:v1 \
  registry.example.net/automation/ansible-ee-lab:v1

# Đăng nhập bằng phương thức cấp credential được phê duyệt.
podman login registry.example.net

podman push registry.example.net/automation/ansible-ee-lab:v1
~~~

`podman login` có thể lưu credential trong auth storage của user: kiểm tra vị trí, quyền và vòng đời token. Không đưa password vào script/Git hoặc shell history; với CI dùng cơ chế secret store của runner.

Sau push, lấy **digest SHA-256 thực tế** từ registry/provider UI hoặc công cụ inspect registry đáng tin cậy. Ghi cả:

~~~text
Source Git commit:        <COMMIT_SHA_REVIEWED>
EE tag:                   registry.example.net/automation/ansible-ee-lab:v1
EE immutable reference:   registry.example.net/automation/ansible-ee-lab@sha256:<REAL_DIGEST>
Build definition commit:  <COMMIT_SHA_REVIEWED>
~~~

**`<REAL_DIGEST>` không phải giá trị dùng được**; phải thay bằng digest thật. Tag có thể bị ghi đè hoặc pull policy làm execution node dùng cache cũ; reference theo digest giúp chỉ đúng artifact đã kiểm thử.

### 7.3. Không nhầm các loại hash

| Hash/định danh | Nó xác định điều gì? | Điều nó không chứng minh |
|---|---|---|
| **Git commit SHA** | Nội dung repository ở commit được chọn | Không xác định chính xác toolchain của EE |
| **EE image digest** | Nội dung image đã phát hành ở registry/platform | Không xác định Inventory/credentials của Job |
| **Image tag** | Một nhãn tiện cho con người | Không bất biến nếu registry cho ghi đè |
| **Job ID** | Một lần chạy cụ thể trong controller | Không chứng minh hai Job dùng cùng commit/image |
| **Playbook marker `CONTRACT_OK`** | Điều kiện trong role đã pass | Không tự chứng minh quyền và trạng thái máy production |

Một báo cáo tái lập cần **ít nhất Git revision + EE digest + input + kết quả Job**.

## 8. Tạo tài nguyên trong AWX/Automation Controller

Các menu UI có thể khác theo phiên bản AWX/Automation Controller. Các đối tượng và quan hệ quan trọng vẫn gồm **Organization, Project, Inventory, Credentials, Execution Environment, Job Template và Job**.

### 8.1. Luồng điều phối

~~~mermaid
flowchart LR
    G["Git repository @ commit"] --> P["Project: ansible-ee-lab"]
    R["Registry EE @ digest"] --> EE["Execution Environment"]
    I["Inventory EE Lab: ee_lab / localhost"] --> JT["Job Template: Verify EE Lab"]
    P --> JT
    EE --> JT
    JT --> J["Job cụ thể"]
    J --> C["CONTRACT_OK / changed=0 / Job Events"]
~~~

Phần chính **không cần SSH Machine Credential**, vì playbook chạy local trong EE; nếu UI có trường Credentials, để trống cho Job Template này. **SCM Credential** chỉ cần nếu repository Git private; **Registry Credential** chỉ cần nếu image private. Chúng là các đối tượng và phạm vi quyền khác nhau.

### 8.2. Đăng ký Execution Environment

Trong phần **Execution Environments**, tạo:

| Trường | Giá trị minh họa |
|---|---|
| Name | `ansible-ee-lab-v1` |
| Image | Registry image theo **digest đã xác minh** |
| Organization | Organization lab của nhóm, nếu áp dụng |
| Pull policy | Theo chính sách registry/cache của tổ chức |
| Registry credential | Chỉ khi registry private |

Nếu image pull lỗi ở execution node, Job có thể fail **trước khi playbook bắt đầu**. Kiểm tra registry DNS, CA trust, proxy, auth, architecture và capacity, không sửa role `contract_check` khi lỗi thực sự ở registry.

**Chỉ dùng artifact được kiểm thử.** Đừng nhập `localhost/ansible-ee-lab:v1` trong AWX chạy ở máy khác: đó là image local của developer, không tự xuất hiện trên execution node.

### 8.3. Tạo Project và Sync repository

Trong **Projects**, tạo:

~~~text
Name:           ansible-ee-lab
Organization:   <organization lab>
SCM Type:       Git
SCM URL:        <Git URL được AWX truy cập>
SCM Branch/Tag: <release/ref được quản lý>
SCM Credential: <chỉ khi Git private>
~~~

Save và **Sync** Project. Đọc trạng thái Project Update; kiểm tra `verify.yml` nằm tại **project root**. Khi dùng `branch`, cần ghi commit SHA AWX đã đồng bộ và đảm bảo nó trùng SHA ghi từ máy phát triển.

Không tạo Project từ một đường dẫn filesystem chỉ có trên laptop rồi nghĩ controller sẽ nhìn thấy. Project là đối tượng **được controller quản lý**, thường sync mã từ Git.

### 8.4. Tạo Inventory tương đương

Trong **Inventories**, tạo Inventory `EE Lab - Controller Local` thuộc organization lab. Tạo group `ee_lab` và host `localhost`; đặt variable của host hoặc inventory:

~~~yaml
ansible_connection: local
~~~

Hoặc khai báo group vars tương đương. Với `verify.yml`, play đã có `connection: local`, nhưng giữ host/group đúng giúp người học quan sát sự nhất quán với file inventory trong Git.

**Quan trọng:** Inventory AWX là đối tượng riêng. Thay đổi tệp `inventory/lab.yml` trong Git **không tự sửa** group/host trong Inventory AWX nếu không có cấu hình inventory source đồng bộ. Với lab này, ta tạo chúng thủ công và kiểm tra bằng UI.

### 8.5. Tạo Job Template

Trong **Templates → Add Job Template** (hoặc menu tương ứng theo phiên bản), điền:

| Trường | Giá trị của bài lab |
|---|---|
| **Name** | `Verify EE Lab - Same Content` |
| **Job Type** | `Run` |
| **Inventory** | `EE Lab - Controller Local` |
| **Project** | `ansible-ee-lab` |
| **Playbook** | `verify.yml` |
| **Execution Environment** | `ansible-ee-lab-v1` (đúng registry digest) |
| **Credentials** | **Không cần** cho phần kiểm tra localhost |
| **Limit** | `localhost` hoặc giữ trống khi inventory chỉ có một host lab |
| **Verbosity** | Mặc định, tăng lên `1` nếu cần xem lỗi |
| **Extra Variables** | Trống, không override `lab_contract` |
| **Tags/Skip Tags** | Trống |
| **Survey / Prompt on Launch** | Tắt hoặc giới hạn, không thay input trong lần so sánh |

Tên UI có thể thay đổi, nhưng điểm bắt buộc là **Job thực sự sử dụng Project, Inventory, Playbook và EE được chọn**. Một số controller có quy tắc kế thừa EE từ Project/Organization; phải đọc **Execution Environment hiệu lực trong Job Details**, không chỉ nhìn tên mặc định.

### 8.6. Launch lần đầu

Bấm **Launch**. Trong Job:

1. Xác nhận Job Type là Run.
2. Xác nhận Inventory có `localhost` trong `ee_lab`.
3. Xác nhận Project và SCM Revision trùng Git commit local.
4. Xác nhận EE image name/digest theo artifact đã phát hành.
5. Xác nhận stdout có `CONTRACT_OK: lab|v1|api,worker`.
6. Xác nhận Job kết thúc `Successful` và recap `changed=0`, `failed=0`, `unreachable=0`.
7. Kiểm tra đã chạy **role tasks**, không chỉ có một job xanh nhưng host pattern không khớp.
8. Ghi Job ID và kết quả mà không lưu credential hay raw environment variables.

**Job Type Check** cũng là lựa chọn quan trọng với playbook cấu hình, nhưng bài này cố ý chọn Run để kiểm chứng path thực thi bình thường; các task được thiết kế **chỉ đọc**, nên không thay đổi production host.

## 9. Đối chiếu local và AWX: không nhầm “giống kết quả” với “giống log”

### 9.1. Mẫu bảng nghiệm thu

| Tiêu chí | Ansible Navigator local | AWX Job | Kết luận |
|---|---|---|---|
| Git revision | `<SHA_LOCAL>` | `<SHA_AWX>` | PASS nếu cùng SHA |
| EE image digest | `<DIGEST_LOCAL>` | `<DIGEST_AWX>` | PASS nếu cùng digest/platform |
| Playbook | `verify.yml` | `verify.yml` | PASS nếu cùng nội dung |
| Role | `contract_check` từ repo | `contract_check` từ Project | PASS nếu đúng source |
| Input | `lab_contract` trong play | Cùng vars, không Extra Vars override | PASS nếu tương đương |
| Host group | `ee_lab` | `ee_lab` | PASS nếu có ít nhất host lab chạy |
| Marker | `CONTRACT_OK: lab|v1|api,worker` | Cùng marker | PASS nếu chính xác |
| Recap | `changed=0; failed=0` | `changed=0; failed=0` | PASS nếu không skip toàn bộ |
| Credentials | Không có secret | Không có Machine Credential | PASS nếu đúng phạm vi |

Đối với tiêu chí digest, lệnh local sử dụng tag `localhost/...` từ build; hãy đối chiếu chính **content digest/ID của artifact được push** và image mà AWX pull thực sự sử dụng. Đừng so sánh hai chuỗi tag khác nhau rồi kết luận chắc chắn là hai image khác.

### 9.2. Những khác biệt có thể chấp nhận

- Job ID, hostname container, đường dẫn mount, thời gian chạy.
- Callback trình bày output khác nhau.
- Số lượng dòng log khác nhau theo verbosity hoặc runner.
- Container runtime có image pull timing và credential injection khác nhau.
- Execution node/máy build khác CPU architecture; phải xác minh digest/platform tương thích.

**Không nên bỏ qua:** marker sai, test bị skip, thiếu collection/filter, `changed > 0` ngoài dự kiến, Git revision không trùng, image tag bị thay hoặc EE không pull được.

### 9.3. Khi nào kết luận “cùng nội dung” là không hợp lệ?

Ví dụ:

- Local chạy `main` commit A, AWX sync `main` commit B.
- Local đã có `jmespath` global, dùng `ansible-playbook` ngoài EE; AWX dùng image khác.
- Local inventory có `localhost`, AWX inventory chỉ có `lab_linux` nên job không chọn host.
- AWX Extra Vars ghi đè một giá trị `lab_contract`.
- Job Template dùng EE mặc định khác hoặc image tag đã bị repush.
- Local có thêm collection trong `~/.ansible/collections` được mount vào container nhưng AWX không có.
- Local test với hai host, AWX job chạy check mode hoặc Limit khác.

Một trạng thái `Successful` ở cả hai nơi **chưa đủ**; phải xác minh các điều kiện của bảng nghiệm thu.

## 10. Mở rộng tùy chọn: dùng cùng EE để kiểm tra Linux managed node

Phần chính đã chứng minh **controller runtime**. Để tiếp cận phạm vi Ansible thực tế hơn, có thể dùng cùng image và cùng Project chạy read-only trên máy Linux lab.

### 10.1. Các điều kiện bổ sung

- Có ít nhất một máy Linux lab được phép kết nối SSH.
- Trên máy có Python interpreter hỗ trợ bản `ansible-core`.
- Có user `automation` hoặc user phù hợp, public key đã được quản lý.
- AWX có **Machine Credential** tương ứng; Navigator có phương thức SSH agent/credential được cấp an toàn.
- Network từ cả developer và AWX execution node đến máy lab hợp lệ.
- Không dùng root/admin rộng chỉ để chạy `ping`/`stat`.

### 10.2. Inventory minh họa

~~~yaml
# inventory/remote.yml (tệp bổ sung chỉ cho bài mở rộng)
---
all:
  children:
    lab_linux:
      hosts:
        lab-node-01.example.net:
          ansible_user: automation
~~~

Trong AWX, tạo Inventory riêng `Linux Lab Remote` có group `lab_linux`, host và biến tương ứng; không chọn Inventory production.

### 10.3. Playbook read-only trên host thật

~~~yaml
# verify-remote.yml (bài mở rộng)
---
- name: Kiểm tra Linux managed node không đổi trạng thái
  hosts: lab_linux
  gather_facts: false

  tasks:
    - name: Xác minh Ansible kết nối và chạy được Python module
      ansible.builtin.ping:

    - name: Đọc metadata của file hệ thống
      ansible.builtin.stat:
        path: /etc/ssh/sshd_config
        get_checksum: false
        get_mime: false
      register: sshd_stat

    - name: Xác minh file được quản lý tồn tại
      ansible.builtin.assert:
        that:
          - sshd_stat.stat.exists
          - sshd_stat.stat.isreg
        success_msg: "REMOTE_VERIFY_OK"
~~~

`ansible.builtin.ping` không phải ICMP ping. Với role remote, Python của máy Linux đích là điều kiện riêng; Python package `jmespath` trong EE không tự cài Python trên managed node. File `/etc/ssh/sshd_config` có thể khác ở distro cụ thể; điều chỉnh target path theo điều kiện lab đã kiểm chứng.

Có thể chạy qua Navigator:

~~~bash
ansible-navigator run verify-remote.yml \
  -i inventory/remote.yml \
  --execution-environment-image localhost/ansible-ee-lab:v1 \
  --mode stdout \
  --pull-policy missing
~~~

Lệnh trên giả định container EE được cấp SSH key/agent và network theo cơ chế runtime được phê duyệt. **Không copy private key vào image** để tiện chạy. Với AWX, tạo Job Template khác, chọn `verify-remote.yml`, Inventory `Linux Lab Remote`, EE cùng digest và **Machine Credential** có quyền tối thiểu, đặt Limit một canary.

**Giới hạn kết luận:** hai nơi có thể khác đường network, host-key trust và credential dù cùng EE. `REMOTE_VERIFY_OK` chỉ đạt khi managed node thực sự đáp ứng điều kiện; nếu không, xem đó là lỗi môi trường/kết nối/target cần phân loại, không tự sửa EE.

## 11. Kiểm soát bảo mật và thay đổi

### 11.1. Không đưa bí mật vào image hoặc repository

| Dữ liệu | Nơi quản lý phù hợp | Không làm |
|---|---|---|
| Git credential | SCM Credential của AWX hoặc Git client credential manager | Commit token/password vào repo |
| Registry credential | Registry Credential hoặc secret store của CI | Ghi password trong Containerfile |
| SSH private key | AWX Machine Credential hoặc SSH agent/mount runtime | `COPY` key vào EE |
| Vault password | Vault Credential/password client | Nhúng mật khẩu mở Vault vào Git/EE |
| Cloud token/IAM | Workload identity/Cloud credential, quyền tối thiểu | Cấp Administrator cho job chỉ đọc |
| Inventory/hostvars | Inventory được quản trị, phân quyền | Đưa password bản rõ vào vars |
| Log Job/CI | Kho kiểm toán có RBAC và retention | Upload nguyên output có secret lên ticket công khai |

EE là artifact phân phối; **bất cứ ai có quyền pull image có thể kiểm tra layer và filesystem của nó**. Không dùng `RUN rm secret` trong layer sau như biện pháp bảo đảm an toàn cho một secret từng bị `COPY` vào image.

### 11.2. Ranh giới `no_log` và diff

Khi mở rộng từ lab read-only sang playbook thực sự render file chứa token, cần dùng `no_log: true` trên task nhận/tiêu thụ secret và `diff: false` ở task có nội dung nhạy cảm. Không `debug` toàn bộ `register` hoặc `hostvars`.

~~~yaml
# Chỉ là ví dụ cho production role được review, KHÔNG nằm trong lab.
- name: Render cấu hình có bí mật
  ansible.builtin.template:
    src: service-secrets.j2
    dest: /etc/demo-service/secrets.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

`no_log` không mã hóa file trên managed node; filesystem, backup, mode/ACL và audit logs phải được quản lý riêng.

### 11.3. Khi dùng `--check --diff`

Bài lab chỉ đọc không cần check mode để tránh thay đổi. Với playbook tạo file hoặc cài package, quy trình nên là:

1. Kiểm tra scope inventory, git commit và EE digest.
2. `--syntax-check` và lint/role tests khi có.
3. Chạy `--check` trên canary với module hỗ trợ; `--diff` chỉ khi không làm lộ secret.
4. Review thay đổi dự kiến và quyền nâng đặc quyền.
5. Run thật trên một canary, verify trạng thái và idempotence.
6. Mở rộng có giám sát và rollback/forward-fix plan.

Không coi check mode thành cam kết không có side effect ở mọi module; đọc tài liệu module và xác minh trên lab khi cần.

### 11.4. Phân quyền trong AWX

Người tạo EE, người sửa Project, người quản trị Inventory, Credential owner và người được phép Launch Job Template có thể là các vai trò khác nhau. Hạn chế việc operator chỉ có nhiệm vụ kiểm tra lab được phép sửa sang Project/Inventory production hoặc gắn credential quyền rộng.

Đối với phần `localhost`, không yêu cầu Machine Credential là một ưu điểm: người học có thể thấy rõ **không phải job nào cũng cần SSH key**. Khi chuyển sang remote, credential mới được gắn vào template có phạm vi host rõ.

## 12. Troubleshooting: lỗi nào thuộc image, Project, Inventory hay Job?

| Triệu chứng | Lớp cần kiểm tra | Hướng xử lý |
|---|---|---|
| `ansible-builder` không tạo build context | Definition/schema hoặc phiên bản Builder | Kiểm tra `version: 3` và đường dẫn dependency |
| Build lỗi `No package matching` | Base image hoặc OS package manager | Kiểm tra RPM/dnf và tên package |
| `pip` không cài `ansible-core` | Python/version compatibility hoặc package source | Đối chiếu Python của base, core version và PyPI/mirror |
| Galaxy không tìm được `community.general` version | Galaxy/mirror/network hoặc version | Kiểm tra requirements và repo được phép |
| `community.general.json_query` không có | Collection chưa vào EE hoặc FQCN sai | `ansible-galaxy collection list` **trong EE** |
| `No module named jmespath` | Python dependency ở EE | Thêm `jmespath` vào Builder definition, rebuild/push |
| Local thành công, AWX pull image lỗi | Registry/TLS/credential/network/capacity | Kiểm tra EE resource, execution node và registry auth |
| Project không thấy `verify.yml` | Sync/SCM revision/đường dẫn repo | Project Update và root playbook |
| AWX không chọn được host | Inventory thiếu group `ee_lab` hoặc Limit sai | Kiểm tra group `ee_lab` và `localhost` |
| AWX job có Successful nhưng không có marker | Task bị skip/host không khớp/role không load | Đọc Job Events, Host Summary, template fields |
| Marker khác giữa local/AWX | Project revision, Extra Vars, role hoặc EE khác | Đối chiếu commit, digest và input |
| `changed>0` trong bài read-only | Task lạ hoặc callback/mode logic khác | Đọc task changed; sửa nguyên nhân, không ép recap |
| Remote `UNREACHABLE` | SSH/auth/DNS/firewall/host key | Xác minh remote inventory và Machine Credential |
| Remote `FAILED` do thiếu Python | Interpreter trên managed node | Chuẩn bị Python target; EE chỉ chứa controller runtime |
| Log có token/password | Task debug, callback, verbosity, diff | Dừng chia sẻ, khóa truy cập, rotate secret và sửa nguồn lộ |

### 12.1. Cây quyết định xử lý sự cố

~~~mermaid
flowchart TD
    A["Job thất bại hoặc marker không đúng"] --> B{"Image pull / start thành công?"}
    B -->|Không| C["Registry, EE config, execution node"]
    B -->|Có| D{"Project đúng commit/playbook?"}
    D -->|Không| E["Git/SCM Sync và playbook path"]
    D -->|Có| F{"Inventory có host phù hợp?"}
    F -->|Không| G["Group ee_lab, localhost, Limit"]
    F -->|Có| H{"Module/filter được tìm thấy?"}
    H -->|Không| I["Collection + Python package trong EE"]
    H -->|Có| J{"Assertion và CONTRACT_OK đạt?"}
    J -->|Không| K["Input, Extra Vars, role logic"]
    J -->|Có| L["Đối chiếu digest/revision, ghi nghiệm thu"]
~~~

**Đừng tăng quyền SSH khi lỗi thực sự là `jmespath` thiếu trong EE.** Đừng rebuild image khi lỗi là Job Template chọn nhầm inventory. Phân loại đúng giảm thời gian xử lý và giữ phạm vi thao tác an toàn.

## 13. Kịch bản kiểm thử nâng cao và đánh giá đạt

### 13.1. Kịch bản tích cực

| Kịch bản | Đầu vào/thao tác | Kết quả cần |
|---|---|---|
| Build image từ definition | Chốt bản core/runner/collection/SDK | Build thành công và có metadata |
| Smoke image | `ansible --version`, collection list, import jmespath | Đúng dependency |
| Local run 1 | `verify.yml` với localhost trong EE | `CONTRACT_OK`, `changed=0` |
| Local run 2 | Lặp lại không đổi input | Cùng marker, `changed=0` |
| AWX Job 1 | Cùng Git revision, image digest, input | `CONTRACT_OK`, `changed=0` |
| AWX Job 2 | Relaunch cùng cấu hình hiệu lực | Cùng marker và các assertion |
| Remote canary (tùy chọn) | SSH lab host, cùng EE | `REMOTE_VERIFY_OK` hoặc lỗi được phân loại rõ |

### 13.2. Kịch bản âm tính có chủ đích

Chỉ làm **trên lab** và tránh ghi đè artifact chuẩn:

- Thay `release: v1` thành `v2` trong branch thử mà assertion chưa đổi: role phải **FAIL**, chứng minh test có hiệu lực. Sau đó cập nhật hợp đồng theo change request hợp lệ.
- Bỏ collection khỏi image thử: Job phải lỗi plugin/collection.
- Bỏ `jmespath` khỏi image thử: Job phải lỗi dependency ở controller.
- Đổi Inventory group ở AWX thành `not_ee_lab`: job không chạy role; phải bị nghiệm thu từ chối dù Job có thể không báo failed.
- Trỏ Project sang commit khác: marker hoặc revision phải được đánh dấu không khớp với biên bản.
- Repush cùng tag `v1` trỏ tới image khác (chỉ trong **registry lab tạm**): digest đổi; chứng minh vì sao dùng digest quan trọng.

**Không sử dụng bí mật thật cho negative tests**, không cố tình tạo lỗi trên Project/Registry production.

### 13.3. Thang chấm điểm thực hành (100 điểm)

| Nội dung | Điểm | Bằng chứng |
|---|---:|---|
| Repository và playbook/role đúng cấu trúc | 15 | Các tệp từ Git commit được review |
| Builder v3 và dependencies chính xác | 20 | Definition + build context/image |
| Smoke test EE | 15 | Version/collection/SDK được kiểm tra |
| Chạy Navigator local hai lần | 15 | Marker trùng, `changed=0` |
| Đăng ký AWX Project/Inventory/EE/Job Template | 15 | Các object và Job Details |
| Đối chiếu kết quả + Git SHA + digest | 10 | Bảng nghiệm thu có dữ kiện thật |
| Bảo mật và phân quyền | 5 | Không có secret trong Git/EE/log |
| Troubleshooting và giải thích ranh giới | 5 | Phân biệt image/Project/Inventory/credential |

**Ngưỡng đề xuất:** từ 80/100 và **không có lỗi bảo mật nghiêm trọng**. Nếu Job thành công nhưng không có marker hoặc không có host chạy, mục nghiệm thu phải đánh giá fail; không được cộng điểm vì giao diện màu xanh.

## 14. Bài tập giao nộp cho người học

**Bối cảnh:** Nhóm cần phát hành một EE chung cho playbook kiểm tra ứng dụng trước khi mở rộng Ansible tới Linux, Windows và cloud. Nhân sự mới được giao chứng minh local và AWX chạy cùng automation artifact.

### Nhiệm vụ

1. Giải thích EE khác Docker image ứng dụng, virtualenv Python và managed node như thế nào.
2. Tạo repository theo mục 3, chuẩn bị `verify.yml` và role `contract_check`.
3. Xác định vì sao `community.general.json_query` cần cả collection `community.general` và thư viện Python `jmespath`.
4. Tạo `collections/requirements.yml` khóa phiên bản collection.
5. Viết `execution-environment.yml` schema 3, chọn base, core, runner, Python SDK và OS package.
6. Chạy `ansible-builder create`; đọc build context thay vì sửa Dockerfile đã sinh.
7. Build image `localhost/ansible-ee-lab:v1`, xem metadata, kiểm tra `ansible --version` và filter dependency.
8. Chạy `ansible-navigator run` hai lần với cùng local inventory; ghi marker và recap.
9. Commit mã, ghi Git SHA thực tế và đẩy tới Git server được phép.
10. Push image vào registry được AWX đọc được, ghi digest thực tế của artifact.
11. Tạo Execution Environment, Project, Inventory group `ee_lab`/`localhost` và Job Template trong AWX.
12. Launch Job, đối chiếu SCM revision, EE image, Inventory/Limit, Extra Vars và marker.
13. Điền bảng nghiệm thu với **dữ kiện của hai Job thật**, không sao chép kết quả minh họa trong tài liệu.
14. Thực hiện một negative test trong lab để chứng minh dependency không thể thiếu; phục hồi image chuẩn.
15. Nếu có Linux lab, tạo `verify-remote.yml`, cấp Machine Credential theo quyền tối thiểu và so sánh nguyên nhân lỗi local/remote.
16. Lập checklist an toàn khi chuyển sang production, bao gồm Vault, `no_log`, `--check --diff`, canary, RBAC và rollback.

### Câu hỏi tự kiểm tra

- Vì sao cần Git commit và EE digest, thay vì chỉ chụp ảnh Job Template?
- Nếu local và AWX dùng cùng image nhưng khác Inventory, có được kết luận cùng một phép thử không?
- `localhost` trong `connection: local` ở AWX nằm ở đâu?
- Nếu `ansible-playbook` chạy trực tiếp trên laptop thành công mà `ansible-navigator` trong EE thất bại, cần nghi ngờ điều gì?
- Vì sao kiểm tra `community.general.json_query` thực sự có ích cho việc kiểm chứng dependency?
- Có nên lưu SSH key hoặc mật khẩu Vault trong các layer image EE không?
- Vì sao một Job màu xanh nhưng không có marker `CONTRACT_OK` không đạt bài?
- Vì sao cùng `changed=0` chưa chứng minh playbook cấu hình production idempotent?
- Khi chạy `verify-remote.yml`, SDK/Python nào nằm trong EE và Python nào nằm trên managed node?
- Rollback EE digest có tự rollback thay đổi file đã được Ansible áp dụng lên máy không?

**Tiêu chí hoàn thành:** có image EE được build và kiểm tra, Job Navigator và AWX từ cùng source/digest/input, marker và assertion khớp, không chứa bí mật, có báo cáo đối chiếu và hiểu giới hạn của kết luận.

## 15. Kết luận và tài liệu chính thức

**Execution Environment là đơn vị đóng gói controller runtime; Job Template là cách nền tảng điều khiển chọn playbook, Inventory, EE và credential để chạy.** Dùng cả hai giúp nhóm phân phối automation có kiểm soát giữa máy developer, CI và AWX/Automation Controller.

Muốn khẳng định “chạy cùng nội dung”, phải đối chiếu **Git revision, EE image digest, playbook/role, Inventory/Extra Vars và kết quả kiểm chứng**. Không cần stdout giống từng byte, nhưng phải xác minh task đã thật sự chạy và đạt desired assertion. Bài lab read-only cho phép quan sát điều này mà không cần quyền SSH production; bài mở rộng từ xa giúp thấy rõ ranh giới giữa controller và managed node.

**Nguồn tài liệu chính thức để đối chiếu khi triển khai:**

- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/latest/definition/): schema v3, base image, dependencies và build options.
- [Ansible Builder — CLI usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `ansible-builder create`, `build`, tag và container runtime.
- [Ansible Community — Building your first EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/build_execution_environment.html): ví dụ Builder v3.
- [Ansible Community — Running your EE](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): chạy bằng `ansible-navigator` trên localhost và remote target.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): `--ee`, `--eei`, `--mode` và image pull policy.
- [AWX — Execution Environments](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/execution_environments.html): đăng ký image và credential registry.
- [AWX — Job Templates](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/job_templates.html): liên kết Project, Inventory, Playbook, EE và Credential.
- [Ansible — community.general.json_query](https://docs.ansible.com/projects/ansible/latest/collections/community/general/json_query_filter.html): filter và yêu cầu `jmespath` ở controller.

