# Chọn Python interpreter và xử lý máy chưa có Python trong Ansible

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao nhiều module Ansible cần Python trên **managed node** và phân biệt Python trên máy điều khiển với Python trên máy được quản lý.
- Hiểu cơ chế **interpreter discovery** và biết khi nào nên để Ansible tự tìm Python, khi nào cần đặt `ansible_python_interpreter`.
- Xác định đường dẫn Python phù hợp cho từng nhóm máy, kiểm tra bằng lệnh Ansible và nhận biết các lỗi do sai phiên bản, sai đường dẫn hoặc thiếu thư viện.
- Bootstrap máy Linux tối giản chưa có Python bằng `ansible.builtin.raw`, sau đó mới thu thập facts và chạy các module thông thường.
- Thiết kế quy trình khởi tạo có thể lặp lại, có giới hạn phạm vi và kiểm tra thay đổi trước khi áp dụng nhiều máy trong DevOps.

## 1. Python nằm ở đâu trong mô hình kết nối Ansible?

Ansible giúp tự động hóa cấu hình hạ tầng qua inventory, kết nối, playbook, module và biến Jinja2. Trong một triển khai Linux phổ biến, control node chạy Ansible và kết nối đến managed node qua SSH. Sau khi kết nối, nhiều **module Python** cần được thực thi bằng một Python interpreter có sẵn trên máy đích.

```mermaid
flowchart LR
    A["Control node\nAnsible + Python"] -->|"SSH"| B["Managed node\nPython interpreter"]
    B --> C["Module Python: setup, apt, copy, ..."]
    A -->|"SSH + raw"| D["Managed node tối giản\nChưa có Python"]
    D --> E["Shell/apt-get cài Python"]
    E --> B
```

Có **hai môi trường Python cần phân biệt**:

| Môi trường | Python dùng làm gì? | Nơi cấu hình/kiểm tra |
| --- | --- | --- |
| **Control node** | Chạy `ansible-core`, các plugin và công cụ trên máy điều khiển | Môi trường cài Ansible, `ansible --version`, `python3 --version` |
| **Managed node Linux/Unix** | Chạy nhiều module Ansible được gửi tới hoặc thực thi trên máy đích | Interpreter được tự phát hiện hoặc chỉ định bằng `ansible_python_interpreter` |

Ví dụ, máy điều khiển có Python trong virtual environment tại `/opt/ansible-venv/bin/python`, còn máy Ubuntu đích có Python tại `/usr/bin/python3`. Hai đường dẫn này hoàn toàn có thể khác nhau. Đặt interpreter cho managed node **không thay đổi Python đang chạy tiến trình Ansible trên control node**.

**Không phải mọi kiểu kết nối đều cần Python trên máy đích.** Các tác vụ `ansible.builtin.raw` có thể gửi lệnh trực tiếp qua kết nối shell mà không cần runtime Python cho module. Nhiều mô hình quản lý thiết bị mạng qua `network_cli`/`httpapi` hay máy Windows qua WinRM/PSRP có cơ chế thực thi khác. Bài này tập trung vào máy Linux/Unix được quản lý qua SSH với các module Python thông thường.

## 2. Interpreter discovery là gì?

Khi bắt đầu chạy một module cần Python trên managed node, Ansible có thể **tự xác định interpreter phù hợp** dựa trên thông tin hệ điều hành và các đường dẫn có sẵn. Cơ chế này gọi là **interpreter discovery**. Cách hoạt động và các đường dẫn ưu tiên có thể thay đổi theo phiên bản `ansible-core`; vì vậy không nên mặc định tất cả hệ thống luôn dùng `/usr/bin/python` hoặc `/usr/bin/python3`.

Với chế độ tự phát hiện (`auto`), luồng khái quát là:

1. Ansible kết nối tới máy đích qua transport đã chọn.
2. Khi module Python đầu tiên cần chạy, Ansible kiểm tra các interpreter phù hợp có thể sử dụng.
3. Ansible chọn một đường dẫn, dùng nó để thực thi module và có thể ghi nhận đường dẫn đã phát hiện trong facts của phiên chạy.
4. Nếu không có interpreter đáp ứng yêu cầu hoặc interpreter không chạy được, module có thể thất bại dù SSH vẫn kết nối thành công.

Đây là một cơ chế tiện lợi, **không bảo đảm** rằng interpreter được tìm thấy tương thích với mọi phiên bản `ansible-core`, đáp ứng các dependency của mọi module hoặc là interpreter mà ứng dụng của bạn mong muốn.

### 2.1. Ba cách thiết lập thường gặp

**Cách A — Để Ansible tự chọn:** không đặt `ansible_python_interpreter` trong inventory khi các máy dùng môi trường tiêu chuẩn và cơ chế discovery hoạt động ổn định. Đây thường là điểm khởi đầu đơn giản nhất.

**Cách B — Cố định interpreter theo host hoặc nhóm:**

```ini
[ubuntu_web]
web01 ansible_host=192.0.2.21 ansible_user=deploy
web02 ansible_host=192.0.2.22 ansible_user=deploy

[ubuntu_web:vars]
ansible_python_interpreter=/usr/bin/python3
```

Lúc này Ansible dùng đường dẫn đã khai báo cho các host trong nhóm; **không tự tìm đường dẫn thay thế** cho chúng nếu đường dẫn đó không tồn tại. Cấu hình này phù hợp khi các máy đã được chuẩn hóa và bạn biết chắc Python nằm ở đâu.

**Cách C — Đặt chế độ discovery trong cấu hình Ansible:**

```ini
# ansible.cfg
[defaults]
interpreter_python = auto
```

`interpreter_python` là thiết lập cấp cấu hình; `ansible_python_interpreter` là biến cho managed node. Biến chỉ định đường dẫn rõ ràng trên host/nhóm là cách phổ biến để kiểm soát interpreter cho những máy ngoại lệ. Khi kiểm tra một lỗi, hãy xem cả cấu hình đang có hiệu lực và nguồn biến đang áp dụng; Ansible có hệ thống ưu tiên giữa config, biến inventory, play vars và các nguồn khác.

### 2.2. Trường hợp nào nên tự phát hiện, trường hợp nào nên cố định?

| Bối cảnh | Gợi ý | Lý do |
| --- | --- | --- |
| Nhóm Ubuntu/Debian/RHEL thông thường, Python đã có | Bắt đầu với discovery | Giảm cấu hình lặp lại, thích ứng một số khác biệt hệ điều hành |
| Môi trường có Python cài ở vị trí đặc thù | Cố định interpreter cho nhóm/host | Đảm bảo module dùng đúng runtime đã kiểm thử |
| Máy tối giản vừa tạo, chưa có Python | Bootstrap bằng `raw` trước | Các module Python chưa chạy được để tự cài Python |
| Nhiều phiên bản Python đồng thời | Chọn rõ interpreter tương thích với `ansible-core` | Tránh vô tình chạy Python quá cũ hoặc phiên bản thiếu thư viện |
| Máy Windows hoặc thiết bị mạng dùng kết nối chuyên biệt | Dựa vào tài liệu của connection/module tương ứng | Không áp dụng máy móc yêu cầu Python kiểu SSH/Linux |

Một nguyên tắc hữu ích: **chọn Python dành cho việc chạy Ansible module**, không tự động chọn interpreter chỉ vì ứng dụng của máy đang dùng Python đó. Chẳng hạn, ứng dụng có thể dùng virtualenv riêng; module `ansible.builtin.apt` thường phù hợp hơn với Python hệ thống và các thư viện quản lý gói của hệ điều hành.

## 3. Chẩn đoán trước khi chỉnh interpreter

Trước tiên cần phân biệt lỗi **kết nối SSH**, lỗi **Python interpreter** và lỗi **quyền hoặc dependency module**. Những nguyên nhân này xảy ra ở các bước khác nhau.

Ví dụ tạo inventory thử nghiệm `inventory.ini`:

```ini
[linux]
node01 ansible_host=192.0.2.31 ansible_user=deploy
```

Địa chỉ `192.0.2.31` thuộc dải dùng cho tài liệu, cần thay bằng địa chỉ host thực tế. Tài khoản phải được cấu hình SSH hợp lệ, tốt nhất dùng khóa SSH và xác minh host key. Khi chạy task cần `sudo`, phải chuẩn bị quyền nâng cao riêng.

Từ control node:

```bash
# Xem bản Ansible và Python đang chạy Ansible trên control node
ansible --version

# Xem inventory đã chọn đúng máy hay chưa
ansible-inventory -i inventory.ini --graph

# Kiểm tra Python thông qua một lệnh shell từ xa;
# raw không phụ thuộc vào Python của managed node
ansible -i inventory.ini linux \
  -m ansible.builtin.raw \
  -a 'command -v python3 || echo PYTHON3_NOT_FOUND'

# Kiểm tra module Python thực sự có thực thi được không
ansible -i inventory.ini linux -m ansible.builtin.ping
```

`ansible.builtin.ping` không phải ICMP ping. Với managed node Linux, nó kiểm tra khả năng kết nối và thực thi module Ansible dựa trên Python. Vì vậy kết quả `pong` có ý nghĩa khác với việc hệ điều hành trả lời lệnh `ping` mạng thông thường. Ngược lại, việc `raw` chạy được chỉ chứng tỏ SSH và shell đủ dùng cho lệnh đó, **không chứng minh Python module đã sẵn sàng**.

Nếu cần xem đường dẫn runtime thực tế mà module đang dùng, thực hiện một playbook nhỏ `inspect-python.yml` trên máy **đã chạy được module Python**:

```yaml
---
- name: Kiểm tra runtime Python trên managed node
  hosts: linux
  gather_facts: true
  tasks:
    - name: Hiển thị đường dẫn Python từ facts
      ansible.builtin.debug:
        msg: "Python trên {{ inventory_hostname }}: {{ ansible_facts['python']['executable'] }}"
```

```bash
ansible-playbook -i inventory.ini inspect-python.yml
```

Nếu Ansible đang dùng discovery, bạn cũng có thể thấy fact `discovered_interpreter_python` trong một số kết quả. Khi đã ép đường dẫn bằng `ansible_python_interpreter`, fact discovery có thể không xuất hiện; dùng `ansible_facts['python']['executable']` hoặc kiểm tra tiến trình/module để xác nhận interpreter đang chạy thực tế. Không dùng fact discovery như điều kiện bắt buộc trong playbook portable.

## 4. Bài toán khởi tạo máy chưa có Python

Máy Linux mới tạo từ ảnh tối giản có thể chưa cài Python. Một playbook thông thường dùng `gather_facts: true` sẽ cố gọi module `setup` khi bắt đầu. Nếu chưa có interpreter, lỗi xảy ra **trước khi** tới task cài Python.

Ví dụ sai về thứ tự đối với máy chưa có Python:

```yaml
---
- name: Cố cài Python trên máy tối giản
  hosts: new_nodes
  gather_facts: true  # setup có thể thất bại ngay ở bước này
  tasks:
    - name: Cài Python qua apt
      ansible.builtin.apt:
        name: python3
        state: present
```

Task `apt` cũng là một module cần Python. Chỉ chuyển `gather_facts` thành `false` chưa đủ nếu task đầu tiên vẫn sử dụng module Python. Cần dùng một bước **bootstrap** mà máy đích có thể chạy bằng shell và trình quản lý gói sẵn có.

Thứ tự phù hợp:

```mermaid
flowchart TD
    A["SSH tới máy tối giản"] --> B["gather_facts: false"]
    B --> C["raw: kiểm tra /usr/bin/python3"]
    C --> D{"Đã có Python?"}
    D -->|"Chưa"| E["raw: cài python3 qua apt-get"]
    D -->|"Có"| F["Không cài lại"]
    E --> G["Chạy setup sau bootstrap"]
    F --> G
    G --> H["Chạy apt/copy/service và các role khác"]
```

### 4.1. Giả định của ví dụ

Ví dụ sau dành cho máy **Ubuntu/Debian** có các điều kiện:

- SSH truy cập được và có shell tương thích POSIX.
- Máy có `apt-get`, truy cập được kho gói phù hợp và có thể cài gói `python3`.
- Tài khoản kết nối có quyền nâng cao (`sudo`) hoặc đã dùng tài khoản quản trị với phương thức become được thiết lập phù hợp.
- Phiên bản Python trong kho gói đáp ứng mức tối thiểu mà phiên bản `ansible-core` của bạn hỗ trợ.

Mọi giả định đều cần được xác nhận với image và hệ điều hành thực tế. Nếu máy chưa có `sudo`, không thể chỉ bật `become: true` rồi mong lệnh `raw` tự có quyền root. Trong môi trường khởi tạo được cấp phép, cần chọn tài khoản và phương thức nâng quyền tương ứng.

### 4.2. Inventory cho nhóm máy mới

Tạo `bootstrap.ini`:

```ini
[new_nodes]
node-new-01 ansible_host=192.0.2.41 ansible_user=deploy
node-new-02 ansible_host=192.0.2.42 ansible_user=deploy

[new_nodes:vars]
ansible_python_interpreter=/usr/bin/python3
```

Đường dẫn được cố định để các module chạy sau bootstrap dùng đúng Python hệ thống đã chuẩn bị. Việc chỉ định đường dẫn **không làm lệnh `raw` phụ thuộc Python**; `raw` vẫn hoạt động khi `/usr/bin/python3` chưa tồn tại. Nếu không muốn cố định interpreter, có thể bỏ dòng biến và để discovery thực hiện sau bước bootstrap.

### 4.3. Playbook bootstrap trước khi thu thập facts

Tạo `bootstrap-python.yml`:

```yaml
---
- name: Chuẩn bị Python trên máy Ubuntu/Debian mới
  hosts: new_nodes
  gather_facts: false
  become: true
  serial: 1

  tasks:
    - name: Cài Python 3 nếu đường dẫn chuẩn chưa tồn tại
      ansible.builtin.raw: |
        if test -x /usr/bin/python3; then
          echo PYTHON_ALREADY_PRESENT
        else
          apt-get update &&
          DEBIAN_FRONTEND=noninteractive apt-get install -y python3 &&
          echo PYTHON_BOOTSTRAPPED
        fi
      register: python_bootstrap
      changed_when: "'PYTHON_BOOTSTRAPPED' in python_bootstrap.stdout"

    - name: Thu thập facts sau khi Python đã sẵn sàng
      ansible.builtin.setup:

    - name: Xác nhận Python đang sử dụng
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} dùng {{ ansible_facts['python']['executable'] }}"

    - name: Xác minh khả năng chạy module Python
      ansible.builtin.ping:
```

Điểm quan trọng của thứ tự thực hiện:

1. `gather_facts: false` ngăn Ansible gọi `setup` ngay khi bắt đầu play, lúc Python có thể chưa được cài.
2. `ansible.builtin.raw` gửi đoạn shell chạy trực tiếp trên host; việc thực thi lệnh shell này không đòi hỏi Python cho module trên managed node.
3. `test -x /usr/bin/python3` là điều kiện tránh chạy lại lệnh cài đặt khi đường dẫn interpreter đã tồn tại. Cách kiểm tra này chỉ kiểm tra file có thể thực thi, **chưa kiểm tra phiên bản và khả năng tương thích**.
4. Dòng `echo PYTHON_BOOTSTRAPPED` chỉ chạy sau khi chuỗi cài đặt thành công; `changed_when` giúp lần đầu báo `changed` và lần sau thường báo `ok`. Nếu `apt-get update`/`install` lỗi, task `raw` sẽ trả về mã lỗi và play cần được xử lý như thất bại.
5. Chỉ sau bước bootstrap mới gọi `setup` và `ping`. Đây là các module Python thực sự để xác minh môi trường đã sẵn sàng.
6. `serial: 1` lần lượt xử lý từng host, giúp theo dõi lỗi và giới hạn phạm vi ảnh hưởng khi thao tác nhiều máy. Bạn có thể điều chỉnh batch sau khi đã kiểm thử quy trình.

**Lưu ý về idempotence:** bước `raw` chỉ ước lượng thay đổi từ marker `PYTHON_BOOTSTRAPPED`; nó không tự bảo đảm mọi tác dụng phụ của `apt-get` đều được Ansible hiểu. Trong dự án thực tế, nên có kiểm tra phiên bản Python và tình trạng kho gói riêng, nhất là khi image không đồng nhất.

### 4.4. Cách chạy và kiểm tra kết quả

Từ thư mục chứa hai tệp trên:

```bash
# Xác nhận đúng nhóm máy trước khi tác động
ansible-inventory -i bootstrap.ini --graph

# Kiểm tra cú pháp mà không kết nối tới host
ansible-playbook -i bootstrap.ini bootstrap-python.yml --syntax-check

# Xem chính xác những host sẽ được chạy
ansible-playbook -i bootstrap.ini bootstrap-python.yml --list-hosts

# Chạy thật trên một host mới trước
ansible-playbook -i bootstrap.ini bootstrap-python.yml --limit node-new-01

# Sau khi xác minh, chạy lại để quan sát trạng thái không đổi
ansible-playbook -i bootstrap.ini bootstrap-python.yml --limit node-new-01
```

Nếu bạn dùng tài khoản cần nhập mật khẩu `sudo`, phương thức tương tác có thể yêu cầu tùy chọn `--ask-become-pass`, tùy cách cấp quyền thực tế. Với CI/CD, cần thiết kế quyền và cách cấp bí mật phù hợp thay vì nhập mật khẩu thủ công.

Khi đã bootstrap thành công, có thể tiếp tục áp dụng playbook quản lý cấu hình bình thường (cài gói, quản lý file, khởi chạy service) trên các host này. Trong ví dụ, Python hệ thống là tiền đề để dùng các module như `ansible.builtin.apt`, `ansible.builtin.copy` và `ansible.builtin.service`.

### 4.5. Giới hạn của check mode khi máy chưa có Python

`ansible.builtin.raw` không hỗ trợ mô phỏng đầy đủ ở check mode và thường bị bỏ qua khi chạy với `--check`. Do đó, nếu chạy `bootstrap-python.yml --check` trên máy *thực sự chưa có Python*, bước cài đặt có thể không được thực hiện, trong khi task `setup` phía sau lại cần Python và thất bại.

Điều này không có nghĩa playbook bootstrap sai; nó phản ánh một phụ thuộc không thể tạo trong chế độ mô phỏng. Để vận hành an toàn, hãy kiểm tra cú pháp, xác nhận máy đích, thực thi trên host thử nghiệm được phép quản lý, kiểm tra kết quả và sau đó mới mở rộng phạm vi. **Không coi `--check` là cơ chế cài thử Python rồi hoàn tác.**

## 5. Xử lý Ubuntu, RHEL và Alpine khác nhau thế nào?

Không có lệnh cài Python dùng chung cho mọi bản phân phối Linux. Trước khi chạy bước bootstrap, hãy biết rõ loại image, package manager và phương pháp nâng quyền. Một số lựa chọn tham khảo:

| Hệ điều hành đích | Lệnh shell cài Python 3 thông thường | Điều cần xác minh |
| --- | --- | --- |
| Ubuntu/Debian | `apt-get update && apt-get install -y python3` | Kho APT, DNS/network, quyền root, phiên bản Python trong repo |
| RHEL/Fedora hoặc bản tương thích có DNF | `dnf install -y python3` | `dnf` tồn tại; phiên bản Python cài ra đáp ứng yêu cầu Ansible; thư viện Python cho module quản lý gói |
| Alpine Linux | `apk add --no-cache python3` | `apk` khả dụng, libc và dependency tương thích, đường dẫn Python thực tế |

Các lệnh trong bảng là ví dụ thao tác *khi môi trường đã được xác định*, không nên đặt cả ba vào cùng một playbook rồi phỏng đoán package manager bằng facts trên máy chưa có Python. Nếu cần xử lý nhiều bản phân phối, cách dễ kiểm soát ban đầu là chia inventory thành nhóm theo image hoặc tạo play bootstrap riêng cho mỗi họ hệ điều hành. Sau khi Python đã sẵn sàng, Ansible mới có thể thu thập facts và chọn logic theo `ansible_facts['os_family']` trong các task chuẩn.

**Đặc biệt trên một số hệ RHEL cũ**, có thể tồn tại `/usr/libexec/platform-python` hoặc nhiều Python cùng lúc. Không tự chọn đường dẫn theo tên hệ điều hành: hãy xác minh interpreter, phiên bản, khả năng chạy module và yêu cầu của bản `ansible-core` đang dùng. Cài được gói `python3` chưa chắc Python đó đủ mới cho phiên bản Ansible của dự án.

## 6. Quản lý interpreter khi hệ thống có nhiều Python

Trong thực tế, cùng một máy có thể có:

```text
/usr/bin/python3                 # Python hệ thống
/usr/local/bin/python3           # Python được cài riêng
/opt/apps/service/.venv/bin/python # Virtualenv của ứng dụng
```

**Đừng nhầm interpreter chạy module Ansible với interpreter chạy ứng dụng.** Nếu module cần tích hợp package manager của hệ điều hành, Python hệ thống thường là lựa chọn có ít bất ngờ hơn; một virtualenv ứng dụng có thể thiếu các binding hệ thống. Ngược lại, một module chuyên biệt có thể yêu cầu dependency phải được cài trong interpreter dùng để chạy module, vì thế cần kiểm tra tài liệu module và yêu cầu runtime cụ thể.

### 6.1. Cấu hình theo nhóm inventory

Ví dụ YAML inventory:

```yaml
---
all:
  children:
    ubuntu:
      vars:
        ansible_python_interpreter: /usr/bin/python3
      hosts:
        ubuntu-01:
          ansible_host: 192.0.2.51
    custom_python:
      vars:
        ansible_python_interpreter: /opt/ansible-runtime/bin/python
      hosts:
        worker-01:
          ansible_host: 192.0.2.52
```

Chỉ cấu hình `/opt/ansible-runtime/bin/python` khi interpreter này thực sự tồn tại, tương thích với Ansible và có các dependency của những module sẽ chạy. Có thể để các nhóm tiêu chuẩn dùng discovery và chỉ pin đường dẫn cho nhóm ngoại lệ.

### 6.2. Biến theo host và nguồn giá trị

Khi một máy có đường dẫn khác phần lớn các máy cùng nhóm, có thể khai báo trong `host_vars/<inventory_hostname>.yml`:

```yaml
---
ansible_python_interpreter: /usr/local/bin/python3
```

Trong dự án nhiều môi trường, việc chọn interpreter thường phù hợp với **host hoặc nhóm máy dựa trên image/OS**, thay vì gắn vào vai trò ứng dụng. Cần tránh việc cùng một host bị khai báo interpreter mâu thuẫn qua inventory, play vars hay extra vars. Nếu cần điều tra, kiểm tra nguồn biến thực tế và xác nhận đường dẫn với `raw`, `setup` hoặc một playbook kiểm tra nhỏ.

### 6.3. Trường hợp tác vụ chạy trên chính control node

Khi dùng `connection: local` hoặc `delegate_to: localhost`, một task có thể chạy bằng Python ở môi trường control node. Nếu cần đảm bảo task localhost sử dụng đúng Python đang chạy `ansible-playbook`, có thể khai báo:

```yaml
---
- name: Ví dụ chạy module cục bộ
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
  tasks:
    - name: Kiểm tra module trên control node
      ansible.builtin.ping:
```

`ansible_playbook_python` là đường dẫn Python dùng để chạy tiến trình `ansible-playbook`. Kỹ thuật này giúp tránh vô tình chọn một Python khác trên `localhost`, đặc biệt khi Ansible được cài bằng virtual environment. Không áp dụng cách cấu hình localhost đó hàng loạt cho máy từ xa: đường dẫn Python trên control node có thể không tồn tại ở máy đích.

## 7. Vì sao có Python nhưng module vẫn thất bại?

**Có file thực thi Python là điều kiện cần cho nhiều module, nhưng chưa đủ.** Một máy có `/usr/bin/python3` vẫn có thể gặp các vấn đề sau:

1. **Phiên bản Python không được hỗ trợ.** Phiên bản `ansible-core` mới có thể yêu cầu mức Python tối thiểu cao hơn image cũ. Cần đối chiếu bảng hỗ trợ *managed node Python* của bản Ansible thực sự đang chạy; không áp dụng máy móc yêu cầu Python của control node cho managed node.
2. **Thiếu thư viện module cần dùng.** Ví dụ các module quản lý gói có thể cần Python bindings tương ứng với package manager. Nếu interpreter trỏ sang virtualenv không có binding đó, module có thể lỗi dù `ping` thành công.
3. **Sai kiến trúc/runtime hoặc quyền thực thi.** Interpreter tồn tại nhưng không chạy được do permission, thư viện hệ thống hoặc binary không phù hợp.
4. **Đường dẫn bị thay đổi sau khi build image.** Inventory pin `/usr/bin/python3`, nhưng máy mới dùng một đường dẫn khác.
5. **Python ứng dụng được cài bằng công cụ riêng.** Một virtualenv hoặc `pyenv` có thể chỉ được nạp trong shell đăng nhập tương tác, không có sẵn trong shell mà Ansible sử dụng.

Hãy kiểm tra theo thứ tự: SSH hoạt động → `raw` xem đường dẫn Python → Python có chạy được và đủ phiên bản → module `ping`/`setup` thành công → dependency của module cụ thể. Việc thay `ansible_python_interpreter` ngẫu nhiên để “thử vận may” dễ làm lỗi chuyển từ module này sang module khác.

## 8. Bảng xử lý sự cố kết nối và interpreter

| Dấu hiệu | Nguyên nhân thường gặp | Cách khoanh vùng và xử lý |
| --- | --- | --- |
| `UNREACHABLE`, `Permission denied (publickey)` hoặc SSH timeout | DNS, mạng, firewall, tài khoản hoặc SSH key | Kiểm tra host trong inventory, kết nối SSH, host key và quyền truy cập trước khi quan tâm đến Python |
| `No python interpreters found for host` hoặc lỗi tìm interpreter | Python chưa cài hoặc Ansible không tìm được đường dẫn hợp lệ | Dùng `ansible.builtin.raw` để kiểm tra và bootstrap nếu image hỗ trợ |
| Đã đặt `ansible_python_interpreter` nhưng báo `No such file or directory` | Đường dẫn pin không tồn tại trên host | Xác minh đường dẫn bằng `raw`; sửa biến theo nhóm/host hoặc chuẩn hóa image |
| `SyntaxError` khi chạy module Python | Phiên bản interpreter không tương thích với mã/module Ansible | Đối chiếu yêu cầu Python của phiên bản `ansible-core` đang dùng, cài interpreter tương thích |
| `ModuleNotFoundError` hoặc thiếu binding của package manager | Interpreter chọn sai môi trường hoặc thiếu dependency | Kiểm tra module và interpreter thật; cài dependency đúng môi trường hoặc dùng Python hệ thống |
| `sudo: not found`, lỗi `become` hoặc mật khẩu nâng quyền | Máy thiếu sudo, user thiếu quyền, cấu hình become sai | Chuẩn bị quyền bootstrap, kết nối bằng tài khoản được phép và kiểm tra cách nâng quyền |
| `apt-get update` hoặc `dnf install` lỗi trong bootstrap | Repo/mirror không truy cập được, DNS sai, khóa gói hoặc proxy | Kiểm tra mạng, repository, package manager qua shell; không đánh dấu host đã bootstrap thành công |
| `--check` bỏ qua bước cài Python rồi `setup` thất bại | `raw` không tạo Python ở check mode | Chạy bootstrap thật trên host kiểm thử; sau đó mới dùng check mode cho cấu hình tiếp theo |
| `ping` thành công nhưng module khác thất bại | Module đó có yêu cầu thêm về thư viện, quyền hoặc dữ liệu | Kiểm tra dependency, trở lại tài liệu module cụ thể và xem stderr/task output |

### Tình huống minh họa: một play chạy trên 10 máy, chỉ 2 máy lỗi

Giả sử `web01`–`web08` chạy được `ansible.builtin.ping`, còn `web09`, `web10` báo không tìm được Python. Không cần vội sửa toàn bộ inventory thành cùng một interpreter. Trước tiên hãy so sánh image của hai máy lỗi với nhóm còn lại, chạy `raw` trên đúng hai host và xác định liệu chúng chưa được bootstrap hay đang dùng đường dẫn khác. Nếu đây là máy mới thiếu Python, xử lý bằng playbook bootstrap trong phạm vi giới hạn:

```bash
ansible-playbook -i inventory.ini bootstrap-python.yml \
  --limit 'web09,web10'
```

Lệnh trên chỉ hoạt động nếu `bootstrap-python.yml` nhắm tới nhóm chứa `web09`, `web10` trong inventory đang chọn và điều kiện của hệ điều hành phù hợp. `--limit` chỉ **thu hẹp** tập host mà playbook chọn, không mở rộng một play sang những host nằm ngoài `hosts:`. Sau bước bootstrap, xác minh `ping`, `setup` và tiến trình cấu hình trên hai máy trước khi mở rộng triển khai.

## 9. Tổ chức quy trình bootstrap trong DevOps

Trong hệ thống có nhiều máy và nhiều môi trường, nên phân biệt **bước chuẩn bị nền tảng** với **bước áp dụng cấu hình ứng dụng**:

```mermaid
flowchart LR
    A["Tạo VM/image\nqua công cụ hạ tầng"] --> B["SSH, user, quyền, network"]
    B --> C["Bootstrap Python bằng raw nếu cần"]
    C --> D["Xác minh setup/ping"]
    D --> E["Playbook/roles cấu hình dịch vụ"]
    E --> F["Kiểm thử, log và giám sát"]
```

Các nguyên tắc nên áp dụng:

- **Chuẩn hóa image khi có thể:** nếu quá trình build image đã cài Python tương thích thì các lần triển khai tiếp theo ít cần `raw`, có thể thu thập facts và chạy module ngay.
- **Tách rõ inventory và nhóm máy cần bootstrap:** ví dụ nhóm `new_nodes` hoặc inventory riêng theo giai đoạn; không mặc định chạy lệnh cài Python trên toàn bộ production.
- **Giữ thông tin đăng nhập an toàn:** dùng SSH key hoặc cơ chế quản lý bí mật phù hợp; không lưu mật khẩu rõ trong inventory hay commit lên Git. Ansible Vault có thể mã hóa biến bí mật ở trạng thái lưu trữ, nhưng khóa giải mã và log vẫn phải được quản lý.
- **Kiểm tra thay đổi trước khi chạy:** review nội dung `raw`, xác nhận hệ điều hành, dùng `--list-hosts` và `--limit`, kiểm thử host đơn lẻ. Check mode có giới hạn đặc biệt với bootstrap.
- **Theo dõi bằng kết quả có thể xác minh:** lưu commit cấu hình, phiên bản Ansible, danh sách host được tác động, kết quả task cài Python và task `setup`/`ping`; không suy ra thành công chỉ vì SSH đã kết nối.
- **Lặp lại có kiểm soát:** điều kiện cài đặt và `changed_when` nên phản ánh đúng trạng thái đã đạt, tránh vô tình nâng cấp hệ thống trong mỗi lần chạy.

Khi đã có Python, các role có thể tiếp tục dùng `inventory`, `group_vars`, `host_vars`, module, template Jinja2, collections và handler để duy trì cấu hình nhất quán. Sự chuẩn bị interpreter là nền tảng cho phần lớn công việc tự động hóa Linux bằng Ansible.

## 10. Bài tập tự kiểm tra

**Bài 1 — Hai Python trên cùng máy.** Máy ứng dụng có `/usr/bin/python3` và `/srv/app/.venv/bin/python`. Playbook cần dùng `ansible.builtin.apt` và `ansible.builtin.copy`. Bạn sẽ bắt đầu bằng interpreter nào? Vì sao không nên tự động chọn virtualenv của ứng dụng?

**Bài 2 — Host thiếu Python.** Một máy Ubuntu tối giản cho phép SSH nhưng `ansible.builtin.ping` thất bại vì không có Python. Hãy viết lại thứ tự các bước, từ kiểm tra SSH, chạy `raw` đến gọi `setup` và kiểm tra kết quả.

**Bài 3 — Interpreter pin sai.** Inventory đặt `ansible_python_interpreter=/usr/bin/python3`, nhưng `raw` cho biết Python nằm tại `/usr/local/bin/python3`. Bạn cần chỉnh gì? Cần kiểm tra thêm điều gì trước khi quyết định pin đường dẫn mới?

**Bài 4 — Chạy trong CI.** Pipeline chuẩn bị cấu hình trên 50 máy mới, nhưng chỉ 3 máy đầu tiên dùng image chưa có Python. Hãy đề xuất cách nhóm host, giới hạn phạm vi bootstrap, xác minh kết quả và chuyển sang playbook cấu hình bình thường.

**Bài 5 — Check mode.** Tại sao `ansible-playbook bootstrap-python.yml --check` không phải là phép thử đầy đủ trên máy chưa có Python? Hãy đề xuất cách kiểm thử an toàn có thể xác minh được trạng thái thực tế.

**Gợi ý đối chiếu:** (1) thường bắt đầu với Python hệ thống nếu module và dependency phù hợp; virtualenv ứng dụng có thể thiếu binding hệ điều hành. (2) kiểm tra SSH → `gather_facts: false` → `raw` kiểm tra/cài → `setup` → `ping` → cấu hình các dịch vụ. (3) xác nhận đường dẫn thực tế, phiên bản được hỗ trợ và dependency rồi cập nhật inventory/chuẩn hóa image. (4) tách nhóm máy cần bootstrap và chạy từng đợt nhỏ với `--limit`, kiểm tra lại bằng module Python trước khi chạy role. (5) `raw` không thực hiện đầy đủ trong check mode; cần chạy thật trên host thử nghiệm có thể khôi phục, sau đó đánh giá output và kiểm tra runtime.

## Tổng kết

Trong mô hình Ansible quản lý Linux qua SSH, **khả năng kết nối** và **khả năng chạy Python module** là hai điều kiện riêng biệt. Cơ chế interpreter discovery giúp Ansible chọn Python phù hợp trên nhiều hệ thống tiêu chuẩn, còn `ansible_python_interpreter` giúp cố định đường dẫn khi môi trường có yêu cầu đặc biệt. Với máy tối giản chưa có Python, hãy **tắt fact gathering ban đầu, bootstrap bằng `ansible.builtin.raw`, rồi mới gọi `setup` và các module Python**. Cách tổ chức này tạo nền tảng ổn định để triển khai inventory, playbook, roles và collections nhất quán trên nhiều máy, đồng thời kiểm soát phạm vi và bằng chứng thay đổi trong quy trình DevOps.
