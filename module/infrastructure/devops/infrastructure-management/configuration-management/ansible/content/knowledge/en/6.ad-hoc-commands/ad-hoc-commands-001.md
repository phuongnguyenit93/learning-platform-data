# Cú pháp `ansible`, host pattern và lựa chọn module

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết đúng cú pháp của lệnh ad hoc `ansible`, phân biệt **host pattern**, **module** và **module arguments**.
- Dùng pattern để chọn một host, một nhóm, hợp nhiều nhóm, giao nhóm và loại trừ host trước khi thực thi.
- Chọn module phù hợp với mục tiêu kiểm tra, đọc thông tin, quản lý tệp/gói/dịch vụ và hiểu khi nào cần dùng `command`, `shell` hoặc `raw`.
- Kiểm tra phạm vi host bằng `--list-hosts`, chạy thử thay đổi bằng `--check`/`--diff` khi module hỗ trợ và đọc trạng thái chạy.
- Nhận ra giới hạn của ad hoc commands để chuyển tác vụ lặp lại sang playbook/role, đồng thời quản lý nhiều máy một cách nhất quán.

## 1. Lệnh ad hoc là gì?

Trong Ansible, **ad hoc command** là cách thực thi *một module* trên tập host được chọn bằng một lệnh CLI. Nó phù hợp với các thao tác ngắn như kiểm tra kết nối, xem dung lượng đĩa, lấy facts, thử cấu hình hoặc thay đổi nhỏ có kiểm soát. Lệnh ad hoc sử dụng chính inventory, kết nối SSH/WinRM, module và biến mà bạn sẽ dùng trong playbook.

Cú pháp khái quát:

```bash
ansible <host_pattern> -i <inventory> -m <module> -a '<module_arguments>' [options]
```

Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `ansible` | CLI thực thi lệnh ad hoc | `ansible` |
| `<host_pattern>` | Biểu thức chọn host từ inventory | `web`, `web01`, `'web:&production'` |
| `-i` / `--inventory` | Nguồn inventory | `-i inventory.yml` |
| `-m` / `--module-name` | Tên module được chạy | `-m ansible.builtin.ping` |
| `-a` / `--args` | Tham số truyền cho module | `-a 'uptime'` |
| `-u` / `--user` | Người dùng kết nối từ xa | `-u deploy` |
| `-b` / `--become` | Yêu cầu nâng quyền khi thực thi | `-b` |
| `--limit` / `-l` | Thu hẹp thêm tập host đã chọn | `--limit web01` |
| `--list-hosts` | Liệt kê host khớp pattern mà **không chạy module** | `--list-hosts` |

Ví dụ đọc dung lượng phân vùng gốc trên nhóm `web`:

```bash
ansible -i inventory.yml web \
  -m ansible.builtin.command \
  -a 'df -h /'
```

Quá trình cơ bản:

```text
Inventory (.yml/.ini/dynamic)
          |
          v
  Host pattern chọn host
          |
          v
  Ansible thiết lập kết nối
          |
          v
  Module + đối số thực thi trên host đích
          |
          v
  Kết quả: SUCCESS / CHANGED / FAILED / UNREACHABLE
```

**Lưu ý quan trọng:** ad hoc command vẫn có thể sửa cấu hình thật hoặc chạy trên hàng trăm máy. Cú pháp một dòng không làm cho tác vụ trở thành thử nghiệm vô hại. Luôn xác nhận inventory và tập host trước khi thực thi lệnh có tác động.

## 2. Inventory mẫu xuyên suốt bài học

Để nghiên cứu host pattern mà không cần máy chủ thật, tạo file `inventory.yml`:

```yaml
---
all:
  vars:
    ansible_connection: ssh
    ansible_user: deploy

  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
        web-stg01:
          ansible_host: 192.0.2.13

    db:
      hosts:
        db01:
          ansible_host: 192.0.2.21

    production:
      hosts:
        web01: {}
        web02: {}
        db01: {}

    staging:
      hosts:
        web-stg01: {}

    canary:
      hosts:
        web02: {}
```

Các địa chỉ `192.0.2.x` là địa chỉ **dành cho tài liệu minh họa**, không phải máy SSH để bạn kết nối. Phần kiểm tra pattern trong bài chỉ dùng `--list-hosts` và `ansible-inventory`, nên không cần các địa chỉ này hoạt động.

Trong mẫu:

| Host | Nhóm chức năng | Môi trường | Nhóm đặc biệt |
| --- | --- | --- | --- |
| `web01` | `web` | `production` | — |
| `web02` | `web` | `production` | `canary` |
| `web-stg01` | `web` | `staging` | — |
| `db01` | `db` | `production` | — |

Một host có thể thuộc **nhiều nhóm**. `web02` là một host logic duy nhất dù xuất hiện trong `web`, `production` và `canary`. Tên như `web02` là `inventory_hostname`; biến `ansible_host` giữ địa chỉ đích mà connection plugin sử dụng.

Kiểm tra cấu trúc trước khi học pattern:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web02
```

Lệnh `ansible-inventory` giúp quan sát nhóm và biến, còn `ansible ... --list-hosts` sẽ kiểm tra **biểu thức chọn host** cụ thể.

## 3. Host pattern: cách Ansible chọn tập máy

Host pattern là biểu thức ở vị trí đối số đầu tiên của `ansible`. Nó chọn các host từ inventory, khác với địa chỉ mạng dùng để kết nối. Khi pattern chứa ký tự có ý nghĩa với shell như `*`, `!` hoặc `&`, hãy đặt nó trong dấu nháy để shell không xử lý trước Ansible.

### 3.1. Chọn một host, một nhóm hoặc tất cả host

```bash
# Một host theo tên inventory
ansible -i inventory.yml web01 --list-hosts

# Tất cả host thuộc nhóm web
ansible -i inventory.yml web --list-hosts

# Toàn bộ host trong inventory
ansible -i inventory.yml all --list-hosts

# Nhóm production
ansible -i inventory.yml production --list-hosts
```

Dự kiến:

- `web01` → chỉ `web01`.
- `web` → `web01`, `web02`, `web-stg01`.
- `all` → cả bốn host.
- `production` → `web01`, `web02`, `db01`.

`all` là nhóm đặc biệt chứa mọi host trong inventory. `ungrouped` là nhóm đặc biệt dành cho các host chưa thuộc một nhóm thông thường nào; trong mẫu này, các host đều đã có nhóm.

### 3.2. Hợp hai tập host (OR)

Dùng dấu hai chấm `:` hoặc dấu phẩy `,` để gộp các nhóm/host:

```bash
ansible -i inventory.yml 'web:db' --list-hosts
ansible -i inventory.yml 'web,db' --list-hosts
```

Cả hai cùng chọn **bốn host khác nhau** trong mẫu. Nếu host nằm trong cả hai nhóm thì nó vẫn được chọn theo **định danh host**, không được nhân đôi chỉ vì trùng nhóm.

### 3.3. Giao hai tập host (AND)

Dùng `:&` để chỉ chọn host có mặt trong **cả hai nhóm**:

```bash
ansible -i inventory.yml 'web:&production' --list-hosts
```

Kết quả mong đợi: `web01`, `web02`. Máy `web-stg01` thuộc `web` nhưng không thuộc `production` nên bị loại; `db01` thuộc `production` nhưng không thuộc `web` nên cũng bị loại.

### 3.4. Loại trừ một tập host (NOT)

Dùng `:!` để loại khỏi một tập đã chọn:

```bash
ansible -i inventory.yml 'web:!canary' --list-hosts
```

Kết quả: `web01` và `web-stg01`. Host `web02` thuộc `canary` nên bị loại.

Có thể kết hợp nhiều điều kiện để chọn các máy web của production, ngoại trừ canary:

```bash
ansible -i inventory.yml 'web:&production:!canary' --list-hosts
```

Kết quả: chỉ `web01`.

Ansible xử lý phép hợp, giao và loại trừ theo các quy tắc riêng của parser host pattern. Khi phối hợp nhiều biểu thức, **luôn xác minh tập host bằng `--list-hosts`**, không suy đoán dựa vào cách một ngôn ngữ lập trình khác ưu tiên toán tử.

### 3.5. Pattern với ký tự đại diện

```bash
ansible -i inventory.yml 'web*' --list-hosts
```

Ví dụ này chọn các host phù hợp với pattern bắt đầu bằng `web`. Cần nhớ wildcard có thể khớp **tên nhóm** cũng như tên host; kết quả phụ thuộc inventory thực tế. Dùng `--list-hosts` để thấy đầy đủ danh sách và tránh vô tình chọn thêm máy không mong muốn.

### 3.6. Bảng tổng hợp có thể đối chiếu

| Pattern | Phép chọn | Host được chọn trong ví dụ |
| --- | --- | --- |
| `web01` | Một host | `web01` |
| `web` | Nhóm | `web01`, `web02`, `web-stg01` |
| `production` | Nhóm môi trường | `web01`, `web02`, `db01` |
| `web:db` | Hợp (OR) | Cả bốn host |
| `web:&production` | Giao (AND) | `web01`, `web02` |
| `web:!canary` | Loại trừ (NOT) | `web01`, `web-stg01` |
| `web:&production:!canary` | Giao rồi loại trừ | `web01` |
| `all:!production` | Tất cả trừ production | `web-stg01` |

Mỗi dòng có thể được thử bằng `ansible -i inventory.yml '<pattern>' --list-hosts`. Đầu ra có thể khác thứ tự hiển thị, nhưng tập host khớp vẫn là điều cần so sánh.

### 3.7. Dùng `--limit` để thu hẹp phạm vi

Giả sử bạn muốn chạy trên nhóm `production`, nhưng chỉ cho phép thử trên `web01`:

```bash
ansible -i inventory.yml production \
  --limit web01 \
  --list-hosts
```

Kết quả: `web01`. `--limit` tạo thêm **điều kiện giới hạn** trên các host đã khớp pattern ban đầu. Nó không mở rộng phạm vi để thêm host nằm ngoài pattern.

Ví dụ khác:

```bash
ansible -i inventory.yml web \
  --limit 'production:!canary' \
  --list-hosts
```

Kết quả chỉ còn `web01`. Điều này hữu ích khi bạn muốn giữ lệnh chung theo nhóm nhưng thực hiện từng đợt kiểm tra.

> Khi thử pattern chứa `!`, hãy dùng dấu nháy đơn như các ví dụ trên trong Bash hoặc PowerShell. Shell và công cụ khác có thể diễn giải dấu `!`, `*` theo cách riêng nếu pattern không được trích dẫn.

## 4. Chọn module và truyền đối số bằng `-m`, `-a`

Sau khi chọn host, hãy xác định **hành động chính xác** cần thực thi. Thông thường, bạn nên chọn module chuyên dụng vì Ansible có thể kiểm tra trạng thái đích và chỉ báo thay đổi.

Ví dụ đầu tiên:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.ping
```

Ý nghĩa:

- Pattern `web01` xác định máy cần kiểm tra.
- `-m ansible.builtin.ping` chỉ rõ module kiểm tra khả năng kết nối và chạy Python trên máy đích.
- Không cần `-a` vì module `ping` không yêu cầu tham số bắt buộc.

Kết quả thành công thường tương tự:

```text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

`ansible.builtin.ping` **không phải ICMP ping**: nó cần phương thức kết nối Ansible thích hợp và môi trường Python tương thích trên máy đích. Trên Windows thường dùng module `ansible.windows.win_ping` cùng connection plugin và collection phù hợp.

### 4.1. Những module thường dùng

| Nhu cầu | Module | Ví dụ đối số | Ghi chú |
| --- | --- | --- | --- |
| Kiểm tra kết nối và Python trên host Unix | `ansible.builtin.ping` | Không bắt buộc | Không kiểm tra ICMP |
| Thu thập thông tin hệ thống | `ansible.builtin.setup` | `filter=ansible_distribution*` | Trả về facts; lưu ý dữ liệu có thể nhạy cảm |
| Chạy một chương trình với đối số | `ansible.builtin.command` | `uptime`, `df -h /` | Không chạy qua shell |
| Chạy lệnh cần shell | `ansible.builtin.shell` | `'df -h / | tail -n 1'` | Có pipe/redirect/expansion; cần kiểm soát đầu vào |
| Thực thi lệnh thô qua transport | `ansible.builtin.raw` | `'command -v python3'` | Hữu ích khi bootstrap; không dùng cơ chế module Python thông thường |
| Quản lý file/thư mục/permission | `ansible.builtin.file` | `path=/tmp/demo state=directory mode=0755` | Khai báo trạng thái mong muốn |
| Sao chép tệp / nội dung | `ansible.builtin.copy` | `src=files/app.conf dest=/etc/app.conf` | `src` mặc định trên control node |
| Quản lý gói theo trình quản lý hệ điều hành | `ansible.builtin.package` | `name=nginx state=present` | Có thể cần `become` và backend phù hợp |
| Quản lý dịch vụ | `ansible.builtin.service` | `name=nginx state=started enabled=true` | Có thể cần nâng quyền; khác nhau giữa hệ điều hành |

Các module trên thuộc `ansible.builtin` được cung cấp bởi `ansible-core`. Module ngoài lõi thường nằm trong **collection** khác, chẳng hạn các module mạng, cloud hoặc Windows. Dùng **FQCN** (*Fully Qualified Collection Name*) như `ansible.builtin.file` giúp xác định rõ nguồn module và giảm nhầm tên.

Để xem hướng dẫn và các tham số chính xác cho module:

```bash
ansible-doc -t module ansible.builtin.command
ansible-doc -t module ansible.builtin.file
ansible-doc -t module ansible.builtin.shell
```

Nếu dùng module từ collection ngoài lõi, cần cài collection tương ứng trong môi trường thực thi, rồi kiểm tra bằng `ansible-doc`.

### 4.2. `command`, `shell` và `raw` khác nhau ra sao?

Ba module này có mục đích khác nhau và không nên chọn tùy tiện:

**`ansible.builtin.command`** chạy chương trình trực tiếp theo đối số, **không đi qua shell**. Vì vậy, các toán tử `|`, `>`, `&&`, mở rộng biến môi trường dạng `$HOME` hay wildcard do shell xử lý sẽ không hoạt động theo nghĩa của shell.

```bash
# Chạy chương trình df với các đối số "-h /"
ansible -i inventory.yml web \
  -m ansible.builtin.command -a 'df -h /'
```

**`ansible.builtin.shell`** dùng một shell trên máy đích để xử lý pipeline, chuyển hướng hoặc cú pháp shell cần thiết:

```bash
ansible -i inventory.yml web \
  -m ansible.builtin.shell \
  -a 'df -h / | tail -n 1'
```

Lưu ý: module `shell` tạo thêm bề mặt *shell injection* nếu bạn ghép dữ liệu không tin cậy vào chuỗi lệnh. Với tham số thông thường, ưu tiên module chuyên dụng hoặc `command`. Không dùng `shell` chỉ vì quen viết lệnh Linux.

**`ansible.builtin.raw`** gửi lệnh thô qua kết nối tới host, có thể hỗ trợ giai đoạn bootstrap khi máy đích chưa có Python phù hợp cho các module thường dùng:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.raw \
  -a 'command -v python3'
```

`raw` không hoạt động giống module Ansible bình thường về khả năng phân tích kết quả, check mode và báo cáo thay đổi. Chỉ dùng khi có lý do rõ ràng; khi quản lý trạng thái dài hạn nên chuyển sang module chuyên biệt.

**Một lỗi phổ biến:** viết `-m ansible.builtin.command -a 'ls /tmp | wc -l'` rồi kỳ vọng shell pipeline hoạt động. Dấu `|` không được `command` diễn giải thành phép nối lệnh; hãy dùng `shell` nếu thực sự cần pipeline hoặc chia thành các tác vụ có mục đích rõ.

### 4.3. Có thể bỏ `-m` hay `-a` không?

Nếu không truyền `-m`, mặc định của CLI ad hoc là `ansible.builtin.command`. Do đó:

```bash
ansible -i inventory.yml web01 -a 'uptime'
```

Tương đương về module được chọn với:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.command -a 'uptime'
```

Trong tài liệu nhóm, nên ghi rõ `-m` để người mới đọc dễ nhận ra loại hành động. Ngược lại, với `ansible.builtin.ping` không có đối số bắt buộc, có thể bỏ `-a` hoàn toàn.

Các module có tham số nhiều từ/ký tự đặc biệt cần **quote** phù hợp với shell chạy trên control node. Đối với tác vụ phức tạp, cấu trúc YAML của playbook dễ đọc và đáng tin cậy hơn cách nhồi nhiều tham số vào một dòng lệnh.

## 5. Chạy thử an toàn trên `localhost`

Vì inventory mẫu dùng địa chỉ IP chỉ phục vụ tài liệu, phần thực hành tác vụ thật sẽ chạy **cục bộ** trên máy Linux/macOS có Ansible và Python phù hợp.

### 5.1. Kiểm tra khả năng chạy module

```bash
ansible -i 'localhost,' localhost \
  -c local \
  -m ansible.builtin.ping
```

Dấu phẩy sau `localhost,` báo cho Ansible biết đây là **danh sách host inline**, không phải đường dẫn file tên `localhost`. Tùy chọn `-c local` yêu cầu chạy qua local connection thay vì kết nối SSH.

Nếu thành công, sẽ có `"ping": "pong"` và `"changed": false`. Không cần server ngoài.

### 5.2. Xem thông tin mà không sửa cấu hình

```bash
ansible -i 'localhost,' localhost \
  -c local \
  -m ansible.builtin.command \
  -a 'uname -s'
```

Module `command` thực thi `uname` và in dữ liệu, không chủ đích thay đổi trạng thái hệ thống.

### 5.3. Quan sát check mode rồi thực thi

Để tạo thư mục minh họa dưới `/tmp`:

```bash
# Xem trước thay đổi: module file hỗ trợ check mode
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-demo state=directory mode=0755' \
  --check --diff

# Chạy thật sau khi đã xem trước
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-demo state=directory mode=0755'

# Chạy lại để quan sát trạng thái hội tụ
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-demo state=directory mode=0755'
```

Lần chạy thật đầu tiên (nếu thư mục chưa tồn tại) thường báo `CHANGED`. Lần chạy lại với cùng trạng thái mong muốn thường báo `SUCCESS` với `changed=false`. Đây là biểu hiện của **tính idempotent** khi dùng module quản lý trạng thái.

Check mode mô phỏng các thao tác mà module hỗ trợ; `--diff` chỉ hiển thị khác biệt khi module có khả năng cung cấp diff. **Không xem `--check --diff` là cam kết không có side effect cho mọi module hoặc mọi tác vụ**; phải đọc tài liệu module về hỗ trợ check mode.

### 5.4. Tại sao ví dụ `localhost` hữu ích?

Nó tách ba vấn đề thường bị trộn lẫn:

- Cú pháp `ansible`, module và đối số có đúng không?
- Host pattern có chọn đúng máy trong inventory không?
- Kết nối từ xa và xác thực SSH có thành công không?

Thử trên localhost giúp học cú pháp và cơ chế module trước, còn khi làm việc trên remote host nên bắt đầu bằng `--list-hosts` rồi mới kiểm tra kết nối và thay đổi cấu hình.

## 6. Vận hành từ xa: giới hạn phạm vi, kết nối và nâng quyền

Khi hạ tầng thật đã được khai báo đúng, có thể dùng các lệnh sau theo thứ tự. Đầu tiên **chỉ liệt kê host**, chưa chạy module:

```bash
ansible -i inventory.yml 'web:&production:!canary' --list-hosts
```

Sau đó kiểm tra kết nối nếu có quyền truy cập máy thật:

```bash
ansible -i inventory.yml 'web:&production:!canary' \
  -m ansible.builtin.ping
```

Ví dụ kiểm tra trạng thái thư mục trên server:

```bash
ansible -i inventory.yml 'web:&production:!canary' \
  -m ansible.builtin.stat \
  -a 'path=/etc/nginx/nginx.conf'
```

`ansible.builtin.stat` chỉ lấy thông tin về đường dẫn. Đối với thay đổi package hay service, cần xác minh hệ điều hành, mức quyền và phạm vi tác động:

```bash
# Xem trước thay đổi nếu backend module hỗ trợ check mode
ansible -i inventory.yml 'web:&production:!canary' \
  -m ansible.builtin.package \
  -a 'name=nginx state=present' \
  --become --check
```

Lệnh trên chỉ là ví dụ cú pháp cho máy có package manager phù hợp. Nó không chạy được trên địa chỉ IP tài liệu và không bảo đảm mọi backend đều mô phỏng được đầy đủ thay đổi.

### Biến kết nối và nâng quyền

- `ansible_host`: địa chỉ kết nối thực tế; khác với tên host dùng trong pattern.
- `ansible_user`: tài khoản đăng nhập. Biến này trong inventory có thể có ưu tiên cao hơn tùy chọn thông thường `-u`.
- `ansible_port`: cổng của connection plugin; với SSH thường là 22 trừ khi cấu hình khác.
- `--become`/`-b`: nâng quyền khi chạy module; `-K`/`--ask-become-pass` cho phép yêu cầu mật khẩu nâng quyền khi cần.
- `--ask-pass`/`-k`: yêu cầu mật khẩu kết nối; khác với mật khẩu nâng quyền.

Có thể thêm `--forks 5` để điều khiển mức song song, nhưng nên bắt đầu với phạm vi host nhỏ. Số fork càng lớn không tự bảo đảm thay đổi an toàn hay hệ thống đích chịu tải tốt. Với việc thay đổi nhiều máy, thiết kế playbook có `serial`, kiểm thử và cách xử lý lỗi rõ ràng sẽ thích hợp hơn.

**Thông tin bí mật:** không đưa mật khẩu, token hoặc khóa riêng vào `-a`/`-e` dưới dạng rõ. Shell history, terminal logs và hệ thống theo dõi tiến trình có thể lưu lại chuỗi lệnh. Dùng Ansible Vault, credential store hoặc công cụ quản trị bí mật được tổ chức chấp nhận.

## 7. Đọc kết quả và xử lý lỗi

Đối với một host, lệnh ad hoc thường trả về thông tin ở dạng:

```text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

Hoặc:

```text
web01 | CHANGED | rc=0 >>
... ket qua cua lenh ...
```

Ý nghĩa các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| `SUCCESS` / `ok` | Module thực thi thành công, thường không báo thay đổi | Đọc giá trị trả về và xác nhận đúng mong đợi |
| `CHANGED` | Module thông báo đã thay đổi trạng thái hoặc có thay đổi theo logic module | Kiểm tra ảnh hưởng, ghi nhận sự khác biệt |
| `FAILED` | Có kết nối nhưng module/task thất bại | Xem thông báo lỗi, `rc`, tham số, quyền và phụ thuộc |
| `UNREACHABLE` | Ansible không thiết lập được kết nối phù hợp | Kiểm tra IP/DNS, SSH/WinRM, cổng, user, khóa, firewall |

Kết quả của module `command`/`shell` có thể chứa `rc` (mã thoát), `stdout` và `stderr`. Các module khác trả về cấu trúc chuyên biệt. Đọc tài liệu về giá trị trả về để tránh suy diễn từ một dòng thông báo.

**Đặc biệt:** `command` và `shell` thông thường có thể được Ansible đánh dấu `changed=true` chỉ vì lệnh được chạy, ngay cả khi lệnh chỉ đọc thông tin như `uptime`. Vì vậy, `CHANGED` ở module chạy lệnh **không phải bằng chứng rằng cấu hình hệ thống đã thay đổi**. Các module trạng thái như `file` hay `package` thường cung cấp thông tin thay đổi có ý nghĩa hơn.

Một số lỗi quen thuộc:

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| `No hosts matched` | Sai tên nhóm, pattern trống, `--limit` quá hẹp hoặc inventory sai | Dùng `ansible-inventory --graph` và `ansible ... --list-hosts` |
| `UNREACHABLE` / SSH timeout | Sai `ansible_host`, cổng hoặc kết nối mạng bị chặn | Dùng `ansible-inventory --host <alias>`, kiểm tra mạng/SSH |
| `Permission denied (publickey)` | Sai `ansible_user`, khóa SSH, quyền tài khoản | Xác nhận username, SSH agent/private key, quyền trên host |
| `couldn't resolve module/action` | Sai FQCN hoặc collection chứa module chưa cài | Tra `ansible-doc`, cài collection tương thích |
| `FAILED` khi dùng `ping` nhưng SSH được | Máy đích thiếu Python phù hợp hoặc cấu hình interpreter sai | Kiểm tra Python; dùng `raw` có mục đích khi bootstrap |
| Dùng `command` với `|`, `>` mà kết quả lạ | `command` không diễn giải cú pháp shell | Chọn module chuyên biệt; chỉ dùng `shell` nếu cần |
| Lệnh chạy trên quá nhiều host | Pattern hợp nhiều nhóm hoặc wildcard khớp rộng | Luôn chạy `--list-hosts` trước; áp `--limit` khi cần |
| `-u admin` mà vẫn đăng nhập bằng `deploy` | Biến `ansible_user` có ưu tiên cao hơn tùy chọn CLI thường | Kiểm tra biến hiệu lực và quy tắc precedence |

Khi cần chi tiết kết nối, có thể thêm `-vvv`, nhưng hãy bảo vệ log vì thông tin hạ tầng hoặc cấu hình xác thực có thể xuất hiện.

## 8. Khi nào dùng ad hoc, khi nào chuyển sang playbook?

| Ad hoc command phù hợp | Playbook/role phù hợp hơn |
| --- | --- |
| Kiểm tra nhanh host có chạy được module `ping` hay không | Quy trình triển khai nhiều bước có thứ tự |
| Xem facts, file metadata hoặc kiểm tra trạng thái nhất thời | Cấu hình cần lặp lại, review và theo dõi thay đổi |
| Thử một module trên phạm vi rất nhỏ | Quản lý phụ thuộc, handler, template Jinja2, biến có cấu trúc |
| Chẩn đoán sự cố ngắn với quyền hạn phù hợp | Triển khai có kiểm tra trước, phân lô, rollback và audit |

Các lệnh ad hoc hữu ích để khám phá hành vi Ansible, nhưng dễ thất lạc lịch sử “đã chạy gì, chạy trên máy nào và ở phiên bản nào” nếu chỉ ghi trong terminal. Với các tác vụ vận hành định kỳ hoặc thay đổi quan trọng, hãy đưa chúng vào playbook/role nằm trong Git, dùng inventory được quản lý và phiên bản module/collection tương thích. Khi thực thi cho nhiều đội, một nền tảng điều phối như Ansible Automation Platform có thể quản trị quyền chạy, lịch chạy, credential và lịch sử job.

Một tác vụ ad hoc:

```bash
ansible -i inventory.yml web \
  -m ansible.builtin.file \
  -a 'path=/opt/demo state=directory mode=0755' \
  --become
```

Có thể được chuyển thành playbook rõ ràng hơn:

```yaml
---
- name: Chuan hoa thu muc ung dung
  hosts: web
  become: true
  tasks:
    - name: Dam bao thu muc demo ton tai
      ansible.builtin.file:
        path: /opt/demo
        state: directory
        mode: "0755"
```

Playbook giúp review trong Git, bổ sung biến, điều kiện, handlers và kiểm thử qua `--syntax-check`/`--check --diff`. Tính hội tụ vẫn phụ thuộc lựa chọn module và cách viết tác vụ.

## 9. Bài tập thực hành và tự kiểm tra

### Bài tập 1: xác định tập host

Với inventory ở mục 2, hãy viết pattern để:

1. Chọn riêng `db01`.
2. Chọn tất cả host web của production.
3. Chọn mọi host production trừ canary.
4. Chọn cả web và db nhưng không trùng host logic.
5. Chỉ chọn web staging.

Đáp án tham khảo:

```bash
ansible -i inventory.yml db01 --list-hosts
ansible -i inventory.yml 'web:&production' --list-hosts
ansible -i inventory.yml 'production:!canary' --list-hosts
ansible -i inventory.yml 'web:db' --list-hosts
ansible -i inventory.yml 'web:&staging' --list-hosts
```

Chạy từng lệnh và so sánh tập host với bảng ở mục 2. Không có lệnh nào ở bài tập này thực thi module trên IP minh họa.

### Bài tập 2: lựa chọn module

Ghép nhu cầu với module thích hợp:

| Nhu cầu | Module nên chọn | Vì sao |
| --- | --- | --- |
| Kiểm tra khả năng chạy module trên Linux | `ansible.builtin.ping` | Có tín hiệu `pong` để kiểm tra kết nối/runtime |
| Xem `uptime` trên host | `ansible.builtin.command` | Chạy chương trình mà không cần shell |
| Dùng pipeline kết hợp `ps` và `grep` nếu thật sự cần | `ansible.builtin.shell` | Cần shell diễn giải pipe; phải kiểm soát đầu vào |
| Kiểm tra tồn tại của file cấu hình | `ansible.builtin.stat` | Lấy metadata, tránh chạy lệnh hệ điều hành trực tiếp |
| Tạo thư mục với quyền truy cập mong muốn | `ansible.builtin.file` | Khai báo trạng thái và có thể chạy lại |
| Máy Linux mới chưa có Python cho module thông thường | `ansible.builtin.raw` | Hỗ trợ bootstrap ban đầu |

### Bài tập 3: kiểm soát thay đổi

Trên máy Linux/macOS của bạn, chạy:

```bash
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-practice state=directory mode=0755' \
  --check --diff
```

Sau đó chạy thật (bỏ `--check --diff`), rồi chạy lại lần nữa. Ghi nhận sự khác biệt giữa đầu ra trước thay đổi, sau thay đổi và lúc trạng thái đã đúng. Chỉ xóa thư mục thực hành nếu bạn xác nhận đó là thư mục do chính bài tập vừa tạo ra.

### Câu hỏi tự kiểm tra

**1. Vì sao `ansible -i inventory.yml web --list-hosts` nên chạy trước lệnh đổi cấu hình?**  
Vì nó xác nhận chính xác danh sách host được chọn mà chưa khởi động module, giúp tránh sửa nhầm máy.

**2. `web:&production:!canary` chọn những host nào trong inventory mẫu?**  
Chỉ `web01`: nó thuộc `web` và `production`, không thuộc `canary`.

**3. `ansible.builtin.ping` có thay cho kiểm tra ICMP từ router được không?**  
Không. Module xác minh khả năng Ansible kết nối và chạy module trên host phù hợp, không gửi ICMP echo như tiện ích `ping` hệ điều hành.

**4. Vì sao module `file` thường tốt hơn `shell: mkdir -p ...` để tạo thư mục?**  
Vì `file` mô tả trạng thái đích mong muốn và cung cấp hành vi kiểm tra/hội tụ rõ ràng hơn, bao gồm quyền truy cập thư mục.

**5. `--check` có chắc chắn mô phỏng mọi module và mọi side effect không?**  
Không. Mức độ hỗ trợ khác nhau giữa các module; cần đọc tài liệu module và kiểm thử phù hợp.

**6. Khi chạy `ansible ... -a 'uptime'` mà không dùng `-m`, module nào được chọn mặc định?**  
`ansible.builtin.command`.

## Tài liệu tham khảo chính thức

- [Introduction to ad hoc commands — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/command_guide/intro_adhoc.html): cú pháp ad hoc, ví dụ module và hạn chế sử dụng.
- [Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): cách chọn host, hợp/giao/loại trừ và giới hạn phạm vi.
- [CLI `ansible`](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html): tùy chọn `-i`, `-m`, `-a`, `--list-hosts`, `--check`, `--diff`, `--limit` và `--become`.
- [The `ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): ý nghĩa module mặc định, giới hạn shell và xử lý đối số.
- [The `ansible.builtin.shell` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html): hành vi thực thi qua shell và các lưu ý đầu vào.
- [The `ansible.builtin.file` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): quản lý trạng thái file/thư mục và hỗ trợ check mode.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): mức ưu tiên các tùy chọn CLI và biến kết nối.
