# Sử dụng nhóm all, ungrouped và bí danh host trong Ansible inventory

## 1. Vì sao cần hiểu ba khái niệm này?

Trong Ansible, **inventory** là nguồn dữ liệu xác định các máy được quản lý (*managed nodes*), nhóm máy và những biến liên quan. Khi chạy một playbook, Ansible dùng inventory để chọn host theo `hosts`, lấy thông tin kết nối và cung cấp biến cho các task, role và template Jinja2.

Ba khái niệm rất dễ nhầm khi bắt đầu quản lý nhiều máy:

- **`all`** là nhóm đặc biệt chứa **mọi host có trong inventory**.
- **`ungrouped`** là nhóm đặc biệt chứa các host **không thuộc nhóm nào khác ngoài `all`**.
- **Bí danh host (host alias)** là tên định danh logic của host trong inventory; địa chỉ dùng để kết nối có thể được đặt riêng qua biến `ansible_host`.

Hiểu đúng các khái niệm này giúp bạn kiểm soát phạm vi playbook, phát hiện máy chưa được phân nhóm, tổ chức biến theo nhóm và tránh chạy nhầm tác vụ lên cùng một máy nhiều lần.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| `all` | Inventory hiện có những host nào? | `web01`, `web02`, `db01`, `jump01` |
| `ungrouped` | Host nào chưa được gán vào nhóm chức năng nào? | `jump01` chưa thuộc `web` hoặc `db` |
| Host alias | Ansible gọi máy này bằng tên logic nào? | `web01` |
| `ansible_host` | Ansible dùng địa chỉ nào để kết nối tới host? | `192.0.2.11` |

**Lưu ý:** `all` và `ungrouped` là các nhóm mặc định do Ansible quản lý. Chúng là thành phần của mô hình inventory, không phải tên do người vận hành tự nghĩ ra để đặt cho một ứng dụng cụ thể.

## 2. Nhóm `all`: tập hợp mọi host

Mỗi host khai báo trong inventory đều là thành viên của nhóm `all`. Điều này đúng cả khi host được khai báo trực tiếp dưới `all.hosts` hoặc nằm trong nhóm con như `web`, `database`, `monitoring`.

Ví dụ inventory YAML:

~~~yaml
# inventory.yml
all:
  vars:
    ansible_user: deploy
  hosts:
    jump01:
      ansible_host: 192.0.2.30
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
    database:
      hosts:
        db01:
          ansible_host: 192.0.2.21
~~~

Inventory này có bốn host:

| Host trong inventory | Nhóm chức năng | Thuộc `all`? | Thuộc `ungrouped`? |
|---|---|---|---|
| `web01` | `web` | Có | Không |
| `web02` | `web` | Có | Không |
| `db01` | `database` | Có | Không |
| `jump01` | Chưa có nhóm chức năng | Có | Có |

Việc đặt `jump01` dưới `all.hosts` **không có nghĩa các host nằm dưới `all.children` sẽ bị loại khỏi `all`**. Tất cả bốn host đều thuộc nhóm này.

Sơ đồ quan hệ logic:

~~~mermaid
flowchart TD
    ALL["all: web01, web02, db01, jump01"]
    ALL --> WEB["web"]
    ALL --> DB["database"]
    ALL --> UNG["ungrouped"]
    WEB --> W1["web01"]
    WEB --> W2["web02"]
    DB --> D1["db01"]
    UNG --> J1["jump01"]
~~~

Các nhóm trong sơ đồ biểu diễn **quan hệ thành viên**. `ungrouped` được tính từ việc một host có thuộc nhóm nào khác hay không, chứ không cần khai báo thủ công từng host trong nhóm đó.

### Dùng `all` để chọn máy

Lệnh:

~~~bash
# Liệt kê các host thuộc toàn bộ inventory
ansible -i inventory.yml all --list-hosts
~~~

sẽ liệt kê `web01`, `web02`, `db01` và `jump01`. Một playbook:

~~~yaml
- name: Kiểm tra thông tin cơ bản trên toàn bộ inventory
  hosts: all
  gather_facts: false
  tasks:
    - name: Hiển thị tên host trong inventory
      ansible.builtin.debug:
        msg: "Inventory host: {{ inventory_hostname }}"
~~~

áp dụng task debug cho mọi host được chọn. Ví dụ sử dụng module `debug` và tắt thu thập facts để tập trung minh họa cách chọn host; những play khác có thể cần kết nối thực tế và quyền phù hợp.

**Cẩn trọng với `hosts: all`:** đây là phạm vi rất rộng. Nếu inventory chứa cả máy production, staging, database và bastion, play có thể chọn toàn bộ chúng. Chỉ dùng `all` khi tác vụ thực sự phù hợp với mọi máy, hoặc giới hạn phạm vi cụ thể khi chạy.

## 3. Nhóm `ungrouped`: nhận diện host chưa được phân loại

**`ungrouped` chứa host không thuộc bất kỳ nhóm nào ngoài `all`.** Nhóm này hữu ích khi kiểm tra chất lượng inventory hoặc xử lý máy mới chưa được đưa vào nhóm chức năng.

Trong ví dụ trên:

- `jump01` nằm ở `all.hosts` và không nằm trong `web` hay `database`, nên thuộc `ungrouped`.
- `web01` nằm trong `web` nên không thuộc `ungrouped`, dù `web01` vẫn thuộc `all`.
- `db01` nằm trong `database` nên cũng không thuộc `ungrouped`.

Để bổ sung `jump01` vào nhóm mới, có thể thêm phần sau bên dưới `all.children` đang có:

~~~yaml
# Bổ sung dưới all.children (giữ nguyên các nhóm web và database)
bastion:
  hosts:
    jump01:
      ansible_host: 192.0.2.30
~~~

Khi đó, `jump01` không còn thuộc `ungrouped`. Phần thêm này không thay thế hai nhóm `web` và `database` hoặc những host đã khai báo.

Điều kiện quyết định không phải vị trí dòng YAML, mà là **host có thuộc một nhóm nào khác `all` hay không**. Một host có thể thuộc nhiều nhóm; chỉ cần thuộc ít nhất một nhóm bổ sung thì nó không còn là `ungrouped`.

### Kiểm tra host chưa được phân nhóm

~~~bash
# Xem nhóm và các host thuộc từng nhóm
ansible-inventory -i inventory.yml --graph

# Chỉ liệt kê host không thuộc nhóm chức năng nào khác
ansible -i inventory.yml ungrouped --list-hosts
~~~

Với inventory ví dụ, lệnh thứ hai sẽ liệt kê `jump01`. Nếu bạn đã phân nhóm hết các host, `ungrouped` có thể rỗng; điều đó không có nghĩa `all` rỗng.

Một play chỉ chọn host chưa phân nhóm:

~~~yaml
- name: Phát hiện host chưa được phân nhóm
  hosts: ungrouped
  gather_facts: false
  tasks:
    - name: Thông báo host cần được phân loại
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} đang thuộc nhóm ungrouped"
~~~

Play này phục vụ kiểm tra inventory. Không nên mặc định `ungrouped` là một nhóm ứng dụng ổn định như `web` hay `database`; thành viên của nó thay đổi khi cách phân nhóm inventory thay đổi.

### Sai lầm: dùng `ungrouped` để diễn đạt “không phải web”

`ungrouped` **không tương đương** với tập hợp “tất cả host không thuộc nhóm `web`”. Ví dụ `db01` không thuộc `web` nhưng thuộc `database`, nên cũng **không** thuộc `ungrouped`.

Khi mục đích thật sự là chọn những host không thuộc `web`, có thể dùng host pattern phủ định:

~~~bash
# Liệt kê host có trong all nhưng không thuộc web
ansible -i inventory.yml 'all:!web' --list-hosts
~~~

Với inventory mẫu, kết quả gồm `db01` và `jump01`. Đặt pattern trong dấu nháy đơn giúp shell Bash xử lý các ký tự đặc biệt theo đúng ý định; cú pháp trích dẫn có thể thay đổi theo shell.

## 4. Bí danh host: tách định danh Ansible khỏi địa chỉ kết nối

Trong inventory, khóa dưới `hosts` là **tên host mà Ansible dùng để định danh**. Tên này thường được gọi là inventory hostname hoặc host alias. Không bắt buộc nó phải trùng hostname của hệ điều hành, địa chỉ IP hoặc tên DNS có thể truy cập.

Ví dụ:

~~~yaml
all:
  children:
    web:
      hosts:
        frontend_blue:
          ansible_host: 192.0.2.11
          ansible_user: deploy
          ansible_port: 22
        frontend_green:
          ansible_host: web-green.example.test
          ansible_user: deploy
~~~

Ở đây:

- `frontend_blue`, `frontend_green` là **bí danh được dùng trong Ansible**.
- `ansible_host` là **địa chỉ/IP hoặc DNS Ansible sử dụng khi kết nối**.
- `ansible_user` chỉ định tài khoản kết nối.
- `ansible_port` chỉ định cổng kết nối, khi cần khác mặc định.

Cách tách này giúp inventory rõ mục đích: tên logic có thể phản ánh vai trò hoặc vị trí triển khai, trong khi địa chỉ kết nối có thể thay đổi theo môi trường.

**Địa chỉ `192.0.2.x` và tên miền `example.test` trong bài là dữ liệu dành cho tài liệu**, không phải máy chủ thật. Muốn thử kết nối cần thay chúng bằng địa chỉ và thông tin xác thực phù hợp.

### Những tên thường bị nhầm

| Tên/biến | Ý nghĩa | Ví dụ |
|---|---|---|
| `inventory_hostname` | Tên host như khai báo trong inventory | `frontend_blue` |
| `ansible_host` | Đích kết nối tới host, nếu khai báo | `192.0.2.11` |
| `inventory_hostname_short` | Phần ngắn của inventory hostname | `node01` từ `node01.example.test` |
| `ansible_facts['hostname']` | Hostname của máy theo facts thu thập được | `web-vm-7` |
| `ansible_user` | Tài khoản kết nối đến máy | `deploy` |

`inventory_hostname` có thể được dùng ngay cả khi chưa thu thập facts. Trái lại, `ansible_facts['hostname']` cần có dữ liệu facts phù hợp (thường từ `gather_facts: true` hoặc tác vụ thu thập facts). Hai giá trị này có thể khác nhau hoàn toàn.

Ví dụ playbook hiển thị sự khác biệt:

~~~yaml
- name: So sánh định danh inventory và hostname hệ điều hành
  hosts: web
  gather_facts: true
  tasks:
    - name: Hiển thị các tên liên quan
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          connection_target: "{{ ansible_host | default(inventory_hostname) }}"
          system_hostname: "{{ ansible_facts['hostname'] }}"
~~~

Trong ví dụ trên, `default(inventory_hostname)` cung cấp giá trị dự phòng khi inventory không khai báo `ansible_host`; nó không thay đổi cấu hình kết nối. Việc bật `gather_facts` cần kết nối được với host để có `ansible_facts['hostname']`.

### Cách alias tác động đến host pattern

Khi khai báo `frontend_blue`, Ansible chọn host bằng **bí danh trong inventory**:

~~~bash
# Đúng: dùng inventory hostname
ansible -i inventory.yml frontend_blue --list-hosts

# Kiểm tra hostvars theo bí danh
ansible-inventory -i inventory.yml --host frontend_blue
~~~

Trong đa số trường hợp, pattern `192.0.2.11` **không tự khớp** với `frontend_blue` chỉ vì `ansible_host` của alias có IP đó. Khi dùng `hosts:` hoặc `--limit`, hãy ưu tiên tên và nhóm được khai báo trong inventory.

Đừng tạo hai alias cho cùng một địa chỉ rồi đưa cả hai vào `hosts: all` nếu chỉ muốn quản lý máy đó một lần. Ansible xem chúng là **hai host logic riêng** và có thể áp dụng task hai lần đến cùng đích kết nối. Đây là lỗi dễ gây tác dụng phụ đối với task không idempotent.

## 5. Ví dụ INI tương đương: phân biệt tên và nhóm

Ansible cũng hỗ trợ inventory dạng INI:

~~~ini
# inventory.ini
jump01 ansible_host=192.0.2.30

[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[database]
db01 ansible_host=192.0.2.21

[all:vars]
ansible_user=deploy
~~~

Trong mẫu này:

- `jump01` khai báo ngoài các nhóm tự đặt, nên thuộc `ungrouped`.
- `web01` và `web02` thuộc `web`; `db01` thuộc `database`.
- Cả bốn host luôn thuộc `all`.
- `[all:vars]` cung cấp biến `ansible_user` mặc định cho toàn bộ host.

Không cần thêm thủ công `[all]` hoặc `[ungrouped]` chỉ để Ansible nhận ra hai nhóm mặc định. Cách khai báo nhóm và biến trong YAML và INI khác cú pháp nhưng cùng phục vụ mô hình host/group.

### Hai cách biểu diễn cho cùng một host

~~~ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
~~~

~~~yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
          ansible_user: deploy
~~~

Hai đoạn mô tả cùng một host logic `web01` trong nhóm `web`; cách viết khác nhau. Nếu kết hợp nhiều nguồn inventory trong cùng phiên chạy, cần kiểm tra tên host có bị định nghĩa lại hoặc kết hợp biến ngoài ý muốn hay không.

## 6. Biến gắn với `all`, `ungrouped` và các alias

Đặt biến đúng cấp giúp nhiều host dùng chung cấu hình mà vẫn cho phép tùy chỉnh khi cần:

~~~text
ansible-demo/
├── inventory.yml
├── group_vars/
│   ├── all.yml
│   ├── ungrouped.yml
│   └── web.yml
└── host_vars/
    └── web01.yml
~~~

Ví dụ:

~~~yaml
# group_vars/all.yml
ansible_user: deploy
environment_name: staging
~~~

~~~yaml
# group_vars/ungrouped.yml
ansible_user: bootstrap
~~~

~~~yaml
# group_vars/web.yml
service_tier: frontend
~~~

~~~yaml
# host_vars/web01.yml
service_instance: blue
~~~

Với inventory ở mục 2, nếu đã dùng cấu trúc `group_vars/all.yml` thì có thể bỏ `ansible_user` trong `all.vars` để tránh cấu hình trùng lặp. Khi không có nguồn biến ưu tiên cao hơn:

| Host | Biến áp dụng tiêu biểu | Lý do |
|---|---|---|
| `jump01` | `ansible_user: bootstrap` | Có biến từ nhóm `ungrouped` ghi đè giá trị ở `all` |
| `web01` | `ansible_user: deploy`, `service_tier: frontend`, `service_instance: blue` | Kế thừa `all`, thuộc `web` và có host var riêng |
| `web02` | `ansible_user: deploy`, `service_tier: frontend` | Kế thừa `all` và thuộc `web` |
| `db01` | `ansible_user: deploy` | Kế thừa `all`, không thuộc `ungrouped` |

Lưu ý rằng biến không có một thứ tự ưu tiên phẳng đơn giản cho mọi trường hợp. Ví dụ `host_vars` thường ghi đè `group_vars` của các nhóm liên quan, nhưng biến ở play, task, role và `--extra-vars` có những mức ưu tiên khác. Giá trị có hiệu lực cần xét **nguồn**, **phạm vi** và **ngữ cảnh thực thi**.

### Tên file `host_vars` phải gắn với alias

Nếu inventory dùng:

~~~yaml
web01:
  ansible_host: 192.0.2.11
~~~

thì tệp biến host theo quy ước là `host_vars/web01.yml`, theo **tên host trong inventory**, không phải `host_vars/192.0.2.11.yml`. Điều này giúp thay IP đích mà không phải đổi mọi nơi tham chiếu host logic.

### Không để lộ thông tin bí mật trong inventory

Các ví dụ trên cố ý chỉ dùng tên tài khoản và dữ liệu minh họa. Không nên lưu mật khẩu SSH, token hoặc khóa bí mật dưới dạng văn bản thuần trong file inventory hay `group_vars`. Với dữ liệu nhạy cảm, dùng Ansible Vault và quy trình quản lý bí mật thích hợp; giữ quyền truy cập tệp và log ở mức cần thiết.

## 7. Dùng các nhóm và alias trong playbook

Ví dụ hệ thống muốn cài đặt máy web theo role `nginx`, đồng thời phát hiện máy mới chưa được phân loại:

~~~yaml
# site.yml
- name: Cấu hình các máy chủ web
  hosts: web
  become: true
  roles:
    - nginx

- name: Phát hiện host chưa được phân nhóm
  hosts: ungrouped
  gather_facts: false
  tasks:
    - name: Thông báo host cần phân loại
      ansible.builtin.debug:
        msg: "Cần xem lại nhóm cho {{ inventory_hostname }}"
~~~

Play thứ nhất chỉ chọn `web01` và `web02`. Play thứ hai chỉ chọn `jump01`. Một host thuộc `all` không có nghĩa nó tự động được chọn bởi mọi play: Ansible dùng **host pattern trong `hosts` của từng play** để xác định phạm vi.

Playbook trên giả định role `nginx` đã có trong dự án hoặc đã được cài theo cấu trúc Ansible hỗ trợ. Nếu chỉ cần thực hành inventory và `--list-hosts`, bạn chưa phải cấu hình máy web thật.

Nếu một host nằm trong nhiều nhóm (ví dụ `web` và `monitoring`), nó vẫn là một host logic trong inventory và thuộc `all` một lần. Tuy nhiên, khi hai play khác nhau cùng chọn host đó thì host có thể nhận task từ cả hai play, đúng theo cách playbook được viết.

### Giới hạn phạm vi bằng `--limit`

~~~bash
# Chỉ chọn host web01 trong các play mà host này vốn khớp
ansible-playbook -i inventory.yml site.yml --limit web01

# Chỉ chọn nhóm web
ansible-playbook -i inventory.yml site.yml --limit web

# Chỉ chọn các host chưa phân nhóm
ansible-playbook -i inventory.yml site.yml --limit ungrouped
~~~

`--limit` tạo giao của tập host được giới hạn với tập host của mỗi play; nó không tự thêm máy vào play không khớp. Ví dụ `--limit web01` sẽ chọn `web01` trong play `hosts: web` và không đưa nó vào play `hosts: ungrouped`.

## 8. Kiểm tra inventory và tên host trước khi chạy task

Với một inventory vừa nhận hoặc vừa cập nhật, hãy kiểm chứng bằng lệnh **chỉ đọc** trước:

~~~bash
# 1. Xem cấu trúc nhóm và các alias
ansible-inventory -i inventory.yml --graph

# 2. Xem nội dung inventory ở dạng JSON đã được Ansible xử lý
ansible-inventory -i inventory.yml --list

# 3. Xem biến của một host logic cụ thể
ansible-inventory -i inventory.yml --host web01

# 4. So sánh các tập host
ansible -i inventory.yml all --list-hosts
ansible -i inventory.yml ungrouped --list-hosts
ansible -i inventory.yml web --list-hosts

# 5. Xem một playbook sẽ chọn host nào
ansible-playbook -i inventory.yml site.yml --list-hosts
~~~

Lệnh `ansible-inventory --list` và `--host` có thể hiển thị giá trị của các biến inventory, bao gồm dữ liệu nhạy cảm nếu bạn đã khai báo chúng. Chỉ xem và lưu kết quả ở môi trường phù hợp.

Để minh họa cách sử dụng các biến đặc biệt ngay trong play, có thể dùng một play ngắn:

~~~yaml
- name: Xem các nhóm liên quan
  hosts: all
  gather_facts: false
  tasks:
    - name: Hiển thị tên và nhóm của host hiện tại
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          member_of: "{{ group_names }}"

    - name: Đếm host trong hai nhóm mặc định
      ansible.builtin.debug:
        msg:
          total_hosts: "{{ groups['all'] | length }}"
          ungrouped_hosts: "{{ groups.get('ungrouped', []) | length }}"
      run_once: true
~~~

`groups` là bảng tra cứu các nhóm và thành viên của inventory. `group_names` là danh sách nhóm của **host đang được xử lý**, không bao gồm nhóm `all`. Với ví dụ này, `groups['all']` có bốn phần tử và `groups['ungrouped']` có một phần tử. `run_once` giúp thông tin tổng hợp được in trong một lần chạy task, trong trường hợp cơ bản.

Khi cần áp dụng cấu hình thật, hãy kiểm tra cú pháp và thử trên tập host nhỏ trước:

~~~bash
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
~~~

`--check` và `--diff` giúp dự đoán thay đổi khi module hỗ trợ; chúng không thay thế kiểm thử đầy đủ trên máy thật hoặc môi trường thử nghiệm.

## 9. Các tình huống dễ sai và cách nhận diện

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `hosts: all` chọn cả bastion và database | `all` chứa mọi host inventory | Chọn nhóm chức năng cụ thể hoặc dùng `--limit` |
| `ungrouped` rỗng dù inventory có nhiều host | Tất cả host đã thuộc ít nhất một nhóm khác | Kiểm tra `--graph`; đây thường là trạng thái bình thường |
| `ungrouped` vẫn chứa một host “đã có trong all” | `all` không được tính là nhóm chức năng khác | Thêm host vào nhóm phù hợp, như `bastion` |
| `ungrouped` không chứa `db01` dù host không thuộc `web` | `db01` đã thuộc nhóm `database` | Dùng pattern `all:!web` nếu muốn tập “không thuộc web” |
| `--limit 192.0.2.11` không chọn `web01` | Pattern thường so với inventory hostname/nhóm | Dùng `--limit web01` |
| Đổi IP nhưng host vars vẫn có hiệu lực | Host vars gắn với alias `web01` | Đây là hành vi mong đợi khi tên logic không đổi |
| Hai alias có cùng `ansible_host` khiến máy nhận task hai lần | Ansible xem hai alias là hai host logic | Chuẩn hóa tên host, loại alias trùng không cần thiết |
| `inventory_hostname` khác hostname trên máy | Alias được đặt độc lập với hostname hệ điều hành | Dùng facts nếu thật sự cần hostname hệ điều hành |
| `group_vars/ungrouped.yml` không tác động lên `web01` | `web01` đã thuộc nhóm `web` | Đặt biến ở nhóm `web`, `all` hoặc host tùy mục đích |
| Không thấy `web01` trong `ansible --list-hosts` | Dùng sai nguồn inventory hoặc sai host pattern | Kiểm tra `-i`, `--graph` và tên alias |

## 10. Bài thực hành nhỏ: kiểm tra tác động của phân nhóm

Bạn có thể luyện tập với dữ liệu minh họa ở mục 2 mà **không cần kết nối SSH**:

1. Tạo `inventory.yml` chứa `web01`, `web02`, `db01` và `jump01` như ví dụ.
2. Chạy `ansible-inventory -i inventory.yml --graph` để xác nhận `ungrouped` chứa `jump01`.
3. Chạy `ansible -i inventory.yml all --list-hosts` và `ansible -i inventory.yml ungrouped --list-hosts` để so sánh hai tập host.
4. Thêm nhóm `bastion` với host `jump01`. Có thể giữ nguyên `ansible_host: 192.0.2.30`; điểm thay đổi chính là **thành viên nhóm**.
5. Chạy lại hai lệnh liệt kê. `all` vẫn gồm bốn host; `ungrouped` lúc này không còn `jump01`.
6. Dùng `ansible-inventory -i inventory.yml --host web01` để xác nhận alias `web01` ánh xạ tới `192.0.2.11`.
7. Thử `ansible -i inventory.yml web01 --list-hosts` và so sánh với pattern theo IP để kiểm chứng sự khác nhau giữa **định danh** và **địa chỉ kết nối**.

Qua bài tập này, bạn có thể tự giải thích: **`all` trả lời “toàn bộ inventory có gì?”, `ungrouped` trả lời “host nào chưa nằm trong nhóm khác?”, còn host alias trả lời “Ansible gọi host là gì?”**. Khi ba khái niệm được dùng đúng, các playbook, role và biến theo môi trường sẽ chọn đúng máy và giữ nguyên ý nghĩa dù địa chỉ kết nối thay đổi.
