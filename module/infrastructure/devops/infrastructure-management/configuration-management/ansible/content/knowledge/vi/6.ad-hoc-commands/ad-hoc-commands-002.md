# Truyền tham số module và đọc kết quả theo từng host

Trong Ansible, một **lệnh ad hoc** cho phép chọn một hoặc nhiều máy từ inventory và gọi trực tiếp một module mà chưa cần tạo playbook. Đây là cách nhanh để kiểm tra kết nối, đọc thông tin hệ thống, xác minh cấu hình hoặc thực hiện một thay đổi nhỏ có kiểm soát. Hai kỹ năng quyết định bạn có sử dụng được công cụ này hay không là **truyền đúng tham số cho module** và **đọc đúng kết quả của từng host**.

Bài học thuộc chương **Lệnh ad hoc** của module tự động hóa cấu hình hạ tầng bằng Ansible. Kiến thức về inventory, SSH, module và kết quả thực thi ở đây sẽ được dùng lại khi viết playbook, áp dụng roles, quản lý bí mật bằng Vault, chạy thử thay đổi và vận hành nhiều máy nhất quán.

**Sau bài học, bạn có thể:** phân tích cú pháp `ansible`, chọn đúng module và kiểu đối số; đọc các trạng thái `SUCCESS`, `CHANGED`, `FAILED`, `UNREACHABLE`; biết cách giới hạn phạm vi chạy, chẩn đoán lỗi và quyết định khi nào nên chuyển công việc thành playbook.

## 1. Lệnh ad hoc hoạt động như thế nào?

Lệnh `ansible` dạng ad hoc có dạng:

```bash
ansible -i <inventory> <host-pattern> -m <module> -a '<module-arguments>' [options]
```

Ví dụ:

```bash
ansible -i inventory.ini web -m ansible.builtin.command -a 'uname -s'
```

Hãy đọc lệnh từ trái sang phải:

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| `ansible` | Công cụ thực thi tác vụ ad hoc trên các host được chọn | `ansible` |
| `-i`, `--inventory` | Chỉ định nguồn inventory | `-i inventory.ini` |
| `<host-pattern>` | Chọn host hoặc group **theo inventory**, không phải đối chiếu với `ansible_host` | `web`, `web01`, `all` |
| `-m`, `--module-name` | Module thực thi; nên dùng tên đầy đủ FQCN | `-m ansible.builtin.command` |
| `-a`, `--args` | Chuỗi đối số được truyền cho **module** | `-a 'uname -s'` |
| Các option khác | Giới hạn host, SSH user, nâng quyền, check mode, mức độ chi tiết | `--limit web01`, `--check`, `-v` |

Trong ví dụ, Ansible lấy các host thuộc nhóm `web` từ inventory, kết nối bằng plugin và thông tin xác thực đã cấu hình, rồi thực thi `ansible.builtin.command` với đối số `uname -s`.

Với module không cần tham số, có thể bỏ hẳn `-a`:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

`ansible.builtin.ping` xác minh Ansible có thể kết nối và chạy module trên host Linux (thường cần Python tương thích trên máy đích). **Nó không gửi gói ICMP như chương trình `ping` của hệ điều hành.**

### 1.1. So sánh ad hoc với playbook

| Lệnh ad hoc | Playbook |
| --- | --- |
| Một lời gọi module trên tập host đã chọn, thích hợp kiểm tra nhanh | Có cấu trúc nhiều play và task, phù hợp quy trình cấu hình có thể lặp |
| Đối số chủ yếu được đưa từ dòng lệnh | Đối số được mô tả trong YAML, dễ đọc và review |
| Dễ bị quên trong lịch sử thao tác nếu không ghi chép | Có thể lưu vào Git, review và tái sử dụng trong CI |
| Phù hợp tác vụ kiểm tra, xử lý vận hành ngắn | Phù hợp cấu hình nhiều bước, handlers, roles, điều kiện và triển khai dài hạn |

Ad hoc **vẫn gọi module Ansible** nên nhiều module vẫn hỗ trợ tính idempotent. Tuy nhiên, một chuỗi lệnh thủ công dài khó kiểm soát và đánh giá hơn playbook được lưu trong dự án.

## 2. Chuẩn bị inventory và môi trường lab

Trong các ví dụ, giả sử `inventory.ini` chứa:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[database]
db01 ansible_host=192.0.2.21 ansible_user=deploy
```

Đây là **địa chỉ dành cho tài liệu**, không phải máy thật có thể kết nối trực tiếp. Khi thực hành, thay bằng địa chỉ hoặc DNS của VM lab do bạn quản lý. Các lệnh được trình bày theo cú pháp shell Bash trên Linux, macOS hoặc WSL; cách đặt dấu nháy trong PowerShell có thể khác.

Các điều kiện trước khi chạy:

1. Control node đã có phiên bản Ansible phù hợp và đọc được `inventory.ini`.
2. Tài khoản `deploy` được phép đăng nhập vào những máy bạn quản lý bằng SSH hoặc cơ chế xác thực được cấu hình.
3. Các máy Linux đích có Python tương thích với các module thông thường.
4. Nếu tác vụ cần quyền quản trị, tài khoản phải được cấp quyền sudo/become phù hợp.

Kiểm tra inventory **trước khi kết nối**:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web01
```

`--graph` cho biết Ansible nạp được nhóm và host nào. `--host web01` hiển thị những biến inventory đã nạp cho host, bao gồm `ansible_host` nếu được khai báo; nó **không chứng minh SSH đang hoạt động**.

Để hạn chế rủi ro khi mới học, trước tiên chỉ dùng module đọc thông tin trên nhóm `web`, sau đó thực hành thay đổi nhỏ với một VM riêng.

## 3. Ba cách truyền tham số module

Tùy module, chuỗi sau `-a` có thể là **đối số tự do** (*free-form*), các cặp **`key=value`**, hoặc đối tượng **JSON**. Đọc tài liệu của module để biết kiểu tham số được hỗ trợ và tham số nào bắt buộc.

### 3.1. Đối số tự do (free-form)

Các module `ansible.builtin.command`, `ansible.builtin.shell` và `ansible.builtin.raw` hỗ trợ cách truyền dạng lệnh trực tiếp:

```bash
ansible -i inventory.ini web -m ansible.builtin.command -a 'uname -s'
ansible -i inventory.ini web -m ansible.builtin.command -a 'id -un'
```

Ở đây `uname -s` và `id -un` là chuỗi lệnh mà module `command` sẽ chạy. Kết quả lần lượt cho biết loại hệ điều hành và tài khoản thực thi ở máy đích.

**`command` không chạy thông qua shell theo mặc định.** Những cú pháp shell như `|`, `>`, `&&`, glob `*.log` sẽ không hoạt động giống như khi bạn nhập vào Bash. Khi thật sự cần khả năng của shell, dùng `ansible.builtin.shell` một cách có kiểm soát:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.shell \
  -a 'printf "host=%s\n" "$(hostname)"'
```

Chỉ dùng `shell` khi tác vụ cần xử lý shell; tránh ghép dữ liệu không tin cậy trực tiếp vào chuỗi lệnh. Với kiểm tra đơn giản như `hostname` hoặc `uname`, `command` là lựa chọn phù hợp hơn.

### 3.2. Các cặp `key=value`

Nhiều module có các tham số đặt tên rõ ràng, chẳng hạn `path`, `state`, `mode`. Ví dụ chỉ đọc thông tin về một file:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

Module `stat` dùng `path` để biết cần kiểm tra file nào và trả về một đối tượng mô tả trạng thái file. Nó không cần thay đổi file.

Ví dụ tác vụ thay đổi cấu hình:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

Ở đây:

- `path=/tmp/ansible-demo`: đường dẫn trên **host đích**, không phải đường dẫn control node.
- `state=directory`: yêu cầu thư mục tồn tại.
- `mode=0750`: quyền Unix mong muốn. Với giá trị quyền tệp, giữ dạng chuỗi có số 0 đầu để tránh nhầm kiểu.
- `--check --diff`: yêu cầu kiểm tra trước khi áp dụng; với `ansible.builtin.file`, chế độ check được hỗ trợ.

Vì đây là chế độ `--check`, tác vụ sẽ chỉ dự báo khả năng thay đổi theo khả năng hỗ trợ của module. Bỏ `--check` mới áp dụng thật. Nên giới hạn vào VM thử nghiệm và kiểm tra kết quả trước.

### 3.3. Đối tượng JSON: rõ kiểu và hỗ trợ giá trị có khoảng trắng

Với module có nhiều tham số, JSON giúp biểu diễn tên tham số, chuỗi, số, boolean và đường dẫn có khoảng trắng rõ ràng hơn:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a '{"path": "/tmp/ansible lab", "state": "directory", "mode": "0750"}' \
  --check --diff
```

JSON ở đây là **một chuỗi** được shell truyền vào `-a`; Ansible phân tích nó thành tham số cho module. Khi dùng Bash, cặp nháy đơn bao quanh JSON giúp giữ nguyên dấu nháy kép bên trong. Trong ví dụ, `"0750"` được cố ý biểu diễn là **string**, còn đường dẫn có khoảng trắng được giữ thành một giá trị.

Một ví dụ JSON chỉ đọc để kiểm tra file:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a '{"path": "/etc/os-release", "get_checksum": false}'
```

`false` là kiểu boolean JSON thật. Đối số `get_checksum` yêu cầu không tính checksum của file khi thu thập `stat`.

**Đừng nhầm nơi đặt tham số:** `-a` truyền đối số cho module, còn `-e`/`--extra-vars` truyền biến Ansible có độ ưu tiên cao vào ngữ cảnh thực thi. Ví dụ `-e 'environment_name=dev'` không thay thế `-a 'path=/etc/os-release'` của module `stat`.

### 3.4. Quy tắc quote và các lỗi thường gặp

| Cách nhập | Điều xảy ra | Cách làm tốt hơn |
| --- | --- | --- |
| `-a path=/etc/os-release` | Shell thường tách thành một đối số; với một từ có thể vẫn chạy, nhưng dễ lỗi khi thêm nhiều cặp | Dùng `-a 'path=/etc/os-release'` |
| `-a path=/tmp/app config state=directory` | Các khoảng trắng chia thành nhiều đối số shell, phá vỡ lời gọi | Quote toàn bộ sau `-a`, tốt nhất JSON cho đường dẫn có khoảng trắng |
| `-a 'path=/tmp/app state=directory'` | Hai cặp `key=value` nằm trong một chuỗi, đúng với nhiều module | Phù hợp cho giá trị đơn giản |
| `-a '{"path": "/tmp/app", "state": "directory"}'` | Một đối tượng JSON làm tham số module | Dễ kiểm soát giá trị phức tạp |
| `-m ansible.builtin.ping -a 'path=/tmp'` | Truyền tham số không có ý nghĩa với `ping` | Xem tham số thực tế của module; bỏ `-a` khi không cần |

Với lệnh ad hoc, **có hai tầng phân tích**: shell trên control node xử lý dấu nháy trước, sau đó Ansible/module xử lý chuỗi tham số nhận được. Vì vậy, lỗi quote đôi khi xuất hiện như lỗi thiếu tham số, lỗi JSON hoặc lệnh chạy sai trên host đích.

Không đặt mật khẩu hoặc API token trực tiếp trên command line: đối số có thể xuất hiện trong shell history, process list hoặc log. Dùng Vault, secret manager và các playbook có biện pháp che log khi tác vụ xử lý bí mật.

## 4. Đọc kết quả: quan sát từng host, không chỉ dòng cuối

Khi chọn một group như `web`, Ansible chạy module trên nhiều host (có thể song song), vì vậy **mỗi host có kết quả riêng**. Đừng suy ra toàn bộ group thành công chỉ vì một host đã in `SUCCESS`.

Ví dụ kết quả **minh họa** khi gọi `ansible.builtin.ping`:

```text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
web02 | UNREACHABLE! => {
    "unreachable": true,
    "msg": "Failed to connect to the host via ssh: ..."
}
```

Đầu ra chính xác có thể khác tùy phiên bản Ansible và callback xuất kết quả. Điều cần đọc là **tên host** ở đầu khối kết quả, **trạng thái** của host đó và **các trường dữ liệu** mà module trả về.

| Trạng thái thường thấy | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `SUCCESS` hoặc thành công với `changed: false` | Module chạy thành công; không báo thay đổi | Xem dữ liệu chi tiết, ví dụ `ping: pong`, `stat.exists` |
| `CHANGED` hoặc `changed: true` | Module báo có thay đổi hoặc có lệnh được thực thi | Xác minh thay đổi thực tế; không suy ra chỉ từ nhãn |
| `FAILED`, `FAILED!` hoặc `failed: true` | Tác vụ lỗi trên host, có thể do tham số, quyền, chương trình hoặc dữ liệu | Đọc `msg`, `rc`, `stderr` và thử lại trên một host |
| `UNREACHABLE`, `UNREACHABLE!` hoặc `unreachable: true` | Ansible không thiết lập được kết nối/không tới được host ở giai đoạn phù hợp | Kiểm tra endpoint, mạng, SSH, user, key, host key |
| `SKIPPED` hoặc `skipped: true` (khi xuất hiện) | Task không được thực thi, ví dụ module không hỗ trợ thao tác ở chế độ check | Xem lý do `skip_reason` hoặc `msg` |

Một host **`FAILED`** thường khác **`UNREACHABLE`**: trường hợp đầu Ansible đã đi đến giai đoạn thực thi tác vụ nhưng thất bại; trường hợp sau cần ưu tiên xác minh kết nối. Tuy nhiên lỗi quyền hoặc Python cũng có thể gây ra các trạng thái liên quan tùy bước thất bại, nên luôn đọc thông báo chi tiết.

### 4.1. Những trường cần biết khi đọc kết quả

Không phải module nào cũng trả về cùng bộ trường. Các trường phổ biến:

| Trường | Ý nghĩa |
| --- | --- |
| `changed` | Boolean do module công bố, cho biết module tin rằng trạng thái đã thay đổi |
| `failed` | Boolean cho biết tác vụ thất bại, nếu được đưa vào kết quả |
| `unreachable` | Không thiết lập được kết nối, nếu được đưa vào kết quả |
| `msg` | Thông báo từ module hoặc hệ thống kết nối, thường là điểm bắt đầu khi chẩn đoán |
| `rc` | Mã thoát của lệnh; phổ biến ở `command` và `shell` |
| `stdout` | Nội dung chương trình in ra đầu ra chuẩn |
| `stderr` | Nội dung chương trình in ra luồng lỗi chuẩn |
| `stdout_lines` | Nội dung `stdout` tách thành danh sách dòng, nếu module trả về |
| `stat` | Đối tượng thông tin file từ `ansible.builtin.stat` |
| `ping` | Giá trị `pong` khi module `ansible.builtin.ping` thành công |

Với module `command` hoặc `shell`, `rc=0` thường cho biết chương trình kết thúc thành công theo quy ước mã thoát Unix; `rc` khác 0 thường khiến module báo lỗi. Một chương trình có thể vẫn ghi lên `stderr` và trả `rc=0`, nên cần đọc **cả mã thoát lẫn nội dung** theo ngữ cảnh.

### 4.2. `changed: true` không luôn có nghĩa cấu hình đổi

Lệnh đọc thông tin sau thực tế không sửa cấu hình:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'uname -s'
```

Tuy vậy, `ansible.builtin.command` thường báo `changed: true` mỗi khi lệnh được thực thi thành công, vì module không tự biết một lệnh tùy ý có thay đổi trạng thái hay không.

Trái lại, các module quản lý trạng thái như `ansible.builtin.file`, `ansible.builtin.package` hoặc `ansible.builtin.service` có cơ chế so sánh trạng thái mong muốn với trạng thái thực tế. Nếu tài nguyên đã đúng, chạy lại thường trả `changed: false`.

**Bài học thực tế:** Với kiểm tra chỉ đọc, ưu tiên module chuyên biệt như `stat` khi phù hợp; nếu dùng `command`, hãy diễn giải `changed` theo đặc tính module, không coi đó là bằng chứng file hoặc dịch vụ thực sự đổi.

### 4.3. Đọc từng host khi kết quả có nhiều dòng

Ví dụ minh họa cho hai host từ module `command`:

```text
web01 | CHANGED | rc=0 >>
Linux

web02 | FAILED | rc=1 >>
some command-specific error
```

Lần lượt hãy xác định:

1. Khối `web01` ghi nhận `rc=0`, chương trình in `Linux`; đó là kết quả của **web01**.
2. Khối `web02` ghi nhận `rc=1`; nhiệm vụ với **web02** thất bại dù web01 thành công.
3. Vì các host có thể chạy song song, thứ tự khối đầu ra **không nhất thiết** là thứ tự trong inventory.
4. Không có cơ sở kết luận host `db01` đã được kiểm tra, vì host pattern hiện tại là `web`.

Lệnh ad hoc thường hiển thị kết quả **theo từng host** và không có phần `PLAY RECAP` đầy đủ như đầu ra của một playbook. Muốn đánh giá cả group, cần rà toàn bộ host đã chọn và kết quả của từng host.

## 5. Thực hành theo ba loại module

### 5.1. Kiểm tra kết nối: `ansible.builtin.ping`

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

Kết quả mong muốn: với từng host đã kết nối thành công, có `ping: pong` và thường `changed: false`. Nếu host `web02` không tới được thì host `web01` vẫn có thể thành công; hãy xem từng dòng riêng.

Lệnh này không chứng minh tài khoản có quyền sudo hoặc ứng dụng đang hoạt động bình thường; nó chỉ là kiểm tra cơ bản về đường thực thi module.

### 5.2. Đọc dữ liệu: `ansible.builtin.command` và `ansible.builtin.stat`

Đọc tên hệ điều hành:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'uname -s'
```

Đọc trạng thái file:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

Với `stat`, quan sát các trường ví dụ `stat.exists`, `stat.isreg`, `stat.mode`, `stat.size` nếu có. Kết quả có thể khá dài vì module thu thập nhiều thuộc tính; chỉ trích các trường cần thiết khi ghi báo cáo.

**Chú ý:** `stat` xem tệp trên từng **máy đích**, không phải file trên control node. Nếu file không tồn tại, một kết quả thành công với `stat.exists: false` thường có nghĩa **module đã chạy đúng**, nhưng điều kiện nghiệp vụ "file phải tồn tại" chưa được đáp ứng. `SUCCESS` không đồng nghĩa dữ liệu kiểm tra luôn đạt yêu cầu của bạn.

### 5.3. Khai báo trạng thái: `ansible.builtin.file`

Tạo thư mục lab `/tmp/ansible-demo` trên đúng một host:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

Sau khi xem dự báo và xác minh đây là host bạn có quyền thao tác, thực thi thật:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750'
```

Nếu thư mục chưa tồn tại, module sẽ thường báo `changed: true`. Chạy lại cùng lệnh sau khi thư mục đã có đúng trạng thái thì thường báo `changed: false`.

Với `state=directory`, đối số `mode` xác định quyền mong muốn; đây là thay đổi hệ thống thật khi không có `--check`. Chỉ thực hành trên host lab và đường dẫn được phép sử dụng.

## 6. Giới hạn host, lựa chọn quyền và mức độ song song

### 6.1. Chọn group và thu hẹp bằng `--limit`

Lệnh sau chỉ chọn hai host trong group `web`:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

Có thể thu hẹp về một host inventory:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.ping \
  --limit web01
```

`--limit` (viết tắt `-l`) áp dụng bộ lọc bổ sung trên tập host được chọn. Vì thế dùng `--limit web01` có ích khi kiểm tra lỗi hoặc thử một thay đổi trước khi mở rộng sang cả nhóm.

Hãy nhớ `web01` là **tên host trong inventory**. Nếu inventory định nghĩa `web01 ansible_host=192.0.2.11`, pattern `web01` là tên để chọn host; IP dùng cho kết nối.

### 6.2. SSH user, khóa và nâng quyền

Nếu cần chỉ định rõ phương thức kết nối:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.ping \
  -u deploy \
  --private-key ~/.ssh/id_ed25519_ansible
```

Khi một module **thực sự cần quyền quản trị**, có thể dùng `--become` (hoặc `-b`):

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.stat \
  -a 'path=/etc/shadow' \
  --become
```

Ví dụ cuối chỉ minh họa quyền truy cập tới file được bảo vệ; không cần thực thi trên hệ thống thật để hoàn thành bài lab. `--become` không tự cấp sudo: tài khoản phải được cho phép nâng quyền. Nếu chính sách yêu cầu mật khẩu sudo, công cụ hỗ trợ `--ask-become-pass` (`-K`). Không đặt mật khẩu trực tiếp vào `-a` hay `-e`.

### 6.3. Điều chỉnh số tiến trình song song

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.ping \
  --forks 2
```

`--forks` (`-f`) điều chỉnh số tác vụ host có thể được Ansible xử lý song song. Tăng số forks có thể rút ngắn thời gian khi số lượng host lớn nhưng cũng tăng tải kết nối và hệ thống. Với thao tác thay đổi trạng thái, nên bắt đầu trên ít host và tăng dần theo chính sách triển khai.

### 6.4. Hiển thị một dòng và bật log chi tiết

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'uname -s' \
  --one-line
```

`--one-line` (`-o`) giúp thu gọn một số dạng kết quả. Nó phù hợp xem nhanh nhưng có thể làm khó đọc dữ liệu nhiều dòng; khi xử lý lỗi, thường nên dùng output bình thường.

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.ping \
  -vvv
```

Các mức `-v`, `-vv`, `-vvv` giúp thấy thêm chi tiết, nhất là khi kiểm tra đường kết nối SSH, plugin và tham số thực thi. Tránh chia sẻ nguyên vẹn log debug khi chứa dữ liệu nội bộ hoặc bí mật.

## 7. Kiểm tra thay đổi trước khi áp dụng

Một quy trình hợp lý với module có thể thay đổi hệ thống:

```text
Xác định inventory và group/host mục tiêu
                |
                v
Kiểm tra thông số module và quyền cần thiết
                |
                v
Chạy thử trên một host với --check --diff (nếu hỗ trợ)
                |
                v
Đọc kết quả theo host, xác nhận hành vi dự kiến
                |
                v
Thực thi thật trên host thử nghiệm
                |
                v
Kiểm tra lại trạng thái; chỉ sau đó mới mở rộng phạm vi
```

Hai option quan trọng:

- `--check` yêu cầu Ansible dự đoán thay đổi khi module hỗ trợ **check mode**, không áp dụng trạng thái thật theo cơ chế của những module hỗ trợ chế độ này.
- `--diff` yêu cầu hiển thị khác biệt khi module hỗ trợ **diff mode**; nhiều module không trả về một bản diff chi tiết.

Ví dụ:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

**Giới hạn:** `--check` không bảo đảm mọi loại tác vụ đều được mô phỏng hoàn chỉnh. Ví dụ, `ansible.builtin.command` không thực thi câu lệnh tùy ý trong check mode nếu không có điều kiện phù hợp như `creates`/`removes`; tác vụ có thể bị bỏ qua. Vì vậy, kết quả `SKIPPED` trong check mode không chứng minh một lệnh sẽ thành công khi chạy thật.

Chế độ `--diff` cũng có thể làm lộ nội dung file khi thay đổi cấu hình. Không dùng diff để công bố secret; với công việc cần bảo vệ đầu ra, nên chuyển sang playbook có kiểm soát log và quản lý bí mật bằng Vault hoặc secret manager.

## 8. Quy trình chẩn đoán khi một số host thành công, số khác thất bại

Trong nhóm nhiều máy, xử lý theo thứ tự từ **inventory** tới **kết nối**, sau đó mới đến **module**.

| Hiện tượng | Nguyên nhân có thể | Kiểm tra hoặc cách xử lý |
| --- | --- | --- |
| `Could not match supplied host pattern` hoặc không thấy host | Pattern không khớp tên/group inventory | `ansible-inventory --graph`, kiểm tra `-i`, tên host/group |
| `UNREACHABLE!`, `Connection timed out` | IP/DNS, route, firewall, VPN hoặc port không phù hợp | Xem `ansible_host`, `ansible_port`; thử SSH từ control node |
| `Permission denied (publickey)` | Sai SSH user, private key, public key hoặc quyền file `.ssh` | Kiểm tra user/key của đúng host và `ssh -v` |
| `Host key verification failed` | Host key máy đích chưa được xác minh hoặc thay đổi | Đối chiếu fingerprint với nguồn tin cậy; xử lý theo chính sách SSH |
| Lỗi thiếu Python khi gọi `ping`/`stat` | Python trên Linux đích không có hoặc interpreter không phù hợp | SSH vào máy đích, kiểm tra Python; cấu hình interpreter khi cần |
| `FAILED!` kèm lỗi tham số | Module thiếu `path`, sai tên tham số hoặc sai định dạng `-a` | So sánh với tài liệu module; kiểm tra quote/JSON |
| `FAILED!` với `rc != 0` | Chương trình được chạy trả mã lỗi | Xem `stdout`, `stderr`, quyền và điều kiện của host đó |
| `Missing sudo password` | Cần nâng quyền nhưng chưa có mật khẩu/chính sách phù hợp | Kiểm tra sudo, `--become`, `-K` theo quyền được cấp |
| `SUCCESS` nhưng `stat.exists: false` | File được kiểm tra không tồn tại | Phân biệt module chạy thành công với điều kiện nghiệp vụ chưa đạt |
| `CHANGED` sau lệnh `uname` | Module `command` đánh dấu đã thực thi lệnh | Đọc semantics của module; không tự suy ra hệ thống đã bị sửa |
| Đầu ra mỗi host không đồng nhất | Host khác nhau về hệ điều hành, quyền, package hoặc biến inventory | Dùng `--limit` để kiểm tra từng host, so sánh biến và điều kiện |

Một cách kiểm tra lỗi cụ thể của host `web02`:

```bash
ansible-inventory -i inventory.ini --host web02
ansible -i inventory.ini web02 -m ansible.builtin.ping -vv
ansible -i inventory.ini web02 -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

Nếu ping báo `UNREACHABLE`, hãy sửa kết nối trước khi cố điều chỉnh tham số module `stat`. Nếu ping thành công nhưng `stat` lỗi, hãy tập trung vào đối số, quyền file hoặc phiên bản module.

Khi ghi báo cáo kết quả, nên nêu **lệnh đã chạy, inventory/môi trường, tập host được chọn, từng host thành công/thất bại, thay đổi dự kiến và bước kiểm tra lại**. Điều này hữu ích hơn chỉ sao chép một dòng `SUCCESS` vào báo cáo.

## 9. Bài thực hành tổng hợp: hai host web

Mục tiêu của bài lab là chứng minh bạn có thể truyền tham số và đọc được tình trạng riêng của từng host mà không gây thay đổi ngoài ý muốn.

### Bước 1 — Xác nhận phạm vi inventory

```bash
ansible-inventory -i inventory.ini --graph
```

Kiểm tra nhóm `web` có đúng `web01` và `web02`. Nếu không đúng, sửa file inventory lab trước khi tiếp tục.

### Bước 2 — Kiểm tra kết nối hai host

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

Đọc từng khối kết quả. Ghi lại cho mỗi host: tên inventory, `SUCCESS` hay `UNREACHABLE`, `ping: pong` (nếu có) và thông báo lỗi (nếu có). Không tiếp tục thay đổi trạng thái trên host chưa kết nối được.

### Bước 3 — Truyền tham số dạng `key=value`

```bash
ansible -i inventory.ini web -m ansible.builtin.stat \
  -a 'path=/etc/os-release'
```

Với từng host, tìm `stat.exists` và `stat.mode` nếu được trả về. Trả lời: “Module thực thi thành công trên host nào? File có thực sự tồn tại trên host đó không?” Đây là hai câu hỏi khác nhau.

### Bước 4 — Truyền tham số dạng JSON

```bash
ansible -i inventory.ini web01 -m ansible.builtin.stat \
  -a '{"path": "/etc/os-release", "get_checksum": false}'
```

So sánh với bước 3: đường dẫn vẫn là `/etc/os-release`, nhưng bạn truyền thêm boolean bằng JSON. Vì đã giới hạn `web01`, không nên có kết quả của `web02`.

### Bước 5 — Dự báo và áp dụng trạng thái trên một host lab

```bash
ansible -i inventory.ini web01 -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750' \
  --check --diff
```

Đọc trạng thái và xác minh thay đổi phù hợp. Sau đó, nếu VM lab được phép sửa đổi, áp dụng:

```bash
ansible -i inventory.ini web01 -m ansible.builtin.file \
  -a 'path=/tmp/ansible-demo state=directory mode=0750'
```

Chạy lại cùng lệnh và so sánh `changed`. Nếu trạng thái đã đạt, module có tính idempotent thường trả `changed: false`.

### Bước 6 — Kiểm chứng độc lập

```bash
ansible -i inventory.ini web01 -m ansible.builtin.stat \
  -a 'path=/tmp/ansible-demo'
```

Kết quả `stat.exists: true` và `stat.isdir: true` (nếu các trường xuất hiện) là bằng chứng thư mục hiện tồn tại. Không cần truy cập `web02` trong bước tạo thư mục.

**Đầu ra mong đợi:** nhật ký tự ghi có từng dòng cho `web01` và `web02`, phân biệt kiểm tra kết nối, kiểm tra file và thay đổi trạng thái. Bài lab chỉ dùng đường dẫn `/tmp/ansible-demo` trên host thử nghiệm; không thao tác các đường dẫn hệ thống trọng yếu.

## 10. Bài tập tự đánh giá

Cho inventory:

```ini
[app]
app-a ansible_host=192.0.2.31 ansible_user=deploy
app-b ansible_host=192.0.2.32 ansible_user=deploy
```

Xét các tình huống sau:

1. Lệnh `ansible -i inventory.ini app -m ansible.builtin.ping` cho `app-a` là `SUCCESS`, `app-b` là `UNREACHABLE`. Bạn có thể nói cả nhóm đã kết nối thành công không?
2. Lệnh `ansible -i inventory.ini app-a -m ansible.builtin.command -a 'uname -s'` báo `CHANGED`, `rc=0`. Có chắc hệ thống đã bị thay đổi cấu hình không?
3. Cần kiểm tra file `/etc/os-release` có tồn tại ở `app-a`. Nên dùng module và tham số nào?
4. Muốn thử tạo thư mục `/tmp/ansible-demo` trên chỉ `app-a` mà chưa áp dụng thay đổi, dùng option nào?
5. Trong `-a '{"path": "/tmp/app data", "state": "directory"}'`, tại sao JSON thuận tiện hơn việc viết tham số không có quote?
6. Khi `stat` trả `SUCCESS` nhưng `stat.exists: false`, phải hiểu thế nào?
7. Khi `ansible.builtin.command` chạy với `--check` và bị `SKIPPED`, có thể kết luận lệnh sẽ thành công nếu chạy thật không?

**Đáp án và giải thích:**

1. **Không.** Phải đọc độc lập từng host; `app-b` vẫn chưa kết nối được.
2. **Không.** `command` thường báo `changed: true` khi thực thi, kể cả lệnh chỉ đọc `uname`.
3. Dùng `ansible.builtin.stat` với `-a 'path=/etc/os-release'`, rồi xem `stat.exists`.
4. Dùng `--check`; thêm `--diff` khi module hỗ trợ, đồng thời host pattern/`--limit` phải chỉ chọn `app-a`.
5. JSON giữ nguyên đường dẫn có khoảng trắng, tên tham số và kiểu dữ liệu; shell cũng cần truyền toàn bộ JSON thành một chuỗi cho `-a`.
6. Module đã chạy và kiểm tra thành công, nhưng file **không tồn tại** trên host đó.
7. **Không.** `command` có thể không chạy lệnh ở check mode; phải biết giới hạn mô phỏng của module và kiểm chứng theo quy trình.

## 11. Checklist trước khi dùng ad hoc trong vận hành

- [ ] Đã xác nhận inventory và host pattern với `ansible-inventory --graph`; biết lệnh sẽ nhắm vào những host nào.
- [ ] Chọn đúng module, đọc rõ các tham số bắt buộc và hỗ trợ `-a` (free-form, `key=value` hoặc JSON).
- [ ] Kiểm tra dấu nháy theo shell đang dùng, đặc biệt với đường dẫn có khoảng trắng và chuỗi JSON.
- [ ] Biết phân biệt `-a` là tham số module và `-e` là biến Ansible.
- [ ] Đọc trạng thái **theo từng host**, đối chiếu `changed`, `rc`, `stdout`, `stderr`, `msg` hoặc thuộc tính module thực tế.
- [ ] Không xem `SUCCESS` là bảo đảm điều kiện nghiệp vụ đúng; không xem `CHANGED` của `command` là bằng chứng hệ thống đã đổi.
- [ ] Khi lỗi, phân biệt host không kết nối được với module thực thi thất bại; dùng `--limit` để cô lập host.
- [ ] Với tác vụ ghi, bắt đầu ở VM lab, dùng `--check --diff` khi module hỗ trợ và xác minh lại sau khi áp dụng.
- [ ] Không để secret trong đối số command line hoặc log; chuyển quy trình cần bí mật sang Vault/secret manager và playbook thích hợp.
- [ ] Nếu cần lặp lại nhiều bước hoặc vận hành trên nhiều host lâu dài, chuyển thao tác thành playbook có kiểm soát phiên bản.

Truyền tham số chính xác cho module giúp **mỗi host nhận đúng thao tác**, còn đọc đúng các trường kết quả giúp bạn biết **host nào đã thành công, host nào có thay đổi, host nào lỗi và vì sao**. Đây là nền tảng để mở rộng từ lệnh ad hoc sang playbook, roles và quy trình thay đổi hạ tầng an toàn, nhất quán.

