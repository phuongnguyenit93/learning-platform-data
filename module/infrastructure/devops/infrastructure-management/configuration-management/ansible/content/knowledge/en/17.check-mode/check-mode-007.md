# Ẩn diff nhạy cảm và kiểm soát đầu ra trong Ansible

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện rủi ro khi diff, stdout, stderr và log Ansible chứa mật khẩu, token, private key hoặc dữ liệu nhạy cảm.
- Phân biệt `diff: false` và `no_log: true`, hiểu giới hạn của từng cơ chế.
- Kiểm soát đầu ra từ `copy`, `template`, `uri`, `command`, `debug` và các task dùng `register`.
- Kết hợp Ansible Vault/secret manager với quyền file và chính sách lưu log để bảo vệ secret lúc lưu, thực thi và sau triển khai.
- Thiết kế quy trình `--check --diff` có chọn lọc, vẫn đủ bằng chứng review mà không công bố bí mật.
- Xác minh triển khai bằng metadata và tín hiệu an toàn thay vì in nội dung secret.

## 1. Vì sao diff và đầu ra có thể làm lộ bí mật?

Diff giúp người vận hành thấy nội dung trước và sau khi Ansible cập nhật file. Với cấu hình không nhạy cảm, ví dụ đổi mức log từ `info` sang `warning`, đây là bằng chứng review hữu ích:

```diff
- log_level: info
+ log_level: warning
```

Nhưng file cấu hình cũng có thể chứa password database, API token, private key, OAuth secret, DSN có thông tin đăng nhập, cookie, signing key hoặc dữ liệu cá nhân. Nếu task `template` ghi file có các giá trị này và playbook chạy với `--diff`, output có thể hiển thị cả nội dung cũ lẫn mới.

CI runner, callback plugin, giao diện điều phối, hệ thống log tập trung và job artifact có thể lưu output sau khi playbook kết thúc. Người có quyền xem log có thể không có quyền đọc file trên managed node nhưng vẫn lấy được bí mật từ bản diff.

Rủi ro còn đến từ đường khác: task `debug` in cả dictionary; `command` trả secret trong `stdout`/`stderr`; API phản chiếu request body trong lỗi; hoặc biến dẫn xuất từ secret được ghi vào thông báo. Vì vậy, hãy xem **đầu ra task là một bề mặt dữ liệu cần kiểm soát**.

## 2. Phân biệt diff: false và no_log: true

| Cơ chế | Tác dụng chính | Giới hạn |
| --- | --- | --- |
| `diff: false` | Tắt hiển thị diff của task khi phiên chạy bật diff mode | Không tự ẩn stdout, stderr, debug hoặc output task khác |
| `no_log: true` | Hạn chế ghi kết quả task vào output/log Ansible | Không mã hóa dữ liệu, không bảo vệ file đích, không làm debug task khác an toàn |
| Ansible Vault | Mã hóa dữ liệu bí mật khi lưu ở dạng Vault | Secret vẫn cần bảo vệ sau khi giải mã để chạy |
| Owner/group/mode | Giới hạn quyền truy cập file trên managed node | Không bảo vệ CI log hoặc control node |
| Secret manager | Cấp phát, xoay vòng, audit và thu hồi secret | Không ngăn playbook tự in secret |

### 2.1. diff: false — ẩn phần thay đổi nội dung

```yaml
- name: Render file cấu hình có chứa secret
  ansible.builtin.template:
    src: app-config.yml.j2
    dest: /etc/myapp/config.yml
    owner: root
    group: myapp
    mode: "0640"
  diff: false
```

Task này không hiển thị diff khi phiên chạy bật `--diff`. Đây là lựa chọn phù hợp với file chứa password, token, key hoặc dữ liệu cần hạn chế. Nó không ngăn module/ứng dụng ghi secret vào stdout/stderr, cũng không che task `debug` riêng.

### 2.2. no_log: true — hạn chế log kết quả task

```yaml
- name: Gọi API bằng token triển khai
  ansible.builtin.uri:
    url: https://deploy.example.internal/api/releases
    method: POST
    headers:
      Authorization: "Bearer {{ deploy_api_token }}"
    body_format: json
    body:
      release: "{{ release_version }}"
    status_code: [200, 201, 202]
  no_log: true
```

`no_log: true` hạn chế dữ liệu đầu vào/đầu ra của task xuất hiện trong output thông thường của Ansible. Phần kết quả chẩn đoán chi tiết cũng có thể bị che; vì thế nên chuẩn bị một tín hiệu an toàn như trạng thái tổng quát hoặc request ID không nhạy cảm.

`no_log` không mã hóa token, không ngăn API phía server lưu token và không bảo vệ task debug khác. Nó kiểm soát log kết quả task trong Ansible theo cơ chế hỗ trợ của Ansible.

### 2.3. Dùng cả hai cho task chứa secret

```yaml
- name: Cập nhật file credential của ứng dụng
  ansible.builtin.template:
    src: credentials.yml.j2
    dest: /etc/myapp/credentials.yml
    owner: root
    group: myapp
    mode: "0640"
  diff: false
  no_log: true
```

`diff: false` bảo vệ nội dung trước/sau trong diff; `no_log: true` hạn chế log result task. Owner/group/mode bảo vệ file đích. Nguồn secret vẫn cần Vault hoặc secret manager.

Không bật `no_log` cho mọi task nếu không cần thiết, vì khi lỗi xảy ra, nhóm vận hành có thể mất thông tin chẩn đoán vô hại. Hãy đặt nó ở task xử lý dữ liệu nhạy cảm và tạo kênh quan sát không chứa secret.

## 3. Check mode và diff mode là hai chế độ khác nhau

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff
```

| Tùy chọn | Mục tiêu | Câu hỏi |
| --- | --- | --- |
| `--check` | Mô phỏng thay đổi với module hỗ trợ | Nếu chạy, trạng thái nào có thể đổi? |
| `--diff` | Hiển thị khác biệt nội dung khi module hỗ trợ | File trước và sau khác nhau ra sao? |

`--check` không phải chế độ bảo mật và không tự che secret. `--diff` không phải validator hay bản sao lưu; nó hiển thị khác biệt module cung cấp. Bật đồng thời hai chế độ vẫn có thể làm lộ secret nếu task không được bảo vệ.

```yaml
- name: Render cấu hình public không chứa secret
  ansible.builtin.template:
    src: app-public.yml.j2
    dest: /etc/myapp/public.yml
    mode: "0644"
  diff: true

- name: Render cấu hình credentials
  ansible.builtin.template:
    src: app-secret.yml.j2
    dest: /etc/myapp/secret.yml
    mode: "0640"
  diff: false
  no_log: true
```

File public có thể cung cấp diff để review; file secret thì không. Việc phân loại phải dựa trên nội dung thật: file tưởng là public vẫn có thể chứa URL/token hoặc thông tin nội bộ.

### 3.1. Check mode không thực thi đầy đủ mọi task

Một số module hỗ trợ check mode, một số hỗ trợ một phần hoặc không hỗ trợ. `command`/`shell` không có guard như `creates`/`removes` thường bị bỏ qua trong check mode. Result của task có thể không tồn tại như lần chạy thật và task phụ thuộc phía sau có thể thiếu dữ liệu.

Không kết luận playbook đã kiểm chứng đầy đủ chỉ vì check mode kết thúc thành công. Xem task nào bị skipped, đọc capability của module, thử trên staging có thể khôi phục và xác minh hậu điều kiện.

### 3.2. Diff có thể tiết lộ cả giá trị cũ

Nếu file hiện tại đã có password cũ, diff có thể hiển thị cả dòng bị xóa và dòng mới. Chỉ che secret mới trong template là không đủ. Với file credential, nên tắt diff của toàn task thay vì kỳ vọng tự che từng trường.

## 4. Kiểm soát debug, stdout và stderr

### 4.1. Không debug toàn bộ object chứa secret

Không nên:

```yaml
- name: Không làm như sau
  ansible.builtin.debug:
    var: app_config
```

Nếu `app_config` chứa `db_password` hoặc `api_token`, toàn bộ object có thể bị hiển thị. Task upstream có `no_log` không làm task debug riêng này an toàn.

Chỉ hiển thị metadata không nhạy cảm:

```yaml
- name: Hiển thị trạng thái cấu hình
  ansible.builtin.debug:
    msg:
      - "Ứng dụng: {{ app_name }}"
      - "Môi trường: {{ deployment_environment }}"
      - "Secret đã được nạp: {{ app_password is defined }}"
```

Ngay cả sự tồn tại của secret cũng có thể nhạy cảm trong một số môi trường; chỉ hiển thị khi chính sách cho phép.

### 4.2. Không truyền password trong argv

Không nên truyền password như đối số command:

```yaml
- name: Không nên truyền password trên command line
  ansible.builtin.command:
    argv:
      - /usr/local/bin/db-admin
      - login
      - --password
      - "{{ db_password }}"
  no_log: true
```

`no_log` hạn chế log Ansible nhưng không xóa secret khỏi process arguments. Trên hệ thống phù hợp, đối số tiến trình có thể bị quan sát bởi user/process có đủ quyền. Ưu tiên credential helper, file quyền hạn chế, socket, file descriptor hoặc secret manager integration. `stdin` đôi khi tốt hơn argv nếu chương trình hỗ trợ và không ghi input ra log, nhưng không phải bảo đảm an toàn tuyệt đối.

### 4.3. Output của chương trình có thể phản chiếu secret

```yaml
- name: Xoay credential bằng công cụ nội bộ
  ansible.builtin.command:
    argv:
      - /usr/local/sbin/rotate-app-credential
      - --service
      - orders-api
  register: rotation_result
  no_log: true
```

Không dùng `debug: var=rotation_result` sau task. Nếu cần chẩn đoán, công cụ nên có output an toàn chỉ trả trạng thái hoặc request ID không nhạy cảm. Không đưa secret vào `fail_msg`, tên task, thông báo `assert` hay chuỗi debug.

### 4.4. API response và lỗi

API có thể phản chiếu request body hoặc header trong response lỗi. Nếu task in nguyên response, token có thể xuất hiện dù mục tiêu ban đầu chỉ là báo lỗi. Với task API nhạy cảm, dùng `no_log`, không debug response đầy đủ và yêu cầu redaction ở phía server.

## 5. Bảo vệ secret khi lưu bằng Ansible Vault

`diff` và `no_log` chỉ kiểm soát một phần đầu ra. Chúng không thay thế nơi lưu trữ bí mật.

### 5.1. Vault mã hóa dữ liệu khi lưu

Tạo file biến bằng:

```bash
ansible-vault create inventories/production/group_vars/web/vault.yml
```

Nội dung nhập vào editor có thể có dạng:

```yaml
vault_db_user: appuser
vault_db_password: <secret-value>
vault_api_token: <secret-value>
```

Các chuỗi `<secret-value>` là placeholder, không dùng làm credential thật. Có thể mã hóa file đã tồn tại:

```bash
ansible-vault encrypt inventories/production/group_vars/web/vault.yml
```

Hoặc mã hóa một chuỗi:

```bash
ansible-vault encrypt_string --name 'vault_db_password'
```

Chạy playbook theo cơ chế lấy mật khẩu Vault được tổ chức phê duyệt:

```bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --ask-vault-pass
```

Trong CI, không ghi mật khẩu Vault vào câu lệnh shell hoặc repository. Dùng credential store/secret injection, giới hạn người đọc và xoay vòng khóa. Vault bảo vệ dữ liệu **khi lưu trữ**; Ansible phải giải mã để dùng lúc chạy.

### 5.2. Tách cấu hình thường và secret

File biến thường:

```yaml
app_name: orders-api
db_host: db.internal.example
db_port: 5432
```

File Vault:

```yaml
vault_db_user: orders_app
vault_db_password: <secret-value>
```

Biến dẫn xuất như `db_password: "{{ vault_db_password }}"` vẫn chứa dữ liệu nhạy cảm. Đổi tên biến không làm nó mất tính bí mật; không debug object chứa biến này.

### 5.3. Secret manager bên ngoài

Secret manager tập trung có thể cấp credential theo identity của runner/host, thời hạn ngắn, quyền tối thiểu và khả năng audit/thu hồi. Khi dùng lookup/plugin, cần xác định plugin chạy ở control node hay managed node, credential của nơi thực thi và cách dữ liệu được cache.

Dù secret lấy từ Vault hay secret manager, khi đưa vào module/template vẫn cần kiểm soát diff, no_log, quyền file và log đích.

## 6. Bảo vệ file sau khi render

Sau khi template sử dụng secret, file trên managed node chứa dữ liệu đã giải mã. Hãy đặt quyền tường minh:

```yaml
- name: Render credentials cho ứng dụng
  ansible.builtin.template:
    src: credentials.yml.j2
    dest: /etc/myapp/credentials.yml
    owner: root
    group: myapp
    mode: "0640"
  diff: false
  no_log: true
```

Mode `0640` giả định tiến trình thuộc group `myapp` cần đọc file. Nếu chỉ root cần đọc, có thể dùng `0600` và điều chỉnh cách ứng dụng nhận credential. Thư mục cha phải có quyền traverse phù hợp; không cấp `0777` để chữa lỗi permission.

### 6.1. Xác minh metadata mà không đọc nội dung

```yaml
- name: Đọc metadata file credentials
  ansible.builtin.stat:
    path: /etc/myapp/credentials.yml
  register: credentials_stat

- name: Xác minh quyền file secret
  ansible.builtin.assert:
    that:
      - credentials_stat.stat.exists
      - credentials_stat.stat.isreg
      - credentials_stat.stat.pw_name == 'root'
      - credentials_stat.stat.gr_name == 'myapp'
      - credentials_stat.stat.mode == '0640'
```

Task này kiểm tra owner/group/mode mà không in nội dung. Nó không chứng minh ACL, SELinux hoặc identity process cho phép truy cập; nếu cần, thử khả năng đọc dưới đúng service account bằng file kiểm thử không chứa secret.

### 6.2. Backup cũng là dữ liệu nhạy cảm

Nếu dùng `backup: true` cho file credential, bản sao cũng chứa secret đã giải mã. Cần biết backup nằm ở đâu, quyền truy cập, retention và cách xóa. Không bật backup theo thói quen nếu chưa có chính sách bảo vệ bản sao.

## 7. Ví dụ role: cấu hình public và credentials

Một role có thể quản lý file public dễ review và file secret cần giới hạn đầu ra.

### 7.1. Biến đầu vào

File biến thường `group_vars/web.yml`:

```yaml
app_name: orders-api
deployment_environment: staging
log_level: info
db_host: db.staging.internal
db_port: 5432
```

File `group_vars/web/vault.yml` được mã hóa bằng Vault:

```yaml
vault_db_user: orders_app
vault_db_password: <secret-value>
```

Không commit file plaintext có mật khẩu thật. Nội dung placeholder chỉ minh họa tên biến.

### 7.2. Template public

File `templates/app-public.yml.j2`:

```jinja2
application:
  name: {{ app_name | to_json }}
  environment: {{ deployment_environment | to_json }}
  logging:
    level: {{ log_level | to_json }}
```

Task:

```yaml
- name: Render cấu hình public để review
  ansible.builtin.template:
    src: app-public.yml.j2
    dest: /etc/orders-api/app-public.yml
    owner: root
    group: orders
    mode: "0644"
  diff: true
```

File được coi là không nhạy cảm theo giả định ví dụ. Vẫn cần phân loại nội dung thật trước khi bật diff.

### 7.3. Template secret

File `templates/db-secret.yml.j2`:

```jinja2
database:
  host: {{ db_host | to_json }}
  port: {{ db_port | to_json }}
  username: {{ vault_db_user | to_json }}
  password: {{ vault_db_password | to_json }}
```

Task:

```yaml
- name: Render credentials cho orders API
  ansible.builtin.template:
    src: db-secret.yml.j2
    dest: /etc/orders-api/db-secret.yml
    owner: root
    group: orders
    mode: "0640"
  diff: false
  no_log: true
```

`to_json` serialize scalar thành biểu diễn có thể đọc trong YAML ở ví dụ này; nếu dữ liệu phức tạp hoặc ứng dụng có schema riêng, hãy dùng serialize phù hợp và validate bằng parser/schema của ứng dụng.

### 7.4. Playbook

```yaml
---
- name: Quản lý cấu hình orders API
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: /etc/orders-api
        state: directory
        owner: root
        group: orders
        mode: "0750"

    - name: Render cấu hình public
      ansible.builtin.template:
        src: app-public.yml.j2
        dest: /etc/orders-api/app-public.yml
        owner: root
        group: orders
        mode: "0644"
      diff: true

    - name: Render file credentials
      ansible.builtin.template:
        src: db-secret.yml.j2
        dest: /etc/orders-api/db-secret.yml
        owner: root
        group: orders
        mode: "0640"
      diff: false
      no_log: true

    - name: Đọc metadata file credentials
      ansible.builtin.stat:
        path: /etc/orders-api/db-secret.yml
      register: secret_file_stat

    - name: Kiểm tra quyền file credentials
      ansible.builtin.assert:
        that:
          - secret_file_stat.stat.exists
          - secret_file_stat.stat.pw_name == 'root'
          - secret_file_stat.stat.gr_name == 'orders'
          - secret_file_stat.stat.mode == '0640'
```

Task stat/assert chỉ xuất metadata/boolean, không đọc nội dung. Nếu ngay cả metadata cũng nhạy cảm, có thể giới hạn output hoặc bảo vệ task kiểm tra. Thư mục ví dụ là `root:orders` mode `0750` để group traverse; file secret `0640` để group đọc. Cần xác nhận service account thuộc group đó.

## 8. Kiểm soát các tình huống đầu ra khác

### 8.1. API tạo release

```yaml
- name: Tạo release bằng API token
  ansible.builtin.uri:
    url: https://deploy.example.internal/api/releases
    method: POST
    headers:
      Authorization: "Bearer {{ deploy_api_token }}"
    body_format: json
    body:
      version: "{{ release_version }}"
    status_code: [200, 201, 202]
  register: release_response
  no_log: true
```

Không tự đặt `changed_when: true` nếu API có thể trả đối tượng đã tồn tại mà không tạo thay đổi. Phân loại changed theo semantics thực của API. `no_log` che output task trong Ansible nhưng không ngăn API server ghi header; server cũng cần redaction và log policy.

Nếu cần ID release, hãy dùng identifier không nhạy cảm và xử lý có kiểm soát. Không debug toàn response nếu nó có thể chứa token hoặc dữ liệu nội bộ.

### 8.2. Loop có dữ liệu nhạy cảm

```yaml
- name: Đăng ký credential cho các dịch vụ
  ansible.builtin.command:
    argv:
      - /usr/local/bin/credentialctl
      - add
      - --name
      - "{{ item.name }}"
  loop: "{{ credential_definitions }}"
  loop_control:
    label: "{{ item.name }}"
  no_log: true
```

Task result có thể chứa từng item và kết quả loop. Dùng label không nhạy cảm; nếu tên credential cũng tiết lộ thông tin nội bộ, cân nhắc che toàn task. Không truyền secret trong argv; ví dụ này chỉ đưa tên dịch vụ.

### 8.3. assert và fail message

```yaml
- name: Kiểm tra secret đã được cấp
  ansible.builtin.assert:
    that:
      - app_secret is defined
      - app_secret | length > 0
    fail_msg: "Secret chưa được cấp hoặc đang rỗng"
```

Thông báo chỉ mô tả điều kiện, không in giá trị. Nếu ngay cả việc tồn tại secret cũng nhạy cảm, bảo vệ task và chỉ phát tín hiệu trạng thái tổng quát.

## 9. Quy trình check mode và review diff an toàn

| Nhóm task/file | Check mode | Diff | Kiểm soát output |
| --- | --- | --- | --- |
| File public đã phân loại | Khi module hỗ trợ | Có thể bật | Review nội dung đã phê duyệt |
| File chứa password/token/key | Khi phù hợp | `diff: false` | `no_log: true` cho task secret |
| Task API có credential | Theo hỗ trợ của module | Không cần diff file | `no_log`, không in header/body |
| Task chỉ đọc | Theo thiết kế task | Thường không cần | Chỉ hiển thị trường không nhạy cảm |
| Command có tác dụng phụ | Có thể skip hoặc dự đoán thiếu | Không tự có diff cấu trúc | Xác định rc/changed contract và test riêng |

Quy trình gợi ý:

1. Chọn đúng inventory, môi trường, host pattern và biến đầu vào.
2. Phân loại task/file có secret hoặc dữ liệu được kiểm soát.
3. Bảo đảm task secret có `diff: false` và `no_log: true` khi phù hợp.
4. Chạy `--syntax-check` và `--list-hosts` để xác minh cú pháp/phạm vi.
5. Chạy `--check --diff` cho thay đổi không nhạy cảm; task secret giữ chính sách ẩn.
6. Xem task bị skipped, thử trên staging có thể khôi phục và xác minh hậu điều kiện.
7. Kiểm tra quyền file, log runner, log tập trung, artifact và quyền truy cập job history.

Lệnh kiểm tra:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web-canary --check --diff
```

Lệnh cuối vẫn có thể hiển thị diff của task không bị tắt diff. Nếu task khác debug secret, `diff: false` trên template không bảo vệ được đường rò rỉ đó.

## 10. Giới hạn của no_log và diff:false

| Giới hạn | Rủi ro còn lại | Biện pháp bổ sung |
| --- | --- | --- |
| Secret được giải mã lúc chạy | Module cần giá trị rõ để sử dụng | Giới hạn quyền runner, process và người điều khiển job |
| File đích chứa secret | File đã giải mã trên managed node | Owner/group/mode, ACL, SELinux, mã hóa đĩa nếu cần |
| Task debug khác in biến | Bảo vệ task trước không áp dụng task sau | Không debug object chứa secret; review toàn play/role |
| Ứng dụng ghi token vào log | Log phát sinh ngoài Ansible | Redaction và policy ở phía ứng dụng/API |
| Command line chứa secret | Process arguments có thể bị quan sát | Credential helper, file descriptor hoặc secret integration |
| Backup chứa credential | Bản sao cũng chứa dữ liệu đã giải mã | Bảo vệ quyền, retention và xóa |
| CI lưu job artifact | Output/file trung gian tồn tại lâu | Giới hạn quyền đọc, retention và nội dung artifact |
| Controller/runner bị xâm nhập | Secret nằm trong phạm vi thực thi | Cứng hóa, vá lỗi, tách quyền và audit |
| Callback/plugin tùy biến | Có thể xử lý result theo logic riêng | Kiểm tra plugin và xác minh log thực tế |

`no_log` không ảnh hưởng output do task debug tạo ra. Không debug secret ngay cả khi task upstream có `no_log`. Với callback/plugin hoặc hệ thống điều phối ngoài Ansible, cần kiểm tra chúng có tuân thủ metadata no-log và chính sách lưu dữ liệu hay không.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Password xuất hiện trong diff | Task không tắt diff | `diff: false` ở task nhạy cảm |
| Token xuất hiện trong result | Module trả input/response | `no_log: true` và output an toàn |
| Secret vẫn lộ sau task no_log | Task debug/log khác in biến | Bỏ debug object, review mọi đường output |
| Không có chi tiết lỗi sau no_log | Result bị che | Tạo request ID hoặc trạng thái tổng quát an toàn |
| File secret có mode rộng | Bỏ trống mode hoặc quyền cũ được giữ | Khai báo owner/group/mode và kiểm tra stat |
| Service không đọc file | Group membership/parent directory/policy sai | Kiểm tra process identity, traverse, ACL/SELinux |
| Vault plaintext bị commit | Chưa encrypt hoặc file sao chép rõ | Encrypt, xem lịch sử Git, rotate secret nếu đã lộ |
| CI giữ diff cũ | Job log/artifact retention dài | Hạn chế quyền đọc, retention và xử lý sự cố |
| API phản chiếu request | Server ghi body/header | no_log ở task và redaction phía server |
| Không review được file public | Tắt diff mọi task | Phân loại nội dung, bật diff chỉ nơi an toàn |

## 12. Bài tập tự kiểm tra

**Bài 1 — Phân biệt cơ chế.** Task template tạo file có database password. Vì sao nên dùng `diff: false` và `no_log: true` cùng lúc? Mỗi keyword chặn đường rò rỉ nào?

**Bài 2 — Debug.** Task upstream có `no_log: true` nhưng task sau dùng `debug: var=app_config`. Nếu object chứa secret, dữ liệu có thể lộ không? Vì sao?

**Bài 3 — Check và diff.** Phân biệt `--check` và `--diff`. Vì sao bật cùng lúc không tự làm playbook an toàn?

**Bài 4 — Secret trên command line.** CLI nhận password qua `--password`. Vì sao `no_log` chưa đủ? Nêu cách truyền credential ít lộ hơn.

**Bài 5 — Quyền file.** File credential thuộc `root:myapp` mode `0640`. Điều kiện nào cần thỏa để service account đọc được? Vì sao phải kiểm tra thư mục cha?

**Bài 6 — Vault.** Vault mã hóa file biến; sau khi template render trên managed node, file đích còn ciphertext Vault không? Cần kiểm soát gì?

**Bài 7 — Chẩn đoán.** Sau khi bật `no_log`, task API thất bại nhưng response body bị che. Hãy đề xuất output thay thế để vận hành mà không tiết lộ token.

**Bài 8 — Pipeline review.** Playbook quản lý 12 file, 10 file public và 2 file credentials. Đề xuất chính sách diff, no_log, check mode, quyền file và retention CI để reviewer vẫn đủ bằng chứng.

**Gợi ý đối chiếu:** (1) diff:false ẩn nội dung trước/sau; no_log hạn chế log result task. (2) Có, debug là task riêng. (3) check mô phỏng; diff hiển thị nội dung khác biệt. (4) argv có thể lộ qua process inspection; dùng credential helper/file descriptor/secret integration, stdin chỉ khi chương trình xử lý an toàn. (5) process thuộc group myapp, group có quyền đọc, toàn bộ thư mục cha cho phép traverse và policy khác không chặn. (6) File đích là dữ liệu đã giải mã; cần owner/group/mode, ACL/SELinux và bảo vệ runtime/log. (7) Trạng thái tổng quát, status code đã phân loại hoặc request ID không nhạy cảm. (8) Bật diff cho file public đã phân loại; tắt diff và no_log cho file secret; giới hạn quyền và retention log.

## Tổng kết

Diff và output giúp review, chẩn đoán, kiểm toán thay đổi, nhưng cũng có thể trở thành nơi rò rỉ credential. **`diff: false`** ngăn hiển thị phần khác biệt nội dung của task; **`no_log: true`** hạn chế log kết quả task. Hai cơ chế bổ sung cho nhau nhưng không thay thế Ansible Vault, secret manager, phân quyền file và kiểm soát runner. Tránh debug object chứa secret, không truyền password qua argv, hạn chế stdout/stderr và thông báo lỗi; phân loại file public với file nhạy cảm để chỉ bật diff ở nơi an toàn. Quy trình check mode cần xác định đúng host, hiểu task bị skip, thử trên staging và xác minh quyền cùng hậu điều kiện sau triển khai. Khi bảo vệ dữ liệu lúc lưu, lúc thực thi và lúc ghi log, đội DevOps vẫn có thể review thay đổi hữu ích mà không công bố bí mật qua đầu ra Ansible.
