# Xử lý host trùng tên, nguồn lỗi và phạm vi phát hiện ngoài dự kiến

## 1. Mục tiêu và bối cảnh

Trong Ansible, **inventory động (dynamic inventory)** cho phép lấy danh sách máy, nhóm và biến từ cloud API, CMDB, hệ thống ảo hóa hoặc dịch vụ quản lý tài sản. Các máy mới có thể xuất hiện và máy bị hủy có thể biến mất mà không cần sửa một danh sách host tĩnh. Khả năng đó rất hữu ích khi dùng inventory, kết nối, playbook, roles và collections để tự động hóa cấu hình hạ tầng nhiều máy nhất quán.

Tuy nhiên, inventory động cũng làm tăng rủi ro chọn sai máy. Một lần đồng bộ có thể hợp nhất hai máy khác nhau thành cùng một host, chỉ nhận được một phần dữ liệu do lỗi API, hoặc tìm thấy những máy ngoài môi trường mong muốn. Nếu playbook có `hosts: all` và quyền thay đổi đủ rộng, sai sót có thể lan ra cả hạ tầng.

Sau bài này, bạn có thể:

1. Phân biệt **trùng alias**, **trùng máy thật dưới hai alias**, và **một host thuộc nhiều nhóm**.
2. Giải thích cách Ansible hợp nhất nhiều inventory source, thứ tự nạp nguồn và xung đột biến như `ansible_host`.
3. Nhận diện lỗi **không parse được inventory**, lỗi truy cập API, kết quả rỗng và dữ liệu cache cũ.
4. Thiết kế giới hạn **phạm vi phát hiện** từ chính plugin/API, sau đó tiếp tục giới hạn tập host thực thi bằng host pattern và `--limit`.
5. Xây dựng kiểm tra trước khi chạy để phát hiện nguồn bị thiếu, host ngoài dự kiến, số máy tăng bất thường và biến kết nối bị ghi đè.

> **Nguyên tắc vận hành:** phải xác minh **Ansible đã phát hiện những gì** trước khi quyết định **Ansible sẽ tác động những gì**. `ansible-inventory` quan sát kết quả nạp nguồn; `--list-hosts` xác minh tập đích theo pattern; hai bước giải quyết hai rủi ro khác nhau.

## 2. Đường đi của dữ liệu và ba điểm có thể hỏng

```mermaid
flowchart TD
    A["Cloud API / CMDB / inventory script"] --> B["Inventory plugin đọc nguồn"]
    C["Nguồn tĩnh / inventory bổ sung"] --> D["Hợp nhất tên host, nhóm và biến"]
    B --> D
    B -. "Lỗi API / thiếu quyền / cache cũ" .-> E["Tập host thiếu hoặc cũ"]
    D -. "Tên host trùng nhau" .-> F["Biến hoặc ansible_host bị ghi đè"]
    D --> G["Tập inventory hợp nhất"]
    G -. "Bộ lọc quá rộng" .-> H["Host ngoài phạm vi mong muốn"]
    G --> I["hosts: pattern + --limit"]
    I --> J["Playbook chạy trên tập host cuối cùng"]
```

| Rủi ro | Tín hiệu thường gặp | Hậu quả tiềm ẩn |
| --- | --- | --- |
| **Va chạm danh tính** | Hai nguồn trả cùng `inventory_hostname` nhưng `ansible_host` khác nhau | Biến bị hợp nhất; Ansible có thể kết nối nhầm máy |
| **Một máy được khai báo nhiều alias** | Hai `inventory_hostname` khác nhau nhưng cùng instance ID hoặc endpoint | Một máy có thể bị chọn và tác động nhiều lần |
| **Lỗi nguồn** | `Unable to parse ...`, HTTP 403/timeout, kết quả rỗng hoặc thiếu nhóm | Chạy trên tập host không đầy đủ; có thể bỏ sót kiểm tra hoặc bỏ qua một phần đợt cập nhật |
| **Phát hiện quá rộng** | Số lượng host tăng đột biến; lẫn prod/staging, account/region ngoài phạm vi | Tác vụ được nhắm vào máy không thuộc phạm vi thay đổi |
| **Cache cũ** | Host đã bị hủy vẫn xuất hiện, host mới chưa có | Kết nối lỗi hoặc chạy trên dữ liệu trạng thái cũ |

Với inventory động, **tải thành công** chưa chứng minh rằng danh sách host **đúng và đủ**. Cần kiểm tra cấu trúc và chính sách phạm vi sau bước tải.

## 3. Hiểu chính xác “trùng host”

Ansible dùng **`inventory_hostname`** làm định danh logic cho host. Biến **`ansible_host`** chỉ địa chỉ hoặc tên DNS dùng để kết nối; hai giá trị này có thể khác nhau.

Có ba tình huống dễ nhầm:

| Tình huống | Ví dụ | Kết quả/ý nghĩa |
| --- | --- | --- |
| **Cùng alias trong hai nguồn** | Cloud và CMDB cùng định nghĩa `app01` | Ansible thường xem đó là **một host logic** và hợp nhất quan hệ nhóm/biến, nên có nguy cơ ghi đè endpoint |
| **Hai alias cho cùng một máy thật** | `aws_i-01` và `legacy_app01` đều trỏ instance ID `i-01` | Ansible có thể xem là **hai host logic**, dù thực tế là một máy; cùng đích có thể bị tác động hai lần |
| **Một alias ở nhiều nhóm** | `app01` thuộc `web`, `prod`, `zone_east` | **Bình thường**; một host có thể thuộc nhiều nhóm để phục vụ chọn pattern và chia sẻ biến |

**Không có cơ chế tự động suy ra hai alias là cùng máy vật lý chỉ từ địa chỉ IP hoặc các tag.** Trong hệ thống dùng nhiều nguồn, hãy xác định tiêu chí định danh ổn định theo nhà cung cấp (instance ID + account/region, VM UUID + platform/tenant, asset ID trong CMDB), rồi dùng nó để phát hiện trùng lặp.

Một địa chỉ IP cũng **không luôn là định danh ổn định**: IP riêng có thể lặp giữa hai VPC, bị tái sử dụng hoặc thay đổi sau khi máy khởi tạo lại.

### Cách Ansible hợp nhất nhiều nguồn inventory

Ansible có thể nhận **nhiều `-i`** hoặc một thư mục chứa nhiều inventory sources (YAML/INI/plugin/script). Một tên host được khai báo ở nhiều nguồn thường trở thành **một host logic** với các nhóm và biến từ các nguồn đó.

Các quy tắc quan trọng:

- Trong **các nguồn inventory ở cùng mức**, khi cùng một biến được định nghĩa nhiều lần, định nghĩa từ nguồn **được nạp sau** có thể ghi đè định nghĩa trước. Với nhiều `-i`, thứ tự các tham số quyết định thứ tự nạp; trong một thư mục, file được nạp theo tên theo thứ tự chữ cái.
- Việc tính **biến hiệu lực** còn chịu hệ thống độ ưu tiên chung của Ansible: biến của host thường ưu tiên hơn biến của nhóm, biến play/task/extra vars có thể ưu tiên hơn inventory vars. Vì vậy không nên hiểu “nguồn cuối thắng” là quy tắc cho **mọi** loại biến trong Ansible.
- Mặc định, nhiều biến dạng dictionary cũng bị **ghi đè giá trị** theo quy tắc hợp nhất, không tự động deep-merge như bạn mong muốn.
- Cùng một alias được nhiều nhóm tham chiếu **không phải** là một lượt chạy tác vụ riêng cho mỗi nhóm.

## 4. Lab kiểm chứng xung đột tên bằng hai nguồn YAML

Bài lab này tái hiện **hành vi hợp nhất xảy ra với nhiều dynamic inventory sources** bằng hai nguồn YAML tĩnh. Nó **không cần tài khoản cloud, SSH hay máy thật**. Bạn có thể dùng các lệnh chỉ đọc `ansible-inventory` và `--list-hosts` để xác minh kết quả.

Tạo thư mục `lab` rồi lưu hai file sau (các IP thuộc dải tài liệu RFC 5737, không dùng để kết nối thật).

**File `lab/01-cloud.yml`:**

```yaml
all:
  children:
    cloud:
      hosts:
        app01:
          ansible_host: 192.0.2.11
          origin: cloud
          env: prod
        worker02:
          ansible_host: 192.0.2.12
          origin: cloud
          env: prod
```

**File `lab/02-cmdb.yml`:**

```yaml
all:
  children:
    cmdb:
      hosts:
        app01:
          ansible_host: 198.51.100.21
          origin: cmdb
          owner: platform
        db01:
          ansible_host: 198.51.100.22
          origin: cmdb
          env: staging
```

Hai nguồn đều có `app01` nhưng chỉ đến **hai endpoint khác nhau**. Giả sử cloud và CMDB đang cùng nói về một ứng dụng nhưng dữ liệu chưa đồng bộ; không thể tự đoán endpoint nào đúng.

### 4.1. Đọc từng nguồn

```bash
ansible-inventory -i lab/01-cloud.yml --graph
ansible-inventory -i lab/02-cmdb.yml --graph

ansible-inventory -i lab/01-cloud.yml --host app01
ansible-inventory -i lab/02-cmdb.yml --host app01
```

Kỳ vọng:

| Nguồn được đọc riêng | `app01.ansible_host` | `app01.origin` |
| --- | --- | --- |
| `01-cloud.yml` | `192.0.2.11` | `cloud` |
| `02-cmdb.yml` | `198.51.100.21` | `cmdb` |

Đây là dấu hiệu **va chạm alias**: cùng một tên logic trong khi địa chỉ kết nối khác nhau.

### 4.2. Nạp cả hai nguồn, đổi thứ tự `-i`

```bash
# Cloud trước, CMDB sau
ansible-inventory -i lab/01-cloud.yml -i lab/02-cmdb.yml --host app01

# CMDB trước, Cloud sau
ansible-inventory -i lab/02-cmdb.yml -i lab/01-cloud.yml --host app01
```

Với các biến host-level giống nhau ở hai ví dụ, bạn sẽ thấy:

| Thứ tự nguồn | `ansible_host` cuối cùng | `origin` cuối cùng | Biến khác |
| --- | --- | --- | --- |
| Cloud → CMDB | `198.51.100.21` | `cmdb` | `env: prod`, `owner: platform` |
| CMDB → Cloud | `192.0.2.11` | `cloud` | `env: prod`, `owner: platform` |

Lý do: tên `app01` trùng, biến `ansible_host` và `origin` được khai báo ở cả hai nguồn ở **cùng mức host**; nguồn đến sau ghi đè. Biến chỉ có ở một nguồn như `owner` vẫn có thể được giữ lại trong kết quả hợp nhất.

Mở rộng kiểm tra:

```bash
ansible-inventory -i lab/01-cloud.yml -i lab/02-cmdb.yml --graph
ansible -i lab/01-cloud.yml -i lab/02-cmdb.yml all --list-hosts
```

Tập hợp cuối có **3 host logic**: `app01`, `worker02`, `db01`. `app01` thuộc cả `cloud` và `cmdb`; không có một bản `app01` riêng cho từng nguồn.

**Nguy hiểm thực tế:** một playbook `hosts: app01` chỉ định một alias, nhưng **địa chỉ kết nối có thể thay đổi theo thứ tự nạp nguồn**. Đây là lý do phải phát hiện va chạm trước khi chạy các tác vụ cấu hình.

### 4.3. Phòng ngừa va chạm

Nên thiết kế quy ước định danh theo nguồn và biên quản trị. Chẳng hạn:

```text
aws_111122223333_ap-southeast-1_i-0a1b...
vsphere_dc1_vm-6f91...
cmdb_asset-00842
```

Các chuỗi trên là **ví dụ quy ước**, cần điều chỉnh cho hệ thống thật. Mục đích là bảo đảm hai tài nguyên khác nhau không vô tình nhận cùng alias trong một inventory tổng hợp. Địa chỉ thực thi vẫn nên đặt trong `ansible_host` và được xác nhận độc lập.

Nếu cần ánh xạ nhiều nguồn về **cùng một máy đã xác nhận**, hãy chỉ định một nguồn có thẩm quyền cho định danh/endpoint, còn các nguồn phụ bổ sung metadata có kiểm soát. Không để giá trị `ansible_host` của nguồn phụ tự ghi đè endpoint chính.

## 5. Phân biệt thêm: một máy xuất hiện qua nhiều alias

Hãy hình dung hai inventory sources tạo:

```text
aws_i-0a1b        -> ansible_host=10.2.0.15 -> cloud instance i-0a1b
cmdb_web_front    -> ansible_host=10.2.0.15 -> cloud instance i-0a1b
```

Vì `aws_i-0a1b` khác `cmdb_web_front`, Ansible xem là **hai host logic**. Một playbook chạy `hosts: all` có thể thực hiện task ở **cùng một máy hai lần**, làm tăng rủi ro đối với các thao tác không idempotent (khởi động lại dịch vụ, thao tác queue, kích hoạt migration).

Cách phát hiện:

1. Thu thập cặp **`inventory_hostname` → định danh hạ tầng ổn định** (cloud instance ID, UUID, asset ID). Đừng chỉ dựa vào IP.
2. Đối chiếu những định danh hạ tầng xuất hiện với **nhiều alias** và những alias xuất hiện với **nhiều định danh/endpoint**.
3. Tổ chức một phép ánh xạ tên thống nhất hoặc loại nguồn trùng khỏi phạm vi của job; kiểm tra lại `ansible-inventory --list`.
4. Xác minh không còn alias phụ trong tập đích bằng `ansible --list-hosts` trước khi chạy.

Một lựa chọn của plugin `amazon.aws.aws_ec2` mang tên `allow_duplicated_hosts` chỉ điều khiển việc **trả nhiều tên cho cùng instance theo danh sách `hostnames` của plugin đó**. Để mặc định `false` thường hợp lý, nhưng **không phải** bộ phát hiện trùng lặp toàn cục giữa nhiều tài khoản, nhiều plugin hoặc nhiều inventory source.

## 6. Nguồn inventory lỗi: cảnh báo không phải lúc nào cũng chặn chạy

Một lỗi nguy hiểm là nguồn A bị hỏng nhưng nguồn B vẫn nạp được, rồi job tiếp tục với một phần inventory.

Các dạng lỗi cần phân biệt:

| Dạng lỗi | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **Không parse được source** | `Unable to parse ... as an inventory source` | Kiểm tra tên file, YAML/JSON, phần `plugin:`, collection đã cài, định dạng và inventory plugin đã bật |
| **Không xác thực được API** | Credential expired, access denied, HTTP 401/403 | Kiểm tra đúng danh tính/role, quyền read-only cần thiết và vùng/account đang dùng |
| **API timeout/rate limit** | Request timeout, throttling, lỗi truy cập endpoint | Kiểm tra mạng/DNS, quota API, chính sách retry và cache của plugin |
| **Đọc được nhưng không có host** | `ansible-inventory --list` không có host mong muốn | Kiểm tra `regions`, bộ lọc, tag bị thiếu/đổi tên, account/profile và trạng thái máy |
| **Kết quả thiếu một phần** | Host count thấp bất thường dù lệnh trả kết quả | Kiểm tra quyền từng region, phân trang API theo plugin, cảnh báo và snapshot gần nhất |
| **Cache cũ** | Host vừa thêm chưa xuất hiện hoặc máy đã xóa vẫn còn | Xác định cache plugin/TTL, làm mới có kiểm soát rồi so sánh với nguồn gốc |
| **Script inventory lỗi** | Exit code khác 0 hoặc JSON output không hợp lệ | Chạy script theo tài liệu, kiểm tra interpreter, quyền thực thi và đầu ra `--list` |

Tài liệu Ansible nêu rõ một số tình huống **source không parse được chỉ phát ra warning theo cấu hình mặc định**. Khi nhiều nguồn được nạp, một nguồn khác thành công có thể khiến job vẫn có tập host để chạy. Đừng coi “Ansible không dừng” là “đã nạp đủ nguồn”.

### 6.1. Bắt buộc thất bại nếu có source không parse được

Khi dùng nhiều inventory source trong CI hoặc production, có thể bật cấu hình:

```ini
# ansible.cfg
[inventory]
any_unparsed_is_failed = true
unparsed_is_failed = true
```

Ý nghĩa của từng lựa chọn:

- `any_unparsed_is_failed = true`: **bất kỳ source nào không thể parse bằng các plugin khả dụng** đều làm lượt chạy lỗi, kể cả khi nguồn khác vẫn nạp thành công.
- `unparsed_is_failed = true`: làm lỗi lượt chạy nếu **không một source nào** parse thành công. Mức này **không đủ** để phát hiện trường hợp một trong nhiều nguồn bị hỏng.

Có thể bật cờ tương đương cho **một lần kiểm tra** mà không cần sửa `ansible.cfg`:

```bash
ANSIBLE_INVENTORY_ANY_UNPARSED_IS_FAILED=True \
  ansible-inventory -i lab/01-cloud.yml -i lab/02-cmdb.yml --list
```

Các cấu hình này chỉ giúp bắt nguồn **không parse được**. Nếu API trả tập host **rỗng hợp lệ** hoặc **trả thiếu host nhưng không báo lỗi**, bạn vẫn cần kiểm tra số lượng và phạm vi theo quy tắc riêng.

### 6.2. Đọc cảnh báo và log đúng cách

```bash
# Quan sát toàn bộ inventory đã nạp
ansible-inventory -i <inventory-source> --graph

# Xem thêm thông tin plugin nào được thử và tại sao thất bại
ansible-inventory -i <inventory-source> --list -vvv

# Xem plugin/config hiện có của Ansible
ansible --version
ansible-doc -t inventory -l
ansible-config dump --only-changed
```

Thay `<inventory-source>` bằng đường dẫn thực tế trước khi chạy. `-vvv` có thể tiết lộ endpoint, metadata hạ tầng và đường dẫn nhạy cảm; giới hạn quyền đọc log và không đưa secret vào output.

**Chú ý:** nếu không có inventory hợp lệ, Ansible có thể cảnh báo sẽ dùng implicit localhost; implicit localhost **không tương đương** danh sách host dự kiến và không tự thuộc pattern `all` như một host đã khai báo. Không chấp nhận một job production chỉ có localhost do nguồn inventory bị lỗi.

## 7. Phạm vi phát hiện ngoài dự kiến bắt nguồn từ đâu?

**Discovery scope** là phạm vi tài nguyên mà plugin/API truy vấn và đưa vào inventory: account, region, project, subscription, cluster, tenant, trạng thái máy và tag. **Execution scope** là tập host cuối cùng sau `hosts:`, host pattern và `--limit`.

Hai phạm vi độc lập về chức năng:

```text
Cloud API / CMDB
  └─ scope của identity + account/region/project
      └─ filter phía inventory plugin
          └─ inventory host + groups + hostvars
              └─ hosts: + --limit
                  └─ tác vụ thực thi
```

Ví dụ, một plugin gọi API trên **nhiều account hoặc region** có thể phát hiện cả máy ngoài dự án. Sau đó `--limit 'prod'` chỉ giới hạn **tác vụ** đến những host được gắn nhóm `prod` trong inventory hợp nhất; nó **không hoàn tác** việc plugin đã đọc dữ liệu từ các vùng ngoài phạm vi.

| Nguyên nhân | Dấu hiệu | Cách giới hạn tại nguồn |
| --- | --- | --- |
| Không khai báo rõ region | Inventory đột nhiên có máy ở nhiều vùng | Liệt kê **chính xác** các regions được phép, tránh default quá rộng |
| Credential dùng role có quyền rộng | Phát hiện thêm account/project ngoài dự án | Dùng identity/role chỉ có quyền đọc phạm vi được giao |
| Bộ lọc tag thiếu hoặc quá chung | Tất cả VM đang chạy được đưa vào, kể cả staging | Filter theo môi trường, ứng dụng, nhãn quản lý automation và trạng thái |
| Tag thiếu/viết sai | Host cần thiết biến mất hoặc lọt nhầm nhóm | Chuẩn hóa tag, kiểm tra nguồn gốc giá trị và nhóm sinh ra |
| Nguồn static được ghép thêm | Host ngoài cloud scope xuất hiện khi chỉ định thư mục inventory | Rà soát toàn bộ sources được nạp và thứ tự file |
| Cache giữ dữ liệu cũ | Phát hiện host không còn tồn tại | Dùng TTL phù hợp và làm mới khi cần |
| Nhầm group sinh bởi `keyed_groups` | Pattern như `env_prod` có tập host không dự kiến | Kiểm tra giá trị tag và tên nhóm thực tế bằng `--graph` |

**Nguyên tắc:** ưu tiên **allowlist**: khai báo rõ project/account/region, role/permission và tag cần có. `--limit` là lớp kiểm soát **sau** khi phát hiện, không thay thế việc khóa phạm vi truy vấn.

## 8. Ví dụ với plugin `amazon.aws.aws_ec2`

Đây là ví dụ cấu hình có chủ đích để chỉ tìm EC2 instances **đang chạy**, ở **một region**, có tag `Environment=prod` và `ManagedBy=ansible`. Hãy thay region/tag/role bằng giá trị thật của tổ chức.

Plugin này thuộc collection **`amazon.aws`**, không nằm trong `ansible-core`. Nó chạy trên control node và cần AWS SDK cùng quyền API tương ứng.

**File `inventory/prod.aws_ec2.yml`:**

```yaml
plugin: amazon.aws.aws_ec2

# Chỉ quét đúng vùng được phê duyệt
regions:
  - ap-southeast-1

# Mọi điều kiện sau phải khớp với instance
filters:
  instance-state-name: running
  tag:Environment: prod
  tag:ManagedBy: ansible

# Ưu tiên danh tính ổn định thay vì tag Name trùng nhau
hostnames:
  - instance-id

# Địa chỉ SSH tách riêng khỏi inventory_hostname
compose:
  ansible_host: private_ip_address

# Nhóm sinh từ metadata thực tế
keyed_groups:
  - prefix: env
    key: ec2_tags.Environment
  - prefix: app
    key: ec2_tags.Application

# Không tự bỏ qua lỗi API Forbidden
strict_permissions: true

# Lab/troubleshooting: bỏ cache inventory để kiểm tra nguồn hiện tại
cache: false

# Một instance không cần xuất hiện dưới nhiều alias trong cùng plugin
allow_duplicated_hosts: false
```

**Những ràng buộc của ví dụ:**

- `regions` cố định phạm vi quét; tránh để danh sách rỗng nếu plugin mặc định quét nhiều vùng.
- `filters` chỉ đưa vào các instances thỏa những điều kiện được khai báo; muốn loại các instance cụ thể, plugin còn hỗ trợ `exclude_filters` với mức ưu tiên cao hơn `filters`/`include_filters`. Kiểm tra cú pháp plugin và phiên bản collection đang dùng.
- `hostnames: [instance-id]` ưu tiên dùng ID instance làm alias trong phạm vi plugin; **instance ID một mình chưa phải khóa toàn cục** nếu hợp nhất nhiều account/region/provider. Với hạ tầng nhiều account cần thêm namespace hoặc quy tắc kiểm chứng tính duy nhất.
- `compose.ansible_host` đặt địa chỉ kết nối; nếu dùng mạng riêng, control node phải thực sự truy cập được `private_ip_address` qua VPN/VPC hoặc runner phù hợp.
- `keyed_groups` tạo tên nhóm theo giá trị tag. Tên nhóm có thể được chuẩn hóa ký tự; phải xem `--graph` để biết tên **thực tế**, không giả định tên nhóm từ đầu.
- `strict_permissions: true` giữ việc gặp HTTP 403 thành **lỗi** thay vì lặng lẽ bỏ qua những vùng bị từ chối. Nó không tự phát hiện API trả thiếu host trong một truy vấn thành công.
- `cache: false` phù hợp để điều tra; khi bật cache production, quy định TTL và cách làm mới. Cache giúp giảm yêu cầu API nhưng có nguy cơ làm cũ tập host.

**Không** ghi AWS access key/secret trong file YAML học tập, repo hay log. Cấp quyền qua IAM role/credential chain, khóa quyền chỉ đọc tài nguyên cần thiết. Thông tin về tag, instance IP, account và asset ID cũng có thể là dữ liệu nội bộ cần bảo vệ.

### Kiểm tra inventory nguồn AWS trước khi sử dụng

Khi đã cài `amazon.aws` và các dependencies theo tài liệu plugin, cùng credentials phù hợp:

```bash
ansible-galaxy collection list amazon.aws

# Chỉ đọc inventory; sẽ truy cập cloud API để discovery
ansible-inventory -i inventory/prod.aws_ec2.yml --graph
ansible-inventory -i inventory/prod.aws_ec2.yml --list

# Quan sát một alias có trong kết quả --graph
ansible-inventory -i inventory/prod.aws_ec2.yml --host <inventory-hostname>
```

Điền alias thực tế vào vị trí `<inventory-hostname>`. Các lệnh trên không chạy task lên managed nodes, nhưng **có thể thực hiện các yêu cầu API từ control node**; vì vậy vẫn cần xem xét phạm vi và quyền truy cập.

Với nhiều nguồn kết hợp, hãy kiểm tra **cả nguồn riêng lẻ** và **nguồn tổng hợp**. Phần khác biệt giữa hai kết quả cho biết nhóm/host/biến có được bổ sung ngoài dự kiến hay không.

## 9. Xây dựng preflight trước mỗi job

Một quy trình kiểm tra inventory phù hợp cho CI/CD, AWX hoặc Linux runner:

```mermaid
flowchart TD
    A["Bắt đầu job với identity và source đã chốt"] --> B{"Tất cả sources parse thành công?"}
    B -->|Không| X["STOP: sửa nguồn, không chạy playbook"]
    B -->|Có| C{"Host count và groups trong ngưỡng?"}
    C -->|Không| X
    C -->|Có| D{"Identity và endpoint không xung đột?"}
    D -->|Không| X
    D -->|Có| E{"Mọi host nằm đúng account/region/env/tag?"}
    E -->|Không| X
    E -->|Có| F["Kiểm tra hosts pattern + --limit"]
    F --> G{"Danh sách đích được duyệt?"}
    G -->|Không| X
    G -->|Có| H["Kiểm tra kết nối và check mode nếu hỗ trợ"]
    H --> I["Chạy playbook theo change window"]
```

### 9.1. Bộ kiểm tra tối thiểu, chỉ đọc

```bash
# Bật lỗi khi bất kỳ inventory source nào không parse được
ANSIBLE_INVENTORY_ANY_UNPARSED_IS_FAILED=True \
  ansible-inventory \
    -i inventory/prod.aws_ec2.yml \
    --list

# Soi nhóm, alias và các hosts được phát hiện
ansible-inventory -i inventory/prod.aws_ec2.yml --graph

# Xem tập host đích sau host pattern/giới hạn
ansible -i inventory/prod.aws_ec2.yml all --list-hosts

# Nếu đã biết tên nhóm sản sinh, kiểm tra đúng subset
ansible -i inventory/prod.aws_ec2.yml 'env_prod' --list-hosts
```

`env_prod` là **ví dụ** từ `keyed_groups`; dùng tên nhóm thực tế xuất hiện trong `--graph`. Trước khi chạy bất cứ tác vụ nào, đối chiếu **alias, số host, môi trường, account, vùng, tag, endpoint** với manifest/change request được duyệt.

### 9.2. Giám sát sai lệch tập host

Để tránh trường hợp plugin trả danh sách bất thường mà vẫn thành công, định nghĩa các bất biến trong pipeline:

| Bất biến | Ví dụ tiêu chí | Điều cần làm khi vi phạm |
| --- | --- | --- |
| **Số lượng** | Giữa 1 và 20 máy cho job triển khai một ứng dụng | Dừng job và đối chiếu số host kỳ trước / change request |
| **Phạm vi** | Tất cả host có `Environment=prod`, `ManagedBy=ansible`, region cho phép | Dừng; xem role/cloud filters/tagging |
| **Danh tính** | Không có hai alias dùng cùng instance UUID; một alias không map hai endpoint | Dừng; chuẩn hóa alias và nguồn có thẩm quyền |
| **Nguồn đầy đủ** | Mọi source được khai báo nạp thành công | Dừng ngay khi có lỗi parse/API bất thường |
| **Trường kết nối** | `ansible_host` không rỗng, nằm trên network đã định cho runner | Dừng; kiểm tra inventory và định tuyến |
| **Delta** | Thêm/xóa host phải phù hợp auto-scaling hoặc change request | Cần review nếu tỷ lệ thay đổi vượt ngưỡng |

Đây là **ví dụ chính sách kiểm soát**, không phải các ngưỡng chung bắt buộc của Ansible. Một cụm autoscaling có thể chấp nhận biến động lớn, trong khi cluster database production cần danh sách được phê duyệt chặt hơn.

Có thể xuất dữ liệu inventory để kiểm tra tự động:

```bash
ANSIBLE_INVENTORY_ANY_UNPARSED_IS_FAILED=True \
  ansible-inventory -i inventory/prod.aws_ec2.yml --list \
  > inventory-snapshot.json
```

**Lưu ý:** `inventory-snapshot.json` có thể chứa `hostvars`, IP, tag, đường dẫn và đôi khi dữ liệu nhạy cảm do cấu hình nguồn; lưu artifact ở vị trí có quyền hạn và chính sách lưu giữ phù hợp. Các phép so sánh snapshot nên loại bỏ giá trị cần che, nhưng không bỏ dữ liệu định danh phục vụ kiểm tra.

Không khuyến nghị chỉ xem code exit 0 hoặc chỉ xem `hosts: all`. Hãy thực sự kiểm tra **nội dung** tập host đã phát hiện.

### 9.3. Chụp nhanh inventory và thay đổi theo thời gian

Inventory động thường được lấy tại **thời điểm Ansible bắt đầu chạy**. Giữa lượt `--list-hosts` và lúc thực thi, autoscaling hoặc người quản trị có thể thêm máy, xóa máy, sửa tag. Vì vậy:

- Thực hiện preflight **sát với thời điểm chạy** trên cùng credentials, config, plugin versions và nguồn inventory mà job sẽ sử dụng.
- Nếu cần tập host cố định, dùng snapshot inventory đã xác minh hoặc công cụ orchestration giữ nguyên nguồn/phiên bản snapshot cho job; đánh đổi là snapshot có thể cũ nếu máy thay đổi.
- Ghi nhận source, identity, plugin/core version, timestamp, số host và các alias cuối cùng trong bản ghi job.
- Khi cần làm mới trong playbook, `meta: refresh_inventory` có thể yêu cầu Ansible nạp lại plugin; **không mặc định** rằng điều này tự mở rộng danh sách host của play đang chạy. Kiểm tra hành vi cụ thể trước khi sử dụng trong quy trình rollout.

## 10. Bảng xử lý sự cố theo triệu chứng

| Triệu chứng | Khả năng cao | Điều tra trước |
| --- | --- | --- |
| Cùng `app01` nhưng job đi đến IP khác hôm trước | Alias trùng trong nguồn khác; thứ tự nạp hoặc giá trị `ansible_host` đổi | `ansible-inventory --host app01` theo từng `-i`, xem `--list` tổng hợp |
| Số host ít hơn nhiều so với trước | Source lỗi một phần, tag/filter quá chặt, region/account sai hoặc cache | Kiểm tra log `-vvv`, `--graph`, tài khoản/region, quyền API, delta |
| Host thuộc staging xuất hiện trong nhóm prod | Dữ liệu tag sai, điều kiện nhóm sai hoặc inventory merge đưa thêm nhóm | Kiểm tra hostvars, `keyed_groups` và nguồn tag gốc |
| Host vừa xóa vẫn xuất hiện | Cache chưa hết TTL hoặc snapshot cũ | Xem cache plugin/TTL, làm mới kiểm soát |
| HTTP 403 nhưng danh sách vẫn có vài host | Có thể đã bỏ qua nguồn/region lỗi hoặc `strict_permissions` bị tắt | Đặt `strict_permissions: true` khi dùng AWS EC2; kiểm tra quyền nguồn |
| `Unable to parse ...` nhưng job vẫn chọn host | Nhiều nguồn, một nguồn lỗi chỉ cảnh báo | Dùng `any_unparsed_is_failed` và kiểm tra đủ tất cả sources |
| `--limit` đúng nhưng inventory vẫn chứa máy ngoài scope | `--limit` chỉ lọc tập chạy sau discovery | Thu hẹp role/account/regions/filters ngay tại inventory plugin |
| Cùng máy bị chạy task hai lần | Một tài nguyên có hai `inventory_hostname` khác nhau | So stable resource IDs, chuẩn hóa alias hoặc loại nguồn trùng |

## 11. Tình huống thực tế và câu hỏi vận dụng

### Tình huống A — Cloud và CMDB cùng trả `web01`

Cloud nói `web01 → 10.0.1.10`, CMDB nói `web01 → 10.1.9.99`. Người vận hành chạy `-i cloud -i cmdb` và thấy Ansible sẽ dùng endpoint của CMDB.

**Câu hỏi:** Xóa một trong hai dòng `web01` là đủ chưa? **Hướng giải:** trước hết xác minh hai bản ghi mô tả **cùng tài nguyên** hay **hai tài nguyên khác nhau** bằng instance/asset ID, account và region. Nếu khác tài nguyên, đổi alias thành khóa duy nhất; nếu cùng tài nguyên, xác lập nguồn có thẩm quyền cho endpoint. Kiểm tra lại `--host` và `--list-hosts` trước khi triển khai.

### Tình huống B — IAM role chỉ nhìn thấy một nửa tài nguyên

Một job kết hợp hai plugin. Plugin thứ nhất trả đầy đủ các VM; plugin thứ hai bị 403. Job vẫn có danh sách máy và phát lệnh.

**Câu hỏi:** Vì sao chỉ nhìn exit code cuối cùng là không đủ? **Hướng giải:** trong cấu hình inventory mặc định, một source parse lỗi có thể chỉ phát warning nếu nguồn khác vẫn thành công. Cần bật `any_unparsed_is_failed`, giữ lỗi 403 của plugin thành lỗi, so số host/nhóm và xem log nguồn.

### Tình huống C — Inventory bất ngờ thêm máy của đội khác

Một bản cấu hình AWS EC2 không khai báo region và không lọc tag. Hệ thống nhận thêm VM sau khi quyền của role được mở rộng.

**Câu hỏi:** `--limit prod` có xử lý tận gốc không? **Hướng giải:** không. Giới hạn phạm vi **discovery** ngay trong account/role/region/tag và xác minh nhóm `prod`; `--limit` chỉ thu hẹp các host sẽ thực thi. Bảo vệ production bằng kiểm tra danh sách host cuối cùng và quyền vận hành.

### Tình huống D — Cùng instance được chạy hai lần

Cloud plugin sinh alias `i-abc`; CMDB tạo `payment-app-1`. Cả hai trỏ cùng instance UUID.

**Câu hỏi:** Vì sao Ansible coi đây là hai host? **Hướng giải:** hai alias khác nhau tạo hai host logic dù cùng máy thật. Dùng instance UUID/asset ID để xác định bản ghi trùng, hợp nhất nguồn hoặc chuẩn hóa tên. Không dựa vào tính idempotent của một vài module để xem việc chạy hai lần là an toàn.

### Bài kiểm tra nhanh

- [ ] Phân biệt `inventory_hostname` với `ansible_host` và stable resource ID.
- [ ] Nhận ra một alias ở nhiều nhóm là bình thường, còn cùng alias cho hai tài nguyên là va chạm.
- [ ] Dùng `ansible-inventory --host` để tìm biến bị ghi đè theo thứ tự nguồn.
- [ ] Biết giới hạn của `any_unparsed_is_failed`: bắt lỗi parse, **không bắt kết quả hợp lệ nhưng thiếu host**.
- [ ] Có thể giải thích vì sao `--limit` không giới hạn số API resources mà inventory plugin đã phát hiện.
- [ ] Kiểm tra count, delta, account/region/env/tag, identity và connection endpoint trước khi chạy playbook.

## 12. Tài liệu tham khảo chính thức

1. [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): dùng nhiều sources, thứ tự nạp, hợp nhất và độ ưu tiên biến.
2. [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): inventory plugins, script, kết hợp nguồn động/tĩnh.
3. [Ansible — Developing dynamic inventory](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_inventory.html): cách plugin đọc nguồn, cache và yêu cầu dữ liệu inventory.
4. [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `INVENTORY_ANY_UNPARSED_IS_FAILED` và `INVENTORY_UNPARSED_IS_FAILED`.
5. [`amazon.aws.aws_ec2` inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html): `regions`, `filters`, `exclude_filters`, `hostnames`, `strict_permissions`, `cache`, `keyed_groups`.
6. [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): cách chọn host trong inventory đã nạp.
7. [`ansible.builtin.constructed` inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/constructed_inventory.html): tạo nhóm/biến từ metadata hiện có.

**Kết luận vận hành:** xử lý inventory động an toàn bắt đầu từ việc xác định danh tính host duy nhất, nạp đủ nguồn, giới hạn discovery tại nguồn, rồi xác minh tập host thực thi. Mọi lần thay đổi hạ tầng cần có bằng chứng inventory nhất quán với phạm vi đã được phê duyệt.
