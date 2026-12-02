# Phân biệt module, action plugin, lookup, filter và callback

> **Chương:** Mở rộng Ansible  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible qua inventory, kết nối, playbook, module và biến Jinja2; tổ chức roles, collections, bảo vệ bí mật bằng Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy nhất quán.

## 1. Tại sao cần phân biệt các điểm mở rộng của Ansible?

Một nhóm DevOps có thể gặp năm yêu cầu tưởng giống nhau:

1. **Kiểm tra metadata một file trên máy Linux** rồi trả về trạng thái có cấu trúc.
2. **Chuẩn bị hoặc điều chỉnh tham số ở controller** trước khi gọi thao tác từ xa.
3. **Lấy một giá trị từ môi trường CI hoặc kho dữ liệu bên ngoài** để cung cấp cho playbook.
4. **Chuẩn hóa chuỗi/tập biến** khi render Jinja2 template.
5. **Ghi thống kê Job ở cuối lượt chạy** vào stdout hoặc hệ thống quan sát.

Nếu viết tất cả bằng `ansible.builtin.shell` hoặc một plugin Python duy nhất, chương trình sẽ khó tái sử dụng, khó kiểm thử và dễ ghi dữ liệu nhạy cảm vào sai vị trí. Ansible có nhiều điểm mở rộng (*extension points*) vì mỗi điểm tham gia vào **một giai đoạn khác nhau** của quá trình chạy.

Bài này tập trung vào năm loại:

- **Module:** thực hiện một đơn vị tác vụ Ansible, thường trên managed node hoặc nơi task được ủy quyền thực thi.
- **Action plugin:** chạy ở controller để điều phối và chuẩn bị hành động, có thể gọi module tương ứng trên máy đích.
- **Lookup plugin:** truy xuất dữ liệu từ nguồn ngoài trong quá trình đánh giá biểu thức/template ở controller.
- **Filter plugin:** biến đổi dữ liệu trong biểu thức Jinja2, thường như một hàm thuần và chạy tại controller.
- **Callback plugin:** nhận sự kiện thực thi Ansible để định dạng đầu ra, tạo thống kê hoặc chuyển sự kiện đến hệ thống được phép.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn đúng module/plugin cho một yêu cầu thay vì dùng shell hoặc custom code thiếu cần thiết.
- Giải thích **nơi chạy**, **thời điểm chạy**, **cách gọi** và **kiểu đầu ra** của năm thành phần.
- Phân biệt module và action plugin mặc dù chúng có thể phối hợp sau **cùng một tên task FQCN**.
- Dùng `lookup()` / `query()` và Jinja2 filter một cách đúng ngữ cảnh.
- Biết cách đặt mã vào `plugins/modules`, `plugins/action`, `plugins/lookup`, `plugins/filter`, `plugins/callback` của collection.
- Xây dựng module chỉ đọc, action plugin bổ trợ, filter biến đổi chuỗi và callback tổng hợp thống kê.
- Kiểm tra `changed`, check mode, idempotence, plugin loading và an toàn dữ liệu trước khi triển khai qua nhiều máy.
- Hiểu sự liên hệ giữa plugin, inventory, execution environment (EE), Vault, AWX/Controller và quy trình CI.

## 2. Bảng so sánh năm loại plugin

| Tiêu chí | Module | Action plugin | Lookup plugin | Filter plugin | Callback plugin |
|---|---|---|---|---|---|
| **Vai trò** | Thực thi một task có đầu vào/đầu ra chuẩn | Điều phối logic phía controller trước/sau module | Lấy dữ liệu từ file, environment, API hoặc nguồn khác | Biến đổi giá trị Jinja2 | Xử lý sự kiện, thống kê và output |
| **Thường chạy ở đâu?** | Managed node; có thể là localhost/đích ủy quyền | Controller / EE | Controller / EE | Controller / EE khi templating | Controller / EE |
| **Khi nào?** | Khi task được chạy | Khi task gọi module tương ứng được thực hiện | Khi biểu thức `lookup`/`query` được đánh giá | Khi biểu thức Jinja2 dùng filter được đánh giá | Khi event được phát trong vòng đời Job |
| **Cách gọi phổ biến** | `ansible.builtin.file: ...` | Tự động đi cùng module tương ứng | `lookup('ansible.builtin.env', 'HOME')` | `value | lower` | Bật trong cấu hình callback |
| **Đầu ra** | Result dictionary: `changed`, `failed` và trường riêng | Thường trả task result, có thể từ module | Giá trị/list cho template | Giá trị đã biến đổi | Side effect: stdout/event/metrics |
| **Có quản lý desired state?** | Thường có đối với module cấu hình | Gián tiếp, tùy module được gọi | Không nên | Không nên | Không |
| **Nơi đặt trong collection** | `plugins/modules/` | `plugins/action/` | `plugins/lookup/` | `plugins/filter/` | `plugins/callback/` |
| **Ví dụ** | `ansible.builtin.stat` | Action đi cùng `ansible.builtin.template` | `ansible.builtin.fileglob` | `ansible.builtin.regex_replace` | `ansible.builtin.default` |

**Lưu ý thuật ngữ:** phần lớn module là mã thực thi trên máy đích, nhưng một số task được xử lý đặc biệt ở controller, và một module hoàn toàn có thể chạy ở `localhost` hoặc qua `delegate_to`. Vì vậy phát biểu “mọi module luôn chạy remote” là **sai**. Ngược lại, lookup/filter/callback thường thuộc **quá trình điều phối ở controller**, không tự mở phiên SSH đến managed node chỉ vì playbook đang xử lý host đó.

### 2.1. Sơ đồ vòng đời đơn giản hóa

~~~mermaid
flowchart TD
    S["Ansible controller đọc inventory, vars, playbook"] --> T["Đánh giá biểu thức Jinja2"]
    T --> L["Lookup: lấy dữ liệu bên ngoài"]
    T --> F["Filter: biến đổi dữ liệu"]
    L --> ACT["Action plugin trên controller"]
    F --> ACT
    ACT --> MOD["Module chạy trên managed node\nhoặc nơi task được delegate"]
    MOD --> R["Task result: changed / failed / data"]
    R --> ACT
    ACT --> C["Callback xử lý sự kiện và thống kê"]
    C --> OUT["Terminal / AWX Job Events / logs"]
~~~

Sơ đồ minh họa một task thường gặp; không phải mọi task đều gọi lookup/filter, không phải action nào cũng gọi module remote, và Ansible có thể thực thi thêm vòng đời khác như handlers, strategies, blocks và retries.

### 2.2. Câu hỏi chọn loại plugin nhanh

- **Muốn thay hoặc kiểm tra trạng thái tài nguyên?** Dùng module có sẵn trước; nếu không có, xem xét custom module.
- **Muốn chuẩn bị dữ liệu, copy/render hoặc điều phối nhiều bước khi gọi module?** Xem action plugin.
- **Muốn đọc giá trị từ nguồn bên ngoài lúc templating?** Dùng lookup.
- **Muốn chuẩn hóa hoặc tính toán trên dữ liệu đã có?** Dùng filter.
- **Muốn quan sát kết quả Job mà không can thiệp task?** Dùng callback.

Nhiều yêu cầu thực tế **không cần custom plugin**: dùng `ansible.builtin.stat`, `ansible.builtin.template`, `ansible.builtin.env`, filter có sẵn và stdout callback mặc định thường đủ.

## 3. Module: đơn vị thực thi và hợp đồng trạng thái

Một module nhận arguments, thực hiện chức năng được thiết kế và trả về **kết quả có cấu trúc**. Các module cấu hình nên cố gắng **idempotent**: nếu trạng thái đã đúng, không thay đổi nữa.

Ví dụ kiểm tra file có sẵn:

~~~yaml
- name: Đọc metadata file cấu hình trên máy đích
  ansible.builtin.stat:
    path: /etc/ssh/sshd_config
    get_checksum: false
  register: sshd_config_stat

- name: Xác nhận file tồn tại
  ansible.builtin.assert:
    that:
      - sshd_config_stat.stat.exists
      - sshd_config_stat.stat.isreg
~~~

Ở đây:

- `stat` là **module** lấy metadata file trên **managed node**.
- `register` là **cơ chế của task**, không phải lookup plugin.
- `assert` là module/action có chức năng kiểm chứng điều kiện.
- Task `stat` không thay đổi file; `changed` thường là `false`.

### 3.1. Module chạy ở đâu phụ thuộc task/connection

~~~yaml
- name: Đọc metadata trên máy Linux mục tiêu
  hosts: app_servers
  tasks:
    - name: Đọc file của máy hiện tại
      ansible.builtin.stat:
        path: /etc/ssh/sshd_config
      register: remote_stat

    - name: Đọc file trên controller thay vì managed node
      ansible.builtin.stat:
        path: /etc/ansible/ansible.cfg
      delegate_to: localhost
      register: controller_stat
~~~

Trong task thứ hai, `delegate_to: localhost` khiến thao tác dùng **localhost của controller hoặc container EE**, theo cấu hình connection. Không suy luận rằng `/etc/ansible/ansible.cfg` của controller đồng nhất với file trên managed node.

Tương tự, module cloud như `amazon.aws.ec2_instance_info` thường được dùng với `hosts: localhost` / `connection: local` và yêu cầu SDK Python của controller, trong khi các module cấu hình Linux thường cần Python trên managed node.

### 3.2. Hợp đồng đầu ra của module

Khi viết module riêng:

- Dùng `argument_spec` để khai báo đầu vào, kiểu, bắt buộc, mặc định và ràng buộc.
- Trả `changed: true` **khi đã thay trạng thái thật**, hoặc dự đoán thay đổi trong check mode theo hợp đồng module.
- Dùng `fail_json` khi có lỗi có thể giải thích và `exit_json` khi hoàn tất.
- Tôn trọng `check_mode` với module có khả năng mô phỏng; hỗ trợ `diff` khi phù hợp.
- Không xuất password, access key, private key hoặc toàn bộ response nhạy cảm.
- Có test về idempotence: converge lần đầu có thể changed; lần sau với cùng trạng thái phải ổn định.
- Tài liệu hóa interface, result keys và ví dụ.

**Không giải quyết lỗi idempotence bằng cách ép mọi task `changed_when: false`**. Điều đó chỉ che báo cáo, không sửa việc hệ thống bị ghi đè ở mỗi lần chạy.

### 3.3. Mẫu custom module chỉ đọc

Giả sử collection nội bộ có FQCN `acme.platform.marker_info`, dùng để lấy metadata một đường dẫn mà không đọc nội dung file.

~~~python
# plugins/modules/marker_info.py
#!/usr/bin/python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
module: marker_info
short_description: Read file metadata without changing it
options:
  path:
    description: Path to inspect on the selected node
    type: path
    required: true
'''

EXAMPLES = r'''
- name: Inspect a marker
  acme.platform.marker_info:
    path: /etc/ssh/sshd_config
'''

RETURN = r'''
exists:
  description: Whether a file-system entry exists
  type: bool
  returned: always
is_regular:
  description: Whether the entry is a regular file
  type: bool
  returned: always
size:
  description: Size in bytes, or null if absent
  type: int
  returned: always
'''

import os
import stat
from ansible.module_utils.basic import AnsibleModule


def main():
    module = AnsibleModule(
        argument_spec={
            "path": {"type": "path", "required": True},
        },
        supports_check_mode=True,
    )
    path = module.params["path"]
    try:
        details = os.stat(path)
    except FileNotFoundError:
        module.exit_json(
            changed=False, exists=False, is_regular=False, size=None
        )
    except OSError as exc:
        module.fail_json(
            msg="Cannot inspect path: {0}".format(exc.strerror)
        )

    module.exit_json(
        changed=False,
        exists=True,
        is_regular=stat.S_ISREG(details.st_mode),
        size=details.st_size,
    )


if __name__ == "__main__":
    main()
~~~

Mã trên là **ví dụ tự chứa để học interface module**, giả định target dùng Python 3 tương thích với bản Ansible. `os.stat` chạy ở nơi module được thực thi (thường máy đích), theo quyền tài khoản Ansible/become. Nó **không đọc nội dung** file; tuy nhiên metadata như path và size vẫn có thể được phân loại nội bộ.

Để trở thành plugin phát hành production cần thêm integration/unit tests, xử lý edge case (symlink, permissions, file biến mất), tài liệu hóa behavior và kiểm thử trên hệ điều hành hỗ trợ.

### 3.4. Dùng module có sẵn trước khi viết mới

Nếu yêu cầu chỉ là đọc metadata file, `ansible.builtin.stat` đã đáp ứng; custom `marker_info` trong bài chủ yếu minh họa cơ chế. Trong dự án thật, **tránh nhân bản chức năng module chuẩn**. Chỉ tạo custom module khi có business rule/API hoặc kiểu tài nguyên riêng mà module hiện có không đáp ứng.

## 4. Action plugin: xử lý phía controller và phối hợp với module

**Action plugin chạy ở controller/EE**, thường để xử lý tiền điều kiện, chuẩn hóa arguments, render, truyền dữ liệu hoặc gọi module trên target. Đối với phần lớn module không có action plugin chuyên biệt, Ansible dùng action plugin chuẩn (`normal`) để điều phối việc gọi module.

Ví dụ quen thuộc là `ansible.builtin.template`: công việc render Jinja2 được xử lý ở controller, sau đó nội dung được chuyển đến managed node thông qua cơ chế module/copy liên quan. Vì vậy “module” và “action” **không nhất thiết là hai dòng YAML phải viết riêng**.

~~~yaml
- name: Render cấu hình ứng dụng từ Jinja2
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
    owner: root
    group: root
    mode: "0644"
~~~

Người viết playbook gọi **một FQCN**. Nếu có action plugin tương ứng, Ansible tự chọn khi thực thi task. Người dùng thông thường không cần khai báo thêm một task gọi action plugin bằng tên khác.

### 4.1. Module và action có thể dùng cùng tên

Trong custom collection:

~~~text
ansible_collections/
└── acme/
    └── platform/
        └── plugins/
            ├── modules/
            │   └── marker_info.py
            └── action/
                └── marker_info.py
~~~

Cùng basename `marker_info.py` chỉ **một module** với **action plugin tương ứng**. Khi task gọi `acme.platform.marker_info`, action plugin được Ansible chọn để chuẩn bị task và có thể gọi module qua `_execute_module`.

### 4.2. Skeleton action plugin

~~~python
# plugins/action/marker_info.py
from ansible.plugins.action import ActionBase


class ActionModule(ActionBase):
    def run(self, tmp=None, task_vars=None):
        task_vars = task_vars or {}
        result = super().run(tmp, task_vars)
        args = dict(self._task.args)

        # Kiểm tra argument tại controller trước khi chạy module.
        if not args.get("path"):
            result.update(
                failed=True,
                msg="The 'path' argument is required",
            )
            return result

        # Chỉ chuẩn bị/điều phối ở controller; metadata của
        # file trên target sẽ được chính module xử lý.
        module_result = self._execute_module(
            module_name="acme.platform.marker_info",
            module_args=args,
            task_vars=task_vars,
            tmp=tmp,
        )
        result.update(module_result)
        return result
~~~

Trong ví dụ:

1. `ActionModule` kế thừa `ActionBase`, có quyền truy cập task context tại controller.
2. Action kiểm tra argument `path` và trả lỗi sớm nếu thiếu.
3. `_execute_module` kích hoạt **module tương ứng** thông qua connection của task, nơi target được chọn.
4. Module trả kết quả `exists`, `is_regular`, `size` và `changed: false`; action trả lại result để Ansible đưa đến callback.

**Chú ý:** đoạn này không nhằm thay thế phần validate của `AnsibleModule.argument_spec` trên target; cả hai có thể kiểm tra tại lớp tương ứng. Với logic đơn giản như `path required`, **viết custom action plugin là không cần thiết trong production** — nó chỉ giúp người học nhìn rõ ranh giới.

### 4.3. Những điều không nên đặt trong action

- Không thực hiện thay đổi remote filesystem trực tiếp bằng Python ở controller khi ý định là thay file trên managed node.
- Không đọc file `/etc/...` trên controller rồi tưởng rằng đó là file của target.
- Không in token/credential trong log để “gỡ lỗi”; action có thể thấy task arguments nhạy cảm.
- Không tự động coi action đã hỗ trợ check mode/idempotence chỉ vì nó gọi module.
- Không dùng action plugin cho công thức biến đổi Jinja2 đơn giản; chọn filter.

Action plugin có thể quản lý truyền file hoặc logic controller phức tạp, nhưng phải tuân thủ context/connection/check mode của Ansible. Cần kiểm thử cả môi trường execution environment và connection plugin thật được dùng.

## 5. Lookup plugin: tìm dữ liệu từ nguồn ngoài khi templating

**Lookup** là điểm mở rộng cho việc **truy vấn dữ liệu tại controller khi một biểu thức được đánh giá**: file trong project, biến môi trường, key/value store, secret manager hoặc nguồn API được plugin hỗ trợ.

Ví dụ dùng lookup có sẵn:

~~~yaml
- name: Ví dụ đọc cấu hình local của controller
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_env: "{{ lookup('ansible.builtin.env', 'APP_ENV', default='lab') }}"

  tasks:
    - name: Hiển thị biến môi trường không nhạy cảm
      ansible.builtin.debug:
        msg: "Environment: {{ app_env }}"
~~~

`APP_ENV` được đọc từ **môi trường tiến trình controller/EE**, không phải biến môi trường của remote host. Trong AWX, môi trường bên trong execution environment có thể khác laptop; không dựa vào `lookup('env', 'HOME')` để lấy home của managed node.

**Bảo mật:** không in giá trị từ lookup nếu đó là token hoặc password. Với secret, dùng lookup được nhà cung cấp hỗ trợ, quyền tối thiểu, chính sách cache và `no_log` ở task tiêu thụ bí mật. Không giả định lookup luôn tự che giá trị.

### 5.1. `lookup()` khác `query()`

`lookup()` thường trả về chuỗi trong trường hợp đơn giản. Với lookup có nhiều kết quả, `lookup` mặc định có thể ghép giá trị; `query()` được thiết kế **trả về list**, thuận tiện cho `loop`.

~~~yaml
- name: Lấy danh sách file ở controller qua lookup
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Hiển thị tên file cấu hình được tìm thấy
      ansible.builtin.debug:
        msg: "File: {{ item }}"
      loop: "{{ query('ansible.builtin.fileglob', 'files/*.conf') }}"
~~~

`fileglob` ở đây tìm file **trong đường dẫn tìm kiếm của controller/project**, không phải glob trên managed node. Nếu muốn tìm file ở host remote, dùng module phù hợp, ví dụ `ansible.builtin.find`, thay vì lookup `fileglob`.

Một lựa chọn tương đương cho list là:

~~~yaml
loop: "{{ lookup('ansible.builtin.fileglob', 'files/*.conf', wantlist=True) }}"
~~~

Không cần dùng `with_...` cũ khi `loop` + `query` biểu đạt yêu cầu rõ hơn.

### 5.2. Lookup và filter có thể dùng chung

~~~yaml
vars:
  raw_environment: "{{ lookup('ansible.builtin.env', 'APP_ENV', default='lab') }}"
  normalized_environment: "{{ raw_environment | lower | trim }}"
~~~

Lookup **lấy dữ liệu** từ nguồn ngoài; các filter `lower` và `trim` **biến đổi giá trị đã lấy**. Hai hành động được đánh giá tại controller và có thể xuất hiện trong cùng một biểu thức.

### 5.3. Giới hạn và lỗi thường gặp với lookup

- Lookup có thể chạy **khi biến/template được đánh giá**, không nhất thiết đúng lúc file YAML được parse.
- Lookup trả danh sách hoặc chuỗi theo contract riêng; trước khi dùng làm `loop` hãy ưu tiên `query`.
- Nếu lookup gọi API/secret manager, mỗi lần evaluate có thể phát sinh request/chi phí; nên xét cache, retry, rate limit và thời điểm đánh giá.
- Dữ liệu bên ngoài có thể không tin cậy; không tự đánh giá chuỗi lookup như template tùy ý. Ansible có cơ chế xử lý giá trị lookup unsafe và các tùy chọn liên quan.
- Nếu lookup cần authentication, credential phải có tại **controller/EE**, không tự có trên managed node.

Một lookup tùy biến thường đặt ở `plugins/lookup/<name>.py` và kế thừa `LookupBase`. Tuy nhiên trước khi tự viết, nên tìm plugin có sẵn từ `ansible.builtin` hoặc collection tin cậy.

## 6. Filter plugin: biến đổi giá trị Jinja2 mà không tự quản lý host

**Filter** nhận một giá trị, áp dụng phép biến đổi và trả một giá trị khác trong expression Jinja2. Trong mô hình tốt, filter càng **thuần (pure)** càng dễ kiểm thử: cùng đầu vào cho cùng đầu ra, không tạo file, không gọi API để thay đổi trạng thái.

Ví dụ dùng filter có sẵn:

~~~yaml
vars:
  app_name: "  Payment_API  "
  app_slug: "{{ app_name | trim | lower | regex_replace('[^a-z0-9]+', '-') }}"
~~~

Kết quả `app_slug` dự kiến là `payment-api`. Không cần custom module để xử lý một chuỗi trong `vars` hoặc `template`.

### 6.1. Tạo custom filter với quy tắc nghiệp vụ

Giả sử tổ chức muốn chuẩn hóa tên môi trường, chỉ cho các giá trị `lab`, `dev`, `staging` và `prod`. Bộ lọc riêng có thể kiểm tra allowlist chặt chẽ:

~~~python
# plugins/filter/environments.py
from ansible.errors import AnsibleFilterError


def normalize_environment(value):
    if not isinstance(value, str):
        raise AnsibleFilterError(
            "Environment must be a string"
        )

    aliases = {
        "lab": "lab",
        "dev": "development",
        "development": "development",
        "stage": "staging",
        "staging": "staging",
        "prod": "production",
        "production": "production",
    }
    key = value.strip().lower()
    if key not in aliases:
        raise AnsibleFilterError(
            "Environment value is not permitted"
        )
    return aliases[key]


class FilterModule:
    def filters(self):
        return {
            "normalize_environment": normalize_environment,
        }
~~~

Khai báo trong collection `acme.platform`, dùng FQCN filter:

~~~yaml
- name: Chuẩn hóa đầu vào theo hợp đồng của nhóm
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    requested_environment: dev
    normalized_environment: >-
      {{ requested_environment | acme.platform.normalize_environment }}

  tasks:
    - name: Kiểm tra kết quả filter
      ansible.builtin.assert:
        that:
          - normalized_environment == 'development'
~~~

**Ưu điểm:** khi người vận hành nhập `PROD`, filter trả `production`; khi nhập `pord`, filter báo lỗi sớm thay vì âm thầm chọn môi trường không xác định. Đối với kiểm soát triển khai thật, vẫn cần **RBAC và kiểm tra inventory/IAM**; filter chỉ validate chuỗi chứ không cấp quyền.

### 6.2. Filter khác lookup và action ra sao?

| Yêu cầu | Dùng | Lý do |
|---|---|---|
| Đọc `APP_ENV` từ environment controller | Lookup `env` | Truy vấn nguồn ngoài |
| Biến `" Dev "` thành `"development"` | Filter | Biến đổi giá trị có sẵn |
| Đọc danh sách file local từ thư mục project | Lookup `fileglob` | Nguồn filesystem controller |
| Kiểm tra metadata file **trên remote host** | Module `stat` | Cần module chạy tại host |
| Render template và chuyển tới remote host | Action + module `template` | Điều phối controller và sửa trạng thái |
| Ghi kết quả cuối Job ra hệ thống quan sát | Callback | Bắt event Job |

Một filter **không nên** tự SSH sang máy đích hoặc ghi file trên controller. Nếu cần side effect, dùng task/module và diễn đạt idempotence, check mode, quyền, log rõ ràng.

### 6.3. Test filter đơn lẻ

Với project có Ansible và collection đúng version, một playbook `assert` có thể kiểm tra nhiều giá trị:

~~~yaml
- name: Test filter bằng dữ liệu giả
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Phải chuẩn hóa đúng các alias hợp lệ
      ansible.builtin.assert:
        that:
          - "' dev ' | acme.platform.normalize_environment == 'development'"
          - "'PROD' | acme.platform.normalize_environment == 'production'"
          - "'lab' | acme.platform.normalize_environment == 'lab'"
~~~

Đoạn này là ví dụ cấu trúc test, không thay thế Python unit tests và các case không hợp lệ. Khi phát hành filter cho nhiều team, cần test thêm `None`, number, whitespace, key không có trong allowlist và tương thích version Ansible/Jinja2.

## 7. Callback plugin: quan sát sự kiện mà không sửa task

Callback plugin nhận thông báo từ Ansible khi play bắt đầu/kết thúc, task thành công/thất bại, host không thể truy cập và khi có thống kê tổng hợp. Callback có thể:

- Định dạng stdout của `ansible-playbook`.
- Tổng hợp recap, thời gian hoặc số host.
- Gửi notification/metrics tới hệ thống giám sát đã được cho phép.
- Ghi Job events phục vụ chẩn đoán và kiểm toán.

Khác với module, callback **không được gọi như một task riêng trong playbook**. Nó được bật ở controller/EE và chạy theo **sự kiện** của quá trình thực thi.

### 7.1. Ba loại callback thường gặp

| Loại | Chức năng | Lưu ý |
|---|---|---|
| **stdout** | Trình bày output chính trên console | Chỉ có một stdout callback chính tại một thời điểm |
| **aggregate** | Bổ sung thống kê hoặc thông tin cạnh stdout callback | Tránh in dữ liệu task chưa phân loại |
| **notification** | Thông báo/gửi sự kiện đến hệ thống ngoài | Phải có TLS, authentication, allowlist và retention |

Đừng viết callback chỉ để in `_result` thô của mọi task. Kết quả có thể chứa token, nội dung secret template, HTTP response hoặc dữ liệu đã `register`. Các phiên bản Ansible có thêm secret masking nhưng **không nên xem đó là ranh giới bảo mật tuyệt đối** cho callback tùy biến.

### 7.2. Custom callback chỉ in thống kê an toàn

Ví dụ callback aggregate trong `acme.platform`:

~~~python
# plugins/callback/safe_summary.py
from ansible.plugins.callback import CallbackBase


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "safe_summary"

    def v2_playbook_on_stats(self, stats):
        # Chỉ tổng hợp các bộ đếm; không dump raw results.
        for host in sorted(stats.processed):
            item = stats.summarize(host)
            self._display.display(
                "{0}: ok={1} changed={2} failed={3} unreachable={4}".format(
                    host,
                    item["ok"],
                    item["changed"],
                    item["failures"],
                    item["unreachable"],
                )
            )
~~~

Callback này không gọi module và không thay trạng thái host. Nó chỉ quan sát kết quả cuối cùng. **Hostname cũng có thể là dữ liệu nội bộ**, nên vẫn cần giới hạn quyền xem stdout/log trong CI/AWX.

Bật callback ở controller (sau khi collection đã được cài):

~~~ini
# ansible.cfg
[defaults]
stdout_callback = default
callbacks_enabled = acme.platform.safe_summary
~~~

**Không nhầm** `stdout_callback` với `callbacks_enabled`. Trường đầu chọn callback stdout chính, trường sau bật callback bổ sung. Với AWX/Automation Controller, job runner có callback/format event riêng; phải kiểm tra chính sách của controller trước khi thay đổi callback để không làm hỏng việc thu Job Events.

### 7.3. Callback không thay thế verify task

Nếu cuối play có `failed=0`, callback chỉ phản ánh **những gì Ansible đã báo**. Nó không chứng minh file thực sự đúng nội dung, service khỏe hay tác vụ business đạt yêu cầu.

Để xác minh trạng thái, dùng module `stat`, `service_facts`, `uri`, `assert` hoặc test độc lập. Callback phù hợp để tổng hợp kết quả, **không nên quyết định desired state bằng cách âm thầm thay đổi host**.

## 8. Đặt mã trong collection và gọi bằng FQCN

Một bộ mở rộng nội bộ nên được đóng gói trong collection thay vì copy tùy tiện giữa nhiều playbook:

~~~text
ansible_collections/
└── acme/
    └── platform/
        ├── galaxy.yml
        ├── plugins/
        │   ├── modules/
        │   │   └── marker_info.py
        │   ├── action/
        │   │   └── marker_info.py
        │   ├── lookup/
        │   │   └── project_setting.py
        │   ├── filter/
        │   │   └── environments.py
        │   ├── callback/
        │   │   └── safe_summary.py
        │   └── module_utils/
        │       └── validation.py
        ├── tests/
        └── README.md
~~~

`project_setting.py` chỉ là vị trí **đề xuất** nếu nhóm thực sự cần một lookup tự viết; bài học không triển khai file đó. `module_utils` chứa thư viện dùng chung cho các module, **không phải một task loại thứ sáu**. Cần quản lý API và compatibility của mã dùng chung nếu nhiều module phụ thuộc.

### 8.1. FQCN khác nhau theo loại plugin

| Thành phần | Cách tham chiếu |
|---|---|
| Module | `acme.platform.marker_info:` trong task |
| Action plugin đi cùng module | Tự động chọn khi module `acme.platform.marker_info` được gọi |
| Lookup | `lookup('acme.platform.project_setting', 'key')` nếu có plugin đó |
| Filter | `value | acme.platform.normalize_environment` |
| Callback | `callbacks_enabled = acme.platform.safe_summary` |
| Role | `ansible.builtin.include_role: { name: acme.platform.role_name }` nếu collection có role đó |

Đối với lookup, **ưu tiên FQCN** để Ansible tìm đúng plugin; `collections:` ở playbook không thay thế được yêu cầu chỉ rõ FQCN cho mọi lookup trong collection. Với filter, FQCN cũng giảm rủi ro trùng tên và giúp đọc code rõ ràng.

### 8.2. Plugin cục bộ và plugin trong collection

Ansible cũng có thể nạp custom plugin từ các thư mục `library/`, `action_plugins/`, `lookup_plugins/`, `filter_plugins/`, `callback_plugins/` gần playbook hoặc role, theo cơ chế tìm kiếm của từng plugin.

Cách này phù hợp thử nghiệm nhỏ; khi cần dùng chung nhiều repository và CI:

- Chuyển vào collection có `galaxy.yml` và version rõ.
- Kiểm tra loader/search path và tránh trùng tên với plugin chuẩn.
- Dùng FQCN trong playbook để minh bạch nguồn.
- Khai báo version collection ở `requirements.yml`.
- Đóng gói collection cùng Python/system dependencies trong EE đã kiểm thử.
- Ghi release notes khi đổi result fields, option names hoặc behavior.

## 9. Một ví dụ xuyên suốt: lookup → filter → action → module → callback

Giả sử Ansible controller cần kiểm tra sự tồn tại của file `/etc/ssh/sshd_config` trên máy Linux lab và xuất báo cáo cuối Job. Môi trường được chọn bằng biến môi trường `APP_ENV` trong EE; giá trị được chuẩn hóa bằng filter.

### 9.1. Inventory lab

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab-app-01.example.net:
          ansible_user: automation
~~~

Hostname và user là ví dụ. SSH credentials phải được cấp qua nguồn được phép; không đưa private key hoặc password vào YAML. Bài thực hành yêu cầu một host đã cho phép chạy kiểm tra.

### 9.2. Playbook kết hợp

~~~yaml
# playbooks/check-marker.yml
---
- name: Kiểm tra cấu hình host Linux
  hosts: lab_linux
  gather_facts: false

  vars:
    env_from_controller: >-
      {{ lookup('ansible.builtin.env', 'APP_ENV', default='lab') }}
    normalized_env: >-
      {{ env_from_controller | acme.platform.normalize_environment }}

  tasks:
    - name: Kiểm tra chỉ chạy ở môi trường lab
      ansible.builtin.assert:
        that:
          - normalized_env == 'lab'
        fail_msg: "Playbook kiểm tra này chỉ được phép chạy trong lab."

    - name: Đọc metadata file trên managed node
      acme.platform.marker_info:
        path: /etc/ssh/sshd_config
      register: marker_result

    - name: Xác minh file mục tiêu tồn tại
      ansible.builtin.assert:
        that:
          - marker_result.exists
          - marker_result.is_regular

    - name: In kết quả kiểm tra không chứa nội dung file
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Environment: {{ normalized_env }}"
          - "File exists: {{ marker_result.exists }}"
~~~

Trong một lần chạy này:

1. **Lookup `ansible.builtin.env`** lấy `APP_ENV` từ process của controller/EE.
2. **Filter `acme.platform.normalize_environment`** đổi tên môi trường theo allowlist.
3. **Action plugin `acme.platform.marker_info`** nhận task, kiểm tra argument và gọi module.
4. **Module `acme.platform.marker_info`** chạy trên Linux target qua connection, đọc metadata và trả result.
5. **Callback `acme.platform.safe_summary`** nhận thống kê Job ở cuối và xuất các bộ đếm.

Bài dùng `APP_ENV=lab` để kiểm tra lab; nếu `APP_ENV=prod`, filter trả `production`, assertion **phải chặn play trước khi đọc metadata**. Đây chỉ là một guardrail ở playbook, không thay thế kiểm soát inventory, RBAC hoặc credential.

### 9.3. Lệnh kiểm tra có phạm vi

~~~bash
# Xác minh collection đã cài ở controller/EE
ansible-galaxy collection list
ansible-doc -t module acme.platform.marker_info

# Kiểm tra cú pháp và host được chọn trước
ansible-playbook \
  -i inventory/hosts.yml playbooks/check-marker.yml \
  --syntax-check

ansible-playbook \
  -i inventory/hosts.yml playbooks/check-marker.yml \
  --list-hosts

# Chỉ chạy khi đã có collection, SSH hợp lệ và APP_ENV=lab.
APP_ENV=lab ansible-playbook \
  -i inventory/hosts.yml playbooks/check-marker.yml \
  --limit lab-app-01.example.net
~~~

Không coi phần trên là command đã được thực thi trong bài học. Nếu collection chỉ nằm trong repository ở dạng source, cần bảo đảm Ansible biết collection path hoặc cài collection vào EE; `ansible-galaxy collection list` trên laptop **không chứng minh** AWX/CI dùng cùng phiên bản.

## 10. Mối quan hệ với connection, inventory và execution environment

Khi mở rộng Ansible, một lỗi phổ biến là cài thư viện ở **sai nơi**.

| Thành phần | Phụ thuộc cần ở đâu? | Ví dụ |
|---|---|---|
| Module chạy trên Linux managed node | Python/thư viện remote cho module đó | `marker_info` cần Python 3 trên máy đích |
| Action plugin | Controller/EE | `ActionBase` và thư viện Python dùng trong action |
| Lookup plugin | Controller/EE | SDK client/secret manager và network access từ EE |
| Filter plugin | Controller/EE | Thư viện Python cho phép biến đổi dữ liệu |
| Callback plugin | Controller/EE | SDK gửi metrics/notification nếu có |
| Inventory plugin động | Controller/EE | Cloud API SDK và IAM đọc inventory |
| WinRM connection | Controller/EE + Windows endpoint | `pywinrm` ở EE; WinRM/PowerShell trên Windows |

Các thành phần plugin đều nằm trong collection, nhưng **môi trường thực thi và quyền truy cập có thể khác nhau**. Với EE, phải đóng gói đúng bộ Ansible, collection và Python/system dependencies, khóa phiên bản, rồi chạy test bên trong image trước khi phát hành.

### 10.1. Đừng nhầm filter với bước triển khai

Ví dụ `{{ app_name | lower }}` chạy khi Jinja2 được đánh giá. Nó không tự “deploy” gì lên host. Chỉ khi task như `ansible.builtin.template` hoặc `ansible.builtin.copy` dùng giá trị ấy, module/action tương ứng mới có thể thay file trên target.

### 10.2. Đừng nhầm lookup với task dùng module cloud

Một lookup secret-manager có thể đọc token từ API tại controller. Một module cloud như `amazon.aws.ec2_instance_info` cũng có thể gọi API ở localhost, nhưng đó là **task module** với result/changed/failure semantics và khả năng dùng `register`. Chọn điểm mở rộng phù hợp với ngữ nghĩa:

- **Cần giá trị để template hoặc biến:** lookup.
- **Cần một bước tác vụ, logging rõ và kiểm chứng/trả result:** module.
- **Cần biến đổi giá trị đã có:** filter.

## 11. Bảo mật: mỗi điểm mở rộng tạo một đường xử lý dữ liệu

### 11.1. Ranh giới bảo mật theo thành phần

| Loại plugin | Nguy cơ đặc trưng | Biện pháp chính |
|---|---|---|
| Module | Arguments/result hoặc lệnh remote chứa secret | Argument spec `no_log`, task `no_log: true`, hạn chế file/command logs |
| Action plugin | Thấy task args và vars trên controller | Không debug raw args; chỉ xử lý dữ liệu cần thiết |
| Lookup | Trả credential từ secret store | Không in lookup result; truy cập nguồn qua IAM tối thiểu |
| Filter | Biến secret thành chuỗi mới có thể lộ | Không log input/output nhạy cảm; hạn chế side effect |
| Callback | Gửi raw result và task event ra hệ thống ngoài | Allowlist fields; review plugin, TLS, RBAC và retention |

Ansible Vault mã hóa dữ liệu khi lưu trữ. Khi playbook chạy, một lookup có thể trả secret, filter có thể biến đổi secret và module có thể nhận nó. **Mã hóa Vault không tự ngăn callback hoặc `debug` in giá trị đã giải mã**.

### 11.2. Bảo vệ module có arguments nhạy cảm

Ví dụ task gọi API:

~~~yaml
- name: Gọi API bằng credential do controller cấp
  ansible.builtin.uri:
    url: https://api.example.invalid/v1/status
    headers:
      Authorization: "Bearer {{ api_token }}"
    method: GET
    return_content: false
  delegate_to: localhost
  register: api_result
  no_log: true
~~~

`no_log: true` ở task hạn chế hiển thị task result nhưng không xóa nội dung `register`. Đừng thêm một task `debug: var=api_result` hoặc callback tùy chỉnh in nguyên result. Với `template` chứa bí mật nên cân nhắc `diff: false` bên cạnh `no_log`, đồng thời đặt ACL/file mode đúng trên target.

### 11.3. Custom callback không nên tự xử lý mật khẩu

Callback đơn giản ở mục 7 chỉ dùng các bộ đếm `ok/changed/failed/unreachable`. Nếu muốn gửi events ra ngoài:

- Không gửi `task_result._result` thô.
- Không in giá trị biến hoặc task arguments chưa được phân loại.
- Không đưa token vào URL query, task name hay callback payload.
- Đọc tài liệu secret masking của **đúng bản ansible-core**; không giả định masking luôn bao phủ biến thể encode hoặc external logging.
- Đặt TLS và credential theo quyền tối thiểu, lưu log có retention và giới hạn người xem.

Một callback không phải nơi thích hợp để thực hiện thay đổi hạ tầng “âm thầm” sau khi task thành công. Những thay đổi đó phải được biểu diễn bằng task/module có review và theo dõi `changed`.

## 12. Kiểm thử từng loại plugin thay vì chỉ chạy playbook lớn

**Kiểm thử không chỉ là “mã Python import được”.** Mỗi loại cần xác minh hợp đồng riêng.

| Thành phần | Unit test | Integration test | Đặc điểm cần xác nhận |
|---|---|---|---|
| Module | Parse input, `exit_json`/`fail_json` | Chạy trên target giả/lab | `changed`, check mode, permission, error |
| Action | Validate args, phối hợp `_execute_module` | Chạy task dùng FQCN | Chạy đúng controller/target, xử lý result |
| Lookup | Đầu vào và dữ liệu nguồn giả | Templating bằng `lookup`/`query` | Chuỗi/list, thiếu dữ liệu, retry, bí mật |
| Filter | Hàm pure, edge cases, type errors | Jinja2 expression và `assert` | Đầu vào/đầu ra nhất quán |
| Callback | Event hooks với kết quả giả | Chạy playbook và kiểm tra event/summary | Không lộ secret, chỉ đúng fields, không gây side effect |

### 12.1. Kiểm tra FQCN và loader

~~~bash
ansible --version
ansible-galaxy collection list

# Module tự viết hoặc module chuẩn:
ansible-doc -t module acme.platform.marker_info

# Lookup và callback có tài liệu plugin:
ansible-doc -t lookup ansible.builtin.env
ansible-doc -t callback ansible.builtin.default

# Liệt kê plugin của loại tương ứng
ansible-doc -t lookup -l
ansible-doc -t filter -l
ansible-doc -t callback -l
~~~

**Không có một lệnh `ansible-doc -t action -l` chuẩn để liệt kê trực tiếp action plugins như module**; thông tin action đi cùng thường thể hiện qua tài liệu module tương ứng. Khi plugin chưa được package/cài hoặc thiếu metadata documentation, `ansible-doc` có thể không hiển thị như kỳ vọng dù source file tồn tại.

### 12.2. Kiểm tra module/idempotence

Module `marker_info` là read-only: chạy lặp với input không đổi phải trả `changed: false`. Đối với module **thực sự cấu hình** tài nguyên, cần kiểm tra ít nhất:

1. Lần đầu áp dụng desired state, có thể changed.
2. Lần hai với cùng input/trạng thái, phải ổn định.
3. Khi có drift, module phải sửa đúng và báo changed.
4. Trong `--check`, module chỉ dự đoán thay đổi nếu hỗ trợ.
5. Lỗi permission và input invalid phải báo thất bại có kiểm soát, không để lộ secret.

Molecule hữu ích để test role/collection module trong lab. Với action/filter/lookup/callback, có thể bổ sung unit tests bằng mock để tránh gọi API/secret manager thật.

### 12.3. Kiểm tra output của callback

Dùng một callback mẫu chỉ đếm `ok/changed/failed/unreachable`, chạy trên localhost hoặc host lab với dữ liệu giả. Xác minh nó không in raw result, `hostvars` hoặc task arguments.

Một bài test bảo mật giá trị là tạo **token giả** rồi quét stdout/CI logs/callback sink. Không dùng credential thật để thử cơ chế che dữ liệu. `no_log` không thay thế bảo vệ fact cache, file tạm hoặc logs ở managed node.

## 13. Xử lý lỗi mở rộng Ansible theo từng lớp

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| `couldn't resolve module/action` | FQCN sai, collection không nằm trong search path | Kiểm tra `ansible-galaxy collection list` và EE thực tế |
| Module báo `No module named ...` | Python dependency thiếu nơi module chạy | Phân biệt controller/EE với managed node |
| Action có mặt nhưng không chạy | Tên action không khớp module, loader/path/version sai | Kiểm tra basename, FQCN, action plugin path |
| Action lỗi `_execute_module` | Module name sai hoặc module args/connection không hợp lệ | Kiểm tra module FQCN và task vars/connection |
| Lookup đọc sai file | File ở controller nhưng người viết tưởng là remote | Xem controller/project search path |
| `loop` chạy theo từng ký tự/chuỗi | Lookup trả string thay vì list | Dùng `query` hoặc `wantlist=True` |
| Filter không tìm thấy | Chưa cài collection, plugin path sai hoặc tên filter sai | Kiểm tra FQCN và `FilterModule.filters()` |
| Filter xử lý `None` không đúng | Không validate kiểu hoặc thiếu mặc định | Thêm type check, test trường hợp thiếu |
| Callback không xuất thống kê | Chưa bật, không load từ EE hoặc cấu hình sai | Xem `callbacks_enabled` và callback type |
| Callback làm trùng output | Dùng stdout và aggregate không đúng hoặc bật nhiều plugin | Giữ một stdout callback chính, review hooks |
| Log vô tình có mật khẩu | Debug raw args/result hoặc callback bên thứ ba | `no_log`, output allowlist, review callback/CI |
| Lần chạy lại vẫn changed | Module/role chưa idempotent | Đọc task result, so sánh desired state, Molecule |
| Trên laptop đúng nhưng AWX sai | EE/collection/runtime/credential khác | Đối chiếu EE digest, SCM revision và Job config |

### 13.1. Trình tự chẩn đoán đề xuất

~~~text
1. Kiểm tra FQCN, collection path và version.
2. Phân loại: task module hay biểu thức lookup/filter hay callback event?
3. Xác định mã chạy ở controller/EE hay managed node.
4. Kiểm tra Python/system SDK đúng phía thực thi.
5. Kiểm tra input, quyền, inventory và thời điểm biểu thức được đánh giá.
6. Thu output ở mức vừa đủ; bảo vệ secret/no_log.
7. Thử trên localhost/lab/canary; kiểm tra changed, result và callback.
8. Đưa test vào CI và chỉ nâng version collection sau review.
~~~

Không vội viết custom plugin chỉ vì một built-in module có tham số chưa rõ. Trước hết đọc tài liệu FQCN của phiên bản đang dùng để xem module hiện có có đáp ứng không.

## 14. Bài tập thực hành: chọn đúng điểm mở rộng

**Tình huống:** Đội Platform đang xây một collection nội bộ để quản lý Linux, lấy dữ liệu từ CI và chuẩn hóa nhãn môi trường. Đội muốn biết liệu từng chức năng nên được viết thành module, action, lookup, filter hay callback.

### Phần A — Nhận diện loại plugin

Với mỗi yêu cầu, chọn loại phù hợp và giải thích nơi chạy:

1. Đọc size và trạng thái tồn tại của `/etc/ssh/sshd_config` trên Linux host.
2. Chuẩn hóa `" PROD "` thành `"production"` khi render cấu hình.
3. Lấy `APP_ENV` từ environment của container EE.
4. Kiểm tra argument trên controller trước khi gửi module sang host đích.
5. Ghi tóm tắt số host `failed/unreachable` sau Job.
6. Tìm danh sách file `files/*.conf` trong repository.
7. Thay nội dung `/etc/demo-app/app.conf` nếu sai so với desired state.
8. Gửi thông báo một đợt deployment có phê duyệt: cân nhắc task `uri` riêng hay callback, và giải thích ranh giới side effect.

### Phần B — Thực hành mã nguồn

1. Tạo skeleton collection `acme.platform` trong môi trường thử với thư mục plugin đúng loại.
2. Tạo module `marker_info.py` và action plugin cùng basename. Kiểm tra action gọi module thay vì trực tiếp kiểm tra file controller.
3. Tạo filter `normalize_environment` nhận một chuỗi, validate allowlist và trả giá trị chuẩn.
4. Dùng `lookup('ansible.builtin.env', 'APP_ENV', default='lab')` để đọc môi trường controller.
5. Viết playbook trong mục 9 và chạy `--syntax-check`/`--list-hosts`.
6. Chạy trên một máy Linux lab có quyền SSH phù hợp, kiểm tra output không có nội dung file.
7. Thêm custom callback `safe_summary`, bật qua `callbacks_enabled` và xem recap.
8. Thử input filter `pord` (không hợp lệ), xem lỗi validation; không âm thầm chuyển nó thành production.
9. Thử thiếu `path` ở module, quan sát lỗi có cấu trúc từ validation.
10. Xác nhận chạy lại module read-only vẫn `changed: false` và output không chứa bí mật.
11. Đóng gói collection vào EE, so sánh việc chạy trên developer và CI bằng cùng version/digest.
12. Viết thêm kiểm thử unit/integration cho plugin, sử dụng dữ liệu giả và callback allowlist.

### Phần C — Đánh giá vận hành

- Nếu lookup lấy token thật từ secret manager, các task tiêu thụ token cần `no_log` ở đâu?
- Nếu filter làm network call mỗi lần evaluate, có thể gây lỗi gì về performance/reproducibility?
- Nếu callback gửi mọi `task_result` sang chat, dữ liệu nào có thể lộ?
- Nếu custom module chạy ở managed node không có Python dependency, sửa ở EE hay node?
- Khi module, action và callback đều có logic, phần nào nên chịu trách nhiệm kết quả `changed`?
- Tại sao thêm `changed_when: false` không phải cách sửa module ghi file lặp đi lặp lại?

**Tiêu chí hoàn thành:** người học nhận diện đúng năm điểm mở rộng, giải thích nơi/thời điểm thực thi, dùng FQCN phù hợp, triển khai được ít nhất một module+action và một filter+callback tối giản, kiểm tra output an toàn và hiểu cách đóng gói vào collection/EE.

## 15. Ghi nhớ và nguồn tham khảo

**Module trả lời “task làm gì với tài nguyên?”; action plugin trả lời “controller chuẩn bị/phối hợp việc làm ấy thế nào?”; lookup trả lời “dữ liệu đầu vào lấy từ đâu?”; filter trả lời “biến đổi dữ liệu thế nào?”; callback trả lời “sự kiện và kết quả được trình bày/thu thập ra sao?”**

Sự phân biệt này giúp tự động hóa Ansible rõ trách nhiệm, dễ kiểm thử và an toàn khi chạy nhiều máy. Hãy ưu tiên module/plugin có sẵn, chọn FQCN chính xác, khóa version collections trong execution environment, tránh đưa bí mật vào output và thử nghiệm idempotence/check mode trước khi phát hành.

**Tài liệu chính thức để đối chiếu theo phiên bản Ansible đang dùng:**

- [Ansible — Introduction to modules](https://docs.ansible.com/projects/ansible/latest/module_plugin_guide/modules_intro.html): module, thực thi và result.
- [Ansible — Action plugins](https://docs.ansible.com/projects/ansible/latest/plugins/action.html): quan hệ action và module, cách loader chọn action.
- [Ansible — Lookup plugins](https://docs.ansible.com/projects/ansible/latest/plugins/lookup.html): dữ liệu controller, `lookup`, `query` và `wantlist`.
- [Ansible — Filter plugins](https://docs.ansible.com/projects/ansible/latest/plugins/filter.html): filter, cách gọi và tìm plugin.
- [Ansible — Callback plugins](https://docs.ansible.com/projects/ansible/latest/plugins/callback.html): stdout, aggregate, notification và bật plugin.
- [Ansible — Developing plugins](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_plugins.html): `ActionBase`, `_execute_module`, `FilterModule` và callback hooks.
- [Ansible — Developing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_general.html): argument spec, result, check mode, tests.

