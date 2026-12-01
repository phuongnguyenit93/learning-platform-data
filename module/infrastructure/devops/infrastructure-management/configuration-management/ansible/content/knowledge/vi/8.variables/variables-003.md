# Truy cập biến lồng nhau bằng dấu chấm hoặc khóa trong Ansible

Trong Ansible, biến không chỉ là một giá trị đơn như `app_port: 8080`. Khi cấu hình hạ tầng nhiều máy, bạn thường cần lưu **cấu trúc dữ liệu lồng nhau**: một ứng dụng có nhiều cổng, một máy có nhiều địa chỉ, một dịch vụ có các endpoint, hoặc kết quả một module có nhiều trường. Các biến này được khai báo bằng YAML, lấy từ inventory, playbook, role, facts, kết quả `register` hay nguồn dữ liệu động; sau đó được truy cập bằng biểu thức **Jinja2**.

Hai cách phổ biến nhất là **dấu chấm** (*dot notation*) và **ngoặc vuông với khóa** (*bracket/key notation*):

```jinja2
{{ app_config.web.port }}
{{ app_config['web']['port'] }}
```

Với cấu trúc phù hợp, hai biểu thức trên trả cùng giá trị. Tuy nhiên, **chúng không hoàn toàn tương đương trong mọi trường hợp**. Sự khác nhau trở nên quan trọng khi khóa có dấu gạch ngang, dấu chấm, chứa ký tự đặc biệt, được xác định động hoặc trùng tên phương thức như `items`, `keys` và `get`.

Bài học thuộc chương **Biến** trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ học cách đọc, viết và kiểm tra những biểu thức này trong playbook, template Jinja2, inventory, facts và biến theo từng host; đồng thời tránh lỗi thiếu khóa và truy cập nhầm dữ liệu khi vận hành nhiều máy.

## 1. Cấu trúc dữ liệu lồng nhau: dictionary và list

Hãy bắt đầu với biến YAML sau, có thể đặt trong playbook hoặc file `group_vars/webservers.yml`:

```yaml
app_config:
  name: catalog-api
  web:
    host: 127.0.0.1
    port: 8080
    tls:
      enabled: false
      certificate_path: /etc/catalog/tls.crt
  releases:
    - version: "1.4.0"
      artifact: catalog-1.4.0.tar.gz
    - version: "1.5.0"
      artifact: catalog-1.5.0.tar.gz
  metadata:
    owner: platform
    "owner-team": sre
    "app.name": catalog
    items: 2
```

Cấu trúc này có hai loại thành phần chính:

- **Dictionary** (*mapping, map, hash*): tập khóa và giá trị, ví dụ `app_config`, `web`, `tls`, `metadata`. Bạn truy cập một giá trị theo tên khóa.
- **List** (*sequence*): tập phần tử có thứ tự, ví dụ `releases`. Bạn truy cập phần tử theo vị trí, bắt đầu từ chỉ số **0**.

Hình dung đường dẫn đến cổng ứng dụng:

```text
app_config
  └── web
      ├── host = "127.0.0.1"
      ├── port = 8080
      └── tls
          ├── enabled = false
          └── certificate_path = "/etc/catalog/tls.crt"
```

Biểu thức `app_config.web.port` có nghĩa là: lấy biến `app_config`, lấy khóa `web` từ cấu trúc đó, rồi lấy khóa `port`. Biểu thức `app_config['web']['port']` thực hiện cùng chuỗi truy cập theo từng khóa.

**Lưu ý về YAML:** `8080` thường được phân tích thành số nguyên, `false` thành boolean, còn `"8080"` và `"false"` là chuỗi. Cú pháp truy cập không tự sửa kiểu dữ liệu; khi cần hãy dùng filter phù hợp như `| int` hoặc `| bool`.

## 2. Dấu chấm và ngoặc vuông: hai cách đọc dữ liệu

Với những khóa đơn giản như `name`, `web` hoặc `port`, có thể dùng cả hai cách.

| Mục đích | Dấu chấm | Ngoặc vuông |
| --- | --- | --- |
| Tên ứng dụng | `app_config.name` | `app_config['name']` |
| Cổng HTTP | `app_config.web.port` | `app_config['web']['port']` |
| Trạng thái TLS | `app_config.web.tls.enabled` | `app_config['web']['tls']['enabled']` |
| Đường dẫn chứng chỉ | `app_config.web.tls.certificate_path` | `app_config['web']['tls']['certificate_path']` |

Trong một task `debug`:

```yaml
- name: In thông tin kết nối
  ansible.builtin.debug:
    msg:
      - "Ứng dụng: {{ app_config.name }}"
      - "Cổng (dấu chấm): {{ app_config.web.port }}"
      - "Cổng (khóa): {{ app_config['web']['port'] }}"
```

Giả sử `app_config` có đúng nội dung đã khai báo, hai dòng cổng đều in ra `8080`.

Có thể **kết hợp hai cách** khi biểu thức dài:

```jinja2
{{ app_config.web['tls'].certificate_path }}
{{ app_config['web'].tls['enabled'] }}
```

Điều này hợp lệ, nhưng trong một module hoặc role, nên chọn quy tắc nhất quán để dễ review. Một quy tắc đơn giản là **ưu tiên ngoặc vuông nếu giá trị chắc chắn là dictionary**, còn dấu chấm chỉ dùng cho các khóa đơn giản và không có nguy cơ trùng thuộc tính.

### Điểm khác nhau quan trọng: thứ tự tra cứu

Trong Jinja2, hai cú pháp có **thứ tự tra cứu khác nhau**:

| Biểu thức | Tìm trước | Nếu không thấy, thử tiếp |
| --- | --- | --- |
| `obj.name` | Thuộc tính `name` của đối tượng | Phần tử có khóa `'name'` |
| `obj['name']` | Phần tử có khóa `'name'` | Thuộc tính `name` của đối tượng |

Vì vậy, `foo.bar` và `foo['bar']` thường giống nhau khi `foo` là dictionary thông thường với khóa không trùng phương thức. Nhưng khi cùng tên tồn tại ở **thuộc tính đối tượng** và **khóa dữ liệu**, kết quả có thể khác.

Đặc biệt, cú pháp ngoặc vuông **ưu tiên khóa**, nhưng không có nghĩa là luôn báo lỗi ngay nếu khóa thiếu; Jinja2 còn có bước thử thuộc tính. Nếu bạn cần kiểm tra một khóa có thực sự tồn tại, hãy dùng kiểm tra membership như `'port' in app_config['web']` hoặc phương thức `get` trên dictionary phù hợp.

## 3. Bẫy: khóa trùng tên phương thức của dictionary

Các dictionary Python thường có những phương thức như `items()`, `keys()`, `values()`, `get()`, `update()`. Nếu một dictionary dữ liệu có khóa `items`, dấu chấm có thể trả về **phương thức** của dictionary thay vì giá trị bạn đã khai báo.

Ví dụ:

```yaml
service_meta:
  name: billing
  items: 12
  keys: 3
  update: weekly
```

Truy cập đúng giá trị nghiệp vụ:

```jinja2
{{ service_meta['items'] }}   {# 12 #}
{{ service_meta['keys'] }}    {# 3 #}
{{ service_meta['update'] }}  {# weekly #}
```

Tránh:

```jinja2
{{ service_meta.items }}
{{ service_meta.keys }}
{{ service_meta.update }}
```

Trong các biểu thức trên, Jinja2 có thể lấy phương thức cùng tên của dictionary trước khi tìm khóa dữ liệu; output có thể là biểu diễn của phương thức hoặc gây lỗi khi bạn tiếp tục xử lý nó. Đây là lỗi rất khó nhận ra khi YAML vẫn hợp lệ và Ansible không báo thiếu biến.

**Quy tắc an toàn:** luôn dùng ngoặc vuông cho khóa như `items`, `keys`, `values`, `get`, `update`, `copy`, `clear` hoặc khóa bắt đầu và kết thúc bằng hai dấu gạch dưới (`__...__`). Những khóa có thể trùng thuộc tính/phương thức khác cũng áp dụng quy tắc tương tự.

Nếu thật sự muốn gọi phương thức dictionary thì phải diễn đạt rõ ý định:

```jinja2
{{ service_meta.get('items', 0) }}
```

Ở đây `.get(...)` là **lời gọi phương thức** dùng để đọc khóa và cung cấp giá trị mặc định nếu khóa không có. Nó không tương đương với việc đọc khóa tên `get`. Cũng có thể viết theo cách Python/Jinja2 cung cấp `service_meta['items']` khi chắc chắn khóa tồn tại.

## 4. Các khóa đặc biệt bắt buộc nên dùng ngoặc vuông

Dấu chấm chỉ thuận tiện với khóa có dạng tên thuộc tính đơn giản. Trong thực tế, key lấy từ JSON, API, cloud tags hay cấu hình công cụ khác thường có dấu chấm, dấu hai chấm, dấu gạch ngang, dấu cách hoặc ký tự bắt đầu bằng chữ số.

Ví dụ:

```yaml
resource:
  labels:
    "app.kubernetes.io/name": catalog
    "owner-team": platform
    "service:tier": backend
    "display name": Catalog API
    "2.1": release
```

Truy cập chính xác:

```jinja2
{{ resource['labels']['app.kubernetes.io/name'] }}
{{ resource['labels']['owner-team'] }}
{{ resource['labels']['service:tier'] }}
{{ resource['labels']['display name'] }}
{{ resource['labels']['2.1'] }}
```

Các biểu thức kiểu `resource.labels.owner-team` không diễn tả một key tên `owner-team`; dấu gạch ngang có thể được hiểu như toán tử trừ hoặc khiến biểu thức không được phân tích như mong muốn. Tương tự, `resource.labels.app.kubernetes.io/name` không thể dùng thay key chuỗi `app.kubernetes.io/name`: mỗi dấu chấm sẽ làm Jinja2 hiểu thành một lần tra cứu tiếp theo.

| Dạng khóa | Ví dụ | Cách truy cập khuyến nghị |
| --- | --- | --- |
| Khóa đơn giản | `port` | `cfg.port` hoặc `cfg['port']` |
| Có dấu gạch ngang | `owner-team` | `cfg['owner-team']` |
| Có dấu chấm | `app.name` | `cfg['app.name']` |
| Có dấu hai chấm | `checksum:md5` | `cfg['checksum:md5']` |
| Có dấu cách | `display name` | `cfg['display name']` |
| Trùng tên phương thức | `items` | `cfg['items']` |
| Có chuỗi số hoặc phiên bản | `2.1` | `cfg['2.1']` |
| Khóa cần chọn khi chạy | Biến `selected_key` | `cfg[selected_key]` |

Đặt tên YAML key trong dấu nháy sẽ giúp thể hiện rõ các ký tự đặc biệt là **một khóa chuỗi**. Đừng nhầm một chuỗi số `'0'` dùng làm khóa mapping với chỉ số `0` dùng để lấy phần tử thứ nhất trong list.

## 5. List trong dictionary: truy cập theo chỉ số rồi theo khóa

Quay lại cấu trúc `app_config.releases`:

```yaml
releases:
  - version: "1.4.0"
    artifact: catalog-1.4.0.tar.gz
  - version: "1.5.0"
    artifact: catalog-1.5.0.tar.gz
```

`releases` là list gồm hai dictionary. Vì chỉ số bắt đầu từ 0:

```jinja2
{{ app_config['releases'][0]['version'] }}    {# "1.4.0" #}
{{ app_config.releases[1].artifact }}         {# "catalog-1.5.0.tar.gz" #}
```

Biểu thức thứ nhất thực hiện:

1. Lấy khóa `releases` từ `app_config`.
2. Lấy phần tử tại vị trí `0` trong list.
3. Lấy khóa `version` từ dictionary ở vị trí đó.

Dùng `[0]` hoặc `[1]` khi bạn cần một phần tử xác định. Nếu cần xử lý **tất cả** phần tử, dùng `loop`:

```yaml
- name: Hiển thị danh sách phiên bản có sẵn
  ansible.builtin.debug:
    msg: "Phiên bản {{ item['version'] }} nằm trong {{ item['artifact'] }}"
  loop: "{{ app_config['releases'] }}"
```

Mỗi `item` trong vòng lặp là một dictionary, vì vậy tiếp tục truy cập bằng `item['version']` và `item['artifact']`.

### Không nhầm truy cập list với truy cập dictionary

- `releases[0]`: phần tử thứ nhất của list.
- `mapping['0']`: giá trị của khóa chuỗi `'0'` trong dictionary.
- `mapping[0]`: giá trị của **khóa số nguyên** `0` trong dictionary nếu tồn tại.

Việc YAML có khóa `"0"` hay khóa `0` sẽ ảnh hưởng đến kết quả truy cập. Với dữ liệu JSON/API, nên kiểm tra kiểu dữ liệu thực nhận trước khi viết biểu thức.

### Chỉ số không tồn tại

Khi truy cập `app_config['releases'][5]` mà list chỉ có hai phần tử, biểu thức không tìm được dữ liệu. Trong playbook, lỗi biến không xác định có thể làm task thất bại. Nếu phần tử là tùy chọn, nên kiểm tra số phần tử trước:

```yaml
- name: In bản phát hành thứ hai nếu tồn tại
  ansible.builtin.debug:
    msg: "{{ app_config['releases'][1]['version'] }}"
  when: app_config['releases'] | length > 1
```

Chọn phần tử theo vị trí chỉ hợp lý nếu thứ tự list có ý nghĩa đã được xác định. Với danh sách host hoặc kết quả lấy từ API, thứ tự có thể thay đổi; khi cần chọn theo thuộc tính, nên lọc theo giá trị rõ ràng thay vì mặc định phần tử đầu tiên luôn đúng.

## 6. Khóa động: nội dung trong ngoặc vuông có thể là biến

Khi tên khóa không cố định, ngoặc vuông cho phép dùng **biểu thức** làm khóa:

```yaml
service_ports:
  web: 8080
  metrics: 9090
  admin: 8081

selected_service: metrics
```

Biểu thức:

```jinja2
{{ service_ports[selected_service] }}
```

Kết quả là `9090`, vì `selected_service` có giá trị `metrics`. Ngược lại:

```jinja2
{{ service_ports['selected_service'] }}
```

là truy cập khóa có tên **theo đúng chữ** `selected_service`, và sẽ thiếu nếu dictionary không có khóa đó.

| Biểu thức | Khóa được tìm |
| --- | --- |
| `service_ports['web']` | Chuỗi cố định `web` |
| `service_ports[selected_service]` | Giá trị chứa trong biến `selected_service` |
| `service_ports.web` | Trường/khóa `web` theo cú pháp dấu chấm |
| `service_ports.selected_service` | Trường/khóa có tên cố định `selected_service`; **không** thay bằng giá trị của biến |

Ví dụ sử dụng trong playbook:

```yaml
- name: Chọn cổng theo loại dịch vụ
  ansible.builtin.debug:
    msg: "Cổng cho {{ selected_service }} là {{ service_ports[selected_service] }}"
  when: selected_service in service_ports
```

Điều kiện `selected_service in service_ports` đảm bảo khóa được chọn tồn tại trong mapping. Đây là kiểu truy cập hữu ích khi một role dùng cùng logic cho nhiều dịch vụ, hoặc inventory cung cấp `selected_service` theo từng môi trường.

**Cảnh báo:** không ghép tên biến Ansible một cách tùy tiện bằng chuỗi chỉ để truy cập cấu hình. Thay vì sinh các biến riêng `web_port`, `metrics_port`, `admin_port` rồi tìm cách tra cứu tên biến được ghép động, hãy gom chúng vào một dictionary `service_ports` và chọn khóa bằng `service_ports[selected_service]`.

## 7. Dùng biến lồng nhau trong các vị trí khác nhau của Ansible

Cú pháp Jinja2 áp dụng thống nhất về mặt truy cập dữ liệu, nhưng **cách đưa biểu thức vào YAML** tùy thuộc trường đang dùng.

### 7.1. Trường text hoặc tham số module: dùng `{{ ... }}`

```yaml
- name: Thông báo cấu hình hiện tại
  ansible.builtin.debug:
    msg: "Ứng dụng {{ app_config['name'] }} nghe cổng {{ app_config['web']['port'] }}"

- name: Tạo thư mục làm việc
  ansible.builtin.file:
    path: "{{ app_config['workdir'] }}"
    state: directory
    mode: '0755'
```

Ví dụ thứ hai yêu cầu `app_config['workdir']` đã được khai báo. Nội dung trong `{{ ... }}` sẽ được Jinja2 đánh giá khi Ansible xử lý trường phù hợp.

### 7.2. Điều kiện `when`: dùng biểu thức, không thêm `{{ ... }}`

```yaml
- name: Thực hiện khi TLS được bật
  ansible.builtin.debug:
    msg: "TLS đã được bật cho ứng dụng"
  when: app_config['web']['tls']['enabled'] | bool
```

`when` là một conditional keyword của Ansible, giá trị của nó đã là biểu thức Jinja2. Không nên viết `when: "{{ app_config.web.tls.enabled }}"` vì nó tạo lớp template không cần thiết và có thể dẫn đến cảnh báo hoặc xử lý kiểu sai.

Tương tự, với `failed_when` hoặc `changed_when`, viết biểu thức trực tiếp. Khi điều kiện gồm nhiều nhánh, có thể dùng danh sách, trong đó các điều kiện được kết hợp theo logic AND:

```yaml
when:
  - app_config is defined
  - app_config['web'] is defined
  - app_config['web']['port'] is defined
```

Điều kiện đầu tiên kiểm tra biến gốc, các điều kiện sau chỉ được đánh giá theo ngữ cảnh phù hợp của chuỗi logic. Trong hệ thống thực, nên kiểm tra cả **kiểu dữ liệu** nếu đầu vào đến từ API hoặc biến người dùng không kiểm soát.

### 7.3. Trong file template `.j2`

Đây là file `templates/app.env.j2` dùng để render cấu hình ứng dụng:

```jinja2
APP_NAME={{ app_config['name'] }}
APP_PORT={{ app_config['web']['port'] }}
TLS_ENABLED={{ app_config['web']['tls']['enabled'] | ternary('true', 'false') }}
```

Task sử dụng template:

```yaml
- name: Render biến môi trường ứng dụng
  ansible.builtin.template:
    src: templates/app.env.j2
    dest: /etc/catalog/app.env
    owner: root
    group: root
    mode: '0644'
```

Khi nội dung của các biến thay đổi, module `template` có thể phát hiện khác biệt và cập nhật file. Đây là cách đưa dữ liệu inventory/role vào một file cấu hình theo **trạng thái mong muốn**.

Lưu ý rằng file ví dụ trên chỉ chứa dữ liệu không nhạy cảm. Với secret, phải quản lý file, quyền truy cập và log phù hợp; `mode: '0644'` không thích hợp cho file chứa mật khẩu.

### 7.4. Trong `loop` với biến từng phần tử

```yaml
- name: In artifact của từng bản phát hành
  ansible.builtin.debug:
    msg: "{{ release['version'] }} -> {{ release['artifact'] }}"
  loop: "{{ app_config['releases'] }}"
  loop_control:
    loop_var: release
```

Đặt tên `release` qua `loop_control.loop_var` làm rõ phần tử đang xử lý, đặc biệt khi một role có nhiều vòng lặp lồng nhau hoặc include task.

## 8. Ví dụ playbook tự chạy trên localhost

Ví dụ sau không cần máy SSH từ xa. Tạo file `nested-vars-demo.yml` trong thư mục thực hành bất kỳ:

```yaml
---
- name: Thực hành truy cập biến lồng nhau
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_config:
      name: catalog-api
      web:
        host: 127.0.0.1
        port: 8080
        tls:
          enabled: false
      releases:
        - version: "1.4.0"
          artifact: catalog-1.4.0.tar.gz
        - version: "1.5.0"
          artifact: catalog-1.5.0.tar.gz
      metadata:
        "owner-team": sre
        "app.name": catalog
        items: 2

    selected_metadata_key: owner-team

  tasks:
    - name: So sánh dấu chấm và khóa
      ansible.builtin.debug:
        msg:
          - "Theo dấu chấm: {{ app_config.web.port }}"
          - "Theo khóa: {{ app_config['web']['port'] }}"
          - "Phiên bản đầu: {{ app_config['releases'][0]['version'] }}"
          - "Khóa đặc biệt: {{ app_config['metadata']['app.name'] }}"
          - "Khóa động: {{ app_config['metadata'][selected_metadata_key] }}"
          - "Khóa trùng method: {{ app_config['metadata']['items'] }}"

    - name: Kiểm tra cổng và bản phát hành
      ansible.builtin.assert:
        that:
          - app_config['web']['port'] | int == 8080
          - app_config['releases'] | length == 2
          - app_config['metadata']['items'] == 2

    - name: Lặp qua các bản phát hành
      ansible.builtin.debug:
        msg: "Artifact {{ release['version'] }}: {{ release['artifact'] }}"
      loop: "{{ app_config['releases'] }}"
      loop_control:
        loop_var: release
```

Thực thi từ terminal đã cài Ansible:

```bash
ansible-playbook -i localhost, -c local nested-vars-demo.yml
```

`localhost,` là inventory inline chứa một host; dấu phẩy ở cuối giúp Ansible nhận biết đối số là danh sách host inline. Playbook đã chỉ rõ `connection: local` nên không cần SSH đến máy khác.

Dự kiến bạn sẽ thấy `8080` cho cả hai cú pháp truy cập, `1.4.0` cho phần tử đầu tiên, `catalog` cho khóa `app.name`, `sre` cho khóa động `owner-team` và `2` cho khóa `items`. Các task `debug` và `assert` trong ví dụ không thay đổi cấu hình hệ thống; kết quả phụ thuộc Ansible và môi trường cài đặt của bạn.

### Thử nghiệm lỗi có kiểm soát

Sau khi chạy thành công, thay một biểu thức trong task `debug` thành:

```jinja2
{{ app_config.metadata.items }}
```

So sánh kết quả với:

```jinja2
{{ app_config['metadata']['items'] }}
```

Kết quả của cú pháp dấu chấm có thể là phương thức `items` thay vì số nguyên `2`. Sau khi quan sát, khôi phục cú pháp khóa. Không nên dùng phép so sánh này để kết luận mọi kiểu dữ liệu đều hoạt động giống dictionary Python; trước hết phải biết đối tượng đang được truy cập là gì.

## 9. Truy cập biến trong `hostvars`, `groups` và facts

Khi vận hành nhiều máy bằng inventory tĩnh hoặc inventory động, bạn thường cần truy cập biến của host hiện tại hoặc host khác.

### 9.1. `hostvars` là mapping theo tên host

Giả sử inventory có host `web01` với biến `app_config`:

```jinja2
{{ hostvars['web01']['app_config']['web']['port'] }}
```

`hostvars` là mapping từ **tên host trong inventory** đến các biến của host đó. Cú pháp `hostvars['web01']` truy cập host theo đúng tên inventory. Nếu có một biến `target_host` mang giá trị `web01`, bạn có thể dùng:

```jinja2
{{ hostvars[target_host]['app_config']['web']['port'] }}
```

Với host hiện tại:

```jinja2
{{ hostvars[inventory_hostname]['app_config']['web']['port'] }}
```

Ở đây `inventory_hostname` là biến đặc biệt do Ansible cung cấp, thể hiện tên host hiện tại theo inventory; nó không nhất thiết giống IP hoặc hostname của hệ điều hành.

Để lấy tên host đầu tiên trong một group:

```jinja2
{{ groups['webservers'][0] }}
```

Cách này chỉ phù hợp nếu group `webservers` tồn tại và có ít nhất một host. Muốn dùng tên host đó để lấy biến:

```jinja2
{{ hostvars[groups['webservers'][0]]['app_config']['web']['port'] }}
```

Đừng mặc nhiên chọn phần tử `[0]` cho các tác vụ nhạy cảm nếu thứ tự nhóm không có ý nghĩa nghiệp vụ. Với hạ tầng nhiều máy, cần chỉ định host bằng tiêu chí rõ ràng.

### 9.2. Facts là dữ liệu lồng nhau được thu thập

Khi playbook bật `gather_facts: true` hoặc gọi module `ansible.builtin.setup`, các facts thường được truy cập qua mapping `ansible_facts`:

```jinja2
{{ ansible_facts['os_family'] }}
{{ ansible_facts['distribution'] }}
```

Ví dụ dùng facts trong điều kiện:

```yaml
- name: Chỉ chạy trên họ Debian
  ansible.builtin.debug:
    msg: "Máy thuộc Debian family"
  when: ansible_facts['os_family'] == 'Debian'
```

Task này giả định facts đã được thu thập; nếu `gather_facts: false` và không có nguồn facts hợp lệ, biểu thức có thể không tồn tại. Dữ liệu facts chi tiết theo interface/network cũng có cấu trúc lồng nhau, nhưng tên khóa phụ thuộc hệ điều hành, kiểu kết nối và dữ liệu được trả về. Hãy kiểm tra facts thực tế trước khi viết đường dẫn truy cập sâu.

### 9.3. Kết quả `register` có thể gồm dictionary và list

Task nhận kết quả một module qua `register`:

```yaml
- name: Đọc thời gian hoạt động
  ansible.builtin.command: uptime
  register: uptime_result
  changed_when: false

- name: In stdout và mã trả về
  ansible.builtin.debug:
    msg:
      - "stdout: {{ uptime_result['stdout'] }}"
      - "rc: {{ uptime_result['rc'] }}"
```

`changed_when: false` ở đây hợp lý vì `uptime` chỉ đọc trạng thái. Với lệnh có tác dụng phụ, đặt `changed_when: false` một cách tùy tiện chỉ **che kết quả báo cáo**, không khiến lệnh idempotent.

Khi task có `loop` và `register`, cấu trúc thường chứa list `results`, mỗi phần tử là dictionary kết quả tương ứng một vòng lặp. Bạn có thể dùng `registered_result['results'][0]['stdout']` nếu đã kiểm tra list có phần tử và mỗi phần tử có trường `stdout`. Kết quả task thất bại, bị skip hoặc module khác nhau có thể có các khóa khác; đừng giả định mọi phần tử đều có cùng trường.

## 10. Khi khóa hoặc nhánh dữ liệu không tồn tại

Biểu thức đọc một đường dẫn không có trong dữ liệu có thể tạo giá trị **undefined**. Trong Ansible, việc dùng biến chưa định nghĩa thường dẫn đến lỗi template hoặc task. Đó có thể là điều tốt: lỗi cấu hình cần được phát hiện thay vì âm thầm dùng sai giá trị.

Ví dụ, nếu `app_config.web.tls` tồn tại nhưng thiếu `certificate_path`, biểu thức sau có thể gây lỗi:

```jinja2
{{ app_config['web']['tls']['certificate_path'] }}
```

Bạn có thể phân loại dữ liệu:

- **Bắt buộc**: thiếu là lỗi, nên xác minh và thất bại sớm bằng `assert`.
- **Tùy chọn**: thiếu có thể dùng giá trị mặc định, thông qua `default` hoặc `get` khi cấu trúc đầu vào thích hợp.
- **Sai kiểu dữ liệu**: cần báo lỗi hoặc chuẩn hóa trước, không nên tự động biến mọi kiểu thành một kết quả giả định.

### 10.1. Dùng filter `default` cho khóa tùy chọn

Nếu `app_config['web']` chắc chắn tồn tại và là dictionary:

```jinja2
{{ app_config['web']['port'] | default(8080) }}
```

Nếu khóa `port` thiếu, filter `default` có thể trả giá trị `8080`. Mặc định, `default` xử lý **undefined**; nó không coi `0`, `false` hoặc chuỗi rỗng là thiếu trừ khi dùng tham số thứ hai `true`:

```jinja2
{{ value | default('fallback') }}
{{ value | default('fallback', true) }}
```

Biểu thức thứ hai cũng thay các giá trị *falsy* như `false` hoặc `0`, vì vậy **không nên dùng nó một cách máy móc** cho các trường boolean hoặc số mà `false`/`0` có ý nghĩa.

**Giới hạn:** `default` ở khóa cuối không tự biến một cấu trúc sai kiểu thành dictionary hợp lệ. Nếu `app_config['web']` là `null`, chuỗi hoặc dữ liệu không theo schema, việc truy cập `['port']` vẫn có thể gặp vấn đề. Với nhánh không chắc chắn tồn tại, hãy kiểm tra parent trước.

### 10.2. Kiểm tra `is defined` theo từng tầng

Nếu cần đọc một giá trị nhưng có thể thiếu nhánh `web`:

```yaml
- name: Hiển thị cổng chỉ khi dữ liệu đầy đủ
  ansible.builtin.debug:
    msg: "Port: {{ app_config['web']['port'] }}"
  when:
    - app_config is defined
    - app_config['web'] is defined
    - app_config['web']['port'] is defined
```

Ba điều kiện được kết hợp bằng logic AND, tránh dùng giá trị sâu khi cha chưa xác định. Khi đầu vào do người dùng hoặc API cung cấp, hãy bổ sung xác thực parent là mapping nếu cần.

Nếu cổng là dữ liệu **bắt buộc**, một task `assert` làm rõ lỗi hơn việc task template thất bại ở đoạn rất sâu:

```yaml
- name: Kiểm tra cấu hình ứng dụng bắt buộc
  ansible.builtin.assert:
    that:
      - app_config is defined
      - app_config['web'] is defined
      - app_config['web']['port'] is defined
    fail_msg: "Thiếu app_config.web.port trong biến đầu vào"
```

### 10.3. Dùng `get` để đặt mặc định trong dictionary

Khi bạn đã **biết chắc** `app_config` và `app_config['web']` là dictionary:

```jinja2
{{ app_config['web'].get('port', 8080) }}
```

Hoặc, trong dữ liệu tùy chọn nhưng bảo đảm mọi nhánh nếu có đều là dictionary:

```jinja2
{{ (app_config | default({})).get('web', {}).get('port', 8080) }}
```

Biểu thức thứ hai phù hợp khi `app_config` hoặc `web` **không có**, nhưng không bảo vệ trường hợp `web: null` hoặc `web: "chuỗi"`. Tách bạch lỗi sai schema với trường hợp thiếu dữ liệu là điều quan trọng để tránh tạo cấu hình vận hành sai mà không phát hiện.

**Một chi tiết của Jinja2:** dùng `data['get']` là truy cập một khóa có tên `get` nếu khóa đó tồn tại; dùng `data.get('port')` là gọi phương thức. Hai biểu thức này có mục đích khác nhau.

## 11. Gỡ lỗi biểu thức lồng nhau

Khi template hoặc playbook báo lỗi vì undefined, sai kiểu dữ liệu hoặc kết quả bất ngờ, hãy kiểm tra có hệ thống:

1. **Kiểm tra nguồn biến**: biến được khai báo ở inventory, `group_vars`, `host_vars`, play vars, role vars hay extra vars? Nguồn có đúng môi trường đang chạy không?
2. **Kiểm tra kiểu dữ liệu**: giá trị là dictionary, list, chuỗi, số hay `null`? Một giá trị trông như `8080` có thể là chuỗi khi đọc từ INI.
3. **Đi từng tầng**: từ `app_config` đến `app_config['web']` rồi `app_config['web']['port']`, thay vì viết đường dẫn sâu ngay từ đầu.
4. **Tìm va chạm tên**: `items`, `keys`, `values`, `get`, các khóa có dấu chấm hoặc gạch ngang phải được truy cập bằng ngoặc vuông.
5. **Kiểm tra đúng host**: biến của `web01` có thể khác `web02` do `host_vars` hoặc inventory động.
6. **Xác minh kết quả khi chạy**: dùng `debug`/`assert` trong môi trường thử nghiệm và chạy lại sau khi sửa.

Ví dụ xem kiểu một nhánh:

```yaml
- name: Kiểm tra kiểu dữ liệu nhánh web
  ansible.builtin.debug:
    msg: "{{ app_config['web'] | type_debug }}"
```

Trong một tình huống thực tế, `type_debug` có thể cho kết quả như `dict`, giúp bạn biết đường dẫn dữ liệu kỳ vọng là dictionary. Nếu nguồn là một API hoặc file JSON/YAML do nhiều nhóm quản lý, nên kiểm tra kiểu và schema một cách có chủ đích.

Để xem biến không nhạy cảm theo cấu trúc:

```yaml
- name: Xem cấu hình web để chẩn đoán
  ansible.builtin.debug:
    var: app_config['web']
```

Với dữ liệu có mật khẩu, token hoặc private key, **không in cả dictionary ra log**. Dùng Ansible Vault hoặc secret manager để bảo vệ dữ liệu khi lưu; khi xử lý secret, cần thiết lập `no_log: true` ở task phù hợp, hạn chế quyền xem log và chỉ hiển thị các trường không nhạy cảm khi điều tra.

### Bảng tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân điển hình | Cách sửa |
| --- | --- | --- |
| `data.items` không trả số phần tử kỳ vọng | Key `items` trùng method dictionary | Dùng `data['items']` |
| `labels.owner-team` thất bại hoặc cho kết quả lạ | Tên khóa chứa dấu gạch ngang | Dùng `labels['owner-team']` |
| `labels.app.name` không trả tên tag | Key thật là chuỗi `app.name` | Dùng `labels['app.name']` |
| `dict.selected_key` không lấy khóa động | Dấu chấm coi `selected_key` là tên cố định | Dùng `dict[selected_key]` |
| `services[0]` không trả cấu hình | `services` là dictionary, hoặc list rỗng | Kiểm tra `type_debug` và `length` |
| Trường sâu báo undefined | Thiếu biến gốc, nhánh cha hoặc khóa con | Dùng `is defined`, `assert`, `default` theo schema |
| `when` hoạt động bất ngờ | Bao biểu thức Jinja2 trong `{{ }}` hoặc dùng chuỗi `"false"` | Viết trực tiếp biểu thức và dùng kiểu/filter phù hợp |
| Truy cập `ansible_facts` thất bại | Chưa thu thập facts hoặc tên khóa không có | Kiểm tra `gather_facts` và dữ liệu trả về |
| `hostvars['web01']` thiếu biến | Host không thuộc inventory, biến khác phạm vi hoặc nguồn chưa được nạp | Kiểm tra `ansible-inventory --host web01` |
| Output `debug` lộ dữ liệu nhạy cảm | In toàn bộ cấu trúc chứa secrets | Chỉ in trường cần thiết, bảo vệ log, dùng `no_log` |

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành

Tạo file `nested-vars-demo.yml` từ phần 8, chạy thành công rồi mở rộng:

1. Thêm `app_config['web']['tls']['certificate_path']`; in đường dẫn bằng cả dấu chấm và ngoặc vuông.
2. Thêm khóa `"build.version": "2026.12"` vào `app_config['metadata']`; đọc giá trị bằng cú pháp ngoặc vuông.
3. Thêm khóa `keys: 4` và `values: 8` vào metadata; so sánh `app_config.metadata.keys` với `app_config['metadata']['keys']`.
4. Đổi `selected_metadata_key` từ `owner-team` sang `app.name`; giữ nguyên biểu thức `app_config['metadata'][selected_metadata_key]` và xem kết quả.
5. Bổ sung một phần tử thứ ba vào `releases`; cho task `loop` in toàn bộ ba phiên bản.
6. Xóa tạm khóa `port` và dùng `default(8080)` hoặc `assert` để thấy hai chiến lược khác nhau khi thiếu dữ liệu.
7. Tạo inventory có hai host lab với cấu hình `app_config` khác nhau, rồi kiểm tra `hostvars[inventory_hostname]['app_config']['web']['port']` trong playbook thích hợp.

Với bài thực hành liên quan inventory hoặc facts, chỉ dùng những máy thử nghiệm được phép quản lý. Đừng đưa token hoặc mật khẩu thật vào `debug` hoặc commit lên repository.

### Câu hỏi tự kiểm tra

**1. Hai biểu thức `app_config.web.port` và `app_config['web']['port']` có luôn bằng nhau không?**  
Không. Với dictionary và khóa thông thường, kết quả thường bằng nhau. Khi tên khóa trùng thuộc tính/phương thức hoặc có ký tự đặc biệt, dấu chấm có thể cho kết quả khác; ngoặc vuông ưu tiên key.

**2. Cú pháp nào đọc đúng khóa `owner-team`?**  
`metadata['owner-team']`. Dấu gạch ngang không phù hợp để sử dụng như tên thuộc tính thông thường.

**3. `metadata[selected_key]` khác `metadata['selected_key']` ra sao?**  
Biểu thức thứ nhất dùng **giá trị của biến** `selected_key` làm key; biểu thức thứ hai dùng chuỗi cố định `selected_key`.

**4. Vì sao `releases[0]['version']` cần `[0]`?**  
Vì `releases` là một list; `0` là vị trí phần tử đầu tiên. Bên trong phần tử lại là dictionary có khóa `version`.

**5. Khi nào nên dùng `default` và khi nào nên dùng `assert`?**  
`default` phù hợp với giá trị tùy chọn có mặc định hợp lệ. `assert` phù hợp khi thiếu dữ liệu là lỗi cấu hình cần phát hiện sớm.

**6. Trong `when` có cần viết `{{ app_config.web.tls.enabled }}` không?**  
Không. Dùng biểu thức trực tiếp, ví dụ `when: app_config['web']['tls']['enabled'] | bool`.

**7. Biểu thức nào lấy biến `port` của một host `web01` đã có trong inventory?**  
`hostvars['web01']['app_config']['web']['port']`, với điều kiện host `web01` và các nhánh biến tương ứng thực sự tồn tại.

Khi cấu hình hạ tầng bằng Ansible, hãy xem biến lồng nhau như một **hợp đồng dữ liệu**: biết rõ đâu là dictionary, đâu là list, khóa nào bắt buộc, khóa nào tùy chọn và kiểu giá trị mong đợi. Dấu chấm giúp biểu thức ngắn với khóa đơn giản; **ngoặc vuông là lựa chọn rõ ràng và an toàn hơn khi truy cập key**, nhất là với dữ liệu inventory, API, cloud metadata và cấu hình nhiều tầng. Sử dụng đúng cú pháp giúp playbook, roles và template Jinja2 dễ kiểm tra, chạy lại và duy trì nhất quán trên nhiều máy.

## Tài liệu tham khảo

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Frequently Asked Questions: dot notation and array notation](https://docs.ansible.com/projects/ansible/latest/reference_appendices/faq.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Jinja — Variables and expressions](https://jinja.palletsprojects.com/en/stable/templates/#variables)
