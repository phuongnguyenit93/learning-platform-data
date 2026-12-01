# Tổ chức inventory riêng cho development, staging và production

## 1. Vì sao cần tách inventory theo môi trường?

Ansible dùng **inventory** để biết phải kết nối tới những máy nào, các máy thuộc nhóm nào và dùng những biến gì khi chạy playbook. Trong một hệ thống có ba môi trường **development**, **staging** và **production**, cùng một bộ tác vụ cấu hình thường cần chạy với địa chỉ máy, tài khoản kết nối, cấu hình dịch vụ và mức độ kiểm soát thay đổi khác nhau.

Ví dụ, một playbook cấu hình máy web có thể dùng chung cho cả ba môi trường nhưng phải áp dụng:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Mục đích | Lập trình, thử nghiệm tính năng | Kiểm thử tích hợp, xác nhận trước phát hành | Phục vụ người dùng thực |
| Máy đích | `dev-web-01` | `stg-web-01` | `prod-web-01`, `prod-web-02` |
| Cổng ứng dụng ví dụ | `8080` | `8080` | `80` |
| Mức log ví dụ | `DEBUG` | `INFO` | `WARNING` |
| Quy mô thay đổi | Có thể triển khai cả nhóm thử nghiệm | Triển khai từng đợt nhỏ | Triển khai từng máy, có phê duyệt |

Nếu nhập tất cả máy vào một inventory rồi dựa vào những điều kiện thủ công để phân biệt, chỉ một lệnh chọn sai nhóm hoặc một biến mặc định không đúng cũng có thể khiến thay đổi thử nghiệm chạy trên production. Tách inventory là cách **biểu diễn rõ ranh giới môi trường** trong cấu trúc dự án, giúp dễ kiểm tra, kiểm soát quyền và tự động hóa CI/CD.

Sau bài học, bạn có thể:

- Thiết kế cây thư mục inventory riêng cho từng môi trường và dùng chung playbook, role, collection.
- Phân chia biến bằng `group_vars` và `host_vars` theo đúng phạm vi, hiểu cách Ansible hợp nhất biến.
- Chọn inventory rõ ràng bằng `-i` và xác nhận tập host trước khi thực thi.
- Tổ chức secrets bằng Ansible Vault, phân tách quyền truy cập và giảm nguy cơ chạy nhầm production.
- Đưa mô hình này vào quy trình triển khai nhiều máy một cách nhất quán.

> **Phạm vi:** Bài học dùng inventory YAML tĩnh để trình bày nguyên tắc. Với hạ tầng cloud thay đổi liên tục, có thể thay `hosts.yml` bằng inventory plugin động, nhưng vẫn cần tách nguồn dữ liệu và xác minh máy đích theo từng môi trường.

## 2. Nguyên tắc tổ chức: chung logic, riêng dữ liệu môi trường

Một dự án Ansible được tổ chức như sau:

```text
ansible-infra/
├── ansible.cfg
├── playbooks/
│   └── site.yml
├── roles/
│   └── webserver/
│       ├── tasks/
│       │   └── main.yml
│       └── defaults/
│           └── main.yml
└── inventories/
    ├── development/
    │   ├── hosts.yml
    │   ├── group_vars/
    │   │   ├── all/
    │   │   │   ├── main.yml
    │   │   │   └── vault.yml       # tùy chọn, file được mã hóa
    │   │   └── web.yml
    │   └── host_vars/
    │       └── dev-web-01.yml
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           └── main.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── all/
                ├── main.yml
                └── vault.yml       # tùy chọn, file được mã hóa
```

**Ý nghĩa từng thành phần:**

| Thành phần | Vai trò |
|---|---|
| `inventories/development/hosts.yml` | Danh sách host và nhóm của development |
| `inventories/staging/hosts.yml` | Danh sách host và nhóm của staging |
| `inventories/production/hosts.yml` | Danh sách host và nhóm của production |
| `group_vars/all/main.yml` | Các biến áp dụng cho mọi host thuộc inventory môi trường đó |
| `group_vars/web.yml` | Biến dùng cho nhóm `web` trong inventory tương ứng |
| `host_vars/<hostname>.yml` | Biến đặc thù của một host cụ thể |
| `playbooks/site.yml` | Playbook dùng chung, chọn host theo nhóm thay vì viết cứng địa chỉ |
| `roles/` | Đóng gói logic cấu hình dùng lại giữa nhiều môi trường |

Các tệp `vault.yml` và `host_vars` trong sơ đồ là **tùy chọn**, chỉ tạo khi thực sự có nhu cầu. Trong các mục dưới đây, chúng ta xây dựng từng tệp cần thiết để minh họa. Thư mục `group_vars/all/` cho phép chứa nhiều tệp biến của nhóm `all` như `main.yml` và một tệp Vault đã mã hóa; không cần đồng thời tạo thêm `group_vars/all.yml` trong cùng inventory.

Nguyên tắc quan trọng là **tên nhóm giữ ổn định**, ví dụ `web`, `db`, `app`, còn tên host, địa chỉ mạng và giá trị biến thay đổi theo môi trường. Nhờ vậy, playbook `hosts: web` có thể áp dụng cho cả ba môi trường mà không cần sửa mã tác vụ.

## 3. Viết ba inventory YAML độc lập

### 3.1. Development

```yaml
# inventories/development/hosts.yml
---
all:
  children:
    web:
      hosts:
        dev-web-01:
          ansible_host: 192.0.2.11
    db:
      hosts:
        dev-db-01:
          ansible_host: 192.0.2.21
```

### 3.2. Staging

```yaml
# inventories/staging/hosts.yml
---
all:
  children:
    web:
      hosts:
        stg-web-01:
          ansible_host: 198.51.100.11
    db:
      hosts:
        stg-db-01:
          ansible_host: 198.51.100.21
```

### 3.3. Production

```yaml
# inventories/production/hosts.yml
---
all:
  children:
    web:
      hosts:
        prod-web-01:
          ansible_host: 203.0.113.11
        prod-web-02:
          ansible_host: 203.0.113.12
    db:
      hosts:
        prod-db-01:
          ansible_host: 203.0.113.21
```

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` thuộc những dải địa chỉ dành cho tài liệu ví dụ; **phải thay bằng địa chỉ thật trước khi kết nối**. Các alias `dev-web-01`, `stg-web-01`, `prod-web-01` là tên host trong Ansible inventory (`inventory_hostname`); `ansible_host` chỉ rõ địa chỉ kết nối thực tế.

Điểm cần quan sát:

1. Cả ba inventory đều có nhóm `web` và `db`, giúp các playbook chung chọn đúng loại máy.
2. **Không có host production nào xuất hiện trong inventory development hoặc staging.** Đây là một ranh giới cần được bảo vệ qua quy trình quản trị và kiểm tra tự động.
3. Tên alias có tiền tố môi trường để người vận hành dễ nhận biết. Nếu vô tình ghép nhiều nguồn inventory, các alias khác nhau tránh việc thông tin hai máy khác nhau bị trộn vào một host có cùng tên; tuy vậy, **ghép hai inventory vẫn là thao tác nguy hiểm** vì nhóm `web` khi đó sẽ chứa host từ cả hai môi trường.

## 4. Đặt biến môi trường trong `group_vars`

Phần lớn thay đổi giữa development, staging và production là **dữ liệu**, không phải thay đổi cách thức cấu hình. Đưa những giá trị đó vào thư mục `group_vars` nằm cạnh inventory tương ứng:

```yaml
# inventories/development/group_vars/all/main.yml
---
environment_name: development
http_port: 8080
log_level: DEBUG
rollout_batch: "100%"
```

```yaml
# inventories/staging/group_vars/all/main.yml
---
environment_name: staging
http_port: 8080
log_level: INFO
rollout_batch: 2
```

```yaml
# inventories/production/group_vars/all/main.yml
---
environment_name: production
http_port: 80
log_level: WARNING
rollout_batch: 1
```

Đây là các giá trị **minh họa**, không phải tiêu chuẩn bắt buộc. Chẳng hạn, staging thực tế có thể cần cấu hình gần production hơn, còn production thường dùng cổng TLS ở reverse proxy thay vì chạy ứng dụng trực tiếp trên cổng `80`.

Biến `rollout_batch` ở đây có ý nghĩa khi đưa vào thuộc tính `serial` của play. Giá trị `"100%"` cho phép chạy đồng thời trên toàn bộ số host được chọn trong play; số nguyên `2` hoặc `1` giới hạn số host Ansible xử lý mỗi đợt. Mức độ song song thực tế còn chịu ảnh hưởng bởi `forks`, strategy và những thiết lập khác.

### 4.1. Biến riêng cho nhóm `web`

Giả sử chỉ các máy web cần biến cho worker của web server:

```yaml
# inventories/development/group_vars/web.yml
---
web_worker_processes: 2
web_document_root: /srv/web
```

Bạn có thể tạo tệp `group_vars/web.yml` tương tự dưới staging và production với giá trị phù hợp. Ansible nạp biến `group_vars/all/...` cho tất cả các host trong inventory đang dùng, rồi nạp thêm biến của những nhóm mà host thuộc về.

### 4.2. Biến riêng cho một host

```yaml
# inventories/development/host_vars/dev-web-01.yml
---
web_worker_processes: 1
```

Ở host `dev-web-01`, giá trị `web_worker_processes` được khai báo ở `host_vars` ưu tiên hơn giá trị cùng tên của `group_vars/web.yml` theo quy tắc độ ưu tiên biến thông thường. Điều này hữu ích cho ngoại lệ host, nhưng nếu mỗi máy đều có quá nhiều ngoại lệ thì tính nhất quán sẽ giảm.

**Một số quy tắc thực tế:**

- Với các nguồn biến cùng loại thông thường, `group_vars/all` có độ ưu tiên thấp hơn `group_vars/web`, và `host_vars/dev-web-01` ưu tiên hơn cả hai.
- Nếu host thuộc nhiều nhóm ở cùng cấp, thứ tự hợp nhất có thể phụ thuộc thứ tự tên nhóm hoặc cấu hình `ansible_group_priority`. Khi quan hệ nhóm phức tạp, kiểm tra giá trị cuối thay vì suy đoán.
- Biến từ play, task, `set_fact` và đặc biệt `--extra-vars` (`-e`) có những quy tắc ưu tiên riêng; **`-e` có độ ưu tiên rất cao** và có thể ghi đè giá trị được đặt trong inventory.
- Không đặt thông tin nhạy cảm như mật khẩu, API token hay khóa riêng ở `group_vars` dạng văn bản thuần.

### 4.3. Ansible nhận `group_vars` từ đâu?

Plugin `host_group_vars` tìm biến trong `group_vars/` và `host_vars/` liên quan đến **nguồn inventory**, và trong một số tình huống còn xét thư mục playbook. Với cách gọi minh họa:

```bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml
```

Ansible có thể đọc `inventories/staging/group_vars/all/main.yml`, còn khi đổi `-i inventories/production/hosts.yml`, nó sẽ đọc dữ liệu tương ứng trong `inventories/production/group_vars/`. Để tránh tranh chấp thứ tự nạp biến, mẫu dự án này **không tạo thêm** những `group_vars/all.yml` dùng chung cạnh thư mục `playbooks/` với cùng tên biến môi trường. Những giá trị thật sự chung giữa mọi môi trường nên chuyển vào **role defaults** hoặc lớp cấu hình chung được thiết kế có chủ đích.

## 5. Một playbook dùng chung cho cả ba inventory

Tạo một playbook tự chứa dùng để kiểm tra cấu hình đã chọn trước khi đưa những tác vụ thay đổi hệ thống vào. Các task `assert` và `debug` sau đây không cần role bên ngoài:

```yaml
# playbooks/site.yml
---
- name: Kiểm tra cấu hình của nhóm máy web
  hosts: web
  gather_facts: false
  serial: "{{ rollout_batch | default('100%') }}"

  tasks:
    - name: Bảo đảm biến môi trường hợp lệ
      ansible.builtin.assert:
        that:
          - environment_name is defined
          - environment_name in ['development', 'staging', 'production']
          - http_port is defined
          - http_port | int >= 1
          - http_port | int <= 65535
        fail_msg: "Thiếu biến môi trường hoặc cổng cấu hình không hợp lệ"

    - name: Hiển thị phạm vi tác động dự kiến
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} thuộc {{ environment_name }},
          sẽ dùng cổng {{ http_port }} và mức log {{ log_level }}
```

Khi chạy với development, playbook dùng nhóm `web` của development và biến nằm dưới `inventories/development/`. Khi chạy với production, cùng playbook chọn `prod-web-01` và `prod-web-02`, đọc biến production và giới hạn `serial` thành từng máy.

Chạy từ thư mục gốc `ansible-infra/`:

```bash
# Kiểm tra cấu hình development
ansible-playbook -i inventories/development/hosts.yml playbooks/site.yml

# Kiểm tra cấu hình staging
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml

# Kiểm tra cấu hình production, sau khi xác minh host và được cấp quyền phù hợp
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml
```

Playbook mẫu chỉ xác nhận biến và hiển thị thông tin nên **không thực hiện cấu hình thực tế**. Khi chuyển sang triển khai, thay hoặc bổ sung các task thật, chẳng hạn `ansible.builtin.template`, `ansible.builtin.package` hay gọi role `webserver`; giữ logic cấu hình trong role và đặt giá trị riêng của môi trường trong inventory. Trước mọi thay đổi thực, chạy kiểm tra cú pháp, chế độ dự đoán và xác minh host đích như các mục tiếp theo.

## 6. Kiểm tra inventory trước khi chạy bất kỳ thay đổi nào

**Đọc inventory không đồng nghĩa thực thi cấu hình trên host.** Ansible cung cấp công cụ kiểm tra danh sách host để người vận hành biết chính xác mình đang chọn môi trường nào.

```bash
# Xem cấu trúc nhóm và tên host của từng môi trường
ansible-inventory -i inventories/development/hosts.yml --graph
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph

# Xem riêng danh sách host playbook sẽ nhắm đến
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml --list-hosts

# Kiểm tra cú pháp
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml --syntax-check
```

Với ví dụ production, lệnh `--list-hosts` phải cho thấy **hai host web của production**. Nếu danh sách khác mong đợi, phải kiểm tra và sửa inventory hoặc playbook trước khi tiếp tục. `ansible-inventory --list` và `--host <alias>` cũng giúp chẩn đoán biến hiệu lực nhưng có thể hiển thị dữ liệu nhạy cảm; tránh đưa đầu ra đầy đủ lên log CI hoặc kênh công khai.

### Dùng `--limit` để thu hẹp phạm vi, không để chọn môi trường

```bash
# Chạy riêng một host của production (vẫn phải chỉ rõ inventory production)
ansible-playbook \
  -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --limit prod-web-01
```

`--limit` chỉ **lọc bớt** các host đã có trong inventory; nó không quyết định inventory nào phải được nạp. Lệnh có `--limit web` vẫn có thể tác động nhầm production nếu `-i` trỏ vào production. Để bảo vệ môi trường, luôn chọn đúng `-i` trước rồi mới dùng `--limit` để chọn một phần nhỏ host.

**Không trộn nhiều inventory của các môi trường vào cùng một lượt chạy** nếu không có kế hoạch rất rõ ràng:

```bash
# CẢNH BÁO: nhóm web sẽ chứa máy của cả development và production!
ansible-inventory \
  -i inventories/development/hosts.yml \
  -i inventories/production/hosts.yml \
  --graph
```

Ansible có thể kết hợp dữ liệu của nhiều nguồn `-i`; nhóm trùng tên sẽ được hợp nhất. Đây là lý do việc **tách file** cần đi kèm việc **chỉ định duy nhất một môi trường** trong script hoặc pipeline.

## 7. Cấu hình `ansible.cfg` để tránh mặc định sai môi trường

Ansible có thể lấy inventory mặc định từ `ansible.cfg` hoặc `ANSIBLE_INVENTORY` nếu không truyền `-i`. Đối với hệ thống có production, một cách vận hành đơn giản là **không mặc định `inventory` trỏ vào production**, và luôn truyền đường dẫn inventory tường minh trong từng command hoặc job CI.

```ini
# ansible.cfg đặt ở thư mục gốc dự án
[defaults]
roles_path = ./roles
host_key_checking = True
```

Ví dụ trên cấu hình đường dẫn roles và bật xác minh SSH host key; không khai báo `inventory`, nên những lệnh triển khai trong tài liệu buộc người chạy phải chọn inventory rõ ràng bằng `-i`. Lưu ý Ansible vẫn có cơ chế inventory mặc định tùy cấu hình máy; vì thế không nên coi việc thiếu dòng `inventory` là một rào chặn kỹ thuật tuyệt đối. Hãy áp dụng quy tắc hoặc script triển khai kiểm tra `-i` và môi trường hợp lệ.

Có thể xác minh cấu hình hiệu lực bằng:

```bash
ansible --version
ansible-config dump --only-changed
```

Ansible có thứ tự tìm tệp cấu hình như `ANSIBLE_CONFIG`, `ansible.cfg` trong thư mục hiện tại, `~/.ansible.cfg` và `/etc/ansible/ansible.cfg`. Biến môi trường và các tùy chọn dòng lệnh cũng có thể làm thay đổi hành vi. Vì vậy, chạy lệnh ở một thư mục khác hoặc trên runner CI khác có thể chọn tệp cấu hình khác. Đảm bảo môi trường thực thi có đường dẫn làm việc xác định và kiểm tra tệp config đang sử dụng.

## 8. Bảo vệ bí mật và phân tách quyền truy cập giữa môi trường

Tách inventory không tự động tách **quyền truy cập**. Một nhân viên có quyền thay đổi development không nhất thiết cần quyền SSH vào production, quyền đọc secrets production hoặc quyền khởi chạy job production.

### 8.1. Mỗi môi trường có nguồn thông tin xác thực phù hợp

- **Development:** tài khoản SSH, khóa và secrets dùng cho môi trường thử nghiệm.
- **Staging:** tài khoản và secrets staging, có thể gần production về cấu hình nhưng không dùng chung mật khẩu production.
- **Production:** tài khoản vận hành, cấp quyền qua IAM/RBAC, SSH key, secret manager hoặc CI credentials được kiểm soát chặt chẽ; nên có bước phê duyệt cho thay đổi thật.

Các biến thông thường như `http_port` có thể để plaintext trong `group_vars/all/main.yml`, còn mật khẩu, token, private key phải dùng cơ chế bảo vệ phù hợp. Với Ansible Vault, có thể tạo một tệp biến mã hóa riêng trong chính inventory production:

```bash
# Mở trình soạn thảo để tạo file bí mật đã mã hóa cho production
ansible-vault create \
  --vault-id production@prompt \
  inventories/production/group_vars/all/vault.yml
```

Trong trình soạn thảo do Vault mở, nhập YAML như `database_password: ...` bằng **giá trị bí mật thật**, sau đó lưu để Ansible mã hóa tệp. `vault.yml` sẽ nằm cạnh `main.yml` trong `group_vars/all/` và có thể được Ansible nạp như các biến của nhóm `all`. Không ghi password Vault trong repository hay tham số dòng lệnh dạng văn bản thuần. Tránh lưu secrets plaintext trước rồi chỉ mã hóa sau nếu môi trường có nguy cơ đồng bộ hoặc commit tự động.

Khi thực thi playbook cần đọc tệp Vault đó, cung cấp phương thức giải mã được ủy quyền:

```bash
ansible-playbook \
  -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --vault-id production@prompt \
  --list-hosts
```

Đây là minh họa cách chỉ định vault ID; trong CI có thể dùng `--vault-id production@<nguồn-mật-khẩu-an-toàn>` hoặc plugin secret manager thay cho lời nhắc tương tác. **Tên vault ID không thay thế phân quyền** và Ansible Vault chủ yếu bảo vệ dữ liệu *khi lưu trên đĩa*; phải kiểm soát cả người được giải mã và việc hiển thị secrets trong logs. Với task sử dụng dữ liệu nhạy cảm, cân nhắc `no_log: true` và thận trọng khi dùng `--diff`.

### 8.2. Không cho phép biến môi trường bị ghi đè ngoài ý muốn

Lệnh như:

```bash
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml \
  -e environment_name=development
```

**Không** chuyển host của lệnh trên sang development. Nó chỉ ghi đè biến `environment_name`, trong khi `-i` vẫn chứa host production. Đây là một bẫy quan trọng vì biến `-e` có độ ưu tiên cao. Trong các pipeline, tên môi trường đầu vào phải được dùng để **chọn đúng file inventory**; không được giả định rằng đặt một biến `environment_name` đủ để chọn môi trường.

## 9. Tích hợp vào CI/CD và ngăn triển khai nhầm production

Một pipeline tốt cần có một nguồn chọn môi trường rõ ràng và được kiểm tra hợp lệ. Với Linux shell, đoạn sau minh họa việc chỉ cho phép ba giá trị:

```bash
#!/usr/bin/env bash
set -euo pipefail

# TARGET_ENV do người vận hành hoặc job CI cung cấp
TARGET_ENV="${TARGET_ENV:?Phai chon TARGET_ENV}"

case "$TARGET_ENV" in
  development|staging|production) ;;
  *)
    echo "Môi trường không hợp lệ: $TARGET_ENV" >&2
    exit 2
    ;;
esac

INVENTORY="inventories/${TARGET_ENV}/hosts.yml"

# Bước đọc trước khi cho phép chạy thay đổi thực tế
ansible-inventory -i "$INVENTORY" --graph
ansible-playbook -i "$INVENTORY" playbooks/site.yml --list-hosts
ansible-playbook -i "$INVENTORY" playbooks/site.yml --syntax-check

# Job triển khai thực tế cần có bước phê duyệt và credential tương ứng,
# đặc biệt khi TARGET_ENV=production.
```

Đoạn script này kiểm tra môi trường đầu vào và chỉ thực hiện các bước đọc/kiểm tra. Trong pipeline hoàn chỉnh, nối tiếp bằng các bước kiểm thử, triển khai và giám sát. Để bảo vệ production, **cấu hình quyền và phê duyệt trên chính hệ thống CI/CD**: protected environment/job, credential chỉ production job truy cập được, giới hạn branch/tag được phát hành và audit log. Một phép so sánh chuỗi trong shell không đủ để bảo vệ production nếu người chạy có thể tùy ý cấp credential production.

Quy trình điển hình:

```mermaid
flowchart TD
    A[Chọn development staging hoặc production] --> B[Kiểm tra tên môi trường hợp lệ]
    B --> C[Chọn đúng một file inventory]
    C --> D[Kiểm tra inventory graph và list-hosts]
    D --> E[Syntax check và kiểm thử phù hợp]
    E --> F{Là production?}
    F -->|Không| G[Triển khai bằng credential của môi trường]
    F -->|Có| H[Phê duyệt và cấp credential production]
    H --> I[Triển khai theo batch nhỏ]
    G --> J[Xác minh kết quả]
    I --> J
```

Khi bắt đầu dùng role thật, có thể kiểm tra thay đổi dự kiến bằng `--check --diff`, rồi triển khai với `serial` phù hợp:

```bash
# Ví dụ: kiểm tra production, không tự động áp dụng thay đổi
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --check --diff --limit prod-web-01
```

`--check` là chế độ dự đoán, phụ thuộc mức độ hỗ trợ của từng module, không bảo đảm mô phỏng chính xác mọi thay đổi. `--diff` có thể in nội dung file cấu hình và cả dữ liệu nhạy cảm; chỉ sử dụng khi đã đánh giá rủi ro lộ dữ liệu trong output. Ví dụ playbook của bài này chỉ có `assert` và `debug`, vì vậy lệnh check sẽ không tạo thay đổi thực; với role triển khai thật phải kiểm thử trong môi trường tương ứng.

## 10. Khi nào dùng dynamic inventory?

Inventory tĩnh phù hợp khi số host được quản lý ổn định. Nếu máy chủ được tạo và hủy liên tục trên cloud, hãy dùng **inventory plugin** của nhà cung cấp hoặc hệ thống quản trị hạ tầng để đọc host động. Tuy nhiên, tách môi trường vẫn là yêu cầu cần giữ:

```text
inventories/
├── development/
│   ├── cloud.yml       # plugin inventory với bộ lọc development
│   └── group_vars/
├── staging/
│   ├── cloud.yml       # plugin inventory với bộ lọc staging
│   └── group_vars/
└── production/
    ├── cloud.yml       # plugin inventory với bộ lọc production
    └── group_vars/
```

Ví dụ, cấu hình inventory plugin có thể lọc theo tag `Environment=production`, cloud account, project ID hoặc subscription riêng. Nếu máy phát sinh động, nên có **nhiều lớp ràng buộc**: lọc theo tài khoản/project và theo tag, không chỉ tin vào tag do người dùng tùy ý gắn. Kiểm tra bằng `ansible-inventory -i inventories/production/cloud.yml --graph` trước khi sử dụng plugin trong playbook. Cú pháp plugin phụ thuộc từng provider/collection; cần đọc tài liệu plugin cụ thể và chuẩn bị credentials chỉ có quyền truy cập đúng môi trường.

Mục tiêu vẫn là: **playbook và roles chung, inventory và secrets riêng, phạm vi triển khai được xác minh**.

## 11. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách xử lý |
|---|---|---|
| Chạy development nhưng thấy host production | Truyền nhầm `-i` hoặc vô tình ghép nhiều nguồn inventory | Xem command, chỉ dùng một file inventory, chạy `--graph` và `--list-hosts` |
| `hosts: web` không tìm thấy máy | Inventory không có nhóm `web`, tên group bị khác hoặc file inventory sai | Kiểm tra YAML và `ansible-inventory --graph`; thống nhất tên nhóm giữa môi trường |
| Tham số production lại có giá trị development | `group_vars` được đặt sai chỗ, `-e` ghi đè hoặc dùng sai inventory | Xác minh đường dẫn biến, thứ tự ưu tiên và biến hiệu lực; tránh lạm dụng `-e` |
| Host có cấu hình khác những máy cùng nhóm | `host_vars` ghi đè `group_vars` hoặc host thuộc thêm nhóm khác | Xem các file biến và giá trị cuối của host một cách an toàn |
| Ansible hỏi Vault password khi chỉ muốn `--list-hosts` | Inventory hoặc vars liên quan chứa tệp Vault đã mã hóa | Cung cấp vault secret hợp lệ trong môi trường được cấp quyền; không đưa password vào log |
| SSH tới sai máy hoặc máy không kết nối được | Alias và `ansible_host` không khớp, credential khác môi trường hoặc mạng bị chặn | Kiểm tra địa chỉ, SSH host key, tài khoản kết nối, route/firewall và secrets môi trường |
| Chỉ một vài host được cấu hình | Có `--limit`, `serial`, điều kiện `when` hoặc host chưa thuộc nhóm | Kiểm tra `--list-hosts`, giá trị biến batch và kết quả từng đợt |
| Pipeline có thể tự chạy production dù không được duyệt | Credential production và quyền CI không được tách riêng | Áp dụng quyền job/environment, approval, chính sách branch và audit |

## 12. Bài tập tự thực hành

### Bài tập 1 — Tạo ba inventory

Tạo đúng cây thư mục `inventories/development`, `inventories/staging`, `inventories/production`. Sao chép các YAML ở mục 3 và thay địa chỉ ví dụ bằng môi trường lab được phép dùng. Chạy:

```bash
ansible-inventory -i inventories/development/hosts.yml --graph
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph
```

**Kết quả cần đạt:** Cùng nhóm `web` xuất hiện ở ba lần kiểm tra, nhưng mỗi lần chỉ có host thuộc đúng môi trường đã chọn.

### Bài tập 2 — Tái sử dụng playbook, thay biến

Tạo `group_vars/all/main.yml` cho từng môi trường theo mục 4; dùng playbook `playbooks/site.yml` tại mục 5. Chạy playbook với development rồi staging và quan sát tên host, `environment_name`, `http_port`, `log_level`. Giải thích vì sao không cần sửa playbook khi đổi môi trường.

### Bài tập 3 — Kiểm tra độ ưu tiên biến

Tạo `inventories/development/group_vars/web.yml` khai báo `web_worker_processes: 2`, rồi tạo `inventories/development/host_vars/dev-web-01.yml` với `web_worker_processes: 1`. Thêm task `debug` tạm thời để xem biến (không dùng cho secret). Dự đoán giá trị thực tế tại `dev-web-01`, xác nhận bằng chạy thử, sau đó xóa task debug thử nghiệm nếu không cần.

### Bài tập 4 — Phát hiện lệnh nguy hiểm

Xét hai lệnh:

```bash
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml \
  --limit web -e environment_name=development

ansible-playbook -i inventories/development/hosts.yml playbooks/site.yml \
  --limit dev-web-01
```

**Câu hỏi:** Lệnh đầu thực sự nhắm đến môi trường nào? Vì sao `-e environment_name=development` không đủ an toàn? Làm cách nào kiểm tra danh sách host trước khi chạy?

**Đáp án:** Lệnh đầu vẫn nhắm tới **production**, vì nguồn host được chọn bởi `-i`; `-e` chỉ thay đổi giá trị biến. Lệnh sau nhắm tới một host của development. Dùng `ansible-inventory --graph` và `ansible-playbook ... --list-hosts`, đồng thời đặt kiểm soát quyền và phê duyệt thực sự cho production.

## 13. Ghi nhớ khi thiết kế hạ tầng nhiều môi trường

- **Tái sử dụng logic:** một playbook hoặc role có thể phục vụ nhiều môi trường khi nhóm máy và biến đầu vào được đặt tên thống nhất.
- **Tách dữ liệu:** từng môi trường sở hữu `hosts.yml`, `group_vars`, `host_vars` và secrets riêng; không lấy thông tin production làm mặc định cho development.
- **Chọn host rõ ràng:** luôn truyền `-i` xác định một môi trường và kiểm tra `--list-hosts`; `--limit` chỉ thu hẹp tập host đã chọn.
- **Kiểm soát quyền:** inventory chỉ mô tả phạm vi; IAM, credentials riêng và phê duyệt CI mới thực sự bảo vệ production.
- **Xác minh thay đổi:** chạy syntax check, kiểm thử phù hợp, check mode và rollout theo đợt trước khi áp dụng rộng.

## Tài liệu tham khảo chính thức

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): cú pháp inventory, group, host, biến và nhiều nguồn inventory.
- [Ansible — Organizing host and group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html#organizing-host-and-group-variables): cách tổ chức `group_vars` và `host_vars`.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): độ ưu tiên và phạm vi biến.
- [Ansible — Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): bảo vệ dữ liệu nhạy cảm.
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): inventory plugin và nguồn host động.
- [Ansible — ansible-inventory command](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): các lệnh kiểm tra inventory.
