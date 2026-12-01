# Tổng hợp biến kết nối từ dữ liệu máy được phát hiện trong Ansible

## 1. Từ danh sách máy được phát hiện đến inventory dùng được

Khi hạ tầng thay đổi liên tục, việc tự ghi từng địa chỉ IP vào inventory tĩnh nhanh chóng trở nên thiếu chính xác: máy ảo được tạo hoặc xóa, IP thay đổi, các máy được chuyển môi trường và nhóm vận hành mở rộng. **Dynamic inventory (inventory động)** cho phép Ansible lấy danh sách host từ một nguồn như API cloud, hệ thống quản lý máy chủ, CMDB hoặc hệ thống triển khai.

Tuy nhiên, chỉ biết “có máy nào” chưa đủ để Ansible kết nối đúng. Mỗi host được phát hiện còn cần được **tổng hợp thông tin kết nối** thành các biến inventory phù hợp. Ví dụ, một API trả về mã máy, IP nội bộ, hệ điều hành, trạng thái, nhãn môi trường và chính sách truy cập; Ansible cần một tên host ổn định, địa chỉ có thể truy cập và phương thức đăng nhập tương ứng.

Luồng xử lý điển hình:

~~~mermaid
flowchart TD
    DISCOVERY["API / Cloud / CMDB<br/>Thông tin máy được phát hiện"]
    FILTER["Lọc: scope, trạng thái, nhãn quản lý"]
    ID["Xác định tên host duy nhất<br/>inventory_hostname"]
    MAP["Chuẩn hóa thông tin kết nối<br/>ansible_host, ansible_user, ansible_port..."]
    GROUP["Tạo nhóm từ thuộc tính<br/>env_prod, env_stage, os_linux..."]
    INVENTORY["Inventory đã tổng hợp<br/>groups + hostvars"]
    EXEC["Playbook chọn host<br/>và kết nối tới managed nodes"]
    DISCOVERY --> FILTER --> ID --> MAP --> GROUP --> INVENTORY --> EXEC
~~~

Hai cách phổ biến để tạo inventory động là:

- **Inventory plugin**: Ansible nạp plugin của nhà cung cấp hoặc collection, plugin truy vấn nguồn dữ liệu và tạo host, group cùng biến. Đây thường là lựa chọn ưu tiên khi đã có plugin phù hợp.
- **Inventory script**: Một chương trình xuất JSON theo định dạng Ansible yêu cầu; phù hợp khi nguồn dữ liệu đặc thù hoặc cần logic tổng hợp riêng.

Bài này tập trung vào việc **biến dữ liệu máy được phát hiện thành biến kết nối và nhóm host chính xác**, đồng thời giải thích cách kiểm chứng kết quả trước khi áp dụng playbook, role hoặc template Jinja2 lên nhiều máy.

## 2. Phân biệt dữ liệu nguồn, tên host và biến kết nối

Giả sử hệ thống quản lý VM trả về một bản ghi:

~~~json
{
  "id": "vm-prod-21",
  "state": "running",
  "managed": true,
  "os_family": "linux",
  "environment": "prod",
  "private_ip": "10.20.1.21",
  "public_ip": "198.51.100.21",
  "connection_profile": "linux_standard"
}
~~~

Đây là **metadata của nguồn phát hiện**, chưa phải các biến Ansible. Ta cần quyết định cách ánh xạ:

| Trường nguồn | Ý nghĩa | Cách dùng trong inventory |
|---|---|---|
| `id` | Định danh duy nhất của VM trong phạm vi phát hiện | Có thể dùng làm `inventory_hostname` |
| `state` | Tình trạng máy | Chỉ chọn máy phù hợp, thường là `running` |
| `managed` | Máy có thuộc phạm vi được Ansible quản lý? | Lọc trước khi tạo host |
| `os_family` | Loại hệ điều hành | Chọn loại kết nối, nhóm và profile |
| `environment` | Môi trường quản lý | Tạo nhóm như `env_prod`, `env_stage` |
| `private_ip` | IP nội bộ | Ứng viên cho `ansible_host` nếu control node truy cập được |
| `public_ip` | IP công khai | Không tự dùng làm đích kết nối chỉ vì trường này tồn tại |
| `connection_profile` | Tên chính sách kết nối đã thống nhất | Tra bảng profile để chọn user, port và connection |

Kết quả có thể là:

~~~yaml
# Minh họa hostvars của vm-prod-21
ansible_host: 10.20.1.21
ansible_connection: ssh
ansible_user: automation
ansible_port: 22
deployment_env: prod
discovered_id: vm-prod-21
~~~

Tên host logic `vm-prod-21` là **inventory hostname**. `ansible_host` là địa chỉ được connection plugin sử dụng để kết nối; hai giá trị không cần trùng nhau. Một số biến có tiền tố `ansible_` ảnh hưởng trực tiếp đến cách Ansible thực thi, còn `deployment_env` và `discovered_id` là biến dữ liệu do hệ thống đặt tên.

> Các địa chỉ IP và tên VM trong bài là dữ liệu minh họa. `198.51.100.0/24` là dải dành cho tài liệu; các địa chỉ riêng `10.x.x.x` chỉ có thể truy cập nếu môi trường mạng thực tế cho phép.

## 3. Những biến kết nối cần biết

| Biến Ansible | Chức năng | Lưu ý khi tổng hợp |
|---|---|---|
| `ansible_host` | Địa chỉ hoặc DNS đích | Phải có tuyến mạng phù hợp từ control node hoặc từ điểm thực hiện kết nối |
| `ansible_connection` | Connection plugin, ví dụ `ssh` hoặc `winrm` | Chọn theo hệ thống đích và cách quản trị |
| `ansible_user` | Tài khoản kết nối | Lấy từ chính sách quản trị đáng tin cậy; tránh nhận tùy ý từ tag không kiểm soát |
| `ansible_port` | Cổng kết nối | Có thể giữ giá trị mặc định của plugin nếu không cần ghi đè |
| `ansible_ssh_private_key_file` | Đường dẫn tệp khóa SSH phía control node | Chỉ sử dụng đường dẫn tồn tại trong môi trường thực thi, bảo vệ quyền truy cập |
| `ansible_ssh_common_args` | Tùy chọn bổ sung cho kết nối SSH, như cấu hình ProxyJump | Phải quản lý cẩn thận cú pháp và nguồn dữ liệu |
| `ansible_become`, `ansible_become_user` | Quy định nâng quyền sau khi kết nối | Là quyết định quyền thực thi, không đồng nghĩa với tài khoản SSH |
| `ansible_python_interpreter` | Python interpreter dùng cho module Python trên host đích | Chỉ đặt khi có thông tin đáng tin cậy; có thể để Ansible tự phát hiện |

Với Windows, connection plugin có thể là `winrm` hoặc `psrp` cùng cổng, phương thức xác thực và thiết lập TLS tương ứng. Với thiết bị mạng, có thể cần plugin như `ansible.netcommon.network_cli` hoặc `ansible.netcommon.httpapi` và biến `ansible_network_os`. Không nên gán `ssh` hoặc `ansible_python_interpreter` cho mọi host bất kể loại hệ thống.

### Khi nào cần đặt `ansible_host`?

Giả sử inventory hostname là `vm-prod-21` nhưng DNS không phân giải tên này. Nếu ta đặt:

~~~yaml
ansible_host: 10.20.1.21
~~~

Ansible sẽ dùng `10.20.1.21` làm đích kết nối khi dùng connection plugin tương ứng. Tên `vm-prod-21` vẫn được dùng trong `hosts`, `--limit` và `inventory_hostname`.

Nếu tên host đã là DNS truy cập được và phù hợp với chính sách kết nối, có thể không cần đặt `ansible_host`. Việc thêm quá nhiều biến kết nối không cần thiết làm tăng số nơi có thể gây xung đột.

### Chọn IP nào khi một máy có nhiều giao diện?

Một VM có thể có IP quản trị, IP ứng dụng, IP public và nhiều network interface. Không có quy tắc “lấy IP đầu tiên” nào đúng cho mọi hệ thống. Cần xác định **đường đi mạng từ control node**:

1. Nếu control node chạy trong cùng mạng riêng hoặc qua VPN, thường chọn IP quản trị/private IP phù hợp.
2. Nếu chỉ truy cập qua bastion, thiết kế SSH ProxyJump/connection plugin theo chính sách thay vì tự đổi sang IP public.
3. Nếu bắt buộc dùng public IP, phải có chấp thuận và chính sách truy cập mạng tương ứng; không chọn public IP làm phương án dự phòng vô điều kiện.
4. Nếu không tìm được địa chỉ có thể sử dụng, đánh dấu host không hợp lệ hoặc loại host theo chính sách rõ ràng, đồng thời ghi nhận lý do.

Việc một API trả về `private_ip` **không chứng minh** IP đó đang có thể truy cập. Khả năng kết nối còn phụ thuộc route, firewall, security group, DNS, VPN và thông tin xác thực.

## 4. Thiết kế quy tắc tổng hợp trước khi viết code

Một chính sách tổng hợp tốt phải tách rõ dữ liệu quan sát được khỏi những quyết định vận hành.

| Bước | Câu hỏi | Quyết định minh họa |
|---|---|---|
| Phạm vi | Host nào được quyền xuất hiện trong inventory này? | Chỉ máy `managed=true` và `state=running` |
| Định danh | Host sẽ có tên duy nhất, ổn định ra sao? | Dùng `id` của VM, hoặc kết hợp vùng/tài khoản nếu ID không duy nhất toàn cục |
| Hệ điều hành | Có thể áp dụng profile nào? | `os_family=linux` dùng profile SSH đã được phê duyệt |
| Đích kết nối | Địa chỉ nào đi được từ control node? | Chọn `private_ip` từ mạng quản trị đã biết |
| Tài khoản/cổng | Nguồn đáng tin nào cung cấp chúng? | Tra bảng `connection_profile` được kiểm soát |
| Nhóm | Dùng thuộc tính nào để chọn play/role? | `env_prod`, `env_stage`, `os_linux` |
| Kiểm tra | Nếu dữ liệu thiếu, trùng hoặc bất hợp lý thì sao? | Báo lỗi có định danh nguồn; không âm thầm kết nối địa chỉ khác |

Một số nguyên tắc:

- **Chuẩn hóa tên trước khi tạo nhóm**: giá trị tag có thể có dấu cách, ký tự không phù hợp hoặc khác chữ hoa/chữ thường. Tạo nhóm theo một quy tắc có kiểm soát.
- **Giữ định danh host ổn định**: nếu chỉ dùng IP làm tên host, mỗi lần đổi IP có thể khiến Ansible xem đó là host mới. Nếu mã VM có thể trùng giữa tài khoản/vùng, kết hợp thêm định danh phạm vi.
- **Không coi metadata là bí mật đáng tin**: tag do nhiều người có thể sửa không nên tự động trở thành tài khoản đặc quyền hoặc chuỗi tùy chọn SSH.
- **Không trộn chính sách truy cập với thuộc tính kinh doanh**: tag `Environment=prod` có thể quyết định nhóm; nó không tự cấp quyền đăng nhập production.
- **Không bỏ qua host trùng tên**: hai bản ghi có cùng inventory hostname cần được xử lý rõ ràng, tránh mất một máy hoặc gộp nhầm biến.

## 5. Ví dụ hoàn chỉnh: từ dữ liệu khám phá đến JSON inventory

Để thấy rõ việc tổng hợp, ta xây dựng một **inventory script minh họa** đọc bản chụp dữ liệu JSON. Cách này phù hợp cho bài học mà không cần tài khoản cloud, API hay máy SSH thật. Trong hệ thống thực tế, nguồn đầu vào sẽ đến từ API/CMDB hoặc được thay bằng inventory plugin có sẵn.

### 5.1. Dữ liệu phát hiện `discovered.json`

~~~json
{
  "instances": [
    {
      "id": "vm-prod-21",
      "state": "running",
      "managed": true,
      "os_family": "linux",
      "environment": "prod",
      "private_ip": "10.20.1.21",
      "public_ip": "198.51.100.21",
      "connection_profile": "linux_standard"
    },
    {
      "id": "vm-stage-07",
      "state": "running",
      "managed": true,
      "os_family": "linux",
      "environment": "stage",
      "private_ip": "10.30.2.7",
      "public_ip": null,
      "connection_profile": "linux_custom_ssh"
    },
    {
      "id": "vm-old-09",
      "state": "stopped",
      "managed": true
    }
  ]
}
~~~

Hai máy đang chạy được quản lý; máy `vm-old-09` bị loại vì đã dừng. Giả sử hai VM Linux thuộc mạng private có thể truy cập từ control node, còn hai profile kết nối được đội hạ tầng quản lý:

| Profile | Connection | User | Port |
|---|---|---|---|
| `linux_standard` | `ssh` | `automation` | 22 |
| `linux_custom_ssh` | `ssh` | `ops` | 2222 |

Chính sách này là ví dụ để làm rõ việc tổng hợp; trên môi trường thật, cổng SSH phải đúng với dịch vụ đang chạy và các quy tắc firewall.

### 5.2. Inventory script `inventory_dynamic.py`

~~~python
#!/usr/bin/env python3
"""Ví dụ dạy học: tạo dynamic inventory từ discovered.json."""

import json
import sys
from pathlib import Path


PROFILES = {
    "linux_standard": {
        "ansible_connection": "ssh",
        "ansible_user": "automation",
        "ansible_port": 22,
    },
    "linux_custom_ssh": {
        "ansible_connection": "ssh",
        "ansible_user": "ops",
        "ansible_port": 2222,
    },
}
ALLOWED_ENVIRONMENTS = {"prod", "stage"}


def build_inventory(instances):
    hostvars = {}
    group_hosts = {
        "os_linux": [],
        "env_prod": [],
        "env_stage": [],
    }

    for vm in instances:
        if vm.get("state") != "running" or vm.get("managed") is not True:
            continue

        host_name = vm.get("id")
        if not host_name or not isinstance(host_name, str):
            raise ValueError("Host đang chạy thiếu id hợp lệ")
        if host_name in hostvars:
            raise ValueError(f"Trùng inventory hostname: {host_name}")

        if vm.get("os_family") != "linux":
            raise ValueError(f"{host_name}: chưa có profile cho hệ điều hành")

        environment = vm.get("environment")
        if environment not in ALLOWED_ENVIRONMENTS:
            raise ValueError(f"{host_name}: môi trường không hợp lệ")

        private_ip = vm.get("private_ip")
        if not private_ip:
            raise ValueError(f"{host_name}: không có IP quản trị")

        profile_name = vm.get("connection_profile")
        if profile_name not in PROFILES:
            raise ValueError(f"{host_name}: profile kết nối không được phép")

        hostvars[host_name] = {
            **PROFILES[profile_name],
            "ansible_host": private_ip,
            "discovered_id": host_name,
            "deployment_env": environment,
        }
        group_hosts["os_linux"].append(host_name)
        group_hosts[f"env_{environment}"].append(host_name)

    inventory = {
        "_meta": {"hostvars": hostvars},
        "all": {"children": list(group_hosts)},
    }
    for group_name, hosts in group_hosts.items():
        inventory[group_name] = {"hosts": hosts}
    return inventory


def main():
    data_path = Path(__file__).with_name("discovered.json")
    instances = json.loads(data_path.read_text(encoding="utf-8"))["instances"]
    inventory = build_inventory(instances)
    arguments = sys.argv[1:]

    if arguments == ["--list"]:
        print(json.dumps(inventory))
    elif len(arguments) == 2 and arguments[0] == "--host":
        print(json.dumps(inventory["_meta"]["hostvars"].get(arguments[1], {})))
    else:
        raise SystemExit("Dùng --list hoặc --host HOST_NAME")


if __name__ == "__main__":
    main()
~~~

Script làm những việc quan trọng:

1. Lọc máy dừng hoặc chưa được đánh dấu quản lý.
2. Xác minh các trường tối thiểu của từng máy được nhận.
3. Dùng `id` làm inventory hostname và kiểm tra trùng tên.
4. Dùng private IP làm `ansible_host` theo giả định về mạng quản trị.
5. Tra bảng profile tin cậy để tạo `ansible_connection`, `ansible_user`, `ansible_port`.
6. Tạo các nhóm `os_linux`, `env_prod`, `env_stage`, trả hostvars trong `_meta.hostvars`.

Script dùng `--list` để xuất toàn bộ inventory. Khi có `_meta.hostvars`, Ansible có thể lấy biến các host mà không cần gọi lại script cho từng host. Nhánh `--host` được hỗ trợ để minh họa giao diện script inventory.

### 5.3. Hình dạng JSON đầu ra

Khi gọi `--list`, inventory thu được tương đương:

~~~json
{
  "_meta": {
    "hostvars": {
      "vm-prod-21": {
        "ansible_connection": "ssh",
        "ansible_user": "automation",
        "ansible_port": 22,
        "ansible_host": "10.20.1.21",
        "discovered_id": "vm-prod-21",
        "deployment_env": "prod"
      },
      "vm-stage-07": {
        "ansible_connection": "ssh",
        "ansible_user": "ops",
        "ansible_port": 2222,
        "ansible_host": "10.30.2.7",
        "discovered_id": "vm-stage-07",
        "deployment_env": "stage"
      }
    }
  },
  "all": {"children": ["os_linux", "env_prod", "env_stage"]},
  "os_linux": {"hosts": ["vm-prod-21", "vm-stage-07"]},
  "env_prod": {"hosts": ["vm-prod-21"]},
  "env_stage": {"hosts": ["vm-stage-07"]}
}
~~~

JSON này tách hai phần:

- **Cấu trúc group**: Ansible biết mỗi host thuộc nhóm nào và play có thể dùng `hosts: env_prod`, `hosts: os_linux`.
- **Hostvars**: Ansible biết các thông số kết nối và thuộc tính riêng của từng host. `ansible_host` và `ansible_user` là biến có ý nghĩa đặc biệt, còn `deployment_env` có thể được dùng trong điều kiện hoặc template.

Máy `vm-old-09` không xuất hiện vì đã bị lọc. Trong thực tế, nếu một máy biến mất khỏi nguồn hoặc không còn thỏa điều kiện, nó cũng có thể không xuất hiện trong inventory ở lần nạp tiếp theo.

### 5.4. Thử trên máy học mà không kết nối host thật

Tạo hai tệp `discovered.json` và `inventory_dynamic.py` trong cùng thư mục rồi chạy từ môi trường Linux/WSL có Python 3 và Ansible:

~~~bash
# Ansible nhận diện script inventory thực thi được
chmod +x inventory_dynamic.py

# Xem inventory đã được biến đổi
ansible-inventory -i ./inventory_dynamic.py --graph
ansible-inventory -i ./inventory_dynamic.py --list
ansible-inventory -i ./inventory_dynamic.py --host vm-prod-21

# Chỉ liệt kê host thuộc production, không kết nối SSH
ansible -i ./inventory_dynamic.py env_prod --list-hosts
~~~

Bạn sẽ thấy hai host đang chạy: `vm-prod-21` trong `env_prod` và `vm-stage-07` trong `env_stage`; cả hai thuộc `os_linux`. Các lệnh ở trên đọc và liệt kê inventory, không yêu cầu các IP minh họa phải truy cập được. Nếu muốn dùng inventory với playbook thực, cần thay dữ liệu minh họa bằng máy thật và cấu hình kết nối phù hợp.

> Ví dụ đọc một bản chụp JSON nhằm diễn giải phép biến đổi. Trong hệ thống production, dữ liệu cần được lấy từ nguồn phát hiện hiện hành, có xử lý lỗi API, giới hạn truy cập, vòng đời cache, ghi log và kiểm thử phù hợp. Nếu nguồn đã có inventory plugin ổn định, thường nên dùng plugin thay vì tự duy trì script.

## 6. Tổng hợp bằng inventory plugin thay cho script riêng

Nhiều collection cung cấp inventory plugin để lấy dữ liệu cloud và chuyển trực tiếp thành hostvars/group. Ví dụ minh họa với plugin `amazon.aws.aws_ec2` (cần collection `amazon.aws`, thư viện và quyền AWS thích hợp):

~~~yaml
# inventories/cloud.aws_ec2.yml
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
  tag:ManagedBy: ansible
  tag:OsFamily: linux
hostnames:
  - instance-id
compose:
  ansible_host: private_ip_address
keyed_groups:
  - key: tags.Environment
    prefix: env
~~~

Ý nghĩa các phần:

- `plugin` chọn nguồn inventory; tên tệp phải phù hợp yêu cầu nhận diện của plugin.
- `regions` và `filters` giới hạn tập instance được phát hiện, ở đây chỉ các instance đang chạy và có tag quản lý/hệ điều hành phù hợp.
- `hostnames` chọn định danh instance làm inventory hostname.
- `compose` tạo `ansible_host` từ địa chỉ private IP do plugin cung cấp.
- `keyed_groups` tạo nhóm từ tag `Environment`, ví dụ `env_prod` nếu giá trị tag là `prod` và tên được chuẩn hóa theo quy tắc plugin.

Cấu hình này minh họa cách **ánh xạ metadata thành biến**, không tự bảo đảm rằng private IP đi được từ control node hoặc tài khoản đăng nhập đã đúng. Với hai máy cùng họ Linux, có thể dùng `group_vars` hoặc profile đã kiểm soát để đặt thêm thông tin SSH:

~~~yaml
# group_vars/all.yml (chỉ phù hợp nếu mọi host của inventory này đều dùng SSH)
ansible_connection: ssh
ansible_user: automation
~~~

Nếu nhóm máy có user, cổng SSH hoặc hệ điều hành khác nhau, hãy tạo nhóm riêng và thiết lập biến phù hợp từng nhóm, hoặc dùng `compose` khi có dữ liệu nguồn đáng tin và plugin hỗ trợ biểu thức tương ứng. Không áp dụng chung cấu hình Linux cho một inventory chứa cả Windows hoặc thiết bị mạng.

~~~bash
# Kiểm tra inventory plugin với quyền cloud đã cấu hình
ansible-inventory -i inventories/cloud.aws_ec2.yml --graph
ansible-inventory -i inventories/cloud.aws_ec2.yml --list
~~~

Kết quả cụ thể còn phụ thuộc phiên bản plugin, dữ liệu API, quyền đọc instance và tag. Giá trị `ansible_host`, thành viên nhóm và hostnames cần được kiểm tra trực tiếp trên inventory đã tạo. Không lưu access key cloud trực tiếp vào tệp inventory; dùng cơ chế cung cấp danh tính phù hợp cho môi trường thực thi.

## 7. Kết hợp hostvars động với group_vars, playbook và role

Inventory động không buộc mọi biến phải được tổng hợp thành hostvar. Một cách phân chia dễ quản lý:

| Loại dữ liệu | Nguồn đề xuất | Ví dụ |
|---|---|---|
| Định danh và đích kết nối thay đổi theo VM | Nguồn phát hiện → hostvars | `ansible_host`, `discovered_id` |
| Thuộc tính gắn với máy hoặc nhóm | Metadata nguồn → hostvars/groups | `deployment_env`, `env_prod` |
| Chính sách đồng nhất theo nhóm | `group_vars` | `ansible_user`, `ansible_connection` |
| Thông số chức năng của ứng dụng | Role defaults/vars và play vars | `nginx_listen_port` |
| Bí mật | Vault hoặc nguồn bí mật được kiểm soát | Mật khẩu, token, khóa |

Một playbook sử dụng nhóm được tạo:

~~~yaml
# site.yml
- name: Cấu hình máy Linux production được phát hiện
  hosts: "env_prod:&os_linux"
  become: true
  tasks:
    - name: Hiển thị tên logic và địa chỉ kết nối
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          connection_target: "{{ ansible_host }}"
          environment: "{{ deployment_env }}"
~~~

Pattern `env_prod:&os_linux` là **giao** của hai nhóm: chỉ những host đồng thời thuộc production và Linux mới được chọn. Biến `inventory_hostname` giữ tên logic của host, còn `ansible_host` lấy từ hostvars được tổng hợp.

Nếu playbook cần triển khai ứng dụng, thay task debug bằng role và module tương ứng sau khi xác minh host và quyền kết nối. Dùng thêm `--limit` để thử trên một host hoặc một nhóm nhỏ khi triển khai thực tế.

### Độ ưu tiên biến khi có nhiều nguồn

Biến kết nối được tạo trong **hostvars** có thể có độ ưu tiên cao hơn tùy chọn dòng lệnh thông thường. Ví dụ:

~~~bash
ansible-playbook -i ./inventory_dynamic.py site.yml -u temporary_user
~~~

Trong ví dụ script, hostvar `ansible_user: automation` của `vm-prod-21` có thể ghi đè lựa chọn `-u temporary_user`. Đây là điểm thường gây nhầm khi người vận hành tưởng tùy chọn `-u` chắc chắn thắng.

Nếu một biến được đặt cả ở `group_vars` và hostvars cùng tên, giá trị host thường ưu tiên hơn biến của nhóm trong cùng ngữ cảnh inventory. Play/task vars, role vars và đặc biệt `--extra-vars` có thể thay đổi kết quả theo hệ thống ưu tiên biến của Ansible. Vì vậy, nên xác định trước **mỗi loại giá trị được sở hữu bởi nguồn nào** để tránh xung đột.

Không dùng `-e ansible_password=...` với mật khẩu rõ trên dòng lệnh: lịch sử shell hoặc công cụ quan sát tiến trình có thể làm lộ bí mật.

## 8. Kiểm chứng dữ liệu, kết nối và phạm vi chạy

### 8.1. Kiểm tra inventory trước khi kết nối

~~~bash
ansible-inventory -i ./inventory_dynamic.py --graph
ansible-inventory -i ./inventory_dynamic.py --host vm-prod-21
ansible-inventory -i ./inventory_dynamic.py --list

# Kiểm tra host pattern sẽ chọn những ai
ansible -i ./inventory_dynamic.py 'env_prod:&os_linux' --list-hosts

# Kiểm tra play nào chọn những host nào
ansible-playbook -i ./inventory_dynamic.py site.yml --list-hosts
~~~

Trong kết quả cần xác nhận:

1. Tên host có duy nhất và ổn định không?
2. Mọi host có thuộc phạm vi quản lý mong muốn không? Có máy đã dừng bị đưa vào không?
3. `ansible_host` có đúng mạng quản trị, đúng giao diện cần kết nối không?
4. `ansible_connection`, `ansible_user`, `ansible_port` có hợp với máy đích không?
5. Có host nào bị gán sai nhóm môi trường hoặc hệ điều hành không?

Lệnh `ansible-inventory` giúp thấy kết quả inventory; nó không chứng minh kết nối SSH hay WinRM thành công. Dữ liệu hiển thị có thể chứa biến nhạy cảm nếu nguồn inventory có bí mật, nên không xuất nguyên đầu ra lên hệ thống log công khai.

### 8.2. Kiểm tra kết nối khi có máy thật

Sau khi thay IP và user minh họa bằng thông tin hợp lệ, có thể thử trên một host:

~~~bash
# Dùng trên một host Linux thật có SSH và Python phù hợp
ansible -i ./inventory_dynamic.py vm-prod-21 \
  -m ansible.builtin.ping
~~~

`ansible.builtin.ping` kiểm tra Ansible có thể kết nối và thực thi module Python trên host đích, không phải lệnh ICMP ping. Nếu báo `UNREACHABLE`, xem lại route, firewall, cổng, tài khoản/khóa và plugin kết nối trước khi sửa task/role.

Khi kiểm tra triển khai:

~~~bash
ansible-playbook -i ./inventory_dynamic.py site.yml \
  --limit vm-prod-21 --syntax-check

ansible-playbook -i ./inventory_dynamic.py site.yml \
  --limit vm-prod-21 --check --diff
~~~

`--check` và `--diff` chỉ dự đoán thay đổi khi module và action hỗ trợ. Chúng không bảo đảm phát hiện lỗi mạng, lỗi xác thực hoặc mọi tác dụng phụ của task tùy ý.

### 8.3. Log và tính mới của inventory

Dynamic inventory phụ thuộc độ mới và tính đầy đủ của dữ liệu nguồn. Nếu plugin hoặc hệ thống trung gian có cache, kết quả vừa đọc có thể chưa phản ánh một VM mới tạo hoặc mới xóa. Cần biết thời hạn cache, thời điểm cập nhật nguồn và cách làm mới của **plugin cụ thể** đang dùng.

Khi vận hành production, nên ghi nhận tối thiểu số host phát hiện, số host được chọn, số host bị loại theo lý do và lỗi API. Không đưa mật khẩu, khóa hoặc toàn bộ metadata nhạy cảm vào log. Một thay đổi bất thường về số lượng host có thể là tín hiệu cần dừng triển khai để xác minh phạm vi.

## 9. Những sai lầm phổ biến khi tổng hợp biến kết nối

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Play không chọn VM vừa phát hiện | Tên host/group khác với pattern, cache cũ hoặc VM bị lọc | Xem `--graph`, `--host`, điều kiện lọc và độ mới của nguồn |
| Host được chọn nhưng `UNREACHABLE` | IP không đi được từ control node, sai port/user, firewall hoặc khóa | Kiểm tra tuyến mạng, `ansible_host` và profile kết nối |
| Kết nối tới IP public dù có mạng private | Dùng `public_ip` làm fallback tự động | Xây dựng quy tắc chọn đích được kiểm soát; không fallback tùy tiện |
| Hai VM bị gộp thành một host | Alias trùng giữa vùng/tài khoản hoặc tên không ổn định | Dùng định danh duy nhất theo phạm vi và báo lỗi khi trùng |
| Cùng một máy bị áp dụng task hai lần | Hai alias khác nhau trỏ tới cùng đích | Chuẩn hóa định danh và kiểm tra ánh xạ trùng |
| Lệnh `-u` dường như không có hiệu lực | Inventory có `ansible_user` ưu tiên cao hơn | Kiểm tra hostvars và quyết định nguồn sở hữu biến |
| VM Windows bị thử bằng SSH/Linux module | Phân loại hệ điều hành sai hoặc ép một profile cho tất cả | Dùng loại connection/profile phù hợp, tách nhóm rõ ràng |
| Inventory script tạo JSON nhưng Ansible không nạp | Script thiếu quyền thực thi, lỗi JSON, lỗi khi đọc API hoặc đường dẫn | Kiểm tra khả năng thực thi và đầu ra `--list` |
| Có máy đã dừng trong danh sách chạy | Thiếu bộ lọc trạng thái hoặc dữ liệu nguồn cũ | Lọc trạng thái, kiểm soát cache và xác minh số lượng |
| Tài khoản cloud/token bị lộ | Ghi credential trực tiếp trong file hoặc log | Chuyển sang cơ chế quản lý danh tính/bí mật phù hợp |

## 10. Thực hành có kiểm soát

Có thể hoàn thành các bước dưới đây bằng dữ liệu JSON giả lập và lệnh đọc inventory, chưa cần đăng nhập vào máy đích:

1. Tạo `discovered.json` và `inventory_dynamic.py` theo mục 5; chạy `ansible-inventory -i ./inventory_dynamic.py --graph`.
2. Kiểm tra rằng `vm-prod-21` thuộc `env_prod` và `os_linux`, còn `vm-stage-07` thuộc `env_stage` và `os_linux`.
3. Chạy `ansible-inventory -i ./inventory_dynamic.py --host vm-stage-07` và xác minh `ansible_host=10.30.2.7`, `ansible_user=ops`, `ansible_port=2222`.
4. Đổi `state` của `vm-stage-07` thành `stopped`, nạp lại inventory và quan sát host biến mất khỏi nhóm; trả lại `running` để tiếp tục.
5. Đổi `private_ip` của `vm-prod-21` nhưng giữ nguyên `id`, rồi xác nhận alias không đổi còn `ansible_host` đã được cập nhật.
6. Thử bỏ `private_ip` hoặc tạo hai VM cùng `id` và quan sát script báo lỗi thay vì âm thầm chọn địa chỉ khác hoặc làm mất một bản ghi.
7. Với một môi trường thật đã được phê duyệt, thay nguồn snapshot bằng nguồn khám phá thích hợp, đối chiếu số host và thử kết nối trên một host trước khi chạy playbook với nhóm lớn.

Khi xây dựng dynamic inventory, hãy lần theo phép biến đổi **metadata phát hiện → host logic → địa chỉ/phương thức kết nối → hostvars và groups → host pattern của playbook**. Từng bước đều cần quy tắc rõ ràng và khả năng kiểm chứng. Nhờ đó, các role và playbook có thể tái sử dụng khi VM thay đổi liên tục mà vẫn kết nối đúng máy, đúng môi trường và đúng phạm vi được quản lý.
