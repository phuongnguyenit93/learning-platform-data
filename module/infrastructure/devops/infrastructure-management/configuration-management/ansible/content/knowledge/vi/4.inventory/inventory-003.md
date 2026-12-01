# Tổ chức host, group, nhóm cha và nhóm con trong Ansible Inventory

## 1. Mục tiêu của việc tổ chức inventory

**Inventory** là nguồn dữ liệu giúp Ansible biết những hệ thống nào được quản lý, cách nhận diện chúng và những máy nào cần nhận cùng một tác vụ. Trên control node, Ansible đọc inventory trước khi thực thi ad hoc command hoặc playbook. Cấu trúc inventory tốt cho phép chọn chính xác tập host, chia sẻ biến theo chính sách và mở rộng quản lý từ vài máy lên hàng trăm máy.

Trong lộ trình **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, inventory kết nối trực tiếp với các chủ đề tiếp theo: kết nối SSH/WinRM, lựa chọn host trong playbook, biến Jinja2, phân phối roles và collections, quản lý bí mật bằng Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy một cách nhất quán. Bài này tập trung vào cách biểu diễn **host**, **group** và quan hệ **parent/child group**.

Sau bài học, bạn có thể:

1. Phân biệt tên host trong inventory với địa chỉ kết nối thật, và hiểu các nhóm ngầm định `all`, `ungrouped`.
2. Khai báo host và group bằng định dạng INI hoặc YAML.
3. Tổ chức nhóm cha/con theo môi trường, vai trò và vị trí; hiểu một nhóm có thể thuộc nhiều nhóm cha.
4. Dự đoán host nào được chọn và biến inventory nào có hiệu lực khi nhiều nhóm chồng nhau.
5. Dùng `ansible-inventory` và lệnh liệt kê host để kiểm tra cấu trúc trước khi chạy playbook.

## 2. Host, group và inventory source là gì?

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Host** | Một đối tượng máy đích được Ansible nhận diện bằng tên inventory; thường ánh xạ tới máy chủ hoặc thiết bị | `web01`, `db01` |
| **Host alias** | Tên logic được viết trong inventory, dùng trong pattern và `inventory_hostname` | `web01` |
| **Địa chỉ kết nối** | Tên DNS/IP mà connection plugin sử dụng; có thể khai báo qua `ansible_host` | `192.0.2.11` |
| **Group** | Tập hợp các host theo chức năng, môi trường, địa điểm hoặc chính sách | `web`, `prod`, `hanoi` |
| **Parent group** | Nhóm cha bao gồm toàn bộ host của một hoặc nhiều nhóm con | `prod` chứa `web_prod` và `db_prod` |
| **Child group** | Nhóm con có host của mình và được tính là thành viên của nhóm cha | `web_prod` là con của `prod` |
| **Inventory source** | File INI/YAML, thư mục chứa nhiều nguồn hoặc inventory plugin động để cung cấp host/nhóm | `inventory.ini`, `inventory.yml` |

Ví dụ:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

Ansible chọn host theo tên `web01` hoặc theo nhóm `web`. `ansible_host` là địa chỉ để kết nối; nó **không tự thay thế tên inventory**. Nếu playbook viết `hosts: web01`, Ansible sẽ nhắm đến host alias `web01`.

Các địa chỉ thuộc dải `192.0.2.0/24` trong bài là địa chỉ dành cho tài liệu và minh họa, không phải máy thật. Khi thực hành, thay bằng IP/DNS của môi trường đã được phép quản lý.

### Hai nhóm ngầm định: all và ungrouped

Ansible tự cung cấp:

- `all`: chứa **tất cả host** trong inventory, kể cả các host nằm trong nhóm con nhiều tầng.
- `ungrouped`: chứa các host **không thuộc nhóm thông thường nào khác**, tức chỉ thuộc `all` cùng nhóm ngầm định này.

Ví dụ, trong một file INI:

```ini
ops01 ansible_host=192.0.2.50

[web]
web01 ansible_host=192.0.2.11
```

`ops01` thuộc `all` và `ungrouped`; `web01` thuộc `all` và `web`. Ansible có thể không hiển thị `all` và `ungrouped` trong một số biến danh sách nhóm vì đây là các nhóm ngầm định. Không nên tạo nhóm nghiệp vụ với tên trùng `all` hoặc `ungrouped` rồi kỳ vọng chúng hoạt động như nhóm tùy ý.

## 3. Tư duy thiết kế nhóm: theo “cái gì”, “ở đâu” và “khi nào”

Một hệ thống thực tế có nhiều chiều phân loại:

| Chiều phân loại | Ví dụ nhóm | Câu hỏi được trả lời |
| --- | --- | --- |
| Vai trò/chức năng | `web`, `database`, `monitoring` | Máy nào chạy web server, database hay dịch vụ giám sát? |
| Môi trường | `prod`, `staging`, `dev` | Máy nào được phép triển khai bản sản xuất? |
| Vị trí | `hanoi`, `hcm`, `region_apac` | Máy nào nhận DNS, NTP hoặc proxy theo khu vực? |
| Ứng dụng/chính sách | `payment`, `pci_scope`, `linux` | Máy nào cần cùng một role hoặc policy? |

**Một host có thể nằm trong nhiều group**. Ví dụ `web01` vừa là máy web (`web`), vừa thuộc sản xuất (`prod`), vừa đặt ở một khu vực (`hcm`). Nhờ vậy, playbook có thể nhắm tới nhóm theo từng mục tiêu mà không sao chép danh sách IP. Ansible vẫn coi `web01` là **một đối tượng host duy nhất**; trùng membership không tự làm một task trong cùng play chạy hai lần trên host đó.

Khi chọn cách chia nhóm, nên giữ tên rõ nghĩa và ổn định, ví dụ `web_prod` và `db_prod` cho các nhóm lá. Tên nhóm nên tuân theo quy tắc đặt tên biến Ansible: chữ, số và dấu gạch dưới; tránh dấu cách, dấu gạch ngang, ký tự lạ, hoặc tên chỉ toàn số.

## 4. Ví dụ tổng thể: nhiều nhóm cha cùng chia sẻ nhóm con

Giả sử nhóm vận hành quản lý các host:

| Host | Địa chỉ minh họa | Chức năng | Môi trường |
| --- | --- | --- | --- |
| `web01` | `192.0.2.11` | Web server | Production |
| `web02` | `192.0.2.12` | Web server | Production |
| `db01` | `192.0.2.21` | Database | Production |
| `webstg01` | `192.0.2.31` | Web server | Staging |
| `ops01` | `192.0.2.50` | Máy tiện ích chưa phân nhóm | Chưa gán nhóm nghiệp vụ |

Ta muốn các mối quan hệ:

- `prod` chứa `web_prod` và `db_prod`.
- `staging` chứa `web_staging`.
- `web` chứa `web_prod` và `web_staging`.
- `database` chứa `db_prod`.

Sơ đồ sau là **quan hệ nhóm**, không phải cây thư mục vật lý:

```mermaid
flowchart TB
    all["all: mọi host"]
    prod["prod"]
    staging["staging"]
    web["web"]
    database["database"]
    webprod["web_prod"]
    dbprod["db_prod"]
    webstg["web_staging"]
    web01["web01, web02"]
    db01["db01"]
    webstg01["webstg01"]
    ops["ops01 (ungrouped)"]

    all --> prod
    all --> staging
    all --> web
    all --> database
    all --> ops
    prod --> webprod
    prod --> dbprod
    staging --> webstg
    web --> webprod
    web --> webstg
    database --> dbprod
    webprod --> web01
    dbprod --> db01
    webstg --> webstg01
```

`web_prod` là **nhóm con của cả `prod` và `web`**. Host `web01` do đó cũng là thành viên gián tiếp của `prod` và `web`; không cần ghi host đó lặp lại trong phần khai báo hai nhóm cha. Cấu trúc này là **đồ thị có hướng không chu trình (DAG)**: một nhóm có thể có nhiều cha và nhiều con, nhưng không được dẫn ngược lại chính nó.

### 4.1. Khai báo bằng file INI

File `inventory.ini` hoàn chỉnh:

```ini
# Host chưa nằm trong nhóm nghiệp vụ nào
ops01 ansible_host=192.0.2.50

# Nhóm lá: khai báo host cụ thể
[web_prod]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[db_prod]
db01 ansible_host=192.0.2.21

[web_staging]
webstg01 ansible_host=192.0.2.31

# Nhóm cha: chứa tên các NHÓM CON, không chứa IP/host
[prod:children]
web_prod
db_prod

[staging:children]
web_staging

[web:children]
web_prod
web_staging

[database:children]
db_prod
```

Quy tắc cú pháp INI:

1. `[web_prod]` là mục chứa danh sách **host**.
2. `[prod:children]` là mục chứa danh sách **tên group**; từng dòng `web_prod`, `db_prod` trỏ đến nhóm con đã được định nghĩa.
3. `[prod:vars]` (xem phần biến bên dưới) là mục chứa **biến nhóm**; không đặt host tại đây.
4. Tên trong `[group:children]` phải khớp chính xác tên group. Tránh typo như `webprods` thay cho `web_prod`.
5. Host đứng ngoài bất kỳ section nào, ví dụ `ops01`, mặc định thuộc `ungrouped` nếu không xuất hiện trong nhóm nào khác.

Đặc biệt, không viết:

```ini
# SAI Ý NGHĨA: bên trong :children phải là tên GROUP
[prod:children]
web01
web02
```

Đoạn trên cố coi `web01` và `web02` là **tên nhóm con**. Nếu muốn gán host trực tiếp vào `prod` thì dùng `[prod]`; nếu muốn gom nhóm web, dùng `[web_prod]` rồi khai báo `web_prod` trong `[prod:children]`.

### 4.2. Khai báo tương đương bằng file YAML

File `inventory.yml` có cùng tập host và quan hệ nhóm:

```yaml
---
all:
  hosts:
    ops01:
      ansible_host: 192.0.2.50
  children:
    prod:
      children:
        web_prod:
          hosts:
            web01:
              ansible_host: 192.0.2.11
            web02:
              ansible_host: 192.0.2.12
        db_prod:
          hosts:
            db01:
              ansible_host: 192.0.2.21
    staging:
      children:
        web_staging:
          hosts:
            webstg01:
              ansible_host: 192.0.2.31
    web:
      children:
        web_prod: {}
        web_staging: {}
    database:
      children:
        db_prod: {}
```

Trong YAML inventory, các khóa quan trọng là **`hosts`**, **`children`** và **`vars`**. Mỗi host hoặc group là một key trong mapping; dấu `:` và mức thụt lề có ý nghĩa. Ví dụ `web_prod: {}` bên dưới `web.children` tham chiếu nhóm `web_prod` đã được khai báo ở nhánh `prod`. Đó **không phải host mới** và không tạo bản sao nhóm.

Với định dạng YAML, nên đặt `all` ở cấp đầu của file, đặc biệt khi khai báo biến cho `all`. Đối với một nhóm, không được khai báo hai khóa `hosts:` hoặc hai khóa `children:` trùng nhau trong cùng mapping: các YAML parser có thể ghi đè khóa cũ hoặc báo lỗi; hãy gộp các mục vào **một** mapping.

INI ngắn gọn và thuận tiện với hạ tầng nhỏ; YAML giúp thấy cấu trúc lồng nhau, kiểu dữ liệu biến và các nhóm cha/con phức tạp rõ hơn. Có thể dùng cả hai dạng inventory trong cùng hệ sinh thái, nhưng **mỗi ví dụ ở đây là một inventory riêng** để tránh vô tình tải trùng nguồn khi thực hành.

## 5. Nhóm cha/con hoạt động như thế nào?

### 5.1. Kế thừa membership theo chiều từ con lên cha

Nếu `prod` chứa `web_prod`, và `web_prod` chứa `web01`, thì pattern `prod` sẽ chọn `web01`. Tương tự, `web` chứa `web_prod` và `web_staging` nên pattern `web` chọn cả web production lẫn staging.

Với ví dụ trên:

| Pattern/group được chọn | Danh sách host phù hợp |
| --- | --- |
| `all` | `ops01`, `web01`, `web02`, `db01`, `webstg01` |
| `ungrouped` | `ops01` |
| `prod` | `web01`, `web02`, `db01` |
| `staging` | `webstg01` |
| `web` | `web01`, `web02`, `webstg01` |
| `database` | `db01` |
| `web_prod` | `web01`, `web02` |

Nhóm cha không làm host của mình “di chuyển” khỏi nhóm con. Membership được **mở rộng**: host thuộc nhóm con thì cũng thuộc tất cả các nhóm cha của nó.

### 5.2. Một host hoặc group có thể xuất hiện nhiều nơi

Điều hợp lệ:

- `web01` vừa thuộc `web_prod` vừa được gán trực tiếp vào một nhóm khu vực như `hcm`.
- `web_prod` có hai cha là `prod` và `web`.
- `web01` được định nghĩa nhiều lần trong inventory từ những nguồn khác nhau.

Ansible dùng một đối tượng host/group logic theo tên. Các khai báo lặp có thể bổ sung membership hoặc biến; **định nghĩa biến trùng tên** có thể bị ghi đè theo thứ tự tải và quy tắc ưu tiên. Đừng dùng việc lặp host để mong playbook chạy hai lần trên cùng máy.

Điều **không hợp lệ** là tạo vòng lặp, chẳng hạn:

```ini
# Sai về mặt quan hệ: a -> b -> a
[a:children]
b

[b:children]
a
```

Không có ý nghĩa “nhóm cha vô hạn” hay “đi lên rồi quay về” trong inventory. Nếu phát hiện quan hệ vòng, cần sửa cấu trúc nhóm.

## 6. Biến của host, group cha và group con

Nhóm không chỉ giúp **chọn host**, mà còn giúp **chia sẻ biến** cho những host có đặc điểm chung. Ví dụ môi trường production dùng một giá trị `deployment_stage`, trong khi nhóm web dùng cổng ứng dụng `app_port`.

Ví dụ INI (có thể **bổ sung** sau phần khai báo nhóm trong `inventory.ini`):

```ini
[all:vars]
ansible_user=deploy
timezone=UTC

[prod:vars]
deployment_stage=production

[staging:vars]
deployment_stage=staging

[web:vars]
app_port=8080

[web_prod:vars]
app_port=8443
```

Sau đó, nếu cần một giá trị riêng trên đúng host `web01`, điều chỉnh dòng khai báo trong `[web_prod]`:

```ini
[web_prod]
web01 ansible_host=192.0.2.11 app_port=9443
web02 ansible_host=192.0.2.12
```

Ở đây, thứ tự ưu tiên **trong phạm vi biến inventory**, từ thấp lên cao, là:

```text
all
  < nhóm cha (prod, web)
  < nhóm con (web_prod)
  < biến của host (web01)
```

Ví dụ giá trị nhận được:

| Host | `deployment_stage` | `app_port` | Vì sao? |
| --- | --- | --- | --- |
| `web01` | `production` | `9443` | `web01` ghi đè biến cổng từ `web_prod` và `web` |
| `web02` | `production` | `8443` | Kế thừa từ `web_prod`, ưu tiên hơn `web` |
| `webstg01` | `staging` | `8080` | Kế thừa stage từ `staging`, cổng từ `web` |
| `db01` | `production` | Không đặt trong ví dụ | Thuộc `db_prod` và `prod`, không thuộc `web` |

Các giá trị ở bảng trên nói về **biến inventory**; các nguồn khác như play vars, task vars, extra vars hoặc tham số dòng lệnh có thể áp dụng quy tắc ưu tiên riêng khi chạy playbook. Để xác minh một giá trị tại thời điểm sử dụng, cần biết toàn bộ ngữ cảnh thực thi.

### 6.1. Khi nhiều nhóm cùng cấp khai báo trùng biến

Vì `web_prod` có hai cha (`web` và `prod`), bạn cần tránh gán cùng một biến với các giá trị mâu thuẫn ở hai nhóm cha nếu không có lý do rõ ràng.

Theo cơ chế mặc định, khi hai nhóm có cùng mức ưu tiên về quan hệ cha/con, Ansible hợp nhất nhóm theo thứ tự tên; giá trị ở nhóm được xử lý sau có thể ghi đè giá trị trước. Có thể điều chỉnh bằng biến **`ansible_group_priority`** ngay trong nguồn inventory; nhóm có số lớn hơn được hợp nhất sau và có ưu tiên cao hơn trong các nhóm cùng mức. Giá trị mặc định là `1`.

Ví dụ độc lập:

```yaml
all:
  children:
    a_group:
      vars:
        region: north
        ansible_group_priority: 10
      hosts:
        example01:
    b_group:
      vars:
        region: south
      hosts:
        example01:
```

Với `ansible_group_priority: 10` ở `a_group`, giá trị inventory `region` của `example01` được chọn từ `a_group`, mặc dù tên `b_group` xếp sau theo bảng chữ cái. Biến `ansible_group_priority` phải được khai báo **trong nguồn inventory** vì nó cần thiết ngay khi tải dữ liệu; không đặt nó trong `group_vars/` rồi kỳ vọng nó điều khiển thứ tự tải.

Lưu ý Ansible mặc định ưu tiên **ghi đè** khi biến trùng tên, không tự động ghép hai map tùy ý theo mong muốn. Với các biến dict phức tạp, cần xem quy tắc variable precedence và hành vi hash merge của phiên bản Ansible đang sử dụng.

### 6.2. Khi nào dùng group_vars và host_vars?

Khi inventory lớn, thay vì nhồi nhiều biến trong `[group:vars]` hoặc `vars:`, bạn có thể tách chúng ra file YAML:

```text
ansible-project/
├── inventory.yml
├── group_vars/
│   ├── all.yml
│   ├── prod.yml
│   ├── web.yml
│   └── web_prod.yml
├── host_vars/
│   └── web01.yml
└── site.yml
```

Ví dụ nội dung minh họa `group_vars/web_prod.yml`:

```yaml
---
app_port: 8443
```

Tên file phải khớp **tên group/host trong inventory**. Plugin `host_group_vars` tìm những file này tương ứng với nguồn inventory hoặc thư mục playbook theo quy tắc của Ansible. Nếu dùng nhiều inventory source, nhiều thư mục biến hoặc các plugin biến khác, thứ tự nạp và ưu tiên có thể phức tạp hơn; nên kiểm tra kết quả cuối cùng bằng `ansible-inventory --host` và khi cần, bằng một playbook debug có kiểm soát.

Không lưu mật khẩu, SSH private key hoặc token dạng rõ trong file inventory hay `group_vars`. Với dữ liệu bí mật có thể dùng Ansible Vault hoặc secret manager; hạn chế in biến nhạy cảm qua lệnh xem inventory và log CI.

## 7. Chọn tập host bằng group và pattern

Một group trong inventory có thể được dùng trực tiếp ở `hosts:` trong playbook, trong lệnh `ansible`, hoặc ở `--limit` khi triển khai:

```yaml
---
- name: Xem danh sach web production
  hosts: "web:&prod"
  gather_facts: false
  tasks:
    - name: In ten host va nhom cua host
      ansible.builtin.debug:
        msg: "Host={{ inventory_hostname }}; groups={{ group_names | join(', ') }}"
```

Đây là một ví dụ để hiển thị metadata inventory; `debug` không triển khai cấu hình máy đích. Kết hợp `web` và `prod` với dấu `&` giúp chỉ chọn web server thuộc production.

| Pattern | Ý nghĩa trên inventory ví dụ |
| --- | --- |
| `all` | Tất cả host, gồm `ops01` |
| `web` | Tất cả web production và staging |
| `prod` | Các máy production (web + database) |
| `web:&prod` | Giao hai tập: `web01`, `web02` |
| `web:!staging` | Các web host không thuộc staging: `web01`, `web02` |
| `prod:staging` | Hợp hai tập: `web01`, `web02`, `db01`, `webstg01` |
| `web01` | Chỉ host alias `web01` |

Trong Ansible pattern, `:` hoặc dấu phẩy biểu diễn phép hợp, `:&` biểu diễn phép giao, và `:!` biểu diễn phép loại trừ. Với shell có xử lý dấu `!` hoặc `&` đặc biệt, hãy **đặt pattern trong dấu nháy** để shell truyền nguyên văn cho Ansible.

Ví dụ một playbook quản lý Nginx theo nhóm web:

```yaml
---
- name: Cau hinh Nginx cho nhom web
  hosts: web
  become: true
  tasks:
    - name: Bao dam Nginx da duoc cai dat
      ansible.builtin.package:
        name: nginx
        state: present
```

Với `hosts: web`, task nhắm tới cả `web01`, `web02` và `webstg01`. Nếu muốn triển khai trước trên production web, có thể sửa `hosts: "web:&prod"` hoặc chỉ định `--limit web_prod` khi chạy. Thực hành nên bắt đầu bằng `--list-hosts`, sau đó `--syntax-check`, `--check` và `--diff` khi module hỗ trợ, rồi mới cho phép thay đổi thật.

## 8. Kiểm chứng cấu trúc mà chưa kết nối vào host

Điểm mạnh của inventory là bạn có thể kiểm tra **host/group và biến trước khi chạy task**. Các lệnh dưới đây chạy trên **control node** có `ansible-core`; bạn chỉ cần tạo một trong hai file `inventory.ini` hoặc `inventory.yml` từ phần 4.

### 8.1. Xem cây quan hệ group

```bash
ansible-inventory -i inventory.ini --graph

# Thêm biến (chỉ dùng khi chắc rằng đầu ra không lộ dữ liệu nhạy cảm)
ansible-inventory -i inventory.ini --graph --vars
```

Kết quả `--graph` mô tả nhóm cha, nhóm con và host. Vì một nhóm có thể có nhiều cha, cùng một tên nhóm/host có thể xuất hiện trên nhiều nhánh đồ thị hiển thị; đó **không phải** nhiều máy bị tạo trùng.

### 8.2. Xem toàn bộ inventory và một host

```bash
# Xuất inventory đã phân giải thành dữ liệu dạng JSON
ansible-inventory -i inventory.ini --list

# Xem biến inventory đã áp dụng cho một host
ansible-inventory -i inventory.ini --host web01

# Kiểm tra YAML inventory có cùng cấu trúc hay không
ansible-inventory -i inventory.yml --graph
```

Với `--host web01`, nếu bạn đã thêm các biến ở phần 6, sẽ thấy kết quả phản ánh quá trình kết hợp biến inventory theo group/host. Các giá trị trả về còn tùy plugin và nguồn biến đang được bật. Không nên công bố output `--list` hoặc `--host` khi có thể chứa secret đã giải mã hoặc thông tin hạ tầng nhạy cảm.

### 8.3. Liệt kê host của pattern trước khi chạy

```bash
ansible -i inventory.ini web --list-hosts
ansible -i inventory.ini prod --list-hosts
ansible -i inventory.ini 'web:&prod' --list-hosts
ansible -i inventory.ini 'web:!staging' --list-hosts
```

Kết quả kỳ vọng:

| Lệnh chọn group/pattern | Số host | Host |
| --- | ---: | --- |
| `web` | 3 | `web01`, `web02`, `webstg01` |
| `prod` | 3 | `web01`, `web02`, `db01` |
| `web:&prod` | 2 | `web01`, `web02` |
| `web:!staging` | 2 | `web01`, `web02` |

Lệnh `--list-hosts` không yêu cầu SSH/WinRM đến máy đích; nó chỉ kiểm tra tập host mà Ansible chọn từ inventory. Trước khi chạy một playbook có tác động cấu hình, có thể dùng:

```bash
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web_prod --list-hosts
```

Hai lệnh này giả định bạn đã có `site.yml`; chúng **chỉ liệt kê** host sẽ được dùng cho từng play, chưa thực thi task. Đối với một play có `hosts: web`, `--limit web_prod` thu hẹp lại thành `web01` và `web02`.

## 9. Những sai sót thường gặp khi tổ chức host/group

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `prod` không có host | Gõ sai tên nhóm trong `[prod:children]` hoặc YAML `children:`; nhóm con trống | Dùng `--graph` xác nhận quan hệ; sửa tên group đúng chính tả |
| Playbook chọn cả staging ngoài ý muốn | `hosts: web` bao gồm `web_staging` | Chọn `web:&prod` hoặc `--limit web_prod`, kiểm tra `--list-hosts` |
| Cùng một host xuất hiện ở nhiều nhánh cây | Host/group được chia sẻ giữa các parent group | Đây là đặc điểm bình thường của quan hệ nhiều-cha; kiểm tra tên host thống nhất |
| Một máy xuất hiện thành hai host độc lập | Cùng IP được khai báo bằng hai **alias khác nhau** | Chỉ định một alias chuẩn cho một máy nếu không cố ý quản lý hai đối tượng logic |
| Host có biến khác mong đợi | Giá trị trùng ở parent, child hoặc host; có nhiều nguồn inventory | Dùng `--host`, kiểm tra thứ tự ưu tiên và nguồn khai báo |
| Ansible báo lỗi nhóm con hoặc vòng nhóm | `:children` chứa tên host thay vì group, tham chiếu nhóm không tồn tại, hoặc quan hệ vòng | Sửa đồ thị nhóm, bảo đảm mỗi quan hệ parent → child hợp lệ |
| YAML inventory thiếu host sau khi sửa | Thụt lề sai, key trùng, hoặc nhầm `hosts`/`children` | So sánh với cấu trúc YAML mẫu và chạy `ansible-inventory --graph` |
| Biến INI gây lỗi kiểu dữ liệu | Biến gán trên dòng host có cách xử lý khác `[group:vars]` | Dùng YAML cho dữ liệu có kiểu, hoặc ép kiểu rõ ràng khi tiêu thụ biến |
| Pattern chọn sai host | Dùng IP trong pattern dù inventory khai báo alias; quên phân biệt hợp và giao | Chọn bằng tên inventory, nhóm hoặc pattern hợp lệ; thử `--list-hosts` |

### Phân biệt bốn trường hợp dễ nhầm

**(1) Group con và host con:** `[prod:children]` phải liệt kê **group**, không liệt kê **host**. Muốn đưa host trực tiếp vào `prod`, khai báo section `[prod]`.

**(2) Cùng host trong hai group và hai alias cùng IP:** `web01` ở `web` lẫn `prod` vẫn là một host inventory. Nhưng `web01` và `production-web-01` có cùng `ansible_host` vẫn là **hai host logic khác nhau** và có thể bị chọn như hai đối tượng độc lập.

**(3) Nhóm cha/con và thư mục group_vars:** `prod` là nhóm cha trong inventory khi có quan hệ `children`; việc tạo file `group_vars/prod.yml` chỉ gắn biến cho tên group đó, **không tự tạo** quan hệ cha/con.

**(4) Danh sách host và quyền kết nối:** inventory đúng mới cho biết Ansible **định nhắm đến host nào**. Muốn chạy module trên máy thật còn cần đường mạng, thông tin xác thực, connection plugin và quyền phù hợp. Kết quả `--graph` thành công không chứng minh kết nối SSH hoặc quyền `become` đã sẵn sàng.

## 10. Bài tập thực hành có tiêu chí kiểm chứng

Tạo file inventory cho một ứng dụng có hai môi trường `prod` và `staging`, mỗi môi trường gồm các nhóm `web_*` và `db_*`. Sau đó:

1. Tạo ít nhất **sáu host alias** ở các nhóm lá và một host chỉ thuộc `ungrouped`.
2. Dùng `:children` (INI) hoặc `children:` (YAML) để `prod` bao gồm cả web/database production; tạo thêm nhóm `web` gom web từ **hai môi trường**.
3. Gán `deployment_stage` ở nhóm môi trường, `app_port` ở nhóm `web`, rồi ghi đè `app_port` cho một nhóm lá hoặc một host.
4. Dùng `ansible-inventory --graph` vẽ cây nhóm; kiểm tra một nhóm lá được nhiều cha trỏ tới mà không tạo bản sao host.
5. Dùng `--host <alias>` quan sát biến cuối cùng của host có nhiều nhóm cha; giải thích nguồn từng giá trị.
6. Dùng `ansible -i <inventory> 'web:&prod' --list-hosts` và `'web:!staging'`; kiểm tra hai lệnh chọn cùng tập web production.
7. Thay đổi tên một group hoặc thêm host vào một group con; chứng minh host trong nhóm cha được cập nhật tự động mà không cần sửa danh sách host của nhóm cha.

**Tiêu chí đạt:** sơ đồ `--graph` đúng quan hệ cha/con, các pattern chọn đúng tập host, host nhiều nhóm chỉ là một đối tượng inventory, và bạn giải thích được thứ tự ưu tiên từ `all` → nhóm cha → nhóm con → host cho các biến nằm trong inventory.

## 11. Gợi ý tổ chức inventory khi vận hành hạ tầng lớn

Khi số máy tăng, nên ưu tiên **cách đặt nhóm ổn định và có ý nghĩa vận hành**. Nhóm theo vai trò như `web` hoặc `database` dùng để áp dụng roles/collections; nhóm theo môi trường như `prod` hoặc `staging` dùng để giới hạn triển khai; nhóm theo khu vực hỗ trợ cấu hình DNS, NTP và mạng. Một nhóm lá có thể kết hợp các chiều này bằng nhiều quan hệ cha.

Inventory có thể được lưu thành một file, nhiều inventory source trong thư mục hoặc tạo bởi plugin động từ hạ tầng cloud. Khi nạp nhiều nguồn, Ansible có thể gộp host/group trùng tên và áp dụng quy tắc ưu tiên biến theo thứ tự tải; vì vậy cần quy ước nguồn sở hữu host và kiểm tra dữ liệu tổng hợp. Với inventory động, nguyên tắc **host, group, parent và child** vẫn giữ nguyên.

Trước một lần thay đổi sản xuất, hãy xác định tập host bằng `--list-hosts`, kiểm tra biến qua `ansible-inventory` trong phạm vi bảo mật phù hợp, rồi kiểm tra cú pháp và chạy thử với `--check`/`--diff` khi module hỗ trợ. Có thể kết hợp `serial` và `--limit` để giảm phạm vi ảnh hưởng. Phần quản lý secrets dùng Vault/secret manager cần được gắn đúng tên nhóm/host nhưng không được in giá trị bí mật ra đầu ra kiểm tra.

## Tài liệu tham khảo

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): host, group, định dạng INI/YAML, nhóm ngầm định, quan hệ parent/child và kế thừa biến.
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): union/intersection/exclusion và lựa chọn host theo pattern.
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): nguồn inventory động khi quản lý nhiều máy.
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): cách dùng `--graph`, `--host`, `--list` để xác minh dữ liệu inventory.
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): thứ tự ưu tiên biến trong playbook và inventory.
