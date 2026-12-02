# Phân biệt inventory plugin với inventory script trong Ansible

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích lý do cần **dynamic inventory** khi máy chủ, địa chỉ IP và nhóm máy thay đổi theo thời gian.
- Phân biệt cách Ansible lấy dữ liệu từ **inventory plugin** và **inventory script**, cả về giao diện cấu hình, cách vận hành và khả năng bảo trì.
- Nhận biết định dạng JSON mà một inventory script phải trả về, bao gồm nhóm host, `_meta.hostvars`, `--list` và `--host`.
- Đọc cấu hình inventory plugin cho một nhà cung cấp cloud và biết cách kiểm tra host thực tế trước khi chạy playbook.
- Lựa chọn phương án phù hợp cho cloud, CMDB/API nội bộ và hệ thống cũ; xử lý quyền truy cập, cache, lỗi và giới hạn phạm vi triển khai.

## 1. Vì sao inventory tĩnh trở nên bất tiện trong DevOps?

Giả sử đội DevOps vận hành một ứng dụng có nhiều máy web và worker. Lúc đầu, một inventory tĩnh đơn giản là đủ:

```ini
[web]
web01 ansible_host=10.20.1.11
web02 ansible_host=10.20.1.12

[worker]
worker01 ansible_host=10.20.2.11
```

Nhưng khi dùng autoscaling hoặc tạo máy qua pipeline, danh sách này không còn ổn định. Một máy bị xóa, máy mới được tạo với IP mới, máy đổi tag từ `staging` sang `production`, hoặc nhóm dịch vụ được mở rộng trong giờ cao điểm. Nếu mỗi lần có thay đổi đều phải sửa inventory trong Git, độ trễ cập nhật có thể gây ra ba loại lỗi:

1. **Bỏ sót máy:** playbook chỉ chạy trên những máy còn nằm trong inventory cũ.
2. **Nhắm sai máy:** địa chỉ cũ có thể đã được cấp cho tài nguyên khác hoặc metadata môi trường bị sai.
3. **Khó truy nguyên nguồn dữ liệu:** danh sách máy trong Ansible không khớp với cloud, CMDB hay nền tảng cấp phát máy.

**Dynamic inventory (inventory động)** cho phép Ansible xây dựng danh sách host, nhóm và biến từ một nguồn dữ liệu có thể thay đổi, như API cloud, hệ thống CMDB hoặc dịch vụ quản lý tài nguyên. Nguồn dữ liệu đó đóng vai trò **source of truth** cho các thông tin được chọn để đồng bộ.

```mermaid
flowchart LR
    A["Cloud API / CMDB / hệ thống quản lý"] --> B["Nguồn inventory động"]
    B --> C["Host, group và host variables"]
    C --> D["Ansible playbook"]
    D --> E["Managed nodes qua SSH/WinRM/kết nối phù hợp"]
```

Inventory động **không tự động chạy playbook** khi một máy mới xuất hiện. Nó chỉ cung cấp danh sách máy vào thời điểm Ansible tải inventory, có thể chịu ảnh hưởng của cache. Việc áp dụng cấu hình vẫn cần một lần chạy được kích hoạt bởi người vận hành, CI/CD hoặc hệ thống điều phối.

## 2. Inventory plugin và inventory script là gì?

Ansible hỗ trợ hai cách phổ biến để lấy inventory từ nguồn bên ngoài.

### 2.1. Inventory plugin

**Inventory plugin** là thành phần tích hợp vào cơ chế nạp inventory của Ansible. Plugin có thể được cung cấp trong `ansible-core` hoặc trong một **collection**, chẳng hạn plugin cho một nhà cung cấp cloud. Tùy plugin, người dùng khai báo nguồn dữ liệu, vùng cần truy vấn, bộ lọc, cách đặt tên host, cách nhóm host và cơ chế cache trong một **tệp cấu hình YAML**.

Ví dụ, plugin `amazon.aws.aws_ec2` lấy metadata EC2 thông qua API AWS; plugin `ansible.builtin.constructed` tạo thêm nhóm/biến từ những host đã có trong inventory. Không phải plugin nào cũng tự gọi một API bên ngoài: một số plugin đọc tệp cục bộ hoặc biến đổi dữ liệu inventory được nạp trước đó.

Khi cấu hình plugin được Ansible nhận diện, các bước tải dữ liệu, tạo host/group và cung cấp host variables diễn ra bên trong hệ thống inventory của Ansible. Việc kết nối đến API thực tế và những tùy chọn được hỗ trợ phụ thuộc **plugin cụ thể cùng phiên bản collection**, nên cần kiểm tra tài liệu của phiên bản đang cài.

### 2.2. Inventory script

**Inventory script** là chương trình bên ngoài được Ansible gọi để lấy dữ liệu inventory. Script có thể viết bằng Python, Bash hoặc ngôn ngữ khác có runtime phù hợp trên **control node**. Theo giao diện inventory script truyền thống, chương trình phải hỗ trợ:

- `--list`: xuất JSON mô tả các nhóm, host và tùy chọn là biến của host.
- `--host <hostname>`: xuất JSON các biến của một host khi Ansible cần truy vấn riêng.

Thông thường, script nên trả đầy đủ biến theo host trong `_meta.hostvars` ở kết quả `--list`. Khi đó Ansible không cần gọi lại `--host` cho từng máy, giúp giảm số lượng lần gọi script/API. Script vẫn nên hiểu `--host` để tương thích với giao diện truyền thống.

Inventory script đặc biệt hữu ích khi đội ngũ đã có một công cụ nội bộ trả danh sách máy, hoặc khi hệ thống nguồn dữ liệu rất đặc thù và chưa có inventory plugin thích hợp. Đổi lại, đội phát triển phải chịu trách nhiệm viết và duy trì phần gọi API, ánh xạ JSON, kiểm tra lỗi và cache nếu cần.

## 3. Bảng phân biệt trực tiếp

| Tiêu chí | Inventory plugin | Inventory script |
| --- | --- | --- |
| Cách Ansible tích hợp | Được tải bởi hệ thống inventory plugin | Ansible thực thi một chương trình bên ngoài |
| Đầu vào thường gặp | Tệp cấu hình YAML với trường `plugin:` và các tùy chọn | Đường dẫn script có thể thực thi, tham số `--list`/`--host` |
| Đầu ra | Plugin thêm host, group, biến vào inventory của Ansible | Script in JSON hợp lệ ra `stdout` |
| Đơn vị phân phối | `ansible-core` hoặc collection theo namespace | Repository, package hoặc binary do đội quản lý |
| Khai báo và khả năng đọc cấu hình | Thường tập trung trong YAML theo schema của plugin | Tùy cách tác giả script thiết kế tham số và cấu hình |
| Xử lý API và xác thực | Tận dụng tính năng plugin đã hỗ trợ | Tự triển khai hoặc dùng thư viện của hệ thống nguồn |
| Cache | Một số plugin tích hợp cơ chế cache của Ansible | Script cần tự thiết kế nếu muốn cache |
| Kiểm thử và bảo trì | Cần quản lý phiên bản collection/plugin, dependency | Cần quản lý code, runtime, dependency và hợp đồng JSON của script |
| Khả năng mở rộng | Viết plugin riêng khi cần tích hợp sâu | Viết script nhanh hơn trong một số bài toán nội bộ đơn giản |

**Không có quy tắc rằng plugin luôn nhanh hơn hoặc script luôn lỗi thời.** Hiệu năng phụ thuộc số lượng máy, API, bộ lọc, cache, triển khai và chất lượng code. Khi đã có một plugin được duy trì tốt cho nguồn dữ liệu của bạn, plugin thường giảm số logic tùy biến cần duy trì. Khi API nội bộ đặc biệt và chỉ cần một danh sách nhỏ, script có thể là giải pháp hợp lý.

## 4. Ví dụ inventory plugin: lấy máy EC2 qua AWS API

Giả sử đội DevOps chạy máy web ở AWS EC2 và chỉ muốn quản lý các instance **đang chạy**, được gắn tag `Environment=production`. Ta có thể dùng inventory plugin thuộc collection `amazon.aws`.

### 4.1. Điều kiện tiên quyết

Trên control node, cần có:

- `ansible-core` và phiên bản collection `amazon.aws` phù hợp với nhau.
- Các thư viện Python SDK mà phiên bản plugin yêu cầu, thường là `boto3` và `botocore`, trong môi trường Python chạy Ansible.
- Cơ chế xác thực AWS hợp lệ với quyền **đọc metadata EC2** tại khu vực cần truy vấn; có thể là IAM role của runner hoặc phương thức credential được hỗ trợ.
- Đường mạng từ control node tới AWS API và từ runner tới địa chỉ quản trị của các instance đích.

Ví dụ lệnh cài collection:

```bash
ansible-galaxy collection install amazon.aws
ansible-galaxy collection list amazon.aws
```

Trong dự án thực tế, nên khai báo và khóa **phiên bản collection đã kiểm thử** trong `requirements.yml`, thay vì để mỗi người tự cài bản mới nhất. Có thể tạo môi trường Python riêng cho công cụ triển khai để quản lý dependency của Ansible và AWS SDK. Các lệnh trong bài mang tính hướng dẫn; không thực hiện truy vấn AWS khi chưa có tài khoản, quyền truy cập và cấu hình mạng tương ứng.

### 4.2. Tệp cấu hình plugin

Tạo tệp `inventories/production.aws_ec2.yml`:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
  "tag:Environment": production
hostnames:
  - instance-id
compose:
  ansible_host: private_ip_address
keyed_groups:
  - key: tags.Environment
    prefix: env
  - key: tags.Role
    prefix: role
```

Giải thích từng phần:

1. `plugin: amazon.aws.aws_ec2` xác định plugin theo **Fully Qualified Collection Name (FQCN)**.
2. `regions` giới hạn khu vực AWS cần truy vấn; mỗi khu vực bổ sung có thể tăng chi phí và độ trễ truy vấn API.
3. `filters` chỉ chọn instance có trạng thái `running` và tag `Environment` bằng `production`.
4. `hostnames: [instance-id]` dùng instance ID làm tên logic trong inventory, tránh phụ thuộc hoàn toàn vào tag `Name` có thể trùng nhau.
5. `compose.ansible_host` ánh xạ địa chỉ kết nối sang `private_ip_address`. Control node phải có tuyến mạng tới các địa chỉ riêng đó, ví dụ runner trong VPC hoặc kết nối VPN phù hợp.
6. `keyed_groups` tạo nhóm động từ giá trị tag. Nếu các instance có `Role=web`, nhóm có thể mang tên dạng `role_web`; tag `Environment=production` có thể tạo `env_production`.

Tên file **phải phù hợp quy tắc nhận diện của plugin**. Với `amazon.aws.aws_ec2`, tệp YAML cấu hình cần có hậu tố `aws_ec2.yml` hoặc `aws_ec2.yaml`; `production.aws_ec2.yml` đáp ứng quy tắc này. Chỉ đổi tên thành `hosts.yml` có thể khiến Ansible không nhận diện file đó là cấu hình của plugin AWS EC2. Các plugin khác có thể dùng quy tắc nhận diện khác.

Ví dụ trên giả định instance có private IP và các tag được quản lý thống nhất. Nếu hạ tầng chỉ cho kết nối qua bastion, VPN hoặc SSM, phải thiết kế transport/đường truy cập tương ứng; inventory động **không tự giải quyết** việc kết nối tới máy đích.

### 4.3. Xem inventory trước khi dùng playbook

Chạy tại thư mục dự án:

```bash
# Xem các nhóm và host đã được plugin tạo ra
ansible-inventory -i inventories/production.aws_ec2.yml --graph

# Xem dữ liệu inventory đầy đủ khi cần kiểm tra biến
ansible-inventory -i inventories/production.aws_ec2.yml --list

# Kiểm tra nhóm máy mà playbook dự định tác động
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --list-hosts
```

Lệnh `ansible-inventory` chỉ **tải và trình bày inventory**, chưa cấu hình máy đích. Tùy plugin, việc này vẫn tạo truy vấn API tới nguồn cloud và có thể chịu quota/rate limit. Đầu ra `--list` có thể chứa IP, hostname, metadata hoặc biến có tính nhạy cảm; không tự động đưa toàn bộ JSON vào log công khai.

Ví dụ playbook tiêu thụ nhóm được tạo từ tag:

```yaml
---
- name: Cấu hình máy web production
  hosts: role_web
  become: true
  roles:
    - nginx_web
```

Playbook trên chỉ có thể chạy khi inventory thực tế tạo ra nhóm `role_web` và role `nginx_web` đã có trong dự án hoặc collection. Hãy **xác nhận bằng `--graph` và `--list-hosts`**, vì tên nhóm phụ thuộc dữ liệu tag, ký tự và thiết lập plugin. Đồng thời lưu ý instance chỉ có mặt trong inventory khi đáp ứng bộ lọc `Environment=production`; không nên suy rằng nhóm `role_web` từ nguồn này chứa máy của mọi môi trường.

## 5. Ví dụ inventory script: lấy máy từ CMDB nội bộ

Giả sử tổ chức có một API CMDB nội bộ `GET /api/v1/ansible-hosts`. API trả JSON dạng:

```json
{
  "hosts": [
    {
      "name": "web-prod-01",
      "address": "10.30.1.10",
      "environment": "production",
      "role": "web"
    },
    {
      "name": "worker-dev-01",
      "address": "10.40.1.21",
      "environment": "dev",
      "role": "worker"
    }
  ]
}
```

Đây là **hợp đồng API giả định của bài học**, không phải API chuẩn của Ansible. Trong hệ thống thật, cần thống nhất với đội sở hữu CMDB về xác thực, cấu trúc response, trạng thái máy, điều kiện chọn máy và dữ liệu được phép lộ vào inventory.

### 5.1. Script lấy danh sách host và trả JSON

Tạo tệp `inventories/cmdb_inventory.py`:

```python
#!/usr/bin/env python3
"""Inventory script: tải host từ CMDB rồi xuất JSON cho Ansible."""

import json
import os
import sys
from urllib.request import Request, urlopen


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def main():
    # Khi --list đã cung cấp đủ _meta.hostvars, Ansible không cần
    # gọi --host cho từng máy; vẫn hỗ trợ --host vì tương thích.
    if len(sys.argv) == 3 and sys.argv[1] == "--host":
        print("{}")
        return

    if len(sys.argv) != 2 or sys.argv[1] != "--list":
        fail("Cách dùng: cmdb_inventory.py --list | --host HOST")

    url = os.environ.get("CMDB_INVENTORY_URL", "")
    token = os.environ.get("CMDB_INVENTORY_TOKEN", "")
    if not url.startswith("https://") or not token:
        fail("Thiếu CMDB_INVENTORY_URL (HTTPS) hoặc CMDB_INVENTORY_TOKEN")

    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=10) as response:
            payload = json.load(response)
    except Exception:
        # Không in URL/token hoặc toàn bộ phản hồi lỗi ra log.
        fail("Không truy vấn hoặc phân tích được dữ liệu CMDB")

    if not isinstance(payload, dict) or not isinstance(payload.get("hosts"), list):
        fail("CMDB trả về định dạng không hợp lệ: cần đối tượng hosts[]")

    inventory = {"_meta": {"hostvars": {}}}
    for host in payload["hosts"]:
        if not isinstance(host, dict):
            fail("Bản ghi host không hợp lệ")

        try:
            name = host["name"]
            address = host["address"]
            environment = host["environment"]
            role = host["role"]
        except KeyError:
            fail("Bản ghi host thiếu name/address/environment/role")

        if not all(isinstance(value, str) and value for value in
                   (name, address, environment, role)):
            fail("Bản ghi host có giá trị không hợp lệ")

        if name in inventory["_meta"]["hostvars"]:
            fail("CMDB có tên host bị trùng")

        inventory["_meta"]["hostvars"][name] = {
            "ansible_host": address,
            "deployment_environment": environment,
            "service_role": role,
        }
        for group_name in (f"env_{environment}", f"role_{role}"):
            inventory.setdefault(group_name, {"hosts": []})["hosts"].append(name)

    print(json.dumps(inventory, ensure_ascii=False))


if __name__ == "__main__":
    main()
```

Đoạn script trên được viết để **giải thích giao diện inventory script**. Nó dùng thư viện chuẩn Python của control node, đọc URL/token từ biến môi trường, có timeout và trả lỗi qua `stderr`. Với môi trường thực tế, cần tăng cường kiểm tra dữ liệu đầu vào, chuẩn hóa tên host/group, xử lý phân trang, retry có giới hạn, TLS/CA, schema và giám sát API.

Chạy `--host` trả `{}` chỉ đúng trong ví dụ vì `--list` cung cấp **đầy đủ biến của mọi host** ở `_meta.hostvars`. Nếu script không cung cấp phần này, `--host <hostname>` phải tự trả đúng biến của host được yêu cầu; không được giả định `{}` luôn là kết quả đầy đủ.

### 5.2. Dạng JSON mà Ansible nhận được

Nếu CMDB trả hai bản ghi phía trên, đầu ra `--list` sẽ tương đương:

```json
{
  "_meta": {
    "hostvars": {
      "web-prod-01": {
        "ansible_host": "10.30.1.10",
        "deployment_environment": "production",
        "service_role": "web"
      },
      "worker-dev-01": {
        "ansible_host": "10.40.1.21",
        "deployment_environment": "dev",
        "service_role": "worker"
      }
    }
  },
  "env_production": {"hosts": ["web-prod-01"]},
  "role_web": {"hosts": ["web-prod-01"]},
  "env_dev": {"hosts": ["worker-dev-01"]},
  "role_worker": {"hosts": ["worker-dev-01"]}
}
```

Ý nghĩa cấu trúc:

- **Khóa nhóm** như `role_web` hoặc `env_production` là tên nhóm inventory; phần `hosts` liệt kê host thuộc nhóm.
- **`_meta.hostvars`** là bảng biến theo tên host, gồm địa chỉ kết nối `ansible_host` và metadata để dùng trong playbook.
- **`all`** là nhóm đặc biệt được Ansible xây dựng cho inventory, nên script ví dụ không cần liệt kê riêng nhóm đó.
- Tên nhóm và host phải ổn định, không trùng và không lấy trực tiếp từ dữ liệu thiếu kiểm soát. Dữ liệu API phải được kiểm tra trước khi đưa thành tên nhóm hoặc giá trị phục vụ triển khai.

### 5.3. Cấp quyền chạy và kiểm tra script

Trên control node Linux/Unix, cấp quyền thực thi và cấu hình thông tin truy cập CMDB bằng cơ chế bí mật của môi trường chạy:

```bash
# Tạo lệnh thực thi từ file script, cần có shebang ở dòng đầu
chmod 700 inventories/cmdb_inventory.py

# Giả sử CMDB_INVENTORY_URL và CMDB_INVENTORY_TOKEN
# đã được hệ thống CI hoặc secret manager cấp vào môi trường.

# Kiểm tra giao diện script trực tiếp
./inventories/cmdb_inventory.py --list
./inventories/cmdb_inventory.py --host web-prod-01

# Dùng script làm nguồn inventory của Ansible
ansible-inventory -i inventories/cmdb_inventory.py --graph
ansible-playbook -i inventories/cmdb_inventory.py \
  playbooks/site.yml --list-hosts
```

Trong ví dụ, tệp script phải chạy được trên **control node** và `stdout` chỉ được chứa JSON của inventory; nếu dùng `print` để ghi log ra `stdout`, Ansible sẽ không phân tích được JSON. Hãy ghi log hoặc chẩn đoán ra `stderr`, nhưng không bao giờ in token ra đó. `--list` và `--graph` có thể kéo dữ liệu từ CMDB nhiều lần nếu không có cache, do đó cần lưu ý quota và độ trễ.

Không lưu `CMDB_INVENTORY_TOKEN` trong mã nguồn, inventory, shell history hoặc log CI công khai. Nếu cấp token qua biến môi trường, bảo đảm phạm vi truy cập hẹp và vòng đời token phù hợp; lựa chọn secret manager là một cách hỗ trợ việc này.

## 6. Hai cơ chế được Ansible gọi như thế nào?

```mermaid
flowchart TD
    A["ansible-inventory / ansible-playbook -i <nguồn>"] --> B{"Nguồn inventory"}
    B -->|"YAML có plugin:"| C["Inventory plugin"]
    B -->|"Script có quyền thực thi"| D["External inventory script"]
    C --> E["Plugin truy vấn nguồn và thêm host/group/vars"]
    D --> F["Ansible gọi --list, đọc JSON stdout"]
    E --> G["Inventory được Ansible chuẩn hóa"]
    F --> G
    G --> H["Playbook chọn hosts và chạy task"]
```

Mỗi nguồn inventory nằm ở vị trí cụ thể trong quá trình **nạp inventory**. Một playbook sử dụng nhóm `role_web` không cần biết nhóm đó đến từ file INI tĩnh, plugin AWS EC2 hay script CMDB, miễn nhóm và biến đã được tạo đúng lúc Ansible chạy.

Tuy nhiên, các nguồn dữ liệu **không tự giống nhau về ý nghĩa**: plugin AWS EC2 có thể tạo tên host từ instance ID, còn script CMDB có thể dùng tên `web-prod-01`. Cùng một playbook `hosts: role_web` vẫn cần được kiểm tra trên dữ liệu của từng môi trường để tránh chọn nhầm máy.

## 7. Khi nào nên chọn plugin, khi nào chọn script?

| Tình huống | Lựa chọn khởi đầu phù hợp | Điều cần xác minh |
| --- | --- | --- |
| Máy ảo trên AWS EC2, Azure, GCP với plugin được duy trì | Inventory plugin từ collection phù hợp | Credential, quyền API, tag, SDK, phiên bản và tên nhóm |
| CMDB nội bộ có REST API riêng, ít trường và không có plugin phù hợp | Inventory script hoặc plugin tự phát triển | Hợp đồng API, JSON schema, timeout, cache, monitoring |
| Cùng một nguồn API được nhiều đội dùng lâu dài, cần cấu hình và kiểm thử chuẩn | Cân nhắc viết inventory plugin nội bộ | Chi phí viết plugin, tài liệu, bảo trì và phân phối collection |
| Có script inventory cũ đang chạy ổn định | Có thể tiếp tục dùng script rồi đánh giá chuyển đổi | Phiên bản runtime, quyền, bảo mật, tính đầy đủ của `_meta.hostvars` |
| Cần bổ sung nhóm từ biến có sẵn của inventory khác | Plugin `constructed` | Thứ tự nạp nguồn và biểu thức tạo nhóm/biến |

Trong nhiều dự án, **plugin là lựa chọn đầu tiên nếu đã có tích hợp đáng tin cậy**, vì có thể tái sử dụng bộ lọc, nhóm động, xác thực và cache do collection cung cấp. Script phù hợp khi nguồn dữ liệu đặc biệt, phần tích hợp nhỏ và đội ngũ chấp nhận trách nhiệm vận hành code tùy biến.

Việc lựa chọn phụ thuộc nhu cầu thực tế; **inventory plugin không thay thế inventory script bằng một quy tắc bắt buộc**. Có thể duy trì cả hai trong giai đoạn chuyển đổi hoặc ghép nhiều nguồn `-i`, nhưng khi cùng một host xuất hiện ở nhiều nguồn cần quản lý rõ ý nghĩa của biến và xung đột tên.

## 8. Lợi ích, giới hạn và rủi ro của inventory động

### 8.1. Tính mới của dữ liệu và cache

Với inventory động, một host chỉ xuất hiện theo dữ liệu nguồn tại thời điểm truy vấn hoặc dữ liệu cache. Nếu dùng cache, inventory có thể **trễ** so với trạng thái cloud/CMDB; nếu không dùng cache, mỗi lần chạy có thể tạo nhiều yêu cầu API, tăng thời gian khởi động và chạm giới hạn truy vấn.

Một số inventory plugin hỗ trợ tùy chọn cache và timeout; phải tra đúng phiên bản plugin để biết cách bật, vị trí lưu, thời hạn hiệu lực và cơ chế làm mới. **Cache inventory** khác với **fact cache**: inventory cache lưu danh sách host/biến do nguồn inventory cung cấp, còn fact cache lưu dữ liệu thu thập trên máy khi chạy module `setup` hoặc module thu thập facts.

Với script, nếu tự triển khai cache, phải quy định rõ TTL, cách vô hiệu hóa cache khi cần triển khai khẩn cấp, quyền truy cập và nguy cơ lộ metadata. Không được coi một lần chạy `--list-hosts` nhiều phút trước là chứng cứ chắc chắn rằng lần chạy thật sẽ chọn cùng tập host khi hạ tầng thay đổi liên tục.

### 8.2. Phân quyền truy cập nguồn API

Các credential dùng để **đọc thông tin inventory** phải có quyền tối thiểu cần thiết. Chẳng hạn, lấy metadata EC2 không đòi hỏi cấp quyền tạo/xóa instance. Credential được lưu và cấp ở control node hoặc runner, không cần đẩy lên các managed node chỉ để nạp inventory.

Sau khi lấy danh sách host, Ansible vẫn cần **credential kết nối máy đích** (SSH/WinRM hoặc transport phù hợp) và có thể cần quyền nâng cao để chạy task. Hai loại quyền này là độc lập: lấy được danh sách host từ cloud API không có nghĩa là SSH tới chúng thành công.

### 8.3. Bộ lọc đúng quan trọng hơn danh sách lớn

Thay vì truy vấn toàn bộ tài khoản cloud rồi dùng playbook lọc bằng điều kiện phức tạp, nên thu hẹp ngay tại nguồn khi plugin/API hỗ trợ, ví dụ chọn vùng, trạng thái `running`, tài khoản và tag môi trường. Tuy nhiên, cần kiểm tra quy ước tag và tránh tin rằng metadata từ nguồn khác luôn chính xác. Một instance gắn sai tag có thể lọt vào nhóm triển khai không mong muốn.

Khi có nhiều tài khoản, tổ chức, vùng hoặc namespace, cần định nghĩa ranh giới rõ cho từng nguồn inventory; áp dụng quy tắc đặt tên để không xảy ra trùng host hoặc trộn môi trường.

### 8.4. Khả năng dự đoán trong CI/CD

Trong pipeline triển khai, nên ghi nhận thời điểm nạp inventory, nguồn, phiên bản collection/script, commit cấu hình, bộ lọc và số host được chọn. Khi cần đối chiếu sau sự cố, những thông tin này giúp xác định **vì sao một host có hoặc không có mặt trong đợt triển khai**.

Mọi thông tin thu thập phải được xem xét quyền truy cập: file JSON inventory đầy đủ có thể chứa hostname nội bộ, IP và biến nhạy cảm. Giữ log có kiểm soát thay vì lưu tràn lan bản sao inventory.

## 9. Kiểm tra an toàn trước khi chạy nhiều máy

Một quy trình tối thiểu với inventory động nên gồm:

```bash
# 1. Xem danh sách nhóm/host thực tế từ nguồn inventory
ansible-inventory -i inventories/production.aws_ec2.yml --graph

# 2. Xem tập host của playbook dự kiến chạy
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --list-hosts

# 3. Kiểm tra cú pháp playbook
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --syntax-check

# 4. Xem trước thay đổi trên nhóm host đã được xác nhận
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --check --diff

# 5. Khi đã được phê duyệt, có thể giới hạn đợt đầu trên một host
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --limit i-0123456789abcdef0
```

Instance ID cuối chỉ là ví dụ; phải lấy **đúng tên host mà plugin thực sự tạo ra** từ kết quả `--graph`/`--list-hosts`. Nếu plugin dùng tên instance ID, `--limit` theo hostname hoặc IP khác có thể không chọn được máy. Hãy xác minh số host được chọn trước mỗi lần chạy thật, nhất là khi nguồn động hoặc cache có thể làm thay đổi tập host giữa các lệnh.

`--check` mô phỏng thay đổi trên các module hỗ trợ; `--diff` chỉ hiện khác biệt khi module hỗ trợ. Chúng không bảo đảm mọi thao tác hoặc mọi lỗi runtime đã được phát hiện. Với production, nên triển khai theo đợt nhỏ, giám sát kết quả và có phương án khôi phục. Nếu cần kết quả có thể tái lập chính xác, hãy quản lý một **snapshot inventory có kiểm soát** theo quy trình của hệ thống thay vì dựa vào việc truy vấn API nhiều lần sẽ luôn cho cùng tập máy.

## 10. Sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Tệp YAML plugin bị coi là inventory YAML tĩnh hoặc không tải được plugin | Tên tệp không đúng hậu tố mà plugin yêu cầu, thiếu collection, `plugin:` sai | Kiểm tra FQCN, tên file, collection đã cài và `ansible-inventory -i ... -vvv` |
| Plugin báo lỗi không tìm thấy dependency | Thiếu `boto3`, `botocore` hoặc thư viện khác trong Python của control node | Xác định môi trường chạy Ansible rồi cài đúng dependency và phiên bản hỗ trợ |
| Plugin gọi cloud API nhưng trả 0 host | Sai vùng, filter, tag, quyền API, tài khoản hoặc trạng thái instance | Kiểm tra điều kiện lọc và metadata thực tế bằng công cụ được phép sử dụng |
| Có host trong `--graph` nhưng playbook không kết nối được | Sai `ansible_host`, địa chỉ private không truy cập được, SSH key, bastion hoặc firewall | Kiểm tra routing, network, biến kết nối và quyền truy cập máy đích |
| Script bị báo JSON invalid | Script in log ra `stdout`, trả JSON sai cấu trúc hoặc xuất lỗi HTML từ API | Chạy trực tiếp `--list`; chỉ in JSON ra stdout, lỗi ra stderr |
| Script chạy trực tiếp được nhưng Ansible không thực thi | Thiếu shebang, quyền executable hoặc runtime không tồn tại trên control node | Kiểm tra quyền file, dòng `#!`, interpreter và cách gọi `-i` |
| `--host` bị gọi quá nhiều lần | Script thiếu hoặc không điền đủ `_meta.hostvars` | Trả hostvars đầy đủ trong `--list` để hạn chế truy vấn theo host |
| Nhóm `role_web` không tồn tại | Tag/field Role không có hoặc naming khác dự kiến | Dùng `--graph` và kiểm tra dữ liệu nguồn; tránh ghi cứng tên chưa xác nhận |
| Inventory khác nhau giữa hai lần chạy | Autoscaling, thay đổi tag, cache TTL hoặc API trả dữ liệu trễ | Ghi nhận snapshot, kiểm tra bộ lọc, cache và số host theo từng đợt |
| Script chậm hoặc thất bại ngắt quãng | API timeout, phân trang, rate limit, lỗi DNS/proxy | Thêm timeout, retry có giới hạn, phân trang và cache phù hợp; báo lỗi rõ ràng |

## 11. Bài tập thực hành

**Bài 1 — Chọn phương án:** Công ty có 300 VM được tạo/xóa tự động trên AWS. Bạn sẽ bắt đầu với inventory plugin hay tự viết inventory script? Nêu lý do, thông tin xác thực, tag và cách kiểm tra nhóm cần áp dụng.

**Bài 2 — Đọc JSON:** Trong kết quả `--list`, `_meta.hostvars` chứa địa chỉ kết nối của toàn bộ host. Hỏi Ansible có cần gọi `--host` cho mỗi máy hay không? Điều gì xảy ra nếu script chỉ in dòng log `Đang tải inventory...` trước JSON?

**Bài 3 — Tránh nhầm môi trường:** Plugin đang trả tất cả instance ở cả `dev` và `production` vào nhóm `role_web`. Bạn sẽ thay đổi bộ lọc hoặc cách đặt nhóm như thế nào để một playbook production không vô tình chọn máy dev?

**Bài 4 — API CMDB không ổn định:** CMDB đôi lúc trả HTTP 503 và có hơn 10.000 host, phân trang theo 500 bản ghi. Hãy chỉ ra những thành phần còn thiếu trong script ví dụ để sử dụng trong production và cách tránh xem inventory rỗng là thành công.

**Bài 5 — Tình huống cache:** Một instance vừa bị thay thế nhưng bộ nhớ cache inventory chưa hết hạn. Điều gì có thể xảy ra khi chạy `--limit` theo tên host cũ? Làm sao giảm nguy cơ dùng dữ liệu lỗi thời?

**Gợi ý đối chiếu:** (1) ưu tiên plugin AWS được duy trì, quyền API đọc tối thiểu, filter theo tag và `--graph`/`--list-hosts`. (2) có `_meta.hostvars` đầy đủ thì không cần truy vấn `--host` từng máy; log trên stdout làm hỏng JSON. (3) lọc ngay tại plugin bằng tag `Environment`, tách inventory hoặc nhóm theo môi trường và xác nhận số host. (4) cần phân trang, timeout, retry có giới hạn, xử lý lỗi rõ ràng, kiểm tra schema, cache/giám sát và exit khác 0 khi dữ liệu không hợp lệ. (5) cache có thể giữ host cũ; cần chiến lược TTL/làm mới, xác minh snapshot và danh sách máy trước triển khai.

## Tổng kết

Inventory động là cầu nối giữa **nguồn quản lý tài nguyên đang thay đổi** và các playbook quản lý cấu hình của Ansible. **Inventory plugin** tích hợp vào cơ chế inventory của Ansible và thường nhận cấu hình YAML theo schema của plugin, phù hợp khi có collection hỗ trợ nguồn cloud hay nền tảng cần quản lý. **Inventory script** là chương trình bên ngoài trả JSON theo giao diện `--list`/`--host`, hữu ích khi dữ liệu đến từ hệ thống nội bộ hoặc tích hợp đặc thù. Dù chọn cách nào, hãy kiểm tra dữ liệu host/group/vars, quyền API, phạm vi triển khai và ảnh hưởng của cache trước khi chạy playbook để giữ các lần tự động hóa DevOps nhất quán, có thể kiểm chứng và dễ vận hành.
