# Lặp qua list bằng `loop` và qua dictionary bằng `dict2items`

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cú pháp `loop`, ý nghĩa biến `item` và cách Ansible thực thi một task với nhiều phần tử.
- Viết vòng lặp qua **list** gồm chuỗi, số hoặc dictionary để xử lý nhiều tài nguyên bằng một task.
- Dùng filter `ansible.builtin.dict2items` để chuyển **dictionary/mapping** thành list có trường `key` và `value`, từ đó lặp qua từng cặp khóa–giá trị.
- Kết hợp `loop` với `when`, `loop_control.label`, `loop_control.loop_var` và `register` khi triển khai cấu hình thực tế.
- Kiểm tra kiểu dữ liệu đầu vào, diễn giải các kết quả `ok`/`changed`/`skipped`/`failed` cho từng item và thiết kế task có tính hội tụ.
- Chọn giữa vòng lặp Ansible và khả năng nhận list trực tiếp của module, đồng thời tránh lộ bí mật hoặc chạy nhầm máy.

## 1. Vì sao cần vòng lặp trong playbook?

Giả sử nhóm vận hành phải bảo đảm ba thư mục cấu hình tồn tại trên mỗi máy Linux:

```text
/etc/example-app
/etc/example-app/conf.d
/var/lib/example-app
```

Viết ba task `ansible.builtin.file` có cấu trúc giống hệt nhau làm playbook dài và khó bảo trì. Ansible cho phép viết một task và lặp qua dữ liệu:

```yaml
- name: Ensure application directories exist
  ansible.builtin.file:
    path: "{{ item }}"
    state: directory
    mode: "0755"
  loop:
    - /etc/example-app
    - /etc/example-app/conf.d
    - /var/lib/example-app
```

Ansible xử lý task với từng phần tử của `loop`. Ở mỗi lượt, `item` nhận một giá trị tương ứng:

```text
             loop: [path A, path B, path C]
                      |
           +----------+----------+
           |          |          |
         item=A     item=B     item=C
           |          |          |
           +----------+----------+
                      |
               module file
                      |
             trạng thái từng item
                      |
              kết quả task tổng
```

**Quan trọng:** vòng lặp mô tả các phần tử được xử lý **trên mỗi host đã được chọn**, còn số host do `hosts` trong playbook và inventory quyết định. Nếu play chạy trên 20 host với 3 item, về mặt logic sẽ có tối đa 60 lượt xử lý item; kết nối, song song và kết quả thực tế tùy chiến lược thực thi.

Bài thuộc chương *Điều kiện và vòng lặp* của module tự động hóa cấu hình bằng Ansible. Những ví dụ dưới đây kết hợp list, mapping, điều kiện Jinja2 và module để quản lý nhiều máy nhất quán; phần thực hành chạy trên `localhost` để không yêu cầu hạ tầng ngoài.

## 2. Hiểu đúng kiểu dữ liệu trước khi lặp

Hai cấu trúc YAML xuất hiện thường xuyên:

**List (sequence)** có các phần tử theo thứ tự:

```yaml
packages:
  - curl
  - git
  - rsync
```

**Dictionary (mapping)** có các cặp khóa và giá trị:

```yaml
service_ports:
  api: 8080
  metrics: 9090
  admin: 8443
```

Một dạng thứ ba rất phổ biến là **list các dictionary**:

```yaml
accounts:
  - name: deploy
    shell: /bin/bash
    enabled: true
  - name: auditor
    shell: /bin/bash
    enabled: false
```

| Dạng dữ liệu | Cách lặp thông dụng | Cách đọc từng phần tử |
| --- | --- | --- |
| List chuỗi hoặc số | `loop: "{{ packages }}"` | `item` |
| List dictionary | `loop: "{{ accounts }}"` | `item.name`, `item.shell`, `item.enabled` |
| Dictionary/mapping | `loop: "{{ service_ports | dict2items }}"` | `item.key`, `item.value` |
| Mapping chứa cấu hình phức tạp | `loop: "{{ services | dict2items }}"` | `item.key`, `item.value.port` |

**Quy tắc:** `loop` mong đợi dữ liệu có thể xử lý như **một list**. Khi có mapping, hãy chuyển nó bằng `dict2items`. Không nên giả định `loop: "{{ service_ports }}"` sẽ tự tạo các cặp khóa–giá trị.

Phân biệt list và mapping ngay tại nguồn dữ liệu giúp playbook đơn giản hơn. Nếu bạn cần các cặp giá trị có tên thuộc tính cố định (chẳng hạn `name` và `shell`), list dictionary có thể phù hợp hơn mapping.

## 3. Cú pháp cơ bản: lặp qua list bằng `loop`

### 3.1. List viết trực tiếp trong task

```yaml
---
- name: Practice a list loop
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Print package names
      ansible.builtin.debug:
        msg: "Package: {{ item }}"
      loop:
        - curl
        - git
        - rsync
```

Lưu thành `list-loop.yml` rồi chạy:

```bash
ansible-playbook -i 'localhost,' list-loop.yml
```

Với `debug`, kết quả có thể tương tự:

```text
TASK [Print package names] *****************************************
ok: [localhost] => (item=curl) => {
    "msg": "Package: curl"
}
ok: [localhost] => (item=git) => {
    "msg": "Package: git"
}
ok: [localhost] => (item=rsync) => {
    "msg": "Package: rsync"
}
```

Lệnh này chỉ hiển thị thông tin; không cài các package kể trên. Dấu phẩy trong `'localhost,'` tạo inventory inline; `connection: local` không cần SSH.

### 3.2. Tách dữ liệu thành biến để tái sử dụng

```yaml
---
- name: Read the items from a list variable
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    package_names:
      - curl
      - git
      - rsync

  tasks:
    - name: Show each item
      ansible.builtin.debug:
        msg: "Will inspect {{ item }}"
      loop: "{{ package_names }}"
```

Ở đây, `package_names` là **list**, còn `item` là phần tử hiện tại. Cấu trúc `"{{ package_names }}"` yêu cầu Ansible dùng giá trị biến làm đầu vào của `loop`. Thêm phần tử mới vào biến không cần sửa cấu trúc task.

Trong dự án thật, biến list có thể đến từ `group_vars`, `host_vars`, role defaults hoặc `vars_files`. Nên đặt dữ liệu chung ở cấp nhóm, ngoại lệ ở cấp host; kiểm tra nguồn và thứ tự ưu tiên biến nếu kết quả khác dự kiến.

### 3.3. Lặp qua list các dictionary

Khi mỗi phần tử có nhiều thuộc tính, dùng list dictionary:

```yaml
vars:
  accounts:
    - name: deploy
      shell: /bin/bash
      enabled: true
    - name: auditor
      shell: /bin/bash
      enabled: false

tasks:
  - name: Show account configuration
    ansible.builtin.debug:
      msg: >-
        account={{ item.name }},
        shell={{ item.shell }},
        enabled={{ item.enabled }}
    loop: "{{ accounts }}"
```

Mỗi `item` lúc này là một dictionary, nên có thể truy cập `item.name` hoặc `item['name']`. Với dữ liệu đầu vào không đáng tin cậy, hãy kiểm tra khóa bắt buộc trước khi truy cập để tránh lỗi undefined.

Ví dụ thực tế sử dụng module quản lý người dùng trên Linux:

```yaml
- name: Ensure enabled accounts are present
  ansible.builtin.user:
    name: "{{ item.name }}"
    shell: "{{ item.shell }}"
    state: present
  loop: "{{ accounts }}"
  when: item.enabled
  become: true
```

Đoạn này **chỉ minh họa**: nó sẽ thay đổi tài khoản trên host thật nếu được chạy. Cần kiểm tra trước dữ liệu `accounts`, quyền `sudo`, chính sách hệ điều hành và phạm vi host. Đặc biệt, `item.enabled` phải là Boolean thật; chuỗi `"false"` có thể dẫn đến điều kiện không như mong đợi.

## 4. Lặp qua dictionary bằng `dict2items`

### 4.1. Vì sao dictionary cần chuyển đổi?

Xét mapping:

```yaml
service_ports:
  api: 8080
  metrics: 9090
  admin: 8443
```

Người viết playbook muốn lấy cả **tên dịch vụ** lẫn **cổng dịch vụ** cho mỗi lượt lặp. Filter `ansible.builtin.dict2items` biến mapping thành list gồm các object có hai trường mặc định `key` và `value`.

```text
Input mapping:
  api: 8080
  metrics: 9090
  admin: 8443

               | dict2items
                    |
                    v

List sau chuyển đổi:
  - key: api
    value: 8080
  - key: metrics
    value: 9090
  - key: admin
    value: 8443
```

Khi kết quả được truyền cho `loop`, từng `item` có cấu trúc:

```yaml
key: api
value: 8080
```

Do đó, truy cập `item.key` để lấy tên và `item.value` để lấy cổng.

### 4.2. Ví dụ hoàn chỉnh với dictionary

```yaml
---
- name: Iterate over service ports
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    service_ports:
      api: 8080
      metrics: 9090
      admin: 8443

  tasks:
    - name: Print each mapping entry
      ansible.builtin.debug:
        msg: "Service {{ item.key }} listens on port {{ item.value }}"
      loop: "{{ service_ports | ansible.builtin.dict2items }}"
```

Kết quả về mặt nội dung:

```text
Service api listens on port 8080
Service metrics listens on port 9090
Service admin listens on port 8443
```

Lệnh `ansible.builtin.dict2items` là **filter** (dùng toán tử `|`), không phải module thực thi trên máy đích. Nó chạy trong quá trình xử lý template của Ansible và không tự tạo cổng mạng, rule firewall hay dịch vụ.

### 4.3. Dictionary có giá trị phức tạp

Một mapping có thể chứa nhiều thuộc tính cho mỗi key:

```yaml
services:
  api:
    port: 8080
    enabled: true
    owner: backend
  metrics:
    port: 9090
    enabled: false
    owner: observability
```

Với:

```yaml
- name: Show enabled services
  ansible.builtin.debug:
    msg: "{{ item.key }}: port={{ item.value.port }}, owner={{ item.value.owner }}"
  loop: "{{ services | dict2items }}"
  when: item.value.enabled
```

Phần tử có dạng:

```yaml
item:
  key: api
  value:
    port: 8080
    enabled: true
    owner: backend
```

Lưu ý ở ví dụ trên `item.key` thuộc mapping **ngoài**, còn `item.value.port` là thuộc tính của mapping **bên trong**. Giá trị `enabled` nên được xác nhận là Boolean và các khóa `port`, `owner` được kiểm tra trước khi dùng trong cấu hình thật.

### 4.4. Đổi tên hai trường bằng `key_name` và `value_name`

Nếu bạn muốn mỗi phần tử có tên trường rõ nghĩa hơn:

```yaml
- name: Read service configurations with custom field names
  ansible.builtin.debug:
    msg: "Service {{ item.service }} uses port {{ item.port }}"
  loop: >-
    {{ service_ports
       | ansible.builtin.dict2items(key_name='service', value_name='port') }}
```

Filter sẽ tạo cấu trúc tương đương:

```yaml
- service: api
  port: 8080
- service: metrics
  port: 9090
- service: admin
  port: 8443
```

Ở mẫu này, `item.service` và `item.port` thay thế `item.key` và `item.value`. Hãy chọn cách đặt tên phù hợp với tính rõ ràng của bài toán và dùng nhất quán trong task.

## 5. Kết hợp `loop` và `when`

Trong Ansible, `when` ở task có `loop` được đánh giá cho **từng item**. Có thể dùng nó để bỏ qua các mục không cần xử lý.

### 5.1. Lọc ngay trong task

```yaml
vars:
  accounts:
    - name: deploy
      enabled: true
    - name: auditor
      enabled: false

tasks:
  - name: Display enabled accounts
    ansible.builtin.debug:
      msg: "Enabled: {{ item.name }}"
    loop: "{{ accounts }}"
    when: item.enabled
```

Dòng cho `auditor` thường hiện `skipping: [localhost] => (item=...)`, còn `deploy` được thực hiện.

Khi điều kiện sai, Ansible đánh dấu lượt đó là **skipped**. Các lượt còn lại vẫn được xem xét. Task có thể có cả item thành công và item bị skip; phải đọc log theo phần tử, không chỉ nhìn tóm tắt của play.

### 5.2. Lọc các cặp key–value

```yaml
- name: Show only privileged port entries
  ansible.builtin.debug:
    msg: "{{ item.key }} needs a privileged port: {{ item.value }}"
  loop: "{{ service_ports | dict2items }}"
  when:
    - item.value is integer
    - item.value < 1024
```

Với bộ dữ liệu `api: 8080`, `metrics: 9090`, `admin: 8443`, tất cả đều bị skip. Nếu thêm `https: 443`, chỉ mục `https` thỏa điều kiện.

Một danh sách điều kiện dưới `when` nghĩa là **tất cả phải đúng**. Khi cần biểu thức OR, viết rõ bằng `or`.

### 5.3. Lọc trước bằng filter hay dùng `when`?

Hai cách có mục đích hơi khác nhau:

```yaml
# A. Loop qua tat ca, bo qua cac phan tu khong du dieu kien
- name: Process selected accounts
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ accounts }}"
  when: item.enabled

# B. Chon subset truoc khi loop
- name: Process accounts selected by a filter
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ accounts | selectattr('enabled', 'equalto', true) | list }}"
```

Cách A giúp log thể hiện lượt nào bị `skipped`. Cách B tạo một list đã lọc trước, làm các lượt xử lý gọn hơn. Với cả hai, dữ liệu `enabled` cần có và đúng kiểu. Cần cẩn trọng nếu một dictionary trong list thiếu khóa `enabled` hoặc chứa chuỗi `"false"`.

### 5.4. Điều kiện `when` không tạo ra kiểu Boolean

Ví dụ:

```yaml
enabled: "false"
```

Đây là **chuỗi**, khác với `enabled: false`. Không nên dựa vào truthiness của chuỗi để quyết định có tạo user hay mở firewall. Nếu đây là đầu vào từ nhiều môi trường, hãy dùng `ansible.builtin.assert` kiểm tra kiểu trước:

```yaml
- name: Validate account flags
  ansible.builtin.assert:
    that:
      - item.name is string
      - item.enabled is boolean
    fail_msg: "Account needs name as string and enabled as boolean."
  loop: "{{ accounts }}"
  loop_control:
    label: "{{ item.name | default('<missing>') }}"
```

Task xác thực giúp lỗi xuất hiện trước khi thực hiện các thay đổi trên máy đích. Trong vận hành, đặt nó ở `pre_tasks` hoặc đầu role.

## 6. Điều khiển cách lặp bằng `loop_control`

`loop_control` không thay đổi loại dữ liệu nhưng giúp log dễ đọc và tránh xung đột tên biến.

### 6.1. `label`: hiển thị định danh gọn

Khi `item` là dictionary nhiều trường, log mặc định có thể in toàn bộ đối tượng:

```yaml
- name: Inspect service configuration
  ansible.builtin.debug:
    msg: "Port = {{ item.value.port }}"
  loop: "{{ services | dict2items }}"
  loop_control:
    label: "{{ item.key }}"
```

Phần `(item=...)` trong log sẽ hiển thị tên như `api` hoặc `metrics` thay vì mapping dài. **`label` chỉ điều chỉnh nhãn hiển thị**, không sửa dữ liệu hay che các giá trị nhạy cảm trong mọi đầu ra. Nếu item chứa secret, dùng `no_log: true` và cơ chế quản lý bí mật phù hợp; không coi `label` là biện pháp bảo mật.

### 6.2. `loop_var`: đặt tên biến hiện tại rõ nghĩa

Theo mặc định, biến lặp là `item`. Nếu task dùng nhiều cấu trúc lồng nhau hoặc được include vào role, `item` dễ gây nhầm:

```yaml
- name: Display service names
  ansible.builtin.debug:
    msg: "Service: {{ service.key }}"
  loop: "{{ services | dict2items }}"
  loop_control:
    loop_var: service
    label: "{{ service.key }}"
```

Khi đặt `loop_var: service`, các tham chiếu trong task phải dùng `service`, không còn dùng `item` cho phần tử đó. Tên biến lặp cũng cần khác với các biến đã được dùng trong task/role để tránh xung đột.

### 6.3. `index_var` và thứ tự xử lý

```yaml
- name: Show each package with its index
  ansible.builtin.debug:
    msg: "{{ package_index }}: {{ package_name }}"
  loop: "{{ package_names }}"
  loop_control:
    loop_var: package_name
    index_var: package_index
```

`package_index` bắt đầu từ **0**. Biến index hữu ích để đánh số hoặc đối chiếu log; không nên dùng vị trí phần tử làm định danh ổn định của tài nguyên hạ tầng khi dữ liệu có thể thay đổi thứ tự.

Có thể dùng `loop_control.extended: true` để nhận thêm thông tin vòng lặp như `ansible_loop.index`, `ansible_loop.first`, `ansible_loop.last`, nhưng chỉ bật khi thật sự cần và xem xét chi phí bộ nhớ/log đối với danh sách lớn.

### 6.4. Cảnh báo về vòng lặp lồng nhau

Nếu một task được include trong vòng lặp khác và cả hai đều dùng tên mặc định `item`, Ansible có thể phát hiện xung đột biến lặp. Với vòng lặp lồng nhau, hãy đặt tên riêng bằng `loop_control.loop_var` cho mỗi cấp.

Một block task không nhận `loop` trực tiếp giống như một task thông thường. Khi cần lặp qua **nhiều task liên quan**, có thể đưa chúng vào một file task riêng và dùng `ansible.builtin.include_tasks` với `loop`, đồng thời dùng `loop_var` để tránh nhầm biến. Bài này tập trung vào vòng lặp của một task nên chưa cần tạo file include.

## 7. Lặp qua dữ liệu có điều kiện và kết quả được `register`

Một task có `loop` có thể lưu kết quả vào biến bằng `register`:

```yaml
---
- name: Inspect a list of values
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    check_values:
      - alpha
      - beta

  tasks:
    - name: Echo each input safely
      ansible.builtin.command:
        argv:
          - /bin/echo
          - "{{ item }}"
      loop: "{{ check_values }}"
      register: echo_results
      changed_when: false

    - name: Display the registered item results
      ansible.builtin.debug:
        msg: >-
          input={{ item.item }},
          rc={{ item.rc }},
          stdout={{ item.stdout }}
      loop: "{{ echo_results.results }}"
      loop_control:
        label: "{{ item.item }}"
```

Ví dụ này dành cho Linux/macOS có `/bin/echo`. Module `command` chạy lệnh trực tiếp, không xử lý pipe/redirect theo shell. Do ta chỉ đọc và in đầu vào, `changed_when: false` dùng để biểu diễn không có thay đổi cấu hình.

Với `register: echo_results`:

- `echo_results.results` là **list kết quả từng lượt lặp**.
- Mỗi phần tử có thể chứa `item` gốc, `rc`, `stdout`, `stderr`, `changed` và thông tin lỗi.
- Trong vòng lặp thứ hai, `item` là **một kết quả**, vì thế `item.item` mới là phần tử ban đầu (`alpha` hoặc `beta`).
- Nếu bạn đặt `loop_var` khác mặc định cho vòng lặp đầu, tên khóa lưu item trong kết quả có thể thay đổi tương ứng; cần xem dữ liệu thực thay vì giả định luôn có `item`.

Khi một số item bị skip, không phải mọi kết quả đều có `stdout` hoặc `rc`. Dùng điều kiện `when: item is not skipped` hoặc giá trị `default(...)` phù hợp trước khi đọc các khóa có thể thiếu:

```yaml
- name: Show successful result lines
  ansible.builtin.debug:
    msg: "{{ result.stdout }}"
  loop: "{{ echo_results.results }}"
  loop_control:
    loop_var: result
    label: "{{ result.item }}"
  when:
    - result is succeeded
    - result is not skipped
```

Task trên giả định các phần tử thành công đến từ module `command` có `stdout`. Với module khác, cần kiểm tra cấu trúc kết quả tương ứng. Tên `echo_results.results` cũng phân biệt với trường `changed` tổng thể: **một item báo thay đổi có thể khiến cả task được xem là changed**.

## 8. Ví dụ vận hành: chọn module phù hợp để giữ tính hội tụ

Loop giúp tránh lặp YAML nhưng **không tự bảo đảm idempotency**. Điều này phụ thuộc module và mục đích mỗi task.

### 8.1. Tạo nhiều thư mục

```yaml
- name: Ensure directories exist
  ansible.builtin.file:
    path: "{{ item }}"
    state: directory
    mode: "0755"
  loop:
    - /etc/example-app
    - /etc/example-app/conf.d
  become: true
```

Module `file` xác nhận trạng thái mong muốn; khi các thư mục đã đúng, chạy lại thường không báo thay đổi. Cần cân nhắc quyền `become` và bảo đảm các đường dẫn thuộc phạm vi được phép quản lý.

### 8.2. Cài nhiều gói: không nhất thiết cần lặp

```yaml
vars:
  package_names:
    - curl
    - git
    - rsync

tasks:
  - name: Ensure packages are installed
    ansible.builtin.package:
      name: "{{ package_names }}"
      state: present
    become: true
```

Nhiều package manager/module hỗ trợ nhận **list tên gói trong một lần gọi**. Cách này có thể hiệu quả hơn viết `loop` chạy module riêng cho từng gói. Khi module hỗ trợ list đúng cách, nên ưu tiên khả năng đó. Trước khi áp dụng trên production, xác nhận hệ điều hành, package manager và tên gói có tồn tại.

### 8.3. Mapping dịch vụ để hiển thị và kiểm tra chính sách

```yaml
vars:
  allowed_ports:
    api: 8080
    metrics: 9090

tasks:
  - name: Validate every service port
    ansible.builtin.assert:
      that:
        - item.value is integer
        - 1 <= item.value <= 65535
      fail_msg: "Invalid port for a configured service."
    loop: "{{ allowed_ports | dict2items }}"
    loop_control:
      label: "{{ item.key }}"

  - name: Show service port planning
    ansible.builtin.debug:
      msg: "Service {{ item.key }} uses port {{ item.value }}"
    loop: "{{ allowed_ports | dict2items }}"
    loop_control:
      label: "{{ item.key }}"
```

Ví dụ chưa mở firewall hay tạo dịch vụ; nó chỉ xác nhận và hiển thị tham số. Khi chuyển sang thực thi, nên kiểm tra cả ràng buộc nghiệp vụ (như các cổng không được trùng, vùng cho phép, dịch vụ có chạy dưới quyền thích hợp) và sử dụng module chuyên dụng.

## 9. Bài thực hành hoàn chỉnh trên `localhost`

Thực hành sau kết hợp vòng lặp list, dictionary, `assert`, `loop_control`, `when` và `register`. Nó chạy cục bộ trên Linux/macOS, chỉ tạo hai thư mục con dưới đường dẫn thử nghiệm `/tmp/ansible-loop-learning/`.

### 9.1. Tạo file `loops-demo.yml`

```yaml
---
- name: Practice list and dictionary loops
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    directories:
      - /tmp/ansible-loop-learning/api
      - /tmp/ansible-loop-learning/metrics

    service_ports:
      api: 8080
      metrics: 9090
      admin: 8443

  pre_tasks:
    - name: Check input container types
      ansible.builtin.assert:
        that:
          - directories is sequence
          - directories is not string
          - directories is not mapping
          - service_ports is mapping
          - (directories | length) > 0
        fail_msg: "directories must be a list and service_ports a mapping."

    - name: Check each directory path
      ansible.builtin.assert:
        that:
          - item is string
          - item is match('^/tmp/ansible-loop-learning/[a-z0-9-]+$')
        fail_msg: "Only paths in the practice directory are allowed."
      loop: "{{ directories }}"
      loop_control:
        label: "{{ item }}"

    - name: Check all port values
      ansible.builtin.assert:
        that:
          - item.value is integer
          - 1 <= item.value <= 65535
        fail_msg: "Port values must be integers from 1 to 65535."
      loop: "{{ service_ports | dict2items }}"
      loop_control:
        label: "{{ item.key }}"

  tasks:
    - name: Create directories from a list
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        mode: "0755"
      loop: "{{ directories }}"
      loop_control:
        label: "{{ item }}"
      register: directory_results

    - name: Print mapping values
      ansible.builtin.debug:
        msg: "{{ item.key }} => {{ item.value }}"
      loop: "{{ service_ports | dict2items }}"
      loop_control:
        label: "{{ item.key }}"

    - name: Display only the API port
      ansible.builtin.debug:
        msg: "API listens on {{ item.value }}"
      loop: "{{ service_ports | dict2items }}"
      when: item.key == 'api'
      loop_control:
        label: "{{ item.key }}"

    - name: Inspect the per-item directory results
      ansible.builtin.debug:
        msg: >-
          path={{ item.item }},
          changed={{ item.changed | default(false) }}
      loop: "{{ directory_results.results }}"
      loop_control:
        label: "{{ item.item }}"
```

Trong bài tập:

1. `pre_tasks` xác nhận list/mapping đúng kiểu và từng đường dẫn nằm trong phạm vi thư mục thực hành; sau đó kiểm tra các cổng là số nguyên từ 1 đến 65535.
2. Task `file` lặp qua list `directories`, tạo thư mục nếu chưa có và đặt quyền truy cập.
3. Task `debug` duyệt mapping `service_ports` thông qua `dict2items` để hiển thị `key/value`.
4. Task `when` chỉ hiển thị mục `api`; các mục khác được ghi nhận là skipped.
5. Task cuối dùng `directory_results.results` để quan sát `changed` của từng đường dẫn.

Cấu hình này không cần kết nối đến server ngoài. Nếu thư mục `/tmp/ansible-loop-learning` đã có dữ liệu trước đó, hãy kiểm tra và chọn một thư mục thực hành riêng trước khi chạy thật; không xóa dữ liệu hiện hữu chỉ để làm bài tập.

### 9.2. Kiểm tra cú pháp và xem trước thay đổi

```bash
ansible-playbook -i 'localhost,' loops-demo.yml --syntax-check
ansible-playbook -i 'localhost,' loops-demo.yml --list-hosts
ansible-playbook -i 'localhost,' loops-demo.yml --check --diff
```

`--syntax-check` kiểm tra cấu trúc playbook nhưng không chứng minh mọi biểu thức/dữ liệu runtime đều hợp lệ. `--check` dự đoán thay đổi ở các module có hỗ trợ; `--diff` bổ sung thông tin khác biệt khi module cung cấp. Không coi check mode là một mô phỏng hoàn hảo của mọi tác vụ hoặc mọi phụ thuộc giữa các task.

### 9.3. Thực thi rồi chạy lại

```bash
ansible-playbook -i 'localhost,' loops-demo.yml
ansible-playbook -i 'localhost,' loops-demo.yml
```

Nếu hai thư mục chưa tồn tại, lượt chạy đầu thường có các dòng:

```text
TASK [Create directories from a list] *******************************
changed: [localhost] => (item=/tmp/ansible-loop-learning/api)
changed: [localhost] => (item=/tmp/ansible-loop-learning/metrics)

TASK [Display only the API port] ************************************
ok: [localhost] => (item=api)
skipping: [localhost] => (item=metrics)
skipping: [localhost] => (item=admin)
```

Lần chạy thứ hai, các lượt tạo thư mục thường trả `ok` nếu trạng thái đã đúng. Điều này thể hiện tính hội tụ của module `file`: vòng lặp không tự gây thay đổi chỉ vì có nhiều item.

### 9.4. Tạo lỗi dữ liệu có kiểm soát

Để thấy lợi ích của bước xác thực, thay giá trị của `metrics` trong `service_ports` từ `9090` thành chuỗi `"9090"`:

```yaml
service_ports:
  api: 8080
  metrics: "9090"
  admin: 8443
```

Task kiểm tra cổng sẽ thất bại vì `item.value is integer` không đúng. Các task thay đổi cấu hình dưới `tasks` chưa được chạy. Hãy sửa lại thành số nguyên để toàn bộ `pre_tasks` qua được.

Một lỗi khác: thay `directories` bằng chuỗi đường dẫn thay vì list. Bước kiểm tra kiểu sẽ phát hiện trước khi vòng lặp được thực thi.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `loop` báo cần list nhưng nhận mapping | Truyền dictionary trực tiếp | Dùng `loop: "{{ mapping_var | dict2items }}"` |
| Task truy cập `item.key` nhưng báo undefined | `item` thực tế là chuỗi/list phần tử, không phải cặp key/value | Kiểm tra nguồn dữ liệu; chỉ dùng `item.key` sau `dict2items` |
| `item.value.port` bị undefined | Giá trị của mapping không có khóa `port` | Xác thực cấu trúc, khóa và kiểu trước khi truy cập |
| Điều kiện `when: item.enabled` xử lý sai | Dữ liệu là chuỗi `"false"` hoặc khóa không tồn tại | Kiểm tra `is boolean` và khóa bắt buộc |
| Log in toàn bộ dictionary dài hoặc nhạy cảm | Mặc định hiển thị `item` đầy đủ | Dùng `loop_control.label` cho tính dễ đọc; `no_log` và Vault cho bí mật |
| `register` có `results` nhưng đọc `result.stdout` không ra | Kết quả ở trong list từng lượt; một số lượt skipped không có `stdout` | Lặp `result.results`; kiểm tra trạng thái/khóa trước khi truy cập |
| Một item thất bại nhưng các item khác đã thay đổi | Tác vụ vòng lặp có kết quả từng item, không phải giao dịch nguyên tử | Đọc log từng item, xác minh trạng thái thực và khắc phục có chọn lọc |
| Task luôn báo `changed` khi chạy `command` | Module chạy lệnh thường báo thay đổi theo mặc định | Chọn module quản lý trạng thái hoặc dùng `changed_when` đúng thực tế |
| Vòng lặp chạy chậm với nhiều gói | Lặp module `package` từng gói | Nếu module hỗ trợ, truyền cả list cho tham số `name` |
| `loop_var` mới nhưng task vẫn dùng `item` | Đã đổi tên biến lặp bằng `loop_control.loop_var` | Sửa tất cả tham chiếu theo tên mới |
| Thứ tự xử lý mapping làm thay đổi kết quả | Logic phụ thuộc thứ tự dictionary không được quy định rõ | Biến dữ liệu thành list có thứ tự mong muốn; sắp xếp rõ ràng nếu cần |
| Vòng lặp chọn quá nhiều máy | Pattern trong `hosts` hoặc `--limit` không đúng | Dùng `ansible-inventory --graph` và `ansible-playbook --list-hosts` |

### Vì sao không nên mặc định rằng vòng lặp là giao dịch nguyên tử?

Giả sử task tạo ba tài khoản nhưng item thứ ba thất bại vì tên không hợp lệ. Hai tài khoản đầu có thể đã được tạo. Ansible không tự rollback chúng khi lượt thứ ba thất bại. Vì vậy, khi lặp qua dữ liệu ảnh hưởng production, nên:

- Kiểm tra trước **toàn bộ dữ liệu đầu vào** bằng `assert`, nhất là cấu trúc và phạm vi giá trị.
- Dùng module khai báo trạng thái mong muốn, tránh ghép shell command có side effect khó dự đoán.
- Giới hạn host và thử trên một môi trường nhỏ; dùng `--check --diff` ở module hỗ trợ.
- Đọc kết quả từng item, thiết kế cách khắc phục và chạy lại có kiểm soát.

Dữ liệu có mật khẩu/token không nên được log qua `debug` hoặc `loop_control.label`. Sử dụng Ansible Vault hay hệ thống credential phù hợp; nếu cần `no_log: true`, hiểu rằng thông tin chẩn đoán sẽ bị giới hạn.

## 11. Mở rộng: dữ liệu từ lookup, nested list và biến nguồn

### 11.1. `loop` cần dữ liệu dạng list

Một lookup plugin có thể trả giá trị dạng chuỗi theo mặc định. Khi dùng lookup để tạo đầu vào cho vòng lặp, `query(...)` thường thuận tiện vì trả danh sách:

```yaml
- name: Show hosts matched by a group pattern
  ansible.builtin.debug:
    msg: "Inventory host: {{ item }}"
  loop: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
```

Đoạn này chỉ hoạt động có ý nghĩa khi inventory thật có nhóm `web`. Một lựa chọn khác là `lookup(..., wantlist=True)` cho các lookup plugin phù hợp.

### 11.2. Chuyển mapping phức tạp thành list để thêm metadata

Nếu quy trình cần **thứ tự thao tác hoặc nhiều thuộc tính** gắn với mỗi mục, một list of dictionaries rõ ràng hơn mapping đơn:

```yaml
service_steps:
  - name: prepare
    order: 1
    enabled: true
  - name: deploy
    order: 2
    enabled: true
  - name: verify
    order: 3
    enabled: true
```

Duyệt list này bằng `loop: "{{ service_steps }}"`, dùng `item.name` và `item.order`. Không cần `dict2items` vì mỗi phần tử đã là dictionary riêng. Với phụ thuộc thứ tự thực thi phức tạp, tốt hơn là dùng nhiều task có tên rõ nghĩa, handler hoặc role; không nên dùng vòng lặp để thay thế toàn bộ workflow.

### 11.3. Kiểu dữ liệu và nguồn biến tác động trực tiếp tới vòng lặp

Ví dụ khai báo list đúng kiểu:

```yaml
packages:
  - curl
  - git
```

Ví dụ khai báo sai kiểu khi vòng lặp mong đợi list:

```yaml
packages: "curl,git"
```

Truyền giá trị CLI kiểu `-e 'packages=curl,git'` thường tạo chuỗi. Để giữ đúng kiểu YAML, ưu tiên file biến:

```yaml
# packages.yml
packages:
  - curl
  - git
```

Chạy:

```bash
ansible-playbook -i 'localhost,' loops-demo.yml -e @packages.yml
```

Lệnh trên chỉ minh họa cách nạp một list từ `--extra-vars`; playbook `loops-demo.yml` sử dụng `directories` và `service_ports`, vì vậy thêm `packages` đơn lẻ **không thay đổi tác vụ trong ví dụ**. Khi tích hợp vào dự án thật, hãy bảo đảm đúng biến mà loop đang tham chiếu.

## 12. Tự kiểm tra

**1. `loop: "{{ packages }}"` khác `loop: "{{ service_ports | dict2items }}"` ở điểm nào?**  
Trường hợp đầu nhận list trực tiếp và `item` là phần tử của list. Trường hợp sau đổi mapping thành list các object có `key`/`value` trước khi lặp.

**2. Với `service_ports: {api: 8080}`, `item.key` và `item.value` là gì sau `dict2items`?**  
Lần lặp tương ứng có `item.key == 'api'` và `item.value == 8080`.

**3. Với `accounts: [{name: deploy, enabled: true}]`, có phải dùng `dict2items` không?**  
Không. `accounts` đã là list; dùng `loop: "{{ accounts }}"` và `item.name`, `item.enabled`.

**4. Nếu một item có `enabled: false` và task đặt `when: item.enabled`, trạng thái nào thường xuất hiện?**  
Item đó thường bị `skipped`; các item khác vẫn được đánh giá.

**5. `loop_control.label` có giấu secret khỏi kết quả task không?**  
Không. Nó chỉ đổi nhãn item trong output; muốn hạn chế lộ dữ liệu cần kiểm soát log, `no_log` và quản lý bí mật.

**6. Tại sao `register` của một task có loop thường cần truy cập `result.results`?**  
Vì Ansible tổng hợp kết quả mỗi lượt vào list `results`; từng phần tử chứa dữ liệu item và kết quả module.

**7. Vì sao cài nhiều gói không nhất thiết nên dùng `loop`?**  
Một số module package hỗ trợ nhận list tên gói một lần, có thể giảm số lần xử lý.

**8. Nếu item thứ hai lỗi sau khi item thứ nhất đã đổi trạng thái, Ansible có tự hoàn tác không?**  
Không. Vòng lặp không phải giao dịch nguyên tử; phải kiểm tra trạng thái hiện hữu và có kế hoạch khắc phục.

**9. Nếu bạn viết `loop_control.loop_var: service`, phần tử hiện tại tên là gì?**  
Là `service`, không còn mặc định là `item` trong task đó.

**10. Điều gì cần xác nhận trước khi dùng loop chạy trên nhóm production?**  
Nguồn inventory và host pattern, kiểu/giá trị dữ liệu đầu vào, tác động module, quyền cần dùng và phạm vi thay đổi; xem trước bằng `--check --diff` khi được hỗ trợ.

## Tài liệu tham khảo chính thức

- [Loops — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): cú pháp `loop`, `loop_control`, registered variables, truy vấn list và cách xử lý item.
- [ansible.builtin.dict2items filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dict2items_filter.html): chuyển dictionary thành list, `key_name`, `value_name`.
- [Conditionals — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): `when` và kết hợp điều kiện khi lặp.
- [ansible.builtin.file module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): quản lý trạng thái thư mục, quyền và tính idempotent.
- [ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): xác thực đầu vào trước các task thay đổi.
- [Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): thao tác với list, mapping, selectattr.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): xem trước thay đổi và giới hạn của check mode.
