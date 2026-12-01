# Đánh giá `ansible-pull` cho mô hình máy đích chủ động lấy cấu hình

## Mục tiêu học tập

Sau bài này, bạn có thể giải thích kiến trúc pull của Ansible; phân biệt nó với mô hình push; thiết kế repository và playbook chạy cục bộ; lựa chọn revision; cấu hình scheduler; bảo vệ credential/Vault; thu thập log; và đánh giá khi nào mô hình này phù hợp với hạ tầng.

## 1. Push và pull khác nhau như thế nào?

Trong mô hình Ansible **push** phổ biến, control node giữ inventory và playbook, kết nối tới managed node để thực thi task. Người vận hành hoặc automation controller bắt đầu lượt chạy từ trung tâm.

Với `ansible-pull`, mỗi node tự lấy playbook từ kho VCS, checkout nội dung và chạy Ansible trên chính node đó. Scheduler của hệ điều hành có thể gọi lệnh định kỳ. Đây là cách đảo chiều điểm khởi chạy và phân phối nội dung cấu hình.

| Thuộc tính | Push với `ansible-playbook` | Pull với `ansible-pull` |
| --- | --- | --- |
| Nơi bắt đầu | Control node hoặc automation controller | Từng managed node |
| Nguồn playbook | Checkout trên control node | Repository VCS được node checkout |
| Kết nối thực thi | Control node kết nối tới node đích | Node kết nối tới repository rồi chạy cục bộ |
| Lịch chạy | Scheduler tập trung | Cron, systemd timer hoặc scheduler ngoài trên node |
| Quan sát | Dễ tổng hợp job/log ở trung tâm | Cần thu log và trạng thái từ từng node |
| Phù hợp | Điều phối nhiều host theo một đợt | Node phân tán, tự hội tụ theo lịch, khó nhận kết nối inbound |

```text
PUSH:
 Control node (inventory + playbook)
              |
         SSH / WinRM
        /     |     \
       v      v      v
     Node A Node B Node C

PULL:
        Git / VCS repository
          ^       ^       ^
          |       |       |
        Node A  Node B  Node C
          |       |       |
      ansible-pull theo lich rieng
          |       |       |
      checkout va chay playbook cuc bo
```

Pull giúp giảm nhu cầu controller phải mở kết nối tới mọi node. Đổi lại, từng node phải có Ansible, quyền đọc repository, scheduler, credential và cơ chế giám sát kết quả. Pull không tự tạo ra một control plane tập trung; mỗi node chạy độc lập.

## 2. `ansible-pull` thực hiện những bước nào?

Luồng điển hình:

1. Scheduler kích hoạt lệnh trên node.
2. `ansible-pull` kết nối tới repository qua VCS, mặc định là Git.
3. Repository được checkout vào thư mục cục bộ.
4. Node chọn playbook được chỉ định hoặc áp dụng quy tắc tìm playbook mặc định.
5. Ansible thực thi playbook tại node hiện tại.
6. Kết quả được ghi ra stdout/stderr, journal hoặc nơi log được cấu hình.

Lệnh này không đẩy task tới toàn bộ fleet từ một node. Mỗi máy tự cập nhật chính nó. Nếu playbook dùng `hosts: all`, inventory cục bộ được sử dụng; cần đảm bảo inventory chỉ bao gồm đối tượng mà node được phép quản lý.

### 2.1. Repository tối thiểu

```text
ansible-config/
  ansible.cfg
  local.yml
  requirements.yml
  inventory/
    local.yml
  group_vars/
    all.yml
  host_vars/
    node-01.yml
  roles/
    baseline/
      tasks/
        main.yml
      handlers/
        main.yml
```

`local.yml` là một tên playbook mặc định thường được dùng. Nếu không chỉ định playbook, Ansible-pull có thể tìm theo FQDN, hostname rồi tới `local.yml`. Trong production, nên nêu rõ playbook trên dòng lệnh để tránh phụ thuộc tên máy và quy tắc tìm mặc định.

Không giả định inventory từ control node tự động xuất hiện trên node chạy pull. Cần commit inventory cục bộ phù hợp, cung cấp inventory tại node hoặc thiết kế playbook dựa trên facts/host identity.

### 2.2. Điều kiện trên node

Mỗi node cần có:

- Ansible/ansible-core và Python tương thích.
- Git hoặc VCS client tương ứng.
- Kết nối tới repository, DNS và TLS/SSH trust phù hợp.
- Credential có quyền đọc repository.
- Quyền thực thi task và nâng quyền được giới hạn.
- Scheduler, log rotation, dung lượng đĩa và đồng hồ hệ thống.
- Cách cấp Vault identity/secret an toàn.

Thiếu một điều kiện có thể khiến node không cập nhật được dù repository hợp lệ.

## 3. Chạy `ansible-pull` lần đầu

Cú pháp tổng quát:

```bash
ansible-pull -U REPOSITORY_URL [OPTIONS] [playbook.yml]
```

Ví dụ:

```bash
sudo ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --checkout main \
  local.yml
```

Ý nghĩa:

- `--url` hoặc `-U`: địa chỉ repository.
- `--directory` hoặc `-d`: thư mục checkout trên node.
- `--checkout` hoặc `-C`: branch, tag hoặc commit.
- `local.yml`: playbook trong checkout cần chạy.
- `sudo`: ví dụ giả định task cần quyền root; trong hệ thống thực tế cần chọn quyền tối thiểu.

URL và branch chỉ là giá trị minh họa. Thay bằng endpoint, revision và cơ chế xác thực của tổ chức.

### 3.1. Kiểm tra môi trường trước khi chạy

```bash
ansible-pull --version
ansible-pull --help
git --version
```

Hãy kiểm tra các tùy chọn ngay trên node sẽ chạy lệnh. Phiên bản Ansible, collection và execution environment có thể khác giữa máy phát triển và máy đích.

### 3.2. Playbook chạy cục bộ

Ví dụ `local.yml`:

```yaml
---
- name: Apply local baseline configuration
  hosts: all
  gather_facts: true

  tasks:
    - name: Ensure practice directories exist
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
      loop:
        - /etc/example-agent
        - /var/lib/example-agent
      become: true

    - name: Report node identity
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "distribution={{ ansible_facts['distribution'] | default('unknown') }}"
          - "os_family={{ ansible_facts['os_family'] | default('unknown') }}"
```

Task ví dụ tạo thư mục trên máy thực, vì vậy chỉ chạy sau khi kiểm tra đường dẫn, quyền và phạm vi. Với pull, nên thiết kế inventory và playbook theo nguyên tắc mỗi node tự quản lý chính nó, tránh chứa inventory toàn fleet rồi vô tình kết nối chéo.

## 4. Các tùy chọn CLI quan trọng

| Tùy chọn | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `-U / --url` | URL repository | Chọn nguồn playbook |
| `-d / --directory` | Thư mục checkout | Lưu mã nguồn trên node |
| `-C / --checkout` | Branch, tag hoặc commit | Chọn revision |
| `-o / --only-if-changed` | Chỉ chạy playbook khi repository được cập nhật | Không phải phát hiện drift độc lập |
| `-s / --sleep` | Chờ ngẫu nhiên từ 0 tới số giây được chỉ định | Giãn tải khi nhiều node pull |
| `-f / --force` | Vẫn chạy playbook khi repository không cập nhật được | Có thể chạy checkout cũ |
| `--verify-commit` | Xác minh chữ ký GPG của commit | Cần VCS module hỗ trợ và trust đã cấu hình |
| `--clean` | Loại bỏ thay đổi file trong working repository | Không lưu chỉnh sửa cục bộ trong checkout |
| `--full` | Clone đầy đủ thay vì shallow clone | Khi cần lịch sử đầy đủ |
| `--purge` | Xóa checkout sau khi chạy | Mất cache và phải checkout lại lần sau |
| `--vault-id` | Chọn Vault identity | Khi playbook dùng Ansible Vault |
| `--check`, `--diff` | Dự đoán thay đổi và hiển thị diff nơi hỗ trợ | Không mô phỏng đầy đủ mọi module |

### 4.1. `--only-if-changed`

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --checkout main \
  --only-if-changed \
  local.yml
```

Nếu repository không thay đổi, playbook không chạy. Điều này giảm các lượt áp dụng cấu hình không cần thiết. Nhưng nếu ai đó sửa thủ công file trên node trong khi repository không đổi, `--only-if-changed` có thể khiến lần pull đó không chạy lại để sửa drift. Cần phân biệt “repository đã đổi” với “host còn đúng trạng thái mong muốn”.

### 4.2. `--sleep` để giãn tải VCS

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --sleep 300 \
  local.yml
```

Node chờ ngẫu nhiên từ 0 đến 300 giây trước khi bắt đầu. Có thể giảm đợt truy cập đồng thời tới Git server khi nhiều node có cùng lịch. Với fleet lớn, vẫn nên cân nhắc mirror, cache, rate limiting và rollout theo nhóm.

### 4.3. `--force` và checkout cũ

Nếu cập nhật repository thất bại, `--force` cho phép chạy playbook đã checkout. Điều này có thể giữ node ở trạng thái cấu hình cuối đã biết khi mạng gián đoạn, nhưng cũng có thể khiến node chạy phiên bản cũ ngoài dự kiến.

Chỉ bật khi chính sách cho phép: revision nào được dùng, cách ghi nhận revision hiện tại và cảnh báo khi pull lỗi. Nếu node chỉ được chạy bản phát hành mới đã phê duyệt, không bật force tùy tiện.

### 4.4. `--verify-commit` và revision đã duyệt

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --checkout v2.4.1 \
  --verify-commit \
  local.yml
```

`--verify-commit` xác minh chữ ký GPG của commit nếu VCS module đang dùng hỗ trợ. Cần cài public key đáng tin cậy và cấu hình trust trên node. Cờ này không thay thế review, branch protection, kiểm thử hoặc quy trình phát hành.

## 5. Chọn branch, tag và commit

| Cách chọn | Ưu điểm | Rủi ro / lưu ý |
| --- | --- | --- |
| Branch như `main` | Node nhận cập nhật mới | Có thể nhận thay đổi chưa được rollout/phê duyệt |
| Branch theo môi trường | Tách staging và production | Cần quy trình merge, bảo vệ branch |
| Tag như `v2.4.1` | Dễ truy vết phiên bản | Tag phải được quản lý như mốc phát hành |
| Commit hash | Xác định revision chính xác | Cần quy trình thay đổi revision |
| Branch + only-if-changed | Tự cập nhật khi repo đổi | Không phát hiện mọi thay đổi thủ công |

Chiến lược có kiểm soát thường phát hành tag đã kiểm thử rồi cấu hình production checkout tag đó. Khi cập nhật, thay revision theo đợt và theo dõi node đã áp dụng.

Không nên để node production tự theo một branch phát triển không được bảo vệ nếu thay đổi cần phê duyệt. Repository cấu hình là một phần của chuỗi cung ứng phần mềm; quyền merge, review, ký commit và rollback đều quan trọng.

## 6. Inventory và biến trong mô hình pull

Mỗi node chạy pull cần biết playbook sẽ nhắm vào host nào và lấy biến từ đâu. Những cách tổ chức phổ biến:

1. Inventory local trong checkout hoặc trên node.
2. Facts hệ điều hành/kiến trúc để chọn cấu hình.
3. Biến trong repository theo nhóm chức năng hoặc theo định danh node.

Ví dụ inventory local chỉ có localhost:

```yaml
all:
  hosts:
    localhost:
      ansible_connection: local
```

Playbook có thể dùng `hosts: all` khi inventory đã được giới hạn vào local. Một cách khác là dùng facts để chọn cấu hình:

```yaml
---
- name: Choose local platform settings
  hosts: all
  gather_facts: true

  vars:
    platform_profiles:
      Debian:
        config_path: /etc/example-agent/agent.yml
      RedHat:
        config_path: /etc/example-agent/agent.yml

  tasks:
    - name: Ensure supported operating system
      ansible.builtin.assert:
        that:
          - "ansible_facts['os_family'] in platform_profiles"

    - name: Display selected profile
      ansible.builtin.debug:
        var: platform_profiles[ansible_facts['os_family']]
```

Đường dẫn chỉ là dữ liệu minh họa; phải xác minh trên distro thật.

Không nên nhúng inventory toàn bộ fleet vào checkout pull nếu playbook có thể vô tình điều khiển máy khác từ từng node. Nếu cần điều phối giữa database, application và load balancer theo thứ tự, push/controller tập trung hoặc một orchestration layer riêng thường dễ kiểm soát hơn.

## 7. Scheduler: cron và systemd timer

`ansible-pull` thực thi một lượt; nó không tự tạo lịch. Thường dùng cron, systemd timer hoặc scheduler khác.

### 7.1. Cron

Ví dụ chạy mỗi 30 phút trên hệ dùng crontab của root:

```cron
*/30 * * * * root /usr/bin/flock -n /run/lock/ansible-pull.lock /usr/bin/ansible-pull -U https://git.example.internal/infra/ansible-config.git -d /var/lib/ansible/local-checkout --checkout production --only-if-changed local.yml >> /var/log/ansible-pull.log 2>&1
```

Trước khi dùng, cần:

- Xác nhận đường dẫn thực tế của `ansible-pull` và `flock`.
- Cấu hình xác thực Git không tương tác.
- Tạo log file, quyền ghi và log rotation.
- Chốt branch/tag và chính sách cập nhật.
- Kiểm tra user chạy lệnh và credential tương ứng.
- Có timeout/giới hạn thời gian nếu quy trình cần.

`flock -n` bỏ qua lượt mới nếu lượt trước vẫn giữ lock. Các CLI Ansible không được thiết kế để chạy đồng thời với chính chúng trên cùng checkout; cần scheduler hoặc khóa ngoài để tránh xung đột.

### 7.2. systemd service và timer

Service chạy một lần:

```ini
# /etc/systemd/system/ansible-pull.service
[Unit]
Description=Apply local Ansible configuration

[Service]
Type=oneshot
ExecStart=/usr/bin/ansible-pull -U https://git.example.internal/infra/ansible-config.git -d /var/lib/ansible/local-checkout --checkout production --only-if-changed local.yml
```

Timer:

```ini
# /etc/systemd/system/ansible-pull.timer
[Unit]
Description=Run Ansible pull periodically

[Timer]
OnBootSec=5min
OnUnitActiveSec=30min
RandomizedDelaySec=5min
Persistent=true

[Install]
WantedBy=timers.target
```

Kích hoạt và kiểm tra:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ansible-pull.timer
systemctl list-timers ansible-pull.timer
journalctl -u ansible-pull.service
```

Service/timer trên là cấu hình minh họa. Production cần chỉnh user, environment, URL, revision, credential và quyền thực tế. Có thể dùng systemd locking thay cho cron/`flock` nếu thiết kế service phù hợp.

### 7.3. Chọn tần suất

Tần suất phụ thuộc thời gian hội tụ mong muốn, tải Git server, CPU/disk trên node, thời gian playbook, tác động restart, cửa sổ bảo trì và số node cùng boot. Có thể kết hợp `--sleep` với `RandomizedDelaySec` để tránh đồng loạt truy cập repository.

## 8. Bảo vệ repository, credential và Vault

Node phải có quyền đọc repository. Với SSH, dùng deploy key chỉ đọc và host key đã được xác minh. Với HTTPS, dùng token scope tối thiểu và xác thực TLS bình thường. Không nhúng password/token trực tiếp vào URL, playbook, cron hoặc log.

### 8.1. Ansible Vault

Nếu playbook cần dữ liệu mã hóa, có thể truyền Vault identity:

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --vault-id production@/etc/ansible/vault/production-password-client \
  local.yml
```

Đường dẫn password client chỉ là ví dụ. File thực phải được bảo vệ quyền đọc và cấp thông qua secret management phù hợp. Không commit Vault password dạng rõ cạnh repository hoặc đưa secret vào tham số dòng lệnh có thể bị lộ qua process listing.

### 8.2. Git credential và host key

- Dùng deploy key chỉ có quyền đọc repository.
- Xác minh fingerprint host key qua kênh tin cậy.
- Cấu hình known_hosts cho đúng user chạy pull.
- Tránh `--accept-host-key` tự động khi chưa xác minh host key.
- Có quy trình xoay vòng và thu hồi key.
- Với HTTPS, kiểm tra chứng chỉ TLS và dùng token ngắn hạn/scope tối thiểu.

### 8.3. `--clean` và `--purge`

- `--clean` bỏ thay đổi file trong working repository. Không để dữ liệu cấu hình riêng hoặc chỉnh sửa thủ công cần giữ trong checkout.
- `--purge` xóa checkout sau lượt chạy. Nó giảm dữ liệu tồn tại trên node nhưng mất cache Git và lần sau phải tải lại.
- `--verify-commit` xác minh chữ ký commit khi hỗ trợ; vẫn cần review và bảo vệ repository.

Repository chứa mã có thể thực thi với quyền của Ansible. Quyền write, pipeline phát hành và credential Git là ranh giới bảo mật quan trọng.

## 9. Log, giám sát và thất bại

Vì mỗi node tự chạy, cần có kế hoạch tập hợp kết quả:

- Ghi stdout/stderr vào log file hoặc systemd journal.
- Chuyển log về hệ thống tập trung bằng agent hoặc một playbook push định kỳ.
- Ghi host identity, revision/commit, thời điểm, thời lượng và exit code.
- Theo dõi node nào pull thành công, lỗi hoặc quá hạn chưa cập nhật.
- Cảnh báo khi repository không truy cập được hoặc node liên tục thất bại.

Có thể dùng `ansible.builtin.fetch` từ một lượt push riêng để thu thập log trên managed node. Pull và push có thể cùng tồn tại: pull tự hội tụ cấu hình, push bootstrap node, audit hoặc thu log. Hãy quy định rõ nguồn nào có quyền quản lý từng phần cấu hình để tránh hai cơ chế ghi đè lẫn nhau.

Không dùng `--force` để che mọi lỗi Git. Khi pull thất bại vì mạng, DNS, credential, host key hoặc server, ghi nhận revision đang có và cảnh báo. Nếu tiếp tục chạy checkout cũ, node có thể duy trì cấu hình không còn được phê duyệt.

## 10. Khi nào nên dùng `ansible-pull`?

| Tiêu chí | Pull phù hợp khi | Push/controller phù hợp hơn khi |
| --- | --- | --- |
| Kết nối | Node không nhận inbound ổn định nhưng truy cập outbound repository được | Control node truy cập managed node ổn định |
| Quy mô | Node độc lập tự hội tụ từ repository phân tán | Cần điều phối rollout theo batch |
| Lịch chạy | Node tự cập nhật theo chu kỳ | Cần chạy ngay theo lịch tập trung |
| Quan sát | Có logging/metrics từ mỗi node | Cần trạng thái job tập trung theo thời gian thực |
| Phụ thuộc | Cấu hình node tương đối độc lập | Task cần thứ tự giữa nhiều host |
| Kiểm soát | Revision pin/tag và credential đã quản lý | Cần phê duyệt và thao tác tập trung trước từng batch |

Pull phù hợp với edge node, máy ở chi nhánh, node cloud tự cấu hình sau khi boot và fleet độc lập có thể hội tụ định kỳ. Push/controller tập trung thường phù hợp hơn khi cần trình tự liên host, rolling deployment, phê duyệt từng đợt hoặc báo cáo tập trung.

## 11. Rủi ro và biện pháp giảm thiểu

| Rủi ro | Tác động | Biện pháp |
| --- | --- | --- |
| Branch bị thay đổi không phê duyệt | Node nhận cấu hình nguy hiểm | Protected branch, tag/commit đã review, verify signature |
| Git server quá tải | Pull timeout hoặc chậm | Mirror/cache, `--sleep`, randomized timer, rollout theo nhóm |
| Hai lượt pull chạy đồng thời | Xung đột checkout hoặc task cạnh tranh | `flock` hoặc locking bằng scheduler |
| Credential tồn tại lâu | Bị đánh cắp | Deploy key read-only, token scope hẹp, xoay vòng |
| Vault password bị lộ | Secret có thể giải mã | Secret manager, Vault ID, không commit password client |
| Checkout cũ được chạy do force | Drift so với chính sách phát hành | Ghi revision, cảnh báo pull lỗi, không force tùy tiện |
| Không có log tập trung | Khó tìm node lỗi | Logging, heartbeat và báo cáo revision |
| Inventory có host ngoài phạm vi | Node pull điều khiển chéo máy khác | Inventory local tối giản, xem `--list-hosts` |
| Không rollback được | Dịch vụ mất ổn định | Pin revision, canary, tag ổn định và quy trình rollback |

Quy trình an toàn nên bắt đầu với canary nhỏ; pin revision đã duyệt; chạy CI, lint, syntax check và test trước phát hành; xác minh chữ ký khi có; triển khai scheduler có jitter và lock; giám sát exit code/revision; có cách ghim về bản ổn định khi cần.

## 12. Thực hành trên một node Linux

Bài tập cần một máy Linux thử nghiệm có Ansible, Git và quyền đọc repository test. Không dùng repository production.

### 12.1. Tạo playbook `local.yml`

Trong repository thử nghiệm, tạo:

```yaml
---
- name: Local pull learning exercise
  hosts: all
  gather_facts: true

  tasks:
    - name: Show node identity
      ansible.builtin.debug:
        msg:
          - "host={{ inventory_hostname }}"
          - "distribution={{ ansible_facts['distribution'] | default('unknown') }}"
          - "family={{ ansible_facts['os_family'] | default('unknown') }}"

    - name: Ensure a practice directory exists
      ansible.builtin.file:
        path: /tmp/ansible-pull-learning
        state: directory
        mode: "0755"
```

Task cuối tạo thư mục thực hành trên node. Chỉ chạy trên máy thử nghiệm và xác nhận đường dẫn không chứa dữ liệu cần giữ.

Commit và push repository. Ghi lại URL, branch/tag và commit.

### 12.2. Pull lần đầu

Trên node thử nghiệm:

```bash
sudo ansible-pull \
  --url https://git.example.internal/lab/ansible-pull-learning.git \
  --directory /var/lib/ansible/pull-learning \
  --checkout main \
  local.yml
```

Thay URL và branch bằng repository thực. Nếu dùng SSH, cấu hình deploy key và known_hosts cho đúng user chạy lệnh. Khi chạy bằng sudo, kiểm tra user root có đúng credential và known_hosts cần thiết.

Quan sát Git checkout, Ansible chạy playbook, facts được thu thập, task debug hiển thị thông tin và thư mục thực hành được tạo.

### 12.3. Chỉ chạy khi repository thay đổi

```bash
sudo ansible-pull \
  --url https://git.example.internal/lab/ansible-pull-learning.git \
  --directory /var/lib/ansible/pull-learning \
  --checkout main \
  --only-if-changed \
  local.yml
```

Nếu repository không đổi, playbook được bỏ qua. Thêm thay đổi nhỏ vào playbook, commit và push; lượt pull sau sẽ cập nhật checkout và thực thi.

### 12.4. Pin một tag

Sau khi kiểm thử, tạo tag:

```bash
git tag v1.0.0
git push origin v1.0.0
```

Trên node:

```bash
sudo ansible-pull \
  --url https://git.example.internal/lab/ansible-pull-learning.git \
  --directory /var/lib/ansible/pull-learning \
  --checkout v1.0.0 \
  local.yml
```

Tag minh họa cách pin revision; tag không tự chứng minh nội dung đã được ký hoặc phê duyệt. Nếu yêu cầu chữ ký, cấu hình GPG trust rồi thử `--verify-commit`.

### 12.5. Kiểm tra kết quả

```bash
ls -ld /tmp/ansible-pull-learning
```

Nếu không còn cần thư mục thực hành, kiểm tra nội dung rồi mới xóa đúng thư mục đó. Có thể giữ checkout để quan sát cách `--only-if-changed` hoạt động; chưa cần bật `--purge` khi mới học.

## 13. Câu hỏi tự kiểm tra

**1. `ansible-pull` khác `ansible-playbook` push ở đâu?**  
Node tự checkout và chạy playbook cục bộ; push để control node kết nối tới node đích.

**2. `ansible-pull` có tự tạo cron job không?**  
Không. Nó chạy một lượt; cần cron, systemd timer hoặc scheduler ngoài.

**3. `--only-if-changed` kiểm tra gì?**  
Repository có được cập nhật hay không; nó không phát hiện mọi thay đổi thủ công trên host.

**4. Vì sao dùng `--sleep` khi nhiều node cùng pull?**  
Để chờ ngẫu nhiên, giảm yêu cầu đồng thời lên VCS server.

**5. `--force` có rủi ro gì?**  
Có thể chạy checkout cũ khi cập nhật repository thất bại.

**6. Vì sao phải lock lượt pull?**  
Tránh hai tiến trình cùng cập nhật checkout hoặc chạy task trên một node đồng thời.

**7. `--verify-commit` thay thế review code không?**  
Không. Nó xác minh chữ ký commit nếu VCS module hỗ trợ; review và branch protection vẫn cần.

**8. Inventory trên control node có tự có trên pull node không?**  
Không. Node cần inventory local hoặc logic phù hợp với facts/host identity.

**9. Vì sao không dùng inventory toàn fleet cho playbook pull cục bộ?**  
Node có thể cố điều khiển host khác, trái với mục tiêu tự cấu hình một node và tăng rủi ro tác động chéo.

**10. Khi nào push/controller dễ phù hợp hơn?**  
Khi cần thứ tự giữa nhiều host, batch rollout, phê duyệt tập trung hoặc trạng thái job thời gian thực.

**11. `--purge` có tác dụng gì?**  
Xóa checkout sau khi chạy; tiết kiệm dung lượng nhưng mất cache cho lần sau.

**12. Pull thành công có bảo đảm ứng dụng hoạt động đúng không?**  
Không. Cần kiểm tra task, exit code, service health, revision và trạng thái cấu hình thực tế.

## Tài liệu chính thức

- [ansible-pull CLI — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/cli/ansible-pull.html): cú pháp, repository, checkout, sleep, only-if-changed, verify-commit và các tùy chọn.
- [Ansible playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): khái niệm playbook và mô tả mô hình pull.
- [Using Ansible collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/index.html): tổ chức collection trong runtime.
- [Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): cài collection và khai báo dependency.
- [Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): mã hóa biến và secret.
- [Variable precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): độ ưu tiên giữa inventory, play và extra-vars.
