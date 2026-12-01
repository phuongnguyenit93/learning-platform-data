# Phân biệt thứ tự ưu tiên cấu hình, tùy chọn dòng lệnh và biến trong Ansible

## 1. Vì sao cùng một thiết lập lại có nhiều giá trị?

Trong môi trường Ansible, người vận hành có thể khai báo một giá trị trong `ansible.cfg`, đặt biến môi trường trên **control node** (máy chạy Ansible), truyền tùy chọn khi chạy `ansible-playbook`, viết từ khóa trong playbook hoặc cung cấp biến từ inventory. Nếu các nguồn cùng chỉ đến **một hành vi** nhưng giá trị khác nhau, Ansible cần quy tắc để chọn giá trị có hiệu lực.

Ví dụ, bạn cấu hình `remote_user = automation` trong `ansible.cfg`, chạy playbook với `-u deploy` nhưng Ansible vẫn kết nối bằng tài khoản `ansible_user` được đặt trong inventory. Điều đó có thể là kết quả đúng của **thứ tự ưu tiên (precedence)**, chứ không nhất thiết là Ansible bỏ qua dòng lệnh.

Việc phân biệt các lớp cấu hình đặc biệt hữu ích khi học quản lý nhiều máy bằng inventory, playbook, roles, collections và Jinja2. Nó giúp trả lời:

- **Ansible lấy giá trị từ đâu?** Tệp cấu hình, môi trường điều khiển, dòng lệnh, keyword hay biến?
- **Giá trị nào thắng khi có xung đột?** Phải xét nguồn, phạm vi và loại thiết lập.
- **Làm sao kiểm chứng?** Dùng công cụ đọc cấu hình, inventory và quan sát đúng ngữ cảnh chạy.

Điều kiện quan trọng: chỉ so sánh thứ tự ưu tiên khi các giá trị **cùng chi phối một thiết lập**. `forks` (số tiến trình song song), `ansible_user` (tài khoản kết nối) và `nginx_port` (biến ứng dụng) là ba thiết lập khác nhau, không thể xếp chung rồi lấy giá trị lớn nhất hoặc giá trị có độ ưu tiên cao nhất.

## 2. Bức tranh tổng thể: năm nhóm ưu tiên

Ở mức khái quát, Ansible phân biệt các nhóm nguồn sau, từ **thấp đến cao**:

| Mức | Nhóm nguồn | Ví dụ | Ý nghĩa |
|---|---|---|---|
| 1 | **Configuration settings** | `ansible.cfg`, `ANSIBLE_FORKS` | Giá trị mặc định cho cách Ansible vận hành |
| 2 | **Command-line options** | `-u`, `-f`, `-b` | Tùy chọn điều khiển phiên chạy |
| 3 | **Playbook keywords** | `remote_user`, `become`, `connection` | Khai báo cách chạy tại cấp play/block/task |
| 4 | **Variables** | `ansible_user`, `ansible_become`, biến inventory/play/role | Dữ liệu có thể điều khiển cả kết nối và nội dung tác vụ |
| 5 | **Direct assignment** | Tham số truyền trực tiếp cho một plugin, khi plugin hỗ trợ | Thiết lập ngay tại lời gọi cụ thể |

~~~mermaid
flowchart BT
    A["1. Configuration settings\nansible.cfg, ANSIBLE_*"] --> B["2. Tùy chọn dòng lệnh\n-u, -f, -b"]
    B --> C["3. Playbook keywords\nremote_user, become"]
    C --> D["4. Variables\nansible_user, ansible_become, ..."]
    D --> E["5. Direct assignment\ntham số trực tiếp cho plugin"]
~~~

Sơ đồ mô tả **ưu tiên chung của các loại thiết lập**. Nó không có nghĩa mỗi thiết lập đều tồn tại ở đủ cả năm nhóm. Chẳng hạn `forks` thường được điều khiển qua cấu hình hoặc tùy chọn dòng lệnh, còn `nginx_port` thường chỉ là biến do người viết playbook đặt. Direct assignment chủ yếu có ý nghĩa khi một plugin cho phép truyền giá trị trực tiếp tại lời gọi, không phải cách ghi đè phổ biến cho mọi task.

Đặc biệt, tùy chọn **`-e` / `--extra-vars` là ngoại lệ dễ gây nhầm**: tuy được viết trên dòng lệnh, nó **tạo biến có độ ưu tiên rất cao trong nhóm variables**, không vận hành giống mọi tùy chọn thông thường như `-u`.

## 3. Thứ tự ngay bên trong nhóm cấu hình

### 3.1. Ansible tìm `ansible.cfg` nào?

Theo thứ tự tìm kiếm thông dụng, Ansible sử dụng **tệp đầu tiên phù hợp**:

1. Đường dẫn trong biến môi trường `ANSIBLE_CONFIG`, nếu được đặt.
2. `ansible.cfg` ở thư mục làm việc hiện tại, nếu được phép sử dụng.
3. `~/.ansible.cfg` trong thư mục người dùng.
4. `/etc/ansible/ansible.cfg` ở vị trí toàn hệ thống trên các hệ Unix phổ biến.

Ansible không tự động gộp tất cả tệp trên thành một cấu hình lớn; tệp được chọn xác định lớp cấu hình tệp đang dùng. Vì lý do an toàn, Ansible có thể bỏ qua `ansible.cfg` ở thư mục làm việc có quyền ghi cho tất cả người dùng (*world-writable*).

Ví dụ `ansible.cfg` trong thư mục dự án:

~~~ini
[defaults]
inventory = ./inventory.yml
forks = 5
remote_user = automation
timeout = 20
~~~

`inventory` là đường dẫn inventory mặc định; `forks` điều khiển mức song song; `remote_user` là tên người dùng kết nối mặc định; `timeout` là một thiết lập thời gian chờ kết nối. Các giá trị này là điểm khởi đầu, có thể bị nguồn khác ghi đè theo quy tắc của từng thiết lập.

### 3.2. Biến môi trường `ANSIBLE_*` có thể ghi đè nội dung trong tệp

Nếu một thiết lập hỗ trợ biến môi trường tương ứng thì giá trị môi trường trên control node thường có ưu tiên cao hơn giá trị của chính thiết lập đó trong `ansible.cfg`.

Ví dụ:

~~~bash
# Ví dụ dành cho shell Bash trên control node
export ANSIBLE_FORKS=10
ansible-config dump --only-changed
~~~

Trong ví dụ này, `forks = 5` ở `ansible.cfg` được thay bởi `ANSIBLE_FORKS=10` cho phiên thực thi. Còn nếu chạy với `-f 20` thì tùy chọn dòng lệnh đặt số fork thành 20:

~~~bash
ansible-playbook -i inventory.yml site.yml -f 20
~~~

| Nguồn `forks` hiện có | Giá trị có hiệu lực |
|---|---:|
| Chỉ có `ansible.cfg`: `forks = 5` | 5 |
| Thêm `ANSIBLE_FORKS=10` | 10 |
| Thêm tiếp tùy chọn `-f 20` | 20 |

Hai biến môi trường dễ nhầm cần tách biệt:

- `ANSIBLE_CONFIG` **chọn đường dẫn tệp cấu hình**, không đặt trực tiếp `forks` hay tài khoản SSH.
- `ANSIBLE_FORKS` **đặt một giá trị cấu hình cụ thể**, không chọn tệp cấu hình.

Trong PowerShell, cách đặt biến môi trường khác với Bash:

~~~powershell
$env:ANSIBLE_FORKS = '10'
~~~

Lệnh PowerShell trên chỉ minh họa cú pháp thiết lập biến môi trường; Ansible thường được chạy trên môi trường Linux, WSL hoặc một control node hỗ trợ phù hợp.

## 4. Tùy chọn dòng lệnh: phân biệt điều khiển phiên chạy với truyền biến

Nhiều tùy chọn dòng lệnh ghi đè giá trị cấu hình tương ứng trong phiên chạy hiện tại:

| Tùy chọn | Tác dụng chính | Điểm cần nhớ |
|---|---|---|
| `-i inventory.yml` | Chỉ định nguồn inventory | Chọn dữ liệu host/group cho phiên chạy |
| `-u deploy` | Chỉ định người dùng kết nối | Có thể bị `remote_user` và biến kết nối có độ ưu tiên cao hơn thay thế |
| `-f 20` | Đặt mức song song (`forks`) | Ghi đè giá trị từ tệp cấu hình và môi trường tương ứng |
| `-b` / `--become` | Bật yêu cầu nâng quyền | Keyword và biến liên quan có thể điều khiển lại việc nâng quyền |
| `--limit web01` | Thu hẹp tập host | Lọc host, không ghi lại inventory |
| `--check`, `--diff` | Yêu cầu dự đoán thay đổi và xem diff | Không mặc định được coi là “biến cao hơn biến trong play” |
| `-e @override.yml` | Nạp extra variables | Giá trị vào nhóm biến và có ưu tiên rất cao |

Không nên đánh đồng “tùy chọn được ghi sau cùng trong câu lệnh” với “luôn thắng mọi nguồn”. Đối với nhiều tùy chọn đơn giá trị lặp lại trong cùng một lời gọi, giá trị xuất hiện sau có thể được chọn; tuy nhiên một keyword hoặc biến cùng chức năng vẫn có thể ghi đè kết quả. Các tùy chọn như `-i`, `-e` có thể tích lũy nhiều nguồn nên cũng không tuân theo một quy tắc “chỉ lấy mục cuối” cho toàn bộ đầu vào.

Ví dụ:

~~~bash
ansible-playbook \
  -i inventory.yml \
  site.yml \
  -u cli_user \
  --limit web01 \
  --check \
  --diff
~~~

Lệnh trên chọn inventory, thu hẹp đối tượng còn `web01` và yêu cầu kiểm tra thay đổi; `-u cli_user` chỉ là một nguồn giá trị cho người dùng kết nối. Nếu inventory định nghĩa `ansible_user`, giá trị kết nối cuối cùng có thể khác `cli_user`.

## 5. Keyword trong playbook nằm trên tùy chọn thường, dưới biến

Một playbook có thể khai báo những keyword điều khiển cách Ansible làm việc:

~~~yaml
- name: Cấu hình máy chủ web
  hosts: web
  remote_user: play_user
  become: true
  connection: ssh
  tasks:
    - name: Xem máy đang được cấu hình
      ansible.builtin.debug:
        msg: "Host: {{ inventory_hostname }}"
~~~

Trong tình huống kết nối SSH thông thường, keyword `remote_user: play_user` có mức ưu tiên cao hơn tùy chọn `-u cli_user`. Tuy nhiên, nếu host có biến kết nối `ansible_user: inventory_user` thì biến này có thể thắng cả hai nguồn trước.

Keyword có **phạm vi**: giá trị ở play có thể được kế thừa xuống block/task; nếu cùng keyword được đặt lại ở cấp phù hợp gần task hơn, giá trị tại đó có thể thay giá trị kế thừa. Ví dụ một task nằm trong play `become: true` nhưng có `become: false` sẽ không yêu cầu nâng quyền cho chính task ấy, trừ khi có biến điều khiển `become` ở mức ưu tiên cao hơn.

Đừng hiểu máy móc rằng “biến luôn ghi đè mọi keyword” khi chúng **không điều khiển cùng hành vi**: biến `nginx_port` không hề mâu thuẫn với keyword `remote_user`.

## 6. Biến có hệ thống ưu tiên riêng

Biến là dữ liệu động dùng trong biểu thức Jinja2, module, template và cả các tham số kết nối được Ansible ánh xạ qua biến chuyên biệt. Nguồn biến thường gặp gồm:

- **Role defaults**, chẳng hạn `roles/nginx/defaults/main.yml`: phù hợp cho giá trị có thể tùy chỉnh; độ ưu tiên thấp.
- **Inventory group vars và host vars**: dữ liệu dành cho một nhóm hoặc host cụ thể.
- **Play vars, task/block vars**, biến được truyền vào role và các nguồn biến trong quá trình chạy.
- **Registered vars, facts do `set_fact` tạo ra**, biến từ các hình thức include và các nguồn khác: được xử lý theo thứ tự ưu tiên chi tiết riêng.
- **Extra vars**, cung cấp bằng `-e` / `--extra-vars`: mức ưu tiên cao nhất trong hệ thống biến.

Thứ tự đầy đủ giữa mọi nguồn biến khá dài, nhất là khi có role, include, cache fact và nhiều plugin cung cấp biến. Để không nhầm, cần nhớ **độ ưu tiên theo nguồn** và **phạm vi tồn tại/khả dụng** là hai khía cạnh khác nhau. Ví dụ, `task vars` chỉ dùng ở ngữ cảnh task tương ứng; `host_vars` gắn với host; dữ liệu do `register` tạo ra phụ thuộc task đã chạy.

### Ví dụ: cùng tên biến, nhiều nguồn khác nhau

Role `nginx` có mặc định:

~~~yaml
# roles/nginx/defaults/main.yml
nginx_port: 80
~~~

Inventory chứa giá trị cho nhóm:

~~~yaml
# group_vars/web.yml
nginx_port: 8080
~~~

Giá trị riêng cho một host:

~~~yaml
# host_vars/web01.yml
nginx_port: 9090
~~~

Trong playbook:

~~~yaml
# site.yml
- name: Cấu hình máy chủ web
  hosts: web
  vars:
    nginx_port: 8000
  roles:
    - nginx
  tasks:
    - name: Xem cổng được chọn
      ansible.builtin.debug:
        msg: "Nginx port = {{ nginx_port }}"
~~~

Giả sử role `nginx` và các tệp biến được Ansible nạp đúng theo cấu trúc chuẩn, giá trị ở `vars` của play thắng các ví dụ `role defaults` và `host_vars` nêu trên. Với `web01`, task debug sẽ sử dụng **8000**, không phải 80, 8080 hay 9090.

Nếu cần áp dụng giá trị cho một lần chạy đặc biệt, tạo:

~~~yaml
# override.yml
nginx_port: 7070
~~~

và chạy:

~~~bash
ansible-playbook -i inventory.yml site.yml -e @override.yml
~~~

Khi đó `nginx_port` là **7070** do extra vars thắng `vars` của play trong trường hợp này.

| Nguồn đang xét | Giá trị `nginx_port` | Kết quả nếu không có nguồn ưu tiên cao hơn |
|---|---:|---|
| Role defaults | 80 | 80 |
| Group vars của `web` | 8080 | 8080 |
| Host vars của `web01` | 9090 | 9090 |
| Play vars | 8000 | 8000 |
| Extra vars (`-e @override.yml`) | 7070 | **7070** |

Đây là một chuỗi minh họa có kiểm soát, chưa đại diện cho mọi nguồn biến trong Ansible. Trong hệ thống thật, cần xét thêm các biến cấp task, role vars, role parameters, `set_fact`, `include_vars` và những nguồn liên quan.

### Lưu ý về kiểu dữ liệu với `-e`

Khi truyền kiểu `-e "nginx_port=8080"`, giá trị ở dạng `key=value` thường được Ansible coi là **chuỗi**. Nếu cần số, boolean, danh sách hoặc cấu trúc nhiều tầng với kiểu rõ ràng, nên dùng một tệp YAML/JSON hoặc truyền JSON phù hợp với cách escape của shell.

Ví dụ:

~~~yaml
# override.yml
nginx_port: 8080
nginx_enabled: true
nginx_allowed_cidrs:
  - 192.0.2.0/24
  - 198.51.100.0/24
~~~

Việc dùng `-e` cũng không đồng nghĩa với việc nên ghi bí mật trực tiếp lên dòng lệnh: tham số có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình. Với dữ liệu nhạy cảm, sử dụng Ansible Vault và quy trình quản lý bí mật thích hợp.

## 7. Tình huống dễ nhầm nhất: vì sao `-u` không đổi được người dùng SSH?

Xét bốn nguồn cùng chi phối người dùng kết nối:

**1. `ansible.cfg`:**

~~~ini
[defaults]
remote_user = config_user
~~~

**2. Inventory:**

~~~yaml
# inventory.yml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          ansible_user: inventory_user
~~~

**3. Playbook:**

~~~yaml
# site.yml
- name: Kiểm tra kết nối
  hosts: web
  remote_user: play_user
  gather_facts: false
  tasks:
    - name: Kiểm tra phiên kết nối
      ansible.builtin.ping:
~~~

**4. Lệnh chạy:**

~~~bash
ansible-playbook -i inventory.yml site.yml -u cli_user
~~~

Với kết nối SSH thông thường, Ansible sẽ chọn **`inventory_user`** cho `web01`, bởi vì `ansible_user` là biến kết nối có độ ưu tiên cao hơn keyword `remote_user`, tùy chọn `-u` và giá trị cấu hình ban đầu.

Thử thêm extra vars:

~~~bash
ansible-playbook -i inventory.yml site.yml \
  -u cli_user \
  -e ansible_user=extra_user
~~~

Lúc này, Ansible sẽ chọn **`extra_user`** theo giá trị extra vars. Các tên tài khoản và địa chỉ IP chỉ dùng để minh họa; muốn kết nối thành công cần tài khoản, khóa hoặc thông tin xác thực hợp lệ trên host thật.

| Nguồn người dùng kết nối | Giá trị | Thứ tự minh họa |
|---|---|---|
| Cấu hình mặc định | `config_user` | Thấp |
| Tùy chọn `-u` | `cli_user` | Cao hơn cấu hình |
| Keyword `remote_user` trong play | `play_user` | Cao hơn `-u` |
| Biến `ansible_user` ở inventory | `inventory_user` | Cao hơn keyword |
| Extra vars `-e ansible_user=...` | `extra_user` | Cao nhất trong các biến |

Một biến cùng loại như `ansible_connection`, `ansible_port` hoặc `ansible_become` cũng có thể thay đổi cách chạy tương ứng. Chúng phải được xét với thiết lập phù hợp, không lấy thứ tự ưu tiên của người dùng SSH rồi áp đặt cho mọi tham số khác.

## 8. Kiểm chứng từng lớp khi môi trường chạy sai dự đoán

### Bước 1: Xác định cấu hình Ansible thực sự nạp

~~~bash
ansible --version
ansible-config view
ansible-config dump --only-changed
~~~

`ansible --version` cung cấp thông tin phiên bản và đường dẫn cấu hình được nhận diện. `ansible-config view` hiển thị tệp cấu hình được sử dụng; `ansible-config dump --only-changed` giúp xem các cấu hình thay đổi so với mặc định, kèm nguồn khi có. Lệnh này **không giải quyết toàn bộ giá trị biến phát sinh từ host, play hoặc task**.

Khi nghi ngờ `ANSIBLE_CONFIG` đã trỏ tới tệp khác, hãy kiểm tra biến môi trường trên control node trước. Khi nghi ngờ giá trị `forks`, đối chiếu `ansible.cfg`, `ANSIBLE_FORKS` và tùy chọn `-f`.

### Bước 2: Xem inventory sau khi được nạp

~~~bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
~~~

`--graph` giúp kiểm tra host thuộc nhóm nào; `--host` giúp quan sát dữ liệu inventory đã được xử lý cho host được chọn. Kết quả này **không phải ảnh chụp toàn bộ ngữ cảnh biến của mọi task trong playbook**: play vars, task vars hoặc biến được sinh sau đó có thể làm thay đổi giá trị lúc chạy.

### Bước 3: Xác nhận đúng host và đúng play

~~~bash
ansible-playbook -i inventory.yml site.yml --list-hosts
ansible-playbook -i inventory.yml site.yml --list-tasks
~~~

Hai lệnh cho biết play nhắm tới host nào và những task Ansible có thể liệt kê tĩnh. Nếu `--limit` được dùng, cần tính cả bộ lọc đó; nó giới hạn host được chạy, không “thay đổi độ ưu tiên” của biến inventory.

### Bước 4: Quan sát giá trị trong đúng task

Nếu đang kiểm tra một biến ứng dụng không nhạy cảm, dùng một task debug ở nơi biến cần được sử dụng:

~~~yaml
- name: Kiểm tra giá trị cổng trong ngữ cảnh play
  ansible.builtin.debug:
    msg: "nginx_port={{ nginx_port }}"
~~~

Đối với giá trị kết nối hoặc nâng quyền, đọc các nguồn biến tương ứng và xem log của phiên chạy (có thể dùng `-vvv` ở môi trường kiểm thử). Hạn chế hiển thị thông tin bí mật; `debug` và log verbose có thể làm lộ giá trị nếu dùng thiếu kiểm soát.

### Bước 5: Dự đoán thay đổi trước khi chạy rộng

~~~bash
ansible-playbook -i inventory.yml site.yml \
  --limit web01 \
  --check \
  --diff
~~~

`--check` và `--diff` hỗ trợ đánh giá tác động nhưng tùy mức hỗ trợ của module và plugin; chúng không đảm bảo dự đoán chính xác cho tất cả lệnh tùy ý hoặc thao tác có tác dụng phụ. Nên thử trên một host hoặc môi trường kiểm thử phù hợp trước khi triển khai trên cả nhóm.

## 9. Các nhầm lẫn phổ biến và cách sửa

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Lệnh có `-u` thì luôn thắng.” | Biến `ansible_user` hoặc keyword `remote_user` có thể quyết định người dùng kết nối. |
| “Mọi thứ truyền trên CLI đều ưu tiên như nhau.” | `-e` sinh extra vars với độ ưu tiên khác `-u`, `-f`; `--limit` là bộ lọc host. |
| “Tất cả `ansible.cfg` đều được cộng dồn.” | Ansible chọn tệp cấu hình theo thứ tự tìm kiếm; biến môi trường và CLI có thể ghi đè các thiết lập tương ứng. |
| “Biến group luôn thắng biến host.” | Khi nguồn và phạm vi thích hợp, biến host thường ghi đè biến group; còn có các nguồn ưu tiên cao hơn. |
| “Role defaults sẽ thắng vì role được chạy sau.” | Role defaults có độ ưu tiên thấp, được thiết kế để người dùng dễ ghi đè. |
| “Biến `-e` chỉ có hiệu lực cho task đầu.” | Extra vars được cấp cho phiên chạy trong phạm vi phù hợp, không phải một task duy nhất. |
| “`environment:` trong playbook tương đương `ANSIBLE_FORKS`.” | `environment:` thường đặt biến môi trường cho tiến trình task trên host đích; `ANSIBLE_FORKS` là cấu hình Ansible trên control node. |
| “`ansible-inventory --host` thể hiện chắc chắn mọi giá trị cuối cùng.” | Công cụ này kiểm tra lớp inventory, không thay thế việc đánh giá biến trong ngữ cảnh play/task. |
| “Lệnh `--syntax-check` xác nhận quyền SSH và ưu tiên biến chính xác.” | Kiểm tra cú pháp không xác thực kết nối hoặc mọi hành vi runtime. |
| “Nếu biến có cùng tên thì chỉ cần xem tệp được đọc sau.” | Thứ tự ưu tiên còn phụ thuộc loại nguồn và phạm vi; không đơn thuần là thứ tự đọc tệp. |

## 10. Quy tắc thực hành khi thiết kế môi trường Ansible

Khi dự án có nhiều inventory cho `dev`, `staging` và `production`, nên xác định rõ nơi nào chịu trách nhiệm cho từng loại giá trị:

- Đặt cấu hình hoạt động chung như `forks`, thời gian chờ và tùy chọn mặc định phù hợp trong cấu hình của control node hoặc môi trường CI.
- Đặt thông tin host và khác biệt theo môi trường vào inventory cùng `group_vars` / `host_vars`; hạn chế khai báo cùng một giá trị ở quá nhiều nơi.
- Dùng keyword trong playbook cho ý định thực thi rõ ràng như `become`, `connection` và các tùy chọn ở cấp play/task.
- Đặt các giá trị role dễ tùy chỉnh trong `defaults/main.yml`; chỉ dùng nguồn biến có ưu tiên cao khi có lý do cụ thể.
- Dùng `-e` có chủ đích cho lần chạy hoặc pipeline cần ghi đè; lưu tệp biến có cấu trúc giúp kiểm soát kiểu dữ liệu.
- Trước khi kết luận một giá trị bị bỏ qua, xác định **tên thiết lập thực sự**, **nguồn hiện đang đặt nó** và **phạm vi nơi nó được sử dụng**.

Từ đó có thể đọc và giải quyết xung đột Ansible theo chuỗi: **xác định thiết lập → liệt kê các nguồn đang khai báo → so nhóm ưu tiên → so thứ tự trong nhóm biến nếu cần → kiểm tra giá trị trong ngữ cảnh thực thi**. Hiểu đúng chuỗi này giúp vận hành nhiều máy nhất quán và tránh việc thay đổi tùy chọn dòng lệnh nhưng kết quả thực tế lại khác dự kiến.
