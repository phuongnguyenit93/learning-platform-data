# Kết hợp nhiều nguồn inventory và kiểm tra dữ liệu hợp nhất

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Hiểu cách Ansible xây dựng **một inventory hợp nhất** từ nhiều nguồn tĩnh, inventory plugin hoặc nguồn động.
- Dùng nhiều tham số `-i` hoặc một thư mục inventory để tập hợp host, group và biến.
- Phân biệt **hợp nhất host/group** với **ghi đè biến**, nhận biết ảnh hưởng của thứ tự nạp nguồn và mức ưu tiên host/group.
- Dùng `ansible-inventory --graph`, `--host`, `--list` và `ansible --list-hosts` để kiểm tra dữ liệu trước khi chạy module.
- Phát hiện trùng tên host, trùng địa chỉ kết nối, cấu hình đè nhau, thiếu group hoặc lỗi phân tích nguồn.
- Viết một bước kiểm tra inventory chạy cục bộ bằng `ansible.builtin.assert`, có thể tích hợp vào quy trình CI/CD.

Bài học thuộc chương **Inventory** của module Ansible về tự động hóa cấu hình hạ tầng. Trong thực tế, danh sách máy cần quản lý có thể đến từ tệp tĩnh của đội vận hành, nguồn cloud động, tệp ghi đè dành cho môi trường và các nhóm được sinh từ metadata. Hợp nhất đúng các nguồn này là điều kiện để playbook, roles, collections và cơ chế kiểm tra trước khi thay đổi hoạt động nhất quán trên nhiều máy.

## 1. Một lệnh Ansible có thể nhận nhiều nguồn inventory

**Inventory source** là một đầu vào mà Ansible có thể đọc để biết host, group và biến liên quan. Các loại phổ biến gồm:

| Loại nguồn | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| Tệp tĩnh INI | `inventory/on-prem` | Danh sách máy ít thay đổi, dễ duyệt thủ công |
| Tệp tĩnh YAML | `inventory/20-overrides.yml` | Cần nhóm lồng nhau hoặc dữ liệu có kiểu rõ ràng |
| Inventory plugin động | `amazon.aws.aws_ec2`, plugin OpenStack hoặc nền tảng khác | Máy ảo, instance thay đổi theo API của hệ thống |
| Script inventory động | Chương trình tạo JSON inventory | Tích hợp cũ hoặc nguồn không có plugin phù hợp |
| Thư mục chứa nhiều nguồn | `-i inventory/` | Muốn quản lý nhiều nguồn và thứ tự nạp trong một vị trí |

Các cách chọn nguồn chính:

```bash
# Nạp hai nguồn theo thứ tự chỉ định
ansible-inventory -i inventory/on-prem -i inventory/20-overrides.yml --list

# Nạp các nguồn hợp lệ trong một thư mục inventory
ansible-inventory -i inventory/ --list

# Dùng đúng cùng tập nguồn khi chạy playbook
ansible-playbook -i inventory/on-prem -i inventory/20-overrides.yml site.yml
```

Cú pháp `-i` có thể lặp lại nhiều lần. Ansible không tạo ra nhiều phiên chạy tách biệt cho mỗi nguồn: nó xây dựng **một cấu trúc host/group chung** từ các nguồn được nạp.

```text
Source A: máy on-prem, nhóm web     ─┐
                                     │
Source B: ghi đè host/group          ├──> Inventory hợp nhất
                                     │    ├── Host: app01, app02, app03
Source C: cloud/dynamic inventory   ─┘    ├── Group: web, monitored, ...
                                          └── Biến hiệu lực trên từng host
                                                        │
                                                        v
                                              Pattern, playbook, task
```

Nguồn động chỉ là một ví dụ mở rộng ở sơ đồ; phần thực hành dưới đây dùng hai nguồn tĩnh để có thể tự kiểm tra mà không cần tài khoản cloud hay kết nối đến máy đích.

## 2. Ansible hợp nhất host, group và biến như thế nào?

Cần phân biệt **danh tính inventory** với **địa chỉ kết nối**:

- **`inventory_hostname`** là tên định danh host trong inventory, ví dụ `app01`. Tên này dùng để hợp nhất các lần định nghĩa host.
- **`ansible_host`** là địa chỉ hoặc DNS mà connection plugin dùng để kết nối, ví dụ `192.0.2.10`.
- **Group** là tập hợp các host có cùng mục đích. Một host có thể nằm trong nhiều group và vẫn chỉ là **một host logic** trong inventory.
- **Biến** có thể gắn với host hoặc group. Khi có xung đột, phải xét **cả nguồn nạp và độ ưu tiên của biến**.

Ví dụ hai nguồn cùng định nghĩa `app01`: Ansible gộp về cùng host `app01`, có thể bổ sung group membership và cập nhật biến. Tuy nhiên, nếu nguồn thứ nhất gọi máy là `app01` còn nguồn thứ hai gọi cùng địa chỉ IP bằng tên `prod-web-01`, Ansible xem đó là **hai host inventory khác nhau**. Một playbook chọn `all` có thể chạy hai lần trên cùng máy vật lý.

Những quy tắc chủ đạo:

1. Host trùng **tên inventory** được hợp nhất, thay vì nhân thành hai host.
2. Group cùng tên được hợp nhất; thành viên mới được bổ sung. Host có thể đồng thời là thành viên của nhiều group.
3. Khi cùng một biến được định nghĩa **cùng mức ưu tiên**, nguồn được nạp sau thường ghi đè nguồn trước.
4. Khi **khác mức ưu tiên**, biến host cao hơn biến group; group con cao hơn group cha và group `all`, bất kể định nghĩa nào đến sau.
5. Giá trị mặc định được **thay thế** khi xung đột; đừng giả định hai dictionary tự động được merge sâu. Quy tắc variable precedence và cấu hình xử lý biến có thể tác động đến kết quả cuối.

Đây là lý do chỉ nhìn thứ tự hai file chưa đủ. Hãy luôn xem **giá trị cuối cùng trên từng host** bằng `ansible-inventory`.

## 3. Thực hành với hai nguồn tĩnh hoàn chỉnh

Giả sử đội vận hành có hai tệp cùng nằm dưới thư mục `inventory/`:

```text
project/
├── inventory/
│   ├── 10-base
│   └── 20-overrides.yml
└── validate-inventory.yml
```

Địa chỉ `192.0.2.0/24` và `198.51.100.0/24` là dải IP dành cho tài liệu; không phải máy thật có thể SSH tới. Tất cả thao tác kiểm tra dữ liệu bên dưới đều thực hiện **trước khi kết nối** máy đích.

### 3.1. Nguồn thứ nhất: `inventory/10-base` (định dạng INI)

```ini
[web]
app01 ansible_host=192.0.2.10 ansible_user=deploy release_channel=stable
app02 ansible_host=192.0.2.11 ansible_user=deploy app_port=8081

[web:vars]
app_port=8080
```

Nguồn này định nghĩa:

- Nhóm `web` có hai host `app01` và `app02`.
- Cả hai kết nối bằng tài khoản `deploy`.
- Port chung của nhóm là `8080`, nhưng `app02` có giá trị riêng tại cấp host là `8081`.
- `app01` có `release_channel=stable`.

Tên tệp `10-base` không có phần mở rộng nhưng chứa nội dung INI; Ansible có thể đọc qua inventory plugin INI. Việc dùng tên không có `.ini` còn giúp ví dụ hoạt động khi **nạp cả thư mục**, bởi một số phần mở rộng, bao gồm `.ini`, nằm trong danh sách mặc định bị bỏ qua khi quét thư mục inventory. Nếu dùng tệp `base.ini`, hãy chọn nó **trực tiếp bằng `-i base.ini`** hoặc kiểm tra cấu hình bỏ qua của dự án.

### 3.2. Nguồn thứ hai: `inventory/20-overrides.yml`

```yaml
all:
  children:
    web:
      hosts:
        app01:
          ansible_host: 198.51.100.10
          release_channel: canary
        app03:
          ansible_host: 198.51.100.12
          ansible_user: deploy
      vars:
        app_port: 9090

    monitored:
      hosts:
        app01:
```

Nguồn thứ hai:

- Định nghĩa thêm `app03` vào nhóm `web`.
- Định nghĩa lại `app01` với `ansible_host` và `release_channel` mới.
- Ghi đè biến **cấp nhóm `web`** từ `app_port=8080` sang `9090`.
- Bổ sung `app01` vào nhóm `monitored` mà không làm mất thành viên `web` của host này.

Cú pháp YAML cần đúng thụt dòng. `app01:` dưới `monitored.hosts` là một host đã có, dù không khai báo biến mới tại vị trí đó.

### 3.3. Nạp hai nguồn theo thứ tự

```bash
ansible-inventory \
  -i inventory/10-base \
  -i inventory/20-overrides.yml \
  --list --yaml
```

Trình tự xử lý logic:

```text
Đọc 10-base                    Đọc 20-overrides.yml
web: app01, app02       +       web: app01, app03
app01 -> 192.0.2.10             app01 -> 198.51.100.10
web.app_port = 8080             web.app_port = 9090
app02.app_port = 8081           monitored: app01
                │
                ▼
Hợp nhất:
- web:       app01, app02, app03
- monitored: app01
- app01.ansible_host = 198.51.100.10
- app01.release_channel = canary
- app01.app_port = 9090  (kế thừa biến group web)
- app02.app_port = 8081  (biến host có ưu tiên cao hơn group)
- app03.app_port = 9090  (kế thừa biến group web)
```

Bảng kết quả cần đối chiếu:

| Host | Group trực tiếp | `ansible_host` | `release_channel` | `app_port` |
| --- | --- | --- | --- | --- |
| `app01` | `web`, `monitored` | `198.51.100.10` | `canary` | `9090` |
| `app02` | `web` | `192.0.2.11` | Không đặt trong ví dụ | `8081` |
| `app03` | `web` | `198.51.100.12` | Không đặt trong ví dụ | `9090` |

Ở `app02`, giá trị `8081` vẫn thắng `9090` vì **biến host có độ ưu tiên cao hơn biến group**. Ở `app01`, biến `ansible_host` và `release_channel` được định nghĩa ở cùng cấp host trong hai nguồn, nên giá trị ở nguồn nạp sau thắng.

**Thử đảo thứ tự:**

```bash
ansible-inventory \
  -i inventory/20-overrides.yml \
  -i inventory/10-base \
  --host app01 --yaml
```

Lúc này, các biến cùng cấp được định nghĩa sau trong `10-base` có thể đưa `ansible_host` của `app01` về `192.0.2.10` và `release_channel` về `stable`. Group `web` vẫn có ba host và `monitored` vẫn chứa `app01`. Port cấp group của `web` chuyển về `8080`, còn host `app02` vẫn có port riêng `8081`.

**Kết luận thực hành:** Thứ tự nguồn có tác động đến biến cùng cấp. Đừng dùng việc đảo thứ tự nguồn như một cách chữa lỗi mà không biết biến đang xuất hiện ở host, group hay `group_vars`.

## 4. Nạp nhiều nguồn từ một thư mục

Để dùng đúng cấu trúc ví dụ trên, chạy:

```bash
ansible-inventory -i inventory/ --graph
ansible-inventory -i inventory/ --host app01 --yaml
```

Khi nạp một thư mục inventory, Ansible duyệt các nguồn hợp lệ theo thứ tự tên tệp. Với `10-base` rồi `20-overrides.yml`, thứ tự mặc định tương ứng với hai tùy chọn `-i` ở mục trước. Có thể đặt tiền tố `01-`, `02-`, `90-` để mô tả rõ chính sách thứ tự nạp. Cần nhớ:

- Không phải mọi file trong thư mục đều là nguồn hợp lệ: Ansible mặc định bỏ qua một số hậu tố như `.ini`, `.bak`, `.orig`, `.retry` và các tên bị cấu hình bỏ qua.
- Với script inventory động, cần đủ quyền thực thi và định dạng đầu ra phù hợp. Với inventory plugin, tệp cấu hình và plugin cần hợp lệ.
- Các thư mục `group_vars/` và `host_vars/` dưới thư mục inventory được xử lý theo cơ chế vars plugin, không phải những nguồn inventory độc lập thông thường.
- Việc nạp thư mục có thể bị ảnh hưởng bởi cấu hình `ansible.cfg` và tập inventory plugin đang được bật.

Mẫu bố cục thực tế:

```text
inventory/
├── 10-on-prem            # INI tĩnh, không có đuôi .ini
├── 20-cloud.aws_ec2.yml  # Ví dụ tên cấu hình plugin cloud; cần cấu hình thật
├── 30-overrides.yml      # Các định nghĩa tĩnh bổ sung
├── group_vars/
│   └── web.yml
└── host_vars/
    └── app01.yml
```

Ở đây `20-cloud.aws_ec2.yml` chỉ minh họa kiểu nguồn, **không phải cấu hình plugin hoàn chỉnh**. Khi dùng cloud thực, phải cài collection tương ứng, cung cấp thông tin truy cập, bộ lọc vùng/tag và kiểm tra tên host sinh ra. Không dùng một nguồn động chưa kiểm chứng để chạy playbook thay đổi trạng thái.

## 5. Đọc và kiểm tra inventory hợp nhất bằng CLI

### 5.1. Xem cây group/host với `--graph`

```bash
ansible-inventory \
  -i inventory/10-base -i inventory/20-overrides.yml \
  --graph
```

Một phần cấu trúc mong đợi:

```text
@all:
  |--@ungrouped:
  |--@web:
  |  |--app01
  |  |--app02
  |  |--app03
  |--@monitored:
  |  |--app01
```

`app01` hiện dưới cả hai group là **hai lần hiển thị thành viên**, không phải hai lần định nghĩa host độc lập. Thứ tự dòng khi in cây có thể khác theo cách Ansible sắp xếp group; quan trọng là tập thành viên cuối cùng.

Xem thêm biến tại mỗi nhánh nếu phiên bản Ansible hỗ trợ:

```bash
ansible-inventory -i inventory/ --graph --vars
```

`--graph --vars` hữu ích để rà dữ liệu nhưng đầu ra có thể chứa biến nhạy cảm. Không chia sẻ toàn bộ log inventory ra ngoài nếu chưa kiểm tra nội dung.

### 5.2. Xem một host đã gộp với `--host`

```bash
ansible-inventory \
  -i inventory/10-base -i inventory/20-overrides.yml \
  --host app01 --yaml
```

Các giá trị quan trọng cần thấy trong kết quả:

```yaml
ansible_host: 198.51.100.10
ansible_user: deploy
app_port: 9090
release_channel: canary
```

Đoạn trên là **trích các biến cần kiểm tra**, không nhất thiết là toàn bộ output. Nếu kết quả khác, đừng đoán từ hai tệp; kiểm tra tệp được nạp, thứ tự, `group_vars`/`host_vars` và biến ghi đè.

Kiểm tra giá trị ưu tiên theo cấp host:

```bash
ansible-inventory -i inventory/ --host app02 --yaml
```

Tại đây, `app02` phải giữ `app_port: 8081` (hoặc giá trị tương đương khi biểu diễn kiểu dữ liệu) vì có biến riêng ở cấp host.

### 5.3. Xem toàn bộ dữ liệu với `--list`

```bash
ansible-inventory -i inventory/ --list --yaml
```

Dữ liệu thường chứa group, danh sách host và các biến hợp nhất, bao gồm phần metadata host khi ở định dạng JSON. Đây là cách kiểm tra **Ansible nhìn thấy gì** trước khi chạy một playbook. Không dùng `--export` làm nguồn xác minh cuối cùng, vì chế độ export được tối ưu cho xuất inventory và có thể không phản ánh đầy đủ quá trình Ansible đã xử lý.

Nếu các biến được tính dựa trên vị trí playbook, có thể chỉ rõ ngữ cảnh:

```bash
ansible-inventory \
  -i inventory/ \
  --playbook-dir . \
  --host app01 --yaml
```

`--playbook-dir` giúp `ansible-inventory` xác định đường dẫn tham chiếu cho những thành phần như `group_vars`/`host_vars`, vì bản thân lệnh này không mở playbook. Khi kiểm tra trước CI, dùng cùng môi trường thư mục, inventory và cấu hình với lượt chạy thực tế.

### 5.4. Kiểm tra host pattern trước khi chạy task

```bash
ansible -i inventory/ web --list-hosts
ansible -i inventory/ monitored --list-hosts
ansible -i inventory/ 'web:!monitored' --list-hosts
```

Theo ví dụ:

- Pattern `web` chọn `app01`, `app02`, `app03`.
- Pattern `monitored` chỉ chọn `app01`.
- Pattern `web:!monitored` chọn `app02` và `app03`.

`--list-hosts` không chạy module trên máy đích; nó chỉ xác nhận tập host sẽ được chọn bởi pattern. Có thể dùng `--limit` để giới hạn thêm khi thực thi, nhưng giới hạn host **không làm thay đổi dữ liệu inventory đã hợp nhất**.

## 6. Phân biệt thứ tự nạp nguồn và độ ưu tiên biến

Bốn tình huống thường gặp:

| Trường hợp | Kết quả dự kiến | Lý do |
| --- | --- | --- |
| Hai nguồn đều đặt `app01.release_channel` tại cấp host | Giá trị ở nguồn nạp sau | Cùng một biến, cùng cấp |
| Nguồn sau đặt `web.app_port=9090`, nguồn trước đặt `app02.app_port=8081` | `app02` vẫn dùng `8081` | Host cao hơn group |
| Hai group ngang cấp cùng đặt biến cho một host | Phụ thuộc thứ tự ưu tiên group | Các group cùng cấp thường xử lý theo thứ tự tên; có thể điều chỉnh bằng `ansible_group_priority` |
| Playbook khai báo biến ở `vars` hoặc `--extra-vars` ghi đè biến inventory | Có thể khác giá trị chỉ xem từ nguồn inventory | Variable precedence bao gồm các nguồn ngoài inventory |

Với các biến inventory, quy tắc khái quát từ thấp đến cao là:

```text
all group
   < parent group
       < child group
           < host
```

Nếu một host nằm trong nhiều group **cùng cấp**, Ansible xử lý group theo thứ tự mặc định dựa trên tên; `ansible_group_priority` có thể điều chỉnh thứ tự ghi đè. Biến `ansible_group_priority` cần đặt trong **inventory source**, không đặt trong `group_vars/`, vì Ansible cần biết nó khi nạp các biến group.

**Lưu ý về kiểu dữ liệu:** Inventory INI và YAML có cách diễn giải kiểu khác nhau. Giá trị cùng biểu diễn `8081` có thể là chuỗi hoặc số tùy vị trí khai báo trong INI; YAML có thể tạo số nguyên. Khi dùng điều kiện hoặc `assert`, chuyển kiểu có chủ đích, ví dụ `| int`, và tránh giả định kiểu khi pha trộn nguồn.

Trong playbook, các biến từ `role vars`, `task vars` hoặc `-e` cũng có độ ưu tiên riêng. Vì thế `ansible-inventory --host` thích hợp để kiểm tra **inventory sau hợp nhất**, còn giá trị **thực thi tại một task** phải được phân tích trong toàn bộ ngữ cảnh playbook.

Tài liệu chính thức: [How variables are merged](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html#how-variables-are-merged) và [Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence).

## 7. Tạo bài kiểm tra tự động mà không SSH đến managed node

Khi có yêu cầu bảo đảm đúng dữ liệu inventory trước các bước cấu hình, ta có thể chạy playbook **trên control node**, kiểm tra host và biến thông qua `groups` và `hostvars`.

Tạo `validate-inventory.yml` bên cạnh thư mục `inventory/`:

```yaml
---
- name: Kiem tra inventory hop nhat tren control node
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Kiem tra group, host va bien quan trong
      ansible.builtin.assert:
        that:
          - "'web' in groups"
          - "'monitored' in groups"
          - "(groups['web'] | sort) == (['app01', 'app02', 'app03'] | sort)"
          - "'app01' in groups['monitored']"
          - "hostvars['app01']['ansible_host'] == '198.51.100.10'"
          - "hostvars['app01']['release_channel'] == 'canary'"
          - "(hostvars['app01']['app_port'] | int) == 9090"
          - "(hostvars['app02']['app_port'] | int) == 8081"
          - "(hostvars['app03']['app_port'] | int) == 9090"
        fail_msg: "Inventory hop nhat khong dung voi gia tri du kien."
        success_msg: "Inventory hop nhat dat cac dieu kien kiem tra."
```

Chạy:

```bash
ansible-playbook -i inventory/ validate-inventory.yml
```

Playbook này chỉ chọn `localhost` và chỉ sử dụng `ansible.builtin.assert` để đọc dữ liệu inventory. Nó **không SSH tới `app01`, `app02` hay `app03`**. Nhờ vậy, có thể dùng làm bước kiểm tra trước khi cho phép một pipeline chạy những playbook thay đổi cấu hình thực tế.

Để chứng minh phép kiểm tra phát hiện lỗi, hãy thử đảo thứ tự hai `-i`:

```bash
ansible-playbook \
  -i inventory/20-overrides.yml \
  -i inventory/10-base \
  validate-inventory.yml
```

Điều kiện kiểm tra `ansible_host` và `release_channel` của `app01` lúc này sẽ không còn khớp mong đợi. Thử nghiệm này làm rõ **thứ tự nguồn ảnh hưởng đến dữ liệu hiệu lực** mà không làm thay đổi máy đích.

**Phân biệt các mức kiểm tra:** Kiểm tra cấu trúc và biến chỉ xác nhận inventory đang được nạp như kỳ vọng. Nó không chứng minh SSH hoạt động, Python phù hợp, thông tin xác thực chính xác hoặc playbook cấu hình idempotent. Sau khi kiểm tra inventory, có thể chạy `ansible -i inventory/ web -m ansible.builtin.ping` trên máy thật được phép quản lý, rồi dùng `--check --diff` cho những tác vụ hỗ trợ chế độ kiểm tra.

## 8. Kết hợp inventory tĩnh và inventory động

Trong hạ tầng thực tế, source thứ nhất có thể là danh sách máy on-prem, còn source thứ hai là plugin truy vấn cloud hoặc CMDB. Ví dụ cách gọi khái quát:

```bash
# cloud-config.aws_ec2.yml là cấu hình plugin có thật, đã được kiểm thử
ansible-inventory \
  -i inventory/10-base \
  -i inventory/cloud-config.aws_ec2.yml \
  --graph
```

Không phải tệp YAML nào cũng tự động trở thành nguồn động: tệp plugin cần khai báo `plugin: ...`, cấu hình theo schema của collection và có đủ quyền truy cập tới API. Cùng một source có thể được nạp ở các thời điểm khác nhau với tập máy khác nhau vì cloud/CMDB liên tục thay đổi.

Một số vấn đề cần kiểm tra thêm khi kết hợp nguồn động:

| Vấn đề | Tác động | Cách kiểm tra |
| --- | --- | --- |
| Plugin không cài hoặc không được bật | Source bị bỏ qua hoặc không parse được | Đọc cảnh báo parser, kiểm tra collection và plugin được bật |
| API không truy cập được hoặc thiếu quyền | Trả về inventory thiếu host, hoặc lỗi | Kiểm tra thông tin xác thực, bộ lọc và khả năng truy cập API |
| Cache inventory còn dữ liệu cũ | Host đã xóa vẫn xuất hiện, hoặc host mới chưa hiện | Xem cấu hình cache; dùng tùy chọn làm mới cache mà plugin hỗ trợ |
| Tên host động không ổn định | Một máy có thể hiện dưới tên khác giữa hai lần chạy | Chọn chiến lược định danh ổn định, nhất quán giữa các nguồn |
| Host động và host tĩnh trùng tên | Biến có thể bị ghi đè | Kiểm tra `--host` và quyết định nguồn nào được quyền cung cấp biến quan trọng |
| Hai tên khác nhau cùng `ansible_host` | Một máy vật lý xuất hiện hai lần | So sánh tên host và địa chỉ, hợp nhất hoặc loại trừ bằng bộ lọc hợp lý |
| Group sinh tự động trùng group tĩnh | Thành viên và biến group được hợp nhất | Kiểm tra `--graph --vars` và precedence |
| Dữ liệu có bí mật | Lệnh dump inventory có thể phơi bày thông tin nhạy cảm | Quản lý bí mật bằng Vault/secret manager; không đăng công khai output đầy đủ |

Tùy inventory plugin, khả năng làm mới cache khác nhau. `ansible-inventory --flush-cache` là tùy chọn CLI, nhưng kết quả còn phụ thuộc plugin và cấu hình cache đang dùng; không nên mặc định rằng mọi nguồn bên ngoài sẽ được cập nhật ngay lập tức chỉ nhờ một tùy chọn.

Nguồn tham khảo: [Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html) và [Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html).

## 9. Những lỗi thường gặp khi gộp inventory

### 9.1. Nguồn không được đọc nhưng lệnh vẫn tiếp tục

Triệu chứng: `--list` thiếu host hoặc group mà bạn chắc chắn đã khai báo.

Hướng xử lý:

```bash
ansible-inventory -i inventory/ --list -vvv
```

Quan sát Ansible chọn parser/plugin nào và các cảnh báo parse. Một tình huống dễ gặp là tệp `*.ini` bị bỏ qua khi bạn truyền **thư mục** inventory, dù cùng tệp hoạt động khi truyền **trực tiếp** với `-i path/file.ini`. Kiểm tra phần mở rộng, cấu trúc YAML/INI, tên plugin và cấu hình ignore của dự án.

### 9.2. Host trùng tên nhưng kết nối sai máy

Hai source cùng định nghĩa `app01` với hai `ansible_host` khác nhau. Ansible vẫn coi là một host và biến kết nối cuối cùng có thể không như bạn tưởng.

Hướng xử lý: chạy `ansible-inventory --host app01 --yaml`, xem nguồn nạp sau, rồi thống nhất quy tắc sở hữu `ansible_host`. Nếu cần tách staging và production, đặt tên inventory phân biệt như `staging-app01` và `prod-app01` hoặc bảo đảm các nguồn không vô tình dùng cùng tên cho hai máy khác nhau.

### 9.3. Một máy bị chạy hai lần

Hai nguồn khai báo `app01` và `prod-web-01` nhưng cùng `ansible_host=198.51.100.10`. Đây là **hai host inventory**, nên pattern `all` có thể chọn cả hai.

Hướng xử lý: dùng định danh host thống nhất và kiểm tra trùng địa chỉ kết nối trong dữ liệu hợp nhất. Lưu ý: đôi khi hai host cố ý trỏ cùng địa chỉ qua những port/container khác nhau; vì vậy phát hiện IP trùng cần kết hợp cả `ansible_port` và ngữ cảnh kết nối.

### 9.4. Biến group tưởng ghi đè được biến host

Source B nạp sau đặt `web.app_port=9090`, nhưng `app02.app_port` trong source A vẫn là `8081`. Đây là hành vi **đúng theo variable precedence**, không phải lỗi nạp file.

Hướng xử lý: quyết định port nên là biến group hay biến host. Nếu muốn áp dụng cùng port cho mọi máy, xóa hoặc điều chỉnh khai báo ở cấp host tại nguồn sở hữu nó; sau đó xác minh lại với `--host`.

### 9.5. Có group trên một nguồn nhưng thành viên bị thiếu

Một số inventory parser bỏ nhóm rỗng khi xử lý từng nguồn. Nếu một nguồn chỉ khai báo group cha chứa một group con chưa xuất hiện trong chính nguồn đó, quá trình parse có thể thất bại hoặc nhóm không được giữ như mong muốn.

Hướng xử lý: khai báo rõ quan hệ cần thiết trong một source hợp lệ, hoặc thêm định nghĩa group rỗng theo hướng dẫn của plugin đang dùng. Đừng giả định nguồn nạp sau sẽ tự sửa cấu trúc không hợp lệ của nguồn trước.

### 9.6. Kết quả local khác với pipeline

Có thể CI dùng tệp `ansible.cfg` khác, collection khác, không có quyền cloud, hoặc không tải `group_vars` vì đường dẫn làm việc khác.

Hướng xử lý: kiểm tra `ansible --version` để biết cấu hình Ansible đang dùng; ghi rõ danh sách `-i`, thứ tự nguồn, thư mục chạy, collection và biến ngoài inventory. Chạy `ansible-inventory --list` trong cùng môi trường CI, nhưng tránh xuất bí mật vào log. Dùng `--playbook-dir` khi cần mô phỏng đường dẫn của playbook.

## 10. Quy trình kiểm tra trước khi triển khai thay đổi

Với các dự án có nhiều nguồn inventory, có thể dùng quy trình ngắn sau:

1. **Xác định nguồn và thứ tự:** ghi rõ tệp tĩnh, plugin động, thư mục inventory và lựa chọn `-i`.
2. **Xác minh parser:** chạy `ansible-inventory --list -vvv` khi có nghi ngờ thiếu nguồn, xử lý mọi cảnh báo có liên quan.
3. **Kiểm tra topology:** dùng `--graph` để xác nhận host và group, kể cả quan hệ cha/con và host nằm ở nhiều group.
4. **Kiểm tra giá trị hiệu lực:** dùng `--host` cho các host quan trọng, đối chiếu `ansible_host`, `ansible_user`, `ansible_connection` và biến ứng dụng.
5. **Kiểm tra tập mục tiêu:** dùng `ansible ... --list-hosts` với pattern và `--limit` dự kiến.
6. **Chặn cấu hình sai bằng assert:** chạy playbook kiểm tra cục bộ ở mục 7 hoặc một kiểm thử inventory tương đương trong CI.
7. **Chỉ sau đó mới kiểm tra kết nối và thay đổi:** thử `ping`/module phù hợp, dùng `--check`/`--diff` nơi được hỗ trợ, xác nhận quyền nâng quyền, biến bí mật và giới hạn host trước khi chạy thật.

Việc gộp nguồn cho phép một playbook hoặc một role sử dụng inventory thống nhất mà không cần tự xử lý nhiều danh sách máy. Tuy nhiên, đối với dữ liệu nhạy cảm như host đích, tài khoản kết nối, secret hay biến môi trường production, **thứ tự nạp và variable precedence phải có chủ đích và được kiểm chứng**.

## 11. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập

Từ hai source `10-base` và `20-overrides.yml` ở mục 3, hãy:

1. Ghi lại danh sách thành viên của `web` và `monitored` sau khi gộp.
2. Dự đoán và kiểm tra `ansible_host`, `release_channel`, `app_port` của `app01`.
3. Giải thích vì sao `app02` vẫn giữ `app_port=8081`.
4. Đảo thứ tự `-i`, ghi nhận những giá trị nào thay đổi và những group membership nào không đổi.
5. Thêm một host `app04` vào nguồn thứ hai, dùng `--graph` và `--list-hosts` để xác minh kết quả.
6. Chạy `validate-inventory.yml`; cập nhật điều kiện kiểm tra nếu yêu cầu mới là cố ý, và giữ phép kiểm tra thất bại nếu việc thay đổi nguồn gây sai dữ liệu.

Đối với bước 5, hãy tự kiểm tra xem `app04` có `ansible_host` duy nhất và đúng nhóm hay chưa trước khi nghĩ đến chạy task trên máy thật.

### Câu hỏi

- Khi nào hai định nghĩa host được coi là cùng một host? Khi nào hai tên lại là hai host riêng dù cùng IP?
- Tại sao việc đặt source override ở cuối không nhất thiết ghi đè biến host bằng biến group?
- `ansible-inventory --graph` và `--host` trả lời hai loại câu hỏi khác nhau như thế nào?
- Tại sao khi dùng `-i inventory/`, một tệp `base.ini` có thể không được nạp?
- Vì sao `ansible-inventory --list` không bảo đảm playbook sẽ SSH thành công hoặc thay đổi đúng trạng thái?
- Bạn sẽ làm gì để kiểm tra inventory động trước khi dùng trên môi trường production?

## Tài liệu tham khảo

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)

