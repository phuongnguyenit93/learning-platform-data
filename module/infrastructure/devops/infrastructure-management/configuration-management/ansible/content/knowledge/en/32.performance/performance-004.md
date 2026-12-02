# Giảm thu thập facts hoặc sử dụng cache có kiểm soát

Khi một playbook Ansible chạy trên vài máy, bước **Gathering Facts** thường không gây chú ý. Nhưng ở inventory hàng trăm host, mỗi lần kết nối, chạy lệnh dò hệ điều hành, đọc thông tin mạng, đĩa và môi trường đều có chi phí. Nếu playbook chỉ cần tạo một thư mục hoặc triển khai file từ biến inventory mà vẫn thu thập toàn bộ facts trên mọi host, tổng thời gian có thể bị tiêu tốn vào công việc không phục vụ mục tiêu triển khai.

Ngược lại, tắt hoàn toàn fact gathering mà không kiểm tra phụ thuộc cũng nguy hiểm: role có thể cần `ansible_facts['os_family']` để chọn package, cần kiến trúc CPU để chọn artifact hoặc cần thông tin mạng để cấu hình dịch vụ. **Tối ưu đúng là giảm công việc không cần thiết nhưng vẫn giữ dữ liệu đủ mới và đủ chính xác để đưa ra quyết định.**

Bài học thuộc chương **Hiệu năng** của module quản lý cấu hình hạ tầng bằng Ansible. Chúng ta sẽ kết hợp inventory, playbook, module `ansible.builtin.setup`, role, biến Jinja2, fact cache, kiểm tra `--check` và cách đo trên nhiều host để quyết định **không gather, gather một phần hay tái sử dụng cache có giới hạn**.

Sau bài học, bạn có thể:

- Giải thích facts là gì và vì sao fact gathering có thể làm tăng thời gian chạy.
- Chọn `gather_facts: false` khi playbook không thật sự phụ thuộc dữ liệu hệ thống.
- Thu thập tập facts tối thiểu với `gather_subset` hoặc gọi `setup` tại vị trí cần dùng.
- Cấu hình persistent fact cache như `jsonfile` cùng chính sách TTL và phân tách môi trường.
- Nhận biết facts cũ, làm mới hoặc xóa cache đúng lúc, tránh dùng thông tin lỗi thời cho thay đổi nhạy cảm.
- Đo thời gian và kiểm tra tính đúng đắn trước/sau tối ưu, thay vì chỉ dựa vào cảm nhận.

## 1. Facts là gì và được lấy khi nào?

**Facts** là dữ liệu Ansible khám phá từ host: hệ điều hành, kiến trúc, network interface, RAM, CPU, virtualization, package manager và một số thuộc tính runtime. Trên các host Linux/Unix thông dụng, quá trình này thường sử dụng module `ansible.builtin.setup`.

Khi playbook khai báo:

```yaml
---
- name: Playbook có thu thập facts
  hosts: web
  gather_facts: true

  tasks:
    - name: Hiển thị họ hệ điều hành
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

Ansible sẽ thu thập facts ở **đầu play** trước khi các task chính chạy. Trên nhiều host, hoạt động này phải thực thi qua connection tới host đích; tổng thời gian phụ thuộc network, tốc độ host, connection plugin, số forks, các fact modules và chính những thứ được truy vấn.

Dạng dữ liệu thường gặp sau khi gather thành công:

```yaml
ansible_facts:
  os_family: Debian
  distribution: Ubuntu
  architecture: x86_64
```

Đây là **ví dụ logic**, không phải facts thật của một host cụ thể. Key khả dụng có thể khác theo OS, phiên bản Ansible, tập subset và module thu thập. Đừng giả định mọi host đều có `default_ipv4`, `mounts` hoặc `ansible_env` khi chưa kiểm chứng.

### Dữ liệu facts khác biến inventory

| Nguồn | Ví dụ | Nguồn sự thật và độ biến động |
| --- | --- | --- |
| **Inventory/group_vars** | `app_port: 8080`, `environment_name: staging` | Dữ liệu người quản trị khai báo, không cần dò OS |
| **Role defaults** | `service_name: demo-api` | Giá trị cấu hình có thể ghi đè |
| **Facts từ host** | `ansible_facts['os_family']`, `ansible_facts['architecture']` | Được khám phá; có thể thay đổi khi host thay image/OS |
| **Facts đăng ký từ task** | `register: probe_result` | Kết quả tác vụ cụ thể trong lần chạy |
| **Facts tự đặt** | `ansible.builtin.set_fact` | Giá trị Ansible tính/đặt; không nhất thiết là quan sát hiện trạng OS |

Điều cần phân biệt là **biến do inventory cung cấp** không đòi hỏi Ansible phải gọi `setup`; còn dữ liệu hệ thống được phát hiện thường đòi hỏi một cơ chế khám phá, hoặc nguồn cache phù hợp.

## 2. Tác động hiệu năng của fact gathering

Giả sử một play triển khai file trên 200 VM. Nếu mỗi host đều phải thực hiện giai đoạn khám phá đầy đủ, bạn có thêm nhiều lượt thao tác remote trước cả task cấu hình. Số host lớn không có nghĩa thời gian tăng tuyến tính vì Ansible có thể chạy đồng thời theo `forks`, nhưng vẫn tồn tại chi phí kết nối và CPU/I/O của các host.

```mermaid
flowchart TD
    A["Playbook bắt đầu"] --> B{"Có cần facts không?"}
    B -- "Không" --> C["gather_facts: false"]
    B -- "Có, chỉ ít trường" --> D["gather_subset hoặc setup theo nhu cầu"]
    B -- "Có, dữ liệu ít đổi và chấp nhận cache" --> E["Fact cache có TTL + chiến lược refresh"]
    C --> F["Tasks cấu hình"]
    D --> F
    E --> F
    F --> G["Kiểm tra trạng thái và đo kết quả"]
```

Những dấu hiệu cần tối ưu:

- Task Gathering Facts chiếm phần đáng kể trong log thời gian so với tổng playbook.
- Nhiều play cùng nhóm host đều gather đầy đủ dù chỉ render template từ inventory vars.
- Runner CI chạy lại liên tục cùng playbook trên nhóm máy ít biến động.
- Role chỉ cần `os_family` hoặc `distribution` nhưng thu thập rất nhiều network/hardware facts.
- Môi trường có host kết nối chậm, network latency cao hoặc tài nguyên hạn chế.

**Không mặc định fact gathering là nút thắt lớn nhất.** Với một số playbook, thời gian thực sự đến từ tải package, API cloud, restart dịch vụ, DNS hoặc lệnh tùy chỉnh. Trước khi tắt gather, cần đo baseline.

## 3. Cách 1 — Tắt fact gathering khi không dùng facts

Nếu task chỉ cần biến cấu hình cố định, có thể tắt giai đoạn mặc định:

```yaml
---
- name: Tạo thư mục cấu hình từ inventory vars
  hosts: web
  become: true
  gather_facts: false

  vars:
    demo_config_dir: /etc/demo-api

  tasks:
    - name: Tạo thư mục với thuộc tính cố định
      ansible.builtin.file:
        path: "{{ demo_config_dir }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
```

Ở đây task không đọc thông tin OS, kiến trúc, network hay package manager từ facts. `gather_facts: false` ngăn bước thu thập facts tự động ở đầu play, nên có thể giảm thời gian không cần thiết.

**Cảnh báo:** ví dụ sẽ tạo/thay thư mục trong `/etc` trên máy Linux được chọn. Chỉ chạy trên VM lab/staging do bạn được phép quản lý. Nó không tự chạy được trên Windows vì module và đường dẫn khác.

### 3.1. Tắt gather không có nghĩa mọi module sẽ không khám phá gì

Một số module có logic dò môi trường riêng. Chẳng hạn module `ansible.builtin.package` có thể tự gọi cơ chế khám phá package manager khi thông tin cần thiết không có; một số module quản lý service cũng cần phát hiện hệ init.

Vì vậy:

- `gather_facts: false` **chỉ bảo đảm bỏ bước gather mặc định của play**.
- Nó không bảo đảm playbook hoàn toàn không truy vấn host để xác định nền tảng.
- Không tắt gather rồi kỳ vọng những biến như `ansible_distribution` luôn khả dụng.
- Nếu role cần facts mà bạn bỏ gather, hãy cung cấp dữ liệu hợp lệ bằng task `setup` có kiểm soát hoặc thiết kế lại role.

### 3.2. Khi nào không nên tắt facts một cách mù quáng?

| Tình huống | Facts có thể cần | Rủi ro khi tắt |
| --- | --- | --- |
| Chọn package theo OS | `os_family`, `distribution` | Cài sai tên package hoặc branch không chạy |
| Chọn binary theo kiến trúc | `architecture` | Chọn nhầm artifact |
| Thiết lập mạng | Interface, route, `default_ipv4` | Dùng sai địa chỉ hoặc interface |
| Chọn mount point/đĩa | Filesystem/hardware facts | Thao tác trên thiết bị không đúng |
| Điều kiện theo virtualization | Virtualization facts | Chạy logic không phù hợp nền tảng |
| Role phụ thuộc implicit facts | Nhiều key do role tham chiếu | Template/Jinja2 báo undefined hoặc dùng fallback sai |

Trước khi tối ưu, hãy rà soát các biểu thức `ansible_facts[...]`, `ansible_distribution`, `ansible_os_family` và điều kiện `when` trong playbook/role; cả dependency của role bên ngoài cũng có thể cần dữ liệu đó.

## 4. Cách 2 — Giảm khối lượng facts với `gather_subset`

Khi vẫn cần thông tin nền tảng nhưng không cần toàn bộ facts, dùng `gather_subset`. Ví dụ:

```yaml
---
- name: Chỉ gather bộ facts tối thiểu
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: Xác nhận loại hệ điều hành được biết
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['distribution'] is defined
        fail_msg: "Tập facts tối thiểu chưa cung cấp thông tin OS"

    - name: Hiển thị hệ điều hành
      ansible.builtin.debug:
        msg: "OS family={{ ansible_facts['os_family'] }}, distro={{ ansible_facts['distribution'] }}"
```

Ý nghĩa của `['!all', 'min']` trong bối cảnh module setup cho Linux/Unix:

- `!all`: không mặc định yêu cầu mọi tập facts.
- `min`: giữ nhóm facts tối thiểu hỗ trợ phân biệt nền tảng.
- Ansible vẫn có thể cần thực hiện một số lệnh để tạo nhóm facts này; mức giảm thực tế phải đo trên hệ thống mục tiêu.

Dùng dấu nháy đơn cho `'!all'` trong YAML để không bị hiểu là cú pháp tag của YAML.

### 4.1. Thu thập tập network khi thật sự cần

Nếu role cần thông tin mạng cụ thể, có thể yêu cầu tập network qua `setup`:

```yaml
- name: Thu thập tập facts mạng khi cần
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
```

Tập network có thể chứa nhiều trường, còn key thực tế phụ thuộc host, route và phiên bản công cụ. Không giả định host luôn có IPv4 default route. Khi truy cập:

```yaml
- name: Hiển thị default IPv4 nếu được khám phá
  ansible.builtin.debug:
    msg: "{{ ansible_facts.get('default_ipv4', {}) }}"
```

Nếu kết quả trống, đó là tín hiệu cần kiểm tra giả định mạng; đừng tự điền địa chỉ tùy tiện.

### 4.2. `filter` của setup không thay thế `gather_subset`

Module `ansible.builtin.setup` có tham số `filter` để **giới hạn các key facts được trả về**. Ví dụ:

```yaml
- name: Chỉ trả về facts có tên phù hợp
  ansible.builtin.setup:
    filter:
      - ansible_distribution
      - ansible_os_family
```

Nhưng lọc trường kết quả không nhất thiết tránh được chi phí **thu thập nguồn dữ liệu** tương ứng. Nếu mục tiêu là giảm số hoạt động khám phá remote, nên ưu tiên lựa chọn `gather_subset` có chủ đích rồi dùng `filter` chỉ khi cần hạn chế output.

Không áp dụng nguyên xi danh sách subset của setup Linux cho Windows: các module và nguồn facts Windows (ví dụ `ansible.windows.setup`) có thể hỗ trợ danh sách khác. Hãy kiểm tra phiên bản collection/mô-đun ở môi trường chạy.

## 5. Cách 3 — Chỉ gọi `setup` ở những host hoặc task cần facts

Khi một play có nhiều nhóm host nhưng chỉ một nhóm cần biết hệ điều hành, có thể tắt gather mặc định rồi gọi `setup` có điều kiện.

Ví dụ inventory:

```ini
[web]
web-lab-01 ansible_host=192.0.2.11
web-lab-02 ansible_host=192.0.2.12

[db]
db-lab-01 ansible_host=192.0.2.21
```

Các IP thuộc dải dành cho tài liệu. Chỉ dùng địa chỉ thật của VM lab được phép quản lý khi chạy.

**`playbooks/facts-on-demand.yml`**

```yaml
---
- name: Chỉ thu thập OS facts cho nhóm DB
  hosts: all
  gather_facts: false

  tasks:
    - name: Thu thập facts tối thiểu trên host DB
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - min
      when: inventory_hostname in groups['db']

    - name: Xác minh hệ điều hành trên DB
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
        fail_msg: "Thiếu OS facts của host DB"
      when: inventory_hostname in groups['db']

    - name: Thông báo host web không cần facts
      ansible.builtin.debug:
        msg: "Không gather facts cho {{ inventory_hostname }}"
      when: inventory_hostname in groups['web']
```

Trong ví dụ, các host `web` không cần OS facts; nhóm `db` chỉ gather thông tin tối thiểu. Không dùng `ansible_facts['os_family']` trên host web vì module setup đã bị skip ở những host đó.

**Cần kiểm tra group tồn tại.** Nếu inventory thực có thể thiếu `db` hoặc `web`, thay điều kiện bằng cách truy cập an toàn như `groups.get('db', [])`; ví dụ giả định cả hai nhóm đã khai báo.

### 5.1. Ghi rõ hợp đồng facts của role

Một role tốt nên cho người sử dụng biết nó cần facts nào. Chẳng hạn role `database_base` đòi `ansible_facts['os_family']`; playbook gọi role phải gather subset phù hợp hoặc role phải xử lý yêu cầu này theo cách rõ ràng.

Một pattern kiểm tra:

```yaml
- name: Đảm bảo role được cấp facts nền tảng
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] is defined
      - ansible_facts['architecture'] is defined
    fail_msg: "Role này yêu cầu gather OS/architecture facts trước khi chạy"
```

Đặt ở đầu role giúp báo lỗi dễ hiểu hơn thay vì xuất hiện lỗi undefined sâu trong template.

**Không đặt default giả như `os_family: Debian` để né lỗi thiếu facts.** Trên môi trường đa distro, điều đó có thể khiến role chọn logic sai mà không phát hiện.

## 6. Fact cache là gì và khác với `register` ra sao?

Khi gather facts, Ansible tạo các giá trị như `ansible_facts['distribution']`. Nếu cấu hình **fact cache**, Ansible có thể lưu và sử dụng lại các giá trị này thay vì khám phá toàn bộ ở mỗi lần cần.

```mermaid
flowchart TD
    A["Play bắt đầu"] --> B{"Có cache hợp lệ và gathering=smart?"}
    B -- "Có" --> C["Nạp facts từ cache"]
    B -- "Không" --> D["Setup thu thập facts từ host"]
    D --> E["Ghi vào fact cache"]
    C --> F["Role / template sử dụng facts"]
    E --> F
    F --> G["Kiểm tra độ mới trước tác vụ nhạy cảm"]
```

Cần phân biệt:

| Cơ chế | Nội dung | Mặc định tồn tại bao lâu? |
| --- | --- | --- |
| `register` | Kết quả của task khi task chạy | Trong ngữ cảnh job/playbook, không tự tạo persistent fact cache |
| `set_fact` | Giá trị do Ansible đặt cho host | Thường chỉ dùng trong lần chạy hiện tại |
| `set_fact cacheable: true` | Giá trị do Ansible đặt và đánh dấu có thể cache | Có thể lưu sang lần chạy sau nếu có backend fact cache |
| Facts từ `setup` | Dữ liệu khám phá từ host | Có thể dùng cache tùy cấu hình và chiến lược gathering |
| Inventory vars | Dữ liệu do inventory cung cấp | Sống theo nguồn inventory, không phải một bản fact snapshot |

**Fact cache không phải nguồn chân lý vĩnh viễn.** Cache có thể hết hạn, bị dọn, mất khi runner bị thay, hoặc chứa dữ liệu cũ trong thời gian TTL. Nó giúp giảm công việc nhưng đặt thêm yêu cầu quản trị về freshness, quyền truy cập và danh tính host.

### Default memory cache so với persistent cache

Ở cấu hình thông dụng, backend facts mặc định lưu **trong bộ nhớ của quá trình Ansible**; không nên kỳ vọng nó được giữ giữa hai lệnh `ansible-playbook` độc lập. Một backend persistent như `jsonfile` hoặc backend được tổ chức hỗ trợ mới có thể giúp tái sử dụng qua những lần chạy riêng biệt.

Đối với runner CI dạng ephemeral, cache đặt trên filesystem của runner thường biến mất cùng job. Nếu dùng shared cache, phải cân nhắc điều kiện truy cập đồng thời và phân tách môi trường trước khi quyết định lợi ích.

## 7. Cấu hình `jsonfile` fact cache với TTL

Ví dụ cấu trúc dự án thử nghiệm:

```text
performance-lab/
├── ansible.cfg
├── inventories/
│   └── staging/
│       └── hosts.yml
├── playbooks/
│   ├── report-os.yml
│   └── refresh-facts.yml
└── .ansible/
    └── fact-cache/
        └── staging/
```

**`ansible.cfg`** đặt trong thư mục gốc dự án:

```ini
[defaults]
gathering = smart
fact_caching = jsonfile
fact_caching_connection = ./.ansible/fact-cache/staging
fact_caching_timeout = 1800
```

Ý nghĩa:

- `gathering = smart`: Ansible có thể không gather facts lại khi đã có bản cache phù hợp. Khi cache thiếu/hết hạn, Ansible cần thu thập lại theo chiến lược và play hiện tại.
- `fact_caching = jsonfile`: dùng plugin cache dựa trên các file JSON.
- `fact_caching_connection`: thư mục lưu dữ liệu cache; cần tồn tại và cho account chạy Ansible quyền đọc/ghi.
- `fact_caching_timeout = 1800`: thời hạn cache tính bằng **giây**; ở đây minh họa 30 phút.

**TTL 1800 giây không phải con số chuẩn cho mọi môi trường.** Nếu host thay cấu hình mạng thường xuyên, 30 phút có thể quá lâu; nếu dữ liệu OS ít thay đổi và chi phí gather lớn, có thể cân nhắc dài hơn. Quyết định theo loại facts thực sự được role dùng.

Trên controller Linux thử nghiệm, chuẩn bị thư mục cache:

```bash
mkdir -p .ansible/fact-cache/staging
chmod 700 .ansible/fact-cache/staging
```

Không commit thư mục cache vào Git. Trong `.gitignore` của dự án, có thể dùng:

```gitignore
.ansible/fact-cache/
```

**Vấn đề bảo mật:** fact cache có thể chứa hostname, địa chỉ mạng, mount point, thông tin môi trường tiến trình và metadata nhạy cảm. `jsonfile` **không tự mã hóa nội dung cache khi lưu trên đĩa**. Thư mục phải có owner/ACL phù hợp; nơi lưu cache, backup, artifact CI và thời hạn dọn dữ liệu cần được kiểm soát.

### 7.1. Playbook dùng facts khi cache được bật

**`playbooks/report-os.yml`**

```yaml
---
- name: Báo cáo facts nền tảng của web servers
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: Kiểm tra facts nền tảng được cung cấp
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['architecture'] is defined

    - name: Hiển thị nền tảng
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['os_family'] }},
          {{ ansible_facts['architecture'] }}
```

Với `gathering = smart` và persistent cache, lần chạy đầu thường phải gather, còn lượt tiếp theo có thể dùng dữ liệu cache nếu vẫn hợp lệ. Khi kiểm thử, hãy xem sự kiện Gathering Facts/timing để xác nhận hành vi thực tế của phiên bản Ansible và backend đang dùng.

**Đừng giả định subset trong play buộc cache hiện có phải chứa đúng key bạn vừa muốn.** Một cache do playbook khác tạo với tập facts hẹp có thể thiếu trường mà role cần. Vì vậy luôn xác thực key cần sử dụng; nếu thiếu, gather bổ sung có chủ đích.

### 7.2. Khi nào cache nên đặt riêng cho staging và production?

Nếu một controller quản lý nhiều môi trường, nên có cache connection/namespace hoặc cơ chế backend tách biệt tương ứng. Ví dụ:

```text
.ansible/fact-cache/staging/
.ansible/fact-cache/production/
```

Hai môi trường không nên vô tình dùng chung một cache key `web-01` nếu tên inventory giống nhau nhưng ánh xạ tới hai VM khác nhau.

Dữ liệu cache thường gắn với **danh tính host mà Ansible dùng**; khi inventory thay tên/alias hoặc VM bị thay thế, cách tìm cache có thể thay đổi. Dùng cache tách biệt, quy trình invalidation và thông tin nguồn đáng tin để tránh áp dụng facts của máy cũ lên máy mới.

## 8. Kiểm soát tính mới của cache

Cache có thể giúp nhanh hơn, nhưng dữ liệu cũ có thể gây quyết định sai.

| Loại facts | Khả năng biến động | Khuyến nghị |
| --- | --- | --- |
| `os_family`, `distribution` | Ít thay đổi nếu không rebuild/upgrade OS | Có thể cache theo chính sách, nhưng làm mới sau thay OS |
| `architecture` | Thường ổn định trong vòng đời VM | Có thể cache với nhận diện host đúng |
| `default_ipv4`, địa chỉ/interface | Có thể thay sau đổi network, reboot, replace VM | TTL ngắn hoặc gather mới trước tác vụ mạng |
| Mount/disk facts | Có thể thay khi attach/detach/resize volume | Thu thập mới trước thao tác đĩa/format |
| Memory/CPU facts | Có thể thay khi resize VM hoặc đổi host | Refresh khi cấu hình phụ thuộc tài nguyên |
| `date_time` | Lỗi thời gần như ngay sau thu thập | Không dùng cache làm đồng hồ hiện tại |
| `ansible_env` | Phụ thuộc user/session và môi trường quá trình | Tránh giả định luôn mới; thận trọng với dữ liệu nhạy cảm |

### 8.1. TTL giới hạn thời gian, không chứng minh độ mới tuyệt đối

Nếu `fact_caching_timeout = 1800`, Ansible có thể tái sử dụng facts trong thời hạn đó. Một máy có thể vừa bị đổi cấu hình mạng 2 phút trước nhưng cache vẫn hợp lệ theo TTL. **TTL là chính sách chấp nhận rủi ro stale data, không phải tín hiệu sự kiện đổi cấu hình.**

Đối với quyết định nguy hiểm như chọn block device để format, nên thu thập/kiểm chứng trực tiếp tại thời điểm task chạy, dù cache tổng thể đang hợp lệ.

### 8.2. Chủ động gather lại tại bước nhạy cảm

Ví dụ trước khi xử lý mạng:

```yaml
- name: Lấy thông tin mạng mới trước khi đổi cấu hình
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network

- name: Kiểm tra thông tin default IPv4 có tồn tại
  ansible.builtin.assert:
    that:
      - ansible_facts.get('default_ipv4') is not none
    fail_msg: "Không xác định được default IPv4; dừng trước khi thay mạng"
```

Trong mạng thực tế, cần kiểm tra thêm interface, route/gateway và điều kiện tương ứng, không chỉ có một key. Module `setup` được gọi trực tiếp giúp làm mới nhóm facts được yêu cầu, thay vì hoàn toàn dựa vào cache từ đầu play.

### 8.3. Dọn cache khi host hoặc OS vừa đổi

Có thể dùng meta task:

```yaml
- name: Xóa các facts đã cache của host hiện tại
  ansible.builtin.meta: clear_facts

- name: Thu thập lại facts tối thiểu
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - min
```

`clear_facts` giúp xóa phần facts đã cache và dạng `ansible_facts` của host theo ngữ nghĩa Ansible. Tuy nhiên, **nó không xóa mọi host variable được tạo bởi `set_fact` trong memory cùng lần chạy**; một `set_fact cacheable: true` có thể tạo cả bản host var có ưu tiên cao và bản facts có khả năng lưu cache. Vì vậy, khi có logic phức tạp dùng `set_fact`, đừng giả định `clear_facts` là nút “reset mọi biến”.

Từ CLI có tùy chọn:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/report-os.yml --flush-cache
```

`--flush-cache` yêu cầu xóa fact cache theo phạm vi mà Ansible xử lý cho lần chạy; nó có thể tác động lên nhiều host/tập facts, không chỉ một key. Chỉ dùng khi hiểu phạm vi và chi phí gather lại.

**Sau khi thay VM:** hãy bảo đảm inventory đã trỏ đúng host mới, xóa cache cũ/đổi định danh host và xác minh SSH host key trước khi tin vào dữ liệu cấu hình mới.

## 9. `set_fact cacheable: true` có lợi và rủi ro riêng

`ansible.builtin.set_fact` có thể đánh dấu dữ liệu được tính toán là cacheable:

```yaml
- name: Lưu tên loại ứng dụng đã xác định
  ansible.builtin.set_fact:
    app_tier: backend
    cacheable: true
```

Với backend lưu facts thích hợp, giá trị có thể tồn tại qua những lần chạy. Nhưng đây là **giá trị được playbook đặt**, không phải sự thật được khám phá từ host. Nếu inventory thay role của host từ `backend` sang `frontend`, bản cache cũ có thể không còn đúng.

Một số điểm phải hiểu:

- `set_fact cacheable: true` tạo cách dùng biến trong lượt hiện tại và phiên bản fact có khả năng lưu cache, với mức ưu tiên biến khác nhau.
- Dữ liệu tính toán được cache có thể xung đột với inventory mới hoặc thay đổi role.
- `meta: clear_facts` không tự xóa bản host variable ưu tiên cao của cùng lượt chạy.
- Tránh cache password, token, private key hoặc dữ liệu nhạy cảm chỉ vì muốn dùng lại ở job sau.
- Không dùng cached `set_fact` làm nguồn sự thật duy nhất cho trạng thái dịch vụ cần được xác minh trên host.

Khi một giá trị được xác định từ Git/inventory, thông thường tốt hơn là giữ nó ở **inventory vars hoặc role defaults** thay vì ghi vào fact cache. Cache phù hợp nhất cho dữ liệu tốn chi phí thu thập và có chính sách freshness rõ.

## 10. Fact cache trong CI/CD, AWX và Automation Controller

CI và Controller thường chạy playbook với **Execution Environment** hoặc runner tạm thời. Việc có tệp cache trong một job không bảo đảm job sau vẫn thấy nó.

### 10.1. Runner ephemeral

Nếu mỗi job khởi tạo một VM/container mới, một cache `jsonfile` bên trong workspace sẽ biến mất sau khi job kết thúc (trừ khi có cơ chế lưu riêng). Vì vậy:

- Không kỳ vọng nhiều pipeline độc lập tự hưởng lợi từ `jsonfile` mặc định.
- Cân nhắc việc giảm subset hoặc tắt gather trước khi xây dựng shared cache phức tạp.
- Nếu cần cache xuyên job, chọn backend và quyền truy cập do hệ thống CI hỗ trợ, xác định TTL, isolation và cleanup.
- Đánh giá rủi ro cache poisoning khi các job ít tin cậy cùng dùng một vùng dữ liệu.

Không upload fact cache vào Git artifact công khai để “tái sử dụng” giữa pipeline. Cache có thể chứa topology, IP, biến môi trường và metadata nội bộ.

### 10.2. AWX / Automation Controller

Các job chạy trong EE có cách quản lý filesystem/credential khác so với terminal cá nhân. Cấu hình cache của controller cần dựa trên **tính năng và backend được phiên bản nền tảng hỗ trợ**, không giả định đường dẫn `./.ansible/fact-cache` của repo sẽ được chia sẻ giữa các job.

Nếu AWX/Controller cung cấp cơ chế lưu facts riêng theo Job Template/Inventory, phải kiểm tra quyền đọc, chính sách lưu, thông tin host, thời điểm cập nhật và cách invalidation. Fact được job trước ghi lại không tự bảo đảm đúng cho VM mới của inventory động.

### 10.3. Tách dữ liệu nhạy cảm khỏi cache và log

Với task xử lý Vault, Ansible giải mã bí mật trong runtime. **Vault bảo vệ file khi lưu trữ, không mã hóa mọi dữ liệu trong fact cache**. Không tùy tiện:

```yaml
# Không làm thế này với secret thật!
- name: Sai - đưa token vào fact cache
  ansible.builtin.set_fact:
    app_api_token: "{{ vault_app_api_token }}"
    cacheable: true
```

Nếu thật sự cần dùng secret ở task sau, giữ nó trong phạm vi chạy cần thiết theo mô hình đã thiết kế, dùng `no_log: true` ở các task nhạy cảm, hạn chế quyền file trên host và không cấu hình persistent cache cho giá trị đó.

## 11. Đo baseline và hiệu quả trước/sau thay đổi

Một cải tiến hiệu năng chỉ có ý nghĩa khi:

- Cùng inventory/host subset, cùng kết nối, cùng `forks` và chiến lược chạy.
- Cùng bộ playbook, phiên bản collection/role và tình trạng host tương đương.
- Có thời gian của **Gathering Facts** và tổng wall-clock để xem bước nào được tối ưu.
- Có kiểm tra kết quả cuối (file, service, facts quan trọng) chứ không chỉ rút ngắn thời gian.
- Có ít nhất vài lượt thử để tránh rút kết luận từ một lần mạng bất thường.

Trên controller Linux, có thể dùng:

```bash
# Baseline: full gathering, chưa bật cache có thể sử dụng
time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/baseline.yml --limit staging-web-01

# Tối ưu: tập facts tối thiểu hoặc cache theo chính sách
time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/report-os.yml --limit staging-web-01
```

Ví dụ giả định đã chuẩn bị riêng `baseline.yml` có các task giống `report-os.yml` nhưng `gather_facts: true` và gather mặc định đầy đủ. **Không thể lấy kết quả benchmark từ hai playbook thực hiện task khác nhau** rồi kết luận mọi chênh lệch là do facts; cần bảo đảm phần công việc còn lại tương đương.

Nếu muốn thống kê thời gian theo task, có thể sử dụng callback plugin `ansible.posix.profile_tasks` khi collection tương ứng đã được cài:

```ini
[defaults]
callbacks_enabled = ansible.posix.profile_tasks
```

Cấu hình này chỉ minh họa một lựa chọn cho việc đo task timing; phải kiểm tra phiên bản callback/collection và cách bật trong môi trường cụ thể. Dữ liệu timing của một lượt duy nhất dễ bị ảnh hưởng bởi network, host load, SSH handshake hoặc trạng thái cache.

### Mẫu bảng kết quả cho lab

| Phép thử | Facts được thu thập | Cache | Thời gian tổng (tự đo) | Kiểm tra đúng trạng thái |
| --- | --- | --- | --- | --- |
| A — baseline | Mặc định/toàn bộ | Tắt | Ghi từ lần chạy | PASS/FAIL |
| B — tối thiểu | `!all, min` | Tắt | Ghi từ lần chạy | PASS/FAIL |
| C — on demand | Chỉ host/task cần | Tắt | Ghi từ lần chạy | PASS/FAIL |
| D — cache lần đầu | Theo policy | Bật, chưa có entry | Ghi từ lần chạy | PASS/FAIL |
| E — cache lần sau | Theo policy | Bật, entry còn hạn | Ghi từ lần chạy | PASS/FAIL |
| F — cache hết hạn | Theo policy | Bật, entry hết hạn | Ghi từ lần chạy | PASS/FAIL |

Không điền số giây giả định rồi công bố là kết quả thực tế. Dùng output đã đo từ lab với bộ host đại diện. Nếu sử dụng cache, nên ghi cả mức độ cache hit/miss được quan sát bằng task events hoặc log chẩn đoán được phê duyệt.

## 12. Phân biệt tối ưu đúng với tối ưu gây lỗi

| Tối ưu | Lợi ích có thể có | Rủi ro | Cách kiểm soát |
| --- | --- | --- | --- |
| `gather_facts: false` | Bỏ giai đoạn gather đầu play | Thiếu OS/network facts | Rà soát role, dùng inventory vars hoặc setup theo nhu cầu |
| `gather_subset` | Giảm phạm vi khám phá | Không có key mà task cần | Assert yêu cầu facts, test đa distro |
| `setup` có điều kiện | Chỉ host cần mới gather | Điều kiện sai khiến role không có facts | Unit/integration test và kiểm tra groups |
| `setup.filter` | Giảm field kết quả trả về | Không chắc giảm thời gian khám phá | Phân biệt filter và subset |
| `gathering=smart` + persistent cache | Giảm gather lặp khi cache còn hạn | Dùng thông tin cũ | TTL, invalidation, xác minh trước task nhạy cảm |
| Cache TTL dài | Ít lần gather | Stale network/disk/OS facts | TTL theo loại workload và sự kiện thay đổi |
| Cache dùng chung nhiều môi trường | Tăng reuse, giảm hạ tầng cache | Collision host ID và rò thông tin | Namespace, RBAC, cô lập staging/prod |
| Bỏ health check để chạy nhanh | Giảm thời gian job | Không biết ứng dụng đã sẵn sàng chưa | **Không nên bỏ kiểm tra cần thiết** |

**Mục tiêu không phải ép bằng được thời gian ngắn nhất.** Nếu cần khám phá lại ổ đĩa trước thao tác có nguy cơ mất dữ liệu, chi phí gather nhỏ hơn rất nhiều so với chi phí phục hồi lỗi.

## 13. Bài lab kiểm chứng có kiểm soát

Bài thực hành này yêu cầu một hoặc vài VM Linux staging do bạn quản lý, SSH/Ansible đã kết nối thành công và không chạy vào production.

### 13.1. Tạo inventory lab

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        staging-web-01:
          ansible_host: 192.0.2.31
        staging-web-02:
          ansible_host: 192.0.2.32
      vars:
        ansible_user: automation
```

Đây là địa chỉ tài liệu, không thể được dùng như VM thực. Hãy thay bằng địa chỉ host hợp lệ, cấu hình SSH key và host fingerprint theo chính sách trước khi chạy.

### 13.2. So sánh hai playbook chỉ đọc

**`playbooks/full-facts.yml`**

```yaml
---
- name: Báo cáo OS với gather đầy đủ
  hosts: web
  gather_facts: true

  tasks:
    - name: In OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

**`playbooks/minimum-facts.yml`**

```yaml
---
- name: Báo cáo OS với tập facts tối thiểu
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: In OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

Kiểm tra phạm vi, cú pháp rồi chạy lần lượt:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/full-facts.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/full-facts.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/minimum-facts.yml --syntax-check

time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/full-facts.yml --limit staging-web-01

time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/minimum-facts.yml --limit staging-web-01
```

Nếu đã bật `gathering=smart` và persistent cache từ trước, hai lần có thể **không còn là so sánh full vs subset trên cold host**. Hãy dùng môi trường benchmark riêng không cache hoặc kiểm soát/xóa cache có chủ đích trước phép đo, không làm ảnh hưởng pipeline thật.

### 13.3. Thử cache có TTL

1. Tạo directory `.ansible/fact-cache/staging` với quyền chỉ người chạy đọc/ghi.
2. Bật cấu hình `jsonfile` và `gathering=smart` như mục 7.
3. Chạy `minimum-facts.yml` trên host lab khi cache trống, ghi thời gian và event Gathering Facts.
4. Chạy lại khi cache còn hạn, quan sát xem setup có được bỏ qua và các facts cần thiết có đủ không.
5. Chờ cache hết hạn hoặc chủ động invalidation trong lab; chạy lại và ghi thời gian.
6. So sánh bằng chứng ở từng lượt: kết quả `os_family`, số task thay đổi/thất bại, thời gian và trạng thái cache.

Không nên “thử refresh” bằng cách thay OS hoặc network trên production. Bài lab có thể dùng TTL ngắn hơn nhưng phải thực sự đo, không giả định cache đã hết hạn chỉ vì vừa chờ một khoảng thời gian không được kiểm chứng.

## 14. Những lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| `ansible_facts['os_family'] is undefined` | Tắt gather nhưng task vẫn dùng facts | Bật gather tối thiểu hoặc gọi setup trước task |
| Chạy `gather_facts: false` nhưng vẫn thấy dò OS | Module tự khám phá package manager/init | Kiểm tra behavior của module và phụ thuộc |
| `setup.filter` không giảm thời gian đáng kể | Chỉ lọc key kết quả | Dùng gather_subset để giảm phạm vi nguồn |
| Cache `jsonfile` không được ghi | Directory chưa tồn tại hoặc thiếu quyền | Tạo directory, kiểm tra owner/ACL, config path |
| Cache chỉ có tác dụng trong một job CI | Runner/container mới không giữ state | Cân nhắc backend persistent hoặc giảm gather |
| Facts trên host mới giống máy cũ | Trùng inventory_hostname/cache key sau replace VM | Xóa cache, xác minh identity và scope |
| Network config sai sau reboot | Dùng `default_ipv4` cũ từ cache | Gọi setup network mới trước khi ra quyết định |
| Package tasks lỗi sau khi giảm subset | Role cần key khác hoặc tự động khám phá không phù hợp | Assert requirements, bổ sung subset thích hợp |
| `set_fact cacheable` làm role chọn nhánh cũ | Cache giá trị logic không còn phù hợp | Giữ nguồn sự thật ở inventory, invalidation rõ |
| Cache có thông tin nội bộ trong artifact | Upload nhầm `.ansible/fact-cache` | Loại khỏi artifact, phân quyền và xem xét sự cố |
| Benchmark lúc nhanh lúc chậm | Network/host load, forks, cache state khác | Giữ điều kiện tương đương và thử nhiều lần |
| Lượt chạy nhanh nhưng ứng dụng lỗi | Bỏ gather làm điều kiện sai hoặc bỏ health check | Kiểm tra correctness và readiness sau tối ưu |

### Cách điều tra từng bước

1. Xác định **playbook/role đang cần facts nào** bằng cách xem điều kiện, template và module.
2. Kiểm tra host/inventory và trạng thái fact cache có đang được dùng không.
3. Thử gather trực tiếp với tập tối thiểu và xác nhận key cần có.
4. Nếu nghi stale, xóa/refresh cache **trong phạm vi lab hoặc host đích** theo chính sách.
5. Chạy lại task/role và kiểm tra trạng thái thật của host.
6. Chỉ sau khi correctness đạt, mới so sánh timing.

Tránh chữa lỗi undefined bằng cách khai `default(giá_trị_giả)` cho facts ảnh hưởng quyền, network, package hoặc disk; việc đó có thể biến lỗi phát hiện sớm thành hành động sai trên host.

## 15. Checklist trước khi dùng tối ưu trên production

1. Đã đo **Gathering Facts** thực sự là phần đáng kể của tổng thời gian chưa?
2. Playbook và mọi role/collection phụ thuộc đã được rà soát các facts cần thiết chưa?
3. Tùy chọn `gather_facts: false` có làm task package/service tự khám phá thêm không?
4. `gather_subset` có cấp đủ `os_family`, kiến trúc, network hoặc facts khác cần dùng không?
5. Có kiểm tra các key quan trọng bằng `assert` thay vì giả định không?
6. Nếu bật cache, TTL và cơ chế invalidation có phản ánh vòng đời VM, reboot, network, storage không?
7. Cache staging/production và nhiều tenant đã được cô lập chưa?
8. Fact cache có bị lưu trong Git, CI artifact, image hoặc backup không được bảo vệ không?
9. Runner/EE của CI/AWX có thật sự giữ cache giữa job hay không?
10. Benchmark có cùng host, `forks`, kết nối, role/collection version và nguồn đầu vào không?
11. Có chạy `--list-hosts`, `--syntax-check` và `--check` trong phạm vi hỗ trợ trước khi apply không?
12. Có health/readiness check sau thay đổi và kế hoạch rollback/phục hồi không?

**Kết luận thực hành:** nếu playbook không cần facts, tắt gather là giải pháp đơn giản nhất. Nếu cần một ít facts, chọn subset hoặc gọi `setup` có mục tiêu. Chỉ dùng persistent cache khi giá trị tiết kiệm lớn hơn chi phí quản trị freshness, bảo mật và tính đồng nhất của dữ liệu.

## 16. Bài tập thực hành

**Bài 1 — Nhận diện facts.** Đọc ba playbook: một play chỉ tạo thư mục theo inventory vars, một play chọn package theo `os_family` và một play cấu hình interface theo `default_ipv4`. Với mỗi play, quyết định `gather_facts: false`, minimum subset hay gather network và giải thích.

**Bài 2 — Chạy thử gather tối thiểu.** Trên VM Linux lab được cấp quyền, chạy `full-facts.yml` và `minimum-facts.yml` ở mục 13. Giữ cùng host và điều kiện, ghi thời gian giai đoạn Gathering Facts và tổng wall-clock.

**Bài 3 — On-demand trên một nhóm.** Tạo inventory nhóm `web` và `db`. Chỉ gọi `ansible.builtin.setup` trên `db`; xác nhận web không gather mặc định, DB có `os_family` và play không báo undefined.

**Bài 4 — Bẫy `filter`.** Thử `setup.filter` chỉ trả về `ansible_os_family` và `ansible_distribution`. So sánh với `gather_subset: ['!all', 'min']` để giải thích sự khác biệt giữa giới hạn output và giới hạn công việc khám phá.

**Bài 5 — Cache hit/miss.** Cấu hình `jsonfile` với TTL ngắn trong thư mục lab có quyền hạn chế. Chạy playbook hai lần, quan sát cache. Xóa cache trong lab hoặc chờ TTL hết hạn để kiểm tra một lần gather mới.

**Bài 6 — Fact cũ sau thay đổi.** Trong một tình huống giả lập đổi địa chỉ mạng, giải thích vì sao cached `default_ipv4` có thể sai. Viết task `setup` network trước khi kiểm tra/áp dụng cấu hình kết nối.

**Bài 7 — `set_fact cacheable`.** Đặt một giá trị logic giả lập bằng `set_fact cacheable: true` và xem sự khác biệt với giá trị inventory khi chạy lại. Giải thích vì sao `meta: clear_facts` không xóa bản host variable ưu tiên cao trong cùng run.

**Bài 8 — Thiết kế cho CI/AWX.** Giả sử mỗi job chạy trên container EE mới. Nêu vì sao cache `jsonfile` ở workspace không được tái sử dụng tự động; đề xuất tối ưu subset hoặc backend persistent với quyền, TTL và namespace rõ ràng.

### Câu hỏi tự đánh giá

1. Facts và inventory vars khác nhau ở nguồn dữ liệu nào?
2. `gather_facts: false` bỏ giai đoạn nào? Có chắc mọi module không phát hiện thêm môi trường không?
3. Khi nào `gather_subset` thích hợp hơn tắt gather hoàn toàn?
4. `setup.filter` có tương đương `gather_subset` về chi phí khám phá không?
5. `gathering=smart` có lợi gì khi có fact cache persistent?
6. Cache memory mặc định khác gì với `jsonfile` ở hai lần `ansible-playbook` độc lập?
7. TTL giúp kiểm soát điều gì và tại sao nó không bảo đảm dữ liệu luôn mới?
8. Vì sao không dùng cached network/disk facts mà không xác minh trước thao tác nhạy cảm?
9. `meta: clear_facts` có xóa mọi biến từ `set_fact cacheable: true` trong cùng lượt không?
10. Nếu hai môi trường dùng host alias `web-01`, cache dùng chung có rủi ro gì?
11. Vì sao fact cache cần được bảo vệ dù không cố tình lưu password?
12. Khi benchmark, những biến số nào cần giữ cố định để so sánh có ý nghĩa?

## Ghi nhớ

- **Gathering Facts có chi phí**, nhất là với inventory lớn, kết nối chậm hoặc play nhiều giai đoạn; đo trước khi tối ưu.
- **`gather_facts: false`** phù hợp khi playbook không sử dụng host facts; vẫn phải rà soát hành vi của module và role.
- **`gather_subset` hoặc `ansible.builtin.setup` có điều kiện** giúp lấy đúng nhóm dữ liệu cần dùng; `filter` chỉ giới hạn các key trả về, không nhất thiết cắt giảm chi phí khám phá.
- **Fact cache + `gathering=smart`** có thể tiết kiệm thời gian khi cache còn hạn, nhưng phải quản trị TTL, host identity, invalidation và đường lưu.
- **Cache không phải nguồn sự thật vĩnh viễn**: trước thao tác mạng, đĩa hoặc hệ thống nhạy cảm, thu thập lại thông tin mới và xác minh trạng thái thực tế.
- **An toàn và tính đúng đắn quan trọng hơn tốc độ**: cô lập cache theo môi trường, không lưu secret/facts nhạy cảm vào artifact, thử trên staging và giữ health check sau tối ưu.
