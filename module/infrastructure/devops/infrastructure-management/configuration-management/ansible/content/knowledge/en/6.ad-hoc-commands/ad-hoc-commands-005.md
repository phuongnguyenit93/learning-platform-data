# Quản lý gói, tệp và dịch vụ qua lệnh ad hoc trong Ansible

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Sử dụng cú pháp `ansible <host-pattern> -m <module> -a '<arguments>'` để thực hiện một tác vụ trên một hoặc nhiều máy từ inventory.
- Phân biệt quản lý **gói phần mềm**, **tệp/thư mục** và **dịch vụ** bằng các module theo trạng thái mong muốn.
- Chọn đúng module `ansible.builtin.package`, `apt`, `dnf`, `file`, `copy`, `stat`, `service` và `systemd_service` trong tình huống phù hợp.
- Kiểm tra phạm vi máy đích, xem trước thay đổi với `--check`/`--diff`, hiểu kết quả `ok`, `changed`, `failed` và `unreachable`.
- Áp dụng lệnh ad hoc có kiểm soát, nhận ra khi nào cần chuyển chuỗi thao tác sang playbook, role và quy trình CI/CD.

## 1. Lệnh ad hoc giải quyết bài toán gì?

Trong vận hành DevOps, đôi khi kỹ sư cần xử lý một việc ngắn trên nhiều máy: bảo đảm Nginx đã được cài, tạo một thư mục chuẩn, phân phối một tệp cấu hình hoặc khởi động một dịch vụ. SSH vào từng máy để chạy lệnh thủ công khiến thao tác lặp lại, dễ bỏ sót và khó so sánh kết quả.

**Lệnh ad hoc** cho phép gọi trực tiếp một module Ansible trên những host được chọn từ inventory mà **không phải viết playbook riêng** cho mỗi việc nhỏ. Đây là một phần của khả năng tự động hóa cấu hình hạ tầng bằng Ansible: cùng cơ chế inventory, kết nối, module và quyền nâng cao vẫn được sử dụng khi thao tác nhanh.

Ví dụ, với hai máy Ubuntu thuộc nhóm `web`, một lệnh có thể yêu cầu cả hai đạt trạng thái “gói Nginx đã được cài”:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present'
```

Khác với chạy `apt install nginx` qua SSH trên từng máy, module `apt` làm việc theo **trạng thái mong muốn**: nếu gói đã có, thông thường nó không cần cài lại. Dù vậy, lệnh ad hoc vẫn là **một lần thực thi được kích hoạt chủ động**, không tự giám sát và sửa lệch cấu hình liên tục.

Các tình huống phù hợp gồm kiểm tra nhanh sức khỏe kết nối, xác minh trạng thái, khắc phục thay đổi đơn giản có phạm vi rõ ràng và thử một module trước khi đưa vào playbook. Với một quy trình có nhiều bước phụ thuộc, xử lý lỗi, thông báo handler, template phức tạp và yêu cầu kiểm soát dài hạn, playbook/role phù hợp hơn.

## 2. Cú pháp và cách Ansible chọn máy đích

Cấu trúc tổng quát:

```text
ansible [tùy chọn] <host-pattern> -m <module-FQCN> -a '<tham-số>'
```

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `-i` / `--inventory` | Chọn nguồn inventory (tệp tĩnh, plugin hoặc script động) | `-i inventory.ini` |
| `<host-pattern>` | Chọn host/nhóm từ inventory | `web`, `all` |
| `-m` / `--module-name` | Module cần thực thi, ưu tiên tên đầy đủ FQCN | `-m ansible.builtin.file` |
| `-a` / `--args` | Tham số truyền cho module | `-a 'path=/srv/demo state=directory'` |
| `-u` / `--user` | Người dùng để kết nối từ control node | `-u deploy` |
| `-b` / `--become` | Yêu cầu nâng quyền trên máy đích nếu cấu hình cho phép | `-b` |
| `-K` / `--ask-become-pass` | Yêu cầu nhập mật khẩu nâng quyền khi cần | `-K` |
| `--limit` | Thu hẹp tập host đã chọn | `--limit web01` |
| `--check` | Đề nghị module mô phỏng thay đổi nếu có hỗ trợ | `--check` |
| `--diff` | Hiển thị chênh lệch trước/sau với module hỗ trợ | `--diff` |
| `-f` / `--forks` | Giới hạn số tiến trình chạy song song | `-f 2` |

**FQCN** (Fully Qualified Collection Name) như `ansible.builtin.apt` giúp xác định chính xác module của collection nào; cách này đặc biệt hữu ích khi dự án sử dụng nhiều collections.

### 2.1. Inventory mẫu để thực hành

Tạo tệp `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[workers]
worker01 ansible_host=192.0.2.21 ansible_user=deploy
```

Địa chỉ `192.0.2.0/24` trong bài là **địa chỉ dành cho tài liệu**, hãy thay bằng IP/DNS máy thử nghiệm có quyền quản lý. Các máy Linux cần kết nối SSH hoạt động và Python tương thích với những module thông thường; các task cài gói, ghi vào thư mục hệ thống hoặc quản lý dịch vụ thường cần `sudo` hoặc cơ chế nâng quyền phù hợp.

Kiểm tra inventory và kết nối:

```bash
# Xem nhóm và máy có mặt trong inventory.
ansible-inventory -i inventory.ini --graph

# Ping kiểu Ansible: kiểm tra kết nối và khả năng chạy module.
ansible -i inventory.ini web -m ansible.builtin.ping

# Chỉ thử đúng một host, vẫn thuộc nhóm web.
ansible -i inventory.ini web --limit web01 \
  -m ansible.builtin.ping
```

`ansible.builtin.ping` không gửi ICMP như `ping` của hệ điều hành. Với managed node Linux qua SSH, nó xác minh Ansible có thể kết nối và chạy module dựa trên Python. Nếu chưa vượt qua bước này, cần kiểm tra SSH, host key, tài khoản, Python trên máy đích và quyền trước khi chạy các lệnh thay đổi hệ thống.

### 2.2. Phân biệt chọn nhóm, giới hạn và quyền

`web` chọn cả `web01` và `web02`; `all` chọn mọi host trong nguồn inventory hiện tại, có thể bao gồm cả nhóm `workers`. `--limit web01` chỉ **thu hẹp** nhóm đã chọn: nó không thể thêm một host không thuộc `host-pattern` ban đầu.

Dùng `-b` khi module phải thay đổi gói hệ thống, tệp thuộc root hoặc dịch vụ. `-b` không tự cấp quyền quản trị: tài khoản kết nối vẫn phải được cấu hình cho phép nâng quyền. Nếu cần hỏi mật khẩu nâng quyền, thêm `-K`; trong CI/CD nên dùng cơ chế cấp bí mật và danh tính có phạm vi quyền phù hợp.

## 3. Quản lý gói phần mềm bằng ad hoc

Một hệ thống web có thể cần Nginx, curl hoặc công cụ kiểm tra mạng được cài đồng nhất. Module quản lý gói cho phép mô tả trạng thái như `present` hoặc `absent`, thường idempotent trong điều kiện hệ thống ổn định.

### 3.1. Ubuntu/Debian: `ansible.builtin.apt`

Trên hai máy Ubuntu thử nghiệm:

```bash
# Bảo đảm Nginx được cài và làm mới APT cache khi cần.
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present update_cache=true cache_valid_time=3600'

# Chạy lại cùng lệnh để quan sát tính idempotent.
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present update_cache=true cache_valid_time=3600'
```

Giải thích:

- `name=nginx` chọn tên gói trong kho APT của hệ điều hành.
- `state=present` yêu cầu gói tồn tại, không chủ động cập nhật lên bản mới nhất mỗi lần chạy.
- `update_cache=true` đề nghị làm mới dữ liệu APT khi phù hợp; `cache_valid_time=3600` tránh cập nhật liên tục nếu cache còn đủ mới trong khoảng một giờ.
- `-b` dùng cơ chế nâng quyền đã cấu hình để thực hiện thao tác quản lý gói.

Máy chưa có Nginx thường trả về `changed` khi gói được cài; máy đã có gói phù hợp có thể trả về `ok`. Việc làm mới cache hoặc các hành động của package manager cũng có thể ảnh hưởng kết quả; không nên khẳng định mọi lần chạy tiếp theo chắc chắn `ok` trong mọi điều kiện.

**Không dùng `state=latest` một cách tùy tiện trên production.** Giá trị này có thể nâng gói lên phiên bản mới khi repository thay đổi, tạo rủi ro sai khác giữa những lần chạy. Nếu cần khóa phiên bản, hãy quản lý phiên bản gói trong repo phù hợp và kiểm tra khả năng tương thích của môi trường mục tiêu.

### 3.2. RHEL/Fedora: `ansible.builtin.dnf`

Với host thuộc nhóm `rhel_web` trên hệ điều hành hỗ trợ DNF:

```bash
ansible -i inventory.ini rhel_web -b \
  -m ansible.builtin.dnf \
  -a 'name=nginx state=present'
```

Ví dụ giả định inventory thực tế đã có nhóm `rhel_web` và host có DNF hoạt động. Không chạy nguyên lệnh trên inventory mẫu chỉ có `web` và `workers` rồi hiểu kết quả không có host là thành công.

### 3.3. Nhiều bản phân phối: `ansible.builtin.package`

Khi muốn giao cho Ansible chọn package manager phù hợp:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.package \
  -a 'name=nginx state=present'
```

Module `package` là lớp giao diện chung cho nhiều package manager; khả năng hoạt động và tham số bổ sung tùy backend. Việc chọn backend có thể cần thu thập thông tin về package manager trên host. Tên gói không phải lúc nào giống nhau giữa các distro; trong dự án đa nền tảng, nên phân nhánh rõ theo facts hoặc role và kiểm thử từng hệ điều hành.

### 3.4. Xóa gói là thay đổi có tác động lớn

Về mặt cú pháp, một số module gói hỗ trợ `state=absent`:

```bash
# Ví dụ CÚ PHÁP: xóa gói, chỉ thực hiện trên máy thử nghiệm khi có chủ đích.
ansible -i inventory.ini web --limit web01 -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=absent' --check
```

Ở đây `--check` chỉ yêu cầu mô phỏng trên module hỗ trợ. Trước khi xóa gói thật, cần xác định dịch vụ và package phụ thuộc có bị ảnh hưởng hay không; không xem việc xóa gói là thao tác có thể hoàn tác tự động chỉ bằng cách cài lại.

## 4. Quản lý tệp và thư mục

Ansible phân biệt **thuộc tính của đường dẫn** với **nội dung tệp**. Module `file` bảo đảm thư mục, symlink hoặc quyền file ở trạng thái cần thiết; module `copy` đưa nội dung từ control node tới máy đích; `stat` đọc metadata hiện có; `template` kết xuất tệp có biến Jinja2.

### 4.1. Tạo thư mục có quyền rõ ràng với `file`

Giả sử các máy web cần thư mục `/srv/ansible-demo`:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.file \
  -a 'path=/srv/ansible-demo state=directory owner=root group=root mode=0755'
```

- `path` là đường dẫn trên **managed node**.
- `state=directory` bảo đảm thư mục tồn tại, có thể tạo các thư mục cha còn thiếu tùy đường dẫn và quyền.
- `owner`/`group` xác định chủ sở hữu.
- `mode=0755` đặt quyền đọc/thi hành cho nhóm và người khác, chỉ chủ sở hữu có quyền ghi.

Với mode trong playbook YAML, nên đặt trong dấu nháy như `mode: '0755'` để tránh vấn đề kiểu số; ở ad hoc dạng `key=value`, tham số truyền vào dưới dạng văn bản. Việc thay quyền của một đường dẫn có thể ảnh hưởng ứng dụng đang dùng nó, nên cần xem mode hiện tại và phạm vi tác động.

Có thể kiểm tra metadata mà không sửa tệp:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/srv/ansible-demo'
```

Kết quả module `stat` có các trường liên quan đến việc đường dẫn có tồn tại, loại tệp và quyền nếu truy cập được. Module này phù hợp cho khâu chẩn đoán; không tạo hoặc sửa thư mục.

### 4.2. Sao chép tệp từ control node với `copy`

Giả sử trên control node có tệp `files/index.html` với nội dung:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trang thử nghiệm Ansible</title>
</head>
<body>
  <h1>Trang kiểm tra được quản lý bằng Ansible</h1>
</body>
</html>
```

Sao chép lên máy web:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.copy \
  -a 'src=files/index.html dest=/var/www/html/index.html owner=root group=root mode=0644 backup=true'
```

`src` trong ví dụ là **tệp nằm trên control node**; `dest` là **đường dẫn trên managed node**. Khi chạy lệnh từ thư mục dự án, phải bảo đảm `files/index.html` thực sự tồn tại ở nơi Ansible tìm kiếm. `backup=true` yêu cầu Ansible lưu bản sao dự phòng của tệp đích hiện có khi module thực hiện thay đổi phù hợp; không thay thế hệ thống quản lý phiên bản hoặc quy trình rollback.

Module `copy` có thể so sánh nội dung/thuộc tính đích để tránh sao chép lại khi không cần thiết. Nếu đây là máy đang phục vụ website thật, thao tác ghi đè `/var/www/html/index.html` có thể thay đổi trang đang hoạt động. Vì vậy ví dụ chỉ dành cho máy thử nghiệm hoặc máy đã được chuẩn bị dành riêng cho nội dung này.

Kiểm tra trước khi ghi:

```bash
ansible -i inventory.ini web --limit web01 -b \
  -m ansible.builtin.copy \
  -a 'src=files/index.html dest=/var/www/html/index.html owner=root group=root mode=0644 backup=true' \
  --check --diff
```

`--check` mô phỏng thay đổi theo mức hỗ trợ của module; `--diff` có thể hiển thị khác biệt nội dung hoặc thuộc tính. Khi tệp chứa dữ liệu bí mật, diff có thể làm lộ thông tin vào terminal hoặc log CI; cần tránh bật diff cho những tệp đó.

### 4.3. Khi nào dùng `file`, `copy`, `template`, `lineinfile`?

| Module | Thường dùng cho | Lưu ý |
| --- | --- | --- |
| `ansible.builtin.file` | Tạo thư mục, đặt owner/group/mode, symlink, bảo đảm vắng mặt khi có chủ đích | Không viết nội dung file thông thường |
| `ansible.builtin.copy` | Phân phối một tệp hoặc nội dung tương đối cố định | `src` mặc định đến từ control node; đường dẫn đích phải được phép ghi |
| `ansible.builtin.template` | Kết xuất cấu hình theo `group_vars`/`host_vars` bằng Jinja2 | Cần file mẫu và nguồn biến; phù hợp với playbook/role khi phức tạp |
| `ansible.builtin.lineinfile` | Bảo đảm một dòng cụ thể tồn tại hoặc khớp biểu thức | Cần chọn `regexp` ổn định; không lý tưởng cho file cấu hình lớn |
| `ansible.builtin.stat` | Đọc trạng thái và metadata của đường dẫn | Không thay đổi trạng thái |

Ví dụ dùng `lineinfile` trên **tệp demo riêng** để thực hành mà không chạm cấu hình hệ thống quan trọng:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.lineinfile \
  -a 'path=/srv/ansible-demo/settings.conf regexp=^APP_MODE= line=APP_MODE=demo create=true backup=true'
```

Task này bảo đảm có dòng `APP_MODE=demo` trong tệp được chỉ định. `regexp` dùng để nhận diện dòng cần thay thế; nếu file chưa tồn tại, `create=true` cho phép tạo. Việc escape biểu thức có thể bị ảnh hưởng bởi shell đang dùng, nên khi tác vụ phức tạp hoặc có nhiều ký tự đặc biệt, chuyển sang playbook YAML sẽ dễ đọc và an toàn về cú pháp hơn.

Ví dụ dùng `template` khi đã có file Jinja2 và các biến inventory phù hợp:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.template \
  -a 'src=templates/site.conf.j2 dest=/etc/nginx/conf.d/ansible-demo.conf owner=root group=root mode=0644'
```

Nội dung tệp mẫu phải hợp lệ với cấu hình Nginx của máy thử nghiệm. Nếu tệp thay đổi, lệnh ad hoc **không tự kích hoạt handler** như playbook có `notify`; cần xác minh cấu hình và thực hiện reload theo quy trình đã định.

## 5. Quản lý dịch vụ bằng ad hoc

Sau khi cài Nginx và phân phối tệp, đội ngũ thường muốn dịch vụ được bật khi khởi động và đang chạy trên mọi máy web.

### 5.1. Bật và khởi chạy dịch vụ

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=true'
```

- `name=nginx` chọn tên dịch vụ.
- `state=started` yêu cầu dịch vụ đang chạy; nếu đã chạy, module thông thường không chủ động khởi động lại.
- `enabled=true` yêu cầu dịch vụ được bật khởi động cùng hệ thống, khi hệ thống quản lý dịch vụ hỗ trợ.
- `service` là giao diện chung, chọn cơ chế quản lý dịch vụ phù hợp với managed node (chẳng hạn systemd).

Nếu cần dừng dịch vụ để bảo trì theo kế hoạch, có thể đặt `state=stopped`; nếu muốn vô hiệu hóa khởi động cùng hệ thống, đặt `enabled=false`. Đây là các thay đổi ảnh hưởng trực tiếp tới tính sẵn sàng của ứng dụng, cần chọn đúng host và thời điểm.

### 5.2. Restart khác reload như thế nào?

| Trạng thái/yêu cầu | Mục đích | Tác động cần cân nhắc |
| --- | --- | --- |
| `state=started` | Đảm bảo dịch vụ chạy | Không chủ động restart khi dịch vụ đã chạy |
| `state=stopped` | Đảm bảo dịch vụ dừng | Có thể khiến ứng dụng không phục vụ |
| `state=restarted` | Yêu cầu khởi động lại | Có thể gây gián đoạn; thường báo `changed` mỗi lần |
| `state=reloaded` | Yêu cầu dịch vụ nạp lại cấu hình | Cần dịch vụ hỗ trợ reload; không có nghĩa luôn không gián đoạn |
| `enabled=true` | Bật tự khởi động khi boot | Không tương đương khẳng định dịch vụ đang chạy ngay lúc này |

Ví dụ **khi đã xác minh cấu hình Nginx hợp lệ**:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.service \
  -a 'name=nginx state=reloaded'
```

Lệnh reload qua module `service` vẫn cần được dùng có chủ đích. Chạy ad hoc theo hai lệnh riêng (`copy`, sau đó `service`) không tự mang ngữ nghĩa “reload **chỉ khi** cấu hình đổi” như `notify`/handler trong playbook.

### 5.3. Với hệ thống systemd

Khi cần tính năng cụ thể của systemd, dùng `ansible.builtin.systemd_service`:

```bash
# Tương đương đảm bảo service chạy và enabled trên máy dùng systemd.
ansible -i inventory.ini web -b \
  -m ansible.builtin.systemd_service \
  -a 'name=nginx state=started enabled=true'
```

Nếu quản lý tệp unit systemd tùy chỉnh và **đã sửa unit**, có thể cần `daemon_reload=true` để systemd nạp lại định nghĩa unit. Đây không phải lệnh thay thế cho việc reload cấu hình của chính ứng dụng Nginx. Khi không cần đặc tính riêng của systemd, `ansible.builtin.service` thường là giao diện phù hợp hơn cho bài toán tổng quát.

### 5.4. Kiểm tra dịch vụ trước khi tác động

Có thể lấy facts về dịch vụ:

```bash
ansible -i inventory.ini web -b \
  -m ansible.builtin.service_facts
```

`service_facts` trả dữ liệu các dịch vụ mà hệ thống có thể nhận diện. Tên khóa và giá trị có thể khác nhau theo service manager, nên không coi output của một hệ điều hành là khuôn mẫu áp dụng cho mọi máy. Với một phép kiểm tra nhanh bằng `command` như `systemctl is-active nginx`, lệnh có thể trả mã khác 0 khi dịch vụ dừng; đây là trạng thái cần diễn giải, không nhất thiết là lỗi kết nối.

## 6. Kịch bản thực hành: chuẩn bị hai máy web Ubuntu

Giả sử `web01` và `web02` đều là máy Ubuntu thử nghiệm, đã có Python, SSH và quyền `sudo`; control node có `files/index.html`. Mục tiêu: cả hai máy có Nginx, thư mục demo, nội dung HTML và dịch vụ đang chạy.

### 6.1. Xác minh và xem trước phạm vi

```bash
ansible-inventory -i inventory.ini --graph
ansible -i inventory.ini web -m ansible.builtin.ping

# Chỉ xem trước thay đổi trên web01.
ansible -i inventory.ini web --limit web01 -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' --check
```

Kiểm tra nhóm và số máy đích trước khi thay đổi; tránh sử dụng `all` một cách vô thức nếu inventory còn chứa database hoặc các nhóm khác.

### 6.2. Áp dụng từng bước

```bash
# 1. Đảm bảo đã cài gói Nginx.
ansible -i inventory.ini web -b \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present'

# 2. Tạo thư mục demo.
ansible -i inventory.ini web -b \
  -m ansible.builtin.file \
  -a 'path=/srv/ansible-demo state=directory owner=root group=root mode=0755'

# 3. Đưa một trang HTML mẫu lên máy đích.
ansible -i inventory.ini web -b \
  -m ansible.builtin.copy \
  -a 'src=files/index.html dest=/var/www/html/index.html owner=root group=root mode=0644 backup=true'

# 4. Bật và chạy dịch vụ Nginx.
ansible -i inventory.ini web -b \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=true'
```

Trong kịch bản này, tệp HTML thay đổi không đòi hỏi reload Nginx trong cấu hình phục vụ tệp tĩnh thông thường. Nếu bạn thay đổi các file cấu hình Nginx, phải kiểm tra cú pháp và xác định việc reload/restart có cần thiết hay không.

### 6.3. Kiểm chứng và chạy lại

```bash
# Đọc metadata của trang HTML sau khi phân phối.
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/var/www/html/index.html'

# Xác minh các dịch vụ mà hệ điều hành quản lý.
ansible -i inventory.ini web -b \
  -m ansible.builtin.service_facts

# Chạy lại task quản lý thư mục để quan sát trạng thái.
ansible -i inventory.ini web -b \
  -m ansible.builtin.file \
  -a 'path=/srv/ansible-demo state=directory owner=root group=root mode=0755'
```

Nếu thư mục đã tồn tại đúng mode/owner, lệnh cuối thường trả `ok`. Nếu bạn sửa quyền thư mục từ bên ngoài rồi chạy lại, module có thể đưa nó về trạng thái mong muốn và báo `changed`. Đây là một ví dụ thực tế về khắc phục **configuration drift** (lệch cấu hình).

Tuy nhiên, kiểm tra metadata và facts vẫn chưa chứng minh website phục vụ đúng nội dung từ mạng của người dùng. Khi cần, hãy bổ sung bài kiểm tra HTTP phù hợp từ máy có đường mạng tới dịch vụ, cũng như theo dõi log Nginx và firewall.

## 7. Đọc kết quả ad hoc và hiểu idempotence

Ansible thường in kết quả **theo từng host**. Ví dụ minh họa dạng rút gọn:

```text
web01 | SUCCESS => {
    "changed": false
}
web02 | CHANGED => {
    "changed": true
}
```

Đây là ví dụ **minh họa**, không phải output thu được từ các máy thật. Những trạng thái quan trọng:

| Trạng thái | Ý nghĩa thực hành |
| --- | --- |
| `SUCCESS` với `changed: false` | Task thành công và module không báo thay đổi |
| `CHANGED` với `changed: true` | Task thành công và module báo có thay đổi |
| `FAILED` | Module đã thực thi nhưng lỗi, chẳng hạn thiếu quyền, gói không tồn tại hoặc tham số không hợp lệ |
| `UNREACHABLE` | Không thiết lập được kết nối cần thiết tới host, ví dụ SSH sai tài khoản, firewall hoặc DNS |
| `SKIPPED` | Có thể xuất hiện khi module/tác vụ bị bỏ qua, chẳng hạn do check mode hoặc logic module |

**Idempotence** nghĩa là lặp lại thao tác trong cùng điều kiện không tiếp tục gây thay đổi không cần thiết sau khi trạng thái mục tiêu đã đạt. Các module theo trạng thái như `apt`/`file`/`copy`/`service` được thiết kế hỗ trợ mô hình này. Song không thể suy rằng mọi module, mọi tham số hoặc mọi lệnh ad hoc đều idempotent: `state=restarted` sẽ chủ động restart, `command`/`shell` có thể thực thi hành động nhiều lần và dữ liệu đầu vào bên ngoài có thể thay đổi giữa hai lần chạy.

Màu sắc hoặc trạng thái tổng quát trong terminal chỉ là dấu hiệu. Để xác minh hiệu quả thật, phải kiểm tra tệp, gói, dịch vụ và chức năng ứng dụng tương ứng.

## 8. Kiểm soát thay đổi trước khi chạy trên nhiều máy

Ad hoc nhanh, nhưng mỗi lệnh có thể chạm nhiều host. Một quy trình vận hành gọn giúp tránh thao tác sai phạm vi:

1. **Xác định inventory và nhóm**: dùng `ansible-inventory --graph`; xem rõ môi trường `dev`/`staging`/`production`.
2. **Thử đúng một host**: dùng `--limit`, đặc biệt với thay đổi quyền, gói và dịch vụ.
3. **Mô phỏng khi module hỗ trợ**: kết hợp `--check` và `--diff` cho thay đổi file/gói; xem xét khả năng lộ dữ liệu qua diff.
4. **Triển khai theo đợt nhỏ**: giảm `-f` hoặc chọn danh sách host rõ ràng để dễ theo dõi.
5. **Xác minh hậu điều kiện**: kiểm tra trạng thái thực tế của gói, file, service và ứng dụng; ghi lại lệnh, kết quả và phiên bản cấu hình trong quy trình làm việc.

Ví dụ giới hạn số host hoạt động song song:

```bash
ansible -i inventory.ini web -b -f 2 \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=true'
```

`-f 2` hạn chế độ song song; đây **không phải** cơ chế triển khai tuần tự có điều kiện dừng sau mỗi máy. Với yêu cầu dừng khi một host lỗi, thử nghiệm tự động giữa các đợt và phê duyệt từng giai đoạn, hãy chuyển sang playbook với `serial`, chiến lược xử lý lỗi và pipeline phù hợp.

**Giới hạn check mode:** `--check` không bảo đảm mô phỏng mọi module; một số module không thực hiện thao tác hoặc không thể dự đoán thay đổi nếu phụ thuộc vào trạng thái được tạo bởi tác vụ khác. Cần thử trên môi trường đại diện và đọc output thực tế trước khi áp dụng production.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `No hosts matched` | Sai inventory, pattern nhóm hoặc `--limit` loại hết host | `ansible-inventory -i ... --graph`; kiểm tra tên host/nhóm |
| `UNREACHABLE` | SSH key, DNS, firewall, tài khoản hoặc host key | Xác minh kết nối và biến inventory trước khi xét module |
| `sudo: a password is required` | Tài khoản cần mật khẩu become nhưng chưa được cấp | Xem cấu hình `become`, dùng `-K` trong môi trường tương tác được phép |
| `No module named ...` / không chạy module | Sai FQCN, thiếu collection, thiếu Python hoặc dependency | Kiểm tra collection, Python managed node, khả năng chạy `ansible.builtin.ping` |
| `apt`/`dnf` thất bại | Distro sai, kho gói hoặc mạng không sẵn sàng, thiếu quyền | Xác nhận OS, package manager, repository và lỗi chi tiết |
| `copy` báo không tìm thấy `src` | File không có ở control node hoặc đường dẫn làm việc sai | Kiểm tra `files/index.html` trên control node |
| `Permission denied` khi sửa tệp hệ thống | Chưa `-b` hoặc tài khoản thiếu quyền thực tế | Kiểm tra user kết nối và quyền nâng cao |
| Thư mục/tệp có quyền không như dự kiến | Mode chưa khai báo rõ, owner/group không đúng | Dùng `file`/`stat`, khai báo mode/owner/group chính xác |
| `service` không tìm thấy Nginx | Gói chưa cài, service name sai hoặc init system khác | Kiểm tra cài đặt và service manager của host |
| `reloaded` thất bại | Dịch vụ không hỗ trợ reload hoặc cấu hình sai | Kiểm tra tính hợp lệ cấu hình và cách ứng dụng hỗ trợ reload |
| Chạy lại vẫn báo `changed` | Task có bản chất tạo thay đổi, dữ liệu đầu vào thay đổi hoặc config bị drift | Kiểm tra module/state, source file, repo và biến môi trường |
| `--check` không phát hiện lỗi runtime | Check mode không thực hiện mọi bước thật | Kiểm thử trên host thử nghiệm và xác minh sau lần chạy thực |

Đặc biệt khi nhận `FAILED` và `UNREACHABLE` trên nhiều host, không nên mặc định chạy lại trên toàn bộ nhóm rồi bỏ qua lỗi. Cần xác định máy nào đã thay đổi thành công, máy nào chưa thay đổi và máy nào không thể kết nối; sau đó áp dụng lại có kiểm soát theo trạng thái thực tế.

## 10. Khi nào chuyển sang playbook và role?

Một lệnh ad hoc phù hợp với một thao tác rõ ràng, nhưng kịch bản “cài gói → tạo thư mục → sao chép cấu hình → kiểm tra → reload chỉ khi nội dung đổi” đã là một quy trình nhiều bước. Đưa logic vào playbook giúp mô tả thứ tự, người review, điều kiện, handlers và biến môi trường.

Chẳng hạn, bốn lệnh riêng ở phần thực hành có thể được chuyển thành playbook tối giản:

```yaml
---
- name: Cấu hình máy web Ubuntu
  hosts: web
  become: true

  tasks:
    - name: Đảm bảo Nginx đã được cài
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Tạo thư mục demo
      ansible.builtin.file:
        path: /srv/ansible-demo
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Phân phối trang HTML từ control node
      ansible.builtin.copy:
        src: files/index.html
        dest: /var/www/html/index.html
        owner: root
        group: root
        mode: "0644"

    - name: Đảm bảo dịch vụ Nginx đang chạy và bật khi khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Tệp `files/index.html` phải được đặt tại nơi playbook có thể tìm thấy, chẳng hạn thư mục `files/` bên cạnh playbook. Khi dự án có nhiều môi trường, tham số hóa thành `group_vars`/`host_vars` và template Jinja2; gom trách nhiệm cài đặt/config Nginx vào **role**, dùng collection khi cần module hoặc plugin của nhà cung cấp khác, bảo vệ bí mật bằng Vault hoặc secret manager.

Ad hoc và playbook cùng dùng module của Ansible. Khác biệt cốt lõi là **cách mô tả và lưu giữ quy trình vận hành**: ad hoc thích hợp cho việc ngắn có kiểm soát; playbook là nguồn định nghĩa có thể review, tái sử dụng và tự động chạy trong CI/CD.

## 11. Bài tập tự kiểm tra

**Bài 1 — Chọn đúng module.** Bạn cần: (a) cài gói Nginx trên Ubuntu; (b) tạo thư mục `/srv/reports`; (c) chép file từ control node lên máy; (d) bật và khởi chạy Nginx. Với mỗi bước hãy nêu module, tham số trạng thái và khi nào cần `-b`.

**Bài 2 — Tránh chọn sai host.** Inventory có nhóm `web` (10 máy) và `database` (3 máy). Bạn chỉ muốn thử cài Nginx trên `web03`. Hãy viết lệnh sử dụng `-i`, pattern `web` và `--limit`; giải thích vì sao không nên dùng `all`.

**Bài 3 — Phân tích kết quả.** `web01` báo `ok`, `web02` báo `changed`, `web03` báo `UNREACHABLE` khi chạy `ansible.builtin.file`. Ý nghĩa từng trạng thái là gì? Bạn cần xác minh gì trước khi chạy lại?

**Bài 4 — Kiểm tra trước thay đổi.** Hãy viết lệnh `ansible.builtin.copy` cùng `--check --diff` để xem trước việc chép `files/index.html` lên `web01`; nêu một trường hợp không nên bật `--diff`.

**Bài 5 — Khi nào dùng playbook.** Bạn cần quản lý file cấu hình Nginx khác theo `dev` và `production`, chỉ reload Nginx khi file thay đổi và lưu bằng chứng triển khai. Giải thích vì sao chuỗi lệnh ad hoc khó bảo trì hơn playbook kết hợp vars/template/handler.

**Gợi ý đối chiếu:** (1) tương ứng `apt`, `file`, `copy`, `service`; quyền nâng cao thường cần khi cài gói, ghi file hệ thống hoặc quản lý service. (2) dùng `web --limit web03` để chỉ chọn máy trong nhóm. (3) `ok` không báo thay đổi, `changed` có thay đổi, `UNREACHABLE` không kết nối được; cần kiểm tra SSH/inventory và trạng thái thực tế. (4) `--diff` có thể tiết lộ dữ liệu nhạy cảm trong file. (5) playbook cung cấp thứ tự, biến môi trường, khả năng dùng handler và lịch sử thay đổi dễ review hơn.

## Tổng kết

Lệnh ad hoc giúp Ansible thực hiện nhanh một thao tác quản lý cấu hình trên một hoặc nhiều máy được chọn từ inventory. Với **gói phần mềm**, ưu tiên module quản lý gói theo trạng thái; với **tệp**, dùng `file` cho thuộc tính đường dẫn và `copy`/`template` cho nội dung; với **dịch vụ**, dùng `service` hoặc `systemd_service` theo hệ thống đích. Cần kiểm tra host, quyền nâng cao, mô phỏng thay đổi khi được hỗ trợ và xác minh trạng thái thực tế sau khi chạy. Khi công việc phát triển thành quy trình nhiều bước, hãy chuyển những thao tác đã thử nghiệm sang playbook và role để vận hành nhất quán, kiểm soát được thay đổi và dễ tái sử dụng trong DevOps.
