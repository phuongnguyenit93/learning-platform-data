# Cấp inventory, cấu hình và bí mật vào container theo phạm vi cần thiết

## 1. Bài toán: cùng một execution environment, mỗi job chỉ nhận dữ liệu cần dùng

Ansible **Execution Environment (EE)** là container image đóng vai trò máy điều khiển Ansible. Image thường chứa `ansible-core`, `ansible-runner`, Python, collections và các thư viện cần thiết. Cách đóng gói này giúp laptop, runner CI và hệ thống điều phối sử dụng cùng bộ công cụ để quản trị nhiều máy nhất quán.

Nhưng có một khác biệt phải hiểu rõ: **image là bộ công cụ; inventory, cấu hình và thông tin xác thực là dữ liệu của lần chạy**. Ví dụ, cùng một image có thể triển khai ứng dụng ở staging hoặc production, nhưng không nên chứa sẵn cả hai bộ inventory, mật khẩu Vault, SSH private key hoặc kubeconfig production.

Một job triển khai staging chỉ cần biết những máy staging, cấu hình đã phê duyệt và credential của staging. Nếu mount toàn bộ thư mục `/home/automation/.ssh`, kho secrets hay toàn bộ workspace production vào container, một role/plugin bị lỗi hoặc mã không đáng tin có thể đọc nhiều dữ liệu hơn mức cần thiết.

Trong chương **Môi trường thực thi** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, ta sẽ tổ chức các đầu vào runtime để bảo toàn lợi ích của image tái lập được, đồng thời tuân thủ nguyên tắc **cấp đúng dữ liệu, đúng thời điểm, đúng phạm vi**.

Sau bài học, bạn có thể:

1. Phân biệt dữ liệu được đóng gói khi build EE với dữ liệu được truyền khi chạy.
2. Đặt inventory, `group_vars`, `host_vars` và `ansible.cfg` để Ansible nhìn thấy đúng đường dẫn trong container.
3. Cấp Vault password, SSH agent/key, kubeconfig hoặc cloud token mà không đưa bí mật vào image.
4. Dùng `ansible-navigator` với `--eei`, `--eev` và `--senv` để kiểm soát mount và biến môi trường.
5. Kiểm tra quyền truy cập, cấu hình đang có hiệu lực và phạm vi host trước khi chạy thay đổi.
6. Nhận diện các điểm rò rỉ qua logs, artifact, volume mount, runner và biến môi trường.

> **Ý chính:** “Mount chỉ đọc” bảo vệ tệp trên host khỏi thao tác ghi trong container, nhưng **không ngăn code trong container đọc hoặc sao chép nội dung**. Bảo mật vẫn cần image đáng tin, code được review, credentials giới hạn quyền và runner được cô lập.

## 2. EE chứa gì, runtime cần đưa vào gì?

| Thành phần | Nơi phù hợp | Lý do |
| --- | --- | --- |
| `ansible-core` và `ansible-runner` | EE image | Tái lập phiên bản runtime |
| Collections, Python/system dependencies | EE image | Chốt tính tương thích giữa playbook, modules và controller |
| Playbooks, roles và templates thuộc repository được phê duyệt | Project được checkout và mount vào EE | Dễ gắn commit với lần triển khai, có thể dùng chung image |
| `inventories/staging/hosts.yml` và biến không nhạy cảm | Project hoặc volume inventory đã giới hạn | Kiểm soát được tập máy, nhóm và cấu hình theo môi trường |
| `ansible.cfg` không chứa secrets | Project hoặc volume cấu hình đọc riêng | Dễ xác nhận cấu hình đang dùng |
| Tệp Vault đã mã hóa | Repository/project nếu chính sách cho phép | Có thể review cùng cấu hình, không chứa secret ở dạng plaintext |
| Vault password hoặc token giải mã | Secret store cấp cho job; volume/agent runtime | Không lưu khóa giải mã cùng dữ liệu đã mã hóa |
| SSH private key, SSH certificate, agent socket | Credential runtime hoặc SSH agent chuyên dụng | Giới hạn tuổi thọ, chủ thể và phạm vi host |
| Kubeconfig, cloud API token, chứng chỉ client | Credential runtime theo môi trường | Tránh phân phối quyền production cho mọi người dùng image |
| Job events, logs và artifacts | Kho kết quả riêng, có retention và quyền truy cập | Phục vụ kiểm toán nhưng có thể chứa dữ liệu nhạy cảm |

Các **controller-side plugins** như lookup, inventory, filter, connection và nhiều modules chạy `localhost` sử dụng dependencies bên trong EE. Module được chuyển sang managed node có thể cần Python hoặc thư viện trên **host đích**. Do đó, image chứa SDK để gọi cloud API trên controller không đồng nghĩa managed host cũng đã có SDK đó.

### Tại sao không build secret vào image?

Những cách như sau tạo rủi ro:

```dockerfile
# KHÔNG LÀM: ví dụ sai về bảo mật
COPY secrets/vault-password /opt/secrets/vault-password
ENV CLOUD_TOKEN=some-long-lived-token
```

Build image có thể ghi dữ liệu vào **layers, build cache, history hoặc registry**. Xóa tệp bằng một lớp Dockerfile phía sau không bảo đảm secret biến mất khỏi các lớp trước. Việc đẩy image lên registry hoặc chia sẻ với nhóm khác còn mở rộng phạm vi người có thể đọc dữ liệu.

Hãy build image từ dependencies và cấu hình **không chứa bí mật**, kiểm soát base image, phiên bản collections và ghi nhận image digest đã phê duyệt. Dữ liệu nhạy cảm chỉ được cấp tại runtime bởi hệ thống phát hành credential đáng tin cậy.

## 3. Ba câu hỏi trước khi đưa dữ liệu vào EE

Với từng tệp hoặc biến muốn đưa vào container, trả lời:

1. **Ai cần đọc nó?** Một task xác minh staging, toàn bộ playbook hay chỉ một plugin? Có thể chia thành job riêng để chỉ job cần quyền mới nhận credential không?
2. **Đọc từ đâu và trong bao lâu?** Dữ liệu nằm trong repository, volume read-only, secret store hay socket của agent? Sau job, dữ liệu có còn ở runner, log hoặc artifact không?
3. **Có thể gây tác động gì nếu bị lộ?** Inventory chỉ chứa hostname vẫn có thể tiết lộ topology; Vault password cho phép giải mã bí mật liên quan; SSH key, token cloud hoặc kubeconfig có thể cấp quyền thay đổi hệ thống.

Một ma trận tối thiểu:

| Loại job | Inventory | `ansible.cfg` | Secrets | Phạm vi đích |
| --- | --- | --- | --- | --- |
| Lint / syntax check không cần runtime secrets | Project mẫu hoặc staging nếu cần parser | Cấu hình kiểm tra | Không cấp production credentials | Không kết nối host |
| Xác minh biến staging | Chỉ staging | Cấu hình đã duyệt | Chỉ Vault password staging nếu biến kiểm tra yêu cầu giải mã | Có thể chạy local, không cần SSH |
| Kiểm tra host staging | Chỉ staging | Chính sách SSH/timeout staging | Credential SSH staging | Nhóm host staging |
| Triển khai staging | Chỉ staging | Cấu hình deploy staging | Credential staging theo quyền tối thiểu | Host được chọn, có giới hạn batch |
| Triển khai production | Chỉ production | Cấu hình production được phê duyệt | Credential production ngắn hạn / vault-id riêng | Protected job, nhóm host được phê duyệt |

`--limit` giúp Ansible chọn host cho **lần chạy**, nhưng không ngăn mã chạy trong EE đọc tệp inventory đã mount hoặc tự dùng credential rộng để kết nối sang nơi khác. Vì vậy cần giới hạn cả dữ liệu được mount lẫn quyền thực tế của credential.

## 4. Thư mục dự án mẫu cho staging

Giả sử nhóm có project:

```text
ansible-platform/
├── ansible.cfg
├── ansible-navigator.yml
├── playbooks/
│   ├── verify-runtime.yml
│   └── site.yml
└── inventories/
    └── staging/
        ├── hosts.yml
        └── group_vars/
            └── webservers/
                ├── 10-app.yml
                └── 90-vault.yml       # ĐÃ mã hóa bằng Ansible Vault

# Nằm ngoài repository, do CI secret manager cung cấp:
/srv/ci/job-102/private/
└── staging-vault-password
```

Trong repo chỉ có playbook, inventory staging, cấu hình Ansible không nhạy cảm và **Vault ciphertext**. Mật khẩu giải mã nằm trong thư mục private của chính job, có quyền đọc giới hạn; không commit vào Git hay đưa vào artifact. Các đường dẫn `/srv/ci/job-102/private` là **minh họa Linux runner**, phải thay bằng đường dẫn thực do CI cung cấp.

### 4.1. Inventory và group_vars

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        stage-web-01:
          ansible_host: 192.0.2.11
        stage-web-02:
          ansible_host: 192.0.2.12
```

Các IP thuộc dải tài liệu `192.0.2.0/24`, không phải máy production.

`inventories/staging/group_vars/webservers/10-app.yml`:

```yaml
---
app_name: catalog
app_listen_port: 8080
deployment_environment: staging
```

`inventories/staging/group_vars/webservers/90-vault.yml` là tệp **đã mã hóa toàn bộ**, có thể chứa các biến dạng `vault_app_api_token` hoặc các credentials mà role cụ thể thực sự cần. Chỉ dùng:

```bash
# Thao tác chuẩn bị ngoài CI, trên máy được phép quản lý secret.
ansible-vault create inventories/staging/group_vars/webservers/90-vault.yml
```

Không ghi lại giá trị rõ của Vault password hoặc token vào ví dụ. Trong quy trình thực, cần tách `vault-id` theo môi trường nếu có nhiều khóa, tránh dùng một khóa giải mã chung cho staging và production.

**Cảnh báo:** Ansible Vault mã hóa bí mật khi lưu trữ. Khi tệp được giải mã bên trong EE, task/plugin có quyền vẫn đọc được dữ liệu rõ. `no_log: true` giúp hạn chế in dữ liệu trong task nhạy cảm, nhưng không cô lập secret khỏi code đang thực thi.

### 4.2. Cấu hình Ansible không chứa secret

`ansible.cfg` đặt tại thư mục gốc project:

```ini
[defaults]
host_key_checking = True
interpreter_python = auto_silent
timeout = 20

[ssh_connection]
pipelining = True
```

Không đặt `inventory = ...` cố định trong `ansible.cfg` nếu cùng project phục vụ nhiều môi trường; người chạy phải chọn rõ `-i inventories/staging/hosts.yml` hay inventory production tương ứng. Không nhúng mật khẩu, private key hoặc token vào `ansible.cfg`.

Ansible tìm cấu hình theo thứ tự: biến môi trường `ANSIBLE_CONFIG`, `ansible.cfg` của thư mục làm việc hiện tại, `~/.ansible.cfg`, rồi `/etc/ansible/ansible.cfg`; tệp đầu tiên phù hợp được sử dụng. Vì vậy, khi chạy trong EE phải kiểm tra **đường dẫn và working directory bên trong container**, không chỉ nhìn file trên host.

Lưu ý khác: `ansible-navigator.yml` là **settings của công cụ chạy EE**, còn `ansible.cfg` là **settings của Ansible**. Hai tệp có cú pháp và mục đích khác nhau.

## 5. Kiểm soát EE bằng `ansible-navigator`

Ansible Navigator hỗ trợ quản lý việc chạy playbook trong EE bằng Podman hoặc Docker. Thư mục project/playbook thường được mount tự động theo cơ chế của Navigator. Các thư mục **ngoài project**, đặc biệt là tệp bí mật, cần được đưa vào riêng.

Ví dụ `ansible-navigator.yml` ở project root:

```yaml
---
ansible-navigator:
  mode: stdout
  execution-environment:
    enabled: true
    container-engine: podman
    image: registry.example.invalid/team/ansible-ee:approved-tag
    pull:
      policy: missing
  logging:
    level: warning
```

Đây là cấu hình **minh họa**; registry và tag phải được thay bằng image thực đã review. Để tăng khả năng tái lập, pipeline nên dùng **digest image** đã phê duyệt, ví dụ dạng `registry.example.invalid/team/ansible-ee@sha256:<digest>`. Đừng sử dụng `latest` hoặc image không rõ người phát hành để chạy credential production.

Các lựa chọn điều khiển thường gặp:

| Tuỳ chọn | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `--ee` | Bật/tắt chạy trong EE | Mặc định thường bật với Navigator |
| `--eei` | Chọn image | Trỏ đến image/tag/digest đã được phê duyệt |
| `--eev` | Bind mount đường dẫn host vào container | Chỉ cấp tệp/thư mục cần thiết, kèm `ro` khi có thể |
| `--senv` | Đặt biến môi trường bên trong EE | Chỉ định **đường dẫn trong container**, không đưa secret value vào CLI |
| `--penv` | Truyền một biến môi trường đã tồn tại từ host | Chỉ dùng với biến đã được cho phép; tránh truyền cả môi trường |
| `--mode stdout` | In output trực tiếp trong terminal/CI | Phù hợp pipeline phi tương tác |
| `--pull-policy` | Xác định hành vi pull image | Chọn chính sách phù hợp với image được quản lý |

`--eev` có cú pháp khái quát:

```text
--eev "<host_path>:<container_path>:ro"
```

Với Podman bật SELinux, một số môi trường còn cần tùy chọn gắn nhãn `:Z` hoặc `:z` phù hợp. Không tự thêm `Z` vào đường dẫn thư mục dùng chung hoặc secret store nếu chưa hiểu tác động relabel đến quyền truy cập của những tiến trình khác.

## 6. Ví dụ cấp Vault password bằng bind mount chỉ đọc

Tệp `90-vault.yml` được lấy từ project; **mật khẩu giải mã** được cấp ngoài repo. Giả sử CI tạo một tệp password chỉ riêng job tại đường dẫn trong biến `CI_VAULT_PASS_FILE`. Tệp được secret manager tạo ra với quyền truy cập tối thiểu; ví dụ ở đây **không thực hiện việc tạo hoặc ghi secret**.

Từ thư mục `ansible-platform/` trên Linux runner:

```bash
# CI đã cấp sẵn các biến, không hardcode secret:
# EE_IMAGE = image được phê duyệt
# CI_VAULT_PASS_FILE = đường dẫn tuyệt đối đến file password riêng của job

test -r "$CI_VAULT_PASS_FILE"

ansible-navigator run playbooks/verify-runtime.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout \
  --eei "$EE_IMAGE" \
  --eev "$CI_VAULT_PASS_FILE:/run/ci-secrets/vault-password:ro" \
  --senv ANSIBLE_VAULT_PASSWORD_FILE=/run/ci-secrets/vault-password
```

Điều quan trọng là hai đường dẫn không giống nhau:

```text
Host / runner:
  /srv/ci/job-102/private/staging-vault-password
              |
              |  bind mount chỉ đọc
              v
Bên trong EE:
  /run/ci-secrets/vault-password
              |
              |  ANSIBLE_VAULT_PASSWORD_FILE
              v
  Ansible giải mã các file Vault trong inventory staging
```

Không đặt `ANSIBLE_VAULT_PASSWORD_FILE` thành đường dẫn host nếu container không có đường dẫn đó. `--senv` ở ví dụ chỉ truyền **đường dẫn** mà Ansible dùng để tìm file password, không truyền chính nội dung password trên command line.

**Điều kiện kiểm tra trước khi chạy:** `CI_VAULT_PASS_FILE` phải trỏ đến file có thật, runner có quyền đọc và container có thể truy cập sau khi mount; UID/GID, user namespace, SELinux/AppArmor có thể chặn dù file tồn tại. Nếu hệ thống dùng `vault-id` nhiều môi trường, cần cấp đúng password file/secret cho đúng `vault-id`, không dựa vào một khóa duy nhất dùng mọi nơi.

### Khi chỉ cần cú pháp mà không cần secret

Đối với job lint/syntax-check không cần xử lý nội dung Vault thực, nên cố gắng tách check thành bước không cấp credential. Tuy nhiên **một số thao tác parse inventory/vars có thể cần giải mã Vault**. Nếu lệnh yêu cầu password, không tự cấp password production vào job chạy code từ pull request chưa được tin cậy; thay vào đó, kiểm tra phần không nhạy cảm hoặc dùng inventory thử nghiệm chuyên cho kiểm tra.

## 7. Playbook kiểm tra “runtime wiring” mà không SSH tới host

`playbooks/verify-runtime.yml`:

```yaml
---
- name: Kiểm tra inventory và biến trong execution environment
  hosts: webservers
  connection: local
  gather_facts: false
  tasks:
    - name: Xác minh biến và Vault đã được nạp, không hiển thị token
      ansible.builtin.assert:
        that:
          - app_name == 'catalog'
          - deployment_environment == 'staging'
          - app_listen_port | int >= 1
          - app_listen_port | int <= 65535
          - vault_app_api_token | default('') | length > 0
        quiet: true
        fail_msg: "Thiếu biến hoặc không thể sử dụng giá trị Vault staging"
      no_log: true

    - name: Chỉ hiển thị dữ liệu không nhạy cảm
      ansible.builtin.debug:
        msg: >-
          inventory_hostname={{ inventory_hostname }}
          env={{ deployment_environment }}
          app={{ app_name }}
          port={{ app_listen_port }}
```

Với `connection: local`, các task trên chạy tại controller (bên trong EE), được lặp theo từng host thuộc `webservers`. Đây là phép kiểm tra **khả năng nạp inventory và giải mã biến**, chưa kiểm tra kết nối SSH hay trạng thái dịch vụ ở các máy đích. Mẫu này giả định inventory không đặt `ansible_connection` cùng tên với một phương thức khác có độ ưu tiên cao hơn play keyword.

Không in `vault_app_api_token` ra output; chỉ kiểm tra có thể dùng giá trị khi giải mã. `no_log: true` áp dụng cho task assert nhạy cảm. Nếu người học chưa có secret Vault, có thể tạo **một biến test không nhạy cảm** trong inventory lab riêng để học cơ chế mount mà không dùng password thật.

### Kiểm tra trước và sau khi chạy

```bash
# Xác nhận image và công cụ đã sẵn sàng.
ansible-navigator --version
ansible-navigator images --eei "$EE_IMAGE" --mode stdout

# Cú pháp: kiểm tra tại phiên bản ansible-core và collections trong EE.
ansible-navigator run playbooks/verify-runtime.yml \
  -i inventories/staging/hosts.yml \
  --eei "$EE_IMAGE" \
  --mode stdout --syntax-check

# Thực thi phép kiểm tra local, dùng file Vault password mount chỉ đọc.
ansible-navigator run playbooks/verify-runtime.yml \
  -i inventories/staging/hosts.yml \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_VAULT_PASS_FILE:/run/ci-secrets/vault-password:ro" \
  --senv ANSIBLE_VAULT_PASSWORD_FILE=/run/ci-secrets/vault-password
```

`--syntax-check` xác minh cách phân tích playbook; nó không đảm bảo Vault đã giải mã, SSH khả dụng hoặc modules có quyền thay đổi hệ thống thật. Với các lệnh cần Vault, syntax-check có thể yêu cầu password nếu task/vars được Ansible xử lý theo cách cần giải mã.

## 8. Đưa `ansible.cfg` và inventory nằm ngoài project vào container

Một số tổ chức lưu inventory và `ansible.cfg` trong workspace được quản trị riêng, không nằm cùng project. Khi đó cần mount rõ đường dẫn host thành đường dẫn **bên trong EE**, sau đó trỏ Ansible đến đường dẫn nội bộ.

Ví dụ minh họa:

```bash
# Những biến này do hệ thống CI cấp, không chứa secret value:
# CI_CONFIG_DIR=/srv/ci/job-102/config
# CI_INVENTORY_DIR=/srv/ci/job-102/inventory

ansible-navigator run playbooks/site.yml \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_CONFIG_DIR:/run/ci-config:ro" \
  --eev "$CI_INVENTORY_DIR:/run/ci-inventory:ro" \
  --senv ANSIBLE_CONFIG=/run/ci-config/ansible.cfg \
  -i /run/ci-inventory/staging/hosts.yml \
  --list-hosts
```

Mẫu này phù hợp khi inventory đã được phát hành và kiểm duyệt như một input độc lập. Đối với playbook có `group_vars`/`host_vars`, phải mount **đúng cấu trúc thư mục**, không chỉ copy mỗi `hosts.yml` rồi bỏ quên biến nhóm.

Khi project được Navigator mount tự động, đừng thêm một bind mount chồng lên đúng đường dẫn project trong container nếu chưa kiểm tra layout. Một mount chồng có thể che các tệp có sẵn. Hãy xác nhận đường dẫn bằng phép kiểm tra chỉ đọc rồi cố định conventions trong CI.

### Vì sao thay đường dẫn có thể làm đổi kết quả?

Ansible xử lý các đường dẫn theo **filesystem của tiến trình đang chạy**. Ví dụ:

```yaml
vars:
  config_template: /home/ci/job-102/templates/web.conf.j2
```

Giá trị trên là đường dẫn máy host; nếu không có trong EE thì task `template`/`lookup('file')` có thể thất bại. Nên dùng:

```yaml
vars:
  config_template: "{{ playbook_dir }}/../templates/web.conf.j2"
```

hoặc một đường dẫn tuyệt đối đã được mount theo chính sách. Tương tự, `ANSIBLE_CONFIG`, `ansible_ssh_private_key_file` và `KUBECONFIG` phải chỉ đến đường dẫn mà tiến trình **bên trong container** nhìn thấy.

### Tự xác nhận cấu hình đang hoạt động

Không dựa vào việc file tồn tại trên host. Trong EE, chạy các công cụ kiểm tra:

```bash
ansible-navigator config --eei "$EE_IMAGE" --mode stdout
ansible-navigator exec --eei "$EE_IMAGE" -- \
  ansible-config dump --only-changed
```

Các lệnh xem cấu hình có thể hiển thị giá trị được đặt qua environment/INI, nên chỉ chạy trong job được phép và không tải output nhạy cảm lên artifact công khai. Nếu đã sử dụng `--eev` hoặc `--senv` cho job, cần truyền **cùng cấu hình runtime** cho những lệnh kiểm tra; nếu không, kết quả chỉ phản ánh một container khác không có các mounts cần thiết.

## 9. Cấp SSH credential theo phạm vi cần thiết

Quản lý hosts Linux từ EE thường cần SSH. Có hai hướng phổ biến:

### 9.1. SSH agent chuyên dụng của job

`ansible-navigator` có cơ chế hỗ trợ `ssh-agent`: công cụ có thể chuyển tiếp socket để SSH client trong EE yêu cầu agent ký khi thiết lập kết nối. Ưu điểm là **không cần đặt private key dạng tệp vào filesystem của EE**. Tuy nhiên, một plugin hoặc bước chạy không đáng tin **có thể yêu cầu agent ký trong thời gian socket còn truy cập được**.

Quy trình đề xuất:

1. Cấp cho job một key/certificate giới hạn phạm vi host và thời hạn, hoặc dùng agent riêng được nạp một key phù hợp.
2. Chỉ cho EE đang chạy playbook được truy cập agent socket.
3. Giới hạn tài khoản SSH, `sudo/become`, firewall/network và inventory tương ứng với đúng môi trường.
4. Kết thúc job thì dừng agent hoặc thu hồi phiên/certificate theo cơ chế đã thiết lập.

**Không tự động chuyển tiếp SSH agent cá nhân có nhiều keys sang job CI.** Navigator trong một số phiên bản còn hỗ trợ mount các tệp `~/.ssh` vào container; vì vậy phải xem cài đặt thực tế và tài khoản chạy Navigator. Để đáp ứng chính sách tối thiểu, dùng một runner/job user riêng thay vì môi trường developer chứa nhiều private keys.

### 9.2. Tệp key mount chỉ đọc

Nếu hệ thống yêu cầu tệp private key do secret manager cấp ngắn hạn, mount **đúng một tệp**, không mount cả thư mục lưu nhiều keys:

```bash
# CI_SSH_KEY_FILE là đường dẫn tệp riêng của job.
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_SSH_KEY_FILE:/run/ci-ssh/id_ed25519:ro" \
  --senv ANSIBLE_PRIVATE_KEY_FILE=/run/ci-ssh/id_ed25519 \
  --list-hosts
```

Lệnh `--list-hosts` **chỉ kiểm tra phạm vi host**, chưa thử đăng nhập SSH. Trước khi thực thi playbook thay đổi, chạy một playbook **chỉ đọc** như `ansible.builtin.wait_for_connection` trên môi trường staging và có giới hạn host.

Đối với SSH file permissions, OpenSSH thường yêu cầu private key không được mở cho user khác. Nếu mount read-only nhưng owner/mode hoặc user namespace không khớp, SSH có thể từ chối key. Cần xử lý quyền trên runner và mapping user/container đúng cách; không dùng `chmod 777` hoặc chuyển quyền sở hữu của cả thư mục secrets để chữa lỗi.

### 9.3. Kiểm tra host key

Credential đúng mà host key verification bị tắt vẫn có rủi ro kết nối nhầm hoặc bị giả mạo. Trên runner, sử dụng `known_hosts` đã được xác minh độc lập hoặc SSH certificate host CA đã được quản trị. Nếu cần đưa `known_hosts` vào EE, mount file **chỉ đọc** riêng. Không sử dụng `StrictHostKeyChecking=no` hoặc `ANSIBLE_HOST_KEY_CHECKING=False` như cách cấu hình production mặc định.

## 10. Kubeconfig, cloud credentials và CA certificates

Không phải mọi playbook đều SSH tới managed nodes. Các collection quản lý cloud, network API hoặc Kubernetes có thể chạy trên `localhost` bên trong EE và dùng credentials của API.

| Nhu cầu | Cấp cho container | Lưu ý |
| --- | --- | --- |
| Kubernetes API | Kubeconfig riêng cluster/job hoặc workload identity | Mount read-only; `KUBECONFIG` phải trỏ đường dẫn trong EE; kiểm tra context và RBAC |
| AWS | STS credentials tạm thời / OIDC federation | Quyền IAM hẹp, TTL ngắn; không bake access key vào image |
| API có mTLS | Client cert/key và CA bundle theo job | Chỉ mount các tệp cần; kiểm tra hostname/chain |
| Ansible Vault | Password file hoặc công cụ giải mã được phép | Dùng đúng vault-id và chỉ cấp trong job cần giải mã |
| Inventory plugin động | API token/cloud identity theo loại plugin | Có thể truy vấn nhiều host; giới hạn quyền và vùng account/region |

Ví dụ Kubernetes:

```bash
ansible-navigator run playbooks/k8s-read-only.yml \
  -i 'localhost,' \
  --eei "$EE_IMAGE" --mode stdout \
  --eev "$CI_KUBECONFIG_FILE:/run/ci-kube/config:ro" \
  --senv KUBECONFIG=/run/ci-kube/config
```

Playbook `k8s-read-only.yml` trong ví dụ là **tài liệu minh họa**, dùng `kubernetes.core.k8s_info` để đọc tài nguyên và không thực hiện thay đổi. Nó yêu cầu EE image đã có `kubernetes.core` và Python Kubernetes client tương thích. Truyền đúng file kubeconfig không tự cấp quyền: API server vẫn kiểm tra authentication, certificate, namespace và RBAC.

**Chú ý kubeconfig phức tạp:** nếu kubeconfig tham chiếu client certificate, key hoặc executable plugin bằng đường dẫn ngoài file, chỉ mount mỗi kubeconfig có thể chưa đủ. Cần cung cấp các dependency được tham chiếu theo đường dẫn trong EE và đảm bảo plugin xác thực có trong image; hoặc dùng kubeconfig/job identity tự chứa những thông tin cần thiết theo chính sách an toàn.

Không mount `$HOME/.aws`, `$HOME/.kube` hoặc toàn bộ `/etc/ssl` vào mọi job chỉ vì một playbook cần một credential. Có thể thiết kế một volume/secret riêng cho mỗi môi trường và một CA bundle được kiểm soát.

## 11. So sánh bind mount, biến môi trường và secret injection

| Phương pháp | Ưu điểm | Hạn chế/rủi ro | Phù hợp |
| --- | --- | --- | --- |
| **Bind mount tệp read-only** | Đường dẫn rõ, không phải đưa nội dung qua CLI | Code trong EE vẫn đọc được tệp; lệ thuộc quyền filesystem và SELinux | Vault password file, kubeconfig, cert/key |
| **SSH agent socket** | Private key không cần xuất hiện dưới dạng file trong EE | Code được mount socket có thể yêu cầu ký trong thời gian phiên mở | SSH đến managed hosts |
| **Environment variables** | Tích hợp tốt với SDK và CI | Có thể bị log, lộ cho process cùng quyền hoặc bị đọc bởi code trong job | Token tạm thời, thông số endpoint/region |
| **Credential injection của automation controller** | Tập trung quyền truy cập và audit, scope theo job template | Cần cấu hình credential type, role và job riêng phù hợp | AWX/Red Hat Ansible Automation Platform |
| **Image layer** | Trông đơn giản lúc build | Dữ liệu có thể bị lưu trong layers/cache/registry | **Không dùng cho bí mật** |

Nếu dùng Ansible Runner/AWX/AAP, hệ thống điều phối thường tạo một **private data directory** và quản lý cách đưa project, inventory, env và credentials vào job. Các đường dẫn như `env/envvars`, `env/passwords` hoặc thư mục artifacts là cơ chế runtime của Ansible Runner, **không phải vị trí để commit bí mật vào repository**. Khi dùng automation controller, nên sử dụng hệ thống credential/job templates của nền tảng thay vì tự phát triển một cách mount secrets khó kiểm toán.

Ansible Runner cũng hỗ trợ `container_volume_mounts` và các cấu hình liên quan container isolation. Tên tham số và cách truyền có thể khác CLI của Navigator; không lấy trực tiếp flag `--eev` của Navigator áp vào Runner rồi mặc định chúng tương đương.

## 12. Giới hạn container đúng mức

Một EE là container chạy **mã Ansible đã được phép**, không mặc nhiên là môi trường sandbox chống lại code độc hại. Ansible roles, modules, lookup plugins, filters và inventory plugins có thể thực thi mã hoặc đọc dữ liệu controller tùy loại và quyền.

Để giảm bề mặt rủi ro:

- Dùng image được duyệt, pin version/digest và review các collections/roles có thể được thực thi.
- Chạy runner với quyền hệ điều hành thấp nhất phù hợp; ưu tiên rootless container runtime khi nền tảng hỗ trợ.
- Chỉ mount các file/thư mục cần dùng; áp dụng `ro` khi không cần ghi. Không mount Docker/Podman socket hoặc thư mục host nhạy cảm cho job thông thường.
- Không cấp `--privileged`, quyền host filesystem hay network rộng khi playbook không cần.
- Giới hạn egress/network để code trong EE không dễ gửi dữ liệu ra đích ngoài phạm vi.
- Chia staging/production thành jobs, credentials, vault-ids và mạng truy cập riêng; production yêu cầu nguồn code đã được review và bước phê duyệt.
- Giới hạn thời hạn credential; dọn secret file/sockets sau job và lưu kết quả chạy theo retention được duyệt.

Đặc biệt, **read-only bind mount không ngăn việc đọc và gửi đi nội dung**. Nếu mount cùng lúc inventory production, Vault password production và SSH private key production vào một EE không đáng tin, attacker có đủ dữ liệu để mở rộng phạm vi ảnh hưởng. Phân tách các job và dữ liệu là cơ chế kiểm soát cốt lõi.

### Gắn nhãn SELinux và quyền filesystem

Với Podman trên hệ thống bật SELinux, bind mount có thể bị từ chối vì label của host không tương thích. Một số ví dụ dùng `:z` (chia sẻ) hoặc `:Z` (riêng) để relabel, có thể kết hợp `ro`. Tuy nhiên việc relabel **có thể làm thay đổi context thật trên host**, gây lỗi cho dịch vụ khác sử dụng cùng đường dẫn. Đối với secret store hoặc file được quản lý tập trung, ưu tiên cơ chế injection/mount được nền tảng hỗ trợ và phối hợp với quản trị viên trước khi đổi label.

Khi gặp `Permission denied`, kiểm tra user trong container, UID/GID mapping, quyền đọc file, security context và thư mục cha. Không tắt SELinux/AppArmor hay dùng `chmod 777` để giải quyết nhanh.

## 13. Kiểm tra đầu vào và kết quả trước khi triển khai thật

Nên xây dựng quy trình “cấp theo nhu cầu” có nhiều cổng kiểm tra:

```mermaid
flowchart TD
    A["CI nhận commit đã được phê duyệt"] --> B["Xác minh EE image digest"]
    B --> C["Chọn inventory + config đúng môi trường"]
    C --> D["Kiểm tra lint / syntax mà không cấp secret nếu có thể"]
    D --> E{"Đúng cluster/nhóm host và quyền?"}
    E -- Không --> STOP["Dừng job"]
    E -- Có --> F["Secret broker cấp đúng credential, TTL ngắn"]
    F --> G["Mount tệp tối thiểu hoặc chuyển agent/socket"]
    G --> H["Chạy preflight chỉ đọc trong EE"]
    H --> I{"Readback và kết nối đạt?"}
    I -- Không --> STOP
    I -- Có --> J["--check/--diff nếu module hỗ trợ"]
    J --> K["Thực thi batch được duyệt"]
    K --> L["Health check, audit, xóa secret tạm"]
```

### Những phép kiểm tra cần tách rõ

| Kiểm tra | Điều xác nhận được | Điều chưa xác nhận được |
| --- | --- | --- |
| `ansible-navigator images` | Image đã được cung cấp, có thể xem metadata | Image tự động đáng tin hoặc mọi dependencies đúng |
| `--syntax-check` | Playbook có thể được phân tích với runtime hiện có | Host, credentials và cấu hình đích đã hoạt động |
| `--list-hosts` | Ansible sẽ chọn host nào theo inventory và `--limit` | Credential không thể truy cập host ngoài danh sách |
| Kiểm tra vars trong EE | Đường dẫn và Vault có thể đọc được trong scope đã cấp | Giá trị bí mật có quyền truy cập phù hợp hay không |
| `ansible-config dump --only-changed` | Các cấu hình Ansible hiện có và nguồn thay đổi | Không có cấu hình khác gây ảnh hưởng runtime |
| Playbook chỉ đọc | Kết nối và một số quyền API/SSH khả dụng | Mọi hành động thay đổi đều an toàn |
| `--check --diff` | Xem trước thay đổi khi modules hỗ trợ | Cam kết không phát sinh side effect hoặc rollout thực sẽ giống hệt |

Đừng tải toàn bộ đầu ra `ansible-inventory --host` hoặc `--list` lên hệ thống log công khai: khi Vault password đã được cung cấp, công cụ có thể hiển thị biến đã giải mã. Dùng `--graph` để xem cây nhóm; nếu cần kiểm tra host vars, chỉ trích lọc đúng các trường không nhạy cảm và bảo vệ log.

### Kết quả có thể ghi vào báo cáo CI

Thay vì xuất nội dung credentials, báo cáo nên có:

- Commit và image digest được dùng.
- Tên environment, inventory source và `--limit` đã duyệt.
- Kết quả syntax/readiness/check mode ở mức tổng hợp.
- Số host thành công/thất bại, thời điểm triển khai và mã job.
- Phiên bản Ansible/collections đã được xác minh.
- Dấu vết phê duyệt và vị trí log được kiểm soát truy cập.

Không ghi token, SSH private key, Vault password hoặc toàn bộ inventory bí mật vào báo cáo.

## 14. Lỗi thường gặp khi cấp dữ liệu vào EE

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Unable to parse inventory` hoặc không thấy group_vars | Sai đường dẫn inventory trong EE, mount thiếu thư mục group_vars | Xem đường dẫn bên trong container, mount cả cây inventory cần thiết và kiểm tra `--graph` |
| Playbook đọc được trên host nhưng EE báo `file not found` | Tác vụ dùng đường dẫn tuyệt đối của host không tồn tại trong EE | Dùng `playbook_dir` hoặc mount đúng đường dẫn và chỉ rõ path nội bộ |
| `ansible.cfg` không có hiệu lực | File không ở working directory của EE hoặc `ANSIBLE_CONFIG` trỏ path sai | Kiểm tra `ansible-config dump --only-changed` trong cùng cấu hình runtime |
| `Attempting to decrypt but no vault secrets found` | Không mount password, sai `ANSIBLE_VAULT_PASSWORD_FILE` hoặc vault-id | Mount file riêng job, trỏ đúng path container, dùng đúng vault-id |
| `Permission denied` khi đọc file secret | UID/GID mapping, file mode hoặc SELinux label | Kiểm tra quyền file, thư mục cha và chính sách container; không mở quyền toàn cục |
| SSH báo `UNPROTECTED PRIVATE KEY FILE` | Key file có quyền quá rộng trong EE | Cấp file mode phù hợp trên runner và điều chỉnh cách mount/user namespace |
| SSH báo `Permission denied (publickey)` | Agent socket không đến được EE, key/cert không khớp hoặc host không tin CA | Kiểm tra agent, principal, known_hosts và account theo job |
| AWS/Kubernetes module không tìm thấy credential | Không cấp biến môi trường hoặc kubeconfig trong EE | Truyền đúng biến/volume, kiểm tra thời hạn và quyền token |
| Mount `:ro` nhưng task vẫn đọc được secret | Đây là hành vi đúng: read-only chặn **ghi**, không chặn đọc | Chỉ mount cho job/code cần dùng, phân quyền và giảm thời gian sống credential |
| Log CI vô tình chứa secret | `debug`, verbose, callback, event artifacts hoặc lệnh shell | Dừng job, thu hồi credential, khóa quyền log, sửa task/retention |
| Lệnh kiểm tra và lệnh chạy dùng kết quả khác nhau | Hai lệnh có image, mounts, working directory hoặc env khác nhau | Chuẩn hóa command/settings và so sánh runtime hiệu lực |
| EE tự dùng SSH key cá nhân | Navigator có thể chuyển tiếp agent/mount `~/.ssh` theo mặc định | Dùng runner riêng với agent/key job-scoped, rà soát tùy chọn và logs |

### Khi phát hiện bí mật bị lộ

1. Dừng job và cô lập runner, chặn cấp thêm credential vào cùng workflow.
2. Thu hồi token/session nếu nhà cung cấp hỗ trợ; xoay vòng password và keys có thể đã lộ.
3. Kiểm tra audit logs, các host/API đã được truy cập và tài nguyên thay đổi.
4. Xử lý logs/artifacts chứa dữ liệu nhạy cảm theo chính sách lưu giữ và ứng phó.
5. Điều chỉnh mount, scope, TTL, image trust và nguồn code trước khi chạy lại.

Việc hủy container hoặc xóa file secret trên runner **không hoàn tác** những thay đổi hạ tầng mà credential đã thực hiện, cũng không thu hồi bản sao dữ liệu đã bị exfiltrate.

## 15. Bài tập thực hành

### Bài tập 1 — Chọn dữ liệu cho từng job

Cho ba job: `lint-on-pr`, `verify-staging` và `deploy-production`. Hãy quyết định job nào cần inventory, `ansible.cfg`, tệp Vault mã hóa, Vault password, SSH agent hoặc kubeconfig. Giải thích vì sao job lint từ PR chưa được tin cậy không nên nhận credential production.

### Bài tập 2 — Phân biệt host path và container path

Giả sử CI có file tại `/srv/ci/job-102/private/staging-vault-password` và mount thành `/run/ci-secrets/vault-password`. Hãy viết `--eev` và `--senv` thích hợp. Nêu kết quả dự kiến nếu đặt `ANSIBLE_VAULT_PASSWORD_FILE` thành đường dẫn của host mà container không thấy.

### Bài tập 3 — Xác minh inventory và Vault

Dùng project mẫu (hoặc cấu trúc tương đương trên máy lab), tạo một file Vault được mã hóa chứa biến **test** `vault_app_api_token`. Chạy `--syntax-check`, `verify-runtime.yml` và `ansible-inventory --graph` trong EE. Kiểm tra playbook xác minh biến mà không in giá trị test secret.

### Bài tập 4 — Kiểm soát đường dẫn cấu hình

Di chuyển `ansible.cfg` ra ngoài project vào thư mục cấu hình riêng của lab. Hãy xác định mount chỉ đọc và `ANSIBLE_CONFIG` trong EE để Ansible dùng đúng file. So sánh `ansible-config dump --only-changed` khi có và không có mount.

### Bài tập 5 — Thiết kế credential SSH và Kubernetes

Vẽ hai đường cấp quyền: `CI → SSH agent → EE → staging hosts` và `CI → kubeconfig riêng staging → EE → Kubernetes API`. Xác định bước nào cần private key, socket hoặc token; phân tích vì sao mount cả `~/.ssh` hoặc `~/.kube` vào mọi job là quá rộng.

### Bài tập 6 — Sửa một thiết kế không an toàn

Một team build EE chứa `secrets/`, chạy Podman với `--privileged`, mount `$HOME` dạng read-write, bật `ANSIBLE_HOST_KEY_CHECKING=False` và ghi stdout vào artifact công khai. Hãy đề xuất cấu trúc thay thế: image chỉ chứa dependencies, mounts read-only theo job, credentials tạm thời, host key verification và log riêng có retention.

### Câu hỏi tự đánh giá

1. Vì sao EE image nên đóng gói collections, nhưng không nên đóng gói Vault password?
2. Bind mount `:ro` có ngăn một plugin độc hại sao chép bí mật ra ngoài không? Vì sao?
3. Sự khác nhau giữa `ansible-navigator.yml` và `ansible.cfg` là gì?
4. Khi `ansible.cfg` nằm ngoài project, bạn cần thêm những tham số nào để Ansible trong EE đọc được nó?
5. `--limit webservers` có giới hạn quyền thật của token cloud hoặc SSH key không?
6. SSH agent giúp không phải mount private key file, nhưng vẫn có rủi ro nào nếu job không đáng tin được truy cập socket?
7. Tại sao chạy thành công `--syntax-check` chưa đủ để khẳng định playbook có thể kết nối staging?
8. Một kubeconfig tham chiếu client certificate nằm ngoài file có thể gặp lỗi gì khi chỉ mount tệp kubeconfig?
9. Tại sao cần kiểm tra đường dẫn và UID/GID **bên trong container**, không chỉ trên máy host?

## 16. Ghi nhớ khi vận hành

Một execution environment đáng tin cậy cần tách **runtime bất biến** khỏi **đầu vào của từng job**. Image chứa Ansible, collections và dependencies được phê duyệt. Repository/project cung cấp playbook, roles và các cấu hình không nhạy cảm. Inventory, `ansible.cfg` và bí mật được cấp qua đường dẫn/container mounts hoặc credential injection đúng phạm vi, chỉ trong thời điểm cần thiết. Xác minh đường dẫn bên trong EE, dùng mounts đọc riêng khi phù hợp, hạn chế credential theo môi trường và chạy preflight chỉ đọc trước mọi thay đổi. Khi dùng Navigator, phân biệt `--eei` (image), `--eev` (mount), `--senv`/`--penv` (environment), cùng `ANSIBLE_CONFIG` và `ANSIBLE_VAULT_PASSWORD_FILE`. Sau job, thu hồi quyền khi hỗ trợ, dọn dữ liệu tạm và kiểm soát logs/artifacts để giữ quá trình tự động hóa cấu hình nhiều máy nhất quán, có thể kiểm toán.

### Tài liệu tham khảo chính thức

- [Ansible: Getting Started with Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/)
- [Ansible: Running Your Execution Environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html)
- [Ansible Navigator: Configuration — `--eei`, `--eev`, `--senv`, `--penv`](https://docs.ansible.com/projects/navigator/settings/)
- [Ansible Navigator: FAQ — `ansible.cfg`, SSH agent và Vault password](https://docs.ansible.com/projects/navigator/faq/)
- [Ansible Navigator: Subcommands](https://docs.ansible.com/projects/navigator/subcommands/)
- [Ansible: Configuration File Precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible: General Precedence Rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible: Using Variables and Inventory](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible: Vault Guide](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
- [Ansible: Controlling Sensitive Logging](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible Runner: Usage and Container Isolation](https://ansible.readthedocs.io/projects/runner/en/latest/)
