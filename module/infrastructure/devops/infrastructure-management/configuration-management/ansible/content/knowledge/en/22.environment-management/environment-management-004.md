# Phân tách bí mật và quyền truy cập theo môi trường trong Ansible

Một tổ chức thường vận hành cùng ứng dụng trên nhiều môi trường: **development (`dev`)**, **staging** và **production (`prod`)**. Chúng có thể dùng chung playbook và role Ansible, nhưng không nên dùng chung mật khẩu cơ sở dữ liệu, token dịch vụ, tài khoản SSH hay quyền chạy thay đổi. Nếu người chỉ có nhiệm vụ triển khai ở `dev` vẫn có thể giải mã secret và đăng nhập máy `prod`, một sai sót trong playbook hoặc pipeline có thể vượt khỏi phạm vi cho phép.

Trong chương **Quản lý môi trường** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài này hướng dẫn phân tách bí mật và quyền truy cập khi dùng inventory, playbook, roles, biến Jinja2 và Ansible Vault để cấu hình nhiều máy một cách nhất quán. Trọng tâm không chỉ nằm ở cấu trúc thư mục, mà ở việc xác định **ai được đọc bí mật nào, ai được kết nối máy nào và ai được phép triển khai vào môi trường nào**.

Sau bài học, bạn có thể:

- Tách inventory và các tệp biến dành riêng cho từng môi trường trong khi vẫn tái sử dụng role.
- Dùng Ansible Vault với nguồn mật khẩu khác nhau cho `dev`, `staging`, `prod`.
- Thiết kế quyền SSH/`become`, quyền CI/CD, cơ chế phê duyệt và quyền truy cập secret theo nguyên tắc tối thiểu.
- Nhận ra giới hạn của `--limit`, tag, tên biến môi trường, vault ID và `no_log`.
- Thực hiện một quy trình thử nghiệm, triển khai và thu hồi quyền mà không phát tán bí mật sang môi trường khác.

## 1. Cần tách những lớp nào?

**Phân tách môi trường** không phải chỉ tạo ba file `inventory.ini`. Một đợt triển khai còn có danh tính người chạy, secret, kết nối, phạm vi máy, quyền nâng cấp và hệ thống lưu nhật ký.

| Lớp kiểm soát | Dev | Staging | Production |
| --- | --- | --- | --- |
| Inventory | Host và group của dev | Host và group của staging | Host và group của prod |
| Biến cấu hình | URL, endpoint, feature flags của dev | Dữ liệu kiểm thử gần production | Endpoint và policy production |
| Secret ứng dụng | Token/tài khoản dev | Token/tài khoản staging | Token/tài khoản prod riêng |
| Mật khẩu Ansible Vault | Khóa giải mã dev | Khóa giải mã staging | Khóa giải mã prod riêng |
| Danh tính kết nối | Tài khoản/khóa SSH của dev | Danh tính staging | Danh tính prod, quyền hạn chặt chẽ hơn |
| Quyền CI/CD | Chạy theo quyền dự án dev | Nhóm kiểm thử/phát hành | Người/nhóm được cấp quyền, có kiểm duyệt |
| Nhật ký và artifact | Quản lý theo dữ liệu dev | Quản lý theo staging | Hạn chế truy cập và lưu giữ theo chính sách prod |

Mục tiêu thực tế là: **quyền được cấp cho dev không tự động cho phép người đó đọc hoặc thay đổi prod**. Điều này cần được bảo đảm ở nhiều lớp độc lập, gồm kho bí mật, tài khoản máy đích, mạng, hệ thống CI và quản trị quyền của tổ chức.

### Ba quyền khác nhau cần phân biệt

1. **Quyền đọc repository:** xem được playbook, role và các tệp Vault đã mã hóa.
2. **Quyền giải mã bí mật:** có mật khẩu Vault hoặc quyền lấy secret từ kho bí mật phù hợp.
3. **Quyền thay đổi máy đích:** có kết nối hợp lệ, quyền máy chủ/`become` và quyền chạy pipeline.

Một người có thể đọc repository mà **không** có quyền giải mã prod. Tương tự, sở hữu mật khẩu Vault **không mặc nhiên** cho phép SSH đến máy prod; hai quyền này khác nhau. Tuy nhiên, nếu người đó vừa có secret, vừa có danh tính kết nối đủ mạnh, rủi ro sẽ tăng lên đáng kể.

Ansible Vault mã hóa dữ liệu lưu trữ, **không phải hệ thống quản lý danh tính và phân quyền (IAM)**. Các nhãn `dev`/`prod` trong vault ID không thay thế quyền hạn của Git, CI, SSH hoặc secret manager.

## 2. Mô hình thư mục dùng chung mã, tách dữ liệu

Đối với một dự án tương đối nhỏ, có thể giữ chung role và playbook nhưng chia inventory thành các thư mục riêng:

```text
ansible-project/
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all/
│   │           ├── common.yml     # Không chứa bí mật
│   │           └── vault.yml      # Đã mã hóa với mật khẩu dev
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all/
│   │           ├── common.yml
│   │           └── vault.yml      # Đã mã hóa với mật khẩu staging
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── all/
│               ├── common.yml
│               └── vault.yml      # Đã mã hóa với mật khẩu prod
├── roles/
│   └── example_app/
│       ├── tasks/main.yml
│       └── templates/app.env.j2
└── site.yml
```

Khi chạy với một inventory nguồn, Ansible có thể nạp các biến trong `group_vars/` cạnh inventory đó. Nhờ vậy cùng tên biến `app_db_password` có giá trị khác nhau giữa dev và prod mà **role không cần chứa câu lệnh đọc một file bí mật cố định**.

Chú ý: đường dẫn `group_vars/all/` ở đây thuộc **thư mục inventory của từng môi trường**. Không đặt chung `prod` secrets vào một `group_vars/all` toàn dự án nếu mục tiêu là chỉ nạp chúng khi chọn prod. Không cung cấp đồng thời nhiều inventory môi trường trong một lần chạy trừ khi có thiết kế và lý do rõ ràng; biến và nhóm cùng tên có thể kết hợp theo cách ngoài ý muốn.

### 2.1. Inventory của từng môi trường

**`inventories/dev/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app-dev-01:
          ansible_host: 192.0.2.11
```

**`inventories/prod/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 198.51.100.21
        app-prod-02:
          ansible_host: 198.51.100.22
```

Các địa chỉ trên thuộc các dải IP dành cho tài liệu, không phải máy chủ thực. Inventory staging được tổ chức tương tự với host staging riêng.

Cùng group `app` giúp playbook dùng `hosts: app` ở mọi môi trường. Người chạy lựa chọn **duy nhất một inventory** tương ứng với môi trường đích. Việc phân tách inventory làm giảm nhầm lẫn, nhưng **không tự ngăn** một người có đủ quyền chọn nhầm hoặc cố ý chọn inventory khác.

### 2.2. Tách cấu hình thông thường khỏi secret

**`inventories/dev/group_vars/all/common.yml`**

```yaml
---
deployment_env: dev
app_service_url: https://app.dev.example.org
app_db_host: db.dev.example.org
app_db_user: example_app_dev
```

**`inventories/prod/group_vars/all/common.yml`**

```yaml
---
deployment_env: prod
app_service_url: https://app.example.org
app_db_host: db.prod.example.org
app_db_user: example_app_prod
```

Những giá trị trên chỉ là minh họa; nếu tên user, host hoặc URL trong tổ chức cũng được phân loại nhạy cảm, phải bảo vệ chúng theo chính sách. Giá trị `deployment_env` giúp kiểm tra và hiển thị bối cảnh vận hành; **nó không phải chứng thực bảo mật** vì người chạy có thể ghi đè biến bằng cơ chế ưu tiên biến của Ansible.

**`inventories/dev/group_vars/all/vault.yml`**, ở dạng bản rõ *chỉ khi đang chỉnh sửa trước khi mã hóa*, có thể chứa:

```yaml
---
app_db_password: "example-dev-value-only"
app_api_token: "example-dev-token-only"
```

Với production, nội dung tương ứng phải là **secret production riêng**, không tái sử dụng giá trị dev. Các chuỗi trên là dữ liệu giả phục vụ bài học.

Nguyên tắc tách cấu hình:

- Đưa biến ít nhạy cảm, cần review thường xuyên vào `common.yml`.
- Đưa bí mật vào `vault.yml` đã mã hóa hoặc lấy lúc chạy từ secret manager.
- Giữ cùng **tên biến đầu vào** cho role, nhưng thay đổi **giá trị** theo môi trường.
- Không đặt secret thật ở `roles/example_app/defaults/main.yml` hoặc commit chúng dưới dạng plaintext.

## 3. Mã hóa dữ liệu lưu trữ bằng mật khẩu Vault riêng

Ansible Vault hỗ trợ mã hóa toàn bộ file hoặc từng giá trị. Trong ví dụ này, mỗi môi trường có một file `vault.yml` được mã hóa toàn bộ bằng mật khẩu độc lập.

### 3.1. Tạo tệp Vault theo môi trường

Trong thư mục dự án đã tạo các thư mục cha:

```bash
# Chỉ nhập secret giả hoặc secret được cấp hợp lệ cho môi trường dev
ansible-vault create \
  --vault-id dev@prompt \
  inventories/dev/group_vars/all/vault.yml

# Tạo file riêng với mật khẩu staging độc lập
ansible-vault create \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml

# Tạo file riêng với mật khẩu production độc lập
ansible-vault create \
  --vault-id prod@prompt \
  inventories/prod/group_vars/all/vault.yml
```

`create` mở editor để nhập nội dung và lưu phiên bản mã hóa. Ví dụ các dòng shell trên dùng dấu `\` để xuống dòng theo cách viết của shell Unix; trên PowerShell bạn có thể đặt mỗi lệnh trên **một dòng**, không dùng dấu `\` để nối lệnh.

Sau đó đọc/chỉnh sửa file qua Vault khi thật sự có quyền:

```bash
ansible-vault view --vault-id dev@prompt inventories/dev/group_vars/all/vault.yml
ansible-vault edit --vault-id dev@prompt inventories/dev/group_vars/all/vault.yml
```

`view` hiển thị bản rõ trong terminal; tránh thực hiện khi terminal bị ghi lại hoặc chia sẻ. Editor cũng có thể sinh file tạm/swap hoặc bản sao, nên cần kiểm soát môi trường chỉnh sửa.

### 3.2. Vault ID là nhãn, mật khẩu mới là bí mật

Một file Vault có thể có header tương tự:

```text
$ANSIBLE_VAULT;1.2;AES256;prod
<nội dung mã hóa đã lược bỏ>
```

`prod` là **nhãn vault ID** giúp Ansible xác định nguồn mật khẩu phù hợp khi chạy, chứ không phải bằng chứng người dùng được phân quyền production. Mặc định, hành vi thử các nguồn mật khẩu có thể cho phép thử cả mật khẩu từ nhãn khác. Có thể cấu hình `vault_id_match = True` trong phần `[defaults]` của `ansible.cfg` để yêu cầu nhãn khớp khi lựa chọn nguồn mật khẩu:

```ini
[defaults]
vault_id_match = True
```

Thiết lập này là một lớp kiểm tra vận hành để giảm nhầm nguồn mật khẩu, **không phải hàng rào bảo mật**: người có mật khẩu thực sự vẫn có thể tìm cách giải mã dữ liệu nếu họ kiểm soát môi trường giải mã. Muốn tách quyền, phải dùng **mật khẩu khác nhau**, bảo vệ cách cấp phát chúng và quản lý quyền truy cập.

| Thực hành | Tác dụng | Giới hạn |
| --- | --- | --- |
| Mỗi môi trường một mật khẩu Vault | Giảm phạm vi dữ liệu bị lộ nếu mất một mật khẩu | Không bảo vệ file đã giải mã trong lúc chạy |
| Vault ID `dev`, `staging`, `prod` | Dễ nhận diện nguồn mật khẩu | Không xác thực người dùng hay thay thế IAM |
| Chỉ cấp mật khẩu prod cho job prod | Giảm người và tiến trình có thể giải mã prod | Phải kiểm soát ai sửa được job/pipeline |
| Giữ mật khẩu bên ngoài Git | Người đọc repo không đồng thời có khóa | Secret store/runner vẫn phải được bảo vệ |
| Hạn chế quyền đọc và thời hạn cấp secret | Giảm bề mặt tiếp cận | Cần quy trình thu hồi, giám sát và kiểm toán |

Không nên lưu các mật khẩu Vault bên cạnh ciphertext, trong `group_vars`, Git history, biến môi trường bị in ra log hoặc tham số CLI hiển thị trong process list. Với CI, một secret manager hoặc cơ chế secret được nền tảng CI bảo vệ có thể cung cấp mật khẩu tạm cho runner đã được cấp quyền.

## 4. Mã dùng chung, bí mật tách riêng: ví dụ role

Giả sử role `example_app` cấu hình file môi trường cho một dịch vụ. Cùng một code ở mọi môi trường, nhưng dữ liệu nhận qua `group_vars` của inventory được chọn.

**`site.yml`**

```yaml
---
- name: Quản lý cấu hình ứng dụng
  hosts: app
  gather_facts: true
  become: true

  roles:
    - example_app
```

**`roles/example_app/tasks/main.yml`**

```yaml
---
- name: Kiểm tra biến cần thiết đã được cung cấp
  ansible.builtin.assert:
    that:
      - deployment_env is defined
      - deployment_env in ['dev', 'staging', 'prod']
      - app_db_password is defined
      - app_db_password | length > 0
      - app_db_host is defined
    fail_msg: "Thiếu cấu hình môi trường hoặc bí mật ứng dụng"
  no_log: true

- name: Tạo thư mục cấu hình ví dụ
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: "0700"

- name: Ghi file cấu hình ứng dụng chứa bí mật
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/example-app/app.env
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

**`roles/example_app/templates/app.env.j2`**

```jinja2
# Managed by Ansible
APP_ENV={{ deployment_env }}
APP_DB_HOST={{ app_db_host }}
APP_DB_USER={{ app_db_user }}
APP_DB_PASSWORD={{ app_db_password }}
```

Đoạn này minh họa đường đi của biến, không phải một mẫu ứng dụng hoàn chỉnh. File `/etc/example-app/app.env` chứa **bản rõ** trên máy đích sau khi render. Cần điều chỉnh quyền file và thư mục theo user chạy ứng dụng thực tế; ví dụ `root:root` và `0600` phù hợp với một file chỉ được đọc bởi root nhưng có thể **không phù hợp** nếu ứng dụng chạy dưới tài khoản không có quyền đọc. Hơn nữa, nếu giá trị chứa ký tự đặc biệt hoặc dấu xuống dòng, cần thiết kế cách encode/escape thích hợp cho định dạng file cấu hình mà ứng dụng sử dụng.

`no_log: true` và `diff: false` giúp giảm rủi ro xuất secret qua kết quả task và diff. Chúng không mã hóa bản rõ trên managed node, không chặn mọi callback tùy biến, không bảo vệ file backup và cũng không thay thế quyền filesystem.

**Điểm thiết kế:** role dùng cùng các biến `app_db_host`, `app_db_user`, `app_db_password` cho ba môi trường. Role không chứa nhánh `if env == prod` để tự đi lấy khóa prod, và không tự nhận quyền truy cập production.

## 5. Quyền truy cập cần tách theo môi trường ra sao?

### 5.1. Quyền giải mã và kho bí mật

Quyền xem Git không đồng nghĩa với quyền xem mật khẩu prod. Có thể tham khảo mô hình:

| Vai trò | Vault dev | Vault staging | Vault prod | Quyền triển khai production |
| --- | --- | --- | --- | --- |
| Lập trình viên ứng dụng | Có khi cần | Theo nhóm được giao | Không mặc định | Không |
| Nhân sự QA | Theo nhu cầu | Có khi cần | Không mặc định | Không |
| Nhân sự vận hành production | Theo nhu cầu | Theo nhu cầu | Có theo nhiệm vụ | Theo phê duyệt/chính sách |
| Runner CI dev | Có | Không | Không | Không |
| Runner CI staging | Không | Có | Không | Không |
| Runner CI prod | Không | Không | Có trong phạm vi job | Có theo pipeline được phê duyệt |

Đây là **mô hình tham khảo**, phải điều chỉnh theo tổ chức. Đặc biệt, người có quyền sửa pipeline và quyền để pipeline chạy dưới danh tính prod có thể gây tác động lớn dù không nhìn thấy mật khẩu prod trực tiếp; cần bảo vệ cả quy trình sửa, duyệt và kích hoạt pipeline.

### 5.2. Danh tính SSH/WinRM và quyền trên managed node

Để triển khai, Ansible cần kết nối máy đích. Nên tách tài khoản hoặc danh tính kết nối:

- Dùng danh tính deploy dev chỉ đăng nhập được host dev; tương tự staging và prod.
- Kiểm soát SSH key, host-key verification, bastion và chính sách mạng cho từng môi trường.
- Giới hạn quyền `sudo`/`become` theo tác vụ thực sự cần thay đổi; không mặc định trao toàn bộ quyền admin nếu chính sách cho phép thu hẹp.
- Thu hồi quyền tài khoản, khóa và secret khi người vận hành đổi vai trò hoặc rời dự án.

`ansible_user` có thể được khai báo theo inventory, nhưng việc ai được phép SSH và `become` được thực thi bởi máy chủ, directory/IAM và cấu hình sudo; **đổi tên biến inventory không tạo ra phân quyền thực**.

Với Windows, cùng nguyên tắc áp dụng cho WinRM/PSRP hoặc phương thức kết nối tương ứng. Cấu hình quyền của Windows và cơ chế kết nối phải được kiểm thử riêng.

### 5.3. Quyền chạy CI/CD và phê duyệt production

Trong môi trường có CI/CD, không nên dùng một runner với mọi secret cho mọi job. Mô hình an toàn hơn là:

```mermaid
flowchart TD
    SRC["Cùng mã Ansible: playbook + role"] --> D["Job deploy-dev"]
    SRC --> S["Job deploy-staging"]
    SRC --> P["Job deploy-prod: yêu cầu quyền/phê duyệt"]
    D --> DV["Inventory dev + Vault dev + danh tính dev"]
    S --> SV["Inventory staging + Vault staging + danh tính staging"]
    P --> PV["Inventory prod + Vault prod + danh tính prod"]
    DV --> DH["Chỉ host dev"]
    SV --> SH["Chỉ host staging"]
    PV --> PH["Chỉ host prod"]
```

Các điều kiện quan trọng:

1. **Job được gắn với môi trường cố định.** Pipeline production chọn inventory prod và danh tính prod theo cấu hình được review, không dựa hoàn toàn vào một chuỗi `ENV` tùy ý từ người gọi.
2. **Secret được cấp cho job hợp lệ.** Chỉ job đã được xác thực và được phép chạy mới nhận mật khẩu Vault hoặc quyền đọc secrets prod; nơi lưu secret phải thực thi chính sách này.
3. **Có cơ chế phê duyệt khi cần.** Branch protection, protected environments, approvals, change window hoặc tương đương tùy nền tảng CI.
4. **Runner và artifact được kiểm soát.** Tránh job không đáng tin cậy sử dụng cùng runner đang giữ secrets production; hạn chế quyền xem log/artifact, đặc biệt khi playbook xử lý secret.
5. **Theo dõi trách nhiệm.** Ghi nhận ai yêu cầu chạy, mã nguồn/commit nào được triển khai, inventory nào được chọn, ai phê duyệt và kết quả thay đổi.

Phê duyệt trên giao diện CI không có tác dụng nếu người không được phép vẫn có thể dùng SSH key prod trực tiếp hoặc tự chạy pipeline mang quyền prod từ nhánh không được bảo vệ.

## 6. Chạy Ansible theo đúng môi trường

Ví dụ chạy thủ công trên máy có Ansible và quyền tương ứng:

```bash
# Kiểm tra danh sách máy dev trong phạm vi play
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml --vault-id dev@prompt --list-hosts

# Thử dự đoán thay đổi ở dev
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml --vault-id dev@prompt --check

# Thực thi dev sau khi đã kiểm tra
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml --vault-id dev@prompt
```

Với staging, thay đúng inventory và nguồn mật khẩu staging:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  site.yml --vault-id staging@prompt --check
```

Đối với prod, nên thực thi từ runner hoặc quy trình triển khai được cấp quyền. Khi thao tác thủ công được cho phép, câu lệnh phải chọn đúng môi trường:

```bash
# Chỉ minh họa; phải có quyền triển khai production hợp lệ
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml --vault-id prod@prompt --list-hosts

# Chạy trên một máy canary có trong inventory prod
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml --vault-id prod@prompt --limit app-prod-01 --check
```

Nếu dùng Windows PowerShell, hãy viết mỗi ví dụ thành một dòng lệnh thay vì nối dòng bằng `\` của shell Unix.

**Cảnh báo quan trọng về mục đích các cờ:**

| Cơ chế | Giúp làm gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| `-i inventories/prod/hosts.yml` | Chọn inventory nguồn cho đợt chạy | Không tự chứng minh người chạy có quyền production |
| `--limit app-prod-01` | Thu hẹp host được chọn trong inventory | Không phải ACL; người có quyền có thể chọn limit khác |
| `--tags configure` | Chọn task mang tag | Không phân quyền truy cập bí mật và host |
| `--vault-id prod@prompt` | Chỉ định nguồn giải mã có nhãn prod | Nhãn không chứng thực được danh tính người chạy |
| `--check` | Thử dự đoán thay đổi khi module hỗ trợ | Không mô phỏng chắc chắn mọi hiệu ứng hoặc chứng minh an toàn |
| `no_log: true` | Giảm đầu ra nhạy cảm ở kết quả task | Không mã hóa secret tại máy đích hoặc ngăn mọi hình thức rò rỉ |

Một bước kiểm tra `--list-hosts` giúp người vận hành phát hiện chọn nhầm inventory; trong pipeline tốt, hệ thống còn phải **cưỡng chế** rằng job dev không thể tiếp cận prod, kể cả khi ai đó sửa lệnh chạy.

Không mặc định thêm `--diff` cho task sinh file chứa secret: diff có thể mang nội dung nhạy cảm. Với các task liên quan, nên dùng `diff: false`, `no_log: true` và kiểm soát artifact/log.

## 7. Các kịch bản rủi ro thực tế

### Kịch bản A — Một mật khẩu Vault dùng cho mọi môi trường

Đội vận hành dùng cùng một mật khẩu để mã hóa `dev-vault.yml` và `prod-vault.yml`, chỉ thay nhãn `dev`/`prod`. Khi người mới được cấp mật khẩu dev để kiểm tra ứng dụng, về mặt mật mã họ cũng đã có khóa để giải mã những dữ liệu prod được mã hóa bằng cùng mật khẩu, nếu có quyền đọc ciphertext.

**Cách xử lý:** tạo mật khẩu Vault độc lập theo môi trường, tách quyền cấp phát và xem xét đổi khóa prod nếu mật khẩu dùng chung đã bị tiếp cận ngoài phạm vi. Chỉ thay nhãn vault ID không xử lý được việc dùng chung khóa.

### Kịch bản B — Pipeline dev cầm credential SSH production

Secrets dev và prod đã tách, nhưng runner dev lại có khóa SSH đăng nhập được máy prod. Một commit sửa inventory hoặc tham số `-i` có thể khiến job dev nhắm vào production nếu không có kiểm soát bổ sung.

**Cách xử lý:** cấp danh tính deploy riêng cho từng môi trường, áp dụng chính sách host/mạng và sudo phù hợp; job dev không được nhận quyền kết nối prod. Cố định inventory được phép trong pipeline đã được bảo vệ.

### Kịch bản C — Secrets production bị lộ trong log

Job prod giải mã Vault hợp lệ rồi có task:

```yaml
- name: Không nên in giá trị nhạy cảm
  ansible.builtin.debug:
    var: app_db_password
```

Mật khẩu có thể xuất hiện ở bản rõ trong stdout và log CI. Dữ liệu trong Git vẫn mã hóa, nhưng **đầu ra runtime đã làm lộ bí mật**.

**Cách xử lý:** bỏ debug có secret; dùng `no_log: true` cho các task nhạy cảm; hạn chế người xem logs/artifacts và thu hồi/đổi credential đã lộ. Thay mật khẩu Vault đơn thuần không thu hồi được password của ứng dụng.

### Kịch bản D — Dùng đồng thời hai inventory có group trùng tên

Người vận hành chạy:

```bash
# Ví dụ sai phạm vi: cố ý gộp inventory dev và prod
ansible-playbook \
  -i inventories/dev/hosts.yml \
  -i inventories/prod/hosts.yml \
  site.yml
```

Hai inventory đều có group `app`, có thể làm play nhắm đến cả host dev và prod. Nếu cả hai bên có cấu hình biến trùng tên, việc kết hợp nguồn inventory và cách nạp biến còn khó dự đoán hơn. Tách thư mục **không bảo đảm** cô lập khi người chạy chủ động trộn inventory.

**Cách xử lý:** thiết kế một job cho một môi trường, dùng file inventory nguồn được kiểm soát, kiểm tra `--list-hosts`, cấp quyền mạng/SSH tương ứng và xây dựng ràng buộc phía CI.

### Kịch bản E — Thu hồi quyền Git nhưng quên quyền secret

Một nhân sự rời nhóm production. Quyền repository được thu hồi nhưng quyền vào secret manager, SSH bastion hoặc CI runner vẫn còn.

**Cách xử lý:** thu hồi đầy đủ **mọi đường truy cập**: tài khoản tổ chức, secrets, vault password, SSH key/certificate, quyền phê duyệt và quyền kích hoạt job; kiểm tra token đã cấp và thực hiện rotation theo đánh giá rủi ro.

## 8. Quy trình vận hành khi thêm hoặc thay đổi secret

Khi thêm một biến bí mật mới, ví dụ `app_api_token`, có thể áp dụng quy trình:

1. **Xác định phạm vi.** Token phục vụ dev, staging hay prod? Dịch vụ nào dùng, ai có quyền tạo/thu hồi, tuổi thọ dự kiến ra sao?
2. **Cấp token riêng.** Tạo token theo môi trường với quyền tối thiểu; tránh một token dùng chung cho ba môi trường.
3. **Lưu đúng nguồn.** Mã hóa vào `vault.yml` tương ứng hoặc dùng secret manager; kiểm tra không còn bản plaintext trong Git, logs hay file tạm.
4. **Kết nối biến với role.** Dùng một tên biến ổn định ở task/template; gắn `no_log` và chính sách quyền file phù hợp nơi bí mật được tiêu thụ.
5. **Kiểm thử ở môi trường thấp.** Kiểm tra inventory, syntax, canary, quyền kết nối và hành vi ứng dụng; lưu ý `--check` không chứng minh mọi thao tác thành công.
6. **Triển khai theo quyền.** Phê duyệt staging/prod theo quy trình; CI cấp đúng secret và đúng identity cho job.
7. **Giám sát và thu hồi.** Đảm bảo biết cách thu hồi token ở hệ thống phát hành, cập nhật dữ liệu mã hóa và kiểm tra bản sao sau sự cố.

### Rotation: đổi khóa mã hóa và đổi secret ứng dụng khác nhau

Có ít nhất hai tình huống:

- **Đổi mật khẩu Ansible Vault:** mã hóa lại file bằng mật khẩu Vault mới, ví dụ dùng `ansible-vault rekey`; cập nhật secret store/runner và thu hồi đường cấp mật khẩu cũ.
- **Đổi mật khẩu database/API token:** phải đổi hoặc thu hồi credential tại hệ thống phát hành, cập nhật giá trị đã mã hóa và triển khai lại dịch vụ. `rekey` **không** tự đổi password database bên trong Vault.

Nếu bí mật đã được commit ở dạng plaintext rồi mới mã hóa, mã hóa commit mới không xóa các bản cũ trong Git history hoặc backup. Cần đánh giá và xử lý theo quy trình ứng phó sự cố, đồng thời xoay vòng credential thực tế.

## 9. Checklist kiểm tra phân tách môi trường

Trước khi coi hệ thống là đã phân tách, hãy tự trả lời:

| Câu hỏi | Kỳ vọng |
| --- | --- |
| Dev và prod có cùng mật khẩu Vault không? | **Không**; tách khóa giải mã và quyền cấp phát. |
| Người chỉ có quyền dev có thể đọc secrets prod qua CI hoặc secret manager không? | **Không**, nếu chưa được cấp quyền cụ thể. |
| Runner dev có SSH/WinRM và `become` đến prod không? | **Không** theo chính sách tách môi trường. |
| Job prod có thể chạy từ nhánh/pull request không đáng tin không? | **Không**; áp dụng bảo vệ cấu hình và phê duyệt phù hợp. |
| Một lệnh có thể vô tình hợp nhất inventory nhiều môi trường không? | Phải có quy tắc chọn **một** môi trường và bước kiểm tra phạm vi. |
| Secret đã mã hóa có thể bị in vào output sau khi giải mã không? | Phải rà soát task, callback, template, log, `no_log` và `--diff`. |
| Có ghi nhận ai chạy job, inventory nào, code revision nào? | Có audit trail với quyền xem và thời hạn lưu phù hợp. |
| Có thể thu hồi cả mật khẩu Vault, credential ứng dụng và tài khoản máy đích không? | Có quy trình phân công người sở hữu và kiểm tra sau khi thu hồi. |

**Lưu ý:** một checklist đã đánh dấu đủ không thay thế thử nghiệm thực tế trên hệ thống tổ chức. Quyền truy cập phải được **cưỡng chế** bởi hạ tầng danh tính, mạng, máy chủ và nền tảng CI, không chỉ dựa vào quy ước trong YAML.

## 10. Bài tập tình huống

**Tình huống 1.** Dev và prod dùng hai tệp `vault.yml` nhưng cùng mật khẩu Vault. Đã tách bí mật chưa?

> **Gợi ý trả lời:** Chưa tách về quyền giải mã; ai có mật khẩu và đọc được ciphertext đều có khả năng giải mã dữ liệu cả hai môi trường. Cần mật khẩu độc lập và quyền cấp phát riêng.

**Tình huống 2.** Một người có thể chạy `ansible-playbook -i inventories/prod/hosts.yml` nhưng không có SSH key prod và không có mật khẩu Vault prod. Họ có thể triển khai production không?

> **Gợi ý trả lời:** Chỉ chọn đường dẫn inventory chưa trao quyền; họ còn thiếu khả năng giải mã dữ liệu và/hoặc kết nối máy. Quyền thực tế phụ thuộc vào các lớp kiểm soát trên controller, Vault/secret manager, SSH, host và CI.

**Tình huống 3.** Pipeline dev được cấp riêng Vault dev, nhưng dùng một service account chung có quyền sửa mọi host. Điểm yếu nằm ở đâu?

> **Gợi ý trả lời:** Danh tính kết nối và phạm vi quyền của service account. Cần tách credential và giới hạn quyền trên máy, không chỉ phân tách file Vault.

**Tình huống 4.** Vì sao `deployment_env: prod` và `--limit app-prod-01` không đủ để bảo vệ production?

> **Gợi ý trả lời:** Biến và cờ CLI là tham số điều khiển phạm vi, không phải cơ chế xác thực/phân quyền. Người có quyền chạy lệnh có thể đổi chúng; hệ thống cần thực thi chính sách quyền từ ngoài playbook.

**Tình huống 5.** Token production bị lộ trong log CI. Bạn chỉ chạy `ansible-vault rekey`. Đã xử lý xong chưa?

> **Gợi ý trả lời:** Chưa. Token bị lộ vẫn hợp lệ cho đến khi được thu hồi/đổi ở hệ thống phát hành. Phải xử lý log, bản sao, quyền xem, cập nhật token mới trong Vault và triển khai lại.

**Tình huống 6.** Đội QA cần kiểm tra staging nhưng không được phép đọc prod. Hãy đề xuất ranh giới hợp lý.

> **Gợi ý trả lời:** Inventory staging riêng, mật khẩu Vault staging riêng, QA chỉ được cấp danh tính truy cập host staging hoặc chạy job staging, không nhận secret/credential prod; quy trình prod chỉ cho người hoặc runner đã được cấp quyền.

## 11. Ghi nhớ

- **Cùng role/playbook, khác inventory và dữ liệu:** giúp tái sử dụng cấu hình mà không cần tái sử dụng credentials giữa các môi trường.
- **Mỗi môi trường có bí mật và nguồn giải mã riêng:** Vault bảo vệ dữ liệu được mã hóa khi lưu trữ; vault ID chỉ là nhãn, không phải phân quyền.
- **Phân tách quyền phải có hiệu lực thực:** secret store, SSH/WinRM, `become`, mạng, CI/CD và phê duyệt phải cùng giới hạn khả năng truy cập.
- **Các cờ chọn phạm vi không phải ACL:** `-i`, `--limit`, `--tags`, biến `deployment_env` giúp điều phối, không thay thế kiểm soát danh tính.
- **Bản rõ tồn tại khi triển khai:** kiểm soát log, template, tệp trên managed node, backup và quyền đọc; `no_log`/`diff: false` chỉ là các lớp hỗ trợ.
- **Có kế hoạch thu hồi:** thay mật khẩu Vault và thu hồi secret ứng dụng là hai công việc khác nhau.

Tài liệu tham khảo: [Ansible — Inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html), [Ansible — Variables and facts](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_vars_facts.html), [Ansible — Vault guide](https://docs.ansible.com/ansible/latest/vault_guide/index.html), [Ansible — Managing vault passwords](https://docs.ansible.com/ansible/latest/vault_guide/vault_managing_passwords.html), [Ansible — Controlling playbook execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_startnstep.html).
