# Tạo module với AnsibleModule và khai báo argument_spec

## 1. Vì sao cần tự viết module Ansible?

Ansible đã có hàng nghìn module để quản lý file, package, dịch vụ, cloud, container và Windows. Với phần lớn tác vụ cấu hình hạ tầng, **ưu tiên dùng module có sẵn** như `ansible.builtin.file`, `ansible.builtin.template`, `ansible.builtin.service` hoặc module từ collection đã được kiểm chứng. Tuy nhiên, một sản phẩm nội bộ có thể cung cấp API đặc thù, một thiết bị mạng có giao thức riêng, hoặc một hệ thống ứng dụng có khái niệm trạng thái mà module hiện tại chưa hỗ trợ. Đó là lúc cần **custom module**.

Một custom module là đơn vị thực thi mà Ansible gọi từ một task. Module nhận tham số, xác minh đầu vào, đọc trạng thái hiện tại, áp dụng thay đổi nếu cần và trả kết quả cho playbook dưới dạng JSON. Với Python, lớp `AnsibleModule` trong `ansible.module_utils.basic` hỗ trợ các công việc nền tảng: phân tích tham số, kiểm tra kiểu, áp dụng giá trị mặc định, xử lý một số ràng buộc giữa tham số, check mode và trả kết quả.

Trong chương **Mở rộng Ansible**, bài này nối tiếp kiến thức inventory, kết nối, playbook, Jinja2, roles, collections, Vault và kiểm tra thay đổi trước khi chạy. Mục tiêu không phải thay thế các module lõi, mà là biết **thiết kế một giao diện module có thể dùng lại an toàn** khi Ansible chưa có thành phần phù hợp.

Sau bài này, bạn có thể:

1. Giải thích nơi module Python được thực thi và dữ liệu được truyền như thế nào.
2. Tạo module trong thư mục `library/` hoặc `plugins/modules/` của collection.
3. Khai báo `argument_spec` với `type`, `required`, `default`, `choices`, `elements`, `options`, `aliases` và `no_log`.
4. Sử dụng `required_if`, `mutually_exclusive`, `required_one_of` và các quy tắc liên quan để ngăn tham số mâu thuẫn.
5. Viết module có `supports_check_mode=True`, báo `changed` chính xác, dùng `exit_json`/`fail_json` và không tạo tác dụng phụ trong check mode.
6. Gọi module từ playbook, đọc tài liệu bằng `ansible-doc`, kiểm thử lỗi đầu vào, idempotency và đóng gói thành collection.

**Phạm vi lab:** Ví dụ chính tạo hoặc xóa một marker text trong thư mục riêng ở `/tmp` trên Linux/POSIX. Đây là module để học cơ chế Ansible, **không phải công cụ sản xuất** để quản lý file tùy ý hoặc lưu bí mật. Khi cần quản lý file thông thường, dùng `ansible.builtin.copy`/`file` thay vì phát minh lại module.

## 2. Phân biệt module, plugin và nơi thực thi

| Thành phần | Nhiệm vụ | Nơi thường chạy |
|---|---|---|
| Playbook/task | Chọn module, truyền arguments, điều kiện và host | Bộ điều phối trên control node |
| **Python module** | Tương tác hệ thống/API và trả kết quả chuẩn | Managed host, hoặc delegated/local host nếu task được ủy quyền |
| `AnsibleModule` | Kiểm tra options, cung cấp `params`, `check_mode`, `exit_json`, `fail_json` | Bên trong tiến trình module |
| Action plugin | Có thể điều phối thao tác ở control node trước/sau module | Control node |
| Lookup/filter plugin | Lấy hoặc biến đổi dữ liệu trong biểu thức Jinja2 | Thường trên control node |
| Module utilities | Hàm dùng chung được đóng gói để module sử dụng | Cùng môi trường thực thi module |

```mermaid
flowchart LR
    P[Playbook + inventory] --> T[Task gọi lab_marker]
    T --> C[Ansible control node chuẩn bị module và args]
    C --> R[Host thực thi: managed, delegated hoặc localhost]
    R --> A[AnsibleModule đọc argument_spec]
    A --> V[Validate params và desired state]
    V --> E[Kiểm tra trạng thái / thao tác nếu cần]
    E --> J[exit_json hoặc fail_json]
    J --> P
```

Đừng nhầm **custom module** với **module Python được import trực tiếp từ playbook**. Bạn gọi module bằng tên trong một task YAML; Ansible tìm plugin qua `library/` hoặc collection, chuẩn bị thực thi và xử lý JSON kết quả. Với module Python POSIX chạy từ xa, managed host thường cần Python interpreter tương thích. Nếu module được `delegate_to: localhost`, nó chạy trong môi trường control node hoặc execution environment của job. Không mặc định thư viện Python có trên laptop sẽ có ở managed host.

Một module chỉ **đọc trạng thái** nên trả `changed=False`; một module quản lý trạng thái mong muốn cần xác định khi nào thực sự thay đổi. Module không nên dùng `print` để gửi thông báo bất kỳ ra stdout vì stdout là kênh trả JSON cho Ansible.

## 3. Khi nào nên tạo module và khi nào không?

| Nhu cầu | Giải pháp ưu tiên | Vì sao? |
|---|---|---|
| Tạo file cấu hình bằng Jinja2 | `ansible.builtin.template` | Đã xử lý diff, quyền file, nội dung và idempotency |
| Cài package, restart dịch vụ | Module package/service tương ứng OS | Có semantics trạng thái mong muốn |
| Một API đơn giản chưa có module | Có thể dùng `ansible.builtin.uri` | Ít code hơn nếu chỉ vài request |
| API nội bộ phức tạp có trạng thái `present/absent` | **Custom module** | Tái sử dụng validate/state/result nhất quán |
| Chỉ muốn biến đổi dữ liệu trong Jinja2 | Filter plugin | Không cần module thực thi trên host |
| Cần lấy dữ liệu từ Vault hoặc hệ thống secrets lúc render | Lookup plugin đã kiểm chứng | Chạy ở nơi nạp biến, không cần sửa host |
| Cần kết hợp nhiều bước ở controller với module từ xa | Action plugin/role tùy nhu cầu | Tránh lẫn lộn lớp điều phối và thực thi |

**Quy tắc chọn:** Đầu tiên tìm module hiện có, kiểm tra documentation, tính idempotent và chính sách hỗ trợ. Chỉ viết mới khi có khoảng trống chức năng rõ, có người bảo trì và có kế hoạch kiểm thử. Một script chạy bằng `shell` có thể là bước thử ban đầu, nhưng nếu dùng lại nhiều nơi và cần ràng buộc inputs, check mode hoặc kết quả có cấu trúc thì module thường phù hợp hơn.

## 4. Cấu trúc dự án lab và điểm Ansible tìm module

```text
ansible-custom-module-lab/
├── library/
│   └── lab_marker.py
├── inventory.yml
└── demo.yml
```

Trong một dự án thông thường, Ansible có thể phát hiện custom module dưới `library/` bên cạnh playbook hoặc dùng `ANSIBLE_LIBRARY`/`library` trong `ansible.cfg` để khai báo đường tìm kiếm. Với bài học này, ta dùng `library/lab_marker.py`. Tên module khi gọi trong playbook là **`lab_marker`**.

Ví dụ inventory chỉ chạy máy local (không cần host thật):

```yaml
# inventory.yml
---
all:
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

Nếu muốn chia sẻ module cho nhiều repo, nên xây **collection**:

```text
ansible_collections/
└── demo/
    └── platform/
        ├── galaxy.yml
        └── plugins/
            └── modules/
                └── lab_marker.py
```

Khi đóng gói trong collection `demo.platform`, tên gọi đầy đủ sẽ là `demo.platform.lab_marker` (FQCN). Cấu trúc và metadata chính thức của collection cần được tạo/kiểm tra theo quy trình Galaxy; không chỉ đổi vị trí file là đã có một artifact collection phát hành hợp lệ.

## 5. Khái niệm `argument_spec`: hợp đồng đầu vào của module

`argument_spec` là một dictionary ánh xạ **tên tham số** sang **quy tắc khai báo**. Ví dụ tối giản:

```python
from ansible.module_utils.basic import AnsibleModule

module = AnsibleModule(
    argument_spec=dict(
        name=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        value=dict(type='str'),
    ),
    required_if=[('state', 'present', ['value'])],
    supports_check_mode=True,
)
```

Trong đó:

- `name` bắt buộc là chuỗi; Ansible sẽ kiểm tra tham số này có được cung cấp không.
- `state` là chuỗi chỉ nhận `present` hoặc `absent`; nếu không truyền sẽ mặc định `present`.
- `value` là chuỗi tùy chọn ở mức khai báo từng tham số, nhưng trở thành **bắt buộc khi `state=present`** nhờ `required_if`.
- `supports_check_mode=True` nói rằng module tự đảm bảo có thể dự báo thay đổi mà không ghi dữ liệu trong check mode.

Không khai báo `required=True` và `default=...` cho **cùng một tham số**: nếu đã có giá trị mặc định, ý nghĩa bắt buộc truyền sẽ không còn rõ. Nếu một quy tắc phụ thuộc trạng thái, dùng `required_if` thay vì ép truyền tất cả mọi lúc.

### 5.1. Những thuộc tính thường dùng

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `type` | `'str'`, `'bool'`, `'int'`, `'path'`, `'list'`, `'dict'` | Kiểm tra/chuyển kiểu hợp lệ |
| `required` | `True` | Tham số phải được cung cấp |
| `default` | `'present'` | Giá trị nếu không truyền tham số |
| `choices` | `['present', 'absent']` | Chỉ chấp nhận các giá trị được liệt kê |
| `aliases` | `['pkg']` | Tên thay thế cho tham số, dùng có chủ đích |
| `no_log` | `True` | Đánh dấu giá trị là nhạy cảm để Ansible che trong output/log |
| `elements` | `'str'` trong `type='list'` | Kiểm tra kiểu từng phần tử |
| `options` | Dict của các spec con | Kiểm tra cấu trúc nested dict |
| `fallback` | `(env_fallback, ['APP_TOKEN'])` | Lấy giá trị từ nguồn fallback phù hợp |

Các giá trị `type` khác còn có `float`, `raw`, `json` hoặc kiểu đơn vị như `bytes`, `bits`; hãy dùng loại phù hợp tài liệu của phiên bản `ansible-core` đang chạy. Dùng `raw` chỉ khi thực sự cần giữ nguyên kiểu vì nó giảm khả năng validation.

**Phân biệt validation và security:** `type='path'` giúp xử lý giá trị như đường dẫn, nhưng **không tự chặn path traversal hoặc bảo đảm đường dẫn ở trong thư mục được phép**. `choices` kiểm tra giá trị thuộc tập hợp, không xác minh người gọi có quyền quản trị tài nguyên đó. Với API token hoặc mật khẩu, `no_log=True` là thiết kế quan trọng nhưng vẫn cần bảo vệ secrets ở nguồn cấp, đường truyền và trên máy đích.

### 5.2. Kiểu danh sách và cấu trúc lồng nhau

Khi module thực sự cần dữ liệu phức tạp, khai báo thêm `elements` và `options` để kiểm tra sâu hơn:

```python
argument_spec = dict(
    servers=dict(type='list', elements='str', default=[]),
    connection=dict(
        type='dict',
        required=True,
        options=dict(
            host=dict(type='str', required=True),
            port=dict(type='int', default=443),
            verify_tls=dict(type='bool', default=True),
        ),
    ),
)
```

Với spec này, Ansible kiểm tra `servers` là danh sách chuỗi, `connection.host` được cung cấp và `connection.port` có kiểu số nguyên. Tuy nhiên, `port=70000` vẫn có thể qua kiểm tra **kiểu**; module phải tự kiểm tra **phạm vi** `1..65535`. Tương tự, một tên hostname có kiểu `str` không đồng nghĩa đã qua kiểm tra format, DNS hoặc quyền kết nối.

Nếu dữ liệu lồng nhau trở nên rất lớn, cân nhắc tách giao diện thành các module nhỏ hoặc dùng một module có trách nhiệm rõ thay vì tạo một `argument_spec` quá phức tạp. Không biến module thành ngôn ngữ cấu hình mới khó kiểm thử.

### 5.3. Ràng buộc giữa nhiều tham số

Các ràng buộc ở cấp `AnsibleModule()` giúp từ chối combinations không hợp lệ **trước khi bắt đầu xử lý trạng thái**:

```python
module = AnsibleModule(
    argument_spec=dict(
        token=dict(type='str', no_log=True),
        username=dict(type='str'),
        password=dict(type='str', no_log=True),
        method=dict(type='str', choices=['token', 'basic'], required=True),
    ),
    mutually_exclusive=[('token', 'password')],
    required_if=[
        ('method', 'token', ['token']),
        ('method', 'basic', ['username', 'password'], True),
    ],
    required_together=[('username', 'password')],
    supports_check_mode=True,
)
```

Trong ví dụ này, cặp `username` và `password` phải cùng xuất hiện; khi `method=basic` phải có cả hai. Với `method=token`, phải có `token`. `mutually_exclusive` từ chối `token` và `password` xuất hiện đồng thời. Tuy nhiên, một input có `method=basic` và `token` nhưng không có password có thể đã bị từ chối do required rules; nếu muốn **mọi tham số thừa** đều bị cấm theo từng phương thức, cần bổ sung validation nghiệp vụ. Các ràng buộc khai báo không thay thế toàn bộ logic bảo mật.

Các lựa chọn khác:

- `required_one_of=[('token', 'username')]`: ít nhất một trong các tham số được cung cấp.
- Kết hợp `required_one_of` với `mutually_exclusive` cho cùng nhóm khi cần **chính xác một**.
- `required_together=[('username', 'password')]`: nếu có một phải có cả hai.
- `required_if=[('state', 'present', ['value'])]`: chỉ bắt buộc `value` khi cần tạo/cập nhật.
- `required_by={'token': ['api_url']}`: khi truyền `token`, cần cung cấp `api_url` theo cấu trúc được phiên bản Ansible hỗ trợ.

Các đoạn trên là **ví dụ về giao diện khai báo**, không phải module API hoàn chỉnh. Đừng đặt cả `required=True` và `default` trên cùng một option; không dùng `aliases` để giữ vô hạn những tên cũ gây khó đọc. Với secret, đánh dấu `no_log: True` ở tham số và thêm `no_log: true` ở task nếu cả response hoặc ngữ cảnh task có thể nhạy cảm.

## 6. Ví dụ hoàn chỉnh: module `lab_marker.py`

Module lab sau quản lý một marker cho một tên đã được kiểm tra, nằm trong thư mục riêng `/tmp/ansible-extension-markers`:

- `state=present`: marker tồn tại và chứa đúng một dòng `value`.
- `state=absent`: marker không tồn tại.
- Nếu trạng thái đã đúng, trả `changed=False`.
- Nếu có khác biệt, trả `changed=True`; trong check mode **chỉ dự báo**, không tạo/xóa file.
- Chỉ chấp nhận `name` theo mẫu `[A-Za-z][A-Za-z0-9_-]{0,31}`, tránh gắn path bất kỳ vào input.

**Lý do chọn ví dụ:** tệp marker dễ quan sát, không cần cloud/API thật và thể hiện được toàn bộ chu kỳ `argument_spec → validate → read current → compare desired → check mode → apply → result`. Không sử dụng marker này để lưu mật khẩu, khóa SSH hoặc dữ liệu bí mật; đối với cấu hình file thực tế, nên dùng module `ansible.builtin.copy`/`template`.

Tạo `library/lab_marker.py` trong dự án thực hành với nội dung:

```python
#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2026, Example Developer <developer@example.test>
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: lab_marker
short_description: Manage a simple marker file for an Ansible lab
version_added: '1.0.0'
description:
  - Creates, updates or removes a non-secret lab marker.
  - This module is for learning and is not a general file manager.
options:
  name:
    description:
      - Marker identifier, starting with a letter.
      - Only letters, numbers, underscores and hyphens are allowed.
    type: str
    required: true
  state:
    description:
      - Whether the marker must exist or be absent.
    type: str
    choices: [present, absent]
    default: present
  value:
    description:
      - Plain-text marker value.
      - Required when I(state=present); ignored when I(state=absent).
    type: str
    required: false
notes:
  - Does not store passwords or other sensitive information.
  - Uses a fixed private laboratory directory under /tmp.
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
author:
  - Example Developer (@example)
'''

EXAMPLES = r'''
- name: Ensure demo marker exists
  lab_marker:
    name: api_ready
    state: present
    value: ready

- name: Remove demo marker
  lab_marker:
    name: api_ready
    state: absent
'''

RETURN = r'''
path:
  description: Absolute path of the marker file.
  returned: always
  type: str
  sample: /tmp/ansible-extension-markers/api_ready.txt
state:
  description: Requested marker state.
  returned: always
  type: str
  sample: present
check_mode:
  description: Whether the module executed in check mode.
  returned: always
  type: bool
  sample: false
'''

import os
import re
import stat
import tempfile

from ansible.module_utils.basic import AnsibleModule


LAB_DIR = '/tmp/ansible-extension-markers'
NAME_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_-]{0,31}$')


def validate_private_directory(module):
    """Reject an existing unsafe directory; do not create it here."""
    try:
        info = os.lstat(LAB_DIR)
    except FileNotFoundError:
        return False
    except OSError as exc:
        module.fail_json(msg='Cannot inspect lab directory: %s' % exc)

    if not stat.S_ISDIR(info.st_mode):
        module.fail_json(msg='Lab directory path is not a directory')
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
        module.fail_json(msg='Lab directory must be owned by the current user and private')
    return True


def read_marker(module, path):
    """Read only a small regular marker; never follow a marker symlink."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None, None
    except OSError as exc:
        module.fail_json(msg='Cannot inspect marker: %s' % exc)

    if not stat.S_ISREG(info.st_mode):
        module.fail_json(msg='Marker path is not a regular file')
    if info.st_size > 4096:
        module.fail_json(msg='Marker is larger than the lab limit')

    try:
        with open(path, 'rb') as stream:
            data = stream.read()
    except OSError as exc:
        module.fail_json(msg='Cannot read marker: %s' % exc)
    return data, stat.S_IMODE(info.st_mode)


def write_marker(module, path, desired):
    """Write a private temporary file in the same directory, then replace."""
    temp_path = None
    try:
        temp_fd, temp_path = tempfile.mkstemp(prefix='.marker-', dir=LAB_DIR)
        with os.fdopen(temp_fd, 'wb') as stream:
            stream.write(desired)
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, path)
    except OSError as exc:
        module.fail_json(msg='Cannot write marker: %s' % exc)
    finally:
        if temp_path is not None and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type='str', required=True),
            state=dict(type='str', choices=['present', 'absent'], default='present'),
            value=dict(type='str'),
        ),
        required_if=[('state', 'present', ['value'])],
        supports_check_mode=True,
    )

    name = module.params['name']
    state = module.params['state']
    value = module.params['value']

    if NAME_RE.fullmatch(name) is None:
        module.fail_json(msg='name must begin with a letter and contain 1-32 safe characters')
    if state == 'present':
        if '\n' in value or '\r' in value or len(value) > 128:
            module.fail_json(msg='value must be a single line of at most 128 characters')

    directory_exists = validate_private_directory(module)
    path = os.path.join(LAB_DIR, name + '.txt')
    current, current_mode = read_marker(module, path)

    if state == 'absent':
        changed = current is not None
        if changed and not module.check_mode:
            try:
                os.unlink(path)
            except OSError as exc:
                module.fail_json(msg='Cannot remove marker: %s' % exc)
        module.exit_json(changed=changed, path=path, state=state,
                         check_mode=module.check_mode)

    desired = (value + '\n').encode('utf-8')
    changed = current != desired or current_mode != 0o600
    if changed and not module.check_mode:
        try:
            if not directory_exists:
                os.mkdir(LAB_DIR, 0o700)
            if current != desired:
                write_marker(module, path, desired)
            else:
                os.chmod(path, 0o600)
        except OSError as exc:
            module.fail_json(msg='Cannot apply marker state: %s' % exc)

    module.exit_json(changed=changed, path=path, state=state,
                     check_mode=module.check_mode)


if __name__ == '__main__':
    main()
```

**Giới hạn có chủ ý:** Đây là minh họa trên Linux/POSIX trong thư mục riêng với dữ liệu không nhạy cảm. Dù đã kiểm tra tên, symlink, quyền thư mục và dùng tệp tạm trước khi thay thế, nó **không được thiết kế để chống mọi cuộc đua filesystem (TOCTOU)**, mọi sự cố ghi đĩa hoặc những yêu cầu SELinux/ACL/owner của file production. Với filesystem quan trọng, dùng module lõi đã kiểm thử hoặc các helper của Ansible cho thao tác file, locking và xử lý thuộc tính. Không dùng `become: true` với module lab chỉ để ghi một marker trong `/tmp`. Tên tác giả, địa chỉ liên hệ và version metadata là **ví dụ**; thay bằng thông tin thật trước khi phát hành collection.

## 7. Phân tích luồng xử lý của `AnsibleModule`

### 7.1. Định nghĩa giao diện trước khi chạy nghiệp vụ

```python
module = AnsibleModule(
    argument_spec=dict(
        name=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        value=dict(type='str'),
    ),
    required_if=[('state', 'present', ['value'])],
    supports_check_mode=True,
)
```

Trong khi khởi tạo `AnsibleModule`, Ansible áp dụng logic chuẩn hóa và kiểm tra input. Nếu một option không tồn tại, vi phạm `choices` hay quan hệ `required_if`, module có thể trả lỗi có cấu trúc trước khi gọi các hàm thao tác filesystem của chúng ta. **Tránh tự lặp lại việc phân tích boolean và integer** khi `argument_spec` đã có thể xử lý.

```python
name = module.params['name']
state = module.params['state']
value = module.params['value']
```

`module.params` là dictionary chứa giá trị đã được Ansible xử lý theo spec. Các option có `default` sẽ có giá trị tương ứng ngay cả khi không được cung cấp. Một option không bắt buộc và không có default có thể là `None`, vì vậy đừng gọi `value.strip()` hoặc `len(value)` khi chưa kiểm tra nó tồn tại. Trong ví dụ, `required_if` bảo đảm `value` có mặt khi `state=present`.

### 7.2. `argument_spec` kiểm tra kiểu, còn nghiệp vụ kiểm tra ngữ nghĩa

```python
if NAME_RE.fullmatch(name) is None:
    module.fail_json(msg='name must use safe characters')
```

`type='str'` không biết quy tắc tên marker của sản phẩm. Lớp kiểm tra riêng này giới hạn chữ cái, số, dấu gạch nối và gạch dưới để input không tạo path traversal. Tương tự, module cloud có thể phải kiểm tra giới hạn quota, module port phải kiểm tra số nguyên nằm trong khoảng cho phép, và module API phải kiểm tra tài khoản có quyền tới resource.

**Không xây shell command bằng phép nối chuỗi từ input** chỉ vì `argument_spec` đã xác nhận đó là `str`. Khi thật sự phải gọi công cụ bên ngoài, dùng `module.run_command()` với danh sách argument và xử lý `rc`/stdout/stderr an toàn, tránh `shell=True` không cần thiết. Đừng in token/password trong lệnh hoặc trả chúng qua result.

### 7.3. Đọc trạng thái trước khi quyết định thay đổi

Trong module lab:

```python
current, current_mode = read_marker(module, path)
desired = (value + '\n').encode('utf-8')
changed = current != desired or current_mode != 0o600
```

`current` có thể là `None` khi file không tồn tại. Nếu nội dung giống `desired` và quyền đúng `0600`, không có lý do ghi file mới; `changed=False`. Nếu nội dung khác hoặc quyền sai, `changed=True`. Khi `state=absent`, chỉ xóa nếu file thực sự tồn tại. Đây là **idempotency**: hai lần chạy với cùng yêu cầu và trạng thái không bị can thiệp sẽ dẫn đến trạng thái cuối giống nhau; từ lần thứ hai không nên tạo thay đổi vô ích.

Không dùng cách đơn giản `changed=True` mỗi khi gọi module, và cũng không dùng `changed=False` để che một thao tác ghi thật. Hai trường hợp đều làm kết quả CI/Controller và handlers thiếu tin cậy.

### 7.4. Check mode phải được xử lý bằng logic, không chỉ khai báo

```python
if changed and not module.check_mode:
    # Thuc hien ghi/xoa theo desired state.
    ...

module.exit_json(changed=changed, check_mode=module.check_mode)
```

Khi chạy `ansible-playbook --check`, `module.check_mode=True` nếu module tuyên bố hỗ trợ. Trong đoạn code hoàn chỉnh, module vẫn **đọc** trạng thái và tính `changed`, nhưng không gọi `os.mkdir`, `os.replace`, `os.chmod` hay `os.unlink` khi check mode. Vì vậy `changed=True` trong check mode có nghĩa **dự kiến sẽ thay đổi**, không phải đã ghi thật.

Nếu không khai báo `supports_check_mode=True`, AnsibleModule mặc định không hỗ trợ check mode và có thể trả kết quả `skipped`. **Khai báo hỗ trợ không tự động ngăn các tác dụng phụ**: người viết module phải kiểm soát mọi nhánh có thể thay đổi file, database, network, cloud hoặc hệ thống bên ngoài.

### 7.5. Trả kết quả chuẩn với `exit_json` và `fail_json`

```python
module.exit_json(
    changed=changed,
    path=path,
    state=state,
    check_mode=module.check_mode,
)
```

`exit_json` kết thúc thành công và trả dữ liệu cấu trúc để task sau có thể `register`. `fail_json(msg='...')` kết thúc bằng lỗi có cấu trúc, giúp Ansible đánh dấu host/task thất bại. Hai hàm quản lý việc trả JSON và kết thúc tiến trình; không tiếp tục thực thi code sau lời gọi này.

Đối với exception có thể dự đoán, bắt lỗi cụ thể như `OSError` rồi gọi `fail_json` với thông điệp có ích; không nuốt tất cả lỗi và trả `changed=False` như thể thành công. Ngược lại, đừng đưa stack trace hoặc message chứa token vào output chưa được làm sạch. Tạo thêm các trường kết quả ổn định giúp role/CI dễ kiểm tra, nhưng tránh trả nội dung file secret hoặc credential.

## 8. Sử dụng module trong một playbook

Sau khi đặt file vào `library/lab_marker.py`, tạo `demo.yml` ở thư mục gốc dự án:

```yaml
# demo.yml
---
- name: Exercise the lab_marker custom module
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Ensure the marker is absent before the test
      lab_marker:
        name: api_ready
        state: absent

    - name: Create marker with the desired value
      lab_marker:
        name: api_ready
        state: present
        value: ready
      register: initial_create

    - name: First creation must report a change
      ansible.builtin.assert:
        that:
          - initial_create.changed

    - name: Apply the same desired state again
      lab_marker:
        name: api_ready
        state: present
        value: ready
      register: repeated_apply

    - name: Repeated call must be idempotent
      ansible.builtin.assert:
        that:
          - not repeated_apply.changed

    - name: Predict removal without actually deleting the file
      lab_marker:
        name: api_ready
        state: absent
      check_mode: true
      register: removal_preview

    - name: Verify check mode predicts a change
      ansible.builtin.assert:
        that:
          - removal_preview.changed
          - removal_preview.check_mode

    - name: Verify the marker still exists after check mode
      ansible.builtin.stat:
        path: /tmp/ansible-extension-markers/api_ready.txt
      register: marker_stat

    - name: Preview must not remove the marker
      ansible.builtin.assert:
        that:
          - marker_stat.stat.exists

    - name: Remove the marker for cleanup
      lab_marker:
        name: api_ready
        state: absent
      register: final_removal

    - name: Actual removal must report a change
      ansible.builtin.assert:
        that:
          - final_removal.changed
```

Chạy từ thư mục dự án có Python environment và `ansible-core`:

```bash
# Kiểm tra cú pháp playbook.
ansible-playbook -i inventory.yml demo.yml --syntax-check

# Chạy lab. Ansible nạp library/ bên cạnh playbook.
ansible-playbook -i inventory.yml demo.yml
```

Playbook này được thiết kế để chạy **thật** trên localhost và dọn marker cuối bài. Task preview chỉ định `check_mode: true` tại mức task, giúp kiểm tra check mode trong một lượt chạy thông thường. **Không chạy toàn bộ playbook test này với `--check` rồi mong các assertion đầu/cuối vẫn đúng**: khi toàn bộ task đều ở check mode, bước create thật không tạo file, nên các assertion phụ thuộc trạng thái thực sẽ khác. Muốn kiểm tra behavior với `--check`, viết một scenario riêng chỉ đọc trạng thái và đánh giá kết quả dự báo.

### 8.1. Chạy trực tiếp với ad-hoc command

```bash
# Khi library/ không nằm ở vị trí Ansible tự nhận, khai báo rõ đường tìm kiếm.
ANSIBLE_LIBRARY=./library ansible \
  -i 'localhost,' localhost \
  -c local \
  -m lab_marker \
  -a '{"name":"api_ready","state":"present","value":"ready"}'
```

Trong câu lệnh Bash này, input JSON được truyền như chuỗi và cần quoting đúng. Không dùng kiểu ad-hoc để gửi password rõ vì command line có thể xuất hiện trong shell history/process list. Nếu module chạy trên managed node thật, chỉ rõ host và kết nối theo inventory đã được cấp quyền.

### 8.2. Phân tích dữ liệu trả về bằng `register`

```yaml
- name: Ensure a marker has its desired value
  lab_marker:
    name: api_ready
    state: present
    value: ready
  register: marker_result

- name: Confirm the path is the one expected
  ansible.builtin.assert:
    that:
      - marker_result.path == '/tmp/ansible-extension-markers/api_ready.txt'
      - marker_result.state == 'present'
```

Đây là đoạn task có thể đặt trong một play POSIX hợp lệ. `marker_result.changed` được Ansible sử dụng cho handlers hoặc điều kiện tiếp theo, còn `path`/`state` là những trường do module tự trả. Một API module có thể bổ sung `resource_id`, `previous_state` hoặc `current_state` nếu hợp đồng cần, nhưng phải bảo đảm không đưa secret vào response.

## 9. Sai tham số phải tạo lỗi sớm và rõ

Một phần quan trọng của module tốt là **thất bại có kiểm soát** khi input sai, trước khi sửa trạng thái. Thử trong lab:

```yaml
# Đoạn task minh họa một tên không hợp lệ.
- name: Reject a path-like marker name
  lab_marker:
    name: '../outside'
    state: present
    value: ready
```

Vì `name` có dấu chấm và dấu gạch chéo, validation `NAME_RE.fullmatch` phải gọi `fail_json`. Cũng nên kiểm tra các trường hợp:

| Input | Điều mong đợi | Cơ chế từ chối |
|---|---|---|
| Thiếu `name` | Task lỗi trước khi sửa file | `required=True` |
| `state=paused` | Task lỗi | `choices=['present','absent']` |
| `state=present` nhưng thiếu `value` | Task lỗi | `required_if` |
| `name=../outside` | Task lỗi | Regex validation nghiệp vụ |
| `value` chứa xuống dòng | Task lỗi | Kiểm tra single-line |
| `value` dài hơn 128 ký tự | Task lỗi | Giới hạn kích thước |
| Marker path là symlink | Task lỗi, không theo symlink để đọc/ghi | `os.lstat` và kiểm tra loại file |
| File marker lớn bất thường | Task lỗi, không tải dữ liệu tùy ý vào RAM | Giới hạn kích thước 4 KiB |
| Thư mục lab không thuộc user hiện tại hoặc có quyền quá rộng | Task lỗi | Kiểm tra owner/mode thư mục |

Không “sửa” test bằng `ignore_errors: true` cho mọi trường hợp; một negative test có thể đặt `ignore_errors: true` riêng **để xác nhận chính xác lỗi đó**, nhưng phải có assertion về `failed`, `msg` và không có tác dụng phụ. Trong CI, module trả lỗi thật phải khiến test bảo vệ thất bại nếu đầu vào sai mà module lại chấp nhận.

## 10. Tài liệu module: `DOCUMENTATION`, `EXAMPLES` và `RETURN`

Ba chuỗi tài liệu ở đầu file `lab_marker.py` là một phần **giao diện dành cho người sử dụng module**, không phải bình luận tùy ý:

| Khối | Nội dung | Cần thống nhất với |
|---|---|---|
| `DOCUMENTATION` | Tên module, mô tả, options, kiểu, choices, yêu cầu, tác giả, lưu ý | `argument_spec` thực tế |
| `EXAMPLES` | Playbook/task mẫu đúng cú pháp | Module name/FQCN, những tham số bắt buộc |
| `RETURN` | Các trường trả về, kiểu, điều kiện xuất hiện, ví dụ giá trị | `exit_json`/`fail_json` |

Ví dụ truy vấn tài liệu custom module ở thư mục project:

```bash
# -M chi duong dan local modules cho ansible-doc.
ansible-doc -t module -M ./library lab_marker

# In mot phan tai lieu va options ra terminal.
ansible-doc -s -t module -M ./library lab_marker
```

Nếu Ansible không tìm được module, kiểm tra path, filename, quyền đọc và biến `ANSIBLE_LIBRARY`. Với module trong collection, dùng FQCN:

```bash
# Chi dung sau khi collection demo.platform da duoc cai/tim thay.
ansible-doc -t module demo.platform.lab_marker
```

**Quan trọng:** `DOCUMENTATION` nói `value` “required when present”, nhưng ở `argument_spec` thì `value` vẫn khai báo `required=False`; quy tắc có điều kiện được khai báo ở `required_if`. Nếu sửa logic mà không sửa tài liệu, người học và hệ thống tự động đọc tài liệu sẽ nhận một hợp đồng sai lệch.

Trong collection, nên thêm `version_added` đúng version phát hành (định dạng theo versioning của collection) và metadata tài liệu phù hợp. Khi đổi hoặc loại bỏ một tham số đã công bố, cân nhắc cách đánh dấu deprecated, migration guide và tương thích ngược; không âm thầm thay `state` hoặc `choices` khiến playbook cũ lỗi khó hiểu.

### 10.1. Không nhầm `RETURN` với toàn bộ kết quả Ansible

Các trường chuẩn như `changed`, `failed`, `msg` có semantics chung. `RETURN` chủ yếu mô tả trường **riêng của module** như `path`, `state`, `resource_id` hoặc `current_state`. Thông điệp lỗi phải giải thích nguyên nhân và hành động kiểm tra thích hợp, nhưng không lộ token, mật khẩu hoặc dữ liệu API nhạy cảm.

Với module truy vấn read-only (ví dụ `demo_service_info`), thường trả `changed=False`, hỗ trợ check mode và trả trường có cấu trúc để task sau dùng. Không gọi nó là `_facts` nếu dữ liệu trả về không thực sự là host facts; dữ liệu dịch vụ/API chung thường thuộc module `_info` thay vì đưa tùy ý vào `ansible_facts`.

## 11. Kiểm thử module: từ giao diện đến hành vi

Một module có thể hợp lệ về cú pháp Python nhưng vẫn nhận input sai, lộ secret, thay đổi file trong check mode hoặc báo sai `changed`. Do đó cần nhiều lớp test.

### 11.1. Ma trận hành vi tối thiểu cho lab

| Tình huống | Trạng thái ban đầu | Đầu vào | Kỳ vọng |
|---|---|---|---|
| Tạo mới | Không có marker | `state=present, value=ready` | `changed=True`, tạo file `0600` |
| Gọi lặp lại | Marker đúng nội dung/mode | `state=present, value=ready` | `changed=False` |
| Cập nhật nội dung | Marker có giá trị `old` | `state=present, value=new` | `changed=True`, nội dung mới |
| Sửa quyền | Marker đúng nội dung, mode quá rộng | `state=present` với value đúng | `changed=True`, mode `0600` |
| Xóa marker | Marker tồn tại | `state=absent` | `changed=True`, file biến mất |
| Xóa lại | Không có marker | `state=absent` | `changed=False` |
| Check mode tạo/xóa | Trạng thái khác desired | `--check` hoặc task `check_mode: true` | `changed=True` dự kiến, **không sửa filesystem** |
| Input sai | Bất kỳ | Thiếu `name`, state sai, value nhiều dòng | Task `failed`, không thay đổi trạng thái |
| Symlink hoặc path không an toàn | Marker không phải regular file | Bất kỳ | `fail_json` trước khi đọc/ghi |

Hãy thử **cả lần đầu và lần hai**. Module chỉ báo `changed=False` trong check mode nhưng thực tế ghi file khi chạy thật là chưa đạt yêu cầu; ngược lại, module luôn báo `changed=True` dù trạng thái không đổi cũng chưa idempotent.

### 11.2. Thử `argument_spec` với ad-hoc input không hợp lệ

Một cách kiểm tra nhanh kiểu/ràng buộc là gọi module trên localhost với các tham số không hợp lệ, ví dụ:

```bash
# Du kien FAIL: state nam ngoai choices.
ANSIBLE_LIBRARY=./library ansible -i 'localhost,' localhost \
  -c local -m lab_marker \
  -a '{"name":"api_ready","state":"paused","value":"ready"}'

# Du kien FAIL: value bat buoc khi state=present.
ANSIBLE_LIBRARY=./library ansible -i 'localhost,' localhost \
  -c local -m lab_marker \
  -a '{"name":"api_ready","state":"present"}'
```

Đây là **negative tests**: exit code khác 0 là kết quả kỳ vọng, không phải lỗi cần “sửa” bằng cách tăng quyền. Một test tự động cần xác nhận đúng loại lỗi và không có side effect; chạy bằng user lab đã được cấp phép, không dùng một host production để thử tham số nguy hiểm.

### 11.3. Kiểm thử từ Python với payload JSON

Theo hướng dẫn phát triển module Ansible, có thể tạo tệp arguments test theo cấu trúc:

```json
{
  "ANSIBLE_MODULE_ARGS": {
    "name": "api_ready",
    "state": "present",
    "value": "ready"
  }
}
```

Lưu file JSON ở **vị trí tạm được cấp phép** bên ngoài source project, ví dụ `/tmp/lab-marker-args.json`, rồi chạy trong môi trường đã cài `ansible-core`:

```bash
python3 library/lab_marker.py /tmp/lab-marker-args.json
```

Lệnh này hữu ích để debug đường nhập/xuất của module và kiểm tra JSON result. Tuy nhiên, nó bỏ qua một số bước đóng gói/chuyển module và connection plugin mà `ansible-playbook` thường thực hiện. Không coi kết quả chạy Python trực tiếp là bằng chứng module hoạt động trên mọi managed host, và **không đưa secrets thật vào arguments file**.

### 11.4. Unit tests cho các hàm thuần và ranh giới filesystem

Không cần mock toàn bộ Ansible để kiểm tra logic thuần. Ví dụ kiểm tra regex tên ở một file Python test khi đã tổ chức module thành importable component:

```python
# Doan pytest minh hoa; can dat import path dung collection/project.
from ansible_collections.demo.platform.plugins.modules.lab_marker import NAME_RE


def test_safe_marker_names():
    assert NAME_RE.fullmatch('api_ready') is not None
    assert NAME_RE.fullmatch('Deploy-1') is not None
    assert NAME_RE.fullmatch('../secret') is None
    assert NAME_RE.fullmatch('') is None
```

Đoạn trên giả định module đã chuyển vào collection `demo.platform` và Python có thể import namespace đó. Với unit test của `main()`, cần mô phỏng input `AnsibleModule` và việc `exit_json`/`fail_json` kết thúc bằng exception; tham khảo helper test chính thức thay vì gọi `main()` rồi mong nó return như hàm thông thường.

### 11.5. Sanity, lint và integration trong collection

Sau khi module được đóng gói vào collection, nên kiểm tra:

```bash
# Chay tai thu muc collection dung convention ansible-test.
ansible-test sanity --test validate-modules

# Chi dung --docker neu runner co runtime container duoc cap quyen.
ansible-test sanity --docker --test validate-modules
```

`validate-modules` kiểm tra nhiều quy tắc metadata/tài liệu và tính hợp lệ của module theo công cụ Ansible; **không thay thế integration test**. Một module có thể có `DOCUMENTATION` hợp lệ nhưng logic xóa tệp sai trong check mode. Với collection lớn, bổ sung `ansible-test units`, `ansible-test integration` hoặc CI tương đương có fixture và điều kiện máy đích an toàn.

Đặt các thử nghiệm có tác động thật lên file, dịch vụ hoặc API trong **lab/ephemeral environment**; kiểm tra cleanup và không dùng credential production. Nếu module chỉ tương tác Windows, cloud hoặc thiết bị mạng, chọn test environment/driver đại diện thay vì mặc định một container Linux chứng minh tất cả.

## 12. Mở rộng argument_spec an toàn cho API module

Một module API nội bộ thường có nhiều loại tham số hơn marker lab. Dưới đây là **mẫu spec minh họa**, chưa bao gồm logic HTTP:

```python
from ansible.module_utils.basic import AnsibleModule, env_fallback


argument_spec = dict(
    endpoint=dict(type='str', required=True, aliases=['api_url']),
    api_token=dict(
        type='str',
        no_log=True,
        fallback=(env_fallback, ['DEMO_PLATFORM_API_TOKEN']),
    ),
    state=dict(type='str', choices=['present', 'absent'], default='present'),
    name=dict(type='str', required=True),
    timeout=dict(type='int', default=30),
    tags=dict(type='list', elements='str', default=[]),
    settings=dict(
        type='dict',
        options=dict(
            enabled=dict(type='bool', default=True),
            replicas=dict(type='int', default=1),
        ),
    ),
)

module = AnsibleModule(
    argument_spec=argument_spec,
    supports_check_mode=True,
)
```

Trong mẫu trên, `env_fallback` thử đọc biến môi trường ở **nơi module thực thi**, không mặc nhiên là biến môi trường của laptop người dùng. Khi module chạy ở managed host, việc cấp token qua fallback có thể yêu cầu chuyển secret tới host đó; khi module `delegate_to: localhost`, runtime là control node/EE. Hãy xác định ranh giới tin cậy trước khi chọn fallback.

Sau khi Ansible xử lý kiểu, module vẫn cần kiểm tra:

- `endpoint` là HTTPS URL thuộc domain được phép; kiểm tra certificate và redirect.
- `timeout` nằm trong giới hạn hợp lý, không âm hoặc quá lớn.
- `replicas` nằm trong quota cho phép; `tags` không chứa giá trị trái policy.
- `api_token` tồn tại nếu yêu cầu xác thực, nhưng **không bao giờ** xuất hiện trong `exit_json`, `fail_json`, debug hay URL query.
- Với `state=present`, dữ liệu gửi qua API có idempotency/unique resource ID để retry an toàn.

Chỉ sử dụng `no_log=True` ở argument spec không bảo đảm mọi dữ liệu nhạy cảm ở response hoặc exception đều bị che. Task dùng module cũng có thể đặt `no_log: true` khi toàn bộ request/response có khả năng chứa bí mật, và nên tránh `debug` raw result.

### 12.1. Khi nào nên dùng `add_file_common_args`?

Nếu module cần hỗ trợ cùng các tùy chọn file như `owner`, `group`, `mode` và SELinux, Ansible có helper:

```python
module = AnsibleModule(
    argument_spec=dict(path=dict(type='path', required=True)),
    add_file_common_args=True,
    supports_check_mode=True,
)

# Chi minh hoa API helper, can co logic tao/quan ly file thuc te.
file_args = module.load_file_common_arguments(module.params)
changed = False  # Gia su noi dung file chua can thay doi.
changed = module.set_fs_attributes_if_different(file_args, changed)
```

Trong snippet này, `changed=False` chỉ là **giá trị khởi tạo minh họa**; với module thật, lấy giá trị ban đầu từ việc so sánh nội dung trước khi gọi helper. Helper không tự tạo file cho bạn. Khi triển khai thật, đọc tài liệu về việc kết hợp file common args, atomic writes và `DOCUMENTATION` fragments, đồng thời kiểm tra hành vi helper trong `module.check_mode` của phiên bản Ansible đang sử dụng. Đừng tự khai báo các option file rồi gán mode bằng string vào `os.chmod` mà chưa hiểu quy tắc octal và permission.

## 13. Đóng gói module thành collection

Khi module đã được nhiều roles hoặc nhóm sử dụng, chuyển từ `library/` cục bộ sang collection giúp quản lý version, tài liệu, dependencies và FQCN. Ví dụ namespace `demo`, collection `platform`:

```text
ansible_collections/
└── demo/
    └── platform/
        ├── galaxy.yml
        ├── plugins/
        │   ├── modules/
        │   │   └── lab_marker.py
        │   └── module_utils/
        ├── tests/
        │   ├── unit/
        │   └── integration/
        └── README.md
```

Đây là **cấu trúc tham khảo** cho dự án có collection: trong collection thực tế, các thư mục kiểm thử và metadata có thể được tổ chức theo convention của phiên bản `ansible-test`. Không tự suy luận thư mục `tests/unit` là được CLI nhận với mọi cấu hình mà chưa kiểm tra hướng dẫn kiểm thử collection.

### 13.1. Tạo khung collection và đưa module vào

Trong môi trường lab có `ansible-core`:

```bash
# Tao bo khung collection tai thu muc duoc phep.
ansible-galaxy collection init demo.platform

# Sau khi tao, chuyen noi dung lab_marker.py vao:
# demo/platform/plugins/modules/lab_marker.py
```

Nếu muốn Ansible phát hiện collection ở workspace thay vì cài vào thư mục mặc định, tổ chức đường dẫn `ansible_collections/demo/platform` dưới một **collections search path** phù hợp. Không sửa tùy tiện thư mục cài đặt collection global khi đang học; dùng virtualenv, workspace hoặc execution environment có quyền ghi riêng.

File `galaxy.yml` có các trường metadata cần thiết theo schema Ansible Galaxy như `namespace`, `name`, `version`, thông tin người tạo, mô tả và license. Tên module FQCN là:

```yaml
- name: Ensure marker exists using a collection module
  demo.platform.lab_marker:
    name: api_ready
    state: present
    value: ready
```

Tham số và behavior của module không thay đổi chỉ vì được chuyển sang collection. Tuy nhiên, **đường dẫn import module_utils**, tài liệu FQCN, collection version và dependencies cần được rà soát. Tránh đặt module có cùng tên ở nhiều nguồn rồi gọi bằng tên ngắn, vì resolver có thể lấy bản khác với mong đợi.

### 13.2. Build, cài và kiểm chứng

```bash
# Chay trong thu muc goc collection demo/platform.
ansible-galaxy collection build

# Vi du install dung tarball vua build, thay bang ten artifact thuc te.
ansible-galaxy collection install ./demo-platform-1.0.0.tar.gz

# Xac nhan collection da cai va module co tai lieu.
ansible-galaxy collection list
ansible-doc -t module demo.platform.lab_marker
```

Tên `demo-platform-1.0.0.tar.gz` chỉ là ví dụ giả định `galaxy.yml` đang đặt `version: 1.0.0`. Không giả định artifact này tự có khi người học chưa build. Trong CI, dùng collection `requirements.yml` đã khóa version hoặc nguồn đã phê duyệt, kiểm tra nội dung artifact và cài trong đúng Execution Environment mà job thực thi.

### 13.3. Tách hàm dùng chung vào `module_utils`

Khi nhiều module cùng xử lý xác thực API, phân tích response hoặc logic validation, có thể đưa phần chung vào `plugins/module_utils/` của collection. Modules trong cùng collection có thể import utility theo namespace của collection:

```python
# Vi du khi file plugins/module_utils/validation.py da ton tai:
from ansible_collections.demo.platform.plugins.module_utils.validation import (
    validate_resource_name,
)
```

Đừng chuyển mọi dòng code thành utility chỉ để tái sử dụng hình thức. `module_utils` nên chứa những hàm thực sự độc lập và có unit tests; những hàm tạo side effect phải được kiểm tra cả khi module chạy remote. Với module dùng SDK cloud, xác nhận dependency Python xuất hiện tại **nơi module được thực thi**, không chỉ trên máy đóng gói collection.

## 14. Bảo mật khi tự mở rộng Ansible

Custom module chạy mã Python trong một ngữ cảnh có thể rất mạnh: user SSH, root sau `become`, hoặc identity có quyền cloud API. Vì vậy, module tùy biến phải được xem như **mã thực thi đáng tin cậy cần review**, không phải chỉ một file YAML.

### 14.1. Xử lý dữ liệu đầu vào không đáng tin cậy

- Kiểm tra giá trị bằng `argument_spec` **và** validation nghiệp vụ.
- Không ghép input trực tiếp vào shell command, file path hoặc SQL/API query mà chưa kiểm tra.
- Giới hạn độ dài payload, nesting hoặc số item để tránh xử lý dữ liệu khổng lồ không cần thiết.
- Với file path, xử lý symlink, quyền thư mục, traversal, mode và atomic write theo threat model.
- Không tự coi type conversion `int`, `bool` hoặc `path` là đủ để xác nhận quyền thực hiện thao tác.

Ví dụ khi gọi chương trình hệ thống, ưu tiên danh sách argument:

```python
# Snippet minh hoa trong mot module co doi tuong 'module'.
rc, out, err = module.run_command(
    ['/usr/bin/my-safe-tool', '--name', module.params['name']],
    check_rc=False,
)
if rc != 0:
    module.fail_json(msg='External tool returned a non-zero exit code', rc=rc)
```

Đoạn trên **giả định tool tồn tại** và quyền chạy được cấp. Không in `err` mặc định nếu nó có thể chứa token hoặc dữ liệu bí mật; lọc thông tin trước khi trả về. Đừng dùng `shell=True` khi chỉ cần truyền arguments cho một chương trình đã biết.

### 14.2. Giá trị nhạy cảm và `no_log`

`no_log=True` ở `argument_spec` đánh dấu một tham số nhạy cảm để Ansible hạn chế hiển thị giá trị của nó. `no_log: true` ở **task** hạn chế in chi tiết toàn task. Hai cấp độ này bổ sung cho nhau nhưng không ngăn một module tự ghi secret ra file, log của API gateway hoặc chuỗi ngoại lệ không được làm sạch.

Nguyên tắc:

1. Không trả `api_token`, `password` hoặc raw Authorization header qua `exit_json`.
2. Không viết secret bằng `print()`, `module.log()` hoặc debug không được kiểm soát.
3. Không đưa secret vào URL query, command-line arguments hay exception message có thể lộ.
4. Tránh `diff` chứa plaintext khi file/resource cần thay đổi nhạy cảm.
5. Tách Vault password, SSH/WinRM credential và API token; mỗi loại có phạm vi riêng.
6. Chỉ cấp secret cho job và runtime được phê duyệt; mã chạy từ pull request không đáng tin cậy không nên nhận credential production.

Nếu module thực thi trên managed node, các parameters cần được truyền tới node đó theo cơ chế Ansible. Việc chỉ mã hóa tệp biến bằng Ansible Vault **không bảo đảm secret không tồn tại dạng rõ trong bộ nhớ tiến trình hoặc API request tại lúc thực thi**. Với API bên ngoài, khi phù hợp có thể thực thi module tại control node/EE bằng `delegate_to: localhost` và cấp credential chỉ cho môi trường đó.

### 14.3. Quyền và ranh giới thực thi

Với lab marker, thao tác trong `/tmp` dùng user thông thường; **không cần `become`**. Nếu một custom module quản lý system service, ACL hoặc package, có thể cần quyền cao nhưng phải giới hạn task, host và credential theo chính sách. `become: true` có thể cấp root cho toàn mã Python của module; đừng bật để giải quyết mọi lỗi import hay network.

Nếu module chạy trong Automation Controller/AWX, phân biệt collection/module code chạy trong EE hay ở managed host. EE chứa `ansible-core` và các SDK dành cho tasks local/delegated; module remote vẫn có thể cần Python interpreter hoặc dependency bổ sung tại máy đích. Kiểm tra ranh giới này trước khi sửa lỗi bằng cách cài mọi package lên tất cả host.

## 15. Chất lượng module: idempotency, check mode và diff

Ba hành vi này liên quan nhưng **không đồng nghĩa**:

| Khả năng | Câu hỏi | Tiêu chí |
|---|---|---|
| **Idempotency** | Gọi lại với cùng desired state có sửa hệ thống lần nữa không? | Lượt lặp lại `changed=False` khi trạng thái đã đúng |
| **Check mode** | Có thể dự báo thay đổi mà không ghi không? | `changed` phản ánh dự kiến, không có side effect |
| **Diff mode** | Có thể giải thích trạng thái trước/sau không? | Khi được hỗ trợ, trả diff có kiểm soát và không lộ secret |

Module lab hỗ trợ hai mục đầu; nó **chưa triển khai diff output**. Tuyên bố `supports_check_mode=True` không tự bật diff. Với module quản lý file không nhạy cảm, có thể nghiên cứu cách trả cấu trúc `diff: {'before': ..., 'after': ...}` khi Ansible yêu cầu `--diff`, nhưng phải bảo đảm nội dung phù hợp, không in token và phản ánh đúng thay đổi. Không dùng `diff` để gửi cả response cloud chứa credential chỉ nhằm làm job trông dễ quan sát hơn.

Một số loại tài nguyên khó có trạng thái kiểm chứng ngay (API eventual consistency, lệnh restart, tác vụ không thể hoàn tác). Trong trường hợp đó, cần thiết kế `changed` dựa trên trạng thái quan sát được và mô tả giới hạn; không đánh dấu thành công trước khi đã có dữ liệu đủ tin cậy. Với API ghi, phân biệt lỗi timeout sau khi server đã chấp nhận request và lỗi trước khi request tới server để tránh retry tạo trùng tài nguyên.

## 16. Khắc phục lỗi thường gặp khi viết custom module

| Lỗi / biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `couldn't resolve module/action 'lab_marker'` | Ansible không tìm thấy `library/` hoặc collection chưa cài | Kiểm tra vị trí playbook, `ANSIBLE_LIBRARY`, `ansible-doc -M` và FQCN |
| `Unsupported parameters` | Task truyền option không tồn tại trong `argument_spec` | So sánh tên option trong task và khai báo module |
| `missing required arguments` | Thiếu `required=True` hoặc vi phạm `required_if` | Kiểm tra state, options và input conditional |
| `value of state must be one of ...` | Input ngoài tập `choices` | Dùng đúng `present`/`absent`; không nới choices tùy tiện |
| Python `SyntaxError` / `IndentationError` | Code Python lỗi hoặc phiên bản Python không tương thích | Kiểm tra `python3 -m py_compile` và interpreter nơi module thực thi |
| `No module named ansible` khi chạy Python trực tiếp | Đang dùng interpreter không có `ansible-core` | Dùng virtualenv chứa Ansible hoặc thử qua `ansible-playbook` |
| Module chạy qua Ansible lỗi JSON output | Có `print()` ra stdout, exception không xử lý hoặc output không hợp lệ | Dùng `exit_json`/`fail_json` và xem stdout/stderr đã được làm sạch |
| Module lỗi `Permission denied` | Chạy dưới user không có quyền vào thư mục/file | Kiểm tra identity, owner/mode và `become` theo chính sách |
| Module bỏ qua trong `--check` | Không khai báo `supports_check_mode=True` | Thêm hỗ trợ đúng cách hoặc ghi rõ module không hỗ trợ |
| Module **vẫn ghi file** trong check mode | Code không guard mọi thao tác thay đổi | Đánh giá mọi nhánh mkdir/write/chmod/remove và test trạng thái trước–sau |
| Lượt chạy thứ hai vẫn `changed=True` | Không đọc current state hoặc so sánh sai, file mode drift | Thêm test idempotency, chuẩn hóa nội dung và permission |
| `changed=False` dù file vừa bị sửa | Code trả cứng `changed=False` hoặc bỏ qua metadata | Gắn changed với so sánh current/desired |
| Tham số nested sai kiểu nhưng không bị phát hiện | `type='dict'` không có `options` hoặc validation nghiệp vụ | Khai báo `options`, `elements`, range check |
| `ansible-doc` không hiện options đúng | `DOCUMENTATION` thiếu/sai hoặc không khớp `argument_spec` | Chạy `ansible-doc`, `ansible-test sanity --test validate-modules` |
| Module local chạy nhưng remote lỗi import | SDK chỉ có trong control node, remote thiếu thư viện | Kiểm tra nơi module chạy và Python interpreter tại host đó |
| Task Windows không thực thi được Python module lab | Module viết cho POSIX/Python, Windows dùng runtime khác | Dùng module Windows/PowerShell thích hợp; không ép dùng module lab |
| API token xuất hiện trong log | Không đánh dấu `no_log`, log exception/header hoặc `debug` result | Rà soát đường xử lý secret, thay token đã lộ và điều chỉnh output |

### 16.1. Phân loại lỗi đúng tầng

Khi một task custom module thất bại, phân tích theo thứ tự:

1. **Discovery:** Ansible có tìm được module ở library/collection không?
2. **Parsing:** Python có chạy được và `DOCUMENTATION`/spec có hợp lệ không?
3. **Input:** Tham số đã qua `required`, `choices`, conditional và validation nghiệp vụ chưa?
4. **Execution:** Module thực sự chạy trên control, delegated hay managed host? Có đúng interpreter, SDK và quyền không?
5. **State:** Module có đọc được trạng thái hiện tại, tính `changed` và áp dụng thay đổi đúng không?
6. **Reporting:** Có trả JSON chuẩn, không làm lộ secret, và test đã xác nhận trạng thái cuối chưa?

Không sửa lỗi import trên managed host bằng cách cài SDK vào laptop một cách ngẫu nhiên. Tương tự, lỗi `required_if` không liên quan quyền root: cần sửa task input hoặc hợp đồng module.

## 17. Bài tập thực hành có gợi ý

### Bài tập A — Phân biệt required và default

**Đề:** Một module có `name=dict(type='str', required=True)` và `state=dict(type='str', default='present')`. Task chỉ khai báo `name`. `module.params` chứa gì, và tham số nào không nên vừa `required=True` vừa có default?

**Gợi ý:** `name` lấy từ task, `state` mặc định `present`. Không khai báo required và default cùng cho một option; nếu `value` chỉ bắt buộc khi tạo resource thì dùng `required_if`.

### Bài tập B — Kiểm tra list of dict

**Đề:** API module cần `rules` là danh sách đối tượng, mỗi đối tượng có `name` bắt buộc và `enabled` mặc định `true`. Nên dùng `argument_spec` thế nào?

**Gợi ý:** Dùng `type='list'`, `elements='dict'`, `options=dict(name=dict(type='str', required=True), enabled=dict(type='bool', default=True))`. Nếu tên cần định dạng riêng, kiểm tra tiếp trong code.

### Bài tập C — Sai mode trong check mode

**Đề:** Module đã khai báo `supports_check_mode=True`, nhưng task `--check` vẫn gọi `os.chmod`. Lỗi thiết kế nằm ở đâu?

**Gợi ý:** Khai báo chỉ báo Ansible cho phép module chạy trong check mode. Người viết phải kiểm tra `module.check_mode` trước **mọi thao tác ghi**, kể cả `chmod`, tạo thư mục và gửi API thay đổi trạng thái.

### Bài tập D — Idempotency trong module API

**Đề:** Module tạo một policy cloud bằng `POST` mỗi lần được gọi. Hai lượt playbook liên tiếp đều tạo policy mới và trả `changed=True`. Làm sao thiết kế lại?

**Gợi ý:** Dùng một resource ID ổn định, đọc current state, so sánh desired state và chỉ gửi yêu cầu khi có khác biệt. Khi API hỗ trợ, dùng idempotency key hoặc semantics `PUT` phù hợp; thử cả timeout/retry để tránh tạo trùng.

### Bài tập E — Lỗi do thông tin nhạy cảm trong result

**Đề:** Một tham số `api_token` đã đặt `no_log=True`, nhưng module trả `module.exit_json(changed=False, request_headers={'Authorization': token})`. Có an toàn không?

**Gợi ý:** Không. Không đưa token vào result. Cần bảo vệ raw request/response, exception, callback logs và output; nếu token lộ phải thu hồi/luân chuyển theo quy trình.

### Bài tập F — Chuyển từ library sang collection

**Đề:** Module `lab_marker` chạy khi nằm trong `library/`, nhưng sau khi đặt vào `plugins/modules/` của collection thì task `lab_marker` không tìm thấy. Cần làm gì?

**Gợi ý:** Bảo đảm cấu trúc `ansible_collections/demo/platform`, metadata và collections path; cài/build collection nếu cần; gọi bằng FQCN `demo.platform.lab_marker` và kiểm tra `ansible-doc`.

### Bài tập G — Chỉ cần kiểm tra trạng thái API

**Đề:** Bạn cần module tra cứu metadata của một VM mà không thay đổi gì. Có nên đặt tên `vm_facts`, trả `ansible_facts` và `changed=True` không?

**Gợi ý:** Dữ liệu từ cloud VM thường phù hợp với module `vm_info` hơn là tự đặt host facts. Trả `changed=False`, hỗ trợ check mode và trả dữ liệu theo một result dict có schema được tài liệu hóa.

### Bài tập H — Module chạy sai nơi

**Đề:** Module Python dùng SDK cloud hoạt động khi `delegate_to: localhost`, nhưng thất bại khi xóa delegation để chạy trên 40 managed hosts. Vì sao?

**Gợi ý:** Khi chạy remote, SDK phải có trên từng managed node, cùng network, CA và credential phù hợp. Nếu API cloud là thao tác toàn cục, nên dùng một play `hosts: localhost` riêng, thay vì cho 40 host chạy module/API không cần thiết.

### Bài tập I — Marker có symlink

**Đề:** Một file tại đường dẫn marker được thay bằng symlink trỏ tới file hệ thống. Module lab cần làm gì thay vì ghi theo symlink?

**Gợi ý:** Sử dụng `os.lstat` và chỉ chấp nhận regular file tại đường dẫn được phép; từ chối symlink. Với production phải đánh giá thêm directory ownership, file descriptor, race conditions và atomic file APIs.

### Bài tập J — Sanity test đạt nhưng hành vi sai

**Đề:** `ansible-test sanity --test validate-modules` đã đạt, nhưng `molecule test` hoặc integration test phát hiện `state=absent` không xóa resource. Có nên coi module đạt vì metadata đã chuẩn?

**Gợi ý:** Không. Sanity kiểm tra nhiều quy tắc khai báo/tài liệu, không thay thế thử nghiệm trạng thái mong muốn. Cần sửa logic và bổ sung test behavior cho cả `present`, `absent`, idempotency, check mode và error paths.

## 18. Checklist trước khi đưa custom module vào dự án thật

- [ ] Đã kiểm tra Ansible core/collection hiện có và xác nhận thực sự cần module mới.
- [ ] Module có một trách nhiệm rõ, tránh trộn API, filesystem và điều phối nhiều hệ thống trong một interface.
- [ ] `argument_spec` khai báo kiểu, required/default, choices, nested options và secret masking phù hợp.
- [ ] Đã dùng `required_if`, `required_together`, `mutually_exclusive` hoặc validation nghiệp vụ cho các điều kiện liên quan.
- [ ] Input như path, name, port, URL, timeout và payload size được kiểm tra **ngoài** type conversion khi cần.
- [ ] Module đọc current state, so sánh desired state và trả `changed` chính xác.
- [ ] Check mode không gây side effect; kết quả `changed` được hiểu là dự báo khi ở `--check`.
- [ ] `exit_json`/`fail_json` trả kết quả có cấu trúc, thông điệp rõ và không in raw stdout ngoài JSON.
- [ ] Không ghi token/password trong result, log, diff, args, debug hoặc thư mục tạm không được bảo vệ.
- [ ] Đã kiểm tra Python interpreter, module_utils, SDK và vị trí thực thi local/delegated/remote.
- [ ] Tài liệu `DOCUMENTATION`, `EXAMPLES` và `RETURN` khớp với code/argument spec.
- [ ] Đã chạy negative tests cho input sai, permission denied, network/API failure và symlink/path nếu liên quan.
- [ ] Đã kiểm tra idempotency ở lượt chạy thứ hai và thử check mode trên trạng thái có/không có resource.
- [ ] Đã xác định test environment đại diện và có integration tests cho hệ thống/API thật được phép.
- [ ] Nếu phát hành thành collection, đã dùng FQCN, version và nguồn distribution được kiểm soát.
- [ ] Có người bảo trì, quy trình review, changelog, kiểm tra CI và kế hoạch tương thích khi nâng phiên bản Ansible.

## 19. Tài liệu chính thức để tra cứu

- [Ansible — Developing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_general.html): tạo module Python, đặt trong `library/` hoặc collection và chạy thử.
- [Ansible — Ansible module architecture](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_program_flow_modules.html): `argument_spec`, `type`, `default`, `no_log`, `required_if`, `supports_check_mode`.
- [Ansible — Module utilities reference](https://docs.ansible.com/projects/ansible/latest/reference_appendices/module_utils.html): API của `AnsibleModule` và những helper thường dùng.
- [Ansible — Module best practices](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_best_practices.html): idempotency, interface, tài liệu, error reporting và những lỗi nên tránh.
- [Ansible — Unit testing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_units_modules.html): mô phỏng `AnsibleModule`, input và kết quả exit/fail trong unit test.
- [Ansible — Testing module documentation](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_documentation.html): sanity và `validate-modules` để đối chiếu documentation với argument spec.
- [Ansible — Developing collections](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections.html): cấu trúc, metadata, version và đóng gói collection.
- [Ansible — Adding modules and plugins locally](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_locally.html): cách Ansible tìm modules/plugins local.

Tài liệu của `ansible-core` và collection thay đổi theo phiên bản. Khi áp dụng trong công việc, dùng tài liệu **đúng phiên bản runtime trong Execution Environment** của dự án, kiểm chứng `ansible-doc` và chạy kiểm thử trên môi trường tương ứng.

**Kết luận:** `AnsibleModule` và `argument_spec` tạo nền tảng cho custom module rõ hợp đồng: tham số được chuẩn hóa và kiểm tra sớm, logic thực thi tập trung vào desired state, `changed` phản ánh sự thật, check mode không gây thay đổi và lỗi được trả có cấu trúc. Khi kết hợp tài liệu đầy đủ, bảo vệ secrets, kiểm thử negative/idempotent/check-mode và đóng gói bằng collection, module tự viết có thể mở rộng Ansible mà vẫn giữ mục tiêu **tự động hóa cấu hình nhiều máy nhất quán, có thể kiểm soát và bảo trì lâu dài**.
