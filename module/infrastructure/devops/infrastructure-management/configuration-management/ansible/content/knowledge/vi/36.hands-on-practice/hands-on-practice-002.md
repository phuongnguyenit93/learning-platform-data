# Tổ chức inventory nhiều nhóm và giải thích biến hiệu lực từng máy

## 1. Mục tiêu thực hành và tình huống

Trong Ansible, **inventory** không đơn thuần là danh sách địa chỉ IP. Nó mô tả những máy nào được quản lý, máy thuộc những nhóm nào và các biến cần thiết để roles/playbooks áp dụng cấu hình nhất quán. Khi một máy thuộc nhiều nhóm — theo vai trò (`web`, `database`), khu vực (`north`, `south`) và môi trường (`development`, `staging`, `production`) — cùng một biến có thể được khai báo ở nhiều nơi. Người vận hành phải giải thích được **giá trị nào thực sự có hiệu lực trên từng máy và vì sao**.

Trong bài lab này, chúng ta quản lý ba alias host:

| Alias trong inventory | Vai trò | Khu vực | Điều đặc biệt |
|---|---|---|---|
| `web01` | Web server | Bắc (`north`) | Nhận cấu hình chuẩn của nhóm `web` |
| `web02` | Web server | Nam (`south`) | Có hai biến riêng trong `host_vars` |
| `db01` | Database server | Nam (`south`) | Có thời gian giữ bản sao lưu riêng |

Đây là **ba host giả để học cơ chế inventory**, không phải ba máy cần SSH. Ta cấu hình `ansible_connection: local`, vì vậy tất cả task trong ví dụ sẽ chạy **trên controller Ansible** dưới ba tên logic khác nhau. Ví dụ không cài package, không thay đổi dịch vụ và không chạm production.

Sau bài học, bạn có thể:

1. Viết inventory YAML chứa nhóm cha, nhóm con và một host thuộc **nhiều nhóm đồng thời**.
2. Tách biến chung vào `group_vars/` và ngoại lệ riêng máy vào `host_vars/`.
3. Giải thích chính xác tác động của `all`, nhóm cha, nhóm con, nhóm đồng cấp và biến host.
4. Dùng `ansible-inventory --graph`, `--graph --vars`, `--host`, `--list` để kiểm tra inventory.
5. Viết playbook `assert` xác minh **giá trị hiệu lực của từng host**, phát hiện thay đổi ngoài dự kiến.
6. Hiểu giới hạn của việc kiểm tra inventory so với task có `vars`, `set_fact`, role hoặc `-e` khi chạy playbook thật.
7. Tổ chức inventory theo môi trường trong dự án quản lý cấu hình nhiều máy, không nhầm nhóm với quyền truy cập.

> **Điều kiện:** Cần Ansible controller với `ansible-core` tương thích và Python. Trên Windows, hãy dùng WSL2 hoặc môi trường Linux/controller được Ansible hỗ trợ. Các file bên dưới là **nội dung mẫu để tự tạo trong một repository lab**, không phải file đã được tạo sẵn trên máy người học.

## 2. Hiểu trước cách Ansible chọn biến

Trước khi chạy một play, Ansible tổng hợp các biến inventory và **làm phẳng (flatten) chúng về từng host**. Với các biến chỉ xét trong phạm vi inventory, thứ tự ưu tiên tổng quát từ thấp tới cao là:

```text
all → nhóm cha → nhóm con → host
```

Với **nhiều nhóm ở cùng cấp độ** mà một host cùng thuộc, mặc định Ansible kết hợp chúng theo thứ tự tên nhóm; giá trị của nhóm được tải sau sẽ ghi đè giá trị trùng trước đó. Có thể điều chỉnh thứ tự này bằng `ansible_group_priority`: **số càng cao, nhóm càng được hợp nhất muộn và có độ ưu tiên cao hơn các nhóm đồng cấp có số thấp hơn**.

```mermaid
flowchart TD
    A[all: biến mặc định toàn inventory] --> B[managed: nhóm cha]
    B --> C[web / database: nhóm vai trò]
    B --> D[north / south: nhóm khu vực]
    C --> E[Host thuộc nhiều nhóm con]
    D --> E
    E --> F[host_vars: ngoại lệ riêng từng host]
    F --> G[Biến hiệu lực khi task chạy]
```

Hai điểm cần phân biệt ngay từ đầu:

- **Đây là thứ tự của biến inventory, không phải toàn bộ Ansible variable precedence.** `vars` trong playbook, `set_fact`, role vars và `--extra-vars` (`-e`) còn có quy tắc riêng và có thể ghi đè biến inventory.
- **Nhóm chỉ mô tả thuộc tính/đối tượng, không tự cấp quyền.** Việc một host thuộc nhóm `production` không ngăn người có quyền chạy Ansible chọn host đó. Quyền SSH/Vault/Controller và việc chọn đúng `-i` vẫn phải được kiểm soát độc lập.

## 3. Cấu trúc repository thực hành

Tạo một thư mục riêng cho bài lab, chẳng hạn `inventory-lab/`:

```text
inventory-lab/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       ├── group_vars/
│       │   ├── all.yml
│       │   ├── managed.yml
│       │   ├── web.yml
│       │   ├── database.yml
│       │   ├── north.yml
│       │   └── south.yml
│       └── host_vars/
│           ├── web02.yml
│           └── db01.yml
└── playbooks/
    └── verify-inventory.yml
```

**Ý nghĩa từng lớp:**

| Vị trí | Dữ liệu nên đặt | Đặc điểm |
|---|---|---|
| `hosts.yml` | Quan hệ nhóm/host, một số metadata inventory đặc thù | Là nguồn mô tả **ai thuộc nhóm nào** |
| `group_vars/all.yml` | Giá trị chung cho tất cả host của inventory lab | Cung cấp baseline, nhưng có thể bị override |
| `group_vars/managed.yml` | Giá trị áp dụng cho toàn bộ nhóm cha `managed` | Con của `managed` kế thừa nếu không có biến ưu tiên cao hơn |
| `group_vars/web.yml` | Cấu hình của máy có vai trò web | Áp dụng cho `web01`, `web02` |
| `group_vars/database.yml` | Cấu hình của máy cơ sở dữ liệu | Áp dụng cho `db01` |
| `group_vars/north.yml`, `south.yml` | Cấu hình theo khu vực | Có thể giao nhau với nhóm vai trò |
| `host_vars/web02.yml`, `db01.yml` | Ngoại lệ theo host cụ thể | Có ưu tiên cao hơn các biến nhóm inventory |
| `verify-inventory.yml` | Kiểm tra các giá trị Ansible thật sự giải quyết cho host | Dùng `assert`/`debug`, không đổi cấu hình hệ thống |

Tất cả tệp dưới `inventories/lab/` thuộc **một inventory lab**. `group_vars` và `host_vars` ở đây được plugin `host_group_vars` tìm theo đường dẫn tương đối với nguồn inventory. Khi chuyển dự án sang nhiều inventory, phải bảo đảm Ansible đang nạp đúng thư mục biến tương ứng, không dựa vào thư mục làm việc ngẫu nhiên.

## 4. Tạo inventory có nhóm cha và nhiều nhóm giao nhau

Nội dung `inventories/lab/hosts.yml`:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    managed:
      children:
        database:
          hosts:
            db01: {}
        north:
          hosts:
            web01: {}
        south:
          vars:
            ansible_group_priority: 20
          hosts:
            web02: {}
            db01: {}
        web:
          hosts:
            web01: {}
            web02: {}
```

Hãy quan sát cấu trúc này thay vì chỉ nhìn ba alias host:

```text
all
└── managed
    ├── database ─── db01
    ├── north ────── web01
    ├── south ────── web02, db01
    └── web ──────── web01, web02
```

`web01` xuất hiện ở `north` và `web`. `web02` xuất hiện ở `south` và `web`. `db01` xuất hiện ở `south` và `database`. **Không có ba bản sao `db01` chỉ vì tên đó xuất hiện ở hai nhóm**: inventory xem đây là một host với nhiều group membership. Khi play chọn `hosts: managed`, mỗi host được xử lý một lần cho mỗi task trong play (trừ những cơ chế lặp lại được cấu hình riêng).

### Vì sao `ansible_group_priority` phải nằm trong file inventory?

Ở đây `south` và `web` là **hai nhóm con đồng cấp** của `managed`. Tên `south` đứng trước `web` theo thứ tự chữ cái, nên **nếu không có ưu tiên riêng**, biến trùng của nhóm `web` thường ghi đè biến của `south` trên `web02`.

Ta cố ý đặt:

```yaml
south:
  vars:
    ansible_group_priority: 20
```

Ansible dùng giá trị này **khi quyết định thứ tự nạp `group_vars/`**, vì vậy nó **phải nằm trong nguồn inventory**, không được chuyển riêng sang `group_vars/south.yml`. Nhóm có priority mặc định `1`; nhóm `south` có `20` được xét muộn hơn `web` và `database` ở cùng cấp. Ưu tiên này **không làm nhóm thắng `host_vars` hoặc `-e`**.

Trong dự án lớn, chỉ dùng `ansible_group_priority` khi đã có lý do rõ ràng và test đi kèm. Nếu hai nhóm về vai trò và địa điểm luôn tranh giành một biến, đôi khi tốt hơn là **đổi thiết kế biến** để tránh xung đột không cần thiết.

## 5. Định nghĩa biến chung và biến theo vai trò

### 5.1. `group_vars/all.yml`: giá trị mặc định toàn inventory

```yaml
# inventories/lab/group_vars/all.yml
---
ansible_connection: local
ansible_python_interpreter: '{{ ansible_playbook_python }}'

app_name: inventory-demo
app_port: 8000
log_level: INFO
backup_retention_days: 0
```

Vì dùng `ansible_connection: local`, mọi task thực thi **trên controller** chứ không kết nối tới máy mang alias `web01` hay `db01`. `ansible_playbook_python` là đường dẫn interpreter dùng chạy playbook và giúp các module local dùng Python của controller. Trong đầu ra `ansible-inventory --host`, một số biểu thức Jinja có thể còn ở dạng văn bản; chúng được đánh giá trong ngữ cảnh chạy task. Điều đó không làm thay đổi kết quả các biến `app_*`, `log_level` trong bài.

Giá trị `backup_retention_days: 0` **chỉ là biến số giả cho bài thực hành**. Không diễn giải nó là cấu hình backup production hợp lệ; trong hệ thống thật, retention phải theo yêu cầu backup/compliance đã được duyệt.

### 5.2. `group_vars/managed.yml`: chính sách chung của nhóm cha

```yaml
# inventories/lab/group_vars/managed.yml
---
owner_team: platform
log_level: WARNING
```

Tất cả `web01`, `web02`, `db01` đều thuộc `managed`, nên nhận `owner_team: platform`. Giá trị `log_level: WARNING` ở nhóm cha ghi đè `INFO` từ `all`, **trừ khi một nhóm con hoặc host ghi đè tiếp**.

### 5.3. `group_vars/web.yml`: vai trò web

```yaml
# inventories/lab/group_vars/web.yml
---
app_tier: web
app_port: 8080
log_level: ERROR
```

Hai host thuộc `web` đều nhận `app_tier: web` và `app_port: 8080` từ nhóm này, trừ khi host có override riêng. `log_level: ERROR` sẽ cạnh tranh với `log_level: DEBUG` của nhóm `south` trên `web02`.

### 5.4. `group_vars/database.yml`: vai trò database

```yaml
# inventories/lab/group_vars/database.yml
---
app_tier: database
app_port: 5432
backup_retention_days: 7
log_level: ERROR
```

`db01` nhận cấu hình database, bao gồm retention minh họa là `7` ngày. Khu vực `south` sẽ ghi đè `log_level` của nhóm database, còn `host_vars/db01.yml` sẽ ghi đè retention.

## 6. Định nghĩa biến theo khu vực

### `group_vars/north.yml`

```yaml
# inventories/lab/group_vars/north.yml
---
region: north
```

### `group_vars/south.yml`

```yaml
# inventories/lab/group_vars/south.yml
---
region: south
log_level: DEBUG
```

`north` và `south` đều là nhóm con trực tiếp của `managed`. `south` có priority `20` từ inventory nên **`DEBUG` thắng `ERROR` của `web`/`database` trên những host không có override ở mức host**.

Đừng đưa `ansible_group_priority` vào `south.yml` ở trên. Nó là metadata ảnh hưởng thứ tự nạp và phải được Ansible nhìn thấy **trong inventory source** trước khi tải các file `group_vars`.

## 7. Tạo ngoại lệ theo host bằng `host_vars`

### `host_vars/web02.yml`

```yaml
# inventories/lab/host_vars/web02.yml
---
app_port: 9090
log_level: CRITICAL
```

`web02` thuộc `web` và `south`, nhưng hai giá trị trong `host_vars` **cao hơn mọi giá trị nhóm của inventory**. Bởi vậy `web02` dùng port `9090`, level `CRITICAL` dù `web` đề xuất port `8080`/level `ERROR` và `south` đề xuất `DEBUG`.

### `host_vars/db01.yml`

```yaml
# inventories/lab/host_vars/db01.yml
---
backup_retention_days: 14
```

`db01` vẫn giữ port `5432` của nhóm `database` và log level `DEBUG` của nhóm `south`, nhưng có retention `14` ngày thay cho `7` của nhóm database.

Không cần `host_vars/web01.yml` chỉ để lặp lại các giá trị đã đến từ nhóm. **Giữ ngoại lệ ít nhất có thể** giúp một thay đổi chung ở `group_vars/web.yml` tác động nhất quán và giảm drift giữa các host. Trong môi trường thật, nếu mọi host đều phải override cùng một biến, đó là dấu hiệu biến nên được đặt lại ở nhóm thích hợp.

## 8. Dự đoán kết quả trước khi chạy lệnh

Từ toàn bộ dữ liệu đã tạo, bảng sau là **kết quả dự kiến** cho các biến chính khi Ansible áp dụng đúng quy tắc inventory:

| Biến hiệu lực | `web01` | `web02` | `db01` |
|---|---|---|---|
| `app_name` | `inventory-demo` | `inventory-demo` | `inventory-demo` |
| `owner_team` | `platform` | `platform` | `platform` |
| `app_tier` | `web` | `web` | `database` |
| `region` | `north` | `south` | `south` |
| `app_port` | `8080` | `9090` | `5432` |
| `log_level` | `ERROR` | `CRITICAL` | `DEBUG` |
| `backup_retention_days` | `0` | `0` | `14` |
| `ansible_connection` | `local` | `local` | `local` |

### 8.1. Truy vết `web01`

```text
all:       app_port=8000, log_level=INFO, backup_retention_days=0
managed:                       log_level=WARNING, owner_team=platform
web:       app_port=8080, log_level=ERROR, app_tier=web
north:                                         region=north
host_vars: (không có)
----------------------------------------------------------------
Kết quả: app_port=8080, log_level=ERROR, backup_retention_days=0
         app_tier=web, region=north, owner_team=platform
```

`web01` không thuộc `south`, nên không có bước `DEBUG`. `log_level` cuối cùng đến từ nhóm `web`, là nhóm con của `managed`.

### 8.2. Truy vết `web02`

```text
all:       app_port=8000, log_level=INFO
managed:                   log_level=WARNING
web:       app_port=8080, log_level=ERROR, app_tier=web
south:                    log_level=DEBUG, region=south
          [south có ansible_group_priority=20 nên thắng web ở cùng cấp]
host_vars: app_port=9090, log_level=CRITICAL
----------------------------------------------------------------
Kết quả: app_port=9090, log_level=CRITICAL, region=south
```

**Quan trọng:** `south` thắng `web` vì priority cao hơn, nhưng **vẫn thua `host_vars/web02.yml`**. Điều này giải thích tại sao xem từng file riêng lẻ không đủ: bạn phải biết **host thuộc nhóm nào, nhóm có ưu tiên gì và host có override không**.

### 8.3. Truy vết `db01`

```text
all:       app_port=8000, backup_retention_days=0, log_level=INFO
managed:                                             log_level=WARNING
database:  app_port=5432, backup_retention_days=7, log_level=ERROR
south:                                               log_level=DEBUG
host_vars:                 backup_retention_days=14
----------------------------------------------------------------
Kết quả: app_port=5432, backup_retention_days=14, log_level=DEBUG
         app_tier=database, region=south
```

Ở `db01`, `south` thắng nhóm `database` đối với `log_level` theo cấu hình nhóm đồng cấp; riêng retention lại được `host_vars` ghi đè. Một host **không nhất thiết lấy mọi biến từ một nhóm 'mạnh nhất'** — mỗi tên biến được giải quyết theo nơi nó được định nghĩa.

## 9. Kiểm chứng bằng `ansible-inventory`

Sau khi tạo các file mẫu, chạy từ root `inventory-lab/`:

```bash
# Xác minh môi trường Ansible và nguồn config đang dùng
ansible --version
ansible-config dump --only-changed

# Xem cây nhóm và host
ansible-inventory -i inventories/lab/hosts.yml --graph

# Xem thêm biến tại từng nhóm trong biểu diễn graph
ansible-inventory -i inventories/lab/hosts.yml --graph --vars

# Xem các biến mà Ansible đã hợp nhất cho từng host
ansible-inventory -i inventories/lab/hosts.yml --host web01
ansible-inventory -i inventories/lab/hosts.yml --host web02
ansible-inventory -i inventories/lab/hosts.yml --host db01
```

`--graph` thích hợp để kiểm tra **tư cách thành viên nhóm**, còn `--host` thích hợp để quan sát **giá trị hợp nhất theo host**. Với `--graph --vars`, output chứa biến nhiều nhóm; nó hữu ích để giải thích nguồn dữ liệu nhưng **không thay thế** việc giải quyết ưu tiên trên một host.

Đầu ra `--host web02` dự kiến chứa ít nhất các giá trị liên quan sau (đây là **trích đoạn minh họa**, không phải toàn bộ JSON):

```json
{
  "app_name": "inventory-demo",
  "app_port": 9090,
  "app_tier": "web",
  "backup_retention_days": 0,
  "log_level": "CRITICAL",
  "owner_team": "platform",
  "region": "south",
  "ansible_connection": "local"
}
```

Nếu output khác bảng dự kiến, kiểm tra kỹ **đường dẫn inventory**, cách đặt tên `group_vars`/`host_vars`, dấu thụt lề YAML, priority ở nhóm `south`, và liệu bạn có truyền biến bổ sung qua `-e` hoặc biến môi trường làm thay đổi cấu hình không.

### 9.1. Khi nào dùng `--list`?

```bash
ansible-inventory -i inventories/lab/hosts.yml --list
```

`--list` in ra toàn bộ inventory và thường có phần `_meta.hostvars` để máy hoặc công cụ CI xử lý. Với lab không có secret, lệnh này hữu ích để học cách inventory được chuyển thành dữ liệu có cấu trúc. **Không in nguyên `--list`/`--host` của inventory production ra log công khai**: hostvars có thể chứa thông tin tài khoản, địa chỉ nội bộ hoặc giá trị bí mật đã được giải mã/thu thập.

Không dùng `--export` nếu mục tiêu là kiểm tra chính xác những gì Ansible đã xử lý, vì tài liệu CLI nêu `--export` tối ưu định dạng **để xuất inventory**, không phải biểu diễn đầy đủ dữ liệu hiệu lực sau khi resolve.

### 9.2. Khi nào `--limit` không giúp kiểm tra `--host`?

`ansible-inventory --graph` và `--host` **không tuân theo `--limit` theo cách người dùng thường kỳ vọng**: tài liệu CLI ghi rõ chúng bỏ qua limit khi lấy graph hoặc host cụ thể. Do đó, để đánh giá inventory đúng môi trường, trước tiên phải chọn đúng `-i`. Không dựa vào `--limit staging` nếu `-i` đang trỏ tới production.

## 10. Viết playbook kiểm tra biến hiệu lực trên từng host

Lệnh `ansible-inventory --host` cho thấy biến host đã được hợp nhất ở mức inventory. Để có một **bài kiểm thử hồi quy** trong CI, ta còn cần kiểm tra giá trị Ansible nhìn thấy lúc một task thực thi.

Tạo `playbooks/verify-inventory.yml`:

```yaml
# playbooks/verify-inventory.yml
---
- name: Xác minh group membership và biến hiệu lực trên inventory lab
  hosts: managed
  gather_facts: false
  become: false

  vars:
    # Giá trị mong đợi là dữ liệu test; không dùng làm cấu hình production.
    expected_by_host:
      web01:
        app_tier: web
        region: north
        app_port: 8080
        log_level: ERROR
        backup_retention_days: 0
      web02:
        app_tier: web
        region: south
        app_port: 9090
        log_level: CRITICAL
        backup_retention_days: 0
      db01:
        app_tier: database
        region: south
        app_port: 5432
        log_level: DEBUG
        backup_retention_days: 14

  tasks:
    - name: Chặn thử nghiệm nếu inventory có thêm host ngoài bộ test
      ansible.builtin.assert:
        that:
          - (groups['all'] | sort) == (expected_by_host.keys() | list | sort)
          - inventory_hostname in expected_by_host
          - "'managed' in group_names"
          - ansible_connection == 'local'
        fail_msg: 'Đã chọn sai inventory hoặc connection plugin'

    - name: Xác nhận biến được giải quyết đúng cho host hiện tại
      ansible.builtin.assert:
        that:
          - app_name == 'inventory-demo'
          - owner_team == 'platform'
          - app_tier == expected_by_host[inventory_hostname].app_tier
          - region == expected_by_host[inventory_hostname].region
          - app_port | int == expected_by_host[inventory_hostname].app_port
          - log_level == expected_by_host[inventory_hostname].log_level
          - backup_retention_days | int == expected_by_host[inventory_hostname].backup_retention_days
        success_msg: 'Biến của {{ inventory_hostname }} đúng kỳ vọng'

    - name: Hiển thị tóm tắt không chứa secrets
      ansible.builtin.debug:
        msg:
          host: '{{ inventory_hostname }}'
          groups: '{{ group_names | sort }}'
          tier: '{{ app_tier }}'
          region: '{{ region }}'
          port: '{{ app_port }}'
          log_level: '{{ log_level }}'
          backup_retention_days: '{{ backup_retention_days }}'
```

`expected_by_host` chỉ được khai báo trong playbook để làm **mốc so sánh**; nó không trùng tên với `app_port`, `log_level` hay các biến cần kiểm tra, nên không ghi đè giá trị đang được đánh giá. Nếu bạn đặt `vars: { log_level: INFO }` ngay trong play, bạn sẽ **thay đổi chính thứ đang muốn đo** và kết quả không còn là precedence thuần của inventory.

Task `assert` và `debug` không chủ động thay đổi service/file. Guard kiểm tra `groups['all']` giúp phát hiện inventory có host ngoài danh sách lab; tuy nhiên nó là **phép thử của code**, không phải ranh giới bảo mật thay cho quyền CI. Người có quyền sửa playbook hoặc dùng inventory khác vẫn có thể thay đổi guard, vì vậy môi trường lab không nên chứa credentials production.

### 10.1. Chạy bài kiểm thử có thứ tự

```bash
# 1. Chỉ đọc cấu trúc và tập host
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml --list-hosts

# 2. Kiểm tra cú pháp mà chưa chạy task
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml --syntax-check

# 3. Chạy bài test bằng local connection, không SSH tới host thật
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml
```

Ở `--list-hosts`, phải có đúng `web01`, `web02`, `db01`. Ở lần chạy thật, mỗi alias hoàn thành hai phép `assert` và một `debug` nếu các file được tạo đúng. **Không cung cấp số liệu `ok`/`changed` cố định** như thể bài test đã được thực thi ở đây; kết quả cụ thể do phiên bản Ansible, callback và điều kiện lab quyết định. Với cấu hình minh họa không thay đổi hệ thống, `changed` về nguyên tắc phải bằng `0`.

### 10.2. Vì sao ba alias local vẫn có biến khác nhau?

Ansible xác định biến dựa trên **`inventory_hostname` và group membership**, không dựa hoàn toàn vào địa chỉ IP/đích kết nối. Vì vậy, dù ba alias thực thi module trên cùng một controller nhờ connection `local`, chúng vẫn có bộ biến đã làm phẳng khác nhau. Đây là cách an toàn để kiểm tra logic inventory **trước khi có máy thật**.

Tuy nhiên, đừng dùng lab này để chứng minh ba web/database server thật đã cấu hình thành công. Khi chuyển từ `local` sang `ssh`, còn phải kiểm tra hệ điều hành đích, Python, SSH, `become`, firewall, quyền ghi file và kết quả ứng dụng.

## 11. Thực nghiệm thay đổi precedence có kiểm soát

Để hiểu không chỉ ghi nhớ, hãy thử từng thay đổi **trong bản lab do bạn tạo**, luôn chạy lại `--host` và `verify-inventory.yml` sau đó.

### Thí nghiệm A — Bỏ override ở mức host

Tạm bỏ dòng `log_level: CRITICAL` khỏi `host_vars/web02.yml` nhưng giữ `ansible_group_priority: 20` trên `south`.

**Dự đoán:** `web02` còn thuộc cả `web` (ERROR) và `south` (DEBUG). Vì priority của `south` cao hơn, `log_level` hiệu lực trở thành **`DEBUG`**. Bài test hiện có sẽ fail vì vẫn kỳ vọng `CRITICAL` — đó là kết quả đúng của một bài kiểm thử hồi quy khi dữ liệu bị thay đổi.

Khôi phục `log_level: CRITICAL` để hoàn thành thí nghiệm và đưa lab về baseline trước khi thử tiếp.

### Thí nghiệm B — Đổi thứ tự hai nhóm đồng cấp

Sau khi đã tạm bỏ `log_level` từ `host_vars/web02.yml`, đổi `ansible_group_priority` của `south` từ `20` về `1` (hoặc bỏ trường này). Tại cùng cấp nhóm, `south` đứng **trước `web` theo tên** nên `web` được hợp nhất sau.

**Dự đoán:** `web02.log_level` là **`ERROR`** thay vì `DEBUG`. `db01` vẫn có thể lấy `DEBUG` từ `south` vì tên `database` đứng trước `south` theo thứ tự chữ cái. Điều này chứng minh **thứ tự giữa các nhóm đồng cấp** là một yếu tố riêng, không phải quy tắc 'nhóm khu vực luôn thắng nhóm vai trò'.

Khôi phục `ansible_group_priority: 20` và `host_vars/web02.yml` như ban đầu sau thí nghiệm.

### Thí nghiệm C — Tạo override ở cấp task

Giả sử bạn thêm một task thử nghiệm:

```yaml
- name: Minh họa biến của task có độ ưu tiên cao hơn inventory
  ansible.builtin.debug:
    msg: 'log_level trong task là {{ log_level }}'
  vars:
    log_level: TRACE_TEST_ONLY
```

Trong task đó, `log_level` trở thành `TRACE_TEST_ONLY` cho các host vì **task vars thuộc nhóm nguồn có precedence cao hơn inventory vars**. Lệnh `ansible-inventory --host web02` vẫn cho thấy `CRITICAL` vì nó chỉ xem nguồn inventory, không thực thi task có `vars:`. Không đặt task mẫu này vào playbook kiểm chứng gốc khi muốn assert các giá trị inventory.

### Thí nghiệm D — Extra vars từ CLI

```bash
# Chỉ thực hiện với dữ liệu giả trong bài lab
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml -e 'log_level=TRACE_TEST_ONLY'
```

Lần chạy này **dự kiến thất bại** ở assertion `log_level`, vì `--extra-vars` thường có precedence cao hơn các biến inventory và playbook. Đây là thí nghiệm để giải thích cơ chế, không phải cách cấu hình production. Đừng truyền password, SSH key hoặc token thật bằng `-e` trên command line vì có nguy cơ xuất hiện trong process list/log.

## 12. Một số quy tắc precedence dễ bị hiểu nhầm

| Nguồn/quan hệ | Nguyên tắc cần nhớ | Ví dụ trong lab |
|---|---|---|
| `all` → nhóm cha | Nhóm cha có thể ghi đè `all` | `managed.log_level=WARNING` thắng `all.INFO` |
| Nhóm cha → nhóm con | Nhóm con có thể ghi đè nhóm cha | `web.ERROR` thắng `managed.WARNING` |
| Hai nhóm con đồng cấp | Theo tên nhóm, trừ khi dùng `ansible_group_priority` | `south.DEBUG` thắng `web.ERROR` với priority 20 |
| Nhóm → host_vars | Host vars thắng biến nhóm của inventory | `web02.log_level=CRITICAL` thắng `south.DEBUG` |
| Inventory vars → play/task vars | Play/task vars thường có độ ưu tiên cao hơn biến inventory | `vars: log_level: TRACE_TEST_ONLY` trong task |
| Inventory → `-e` | Extra vars có mức ưu tiên rất cao | `-e log_level=TRACE_TEST_ONLY` thắng `host_vars` |
| `-u` vs `ansible_user` | Connection variable `ansible_user` có thể ghi đè tùy chọn CLI `-u` | Không lấy `-u` làm bằng chứng user SSH cuối cùng |
| `--limit` vs `-i` | `--limit` chỉ lọc trong inventory đã chọn | Trỏ production bằng `-i` vẫn là production |

Đừng biến bảng trên thành 'tất cả biến Ansible chỉ có 6 cấp'. Trong thực tế còn role defaults, role vars, facts, `set_fact`, `include_vars`, task/block vars, play vars, vars_files và nhiều nguồn khác với thứ tự chính xác được ghi trong tài liệu **Variable precedence**. Bài lab chủ yếu chứng minh **quan hệ giữa inventory groups và host vars**.

### 12.1. Vì sao `group_vars` không nên trở thành nơi chứa mọi ngoại lệ?

`group_vars` phù hợp cho giá trị áp dụng chung; `host_vars` phù hợp cho ngoại lệ thật sự. Nếu đặt nhiều ngoại lệ vào `group_vars` theo những nhóm tùy biến chồng lấn, một host có thể chịu ảnh hưởng khó đoán khi thêm nhóm mới. Hãy đặt tên biến đủ đặc trưng (`web_listen_port`, `db_port`, `region_ntp_servers`) nếu vai trò khác nhau dùng các khái niệm khác nhau, thay vì dùng chung `app_port` cho mọi dịch vụ và phải tranh ưu tiên liên tục.

### 12.2. Biến dạng dictionary không mặc định được hợp nhất sâu

Giả sử thay vì biến đơn lẻ, bạn dùng:

```yaml
# group_vars/all.yml — ví dụ riêng, không thêm vào baseline
app_settings:
  tls_enabled: true
  retries: 3
```

```yaml
# group_vars/web.yml — ví dụ riêng
app_settings:
  retries: 5
```

Theo hành vi mặc định `hash_behaviour=replace`, **dictionary `app_settings` của nhóm web thường thay thế cả mapping từ `all`**, không tự giữ `tls_enabled`. Đừng bật global hash merge như cách chữa nhanh vì nó làm thay đổi cách toàn bộ inventory được giải quyết. Nếu cần ghép dictionary, dùng `combine` có chủ đích trong role/playbook hoặc thiết kế tách các biến cấp lá, kèm kiểm thử đầu ra.

## 13. Tách inventory development, staging và production

Lab dùng một inventory có ba alias local. Trong vận hành thật, thường nên tách **nguồn host và secrets theo môi trường**, ví dụ:

```text
inventories/
├── ci/
│   ├── hosts.yml
│   └── group_vars/
├── development/
│   ├── hosts.yml
│   ├── group_vars/
│   └── host_vars/
├── staging/
│   ├── hosts.yml
│   ├── group_vars/
│   └── host_vars/
└── production/
    ├── hosts.yml
    ├── group_vars/
    └── host_vars/
```

`group_vars` bên cạnh một inventory là cách rõ ràng để giới hạn các biến thuộc môi trường. Roles có thể được dùng lại nhưng **inventory, connection credentials và Vault IDs phải được cấp quyền riêng**.

Một số lưu ý vận hành:

- Nếu chạy `ansible-playbook -i inventories/production/hosts.yml ... --limit web`, `--limit web` vẫn chọn **web trong production**, không phải CI.
- Nếu truyền nhiều nguồn `-i inventories/staging/... -i inventories/production/...`, Ansible có thể **hợp nhất inventory**, không coi đó là hai môi trường chạy riêng biệt. Tránh ghép nhiều nguồn khi mục tiêu chỉ kiểm tra một môi trường.
- Không mang `ansible_connection: local` của lab sang production. Với Linux thường dùng `ssh`, Windows có thể dùng `winrm`/`psrp`, thiết bị mạng có thể dùng `network_cli`/`httpapi`.
- Không đặt mật khẩu plaintext vào inventory/group_vars. Dùng Vault hoặc secret manager theo môi trường, giới hạn người đọc và log.
- Chốt đúng host bằng `ansible-inventory --graph`, `ansible-playbook --list-hosts`, `--limit` khi cần, rồi mới check mode và rollout theo batch.

### Quy trình kiểm tra trước một đợt thay đổi

```mermaid
flowchart TD
    A[Chọn inventory theo môi trường] --> B[Kiểm tra --graph và host membership]
    B --> C[Kiểm tra --host cho host quan trọng]
    C --> D[Kiểm tra --list-hosts của playbook]
    D --> E[Lint / syntax check / assert các biến mong đợi]
    E --> F{Đúng host và giá trị?}
    F -->|Không| G[Sửa inventory hoặc source of truth]
    G --> B
    F -->|Có| H[--check --diff trên lab/staging khi module hỗ trợ]
    H --> I[Phê duyệt, deploy theo batch và hậu kiểm]
```

**Điểm kiểm soát quan trọng:** `ansible-inventory` có thể phân tích inventory mà không kết nối host, nhưng inventory **động** có thể gọi API cloud, còn biến trong hostvars có thể nhạy cảm. Đừng lưu `--list`/`--host` production vào artifact công khai. Khi cần một báo cáo cho CI, chỉ xuất **những trường được chọn và đã được xác nhận không chứa secret**.

## 14. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Host bị chọn nhiều lần trong graph | Host thuộc nhiều nhóm | Đây thường là điều hợp lệ; kiểm tra `--list-hosts` và `inventory_hostname` |
| `web02.log_level` thành `ERROR` thay vì `CRITICAL` | `host_vars/web02.yml` không được nạp, sai tên hoặc sai path | Kiểm tra đúng vị trí `inventories/lab/host_vars/web02.yml`, dùng `--host web02` |
| `web02.log_level` thành `ERROR` thay vì `DEBUG` khi bỏ host override | `south` không có `ansible_group_priority: 20` hoặc priority đặt sai chỗ | Đưa priority vào **inventory source**, không phải `group_vars/south.yml` |
| `db01.backup_retention_days` là `7` thay vì `14` | Không nạp `host_vars/db01.yml` | Kiểm tra tên host chính xác, directory, YAML và source inventory |
| `app_tier` undefined | Host không thuộc `web` hay `database`, hoặc group_vars thiếu | Kiểm tra `--graph` và `group_vars` tương ứng |
| `ansible-inventory --host` đúng nhưng task dùng giá trị khác | Play/task/role vars, `set_fact`, `-e`, `vars_files`, precedence ngoài inventory | Kiểm tra nguồn biến trong ngữ cảnh task, không chỉ inventory |
| Biến trong `group_vars` không được nạp ở CI | Runner chạy sai root, sai path inventory/playbook, plugin vars không có | Chỉ rõ `-i`, chạy cùng cấu trúc repo, kiểm tra `ansible-config` |
| `localhost` chạy trên controller thay vì host giả | Đã đặt `ansible_connection: local` trong lab | Đây là dụng ý bài thực hành; bỏ/đổi theo môi trường thật có quyền |
| Task `assert` fail sau khi sửa một host var | Giá trị thực không còn khớp `expected_by_host` | Đối chiếu ý định thay đổi; cập nhật expectation chỉ khi thay đổi được duyệt |
| `--limit` tưởng là cách chọn environment | Đã dùng sai `-i` | Chọn inventory environment trước, `--limit` chỉ thu hẹp tập host |
| Dictionary mất một khóa khi nhóm con override | Mặc định replace cả mapping | Tách biến, dùng `combine` có kiểm soát; không tùy tiện bật hash merge global |
| CI rò rỉ thông tin trong inventory output | `--list`/`--host` in hostvars | Chỉ xuất metadata được phép; bảo vệ logs, Vault và secrets |

## 15. Bài tập thực hành nâng cao

### Bài 1 — Tự giải thích biến hiệu lực, không chạy Ansible

Chỉ dựa vào các file YAML ở mục 4–7, hãy tính `app_port`, `log_level`, `backup_retention_days`, `region` và `app_tier` của `web01`, `web02`, `db01`. Sau đó so sánh với bảng mục 8 và giải thích **chính xác biến thắng ở lớp nào**. Không chỉ trả lời tên biến; phải nêu tên file/nhóm quyết định.

### Bài 2 — Phát hiện lỗi thêm host sai nhóm

Giả sử người khác thêm `web03` vào `web` nhưng quên đặt `north` hoặc `south`. `app_port` và `app_tier` có thể vẫn được xác định; **`region` sẽ không tồn tại** nếu không có nơi nào khác khai báo. Dự đoán biểu hiện trong `--host web03` và task `assert`. Hãy đề xuất quy ước bắt buộc host phải thuộc đúng một nhóm khu vực, hoặc thêm một schema validation trong quy trình CI.

### Bài 3 — Hiệu ứng của nhóm đồng cấp

Tạm loại `log_level` trong `host_vars/web02.yml`, đổi `ansible_group_priority` nhóm `south` từ `20` thành `1`. Hãy dự đoán `log_level` của `web02`, `db01`. Giải thích bằng thứ tự tên nhóm đồng cấp **chứ không viện dẫn 'vai trò luôn ưu tiên khu vực'**. Khôi phục baseline sau bài thử.

### Bài 4 — Phân biệt inventory variables và `-e`

Chạy `verify-inventory.yml` với `-e log_level=TRACE_TEST_ONLY` trong lab. Vì sao các assertion đang kiểm tra `log_level` lại fail dù `ansible-inventory --host` không thay đổi khi xem không kèm extra vars? Nêu lợi ích và rủi ro khi CI cho phép caller truyền arbitrary `-e` vào job cấu hình nhiều máy.

### Bài 5 — Chuyển thiết kế sang nhiều môi trường

Từ inventory lab hiện tại, đề xuất ba inventory riêng cho development, staging, production. Những giá trị nào thuộc cấu hình chung của role nên giữ trong role defaults? Những giá trị nào phải ở `group_vars` theo environment, host_vars hoặc secret manager? Thiết kế bước kiểm tra để một job CI của development **không thể** vô tình lấy inventory và credential production.

### Bài 6 — Xử lý biến dạng dictionary

`group_vars/all.yml` chứa `app_settings: { retries: 3, tls_enabled: true }`, còn `group_vars/web.yml` chứa `app_settings: { retries: 5 }`. Với chế độ merge mặc định, `tls_enabled` ở `web01` có còn hay không? Hãy giải thích vì sao nên dùng biến cấp lá hoặc `combine` trong role nếu muốn giữ các khóa khác, thay vì giả định Ansible luôn deep-merge.

## 16. Checklist hoàn thành bài lab

- [ ] `hosts.yml` xác định đúng nhóm cha `managed`, nhóm `web`/`database`/`north`/`south` và ba alias host.
- [ ] `web01` thuộc `web` + `north`; `web02` thuộc `web` + `south`; `db01` thuộc `database` + `south`.
- [ ] `ansible_group_priority: 20` của `south` nằm **trong inventory source**, không đặt ở `group_vars/south.yml`.
- [ ] Các file `group_vars` và `host_vars` đúng tên nhóm/host, đúng thư mục và cú pháp YAML.
- [ ] `ansible-inventory --graph`, `--host web01/web02/db01` cho giá trị như bảng dự kiến.
- [ ] `--list-hosts` cho đúng ba alias, không có host ngoài lab.
- [ ] Playbook `verify-inventory.yml` dùng `assert` để kiểm chứng các giá trị hiệu lực mà không thay đổi host thật.
- [ ] Hiểu vì sao `host_vars` thắng các nhóm và vì sao `-e`/play vars có thể thay đổi kết quả khi chạy task.
- [ ] Không đặt secret plaintext hoặc inventory production trong lab; không công khai output `--list`/`--host` của môi trường nhạy cảm.
- [ ] Khi áp dụng thật, inventory được tách theo môi trường và có quy trình lint, syntax check, check mode, review và rollout phù hợp.

## Tài liệu tham khảo chính thức

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): cấu trúc nhóm cha/con, host thuộc nhiều nhóm, `group_vars`/`host_vars`, merge và `ansible_group_priority`.
- [Ansible — `ansible-inventory` CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): `--graph`, `--vars`, `--host`, `--list`, `--playbook-dir` và giới hạn của `--export`.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): biến host/group, variable precedence, scope và `hostvars`.
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): phân biệt config, CLI options, play keywords, inventory và `-e`.
- [Ansible — YAML inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/yaml_inventory.html): định dạng inventory YAML, children, hosts và vars.
- [Ansible — `host_group_vars` vars plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/host_group_vars_vars.html): đường dẫn tải `group_vars` và `host_vars` từ inventory/playbook.
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): chọn host với group patterns và `--limit`.
- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): kiểm tra điều kiện bằng `that`, `fail_msg` và `success_msg`.
