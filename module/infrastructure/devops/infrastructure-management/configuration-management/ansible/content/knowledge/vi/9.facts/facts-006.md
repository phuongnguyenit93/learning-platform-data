# Hiểu inventory_hostname, group_names, groups và hostvars

## Mục tiêu bài học

Trong chương **Facts** của Ansible, bạn sẽ thường gặp bốn biến đặc biệt khi viết playbook, roles, điều kiện và template Jinja2: `inventory_hostname`, `group_names`, `groups` và `hostvars`. Sau bài học, bạn có thể:

- Giải thích ý nghĩa và **kiểu dữ liệu** của từng biến, phân biệt với facts do `setup` thu thập trên managed node.
- Xác định host hiện tại bằng `inventory_hostname`, so sánh với `ansible_host` và hostname thực tế của hệ điều hành.
- Kiểm tra một host thuộc nhóm nào bằng `group_names`; liệt kê host trong một nhóm bằng `groups`.
- Truy cập biến inventory của **host khác** bằng `hostvars` và xác định điều kiện cần có để đọc facts hệ thống của host đó.
- Kết hợp `groups` và `hostvars` để tạo danh sách endpoint cho load balancer hoặc template cấu hình mà không phải hardcode địa chỉ máy.
- Phát hiện lỗi khi group/host không tồn tại, facts chưa được thu thập, hoặc một play chạy với `--limit`, `serial` và `delegate_to`.
- Xây dựng phép kiểm tra inventory cục bộ trước khi triển khai playbook và quản lý cấu hình trên nhiều máy.

Bài học nằm trong module Ansible về **tự động hóa cấu hình hạ tầng** qua inventory, kết nối, playbook, Jinja2, roles và collections. Khi nhiều máy cùng tham gia một dịch vụ, Ansible cần biết *host hiện tại là ai*, *thuộc các nhóm nào*, *nhóm có những host nào*, và *host khác được khai báo biến gì*. Bốn biến trên giúp trả lời chính xác các câu hỏi đó.

## 1. Bốn biến này là gì? Có phải system facts không?

Ansible cung cấp một số **magic variables** (biến đặc biệt do Ansible quản lý) mô tả ngữ cảnh thực thi và cấu trúc inventory. Bốn biến trong bài là những magic variables quan trọng nhất cho tương tác giữa các host.

| Biến | Kiểu dữ liệu | Giá trị mô tả | Ví dụ |
| --- | --- | --- | --- |
| `inventory_hostname` | String | **Tên định danh inventory** của host hiện tại trong play | `web01` |
| `group_names` | List of strings | Danh sách các group mà host hiện tại thuộc về | `['monitored', 'web']` |
| `groups` | Dictionary: group → list of hosts | Toàn bộ group và các host thành viên trong inventory | `groups['web']` → `['web01', 'web02']` |
| `hostvars` | Dictionary-like: host → variables | Các biến khả dụng tương ứng với từng host inventory | `hostvars['db01']['db_port']` → `5432` |

Ví dụ tổng quát:

```text
Inventory
├── Group: web
│   ├── web01
│   └── web02
├── Group: database
│   └── db01
└── Group: monitored
    ├── web01
    └── db01

Task đang chạy cho web01:
  inventory_hostname             = "web01"
  group_names                    = ["monitored", "web"]  (không dựa vào thứ tự)
  groups["web"]                  = ["web01", "web02"]
  hostvars["db01"]["db_port"]    = 5432
```

**Phân biệt với facts hệ điều hành:**

- `inventory_hostname`, `group_names`, `groups` và `hostvars` là **magic variables**, được Ansible tạo từ inventory và ngữ cảnh; người viết playbook không nên khai báo hoặc gán lại những tên dành riêng này.
- `ansible_facts` là thông tin thu thập hoặc được lưu cache về hệ thống, ví dụ distribution, kernel và địa chỉ mạng. Chúng thường cần `gather_facts: true` hoặc gọi module `ansible.builtin.setup`.
- Bốn magic variables có thể dùng **ngay cả khi `gather_facts: false`**. Tuy nhiên, việc `hostvars` tồn tại **không có nghĩa** mọi facts hệ thống của tất cả host đã có.

Điểm khác biệt này rất hữu ích khi xây dựng logic từ inventory trước khi Ansible kết nối đến các máy thật.

Nguồn chính thức: [Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html) và [Special Variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html).

## 2. Chuẩn bị inventory mẫu để thực hành

Tạo thư mục `ansible-facts-lab/` và file `inventory.yml`:

```text
ansible-facts-lab/
├── inventory.yml
├── inspect-magic.yml
├── validate-inventory.yml
└── templates/
    └── upstream.conf.j2
```

Nội dung `inventory.yml`:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          app_port: 8080
        web02:
          ansible_host: 192.0.2.11
          app_port: 8081

    database:
      hosts:
        db01:
          ansible_host: 198.51.100.20
          db_port: 5432

    monitored:
      hosts:
        web01:
        db01:
```

Hai dải IP trong ví dụ là địa chỉ dành cho tài liệu, **không phải máy đích có thể kết nối được**. Trong các bước đầu, chúng ta chỉ dùng `debug` và `assert` để xem dữ liệu inventory, vì thế không cần SSH hay cài Python trên các host được mô phỏng.

Sau khi lưu file, kiểm tra cây host/group từ control node:

```bash
ansible-inventory -i inventory.yml --graph
```

Cấu trúc cần nhìn thấy tương tự:

```text
@all:
  |--@ungrouped:
  |--@web:
  |  |--web01
  |  |--web02
  |--@database:
  |  |--db01
  |--@monitored:
  |  |--web01
  |  |--db01
```

Thứ tự in các group có thể khác, nhưng **tập host và quan hệ thành viên phải khớp**. `web01` xuất hiện dưới `web` và `monitored` vì cùng một host inventory có thể là thành viên của nhiều group.

Trước các ví dụ, hãy xác định:

| Host | Group quan trọng | `ansible_host` | Biến ứng dụng |
| --- | --- | --- | --- |
| `web01` | `web`, `monitored` | `192.0.2.10` | `app_port: 8080` |
| `web02` | `web` | `192.0.2.11` | `app_port: 8081` |
| `db01` | `database`, `monitored` | `198.51.100.20` | `db_port: 5432` |

Từ đây, các biểu thức Jinja2 sẽ dùng trực tiếp **tên host inventory** `web01`, `web02`, `db01` để truy cập dữ liệu.

## 3. inventory_hostname: tên định danh host hiện tại

`inventory_hostname` là **tên mà Ansible dùng để nhận diện host trong inventory** đang được xử lý. Ví dụ:

```yaml
web01:
  ansible_host: 192.0.2.10
```

Ở host đó:

- `inventory_hostname` có giá trị `web01`.
- `ansible_host` có giá trị `192.0.2.10`, là địa chỉ kết nối được chỉ định trong inventory.
- `ansible_facts['hostname']` hoặc biến tương thích `ansible_hostname` (nếu đã thu thập) có thể là tên hệ điều hành của máy, ví dụ `web-prod-01`, và không nhất thiết trùng `web01`.

So sánh:

| Tên | Lấy từ đâu? | Có cần thu thập facts không? |
| --- | --- | --- |
| `inventory_hostname` | Inventory mà Ansible đã tải | Không |
| `ansible_host` | Biến inventory/kết nối, nếu được định nghĩa | Không |
| `ansible_facts['hostname']` | Hệ điều hành trên managed node, thông qua facts | Có, trừ khi facts đã lưu cache |
| `inventory_hostname_short` | Phần trước dấu chấm đầu tiên của tên inventory | Không |

Ví dụ nếu một host có tên `web01.example.internal`, thì `inventory_hostname_short` thông thường là `web01`. Điều đó không buộc hostname của hệ điều hành phải trùng như vậy.

Đọc tên inventory trong playbook:

```yaml
- name: In ten inventory cua host
  ansible.builtin.debug:
    msg: "Ansible dang xu ly {{ inventory_hostname }}"
```

Hoặc định danh trong template cấu hình:

```jinja2
# Cấu hình được sinh cho: {{ inventory_hostname }}
```

**Khi dùng:** đặt tên file output theo host, lựa chọn cấu hình dựa trên host, ghi log dễ truy vết, hoặc gắn nhãn cho dữ liệu do Ansible sinh ra.

**Lỗi dễ gặp:** coi `inventory_hostname` là IP kết nối. Nếu host được khai báo bằng alias `web01`, tự dùng `inventory_hostname` làm địa chỉ trong một cấu hình mạng sẽ tạo chuỗi `web01`, chưa chắc DNS của máy khác phân giải được. Nếu mục tiêu là địa chỉ kết nối thì dùng `ansible_host` có kiểm soát, hoặc biến endpoint được thiết kế riêng; `ansible_host` cũng có thể là hostname, không nhất thiết là IP.

## 4. group_names: host hiện tại thuộc những nhóm nào?

`group_names` là **list** những group chứa host hiện tại. Trên `web01`, list này có thể chứa `web` và `monitored`. Trên `web02` có `web`. Trên `db01` có `database` và `monitored`.

Ví dụ trong một play chạy trên nhóm `web`:

```yaml
- name: In group cua host hien tai
  ansible.builtin.debug:
    msg: "Host {{ inventory_hostname }} thuoc {{ group_names | join(', ') }}"
```

Thay vì so sánh nguyên list theo đúng thứ tự, hãy kiểm tra **tư cách thành viên**:

```yaml
- name: Phan biet may co nhom monitored
  ansible.builtin.debug:
    msg: "Host nay nam trong nhom monitored"
  when: "'monitored' in group_names"
```

Trong inventory mẫu, task trên chạy cho `web01` nhưng được bỏ qua trên `web02` nếu play đang nhắm nhóm `web`.

### Phân biệt group_names với groups

`group_names` trả lời câu hỏi **"host đang được xử lý thuộc những nhóm nào?"**; còn `groups` trả lời **"mỗi nhóm trong inventory gồm những host nào?"**. Vì vậy:

```jinja2
{% if 'monitored' in group_names %}
# Cấu hình thêm thành phần theo dõi cho host này
{% endif %}
```

Khác với:

```jinja2
{% for host in groups['monitored'] %}
# Thành viên của nhóm monitored: {{ host }}
{% endfor %}
```

**Các điều cần nhớ:**

- `group_names` mô tả host đang chạy task; đây không phải list toàn bộ group trong inventory.
- Không dựa vào thứ tự phần tử trong list; khi cần so sánh list, dùng `| sort`.
- Tư cách thành viên có thể được kế thừa qua quan hệ group cha/con; tránh giả định list chỉ chứa group đã khai báo host trực tiếp.
- Không viết lại giá trị `group_names` bằng `vars` hoặc `set_fact`: đây là magic variable dành riêng.
- Khi dùng `delegate_to`, `group_names` vẫn phản ánh **`inventory_hostname` của host gốc**, không tự đổi thành group của máy được ủy quyền.

Ứng dụng phổ biến là dùng điều kiện cho template hoặc task khi cùng một playbook phục vụ nhiều loại máy. Nếu mô hình vai trò quá phức tạp, vẫn nên phân nhóm rõ ràng và có thể tách task thành roles thay vì đặt rất nhiều điều kiện `group_names` rải rác.

## 5. groups: xem danh sách host của từng nhóm

`groups` là một dictionary mô tả các group trong inventory. Mỗi khóa là tên group, mỗi giá trị là danh sách **tên host inventory** thuộc group đó.

Với inventory mẫu:

```jinja2
{{ groups['web'] }}
```

Kết quả về mặt nội dung là:

```yaml
- web01
- web02
```

Biểu thức:

```jinja2
{{ groups['database'][0] }}
```

trả `db01` trong lab này, vì group database có một host. Tuy nhiên, với inventory động hoặc group có nhiều máy, **không giả định host đứng đầu danh sách là host primary** nếu không có cơ chế xác định primary rõ ràng.

Ví dụ debug:

```yaml
- name: Hien thi danh sach web
  ansible.builtin.debug:
    msg:
      - "Web hosts: {{ groups['web'] | join(', ') }}"
      - "So luong web: {{ groups['web'] | length }}"
```

### Xử lý khi group không tồn tại

Truy cập thẳng `groups['nonexistent']` có thể dẫn đến lỗi undefined. Khi group là tùy chọn, sử dụng:

```yaml
- name: Danh sach group tuy chon
  ansible.builtin.debug:
    msg: "{{ groups.get('canary', []) | join(', ') }}"
```

Nếu `canary` chưa tồn tại, ví dụ trên cho ra chuỗi rỗng. Nếu chương trình **bắt buộc phải có group**, không nên âm thầm thay bằng list rỗng; hãy dùng `assert` để báo lỗi rõ ràng.

### groups có phụ thuộc --limit và serial không?

`groups` phản ánh **cấu trúc inventory**, chứ không phải chỉ danh sách host còn hoạt động trong một batch của play. Khi chạy với `--limit web01`, nhóm `web` trong inventory vẫn có thể chứa cả `web01` và `web02`. Vì thế, dùng `groups['web']` để tạo cấu hình có đủ thành viên khác với dùng nó để biết **host nào đang được chạy task tại thời điểm này**.

Khi cần giới hạn theo phạm vi play, xem các magic variables khác:

| Biến | Ý nghĩa |
| --- | --- |
| `groups['web']` | Thành viên group `web` trong inventory |
| `ansible_play_hosts_all` | Tất cả host được nhắm tới trong play hiện tại, bao gồm cả host đã lỗi/không thể kết nối về sau |
| `ansible_play_hosts` | Host vẫn đang hoạt động trong play (không tính các host đã thất bại/không thể kết nối) |
| `ansible_play_batch` | Host đang nằm trong batch hiện tại; bị ảnh hưởng bởi `serial` |

Cần phân biệt mục đích: dùng `groups` khi tạo sơ đồ topology toàn inventory; dùng biến play/batch nếu muốn phân phối công việc cho **những host thực sự nằm trong đợt chạy**.

## 6. hostvars: đọc biến của một host khác

`hostvars` là cấu trúc dạng dictionary: khóa là **tên host inventory**, giá trị là tập biến áp dụng cho host đó. Đây là cầu nối giữa các host trong cùng inventory.

Ví dụ, task đang chạy trên `web01` vẫn có thể đọc biến của `db01`:

```jinja2
{{ hostvars['db01']['ansible_host'] }}
{{ hostvars['db01']['db_port'] }}
```

Với inventory mẫu, kết quả lần lượt là `198.51.100.20` và `5432`. Những biến này đã được cung cấp trong inventory, nên không cần Ansible SSH tới `db01` chỉ để đọc chúng.

Ví dụ từ một task:

```yaml
- name: Xem endpoint cua database tu host web
  ansible.builtin.debug:
    msg: >-
      DB endpoint:
      {{ hostvars['db01']['ansible_host'] }}:
      {{ hostvars['db01']['db_port'] }}
```

Ở đây, `hostvars['db01']` **không kích hoạt kết nối đến db01**. Nó chỉ tra dữ liệu mà Ansible đã tải hoặc tính được. Muốn biết facts runtime của db01, cần đảm bảo đã thu thập hoặc có cache phù hợp như mục 9.

### Host có thật nhưng biến không được định nghĩa

Nếu host `db01` có trong inventory nhưng không được đặt `db_port`, biểu thức `hostvars['db01']['db_port']` có thể gây lỗi undefined.

Khi biến thực sự là **tùy chọn**:

```jinja2
{{ hostvars['db01'].get('db_port', 5432) }}
```

Khi biến **bắt buộc** và không có giá trị mặc định hợp lệ, nên chặn sớm:

```yaml
- name: Kiem tra database co du bien ket noi
  ansible.builtin.assert:
    that:
      - "'db01' in hostvars"
      - "'ansible_host' in hostvars['db01']"
      - "'db_port' in hostvars['db01']"
    fail_msg: "Thong tin endpoint cua db01 khong day du."
```

Dùng `default(omit)` hoặc đặt mặc định tùy tiện cho địa chỉ máy chủ có thể che giấu lỗi cấu hình. Nếu một endpoint là bắt buộc để chạy production, xác thực sự tồn tại của nó rõ ràng sẽ dễ chẩn đoán hơn.

### Trường hợp host không có trong inventory

Khi tên host được tính từ biến hoặc nguồn động, tra thẳng `hostvars[host_name]` có thể lỗi nếu host không tồn tại. Cần kiểm tra membership:

```jinja2
{% if 'db01' in hostvars %}
DB: {{ hostvars['db01'].get('ansible_host', 'db01') }}
{% else %}
# Chưa có host db01 trong inventory
{% endif %}
```

**Không nhầm tên khóa:** `hostvars['db01']` dùng tên inventory, không phải `hostvars['198.51.100.20']`, trừ khi chính địa chỉ IP đó được dùng làm `inventory_hostname`. Địa chỉ từ `ansible_host` là dữ liệu kết nối, không tự biến thành khóa thứ hai của `hostvars`.

## 7. Kết hợp groups + hostvars để tạo danh sách endpoint

Một tình huống thực tế: có hai máy web với port riêng, bạn muốn render cấu hình upstream của reverse proxy mà không phải viết cứng danh sách IP trong template.

Tạo `templates/upstream.conf.j2`:

```jinja2
# Sinh tu inventory, khong hardcode danh sach web
upstream app_backends {
{% for name in groups.get('web', []) | sort %}
    server {{ hostvars[name].get('ansible_host', name) }}:{{ hostvars[name].get('app_port', 8080) }};
{% endfor %}
}
```

Kết quả dự kiến với inventory mẫu:

```nginx
upstream app_backends {
    server 192.0.2.10:8080;
    server 192.0.2.11:8081;
}
```

Ý nghĩa từng thành phần:

- `groups.get('web', [])`: lấy danh sách thành viên group web, hoặc list rỗng nếu group tùy chọn chưa có.
- `| sort`: sắp xếp theo tên inventory để kết quả template ổn định hơn giữa các lượt chạy.
- `hostvars[name]`: lấy tập biến của mỗi host trong group.
- `get('ansible_host', name)`: lấy địa chỉ kết nối nếu có, nếu không dùng tên inventory. Điều này chỉ phù hợp khi tên đó có thể phân giải trong hệ thống đích.
- `get('app_port', 8080)`: lấy port riêng theo host nếu có; fallback `8080` chỉ là quy tắc ví dụ.

Trong cấu hình thật, có thể cần địa chỉ backend riêng thay vì dùng `ansible_host`, nhất là khi Ansible kết nối qua bastion hoặc một interface quản trị. Khi đó, khai báo `backend_address`/`backend_port` trong inventory và dùng các biến được thiết kế riêng cho lưu lượng ứng dụng.

### Lưu ý khi dùng template

Mẫu trên chỉ **sinh nội dung văn bản từ inventory**. Để ghi file lên máy đích, cần một playbook dùng `ansible.builtin.template` với đường dẫn, quyền và người dùng phù hợp. Đó là bước có khả năng thay đổi hệ thống, nên cần xem trước bằng `--check --diff` trên môi trường thử nghiệm và quản lý quyền nâng cao khi cần.

Không đưa mật khẩu, token hay dữ liệu nhạy cảm vào các đoạn `debug` hoặc template log. Các biến được đọc bằng `hostvars` cũng có thể chứa bí mật; cần quản lý bằng Ansible Vault hoặc hệ thống quản lý secret và cấu hình `no_log` cho task xử lý dữ liệu nhạy cảm.

## 8. Playbook lab hoàn chỉnh: quan sát cả bốn magic variables

Tạo `inspect-magic.yml`:

```yaml
---
- name: Quan sat inventory va magic variables
  hosts: web
  gather_facts: false

  tasks:
    - name: Host hien tai va cac group
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "group_names={{ group_names | sort }}"
          - "ansible_host={{ hostvars[inventory_hostname].get('ansible_host', inventory_hostname) }}"

    - name: Danh sach cac host web
      ansible.builtin.debug:
        msg:
          - "Web members={{ groups['web'] | sort }}"
          - "So host web={{ groups['web'] | length }}"

    - name: Bien cua database tu inventory
      ansible.builtin.debug:
        msg:
          - "DB inventory name=db01"
          - "DB address={{ hostvars['db01']['ansible_host'] }}"
          - "DB port={{ hostvars['db01']['db_port'] }}"

    - name: In endpoint web tu cac hostvars
      ansible.builtin.debug:
        msg: >-
          {{
            (groups['web'] | sort)
            | map('extract', hostvars, 'ansible_host')
            | list
          }}

    - name: Kiem tra cac gia tri cua lab
      ansible.builtin.assert:
        that:
          - inventory_hostname in groups['web']
          - "'web' in group_names"
          - "'db01' in groups['database']"
          - "(hostvars['web01']['app_port'] | int) == 8080"
          - "(hostvars['web02']['app_port'] | int) == 8081"
          - "(hostvars['db01']['db_port'] | int) == 5432"
        fail_msg: "Inventory khong phu hop voi vi du."
        success_msg: "Bốn bien magic hoat dong dung voi inventory."
```

Chạy từ thư mục chứa hai tệp:

```bash
ansible-playbook -i inventory.yml inspect-magic.yml
```

Các task chỉ dùng `ansible.builtin.debug` và `ansible.builtin.assert`. Đây là action kiểm tra logic trên control node; **không cần các địa chỉ IP ví dụ phải có máy thật** và không chạy module thay đổi cấu hình trên máy từ xa.

Kết quả mong đợi:

| Task | Trên web01 | Trên web02 |
| --- | --- | --- |
| `inventory_hostname` | `web01` | `web02` |
| `group_names` | Chứa `web` và `monitored` | Chứa `web` |
| `groups['web']` | Chứa `web01`, `web02` | Chứa `web01`, `web02` |
| `hostvars['db01']['ansible_host']` | `198.51.100.20` | `198.51.100.20` |
| `hostvars['web01']['app_port']` | `8080` | `8080` |
| `hostvars['web02']['app_port']` | `8081` | `8081` |

Chú ý sự khác biệt: `inventory_hostname` và `group_names` thay đổi **theo host hiện tại**; `groups['web']` và biến inventory của `db01` có thể được tham chiếu giống nhau từ cả hai host. Đây chính là cách một template trên một máy xây được danh sách backend từ những máy còn lại.

**Về cách chạy thực tế:** Khi dùng các module cần thực thi trên managed node (như `setup`, `command`, `template`), máy đích thật phải có kết nối, quyền và môi trường Python phù hợp. Việc `debug` và `assert` trong lab chạy thành công không chứng minh SSH hoạt động.

## 9. hostvars và facts hệ thống của host khác

Một trong những sai lầm thường gặp nhất là nghĩ rằng đã có `hostvars['db01']` nghĩa là mọi thuộc tính OS của `db01` đã được Ansible biết.

Ví dụ:

```jinja2
{{ hostvars['db01']['ansible_facts']['distribution'] }}
```

Biểu thức trên cần giá trị `distribution` trong facts của `db01`. Nếu `db01` chưa được gather facts trong lượt chạy hoặc chưa có facts được cache, nó có thể là undefined và task sẽ lỗi.

### 9.1. Dùng inventory vars khi chỉ cần địa chỉ và port

Nếu yêu cầu chỉ là kết nối tới database:

```jinja2
db_host={{ hostvars['db01']['ansible_host'] }}
db_port={{ hostvars['db01']['db_port'] }}
```

Đây là dữ liệu inventory; bạn không cần bật fact gathering cho `db01`.

### 9.2. Thu thập facts trước khi tham chiếu

Trên môi trường có managed node thật và kết nối hợp lệ, có thể tạo playbook gồm hai play:

```yaml
---
- name: Thu thap facts cua database truoc
  hosts: database
  gather_facts: true
  tasks:
    - name: Hien thi ten inventory cua database
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"

- name: Dung facts cua database tai cac host web
  hosts: web
  gather_facts: false
  tasks:
    - name: Kiem tra distribution cua database
      ansible.builtin.debug:
        msg: >-
          Database OS:
          {{ hostvars['db01']['ansible_facts']['distribution'] }}
```

Thứ tự hai play giúp `db01` được thu thập facts **trước** khi các task web tham chiếu chúng. Ví dụ này cần SSH hoặc connection phù hợp đến db01 và Python cho module setup trên Linux. Không dùng các IP dành cho tài liệu ở mục 2 để chạy ví dụ này.

Nếu dùng `--limit web`, play đầu nhắm `database` có thể không được chạy, khiến `db01` thiếu facts. Do đó khi kiểm tra cross-host facts, hãy xét cả **thứ tự plays, host limit, gather_facts và fact cache**.

### 9.3. Fact caching

Mặc định, facts được lưu trong bộ nhớ của lượt chạy Ansible và thường không tồn tại qua các lần gọi độc lập. Nếu cấu hình một cache plugin có lưu trữ bền vững, một lượt chạy sau có thể đọc facts của host đã được thu thập trước đó, kể cả khi play hiện tại không trực tiếp chạy trên host ấy.

Việc dùng cached facts cần kiểm soát **độ mới**: IP ứng dụng, network interface, OS hoặc resource có thể thay đổi. Inventory vars và system facts đều có thể lỗi thời; lựa chọn nguồn dữ liệu phụ thuộc mục đích. Khi cần hiện trạng thời gian thực, cần thu thập facts mới từ đúng máy.

### 9.4. Đọc an toàn khi facts chưa có

Đối với thông tin tùy chọn, có thể dùng giá trị dự phòng:

```yaml
- name: Hien thi distribution neu da co facts
  ansible.builtin.debug:
    msg: >-
      {{
        hostvars['db01'].get('ansible_facts', {}).get(
          'distribution', 'Chua thu thap facts'
        )
      }}
```

Điều kiện đầu tiên vẫn là **host `db01` phải tồn tại trong inventory**. Nếu host có thể vắng mặt, kiểm tra membership trước, thay vì truy cập ngay `hostvars['db01']`.

Không dùng fallback cho dữ liệu bắt buộc liên quan đến an toàn cấu hình. Chẳng hạn nếu việc chọn package phụ thuộc chính xác OS, cần dừng bằng `assert` khi thiếu fact, không tự đoán một distribution.

Tài liệu: [Facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html) và [Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html).

## 10. Ảnh hưởng của --limit, serial, delegation và biến play

Những trường hợp sau quyết định cách hiểu dữ liệu khi vận hành nhiều host.

### 10.1. --limit chọn host chạy, không xóa các host khác khỏi inventory

Ví dụ:

```bash
ansible-playbook -i inventory.yml inspect-magic.yml \
  --limit web01
```

Lúc này chỉ có task của `web01` được thực thi. Tuy nhiên, `groups['web']` vẫn chứa `web01` và `web02`, và `hostvars['db01']['db_port']` vẫn có thể đọc từ inventory. Sự khác biệt này cho phép cấu hình một host dựa trên topology toàn hệ thống ngay cả khi đang rollout giới hạn.

Khi chỉ muốn danh sách host được chọn cho một đợt triển khai, dùng `ansible_play_hosts_all`, `ansible_play_hosts` hoặc `ansible_play_batch` thay vì mặc định sử dụng `groups`.

### 10.2. serial chia play thành từng batch

Ví dụ play sử dụng:

```yaml
- name: Chay tung host
  hosts: web
  serial: 1
  gather_facts: false
  tasks:
    - name: So sanh danh sach inventory va batch
      ansible.builtin.debug:
        msg:
          - "Nhom web: {{ groups['web'] }}"
          - "Batch hien tai: {{ ansible_play_batch }}"
```

Với `serial: 1`, `ansible_play_batch` chỉ có một host tại một thời điểm; `groups['web']` vẫn mô tả hai host trong group. Điều này hữu ích khi triển khai rolling update: topology của nhóm không đổi nhưng tập host được tác động đang thay đổi.

### 10.3. delegate_to không đổi inventory_hostname của task gốc

Ví dụ ý tưởng:

```yaml
- name: In danh tinh host goc tu mot task duoc delegate
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\n"
      - "host={{ inventory_hostname }}, groups={{ group_names | join(',') }}"
  delegate_to: localhost
  register: original_host_identity
  changed_when: false

- name: Xem ket qua tu command duoc delegate
  ansible.builtin.debug:
    var: original_host_identity.stdout
```

Ví dụ minh họa cho control node POSIX có tiện ích `/usr/bin/printf`. Khi task được giao thực thi cho một host khác bằng `delegate_to`, **`inventory_hostname` và `group_names` vẫn phản ánh host gốc của play**, không tự đổi thành tên và group của `localhost`. Ta dùng module `command` ở đây vì `debug` là action thực hiện trên control node và không thực sự ủy quyền kết nối. Một số biến ngữ cảnh kết nối sẽ được tính theo host được delegate; đừng suy luận tất cả biến đều giữ cùng nguồn.

Nếu nhiệm vụ là thu thập facts **cho host được delegate**, cần hiểu tùy chọn `delegate_facts: true` và cơ chế lưu facts ở host phù hợp. Việc dùng `delegate_to` đơn thuần không bảo đảm facts được gán cho host mà bạn định dùng trong `hostvars`.

### 10.4. Biến play/task không tự trở thành host vars của mọi host

Một play có:

```yaml
vars:
  deployment_window: "night"
```

có thể dùng `{{ deployment_window }}` trong các task của play. Nhưng `deployment_window` là **biến cấp play**, không nên giả định `hostvars['db01']['deployment_window']` tồn tại khi db01 nằm ngoài play. Nếu cần dùng giữa các host, hãy đặt giá trị đó vào inventory host/group vars, truyền vào qua tham số rõ ràng hoặc ghi lại bằng cơ chế phù hợp với phạm vi dữ liệu.

Tương tự, `register` và `set_fact` có thời điểm tạo và phạm vi theo host; dữ liệu của một task chưa chạy trên host khác sẽ không tự xuất hiện trong `hostvars`.

## 11. Kiểm tra dữ liệu inventory trước khi thay đổi cấu hình

Đối với playbook thực tế, nên xác minh topology và biến quan trọng ngay trên control node trước khi chạy tasks cấu hình.

### 11.1. Kiểm tra bằng ansible-inventory

```bash
# Xem nhóm và thành viên
ansible-inventory -i inventory.yml --graph

# Xem các biến đã hợp nhất của từng host
ansible-inventory -i inventory.yml --host web01 --yaml
ansible-inventory -i inventory.yml --host db01 --yaml

# Xem toàn bộ inventory
ansible-inventory -i inventory.yml --list --yaml
```

Lệnh `--host` giúp kiểm tra biến inventory của một host. Nó không mô phỏng mọi biến cấp play, task hoặc facts chưa thu thập. Với nguồn inventory động, kết quả còn phụ thuộc plugin, quyền truy cập và cache.

### 11.2. Dùng assert để chặn cấu hình inventory sai

Tạo `validate-inventory.yml`:

```yaml
---
- name: Xac minh topology va bien tu inventory
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Kiem tra group va host quan trong
      ansible.builtin.assert:
        that:
          - "'web' in groups"
          - "'database' in groups"
          - "(groups['web'] | sort) == (['web01', 'web02'] | sort)"
          - "'db01' in groups['database']"
          - "'web01' in hostvars"
          - "'web02' in hostvars"
          - "'db01' in hostvars"
        fail_msg: "Thieu group hoac host bat buoc."

    - name: Kiem tra bien ket noi va cong dich vu
      ansible.builtin.assert:
        that:
          - "hostvars['web01'].get('ansible_host') == '192.0.2.10'"
          - "hostvars['web02'].get('ansible_host') == '192.0.2.11'"
          - "hostvars['db01'].get('ansible_host') == '198.51.100.20'"
          - "(hostvars['web01'].get('app_port', 0) | int) == 8080"
          - "(hostvars['web02'].get('app_port', 0) | int) == 8081"
          - "(hostvars['db01'].get('db_port', 0) | int) == 5432"
        fail_msg: "Gia tri hostvars khong dung nhu ky vong."
```

Chạy:

```bash
ansible-playbook -i inventory.yml validate-inventory.yml
```

Các điều kiện trên kiểm tra **đúng bộ dữ liệu lab**; nếu triển khai thực tế, hãy thay bằng yêu cầu phù hợp với môi trường. Playbook chạy trên control node và không yêu cầu kết nối đến các địa chỉ IP ví dụ.

Bạn có thể dùng cùng ý tưởng để kiểm tra số lượng backend, định danh inventory duy nhất, địa chỉ đích có mặt, port trong khoảng hợp lệ và nhóm bắt buộc tồn tại trước khi chạy role. Với dữ liệu bí mật, không in toàn bộ `hostvars` trong log.

### 11.3. Xem trước phạm vi và thay đổi

```bash
ansible-playbook -i inventory.yml inspect-magic.yml --list-hosts

# Chỉ dành cho playbook thực sự có task cấu hình:
ansible-playbook -i <inventory-thuc-te> <playbook-thuc-te>.yml \
  --limit <host-thu-nghiem> --check --diff
```

Lệnh thứ hai là **khuôn mẫu**, cần thay các chỗ `<...>` trước khi sử dụng. `--check` và `--diff` hỗ trợ kiểm tra trước khi áp dụng thay đổi, nhưng không bảo đảm mọi module mô phỏng hoàn toàn; `--diff` có thể công bố nội dung nhạy cảm.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `hostvars['192.0.2.10']` bị undefined | Khóa của `hostvars` là tên inventory, trong lab là `web01` | Dùng `hostvars['web01']`, đọc `ansible_host` từ bên trong |
| `inventory_hostname` không trùng hostname OS | Inventory dùng alias; OS có hostname khác | Phân biệt với `ansible_facts['hostname']` |
| Kiểm tra `'web' in group_names` sai | Host không thuộc group, hoặc đang nghĩ tới group của delegated host | Xem `ansible-inventory --graph` và ngữ cảnh host gốc |
| `groups['canary']` lỗi undefined | Group tùy chọn không tồn tại | Dùng `groups.get('canary', [])` hoặc `assert` nếu bắt buộc |
| Chỉ `--limit web01` nhưng `groups['web']` vẫn chứa `web02` | `groups` phản ánh inventory chung | Dùng `ansible_play_hosts` hoặc `ansible_play_batch` theo mục đích |
| Không đọc được `hostvars['db01']['ansible_facts']['distribution']` | Chưa gather/cache facts của db01 hoặc play bị giới hạn | Gather facts đúng host và thứ tự, xem cache và `--limit` |
| Một host xuất hiện trong nhiều group | Đây là membership bình thường | Không xem là host vật lý trùng chỉ vì cây `--graph` in hai nhánh |
| Một máy xuất hiện dưới hai inventory names | Hai khóa host khác nhau có thể cùng `ansible_host` | Chuẩn hóa tên inventory, kiểm tra nguy cơ thao tác lặp |
| Template tạo backend sai địa chỉ | Lấy `inventory_hostname` khi cần endpoint mạng, hoặc `ansible_host` là IP quản trị | Sử dụng biến backend riêng theo mục đích |
| Task delegated in sai group mong đợi | `group_names` theo host gốc, bỏ qua delegation | Lấy group của host đích bằng cách tra inventory/biến một cách tường minh |
| Playbook logic dùng biến host khác nhưng thiếu | `hostvars` chứa inventory vars, không tự có play vars/facts tùy ngữ cảnh | Đặt biến đúng phạm vi, kiểm tra thời điểm có dữ liệu |
| `ansible-inventory` có giá trị đúng nhưng template lúc chạy khác | Play/task vars, role vars, `set_fact` hoặc `-e` có thể ghi đè biến | Kiểm tra giá trị hiệu lực ngay tại task và variable precedence |
| In toàn bộ `hostvars` làm lộ bí mật | Có password/token trong biến của host | Chỉ debug trường cần thiết, dùng Vault/secret manager và kiểm soát log |

Quy trình chẩn đoán ngắn: xác minh **inventory source** → kiểm tra group bằng `--graph` → kiểm tra biến host bằng `--host` → xác nhận dữ liệu có phải system fact đã được gather/cache không → debug **chỉ các trường không nhạy cảm** tại task cần thiết.

## 13. Bài thực hành tổng hợp

### Bài tập 1: đọc cấu trúc inventory

Từ `inventory.yml` ở mục 2, dự đoán rồi kiểm tra:

1. `inventory_hostname` trên `web01` và `web02`.
2. Những giá trị có thể xuất hiện trong `group_names` của `web01`.
3. Danh sách `groups['web']` và `groups['monitored']`.
4. Kết quả `hostvars['db01']['db_port']` và `hostvars['web02']['app_port']`.
5. Vì sao `hostvars['198.51.100.20']` không phải cách tra `db01` trong inventory mẫu.

Chạy `inspect-magic.yml` để đối chiếu. Không giả định thứ tự của list group_names hoặc danh sách host nếu yêu cầu bài toán chỉ quan tâm đến tập thành viên.

### Bài tập 2: thay đổi group và quan sát kết quả

Bổ sung `web02` vào group `monitored`:

```yaml
monitored:
  hosts:
    web01:
    web02:
    db01:
```

Sau đó chạy lại:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml inspect-magic.yml
```

Giải thích điều gì thay đổi trong `group_names` của `web02`, trong `groups['monitored']` và trong `inventory_hostname`. Dự đoán: chỉ membership thay đổi; tên inventory của mỗi host vẫn giữ nguyên.

### Bài tập 3: thay đổi endpoint

Thay `web02.app_port` từ `8081` thành `9091` trong inventory, rồi:

- Kiểm tra `ansible-inventory --host web02 --yaml`.
- Dự đoán một dòng `server` trong template `upstream.conf.j2`.
- Sửa điều kiện kiểm tra trong `validate-inventory.yml` nếu thay đổi này là yêu cầu có chủ đích, sau đó chạy lại kiểm tra cục bộ.

Bài tập nhấn mạnh rằng `groups` mô tả **danh sách host**, còn `hostvars` chứa **thông tin của từng host**. Template kết hợp cả hai để sinh cấu hình nhất quán.

### Bài tập 4: hiểu giới hạn của facts

Không dùng máy thật, giải thích:

- Vì sao `hostvars['db01']['db_port']` có thể đọc khi `gather_facts: false`?
- Vì sao `hostvars['db01']['ansible_facts']['distribution']` có thể không đọc được?
- Một play trước đã gather facts cho db01 có giúp play sau đọc OS của db01 không? Điều kiện gì có thể khiến dữ liệu vẫn vắng mặt?
- Khi chạy `--limit web01`, vì sao không thể mặc định có facts của db01?

### Câu hỏi tự kiểm tra

1. Sự khác nhau giữa `inventory_hostname`, `ansible_host` và `ansible_facts['hostname']`?
2. Vì sao `group_names` phù hợp cho điều kiện của host hiện tại?
3. Khi cần liệt kê mọi thành viên `database`, nên dùng `group_names` hay `groups`?
4. `hostvars` dùng khóa là tên inventory hay địa chỉ SSH?
5. Có thể truy cập inventory vars của một host khác trước khi kết nối tới nó không? Vì sao?
6. Khi nào cần fact gathering hoặc fact cache để dùng dữ liệu từ host khác?
7. Tại sao `groups['web']` có thể chứa nhiều host hơn `ansible_play_batch`?
8. Khi dùng `delegate_to`, `inventory_hostname` và `group_names` phản ánh host nào?
9. Làm thế nào để tránh lỗi undefined khi một group hoặc host tùy chọn không tồn tại?
10. Khi tạo template cho backend, vì sao nên phân biệt địa chỉ quản trị `ansible_host` với địa chỉ ứng dụng?

**Tiêu chí hoàn thành:** Bạn xác định đúng host và group trong inventory, đọc được biến của host khác, giải thích được khi nào facts hệ thống chưa sẵn sàng, và dùng `groups` + `hostvars` để sinh dữ liệu cấu hình mà không hardcode danh sách máy.

## Tài liệu tham khảo

- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Special Variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Working with playbooks: variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
- [Ansible — Delegating tasks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)

