# Cấu trúc namespace, collection, plugin và tên FQCN

> **Chương:** Collections  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — tự động hóa cấu hình hạ tầng bằng Ansible, từ inventory, kết nối, playbook, module và biến Jinja2 đến roles, collections, Ansible Vault, kiểm tra thay đổi và vận hành nhiều máy nhất quán.

## 1. Tại sao cần hiểu collection trước khi tái sử dụng Ansible ở quy mô lớn?

Ban đầu, một nhóm DevOps thường viết playbook gọi các module quen thuộc như `copy`, `template` hoặc `service`, rồi tạo role riêng cho từng ứng dụng. Khi nhiều dự án và đội ngũ dùng chung mã, câu hỏi mới xuất hiện: **role/module/plugin này thuộc nhóm nào, được cài từ đâu và phải gọi bằng tên gì để không nhầm với thành phần khác?**

Ansible dùng **collection** làm đơn vị đóng gói và phân phối nội dung tự động hóa. Bên trong collection có thể chứa roles, modules, các loại plugin khác, playbooks và tài liệu. **Namespace** là phần định danh tổ chức/nhà xuất bản; **Fully Qualified Collection Name (FQCN)** là tên đầy đủ giúp chỉ chính xác một thành phần thuộc collection nào.

Ví dụ, hai đội có thể cùng tạo module tên `check_port`. Gọi `check_port` đơn lẻ có thể gây mơ hồ tùy ngữ cảnh và thứ tự tìm kiếm. Gọi `acme.infra_ops.check_port` nói rõ module thuộc namespace `acme` và collection `infra_ops`.

Sau bài học, bạn sẽ:

- Phân biệt namespace, collection, plugin, role, module và FQCN.
- Đọc được cấu trúc thư mục chuẩn của một collection và ánh xạ đường dẫn thành tên gọi.
- Biết cách tham chiếu module, role và filter bằng FQCN trong playbook/Jinja2.
- Hiểu cách khởi tạo, đóng gói, cài đặt, tra cứu và xác minh collection.
- Phát hiện các lỗi phổ biến về đường dẫn, tên, phiên bản, thiếu dependency và xung đột tên ngắn.
- Áp dụng các khái niệm này khi duy trì Ansible automation trên nhiều máy/môi trường.

## 2. Phân biệt các khái niệm cốt lõi

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Namespace** | Không gian định danh của tổ chức/nhà xuất bản trong hệ sinh thái collection | `acme`, `community`, `ansible` |
| **Collection** | Gói nội dung Ansible có namespace và tên collection, dùng để phát hành và quản lý phiên bản | `acme.infra_ops`, `community.general` |
| **Plugin** | Thành phần mở rộng một khả năng của Ansible: module, lookup, filter, inventory, connection, callback, action… | Plugin module `check_port` |
| **Module** | Loại plugin thực hiện công việc trong task; đa số chạy trên managed node | `ansible.builtin.copy` |
| **Role** | Cấu trúc đóng gói các tasks, defaults, handlers, templates… cho một chức năng triển khai | `acme.infra_ops.node_banner` |
| **FQCN** | Tên đầy đủ dạng `namespace.collection.thành_phần` để xác định chính xác vị trí logic | `acme.infra_ops.check_port` |

Hãy hình dung:

~~~text
acme.infra_ops.check_port
│    │         │
│    │         └── Tên plugin module: check_port
│    └──────────── Tên collection: infra_ops
└───────────────── Namespace: acme
~~~

Collection có FQCN hai phần (`acme.infra_ops`), còn một plugin hoặc role bên trong thường có tên đầy đủ **ba phần** (`acme.infra_ops.check_port`). Đây là cách đặt tên logic; nó không phải địa chỉ SSH, tên máy trong inventory hay đường dẫn Python có thể import trực tiếp.

**Lưu ý về `ansible.builtin`:** các thành phần lõi đi kèm `ansible-core` được gọi qua namespace chuẩn như `ansible.builtin.copy` hoặc `ansible.builtin.template`. Không cần cài `ansible.builtin` từ Galaxy như một collection bên thứ ba thông thường.

### Role, collection và plugin liên hệ thế nào?

Một role có thể chứa nhiều task gọi các plugin/module. Một collection có thể chứa **nhiều role**, đồng thời cung cấp module hoặc filter riêng để các role và playbook sử dụng. Role là cách **tổ chức quy trình**, còn collection là cách **đóng gói, đặt tên và phân phối nội dung**.

Ví dụ một collection phục vụ vận hành Linux có thể gồm role `node_banner`, module `check_port` và filter `normalize_label`. Các thành phần ấy cùng chịu quản lý phiên bản, nhưng có nhiệm vụ khác nhau. Collection không tự cung cấp inventory, kết nối SSH hay quyền root: playbook và cấu hình thực thi vẫn quyết định sẽ vận hành trên máy nào và bằng quyền gì.

## 3. Cấu trúc thư mục: từ tên logic đến nội dung thật

Một dự án phát triển collection nội bộ có thể được tổ chức như sau:

~~~text
automation/
├── site.yml
├── inventory/
│   └── hosts.yml
└── collections/
    └── ansible_collections/
        └── acme/
            └── infra_ops/
                ├── galaxy.yml
                ├── README.md
                ├── meta/
                │   └── runtime.yml
                ├── plugins/
                │   ├── modules/
                │   │   └── check_port.py
                │   └── filter/
                │       └── normalize_label.py
                ├── roles/
                │   └── node_banner/
                │       ├── defaults/
                │       │   └── main.yml
                │       ├── tasks/
                │       │   └── main.yml
                │       └── meta/
                │           └── argument_specs.yml
                ├── docs/
                ├── tests/
                └── playbooks/
~~~

Trong ví dụ này:

- `automation/` là dự án chạy playbook; `site.yml` là playbook sử dụng collection.
- `collections/ansible_collections/` là cây thư mục dành cho các collection mà Ansible có thể phát hiện khi cấu hình đường dẫn phù hợp. Đối với cấu trúc minh họa, `collections/` nằm cạnh `site.yml`.
- `acme/` là thư mục namespace; `infra_ops/` là thư mục collection.
- `galaxy.yml` mô tả metadata phát hành: namespace, tên, phiên bản, tác giả, dependency…
- `plugins/` đặt mã của các loại plugin; **tên thư mục loại plugin** có ý nghĩa đối với loader của Ansible.
- `roles/` chứa các role; mỗi thư mục con là một role.
- `meta/runtime.yml` có thể mô tả phiên bản Ansible được hỗ trợ và cấu hình định tuyến plugin.
- `docs/`, `tests/` và `playbooks/` là những phần thường gặp để tài liệu hóa, kiểm thử và cung cấp ví dụ/tác vụ sử dụng.

Trong bản collection đã được build và cài đặt, bạn có thể thấy các tệp metadata sinh tự động như `MANIFEST.json`; đừng nhầm chúng với tệp nguồn `galaxy.yml` của bản phát triển.

### Các thư mục plugin thường gặp

| Thư mục trong collection | Loại plugin | Cách sử dụng điển hình |
|---|---|---|
| `plugins/modules/` | Module | Task thực hiện hành động trên máy đích hoặc qua API |
| `plugins/action/` | Action plugin | Điều phối cách task chạy từ phía controller |
| `plugins/filter/` | Filter plugin | Biến đổi dữ liệu trong biểu thức Jinja2 |
| `plugins/lookup/` | Lookup plugin | Đọc/tra cứu dữ liệu từ phía controller |
| `plugins/inventory/` | Inventory plugin | Xây dựng inventory, có thể từ nguồn động |
| `plugins/connection/` | Connection plugin | Xác định cách Ansible kết nối tới mục tiêu |
| `plugins/callback/` | Callback plugin | Xử lý sự kiện/kết quả khi Ansible chạy |
| `plugins/doc_fragments/` | Documentation fragments | Tái sử dụng khối tài liệu plugin |

**Không phải mọi plugin đều là module.** Module thông thường được gọi ở khóa tên task; filter được gọi qua toán tử lọc `|` trong Jinja2; lookup được gọi bằng hàm như `lookup()`. Chúng có vòng đời thực thi và cú pháp khác nhau dù cùng được đóng gói trong collection.

### Quy ước đặt tên

Với collection phân phối qua Galaxy/Automation Hub, nên chọn namespace và collection name viết thường, dùng chữ cái, số hoặc dấu gạch dưới theo quy tắc hợp lệ của công cụ, ví dụ `acme.infra_ops`. Chọn tên phản ánh phạm vi bền vững như `infra_ops` thay vì một dự án hay số phiên bản nhất thời. Khi thêm một plugin/role mới, tránh tên trùng hoặc quá chung chung.

Đường dẫn vật lý từ ví dụ:

~~~text
collections/ansible_collections/acme/infra_ops/plugins/modules/check_port.py
~~~

tương ứng với tên logic:

~~~text
acme.infra_ops.check_port
~~~

Điểm cốt lõi: **`ansible_collections` là tên thư mục cố định theo quy ước đường dẫn; `acme` và `infra_ops` là hai thành phần định danh; `check_port` là tên module**.

## 4. FQCN được hình thành và dùng ở đâu?

### 4.1. Ánh xạ tên collection, role và plugin

| Nội dung nguồn | Tên dùng trong Ansible | Ví dụ sử dụng |
|---|---|---|
| Collection có `galaxy.yml` khai báo `acme`, `infra_ops` | `acme.infra_ops` | Cài đặt hoặc khai báo dependency collection |
| `plugins/modules/check_port.py` | `acme.infra_ops.check_port` | Task module |
| `plugins/filter/normalize_label.py` xuất filter tên `normalize_label` | `acme.infra_ops.normalize_label` | Bộ lọc Jinja2 |
| `roles/node_banner/` | `acme.infra_ops.node_banner` | Gọi role từ play |
| Module lõi `copy` | `ansible.builtin.copy` | Sao chép/sinh tệp |
| Module trong collection cộng đồng (ví dụ `ini_file`) | `community.general.ini_file` | Sửa tệp INI nếu collection tương ứng đã cài |

Đối với filter plugin, tên sau cùng là **tên filter được plugin xuất ra**, nên không nhất thiết phải trùng với tên tệp Python nếu một tệp đăng ký nhiều filter. Với role, phần cuối FQCN lấy từ tên thư mục role. Không suy đoán tên plugin từ tên package Python cài bằng `pip`.

### 4.2. Gọi module và role bằng FQCN

~~~yaml
# site.yml
---
- name: Cấu hình banner và kiểm tra cổng trên nhóm edge
  hosts: edge
  become: true

  roles:
    - role: acme.infra_ops.node_banner
      vars:
        infra_ops_banner_message: "Máy được quản lý bởi Ansible"

  tasks:
    - name: Kiểm tra cổng dịch vụ dự kiến
      acme.infra_ops.check_port:
        port: 8080

    - name: Chuẩn hóa nhãn host để hiển thị
      ansible.builtin.debug:
        msg: "{{ inventory_hostname | acme.infra_ops.normalize_label }}"
~~~

Trong playbook này có ba lời gọi độc lập: role `acme.infra_ops.node_banner`, module `acme.infra_ops.check_port` và filter `acme.infra_ops.normalize_label`. `ansible.builtin.debug` là module có sẵn của `ansible-core`.

### 4.3. Có thể dùng tên ngắn không?

Ở nhiều ngữ cảnh, Ansible có thể giải quyết tên ngắn như `copy` thành plugin phù hợp. Một play cũng có thể khai báo thứ tự collection để tìm module/action plugin qua tên ngắn:

~~~yaml
- name: Ví dụ tìm module theo collection đã chọn
  hosts: edge
  collections:
    - acme.infra_ops

  tasks:
    - name: Dùng tên ngắn theo ngữ cảnh
      check_port:
        port: 8080
~~~

Tuy nhiên, `collections:` chỉ điều chỉnh **ngữ cảnh tra cứu** một số loại plugin; nó **không cài đặt collection**, không thay thế `requirements.yml` và không bảo đảm mọi loại plugin/role đều giải quyết tên ngắn theo cùng một quy tắc. Role có ngữ cảnh tra cứu riêng và có những khác biệt theo cách khai báo/thời điểm nạp.

Đối với playbook được chia sẻ giữa nhiều repository hoặc vận hành production, **ưu tiên FQCN** vì người đọc và hệ thống biết chính xác thành phần được gọi. Đây cũng là cách giảm lỗi khi hai collection cùng cung cấp một module có tên ngắn giống nhau.

## 5. Ví dụ thực hành: một collection nhỏ có role, module và filter

Giả sử nhóm Platform phát hành collection `acme.infra_ops` để chuẩn hóa tác vụ quản trị máy Linux. Ta sẽ hiện thực ba thành phần từ cấu trúc ở mục 3.

### 5.1. Metadata của collection

~~~yaml
# collections/ansible_collections/acme/infra_ops/galaxy.yml
---
namespace: acme
name: infra_ops
version: 1.0.0
readme: README.md
authors:
  - "Platform Engineering"
description: "Tiện ích quản trị hạ tầng Linux bằng Ansible"
license:
  - MIT
tags:
  - infrastructure
  - operations
dependencies: {}
~~~

Đây là ví dụ metadata dành cho một collection được nhóm sở hữu. Trường `dependencies` mô tả **collection khác** mà gói yêu cầu, không phải danh sách gói hệ điều hành hoặc thư viện Python tùy ý. Chỉ chọn metadata, giấy phép và phiên bản phản ánh đúng dự án thực tế trước khi công bố.

File tùy chọn `meta/runtime.yml` có thể công bố phiên bản `ansible-core` tối thiểu nhóm đã kiểm thử:

~~~yaml
# collections/ansible_collections/acme/infra_ops/meta/runtime.yml
---
requires_ansible: ">=2.16.0"
~~~

Con số `2.16.0` chỉ là một ví dụ về ràng buộc tương thích. Nhóm phải chọn phiên bản dựa trên kết quả kiểm thử và yêu cầu thực tế của collection.

### 5.2. Module plugin: `check_port`

Tệp `plugins/modules/check_port.py` minh họa một module đơn giản nhận cổng TCP, kiểm tra khoảng hợp lệ và không thay đổi trạng thái máy:

~~~python
#!/usr/bin/python
# plugins/modules/check_port.py
DOCUMENTATION = r'''
---
module: check_port
short_description: Kiểm tra giá trị cổng TCP
description:
  - Kiểm tra cổng có nằm trong khoảng 1 đến 65535.
options:
  port:
    description:
      - Số cổng TCP cần kiểm tra.
    required: true
    type: int
'''

EXAMPLES = r'''
- name: Xác thực cổng API
  acme.infra_ops.check_port:
    port: 8080
'''

RETURN = r'''
valid:
  description: Cho biết cổng hợp lệ khi module thành công.
  returned: success
  type: bool
  sample: true
'''

from ansible.module_utils.basic import AnsibleModule


def main():
    module = AnsibleModule(
        argument_spec={
            "port": {"type": "int", "required": True}
        },
        supports_check_mode=True,
    )
    port = module.params["port"]

    if port < 1 or port > 65535:
        module.fail_json(msg="port phải nằm trong khoảng 1..65535")

    module.exit_json(changed=False, valid=True, port=port)


if __name__ == "__main__":
    main()
~~~

Tên FQCN bắt nguồn từ vị trí `plugins/modules/check_port.py` và metadata collection; không cần đặt `namespace` hoặc `collection` trong tên hàm Python. Task gọi `acme.infra_ops.check_port`; Ansible tải module và chuyển `port` vào `module.params`.

Ví dụ cố tình có phạm vi nhỏ: **kiểm tra giá trị cổng** khác với kiểm tra xem cổng có đang mở, có nhận kết nối hay có bị firewall chặn hay không. Một module chỉ nên cam kết đúng hành vi nó thực hiện.

### 5.3. Filter plugin: `normalize_label`

Filter chạy trong quá trình xử lý biểu thức Jinja2, hữu ích khi chuẩn hóa dữ liệu trước khi chèn vào cấu hình hoặc thông điệp:

~~~python
# plugins/filter/normalize_label.py
def normalize_label(value):
    return str(value).strip().lower().replace(" ", "_")


class FilterModule:
    def filters(self):
        return {"normalize_label": normalize_label}
~~~

Cách gọi bằng FQCN:

~~~yaml
- name: Kiểm tra filter từ collection
  ansible.builtin.debug:
    msg: "{{ 'EDGE PROD' | acme.infra_ops.normalize_label }}"
~~~

Kết quả là `edge_prod`. Bản minh họa chỉ thay dấu cách thông thường; với nhãn có ký tự đặc biệt, Unicode hoặc quy tắc slug nghiêm ngặt, cần cải tiến và kiểm thử hàm tương ứng.

Module `check_port` và filter `normalize_label` là **hai loại plugin khác nhau**, dù cùng thuộc namespace/collection. Module được gọi như một task; filter là toán tử trong Jinja2 và được thực thi khi Ansible render biểu thức.

### 5.4. Role: `node_banner`

Role này ghi thông báo quản trị vào `/etc/motd` trên máy Linux thử nghiệm. Khai báo đầu vào có mặc định rõ ràng:

~~~yaml
# roles/node_banner/defaults/main.yml
---
infra_ops_banner_message: "Managed by Ansible"
~~~

~~~yaml
# roles/node_banner/tasks/main.yml
---
- name: Ghi banner đăng nhập do role quản lý
  ansible.builtin.copy:
    dest: /etc/motd
    content: "{{ infra_ops_banner_message }}\n"
    owner: root
    group: root
    mode: "0644"
~~~

Role có thể mô tả hợp đồng đầu vào trong `roles/node_banner/meta/argument_specs.yml`:

~~~yaml
---
argument_specs:
  main:
    short_description: "Quản lý banner đăng nhập Linux"
    options:
      infra_ops_banner_message:
        type: str
        required: false
        default: "Managed by Ansible"
        description:
          - "Nội dung ghi vào /etc/motd."
~~~

Khi gọi role có `argument_specs`, Ansible có thể kiểm tra kiểu và các điều kiện khai báo cho biến của role trước khi thực hiện task. Giữ giá trị mặc định trong specification khớp với `defaults/main.yml`. Role cần được dùng trên máy phù hợp và playbook phải bảo đảm quyền ghi `/etc/motd`, chẳng hạn qua `become: true`.

Như vậy, cùng collection `acme.infra_ops` cung cấp:

~~~text
acme.infra_ops
├── acme.infra_ops.check_port        (module)
├── acme.infra_ops.normalize_label   (filter)
└── acme.infra_ops.node_banner       (role)
~~~

### 5.5. Inventory và điểm gọi trong playbook

Inventory có thể chứa các máy mục tiêu:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    edge:
      hosts:
        edge01.example.net:
        edge02.example.net:
~~~

Phần `site.yml` ở đầu mục 4 dùng inventory này để chọn máy; role quản lý banner và module kiểm tra dữ liệu cổng. Tên máy, transport, người dùng SSH và khóa xác thực là vấn đề của inventory/connection, không được suy từ FQCN.

Khi tự thực hành, hãy sử dụng host thử nghiệm hoặc container thích hợp. Ví dụ role ghi đè toàn bộ `/etc/motd`; trên hệ thống thật, nhóm phải xác nhận tệp này được role sở hữu và không bị thành phần khác cùng quản lý.

## 6. Khởi tạo, đóng gói, cài đặt và tham chiếu collection

### 6.1. Khởi tạo bộ khung trong đúng vị trí phát triển

Từ thư mục dự án `automation/`, một cách tạo bộ khung trên shell tương thích POSIX:

~~~bash
mkdir -p collections/ansible_collections
cd collections/ansible_collections
ansible-galaxy collection init acme.infra_ops
~~~

Lệnh khởi tạo tạo cây nguồn `acme/infra_ops/` với các tệp cơ bản. Sau đó bổ sung plugin, role, tài liệu và metadata theo hợp đồng dự án. Nếu thư mục đích đã tồn tại, không khởi tạo đè lên mã đã có.

Khi quay lại thư mục `automation/` và giữ `site.yml` cạnh `collections/`, cấu trúc này thuận tiện cho việc phát triển/test local. Với project có đường dẫn khác hoặc chạy từ môi trường điều phối CI, cần kiểm tra và cấu hình **collection search path** tương ứng.

### 6.2. Build collection thành gói phân phối

~~~bash
# Chạy từ automation/
ansible-galaxy collection build \
  collections/ansible_collections/acme/infra_ops \
  --output-path dist
~~~

Với version `1.0.0` trong ví dụ, artifact thông thường có tên tương tự `dist/acme-infra_ops-1.0.0.tar.gz`. Gói này là cách phân phối nội dung collection cho máy điều khiển Ansible khác; việc build không tự cấu hình các host trong inventory.

Để thử cài artifact ở đường dẫn độc lập thay vì ghi vào cây nguồn:

~~~bash
ansible-galaxy collection install \
  dist/acme-infra_ops-1.0.0.tar.gz \
  -p ./installed-collections

ansible-galaxy collection list -p ./installed-collections
~~~

Tham số `-p` chỉ thư mục gốc chứa các collection, bên dưới Ansible đặt cây `ansible_collections/<namespace>/<collection>`. Khi thực thi playbook, **loader cũng phải được cấu hình để tìm trong đường dẫn này**; chỉ cài thành công vào một thư mục tùy ý chưa đảm bảo playbook tự nhìn thấy nó.

### 6.3. Dùng `requirements.yml` ở dự án tiêu thụ

Một dự án khác có thể công bố dependency bằng:

~~~yaml
# requirements.yml
---
collections:
  - name: acme.infra_ops
    version: "1.0.0"
~~~

Sau khi collection đã được phát hành trên Galaxy hoặc Automation Hub/private server mà môi trường được cấu hình để truy cập, cài đặt bằng:

~~~bash
ansible-galaxy collection install \
  -r requirements.yml \
  -p ./collections
~~~

Nếu `acme.infra_ops` mới chỉ nằm trong workspace local mà **chưa được publish**, lệnh cài theo tên ở trên sẽ không tự tìm thấy nó trên Galaxy. Khi đó hãy build/install artifact nội bộ hoặc cấu hình nguồn phân phối tương ứng.

Cố định phiên bản hoặc khoảng phiên bản được kiểm soát giúp pipeline staging/production tránh vô tình nhận thay đổi không tương thích. Bên cạnh version collection, cần quản lý version `ansible-core` và dependencies ở môi trường controller (Python, SDK, CLI), vì `ansible-galaxy collection install` không tự cài mọi thư viện Python hoặc gói hệ điều hành mà plugin đòi hỏi.

### 6.4. Các lệnh tra cứu hữu ích

~~~bash
ansible --version

# Liệt kê collection đang được phát hiện
ansible-galaxy collection list

# Xem tài liệu một module theo FQCN
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module acme.infra_ops.check_port

# Xem tùy chọn hỗ trợ của một filter plugin
ansible-doc -t filter acme.infra_ops.normalize_label

# Kiểm tra cú pháp playbook sử dụng collection
ansible-playbook -i inventory/hosts.yml site.yml --syntax-check
~~~

Việc tra cứu tài liệu plugin riêng phụ thuộc vào collection đã cài và metadata tài liệu plugin có đủ hay không. Đối với plugin mới tự viết, nên cung cấp tài liệu chuẩn và kiểm tra bằng công cụ lint/docs phù hợp. Nếu lệnh không tìm thấy plugin, hãy kiểm tra FQCN, phiên bản, vị trí cài đặt và collection search path trước khi nghi ngờ lỗi logic bên trong task.

## 7. Cách Ansible tìm plugin và những nhầm lẫn thường gặp

### 7.1. Thứ tự tra cứu khác với việc cài đặt

Có ba vấn đề độc lập:

1. **Có collection hay không?** Gói đã được cài hoặc có mặt trong source tree được loader tìm tới chưa?
2. **Ansible có tìm đúng collection không?** Đường dẫn có chứa tầng `ansible_collections/acme/infra_ops` hợp lệ không? Controller đang dùng config/search path nào?
3. **Tên bên trong có đúng không?** Role `node_banner` có thực sự ở `roles/node_banner`? Plugin `check_port` có đúng tệp dưới `plugins/modules`? Filter có xuất đúng tên `normalize_label`?

Nếu một vấn đề sai, dùng tên FQCN đầy đủ cũng chưa đủ. FQCN giải quyết **định danh**; nó không thay cho bước cài đặt hay kiểm tra tương thích.

### 7.2. So sánh tên ngắn và tên đầy đủ

~~~yaml
# Có thể phụ thuộc search context/collection được nạp
- name: Sao chép file
  copy:
    src: a.txt
    dest: /tmp/a.txt

# Chỉ rõ implementation thuộc ansible-core
- name: Sao chép file có định danh đầy đủ
  ansible.builtin.copy:
    src: a.txt
    dest: /tmp/a.txt
~~~

Khi thêm collection mới cung cấp plugin trùng tên, thứ tự phân giải tên ngắn có thể thay đổi cách hiểu playbook. Trên playbook dùng lâu dài, FQCN giúp reviewer thấy rõ module được chọn và hỗ trợ kiểm tra tài liệu theo đúng nguồn.

### 7.3. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `couldn't resolve module/action` | Sai FQCN, thiếu collection hoặc path không hợp lệ | Kiểm tra `ansible-galaxy collection list`, cấu trúc path và `ansible-doc` |
| `role ... was not found` | Đặt role sai thư mục hoặc gọi tên không phù hợp | Đối chiếu `roles/<name>/` và tên `namespace.collection.<role>` |
| Module được phát hiện nhưng báo lỗi import Python | Thiếu thư viện trên controller hoặc managed node tùy loại plugin | Đọc yêu cầu dependency; cài đúng môi trường thực thi |
| Filter FQCN không tồn tại | Hàm filter chưa được `FilterModule.filters()` xuất ra dưới tên đó | Đối chiếu tên đăng ký filter và tệp `plugins/filter/*.py` |
| Chạy local được nhưng CI không tìm thấy collection | Collection chỉ tồn tại trên máy phát triển hoặc cấu hình path khác | Cài theo `requirements.yml`, chốt version và cấu hình path trong pipeline |
| Plugin đổi hành vi sau nâng cấp | Collection/ansible-core khác phiên bản đã thử nghiệm | Khóa phiên bản, đọc changelog và chạy kiểm thử tương thích |
| Module đúng tên nhưng gọi sai loại plugin | Nhầm `modules/` với `filter/`, `lookup/`… | Xem loại plugin và cú pháp gọi tương ứng |
| Role thay đổi một host ngoài ý muốn | Cấu hình `hosts`/inventory/limit trong play | Kiểm tra phạm vi thực thi; FQCN không kiểm soát máy đích |

Một ví dụ lỗi dễ bỏ qua: gói được cài vào `./installed-collections`, nhưng playbook chạy trong môi trường chỉ tìm collection ở đường dẫn mặc định. Gói có trên ổ đĩa nhưng không nằm trong **collection search path** hiệu lực; cần cấu hình đúng đường dẫn hoặc dùng đường dẫn cài đặt chuẩn cho môi trường.

## 8. Thực hành an toàn với inventory, version và Vault

Collection là lớp đóng gói mã dùng chung. Để có vận hành nhất quán, nó phải phối hợp với những phần khác của module Ansible:

- **Inventory:** xác định host/group và biến môi trường. Collection không cố định hostname production bên trong một plugin hay role có thể tái sử dụng.
- **Connection và privilege escalation:** SSH, WinRM, kết nối tới thiết bị mạng hoặc API, cũng như `become`, được điều phối bởi playbook/inventory và plugin tương ứng. Role phải công bố điều kiện chạy nếu phụ thuộc nền tảng hoặc quyền.
- **Variables và Jinja2:** đầu vào của role và plugin cần có tên, kiểu và quy tắc rõ ràng. Filter FQCN giúp phân biệt biến đổi dữ liệu đến từ collection nào.
- **Ansible Vault và quản lý bí mật:** nếu role yêu cầu token hoặc mật khẩu, đọc từ nguồn bí mật phù hợp; không đưa giá trị thật vào `galaxy.yml`, `defaults/main.yml` hay artifact build. Cân nhắc `no_log` khi task xử lý bí mật, nhưng vẫn quản lý quyền truy cập log và repository.
- **Check mode và diff:** thử với `--check --diff` trên phạm vi host nhỏ để xem trước các thay đổi được hỗ trợ, rồi kiểm chứng ở môi trường thử nghiệm trước khi triển khai nhiều máy.
- **Version pinning:** dùng phiên bản collection/ansible-core đã kiểm thử. FQCN cố định tên thành phần, **không** tự cố định phiên bản hoặc hành vi khi nâng cấp.

Ví dụ lệnh chạy từng bước từ `automation/`:

~~~bash
# Xác minh nhóm và host trước khi áp dụng
ansible-inventory -i inventory/hosts.yml --graph

# Xem playbook sẽ tác động tới những host nào
ansible-playbook -i inventory/hosts.yml \
  site.yml --list-hosts

# Xem trước trên một host đã chọn
ansible-playbook -i inventory/hosts.yml \
  site.yml --check --diff --limit edge01.example.net

# Chạy thật trên host thử nghiệm khi đã kiểm tra đầu vào
ansible-playbook -i inventory/hosts.yml \
  site.yml --limit edge01.example.net
~~~

`--check` là bản mô phỏng theo khả năng từng module, không bảo đảm toàn bộ thao tác khi chạy thật sẽ thành công. `--diff` có thể làm lộ nội dung thay đổi; không dùng vô điều kiện với dữ liệu nhạy cảm. Khi đã xác minh trên nhóm nhỏ, có thể dùng `serial` trong playbook để triển khai theo đợt.

## 9. Bài tập củng cố: thiết kế tên và cấu trúc cho một collection

**Bối cảnh:** Nhóm vận hành hạ tầng có ba tiện ích hiện đang nằm rải rác trong nhiều repository:

- Role `configure_time` thiết lập dịch vụ đồng bộ thời gian.
- Module `check_port` xác thực giá trị cổng dịch vụ.
- Filter `normalize_label` chuẩn hóa tên nhãn được dùng trong template.

Nhóm quyết định phát hành các tiện ích dùng chung theo namespace `ops_team` và collection `server_tools`.

**Yêu cầu:**

1. Vẽ cây thư mục collection từ `ansible_collections/ops_team/server_tools/`; đặt role, module và filter đúng nơi.
2. Viết FQCN cho cả ba thành phần. Chỉ ra vì sao FQCN của collection có hai phần, còn thành phần bên trong có ba phần.
3. Viết một playbook cho nhóm `linux_servers` gọi role và module bằng FQCN, đồng thời sử dụng filter trong biểu thức Jinja2.
4. Giả sử một collection khác cũng có module `check_port`. Giải thích vì sao lời gọi `ops_team.server_tools.check_port` an toàn hơn khi chia sẻ playbook giữa dự án.
5. Viết khung `galaxy.yml` với namespace, collection name, phiên bản `1.0.0` và mô tả ngắn; phân biệt thông tin phát hành với biến inventory.
6. Mô tả cách build artifact, cài vào controller khác và kiểm tra Ansible đã nhận được đúng collection.
7. Mô tả hai lỗi: collection chưa được cài và filter có tên xuất ra khác tên gọi trong playbook. Bạn sẽ kiểm tra chúng ở đâu?

**Đáp án gợi ý về định danh:**

~~~text
ops_team.server_tools                 (collection)
ops_team.server_tools.configure_time  (role)
ops_team.server_tools.check_port      (module)
ops_team.server_tools.normalize_label (filter được xuất)
~~~

**Tiêu chí tự đánh giá:** Bạn phân biệt được role/plugin/module, suy ra đúng FQCN từ cấu trúc thư mục, biết chọn đường dẫn cài đặt và quản lý phiên bản, đồng thời không nhầm tên FQCN với inventory, quyền truy cập hay URL nguồn gói.

## 10. Ghi nhớ

Một lời gọi như `acme.infra_ops.check_port` giúp bạn lần ra ba tầng định danh: **`acme` là namespace, `infra_ops` là collection, `check_port` là plugin module**. Tương tự, `acme.infra_ops.node_banner` là role nằm trong collection đó; `acme.infra_ops.normalize_label` là filter do collection xuất ra.

Khi thiết kế hoặc sử dụng collection, hãy kiểm tra đồng thời **cấu trúc source**, **tên FQCN**, **phiên bản**, **đường dẫn cài đặt** và **ngữ cảnh thực thi**. Kết hợp những yếu tố này với inventory, hợp đồng biến, Vault và quy trình kiểm tra thay đổi, bạn sẽ có nền tảng để tái sử dụng automation một cách minh bạch giữa nhiều đội và nhiều máy chủ.

