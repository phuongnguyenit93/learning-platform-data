# Đóng gói plugin và module vào collection có tài liệu sử dụng

Một tổ chức vận hành nhiều máy thường có những bước cấu hình hoặc kiểm tra riêng: đối chiếu cấu hình nội bộ, chuẩn hóa tên tài nguyên, truy vấn API quản trị, xác minh ràng buộc trước triển khai hoặc thu thập thông tin mà module Ansible có sẵn chưa hỗ trợ. Khi nhu cầu đó xuất hiện, cách giải quyết vội vàng là đặt một đoạn `shell` trong playbook, chép file Python vào repository, hoặc mỗi role giữ một phiên bản plugin khác nhau. Cách này nhanh lúc đầu nhưng khó kiểm thử, khó nâng cấp, khó biết phiên bản nào đang chạy trên CI/AWX và khó tái sử dụng giữa các nhóm.

**Ansible collection** giúp đóng gói những thành phần mở rộng thành một đơn vị có tên, phiên bản, cấu trúc, phụ thuộc, tài liệu và quy trình phát hành rõ ràng. Một collection có thể chứa **module**, các **loại plugin** (filter, lookup, inventory, callback, action...), `module_utils`, roles, playbooks, tài liệu và kiểm thử.

Bài học thuộc chương **Mở rộng Ansible** của module quản lý cấu hình hạ tầng. Chúng ta sẽ tạo collection minh họa `acme.ops_tools` gồm một **module kiểm tra dòng cấu hình trên host** và một **filter plugin chuẩn hóa tên dịch vụ trên controller**, viết tài liệu để người khác sử dụng được, kiểm thử, build, cài đặt, chốt phiên bản và tích hợp vào playbook/CI/AWX.

> `acme` và `ops_tools` là tên minh họa; hãy thay bằng namespace/collection đã được tổ chức sở hữu khi thực hiện trên hệ thống thật. Ví dụ chỉ đọc cấu hình và chuẩn hóa chuỗi, không chạm vào credential, không mở firewall và không khởi động lại dịch vụ.

## 1. Khi nào nên mở rộng Ansible?

Trước khi viết mã, hãy tìm xem **module đã có** trong `ansible.builtin` hoặc collection được tổ chức cho phép có đáp ứng yêu cầu không. Nhiều tác vụ như tạo file, sửa một dòng, quản lý package, service, cloud resource hay Windows đã có module chuyên dụng và hỗ trợ idempotence.

| Nhu cầu | Hướng giải quyết ưu tiên | Khi nào cân nhắc extension |
| --- | --- | --- |
| Tạo file/thư mục | `ansible.builtin.file`, `copy`, `template` | Cần giao thức hoặc trạng thái đặc thù không có module phù hợp |
| Xử lý chuỗi trong Jinja2 | Bộ lọc có sẵn như `lower`, `regex_replace` | Logic chuẩn hóa dùng lặp lại và cần kiểm thử/thống nhất |
| Đọc dữ liệu từ hệ thống ngoài | Lookup/plugin/API module có sẵn | Hệ thống nội bộ cần xử lý auth, phân trang, schema riêng |
| Kiểm tra trạng thái một host | `stat`, `assert`, module facts | Cần phép kiểm tra có hợp đồng rõ ràng, dùng lại trong nhiều role |
| Chạy lệnh tùy ý | Module khai báo trạng thái trước | Giao thức đặc thù không thể biểu diễn an toàn bằng module có sẵn |
| Tích hợp inventory động | Inventory plugin của provider | Nguồn host nội bộ chưa có plugin tương thích |

**Không nên viết module chỉ để bọc một lệnh `echo` hoặc `systemctl`** mà không thêm khả năng mô tả trạng thái, báo lỗi, check mode hoặc tái sử dụng có ý nghĩa. Phần mở rộng trở thành mã cần bảo trì và phải được kiểm tra bảo mật như các thành phần phần mềm khác.

## 2. Collection, module, plugin và role khác nhau thế nào?

| Thành phần | Bản chất | Chạy ở đâu? | Ví dụ sử dụng |
| --- | --- | --- | --- |
| **Collection** | Gói phân phối nội dung Ansible có namespace và phiên bản | Được nạp bởi Ansible, bản thân không phải task | `acme.ops_tools` |
| **Module** | Thực thi một tác vụ, nhận tham số và trả JSON có cấu trúc | Thường thực thi trên managed node, trừ các trường hợp delegate/connection đặc biệt | `acme.ops_tools.config_line_check` |
| **Filter plugin** | Hàm biến đổi dữ liệu trong biểu thức Jinja2 | Controller hoặc nơi templating được thực hiện | `acme.ops_tools.normalize_service_name` |
| **Lookup plugin** | Đọc/lấy dữ liệu cho biểu thức template | Controller | Lookup nguồn cấu hình/secret |
| **Action plugin** | Điều phối hành vi task ở phía controller | Controller; có thể gọi module từ xa | Logic tiền/xử lý sau module |
| **Inventory plugin** | Xây dựng host/group từ nguồn động | Controller | Đọc danh sách VM từ API |
| **Role** | Tập hợp tasks, handlers, defaults, templates... | Theo task của role | `acme.ops_tools.os_baseline` |
| **Module utility** | Mã Python dùng chung cho module | Theo môi trường của module nhập nó | Hàm validate API payload |

Không đồng nhất **plugin** với **module**: filter, lookup và callback không phải module chạy qua `ansible.builtin.command`. Đặt chúng vào đúng thư mục plugin và dùng đúng giao diện mở rộng của Ansible.

Một collection thường được gọi qua **Fully Qualified Collection Name (FQCN)**:

```yaml
- name: Kiểm tra cấu hình bằng module của collection
  acme.ops_tools.config_line_check:
    path: /etc/demo-api/app.conf
    line: 'port=8080'
```

Dùng FQCN trong nội dung dùng chung để hạn chế nhầm lẫn với plugin/module cùng tên từ collection khác. Khai báo `collections:` trong play có thể rút ngắn tên một số thành phần, nhưng **không thay thế được** cơ chế phân phối và phiên bản collection.

## 3. Kiến trúc một collection dùng được trong dự án thật

Một mẫu cấu trúc:

```text
repo/
├── requirements.yml
└── collections/
    └── ansible_collections/
        └── acme/
            └── ops_tools/
                ├── galaxy.yml
                ├── README.md
                ├── CHANGELOG.md
                ├── meta/
                │   └── runtime.yml
                ├── docs/
                │   └── usage.md
                ├── plugins/
                │   ├── modules/
                │   │   └── config_line_check.py
                │   ├── filter/
                │   │   └── normalize_service_name.py
                │   └── module_utils/
                │       └── ...
                ├── roles/
                │   └── ...
                └── tests/
                    ├── unit/
                    └── integration/
```

Những thành phần quan trọng:

- `galaxy.yml`: metadata dùng khi build/phát hành collection (namespace, name, version, tác giả, license, dependencies).
- `meta/runtime.yml`: khai báo tương thích Ansible Core và các metadata runtime mà phiên bản công cụ hỗ trợ.
- `plugins/modules/`: Python module được gọi như task.
- `plugins/filter/`: các hàm biến đổi cho Jinja2.
- `plugins/module_utils/`: tiện ích Python tái sử dụng bởi các module.
- `roles/`: role dùng chung, có thể gọi bằng FQCN.
- `README.md` và `docs/`: giải thích cài đặt, ví dụ, phiên bản và giới hạn.
- `tests/`: các bài kiểm tra tự động; cần có trước khi phát hành.

Đường dẫn `ansible_collections/acme/ops_tools` có ý nghĩa đối với cơ chế nạp collection. Chỉ đặt file `config_line_check.py` ở `library/` của một playbook riêng có thể cho phép dùng thử cục bộ, nhưng **không tạo ra một collection phân phối có namespace, version và tài liệu thống nhất**.

### Cấu trúc bài lab sẽ tạo gì?

Bài này triển khai hai thành phần:

1. `config_line_check`: đọc file UTF-8 trên host, kiểm tra có dòng khớp chính xác; **không chỉnh file**, luôn trả `changed: false` khi kiểm tra bình thường.
2. `normalize_service_name`: chuẩn hóa tên dịch vụ gồm ký tự ASCII thành slug chữ thường, các nhóm ký tự không hợp lệ thành dấu gạch nối; **chạy ở phía templating**.

Tách hai thành phần giúp làm rõ module và filter có hợp đồng/API khác nhau ngay cả khi cùng nằm trong một collection.

## 4. Khởi tạo bộ khung bằng Ansible Galaxy CLI

Tại thư mục `repo/` của lab:

```bash
ansible-galaxy collection init acme.ops_tools \
  --init-path ./collections/ansible_collections
```

Sau thao tác, thư mục collection sẽ nằm tại:

```text
collections/ansible_collections/acme/ops_tools/
```

Đây là thao tác **tạo file trên controller**, không kết nối host và không làm thay đổi hệ thống production. Một số phiên bản Galaxy CLI có thể tạo bộ file skeleton khác nhau; hãy giữ đúng thư mục do công cụ tạo ra và bổ sung các file ở bài học.

Tên namespace/collection phải phù hợp quy tắc đặt tên của Galaxy, thường dùng chữ thường và dấu gạch dưới. Khi tổ chức phát hành collection nội bộ, namespace cần được đăng ký/quản trị để tránh xung đột tên với đơn vị khác.

### `galaxy.yml`

**`collections/ansible_collections/acme/ops_tools/galaxy.yml`**

```yaml
---
namespace: acme
name: ops_tools
version: 1.0.0
readme: README.md
authors:
  - Platform Automation Team
description: "Module và plugin kiểm tra cấu hình nội bộ"
license:
  - MIT
tags:
  - automation
  - configuration
  - infrastructure
dependencies: {}
```

Metadata cần phản ánh dự án thật. Ví dụ dùng license MIT chỉ phù hợp nếu tổ chức thực sự có quyền phát hành theo giấy phép đó. `dependencies: {}` nghĩa là mẫu hiện chưa khai báo collection phụ thuộc; nếu dùng module của một collection khác tại runtime, hãy khai báo và kiểm tra chính sách tương thích.

**`version` trong `galaxy.yml` là phiên bản gói collection**, không phải version của một VM hoặc Ansible Core. Khi thay đổi API đã phát hành, cần cập nhật phiên bản, changelog và tài liệu tương ứng.

### `meta/runtime.yml`

```yaml
---
requires_ansible: ">=2.18.0"
```

Đây là **minh họa cách khai báo mức tối thiểu** chứ không phải tuyên bố mã ví dụ đã được kiểm thử với mọi Ansible Core từ 2.18.0 trở lên. Hãy chọn dải phiên bản thực sự nằm trong ma trận CI của tổ chức. `requires_ansible` là metadata kiểm soát tương thích; người sử dụng vẫn cần đúng Python, thư viện và collection dependency.

## 5. Viết module Ansible có hợp đồng rõ ràng

Một module có trách nhiệm nhận input, thực thi logic và trả về các trường theo giao thức Ansible. Với Python module đơn giản, dùng `AnsibleModule` để khai báo `argument_spec`, validate kiểu dữ liệu, hỗ trợ check mode và phát kết quả bằng `exit_json`/`fail_json`.

Yêu cầu của module `config_line_check`:

- Nhận `path` (đường dẫn file trên managed node) và `line` (chuỗi cần tìm).
- Đọc file theo UTF-8, so sánh từng dòng sau khi bỏ ký tự xuống dòng CR/LF.
- Trả `exists`, `matches`, `line_number` nếu tìm thấy, cùng `changed: false`.
- `fail_on_mismatch: true` làm task thất bại nếu không tìm thấy file/dòng.
- Không ghi vào file, nên check mode và chạy thật có cùng ngữ nghĩa chỉ đọc.

### 5.1. Code module đầy đủ

**`plugins/modules/config_line_check.py`**

```python
#!/usr/bin/python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
module: config_line_check
short_description: Kiểm tra một dòng trong file cấu hình UTF-8
version_added: "1.0.0"
description:
  - Kiểm tra một file tồn tại và có dòng khớp chính xác.
  - Module chỉ đọc, không sửa file và luôn báo changed là false.
options:
  path:
    description:
      - Đường dẫn file trên managed node.
    type: path
    required: true
  line:
    description:
      - Nội dung dòng cần đối chiếu, không gồm ký tự xuống dòng.
    type: str
    required: true
  fail_on_mismatch:
    description:
      - Làm task thất bại nếu file hoặc dòng cần tìm không tồn tại.
    type: bool
    default: false
author:
  - Platform Automation Team
'''

EXAMPLES = r'''
- name: Kiểm tra một cấu hình
  acme.ops_tools.config_line_check:
    path: /etc/demo-api/app.conf
    line: "port=8080"
  register: config_check

- name: Dừng nếu thiếu dòng bắt buộc
  acme.ops_tools.config_line_check:
    path: /etc/demo-api/app.conf
    line: "port=8080"
    fail_on_mismatch: true
'''

RETURN = r'''
exists:
  description:
    - File đích có tồn tại và là file thông thường hay không.
  returned: always
  type: bool
matches:
  description:
    - Có tìm thấy dòng khớp chính xác hay không.
  returned: always
  type: bool
line_number:
  description:
    - Số thứ tự dòng đầu tiên khớp, tính từ 1.
  returned: when a matching line is found
  type: int
'''

import os

from ansible.module_utils.basic import AnsibleModule


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type='path', required=True),
            line=dict(type='str', required=True),
            fail_on_mismatch=dict(type='bool', default=False),
        ),
        supports_check_mode=True,
    )

    path = module.params['path']
    expected = module.params['line']
    strict = module.params['fail_on_mismatch']

    if not os.path.isfile(path):
        result = dict(changed=False, exists=False, matches=False)
        if strict:
            module.fail_json(msg='File không tồn tại', **result)
        module.exit_json(**result)

    try:
        with open(path, 'r', encoding='utf-8', newline='') as handle:
            for line_number, text in enumerate(handle, start=1):
                if text.rstrip('\r\n') == expected:
                    module.exit_json(
                        changed=False,
                        exists=True,
                        matches=True,
                        line_number=line_number,
                    )
    except (OSError, UnicodeError) as exc:
        module.fail_json(
            msg='Không đọc được file UTF-8: %s' % exc,
            changed=False,
        )

    result = dict(changed=False, exists=True, matches=False)
    if strict:
        module.fail_json(msg='Không tìm thấy dòng yêu cầu', **result)
    module.exit_json(**result)


def main():
    run_module()


if __name__ == '__main__':
    main()
```

**Chú ý tính chất module:**

- `changed=False` **là đúng vì module này chỉ đọc**, không phải cách che một thao tác thay đổi.
- `supports_check_mode=True` phù hợp vì logic không cần tác động hệ thống; khi check mode, module vẫn kiểm tra file.
- `fail_json` thể hiện điều kiện thất bại khi người gọi yêu cầu bắt buộc có dòng.
- Không đưa `expected` vào thông báo lỗi: có thể tránh vô tình đưa một giá trị nhạy cảm vào output, dù module vẫn **không được dùng để kiểm tra secret tùy tiện**.
- Đường dẫn `path` thuộc **managed node**, không thuộc controller. File phải đọc được bằng quyền của connection user hoặc `become`.
- Ví dụ chỉ phục vụ text UTF-8; file binary, encoding khác hoặc filesystem đặc thù cần xử lý riêng.

Đây là module minh họa một hợp đồng kiểm tra; với bài toán chỉ kiểm tra file/từng dòng đơn giản, các module sẵn có như `slurp`/`assert` có thể đã đủ. Điểm đáng học là **cách đóng gói, tài liệu hóa, kiểm thử và phân phối** module nội bộ.

### 5.2. Tại sao không dùng `os.path.exists` rồi vẫn báo thành công?

Nếu chỉ gọi `os.path.exists` mà không phân biệt file với directory, tác vụ có thể trả thành công ngay cả khi `path` là thư mục. Trong ví dụ, `os.path.isfile` đặt một giả định cụ thể về đối tượng cần đọc. Khi mở rộng module thực tế, hãy tài liệu hóa symlink, permission, symbolic link, file encoding và tương thích đa OS.

Nếu module **thay đổi trạng thái thật**, phải thiết kế tiếp logic:

1. Kiểm tra trạng thái hiện tại.
2. Tính khác biệt so với tham số.
3. Trong check mode, **không ghi file** nhưng có thể báo `changed=True` khi dự kiến sẽ thay.
4. Khi chạy thật, thay đổi an toàn, xử lý rollback/tính nguyên tử khi cần.
5. Trả `changed=True` chỉ khi có thay đổi thực tế.
6. Hỗ trợ `diff` ở các module phù hợp và không rò secret.

Không thêm code ghi file chỉ để cho module có `changed=True` trong ví dụ kiểm tra thuần đọc này.

## 6. Viết filter plugin dùng chung cho Jinja2

Filter plugin xử lý dữ liệu trước khi module nhận tham số, phù hợp với quy tắc biến đổi chuỗi lặp lại trong nhiều role. Filter **không nên tự ý sửa file, gọi API có side effect hoặc tiết lộ bí mật**, vì nó có thể được đánh giá nhiều lần trong quá trình template.

Mục tiêu của `normalize_service_name`:

- Nhận một chuỗi Unicode nhưng chỉ **giữ nhóm ký tự ASCII** từ `a-z`, `0-9` sau khi chuyển chữ thường.
- Biến một hoặc nhiều ký tự không hợp lệ thành một dấu `-`.
- Bỏ `-` ở đầu/cuối.
- Báo lỗi khi input không phải string hoặc kết quả rỗng.

**`plugins/filter/normalize_service_name.py`**

```python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
name: normalize_service_name
short_description: Chuẩn hóa tên dịch vụ thành slug ASCII
version_added: "1.0.0"
description:
  - Chuyển tên dịch vụ thành chuỗi chữ thường ASCII và dấu gạch nối.
positional:
  - _input
options:
  _input:
    description:
      - Tên dịch vụ cần chuẩn hóa.
    type: str
    required: true
'''

EXAMPLES = r'''
# "Demo API Staging" -> "demo-api-staging"
service_id: "{{ 'Demo API Staging' | acme.ops_tools.normalize_service_name }}"
'''

RETURN = r'''
_value:
  description:
    - Slug ASCII chuẩn hóa.
  type: str
'''

import re

from ansible.errors import AnsibleFilterError


def normalize_service_name(value):
    if not isinstance(value, str):
        raise AnsibleFilterError('Tên dịch vụ phải là chuỗi')

    slug = re.sub(r'[^a-z0-9]+', '-', value.strip().lower()).strip('-')
    if not slug:
        raise AnsibleFilterError('Tên dịch vụ không tạo được slug ASCII')
    return slug


class FilterModule:
    def filters(self):
        return {
            'normalize_service_name': normalize_service_name,
        }
```

**Giao diện bắt buộc của filter plugin Python** là `FilterModule` với phương thức `filters()` trả dictionary ánh xạ tên filter tới hàm. Các khối `DOCUMENTATION`, `EXAMPLES`, `RETURN` cung cấp thông tin để công cụ tài liệu hóa nhận diện; cú pháp và metadata cần được kiểm thử với phiên bản Ansible đang dùng.

Sử dụng:

```yaml
vars:
  app_display_name: "Demo API Staging"

tasks:
  - name: Hiển thị tên đã chuẩn hóa
    ansible.builtin.debug:
      msg: "{{ app_display_name | acme.ops_tools.normalize_service_name }}"
```

Kết quả dự kiến:

```text
demo-api-staging
```

Với tên có dấu, ví dụ `Ứng dụng Hà Nội`, bộ lọc minh họa sẽ **loại những ký tự ngoài ASCII** theo biểu thức đã định. Đây có thể không phải chính sách phù hợp cho tên tài nguyên thật. Nếu cần hỗ trợ Unicode hoặc chuyển dấu tiếng Việt, hãy quy định và kiểm thử một thuật toán riêng, tránh thay đổi âm thầm quy tắc slug trong bản vá nhỏ.

### Module và filter có phạm vi chạy khác nhau

`config_line_check` đọc file trên **managed node**; `normalize_service_name` biến đổi input lúc render Jinja2 ở phía controller. Vì vậy đừng viết filter để giả định thư mục `/etc/demo-api` của managed node có mặt trên controller.

## 7. Module utilities và cách tránh trùng mã

Khi nhiều module cùng cần xử lý token, validate schema, parse response hoặc kiểm tra mã lỗi, có thể đặt mã Python dùng chung tại `plugins/module_utils/`.

Ví dụ cấu trúc:

```text
plugins/
├── modules/
│   ├── config_line_check.py
│   └── config_status.py
└── module_utils/
    └── text_validation.py
```

Với một collection đã cài đúng cấu trúc, import utility nội bộ có thể dùng đường dẫn namespace của collection:

```python
from ansible_collections.acme.ops_tools.plugins.module_utils.text_validation import (
    validate_text,
)
```

Hàm `validate_text` trong ví dụ chỉ là tên minh họa; cần tạo và kiểm thử file tương ứng nếu muốn sử dụng. **Không import mã từ một đường dẫn local tùy tiện trên controller** và mặc định module sẽ tìm thấy nó khi chạy ở host đích.

Ansible có cơ chế đóng gói/đẩy `module_utils` cho module Python tương ứng. Tuy nhiên các runtime, loại plugin và môi trường thực thi khác nhau có giới hạn; nên kiểm thử trên đúng Python/OS/Execution Environment mục tiêu.

## 8. Tài liệu sử dụng là một phần của hợp đồng API

Một collection có mã chạy được nhưng không có hướng dẫn cài đặt, ví dụ gọi, trả về và giới hạn sẽ rất khó tái sử dụng. Có ít nhất **hai lớp tài liệu**:

1. **Tài liệu máy đọc được trong module/filter**, gồm `DOCUMENTATION`, `EXAMPLES` và `RETURN` để `ansible-doc` và tooling khai thác.
2. **Tài liệu dành cho người dùng** như `README.md`, `docs/usage.md`, changelog và mô tả upgrade/compatibility.

### 8.1. Nội dung tối thiểu của `README.md`

Một README thực tế nên có:

- Collection tên gì, giải quyết vấn đề nào, ai chịu trách nhiệm.
- Phiên bản hỗ trợ của Ansible Core và Python/OS mục tiêu.
- Cách cài bản đã phát hành hoặc dùng bản local để phát triển.
- Cách tìm help bằng `ansible-doc` và danh sách FQCN chính.
- Ví dụ playbook **có thể chạy** và expected return.
- Phụ thuộc collection/Python bên ngoài, network và quyền cần thiết.
- Các giới hạn như UTF-8, case-sensitivity và check mode.
- Cách kiểm thử, báo bug, đóng góp, security policy và changelog.
- Hướng dẫn upgrade/breaking changes nếu có.

Ví dụ đoạn README cho người dùng:

```markdown
# acme.ops_tools

Collection minh họa kiểm tra cấu hình và chuẩn hóa tên dịch vụ.

## Yêu cầu

- Ansible Core và Python theo ma trận đã kiểm thử.
- Managed node cho config_line_check đọc được file UTF-8.

## Cài đặt

ansible-galaxy collection install acme.ops_tools:==1.0.0

## Tra cứu

ansible-doc acme.ops_tools.config_line_check
ansible-doc -t filter acme.ops_tools.normalize_service_name

## Ví dụ

Xem docs/usage.md để dùng FQCN, kiểm tra check mode và xử lý lỗi.
```

Trong tài liệu thật, nên đặt lệnh shell trong fenced code block có ngôn ngữ và không dùng tag phiên bản không tồn tại. Đoạn trên minh họa cấu trúc README; việc collection tên `acme.ops_tools` được công bố trên Galaxy/HUB chưa được giả định.

### 8.2. Ví dụ `docs/usage.md` có đầu vào, kết quả và giới hạn

```markdown
# Sử dụng collection acme.ops_tools

## config_line_check

Input:
- path: file UTF-8 trên managed node (bắt buộc)
- line: nội dung một dòng cần kiểm tra (bắt buộc)
- fail_on_mismatch: nếu true, thiếu file/dòng làm task failed

Output:
- changed: luôn false
- exists: file thông thường có tồn tại không
- matches: có dòng khớp không
- line_number: số dòng đầu tiên khớp, nếu có

Phạm vi:
- Chỉ đọc, hỗ trợ check mode
- Cần quyền đọc file; không hỗ trợ tệp binary
- Không dùng để dò nội dung secret qua log

## normalize_service_name

Input: tên dịch vụ dạng string.
Output: slug ASCII chữ thường, dùng dấu - để ngăn cách.
Có thể báo lỗi nếu chuỗi không tạo được slug.
```

Đối với module thay đổi trạng thái thật, tài liệu cần nói rõ **idempotence, check mode, diff mode, backup, quyền nâng cao, rủi ro side effect và cách rollback**. Đó là thông tin người sử dụng cần để quyết định có an toàn khi chạy trên production không.

## 9. Tạo playbook sử dụng cả module và filter

Giả sử host lab có file `/etc/demo-api/app.conf` với dòng `port=8080`. Playbook sau **chỉ đọc và kiểm tra** file:

**`playbooks/verify-config.yml`**

```yaml
---
- name: Kiểm tra cấu hình ứng dụng với collection nội bộ
  hosts: app
  gather_facts: false

  vars:
    app_display_name: "Demo API Staging"

  tasks:
    - name: Chuẩn hóa định danh dịch vụ
      ansible.builtin.debug:
        msg: "{{ app_display_name | acme.ops_tools.normalize_service_name }}"

    - name: Xác nhận cổng cấu hình có mặt trên host
      acme.ops_tools.config_line_check:
        path: /etc/demo-api/app.conf
        line: "port=8080"
        fail_on_mismatch: true
      register: config_probe

    - name: Kiểm tra hợp đồng kết quả module
      ansible.builtin.assert:
        that:
          - config_probe.exists
          - config_probe.matches
          - not config_probe.changed
```

Đặc điểm:

- `gather_facts: false` vì bài thử chỉ cần inventory và file đích.
- Filter chuẩn hóa tên chạy trong quá trình render debug message.
- Module đọc file trên host `app`; thiếu file hoặc dòng sẽ làm task failed.
- Module không thay đổi trạng thái; `PLAY RECAP` có thể có `changed=0`.
- `assert` kiểm tra rõ các trường output, không dựa vào cảm giác “job xanh”.

**Không chạy trên host chưa chuẩn bị file** rồi coi lỗi là vấn đề module. Có thể dùng VM lab và một playbook khác `copy` tạo fixture trước khi thực thi verify.

### Inventory tối thiểu

```yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.61
      vars:
        ansible_user: automation
```

IP thuộc dải tài liệu. Hãy thay bằng host lab thuộc quyền quản lý, xác minh SSH host key và dùng credential thích hợp. Nếu file chỉ root có quyền đọc, cân nhắc `become: true` **cho task cần thiết**, không cấp root toàn playbook nếu không cần.

## 10. Kiểm tra tài liệu và khả năng nạp plugin

Sau khi collection nằm ở cây `collections/ansible_collections/acme/ops_tools`, chạy từ thư mục `repo/` với collections path bao gồm `./collections`. Ví dụ trên Linux:

```bash
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"

ansible-doc -t module acme.ops_tools.config_line_check
ansible-doc -t filter acme.ops_tools.normalize_service_name
ansible-doc -l | grep acme.ops_tools
```

`ANSIBLE_COLLECTIONS_PATH` cần trỏ tới **thư mục cha của `ansible_collections`**, không phải thư mục `acme/ops_tools`. `ansible-doc` không cần SSH tới host, vì nó kiểm tra tài liệu và cơ chế load plugin ở controller.

Nếu `ansible-doc -t filter` không tìm thấy plugin hoặc báo lỗi parse documentation, hãy kiểm tra tên `plugins/filter/`, các trường trong `DOCUMENTATION` và phiên bản Ansible Core. Nếu module không load, kiểm tra namespace, đường cài collection, tên file và các dependency Python.

### Kiểm tra syntax của playbook

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-config.yml --syntax-check
```

Lệnh giả định bạn đã tạo inventory và playbook đúng vị trí ở dự án. `--syntax-check` giúp phát hiện một số lỗi cấu trúc và resolution, nhưng **không chứng minh module đọc file được**, không kiểm thử logic Python đầy đủ và không bảo đảm ứng dụng hoạt động.

## 11. Kiểm thử unit cho filter plugin

Filter là một hàm thuần, rất phù hợp để test các trường hợp bình thường và input lỗi. Ví dụ dùng Python `pytest` trong test harness của collection:

**`tests/unit/plugins/filter/test_normalize_service_name.py`**

```python
import pytest

from ansible.errors import AnsibleFilterError
from ansible_collections.acme.ops_tools.plugins.filter.normalize_service_name import (
    normalize_service_name,
)


def test_normalizes_ascii_name():
    assert normalize_service_name("  Demo API Staging  ") == "demo-api-staging"


def test_collapses_separators():
    assert normalize_service_name("API__Web  02") == "api-web-02"


def test_rejects_non_string():
    with pytest.raises(AnsibleFilterError):
        normalize_service_name(42)


def test_rejects_empty_result():
    with pytest.raises(AnsibleFilterError):
        normalize_service_name("!!!")
```

Thử cả tên Unicode có dấu theo chính sách đã mô tả và tên chứa ký tự đặc biệt. **Không thay đổi thuật toán slug mà không cập nhật test và release note**: một thay đổi tưởng là “đẹp hơn” có thể đổi tên tài nguyên mà playbook đang tạo.

Nếu chạy test qua `ansible-test`, cần layout collection chuẩn và dependencies test đã cài trong môi trường được hỗ trợ. Test code đơn thuần không chứng minh hành vi qua giao diện Jinja2; cần thêm integration test để đảm bảo FQCN được Ansible nạp đúng.

## 12. Kiểm thử integration cho module

Module cần được kiểm tra ở mức Ansible thực thi thực tế, vì nhiều lỗi chỉ xuất hiện khi đóng gói module Python và truyền kết quả JSON qua connection.

Một target integration có thể nằm ở:

```text
tests/integration/targets/config_line_check/tasks/main.yml
```

Ví dụ tác vụ tạo fixture trong thư mục tạm của managed node rồi kiểm tra:

```yaml
---
- name: Tạo thư mục tạm cho integration test
  ansible.builtin.tempfile:
    state: directory
    suffix: config_check
  register: tmp_dir

- name: Thử module và dọn fixture
  block:
    - name: Tạo file cấu hình thử
      ansible.builtin.copy:
        dest: "{{ tmp_dir.path }}/app.conf"
        content: "port=8080\nmode=staging\n"
        mode: "0600"

    - name: Kiểm tra dòng tồn tại
      acme.ops_tools.config_line_check:
        path: "{{ tmp_dir.path }}/app.conf"
        line: "port=8080"
        fail_on_mismatch: true
      register: probe

    - name: Kiểm tra module không báo thay đổi
      ansible.builtin.assert:
        that:
          - probe.exists
          - probe.matches
          - probe.line_number == 1
          - not probe.changed

    - name: Kiểm tra dòng không tồn tại mà không fail
      acme.ops_tools.config_line_check:
        path: "{{ tmp_dir.path }}/app.conf"
        line: "port=9999"
      register: missing_probe

    - name: Kiểm tra kết quả mismatch
      ansible.builtin.assert:
        that:
          - missing_probe.exists
          - not missing_probe.matches
          - not missing_probe.changed

  always:
    - name: Xóa toàn bộ fixture thử nghiệm
      ansible.builtin.file:
        path: "{{ tmp_dir.path }}"
        state: absent
```

Tất cả thao tác `copy`/`file` chỉ nên chạy trên **máy thử nghiệm được phép**; target test này có bước tạo/xóa file tạm dù bản thân module chỉ đọc. Nếu muốn kiểm chứng check mode của module, cần chuẩn bị fixture **trước** khi bật `--check`; nếu tạo file bằng `copy` trong check mode, file có thể chưa tồn tại thật.

Trong collection layout chuẩn có thể chạy bộ test bằng `ansible-test` theo phiên bản đã cài:

```bash
# Đứng trong thư mục gốc collection
ansible-test sanity
ansible-test units
ansible-test integration config_line_check
```

Công cụ test có thể cần Python interpreter, dependency và container/VM phù hợp; một số test bắt buộc sử dụng môi trường được Ansible hỗ trợ. Không coi việc chạy `ansible-test sanity` thành công là bằng chứng module đã đúng mọi trường hợp nghiệp vụ.

### Những trường hợp module nên được test

| Tình huống | Kỳ vọng |
| --- | --- |
| File UTF-8 chứa dòng chính xác | `exists=true`, `matches=true`, `line_number` đúng, `changed=false` |
| File không chứa dòng | `matches=false`, không fail nếu strict false |
| File không tồn tại | `exists=false`, không fail nếu strict false |
| `fail_on_mismatch=true` và thiếu dòng/file | Task failed, message không lộ nội dung cần tìm |
| File không đọc được | Task failed có thông báo phù hợp, không sửa file |
| File encoding không hợp lệ | Task failed, nêu giới hạn UTF-8 |
| Chạy trong check mode | Không thay đổi file, kết quả kiểm tra nhất quán |
| Dòng có khoảng trắng, CRLF | So khớp theo hợp đồng đã mô tả |
| Thực thi qua FQCN sau khi build/install | Plugin được tìm đúng namespace |

Những test trên giúp phát hiện bug và thay đổi không tương thích trước khi các role ở nhiều repository nâng version collection.

## 13. Build gói và cài thử trên môi trường sạch

Từ **thư mục gốc collection**:

```bash
cd collections/ansible_collections/acme/ops_tools

ansible-galaxy collection build . \
  --output-path /tmp/ansible-collection-dist
```

Với version `1.0.0` trong `galaxy.yml`, artifact dự kiến có dạng:

```text
/tmp/ansible-collection-dist/acme-ops_tools-1.0.0.tar.gz
```

Gói này là file phân phối collection. Không nhầm với `tar.gz` dữ liệu ứng dụng dùng trên managed node.

Cài bản build vào một thư mục thử riêng, tránh vô tình sử dụng bản collection đã cài từ trước:

```bash
ansible-galaxy collection install \
  /tmp/ansible-collection-dist/acme-ops_tools-1.0.0.tar.gz \
  -p /tmp/ansible-collection-test

ANSIBLE_COLLECTIONS_PATH=/tmp/ansible-collection-test \
  ansible-doc -t module acme.ops_tools.config_line_check

ANSIBLE_COLLECTIONS_PATH=/tmp/ansible-collection-test \
  ansible-doc -t filter acme.ops_tools.normalize_service_name
```

Nếu test thành công trong cây source nhưng thất bại sau khi cài bản build, có thể có vấn đề **tệp bị loại khỏi gói, manifest, đường dẫn package hoặc dependency**. Mục tiêu là kiểm thử **artifact mà người dùng thực sự sẽ cài**, không chỉ thư mục mã nguồn ở máy tác giả.

Hãy xem danh sách file trong artifact trước khi công bố; không để lẫn private key, Vault password, file `.env`, output build cũ, log, test secrets hoặc cache Python. Kiểm soát nội dung build bằng metadata/quy tắc loại trừ phù hợp, đồng thời xác minh README và tài liệu vẫn được đóng gói.

## 14. Quản lý dependency và phiên bản collection

Collection có thể phụ thuộc:

1. **Ansible Core:** phiên bản interpreter và API plugin/module.
2. **Collections khác:** khai báo trong `galaxy.yml` và giải quyết qua Galaxy/Automation Hub.
3. **Python libraries:** như SDK cloud, thư viện HTTP hoặc thư viện của vendor. Không phải lúc nào hệ thống cài collection cũng tự cài chúng.
4. **Executable/OS packages:** chạy ở controller hay managed node tùy loại plugin/module.
5. **External API:** endpoint, auth, network, giới hạn và phiên bản schema.

Ví dụ một collection có phụ thuộc collection khác:

```yaml
dependencies:
  ansible.posix: ">=1.5.0,<3.0.0"
```

Đây là ví dụ thay thế phần `dependencies: {}` trong `galaxy.yml`, không phải yêu cầu thật của module `config_line_check`. Nếu phát hành, phải chốt dải version dựa trên test matrix và quy tắc tương thích. Với yêu cầu reproducibility, **manifest được người dùng cài** nên chốt collection ở version cụ thể, đồng thời dùng Execution Environment đã kiểm thử.

### Consumer cài collection bằng requirements

**`requirements.yml`** ở repository dùng collection:

```yaml
---
collections:
  - name: acme.ops_tools
    version: "==1.0.0"
```

Cài:

```bash
ansible-galaxy collection install -r requirements.yml
```

Ví dụ trên chỉ chạy nếu `acme.ops_tools` đã được publish tới một Galaxy/Automation Hub mà controller truy cập được. Trước khi publish, dùng đường dẫn artifact local như mục 13.

Version pin giúp tránh việc pipeline vô tình cài bản mới khi release được cập nhật. Nhưng Git commit playbook + collection version **chưa đủ** nếu Python runtime/EE, API ngoài và inventory vẫn thay đổi; hãy lưu dấu vết toàn bộ các thành phần ảnh hưởng kết quả chạy.

## 15. Quy ước phát hành và tương thích ngược

Áp dụng một chính sách phiên bản nhất quán, thường dựa trên **Semantic Versioning**:

| Loại thay đổi | Ví dụ | Tác động phiên bản thường gặp |
| --- | --- | --- |
| Sửa bug không làm đổi hợp đồng đã công bố | Xử lý đúng CRLF, giữ output như cũ | Patch |
| Thêm option tùy chọn với default an toàn | Thêm `ignore_case` mặc định false | Minor |
| Đổi tên tham số hoặc output không tương thích | Bỏ `fail_on_mismatch`, đổi `matches` thành `found` | Major |
| Đổi logic chuẩn hóa tên | Một số input tạo slug khác trước | Cần đánh giá breaking change |
| Thay Python/Ansible Core tối thiểu | Loại bỏ runtime đang được hỗ trợ | Cần đánh giá và công bố rõ |

**`version_added` trong module/filter documentation** cho biết thành phần được giới thiệu từ version collection nào. Khi thêm option mới, có thể tài liệu hóa version tương ứng. Giữ changelog để người dùng quyết định nâng cấp.

Đừng gán version `1.0.0` ở `galaxy.yml` nhưng trong README lại viết bản phát hành khác. Tài liệu, artifact và tag/release Git nên có quan hệ một-một rõ ràng.

### Release checklist

1. Review code và kiểm tra phạm vi quyền của module/plugin.
2. Chạy lint, sanity, unit và integration tests trong ma trận OS/Ansible đã công bố.
3. Kiểm tra `DOCUMENTATION`, `EXAMPLES`, `RETURN` bằng `ansible-doc`.
4. Cập nhật `README.md`, hướng dẫn upgrade, changelog và version.
5. Build artifact từ commit/tag đã được review.
6. Kiểm tra chính xác nội dung artifact; không chứa credentials.
7. Cài và chạy thử **bản build**, không chỉ chạy từ source tree.
8. Công bố lên kho được tổ chức phê duyệt, phân quyền publish riêng.
9. Ghi checksum/digest hoặc provenance/chữ ký theo chính sách chuỗi cung ứng.
10. Nâng version ở consumer repository sau khi staging đã được kiểm thử.

## 16. Phát hành nội bộ và tích hợp AWX/Automation Controller

Trong doanh nghiệp, collection có thể được phát hành lên **private Automation Hub hoặc Galaxy server** được quản trị. Luồng khái quát:

```mermaid
flowchart TD
    A["Commit/tag collection đã review"] --> B["Sanity + unit + integration"]
    B --> C["Build collection tar.gz"]
    C --> D["Kiểm artifact và dependency"]
    D --> E["Publish tới kho nội bộ"]
    E --> F["Consumer pin version trong requirements"]
    F --> G["Execution Environment / Project Sync"]
    G --> H["Job Template chạy staging"]
    H --> I["Health / bằng chứng chạy / release production"]
```

Ví dụ lệnh publish **chỉ là minh họa giao diện** khi client đã cấu hình Galaxy server và credential qua cơ chế an toàn:

```bash
ansible-galaxy collection publish \
  /tmp/ansible-collection-dist/acme-ops_tools-1.0.0.tar.gz \
  --server internal_hub
```

Câu lệnh trên **đẩy gói lên kho bên ngoài**, chỉ thực hiện khi được phép. Phải cấu hình server, credential và chính sách xuất bản đúng phiên bản client; tránh đặt API token vào lệnh hoặc commit cấu hình chứa secret.

### Collection được cung cấp cho job AWX ở đâu?

Tùy phiên bản AWX/Controller và chính sách tổ chức, collection có thể được:

- Đóng trong **Execution Environment (EE)** đã build và pin image digest.
- Tải theo `collections/requirements.yml` của Project nếu cơ chế Controller hỗ trợ và được bật.
- Cấp bằng một quy trình chuẩn bị dependency khác được nền tảng hỗ trợ.

Không mặc định collection nằm trong source repo nên runtime job chắc chắn thấy nó. Khi chạy AWX, kiểm tra **EE thực tế, collection path, manifest dependency và Job Template**. Bản `ansible-doc` chạy trên laptop không phải bằng chứng cho runtime của job Controller.

### Git source và dependency version phải được liên kết

Một báo cáo triển khai có ích nên chứa:

- Git commit của playbook/role/collection consumer.
- Collection `acme.ops_tools` version và nguồn artifact được cài.
- Phiên bản Ansible Core, Python và EE digest.
- Inventory/limit và job ID.
- Kết quả module, recap, health check và lỗi.
- Chứng cứ phê duyệt nếu có.

Điều này giúp điều tra khi một job hôm trước dùng module v1.0.0 nhưng hôm nay đã nâng v1.1.0 và thay đổi cách xác định kết quả.

## 17. Bảo mật khi viết plugin và module

Phần mở rộng chạy với quyền của controller hoặc managed node nên cần thiết kế an toàn ngay từ đầu.

| Rủi ro | Ví dụ | Cách giảm thiểu |
| --- | --- | --- |
| Secret trong log | In API token từ input/output | Option có `no_log` phù hợp, không debug dữ liệu nhạy cảm |
| Quyền quá cao | Module luôn yêu cầu root | Chỉ dùng `become` cho task cần quyền |
| Lệnh shell không an toàn | Ghép input trực tiếp vào shell | Tránh shell hoặc dùng API/argv và validate input |
| Ghi file không an toàn | Mở file nhạy cảm với mode mặc định rộng | Ghi nguyên tử khi cần, owner/mode rõ, không lộ file tạm |
| Module không idempotent | Ghi file ở mọi lượt | Kiểm tra hiện trạng; trả `changed` trung thực |
| Plugin phụ thuộc network không ổn định | Gọi API lúc render mà không timeout | Timeout, retry có kiểm soát, nêu side effect và error |
| Dependency độc hại/lỗi thời | Cài SDK/collection nguồn không kiểm duyệt | Pin, scan, review và kho đáng tin |
| Upload nhầm file nhạy cảm | Gói `tar.gz` chứa token hoặc key | Kiểm manifest/artifact, ignore file và CI gate |
| Trộn code và credential | API key hardcode trong plugin | Credential store/Vault, không lưu secret trong source |
| Thu thập dữ liệu quá mức | Module trả toàn bộ config/hostvars | Chỉ trả trường cần thiết, phân quyền và retention |

**`no_log` không thay thế quyền và cơ chế bảo vệ khác.** Nếu module nhận một option `token`, có thể khai báo `token=dict(type='str', no_log=True)` trong `argument_spec` để Ansible hạn chế hiển thị giá trị trong kết quả thông thường; đồng thời không tự in token trong message hoặc traceback. Với secret, cần thiết kế test bảo mật trước khi phát hành.

Filter trong ví dụ chỉ biến đổi chuỗi, không sử dụng network hoặc shell. Đây là mẫu tốt cho những biểu thức Jinja2 nên có tính quyết định (*deterministic*) và dễ kiểm thử.

## 18. Khi build/install thành công nhưng người dùng vẫn không gọi được module

Những lỗi hay gặp:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `couldn't resolve module/action` | Collection không ở search path, namespace sai, filename sai | `ansible-doc`, `ANSIBLE_COLLECTIONS_PATH`, cây `ansible_collections` |
| Filter báo “No filter named ...” | Plugin không được nạp hoặc tên trả trong `filters()` khác | File `plugins/filter/`, FQCN và `ansible-doc -t filter` |
| Galaxy build từ chối | `galaxy.yml` thiếu/sai metadata, version không hợp lệ | Kiểm `galaxy.yml` và command build |
| README có ví dụ nhưng `ansible-doc` không hiển thị | `DOCUMENTATION` lỗi định dạng hoặc file không được đóng gói | `ansible-test sanity` và cài artifact kiểm tra |
| Cài source chạy, cài tarball lỗi | Build bỏ sót file hoặc nguồn path khác | Kiểm nội dung tar.gz và môi trường cài sạch |
| Module import thất bại | Thiếu Python package trên node hoặc module_utils sai | Kiểm traceback, EE và môi trường managed node |
| Kết quả luôn changed | Logic module trả changed sai | So sánh trạng thái trước/sau; test idempotence |
| Check mode vẫn ghi file | Module bỏ qua `module.check_mode` | Bổ sung nhánh dự đoán và không ghi trong check mode |
| Role nội bộ gọi nhầm module | Dùng short name trùng với module khác | Chuyển sang FQCN |
| AWX không nhận collection mới | EE hoặc Project dependency chưa cập nhật, sync cache | Kiểm job metadata, collection path, EE digest và Project Update |
| Release mới làm consumer lỗi | Thay đổi API chưa báo breaking change | Kiểm semver/changelog, pin bản cũ và sửa/test migration |
| Publish từ CI bị từ chối | Token hoặc namespace thiếu quyền | Cấp publish credential đúng nơi, không in token |

**Chẩn đoán theo lớp**: source tree → metadata → build artifact → install path → plugin resolution → runtime dependency → playbook input → hành vi trên host. Không cố sửa bằng cách copy thủ công module tới `library/` của từng playbook vì sẽ mất kiểm soát phiên bản collection.

## 19. Quy trình thực hành end-to-end

Một cách triển khai có thể lặp lại từ lab đến phát hành:

```mermaid
flowchart TD
    A["Xác nhận module/plugin có sẵn chưa"] --> B["Thiết kế hợp đồng input/output"]
    B --> C["Tạo collection và galaxy.yml"]
    C --> D["Viết module + filter + docs"]
    D --> E["Sanity, unit và integration test"]
    E --> F["Build tar.gz"]
    F --> G["Cài sạch và thử bằng FQCN"]
    G --> H["Pin version ở consumer"]
    H --> I["Duyệt release và phát hành"]
    I --> J["Chạy staging/CI/AWX và thu evidence"]
```

Gợi ý trình tự thực hành:

1. Tạo collection `acme.ops_tools` bằng Galaxy CLI trong thư mục lab.
2. Thêm `galaxy.yml`, `meta/runtime.yml`, hai file `plugins/modules/` và `plugins/filter/`.
3. Viết README và docs, xác định giới hạn UTF-8/ASCII/check mode.
4. Thử `ansible-doc` để chắc rằng người dùng có thể tìm help.
5. Tạo test filter chuẩn hóa slug và integration test module đọc file tạm.
6. Chạy `ansible-test sanity`, `units` và `integration` trong môi trường được chuẩn bị.
7. Build tarball, cài vào một collections path sạch.
8. Dùng playbook gọi FQCN module và filter trên host thử nghiệm.
9. Pin collection version trong requirements của consumer, kiểm tra EE nếu dùng AWX.
10. Tạo release/changelog sau review và lưu commit, checksum cùng kết quả CI.

**Không cần chờ publish** mới kiểm thử nội dung. Build local + install local giúp phát hiện nhiều lỗi cấu trúc trước khi người dùng khác phụ thuộc vào version đã công bố.

## 20. Bài tập thực hành

**Bài 1 — Chọn đúng loại extension.** Với các yêu cầu “chuẩn hóa tên”, “kiểm tra một file trên host”, “lấy danh sách host từ API”, “ghi log sau mỗi job” và “cập nhật cloud resource”, hãy chọn filter, module, inventory plugin, callback hoặc module sẵn có. Giải thích nơi chạy và đầu ra.

**Bài 2 — Tạo collection.** Khởi tạo `acme.ops_tools` trong cấu trúc chuẩn. Xác định nhiệm vụ của `galaxy.yml`, `meta/runtime.yml`, `plugins/modules/` và `plugins/filter/`. Không tạo file outside workspace lab.

**Bài 3 — Hoàn thiện module.** Viết `config_line_check.py` theo mục 5. Thử với file UTF-8 chứa dòng `port=8080`, sau đó thử file thiếu và dòng không có. Kiểm tra `changed=false` và kết quả `fail_on_mismatch`.

**Bài 4 — Check mode và idempotence.** Chạy module ở check mode và chạy thật hai lượt trên cùng file. Chứng minh module không ghi file, cả hai lượt không báo changed. Giải thích tại sao đây là hợp đồng đúng với module chỉ đọc.

**Bài 5 — Viết filter.** Triển khai `normalize_service_name` và test input `Demo API Staging`, `API__Web 02`, chuỗi rỗng và số nguyên. Xác định chính sách nếu người dùng truyền tên tiếng Việt có dấu.

**Bài 6 — Tài liệu sử dụng.** Viết `README.md` và `docs/usage.md` với installation, version, FQCN, input/output, hạn chế, check mode và ví dụ. Xác nhận help bằng `ansible-doc` cho module và filter.

**Bài 7 — Kiểm thử trong collection.** Viết unit tests cho filter và integration test module với `tempfile`/`copy`/`assert`/cleanup. Chạy test trong môi trường lab đã được chuẩn bị.

**Bài 8 — Build và cài sạch.** Build tarball, cài vào thư mục khác với source tree, nạp FQCN của hai plugin và kiểm nội dung gói. Giải thích vì sao test từ source thôi chưa đủ.

**Bài 9 — Mô phỏng nâng phiên bản.** Giả lập thêm option filter không bắt buộc, cập nhật changelog và version. Trình bày tiêu chí đánh giá thay đổi nào cần major release.

**Bài 10 — CI và Controller.** Thiết kế pipeline để review, chạy test, build, kiểm artifact, publish nội bộ sau phê duyệt, cài pin version trong EE/Project và chạy staging. Liệt kê secret tuyệt đối không được đóng gói hoặc lưu trong log.

### Câu hỏi tự đánh giá

1. Collection khác role và module như thế nào?
2. Vì sao dùng FQCN giúp giảm xung đột tên plugin/module?
3. `galaxy.yml` quản lý những metadata nào?
4. Vì sao module nên có `DOCUMENTATION`, `EXAMPLES` và `RETURN`?
5. `exit_json` khác `fail_json` ở tình huống nào?
6. Tại sao module chỉ đọc có thể hỗ trợ check mode và luôn `changed=false`?
7. `FilterModule.filters()` trả về cấu trúc nào, và filter chạy ở đâu?
8. Khi nào nên đặt mã ở `plugins/module_utils/`?
9. Vì sao cần kiểm thử artifact tarball sau build thay vì chỉ kiểm thử source?
10. Pin Project Git revision có đủ để pin dependency collection của job không?
11. `ansible-doc` giúp gì và không chứng minh được điều gì?
12. Nếu collection cần Python SDK trên managed node, chỉ khai trong `galaxy.yml` đã đủ chưa?
13. Vì sao đổi thuật toán filter có thể là breaking change?
14. Cần lưu bằng chứng nào để truy vết collection version đã dùng trong một job AWX?
15. Vì sao không nên đưa SSH private key hoặc Vault password vào artifact collection?

## Ghi nhớ

- **Collection là đơn vị phân phối và version hóa** nội dung Ansible, không chỉ là thư mục chứa mã Python.
- **Module có hợp đồng task**, input/output và `changed`/check mode; **filter plugin biến đổi dữ liệu Jinja2** theo giao diện plugin riêng.
- **FQCN, `galaxy.yml` và layout `ansible_collections`** giúp Ansible tìm đúng thành phần và người dùng cài đúng phiên bản.
- **`DOCUMENTATION`/`EXAMPLES`/`RETURN`, README và docs** là một phần của API công khai; mã chạy được nhưng thiếu tài liệu vẫn khó vận hành an toàn.
- **Sanity/unit/integration tests + build/install thử trên môi trường sạch** giúp phát hiện lỗi trước khi phát hành.
- **Pin dependency, tách credential, kiểm artifact và lưu job evidence** giúp dùng collection nhất quán trong CI/CD, AWX/Controller và nhiều host.
- **Ưu tiên module có sẵn trước khi mở rộng**, và khi đã tự viết thì phải bảo trì bảo mật, tương thích và phiên bản như một sản phẩm phần mềm thực thụ.
