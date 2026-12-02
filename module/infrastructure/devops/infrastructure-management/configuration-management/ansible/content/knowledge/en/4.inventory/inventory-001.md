# Vai trò của inventory trong xác định phạm vi quản lý bằng Ansible

Một hệ thống có thể gồm hàng chục máy web, database, cache và máy thử nghiệm. Khi dùng Ansible để cập nhật cấu hình, câu hỏi đầu tiên cần trả lời là: **tác vụ sẽ nhắm tới những máy nào?** Inventory là cơ sở để trả lời câu hỏi đó một cách tường minh và kiểm chứng được.

Trong Ansible, **inventory** mô tả tập máy hoặc thiết bị được quản lý (*managed nodes*), tên nhận diện của chúng, cách tổ chức thành nhóm và các biến liên quan đến từng máy hoặc nhóm. Ansible kết hợp inventory với mẫu chọn máy (*host pattern*) trong playbook hoặc lệnh ad hoc, cùng các bộ lọc bổ sung như `--limit`, để xác định danh sách host sẽ được xử lý.

Hiểu inventory là bước nền để sử dụng kết nối SSH, playbook, roles và collections đúng phạm vi. Nó đặc biệt quan trọng khi vận hành nhiều máy nhất quán, vì một playbook viết đúng chức năng vẫn có thể gây sự cố nếu chọn nhầm môi trường hoặc nhóm máy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích inventory lưu những thông tin gì và vai trò của nó khi chọn host mục tiêu.
- Phân biệt **tên host trong inventory**, **địa chỉ kết nối** và **nhóm host**.
- Tạo một inventory tĩnh bằng INI hoặc YAML, phân nhóm theo chức năng và môi trường.
- Hiểu cách `hosts:`, host pattern và `--limit` phối hợp thu hẹp phạm vi thực thi.
- Kiểm tra danh sách host trước khi chạy bằng `ansible-inventory`, `ansible --list-hosts` và `ansible-playbook --list-hosts`.
- Nhận biết giới hạn của inventory: xác định phạm vi lựa chọn, nhưng không thay thế kiểm soát quyền truy cập hay bảo đảm mọi tác vụ chỉ ảnh hưởng các máy đó.

## 1. Inventory nằm ở đâu trong luồng chạy Ansible?

Để chạy một playbook, Ansible cần biết tập host nào đang tồn tại trong nguồn inventory, cách chọn các host đó và cách kết nối tới chúng.

```text
                  Nguồn inventory
        (INI / YAML / plugin động / nhiều nguồn)
                          |
                          v
             Host + nhóm + biến inventory
                          |
       hosts: web         |         --limit production
                 \        |        /
                  \       v       /
                   Tập host được chọn
                          |
                          v
           Ansible kết nối và chạy tác vụ
                 trên các host mục tiêu
```

Hãy phân biệt ba việc:

1. **Khai báo host**: inventory cho Ansible biết các máy có thể được chọn.
2. **Chọn phạm vi**: `hosts:`, host pattern và `--limit` quyết định máy nào được xử lý trong lần chạy cụ thể.
3. **Thực thi**: plugin kết nối, tài khoản SSH/WinRM, `become` và module quyết định cách Ansible tương tác với máy đã chọn.

Vì thế, có tên trong inventory **không có nghĩa một host sẽ luôn được kết nối hoặc thay đổi**. Host cần được mẫu chọn máy khớp và thuộc phạm vi cho phép của lần chạy. Ngược lại, một host được chọn vẫn có thể thất bại khi kết nối hoặc thiếu quyền thực thi.

## 2. Các thành phần cơ bản trong inventory

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Host | Tên định danh logic duy nhất của một máy trong inventory. | `web-prod-01` |
| `ansible_host` | Địa chỉ hoặc tên DNS thực tế dùng khi kết nối, nếu khác tên inventory. | `192.0.2.11` |
| Group | Tập hợp host theo vai trò, môi trường hoặc đặc điểm quản lý. | `web`, `db`, `production` |
| Group membership | Một host có thể thuộc nhiều nhóm cùng lúc. | `web-prod-01` thuộc `web` và `production` |
| Host/group vars | Biến gắn với máy hoặc nhóm, phục vụ kết nối và cấu hình. | `ansible_user=automation` |
| Inventory source | Nguồn khai báo host và group. | File INI, YAML hoặc plugin truy vấn cloud |

### 2.1. Inventory tĩnh bằng INI

Giả sử đội vận hành có hai máy web (một production, một staging) và một máy database production. Tạo file `inventory/hosts.ini`:

```ini
[web]
web-prod-01 ansible_host=192.0.2.11
web-stage-01 ansible_host=192.0.2.12

[db]
db-prod-01 ansible_host=192.0.2.21

[production]
web-prod-01
db-prod-01

[staging]
web-stage-01

[all:vars]
ansible_user=automation
```

Các địa chỉ thuộc dải `192.0.2.0/24` chỉ dành cho ví dụ tài liệu, không đại diện cho máy đang hoạt động. Thay chúng bằng IP hoặc DNS thật trong phòng lab.

**Cách đọc inventory này:**

- `web-prod-01`, `web-stage-01`, `db-prod-01` là **ba host khác nhau**.
- `web-prod-01` có mặt trong cả nhóm `web` và `production`. Đây vẫn là **một host**, không phải hai máy.
- Nhóm `web` mô tả vai trò; nhóm `production` và `staging` mô tả môi trường. Hai chiều phân loại này có thể giao nhau.
- `ansible_host=192.0.2.11` chỉ định địa chỉ kết nối của host `web-prod-01`. Trong playbook, `inventory_hostname` vẫn là `web-prod-01`.
- `ansible_user=automation` là ví dụ biến chọn tài khoản kết nối; nó không có nghĩa tài khoản đó tự động có quyền quản trị.

Ansible tự có nhóm đặc biệt `all` cho toàn bộ host trong inventory và nhóm `ungrouped` cho các host không nằm trong nhóm thông thường nào. Do đó không cần liệt kê lặp lại mọi máy dưới `[all]`. Cú pháp `[all:vars]` đặt biến cho nhóm `all`; ví dụ trên áp dụng `ansible_user` cho tất cả host được chọn.

### 2.2. Cùng dữ liệu dưới dạng YAML

Nếu nhóm phát triển muốn dùng YAML, có thể biểu diễn cùng ba host và bốn nhóm:

```yaml
# inventory/hosts.yml
all:
  vars:
    ansible_user: automation
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 192.0.2.11
        web-stage-01:
          ansible_host: 192.0.2.12
    db:
      hosts:
        db-prod-01:
          ansible_host: 192.0.2.21
    production:
      hosts:
        web-prod-01: {}
        db-prod-01: {}
    staging:
      hosts:
        web-stage-01: {}
```

Đây là **phương án thay thế** cho file INI, không cần nạp đồng thời cả hai phiên bản nếu chúng cùng mô tả một môi trường. Trong YAML inventory, `hosts`, `vars` và `children` là những khóa có ý nghĩa cấu trúc. Việc một host xuất hiện trong hai group khai báo quan hệ thành viên, không tạo thêm bản sao của host.

### 2.3. Tên inventory và địa chỉ máy không nhất thiết giống nhau

```ini
[web]
frontend-a ansible_host=web01.example.internal
```

Ở đây:

- `frontend-a`: tên inventory để dùng trong playbook, output và biểu thức `inventory_hostname`.
- `web01.example.internal`: địa chỉ DNS Ansible sẽ dùng để kết nối khi sử dụng biến `ansible_host`.

Nhiều bí danh trỏ đến cùng một IP vẫn có thể được Ansible coi là **nhiều host inventory khác nhau**. Vì vậy, tránh tạo nhiều tên inventory cho cùng máy vật lý nếu không có lý do rõ ràng; nếu không, một máy có thể bị thực thi tác vụ nhiều lần trong cùng play.

## 3. Inventory quyết định tập host có thể chọn; playbook chọn tập sẽ chạy

Inventory đưa ra **tập ứng viên**. Playbook thường dùng từ khóa `hosts:` để chỉ định tập mục tiêu của từng play:

```yaml
# playbooks/show-scope.yml
- name: Xem pham vi may web
  hosts: web
  gather_facts: false
  tasks:
    - name: In ten host inventory
      ansible.builtin.debug:
        msg: "Host duoc chon: {{ inventory_hostname }}"
```

Với inventory ví dụ, `hosts: web` chọn:

```text
web-prod-01
web-stage-01
```

**Chú ý:** `hosts: web` không có nghĩa chỉ triển khai production. Nhóm `web` chứa cả production và staging. Khi quản lý nhiều môi trường, cần phối hợp thêm tiêu chí chọn máy hoặc dùng group phân cấp đủ rõ ràng để không đưa máy staging vào bản triển khai production.

Mỗi play có thể có `hosts:` riêng; một playbook chứa nhiều play có thể chọn các tập host khác nhau. Ví dụ play đầu dành cho `web`, play sau dành cho `db`.

### 3.1. Host pattern: chọn nhóm, giao và loại trừ

Ansible dùng *host pattern* để biểu diễn các host phù hợp. Một số cách viết phổ biến:

| Pattern | Cách hiểu với inventory ví dụ | Các host khớp |
| --- | --- | --- |
| `all` | Mọi host trong inventory | `web-prod-01`, `web-stage-01`, `db-prod-01` |
| `web` | Toàn bộ thành viên nhóm `web` | `web-prod-01`, `web-stage-01` |
| `production` | Mọi máy production, bất kể vai trò | `web-prod-01`, `db-prod-01` |
| `web-prod-01` | Một host theo tên inventory | `web-prod-01` |
| `web:db` | Hợp các nhóm `web` **hoặc** `db` | Cả ba host |
| `web:&production` | Giao các nhóm `web` **và** `production` | `web-prod-01` |
| `web:!staging` | Nhóm `web` loại trừ `staging` | `web-prod-01` |

Trong các pattern theo cú pháp này, dấu `:` kết hợp nhiều nhóm theo phép hợp, `:&` lấy phần giao và `:!` loại trừ. Có thể sử dụng ký tự `,` thay `:` làm dấu phân tách trong một số mẫu. Khi chạy trong shell, nên **đặt toàn bộ biểu thức có ký tự đặc biệt trong nháy đơn**:

```bash
ansible -i inventory/hosts.ini 'web:&production' --list-hosts
ansible -i inventory/hosts.ini 'web:!staging' --list-hosts
```

Nhờ host pattern, cùng một inventory có thể phục vụ các quy trình chạy theo vai trò, môi trường hoặc tổ hợp hai chiều mà không cần sao chép thông tin host cho từng lần triển khai.

### 3.2. `--limit` thu hẹp phạm vi của lệnh hoặc playbook

Giả sử playbook đã khai báo `hosts: web`. Khi chạy:

```bash
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit production
```

Ansible chỉ chọn những host vừa thuộc nhóm `web` do playbook yêu cầu, vừa nằm trong `production` do `--limit` yêu cầu. Với dữ liệu ví dụ, chỉ có `web-prod-01`.

Có thể biểu diễn bằng phép giao:

```text
Tập host inventory        = {web-prod-01, web-stage-01, db-prod-01}
Tập khớp với hosts: web    = {web-prod-01, web-stage-01}
Tập khớp --limit production= {web-prod-01, db-prod-01}
Tập chạy thực tế           = {web-prod-01}
```

`--limit` có tác dụng **thu hẹp**, không bổ sung host ngoài tập do `hosts:` của từng play đã chọn. Nếu một play chỉ có `hosts: web`, chạy với `--limit db` sẽ không làm play đó chuyển sang quản lý database; kết quả là không có host phù hợp cho play ấy.

Với playbook nhiều play, bộ lọc `--limit` áp dụng cho từng play. Tập thực thi của mỗi play vẫn phụ thuộc vào `hosts:` riêng của play đó.

## 4. Kiểm tra phạm vi trước khi chạy tác vụ

Trong quản lý hạ tầng thực tế, nên kiểm tra inventory và host pattern **trước khi chạy lệnh có khả năng thay đổi cấu hình**. Ansible cung cấp các lệnh chỉ đọc để xem kết quả lựa chọn.

### 4.1. Kiểm tra inventory được nạp

```bash
# Xem cây nhóm và host.
ansible-inventory -i inventory/hosts.ini --graph

# Xem dữ liệu inventory sau khi phân tích, ở dạng JSON.
ansible-inventory -i inventory/hosts.ini --list

# Xem các biến inventory đã hợp nhất cho một host.
ansible-inventory -i inventory/hosts.ini --host web-prod-01
```

`--graph` giúp phát hiện host thiếu nhóm hoặc bị xếp nhầm môi trường. `--list` và `--host` giúp kiểm tra tên host, địa chỉ `ansible_host` và các biến đã hợp nhất. Đầu ra các lệnh này có thể chứa biến nhạy cảm từ inventory; cần kiểm tra và che thông tin trước khi đăng log hoặc chia sẻ.

### 4.2. Xem host khớp mà không thực thi module

```bash
# Toàn bộ host Ansible có thể thấy từ nguồn inventory đã chỉ định.
ansible -i inventory/hosts.ini all --list-hosts

# Chỉ máy web thuộc production.
ansible -i inventory/hosts.ini 'web:&production' --list-hosts

# Chỉ máy web và loại trừ staging.
ansible -i inventory/hosts.ini 'web:!staging' --list-hosts
```

`--list-hosts` chỉ liệt kê những host được chọn; lệnh không cần kết nối SSH để chạy module trên máy đích. Đây là phép kiểm tra **phạm vi logic**, không chứng minh máy đang hoạt động hay thông tin đăng nhập là đúng.

Với playbook, lệnh sau hiển thị host được chọn cho từng play mà chưa chạy tác vụ:

```bash
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit production --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit staging --list-hosts
```

Kết quả mong đợi với `hosts: web`:

| Cách gọi playbook | Tập host được liệt kê |
| --- | --- |
| Không có `--limit` | `web-prod-01`, `web-stage-01` |
| `--limit production` | `web-prod-01` |
| `--limit staging` | `web-stage-01` |
| `--limit db` | Không có host khớp với play này |

Nếu lệnh trả về **không có host**, kiểm tra lại tên nhóm, nguồn inventory, các biểu thức `hosts:` và `--limit` trước khi chẩn đoán mạng hoặc SSH.

**Giới hạn của phép xem trước:** `--list-hosts` phản ánh host được chọn cho các play theo thông tin hiện có khi phân tích. Những thao tác như `delegate_to` có thể chạy tác vụ ở máy được ủy quyền khác; các bước thay đổi inventory trong khi chạy (ví dụ `add_host`) hoặc việc playbook tương tác với API bên ngoài cũng có thể tạo tác động khác với danh sách đã xem. Vì vậy, với thay đổi quan trọng, vẫn cần xem nội dung playbook, quyền kết nối và phương án kiểm thử phù hợp.

## 5. Inventory tĩnh, inventory động và nhiều nguồn

### Inventory tĩnh

Inventory tĩnh là file được quản lý bằng tay hoặc bằng quy trình cấu hình, thường ở định dạng INI/YAML. Nó phù hợp khi danh sách máy khá ổn định và cần review thay đổi qua Git.

Các ví dụ ở trên dùng:

```bash
ansible -i inventory/hosts.ini all --list-hosts
```

Nếu không truyền `-i`, Ansible dựa vào cấu hình inventory mặc định (ví dụ giá trị `inventory` trong `ansible.cfg`, biến môi trường tương ứng hoặc vị trí mặc định của hệ thống). Khi chạy trong CI/CD, chỉ định nguồn inventory rõ ràng thường giúp việc kiểm tra phạm vi dễ tái lập hơn.

### Inventory động

Với hạ tầng cloud hoặc máy ảo thay đổi liên tục, các **inventory plugin** có thể truy vấn nền tảng hạ tầng để lấy host, địa chỉ và group dựa trên metadata hoặc tags. Danh sách máy lúc chạy có thể khác với hôm trước khi hệ thống tự mở rộng hoặc thu hẹp.

Luồng chung:

```text
Cloud / nền tảng ảo hóa / nguồn dữ liệu
                    |
                    v
            Inventory plugin
                    |
                    v
         Host và group được tạo động
                    |
                    v
       hosts: ... + --limit ... + tasks
```

**Điểm cần lưu ý:** Inventory động vẫn tuân theo mô hình host, group và pattern. Người vận hành cần xác minh điều kiện lọc/nhãn (ví dụ `environment=production`) và kiểm tra danh sách máy được truy vấn ở đúng thời điểm chạy. Đừng giả định nhãn của mọi máy luôn đầy đủ, đúng chính tả và không thay đổi.

### Kết hợp nhiều nguồn

Ansible cho phép truyền nhiều nguồn inventory bằng nhiều tùy chọn `-i`:

```bash
ansible-inventory -i inventory/site-a.ini -i inventory/site-b.ini --graph
```

Cách này có thể hữu ích khi chia theo vùng hoặc đội phụ trách. Tuy nhiên, **host có cùng tên inventory sẽ được hợp nhất** theo quy tắc nạp và ưu tiên biến; một tên giống nhau ở hai nguồn không nhất thiết tạo thành hai host riêng. Nếu hai nguồn dùng bí danh khác nhau cho cùng máy vật lý, Ansible lại có thể xem là hai host khác nhau. Cần quy ước đặt tên nhất quán và kiểm tra dữ liệu sau khi hợp nhất.

## 6. Thiết kế nhóm để kiểm soát phạm vi rõ ràng

Một inventory tốt phải giúp người đọc dự đoán chính xác các host sẽ được chọn. Có thể tổ chức nhóm theo nhiều chiều:

| Chiều phân loại | Nhóm ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| Chức năng | `web`, `db`, `cache` | Máy đang đảm nhiệm vai trò gì? |
| Môi trường | `production`, `staging`, `development` | Máy thuộc môi trường nào? |
| Vị trí | `region_hcm`, `region_hn` | Máy đặt tại đâu? |
| Quy trình quản lý | `canary`, `batch_a` | Máy thuộc đợt triển khai nào? |

Khi cần triển khai web lên production, có thể chọn giao giữa `web` và `production`; khi cần xem toàn bộ production, chọn nhóm `production` bất kể chức năng. Không nhất thiết tạo một nhóm riêng cho **mọi tổ hợp** nếu các pattern đã diễn đạt rõ phạm vi.

### Phân biệt biến inventory với phạm vi chọn host

Inventory còn là nơi chứa biến. Chẳng hạn:

```yaml
# group_vars/production.yml (ví dụ cấu trúc, không cần tạo khi làm bài đọc)
app_log_level: warn
app_replicas: 3
```

Các biến này mô tả cấu hình áp dụng cho host thuộc `production`, nhưng **không tự động giới hạn `hosts: web` thành production**. Một playbook với `hosts: web` vẫn chọn cả web staging nếu inventory chứa chúng.

Cũng cần phân biệt **nhóm host** với **phân quyền thao tác**. Việc nhóm một máy vào `production` không tự tạo quyền SSH, sudo hay chính sách phê duyệt. Inventory hỗ trợ xác định phạm vi quản lý, trong khi xác thực, cấp quyền và quy trình vận hành quyết định ai có thể thực hiện thay đổi và thay đổi nào được phép.

### Các sai sót phạm vi dễ gặp

| Hiện tượng | Nguyên nhân có thể có | Cách kiểm tra |
| --- | --- | --- |
| Playbook chạy lên cả staging | `hosts: web` bao gồm web production lẫn staging. | Chạy `--list-hosts`, thêm `--limit production` hoặc sửa pattern có giao nhóm. |
| Không thấy một máy trong `--list-hosts` | Máy chưa được khai báo, thuộc group khác, nguồn inventory sai hoặc bị `--limit` lọc bỏ. | Dùng `ansible-inventory --graph` và so sánh pattern. |
| Thấy tên host đúng nhưng kết nối sai IP | Bí danh inventory và `ansible_host` chưa khớp. | Dùng `ansible-inventory --host <ten-host>`. |
| Cùng máy bị thao tác hai lần | Hai bí danh khác nhau trỏ về cùng endpoint. | So sánh `ansible_host` trong dữ liệu inventory, chuẩn hóa cách đặt tên. |
| Nguồn cloud không trả về host mong đợi | Plugin hoặc bộ lọc tag/region sai, thiếu quyền truy vấn, hoặc tài nguyên thay đổi. | Kiểm tra kết quả plugin, `--list`/`--graph` và điều kiện lọc. |
| Chạy playbook không chỉ định `-i` nhưng thấy máy lạ | Đang dùng inventory mặc định từ cấu hình khác dự kiến. | Kiểm tra `ansible --version`, cấu hình inventory và dùng `-i` tường minh. |
| Một host có giá trị biến khác mong đợi | Biến từ nhiều nhóm/nguồn inventory cùng được hợp nhất; có biến ưu tiên cao hơn. | Kiểm tra `ansible-inventory --host` và nguồn khai báo. |

## 7. Thực hành: dự đoán và kiểm chứng phạm vi chạy

Thực hành này **không yêu cầu máy đích đang hoạt động**. Chỉ cần cài `ansible-core` trên máy điều khiển và thực hiện trong shell có thể gọi `ansible`/ `ansible-playbook`. Tất cả câu lệnh kiểm tra bên dưới đều có thể thực hiện mà không kết nối SSH tới các IP minh họa.

**Bước 1 — Tạo cấu trúc thực hành.**

```bash
mkdir -p ~/ansible-inventory-lab/inventory ~/ansible-inventory-lab/playbooks
cd ~/ansible-inventory-lab

cat > inventory/hosts.ini <<'EOF'
[web]
web-prod-01 ansible_host=192.0.2.11
web-stage-01 ansible_host=192.0.2.12

[db]
db-prod-01 ansible_host=192.0.2.21

[production]
web-prod-01
db-prod-01

[staging]
web-stage-01
EOF
```

**Bước 2 — Tạo playbook kiểm tra với một tác vụ `debug`.**

```bash
cat > playbooks/show-scope.yml <<'EOF'
- name: Kiem tra tap host web
  hosts: web
  gather_facts: false
  tasks:
    - name: Hien thi ten host duoc chon
      ansible.builtin.debug:
        msg: "Host: {{ inventory_hostname }}"
EOF
```

Đối với bài thực hành xác định phạm vi, **chỉ dùng `--list-hosts`**; không cần thực thi playbook lên những địa chỉ `192.0.2.*` minh họa.

**Bước 3 — Quan sát cấu trúc và số lượng host.**

```bash
ansible-inventory -i inventory/hosts.ini --graph
ansible -i inventory/hosts.ini all --list-hosts
```

Kiểm tra có đúng ba tên host; `web-prod-01` xuất hiện dưới cả nhóm `web` và `production`, nhưng vẫn chỉ là một host khi chọn `all`.

**Bước 4 — So sánh danh sách host khi thay đổi điều kiện lọc.**

```bash
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit production --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit staging --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit db --list-hosts
```

Hãy đối chiếu kết quả với bảng ở mục 4.2. Trường hợp `--limit db` không có host khớp là kết quả đúng vì playbook chỉ chọn `web`.

**Bước 5 — Mở rộng inventory và dự đoán phạm vi.** Thêm `cache-prod-01` với IP tài liệu `192.0.2.31` vào một nhóm `cache` và nhóm `production`. Trước khi chạy lệnh, dự đoán kết quả của `all`, `production`, `web` và `web:&production`; sau đó dùng `--list-hosts` để kiểm chứng. Host cache mới sẽ thuộc `all` và `production`, nhưng không thuộc `web` nếu không thêm vào nhóm `web`.

## 8. Tự kiểm tra kiến thức

1. Inventory có thể khai báo 100 máy, nhưng playbook `hosts: db` chỉ chọn 8 máy. Tập host thực thi được hình thành như thế nào?
2. Vì sao một host có mặt trong hai nhóm `web` và `production` không tạo thành hai host riêng?
3. Với inventory ví dụ, khác biệt giữa `web:db` và `web:&production` là gì?
4. Nếu playbook có `hosts: web`, `--limit production` có thể khiến Ansible chạy trên `db-prod-01` hay không?
5. Dùng lệnh nào để kiểm tra các host được chọn mà chưa kết nối SSH?
6. Vì sao inventory động cần được kiểm tra lại trước mỗi đợt triển khai quan trọng?
7. Tại sao việc khai báo host vào nhóm `production` không được xem là biện pháp phân quyền?

**Gợi ý trả lời:** (1) Lọc tập host inventory bằng pattern của play và `--limit` nếu có; (2) thành viên nhóm là quan hệ, host được nhận diện bằng cùng tên inventory; (3) phép hợp và phép giao; (4) không, vì `--limit` chỉ thu hẹp; (5) `ansible --list-hosts` hoặc `ansible-playbook --list-hosts`, kết hợp `ansible-inventory --graph` để xem nhóm; (6) danh sách máy và nhãn có thể thay đổi; (7) nhóm mô tả phạm vi logic, còn quyền truy cập và nâng quyền do cơ chế khác kiểm soát.

## Tài liệu tham khảo

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
