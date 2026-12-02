# Liên kết project với kho Git và quản lý phiên bản nội dung

Khi vận hành Ansible trên một máy cá nhân, người quản trị có thể chạy `ansible-playbook` trực tiếp từ thư mục mã nguồn. Trong môi trường nhiều nhóm và nhiều máy, cách làm này khó kiểm soát: không rõ ai vừa chạy bản playbook nào, các role và collection có đúng phiên bản đã kiểm thử không, và liệu lần chạy production có sử dụng đúng mã đã được phê duyệt hay không.

**AWX** và **Red Hat Ansible Automation Controller** giải quyết một phần bài toán bằng cách đặt các thành phần vận hành vào hệ thống tập trung: **Project** kết nối kho nội dung Ansible, **Inventory** xác định máy đích, **Credential** cấp thông tin xác thực, **Execution Environment** cung cấp môi trường chạy, và **Job Template** mô tả cách khởi chạy playbook.

Bài học thuộc chương **AWX và Controller**, tập trung vào việc **liên kết Project với kho Git và quản lý phiên bản nội dung**. Đây là nền tảng để dùng lại playbook, role, collection, inventory, Jinja2 và Ansible Vault một cách nhất quán trên nhiều môi trường.

Sau bài học, bạn có thể tạo Project dùng Git, đồng bộ nội dung an toàn, chọn chiến lược branch/tag/commit, quản lý dependency của collection/role và Execution Environment, liên kết Project với Job Template, đồng thời truy vết chính xác revision đã được sử dụng khi chạy job.

## 1. Project không phải là Job Template

Trong AWX/Controller, **Project** biểu thị một nguồn nội dung tự động hóa Ansible. Nội dung có thể đến từ Git và được Controller lấy về thông qua bước **Project Update/SCM Sync**. Sau khi đồng bộ thành công, Controller có thể tìm các playbook trong thư mục Project để Job Template tham chiếu.

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Project** | Kết nối và cập nhật nội dung nguồn | Git repo `platform/ansible-config` |
| **Inventory** | Xác định host, group và biến inventory | Nhóm `web` của staging |
| **Credential** | Cấp quyền cho Git, SSH/WinRM, Vault hoặc dịch vụ bên ngoài | SCM SSH key, Machine credential, Vault credential |
| **Execution Environment (EE)** | Cung cấp Ansible, Python, thư viện và collection được đóng gói | Image chạy các job cấu hình Linux |
| **Job Template** | Liên kết Project + playbook + inventory + credential và tùy chọn chạy | “Configure staging web” |
| **Job** | Một lần thực thi cụ thể của Job Template | Job #1042, kết quả thành công/thất bại |

```mermaid
flowchart TD
    G["Git repository"] --> P["Project: SCM Sync"]
    P --> S["Nội dung playbook tại một revision"]
    S --> T["Job Template"]
    I["Inventory"] --> T
    C["Machine/Vault credentials"] --> T
    E["Execution Environment"] --> T
    T --> J["Job thực thi"]
    J --> R["Task events, recap và SCM revision"]
```

**Phân biệt hai sự kiện:** Project sync chỉ **lấy và chuẩn bị nội dung Ansible**; nó không tự chạy các task cấu hình trên host. Job launch mới là lúc playbook được thực thi với inventory và credential đã chọn.

Ví dụ khi thay `roles/webapp/tasks/main.yml` trên Git, AWX chưa chắc sử dụng nội dung mới cho đến khi Project được đồng bộ. Ngược lại, Project được đồng bộ không có nghĩa host đã được cập nhật.

## 2. Cấu trúc kho Git phục vụ AWX/Controller

Một repo Ansible dễ dùng cho Controller nên chứa playbook ở vị trí rõ ràng, role nội bộ theo chuẩn Ansible, mô tả dependency và tài liệu hướng dẫn vận hành.

```text
ansible-config/
├── README.md
├── ansible.cfg
├── playbooks/
│   ├── configure-web.yml
│   └── verify-web.yml
├── roles/
│   ├── web_config/
│   │   ├── defaults/
│   │   │   └── main.yml
│   │   ├── tasks/
│   │   │   └── main.yml
│   │   └── templates/
│   │       └── web.conf.j2
│   └── requirements.yml
├── collections/
│   └── requirements.yml
└── inventories/
    ├── staging/
    │   └── hosts.yml
    └── production/
        └── hosts.yml
```

Trong thực tế, AWX Inventory cũng có thể được tạo hoặc đồng bộ riêng qua Inventory Source. **Project Git không tự động biến mọi tệp `inventories/` trong repository thành Inventory của AWX.** Người quản trị phải chọn nguồn inventory, cấu hình import/sync nếu cần và gắn Inventory đúng vào Job Template.

Không nên lưu mật khẩu, token hoặc khóa SSH riêng trong repo. Biến không nhạy cảm có thể ở `group_vars`/`host_vars`; bí mật nên do Vault/secret manager hoặc Credential của Controller cung cấp, theo chính sách và nhu cầu của playbook.

### 2.1. Playbook và role dùng chung

Ví dụ một playbook cấu hình file của ứng dụng demo trên nhóm Linux `web`:

**`playbooks/configure-web.yml`**

```yaml
---
- name: Tạo cấu hình web thống nhất
  hosts: web
  become: true
  gather_facts: false

  roles:
    - role: web_config
```

**`roles/web_config/defaults/main.yml`**

```yaml
---
web_config_dir: /etc/demo-web
web_listen_port: 8080
web_log_level: info
```

**`roles/web_config/tasks/main.yml`**

```yaml
---
- name: Kiểm tra cổng được khai báo hợp lệ
  ansible.builtin.assert:
    that:
      - web_listen_port | int >= 1
      - web_listen_port | int <= 65535
    fail_msg: "web_listen_port phải trong khoảng 1..65535"

- name: Bảo đảm thư mục cấu hình tồn tại
  ansible.builtin.file:
    path: "{{ web_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render cấu hình ứng dụng
  ansible.builtin.template:
    src: web.conf.j2
    dest: "{{ web_config_dir }}/web.conf"
    owner: root
    group: root
    mode: "0644"
```

**`roles/web_config/templates/web.conf.j2`**

```jinja2
listen_port = {{ web_listen_port }}
log_level = {{ web_log_level }}
```

Role trên **chỉ tạo file cấu hình**; chưa cài hoặc bật một dịch vụ demo thật. Điều này giúp ví dụ tập trung vào cách Project quản lý mã, không ngầm giả định có service tồn tại. Khi triển khai sản phẩm thật, bổ sung package, service, handler, health check và phương án rollback phù hợp.

Trước khi đưa playbook vào AWX, có thể chạy kiểm tra cú pháp từ repository đã checkout:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check
```

Để thực sự chạy trên host, phải có inventory với group `web`, đường kết nối và quyền `become` thích hợp. Không thử trên production trước khi kiểm thử staging.

## 3. Các thông tin cần chuẩn bị trước khi tạo Project

Trước khi nhấn tạo Project trong AWX/Controller, hãy xác nhận:

1. **Kho Git:** URL đúng, có quyền truy cập từ Controller và nội dung là một repository Ansible hợp lệ.
2. **Tổ chức (Organization):** Project được gắn vào tổ chức đã chọn và tuân theo quyền quản trị của tổ chức.
3. **Nguồn Git:** branch/tag/commit dự định dùng, nhánh được bảo vệ và quy trình review trước khi merge.
4. **SCM Credential:** nếu repo private, có tài khoản hoặc khóa **chỉ đọc** phù hợp; URL không nhúng password/token.
5. **Kết nối:** Controller có DNS, route, TLS/SSH host-key trust tới Git server.
6. **Execution Environment:** đã chọn/cung cấp image tương thích với Ansible và các module cần thiết.
7. **Dependency bên ngoài:** collection, role, Python package và nguồn Automation Hub/Galaxy phải có phiên bản được quản lý.
8. **Inventory/Credential đích:** tách khỏi credential chỉ để tải Git; xác định môi trường lab/staging trước khi launch job.

Ví dụ URL Git của một repo nội bộ:

```text
https://git.example.invalid/platform/ansible-config.git
```

Địa chỉ `example.invalid` là placeholder, không phải dịch vụ thực. Với SSH có thể dùng dạng `git@git.example.invalid:platform/ansible-config.git`. Phương thức xác thực SCM Credential cần khớp với loại URL và chính sách Git server.

**Không tắt kiểm tra chứng chỉ TLS hoặc host key chỉ để sync nhanh.** Nếu Controller không tin CA nội bộ hoặc SSH host key, hãy thiết lập trust đúng cách qua cơ chế được nền tảng hỗ trợ.

## 4. Liên kết Project với Git trong giao diện AWX/Controller

Tên menu có thể khác nhau theo phiên bản AWX/Automation Controller và quyền người dùng. Luồng thao tác phổ biến là:

1. Vào mục **Projects** thuộc tài nguyên tự động hóa và chọn **Add/Create**.
2. Điền **Name** rõ nghĩa, ví dụ `platform-ansible-config`, và chọn **Organization**.
3. Đặt **Source Control Type = Git**.
4. Nhập **Source Control URL** của kho Git.
5. Chọn **Source Control Credential** nếu repo yêu cầu xác thực.
6. Nhập **Source Control Branch/Tag/Commit**, ví dụ `main` cho dự án thử hoặc một Git revision đã chốt.
7. Chọn chính sách cập nhật như **Update Revision on Launch**, **Clean**, **Delete on Update**, **Update Cache Timeout** nếu hệ thống/phiên bản hỗ trợ và đúng nhu cầu.
8. Lưu Project, thực hiện **Sync** rồi kiểm tra trạng thái cập nhật.

```mermaid
flowchart TD
    A["Tạo Project"] --> B["Git URL + credential + ref"]
    B --> C["Save"]
    C --> D["SCM Update/Sync"]
    D --> E{"Sync successful?"}
    E -- "Không" --> F["Kiểm tra log, quyền và kết nối"]
    F --> B
    E -- "Có" --> G["Ghi nhận SCM revision"]
    G --> H["Dùng Project trong Job Template"]
```

Sau Sync, nên kiểm tra Project Update có trạng thái thành công, danh sách playbook mà Controller nhận diện và **SCM revision thực tế**. Đừng coi việc điền `SCM Branch: main` là bằng chứng rằng Controller đã tải commit mới nhất.

### 4.1. Tác dụng của các tùy chọn sync

| Tùy chọn thường gặp | Ý nghĩa vận hành | Điểm cần lưu ý |
| --- | --- | --- |
| **SCM Branch/Tag/Commit** | Chọn ref Git để lấy nội dung | Branch có thể di chuyển; tag cũng có thể bị đổi nếu không bảo vệ |
| **Update Revision on Launch** | Yêu cầu kiểm tra/cập nhật revision khi có job launch | Phụ thuộc tùy chọn cache và cơ chế scheduling phiên bản |
| **Update Cache Timeout** | Hạn chế cập nhật SCM quá thường xuyên | Job có thể dùng revision đã sync gần nhất trong thời hạn cache |
| **Clean** | Dọn thay đổi/file cục bộ của workspace SCM theo cơ chế của Controller | Không dùng workspace Project như nơi lưu dữ liệu làm việc |
| **Delete on Update** | Tạo lại workspace SCM trong bước cập nhật theo chính sách | Có thể tăng thời gian tải và ảnh hưởng file sinh ngoài Git |
| **Track Submodules** | Lấy submodule khi repo có phụ thuộc Git dạng submodule | Submodule private cần credential và quyền riêng |
| **Allow Branch Override** | Cho phép một số job/template chọn ref khác ref mặc định | Có rủi ro chạy nhánh chưa kiểm duyệt nếu quyền quá rộng |

Tên và sự hiện diện của các tùy chọn thay đổi theo phiên bản sản phẩm. Hãy kiểm tra thông tin hướng dẫn trong chính Controller đang dùng, nhất là các tùy chọn tác động đến revision được chọn trước job.

**Quan trọng:** “Update Revision on Launch” không phải lời hứa rằng mọi lần chạy đều lấy cùng một commit. Ngược lại, nếu ref là branch và có commit mới, các lần chạy cách nhau có thể sử dụng mã khác. Cần ghi nhận **revision đã dùng cho từng job** và áp dụng chiến lược pin phù hợp.

## 5. Branch, tag và commit SHA: chọn gì cho từng môi trường?

Một Project có thể được đặt theo **nhánh di chuyển**, **tag phát hành** hoặc **commit cụ thể**. Mỗi cách đánh đổi giữa cập nhật thuận tiện và khả năng tái lập chính xác.

| Git ref | Đặc điểm | Mức ổn định | Nhu cầu kiểm soát |
| --- | --- | --- | --- |
| `main` hoặc `develop` | Nhánh trỏ tới commit mới sau mỗi merge | Có thể thay đổi | Review/CI, quan sát revision sau sync |
| `release/1.4` | Nhánh phát hành cho bản ổn định | Vẫn có thể thay đổi | Quy trình cherry-pick và phân quyền |
| `v1.4.2` | Tag chỉ một mốc phát hành theo quy ước | Ổn định nếu được bảo vệ | Cấm/kiểm soát di chuyển tag |
| Full commit SHA | Chọn snapshot mã cụ thể | Rất rõ về mặt mã nguồn | Lưu và đối chiếu commit, giữ object còn truy cập được |

Ví dụ:

```text
develop ------------ A -- B -- C
main --------------- A ------ D
release/1.4 -------- A -- R1 -- R2
tag v1.4.2 -------------------- R2
commit 4f9b... ---------------- R2
```

**Gợi ý sử dụng:**

- **Development:** một branch được review giúp thử thay đổi liên tục.
- **Staging:** release branch hoặc commit đã qua CI giúp xác nhận ứng viên phát hành.
- **Production:** commit SHA hoặc tag bất biến đã được phê duyệt giúp tái lập và rollback có căn cứ.

Đây là nguyên tắc quản trị, không phải bắt buộc mọi Controller đều phải có ba Project khác nhau. Có thể dùng một repo với nhiều Project hoặc Job Template, nhưng cần quản lý **ref + quyền override + môi trường** rõ ràng.

### 5.1. Pin revision không giống pin toàn bộ dependency

Ngay cả khi pin Project ở một commit, lần chạy vẫn có thể khác nếu:

- `collections/requirements.yml` dùng khoảng version rộng hoặc nguồn phụ thuộc thay đổi.
- Role bên ngoài Git dùng một branch thay vì commit bất biến.
- Execution Environment trỏ tới image tag có thể thay đổi.
- Dịch vụ cloud, package repository hoặc inventory động thay đổi.
- Biến `-e`, Vault secret hoặc dữ liệu qua API thay đổi theo thời gian.

Vì vậy, **Git revision là điều kiện cần nhưng chưa đủ** để tái lập chính xác kết quả tự động hóa.

## 6. Nguồn Git phải có quy trình thay đổi

Để Project lấy mã có thể tin cậy, repository nên có:

- Branch protection, review và CI trước khi merge vào nhánh được dùng cho triển khai.
- Chính sách quản lý tag/release và không tự ý di chuyển tag phát hành.
- Kiểm tra syntax, lint, test, mã độc/secret và dependency phù hợp.
- Commit message, PR/change request và changelog để diễn giải thay đổi.
- Giới hạn quyền: developer có thể sửa qua PR nhưng không tự động có quyền chạy production.

Ví dụ một luồng thay đổi:

```mermaid
flowchart LR
    A["Commit trên nhánh tính năng"] --> B["Pull request"]
    B --> C["Review + CI"]
    C --> D["Merge / release tag"]
    D --> E["AWX Project Sync"]
    E --> F["Job Template staging"]
    F --> G["Health/approval"]
    G --> H["Job production với ref đã duyệt"]
```

Việc một tài khoản có quyền **cập nhật Git** không có nghĩa tài khoản đó phải có quyền **sửa Job Template, gắn Machine Credential hoặc launch production**. Tách quyền hạn giúp tránh việc sửa playbook rồi tự dùng credential cấp cao để thực thi không qua xét duyệt.

## 7. Phân biệt Git SCM Credential và Credential chạy trên host

Hai loại xác thực thường bị nhầm:

| Credential | Dùng ở giai đoạn | Quyền tối thiểu |
| --- | --- | --- |
| **Source Control Credential** | Project sync lấy Git repository | Đọc repo và các submodule cần thiết |
| **Machine Credential** | Job kết nối SSH/WinRM tới host đích | Chỉ phạm vi máy, tài khoản và quyền cần thiết |
| **Vault Credential** | Job giải mã Ansible Vault khi cần | Chỉ bí mật phù hợp môi trường |
| **Galaxy/Automation Hub Credential** | Tải dependency collection từ kho private | Chỉ đọc gói được cho phép |
| **Cloud/API Credential** | Inventory sync hoặc module dùng cloud API | Chỉ quyền đọc/tác động cần thiết |

Ví dụ một repo private dùng Git SSH:

```text
Project SCM URL: git@git.example.invalid:platform/ansible-config.git
Project SCM Credential: credential Git chỉ đọc
Job Machine Credential: credential SSH tới VM staging
Job Vault Credential: credential dùng cho secret staging
```

Không dùng khóa SSH quản trị production làm khóa tải Git. Khi credential được lưu trong Controller, cần dùng chức năng Credential của nền tảng, RBAC và secret encryption/manager phù hợp; không chép private key vào git hay extra vars.

Một số bản phát hành hỗ trợ liên kết secret manager bên ngoài. Cách cấp và xoay vòng credential phụ thuộc phiên bản và chính sách tổ chức; điều cốt lõi là **không đặt secret trong URL hoặc file yêu cầu dependency**.

## 8. Collection và role phụ thuộc vào Project được quản lý thế nào?

Khi playbook dùng module của collection bên ngoài, file Git chính là nơi khai báo **phiên bản yêu cầu**. Một số bản AWX/Automation Controller hỗ trợ tải role và collection theo file requirements được bố trí đúng trong Project, nếu chức năng tự tải dependency đã được bật và môi trường có thể truy cập nguồn gói.

Hai đường dẫn quen thuộc:

```text
ansible-config/
├── collections/
│   └── requirements.yml
└── roles/
    └── requirements.yml
```

### 8.1. Khóa phiên bản collection

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: acme.platform
    version: "==1.3.0"
```

Ví dụ giả định tổ chức đã phát hành collection nội bộ `acme.platform` phiên bản `1.3.0` và đặt nó trong Automation Hub có quyền đọc. Trong môi trường thật, tên và phiên bản phải được thay bằng gói tồn tại và đã được kiểm thử.

Dùng khoảng version như `>=1.3.0,<2.0.0` cho phép trình cài chọn bản mới hơn tại lần sync sau. Với một pipeline cần tái lập, **chốt phiên bản chính xác** là lựa chọn an toàn hơn, và giữ artifact bất biến ở kho nội bộ.

Cần lưu ý:

- Controller phải được cấu hình nguồn Galaxy/Automation Hub thích hợp và credential đọc gói nếu private.
- Chức năng tải collection theo `requirements.yml` có thể phụ thuộc cài đặt của Controller và phiên bản.
- Một Project sync báo thành công không tự bảo đảm mọi library Python hoặc executable hệ điều hành mà plugin cần đã có.
- Nếu một collection có dependency khác, phải xác nhận resolver và nguồn kho có đủ phiên bản được phép.

### 8.2. Khóa role bên ngoài collection

**`roles/requirements.yml`**

```yaml
---
roles:
  - name: baseline
    src: https://git.example.invalid/platform/ansible-role-baseline.git
    scm: git
    version: v2.4.0
```

URL là minh họa. `v2.4.0` là tag của repository role và có thể bị di chuyển nếu kho không bảo vệ tag. Với yêu cầu bất biến nghiêm ngặt, nên dùng commit SHA hoặc artifact version đã được xác minh. Role nằm trong collection như `acme.platform.os_baseline` được quản lý qua **version collection**, không cần khai thêm cùng role đó trong `roles/requirements.yml`.

**SCM Credential của Project không nhất thiết dùng được để lấy mọi Git role hoặc submodule private khác.** Hãy kiểm tra cách hệ thống cấp quyền cho các dependency riêng, tránh nhúng token trong `src`.

### 8.3. Tải dependency có tương đương chạy playbook không?

Không. Việc Project sync và tải collection/role chỉ **chuẩn bị mã và plugin**. Execution Environment phải có runtime phù hợp; Job Template vẫn cần inventory, machine credential, playbook và quyền launch.

Khi một dependency không có trên runner hoặc không nằm trong collection path mà job sử dụng, task có thể báo **couldn't resolve module/action** hoặc không tìm thấy role mặc dù Project sync đã hoàn thành. Kiểm tra cả **đường cài dependency, image EE và phiên bản Ansible Core**.

## 9. Execution Environment và khả năng tái lập phiên bản

Trong AWX/Controller hiện đại, job thường chạy bên trong một **Execution Environment (EE)** — container image chứa môi trường Python/Ansible và có thể gồm collections, SDK, hệ thống thư viện và các công cụ cần thiết.

Giả sử Project `ansible-config` được chốt tại commit `abc123...`. Hai job vẫn có thể hoạt động khác nhau khi EE khác:

| Job | Project revision | EE image | Khả năng khác biệt |
| --- | --- | --- | --- |
| A | Cùng commit X | Image chứa Ansible Core phiên bản A | Parser, plugin, dependency có thể khác |
| B | Cùng commit X | Image chứa Ansible Core phiên bản B | Hành vi module hoặc thư viện có thể thay đổi |

Các biến như `ansible-core`, Python, `pywinrm`, cloud SDK và collection version cần được kiểm soát trong môi trường chạy thực tế.

Một khuyến nghị là **xây dựng EE được kiểm thử, phát hành với tag/digest rõ ràng, và chốt EE trong Job Template**. Khi yêu cầu tái lập cao, lưu **image digest** thay vì chỉ tag có thể trỏ sang nội dung khác.

Cần phân biệt:

- **Project Git revision:** định danh nội dung playbook, role và các file requirements tại thời điểm sync.
- **Execution Environment version/digest:** định danh runtime và dependency đóng trong image.
- **Dependency được tải lúc Project Update:** các collection/role có thể nằm ở vị trí do Controller quản lý tùy cấu hình, không nhất thiết thuộc image EE.
- **Inventory và Credential:** xác định máy, biến và quyền nhưng không nằm hoàn toàn trong Git revision.

**Bản requirements chỉ khai báo phiên bản yêu cầu.** Muốn xác định phiên bản thật của job, hãy xem job metadata và môi trường runtime tương ứng; đừng lấy kết quả `ansible-galaxy collection list` ở laptop làm bằng chứng cho job chạy trong Controller.

## 10. Tạo Job Template sử dụng Project Git

Khi Project đã sync thành công và playbook xuất hiện, bạn có thể tạo Job Template, theo luồng phổ biến:

1. Vào **Templates** và chọn tạo **Job Template**.
2. Đặt tên rõ phạm vi, ví dụ `configure-web-staging`.
3. Chọn **Job Type** phù hợp, thường là **Run** khi muốn áp dụng thay đổi hoặc **Check** nếu muốn mô phỏng trong phạm vi module hỗ trợ.
4. Chọn **Project** vừa đồng bộ từ Git.
5. Chọn **Playbook** từ danh sách nội dung của Project, ví dụ `playbooks/configure-web.yml`.
6. Chọn **Inventory** chứa nhóm `web` và máy staging.
7. Chọn **Execution Environment** đã được duyệt.
8. Gắn **Machine Credential** và **Vault Credential** nếu playbook cần.
9. Chỉ định **Limit**, **Job Tags**, timeout hoặc các tùy chọn launch khác nếu thật sự cần.
10. Lưu và kiểm tra cấu hình, sau đó launch trên phạm vi thử nghiệm được phép.

Ví dụ mục tiêu Job Template:

```text
Name:          configure-web-staging
Project:       platform-ansible-config
Playbook:      playbooks/configure-web.yml
Inventory:     staging-linux
Credential:    staging-ssh
Vault:         staging-vault (nếu playbook dùng)
EE:            ansible-ee-approved
Limit:         staging-web-canary
Job Type:      Check / Run theo giai đoạn
```

**Job Type = Check** không bảo đảm tuyệt đối không có tác động: một số module không hỗ trợ đầy đủ check mode, tác vụ bị cấu hình `check_mode: false` hoặc hành vi plugin đặc biệt có thể khác mong đợi. Hãy kiểm tra playbook và dùng staging trước khi chạy trên production.

### 10.1. Project URL không phải Inventory

Một sai lầm phổ biến là tạo Project từ Git có tệp `inventories/staging/hosts.yml` rồi cho rằng Job Template đã có Inventory tương ứng. Controller cần **một đối tượng Inventory** được cấu hình hoặc đồng bộ độc lập. Cùng một Project có thể dùng cho nhiều Inventory khi playbook được thiết kế dùng chung và chỉ dữ liệu môi trường khác nhau.

### 10.2. Thận trọng với “Prompt on Launch” và branch override

Khi Job Template cho phép người launch tùy ý nhập **SCM branch, extra vars, inventory hoặc credential**, người đó có thể thay đổi đáng kể nội dung và phạm vi job. Chỉ bật những prompt mà quy trình cần.

Đặc biệt, **Allow Branch Override** ở Project kết hợp với tùy chọn override/SCM Branch của Job Template (nếu phiên bản hỗ trợ) có thể cho phép chạy code trên nhánh chưa review. Không dùng tính năng này với credential production có quyền cao nếu thiếu RBAC và phê duyệt phù hợp.

## 11. Đồng bộ Project và điều kiện “mã mới nhất”

Các khái niệm cần phân biệt:

- **Remote branch HEAD:** commit mới nhất của branch tại Git server ở một thời điểm.
- **Project SCM revision:** commit mà Project đã đồng bộ thành công và đang tham chiếu.
- **Job SCM revision:** commit thực tế được sử dụng hoặc ghi nhận cho lần chạy cụ thể.
- **Job Template:** cấu hình gọi playbook; bản thân nó không thay thế lịch sử revision của từng Job.

Giả sử:

```text
10:00: Git main -> commit A
10:05: Project sync thành công -> revision A
10:10: Git main -> commit B
10:12: Job chạy nhưng Project không sync -> có thể vẫn dùng A
10:20: Project sync thành công -> revision B
10:25: Job tiếp theo -> có thể dùng B
```

Ví dụ này thể hiện rủi ro khi nhánh Git di chuyển và Controller dùng bản đã sync. Cụ thể job có cập nhật trước launch hay không phụ thuộc **Project settings, cache timeout, cách job yêu cầu ref và trạng thái sync**. Vì vậy, khi yêu cầu tái lập hoặc audit, phải đọc **revision của job**, không chỉ nhìn branch tên `main`.

### 11.1. Khi bật Update Revision on Launch

Tùy chọn này giúp job request kiểm tra/cập nhật SCM trước khi chạy theo quy tắc Controller. Tuy nhiên, **Update Cache Timeout** có thể cho phép tái sử dụng kết quả sync gần đây; không mặc định mỗi launch luôn là một `git fetch` mới nhất.

Nếu cập nhật Git thất bại, không nên âm thầm coi job đã dùng nội dung mới. Hãy kiểm tra Project Update, error log, revision và chính sách điều phối của Controller, vì hành vi fail/sử dụng bản cũ có thể phụ thuộc luồng và phiên bản. Với môi trường cần kiểm soát, quy trình nên chặn triển khai khi không xác nhận được ref đã duyệt.

### 11.2. Không chỉnh file trực tiếp trong workspace Project

Workspace được Controller quản lý có thể bị reset khi clean, delete/update hoặc mỗi lần sync. Nếu sửa file playbook trực tiếp trong workspace để “chữa cháy”, thay đổi có thể biến mất, không có commit để review và không truy vết được bản đã chạy.

Hãy sửa nội dung trong Git qua PR hoặc quy trình hotfix được phê duyệt, gắn release/commit và yêu cầu Project sync lại theo đúng ref.

## 12. Kiểm tra Project và revision qua API

Bên cạnh giao diện, nhiều phiên bản AWX/Controller cung cấp REST API dưới đường dẫn `/api/v2/`. API hỗ trợ đọc metadata để đối chiếu phiên bản đang dùng; path và schema cụ thể cần kiểm tra trên Controller được triển khai.

Ví dụ *chỉ đọc* metadata Project ID `42` bằng `curl` và `jq` trên máy quản trị có quyền:

```bash
# AWX_BASE_URL và AWX_TOKEN được cấp từ môi trường an toàn.
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_BASE_URL/api/v2/projects/42/" \
  | jq '{id, name, scm_type, scm_branch, scm_revision, status}'
```

Đầu ra logic minh họa:

```json
{
  "id": 42,
  "name": "platform-ansible-config",
  "scm_type": "git",
  "scm_branch": "main",
  "scm_revision": "0123456789abcdef0123456789abcdef01234567",
  "status": "successful"
}
```

Số ID và commit chỉ là ví dụ. Không lưu token trong lịch sử shell, URL query hoặc log CI; dùng credential store phù hợp.

Để xem job cụ thể, tùy phiên bản có endpoint:

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_BASE_URL/api/v2/jobs/1042/" \
  | jq '{id, status, project, inventory, job_template, scm_revision}'
```

Đối chiếu thông tin này với run ID, playbook, EE, inventory, credential (chỉ tên/ID được phép hiển thị) và các task events của Job. **Không lấy field mẫu làm hợp đồng API bất biến**: phiên bản có thể thay đổi field hoặc quyền hiển thị.

### 12.1. Kích hoạt Project Update qua API

Khi có yêu cầu tự động hóa việc đồng bộ, REST API thường cung cấp action cho Project Update, ví dụ:

```bash
# Thao tác này yêu cầu quyền cập nhật Project, chỉ chạy khi được phép.
curl -fsS -X POST \
  -H "Authorization: Bearer $AWX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}' \
  "$AWX_BASE_URL/api/v2/projects/42/update/"
```

Lệnh POST **có tác động**: yêu cầu Controller khởi chạy một Project Update. Kết quả nhận được không đồng nghĩa sync đã hoàn tất; cần theo dõi trạng thái Project Update/job liên quan và xác nhận revision thành công trước khi triển khai.

Không chạy API cập nhật trên production chỉ để thử lệnh. Dùng Project lab hoặc staging và quyền giới hạn.

## 13. Ghi bằng chứng lần chạy để truy vết mã nguồn

Một bản ghi triển khai hữu ích nên nối được:

```text
Git repository + commit SHA
      |
      v
Project + SCM Update ID
      |
      v
Job Template + Job ID
      |
      +--> Inventory / limit / host scope
      +--> Execution Environment image digest
      +--> Collection/role versions
      +--> Credentials (metadata, không có secret)
      |
      v
Task events / recap / health check
```

Những thông tin quan trọng:

| Dữ liệu | Mục đích |
| --- | --- |
| Repo URL và **SCM revision** | Biết chính xác nội dung playbook/role được dùng |
| Project Update status, thời gian | Chứng minh revision đã được sync và nhận diện lỗi |
| Job Template/Job ID | Liên kết lần thực thi với cấu hình launch |
| Inventory và `limit` | Xác định host chịu ảnh hưởng |
| EE image identifier/digest | Biết runtime và dependency của job |
| Collections/roles đã cài | Truy vết module và plugin bên ngoài |
| Job result, changed/failed/skipped | Xác định tác vụ và host có thay đổi |
| Health/readiness result | Xác nhận ứng dụng/host sẵn sàng ngoài kết quả playbook |
| Người phê duyệt/change request | Căn cứ vận hành, nếu quy trình có yêu cầu |

Bằng chứng **không nên** chứa token, Vault password, SSH private key, toàn bộ inventory vars nhạy cảm hoặc diff có secret. Hệ thống job event có thể lưu thông tin host, tên biến và lỗi nội bộ; cần áp dụng RBAC và thời hạn lưu theo chính sách.

Một mã commit chỉ chứng minh nội dung Git; nếu collection cài theo khoảng version hoặc EE tag trôi, cần thêm manifest phiên bản thực tế và artifact digest.

## 14. Những yếu tố có thể gây sai khác dù cùng commit

Giả sử hai job đều dùng Project revision `012345...` nhưng kết quả khác nhau. Những yếu tố cần kiểm tra:

1. **Inventory/host vars:** staging và production có các giá trị cấu hình khác nhau, hoặc host thuộc nhiều group có biến ưu tiên khác nhau.
2. **Extra vars/survey:** job được launch với dữ liệu mới hoặc override giá trị mặc định.
3. **Credential/secret:** Vault, cloud credential hoặc secret manager đã xoay vòng.
4. **Execution Environment:** image tag đã cập nhật hoặc job dùng EE khác.
5. **Collections/roles:** requirements dùng version range hoặc đã resolve về artifact khác.
6. **Package repository:** lệnh `package: state=latest` chọn phiên bản mới tại thời điểm chạy.
7. **Inventory động:** danh sách host thay đổi do autoscaling.
8. **Nguồn API bên ngoài:** lookup/plugin nhận dữ liệu mới.
9. **Trạng thái host ban đầu:** một host có drift, service bị dừng hoặc phiên bản OS khác.
10. **Job tags/limit:** tác vụ và host được chọn không giống lần chạy trước.

Do đó, “chạy lại cùng commit” chỉ là một phần của phép thử idempotence. Muốn đánh giá lượt hai không đổi, cần cố định đủ các đầu vào và kiểm tra thay đổi dự kiến của host.

## 15. Quản lý thay đổi và rollback phiên bản Project

Nếu một bản playbook mới gây lỗi, có thể quay lại commit hoặc tag đã kiểm thử bằng cách cập nhật ref được phép trong Project/Job Template, thực hiện sync và chạy theo quy trình phê duyệt.

Ví dụ chiến lược:

| Môi trường | Nguồn ref đang dùng | Cách xử lý khi lỗi |
| --- | --- | --- |
| Development | `develop` | Sửa code, review và sync lại |
| Staging | `release/1.4` hoặc commit ứng viên | Pin commit trước, thử lại và xác nhận health |
| Production | Commit/tag đã duyệt | Chuyển về revision tốt đã biết, sync, kiểm thử và triển khai theo đợt |

### Các bước rollback có kiểm soát

1. Xác định Job ID phát sinh lỗi và **SCM revision** thực tế.
2. Tìm một revision trước đó đã thành công với cùng môi trường hoặc bài kiểm thử phù hợp.
3. Kiểm tra dependency của revision cũ: EE, collection, role, artifact ứng dụng còn sẵn không?
4. Thay ref tới commit/tag được phê duyệt trong phạm vi cho phép; sync và xác nhận revision.
5. Chạy syntax-check, check/diff và thử trên canary/staging thích hợp.
6. Triển khai theo batch và quan sát health.
7. Ghi lại Job ID mới, kết quả kiểm tra và mối liên hệ tới lần rollback.

**Quan trọng:** rollback mã Ansible **không tự động hoàn nguyên trạng thái máy hoặc dữ liệu**. Nếu playbook đã thay đổi database schema, xóa file hay thay quyền, cần backup và kế hoạch phục hồi riêng. Nếu một bản phát hành đã dùng secret mới, chạy mã cũ có thể không tương thích. Không chỉ đổi branch về bản cũ rồi kết luận hệ thống chắc chắn được khôi phục.

### Có nên cho phép job override branch production?

Có thể đáp ứng tình huống hotfix, nhưng rủi ro cao nếu người dùng tùy ý nhập ref. Mô hình an toàn hơn thường là **production Job Template gắn ref đã phê duyệt**, có change approval, và sử dụng quy trình release/rollback riêng, được ghi audit. Tính năng override chỉ nên cấp cho vai trò cần thiết.

## 16. Đồng bộ theo lịch hoặc webhook

Với repo cập nhật thường xuyên, một số hệ thống Controller có thể hỗ trợ:

- **Schedule:** đồng bộ Project theo lịch hoặc chạy Job Template có điều kiện.
- **Update on Launch:** yêu cầu cập nhật Project trước khi job.
- **Webhook/integration:** Git server kích hoạt quy trình cập nhật/chạy khi có sự kiện, tùy tính năng của Controller và cấu hình.

Ba cơ chế có mức độ tự động khác nhau. **Tự động sync không đồng nghĩa tự động apply production.** Có thể cho staging nhận commit mới nhanh, trong khi production yêu cầu release tag/commit đã kiểm tra và phê duyệt.

Với webhook, cần xác nhận nguồn sự kiện, chữ ký/secret webhook, quyền và nhánh được chấp nhận. Không mở endpoint webhook để mọi bên ngoài có thể kích hoạt job dùng credential nhạy cảm. Đừng giả định webhook đã đồng bộ xong rồi launch dùng revision vừa push nếu chưa kiểm tra thứ tự điều phối.

## 17. Lỗi thường gặp khi Project kết nối Git

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Project sync báo authentication failed | URL private repo nhưng chưa có SCM Credential đúng | Kiểm tra URL, quyền đọc, loại credential và secret |
| Git báo host key verification failed | Controller chưa tin SSH host key | Đăng ký host key đúng, không tắt kiểm tra hàng loạt |
| Git HTTPS báo certificate verify failed | CA nội bộ chưa được trust | Cấu hình CA trust đúng cho môi trường Controller |
| Sync báo repository/branch not found | URL hoặc SCM Branch/Tag/Commit sai | Kiểm tra ref tồn tại và quyền đọc Git |
| Project sync thành công nhưng không thấy playbook | Playbook không nằm trong cấu trúc được Controller nhận diện hoặc lỗi định dạng | Kiểm tra repo, file YAML và danh sách playbook sau sync |
| Job chạy playbook cũ | Chưa sync, cache timeout, hoặc job gắn ref khác | So sánh remote HEAD, Project revision và Job SCM revision |
| Job báo không tìm thấy role | Thiếu role trong repo, requirements sai hoặc không tải dependency | Kiểm tra role name, file `roles/requirements.yml`, cấu hình download và EE |
| Job báo không tìm thấy module collection | Collection không được cài/không tìm đúng path hoặc không tương thích | Kiểm tra `collections/requirements.yml`, Automation Hub, EE và version |
| Tự động tải private dependency thất bại | Credential repo chính không có quyền đối với nguồn phụ thuộc | Cấp credential riêng theo chính sách, hạn chế quyền đọc |
| Hai job cùng ref nhưng hành vi khác | EE khác, inventory/secret khác hoặc phụ thuộc không pin | Đối chiếu job metadata và phiên bản thực tế |
| SCM override chạy nhánh không kiểm duyệt | Mở Allow Branch Override/prompt quá rộng | Giới hạn quyền, ref được phép và quy trình phê duyệt |
| Tag production thay đổi âm thầm | Tag bị force-move hoặc quản lý release lỏng | Bảo vệ tag, pin commit và lưu revision trong bằng chứng |
| Sync chậm hoặc tải quá nhiều nội dung | Repo lớn, submodule, LFS, cache hoặc delete mỗi lần | Giảm nội dung không cần thiết, đánh giá sync settings |
| Secret xuất hiện trong log Project Update | Token nhúng URL hoặc task debug thông tin bí mật | Thu hồi token và chuyển sang Credential/secret store |

### Phương pháp điều tra theo các lớp

Khi một Job thất bại sau lần cập nhật Git, kiểm tra theo thứ tự:

1. **Git:** repo/ref có tồn tại, quyền và TLS/SSH có hợp lệ không?
2. **Project Update:** sync đã thành công, revision nào được tải?
3. **Dependencies:** collections/roles nào được cài, nguồn Hub/Galaxy có sẵn không?
4. **EE:** runtime có version Ansible Core, Python và SDK phù hợp không?
5. **Job Template:** playbook, inventory, credential, limit, survey/extra vars đã đúng chưa?
6. **Target hosts:** kết nối SSH/WinRM, quyền thực thi, facts và trạng thái OS thực tế.
7. **Application:** health/readiness có đạt sau khi Ansible chạy không?

Điều tra theo lớp sẽ nhanh hơn việc bấm Sync hoặc Launch liên tục mà không xác định nguồn lỗi.

## 18. Thực hành trên Project thử nghiệm

**Bài 1 — Tạo repository mẫu.** Tạo cấu trúc ở mục 2, thêm role `web_config`, playbook `configure-web.yml` và một README mô tả biến. Chạy `--syntax-check` từ bản checkout trên môi trường Ansible lab.

**Bài 2 — Liên kết Git.** Với AWX/Controller thử nghiệm đã được cấp quyền, tạo Project kiểu Git trỏ vào repo lab. Nếu private, tạo SCM Credential chỉ đọc. Sync và ghi nhận trạng thái, revision, thời gian cập nhật.

**Bài 3 — Xác minh branch trôi.** Tạo một commit mới trên branch lab, nhưng chưa sync. So sánh remote HEAD với revision của Project. Sync lại và ghi nhận thay đổi. Giải thích vì sao tên branch không đủ để chứng minh revision của job.

**Bài 4 — Pin dependency.** Tạo `collections/requirements.yml` với collection thử nghiệm và version cố định. Khi hệ thống hỗ trợ tải dependency theo Project Update, kiểm tra kết quả. Nếu không, chuẩn bị EE chứa dependency và so sánh cách quản lý phiên bản.

**Bài 5 — Tạo Job Template an toàn.** Chọn Project, playbook, Inventory staging, EE và Machine Credential thử nghiệm. Giới hạn một host lab, dùng Job Type Check khi thích hợp rồi chạy thật sau khi phê duyệt.

**Bài 6 — So sánh Job A và B.** Chạy hai job cùng commit nhưng thử thay một biến không nhạy cảm trong inventory staging. Ghi lại revision, EE, biến khác và kết quả changed/health để thấy khác biệt giữa mã nguồn và đầu vào job.

**Bài 7 — Điều tra role/module missing.** Cố ý tham chiếu một collection không có trong EE/hệ thống phụ thuộc lab. Quan sát lỗi, tìm nguyên nhân ở Project requirements, source Hub, EE hoặc role path và sửa theo cơ chế hỗ trợ.

**Bài 8 — Mô phỏng rollback.** Phát hành hai commit lab; giả lập bản thứ hai có cấu hình không đạt hậu kiểm. Chọn lại revision tốt đã biết, sync, xác nhận Job revision rồi chạy health test. Giải thích giới hạn của rollback đối với trạng thái host/dữ liệu.

### Câu hỏi tự đánh giá

1. Project và Job Template khác nhau như thế nào?
2. Project sync thành công có nghĩa playbook đã chạy trên host chưa?
3. Git branch, release tag và commit SHA khác nhau gì về khả năng tái lập?
4. Vì sao khi chọn `main`, job có thể chạy revision cũ nếu chưa sync?
5. Update Revision on Launch và Update Cache Timeout có thể ảnh hưởng nội dung được dùng ra sao?
6. SCM Credential khác Machine Credential và Vault Credential ở nhiệm vụ nào?
7. File `collections/requirements.yml`, `roles/requirements.yml` và EE image quản lý những phụ thuộc gì?
8. Vì sao cùng Project revision vẫn có thể có kết quả job khác nhau?
9. Allow Branch Override có rủi ro gì nếu dùng với quyền production?
10. Khi rollback Git về commit cũ, điều gì chưa chắc được khôi phục trên host?

## Ghi nhớ

- **Project là nguồn nội dung Ansible**, còn **Job Template liên kết nội dung đó với inventory, EE, credential và điều kiện chạy**.
- **Git ref chỉ là lựa chọn nguồn**; muốn truy vết cần kiểm tra **Project SCM revision** và **Job SCM revision** thật sự.
- **Branch có thể di chuyển**; production nên ưu tiên tag được bảo vệ hoặc commit đã phê duyệt, không tự động đồng nhất “latest” với “đã kiểm thử”.
- **Collections, roles và Execution Environment** có vòng đời phiên bản riêng; pin Git commit chưa đủ để tái lập toàn bộ runtime.
- **RBAC, credential riêng, review Git và log không chứa secret** là điều kiện quan trọng khi kết nối Controller với repository.
- **Sync, kiểm thử, launch, health và rollback** phải là những bước có kiểm soát; quay lại mã cũ không tự bảo đảm khôi phục mọi trạng thái/dữ liệu.
