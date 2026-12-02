# Chẩn đoán Python interpreter hoặc thư viện module bị thiếu

## 1. Bài toán: SSH kết nối được nhưng Ansible vẫn báo lỗi

Giả sử đội DevOps dùng Ansible để quản lý một nhóm máy Linux. Lệnh SSH thủ công vào máy đích thành công, nhưng playbook lại thất bại với thông báo như `/usr/bin/python: not found`, `ModuleNotFoundError: No module named 'pymysql'` hoặc `SyntaxError` trong mã module. Một tình huống khác: playbook gọi API cloud trên `localhost` và báo thiếu `boto3` mặc dù thư viện đó đã được cài trên các managed nodes.

Các lỗi này có thể bắt nguồn từ **những nơi khác nhau**: máy điều khiển Ansible, Execution Environment (EE), Python interpreter trên máy đích, cách Ansible chọn interpreter, thư viện mà một module yêu cầu, hoặc sự không tương thích giữa phiên bản Ansible và Python. Cài thêm Python “ở đâu đó” thường không giải quyết được vấn đề.

Bài học thuộc chương **Chẩn đoán**, trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Mục tiêu là giúp bạn điều tra có hệ thống các vấn đề gặp phải khi chạy inventory, playbook, roles, collections và modules trên nhiều máy nhất quán; đồng thời không làm lộ bí mật Ansible Vault hoặc tùy tiện thay đổi runtime production.

Sau bài học, bạn có thể:

1. Phân biệt **Python của controller/EE** với **Python thực thi module trên managed node**.
2. Hiểu cơ chế **interpreter discovery** và cách chọn `ansible_python_interpreter` đúng phạm vi.
3. Đọc thông báo lỗi để phân biệt thiếu interpreter, sai interpreter, thiếu thư viện, sai phiên bản Python và thiếu collection/module.
4. Dùng `ansible.builtin.raw` để chẩn đoán hoặc bootstrap máy Linux chưa có Python.
5. Kiểm tra thư viện trong **đúng interpreter** bằng `python -m pip` hoặc lệnh import đọc trạng thái.
6. Xác minh lại qua `ansible.builtin.ping`, facts và một task chỉ đọc, trước khi chạy playbook thay đổi.

> **Quy tắc đầu tiên:** Hãy tìm **nơi mã đang chạy** và **đường dẫn Python thực tế**, sau đó mới quyết định cài gì. Không coi mọi lỗi `ModuleNotFoundError` là lý do để cài `pip` trên controller.

## 2. Sơ đồ: Ansible sử dụng Python ở đâu?

```mermaid
flowchart TD
    A["ansible-playbook trên control node / EE"] --> B["ansible-core + action, lookup, inventory, connection plugins"]
    B --> C{"Module được thực thi ở đâu?"}
    C -->|"Managed Linux/Unix host"| D["SSH/connection → Python interpreter trên host"]
    C -->|"localhost / delegate_to: localhost"| E["Python trong controller / EE"]
    C -->|"Network appliance"| F["Plugin/API trên controller; tùy loại module có thể không cần Python ở thiết bị"]
    D --> G["Thư viện module cần có trong Python của host"]
    E --> H["Thư viện/SDK cần có trong Python thực thi module tại controller/EE"]
    F --> I["Kiểm tra dependency của collection/connection plugin"]
    G --> J["Kiểm tra imports, facts và kết quả task"]
    H --> J
    I --> J
```

Ansible không yêu cầu bạn cài trọn bộ Ansible lên mỗi managed node. Tuy nhiên, **hầu hết modules chạy trên Linux/Unix qua kết nối thông thường** cần một Python interpreter mà phiên bản `ansible-core` đang sử dụng hỗ trợ. Ansible chuyển module sang host và dùng interpreter đó để chạy mã.

Một số ngoại lệ quan trọng:

- `ansible.builtin.raw` gửi lệnh trực tiếp qua remote shell, **không cần Python trên managed host**.
- Với `delegate_to: localhost` hoặc play `hosts: localhost`, module được thực thi ở **control node/EE** và cần Python dependencies **tại đó**.
- Các module mạng sử dụng `network_cli`, `httpapi` hoặc `netconf` thường phụ thuộc vào plugins/SDK ở controller và không yêu cầu cài Python lên router/switch theo kiểu quản lý Linux.
- Các module Windows dùng cơ chế khác (thường PowerShell/WinRM hoặc PSRP); không lấy giải pháp bootstrap Python của Linux áp lên Windows.

### Ví dụ cùng một thư viện nhưng khác nơi cài

| Tác vụ | Module / plugin | Nơi cần dependency Python | Gợi ý |
| --- | --- | --- | --- |
| Chạy `ansible.builtin.ping` trên Linux | `ansible.builtin.ping` | Python trên managed Linux host | Đây là kiểm tra thực thi module, **không phải ICMP ping** |
| Cài gói qua APT | `ansible.builtin.apt` | Python và các yêu cầu của module trên Debian/Ubuntu host | Xem `python3-apt` và cơ chế tự xử lý dependency theo phiên bản |
| Quản lý MySQL từ host ứng dụng | `community.mysql.mysql_user` | Python và driver phù hợp trên host **thực thi module** | Có thể là host đích hoặc host được delegate |
| Đọc EC2 từ `localhost` | `amazon.aws.ec2_instance_info` | Python/Boto3/Botocore tại controller/EE | Không cần cài Boto3 trên từng EC2 |
| Tạo Kubernetes resource từ `localhost` | `kubernetes.core.k8s` | Kubernetes Python client và dependencies tại controller/EE | Kubernetes worker nodes không chạy Python module này |
| NETCONF đến thiết bị mạng | `ansible.netcommon.netconf` và modules phù hợp | `ncclient` tại controller/EE | Cần bật NETCONF trên thiết bị; không bootstrap Python trên thiết bị |

**Câu hỏi chẩn đoán then chốt:** “Task này đang chạy trên host nào, với interpreter nào?” Chỉ khi trả lời được mới tìm đúng vị trí của thư viện thiếu.

## 3. Nhận dạng lỗi trước khi sửa

| Thông báo hoặc triệu chứng | Nghi vấn chính | Bước xác nhận |
| --- | --- | --- |
| `/usr/bin/python: not found`, `No such file or directory` | Inventory pin sai đường dẫn, hoặc host không có interpreter đó | Dùng `raw` kiểm tra các đường dẫn Python có thật |
| `Failed to find a Python interpreter for host` | Interpreter discovery không tìm được Python phù hợp | Kiểm tra OS, PATH và vị trí Python qua `raw` |
| `ModuleNotFoundError: No module named 'pymysql'` | Library thiếu trong interpreter **đang chạy module** | Xác định interpreter, sau đó dùng chính `<python> -c 'import pymysql'` |
| `No module named 'boto3'` khi `delegate_to: localhost` | EE/controller thiếu SDK | Kiểm tra Python của Ansible trên controller/EE, không cài lên EC2 |
| `ModuleNotFoundError: No module named 'apt'` | `python3-apt` không có hoặc nằm trong Python khác | Xem tài liệu `ansible.builtin.apt` và interpreter thực tế của Debian/Ubuntu |
| `SyntaxError` bên trong `AnsiballZ_*.py` hoặc `module_utils` | Python trên managed host quá cũ cho mã module/version core | Đối chiếu yêu cầu Python của đúng phiên bản `ansible-core` |
| `couldn't resolve module/action 'vendor.collection.module'` | Collection không có/không tìm thấy tại controller | Kiểm tra `ansible-galaxy collection list` và `ansible-doc` |
| `UNREACHABLE`, SSH timeout, `Permission denied (publickey)` | Lỗi kết nối hoặc xác thực, chưa chắc đã đến Python | Kiểm tra SSH, inventory, network và quyền đăng nhập |
| `ImportError` chỉ ở một host | Môi trường Python, PATH hoặc phiên bản thư viện không đồng nhất | So sánh `sys.executable` và imports trên host tốt/host lỗi |
| Task chạy bằng `sudo/become` lỗi nhưng chạy thường thành công | Quyền, đường dẫn hoặc môi trường của user thực thi khác | Kiểm tra context `become`, interpreter, file permissions và dependencies |

Không nên kết luận ngay khi thấy chữ `Python` trong stack trace. Phân biệt **lỗi không có Python**, **có Python nhưng phiên bản không hỗ trợ**, **đúng Python nhưng thiếu thư viện**, và **module không nằm trong collection** — vì hướng xử lý của bốn tình huống khác nhau.

## 4. Quy trình chẩn đoán theo nhánh

```mermaid
flowchart TD
    A["Task Ansible thất bại"] --> B{"Thông báo lỗi thuộc loại nào?"}
    B -->|"SSH / UNREACHABLE"| C["Kiểm tra network + auth trước"]
    B -->|"Module/action not found"| D["Kiểm tra collection và FQCN trên controller/EE"]
    B -->|"Interpreter / SyntaxError / import"| E["Xác định nơi module chạy"]
    E -->|"Managed Linux"| F["Dùng raw kiểm tra đường dẫn/phiên bản Python trên host"]
    E -->|"localhost hoặc delegate"| G["Kiểm tra Python và SDK trong controller/EE"]
    F --> H{"Python đúng và tương thích?"}
    H -- Không --> I["Bootstrap/chọn interpreter phù hợp"]
    H -- Có --> J["Kiểm tra import dependency bằng chính interpreter"]
    G --> J
    J --> K{"Dependency có và đúng phiên bản?"}
    K -- Không --> L["Cài package đúng nơi + đúng Python theo chính sách"]
    K -- Có --> M["Xem traceback, quyền, version và logic module"]
    I --> N["Ping/facts + task chỉ đọc"]
    L --> N
    M --> N
    N --> O{"Kiểm tra pass?"}
    O -- Có --> P["Mới cho phép thay đổi hạ tầng"]
    O -- Không --> A
```

Khi một playbook có nhiều tasks, hãy ghi lại **task name, host, action/module, nơi delegate, thông báo lỗi gốc và phiên bản runtime**. Tránh sửa toàn bộ `group_vars/all.yml` khi mới có một host hỏng: thay đổi rộng có thể làm các host đang chạy ổn định bị ảnh hưởng.

## 5. Kiểm tra controller và phiên bản trước

Trước khi đăng nhập host, xác định bản Ansible thực sự chạy:

```bash
ansible --version
ansible-config dump --only-changed
ansible-galaxy collection list

# Tra cứu module từ đúng các collections đã cài.
ansible-doc -t module ansible.builtin.ping
ansible-doc -t module ansible.builtin.apt
ansible-doc -t module community.mysql.mysql_user
```

`ansible --version` hiển thị thông tin `ansible-core`, Python đang chạy Ansible, đường dẫn config và các đường dẫn collections trong môi trường đó. Nếu lệnh chạy bên trong container EE, thông tin này phản ánh **container**, không nhất thiết giống Python hoặc collections cài ngoài host.

`ansible-config dump --only-changed` cho biết các cấu hình khác mặc định, đặc biệt `INTERPRETER_PYTHON`, `DEFAULT_FORKS` hoặc các kết nối liên quan. Cấu hình còn chịu ảnh hưởng của environment và CLI nên hãy ghi lại đúng command thực thi.

### Module không tìm thấy khác với thư viện Python không tìm thấy

```text
ERROR! couldn't resolve module/action 'community.mysql.mysql_user'
```

Đây thường là dấu hiệu controller/EE không biết collection `community.mysql`, dùng FQCN sai hoặc collection không ở các đường dẫn được nạp. Cài `PyMySQL` trên remote host **không sửa được lỗi phân giải tên module**. Kiểm tra `ansible-galaxy collection list` và `ansible-doc` trước, rồi cài/pin đúng collection trong runtime được phê duyệt.

Ngược lại:

```text
ModuleNotFoundError: No module named 'pymysql'
```

Module có thể đã được tìm thấy và bắt đầu chạy, nhưng interpreter thực thi module không import được driver. Vấn đề này liên quan **Python package và môi trường thực thi**, không nhất thiết do collection chưa được cài.

## 6. Interpreter discovery và `ansible_python_interpreter`

### 6.1. Cơ chế tự phát hiện

Với managed nodes Linux/Unix, Ansible mặc định cố gắng phát hiện một Python interpreter phù hợp khi lần đầu cần chạy Python module trên host. Tài liệu phiên bản hiện đại cho hai chế độ chính:

- `auto`: tìm interpreter và có thể cảnh báo khi đường dẫn fallback có thể thay đổi nếu sau này cài Python mới.
- `auto_silent`: hành vi phát hiện tương tự nhưng không in cảnh báo.

Trong phiên bản `ansible-core` cũ hơn còn có `auto_legacy`/`auto_legacy_silent`; **các chế độ này đã bị loại bỏ ở ansible-core 2.21**. Trước khi sao chép cấu hình từ blog cũ, hãy đối chiếu đúng phiên bản đang chạy.

Ví dụ đặt mặc định trong `ansible.cfg`:

```ini
[defaults]
interpreter_python = auto
```

Hoặc chọn interpreter cụ thể cho một nhóm máy trong inventory:

```yaml
# inventories/staging/group_vars/debian_servers.yml
---
ansible_python_interpreter: /usr/bin/python3
```

Nếu đặt đường dẫn cụ thể như `/usr/bin/python3`, Ansible **không tiếp tục tự tìm đường khác cho host đó**. Khi tệp thực thi không tồn tại hoặc phiên bản Python không tương thích, lỗi sẽ xuất hiện dù hệ thống có một Python khác ở đường dẫn khác.

**Không nên pin interpreter cho tất cả máy** khi nhóm có nhiều OS/version khác nhau nếu không có lý do vận hành và bước xác minh rõ. Có thể đặt `ansible_python_interpreter` tại group cụ thể hoặc `host_vars` cho ngoại lệ cá biệt.

### 6.2. Hai cấu hình dễ bị nhầm

| Biến / cấu hình | Ảnh hưởng đến | Ví dụ |
| --- | --- | --- |
| `ansible_python_interpreter` trong inventory/vars | Python thực thi modules **trên host tương ứng** | `/usr/bin/python3` hoặc `/opt/app-venv/bin/python` |
| `interpreter_python` trong `ansible.cfg` | Cấu hình mặc định để tìm interpreter cho hosts | `auto` |
| `ANSIBLE_PYTHON_INTERPRETER` | Environment setting có thể tác động đến mặc định interpreter | Chỉ sử dụng khi hiểu precedence và môi trường CI |
| `ansible_playbook_python` | Đường dẫn Python đang dùng để chạy `ansible-playbook` ở controller/EE | Dùng khi cần gọi Python cùng môi trường control node |
| `ansible_facts.python.executable` | Đường dẫn Python quan sát được qua facts trên remote | Chỉ có sau khi facts phù hợp đã được thu thập |

`ansible_playbook_python` **không phải** tên để thay cho `ansible_python_interpreter` trên managed Linux host. Ví dụ controller chạy `/opt/ee/bin/python` nhưng host chỉ có `/usr/bin/python3`: đặt interpreter của host thành đường dẫn từ controller chắc chắn không có ý nghĩa.

### 6.3. Tại sao warnings về discovered Python không phải lúc nào là lỗi?

Cảnh báo có thể nói rằng Ansible chọn `/usr/bin/python3` và việc cài một Python khác sau này có thể thay đổi kết quả discovery. Khi task vẫn thành công, đây thường là thông tin về **tính ổn định của môi trường**, không phải bằng chứng bắt buộc phải cài thêm Python.

Nếu tổ chức muốn kết quả cố định, hãy chuẩn hóa Python của OS hoặc pin đường dẫn hợp lệ cho nhóm host, kèm kiểm thử sau nâng cấp image/OS. Đừng chỉ bật `auto_silent` để “che” một lỗi runtime chưa điều tra.

## 7. Chẩn đoán host không có Python bằng `ansible.builtin.raw`

`ansible.builtin.raw` chạy câu lệnh trực tiếp qua remote shell và không cần Python trên managed Linux. Đây là công cụ thích hợp khi `ping`, `setup`, `command` và các modules thông thường chưa chạy được vì thiếu Python.

### 7.1. Kiểm tra đúng một host bằng lệnh chỉ đọc

Giả sử inventory lab có host `stage-app-01`:

```bash
# Xác nhận đúng host sẽ được chọn.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Raw không cần Python ở host đích.
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.raw \
  -a 'command -v python3 || true; test -x /usr/bin/python3 && /usr/bin/python3 --version || true'
```

Các lệnh shell dùng dấu `;`, `||` và `&&` giả định thiết bị Linux có POSIX shell. Đây **không phải** cú pháp dùng nguyên xi cho Windows/PowerShell hoặc router.

Nếu muốn kiểm tra thêm một virtual environment cụ thể:

```bash
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.raw \
  -a 'ls -l /usr/bin/python3 /opt/automation/venv/bin/python 2>/dev/null || true'
```

Hãy dùng `--limit` hoặc chọn host cụ thể, tránh gửi lệnh chẩn đoán đến toàn bộ inventory production.

### 7.2. Các kết quả cần phân biệt

| Kết quả từ `raw` | Diễn giải ban đầu | Hành động |
| --- | --- | --- |
| `/usr/bin/python3` có thật, chạy được | Host có Python tại đường dẫn đó | Kiểm tra phiên bản và thử `ping` |
| Python ở `/opt/automation/venv/bin/python` nhưng không có `/usr/bin/python3` | Host có Python ở vị trí khác | Pin interpreter đúng vị trí nếu nó được hỗ trợ |
| Không có đường dẫn Python hợp lệ | Có thể host minimal/container image chưa cài Python | Bootstrap theo chính sách OS trong lab |
| `raw` cũng báo `UNREACHABLE` | Vấn đề có thể là SSH/network/auth | Sửa đường kết nối trước, chưa kết luận thiếu Python |
| `raw` thành công nhưng `ping` thất bại | Interpreter/discovery/version hoặc module payload còn lỗi | Xem thông báo `ping` và interpreter đã chọn |

`raw` có **check mode và diff mode không được hỗ trợ** như modules chuẩn. Khi dùng để cài gói, không được hiểu rằng `--check` sẽ mô phỏng an toàn mọi lệnh shell; thực tế task có thể bị bỏ qua trong check mode.

## 8. Bootstrap Python cho máy Linux minimal

Đây là bước **thay đổi hệ thống**. Chỉ thực hiện nếu bạn đã xác nhận đúng hệ điều hành, kho package, quyền `become` và danh sách host trong môi trường được phép. Không cài package bừa lên network appliance, container chỉ đọc hoặc host production chưa có change window.

### 8.1. Ví dụ cho Debian/Ubuntu lab đã được xác nhận

`playbooks/bootstrap-python-debian.yml`:

```yaml
---
- name: Cài Python vào các Debian/Ubuntu lab hosts
  hosts: debian_bootstrap_lab
  gather_facts: false
  become: true
  serial: 1
  tasks:
    - name: Kiểm tra đường dẫn Python hệ thống mà không cần Python
      ansible.builtin.raw: test -x /usr/bin/python3
      register: python_check
      changed_when: false
      failed_when: false

    - name: Chỉ cài khi chưa có Python hệ thống
      ansible.builtin.raw: >-
        apt-get update -qq &&
        DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-apt
      when: python_check.rc != 0
      register: python_install
      changed_when: python_install.rc == 0

    - name: Xác nhận Ansible có thể chạy module Python
      ansible.builtin.ping:
```

Inventory nhóm `debian_bootstrap_lab` phải **chỉ chứa đúng các máy Debian/Ubuntu đã được kiểm tra**, và nếu cần, đặt `ansible_python_interpreter: /usr/bin/python3` cho nhóm này. Bước `raw` trước đó không phụ thuộc Python; sau khi Python đã có, `ansible.builtin.ping` dùng Python để xác minh đường thực thi.

Ví dụ dùng `apt-get` trực tiếp vì chưa thể dựa vào `ansible.builtin.apt` khi Python chưa tồn tại. `python3-apt` hữu ích cho các tác vụ apt tiếp theo. Với `ansible-core` mới, `ansible.builtin.apt` có cơ chế xử lý dependency bổ sung trong một số trường hợp; đừng dựa vào hành vi này mà bỏ qua việc tìm đúng interpreter, vì nó thay đổi theo phiên bản.

**Hạn chế quan trọng:** `failed_when: false` ở task kiểm tra path chỉ để nhận kết quả “file chưa tồn tại” thành dữ liệu; nó **không biến lỗi kết nối thành thành công**. Lệnh bootstrap sẽ cần network/package repository và quyền root; nếu installation thất bại, playbook phải dừng. Không chạy `--check` như một cách kiểm chứng thực tế cho `raw`.

### 8.2. Trường hợp RHEL-family và `platform-python`

Một số hệ điều hành RHEL-family sử dụng Python hệ thống ở vị trí đặc thù như `/usr/libexec/platform-python`. Những vị trí này phụ thuộc distro/version; không được mặc định mọi RHEL host dùng cùng một interpreter, hoặc tạo symlink `/usr/bin/python` trỏ tùy tiện.

Quy trình phù hợp:

1. Dùng `raw` kiểm tra `python3`, `/usr/bin/python3`, `/usr/libexec/platform-python` và phiên bản.
2. Xem yêu cầu Python của **đúng bản `ansible-core`**; Python có thật nhưng quá cũ vẫn không chạy được module.
3. Nếu OS hỗ trợ, dùng package manager của distro cài Python được hỗ trợ trong change window. Ví dụ tài liệu `raw` minh họa `dnf install -y python3 python3-libdnf` trên hệ phù hợp.
4. Chỉ đặt `ansible_python_interpreter` sau khi đã biết interpreter thực tế, tránh ép một Python thiếu dependencies cần thiết cho quản lý OS.

### 8.3. Khi nào không nên bootstrap?

Nếu mục tiêu là một container immutable, router/switch, thiết bị embedded, host không cho phép cài software hoặc Windows, việc thêm Python chỉ để “làm Ansible hết lỗi” có thể sai kiến trúc. Hãy chọn **module/connection plugin phù hợp nền tảng**, hoặc thực thi task điều khiển API tại controller thay vì cố chuyển Python module tới thiết bị.

## 9. Kiểm tra Python mà Ansible thực sự sử dụng

Sau khi đường kết nối hoạt động, kiểm tra:

```bash
# Không phải ICMP; chạy module Python trên máy đích.
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.ping

# Facts chỉ có thể thu thập khi interpreter phù hợp đã hoạt động.
ansible -i inventories/staging/hosts.yml stage-app-01 \
  -m ansible.builtin.setup -a 'gather_subset=min'
```

Phản hồi `"ping": "pong"` chứng minh Ansible đã thực thi được module thử nghiệm; nó **không chứng minh** máy có thư viện `pymysql`, `psycopg` hoặc package của một collection tùy chọn.

### Dùng facts để quan sát interpreter

Một playbook chỉ đọc:

```yaml
---
- name: Kiểm tra Python của managed host
  hosts: linux_lab
  gather_facts: false
  tasks:
    - name: Thu thập facts tối thiểu
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Hiển thị Python executable lấy từ facts
      ansible.builtin.debug:
        msg: >-
          host={{ inventory_hostname }}
          python={{ ansible_facts.python.executable | default('khong-co-fact') }}
```

`ansible_facts.python.executable` phản ánh Python mà module facts nhìn thấy. Trong một số môi trường/phiên bản, thông tin interpreter do discovery được lưu trong fact nội bộ hoặc host variables; nên đối chiếu với `-vvv` hoặc một task kiểm tra interpreter khi cần, tránh suy đoán chỉ từ đường dẫn `which python3` của user SSH.

**Không in tất cả facts trong log CI** nếu inventory/host có dữ liệu nhạy cảm. Lấy đúng trường cần chẩn đoán; tách quyền xem log production.

## 10. Thiếu thư viện Python: kiểm tra đúng interpreter

Giả sử `community.mysql.mysql_user` báo:

```text
The PyMySQL (Python 2.7 and Python 3.X) or MySQLdb (Python 2.X) module
is required for this Ansible module
```

Đây là một **ví dụ thông báo phụ thuộc**, wording có thể khác theo collection. Việc chạy `pip3 install pymysql` trên controller **không chắc** sửa lỗi nếu module thực tế chạy trên `db-01` bằng `/usr/bin/python3` hoặc `/opt/automation/venv/bin/python`.

### 10.1. Quy trình chẩn đoán import

1. Đọc module docs để biết tên thư viện và máy thực thi module.
2. Xác định `ansible_python_interpreter` hoặc interpreter được discovery chọn.
3. Dùng chính Python đó chạy `-c 'import ...'`; xem đường dẫn `sys.executable` và version.
4. Nếu import lỗi, cài package đúng vào **môi trường Python đó** bằng package manager/venv phù hợp.
5. Thực hiện lại import và một task Ansible chỉ đọc trước khi chạy thao tác thay đổi.

Ví dụ kiểm tra trên một host Linux bằng `raw`:

```bash
ansible -i inventories/staging/hosts.yml db-lab-01 \
  -m ansible.builtin.raw \
  -a "/usr/bin/python3 -c 'import sys; print(sys.executable); import pymysql; print(pymysql.__version__)'"
```

Nếu Python interpreter thật của module là `/opt/automation/venv/bin/python`, hãy **thay đúng đường dẫn trong lệnh kiểm tra**. Khi output cho thấy `sys.executable` là interpreter mong muốn nhưng `import pymysql` lỗi, mới tiến hành xử lý dependency.

### 10.2. Tránh `pip` vào sai môi trường

```bash
# Chỉ để kiểm tra môi trường trên host mà bạn được phép quản trị.
/usr/bin/python3 --version
/usr/bin/python3 -m pip --version
/usr/bin/python3 -m pip show PyMySQL

# Nếu module được chạy bằng virtualenv khác, kiểm tra đúng virtualenv:
/opt/automation/venv/bin/python -m pip show PyMySQL
```

Không có gì bảo đảm lệnh `pip3` ngoài shell cùng trỏ đến Python mà Ansible chọn. `pip` có thể trỏ tới user installation, virtualenv khác hoặc interpreter không được dùng khi `become`. Thêm vào đó, trên nhiều bản phân phối mới, Python hệ thống được đánh dấu **externally managed** (PEP 668): cài bằng `pip` vào system Python có thể bị chặn và không được khuyến nghị. Ưu tiên **gói hệ điều hành** hoặc virtualenv/application environment theo chuẩn của tổ chức.

Nếu chọn dùng virtualenv để cung cấp thư viện cho một module:

```yaml
# inventories/staging/host_vars/db-lab-01.yml
---
ansible_python_interpreter: /opt/automation/venv/bin/python
```

Đường dẫn này phải tồn tại và interpreter phải có phiên bản tương thích với `ansible-core` lẫn thư viện module. Không dùng chung virtualenv ứng dụng nếu policy bảo trì/đóng gói không cho phép. Với modules quản lý OS như `apt`/`dnf`, việc chuyển sang virtualenv có thể làm mất các bindings hệ thống dù đã cài thư viện ứng dụng.

### 10.3. Ví dụ kiểm tra dependency trước một module thay đổi

```yaml
---
- name: Chỉ xác minh PyMySQL trên database host lab
  hosts: db_lab
  gather_facts: false
  tasks:
    - name: Chạy kiểm tra import bằng interpreter do inventory chỉ định
      ansible.builtin.command:
        argv:
          - "{{ ansible_python_interpreter }}"
          - -c
          - "import pymysql; print('PyMySQL import OK')"
      changed_when: false
      register: driver_check

    - name: Thông báo kết quả kiểm tra không chứa bí mật
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ driver_check.stdout }}"
```

Playbook này giả định `ansible_python_interpreter` đã được **đặt tường minh** trong inventory. Nếu dùng chế độ auto, biến đó có thể là `auto` hoặc không xác định; lúc đó không dùng nó như executable path. Trước hết xác nhận đường dẫn thật từ facts hoặc dùng một giá trị đường dẫn đã kiểm tra cho task đọc trạng thái.

Vì `ansible.builtin.command` cũng chạy bằng Python module trên managed host, nó **không thay thế được `raw`** khi Python hoàn toàn vắng mặt.

## 11. Khi module chạy trên controller hoặc Execution Environment

Ví dụ bạn chạy `amazon.aws.ec2_instance_info` với `hosts: localhost` hoặc `delegate_to: localhost`. Module cần `boto3`/`botocore` trong Python của **controller/EE**, chứ không phải trên EC2 mà API đang liệt kê. Tương tự, `kubernetes.core.k8s` thường chạy trong môi trường điều khiển và cần Kubernetes Python client ở đó.

### 11.1. Kiểm tra interpreter của control node

```yaml
---
- name: Chẩn đoán Python SDK của controller
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: In đường dẫn Python đang chạy Ansible
      ansible.builtin.debug:
        var: ansible_playbook_python

    - name: Kiểm tra boto3 trong đúng Python của Ansible
      ansible.builtin.command:
        argv:
          - "{{ ansible_playbook_python }}"
          - -c
          - "import boto3; print(boto3.__version__)"
      changed_when: false
```

Nếu `import boto3` lỗi khi chạy trong EE, cài thêm Boto3 vào **laptop host bên ngoài container** sẽ không giúp ích. Cần build/sử dụng EE chứa phiên bản Python SDK đã kiểm thử và tương thích với module/collection. Tương tự, nếu chạy từ virtualenv của CI, dependencies phải được cài trong **cùng virtualenv** với Ansible.

### 11.2. Với `delegate_to` phải xét cả delegation context

```yaml
- name: Lấy thông tin EC2 từ controller, không chạy trên từng EC2
  amazon.aws.ec2_instance_info:
    region: ap-southeast-1
    filters:
      "tag:Environment": staging
  delegate_to: localhost
  run_once: true
  register: ec2_info
```

Đây là một đoạn task minh họa, cần nằm trong playbook có inventory/credentials AWS phù hợp. `delegate_to: localhost` khiến module thực thi tại controller. `run_once` chỉ có ý nghĩa trong phạm vi play/batch; với `serial` nó thường thực hiện **một lần mỗi batch**, không phải đúng một lần toàn chiến dịch.

Trong các playbooks dùng delegation, hãy kiểm tra interpreter của host **được delegate**; biến interpreter được đánh giá theo delegation context. Đừng máy móc cài SDK trên máy host ban đầu chỉ vì tên host đó xuất hiện đầu dòng lỗi.

### 11.3. Đóng gói dependencies vào EE

Một dự án có thể quản lý dependencies bằng các tệp input cho `ansible-builder`, ví dụ:

```yaml
# execution-environment.yml — minh họa cấu trúc Builder v3
---
version: 3
dependencies:
  galaxy: requirements.yml
  python: requirements.txt
```

```yaml
# requirements.yml — thay version bằng bản được tổ chức duyệt
---
collections:
  - name: amazon.aws
    version: "<VERSION_DA_KIEM_THU>"
```

```text
# requirements.txt — ví dụ tên packages, phải pin phiên bản thực tế
boto3
botocore
```

Các tệp ở trên chỉ để học cách tổ chức. `<VERSION_DA_KIEM_THU>` là placeholder, **không thể dùng nguyên xi để build**. Trong môi trường thực, pin `ansible-core`/collection/Python SDK, chọn base image đáng tin và xác minh đường dẫn SDK khi chạy image cuối cùng. Cài package trong Dockerfile ngoài môi trường thật của Ansible có thể vẫn để lại hai Python khác nhau.

## 12. Lỗi riêng của `ansible.builtin.apt` và Python hệ thống

Trong Debian/Ubuntu, module `ansible.builtin.apt` có dependency về bindings `python3-apt`. Ví dụ:

```yaml
- name: Đảm bảo curl có mặt trên Debian/Ubuntu
  ansible.builtin.apt:
    name: curl
    state: present
    update_cache: false
```

Nếu interpreter đang dùng là một virtualenv không có thư viện `apt` của OS, module có thể báo thiếu `python3-apt`, dù package này đã cài trong Python hệ thống. Một số phiên bản Ansible có khả năng tìm system-owned interpreter hoặc tự cài dependency theo điều kiện của module; không nên dựa vào đó mà bỏ qua kiểm tra.

Quy trình xử lý nên là:

1. Xác nhận managed node thực sự thuộc Debian/Ubuntu.
2. Đọc `ansible-doc -t module ansible.builtin.apt` để biết requirements và hành vi ở phiên bản core hiện tại.
3. Kiểm tra `/usr/bin/python3` có import được `apt` hay không, ví dụ:

   ```bash
   /usr/bin/python3 -c "import apt; print('python3-apt OK')"
   ```

4. Nếu thiếu, cài gói hệ điều hành `python3-apt` bằng quy trình package management được phép.
5. Cân nhắc dùng `/usr/bin/python3` cho nhóm tasks quản lý OS thay vì interpreter virtualenv chỉ dành cho ứng dụng.
6. Chạy lại một task chỉ đọc hoặc task apt trên lab để xác nhận.

Từ `ansible-core 2.19`, `ansible.builtin.apt` có tùy chọn `auto_install_module_deps`; hành vi này có thể giúp tự xử lý thư viện thiếu trong một số điều kiện. Hãy xác định phiên bản và quy tắc vận hành trước khi bật/tắt. Không suy diễn rằng mọi module đều tự cài dependencies tương tự.

## 13. Python version không tương thích với `ansible-core`

Cài được Python không có nghĩa nó đủ mới hoặc tương thích. Khi dùng một `ansible-core` mới để điều khiển Linux host cũ, các module được chuyển sang host có thể sử dụng cú pháp hoặc thư viện chuẩn mà Python quá cũ không hiểu, dẫn đến `SyntaxError`, `ImportError` hoặc lỗi trong `module_utils`.

**Không có một ngưỡng phiên bản Python cố định cho mọi phiên bản Ansible.** Cần xem bảng **Control Node Requirements** và **Managed Node Requirements** của **đúng `ansible-core`** đang chạy.

### Cách phân biệt lỗi phiên bản với thiếu package

- `ModuleNotFoundError: No module named 'pymysql'`: trước tiên kiểm tra thư viện trong interpreter đã chọn.
- `SyntaxError` khi Python đang parse mã module chuyển từ Ansible: trước tiên kiểm tra phiên bản Python và khả năng tương thích của `ansible-core`/collection.
- `ImportError` của một symbol trong thư viện đã cài: có thể do **phiên bản SDK khác yêu cầu** hoặc xung đột dependencies, không chỉ do thiếu hoàn toàn package.
- `python3 --version` của SSH user khác với interpreter Ansible chọn: không được kết luận tương thích dựa trên bản Python mặc định trong shell.

Ví dụ nếu managed host chỉ có Python không còn được `ansible-core` hiện tại hỗ trợ, có thể:

1. Nâng cấp runtime Python được tổ chức hỗ trợ trên host.
2. Chạy phiên bản `ansible-core`/EE **được hỗ trợ** cho hệ thống đó trong một lộ trình chuyển tiếp đã kiểm duyệt.
3. Dùng API hoặc phương thức quản trị khác phù hợp thiết bị nếu không thể chạy Python module.

Không tùy tiện hạ phiên bản Ansible toàn tổ chức hoặc tạo symlink `/usr/bin/python` sang interpreter ngẫu nhiên chỉ để lỗi biến mất. Cần xét bảo mật, supported lifecycle và tác động tới các hosts khác.

## 14. Các trường hợp thực tế thường gây nhầm lẫn

### 14.1. Một host có hai Python interpreters

Giả sử trên `db-lab-01`:

```text
/usr/bin/python3                     # Python của hệ điều hành
/opt/automation/venv/bin/python      # Python của virtualenv automation
```

PyMySQL chỉ được cài ở virtualenv, nhưng inventory đặt `ansible_python_interpreter: /usr/bin/python3`. Task MySQL sẽ báo thiếu `pymysql`. Có hai hướng hợp lệ: cài driver vào interpreter được chọn theo chính sách, hoặc chọn interpreter virtualenv **nếu tương thích với tất cả modules mà playbook dùng**. Không sửa bằng `pip install` trong một virtualenv thứ ba.

### 14.2. Chạy bằng Execution Environment khác laptop

Laptop có `boto3` nhưng Controller/AWX dùng EE image thiếu Boto3. Job cloud API thất bại trên AWX, trong khi lệnh chạy trên laptop thành công. Điểm khác biệt nằm ở **image/runtime**; cần pin SDK vào EE và kiểm tra bằng một job chẩn đoán trong chính EE đó.

### 14.3. SSH thành công nhưng `ping` lỗi

SSH chỉ chứng minh kết nối và xác thực cơ bản, chưa chứng minh Python module chạy được. Dùng `raw` để kiểm tra path và version. Nếu Python phù hợp đã tồn tại nhưng inventory pin sai `/usr/bin/python`, sửa phạm vi `ansible_python_interpreter` thay vì cài Python thứ hai.

### 14.4. Router/network device không có Python

Với Cisco IOS/Arista EOS/Junos, các playbooks thường dùng `ansible.netcommon.network_cli`, `httpapi` hoặc `netconf` cùng modules của collection nền tảng. Không dùng `ansible.builtin.ping` kiểu Linux như bài test chính và không cố `apt install python3` lên router. Nếu lỗi thiếu `ncclient`, cài ở Python của EE/controller nơi chạy NETCONF plugin theo yêu cầu module.

### 14.5. Ansible Vault báo lỗi nhưng không phải Python

Ví dụ `Decryption failed`, `Attempting to decrypt but no vault secrets found` hoặc `ERROR! Attempting to decrypt...` thường liên quan khóa giải mã, `vault-id` hoặc cách secret được cấp vào EE. **Không sửa `ansible_python_interpreter`** để khắc phục lỗi Vault. Đối chiếu đúng Vault password source, vault-id, mounts và quyền đọc tệp trong container mà không đưa secret ra log.

## 15. Kiểm tra trước khi áp dụng sửa chữa trên nhiều máy

Một quy trình vận hành an toàn:

```text
1. Xác nhận chính xác inventory + --list-hosts + --limit một máy lỗi
2. Thu thập ansible-core/EE/Python version và traceback đã ẩn secrets
3. Dùng raw trên Linux khi module Python chưa chạy
4. Xác định interpreter được discovery hoặc inventory chọn
5. Kiểm tra import bằng chính interpreter và đúng nơi thực thi module
6. Sửa đúng nơi với phạm vi hẹp nhất: host_vars, group_vars, EE hoặc package
7. Thử ping/setup/module chỉ đọc trên host lỗi
8. So sánh host tốt và host lỗi
9. Thử trong lab/staging, --syntax-check, --check khi module hỗ trợ
10. Sau khi có kết quả mới triển khai batch nhỏ tới production
```

Các lệnh kiểm tra host mục tiêu:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-python.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-python.yml --syntax-check

# Chạy playbook chẩn đoán chỉ đọc trên một host được chọn.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-python.yml --limit stage-app-01
```

Tên `verify-python.yml` chỉ là tên ví dụ cho playbook kiểm tra được đội vận hành tạo trong project. Những lệnh `--list-hosts` và `--syntax-check` **không xác minh interpreter trên remote**; chỉ khi thực hiện các tasks kiểm tra thực tế mới biết kết quả.

### Kết quả cần ghi vào ticket hoặc báo cáo

| Trường | Ví dụ không nhạy cảm |
| --- | --- |
| Host/group | `stage-app-01` / `app_servers` |
| Task/module | `community.mysql.mysql_user` |
| Connection/delegation | SSH đến host hoặc `delegate_to: localhost` |
| Controller runtime | `ansible-core` version và EE image digest |
| Interpreter mục tiêu | `/usr/bin/python3` |
| Python version | Bản thực tế do `python --version` trả về |
| Missing import | `pymysql`, `boto3` hoặc `apt` |
| Thay đổi được thực hiện | Cài package đúng Python hoặc sửa inventory path |
| Kết quả xác minh | `ping` PASS, import PASS, task chỉ đọc PASS |

Không copy cả `ansible-inventory --host`, `-vvvv` hoặc traceback chứa password/API tokens vào ticket công khai. Hạn chế verbosity; dùng `no_log: true` với tasks có dữ liệu nhạy cảm và lưu log chẩn đoán tại nơi được kiểm soát.

## 16. Những phương án “chữa nhanh” nên tránh

| Cách làm rủi ro | Vì sao không đúng | Cách thay thế |
| --- | --- | --- |
| Cài `pip3 install ...` trên controller cho mọi lỗi import | Module có thể chạy trên managed host | Xác định nơi module thực thi và interpreter cụ thể |
| Đặt toàn bộ host `ansible_python_interpreter: /usr/bin/python3` | Host khác OS hoặc interpreter không ở đường dẫn đó | Pin theo nhóm đã kiểm tra hoặc dùng discovery |
| Tạo symlink `/usr/bin/python` đến Python mới | Có thể phá script hệ thống/ứng dụng và che lỗi version | Dùng inventory variable, cài Python chuẩn theo OS |
| Dùng `pip --break-system-packages` trên production | Có thể phá vỡ quản lý package của OS | OS packages hoặc virtualenv được quản lý |
| Hạ `ansible-core` không kiểm thử vì Python host cũ | Có thể mất bản vá bảo mật và tính tương thích modules khác | Kế hoạch hỗ trợ/upgrade interpreter có kiểm chứng |
| Xóa `gather_facts` khi `setup` lỗi rồi bỏ qua | Task sau vẫn có thể cần Python | Dùng `gather_facts: false` chỉ cho bootstrap bằng `raw`, sau đó xác minh |
| Coi `ansible.builtin.ping` là ICMP connectivity check | Nó cần Python module trên Linux | Phân biệt kiểm tra mạng SSH và thực thi module |
| Dùng `-vvvv` rồi công khai toàn bộ log | Có thể lộ inventory/secrets | Chỉ trích xuất thông tin cần thiết và kiểm soát quyền xem |
| Thêm Python vào immutable network appliance | Không phù hợp nền tảng | Dùng modules network collections và controller-side deps |
| Cài SDK vào container runtime đang chạy nhưng không rebuild EE | Thay đổi mất đi ở lần chạy sau | Pin dependencies trong EE build rồi phát hành image mới |

## 17. Bài tập thực hành

### Bài tập 1 — Phân loại lỗi

Với bốn lỗi `/usr/bin/python: not found`, `No module named 'boto3'` ở một task `delegate_to: localhost`, `couldn't resolve module/action` và `SyntaxError` trong mã module, hãy chỉ rõ:

1. Lỗi có khả năng xảy ra ở controller hay managed host?
2. Bước kiểm tra đầu tiên bằng công cụ nào?
3. Điều kiện nào mới cho phép cài thư viện hoặc thay Python?

### Bài tập 2 — Phân tích hai Python trên một host

Host lab có `/usr/bin/python3` và `/opt/automation/venv/bin/python`; driver `pymysql` chỉ có trong virtualenv. Inventory lại trỏ `/usr/bin/python3`. Hãy viết hai lệnh `raw` kiểm tra import cho từng đường dẫn và đề xuất vị trí pin `ansible_python_interpreter` khi thích hợp.

### Bài tập 3 — Bootstrap Debian/Ubuntu minimal

Trong một VM lab được phép, chuẩn bị inventory nhóm `debian_bootstrap_lab`, dùng playbook ở mục 8 để cài `python3` và `python3-apt` nếu thiếu. Đối chiếu đầu ra `raw` trước và `ping` sau, ghi lại lý do phải có `gather_facts: false`.

### Bài tập 4 — Thiếu SDK trong EE

Trong một EE lab không có Boto3, thử chạy playbook chỉ đọc ở `localhost` với `import boto3`. Phân tích vì sao cài Boto3 ở máy host hoặc một EC2 không sửa được. Mô tả cách cập nhật dependency file, rebuild image, pin version và xác minh bằng đúng EE mới.

### Bài tập 5 — Lỗi `apt` với virtualenv

Giả sử Python venv có thể chạy `ping` nhưng `ansible.builtin.apt` báo thiếu `apt`. Hãy chỉ ra nơi có thể có `python3-apt`, cách kiểm tra `/usr/bin/python3 -c 'import apt'` và cách chọn interpreter cho tasks quản lý OS mà không phá các modules khác.

### Bài tập 6 — Quy trình kiểm soát phạm vi

Bạn có 80 hosts, trong đó 3 hosts bị lỗi discovery sau khi nâng cấp OS. Hãy đề xuất quy trình thí nghiệm với `--limit` từng host, so sánh host khỏe/bị lỗi, kiểm tra `ansible-config dump` và ghi nhận results trước khi thay đổi `group_vars` dùng chung.

### Câu hỏi tự đánh giá

1. Tại sao SSH thành công nhưng `ansible.builtin.ping` vẫn có thể thất bại?
2. `ansible_python_interpreter` khác `ansible_playbook_python` ở điểm nào?
3. Vì sao cùng chạy lệnh `pip3 show pymysql` trên host vẫn có thể không đúng Python Ansible sử dụng?
4. `ansible.builtin.raw` hữu ích thế nào khi không có Python, và giới hạn của nó là gì?
5. Vì sao `gather_facts: false` cần thiết khi bootstrap Python tối giản?
6. Nếu `amazon.aws.ec2_instance_info` thiếu `boto3` trên `localhost`, cài thư viện ở đâu?
7. Thiếu `community.mysql` trong collections khác với thiếu `pymysql` như thế nào?
8. Vì sao nên kiểm tra `ansible-core`/Python compatibility thay vì sửa lỗi `SyntaxError` bằng cách cài thêm SDK?
9. Vì sao `ansible.builtin.apt` có thể không tìm thấy `python3-apt` dù OS đã cài gói?
10. Những thông tin nào cần ghi lại để có thể tái lập lỗi mà không làm lộ secrets?

## 18. Ghi nhớ khi chẩn đoán

Điều tra lỗi Python trong Ansible hiệu quả nhất khi tuân theo chuỗi: **xác định nơi module thực thi → tìm interpreter được dùng → kiểm tra phiên bản → kiểm tra import dependency trong đúng interpreter → sửa ở phạm vi nhỏ nhất → chạy lại task chỉ đọc**. `raw` giúp bootstrap những máy Linux thiếu Python, còn `ansible_python_interpreter` cho phép chọn đường dẫn cụ thể khi discovery chưa phù hợp. Với modules chạy tại `localhost` hoặc trong EE, hãy cài dependencies tại chính Python thực thi Ansible và xây dựng runtime tái lập được; đừng cài lên managed nodes không liên quan.

Trước khi áp dụng thay đổi hàng loạt, luôn đối chiếu inventory, kết nối, phiên bản `ansible-core`/collections, quyền Vault và phạm vi tác vụ. Mục tiêu cuối cùng không phải “ẩn thông báo lỗi”, mà là **một cấu hình Ansible có thể giải thích, kiểm chứng và duy trì ổn định trên nhiều máy**.

### Tài liệu tham khảo chính thức

- [Ansible — Interpreter Discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html)
- [Ansible — Configuration Settings: INTERPRETER_PYTHON](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Installing Ansible: control và managed node requirements](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html)
- [Ansible — `ansible.builtin.raw` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html)
- [Ansible — `ansible.builtin.ping` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible — `ansible.builtin.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — `ansible.builtin.apt` requirements](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html)
- [Ansible — `community.mysql.mysql_user` module](https://docs.ansible.com/projects/ansible/latest/collections/community/mysql/mysql_user_module.html)
- [Ansible — `amazon.aws.ec2_instance_info` module](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_info_module.html)
- [Ansible — Managing execution environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/index.html)
- [Ansible — Controller-side vs managed-node dependencies in Execution Environments](https://docs.ansible.com/projects/ansible/latest/collections/community/general/docsite/guide_ee.html)
- [Ansible — Using Variables and Precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Debugging Connection Issues](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html)
