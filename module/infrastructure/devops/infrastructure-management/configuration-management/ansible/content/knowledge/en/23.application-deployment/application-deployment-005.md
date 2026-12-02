# Sinh cấu hình ứng dụng theo môi trường mà không nhúng bí mật vào mã

## 1. Bài toán triển khai ứng dụng trên nhiều môi trường

Trong quản lý cấu hình hạ tầng bằng Ansible, một ứng dụng thường được triển khai qua **development**, **staging** và **production**. Cả ba có thể dùng chung mã ứng dụng và cùng định dạng tệp cấu hình, nhưng địa chỉ database, cổng lắng nghe, mức ghi log, số lượng kết nối và thông tin xác thực lại khác nhau.

Giả sử ứng dụng `example-app` đọc cấu hình từ `/etc/example-app/config.yml`. Một cấu hình có thể gồm:

```yaml
environment: production
server:
  bind: 127.0.0.1
  port: 8080
logging:
  level: warning
database:
  host: db.prod.internal
  port: 5432
  name: orders
  username: orders_app
  password: "<giá trị bí mật do hệ thống cung cấp>"
```

Đây là **cấu trúc minh họa**; `example-app` là ứng dụng giả định và không có sẵn trên máy. Trong dự án thật, đường dẫn, schema và lệnh kiểm tra cấu hình phải theo tài liệu ứng dụng. Dòng `password` trong ví dụ biểu thị loại thông tin cần được bảo vệ, **không phải giá trị để ghi vào kho mã nguồn**.

Nếu sao chép toàn bộ tệp YAML cho từng môi trường hoặc ghi trực tiếp mật khẩu vào playbook, đội vận hành sẽ gặp các vấn đề:

- Cấu hình dễ trôi lệch: staging đã sửa tham số mới nhưng production chưa được cập nhật.
- Mật khẩu và token có thể xuất hiện trong Git, code review, log CI/CD hoặc kết quả `--diff`.
- Việc xoay vòng bí mật buộc phải sửa những tệp cấu hình chứa bí mật, làm tăng phạm vi truy cập.
- Một lệnh chọn nhầm inventory có thể render cấu hình môi trường sai lên máy đang phục vụ người dùng.

Giải pháp là **dùng một Jinja2 template cho cấu trúc cấu hình**, lưu giá trị công khai vào `group_vars`/`host_vars` theo môi trường, lấy bí mật qua **Ansible Vault hoặc secret manager**, rồi render bằng `ansible.builtin.template` trên máy đích với quyền truy cập phù hợp.

Sau bài này, bạn sẽ biết cách tổ chức dự án, viết Jinja2 template, phân biệt biến thường với biến bí mật, xác minh môi trường, bảo vệ cấu hình được render và triển khai thay đổi theo từng đợt.

## 2. Kiến trúc luồng cấu hình

```mermaid
flowchart TD
    A[Playbook và Jinja2 template dùng chung] --> E[Ansible controller]
    B[Inventory theo development staging production] --> E
    C[Group vars và host vars không bí mật] --> E
    D[Vault hoặc secret manager] --> E
    E --> F[Render cấu hình riêng cho từng host]
    F --> G[Ghi tệp có quyền truy cập giới hạn]
    G --> H[Validate và thông báo handler khi thay đổi]
    H --> I[Kiểm tra sức khỏe ứng dụng]
```

Có **hai loại đầu ra** cần phân biệt:

1. **Mã trong Git**: playbook, roles, template và các biến không nhạy cảm. Template có thể chứa *tham chiếu tên biến* như `app_db_password`, nhưng không chứa giá trị mật khẩu.
2. **Cấu hình đã render trên máy đích**: có thể chứa mật khẩu thật để ứng dụng kết nối database. Đây vẫn là dữ liệu nhạy cảm, cần bảo vệ bằng quyền file, chính sách log, phân quyền người dùng hệ thống, sao lưu và quy trình xóa/đổi bí mật.

Ansible Vault bảo vệ dữ liệu **khi lưu trữ ở trạng thái mã hóa**, chứ không khiến tệp cấu hình sau render tiếp tục được mã hóa đối với ứng dụng. Nếu ứng dụng hỗ trợ lấy secrets trực tiếp từ một nguồn an toàn hoặc secret file mount riêng, nên cân nhắc thiết kế đó để giảm số bản sao bí mật.

## 3. Cấu trúc thư mục dự án

Một ví dụ dự án nhỏ, đủ để quan sát toàn bộ luồng:

```text
ansible-app/
├── ansible.cfg
├── deploy.yml
├── templates/
│   └── config.yml.j2
└── inventories/
    ├── development/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           ├── main.yml
    │           └── vault.yml         # file mã hóa bằng Ansible Vault
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           ├── main.yml
    │           └── vault.yml         # file mã hóa bằng Ansible Vault
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── all/
                ├── main.yml
                └── vault.yml         # file mã hóa bằng Ansible Vault
```

Ở mỗi môi trường, `hosts.yml` chọn máy, `main.yml` chứa biến không bí mật, còn `vault.yml` được mã hóa để giữ bí mật. Thư mục `group_vars/all/` cho phép Ansible nạp nhiều file biến thuộc nhóm `all` trong inventory tương ứng. Các tệp `vault.yml` cần được tạo bằng Ansible Vault; chúng **không phải file YAML plaintext được viết trực tiếp vào Git**.

Trong hệ thống lớn hơn, có thể chuyển `deploy.yml` và `templates/` vào role `application_config`, sau đó tái sử dụng role qua `roles:`, `import_role` hoặc `include_role`. Quy tắc tách **mã dùng chung — dữ liệu môi trường — bí mật** vẫn giữ nguyên.

## 4. Xây dựng inventory riêng cho từng môi trường

Các ví dụ dùng nhóm `app` giống nhau và tên host khác nhau. Nhờ vậy, playbook có thể khai báo `hosts: app` mà không phải sửa theo môi trường.

```yaml
# inventories/development/hosts.yml
---
all:
  children:
    app:
      hosts:
        dev-app-01:
          ansible_host: 192.0.2.11
```

```yaml
# inventories/staging/hosts.yml
---
all:
  children:
    app:
      hosts:
        stg-app-01:
          ansible_host: 198.51.100.11
```

```yaml
# inventories/production/hosts.yml
---
all:
  children:
    app:
      hosts:
        prod-app-01:
          ansible_host: 203.0.113.11
        prod-app-02:
          ansible_host: 203.0.113.12
```

Các dải `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` dành cho tài liệu minh họa, không phải máy có thể SSH vào ngay. Khi thực hành, thay bằng địa chỉ host được phép quản lý, thiết lập SSH, `become` và xác minh host key phù hợp.

Không truyền đồng thời nhiều nguồn inventory khác môi trường vào cùng một lần chạy nếu quy trình chưa cho phép: nhóm `app` có thể gộp host từ cả development và production. Trong lệnh triển khai, **`-i` phải trỏ đến đúng một inventory môi trường**; `--limit` chỉ dùng để thu hẹp tập host đã chọn.

## 5. Khai báo biến không nhạy cảm theo môi trường

Ví dụ `main.yml` cho từng môi trường:

```yaml
# inventories/development/group_vars/all/main.yml
---
app_environment: development
app_bind_host: 127.0.0.1
app_port: 8080
app_log_level: debug
app_db_host: db.dev.internal
app_db_port: 5432
app_db_name: orders_dev
app_db_user: orders_app
app_db_pool_size: 5
rollout_batch: "100%"
```

```yaml
# inventories/staging/group_vars/all/main.yml
---
app_environment: staging
app_bind_host: 127.0.0.1
app_port: 8080
app_log_level: info
app_db_host: db.stg.internal
app_db_port: 5432
app_db_name: orders_stg
app_db_user: orders_app
app_db_pool_size: 10
rollout_batch: 1
```

```yaml
# inventories/production/group_vars/all/main.yml
---
app_environment: production
app_bind_host: 127.0.0.1
app_port: 8080
app_log_level: warning
app_db_host: db.prod.internal
app_db_port: 5432
app_db_name: orders
app_db_user: orders_app
app_db_pool_size: 20
rollout_batch: 1
```

Đây là các giá trị minh họa: hostname `*.internal` không được giả định là DNS có thật. Chọn đúng địa chỉ, tên database, cổng và mức log theo thực tế. `rollout_batch` sẽ được truyền vào thuộc tính `serial` của play để production xử lý một host mỗi đợt.

Các khóa `app_db_host`, `app_db_name`, `app_db_user` thường không được coi là bí mật như mật khẩu, nhưng tổ chức vẫn có thể phân loại chúng là nhạy cảm; chính sách dữ liệu của dự án quyết định trường nào cần mã hóa. **Không thêm `app_db_password` vào các tệp `main.yml` plaintext.**

Đối với biến theo host, Ansible cũng hỗ trợ `inventories/<env>/host_vars/<host>.yml`, chẳng hạn khi một host kết nối đến endpoint riêng. Chỉ tạo ngoại lệ cần thiết; nếu mọi host đều có bản cấu hình riêng, tính nhất quán và khả năng kiểm thử sẽ giảm.

## 6. Tạo bí mật cho từng môi trường bằng Ansible Vault

Ansible Vault có thể mã hóa **toàn bộ file YAML chứa biến** hoặc **một giá trị**. Với mẫu thư mục trên, ta chọn mã hóa toàn bộ `vault.yml`, dùng một kho bí mật riêng theo môi trường.

```bash
# Chạy từ thư mục gốc ansible-app/
ansible-vault create \
  --vault-id development@prompt \
  inventories/development/group_vars/all/vault.yml

ansible-vault create \
  --vault-id staging@prompt \
  inventories/staging/group_vars/all/vault.yml

ansible-vault create \
  --vault-id production@prompt \
  inventories/production/group_vars/all/vault.yml
```

Trong trình soạn thảo do lệnh Vault mở, nhập YAML có **khóa biến** `app_db_password` và mật khẩu thực được cấp cho đúng môi trường; lưu và đóng để Vault mã hóa trước khi ghi ra file. Không dùng cùng mật khẩu database cho development và production. Không ghi mật khẩu Vault vào shell history, command line, log hoặc các tệp plaintext nằm trong repository.

Sau khi tạo, tệp Vault trên đĩa có định dạng bản mã, chẳng hạn bắt đầu bằng `\$ANSIBLE_VAULT;1.2;AES256;production` (phần dữ liệu theo sau là bản mã), chứ không phải đoạn YAML mật khẩu đọc được. Chuỗi minh họa này mô tả header; không phải nội dung Vault hợp lệ để tự sao chép vào tệp.

**Phân biệt hai loại mật khẩu:**

| Loại | Vai trò | Ai nên biết? |
|---|---|---|
| `app_db_password` | Ứng dụng dùng để xác thực với database | Ứng dụng trên host đích và hệ thống cấp secret |
| Vault password/key | Ansible controller dùng để giải mã `vault.yml` | Người hoặc job triển khai được cấp quyền của môi trường tương ứng |

Tên vault ID như `production` giúp quản lý nhiều nguồn khóa giải mã; **tên nhãn một mình không tạo ra ranh giới quyền truy cập**. Khóa Vault phải được lưu và cấp quyền riêng. Nếu có nhiều vault ID, cần hiểu quy tắc thử khóa của Ansible và cân nhắc cấu hình `vault_id_match` khi cần bắt buộc khớp nhãn.

Để xem hoặc sửa dữ liệu mã hóa, dùng lệnh Vault với nguồn khóa được phép:

```bash
ansible-vault view \
  --vault-id development@prompt \
  inventories/development/group_vars/all/vault.yml

ansible-vault edit \
  --vault-id development@prompt \
  inventories/development/group_vars/all/vault.yml
```

Lệnh `view` hiển thị dữ liệu giải mã trên màn hình. Chỉ thực hiện trên máy và phiên làm việc được phép, tránh chụp, ghi log hoặc chia sẻ nội dung. Khi thay mật khẩu database, phải đồng bộ việc cấp quyền database với thời điểm triển khai cấu hình mới, rồi kiểm thử kết nối.

> **Khi nào dùng secret manager?** Trong tổ chức có HashiCorp Vault, AWS Secrets Manager, Azure Key Vault hoặc nền tảng tương đương, playbook có thể lấy secrets qua lookup plugin/credential đã cấp quyền trên controller. Cú pháp lookup phụ thuộc collection và provider nên cần theo tài liệu chính thức của plugin. Không nhúng token truy cập secret manager vào playbook. Việc lấy secret trực tiếp khi chạy giúp kiểm soát vòng đời nhưng vẫn cần bảo vệ giá trị khi render, truyền và lưu trên host đích.

## 7. Viết một Jinja2 template duy nhất cho tất cả môi trường

Tệp dưới đây thuộc **mã nguồn dùng chung** và có thể quản lý phiên bản trong Git:

```jinja2
# templates/config.yml.j2
environment: {{ app_environment | to_json }}
server:
  bind: {{ app_bind_host | to_json }}
  port: {{ app_port | int }}
logging:
  level: {{ app_log_level | to_json }}
database:
  host: {{ app_db_host | to_json }}
  port: {{ app_db_port | int }}
  name: {{ app_db_name | to_json }}
  username: {{ app_db_user | to_json }}
  password: {{ app_db_password | to_json }}
  pool_size: {{ app_db_pool_size | int }}
```

Filter `to_json` tạo chuỗi JSON được trích dẫn và escape đúng cách; **chuỗi JSON là cú pháp chuỗi hợp lệ trong YAML**. Điều này tránh lỗi khi dữ liệu có dấu hai chấm, dấu nháy, ký tự xuống dòng hoặc ký tự đặc biệt. Với biến số nguyên, `| int` giúp render dưới dạng số; việc kiểm tra dữ liệu đầu vào vẫn cần làm trước khi render.

Với development, YAML sinh ra có thể tương đương:

```yaml
environment: "development"
server:
  bind: "127.0.0.1"
  port: 8080
logging:
  level: "debug"
database:
  host: "db.dev.internal"
  port: 5432
  name: "orders_dev"
  username: "orders_app"
  password: "<đã thay bằng giá trị giải mã ở thời điểm chạy>"
  pool_size: 5
```

Đoạn trên chỉ minh họa hình dạng đầu ra: mật khẩu thực được **Ansible controller** lấy từ Vault hoặc secret manager tại thời điểm thực thi, sau đó đưa vào tệp được render trên host đích. Không bao giờ commit tệp cấu hình đã render có chứa bí mật.

**Vì sao không tạo ba template `dev.j2`, `stg.j2`, `prod.j2`?** Khi schema cấu hình giống nhau, làm vậy sẽ nhân bản logic và dễ gây lệch. Một template chung cùng bộ biến môi trường là lựa chọn dễ kiểm soát hơn. Chỉ tách template khi sản phẩm thật sự có các schema cấu hình khác nhau và cần lý do kỹ thuật rõ ràng.

## 8. Playbook sinh cấu hình, phân quyền và restart khi thay đổi

Ví dụ sau dùng `ansible.builtin.template`, `ansible.builtin.file` và handler. Máy đích **phải được chuẩn bị trước**: đã cài ứng dụng giả định `example-app`, đã tồn tại nhóm hệ thống `example-app`, đã đăng ký service `example-app`, có đường dẫn cấu hình mà ứng dụng sẽ đọc và tài khoản SSH có quyền `become`.

```yaml
# deploy.yml — đặt ở thư mục gốc ansible-app/
---
- name: Triển khai cấu hình ứng dụng theo môi trường
  hosts: app
  become: true
  gather_facts: false
  serial: "{{ rollout_batch | default(1) }}"

  pre_tasks:
    - name: Xác minh dữ liệu cấu hình trước khi render
      ansible.builtin.assert:
        that:
          - app_environment is defined
          - app_environment in ['development', 'staging', 'production']
          - app_environment == (inventory_dir | basename)
          - app_port is defined
          - app_port | int >= 1
          - app_port | int <= 65535
          - app_db_host is defined
          - app_db_name is defined
          - app_db_user is defined
          - app_db_password is defined
          - app_db_password | length > 0
          - app_db_pool_size is defined
          - app_db_pool_size | int > 0
        fail_msg: Cấu hình môi trường hoặc dữ liệu bắt buộc chưa hợp lệ
      no_log: true

  tasks:
    - name: Tạo thư mục cấu hình chỉ nhóm ứng dụng được truy cập
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: example-app
        mode: '0750'

    - name: Render cấu hình từ Jinja2 và bí mật đã cấp quyền
      ansible.builtin.template:
        src: templates/config.yml.j2
        dest: /etc/example-app/config.yml
        owner: root
        group: example-app
        mode: '0640'
        backup: false
      no_log: true
      notify: Khởi động lại example-app khi cấu hình đổi

  handlers:
    - name: Khởi động lại example-app khi cấu hình đổi
      ansible.builtin.service:
        name: example-app
        state: restarted
```

**Cách hoạt động:**

1. `hosts: app` chỉ chọn nhóm `app` trong inventory được truyền bằng `-i`.
2. `serial` hạn chế số host được xử lý mỗi đợt; production minh họa dùng `rollout_batch: 1`.
3. `assert` kiểm tra biến và xác minh `app_environment` khớp tên thư mục chứa nguồn inventory tĩnh (`development`, `staging` hoặc `production`). `inventory_dir` là magic variable liên quan nguồn inventory của host; kiểm tra này phù hợp **với cấu trúc inventory tĩnh của bài**, không thay thế phân quyền và cần điều chỉnh khi dùng inventory plugin động.
4. Task `file` tạo thư mục với quyền `0750`. Tệp có `mode: '0640'`, chủ sở hữu `root` và nhóm `example-app` để ứng dụng thuộc nhóm đó có thể đọc mà người dùng thông thường không đọc được. Trước khi chạy, bảo đảm tiến trình ứng dụng thực sự có quyền thành viên nhóm này.
5. Task `template` chỉ thông báo handler khi nội dung hoặc thuộc tính tệp **thực sự thay đổi**. Đây là tính chất idempotent giúp không restart ứng dụng vô ích trong mỗi lượt chạy.
6. `no_log: true` trên task kiểm tra secret và render tệp hạn chế việc bí mật xuất hiện trong đầu ra Ansible, kể cả khi job được chạy với `--diff`. Nó không thay thế phân quyền file, bảo mật host, kiểm soát callback/plugin hay bí mật bên trong các tác vụ khác.

**Chú ý khi vận hành thật:** `service: restarted` có thể làm gián đoạn kết nối ngắn hạn. Sử dụng health check, load balancer, maintenance window, rollout theo đợt và cơ chế rollback phù hợp. Nếu ứng dụng hỗ trợ reload cấu hình an toàn, thay handler bằng thao tác reload sau khi kiểm chứng hành vi của dịch vụ.

### 8.1. Kiểm tra cú pháp cấu hình trước khi thay tệp

`ansible.builtin.template` hỗ trợ tham số `validate` để gọi một chương trình **trên máy đích** kiểm tra tệp tạm đã render trước khi đưa vào `dest`. Ví dụ tùy chọn:

```yaml
- name: Render và validate cấu hình nếu ứng dụng hỗ trợ
  ansible.builtin.template:
    src: templates/config.yml.j2
    dest: /etc/example-app/config.yml
    owner: root
    group: example-app
    mode: '0640'
    validate: /usr/local/bin/example-app --check-config %s
  no_log: true
```

**Không chạy nguyên ví dụ trên nếu thiếu chương trình kiểm tra thực tế.** `/usr/local/bin/example-app --check-config` chỉ là lệnh giả định; ứng dụng thật phải có CLI chấp nhận đường dẫn tệp cấu hình như tham số. `%s` được Ansible thay bằng đường dẫn tệp tạm để validate, và lệnh không được xử lý qua shell như một script phức tạp. Đây là một lớp bảo vệ thêm, nhưng không kiểm chứng được tất cả điều kiện runtime như database đang sẵn sàng hay ứng dụng có đủ quyền đọc các tài nguyên khác.

Với ứng dụng cần lưu bản cũ để rollback, `backup: true` có thể hữu ích, nhưng **bản sao lưu cũng có thể chứa secret ở dạng giải mã**. Phải thiết kế quyền và chính sách giữ/xóa backup trước khi bật. Vì thế playbook mẫu đặt `backup: false`.

## 9. Chạy playbook an toàn theo môi trường

Ví dụ lệnh kiểm tra và chạy cho development, từ thư mục gốc của dự án:

```bash
# Đọc danh sách host — cần đúng một inventory
ansible-inventory -i inventories/development/hosts.yml --graph

# Xem host mà playbook nhắm đến
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --list-hosts

# Kiểm tra cú pháp; dùng Vault ID khi cần tải biến mã hóa
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --vault-id development@prompt --syntax-check

# Dự đoán thay đổi: task render có no_log, diff bí mật sẽ không được in
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --vault-id development@prompt --check --diff

# Chỉ triển khai thật sau khi đã kiểm tra kết quả và quyền truy cập
ansible-playbook \
  -i inventories/development/hosts.yml \
  deploy.yml --vault-id development@prompt
```

Tương tự, với production:

```bash
# Xác minh đúng nhóm máy production
ansible-playbook \
  -i inventories/production/hosts.yml \
  deploy.yml --list-hosts

# Kiểm tra giới hạn một host trước khi triển khai thực tế
ansible-playbook \
  -i inventories/production/hosts.yml \
  deploy.yml --vault-id production@prompt \
  --check --diff --limit prod-app-01
```

**Không suy ra môi trường chỉ từ tên biến `app_environment`:** môi trường máy đích thực sự được chọn bằng inventory `-i`. Chạy `-i inventories/production/hosts.yml -e app_environment=development` sẽ không đổi những host được nhắm đến; nó chỉ ghi đè biến, và có thể bị kiểm tra `assert` của playbook từ chối. Với `--extra-vars` (`-e`), người chạy có khả năng ghi đè nhiều biến, nên **guard trong playbook không phải biện pháp phân quyền**. Production phải được bảo vệ bằng credential riêng, quyền CI/CD, phê duyệt và chính sách truy cập độc lập.

`--check` chỉ là mô phỏng theo mức hỗ trợ của từng module. Nó vẫn có thể truy cập và giải mã secrets, và không bảo đảm handler hay toàn bộ logic dịch vụ đã được kiểm thử ở điều kiện production. Vì vậy, ngoài kiểm tra dry run còn cần thử nghiệm tích hợp, health check và theo dõi sau rollout.

## 10. Sử dụng CI/CD mà không làm lộ secrets

Trong CI/CD, người vận hành nên chọn môi trường bằng một đầu vào rõ ràng, chẳng hạn `TARGET_ENV`, sau đó job chọn chính xác inventory và credential tương ứng:

```bash
#!/usr/bin/env bash
set -euo pipefail

TARGET_ENV="${TARGET_ENV:?Cần đặt TARGET_ENV}"

case "$TARGET_ENV" in
  development|staging|production) ;;
  *)
    echo "Môi trường không được hỗ trợ: $TARGET_ENV" >&2
    exit 2
    ;;
esac

INVENTORY="inventories/$TARGET_ENV/hosts.yml"

# Các bước chỉ đọc, có thể chạy trước phê duyệt triển khai
ansible-inventory -i "$INVENTORY" --graph
ansible-playbook -i "$INVENTORY" deploy.yml --list-hosts

# Bước triển khai được thực hiện trong job có credential phù hợp.
# Với production, CI phải yêu cầu phê duyệt và bảo vệ secret riêng.
```

Không truyền bí mật trong `-e app_db_password=...` vì shell history, danh sách tiến trình hoặc log job có thể ghi lại đối số. Các cách phù hợp hơn là:

- Cấp **Vault password** cho job qua nguồn secret an toàn đã cấu hình, sau đó sử dụng `--vault-id` trỏ tới nguồn đó; không commit nguồn mật khẩu giải mã.
- Cho controller lấy secret **ở thời điểm chạy** bằng lookup plugin của secret manager với IAM/role giới hạn theo môi trường và đường dẫn secret.
- Cấp credential production chỉ cho job/runner production, bảo vệ bằng approval, branch/tag policy và audit log.
- Không bật debug vô hạn, không in `hostvars`, không ghi cấu hình render ra artifact công khai và không upload log chứa secrets.

**Mật khẩu secret manager và mật khẩu database là hai thứ khác nhau.** Credential truy cập secret manager cần quyền tối thiểu chỉ đọc đúng secret đang sử dụng. Nếu tất cả job dùng chung một token có quyền đọc production, việc tách inventory thành nhiều thư mục không tạo được ranh giới an toàn.

### 10.1. Lựa chọn luồng secret phù hợp

| Phương án | Nguồn bí mật | Điểm mạnh | Giới hạn cần nhớ |
|---|---|---|---|
| Ansible Vault | File `vault.yml` đã mã hóa | Dễ tích hợp Git, kiểm soát lịch sử thay đổi bản mã | Quản lý khóa giải mã và luồng xoay vòng riêng; dữ liệu được giải mã khi chạy |
| Secret manager + lookup | Secret store trung tâm | IAM, rotation, audit, cấp quyền theo môi trường | Cần collection/SDK, kết nối và cơ chế xác thực trên controller |
| Secret được ứng dụng tự lấy | Secret manager/agent ở runtime | Giảm việc Ansible phải chép secret vào cấu hình | Ứng dụng/agent phải có cơ chế truy cập an toàn và sẵn sàng khi khởi động |

Không có một cách duy nhất phù hợp mọi hệ thống. Với lab và repository học tập, Vault là ví dụ dễ hiểu. Với production có yêu cầu rotation/audit mạnh, secret manager và IAM được thiết kế cẩn thận thường phù hợp hơn.

## 11. Những lỗi phổ biến khi render cấu hình

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách kiểm tra và sửa |
|---|---|---|
| `app_db_password is undefined` | Vault chưa được nạp, sai file inventory, sai tên biến hoặc job không có quyền giải mã | Kiểm tra đường dẫn `group_vars/all/vault.yml`, Vault ID và cơ chế cấp khóa; không debug trực tiếp giá trị secret |
| Báo lỗi `Decryption failed` | Sai khóa Vault, nhầm secret môi trường hoặc vault metadata không tương thích | Xác minh nguồn khóa và Vault ID, phân quyền theo môi trường; không ghi khóa vào lệnh plaintext |
| Template render nhưng YAML không parse được | Dữ liệu chứa dấu nháy, dấu `:` hoặc ký tự đặc biệt không được escape | Dùng `to_json` cho giá trị chuỗi khi đầu ra là YAML; dùng `validate` có chương trình kiểm tra phù hợp |
| `Permission denied` khi ứng dụng đọc file | Quyền file/thư mục hoặc user/group dịch vụ không khớp | Kiểm tra `owner`, `group`, `mode` và tài khoản chạy dịch vụ; tránh đổi thành `0644` chỉ để vượt lỗi |
| Mỗi lần chạy đều restart dù không sửa mã | Biến đầu vào không ổn định, template chứa timestamp/random hoặc thuộc tính file thay đổi | Bỏ dữ liệu không ổn định khỏi template, kiểm tra task change và handler; giữ cấu hình idempotent |
| `--diff` hiển thị token/mật khẩu | Task dùng template/copy có secret nhưng không được bảo vệ đầu ra | Đặt `no_log: true`, giới hạn log và không tạo artifact chứa cấu hình giải mã |
| Thay đổi ở staging lại chạy trên production | Chọn nhầm `-i`/nạp chung inventory; tin vào `-e app_environment` | Chỉ dùng một inventory, xem `--list-hosts`, bảo vệ quyền production ở CI và SSH |
| Chạy `template` báo lỗi tìm đường dẫn `src` | File template ở sai vị trí tương đối với playbook/role | Đối chiếu vị trí `deploy.yml`, `templates/config.yml.j2`, hoặc đặt trong `roles/<role>/templates/` |
| Restart thành công nhưng app không chạy ổn định | Cú pháp hợp lệ nhưng database/endpoint không sẵn sàng hoặc service chưa được cài | Kiểm tra health, log dịch vụ và dependencies; có cách rollback và rollout theo đợt |

## 12. Vận hành nhiều host: nhất quán, kiểm thử và rollback

Ansible có thể bảo đảm cùng template và cùng input được áp dụng nhất quán, nhưng không tự bảo đảm rằng **nội dung cấu hình là đúng với nghiệp vụ**. Quy trình an toàn nên gồm:

1. **Review dữ liệu:** kiểm tra thay đổi `main.yml` và logic `config.yml.j2`; không đưa giá trị Vault giải mã vào pull request.
2. **Kiểm tra tập host:** `ansible-inventory --graph` và `ansible-playbook --list-hosts` với đúng một `-i`.
3. **Kiểm tra trước:** syntax check, lint nếu có, test render trên dữ liệu giả và `--check` trong môi trường được phép; ngăn output secrets.
4. **Triển khai thử:** đưa bản cấu hình lên development và staging, kiểm tra ứng dụng có parse và hoạt động đúng.
5. **Production theo đợt:** dùng `serial: 1` hoặc batch nhỏ; theo dõi health và chỉ tiếp tục khi ổn định.
6. **Khôi phục:** lưu **phiên bản template/biến đã kiểm thử** để quay lại; nếu có backup tệp giải mã phải bảo vệ chặt. Secrets bị lộ cần rotate, không chỉ revert Git.

`serial` giới hạn số host chạy trong một batch, không phải health gate tự động. Nếu cần dừng rollout khi health check thất bại, thêm task kiểm tra thật sau khi restart, xử lý thất bại qua `block`/`rescue` hoặc cơ chế orchestration của nền tảng triển khai. Với ứng dụng phục vụ lưu lượng thực, phối hợp với load balancer để đưa từng host ra khỏi vòng phục vụ khi cập nhật và đưa trở lại sau khi health check đạt.

## 13. Bài tập tự thực hành

### Bài 1 — Một template, ba môi trường

Tạo cây thư mục ở mục 3, nhập ba inventory YAML và ba file `main.yml`. Tạo `templates/config.yml.j2` như mục 7. Dùng dữ liệu database thử nghiệm và Vault riêng cho từng môi trường; đừng dùng secret production thật trong bài lab. Với mỗi môi trường, chạy `ansible-inventory --graph` và `ansible-playbook --list-hosts`, giải thích sự khác nhau giữa tập host và giá trị biến.

### Bài 2 — Render cấu hình có kiểm soát

Trên một máy lab đã có nhóm hệ thống `example-app` và một dịch vụ giả lập tương ứng (hoặc điều chỉnh playbook để chỉ render tệp thử nghiệm mà không restart), dùng playbook ở mục 8. Xác minh tệp `/etc/example-app/config.yml` có cổng, mức log và database host của đúng môi trường, đồng thời **không hiển thị mật khẩu** trong báo cáo hoặc log. Kiểm tra quyền bằng `stat` hoặc `ls -l` với tài khoản đủ quyền, không chép nội dung secret vào câu trả lời.

### Bài 3 — Kiểm chứng idempotency

Chạy playbook hai lần với cùng đầu vào trên lab. Trong lần chạy thứ hai, task template không nên báo `changed` và handler không nên restart dịch vụ. Đổi một giá trị không bí mật như `app_log_level`, chạy lại và ghi nhận handler có được thông báo khi cấu hình thay đổi hay không.

### Bài 4 — Phân biệt kiểm soát môi trường và biến

Cho lệnh:

```bash
ansible-playbook -i inventories/production/hosts.yml deploy.yml \
  --vault-id production@prompt \
  --limit prod-app-01 -e app_environment=development --check
```

**Câu hỏi:** Lệnh này sẽ nhắm đến host nào? Vì sao đổi `app_environment` không chuyển deployment sang development? Khi nào kiểm tra `app_environment == (inventory_dir | basename)` hữu ích, và vì sao không đủ để bảo vệ production khỏi người có quyền sửa playbook hoặc chạy lệnh tùy ý?

**Đáp án gợi ý:** Inventory vẫn là production và `--limit` chỉ giữ `prod-app-01`. `-e` đổi biến nhưng không đổi nguồn host. Guard của ví dụ sẽ phát hiện biến môi trường không khớp đường dẫn inventory, tuy nhiên quyền thực thi production cần được kiểm soát bằng credentials, policy và approval bên ngoài playbook.

## 14. Checklist trước khi đưa cấu hình vào production

- [ ] Một Jinja2 template được review và có schema phù hợp với phiên bản ứng dụng.
- [ ] Mỗi môi trường có inventory riêng; `--list-hosts` hiển thị đúng tập host.
- [ ] Biến không nhạy cảm và bí mật được phân loại rõ, lưu ở các nguồn phù hợp.
- [ ] Không có mật khẩu, token hay khóa thực trong Git, template, tham số dòng lệnh hoặc log CI.
- [ ] File cấu hình trên host có owner/group/mode đúng và ứng dụng đọc được với quyền tối thiểu.
- [ ] Task có khả năng ghi secret ra output được bảo vệ bằng `no_log` và chính sách callback/logging.
- [ ] Đã chạy kiểm tra cấu hình, check mode thích hợp và thử nghiệm trên staging.
- [ ] Handler, restart/reload, kiểm tra health và quy trình rollback đã được xác minh.
- [ ] Production có credential riêng, approval và rollout theo batch nhỏ.
- [ ] Có phương án rotate secrets khi thay đổi credential hoặc phát hiện lộ lọt.

## Tài liệu tham khảo chính thức

- [Ansible — Template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): render Jinja2, quyền file, `validate`, `backup`, checksum và check mode.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): mã hóa biến/file, Vault IDs và cung cấp nguồn giải mã.
- [Ansible — Protecting sensitive data with `no_log`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_logging.html): giới hạn log khi task xử lý bí mật.
- [Ansible — Inventory and host/group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): nguồn inventory, nhóm máy và `group_vars`/`host_vars`.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): phạm vi và thứ tự ưu tiên biến.
- [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): restart/reload có điều kiện theo trạng thái thay đổi.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): điều khiển lỗi và rollback theo luồng task.
