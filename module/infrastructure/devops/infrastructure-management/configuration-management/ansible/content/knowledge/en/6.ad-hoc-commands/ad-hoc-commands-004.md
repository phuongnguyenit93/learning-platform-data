# Thực hiện kiểm tra thông tin hệ thống bằng tác vụ chỉ đọc

## Mục tiêu bài học

Sau khi hoàn thành bài học trong chương **Lệnh ad hoc** của Ansible, bạn có thể:

- Chọn đúng host hoặc nhóm host từ inventory để kiểm tra thông tin mà không chạy playbook thay đổi cấu hình.
- Dùng các module `ansible.builtin.ping`, `ansible.builtin.setup`, `ansible.builtin.command`, `ansible.builtin.stat`, `ansible.builtin.service_facts` và `ansible.builtin.package_facts` cho các phép kiểm tra phù hợp.
- Phân biệt kết nối thành công, thu thập facts, thực thi lệnh đọc trạng thái và kiểm tra metadata.
- Đọc kết quả `SUCCESS`, `UNREACHABLE`, `FAILED`, `changed`; hiểu vì sao `changed: true` không tự chứng minh hệ thống đã bị sửa.
- Giới hạn phạm vi truy vấn, bảo vệ dữ liệu nhạy cảm và giải thích các giới hạn của khái niệm *chỉ đọc* trong vận hành Ansible.
- Tạo quy trình khảo sát nhanh trước khi triển khai playbook, roles, collections, cấu hình Jinja2 hoặc chạy `--check` trên nhiều máy.

Bối cảnh: Một đội DevOps muốn biết hệ điều hành, bộ nhớ, dung lượng đĩa, trạng thái dịch vụ và sự hiện diện của các tệp cấu hình trên một nhóm máy. Họ cần **thu thập bằng chứng hiện trạng** để ra quyết định cấu hình, chưa có nhu cầu cài gói, sửa tệp hay khởi động lại dịch vụ. Lệnh ad hoc phù hợp vì có thể chạy một module trên nhiều máy mà không phải viết playbook riêng cho từng truy vấn.

## 1. Thế nào là kiểm tra chỉ đọc?

Trong bài học này, *tác vụ chỉ đọc* là thao tác có **mục đích quan sát**, không yêu cầu thay đổi trạng thái mong muốn của hệ thống: chẳng hạn kiểm tra phiên bản kernel, dung lượng ổ đĩa hoặc một file có tồn tại hay không.

```text
Control node
  |
  | ansible -i inventory.ini ... -m <module> [-a <tham số>]
  v
Inventory -> chọn host -> connection (thường SSH)
                             |
                             v
                     Managed node Linux
                             |
               ping / setup / stat / command
                             |
                             v
                  Kết quả và thông tin hiện trạng
```

Điều này **không đồng nghĩa với cam kết tuyệt đối “không phát sinh ghi nào”**. Một lần truy cập SSH, chạy module hoặc hệ thống ghi log có thể tạo tệp tạm, bản ghi audit, cache hoặc cập nhật metadata của filesystem. Ngoài ra, module `command` vẫn có thể làm thay đổi máy nếu bạn truyền một lệnh gây thay đổi. Vì vậy, tính “chỉ đọc” phụ thuộc vào **module, tham số và hành vi thực tế của lệnh**.

| Nhóm tác vụ | Ví dụ quan sát | Có phù hợp cho bài học? |
| --- | --- | --- |
| Kiểm tra kết nối Ansible | `ansible.builtin.ping` | Có |
| Thu thập facts | `ansible.builtin.setup` | Có, chú ý script facts tùy biến |
| Xem thông tin bằng chương trình hệ thống | `uname -sr`, `uptime`, `df -h /` | Có, khi lệnh chỉ đọc |
| Đọc metadata tệp | `ansible.builtin.stat` | Có |
| Đọc danh sách dịch vụ và gói | `service_facts`, `package_facts` | Có, tùy môi trường |
| Quản lý trạng thái | `apt state=present`, `file state=absent`, `service state=restarted` | Không: có thể thay đổi máy |
| Chạy shell tùy ý | `ansible.builtin.shell` | Chỉ khi đã xem kỹ nội dung; shell cho phép pipe và redirect có thể ghi |

Ưu tiên module chuyên dụng có hành vi quan sát rõ ràng khi cần dữ liệu cấu trúc. Chỉ dùng lệnh hệ thống khi các module không đáp ứng được câu hỏi cụ thể.

## 2. Chuẩn bị inventory và giới hạn host

Giả sử bạn có ba host Linux thử nghiệm, được khai báo trong `inventory.ini`:

```ini
[lab_linux]
lab01 ansible_host=192.0.2.10 ansible_user=deploy
lab02 ansible_host=192.0.2.11 ansible_user=deploy

[staging_linux]
stage01 ansible_host=198.51.100.10 ansible_user=deploy
```

Các địa chỉ IP trên thuộc dải dành cho tài liệu; thay bằng các managed node hợp lệ mà bạn được phép quản lý. Những ví dụ tiếp theo giả định control node đã cài Ansible, máy đích là Linux/Unix phù hợp và SSH cùng trình thông dịch Python từ xa đã cấu hình đúng.

Trước khi chạy module, hãy xác định chính xác tập máy:

```bash
# Xem host trong nhóm thử nghiệm
ansible -i inventory.ini lab_linux --list-hosts

# Giới hạn còn một máy
ansible -i inventory.ini lab_linux --limit lab01 --list-hosts

# Xem cấu trúc nhóm/host
ansible-inventory -i inventory.ini --graph
```

Kỳ vọng: `lab_linux` chọn `lab01` và `lab02`, còn `--limit lab01` chỉ còn `lab01`. `--list-hosts` không thực thi module trên managed node; nó chỉ cho biết nhóm host được chọn.

Cấu trúc tổng quát của một lệnh ad hoc:

```bash
ansible -i <inventory> <host-pattern> \
  -m <module-name> \
  -a '<module-arguments>'
```

Trong đó:

- `-i` chọn nguồn inventory; có thể cung cấp nhiều `-i` khi cần hợp nhất nguồn.
- `<host-pattern>` chọn nhóm/host, chẳng hạn `lab_linux` hoặc `lab01`.
- `-m` chọn module cần thực thi.
- `-a` truyền tham số module; có thể bỏ nếu module không cần tham số.
- `--limit` thu hẹp host sau khi đã chọn pattern.
- `-o` có thể gom kết quả mỗi host thành một dòng, nhưng không làm thay đổi dữ liệu được thu thập.

Trong các ví dụ, ký hiệu `<...>` chỉ là chỗ điền giá trị, **không nhập nguyên dấu ngoặc nhọn** vào terminal.

## 3. Bước đầu: xác minh đường kết nối và Python từ xa

Lệnh cơ bản:

```bash
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.ping
```

Một host thành công có kết quả tương tự:

```text
lab01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

Module `ansible.builtin.ping` **không gửi gói ICMP** như tiện ích `ping` của hệ điều hành. Nó kiểm tra Ansible có thể kết nối và chạy module Python cơ bản trên managed node hay không. Với Linux, SSH có thể kết nối nhưng `ansible.builtin.ping` vẫn thất bại khi trình thông dịch Python không sẵn sàng hoặc không tương thích.

Phân biệt nhanh:

| Kết quả | Ý nghĩa thường gặp | Kiểm tra tiếp theo |
| --- | --- | --- |
| `SUCCESS` và `pong` | Kết nối và chạy được module Python cơ bản | Chạy `setup`/module quan sát |
| `UNREACHABLE` | Không kết nối hoặc không xác thực được vào host | Kiểm tra DNS/IP, SSH, user, port, khóa, network |
| `FAILED` | Đã tới bước thực thi nhưng module gặp lỗi | Xem thông báo, Python, quyền, tham số module |
| `SKIPPED` | Module bị bỏ qua do điều kiện/chế độ chạy | Xem `--check`, khả năng hỗ trợ của module |
| `changed: false` | Module báo không có thay đổi | Phù hợp với `ping`, nhưng không phải chứng cứ duy nhất về tính chỉ đọc |

Nếu máy Linux quá tối giản và chưa có Python để chạy module, lệnh `ansible.builtin.raw` có thể thực thi một lệnh hệ thống đọc trạng thái mà không cần Python trên máy đích:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.raw \
  -a 'uname -sr'
```

`raw` dựa vào shell/connection từ xa, rất hữu ích cho chẩn đoán môi trường. Tuy nhiên, **raw không tự bảo đảm chỉ đọc**: câu lệnh bạn gửi vẫn có thể sửa dữ liệu. Sau khi khắc phục Python, hãy quay lại `ping` và `setup` để có output cấu trúc hơn.

## 4. Thu thập thông tin hệ thống bằng module setup

`ansible.builtin.setup` thu thập **Ansible facts** về hệ thống, thường là cách hữu ích nhất để biết thông tin môi trường mà không phụ thuộc vào cách trình bày của từng lệnh Linux.

```bash
# Thu thập facts mặc định (có thể trả nhiều dữ liệu)
ansible -i inventory.ini lab01 \
  -m ansible.builtin.setup

# Chỉ hiển thị fact phân phối Linux
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution'

# Phiên bản hệ điều hành
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution_version'

# Tổng bộ nhớ (MB)
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_memtotal_mb'
```

Ví dụ kết quả rút gọn trên một host:

```json
{
  "ansible_facts": {
    "ansible_distribution": "Ubuntu"
  },
  "changed": false
}
```

Đây là dữ liệu minh họa: bản phân phối thực tế phụ thuộc managed node. Các facts thường dùng để chọn điều kiện cho playbook:

| Dữ liệu cần biết | Fact thường gặp | Mục đích |
| --- | --- | --- |
| Hệ điều hành | `ansible_distribution` | Phân biệt Ubuntu, Debian, RHEL... |
| Phiên bản hệ điều hành | `ansible_distribution_version` | Áp dụng cấu hình theo phiên bản |
| Kiến trúc | `ansible_architecture` | Chọn package/binary tương ứng |
| Kernel | `ansible_kernel` | Kiểm tra tương thích kernel |
| Bộ nhớ | `ansible_memtotal_mb` | Xác định mức tài nguyên |
| Đường dẫn Python Ansible dùng | `ansible_python.executable` | Chẩn đoán trình thông dịch |
| Mount points | `ansible_mounts` | Xác định filesystem, dung lượng và mount |
| IPv4 mặc định | `ansible_default_ipv4` | Tham khảo network, nếu máy có dữ liệu tương ứng |

**Lưu ý:** Tên và hình dạng facts trong output ad hoc của `setup` khác cách truy cập bên trong playbook. Trong playbook mới, thường dùng biến dạng `ansible_facts['distribution']` hoặc `ansible_facts['python']['executable']`. Không nên thay thế máy móc tiền tố `ansible_` khi viết biểu thức mà chưa xem cấu trúc fact thực tế.

`setup` có thể truy cập nhiều thành phần hệ thống, tạo output lớn và mất thời gian. Nếu máy cấu hình **local facts tùy biến** bằng script executable, quá trình thu thập facts cũng có thể chạy script ấy; chỉ sử dụng trên môi trường đáng tin cậy và không giả định mọi script ngoài hệ thống đều an toàn chỉ đọc.

Tài liệu: [`ansible.builtin.setup`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html).

## 5. Kiểm tra nhanh với module command

Khi chỉ cần đầu ra của một chương trình hệ điều hành, `ansible.builtin.command` là lựa chọn trực tiếp. Nó thực thi chương trình **không qua shell** theo mặc định; vì vậy không diễn giải những ký hiệu như `|`, `>`, `&&` hoặc biến môi trường theo cú pháp shell.

### 5.1. Những lệnh Linux thông dụng

```bash
# Người dùng đang thực thi module
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'id -un'

# Phiên bản kernel
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'uname -sr'

# Thời gian chạy hệ thống và tải trung bình
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'uptime'

# Dung lượng filesystem chứa /
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'df -h /'

# Trạng thái bộ nhớ trên những Linux có tiện ích free
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command -a 'free -h'
```

Lệnh `df -h /` chỉ đọc dung lượng filesystem chứa đường dẫn `/`, không liệt kê toàn bộ thiết bị và mountpoint như `df -h`. Giá trị từ `df` cho biết dung lượng nhìn thấy tại thời điểm đo, chưa đủ khẳng định lý do đĩa đầy hoặc phát hiện mọi trường hợp inode cạn.

Lệnh `id -un` trả người dùng **thực thi module**, có thể khác tài khoản SSH nếu inventory hoặc command line bật become. Nếu cần quan sát danh tính không nâng quyền, kiểm tra cấu hình `ansible_become`/`become` trước khi chạy; mặc định lệnh ad hoc không tự nâng quyền.

### 5.2. Khi nào dùng shell?

Một số phép kiểm tra cần pipe hoặc glob do shell xử lý:

```bash
# Xem những cổng TCP đang lắng nghe trên Linux có tiện ích ss
ansible -i inventory.ini lab01 \
  -m ansible.builtin.command \
  -a 'ss -ltn'
```

Ở đây **không cần shell**, vì `ss` có thể chạy trực tiếp. Chỉ khi thật sự cần pipe, mới cân nhắc `ansible.builtin.shell`:

```bash
# Shell cần để xử lý pipeline, kết quả chỉ để quan sát
ansible -i inventory.ini lab01 \
  -m ansible.builtin.shell \
  -a 'df -h | head -n 5'
```

Với shell, các dấu `>` và `>>` có thể ghi file, dấu `;` hoặc `&&` cho phép nối thêm nhiều lệnh. Hãy xem toàn bộ chuỗi trước khi thực thi, không truyền chuỗi lấy từ đầu vào không đáng tin cậy vào shell một cách tùy tiện. Đối với dữ liệu file hoặc dịch vụ quan trọng, ưu tiên module `stat`, `service_facts` thay cho parsing text khi thích hợp.

### 5.3. Hiểu trường changed của command

Đây là điểm đặc biệt quan trọng khi kiểm tra chỉ đọc:

```text
lab01 | CHANGED | rc=0 >>
Linux 6.x.x
```

Kết quả `CHANGED` từ `ansible.builtin.command` **không nhất thiết có nghĩa kernel hoặc hệ thống đã bị sửa**. Module `command` không tự biết chương trình bạn chạy có thay đổi trạng thái hay không; với nhiều lệnh thực thi bình thường, nó báo `changed: true` ngay cả khi lệnh chỉ đọc như `uname -sr`.

Ngược lại, `changed: false` của `setup` hoặc `stat` phù hợp với bản chất truy vấn. Vì vậy, hãy phân biệt **trạng thái do module báo** và **tác động thực tế của chương trình đã chạy**. Trong playbook có thể gắn `changed_when: false` cho một task `command` thật sự chỉ đọc; nhưng trong lệnh ad hoc thông thường, không nên cố diễn giải `CHANGED` thành thao tác cấu hình.

`--check` **không phải giải pháp bảo đảm lệnh chỉ đọc**: `command` chỉ hỗ trợ check mode một phần và có thể bị bỏ qua nếu không có tham số `creates`/`removes`. Đối với các truy vấn ở mục này, xác minh nội dung lệnh và chạy đúng module quan sát trong môi trường được phép quản lý.

Tài liệu: [`ansible.builtin.command`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html) và [`ansible.builtin.shell`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html).

## 6. Kiểm tra metadata tệp bằng stat

Thay vì in nội dung tệp cấu hình có thể chứa bí mật, module `ansible.builtin.stat` cho biết tệp **có tồn tại, là tệp hay thư mục, quyền truy cập, chủ sở hữu** và một số thuộc tính khác.

```bash
# Kiểm tra metadata, không in nội dung sshd_config
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.stat \
  -a 'path=/etc/ssh/sshd_config get_checksum=false get_mime=false'
```

Trong kết quả thường có object `stat` với các trường như:

```yaml
stat:
  exists: true
  isreg: true
  mode: "0644"
  pw_name: root
  gr_name: root
changed: false
```

Ví dụ trên chỉ minh họa một máy có file đó. Với hệ điều hành khác, `/etc/ssh/sshd_config` có thể không tồn tại hoặc quyền khác. Đặc biệt, **không nên kết luận quyền thực tế từ một giá trị ví dụ**: kiểm tra từng managed node.

Các tham số hữu ích:

| Tham số | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `path` | Đường dẫn tệp hoặc thư mục | Bắt buộc |
| `follow=false` | Không theo symbolic link ở đường dẫn đích | Khi cần kiểm tra chính link |
| `get_checksum=false` | Không tính checksum nội dung | Tiết kiệm I/O với tệp lớn hoặc chỉ cần metadata |
| `get_mime=false` | Không thu thập thông tin MIME | Tránh gọi tiện ích nhận dạng khi không cần |
| `get_attributes=false` | Không đọc các thuộc tính mở rộng kiểu `lsattr` | Khi chỉ cần thông tin cơ bản |

Kiểm tra một thư mục:

```bash
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.stat \
  -a 'path=/etc/ssh follow=false get_checksum=false get_mime=false'
```

Khi quyền không đủ, có thể thấy lỗi `Permission denied`; không tự bật `--become` cho mọi tác vụ. Hãy xác định có thật sự cần quyền cao để thu thập metadata đang yêu cầu hay không.

Tài liệu: [`ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html).

## 7. Xem dịch vụ và package đang có

### 7.1. Service facts

`ansible.builtin.service_facts` thu thập trạng thái các dịch vụ mà service manager trên managed node cung cấp:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.service_facts
```

Kết quả chứa dictionary về dịch vụ trong `ansible_facts.services`, với các trường tùy manager như `state`, `status`, `source`. Ví dụ một số hệ thống dùng systemd có thể trả tên `sshd.service`, hệ khác dùng `ssh.service`. Danh sách và cách xác định trạng thái phụ thuộc distribution và init system.

`service_facts` **không yêu cầu `state=started` hay `state=restarted`** và không chủ động đổi trạng thái dịch vụ. Khác biệt rất lớn so với module quản lý dịch vụ như `ansible.builtin.service` hoặc `ansible.builtin.systemd_service` khi truyền tham số thay đổi.

Đầu ra service facts có thể dài. Nếu chỉ muốn biết một dịch vụ có hoạt động hay không và máy dùng systemd, lệnh chỉ đọc `systemctl is-active <service>` cũng hữu ích:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.command \
  -a 'systemctl is-active ssh'
```

Trên hệ không gọi dịch vụ là `ssh`, hãy thay bằng tên thật sau khi khảo sát. Lệnh có thể trả mã thoát khác 0 nếu service không hoạt động; đây có thể là **kết quả trạng thái cần ghi nhận**, không nhất thiết lỗi kết nối Ansible.

### 7.2. Package facts

`ansible.builtin.package_facts` truy vấn các gói đã cài, hữu ích trước khi quyết định cài đặt hoặc nâng cấp phần mềm:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.package_facts \
  -a 'manager=auto'
```

Module trả facts về các package, thường dưới `ansible_facts.packages`; nó không yêu cầu cài hay nâng cấp package. Tuy vậy, một số package manager cần thư viện Python phụ thuộc (ví dụ binding cho `apt` hoặc thư viện RPM). Nếu truy vấn thất bại, hãy đọc thông báo và kiểm tra điều kiện môi trường, đừng tự động sửa máy bằng một lệnh cài đặt từ quy trình khảo sát.

Đừng dùng module `ansible.builtin.package` với `state=latest` chỉ để hỏi phiên bản: `state=latest` có thể **nâng cấp gói**. Nếu cần kiểm kê package mà không thay đổi, dùng `package_facts` hoặc lệnh chỉ đọc đặc thù OS (ví dụ `dpkg-query`, `rpm -q`) với thông tin phù hợp.

### 7.3. Tìm tệp theo điều kiện

`ansible.builtin.find` có thể liệt kê metadata của các tệp thỏa mẫu mà không sửa nội dung:

```bash
ansible -i inventory.ini lab01 \
  -m ansible.builtin.find \
  -a 'paths=/etc/ssh patterns=*.conf file_type=file recurse=false'
```

Giới hạn phạm vi tìm kiếm, đặc biệt khi thư mục lớn. Không quét đệ quy toàn bộ filesystem chỉ để trả lời một câu hỏi nhỏ. Nếu chỉ cần kiểm tra **một** đường dẫn, `stat` thường đơn giản và ít tốn tài nguyên hơn.

Tài liệu: [`service_facts`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_facts_module.html), [`package_facts`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_facts_module.html), [`find`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/find_module.html).

## 8. Phạm vi, quyền và dữ liệu đầu ra

Một truy vấn được xem là an toàn trong lab có thể gây quá tải hoặc lộ thông tin nếu chạy rộng trên production. Các lựa chọn vận hành cần cân nhắc:

| Lựa chọn | Ví dụ | Tác dụng |
| --- | --- | --- |
| Bắt đầu một host | `--limit lab01` | Xác nhận câu lệnh trước khi mở rộng |
| Thu hẹp pattern | `lab_linux` | Chỉ kiểm tra nhóm được chọn |
| Kiểm tra tập host | `--list-hosts` | Phòng chạy nhầm nhóm |
| Giới hạn song song | `-f 2` | Giảm số kết nối đồng thời |
| Đầu ra một dòng | `-o` | Dễ đọc nhiều host, nhưng có thể rất dài |
| Tăng thông tin lỗi | `-vvv` | Hữu ích cho chẩn đoán kết nối; có thể chứa dữ liệu nhạy cảm |
| Dùng quyền nâng cao khi cần | `-b`, `-K` | Chỉ thêm nếu thông tin yêu cầu quyền cao |

Ví dụ kiểm tra dung lượng trên một nhóm nhỏ, tối đa hai host cùng lúc:

```bash
ansible -i inventory.ini lab_linux \
  --limit 'lab01:lab02' \
  -f 2 \
  -m ansible.builtin.command \
  -a 'df -h /'
```

`-f` điều chỉnh số fork được dùng, không thay đổi lệnh trên mỗi máy. Với một hệ thống có hàng trăm host, số fork và số phép kiểm tra nên được chọn theo tải của control node, kết nối mạng và khả năng đáp ứng của máy đích.

### Khi nào nên dùng become?

Một số thông tin (metadata cấu hình riêng của root, trạng thái dịch vụ hệ thống, công cụ hạn chế quyền truy cập) có thể yêu cầu nâng quyền. Với những máy đã cấu hình sudo phù hợp:

```bash
ansible -i inventory.ini lab01 \
  -b -K \
  -m ansible.builtin.stat \
  -a 'path=/root get_checksum=false get_mime=false'
```

`-b` bật become, `-K` yêu cầu nhập mật khẩu become nếu cần. Hai cờ này **không biến một lệnh gây thay đổi thành chỉ đọc**; chúng chỉ điều chỉnh danh tính thực thi. Không dùng quyền root khi tài khoản thường đã đọc được thông tin cần thiết.

### Bảo vệ kết quả khảo sát

Ngay cả tác vụ không sửa máy cũng có thể **đọc thông tin nhạy cảm**:

- `setup` có thể công bố hostname, địa chỉ nội bộ, cấu trúc mạng, biến môi trường và metadata hệ thống.
- `service_facts` và `package_facts` có thể cho biết dịch vụ, sản phẩm, phiên bản đang cài.
- Lệnh `cat`, `grep`, `slurp` hoặc `fetch` có thể vô tình làm lộ nội dung tệp cấu hình, token hoặc thông tin tài khoản.
- `-vvv` và log pipeline có thể ghi lại tham số hoặc đầu ra mà bạn chưa định công bố.

Ưu tiên quan sát metadata bằng `stat` thay vì xuất nguyên nội dung tệp nhạy cảm. Không gửi output inventory/facts đầy đủ đến kho log hoặc kênh công khai nếu chưa kiểm soát quyền truy cập và xử lý dữ liệu nhạy cảm. Khi chuyển sang playbook có dùng biến bí mật hoặc Vault, hãy kiểm soát thêm `no_log` và phạm vi log.

## 9. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `No hosts matched` | Pattern sai, inventory không có nhóm/host | `ansible-inventory --graph`, `ansible ... --list-hosts` |
| `UNREACHABLE` | SSH không kết nối, sai user/key/port | Kiểm tra kết nối và thông tin inventory |
| `ping` thất bại nhưng SSH hoạt động | Python của managed node thiếu, sai interpreter hoặc không tương thích | Dùng `raw` đọc `python3 --version`; xem `ansible_python_interpreter` |
| `command` trả `CHANGED` với `uname` | Module không tự biết lệnh là phép kiểm tra | Hiểu trạng thái báo cáo; không kết luận hệ thống bị sửa |
| `command` không xử lý `|` hoặc `>` | `command` không chạy qua shell | Tách lệnh, dùng module chuyên dụng hoặc `shell` khi thật cần |
| `Permission denied` khi đọc thông tin | Tài khoản kết nối thiếu quyền đọc đường dẫn | Xem đường dẫn, quyền, chính sách sudo; chỉ dùng become khi cần |
| `service_facts` không tìm thấy tên dự kiến | Tên service khác nhau theo distribution/manager | Xem danh sách service thực tế, xác định tên đúng |
| `package_facts` lỗi thư viện | Thiếu Python binding của package manager | Kiểm tra tài liệu module và môi trường Python; không tự chạy upgrade |
| `systemctl is-active ssh` báo `FAILED` | Service không chạy/không tồn tại, hoặc host không dùng systemd | Đọc `rc` và `stderr`; không nhầm với lỗi SSH |
| `setup` output quá lớn hoặc chậm | Thu thập nhiều facts/host | Dùng `filter`, thu hẹp host, xem phạm vi thu thập |
| `--check` bỏ qua một `command` | Module command có hạn chế trong check mode | Chạy truy vấn đã xác minh là chỉ đọc mà không lệ thuộc check mode |

Một cách chẩn đoán tuần tự hiệu quả là:

1. Dùng `--list-hosts` để xác nhận **đúng máy**.
2. Dùng `ping` để xác nhận **connection và Python cơ bản**.
3. Dùng `setup` hoặc `stat` để xác nhận **module quan sát hoạt động**.
4. Dùng `command` với một lệnh đọc đơn giản để xác nhận **thông tin chi tiết cần hỏi**.
5. Nếu lỗi, xem `rc`, `stdout`, `stderr` và log chi tiết có kiểm soát, thay vì chạy lại bằng quyền root ngay lập tức.

## 10. Quy trình kiểm tra trước khi thay đổi cấu hình

Đối với một nhóm Linux nhiều máy, có thể tổ chức một phiên khảo sát theo các bước sau:

```bash
# 1. Xác nhận host được chọn
ansible -i inventory.ini lab_linux --list-hosts

# 2. Kiểm tra khả năng thực thi module
ansible -i inventory.ini lab_linux -m ansible.builtin.ping

# 3. Kiểm tra bản phân phối
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution'

# 4. Xem dung lượng ổ /
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.command \
  -a 'df -h /'

# 5. Kiểm tra metadata một tệp hoặc thư mục quan trọng
ansible -i inventory.ini lab_linux \
  -m ansible.builtin.stat \
  -a 'path=/etc/ssh get_checksum=false get_mime=false'
```

Nếu kết quả cho thấy máy có nhiều bản phân phối, dung lượng gần đầy hoặc thiếu tệp cần thiết, hãy ghi nhận để điều chỉnh playbook trước khi chạy. Tại bước này bạn **chưa yêu cầu Ansible đổi trạng thái**, nên có thể tách riêng việc thu thập bằng chứng khỏi việc khắc phục.

Khi quy trình vận hành cần kết quả có cấu trúc, lưu lịch sử, xử lý điều kiện hoặc tái sử dụng thường xuyên, nên đưa các bước quan sát thành một playbook `gather_facts`/`register`/`assert` có kiểm soát. Lệnh ad hoc vẫn phù hợp nhất cho khảo sát nhanh hoặc chẩn đoán ban đầu.

### Chuyển sang playbook chỉ đọc khi cần kiểm soát changed

Ví dụ playbook sau ghi nhận phiên bản kernel và dung lượng đĩa, không có task thay đổi cấu hình:

```yaml
---
- name: Kiem tra nhanh thong tin he thong
  hosts: lab_linux
  gather_facts: false

  tasks:
    - name: Doc phien ban kernel
      ansible.builtin.command: uname -sr
      register: kernel_info
      changed_when: false

    - name: Doc dung luong dia
      ansible.builtin.command: df -h /
      register: disk_info
      changed_when: false

    - name: Hien thi du lieu quan sat
      ansible.builtin.debug:
        msg:
          - "Kernel: {{ kernel_info.stdout }}"
          - "Disk: {{ disk_info.stdout_lines }}"
```

`changed_when: false` chỉ **điều chỉnh cách báo cáo changed**, không làm lệnh tự động an toàn hơn. Chỉ gắn thuộc tính này vì `uname -sr` và `df -h /` là các phép đọc trạng thái đã được kiểm tra. Nếu vô tình thay bằng lệnh ghi file, `changed_when: false` vẫn có thể che giấu việc máy đã bị sửa.

## 11. Bài thực hành: lập bản kiểm kê nhanh cho hai máy Linux

**Yêu cầu:** Có quyền SSH đến hai máy thử nghiệm trong nhóm `lab_linux`. Hãy xác nhận tên host, OS, kernel, dung lượng filesystem `/` và sự tồn tại của `/etc/ssh` mà không cài gói hoặc sửa dịch vụ.

Thực hiện lần lượt:

1. Dùng `ansible ... --list-hosts` để đảm bảo chỉ chọn `lab01` và `lab02`.
2. Chạy `ansible.builtin.ping` để xác nhận module Python hoạt động.
3. Dùng `ansible.builtin.setup` với bộ lọc `ansible_distribution` và `ansible_kernel`.
4. Chạy `ansible.builtin.command -a 'df -h /'` để quan sát dung lượng filesystem gốc.
5. Chạy `ansible.builtin.stat` cho `/etc/ssh`; ghi `exists` và `isdir`.
6. So sánh tình huống `command` có thể báo `CHANGED` với `setup`/`stat` thường báo `changed: false`, giải thích ý nghĩa đúng của hai trạng thái.
7. Nếu phát hiện khác biệt giữa hai host, ghi lại kết quả quan sát và đề xuất bước kiểm tra tiếp theo; không tự khởi động lại service hoặc nâng cấp package trong bài thực hành này.

Bảng ghi nhận mẫu:

| Thông tin | lab01 | lab02 |
| --- | --- | --- |
| `ping` | `pong` / lỗi | `pong` / lỗi |
| `ansible_distribution` | Điền từ kết quả | Điền từ kết quả |
| `ansible_kernel` | Điền từ kết quả | Điền từ kết quả |
| `df -h /` | Điền dung lượng/sử dụng | Điền dung lượng/sử dụng |
| `/etc/ssh` tồn tại? | `true` / `false` | `true` / `false` |
| Có cần điều tra thêm? | Ghi lý do | Ghi lý do |

### Câu hỏi tự kiểm tra

1. Vì sao `ansible.builtin.ping` thành công khác với một gói tin ICMP trả lời?
2. Khi nào `setup` hiệu quả hơn chạy nhiều lệnh hệ thống?
3. `command` và `shell` khác nhau ở cách xử lý ký hiệu `|` hoặc `>` như thế nào?
4. Vì sao thấy `CHANGED` sau `uname -sr` chưa đủ kết luận máy đã đổi cấu hình?
5. Muốn biết tệp có tồn tại mà không in nội dung, nên chọn module nào?
6. Tại sao `--check` không thể bảo đảm mọi truy vấn `command` sẽ được thực thi?
7. Khi cần xem trạng thái service mà không muốn khởi động hoặc restart, đâu là các lựa chọn phù hợp?
8. Vì sao phải xem tập host bằng `--list-hosts` và hạn chế dữ liệu đưa ra log trước khi khảo sát nhiều máy?

## Tài liệu tham khảo

- [Ansible — Introduction to ad hoc commands](https://docs.ansible.com/projects/ansible/latest/command_guide/intro_adhoc.html)
- [Ansible — ansible CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html)
- [Ansible — ansible.builtin.ping](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible — ansible.builtin.setup](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — ansible.builtin.command](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.service_facts](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_facts_module.html)
- [Ansible — ansible.builtin.package_facts](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_facts_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

