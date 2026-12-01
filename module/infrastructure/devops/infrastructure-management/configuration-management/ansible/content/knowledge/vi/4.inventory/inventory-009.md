# Kiểm tra inventory bằng `ansible-inventory --list`, `--graph` và `--host`

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `ansible-inventory` dùng để kiểm tra **inventory mà Ansible đã nạp và xử lý**, trước khi chạy tác vụ trên máy được quản lý.
- Chọn đúng lệnh `--list`, `--graph` hoặc `--host` để giải đáp một câu hỏi về nhóm, host hay biến kết nối.
- Đọc đầu ra JSON/YAML, nhận diện `_meta.hostvars`, nhóm `all`/`ungrouped`, quan hệ cha–con và giá trị biến đã gộp cho từng host.
- Chẩn đoán inventory sai đường dẫn, host biến mất, nhóm được gộp không như mong muốn hoặc biến `ansible_host`/`ansible_user`/`ansible_port` sai.
- Đưa kiểm tra inventory vào quy trình quản lý nhiều máy an toàn, nhất quán cùng playbook, roles, collections và CI/CD.

## 1. Vì sao cần kiểm tra inventory trước khi chạy playbook?

Trong Ansible, **inventory** mô tả các máy sẽ được quản lý (*hosts*), cách chia chúng thành nhóm (*groups*) và một phần dữ liệu cần thiết để kết nối hoặc cấu hình. Inventory có thể nằm trong một file INI/YAML, nhiều file ghép lại hoặc đến từ một plugin động truy vấn hạ tầng cloud, CMDB hay hệ thống quản lý tài sản.

Một lỗi inventory có thể làm playbook nhắm nhầm nhóm máy, bỏ sót server hoặc đăng nhập sai tài khoản/cổng. Ví dụ, dự án có ba máy:

- `web01` và `web02` thuộc nhóm `web`.
- `db01` thuộc nhóm `db`.
- Cả ba thuộc nhóm cha `production`, nhưng riêng `web01` dùng SSH cổng `2222` thay vì `22`.

Trước khi chạy:

```bash
ansible-playbook -i inventory.yml deploy.yml
```

Người vận hành nên biết **Ansible thực sự đang nhìn thấy những host nào, thuộc những nhóm nào và đã gộp biến ra sao**. Lệnh `ansible-inventory` trả lời các câu hỏi đó mà không cần SSH tới các máy đích.

Ba góc nhìn thường dùng:

| Câu hỏi cần giải đáp | Lệnh phù hợp | Điều quan sát được |
| --- | --- | --- |
| Có những nhóm/host nào? Giá trị biến inventory đã gộp là gì? | `ansible-inventory -i inventory.yml --list` | Cấu trúc inventory dạng JSON, gồm nhóm và thông tin host |
| Nhóm cha–con được sắp xếp thế nào? Host có nằm đúng nhóm không? | `ansible-inventory -i inventory.yml --graph` | Cây nhóm và các host thành viên |
| Riêng máy `web01` đang nhận những biến nào? | `ansible-inventory -i inventory.yml --host web01` | Tập biến inventory hiệu lực của một host |

**Phạm vi của công cụ:** `ansible-inventory` nạp và xử lý nguồn inventory theo cấu hình hiện tại. Nó **không xác nhận SSH hoạt động**, không chạy module trên máy đích, cũng không thay cho kiểm tra cú pháp/nội dung playbook. Với inventory động, việc nạp inventory có thể gọi API của nhà cung cấp và có thể yêu cầu thông tin xác thực.

## 2. Chuẩn bị inventory mẫu để thử cả ba lệnh

Tạo file `inventory.yml` với nội dung:

```yaml
---
all:
  vars:
    ansible_connection: ssh
    ansible_user: deploy
    ansible_port: 22

  children:
    production:
      vars:
        environment: production

      children:
        web:
          hosts:
            web01:
              ansible_host: 192.0.2.11
              ansible_port: 2222
            web02:
              ansible_host: 192.0.2.12

        db:
          hosts:
            db01:
              ansible_host: 192.0.2.21
              ansible_user: dba
```

Ba địa chỉ thuộc dải `192.0.2.0/24` dành cho tài liệu minh họa, **không phải IP thật để SSH**. Các lệnh `ansible-inventory` bên dưới vẫn dùng được vì chúng chỉ đọc inventory tĩnh và không yêu cầu máy đích đang hoạt động.

Diễn giải:

- `all.vars` đặt kết nối SSH, tài khoản mặc định `deploy` và cổng mặc định `22` cho các host.
- `production.vars.environment` gán nhãn môi trường cho cả nhóm con `web` và `db`.
- `web01` có `ansible_port: 2222` riêng, nên ghi đè cổng 22 thừa hưởng từ `all`.
- `db01` có `ansible_user: dba` riêng, nên ghi đè tài khoản `deploy` thừa hưởng từ `all`.
- `web02` nhận cả tài khoản `deploy` và cổng `22` qua kế thừa nhóm.

Trong ví dụ này, `web01` là **tên logic trong inventory** còn `192.0.2.11` là địa chỉ kết nối thực tế được khai báo bằng `ansible_host`.

### Bước kiểm tra đầu tiên

Nếu chưa có môi trường Ansible:

```bash
python3 -m pip install ansible-core
ansible-inventory --version
```

Nên thực hiện cài đặt trong Python virtual environment của dự án. Gói `ansible-core` đã có CLI `ansible-inventory`; không cần cài cả gói cộng đồng `ansible` để thử các lệnh này.

Luôn truyền `-i inventory.yml` trong bài thực hành để biết chính xác nguồn inventory được sử dụng. Nếu bỏ `-i`, Ansible có thể đọc đường dẫn mặc định hoặc đường dẫn đã cấu hình trong `ansible.cfg`/biến môi trường.

## 3. `--list`: xem toàn bộ inventory sau khi được Ansible nạp

Chạy:

```bash
ansible-inventory -i inventory.yml --list
```

Mặc định, kết quả được biểu diễn theo định dạng JSON dùng cho inventory. Với dữ liệu mẫu, đầu ra có cấu trúc **gần như sau** (đã rút gọn và có thể khác về thứ tự khóa/nhóm giữa các phiên bản):

```json
{
  "_meta": {
    "hostvars": {
      "web01": {
        "ansible_connection": "ssh",
        "ansible_host": "192.0.2.11",
        "ansible_port": 2222,
        "ansible_user": "deploy",
        "environment": "production"
      },
      "web02": {
        "ansible_connection": "ssh",
        "ansible_host": "192.0.2.12",
        "ansible_port": 22,
        "ansible_user": "deploy",
        "environment": "production"
      },
      "db01": {
        "ansible_connection": "ssh",
        "ansible_host": "192.0.2.21",
        "ansible_port": 22,
        "ansible_user": "dba",
        "environment": "production"
      }
    }
  },
  "all": {
    "children": ["ungrouped", "production"]
  },
  "production": {
    "children": ["web", "db"]
  },
  "web": {
    "hosts": ["web01", "web02"]
  },
  "db": {
    "hosts": ["db01"]
  }
}
```

Lưu ý: ví dụ trên chỉ thể hiện phần quan trọng để phân tích, không cam kết tất cả các khóa hay thứ tự được in ra đúng như vậy trong mọi bản `ansible-core`.

### Cách đọc `_meta.hostvars`

`_meta` là khóa đặc biệt của định dạng inventory JSON; `hostvars` chứa các biến host mà Ansible đã tổng hợp từ nguồn inventory và các biến được nạp liên quan.

Trong ví dụ:

- `_meta.hostvars.web01.ansible_port` bằng `2222` vì host ghi đè biến ở nhóm `all`.
- `_meta.hostvars.db01.ansible_user` bằng `dba` vì host ghi đè giá trị `deploy`.
- Cả ba host đều có `environment: production` do kế thừa biến của nhóm `production`.

Các khóa `all.children`, `production.children` và `web.hosts` mô tả **thành viên nhóm và quan hệ nhóm**, trong khi `_meta.hostvars` cho biết **cấu hình gắn với từng host**.

Có hai giới hạn cần nhớ:

1. Đầu ra `--list` phản ánh các biến inventory mà lệnh này biết ở thời điểm chạy. Nó không tự thu thập *facts* từ máy đích, không đưa mọi play vars/task vars vào kết quả và không chứng minh một kết nối sẽ thành công.
2. Đầu ra có thể chứa dữ liệu nhạy cảm từ inventory hoặc các biến được nạp. Tránh xuất toàn bộ JSON vào log công khai hay dán kết quả chưa kiểm tra vào ticket.

### Dùng YAML để dễ đọc hơn

Nếu thích YAML:

```bash
ansible-inventory -i inventory.yml --list --yaml
```

Tùy chọn `--yaml` chỉ đổi **định dạng hiển thị đầu ra**, không chuyển đổi file nguồn và không cập nhật inventory. JSON mặc định hữu ích cho công cụ xử lý dữ liệu, còn YAML thường dễ xem khi đọc thủ công.

### Khi nào ưu tiên `--list`?

Dùng `--list` khi cần đối chiếu toàn bộ host được phát hiện sau khi gộp inventory, xem tập biến host trong một lần xuất, hoặc xác nhận inventory động trả về đúng tài sản. Với hàng nghìn host, đầu ra có thể rất dài; khi chỉ cần một máy, `--host` sẽ gọn hơn.

## 4. `--graph`: quan sát cây nhóm và thành viên

Chạy:

```bash
ansible-inventory -i inventory.yml --graph
```

Đầu ra có cấu trúc dạng cây như:

```text
@all:
  |--@ungrouped:
  |--@production:
  |  |--@web:
  |  |  |--web01
  |  |  |--web02
  |  |--@db:
  |  |  |--db01
```

Diễn giải:

- Tên bắt đầu bằng `@` biểu thị **group**; ví dụ `@production` và `@web`.
- Các tên như `web01`, `web02` và `db01` là **host**.
- `@all` là nhóm bao trùm; `@ungrouped` là nhóm mặc định chứa host không thuộc nhóm inventory tùy chỉnh nào.
- Host trong nhóm `web` cũng là thành viên gián tiếp của nhóm cha `production`; vì thế playbook `hosts: production` có thể chọn cả `web01`, `web02` và `db01`.

Ký tự biểu diễn nhánh có thể thay đổi đôi chút theo cách hiển thị, nhưng ý nghĩa cây phân cấp giữ nguyên.

### Chỉ xem một nhóm

Có thể truyền một tên nhóm sau `--graph`:

```bash
ansible-inventory -i inventory.yml --graph production
```

Lệnh này tập trung vào cây dưới nhóm `production`. Đối số phải là **tên nhóm hợp lệ**, không phải một host pattern bất kỳ. Khi cần xem toàn bộ cấu trúc, dùng `--graph` không kèm tên nhóm.

### Hiển thị thêm biến trong sơ đồ

`--graph` mặc định tập trung vào cấu trúc nhóm. Nếu muốn xem biến được khai báo theo các nút, thêm `--vars`:

```bash
ansible-inventory -i inventory.yml --graph --vars
```

Cách này có ích khi muốn biết biến như `ansible_user`, `ansible_port` hoặc `environment` được gắn ở đâu trong cây. Nhưng để xem **kết quả gộp biến cuối cùng của riêng `web01`**, dùng `--host web01` rõ ràng hơn.

**Chú ý:** `--vars` có thể làm lộ thông tin nhạy cảm nếu inventory có secrets. `--graph`/`--graph --vars` chỉ là lệnh đọc, không thiết lập phiên SSH đến host.

### Vì sao `--graph` quan trọng khi quản lý nhiều máy?

Một host có thể thuộc nhiều nhóm, chẳng hạn vừa thuộc nhóm vai trò `web` vừa thuộc nhóm vùng địa lý `asia`. Sơ đồ giúp kiểm tra tất cả quan hệ thành viên. Tuy nhiên, việc host xuất hiện trong nhiều nhánh **không có nghĩa Ansible chạy cùng một task nhiều lần trên host đó chỉ vì trùng nhóm**; Ansible chọn các host theo inventory và host pattern của play, rồi xử lý mỗi host được chọn như một host logic.

## 5. `--host`: xem biến inventory của một máy cụ thể

Chạy:

```bash
ansible-inventory -i inventory.yml --host web01
```

Đầu ra JSON cho ví dụ:

```json
{
  "ansible_connection": "ssh",
  "ansible_host": "192.0.2.11",
  "ansible_port": 2222,
  "ansible_user": "deploy",
  "environment": "production"
}
```

Tương tự:

```bash
ansible-inventory -i inventory.yml --host web02
ansible-inventory -i inventory.yml --host db01
```

Bảng kết quả cần đối chiếu:

| Tên host | `ansible_host` | `ansible_user` | `ansible_port` | `environment` |
| --- | --- | --- | --- | --- |
| `web01` | `192.0.2.11` | `deploy` | `2222` | `production` |
| `web02` | `192.0.2.12` | `deploy` | `22` | `production` |
| `db01` | `192.0.2.21` | `dba` | `22` | `production` |

Lệnh `--host` nhận **tên host trong inventory** (ở đây `web01`), không mặc nhiên lấy địa chỉ IP trong `ansible_host` làm định danh. Nếu đặt alias khác địa chỉ DNS/IP, cần dùng alias đó.

`--host` cho biết giá trị các biến Ansible tổng hợp tại ngữ cảnh inventory. Nó đặc biệt hữu ích khi biến được khai báo nhiều nơi:

```text
all.vars                    ansible_port = 22
      |
      +-- production.vars   environment = production
               |
               +-- web.vars (neu co)
                        |
                        +-- web01         ansible_port = 2222
                                      -> ket qua cua --host: 2222
```

Các biến host có mức ưu tiên cao hơn biến nhóm trong inventory. Ngoài ra, khi một host thuộc nhiều nhóm có giá trị trùng tên, thứ tự gộp phụ thuộc quan hệ cha–con và các quy tắc ưu tiên inventory. Nếu không thấy giá trị mong đợi, hãy xem cả `--graph --vars` và `--host`.

### Giá trị chưa xuất hiện có nghĩa là gì?

Nếu `--host web01` không in `ansible_host`, Ansible thường dùng tên inventory `web01` để kết nối theo cấu hình plugin; biến không nhất thiết phải được đặt tường minh. Tương tự, nếu không thấy `ansible_port` thì SSH thường dùng cổng 22; nếu không thấy `ansible_user`, tài khoản phụ thuộc cấu hình/connection plugin.

Không nên kết luận tài khoản hoặc cổng sẽ là một giá trị cố định cho **mọi** connection plugin. Máy Windows qua WinRM hoặc thiết bị mạng có quy tắc và phụ thuộc khác với Linux qua SSH.

### `--host` không giống `hostvars` trong một play đang chạy

Trong playbook, `hostvars` có thể chứa các biến từ play, các facts đã thu thập và thông tin phát sinh trong quá trình thực thi. `ansible-inventory --host` không có toàn bộ ngữ cảnh đó: nó chỉ trình bày những gì quá trình nạp inventory có thể xác định. Dùng nó để rà soát **đích và biến inventory**, sau đó dùng các công cụ của playbook khi cần kiểm tra logic thực thi.

## 6. Kết hợp ba lệnh để kiểm tra trước khi triển khai

Một quy trình đơn giản nhưng có ích trước khi thay đổi cấu hình hàng loạt:

1. **Xác nhận nguồn inventory** đang trỏ tới dev, staging hay production theo dự định.
2. **Kiểm tra cấu trúc** bằng `--graph` để biết các host nằm trong đúng nhóm.
3. **Kiểm tra toàn bộ dữ liệu đã gộp** bằng `--list`, nhất là khi inventory được sinh động.
4. **Kiểm tra vài host tiêu biểu** bằng `--host` để đối chiếu IP/DNS, user, port và biến môi trường.
5. **Kiểm tra phạm vi tác động thực tế** bằng `ansible-playbook --list-hosts` trước khi bắt đầu một playbook quan trọng.

Ví dụ các lệnh:

```bash
ansible-inventory -i inventory.yml --graph

ansible-inventory -i inventory.yml --list

ansible-inventory -i inventory.yml --host web01

ansible-playbook -i inventory.yml deploy.yml --list-hosts
```

Lệnh `ansible-playbook ... --list-hosts` xác định những host **được chọn bởi playbook cụ thể** (và các điều kiện giới hạn liên quan), trong khi `ansible-inventory --graph` cho biết nhóm và host trong inventory nói chung. Hai góc nhìn bổ sung cho nhau.

Sau khi xác nhận cấu hình inventory, nếu muốn kiểm tra kết nối thực sự với host Linux đang tồn tại:

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping
```

Chỉ thực hiện thử kết nối khi đang dùng IP/DNS thật và có quyền truy cập. Module `ansible.builtin.ping` thực thi qua kết nối của Ansible; nó khác với ICMP ping. Tiếp theo có thể dùng `ansible-playbook --syntax-check` và `--check --diff` cho các bước kiểm tra playbook phù hợp, nhưng những bước này không thay thế việc xác nhận inventory.

## 7. Khi inventory nằm ở thư mục hoặc được sinh động

Ở dự án lớn, inventory thường được tổ chức như sau:

```text
inventory/
  production/
    hosts.yml
    group_vars/
      all.yml
      web.yml
    host_vars/
      web01.yml
  staging/
    hosts.yml
    group_vars/
      all.yml
```

Ví dụ:

```bash
ansible-inventory -i inventory/production/hosts.yml --graph

ansible-inventory -i inventory/production/hosts.yml --host web01
```

Biến trong `group_vars/` và `host_vars/` nằm cạnh inventory được Ansible nạp thông qua vars plugin phù hợp. Tên file biến nhóm phải khớp tên nhóm; tên file biến host phải khớp alias trong inventory. Khi thực thi một playbook, Ansible còn có thể tìm các file biến tương ứng ở vị trí liên quan đến playbook. Nếu lệnh `ansible-inventory` chạy ngoài thư mục dự án và bạn cần ngữ cảnh đường dẫn của playbook, có thể truyền `--playbook-dir`:

```bash
ansible-inventory \
  --playbook-dir ./automation \
  -i inventory/production/hosts.yml \
  --host web01
```

Giá trị `./automation` chỉ là ví dụ cho thư mục playbook thực tế; không phải lúc nào cũng cần tùy chọn này.

### Nhiều inventory sources

Ansible cho phép truyền `-i` nhiều lần:

```bash
ansible-inventory \
  -i inventory/base.yml \
  -i inventory/overrides.yml \
  --list
```

Ansible nạp các nguồn theo thứ tự được chỉ định. Cùng một tên host ở hai nguồn là **một host logic** với dữ liệu có thể được gộp/ghi đè, không nhất thiết là hai máy tách biệt. Vì vậy, khi giá trị kết nối khác với dự kiến, cần kiểm tra cả danh sách nguồn và thứ tự nạp.

Bạn có thể chuyển cả thư mục chứa nhiều nguồn làm đối số `-i`, nhưng cần biết quy tắc plugin, định dạng file và cách Ansible lựa chọn/đọc nguồn. Hãy dùng `--graph` và `--host` sau mỗi thay đổi cấu trúc inventory để kiểm tra kết quả.

### Inventory động và cache

Inventory động có thể lấy host từ API cloud, hệ thống quản lý máy ảo hoặc CMDB. Ba lệnh `--list`, `--graph` và `--host` vẫn là công cụ quan sát nội dung Ansible đã nạp, nhưng việc nạp inventory động có thể phụ thuộc:

- Credential và quyền gọi API.
- Collection/inventory plugin đã cài trong runtime.
- Cấu hình bộ lọc tài nguyên, vùng, tag hoặc nhóm.
- Cơ chế cache và thời điểm dữ liệu được làm mới.

Nếu host mới trên cloud chưa xuất hiện, kiểm tra cấu hình plugin và cache trước khi kết luận server không tồn tại. Tùy chọn `--flush-cache` có thể yêu cầu làm sạch cache liên quan, nhưng cách cache hoạt động còn phụ thuộc plugin và cấu hình; không nên chạy bừa trong hệ thống dùng chung nếu chưa hiểu ảnh hưởng.

## 8. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `--graph` chỉ thấy `all`/`ungrouped`, không thấy nhóm mong đợi | Sai file ở `-i`, file inventory không được parse hoặc plugin chưa được nạp | Xác nhận đường dẫn, kiểm tra cảnh báo và chạy `ansible-inventory -i ... --graph -vvv` |
| Có nhóm `web` nhưng thiếu `web02` | Host chưa được khai báo, nằm ở source khác hoặc bộ lọc dynamic inventory bỏ sót | Dùng `--list`, kiểm tra `web.hosts` và nguồn dữ liệu gốc |
| `--host web01` trả giá trị IP/cổng không mong đợi | Trùng khai báo ở host/group, nhiều inventory sources, `host_vars` hoặc plugin gán giá trị khác | Đối chiếu `--graph --vars`, `--host`, thứ tự nguồn và thư mục biến |
| `--host` không thấy biến từ `group_vars` | Sai tên file nhóm, đặt sai thư mục hoặc khác ngữ cảnh đường dẫn playbook | Kiểm tra đường dẫn của inventory, tên nhóm, và cân nhắc `--playbook-dir` |
| `--list` xuất JSON dài, khó đọc | Inventory lớn hoặc nhiều hostvars | Dùng `--host` với host tiêu biểu, `--graph` để xem cấu trúc; dùng `--yaml` nếu cần đọc thủ công |
| `--graph --vars` làm xuất hiện mật khẩu/token trong log | Đang in các biến nhạy cảm từ inventory | Dừng chia sẻ log; bảo vệ nội dung qua Vault/credential store; tránh dump công khai |
| Inventory đúng nhưng SSH báo `UNREACHABLE` | Lỗi DNS, mạng, firewall, user, key hoặc SSH port | Dùng `--host` để kiểm tra thông số, sau đó kiểm tra SSH và `ansible.builtin.ping` |
| Inventory động có host cũ hoặc thiếu host mới | Cache, filter hoặc credential/API không phù hợp | Kiểm tra plugin, làm mới dữ liệu đúng quy trình và đọc lại `--list` |

**Một lỗi đặc biệt cần chú ý:** nếu không nạp được file, Ansible có thể hiển thị cảnh báo và quay về inventory trống/localhost ngầm định trong một số trường hợp. Vì thế, không chỉ nhìn mã thoát của lệnh; hãy **đọc cảnh báo, kiểm tra tên nhóm/host cụ thể và xác nhận số lượng host đúng kỳ vọng**.

### Ưu tiên kiểm tra theo câu hỏi

- “Ansible có nhận đúng ba máy production?” → `--graph` rồi `--list`.
- “Vì sao `web01` dùng SSH cổng 22 thay vì 2222?” → `--host web01`, tiếp theo `--graph --vars` và các file biến.
- “Có đúng mọi server DB nằm trong nhóm `db`?” → `--graph db`.
- “Inventory cloud có trả đủ host sau khi đổi tag?” → `--list`, kiểm tra cấu hình plugin và dữ liệu nguồn.
- “Playbook này sẽ tác động máy nào?” → kiểm tra inventory bằng `--graph` và dùng thêm `ansible-playbook --list-hosts`.

## 9. Thực hành và câu hỏi tự kiểm tra

### Bài tập 1: đọc cấu trúc nhóm

Từ file `inventory.yml` ở mục 2, không chạy lệnh, hãy dự đoán:

1. Nhóm `production` có những host nào?
2. Nhóm `web` có những host nào?
3. `web01` và `db01` dùng tài khoản/cổng kết nối nào?

Sau đó chạy:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
ansible-inventory -i inventory.yml --host db01
```

**Đối chiếu:** `production` gồm ba host; `web` gồm `web01` và `web02`; `web01` là `deploy:2222`; `db01` là `dba:22`.

### Bài tập 2: thay đổi nhóm và quan sát biến kế thừa

Thêm `web03` vào nhóm `web`:

```yaml
web03:
  ansible_host: 192.0.2.13
```

Đoạn trên phải đặt dưới khóa `hosts` của nhóm `web` trong inventory mẫu. Dùng `--graph` để xác minh host mới xuất hiện, rồi dùng `--host web03` để xác nhận nó kế thừa `ansible_user: deploy`, `ansible_port: 22`, `ansible_connection: ssh` và `environment: production`.

Nếu sau đó thêm `ansible_port: 2200` vào `web03`, kiểm tra lại bằng `--host web03`. Giá trị host 2200 sẽ ghi đè giá trị cổng từ `all.vars`.

### Bài tập 3: chọn công cụ phù hợp

| Yêu cầu | Công cụ nên dùng |
| --- | --- |
| Xuất toàn bộ nhóm, hosts và biến host ra JSON | `--list` |
| Xem cấu trúc nhóm và quan hệ cha–con | `--graph` |
| Chỉ xem biến hiệu lực của `db01` | `--host db01` |
| Xem biến hiển thị cùng cây nhóm | `--graph --vars` |
| Xác nhận host được chọn bởi một playbook | `ansible-playbook --list-hosts` |

### Câu hỏi suy luận

**1. `ansible-inventory --list` thành công có đồng nghĩa mọi máy truy cập SSH được không?**  
Không. Lệnh chỉ đọc inventory. Kiểm tra SSH hoặc `ansible.builtin.ping` là bước riêng khi có hạ tầng thực.

**2. Vì sao `db01` nhận `environment: production` dù không khai báo trực tiếp ở host?**  
Vì host thuộc nhóm con `db`, mà `db` thuộc nhóm cha `production` có biến `environment`.

**3. Vì sao cần dùng `--host` sau khi sửa `group_vars` hoặc `host_vars`?**  
Để xác minh các biến sau khi Ansible gộp theo thứ tự ưu tiên, tránh giả định rằng khai báo mới đã có hiệu lực.

**4. Nếu `--graph` hiển thị `web01` ở hai nhóm thì playbook luôn chạy hai lần trên `web01`?**  
Không. Một host logic có thể thuộc nhiều nhóm; số lần thực thi còn phụ thuộc các play và task cụ thể, không đơn thuần theo số nhánh xuất hiện.

**5. Khi có ba inventory sources, vì sao nên luôn chỉ định `-i` rõ ràng?**  
Để biết chính xác tập host và thứ tự nguồn được nạp, từ đó tránh gộp biến nhầm môi trường.

## Tài liệu chính thức

- [CLI `ansible-inventory` — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): tham số `--list`, `--host`, `--graph`, `--vars`, `--yaml`, `--playbook-dir`.
- [How to build your inventory — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): nhóm, host, nguồn inventory, thứ tự nạp và biến.
- [Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): inventory plugins và nguồn động.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): thứ tự ưu tiên config, command-line options và variables.
- [How to build your inventory: organizing host and group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html#organizing-host-and-group-variables): cách dùng `group_vars` và `host_vars`.
