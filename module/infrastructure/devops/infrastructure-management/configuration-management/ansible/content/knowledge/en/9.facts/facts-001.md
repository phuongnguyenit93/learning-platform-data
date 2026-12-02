# Thu thập thông tin máy đích bằng gather_facts và setup

## 1. Mục tiêu bài học

Một playbook Ansible thường phải biết **máy đích đang chạy hệ điều hành nào, kiến trúc gì, có những giao diện mạng nào và sử dụng cơ chế quản lý dịch vụ nào** trước khi đưa ra quyết định cấu hình. Thông tin đó có thể được Ansible thu thập tự động, thay vì điền thủ công trong inventory.

Trong chương **Facts** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, bài học này nối các kiến thức inventory, kết nối, playbook, module và biến Jinja2 với việc tự động hóa cấu hình hạ tầng theo trạng thái thực tế của từng máy. Facts còn giúp thiết kế roles, collections và quy trình kiểm tra thay đổi cho nhiều môi trường nhất quán.

Sau khi hoàn thành, bạn sẽ:

1. Giải thích **facts** là gì, khác **inventory variables** và **magic variables** ra sao.
2. Hiểu cách play keyword `gather_facts` khởi động quá trình thu thập facts và vai trò của module `ansible.builtin.setup`.
3. Chạy `setup` bằng lệnh ad hoc, xem facts trong `ansible_facts` và dùng chúng trong Jinja2, `when` hoặc task `debug`.
4. Chọn phạm vi thu thập bằng `gather_subset`, phân biệt với `filter` và quyết định khi nào dùng `gather_facts: false`.
5. Nhận biết facts thiếu, facts cũ, chi phí thu thập trên nhiều máy, và cách dùng fact caching có kiểm soát.

> **Phạm vi lab:** Các ví dụ chạy được trên `localhost` của control node Linux/macOS có Ansible và Python phù hợp. Khi chuyển sang managed node thực, phải có inventory, kết nối và Python/module runtime tương thích. Ví dụ Windows và thiết bị mạng cần mô-đun facts tương ứng với nền tảng.

## 2. Facts là gì?

**Ansible facts** là dữ liệu mô tả trạng thái quan sát được của một managed node tại thời điểm thu thập, như:

- Hệ điều hành: `distribution`, `distribution_major_version`, `os_family`.
- Hệ thống: `architecture`, `kernel`, `hostname`, `python`.
- Mạng: `interfaces`, `default_ipv4`, địa chỉ và route có thể quan sát được.
- Tài nguyên: thông tin `devices`, `mounts`, bộ nhớ, CPU hoặc môi trường ảo hóa.
- Dịch vụ: loại hệ quản lý dịch vụ `service_mgr`, dùng để chọn module và tham số phù hợp.

Tùy hệ điều hành, quyền truy cập và gói phụ thuộc, không phải mọi fact đều có sẵn. Một máy Linux cực gọn có thể không có tiện ích `ip` cần cho một số network facts; một tài khoản bị giới hạn có thể không đọc được vài thông tin hệ thống.

### Phân biệt ba nhóm dữ liệu

| Nhóm dữ liệu | Nguồn | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| **Fact** | Thu thập từ máy đích qua module facts | `ansible_facts['os_family']` | Mô tả trạng thái máy ở thời điểm thu thập |
| **Inventory variable** | Inventory, `host_vars`, `group_vars`, inventory plugin | `ansible_host`, `ansible_user`, `app_env` | Khai báo cách kết nối, nhóm và cấu hình dự kiến |
| **Magic variable** | Do engine Ansible cung cấp | `inventory_hostname`, `groups`, `hostvars` | Mô tả ngữ cảnh thực thi hoặc tập host |

Ví dụ, host có alias `app01` trong inventory và biến `ansible_host=192.0.2.11`. Hệ điều hành thực báo hostname `app-prod-01` thì:

- `inventory_hostname` là `app01`, ngay cả khi chưa thu thập facts.
- `ansible_host` là địa chỉ để Ansible kết nối, do inventory cung cấp.
- `ansible_facts['hostname']` sau khi thu thập có thể là `app-prod-01`.

Các biến này **không phải ba cách viết của cùng một giá trị**. Dùng sai loại dữ liệu có thể khiến template, cấu hình monitoring hay phân nhánh playbook tạo ra kết quả khác mong muốn.

## 3. Luồng tự động thu thập facts

Trong một play Ansible thông thường, việc thu thập facts tự động được bật theo mặc định. Trước khi chạy các task trong `tasks:`, Ansible thực hiện bước `Gathering Facts` trên những host của play.

Về mặt cấu trúc, **`gather_facts` là play keyword**; khi được bật, Ansible sử dụng action/module `ansible.builtin.gather_facts` để chạy các fact modules đã được cấu hình. Với môi trường thông thường, **module mặc định là `ansible.builtin.setup`**. Điều này cho phép tùy chỉnh fact modules cho một số nền tảng mà vẫn giữ giao diện `gather_facts: true` ở cấp play.

```mermaid
flowchart TD
    A["Đọc inventory và hosts pattern"] --> B["Chọn managed nodes"]
    B --> C{"Play có gather_facts bật?"}
    C -->|Có| D["gather_facts action"]
    D --> E["Fact modules được cấu hình; mặc định setup"]
    E --> F["Kết nối, thu thập thông tin trên máy đích"]
    F --> G["Lưu facts theo host trong ansible_facts"]
    C -->|Không| H["Bỏ qua thu thập tự động"]
    G --> I["Thực thi các task của play"]
    H --> I
    I --> J["Có thể gọi setup thủ công để bổ sung/làm mới facts"]
```

Ví dụ play chỉ đọc thông tin hệ điều hành:

```yaml
---
- name: Xem thông tin hệ điều hành
  hosts: linux
  gather_facts: true

  tasks:
    - name: In hệ điều hành và phiên bản
      ansible.builtin.debug:
        msg: >-
          {{ ansible_facts['distribution'] }}
          {{ ansible_facts['distribution_version'] }}
```

Ở đây `gather_facts: true` nằm **ngang cấp** `hosts:` và `tasks:`, không phải là một task hay tham số của `debug`. Việc thu thập diễn ra trước task `debug`, nên các facts phù hợp có thể được đọc ngay trong task đầu tiên.

### `gather_facts` và `setup` khác nhau thế nào?

| Thành phần | Cấp sử dụng | Vai trò chính |
| --- | --- | --- |
| `gather_facts: true/false` | **Play keyword** | Bật/tắt việc thu thập facts **tự động trước các task** |
| `ansible.builtin.gather_facts` | Module/action | Điều phối một hoặc nhiều fact modules được cấu hình |
| `ansible.builtin.setup` | Module | Thu thập các system facts phổ biến trên máy đích; có `gather_subset`, `filter`, `gather_timeout` |
| `ansible_facts` | Dictionary theo host | Nơi playbook có thể đọc phần lớn facts đã thu thập |
| `gather_subset`, `gather_timeout` ở cấp play | **Play keywords** | Truyền lựa chọn thu thập cho fact plugin/action tương ứng |

Không nên nhầm `ansible.builtin.setup` với tiện ích `setup` của hệ điều hành hoặc quy trình cài đặt Ansible. Đây là một **module thu thập dữ liệu**, thường không chủ động thay đổi cấu hình máy đích.

## 4. Điều kiện để thu thập facts thành công

Trên Linux/Unix với kết nối SSH thông thường, cần bảo đảm:

1. Control node có Ansible và Python tương thích. Kiểm tra `ansible --version`.
2. Host xuất hiện trong inventory và Ansible xác định đúng alias, địa chỉ, user, port và connection plugin.
3. Máy đích cho phép Ansible kết nối/xác thực, ví dụ SSH.
4. Managed node có Python được phiên bản `ansible-core` hỗ trợ; interpreter cần có thể thực thi module.
5. Tài khoản truy cập được các thông tin hệ thống mà nhóm facts yêu cầu; một số thông tin đặc biệt có thể cần nâng quyền hoặc công cụ hệ thống bổ sung.

`ansible.builtin.ping` thường là kiểm tra nền tảng cho kết nối và khả năng thực thi module Python trước khi thu thập một tập facts lớn:

```bash
ansible -i 'localhost,' localhost -c local -m ansible.builtin.ping
```

Phản hồi `"ping": "pong"` xác nhận Ansible có thể chạy module tại đích thử nghiệm. Nó **không phải ICMP ping** và cũng chưa chứng minh mọi fact sẽ thu thập được. `setup` có thể đòi hỏi đọc thêm nguồn thông tin nên vẫn có thể gặp lỗi hoặc trả về thiếu trường.

## 5. Lab 1: chạy `setup` bằng lệnh ad hoc

Bạn có thể khám phá facts ngay trong shell control node Linux/macOS (hoặc shell Linux dùng để thực hành):

```bash
ansible --version

# In tất cả facts của localhost (đầu ra có thể rất dài)
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup
```

Giải thích:

- `-i 'localhost,'` đưa một host vào inventory trực tiếp; dấu phẩy xác định đây là danh sách host, không phải đường dẫn file.
- `localhost` là host pattern cần nhắm tới.
- `-c local` yêu cầu kết nối local, không qua SSH.
- `-m ansible.builtin.setup` gọi module facts của collection `ansible.builtin`.

Kết quả rút gọn mang tính minh họa:

```text
localhost | SUCCESS => {
    "ansible_facts": {
        "ansible_architecture": "x86_64",
        "ansible_distribution": "Ubuntu",
        "ansible_distribution_major_version": "24",
        "ansible_os_family": "Debian",
        "ansible_python_version": "3.12.3"
    },
    "changed": false
}
```

Các giá trị Ubuntu/architecture/Python ở đây **chỉ là ví dụ**, không phải cấu hình được giả định cho máy người học. Facts thực tế phụ thuộc máy, bản hệ điều hành và lựa chọn thu thập. Kết quả `changed: false` cho thấy module `setup` không báo đã thay đổi cấu hình hệ thống.

### Đọc đúng các khóa được trả về

Trong **kết quả thô của module `setup`** khi gọi ad hoc, bạn thường thấy:

```text
ansible_facts:
  ansible_distribution: Ubuntu
  ansible_os_family: Debian
  ansible_hostname: lab01
```

Nhưng trong một **playbook sau khi facts đã được Ansible đưa vào biến host**, có thể truy cập:

```jinja2
{{ ansible_facts['distribution'] }}
{{ ansible_facts['os_family'] }}
{{ ansible_facts['hostname'] }}
```

Đây là cách truy cập **dictionary `ansible_facts` sau khi Ansible xử lý facts**, nơi các tên thường đã được bỏ tiền tố `ansible_`. Theo mặc định, Ansible còn có thể đưa một số facts ra dạng biến top-level như `ansible_distribution`, nhưng hành vi đó có thể tắt bằng cấu hình `INJECT_FACTS_AS_VARS`. Để playbook rõ ràng, ưu tiên `ansible_facts['distribution']` và tra cứu đúng tên khóa thực tế.

**Tránh suy đoán:** không phải mọi fact nhìn thấy trong đầu ra `setup` đều tồn tại trên mọi nền tảng. Kiểm tra `is defined` hoặc dùng `default(...)` khi điều kiện hệ thống có thể khác nhau.

### Thu hẹp thông tin được in ra

Khi chỉ cần biết bản phân phối Linux:

```bash
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'
```

Kết quả sẽ tập trung vào những khóa facts có tên phù hợp `ansible_distribution*`, ví dụ tên hệ điều hành và phiên bản. Mẫu lọc là **shell-style wildcard** (dùng `fnmatch`), khác với biểu thức chính quy thông thường.

## 6. Lab 2: playbook thu thập facts tự động

Tạo file `facts-auto.yml` từ nội dung sau:

```yaml
---
- name: Thử gather_facts trên chính control node
  hosts: localhost
  connection: local
  gather_facts: true

  tasks:
    - name: Kiểm tra đã có fact về hệ điều hành
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['distribution'] is defined
        fail_msg: "Thiếu facts hệ điều hành từ setup"

    - name: In tên máy và hệ điều hành
      ansible.builtin.debug:
        msg: >-
          Inventory alias={{ inventory_hostname }},
          system hostname={{ ansible_facts['hostname'] | default('unknown') }},
          OS={{ ansible_facts['distribution'] }},
          family={{ ansible_facts['os_family'] }}

    - name: Thử điều kiện dựa trên family
      ansible.builtin.debug:
        msg: "Đây là một máy thuộc OS family Debian"
      when: ansible_facts['os_family'] == 'Debian'
```

Chạy kiểm tra cú pháp và host trước:

```bash
ansible-playbook -i 'localhost,' facts-auto.yml --syntax-check
ansible-playbook -i 'localhost,' facts-auto.yml --list-hosts
```

Sau đó thực thi:

```bash
ansible-playbook -i 'localhost,' facts-auto.yml
```

Bạn sẽ thấy một bước `Gathering Facts` trước `TASK [Kiểm tra đã có fact về hệ điều hành]`. Kết quả câu `when` phụ thuộc máy đang chạy: nếu không thuộc `Debian` family thì task sẽ được đánh dấu `skipped`. Đây là hành vi đúng.

### Phân biệt alias inventory và hostname hệ thống

Trong lab, cả hai giá trị có thể đều là localhost hoặc khác nhau. `inventory_hostname` đến từ tên host trong inventory và **không yêu cầu chạy `setup`**; `ansible_facts['hostname']` lấy từ hệ điều hành thực sau khi thu thập. Khi dùng dynamic inventory, alias có thể dựa trên instance ID hoặc tên do cloud cung cấp, nên khác hostname trong OS.

## 7. Lab 3: tắt thu thập tự động và gọi `setup` khi cần

Đôi khi play chỉ muốn dùng thông tin inventory hoặc một số task rất đơn giản. Trong trường hợp đó, bạn có thể tắt `gather_facts` để không tốn thời gian thu thập tự động:

```yaml
---
- name: Chỉ thu thập facts theo yêu cầu
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Vẫn xem được alias từ inventory
      ansible.builtin.debug:
        msg: "Host trong inventory: {{ inventory_hostname }}"

    - name: Chỉ thu thập thông tin distribution
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution
        filter:
          - 'ansible_distribution*'

    - name: In thông tin vừa thu thập
      ansible.builtin.debug:
        msg: >-
          Distro={{ ansible_facts['distribution'] | default('unknown') }},
          version={{ ansible_facts['distribution_version'] | default('unknown') }}
```

Lưu file này thành `facts-on-demand.yml` và chạy trong **một lệnh riêng** để tránh nhầm facts còn lại từ playbook trước:

```bash
ansible-playbook -i 'localhost,' facts-on-demand.yml --syntax-check
ansible-playbook -i 'localhost,' facts-on-demand.yml
```

Khác với `facts-auto.yml`, play này không tự có bước `Gathering Facts` ở đầu. Module `ansible.builtin.setup` chỉ chạy **tại vị trí task đã khai báo**, rồi facts tương ứng được cập nhật cho những task phía sau.

**Điểm cần hiểu:** `gather_facts: false` chỉ tắt **thu thập tự động của play**. Nó không cấm bạn chạy `setup` hoặc module facts khác một cách tường minh. Nó cũng không tự xóa facts đã tồn tại từ play trước trong cùng lần chạy, hoặc facts tải từ cache; vì vậy đừng lấy việc “vẫn thấy một fact” làm bằng chứng rằng play đang thu thập mới.

### Khi nào nên dùng mỗi cách?

| Nhu cầu | Cách làm | Lợi ích / đánh đổi |
| --- | --- | --- |
| Playbook cấu hình bình thường, cần nhiều dữ liệu hệ thống | `gather_facts: true` | Facts sẵn trước task; tốn thời gian thu thập |
| Cần facts khi play đã bắt đầu hoặc hệ thống vừa thay đổi | Gọi `ansible.builtin.setup:` trong `tasks` | Có thể thu thập/làm mới tại điểm mong muốn |
| Job chỉ cần inventory variables, không cần trạng thái OS | `gather_facts: false` | Giảm chi phí ban đầu nhưng không được dựa vào facts chưa có |
| Cụm lớn chỉ cần vài loại facts | Chọn `gather_subset` phù hợp | Giảm khối lượng thu thập, phải kiểm tra facts bắt buộc còn sẵn |
| Chỉ muốn xem vài khóa facts trên CLI | `setup` kèm `filter` | Giảm dữ liệu trả về/hiển thị, không nhất thiết giảm công việc thu thập |

## 8. `gather_subset` và `filter` không thay thế nhau

Hai lựa chọn này được hỗ trợ bởi module `ansible.builtin.setup`, nhưng tác động ở **hai giai đoạn khác nhau**.

| Tùy chọn | Tác động chính | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| `gather_subset` | Giới hạn **nhóm thông tin cần thu thập** | `['!all', '!min', 'distribution']` | Giúp giảm việc thực hiện các bước thu thập không cần thiết |
| `filter` | Lọc **khóa facts được trả về** theo mẫu tên | `['ansible_distribution*']` | Chỉ lọc cấp khóa đầu tiên dưới `ansible_facts`; không phải query vào đối tượng lồng sâu |

### 8.1. Các giá trị `gather_subset` thường dùng

| Giá trị | Ý nghĩa |
| --- | --- |
| `all` | Thu thập tất cả subset mà module có thể thu thập theo mặc định |
| `'!all'` | Chỉ thu thập tập **min** mặc định, bỏ các subset bổ sung |
| `'!all', '!min'` | Bỏ cả tập min; có thể bổ sung subset cần thiết phía sau |
| `distribution` | Nhóm dữ liệu phân phối hệ điều hành |
| `network` | Nhóm thông tin mạng; kết quả phụ thuộc công cụ, quyền và nền tảng |
| `hardware` | Nhóm phần cứng, bộ nhớ, thiết bị tùy nền tảng |
| `'!hardware'` | Bỏ nhóm phần cứng khi dùng với tập thu thập rộng hơn |

Ví dụ **chỉ chọn nhóm distribution và bỏ min**:

```yaml
- name: Thu thập nhóm fact về distribution
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
```

Ví dụ **thu thập tập min**:

```yaml
- name: Thu thập tập facts tối thiểu
  ansible.builtin.setup:
    gather_subset:
      - '!all'
```

Ví dụ **thu thập tập min và bổ sung network**:

```yaml
- name: Thu thập một phần facts về mạng
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - network
```

Có thể áp dụng `gather_subset` ngay tại **cấp play** cho bước thu thập tự động:

```yaml
---
- name: Chỉ lấy nhóm facts cần thiết từ đầu play
  hosts: linux
  gather_facts: true
  gather_subset:
    - '!all'
    - network
  gather_timeout: 20

  tasks:
    - name: In network fact nếu đã được thu thập
      ansible.builtin.debug:
        msg: >-
          {{ ansible_facts.get('default_ipv4', {}).get('address', 'unavailable') }}
```

`gather_timeout` ở cấp play điều chỉnh thời gian chờ được truyền qua fact gathering. Nó không thay thế timeout kết nối SSH và không bảo đảm sửa được lỗi unreachable. Các fact modules khác có thể hỗ trợ subset và timeout khác nhau; chọn tùy chọn phù hợp tài liệu của fact module thực tế.

### 8.2. Ví dụ kết hợp `filter` và `gather_subset`

```yaml
- name: Thu thập distribution và chỉ trả về khóa bắt đầu bằng ansible_distribution
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
    filter:
      - 'ansible_distribution*'
```

Nếu chỉ thêm `filter: ['ansible_distribution*']` mà giữ nguyên `gather_subset` mặc định, module vẫn có thể phải **thu thập nhiều nhóm facts** trước khi lọc kết quả. Vì vậy muốn giảm chi phí thực thi, ưu tiên điều chỉnh `gather_subset` trước.

Với Windows, tài liệu `ansible.builtin.setup` nêu **`filter` chưa được hỗ trợ theo cùng cách như trên POSIX**. Không dùng kết quả thử filter Linux làm giả định cho Windows.

## 9. Dùng facts trong điều kiện, template và role

Một ứng dụng thông dụng là cấu hình hệ thống theo OS family:

```yaml
---
- name: Chọn đường dẫn theo họ hệ điều hành
  hosts: linux
  gather_facts: true

  tasks:
    - name: Dành cho máy Debian family
      ansible.builtin.debug:
        msg: "Sẽ dùng quy ước cấu hình dành cho Debian"
      when: ansible_facts.get('os_family') == 'Debian'

    - name: Dành cho máy RedHat family
      ansible.builtin.debug:
        msg: "Sẽ dùng quy ước cấu hình dành cho RedHat"
      when: ansible_facts.get('os_family') == 'RedHat'
```

Đây là ví dụ **chỉ in thông báo**, không cài package hoặc thay đổi máy. Trong role thực tế, bạn có thể dùng facts để chọn package name, file template hoặc service manager thích hợp, sau đó chạy module phù hợp.

Dùng facts trong chuỗi Jinja2:

```yaml
- name: In bản tóm tắt máy
  ansible.builtin.debug:
    msg: >-
      {{ inventory_hostname }} chạy
      {{ ansible_facts.get('distribution', 'unknown') }}
      trên kiến trúc {{ ansible_facts.get('architecture', 'unknown') }}
```

Một ví dụ điều kiện cần kiểm tra facts trước:

```yaml
- name: Chỉ thực hiện kiểm tra khi có thông tin route IPv4
  ansible.builtin.debug:
    msg: "{{ ansible_facts['default_ipv4']['address'] }}"
  when:
    - ansible_facts['default_ipv4'] is defined
    - ansible_facts['default_ipv4']['address'] is defined
```

**Lưu ý:** mạng container, máy không có default route hoặc máy thiếu công cụ hệ thống có thể không có `default_ipv4` hợp lệ. Nếu không xử lý trường thiếu, template có thể lỗi hoặc task bị đánh giá sai.

### Facts của host khác qua `hostvars`

Trong một hệ thống nhiều máy, bạn có thể tham khảo facts của một host khác:

```jinja2
{{ hostvars['db01']['ansible_facts']['os_family'] }}
```

Biểu thức này chỉ an toàn khi **`db01` nằm trong inventory** và facts của nó **đã được thu thập ở một play trước hoặc đã có trong cache**. `hostvars` tự nó không kích hoạt kết nối để thu thập facts của mọi host. Khi phụ thuộc dữ liệu giữa nhiều play, phải lập thứ tự thu thập, kiểm tra sự tồn tại của facts và cân nhắc độ cũ của cache.

## 10. Fact caching: tối ưu có điều kiện

Facts thường được giữ trong **bộ nhớ** của lần chạy Ansible hiện tại. Mặc định, cache plugin `memory` không lưu bền vững qua nhiều lượt chạy độc lập. Với hàng trăm hoặc hàng nghìn máy, thu thập lặp lại toàn bộ facts có thể tăng đáng kể thời gian và tải lên máy đích.

Ansible hỗ trợ **fact cache plugin** như `ansible.builtin.jsonfile` để giữ facts giữa các lượt chạy:

```ini
# ansible.cfg - ví dụ dành cho runner Linux có thư mục cache được quản lý
[defaults]
fact_caching = ansible.builtin.jsonfile
fact_caching_connection = /var/lib/ansible/fact-cache
fact_caching_timeout = 3600
```

Đây là ví dụ cấu hình, **không tự tạo thư mục cache**. Trước khi dùng, phải cấp quyền hợp lý cho runner trên đường dẫn đã chọn và hiểu cách Ansible đọc `ansible.cfg`. Không đặt file cache vào thư mục public hoặc thư mục trong repo được commit.

Ý nghĩa:

- `fact_caching` chọn plugin lưu trữ.
- `fact_caching_connection` là nơi lưu dữ liệu, trong ví dụ là đường dẫn trên **control node/runner**.
- `fact_caching_timeout` là thời gian hết hạn tính bằng giây, ở đây `3600` giây.

**Đánh đổi:** cache giảm số lần thu thập nhưng facts có thể **cũ** sau khi máy đổi IP, nâng hệ điều hành, thêm volume hoặc thay cấu hình mạng. Với task cần trạng thái mới, hãy gọi `setup` rõ ràng tại thời điểm cần thiết và kiểm tra kết quả. Không được coi cache là một cơ sở dữ liệu giám sát thời gian thực.

**Fact cache khác inventory cache:** fact cache lưu thông tin thu được *từ managed nodes*; inventory cache lưu kết quả *phát hiện host từ nguồn inventory động*. Chúng có thể dùng plugin tương tự nhưng mục đích và chính sách làm mới khác nhau.

Cẩn trọng với dữ liệu được lưu: facts có thể chứa hostname, địa chỉ mạng, mount points, thông tin môi trường hoặc dữ liệu hạ tầng nội bộ. Phải phân quyền, kiểm soát thời gian lưu và tránh xuất toàn bộ `ansible_facts` ra log công khai.

## 11. Làm mới facts khi máy thay đổi

Một playbook dài có thể thay đổi cấu hình mạng, cài package, thay hostname hoặc mount filesystem sau khi `Gathering Facts` đầu play đã hoàn tất. Facts thu thập ban đầu phản ánh **trạng thái tại thời điểm cũ**.

Bạn có thể gọi `setup` lại sau thay đổi:

```yaml
- name: Làm mới facts về mạng sau khi cấu hình được cập nhật
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - network

- name: Quan sát địa chỉ IPv4 mặc định mới
  ansible.builtin.debug:
    msg: >-
      {{ ansible_facts.get('default_ipv4', {}).get('address', 'unavailable') }}
```

Đây chỉ là bước **đọc lại thông tin**; nó không thiết lập lại route hoặc IP. Khi thay đổi kết nối trên máy thật, cần quy trình riêng để tránh mất SSH/WinRM giữa chừng.

Một ví dụ khác là `ansible_facts['date_time']`: giá trị này biểu diễn thời gian **được thu thập**, có thể không còn hiện tại ở cuối một playbook chạy nhiều giờ. Khi cần thời gian thực tại điểm chạy, dùng cách lấy thời gian phù hợp tại thời điểm đó; không giả định fact đã thu thập là đồng hồ liên tục cập nhật.

## 12. Fact module và hệ điều hành không đồng nhất

Các facts sẵn có và cơ chế thu thập phụ thuộc nền tảng:

| Đích quản lý | Cách tiếp cận | Điểm cần lưu ý |
| --- | --- | --- |
| **Linux/Unix qua SSH** | `ansible.builtin.setup`, `gather_facts: true` | Cần Python phù hợp và các tiện ích hệ thống cho một số nhóm facts |
| **Windows** | Fact gathering được điều phối theo connection/platform; có `ansible.windows.setup` | Cần collection và quyền/kết nối Windows phù hợp; cấu trúc/khả năng `filter` có khác biệt |
| **Thiết bị mạng** | Fact modules của collection nền tảng (ví dụ `*_facts`) và fact gathering tương ứng | Không mặc định có shell/Python như máy Linux; xem `gather_subset` được module đó hỗ trợ |
| **localhost** | `connection: local`, `ansible.builtin.setup` | Thu thập thông tin của **chính máy chạy**, không phải remote managed node |

Ví dụ lệnh dành cho một nhóm Windows **đã được cấu hình kết nối hợp lệ**:

```bash
ansible-galaxy collection list ansible.windows
ansible -i windows.ini windows -m ansible.windows.setup
```

Nhóm `windows` và file `windows.ini` ở đây chỉ là tên minh họa; bạn phải có inventory Windows thực tế và connection plugin hoạt động. Không chạy `setup` Linux chỉ vì module cùng tên và giả định mọi fact/option giống nhau.

Thiết bị mạng thường cung cấp facts riêng như interface, platform hoặc network resources qua các collections tương ứng. Với mạng, chọn connection và module theo nền tảng thiết bị; không áp dụng máy móc ví dụ `Linux/localhost`.

## 13. Chẩn đoán lỗi thu thập facts

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `UNREACHABLE` tại `Gathering Facts` | Sai inventory, mạng/SSH/WinRM, user, key hoặc quyền kết nối | Kiểm tra `ansible-inventory`, phương thức kết nối và phép thử Ansible ping phù hợp |
| `MODULE FAILURE` hoặc `/usr/bin/python: not found` | Python trên managed node thiếu, không hợp dải hỗ trợ hoặc interpreter được phát hiện sai | Dùng `raw`/SSH kiểm tra Python; nếu cần chọn `ansible_python_interpreter` đúng |
| `ansible_facts[...] is undefined` | `gather_facts: false`, subset/filter loại bỏ khóa cần, module lỗi hoặc fact không tồn tại trên OS | Xem `ansible_facts.keys()` có kiểm soát; chọn subset và kiểm tra `is defined` |
| Không có network facts mong đợi | Thiếu `iproute2`/tiện ích hệ thống, container hạn chế hoặc không có default route | Đọc `setup` output và package của máy đích; không giả định mọi interface hiện diện |
| Fact hostname khác alias trong inventory | `inventory_hostname` là alias, fact lấy từ OS thực | Chọn đúng nguồn dữ liệu cho mục đích cấu hình |
| Thu thập chậm trên nhóm lớn | Thu thập quá nhiều subset, timeout, độ trễ kết nối hoặc thiếu tối ưu cache | Đo thời gian thực tế; giảm `gather_subset` và dùng cache có thời hạn nếu phù hợp |
| Facts cũ sau thay đổi mạng | `setup` chỉ chạy đầu play hoặc facts lấy từ cache | Gọi `setup` tại điểm cần cập nhật, đánh giá TTL |
| Task chạy dù thiếu facts | Điều kiện Jinja2/`when` mặc định hoặc dữ liệu có trước từ play khác/cache | Kiểm tra nguồn và thời điểm thu thập; thêm assertion khi yêu cầu facts mới |

Để quan sát cụ thể:

```bash
# Xác minh Ansible runtime
ansible --version

# Test kết nối và khả năng chạy module (Linux/localhost)
ansible -i 'localhost,' localhost -c local -m ansible.builtin.ping

# Chỉ xem nhóm facts về distribution
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all,!min,distribution filter=ansible_distribution*'
```

Khi chạy trên VM Linux thực, thay `localhost` bằng host pattern và `-i` phù hợp, bỏ `-c local` nếu kết nối dùng SSH. Thêm `-vvv` khi cần truy vết lỗi, nhưng lưu ý verbose logs và facts có thể chứa metadata nhạy cảm. Đừng chuyển toàn bộ `setup` output hoặc fact cache sang nơi mọi người đều đọc được.

### Có nên luôn bỏ qua lỗi gathering facts để chạy tiếp?

Không nên dùng một cơ chế bỏ lỗi chung để biến thiếu facts thành thành công giả. Nếu role phụ thuộc `ansible_facts['os_family']` để chọn gói phần mềm, tiếp tục trong khi không biết OS có thể dẫn đến cấu hình sai. Cách tốt hơn là thu hẹp subset đúng nhu cầu, khắc phục nguồn lỗi và **assert điều kiện tiên quyết** trước tác vụ thay đổi.

Ngược lại, nếu play không cần bất kỳ fact nào (ví dụ chỉ dùng inventory để gọi một API hoặc kiểm tra metadata), tắt `gather_facts` ngay từ đầu sẽ rõ ý nghĩa hơn.

## 14. Bài tập tự luyện có hướng dẫn

### Bài 1: Phân biệt giá trị

Inventory có alias `node-a`, `ansible_host=192.0.2.10`. `setup` trả `ansible_hostname: app01`.

**Câu hỏi:** Ba giá trị `inventory_hostname`, `ansible_host` và `ansible_facts['hostname']` là gì?

**Đáp án:** lần lượt là `node-a`, `192.0.2.10` và `app01`. Alias và thông tin kết nối nằm trong inventory, còn hostname OS lấy từ fact.

### Bài 2: Vì sao không có Gathering Facts?

Playbook bắt đầu:

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Hiển thị alias
      ansible.builtin.debug:
        var: inventory_hostname
```

**Câu hỏi:** Vì sao không xuất hiện bước `Gathering Facts`, và tác vụ `debug` có chạy không?

**Đáp án:** `gather_facts: false` tắt bước tự động. `inventory_hostname` là magic variable có sẵn từ inventory nên vẫn có thể in, không cần facts.

### Bài 3: Phân biệt `filter` và `gather_subset`

Người học muốn tối ưu play chỉ cần thông tin distribution. Hai phương án:

- A: `setup` mặc định với `filter: ['ansible_distribution*']`.
- B: `setup` với `gather_subset: ['!all', '!min', 'distribution']` và filter tương ứng.

**Câu hỏi:** Phương án nào giảm phạm vi thu thập?

**Đáp án:** **B**. `gather_subset` hạn chế nhóm công việc thu thập; `filter` chủ yếu giảm số khóa trả về. Phải đo thực tế nếu muốn chứng minh cải thiện hiệu năng trên hệ thống cụ thể.

### Bài 4: Bảo vệ task trước facts thiếu

Viết một task chỉ in default IPv4 khi fact đó có giá trị.

**Đáp án tham khảo:**

```yaml
- name: In địa chỉ IPv4 khi sẵn có
  ansible.builtin.debug:
    msg: "{{ ansible_facts['default_ipv4']['address'] }}"
  when:
    - ansible_facts['default_ipv4'] is defined
    - ansible_facts['default_ipv4']['address'] is defined
```

### Bài 5: Tránh dùng fact cũ

Một job chạy hai giờ, lấy `ansible_facts['date_time']` từ đầu play để ghi timestamp ở task cuối. Sau đó máy được đổi địa chỉ mạng và job cũng đọc lại `default_ipv4` cũ.

**Câu hỏi:** Có hai vấn đề gì?

**Đáp án:** facts phản ánh thời điểm thu thập, nên `date_time` không còn là thời gian hiện tại và `default_ipv4` có thể phản ánh trạng thái mạng cũ. Thu thập lại facts cần thiết hoặc lấy thời gian tại đúng thời điểm ghi log; không trông chờ facts tự cập nhật liên tục.

### Checklist hoàn thành

- [ ] Giải thích được `gather_facts` là play keyword còn `setup` là module.
- [ ] Chạy `setup` trên `localhost` và phân biệt kết quả thô với `ansible_facts` dùng trong playbook.
- [ ] Viết được playbook có `gather_facts: true` và một playbook `gather_facts: false` gọi `setup` thủ công.
- [ ] Dùng `gather_subset` để giảm phạm vi thu thập, không nhầm với `filter`.
- [ ] Truy cập facts an toàn khi fact có thể không tồn tại.
- [ ] Hiểu fact caching, vòng đời dữ liệu và nguyên nhân facts trở nên cũ.
- [ ] Biết chọn fact module phù hợp khi đích là Windows hoặc thiết bị mạng.

## 15. Tài liệu chính thức để tra cứu

1. [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html): facts, truy cập qua `ansible_facts`, `hostvars`, fact caching và local facts.
2. [`ansible.builtin.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html): tham số `filter`, `gather_subset`, `gather_timeout` và khả năng theo nền tảng.
3. [`ansible.builtin.gather_facts` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/gather_facts_module.html): action điều phối fact modules và hành vi mặc định dùng `setup`.
4. [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `gather_facts`, `gather_subset`, `gather_timeout` ở cấp play.
5. [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache/jsonfile.html): vòng đời và cấu hình fact cache/inventory cache.
6. [`ansible.builtin.jsonfile` cache plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/jsonfile_cache.html): nơi lưu, thời gian hết hạn cache.
7. [`ansible.windows.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/setup_module.html): fact gathering cho Windows.
8. [Ansible — Gathering facts from network devices](https://docs.ansible.com/projects/ansible/latest/network/getting_started/first_playbook.html): lựa chọn fact module cho thiết bị mạng.

**Điểm cần ghi nhớ:** `gather_facts` quyết định **thời điểm thu thập tự động**; `ansible.builtin.setup` thực hiện **việc lấy facts**; `ansible_facts` đưa dữ liệu đó vào playbook. Chỉ thu thập những thông tin thật sự cần, kiểm tra dữ liệu trước khi dùng và làm mới facts khi trạng thái máy thay đổi để giảm rủi ro cấu hình sai trên nhiều host.
