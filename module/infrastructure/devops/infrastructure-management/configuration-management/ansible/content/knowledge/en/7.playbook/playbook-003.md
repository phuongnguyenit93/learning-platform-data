# Khai báo hosts, gather_facts, become và thứ tự thực thi trong Ansible Playbook

## 1. Mục tiêu: hiểu chính xác Ansible sẽ tác động đến đâu và khi nào

Trong Ansible, một **playbook** là tệp YAML chứa một danh sách **play**. Mỗi play chọn nhóm máy cần quản lý, quy định các bước thực thi và thiết lập ngữ cảnh như cách kết nối, thu thập thông tin máy đích và nâng quyền. Một playbook có thể cấu hình nhiều loại máy theo thứ tự, ví dụ cấu hình cơ sở dữ liệu, sau đó cấu hình web server và cuối cùng kiểm tra dịch vụ.

Ba khóa cơ bản của play là:

- `hosts`: xác định **máy đích nào** thuộc play.
- `gather_facts`: xác định có **thu thập thông tin máy đích** trước các task thông thường hay không.
- `become`: yêu cầu Ansible **nâng quyền khi thực thi** công việc được hỗ trợ, ví dụ chạy task với quyền `root` qua `sudo`.

Để dự đoán kết quả vận hành chính xác, còn phải biết **thứ tự thực thi** giữa các play, `pre_tasks`, roles, `tasks`, `post_tasks`, handlers và giữa các host. Cùng một playbook nhưng thay `serial`, `strategy` hoặc `--limit` có thể tạo ra lịch thực thi khác nhau.

Sau bài học, người học có thể:

1. Viết một play xác định đúng host pattern, facts gathering và đặc quyền.
2. Giải thích cách Ansible xử lý một play từ chọn host đến callback/`PLAY RECAP`.
3. Phân biệt **thứ tự giữa task** với **mức độ chạy song song giữa các host**.
4. Dự đoán thời điểm handlers được chạy và ảnh hưởng của `serial`.
5. Kiểm tra trước phạm vi và tác động của playbook bằng các tùy chọn phù hợp.

## 2. Cấu trúc cơ bản: playbook, play, task và handler

Ví dụ một playbook ngắn:

```yaml
---
- name: Chuẩn bị các máy web
  hosts: web
  gather_facts: true
  become: true

  tasks:
    - name: Bảo đảm Nginx đã cài
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Bảo đảm dịch vụ Nginx đang chạy
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Các cấp cấu trúc cần phân biệt:

| Thành phần | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| **Playbook** | Danh sách các play dưới dạng YAML | Toàn bộ lần gọi `ansible-playbook` |
| **Play** | Chọn host và đặt ngữ cảnh thực thi cho các task | Các host khớp `hosts` trong play |
| **Task** | Một hành động được triển khai bằng module hoặc action plugin | Theo từng host đang tham gia task, trừ trường hợp điều phối đặc biệt |
| **Module** | Thực hiện hoặc kiểm tra thay đổi, ví dụ `apt`, `copy`, `service` | Trên máy hoặc môi trường phù hợp với module |
| **Handler** | Task đặc biệt thường chạy khi được thông báo qua `notify` | Đối với host phát sinh thông báo, tại các điểm xử lý handler |

`name` của play/task dùng để trình bày trong log và xác định bước vận hành. `name` không quyết định host đích, quyền hay thứ tự. Một play có thể có `pre_tasks`, `roles`, `tasks`, `post_tasks` và `handlers`; các khóa này không có nghĩa là tất cả những task được định nghĩa bên dưới chúng sẽ chạy tại đúng vị trí chúng xuất hiện trong văn bản YAML. Ansible có quy tắc thực thi riêng.

## 3. `hosts`: chọn tập máy của từng play

### 3.1. Host pattern xuất phát từ inventory

Giả sử inventory là:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[db]
db01 ansible_host=192.0.2.21

[staging:children]
web

[all:vars]
ansible_user=deployer
```

Các địa chỉ `192.0.2.x` chỉ dùng để minh họa, cần thay bằng IP/DNS thật nếu thử nghiệm. Ở đây `web01`, `web02` và `db01` là **inventory hostname**, trong khi `ansible_host` là địa chỉ kết nối. Nếu play viết `hosts: web`, Ansible chọn `web01` và `web02`. Play viết `hosts: db` sẽ chọn `db01`.

Ví dụ các cách chọn host:

```yaml
# Các ví dụ độc lập về giá trị hosts:
hosts: web
# hosts: all
# hosts: web01
# hosts: "web:&staging"
# hosts: "web:!maintenance"
```

Ký hiệu `web:&staging` là **giao** hai group; `web:!maintenance` chọn thành viên `web` và loại trừ những host thuộc `maintenance`. Các pattern phức tạp nên được viết trong dấu nháy và được kiểm tra bằng lệnh `--list-hosts`.

**Quan trọng:** `hosts` nằm ở cấp **play**, không phải biến đặt tùy ý trong mỗi task. Một task có thể chuyển nơi thực thi bằng `delegate_to`, nhưng điều đó không tự thêm host vào tập host của play. Nếu một host không có trong inventory hoặc không khớp pattern, nó không được chọn chỉ vì playbook có nhắc tới tên của nó.

### 3.2. Kết hợp `hosts` với tùy chọn `--limit`

```bash
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web01 --list-hosts
```

`--limit` thu hẹp phạm vi host của các play: tập host thực chạy phải **vừa khớp pattern của play vừa thuộc giới hạn CLI**. Nếu `site.yml` có một play cho `web` và một play cho `db` thì `--limit web01` có thể khiến play `db` không có host phù hợp. `--limit` không mở rộng play để chạy trên máy ngoài pattern được khai báo.

Ở môi trường production, kiểm tra danh sách host cụ thể trước một lần chạy quan trọng là bước phòng ngừa tác động nhầm máy. `--list-hosts` chỉ liệt kê phạm vi lựa chọn, không mở kết nối và chưa chứng minh host có thể truy cập được.

## 4. `gather_facts`: thu thập thông tin máy đích vào lúc nào?

### 4.1. Tác dụng và thứ tự

Ở hầu hết play dành cho máy chủ Linux, `gather_facts: true` yêu cầu Ansible thu thập facts trước khi bắt đầu các `pre_tasks` hoặc `tasks` thông thường. Mặc định Ansible thường bật fact gathering nếu không có thiết lập ghi đè.

```yaml
- name: Thu thập facts trước khi kiểm tra hệ điều hành
  hosts: web
  gather_facts: true

  tasks:
    - name: In tên hệ điều hành được thu thập
      ansible.builtin.debug:
        msg: "Distribution={{ ansible_facts['distribution'] }}"
```

Ansible thường gọi cơ chế fact gathering của hệ thống, ví dụ module `ansible.builtin.setup` trên Linux/Unix, để có những thuộc tính như hệ điều hành, CPU, địa chỉ mạng và trình thông dịch. Các facts thường được tham chiếu qua `ansible_facts[...]`. Tập facts sẵn có có thể khác nhau theo hệ điều hành, plugin, quyền và cấu hình fact gathering; không nên giả định mọi key đều tồn tại trên mọi managed node.

**Thứ tự với `gather_facts: true`:** chọn các host khớp play → chuẩn bị kết nối/ngữ cảnh → thu thập facts → chạy `pre_tasks` → những phần còn lại của play. Nếu fact gathering lỗi vì thiếu Python, sai kết nối hoặc nâng quyền, các task thông thường của host đó có thể không bắt đầu.

### 4.2. Khi nào dùng `gather_facts: false`?

Nếu play chỉ cần thao tác không phụ thuộc thông tin máy đích, tắt thu thập facts có thể giảm thời gian khởi động:

```yaml
- name: Kiểm tra đầu vào thuần Ansible
  hosts: web
  gather_facts: false

  tasks:
    - name: In tên host trong inventory
      ansible.builtin.debug:
        msg: "Host={{ inventory_hostname }}"
```

`inventory_hostname` đến từ inventory nên không cần `setup`. Ngược lại, biểu thức `ansible_facts['os_family']` có thể không tồn tại nếu chưa gather, chưa nạp từ fact cache và chưa được task khác cung cấp. Tắt `gather_facts` **không đồng nghĩa xóa facts cũ**: nếu môi trường đã nạp fact cache hoặc có dữ liệu từ một play trước, một số facts vẫn có thể truy cập được. Khi tính đúng đắn phụ thuộc trạng thái hiện tại, phải thu thập lại một cách có chủ đích.

Trong play đã tắt gather, có thể tự gọi:

```yaml
- name: Chỉ thu thập facts cần thiết
  ansible.builtin.setup:
    gather_subset:
      - min
```

Ví dụ này là một **task**, có thể đặt trước những task dùng facts. `gather_subset` cho phép yêu cầu tập thông tin hẹp hơn theo khả năng module và phiên bản đang dùng. Ngoài việc thay `gather_facts`, còn có các từ khóa như `gather_subset`, `gather_timeout` hoặc cấu hình facts phù hợp để tinh chỉnh khi cần.

### 4.3. Facts thuộc từng host

Trong play xử lý nhiều máy, facts được gắn với từng host. Cùng một task có thể thấy `ansible_facts['distribution']` khác nhau trên `web01` và `web02`. Dùng điều kiện theo facts giúp chỉ gọi module phù hợp với nền tảng:

```yaml
- name: Cài Nginx trên máy thuộc họ Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'
```

Điều kiện trên giả định facts đã được thu thập hoặc có nguồn dữ liệu đáng tin cậy. Đối với nhóm máy hỗn hợp, cần xử lý rõ trường hợp nền tảng khác, tránh để task bị skip làm người vận hành tưởng rằng cấu hình đã hoàn thành.

## 5. `become`: quyền đăng nhập và quyền thực thi

### 5.1. Hai danh tính cần phân biệt

**Connection user** (ví dụ `ansible_user: deployer`) là tài khoản dùng để **đăng nhập**. **Become user** (ví dụ `root`) là tài khoản Ansible muốn **chạy task dưới quyền của tài khoản đó** sau khi kết nối.

```yaml
- name: Quản lý gói hệ thống
  hosts: web
  become: true
  become_method: sudo
  become_user: root

  tasks:
    - name: Bảo đảm gói Nginx đã được cài
      ansible.builtin.apt:
        name: nginx
        state: present
```

Ở đây, Ansible kết nối bằng user khai báo trong inventory hoặc nguồn cấu hình tương ứng, sau đó yêu cầu `sudo` để chạy task cần quyền quản trị. `become: true` không tự cấp quyền sudo: tài khoản phải được phép nâng quyền trên máy đích và phải có thông tin xác thực nếu hệ thống yêu cầu.

Những nơi thường đặt thiết lập này:

| Vị trí | Ví dụ | Khi nào nên dùng |
| --- | --- | --- |
| Trong play | `become: true` | Phần lớn task của play cần quyền quản trị. |
| Trong task | `become: false` hoặc `become: true` | Task cụ thể có yêu cầu khác với mặc định của play. |
| Trong inventory | `ansible_become: true`, `ansible_become_user: root` | Chính sách nâng quyền khác nhau theo host hoặc group. |
| Trên CLI | `--become` / `-b` và `--ask-become-pass` / `-K` | Chọn hoặc cung cấp quyền nâng cấp cho một lần chạy được cho phép. |

Biến `ansible_become` hoặc `ansible_become_user` có thể có độ ưu tiên cao hơn từ khóa playbook; khi thấy hành vi bất ngờ cần xem **variable precedence** và nguồn cấu hình đang áp dụng. Dùng lệnh CLI để hỏi mật khẩu khi cần, không truyền mật khẩu thô bằng `-e` hay hardcode vào repository. Có thể dùng Ansible Vault hoặc secret manager cho credential cần tự động hóa.

### 5.2. Ghi đè ở cấp task

```yaml
- name: Các tác vụ với quyền khác nhau
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Đọc thông tin với user đăng nhập
      ansible.builtin.command: id -un
      become: false
      changed_when: false

    - name: Đọc user thực thi sau khi sudo
      ansible.builtin.command: id -un
      changed_when: false
```

Trong điều kiện quyền đã được cấp và không có biến cấu hình ưu tiên cao hơn, task đầu chạy bằng user kết nối, task thứ hai chạy với quyền trở thành `root`. `changed_when: false` giúp các lệnh chỉ đọc không báo thay đổi một cách giả tạo; riêng `command` không tự có cơ chế nhận biết mọi lệnh idempotent.

### 5.3. Những trường hợp cần cẩn trọng

- Trên Linux, một số thao tác như sửa `/etc`, cài gói hoặc khởi động dịch vụ cần root; một số thao tác khác không cần nâng quyền.
- `gather_facts` cũng có thể chịu ảnh hưởng của ngữ cảnh trở thành user: không nên bật `become` trên mọi host nếu tài khoản không có sudo cần thiết.
- `become` không thay đổi **máy đích**. Muốn chuyển task sang máy khác, phải xem `delegate_to` hoặc connection plugin.
- Những hệ thống như Windows và thiết bị mạng có mô hình tài khoản/đặc quyền riêng; lựa chọn `become_method` phải phù hợp với platform và connection plugin. `sudo` chỉ là ví dụ thông dụng trên Linux/Unix.

## 6. Thứ tự thực thi: play → facts → pre_tasks → roles → tasks → post_tasks

### 6.1. Bức tranh theo từng play

```mermaid
flowchart TD
    A["ansible-playbook nạp playbook và inventory"]
    B["Play 1: chọn hosts, áp dụng --limit"]
    C["gather_facts nếu bật"]
    D["pre_tasks"]
    E["roles khai báo ở cấp play"]
    F["tasks"]
    G["post_tasks"]
    H["Hoàn tất play 1, chuyển sang play 2"]
    I["Play 2: chọn hosts và thiết lập ngữ cảnh riêng"]
    J["PLAY RECAP khi hoàn thành các play"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Sơ đồ biểu diễn **thứ tự các phần chính**, chưa hiện các lần xử lý handler. Trong cách chạy bình thường, Ansible xử lý các play **theo thứ tự chúng xuất hiện trong playbook**: play tiếp theo chỉ bắt đầu sau khi play trước đi qua các giai đoạn của nó. Nếu play trước thất bại trên một host, Ansible có thể loại host đó khỏi các task tiếp theo; hành vi tiếp tục trên host khác còn phụ thuộc lỗi, chiến lược và các thiết lập như `any_errors_fatal`, `max_fail_percentage`.

Trong một play thông thường:

1. **Chọn host:** giải quyết `hosts` và `--limit`, chia batch nếu có `serial`.
2. **Gather facts:** bước đầu play nếu `gather_facts: true`.
3. **`pre_tasks`:** những task kiểm tra hoặc chuẩn bị trước vai trò chính.
4. **`roles` ở cấp play:** thực thi các role được khai báo tĩnh theo thứ tự trong danh sách, tuân theo điều kiện và chiến lược của Ansible.
5. **`tasks`:** các task thường theo thứ tự đã khai báo; `import_tasks`, `include_tasks`, `import_role`, `include_role` có quy tắc mở rộng và chạy theo vị trí tương ứng.
6. **`post_tasks`:** task kiểm chứng hoặc hoàn tất sau phần công việc chính.
7. **Chuyển sang batch/play kế tiếp:** khi những phần đến hạn, bao gồm handlers liên quan, đã được xử lý.

**Lưu ý về handlers:** Chúng không chỉ chạy đúng một lần ở cuối toàn bộ playbook. Ansible có các điểm xử lý handlers sau `pre_tasks`, sau `roles`/`tasks` và sau `post_tasks`; `ansible.builtin.meta: flush_handlers` cũng có thể yêu cầu xử lý sớm. Mỗi handler được thông báo bằng `notify` sau task báo `changed` và thông thường chỉ chạy một lần trong mỗi chu kỳ xử lý handler của host, ngay cả khi nhiều task cùng thông báo.

### 6.2. Task order khác với host order

Chiến lược mặc định `linear` thường điều phối **cùng một task** trên các host trong batch hiện tại, rồi mới chuyển sang task kế tiếp. Điều đó **không có nghĩa** task chạy tuần tự trên mọi host; các host có thể được xử lý song song trong giới hạn `forks`.

Giả sử play có hai task A và B, chạy trên `web01` và `web02`:

```text
Chiến lược linear, không serial:
  Task A: web01 và web02 (có thể chạy đồng thời)
  Task B: web01 và web02 (sau khi A hoàn tất theo lịch điều phối)

serial: 1:
  Batch 1: web01 -> A -> B -> handlers đến hạn
  Batch 2: web02 -> A -> B -> handlers đến hạn
```

Ví dụ này dùng thứ tự host để dễ hình dung; khi vận hành không nên dựa vào một thứ tự host bất biến nếu chưa thiết kế rõ. `serial` điều khiển số host mỗi batch, có thể là số nguyên hoặc tỷ lệ; `forks` điều khiển số worker đồng thời; `strategy` thay đổi cách phân phối task (chẳng hạn `free` cho phép các host tiến qua task với tốc độ riêng). Khóa `order` có thể điều chỉnh thứ tự host được đưa vào play nhưng không có nghĩa mặc định mọi host luôn chạy đúng theo một thứ tự serial.

**`run_once` cần chú ý với `serial`:** trong nhiều trường hợp task có `run_once: true` sẽ được thực thi một lần **trên mỗi batch**, chứ không nhất thiết một lần duy nhất cho toàn bộ playbook. Nếu cần hành động chỉ diễn ra một lần tổng thể, phải dùng điều kiện/điều phối rõ ràng.

## 7. Ví dụ hoàn chỉnh: cấu hình web theo từng máy rồi kiểm tra

Ví dụ dưới đây minh họa một playbook gồm **hai play**. Play đầu cài và cấu hình Nginx trên nhóm web với `gather_facts: true`, `become: true` và `serial: 1`; play thứ hai kiểm tra endpoint sau khi play đầu đã xử lý handlers.

Giả sử host là Debian/Ubuntu, account `deployer` có quyền SSH và sudo phù hợp, Python cho module cần thiết đã có, và control node đã cài Ansible. Các địa chỉ `192.0.2.x` là địa chỉ tài liệu, không dùng để kết nối thật.

### 7.1. Inventory

**`inventory.ini`**

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[all:vars]
ansible_user=deployer
```

### 7.2. Playbook gồm hai play

**`site.yml`**

```yaml
---
- name: Play 1 - Cấu hình Nginx theo từng web server
  hosts: web
  gather_facts: true
  become: true
  become_method: sudo
  serial: 1

  pre_tasks:
    - name: Xác nhận máy thuộc họ Debian trước khi cài
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "Ví dụ này dành cho Debian hoặc Ubuntu."

  tasks:
    - name: Bảo đảm Nginx có trên máy đích
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Ghi cấu hình health endpoint vào Nginx
      ansible.builtin.copy:
        dest: /etc/nginx/conf.d/ansible-health.conf
        content: |
          server {
              listen 8080;
              server_name _;
              location /health {
                  default_type text/plain;
                  return 200 "ready";
              }
          }
        owner: root
        group: root
        mode: "0644"
      notify: Reload Nginx

    - name: Bảo đảm Nginx chạy và được bật lúc khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Kiểm tra cú pháp cấu hình Nginx trước khi reload
      ansible.builtin.command: nginx -t
      changed_when: false

  post_tasks:
    - name: Thông báo đã hoàn tất phần cấu hình của host
      ansible.builtin.debug:
        msg: "Đã xử lý task và handler đến hạn trên {{ inventory_hostname }}"

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded

- name: Play 2 - Kiểm tra endpoint sau khi cấu hình
  hosts: web
  gather_facts: false
  become: false

  tasks:
    - name: Gọi health endpoint trên từng web server
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        status_code: 200
```

Play thứ nhất sử dụng `ansible.builtin.apt`, vì vậy chỉ phù hợp với máy sử dụng quản lý gói APT. Nếu cần triển khai trên Red Hat, Windows hoặc hệ điều hành khác, phải thay module và điều kiện tương ứng. Play thứ hai dùng `ansible.builtin.uri` chạy trên từng máy đích và gọi dịch vụ tại `127.0.0.1` của **chính máy đó**; vì vậy không yêu cầu mở cổng 8080 từ control node. Mặc định module `uri` cần Python phù hợp trên managed node.

### 7.3. Theo dõi trình tự thực thi

| Thời điểm | `web01` trong batch 1 | `web02` trong batch 2 |
| --- | --- | --- |
| Chọn host cho Play 1 | Thuộc `hosts: web` | Thuộc `hosts: web` nhưng chưa bắt đầu batch 2 |
| `gather_facts` | Thu thập facts từ máy | Chờ đến batch 2 |
| `pre_tasks` | Xác nhận hệ điều hành | Chờ |
| `tasks` | Cài Nginx, ghi config, khởi động dịch vụ và kiểm tra `nginx -t` | Chờ |
| Handler sau `tasks` | Nếu task `copy` báo `changed`, reload Nginx | Chờ |
| `post_tasks` | Thông báo hoàn tất phần cấu hình của host | Chờ |
| Batch 2 | Hoàn tất batch 1 | Thực hiện các bước tương tự |
| Play 2 | Sau khi Play 1 hoàn tất trên cả hai host, kiểm tra HTTP | Được kiểm tra trong cùng play tiếp theo |

Thứ tự host trong bảng là **minh họa**. Trong thực tế, playbook xử lý từng host theo lịch đã được Ansible xác định; với `serial: 1`, tại một thời điểm chỉ một host nằm trong batch của Play 1. Vì Play 2 không khai báo `serial`, hai host có thể được kiểm tra đồng thời.

Ở lần chạy đầu khi Nginx chưa có, task `apt` và `copy` có thể báo `changed`. Task `service` bảo đảm Nginx được khởi động; `copy` gửi thông báo tới handler `Reload Nginx` nếu nội dung tệp hoặc metadata cần quản lý thay đổi. Task `nginx -t` nằm **cuối phần `tasks`, trước checkpoint xử lý handler**, giúp phát hiện sai cú pháp trước khi reload trong luồng bình thường. Sau checkpoint đó, `post_tasks` mới hiển thị thông báo. Tuy nhiên, một task lỗi có thể để lại thay đổi đã áp dụng trên ổ đĩa; Ansible không tự rollback toàn bộ cấu hình.

Ở lần chạy sau, nếu các trạng thái đã khớp, các task quản lý gói, copy và service thường trả `ok`; khi `copy` không đổi thì handler không nhận thông báo reload mới. Đây là hành vi idempotent thường mong muốn, nhưng phụ thuộc module và điều kiện thực tế. Kết quả `PLAY RECAP` giúp quan sát số task `ok`, `changed`, `failed`, `unreachable` theo từng host.

### 7.4. Thử nghiệm phạm vi trước khi tác động

```bash
# Danh sách host của từng play
ansible-playbook -i inventory.ini site.yml --list-hosts

# Các task mà Ansible có thể liệt kê tĩnh
ansible-playbook -i inventory.ini site.yml --list-tasks

# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.ini site.yml --syntax-check

# Mô phỏng thay đổi trên duy nhất một host, xem diff nếu module hỗ trợ
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff

# Chạy thật sau khi có môi trường thực nghiệm phù hợp
ansible-playbook -i inventory.ini site.yml --limit web01
```

`--syntax-check` không chứng minh máy đích có đủ quyền, Python hoặc gói cần thiết. `--check` chỉ mô phỏng ở những module có khả năng hỗ trợ; nếu task A giả lập cài gói mà task B cần tệp thực sự do gói đó tạo, check mode có thể không phản ánh lần chạy thật. `--diff` có thể hiện nội dung cấu hình, do đó cần tránh hiển thị dữ liệu bí mật trong log hoặc đánh dấu `diff: false` / `no_log: true` cho task nhạy cảm.

## 8. Những lựa chọn thực thi dễ bị hiểu sai

### 8.1. Task `when`, `tags` và `notify`

- `when` là điều kiện của từng task (hoặc ngữ cảnh áp dụng) và được xét theo biến của host, giúp bỏ qua task không phù hợp. Không bảo đảm nội dung mà task phụ thuộc đã có nếu trước đó không chạy.
- `tags` cho phép chọn phần công việc khi dùng `--tags` hoặc `--skip-tags`. Lọc task bằng tag có thể làm mất bước chuẩn bị bắt buộc; nên review luồng điều kiện và dependency khi chạy một phần playbook.
- `notify` chỉ đánh dấu handler khi task **báo thay đổi**; đặt handler trong danh sách `handlers` không làm handler tự chạy. Có thể dùng `ansible.builtin.meta: flush_handlers` nếu cần tác động ngay trước các task sau đó, nhưng phải cân nhắc ảnh hưởng của việc reload/restart sớm.

### 8.2. `roles` và các kiểu include/import

Nếu một play khai báo:

```yaml
- name: Máy web có role trước các task trực tiếp
  hosts: web
  gather_facts: true
  roles:
    - role: company.nginx
  tasks:
    - name: Kiểm tra role đã hoàn tất
      ansible.builtin.debug:
        msg: "Đã qua giai đoạn roles của play"
```

Các role ở khóa `roles` được xử lý trước danh sách `tasks` thông thường. Ngược lại, `ansible.builtin.include_role` trong `tasks` được đánh giá ở đúng vị trí task include xuất hiện, theo quy tắc include động; `import_role` mở rộng tĩnh và có đặc điểm khác về thời điểm phân tích/áp dụng tag. Trong thực tế cần hiểu loại import/include để dự đoán thứ tự và phạm vi tags/variables.

### 8.3. Thay đổi host hoặc nơi chạy task

`hosts: web` chọn đối tượng play. Với `delegate_to: localhost` trong một task, Ansible có thể thực thi task đó trên control node trong khi ngữ cảnh task vẫn liên quan host thuộc play. `run_once` chỉ định task không chạy lặp trên mọi host của batch. Hai cơ chế này thường dùng cho load balancer hoặc thao tác API tập trung, nhưng cần thiết kế kỹ để tránh cập nhật quá sớm hoặc lặp khi dùng `serial`.

Khi có máy mới được tạo giữa play, Ansible không tự đưa máy đó vào tập host đang chạy. Có thể dùng `ansible.builtin.meta: refresh_inventory` để tải lại inventory, nhưng một **play tiếp theo** mới có thể chọn lại tập host theo pattern từ nguồn đã làm mới; refresh inventory không tự mở rộng tập host đã cố định của play hiện tại.

## 9. Chẩn đoán theo giai đoạn thất bại

| Dấu hiệu | Giai đoạn cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| `skipping: no hosts matched` | `hosts`, group và `--limit` | `ansible-inventory --graph`, `--list-hosts`, tên inventory đã chọn |
| Host không kết nối được (`UNREACHABLE`) | Connection plugin, DNS/IP, port, account, key | `ansible_host`, `ansible_user`, SSH/WinRM, firewall và tuyến mạng |
| Lỗi ngay lúc `Gathering Facts` | Python/interpreter, quyền hoặc fact gathering | `ansible_python_interpreter`, `become`, platform, kết nối |
| `ansible_facts['os_family']` chưa xác định | `gather_facts: false`, facts chưa được thu thập | Bật gather phù hợp hoặc gọi `setup` trước |
| `Missing sudo password` / `permission denied` | Nâng quyền | `become`, `become_method`, `ansible_become_user`, quyền sudo thực tế |
| Task trên một host chạy trước host khác | `serial`, `forks`, `strategy` | Kiểm tra cấu hình song song và thứ tự batch |
| Handler không chạy | Task không báo `changed`, handler không được notify hoặc host lỗi | Kiểm tra task result, tên `notify`, trạng thái host và điểm flush |
| `post_tasks` lỗi dù task cấu hình đã chạy | Cấu hình tạo ra chưa hợp lệ hoặc điều kiện kiểm tra sai | Output `nginx -t`/log ứng dụng; sửa lỗi và chạy lại có kiểm soát |
| Play 2 không chạy trên một host | Host thất bại/không thể truy cập trước đó hoặc khác pattern | Xem recap, host pattern và chiến lược xử lý lỗi |

Lệnh có thêm `-v` hoặc `-vv` có thể cho biết nhiều thông tin khi gỡ lỗi, nhưng output có thể chứa địa chỉ nội bộ hoặc dữ liệu nhạy cảm. Không tùy tiện bật logging chi tiết cho task chứa bí mật; sử dụng `no_log` ở nơi phù hợp và chỉ chia sẻ log đã được kiểm tra.

## 10. Bài tập tự kiểm tra

**Câu 1 — Chọn host.** Inventory có group `web = {web01, web02}` và `db = {db01}`. Play A dùng `hosts: web`, Play B dùng `hosts: db`. Nếu chạy với `--limit web01`, host nào nhận task ở hai play?

**Câu 2 — Facts.** Một play có `gather_facts: false`, task đầu tiên đọc `ansible_facts['distribution']`. Điều gì có thể xảy ra? Viết cách bảo đảm task đó có dữ liệu phù hợp.

**Câu 3 — Quyền.** `ansible_user` là `deployer`, play khai báo `become: true`, task riêng có `become: false`. Hai task này chạy dưới quyền nào nếu không có biến ưu tiên cao hơn? Khi nào sẽ gặp lỗi sudo?

**Câu 4 — Thứ tự.** Play có `pre_tasks` P, role R, `tasks` A và B, `post_tasks` Q. A báo `changed` và `notify` handler H. H sẽ được xét chạy ở giai đoạn nào nếu không có `flush_handlers` chủ động?

**Câu 5 — Song song.** Với 4 host, `serial: 2` và chiến lược mặc định `linear`, task A và B được điều phối thế nào? Vì sao không thể khẳng định một host nhất định luôn chạy trước host khác trong cùng batch?

**Câu 6 — Vận hành an toàn.** Viết ba lệnh để (a) xem host mục tiêu, (b) kiểm tra cú pháp và (c) mô phỏng kèm diff cho duy nhất `web01`.

**Gợi ý đáp án:** (1) Play A chỉ chạy `web01`; Play B không có host phù hợp. (2) Có thể lỗi vì facts chưa được gather; bật `gather_facts: true` hoặc gọi `setup` trước khi đọc, không dựa ngầm vào cache. (3) Task được kế thừa become chạy dưới `root` theo cấu hình, task có `become: false` chạy bằng `deployer`; sudo lỗi khi account không có quyền hoặc thiếu credential cần thiết. (4) H được thông báo khi A đổi trạng thái và thông thường được xử lý tại checkpoint sau phần `roles`/`tasks`, trước `post_tasks`; sau `post_tasks` còn có checkpoint riêng nếu xuất hiện notify mới. (5) Hai batch, mỗi batch hai host; theo `linear` task A được điều phối trên các host của batch trước task B, với khả năng song song. (6) `ansible-playbook -i inventory.ini site.yml --list-hosts`; `ansible-playbook -i inventory.ini site.yml --syntax-check`; `ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff`.

## Tài liệu tham khảo

- [Ansible — Playbooks introduction](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html)
- [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
