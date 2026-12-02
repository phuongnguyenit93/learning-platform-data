# Phân biệt lặp theo dữ liệu với xử lý theo lô ở mức host trong Ansible

Một hệ thống Ansible có thể cần tạo **ba thư mục trên mỗi máy** và đồng thời phải **triển khai lần lượt hai máy trong nhóm máy chủ web**. Hai yêu cầu đều liên quan đến “lặp”, nhưng chúng giải quyết **hai chiều hoàn toàn khác nhau**:

- **`loop`** lặp **một task trên các phần tử dữ liệu**, chẳng hạn từng user, file, package hoặc endpoint **trên mỗi host được chọn**.
- **`serial`** chia **các host của một play thành từng lô** (*batch*). Ansible hoàn thành phần việc của lô hiện tại trước khi bắt đầu lô tiếp theo.

Phân biệt đúng hai cơ chế này giúp tránh các lỗi như tạo cùng tài nguyên nhiều lần, cập nhật đồng thời cả cụm dịch vụ hoặc hiểu nhầm `serial: 2` là “chỉ chạy hai phần tử của list”.

Bài học thuộc chương **Điều kiện và vòng lặp** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ học cách phối hợp `loop`, `when`, `serial`, `forks`, `throttle` và chiến lược thực thi; thực hành một playbook mô phỏng tại máy cục bộ và phân tích một kịch bản triển khai nhiều host có kiểm soát. Những kiến thức này kết nối trực tiếp với inventory, kết nối, biến Jinja2, roles, collections, Vault và quy trình kiểm tra thay đổi trước khi triển khai.

## 1. Hai trục thực thi: host và phần tử dữ liệu

Giả sử inventory có năm host:

```ini
[webservers]
web01
web02
web03
web04
web05
```

Mỗi host cần được kiểm tra ba thành phần:

```yaml
checks:
  - name: config
    enabled: true
  - name: service
    enabled: true
  - name: health
    enabled: true
```

Nếu task có `loop: "{{ checks }}"` và play chọn cả nhóm `webservers`, task có **ba lượt xử lý item cho mỗi host**: tổng cộng tối đa `5 × 3 = 15` lượt thực thi task theo phần tử (giả định không có lỗi, điều kiện bỏ qua hoặc cơ chế dừng sớm).

Nếu thêm `serial: 2`, số lượt xử lý item vẫn vậy. Khác biệt là **play xử lý các host thành những nhóm có tối đa hai host**.

```text
                       PLAY: hosts = webservers
                                  │
                    serial: 2 chia theo host
                                  │
           ┌──────────────────────┼────────────────────┐
           ▼                      ▼                    ▼
    Lô 1: web01, web02     Lô 2: web03, web04      Lô 3: web05
           │                      │                    │
           ▼                      ▼                    ▼
     Mỗi host lặp:          Mỗi host lặp:          Host lặp:
      config                 config                 config
      service                service                service
      health                 health                 health
           │                      │                    │
           └──────── hoàn thành lô trước ───────────────┘
                            rồi mới tiếp
```

Tên và thứ tự host ở sơ đồ giả định chúng được Ansible chọn theo đúng thứ tự liệt kê. Với inventory động, tùy chọn sắp xếp hoặc host bị loại qua `--limit`, thứ tự thực tế có thể khác. Sơ đồ mô tả **các lô và phạm vi**, không cam kết thứ tự in log chính xác giữa các host trong cùng lô.

### Bảng phân biệt nhanh

| Câu hỏi | `loop` | `serial` |
| --- | --- | --- |
| Tác động lên đối tượng nào? | **Item trong list/dữ liệu** | **Host** thuộc play |
| Khai báo ở đâu? | Trong **task** | Ở cấp **play** |
| Lựa chọn máy đích? | Không tự đổi tập host | Chia tập host đã chọn thành các lô |
| Một host xử lý mấy item? | Theo số phần tử và điều kiện `when` | Không quyết định số item |
| Giới hạn số host cùng tham gia một lô? | Không | Có |
| Dùng cho tình huống nào? | Tạo user, thư mục, file, cấu hình nhiều mục | Rolling update, canary, giảm phạm vi triển khai |
| Có đảm bảo không gián đoạn dịch vụ? | Không | Không; vẫn cần health check và dự phòng |

**Ghi nhớ:** `loop` điều khiển **lặp theo dữ liệu trong task**; `serial` điều khiển **phân lô host khi chạy cả play**. Hai cơ chế có thể được dùng đồng thời.

## 2. `loop`: chạy một task trên nhiều phần tử cho từng host

Một ví dụ quản lý thư mục ứng dụng:

```yaml
- name: Bảo đảm các thư mục ứng dụng tồn tại
  ansible.builtin.file:
    path: "{{ item['path'] }}"
    state: directory
    owner: root
    group: root
    mode: "{{ item['mode'] }}"
  loop:
    - path: /opt/catalog/config
      mode: '0750'
    - path: /opt/catalog/data
      mode: '0750'
    - path: /opt/catalog/logs
      mode: '0755'
  loop_control:
    label: "{{ item['path'] }}"
```

Nếu play chạy trên ba host, mỗi host đều được yêu cầu bảo đảm cả ba thư mục. Về logic, task xử lý chín cặp `(host, item)`. Module `ansible.builtin.file` có thể báo `changed` ở một số cặp và `ok` ở những cặp đã đạt trạng thái mong muốn.

`loop_control.label` rút gọn thông tin hiển thị của item trong output, hữu ích khi mỗi item là dictionary lớn. Nó **không bảo vệ bí mật**; với task chứa secret, dùng `no_log: true` khi phù hợp và kiểm soát quyền đọc log.

### `item` thuộc phạm vi vòng lặp của task

Mặc định Ansible đặt phần tử hiện tại vào biến `item`:

```yaml
- name: In từng cổng đã cấu hình
  ansible.builtin.debug:
    msg: "Host {{ inventory_hostname }} có cổng {{ item }}"
  loop:
    - 8080
    - 9090
```

`inventory_hostname` là tên host đang xử lý. `item` là phần tử hiện tại của vòng lặp. Không nên hiểu một `item` là một host chỉ vì đôi khi list đầu vào tình cờ chứa tên host.

Nếu có include hoặc vòng lặp lồng nhau, đổi tên biến để tránh nhầm:

```yaml
- name: In thông tin dịch vụ
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} / {{ service['name'] }}:{{ service['port'] }}"
  loop: "{{ service_endpoints }}"
  loop_control:
    loop_var: service
    label: "{{ service['name'] }}"
```

Trong ví dụ, `service_endpoints` phải là list dictionary có `name` và `port`, lấy từ vars, inventory hoặc role. Dùng `loop_var` rõ ràng sẽ dễ theo dõi hơn khi task được tái sử dụng.

### `when` đánh giá theo từng item

`when` gắn với một task có `loop` thường được đánh giá **cho từng phần tử**. Ví dụ:

```yaml
service_endpoints:
  - name: web
    port: 8080
    enabled: true
  - name: admin
    port: 8081
    enabled: false
  - name: metrics
    port: 9090
    enabled: true
```

```yaml
- name: Chỉ xử lý endpoint được bật
  ansible.builtin.debug:
    msg: "Cấu hình {{ item['name'] }} ở cổng {{ item['port'] }}"
  loop: "{{ service_endpoints }}"
  when: item['enabled'] | bool
  loop_control:
    label: "{{ item['name'] }}"
```

Trên mỗi host, `web` và `metrics` được xử lý; `admin` bị `skipped`. Vì `when` đã nhận biểu thức Jinja2, không viết `when: "{{ item['enabled'] }}"`.

Nếu list là tùy chọn, viết `loop: "{{ service_endpoints | default([]) }}"` để không chạy lượt item nào khi biến chưa định nghĩa. Với đầu vào từ API hoặc inventory động, nên kiểm tra nó thực sự là list để tránh che lỗi sai cấu trúc dữ liệu.

### Có cần `loop` để cài nhiều gói?

Không phải lúc nào cũng cần. Với một số module, truyền **cả danh sách** trong một lần gọi module là cách hiệu quả hơn:

```yaml
- name: Bảo đảm các công cụ quản trị hiện diện
  ansible.builtin.package:
    name:
      - curl
      - git
      - jq
    state: present
```

Cách này thường phù hợp hơn ba lần gọi module `package` bằng `loop` vì package manager có thể xử lý danh sách gói trong một thao tác. Cần xem khả năng của từng module; `loop` vẫn phù hợp khi mỗi phần tử có các thuộc tính khác nhau hoặc cần xử lý, báo cáo riêng.

## 3. `serial`: chia host thành lô để hoàn thành cả play

Một play không có `serial` thường chọn toàn bộ host phù hợp ở phạm vi play; số worker thực thi đồng thời vẫn bị giới hạn bởi `forks` và chiến lược thực thi.

Khi thêm `serial: 2`:

```yaml
---
- name: Xử lý máy web theo từng lô hai host
  hosts: webservers
  gather_facts: false
  strategy: linear
  serial: 2

  tasks:
    - name: Task A
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} chạy task A"

    - name: Task B
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} chạy task B"
```

Với năm host, Ansible chạy **Task A và Task B** trên hai host của lô 1, sau đó tiếp tục **Task A và Task B** trên hai host của lô 2, rồi hoàn thành lô 3. `serial` áp dụng cho **toàn bộ play**, không chỉ một task.

Trong chiến lược `linear`, các host trong cùng lô tiến qua các task theo từng bước: task hiện tại hoàn tất trên những host đang hoạt động trong lô trước khi chuyển sang task tiếp theo. Nhưng các host trong cùng một task có thể chạy song song tới giới hạn worker, nên không dựa vào thứ tự log để suy ra một host được xử lý trọn vẹn trước host kia.

### Nhiều kiểu khai báo kích thước lô

```yaml
serial: 1
```

Triển khai từng host một, hữu ích khi thay đổi có ảnh hưởng lớn hoặc chỉ có ít khả năng dự phòng.

```yaml
serial: "25%"
```

Mỗi lượt chọn một tỷ lệ phần trăm số host của play (Ansible luôn chọn ít nhất một host khi tính phần trăm quá nhỏ). Với 20 host, `25%` tương ứng các lô khoảng năm host.

```yaml
serial:
  - 1
  - 2
  - "25%"
```

Tạo lô đầu một host để kiểm tra sớm, lô tiếp hai host rồi những lô sau theo tỷ lệ. Có thể dùng danh sách số hoặc tỷ lệ; phần còn lại ở lô cuối có thể ít hơn kích thước dự kiến.

**Lưu ý:** `serial: 1` *không* có nghĩa chạy một task duy nhất, cũng không có nghĩa chỉ chạy một item trong `loop`. Nó chỉ giới hạn tối đa một host thuộc lô tại một thời điểm.

### `serial` không thay thế bước kiểm tra sức khỏe

Từng lô có thể hoàn thành về mặt Ansible nhưng ứng dụng vẫn lỗi nghiệp vụ. Nếu muốn rolling deployment an toàn, cần xác minh endpoint, metric, hoạt động load balancer và khả năng dự phòng. `serial` tự nó không tách host khỏi load balancer, không đặt cổng bảo vệ tại hệ thống bên ngoài và không tự động rollback.

## 4. Thực hành cục bộ: nhìn thấy cả hai trục mà không SSH

Tạo file `batch-vs-loop.yml`:

```yaml
---
- name: Minh họa loop theo item và serial theo host
  hosts: webservers
  gather_facts: false
  strategy: linear
  serial: 2

  vars:
    checks:
      - name: config
        enabled: true
      - name: service
        enabled: true
      - name: health
        enabled: false

  tasks:
    - name: In từng item trên từng host
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }} kiểm tra {{ check['name'] }}"
      loop: "{{ checks }}"
      loop_control:
        loop_var: check
        label: "{{ check['name'] }}"
      when: check['enabled'] | bool

    - name: In danh sách host của lô hiện tại
      ansible.builtin.debug:
        msg: "Lô hiện tại: {{ ansible_play_batch | join(', ') }}"
      run_once: true
```

Để tránh đụng tới máy thật, tạo inventory thử nghiệm `demo-hosts.ini` (chỉ chạy các task `debug`):

```ini
[webservers]
web01 ansible_connection=local
web02 ansible_connection=local
web03 ansible_connection=local
web04 ansible_connection=local
web05 ansible_connection=local
```

Chạy từ máy điều khiển đã cài Ansible:

```bash
ansible-inventory -i demo-hosts.ini --graph
ansible-playbook -i demo-hosts.ini batch-vs-loop.yml
```

Các alias `web01` đến `web05` trong bài thực hành đều dùng `ansible_connection=local`. Chúng chỉ phục vụ **mô phỏng cách Ansible chọn host**; không đại diện năm máy độc lập. Vì playbook chỉ có `debug` và tắt gather facts, nó không cần kết nối SSH đến những tên host này. Không thêm task ghi file, cài gói hoặc quản lý dịch vụ vào inventory mô phỏng này, vì các alias vẫn cùng trỏ về control node.

Kết quả logic được kỳ vọng:

| Lô | Host được xử lý | Các item được xử lý trên mỗi host |
| --- | --- | --- |
| 1 | `web01`, `web02` | `config`, `service`; `health` bị skip |
| 2 | `web03`, `web04` | `config`, `service`; `health` bị skip |
| 3 | `web05` | `config`, `service`; `health` bị skip |

Số lượt có xử lý là `5 host × 2 item bật = 10`; thêm năm lượt item bị skip. Task `run_once` cuối play được thực hiện **một lần trong từng lô**. Khi chạy thực tế, output Ansible sẽ thể hiện thứ tự theo host/task và các lượt được skip; bảng trên minh họa cách tính, không phải transcript đã thu được từ chạy lệnh.

### Thay một tham số để quan sát

- Đổi `serial: 2` thành `serial: 1`: có **năm lô**, nhưng mỗi host vẫn có hai item được xử lý.
- Đổi `serial: 2` thành `serial: 5`: có **một lô**, mỗi host vẫn xử lý đúng hai item được bật.
- Bật `health.enabled: true`: mỗi host xử lý ba item, nhưng **số lô host không đổi**.
- Đổi `hosts: webservers` thành `hosts: web01`: chỉ một host tham gia play, dù `serial` đang là 2.

Đó là cách trực quan để nhận thấy `loop` và `serial` tác động độc lập trên hai trục.

## 5. `forks`, `throttle` và `strategy` điều khiển điều gì?

Ngoài `loop` và `serial`, Ansible còn điều khiển số worker và nhịp tiến qua task.

| Cơ chế | Phạm vi chính | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| `forks` | Mức song song worker của Ansible | `-f 10` | Có tối đa số worker tương ứng khi thực thi |
| `serial` | Lô host trong **play** | `serial: 2` | Hoàn tất play trên hai host mỗi lô |
| `throttle` | Mức song song ở **task/block** | `throttle: 1` | Hạn chế số worker làm task đó cùng lúc |
| `strategy: linear` | Cách host tiến qua các task | `strategy: linear` | Các host trong lô tiến theo nhịp task |
| `strategy: free` | Cách host tiến qua các task | `strategy: free` | Host có thể tiến nhanh hơn host khác |
| `loop_control.pause` | Thời gian giữa **các item** trên một host | `pause: 2` | Dừng giữa những lượt xử lý dữ liệu |

### Giới hạn `forks`

Có thể cấu hình tại dòng lệnh:

```bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml -f 10
```

Hoặc trong `ansible.cfg`:

```ini
[defaults]
forks = 10
```

`forks` là giới hạn worker chạy đồng thời, **không có nghĩa** mỗi lô phải chứa 10 host hoặc từng list item được chạy song song. Nếu `serial: 2`, tăng `forks` từ 5 lên 20 không thể làm cùng lúc 20 host của play đó được đưa vào lô.

### Giới hạn tác vụ bằng `throttle`

Ví dụ một task có thể gây tải lớn cho API:

```yaml
- name: Thực hiện tác vụ nặng trên từng host
  ansible.builtin.command: /usr/local/bin/app-reindex
  throttle: 1
```

`throttle: 1` giới hạn mức song song của task trên các host, hữu ích khi tác vụ tác động tới cơ sở dữ liệu hoặc dịch vụ có giới hạn tốc độ. Đây là lệnh minh họa, chỉ dùng khi chương trình thực sự tồn tại, quyền chạy hợp lệ và có kế hoạch khôi phục.

`throttle` **chỉ giảm** mức song song đã cho phép bởi `forks` và `serial`; nó không thể làm tăng số host vượt giới hạn của các cơ chế kia. `throttle` cũng không biến mỗi phần tử `loop` thành một host riêng.

### Khác biệt giữa chiến lược `linear` và `free`

Với `linear` (hành vi mặc định thông dụng), các host trong lô hoàn thành task đang xét rồi mới chuyển sang task tiếp theo. Với `free`, một host chạy nhanh có thể tiến sang task sau trong khi host khác còn làm task trước.

Vì vậy, nếu quy trình đòi hỏi **kiểm soát nhịp bước theo lô**, dùng `strategy: linear` và kiểm tra rõ điều kiện. Không nên dựa vào `strategy: free` rồi giả định các host luôn đồng bộ qua từng task. Việc giới hạn lô bằng `serial` vẫn có vai trò riêng với chiến lược thực thi; cần hiểu cả hai khi thiết kế rolling deployment.

## 6. Những bẫy của `run_once` khi kết hợp `serial`

Người học thường thấy `run_once: true` và hiểu là “chạy đúng một lần cho **toàn bộ playbook**”. Cách hiểu này có thể sai khi `serial` được bật.

Ví dụ:

```yaml
- name: Báo cáo host đang nằm trong lô
  ansible.builtin.debug:
    msg: "Batch: {{ ansible_play_batch | join(',') }}"
  run_once: true
```

Nếu play có `serial: 2` và năm host, task trên có thể được thực thi **ba lần**, mỗi lần trên một host đại diện của lô tương ứng. Tương tự, `run_once` kết hợp `delegate_to: localhost` **vẫn thường chạy mỗi lô một lần**, chứ không mặc nhiên chỉ một lần toàn cục.

| Cách làm | Phạm vi thực thi |
| --- | --- |
| `run_once: true` trong play có `serial: 2` | Một lần **mỗi lô** |
| `delegate_to: localhost` trên task bình thường | Task vẫn phát sinh **theo từng host gốc** |
| `run_once + delegate_to: localhost` trong play có `serial` | Một lần trên localhost **mỗi lô** |
| Một play riêng `hosts: localhost` | Có thể tổ chức bước chạy một lần độc lập với các lô host |

**Tình huống dễ gây hậu quả:** một migration cơ sở dữ liệu cần chạy **một lần cho cả đợt triển khai**. Nếu để task migration trong play rolling có `serial: 2` với `run_once: true`, nó có thể chạy lại ở mỗi lô.

Một cấu trúc dễ kiểm soát hơn:

```yaml
---
- name: Chuẩn bị phát hành một lần trên control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Kiểm tra thông tin phiên bản sẽ triển khai
      ansible.builtin.debug:
        msg: "Đã chuẩn bị metadata cho bản phát hành"

- name: Triển khai ứng dụng theo lô host
  hosts: webservers
  strategy: linear
  serial: 2
  tasks:
    - name: Công việc dành cho từng host
      ansible.builtin.debug:
        msg: "Đang chuẩn bị triển khai {{ inventory_hostname }}"
```

Đoạn trên chỉ minh họa cách tách **bước toàn cục** và **bước theo host**. Nếu thay task `debug` bằng migration thật, bạn vẫn cần điều kiện an toàn, khóa tranh chấp, backup, xử lý rollback và quy trình phê duyệt.

Khi cần một task chạy một lần trong play rolling, tài liệu Ansible còn mô tả điều kiện so với `ansible_play_hosts_all[0]`. Tuy nhiên, task chạy một lần trên **control node trong một play riêng** thường dễ hiểu, kiểm soát lỗi và review hơn.

## 7. Vì sao lặp trên tên host bằng `loop` có thể gây chạy trùng?

Xét lệnh có vấn đề:

```yaml
- name: Ví dụ nhầm giữa host và item
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Gửi một task sang từng máy trong group
      ansible.builtin.debug:
        msg: "Host gốc {{ inventory_hostname }}, item {{ item }}"
      delegate_to: "{{ item }}"
      loop: "{{ groups['webservers'] }}"
```

Giả sử có 5 host thuộc group `webservers`. Ansible chạy task **trên mỗi host gốc**, và trên mỗi host gốc lại lặp qua **cả 5 tên host** trong group: logic là `5 × 5 = 25` lượt thay vì năm lượt. Với task có tác dụng phụ, có thể gây xử lý trùng khó kiểm soát.

`delegate_to` thay đổi nơi thực thi của task phù hợp nhưng **không thay đổi số host gốc đã được play chọn**. Trong ví dụ này, dùng `loop` qua các host là dư thừa khi mục đích là chạy cùng task một lần trên từng host.

Cách mô tả đúng khi cần một task trên mỗi máy:

```yaml
---
- name: Một task cho từng host web
  hosts: webservers
  gather_facts: false
  tasks:
    - name: In tên host hiện tại
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}"
```

Nếu thật sự cần điều phối host từ control node (chẳng hạn tương tác API tập trung), hãy thiết kế một play riêng `hosts: localhost` và lặp qua danh sách host có chủ đích. Khi đó phải xem xét concurrency, dữ liệu truyền cho API và cách ghi kết quả. Không dùng cả `hosts: webservers` và `loop: "{{ groups['webservers'] }}"` chỉ để mô phỏng thứ tự triển khai.

### Trường hợp cần `loop` và `delegate_to` cùng lúc

Ví dụ cập nhật nhiều bản ghi DNS từ control node **một lần** cho mỗi record:

```yaml
---
- name: Minh họa xử lý danh sách record trên control node
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    records:
      - web01.example.net
      - web02.example.net
  tasks:
    - name: In record sẽ được kiểm tra
      ansible.builtin.debug:
        msg: "DNS record: {{ item }}"
      loop: "{{ records }}"
```

Đây là vòng lặp **theo record**, không phải rolling deployment. Khi thay `debug` bằng module thao tác DNS thật, cần bảo vệ token bằng Vault/secret manager và triển khai cơ chế cập nhật idempotent phù hợp.

## 8. Playbook triển khai nhiều host: phối hợp `loop`, `serial` và health check

Ví dụ sau mô tả một ứng dụng đã được cài dưới dạng service `catalog` trên các máy Debian/Ubuntu. Tất cả host trong group `webservers` có thể SSH, có quyền `become`, dịch vụ đọc file `/etc/catalog/catalog.env` và cung cấp endpoint `http://<host>:8080/health` trả HTTP 200 khi sẵn sàng. Máy điều khiển phải truy cập được endpoint đó.

**Các giả định này là điều kiện tiên quyết.** Playbook dưới đây chỉ minh họa cách tổ chức triển khai; việc có service, đường dẫn và endpoint đúng hay không cần xác minh trong hạ tầng thật.

Đặt biến cấu hình và danh sách thư mục trong playbook hoặc chuyển sang `group_vars` phù hợp:

```yaml
---
- name: Triển khai cấu hình catalog theo từng lô host
  hosts: webservers
  become: true
  gather_facts: false
  strategy: linear
  serial: 2
  any_errors_fatal: true

  vars:
    catalog_port: 8080
    catalog_environment: staging
    catalog_dirs:
      - path: /etc/catalog
        mode: '0750'
      - path: /var/log/catalog
        mode: '0755'

  tasks:
    - name: Bảo đảm thư mục trên từng host
      ansible.builtin.file:
        path: "{{ item['path'] }}"
        state: directory
        owner: root
        group: root
        mode: "{{ item['mode'] }}"
      loop: "{{ catalog_dirs }}"
      loop_control:
        label: "{{ item['path'] }}"

    - name: Render cấu hình catalog
      ansible.builtin.template:
        src: templates/catalog.env.j2
        dest: /etc/catalog/catalog.env
        owner: root
        group: root
        mode: '0644'
      notify: Khởi động lại catalog

    - name: Bảo đảm dịch vụ đang chạy
      ansible.builtin.service:
        name: catalog
        state: started
        enabled: true

    - name: Áp dụng handler trước khi kiểm tra sức khỏe
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra HTTP health của từng host từ control node
      ansible.builtin.uri:
        url: "http://{{ ansible_host | default(inventory_hostname) }}:{{ catalog_port }}/health"
        status_code: 200
        return_content: false
      delegate_to: localhost
      become: false
      register: health_result
      until: health_result.status | default(0) == 200
      retries: 3
      delay: 2

  handlers:
    - name: Khởi động lại catalog
      ansible.builtin.service:
        name: catalog
        state: restarted
```

Tạo template `templates/catalog.env.j2` tương ứng (nếu playbook đặt tại `playbooks/deploy-catalog.yml`, tệp template thường có thể đặt ở `playbooks/templates/catalog.env.j2`):

```jinja2
APP_PORT={{ catalog_port }}
APP_ENV={{ catalog_environment }}
```

Khi áp dụng ví dụ thực tế, bảo đảm service `catalog` thực sự đọc file này và có quy trình restart phù hợp. Các biến trong template có thể được đưa qua inventory/group vars theo môi trường thay vì hardcode trong playbook.

### Điều gì xảy ra khi có năm host?

Giả sử chọn `web01` tới `web05`:

1. **Lô 1:** `web01` và `web02`. Mỗi host lặp hai item trong `catalog_dirs` để tạo thư mục, render template, bảo đảm service và kiểm tra health.
2. `meta: flush_handlers` xử lý các handler đã được thông báo trong lô, nên health check được thực hiện **sau thay đổi dịch vụ** khi cần.
3. Nếu kết quả lô đạt yêu cầu, Ansible tiếp tục **lô 2** (`web03`, `web04`), rồi **lô 3** (`web05`).
4. `any_errors_fatal: true` yêu cầu dừng play khi xảy ra lỗi nghiêm trọng thay vì tiếp tục không kiểm soát trên các lô tiếp theo. Nó **không tự hoàn tác** những host đã thay đổi.

Task `file` với `loop` xử lý hai **thư mục trên mỗi host**. Task `uri` với `delegate_to: localhost` vẫn chạy **mỗi host một lần** để kiểm tra endpoint của chính host gốc. Do đó hai host trong một lô có thể tạo bốn thư mục và có hai lần health check, bất kể health check đều được thực thi từ control node.

### Những giới hạn cần biết

- `serial: 2` chỉ hạn chế phạm vi lô. Nếu cụm chỉ có hai node không dự phòng, tác động cùng lúc hai node vẫn có thể gây downtime.
- `any_errors_fatal` giúp ngừng xử lý các host còn lại khi lỗi, nhưng không thay thế rollback hoặc logic drain/enable của load balancer.
- `uri` cần endpoint truy cập được **từ control node**, không phải chỉ từ host đích. Kết nối mạng và đường dẫn URL phải đúng.
- `meta: flush_handlers` làm các handler được thông báo chạy sớm hơn điểm xử lý mặc định. Nếu cấu hình chưa được kiểm tra/validate, restart service có thể thất bại. Nên bổ sung cơ chế kiểm tra cú pháp ứng dụng nếu có.
- `--check --diff` chỉ dự đoán thay đổi ở module hỗ trợ. Chạy check mode khi thư mục/config/service chưa tồn tại có thể dẫn tới kết quả không đầy đủ hoặc lỗi phụ thuộc giữa các task.
- Không dùng `mode: '0644'` cho file chứa bí mật. Với secret, cân nhắc Ansible Vault, quyền đọc phù hợp và `no_log` tại task cần thiết.

## 9. Xử lý lỗi và điều kiện ở hai phạm vi

### Bỏ qua một item khác với bỏ qua một host

Trong task có `loop`:

```yaml
- name: Chỉ kiểm tra mục được bật
  ansible.builtin.debug:
    msg: "Đang xử lý {{ item['name'] }}"
  loop: "{{ checks }}"
  when: item['enabled'] | bool
```

Một item có `enabled: false` bị `skipped`; **host vẫn ở trong play** và các task sau vẫn có thể chạy.

Trái lại, khi một task trên một host báo `failed` hoặc `unreachable` mà không có xử lý lỗi thích hợp, Ansible có thể loại host đó khỏi các task sau. Với `serial`, lỗi còn ảnh hưởng điều kiện để tiếp tục các lô tiếp theo; tác động cụ thể phụ thuộc các từ khóa như `any_errors_fatal`, `max_fail_percentage` và `ignore_unreachable`.

### `until` lặp lại do điều kiện, không phải lô host

`until` dùng để **thử lại một task cho đến khi đạt điều kiện**, thường kết hợp `register`, `retries` và `delay`:

```yaml
- name: Chờ dịch vụ HTTP trên host sẵn sàng
  ansible.builtin.uri:
    url: "http://127.0.0.1:8080/health"
    status_code: 200
  register: health
  until: health.status | default(0) == 200
  retries: 5
  delay: 2
```

Ở ví dụ này, task thử lại trên **host đang chạy task** cho tới khi đạt HTTP 200 hoặc hết lượt thử. Nó không tự chia danh sách host. Nếu kết hợp `loop` và `until`, cơ chế retry áp dụng **cho từng item** theo điều kiện quy định.

Có thể dùng `loop_control.pause` để tạm dừng giữa những item trên host, nhưng đó **không phải** công cụ để chờ giữa các lô host. Với rolling deployment, nên kiểm tra health và điều kiện chuyển sang lô sau thay vì chỉ ngủ một khoảng thời gian cố định.

### `register` với `loop` cho kết quả theo phần tử

Ví dụ quan sát trạng thái file trên mỗi host:

```yaml
- name: Kiểm tra các đường dẫn quan trọng
  ansible.builtin.stat:
    path: "{{ item }}"
  loop:
    - /etc/hosts
    - /etc/hostname
  register: path_checks

- name: In trạng thái từng item
  ansible.builtin.debug:
    msg: "{{ result.item }} tồn tại: {{ result.stat.exists }}"
  loop: "{{ path_checks.results }}"
  loop_control:
    loop_var: result
    label: "{{ result.item }}"
```

`path_checks.results` là danh sách kết quả của **các item trên host hiện tại**. Nó không tự là báo cáo tập trung của tất cả host trong inventory. Muốn tổng hợp trạng thái toàn hệ thống, cần thiết kế bước tổng hợp có chủ đích và không giả định kết quả task của mọi host đã có sẵn cùng một lúc.

## 10. Kiểm tra phạm vi và tác động trước khi triển khai

Một quy trình phù hợp với thay đổi nhiều host:

1. **Chọn inventory rõ ràng:** xác định đúng nhóm hoặc nguồn inventory động, môi trường và tài khoản đang dùng.
2. **Xem số host:** dùng `ansible-inventory --graph` và `ansible-playbook --list-hosts` để biết phạm vi play.
3. **Tính số item:** xác minh độ dài list và điều kiện `when`; tính số lượt task có thể phát sinh bằng host × item khi thích hợp.
4. **Thiết kế lô:** chọn `serial` dựa vào khả năng dự phòng của ứng dụng và mục tiêu canary.
5. **Giới hạn worker khi cần:** đặt `forks` hoặc `throttle` cho task có tác động tới dịch vụ dùng chung.
6. **Kiểm tra trước:** chạy `--syntax-check`, `--check --diff` (với giới hạn đã biết) và xác minh template/đường dẫn.
7. **Chạy một phần nhỏ trước:** `--limit` một host đã được chọn, theo dõi health và các phụ thuộc.
8. **Triển khai theo lô và đánh giá kết quả:** không mở rộng khi có lỗi chưa hiểu rõ; chạy lại để kiểm tra idempotence và drift.

Ví dụ từ thư mục gốc của dự án thực tế:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-catalog.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-catalog.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-catalog.yml --limit web01 --check --diff
```

Các đường dẫn này là minh họa cho dự án có sẵn inventory và playbook tương ứng. Việc chọn `--limit web01` chỉ thu hẹp tập host **sau khi inventory được xây**; nó không giới hạn số item của `loop` trên `web01`. Khi chạy production, không để các biến nhạy cảm lộ qua `--diff` hoặc callback/log CI.

### `--list-hosts` không cho biết số item

Lệnh `--list-hosts` giúp biết **host nào** phù hợp với play, nhưng không phải công cụ đếm tổng lượt `loop` sẽ chạy. Số item có thể đến từ `group_vars`, `host_vars`, inventory động, `set_fact` hoặc module trả về; thậm chí khác nhau trên từng host. Khi đầu vào phức tạp, một task `assert` kiểm tra schema và một task `debug` chỉ in số lượng item không nhạy cảm có thể giúp xác minh kế hoạch.

## 11. Những lỗi thường gặp

| Triệu chứng hoặc giả định sai | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `serial: 2` nhưng task tạo ba thư mục trên từng host | Nhầm số host một lô với số item | Dùng `loop` theo danh sách thư mục; `serial` theo host |
| `loop` qua `groups['webservers']` trong play `hosts: webservers` | Lặp lại toàn bộ host trên mỗi host gốc | Để Ansible chọn host qua `hosts`, bỏ vòng lặp tên host |
| `delegate_to: localhost` tưởng là chạy một lần toàn cụm | Delegation đổi nơi thực thi, không đổi số host gốc | Dùng play điều phối riêng hoặc `run_once` đúng phạm vi |
| `run_once` chạy nhiều lần khi bật `serial` | `run_once` thực thi một lần **mỗi lô** | Tách bước toàn cục sang play `hosts: localhost` |
| Tăng `forks` nhưng lô vẫn chỉ có hai máy | `serial: 2` đang giới hạn số host thuộc lô | Điều chỉnh `serial` theo yêu cầu hệ thống |
| `throttle: 1` không giảm số item | `throttle` giới hạn worker theo task | Dùng `loop`/`when` để điều khiển item |
| `loop_control.pause` không tạo độ trễ giữa các lô | Nó tạm dừng giữa các item | Dùng kiểm tra sức khỏe/quy trình phê duyệt để chuyển lô |
| Host chậm chạy task sau khi host khác chưa xong | `strategy: free` cho phép mỗi host tiến theo nhịp riêng | Dùng `linear` nếu cần lockstep theo task |
| Task có `when` bỏ qua item nhưng play vẫn tiếp | `when` xét theo từng item, không loại host khỏi play | Xác định đúng mục tiêu skip và điều kiện lỗi |
| Một host lỗi nhưng những host khác vẫn tiếp tục | Cơ chế lỗi mặc định không bảo đảm dừng toàn fleet | Xem `any_errors_fatal`, `max_fail_percentage`, điều kiện dừng |
| `changed=0` dù dịch vụ không đáp ứng | Module không xác nhận sức khỏe nghiệp vụ | Thêm health check, validate và kiểm tra thực tế |
| Bật `--check` rồi tin có thể chạy thật ngay | Module và phụ thuộc không phải lúc nào cũng mô phỏng đầy đủ | Thử trên staging, canary, quan sát và có phương án khôi phục |

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành 1: xác định số lượt task

Có `hosts: webservers` gồm sáu host, `serial: 2` và `loop` qua bốn item. Giả sử không lỗi, không bỏ qua:

1. Xác định số lô: **3**.
2. Xác định số item trên mỗi host: **4**.
3. Xác định tổng lượt task theo cặp host–item: **24**.
4. Đổi `serial` thành 3: số lô trở thành **2**, còn tổng lượt host–item vẫn **24**.
5. Thêm `when` khiến một item trên mỗi host bị skip: số lượt thật sự xử lý còn **18**, trong khi lịch xử lý lô host vẫn như cũ.

### Bài thực hành 2: chạy mô phỏng và thay đổi biến

Dùng `batch-vs-loop.yml` và `demo-hosts.ini` ở phần 4:

1. Chạy và ghi lại từng nhóm host được `ansible_play_batch` hiển thị.
2. Đổi `serial` giữa 1, 2 và 5; đếm số lô.
3. Bật/tắt `health`; đếm số item thực sự chạy.
4. Thêm một host vào inventory; dự đoán số lô và kiểm chứng bằng log.
5. Đổi `run_once: true` thành task thường, xem số lần báo cáo lô khác thế nào.
6. Thử `--limit web01` để xác nhận số host được chọn có tác động tới `serial`.

### Bài thực hành 3: thiết kế rolling deployment

Giả sử có sáu máy web sau load balancer với tối thiểu bốn máy phải luôn phục vụ được. Hãy thiết kế một bản playbook:

- Tạo ba thư mục bằng `loop` trên từng máy.
- Triển khai theo lô tối đa hai máy bằng `serial: 2`.
- Đặt logic kiểm tra cú pháp cấu hình trước khi restart.
- Đặt một health check sau khi cập nhật từng host, trước khi cho phép tiếp tục lô sau.
- Xác định chỗ cần đưa host ra khỏi load balancer và đưa trở lại, nếu kiến trúc hỗ trợ.
- Thiết kế xử lý lỗi và phương án khôi phục; không giả định `serial` tự bảo đảm zero downtime.

Đây là bài tập lập kế hoạch; hãy kiểm tra mức dự phòng thực tế và hành vi health check trước khi triển khai lên hệ thống thật.

### Câu hỏi tự kiểm tra

**1. `loop` có phải là cách Ansible chạy đồng thời nhiều host không?**  
Không. `loop` lặp task theo dữ liệu trên mỗi host; việc chọn và thực thi host thuộc `hosts`, `serial`, `forks` và strategy.

**2. `serial: 1` có làm task chỉ chạy một item không?**  
Không. Nó giới hạn lô ở một host; host đó vẫn có thể xử lý toàn bộ list.

**3. `run_once: true` với `serial: 2` và sáu host chạy mấy lần?**  
Thông thường **ba lần** — một lần trên mỗi lô host.

**4. Khi dùng `delegate_to: localhost`, một task thông thường của play `hosts: webservers` được phát sinh bao nhiêu lần?**  
Một lần cho **mỗi host gốc** (và mỗi item nếu có `loop`), dù công việc phù hợp được thực thi từ localhost.

**5. `throttle` và `serial` có giống nhau không?**  
Không. `serial` chia lô host cho **toàn play**; `throttle` giảm số worker đồng thời của **task hoặc block**.

**6. Dùng `loop_control.pause` có đủ để kiểm soát rolling deployment không?**  
Không. Nó chỉ tạm dừng giữa các item, không tạo kiểm tra sức khỏe hoặc giới hạn lô host.

**7. Nếu task theo `loop` có một item `skipped`, host có bị loại khỏi play không?**  
Không mặc nhiên. Item bị skip không đồng nghĩa host thất bại hoặc bị loại.

**8. Cần điều gì ngoài `serial` để triển khai an toàn?**  
Cần xác minh inventory, kiểm tra thay đổi, giới hạn host, health check và khả năng dự phòng, xử lý lỗi, quan sát và kế hoạch khôi phục.

Khi viết playbook Ansible, hãy bắt đầu bằng hai câu hỏi riêng: **“Một host cần xử lý những dữ liệu nào?”** và **“Những host nào được triển khai trong cùng một lô?”**. Trả lời câu thứ nhất bằng `loop`/`when` và các biến Jinja2; trả lời câu thứ hai bằng `hosts`, `serial`, `forks`, `throttle` và chiến lược thực thi. Hiểu hai chiều này giúp tránh lặp công việc ngoài ý muốn và tổ chức triển khai nhiều máy theo phạm vi có thể kiểm soát.

## Tài liệu tham khảo chính thức

- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
