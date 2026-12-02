# Tạo nhóm từ thuộc tính bằng constructed và keyed_groups trong Ansible

## 1. Bài toán: nhóm máy thay đổi cùng với hạ tầng

Trong hạ tầng có máy ảo, container host hoặc instance cloud được tạo và xóa thường xuyên, việc duy trì thủ công các nhóm `prod`, `web`, `database` và `region_hcm` rất dễ lệch khỏi trạng thái thực tế. Một máy web mới mang metadata `environment=prod` và `app_role=web` nên tự động thuộc các nhóm liên quan; khi máy chuyển sang staging, membership tương ứng cũng cần thay đổi theo dữ liệu nguồn.

**Constructed inventory** giải quyết phần *tạo nhóm dựa trên thuộc tính*: Ansible lấy danh sách host và biến đã biết, đánh giá các biểu thức Jinja2, rồi đưa host vào các nhóm có tên hoặc điều kiện được xác định từ dữ liệu. Kỹ thuật này giúp playbook nhắm đúng máy theo vai trò, môi trường, vùng và chính sách thay vì nhập lại danh sách hostname.

Bài học nằm trong chương **Inventory động** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kỹ năng này hỗ trợ việc quản lý inventory, kết nối máy đích, chọn `hosts:` cho playbook, sử dụng biến Jinja2, áp dụng roles/collections, quản lý bí mật bằng Vault và kiểm tra phạm vi thay đổi trước khi triển khai nhiều máy.

Sau bài học, bạn sẽ có thể:

1. Giải thích thời điểm `ansible.builtin.constructed` hoạt động và vì sao thứ tự các inventory source quyết định kết quả.
2. Phân biệt `groups`, `keyed_groups` và `compose`.
3. Viết cấu hình dùng metadata như `environment`, `app_role` và `region` để tạo các nhóm `env_prod`, `role_web`, `region_hcm`.
4. Tạo nhóm cha bằng `parent_group` và dùng các nhóm động trong host pattern của playbook.
5. Kiểm tra bằng `ansible-inventory --graph`, `--list`, `--host` và `--list-hosts` mà chưa cần truy cập managed node.

## 2. Constructed đứng ở đâu trong luồng inventory?

**`ansible.builtin.constructed` là inventory plugin thuộc `ansible-core`.** Nó không tự gọi API cloud để tìm máy và cũng không tự tạo host từ khoảng IP. Nó hoạt động dựa trên **host và biến đã được các inventory source trước đó cung cấp**, hoặc một số facts còn hợp lệ trong fact cache khi có cấu hình phù hợp.

Một luồng tiêu biểu:

```mermaid
flowchart TD
    A["Nguồn host ban đầu<br/>YAML / INI / cloud inventory plugin"] --> B["Host và host variables<br/>đã được đưa vào inventory"]
    B --> C["ansible.builtin.constructed"]
    C --> D["compose<br/>tính biến mới bằng Jinja2"]
    D --> E["groups<br/>kiểm tra điều kiện đúng/sai"]
    D --> F["keyed_groups<br/>tạo tên nhóm từ giá trị"]
    E --> G["Inventory đã bổ sung membership"]
    F --> G
    G --> H["ansible-inventory / host pattern / playbook"]
```

Ba tùy chọn của constructed có nhiệm vụ khác nhau:

| Tùy chọn | Đầu vào | Kết quả | Tình huống nên dùng |
| --- | --- | --- | --- |
| `compose` | Biểu thức Jinja2 tính từ host variables | Thêm hoặc tính lại **biến của host** | Chuẩn hóa giá trị `environment` thành chữ thường |
| `groups` | Ánh xạ `tên_nhóm: biểu_thức_điều_kiện` | Thêm host vào một **nhóm có tên cố định** nếu điều kiện đúng | Nhóm `prod_web` gồm máy vừa production vừa web |
| `keyed_groups` | Một danh sách cấu hình có `key`, `prefix`, `separator`... | Tự sinh **tên nhóm theo giá trị thuộc tính** | `environment=prod` → `env_prod`; `region=hcm` → `region_hcm` |

Với `groups`, người viết định nghĩa tên nhóm từ trước; với `keyed_groups`, tên được hình thành từ giá trị thực của host. Cả hai có thể tồn tại đồng thời và một host có thể thuộc nhiều nhóm.

### Điều gì đã sẵn có khi plugin chạy?

- Các biến do nguồn inventory **được nạp trước** cung cấp, ví dụ `environment`, `app_role`, `tags` hoặc `region`.
- Các biến do `compose` tính trong quá trình xử lý constructed để `groups` và `keyed_groups` có thể sử dụng tiếp.
- Dữ liệu từ fact cache **nếu có cache được cấu hình và dữ liệu chưa hết hạn**. Không được mặc định cho rằng mọi host đã có `ansible_facts`.

Tại giai đoạn xây dựng inventory, các magic variable hoàn chỉnh của lúc chạy playbook như `hostvars` và `groups` chưa sẵn sàng theo cách thông thường. Đừng viết biểu thức constructed phụ thuộc vào kết quả của `gather_facts` sắp diễn ra trong playbook: bước đó xảy ra **sau** khi inventory đã được dựng.

## 3. Chuẩn bị ví dụ: nguồn host và thuộc tính đầu vào

Ví dụ này có **hai file là hai inventory source**. File đầu tiên cung cấp host và metadata; file thứ hai dùng constructed để phân nhóm. Không cần tài khoản cloud, SSH hoặc managed node thật để kiểm tra cấu trúc.

### 3.1. File 1: hosts.yml

Tạo file `hosts.yml` trên control node:

```yaml
---
all:
  hosts:
    web01:
      ansible_host: 192.0.2.11
      environment: prod
      app_role: web
      region: hcm
      tags:
        compliance: pci

    web02:
      ansible_host: 192.0.2.12
      environment: prod
      app_role: web
      region: hanoi

    db01:
      ansible_host: 192.0.2.21
      environment: prod
      app_role: database
      region: hcm
      tags:
        compliance: pci

    webstg01:
      ansible_host: 192.0.2.31
      environment: staging
      app_role: web
      region: hcm

    utility01:
      ansible_host: 192.0.2.41
      region: hanoi
```

Các IP `192.0.2.x` chỉ dùng để minh họa. Trong bài thực hành tra cứu inventory, Ansible không cần kết nối tới chúng.

Ở ví dụ này, `web01` có ba thuộc tính phân loại quan trọng: `environment=prod`, `app_role=web`, `region=hcm`. `utility01` chỉ có `region`; việc cố tình thiếu `environment` và `app_role` giúp quan sát cách xử lý thuộc tính thiếu.

### 3.2. File 2: constructed.yml

Tạo file `constructed.yml`:

```yaml
---
plugin: ansible.builtin.constructed
strict: false

compose:
  normalized_environment: "environment | default('unknown') | lower"

groups:
  web_servers: "app_role | default('') == 'web'"
  prod_web: >-
    (environment | default('')) == 'prod'
    and (app_role | default('')) == 'web'
  pci_scope: "(tags | default({})).get('compliance', '') == 'pci'"

keyed_groups:
  - key: normalized_environment
    prefix: env
    parent_group: by_environment

  - key: app_role
    prefix: role
    parent_group: by_role

  - key: region
    prefix: region
    parent_group: by_region
```

**Đọc từng phần của cấu hình:**

- `plugin: ansible.builtin.constructed` chọn đúng plugin inventory bằng tên FQCN; plugin này đi kèm `ansible-core`.
- `strict: false` cho phép bỏ qua một số biểu thức không thể đánh giá do thiếu dữ liệu, giúp host không bị gỡ khỏi inventory chỉ vì thiếu metadata.
- `compose.normalized_environment` tạo một biến mới từ `environment`. Với `utility01` không có thuộc tính đó, biến nhận giá trị `unknown`.
- `groups.web_servers` nhận host có `app_role=web`. `prod_web` dùng hai điều kiện đồng thời. `pci_scope` kiểm tra một thuộc tính bên trong mapping `tags`; biểu thức dùng `default({})` để tránh lỗi khi host không có `tags`.
- `keyed_groups` lấy giá trị tương ứng để sinh `env_prod`, `role_web` hoặc `region_hcm`. `parent_group` gom các nhóm sinh ra vào nhóm cha như `by_environment`.

Trong `compose` và `groups`, giá trị chuỗi là **biểu thức Jinja2**, thông thường viết không có dấu `{{ ... }}` bên ngoài. Đó là cách khai báo của plugin, khác với cách chèn giá trị vào chuỗi trong một file template.

> **Lưu ý về YAML:** `prod_web: >-` gộp biểu thức nhiều dòng thành một chuỗi để dễ đọc; không phải là hai điều kiện trong hai khóa riêng. Các giá trị của `groups` là biểu thức điều kiện, không phải danh sách host.

## 4. Nạp nguồn theo đúng thứ tự rồi kiểm chứng

Chạy các lệnh trên control node từ thư mục chứa hai file:

```bash
# Nguồn đầu tạo host; nguồn sau dùng thuộc tính để tạo nhóm
ansible-inventory -i hosts.yml -i constructed.yml --graph

# Danh sách inventory ở dạng dữ liệu có cấu trúc
ansible-inventory -i hosts.yml -i constructed.yml --list

# Biến đã được tổng hợp cho riêng web01
ansible-inventory -i hosts.yml -i constructed.yml --host web01

# Xem những host sẽ nhận tác vụ khi chọn nhóm động
ansible -i hosts.yml -i constructed.yml prod_web --list-hosts
```

`ansible-inventory --graph` cho phép xác nhận **nhóm đã được tạo và membership**, còn `--host` cho phép xác nhận `normalized_environment` của host cụ thể. `--list-hosts` chỉ xác định tập đích, **không thiết lập SSH** và không thay đổi cấu hình.

### 4.1. Kết quả cần có

| Host | Nhóm từ `groups` | Nhóm từ `keyed_groups` |
| --- | --- | --- |
| `web01` | `web_servers`, `prod_web`, `pci_scope` | `env_prod`, `role_web`, `region_hcm` |
| `web02` | `web_servers`, `prod_web` | `env_prod`, `role_web`, `region_hanoi` |
| `db01` | `pci_scope` | `env_prod`, `role_database`, `region_hcm` |
| `webstg01` | `web_servers` | `env_staging`, `role_web`, `region_hcm` |
| `utility01` | Không có nhóm điều kiện riêng | `env_unknown`, `region_hanoi` |

Ngoài các nhóm ở bảng, tất cả host thuộc `all`; mỗi nhóm động do `keyed_groups` sinh ra cũng được liên kết với một nhóm cha `by_environment`, `by_role` hoặc `by_region` tương ứng.

Ví dụ, phần cây liên quan đến môi trường được kỳ vọng có quan hệ:

```text
@by_environment:
  @env_prod:
    web01
    web02
    db01
  @env_staging:
    webstg01
  @env_unknown:
    utility01
```

Đây là sơ đồ rút gọn của **một nhánh**, không phải toàn bộ đầu ra `--graph`. Một host có thể xuất hiện thêm trong nhiều nhánh khác mà không tạo bản sao máy.

### 4.2. Vì sao thứ tự -i quan trọng?

Chạy như sau là đúng:

```bash
ansible-inventory -i hosts.yml -i constructed.yml --graph
```

Nhưng nếu đảo ngược:

```bash
# Đặt constructed trước nguồn tạo host là sai mục đích của ví dụ
ansible-inventory -i constructed.yml -i hosts.yml --graph
```

Tại thời điểm xử lý `constructed.yml`, các host từ `hosts.yml` chưa tồn tại. Kết quả là constructed không có đối tượng phù hợp để tạo membership; việc các host xuất hiện sau đó **không khiến nguồn constructed tự chạy lại**.

Nếu dùng **inventory directory**, Ansible đọc các nguồn trong thư mục theo thứ tự tên. Có thể đặt:

```text
inventory/
  00-hosts.yml
  99-constructed.yml
```

Rồi kiểm tra:

```bash
ansible-inventory -i inventory/ --graph
```

Thứ tự cố định trong tên file giúp vận hành và CI có thể tái hiện cùng một kết quả. Với inventory cloud, cung cấp cấu hình plugin lấy host trước rồi đặt `constructed.yml` sau. Một số plugin cloud đã hỗ trợ `compose`, `groups` và `keyed_groups` ngay trong cấu hình của chính nó, khi đó có thể nhóm trực tiếp trong lúc plugin thu thập host.

## 5. Phân biệt groups và keyed_groups trong thực tế

### groups: quy tắc đúng/sai tạo nhóm có tên cố định

Định nghĩa:

```yaml
groups:
  web_servers: "app_role | default('') == 'web'"
  prod_web: >-
    (environment | default('')) == 'prod'
    and (app_role | default('')) == 'web'
```

Với mỗi host, Ansible đánh giá biểu thức. Nếu đúng, host được thêm vào nhóm tương ứng; nếu sai, host không được thêm vào nhóm đó. Tên `web_servers` và `prod_web` **không thay đổi** khi thuộc tính nguồn có giá trị mới.

Dùng `groups` cho quy tắc nghiệp vụ như “các máy web production”, “máy đáp ứng chính sách PCI” hoặc “host dùng image nhất định” bởi đây là những điều kiện hơn là một thuộc tính đơn.

### keyed_groups: một nhóm cho mỗi giá trị thuộc tính

Định nghĩa:

```yaml
keyed_groups:
  - key: environment
    prefix: env
  - key: region
    prefix: region
```

Nếu giá trị `environment` là `prod`, tên nhóm tạo ra với cấu hình mặc định của `separator` sẽ là `env_prod`; với `staging` sẽ là `env_staging`. Nếu phát sinh `environment=dev`, Ansible có thể tự thêm `env_dev` **không cần sửa danh sách tên nhóm**.

Ví dụ bảng chuyển đổi:

| Thuộc tính | Giá trị trên host | `prefix` | Tên nhóm |
| --- | --- | --- | --- |
| `environment` | `prod` | `env` | `env_prod` |
| `environment` | `staging` | `env` | `env_staging` |
| `app_role` | `web` | `role` | `role_web` |
| `app_role` | `database` | `role` | `role_database` |
| `region` | `hcm` | `region` | `region_hcm` |

Dùng `keyed_groups` khi muốn phân nhóm theo **mọi giá trị hợp lệ** của một thuộc tính: môi trường, khu vực, vai trò, kiến trúc CPU hoặc một nhãn nhất quán trong hệ thống quản lý hạ tầng.

### Một biểu thức không thể thay thế hoàn toàn biểu thức kia

- `groups.prod_web` biểu diễn **giao** hai điều kiện: môi trường production **và** vai trò web.
- `keyed_groups` tạo một nhóm theo **giá trị khóa**. Với hai khóa khác nhau, bạn thường nhận hai hệ nhóm (ví dụ `env_prod` và `role_web`), rồi có thể dùng host pattern `env_prod:&role_web` để lấy giao khi chạy playbook.

Đừng tạo một nhóm riêng cho mọi tổ hợp thuộc tính nếu có thể dùng host pattern hợp lý; số lượng nhóm có thể tăng rất nhanh khi metadata có nhiều giá trị.

## 6. Tùy chỉnh tên nhóm và cấu trúc nhóm cha

`keyed_groups` hỗ trợ nhiều tùy chọn hữu ích:

| Tùy chọn | Tác dụng | Ví dụ |
| --- | --- | --- |
| `key` | Tên biến hoặc biểu thức từ host variables để lấy giá trị phân loại | `environment`, `tags.Role` |
| `prefix` | Tiền tố đặt trước giá trị | `env`, `region` |
| `separator` | Ký tự phân tách tiền tố và giá trị; mặc định `_` | `env_prod` |
| `parent_group` | Tạo/liên kết nhóm cha chứa các nhóm mới sinh | `by_environment` → `env_prod` |
| `default_value` | Giá trị thay thế khi thuộc tính là chuỗi rỗng hoặc `None` (từ ansible-core 2.12) | `unknown` |
| `trailing_separator` | Điều chỉnh separator ở cuối tên khi giá trị rỗng (từ 2.12) | `false` |
| `leading_separator` | Ở cấp plugin, điều chỉnh separator đầu tên khi không có prefix (từ 2.11) | `false` |

Ví dụ bỏ dấu gạch dưới giữa tiền tố và giá trị:

```yaml
keyed_groups:
  - key: environment
    prefix: "env-"
    separator: ""
```

Với `environment=prod`, tên nguồn hình thành là `env-prod`. Tuy vậy, Ansible có cơ chế chuẩn hóa ký tự không hợp lệ trong tên group; cấu hình mặc định có thể chuyển `-` thành `_`, làm tên nhóm cuối cùng khác tên ghép ban đầu. Trong các inventory dùng để đặt pattern và định nghĩa `group_vars`, cách ít gây nhầm nhất là dùng tên chuẩn gồm chữ, số và dấu gạch dưới, chẳng hạn `env_prod`.

Nếu không có `prefix`, separator mặc định `_` có thể tạo tên bắt đầu bằng `_`. Cấu hình `leading_separator: false` giúp bỏ separator ở đầu khi không có prefix; một lựa chọn khác là khai báo `separator: ""`. Để tránh trùng tên nhóm không chủ ý giữa các thuộc tính, ví dụ này cố tình luôn sử dụng prefix.

Ví dụ nhóm cha:

```yaml
keyed_groups:
  - key: environment
    prefix: env
    parent_group: by_environment
```

Khi có `prod` và `staging`, Ansible tạo nhóm `env_prod`, `env_staging` rồi gắn chúng làm **nhóm con** của `by_environment`. Host thuộc nhóm con cũng thuộc nhóm cha theo quy tắc inventory.

**Không nhầm `default_value` với `default(...)` trong Jinja2.** Trong ví dụ chính, `compose` tạo `normalized_environment` với `default('unknown')` nên kể cả host thiếu `environment` cũng được phân vào `env_unknown`. Còn nếu dùng `keyed_groups` trực tiếp với `environment` không có trên host, quy tắc không thể tự suy ra giá trị thiếu; cần có biểu thức tạo giá trị thay thế phù hợp hoặc thiết kế kiểm tra dữ liệu đầu vào.

Các tùy chọn `default_value` và `trailing_separator` không dùng đồng thời trên cùng mục `keyed_groups`. Khi cần tương thích nhiều phiên bản Ansible, kiểm tra tại control node:

```bash
ansible --version
ansible-doc -t inventory ansible.builtin.constructed
```

## 7. strict: false, strict: true và chất lượng metadata

Trong môi trường thực tế, không phải host nào cũng có đầy đủ nhãn. Hành vi khi biểu thức bị lỗi có thể quyết định một host có xuất hiện trong nhóm mong muốn hay không.

| Thiết lập | Hành vi chính | Dùng khi |
| --- | --- | --- |
| `strict: false` | Bỏ qua các biểu thức không đánh giá được (thường do dữ liệu thiếu) | Dữ liệu inventory không đồng nhất, đang chuyển đổi quy ước metadata |
| `strict: true` | Báo lỗi khi biểu thức không hợp lệ/không đánh giá được | Muốn phát hiện sớm sai lệch schema hoặc lỗi viết biểu thức |

Lấy ví dụ:

```yaml
groups:
  production: "environment == 'prod'"
```

Nếu `environment` không tồn tại trên `utility01`, biểu thức có thể thất bại. Khi `strict: false`, lỗi đánh giá kiểu này được bỏ qua; host không được thêm vào `production`. Khi `strict: true`, lỗi có thể làm quá trình dựng inventory thất bại. Việc chủ động dùng `environment | default('')` khiến điều kiện có giá trị false có kiểm soát thay vì gây lỗi vì thiếu biến.

**Đánh đổi:** `strict: false` thuận lợi khi dữ liệu chưa đầy đủ nhưng có thể che giấu tên thuộc tính bị gõ sai, ví dụ `environmnt` thay vì `environment`. Với quy trình production có schema rõ ràng, nên kiểm tra metadata đầu vào và cân nhắc `strict: true`, sau khi các biểu thức đã xử lý được trường hợp thiếu thuộc tính được cho phép.

Kiểm chứng dữ liệu trước một lần triển khai:

```bash
# Kiểm tra những host đã vào các nhóm quan trọng
ansible-inventory -i hosts.yml -i constructed.yml --graph

# Tìm máy có environment được chuẩn hóa thành unknown
ansible -i hosts.yml -i constructed.yml env_unknown --list-hosts

# Xác nhận riêng host cần triển khai có các biến cần thiết
ansible-inventory -i hosts.yml -i constructed.yml --host web01
```

Nếu nhóm `env_unknown` có host không mong đợi, nguyên nhân thường nằm ở dữ liệu nguồn hoặc cách chuẩn hóa biểu thức; cần sửa metadata từ nơi sở hữu dữ liệu để tránh tái diễn.

## 8. Kết hợp với nguồn inventory cloud và collections

Ví dụ chính dùng file YAML để tập trung vào cách tạo nhóm. Trong một hệ thống thực tế, nguồn host có thể đến từ plugin đọc cloud, hệ thống CMDB hoặc API quản lý máy ảo.

Hai cách tổ chức phổ biến:

**Cách A — dùng constructed ở nguồn thứ hai:**

```text
00-cloud-inventory.yml  ->  99-constructed.yml
        hostvars                 groups/keyed_groups
```

Với command line, cung cấp plugin cloud trước, constructed sau:

```bash
# cloud.yml là cấu hình plugin inventory của nhà cung cấp đang sử dụng
ansible-inventory -i cloud.yml -i constructed.yml --graph
```

**Cách B — dùng tính năng constructed tích hợp trong chính plugin cloud:** nhiều inventory plugin hỗ trợ tùy chọn `compose`, `groups` và `keyed_groups`. Ví dụ rút gọn dưới đây chỉ minh họa **phần đặt nhóm**, còn cấu hình cloud thực tế cần collection, credentials, quyền API, vùng và bộ lọc riêng:

```yaml
# Một phần của cấu hình amazon.aws.aws_ec2
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1

keyed_groups:
  - key: tags.Environment
    prefix: env
  - key: tags.Role
    prefix: role
```

Nếu AWS instance có tag `Environment=prod` và `Role=web` thì nhóm tương ứng có thể được tạo từ dữ liệu tag, tùy việc plugin có trả về các biến `tags` như kỳ vọng và bộ lọc cloud có trả về host đó hay không. `amazon.aws.aws_ec2` thuộc collection `amazon.aws`, **không phải `ansible-core` mặc định**; cần cài đặt và cấu hình theo tài liệu collection. Tương tự, tên thuộc tính từ Azure, GCP hoặc CMDB có thể khác nhau; không sao chép trực tiếp `tags.Environment` nếu dữ liệu thực chỉ có `labels.env`.

**Điểm khác biệt:** constructed không quyết định API cloud nào được gọi hay quyền truy cập cloud. Nó chỉ chuyển metadata đã có thành biến/nhóm inventory theo quy tắc do bạn khai báo.

## 9. Dùng nhóm động trong playbook, roles và kiểm soát triển khai

Sau khi inventory đã có nhóm `env_prod`, `role_web` và `prod_web`, playbook có thể chọn đúng nhóm mà không biết IP cụ thể:

```yaml
---
- name: Xem pham vi web production
  hosts: "env_prod:&role_web"
  gather_facts: false
  tasks:
    - name: In host va bien phan loai
      ansible.builtin.debug:
        msg: >-
          Host={{ inventory_hostname }},
          Environment={{ normalized_environment }},
          Role={{ app_role }},
          Region={{ region }}
```

Pattern `env_prod:&role_web` là **giao** của hai nhóm; trong ví dụ sẽ chọn `web01` và `web02`. Có thể thay bằng `hosts: prod_web` vì nhóm đó được tạo trực tiếp theo điều kiện. Đoạn trên dùng `debug` để minh họa phạm vi và biến; không cần cài package hay kết nối tới host trong các bước liệt kê host.

Kiểm tra trước khi chạy:

```bash
ansible-playbook -i hosts.yml -i constructed.yml site.yml --list-hosts
ansible-playbook -i hosts.yml -i constructed.yml site.yml --syntax-check
```

Ở đây `site.yml` là file playbook vừa tạo. `--list-hosts` chỉ hiển thị tập máy được chọn; `--syntax-check` kiểm tra cấu trúc playbook. Khi thay `debug` bằng task cài package, template Jinja2 hoặc roles, cần đánh giá riêng tính an toàn của `--check`/`--diff` và hạn chế phạm vi bằng `--limit` hay `serial` trước khi triển khai thật.

### Nhóm động có ý nghĩa gì với group_vars?

Nếu nhóm `env_prod` đã được tạo, bạn có thể có file `group_vars/env_prod.yml` để cung cấp biến cấu hình production cho các host trong nhóm đó. Nếu `role_web` tồn tại, `group_vars/role_web.yml` có thể cung cấp biến chung cho web servers.

Tuy nhiên, **đừng mặc định constructed nhìn thấy mọi biến ở group_vars/ hoặc host_vars/** ngay khi nó đang dựng inventory. Vars plugin thường được xử lý ở giai đoạn khác vì lý do hiệu năng. Plugin constructed có tùy chọn `use_vars_plugins` trong các phiên bản hỗ trợ, nhưng bật tùy chọn này có thể tăng chi phí và thay đổi thời điểm nạp biến. Cách dễ kiểm chứng là đặt các thuộc tính dùng để **tạo nhóm** trong nguồn inventory gốc (host variables/tags), rồi dùng `group_vars` cho cấu hình ứng dụng sau khi nhóm được dựng.

Nếu cả `env_prod` và `role_web` đặt cùng tên biến với giá trị khác nhau, kết quả phụ thuộc quy tắc ưu tiên và cách Ansible hợp nhất biến nhóm; tránh gán các giá trị mâu thuẫn ở những nhóm phân loại song song. Tách cấu hình theo quyền sở hữu giúp roles và playbook dễ hiểu hơn.

## 10. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể xảy ra | Kiểm tra hoặc sửa |
| --- | --- | --- |
| Không xuất hiện nhóm `env_prod` | Chạy constructed trước khi nạp host; hoặc `environment` không có/khác chữ hoa thường | Xem thứ tự `-i` và `--host`; chuẩn hóa qua `compose` |
| `ansible-inventory` báo không parse được file constructed | Thiếu `plugin`, YAML không hợp lệ, filename/extension không phù hợp, hoặc plugin chưa được bật | Dùng `ansible-doc -t inventory ansible.builtin.constructed`; kiểm tra YAML và cấu hình inventory plugin |
| Có nhóm `env_unknown` ngoài ý muốn | Host thiếu `environment` hoặc nhãn bị sai tên | Xem `--host` và kiểm tra dữ liệu nguồn; không vội xóa host |
| `prod_web` thiếu máy mới tạo | Metadata trên host mới thiếu hoặc không có `app_role=web` và `environment=prod` | So sánh hostvars thực tế với biểu thức `groups` |
| Nhóm có tên không như dự đoán | Sai `prefix`/`separator`, giá trị chứa ký tự bị chuẩn hóa | Xem `--graph`; quy ước metadata ngắn, ổn định, ký tự hợp lệ |
| Báo lỗi biểu thức khi bật `strict: true` | Biến thiếu hoặc biểu thức Jinja2 có lỗi | Thêm `default(...)` hợp lý hoặc sửa schema từ nguồn |
| Có host nhưng không thấy biến từ `group_vars` lúc dựng nhóm | Vars plugin chưa chạy ở giai đoạn inventory | Chuyển metadata phân loại sang inventory gốc; xem `use_vars_plugins` nếu thực sự cần |
| Thay đổi tags cloud mà nhóm chưa cập nhật | Nguồn cloud/cơ chế cache còn dữ liệu cũ hoặc chưa trả về host mới | Kiểm tra lần lấy inventory, chính sách cache và permissions API |
| Chạy playbook trên staging ngoài ý muốn | Chỉ chọn `role_web` thay vì giao với `env_prod` | Kiểm tra `--list-hosts` trước khi chạy |
| Có quá nhiều nhóm phát sinh | Dùng khóa có giá trị gần như duy nhất như instance ID hoặc timestamp | Chỉ group theo các thuộc tính có tập giá trị hữu hạn, hữu ích cho vận hành |

### Hai chỗ dễ nhầm

**Constructed inventory khác `ansible.builtin.group_by`:** constructed xử lý nhóm **khi tải inventory trên control node**, trước khi playbook chạy. `group_by` là module được dùng như một task trong playbook và tạo nhóm tạm dựa trên biến sẵn có ở thời điểm task chạy. Nếu muốn chọn host bằng `hosts:` ngay từ đầu play, nhóm do constructed tạo thường phù hợp hơn.

**Nhóm động không phải danh sách máy vĩnh viễn:** nếu một host đổi metadata hoặc nguồn cloud không trả về host, membership sẽ thay đổi ở lần tải inventory tiếp theo. Vì vậy, dùng tags có quản trị, chuẩn hóa tên và kiểm tra tập host trước mỗi lần triển khai là yêu cầu vận hành thiết thực.

## 11. Bài thực hành tự kiểm chứng

Thực hành trên control node với hai file `hosts.yml` và `constructed.yml` đã cung cấp; không cần SSH vào các IP minh họa.

1. Chạy `ansible-inventory -i hosts.yml -i constructed.yml --graph`. Tìm các nhánh `by_environment`, `by_role`, `by_region` và liệt kê host trong `env_prod`.
2. Chạy `ansible -i hosts.yml -i constructed.yml 'env_prod:&role_web' --list-hosts`. Giải thích vì sao kết quả gồm `web01` và `web02` nhưng không gồm `db01`.
3. Đổi `webstg01.environment` từ `staging` sang `prod` trong bản sao file thực hành; quan sát nhóm `env_staging` và `env_prod` thay đổi, đồng thời `prod_web` nhận thêm host.
4. Xóa `app_role` của `web02` trong bản sao, chạy lại với `strict: false`. So sánh nhóm từ `groups` và `keyed_groups`; nhận xét vì sao host vẫn còn trong inventory nhưng không thuộc `role_web`.
5. Thử `strict: true` với biểu thức truy cập biến thiếu không có `default(...)`. Ghi lại lỗi, sau đó dùng `default(...)` để xử lý dữ liệu thiếu có chủ đích.
6. Đảo thứ tự hai nguồn `-i` và giải thích sự khác biệt dựa trên thời điểm nguồn host được nạp.
7. Thiết kế thêm phân loại `tier` gồm `frontend`/`backend` và tạo nhóm `tier_frontend`, `tier_backend`. Kiểm tra giá trị thực qua `--graph` và `--host`.

**Tiêu chí hoàn thành:** bạn chứng minh được group membership phụ thuộc vào host variables đầu vào, tạo được cả nhóm điều kiện và nhóm theo giá trị, phân biệt `compose` với `keyed_groups`, sử dụng nhóm cha và xác minh chính xác host pattern trước khi chạy playbook.

## 12. Gợi ý vận hành ổn định và an toàn

Nguồn metadata nên có người sở hữu rõ ràng và giá trị thống nhất, ví dụ `prod`/`staging` thay vì lúc dùng `production` lúc dùng `Prod`. Cần xem xét phạm vi account, project, vùng cloud và quyền API trước khi tin rằng inventory đã liệt kê **đầy đủ** tài nguyên. Dùng những thuộc tính phân loại có giá trị hữu hạn; một khóa gần như duy nhất trên mỗi host sẽ tạo quá nhiều nhóm khó quản lý.

Không dùng bí mật như token, password hoặc private key làm giá trị `keyed_groups`: tên group có thể hiển thị trong log, đầu ra `--graph` hoặc thông báo lỗi. Bí mật nên được quản lý bằng Vault/secret store và chỉ đưa đến task cần thiết, với `no_log: true` khi phù hợp. Đầu ra `ansible-inventory --list` và `--host` cũng có thể chứa địa chỉ nội bộ hoặc giá trị nhạy cảm, vì vậy cần kiểm soát nơi lưu và chia sẻ chúng.

Với CI/CD, cố định phiên bản `ansible-core` và collections, xác định rõ thứ tự các nguồn inventory, kiểm tra nhóm quan trọng bằng `--list-hosts`, và triển khai theo đợt khi thay đổi production. Những bước này giúp hạ tầng thay đổi liên tục nhưng việc nhắm máy và áp dụng cấu hình vẫn nhất quán.

## Tài liệu tham khảo chính thức

- [Ansible — ansible.builtin.constructed inventory](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/constructed_inventory.html): các tùy chọn `compose`, `groups`, `keyed_groups`, `strict`, `parent_group` và giới hạn biến ở giai đoạn inventory.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): cách sử dụng plugin, nguồn inventory và thứ tự nạp.
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): cách kết hợp plugin để lấy host từ nguồn động.
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): tổ chức host, nhóm cha/con và quy tắc biến.
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): các lệnh `--graph`, `--host` và `--list`.
