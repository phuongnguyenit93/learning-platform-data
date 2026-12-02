# Phân biệt host sở hữu biến với nơi tác vụ được thực thi

## Mục tiêu bài học

Trong Ansible, một play chọn các host bằng thuộc tính `hosts`. Mặc định, task chạy trên từng host được chọn. Nhưng với `delegate_to`, một task có thể được thực thi trên một máy khác, chẳng hạn control node, load balancer, database hoặc máy điều phối. Khi đó cần phân biệt **host gốc của task** với **host thực thi task**.

Sau bài học, bạn có thể:

- Phân biệt host được chọn trong play, host sở hữu ngữ cảnh task và host thực thi khi dùng `delegate_to`.
- Giải thích vai trò của `inventory_hostname`, `hostvars` và các connection variables trong ngữ cảnh delegation.
- Dùng `delegate_to` và `local_action` cho thao tác cần chạy ở máy khác.
- Hiểu kết quả `register`, facts và `delegate_facts` được gán cho host nào.
- Sử dụng `run_once`, `serial` và `throttle` đúng mục tiêu, tránh chạy lặp hoặc ghi đè dữ liệu khi nhiều host cùng delegate tới một đích.
- Nhận biết action không thể delegate, host đích không có trong inventory và khác biệt giữa dữ liệu inventory với facts runtime.
- Thiết kế quy trình điều phối nhiều host như đưa máy ra khỏi load balancer, triển khai từng node, kiểm tra và đưa máy trở lại.

Chủ đề này thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, tập trung tự động hóa cấu hình hạ tầng qua inventory, kết nối, playbook, module và biến Jinja2; phối hợp roles, collections, Vault, kiểm thử trước khi chạy và vận hành nhiều máy nhất quán.

## 1. Hai câu hỏi khác nhau: task thuộc về ai và task chạy ở đâu?

Giả sử play nhắm tới nhóm `web` gồm `web01` và `web02`. Mỗi host cần được cập nhật cấu hình, nhưng trước khi cập nhật phải yêu cầu load balancer tạm ngừng gửi traffic đến host đó. Load balancer là máy khác với web server.

Nếu task quản lý load balancer dùng `delegate_to: lb01`:

- **Host gốc (original host / inventory host):** host đang được xử lý trong play, ví dụ `web01`.
- **Host delegate (delegated host):** máy mà task được chuyển tới để thực thi, ví dụ `lb01`.
- **`inventory_hostname`:** vẫn là tên host gốc `web01` khi task chạy trong ngữ cảnh host đó.
- **Nơi thực thi module:** `lb01`, vì task được delegate tới máy này.
- **Địa chỉ/kết nối của task:** lấy thông tin connection phù hợp với host delegate.

`delegate_to` không đổi danh sách host của play. Nó chỉ thay đổi nơi thực thi **task cụ thể**.

```text
Play: hosts: web
Inventory:
  web01
  web02
  lb01

Ansible xử lý host gốc web01
  inventory_hostname = web01
          |
          | task có delegate_to: lb01
          v
  Module được thực thi trên lb01
          |
          | task hoàn tất
          v
  Luồng task của web01 tiếp tục

Sau đó Ansible xử lý host gốc web02
  inventory_hostname = web02
          |
          | cùng task có delegate_to: lb01
          v
  Module cũng được thực thi trên lb01
```

Điểm cuối rất quan trọng: task delegate tới cùng một máy vẫn có thể được chạy **một lần cho mỗi host gốc**. Delegation không tự có nghĩa là chỉ chạy một lần.

## 2. inventory_hostname và hostvars trong ngữ cảnh delegation

### 2.1. inventory_hostname vẫn là host gốc

Trong play:

```yaml
- name: Quan sat host goc va host thuc thi
  hosts: web
  gather_facts: false

  tasks:
    - name: In inventory host hien tai
      ansible.builtin.debug:
        msg: "Host goc: {{ inventory_hostname }}"
```

Nếu play đang xử lý `web01`, giá trị là `web01`. Khi task có `delegate_to: lb01`, `inventory_hostname` vẫn chỉ host gốc; nó không tự biến thành `lb01`.

Có thể truyền định danh host gốc vào lệnh chạy trên máy delegate:

```yaml
- name: Bao load balancer rut host goc khoi pool
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - disable
      - "{{ inventory_hostname }}"
  delegate_to: lb01
```

Lệnh trên được thực thi trên `lb01`, nhưng đối tượng bị disable là host gốc, ví dụ `web01`.

### 2.2. hostvars truy cập dữ liệu theo tên inventory

`hostvars` cho phép đọc biến của một host theo tên inventory:

```jinja2
{{ hostvars['web01']['ansible_host'] }}
{{ hostvars['lb01']['ansible_host'] }}
```

Khi task chạy cho `web01` và được delegate đến `lb01`, nếu cần một giá trị inventory của host gốc, có thể viết rõ:

```jinja2
{{ hostvars[inventory_hostname]['app_port'] }}
```

Cách viết này dễ hiểu hơn việc mặc định giả định mọi biến đều vẫn lấy từ host ban đầu trong ngữ cảnh delegated. Một số biến đặc biệt và connection options được phân giải theo host đích của delegation. Vì vậy, khi biến có cùng tên được khai báo ở cả host gốc và host delegate, hãy xác định nguồn rõ ràng qua `hostvars`.

### 2.3. ansible_host không phải inventory_hostname

Ví dụ inventory:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          app_port: 8080
    load_balancers:
      hosts:
        lb01:
          ansible_host: 198.51.100.30
          ansible_user: lbadmin
```

`inventory_hostname` trên task gốc là `web01`, còn `ansible_host` là địa chỉ connection. Khi delegate tới `lb01`, connection variables như `ansible_host`, `ansible_user`, connection plugin, become và các tùy chọn liên quan được lấy theo ngữ cảnh host delegate.

Nếu lệnh trên load balancer cần địa chỉ backend của web server, hãy tham chiếu rõ ràng:

```yaml
- name: Dang ky backend tren load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - add
      - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
      - "{{ hostvars[inventory_hostname]['app_port'] | string }}"
  delegate_to: lb01
```

Không dùng `ansible_host` không định danh trong tình huống này rồi mặc định nó là địa chỉ backend; biến connection có thể đang phản ánh host được delegate.

## 3. delegate_to: chuyển task sang host khác

Cú pháp cơ bản:

```yaml
- name: Thuc hien thao tac tren load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - status
  delegate_to: lb01
```

Task nằm trong play của nhóm host nào vẫn tuân theo phạm vi play đó. Với mỗi host gốc, Ansible xử lý task; module chạy trên host delegate.

Những trường hợp thường dùng:

| Nhu cầu | Host gốc | Host delegate |
| --- | --- | --- |
| Tạm loại một web node khỏi pool | Web node đang rollout | Load balancer |
| Đăng ký backend sau khi deploy | Web node vừa sẵn sàng | Load balancer |
| Gửi thông báo tổng hợp | Host trong play | Control node |
| Gọi API điều phối triển khai | Host được xử lý | Máy chạy API/automation gateway |
| Cập nhật DNS hoặc service registry | Host ứng dụng | Máy quản lý DNS/registry |

### 3.1. Delegate tới localhost

```yaml
- name: Ghi nhan host dang duoc rollout tren control node
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\\n"
      - "{{ inventory_hostname }}"
  delegate_to: localhost
  register: delegated_record
  changed_when: false
```

Lệnh được chạy trên control node (qua local connection tương ứng), nhưng chuỗi truyền vào vẫn được tạo từ host gốc. Nên dùng `delegate_to: localhost` cho thao tác thực sự cần chạy ở control node, như cập nhật một file điều phối cục bộ hoặc gọi công cụ đã cài ở máy điều khiển.

### 3.2. local_action là dạng viết tắt

Có thể viết tương đương với `delegate_to: localhost` bằng `local_action`:

```yaml
- name: Chay lenh tren control node
  local_action:
    module: ansible.builtin.command
    argv:
      - /usr/bin/printf
      - "%s\\n"
      - "{{ inventory_hostname }}"
  changed_when: false
```

`local_action` là cú pháp rút gọn cho action chạy local. Với playbook mới, `delegate_to: localhost` thường giúp biểu đạt nơi thực thi rõ ràng và nhất quán với các delegation khác. Không dùng cả hai cách cùng một task.

### 3.3. Không phải action nào cũng có thể delegate

Một số action không cần kết nối tới managed node nên không thể delegate theo nghĩa chuyển quá trình thực thi, ví dụ:

- `ansible.builtin.debug`.
- `ansible.builtin.include_tasks` và một số action include/import.
- `ansible.builtin.add_host`.

Các action này được xử lý ở control node hoặc tại tầng điều khiển Ansible. Thêm `delegate_to` vào chúng không biến chúng thành lệnh chạy trên host khác. Khi cần thực thi một lệnh ở host delegate, dùng module có connection thực sự như `command`, `shell`, `uri`, `copy`, `template` hoặc module phù hợp với dịch vụ đích.

## 4. Biến được phân giải thế nào khi task delegate?

Đây là phần cần hiểu kỹ nhất khi viết playbook nhiều host.

Trong task delegated:

- `inventory_hostname` vẫn là host gốc.
- Các connection variables và tùy chọn thực thi như `ansible_host`, `ansible_user`, `ansible_connection`, `become`/connection context và interpreter được phân giải theo host delegate khi thích hợp.
- Biến từ host gốc không tự động trở thành biến của host delegate.
- Nếu cần dữ liệu riêng của host gốc, tham chiếu tường minh qua `hostvars[inventory_hostname]`.
- Nếu cần dữ liệu của host delegate, có thể tham chiếu `hostvars['lb01']` hoặc biến được phân giải trong delegated context.

Ví dụ minh họa hai nguồn dữ liệu:

```yaml
- name: Gui backend cua host goc toi load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - add
      - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
  delegate_to: lb01
```

Trong ví dụ này, `hostvars[inventory_hostname]` luôn trỏ đến host gốc, còn task dùng connection đến `lb01`.

Để tránh xung đột tên, hãy đặt biến có namespace rõ ràng:

- `web_backend_address` và `web_backend_port` trên group/host web.
- `lb_api_endpoint` và `lb_api_user` trên host/group load balancer.
- `deployment_environment` ở nơi quản lý môi trường.

Khi viết task delegation, không nên dựa vào biến không rõ nguồn nếu cùng tên xuất hiện ở cả hai host.

## 5. Kết quả register thuộc về host nào?

`register` lưu kết quả của task theo host gốc đang được xử lý trong play, dù task được thực thi ở host delegate.

Ví dụ:

```yaml
- name: Lay trang thai load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - status
      - "{{ inventory_hostname }}"
  delegate_to: lb01
  register: lb_status
  changed_when: false

- name: Hien thi ket qua cho host goc
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }}: {{ lb_status.stdout }}"
```

Với `web01`, kết quả được lưu dưới ngữ cảnh host `web01`; khi play xử lý `web02`, task thực hiện trên `lb01` lần nữa và kết quả của host `web02` nằm trong ngữ cảnh host `web02`.

Có thể tham chiếu kết quả theo host qua `hostvars` ở task sau trong cùng lượt chạy, nhưng phải bảo đảm host đó đã thực thi task và biến đã được tạo:

```jinja2
{{ hostvars['web01']['lb_status']['stdout'] }}
```

Nếu `web01` chưa chạy đến task register hoặc task bị skipped, không nên giả định `lb_status.stdout` tồn tại.

### 5.1. Lỗi phổ biến: ghi đè một file chung

Giả sử mỗi host trong group web delegate về localhost để ghi cùng một file:

```yaml
- name: Ghi thong tin backend vao mot file chung
  ansible.builtin.lineinfile:
    path: /tmp/backends.txt
    line: "{{ inventory_hostname }} {{ hostvars[inventory_hostname]['ansible_host'] }}"
    create: true
  delegate_to: localhost
```

Vì play tasks thường chạy song song qua nhiều fork, nhiều host có thể cùng sửa một file trên localhost. Điều này tạo race condition hoặc kết quả không ổn định, đặc biệt với task copy/template ghi toàn bộ file. Delegation không tự tuần tự hóa các task.

Các cách xử lý:

- Dùng một task tổng hợp với `run_once: true` và loop trên danh sách host.
- Dùng `throttle: 1` để giới hạn đồng thời của task delegated khi thiết kế phù hợp.
- Tách thành play riêng chạy trên localhost và dùng `hostvars`/`groups` để tổng hợp dữ liệu.
- Ghi file riêng theo host nếu không cần một file chung.

Ví dụ tổng hợp trên localhost:

```yaml
- name: Tao danh sach backend mot lan tren control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Ghi file backend tu inventory
      ansible.builtin.copy:
        dest: /tmp/backends.txt
        mode: "0644"
        content: |
          {% for host in groups['web'] | sort %}
          {{ host }} {{ hostvars[host]['ansible_host'] }}:{{ hostvars[host]['app_port'] }}
          {% endfor %}
```

Đây là một play riêng trên localhost, không phải task delegated. Cách này thường dễ kiểm soát hơn khi mục tiêu là tạo một file tổng hợp từ toàn bộ inventory.

## 6. delegate_facts: facts được gán cho host nào?

Mặc định, facts được thu thập bởi một task delegated thường được gán cho **host gốc** (`inventory_hostname`), không phải host đã thực sự tạo ra facts.

Nếu muốn facts thuộc về host delegate, dùng `delegate_facts: true`.

Ví dụ: play nhắm nhóm ứng dụng, nhưng cần thu thập facts từ nhóm database:

```yaml
- name: Thu thap facts database tu play web
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather facts from database nodes
      ansible.builtin.setup:
      delegate_to: "{{ item }}"
      delegate_facts: true
      loop: "{{ groups['database'] }}"
      run_once: true
```

Kết quả: facts thu thập từ `db01` được lưu cho `db01`, không gán nhầm vào `web01` hoặc `web02`. Sau đó có thể đọc:

`run_once: true` tránh lặp vòng lặp database cho từng web host khi play chạy trong một batch. Nếu thêm `serial`, `run_once` chạy một lần trên mỗi batch; cần thiết kế điều kiện play-wide riêng nếu mục tiêu là chỉ thu thập đúng một lần cho toàn bộ play.

```jinja2
{{ hostvars['db01']['ansible_facts']['distribution'] }}
```

Điều kiện: database host phải tồn tại trong inventory, có connection hợp lệ, Python phù hợp với setup trên managed node và việc thu thập facts phải thành công.

So sánh:

| Cấu hình | Facts được gán cho |
| --- | --- |
| Task setup delegated, không đặt `delegate_facts` (mặc định false) | Host gốc của task |
| Task setup delegated, `delegate_facts: true` | Host được delegate tới |
| Task không thu thập facts | Không có facts mới được tạo |

`delegate_facts` điều chỉnh nơi gán **facts**, không thay đổi `inventory_hostname` hay biến host sở hữu task. Cũng không nên nhầm với `register`: kết quả register và facts có quy tắc lưu trữ khác nhau.

## 7. run_once: chỉ chạy một lần trong phạm vi batch

`delegate_to` một mình không giới hạn số lần chạy. Nếu play nhắm 20 web host và task delegate tới cùng một load balancer, mặc định task có thể chạy 20 lần — một lần theo mỗi host gốc.

Khi thao tác chỉ cần thực hiện một lần trong batch, dùng `run_once: true`:

```yaml
- name: Tao mot release marker tren control node
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\\n"
      - "release-start"
  delegate_to: localhost
  run_once: true
  changed_when: false
```

`run_once` chạy task trên host đầu tiên của batch hiện tại; nếu kết hợp `delegate_to`, module được thực thi trên host delegate. Kết quả và facts của task được áp dụng cho các host trong batch theo semantics của Ansible.

### 7.1. run_once và serial: cẩn trọng

Nếu play dùng:

```yaml
- name: Rolling deployment
  hosts: web
  serial: 2
  tasks:
    - name: Notify start of batch
      ansible.builtin.debug:
        msg: "Starting a batch"
      run_once: true
```

Với `serial: 2`, `run_once` được chạy một lần cho **mỗi batch**, không nhất thiết một lần toàn play. Nếu play có 10 host, có thể có 5 batch và task run_once chạy 5 lần.

Nếu yêu cầu đúng một lần trên toàn bộ tập host của play, có thể chọn host đầu tiên rõ ràng:

```yaml
- name: Execute a play-wide operation once
  ansible.builtin.command:
    argv:
      - /usr/local/bin/release-prepare
  delegate_to: localhost
  when: inventory_hostname == ansible_play_hosts_all[0]
```

Cách này cần kiểm tra danh sách host thực tế, host limit và điều kiện chiến lược chạy. Không thay thế tùy tiện `run_once` bằng biểu thức trên nếu mục tiêu thật là một lần mỗi batch.

## 8. throttle và điều phối truy cập cùng một host delegate

Mặc định Ansible chạy task song song theo strategy và số fork. Nếu nhiều web host cùng delegate tới một load balancer, các lệnh trên load balancer có thể chạy đồng thời.

`throttle` giới hạn số worker đồng thời cho một task hoặc block khi cần hạn chế tài nguyên dùng chung:

```yaml
- name: Cap nhat pool tren load balancer tung lan mot
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - disable
      - "{{ inventory_hostname }}"
  delegate_to: lb01
  throttle: 1
```

`throttle: 1` tuần tự hóa task này trong phạm vi thực thi của play, giúp tránh nhiều worker cùng sửa trạng thái dùng chung. Nó không biến task thành run_once; task vẫn được xử lý cho từng host gốc, lần lượt.

| Cơ chế | Mục đích | Kết quả |
| --- | --- | --- |
| `delegate_to` | Chọn nơi thực thi task | Task chạy ở host khác |
| `run_once` | Giảm số lần thực hiện | Một lần mỗi batch |
| `serial` | Chia host thành batch | Giới hạn số host trong một đợt |
| `throttle` | Giới hạn concurrency task | Giảm số lần thực thi đồng thời |
| `forks` | Giới hạn worker chung của Ansible | Điều chỉnh mức song song toàn run |

Nếu task ghi vào file chung trên delegate, `throttle: 1` hoặc một play tổng hợp có thể cần thiết. Nhưng việc tuần tự hóa không giải quyết xung đột nghiệp vụ nếu lệnh sau ghi đè kết quả của lệnh trước.

## 9. Quy trình orchestration: triển khai web node qua load balancer

Một quy trình rolling deployment điển hình:

1. Với từng web node, yêu cầu load balancer đưa node ra khỏi pool.
2. Cập nhật file cấu hình hoặc phiên bản ứng dụng trên web node.
3. Khởi động/reload service trên web node.
4. Kiểm tra health endpoint.
5. Chỉ khi health check đạt, yêu cầu load balancer đưa node trở lại pool.
6. Sang node tiếp theo theo batch.

Playbook khung:

```yaml
---
- name: Rolling update web nodes with load balancer
  hosts: web
  serial: 1
  gather_facts: false
  become: true

  tasks:
    - name: Disable current backend on load balancer
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lbctl
          - disable
          - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
      delegate_to: lb01
      become: false

    - name: Deploy application configuration
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload application

    - name: Apply queued handler before health check
      ansible.builtin.meta: flush_handlers

    - name: Check application health on current web node
      ansible.builtin.uri:
        url: "http://127.0.0.1:8080/health"
        status_code: 200
      register: health_result
      retries: 10
      delay: 3
      until: health_result.status == 200

    - name: Re-enable backend after successful health check
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lbctl
          - enable
          - "{{ hostvars[inventory_hostname]['ansible_host'] }}"
      delegate_to: lb01
      become: false

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

Đây là khung minh họa, không chạy trực tiếp nếu chưa thay bằng công cụ load balancer, service, file và endpoint hợp lệ. Các giả định:
- `lb01` nằm trong inventory và có tool `lbctl`.
- Tài khoản Ansible trên lb01 có quyền gọi công cụ, không cần dùng become trong ví dụ.
- Web node đã có service và đường dẫn cấu hình tương ứng.
- Health endpoint trả HTTP 200 khi node thực sự sẵn sàng.
- `serial: 1` đảm bảo mỗi batch chỉ xử lý một web host, giảm rủi ro đưa nhiều node ra khỏi pool cùng lúc.

Nếu health check thất bại, task add backend không chạy theo luồng thông thường và host bị failed. Cần có quy trình phục hồi/đưa node vào trạng thái bảo trì, không tự động enable backend khi chưa xác nhận dịch vụ an toàn.

## 10. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Task delegate tới lb01 nhưng lệnh nhận nhầm địa chỉ lb01 làm backend | Dùng biến connection trong delegated context thay vì biến host gốc | Dùng `hostvars[inventory_hostname]['ansible_host']` |
| `inventory_hostname` vẫn in web01 dù task chạy trên lb01 | Đây là hành vi đúng: nó giữ host gốc | Dùng inventory/biến host delegate nếu cần định danh đích |
| Biến từ host gốc bị undefined khi delegate | Delegated context không tự kế thừa mọi biến host gốc | Tham chiếu qua `hostvars[inventory_hostname]` |
| Task thực hiện trên localhost nhiều lần | Task vẫn chạy theo từng host gốc | Dùng `run_once` nếu thật sự chỉ cần một lần |
| File chung trên localhost bị ghi đè hoặc mất dòng | Các delegated task chạy song song | Dùng `throttle: 1`, run_once với loop, hoặc play tổng hợp riêng |
| Facts database xuất hiện ở web host | Mặc định facts delegated gắn về host gốc | Dùng `delegate_facts: true` |
| `hostvars['db01']['ansible_facts']` chưa có | Facts chưa được gather hoặc task setup chưa chạy thành công | Thu thập facts, đặt thứ tự play/limit đúng và xác minh |
| Debug không chạy ở delegate dù có delegate_to | Action debug không cần connection và không thể delegate | Dùng module connection-aware như command/uri để thực thi tại delegate |
| run_once chạy nhiều lần | Play dùng serial, run_once chạy mỗi batch | Chọn điều kiện play-wide phù hợp nếu chỉ được chạy một lần toàn play |
| Throttle 1 vẫn chạy nhiều lần | Throttle giới hạn song song, không giới hạn tổng số lần | Dùng run_once hoặc điều kiện phù hợp |
| Delegate host không có trong inventory gây khó hiểu biến | Host delegate ngoài inventory không có đầy đủ host/group vars | Đưa host vào inventory hoặc khai báo host tường minh |
| Delegate task bị lỗi sudo | become kế thừa/được đánh giá trong delegated context hoặc user không có quyền | Đặt become phù hợp tại task, kiểm tra quyền trên host thực thi |
| Host delegate không kết nối được | Sai DNS/IP/user/key hoặc connection plugin | Xác minh connection riêng của host delegate |
| Đưa node vào pool dù health chưa đạt | Task enable không bị ràng buộc đúng với health check | Giữ task enable sau retry/validation và để failure chặn luồng |

## 11. Quy trình kiểm tra trước khi triển khai

Trước khi chạy orchestration thật:

```bash
# Xem host được chọn trong play
ansible-playbook -i inventory.yml site.yml --list-hosts

# Kiểm tra cú pháp
ansible-playbook -i inventory.yml site.yml --syntax-check

# Xem biến inventory của host gốc và delegate
ansible-inventory -i inventory.yml --host web01 --yaml
ansible-inventory -i inventory.yml --host lb01 --yaml

# Mô phỏng trên một host thử nghiệm nếu module hỗ trợ check mode
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
```

`--check` không thực thi đầy đủ mọi hành động; các lệnh bên ngoài và module không hỗ trợ check mode có thể không phản ánh đúng lượt chạy thật. `--diff` có thể hiển thị dữ liệu nhạy cảm. Đặc biệt với delegation, cần xác minh host đích, tài khoản kết nối và quyền become của **máy delegate**, không chỉ host gốc.

## 12. Lab có thể chạy trên control node: phân biệt host gốc và nơi thực thi

Lab dùng hai alias inventory logic kết nối local và delegate tới localhost. Nó không cần máy web/load balancer thật; mục đích là quan sát task được xử lý theo host gốc nhưng chương trình thực thi trên localhost.

Tạo `inventory-lab.yml`:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_connection: local
          app_port: 8080
        web02:
          ansible_connection: local
          app_port: 8081
```

Tạo `delegation-lab.yml`:

```yaml
---
- name: Quan sat delegated execution context
  hosts: web
  gather_facts: false

  tasks:
    - name: Chay printf tren localhost voi ten host goc
      ansible.builtin.command:
        argv:
          - /usr/bin/printf
          - "%s\\n"
          - "{{ inventory_hostname }}:{{ hostvars[inventory_hostname]['app_port'] }}"
      delegate_to: localhost
      register: delegated_output
      changed_when: false

    - name: Xem ket qua duoc register tren host goc
      ansible.builtin.debug:
        msg:
          - "Original host={{ inventory_hostname }}"
          - "Output from delegated command={{ delegated_output.stdout }}"
          - "Original app port={{ hostvars[inventory_hostname]['app_port'] }}"
```

Chạy trên môi trường POSIX có `/usr/bin/printf`:

```bash
ansible-playbook -i inventory-lab.yml delegation-lab.yml
```

Kết quả dự kiến có hai lần task command được xử lý:
- Theo ngữ cảnh `web01`, lệnh trên localhost in `web01:8080`.
- Theo ngữ cảnh `web02`, lệnh trên localhost in `web02:8081`.

Điều cần quan sát:
1. Module command được delegate tới localhost.
2. Dữ liệu `inventory_hostname` và app port được lấy từ host gốc đang được xử lý.
3. `register` lưu kết quả tương ứng với host gốc.
4. Task debug kế tiếp là action control-node, không delegate; nó hiển thị kết quả đã register của từng host.

Alias `web01` và `web02` dùng local connection để làm lab tự chứa. Đây không phải mô hình kết nối mạng thực tế; khi triển khai thật, inventory phải có địa chỉ và credential phù hợp.

### 12.1. Lab run_once và serial

Thử playbook:

```yaml
---
- name: Quan sat run_once voi serial
  hosts: web
  connection: local
  gather_facts: false
  serial: 1

  tasks:
    - name: Task run_once trong batch
      ansible.builtin.debug:
        msg: "Run once for current batch"
      run_once: true
```

Với `serial: 1`, mỗi batch chứa một host, vì thế task run_once được xét một lần trên mỗi batch. Đây là cách kiểm chứng tại sao `run_once` không luôn đồng nghĩa “một lần trong cả playbook”.

## 13. Bài tập tự kiểm tra

1. Trong play `hosts: web`, khi task của web01 có `delegate_to: lb01`, `inventory_hostname` là gì?
2. Task thực thi trên lb01 nhưng cần địa chỉ backend của web01 thì nên lấy biến bằng biểu thức nào?
3. Vì sao `delegate_to` không tự khiến task chỉ chạy một lần?
4. Kết quả `register` của task delegated được gắn với host nào?
5. Khi dùng setup delegated để thu facts database, vì sao cần `delegate_facts: true`?
6. `run_once` kết hợp `serial` có thể chạy bao nhiêu lần?
7. `throttle: 1` khác `run_once` ở mục tiêu nào?
8. Vì sao nhiều host cùng delegate ghi vào một file có thể gây race condition?
9. Tại sao `debug` không phải ví dụ hợp lệ để chứng minh module được delegate tới host khác?
10. Khi delegate tới hostname không có trong inventory, bạn cần chú ý gì về biến và connection?
11. Trong quy trình rolling deployment, vì sao cần disable backend trước, rồi chỉ enable lại sau health check?
12. Khi kiểm tra `--check --diff`, tại sao phải xác minh cả host gốc lẫn host delegate?

**Tiêu chí hoàn thành:** Bạn xác định đúng host sở hữu task và host thực thi, tham chiếu đúng biến của từng host, phân biệt nơi nhận register/facts, kiểm soát số lần và mức song song khi delegation, đồng thời thiết kế được một luồng rolling deployment qua load balancer.

## Tài liệu tham khảo

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Special Variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
- [Ansible — Playbook Keywords: delegate_to and delegate_facts](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

