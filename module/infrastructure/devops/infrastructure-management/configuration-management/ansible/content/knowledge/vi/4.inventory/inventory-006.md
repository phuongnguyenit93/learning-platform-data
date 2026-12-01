# Tổ chức group_vars và host_vars theo cấu trúc dự án

Trong Ansible, **inventory** trả lời câu hỏi *quản lý những máy nào*, còn các biến xác định *mỗi nhóm máy hoặc từng máy cần được cấu hình ra sao*. Khi dự án có nhiều web server, database server, môi trường development/staging/production, việc ghi hết biến ngay trong inventory hoặc sao chép biến vào từng playbook sẽ nhanh chóng gây trùng lặp và sai sót.

Hai thư mục **`group_vars/`** và **`host_vars/`** giải quyết vấn đề này: Ansible có thể tự nạp các file biến dựa trên **tên group** và **tên host trong inventory**. Bài học hướng dẫn thiết kế cấu trúc dễ bảo trì, đọc đúng thứ tự ưu tiên, tách biến theo môi trường và kiểm chứng cấu hình thực tế trước khi áp dụng thay đổi.

Đây là nội dung thuộc chương **Inventory** của module tự động hóa cấu hình hạ tầng bằng Ansible, làm nền tảng cho playbook, Jinja2, roles, collections, Vault và quản lý cấu hình nhiều máy nhất quán.

## 1. Hiểu đúng vai trò của group_vars và host_vars

Giả sử có ba máy web và hai máy cơ sở dữ liệu. Các máy web cùng dùng một loại dịch vụ và cổng ứng dụng; một máy web đặc biệt cần cổng khác; toàn môi trường sử dụng chung tài khoản SSH.

Nếu lưu tất cả biến trực tiếp bên cạnh từng host, mỗi khi đổi giá trị chung bạn phải sửa nhiều nơi. Hãy phân loại theo phạm vi:

| Phạm vi | Vị trí thường dùng | Ví dụ biến | Khi nào nên đặt ở đó |
| --- | --- | --- | --- |
| Toàn bộ inventory | `group_vars/all.yml` hoặc `group_vars/all/*.yml` | `environment_name`, `ansible_user` | Mọi host cùng chia sẻ giá trị trong môi trường đó |
| Một nhóm host | `group_vars/web.yml`, `group_vars/database.yml` | `app_port`, `db_port` | Các thành viên thuộc cùng nhóm cần cùng chính sách |
| Một host cụ thể | `host_vars/web-dev-01.yml` | `app_port` đặc biệt, `ansible_host` riêng | Giá trị thật sự khác biệt cho đúng host đó |
| Vai trò tái sử dụng | `roles/web/defaults/main.yml` | `web_listen_port` mặc định | Giá trị mặc định của role, cho phép inventory ghi đè theo môi trường |

`group_vars` là tên thư mục có ý nghĩa đặc biệt đối với Ansible, tương tự `host_vars`. Tên file hoặc thư mục con trong đó phải **khớp tên group/host mà Ansible nhận diện**:

```text
[web]                  => group_vars/web.yml
web-dev-01             => host_vars/web-dev-01.yml
[database]             => group_vars/database.yml
nhóm all mặc định      => group_vars/all.yml
```

Đừng nhầm **tên inventory** với IP kết nối. Nếu inventory khai báo `web-dev-01 ansible_host=192.0.2.11` thì dùng `host_vars/web-dev-01.yml`, **không** dùng `host_vars/192.0.2.11.yml`. IP là endpoint; `web-dev-01` mới là khóa host trong inventory.

### 1.1. Cơ chế tự động nạp

Với cơ chế mặc định thường gặp trong `ansible-core`, vars plugin `host_group_vars` tìm các file biến gắn với group/host. Bạn **không cần** viết `vars_files:` trong mọi play để nạp các file chuẩn này.

Những cách bố trí thường dùng:

```text
group_vars/
  all.yml
  web.yml
  database.yml

host_vars/
  web-dev-01.yml
  web-dev-02.yml
```

Hoặc khi một group có nhiều file, dùng thư mục trùng tên group:

```text
group_vars/
  all/
    main.yml
  database/
    main.yml
    vault.yml

host_vars/
  web-dev-01/
    main.yml
```

Ansible có thể đọc các file biến hợp lệ trong thư mục con tương ứng. Dùng phần mở rộng `.yml` hoặc `.yaml` nhất quán giúp dễ đọc và dễ kiểm tra. Khi tách một group thành nhiều file, tránh đặt cùng một khóa biến ở nhiều file rồi phụ thuộc vào thứ tự nạp để quyết định giá trị cuối cùng.

**Giới hạn cần nhớ:** Việc tự nạp trên phụ thuộc cấu hình vars plugin. Các môi trường Ansible được tùy chỉnh sâu có thể thay đổi hành vi này; bài này sử dụng cơ chế `host_group_vars` phổ biến của `ansible-core`.

## 2. Đặt thư mục biến ở đâu trong dự án?

Ansible có thể tìm `group_vars/` và `host_vars/` **tương đối với nguồn inventory** hoặc **tương đối với thư mục playbook** trong những trường hợp được hỗ trợ. Vị trí này quyết định biến được nạp cho môi trường nào.

### 2.1. Cấu trúc nhỏ: một inventory, một playbook

```text
ansible-project/
├── inventory.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
├── host_vars/
│   └── web-01.yml
└── site.yml
```

Mô hình này phù hợp cho lab hoặc dự án nhỏ chỉ có một môi trường. Dù dễ bắt đầu, về sau sẽ khó cô lập biến khi có `dev` và `prod`.

### 2.2. Cấu trúc khuyến nghị: tách từng môi trường

```text
ansible-project/
├── ansible.cfg
├── site.yml
├── roles/
│   └── web/
│       ├── defaults/
│       │   └── main.yml
│       └── tasks/
│           └── main.yml
└── inventories/
    ├── dev/
    │   ├── hosts.yml
    │   ├── group_vars/
    │   │   ├── all/
    │   │   │   └── main.yml
    │   │   ├── web.yml
    │   │   └── database/
    │   │       ├── main.yml
    │   │       └── vault.yml
    │   └── host_vars/
    │       └── web-dev-01.yml
    └── prod/
        ├── hosts.yml
        ├── group_vars/
        │   ├── all/
        │   │   └── main.yml
        │   ├── web.yml
        │   └── database/
        │       ├── main.yml
        │       └── vault.yml
        └── host_vars/
            └── web-prod-01.yml
```

Mỗi môi trường có inventory riêng và các biến riêng. Tên nhóm (`web`, `database`) có thể giống nhau giữa `dev` và `prod`, nhưng giá trị biến nằm trong các thư mục tương ứng:

- `inventories/dev/group_vars/all/main.yml` chỉ mô tả mặc định cấp inventory của `dev` khi bạn chọn inventory `dev`.
- `inventories/prod/group_vars/all/main.yml` mô tả mặc định cấp inventory của `prod`.
- `inventories/dev/host_vars/web-dev-01.yml` chứa ngoại lệ đúng host `web-dev-01`.
- `roles/web/defaults/main.yml` chứa mặc định thuộc role và có thể dùng chung ở các môi trường.

Cách này giúp cùng một playbook `site.yml` chạy với từng inventory mà vẫn nhận các giá trị môi trường tương ứng.

**Lưu ý vị trí tương đối:** Với `ansible-playbook`, vars plugin cũng có thể tìm thư mục biến cạnh playbook. Nếu vừa có `group_vars/` ở root dự án, vừa có `inventories/prod/group_vars/`, bạn cần hiểu rõ nguồn nào cung cấp biến và độ ưu tiên của chúng. Với người mới, nên đặt biến đặc thù môi trường ở **cạnh inventory tương ứng** và tránh trùng tên biến cùng mục đích ở nhiều nơi.

Các lệnh khác như `ansible-inventory` thường tra theo inventory; khi cần đưa thêm ngữ cảnh thư mục playbook có thể dùng tùy chọn `--playbook-dir`. Luôn chỉ rõ đường dẫn `-i` để không vô tình dùng inventory mặc định khác.

## 3. Ví dụ hoàn chỉnh: inventory cho dev và prod

Các địa chỉ thuộc `192.0.2.0/24` trong ví dụ là địa chỉ dành cho tài liệu; chúng **không phải** endpoint có thể chạy trực tiếp. Hãy thay bằng IP hoặc DNS lab hợp lệ trước khi thử kết nối.

### 3.1. Khai báo host và group của dev

File `inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-dev-01:
          ansible_host: 192.0.2.11
        web-dev-02:
          ansible_host: 192.0.2.12
    database:
      hosts:
        db-dev-01:
          ansible_host: 192.0.2.21
```

Dưới `hosts:`, `web-dev-01`, `web-dev-02`, `db-dev-01` là **tên inventory**. Biến `ansible_host` chỉ ra địa chỉ kết nối tới từng máy. Group `all` là group đặc biệt chứa mọi host trong inventory.

File `inventories/dev/group_vars/all/main.yml`:

```yaml
---
environment_name: dev
ansible_user: deploy
ansible_port: 22
app_port: 8080
```

Những biến này được áp dụng cho toàn bộ host của inventory `dev`, trừ khi nguồn có ưu tiên cao hơn ghi đè chúng. Bạn có thể đặt giá trị chung về kết nối, proxy, thời gian chờ hoặc chính sách môi trường ở đây; tránh đưa biến chỉ có ý nghĩa với một loại server vào `all` nếu không cần.

File `inventories/dev/group_vars/web.yml`:

```yaml
---
app_port: 8081
web_service_name: nginx
```

Những giá trị này chỉ áp dụng với host thuộc nhóm `web`. `app_port: 8081` ghi đè `app_port: 8080` từ nhóm `all` cho các thành viên của nhóm `web`.

File `inventories/dev/host_vars/web-dev-01.yml`:

```yaml
---
app_port: 8082
```

Đây là ngoại lệ dành riêng cho `web-dev-01`. Không cần tạo file `host_vars` cho `web-dev-02` nếu máy đó hoàn toàn dùng giá trị của group.

File `inventories/dev/group_vars/database/main.yml`:

```yaml
---
db_port: 5432
```

Dữ liệu bí mật của nhóm `database` sẽ được đặt riêng trong `database/vault.yml` đã mã hóa, không ghi trực tiếp vào file ví dụ này. Phần Vault sẽ được đề cập ở mục 7.

### 3.2. Khai báo inventory cho prod

File `inventories/prod/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 192.0.2.101
    database:
      hosts:
        db-prod-01:
          ansible_host: 192.0.2.201
```

File `inventories/prod/group_vars/all/main.yml`:

```yaml
---
environment_name: prod
ansible_user: deploy
ansible_port: 22
app_port: 8080
```

File `inventories/prod/group_vars/web.yml`:

```yaml
---
app_port: 9080
web_service_name: nginx
```

File `inventories/prod/host_vars/web-prod-01.yml`:

```yaml
---
app_port: 9081
```

File `inventories/prod/group_vars/database/main.yml`:

```yaml
---
db_port: 5432
```

Như vậy, cấu hình có chủ đích:

| Host inventory | Môi trường | Group | `app_port` hiệu lực |
| --- | --- | --- | --- |
| `web-dev-01` | dev | web | `8082` từ `host_vars` |
| `web-dev-02` | dev | web | `8081` từ `group_vars/web.yml` |
| `web-prod-01` | prod | web | `9081` từ `host_vars` |

Trong ví dụ, các host database vẫn có `app_port` từ `all`, dù hiện chưa dùng đến biến đó. Đây là dấu hiệu thiết kế có thể cải thiện: nếu `app_port` chỉ liên quan web, hãy **chuyển mặc định của nó sang `group_vars/web.yml`** và chỉ dùng `host_vars` cho ngoại lệ. Bài giữ nó ở `all` để minh họa sự ghi đè qua nhiều cấp.

## 4. Biến nào thắng khi bị khai báo nhiều lần?

Đối với **các biến inventory cùng tên** trong một cấu trúc group/host đơn giản, Ansible hợp nhất từ phạm vi rộng hơn đến cụ thể hơn. Có thể hình dung:

```text
group_vars/all
      |
      v
group_vars/<group cha>
      |
      v
group_vars/<group con>
      |
      v
host_vars/<host>
      |
      v
Gia tri inventory hieu luc cho host
```

Ví dụ `web-dev-01` nhận `app_port` như sau:

```text
group_vars/all/main.yml  -> app_port = 8080
group_vars/web.yml       -> app_port = 8081
host_vars/web-dev-01.yml -> app_port = 8082  (gia tri cuoi trong inventory)
```

Trong cùng cấu trúc biến inventory, `host_vars` thường có ưu tiên cao hơn `group_vars`. Nhưng **độ ưu tiên tổng thể của biến Ansible có nhiều nguồn hơn**. Các biến từ play, task, role, facts, tham số CLI và đặc biệt `--extra-vars` có quy tắc ưu tiên riêng; không nên suy luận rằng `host_vars` luôn thắng mọi nguồn. `--extra-vars` có độ ưu tiên rất cao và thường ghi đè các biến cùng tên.

### 4.1. Một host thuộc nhiều group

Giả sử `web-dev-01` đồng thời thuộc `web` và `monitoring`, và hai group cùng định nghĩa `app_port`. Với các group cùng cấp, Ansible có thể hợp nhất theo thứ tự tên group, và có cơ chế `ansible_group_priority` để điều chỉnh thứ tự khi cần.

Tuy nhiên, việc dùng cùng một biến với hai ý nghĩa trong các group ngang hàng thường khiến cấu hình khó đoán. Nên tách theo phạm vi ngữ nghĩa, ví dụ:

- `web_app_port` dùng cho dịch vụ web.
- `monitoring_exporter_port` dùng cho exporter giám sát.

Nếu thực sự cần điều khiển thứ tự hợp nhất bằng `ansible_group_priority`, biến này phải được định nghĩa **trong nguồn inventory** vào lúc Ansible đang xử lý các group, không nên mong đặt nó trong `group_vars` sẽ thay đổi thứ tự nạp group như dự định.

### 4.2. Parent group và child group

Ví dụ inventory:

```yaml
---
all:
  children:
    application:
      children:
        web:
          hosts:
            web-dev-01:
              ansible_host: 192.0.2.11
```

Biến ở `group_vars/application.yml` có thể được kế thừa bởi nhóm con `web`. Nếu `group_vars/web.yml` khai báo cùng một khóa, biến của group con ưu tiên hơn group cha trong phép hợp nhất inventory.

### 4.3. Khi role cũng có biến

Đối với một role có thể tái sử dụng ở nhiều môi trường:

```yaml
# roles/web/defaults/main.yml
---
web_listen_port: 8080
```

Sau đó, môi trường prod có thể ghi đè:

```yaml
# inventories/prod/group_vars/web.yml
---
web_listen_port: 9080
```

Role vẫn dùng `{{ web_listen_port }}`, nhưng giá trị phù hợp từng môi trường được đưa từ inventory. Đây là lý do **`roles/<role>/defaults/main.yml`** thường là nơi phù hợp cho mặc định có thể ghi đè. `roles/<role>/vars/main.yml` có ưu tiên cao hơn nhiều biến inventory trong các ngữ cảnh thông thường; đặt cấu hình cần thay đổi theo môi trường vào đó có thể làm người vận hành khó ghi đè.

### 4.4. Đừng kiểm soát override bằng may rủi

Trong thư mục `group_vars/database/`, bạn có thể có `main.yml` và `vault.yml`. Việc tách file giúp phân loại biến theo chức năng, nhưng không nên tạo hai file cùng định nghĩa `db_port` rồi trông cậy vào thứ tự đọc file để xác định giá trị. Hãy giữ **một nguồn rõ ràng cho từng giá trị ở mỗi phạm vi**, dùng mức ưu tiên host/group một cách có chủ đích.

## 5. Host vars gắn với tên inventory, không gắn với IP

Giả sử inventory chứa:

```yaml
web:
  hosts:
    api-blue:
      ansible_host: 192.0.2.31
```

Khi dùng dạng khai báo bên trên bên trong `all.children` hợp lệ, tên inventory là `api-blue`. File host vars tương ứng:

```text
host_vars/api-blue.yml
```

Ngay cả khi IP thay đổi:

```yaml
api-blue:
  ansible_host: 192.0.2.44
```

File `host_vars/api-blue.yml` vẫn áp dụng cho cùng host logic. Điều này đặc biệt có ích khi VM được thay thế hoặc endpoint chuyển sang một tên DNS khác.

**Lỗi thường gặp:** Tạo `host_vars/192.0.2.31.yml` trong khi host lại được khai báo là `api-blue`. File đó không gắn với `api-blue`, vì Ansible tìm theo **tên inventory** chứ không tra theo nội dung của `ansible_host`.

Tương tự, file `group_vars/web.yml` chỉ dành cho group tên `web`. Nếu inventory đổi group thành `webservers`, bạn phải đổi tên file hoặc bố trí lại nhóm và biến phù hợp.

## 6. Đọc biến trong playbook và Jinja2

File `site.yml` sau đây giúp quan sát biến Ansible chọn cho từng host mà không cần thao tác thay đổi cấu hình:

```yaml
---
- name: Hien thi cau hinh tu inventory
  hosts: all
  gather_facts: false

  tasks:
    - name: Xem ten host, moi truong va diem ket noi
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          environment: "{{ environment_name }}"
          connection_target: "{{ ansible_host | default(inventory_hostname) }}"

    - name: Xem port cua nhom web
      ansible.builtin.debug:
        msg: "Web app port cua {{ inventory_hostname }} = {{ app_port }}"
      when: "'web' in group_names"
```

Các biểu thức liên quan:

| Biểu thức | Kết quả/ý nghĩa |
| --- | --- |
| `inventory_hostname` | Tên host mà Ansible chọn từ inventory, chẳng hạn `web-dev-01` |
| `ansible_host \| default(inventory_hostname)` | Địa chỉ kết nối nếu có, nếu không dùng tên inventory làm giá trị dự phòng |
| `group_names` | Danh sách group mà host hiện tại thuộc về, không bao gồm group ngầm định `all` |
| `app_port` | Giá trị đã được hợp nhất theo nguồn biến đang áp dụng |
| `hostvars['web-dev-01']['app_port']` | Đọc biến của host `web-dev-01` theo tên inventory, khi host đó có trong inventory đã nạp |
| `groups['web']` | Danh sách tên inventory thuộc group `web` |

Với inventory `dev`, phần debug dự kiến thể hiện `web-dev-01` dùng `8082` và `web-dev-02` dùng `8081`. Khi chạy với inventory `prod`, playbook cùng nội dung đọc các biến tương ứng và `web-prod-01` có `app_port = 9081`.

### 6.1. Kiểm tra host nào sẽ được chọn

Từ thư mục gốc dự án, chạy:

```bash
ansible-inventory -i inventories/dev/hosts.yml --graph
ansible-playbook -i inventories/dev/hosts.yml site.yml --list-hosts

ansible-inventory -i inventories/prod/hosts.yml --graph
ansible-playbook -i inventories/prod/hosts.yml site.yml --list-hosts
```

`--graph` hiển thị tên group/host mà inventory đã nạp; `--list-hosts` hiển thị host pattern của playbook sẽ chọn. Cả hai chưa phải kiểm thử SSH.

**Không gộp** `-i inventories/dev/hosts.yml` và `-i inventories/prod/hosts.yml` trong cùng lệnh khi mục tiêu là chạy một môi trường độc lập: Ansible có thể hợp nhất nhiều nguồn inventory, khiến playbook chọn cả host từ `dev` lẫn `prod` và các nhóm trùng tên bị trộn lại.

### 6.2. Kiểm tra biến hiệu lực cho từng host

```bash
ansible-inventory -i inventories/dev/hosts.yml --host web-dev-01
ansible-inventory -i inventories/dev/hosts.yml --host web-dev-02
ansible-inventory -i inventories/prod/hosts.yml --host web-prod-01
```

Đây là công cụ hữu ích để xác minh việc đọc `group_vars`/`host_vars`. Kết quả `--host` phản ánh các biến inventory mà lệnh nạp được; nó không bảo đảm kết quả cuối cùng của mọi biến tại thời điểm chạy task nếu playbook hoặc nguồn ưu tiên khác ghi đè chúng.

Nếu đã bổ sung các file mã hóa bằng Vault, hãy cung cấp đúng mật khẩu hoặc vault identity hợp lệ khi dùng các lệnh cần giải mã, ví dụ `--vault-id dev@prompt` hoặc `--vault-id prod@prompt`.

**Chú ý bảo mật:** `ansible-inventory --host`, `--list` và `ansible.builtin.debug` có thể làm lộ giá trị biến nhạy cảm trong terminal, log hoặc hệ thống CI. Chỉ kiểm tra và chia sẻ những trường không chứa bí mật; không in mật khẩu, token hoặc private key.

### 6.3. Kiểm tra YAML và thực thi có kiểm soát

```bash
ansible-playbook -i inventories/dev/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/dev/hosts.yml site.yml --limit web-dev-01
```

Với `site.yml` chỉ gồm các task `debug` và `gather_facts: false`, việc in biến không cần kết nối SSH tới máy đích. Để **kiểm tra kết nối thật**, cần dùng SSH hoặc module như `ansible.builtin.ping` với môi trường phù hợp, ví dụ:

```bash
ansible -i inventories/dev/hosts.yml web-dev-01 -m ansible.builtin.ping
```

Lệnh ping của Ansible kiểm tra kết nối và khả năng chạy module, thường cần Python phù hợp trên máy Linux đích; nó không phải ICMP ping. Khi chuyển sang playbook thay đổi cấu hình, nên chạy trên host lab trước, xem tác động bằng `--check --diff` nếu các module hỗ trợ, rồi mới triển khai rộng hơn. Check mode không thể mô phỏng đầy đủ mọi module.

## 7. Phối hợp group_vars, host_vars với Ansible Vault

Inventory thường chứa các thông số không nhạy cảm như cổng dịch vụ, feature flag hoặc đường dẫn dữ liệu. Mật khẩu, API token và khóa bí mật có thể cần cho cấu hình, nhưng **không được lưu plaintext trong file YAML rồi commit vào Git**.

Một cách tổ chức rõ ràng:

```text
inventories/
  prod/
    group_vars/
      database/
        main.yml
        vault.yml
```

File `database/main.yml` có thể tham chiếu giá trị bí mật mà không chứa giá trị đó:

```yaml
---
db_port: 5432
db_application_password: "{{ vault_db_application_password }}"
```

Tạo file `vault.yml` được mã hóa bằng Ansible Vault:

```bash
ansible-vault create --vault-id prod@prompt \
  inventories/prod/group_vars/database/vault.yml
```

Trình biên tập do Vault mở cho phép nhập biến `vault_db_application_password` thật; khi lưu, file được mã hóa. Ví dụ cú pháp YAML **chỉ để minh họa nội dung trước khi mã hóa**, không phải bản rõ để lưu trong repository:

```yaml
vault_db_application_password: "gia-tri-bi-mat-trong-lab"
```

Khi chạy playbook cần biến bí mật, cung cấp vault identity phù hợp:

```bash
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  --vault-id prod@prompt
```

Một số nguyên tắc quan trọng:

- Dùng tên như `vault_db_application_password` để dễ phân biệt biến lưu dưới dạng mã hóa và biến cấu hình mà role sử dụng.
- File `vault.yml` đã mã hóa có thể được quản lý trong Git theo chính sách của tổ chức. **Mật khẩu giải mã Vault** phải được quản lý tách biệt và bảo vệ đúng quyền truy cập.
- Ansible Vault mã hóa dữ liệu **khi lưu trữ**; sau khi giải mã để chạy task, cần kiểm soát log, output và quyền truy cập. Những task xử lý bí mật có thể cần `no_log: true`.
- Nếu môi trường dùng hệ quản lý bí mật tập trung hoặc cơ chế secret plugin, có thể thay cách lưu file Vault. Không cần đưa tất cả secrets vào `host_vars` chỉ vì chúng áp dụng cho từng máy.

Việc tách `main.yml` và `vault.yml` theo cùng group giúp vai trò mỗi file rõ ràng: một bên là thông số công khai, một bên là dữ liệu nhạy cảm đã mã hóa.

## 8. Quy ước thiết kế để dự án dễ mở rộng

### 8.1. Đặt biến theo phạm vi hẹp nhất nhưng không lặp

Hãy hỏi: “Giá trị này giống nhau với **mọi host**, **một group**, hay chỉ **một host**?” Nếu cả nhóm web cùng dùng `web_service_name: nginx`, hãy đặt trong `group_vars/web.yml` thay vì tạo bản sao ở từng file `host_vars`. Nếu chỉ một máy khác cổng, mới tạo ngoại lệ ở `host_vars`.

Nhưng cũng không nên lạm dụng `host_vars` để lưu toàn bộ cấu hình ứng dụng. Khi có rất nhiều ngoại lệ host, đó có thể là dấu hiệu group được phân loại chưa tốt hoặc playbook đang gắn quá nhiều logic vào từng máy.

### 8.2. Dùng tên biến có ngữ nghĩa

Nên dùng các tên rõ mục đích như `web_listen_port`, `db_port`, `monitoring_exporter_port`. Tránh những khóa chung chung như `port`, `path`, `name` khi nhiều role cùng chạy trên một host, vì chúng dễ vô tình ghi đè lẫn nhau.

Với role hoặc collection dùng nhiều nơi, có thể dùng tiền tố nhất quán cho biến thuộc role, ví dụ `web_` hoặc `nginx_`. Mục tiêu là người đọc biết biến tác động lên phần nào của hệ thống mà không phải truy ngược toàn bộ inventory.

### 8.3. Tách môi trường và giữ tên host dễ nhận diện

Các inventory có thể dùng cùng tên group `web` hoặc `database` để playbook được tái sử dụng. Tên host nên biểu thị môi trường khi có khả năng trộn inventory hoặc xem log đa môi trường, chẳng hạn `web-dev-01`, `web-prod-01`.

Khi dùng dynamic inventory từ cloud hoặc CMDB, tên group/host có thể do plugin sinh ra. Cần kiểm tra kết quả inventory thực tế trước khi đặt file `group_vars` hay `host_vars`; file phải khớp đúng tên được tạo, không khớp “tên hiển thị” trong bảng quản trị nếu hai giá trị khác nhau.

### 8.4. Giới hạn đường đi của biến môi trường

Một số nhóm muốn đặt cấu hình chung trong `group_vars` cạnh playbook và phần riêng trong `inventories/prod/group_vars`. Cách làm này có thể hợp lệ, nhưng cần thống nhất quy ước nguồn biến để tránh cùng một khóa có hai giá trị gây khó đọc.

Khi thay đổi cấu trúc thư mục, luôn kiểm tra lại bằng `ansible-inventory --host` và chạy một playbook `debug` trên môi trường lab. Không nên mặc định Ansible tự tìm mọi file ở mọi thư mục con của dự án.

## 9. Các lỗi thực tế và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra / hướng xử lý |
| --- | --- | --- |
| Biến trong `host_vars` không xuất hiện | Tên file đặt theo IP thay vì tên inventory; hoặc sai chính tả tên host | Dùng `ansible-inventory --graph`; so sánh đúng tên trong `hosts` với file `host_vars/<host>.yml` |
| Group vars bị bỏ qua | File không khớp tên group, đặt sai thư mục hoặc plugin không nạp file | Xem cấu trúc inventory, `--graph`, `--host` và vị trí `group_vars` |
| Giá trị của group không như mong đợi | Host còn thuộc group khác hoặc có host var ghi đè | Kiểm tra các group của host và tìm mọi nơi định nghĩa cùng khóa |
| Không tìm thấy biến khi chạy `ansible-inventory` nhưng playbook lại thấy | Biến được đặt cạnh thư mục playbook, không cạnh inventory | Kiểm tra vị trí file; dùng `--playbook-dir` nếu đúng ngữ cảnh và hỗ trợ |
| File YAML lỗi cú pháp | Thụt lề, tab, dấu `:`, dấu quote sai | Kiểm tra file cụ thể và chạy cú pháp/inventory với đường dẫn `-i` rõ ràng |
| Biến Vault báo lỗi giải mã | Thiếu vault password/identity hoặc dùng sai khóa | Dùng đúng `--vault-id` của môi trường; xác minh quy trình quản lý khóa |
| Lệnh chạy cả dev lẫn prod | Truyền nhiều nguồn `-i` hoặc dùng inventory mặc định không mong muốn | Xem `--list-hosts` trước khi chạy; giới hạn một môi trường khi cần |
| Playbook `debug` thành công nhưng SSH thất bại | `gather_facts: false` và task `debug` chỉ đánh giá biến cục bộ | Thử kết nối SSH thực hoặc `ansible.builtin.ping` tới host đích |
| Cấu hình role không nhận giá trị từ group vars | Role có biến ưu tiên cao hoặc một nguồn khác ghi đè | Kiểm tra `roles/<role>/vars`, `defaults`, play vars và extra vars |

**Quy trình xử lý ngắn:** trước hết kiểm tra **tên host/group → vị trí file → giá trị biến sau khi merge → nguồn biến ưu tiên cao hơn → kết nối SSH → module thực thi**. Cách này giúp phân biệt lỗi nạp inventory với lỗi thực thi trên máy đích.

## 10. Bài tập tự luyện

Xét cấu trúc sau:

```text
inventories/lab/
├── hosts.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
└── host_vars/
    └── web-02.yml
```

Nội dung `hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-01:
          ansible_host: 192.0.2.11
        web-02:
          ansible_host: 192.0.2.12
    database:
      hosts:
        db-01:
          ansible_host: 192.0.2.21
```

Nội dung các file biến:

```yaml
# group_vars/all.yml
app_port: 8000
environment_name: lab

# group_vars/web.yml
app_port: 8080

# host_vars/web-02.yml
app_port: 8088
```

Ba đoạn trong khối trên minh họa **nội dung của ba file riêng**, không phải một file YAML hợp nhất. Hãy trả lời:

1. `web-01` có `app_port` bao nhiêu?
2. `web-02` có `app_port` bao nhiêu?
3. `db-01` có `app_port` bao nhiêu trong ví dụ hiện tại?
4. Nếu đổi `ansible_host` của `web-02` thành `192.0.2.99`, file `host_vars/web-02.yml` còn được nạp không?
5. Nếu đổi tên inventory `web-02` thành `web-second` mà không đổi tên file host vars, điều gì xảy ra?
6. Lệnh nào nên chạy để kiểm tra giá trị inventory của `web-02` trước khi thử SSH?

**Đáp án:**

1. **`8080`**, do `group_vars/web.yml` ghi đè `all.yml`.
2. **`8088`**, do `host_vars/web-02.yml` ghi đè biến từ group `web`.
3. **`8000`**, vì chỉ có `all.yml` áp dụng cho host `db-01` đối với khóa này.
4. **Có.** File host vars được ghép theo tên inventory `web-02`, không theo IP kết nối.
5. File `host_vars/web-02.yml` không còn khớp host `web-second`; nếu không có nguồn biến khác, host sẽ nhận `8080` từ group `web`.
6. Dùng `ansible-inventory -i inventories/lab/hosts.yml --host web-02` để xem các biến inventory hiệu lực.

## 11. Checklist trước khi dùng cấu trúc này ở dự án thật

- [ ] Mỗi môi trường có inventory rõ ràng và được truyền bằng `-i`.
- [ ] `group_vars/all` chứa biến thật sự áp dụng toàn môi trường; biến riêng cho dịch vụ nằm ở group phù hợp.
- [ ] Tên `group_vars/<group>` và `host_vars/<host>` khớp chính xác group/host trong inventory.
- [ ] `host_vars` chỉ lưu ngoại lệ của từng host, không sao chép toàn bộ biến group.
- [ ] Các giá trị mặc định của role dùng `defaults/main.yml` nếu cần cho inventory ghi đè.
- [ ] Không có khóa biến trùng nhau một cách khó giải thích trong các group cùng cấp.
- [ ] Mật khẩu/token được quản lý bằng Vault hoặc secret manager theo quy trình, không được commit plaintext.
- [ ] Đã kiểm tra `--graph`, `--host`, `--list-hosts` để xác nhận host và biến trước khi chạy playbook thay đổi cấu hình.
- [ ] Đã thử trên môi trường lab/giới hạn host, kiểm tra thay đổi và quyền kết nối trước khi áp dụng nhiều máy.

Khi **inventory mô tả máy**, **`group_vars` mô tả chính sách chung**, **`host_vars` mô tả ngoại lệ** và **role cung cấp logic dùng lại**, bạn có thể vận hành nhiều máy với cùng playbook mà vẫn giữ được cấu hình đặc thù theo môi trường. Cấu trúc này cũng tạo nền tảng rõ ràng cho Jinja2, roles, Vault và quy trình kiểm tra thay đổi của Ansible.

