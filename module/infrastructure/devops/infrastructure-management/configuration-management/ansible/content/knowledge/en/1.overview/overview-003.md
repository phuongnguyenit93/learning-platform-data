# Kiến trúc control node, managed node và mô hình điều khiển từ xa trong Ansible

Ansible là công cụ tự động hóa cấu hình hạ tầng theo mô hình **điều khiển từ một điểm thực thi đến nhiều máy đích**. Người vận hành mô tả trạng thái mong muốn bằng inventory, playbook, module và biến; Ansible kết nối tới từng máy phù hợp, thực hiện tác vụ và trả lại kết quả. Phần lớn trường hợp, máy được quản lý **không cần cài một agent Ansible chạy thường trực**.

Bài học thuộc mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, với mục tiêu làm chủ tự động hóa cấu hình bằng inventory, kết nối, playbook, module, Jinja2, roles, collections, Ansible Vault và kiểm tra thay đổi trước khi triển khai. Trọng tâm ở đây là hiểu **thành phần nào chạy ở đâu, dữ liệu và lệnh đi qua đâu, điều kiện nào phải thỏa mãn để điều khiển từ xa**.

## 1. Ba khái niệm nền tảng

| Thành phần | Bản chất | Trách nhiệm chính |
| --- | --- | --- |
| **Control node** (nút điều khiển) | Máy hoặc môi trường chạy Ansible, ví dụ máy Linux, máy quản trị, runner CI hay container Execution Environment | Đọc inventory và playbook; xử lý biến, template và plugin; chọn máy đích; thiết lập kết nối; điều phối tác vụ; thu thập kết quả |
| **Managed node** (nút được quản lý) | Máy chủ Linux/Unix, Windows, thiết bị mạng hoặc hệ thống đích khác | Cho phép Ansible kết nối bằng giao thức thích hợp và thực hiện thay đổi trong phạm vi quyền được cấp |
| **Inventory** (danh mục máy) | Nguồn dữ liệu mô tả máy đích và nhóm máy, thường ở dạng INI, YAML hoặc plugin inventory động | Ánh xạ tên logic tới địa chỉ, nhóm và biến kết nối; giúp playbook chọn đúng tập máy |

**Inventory không bắt buộc là một máy chủ riêng.** Nó là đầu vào được Ansible xử lý trên control node. Một inventory có thể là file trong Git, dữ liệu lấy từ hệ thống cloud hoặc dữ liệu do plugin tổng hợp.

Trong triển khai thông thường, Ansible được cài trên **control node**. Managed node không cần chạy `ansible-playbook`, không cần tự tải playbook và không cần duy trì một tiến trình Ansible để nhận lệnh.

### Sơ đồ tổng thể

```mermaid
flowchart TB
    source["Nguồn cấu hình<br/>inventory, playbook, roles, collections,<br/>biến và dữ liệu bí mật được bảo vệ"]
    control["CONTROL NODE<br/>ansible-core, Python, plugin kết nối,<br/>Jinja2, bộ điều phối và CLI"]
    linux["MANAGED NODE<br/>Linux / Unix"]
    windows["MANAGED NODE<br/>Windows"]
    network["MANAGED NODE<br/>Router / switch / thiết bị mạng"]

    source -->|"Đọc và dựng kế hoạch thực thi"| control
    control -->|"SSH"| linux
    control -->|"WinRM / PSRP"| windows
    control -->|"network_cli / httpapi / netconf"| network
    linux -.->|"Kết quả và trạng thái"| control
    windows -.->|"Kết quả và trạng thái"| control
    network -.->|"Kết quả và trạng thái"| control
```

Các mũi tên là **luồng điều khiển logic**; kết nối được thiết lập theo cấu hình của từng host và plugin. Không phải mọi loại managed node đều thực thi module theo cùng cơ chế.

## 2. Control node thực sự làm những gì?

Control node là nơi người vận hành chạy các lệnh như `ansible`, `ansible-playbook`, `ansible-inventory` và `ansible-vault`. Nó thường đảm nhiệm:

1. **Nạp cấu hình và chọn máy đích:** đọc `ansible.cfg`, inventory và host pattern trong `hosts:`; kết hợp biến từ inventory, playbook và các nguồn hợp lệ.
2. **Chuẩn bị tác vụ:** đọc playbook/roles/collections, giải quyết nội dung Jinja2, xác định module hoặc action plugin được gọi và tham số cho từng host.
3. **Mở kết nối:** chọn connection plugin dựa trên `ansible_connection` và cấu hình host; xác thực bằng SSH key, Kerberos, chứng thực WinRM hoặc cơ chế được hỗ trợ khác.
4. **Phân phối công việc:** sử dụng các tiến trình thực thi song song (forks), điều khiển thứ tự task, xử lý điều kiện, handlers và giới hạn số host được triển khai.
5. **Thu thập phản hồi:** nhận dữ liệu thành công/thất bại, giá trị `changed`, facts hoặc giá trị `register`; in recap và trả mã thoát cho hệ thống gọi.

Các **plugin** như inventory, connection, lookup, filter và callback thường chạy trên control node. Nhiều **module** Linux được chuyển tạm tới máy đích và chạy ở đó; trong khi một số action/plugin hoặc module chuyên dụng (đặc biệt trong tự động hóa thiết bị mạng) xử lý phần việc tại control node. Vì vậy, phát biểu “mọi code Ansible chạy trên máy đích” là không chính xác.

Control node không nhất thiết là một máy chủ cố định. Có thể dùng máy cá nhân để học, một runner của CI/CD để triển khai hoặc một Execution Environment chứa Ansible và các thư viện cần thiết. Nếu dùng nhiều control node, cần tự tổ chức nguồn inventory, phiên bản nội dung, quyền truy cập và điều phối chạy để tránh xung đột.

## 3. Managed node cần có những gì?

Managed node chỉ cần đáp ứng yêu cầu **của giao thức kết nối và module sẽ sử dụng**. Đây là điểm quan trọng khi thiết kế một hệ thống quản lý đồng thời Linux, Windows và thiết bị mạng.

| Loại managed node | Giao thức thường dùng | Điều kiện tiêu biểu | Lưu ý |
| --- | --- | --- | --- |
| **Linux/Unix** | SSH (`ansible.builtin.ssh`) | Có tài khoản đăng nhập, SSH server, quyền phù hợp; Python tương thích cho phần lớn module Python | Một số tác vụ bootstrap có thể dùng `raw` khi chưa có Python |
| **Windows** | WinRM hoặc PSRP | Đã cấu hình Windows remoting, tài khoản và cơ chế xác thực phù hợp; môi trường PowerShell cần thiết | Thường dùng module Windows, ví dụ thuộc collection `ansible.windows`; không giả định máy Windows cần Python như Linux |
| **Thiết bị mạng** | `network_cli`, `httpapi`, `netconf` hoặc kết nối do collection cung cấp | CLI/API mạng được bật, quyền cấu hình và collection phù hợp với nhà sản xuất | Module hoặc plugin mạng có thể chạy phần xử lý trên control node; không đòi hỏi Python trên router/switch |
| **Chính control node** | `local` | Có Ansible và quyền chạy lệnh cục bộ | Có thể thực thi tác vụ `hosts: localhost` với `connection: local` |

**Không cài agent** không có nghĩa là “không cần chuẩn bị máy đích”: phải có tuyến mạng, dịch vụ quản trị, xác thực, phân quyền, và runtime của module nếu module yêu cầu. Riêng control node thông thường cần một hệ điều hành kiểu Unix với Python và phiên bản `ansible-core` tương thích; Windows chạy trực tiếp không phải nền tảng control node được hỗ trợ theo cách cài thông thường, nhưng có thể dùng WSL.

Đối với Linux, tùy chính sách hệ thống, tài khoản SSH có thể chỉ có quyền thường; các task cần thao tác đặc quyền sẽ sử dụng `become: true` (thường qua `sudo`). Cần phân biệt rõ **kết nối thành công** với **đủ quyền thay đổi cấu hình**.

## 4. Mô hình điều khiển từ xa: push, agentless và kết nối theo nhu cầu

Trong mô hình Ansible phổ biến, control node **chủ động đẩy tác vụ** tới managed node:

1. Người vận hành hoặc pipeline yêu cầu chạy playbook trên control node.
2. Ansible xác định các host phù hợp trong inventory.
3. Với mỗi host cần xử lý, Ansible mở hoặc tái sử dụng kết nối quản trị từ control node tới host.
4. Ansible thực thi module hoặc gọi API/CLI qua plugin phù hợp.
5. Managed node trả về kết quả; Ansible so sánh trạng thái, tiếp tục task kế tiếp hoặc xử lý lỗi.

Với nhiều module Linux, Ansible chuẩn bị mã module và tham số, chuyển chúng tới managed node qua kết nối SSH, thực thi bằng Python, đọc kết quả rồi dọn phần tạm khi phù hợp. Với Windows, Ansible giao tiếp qua Windows remoting và dùng các cơ chế/module phù hợp với Windows. Với thiết bị mạng, nhiều thao tác được gửi qua lệnh hoặc API thay vì chuyển Python tới thiết bị.

**Agentless** nghĩa là đa số hệ thống không phải duy trì một dịch vụ Ansible riêng trên từng máy để nhận lệnh. Các dịch vụ có sẵn như SSH server hoặc WinRM vẫn phải hoạt động. `ansible-pull` là mô hình ngoại lệ, trong đó máy đích chủ động lấy nội dung và chạy Ansible cục bộ; đây không phải luồng push thông thường của `ansible-playbook`.

### Ranh giới thực thi cần ghi nhớ

| Công việc | Vị trí thường diễn ra |
| --- | --- |
| Đọc file playbook, inventory, roles và chọn host | Control node |
| Lookup dữ liệu, xử lý nhiều biểu thức Jinja2 và render nguồn của `template` | Control node |
| Đọc file nguồn của `copy` | Control node; nội dung được chuyển tới đích |
| Ghi file cấu hình, cài package, điều khiển service trên Linux | Managed node, thông qua module được thực thi từ xa |
| Gọi API quản trị của thiết bị mạng | Phụ thuộc connection/plugin/module; thường có logic chạy tại control node |
| Thực hiện task với `delegate_to: localhost` hoặc `connection: local` | Control node, nếu localhost chính là máy chạy Ansible |

Cần đọc tài liệu từng module khi cần biết chính xác runtime, quyền, yêu cầu Python/PowerShell và khả năng hỗ trợ `check mode`.

## 5. Ví dụ: một control node cấu hình hai web server

Giả sử có một máy quản trị đã cài Ansible, hai máy Ubuntu có SSH server, Python tương thích, tài khoản `deploy` có quyền `sudo` và kết nối mạng thông suốt. Hai địa chỉ IP dưới đây thuộc dải dành cho tài liệu minh họa; thay chúng bằng địa chỉ của môi trường thực tế.

**File `inventory.ini`** nằm trên control node:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[web:vars]
ansible_connection=ssh
```

Ở đây, `web01` và `web02` là **tên inventory**, `ansible_host` là địa chỉ thật dùng để kết nối, còn `web` là nhóm logic. Khi playbook chọn `hosts: web`, Ansible nhắm vào cả hai host. Biến `ansible_user` xác định tài khoản đăng nhập SSH; khóa SSH nên được quản lý bên ngoài file inventory, chẳng hạn qua SSH agent hoặc cấu hình SSH được kiểm soát.

**File `site.yml`** cũng nằm trên control node:

```yaml
---
- name: Cai dat va duy tri Nginx tren cac may Ubuntu
  hosts: web
  become: true
  tasks:
    - name: Bao dam goi Nginx da duoc cai
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true

    - name: Bao dam dich vu Nginx dang chay va khoi dong cung he thong
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Giải thích đường đi của tác vụ:

1. Control node đọc inventory và chọn nhóm `web`.
2. Control node xác thực SSH với `web01`, `web02`; dùng cơ chế `become` để chạy các thao tác yêu cầu quyền quản trị.
3. Trên mỗi máy Ubuntu, module `ansible.builtin.apt` bảo đảm package `nginx` được cài, sau đó `ansible.builtin.service` bảo đảm service chạy và được bật tự khởi động.
4. Mỗi host trả về kết quả từng task. Khi hệ thống đã ở trạng thái mong muốn, chạy lại thường cho kết quả `ok` mà không cần thay đổi; đó là tính **idempotent** mà module trạng thái mong muốn hướng tới.

> Ví dụ dùng `apt` nên dành cho Debian/Ubuntu. Với hệ điều hành khác, cần chọn module/package manager phù hợp. Ansible không tự đảm bảo mọi lệnh tùy ý đều idempotent.

### Quan sát trước khi thay đổi

Chạy các lệnh sau **trên control node** sau khi thay đúng địa chỉ, khóa SSH, quyền và nội dung phù hợp:

```bash
# Xem nhóm và thành viên theo inventory
ansible-inventory -i inventory.ini --graph

# Kiểm tra Ansible kết nối được và chạy module Python trên từng host
ansible -i inventory.ini web -m ansible.builtin.ping

# Kiểm tra cú pháp playbook mà chưa triển khai
ansible-playbook -i inventory.ini site.yml --syntax-check

# Mô phỏng thay đổi và xem diff khi module hỗ trợ
ansible-playbook -i inventory.ini site.yml --check --diff

# Triển khai thực tế trên một máy trong nhóm trước
ansible-playbook -i inventory.ini site.yml --limit web01
```

Lệnh `ansible.builtin.ping` **không gửi ICMP ping** như lệnh hệ điều hành; nó kiểm tra khả năng Ansible kết nối, thực thi module Python và nhận dữ liệu phản hồi. Nếu host không có Python phù hợp, kiểm tra này có thể thất bại dù SSH hoạt động. Ngược lại, `--syntax-check` chỉ kiểm tra cấu trúc, không chứng minh kết nối hay tác vụ thực tế sẽ thành công.

`--check` là chế độ dự báo thay đổi theo khả năng hỗ trợ của từng module, không phải bản sao chắc chắn của lần triển khai thật. `--diff` có thể hiển thị nội dung cấu hình nhạy cảm; chỉ bật trong môi trường và kênh log đủ an toàn.

## 6. Khi tăng từ hai máy lên hàng trăm máy

Ansible có thể làm việc với nhiều host trong một lần gọi. Ở chiến lược thực thi mặc định, các task được xử lý theo thứ tự của play, trong khi nhiều host có thể thực hiện cùng giai đoạn task song song tùy số **forks** và các giới hạn khác.

- **`forks`:** điều chỉnh số tiến trình làm việc song song từ control node; tăng quá cao có thể gây tải cho control node, mạng hoặc dịch vụ quản trị máy đích.
- **`serial`:** chia tập host thành các đợt, hữu ích khi rolling update để không thay đổi cả cụm cùng lúc.
- **`--limit`:** thu hẹp phạm vi host của một lần chạy, ví dụ chỉ `web01` hoặc một nhóm thử nghiệm.
- **`strategy`:** ảnh hưởng cách Ansible tiến qua các task giữa các host; chiến lược mặc định thường là `linear`.

Ví dụ, bổ sung `serial: 1` vào play khi cập nhật hai web server sẽ khiến mỗi đợt chỉ chứa một host. Điều này giúp giảm ảnh hưởng đồng thời, nhưng vẫn cần health check và cơ chế phục hồi riêng nếu ứng dụng yêu cầu tính sẵn sàng cao.

Control node cần có khả năng truy cập mạng **tới tất cả managed node thuộc phạm vi chạy**; các managed node thường không cần kết nối trực tiếp với nhau để Ansible thực hiện những task độc lập. Trường hợp mạng chia vùng có thể dùng bastion/jump host theo cấu hình SSH hoặc bố trí các runner phù hợp. Số host lớn làm tăng yêu cầu về quản lý inventory, thông tin xác thực, tốc độ kết nối và khả năng quan sát kết quả.

## 7. Kiến trúc truy cập và bảo mật

Vì control node có thể tác động tới nhiều hệ thống, đây là thành phần nhạy cảm về quyền quản trị. Tối thiểu cần thiết kế:

1. **Danh tính và xác thực:** sử dụng tài khoản dịch vụ/khóa SSH hoặc cơ chế quản trị tương ứng; không hardcode mật khẩu hay private key trong playbook, inventory hoặc repository.
2. **Quyền tối thiểu:** tài khoản kết nối chỉ có quyền cần thiết; sử dụng `become` cho các tác vụ cần nâng quyền, với quy tắc `sudo` hoặc chính sách tương đương đã được phê duyệt.
3. **Xác thực máy đích:** giữ cơ chế kiểm tra SSH host key và quản lý `known_hosts` để hạn chế nguy cơ kết nối nhầm hoặc bị giả mạo.
4. **Quản lý bí mật:** mã hóa dữ liệu nhạy cảm lưu tại nguồn bằng Ansible Vault hoặc tích hợp một hệ thống secret management. Vault bảo vệ dữ liệu khi lưu trữ; vẫn phải kiểm soát quyền truy cập khi giải mã, truyền đi và ghi log. Dùng `no_log: true` với task có dữ liệu cần che giấu.
5. **Kiểm soát thay đổi:** quản lý playbook, inventory và roles bằng version control, review trước khi chạy; dùng `--check`, `--diff`, triển khai thử với `--limit` và theo dõi recap/log phù hợp.

Tài khoản SSH có thể đăng nhập được chưa có nghĩa là đã có quyền sửa `/etc` hoặc quản lý service. Ngược lại, quyền `sudo` quá rộng trên hàng trăm máy khiến lỗi playbook gây ảnh hưởng trên diện lớn. Bảo vệ control node và phạm vi quyền là một phần của kiến trúc, không chỉ là thao tác cài đặt.

## 8. Đọc kết quả và khoanh vùng lỗi

Một lần chạy `ansible-playbook` thường có recap theo từng host với các chỉ số như `ok`, `changed`, `unreachable` và `failed`:

| Biểu hiện | Diễn giải | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| `UNREACHABLE` | Không thiết lập được đường điều khiển đến host | Inventory/địa chỉ/DNS, tuyến mạng, cổng SSH/WinRM, tài khoản, SSH host key hoặc chứng thực |
| `FAILED` | Đã cố thực hiện task nhưng task không thành công | Quyền `become`, Python/runtime, thiếu module/collection, tham số sai, package manager hoặc service lỗi |
| `CHANGED` | Module báo đã thực hiện thay đổi | Kiểm tra thay đổi có đúng trạng thái mong muốn và có đáp ứng tiêu chí triển khai hay không |
| `OK` (không thay đổi) | Task thành công và không báo thay đổi | Với module trạng thái mong muốn, thường là trạng thái đã đạt yêu cầu; vẫn nên kiểm tra chức năng ứng dụng nếu cần |

**Ví dụ phân biệt:** SSH từ control node tới `web01` kết nối được nhưng `ansible.builtin.ping` báo lỗi Python là vấn đề **khả năng thực thi module**; trong khi timeout tới cổng SSH là vấn đề **kết nối**. Sửa lỗi theo đúng tầng sẽ nhanh hơn thay đổi playbook một cách ngẫu nhiên.

## 9. Một số ngộ nhận thường gặp

**“Mỗi managed node phải cài Ansible.”** Không đúng với mô hình push thông thường. Cài Ansible trên control node; máy đích cung cấp giao thức quản trị và những dependency mà module cần.

**“Đã dùng SSH thì có thể chạy mọi module.”** Không. Giao thức kết nối, runtime của module và quyền hệ điều hành là các điều kiện độc lập. Nhiều module Linux cần Python tương thích và một số task cần `sudo`.

**“Inventory là danh sách IP cố định.”** Không nhất thiết. Inventory chứa hostname, nhóm và biến; nguồn có thể động, ví dụ plugin truy vấn hệ thống cloud.

**“Một playbook chỉ chạy trên một server.”** Một play có thể nhắm đến nhiều máy bằng host pattern. Các thiết lập như `forks`, `serial` và `--limit` quyết định phạm vi và nhịp triển khai.

**“Chạy lại playbook luôn không tạo thay đổi.”** Chỉ đúng khi từng task/module được thiết kế idempotent và trạng thái thực tế đã đúng. Các lệnh shell tùy ý hoặc thao tác mang tính sự kiện có thể cho kết quả khác.

## 10. Tự kiểm tra kiến thức

1. Playbook có `hosts: web`, còn inventory có `web01` và `web02` trong nhóm `web`. Thành phần nào quyết định host sẽ được chọn, và thành phần nào thực hiện kết nối?
2. Vì sao `ansible.builtin.ping` có thể thất bại trên một Linux host dù bạn đăng nhập SSH thủ công thành công?
3. Khi quản lý Windows và router cùng với Linux, vì sao không thể giả định mọi managed node đều cần Python và kết nối SSH?
4. Nếu sắp cập nhật 100 web server, nên phối hợp `--limit`, `serial` và `--check` như thế nào để giảm phạm vi ảnh hưởng?
5. Khi module báo `UNREACHABLE`, bước kiểm tra nào có ý nghĩa hơn: sửa task cài package hay kiểm tra kết nối/xác thực tới host?

**Điểm cốt lõi:** control node giữ logic điều phối, inventory quyết định danh sách và thông tin host, managed node cung cấp nơi thực thi thay đổi. Giao thức kết nối và runtime khác nhau giữa Linux, Windows và thiết bị mạng; các công cụ playbook, roles, collections, Jinja2 và Vault hoạt động trong cấu trúc này để tự động hóa nhiều máy nhất quán.

## Tài liệu tham khảo

- [Ansible: Getting started](https://docs.ansible.com/projects/ansible/latest/getting_started/index.html) — các thành phần control node, inventory, managed node.
- [Ansible: Basic concepts](https://docs.ansible.com/projects/ansible/latest/network/getting_started/basic_concepts.html) — play, task, module, plugin, role và collection.
- [Ansible: Installing Ansible](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html) — yêu cầu của control node và managed node.
- [Ansible: Architecture](https://docs.ansible.com/projects/ansible/latest/dev_guide/overview_architecture.html) — phân biệt module và plugin trong luồng thực thi.
