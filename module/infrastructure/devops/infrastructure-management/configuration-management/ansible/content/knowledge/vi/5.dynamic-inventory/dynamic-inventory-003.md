# Cấu hình nguồn inventory từ hạ tầng đám mây hoặc hệ thống tài sản

Khi hệ thống có hàng trăm máy ảo và container, danh sách máy thường thay đổi liên tục: máy mới được tạo qua autoscaling, máy cũ bị xóa, địa chỉ IP thay đổi và các tài nguyên được chuyển giữa môi trường thử nghiệm với sản xuất. Nếu phải cập nhật thủ công tệp `hosts.ini` mỗi lần có thay đổi, inventory rất dễ không còn phản ánh hệ thống thực tế.

**Inventory động** (*dynamic inventory*) cho phép Ansible truy vấn một **nguồn dữ liệu bên ngoài**, chẳng hạn API của nhà cung cấp cloud hoặc hệ thống quản lý tài sản/CMDB, để tạo danh sách host, group và host variables ở thời điểm chạy. Nhờ đó, cùng một playbook có thể quản lý đúng tập máy đang tồn tại mà không cần chép lại địa chỉ từng máy vào Git.

Bài thuộc chương **Inventory động** của module Ansible. Bạn sẽ cấu hình hai loại nguồn phổ biến — **AWS EC2** và **NetBox** (hệ thống quản lý tài sản mạng, hạ tầng) — đồng thời học cách giới hạn phạm vi truy vấn, xây group từ metadata, chọn địa chỉ kết nối, bảo vệ thông tin xác thực và kiểm tra inventory trước khi triển khai nhiều máy.

## 1. Inventory động hoạt động như thế nào?

Sơ đồ luồng đơn giản:

```text
                       Control node / CI runner
                  ┌──────────────────────────────┐
                  │ ansible-inventory / playbook │
                  └──────────────┬───────────────┘
                                 │ đọc file cấu hình plugin
                                 ▼
                  ┌──────────────────────────────┐
                  │ Inventory plugin             │
                  │ - xác thực và gọi API        │
                  │ - lọc tài nguyên             │
                  │ - tạo host / group / vars    │
                  └──────────────┬───────────────┘
                                 │ API đọc dữ liệu
                 ┌───────────────┴────────────────┐
                 ▼                                ▼
          Cloud provider API              CMDB / Asset API
          EC2, Azure, GCP, ...            NetBox, hệ thống nội bộ
                 │                                │
                 └───────────────┬────────────────┘
                                 ▼
                       Inventory tại runtime
                    host + group + hostvars
                                 │
                                 ▼
                        Chọn host pattern
                                 │
                                 ▼
                   Kết nối SSH / WinRM / ...
                   và thực thi task trong playbook
```

Trong mô hình này, **API đọc thông tin tài nguyên** và **kết nối cấu hình máy đích** là hai hoạt động riêng. Ví dụ, bạn có thể được phép dùng AWS API để liệt kê EC2 nhưng không thể SSH vào các instance vì không có đường mạng, khóa SSH hoặc quyền truy cập phù hợp. Việc `ansible-inventory --graph` thành công chưa chứng minh được khả năng kết nối để chạy task.

### So sánh inventory tĩnh và inventory động

| Tiêu chí | Inventory tĩnh | Inventory động |
| --- | --- | --- |
| Nguồn host | File INI/YAML do nhóm duy trì | API cloud, CMDB hoặc một nguồn ngoài |
| Cập nhật khi thêm/xóa máy | Thường phải chỉnh file | Phản ánh dữ liệu nguồn mỗi lần truy vấn hoặc theo cache |
| Phụ thuộc ngoài | Có thể xem offline | Phụ thuộc API, quyền truy cập, kết nối và SDK |
| Group | Khai báo trực tiếp | Có thể tạo tự động từ tag, role, site, region |
| Độ tươi dữ liệu | Tùy quy trình cập nhật file | Tùy thời điểm truy vấn và thời gian cache |
| Rủi ro chính | Danh sách cũ, sửa nhầm host | Query rộng, credential lỗi, API lỗi, metadata sai |

Ansible hỗ trợ **inventory plugins** và **external inventory scripts**. Với công việc mới, nên ưu tiên plugin vì tích hợp tốt hơn với cơ chế cấu hình và collections của Ansible. Script vẫn có thể được dùng cho hệ thống cũ hoặc nguồn đặc thù, nhưng cần tự duy trì giao diện output và xử lý lỗi.

## 2. Các thành phần của cấu hình inventory plugin

Nguồn inventory động thường được mô tả bằng tệp YAML có trường `plugin` là tên plugin đầy đủ (*FQCN*). Các khái niệm phổ biến:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `plugin` | Chọn plugin đọc dữ liệu | `amazon.aws.aws_ec2`, `netbox.netbox.nb_inventory` |
| Phạm vi truy vấn | Chỉ lấy tài nguyên được phép quản lý | Region và tag, site hoặc role |
| Credentials | Cho phép plugin đọc API | IAM role/profile, API token được cấp qua môi trường |
| `hostnames` | Chọn định danh host trong inventory | EC2 instance ID hoặc tag đã chuẩn hóa |
| `compose` | Tạo thêm host variables từ thuộc tính API | `ansible_host` lấy từ private IP |
| `keyed_groups` / `group_by` | Tự tạo group theo metadata | `role_web`, nhóm theo site |
| `groups` | Tạo group theo điều kiện | Các host khớp biểu thức điều kiện |
| Cache | Giảm số lần gọi API và độ trễ | TTL có giới hạn, backend cache phù hợp |

Tên tùy chọn **không hoàn toàn giống nhau giữa các plugin**. Chẳng hạn, plugin EC2 hỗ trợ `keyed_groups` và `filters`, còn plugin NetBox có thêm `group_by` và `query_filters`. Vì thế, luôn tra chính tài liệu cho collection và phiên bản đang cài.

### Phân biệt tên host và địa chỉ kết nối

Ví dụ một EC2 có:

- Instance ID: `i-0123456789abcdef0`.
- Private IP: `10.20.3.15`.
- Tag `Name`: `web-prod-01`.

Bạn có thể dùng instance ID làm `inventory_hostname` để tránh trùng định danh, nhưng đặt `ansible_host = 10.20.3.15` để Ansible SSH vào private IP. Đổi tag `Name` khi đó không làm thay đổi tên inventory.

Ngược lại, chọn tag `Name` làm hostname có thể dễ đọc hơn, nhưng tag bị sửa hoặc không duy nhất sẽ tạo sự cố khó phát hiện. Trước khi triển khai, thống nhất **quy ước định danh ổn định** cho nguồn dữ liệu.

## 3. Chuẩn bị môi trường điều khiển

Dự án minh họa:

```text
ansible-project/
├── ansible.cfg
├── collections/
│   └── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── cloud.aws_ec2.yml
│   │   └── group_vars/
│   │       ├── all.yml
│   │       └── role_web.yml
│   └── prod/
│       └── netbox.yml
└── playbooks/
    └── inspect.yml
```

Các ví dụ AWS và NetBox ở đây là **hai nguồn minh họa riêng**. Tên thư mục `staging` và `prod` chỉ cho thấy cách tách phạm vi; bạn cần thay bằng các tài khoản, region, site và quyền truy cập thực sự của tổ chức.

Inventory plugin có thể thuộc một collection **không được đóng gói trong `ansible-core`**. Khai báo phụ thuộc, ví dụ `collections/requirements.yml`:

```yaml
---
collections:
  - name: amazon.aws
  - name: netbox.netbox
```

Cài collection bằng công cụ của Ansible:

```bash
ansible-galaxy collection install -r collections/requirements.yml
ansible-galaxy collection list
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-doc -t inventory netbox.netbox.nb_inventory
```

Trong dự án có yêu cầu tái lập, nên **ghim hoặc kiểm soát dải phiên bản** collection và `ansible-core` phù hợp với bản Python/SDK trên control node. Khi triển khai thực tế, kiểm tra thêm thư viện Python mà từng plugin yêu cầu. Plugin EC2 dựa trên thư viện AWS SDK như `boto3` và `botocore`; cài collection không đồng nghĩa mọi phụ thuộc Python đã có.

Ví dụ cấu hình dự án trong `ansible.cfg`:

```ini
[defaults]
inventory = ./inventories/staging/cloud.aws_ec2.yml
host_key_checking = True
forks = 10
```

Giá trị trên khiến inventory AWS staging trở thành lựa chọn mặc định **chỉ khi Ansible thực sự nạp đúng file `ansible.cfg`**. Kiểm tra bằng `ansible --version`, rồi ưu tiên truyền `-i` rõ ràng khi thao tác trên production. Không đặt token hoặc khóa truy cập cloud vào `ansible.cfg` được commit lên Git.

## 4. Ví dụ 1: Nguồn inventory từ Amazon EC2

Plugin **`amazon.aws.aws_ec2`** sử dụng AWS API để tìm EC2 instance theo region, trạng thái, tag và các tiêu chí lọc khác. Đây là một ví dụ điển hình vì số lượng máy và địa chỉ IP trong cloud có thể biến động.

### 4.1. Cấp quyền chỉ đọc cho nguồn inventory

Máy chạy Ansible hoặc runner CI cần một **AWS identity** có quyền đọc metadata các tài nguyên liên quan. Thường sử dụng IAM role (trên môi trường hỗ trợ), profile AWS hoặc credential ngắn hạn do hệ thống CI cung cấp. Một policy tối thiểu phải căn cứ vào API mà plugin, vùng và cấu hình thực sự sử dụng; thông thường cần quyền đọc thông tin EC2 như `DescribeInstances` và có thể thêm các API mô tả metadata khác.

Ưu tiên quyền đọc theo **nguyên tắc đặc quyền tối thiểu** và credential ngắn hạn. Không đưa `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` hoặc token phiên vào tệp inventory hay kho mã nguồn. Với máy cá nhân, có thể chọn profile đã cấu hình:

```bash
export AWS_PROFILE=ansible-staging
```

Biến này chỉ định **profile có sẵn**; nó không tạo quyền truy cập. Trên CI, danh tính do nền tảng cấp, chẳng hạn role hoặc cơ chế federation được tổ chức thiết lập, thường tốt hơn việc lưu khóa dài hạn.

### 4.2. Tạo file nguồn có tên đúng quy tắc

Đặt nội dung sau vào `inventories/staging/cloud.aws_ec2.yml`:

```yaml
---
plugin: amazon.aws.aws_ec2

regions:
  - ap-southeast-1

filters:
  instance-state-name: running
  'tag:Environment': staging

hostnames:
  - instance-id

compose:
  ansible_host: private_ip_address

keyed_groups:
  - prefix: env
    key: ec2_tags.Environment
  - prefix: role
    key: ec2_tags.Role

strict: false
```

**Tên file quan trọng:** plugin EC2 yêu cầu tệp YAML cấu hình inventory kết thúc bằng `aws_ec2.yml` hoặc `aws_ec2.yaml`, ví dụ `cloud.aws_ec2.yml`. Đặt tên tùy ý như `cloud.yml` có thể khiến plugin không nhận diện được nguồn ngay cả khi nội dung có `plugin: amazon.aws.aws_ec2`.

Giải thích cấu hình:

| Trường | Ý nghĩa |
| --- | --- |
| `plugin` | Chọn đúng inventory plugin EC2 |
| `regions` | Giới hạn việc truy vấn trong region được chỉ định |
| `filters.instance-state-name` | Chỉ chọn EC2 đang `running` |
| `filters.'tag:Environment'` | Chỉ chọn instance có tag `Environment=staging` |
| `hostnames: instance-id` | Dùng instance ID làm tên host trong inventory |
| `compose.ansible_host` | Đưa `private_ip_address` vào biến kết nối SSH |
| `keyed_groups` | Sinh group dựa trên tag `Environment`, `Role` |
| `strict: false` | Cho phép bỏ qua một số biểu thức compose/group thiếu dữ liệu thay vì làm toàn bộ inventory lỗi |

Với EC2 mang tag `Environment=staging` và `Role=web`, plugin có thể sinh các group như `env_staging` và `role_web`. Đây là các group **suy ra từ metadata**, không phải các group bạn phải liệt kê thủ công. Host nào không có tag `Role` có thể không gia nhập group tương ứng.

Ví dụ chọn **private IP** giả định control node có thể truy cập mạng nội bộ AWS qua VPC, VPN, bastion hoặc kiến trúc kết nối khác. Nếu control node không có đường mạng này, inventory vẫn có thể tạo thành công nhưng SSH sẽ thất bại. Không đổi bừa sang public IP để né lỗi mạng; hãy xác định mô hình kết nối an toàn của dự án.

**Lưu ý theo phiên bản:** Tên biến metadata của plugin EC2 có thể thay đổi giữa các bản collection. Các ví dụ mới dùng `ec2_tags` cho dữ liệu tag; khi kế thừa cấu hình cũ dùng `tags`, cần kiểm tra tài liệu đúng phiên bản và output thực tế thay vì giả định cả hai luôn hiện diện.

### 4.3. Kiểm tra kết quả mà chưa chạy playbook

```bash
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --graph
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --list
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --host i-0123456789abcdef0
```

Dòng `--host` dùng ID minh họa; thay bằng host thật từ output `--graph`. Các lệnh trên gọi API để xây inventory nhưng **không thực thi task lên EC2**. Chúng giúp xác minh phạm vi trước khi dùng `ansible-playbook`.

Một kết quả minh họa:

```text
@all:
  |--@aws_ec2:
  |  |--i-0123456789abcdef0
  |--@env_staging:
  |  |--i-0123456789abcdef0
  |--@role_web:
  |  |--i-0123456789abcdef0
```

Tên group và nội dung chính xác phụ thuộc dữ liệu API. Nếu `--graph` trả về inventory rỗng, **đừng suy luận ngay là hệ thống cloud không có máy**: có thể region sai, filter quá chặt, credential đọc sai tài khoản hoặc plugin không được nạp.

## 5. Ví dụ 2: Nguồn inventory từ NetBox hoặc hệ thống quản lý tài sản

Không phải mọi hạ tầng đều chạy trên cloud. Trong datacenter, thiết bị mạng, máy chủ vật lý, máy ảo và thông tin site/tenant/role có thể được quản lý trong một **CMDB** hoặc một hệ thống *source of truth* như **NetBox**.

Plugin **`netbox.netbox.nb_inventory`** gọi API NetBox để sinh inventory. Khác với EC2, dữ liệu đầu vào là các thực thể được quản lý trong NetBox, và độ chính xác của inventory phụ thuộc chất lượng bản ghi asset, trạng thái thiết bị, IP chính và nhãn được điền vào hệ thống.

### 5.1. Chuẩn bị API và quyền truy cập

Trước khi cấu hình, cần xác nhận:

- Có endpoint NetBox HTTPS hợp lệ, ví dụ `https://netbox.example.net`.
- Control node/CI truy cập được API và xác thực được chứng chỉ TLS.
- Có API token chỉ với quyền đọc các đối tượng cần truy vấn.
- Thiết bị/VM có hostname, vai trò, site và primary IP thích hợp để tạo host có thể kết nối.
- Đã cài collection `netbox.netbox` cùng các thư viện phụ thuộc được yêu cầu bởi phiên bản đang dùng.

Không lưu token trực tiếp vào file YAML. Plugin hỗ trợ nhận token qua biến môi trường `NETBOX_TOKEN`; hệ thống CI hoặc secret manager có thể cung cấp biến này vào tiến trình chạy Ansible.

### 5.2. Tệp cấu hình minh họa

Tạo `inventories/prod/netbox.yml`:

```yaml
---
plugin: netbox.netbox.nb_inventory

api_endpoint: https://netbox.example.net
validate_certs: true

query_filters:
  - tag: ansible-managed

device_query_filters:
  - has_primary_ip: 'true'

group_by:
  - site
  - role

config_context: false
```

Trong ví dụ, NetBox phải có tag `ansible-managed` gắn vào các asset dự định cho Ansible quản lý. Giá trị URL là ví dụ, cần thay bằng endpoint thật. Tùy chọn `query_filters` giúp chọn các bản ghi mang tag đó; `device_query_filters` giúp tránh liệt kê thiết bị không có primary IP; `group_by` tạo group dựa trên site và role mà NetBox lưu.

Cần đặc biệt thận trọng với **ngữ nghĩa của bộ lọc NetBox**: các mục trong `query_filters` có thể được kết hợp theo logic **OR** (hợp kết quả) tùy cách plugin chuyển thành truy vấn. Vì vậy, đừng thêm nhiều mục rồi mặc nhiên cho rằng chúng tương ứng phép AND. Hãy kiểm tra danh sách host thực tế hoặc ghép điều kiện theo API NetBox đã kiểm chứng.

Tùy chọn `validate_certs: true` yêu cầu kiểm tra chứng chỉ HTTPS. Nếu chứng chỉ chưa được trust, hãy cài CA đáng tin hoặc cấu hình trust phù hợp; tránh giải quyết lỗi bằng cách tắt kiểm tra TLS trong môi trường thật.

Nếu NetBox chứa nhiều loại đối tượng (device và VM), hãy xem xét phạm vi của `query_filters`, `device_query_filters` và `vm_query_filters`; không nhất thiết một filter dành cho device sẽ áp dụng giống hệt cho VM. Khi dùng NetBox làm nguồn chuẩn, việc cập nhật dữ liệu tài sản là trách nhiệm của quy trình quản lý asset.

### 5.3. Kiểm tra host và group nhận được

```bash
ansible-inventory -i inventories/prod/netbox.yml --graph
ansible-inventory -i inventories/prod/netbox.yml --list
```

Nếu một máy đã có trong NetBox nhưng không xuất hiện, lần lượt kiểm tra: có tag đúng chưa, primary IP có tồn tại chưa, máy có bị filter loại bỏ không, token có quyền đọc đối tượng đó không và phiên bản plugin hỗ trợ thuộc tính tương ứng không.

Với một host cụ thể:

```bash
ansible-inventory -i inventories/prod/netbox.yml --host web01.example.net
```

Thay `web01.example.net` bằng **tên được plugin thực sự trả về**. Đừng giả định tên trong NetBox luôn bằng địa chỉ DNS/`ansible_host`. Khi debug, xác minh đồng thời host identity, địa chỉ kết nối, group và các biến thu được.

## 6. Lọc tài nguyên, tạo group và khai thác metadata một cách có chủ đích

Cấu hình nguồn inventory tốt phải xác định rõ **máy nào được quản lý** và **quy ước để playbook chọn máy**.

### Lọc từ nguồn để giảm phạm vi và thời gian truy vấn

Với cloud, thường lọc theo region, trạng thái và tag môi trường. Với CMDB, có thể lọc theo tag quản lý, site hoặc vai trò. Bộ lọc nên khớp với phạm vi mà nhóm vận hành được phép tác động; một nguồn quá rộng có thể vô tình đưa máy của đội khác hoặc production vào phạm vi.

**Ví dụ nghiệp vụ:** chỉ máy được gắn `Environment=staging` và đang chạy mới thuộc inventory staging. Kể cả khi sau này có một tag mới `Role=web`, host vẫn nằm trong nguồn staging và được tự động phân vào group `role_web` nếu cấu hình `keyed_groups` phù hợp.

### Tạo group theo metadata có quy tắc

Nếu nhóm có playbook:

```yaml
---
- name: Đặt cấu hình ứng dụng web
  hosts: role_web
  gather_facts: false
  tasks:
    - name: Hiển thị host sẽ được quản lý
      ansible.builtin.debug:
        msg: "Đang chọn {{ inventory_hostname }}"
```

thì group `role_web` phải thực sự được inventory plugin tạo ra, và mọi máy web phải mang metadata tương ứng. Nếu tag bị viết lệch (ví dụ `Web` thay vì `web`), group sinh ra có thể khác hoặc thiếu host. Nên chuẩn hóa tag và kiểm chứng group bằng `--graph` trước khi chạy playbook.

`gather_facts: false` trong bài minh họa giúp ví dụ `debug` không cần thu thập facts qua kết nối máy đích; những playbook thật vẫn cần cơ chế kết nối và quyền truy cập hợp lệ khi thực hiện task.

### Phân biệt metadata gốc với biến Ansible cần dùng

Metadata do cloud hoặc CMDB trả về có thể chứa dữ liệu phức tạp. Thay vì để mọi playbook phụ thuộc cấu trúc API, bạn có thể dùng `compose` để tạo những biến ổn định như `ansible_host` hoặc một tên biến nghiệp vụ riêng. Khi biểu thức được tính trong quá trình xây inventory, một số biến magic runtime như `hostvars` hoặc `groups` chưa sẵn có, nên không dùng chúng như thể playbook đã bắt đầu chạy.

## 7. Kết hợp nhiều nguồn inventory

Một hệ thống có thể vừa có máy cloud vừa có máy on-premises. Ansible cho phép nạp **nhiều nguồn** trong cùng một invocation:

```bash
ansible-inventory \
  -i inventories/staging/cloud.aws_ec2.yml \
  -i inventories/prod/netbox.yml \
  --graph
```

Lệnh chỉ minh họa cơ chế kết hợp; **không nên trộn staging với production trong cùng lệnh triển khai thật** nếu chưa thiết kế chủ đích, vì playbook `hosts: all` có thể chọn cả hai nguồn. Khi kết hợp thực tế, nên dùng những nguồn có cùng phạm vi quản lý và giới hạn host rõ ràng.

Bạn cũng có thể dùng thư mục inventory chứa nhiều nguồn. Khi chọn cả thư mục bằng `-i`, Ansible có quy tắc phát hiện nguồn và bỏ qua một số đuôi tệp nhất định. Vì thế, **đừng giả định mọi file nằm trong thư mục đều được nạp**; hãy kiểm tra bằng `ansible-inventory --graph` và tài liệu về inventory directories.

### Nhận diện và xử lý host trùng tên

Nếu AWS dùng tên `web01` và CMDB cũng có `web01`, Ansible có thể gộp cùng một `inventory_hostname` từ nhiều nguồn, khiến các biến trộn lẫn và lựa chọn địa chỉ kết nối khó dự đoán. Hãy đặt quy tắc tên định danh duy nhất hoặc tách nguồn theo phạm vi. Với AWS, instance ID thường ít gây va chạm hơn tag tên hiển thị; với CMDB, có thể dùng hostname chuẩn hóa theo domain.

Khi nạp nhiều nguồn, các group cũng có thể trùng tên. Trước khi dùng `hosts: all` hoặc một group chung, cần kiểm tra chính xác tập host đã tổng hợp.

## 8. Cache inventory và độ tươi dữ liệu

Nếu mỗi lần đọc inventory đều gọi API lớn, quá trình chạy có thể chậm và tốn hạn mức truy vấn (*rate limit*). Nhiều inventory plugin hỗ trợ cache, nhưng cần cấu hình **cache plugin/backend phù hợp**. Chỉ viết `cache: true` chưa chắc tạo được cache bền vững giữa các lần chạy.

Ví dụ cấu hình cache có thể được hỗ trợ bởi một inventory plugin:

```yaml
cache: true
cache_plugin: ansible.builtin.jsonfile
cache_connection: ./.ansible-cache/inventory
cache_timeout: 300
```

Đây là **đoạn cấu hình bổ sung minh họa**, đặt trong tệp nguồn plugin có hỗ trợ các khóa trên, không phải một inventory hoàn chỉnh. Đường dẫn cache phải tồn tại và có quyền ghi trên control node; tùy backend, đường dẫn có thể mang ý nghĩa khác. Hãy kiểm tra bằng `ansible-doc -t inventory <tên_plugin>` và tài liệu cache plugin tương ứng. Dữ liệu cache cần được bảo vệ vì có thể chứa metadata nội bộ.

| Ưu tiên | Thiết lập gợi ý | Đánh đổi |
| --- | --- | --- |
| Phát hiện thay đổi ngay | Cache tắt hoặc TTL rất ngắn | Nhiều lệnh API, dễ chịu ảnh hưởng rate limit |
| CI chạy nhiều lần liên tiếp | Cache TTL vừa phải, backend chia sẻ phù hợp | Có thể nhìn thấy host vừa bị xóa hoặc chưa thấy host mới |
| Môi trường nhiều tài khoản/vùng | Cache tách theo nguồn và phạm vi | Thêm vận hành và nguy cơ cấu hình sai đường dẫn |
| Thay đổi production cần chính xác | Kiểm tra lại inventory ngay trước triển khai | Cần dành thời gian truy vấn và đối chiếu nguồn |

**Cache không có nghĩa là inventory luôn chính xác.** Nó lưu kết quả tại một thời điểm. Nếu autoscaling thay đổi số máy trong TTL, kết quả lúc chạy có thể khác hệ thống hiện tại; một API đang lỗi cũng có thể khiến việc làm mới không hoàn thành.

Inventory động cũng **không liên tục theo dõi host trong lúc playbook đang chạy** theo mặc định. Khi một lượt chạy đã xây inventory và bắt đầu thực thi, việc máy mới xuất hiện sau đó không tự bổ sung vào tập host của lượt chạy.

## 9. Xác minh an toàn trước khi chạy playbook

Một quy trình kiểm tra theo mức rủi ro tăng dần:

1. **Xác minh collection và plugin**: `ansible-galaxy collection list`, `ansible-doc -t inventory ...`; kiểm tra SDK và quyền API.
2. **Xác minh cấu hình đang dùng**: `ansible --version`, `ansible-config dump --only-changed`, đường dẫn `-i` và biến môi trường.
3. **Truy vấn inventory không thực thi task**: `ansible-inventory -i <source> --graph`.
4. **Kiểm tra tập host và thuộc tính quan trọng**: `--list` và `--host <tên_host>`; tránh lưu output nhạy cảm trong log công khai.
5. **Xem trước phạm vi playbook**: `ansible-playbook -i <source> playbooks/site.yml --list-hosts`.
6. **Kiểm tra kết nối khi đã xác định đúng phạm vi**: dùng lệnh ad-hoc hoặc playbook thử trên một nhóm nhỏ trong môi trường được phép.
7. **Xem trước thay đổi** bằng `--check --diff` với những module hỗ trợ; sau đó mới tiến hành chạy thật theo quy trình triển khai.

Ví dụ chỉ **liệt kê host**, chưa có tác động trên máy đích:

```bash
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --graph
ansible-playbook \
  -i inventories/staging/cloud.aws_ec2.yml \
  playbooks/inspect.yml \
  --list-hosts
```

Nếu một lệnh hiển thị số host lớn bất thường, dừng ở bước kiểm tra nguồn: đọc lại filter, tài khoản cloud, region và group. Trước khi thao tác production, nên xác nhận bằng một tiêu chí độc lập (ví dụ tag chủ sở hữu hoặc danh sách asset đã được phê duyệt) nếu hệ thống có yêu cầu quản trị chặt.

### Khi nào nên dùng `--limit`?

`--limit` thu hẹp host được chọn **sau khi inventory đã được xây**. Nó hữu ích để chạy thử hoặc triển khai theo đợt:

```bash
ansible-playbook \
  -i inventories/staging/cloud.aws_ec2.yml \
  playbooks/inspect.yml \
  --limit role_web \
  --check --diff
```

`--limit` giúp giảm phạm vi tác động, nhưng **không thay thế bộ lọc của nguồn**. Nếu cấu hình inventory đang lấy dữ liệu từ nhiều tài khoản ngoài dự kiến, vẫn cần sửa scope truy vấn trước để tránh lộ metadata hoặc nhập nhầm host.

### Bảo mật thông tin inventory

- Tạo IAM role hoặc API token có quyền đọc vừa đủ; cấp credential qua môi trường runtime, role identity hoặc secret manager.
- Hạn chế in `ansible-inventory --list` ở pipeline có log công khai: metadata có thể tiết lộ IP, hostname, tag nội bộ hoặc thông tin nhạy cảm khác.
- Giữ `validate_certs: true` khi gọi HTTPS tới CMDB; bảo vệ đường dẫn mạng từ control node đến nguồn API và máy đích.
- Không đưa khóa bí mật vào inventory được lưu trong Git. **Ansible Vault** phù hợp để mã hóa dữ liệu bí mật lưu trong file, nhưng không thay thế cơ chế quản lý IAM/token và không tự che secret trong output.
- Cố định phiên bản collection và đánh giá thay đổi cấu trúc hostvars khi nâng cấp. Dữ liệu inventory là đầu vào ảnh hưởng trực tiếp tập host được thao tác.

## 10. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không load được `amazon.aws.aws_ec2` | Collection/SDK thiếu hoặc phiên bản không tương thích | Xem `ansible-doc`, môi trường Python và danh sách collection |
| File EC2 bị bỏ qua | Tên file không kết thúc bằng `aws_ec2.yml` hoặc `aws_ec2.yaml` | Đổi tên theo quy tắc plugin rồi chạy lại `--graph` |
| API báo 401/403 | Token/IAM identity thiếu quyền, hết hạn hoặc sai tài khoản | Kiểm tra danh tính đang dùng và quyền **đọc** API cần thiết |
| Inventory không có host | Region/scope sai, filter quá chặt, đối tượng không có tag | So sánh kết quả API và kiểm tra từng điều kiện lọc |
| `--graph` đúng nhưng SSH lỗi | IP không định tuyến được, tài khoản/key sai, security group/firewall chặn | Kiểm tra `ansible_host`, mạng và quyền truy cập máy |
| Host gia nhập sai group | Tag/role/site không nhất quán hoặc tên field đổi | Xem `--host`; chuẩn hóa metadata và phiên bản plugin |
| Có host đã bị xóa | Cache còn dữ liệu hoặc API/CMDB chưa cập nhật | Đối chiếu TTL, làm mới nguồn và sửa source of truth |
| Host từ cloud và CMDB bị gộp | Trùng `inventory_hostname` giữa nhiều nguồn | Thiết kế tên duy nhất và giảm phạm vi kết hợp |
| NetBox báo lỗi TLS | CA chưa được trust hoặc endpoint sai | Xác minh chứng chỉ và cài CA hợp lệ, không tắt xác minh tùy tiện |
| Triển khai chạm nhiều máy ngoài dự kiến | Bộ lọc nguồn quá rộng, `--limit` không đúng hoặc `hosts: all` | Kiểm tra `--graph`, `--list-hosts` và nguồn `-i` trước khi chạy |
| Query inventory chậm | Quá nhiều region/đối tượng, gọi API lặp lại hoặc bị rate limit | Lọc sớm, giảm phạm vi, xem xét cache có TTL phù hợp |

Khi gặp lỗi, tách rõ **bốn lớp** để chẩn đoán: *phát hiện plugin và parse YAML → xác thực/call API → tạo host/group/vars → kết nối và chạy task*. Việc mở rộng quyền IAM không giúp sửa lỗi tên file; ngược lại, đổi cấu hình SSH không giải quyết được lỗi API 403.

## 11. Thực hành và câu hỏi tự kiểm tra

### Bài thực hành trên môi trường được phép

1. Chọn nguồn mà bạn có quyền đọc: một tài khoản AWS thử nghiệm hoặc NetBox sandbox. Xác nhận có một vài máy/asset gắn metadata rõ ràng.
2. Cài collection phù hợp với phiên bản Ansible đang dùng. Kiểm tra plugin qua `ansible-doc -t inventory`.
3. Tạo một tệp `*.aws_ec2.yml` hoặc `netbox.yml` trong dự án theo ví dụ, sửa region/tag/API endpoint theo thực tế. Cấp credential bằng phương thức an toàn, không ghi vào file.
4. Chạy `ansible-inventory -i <tệp_nguồn> --graph`; ghi lại số host và group. Kiểm tra một host bằng `--host` để xác nhận địa chỉ kết nối.
5. Thay đổi một tag hoặc thông tin role **trong môi trường thử nghiệm**, làm mới inventory và xem group có cập nhật không. Nếu bật cache, ghi nhận ảnh hưởng của TTL.
6. Thêm một filter để thu hẹp tập asset; xác nhận inventory chỉ còn những host đúng phạm vi.
7. Viết playbook `hosts: <group_tạo_động>` có task `debug`, xem danh sách host bằng `--list-hosts` trước khi cân nhắc chạy thật.

### Câu hỏi tự kiểm tra

**1. Vì sao dynamic inventory phù hợp với môi trường autoscaling?**  
Vì danh sách host được truy vấn từ nguồn cập nhật thay vì phải sửa thủ công file tĩnh mỗi lần tạo/xóa máy.

**2. File cấu hình plugin EC2 cần đặt tên theo quy tắc nào?**  
Phải kết thúc bằng `aws_ec2.yml` hoặc `aws_ec2.yaml`, chẳng hạn `cloud.aws_ec2.yml`.

**3. Vì sao nên tách `inventory_hostname` khỏi `ansible_host`?**  
Tên inventory có thể là ID ổn định, còn `ansible_host` là IP/DNS thực tế để kết nối và có thể thay đổi theo mạng.

**4. API NetBox trả asset nhưng Ansible không SSH được; có phải inventory sai không?**  
Chưa chắc. Inventory có thể đọc đúng, nhưng mạng, xác thực hoặc cấu hình connection plugin chưa hợp lệ.

**5. Chỉ có `cache: true` đã bảo đảm host luôn mới nhất chưa?**  
Không. Cần backend phù hợp, hiểu TTL và biết rằng dữ liệu cache có thể cũ hơn API.

**6. `--limit role_web` có ngăn việc plugin truy vấn tài khoản cloud khác không?**  
Không. `--limit` thu hẹp host để chạy, còn tài khoản/region/filter của inventory plugin quyết định phạm vi truy vấn API.

**7. Nếu mất quyền truy cập API ở thời điểm chạy, điều gì xảy ra?**  
Việc tạo hoặc làm mới inventory có thể thất bại hoặc trả về dữ liệu thiếu tùy plugin/cache. Cần xem lỗi, không được mặc nhiên coi kết quả rỗng là không có máy cần quản lý.

Kỹ năng cần nắm là **biến dữ liệu tài nguyên bên ngoài thành một tập host có phạm vi kiểm soát, group có ý nghĩa và biến kết nối đúng**, rồi kiểm tra kỹ tập host trước khi chạy playbook. Một nguồn inventory động tốt giúp Ansible theo kịp hạ tầng thay đổi, đồng thời giữ được khả năng tái lập, quản lý bí mật và vận hành nhiều máy nhất quán.

## Tài liệu tham khảo chính thức

- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [Ansible — amazon.aws.aws_ec2 inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html)
- [Ansible — AWS EC2 dynamic inventory guide](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/docsite/aws_ec2_guide.html)
- [Ansible — netbox.netbox.nb_inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/netbox/netbox/nb_inventory_inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
