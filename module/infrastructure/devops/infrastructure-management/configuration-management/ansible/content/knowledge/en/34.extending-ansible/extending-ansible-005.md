# Thiết kế module có tính lặp lại không đổi và hỗ trợ check mode

Ansible nổi bật nhờ cách mô tả **trạng thái mong muốn**: playbook yêu cầu một gói phần mềm đã được cài, một dịch vụ đang chạy, một tài khoản tồn tại hoặc một đối tượng cloud có cấu hình cụ thể. Nhưng khi viết **module tùy chỉnh**, tác giả phải tự hiện thực nguyên tắc đó. Nếu module ghi lại cùng một tệp hoặc gọi API cập nhật vào mọi lần chạy, nó có thể luôn báo `changed: true`, làm handler restart dịch vụ, gây drift hoặc khiến CI/CD mất khả năng dự báo thay đổi.

Hai phẩm chất quan trọng là **tính lặp lại không đổi (idempotency)** và **hỗ trợ check mode**. Idempotency bảo đảm chạy lại cùng yêu cầu trên trạng thái đã đạt không tạo thay đổi không cần thiết. Check mode giúp **dự báo việc cần làm mà không thực hiện thao tác thay đổi** khi người vận hành dùng `--check`. Một module tốt còn phải báo `changed` trung thực, có khả năng xác minh trạng thái, xử lý lỗi rõ ràng và không tiết lộ thông tin nhạy cảm trong diff/log.

Bài học thuộc chương **Mở rộng Ansible** của module tự động hóa cấu hình hạ tầng: inventory, kết nối, playbook, module, biến Jinja2, roles/collections, Ansible Vault và kiểm tra trước khi áp dụng trên nhiều máy. Trọng tâm là **thiết kế hợp đồng hành vi và hiện thực một custom module có thể kiểm thử**, không chỉ thêm một tùy chọn `supports_check_mode=True` rồi coi như đã an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phát biểu rõ **trạng thái mong muốn**, **trạng thái quan sát được**, **điều kiện thay đổi** và **hậu điều kiện** của một module.
- Phân biệt idempotency với việc module chỉ «không báo lỗi», và phân biệt `changed: false` với việc thực sự không có side effect.
- Dùng `AnsibleModule`, `argument_spec`, `supports_check_mode=True`, `module.check_mode`, `exit_json` và `fail_json` đúng vai trò.
- Chia logic thành **observe → compare/plan → apply → verify**, cùng một phép so sánh cho normal mode và check mode.
- Viết module Python ví dụ quản lý một file revision nhỏ trên Linux, hỗ trợ check mode, báo `changed` và diff có giới hạn.
- Xây ma trận thử nghiệm cho create, update, no-op, check mode, lỗi quyền, dữ liệu đầu vào và chạy lặp lại.
- Nhận biết vấn đề đặc thù của API/cloud, race condition, eventual consistency, ownership, bí mật và thao tác không thể rollback.

## 2. Hợp đồng của một module trạng thái mong muốn

Một module trạng thái mong muốn cần giải quyết bốn câu hỏi:

1. **Đầu vào muốn gì?** Ví dụ «file `/etc/widget/revision` chứa chính xác SHA đã duyệt».
2. **Hiện tại đang như thế nào?** File chưa có, đã có và giống yêu cầu, hay khác nội dung.
3. **Có thực sự cần thay đổi không?** Nếu bằng yêu cầu, trả `changed: false` và không viết lại.
4. **Sau khi áp dụng, làm sao biết đã thành công?** Xử lý lỗi, xác thực kết quả hoặc kiểm tra hậu điều kiện theo loại tài nguyên.

~~~text
Input đã validate
       |
       v
Observe current state
       |
       v
Normalize + compare với desired state
       |
   +---+--------------------------+
   |                              |
   v                              v
Đã đúng                        Chưa đúng
   |                              |
   v                              v
changed=false                 Check mode?
Không ghi gì                 /          \
                           Có            Không
                            |               |
                            v               v
                      changed=true     Apply change
                      Không ghi gì          |
                                            v
                                     Verify / handle error
                                            |
                                            v
                                       changed=true
~~~

**Idempotency** không có nghĩa «mỗi lần chạy phải trả `changed: false`». Lần đầu tạo tài nguyên cần báo `changed: true`; lần sau cùng đầu vào và cùng trạng thái mới là no-op. Khi đầu vào thay đổi, module cần thực hiện thay đổi phù hợp.

### 2.1. Định nghĩa dưới dạng trạng thái

Gọi `D` là trạng thái mong muốn, `S` là trạng thái đang có, `F(D, S)` là kết quả áp dụng module.

- Nếu `S` đã thỏa mãn `D`, thì `F(D, S) = S`: không cần thay đổi.
- Nếu `S` chưa thỏa mãn `D`, module tìm cách đưa `S` về `S'` thỏa mãn `D`.
- Khi chạy tiếp với cùng `D`, `F(D, S') = S'`: không tiếp tục tạo tác động ngoài ý muốn.

Đây là định nghĩa ở mức **hành vi quan sát được**. Khi quản lý API bất đồng bộ hoặc hệ thống có trạng thái bên ngoài thay đổi liên tục, cần nêu rõ **những trường trạng thái mà module chịu trách nhiệm**; không được giả định mọi byte của tài nguyên đều phải giống đầu vào.

### 2.2. Ví dụ: quản lý một revision marker

| Trạng thái hiện có | Revision yêu cầu | Hành động | `changed` |
| --- | --- | --- | --- |
| File chưa tồn tại | `a1b2...` | Tạo file | `true` |
| File chứa chính xác revision yêu cầu | Cùng revision | Không làm gì | `false` |
| File chứa revision cũ | Revision mới | Cập nhật file | `true` |
| File là thư mục hoặc symlink ngoài hợp đồng | Bất kỳ | Dừng với lỗi có nghĩa | Không báo thành công |
| Thiếu quyền ghi khi cần cập nhật | Bất kỳ | Dừng, không che lỗi | `failed` |

Nếu module luôn mở file ở chế độ ghi rồi gán `changed: false`, nó **không idempotent thực sự**: mtime có thể đổi, watcher kích hoạt, hệ thống backup ghi thêm bản mới hoặc ACL/ownership bị ảnh hưởng.

## 3. Check mode là gì và không phải là gì?

Người dùng chạy:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure.yml --check
~~~

Trong check mode, module hỗ trợ phải **đánh giá trạng thái hiện có** và đưa ra kết quả dự kiến mà **không thực hiện thao tác thay đổi**. Một module có thể trả:

- `changed: false`: trạng thái hiện tại đã phù hợp, không dự kiến đổi.
- `changed: true`: trạng thái chưa phù hợp, nếu chạy thật sẽ cần tác động.
- `failed`: input không hợp lệ, không đọc được trạng thái hoặc không đủ dữ liệu để dự báo đáng tin.

**Không được hứa quá mức:** check mode không phải sandbox hoặc cơ chế giao dịch. Nó không thay thế staging, không mô phỏng mọi tác dụng phụ của hệ thống và không bảo đảm normal mode sẽ thành công. Thời điểm chạy thật có thể khác check mode do drift, race condition, network, API quota, quyền, trạng thái đồng thời hoặc dữ liệu bí mật.

### 3.1. Idempotency và check mode là hai tính chất riêng

| Module | Normal mode | Check mode | Đánh giá |
| --- | --- | --- | --- |
| Không kiểm tra trạng thái, luôn ghi | Luôn `changed=true` | Có thể bỏ qua | Không idempotent |
| So trạng thái đúng, chỉ ghi khi cần | No-op khi đã đúng | Không hỗ trợ | Idempotent nhưng chưa hỗ trợ dự báo |
| Luôn báo `changed=false` dù âm thầm ghi | Thay đổi bị che | Có thể gây side effect | Sai hợp đồng |
| Quan sát và so sánh, check mode chỉ dự báo | Chỉ ghi khi cần | Không ghi và báo dự kiến | Mục tiêu thiết kế |

### 3.2. `--diff` khác `--check`

`--check` yêu cầu mô phỏng thay đổi; `--diff` yêu cầu hiển thị khác biệt khi module hỗ trợ. Có thể chạy:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure.yml --check --diff
~~~

Một module có thể hỗ trợ check mode mà **không** có diff, hoặc cung cấp diff nhưng chỉ trong một số thao tác. Với module tùy chỉnh, tác giả cần xác định **nên hiển thị gì, khi nào và có nguy cơ lộ bí mật không**.

Không dùng output diff làm bằng chứng duy nhất rằng thay đổi chắc chắn an toàn: nó cho thấy dữ liệu dự kiến khác, chưa chứng minh dịch vụ, hệ thống mạng hoặc API sau apply còn hoạt động bình thường.

## 4. Kiến trúc triển khai: observe → plan → apply → verify

### 4.1. Observe: chỉ đọc trạng thái

Thu thập đúng dữ liệu cần quản lý:

- File: có tồn tại, loại tài nguyên, nội dung, quyền nếu module chịu trách nhiệm quyền.
- Service: trạng thái đang chạy, enable/disable, thông số cần quản lý.
- API resource: ID, tồn tại hay chưa, các thuộc tính có trong hợp đồng trạng thái mong muốn.
- Cloud object: region/account, identity, field được phép thay và trạng thái hội tụ.

Thao tác đọc **không nên kích hoạt mutation**. Lưu ý một số API GET có thể tạo audit record hoặc cache; mục tiêu là không thực hiện **thay đổi trạng thái mà module được giao quản lý**.

### 4.2. Normalize: loại nhiễu không liên quan

Đừng so sánh JSON trả về từ cloud theo từng byte nếu API trả timestamp, trạng thái truy cập hoặc thứ tự mảng không có ý nghĩa. Hãy xác định những trường module **quản lý**.

~~~yaml
# Ví dụ dữ liệu mô tả logic, không phải schema sẵn có của Ansible
desired:
  name: widget-api
  replicas: 3
  labels:
    owner: platform

observed:
  id: srv-12345
  name: widget-api
  replicas: 3
  labels:
    owner: platform
  created_at: "2026-01-01T00:00:00Z"
  last_heartbeat: "2026-01-01T00:00:10Z"
~~~

`created_at` và `last_heartbeat` thay đổi không nhất thiết yêu cầu module gọi update. Nếu module chỉ quản `name`, `replicas` và nhãn `owner`, so sánh theo **projection** của ba trường đó.

### 4.3. Plan: quyết định cần làm trước khi thực hiện

Tạo biến logic:

~~~text
current = read_resource()
desired = normalize_and_validate(params)
needs_change = not equivalent(current, desired)

if not needs_change:
    return changed=false

if check_mode:
    return changed=true, planned_diff

apply()
verify()
return changed=true
~~~

Đây là **pseudocode**, không phải module Ansible chạy trực tiếp. Điểm quan trọng là **normal mode và check mode dùng cùng một phép so sánh**. Nếu code có hai nhánh tính trạng thái khác nhau, chúng dễ lệch nhau theo thời gian.

### 4.4. Apply: ghi đúng phần thuộc hợp đồng

Phần áp dụng phải tránh overwrite những trường do người hoặc hệ thống khác quản lý. Với file, ưu tiên cơ chế ghi an toàn/atomic, quyền file và khôi phục khi lỗi. Với API, dùng idempotency key, precondition/ETag hoặc read-after-write theo khả năng dịch vụ.

### 4.5. Verify: kiểm tra sau khi ghi

Sau một API update, HTTP 200 có thể chỉ là **đã nhận yêu cầu**, còn trạng thái thực cần thời gian hội tụ. Sau khi ghi file, cần đảm bảo không có partial write và nội dung cuối đáp ứng kỳ vọng. Với dịch vụ, cần kiểm tra việc restart/reload và chức năng qua một task hậu kiểm phù hợp.

**Tách trách nhiệm:** module nên xác minh tài nguyên mà nó quản lý; playbook/workflow chịu trách nhiệm điều phối các kiểm tra nghiệp vụ rộng hơn, như một website có còn phục vụ người dùng không.

## 5. Các thành phần API cơ bản khi viết custom module Python

Mô hình module Python thường dùng:

~~~python
from ansible.module_utils.basic import AnsibleModule

def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="str", required=True),
            state=dict(type="str", choices=["present", "absent"],
                       default="present"),
        ),
        supports_check_mode=True,
    )

    # Đọc trạng thái, so sánh, mô phỏng hoặc ghi tùy yêu cầu.
    module.exit_json(changed=False)

if __name__ == "__main__":
    main()
~~~

Các thành phần:

| API/khái niệm | Chức năng | Ghi nhớ |
| --- | --- | --- |
| `argument_spec` | Khai báo và validate input (type, required, default, choices...) | Hạn chế input sai trước khi mutate |
| `AnsibleModule(...)` | Đối tượng điều phối vòng đời module | Cung cấp `params`, `check_mode`, `exit_json` |
| `supports_check_mode=True` | Báo với engine module có khả năng check mode | **Chưa đủ** nếu code vẫn ghi |
| `module.check_mode` | Cho biết lượt chạy hiện tại đang ở check mode | Phải kiểm tra **trước** mọi mutation |
| `module.exit_json(changed=...)` | Trả kết quả thành công theo giao thức module | Giá trị `changed` phải phản ánh đúng thao tác |
| `module.fail_json(msg=...)` | Trả lỗi có cấu trúc | Không che lỗi bằng `changed=false` |
| `diff={before, after}` | Mô tả khác biệt trước/sau khi phù hợp | Không xuất nội dung secret |
| `no_log` (trong argument spec/task) | Hạn chế tiết lộ trường nhạy cảm | Không thay thế bảo mật toàn hệ thống |

Khi `supports_check_mode=False`, Ansible thường **bỏ qua module** trong lượt `--check`; kết quả này không phải bằng chứng không có thay đổi. Cài `supports_check_mode=True` có nghĩa tác giả **chịu trách nhiệm tự chặn ghi** và cung cấp kết quả dự báo hữu ích.

## 6. Ví dụ thực hành: module quản lý revision marker

Ta viết một module lab tên `release_marker` nhằm bảo đảm file `/var/tmp/widget-revision` chứa chính xác một Git commit SHA (40 ký tự hex, ký tự thường) và newline cuối.

**Hợp đồng rõ ràng:**

- Input: `path` là đường dẫn tuyệt đối, `revision` là SHA-1 dạng 40 ký tự hex (ví dụ Git SHA-1; dự án dùng object format SHA-256 cần điều chỉnh contract).
- Nếu file chưa tồn tại: dự kiến tạo.
- Nếu nội dung khác revision chuẩn hóa: dự kiến cập nhật.
- Nếu nội dung đã đúng: no-op, không động tới mtime/ownership.
- Trong check mode: đọc và so sánh, nhưng **không tạo, sửa hay xóa file**.
- Khi apply: cố gắng ghi file thay thế atomically trong cùng thư mục.
- Nếu path là symlink, thư mục hoặc input không hợp lệ: fail thay vì tự lần theo đường dẫn.

Đây là **ví dụ học thuật trên Linux/Unix POSIX**, không phải module quản lý file production hoàn chỉnh. Với nhu cầu quản lý nội dung file thực tế, `ansible.builtin.copy`, `template` và `file` thường an toàn, đầy đủ và dễ bảo trì hơn. Viết module tùy chỉnh chỉ khi cần logic tài nguyên chưa được module sẵn có đáp ứng.

### 6.1. Cấu trúc thử nghiệm

~~~text
ansible-module-lab/
├── inventory/
│   └── hosts.yml
├── library/
│   └── release_marker.py
└── playbooks/
    └── marker.yml
~~~

Module đặt trong thư mục `library/` có thể được Ansible tìm qua cấu hình project phù hợp hoặc biến `ANSIBLE_LIBRARY`. Khi chuyển sang production, nên đóng gói module vào **collection** với FQCN và tài liệu/kiểm thử riêng; không sao chép code tùy chỉnh vô danh vào nhiều repository.

### 6.2. Viết module Python

Nội dung `library/release_marker.py`:

~~~python
#!/usr/bin/python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
module: release_marker
short_description: Manage a plain Git revision marker in a local file
description:
  - Ensure a file contains exactly one normalized 40-character revision.
  - Illustrates idempotency and check mode on POSIX targets.
options:
  path:
    description: Absolute path of the dedicated marker file.
    type: path
    required: true
  revision:
    description: Git SHA-1 revision (40 hexadecimal characters).
    type: str
    required: true
'''

EXAMPLES = r'''
- name: Record revision in a dedicated marker file
  release_marker:
    path: /var/tmp/widget-revision
    revision: 0123456789abcdef0123456789abcdef01234567
'''

RETURN = r'''
path:
  description: Managed path.
  returned: always
  type: str
revision:
  description: Normalized requested revision.
  returned: always
  type: str
'''

import os
import re
import stat
import tempfile
from ansible.module_utils.basic import AnsibleModule


def main():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type="path", required=True),
            revision=dict(type="str", required=True),
        ),
        supports_check_mode=True,
    )

    path = module.params["path"]
    supplied_revision = module.params["revision"]

    if not isinstance(path, str) or not os.path.isabs(path):
        module.fail_json(msg="path must be absolute")

    if not re.fullmatch(r"[0-9a-fA-F]{40}", supplied_revision):
        module.fail_json(msg="revision must be 40 hex characters")

    revision = supplied_revision.lower()
    desired_text = revision + "\n"
    desired_bytes = desired_text.encode("ascii")
    parent = os.path.dirname(path)

    if not os.path.isdir(parent):
        module.fail_json(msg="parent directory does not exist", path=path)

    # A symlink (including a broken one) is outside this module's contract.
    exists = os.path.lexists(path)
    if exists and (os.path.islink(path) or not os.path.isfile(path)):
        module.fail_json(msg="path is not a regular file", path=path)

    old_stat = None
    previous = None
    if exists:
        try:
            old_stat = os.stat(path)
            with open(path, "rb") as stream:
                previous = stream.read()
        except OSError as exc:
            module.fail_json(msg="cannot read existing marker: %s" % exc,
                             path=path)

    needs_change = previous != desired_bytes
    result = dict(path=path, revision=revision)

    if not needs_change:
        module.exit_json(changed=False, **result)

    # This diff contains only a non-secret marker. Never expose secret data.
    diff = dict(
        before=previous.decode("utf-8", errors="replace")
               if previous is not None else "",
        after=desired_text,
    )

    if module.check_mode:
        module.exit_json(changed=True, diff=diff, **result)

    # For demonstration: create a temporary file in the same directory.
    temp_path = None
    try:
        fd, temp_path = tempfile.mkstemp(
            prefix=".release-marker-", dir=parent
        )
        with os.fdopen(fd, "wb") as stream:
            stream.write(desired_bytes)
            stream.flush()
            os.fsync(stream.fileno())

        if old_stat is not None:
            os.chmod(temp_path, stat.S_IMODE(old_stat.st_mode))
            os.chown(temp_path, old_stat.st_uid, old_stat.st_gid)
        else:
            os.chmod(temp_path, 0o644)

        os.replace(temp_path, path)
        temp_path = None
    except OSError as exc:
        module.fail_json(msg="cannot update marker: %s" % exc,
                         path=path)
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except OSError:
                pass

    module.exit_json(changed=True, diff=diff, **result)


if __name__ == "__main__":
    main()
~~~

### 6.3. Vì sao code làm như vậy?

1. **Validate input trước:** không để SHA tùy tiện, path tương đối hoặc parent không tồn tại tạo ra kết quả khó đoán.
2. **Quan sát trước:** dùng `os.path.lexists` để nhận diện symlink kể cả khi đích không còn tồn tại. Symlink không được module này tự đi theo.
3. **Đọc và so sánh nội dung:** `previous != desired_bytes` là điều kiện duy nhất quyết định `needs_change`.
4. **No-op thật:** khi bytes đã đúng, `exit_json(changed=False)` được gọi **trước thao tác ghi**.
5. **Check mode thật:** nếu cần đổi, `module.check_mode` trả `changed=True`/diff trước khi tạo tempfile, chạm file hoặc gọi `os.replace`.
6. **Apply cùng một kế hoạch:** normal mode thực hiện thay đổi chỉ khi so sánh cho biết cần đổi.
7. **Tránh partial write phổ biến:** ghi tempfile cùng thư mục và dùng `os.replace` để thay file đích trên filesystem hỗ trợ tính nguyên tử phù hợp.
8. **Giữ mode/owner/group của file có sẵn:** tránh vô tình đổi metadata mỗi lần update, trong phạm vi POSIX lab.

**Không nên mang nguyên mẫu này lên production mà không mở rộng kiểm thử.** Đoạn code giả định có quyền `chown` và target là POSIX; chưa xử lý đầy đủ ACL, SELinux context, extended attributes, hardlinks, filesystem đặc biệt, race condition giữa lần đọc và lần thay thế, đồng bộ metadata của directory, rủi ro path nằm trong thư mục ghi được bởi người không tin cậy hoặc giới hạn kích thước file. Nếu yêu cầu quản trị file production, ưu tiên module file/template/copy có sẵn và các helper thao tác file an toàn của Ansible thay vì tự viết lại toàn bộ logic filesystem.

### 6.4. Dùng module qua playbook

Nội dung `playbooks/marker.yml`:

~~~yaml
---
- name: Ghi revision ứng dụng vào marker ở lab
  hosts: lab_linux
  gather_facts: false
  become: true

  vars:
    approved_revision: "0123456789abcdef0123456789abcdef01234567"

  tasks:
    - name: Bảo đảm revision marker đúng phiên bản mong muốn
      release_marker:
        path: /var/tmp/widget-revision
        revision: "{{ approved_revision }}"
      register: marker_result

    - name: Xem module có dự kiến thay đổi không
      ansible.builtin.debug:
        msg:
          - "changed={{ marker_result.changed }}"
          - "revision={{ marker_result.revision }}"
~~~

`become: true` ở đây nhằm thử thao tác POSIX và quyền file trong lab; không phải mọi module cần quyền root. Không in các đầu vào nhạy cảm vào `debug`. Trong production, revision phải đến từ Git commit hoặc release manifest được xác nhận chứ không phải chuỗi «đã được phê duyệt» do người chạy tự nhập.

Inventory ví dụ:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab01.example.invalid:
          ansible_host: 192.0.2.61
~~~

Tên `.invalid` và dải `192.0.2.0/24` dành cho tài liệu, không có host thật. Dùng VM thử nghiệm được cấp quyền, có Python POSIX và cấu hình SSH/credential thích hợp.

### 6.5. Chạy normal mode, check mode và diff

~~~bash
# Đứng tại thư mục gốc của lab
export ANSIBLE_LIBRARY=./library

# Xác nhận host và cú pháp trước khi chạy
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --list-hosts

ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --syntax-check

# Chỉ dự báo: file không được thay đổi
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --check --diff

# Áp dụng thật trên host lab
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --diff

# Áp dụng lại: phải không đổi nếu file vẫn đúng
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --diff
~~~

Trong check mode trước khi có file, module sẽ trả `changed=True` vì **dự kiến cần tạo**. Nhưng file vẫn không tồn tại sau lần `--check`; nếu bạn chạy kiểm tra tệp tồn tại **ngay sau** task mô phỏng trong cùng play, phép kiểm tra đó có thể thất bại. Đây là giới hạn chung khi dự báo các task phụ thuộc trạng thái mà task trước chưa thực sự tạo.

## 7. Ma trận kết quả kỳ vọng

| Kịch bản | Normal mode | Check mode | Sau check mode |
| --- | --- | --- | --- |
| Marker chưa có | Tạo, `changed=true` | Dự báo tạo, `changed=true` | Marker vẫn chưa có |
| Marker đã đúng | Không ghi, `changed=false` | `changed=false` | Không đổi nội dung/mtime |
| Marker chứa SHA cũ | Ghi SHA mới, `changed=true` | Dự báo cập nhật, `changed=true` | File vẫn chứa SHA cũ |
| Input SHA sai format | `failed` | `failed` | Không đổi |
| Parent không tồn tại | `failed` | `failed` | Không tạo thư mục |
| Path là symlink | `failed` | `failed` | Không đi theo link |
| File cần đổi nhưng thiếu quyền ghi | Có thể `failed` khi apply | Có thể dự báo `changed=true` | Không thay đổi |

**Điểm quan trọng:** check mode có thể trả `changed=true` trên đường dẫn mà normal mode sau đó **không có quyền ghi**. Nó là phép **dự báo thay đổi dựa trên thông tin đọc được**, không phải cam kết apply sẽ thành công. Nếu cần kiểm chứng quyền ghi, phải làm ở bước riêng nhưng cũng không được thực hiện mutation trái tinh thần check mode.

## 8. Kiểm tra idempotency bằng thực nghiệm

Một chuỗi kiểm thử tốt cần quan sát **cả nội dung và tác động**:

1. Xác nhận marker chưa tồn tại trên VM lab.
2. Chạy `--check --diff`, xác nhận module báo dự kiến thay đổi nhưng marker vẫn vắng mặt.
3. Chạy normal mode, xác nhận marker được tạo đúng nội dung và chỉ một newline cuối.
4. Chạy normal mode **lần hai**, xác nhận `changed=false` và mtime không đổi.
5. Đổi SHA mong muốn, chạy `--check --diff`: báo `changed=true` nhưng nội dung/mtime cũ không đổi.
6. Chạy normal mode với SHA mới: nội dung đổi, `changed=true`.
7. Chạy lại SHA mới: `changed=false`.
8. Thử input không hợp lệ, đường dẫn thiếu parent, symlink, file không đọc được và giả lập lỗi ghi.

Ví dụ phép kiểm tra bên ngoài Ansible **chỉ dùng trong lab**:

~~~bash
# Thực thi trên VM lab, không phải trên máy production
cat /var/tmp/widget-revision
stat /var/tmp/widget-revision
~~~

Không chỉ kiểm tra output `changed`: nếu module báo `changed=false` nhưng mtime/owner/file contents vẫn thay đổi, nó không đạt hợp đồng.

### 8.1. Tại sao cần thử trên ít nhất hai trạng thái?

Một module chạy tốt khi tài nguyên chưa tồn tại chưa chứng minh idempotency. Ngược lại, chỉ thử trên tài nguyên sẵn đúng chưa chứng minh nhánh create/update. Phải thử đầy đủ:

~~~text
Absent -> Present
Present correct -> Present correct
Present old -> Present desired
Present desired -> Present desired
Check mode absent/old/correct
Input invalid / permission denied / conflicting state
~~~

Với API còn có trạng thái `creating`, `updating`, `deleting` và rate limit; đây cũng là trạng thái cần thiết kế riêng.

## 9. Thử nghiệm tự động bằng test matrix

Ở cấp module, có hai lớp kiểm thử quan trọng:

| Lớp | Kiểm tra gì? | Cách tiếp cận |
| --- | --- | --- |
| **Unit test** | Normalize, compare, plan, validation và error path | Mock state/API, không thao tác host thật |
| **Integration test** | Module chạy qua Ansible trên target và trả kết quả chính xác | Lab/CI test environment, file/API thật được cô lập |
| **Sanity test** | Convention, tài liệu module, metadata/argument spec, coding checks | `ansible-test sanity` trong cấu trúc collection phù hợp |
| **End-to-end playbook test** | Handler, check/diff mode, playbook dependency, post-check | Chạy playbook nhiều lần, đo kết quả và side effect |

Một kiểm thử hội tụ cơ bản có thể viết theo lối playbook trên **host lab chuyên dụng**:

~~~yaml
---
- name: Thử tính idempotent của custom module
  hosts: lab_linux
  gather_facts: false
  become: true
  vars:
    revision_for_test: "0123456789abcdef0123456789abcdef01234567"

  tasks:
    - name: Đưa marker về trạng thái cần kiểm tra
      release_marker:
        path: /var/tmp/widget-revision
        revision: "{{ revision_for_test }}"
      register: first_result

    - name: Gọi lại với đúng trạng thái
      release_marker:
        path: /var/tmp/widget-revision
        revision: "{{ revision_for_test }}"
      register: second_result

    - name: Xác nhận lần thứ hai không làm thay đổi
      ansible.builtin.assert:
        that:
          - not second_result.changed
        fail_msg: "Module không idempotent trên trạng thái đã đạt"
~~~

Đây là phép thử **normal mode** trên lab, không phải test check mode: nếu chạy toàn playbook này với `--check` khi marker chưa có, cả hai lần có thể dự báo `changed=true` vì không có bước nào tạo file. Để kiểm tra check mode, dùng một phép thử riêng và so trạng thái/mtime trước–sau, hoặc unit/integration test gọi module trong check mode và xác nhận không có mutation.

### 9.1. Bộ câu hỏi để review code module

- Có thao tác ghi nào xảy ra **trước** khi kiểm tra `module.check_mode` không?
- Có dùng chính xác **cùng phép so sánh** cho normal và check mode không?
- Có trường nào trong observed data làm drift giả vì timestamp/order không?
- Nếu API từ chối, module có `fail_json` hay giả vờ `changed=false`?
- Sau successful write, trạng thái cuối có thực sự khớp desired không?
- Có tạo log, thay mtime, gửi event hoặc restart dịch vụ khi trạng thái đã đúng không?
- Khi người khác thay tài nguyên giữa observe và apply, module có nguy cơ ghi đè không?
- Nếu chạy hai lần đồng thời, kết quả có gây xung đột hoặc duplicate resource không?
- Khi `--diff`, có lộ secret/password/certificate/private key không?

## 10. `changed_when` và `creates/removes` không thay thế module đúng thiết kế

Một lỗi thường gặp là dùng:

~~~yaml
- name: Ghi file revision bằng shell, che trạng thái thay đổi
  ansible.builtin.shell: "echo example > /var/tmp/widget-revision"
  changed_when: false
~~~

Task này vẫn có thể ghi lại file mỗi lần, thay mtime và gây side effect. `changed_when: false` chỉ **đổi cách Ansible báo kết quả**, không làm lệnh shell idempotent.

Một cải thiện đơn giản với command có thể dùng `creates` hoặc `removes`, nhưng chúng chỉ giải quyết một số điều kiện tồn tại file; không tự so sánh giá trị:

~~~yaml
- name: Ví dụ command chỉ chạy khi marker chưa tồn tại
  ansible.builtin.command:
    cmd: /usr/local/bin/create-marker
    creates: /var/tmp/widget-revision
~~~

`creates` có thể giúp tránh chạy lần hai nếu file đã tồn tại, nhưng nếu marker chứa **revision sai**, task vẫn có thể bỏ qua và không hội tụ. Lệnh `/usr/local/bin/create-marker` là placeholder, không có sẵn trên hệ thống. Khi nhu cầu chỉ là quản lý file, dùng module `copy`/`template` có sẵn thường tốt hơn tự thiết kế module.

### 10.1. Không thay đổi «ảo» để kích hoạt handler

Nếu custom module báo `changed=true` mọi lần, Ansible sẽ thông báo handler qua `notify`:

~~~yaml
- name: Đảm bảo revision marker đúng
  release_marker:
    path: /var/tmp/widget-revision
    revision: "{{ approved_revision }}"
  notify: Restart Widget
~~~

Handler có thể restart service không cần thiết khi revision thực tế không đổi. Việc thiết kế `changed` đúng giúp tránh downtime hoặc load tăng, nhất là khi playbook chạy định kỳ trên hàng trăm host.

## 11. Diff mode: hữu ích nhưng không được tiết lộ bí mật

Với marker SHA không chứa secret, diff có thể là:

~~~text
before: 0123456789abcdef0123456789abcdef01234567
after:  89abcdef0123456789abcdef0123456789abcdef
~~~

Nhưng nếu module quản lý:

- Password, API token, private key hoặc connection string chứa credential.
- File cấu hình có giá trị được Vault giải mã.
- Chứng chỉ, thông tin khách hàng hoặc dữ liệu cá nhân.

thì **không trả nguyên before/after**. Thay vào đó có thể:

- Chỉ báo trường bị thay, không trả giá trị.
- Trả hash/định danh không đủ để khôi phục secret nếu phù hợp.
- Dùng `no_log: true` cho task hoặc `no_log=True` trong argument spec với tham số nhạy cảm.
- Đặt chính sách log/retention cho Ansible Runner, AWX hoặc Automation Controller.

**Lưu ý:** `no_log` không thể ngăn mọi kênh lộ dữ liệu do custom module viết ra stderr, ngoại lệ, external log hoặc một hệ thống bên ngoài. Phải kiểm tra hành vi của code và callback, không dựa hoàn toàn vào cấu hình hiển thị.

### 11.1. Diff chỉ dự báo trường thực sự sẽ thay

Đối với API, response thường có timestamp, ID, version tự tăng và trạng thái vận hành. Diff nên trình bày **những thuộc tính được module quản lý** thay vì toàn bộ object API; nếu không, output vừa ồn vừa có thể lộ metadata nội bộ.

## 12. Thiết kế module cho API/cloud: các bẫy idempotency

Module file lab có thể so bytes rất rõ ràng. Với cloud resource, câu chuyện phức tạp hơn:

### 12.1. «Create» không được gọi lại mỗi lần

Nếu API tạo resource trả ID mới trong mỗi request, gọi create ở mỗi run sẽ tạo nhiều tài nguyên trùng tên. Module cần:

1. Tìm tài nguyên theo **khóa định danh ổn định** trong đúng account/region/namespace.
2. Nếu đã có, đọc các trường thuộc hợp đồng và so sánh.
3. Chỉ gọi create nếu tài nguyên chưa tồn tại, và chỉ gọi update nếu trường quản lý khác mong muốn.
4. Dùng API idempotency key nếu provider hỗ trợ; key cần có phạm vi/vòng đời thích hợp.

### 12.2. Eventual consistency

Sau khi API chấp nhận create, `GET` có thể chưa thấy resource ngay. Không vội gọi create lần hai và tạo duplicate. Cần xác định trạng thái `pending`, poll có timeout/backoff và nhận diện request/resource ID theo API contract.

### 12.3. So sánh dữ liệu có nghĩa

Ví dụ một API trả thứ tự labels thay đổi nhưng nội dung không đổi. So raw JSON string sẽ tạo `changed=true` giả. Hãy chuẩn hóa map/set theo ý nghĩa, nhưng **không sắp xếp những danh sách mà thứ tự thực sự ảnh hưởng tới behavior**, như firewall rules hoặc routing policy.

### 12.4. Concurrency và race condition

Giữa `GET` và `PUT`, một controller khác có thể sửa resource. Nếu API hỗ trợ `ETag`, version precondition hoặc compare-and-swap, dùng chúng để tránh **lost update**. Nếu không, cần chính sách lock/coordination hoặc chấp nhận eventual reconciliation với cảnh báo phù hợp.

### 12.5. Delete có thể là thay đổi nguy hiểm

Với `state: absent`, nếu resource không tồn tại thì `changed=false`; nếu tồn tại thì check mode **dự báo xóa** nhưng không được xóa. Normal mode chỉ xóa trong scope được xác minh, tránh xóa nhầm theo tên không duy nhất và cần chấp nhận policy backup/retention.

## 13. Check mode và các tác vụ có side effect khó tránh

| Loại thao tác | Điều cần làm trong check mode |
| --- | --- |
| Tạo/sửa/xóa file | Chỉ đọc và dự báo; không tạo tempfile |
| Gọi API update/create/delete | Chỉ gọi API đọc hoặc endpoint dry-run được nhà cung cấp hỗ trợ và xác minh không thay đổi |
| Restart/reload service | Dự báo cần restart nếu điều kiện áp dụng; không thực hiện |
| Gửi notification/email | Không gửi, trừ khi nghiệp vụ công khai coi phép kiểm tra đó là side effect được phép và không gọi nó là check mode an toàn |
| Chạy migration database | Không thực hiện mutation; yêu cầu kế hoạch/apply thật riêng |
| Rotate secret | Không đổi secret, không đưa secret mới ra diff |
| Upload artifact | Không upload; chỉ dự báo điều kiện cần và checksum |

**Không gọi một API «validate» là an toàn chỉ dựa vào tên endpoint.** Có API validation thực sự ghi audit hoặc tạo transaction; phải đọc hợp đồng API và kiểm tra side effect nếu muốn tuyên bố check mode không thay đổi tài nguyên.

Khi không thể dự báo đáng tin mà không thay đổi hệ thống, module nên **thành thật về giới hạn**, tránh trả `changed=false` một cách giả tạo. Có thể báo kết quả không xác định theo giao diện được module thiết kế, hoặc không quảng cáo hỗ trợ check mode cho hành động đó nếu Ansible không thể mô phỏng hợp lý.

## 14. Quản lý lỗi và tính nguyên tử của thay đổi

Một module có thể fail sau khi **đã thay đổi một phần**. Ví dụ:

~~~text
1. Tạo user trên hệ thống A
2. Cập nhật nhóm trên hệ thống B
3. Gọi API C thất bại
~~~

Ansible sẽ nhận `failed`, nhưng trạng thái hệ thống A có thể đã đổi. Vì vậy:

- Giảm số bước mutation trong một module nếu không thể bảo đảm giao dịch.
- Xác minh từng precondition trước khi ghi; dùng transaction/atomic API khi có.
- Khi cần nhiều hệ thống, cân nhắc tách thành nhiều task, có checkpoint và kế hoạch phục hồi ở playbook/workflow.
- Không trả `changed=false` để che trạng thái đã đổi một phần.
- Định nghĩa rõ **ngữ nghĩa retry**: một request bị timeout có thể đã được server xử lý dù client không nhận phản hồi.
- Nếu thực hiện rollback, xác minh **trạng thái sau phục hồi** chứ không chỉ log lệnh rollback thành công.

### 14.1. Check mode không cần tạo «file thử» để xem có ghi được không

Việc tạo rồi xóa một file tạm trong check mode đã là một mutation — có thể kích hoạt watcher, audit, quota hoặc ACL; với nhiều hệ thống, thao tác đó còn có nguy cơ không dọn được khi lỗi. Check mode đúng phải **không thực hiện ghi thử** vào tài nguyên quản lý. Nó có thể đọc metadata để dự đoán quyền, nhưng không hứa chắc kết quả normal mode khi có race hoặc policy runtime khác.

### 14.2. Thông báo lỗi có ích

Nên ghi rõ:

~~~text
path is not a regular file
parent directory does not exist
cannot read existing marker: permission denied
revision must be 40 hex characters
cannot update marker: no space left on device
~~~

Không nên dùng thông điệp kiểu «unknown error» nếu biết rõ bước lỗi, nhưng cũng không in nội dung bí mật, HTTP Authorization header hoặc nguyên response chứa credentials vào `fail_json(msg=...)`.

## 15. Mối liên hệ với role, collection và Execution Environment

Khi dùng module tùy chỉnh nhiều lần, nên đóng gói trong collection có cấu trúc rõ:

~~~text
ansible_collections/
└── example/
    └── platform/
        ├── galaxy.yml
        ├── plugins/
        │   └── modules/
        │       └── release_marker.py
        ├── tests/
        │   ├── sanity/
        │   ├── unit/
        │   └── integration/
        └── README.md
~~~

Đây là **cấu trúc khái niệm**; tập tệp và cấu trúc test harness cụ thể theo quy ước `ansible-test`/collection version. Khi đóng gói, module được gọi bằng FQCN như `example.platform.release_marker` thay vì một tên ngắn dễ va chạm.

Các kiểm soát cần có:

- **Phiên bản collection** được chốt trong `requirements.yml` và phát hành từ nguồn tin cậy.
- **Execution Environment** có ansible-core, collections và dependencies tương thích; module chạy trên loại target có Python/OS phù hợp.
- **Tài liệu module** đủ tham số, check/diff behavior, return values và lỗi.
- **CI** chạy sanity/unit/integration, đặc biệt tình huống chạy lại không đổi và check mode không mutate.
- **Playbook/role** có các task hậu kiểm riêng để chứng minh dịch vụ hoạt động sau khi module quản lý xong một tài nguyên.

Đừng sao chép một custom module với tên khác vào hàng chục role: rất dễ xuất hiện các biến thể cùng chức năng nhưng khác tiêu chí `changed` và check mode, khó kiểm thử và vá lỗi.

## 16. Hiệu năng và tính đúng khi chạy nhiều host

Một module idempotent tốt giảm thay đổi không cần thiết, nhưng **không đồng nghĩa module nhanh nhất**. Nó có thể phải gọi API đọc hoặc tải metadata để biết trạng thái hiện có.

| Lựa chọn | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Luôn update, không đọc | Ít round-trip lúc đầu | Không idempotent, gây thay đổi giả, API quota/handlers |
| Đọc rồi so sánh | Tránh update khi đã đúng | Chi phí đọc và khả năng race |
| Batch read API | Giảm nhiều request | Cần thiết kế cache và phạm vi dữ liệu |
| Dùng ETag/conditional write | Tránh lost update | Phụ thuộc API provider |
| Cache state | Giảm chi phí đọc | Dữ liệu stale, dễ báo changed sai |
| Tăng forks nhiều host | Có thể tăng throughput | Giới hạn API rate, network, controller và target |

Trong CI/CD, **độ tin cậy của changed signal** quan trọng vì nó quyết định notify handlers, review diff, xác định drift và đánh giá release. Đừng tối ưu bằng cách bỏ đọc trạng thái hoặc bỏ xác minh mà chưa có cách khác bảo đảm contract.

## 17. Xử lý sự cố thường gặp ở custom module

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Cứ chạy lại là `changed=true` | So sánh sai, thời gian/ID động, luôn ghi file | Đối chiếu observed/desired và side effect |
| Luôn `changed=false` dù file khác | `changed_when` che lỗi hoặc không so dữ liệu | Đọc nội dung thực, review compare |
| Check mode vẫn làm thay file | Mutation xảy ra trước nhánh `module.check_mode` | Đặt checkpoint trước mọi thao tác ghi, kiểm tra mtime |
| Check mode báo không đổi khi file thiếu | Module không hỗ trợ hoặc không đọc trạng thái | Xem `supports_check_mode`, output skipped/changed |
| Check mode báo changed nhưng normal fail | Quyền/đĩa/API/race chưa thể mô phỏng | Xem lỗi apply thật, không đánh đồng dự báo với cam kết |
| Module không được tìm thấy | `library` path hoặc FQCN/collection sai | Xem project structure, `ansible-doc`, EE |
| Lỗi Python/ImportError trên target | Interpreter hoặc dependency không có | Kiểm tra target Python/ansible-core, không chỉ controller |
| Handler restart quá nhiều | Module báo changed giả hoặc state drift | Chạy lại, kiểm tra event và file mtime |
| API tạo đối tượng trùng | Không tìm theo stable identity, retry create sai | Dùng resource ID/idempotency key và xử lý pending |
| Diff lộ mật khẩu/token | Trả raw data trong `diff`/`fail_json` | Lọc giá trị, `no_log`, kiểm tra job logs |
| Hai job cùng sửa resource | Race condition, thiếu version precondition | Dùng ETag/lock/scheduling phù hợp |
| Module báo success nhưng dịch vụ lỗi | Chỉ xác minh file/API response, chưa test chức năng | Thêm post-check ở playbook/workflow |

Một debug có ích thường gồm: **input không nhạy cảm**, normalized desired, projected observed, đường so sánh, kết quả changed, lỗi ở bước apply/verify và trạng thái sau thao tác. Không cần in toàn bộ đối tượng API hoặc biến Vault để tìm lỗi idempotency.

## 18. Tình huống thực tế: module cấu hình API báo thay đổi liên tục

Đội hạ tầng viết custom module để quản lý một policy qua REST API. Mỗi lần job chạy, API trả:

~~~json
{
  "id": "policy-123",
  "name": "web-readonly",
  "enabled": true,
  "updated_at": "2026-01-01T10:11:12Z"
}
~~~

Module ban đầu so toàn bộ JSON với input chỉ gồm `name` và `enabled`. Vì `updated_at` thường thay, module luôn gọi `PUT`, báo `changed=true`, gây thêm audit events và làm pipeline hiểu rằng có drift.

**Thiết kế sửa:**

1. Xác định module chỉ **sở hữu** các trường `name` và `enabled`.
2. Lấy resource theo ID ổn định và project về hai trường đó.
3. So sánh trạng thái đã normalize; nếu bằng nhau trả `changed=false` và không gọi `PUT`.
4. Nếu khác và check mode đang bật, trả `changed=true` cùng diff của hai trường, không gọi API update.
5. Nếu khác và normal mode, gửi update có điều kiện về version/ETag nếu API hỗ trợ, rồi đọc/xác minh kết quả.
6. Viết tests: absent/create, existing/correct, existing/drift, check mode, HTTP 409 conflict, API timeout sau update và eventual consistency.
7. Dùng staging và canary trước khi cập nhật policy production trên nhiều tài nguyên.

Kết quả cần đạt: job chỉ báo changed khi có thay đổi thật trong hợp đồng quản lý, check mode không đổi policy và các lỗi cạnh tranh được báo minh bạch.

## 19. Checklist thiết kế module trước khi đưa vào production

### 19.1. Hợp đồng trạng thái

- Đầu vào và schema rõ; trường nào thuộc desired state?
- Stable identity của resource là gì? Có trùng tên nhưng khác account/namespace không?
- Những trường response nào phải bỏ qua khi so sánh?
- Có thao tác delete hay thay đổi không đảo ngược được không?

### 19.2. Hành vi bình thường

- Có read/compare trước mutation?
- No-op **không tạo side effect**?
- Sau apply có xác minh hậu điều kiện?
- API error, permission error và partial update có `fail_json` đúng?
- Đồng thời nhiều job có gây duplicate hoặc lost update không?

### 19.3. Check/diff mode

- Khai báo `supports_check_mode=True` chỉ khi xử lý được?
- `module.check_mode` được kiểm tra **trước** mutation?
- `changed` trong check mode phản ánh kế hoạch hợp lý?
- Không tạo file tạm, gửi update/delete hoặc restart trong check mode?
- Diff chỉ có trường cần thiết, không chứa secret?
- Có tài liệu về điều không thể dự báo (API race, quyền, eventual consistency)?

### 19.4. Vận hành và kiểm thử

- Có unit/sanity/integration tests theo collection và target version?
- Thử lặp lại nhiều lần trên trạng thái đúng/sai/absent?
- Thử check mode trước và sau create/update, xác minh trạng thái không đổi?
- Thử negative cases: quyền, path, input, network, API conflict?
- Chốt collection/EE version và kiểm thử Ansible controller hỗ trợ?
- Gắn pre-check, post-check và rollback vào playbook/workflow khi tài nguyên ảnh hưởng dịch vụ?

## 20. Bài tập thực hành

1. **Phân tích idempotency:** cho một module luôn gọi API update dù dữ liệu đã đúng. Viết điều kiện observe/compare tối thiểu và chỉ ra hậu quả đối với handlers, quota và audit logs.
2. **Hoàn thiện module lab:** tạo `library/release_marker.py` theo ví dụ, chạy trên một VM Linux thử nghiệm và ghi kết quả của create, rerun, update và check mode.
3. **Xác minh no-op:** quan sát SHA nội dung, mode/owner và mtime trước và sau hai lần chạy với cùng input. Chỉ ra vì sao `changed=false` không đủ nếu mtime vẫn đổi.
4. **Thử check mode:** chạy trên file chưa có và file chứa SHA cũ; dùng `stat` xác minh trạng thái không đổi sau `--check --diff`.
5. **Tạo negative tests:** dùng revision không đủ 40 ký tự, path tương đối, symlink, parent không tồn tại và môi trường thiếu quyền. Mô tả fail mode dự kiến.
6. **Đánh giá diff:** giả định marker chứa token bí mật thay vì SHA công khai. Thiết kế cách báo thay đổi mà không xuất dữ liệu nhạy cảm.
7. **Mở rộng API module:** cho API trả `id`, `updated_at`, `name`, `enabled`. Định nghĩa projection, cách xử lý resource absent/correct/drift và precondition để tránh lost update.
8. **Thử concurrency:** mô phỏng hai job sửa cùng resource. Đề xuất lock, ETag hoặc policy triển khai tuần tự phù hợp.
9. **Đóng gói collection:** phác thảo thư mục `plugins/modules`, documentation, unit/integration/sanity tests và cách gọi bằng FQCN.
10. **Bài toán CI/CD:** thiết kế gate `lint/sanity → integration idempotency → check mode → staging apply → post-check → production approval`. Giải thích vì sao kết quả check mode một mình chưa đủ.

## 21. Câu hỏi tự kiểm tra

**Hỏi:** Một module báo `changed=false` có chắc idempotent không?

**Đáp:** Không. Nó có thể vẫn ghi file, gọi API hoặc gây side effect nhưng che kết quả. Cần kiểm tra trạng thái/mtime và hành vi thực tế, không chỉ dựa vào trường `changed`.

**Hỏi:** Chỉ cần đặt `supports_check_mode=True` đã đủ hỗ trợ check mode?

**Đáp:** Chưa. Module phải đọc trạng thái, dự báo kết quả và kiểm tra `module.check_mode` **trước thao tác thay đổi**. Nếu vẫn tạo tempfile hoặc gọi API update trong check mode thì sai contract.

**Hỏi:** Vì sao phải có cùng phép so sánh cho check mode và normal mode?

**Đáp:** Để dự báo thay đổi và quyết định thay đổi thật dựa trên cùng định nghĩa trạng thái mong muốn; tránh check mode báo một kết quả, normal mode lại hành động khác chỉ vì logic phân nhánh lệch nhau.

**Hỏi:** Check mode báo `changed=true` rồi normal mode thất bại vì permission denied có phải lỗi Ansible không?

**Đáp:** Không nhất thiết. Check mode dự báo thay đổi cần làm, không cam kết có thể ghi thật trong mọi trạng thái quyền, network hoặc race. Module cần báo lỗi apply trung thực và ghi rõ giới hạn.

**Hỏi:** Dùng `changed_when: false` có làm lệnh shell idempotent không?

**Đáp:** Không. Nó chỉ đổi status Ansible. Lệnh shell vẫn có thể ghi file, restart dịch vụ hoặc gửi request mỗi lần chạy.

**Hỏi:** Khi nào cần bỏ qua `updated_at` trong phép so sánh?

**Đáp:** Khi đó là metadata chỉ đọc/không thuộc hợp đồng module quản lý và việc nó thay đổi không có nghĩa desired state bị sai. Trường ảnh hưởng hành vi hoặc thực sự do module quản lý vẫn phải được so sánh.

**Hỏi:** Tại sao không nên tự viết module để quản lý một file thông thường?

**Đáp:** Vì `copy`, `template` và `file` đã có cơ chế quản lý nội dung, quyền, check mode và các edge case an toàn hơn một mẫu Python nhỏ. Custom module phù hợp khi cần mô hình tài nguyên/logic mà module sẵn có chưa đáp ứng.

**Hỏi:** Module check mode đúng có thay thế staging hoặc post-check không?

**Đáp:** Không. Nó chỉ dự báo từ trạng thái đang đọc; không thực thi đầy đủ thay đổi và không chứng minh ứng dụng, mạng hay API sau apply sẽ hoạt động. Vẫn cần staging apply thật, kiểm thử chức năng và kế hoạch phục hồi.

**Ghi nhớ:** Một custom module Ansible đáng tin cậy phải **mô tả rõ desired state, đọc current state, so sánh theo trường có ý nghĩa, chỉ mutate khi cần và báo `changed` trung thực**. Để hỗ trợ check mode, dùng `supports_check_mode=True` cùng nhánh `module.check_mode` **trước mọi ghi**, trả dự báo và diff được bảo vệ. Kiểm thử absent/correct/drift, chạy lặp lại, lỗi và concurrency để biến idempotency và check mode thành **hợp đồng được chứng minh**, không chỉ là nhãn trong mã nguồn.
