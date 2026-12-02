# Phân biệt tên host trong inventory với địa chỉ máy đích

Trong Ansible, **tên host trong inventory** là định danh mà Ansible dùng để chọn máy và tra cứu biến; **địa chỉ máy đích** là hostname hoặc IP mà plugin kết nối dùng để tìm tới hệ thống cần quản lý. Hai giá trị này **có thể giống hoặc khác nhau**. Phân biệt rõ chúng giúp bạn viết playbook ổn định khi IP thay đổi, tổ chức nhiều nhóm máy, dùng biến Jinja2 đúng cách và xử lý lỗi SSH chính xác.

Bài học thuộc phần **Kết nối** của module tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung lấy kết nối SSH tới máy Linux làm ví dụ chính; các kết nối khác như thiết bị mạng, Windows hoặc API có thể dùng plugin và biến riêng.

## 1. Bốn tên gọi rất dễ bị nhầm

Giả sử bạn cần quản lý một web server. Nhóm vận hành gọi nó là `web-blue`, nhưng máy có IP `192.0.2.21` và hệ điều hành của nó tự nhận hostname là `prod-web-07`.

| Khái niệm | Ví dụ | Do đâu xác định? | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Tên inventory** (`inventory_hostname`) | `web-blue` | Tên khóa/alias khai báo trong inventory hoặc trả về bởi inventory plugin | Chọn host bằng `hosts`, hiển thị tên trong log, tra cứu `hostvars` và nhóm |
| **Đích kết nối** (`ansible_host`) | `192.0.2.21` | Biến kết nối nếu được khai báo; nếu bỏ qua thì thường dùng tên inventory làm đích | Xác định IP/hostname mà SSH hoặc plugin kết nối sử dụng |
| **Tên DNS** | `web07.internal.example` | Bản ghi DNS hoặc cơ chế phân giải tên của môi trường | Phân giải tên thành IP; có thể là giá trị của `ansible_host` |
| **Hostname của hệ điều hành** | `prod-web-07` | Cấu hình thực tế trên máy Linux đích | Thông tin hệ thống nhận được khi thu thập facts |

Các tên này là **những lớp thông tin khác nhau**:

- `inventory_hostname` luôn là tên mà Ansible biết về một host *trong inventory hiện tại*. Nó là định danh logic và không nhất thiết phân giải được bằng DNS.
- `ansible_host` là biến dùng để chỉ định endpoint kết nối. Nó có thể là **IP hoặc hostname**; giá trị không bắt buộc là IP.
- DNS chỉ giúp phân giải một tên dùng cho kết nối. Bản ghi DNS không tự động biến thành tên inventory.
- Hostname của hệ điều hành là thuộc tính của máy đang chạy. Ansible có thể lấy nó qua facts sau khi kết nối, nhưng hostname thực tế không quyết định `inventory_hostname`.

**Ví dụ quan trọng:** Một máy đích có thể được biểu diễn bằng `web-blue` trong inventory, được truy cập qua `192.0.2.21`, có bản ghi DNS `web07.internal.example` và có hostname hệ điều hành `prod-web-07` mà vẫn hoàn toàn hợp lệ.

Các địa chỉ thuộc dải `192.0.2.0/24` và tên `.example` trong bài chỉ dùng để minh họa. Khi thực hành, thay bằng IP, tên DNS và tài khoản từ môi trường lab được phép sử dụng.

## 2. Ansible chọn host và thiết lập kết nối theo hai bước

Hãy xem sơ đồ sau:

```text
Playbook: hosts: web
         |
         v
Inventory group [web]
    |                             |
    v                             v
web-blue                      web-green
inventory_hostname            inventory_hostname
    |                             |
    v                             v
ansible_host=192.0.2.21       ansible_host=web-green.internal.example
    |                             |
    +---- user, port, SSH key ----+
                  |
                  v
        SSH tới các máy đích
                  |
                  v
        Thực thi module trên máy
```

Có hai việc độc lập về mặt khái niệm:

1. **Nhận diện và chọn mục tiêu:** Ansible đọc `hosts: web`, tra inventory, tìm các host thuộc nhóm `web` là `web-blue` và `web-green`. Những tên này trở thành `inventory_hostname`.
2. **Thiết lập kết nối:** Với từng mục tiêu, plugin kết nối dùng `ansible_host` (nếu có), cùng `ansible_user`, `ansible_port`, SSH key và cấu hình liên quan để đi tới endpoint thực.

Vì vậy, đổi `ansible_host` từ IP cũ sang IP mới **không làm đổi tên host trong các play và log**. Ngược lại, đổi tên inventory là đổi định danh mà các host pattern và biểu thức truy xuất biến có thể đang phụ thuộc.

### 2.1. Ví dụ inventory dạng INI

Tạo file `inventory.ini`:

```ini
[web]
web-blue ansible_host=192.0.2.21 ansible_user=deploy ansible_port=22
web-green ansible_host=web-green.internal.example ansible_user=deploy

[database]
db-primary.internal.example ansible_user=deploy
```

Cách đọc ba dòng host:

| Tên inventory | Giá trị `ansible_host` | Đích SSH được dùng |
| --- | --- | --- |
| `web-blue` | `192.0.2.21` | `192.0.2.21` |
| `web-green` | `web-green.internal.example` | Tên DNS `web-green.internal.example`, sau đó được phân giải theo cấu hình máy điều khiển |
| `db-primary.internal.example` | Không khai báo | Ansible mặc định dùng `db-primary.internal.example` làm tên đích kết nối |

Dòng cuối minh họa một trường hợp **tên inventory đồng thời là hostname để kết nối**. Nó chỉ chạy được nếu máy điều khiển phân giải/tới được hostname này, kết nối được SSH và tài khoản có quyền hợp lệ.

Cú pháp `[web]` và `[database]` khai báo **nhóm**, không phải tên DNS hay địa chỉ đích. Mẫu `hosts: web` chọn cả hai host của nhóm `web`; `hosts: web-blue` chỉ chọn một host có đúng tên inventory `web-blue`.

### 2.2. Cùng nội dung dưới dạng YAML

Có thể biểu diễn các host tương tự trong `inventory.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-blue:
          ansible_host: 192.0.2.21
          ansible_user: deploy
          ansible_port: 22
        web-green:
          ansible_host: web-green.internal.example
          ansible_user: deploy
    database:
      hosts:
        db-primary.internal.example:
          ansible_user: deploy
```

Ở dạng YAML, **khóa nằm dưới `hosts:`** là tên inventory; `ansible_host` nằm bên trong là biến chỉ endpoint. Đừng nhầm khóa `hosts:` của inventory (nơi khai báo các host) với trường `hosts:` trong playbook (nơi viết host pattern để chọn host).

Hai file trên là **hai cách biểu diễn thay thế nhau** cho cùng một ví dụ. Trong bài thực hành bên dưới chỉ chọn một file inventory để tránh thêm host trùng khi không cần thiết.

## 3. Hiểu rõ các biến có tên gần giống nhau

### 3.1. `inventory_hostname`: định danh logic

`inventory_hostname` là biến đặc biệt (magic variable) được Ansible cung cấp cho từng host. Bạn không cần tự định nghĩa nó.

Ví dụ khi play chạy trên `web-blue`:

```yaml
- name: In ten host logic
  ansible.builtin.debug:
    msg: "Dang xu ly {{ inventory_hostname }}"
```

Kết quả thông báo là `Dang xu ly web-blue`, cho dù SSH thực tế đi tới địa chỉ `192.0.2.21`.

Các vị trí thường dùng tên inventory:

- Trường `hosts` trong play để chọn một host hoặc nhóm.
- Khóa của `hostvars`, ví dụ `hostvars['web-blue']`.
- Phần tử trong `groups['web']`.
- Nhãn hiển thị trong kết quả chạy task và `PLAY RECAP`.
- Tên file dưới `host_vars/` khi bạn tổ chức biến theo tên inventory.

Nên chọn tên inventory **ổn định, rõ vai trò và duy nhất** trong inventory. Định danh ổn định giúp playbook không phải sửa theo mỗi lần máy đổi địa chỉ mạng.

### 3.2. `ansible_host`: đích kết nối

`ansible_host` là **biến kết nối**, không phải tên của host trong inventory. Ví dụ:

```ini
web-blue ansible_host=192.0.2.21
```

Khi chọn `web-blue`, Ansible dùng `192.0.2.21` làm đích kết nối SSH (trong cấu hình SSH thông thường).

Nếu bỏ `ansible_host`, Ansible thường dùng chính `inventory_hostname` làm đích. Do đó `ansible_host` **không bắt buộc có mặt** trong host variables; đừng viết template giả định lúc nào cũng tra được `hostvars[...]['ansible_host']`.

Khi cần in địa chỉ đích mà vẫn hoạt động nếu `ansible_host` không được khai báo:

```yaml
- name: In diem ket noi
  ansible.builtin.debug:
    msg: "{{ ansible_host | default(inventory_hostname) }}"
```

Lưu ý: `ansible_host` chỉ chỉ định endpoint. Các biến khác còn quyết định **cách** kết nối: `ansible_connection` (plugin kết nối), `ansible_user` (tài khoản), `ansible_port` (cổng), `ansible_ssh_private_key_file` (khóa SSH, khi áp dụng) và tham số SSH nếu cần. Với jump host, VPN hoặc NAT, endpoint mà Ansible định địa chỉ có thể khác hostname/IP giao diện mạng nội bộ của máy đích.

### 3.3. `inventory_hostname_short` không phải hostname hệ điều hành

`inventory_hostname_short` là dạng ngắn suy ra từ `inventory_hostname` bằng cách lấy phần trước dấu chấm đầu tiên.

| `inventory_hostname` | `inventory_hostname_short` |
| --- | --- |
| `web-blue` | `web-blue` |
| `app-01.prod.example` | `app-01` |
| `192.0.2.21` | `192` |

Ví dụ cuối cho thấy dùng `inventory_hostname_short` để suy ra tên máy thực là một ý tưởng dễ gây lỗi khi tên inventory là IP. Đây chỉ là biến đổi trên **chuỗi tên inventory**, không phải truy vấn DNS hoặc hệ điều hành.

### 3.4. `ansible_hostname`, `ansible_fqdn` và facts

Khi bật `gather_facts: true` hoặc chạy module `ansible.builtin.setup`, Ansible cố gắng lấy thông tin từ máy được quản lý. Với máy Linux, các facts thường có:

- `ansible_facts['hostname']`: hostname ngắn mà hệ thống đích báo về.
- `ansible_facts['fqdn']`: tên đầy đủ (FQDN) mà hệ thống đích báo về khi thu thập được.
- Biến dạng cũ thường gặp `ansible_hostname` và `ansible_fqdn`: cách truy cập được cung cấp tùy cấu hình việc đưa facts vào namespace biến; ưu tiên `ansible_facts['hostname']` và `ansible_facts['fqdn']` trong ví dụ mới.

Chẳng hạn:

```text
inventory_hostname        = web-blue
ansible_host              = 192.0.2.21
ansible_facts['hostname'] = prod-web-07
ansible_facts['fqdn']     = prod-web-07.internal.example
```

Đây là kết quả giả định để so sánh, không phải dữ liệu Ansible luôn trả về. Nếu không thu thập facts, các khóa trên có thể chưa tồn tại. Giá trị FQDN phụ thuộc cấu hình hostname và phân giải tên trên hệ thống đích; không nên mặc định nó bằng `ansible_host`.

## 4. Chọn đúng tên khi viết playbook, biến và template

### 4.1. `hosts` chọn tên/nhóm trong inventory

Giả sử `inventory.ini` đã khai báo `web-blue`:

```yaml
---
- name: Kiem tra web-blue
  hosts: web-blue
  gather_facts: false
  tasks:
    - name: In host duoc chon
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
```

Bạn phải dùng `hosts: web-blue` hoặc `hosts: web` để chọn host đã khai báo. Ghi `hosts: 192.0.2.21` **không chọn được** `web-blue` chỉ vì IP đó xuất hiện trong `ansible_host`. Host pattern đối chiếu tên và nhóm inventory.

### 4.2. `hostvars` tra theo tên inventory

Để truy cập biến của `web-blue` từ một task:

```yaml
- name: Xem dia chi cua web-blue
  ansible.builtin.debug:
    msg: >-
      Host web-blue ket noi qua
      {{ hostvars['web-blue']['ansible_host'] | default('chua khai bao') }}
```

Biểu thức `hostvars['web-blue']` dùng **khóa inventory**, không dùng IP đích. Nếu `ansible_host` chưa được khai báo, biểu thức sử dụng `default` để hiển thị thông báo thay vì ngầm giả định có biến.

Với host trong nhóm, bạn cũng có thể duyệt `groups['web']` và lấy từng phần tử làm khóa `hostvars`. Đây là cơ sở để xây dựng template cấu hình dựa trên danh sách server.

### 4.3. Đừng đồng nhất tên logic với tên ứng dụng cần công bố

Tên inventory giúp Ansible quản lý hệ thống. Tên DNS mà trình duyệt, load balancer hoặc dịch vụ khác phải truy cập có thể là giá trị riêng, ví dụ `public_name: app.example`. Tránh tự động dùng `inventory_hostname` làm DNS public hoặc dùng `ansible_host` làm hostname SSL/TLS nếu thiết kế dịch vụ không quy định như vậy.

Ví dụ khi khai báo biến ứng dụng:

```yaml
# Bien ung dung (khong phai bien ket noi)
public_name: app.example
```

Trong một role cấu hình reverse proxy, bạn sẽ dùng `public_name` cho tên phục vụ ứng dụng. `ansible_host` chỉ phục vụ đường kết nối quản trị theo mục đích của inventory.

### 4.4. Đổi IP mà giữ tên logic

Trước khi đổi máy:

```ini
web-blue ansible_host=192.0.2.21
```

Sau khi thay IP máy (hoặc chuyển sang máy thay thế được quản lý theo cùng định danh):

```ini
web-blue ansible_host=192.0.2.45
```

Playbook vẫn dùng `hosts: web-blue`; `inventory_hostname` vẫn là `web-blue`; nơi cần cập nhật là endpoint kết nối. Cần bảo đảm khóa SSH, xác thực host key, quyền và trạng thái máy mới được kiểm tra theo quy trình trước khi triển khai thay đổi.

**Ngược lại**, nếu đổi khóa inventory từ `web-blue` thành `web-new`, bạn phải kiểm tra mọi host pattern, `host_vars`, biểu thức `hostvars['web-blue']`, template và tài liệu phụ thuộc vào tên cũ.

## 5. Kiểm tra bằng công cụ Ansible theo đúng lớp

Các lệnh sau dùng file `inventory.ini` tại mục 2. Thay tất cả địa chỉ và tên ví dụ bằng thông tin lab thật nếu cần kết nối SSH.

### 5.1. Xem danh sách host, nhóm và hostvars mà không SSH

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web-blue
ansible-inventory -i inventory.ini --host db-primary.internal.example
ansible-inventory -i inventory.ini --list
```

Ý nghĩa của từng lệnh:

| Lệnh | Dùng để xác định |
| --- | --- |
| `--graph` | Cấu trúc nhóm và **tên inventory** mà Ansible đã nạp |
| `--host web-blue` | Các biến inventory của `web-blue`, trong đó có `ansible_host` nếu đã khai báo |
| `--host db-primary.internal.example` | Biến của host dùng tên FQDN làm khóa inventory; có thể không có `ansible_host` |
| `--list` | Cấu trúc đầy đủ của inventory và các biến liên quan |

Những lệnh này giúp kiểm tra cách Ansible **đọc inventory**; chúng **không chứng minh kết nối SSH thành công** và không tự trả về hostname thực tế của hệ điều hành đích.

### 5.2. Xem tập host sẽ được playbook chọn

Giả sử có playbook `inspect-hosts.yml`:

```yaml
---
- name: So sanh ten inventory va diem ket noi
  hosts: web
  gather_facts: false

  tasks:
    - name: In thong tin tu inventory
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          inventory_short_name: "{{ inventory_hostname_short }}"
          connect_to: "{{ ansible_host | default(inventory_hostname) }}"
          connect_as_user: "{{ ansible_user | default('theo cau hinh ket noi') }}"
```

Kiểm tra cú pháp và lựa chọn host:

```bash
ansible-playbook -i inventory.ini inspect-hosts.yml --syntax-check
ansible-playbook -i inventory.ini inspect-hosts.yml --list-hosts
```

`--list-hosts` cho biết những host inventory nào khớp `hosts: web`. Nó không kiểm tra SSH hay giá trị hostname trên máy đích.

Sau đó có thể chạy `inspect-hosts.yml`. Vì task `debug` này không cần truy cập máy đích và `gather_facts: false`, kết quả hiển thị biến inventory **không phải bằng chứng** máy đích đã kết nối được.

### 5.3. Kiểm tra endpoint thực bằng SSH và Ansible ping

Khi có máy lab thật:

```bash
ssh -p 22 deploy@192.0.2.21 'hostname'
ansible -i inventory.ini web-blue -m ansible.builtin.ping
```

Nếu bạn dùng private key riêng, truyền đường dẫn khóa phù hợp, chẳng hạn:

```bash
ansible -i inventory.ini web-blue \
  -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519_ansible
```

SSH trực tiếp chứng minh bạn có thể liên hệ endpoint bằng user và phương thức xác thực đã chọn. Module `ansible.builtin.ping` kiểm tra việc kết nối và chạy module Ansible trên máy đích; nó **không gửi ICMP ping** và thường cần Python tương thích trên Linux đích.

### 5.4. Đối chiếu với hostname của Linux sau khi có kết nối

Tạo `inspect-facts.yml`:

```yaml
---
- name: So sanh ten logic, endpoint va ten Linux
  hosts: web
  gather_facts: true

  tasks:
    - name: In bon gia tri can phan biet
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          connection_target: "{{ ansible_host | default(inventory_hostname) }}"
          os_hostname: "{{ ansible_facts['hostname'] | default('khong co fact') }}"
          os_fqdn: "{{ ansible_facts['fqdn'] | default('khong co fact') }}"
```

Chạy trên host thử nghiệm đã cấu hình SSH:

```bash
ansible-playbook -i inventory.ini inspect-facts.yml \
  --limit web-blue \
  --private-key ~/.ssh/id_ed25519_ansible
```

Với `gather_facts: true`, Ansible thu thập facts từ máy đích trước khi chạy task. Nếu truy cập và thu thập facts thành công, bạn có thể nhìn thấy sự khác nhau giữa `inventory_name`, `connection_target`, `os_hostname` và `os_fqdn`. Lưu ý module `setup` cần Python phù hợp trên máy Linux và có thể báo lỗi trước khi chạy `debug` nếu môi trường chưa đáp ứng.

## 6. Tình huống thực tế và các nhầm lẫn phổ biến

### Tình huống A — Cùng một máy, nhiều cách đặt tên

Một máy được đặt tên `prod-web-07` trong Linux nhưng nhóm DevOps dùng `web-blue` trong inventory. Tình huống này bình thường: `web-blue` đại diện vai trò logic của máy; `prod-web-07` thể hiện tên do OS công bố. Không cần ép chúng giống nhau.

### Tình huống B — Cùng địa chỉ IP xuất hiện dưới hai alias

```ini
[web]
frontend-blue ansible_host=192.0.2.21
frontend-legacy ansible_host=192.0.2.21
```

Với Ansible, đây là **hai host inventory khác tên**, dù endpoint kết nối giống nhau. Một play chọn cả hai alias có thể áp dụng tác vụ **hai lần lên cùng endpoint**. Điều đó có thể làm tăng thời gian chạy, gây cạnh tranh thay đổi hoặc tác dụng phụ nếu task thiếu tính idempotent.

Việc một IP được dùng chung có thể là chủ đích trong môi trường đặc biệt, nhưng nếu hai alias thật ra là cùng một máy, nên kiểm tra inventory và tổ chức nhóm để tránh xử lý lặp ngoài ý muốn.

### Tình huống C — Hai máy có cùng hostname Linux

Hai VM có thể được tạo từ một image và cả hai vẫn báo `ansible_facts['hostname'] = 'template-vm'`. Nếu chúng được khai báo là `web-blue` và `web-green` trong inventory, Ansible vẫn nhận diện chúng là hai host logic riêng. Đây cũng là dấu hiệu cấu hình hostname của OS cần được xem xét, nhưng không làm thay đổi khóa inventory.

### Tình huống D — `ansible_host` là DNS, IP phía sau thay đổi

```ini
web-blue ansible_host=web-blue.internal.example
```

Địa chỉ IP của `web-blue.internal.example` có thể được thay đổi qua DNS mà tên inventory không đổi. Máy điều khiển phải phân giải tên DNS đúng tại thời điểm kết nối, và hệ thống đích/SSH host key phải khớp với máy bạn định quản lý.

### Tình huống E — Kết nối qua jump host

Trong một mạng tách lớp, SSH có thể cần đi qua bastion:

```ini
[web]
web-private ansible_host=10.10.2.15 ansible_user=deploy
```

Địa chỉ `10.10.2.15` khi đó có thể chỉ được truy cập qua VPN hoặc SSH ProxyJump. Bạn vẫn dùng `web-private` trong playbook. Cơ chế định tuyến và SSH qua bastion được cấu hình riêng; tên inventory không biến thành tên bastion và `ansible_host` vẫn là endpoint máy đích theo mô hình kết nối đã thiết lập.

### Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể gặp | Cách kiểm tra |
| --- | --- | --- |
| `Could not match supplied host pattern` | Dùng IP/FQDN trong `hosts` nhưng inventory khai báo alias khác | Chạy `ansible-inventory --graph`; dùng đúng host/nhóm inventory |
| `Could not resolve hostname web-blue` | Dùng alias không có DNS nhưng chưa đặt `ansible_host` | Xem `--host web-blue` và bổ sung IP/hostname kết nối hợp lệ |
| `Connection timed out` | Đích `ansible_host`, port, route, firewall hoặc VPN có vấn đề | Thử SSH tới đúng endpoint và kiểm tra TCP/port |
| `Permission denied (publickey)` | Sai `ansible_user`, khóa hoặc phân quyền SSH | Dùng `ssh -vv` với đúng tài khoản/khóa, đối chiếu inventory |
| `Host key verification failed` | Định danh SSH máy đích không khớp thông tin tin cậy đã ghi | Xác minh host key bằng nguồn đáng tin cậy, đặc biệt sau thay máy/IP |
| Template báo `'ansible_host' is undefined` | Host không có `ansible_host` và Ansible dùng tên inventory làm đích | Dùng `ansible_host | default(inventory_hostname)` khi cần giá trị dự phòng |
| `ansible_facts['hostname']` không tồn tại | Không gather facts hoặc gather không thành công | Xem `gather_facts`, kết nối/Python trên máy đích và cách lấy facts |
| Cùng một máy xuất hiện hai lần trong recap | Hai tên inventory khác nhau trỏ cùng một endpoint | Kiểm tra alias, IP và quan hệ nhóm trong inventory |

## 7. Bài tập tự kiểm tra

Cho inventory:

```ini
[app]
api-a ansible_host=192.0.2.31 ansible_user=deploy
api-b.internal.example ansible_user=deploy
api-c ansible_host=api-c.internal.example ansible_user=deploy
```

**Câu 1.** Playbook đặt `hosts: app` sẽ chạy trên bao nhiêu tên inventory?  
**Câu 2.** Nếu dùng `hosts: 192.0.2.31`, host `api-a` có được chọn không?  
**Câu 3.** Ansible sẽ thử kết nối `api-b.internal.example` qua tên nào nếu không đặt `ansible_host`?  
**Câu 4.** Giá trị `inventory_hostname` và `ansible_host` trên `api-c` lần lượt là gì?  
**Câu 5.** Nếu OS trên máy `api-a` báo hostname `app-node-18`, `inventory_hostname` có tự đổi theo không?

**Đáp án giải thích:**

1. Có **3** host: `api-a`, `api-b.internal.example`, `api-c`.
2. **Không**; mẫu `192.0.2.31` không khớp alias `api-a`, trừ khi inventory có một host khác được khai báo với chính tên đó.
3. Thử kết nối tới **`api-b.internal.example`**; trong cấu hình SSH thông thường máy điều khiển cần phân giải được tên này.
4. `inventory_hostname = api-c` và `ansible_host = api-c.internal.example`.
5. **Không**; `inventory_hostname` vẫn là `api-a`. Hostname OS là fact riêng, chỉ quan sát được khi thu thập facts thành công.

## 8. Ghi nhớ khi vận hành nhiều máy

- Chọn **tên inventory ổn định và duy nhất** để biểu diễn đối tượng cần quản lý.
- Dùng `ansible_host` khi **địa chỉ/hostname kết nối khác** với định danh inventory, hoặc khi muốn tách địa chỉ kết nối khỏi tên logic.
- Khi không khai báo `ansible_host`, mặc định tên inventory thường được dùng làm đích; bảo đảm DNS, định tuyến và SSH hoạt động.
- Dùng `inventory_hostname` và `groups`/`hostvars` để chọn và tham chiếu máy; dùng `ansible_facts['hostname']` khi cần **hostname do OS máy đích báo về**.
- Kiểm tra inventory bằng `ansible-inventory`, kiểm tra chọn host bằng `--list-hosts`, kiểm tra SSH bằng kết nối thật và kiểm tra facts bằng play có `gather_facts: true`.
- Khi đổi IP, DNS hoặc máy đích, kiểm tra lại kết nối, host key và quyền trước khi áp dụng playbook thay đổi cấu hình.

Nắm vững khác biệt giữa **định danh inventory**, **endpoint kết nối** và **hostname hệ điều hành** giúp bạn viết playbook, biến Jinja2 và cấu trúc roles đáng tin cậy ngay cả khi triển khai trên nhiều máy hoặc nhiều môi trường.

