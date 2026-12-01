# Chọn host bằng pattern, phép hợp, giao và loại trừ

## 1. Mục tiêu bài học

Khi vận hành nhiều máy bằng Ansible, chọn **đúng tập host** quan trọng không kém viết playbook đúng: một pattern quá rộng có thể khiến cấu hình dành cho staging được áp dụng vào production, hoặc một đợt bảo trì tác động tới cả máy đang phục vụ lưu lượng. Trong chương **Inventory**, bài này hướng dẫn cách biến các nhóm host thành một tập đích rõ ràng và kiểm tra tập đó trước khi thực thi.

Sau bài học, bạn có thể:

1. Hiểu host pattern được Ansible so khớp với **tên host và tên nhóm trong inventory**.
2. Dùng các toán tử **hợp** (`:`, `,`), **giao** (`:&`) và **loại trừ** (`:!`) để chọn chính xác tập host.
3. Đọc đúng **thứ tự xử lý toán tử**, kể cả khi các thành phần được đặt khác thứ tự trong chuỗi pattern.
4. Kiểm chứng tập host bằng `ansible --list-hosts` và `ansible-playbook --list-hosts` trước một lần chạy.
5. Sử dụng `hosts:`, `--limit` và pattern cho các tác vụ triển khai, kiểm thử, chạy roles và bảo trì hạ tầng có kiểm soát.

Bài này thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, nơi inventory, kết nối, playbook, module, biến Jinja2, roles, collections và Ansible Vault phối hợp để tự động hóa cấu hình hạ tầng nhất quán.

## 2. Host pattern là gì?

**Inventory** ghi lại những managed node Ansible biết và các nhóm (groups) của chúng. **Host pattern** là biểu thức nói với Ansible *những host nào trong inventory cần được chọn*. Bạn có thể chọn một host, một nhóm, hợp của nhiều nhóm, giao với nhóm môi trường hoặc loại bỏ host đang bảo trì.

Ví dụ:

```bash
ansible -i inventory.ini web -m ansible.builtin.ping
```

Ở đây `web` là **pattern**; Ansible tìm những host thuộc nhóm `web` trong inventory được chỉ định bằng `-i`, sau đó mới thử kết nối và thực thi module. Các phép chọn host được xử lý **trên control node**, trước khi task chạy trên managed nodes.

Một pattern có thể xuất hiện ở hai vị trí quen thuộc:

- **Lệnh ad hoc:** đối số sau lệnh `ansible`, ví dụ `ansible web -i inventory.ini --list-hosts`.
- **Playbook:** giá trị của khóa `hosts:`, ví dụ `hosts: "web:&prod"`.

> Pattern là **bộ chọn host** dựa trên inventory. Nó không phải câu truy vấn DNS, không tự tìm kiếm máy trên mạng, không kiểm tra SSH hay quyền đăng nhập. Nếu một host có tên alias `web01` và `ansible_host=192.0.2.11`, pattern thường dùng **`web01`** hoặc nhóm chứa host đó; địa chỉ ở `ansible_host` là nơi Ansible kết nối, không tự trở thành tên inventory để pattern khớp.

### Mô hình tập hợp

Ký hiệu toán học giúp hiểu ba toán tử dễ hơn:

- `A ∪ B` (hợp): lấy host thuộc **A hoặc B**, kể cả host có mặt ở cả hai.
- `A ∩ B` (giao): chỉ lấy host thuộc **cả A và B**.
- `A \ B` (hiệu / loại trừ): lấy host thuộc **A nhưng không thuộc B**.

```mermaid
flowchart TD
    A["Tập host từ inventory"] --> B["Tạo tập ứng viên bằng phép hợp : hoặc ,"]
    B --> C["Giữ host thỏa điều kiện giao &"]
    C --> D["Loại host thuộc nhóm !"]
    D --> E["Tập host đích cuối cùng"]
    E --> F["--list-hosts để xác minh trước khi chạy"]
```

Trong thực tế một host có thể thuộc đồng thời nhiều nhóm, ví dụ `web`, `prod` và `zone_east`. Phép hợp không khiến Ansible chạy hai lần trên cùng host chỉ vì host nằm ở hai nhóm.

## 3. Dựng inventory mẫu để tính kết quả chính xác

Hãy tạo file `inventory.ini` sau trong thư mục lab. Những địa chỉ thuộc dải `192.0.2.0/24` dành cho ví dụ tài liệu; **không kết nối được tới các IP này chỉ bằng cách sao chép file**. Bài tập đầu tiên dùng `--list-hosts` nên không yêu cầu SSH đến các máy.

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
web03 ansible_host=192.0.2.13

[db]
db01 ansible_host=192.0.2.21
db02 ansible_host=192.0.2.22

[cache]
cache01 ansible_host=192.0.2.31

[prod]
web01
web02
db01
cache01

[staging]
web03
db02

[zone_east]
web01
web03
db01

[zone_west]
web02
db02
cache01

[maintenance]
web02
db02
```

Mô tả các nhóm của inventory:

| Nhóm | Thành viên |
| --- | --- |
| `web` | `web01`, `web02`, `web03` |
| `db` | `db01`, `db02` |
| `cache` | `cache01` |
| `prod` | `web01`, `web02`, `db01`, `cache01` |
| `staging` | `web03`, `db02` |
| `zone_east` | `web01`, `web03`, `db01` |
| `zone_west` | `web02`, `db02`, `cache01` |
| `maintenance` | `web02`, `db02` |

Inventory này có **6 host riêng biệt**. Các khai báo lặp lại cùng alias trong nhiều nhóm vẫn nói về **cùng một host**; Ansible gộp quan hệ thành viên nhóm. Mỗi host cũng nằm trong nhóm `all` mặc định. Trong inventory không cần khai báo `[all]` riêng.

Kiểm tra dữ liệu đã nạp:

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --list
```

`--graph` giúp quan sát nhóm và host; `--list` cho thấy dữ liệu inventory đã được phân tích. Lưu ý `--list` có thể hiển thị biến nhạy cảm nếu inventory chứa thông tin xác thực, nên kiểm soát nơi ghi/chia sẻ đầu ra khi dùng với dữ liệu thực.

## 4. Chọn một host, một nhóm hoặc tất cả host

Host pattern đơn giản nhất là tên một host hoặc một nhóm:

```bash
# Một host
ansible -i inventory.ini web01 --list-hosts

# Toàn bộ nhóm web
ansible -i inventory.ini web --list-hosts

# Tất cả các host mà inventory đã nạp
ansible -i inventory.ini all --list-hosts
```

Kết quả mong đợi:

| Pattern | Host được chọn | Số host |
| --- | --- | ---: |
| `web01` | `web01` | 1 |
| `web` | `web01`, `web02`, `web03` | 3 |
| `db` | `db01`, `db02` | 2 |
| `all` | `web01`, `web02`, `web03`, `db01`, `db02`, `cache01` | 6 |
| `ungrouped` | Không có host trong inventory ví dụ | 0 |

Một số lưu ý:

- `all` và `*` đều có thể dùng để chọn mọi host trong inventory, nhưng `all` dễ đọc hơn trong các playbook cần kiểm soát.
- `ungrouped` chỉ gồm host không thuộc nhóm người dùng định nghĩa ngoài `all`. Inventory ví dụ không có host như vậy.
- Chỉ nhập `web01` sẽ không chọn `web02` chỉ vì hai máy có IP gần nhau. Ansible dựa vào alias và thành viên nhóm.
- Một tên/nhóm không tồn tại có thể tạo cảnh báo `Could not match supplied host pattern`, khiến tập đích rỗng hoặc thiếu host.

## 5. Phép hợp: `:` hoặc `,`

Phép hợp được dùng khi muốn chọn tất cả host xuất hiện trong **bất kỳ** tập nào. Đặt tên nhóm hoặc tên host cách nhau bởi dấu hai chấm (`:`) hoặc dấu phẩy (`,`).

```bash
ansible -i inventory.ini 'web:db' --list-hosts
ansible -i inventory.ini 'web,db' --list-hosts
ansible -i inventory.ini 'web01,db02' --list-hosts
```

Hai pattern đầu chọn cùng một tập:

```text
web:db
= {web01, web02, web03} ∪ {db01, db02}
= {web01, web02, web03, db01, db02}
```

| Pattern | Kết quả |
| --- | --- |
| `web:db` | `web01`, `web02`, `web03`, `db01`, `db02` |
| `web,db` | Tương đương `web:db` |
| `web01,db02` | `web01`, `db02` |
| `web:prod` | `web01`, `web02`, `web03`, `db01`, `cache01` |
| `prod:staging` | Cả 6 host trong inventory mẫu |

**Vì sao `web:prod` có 5 host, không phải 7?** Hai host `web01` và `web02` xuất hiện ở cả hai tập. Phép hợp là tập hợp các host **không lặp**, nên mỗi host được chọn một lần.

Tài liệu chính thức khuyến nghị dùng dấu **phẩy** khi pattern có range hoặc địa chỉ IPv6 vì dấu `:` còn xuất hiện trong cú pháp đó. Với các tên nhóm thông thường, `:` và `,` đều thể hiện hợp.

## 6. Phép giao: `:&`

Phép giao yêu cầu host phải nằm trong **tất cả nhóm/tập được chỉ ra**. Trong cú pháp Ansible, toán tử giao là token bắt đầu bằng `&`, thường có dấu `:` trước:

```bash
# Chỉ các máy web thuộc môi trường prod
ansible -i inventory.ini 'web:&prod' --list-hosts

# Các máy db thuộc staging
ansible -i inventory.ini 'db:&staging' --list-hosts

# Các máy prod ở vùng east
ansible -i inventory.ini 'prod:&zone_east' --list-hosts
```

Diễn giải bằng phép tập hợp:

```text
web:&prod
= {web01, web02, web03} ∩ {web01, web02, db01, cache01}
= {web01, web02}

db:&staging
= {db01, db02} ∩ {web03, db02}
= {db02}

prod:&zone_east
= {web01, web02, db01, cache01} ∩ {web01, web03, db01}
= {web01, db01}
```

Có thể giao liên tiếp với nhiều nhóm:

```bash
ansible -i inventory.ini 'web:&prod:&zone_east' --list-hosts
```

Kết quả chỉ có `web01`: host này thuộc đồng thời `web`, `prod` và `zone_east`.

**Lưu ý cú pháp:** viết `web:&prod` (giao giữa hai token) thay vì tự ghép `web&prod`. Nếu dấu `&` nằm ngoài dấu nháy trong shell, một số shell sẽ hiểu nó là toán tử chạy nền hoặc điều khiển lệnh. Đặt **toàn bộ pattern trong dấu nháy đơn** giúp truyền đúng chuỗi cho Ansible.

## 7. Loại trừ: `:!`

Loại trừ hữu ích khi một đợt thay đổi cần tránh các node đang bảo trì hoặc một môi trường nhất định. Dạng phổ biến:

```bash
# Mọi máy production, trừ máy đang maintenance
ansible -i inventory.ini 'prod:!maintenance' --list-hosts

# Mọi máy, trừ staging
ansible -i inventory.ini 'all:!staging' --list-hosts

# Web servers không thuộc staging
ansible -i inventory.ini 'web:!staging' --list-hosts
```

Kết quả:

| Pattern | Tập đích |
| --- | --- |
| `prod:!maintenance` | `web01`, `db01`, `cache01` |
| `all:!staging` | `web01`, `web02`, `db01`, `cache01` |
| `web:!staging` | `web01`, `web02` |
| `staging:!maintenance` | `web03` |
| `web:!prod` | `web03` |

Cách tính một ví dụ:

```text
prod:!maintenance
= {web01, web02, db01, cache01} \ {web02, db02}
= {web01, db01, cache01}
```

**Phải có tập gốc để trừ.** `!maintenance` đứng một mình không phải cách chuẩn để nói “mọi host trừ maintenance”; hãy viết rõ `all:!maintenance`. Điều này cũng giúp người duyệt dễ thấy giới hạn của lần chạy.

Khi viết trong Bash, một dấu `!` không được quote có thể bị shell diễn giải thành lịch sử lệnh. Dùng `'prod:!maintenance'` để bảo toàn pattern; trong giá trị YAML của playbook, đặt pattern trong dấu nháy.

> Loại trừ bằng pattern chỉ áp dụng cho **tập đích** tại lần chạy đó. Đây không phải chính sách kiểm soát quyền truy cập. Nếu môi trường production yêu cầu chống thao tác nhầm, vẫn cần RBAC, phân quyền inventory và quy trình phê duyệt/giới hạn job phù hợp.

## 8. Kết hợp ba phép toán: hợp, giao, loại trừ

Tình huống: bạn muốn chạy kiểm tra cấu hình trên **web và database của production**, **trừ các host đang maintenance**.

Biểu thức tập hợp:

```text
(web ∪ db) ∩ prod \ maintenance
```

Pattern Ansible:

```bash
ansible -i inventory.ini 'web:db:&prod:!maintenance' --list-hosts
```

Tính từng bước theo inventory mẫu:

1. **Hợp** `web:db` → `{web01, web02, web03, db01, db02}`.
2. **Giao** `&prod` → `{web01, web02, db01}`.
3. **Loại trừ** `!maintenance` → `{web01, db01}`.

| Bước | Phép tính | Tập còn lại |
| --- | --- | --- |
| 1 | `web ∪ db` | `web01`, `web02`, `web03`, `db01`, `db02` |
| 2 | Kết quả bước 1 `∩ prod` | `web01`, `web02`, `db01` |
| 3 | Kết quả bước 2 `\ maintenance` | **`web01`, `db01`** |

Vậy kết quả `--list-hosts` phải liệt kê **2 host**: `web01` và `db01`.

### Thứ tự xử lý trong Ansible

Đừng suy luận từ vị trí trái/phải như các phép toán số học thông thường. Ansible xử lý các thành phần pattern theo thứ tự ưu tiên:

1. **Hợp** — các phần ngăn bởi `:` hoặc `,`.
2. **Giao** — các token bắt đầu bằng `&`.
3. **Loại trừ** — các token bắt đầu bằng `!`.

Vì vậy, trong trường hợp này các cách viết sau chọn **cùng một tập**:

```text
web:db:&prod:!maintenance
web:!maintenance:db:&prod
&prod:web:db:!maintenance
```

Đây là hành vi **đặc trưng của trình phân tích host pattern của Ansible**. Các toán tử không được xử lý tuần tự từ trái sang phải theo ý nghĩa “gặp đâu tính đó”.

Nếu không muốn người khác phải nhớ độ ưu tiên, hãy dùng cách viết rõ ràng, nhất quán: **các nhóm hợp trước, điều kiện giao sau, loại trừ cuối**.

### Những kết quả dễ bị đoán sai

| Pattern | Suy luận đúng | Host được chọn |
| --- | --- | --- |
| `web:db:&prod` | `(web ∪ db) ∩ prod` | `web01`, `web02`, `db01` |
| `web:db:&prod:!maintenance` | `((web ∪ db) ∩ prod) \ maintenance` | `web01`, `db01` |
| `web:db:!maintenance` | `(web ∪ db) \ maintenance` | `web01`, `web03`, `db01` |
| `prod:&zone_west:!maintenance` | `(prod ∩ zone_west) \ maintenance` | `cache01` |
| `web:&staging:!maintenance` | `(web ∩ staging) \ maintenance` | `web03` |
| `all:&maintenance` | `all ∩ maintenance` | `web02`, `db02` |

Một lưu ý quan trọng: `web:db:&prod` nghĩa là **(web ∪ db) ∩ prod**; nó **không** mang nghĩa `web ∪ (db ∩ prod)`. Mọi phép giao áp dụng lên tập được tạo từ các phần hợp.

## 9. Kiểm chứng host trước khi đụng tới máy thật

Để kiểm tra pattern, ưu tiên **`--list-hosts`**. Tùy chọn này chỉ in các host phù hợp, **không thực thi module**, không SSH và không sửa máy đích. Vì vậy có thể dùng inventory tài liệu giả lập ở trên để học và tự đối chiếu.

```bash
ansible -i inventory.ini 'web:db:&prod:!maintenance' --list-hosts
```

Đầu ra minh họa (thứ tự các host có thể thay đổi tùy inventory/plugin):

```text
  hosts (2):
    web01
    db01
```

Có thể kiểm tra hàng loạt pattern bằng cách gọi riêng từng lệnh:

```bash
ansible -i inventory.ini 'web:db' --list-hosts
ansible -i inventory.ini 'web:&prod' --list-hosts
ansible -i inventory.ini 'prod:!maintenance' --list-hosts
ansible -i inventory.ini 'web:db:&prod:!maintenance' --list-hosts
```

**Ba điều cần kiểm tra trước khi chạy:**

- **Số host** có đúng dự kiến không? Dùng thêm `ansible-inventory --graph` nếu danh sách không khớp.
- Có host **production / maintenance / staging** bị lọt vào không? Kiểm tra cả nhóm mới xuất hiện do dynamic inventory.
- Giá trị `ansible_host` và biến kết nối của từng alias có đúng máy thực hay không? Pattern chọn **alias**, nhưng Ansible có thể kết nối tới IP khác qua `ansible_host`.

Khi số lượng host là 0, cần điều tra tên nhóm, đường dẫn `-i`, inventory plugin hoặc token trong pattern trước khi tiếp tục. **Không** tự suy rằng số 0 là một lượt chạy an toàn theo thiết kế nếu đáng lẽ có host được chọn.

### Kiểm chứng trong playbook

Một playbook tối giản dùng `hosts:` và module chỉ hiển thị thông tin:

```yaml
---
- name: Xem tập host production đã chọn
  hosts: "web:db:&prod:!maintenance"
  gather_facts: false

  tasks:
    - name: In alias của host đang được chọn
      ansible.builtin.debug:
        msg: "Inventory host: {{ inventory_hostname }}"
```

Lưu file này thành `show-targets.yml`, rồi chạy **chỉ để liệt kê host**:

```bash
ansible-playbook -i inventory.ini show-targets.yml --list-hosts
```

Kỳ vọng play `Xem tập host production đã chọn` có `hosts (2)` gồm `web01` và `db01`. Khi dùng `--list-hosts`, Ansible không thực hiện task `debug`.

Lưu ý `inventory_hostname` là alias mà inventory nhận diện (`web01`, `db01`); `ansible_host` nếu có thường xác định địa chỉ dùng để kết nối. Đây là hai biến/khái niệm khác nhau.

## 10. Thu hẹp phạm vi bằng `--limit`

Khi playbook cố định `hosts: "web:db"` nhưng lần chạy này chỉ dành cho production và tránh bảo trì, bạn có thể dùng `--limit`:

```bash
ansible-playbook -i inventory.ini show-targets.yml \
  --limit 'prod:!maintenance' \
  --list-hosts
```

Với playbook `show-targets.yml` ở mục trước, bản thân `hosts:` đã chọn `{web01, db01}`, nên áp dụng `--limit 'prod:!maintenance'` vẫn cho **`web01`, `db01`**.

Để nhìn rõ phép giới hạn trong thực tế, hãy hình dung một playbook khác có `hosts: "web:db"`:

```yaml
---
- name: Kiểm tra nhóm web và database
  hosts: "web:db"
  gather_facts: false

  tasks:
    - name: Hiển thị alias để rà soát
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
```

Lưu thành `inspect-fleet.yml` và thử:

```bash
# Ban đầu: 5 host thuộc web hoặc db
ansible-playbook -i inventory.ini inspect-fleet.yml --list-hosts

# Giới hạn lại: chỉ web/db trong prod, trừ maintenance
ansible-playbook -i inventory.ini inspect-fleet.yml \
  --limit 'prod:!maintenance' --list-hosts
```

Giải thích:

```text
hosts: "web:db"
  => {web01, web02, web03, db01, db02}

--limit 'prod:!maintenance'
  => {web01, db01, cache01}

Tập chạy thực tế = giao của hai tập
  => {web01, db01}
```

**`--limit` chỉ thu hẹp tập host do `hosts:` quy định.** Nếu playbook có `hosts: web`, chạy `--limit db` không làm các máy database “được bổ sung” vào play; kết quả thường là không có host phù hợp.

Quy tắc thực hành: khi triển khai một thay đổi thật, ghi rõ **inventory source**, **playbook `hosts:`**, **`--limit`** và **danh sách host sau khi tính** trong thông tin thay đổi hoặc log job. Chỉ sau khi người vận hành xác nhận tập đích mới tiếp tục kiểm tra tác vụ bằng `--check`/`--diff` ở nơi các module hỗ trợ.

## 11. Pattern nâng cao và giới hạn cần nhớ

### 11.1. Wildcard và regex

Ansible cho phép wildcard và pattern theo biểu thức chính quy:

```bash
# Khớp các alias bắt đầu bằng web
ansible -i inventory.ini 'web*' --list-hosts

# Regex bắt đầu bằng dấu ~, chỉ khớp web theo sau là chữ số
ansible -i inventory.ini '~^web[0-9]+$' --list-hosts
```

Cả hai đều chọn `web01`, `web02`, `web03` trong inventory ví dụ. Wildcard còn có thể dùng với tên FQDN/IP **được khai báo làm tên host trong inventory**, nhưng không phải cơ chế quét DNS/IP.

### 11.2. Vị trí trong nhóm

Có thể dùng chỉ số hoặc dải trong một nhóm:

```bash
ansible -i inventory.ini 'web[0]' --list-hosts
ansible -i inventory.ini 'web[0:1]' --list-hosts
```

Chỉ số bắt đầu từ **0** và dải `[i:j]` của Ansible **bao gồm chỉ số kết thúc**. Với inventory tĩnh ví dụ, `web[0]` là `web01` và `web[0:1]` là `web01`, `web02`. Tuy nhiên thứ tự host có thể biến động theo nguồn inventory, nhất là dynamic inventory; không nên dùng vị trí làm cơ chế chọn server production dài hạn.

### 11.3. Các điểm giới hạn

| Tình huống | Điều xảy ra | Cách xử lý |
| --- | --- | --- |
| Pattern dùng `192.0.2.11` nhưng inventory khai báo alias `web01` với `ansible_host=192.0.2.11` | Không tự chọn `web01` chỉ bằng IP kết nối | Dùng alias `web01` hoặc nhóm `web` |
| Tên nhóm gõ sai | Cảnh báo unmatched pattern hoặc kết quả thiếu host | Xem `ansible-inventory --graph` và đối chiếu danh sách |
| Nhóm mới được thêm vào inventory động | Tập host được chọn có thể thay đổi giữa các lần chạy | Xem `--list-hosts` trên snapshot inventory hiện tại của job |
| Dùng `!maintenance` không có tập gốc | Không diễn đạt đầy đủ đích được chọn | Viết `all:!maintenance` hoặc `prod:!maintenance` |
| Giao hai nhóm không có phần chung | Kết quả rỗng | Xác minh mục đích và thành viên nhóm trước khi chạy |
| Tưởng `hosts: "web:db"` chạy host trùng hai lần | Host xuất hiện trong nhiều nhóm nhưng là một alias | Kiểm tra số lượng host thực tế bằng `--list-hosts` |
| Dùng tên nhóm giống tên host | Mơ hồ và khó rà soát | Đặt quy ước tên nhất quán, tránh trùng alias/group |
| Viết pattern có `!` hoặc `&` không quote | Shell có thể phân tích lại toán tử | Quote toàn bộ pattern, ví dụ `'web:&prod:!maintenance'` |

**Phân biệt thêm:** các nhóm `[prod]`, `[staging]` chỉ là dữ liệu phân loại. Việc gán host vào nhóm nào là trách nhiệm của nguồn inventory và quy trình quản trị. Một pattern đúng cú pháp **không thể bù cho inventory sai**.

## 12. Tình huống vận hành: triển khai theo vùng và loại bỏ bảo trì

Giả sử đội DevOps phải kiểm tra phiên bản cấu hình của tất cả **web và database production thuộc vùng east**, trong khi tránh máy đang bảo trì. Tập đích mong muốn:

```text
(web ∪ db) ∩ prod ∩ zone_east \ maintenance
```

Pattern:

```bash
ansible -i inventory.ini 'web:db:&prod:&zone_east:!maintenance' --list-hosts
```

Với inventory ví dụ, kết quả: **`web01`, `db01`**. Nếu một máy mới được thêm vào `prod`, `zone_east` và `web`, nó có thể tự động được chọn ở lượt chạy tiếp theo. Vì vậy, ở môi trường nhiều máy hoặc inventory động, **in và kiểm tra tập host ngay trước job** là bước quan trọng trong vận hành nhất quán.

Một quy trình triển khai có kiểm soát:

1. **Lựa chọn phạm vi:** dùng nhóm ứng dụng, môi trường và vùng từ inventory.
2. **Loại trừ máy đang bảo trì:** thêm `:!maintenance` hoặc một nhóm ngoại lệ khác đã được cập nhật.
3. **Kiểm tra:** chạy `--list-hosts`; đối chiếu số lượng và alias với danh sách dự kiến.
4. **Kiểm tra kết nối:** khi dùng địa chỉ thật và đã được cấp quyền, chạy `ansible -i inventory.ini '<pattern>' -m ansible.builtin.ping` đối với Linux có Python, hoặc module phù hợp loại máy đích.
5. **Chạy thử thay đổi:** dùng `ansible-playbook ... --check --diff` cho những task hỗ trợ, rà soát kết quả và quyền `become`.
6. **Triển khai có kiểm soát:** áp dụng giới hạn host, độ song song, chiến lược `serial`/rolling update hoặc quy trình phê duyệt phù hợp. Lưu lại tập host thực thi để audit.

**Phân biệt:** `--list-hosts` chỉ xác định **đích chạy**; `--check` ước lượng **các thay đổi dự kiến** với các module có hỗ trợ. Cả hai đều cần thiết nhưng không thay thế nhau.

## 13. Bài tập tự luyện có đáp án

Dùng đúng inventory `inventory.ini` trong mục 3. Trước khi đọc đáp án, hãy tự viết pattern và kiểm tra bằng `--list-hosts`.

### Bài 1. Mọi máy web hoặc cache

Yêu cầu: chọn ba web host và một cache host, không chọn database.

**Đáp án:** `web:cache` hoặc `web,cache`. Kết quả: `web01`, `web02`, `web03`, `cache01`.

### Bài 2. Chỉ web trong production

Yêu cầu: chọn các web host thuộc môi trường production.

**Đáp án:** `web:&prod`. Kết quả: `web01`, `web02`.

### Bài 3. Mọi host production trừ maintenance

Yêu cầu: chọn tất cả host production, nhưng bỏ các host đang bảo trì.

**Đáp án:** `prod:!maintenance`. Kết quả: `web01`, `db01`, `cache01`.

### Bài 4. Web hoặc database production, nhưng không maintenance

Yêu cầu: chọn hai loại server, chỉ môi trường production, trừ maintenance.

**Đáp án:** `web:db:&prod:!maintenance`. Kết quả: `web01`, `db01`.

### Bài 5. Các host vùng west không maintenance

Yêu cầu: chọn host thuộc `zone_west`, không đang bảo trì.

**Đáp án:** `zone_west:!maintenance`. Kết quả: `cache01`.

### Bài 6. So sánh hai pattern

Hai pattern `web:db:&prod` và `web:&prod:db` có chọn cùng tập không?

**Đáp án:** **Có**. Cả hai đều lấy tập hợp của `web` và `db`, rồi giao với `prod`. Kết quả `web01`, `web02`, `db01`. Vị trí token trong chuỗi không thay đổi thứ tự xử lý hợp → giao → loại trừ.

### Bài 7. Chẩn đoán một lượt chạy rỗng

Playbook có `hosts: "web"`, người vận hành thêm `--limit db` vì muốn chạy database. Vì sao không có host nào?

**Đáp án:** `--limit` là giới hạn bổ sung, nên tập đích là `web ∩ db`. Trong inventory ví dụ hai nhóm không có host chung. Muốn playbook có thể nhắm đến hai loại server, phải sửa `hosts: "web:db"` hoặc tổ chức play phù hợp, sau đó dùng `--list-hosts` để xác minh.

### Câu hỏi kiểm tra nhanh

- [ ] Tôi phân biệt được các host **có tên trong inventory** với địa chỉ kết nối `ansible_host`.
- [ ] Tôi biết cách tạo hợp bằng `:`/`,`, giao bằng `:&` và loại trừ bằng `:!`.
- [ ] Tôi hiểu thứ tự Ansible xử lý là **hợp → giao → loại trừ**.
- [ ] Tôi kiểm tra pattern bằng `--list-hosts` trước khi tác động lên máy thật.
- [ ] Tôi hiểu `--limit` thu hẹp thêm tập host được khai báo trong `hosts:`.
- [ ] Tôi biết vì sao inventory động có thể khiến tập host thay đổi theo từng lần chạy.

## 14. Nguồn tham khảo

- [Ansible Core 2.22 — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible-core/2.22/inventory_guide/intro_patterns.html). Cú pháp host pattern, các phép hợp/giao/loại trừ, thứ tự xử lý, wildcard, regex, slice và `--limit`.
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html). Host, group, alias, `ansible_host`, inventory tĩnh/động và thành viên nhiều nhóm.
- [Ansible — ansible CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html). Tùy chọn `--list-hosts`, `-i` và `--limit` cho lệnh ad hoc.
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html). `--list-hosts` và giới hạn chạy playbook.

**Nguyên tắc áp dụng:** hãy mô tả tập đích bằng các nhóm inventory rõ ràng, kết hợp phép hợp/giao/loại trừ theo chủ đích, và kiểm tra kết quả bằng `--list-hosts` trước mỗi đợt thay đổi hạ tầng.
