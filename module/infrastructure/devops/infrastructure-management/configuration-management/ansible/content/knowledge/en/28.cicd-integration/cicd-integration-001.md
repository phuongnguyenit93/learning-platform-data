# Thiết kế chuỗi kiểm tra từ pull request đến áp dụng cấu hình

Khi cấu hình hạ tầng được quản lý bằng Ansible và Git, một thay đổi nhỏ trong **inventory**, **group_vars**, **template Jinja2** hoặc **role** có thể tác động đồng thời lên hàng chục máy chủ. Việc một playbook chạy thành công trên máy cá nhân chưa đủ để quyết định triển khai production: môi trường thực thi, quyền truy cập, phiên bản collection, nguồn biến và tập host đích có thể khác nhau.

Trong chương **Tích hợp CI/CD**, mục tiêu là thiết kế một chuỗi kiểm soát từ lúc lập **pull request (PR)** đến khi **áp dụng cấu hình**, trong đó mỗi bước cung cấp một bằng chứng rõ ràng, có tiêu chí PASS/FAIL và có quyền dừng quá trình. Bài thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, kết hợp inventory, kết nối, playbook, module, biến Jinja2, roles/collections, Ansible Vault và vận hành nhiều máy nhất quán.

Một pipeline đáng tin cậy cần trả lời:

- Cấu hình **có hợp lệ** về cấu trúc, cú pháp, quy ước và dependency không?
- Các task **có đúng hành vi** theo kịch bản kiểm thử, và những biến nào sẽ có hiệu lực trên host đích?
- PR đã được **review và phê duyệt** bởi người có trách nhiệm chưa?
- Runner triển khai đang dùng **đúng commit, inventory, artifact, phiên bản module/collection và danh tính** được phép chưa?
- Có thể **xem trước thay đổi**, triển khai trên phạm vi nhỏ và kiểm chứng trạng thái thực sau triển khai không?
- Nếu thất bại, pipeline có **dừng được rollout**, lưu được bằng chứng và có phương án phục hồi không?

## 1. Thiết kế pipeline như một chuỗi cổng chất lượng

Một luồng tham khảo:

~~~mermaid
flowchart TD
    A[Người phát triển mở PR] --> B[Lint YAML và Ansible]
    B --> C[Syntax check và kiểm tra dependencies]
    C --> D[Kiểm tra biến, inventory và test trên lab]
    D --> E{Tất cả kiểm tra PR đạt?}
    E -- Không --> X[Sửa PR và kiểm tra lại]
    E -- Có --> F[Review và merge vào nhánh được bảo vệ]
    F --> G[Áp dụng trên staging]
    G --> H[Health, version và cấu hình staging]
    H --> I{Staging đạt?}
    I -- Không --> Y[Dừng, điều tra và phục hồi]
    I -- Có --> J[Phê duyệt production]
    J --> K[Preflight, check mode, kiểm tra host]
    K --> L[Áp dụng trên canary]
    L --> M{Canary đạt hậu kiểm?}
    M -- Không --> Y
    M -- Có --> N[Mở rộng theo đợt]
    N --> O[Hậu kiểm toàn bộ host]
    O --> P[Ghi dấu vết commit, inventory, kết quả]
~~~

**PR checks** nên an toàn khi chạy với mã không tin cậy và không cần credential production. **Deployment checks** mới dùng quyền truy cập môi trường thật trên runner được kiểm soát, với các cổng review, hạn chế phạm vi host và kiểm chứng sau thay đổi.

Bảng quyết định đề xuất:

| Giai đoạn | Cổng bắt buộc | Đầu ra cần giữ | Nếu FAIL |
| --- | --- | --- | --- |
| PR: YAML/lint | File parse được; tuân thủ quy tắc dự án | Lỗi lint và file/dòng | Chặn merge |
| PR: syntax/dependency | Module và role phân giải được; playbook parse hợp lệ | Phiên bản toolchain, kết quả syntax | Chặn merge |
| PR: test | Logic role, template, biến và idempotency đạt trên môi trường thử | Kết quả test theo commit | Chặn merge |
| Review | Nhận đủ review/required checks | PR, người duyệt, commit SHA | Không merge |
| Staging | Preflight, apply và hậu kiểm đạt | Host, phiên bản, health, checksum | Không mở production |
| Production preflight | Đúng account/host/biến/quyền/khóa, kế hoạch thay đổi đã duyệt | Snapshot phạm vi và check result | Không apply |
| Canary | Áp dụng đúng một nhóm nhỏ, xác nhận trạng thái dịch vụ | Kết quả host, release, cấu hình | Dừng rollout |
| Các đợt tiếp | Kiểm tra từng đợt trước khi tiếp tục | Báo cáo theo host và batch | Dừng đợt kế |
| Kết thúc | Không còn host lỗi; có manifest và bằng chứng | Commit, pipeline ID, release, kết quả | Không ghi trạng thái thành công |

Độ sâu kiểm tra phải tương xứng với tác động: một thay đổi README có thể chỉ cần kiểm tra PR, còn thay ACL, sudo, SSH, database hoặc cấu hình mạng production cần review và kế hoạch phục hồi chặt chẽ hơn.

## 2. Xác định ranh giới tin cậy giữa PR và môi trường triển khai

Một PR có thể đến từ branch hoặc fork chưa được tin cậy. Người đóng góp có thể sửa playbook, action, script hoặc dependency. Vì vậy, **không cấp SSH key production, Vault password hay token cloud** cho job chạy mã từ PR.

| Loại runner/job | Có thể thực hiện | Không nên được phép |
| --- | --- | --- |
| PR trên runner cách ly | Lint, syntax, static analysis, unit/test inventory, lab giả | Đọc Vault production, SSH vào host production, sửa cloud production |
| Staging deploy sau merge | Chạy playbook với identity staging, xác minh hậu triển khai | Lấy credential production hoặc đổi nhánh nguồn ngoài chính sách |
| Production deploy sau phê duyệt | Apply với quyền giới hạn production và commit đã được chốt | Chạy mã PR chưa merge, xóa rộng ngoài phạm vi, cấp quyền administrator không cần thiết |

**Không sử dụng một workflow có quyền ghi và secrets để checkout và thực thi trực tiếp code từ PR chưa tin cậy.** Đặc biệt, cơ chế **pull_request_target** của GitHub Actions có ngữ cảnh quyền khác **pull_request**; nếu dùng để chạy code PR với secrets, ranh giới bảo mật có thể bị phá vỡ.

Để kiểm soát merge, nên bật **protected branch**, required status checks, required reviewers/CODEOWNERS và chính sách thay đổi workflow. Những cài đặt này phải được quản trị trên repository; việc có một file YAML tên “production” không tự tạo approval gate.

**Điều kiện bắt buộc:** production phải triển khai **một revision bất biến đã qua cổng review/test**, không tự checkout branch hay tag có thể thay đổi trong lúc workflow chạy.

## 3. Tổ chức repository sao cho từng bước dùng cùng một nguồn chuẩn

Một cấu trúc minh họa:

~~~text
repository/
├── .github/
│   └── workflows/
│       ├── ansible-pr.yml
│       └── ansible-release.yml
└── ansible/
    ├── ansible.cfg
    ├── requirements-ci.txt
    ├── requirements.yml
    ├── inventories/
    │   ├── test/
    │   │   └── hosts.yml
    │   ├── staging/
    │   │   └── hosts.yml
    │   └── prod/
    │       └── hosts.yml
    ├── group_vars/
    ├── roles/
    │   └── web_app/
    ├── playbooks/
    │   ├── site.yml
    │   ├── preflight.yml
    │   └── verify.yml
    └── tests/
        └── ...
~~~

Phân biệt rõ ba nhóm dữ liệu:

1. **Nguồn cấu hình và code**: playbooks, roles, templates, danh sách collection, phần inventory phù hợp lưu trong Git.
2. **Đầu vào theo môi trường**: inventory staging/prod, giới hạn host, biến thông thường, Vault ciphertext và ID nguồn secret.
3. **Bằng chứng thực thi**: commit SHA, CI job ID, version dependency, thời điểm kiểm tra, kết quả từng host, checksum cấu hình sau render.

**Không commit mật khẩu Vault, khóa SSH, cloud access key hoặc kubeconfig có token**. Nếu repository có encrypted Vault data, ciphertext vẫn cần phân quyền phù hợp và quá trình giải mã chỉ diễn ra trên runner được phép.

Một bộ quy ước được duy trì tốt sẽ giúp giảm “đúng trên laptop, sai ở CI”: dùng **FQCN** như **ansible.builtin.template**, giữ cấu trúc role nhất quán, cố định dependency, và tránh điều kiện ẩn phụ thuộc vào biến môi trường trên máy cá nhân.

## 4. Kiểm soát toolchain trước khi xét logic playbook

Ansible không phải một executable duy nhất. Kết quả có thể khác nhau khi phiên bản các thành phần đổi:

- **ansible-core** điều khiển playbook, inventory, plugin và module built-in.
- **Collections** cung cấp module/connection/lookup/role bên ngoài core.
- **Python SDK** cần ở nơi module thực thi, đặc biệt với cloud API hoặc Kubernetes.
- **ansible-lint, yamllint** và các công cụ test có version/quy tắc riêng.
- **SSH client, Python interpreter, hệ điều hành runner** ảnh hưởng kết nối và dependency.

Các yêu cầu phiên bản nên nằm trong file được review. Ví dụ **requirements.yml**:

~~~yaml
---
collections:
  - name: community.general
    version: "REPLACE_WITH_APPROVED_VERSION"
~~~

**REPLACE_WITH_APPROVED_VERSION** là placeholder, chưa phải version hợp lệ để cài. Thay bằng phiên bản thực có trong registry/nguồn tin cậy, được kiểm thử cùng ansible-core. Nếu playbook chỉ dùng **ansible.builtin** và không cần collection ngoài, không phải thêm collection vô ích.

Tương tự, file **requirements-ci.txt** cần pin các package Python của pipeline, ví dụ nhóm **ansible-core**, **ansible-lint**, **yamllint** và SDK cần thiết. Trong triển khai thật, có thể dùng lockfile, requirements có hash hoặc **Ansible Execution Environment** với image digest bất biến. Không mặc định môi trường trên production runner đã có đúng những phiên bản được kiểm thử trên PR.

Xem thông tin trước khi kiểm tra:

~~~bash
ansible-playbook --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.template
python -m pip show ansible-core ansible-lint yamllint
~~~

Trong CI, bảo quản thông tin version và commit SHA cùng job log. Nên pin phiên bản của cả **GitHub Actions bên thứ ba** tới commit SHA được duyệt trong quy trình thật; các tag phiên bản trong ví dụ bên dưới được dùng cho dễ đọc.

## 5. Cổng PR thứ nhất: kiểm tra tĩnh, cú pháp và inventory thử nghiệm

Từ thư mục **ansible/**:

~~~bash
# File YAML và quy ước Ansible
yamllint .
ansible-lint playbooks/site.yml

# Kiểm tra cú pháp playbook với inventory test không chứa production secret
ansible-playbook -i inventories/test/hosts.yml \
  playbooks/site.yml --syntax-check

# Xem phạm vi các host mẫu (không áp dụng thay đổi)
ansible-playbook -i inventories/test/hosts.yml \
  playbooks/site.yml --list-hosts
~~~

Các công cụ kiểm tra có phạm vi khác nhau:

| Kiểm tra | Phát hiện được | Không chứng minh được |
| --- | --- | --- |
| **yamllint** | Lỗi cú pháp/định dạng YAML và một số quy tắc style | Tính đúng của logic module hoặc hành vi runtime |
| **ansible-lint** | Một số anti-pattern và vi phạm rule Ansible | Role chạy đúng trên mọi OS và mọi loại host |
| **--syntax-check** | Khả năng parse playbook, một số lỗi phân giải action/module | Có quyền truy cập, API sống, biến động sẽ luôn hợp lệ |
| **--list-hosts** | Các host được chọn theo inventory/play pattern | Từng host có thật, có SSH và cấu hình đúng |

Tệp inventory test nên cho phép phân giải các host/group cần thiết nhưng **không kết nối tới production**. Ví dụ:

~~~yaml
# inventories/test/hosts.yml
---
all:
  children:
    web:
      hosts:
        web-test-01:
          ansible_connection: local
~~~

Phải bảo đảm các task có tác dụng phụ chỉ được chạy trong test đã chuẩn bị. **--syntax-check** và **--list-hosts** chỉ giúp kiểm tra cấu trúc/phạm vi; chúng không đủ thay thế kiểm thử ở staging.

### Kiểm tra roles và Jinja2

Nếu role có biến bắt buộc, thêm **meta/argument_specs.yml** để phát hiện thiếu biến/sai kiểu trên các phiên bản Ansible hỗ trợ. Các bài test có thể kiểm tra:

- Render template với nhiều bộ biến dev/staging/prod và xác thực cú pháp của file đầu ra.
- Các giá trị mặc định từ **defaults/main.yml** và khả năng ghi đè được phép.
- Các handler chỉ reload/restart khi cấu hình thực sự thay đổi.
- Chạy lại playbook hai lần trên môi trường thử và xác nhận **idempotency** theo chính sách.
- Các điều kiện **when**, **tags** và **include/import role** không vô tình bỏ qua task quan trọng.
- Dependency ngoài như collections hoặc Python SDK có đủ trong image thực thi.

Dữ liệu test phải là giá trị giả. Nếu cần secrets để thử đường đi nghiệp vụ, sử dụng credential riêng của môi trường test với quyền tối thiểu, không dùng production credential trong PR.

## 6. GitHub Actions mẫu cho cổng PR

Đây là một workflow **tham khảo** đặt ở **.github/workflows/ansible-pr.yml**. Nó giả định repository có cấu trúc như mục 3 và hai file requirements đã được điền phiên bản hợp lệ. Workflow chỉ chạy kiểm tra tĩnh; không dùng credential production.

~~~yaml
name: Ansible pull request checks

on:
  pull_request:
    paths:
      - "ansible/**"
      - ".github/workflows/ansible-pr.yml"

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest

    defaults:
      run:
        working-directory: ansible

    steps:
      - name: Checkout revision under review
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install pinned dependencies
        run: |
          python -m pip install -r requirements-ci.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Report toolchain
        run: |
          ansible-playbook --version
          ansible-galaxy collection list

      - name: YAML and Ansible lint
        run: |
          yamllint .
          ansible-lint playbooks/site.yml

      - name: Syntax and test inventory
        run: |
          ansible-playbook -i inventories/test/hosts.yml \
            playbooks/site.yml --syntax-check
          ansible-playbook -i inventories/test/hosts.yml \
            playbooks/site.yml --list-hosts
~~~

**Lưu ý khi đưa mẫu vào repository thật:**

- Cấu hình **required status checks** và branch protection để PR chưa PASS không được merge. Workflow tự chạy không tự động tạo chính sách chặn merge.
- Trong production, pin **actions/checkout**, **actions/setup-python** và các actions khác theo **commit SHA đã thẩm định**; các version tag trong ví dụ chỉ giúp dễ học.
- Khi dùng **pull_request**, ưu tiên runner tách biệt và quyền read-only. Không cấp network route tới infrastructure production cho job này.
- Nếu playbook chứa Vault-encrypted vars hoặc yêu cầu môi trường runtime đặc biệt, thiết kế **mock/test inventory** và test fixture không cần secrets. Không cung cấp Vault password production để làm cho syntax-check chạy qua.
- Nếu repo chứa nhiều playbook/role, mở rộng lệnh test có chọn lọc hoặc chạy theo ma trận, không chỉ kiểm tra đúng một **site.yml**.
- Dùng phiên bản Python tương thích với bộ ansible-core/SDK đã chọn; giá trị **3.12** ở đây chỉ là ví dụ, không cam kết mọi collection đều hỗ trợ.

Một PR hoàn tất giai đoạn này vẫn **chưa được phép triển khai production**. Cần review, merge vào revision được bảo vệ và kiểm tra động trên môi trường phù hợp.

## 7. Cổng thứ hai: kiểm tra giá trị hiệu lực và phạm vi host

Giá trị Ansible sử dụng thực tế có thể đến từ **group_vars**, **host_vars**, play vars, role defaults, **vars_files** hoặc **-e/--extra-vars**. Một biến thay đổi ở mức host có thể ảnh hưởng một máy nhưng không ảnh hưởng máy khác. Do đó PR và deployment phải kiểm tra **môi trường + host + biến + baseline**.

Ví dụ **playbooks/preflight.yml**:

~~~yaml
---
- name: Kiểm tra biến hiệu lực trước khi áp dụng
  hosts: web
  gather_facts: false

  tasks:
    - name: Kiểm tra môi trường và miền giá trị
      ansible.builtin.assert:
        that:
          - expected_environment is defined
          - deploy_environment is defined
          - deploy_environment == expected_environment
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_tls_enabled is boolean
          - app_log_level in ['info', 'warn', 'error']
        fail_msg: >-
          Host {{ inventory_hostname }} có biến hiệu lực
          không khớp yêu cầu triển khai.

    - name: Xác nhận profile cấu hình được phép
      ansible.builtin.assert:
        that:
          - app_config_profile in ['standard', 'hardened']
        fail_msg: Profile cấu hình không được phê duyệt.
~~~

Với inventory production đã cấu hình đầy đủ:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/preflight.yml \
  --extra-vars expected_environment=production
~~~

**expected_environment** là mục tiêu được pipeline đặt, còn **deploy_environment** phải đến từ inventory/biến môi trường được review. Đừng lấy expected từ chính deploy_environment hoặc cùng nguồn có thể bị thay đổi ngoài ý muốn, vì khi đó kiểm tra sẽ mất ý nghĩa.

Phép kiểm tra trên chỉ xem những biến có trong ngữ cảnh preflight. Nếu **site.yml** hoặc role dùng **include_vars, set_fact, vars_files** riêng, cần chạy kiểm tra tại chính điểm task dùng biến hoặc bảo đảm preflight chia sẻ hoàn toàn cùng nguồn, thứ tự và phạm vi biến. **ansible-inventory --host** giúp quan sát inventory hợp nhất nhưng không bảo đảm thấy được toàn bộ play/role vars.

Với bí mật, chỉ kiểm tra rằng biến được nạp và có thể sử dụng; **không đưa plaintext Vault** vào bảng so sánh hoặc **debug**.

## 8. Cổng thứ ba: staging, check mode và hậu kiểm

Sau khi PR PASS, được review và merge vào nhánh được bảo vệ, pipeline có thể triển khai **revision đã chọn** lên staging. Đó là nơi xác minh tác động thực tế của playbook:

1. **Kiểm tra lại host, inventory và revision**: bảo đảm staging job đang dùng đúng commit đã merge.
2. **Chạy preflight**: kiểm tra biến hiệu lực, profile, quyền kết nối, dependency, secret source và giới hạn host.
3. **Dự đoán thay đổi** bằng **--check** và, nếu được phép, **--diff** ở những task không chứa thông tin nhạy cảm.
4. **Áp dụng thật trên staging** bằng cùng phiên bản role/collection và bộ biến đã kiểm tra.
5. **Hậu kiểm**: service đang chạy, health/readiness thành công, ứng dụng/config đúng version, checksum và các chức năng quan trọng đạt.
6. **Lưu bằng chứng** để production approval dựa trên kết quả cụ thể.

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/preflight.yml \
  -e expected_environment=staging

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify.yml
~~~

**Check mode không phải bản sao chính xác của apply.** Một số module không hỗ trợ mô phỏng đầy đủ; một task phụ thuộc vào file mà task trước đó lẽ ra mới tạo có thể thất bại ở check mode; các lookup, custom plugins và command cần được xem xét. **--diff** có thể lộ nội dung cấu hình hoặc secret nên cần quy tắc **no_log** và giới hạn output.

### Hậu kiểm bằng module Ansible

Ví dụ **playbooks/verify.yml** dành cho ứng dụng trên Linux có dịch vụ **example-app.service** và endpoint trả JSON:

~~~yaml
---
- name: Xác nhận trạng thái sau cấu hình
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Đọc trạng thái service
      ansible.builtin.service_facts:

    - name: Yêu cầu dịch vụ vẫn đang chạy
      ansible.builtin.assert:
        that:
          - "'example-app.service' in ansible_facts.services"
          - "ansible_facts.services['example-app.service'].state == 'running'"
        fail_msg: Dịch vụ ứng dụng không running.

    - name: Kiểm tra readiness qua localhost của host
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        status_code: 200
        method: GET
        return_content: true
        timeout: 5
      register: readiness
      until: readiness.status | default(0) == 200
      retries: 8
      delay: 3
      changed_when: false

    - name: Xác nhận đúng release sau triển khai
      ansible.builtin.assert:
        that:
          - readiness.json is defined
          - readiness.json.status | default('') == 'ok'
          - readiness.json.version | default('') == expected_app_release
        fail_msg: Health hoặc version runtime không đạt yêu cầu.
~~~

**expected_app_release** phải đến từ metadata bản phát hành đáng tin cậy; không nên lấy chính version mà endpoint vừa trả về để tạo kỳ vọng. Nếu ứng dụng không có endpoint version, dùng checksum package/image digest hoặc cơ chế nhận diện release khác.

Đoạn này là mẫu cho hệ thống có endpoint JSON **status=ok** và **version**. Cần điều chỉnh cho ứng dụng thật; một HTTP 200 trả từ load balancer chung chưa chứng minh rằng từng host riêng biệt đang chạy đúng version.

## 9. Cổng production: approvals, quyền runner và triển khai canary

Khi staging thành công, production job có thể được mở sau một bước phê duyệt. Những điều kiện nên bắt buộc:

- **Branch/revision:** chỉ deploy commit đã qua PR checks và merge vào nhánh được bảo vệ.
- **Approval:** người có trách nhiệm xét rủi ro, phạm vi, kết quả staging và kế hoạch phục hồi.
- **Runner:** dành riêng cho production, cách ly với PR, có kết nối đúng phạm vi và logging được kiểm soát.
- **Identity:** SSH/cloud credential quyền tối thiểu; Vault key được cấp riêng cho production.
- **Host scope:** kiểm tra **--list-hosts**, áp dụng trước cho nhóm canary, không đánh đồng tên inventory với địa chỉ kết nối.
- **Rollback:** bản cấu hình/release trước đã biết tốt và quy trình khôi phục đã được thử.
- **Concurrency:** tránh hai lượt deploy đồng thời thao tác lên cùng nhóm host.

### Mẫu GitHub Actions staging → production

Workflow **.github/workflows/ansible-release.yml** sau chỉ minh họa cấu trúc. Nó giả định repository có các playbook **site.yml**, **preflight.yml**, **verify.yml**, inventory staging/prod, requirements đã pin và runner đã được cấp credential theo chính sách. Các label runner **ansible-staging**, **ansible-prod** phải tồn tại trong tổ chức.

~~~yaml
name: Ansible staging and production rollout

on:
  push:
    branches: [main]
    paths:
      - "ansible/**"
      - ".github/workflows/ansible-release.yml"

permissions:
  contents: read

concurrency:
  group: ansible-environment-rollout
  cancel-in-progress: false

jobs:
  staging:
    runs-on: [self-hosted, ansible-staging]
    environment: staging

    defaults:
      run:
        working-directory: ansible

    steps:
      - uses: actions/checkout@v4

      - name: Install approved dependencies
        run: |
          python -m pip install -r requirements-ci.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Staging preflight and rollout
        run: |
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml --syntax-check

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/preflight.yml -e expected_environment=staging

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml --check

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/verify.yml

  production:
    needs: staging
    runs-on: [self-hosted, ansible-prod]
    environment: production

    defaults:
      run:
        working-directory: ansible

    steps:
      - uses: actions/checkout@v4

      - name: Install approved dependencies
        run: |
          python -m pip install -r requirements-ci.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Confirm production scope and inputs
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --list-hosts

          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/preflight.yml -e expected_environment=production

      - name: Preview changes on canary
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --limit web_canary --check

      - name: Apply and verify canary
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --limit web_canary

          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/verify.yml --limit web_canary

      - name: Apply and verify remaining hosts
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --limit web_regular

          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/verify.yml --limit web_regular
~~~

### Những thiết lập không nằm trong file mẫu

**environment: production không tự bật phê duyệt.** Repository/organization phải cấu hình **environment protection rules**, như **required reviewers**, giới hạn branch/tag được deploy và cơ chế phân quyền secrets phù hợp. Nếu không có protection rules, job production có thể chạy ngay khi staging PASS.

Một bản triển khai thực còn cần:

- Runner **ansible-prod** có thể SSH đến host production, hoặc kết nối API phù hợp; không cấp đường mạng này cho PR runner.
- Nguồn Vault password/SSH key/API token được cấp cho production job từ secret manager hoặc GitHub environment secrets sau khi job được cho phép; không hardcode vào workflow.
- Group **web_canary** và **web_regular** phải tồn tại trong inventory production, cùng thuộc nhóm **web** mà các playbook nhắm đến.
- Các bước deploy và verify phải dùng cùng **release metadata**; mẫu chưa chỉ định API/version cụ thể của ứng dụng.
- Pipeline phải xác minh toolchain của cả PR/staging/production tương thích; việc tự cài package mới nhất mỗi lần không bảo đảm lặp lại được.
- Bằng chứng CI được giữ lại dưới quyền phù hợp và không chứa secrets; nếu cần bản manifest audit bền vững, bổ sung bước lưu artifact có kiểm soát.
- Job cần policy **timeout**, locking và xử lý runner hủy/lỗi, tránh trạng thái đang đổi cấu hình bị để dở.
- Các actions bên thứ ba nên được pin bằng full SHA đáng tin cậy; trong ví dụ dùng version tags để dễ hiểu cú pháp.

### Inventory production chia canary và nhóm còn lại

Ví dụ:

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    web:
      children:
        web_canary:
          hosts:
            web-prod-01:
              ansible_host: 192.0.2.21
        web_regular:
          hosts:
            web-prod-02:
              ansible_host: 192.0.2.22
            web-prod-03:
              ansible_host: 192.0.2.23
~~~

Các địa chỉ 192.0.2.x chỉ dùng cho tài liệu. **--limit web_canary** chỉ chọn host canary; **--limit web_regular** chỉ chọn nhóm còn lại. Cần chạy **--list-hosts** với cả hai giới hạn trước khi apply trong môi trường thật, để xác nhận không có host bị bỏ sót hoặc nằm trong hai nhóm ngoài ý muốn.

Khi triển khai hàng chục hay hàng trăm host, có thể dùng **serial**, **max_fail_percentage**, health checks và batch size phù hợp. Không nên mở rộng batch tiếp theo chỉ vì playbook trước trả exit code 0; phải kiểm tra kết quả hậu triển khai của nhóm vừa thay đổi.

## 10. Đảm bảo cùng commit và cùng giá trị cấu hình đi suốt pipeline

Một rủi ro CI/CD là **time-of-check/time-of-use**: PR được kiểm tra ở commit A nhưng deployment lại lấy branch mới hơn ở commit B, hoặc role/collection đã được nâng phiên bản sau bước staging.

Các biện pháp chính:

1. **Gắn mọi kết quả với commit SHA thực**, không chỉ branch name hoặc PR number.
2. **Checkout đúng revision của workflow/release** trong mọi job; không checkout tự do một branch khác.
3. **Pin dependencies** theo version/lockfile hoặc digest execution environment.
4. **Sử dụng inventory, nhóm biến, secret version và extra vars đã được phê duyệt**; khi thay nguồn phải chạy lại các gate cần thiết.
5. **Ghi vào manifest** cả git commit của cấu hình, app artifact/version, phiên bản toolchain và kết quả hậu kiểm.
6. **Giữ thứ tự rollout** theo environment/batch; không để hai pipeline production ghi đồng thời.

Ví dụ dữ liệu manifest không chứa bí mật:

~~~yaml
---
deployment_id: "ci-run-1042"
environment: "production"
config_commit: "0123456789abcdef0123456789abcdef01234567"
ansible_core_version: "REPLACE_WITH_ACTUAL"
collection_lock_revision: "REPLACE_WITH_LOCKFILE_HASH"
inventory_revision: "REPLACE_WITH_ACTUAL"
app_release: "1.8.3"
canary_hosts:
  - web-prod-01
verification:
  staging: passed
  canary: passed
  production: passed
~~~

Các giá trị dạng **REPLACE_WITH...**, hash và release trong ví dụ chưa được xác minh, chỉ mô tả cấu trúc. Trong pipeline thực, lấy commit từ checkout, phiên bản từ toolchain, release từ artifact đã ký/được duyệt và dữ liệu kiểm tra từ job thực thi. Không ghi **passed** trước khi hậu kiểm hoàn thành.

Một commit Git của playbook có thể render thành nhiều file khác nhau theo từng host do **group_vars**, **host_vars**, Vault và facts. Nếu cần truy vết nội dung cấu hình thực sự trên máy, bổ sung **checksum file được quản lý theo host**, không đồng nhất Git commit với checksum của file sau render.

## 11. Quản lý Vault, secrets và quyền truy cập trên CI

Secrets thường gồm mật khẩu Vault, SSH private keys, cloud credentials, kubeconfig, mật khẩu ứng dụng và API tokens. Cần phân tách:

| Dữ liệu | Có thể xuất hiện ở PR job? | Cấp vào đâu? |
| --- | --- | --- |
| YAML/playbook/role đã review | Có | Repository |
| Ciphertext Ansible Vault | Có thể, theo quyền repo | Repository riêng phù hợp |
| Mật khẩu Vault production | Không | Production runner/secret manager sau approval |
| SSH key production | Không | Runner/job có quyền truy cập giới hạn |
| Mật khẩu test giả | Có, nếu là dữ liệu vô hại | Test fixture |
| Token staging | Chỉ job staging được phép | Staging secret source |
| Metadata release không nhạy cảm | Có | Manifest có kiểm soát |

Khi dùng **ansible-vault**, có thể cung cấp nguồn khóa qua **--vault-id** trỏ đến file/script được quản lý an toàn, hoặc tích hợp secret manager:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/site.yml \
  --vault-id prod@/run/secrets/ansible-vault-prod
~~~

Đường dẫn **/run/secrets/ansible-vault-prod** chỉ minh họa một nguồn khóa đã được runner chuẩn bị và giới hạn quyền; không phải file tự tồn tại trên mọi hệ thống. Tránh đưa mật khẩu thật trong command-line argument, log, biến không được bảo vệ hoặc repository.

Dùng **no_log: true** ở task xử lý secrets; không in **hostvars**, stdout module hoặc toàn bộ JSON result chứa password/token. **--diff** có thể chứa nội dung template nhạy cảm, nên chỉ bật khi đã phân loại được dữ liệu và task phù hợp. Vault chỉ mã hóa dữ liệu lúc lưu trữ; một file cấu hình đích vẫn có thể chứa password dạng rõ mà ứng dụng cần sử dụng.

**Quyền tối thiểu** cũng áp dụng cho CI: production runner cần quyền thực hiện những module thật sự được playbook yêu cầu, nhưng không cần quyền quản trị mọi host/account. Lệnh chạy với **become: true** phải được review và thu hẹp đúng task/host.

## 12. Fail-fast, retry, rollback và bằng chứng thất bại

### Fail-fast và retry

Khi một cổng không đạt, pipeline phải dừng ở trạng thái **FAILED**:

- **Lint/syntax FAIL:** sửa PR.
- **Staging FAIL:** không xin approval production.
- **Check mode hoặc preflight bất thường:** điều tra trước apply, không tự bỏ qua lỗi vì “chỉ là check”.
- **Canary FAIL:** không mở rộng sang nhóm còn lại.
- **Một batch FAIL:** dừng các batch tiếp theo, bảo toàn bằng chứng.
- **Cleanup/test lab FAIL:** giữ trạng thái lỗi và báo tài nguyên cần dọn thủ công.

Với health check có thể dùng **until/retries/delay** để chờ ứng dụng warm-up, nhưng phải có giới hạn rõ. Không thêm **ignore_errors: true** vào những điều kiện bắt buộc để làm pipeline thành công giả. Cũng cần xem **rescue/always**: một **rescue** có thể ghi báo cáo lỗi, nhưng vẫn phải giữ tín hiệu thất bại cho pipeline nếu yêu cầu rollback hoặc dừng rollout.

### Rollback không đồng nghĩa chạy lại playbook với commit cũ

Trước production, lưu:

- App release/artifact trước đó đã biết hoạt động tốt.
- Config commit, inventory revision, biến không bí mật và nguồn secret version tương ứng.
- Backup hoặc checksum của những file sẽ bị thay đổi.
- Kế hoạch xử lý stateful resources như database migrations, certificates và network policy.
- Cách truy cập khẩn cấp nếu playbook đổi SSH, sudo, firewall hoặc routing.
- Điều kiện hậu kiểm sau rollback.

Một bản ứng dụng cũ có thể **không còn tương thích database schema mới**. Do đó rollback cần được chuẩn bị và thử trên staging; không giả định rằng Git revert luôn khôi phục được hệ thống.

### Bằng chứng tối thiểu của một lượt chạy

| Mục | Thông tin nên lưu |
| --- | --- |
| Lý do | PR/issue/change request |
| Revision | Git SHA, artifact version/digest, role/collection versions |
| Phạm vi | Environment, inventory, host và batch |
| Quyền | ID runner, principal hoặc credential source, không ghi secret |
| Preflight | Kết quả vars/inventory/schema, check mode trong phạm vi hỗ trợ |
| Apply | Exit code, thay đổi theo task, host lỗi |
| Verify | Health, readiness, version, checksum/drift |
| Kết luận | Passed, failed, rolled-back hoặc needs-manual-action |

Để báo cáo có giá trị kiểm toán, nên lưu artifact ở hệ thống có phân quyền, retention và khả năng tra cứu theo deployment ID. Manifest trên host chỉ phản ánh thời điểm kiểm tra: nếu có thay đổi thủ công sau đó, cần chạy lại drift detection hoặc post-check để xác nhận trạng thái hiện tại.

## 13. Những lỗi thiết kế thường gặp

| Sai sót | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| PR job được cấp credential production | Mã chưa tin cậy có thể chiếm secrets hoặc sửa hạ tầng | Chạy PR trên runner cách ly, read-only, không có prod secrets |
| CI chỉ chạy **yamllint** | YAML đúng nhưng playbook/module sai | Bổ sung ansible-lint, syntax, dependency và test |
| Không pin collection và SDK | PR PASS nhưng runner production chạy hành vi khác | Dùng lockfile/execution environment và ma trận tương thích |
| Chỉ xem inventory mà bỏ qua play vars/extra vars | Sai giá trị hiệu lực trên host thật | Assert trong đúng ngữ cảnh task triển khai |
| **--check** được coi như triển khai thử tuyệt đối | Bỏ sót side effects hoặc task không mô phỏng | Thử staging và kiểm tra module hỗ trợ |
| **environment: production** nhưng chưa cấu hình required reviewers | Production job chạy ngay sau staging | Cấu hình protection rules và branch restrictions |
| Gọi URL health chung sau canary | Proxy có thể trả 200 từ host khác | Hậu kiểm trực tiếp từng host và thử luồng qua LB riêng |
| Deploy trên branch động thay vì commit đã qua test | Code được áp dụng khác code đã review | Chốt SHA, deps và metadata qua toàn bộ gate |
| Cả hai workflow cùng đổi production | Tranh chấp và trạng thái không nhất quán | Lock/concurrency, theo dõi rollout |
| File diff hoặc stdout lộ password | Rò rỉ credential qua CI artifact | Vault, no_log, giới hạn diff và quyền truy cập |
| Sửa lỗi bằng **ignore_errors** | Rollout tiếp tục trên hệ thống chưa đạt | Giữ exit code lỗi và cổng hậu kiểm |
| Rollback không có phiên bản dữ liệu hoặc cấu hình cũ | Không thể phục hồi đúng trạng thái | Lưu manifest/baseline, thử rollback trước |
| Playbook chạy thành công được tính là deploy thành công | Dịch vụ có thể sai version hoặc không sẵn sàng | Health, version, checksum và smoke test sau apply |

## 14. Bài tập thực hành

**Bài 1 – Phân loại cổng.** Có một PR sửa **roles/web_app/templates/app.conf.j2**. Liệt kê ít nhất năm phép kiểm tra nên xảy ra trước khi merge và ba phép kiểm tra chỉ có ý nghĩa khi áp dụng trên staging hoặc production.

**Bài 2 – Thiết kế workflow bảo mật.** Một GitHub Actions PR workflow đang chạy trên self-hosted runner có SSH đến toàn bộ production. Giải thích rủi ro và thiết kế lại runner, permissions và secrets để PR vẫn được lint/syntax-check.

**Bài 3 – Phân tích precedence.** Inventory prod đặt **app_port: 8443**, nhưng pipeline truyền **--extra-vars '{"app_port": 8080}'**. Dự đoán giá trị task dùng, cách preflight nên phát hiện và vì sao **ansible-inventory --host** không phải toàn bộ bằng chứng.

**Bài 4 – Kiểm tra giới hạn check mode.** Một playbook tạo file rồi chạy command phụ thuộc file đó. **--check** báo lỗi nhưng apply trên staging thành công. Phân tích nguyên nhân và đề xuất thiết kế task kiểm tra, test và hậu kiểm đáng tin cậy.

**Bài 5 – Gate production.** Xây dựng workflow có hai job staging và production; production phụ thuộc staging và cần required reviewer. Giải thích vì sao chỉ viết **environment: production** trong YAML chưa đủ.

**Bài 6 – Canary và batch.** Inventory có hai host canary và 20 host còn lại. Đề xuất giới hạn host, giá trị **serial** và điều kiện dừng sau mỗi batch. Nêu những phép xác nhận cần chạy trên từng host trước khi mở rộng.

**Bài 7 – Truy vết phiên bản.** Một pipeline ghi Git config commit nhưng không ghi phiên bản role/collection hoặc checksum file sau render. Hãy mô tả hai tình huống cùng commit vẫn cho cấu hình khác nhau, rồi thiết kế manifest đầy đủ hơn.

**Bài 8 – Sự cố và rollback.** Sau khi apply canary, playbook trả exit code 0 nhưng readiness HTTP 503. Hãy xác định trạng thái job nên là gì, cách lưu báo cáo lỗi, thời điểm rollback phù hợp và vì sao không được tiếp tục rollout.

**Bài 9 – Secrets.** Một developer thêm **debug: var=hostvars[inventory_hostname]** vào verify playbook để điều tra production. Hãy đề xuất cách thay thế bằng assert/health check có **no_log** và dữ liệu chẩn đoán đã được lọc.

## 15. Nguyên tắc đưa vào vận hành

- **PR kiểm tra code không tin cậy:** lint, syntax, test, dependency và inventory giả, không sử dụng credential production.
- **Merge là một cổng quản trị:** required checks và review trên branch được bảo vệ, bảo đảm revision triển khai đã được phê duyệt.
- **Staging kiểm tra hành vi thực:** preflight, check mode trong phạm vi hỗ trợ, apply và hậu kiểm.
- **Production cần approval và runner quyền tối thiểu:** dùng đúng commit, toolchain, inventory, secret source và cấu hình đã được kiểm tra.
- **Canary trước, mở rộng sau:** hậu kiểm trực tiếp từng host/nhóm, dừng nếu dịch vụ, version hoặc cấu hình không đạt.
- **Giữ bằng chứng và phương án rollback:** commit SHA, versions, host scope, manifest, health, checksum, trạng thái lỗi và cách phục hồi.
- **Không đánh đồng PLAY RECAP với thành công nghiệp vụ:** chỉ công bố thành công khi các điều kiện chấp nhận sau triển khai đều đạt.

Một chuỗi CI/CD Ansible tốt biến thay đổi cấu hình từ thao tác thủ công khó truy vết thành quy trình có kiểm tra, phê duyệt, triển khai từng bước và bằng chứng rõ ràng. Càng nhiều host và môi trường, việc phân tách quyền, kiểm tra giá trị hiệu lực và xác minh sau áp dụng càng quan trọng để bảo đảm vận hành nhất quán.
