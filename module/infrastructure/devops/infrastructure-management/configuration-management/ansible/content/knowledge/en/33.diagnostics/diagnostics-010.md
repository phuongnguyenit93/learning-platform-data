# Phân biệt lỗi trên control node, máy được ủy quyền và máy đích

Khi một playbook Ansible thất bại, dòng lỗi thường gắn với tên host trong inventory. Nhưng tên được hiển thị **không nhất thiết là máy đã thực thi module**. Một play nhắm tới `app01` có thể chạy lệnh trên `app01`, thực thi một phép kiểm tra trên máy điều khiển qua `delegate_to: localhost`, hoặc ủy quyền một thao tác cho máy trung gian `diag01`. Cùng một lỗi `Permission denied`, `ModuleNotFoundError` hoặc `UNREACHABLE!` sẽ cần cách xử lý khác nhau tùy **thành phần nào thực sự tham gia**.

Bài thuộc chương **Chẩn đoán** của lộ trình quản lý hạ tầng bằng Ansible. Mục tiêu là xác định chính xác vị trí phát sinh lỗi trong chuỗi **control node → delegated host → managed target**, hiểu cách `inventory_hostname`, connection variables, `become` và fact delegation hoạt động, rồi khoanh vùng sự cố bằng những phép thử có phạm vi và quyền rõ ràng.

Sau bài học, người đọc có thể trả lời ba câu hỏi trước khi thay đổi cấu hình: **ai chọn và chuẩn bị task**, **task được thực thi ở đâu**, và **nơi nào đang bị kiểm tra hoặc chịu ảnh hưởng**.

## 1. Ba vị trí khác nhau trong một lượt chạy Ansible

### 1.1. Control node: nơi điều phối Ansible

**Control node** là nơi tiến trình `ansible-playbook` chạy, đọc inventory, nạp playbook, roles, collections và nhiều plugin. Nó thường thực hiện những công việc như:

- Phân tích YAML, nạp FQCN/module, chọn hosts và tính toán biến.
- Đánh giá nhiều biểu thức Jinja2, lookup/filter và phần action plugin chạy phía controller.
- Tạo kết nối tới host, đóng gói/truyền module khi cần, nhận kết quả và gửi callback/log.
- Đọc file nguồn của `template`/`copy`, mở nguồn Vault hoặc credentials do nền tảng cấp.
- Điều phối `forks`, `serial`, `strategy`, retries và handlers.

Nếu đang dùng AWX/Automation Controller với **execution environment (EE)**, Ansible thường chạy **bên trong container thực thi**, không nhất thiết trong filesystem của host quản trị hoặc máy chủ chạy giao diện AWX. Do đó, `localhost` trong một task chạy local thường chỉ **môi trường thực thi của job**, không tự là máy vật lý chạy UI.

### 1.2. Máy đích: host được play chọn

**Managed target** (máy đích của play) là host khớp với `hosts:` và các giới hạn như `--limit`. Theo mặc định, Ansible kết nối tới host này để chạy task cần kết nối.

Ví dụ:

```yaml
---
- name: Kiểm tra các máy ứng dụng
  hosts: app
  gather_facts: false

  tasks:
    - name: Đọc thông tin hệ điều hành trên máy đích
      ansible.builtin.stat:
        path: /etc/os-release
      register: target_os_file
```

Nếu inventory nhóm `app` chứa `app01` và `app02`, task `stat` được thực thi trên từng máy đó qua connection plugin phù hợp. `inventory_hostname` là tên của máy đang được play xử lý.

### 1.3. Máy được ủy quyền: nơi một task được chuyển sang

**Delegated host** là host được chọn bằng `delegate_to:` cho **một task** (hoặc các task trong phạm vi được cấu hình). Nó có thể là `localhost`, một máy Linux khác như `diag01`, hoặc một endpoint khác mà connection plugin hỗ trợ.

```yaml
- name: Đọc thông tin hệ điều hành trên máy được ủy quyền
  ansible.builtin.stat:
    path: /etc/os-release
  delegate_to: diag01
  register: delegated_os_file
```

Play vẫn đang xử lý `app01`, nhưng module `stat` ở ví dụ này chạy **trên diag01**. Vì vậy:

- Máy đích của play vẫn là `app01`.
- Host thực thi module là `diag01`.
- Kết quả task mặc định vẫn được gắn vào ngữ cảnh của `app01`; ví dụ `delegated_os_file` được đăng ký trong lần xử lý `app01`.
- Thông tin kết nối, interpreter và nâng quyền của task ủy quyền được xác định theo **máy được ủy quyền**, không mặc định lấy từ `app01`.

**Ủy quyền không thay đổi topology của toàn play.** Task tiếp theo không có `delegate_to` lại chạy trên host đích ban đầu.

### Sơ đồ trách nhiệm

```mermaid
flowchart TD
    A["Control node / EE<br/>ansible-playbook, inventory,<br/>Jinja2, action plugin"] --> B{"Task trong play<br/>hosts: app"}
    B -->|"Không delegate_to"| C["app01: managed target<br/>module chạy trên host đích"]
    B -->|"delegate_to: diag01"| D["diag01: delegated host<br/>module chạy tại máy ủy quyền"]
    B -->|"delegate_to: localhost"| E["localhost của control runtime<br/>module chạy local"]
    D --> F["Có thể gọi API/dịch vụ khác<br/>qua mạng từ diag01"]
    E --> G["Có thể kiểm tra API/dịch vụ<br/>từ đường mạng controller"]
    C --> H["Trạng thái hệ thống trên app01"]
```

**Phân biệt quan trọng:** `delegate_to: diag01` **không biến diag01 thành SSH bastion tự động** cho mọi task nhắm tới `app01`. Nó chỉ chuyển nơi thực thi task được gắn keyword này. Muốn SSH đi qua bastion cần cấu hình connection/ProxyJump hoặc cơ chế proxy được hỗ trợ riêng.

## 2. Bảng nhận diện nơi xảy ra lỗi

| Dấu hiệu | Nơi cần kiểm tra đầu tiên | Nguyên nhân điển hình |
| --- | --- | --- |
| `ERROR!` khi nạp YAML, action/module hoặc role trước khi chạy task | **Control node/EE** | Sai YAML, thiếu collection/plugin, path, `ansible.cfg`, inventory hoặc biến được nạp. |
| `lookup('file', ...)` không tìm thấy file | **Control node/EE** | Đường dẫn file nguồn không nằm ở nơi Ansible đang chạy/mount. |
| Jinja2 báo `undefined variable` hoặc lỗi filter | **Thường là tầng điều phối/controller** | Biến sai tên, precedence, filter không tồn tại; chưa đủ bằng chứng host đích lỗi. |
| Task mặc định hiển thị `fatal: [app01]: UNREACHABLE!` | **Đường kết nối tới app01** | DNS, route, SSH, credential, host key, connection plugin. |
| Task ủy quyền hiển thị `fatal: [app01 -> diag01]: UNREACHABLE!` | **Đường kết nối từ controller tới diag01** | Delegated host không kết nối được hoặc sai connection credentials. |
| `MODULE FAILURE` khi chạy module Python mặc định trên `app01` | **Máy đích hoặc đường thực thi module** | Python đích thiếu/sai, thư viện, quyền thư mục tạm, SELinux hoặc lỗi module. |
| `MODULE FAILURE` với `delegate_to: diag01` | **Máy được ủy quyền và dependency của nó** | Python/thư viện/quyền của diag01, không phải mặc định của app01. |
| `Permission denied` ở task local/delegated | **User thực thi ở đúng vị trí đó** | Thiếu quyền trong EE hoặc trên diag01; `become` không đúng. |
| HTTP `403` ở task `uri` được delegate | **Nơi thực thi module và hệ thống API được gọi** | Token, proxy, TLS, quyền API; không chứng minh app01 có lỗi SSH. |
| Lỗi chỉ có khi chạy qua AWX mà local CLI chạy tốt | **EE, runner, mounts, inventory hoặc credentials** | Runtime khác Python/collections/path/network/secret. |

**Đừng quyết định chỉ dựa trên chuỗi lỗi.** Một thông báo chứa `app01` có thể đơn thuần là **nhãn host gốc của play**, trong khi `-> diag01` mới chỉ nơi task đã được ủy quyền. Cần nhìn **tên task, module, `delegate_to`, connection plugin và chi tiết traceback** để phân loại.

## 3. Hiểu kết quả `FAILED!` và `UNREACHABLE!`

Ansible thường phân biệt:

- **`FAILED!`:** một task thực thi và báo lỗi, hoặc logic Ansible báo thất bại. Ví dụ module không tìm thấy file, command trả mã lỗi, `assert` không đạt, cấu hình module không hợp lệ.
- **`UNREACHABLE!`:** Ansible không thể thiết lập hoặc duy trì kết nối tới host **mà task cần kết nối**. Đây có thể là host đích hoặc delegated host.
- **`skipped`:** task không chạy vì `when`, tags hoặc điều kiện khác. Đây **không phải bằng chứng thành công**.
- **`changed`:** task báo có thay đổi, không phải nhãn lỗi, và cũng không tự chứng minh thay đổi là đúng.

Ví dụ output **minh họa**, không phải kết quả chạy thật:

```text
TASK [Đọc metadata trên app01]
fatal: [app01]: UNREACHABLE! => {"msg": "SSH connection failed"}

TASK [Đọc metadata trên diag01]
fatal: [app01 -> diag01]: UNREACHABLE! => {"msg": "SSH connection failed"}

TASK [Đọc metadata trên localhost]
fatal: [app01 -> localhost]: FAILED! => {"msg": "Permission denied"}
```

Ở dòng thứ hai, recap có thể quy lỗi về `app01` vì đó là host đang được play xử lý, **nhưng đường SSH thất bại cần khảo sát là kết nối tới diag01**. Dòng thứ ba cần xem path, quyền user bên trong controller/EE và task local, thay vì vội sửa quyền trên app01.

`ignore_errors: true` chỉ xử lý một số trường hợp task trả về trạng thái failed; nó **không tự bỏ qua connection unreachable, lỗi cú pháp hoặc undefined variable**. `ignore_unreachable` có cơ chế riêng nhưng không nên bật để che mất những host chưa được kiểm tra. `meta: clear_host_errors` có thể tái kích hoạt các host đã bị đánh dấu unreachable cho lần thử tiếp theo; việc này không chữa lỗi kết nối gốc.

## 4. Biến `inventory_hostname`, `ansible_host` và ngữ cảnh ủy quyền

Hai tên rất dễ bị nhầm:

- **`inventory_hostname`** là tên của **host gốc đang được play xử lý**, kể cả khi task dùng `delegate_to`.
- **`ansible_host`** là địa chỉ dùng để kết nối trong ngữ cảnh tương ứng. Khi task được ủy quyền, **connection variables** như `ansible_host` phản ánh máy được ủy quyền theo quy tắc của Ansible, không nhất thiết là địa chỉ của host gốc.

Các lựa chọn interpreter, shell, `become` và kết nối của task được ủy quyền cũng được nội suy trong **ngữ cảnh delegated host**. Theo tài liệu Ansible, ngay cả `inventory_hostname_short` có thể phản ánh host được delegate, khác `inventory_hostname`.

Nếu cần lấy biến của host gốc trong một task đã delegate, dùng **`hostvars[inventory_hostname]`** và chỉ rõ khóa:

```yaml
- name: Kiểm tra thông tin inventory của máy đích từ localhost
  ansible.builtin.debug:
    msg:
      - "Host gốc: {{ inventory_hostname }}"
      - >-
        Địa chỉ khai báo cho host gốc:
        {{ hostvars[inventory_hostname].ansible_host
           | default(inventory_hostname) }}
```

`debug` là action được xử lý phía controller, **không cần và không có tác dụng giống một module remote khi đặt `delegate_to`**. Ví dụ trên chỉ cho thấy cách truy cập biến một cách tường minh; muốn chạy một tác vụ có kết nối trên delegated host, dùng module có hỗ trợ delegation.

### `delegate_facts` khác `delegate_to`

Nếu thu thập facts bằng `setup` trên `diag01` từ một play nhắm tới `app01`:

```yaml
- name: Thu thập facts từ diag01 và lưu cho chính diag01
  ansible.builtin.setup:
    gather_subset:
      - min
  delegate_to: diag01
  delegate_facts: true
```

`delegate_facts: true` yêu cầu facts được gắn vào host được ủy quyền, thay vì mặc định gắn vào host gốc trong ngữ cảnh task. Điều này giúp truy cập `hostvars['diag01'].ansible_facts` theo kết quả đã thu thập. **Không dùng `delegate_facts` như cách thay đổi nơi chạy task**; nơi chạy được chọn bởi `delegate_to`.

Với những tác vụ sử dụng `register`, cần hiểu biến kết quả thường được ghi trong ngữ cảnh host gốc của play, nên một task chạy trên diag01 có thể để lại `register` trên app01. Điều đó không biến kết quả thành facts của diag01.

## 5. Bài lab chẩn đoán ba vị trí bằng task chỉ đọc

Bài thực hành giả định có:

- **Control node** Linux hoặc EE có `ansible-core`, inventory và SSH credentials hợp lệ.
- **app01**: máy Linux đích của play, có SSH và Python.
- **diag01**: máy Linux riêng có SSH và Python, được cho phép nhận task ủy quyền.
- Cả hai máy có file `/etc/os-release` như phần lớn Linux hiện đại.

Đây là **lab chỉ đọc**: dùng `stat`, `command` đọc tên user, `ping` Ansible và `debug`. Không đổi package, firewall, service hay dữ liệu nghiệp vụ. Tên host và địa chỉ ví dụ dưới đây dùng miền, mạng dành cho tài liệu; **phải thay bằng máy thật có quyền truy cập trước khi chạy**.

### 5.1. Inventory xác định rõ cả ba đối tượng

**`inventory.yml`**:

```yaml
---
all:
  children:
    app:
      hosts:
        app01:
          ansible_host: 192.0.2.11
          ansible_user: automation
    helpers:
      hosts:
        diag01:
          ansible_host: 192.0.2.21
          ansible_user: diagnostic
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

Trong ví dụ:

- `app01` và `diag01` là **inventory aliases**, không phải địa chỉ IP. Module có kết nối sẽ dùng `ansible_host` tương ứng.
- `localhost` khai báo tường minh dùng connection local; interpreter được đặt theo Python đang chạy Ansible. Khi sử dụng EE, đây là Python trong EE.
- Nhóm `app` chỉ chứa `app01`. Host `diag01` **không cần nằm trong `hosts: app`** để được dùng làm delegated host, nhưng nên có mặt trong inventory để kiểm soát connection vars.
- Không đặt mật khẩu SSH hoặc `become` dạng rõ trong file; dùng SSH key/credential store và Ansible Vault khi thích hợp.

### 5.2. Kiểm tra phạm vi trước khi chạy

```bash
ansible --version
ansible-inventory -i inventory.yml --graph

ansible-playbook -i inventory.yml where.yml --syntax-check
ansible-playbook -i inventory.yml where.yml --list-hosts

# Ansible ping kiểm tra kết nối và Python/module execution,
# KHÔNG phải ICMP ping.
ansible -i inventory.yml app -m ansible.builtin.ping
ansible -i inventory.yml helpers -m ansible.builtin.ping
ansible -i inventory.yml localhost -m ansible.builtin.ping
```

Kết quả `--list-hosts` của play `hosts: app` sẽ liệt kê **app01**, không tự liệt kê diag01 chỉ vì một task bên trong được ủy quyền tới đó. Muốn thử kết nối diag01, phải kiểm tra nhóm `helpers` hoặc task delegate cụ thể.

### 5.3. Playbook đọc cùng một loại thông tin ở ba vị trí

**`where.yml`**:

```yaml
---
- name: Xác định task đang chạy trên máy nào
  hosts: app
  gather_facts: false

  tasks:
    - name: Đọc file hệ điều hành từ máy đích app01
      ansible.builtin.stat:
        path: /etc/os-release
      register: target_os

    - name: Đọc file hệ điều hành từ delegated host diag01
      ansible.builtin.stat:
        path: /etc/os-release
      delegate_to: diag01
      register: helper_os

    - name: Đọc file hệ điều hành từ controller runtime
      ansible.builtin.stat:
        path: /etc/os-release
      delegate_to: localhost
      register: controller_os

    - name: Đọc tên user thực thi module trên máy đích
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      register: target_identity
      changed_when: false

    - name: Đọc tên user thực thi module trên diag01
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      delegate_to: diag01
      register: helper_identity
      changed_when: false

    - name: Đọc tên user thực thi module trong controller runtime
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      delegate_to: localhost
      register: controller_identity
      changed_when: false

    - name: Kiểm tra ba phép đọc đã trả về kết quả
      ansible.builtin.assert:
        that:
          - target_os.stat.exists | default(false)
          - helper_os.stat.exists | default(false)
          - controller_os.stat.exists | default(false)
          - target_identity.rc == 0
          - helper_identity.rc == 0
          - controller_identity.rc == 0
        fail_msg: "Một trong các phép đọc tại ba vị trí đã thất bại"

    - name: In tóm tắt không chứa bí mật
      ansible.builtin.debug:
        msg:
          - "Host gốc của play: {{ inventory_hostname }}"
          - "User thực thi trên target: {{ target_identity.stdout }}"
          - "User thực thi trên helper: {{ helper_identity.stdout }}"
          - "User thực thi trên controller: {{ controller_identity.stdout }}"
          - >-
            Địa chỉ inventory của target:
            {{ hostvars[inventory_hostname].ansible_host
               | default(inventory_hostname) }}
```

**Cách diễn giải:**

- `target_os` và `target_identity` được lấy từ `app01`, vì không có `delegate_to`.
- `helper_os` và `helper_identity` được lấy từ `diag01`; quyền file và Python của **diag01** mới liên quan.
- `controller_os` và `controller_identity` được lấy trong môi trường chạy Ansible (`localhost`).
- Tất cả `register` trong ví dụ vẫn thuộc ngữ cảnh xử lý `app01`.
- Task `debug` chỉ tổng hợp **những giá trị không nhạy cảm**; nó không chạy lệnh `id` trên host khác.

Ví dụ sử dụng `/usr/bin/id` để tránh sự khác biệt `PATH` trên Linux; nếu một bản phân phối đặt executable ở vị trí khác, phải điều chỉnh theo môi trường được hỗ trợ. Nếu controller không có `/etc/os-release` (ví dụ phát triển trên macOS không dùng EE), phép `stat` local sẽ trả không tồn tại: đó là **khác biệt môi trường lab**, không phải lỗi app01.

### 5.4. Chạy một host để giảm phạm vi

```bash
ansible-playbook -i inventory.yml where.yml \
  --limit app01
```

Không dùng `-vvvv` ngay trên job chứa secret. Nếu mọi task thông thường hoạt động nhưng một task delegated lỗi, kiểm tra **đường SSH/Python/quyền của host tương ứng** trước khi thay đổi ứng dụng.

## 6. Quy trình khoanh vùng một lỗi theo lớp thực thi

Khi phát hiện lỗi ở production hoặc CI/CD, hãy cố định **danh tính của task và nơi chạy** trước khi chọn cách sửa:

```mermaid
flowchart TD
    A["Task/job thất bại"] --> B{"Đã đến bước kết nối/chạy task chưa?"}
    B -->|Chưa: parse/module/vars| C["Kiểm tra controller hoặc EE:<br/>YAML, collection, path, Jinja2"]
    B -->|Đã có task| D{"Task có delegate_to?"}
    D -->|Không| E["Kiểm tra đường tới target<br/>và runtime trên target"]
    D -->|Có| F["Kiểm tra delegated host:<br/>connection, Python, become"]
    E --> G{"Lỗi kết nối hay module?"}
    F --> G
    G -->|UNREACHABLE| H["DNS, SSH, credentials,<br/>host key, route, proxy"]
    G -->|FAILED| I["Module args, path, quyền,<br/>package, interpreter, API"]
    H --> J["Thử tối thiểu, không sửa production"]
    I --> J
    C --> J
    J --> K["Xác minh lại task và hậu điều kiện"]
```

### Bước 1 — Đọc đúng task gây lỗi

Xác định `TASK [name]`, module FQCN, file và dòng (nếu có), `delegate_to`, `when`, `become`, `connection`, `run_once` và host được hiển thị. Ví dụ `fatal: [app01 -> diag01]` không nên bị tóm tắt thành “app01 bị lỗi Python” khi module thực tế được đẩy sang diag01.

### Bước 2 — Kiểm tra công việc Ansible chưa đụng host

```bash
ansible-playbook -i inventory.yml where.yml --syntax-check
ansible-playbook -i inventory.yml where.yml --list-hosts
ansible-inventory -i inventory.yml --host app01
ansible-inventory -i inventory.yml --host diag01
```

Các lệnh giúp kiểm tra YAML, module lookup, host selection và biến inventory. **Chúng không xác minh SSH/độ đúng runtime**. Output của `ansible-inventory --host` có thể chứa dữ liệu nhạy cảm từ inventory/vars; chỉ dùng trên máy và log được cấp quyền, tránh in nguyên kết quả vào ticket công khai.

### Bước 3 — Kiểm tra kết nối trên đúng host thực thi

```bash
# Phép thử module Python trên target
ansible -i inventory.yml app01 -m ansible.builtin.ping

# Phép thử tương tự trên delegated host
ansible -i inventory.yml diag01 -m ansible.builtin.ping

# Kiểm tra local runtime của controller
ansible -i inventory.yml localhost -m ansible.builtin.ping
```

`ansible.builtin.ping` **không dùng ICMP**, mà kiểm tra khả năng gọi module trên kết nối Ansible. Nếu nó thất bại, tiếp tục phân biệt kết nối SSH với Python runtime bằng phép thử phù hợp.

Để xem SSH và kết nối cơ bản từ **control node** tới đúng địa chỉ, có thể dùng công cụ hệ điều hành hoặc ad-hoc:

```bash
# Chỉ chạy đối với host lab được cấp quyền; tránh command chứa secret.
ssh automation@192.0.2.11 'printf "connected\n"'

ssh diagnostic@192.0.2.21 'printf "connected\n"'
```

Hai lệnh SSH ở trên kiểm tra đường trực tiếp từ nơi bạn chạy chúng. **Không tự suy ra** khi chạy từ laptop rằng AWX EE cũng dùng cùng route, key, `known_hosts` hoặc proxy. Nếu job chạy qua EE, kiểm tra từ **đúng execution runtime** bằng công cụ và credential được cho phép.

### Bước 4 — Nếu cần, tách lỗi Python khỏi lỗi SSH

Module `ping` cần Python phù hợp trên Linux target hoặc delegated Linux host. Khi `ping` lỗi về Python nhưng SSH vẫn hoạt động, có thể dùng `ansible.builtin.raw` cho một lệnh chỉ đọc:

```bash
ansible -i inventory.yml app01 \
  -m ansible.builtin.raw \
  -a 'command -v python3'

ansible -i inventory.yml diag01 \
  -m ansible.builtin.raw \
  -a 'command -v python3'
```

`raw` có thể chạy qua shell kết nối mà không cần module Python trên Linux; vì vậy nó hữu ích để chẩn đoán bootstrap. Nếu `raw` chạy nhưng `ping` lỗi, kiểm tra đường interpreter và các dependency trên **đúng máy đó**. Nếu cả hai đều unreachable, ưu tiên DNS, route, SSH và credential trước khi cài Python.

**Không dùng `raw` làm giải pháp mặc định thay toàn bộ module khai báo trạng thái.** Nó ít khả năng hỗ trợ idempotency/check mode như các module chuyên dụng, và chính lệnh được truyền vẫn có thể thay đổi host nếu viết không cẩn thận.

### Bước 5 — Kiểm tra quyền và file tại vị trí chính xác

Một task đọc `/var/log/app.log` qua `delegate_to: diag01` sẽ tìm file **trên diag01**, không phải trên app01. Nếu cần đọc file trên máy đích, bỏ `delegate_to` hoặc dùng cơ chế chuyển file/thu thập log được thiết kế đúng.

Tương tự, `become: true` trên task delegate dùng đặc quyền ở **host thực thi được ủy quyền**. Thêm `become: true` vào play mà không đánh giá connection và user sẽ không tự sửa thiếu quyền ở một máy khác.

## 7. Lỗi control node: path, dependencies, Jinja2 và Vault

Những lỗi thường xuất hiện trước khi Ansible thực hiện module trên máy đích:

### 7.1. Không tìm được module hoặc collection

Thông báo dạng:

```text
ERROR! couldn't resolve module/action 'vendor.collection.module'
```

Phần nạp module/collection diễn ra ở **controller/EE**. Kiểm tra:

```bash
ansible --version
ansible-config dump --only-changed
ansible-galaxy collection list
ansible-doc ansible.builtin.stat
```

Nếu dùng FQCN của collection ngoài lõi, kiểm tra collection có trong đúng Python/Ansible runtime, đường collections và phiên bản `requires_ansible`. **Không cài Python package đó lên app01 chỉ vì module không được tìm thấy trên controller**.

### 7.2. File nguồn không có trong controller/EE

Ví dụ:

```yaml
- name: Ghi tệp cấu hình từ template của project
  ansible.builtin.template:
    src: templates/service.conf.j2
    dest: /etc/demo/service.conf
```

`src` của `template` thường được đọc từ dự án/role ở **control side**; `dest` là file **trên host thực thi module**. Nếu task được ủy quyền, `dest` trỏ tới delegated host. Lỗi “could not find or access templates/service.conf.j2” thường liên quan đường dẫn/mount của project ở controller/EE, không nhất thiết là thiếu thư mục `/etc/demo` trên target.

Một công cụ chạy trong EE có thể chỉ mount thư mục project nhất định. Nếu template, SSH key hoặc Vault file nằm ngoài vùng mount, việc file có trên laptop **không đủ**; phải kiểm tra khả năng truy cập thực tế từ job runtime.

### 7.3. Lỗi biến, filter và Jinja2

Một biểu thức như:

```yaml
- name: Hiển thị dữ liệu theo biến nhập
  ansible.builtin.debug:
    msg: "{{ requested_release }}"
```

có thể báo `requested_release is undefined` do thiếu biến trong inventory, group_vars, role defaults hoặc extra vars; điều này không chứng minh Python trên app01 gặp lỗi. Kiểm tra tên biến, thứ tự ưu tiên, scope và nơi template/filter chạy.

Dưới delegation, các biến phục vụ connection/interpreter/`become` được lấy từ delegated host. Khi cần một giá trị vốn thuộc host gốc, truy xuất tường minh bằng `hostvars[inventory_hostname]` thay vì suy ra từ `ansible_host` của task đang delegate.

### 7.4. Vault và secret source

Nếu lỗi là không giải mã được Vault hoặc không nạp được credential nguồn, ưu tiên kiểm tra **Vault ID, secret source, quyền truy cập trong EE/CI và config controller**. Lỗi có thể xảy ra trước khi host đích nhận bất kỳ thay đổi nào.

Không in toàn bộ `hostvars`, `extra_vars`, khóa hoặc output `ansible-vault view` vào ticket. Thực hiện chẩn đoán bằng metadata đã được làm sạch, và dùng `no_log: true`/`diff: false` cho task xử lý bí mật.

## 8. Lỗi delegated host: khác với lỗi app01 dù recap gắn app01

Giả sử một play triển khai ứng dụng lên `app01` nhưng gọi API từ `diag01`:

```yaml
- name: Kiểm tra dịch vụ thử nghiệm từ diag01
  ansible.builtin.uri:
    url: "https://api.staging.example.invalid/health"
    method: GET
    status_code: 200
    timeout: 5
    validate_certs: true
  delegate_to: diag01
  register: health_from_diag
```

Khi task này lỗi:

- `UNREACHABLE!` có thể là **controller không kết nối được tới diag01**.
- `FAILED!` do `python3`/`requests`/thư viện liên quan thường cần xem **module requirements trên diag01** (chi tiết phụ thuộc phiên bản module).
- `403` hoặc `503` từ API là lỗi **giao tiếp diag01 → API hoặc quyền/trạng thái API**, không chứng minh kết nối SSH tới app01 gặp sự cố.
- Lỗi TLS có thể do CA trust store, hostname certificate, proxy hoặc clock của **diag01**, vì request `uri` này thực hiện ở đó.

Khi thay `delegate_to: diag01` bằng `delegate_to: localhost`, đường mạng và môi trường thực thi thay đổi. Thành công trên localhost nhưng thất bại trên diag01 thường cho thấy khác biệt về DNS, route, firewall, proxy, CA hoặc credential tại nơi xuất phát request.

**Không tự đặt `validate_certs: false` để “sửa” một lỗi TLS**. Cần xác minh CA, DNS, certificate chain và các điều kiện xác thực. Tắt xác thực TLS có thể làm mất bảo vệ đường truyền.

### Delegation không tự cấp quyền

Các biến `ansible_user`, `ansible_become_user`, `ansible_python_interpreter` và connection settings của diag01 cần được cấu hình theo diag01. Nếu app01 có user `automation` và diag01 có user `diagnostic`, Ansible không nên giả định cùng một user hoặc cùng private key có quyền ở cả hai.

Kiểm tra inventory, RBAC và secret source. **Không nới lỏng sudo hoặc tắt host key checking** chỉ để vượt qua lỗi kết nối khi chưa biết nguyên nhân.

## 9. Lỗi máy đích: phân biệt kết nối, module và hậu điều kiện

Trên target gốc không được delegate, ba nhóm cần phân biệt:

### 9.1. Kết nối

Các triệu chứng như `Connection timed out`, `Permission denied (publickey)` hoặc `Host key verification failed` thường cần kiểm tra:

- `ansible_host`, DNS, route, port và bastion/proxy.
- User/SSH key/agent, mã xác thực, chính sách host key.
- `ansible_connection`, SSH options, timeout và firewall.
- Khác biệt đường mạng giữa laptop và AWX/EE.

**Lệnh `ssh` thành công ở laptop không chứng minh SSH trong EE thành công**, vì execution environment có thể không được cấp cùng agent, mount, CA hoặc đường mạng.

### 9.2. Runtime module và quyền

Khi connection đã được thiết lập nhưng module lỗi, cần phân biệt:

- Thiếu Python hoặc interpreter được chọn sai trên Linux đích.
- Module yêu cầu package/thư viện trên target mà EE chỉ cài ở controller.
- `become` lỗi do user, sudo policy hoặc thiếu mật khẩu.
- Target không có đường dẫn/file, filesystem read-only, SELinux/AppArmor hoặc hết dung lượng.
- Hệ điều hành/kiến trúc không hỗ trợ phiên bản module, role hoặc collection đang dùng.

Nếu module `ansible.builtin.copy` ghi `dest: /etc/demo/app.conf` lên app01, thiếu quyền ghi file là lỗi **app01**. Nếu cùng task được delegate sang diag01, lỗi thiếu quyền ghi lại là **diag01**. Nếu thông báo “không tìm thấy `src` local” ở controller, có thể đó lại là lớp **controller**. Nói cách khác, **một task có thể có nhiều pha thực thi và nhiều vị trí lỗi khác nhau**.

### 9.3. Hậu điều kiện và trạng thái nghiệp vụ

Job có thể báo `ok` hoặc `changed` mà trạng thái ứng dụng chưa khỏe. Ví dụ service restart thành công nhưng HTTP endpoint vẫn trả `500`. Khi đó lỗi nằm ở **hành vi ứng dụng/dependency**, không nhất thiết ở Ansible connection.

Sau khi sửa lỗi, dùng phép kiểm độc lập như `stat`, `assert`, `uri`, trạng thái systemd, log ứng dụng hoặc network telemetry đúng với hợp đồng cần chứng minh. Đừng đồng nhất mã thoát 0 của playbook với chất lượng cấu hình.

## 10. Những task không thể hoặc không cần được delegate

**Không phải mọi action đều có ý nghĩa khi thêm `delegate_to`.** Ansible có những action hoạt động phía controller hoặc không sử dụng connection, như:

- `ansible.builtin.debug`: hiển thị dữ liệu do controller xử lý.
- `ansible.builtin.add_host`: thay inventory trong bộ nhớ.
- Các action `include` theo khả năng/thuộc tính của từng plugin.

Với những action không có connection support, `delegate_to` không biến chúng thành module chạy ở máy khác. Đọc phần **Attributes/connection support** của action tương ứng trước khi kết luận.

Ngược lại, các module như `command`, `stat` hoặc `uri` thường chạy ở host đã chọn bởi connection hoặc `delegate_to`. `ansible.builtin.template` có bước render phía controller nhưng file đích được ghi ở máy thực thi module. Vì vậy, phân tích lỗi theo **pha**: nạp/render/chuyển file/kết nối/thực thi/xác minh.

## 11. Delegation, `run_once`, `serial` và lỗi cạnh tranh

Một lỗi khó thấy xuất hiện khi play chọn **nhiều host** cùng delegate một task về **một host chung**. Ví dụ mỗi app host đồng thời ghi cùng một file báo cáo trên diag01:

```yaml
- name: Ví dụ có nguy cơ tranh chấp, không dùng đồng thời
  ansible.builtin.copy:
    dest: /var/tmp/shared-status.txt
    content: "{{ inventory_hostname }}\n"
    mode: "0644"
  delegate_to: diag01
```

Nếu play xử lý app01, app02 và app03 song song, tất cả có thể ghi đè **cùng một file trên diag01**; kết quả cuối phụ thuộc thứ tự task và không phản ánh đúng danh sách host.

Cách giảm rủi ro:

- **Thiết kế output riêng theo host** khi cần: `/var/tmp/status-{{ inventory_hostname }}.txt`, đồng thời kiểm tra và chuẩn hóa tên file.
- Dùng `throttle: 1` trên task ghi vào shared resource nếu thao tác tuần tự có thể bảo đảm trạng thái.
- Thu thập dữ liệu vào biến/kết quả rồi tạo report trong một **play riêng có `hosts: diag01`** hoặc task tổng hợp có chủ đích.
- Với `run_once: true`, lưu ý khi play có `serial`: task có thể chạy **một lần cho mỗi batch**, không mặc định một lần cho toàn bộ inventory. Cần cấu trúc play/batch đúng mục đích.

`delegate_to` không tự loại bỏ khả năng song song do `forks` và strategy. Vì vậy, lỗi “file trên delegated host bị ghi sai” có thể là **race condition do nhiều host gốc**, không phải lỗi thư viện Python hoặc quyền file.

## 12. Bastion, proxy và mô hình mạng: tránh nhầm với delegation

Một câu hỏi thường gặp là: “Muốn Ansible cấu hình app01 qua máy jump, có nên đặt `delegate_to: jump01` không?”

**Không phải cách mặc định.** `delegate_to` yêu cầu thực thi chính task đó trên jump01. Nếu muốn module cấu hình app01 nhưng kết nối đi qua bastion, hãy dùng connection plugin/SSH proxy phù hợp, ví dụ `ProxyJump` hoặc `ProxyCommand` theo chính sách mạng. Khi đó:

- **Control node** tạo kết nối tới app01 **qua bastion**.
- **Module vẫn thực thi trên app01** với SSH thông thường.
- Bastion **chuyển tiếp kết nối**; nó không tự trở thành delegated host của task.

Nếu task thực sự cần gọi API chỉ truy cập được từ jump01, delegation sang jump01 có thể phù hợp. Cần xác định **mục tiêu là chạy code ở máy nào**, không chỉ nơi có thể mở route mạng.

Với network devices dùng `network_cli`, `netconf` hoặc `httpapi`, một số module có phần lớn logic chạy trên control node và dùng persistent connection tới thiết bị. Lỗi phải được phân tích theo plugin tương ứng; **không giả định Python tồn tại trên router/switch như Linux target**.

Đặc biệt, tài liệu chẩn đoán mạng Ansible cảnh báo việc bật `ANSIBLE_DEBUG` hoặc persistent connection logging có thể lộ secret. Từ `ansible-core` 2.22, một số cơ chế masking ở controller cũng không tự bảo vệ log phát sinh trong tiến trình `ansible-connection` tách biệt. Chỉ bật log sâu trên lab với credential giả và chính sách kiểm soát chặt.

## 13. Control node trong AWX/Controller và execution environment

Khi đổi môi trường từ CLI trên laptop sang AWX/Controller, “controller” cần được hiểu theo **runtime thật của job**, không chỉ hostname mà người dùng nhìn thấy trong giao diện.

| Thao tác | Khi dùng CLI cục bộ | Khi chạy trong EE của AWX |
| --- | --- | --- |
| `delegate_to: localhost` + `command` | Thường chạy trên máy CLI/control node. | Chạy trong runtime/container của job, không tự trên host AWX bên ngoài. |
| `lookup('file', '...')` | Đọc file từ môi trường controller/đường project cục bộ. | Đọc file từ project/mount được đưa vào EE. |
| `ansible-playbook --version` | Phản ánh bản cài trên laptop/venv. | Bản có trong EE image được chọn. |
| SSH tới diag01/app01 | Dùng key/agent/network của laptop. | Dùng credentials, mounts, CA, DNS và network được cấp cho EE. |
| Module cần thư viện Python controller | Lấy từ venv/Python host. | Lấy từ Python/packages trong EE. |
| Module Python trên managed Linux | Cần dependency ở target. | Vẫn cần dependency ở target. |

Khi sự cố **chỉ xuất hiện trong AWX**, nên kiểm tra project sync revision, EE image/digest, collections, inventory, credential injection, path mount, CA trust và kết nối từ execution runtime. Không mặc định sửa target khi khác biệt nằm ở môi trường điều khiển.

**Nguyên tắc bảo mật:** `no_log: true` và `diff: false` giảm rủi ro lộ dữ liệu qua output, nhưng không thay thế RBAC, quyền file ở target, Vault/secret manager hoặc kiểm soát logs trong EE. Không debug bằng cách in credential hoặc tắt host key checking mà thiếu đánh giá bảo mật.

## 14. Ma trận tình huống chẩn đoán nhanh

| Tình huống | Quan sát | Phân loại | Bước xử lý đầu tiên |
| --- | --- | --- | --- |
| `ansible-doc` không tìm thấy `cisco.ios.ios_interfaces` | Chưa khởi chạy task | Control node/EE | Kiểm tra collection và FQCN trong đúng runtime. |
| `lookup('file', '/secure/vars')` thất bại | Source không có trong EE | Control node/EE | Kiểm tra mount, path, quyền/secret source. |
| `[app01]: UNREACHABLE!` ở task `stat` thường | SSH tới app01 lỗi | Target connection path | Kiểm tra `ansible_host`, SSH, proxy, credentials. |
| `[app01 -> diag01]: UNREACHABLE!` | Không kết nối được helper | Delegated connection path | Dùng ad-hoc kiểm tra diag01 và inventory helper. |
| `[app01 -> diag01]: FAILED!`, Python không có | SSH helper được nhưng module lỗi | Delegated host | Kiểm tra interpreter/package trên diag01. |
| `[app01 -> localhost]: FAILED!`, file không ghi được | Task local đụng path hạn chế | Controller/EE | Kiểm tra user của job và filesystem container. |
| `uri` delegated thành công, API vẫn lỗi nghiệp vụ | HTTP 200 nhưng nội dung sai | API/hậu điều kiện | Bổ sung kiểm chứng response đúng hợp đồng. |
| Task `copy` thiếu `src` | File source không thấy | Thường controller/EE | Kiểm tra đường dẫn trong project/role, mount. |
| Task `copy` thiếu `dest` parent/permission | Không thể ghi file remote | Target hoặc delegate theo task | Kiểm tra path, owner, `become` ở nơi thực thi. |
| `setup` delegated trả facts lẫn vào app01 | Facts gắn host gốc | Fact delegation | Đánh giá `delegate_facts: true` và `hostvars`. |
| Report trên diag01 bị ghi đè | Nhiều host cùng ghi shared file | Concurrency | Dùng file riêng/throttle/tổng hợp trong play riêng. |
| CLI pass, AWX fails | Job runtime khác laptop | Controller/EE | So version, image, mount, network và credential. |

## 15. Những ngộ nhận thường gặp

**“Recap gắn app01 thì app01 luôn là máy lỗi.”** Không đúng khi task đã delegate. Host gốc và nơi thực thi có thể khác nhau; đọc ký hiệu `app01 -> diag01` và cấu hình task.

**“`delegate_to: localhost` nghĩa là chạy trên laptop của người viết.”** Không đúng nếu playbook chạy trong EE, runner hoặc một server CI. `localhost` là runtime chạy job tại thời điểm đó.

**“Thêm `delegate_to: jump01` sẽ làm SSH tới app01 đi qua jump01.”** Không đúng theo mặc định. Dùng proxy/bastion settings của connection khi mục đích là chuyển tiếp kết nối.

**“`ansible.builtin.ping` là ICMP.”** Không đúng. Nó kiểm tra kết nối Ansible và khả năng thực thi module, thường cần Python phù hợp trên Linux host.

**“ModuleNotFoundError luôn sửa bằng `pip install` vào controller.”** Không đúng. Cần đọc traceback và xác định module chạy trên controller, delegated host hay managed target.

**“Đặt `become: true` là đủ quyền ở mọi máy.”** Không đúng. Đặc quyền và credential gắn với user/host thực thi; delegation có thể sử dụng quyền khác.

**“`debug` có `delegate_to` thì được chạy trên delegated host.”** Không đúng với action không hỗ trợ connection/delegation; debug là action phía controller.

**“Một host unreachable có thể bỏ qua để tuyên bố rollout thành công.”** Không đúng nếu host đó thuộc phạm vi bắt buộc. Cần phân loại, khôi phục kết nối và kiểm chứng trạng thái thực.

## 16. Quy trình điều tra sự cố có kiểm soát

Khi một task Ansible lỗi, sử dụng checklist sau:

- [ ] Ghi nhận tên task, module FQCN, Git revision, Ansible/collection/EE version và job ID nếu có.
- [ ] Xác định `hosts`, `--limit`, `inventory_hostname` và đầy đủ số host bắt buộc.
- [ ] Kiểm tra task có `delegate_to` hay không; nếu có, xác định delegated host và connection settings.
- [ ] Phân biệt lỗi **parse/controller**, **UNREACHABLE** và **FAILED sau thực thi**.
- [ ] Kiểm tra `ansible-inventory` và `--list-hosts` trước khi thử thay đổi trên target.
- [ ] Nếu lỗi kết nối, dùng ad-hoc `ansible.builtin.ping` trên **đúng host cần kết nối**.
- [ ] Nếu nghi thiếu Python remote, thử `ansible.builtin.raw` chỉ đọc trong lab.
- [ ] Nếu lỗi path/template/lookup, xác định file được đọc ở controller/EE hay ghi tại target/delegate.
- [ ] Nếu lỗi quyền, kiểm tra user và `become` của **nơi thực thi thực tế**, không dùng credentials mở rộng tùy tiện.
- [ ] Với delegation, kiểm tra `hostvars[inventory_hostname]` và ý nghĩa `ansible_host` trong ngữ cảnh hiện hành.
- [ ] Với facts, xác nhận có cần `delegate_facts: true` hay không.
- [ ] Với shared delegated resource, kiểm tra tranh chấp do `forks`/`serial`/`run_once`/`throttle`.
- [ ] Khi dùng bastion hoặc network device, kiểm tra connection plugin và proxy path, không lấy delegation làm giải pháp mặc định.
- [ ] Bảo vệ bí mật: không in toàn bộ vars, credential, raw debug logs hoặc payload nhạy cảm vào ticket.
- [ ] Sau khi sửa, chạy lại phạm vi hẹp, đọc trạng thái thực tế, kiểm tra idempotency và chỉ mở rộng rollout khi đã có bằng chứng.

**Kết luận:** trong Ansible, **host được chọn để quản lý**, **host thực thi module** và **nơi điều phối task** có thể khác nhau. `inventory_hostname` giúp nhận diện host gốc; `delegate_to` thay đổi nơi thực thi một task; còn lookup, Jinja2, action plugin, kết nối, module Python và API có thể tạo ra lỗi ở những tầng khác nhau. Chẩn đoán đúng bắt đầu bằng việc xác định **task chạy ở đâu và thực hiện pha nào**, rồi mới quyết định sửa controller/EE, delegated host, target hay dịch vụ phụ thuộc. Nhờ vậy, việc xử lý sự cố vừa chính xác, vừa tránh thay đổi hoặc nới rộng quyền trên những máy không liên quan.

### Tài liệu chính thức

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Error handling: failed, unreachable và clear_host_errors](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Connection methods and details](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html)
- [Ansible — Inventory variables, ansible_host và hostvars](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — ansible-playbook CLI, syntax-check, list-hosts và limit](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Network Debug and Troubleshooting Guide](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html)
- [Ansible — ansible.builtin.ping](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible — ansible.builtin.raw](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
