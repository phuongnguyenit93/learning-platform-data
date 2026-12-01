# Kiểm tra tương thích Python trên control node và managed node

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt Python dùng để **chạy Ansible trên control node** với Python dùng để **chạy module trên managed node**.
- Tra ma trận hỗ trợ Python theo đúng phiên bản `ansible-core`, thay vì giả định mọi Python 3 đều tương thích.
- Kiểm tra phiên bản và đường dẫn Python thực tế bằng lệnh hệ thống, `ansible --version`, `raw`, `ping` và `setup`.
- Hiểu cơ chế tự phát hiện trình thông dịch; cấu hình `ansible_python_interpreter` khi máy đích có nhiều bản Python.
- Xử lý các lỗi thường gặp trước khi triển khai playbook, roles, collections và các tác vụ quản lý cấu hình ở quy mô nhiều máy.

Bài học thuộc chương **Môi trường** của module Ansible. Một inventory có thể chứa nhiều máy Linux với bản phân phối và Python khác nhau. Khi điều khiển từ một control node, Ansible dùng kết nối (thường là SSH), truyền module đến managed node rồi yêu cầu Python ở máy đó thực thi module. Vì vậy, SSH kết nối thành công **chưa đủ** để kết luận playbook sẽ chạy được.

## 1. Python chạy ở đâu trong Ansible?

```text
Control node (máy chạy lệnh Ansible)
  ├── Python A: chạy ansible-core, plugin, phần xử lý playbook
  ├── Inventory, ansible.cfg, playbook, roles, collections
  └── SSH / connection plugin
                |
                v
Managed node Linux/Unix (máy cần cấu hình)
  ├── Python B: thực thi phần lớn Ansible module được gửi sang
  └── Hệ điều hành, package, service, file cần quản lý
```

| Đặc điểm | Control node | Managed node Linux/Unix |
| --- | --- | --- |
| Vai trò | Nơi chạy `ansible`, `ansible-playbook` và engine `ansible-core` | Nơi Ansible thực thi module để đọc hoặc thay đổi trạng thái |
| Có phải cài Ansible? | Có | Thông thường không |
| Có cần Python? | Có, phiên bản phải được `ansible-core` đang dùng hỗ trợ | Phần lớn module Python cần một Python tương thích |
| Kiểm tra đầu tiên | `ansible --version` | `raw` để dò Python ngay cả khi module Python chưa chạy được |
| Kiểm tra đầy đủ | Phiên bản Ansible, Python, môi trường cài đặt | `ping`, `setup` và đường dẫn Python mà Ansible thực sự dùng |

**Ngoại lệ quan trọng:** Nhiều thao tác với thiết bị mạng thực thi logic trên control node, không đòi hỏi cài Python trên thiết bị. Máy đích Windows qua WinRM/PowerShell cũng có cơ chế module riêng; không áp dụng nguyên xi các lệnh kiểm tra Python cho Linux. Với Windows, sử dụng các module như `ansible.windows.win_ping`; với thiết bị mạng, xem module và loại kết nối dành riêng cho network.

Sự khác biệt này giúp tránh một hiểu nhầm phổ biến: **Python trên máy đang gõ lệnh Ansible và Python trên máy từ xa là hai môi trường độc lập.** Nâng cấp Python trên control node không tự nâng cấp Python trên các máy trong inventory.

## 2. Đối chiếu phiên bản Python được hỗ trợ

Mức hỗ trợ phụ thuộc **phiên bản `ansible-core`**, không chỉ tên gói `ansible`. Ví dụ ma trận sau dựa trên tài liệu phát hành chính thức, cập nhật đến **tháng 12/2026**:

| `ansible-core` | Python trên control node | Python trên managed node dùng module Python |
| --- | --- | --- |
| 2.20 | 3.12–3.14 | 3.9–3.14 |
| 2.21 | 3.12–3.14 | 3.9–3.14 |
| 2.22 | 3.13–3.15 | 3.9–3.15 |

Ví dụ, nếu control node đang dùng **Python 3.12** thì phù hợp với `ansible-core 2.21`, nhưng **không nằm trong phạm vi hỗ trợ của 2.22**. Ngược lại, một managed node Linux dùng Python 3.10 vẫn nằm trong dải Python mục tiêu của `ansible-core 2.22`. Điều đó không có nghĩa tất cả collection bên thứ ba hoặc thư viện Python bổ sung đều hỗ trợ Python 3.10: từng module có thể đặt ra yêu cầu riêng.

Ma trận là **dải phiên bản được hỗ trợ**, không phải bảo đảm mọi tổ hợp hệ điều hành, package, module đều hoạt động. Khi cập nhật Ansible, luôn xem lại bảng hỗ trợ và ghi chú thay đổi của bản sẽ cài. Các phiên bản cũ có ma trận khác; Python 2 không còn nằm trong dải hỗ trợ của các bản `ansible-core` mới nêu trên.

Nguồn: [Ansible — Releases and maintenance / support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html).

## 3. Kiểm tra control node

Trên Linux/macOS hoặc môi trường thực thi Ansible, chạy:

```bash
ansible --version
python3 --version
command -v python3
python3 -m pip --version
```

Phần đầu ra của `ansible --version` thường cho biết:

- Phiên bản `ansible-core`.
- Vị trí cấu hình `ansible.cfg` đang được dùng.
- Đường dẫn module/collection, vị trí tệp thực thi Ansible.
- **Python version** và **Python executable** chạy chính Ansible.

Đọc **Python version** trong `ansible --version` làm căn cứ chính để kiểm tra control node. Lệnh `python3 --version` chỉ cho biết Python được shell tìm thấy với tên `python3`; hai Python này có thể khác nhau nếu Ansible được cài bằng virtual environment, pipx hoặc trình quản lý gói hệ điều hành.

Ví dụ một kết quả giả định:

```text
ansible [core 2.22.x]
  ...
  python version = 3.13.x (...) (/opt/ansible/.venv/bin/python)
```

Đối chiếu với ma trận: Python 3.13 phù hợp với `ansible-core 2.22` trên control node.

### Cô lập Python cho Ansible

Nếu cần tạo môi trường cho `ansible-core 2.22` và hệ thống đã có Python 3.13 tương thích:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install 'ansible-core==2.22.*'
ansible --version
```

Đoạn lệnh trên dành cho shell POSIX và mang tính minh họa; chọn phiên bản `ansible-core` phù hợp với chính sách vận hành của dự án. Virtual environment giúp giữ Python và thư viện của bộ công cụ Ansible ổn định, tránh xung đột với package hệ thống. Trên Windows, Ansible không hỗ trợ chạy trực tiếp như một control node Windows thông thường; dùng môi trường Linux phù hợp.

**Dấu hiệu cần xử lý:** Nếu `ansible --version` không chạy được hoặc Python hiện ra ngoài dải hỗ trợ, cần sửa môi trường thực thi Ansible trước khi chẩn đoán các managed node.

## 4. Kiểm tra Python trên managed node Linux

Giả sử có inventory `inventory.ini` sau (IP thuộc dải dành cho tài liệu minh họa):

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy
db01  ansible_host=192.0.2.11 ansible_user=deploy
```

Các lệnh dưới đây giả định bạn đã có tài khoản và khóa SSH phù hợp. Nên chạy với một nhóm thử nghiệm trước khi áp dụng cho toàn bộ inventory.

### Bước 1 — Dò Python bằng `raw`

```bash
ansible -i inventory.ini linux \
  -m ansible.builtin.raw \
  -a "command -v python3; python3 --version"

ansible -i inventory.ini linux \
  -m ansible.builtin.raw \
  -a "python3 -c 'import sys; print(sys.executable, sys.version.split()[0])'"
```

`raw` gửi lệnh tới shell từ xa và **không cần Python trên managed node**. Vì vậy đây là công cụ thích hợp để khảo sát máy mới cài, máy tối giản hoặc máy đang gặp lỗi Python. Nếu `python3` không tồn tại, câu lệnh có thể báo `command not found` hoặc mã thoát khác 0; đó là thông tin chẩn đoán, không phải lý do để giả định SSH hỏng.

Lệnh `python3 --version` cho biết Python được shell tìm thấy. Nếu máy có nhiều bản Python, cần kiểm tra từng đường dẫn dự kiến, chẳng hạn:

```bash
ansible -i inventory.ini db01 \
  -m ansible.builtin.raw \
  -a "/usr/bin/python3 --version; /usr/local/bin/python3 --version"
```

Một đường dẫn không tồn tại có thể tạo lỗi riêng trong đầu ra. Không nên cố định `/usr/bin/python3` cho cả nhóm khi các máy dùng nhiều bản phân phối hoặc cài Python ở vị trí khác nhau.

### Bước 2 — Xác minh Ansible thực thi được module

```bash
ansible -i inventory.ini linux -m ansible.builtin.ping
```

Kết quả mong đợi ở host hoạt động tốt có trường:

```json
{
  "changed": false,
  "ping": "pong"
}
```

Đây là module kiểm tra kết nối **và khả năng thực thi Python trên managed node**; `pong` không phải gói tin ICMP. Nếu `raw` thành công mà `ping` thất bại, có thể Python đang thiếu, sai đường dẫn, không được bản Ansible hỗ trợ hoặc gặp lỗi module trên máy từ xa. `ping` thành công là bước kiểm tra cơ bản, chưa thay thế kiểm thử các collection và module cụ thể của dự án.

### Bước 3 — Đọc Python mà Ansible thực sự chọn

```bash
ansible -i inventory.ini linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_python*'
```

Thông tin thu được thường gồm các fact về đường dẫn trình thông dịch và phiên bản Python (chẳng hạn `ansible_python.executable` và `ansible_python_version` trong cấu trúc hiển thị của module). Trong playbook, ưu tiên truy cập qua `ansible_facts['python']` thay vì phụ thuộc vào các biến fact được đưa trực tiếp ra namespace.

Nếu `raw` thấy `/usr/local/bin/python3` phiên bản 3.13 nhưng `setup` ghi nhận `/usr/bin/python3` phiên bản 3.9, điều đó có thể hoàn toàn hợp lệ: **Ansible chọn trình thông dịch theo cơ chế discovery hoặc cấu hình**, không bắt buộc dùng đúng `python3` từ `PATH` của shell tương tác.

Tài liệu: [`ansible.builtin.ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html), [`ansible.builtin.setup`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html).

## 5. Interpreter discovery và cấu hình đường dẫn

Mặc định, Ansible cố tìm một Python thích hợp khi lần đầu thực thi module Python cho từng host. Chế độ cấu hình phổ biến là `auto`. Cơ chế này thuận tiện với inventory không đồng nhất, nhưng kết quả có thể đổi nếu một bản Python khác được cài bổ sung.

Để chỉ định Python cho **một host**, có thể thêm biến trong inventory:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy
db01  ansible_host=192.0.2.11 ansible_user=deploy ansible_python_interpreter=/usr/bin/python3.11
```

Hoặc đặt riêng vào `host_vars/db01.yml`:

```yaml
ansible_python_interpreter: /usr/bin/python3.11
```

Đây là hai **cách thay thế nhau** để cấu hình cùng biến; khi áp dụng thực tế, chọn một nơi quản lý rõ ràng. Không chỉ định đường dẫn chưa kiểm chứng: Ansible sẽ cố chạy đúng tệp đó và thất bại nếu tệp không tồn tại hoặc Python không tương thích.

Có thể để Ansible tự dò ở cấp cấu hình chung:

```ini
# ansible.cfg
[defaults]
interpreter_python = auto
```

Phân biệt:

- `interpreter_python` trong `ansible.cfg` đặt cách chọn trình thông dịch mặc định ở phía máy đích.
- `ansible_python_interpreter` là biến inventory/host/group để chỉ định trình thông dịch cho máy đích cụ thể.
- Cả hai **không thay đổi** Python đang dùng để chạy `ansible-core` trên control node.
- Các chế độ cũ `auto_legacy` và `auto_legacy_silent` đã bị loại bỏ từ `ansible-core 2.21`; không đưa chúng vào cấu hình mới.

Khi vận hành nhiều máy, có thể dùng discovery cho hệ thống đồng nhất, và ghim đường dẫn cho host đặc biệt sau khi đã kiểm tra thực tế. Luôn chạy lại `ping`/`setup` sau thay đổi.

Tham khảo: [Interpreter discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html).

## 6. Kiểm tra tự động trong playbook

Khi tất cả host đã có Python đủ để chạy `setup`, có thể ghi nhận đường dẫn và kiểm tra phiên bản trước các tác vụ cấu hình:

```yaml
---
- name: Xac minh Python tren cac may Linux
  hosts: linux
  gather_facts: true

  tasks:
    - name: Hien thi Python ma Ansible su dung tren managed node
      ansible.builtin.debug:
        msg:
          - "Interpreter: {{ ansible_facts['python']['executable'] }}"
          - "Python: {{ ansible_facts['python']['version']['major'] }}.{{ ansible_facts['python']['version']['minor'] }}"

    - name: Yeu cau Python nam trong dai ho tro cua ansible-core 2.22
      ansible.builtin.assert:
        that:
          - ansible_facts['python']['version']['major'] == 3
          - ansible_facts['python']['version']['minor'] >= 9
          - ansible_facts['python']['version']['minor'] <= 15
        fail_msg: "Python tren managed node khong nam trong dai 3.9-3.15."
        success_msg: "Python tren managed node nam trong dai ho tro."
```

Chạy thử:

```bash
ansible-playbook -i inventory.ini check-python.yml
```

Trong ví dụ này, ngưỡng **3.9–3.15** gắn với `ansible-core 2.22`; nếu dự án dùng bản khác phải thay điều kiện cho đúng. Kiểm tra dải số không chứng minh mọi collection đều chạy được: hãy kiểm tra thêm yêu cầu Python của collection, thư viện và tác vụ thực tế.

**Giới hạn của bước `assert`:** `gather_facts: true` chạy trước các task. Nếu managed node chưa có Python phù hợp khiến `setup` lỗi, playbook sẽ dừng **trước khi** tới `assert`. Vì vậy, quy trình kiểm tra chuẩn là `raw` → sửa hoặc chọn Python → `ping`/`setup` → kiểm tra điều kiện và chạy playbook.

## 7. Xử lý trường hợp thường gặp

| Triệu chứng | Cách hiểu | Hướng xử lý |
| --- | --- | --- |
| `ansible --version` không chạy; Python trên control node ngoài dải hỗ trợ | Lỗi môi trường chạy Ansible | Chọn bản Python tương thích, thiết lập lại virtual environment và cài đúng `ansible-core` |
| Host trả `UNREACHABLE` | Chưa thiết lập được kết nối; chưa thể kết luận về Python | Kiểm tra DNS/IP, port, tài khoản, SSH, khóa và `ansible_connection` |
| `raw` được nhưng `ping` báo `/usr/bin/python: not found` hoặc tương tự | Ansible đang trỏ tới trình thông dịch không tồn tại | Dò đường dẫn bằng `raw`, rồi cấu hình `ansible_python_interpreter` đúng giá trị |
| `raw` thấy Python 3.8; dùng `ansible-core 2.22` | Python trên Linux ngoài dải mục tiêu 3.9–3.15 | Cài Python phù hợp trên host, kiểm tra tác động hệ điều hành, chọn đường dẫn mới và kiểm thử lại |
| `ping` được nhưng một module chuyên dụng lỗi `ModuleNotFoundError` | Thiếu thư viện Python mà module/collection yêu cầu trong trình thông dịch được chọn | Đọc yêu cầu của module, cài dependency vào đúng môi trường Python, thử lại tác vụ |
| Máy có cả `/usr/bin/python3` và `/opt/python/bin/python3`; kết quả khác nhau | Discovery chọn trình thông dịch khác shell tương tác | Xem fact `python.executable`, xác định bản hợp lệ và ghim đường dẫn nếu cần |
| `raw` chạy được nhưng `setup` lỗi ngay đầu playbook | Fact gathering cần module Python | Bootstrap Python hoặc điều chỉnh interpreter trước, rồi mới bật fact gathering |

### Máy Linux tối giản chưa cài Python

Với máy Debian/Ubuntu trong một nhóm thử nghiệm, nếu chưa cài Python và đã xác minh có `apt-get` cùng quyền phù hợp, có thể bootstrap một lần:

```bash
ansible -i inventory.ini bootstrap_debian -b \
  -m ansible.builtin.raw \
  -a 'test -x /usr/bin/python3 || (apt-get update && apt-get install -y python3)'
```

Đây là **ví dụ dành riêng cho hệ Debian/Ubuntu**; Fedora/RHEL, Alpine và hệ khác cần trình quản lý gói và cú pháp tương ứng. Nếu cài từ kho hệ điều hành, hãy xác nhận phiên bản Python được cài **có thuộc dải hỗ trợ của `ansible-core` đang dùng**. `raw` không hỗ trợ check mode và không cung cấp thay đổi dự đoán như module quản lý package; sau khi bootstrap hãy chuyển sang các module Ansible thông thường.

Nếu làm việc trong playbook có bước bootstrap bằng `raw`, đặt `gather_facts: false` lúc đầu để tránh gọi `setup` trước khi Python sẵn sàng; sau đó mới gọi `ansible.builtin.setup`. Việc cài thêm Python không nên tùy tiện thay trình thông dịch hệ thống đang được các công cụ OS phụ thuộc.

Tài liệu: [`ansible.builtin.raw`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html).

## 8. Bài thực hành và tiêu chí hoàn thành

Giả sử một inventory có ba máy Linux:

| Host | Python tìm thấy bằng `raw` | Yêu cầu với `ansible-core 2.22` | Hành động |
| --- | --- | --- | --- |
| `web01` | `/usr/bin/python3.13` | Nằm trong dải hỗ trợ | Kiểm tra `ping` và `setup` |
| `db01` | `/usr/bin/python3.11` và `/opt/python3.13/bin/python3` | Cả hai nằm trong dải hỗ trợ | Xác minh interpreter thực tế Ansible đang chọn; ghim đường dẫn nếu có yêu cầu môi trường |
| `legacy01` | `/usr/bin/python3.8` | Ngoài dải hỗ trợ của bản này | Lên kế hoạch cài Python được hỗ trợ; kiểm tra lại trước khi triển khai |

Để hoàn thành bài thực hành, hãy tạo inventory thử nghiệm phù hợp với máy mình được phép quản lý và thực hiện theo thứ tự: (1) ghi lại bản `ansible-core` cùng Python của control node; (2) dùng `raw` ghi nhận Python trên từng host; (3) chạy `ping` và `setup`; (4) xác nhận interpreter được Ansible chọn; (5) chạy playbook kiểm tra ở mục 6. Ghi lại các bằng chứng đầu ra để dùng khi cập nhật hoặc khắc phục lỗi môi trường sau này.

Tự kiểm tra:

1. Vì sao `python3 --version` trên control node chưa đủ xác định Python mà `ansible-core` dùng?
2. Trong trường hợp nào `raw` chạy được nhưng `ping` thất bại?
3. Khi có nhiều Python trên managed node, bạn xác nhận chính xác bản đang dùng bằng cách nào?
4. Vì sao một host có Python được `ansible-core` hỗ trợ vẫn có thể gặp lỗi với một collection?
5. Với managed node Windows hoặc thiết bị mạng, điều gì thay đổi so với quy trình kiểm tra Python trên Linux?

**Ghi nhớ:** Quyết định tương thích cần dựa trên ba thông tin: **phiên bản `ansible-core`**, **Python thật sự chạy Ansible trên control node**, và **Python được chọn để chạy module trên từng managed node Linux**. Sau khi xác minh ba thông tin này, những bài tiếp theo về inventory, kết nối, playbook và module sẽ dễ chẩn đoán hơn.

## Tài liệu tham khảo

- [Ansible: Releases and maintenance — Python support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible: Installing Ansible](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html)
- [Ansible: Interpreter discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html)
- [Ansible: `ping` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible: `setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible: `raw` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html)

