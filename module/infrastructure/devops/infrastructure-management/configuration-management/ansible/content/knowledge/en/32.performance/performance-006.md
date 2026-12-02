# Giới hạn dữ liệu lookup, hostvars và xử lý Jinja lớn

Trong Ansible, biến Jinja2 và lookup giúp playbook linh hoạt: lấy file trên control node, chọn danh sách host từ inventory, kết hợp thông tin từ các nhóm và render cấu hình theo từng môi trường. Nhưng khi inventory tăng lên vài trăm hoặc vài nghìn máy, một biểu thức ngắn như **hostvars | to_nice_json** hoặc **lookup('file', 'big-data.json') | from_json** có thể khiến quá trình chạy chậm, tăng bộ nhớ trên control node và tạo log khổng lồ.

Điểm quan trọng không phải chỉ là tăng **forks** hay mua thêm RAM. Phần lớn vấn đề xuất phát từ **đọc nhiều dữ liệu hơn mức cần thiết**, **tính lại cùng biểu thức trên từng host** và **lưu các kết quả trung gian lớn vào biến**.

Bài học thuộc chương **Hiệu năng** trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Chủ đề liên hệ inventory, kết nối, playbook, module, Jinja2, roles, collections, Vault và các bước kiểm tra trước khi áp dụng cấu hình để vận hành nhiều máy nhất quán.

Sau bài học, bạn có thể:

1. Xác định lookup, **hostvars**, facts, loop và template đang tiêu tốn tài nguyên ở đâu.
2. Chọn đúng dữ liệu cần lấy và **giới hạn kích thước từ nguồn**, thay vì tải toàn bộ rồi mới lọc.
3. Tránh duyệt tất cả hostvars hoặc parse JSON/YAML lớn lặp lại trên từng host.
4. Thiết kế playbook đọc dữ liệu một lần theo phạm vi phù hợp, chia nhóm có kiểm soát và render Jinja2 với đầu vào nhỏ.
5. Đo thời gian, bộ nhớ, số host và kết quả kiểm tra trước/sau tối ưu mà không làm lộ dữ liệu bí mật.

## 1. Mô hình chi phí khi Ansible xử lý dữ liệu

Khi một playbook chạy, bạn cần phân biệt ba vị trí:

| Vị trí | Công việc liên quan | Rủi ro hiệu năng |
| --- | --- | --- |
| **Control node / Execution Environment** | Phân tích inventory, resolve biến, chạy Jinja2, lookup, callback, lưu kết quả task | CPU/RAM tăng vì render dữ liệu hoặc giữ result quá lớn |
| **Managed node** | Chạy module từ xa, thu facts, đọc file hoặc trả kết quả | I/O, CPU, bộ nhớ trên host và lượng dữ liệu truyền về |
| **Mạng/API** | SSH/WinRM, lookup vào dịch vụ ngoài, cloud API | Độ trễ, rate limit, payload hoặc retry lớn |

Ví dụ với 500 host:

- Mỗi host đọc một file JSON 10 MB ở control node và parse lại: khối lượng parse tiềm năng có thể tương đương nhiều gigabyte dữ liệu được xử lý qua các lần.
- Mỗi host duyệt toàn bộ 500 hostvars: có thể có khoảng **500 × 500 = 250.000 lượt truy cập** vào dữ liệu của host khác.
- Mỗi task đăng ký một response lớn rồi giữ trong **register**: RAM và callback output có thể tăng dù task không ghi thay đổi nào.
- Mỗi host dùng **slurp** với file lớn: nội dung được chuyển thành chuỗi base64, làm tăng kích thước dữ liệu cần giữ và truyền.

Các con số trên minh họa **khối lượng công việc logic**, không phải phép đo RAM thực tế: Ansible có cơ chế đánh giá biến, process và cache phụ thuộc phiên bản, plugin, strategy, forks và loại task. Vì vậy, nên **đo trước khi kết luận nguyên nhân**.

### Một biểu thức Jinja ngắn vẫn có thể đắt

~~~jinja2
{{ hostvars | to_nice_json }}
~~~

Biểu thức này cố biến tập biến của nhiều host thành chuỗi JSON lớn. Việc đọc/resolve biến có thể kéo theo dữ liệu facts, inventory và các nguồn biến liên quan; quá trình stringify tạo thêm chuỗi để giữ hoặc in. Nó còn có thể làm lộ token, password và dữ liệu nội bộ nếu xuất trong debug/log.

**Không bao giờ dùng dump toàn bộ hostvars làm phương pháp chẩn đoán mặc định trên production.** Thay vào đó, chọn một số trường không nhạy cảm và đúng host cần kiểm tra.

## 2. Lookup chạy ở đâu và vì sao dữ liệu có thể bị nạp lặp

**Lookup plugins** của Ansible thường được thực thi **ở phía control node** trong quá trình đánh giá template/biến. Chẳng hạn:

~~~yaml
- name: Đọc một file cục bộ bằng lookup
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', 'data/sample.txt') }}"
~~~

**ansible.builtin.file** lấy nội dung file ở môi trường chạy Ansible, **không phải file cùng đường dẫn trên managed node**. Nếu task trên được chạy cho hàng trăm host, biểu thức có thể được đánh giá trong từng ngữ cảnh host/task.

Hành vi thực tế phụ thuộc cách biến được tham chiếu, tính lazy evaluation, lookup plugin và cache. Do đó, **không giả định chỉ khai báo một biến trong vars sẽ tự khiến lookup được tính đúng một lần**.

### Các lookup thường gặp

| Lookup/query | Dữ liệu nhận về | Điều cần chú ý |
| --- | --- | --- |
| **ansible.builtin.file** | Nội dung một file local | File lớn sẽ thành chuỗi trong template/biến |
| **ansible.builtin.fileglob** | Danh sách file khớp pattern local | Pattern rộng có thể tạo danh sách rất dài |
| **ansible.builtin.env** | Giá trị biến môi trường của controller | Không dùng debug để in secret |
| **ansible.builtin.template** | Chuỗi đã render từ template local | Render nội dung lớn trong biểu thức có thể tạo chuỗi lớn |
| Plugin API bên ngoài | Response từ dịch vụ ngoài | Rate limit, cache, phân trang, thời gian chờ |
| **query(...)** | Kết quả dạng list theo giao diện query | List vẫn có thể rất lớn nếu nguồn không được giới hạn |

**lookup** thường trả chuỗi theo giao diện của plugin; **query** phù hợp khi cần list, tương đương việc gọi lookup với **wantlist=True** trong nhiều trường hợp. Sự khác biệt kiểu trả về **không làm lượng dữ liệu tự giảm**.

### Ví dụ tránh pattern quá rộng

~~~yaml
- name: Liệt kê chỉ file YAML của một nhóm nhỏ
  ansible.builtin.debug:
    msg: >-
      {{
        query(
          'ansible.builtin.fileglob',
          playbook_dir ~ '/data/approved/*.yml'
        ) | length
      }}
~~~

Ví dụ chỉ in **số lượng file khớp** để tránh log tên tất cả file. Tuy nhiên, bản thân fileglob vẫn phải tìm các file phù hợp; **| length** chỉ giảm output, **không biến một tìm kiếm rộng thành tìm kiếm rẻ**.

Đối với hàng triệu entry, ưu tiên danh mục đã lọc hoặc nguồn có **phân trang và giới hạn thực**, thay vì mở rộng glob rồi cắt list tại bước cuối.

## 3. Giới hạn dữ liệu ngay ở nguồn thay vì chỉ cắt ở Jinja

Có hai cách rất khác nhau:

~~~jinja2
{# Cách 1: lấy toàn bộ rồi cắt 100 bản ghi #}
{{ big_result[:100] }}
~~~

~~~text
Cách 2: yêu cầu chính nguồn dữ liệu trả tối đa 100 bản ghi
- API: đặt page_size/limit theo khả năng của API
- Database: lọc/giới hạn tại truy vấn đã được kiểm soát
- Inventory: chọn nhóm host thực sự cần thiết
- File: chuẩn bị file subset trước khi đưa vào playbook
~~~

**Cách 1** có thể giảm chi phí của những bước xử lý tiếp theo, nhưng **không giảm dữ liệu đã được lookup nạp vào bộ nhớ**. **Cách 2** mới có khả năng giảm payload, I/O, parse và số phần tử truyền giữa các bước.

| Mục tiêu | Cách yếu | Cách ưu tiên |
| --- | --- | --- |
| Lấy 20 host canary | Duyệt toàn bộ hostvars rồi chọn 20 | Truy cập trực tiếp **groups['canary']** |
| 100 dòng từ API lớn | Nhận toàn bộ JSON rồi **[:100]** | Dùng API filter/page size/cursor |
| Một tập cấu hình cho vùng A | Parse file toàn doanh nghiệp trên mỗi host | Chuẩn bị dataset theo vùng ở nguồn |
| Kiểm tra file lớn | **lookup('file')** rồi đếm ký tự | Dùng **stat** kiểm tra kích thước trước |
| Cần metadata của file remote | **slurp** toàn bộ file | **ansible.builtin.stat** |
| Cần lưu một file remote làm bằng chứng | **slurp** rồi giữ base64 trong register | Cân nhắc **ansible.builtin.fetch** về nơi lưu được bảo vệ |

### Vấn đề về kiểu dữ liệu và số lượng

Khi dùng filter **selectattr**, **map**, **rejectattr**, **sort**, **unique**, **list**, **from_json**, **from_yaml** hoặc **to_nice_json**, cần biết các bước nào tạo ra list/chuỗi mới và số phần tử đi qua chúng. **| list** thường là bước materialize toàn bộ iterator đã lọc; **| sort** cần đủ dữ liệu để sắp xếp.

Không phải lúc nào filter cũng nguy hiểm. Với 10–50 item, biểu thức rõ ràng còn tốt hơn một công cụ tiền xử lý phức tạp. Hãy tối ưu theo **quy mô và phép đo**.

## 4. Hostvars: dùng theo phạm vi, không dump cả inventory

**hostvars** cho phép truy cập các biến của host khác theo tên từ inventory:

~~~yaml
- name: In địa chỉ quản trị của một host cụ thể
  ansible.builtin.debug:
    msg: >-
      {{
        hostvars['app-canary-01'].get(
          'ansible_host', 'app-canary-01'
        )
      }}
~~~

Phép truy cập trực tiếp **một host/một key** khác hoàn toàn với duyệt/serialize toàn bộ hostvars. Những khóa khác có thể chứa facts, output đã đăng ký hoặc dữ liệu nhạy cảm.

### Anti-pattern: vòng lặp toàn bộ host cho mỗi host

~~~yaml
- name: KHÔNG khuyến nghị trên inventory lớn
  ansible.builtin.debug:
    msg: >-
      {{
        groups['all']
        | map('extract', hostvars, 'ansible_host')
        | list
      }}
~~~

Nếu task chạy trên toàn bộ 500 host, mỗi host có thể xây lại danh sách dài 500 phần tử. Ngoài tốn công và output, biểu thức giả định **mọi host có ansible_host**; nếu một host dùng **inventory_hostname** làm đích kết nối, biểu thức có thể lỗi do thiếu key.

### Tốt hơn: chọn nhóm cần thiết và chỉ key được dùng

~~~yaml
# inventory có nhóm app_canary gồm một số host nhỏ
- name: Xem địa chỉ của các host canary
  ansible.builtin.debug:
    msg: >-
      {{
        hostvars[item].get('ansible_host', item)
      }}
  loop: "{{ groups.get('app_canary', []) }}"
  loop_control:
    label: "{{ item }}"
~~~

Task này vẫn chạy theo mỗi host của play nếu không giới hạn phạm vi. Nếu chỉ cần in **một báo cáo**, hãy đưa nó vào một play riêng với **hosts: localhost** hoặc một bước controller-side phù hợp.

~~~yaml
---
- name: Tạo báo cáo canary một lần ở control node
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Liệt kê địa chỉ canary trong inventory
      ansible.builtin.debug:
        msg: >-
          {{
            hostvars[item].get('ansible_host', item)
          }}
      loop: "{{ groups.get('app_canary', []) }}"
      loop_control:
        label: "{{ item }}"
~~~

**hosts: localhost** đảm bảo vòng lặp chỉ được thực hiện trong play một-host, không bị lặp trên mỗi managed host. Nếu muốn truy cập hostvars của các host inventory trong play này, cần chạy với đúng inventory:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml report-canary.yml
~~~

**Đừng sử dụng ví dụ này để in mật khẩu, toàn bộ hostvars hoặc facts có dữ liệu cá nhân.**

## 5. Quy tắc đánh giá độ phức tạp của Jinja khi lặp host

Một cách hình dung:

- **H**: số host đang chạy play.
- **N**: số host được duyệt để tổng hợp.
- **M**: số mục trong một file/API response hoặc list.
- **C**: chi phí render/parse mỗi mục.

Nếu mỗi host chạy phép xử lý trên **toàn bộ N host** và **M item**, khối lượng công việc có thể gần **H × N × M × C**. Nếu biểu thức còn gọi API lookup trong vòng lặp, chi phí mạng/rate limit có thể nhân lên tương ứng.

Ví dụ không nên dùng cho template lớn:

~~~jinja2
{# Trên mỗi host của nhóm app, lại duyệt mọi host #}
{% for host in groups['all'] %}
  {% for key, value in hostvars[host].items() %}
    # {{ host }}:{{ key }}={{ value }}
  {% endfor %}
{% endfor %}
~~~

Đoạn trên còn có nguy cơ **rò bí mật**. Chỉ cần một template cấu hình của mỗi host, việc serialize toàn bộ inventory nhiều lần là không cần thiết.

### Ưu tiên dữ liệu nhỏ, đúng cấp

1. **Một host:** dùng biến của chính host, không thông qua hostvars nếu không cần.
2. **Một nhóm:** dùng **groups.get('app_canary', [])** hay nhóm theo region/role.
3. **Một báo cáo toàn hệ thống:** chạy trên controller trong play riêng, không lặp lại theo tất cả host.
4. **Dữ liệu dùng chung:** chuẩn bị một lần cho từng môi trường/nhóm và đưa vào task render dưới dạng list đã giới hạn.
5. **Dữ liệu cực lớn:** xử lý bằng hệ thống chuyên dụng hoặc API có filter/pagination, trả về manifest/summary đủ dùng.

Tránh cấu trúc **loop trong loop qua tất cả host** nếu chỉ cần mỗi host nhìn thấy vài upstream hoặc một vài thuộc tính cấu hình.

## 6. Ví dụ an toàn: kiểm tra kích thước trước khi parse JSON

Giả sử nhóm vận hành cung cấp file nhỏ **data/approved-backends.json** chứa danh sách backend đã được phê duyệt. Chỉ 50 backend trở xuống được phép đi vào template. Mục tiêu là:

- Đọc **metadata file** trước khi đọc nội dung.
- Từ chối file vượt ngưỡng thay vì nạp vào bộ nhớ vô điều kiện.
- Parse ở một play chạy trên **localhost**, không phải lặp lại theo host đích.
- Kiểm tra số lượng item và schema cơ bản.
- Chỉ sau đó mới render cấu hình lên managed host.

Cấu trúc ví dụ:

~~~text
ansible-performance-lab/
├── inventories/
│   └── lab/
│       └── hosts.yml
├── data/
│   └── approved-backends.json
├── templates/
│   └── backends.conf.j2
└── playbooks/
    └── deploy-backends.yml
~~~

**data/approved-backends.json**:

~~~json
[
  {"name": "api-a", "address": "192.0.2.41", "port": 8080},
  {"name": "api-b", "address": "192.0.2.42", "port": 8080}
]
~~~

Các địa chỉ **192.0.2.x** chỉ là ví dụ tài liệu.

**inventories/lab/hosts.yml**:

~~~yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.51
          ansible_user: deploy
~~~

**playbooks/deploy-backends.yml**, gồm hai play:

~~~yaml
---
- name: Preflight dữ liệu ở control node
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    approved_path: "{{ playbook_dir }}/../data/approved-backends.json"
    max_file_bytes: 262144
    max_backends: 50

  tasks:
    - name: Xác nhận file là file thường và lấy kích thước
      ansible.builtin.stat:
        path: "{{ approved_path }}"
        follow: false
        get_checksum: false
      register: approved_file

    - name: Giới hạn file trước khi lookup
      ansible.builtin.assert:
        that:
          - approved_file.stat.exists
          - approved_file.stat.isreg
          - approved_file.stat.size > 0
          - approved_file.stat.size <= max_file_bytes
        fail_msg: >-
          File approved-backends không tồn tại hoặc quá kích thước cho phép.

    - name: Đọc và parse JSON một lần trong play localhost
      ansible.builtin.set_fact:
        approved_backends: >-
          {{
            lookup('ansible.builtin.file', approved_path)
            | from_json
          }}

    - name: Xác nhận dữ liệu là list với số phần tử có giới hạn
      ansible.builtin.assert:
        that:
          - approved_backends is sequence
          - approved_backends is not string
          - approved_backends is not mapping
          - approved_backends | length > 0
          - approved_backends | length <= max_backends
        fail_msg: Danh sách backend không đạt schema/giới hạn.

    - name: Kiểm tra schema từng backend
      ansible.builtin.assert:
        that:
          - item is mapping
          - item.name is defined
          - item.name is string
          - item.name is match('^[A-Za-z0-9_-]+$')
          - item.address is defined
          - item.address is string
          - item.port is integer
          - item.port >= 1
          - item.port <= 65535
      loop: "{{ approved_backends }}"
      loop_control:
        label: "{{ item.name | default('invalid') }}"

- name: Render file cấu hình trên host ứng dụng
  hosts: app
  become: true
  gather_facts: false

  tasks:
    - name: Xác nhận dữ liệu đã qua preflight
      ansible.builtin.assert:
        that:
          - hostvars['localhost'].approved_backends is defined
          - hostvars['localhost'].approved_backends | length > 0

    - name: Tạo thư mục cấu hình
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Render file với list backend đã được kiểm tra
      ansible.builtin.template:
        src: ../templates/backends.conf.j2
        dest: /etc/example-app/backends.conf
        owner: root
        group: root
        mode: '0644'
        validate: /usr/bin/test -s %s
      vars:
        backends: "{{ hostvars['localhost'].approved_backends }}"
~~~

**templates/backends.conf.j2**:

~~~jinja2
# Managed by Ansible; do not edit by hand.
{% for backend in backends %}
backend {{ backend.name }} {{ backend.address }}:{{ backend.port }}
{% endfor %}
~~~

Đây là định dạng cấu hình **giả định của example-app**, không phải syntax chuẩn của Nginx, HAProxy hoặc ứng dụng cụ thể nào. Thay bằng định dạng và lệnh **validate** thật khi áp dụng. Ví dụ **/usr/bin/test -s** chỉ chứng minh file tạm không rỗng, **không chứng minh tính đúng của cấu hình ứng dụng**.

### Điểm giới hạn của mẫu

- **stat** kiểm tra kích thước **trước** lookup, nên không nạp file quá ngưỡng trong quy trình thông thường. Tuy nhiên, nếu actor khác có thể sửa file giữa hai task (TOCTOU), kích thước có thể thay đổi: hãy dùng nguồn file/checkout bất biến có phân quyền phù hợp.
- Play đầu chạy **localhost** để parse **một lần theo lượt playbook**, không lặp lại cho từng host managed; biến **approved_backends** được đưa vào hostvars của localhost.
- Play sau chỉ tham chiếu **một list nhỏ**. Nó vẫn render config trên mỗi host, đúng khi mỗi host cần file riêng.
- Giới hạn số item là **50** và kích thước file là **256 KiB** chỉ là **ngưỡng ví dụ**, không phải giới hạn mặc định của Ansible.
- Không đặt bí mật vào dữ liệu backends để rồi in trong debug; bảo vệ file trên control node và giới hạn quyền truy cập.
- Ví dụ giả định đã chuẩn bị quyền SSH/become, thư mục project, phần mềm phù hợp và file JSON. Không chạy trên production nếu chưa có phê duyệt.

### Tại sao dùng hai play chứ không run_once trên mọi host?

**run_once** chỉ thực thi task trên một host trong phạm vi batch đang xử lý. Khi dùng **serial**, task gắn **run_once** có thể được chạy **một lần cho mỗi batch**, không phải chắc chắn một lần trên toàn workflow. Ngoài ra, copy biến từ **run_once/set_fact** sang các host khác phải tính đến quy tắc biến và strategy.

Một **play localhost riêng** khiến ý định “tiền xử lý một lần ở control node” rõ ràng và dễ kiểm tra hơn. Khi dữ liệu dùng chung quá lớn, ngay cả cách này cũng không nên dùng **set_fact** để giữ toàn bộ tập dữ liệu: cần lọc/rút gọn từ nguồn trước.

## 7. Jinja lớn: tối ưu dữ liệu đầu vào trước khi tối ưu cú pháp

Giả sử một template Jinja2 dài hàng nghìn dòng và chứa vòng lặp qua toàn bộ inventory để tạo cấu hình backend. Các nguồn tiêu tốn tài nguyên có thể gồm:

- Nhiều vòng lặp lồng nhau.
- Gọi lookup/parse file ở bên trong loop.
- Dùng **hostvars[hostname]** liên tục để lấy dữ liệu đã có sẵn trong biến hiện tại.
- **sort/unique/groupby** cùng tập dữ liệu lặp lại.
- Dựng chuỗi dài bằng các phép biến đổi trung gian rồi nhét vào **set_fact**.
- Render cùng một khối cấu hình hệt nhau trên hàng trăm host dù có thể chuẩn bị đầu vào chung.

### Anti-pattern: lookup bên trong vòng lặp

~~~jinja2
{# Không khuyến nghị: mỗi vòng có thể lại lookup/parse cùng một file #}
{% for hostname in groups['app'] %}
{% set payload = lookup('ansible.builtin.file', 'data/all.json') | from_json %}
server {{ hostname }} {{ payload[hostname].address }};
{% endfor %}
~~~

Cách tốt hơn là **đọc một lần ở play tiền xử lý**, giới hạn dữ liệu và đưa phần nhỏ cần thiết vào template:

~~~jinja2
{# backends là list nhỏ, đã qua preflight ở play khác #}
{% for backend in backends %}
server {{ backend.name }} {{ backend.address }}:{{ backend.port }};
{% endfor %}
~~~

### Tránh truy cập hostvars khi đã có biến local

Nếu template chạy trên từng host và chỉ cần cổng của chính host:

~~~jinja2
listen {{ app_bind_port }}
~~~

thường đơn giản hơn:

~~~jinja2
listen {{ hostvars[inventory_hostname].app_bind_port }}
~~~

Cả hai có thể cho cùng một giá trị khi biến đã được nạp, nhưng cách thứ nhất ít phụ thuộc vào cơ chế truy cập liên host và dễ test hơn.

### Với dữ liệu tập trung, rút gọn theo khu vực

Thay vì một template chứa tất cả máy chủ của mọi vùng, chuẩn bị dữ liệu theo **region**, **site** hoặc **environment** rồi truyền vào đúng nhóm host. Chú ý hai chiều:

- **Input nhỏ hơn** giúp giảm render time và độ phức tạp.
- **Định nghĩa nhóm chính xác** giúp tránh bỏ sót backend quan trọng hoặc tạo cấu hình không đồng nhất giữa các host cần cùng trạng thái.

Một sự tối ưu chỉ chấp nhận được khi **file cấu hình render ra vẫn đúng nghiệp vụ**. Hãy diff output đã được lọc secrets hoặc kiểm tra checksum/baseline khi thay đổi cách tính dữ liệu.

## 8. Giới hạn gather_facts, register và set_fact

### Facts: chỉ thu khi có mục đích

Theo mặc định, một play có thể thu thập facts trước khi chạy task. Với hàng trăm host, việc này tạo thêm kết nối, thời gian và dữ liệu:

~~~yaml
- name: Play không cần facts OS
  hosts: app
  gather_facts: false
  tasks:
    - name: Kiểm tra một biến inventory
      ansible.builtin.assert:
        that:
          - app_environment is defined
~~~

Nếu chỉ cần một số thông tin, có thể gọi **ansible.builtin.setup** với subset phù hợp trên hệ điều hành được hỗ trợ:

~~~yaml
- name: Thu facts network cần thiết
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
  when: need_network_facts | default(false) | bool
~~~

Danh sách subset và khả năng hỗ trợ phụ thuộc platform/phiên bản Ansible; không xem ví dụ này là lựa chọn chung cho network devices hay Windows. Thiết bị mạng thường dùng module facts của collection tương ứng, không phải **setup** như Linux.

**Fact cache** có thể giảm lần thu facts lặp lại giữa các run khi được cấu hình, nhưng facts cũ có thể khiến cấu hình sai hoặc bỏ sót drift. Phải có TTL/chính sách invalidation và biết rõ task nào cần dữ liệu thời gian thực.

### Register giữ dữ liệu kết quả

Ví dụ dễ làm tăng bộ nhớ:

~~~yaml
- name: Ví dụ KHÔNG khuyến nghị với tập lớn
  ansible.builtin.command: cat /var/log/example-app/huge.log
  register: giant_log
  changed_when: false
~~~

Khi thực thi, stdout có thể được tải từ managed node về control node và giữ trong biến result, sau đó còn có thể xuất trong callback output. Không sử dụng cách này để lấy log lớn. Với dữ liệu cần lưu, cân nhắc các công cụ log shipping hoặc **ansible.builtin.fetch** vào kho có quyền phù hợp; muốn kiểm tra dung lượng thì dùng **stat** trước.

**no_log: true** giúp hạn chế lộ output nhạy cảm trong log, **không biến một kết quả lớn thành kết quả nhỏ trong bộ nhớ**. **loop_control.label** giảm độ dài tên item khi hiển thị, nhưng **không giảm kích thước list loop**.

### Set_fact đúng nhiệm vụ

**ansible.builtin.set_fact** hữu ích để giữ một kết quả cần dùng ở các task sau. Nhưng tránh:

~~~yaml
- name: Không khuyến nghị nếu mỗi host lưu cả inventory
  ansible.builtin.set_fact:
    entire_inventory_snapshot: "{{ hostvars | to_nice_json }}"
~~~

Nó có thể làm tăng bộ nhớ theo số host và làm rò secrets qua kết quả biến. Nếu cần report, tạo một báo cáo nhỏ trên localhost, chỉ với các trường được chọn. Nếu cần cacheable facts, phải đánh giá cả chi phí lưu cache, TTL và rủi ro dữ liệu nhạy cảm tồn tại sau lượt chạy.

## 9. Phân biệt slurp, fetch và stat khi làm việc với file

Ba module có mục tiêu khác nhau:

| Module | Đầu ra | Khi nên dùng |
| --- | --- | --- |
| **ansible.builtin.stat** | Metadata: tồn tại, loại, mode, size, checksum nếu yêu cầu | Kiểm tra nhanh thuộc tính file |
| **ansible.builtin.slurp** | Nội dung file remote dưới dạng base64 trong kết quả module | File nhỏ và thật sự cần xử lý nội dung trong play |
| **ansible.builtin.fetch** | Tải file remote về control node | Lưu file/bằng chứng khi cần truy xuất nội dung |

Ví dụ chỉ cần biết file có tồn tại và kích thước:

~~~yaml
- name: Đọc metadata file trên managed node
  ansible.builtin.stat:
    path: /etc/example-app/app.conf
    get_checksum: false
  register: app_config_meta

- name: Kiểm tra file cấu hình hợp lệ
  ansible.builtin.assert:
    that:
      - app_config_meta.stat.exists
      - app_config_meta.stat.isreg
      - app_config_meta.stat.size > 0
~~~

Với file có secret, không cần đưa nội dung về controller nếu chỉ muốn biết nó tồn tại và đúng quyền.

### Vì sao slurp tốn bộ nhớ?

**slurp** trả nội dung dạng base64. Base64 làm payload lớn hơn dữ liệu nhị phân ban đầu, và hệ thống còn có thể giữ nhiều bản sao tạm để giải mã, biểu diễn JSON hoặc xử lý biến. Các yêu cầu bộ nhớ thực tế phụ thuộc module và phiên bản, nhưng chắc chắn **không nên dùng slurp để đọc một file 500 MB chỉ nhằm đếm số dòng**.

Nếu cần lưu file lớn, dùng **fetch** khi phù hợp, kèm chính sách nơi lưu, dung lượng và quyền bảo mật. Một số tùy chọn/checksum của fetch có thể làm phát sinh thêm I/O hoặc truyền dữ liệu; vẫn cần đo trên môi trường thực. Với file thực sự khổng lồ, công cụ truyền file chuyên biệt hoặc lưu trữ đối tượng có thể phù hợp hơn.

## 10. Tối ưu loop và payload API mà không làm mất tính đúng

Một loop có 10.000 phần tử không tự biến thành nhẹ chỉ vì số lượng task Ansible ít. Khi loop có **register**, kết quả có thể chứa danh sách **results** tương ứng với từng phần tử; callback cũng cần xử lý nhiều event.

### Giảm loop từ đầu vào

Thay vì:

~~~yaml
- name: Duyệt tất cả ứng dụng rồi kiểm tra tên
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ all_applications }}"
  when: item.environment == 'staging'
~~~

bạn có thể lọc trước:

~~~yaml
- name: Chỉ duyệt ứng dụng staging
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: >-
    {{
      all_applications
      | selectattr('environment', 'equalto', 'staging')
      | list
    }}
~~~

Cách thứ hai giảm số lượt task/module của vòng lặp nếu danh sách ban đầu đã tồn tại, nhưng **vẫn phải duyệt all_applications để lọc**. Với một API hàng triệu bản ghi, nên đưa điều kiện environment vào **API query** và dùng phân trang để không tải toàn bộ về.

### Batching và tác động thật

Filter **batch(n)** có thể chia một list thành các nhóm nhỏ cho bước tiếp theo:

~~~jinja2
{{ selected_items | batch(25) | list }}
~~~

Nó hữu ích để tổ chức xử lý theo đợt, nhưng **không đồng nghĩa giảm dung lượng list gốc đã tồn tại**. Muốn giảm peak memory của một tập rất lớn, phải hạn chế kích thước dữ liệu từng lần đọc, xử lý từng trang từ nguồn hoặc thiết kế cơ chế streaming/chunk ngoài một Jinja expression khổng lồ.

Đối với nhiều managed hosts, các tham số:

- **serial** giới hạn số host được xử lý theo batch của play.
- **forks** ảnh hưởng mức song song của worker connections/tasks.
- **throttle** có thể giới hạn số host chạy đồng thời một task cụ thể.
- **loop_control.pause** có thể giảm tốc độ gửi request từ một loop khi cần tôn trọng API rate limit.

Các tham số này điều khiển **lập lịch và mức đồng thời**, không sửa được một biểu thức Jinja đánh giá 10 MB dữ liệu mỗi host. Tăng forks quá cao còn có thể tăng CPU/RAM trên control node hoặc vượt giới hạn kết nối/API.

## 11. Đo trước và sau: không tối ưu theo cảm tính

Thực hành tối ưu nên bắt đầu bằng **một đường cơ sở (baseline)**. Với cùng revision, inventory, dữ liệu đầu vào và môi trường:

1. Chọn tập host đại diện hoặc lab canary.
2. Ghi version **ansible-core**, collection, Python và Execution Environment.
3. Đo tổng thời gian, peak resident memory ở control node khi có công cụ phù hợp và số task/host.
4. Quan sát task hoặc template nào tốn thời gian, callback output và số request API.
5. Chỉ thay một nhóm yếu tố mỗi lượt: giới hạn lookup, giảm hostvars, rút gọn facts, batch, hoặc điều chỉnh forks.
6. Chạy lại cùng điều kiện đủ số lần để tránh nhận nhầm khác biệt do cache/network.
7. Xác minh cấu hình render ra và kết quả nghiệp vụ **không thay đổi ngoài dự kiến**.

### Ví dụ đo trên Linux với GNU time

~~~bash
# Chạy trên môi trường lab hoặc canary có quyền phù hợp
/usr/bin/time -v \
  ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/deploy-backends.yml
~~~

GNU **time -v** thường báo **Elapsed wall clock time** và **Maximum resident set size** của tiến trình được đo. Một hệ thống Ansible có nhiều process con, container, callback hoặc helper có thể cần phương pháp đo bổ sung để nắm **toàn bộ mức dùng tài nguyên**; không giả định chỉ số từ một process đã bao phủ mọi container/worker.

Nếu dùng **ansible.posix.profile_tasks** hoặc plugin đo task tương đương, hãy kiểm tra collection và plugin đã được cài, sau đó cấu hình callback theo phiên bản của hệ thống. Ví dụ trên shell Linux:

~~~bash
ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks \
  ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/deploy-backends.yml
~~~

Nếu callback không có mặt, phải cài/cho phép theo chính sách chứ không tự cho rằng câu lệnh sẽ hoạt động trên mọi runner. Chế độ verbose **-vvv** có thể giúp điều tra nhưng cũng làm tăng output/log, và có nguy cơ lộ thông tin cần che; không dùng làm cấu hình đo mặc định khi cần so sánh hiệu năng.

### Bảng kết quả đo mẫu

| Chỉ số | Trước | Sau | Cách diễn giải |
| --- | ---: | ---: | --- |
| Số host trong play | 200 | 200 | Giữ phạm vi tương đương |
| JSON được parse tại controller | Mỗi host một lần | Một play localhost | Giảm công việc lặp |
| Số backend thực sự dùng | 20 | 20 | Đầu ra nghiệp vụ không đổi |
| Tổng thời gian | Cần đo | Cần đo | Không tự bịa số cải thiện |
| Peak memory | Cần đo | Cần đo | Phụ thuộc runner/process và dữ liệu |
| Số host FAIL | 0 kỳ vọng | 0 kỳ vọng | Bắt buộc giữ chất lượng |
| Checksum/verification cấu hình | Baseline | So sánh | Kiểm tra equivalence hoặc thay đổi được duyệt |

**Không đặt mục tiêu giảm thời gian bằng mọi giá.** Một bản tối ưu bỏ qua kiểm tra schema, bảo mật, idempotency hoặc hậu kiểm có thể nhanh hơn nhưng sai.

## 12. Giảm callback output và rủi ro lộ dữ liệu

Output nhiều cũng là chi phí: terminal/CI logs, lưu trữ job events của AWX/Controller và hệ thống thu thập log có thể tốn thời gian/không gian đĩa.

Một task debug toàn bộ dữ liệu:

~~~yaml
- name: KHÔNG in toàn bộ hostvars
  ansible.builtin.debug:
    var: hostvars
~~~

vừa tăng output vừa tiềm ẩn lộ credentials, cấu trúc nội bộ, token và kết quả task nhạy cảm. Thay bằng:

~~~yaml
- name: Báo một số trường không nhạy cảm
  ansible.builtin.debug:
    msg:
      host: "{{ inventory_hostname }}"
      environment: "{{ app_environment | default('unknown') }}"
      backend_count: "{{ hostvars['localhost'].approved_backends | default([]) | length }}"
~~~

Nếu áp dụng cho nhiều host, kết quả vẫn có nhiều dòng; chỉ in những thông tin cần dùng để điều tra. Khi cần báo cáo một lần cho cả run, đưa vào play localhost hoặc dùng artifact được thiết kế có giới hạn.

### no_log bảo vệ log nhưng không giảm payload

~~~yaml
- name: Task xử lý dữ liệu nhạy cảm
  ansible.builtin.set_fact:
    secret_value: "{{ vault_secret_value }}"
  no_log: true
~~~

Không nên coi ví dụ này là tối ưu: **no_log** che kết quả task, nhưng biến secret vẫn tồn tại trong ngữ cảnh thực thi. Nên tránh tạo bản sao secret lớn hoặc ghép nó vào một cấu trúc **set_fact** không cần thiết. Khi render file chứa password, dùng **no_log: true**, quyền file phù hợp và kiểm soát diff/artifacts.

### Bảo vệ thông tin trong phép đo

Để đo hiệu năng, không cần lưu toàn bộ JSON dữ liệu vận hành. Báo cáo nên giữ **kích thước, số lượng, thời gian, host scope, commit và trạng thái**, chứ không giữ plaintext chứa bí mật. Logs và artifact cần quyền truy cập, retention phù hợp với môi trường.

## 13. Những trường hợp vẫn nên giữ xử lý Jinja lớn

Không phải mọi trường hợp dùng Jinja trên dữ liệu lớn đều sai. Ví dụ:

- Cần tạo một cấu hình tổng hợp duy nhất cho máy load balancer từ hàng nghìn backend.
- Cần kiểm tra sự đồng nhất của toàn bộ inventory theo một baseline.
- Cần xuất một manifest tập trung cho hệ thống audit.

Trong các trường hợp này, nên xác định **có thật sự cần toàn bộ dữ liệu** và **điểm thực thi duy nhất**:

1. Gom dữ liệu trong **một job/controller-side** thay vì chạy lại trên mọi host.
2. Chuẩn bị danh sách đã kiểm tra ở nguồn với thứ tự ổn định.
3. Dùng các công cụ xử lý dữ liệu chuyên biệt nếu kích thước lớn vượt khả năng mong đợi của playbook/Jinja.
4. Nếu dữ liệu chứa secrets, không serialize thẳng sang báo cáo.
5. Kiểm thử thời gian, peak memory, idempotency, nội dung file và phương án rollback trước khi triển khai.

Một cấu hình lớn có thể cần nhiều thời gian để render, nhưng vẫn chấp nhận được nếu được thực hiện một lần, đúng nguồn, có tài nguyên dự phòng, có timeout và bằng chứng kiểm tra. Mục tiêu là **giảm công việc thừa**, không phải loại bỏ mọi tác vụ nặng một cách mù quáng.

## 14. Tích hợp kiểm soát hiệu năng vào CI/CD và AWX/Controller

Đối với repository Ansible có pipeline:

~~~mermaid
flowchart TD
    A[PR đổi lookup, template hoặc inventory] --> B[Kiểm tra cú pháp/lint]
    B --> C[Test schema và ngưỡng dữ liệu]
    C --> D[Render thử với inventory mẫu lớn]
    D --> E[Đo thời gian, bộ nhớ và kiểm tra output]
    E --> F{Kết quả và giới hạn đạt?}
    F -- Không --> G[Sửa logic hoặc nguồn dữ liệu]
    F -- Có --> H[Review, merge]
    H --> I[Canary staging/production]
    I --> J[Hậu kiểm cấu hình và dịch vụ]
    J --> K[Ghi bằng chứng và mở rộng theo đợt]
~~~

Các giới hạn có thể được quy định thành **hợp đồng dữ liệu**:

| Hạng mục | Ví dụ chính sách | Ý nghĩa |
| --- | --- | --- |
| Dữ liệu JSON lookup | Không quá 256 KiB theo từng tệp đã duyệt | Giữ parse ở mức dự kiến |
| Số backend mỗi config | Không quá 50 trong lab | Ngăn cấu hình phình ra ngoài thiết kế |
| Nhóm host được tổng hợp | Chỉ nhóm được phê duyệt | Tránh scan cả inventory |
| Thời gian render | Đo trên runner chuẩn và đặt ngưỡng | Phát hiện regression |
| Kết quả task | Không register/log payload lớn không cần | Tránh tăng RAM và log |
| Facts | Tắt khi không dùng; chỉ thu subset cần thiết | Giảm overhead |
| Vòng đời test | Canary, hậu kiểm và cleanup | Đảm bảo tối ưu không phá hệ thống |

Các ngưỡng **256 KiB** và **50** chỉ dành cho bài lab, không phải hạn mức Ansible. Với production, dùng số liệu thực tế và nhu cầu nghiệp vụ để xác định budget. Một giới hạn quá thấp có thể chặn nhu cầu hợp lệ; một giới hạn quá cao không có cảnh báo có thể che hiệu năng xuống cấp.

Với **AWX/Controller**, nên quan sát riêng thời gian chờ job được xếp lịch, thời gian khởi động Execution Environment, thời gian kết nối host và thời gian chạy các task. Đừng quy toàn bộ thời gian từ lúc bấm Launch đến lúc job hoàn thành cho Jinja: lịch queue hoặc tải runner có thể là nguyên nhân.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| CPU controller cao khi render | Jinja loop lồng nhiều vòng, parse file lặp | Giới hạn input và tính dữ liệu chung trước |
| RAM tăng bất thường khi debug | Dump hostvars, register output lớn | Chỉ lấy trường cần, không serialize toàn bộ |
| Dùng **| length** mà vẫn chậm | Lookup/fileglob vẫn lấy đủ dữ liệu để đếm | Giới hạn nguồn, filter server-side |
| Jinja **| list** tạo bộ nhớ lớn | Materialize iterator trên tập rất nhiều item | Thu hẹp dữ liệu trước khi list |
| Mỗi host phải đợi API giống nhau | Lookup API lặp lại theo host | Một bước controller-side hoặc cache có TTL phù hợp |
| Ansible slurp làm RAM tăng | File remote trả base64 | Dùng stat/fetch hoặc xử lý log chuyên dụng |
| Template kết quả khác nhau khi tối ưu | Thứ tự dữ liệu, filter, group membership đổi | Test output, checksum và review diff |
| **run_once** chạy lại trong serial | run_once có phạm vi batch | Tách play localhost cho dữ liệu dùng chung |
| **gather_facts** chậm hàng loạt | Thu cả facts không được dùng | gather_facts false hoặc subset phù hợp |
| Tăng **forks** làm chậm hơn | Quá nhiều process/kết nối/API request | Đo điểm tối ưu, dùng serial/throttle |
| Output CI quá lớn | Loop debug, callback verbose, failed result lớn | Giảm log theo trường, bảo vệ secrets |
| Fact cache cho kết quả sai | Dữ liệu stale vượt TTL | Cache invalidation và chọn đọc trực tiếp khi cần |
| Check mode PASS nhưng deploy lỗi | Test không dùng cùng dữ liệu/nguồn hay side effect | Hậu kiểm canary thực tế, không phụ thuộc check mode |
| Controller job chậm nhưng Ansible task nhanh | Queue, EE startup, worker capacity | Đo riêng từng giai đoạn |
| Biến **undefined** khi map hostvars | Không phải host nào cũng có key | Dùng default hoặc assert schema theo nhóm |
| Tối ưu làm mất bảo mật | Ghi dữ liệu nhạy cảm vào cache/report để tái sử dụng | Phân loại dữ liệu, Vault, no_log, quyền lưu trữ |

## 16. Bài tập thực hành

**Bài 1 — Ước lượng chi phí.** Một play chạy trên 800 host; trên mỗi host, template duyệt **groups['all']** và parse lại file JSON 5 MB. Hãy tính số lượt duyệt host và parse tiềm năng. Nêu vì sao con số logic chưa đủ để suy trực tiếp ra peak RAM.

**Bài 2 — Chọn nơi lọc.** Một API trả 300.000 bản ghi nhưng chỉ 100 bản thuộc region đang triển khai. So sánh filter ở API với lọc sau khi đã đưa toàn bộ JSON vào Jinja. Phác thảo API request hoặc quy trình phân trang theo khả năng dịch vụ.

**Bài 3 — Kiểm soát file lookup.** Viết preflight dùng **stat**, **assert** và **lookup('file') | from_json** để không parse file vượt 1 MiB. Giải thích giới hạn TOCTOU giữa stat và lookup.

**Bài 4 — Hostvars.** Thay một task **debug: var=hostvars** bằng báo cáo chỉ in tên host, môi trường và địa chỉ quản trị của các host canary. Giải thích cách tránh lặp báo cáo trên mỗi host bằng play localhost.

**Bài 5 — run_once và serial.** Một play dùng **serial: 20** trên 200 host và task **run_once** để gọi API dữ liệu chung. Dự đoán số lần task có thể chạy và đề xuất cách tổ chức job để chỉ gọi API một lần theo toàn lượt.

**Bài 6 — Template lớn.** Một Jinja loop gọi **lookup('file') | from_json** ở bên trong vòng lặp 1.000 lần. Viết lại thành mô hình preflight parse một lần, giới hạn input và truyền list cần thiết vào template.

**Bài 7 — Slurp hay fetch?** Cần lấy file log 200 MB trên managed node để điều tra nhưng không xử lý nội dung trong play. So sánh **slurp**, **fetch**, **stat** và giải pháp log shipping theo chi phí bộ nhớ, truyền dữ liệu và bảo mật.

**Bài 8 — Đo.** Thiết kế benchmark gồm 3 lần chạy trước/sau với cùng inventory, EE image, tập dữ liệu và forks. Nêu chỉ số cần ghi cùng các kiểm tra không được bỏ qua để bảo đảm output đúng.

**Bài 9 — Register trong loop.** Một task chạy 50.000 item và register toàn bộ result. Đề xuất cách rút gọn dữ liệu từ nguồn, chia xử lý có kiểm soát, và vì sao **no_log: true** không tự giảm dung lượng biến register.

**Bài 10 — Hiệu năng và an toàn.** Một thành viên đề xuất cache toàn bộ hostvars gồm secrets vào file plaintext để tăng tốc. Hãy đánh giá rủi ro và thiết kế cách cache chỉ metadata cần thiết, có TTL, quyền truy cập và cơ chế kiểm tra drift.

## 17. Ghi nhớ khi tối ưu Ansible và Jinja

- **Giới hạn dữ liệu từ nguồn trước khi parse**. Cắt list sau khi lookup không hoàn tác chi phí tải dữ liệu.
- **Đọc hostvars theo host/nhóm và key cần dùng**, không serialize toàn bộ inventory trên mỗi host.
- **Đưa xử lý chung sang play localhost** khi thật sự chỉ cần chạy một lần; chú ý **run_once** có thể lặp theo **serial batch**.
- **Truyền list nhỏ đã được kiểm tra vào template**; tránh lookup/parse JSON lặp trong vòng Jinja và vòng task.
- **Tắt gather_facts khi không cần, tránh register/slurp kết quả lớn và giảm callback output**. **no_log** bảo vệ log nhưng không thay đổi kích thước payload.
- **forks, serial, throttle và batch** kiểm soát mức đồng thời, không tự sửa thuật toán xử lý dữ liệu.
- **Đo trước/sau trên cùng điều kiện**, ghi thời gian, bộ nhớ, số request, host scope và kết quả sau triển khai; không giả định tối ưu có hiệu quả nếu chưa đo.
- **Giữ kiểm tra bảo mật, idempotency và hậu kiểm**: một playbook nhanh nhưng tạo cấu hình sai hoặc làm lộ secrets không phải cải tiến.

Quản lý đúng phạm vi lookup, hostvars và dữ liệu Jinja giúp Ansible xử lý nhiều máy nhất quán hơn, ít lãng phí CPU/RAM trên control node và dễ dự đoán chi phí khi quy mô hạ tầng tăng. Hiệu năng bền vững đến từ **đầu vào vừa đủ, xử lý đúng nơi, dữ liệu có giới hạn và kết quả đã được kiểm chứng**.
