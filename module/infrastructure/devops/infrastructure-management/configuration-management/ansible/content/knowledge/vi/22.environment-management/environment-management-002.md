# Tách cấu hình dùng chung khỏi khác biệt theo môi trường

Trong quản trị hạ tầng bằng Ansible, cùng một playbook có thể được dùng để cấu hình máy chủ ở **development**, **staging** và **production**. Những môi trường này thường cần cùng một quy trình triển khai: tạo thư mục cấu hình, render template Jinja2, bảo đảm quyền truy cập và quản lý dịch vụ. Tuy nhiên, địa chỉ máy chủ, cổng, endpoint, mức log, số lượng instance và bí mật của từng môi trường lại khác nhau.

Nếu sao chép cả playbook cho từng môi trường, mỗi bản sửa lỗi phải được áp dụng ở nhiều nơi. Nếu hardcode cấu hình production vào role, bản thử nghiệm có thể vô tình chạm tới tài nguyên thật. Cách tổ chức bền vững hơn là **giữ logic tự động hóa và giá trị mặc định dùng chung ở một nơi, đặt dữ liệu đặc thù trong inventory và các tệp biến tương ứng với từng môi trường**.

Bài học thuộc chương **Quản lý môi trường** của module Ansible, gắn với inventory, playbook, roles, biến Jinja2, Vault và quy trình kiểm tra thay đổi trước khi áp dụng trên nhiều máy.

Sau bài học, bạn có thể:

- Phân biệt **logic dùng chung**, **giá trị mặc định** và **giá trị đặc thù** của môi trường.
- Thiết kế inventory riêng cho development, staging và production mà vẫn dùng chung một playbook/role.
- Đặt biến ở `defaults/main.yml`, `group_vars`, `host_vars` hoặc file biến dùng chung đúng mục đích.
- Hiểu mức ưu tiên biến và tránh cấu hình bị ghi đè ngoài ý muốn.
- Bảo vệ bí mật theo môi trường bằng Ansible Vault và triển khai an toàn với `--check`, `--diff`, `--limit`.

## 1. Ba lớp cần tách biệt

Mô hình đơn giản nhất có ba lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ | Vị trí nên đặt |
| --- | --- | --- | --- |
| **Logic dùng chung** | Cần thực hiện những bước gì? | Tạo thư mục, render cấu hình, kiểm tra đầu vào, quản lý service | `roles/`, `playbooks/`, `templates/` |
| **Giá trị mặc định** | Nếu môi trường không quy định khác, chọn gì? | Cổng `8080`, bật metrics, mức log `info` | `roles/<role>/defaults/main.yml` |
| **Khác biệt theo môi trường** | Dev, staging, prod khác nhau ở đâu? | Endpoint, mức log, cổng, tính năng thử nghiệm | `inventories/<env>/group_vars/`, `host_vars/` |

Với dữ liệu bí mật, bổ sung một lớp **bí mật được quản lý riêng** như file được mã hóa bằng Ansible Vault hoặc hệ thống quản lý secret được cho phép. Không đưa mật khẩu và token dạng rõ vào các tệp biến thông thường.

```mermaid
flowchart TD
    P["Một playbook triển khai"] --> R["Role dùng chung"]
    R --> D["defaults: giá trị chuẩn"]
    E{"Chọn inventory"} --> V["development: biến dev"]
    E --> S["staging: biến staging"]
    E --> X["production: biến prod"]
    D --> T["Cấu hình hiệu lực trên từng host"]
    V --> T
    S --> T
    X --> T
    T --> F["Tác vụ Ansible + template Jinja2"]
```

Sơ đồ nói về **nguồn dữ liệu hợp thành cấu hình**, không có nghĩa Ansible tự động cộng mọi dictionary thành một: việc thay thế hay hợp nhất phụ thuộc cách khai báo biến và bộ lọc được sử dụng.

### Nguyên tắc thiết kế

1. Giữ **một định nghĩa duy nhất** cho cùng một thao tác cấu hình.
2. Chỉ khai báo **phần thay đổi thực sự** trong inventory của môi trường.
3. Giá trị bắt buộc của môi trường phải được kiểm tra sớm, không ngầm mặc định sang production.
4. Tên biến nên có phạm vi rõ ràng, ví dụ `webapp_port`, `webapp_public_url` thay vì `port` hoặc `url`.
5. Có lệnh kiểm chứng inventory và bản thay đổi dự kiến trước mỗi lần chạy thật.

## 2. Cấu trúc dự án minh họa

Giả sử tổ chức vận hành ứng dụng `example-webapp` trên ba nhóm máy riêng biệt. Ta sử dụng cùng role `webapp` và cùng playbook `deploy.yml`. Chỉ inventory và nhóm biến của môi trường thay đổi.

```text
ansible-project/
├── ansible.cfg
├── playbooks/
│   └── deploy.yml
├── roles/
│   └── webapp/
│       ├── defaults/
│       │   └── main.yml
│       ├── tasks/
│       │   └── main.yml
│       └── templates/
│           └── app.conf.j2
└── inventories/
    ├── development/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── web/
    │           └── vars.yml
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── web/
    │           └── vars.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── web/
                └── vars.yml
```

Tại gốc dự án, `ansible.cfg` chỉ cấu hình đường dẫn role. Chúng ta **không đặt inventory production làm mặc định**; mỗi lệnh chạy phải nêu rõ inventory đích.

**`ansible.cfg`**

```ini
[defaults]
roles_path = ./roles
```

Chạy lệnh Ansible từ thư mục `ansible-project/` để công cụ tìm đúng `ansible.cfg` và đường dẫn liên quan. Với cấu hình Ansible ở nơi khác hoặc biến môi trường `ANSIBLE_CONFIG`, cần xác nhận tệp cấu hình thực tế đang được dùng.

> Địa chỉ IP và hostname bên dưới là **dữ liệu minh họa** thuộc dải dành cho tài liệu. Bạn phải thay bằng inventory của môi trường lab hoặc hạ tầng được phép quản lý trước khi kết nối.

## 3. Tổ chức inventory riêng cho từng môi trường

Inventory cho biết **Ansible sẽ tác động lên máy nào**. Tách inventory giúp một playbook giống nhau có thể chọn đúng tập máy và biến theo từng môi trường.

**`inventories/development/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        dev-web-01:
          ansible_host: 192.0.2.10
          ansible_user: automation
```

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        stg-web-01:
          ansible_host: 198.51.100.10
          ansible_user: automation
```

**`inventories/production/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        prod-web-01:
          ansible_host: 203.0.113.10
          ansible_user: automation
```

Cả ba inventory đều có nhóm `web`, nên cùng một playbook có `hosts: web` hoạt động trên đúng các host thuộc inventory được chỉ định qua `-i`.

Bảng minh họa:

| Lệnh chọn inventory | Host được chọn | Mục tiêu |
| --- | --- | --- |
| `-i inventories/development/hosts.yml` | `dev-web-01` | Phát triển |
| `-i inventories/staging/hosts.yml` | `stg-web-01` | Kiểm thử tích hợp |
| `-i inventories/production/hosts.yml` | `prod-web-01` | Vận hành thực tế |

Không dùng tên nhóm `production` chung cho cả ba nếu playbook vẫn dự kiến chạy với `hosts: web`. Group nên thể hiện **vai trò máy** (web, database, worker); inventory path thể hiện **môi trường**. Nếu cần nhóm theo cả vai trò và vùng, hãy mô hình hóa rõ trong inventory.

## 4. Đặt cấu hình chung tại role defaults

Role `webapp` chứa các giá trị mặc định phù hợp cho mọi môi trường. Chúng có độ ưu tiên thấp, nhờ vậy biến từ inventory có thể ghi đè khi cần.

**`roles/webapp/defaults/main.yml`**

```yaml
---
webapp_name: example-webapp
webapp_port: 8080
webapp_log_level: info
webapp_metrics_enabled: true
webapp_config_dir: /etc/example-webapp
```

Trong đó:

- `webapp_name` xác định tên ứng dụng trong file cấu hình.
- `webapp_port` là cổng mặc định, có thể được đổi trên development.
- `webapp_log_level` là mức log chuẩn; development có thể cần `debug`.
- `webapp_metrics_enabled` là chính sách chung đã thống nhất.
- `webapp_config_dir` mô tả nơi lưu cấu hình trên host đích.

Đặc biệt, ta **không đặt `webapp_public_url` ở defaults** vì endpoint phải được cung cấp cho từng môi trường. Nếu thiếu, role sẽ báo lỗi ngay từ bước kiểm tra đầu vào.

Đặt giá trị dùng chung trong role defaults phù hợp với các biến thuộc **hợp đồng của role**. Một số giá trị dùng chung cho nhiều role có thể được đặt trong `group_vars/all` hoặc file biến chung riêng; xem mục 9 để tránh nhầm lẫn về mức ưu tiên.

## 5. Chỉ ghi phần khác biệt trong `group_vars`

Ansible tự động tìm các biến liên quan tới một group trong `group_vars` nằm cạnh inventory hoặc trong đường dẫn playbook thích hợp, tùy cơ chế vars plugin đang bật. Khi đặt ở thư mục inventory riêng, mỗi môi trường có cùng tên group `web` nhưng nguồn biến độc lập.

**`inventories/development/group_vars/web/vars.yml`**

```yaml
---
webapp_public_url: https://dev.example.invalid
webapp_port: 8081
webapp_log_level: debug
```

**`inventories/staging/group_vars/web/vars.yml`**

```yaml
---
webapp_public_url: https://staging.example.invalid
webapp_log_level: info
```

**`inventories/production/group_vars/web/vars.yml`**

```yaml
---
webapp_public_url: https://www.example.invalid
webapp_log_level: warning
```

Các URL `example.invalid` là placeholder, không đại diện cho endpoint thực tế.

Quan sát cách Ansible tạo cấu hình hiệu lực:

| Biến | Giá trị chung | Development | Staging | Production |
| --- | --- | --- | --- | --- |
| `webapp_name` | `example-webapp` | Giữ mặc định | Giữ mặc định | Giữ mặc định |
| `webapp_port` | `8080` | **8081** | 8080 | 8080 |
| `webapp_log_level` | `info` | **debug** | info | **warning** |
| `webapp_metrics_enabled` | `true` | true | true | true |
| `webapp_public_url` | Không có mặc định | `dev.example.invalid` | `staging.example.invalid` | `www.example.invalid` |

Mức độ lặp đã giảm: mỗi inventory chỉ khai báo URL riêng và những giá trị thật sự thay đổi. Khi cập nhật tên ứng dụng hoặc chính sách metrics, đội vận hành sửa một chỗ trong role defaults.

**Cần nhớ:** Bảng trên mô tả kết quả khi không có nguồn biến nào có mức ưu tiên cao hơn ghi đè. Nếu playbook truyền `vars` khác hoặc dòng lệnh dùng `-e`, giá trị hiệu lực có thể thay đổi; xem mục 8.

## 6. Dùng một role và một playbook cho mọi môi trường

Các tác vụ của role không chứa nhánh `if dev` / `if prod` chỉ để thay các giá trị vốn có thể truyền qua biến.

**`roles/webapp/tasks/main.yml`**

```yaml
---
- name: Xác minh dữ liệu cấu hình bắt buộc
  ansible.builtin.assert:
    that:
      - webapp_public_url is defined
      - webapp_public_url | default('') | length > 0
      - webapp_port | int >= 1
      - webapp_port | int <= 65535
    fail_msg: "Thiếu URL môi trường hoặc cổng ứng dụng không hợp lệ"

- name: Bảo đảm thư mục cấu hình tồn tại
  ansible.builtin.file:
    path: "{{ webapp_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Tạo cấu hình ứng dụng từ template dùng chung
  ansible.builtin.template:
    src: app.conf.j2
    dest: "{{ webapp_config_dir }}/app.conf"
    owner: root
    group: root
    mode: "0644"
```

**`roles/webapp/templates/app.conf.j2`**

```jinja2
app_name = {{ webapp_name }}
listen_port = {{ webapp_port }}
public_url = {{ webapp_public_url }}
log_level = {{ webapp_log_level }}
metrics_enabled = {{ webapp_metrics_enabled | bool | ternary('true', 'false') }}
```

**`playbooks/deploy.yml`**

```yaml
---
- name: Tạo cấu hình cho nhóm web
  hosts: web
  become: true
  gather_facts: false

  roles:
    - role: webapp
```

Playbook được giữ nguyên dù triển khai ở development, staging hay production. Mỗi host được chọn nhận bộ biến tương ứng với inventory; Jinja2 sẽ render nội dung khác nhau, trong khi logic tạo thư mục và template giống nhau.

Ví dụ phần cấu hình dự kiến cho development:

```ini
app_name = example-webapp
listen_port = 8081
public_url = https://dev.example.invalid
log_level = debug
metrics_enabled = true
```

Với production, các dòng khác biệt sẽ là:

```ini
listen_port = 8080
public_url = https://www.example.invalid
log_level = warning
```

Ví dụ chỉ minh họa việc **tạo file cấu hình**. Chưa có tác vụ cài ứng dụng hoặc bật dịch vụ thực, vì tên service và cú pháp file cấu hình thực tế phụ thuộc phần mềm đang quản lý. Khi thêm dịch vụ thật, nên dùng handler để reload/restart có điều kiện sau khi template thay đổi.

### Vì sao cần kiểm tra dữ liệu ở đầu role?

Một lỗi phổ biến là thiếu `webapp_public_url` trong production. Nếu sử dụng `default('https://dev.example.invalid')` cho biến này, cấu hình production có thể âm thầm trỏ sang dev. `assert` buộc pipeline dừng và thông báo lỗi rõ ràng.

Với biến an toàn để mặc định như `webapp_port`, dùng defaults là hợp lý. Với **endpoint bắt buộc, secret, tên cluster hoặc thông tin định tuyến**, thường nên yêu cầu khai báo tường minh.

## 7. Một playbook, ba cách chạy có kiểm soát

Từ thư mục gốc dự án, bạn có thể kiểm tra inventory mà chưa kết nối đến host:

```bash
# Kiểm tra host mục tiêu trong development
ansible-inventory -i inventories/development/hosts.yml --graph

# Xem biến inventory đã tổng hợp cho host development
ansible-inventory -i inventories/development/hosts.yml --host dev-web-01

# Xem phạm vi production trước khi chạy playbook
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/deploy.yml --list-hosts
```

Lệnh `ansible-inventory --host` cung cấp biến inventory đã được phân giải cho host. Nó **không phải danh sách đầy đủ mọi biến có thể xuất hiện khi playbook chạy**: các biến ở role defaults, một số play vars hoặc giá trị phát sinh khi thực thi chưa chắc xuất hiện ở đây.

Tiếp theo là các bước kiểm tra cú pháp và mô phỏng:

```bash
# Development
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --syntax-check

ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --check --diff

# Production: chỉ mô phỏng trên host đã lựa chọn
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/deploy.yml --check --diff --limit prod-web-01
```

`--syntax-check` kiểm tra khả năng phân tích playbook, không chứng minh máy đích có thể kết nối hoặc tác vụ sẽ thành công. `--check` cố gắng mô phỏng thay đổi; `--diff` cho biết khác biệt đối với module hỗ trợ. Những kiểm tra này vẫn có thể cần kết nối và quyền trên host thật; các IP minh họa ở mục 3 sẽ không kết nối được.

Sau khi thay inventory bằng các host thử nghiệm thật, được cấp quyền và kiểm tra kết quả, lệnh chạy thật trên **development** có thể là:

```bash
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --limit dev-web-01
```

Khi áp dụng nhiều host, có thể thêm `serial` vào play để triển khai từng đợt thay vì tác động lên toàn bộ đội máy cùng lúc:

```yaml
- name: Cấu hình nhóm web theo từng đợt
  hosts: web
  become: true
  gather_facts: false
  serial: 1

  roles:
    - role: webapp
```

`serial: 1` giới hạn số host trong mỗi batch của play, nhưng không thay thế kiểm tra dependency hoặc khả năng sẵn sàng của dịch vụ.

## 8. Hiểu thứ tự ưu tiên biến để tránh ghi đè bất ngờ

Ansible có hệ thống **variable precedence** với nhiều cấp. Đối với bài toán tách môi trường, những quan hệ phổ biến cần nhớ là:

```text
Role defaults (thấp)
    ↓
Inventory group_vars/all
    ↓
Inventory group_vars/<group>
    ↓
Inventory host_vars/<host>
    ↓
Play vars / vars_files và một số loại role vars
    ↓
Extra vars qua -e (rất cao)
```

Đây là **sơ đồ rút gọn**, không phải toàn bộ thứ tự chính thức của Ansible. Một số cấp khác gồm facts, play/block/task vars, include vars, role params và các dạng biến đã đăng ký; quan hệ giữa chúng cần tra bảng ưu tiên đầy đủ khi xử lý tình huống phức tạp.

Trong ví dụ:

- `roles/webapp/defaults/main.yml` cung cấp `webapp_port: 8080`.
- `inventories/development/group_vars/web/vars.yml` khai báo `webapp_port: 8081` nên **development lấy 8081**.
- Nếu `inventories/development/host_vars/dev-web-01.yml` khai báo `webapp_port: 8090`, host đó sẽ nhận **8090**.
- Nếu người chạy truyền `-e webapp_port=9000`, extra var có mức ưu tiên rất cao và có thể thắng các giá trị trước.

Để kiểm tra hệ thống đang dùng giá trị nào, hãy xác định **nguồn khai báo và cấp ưu tiên** thay vì chỉ tìm tên biến trong một tệp.

### Khi nào nên dùng `host_vars`?

Khi một host thật sự đặc biệt, ví dụ chỉ `dev-web-01` cần cổng khác để chạy song song hai phiên bản, có thể đặt:

**`inventories/development/host_vars/dev-web-01.yml`**

```yaml
---
webapp_port: 8090
```

Không dùng `host_vars` cho những khác biệt áp dụng tới toàn bộ nhóm hoặc môi trường: khi đó `group_vars` dễ kiểm tra và bảo trì hơn. Cũng không nên tạo một host override để “chữa cháy” khi nguyên nhân thực là sai cấu hình chung.

### Cẩn thận với `group_vars` ở hai vị trí

Ansible có thể tìm `group_vars` ở gần inventory và gần thư mục playbook. Nếu cùng một biến được khai báo trong cả hai, một nguồn có thể ghi đè nguồn còn lại theo quy tắc nạp và ưu tiên. Để tránh sự khó hiểu, ví dụ trong bài đặt **biến theo môi trường ngay dưới thư mục inventory**, còn giá trị mặc định của role nằm trong `defaults/main.yml`. Nếu dự án dùng thêm `group_vars` cạnh playbook, cần quy định rõ biến nào được phép khai báo ở đó.

## 9. Khi cấu hình chung là một dictionary: ghi đè và hợp nhất

Một số hệ thống có nhiều lựa chọn lồng nhau:

```yaml
webapp_config:
  server:
    port: 8080
  logging:
    level: info
    json: true
  features:
    metrics: true
    preview: false
```

Nếu đặt cả dictionary `webapp_config` trong role defaults rồi chỉ khai báo:

```yaml
webapp_config:
  logging:
    level: debug
```

ở `group_vars` của development, mặc định Ansible thường **thay giá trị dictionary ở cấp biến**, vì vậy các nhánh `server` và `features` có thể biến mất. Đừng giả định nó tự hợp nhất sâu.

### Cách 1 — Dùng các biến phẳng, có tiền tố

Đây là cách đang dùng trong ví dụ chính: `webapp_port`, `webapp_log_level` và `webapp_metrics_enabled`. Mỗi biến có thể được ghi đè độc lập, rất phù hợp với role nhỏ hoặc vừa.

### Cách 2 — Dùng hai dictionary riêng rồi `combine`

Khi cấu hình có cấu trúc phức tạp, giữ hai biến tên khác nhau:

**`vars/webapp-common.yml`** (tệp chung, đặt cạnh thư mục `playbooks/` ở gốc dự án)

```yaml
---
webapp_base_config:
  server:
    port: 8080
  logging:
    level: info
    json: true
  features:
    metrics: true
    preview: false
```

**`inventories/development/group_vars/web/vars.yml`** (phần trích dẫn cho mô hình thay thế này)

```yaml
---
webapp_environment_overrides:
  logging:
    level: debug
  features:
    preview: true
```

Trong playbook dùng `combine` một cách tường minh:

```yaml
---
- name: Tính cấu hình hiệu lực từ base và override
  hosts: web
  gather_facts: false

  vars_files:
    - ../vars/webapp-common.yml

  vars:
    webapp_effective_config: >-
      {{
        webapp_base_config
        | combine(webapp_environment_overrides | default({}), recursive=True)
      }}

  tasks:
    - name: Quan sát cấu hình sau khi hợp nhất
      ansible.builtin.debug:
        var: webapp_effective_config
```

Kết quả logic cho development:

```yaml
webapp_effective_config:
  server:
    port: 8080
  logging:
    level: debug
    json: true
  features:
    metrics: true
    preview: true
```

**Lưu ý:** đoạn `vars/webapp-common.yml` và `webapp_environment_overrides` là một **phương án cấu trúc khác** với role defaults của ví dụ chính. Nếu triển khai thực tế, hãy chọn một hợp đồng biến và dùng nó nhất quán trong role/template, thay vì vô tình giữ hai cơ chế cấu hình cạnh tranh.

`combine(recursive=True)` hợp nhất dictionary lồng nhau. Với **list**, chính sách mặc định là thay thế danh sách; nếu muốn append hoặc xử lý đặc biệt, cần quyết định rõ `list_merge` và kiểm tra kết quả. Tránh bật cấu hình hợp nhất toàn cục với kỳ vọng mọi biến đều tự giải quyết đúng ý định.

**Điểm về ưu tiên:** `vars_files` là nguồn biến ở cấp play và có thể thắng inventory đối với tên biến trùng. Trong mô hình trên, `webapp_base_config` và `webapp_environment_overrides` là **hai tên khác nhau**, vì vậy ta kiểm soát thứ tự hợp nhất bằng biểu thức `combine` thay vì phụ thuộc va chạm tên biến giữa hai nguồn.

## 10. Tách secret theo môi trường bằng Ansible Vault

Một thiết kế tách môi trường chưa đầy đủ nếu file `group_vars` chứa token, mật khẩu hoặc private key dạng rõ. Bí mật của development phải khác production, và người có quyền đọc cấu hình dev không mặc nhiên được đọc secret prod.

Có thể tổ chức thêm file được mã hóa vào thư mục group vars của từng môi trường:

```text
inventories/
├── development/
│   └── group_vars/
│       └── web/
│           ├── vars.yml
│           └── vault.yml       # Nội dung đã được mã hóa
└── production/
    └── group_vars/
        └── web/
            ├── vars.yml
            └── vault.yml       # Nội dung đã được mã hóa
```

`group_vars/web/` là thư mục hợp lệ cho các file biến của nhóm `web`; Ansible có thể đọc các file YAML trong đó và giải mã file Vault khi được cung cấp bí mật mở khóa phù hợp. Tách biến thường và biến nhạy cảm thành file riêng, tránh định nghĩa trùng tên giữa chúng.

Ví dụ tạo file secret của development:

```bash
ansible-vault create inventories/development/group_vars/web/vault.yml
```

Trong trình soạn thảo do Vault mở, bạn sẽ nhập nội dung như:

```yaml
---
webapp_api_token: <token-do-ban-cung-cap>
```

Đoạn trên là **minh họa cấu trúc biến trước khi mã hóa**. Không ghi token thật vào tài liệu, lệnh shell, log hoặc tin nhắn. Khi lưu đúng quy trình, file trên đĩa phải ở dạng Vault đã mã hóa.

Bạn có thể dùng `--vault-id` để tách khóa giải mã theo môi trường và truyền khóa từ secret store của CI. Ví dụ tên định danh:

```bash
ansible-playbook -i inventories/development/hosts.yml \
  playbooks/deploy.yml --check --vault-id dev@prompt
```

Trong automation, cách cung cấp mật khẩu Vault phụ thuộc hệ thống quản lý bí mật và chính sách vận hành. Không commit file chứa mật khẩu Vault vào Git và không đưa mật khẩu vào tham số dòng lệnh dưới dạng rõ.

Nếu template cấu hình có chứa secret, cân nhắc `no_log: true` cho tác vụ liên quan, phân quyền đích nghiêm ngặt, và **không xuất diff chứa secret ra log CI**. `no_log` giúp hạn chế tiết lộ qua output của Ansible, nhưng không thể thay thế quản lý quyền file, kiểm soát artifacts và bảo vệ secret ngoài runtime.

### Tại sao không dùng chung một secret giữa các môi trường?

Một token được dùng đồng thời cho dev và prod tạo ra sự phụ thuộc bảo mật không cần thiết. Khi môi trường dev bị lộ hoặc cần xoay vòng token, production cũng bị ảnh hưởng. Dùng secret riêng và tài khoản có quyền tối thiểu giúp giới hạn phạm vi sự cố.

## 11. Phân biệt biến môi trường của Ansible và biến môi trường của ứng dụng

Thuật ngữ “môi trường” có thể chỉ ba thứ khác nhau:

| Khái niệm | Ví dụ | Mục đích |
| --- | --- | --- |
| **Môi trường triển khai** | Development / staging / production | Chọn inventory, host và bộ giá trị |
| **Biến Ansible** | `webapp_port`, `webapp_public_url` | Điều khiển task, template và role |
| **Biến môi trường hệ điều hành** | `HTTP_PROXY`, `PATH`, `APP_MODE` | Cung cấp môi trường cho một tiến trình hoặc module |

Trong task Ansible, thuộc tính `environment` có thể truyền biến hệ điều hành cho quá trình chạy module hoặc lệnh:

```yaml
- name: Chạy lệnh kiểm tra với môi trường tiến trình riêng
  ansible.builtin.command: /usr/bin/env
  environment:
    APP_MODE: staging
```

Ví dụ này minh họa khái niệm; `APP_MODE: staging` không tự chọn inventory staging và không biến thành một biến Ansible có tên `APP_MODE` trong mọi ngữ cảnh. Không nhầm thuộc tính `environment` với hệ thống `group_vars`.

Trong thực tế, hãy chọn inventory bằng `-i`, truyền cấu hình ứng dụng bằng biến Ansible/Jinja2, và dùng `environment` chỉ khi module hoặc tiến trình cần biến hệ điều hành.

## 12. Các lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân điển hình | Cách khắc phục |
| --- | --- | --- |
| Phải sửa cùng một tác vụ trong ba playbook | Copy playbook theo từng môi trường | Đưa logic chung về role; để khác biệt trong inventory |
| Production kết nối sang endpoint development | Dùng giá trị dev làm mặc định cho endpoint bắt buộc | Bỏ mặc định sai; khai báo bắt buộc ở từng môi trường và kiểm tra bằng `assert` |
| Giá trị inventory không có hiệu lực | Biến cùng tên ở play vars, role vars hoặc `-e` có mức ưu tiên cao hơn | Truy nguồn biến, kiểm tra cấp ưu tiên và loại bỏ override không cần thiết |
| Một host có giá trị khác các host cùng nhóm | Có `host_vars` hoặc host nằm trong nhiều group có biến cạnh tranh | Kiểm tra `ansible-inventory --host` và cấu trúc nhóm |
| Ghi đè một trường làm mất các trường khác | Định nghĩa lại toàn bộ dictionary trong `group_vars` | Dùng biến phẳng hoặc hai dictionary và `combine(recursive=True)` |
| Chạy playbook đúng nhưng tác động sai host | Dùng nhầm inventory hoặc phạm vi `hosts` quá rộng | Bắt buộc khai báo `-i`, kiểm tra `--list-hosts` và dùng `--limit` |
| File bí mật xuất hiện trong log hoặc diff | Secret dạng rõ hoặc template nhạy cảm bị in ra | Dùng Vault/secret store, `no_log` và quy trình log an toàn |
| Staging chạy được nhưng production lỗi | Khác hệ điều hành, quyền, package, endpoint hoặc phiên bản | So sánh inventory và ma trận môi trường, kiểm tra trên nhóm nhỏ |
| Tưởng `--check` luôn chính xác | Module có hỗ trợ check mode khác nhau; có điều kiện runtime | Kết hợp syntax check, diff, thử trên staging và kiểm soát triển khai thực |

### Checklist trước khi áp dụng production

1. Xác nhận file inventory đúng môi trường và danh sách host dự kiến bằng `--list-hosts`.
2. Xác nhận endpoint và cấu hình yêu cầu không lấy mặc định từ dev.
3. Kiểm tra đường dẫn role, quyền `become`, collection/module và version Ansible Core.
4. Xác nhận secret được cấp đúng môi trường; log và diff không lộ dữ liệu nhạy cảm.
5. Chạy `--syntax-check`, `--check --diff` trong phạm vi phù hợp; xem xét giới hạn của check mode.
6. Thử trên staging và chọn nhóm host nhỏ trước khi triển khai rộng.
7. Có phương án khôi phục file cấu hình/dịch vụ và kiểm tra kết quả sau chạy.

Tại các hệ thống quan trọng, cách kiểm soát này giúp những thay đổi từ cấu hình dùng chung vẫn được áp dụng nhất quán, trong khi dữ liệu riêng của mỗi môi trường luôn có nguồn gốc rõ ràng.

## 13. Bài tập thực hành

**Bài 1 — Tách ba môi trường.** Dùng cấu trúc mục 2, tạo ba inventory development, staging và production, mỗi inventory có một host thử nghiệm riêng. Chạy `ansible-inventory --graph` để xác nhận đúng nhóm `web`.

**Bài 2 — Kế thừa mặc định.** Đặt `webapp_port: 8080` trong role defaults. Override chỉ ở development thành `8081`. Giải thích vì sao staging và production giữ `8080`.

**Bài 3 — Bắt buộc khai báo endpoint.** Xóa `webapp_public_url` khỏi `group_vars` của staging và chạy kiểm tra trên host lab. Đọc thông báo `assert`, rồi khôi phục giá trị hợp lệ.

**Bài 4 — Kiểm chứng mức ưu tiên.** Tạo `host_vars/dev-web-01.yml` với `webapp_port: 8090`; kiểm tra cấu hình hiệu lực. Sau đó loại bỏ host override để quay về `8081` do group vars cung cấp.

**Bài 5 — Hợp nhất dictionary.** Tạo `webapp_base_config` và `webapp_environment_overrides` như mục 9. Thay đổi duy nhất `logging.level` và `features.preview`. Kiểm tra `server.port` và `features.metrics` vẫn tồn tại trong kết quả `combine`.

**Bài 6 — Secret theo môi trường.** Tạo hai file Vault riêng cho development và staging bằng secret giả lập, dùng định danh Vault thích hợp và kiểm tra có thể tải đúng file mà không đưa giá trị ra log.

**Bài 7 — Triển khai có kiểm soát.** Thay địa chỉ minh họa bằng host lab được cấp quyền. Chạy `--syntax-check`, `--list-hosts` và `--check --diff` trước khi áp dụng vào một host. Giải thích những trường hợp có thể khiến check mode chưa phản ánh hoàn toàn tác động thật.

### Câu hỏi tự đánh giá

1. Vì sao `role defaults` thường là chỗ phù hợp để đặt các giá trị mặc định của role?
2. Khi cùng một group `web` tồn tại trong ba inventory riêng, Ansible chọn máy nào?
3. `group_vars` và `host_vars` nên được dùng cho những khác biệt nào?
4. Tại sao không nên cung cấp endpoint development làm mặc định cho production?
5. Khi override một dictionary lồng nhau, vì sao có thể mất các trường không khai báo lại?
6. `ansible-inventory --host` cho thấy những biến gì và không bảo đảm hiển thị những biến gì?
7. Vault giải quyết vấn đề nào, và còn cần biện pháp gì để tránh lộ secret qua log hoặc artifact?

## Ghi nhớ

- **Một role và một playbook dùng chung** giúp logic cấu hình được duy trì ở một nơi cho nhiều môi trường.
- **Inventory chọn host; `group_vars`/`host_vars` xác định khác biệt**; role defaults cung cấp giá trị mặc định có mức ưu tiên thấp.
- **Biến bắt buộc theo môi trường** như URL, cluster hoặc secret nên được xác thực tường minh trước khi chạy.
- **Mức ưu tiên biến** quyết định giá trị cuối cùng; các dictionary lồng nhau cần cơ chế `combine` rõ ràng nếu muốn hợp nhất.
- **Ansible Vault** bảo vệ dữ liệu bí mật lưu trên đĩa, nhưng quyền truy cập, log, diff và secret runtime vẫn cần được kiểm soát.
- **`--list-hosts`, `--syntax-check`, `--check --diff`, `--limit` và kiểm thử staging** giúp giảm rủi ro khi cùng mã tự động hóa được đưa vào production.
