# Phân biệt facts của từng host với dữ liệu của control node trong Ansible

## 1. Cùng một playbook nhưng dữ liệu thuộc hai máy khác nhau

Ansible thường chạy trên một **control node** (máy điều khiển) và quản lý một hoặc nhiều **managed node** (máy đích). Khi chạy playbook, Ansible cần cả dữ liệu của máy đích, chẳng hạn hệ điều hành, hostname, địa chỉ mạng, lẫn dữ liệu của máy điều khiển, chẳng hạn biến môi trường của tiến trình `ansible-playbook` hoặc tệp template nguồn.

Điểm dễ nhầm là: **một biểu thức Jinja2 được xử lý trên control node không có nghĩa mọi biến trong biểu thức đều mô tả control node**. Ví dụ:

~~~yaml
- name: Hiển thị hai nguồn dữ liệu
  ansible.builtin.debug:
    msg:
      managed_hostname: "{{ ansible_facts['hostname'] }}"
      controller_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Ở đây:

- `ansible_facts['hostname']` mô tả **host đang được play xử lý**, nếu facts của host ấy đã được thu thập.
- `lookup('ansible.builtin.env', 'HOME')` đọc `HOME` từ **môi trường tiến trình Ansible trên control node**.

Với play đang xử lý `web01`, hostname của máy đích có thể là `web-prod-a`, còn `HOME` của control node là `/home/runner`. Khi chuyển sang `web02`, hostname máy đích có thể khác nhưng `HOME` của cùng tiến trình control node thường vẫn như cũ.

Việc phân biệt này ảnh hưởng trực tiếp đến cách viết điều kiện `when`, template, role, inventory động, script triển khai và các quy trình kiểm tra thay đổi trước khi chạy.

## 2. Dữ liệu đi qua Ansible như thế nào?

~~~mermaid
flowchart TD
    C["Control node<br/>ansible-playbook, inventory, lookup, template"]
    I["Inventory<br/>web01, web02 + ansible_host"]
    P["Playbook / task<br/>hosts: web"]
    H1["Managed host web01<br/>hostname, OS, RAM, IP"]
    H2["Managed host web02<br/>hostname, OS, RAM, IP"]
    F1["Facts riêng của web01"]
    F2["Facts riêng của web02"]
    C --> I --> P
    P -->|"SSH / connection plugin"| H1
    P -->|"SSH / connection plugin"| H2
    H1 -->|"setup / gather_facts"| F1
    H2 -->|"setup / gather_facts"| F2
    F1 -.->|"Gắn vào ngữ cảnh web01"| P
    F2 -.->|"Gắn vào ngữ cảnh web02"| P
    C -.->|"lookup / môi trường controller"| P
~~~

Sơ đồ biểu diễn luồng logic. Quá trình thực tế có thể dùng nhiều connection plugin, các host có thể chạy song song và Ansible có thể dùng fact cache nếu được cấu hình.

**Facts** là dữ liệu Ansible thu thập hoặc lưu theo host. Với máy Linux, `ansible.builtin.setup` là module thường được dùng để lấy thông tin hệ thống. Facts có thể bao gồm phiên bản hệ điều hành, kiến trúc, hostname và thông tin mạng. Không phải mọi fact đều luôn có sẵn trên mọi thiết bị, hệ điều hành hoặc cấu hình thu thập.

Ngược lại, **control node** là nơi Ansible nạp playbook, inventory, collections, plugin và phần lớn nguồn tệp cục bộ; lookup plugin thường được xử lý ở control node. Đó là hai vai trò khác nhau dù trong một số bài thực hành `localhost` vừa là control node vừa là host đích.

## 3. Bảng phân biệt những nguồn dữ liệu thường gặp

| Biểu thức / nguồn | Phản ánh dữ liệu của ai? | Điều kiện hoặc lưu ý |
|---|---|---|
| `ansible_facts['hostname']` | Host đang được xử lý | Cần facts của host; không nhất thiết trùng alias inventory |
| `ansible_facts['distribution']` | Host đích, ví dụ Ubuntu | Cần facts hỗ trợ và đã thu thập |
| `ansible_facts['os_family']` | Host đích, ví dụ Debian | Phụ thuộc khả năng thu thập facts |
| `ansible_facts['env']['HOME']` | Môi trường tiến trình trên host đích khi facts được thu thập | Có thể bị ảnh hưởng bởi user/become và thời điểm thu thập |
| `inventory_hostname` | Tên host logic trong inventory | Là biến đặc biệt của Ansible, **không phải fact do OS trả về** |
| `ansible_host` | Địa chỉ kết nối được cấu hình cho host | Thường từ inventory hoặc nguồn biến; không phải bằng chứng IP thực của host |
| `group_names` | Các nhóm của host trong inventory | Là biến đặc biệt, không phải dữ liệu OS thu thập |
| `hostvars['web02']` | Kho biến của host `web02` trong ngữ cảnh inventory/play | Chỉ có các facts đã thu thập hoặc nạp từ cache phù hợp |
| `lookup('ansible.builtin.env', 'HOME')` | Control node | Đọc môi trường tiến trình chạy Ansible |
| `lookup('ansible.builtin.file', 'files/banner.txt')` | Tệp được tìm theo đường dẫn lookup trên control node | Đường dẫn tương đối phụ thuộc ngữ cảnh tìm kiếm của lookup |
| `ansible.builtin.command: hostname` | Host thực thi task | Mặc định là host đích; thay đổi được bằng `delegate_to`/connection |

Các nguồn **inventory**, **facts** và **dữ liệu của control node** có thể cùng xuất hiện trong một task nhưng phục vụ những mục đích khác nhau. Đừng dùng `ansible_host` thay cho hostname hệ điều hành; cũng đừng dùng `lookup('env', 'HOME')` để suy ra thư mục home của tài khoản SSH trên máy đích.

## 4. Thu thập facts của từng managed host

### `gather_facts: true`

Mặc định, play có thể thu thập facts ở đầu play, trước khi chạy các task thông thường. Cách viết tường minh:

~~~yaml
---
- name: Tìm hiểu máy web
  hosts: web
  gather_facts: true
  tasks:
    - name: Hiển thị hệ điều hành và hostname của từng host
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          system_hostname: "{{ ansible_facts['hostname'] }}"
          os_family: "{{ ansible_facts['os_family'] }}"
          distribution: "{{ ansible_facts['distribution'] }}"
~~~

Nếu nhóm `web` có hai host, Ansible xử lý ngữ cảnh biến riêng cho từng host. `inventory_hostname` có thể là `web01` trong khi `ansible_facts['hostname']` là `app-01`. Facts của `web01` không tự biến thành facts của `web02` khi chuyển sang host khác.

Trong môi trường Linux sử dụng connection SSH, việc gather facts thường yêu cầu kết nối thành công và Python phù hợp trên máy đích. Nếu host không thể kết nối hoặc không có môi trường thực thi cần thiết, giai đoạn này có thể thất bại trước các task cấu hình.

### `gather_facts: false` và thu thập chọn lọc

Với play không cần facts, có thể giảm thời gian bằng:

~~~yaml
---
- name: Chỉ làm việc với tên host inventory
  hosts: web
  gather_facts: false
  tasks:
    - name: Hiển thị tên inventory
      ansible.builtin.debug:
        msg: "Đang chọn {{ inventory_hostname }}"
~~~

Ở ví dụ này, `inventory_hostname` vẫn tồn tại vì nó là biến đặc biệt của Ansible. Trái lại, `ansible_facts['distribution']` có thể không tồn tại nếu chưa thu thập facts hoặc nạp fact cache. Không nên viết điều kiện dựa vào fact đó mà mặc định nó chắc chắn có sẵn.

Khi cần thu thập ở một thời điểm cụ thể, dùng `ansible.builtin.setup`:

~~~yaml
---
- name: Thu thập facts theo nhu cầu
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập một nhóm facts hệ thống
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution

    - name: Hiển thị distribution sau khi thu thập
      ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }}"
~~~

`gather_subset` cho phép chọn phạm vi facts. Những tập con và tên fact được hỗ trợ có thể thay đổi theo module/phiên bản, vì vậy cần kiểm tra tài liệu của `ansible.builtin.setup` đang cài nếu muốn tối ưu sâu. Ví dụ trên cho thấy cách chỉ thu thập một nhóm dữ liệu thay vì mặc định tất cả facts; nó không dành cho việc bảo đảm đủ dữ liệu mọi điều kiện của một play phức tạp.

### Facts là ảnh chụp theo thời điểm

Nếu một task đổi hostname hoặc network interface **sau khi** gather facts, những giá trị đã có trong `ansible_facts` không nhất thiết tự cập nhật ngay. Khi cần giá trị mới, hãy thu thập lại facts thích hợp hoặc dùng một task chuyên biệt để xác minh trạng thái hiện tại.

Fact cache nếu được bật còn có thể trả dữ liệu của lần chạy trước. Không nên dùng fact cũ như bằng chứng chắc chắn về IP hay trạng thái dịch vụ hiện tại trong các quyết định có tác động lớn.

## 5. Dữ liệu của control node: môi trường, tệp nguồn và lookup

### Biến môi trường của tiến trình Ansible

Trong shell Bash trên control node:

~~~bash
export DEPLOYMENT_STAGE=staging
ansible-playbook -i inventory.yml site.yml
~~~

Trong playbook:

~~~yaml
- name: Đọc môi trường của control node
  ansible.builtin.debug:
    msg:
      controller_stage: "{{ lookup('ansible.builtin.env', 'DEPLOYMENT_STAGE') }}"
      controller_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Hai lookup đọc biến từ tiến trình Ansible và môi trường mà tiến trình kế thừa. Chúng không đăng nhập vào từng máy từ xa để đọc `DEPLOYMENT_STAGE` hoặc `HOME` trên máy đó.

Nếu playbook được chạy bởi runner CI, `HOME` và `DEPLOYMENT_STAGE` phản ánh môi trường của runner, có thể khác môi trường của người lập trình trên laptop. Nếu biến môi trường chưa được đặt, lookup env có thể trả chuỗi rỗng; khi cần một giá trị bắt buộc, nên kiểm tra tường minh thay vì âm thầm dùng giá trị không hợp lệ.

> **Phân biệt:** biến môi trường `ANSIBLE_CONFIG`, `ANSIBLE_FORKS` thường ảnh hưởng cấu hình của Ansible trên control node. Khóa `environment:` trong một play/task lại dùng để thiết lập môi trường thực thi của task ở host được chạy; nó không tự thay đổi môi trường tiến trình `ansible-playbook`.

### Tệp nguồn ở control node và tệp đích ở managed host

~~~yaml
- name: Chép cấu hình từ control node đến máy đích
  ansible.builtin.copy:
    src: files/banner.txt
    dest: /etc/motd
    owner: root
    group: root
    mode: '0644'
  become: true
~~~

Với `ansible.builtin.copy` và `remote_src` mặc định, `src` là tệp được tìm ở control node theo ngữ cảnh playbook/role, còn `dest` là đường dẫn trên managed host. Đối với `ansible.builtin.template`, Jinja2 cũng được render ở phía control node từ template nguồn, rồi nội dung kết quả được đưa tới host đích.

Ngược lại, `ansible.builtin.fetch` lấy tệp **từ managed host về control node**. Vì vậy, trước khi dùng một đường dẫn trong task, cần biết module đang hiểu đường dẫn thuộc máy nào.

### Lookup đọc tệp trên controller

~~~yaml
- name: Sử dụng nội dung tệp nguồn tại control node
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', 'files/banner.txt') }}"
~~~

Lookup `file` đọc từ phía điều khiển, theo quy tắc tìm tệp của Ansible và ngữ cảnh play/role. Nó **không đọc** `/etc/motd` hay tệp tương ứng trên mỗi managed host. Nếu cần kiểm tra nội dung file ở host đích, dùng module như `slurp`, `stat` hoặc một task phù hợp khác, tùy mục đích và yêu cầu bảo vệ dữ liệu.

## 6. Ví dụ xuyên suốt: cùng một play nhưng mỗi host có facts riêng

Giả sử control node đang chạy Linux; hai máy Ubuntu/Debian được quản lý qua SSH. Dùng inventory:

~~~yaml
# inventory.yml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: deploy
~~~

Các IP `192.0.2.x` là địa chỉ minh họa dành cho tài liệu; muốn thực thi thật phải thay bằng host mà control node được phép truy cập.

Tạo playbook `compare.yml`:

~~~yaml
---
- name: So sánh dữ liệu host đích và controller
  hosts: web
  gather_facts: true
  tasks:
    - name: Hiển thị dữ liệu ở đúng nguồn
      ansible.builtin.debug:
        msg:
          inventory_alias: "{{ inventory_hostname }}"
          connection_address: "{{ ansible_host | default(inventory_hostname) }}"
          managed_hostname: "{{ ansible_facts['hostname'] }}"
          managed_distribution: "{{ ansible_facts['distribution'] }}"
          managed_home_at_gather: "{{ ansible_facts['env']['HOME'] | default('không xác định') }}"
          controller_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Chạy trên môi trường có kết nối hợp lệ:

~~~bash
ansible-playbook -i inventory.yml compare.yml
~~~

Đầu ra có thể được hiểu như bảng **minh họa** sau, không phải kết quả đã thực thi:

| Trường | `web01` | `web02` | Nguồn |
|---|---|---|---|
| `inventory_alias` | `web01` | `web02` | Tên logic trong inventory |
| `connection_address` | `192.0.2.11` | `192.0.2.12` | Biến kết nối từ inventory |
| `managed_hostname` | `web-prod-a` | `web-prod-b` | Facts của từng managed host |
| `managed_distribution` | `Ubuntu` | `Debian` | Facts của từng managed host |
| `managed_home_at_gather` | `/home/deploy` | `/home/deploy` | Môi trường trên host lúc thu thập |
| `controller_home` | `/home/runner` | `/home/runner` | Môi trường tiến trình Ansible trên controller |

Giá trị thực tế có thể khác. Đặc biệt, `ansible_facts['env']['HOME']` có thể phản ánh người dùng lúc thu thập facts, bao gồm ảnh hưởng của `become`; không mặc nhiên coi đây là thư mục home của `ansible_user` trong mọi cấu hình.

**Kết luận của ví dụ:** Ansible dựng thông báo tại control node nhưng đánh giá `ansible_facts[...]` theo ngữ cảnh từng managed host. Cùng một biểu thức ở hai host có thể cho hai kết quả khác nhau mà không cần hai playbook riêng.

## 7. Facts của control node chỉ có khi bạn chủ động thu thập

`localhost` là một host đặc biệt thường đại diện cho máy chạy Ansible. Nếu playbook chạy một play dành cho localhost với kết nối local, facts thu được là facts của máy điều khiển trong môi trường thực thi đó:

~~~yaml
# controller.yml
---
- name: Thu thập facts của control node
  hosts: localhost
  connection: local
  gather_facts: true
  tasks:
    - name: Hiển thị hostname và OS của controller
      ansible.builtin.debug:
        msg:
          controller_hostname: "{{ ansible_facts['hostname'] }}"
          controller_os: "{{ ansible_facts['distribution'] }}"
          controller_env_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Chạy:

~~~bash
ansible-playbook -i 'localhost,' -c local controller.yml
~~~

Đây là bài thực hành có thể kiểm tra ngay trên máy Linux/WSL hoặc môi trường control node hỗ trợ Python và Ansible mà không cần SSH tới các máy khác.

**Không suy rằng facts của localhost tự xuất hiện trong mọi playbook.** Trong play `hosts: web`, `ansible_facts` mặc định gắn với từng web host. Nếu muốn truy cập facts của controller trong cùng lần chạy, có thể thực hiện một play cho localhost trước, hoặc thu thập qua delegation và gán facts về localhost có chủ đích.

Việc Ansible được chạy trong container/CI khiến `localhost` là môi trường container/runner, không nhất thiết là máy vật lý của người dùng. Khi bạn cần hostname hoặc đường dẫn của laptop người dùng nhưng playbook chạy trên CI runner, facts của `localhost` phản ánh **runner**.

## 8. `hostvars`, `groups` và truy cập facts của host khác

Một số biến đặc biệt phục vụ Ansible phối hợp dữ liệu giữa các host:

- `inventory_hostname`: alias của host hiện tại.
- `groups`: bảng nhóm và các host được inventory cung cấp.
- `group_names`: các nhóm của host hiện tại, không bao gồm nhóm `all`.
- `hostvars`: ánh xạ tên host tới kho biến mà Ansible biết về host đó.

Ví dụ hiển thị hostname hệ điều hành của `web02` ngay trong play dành cho `web01`:

~~~yaml
---
- name: Thu thập facts của nhóm web
  hosts: web
  gather_facts: true
  tasks:
    - name: Hiển thị tên của chính host hiện tại
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} -> {{ ansible_facts['hostname'] }}"

- name: Đọc facts của web02 từ một host khác
  hosts: web01
  gather_facts: false
  tasks:
    - name: Hiển thị hostname hệ điều hành của web02
      ansible.builtin.debug:
        msg: "{{ hostvars['web02']['ansible_facts']['hostname'] }}"
~~~

Play thứ nhất thu thập facts trên các host trong nhóm `web`; play thứ hai sử dụng `hostvars` để tham chiếu facts đã nạp của `web02`. Ví dụ giả định cả hai host được chọn, thu thập thành công và chưa bị lọc khỏi lần chạy.

Nếu chỉ chạy playbook với `--limit web01`, `web02` có thể **không được thu thập facts** trong play thứ nhất. Khi ấy `hostvars['web02']` có thể vẫn có biến inventory nhưng thiếu `ansible_facts['hostname']`; ví dụ sẽ lỗi nếu không có fact cache phù hợp. Với dữ liệu có thể thiếu, hãy kiểm tra sự tồn tại hoặc bố trí play thu thập facts cho các host cần dùng trước.

Đừng nhầm:

~~~yaml
inventory_alias: "{{ inventory_hostname }}"
system_hostname: "{{ ansible_facts['hostname'] }}"
other_system_hostname: "{{ hostvars['web02']['ansible_facts']['hostname'] }}"
~~~

Hai biểu thức cuối đều đọc **facts**, nhưng thuộc về hai host khác nhau. Biểu thức đầu là tên inventory, không được thu thập từ hệ điều hành.

## 9. `delegate_to` thay đổi máy thực thi; không tự đổi ngữ cảnh host logic

Theo mặc định, một task như:

~~~yaml
- name: Đọc hostname trên managed host
  ansible.builtin.command: hostname
  register: hostname_result
  changed_when: false
~~~

chạy lệnh trên managed host hiện tại (với mô hình kết nối từ xa thông thường). Nếu thêm `delegate_to: localhost`, lệnh sẽ chạy **trên control node**:

~~~yaml
---
- name: Quan sát tác động của delegation
  hosts: web
  gather_facts: false
  tasks:
    - name: Chạy hostname trên controller
      ansible.builtin.command: hostname
      delegate_to: localhost
      register: controller_hostname_result
      changed_when: false

    - name: So sánh nơi thực thi và host gốc
      ansible.builtin.debug:
        msg:
          play_host: "{{ inventory_hostname }}"
          command_executed_on: "{{ controller_hostname_result.stdout }}"
~~~

Trong task đầu, mỗi host logic `web01`/`web02` có một lần thực thi lệnh được ủy nhiệm cho localhost (trừ khi bạn thay đổi chiến lược thực thi). Kết quả `register` mặc định được gắn vào host gốc của task. `inventory_hostname` trong task tiếp theo vẫn là `web01` hoặc `web02`; nó không đột ngột đổi thành `localhost`.

### `delegate_facts`: phân biệt nơi thu thập và nơi gán facts

Delegation còn có điểm dễ nhầm khi sử dụng `setup`:

~~~yaml
- name: Thu thập facts từ localhost và gán cho localhost
  ansible.builtin.setup:
  delegate_to: localhost
  delegate_facts: true
  run_once: true
~~~

Nếu task trên được đặt trong play đang xử lý `web`, `setup` thực thi trên localhost. `delegate_facts: true` yêu cầu các facts thu thập được gán cho host được ủy nhiệm (`localhost`), thay vì mặc định gán cho host ban đầu của task. Sau đó có thể tham chiếu `hostvars['localhost']['ansible_facts']` khi dữ liệu đã có.

Không dùng `delegate_to` rồi mặc định nghĩ `ansible_facts` của host hiện tại luôn là facts vừa thu thập ở máy được ủy nhiệm. Nếu cần facts của controller, phương án dễ hiểu nhất cho người mới thường là **một play riêng `hosts: localhost` với `connection: local`** như mục 7.

`run_once` thường giới hạn một lần thực thi trong đợt xử lý mặc định; với `serial` hoặc các chiến lược đặc biệt, cần kiểm tra hành vi theo từng batch. Nó không thay thế việc đặt rõ nơi muốn lưu facts.

## 10. Facts, inventory variables, `register` và `set_fact` khác nhau thế nào?

| Thành phần | Giá trị đến từ đâu? | Phạm vi sử dụng tiêu biểu |
|---|---|---|
| Facts thu thập | `gather_facts`/`setup` trên host tương ứng | OS, hostname, địa chỉ mạng, phần cứng |
| Biến inventory | YAML/INI, inventory plugin, `group_vars`/`host_vars` | Alias, thông số SSH, biến theo môi trường |
| Biến đặc biệt | Ansible cung cấp khi thực thi | `inventory_hostname`, `groups`, `group_names` |
| Biến `register` | Kết quả một task vừa chạy | `stdout`, `rc`, `changed`, dữ liệu module trả về |
| `set_fact` | Giá trị được tính và gán trong playbook | Giá trị dẫn xuất, đánh dấu trạng thái dùng cho task tiếp theo |
| Lookup trên controller | Environment, file, nguồn dữ liệu được plugin lookup truy cập | Dữ liệu hoặc tệp phía điều khiển |

Ví dụ đăng ký kết quả lệnh chạy trên managed host:

~~~yaml
- name: Đọc hostname trực tiếp trên máy đích
  ansible.builtin.command: hostname
  register: observed_hostname
  changed_when: false

- name: So sánh dữ liệu lệnh và fact
  ansible.builtin.debug:
    msg:
      command_output: "{{ observed_hostname.stdout }}"
      gathered_fact: "{{ ansible_facts['hostname'] }}"
~~~

Ví dụ cần facts được thu thập từ trước. `observed_hostname.stdout` là **kết quả thực thi task** tại thời điểm chạy, còn `ansible_facts['hostname']` là **fact đã được thu thập** tại thời điểm gather; chúng thường giống nhau trong trường hợp đơn giản nhưng có thể khác nếu hostname đã thay đổi hoặc dữ liệu cache cũ.

Ví dụ biến do playbook tự tính:

~~~yaml
- name: Chọn tên tệp cấu hình từ OS fact
  ansible.builtin.set_fact:
    web_config_name: "{{ 'site-debian.conf' if ansible_facts['os_family'] == 'Debian' else 'site-other.conf' }}"
~~~

`web_config_name` là dữ liệu **do playbook tính từ fact**, không phải tên tệp do OS tự phát hiện. `set_fact` gán biến theo host; với tùy chọn `cacheable`, còn có cơ chế lưu facts vào cache và quy tắc ưu tiên liên quan cần hiểu riêng.

## 11. An toàn và tính nhất quán khi dùng dữ liệu nhiều nguồn

Trong vận hành nhiều máy, dùng đúng nguồn dữ liệu còn giúp tránh sai lệch cấu hình:

1. Dùng facts để chọn task/module phù hợp với **máy đích**, chẳng hạn nhóm OS hoặc kiến trúc.
2. Dùng inventory và hostvars để giữ **thông tin kết nối, nhóm môi trường** và cấu hình đặc thù của host.
3. Dùng lookup ở control node khi cần **dữ liệu do controller sở hữu**, chẳng hạn tệp template hoặc biến môi trường của runner CI.
4. Dùng biến của role, `group_vars` và Jinja2 để biểu diễn **trạng thái mong muốn**, không đồng nhất giá trị cấu hình với sự thật quan sát được từ hệ điều hành.
5. Khi xây dựng logic có tác động lớn dựa vào facts, cần xác nhận **facts còn mới**, đặc biệt khi dùng fact cache.
6. Giữ bí mật bằng Vault hoặc hệ thống secrets được kiểm soát; tránh đưa nội dung nhạy cảm từ controller hay facts của host vào `debug` hoặc log.

Một ví dụ chọn cách cài gói theo fact:

~~~yaml
- name: Cài Nginx trên hệ Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'
  become: true
~~~

Task này chỉ phù hợp khi fact `os_family` đã có và máy đích có trình quản lý gói `apt`. Nếu dùng cùng một playbook cho Debian, Red Hat, Windows và thiết bị mạng, cần xây dựng điều kiện và module phù hợp thay vì suy từ hệ điều hành của control node.

## 12. Các lỗi thường gặp và cách lần vết

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `ansible_facts['distribution']` không xác định | `gather_facts: false` và chưa chạy `setup`, hoặc facts chưa được nạp | Thu thập facts của đúng host trước khi dùng |
| Kết quả `HOME` giống nhau trên mọi host | Dùng `lookup('ansible.builtin.env', 'HOME')` | Nếu muốn HOME của host đích, xem fact môi trường tương ứng hoặc thực thi task phù hợp |
| `inventory_hostname` không giống hostname OS | Inventory alias khác tên máy thật | Dùng `ansible_facts['hostname']` khi cần hostname hệ điều hành |
| `ansible_host` là IP khác địa chỉ network fact | Địa chỉ kết nối có thể là NAT, bastion hoặc interface quản trị | Phân biệt đích kết nối và IP quan sát ở host |
| `hostvars['web02']` có tên host nhưng thiếu facts | Chưa thu thập facts cho web02 hoặc bị `--limit` loại | Thu thập trước, xét cache và điều kiện host có dữ liệu |
| `delegate_to: localhost` làm dữ liệu lệnh khác dự kiến | Lệnh chạy ở controller, trong khi `inventory_hostname` giữ host gốc | Phân biệt host thực thi, host logic và nơi lưu kết quả/facts |
| Dùng `ansible_facts['env']['HOME']` nhưng thấy `/root` | Facts thu thập trong ngữ cảnh nâng quyền | Kiểm tra `become` và user tại thời điểm gather |
| Play chạy trong container trả hostname của container | `localhost` là môi trường chạy Ansible | Xác định môi trường control node thực tế |
| Fact trả IP/OS cũ | Fact cache hoặc facts thu thập trước khi hệ thống thay đổi | Làm mới facts và xác minh trạng thái hiện tại |
| Dùng `copy src` nhưng Ansible không tìm thấy file | Tưởng `src` ở managed host | Kiểm tra đường dẫn tệp nguồn tại control node và quy tắc tìm kiếm của role |

Để chẩn đoán, có thể kiểm tra thứ tự:

~~~bash
# Kiểm tra tên host, nhóm và dữ liệu inventory
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01

# Kiểm tra play sẽ chọn những host nào
ansible-playbook -i inventory.yml compare.yml --list-hosts

# Chỉ kiểm tra cú pháp
ansible-playbook -i inventory.yml compare.yml --syntax-check
~~~

`ansible-inventory --host` hiển thị dữ liệu inventory được Ansible xử lý, **không bảo đảm cho biết toàn bộ facts và biến sau khi play chạy**. Khi cần kiểm tra chính xác, xem giá trị tại task đang sử dụng trên host cụ thể, đồng thời tránh in dữ liệu bí mật.

## 13. Bài thực hành để tự xác minh

**Phần A — chỉ cần control node:**

1. Tạo `controller.yml` ở mục 7, chạy `ansible-playbook -i 'localhost,' -c local controller.yml`.
2. Ghi lại `controller_hostname`, `controller_os` và `controller_env_home`. Xác định chúng mô tả máy vật lý, WSL, container hay runner nào.
3. Đổi `gather_facts: true` thành `false` và quan sát điều gì xảy ra khi task vẫn tham chiếu `ansible_facts['hostname']`. Khôi phục giá trị sau bài tập.
4. Thay task `debug` bằng một task `ansible.builtin.setup` đứng trước task debug và xác minh facts đã có trở lại.

**Phần B — khi có hai managed host Linux hợp lệ:**

1. Thay IP minh họa trong `inventory.yml` ở mục 6 bằng địa chỉ có quyền truy cập, rồi chạy `ansible-inventory --graph` và `--list-hosts`.
2. Chạy `compare.yml` và đối chiếu `inventory_alias` với `managed_hostname`, `managed_home_at_gather` với `controller_home`.
3. Thêm một play chạy trên `localhost` để thu thập facts controller; xác định sự khác biệt so với facts của nhóm `web`.
4. Thử ví dụ `hostvars` ở mục 8, sau đó dùng `--limit web01` để xem vì sao việc tham chiếu facts của `web02` phải xét điều kiện thu thập và cache.
5. Thử task `delegate_to: localhost` ở mục 9 và kiểm tra rằng kết quả lệnh phản ánh controller còn `inventory_hostname` vẫn là host gốc.

Khi đọc một giá trị bất kỳ trong Ansible, luôn xác định ba điều: **giá trị phát sinh ở máy nào, gắn vào host nào trong inventory và được lấy tại thời điểm nào**. Ba câu hỏi này giúp tránh dùng nhầm facts của managed host với dữ liệu control node khi triển khai role, template và playbook cho nhiều máy.
