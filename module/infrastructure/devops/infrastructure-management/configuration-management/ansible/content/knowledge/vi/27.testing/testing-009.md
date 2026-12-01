# Thử nhiều hệ điều hành hoặc phiên bản phụ thuộc bằng ma trận kiểm thử

Một playbook Ansible có thể chạy tốt trên máy thử nghiệm Ubuntu nhưng thất bại trên Debian, Rocky Linux hoặc một phiên bản Ansible khác. Sự khác biệt có thể đến từ tên gói, dịch vụ, Python trên máy đích, schema của collection, quyền file, SELinux hoặc thay đổi hành vi của Jinja2 và module. **Ma trận kiểm thử (*test matrix*)** là cách liệt kê có chủ đích những tổ hợp môi trường cần được kiểm tra trước khi đưa cấu hình vào sử dụng rộng rãi.

Trong chương **Kiểm thử** của lộ trình tự động hóa hạ tầng bằng Ansible, bài này hướng dẫn chọn các trục kiểm thử, lập ma trận đủ đại diện, tạo một bài kiểm chứng hành vi có thể chạy lại và tổ chức CI/CD kiểm tra nhiều hệ điều hành hoặc phiên bản phụ thuộc. Trọng tâm không chỉ là “playbook chạy không lỗi”, mà là **cùng yêu cầu cấu hình được đáp ứng nhất quán** trên các tổ hợp được công bố hỗ trợ.

## 1. Ma trận kiểm thử là gì và tại sao cần?

Một **tổ hợp kiểm thử (*matrix cell*)** là một bộ giá trị xác định môi trường, ví dụ:

```text
Control node: Python 3.13 + ansible-core 2.21
Managed node: Ubuntu 22.04 + Python của hệ điều hành
Collection:   phiên bản đã khóa trong requirements.yml
Input:        inventory và variables của môi trường lab
Test:         converge -> verify -> idempotency
```

Thay một thành phần, chẳng hạn `ansible-core` 2.21 thành 2.22, ta có **một tổ hợp khác**. Nếu chỉ thử một tổ hợp, nhóm phát triển không có bằng chứng về những tổ hợp còn lại.

Các lỗi điển hình mà ma trận có thể phát hiện:

- Một role dùng `ansible.builtin.apt` nhưng được tuyên bố hỗ trợ cả Rocky Linux, nơi package manager và tên gói có thể khác.
- Package hoặc service tên `cron` trên Debian/Ubuntu nhưng `cronie`/`crond` trên một số họ RHEL.
- Collection đòi phiên bản `ansible-core` mới hơn phiên bản control node.
- Module tùy chỉnh phụ thuộc thư viện Python chưa tồn tại trên managed node.
- Template Jinja2 xử lý kiểu biến khác ở một phiên bản Ansible, khiến kết quả render đổi.
- Role chạy lần đầu thành công nhưng mỗi lần tiếp theo vẫn báo `changed` do tác vụ không idempotent.
- Bản phân phối hệ điều hành dùng SELinux, AppArmor, systemd hoặc đường dẫn khác nhau, khiến quyền và hành vi thực tế khác với môi trường phát triển.

Ma trận không bảo đảm phát hiện mọi lỗi. Nó cung cấp **bằng chứng có giới hạn** rằng các tiêu chí đã được kiểm tra trên những môi trường thực sự đã chạy.

## 2. Phân biệt các trục: control node, managed node và dependencies

Ansible có ít nhất hai môi trường thực thi khác nhau:

| Trục kiểm thử | Ví dụ giá trị | Ảnh hưởng đến đâu? |
| --- | --- | --- |
| **OS control node** | Ubuntu 22.04/24.04, macOS, một container CI | Nơi chạy `ansible-playbook`, tìm collection, mở kết nối và xử lý phần lớn template. |
| **Python control node** | 3.12, 3.13 | Phiên bản chạy `ansible-core` và nhiều plugin phía controller. |
| **`ansible-core`** | 2.21, 2.22 trong ví dụ | Cú pháp, engine, hành vi template, plugin, module đi kèm, compatibility. |
| **OS managed node** | Ubuntu 22.04/24.04, Debian 12, Rocky Linux | Gói phần mềm, init system, filesystem, quyền, SELinux, package manager. |
| **Python managed node** | 3.10, 3.11, 3.12 hoặc phiên bản phù hợp distro | Nơi những module Python chạy, không nhất thiết trùng Python controller. |
| **Role/collection** | Phiên bản `community.general`, `ansible.posix` | API và hành vi của module, plugin, role đã dùng. |
| **Đầu vào Ansible** | Inventory, `group_vars`, `host_vars`, Vault ID | Giá trị mong muốn và nhóm host thực sự bị tác động. |
| **Kiểu trạng thái đầu vào** | Chưa cài, đã đúng, đã bị chỉnh tay | Kiểm tra khả năng hội tụ, idempotency và phát hiện drift. |

**Đừng nhầm runner của CI với hệ điều hành máy đích.** Nếu job chạy trên `ubuntu-24.04` rồi dùng SSH cấu hình máy Debian 12, hệ điều hành *managed node* là Debian 12. Nếu kiểm thử bằng `connection: local` trên chính runner, runner vừa là controller vừa là managed node; mô hình này thích hợp cho bài test nhỏ, nhưng chưa chứng minh SSH, `become` và những khác biệt của môi trường nhiều máy.

### Phiên bản Ansible và Python phải được đối chiếu trước

Tính đến cuối năm 2026, theo bảng hỗ trợ chính thức:

- `ansible-core` **2.21** hỗ trợ Python **3.12–3.14** trên control node.
- `ansible-core` **2.22** hỗ trợ Python **3.13–3.15** trên control node.
- Giao của hai dải là **Python 3.13 hoặc 3.14**; bài thực hành dùng Python **3.13** để kiểm tra cả hai bản.
- Tập Python được hỗ trợ trên managed node khác tập trên control node. Phải kiểm tra bảng hỗ trợ, đặc điểm của collection và Python thực tế trên từng OS đích.

Đây là ví dụ phiên bản phù hợp tại thời điểm xây dựng bài; **không lấy số phiên bản này làm mặc định cố định cho mọi dự án sau này**. Trước mỗi đợt nâng cấp, kiểm tra bảng [Releases and maintenance](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html), porting guide và yêu cầu `requires_ansible` của collection. Tổ hợp không nằm trong dải hỗ trợ nên được đánh dấu **unsupported**, không được diễn giải là lỗi của playbook chỉ vì test không chạy.

## 3. Chọn ma trận hợp lý thay vì nhân mọi tổ hợp

Giả sử một role hỗ trợ:

- 3 hệ điều hành: Ubuntu 22.04, Ubuntu 24.04, Debian 12.
- 2 phiên bản `ansible-core`.
- 2 phiên bản collection liên quan.
- 2 kiểu trạng thái ban đầu: máy trống và máy đã cấu hình.

Số tổ hợp trong **full Cartesian product** là:

\[
3 \times 2 \times 2 \times 2 = 24
\]

Chạy 24 môi trường sẽ tốn thời gian và tài nguyên. Hãy chọn chiến lược theo rủi ro:

| Cách chọn | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| **Full matrix** | Chạy mọi kết hợp hợp lệ của các trục. | Ít trục, hệ thống rất quan trọng, chi phí thấp hoặc bắt buộc theo hợp đồng hỗ trợ. |
| **Representative matrix** | Chọn các phiên bản được dùng nhiều, bản thấp nhất còn hỗ trợ và bản mục tiêu sắp nâng cấp. | Pipeline PR cần phản hồi nhanh. |
| **Pairwise / covering array** | Chọn số tổ hợp sao cho các cặp giá trị giữa trục được xuất hiện ít nhất một lần, theo công cụ/thuật toán chọn mẫu. | Nhiều trục, nghi ngờ lỗi chủ yếu xuất hiện ở tương tác cặp. |
| **Risk-based additions** | Bổ sung tổ hợp nhiều rủi ro: mới nâng version, khác họ distro, chạy SELinux, phiên bản Python tối thiểu. | Sự cố lịch sử và khác biệt hệ điều hành đáng chú ý. |
| **Nightly / release matrix** | Kiểm thử rộng hơn PR để phát hiện tương thích lâu dài. | CI có ngân sách tốt và lịch phát hành ổn định. |

**Pairwise không phải bằng chứng mọi tương tác ba hoặc bốn chiều đã được kiểm thử.** Với phần rất rủi ro như quản lý firewall, network interface, database schema hoặc secret, thêm những tổ hợp thực tế theo yêu cầu vận hành.

### Ma trận khởi đầu cho bài lab

Bài thực hành đầu tiên dùng bốn tổ hợp giữa **hai phiên bản Ubuntu runner** và **hai phiên bản ansible-core**:

| Tổ hợp | OS chạy job và playbook local | Python control | `ansible-core` | Mục tiêu |
| --- | --- | --- | --- | --- |
| M1 | Ubuntu 22.04 | 3.13 | 2.21 | Bản OS cũ + core được hỗ trợ. |
| M2 | Ubuntu 22.04 | 3.13 | 2.22 | Kiểm tra nâng phiên bản Ansible trên OS cũ. |
| M3 | Ubuntu 24.04 | 3.13 | 2.21 | Kiểm tra OS mới với Ansible phiên bản thấp hơn. |
| M4 | Ubuntu 24.04 | 3.13 | 2.22 | Kiểm tra cả OS và core mới. |

Các số phiên bản là một **ma trận minh họa**, không phải cam kết của mọi nền tảng CI. Runner image được nhà cung cấp CI cập nhật theo thời gian; cần kiểm tra trạng thái hỗ trợ thực tế. Để kiểm tra **Debian** hoặc **Rocky Linux** thật sự, thêm target VM/container độc lập như phần mở rộng bên dưới.

## 4. Thiết kế bài kiểm chứng độc lập với việc deploy

Trong ví dụ, trạng thái mong muốn rất nhỏ: mọi môi trường kiểm thử phải có file `/tmp/ansible-matrix-banner.txt` với nội dung chính xác và mode `0644`. Playbook chỉ dùng các module trong `ansible.builtin` nên không cần collection bên ngoài. Người học có thể nhìn rõ kết quả hội tụ trên từng môi trường.

Cấu trúc:

```text
ansible-matrix-lab/
├── inventory/
│   └── ci.yml
├── deploy.yml
├── verify.yml
└── .github/
    └── workflows/
        └── matrix.yml
```

### 4.1. Inventory local cho bài lab

**`inventory/ci.yml`**:

```yaml
---
all:
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

`ansible_connection: local` chạy task trên chính runner CI, tức là OS của runner cũng là target OS trong bài lab. `ansible_playbook_python` giúp module trên localhost dùng Python tương ứng với Ansible đang chạy, hạn chế nhầm Python hệ thống với Python virtualenv.

Với target VM/host thực, **không dùng inventory localhost này**; phải dùng inventory có hostname và phương thức kết nối thích hợp. Kiểm tra SSH, user, `become` và Python trên managed node riêng.

### 4.2. Playbook tạo trạng thái mong muốn

**`deploy.yml`**:

```yaml
---
- name: Hội tụ trạng thái banner trong ma trận CI
  hosts: all
  gather_facts: true

  vars:
    matrix_banner_file: /tmp/ansible-matrix-banner.txt
    matrix_banner_text: "Managed by Ansible matrix"

  tasks:
    - name: Xác nhận OS thực tế đúng nhánh ma trận
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
          - ansible_facts['distribution_major_version'] == expected_ubuntu_major
        fail_msg: "Runner không khớp phiên bản Ubuntu của ô ma trận"

    - name: Xác nhận ansible-core thực tế đúng nhánh ma trận
      ansible.builtin.assert:
        that:
          - >-
            (ansible_version.full.split('.')[0:2] | join('.'))
            == expected_core_minor
        fail_msg: "ansible-core được cài không khớp phiên bản cần kiểm"

    - name: Đảm bảo banner có nội dung và quyền theo yêu cầu
      ansible.builtin.copy:
        dest: "{{ matrix_banner_file }}"
        content: "{{ matrix_banner_text }}\n"
        mode: "0644"
```

Hai biến `expected_ubuntu_major` và `expected_core_minor` sẽ được CI truyền vào. Việc **assert danh tính môi trường** rất quan trọng: nếu pipeline ghi nhãn “Ubuntu 22.04” nhưng thực tế chạy trên một image khác, một bài test pass mà không xác nhận OS có thể tạo kết luận sai.

Lưu ý đầu vào `expected_core_minor` phải là chuỗi `2.21` hoặc `2.22`; không nên lưu phiên bản dưới dạng số thực YAML vì số `2.21` dễ bị xử lý khác khi so sánh kiểu.

### 4.3. Playbook kiểm chứng hành vi

**`verify.yml`**:

```yaml
---
- name: Kiểm tra độc lập kết quả triển khai trong ma trận
  hosts: all
  gather_facts: false

  tasks:
    - name: Đọc metadata file banner
      ansible.builtin.stat:
        path: /tmp/ansible-matrix-banner.txt
      register: banner_metadata

    - name: Xác nhận file tồn tại, là file thường và có mode đúng
      ansible.builtin.assert:
        that:
          - banner_metadata.stat.exists | default(false)
          - banner_metadata.stat.isreg | default(false)
          - banner_metadata.stat.mode | default('') == '0644'
        fail_msg: "Banner thiếu hoặc mode không đạt"

    - name: Đọc nội dung thực từ target
      ansible.builtin.slurp:
        src: /tmp/ansible-matrix-banner.txt
      register: banner_actual

    - name: So sánh với yêu cầu kiểm thử
      ansible.builtin.assert:
        that:
          - (banner_actual.content | b64decode) == 'Managed by Ansible matrix\n'
        fail_msg: "Nội dung thực tế khác thông số nghiệm thu"

    - name: Dự báo việc chạy lại module tạo banner
      ansible.builtin.copy:
        dest: /tmp/ansible-matrix-banner.txt
        content: "Managed by Ansible matrix\n"
        mode: "0644"
      check_mode: true
      register: banner_idempotence

    - name: Không chấp nhận thay đổi lặp lại đối với banner
      ansible.builtin.assert:
        that:
          - not banner_idempotence.changed
        fail_msg: "Banner chưa idempotent hoặc đã bị tác nhân ngoài sửa"
```

Đây là một phép kiểm tra gồm ba lớp:

- `stat` xác nhận loại tệp và quyền.
- `slurp` đọc bytes thực trên target, sau đó so sánh nội dung với **giá trị nghiệm thu cố định**. Khi yêu cầu thay đổi, bộ test cũng phải được cập nhật qua review.
- `copy` có `check_mode: true` dự báo liệu thao tác hội tụ có tiếp tục tạo thay đổi hay không; `assert` yêu cầu **không cần thay đổi nữa** với thành phần được kiểm.

`verify.yml` không ghi lại banner. Giá trị `changed=false` ở bước dự báo là bằng chứng idempotency trong phạm vi module `copy` trên môi trường hiện tại, **không chứng minh mọi task khác của một role đều idempotent**. Để kiểm thử end-to-end với role phức tạp, chạy lại toàn bộ role và đánh giá các task thay đổi, đồng thời xác minh lại hậu điều kiện.

### 4.4. Chạy thủ công một ô ma trận

Trên máy Ubuntu có `ansible-core` phù hợp và inventory local:

```bash
ansible --version
ansible-inventory -i inventory/ci.yml --list

ansible-playbook -i inventory/ci.yml deploy.yml \
  --syntax-check

ansible-playbook -i inventory/ci.yml deploy.yml \
  -e expected_ubuntu_major=24 \
  -e expected_core_minor=2.22

ansible-playbook -i inventory/ci.yml verify.yml

# Lặp lại trên cùng host để đối chiếu hành vi
ansible-playbook -i inventory/ci.yml deploy.yml \
  -e expected_ubuntu_major=24 \
  -e expected_core_minor=2.22

ansible-playbook -i inventory/ci.yml verify.yml
```

Không dùng nguyên giá trị `24` hoặc `2.22` nếu môi trường đang chạy khác. Phải truyền đúng OS và core cần kiểm; thông báo lỗi `assert` là kết quả hữu ích khi thiết lập môi trường sai.

Đây là ví dụ được soạn để người học chạy; **không có tuyên bố rằng các lệnh này đã được thực thi trong repository hiện tại**.

## 5. Tạo ma trận tự động với GitHub Actions

GitHub Actions có cấu hình `strategy.matrix` cho phép mở các job song song từ nhiều giá trị. Với hai danh sách hai giá trị, nó tạo 4 ô. Workflow dưới đây dùng **GitHub-hosted Ubuntu runners**, chạy Ansible **ngay trên runner**, nên kiểm thử được hai **phiên bản Ubuntu** đồng thời kiểm thử hai nhánh `ansible-core`.

**`.github/workflows/matrix.yml`**:

```yaml
---
name: Ansible compatibility matrix

on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    name: "${{ matrix.runner }} / core ${{ matrix.core_minor }}"
    runs-on: ${{ matrix.runner }}

    strategy:
      fail-fast: false
      matrix:
        include:
          - runner: ubuntu-22.04
            ubuntu_major: "22"
            core_spec: "2.21.*"
            core_minor: "2.21"
          - runner: ubuntu-22.04
            ubuntu_major: "22"
            core_spec: "2.22.*"
            core_minor: "2.22"
          - runner: ubuntu-24.04
            ubuntu_major: "24"
            core_spec: "2.21.*"
            core_minor: "2.21"
          - runner: ubuntu-24.04
            ubuntu_major: "24"
            core_spec: "2.22.*"
            core_minor: "2.22"

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python control node
        uses: actions/setup-python@v5
        with:
          python-version: "3.13"

      - name: Install selected ansible-core
        run: |
          python -m pip install --upgrade pip
          python -m pip install "ansible-core==${{ matrix.core_spec }}"
          ansible --version

      - name: Check playbook syntax
        run: |
          ansible-playbook -i inventory/ci.yml deploy.yml --syntax-check
          ansible-playbook -i inventory/ci.yml verify.yml --syntax-check

      - name: Converge target
        run: >-
          ansible-playbook -i inventory/ci.yml deploy.yml
          -e expected_ubuntu_major=${{ matrix.ubuntu_major }}
          -e expected_core_minor=${{ matrix.core_minor }}

      - name: Verify real state and idempotency
        run: ansible-playbook -i inventory/ci.yml verify.yml

      - name: Run same configuration twice
        run: >-
          ansible-playbook -i inventory/ci.yml deploy.yml
          -e expected_ubuntu_major=${{ matrix.ubuntu_major }}
          -e expected_core_minor=${{ matrix.core_minor }}

      - name: Verify again
        run: ansible-playbook -i inventory/ci.yml verify.yml
```

**Ý nghĩa quan trọng:**

- `strategy.matrix.include` liệt kê **chính xác bốn tổ hợp**; dễ loại trừ một cặp không được hỗ trợ mà không để CI tự tạo cặp sai.
- `fail-fast: false` cho phép các ô còn lại tiếp tục chạy khi một ô thất bại, giữ được toàn bộ bức tranh tương thích.
- Python `3.13` thuộc dải phiên bản control node mà cả hai bản `ansible-core` trong ma trận cùng hỗ trợ tại thời điểm ví dụ.
- Tên job mang nhãn OS/core, còn `deploy.yml` **kiểm tra fact và phiên bản thực** để tránh báo cáo sai.
- Mỗi runner được cung cấp riêng cho job, nên file lab và các tác động local không xung đột giữa ô.
- `verify.yml` kiểm tra trạng thái sau lần deploy và dự báo việc ghi lại banner, nhưng **không tự động kiểm tra mọi thay đổi của toàn playbook**. Khi kiểm thử role phức tạp, nên bổ sung báo cáo callback có cấu trúc hoặc công cụ thử nghiệm idempotency phù hợp.
- Ví dụ dùng `2.21.*`/`2.22.*` để chọn patch khả dụng trong mỗi nhánh phiên bản. **Dự án production nên khóa patch cụ thể hoặc lockfile đã được review** để tránh kết quả CI tự thay đổi theo ngày.

**Giới hạn:** workflow trên dùng Ubuntu 22.04 và 24.04 của GitHub Actions. Nó chưa kiểm tra Debian, RHEL hoặc thiết bị mạng thật; chưa kiểm tra SSH/`become`; chưa kiểm tra role cần systemd hay dịch vụ bên ngoài. Với một tác vụ quản lý file đơn giản, đây là ma trận thực hành phù hợp; với vai trò vận hành production, cần bổ sung các ô mô phỏng target thực tế.

## 6. Mở rộng ma trận sang managed OS bằng VM hoặc Molecule

Nếu mục tiêu công bố là “role hỗ trợ Ubuntu 22.04, Ubuntu 24.04 và Debian 12”, một job chỉ chạy trên Ubuntu runner **không đủ**. Phải cho role chạy trên **managed node thực sự tương ứng**.

Có thể tạo ba môi trường riêng:

```text
matrix:
  - id: ubuntu-2204
    target: VM hoặc container Ubuntu 22.04
  - id: ubuntu-2404
    target: VM hoặc container Ubuntu 24.04
  - id: debian-12
    target: VM hoặc container Debian 12
```

Đây là danh sách thiết kế, **không phải cấu hình Molecule hoàn chỉnh**. Mỗi môi trường phải có Python phù hợp với `ansible-core`, kết nối, quyền và dependencies mà role cần. Với role dùng systemd, kernel, SELinux, firewall hoặc service mạng, một container không có init/system privileges có thể tạo false positive hoặc không kiểm tra được hành vi. Khi đó chọn VM hoặc máy lab.

### Dùng Molecule để điều phối kịch bản

**Molecule** hỗ trợ các chu kỳ thử nghiệm như chuẩn bị môi trường, converge, verify, idempotence và cleanup tùy cấu hình scenario/sequence. Cách tổ chức minh họa:

```text
roles/
└── app_baseline/
    ├── tasks/main.yml
    ├── defaults/main.yml
    └── molecule/
        ├── ubuntu_2204/
        │   ├── molecule.yml
        │   └── verify.yml
        ├── ubuntu_2404/
        │   ├── molecule.yml
        │   └── verify.yml
        └── debian_12/
            ├── molecule.yml
            └── verify.yml
```

Khi **mỗi scenario đã được cấu hình đầy đủ** để tạo target đúng OS, cài driver/plugin và cung cấp dependencies:

```bash
molecule test ubuntu_2204
molecule test ubuntu_2404
molecule test debian_12
```

Lệnh `molecule test` thực hiện sequence theo cấu hình Molecule hiện hành, thường gồm tạo môi trường, converge, kiểm tra idempotency, verify và cleanup. Các câu lệnh trên **không hoạt động chỉ nhờ thư mục giả định**; cần `molecule.yml` hợp lệ, driver/platform thích hợp và quyền tạo test instance. Hãy dùng tài liệu theo phiên bản Molecule đang được cài.

Với collection có module/plugin tự phát triển, `ansible-test` cung cấp các bài sanity/unit/integration phù hợp và phải chạy ở cấu trúc collection chuẩn, từ gốc collection. Chạy các bài này với những `ansible-core` đã tuyên bố hỗ trợ. **Molecule và ansible-test có mục đích khác nhau**, thường có thể bổ sung cho nhau.

### Khi dùng inventory cho VM thật

```yaml
---
all:
  children:
    lab:
      hosts:
        ubuntu2204-lab.example.internal:
          ansible_user: automation
        ubuntu2404-lab.example.internal:
          ansible_user: automation
        debian12-lab.example.internal:
          ansible_user: automation
```

Ba hostname trên chỉ là ví dụ; phải chuẩn bị VM thật và cấp quyền truy cập hợp lệ. Nên đặt facts-check và test theo từng host. Khi cần quyền quản trị hệ thống, dùng `become` phù hợp, và tách credential bằng secret manager/Vault thay vì đưa password vào inventory.

**Không cố nhét cả ba host vào một ô** nếu muốn biết chính xác OS nào thất bại. Có thể dùng `--limit` theo host/nhóm và tạo ô CI riêng để mỗi lỗi gắn với một tổ hợp xác định. Đồng thời, dùng `--list-hosts` và kiểm tra `unreachable` để tránh nhầm host bị bỏ qua với một test pass.

## 7. Ma trận phiên bản collection và phụ thuộc hệ thống

Trong thực tế, ngoài `ansible-core` còn có collections và Python library phía controller/target. Thay đổi phiên bản `community.general` hoặc `ansible.posix` có thể thay schema, tham số mặc định hoặc hành vi.

### Khóa phụ thuộc và ghi nguồn phát hành

**`requirements.yml`** ví dụ:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
  - name: community.general
    version: "11.4.0"
```

Các số phiên bản là **ví dụ minh họa**, không phải bản khuyến nghị mặc định; cần xác nhận bản phát hành tồn tại trên nguồn Galaxy đang dùng và **`requires_ansible` tương thích với từng ô**. Role không dùng các collection này thì không cần thêm chúng chỉ để tăng số lượng phụ thuộc.

Cài đúng phiên bản đã chọn:

```bash
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list
ansible-doc ansible.posix.sysctl
```

Để so sánh hai phiên bản collection, có thể tạo hai **môi trường cài đặt độc lập**, mỗi môi trường cài bộ yêu cầu tương ứng. Vì một đường dẫn collection thông thường chỉ chứa một phiên bản của cùng collection tại một thời điểm, **không chạy hai ô cùng sửa chung một thư mục collections** trên self-hosted runner. Mỗi ô nên có venv và đường dẫn collection riêng hoặc container/VM riêng.

Một ma trận có thêm collection version có thể trông như sau:

| Test | Managed OS | `ansible-core` | Collection | Mục đích |
| --- | --- | --- | --- | --- |
| C1 | Ubuntu 24.04 | 2.21 | Bộ phiên bản đã vận hành ổn định | Regression của môi trường hiện tại. |
| C2 | Ubuntu 24.04 | 2.22 | Bộ phiên bản đã vận hành ổn định | Đánh giá nâng Ansible core. |
| C3 | Ubuntu 24.04 | 2.22 | Bộ collection dự kiến nâng | Tách tác động của việc nâng collection. |
| C4 | Debian 12 | 2.22 | Bộ collection dự kiến nâng | Kiểm tra thêm khác biệt distro. |

Nếu nâng core và collection cùng lúc, lỗi khó quy nguyên nhân. Tốt hơn nên có **ô đối chứng** giữ nguyên một chiều để phân biệt rủi ro khi nâng từng phần. Các phiên bản không tương thích cần được đánh dấu `unsupported` và loại ra có chủ đích thay vì cố gắng cài rồi dùng kết quả thất bại để đánh giá role.

### Phụ thuộc Python và hệ điều hành

Cần kiểm tra cả những thư viện không do Galaxy cài, như package Python trên target, thư viện database driver, công cụ dòng lệnh, interpreter và phiên bản OpenSSL. Khi dùng `ansible.builtin.pip`, `package`, `apt` hoặc `dnf`, một bước chuẩn bị có thể phải khác theo `ansible_facts['os_family']`; nhưng logic ứng dụng cần được kiểm chứng theo cùng hợp đồng kết quả.

Ví dụ thiết kế biến tên package theo OS:

```yaml
---
package_by_family:
  Debian: cron
  RedHat: cronie
```

Một task sử dụng bản đồ trên phải kiểm tra key có tồn tại và xác minh service sau khi cài. **Không suy ra hỗ trợ Rocky Linux chỉ vì đã chuẩn bị biến `RedHat`**, nếu chưa từng chạy test trên managed node tương ứng.

## 8. Giữ bằng chứng có thể so sánh giữa các ô

Một báo cáo ma trận tốt phải trả lời: **test nào chạy, trên phiên bản thực nào, phạm vi nào và đã kiểm chứng điều kiện gì?**

Dữ liệu cần lưu:

| Nhóm thông tin | Ví dụ | Tại sao quan trọng? |
| --- | --- | --- |
| Mã nguồn | Git commit SHA | Biết cùng một phiên bản playbook đã được thử. |
| Toolchain | `ansible --version`, Python, phiên bản collection | Giải thích chênh lệch do dependency. |
| Managed host | Distro, release, Python, kiến trúc CPU, connection | Xác nhận môi trường thực của ô. |
| Inventory/variables | Tên inventory và bộ giá trị không nhạy cảm | Biết desired state thực sự của test. |
| Test result | Syntax, lint, converge, verify, idempotency | Phân biệt lớp nào thất bại. |
| Sự cố | Host failed/unreachable/skipped, task và điều kiện fail | Tránh coi thiếu dữ liệu là pass. |
| Artifacts | Log đã che bí mật, kết quả test có cấu trúc | Phục vụ review, so sánh và truy nguyên. |

Nếu sử dụng Ansible Vault, **không lưu password, token hoặc bản rõ từ `--diff`/`debug`** vào artifact CI. Chỉ cấp nguồn bí mật cho ô cần dùng, dùng `no_log: true` khi tác vụ có khả năng in secret và kiểm soát quyền truy cập log. Các job kiểm tra pull request từ mã không tin cậy không nên tự động được cấp credential production.

### Bảng trạng thái nên có

| Ô | Syntax | Converge | Verify | Idempotency | Kết luận |
| --- | --- | --- | --- | --- | --- |
| M1 | PASS | PASS | PASS | PASS | Hỗ trợ theo những điều kiện đã kiểm. |
| M2 | PASS | PASS | FAIL | — | Lỗi hành vi; cần điều tra. |
| M3 | PASS | UNREACHABLE | — | — | Chưa kiểm tra được; không kết luận pass. |
| M4 | PASS | PASS | PASS | FAIL | Có dấu hiệu thay đổi lặp lại. |

Đây là **bảng ví dụ để học cách phân loại**, không phải kết quả chạy thật. Dấu “—” nghĩa là chưa chạy hoặc chưa có kết quả, không phải pass.

**Phân biệt lỗi môi trường với lỗi sản phẩm:** máy CI mất kết nối registry, thiếu quyền tạo VM hoặc thiếu credential có thể là lỗi hạ tầng test; lỗi task chạy thật trên OS được hỗ trợ có thể là regression. Không vội đổi logic role khi chưa phân loại nguyên nhân, nhưng cũng không tự gạt lỗi môi trường để tuyên bố hỗ trợ OS.

## 9. Tối ưu thời gian chạy mà vẫn giữ độ tin cậy

Ma trận tăng nhanh theo số trục. Một kế hoạch hợp lý cho nhóm DevOps:

1. **Trên mỗi pull request:** syntax, lint, unit/verify nhỏ và ma trận đại diện của OS/core đang hỗ trợ.
2. **Hằng ngày hoặc định kỳ:** ma trận rộng với thêm distro, Python, trạng thái ban đầu và phiên bản collection dự kiến nâng.
3. **Trước release:** chạy đầy đủ các tổ hợp đã cam kết hỗ trợ, bao gồm nâng cấp từ trạng thái cũ, idempotency, failure test và rollback khi cần.
4. **Khi có sự cố:** thêm ô tái hiện lỗi và giữ nó như regression test ở những lần sau.

Tối ưu bằng cache cài dependency và image đã chuẩn bị có kiểm soát; nhưng **không chia sẻ môi trường mutable giữa các ô**, vì collection, package và dữ liệu test có thể làm nhiễm kết quả. Cache phải có key phụ thuộc vào OS, Python, Ansible và lockfile, đồng thời được làm mới khi có thay đổi bảo mật.

### Canary cho một dependency mới

Khi muốn nâng `ansible-core` hoặc collection, giữ một ô “baseline đang vận hành” và một ô “candidate”. Cùng deploy/verify và bộ dữ liệu thử được chạy trên hai ô; nếu candidate fail còn baseline pass, khoanh vùng thay đổi dễ hơn. Sau đó có thể đưa candidate vào staging trước khi chấp nhận hỗ trợ chính thức.

Mỗi lần nâng phụ thuộc cần đọc porting guide, thông báo deprecation, thay đổi argspec và hành vi của module/collection. Một ô ma trận pass chỉ có hiệu lực đối với **version thực tế đã chạy**, không tự suy ra mọi bản tương lai của nhánh đó đều an toàn.

## 10. Các tình huống kiểm thử âm và dữ liệu biên

Ma trận phiên bản chỉ là **trục môi trường**; còn cần kiểm thử các trạng thái đầu vào và failure path. Với cùng OS/core, nên thử:

- Máy **chưa có** tài nguyên được quản lý: role có tạo đúng không?
- Máy **đã đúng** trạng thái: lần sau có báo thay đổi bất thường không?
- Máy **bị sửa thủ công**: playbook có phát hiện và hội tụ lại đúng không?
- **Thiếu quyền** cần thiết: có báo lỗi rõ và tránh thay đổi dở dang không?
- **Biến sai kiểu/thiếu đầu vào**: có bị `assert` chặn trước khi tác động không?
- **Thiếu dependency hoặc phiên bản không tương thích**: job có thất bại rõ ràng và không bị ghi nhầm thành một test pass không?
- **Thiết bị mạng hoặc hệ thống bên ngoài không sẵn sàng**: có phát hiện `unreachable`/timeout và dừng đúng phạm vi không?

Không buộc mỗi ô chạy mọi fault injection. Chọn kịch bản theo rủi ro và thực hiện trên môi trường disposable. Với role liên quan database migration, network devices hoặc cấu hình firewall, test rollback và cách phục hồi cần được thiết kế riêng.

## 11. Những lỗi thường gặp khi thiết kế ma trận

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đổi label ma trận nhưng mọi job vẫn dùng một Docker image. | Báo cáo tưởng thử nhiều OS, thực tế chỉ thử một OS. | Xác nhận facts và image/host thực trong từng ô. |
| Thử Python 3.12 với core chỉ hỗ trợ 3.13+. | Lỗi cài đặt công cụ không phản ánh chất lượng role. | Đọc support matrix và chỉ chọn tổ hợp hợp lệ. |
| Thử Ubuntu runner rồi tuyên bố hỗ trợ Debian target. | Không có bằng chứng thực tế về Debian. | Dùng VM/container Debian thực với inventory riêng. |
| Cài version collection mới nhất ở mọi ô. | Kết quả thay đổi theo thời gian, khó tái lập. | Khóa version và lưu metadata nguồn. |
| Để nhiều ô cùng ghi vào `~/.ansible/collections` trên self-hosted runner. | Race condition và nhầm dependency giữa jobs. | Tách venv/path hoặc instance cho mỗi ô. |
| Chỉ chạy `--syntax-check`. | Không kiểm tra tác vụ runtime, permission, package, service. | Thêm converge, verify và idempotency. |
| Chỉ kiểm tra exit code `ansible-playbook`. | Có thể pass dù task vẫn đổi ở lượt hai hoặc hậu điều kiện sai. | So sánh trạng thái thực, kiểm tra changed và hậu điều kiện. |
| Đếm ô bị `skipped`/`unreachable` là pass. | Mức độ bao phủ bị báo cáo cao hơn thực tế. | Ghi trạng thái `NOT RUN`/`BLOCKED` và sửa môi trường. |
| Dùng container để xác nhận mọi tính năng systemd/kernel. | False positive hoặc test không đại diện. | Chọn VM/máy lab phù hợp yêu cầu vận hành. |
| Cho PR không tin cậy dùng secret production. | Rủi ro lộ credential và ảnh hưởng production. | Dùng credential test, môi trường cô lập và quyền tối thiểu. |

## 12. Checklist nghiệm thu ma trận kiểm thử

- [ ] Đã liệt kê rõ các OS đích, phiên bản Python, `ansible-core`, role/collection và phạm vi được cam kết hỗ trợ.
- [ ] Đã phân biệt OS của **control node** và **managed node** trong từng ô.
- [ ] Tổ hợp được chọn nằm trong bảng tương thích chính thức của các thành phần.
- [ ] Ma trận có baseline đang dùng, candidate nâng cấp và các OS dễ phát sinh khác biệt.
- [ ] Các dependency có nguồn và phiên bản được ghi lại; các ô chạy trong môi trường cô lập.
- [ ] Mỗi ô xác nhận thông tin OS/Ansible thực tế thay vì chỉ tin vào label CI.
- [ ] Cùng một yêu cầu cấu hình được thử bằng deploy, verify và kiểm tra idempotency.
- [ ] Đã ghi nhận host `failed`, `unreachable`, `skipped` và test không chạy.
- [ ] Đã có kế hoạch thử Debian/RHEL/Windows/network OS thực khi phạm vi hỗ trợ yêu cầu.
- [ ] CI lưu log và metadata đủ để so sánh nhưng không chứa secret đã giải mã.
- [ ] Có quy tắc chạy nhanh trên PR, chạy rộng định kỳ và kiểm thử đầy đủ trước release.
- [ ] Lỗi tương thích được lưu thành regression test để phòng ngừa tái diễn.

Ma trận kiểm thử giúp nhóm vận hành trả lời có bằng chứng câu hỏi “**Ansible này chạy được trên những hệ điều hành và phiên bản phụ thuộc nào?**”. Một ma trận tốt được xây từ hợp đồng hỗ trợ thực tế, kiểm tra đúng control/managed node, quan sát trạng thái sau khi chạy và ghi lại các điều kiện đã kiểm. Nhờ đó, các role, collections và playbook có thể được nâng cấp và triển khai trên nhiều máy một cách nhất quán hơn, với rủi ro tương thích được phát hiện sớm.

### Tài liệu chính thức và tham khảo

- [Ansible — Release and maintenance, bảng hỗ trợ phiên bản và Python](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible — Porting guides khi nâng cấp ansible-core](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html)
- [Ansible — Testing collections với ansible-test](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_testing.html)
- [Ansible — Installing collections và requirements.yml](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Molecule — Testing framework và CI](https://docs.ansible.com/projects/molecule/ci/)
- [GitHub Actions — Running variations of jobs in a workflow](https://docs.github.com/en/actions/using-jobs/using-a-matrix-for-your-jobs)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
