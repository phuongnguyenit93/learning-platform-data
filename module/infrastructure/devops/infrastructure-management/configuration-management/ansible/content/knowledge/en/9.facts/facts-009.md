# Xử lý thiếu facts, facts cũ và sự khác biệt khi tắt `gather_facts`

## 1. Facts là gì và vì sao phải quan tâm đến tính mới của chúng?

Trong Ansible, **facts** là dữ liệu mô tả một máy hoặc môi trường được phát hiện trong quá trình thực thi: hệ điều hành, phiên bản bản phân phối, kiến trúc CPU, địa chỉ mạng, bộ nhớ và nhiều thuộc tính khác. Playbook có thể dựa vào các thông tin này để chọn module, dựng template Jinja2 hoặc quyết định có chạy một task hay không.

Ví dụ, cùng một role triển khai dịch vụ giám sát có thể chọn cách cài gói khác nhau tùy họ hệ điều hành:

~~~yaml
- name: Cài package trên họ Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'
~~~

Điều kiện trên chỉ đáng tin khi fact `os_family` **đã được thu thập** và đủ mới cho quyết định hiện tại. Nếu thiếu fact, Ansible có thể báo lỗi undefined. Nếu dữ liệu từ cache cũ hoặc từ một lượt thu thập trước khi máy được nâng cấp, playbook có thể chọn nhánh không còn phù hợp.

Do đó, có ba trạng thái cần phân biệt:

1. **Facts chưa có:** Ansible không có dữ liệu cần đọc trong ngữ cảnh host hiện tại.
2. **Facts đã có nhưng cũ:** dữ liệu tồn tại, nhưng không còn phản ánh trạng thái thực tế của máy.
3. **Facts đã có và phù hợp:** dữ liệu đã được thu thập hoặc xác minh ở thời điểm đủ gần, bằng nguồn phù hợp với yêu cầu.

Bài này tập trung vào cách phân biệt ba trạng thái đó, sử dụng `gather_facts`, `ansible.builtin.setup`, các module thu thập dữ liệu chuyên biệt và kiểm tra đầu vào để vận hành nhiều máy nhất quán.

## 2. Facts được tạo ra ở thời điểm nào?

Thông thường, Ansible thu thập facts ở **đầu mỗi play** khi `gather_facts` được bật. Trên máy POSIX thông dụng, cơ chế mặc định thường dùng module `ansible.builtin.setup`. Sau đó, các facts được gắn với host và có thể truy cập trong biểu thức Jinja2.

~~~yaml
---
- name: Đọc thông tin hệ điều hành
  hosts: web
  gather_facts: true
  tasks:
    - name: Hiển thị hệ điều hành
      ansible.builtin.debug:
        msg:
          - "Họ OS: {{ ansible_facts['os_family'] }}"
          - "Bản phân phối: {{ ansible_facts['distribution'] }}"
          - "Phiên bản: {{ ansible_facts['distribution_version'] }}"
~~~

Với máy Ubuntu, `os_family` thường là `Debian` và `distribution` là `Ubuntu`; trên các bản phân phối khác, giá trị khác nhau. Đoạn code giả định máy đích đã kết nối được và hỗ trợ thu thập facts tương ứng.

Trình tự điển hình:

~~~mermaid
flowchart TD
    A["Đọc inventory và chọn host cho play"] --> B{"gather_facts được bật?"}
    B -->|"Có"| C["Thu thập hoặc lấy facts theo chính sách gathering/cache"]
    B -->|"Không"| D["Bỏ qua bước thu thập facts tự động"]
    C --> E["Chạy pre_tasks, roles, tasks"]
    D --> E
    E --> F["Đánh giá when, template Jinja2, module"]
    F --> G["Hậu kiểm dữ liệu và trạng thái thực tế"]
~~~

**Cần phân biệt nguồn dữ liệu**. Những thông tin như `inventory_hostname`, `ansible_host`, `ansible_user` và biến trong `group_vars` hoặc `host_vars` đến từ inventory/cấu hình. Chúng không nhất thiết là dữ liệu thu thập từ máy. Tắt `gather_facts` không làm mất toàn bộ biến inventory.

### Cách truy cập facts được khuyến nghị

Nhiều fact có thể được truy cập theo hai kiểu:

~~~jinja2
{{ ansible_facts['distribution'] }}
{{ ansible_distribution }}
~~~

Kiểu thứ nhất truy cập trực tiếp mapping `ansible_facts`. Kiểu thứ hai dựa vào cơ chế **đưa facts thành biến cấp cao** (fact injection), có thể bị tắt bằng cấu hình `INJECT_FACTS_AS_VARS`. Để code rõ nguồn và giảm phụ thuộc cấu hình injection, nên ưu tiên `ansible_facts['distribution']` khi truy cập thông tin máy.

Tên fact trong kết quả của module `setup` có thể mang tiền tố `ansible_`, chẳng hạn `ansible_distribution`. Khi dùng mapping `ansible_facts` trong playbook, các thuộc tính thu thập thông thường được truy cập bằng khóa rút gọn như `distribution`. Vì vậy cần phân biệt **tên trong output thu thập** với **đường dẫn trong biến của playbook**.

## 3. Sự khác biệt thực tế của `gather_facts: true` và `false`

Hai playbook sau có thể dùng cùng inventory, cùng host nhưng có đầu vào khác nhau.

**Play A — tự thu thập facts:**

~~~yaml
---
- name: Play có thu thập facts tự động
  hosts: web
  gather_facts: true
  tasks:
    - name: Hiển thị OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
~~~

**Play B — không tự thu thập facts:**

~~~yaml
---
- name: Play bỏ qua bước thu thập tự động
  hosts: web
  gather_facts: false
  tasks:
    - name: Hiển thị tên inventory
      ansible.builtin.debug:
        msg: "Host được chọn: {{ inventory_hostname }}"
~~~

Play B hoạt động mà không cần OS facts vì `inventory_hostname` là biến đặc biệt có sẵn theo ngữ cảnh host. Trong trường hợp không có facts từ nguồn khác, việc truy cập `ansible_facts['os_family']` trong Play B có thể lỗi.

| Câu hỏi | `gather_facts: true` | `gather_facts: false` |
|---|---|---|
| Có bước thu thập tự động ở đầu play? | Có, theo cấu hình gathering và cache | Không |
| Có dùng được `inventory_hostname`, biến inventory, `group_vars`? | Có | Có |
| Có chắc `os_family` hoặc địa chỉ IP hệ thống đã có? | Thường có nếu thu thập thành công và subset phù hợp; **không bảo đảm mọi fact** | Không; chỉ có nếu đã nạp/thu thập từ nguồn khác |
| Có thể tự gọi `ansible.builtin.setup` trong tasks? | Có | Có |
| Có thể dùng `set_fact` hoặc `register`? | Có | Có |
| Có giúp giảm thời gian khởi đầu play? | Có chi phí gather tùy số host và cách cấu hình | Có thể nhanh hơn nếu các task không cần facts |
| Có bảo đảm dữ liệu luôn mới? | Không tuyệt đối: cần xem chính sách cache, thời điểm và khả năng thu thập | Không |

**Tắt `gather_facts` không có nghĩa `ansible_facts` chắc chắn rỗng.** Facts có thể đã được thu thập ở một play trước trong cùng lượt chạy, đọc từ cache được cấu hình, được tạo bởi task `set_fact` hoặc bởi module thu thập dữ liệu chuyên biệt. Chính vì vậy, playbook không nên suy ra “facts mới” chỉ từ việc `ansible_facts` tồn tại.

Tương tự, bật `gather_facts` không hứa rằng **mọi** thuộc tính mong muốn đều được thu thập. Subset, hệ điều hành, khả năng truy cập, runtime phụ thuộc và cấu hình gathering ảnh hưởng đến những khóa thực sự xuất hiện.

## 4. Phân biệt ba loại lỗi khi “thiếu facts”

Khi gặp thông báo undefined, cần xác định **vì sao** fact vắng mặt:

| Hiện tượng | Nguyên nhân có thể | Bước xác minh |
|---|---|---|
| `ansible_facts['distribution']` undefined | Play tắt gather, facts chưa được thu thập hoặc cache không có dữ liệu | Xem `gather_facts` và thử gọi `setup` |
| Chỉ một số facts không tồn tại | `gather_subset` giới hạn dữ liệu, fact phụ thuộc OS/network hoặc không thể phát hiện | Quan sát output `setup` và điều kiện của host |
| `setup` thất bại | Sai SSH/WinRM/connection, host key, tài khoản, Python/interpreter hoặc quyền | Chẩn đoán kết nối và thông báo lỗi của module |
| Có key nhưng giá trị là `null` hoặc rỗng | Fact được trả về nhưng máy không có dữ liệu phù hợp | Kiểm tra cả giá trị và điều kiện nghiệp vụ |
| Đọc fact của host khác không thành công | Host đó chưa gather, chưa có cache, hoặc key truy cập sai | Kiểm tra `hostvars` và quy trình gather trên host nguồn |
| Dữ liệu tồn tại nhưng sai trạng thái mới | Cache/thu thập trước khi hệ thống thay đổi | Thu thập lại và đối chiếu với nguồn thực tế |

Không nên xử lý mọi tình huống bằng `| default('unknown')`. Nếu giá trị chỉ dùng để **hiển thị chẩn đoán**, fallback là hợp lý. Nhưng nếu dùng để **chọn trình quản lý gói, phân quyền, IP bind hoặc điều kiện bảo mật**, trả về “unknown” rồi cho task chạy tiếp có thể che một lỗi nghiêm trọng.

### 4.1. Dùng fallback có mục đích trong thông báo

~~~yaml
- name: Hiển thị OS khi dữ liệu tùy chọn
  ansible.builtin.debug:
    msg: >-
      OS family:
      {{ (ansible_facts | default({})).get('os_family', 'chua_thu_thap') }}
~~~

Biểu thức lấy giá trị dự phòng khi khóa thiếu trong mapping `ansible_facts`. Nó chỉ phù hợp cho báo cáo có thể chấp nhận “chưa thu thập”, không nên dùng để quyết định cài gói Debian/RedHat.

Nếu fact có giá trị `null` thì `get('os_family', 'chua_thu_thap')` sẽ trả về `null` vì khóa đã tồn tại. Điều đó khác tình huống khóa không có; kiểm tra kiểu và giá trị khi cần.

### 4.2. Với dữ liệu bắt buộc: dừng sớm bằng `assert`

~~~yaml
- name: Yêu cầu OS facts trước khi triển khai
  ansible.builtin.assert:
    that:
      - "'os_family' in (ansible_facts | default({}))"
      - "ansible_facts['os_family'] is string"
      - "ansible_facts['os_family'] | length > 0"
    fail_msg: "Thiếu os_family hợp lệ; kiểm tra việc thu thập facts trước khi tiếp tục"
~~~

Đoạn này dùng cho host đã được hỗ trợ thu thập OS facts. Nếu task `assert` không đạt, Ansible dừng phần việc tiếp theo trên host theo cơ chế xử lý lỗi thông thường. Với một quy trình cần tính chắc chắn cao, nên tách kiểm tra **key tồn tại** ra khỏi kiểm tra **kiểu/giá trị** thành hai task để thông báo nguyên nhân rõ hơn và tránh truy cập khóa trước khi biết nó tồn tại:

~~~yaml
- name: Xác nhận đã có fact os_family
  ansible.builtin.assert:
    that:
      - "'os_family' in (ansible_facts | default({}))"
    fail_msg: "Không có fact os_family"

- name: Xác nhận giá trị OS hợp lệ
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Host không thuộc nhóm hệ điều hành được hỗ trợ"
~~~

Trong quy trình thật, cần mô tả rõ các hệ điều hành hỗ trợ. Điều kiện ở trên chỉ minh họa việc **fail-fast** khi OS chưa được nhận diện hoặc ngoài danh sách; không khẳng định mọi bản phân phối thuộc hai họ này đều dùng cùng tác vụ cấu hình.

### 4.3. Vì sao “skip nếu không có fact” có thể nguy hiểm?

~~~yaml
- name: Cài gói chỉ trên Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: (ansible_facts | default({})).get('os_family') == 'Debian'
~~~

Điều kiện có thể đánh giá false khi không có fact, khiến task bị **skipped** và playbook tiếp tục như thể không cần cài đặt. Nếu hệ thống bắt buộc phải nhận diện OS để chọn đúng module, cách an toàn hơn là **thu thập và xác minh** fact trước, rồi mới dùng `when`.

## 5. Chủ động thu thập lại bằng `ansible.builtin.setup`

Khi tắt `gather_facts` vì muốn điều khiển chính xác thời điểm thu thập, có thể gọi `setup` một cách tường minh.

~~~yaml
---
- name: Thu thập OS facts khi thật sự cần
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập các facts cơ bản ngay trước khi cấu hình
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Kiểm tra fact cần thiết
      ansible.builtin.assert:
        that:
          - "'os_family' in (ansible_facts | default({}))"
        fail_msg: "Không thu thập được os_family"

    - name: Chọn nhánh phù hợp
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
~~~

`gather_subset: [min]` chỉ thu thập tập facts cơ bản theo khả năng module; phù hợp khi chỉ cần thông tin phổ biến như hệ điều hành. Với địa chỉ mạng, ổ đĩa hoặc thông tin phần cứng chuyên sâu, cần chọn subset phù hợp hoặc thu thập rộng hơn. Đừng giả định fact `default_ipv4` tồn tại trên mọi máy: host thiếu route mặc định hoặc hệ thống mạng đặc biệt có thể không có giá trị đó.

Thử ad hoc trên một host:

~~~bash
ansible -i inventory.ini web01.example.internal \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'
~~~

Ở đầu ra `setup`, filter `ansible_distribution*` dùng để lọc những tên fact phù hợp khi hiển thị/trả kết quả; đây không phải bảo đảm giảm toàn bộ chi phí thu thập. Nếu mục tiêu là rút ngắn thời gian gather, xem thêm `gather_subset` và các tùy chọn phù hợp phiên bản Ansible.

### Thu thập vào đầu play hay đúng trước task quan trọng?

Nếu role cần facts ngay từ đầu, `gather_facts: true` đơn giản và dễ đọc. Nếu chỉ một nhánh công việc cần facts, hoặc host mới cần bootstrap Python trước khi chạy `setup`, việc gọi `setup` ở một bước được kiểm soát có thể phù hợp hơn.

Ví dụ host Linux tối giản chưa có Python: nhiều module Ansible, bao gồm `setup`, có thể không chạy được. Khi đó cần xác minh kết nối, chọn phương án bootstrap được phép (chẳng hạn `ansible.builtin.raw` để cài Python qua trình quản lý gói phù hợp), rồi thu thập facts sau. Không nên suy diễn rằng tắt `gather_facts` tự giải quyết được vấn đề Python cho các task phía sau.

## 6. Facts cũ xuất hiện như thế nào?

Facts thường phản ánh **thời điểm chúng được thu thập**, không phải trạng thái liên tục của hệ thống.

Ví dụ trình tự:

1. Ansible thu thập fact địa chỉ IP vào đầu play.
2. Một task thay đổi cấu hình mạng hoặc tác động đến interface.
3. Task tiếp theo vẫn đọc giá trị IP đã thu thập từ bước 1.
4. Playbook dùng IP cũ để dựng cấu hình khác, dẫn đến kết quả sai.

Trường hợp tương tự xảy ra sau nâng cấp bản phân phối, thay đổi mount, bật/tắt service hoặc thay phần cứng. **Việc biến đã được định nghĩa không nói lên độ mới của dữ liệu**.

Các nguồn làm facts có khả năng cũ:

- **Trong cùng play:** hệ thống đổi sau khi gather ban đầu; facts không tự cập nhật mọi lần có biến động.
- **Giữa các play:** play sau tắt gather và dùng lại facts do play trước thu thập.
- **Fact cache giữa các lần chạy:** cache lưu dữ liệu thu thập ở lượt trước và Ansible có thể dùng lại tùy cấu hình.
- **Dữ liệu được ghi bằng `set_fact`:** giá trị tự đặt có thể được lưu trong ngữ cảnh hoặc cache, nhưng không tự tính lại khi điều kiện nguồn thay đổi.
- **Dữ liệu của host khác:** `hostvars` có thể cho thấy một snapshot cũ của host mà play hiện tại chưa làm mới.

### Dấu hiệu thường gặp

| Dấu hiệu | Điều cần nghĩ đến | Cách xác minh |
|---|---|---|
| Template ghi IP cũ | Facts mạng được thu thập trước khi đổi route/IP | Thu thập lại phần facts mạng rồi đối chiếu kết nối hiện tại |
| Nhánh theo phiên bản OS không phù hợp sau nâng cấp | Facts OS từ cache hoặc play trước | Chạy lại `setup` và kiểm tra trực tiếp phiên bản OS |
| `gather_facts: false` vẫn đọc được `ansible_facts['os_family']` | Facts đã được nạp từ play trước hoặc cache | Xem lịch sử gather và cấu hình fact cache |
| Sau `set_fact`, biến vẫn giữ giá trị cũ | Giá trị là bản chụp hoặc tính một lần | Tính lại dữ liệu tại điểm cần dùng |
| `--check` báo ít thay đổi nhưng thực tế khác | Kết quả dự kiến dựa trên facts cũ hoặc module bị skip | Làm mới thông tin, xem giới hạn check mode và hậu kiểm |

### Làm mới dữ liệu ngay trước khi dùng

~~~yaml
- name: Làm mới facts hệ thống sau tác vụ có thể thay đổi máy
  ansible.builtin.setup:
    gather_subset:
      - min

- name: Xác minh bản phân phối sau khi thu thập lại
  ansible.builtin.assert:
    that:
      - "'distribution' in (ansible_facts | default({}))"
    fail_msg: "Không xác định được distribution mới"
~~~

Với facts mạng, chọn tập thu thập phù hợp thay vì chỉ dùng `min`. Với thay đổi lớn như đổi IP kết nối SSH, chính phiên SSH hiện tại có thể bị ngắt: cần thiết kế việc đổi mạng, chờ kết nối lại và thu thập lại **có kiểm soát**, không giả định một lần `setup` sau thay đổi chắc chắn truy cập được.

## 7. Fact cache: tăng hiệu năng nhưng phải quản lý thời hạn tin cậy

Ansible có các cache plugin cho phép lưu facts ở phía điều khiển. Một cấu hình minh họa bằng `ansible.cfg`:

~~~ini
[defaults]
fact_caching = jsonfile
fact_caching_connection = /var/cache/ansible/facts
fact_caching_timeout = 3600
~~~

Đây là ví dụ về plugin cache dùng file; đường dẫn cần tồn tại và được quản trị với quyền đọc/ghi phù hợp trên **control node**, không phải thư mục tương ứng trên mỗi managed node. `fact_caching_timeout = 3600` cấu hình thời hạn cache theo giây cho dữ liệu đã lưu theo hành vi plugin.

**Hết hạn cache khác với độ chính xác của dữ liệu.** Một fact IP có thể sai chỉ vài giây sau khi máy đổi mạng, dù TTL là một giờ. Ngược lại, một fact CPU có thể chưa đổi trong nhiều tháng. Vì thế TTL phải phản ánh yêu cầu của từng quy trình, không được xem là cam kết rằng mọi fact còn trong hạn đều chính xác.

Một khác biệt quan trọng về chính sách gathering:

- Ở chế độ thu thập thông thường, Ansible có thể chạy gather lại theo đầu play.
- Với cấu hình như `gathering = smart` cùng fact cache, Ansible có thể **bỏ qua việc thu thập lại** nếu cache cho thấy dữ liệu đã có; vì vậy `gather_facts: true` không luôn đồng nghĩa “vừa lấy dữ liệu mới”.
- Khi độ mới là yêu cầu bắt buộc, hãy **chủ động gọi `ansible.builtin.setup`** hoặc áp dụng chiến lược vô hiệu hóa/làm mới cache phù hợp, thay vì suy đoán từ cờ `gather_facts`.

Ví dụ:

~~~ini
[defaults]
gathering = smart
fact_caching = jsonfile
fact_caching_connection = /var/cache/ansible/facts
fact_caching_timeout = 3600
~~~

Với cấu hình này, người vận hành phải hiểu khi nào cache được sử dụng và quy trình nào yêu cầu thông tin mới. Đừng xóa toàn bộ cache bừa bãi trên môi trường dùng chung: điều đó có thể làm chậm các lần chạy khác hoặc thay đổi hành vi mong muốn của hệ thống.

### Quyền truy cập và dữ liệu nhạy cảm

Facts có thể chứa địa chỉ IP, tên interface, thông tin hệ điều hành, mount point hoặc định danh phần cứng. Không nên log toàn bộ `ansible_facts` ra hệ thống công khai; file cache cần có quyền thích hợp và cơ chế lưu trữ được bảo vệ. Ansible Vault dùng để mã hóa dữ liệu bí mật do người vận hành quản lý, **không tự động mã hóa mọi nội dung fact cache**.

## 8. Dùng module thu thập dữ liệu chuyên biệt khi phù hợp

`setup` thu thập facts hệ thống tổng quát. Một số quyết định nên dựa vào module kiểm tra tài nguyên ở thời điểm gần với tác vụ cần thực hiện.

Ví dụ: kiểm tra package đã được cài:

~~~yaml
---
- name: Kiểm tra package trên máy Debian
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập thông tin package hiện tại
      ansible.builtin.package_facts:
        manager: auto

    - name: Xác minh Nginx đã được cài
      ansible.builtin.assert:
        that:
          - "'nginx' in ansible_facts.packages"
        fail_msg: "Không tìm thấy package nginx trong dữ liệu package đã thu thập"
~~~

Ví dụ giả định managed node hỗ trợ trình quản lý package và phụ thuộc Python mà module yêu cầu. `package_facts` cung cấp danh sách package theo khả năng của package manager, phù hợp để kiểm tra hiện trạng package; giá trị cũng là một **snapshot**, có thể cũ nếu package thay đổi sau đó.

Nếu cần xem trạng thái service trên máy dùng systemd:

~~~yaml
- name: Thu thập thông tin dịch vụ hiện tại
  ansible.builtin.service_facts:

- name: Xác minh Nginx đang chạy
  ansible.builtin.assert:
    that:
      - "'nginx.service' in ansible_facts.services"
      - "ansible_facts.services['nginx.service']['state'] == 'running'"
    fail_msg: "Nginx chưa được phát hiện ở trạng thái running"
~~~

Tên dịch vụ phụ thuộc nền tảng và hệ thống quản lý dịch vụ. Ví dụ trên dùng cách đặt tên của systemd và chỉ phù hợp khi `nginx.service` là unit thực tế. Với một hệ thống khác, tên khóa và giá trị có thể khác; cần xem kết quả service facts trước khi viết điều kiện.

Để kiểm tra ứng dụng đã phục vụ đúng yêu cầu, trạng thái package/service vẫn **chưa đủ**. Có thể dùng module như `ansible.builtin.uri` để kiểm tra endpoint, hoặc kiểm thử hành vi ứng dụng phù hợp; kết quả phản ánh thời điểm kiểm tra, không thay thế giám sát liên tục.

## 9. Facts của host khác qua `hostvars`: những điểm dễ nhầm

Trong kiến trúc nhiều máy, một host có thể cần dùng dữ liệu của máy khác, chẳng hạn ứng dụng cần địa chỉ của DB. Biểu thức `hostvars['db01.example.internal']` truy cập các biến được biết của host DB. Tuy nhiên, khi `gather_facts` chỉ chạy trên các host web, **facts động của DB chưa chắc đã tồn tại**.

Ví dụ cần kiểm tra trước khi sử dụng:

~~~yaml
- name: Kiểm tra có thông tin DB trong inventory
  ansible.builtin.assert:
    that:
      - "'db01.example.internal' in hostvars"
    fail_msg: "Chưa có host DB trong inventory"
~~~

Nếu mục tiêu chỉ là biết IP quản trị của DB, có thể lưu địa chỉ từ inventory (ví dụ `db_service_host`) hoặc nguồn service discovery đáng tin cậy, thay vì ép host web phải dựa vào fact mạng được thu thập từ DB từ trước. Khi cần facts thực của DB, cần có **giai đoạn gather rõ ràng trên DB** hoặc một chính sách cache được xác minh về độ mới.

Ví dụ hai play:

~~~yaml
---
- name: Thu thập thông tin DB trước khi dùng ở web
  hosts: db
  gather_facts: true
  tasks: []

- name: Dùng thông tin đã thu thập trong cùng lượt chạy
  hosts: web
  gather_facts: false
  tasks:
    - name: Bảo đảm facts của DB đã tồn tại
      ansible.builtin.assert:
        that:
          - "'db01.example.internal' in hostvars"
          - "'distribution' in (hostvars['db01.example.internal'].ansible_facts | default({}))"
        fail_msg: "Thiếu distribution fact cho db01; cần gather DB trước"
~~~

Ví dụ giả định inventory có nhóm `db` với `db01.example.internal` và play thứ nhất đã chọn, kết nối và thu thập thành công host đó. Nếu dùng `--limit web` cho cả playbook, play DB có thể **bị loại**; lúc ấy không nên dựa vào việc gather xảy ra. Đây là lý do phải xem `--list-hosts` cho từng play trước khi triển khai.

## 10. Khi nào nên tắt `gather_facts`?

Tắt gather có ích nếu play **không dùng facts tự động** hoặc chủ động điều khiển thời điểm thu thập. Ví dụ play chỉ kiểm tra hostname từ inventory:

~~~yaml
---
- name: Hiển thị host được chọn
  hosts: web
  gather_facts: false
  tasks:
    - name: Thông báo inventory hostname
      ansible.builtin.debug:
        msg: "Host: {{ inventory_hostname }}"
~~~

Không phải liên hệ SSH hay chạy `setup` để biết tên host trong inventory. Việc tắt gather có thể tiết kiệm thời gian khi playbook nhắm tới rất nhiều máy, nhất là khi chỉ chạy tác vụ đơn giản không cần thông tin hệ thống.

Nhưng với role có điều kiện theo hệ điều hành, template phụ thuộc card mạng hoặc tác vụ cần xác minh dung lượng đĩa, cần:

1. **Bật gather** cho play khi facts là đầu vào thường xuyên và chủ đạo.
2. **Hoặc** tắt gather tự động nhưng gọi `setup`/module chuyên biệt tại điểm cần dùng.
3. Xác minh **đủ khóa**, **đúng kiểu** và **đủ mới** trước khi thực hiện quyết định quan trọng.

Đừng tắt gather chỉ vì muốn làm log ngắn hơn rồi rải `default('unknown')` khắp role. Cách đó có thể khiến các task bị skip âm thầm và che việc cấu hình không nhất quán.

### Checklist lựa chọn

| Trường hợp | Gợi ý |
|---|---|
| Chạy tác vụ chỉ dựa vào inventory và biến khai báo | Có thể dùng `gather_facts: false` |
| Chọn module cài package theo OS ở nhiều task | Dùng `gather_facts: true` hoặc gather rõ ở đầu workflow |
| Máy mới chưa có Python | Bỏ gather ban đầu, bootstrap có kiểm soát, gọi `setup` sau khi sẵn sàng |
| Facts có khả năng thay đổi trong cùng play | Thu thập lại ngay trước quyết định quan trọng |
| Có fact cache để tăng tốc | Thiết lập TTL và quy trình kiểm tra tính mới, xác định khi nào cần refresh |
| Cần xác minh package/service lúc hiện tại | Dùng `package_facts`/`service_facts` rồi kiểm tra giá trị |
| Dùng facts của host khác | Bảo đảm host đó được gather trong phạm vi thực thi hoặc có nguồn dữ liệu tin cậy |

## 11. Quy trình vận hành và khắc phục sự cố

Một quy trình thực tế cho nhóm máy web:

1. **Xác minh inventory và phạm vi:** dùng `ansible-inventory --graph` và `ansible-playbook ... --list-hosts` để biết đúng host nào được chọn.
2. **Kiểm tra kết nối:** dùng `ansible.builtin.ping` trên host có Python hoặc phương pháp chẩn đoán phù hợp cho host tối giản; xử lý SSH host key và quyền trước.
3. **Xác định facts cần thiết:** liệt kê những biến như `os_family`, `distribution` hoặc dữ liệu mạng mà role thật sự cần.
4. **Thu thập hoặc làm mới:** bật `gather_facts` nếu phù hợp; gọi `setup` có `gather_subset` thích hợp khi cần dữ liệu mới.
5. **Fail-fast khi dữ liệu bắt buộc thiếu:** dùng `assert` và thông báo rõ host/fact thiếu, tránh skip những bước thiết yếu.
6. **Thực thi có kiểm soát:** thử `--check --diff` nếu module hỗ trợ, chạy trên canary rồi mới mở rộng.
7. **Hậu kiểm:** quan sát `PLAY RECAP` và kiểm tra package, service, endpoint/đầu ra ứng dụng; không chỉ dựa vào `failed=0`.

Một số lệnh tham khảo:

~~~bash
# Xem nhóm và host từ inventory
ansible-inventory -i inventory.ini --graph

# Xem host được chọn cho một playbook (không chạy task)
ansible-playbook -i inventory.ini deploy.yml \
  --limit web01.example.internal --list-hosts

# Thu thập lại một số thông tin OS trên host được phép
ansible -i inventory.ini web01.example.internal \
  -m ansible.builtin.setup -a 'filter=ansible_distribution*'

# Chạy trên phạm vi nhỏ sau khi xác minh đầu vào
ansible-playbook -i inventory.ini deploy.yml \
  --limit web01.example.internal --check --diff
~~~

Các lệnh minh họa giả định file `inventory.ini` và `deploy.yml` do người học tạo trong môi trường được phép. `--check` là đánh giá dự kiến, không bảo đảm mọi module mô phỏng được; lệnh này cũng không thay thế xác minh facts mới và kiểm tra trạng thái sau khi chạy thật.

### Những sai lầm nên tránh

- Dùng `ansible_facts is defined` làm bằng chứng tất cả facts đã được thu thập: mapping có thể tồn tại nhưng thiếu khóa cần thiết.
- Dùng `default('Debian')` cho `os_family` khi chưa gather: có thể chọn sai trình quản lý gói và che nguyên nhân lỗi.
- Cho rằng `gather_facts: false` xóa facts đã có: dữ liệu từ cache hoặc play trước vẫn có thể hiện diện.
- Cho rằng `gather_facts: true` luôn có dữ liệu **mới nhất**: chính sách cache và thời điểm thay đổi hệ thống vẫn quan trọng.
- Dùng `hostvars` để đọc facts của DB khi DB không nằm trong tập host được gather.
- In toàn bộ facts/cache/log mức verbose ra kênh công khai để chẩn đoán một khóa bị thiếu.
- Nhìn `failed=0` trong PLAY RECAP rồi kết luận service đúng trạng thái khi task quan trọng bị skip do thiếu facts.

## 12. Câu hỏi và bài tập tình huống

### Tình huống A — Tắt gather nhưng vẫn có inventory

Playbook:

~~~yaml
---
- hosts: web
  gather_facts: false
  tasks:
    - ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
    - ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }}"
~~~

**Câu hỏi:** Vì sao task đầu có thể chạy được, còn task thứ hai có thể lỗi? Task thứ hai có chắc chắn lỗi trong mọi trường hợp không?

**Gợi ý:** `inventory_hostname` được tạo từ ngữ cảnh inventory. `distribution` cần facts; task thứ hai có thể lỗi nếu chưa gather và chưa có cache, nhưng cũng có thể đọc được dữ liệu đã tồn tại từ play trước hoặc cache. Đọc được không chứng minh dữ liệu còn mới.

### Tình huống B — Mặc định che lỗi quan trọng

~~~yaml
- name: Chọn trình quản lý gói
  ansible.builtin.debug:
    msg: "{{ ansible_facts['os_family'] | default('Debian') }}"
~~~

**Câu hỏi:** Nếu host thực tế thuộc họ RedHat nhưng `os_family` không có, kết quả trên nguy hiểm ở đâu?

**Gợi ý:** Biểu thức có thể hiển thị `Debian` mà không có cơ sở; nếu dùng kết quả đó để cài package, playbook chọn module sai. Hãy thu thập `os_family`, kiểm tra key và từ chối hệ điều hành chưa được hỗ trợ thay vì đoán.

### Tình huống C — Dữ liệu IP không còn mới

Playbook gather ở đầu play, đổi route mạng, rồi dùng `ansible_facts['default_ipv4']['address']` để viết cấu hình. Vì sao kết quả có thể sai dù Ansible không báo undefined? Cần làm gì trước khi dùng địa chỉ?

**Gợi ý:** Fact là snapshot trước lúc đổi mạng; sau thay đổi cần bảo đảm kết nối và thu thập lại facts mạng, xác minh route/địa chỉ theo yêu cầu. Một số host có thể không có default IPv4.

### Tình huống D — Cache và `gathering = smart`

Fact cache còn trong TTL, máy vừa được nâng cấp phiên bản OS. Playbook có `gather_facts: true`. Có thể tự tin rằng `distribution_version` mới được lấy từ host trong lần chạy này không?

**Gợi ý:** Không. Khi chính sách gathering sử dụng cache, facts có thể được lấy lại từ cache. Cần hiểu cấu hình cache/gathering hoặc chủ động chạy `setup` để lấy dữ liệu mới trước quyết định quan trọng.

### Tình huống E — Facts của DB nằm ngoài `--limit`

Playbook có play đầu gather trên `db`, play sau chạy trên `web` và đọc `hostvars['db01'].ansible_facts`. Nếu người vận hành chạy `--limit web`, điều gì xảy ra?

**Gợi ý:** Play `db` không được chọn, nên không thể bảo đảm gather DB diễn ra. Task đọc facts DB có thể lỗi hoặc lấy từ cache cũ. Cần xác minh host của từng play, thiết kế nguồn DB endpoint tin cậy, hoặc thu thập DB trong phạm vi được phép.

### Tự kiểm tra nhanh

1. Phân biệt `inventory_hostname` và `ansible_facts['distribution']` về nguồn dữ liệu.
2. Vì sao `ansible_facts is defined` không đủ để xác minh một fact bắt buộc?
3. Điểm khác nhau giữa “fact chưa được định nghĩa” và “fact đã định nghĩa nhưng cũ” là gì?
4. `gather_facts: false` có ngăn việc gọi `ansible.builtin.setup` ở một task sau đó không?
5. Khi nào nên dùng `package_facts` hoặc `service_facts` thay vì tin vào lần gather đầu play?
6. Cache TTL 3600 giây có bảo đảm thông tin IP trong cache chính xác 3600 giây không?

**Đáp án gợi ý:** (1) Tên inventory đến từ tập host đã chọn, distribution là thông tin thu thập từ hệ thống. (2) Mapping có thể tồn tại nhưng thiếu key cụ thể. (3) Thiếu là không có dữ liệu để dùng; cũ là có dữ liệu nhưng không còn đúng. (4) Không; `setup` vẫn có thể chạy tường minh. (5) Khi cần hiện trạng package/service ở thời điểm gần quyết định. (6) Không, máy có thể thay đổi ngay sau khi thu thập.

**Ghi nhớ khi vận hành:** Đừng xem sự hiện diện của `ansible_facts` là bằng chứng rằng facts **đầy đủ** hoặc **mới**. Hãy xác định fact bắt buộc, thu thập đúng thời điểm, kiểm tra key và giá trị trước khi rẽ nhánh, sau đó hậu kiểm trạng thái hệ thống trên đúng các máy đã chọn.
