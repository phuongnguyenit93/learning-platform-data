# Sử dụng nâng quyền và giới hạn số kết nối đồng thời

## Mục tiêu bài học

Lệnh **Ansible ad hoc** cho phép thực hiện nhanh một module trên một hoặc nhiều máy mà chưa cần viết playbook. Khi kiểm tra dịch vụ, sửa cấu hình hoặc cài gói trên nhiều Linux server, hai quyết định rất quan trọng là **quyền thực thi** và **mức độ song song**. Ansible cung cấp cơ chế nâng quyền `become` (thường qua `sudo`) và tùy chọn `--forks`/`-f` để điều khiển số worker chạy đồng thời.

Trong module tự động hóa cấu hình hạ tầng bằng Ansible, mục tiêu là thực hiện thay đổi có kiểm soát: xác định đúng máy từ inventory, kết nối bằng tài khoản phù hợp, chỉ nâng quyền khi tác vụ cần và giới hạn tải lên máy đích, bastion cùng hạ tầng kết nối.

Sau bài học, bạn có thể:

- Phân biệt tài khoản SSH, người dùng sau khi nâng quyền và các tùy chọn `-u`, `-b`, `--become-user`, `-K`.
- Chạy lệnh kiểm tra quyền theo cách an toàn trước khi dùng module thay đổi trạng thái.
- Giới hạn số worker đồng thời bằng `-f` và phân biệt với `--limit`.
- Cấu hình `ansible_become` theo host/group, xác minh giá trị và chẩn đoán lỗi `sudo`.
- Chọn mức song song hợp lý khi vận hành nhiều máy, kết hợp kiểm tra `--check` và `--diff` nơi module hỗ trợ.

## 1. Bối cảnh: cùng một lệnh, nhưng quyền và tải khác nhau

Giả sử nhóm DevOps có 12 máy Linux web, quản lý qua SSH bằng tài khoản `deploy`. Người dùng này được đăng nhập nhưng một số thao tác như cài gói hoặc quản lý service yêu cầu quyền quản trị. Nếu chạy lệnh thay đổi đồng thời trên toàn bộ nhóm bằng quyền root và mức song song lớn, sai sót trong inventory hoặc cấu hình có thể ảnh hưởng nhiều máy cùng lúc.

Luồng xử lý một lệnh ad hoc:

```text
Control node: ansible -i inventory.ini web ...
       |
       | Chọn host theo pattern và --limit
       v
  Danh sách máy thực tế
       |
       | Chia công việc theo số worker: --forks / -f
       +-----------------+------------------+
       |                 |                  |
     worker 1          worker 2          ... worker N
       |                 |
       | SSH              | SSH
       v                 v
     web01              web02           ...
       |                 |
       | become (sudo)    | become (sudo) nếu bật
       v                 v
     module chạy với quyền được phép trên từng máy
```

Cần phân biệt ba lớp:

| Quyết định | Cơ chế Ansible | Trả lời câu hỏi |
| --- | --- | --- |
| **Máy nào?** | Host pattern, inventory và `--limit`/`-l` | Có những máy nào được chọn? |
| **Quyền nào?** | SSH user, `become`, `become_user` và chính sách sudoers | Module chạy dưới danh tính nào? |
| **Bao nhiêu cùng lúc?** | `--forks`/`-f` | Ansible có tối đa bao nhiêu worker đang thực hiện công việc cùng thời điểm? |

`--forks` kiểm soát **worker song song**, không phải hạn mức cố định của tổng số TCP socket: một worker có thể tạo/tái sử dụng kết nối tùy plugin và tác vụ. Nó cũng không giới hạn các phiên Ansible khác đang chạy độc lập.

## 2. Chuẩn bị inventory và kiểm tra phạm vi

Ví dụ này dùng máy Linux trong mạng thử nghiệm có Ansible control node kết nối SSH được. Dải địa chỉ `192.0.2.0/24` chỉ để minh họa trong tài liệu: khi thực hành phải thay bằng địa chỉ của máy được phép quản lý.

Tệp `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
web03 ansible_host=192.0.2.13 ansible_user=deploy

[database]
db01 ansible_host=192.0.2.21 ansible_user=deploy
```

Tài khoản `deploy` cần được cấu hình xác thực SSH và được cấp quyền thích hợp trên máy đích. Chưa cần cấp quyền root chỉ để thử kết nối.

Kiểm tra danh sách host **trước khi thực thi module**:

```bash
ansible-inventory -i inventory.ini --graph
ansible -i inventory.ini web --list-hosts
ansible -i inventory.ini web -l web01 --list-hosts
```

Lệnh cuối hiển thị host nằm trong giao của nhóm `web` và giới hạn `web01`. Nếu không đúng các máy dự kiến, hãy sửa nguồn inventory hoặc cách chọn host trước khi chạy lệnh thay đổi.

Kiểm tra kết nối và khả năng thực thi module Python qua SSH:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping -f 2
```

`ansible.builtin.ping` là phép thử kết nối Ansible và Python trên máy đích, không phải ICMP ping. Lệnh này không cần `become` nếu user `deploy` đã đủ quyền thực thi kiểm tra.

## 3. Nâng quyền với `become`

Thông thường Ansible đăng nhập máy Linux bằng user ở inventory (hoặc `-u`) rồi thực thi module bằng user đó. Với tác vụ cần quyền quản trị, `become` yêu cầu plugin nâng quyền, phổ biến nhất là `sudo`, thực hiện tác vụ dưới danh tính khác.

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `-u USER` / `--user USER` | User dùng để **kết nối** tới máy đích | `-u deploy` |
| `-b` / `--become` | **Bật** cơ chế nâng/chuyển quyền cho tác vụ | `-b` |
| `--become-user USER` | Danh tính đích sau khi chuyển quyền; thường là `root` | `--become-user root` |
| `--become-method METHOD` | Chọn phương thức chuyển quyền; Linux thường dùng `sudo` | `--become-method sudo` |
| `-K` / `--ask-become-pass` | Hỏi mật khẩu dùng cho phương thức `become` nếu cần | `-K` |
| `-k` / `--ask-pass` | Hỏi **mật khẩu kết nối SSH**, khác mật khẩu `sudo` | `-k` |

**Quan trọng:** `--become-user root` chỉ xác định user đích; bản thân tùy chọn đó **không bật** chuyển quyền. Phải có `-b`, hoặc cấu hình `ansible_become=true` tương đương. Tài khoản kết nối cũng phải được máy đích cho phép chuyển quyền; Ansible không tự cấp quyền quản trị.

### So sánh lệnh thường và lệnh có `become`

Thử trên **một máy được phép**, bằng thao tác chỉ đọc:

```bash
# Module chạy dưới user kết nối (deploy)
ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -un"

# Yêu cầu chuyển sang root; -K hỏi mật khẩu sudo nếu cần
ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -un" -b --become-user root -K
```

Nếu được sudo cho phép, lệnh thứ hai trả `root` từ máy đích. Nếu tài khoản được cấu hình sudo không cần mật khẩu theo chính sách, có thể bỏ `-K`; nếu cần mật khẩu, Ansible sẽ hỏi ở terminal tương tác. `-K` không giúp vượt qua quy tắc từ chối trong sudoers.

Một ví dụ rõ ràng hơn khi cần phân biệt người đăng nhập và người thực thi:

```bash
ansible -i inventory.ini web -l web01 -u deploy -m ansible.builtin.command -a "id -u" -b --become-method sudo --become-user root -K
```

Trên máy Linux thông thường, kết quả `id -u` bằng `0` nghĩa là tác vụ đã thực thi với UID của root. Lệnh `id` chỉ đọc nhưng module `ansible.builtin.command` vẫn có thể hiển thị trạng thái `CHANGED` theo cơ chế báo cáo của module; **đừng suy từ CHANGED rằng user hoặc hệ thống đã thực sự bị sửa**.

### Phân biệt mật khẩu SSH và mật khẩu nâng quyền

Có ba tình huống điển hình:

- Dùng SSH key và tài khoản có sudo không cần mật khẩu theo chính sách: thường chỉ cần `-b`.
- Dùng SSH key nhưng sudo cần mật khẩu: sử dụng `-b -K` và nhập mật khẩu vào lời nhắc khi chạy tương tác.
- Dùng mật khẩu SSH và sudo cũng cần mật khẩu: có thể dùng `-k -b -K`; đây là **hai loại lời nhắc khác nhau**.

`-K` thường hỏi một mật khẩu trở thành giá trị dùng chung cho lượt chạy. Khi các host có mật khẩu `become` khác nhau, một lời nhắc không đủ giải quyết mọi máy; trong môi trường được quản lý có thể thiết kế thông tin xác thực theo host/nhóm bằng cơ chế bí mật được cấp quyền, chẳng hạn Ansible Vault hoặc secret manager. **Không đặt mật khẩu sudo ở dạng rõ trong inventory, dòng lệnh hoặc mã nguồn.**

## 4. Nâng quyền khi dùng module thay đổi trạng thái

Nâng quyền chỉ nên bật cho nhiệm vụ thực sự cần nó. Ví dụ, cài gói trên các máy Debian/Ubuntu:

```bash
# Xem trước trên 1 máy thử nghiệm
ansible -i inventory.ini web -l web01 -m ansible.builtin.apt -a "name=jq state=present" -b -K --check --diff -f 1
```

`--check` yêu cầu module mô phỏng tác động nếu có hỗ trợ check mode; `--diff` hiển thị chênh lệch khi module hỗ trợ. Module `ansible.builtin.apt` dành cho hệ Debian, Ubuntu và các hệ sử dụng APT; với hệ khác, chọn module quản lý gói tương ứng hoặc `ansible.builtin.package` khi thích hợp. Việc chạy ở chế độ kiểm tra không đồng nghĩa tất cả phần mềm đều mô phỏng đầy đủ.

Sau khi xác nhận đúng host, quyền và dự kiến thay đổi, lệnh triển khai trên phạm vi thử nghiệm:

```bash
ansible -i inventory.ini web -l web01 -m ansible.builtin.apt -a "name=jq state=present" -b -K -f 1
```

Khi muốn mở rộng, hãy kiểm tra kết quả trên máy thử rồi tăng phạm vi tới nhóm `web` và chọn mức forks phù hợp. Dùng module có thuộc tính idempotent như `apt` với `state=present` giúp lặp lại lệnh mà không cài lại gói khi trạng thái đã đáp ứng; nó không loại bỏ nhu cầu kiểm tra inventory và phiên bản package.

### Vì sao không dùng `shell` cho mọi thao tác?

Ví dụ này cũng có thể biểu diễn thành `ansible.builtin.shell -a "apt-get install ..."`, nhưng lệnh shell khó bảo đảm idempotence, khó kiểm tra thay đổi và dễ phát sinh vấn đề quoting. Với các thay đổi cấu hình, ưu tiên module chuyên dụng như `apt`, `package`, `service`, `file`; dùng `command` hoặc `shell` khi yêu cầu thực sự cần và đã quản lý lỗi/tác dụng phụ.

Tránh chạy lệnh thô có tác dụng xóa dữ liệu trên toàn nhóm chỉ vì có thể truyền chuỗi qua `-a`. Một lệnh ad hoc phát tới nhiều máy không có sẵn cơ chế phê duyệt, chạy từng lô hay xử lý rollback như quy trình triển khai đầy đủ do nhóm thiết kế.

## 5. Giới hạn số worker đồng thời bằng `-f` / `--forks`

Mỗi lượt chạy Ansible dùng các worker để thực hiện công việc cho nhiều host. Tham số `-f N` hoặc `--forks N` giới hạn số worker hoạt động song song cho lượt chạy đó. Giá trị mặc định trong cấu hình Ansible thông thường là **5**, nhưng có thể được chỉnh trong `ansible.cfg`, biến môi trường hoặc khi chạy CLI.

Ví dụ kiểm tra 3 host:

```bash
# Chỉ có tối đa 1 worker: thực hiện tuần tự ở mức worker
ansible -i inventory.ini web -m ansible.builtin.ping -f 1

# Có thể có tối đa 2 worker xử lý host cùng lúc
ansible -i inventory.ini web -m ansible.builtin.ping -f 2

# Có thể có tối đa 10 worker, nhưng số host của nhóm web chỉ là 3
ansible -i inventory.ini web -m ansible.builtin.ping --forks 10
```

Giả sử 12 máy web đều được chọn:

| Giá trị `-f` | Mức song song tối đa của worker | Điều cần lưu ý |
| --- | --- | --- |
| `-f 1` | 1 | Dễ quan sát từng kết quả, nhưng tổng thời gian có thể dài hơn |
| `-f 2` | 2 | Thích hợp để bắt đầu kiểm tra trong nhóm nhỏ |
| `-f 5` | 5 | Mức mặc định thường gặp, chưa chắc phù hợp mọi hạ tầng |
| `-f 20` | 20 | Với 12 host, không thể có hơn 12 host đang được xử lý; vẫn cần kiểm soát các kết nối/phần mềm khác |

Bảng chỉ mô tả **khả năng song song**, không cam kết thời gian hoặc thứ tự thực thi cố định. Số host thực sự chạy đồng thời còn phụ thuộc vào trạng thái, plugin kết nối, thời gian chờ SSH, mức độ tái sử dụng kết nối và hành vi module. `-f 1` không thiết lập khóa toàn hệ thống: một người hoặc pipeline khác vẫn có thể đồng thời điều khiển cùng host.

**Forks không phải host limit.** Nếu chọn `web` gồm 12 máy rồi chạy `-f 2`, Ansible vẫn có thể lần lượt xử lý **cả 12 máy**. Để chọn ít máy hơn, cần `-l` hoặc host pattern cụ thể:

```bash
# Nhắm đúng 2 máy; mỗi lần xử lý tối đa 1 worker
ansible -i inventory.ini web -l 'web01,web02' -m ansible.builtin.ping -f 1

# Vẫn nhắm tất cả host trong web, nhưng tối đa 2 worker
ansible -i inventory.ini web -m ansible.builtin.ping -f 2
```

Khi test trước production, hãy dùng **cả hai**: `--limit` bảo vệ phạm vi tác động, `-f` bảo vệ khả năng chịu tải.

### Thời điểm nào nên giảm forks?

| Tình huống | Hướng xử lý |
| --- | --- |
| Nhiều host dùng chung bastion hoặc VPN | Bắt đầu với `-f 1` hay `-f 2`, theo dõi kết nối và tăng sau khi xác nhận |
| Đích có CPU/RAM/IO yếu | Giới hạn số task tương tác đồng thời, quan sát tải |
| API hoặc hệ thống quản trị có rate limit | Kiểm tra giới hạn của API/plugin và giảm concurrency; có thể cần thiết kế throttling khác |
| Cài đặt gói hoặc restart dịch vụ trên cụm | Chỉ chọn nhóm nhỏ, đánh giá tác động; nếu cần rolling update có kiểm soát, viết playbook với `serial` |
| Chỉ cần đọc trạng thái trên vài máy lab | Có thể chọn forks lớn hơn nếu hạ tầng và chính sách cho phép |

Khi vận hành nhiều máy thật, hãy đo thực tế thay vì mặc định tăng `-f` sẽ luôn nhanh hơn. Lưu lượng SSH đồng thời có thể chạm chính sách giới hạn của bastion, DNS, firewall, SSH server hoặc hệ thống xác thực.

## 6. Kết hợp `become`, forks và giới hạn host

Ví dụ thực hành theo ba lớp an toàn:

**Bước 1: xác nhận tập host, chưa chạy tác vụ**

```bash
ansible -i inventory.ini web --list-hosts
ansible -i inventory.ini web -l web01 --list-hosts
```

**Bước 2: kiểm tra kết nối và quyền trên một máy**

```bash
ansible -i inventory.ini web -l web01 -m ansible.builtin.ping -f 1

ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -un" -b -K -f 1
```

**Bước 3: mở rộng kiểm tra quyền trong nhóm, giữ concurrency thấp**

```bash
ansible -i inventory.ini web -m ansible.builtin.command -a "id -un" -b -K -f 2
```

Nếu nhóm `web` có user kết nối, phiên bản Python, sudoers hoặc chính sách host key không đồng nhất, kết quả có thể khác nhau từng máy. Hãy xác định host thất bại và nguyên nhân trước khi chạy module thay đổi.

Lệnh thực tế sau khi phê duyệt thao tác và phạm vi:

```bash
ansible -i inventory.ini web -m ansible.builtin.apt -a "name=jq state=present" -b -K -f 2
```

Lệnh này chỉ phù hợp khi **mọi host nhóm web đều sử dụng APT**, đã được cấp quyền sửa gói và việc cài `jq` được phép trên toàn nhóm. Trong môi trường production, dùng playbook có kiểm soát nếu quy trình yêu cầu chạy từng lô, kiểm tra health, xử lý lỗi hoặc rollback.

## 7. Cấu hình nâng quyền trong inventory và playbook

Nếu một nhóm máy luôn cần thực thi một lớp tác vụ quản trị, có thể khai báo thông tin chuyển quyền tại group vars:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[web:vars]
ansible_become=true
ansible_become_method=sudo
ansible_become_user=root
```

Khi đó, các lệnh tới nhóm `web` sẽ sử dụng cấu hình `become` của inventory, ngay cả khi không ghi `-b` trên CLI. Cách này phù hợp với nhóm host chuyên biệt nhưng cần thận trọng: **cả tác vụ không cần nâng quyền cũng có thể được chạy với quyền cao**. Nên cân nhắc đặt become trong play/task cụ thể thay vì mặc định toàn nhóm.

Biến phổ biến:

| Biến inventory / play | Mục đích |
| --- | --- |
| `ansible_user` | User kết nối tới máy |
| `ansible_become` | Bật/tắt privilege escalation |
| `ansible_become_user` | User được chuyển sang |
| `ansible_become_method` | Phương thức như `sudo`, `su`, `runas` tùy nền tảng |
| `ansible_become_password` | Mật khẩu dùng cho become nếu cần; phải bảo vệ bằng cơ chế bí mật |

**Độ ưu tiên:** Các biến Ansible như `ansible_become` trong inventory có thể ghi đè các lựa chọn keyword/CLI. Vì vậy, khi thấy `--become-user` hoặc `-b` không cho kết quả dự kiến, hãy xem nguồn biến thực tế thay vì chỉ đọc câu lệnh. Không sử dụng biến mật khẩu ở dạng rõ trong tệp kiểm soát phiên bản.

Kiểm tra thông tin host đã được hợp nhất:

```bash
ansible-inventory -i inventory.ini --host web01
```

Với playbook, cấu hình trở nên rõ ràng theo từng tác vụ:

```yaml
---
- name: Kiểm tra và quản lý gói trên webservers
  hosts: web
  gather_facts: false

  tasks:
    - name: Kiểm tra danh tính đăng nhập
      ansible.builtin.command: id -un
      register: login_name
      changed_when: false

    - name: Cài jq bằng quyền quản trị
      ansible.builtin.apt:
        name: jq
        state: present
      become: true
```

Đối với các thay đổi cần chạy theo lô, playbook hỗ trợ `serial` theo số lượng/phần trăm host và `throttle` giới hạn đồng thời một task. Đây là những cơ chế khác với `-f` của Ansible CLI ad hoc. **Lệnh ad hoc không có keyword `serial` như playbook**; nếu cần đảm bảo số host bị tác động theo từng đợt và kiểm tra sức khỏe giữa các đợt, nên thiết kế playbook.

## 8. Xử lý sự cố khi nâng quyền hoặc chạy nhiều host

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| `Missing sudo password` | Máy đích yêu cầu mật khẩu sudo nhưng chưa cung cấp | Thử tương tác `-b -K`, hoặc cấu hình secret an toàn cho môi trường tự động |
| `sudo: a password is required` | Tài khoản không có sudo không mật khẩu hoặc policy yêu cầu nhập mật khẩu | Xác nhận quyền sudo với quản trị viên, cung cấp mật khẩu theo cơ chế được phê duyệt |
| `deploy is not in the sudoers file` | User SSH không được phép sudo | Yêu cầu cấu hình sudoers phù hợp; `-K` không cấp quyền |
| Kết quả `id -un` vẫn là `deploy` | `become` chưa bật hoặc biến khác ghi đè cấu hình | Kiểm tra `-b`, `ansible_become`, `--become-user` và hostvars |
| Có SSH nhưng `become` thất bại | Policy sudo, user đích hoặc phương thức nâng quyền sai | Thử ad hoc không become; sau đó bật become cho một host với `-vvv` |
| Khi tăng `-f` xuất hiện timeout hoặc `UNREACHABLE` | Bastion, SSH daemon, mạng hoặc API bị quá tải/giới hạn | Giảm forks, kiểm tra đường mạng, log và chính sách đồng thời trên host/bastion |
| Một vài host hoàn tất trước, kết quả hiển thị không theo thứ tự | Thời gian đáp ứng khác nhau khi nhiều worker chạy song song | Đánh giá kết quả theo tên host và trạng thái, không dựa vào thứ tự dòng |
| Chạy `-f 2` nhưng vẫn thay đổi mọi máy | `-f` không giới hạn tập host | Dùng `-l`/host pattern đúng và `--list-hosts` trước khi chạy |
| `--check` không dự báo thay đổi chính xác | Module không hỗ trợ đầy đủ check mode hoặc có bước phụ thuộc môi trường | Đọc tài liệu module, thử trong staging và đánh giá tác động thực |
| Dùng `--become-method su` nhưng lỗi tương tác | Method này có yêu cầu xác thực và chính sách riêng | Kiểm tra become plugin, phương thức và quyền của user đích |

Chuỗi xử lý khi nhiều host thất bại:

```bash
# 1. Xác nhận đúng host
ansible -i inventory.ini web --list-hosts

# 2. Thử kết nối không nâng quyền trên đúng 1 host
ansible -i inventory.ini web -l web01 -m ansible.builtin.ping -f 1

# 3. Thử chuyển quyền bằng tác vụ chỉ đọc
ansible -i inventory.ini web -l web01 -m ansible.builtin.command -a "id -u" -b -K -f 1 -vvv
```

Chỉ chia sẻ log `-vvv` trong phạm vi được phép vì có thể lộ hostname, user, đường dẫn và tham số môi trường. Nếu kết nối SSH đã thất bại, tăng quyền sudo không sửa được lỗi mạng; xử lý đúng tầng lỗi trước.

## 9. Thực hành: chọn quyền và concurrency phù hợp

Giả sử nhóm `web` có 12 máy: 2 máy thử nghiệm và 10 máy phục vụ hệ thống. Bạn được giao kiểm tra khả năng sudo và sau đó cài một gói được phê duyệt.

1. Tạo inventory minh họa tối thiểu cho ba host như phần 2; dùng IP và user thật của môi trường lab được cấp quyền.
2. Chạy `ansible -i inventory.ini web --list-hosts` rồi dùng `-l web01` để giữ phạm vi thử nghiệm chỉ một host.
3. Chạy `ansible.builtin.command -a "id -un"` không `-b`; ghi lại user. Chạy lại với `-b -K -f 1`; giải thích sự khác biệt giữa user SSH và user thực thi.
4. Chạy `ansible.builtin.ping` trên nhóm `web` với `-f 1` và `-f 2`. Quan sát số host được xử lý và phân biệt giới hạn forks với giới hạn host.
5. Với nhóm máy dùng APT và có quyền, chạy ví dụ `apt` bằng `--check --diff -l web01 -f 1 -b -K`. Chỉ thực thi thật khi quyền, mục tiêu và kết quả dự kiến đều được phê duyệt.
6. Giải thích vì sao không dùng `-f 20` chỉ để mong nhanh hơn khi mọi máy cùng đi qua một bastion; đề xuất quy trình rolling update bằng playbook nếu cần thay đổi dịch vụ.

**Tiêu chí hoàn thành:** bạn giải thích chính xác `-u` khác `-b`, `-k` khác `-K`, `-l` khác `-f`; chứng minh lệnh kiểm tra nâng quyền được thực thi dưới user mong muốn, và lựa chọn được giới hạn song song phù hợp với hạ tầng.

## Tài liệu tham khảo

- [Ansible — Ad hoc commands](https://docs.ansible.com/ansible/latest/command_guide/intro_adhoc.html): cách dùng lệnh `ansible` và module ad hoc.
- [Ansible — Ansible CLI](https://docs.ansible.com/ansible/latest/cli/ansible.html): `--become`, `--become-user`, `--ask-become-pass`, `--forks`, `--limit`.
- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): cơ chế nâng quyền và biến cấu hình.
- [Ansible — Controlling playbook execution: strategies](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): `forks`, `serial` và `throttle`.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn và cách kiểm tra thay đổi trước khi chạy.
