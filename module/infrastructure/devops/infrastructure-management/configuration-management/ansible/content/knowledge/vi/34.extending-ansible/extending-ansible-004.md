# Trả kết quả bằng exit_json hoặc fail_json có cấu trúc khi mở rộng Ansible

Một module Ansible tự viết không chỉ cần **thực hiện đúng thao tác**. Nó còn phải báo cho Ansible biết thao tác ấy **thành công hay thất bại**, có thực sự **thay đổi** trạng thái không, dữ liệu nào có thể dùng trong task tiếp theo, và nếu có lỗi thì người vận hành cần kiểm tra điều gì. Nếu module chỉ `print("OK")`, trả một chuỗi tự do hoặc làm rơi traceback Python ra terminal, playbook khó kiểm soát idempotence, check mode, conditionals và CI/CD.

Trong module Python, thư viện `AnsibleModule` cung cấp hai phương thức quan trọng:

- **`module.exit_json(...)`:** kết thúc module thành công, trả về một **mapping** có thể mã hóa JSON. Nên cung cấp `changed` và các trường kết quả có tên rõ ràng.
- **`module.fail_json(msg=..., ...)`:** kết thúc module thất bại với **lỗi có cấu trúc**, thông điệp `msg` dễ xử lý và các trường ngữ cảnh an toàn. Ansible nhận biết task thất bại; không cần tự `print` hoặc `sys.exit(1)`.

Bài thuộc chương **Mở rộng Ansible** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kiến thức này liên kết inventory, kết nối, playbook, module, Jinja2, roles, collections, Vault và quy trình kiểm tra thay đổi trước khi chạy để các module tự phát triển có thể vận hành nhất quán trên nhiều máy.

> **Phạm vi:** Ví dụ là **module Python dành cho managed node có Python và filesystem POSIX**, chạy trong lab. Nó minh họa giao ước trả về `exit_json`/`fail_json`, không có ý định thay thế `ansible.builtin.copy` hay `template` trong production. Việc phát triển module Windows PowerShell, network plugins và API modules có các chi tiết runtime riêng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **giao ước đầu vào/đầu ra** giữa một Ansible module và controller.
2. Phân biệt kết quả thành công, thất bại, thay đổi, không thay đổi và **thay đổi dự kiến** trong check mode.
3. Viết module Python với `AnsibleModule(argument_spec=..., supports_check_mode=True)`.
4. Trả một dictionary JSON có các trường `changed`, `msg` và dữ liệu nghiệp vụ có cấu trúc.
5. Sử dụng `fail_json(msg=..., error_code=..., ...)` thay vì làm lộ traceback hoặc mã lỗi mơ hồ.
6. Tránh các giá trị không tuần tự hóa được như Python `set`, object tùy ý, `bytes` hoặc đối tượng `datetime` chưa chuyển đổi.
7. Dùng `register`, `assert`, `failed_when`, `changed_when`, `until` và `block/rescue` một cách phù hợp với contract module.
8. Xây dựng thông tin `DOCUMENTATION`, `EXAMPLES`, `RETURN` khớp với dữ liệu module thực tế xuất ra.
9. Kiểm thử trạng thái idempotent, check mode, lỗi I/O, đầu vào không hợp lệ và log an toàn.
10. Hiểu rủi ro của `stdout`/`stderr`, `invocation`, `diff`, `no_log` và bí mật được giải mã từ Vault.

## 2. Module giao tiếp với Ansible như thế nào?

Thông thường, Ansible chuẩn bị tham số của task, chuyển mã module và dữ liệu cần thiết đến môi trường thực thi, chạy module rồi thu thập kết quả. Với module Python sử dụng `ansible.module_utils.basic.AnsibleModule`, mã nền tảng xử lý argument spec, check mode và bước xuất dữ liệu ở định dạng JSON.

~~~mermaid
flowchart TD
    A["Playbook task + inventory + variables"] --> B["Ansible action/connection layer"]
    B --> C["Custom module (Python)"]
    C --> D["AnsibleModule: validate argument_spec"]
    D --> E{"Thao tác / kiểm tra"}
    E -- Thành công --> F["exit_json(changed=..., data=...)"]
    E -- Thất bại --> G["fail_json(msg=..., context=...)"]
    F --> H["JSON module result"]
    G --> H
    H --> I["Controller xử lý kết quả"]
    I --> J["register / callbacks / handlers / CI"]
~~~

**Điểm cốt lõi:** dữ liệu trả về từ module cần là một **dictionary JSON hợp lệ**; Ansible dùng kết quả đó để quyết định trạng thái task, thông báo của callback, việc kích hoạt handler và dữ liệu cho task sau.

| Lớp | Chịu trách nhiệm | Điều module nên làm |
|---|---|---|
| `argument_spec` | Xác thực kiểu, giá trị mặc định, lựa chọn bắt buộc | Định nghĩa input rõ, không tự parse text tùy ý |
| Thực thi nghiệp vụ | Đọc trạng thái hiện tại, tính trạng thái mong muốn, apply khi cần | Idempotent, ít đặc quyền, check mode đúng |
| `exit_json` | Trả kết quả thành công | Có `changed` rõ ràng và dữ liệu hữu ích |
| `fail_json` | Trả kết quả thất bại | Có `msg` rõ, ngữ cảnh an toàn, báo lỗi đúng nguyên nhân |
| Callback/controller | Hiển thị, tổng hợp và cho phép `register` | Không phụ thuộc vào format text tự chế |

### Vị trí chạy quan trọng

Một Python module thông thường được thực thi trên **managed node**, nơi có Python interpreter phù hợp. Trong khi đó lookup, filter, action plugins và một số API plugins có thể chạy ở **control node**. Khi cần module gọi API từ controller, thường dùng `delegate_to: localhost`, connection/plugin phù hợp hoặc thiết kế collection tương ứng.

**Không suy luận mọi module viết Python đều chạy được trên Windows không cài Python.** Windows module trong hệ sinh thái Ansible thường sử dụng cơ chế PowerShell và API phù hợp; ví dụ Python ở bài này hướng đến POSIX/Linux.

## 3. `exit_json` và `fail_json`: hai đường kết thúc

### Thành công: `exit_json`

~~~python
from ansible.module_utils.basic import AnsibleModule

def main():
    module = AnsibleModule(
        argument_spec=dict(name=dict(type='str', required=True)),
        supports_check_mode=True,
    )

    name = module.params['name']
    module.exit_json(
        changed=False,
        msg='Đọc thông tin hoàn tất.',
        resource=dict(name=name, exists=True),
    )

if __name__ == '__main__':
    main()
~~~

Các trường `changed`, `msg`, `resource` đều có thể mã hóa JSON. `resource` là dictionary lồng bên trong, thuận tiện cho playbook truy cập như `result.resource.name`.

### Thất bại: `fail_json`

~~~python
if not resource_exists:
    module.fail_json(
        msg='Không tìm thấy resource được yêu cầu.',
        changed=False,
        resource_name=name,
        error_code='RESOURCE_NOT_FOUND',
    )
~~~

`fail_json` tự thiết lập ý nghĩa **thất bại** trong kết quả trả về. Trường `msg` nên mô tả điều người vận hành có thể hành động: resource nào, thao tác gì không thành công và hướng kiểm tra nào phù hợp. `error_code` ở đây là **trường tùy chỉnh** dành cho logic nghiệp vụ, không phải một mã lỗi cố định bắt buộc của Ansible.

### Cả hai đều kết thúc module

- Không cần `return module.exit_json(...)` trong `main()` hoặc gọi `sys.exit(0)` ngay sau đó.
- Không gọi `print("thành công")` trước `exit_json`: text in ra stdout có thể làm hỏng JSON protocol.
- Không dùng `raise RuntimeError(...)` để biểu diễn lỗi nghiệp vụ dự kiến; hãy chuyển thành `fail_json` với `msg`.
- Không tự build một chuỗi JSON rồi `print` nếu đang sử dụng `AnsibleModule`; thư viện đã thực hiện công việc này.
- Không tự tạo `failed: false` hoặc `failed: true` trừ khi có lý do đặc biệt; `fail_json` và framework xử lý trạng thái failure. Trường `changed` và dữ liệu nghiệp vụ vẫn nên được chỉ định minh bạch.

**Phân biệt quan trọng:** `fail_json` là đường **module báo lỗi**. Một task có thể bị coi là failed do nhiều nguyên nhân khác như connection unreachable, lỗi load module, timeout, hoặc `failed_when` tại playbook. Không phải mọi lỗi đều chạy qua code `fail_json` của bạn.

## 4. Hợp đồng trả về JSON có cấu trúc

Một kết quả dạng dictionary dễ kiểm thử và sử dụng lại hơn việc nhét tất cả vào `msg`.

~~~json
{
  "changed": false,
  "msg": "Resource đã ở trạng thái mong muốn.",
  "resource": {
    "name": "lab-service",
    "exists": true,
    "enabled": true
  },
  "observed": {
    "version": "1.2.0",
    "active": true
  }
}
~~~

Đây là **JSON minh họa contract**, không phải output của một máy thật. Khi Ansible xử lý kết quả, các trường chung như `failed`, `invocation` hoặc thông tin từ callback có thể được thêm/biến đổi.

| Trường | Kiểu thường dùng | Ý nghĩa | Ghi chú |
|---|---|---|---|
| `changed` | Boolean | Có thay đổi trạng thái managed node hay **dự kiến** thay đổi khi check mode | Nên luôn xác định rõ |
| `msg` | String | Thông điệp ngắn, không chứa secret | Dùng cho cả thành công và lỗi |
| `failed` | Boolean | Task thất bại | `fail_json` lo trạng thái thất bại |
| `resource` / `data` | Dictionary | Trạng thái nghiệp vụ | Tự định nghĩa schema nhất quán |
| `items` | List | Tập kết quả có cấu trúc | Không trả file log khổng lồ |
| `rc` | Integer | Return code của công cụ bên ngoài nếu có | Không tự suy `rc != 0` thành failed khi vẫn gọi `exit_json` |
| `stdout` / `stderr` | String | Output của chương trình nếu thật sự cần | Có thể chứa bí mật, cần lọc |
| `diff` | Dictionary hoặc list theo convention | Trước/sau thay đổi | Chỉ dùng khi thích hợp và an toàn |
| `warnings` | List theo convention | Cảnh báo không làm task fail | Không lạm dụng để giấu lỗi |
| `ansible_facts` | Dictionary | Facts bổ sung vào host | Dùng đúng loại `_facts`; có thể được Ansible tiêu thụ |
| `error_code` | String/Integer do module tự đặt | Nhóm lỗi nghiệp vụ ổn định | Phải document nếu người dùng dựa vào nó |

### `changed` không phải “task đã chạy xong”

Một task đọc thông tin không thay đổi hệ thống cần `changed=False`. Một task áp dụng cấu hình chỉ nên trả `changed=True` khi có thao tác làm thay đổi trạng thái (hoặc dự báo sẽ thay đổi trong check mode). Nếu module luôn trả `changed=True` chỉ vì được gọi, playbook sẽ báo thay đổi liên tục và có thể kích hoạt handlers không cần thiết.

Ví dụ trạng thái:

| Hiện trạng | Mong muốn | Lệnh apply cần thiết? | `changed` |
|---|---|---|---|
| Resource chưa tồn tại | Tạo resource | Có | `true` |
| Resource đã đúng | Giữ nguyên | Không | `false` |
| Resource khác version | Cập nhật | Có | `true` |
| Check mode, resource chưa có | **Chỉ dự báo** tạo | Không thực sự ghi | Thông thường `true` dự báo |
| Chạy phép kiểm tra chỉ đọc | Chỉ lấy dữ liệu | Không | `false` |
| Lỗi trước mọi thay đổi | Không đạt | Không | `false` cùng `fail_json` |

Một module tốt có thể trả cùng contract trong cả ba tình huống: **đã đúng**, **sẽ đổi** và **đã đổi**, với trường phụ như `planned` làm rõ check mode.

## 5. Các kiểu dữ liệu nào có thể xuất ra JSON?

`AnsibleModule.exit_json` nhận các giá trị sẽ được serialize. Để tăng tính tương thích và tránh bất ngờ, hãy dùng các kiểu Python đơn giản:

| Kiểu Python | Kiểu JSON | Ví dụ |
|---|---|---|
| `dict` với key string | Object | `{'name': 'web01'}` |
| `list` / `tuple` chuyển thành list | Array | `['web01', 'web02']` |
| `str` | String | `'healthy'` |
| `int` / `float` hữu hạn | Number | `42`, `0.75` |
| `bool` | Boolean | `True` / `False` |
| `None` | Null | `None` |

**Tránh gửi trực tiếp**:

- `bytes` chứa dữ liệu nhị phân: chuyển thành UTF-8 khi biết chắc encoding, hoặc encode Base64 và document format.
- `datetime` / `date`: chuyển thành timestamp/ISO 8601 string được chuẩn hóa.
- `set`: chuyển thành list có thứ tự được xác định nếu cần ổn định output.
- `pathlib.Path`: chuyển thành string.
- Object tùy chỉnh, file handle, socket, generator hoặc exception instance: lấy những trường cần thiết và chuyển thành primitive.
- `float('nan')` hoặc infinity: không phải số JSON chuẩn; kiểm tra giá trị trước khi trả.

Ví dụ chuẩn hóa:

~~~python
from datetime import datetime, timezone
from pathlib import Path

result = {
    'path': str(Path('/var/lib/example/state.json')),
    'checked_at': datetime.now(timezone.utc).isoformat(),
    'items': sorted({'alpha', 'beta'}),
    'healthy': True,
    'retry_after_seconds': None,
}
module.exit_json(changed=False, **result)
~~~

**Không trả một Python object rồi hy vọng callback sẽ hiểu được.** Dữ liệu nên nhỏ gọn, có schema ổn định và liên quan đến hành vi module. Đặc biệt, đừng trả toàn bộ output log hoặc snapshot chứa secret khi chỉ cần trạng thái health.

### Vì sao JSON hợp lệ vẫn có thể không phù hợp?

Một trường `port` là chuỗi `"8080"` dù có thể serialize hoàn toàn hợp lệ, nhưng playbook sau đó cần integer. Cần document/kiểm thử schema và tránh đổi kiểu giữa các version. Không đánh đồng “serialize được” với “có semantic contract đúng”.

## 6. Sắp xếp mã nguồn của một custom module

Trong dự án Ansible thông thường:

~~~text
lab-automation/
├── library/
│   └── lab_marker.py
├── inventories/
│   └── lab.ini
└── verify-marker.yml
~~~

`library/` chứa **local custom modules**; `verify-marker.yml` ở cấp project để Ansible tìm module thuận tiện. Ở một collection, vị trí khác:

~~~text
ansible_collections/acme/infra/
└── plugins/
    └── modules/
        └── lab_marker.py
~~~

Khi đóng gói collection, sử dụng **FQCN** `acme.infra.lab_marker` và tuân thủ versioning, tài liệu và test của collection. Đường dẫn `acme/infra` chỉ minh họa.

**Không nhầm custom module với action plugin:** Python module được chạy qua module transport ở managed node (hoặc delegated host), còn action plugin nằm phía controller. Kiến trúc và cách xuất kết quả có thể khác; ví dụ trong bài là một Python module dùng `AnsibleModule`.

### Một vài quy tắc cấu trúc

- Tên file module dùng chữ thường và dấu gạch dưới, ví dụ `lab_marker.py`.
- Đầu file module Python có shebang phù hợp, tài liệu `DOCUMENTATION`, `EXAMPLES`, `RETURN` và các import cần thiết.
- Logic chính đặt trong `main()`, gọi từ `if __name__ == '__main__':`.
- Module nên làm **một việc rõ ràng**, không thay thế cả role hoặc script triển khai.
- Xử lý input bằng `argument_spec`, không tự nhận giá trị tùy ý qua `sys.argv` như script độc lập.
- Dùng helper phù hợp của `AnsibleModule` và xử lý lỗi I/O thành kết quả JSON.

## 7. Ví dụ hoàn chỉnh: module quản lý marker file không chứa secret

Bài toán lab: tạo hoặc cập nhật một file text với nội dung `label=<giá trị>\n` trong **thư mục do người học kiểm soát**. Module sẽ:

1. Chỉ nhận `path` tuyệt đối và một `label` chữ/số ngắn.
2. Đọc nội dung hiện có (nếu có), không theo symlink ở chính file đích.
3. So nội dung hiện tại với nội dung mong muốn.
4. Trả `changed=False` nếu đã đúng.
5. Trong check mode, **không ghi gì**, nhưng trả dự báo `changed=True` nếu sẽ cần ghi.
6. Khi phải ghi, dùng tệp tạm và cơ chế atomic move của Ansible.
7. Nếu có lỗi, dùng `fail_json` với `msg` và `error_code`, không làm rơi traceback ra stdout.
8. Trả kết quả có cấu trúc: `previous`, `desired_sha256`, `would_change`, `planned`, `path`.

**Lưu ý mục đích học:** Module này cố tình thu hẹp tính năng. Quản lý file production cần xử lý owner/group, mode, SELinux context, attributes, symlinks ở các thư mục cha, concurrency, backup, rollback... Ưu tiên dùng `ansible.builtin.copy` hoặc `template` cho tác vụ thực tế thay vì tự phát triển lại module file.

### 7.1. `library/lab_marker.py`

~~~python
#!/usr/bin/python
# -*- coding: utf-8 -*-

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: lab_marker
short_description: Manage a non-secret marker file in a trusted lab directory
description:
  - Writes a short marker label to a regular file.
  - This is a learning example for exit_json and fail_json.
  - Use ansible.builtin.copy for production file management.
options:
  path:
    description:
      - Absolute marker path in a directory controlled by the lab user.
    type: path
    required: true
  label:
    description:
      - Non-secret identifier containing letters, digits, underscore, dot or dash.
    type: str
    required: true
author:
  - Ansible training example
'''

EXAMPLES = r'''
- name: Maintain one lab marker
  lab_marker:
    path: /home/learner/lab-state/marker.txt
    label: release_001
  register: marker_result
'''

RETURN = r'''
path:
  description: Marker path checked by the module.
  type: str
  returned: success
  sample: /home/learner/lab-state/marker.txt
previous:
  description: Observed state before a possible change.
  type: dict
  returned: success
  contains:
    exists:
      description: Whether the file existed before the task.
      type: bool
      returned: success
      sample: false
    sha256:
      description: SHA-256 of the previous file, or null when missing.
      type: str
      returned: success
      sample: null
desired_sha256:
  description: SHA-256 of the requested content.
  type: str
  returned: success
  sample: 99aabbcc
would_change:
  description: Whether existing content differed from the requested content.
  type: bool
  returned: success
  sample: true
planned:
  description: Whether a change was predicted but skipped in check mode.
  type: bool
  returned: success
  sample: false
'''

import hashlib
import os
import re
import stat
import tempfile

from ansible.module_utils.basic import AnsibleModule


def checksum(data):
    """Return an ASCII SHA-256 digest for a byte string."""
    return hashlib.sha256(data).hexdigest()


def read_existing(module, path):
    """Read only a regular file; do not follow a symlink at the final path."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError as exc:
        module.fail_json(
            changed=False,
            msg='Không thể kiểm tra marker.',
            path=path,
            error_code=exc.errno,
        )

    if not stat.S_ISREG(st.st_mode):
        module.fail_json(
            changed=False,
            msg='Đích đã tồn tại nhưng không phải regular file.',
            path=path,
            error_code='INVALID_FILE_TYPE',
        )

    try:
        with open(path, 'rb') as stream:
            return stream.read()
    except OSError as exc:
        module.fail_json(
            changed=False,
            msg='Không thể đọc marker.',
            path=path,
            error_code=exc.errno,
        )


def write_atomically(module, path, content):
    """Write a temporary file in the same directory, then move it."""
    parent = os.path.dirname(path)
    temp_path = None

    try:
        fd, temp_path = tempfile.mkstemp(
            prefix='.lab-marker-',
            dir=parent,
        )
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())

        # Ansible utility can preserve target attributes/context where possible.
        module.atomic_move(temp_path, path)
    except OSError as exc:
        module.fail_json(
            changed=False,
            msg='Không thể ghi marker vào đường dẫn đã chỉ định.',
            path=path,
            error_code=exc.errno,
        )
    finally:
        if temp_path is not None and os.path.lexists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


def main():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type='path', required=True),
            label=dict(type='str', required=True),
        ),
        supports_check_mode=True,
    )

    path = module.params['path']
    label = module.params['label']

    if not os.path.isabs(path):
        module.fail_json(
            changed=False,
            msg='path phải là đường dẫn tuyệt đối.',
            error_code='INVALID_PATH',
        )

    if re.fullmatch(r'[A-Za-z0-9_.-]{1,48}', label) is None:
        module.fail_json(
            changed=False,
            msg='label phải gồm 1..48 ký tự chữ, số, _, . hoặc -.',
            error_code='INVALID_LABEL',
        )

    parent = os.path.dirname(path)
    if not os.path.isdir(parent):
        module.fail_json(
            changed=False,
            msg='Thư mục cha chưa tồn tại; hãy tạo trước bằng file module.',
            path=path,
            error_code='PARENT_MISSING',
        )

    previous_content = read_existing(module, path)
    desired_content = ('label=' + label + '\n').encode('utf-8')
    needs_change = previous_content != desired_content

    result = dict(
        path=path,
        previous=dict(
            exists=previous_content is not None,
            sha256=(
                checksum(previous_content)
                if previous_content is not None else None
            ),
        ),
        desired_sha256=checksum(desired_content),
        would_change=needs_change,
        planned=bool(module.check_mode and needs_change),
    )

    if not needs_change:
        module.exit_json(
            changed=False,
            msg='Marker đã đúng trạng thái.',
            **result
        )

    if module.check_mode:
        module.exit_json(
            changed=True,
            msg='Check mode: marker sẽ được cập nhật.',
            **result
        )

    write_atomically(module, path, desired_content)

    module.exit_json(
        changed=True,
        msg='Đã cập nhật marker.',
        **result
    )


if __name__ == '__main__':
    main()
~~~

### 7.2. Điều gì đáng chú ý trong module này?

- `argument_spec` định nghĩa input; `type='path'` và `type='str'` giúp Ansible kiểm tra/chuẩn hóa dữ liệu ở mức module hỗ trợ.
- `supports_check_mode=True` cho phép module được gọi khi người dùng chạy `--check`, nhưng **code của chính module** phải đảm bảo không ghi trong nhánh check mode.
- `read_existing()` trả byte string hoặc `None`, không trả cả file cho caller, giảm dữ liệu không cần thiết trong output.
- `os.lstat` không đi theo symlink ở **thành phần cuối** của path, nhưng **không chống hoàn toàn symlink race** hoặc các thư mục cha do attacker kiểm soát; chỉ chạy trong thư mục lab đáng tin.
- `checksum` dùng SHA-256 để so sánh theo nội dung, không đưa nội dung file vào result hay diff.
- `needs_change` là biến nội bộ cho cả check mode và apply. Khi check mode `changed=True` nghĩa là **dự báo**, `planned=True` báo rõ chưa thay.
- `module.atomic_move` được ưu tiên cho thao tác thay thế tệp, nhưng ví dụ chưa quản lý đầy đủ owner, mode hoặc security labels; không thay thế các module file chính thức.
- `error_code` là trường do module quy định; giá trị có thể là mã `errno` của hệ điều hành hoặc string nghiệp vụ, không nên xây automation dựa vào hai kiểu pha trộn này. Trong production, **chuẩn hóa thành schema thống nhất** là lựa chọn tốt hơn (ví dụ `error_code` luôn là string).
- `module.exit_json` và `module.fail_json` kết thúc module; các nhánh thành công và thất bại không cần thêm `sys.exit` hoặc tự `print`.

### 7.3. Một giới hạn kỹ thuật cần hiểu

Code demo kiểm tra loại file rồi ghi có thể gặp **race condition** nếu đường dẫn nằm trong thư mục do người không tin cậy kiểm soát. Nó cũng chưa triển khai toàn bộ chính sách permission, backup và symlink của file system. Khi viết module production, phải xử lý những điều đó hoặc sử dụng module hiện có. Đừng đưa demo vào vai trò quản lý credential production hoặc thư mục world-writable.

## 8. Chạy module và kiểm tra kết quả bằng playbook

Tạo thư mục riêng **chỉ trên lab**:

~~~bash
mkdir -p .lab-state
chmod 0700 .lab-state
~~~

Tệp `verify-marker.yml` nằm cùng cấp với `library/`:

~~~yaml
---
- name: Kiểm tra contract của custom module trong lab
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    marker_path: "{{ playbook_dir }}/.lab-state/marker.txt"

  tasks:
    - name: Đặt marker vào trạng thái mong muốn
      lab_marker:
        path: "{{ marker_path }}"
        label: release_001
      register: marker_result

    - name: Kiểm tra schema return của module
      ansible.builtin.assert:
        that:
          - marker_result.path == marker_path
          - marker_result.desired_sha256 | length == 64
          - marker_result.previous is mapping
          - marker_result.would_change is boolean
          - marker_result.planned is boolean
          - marker_result.planned == (ansible_check_mode and marker_result.would_change)
        fail_msg: "Custom module trả kết quả không đúng contract."

    - name: Đọc file thật sau khi apply
      ansible.builtin.stat:
        path: "{{ marker_path }}"
        checksum_algorithm: sha256
      register: marker_stat
      when: not ansible_check_mode

    - name: Xác nhận checksum sau apply đúng với mong muốn
      ansible.builtin.assert:
        that:
          - marker_stat.stat.isreg | default(false)
          - marker_stat.stat.checksum == marker_result.desired_sha256
        fail_msg: "Marker trên filesystem không khớp kết quả module."
      when: not ansible_check_mode
~~~

Trong check mode, file chưa được ghi nên **hậu kiểm trạng thái sau apply được bỏ qua**. `marker_result.planned` cho biết có một thay đổi được dự báo, không có nghĩa file đã tồn tại thật.

### Lệnh chạy trong lab

~~~bash
# 1. Đọc tài liệu module local nếu toolchain đã được cài
ansible-doc -t module -M ./library lab_marker

# 2. Kiểm tra cú pháp playbook; chưa apply lên managed node
ansible-playbook -i 'localhost,' verify-marker.yml --syntax-check

# 3. Mô phỏng khi file chưa có hoặc khác nội dung
ansible-playbook -i 'localhost,' verify-marker.yml --check

# 4. Áp dụng thật trong thư mục lab thuộc sở hữu người dùng
ansible-playbook -i 'localhost,' verify-marker.yml

# 5. Chạy lại để kiểm tra idempotence
ansible-playbook -i 'localhost,' verify-marker.yml
~~~

Lần đầu apply dự kiến `changed=True`; lần thứ hai khi file đã đúng, `changed=False`. Nếu muốn kiểm tra một marker khác, thay `label` ở playbook lab rồi chạy `--check` và apply. **Không chạy lệnh demo trên host production**: ví dụ được thiết kế cho `localhost` và không quản lý file production đúng chuẩn.

### Dữ liệu `register` trông như thế nào?

Ví dụ cấu trúc, giá trị checksum thực sẽ khác:

~~~json
{
  "changed": false,
  "msg": "Marker đã đúng trạng thái.",
  "path": "/home/learner/lab-state/marker.txt",
  "previous": {
    "exists": true,
    "sha256": "<sha256-thực-tế>"
  },
  "desired_sha256": "<sha256-thực-tế>",
  "would_change": false,
  "planned": false
}
~~~

Đây là JSON **sơ đồ mang tính minh họa**: hai chuỗi `<sha256-thực-tế>` cần được thay bằng digest hex 64 ký tự khi chạy thật. Ansible có thể bổ sung các trường chung khác, ví dụ `failed` hoặc `invocation`.

## 9. Phân biệt `changed`, `failed`, `rc` và `msg`

Đây là bốn khái niệm dễ bị trộn lẫn:

| Trường | Câu hỏi được trả lời |
|---|---|
| `changed` | Có thay đổi trạng thái hoặc **sẽ đổi trong check mode**? |
| `failed` | Task có được xem là thất bại không? |
| `rc` | Một chương trình con cụ thể trả exit code nào? |
| `msg` | Con người nên hiểu điều gì xảy ra? |

Nếu một module gọi executable bên ngoài:

~~~python
rc, stdout, stderr = module.run_command(
    ['/usr/bin/some-tool', '--status']
)

if rc != 0:
    module.fail_json(
        changed=False,
        msg='Không thể lấy trạng thái từ công cụ phụ trợ.',
        rc=rc,
        error_code='STATUS_QUERY_FAILED',
    )

module.exit_json(
    changed=False,
    msg='Đọc trạng thái thành công.',
    rc=rc,
    status='ready',
)
~~~

Đoạn này **chỉ minh họa luồng xử lý**, không phải module có thể chạy độc lập và đường `some-tool` là ví dụ. Nên dùng danh sách argv thay vì ghép lệnh shell. Không trả toàn bộ `stderr`/`stdout` chưa lọc nếu chúng có thể chứa secret, token, hostname nhạy cảm hoặc thông tin truy cập.

**`rc != 0` tự nó không làm `exit_json` trở thành thất bại.** Nếu bạn gọi `exit_json(changed=False, rc=17)`, module đã tuyên bố thành công dù bên trong có lệnh lỗi. Hãy dùng `fail_json` cho lỗi thật, hoặc giải thích rõ vì sao return code đó là kết quả nghiệp vụ bình thường (ví dụ một lệnh tìm kiếm trả `1` khi không có kết quả).

### Bảng ma trận trạng thái

| Tình huống | Phương thức | `changed` | Ý nghĩa |
|---|---|---|---|
| Đã đúng trạng thái | `exit_json` | `false` | Không cần thao tác |
| Áp dụng thành công | `exit_json` | `true` | Thực tế đã thay đổi |
| Check mode dự báo thay đổi | `exit_json` | `true` | Không thực sự ghi |
| Kiểm tra read-only | `exit_json` | `false` | Chỉ trả dữ liệu |
| Input không hợp lệ | `fail_json` | `false` | Fail trước side effect |
| Lỗi I/O trước khi ghi | `fail_json` | Thường `false` | Không đạt trạng thái mong muốn |
| Lỗi sau khi đã thay đổi một phần | `fail_json` | Phải phản ánh thực tế nếu biết | Có thể cần rollback/điều tra |

### Khi lỗi xảy ra **sau** một thay đổi

Nếu module đã tạo resource A nhưng lỗi khi tạo resource B, **đừng báo `changed=False` chỉ để làm output đẹp**. Trả `fail_json(changed=True, msg=..., partial=True, ...)` nếu trạng thái đã bị thay đổi và bạn biết điều đó. Tuy nhiên, đừng đoán rằng mọi thao tác đã hoàn tất: trả thêm ID/resource đã tạo thành công và trạng thái rollback phù hợp khi có bằng chứng.

Ví dụ ý tưởng:

~~~python
created = []

try:
    created.append(create_resource_a())
    create_resource_b()
except KnownProvisioningError as exc:
    module.fail_json(
        changed=bool(created),
        msg='Không thể hoàn tất chuỗi provisioning.',
        partial=bool(created),
        created_ids=created,
        error_code='PROVISIONING_FAILED',
    )
~~~

`KnownProvisioningError` và hai hàm `create_resource_*` ở đây là **pseudocode**, không phải API có sẵn. Với production, ưu tiên transaction/rollback hoặc thiết kế idempotent giúp lần chạy kế tiếp sửa trạng thái dở dang.

## 10. Vì sao không nên `print`, `sys.exit` hoặc làm rơi traceback?

Ansible cần đọc **JSON trên stdout** từ module. Các ví dụ sau là **các lỗi thiết kế**:

~~~python
# SAI: làm bẩn stdout trước khi Ansible xử lý JSON.
print('Đang xử lý...')
module.exit_json(changed=False, msg='Xong')

# SAI: exit code đơn lẻ thiếu contract JSON của module.
if not valid:
    sys.exit(2)

# SAI: lộ traceback không cần thiết cho lỗi nghiệp vụ dự kiến.
if not valid:
    raise RuntimeError('Invalid operation')
~~~

Nên viết:

~~~python
if not valid:
    module.fail_json(
        msg='Tham số không hợp lệ; kiểm tra giá trị đã khai báo.',
        changed=False,
        error_code='INVALID_ARGUMENT',
    )

module.exit_json(
    changed=False,
    msg='Hoàn tất kiểm tra.',
    valid=True,
)
~~~

**Cảnh báo:** Ghi thông điệp tùy ý ra `stderr` cũng không bảo đảm an toàn; trong một số đường chạy, stderr có thể bị ghép với output khi Ansible phân tích kết quả, làm JSON không đọc được. Dùng API logging/warning của Ansible hoặc thông điệp đã lọc trong result, tùy nhu cầu.

Một exception chưa xử lý có thể khiến Ansible báo module failure, nhưng đó không phải kết quả hữu ích để người dùng xử lý. Với lỗi dự kiến (resource không tồn tại, API trả lỗi, quyền bị từ chối), hãy bắt exception thích hợp và gọi `fail_json`.

## 11. Trả lỗi có cấu trúc mà không lộ bí mật

Một kết quả lỗi tốt phải hữu ích cho **con người** và **automation**:

~~~python
module.fail_json(
    changed=False,
    msg='HTTP API từ chối yêu cầu thay đổi cấu hình.',
    error_code='API_PERMISSION_DENIED',
    operation='update',
    resource_name='lab-service',
    http_status=403,
    retryable=False,
)
~~~

Đây là ví dụ ý tưởng cho một module API, không gắn với dịch vụ thật. Các trường `error_code`, `operation`, `resource_name`, `http_status` và `retryable` là **schema tùy chỉnh của module**; nên document để playbook không phải parse chuỗi `msg`.

### Tránh các mẫu dễ lộ secret

~~~python
# KHÔNG NÊN: để credential vào msg.
module.fail_json(msg='API token không hợp lệ: ' + token)

# KHÔNG NÊN: trả toàn bộ request với Authorization header.
module.fail_json(msg='API failed', request_headers=request_headers)

# KHÔNG NÊN: trả raw response body khi có thể chứa secret.
module.fail_json(msg='API failed', response_body=raw_body)
~~~

Ưu tiên các trường **không nhạy cảm** như `status_code`, mã lỗi nghiệp vụ, loại thao tác, retryable và tên resource đã được phép ghi log. Cân nhắc cả URL, hostname, đường dẫn và ID nội bộ vì chúng có thể là thông tin nhạy cảm trong một số môi trường.

### `no_log` có hai tầng khác nhau

**Argument-level masking** trong custom module:

~~~python
module = AnsibleModule(
    argument_spec=dict(
        api_token=dict(type='str', required=True, no_log=True),
        name=dict(type='str', required=True),
    )
)
~~~

Điều này báo cho `AnsibleModule` biết `api_token` là tham số nhạy cảm và cần được bảo vệ trong các output do Ansible kiểm soát. Kể từ `ansible-core 2.22`, cơ chế secret masking trong module và output có cải tiến so với các bản trước; không dùng một lời hứa masking giống nhau cho mọi version.

**Task-level output suppression** trong playbook:

~~~yaml
- name: Gọi custom module dùng credential
  acme.infra.example_api:
    name: demo
    api_token: "{{ vault_api_token }}"
  register: api_result
  no_log: true
~~~

`no_log: true` che output task thông thường, nhưng **không ngăn mã module sử dụng token trong bộ nhớ** hoặc gửi token ra ngoài qua chương trình con. Một module không tin cậy có toàn quyền xử lý tham số mà bạn cấp cho nó. Vì thế, kiểm soát nguồn mã, phiên bản collections, runner và quyền network cũng quan trọng như masking.

### Không đưa traceback đầy đủ vào kết quả mặc định

`fail_json(exception=traceback...)` có thể hữu ích khi debug và thường chỉ hiển thị ở mức verbosity cao, nhưng traceback vẫn có thể chứa đường dẫn, môi trường hoặc giá trị nhạy cảm. Chỉ dùng trong workflow chẩn đoán được phê duyệt, lọc dữ liệu và kiểm soát logs. Với lỗi dự kiến, thông báo ngắn cùng mã lỗi là đủ.

## 12. Check mode: dự báo thay đổi nhưng không áp dụng

Khi module khai báo `supports_check_mode=True`, bạn phải phân biệt:

- **Quan sát trạng thái hiện tại**.
- **Tính trạng thái mong muốn**.
- **Dự báo thay đổi**.
- **Áp dụng thay đổi** chỉ khi không trong check mode.

Mẫu luồng:

~~~python
module = AnsibleModule(
    argument_spec=dict(name=dict(type='str', required=True)),
    supports_check_mode=True,
)

current = inspect_state(module.params['name'])
desired = 'present'
needs_change = current != desired

if module.check_mode:
    module.exit_json(
        changed=needs_change,
        msg='Chỉ mô phỏng, chưa áp dụng.',
        before=current,
        desired=desired,
        planned=needs_change,
    )

if needs_change:
    apply_state(module.params['name'], desired)

module.exit_json(
    changed=needs_change,
    msg='Đã đối chiếu trạng thái.',
    before=current,
    desired=desired,
    planned=False,
)
~~~

`inspect_state` và `apply_state` là **hàm minh họa**, không phải API có sẵn. Trong module thực, cần xử lý exception và trạng thái dở dang bằng `fail_json`.

**Sai lầm phổ biến:** trong check mode, luôn trả `changed=False` vì “không thực sự ghi”. Điều đó làm Ansible không còn biết dự báo có thay đổi. Một module hỗ trợ check mode tốt nên trả **changed dự báo** dựa trên khác biệt current/desired, trong khi không tạo side effect.

### Khi module không thể mô phỏng đáng tin

Có trường hợp không thể dự đoán chính xác trước khi apply, ví dụ API chỉ xác định kết quả sau transaction. Khi đó, hãy document giới hạn check mode, tránh tuyên bố `changed=False` như bảo đảm “không có thay đổi”. Cân nhắc tách bước inspect hoặc cung cấp trạng thái dự báo có dấu hiệu uncertainty.

## 13. Diff: cung cấp trước/sau mà không tự làm lộ dữ liệu

Ansible có trường chung `diff` để phục vụ `--diff` khi module hỗ trợ. Cấu trúc thông dụng:

~~~json
{
  "changed": true,
  "diff": {
    "before": "port=8080\n",
    "after": "port=8081\n"
  }
}
~~~

Ví dụ này không chứa secret. Với module quản lý cấu hình, diff có thể mang lại giá trị lớn, nhưng:

- **Không trả diff** chứa password, API token, khóa riêng, chứng chỉ nhạy cảm hoặc nội dung Vault đã giải mã.
- Không giả định `--diff` chỉ chạy trong check mode: nó cũng có thể xuất dữ liệu khi apply thật.
- `diff` phải phản ánh những gì có thể kiểm chứng; đừng tạo “diff trước/sau” giả nếu module chỉ dự báo sơ bộ.
- Với object API, có thể trả cấu trúc đã chuẩn hóa/sanitized thay cho raw response.
- Nếu dữ liệu không thể bảo vệ khi in, chọn không xuất diff và document lý do.

Trong bài lab marker, module chỉ trả `previous.sha256` và `desired_sha256` thay vì toàn bộ content. Đây là chủ đích giảm rủi ro output. SHA-256 không phải cơ chế bảo vệ bí mật có entropy thấp; **không công bố checksum của password/token** nếu có thể tạo oracle đoán giá trị.

## 14. Tài liệu `DOCUMENTATION`, `EXAMPLES` và `RETURN`

Đừng chỉ trả một trường tùy chỉnh rồi để người dùng đoán ý nghĩa. Một module tái sử dụng cần cung cấp:

| Phần | Cần mô tả |
|---|---|
| `DOCUMENTATION` | Chức năng, options, kiểu, required/default, choices, constraints, notes, requirements |
| `EXAMPLES` | Gọi module với input hợp lệ và các state/check-mode nếu có |
| `RETURN` | Tên, kiểu, điều kiện `returned`, mô tả và `sample` của từng trường |
| Code | Phải thực sự thực hiện đúng điều tài liệu hứa |

Ví dụ một phần `RETURN` đơn giản:

~~~python
RETURN = r'''
resource:
  description: Observed resource state.
  returned: success
  type: dict
  contains:
    name:
      description: Resource name.
      returned: success
      type: str
      sample: lab-service
    exists:
      description: Whether the resource exists.
      returned: success
      type: bool
      sample: true
retryable:
  description: Whether a failure may be retried.
  returned: failure
  type: bool
  sample: false
'''
~~~

**`RETURN` là docstring YAML**, không phải câu lệnh khiến Python tự tạo field. Nếu bạn document `retryable` nhưng không bao giờ truyền nó qua `fail_json`, tài liệu sẽ sai; nếu module trả `resource.` với kiểu thay đổi tùy trường hợp, người dùng gặp lỗi runtime. Cần unit/integration tests giữ contract và tài liệu đồng bộ.

Khi xuất bản trong collection, dùng FQCN và tuân theo chuẩn documentation fragments, mã nguồn và tests của collection. Đối với local module `library/lab_marker.py`, có thể xem tài liệu bằng `ansible-doc -t module -M ./library lab_marker` (toolchain và đường dẫn cần đúng).

## 15. `register` và các task sử dụng kết quả

Một return có cấu trúc giúp điều kiện trong playbook không phụ thuộc text:

~~~yaml
- name: Lấy trạng thái từ custom module
  acme.infra.resource_info:
    name: lab-service
  register: resource_info

- name: Kiểm tra trạng thái trả về
  ansible.builtin.assert:
    that:
      - resource_info.resource is mapping
      - resource_info.resource.exists | bool
    fail_msg: "Resource chưa đạt yêu cầu."
~~~

`acme.infra.resource_info` là **module giả định** để minh họa; không phải module sẵn có. Trường `resource` được custom module định nghĩa. Trong bài lab, bạn dùng `marker_result.previous`, `marker_result.would_change`, `marker_result.desired_sha256`.

### `failed_when` và `changed_when` không nên che lỗi module

~~~yaml
# SAI: có thể làm mất tín hiệu failure quan trọng.
- name: Gọi module và bỏ qua mọi lỗi
  acme.infra.example_action:
    name: sample
  register: action_result
  failed_when: false
~~~

Nếu module đã gọi `fail_json` có lý do, việc đặt `failed_when: false` tùy tiện ở playbook làm mất ý nghĩa contract. Tương tự, `changed_when: false` áp trên một module thực sự thay đổi cấu hình có thể làm handler không chạy hoặc báo cáo audit sai.

Sử dụng các điều kiện này có **chủ đích** khi bạn kiểm soát ý nghĩa kết quả, ví dụ một tool trả rc=1 để báo “không tìm thấy” nhưng đó là trạng thái bình thường. Tốt hơn là sửa custom module để phân loại tình huống thành công/thất bại đúng ngay từ nguồn.

### `block`/`rescue` và kết quả lỗi

~~~yaml
- name: Thử thao tác có khả năng thất bại
  block:
    - name: Gọi custom module
      acme.infra.example_action:
        name: sample
  rescue:
    - name: Ghi nhận lỗi ở mức an toàn
      ansible.builtin.debug:
        msg: >-
          Task thất bại; kiểm tra nhật ký bảo mật và mã lỗi nghiệp vụ
          trước khi tiếp tục.
~~~

`rescue` xử lý **task failed** theo luồng playbook, nhưng không phải giải pháp rollback bảo đảm. Với lỗi mất kết nối (`UNREACHABLE`), không phải mọi trường hợp đều chạy như failure bình thường; với lỗi đã thay đổi một phần, cần transaction hoặc quy trình phục hồi thực sự.

## 16. Kiểm thử module ở các nhánh kết quả

Một module tự phát triển cần test **cả thành công lẫn thất bại**, không chỉ trường hợp đẹp.

| Tình huống lab marker | Return dự kiến | Trạng thái file |
|---|---|---|
| File chưa tồn tại, apply label hợp lệ | `exit_json(changed=True, planned=False)` | Được tạo |
| Chạy lại cùng label | `exit_json(changed=False, planned=False)` | Giữ nguyên |
| File tồn tại nhưng khác label | `exit_json(changed=True)` | Nội dung được thay thế |
| Check mode, file chưa có | `exit_json(changed=True, planned=True)` | Không tạo |
| Check mode, file đã đúng | `exit_json(changed=False, planned=False)` | Không thay đổi |
| Label có newline hoặc ký tự ngoài allowlist | `fail_json(error_code='INVALID_LABEL')` | Không thay đổi |
| `path` tương đối | `fail_json(error_code='INVALID_PATH')` | Không thay đổi |
| Parent directory chưa có | `fail_json(error_code='PARENT_MISSING')` | Không tạo |
| Đích là symlink hoặc directory | `fail_json(error_code='INVALID_FILE_TYPE')` | Không thay thế |
| File đọc không được / I/O error | `fail_json(error_code=errno)` | Phải điều tra quyền/FS |
| Input được Ansible parser từ chối vì sai kiểu | Lỗi validation của `AnsibleModule` | Không đến logic apply |

### Kiểm thử idempotence

Chạy lab playbook hai lần với cùng input, rồi kiểm tra recap:

- Lần đầu khi chưa có marker: **một task thay đổi**.
- Lần hai: module `lab_marker` phải trả **ok/changed=False**.
- Nếu một tool ngoài sửa file, lần ba sẽ phát hiện drift và cập nhật, vì module so **trạng thái hiện tại** với **nội dung mong muốn**.

Đừng viết unit test chỉ dựa vào việc `msg` có một từ cụ thể. Hãy kiểm tra `changed` là boolean, `previous.exists` là boolean, checksum format hợp lệ, error code đúng và filesystem thật không đổi trong check mode.

### Unit test: mock `exit_json`/`fail_json`

Trong unit test Python, hai phương thức này có nhiệm vụ kết thúc module nên không tiện gọi trực tiếp như hàm trả về thông thường. Tài liệu Ansible hướng dẫn mock chúng để **ném exception thử nghiệm** chứa dictionary kết quả:

~~~python
# PSEUDOCODE của unit test; không phải test runnable độc lập.
class AnsibleExitJson(Exception):
    pass

class AnsibleFailJson(Exception):
    pass

def fake_exit_json(self, **kwargs):
    raise AnsibleExitJson(kwargs)

def fake_fail_json(self, **kwargs):
    raise AnsibleFailJson(kwargs)

# monkeypatch AnsibleModule.exit_json / fail_json trong test fixture,
# đặt module arguments giả và kiểm tra dữ liệu trong exception.
~~~

Khi chuyển thành test thực, hãy dùng `pytest`, test utilities của Ansible/collection, chuẩn bị module arguments bằng helper phù hợp và patch tại đúng import path. Phải có test cho no-change, predicted-change, actual-change và expected-failure.

## 17. Testing và CI dành cho module trong collection

Một module muốn dùng lâu dài nên trải qua nhiều mức kiểm tra:

~~~mermaid
flowchart LR
    A["Source module .py"] --> B["Python syntax + static checks"]
    B --> C["ansible-test sanity / docs checks"]
    C --> D["Unit tests: success + failure"]
    D --> E["Integration: localhost/lab target"]
    E --> F["--check + idempotence + error cases"]
    F --> G["Review secret masking / return schema"]
    G --> H["Release collection/EE đã kiểm thử"]
~~~

Công cụ thường gặp:

~~~bash
# Kiểm tra cú pháp Python; chạy trong repo lab được phép
python3 -m py_compile library/lab_marker.py

# Kiểm tra playbook gọi module (không áp dụng cấu hình)
ansible-playbook -i 'localhost,' verify-marker.yml --syntax-check

# Chạy preflight và kiểm tra check mode trong lab
ansible-playbook -i 'localhost,' verify-marker.yml --check
~~~

Với module trong một collection, sử dụng `ansible-test sanity`, `ansible-test units` và `ansible-test integration` theo layout và phiên bản tooling được collection hỗ trợ. **Không giả định `ansible-test` có thể chạy nguyên xi từ mọi thư mục project có `library/`**: công cụ này có yêu cầu đối với source tree/collection.

### Lint và chuẩn tài liệu

- YAML trong `DOCUMENTATION`, `RETURN` phải hợp lệ.
- Option khai báo trong `DOCUMENTATION` phải khớp `argument_spec`.
- Mỗi field kết quả được người dùng dùng trong playbook nên có type, description và khi nào returned.
- Thông báo lỗi phải có nghĩa, không chỉ raw stacktrace.
- Có test cho input không hợp lệ, exception cụ thể và lỗi permission/network.
- Cần thực thi test trên các phiên bản Python/ansible-core nằm trong support matrix dự án.
- Chỉ phát hành EE/collection từ pipeline tin cậy; PR chưa được review không được nhận Vault password hoặc quyền production.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| `print("OK")` trước `exit_json` | Phá JSON output | Chỉ dùng API return của Ansible |
| Gọi `sys.exit(0)` mà không JSON | Không có result contract | `module.exit_json(...)` |
| `raise RuntimeError` cho lỗi dự kiến | Traceback khó xử lý, có thể lộ thông tin | Catch exception cụ thể rồi `fail_json(msg=...)` |
| Trả `changed=True` mọi lần | Không idempotent, handler chạy không cần | So current với desired |
| Trong check mode vẫn ghi file/API | Vi phạm dry-run, thay đổi ngoài ý muốn | Branch `module.check_mode` trước side effect |
| Trong check mode luôn `changed=False` | Mất dự báo thay đổi | Tính `needs_change` và trả giá trị dự báo |
| Trả Python `set`, `Path` hoặc object | Lỗi serialization hoặc contract không nhất quán | Chuyển sang dict/list/string/primitive |
| Chỉ trả text trong `msg` | Playbook phải parse chuỗi lỗi | Thêm field có type/schema ổn định |
| Gọi `exit_json(rc=1)` khi thao tác thực sự lỗi | Task có thể được báo thành công | Chuyển sang `fail_json` |
| `fail_json(msg=str(exception))` không lọc | Có thể lộ path, token, body API | Dùng msg an toàn và error_code |
| Trả `stdout`/`stderr` hoặc diff thô | Lộ secret và log quá lớn | Lọc/truncate; suppress nếu nhạy cảm |
| `no_log` chỉ đặt ở playbook nhưng module tự log secret | Rò rỉ qua API logger hoặc side channel | No-log ở argument và kiểm soát module/runtime |
| `RETURN` mô tả trường không có thật | Phá contract đối với consumers | Test result schema và docs |
| Luôn dùng `ignore_errors: true` | Bỏ qua lỗi quan trọng | Phân loại nguyên nhân và xử lý trong module |
| Dùng module file custom để thay `copy`/`template` không cần thiết | Tăng code và rủi ro bảo trì | Ưu tiên module tích hợp sẵn |
| Trộn chuỗi và integer trong cùng `error_code` | Automation khó xử lý | Quy định mã lỗi nghiệp vụ ổn định |
| Return dữ liệu lớn từ hàng trăm hosts | Callback/CI memory và logs phình to | Trả summary, pagination/references |

## 19. Bảo mật tại ranh giới module và controller

Không nên xem custom module là “chỉ một script nhỏ”. Nó có thể:

- Nhận credential đã được Ansible Vault giải mã.
- Chạy với `become: true`/quyền administrator trên managed node.
- Gọi API cloud hoặc hệ thống ngoài qua token.
- Đọc file/config trong filesystem của managed node.
- Trả dữ liệu lên controller, nơi callback, logs hoặc CI artifacts lưu kết quả.

### Các nguyên tắc thực hành

1. **Ít quyền:** chỉ cấp identity cần thiết, không chạy root nếu tác vụ không cần.
2. **Kênh tin cậy:** mã module/collection đã được review, ghim version và chạy trong Execution Environment được kiểm soát.
3. **Đầu vào được xác thực:** dùng `argument_spec` và validation nghiệp vụ; không để input tùy ý chọn command/path/URL có đặc quyền.
4. **Không shell injection:** ưu tiên `module.run_command([...])` với argv list, tránh ghép string lệnh khi có dữ liệu không tin cậy.
5. **Kết quả sạch:** không đưa token vào `msg`, `stdout`, `stderr`, `diff` hay traceback.
6. **Dữ liệu ít nhất có thể:** chỉ trả fields đủ cho quyết định tiếp theo, không dump toàn bộ raw API response.
7. **Check mode thật:** không gọi API mutating hoặc ghi file khi `module.check_mode`.
8. **Kiểm soát CI:** không thử code PR chưa được review trên runner có secrets/đường mạng production.

`no_log: true` trong playbook là lớp giảm rủi ro output, **không ngăn mã module chủ động sử dụng secret trong RAM**. Nếu nguồn collection không tin cậy, không cấp credential production cho code đó.

## 20. Bài thực hành

### Bài 1 — Trả kết quả đọc trạng thái

Tạo module `lab_health.py` chỉ đọc một file trạng thái và trả:

- `changed=False`.
- `healthy` là boolean.
- `details` là dictionary gồm `name` và `checked_at`.
- `msg` ngắn, không chứa nội dung file.

Nếu file không tồn tại, gọi `fail_json(msg=..., error_code='NOT_FOUND')`. Giải thích vì sao không dùng `print` hoặc `sys.exit`.

### Bài 2 — Thay chuỗi text bằng contract

Một module cũ trả `"OK: web1 port=8080"` trong `msg`. Hãy chuyển thành:

~~~json
{
  "changed": false,
  "resource": {
    "name": "web1",
    "port": 8080,
    "healthy": true
  },
  "msg": "Kiểm tra hoàn tất."
}
~~~

Viết playbook dùng `register`/`assert` đọc `resource.port` kiểu integer, không parse text `msg`.

### Bài 3 — Idempotence và check mode

Với `lab_marker.py`, mô tả:

1. Kết quả khi file chưa tồn tại và chạy `--check`.
2. Kết quả khi chạy apply thật lần đầu.
3. Kết quả khi chạy lại với cùng label.
4. Kết quả khi đổi label rồi chạy check mode.

Giải thích sự khác nhau giữa `changed` là **dự báo** và **đã thực hiện**.

### Bài 4 — Xử lý lỗi I/O

Giả sử directory đã có nhưng không cho phép ghi. Hãy viết test kiểm tra `fail_json` có `msg`, `changed=False` (khi chưa có side effect) và mã lỗi thích hợp. Vì sao không nên kiểm tra toàn bộ text của raw exception?

### Bài 5 — Tránh lộ secret

Một API module dùng `api_token` và nhận response có thể chứa token. Hãy sửa:

- `argument_spec` dùng `no_log=True` cho `api_token`.
- `fail_json` chỉ trả `error_code`, `http_status` và thông điệp an toàn.
- Task playbook có `no_log: true` nếu toàn bộ output nhạy cảm.
- Integration test dùng secret giả và kiểm tra output/log không chứa secret giả.

### Bài 6 — Trường hợp đã thay đổi một phần

Module tạo resource A thành công rồi thất bại khi tạo resource B. Thiết kế kết quả lỗi với `changed` trung thực, `partial` và `created_ids`. Đề xuất cơ chế transaction/rollback hoặc cách lần chạy sau xử lý trạng thái dở dang.

### Bài 7 — Schema và tài liệu

Trong `RETURN`, một field `retryable` được ghi `type: bool` và `returned: failure`. Hãy viết đường code gọi `fail_json(retryable=False)`, kiểm tra tên/kiểu và cho biết vì sao việc chỉ thêm field vào docstring không làm module tự trả nó.

### Bài 8 — Nhận diện kết quả không serializable

Một module gọi:

~~~python
module.exit_json(
    changed=False,
    path=Path('/tmp/demo'),
    tags={'one', 'two'},
    checked_at=datetime.now(),
)
~~~

Hãy chỉ ra các object cần chuẩn hóa thành JSON primitives và viết lại bằng `str(path)`, `sorted(tags)`, `datetime.isoformat()`.

### Câu hỏi ôn tập

1. `exit_json` dùng cho tình huống nào, `fail_json` dùng cho tình huống nào?
2. `fail_json` có tự báo trạng thái failed cho Ansible không?
3. Vì sao kết quả nên là dictionary, không phải một dòng text?
4. `changed=True` trong check mode nghĩa là gì?
5. `rc=1` trong `exit_json` có tự làm task fail không?
6. Vì sao không dùng `print()` để hiển thị tiến độ từ Python module?
7. `bytes` và `datetime` có nên trả trực tiếp không?
8. `error_code` có phải trường bắt buộc của mọi module?
9. Tại sao `no_log` không bảo đảm an toàn nếu code module chưa được review?
10. Khi nào nên trả `diff` và khi nào nên tránh?
11. `register` mang lại lợi ích gì cho kết quả có cấu trúc?
12. Khi một module thay đổi một phần rồi lỗi, `changed=False` có thể gây hiểu lầm thế nào?
13. `DOCUMENTATION`, `EXAMPLES` và `RETURN` có tự kiểm soát logic runtime không?
14. Một Python module local thông thường sẽ chạy trên controller hay managed node?
15. Vì sao nên ưu tiên module có sẵn thay vì tự viết một module copy file?

**Gợi ý trả lời:** (1) success/failure; (2) có; (3) hỗ trợ callback và automation ổn định; (4) dự báo cần thay đổi, chưa ghi thật; (5) không, phải fail đúng cách; (6) phá JSON stdout; (7) cần chuyển sang kiểu JSON; (8) không, là field nghiệp vụ tùy chỉnh; (9) code có thể sử dụng secret dù output bị che; (10) khi dữ liệu không nhạy cảm và có ích; (11) task tiếp dùng field trực tiếp; (12) mất thông tin side effect; (13) không, phải đồng bộ với code/test; (14) thường managed node trừ khi delegate/local; (15) module tích hợp đã xử lý thêm nhiều vấn đề file/ACL/idempotence.

## 21. Tóm tắt

Một custom module Ansible tốt không chỉ thực hiện công việc mà còn cung cấp **hợp đồng kết quả có cấu trúc** để hệ thống điều phối biết:

- **Thành công:** `module.exit_json(changed=..., msg=..., ...)`.
- **Thất bại:** `module.fail_json(msg=..., changed=..., error_code=..., ...)`.
- **Trạng thái:** `changed` mô tả thay đổi thật hoặc thay đổi **dự báo trong check mode**.
- **Dữ liệu:** dictionary/list/string/boolean/number/null có thể serialize JSON, schema ổn định và được mô tả trong `RETURN`.
- **An toàn:** không in text lẫn vào stdout, không trả secret/raw traceback/diff nhạy cảm, không lấy masking làm ranh giới chống mã không tin cậy.
- **Vận hành:** test cả idempotence, check mode, lỗi dự kiến, lỗi sau thay đổi một phần và các postconditions trong môi trường lab.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, đây là nền tảng để mở rộng Ansible bằng module riêng nhưng vẫn tích hợp tốt với inventory, roles, collections, Vault, CI/CD và Automation Controller, giúp nhiều máy được quản lý nhất quán mà vẫn dễ chẩn đoán khi lỗi xảy ra.

## Tài liệu chính thức

- [Ansible — Developing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_general.html): mẫu `AnsibleModule`, `exit_json`, `fail_json`, check mode và các khối documentation.
- [Ansible — Conventions, tips, and pitfalls](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_best_practices.html): JSON output, lỗi dự kiến, tránh print/stderr và xử lý file an toàn.
- [Ansible — Common return values](https://docs.ansible.com/projects/ansible/latest/reference_appendices/common_return_values.html): `changed`, `failed`, `msg`, `rc`, `diff`, `stdout` và `stderr`.
- [Ansible — AnsibleModule API](https://docs.ansible.com/projects/ansible/latest/api/index.html): `argument_spec`, `atomic_move` và module utility methods.
- [Ansible — Module architecture](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_program_flow_modules.html): xử lý tham số, secret masking, JSON return và module lifecycle.
- [Ansible — Unit Testing Ansible Modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_units_modules.html): mocking `exit_json`/`fail_json` và kiểm tra output trong test.
- [Ansible — Creating collections](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_creating.html): đóng gói modules vào `plugins/modules` và tài liệu collection.
- [Ansible — Testing Ansible](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing.html): `ansible-test` sanity, unit và integration.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): ý nghĩa dự báo thay đổi và giới hạn dry-run.
