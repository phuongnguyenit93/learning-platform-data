# Truy cập ansible_facts và phân biệt với biến inventory

## Mục tiêu bài học

Khi vận hành nhiều máy bằng Ansible, một playbook có thể cần biết máy đang chạy hệ điều hành gì, phiên bản nào, bao nhiêu bộ nhớ hoặc tên host thực tế để chọn module và sinh cấu hình phù hợp. Các thông tin Ansible **thu thập từ máy đích** được gọi là **facts** và thường được truy cập qua dictionary `ansible_facts`.

Tuy nhiên, Ansible còn có những biến đến từ **inventory**: tên máy do người quản trị đặt, địa chỉ kết nối, nhóm máy, môi trường, cổng ứng dụng và nhiều tham số cấu hình. Nếu nhầm lẫn hai nguồn này, playbook có thể đọc sai hostname, phụ thuộc vào fact chưa được thu thập, hoặc quyết định thay đổi dựa trên thông tin không còn mới.

Sau bài học, bạn có thể:

- Phân biệt **facts**, **inventory variables**, **magic variables** và những biến dùng cho kết nối.
- Thu thập facts qua `gather_facts` hoặc `ansible.builtin.setup`, truy cập theo cú pháp `ansible_facts['key']`.
- So sánh `inventory_hostname`, `ansible_host` và `ansible_facts['hostname']` bằng một ví dụ chạy được trên localhost.
- Dùng facts trong điều kiện `when` và template, kiểm tra biến thiếu, nhận biết ảnh hưởng của cache và quy tắc precedence.
- Đọc dữ liệu của host khác qua `hostvars` khi dữ liệu đã được nạp, rồi dùng facts an toàn trong playbook quản lý nhiều máy.

## 1. Facts và inventory variables là hai nguồn dữ liệu khác nhau

**Facts** mô tả tình trạng hoặc đặc điểm của máy được quản lý tại thời điểm Ansible thu thập: tên máy hệ điều hành, loại hệ điều hành, kiến trúc CPU, thông tin mạng, dung lượng bộ nhớ, phiên bản Python và các dữ liệu hệ thống khác. Với Linux/Unix, Ansible thường dùng `ansible.builtin.setup` để lấy facts. Tập facts thực tế còn tùy hệ điều hành, quyền truy cập và chế độ thu thập.

**Inventory variables** là dữ liệu do nguồn inventory cung cấp, chẳng hạn inventory tĩnh, `group_vars`, `host_vars` hoặc plugin inventory động truy vấn cloud. Chúng thường thể hiện *ý định quản lý* của đội vận hành: host thuộc nhóm nào, kết nối qua đâu, chạy ứng dụng trên cổng nào.

Ví dụ một máy được quản lý có tên inventory `web-prod-a`, địa chỉ SSH `10.10.2.15`, nhưng hostname hệ điều hành thực tế là `ip-10-10-2-15`. Ba giá trị này có thể khác nhau và vẫn hoàn toàn hợp lệ.

| Giá trị | Nguồn / loại | Ví dụ | Dùng để làm gì? |
| --- | --- | --- | --- |
| `inventory_hostname` | Magic variable từ tên host trong inventory | `web-prod-a` | Định danh host trong Ansible và chọn host bằng pattern |
| `ansible_host` | Inventory/connection variable, nếu được khai báo | `10.10.2.15` | Địa chỉ hoặc tên máy để connection plugin kết nối |
| `deployment_env` | Biến tự định nghĩa trong inventory | `production` | Chọn môi trường triển khai |
| `app_port` | Biến tự định nghĩa trong inventory | `8080` | Cấu hình ứng dụng |
| `ansible_facts['hostname']` | Fact thu thập từ máy đích | `ip-10-10-2-15` | Hostname thực tế của hệ điều hành |
| `ansible_facts['os_family']` | Fact thu thập từ máy đích | `Debian` | Chọn tác vụ theo họ hệ điều hành |
| `ansible_facts['distribution']` | Fact thu thập từ máy đích | `Ubuntu` | Phân biệt bản phân phối |
| `groups['web']` | Magic variable biểu diễn nhóm inventory | `['web-prod-a', ...]` | Liệt kê các host thuộc nhóm |

Cần chú ý: `inventory_hostname` là **magic variable** do Ansible tạo từ host trong inventory, không phải một fact được tìm thấy trên máy. Tương tự, `ansible_host` thường là biến điều khiển kết nối; nếu inventory không đặt nó, biến này có thể không được định nghĩa rõ ràng dù Ansible vẫn có thể kết nối bằng tên inventory.

`ansible_facts` **không mặc nhiên có đủ các khóa** khi playbook bắt đầu: nó cần được thu thập, nạp từ cache hoặc trả về bởi module phù hợp. Ngược lại, phần lớn biến inventory đã sẵn sàng từ lúc Ansible nạp inventory.

## 2. Ansible thu thập facts khi nào?

Ở các playbook thông thường, Ansible mặc định thu thập facts trước khi chạy các task của play khi `gather_facts` bật. Cơ chế chung là `ansible.builtin.gather_facts`, thường sử dụng `ansible.builtin.setup` cho các máy Linux/Unix.

```text
Control node
   |
   | 1. Nạp inventory, group_vars, host_vars
   |      inventory_hostname = web-prod-a
   |      ansible_host       = 10.10.2.15
   |      deployment_env     = production
   |
   | 2. Kết nối tới managed node
   |      (SSH / WinRM / plugin phù hợp)
   |
   | 3. Gọi gather_facts / setup
   |      hostname = ip-10-10-2-15
   |      distribution = Ubuntu
   |      os_family = Debian
   |
   | 4. Task đọc cả inventory vars lẫn ansible_facts
   v
Playbook thực thi theo từng host
```

Ví dụ:

```yaml
---
- name: Thu thập dữ liệu máy Linux
  hosts: web
  gather_facts: true

  tasks:
    - name: Xem họ hệ điều hành
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
```

Nếu muốn bỏ qua phần thu thập tự động:

```yaml
---
- name: Không thu thập facts tự động
  hosts: web
  gather_facts: false

  tasks:
    - name: Tên host do inventory đặt vẫn có sẵn
      ansible.builtin.debug:
        var: inventory_hostname
```

Với `gather_facts: false`, những thông tin như `ansible_facts['distribution']` có thể **không có** nếu bạn chưa thu thập hoặc nạp từ cache trước đó. Tuy vậy, các biến inventory như `deployment_env` vẫn có thể sử dụng bình thường. Khi tắt gather để tăng tốc, phải chắc chắn các task sau không ngầm dựa vào facts chưa có.

Một số nền tảng có fact module riêng, chẳng hạn `ansible.windows.setup` cho Windows; phương thức kết nối và tập trường phụ thuộc nền tảng. Với thiết bị mạng, facts thường do các module trong collection theo hãng trả về. Không giả định mọi loại managed node đều có cùng tập facts Linux.

## 3. Thực hành không cần máy từ xa: so sánh ba kiểu hostname

Bài thử này chạy trên máy điều khiển Ansible, phù hợp để quan sát rõ **tên host trong inventory** khác với **hostname hệ điều hành**. Ví dụ dưới đây giả định môi trường Linux/WSL/macOS có Python và Ansible.

Tạo thư mục thực hành và tệp `inventory.ini`:

```ini
[lab]
lab-controller ansible_host=127.0.0.1 ansible_connection=local deployment_env=staging app_port=8080
```

Tạo tệp `inspect-facts.yml`:

```yaml
---
- name: Quan sát inventory vars và facts
  hosts: lab
  gather_facts: true

  vars:
    # Dùng Python chạy Ansible cho module local trên controller
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: So sánh thông tin khai báo và thực tế
      ansible.builtin.debug:
        msg:
          - "Inventory name: {{ inventory_hostname }}"
          - "Connection address: {{ ansible_host }}"
          - "Environment: {{ deployment_env }}"
          - "Application port: {{ app_port }}"
          - "System hostname: {{ ansible_facts['hostname'] }}"
          - "OS family: {{ ansible_facts['os_family'] }}"
          - "Distribution: {{ ansible_facts['distribution'] }}"

    - name: Kiểm tra biến có mặt và mang kiểu hợp lệ
      ansible.builtin.assert:
        that:
          - deployment_env == 'staging'
          - app_port | int == 8080
          - ansible_facts['os_family'] is defined
          - ansible_facts['hostname'] is defined
```

Thực thi:

```bash
ansible-inventory -i inventory.ini --list
ansible-playbook -i inventory.ini inspect-facts.yml --syntax-check
ansible-playbook -i inventory.ini inspect-facts.yml
```

Kết quả đáng quan sát:

- `inventory_hostname` là `lab-controller` do bạn đặt trong `inventory.ini`.
- `ansible_host` là `127.0.0.1` do inventory khai báo.
- `deployment_env=staging` và `app_port=8080` đến từ inventory, không được Ansible phát hiện từ hệ điều hành.
- `ansible_facts['hostname']`, `ansible_facts['os_family']` và `ansible_facts['distribution']` phản ánh **control node** trong bài thử vì bạn dùng `ansible_connection=local`. Chúng thay đổi theo máy thực hành.

Đây là điểm dễ nhầm: dù host trong inventory mang tên `lab-controller`, module `setup` không lấy tên đó làm hostname hệ điều hành. Kết nối `local` thực thi trên controller và trả facts của chính controller.

**Giới hạn của bài thử:** `127.0.0.1` chỉ phù hợp khi thực thi local. Đối với Linux server từ xa, hãy dùng kết nối SSH và địa chỉ thật được cấp quyền. Không đặt `ansible_connection=local` cho máy từ xa rồi kỳ vọng facts của máy đó được thu thập qua mạng.

## 4. Các cách truy cập `ansible_facts`

`ansible_facts` là một dictionary. Hai cách thông dụng:

```yaml
tasks:
  - name: Cách dùng dấu ngoặc vuông
    ansible.builtin.debug:
      msg: "{{ ansible_facts['distribution'] }}"

  - name: Cách dùng dấu chấm
    ansible.builtin.debug:
      msg: "{{ ansible_facts.os_family }}"
```

Dạng ngoặc vuông `ansible_facts['key']` thường rõ ràng hơn, đặc biệt khi tên key trùng một thuộc tính hoặc method của dictionary. Với cấu trúc lồng nhau, tiếp tục truy cập bằng khóa:

```yaml
tasks:
  - name: Xem địa chỉ IPv4 mặc định nếu có
    ansible.builtin.debug:
      msg: >-
        {{ ansible_facts.get('default_ipv4', {}).get('address',
           'Không có thông tin IPv4 mặc định') }}
```

`default_ipv4` có thể vắng trên môi trường thiếu đường đi IPv4, interface tương ứng, quyền thích hợp hoặc khi chỉ thu thập subset. Dùng `get` hoặc `default` giúp playbook xử lý thiếu fact có chủ đích thay vì lỗi `undefined variable`.

Một số fact hay gặp trên máy Linux/Unix:

| Biểu thức Jinja2 | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `ansible_facts['hostname']` | Hostname ngắn từ hệ điều hành | Có thể khác `inventory_hostname` |
| `ansible_facts['fqdn']` | Tên đầy đủ có miền nếu xác định được | Phụ thuộc DNS/cấu hình host |
| `ansible_facts['os_family']` | Họ hệ điều hành như Debian, RedHat | Hữu ích cho `when` |
| `ansible_facts['distribution']` | Bản phân phối như Ubuntu | Không có trên mọi nền tảng |
| `ansible_facts['distribution_major_version']` | Phiên bản chính của bản phân phối | Kiểm tra trước khi so sánh |
| `ansible_facts['architecture']` | Kiến trúc máy | Không phải một kiểu duy nhất trên mọi nền tảng |
| `ansible_facts['pkg_mgr']` | Trình quản lý gói được phát hiện | Chỉ dùng khi fact có sẵn |
| `ansible_facts['default_ipv4']['address']` | IP IPv4 mặc định được phát hiện | Không thay thế mặc định cho `ansible_host` |
| `ansible_facts['python']['executable']` | Python trên máy mà setup đang sử dụng/phát hiện | Phân biệt với `ansible_playbook_python` ở control node |

Tập khóa có thể thay đổi theo hệ điều hành, phiên bản `ansible-core`, subset được thu thập và trạng thái thực tế của máy. Luôn kiểm tra kết quả thật thay vì coi mọi khóa trong bảng đều bắt buộc xuất hiện.

### Cách viết cũ và cơ chế fact injection

Trước đây, bạn thường thấy:

```jinja2
{{ ansible_distribution }}
{{ ansible_os_family }}
{{ ansible_hostname }}
```

Đây là các biến fact được **đưa thêm vào namespace cấp cao nhất** khi cấu hình `INJECT_FACTS_AS_VARS` bật. Trong dictionary `ansible_facts`, tiền tố `ansible_` thường được bỏ đi, nên cách viết tương ứng là:

```jinja2
{{ ansible_facts['distribution'] }}
{{ ansible_facts['os_family'] }}
{{ ansible_facts['hostname'] }}
```

Cơ chế injection có thể bị tắt bằng `inject_facts_as_vars = False` trong `ansible.cfg` hoặc biến môi trường tương ứng. Tài liệu phát hành Ansible hiện đại cũng đã cảnh báo về việc dùng tên fact được injection. **Nên ưu tiên `ansible_facts[...]` trong mã mới**, vừa thể hiện rõ nguồn dữ liệu vừa giảm phụ thuộc vào cơ chế tương thích có thể thay đổi.

Phân biệt kỹ: `ansible_host` và `ansible_hostname` trông gần giống nhau nhưng **không đồng nghĩa**. `ansible_host` là biến kết nối từ inventory; còn `ansible_hostname` là cách truy cập fact hostname được injection khi tính năng còn bật.

## 5. Thu thập chọn lọc bằng `ansible.builtin.setup`

Khi muốn biết Ansible đã thu được dữ liệu gì trên một host Linux, có thể gọi module `setup` trực tiếp thay vì chạy playbook lớn:

```bash
# Xem facts (có thể chứa nhiều metadata về máy)
ansible -i inventory.ini lab -m ansible.builtin.setup

# Chỉ hiển thị trường distribution trong kết quả
ansible -i inventory.ini lab -m ansible.builtin.setup -a 'filter=ansible_distribution'

# Chỉ thu thập tập tối thiểu thay vì tất cả subsets
ansible -i inventory.ini lab -m ansible.builtin.setup -a 'gather_subset=!all'
```

`filter` làm hẹp **những key trả về** từ `setup`, không bảo đảm quá trình thu thập phía máy đích đã giảm toàn bộ chi phí. `gather_subset` mới là cơ chế chọn phần dữ liệu cần thu thập. Các tên subset hợp lệ được liệt kê trong tài liệu plugin `ansible.builtin.setup` của phiên bản đang dùng.

Khi play không tự thu thập facts, có thể gọi `setup` bằng một task. Ví dụ tệp `partial-facts.yml` dùng lại inventory lab:

```yaml
---
- name: Nạp facts khi cần
  hosts: lab
  gather_facts: false

  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Thu thập facts về bản phân phối
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution

    - name: Dùng fact mới được thu thập
      ansible.builtin.debug:
        msg: "Distribution: {{ ansible_facts['distribution'] }}"
```

Chạy:

```bash
ansible-playbook -i inventory.ini partial-facts.yml
```

Nếu muốn bỏ cả việc thu thập tập tối thiểu, cấu hình `'!all'` và `'!min'` rồi bổ sung subset mong muốn như ví dụ. Tuy nhiên, không phải mọi subset trên mọi hệ điều hành đều trả về những key bạn kỳ vọng; kiểm tra qua `ansible-doc ansible.builtin.setup` và log thực tế.

Một số playbook dùng:

```yaml
gather_facts: true
gather_subset:
  - '!all'
  - network
```

Khai báo này đặt **gather_subset ở cấp play**, giúp điều chỉnh tập facts thu thập tự động. Cách này có thể giảm chi phí trên hệ thống lớn khi chỉ cần một phần metadata. Hãy kiểm tra tính tương thích của module và hệ điều hành trước khi tối ưu.

## 6. Dùng facts trong điều kiện và cấu hình nhiều máy

Ví dụ bạn muốn cài gói ở Linux nhưng hệ Debian/Ubuntu và RedHat có tên module hoặc phương thức quản lý gói khác nhau. `ansible_facts['os_family']` cho phép lựa chọn task có điều kiện:

```yaml
---
- name: Chọn module theo hệ điều hành
  hosts: linux
  gather_facts: true
  become: true

  tasks:
    - name: Cài curl trên họ Debian
      ansible.builtin.apt:
        name: curl
        state: present
        update_cache: false
      when: ansible_facts['os_family'] == 'Debian'

    - name: Cài curl trên họ RedHat
      ansible.builtin.dnf:
        name: curl
        state: present
      when: ansible_facts['os_family'] == 'RedHat'
```

Ví dụ nhằm minh họa cách đọc fact trong `when`. Nó chỉ thích hợp khi inventory `linux` gồm những máy thuộc họ hệ điều hành đã xét, có Python và tài khoản được cấp quyền nâng quyền. Với nền tảng khác, không tác vụ nào trong hai task trên được chọn; khi xây dựng playbook vận hành thật, nên có bước assert hoặc xử lý trường hợp chưa hỗ trợ.

Một ví dụ chỉ đọc, phù hợp để kiểm tra trước khi thay đổi:

```yaml
---
- name: Xác minh môi trường trước triển khai
  hosts: linux
  gather_facts: true

  tasks:
    - name: Kiểm tra OS thuộc phạm vi hỗ trợ
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: Máy đích sử dụng họ OS chưa được playbook hỗ trợ

    - name: Hiển thị nền tảng và môi trường
      ansible.builtin.debug:
        msg: >-
          Host={{ inventory_hostname }},
          Env={{ deployment_env | default('chưa khai báo') }},
          OS={{ ansible_facts['distribution'] }},
          Family={{ ansible_facts['os_family'] }}
```

Biến `deployment_env` xuất phát từ inventory trong ví dụ này; `distribution` và `os_family` là facts. Một task có thể sử dụng cả hai để quyết định hành vi, nhưng nên giữ **biến thể hiện ý định triển khai** và **fact thể hiện trạng thái máy** tách biệt về tên gọi và trách nhiệm.

Với tác vụ thật, chạy `--syntax-check` và đánh giá `--check --diff` khi module hỗ trợ trước khi triển khai; kiểm tra host pattern và phạm vi `--limit` để tránh ảnh hưởng nhầm máy. Không suy rằng mọi module sẽ mô phỏng thay đổi đầy đủ trong check mode.

## 7. Vì sao `ansible-inventory --host` không thay thế được `setup`?

Hai lệnh này trả lời hai câu hỏi khác nhau:

```bash
# Ansible nghĩ host này là ai theo nguồn inventory?
ansible-inventory -i inventory.ini --host lab-controller

# Máy mà connection plugin đang nhắm tới thực tế cung cấp fact gì?
ansible -i inventory.ini lab-controller -m ansible.builtin.setup
```

| Lệnh | Nguồn dữ liệu chủ yếu | Có kết nối đến máy đích để thu thập hệ điều hành? |
| --- | --- | --- |
| `ansible-inventory --host` | Inventory, `group_vars`, `host_vars` và plugin inventory | Thông thường **không**: chỉ phân giải dữ liệu inventory |
| `ansible -m ansible.builtin.setup` | Module được thực thi trên host qua connection plugin | **Có**: thu thập facts của máy đích, hoặc máy controller nếu dùng `local` |
| Playbook với `gather_facts: true` | Inventory + facts được thu thập trước task | **Có**, cho các host trong play theo cấu hình |
| Playbook với `gather_facts: false` | Inventory và các nguồn đã có khác | Không tự chạy gather, trừ khi task khác chủ động làm |

**Ví dụ xung đột thông tin:** inventory khai báo `ansible_host=10.10.2.15` nhưng hệ điều hành tự báo IP mặc định `10.10.3.22`. Hai địa chỉ có thể ứng với interface quản trị và interface egress khác nhau. Đừng tự động ghi đè `ansible_host` bằng `ansible_facts['default_ipv4']['address']`; cần xác nhận **địa chỉ nào thực sự dùng để quản trị** và topology mạng trước.

Một trường hợp khác: inventory `deployment_env=production` dù fact hostname chứa chữ `staging`. Việc chọn môi trường triển khai cần dựa trên **nguồn có thẩm quyền, quy ước đặt tên và phê duyệt**, không suy đoán từ một chuỗi hostname.

## 8. Thứ tự ưu tiên: fact có thể ghi đè biến inventory không?

Ansible áp dụng **variable precedence** cho các biến cùng tên. Trong thứ tự mặc định được tài liệu mô tả, **host facts và cached set_facts** có mức ưu tiên cao hơn các host/group vars thông thường từ inventory, nhưng thấp hơn play vars và một số nguồn khác; `--extra-vars` có mức ưu tiên rất cao.

Sơ đồ rút gọn từ ưu tiên thấp lên cao (không thay thế bảng đầy đủ của Ansible):

```text
group vars trong inventory
           ↓
host vars trong inventory
           ↓
host facts / cached set_facts
           ↓
play vars
           ↓
task vars và các nguồn cao hơn
           ↓
--extra-vars (-e)
```

Tuy nhiên, **đừng cố tình đặt biến inventory trùng key dành riêng cho facts** rồi dựa vào precedence để quyết định. Ví dụ, khai báo `ansible_facts` trực tiếp trong inventory để giả làm fact của hệ điều hành sẽ khiến dữ liệu khó kiểm soát và dễ xung đột với nội dung thu thập thật. Hãy đặt tên riêng cho dữ liệu do người vận hành quy định như `desired_os_family`, `deployment_env`, `app_port`.

Một số điểm cần phân biệt:

- **Facts thu thập:** phản ánh thông tin quan sát được từ máy tại lần thu thập; chúng không phải nguồn cấu hình mong muốn.
- **Inventory vars:** diễn tả cấu hình mà đội vận hành gán cho host hoặc nhóm; dùng tên rõ nghĩa.
- **`set_fact`:** tạo biến gắn với host khi task chạy; nó không tự động kiểm tra OS. Với `cacheable: true` và fact cache, giá trị được lưu sang lượt chạy sau nhưng precedence có thể khác so với cùng lượt chạy.
- **`register`:** biến kết quả thực thi module, thường có trường `stdout`, `rc`, `changed`... tùy module; khác với facts do `setup` trả về.

Khi một biến cho ra giá trị bất ngờ, hãy kiểm tra từng nguồn có thể tạo ra tên đó. Lệnh `ansible-inventory --host` giúp thấy inventory vars, còn `debug` chạy trong đúng ngữ cảnh task giúp thấy giá trị sau khi áp dụng precedence. Không in secrets trong log chẩn đoán.

## 9. Đọc facts của host khác bằng `hostvars`

`hostvars` là magic variable dạng dictionary để truy cập các biến gắn với host được Ansible biết đến. Nó hữu ích khi cấu hình webserver cần địa chỉ máy database, hoặc khi cấu hình load balancer dựa trên nhóm host ứng dụng.

Giả sử inventory có:

```ini
[web]
web01 ansible_host=192.0.2.11 deployment_env=staging
web02 ansible_host=192.0.2.12 deployment_env=staging

[database]
db01 ansible_host=192.0.2.21 deployment_env=staging
```

Trong ngữ cảnh playbook, có thể đọc một biến inventory từ host khác:

```yaml
- name: Xem IP kết nối đã khai báo cho database
  ansible.builtin.debug:
    msg: "{{ hostvars['db01']['ansible_host'] }}"
```

Để đọc **fact** của `db01` từ task ở `web01`:

```yaml
- name: Xem OS database nếu đã có facts
  ansible.builtin.debug:
    msg: >-
      {{ (hostvars['db01']['ansible_facts'] | default({})).get(
           'distribution', 'Chưa thu thập facts của db01') }}
```

Việc host `db01` có trong inventory **không đảm bảo** facts của nó đã được thu thập. Cần chạy play gather trên nhóm database trước khi đọc từ nhóm web, dùng fact cache hợp lệ, hoặc chủ động gather với cơ chế delegation được thiết kế đúng.

Ví dụ tổ chức thứ tự:

```yaml
---
- name: Thu thập thông tin database trước
  hosts: database
  gather_facts: true
  tasks:
    - name: Ghi nhận OS database
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ ansible_facts['os_family'] }}"

- name: Webservers dùng thông tin database
  hosts: web
  gather_facts: false
  tasks:
    - name: Xem distribution của database
      ansible.builtin.debug:
        msg: "{{ hostvars['db01']['ansible_facts']['distribution'] }}"
```

Ví dụ hai play yêu cầu tất cả host liên quan kết nối và gather thành công; nếu máy database unreachable, fact có thể thiếu, nên playbook production cần xử lý điều kiện và lỗi phù hợp. Hãy tránh đọc một fact của host khác **trước khi host đó được gather** chỉ vì nó nằm trong inventory.

## 10. Fact cache, độ mới của dữ liệu và rủi ro vận hành

Theo mặc định, những facts vừa thu thập được giữ trong ngữ cảnh lượt chạy Ansible. Nếu muốn dùng lại ở lượt chạy khác, Ansible có thể lưu facts qua **fact cache plugin** được cấu hình. Caching giúp giảm thời gian gather trên nhiều máy nhưng tạo ra khả năng dữ liệu đã cũ.

Ví dụ cấu hình thử nghiệm `ansible.cfg`:

```ini
[defaults]
fact_caching = jsonfile
fact_caching_connection = ./.cache/ansible_facts
fact_caching_timeout = 1800
```

Đây là ví dụ của cache local trong dự án lab. Thư mục cache cần được tạo và bảo vệ quyền truy cập phù hợp. Không commit cache facts vào Git: output có thể chứa địa chỉ nội bộ, metadata hệ thống và các thông tin hạ tầng nhạy cảm. Trong CI nhiều runner hoặc nhiều controller, chiến lược cache phải phù hợp với cách runner lưu dữ liệu và với tuổi thọ tài nguyên.

| Tình huống | Hậu quả nếu dùng fact cache cũ | Hướng xử lý |
| --- | --- | --- |
| VM vừa đổi hệ điều hành/được thay thế | Dữ liệu OS cũ khiến task chọn sai module | Gather lại facts trước khi quyết định nhạy cảm |
| Máy đổi IP/interface | Fact network có thể không phản ánh topology mới | Kiểm chứng kết nối/inventory và gather lại phần mạng |
| Dùng cached hostname của VM đã bị tái tạo | Hostname hoặc metadata cũ có thể gắn với tài nguyên khác | Ràng buộc định danh host và thời hạn cache có chủ đích |
| Hàng nghìn host gather mỗi lần chạy | Thời gian và tải SSH/API cao | Chọn subset cần thiết và TTL có kiểm soát |

**Inventory động và fact cache là hai cơ chế riêng:** inventory plugin cloud tra cứu danh sách VM, tags, IP quản trị; fact cache lưu thông tin host đã được Ansible thu thập. Làm mới inventory không đồng nghĩa facts của host đều được gather lại. Khi quyết định triển khai quan trọng, kiểm tra đồng thời **nguồn inventory** và **độ mới của facts**.

Facts có thể chứa metadata nhạy cảm; không đưa toàn bộ `ansible_facts` vào log công khai. Khi một task làm việc với secrets, dùng Vault/secret manager và cấu hình `no_log` thích hợp; `no_log` không tự mã hóa file cache.

## 11. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| `'dict object' has no attribute 'distribution'` | `gather_facts: false`, setup chưa chạy, subset không có hoặc fact vắng | Kiểm tra gather, gọi `setup`, dùng `is defined`/`default` khi fact tùy chọn |
| `inventory_hostname` đúng nhưng `ansible_facts['hostname']` khác | Alias inventory khác hostname hệ điều hành | Xác nhận đây là hai nguồn khác nhau; không tự sửa inventory theo fact |
| `ansible_host` không được định nghĩa | Inventory không đặt biến này | Dùng `inventory_hostname` hoặc `ansible_host | default(inventory_hostname)` theo mục đích |
| `ansible_distribution` không còn hoạt động | Fact injection bị tắt hoặc thay đổi theo phiên bản | Dùng `ansible_facts['distribution']` |
| `ansible-inventory --host` không hiện facts mới | Lệnh không chạy `setup` để khám phá OS | Gọi `ansible -m ansible.builtin.setup` hoặc chạy play có gather |
| Fact network `default_ipv4` thiếu | Không có giao diện/route phù hợp hoặc subset bị giới hạn | Xem dữ liệu `setup` thật, kiểm tra thiếu key trước khi truy cập |
| Facts của `db01` không có khi task chạy ở `web01` | Facts host khác chưa được gather/cached | Gather theo thứ tự play hoặc dùng cache có kiểm soát |
| Cùng host hiển thị OS khác ở hai lần chạy | Máy thay đổi, cache cũ hoặc play thu thập subset khác | Soát TTL, thời điểm gather, phiên bản Ansible và môi trường đích |
| Setup thất bại dù SSH thành công | Python trên Linux đích thiếu/không phù hợp, quyền hoặc module lỗi | Kiểm tra interpreter trên host, có thể dùng `raw` để chẩn đoán |
| `gather_facts: true` làm play chậm | Thu thập tất cả facts trên nhiều máy hoặc mạng chậm | Giảm subset và đánh giá cache/timeout phù hợp |

**Quy trình gỡ lỗi gợi ý:**

```bash
# 1. Nguồn host và connection vars từ inventory
ansible-inventory -i inventory.ini --host lab-controller

# 2. Thu thập facts của host thử nghiệm
ansible -i inventory.ini lab-controller -m ansible.builtin.setup

# 3. Xem riêng distribution
ansible -i inventory.ini lab-controller -m ansible.builtin.setup -a 'filter=ansible_distribution'

# 4. Chạy playbook chỉ đọc trên local để kiểm tra phạm vi biến
ansible-playbook -i inventory.ini inspect-facts.yml -vv
```

Khi gặp lỗi, xác định lần lượt: **inventory có chọn đúng host chưa → connection plugin có chạy trên đúng máy không → gather facts có thành công không → khóa fact cần dùng có tồn tại không → dữ liệu có còn mới không**.

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Phần A: chạy trên localhost

1. Tạo `inventory.ini` và `inspect-facts.yml` như phần 3, chạy để ghi lại ba giá trị `inventory_hostname`, `ansible_host`, `ansible_facts['hostname']`.
2. Đổi alias inventory thành `test-alias` nhưng giữ `ansible_host=127.0.0.1` và `ansible_connection=local`. Giá trị nào thay đổi? Giá trị nào tiếp tục phản ánh hệ điều hành controller?
3. Đặt `gather_facts: false` trong một lượt chạy **mới**, bỏ task thu thập. Thử in `ansible_facts['distribution'] | default('chưa có fact')` và giải thích kết quả nếu có hoặc không có cache.
4. Sử dụng `ansible.builtin.setup` với `gather_subset` để lấy subset cần thiết, sau đó dùng `ansible.builtin.assert` kiểm tra fact đã có.
5. Tắt cơ chế fact injection (trong môi trường lab được phép) và chứng minh cú pháp `ansible_facts['distribution']` vẫn truy cập dữ liệu, còn tên legacy `ansible_distribution` có thể không có.

### Phần B: khi có máy Linux thử nghiệm được cấp quyền

1. Tạo hai host inventory `web01` và `web02` với biến `deployment_env=staging`; kiểm tra qua `ansible-inventory --host`.
2. Gather facts, lập bảng so sánh `inventory_hostname` với `ansible_facts['hostname']`, `ansible_facts['os_family']` và `ansible_facts['distribution']`.
3. Viết task `assert` chỉ cho phép host có hệ điều hành thuộc tập bạn hỗ trợ trước khi chạy module thay đổi.
4. Tạo một play thu thập facts từ `web02` trước, rồi dùng `hostvars['web02']['ansible_facts']` trong task chạy trên `web01`; ghi lại điều gì xảy ra nếu bỏ bước gather.
5. Giải thích vì sao fact cache còn hạn không có nghĩa địa chỉ `ansible_host` từ dynamic inventory luôn đúng, và ngược lại.

**Tiêu chí hoàn thành:** bạn giải thích được nguồn của từng biến, truy cập facts qua `ansible_facts[...]`, xác định đúng hệ điều hành/host trong ngữ cảnh thực thi, biết xử lý fact chưa thu thập và sử dụng thông tin được kiểm chứng trước khi tự động hóa cấu hình trên nhiều máy.

## Tài liệu tham khảo

- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html): facts, `hostvars` và `inventory_hostname`.
- [Ansible — ansible.builtin.setup](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html): cách gather facts, `gather_subset` và `filter`.
- [Ansible — ansible.builtin.gather_facts](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/gather_facts_module.html): fact modules và cơ chế thu thập.
- [Ansible — Special Variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html): phân biệt magic variables, facts và connection variables.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): phạm vi và mức ưu tiên biến.
- [Ansible — Configuration Settings: INJECT_FACTS_AS_VARS](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): kiểm soát fact injection.
- [Ansible — Fact Caching](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html#caching-facts): cơ chế cache và tuổi thọ facts.
