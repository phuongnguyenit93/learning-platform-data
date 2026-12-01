# Bảo vệ tham số bí mật và tránh ghi dữ liệu nhạy cảm

## 1. Bối cảnh và mục tiêu

Khi mở rộng Ansible bằng **custom module, action plugin, lookup plugin, filter plugin hoặc callback plugin**, lập trình viên thường phải xử lý mật khẩu, API token, SSH private key, session token hay chuỗi kết nối cơ sở dữ liệu. Vấn đề không chỉ là nơi lưu bí mật trước khi chạy playbook. Một giá trị đã được giải mã còn có thể đi qua tham số module, bộ nhớ của controller, file tạm trên managed node, exception, stdout/stderr, kết quả `register`, log callback, artifact CI/CD và AWX/Automation Controller.

Ví dụ, một custom module có tham số `api_token`. Nhóm đã mã hóa token bằng Ansible Vault, nhưng khi API trả HTTP 401, code lại gọi:

```python
# KHÔNG NÊN: minh họa lỗi rò rỉ, không đưa vào module thật
module.fail_json(msg=f"API authentication failed for token={token}")
```

Lỗi này có thể đưa giá trị nhạy cảm vào kết quả task, hệ thống logging hoặc artifact. **Mã hóa bí mật khi lưu trữ không đồng nghĩa an toàn khi bí mật đang được sử dụng.**

Bài học giúp bạn:

- Đánh dấu tham số nhạy cảm trong `AnsibleModule(argument_spec=...)` bằng `no_log=True`.
- Hiểu sự khác nhau giữa **`no_log` của tham số module** và **`no_log: true` của task**.
- Thiết kế module/plugin không đưa credential vào thông báo lỗi, output, lệnh shell hoặc URL.
- Sử dụng Ansible Vault/secret manager và phân quyền filesystem phù hợp.
- Hiểu cơ chế **secret masking của `ansible-core` 2.22 trở lên** và những giới hạn trên các phiên bản cũ.
- Kiểm tra rò rỉ bằng dữ liệu giả và xây dựng quy tắc review cho Ansible roles/collections trong CI/CD.

> **Phạm vi:** Các ví dụ dùng controller Linux và custom Python module Ansible. Dịch vụ HTTPS được ghi là `api.lab.example.invalid` là **địa chỉ minh họa**, không có dịch vụ thực được cung cấp. Không thử bằng credentials production; các thao tác tạo tệp trong bài là **ví dụ để học**, không phải tệp đã được tạo trên máy của người đọc.

## 2. Tìm đúng điểm mà dữ liệu nhạy cảm có thể thoát ra

Trong Ansible, bí mật có thể chảy qua nhiều lớp:

```mermaid
flowchart TD
    A[Vault / secret manager / CI credential] --> B[Controller giải mã hoặc lấy token]
    B --> C[Task vars / lookup / action plugin]
    C --> D[Module arguments truyền tới managed node]
    D --> E[Module dùng credential để gọi API hoặc service]
    E --> F[exit_json / fail_json / stdout / stderr]
    F --> G[Callback / log_path / AWX job events]
    G --> H[CI artifacts / notifications / người xem log]
    C -. Rủi ro .-> I[debug, traceback, custom logging]
    D -. Rủi ro .-> J[Remote tmp, process argv, file và dump bộ nhớ]
    E -. Rủi ro .-> K[HTTP redirect, request tracing, response body]
```

| Bề mặt có thể lộ | Nguyên nhân thường gặp | Cách phòng vệ chính |
|---|---|---|
| Inventory/role defaults | Ghi mật khẩu thẳng vào YAML | Vault hoặc secret manager; không commit plaintext |
| `invocation.module_args` | Module có tham số token nhưng không đánh dấu nhạy cảm | `no_log=True` trên **argument spec** |
| Task result/`register` | Module trả lại token, nội dung HTTP body hoặc full exception | Trả về **chỉ dữ liệu cần thiết**; dùng `no_log: true` cho task nhạy cảm |
| `debug`/`assert` | In trực tiếp `hostvars`, biến hoặc toàn bộ kết quả | Không debug secrets; tạo thông báo kiểm tra không chứa giá trị |
| Module logging | `module.log`, `print`, Python `logging`, traceback | Không log secret; chọn thông điệp lỗi đã kiểm soát |
| CLI/process list | Token đặt trong `argv`, URL, `shell`, `curl -H ...` | Dùng API/SDK có cơ chế header riêng, hạn chế chuyển qua command line |
| File tạm/file render | Module staging, template có password, cache | Quyền user/ACL tối thiểu, `mode`, dọn tệp, không cho phép world-readable |
| Callback/AWX/CI | Callback tùy chỉnh xuất JSON thô, artifact không hạn chế | Tôn trọng redaction, giới hạn output, quyền xem và retention |
| Secret đã biến đổi | Base64, hash, URL encoding không còn trùng chuỗi gốc | Không in dữ liệu dẫn xuất; masking chuỗi gốc **không bảo đảm** bắt được dạng khác |

Chỉ một rò rỉ nhỏ cũng có thể phá hỏng toàn bộ lợi ích của Vault. Vì vậy, hãy thiết kế **đường đi của bí mật** ngay khi viết module/plugin, thay vì dựa vào việc người chạy playbook sẽ luôn bật `no_log` đúng chỗ.

## 3. Hai cấp `no_log` không được nhầm lẫn

### 3.1. `no_log=True` trong `argument_spec` của custom module

Lập trình viên module định nghĩa trường nhạy cảm như sau:

```python
from ansible.module_utils.basic import AnsibleModule

module = AnsibleModule(
    argument_spec={
        "api_token": {"type": "str", "required": True, "no_log": True},
        "api_url": {"type": "str", "required": True},
        "timeout": {"type": "int", "default": 10},
    },
    supports_check_mode=True,
)
```

`no_log=True` gắn với **giá trị của riêng tham số `api_token`**. Ansible biết đây là dữ liệu nhạy cảm khi validate arguments và bảo vệ phần dữ liệu tương ứng trong cơ chế xuất log của nó. Điều này **không** cấp quyền bảo vệ mọi chuỗi khác mà custom module tự tạo. Nếu module chủ động viết token ra `stdout`, file log riêng hoặc trường trả về chưa được bảo vệ, bạn vẫn có thể gây lộ dữ liệu.

Với tham số lồng nhau, cũng phải đánh dấu đúng **sub-option**:

```python
argument_spec = {
    "auth": {
        "type": "dict",
        "required": True,
        "options": {
            "username": {"type": "str", "required": True},
            "password": {"type": "str", "required": True, "no_log": True},
            "otp": {"type": "str", "no_log": True},
        },
    },
}
```

`username` có thể vẫn nhạy cảm trong một số môi trường; phạm vi dữ liệu nào cần bảo vệ phải được nhóm xác định theo chính sách. Không trông chờ Ansible tự suy ra rằng trường tên `token`, `secret` hoặc `key` chắc chắn phải được che.

### 3.2. `no_log: true` trong playbook

Người viết playbook có thể bảo vệ **toàn bộ kết quả của một task**:

```yaml
- name: Thực hiện yêu cầu API có xác thực
  private_api_probe:
    api_url: https://api.lab.example.invalid/health
    api_token: '{{ vault_lab_api_token }}'
  no_log: true
  register: private_probe_result
```

Ở đây `no_log: true` là keyword của task. Nó làm callback/output do Ansible quản lý **không hiển thị kết quả chi tiết** của task. Đây là lựa chọn đúng khi response hoặc failure có thể chứa bí mật ở dạng chưa nhận diện được, hoặc khi chưa thể bảo đảm mọi thư viện phụ trợ đều trả kết quả an toàn.

**Điểm rất quan trọng:** `no_log: true` trên một task **không tự bảo vệ** một task `debug` khác sau đó. Ví dụ không nên làm:

```yaml
# KHÔNG NÊN: task debug sau có thể in dữ liệu đã register
- name: In toàn bộ kết quả đã nhận
  ansible.builtin.debug:
    var: private_probe_result
```

Hãy dùng một task kiểm tra điều kiện có thông báo cố định, không chứa token, hoặc bật `no_log` trên chính task kiểm tra nếu nó có thể đi qua dữ liệu nhạy cảm.

### 3.3. Bảng quyết định

| Tình huống | Bảo vệ nên dùng |
|---|---|
| Custom module nhận password/token | Đánh dấu `no_log=True` trên tham số module |
| Task gọi API có thể trả payload nhạy cảm | `no_log: true` trên task, hạn chế các trường `exit_json` |
| Template render file chứa secret | `no_log: true`, `diff: false`, `mode` chặt và đúng owner/group |
| Lookup plugin lấy secret | Đánh dấu option `secret: true` trên `ansible-core` hỗ trợ, hoặc chủ động đăng ký secret |
| Callback tùy chỉnh gửi log ra ngoài | Không xuất nguyên payload; tuân thủ quy tắc mask và phân quyền output |
| Secret chỉ được mã hóa trong Vault | **Chưa đủ**; phải bảo vệ lúc được giải mã và dùng |
| Token đã lộ trong log | Thu hồi/xoay token, xử lý log/artifact, xác định nguyên nhân gốc |

`no_log` không phải giải pháp mã hóa bộ nhớ, ngăn process root xem dữ liệu, bảo vệ `argv` của tiến trình bên ngoài hoặc xóa mọi bản sao plaintext trên managed node. Cần phối hợp nhiều lớp kiểm soát.

## 4. Vault bảo vệ dữ liệu lúc lưu; module phải bảo vệ dữ liệu lúc dùng

Để không nhúng token vào mã, có thể tổ chức project thực hành:

```text
safe-extension-lab/
├── ansible.cfg
├── library/
│   └── private_api_probe.py          # custom module Python
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── all/
│               ├── main.yml         # dữ liệu không bí mật
│               └── vault.yml        # Ansible Vault mã hóa
└── playbooks/
    └── probe.yml
```

Inventory chỉ chạy trong controller lab:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    lab:
      hosts:
        api-probe-local:
          ansible_connection: local
```

```yaml
# inventories/lab/group_vars/all/main.yml
---
lab_api_url: https://api.lab.example.invalid/health
```

Để tạo biến bí mật, dùng Vault từ thư mục gốc project:

```bash
ansible-vault create --vault-id lab@prompt \
  inventories/lab/group_vars/all/vault.yml
```

Bên **trong editor được Vault mở**, đặt tên biến `vault_lab_api_token` với giá trị do **lab** cấp. File lưu trong Git phải ở dạng mã hóa `$ANSIBLE_VAULT;...`, không phải YAML plaintext. Đối với CI/CD, cấp Vault key hoặc token qua hệ thống quản lý secrets, không ghi vào `-e vault_lab_api_token=...`, shell history hoặc log.

```ini
# ansible.cfg
[defaults]
inventory = inventories/lab/hosts.yml
library = ./library
```

`Ansible Vault` chủ yếu bảo vệ dữ liệu **at rest**. Lúc chạy, controller có thể giải mã giá trị và gửi đến managed node hoặc plugin tương ứng. Khi `ansible_connection: local`, custom module chạy **trên controller**; khi kết nối SSH tới remote Linux, module thường chạy trên **host đích**. Quyết định chạy plugin/module ở đâu ảnh hưởng đến **ai có thể nhìn thấy secret**.

## 5. Ví dụ custom module: gọi HTTPS nhưng không trả token ra ngoài

Một module thật có thể cần dùng token để kiểm tra endpoint. Đoạn mã dưới đây là **mẫu phòng lab** cho `library/private_api_probe.py` và cố tình chỉ cho phép host minh họa `api.lab.example.invalid`. Nó chỉ thực hiện HTTP `GET` — không thay đổi cấu hình, không đọc/ghi nội dung nhạy cảm từ response và không chuyển token qua shell.

```python
#!/usr/bin/python
"""Probe a single approved HTTPS endpoint without logging credentials."""

from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import open_url


def main():
    module = AnsibleModule(
        argument_spec={
            "api_url": {"type": "str", "required": True},
            "api_token": {"type": "str", "required": True, "no_log": True},
            "timeout": {"type": "int", "default": 10},
        },
        supports_check_mode=True,
    )

    url = module.params["api_url"]
    token = module.params["api_token"]
    timeout = module.params["timeout"]

    # Lab-only allowlist: cấm userinfo, query, fragment, redirect.
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname != "api.lab.example.invalid"
        or parts.path != "/health"
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or timeout < 1
    ):
        module.fail_json(msg="Endpoint hoặc timeout không đúng chính sách lab")

    try:
        response = open_url(
            url,
            method="GET",
            headers={
                "Authorization": "Bearer " + token,
                "Accept": "application/json",
            },
            timeout=timeout,
            validate_certs=True,
            follow_redirects="none",
        )
        status = response.getcode()
        response.close()
    except HTTPError as exc:
        # Chỉ trả mã HTTP; không trả response body, headers hoặc URL chứa secret.
        module.fail_json(msg="HTTPS endpoint từ chối yêu cầu", http_status=exc.code)
    except (URLError, OSError):
        module.fail_json(msg="Không kết nối được HTTPS endpoint đã cho phép")
    except Exception:
        module.fail_json(msg="Lỗi kiểm tra endpoint; chi tiết nhạy cảm đã ẩn")

    module.exit_json(changed=False, reachable=(status == 200), http_status=status)


if __name__ == "__main__":
    main()
```

**Điều mẫu này làm đúng:**

1. `api_token` được đánh dấu `no_log=True` **ngay tại API của module**, thay vì phụ thuộc người gọi.
2. API URL bị giới hạn về giao thức HTTPS, hostname và path cho một endpoint lab; không cho userinfo/query đưa token vào URL.
3. Gửi token trong HTTP `Authorization` header của thư viện thay vì đưa token vào một chuỗi lệnh shell.
4. Không tự động đi theo redirect, tránh vô tình chuyển header xác thực sang một endpoint ngoài phạm vi.
5. Giữ xác minh TLS; không dùng `validate_certs=False` để bỏ qua lỗi certificate.
6. Không đọc hay trả về HTTP response body và không đưa `str(exc)` của lỗi mạng vào kết quả.
7. `exit_json` chỉ trả thông tin **không bí mật** là `changed`, `reachable`, `http_status`.

**Giới hạn:** `api.lab.example.invalid` không tồn tại trong môi trường thật; thay bằng allowlist endpoint nội bộ đã được phê duyệt khi triển khai. Mẫu này chưa có retry/backoff, giới hạn tổng thời gian, telemetry đã thiết kế hoặc kiểm thử unit/integration — không coi đây là module production hoàn chỉnh. Với việc chỉ gọi một REST API, nên **xem xét `ansible.builtin.uri` trước khi tự viết module**, bởi module có sẵn được duy trì và hỗ trợ nhiều tính năng HTTP. Chỉ mở rộng Ansible khi có nhu cầu đặc thù được giải thích rõ.

### 5.1. Gọi custom module từ playbook mà không lộ token

```yaml
# playbooks/probe.yml
---
- name: Kiểm tra HTTPS API trong lab bằng module riêng
  hosts: lab
  gather_facts: false
  become: false

  tasks:
    - name: Gọi API với token lưu trong Vault
      private_api_probe:
        api_url: '{{ lab_api_url }}'
        api_token: '{{ vault_lab_api_token }}'
        timeout: 10
      register: probe_result
      no_log: true

    - name: Xác nhận endpoint hoạt động mà không in kết quả đầy đủ
      ansible.builtin.assert:
        that:
          - probe_result.reachable | bool
          - probe_result.http_status | int == 200
        success_msg: 'API lab trả trạng thái mong đợi'
        fail_msg: 'API lab không đạt trạng thái mong đợi'
      no_log: true
```

```bash
# Chạy tại project lab sau khi đã có endpoint và token lab thật
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml --vault-id lab@prompt
```

Lệnh chạy thật **sẽ không thành công với hostname `.invalid`** trong tài liệu; chỉ thực hiện trên lab có API được phê duyệt và cập nhật allowlist của module. Cả hai task được `no_log: true` vì trong tương lai kết quả module hoặc logic điều kiện có thể thay đổi. Không sử dụng `debug: var=probe_result` trên một task riêng chỉ để xem tại sao task bị lỗi.

### 5.2. Nếu dùng `ansible.builtin.uri` thay vì custom module

Với một API REST đơn giản, không cần triển khai module mới:

```yaml
- name: Gọi endpoint qua module HTTP có sẵn
  ansible.builtin.uri:
    url: '{{ lab_api_url }}'
    method: GET
    headers:
      Authorization: 'Bearer {{ vault_lab_api_token }}'
    validate_certs: true
    follow_redirects: none
    status_code: 200
    return_content: false
  register: api_response
  no_log: true
```

Tác vụ này minh họa logic chạy **ở host thực thi task**. Khi cần gọi API từ controller trong play quản lý các remote host, phải quyết định rõ dùng `delegate_to: localhost` hay một action/lookup plugin phía controller và quản lý secrets tương ứng. `return_content: false` giảm dữ liệu được lưu, nhưng **không bảo đảm mọi error response và header đều vô hại**, vì thế vẫn sử dụng `no_log: true`.

## 6. Sự khác nhau theo phiên bản Ansible: trước và từ `ansible-core` 2.22

Từ **`ansible-core` 2.22**, Ansible bổ sung **secret masking registry**. Đây là thay đổi quan trọng khi phát triển module/plugin, nhưng không thay thế nguyên tắc tối thiểu hóa dữ liệu.

| Hành vi | Trước `ansible-core` 2.22 | Từ `ansible-core` 2.22 |
|---|---|---|
| Tham số trong `argument_spec` có `no_log=True` | Giá trị có thể bị thay bằng placeholder `VALUE_SPECIFIED_IN_NO_LOG_PARAMETER` trong kết quả module | Giá trị thật được giữ cho xử lý bên trong kết quả, nhưng được **đăng ký là bí mật** để che khi Ansible ghi output |
| `no_log: true` trên task | Ẩn toàn bộ kết quả task | **Vẫn ẩn toàn bộ kết quả task**, không đổi ý nghĩa |
| API `register_secret`, `mask_secrets` | Chưa có API chính thức này | Có API để đăng ký và che giá trị bí mật được tạo ra trong plugin/module |
| Option plugin `secret: true` | Không nên giả định được hỗ trợ | Có thể đánh dấu secret trong cấu hình plugin tương thích |
| Callback nhận kết quả | Cần xử lý đặc biệt và tôn trọng `no_log` | Task result qua callback boundary được Ansible masking cho những secret đã đăng ký, nhưng vẫn có giới hạn |

Với code dùng chung nhiều controller/Execution Environment, **kiểm tra `ansible --version` của chính runtime thực thi**. Không import `ansible.module_utils.secrets` ở một module cần chạy trên `ansible-core` 2.21 trở xuống; import này có thể thất bại. Chỉ triển khai tính năng mới sau khi bộ phiên bản và collection của dự án đã được ghim và kiểm thử.

### 6.1. Đăng ký secret được sinh ra trong lúc thực thi

Nếu module **nhận token A** đã được đánh dấu `no_log`, sau đó đăng nhập thành công và **nhận session token B mới** từ API, giá trị B chưa chắc nằm trong `argument_spec`. Với `ansible-core` 2.22+, module có thể chủ động đăng ký B:

```python
# Minh họa API mới, chỉ dùng khi runtime hỗ trợ ansible-core >= 2.22
from ansible.module_utils.secrets import register_secret, mask_secrets

# response_json được trả từ một API đã xác thực và kiểm tra schema.
session_token = register_secret(response_json["session_token"])

# Ansible ghi output theo registry có thể che session_token.
# Nếu tự ghi một hệ thống log ngoài Ansible, phải tự kiểm soát output:
safe_line = mask_secrets(f"authentication completed: {session_token}")
```

**Đây là đoạn minh họa trong một hàm module**, không phải script chạy độc lập: `response_json` phải đến từ một API đã được gọi an toàn. Với đa số tác vụ, **tốt nhất vẫn là không đưa session token vào log và không trả về nếu không cần**. `register_secret()` trả về **giá trị gốc không thay đổi**, không mã hóa và không xóa secret khỏi bộ nhớ. Việc masking xảy ra ở những **điểm xuất dữ liệu do Ansible kiểm soát**.

API mới cũng có `register_secrets()` cho danh sách giá trị và `mask_secrets()` khi cần ghi sang hệ thống bên ngoài Ansible. Tuy nhiên, **phải đăng ký trước khi ghi**; những log đã được ghi ra trước đó không được thu hồi hay sửa lại.

### 6.2. Dạng biến đổi không chắc được che

Masking theo registry chủ yếu tìm **chuỗi bí mật đã đăng ký** trong output. Nếu mã hóa Base64, URL-encode, hash, rút ngắn token, tách thành nhiều đoạn hoặc đặt vào định dạng serialization đặc biệt, kết quả có thể **không còn trùng** chuỗi đã đăng ký.

```text
Secret gốc:        [sensitive-string]
Base64/URL encoded: [different-string]
SHA-256 digest:    [different-string]
Masked output:     chỉ bảo đảm những dạng được cơ chế hỗ trợ nhận diện
```

Ansible 2.22 có hỗ trợ nhận diện thêm dạng JSON-escaped của một secret, nhưng không nên suy luận mọi phép biến đổi khác cũng được che. **Không in dữ liệu đã băm hay mã hóa** chỉ vì nó không còn là plaintext; digest/hint/token fragment có thể dùng cho correlation hoặc tấn công ngoài ý muốn tùy ngữ cảnh.

### 6.3. Không có bảo đảm tuyệt đối với nhiều worker

Secret được module phát hiện trên một managed node chỉ được truyền/đăng ký tại controller khi kết quả module quay về. Những worker đã chạy đồng thời ở host khác có thể chưa biết giá trị đó. Vì vậy, không dựa vào việc một module trên host A vừa `register_secret` để cho rằng mọi log của task đang chạy trên host B ngay lập tức được che. Nếu cần, đăng ký bí mật từ phía controller **trước các task liên quan**, hoặc tránh tạo output nhạy cảm hoàn toàn.

## 7. Lookup, filter, action và callback plugins cần bảo vệ những gì?

Module không phải loại extension duy nhất có thể tiếp xúc secret:

| Loại extension | Thường chạy ở đâu? | Nguy cơ điển hình |
|---|---|---|
| `lookup` | Controller | Gọi secret manager và trả token rồi bị `debug`, log hoặc cache ghi lại |
| `filter` | Controller/Jinja2 evaluation | Đầu vào/đầu ra chứa secret, exception có `repr()` dữ liệu nhạy cảm |
| `action` | Controller | Điều phối nhiều module, tự ghi request/response hoặc tên file tạm |
| `callback` | Controller | Serialize toàn bộ task result sang log, Slack, webhook, hệ thống giám sát |
| `connection` | Controller | Xử lý password, SSH key, raw transport output |
| `vars`/inventory plugin | Controller | Tải biến từ nguồn ngoài, có thể để lộ hostvars trong logs |

**Đối với các plugin chạy trên controller**, bí mật có thể không được gửi tới host từ xa nếu plugin sử dụng nó ngay trên controller. Ngược lại, nếu plugin chuyển secret cho module hoặc render vào template trên host, cần bảo vệ cả đường truyền và filesystem đích.

### 7.1. Option bí mật trong plugin trên `ansible-core` 2.22+

Trong phần `DOCUMENTATION` của plugin có cấu hình dạng sau (mẫu, không phải file plugin hoàn chỉnh):

```yaml
options:
  api_token:
    description: Token truy cập API do tổ chức cấp
    type: str
    secret: true
    env:
      - name: MYCOLLECTION_API_TOKEN
    vars:
      - name: mycollection_api_token
```

Khi option `api_token` được giải quyết qua cơ chế cấu hình plugin, Ansible có thể tự đăng ký giá trị đó để masking. Thuộc tính **`secret: true` chỉ hỗ trợ `str`/`string` và `list`** theo API hiện hành; với danh sách, từng phần tử chuỗi được đăng ký. `secret` **không hoạt động trên `suboptions`** vốn chỉ là metadata docs; với dữ liệu nhạy cảm lồng nhau, phải đăng ký thủ công sau khi đọc giá trị nếu plugin hỗ trợ API mới.

Đối với custom module, thuộc tính đúng là **`no_log=True` trong `argument_spec`**, không phải bê nguyên `secret: true` của plugin documentation sang argument spec.

### 7.2. Lookup plugin lấy token từ secret manager

Kiến trúc nên là: dùng credential của controller để gọi secret manager; lookup trả duy nhất giá trị cần dùng; biến kết quả được truyền cho task có `no_log`; không đưa token sang callback hoặc in bằng `Display`. Nếu secret được tạo/đọc mới bên trong lookup plugin và runtime hỗ trợ, đăng ký ngay:

```python
# Trích đoạn bên trong LookupModule.run trên ansible-core >= 2.22
from ansible.module_utils.secrets import register_secret

value = fetch_token_from_authorized_secret_store(reference)
return [register_secret(value)]
```

`fetch_token_from_authorized_secret_store()` là **pseudocode**, không phải API có sẵn. Nếu callback, logging library hoặc test harness ghi trực tiếp giá trị ngoài ranh giới masking của Ansible, nó vẫn có thể lộ. Tránh lưu lại token trong cache quá thời hạn và không đưa token vào ngoại lệ khi secret manager thất bại.

### 7.3. Callback/plugin logging là điểm nguy hiểm

Một callback plugin tùy chỉnh có thể đẩy task results lên HTTP log collector. Cần:

1. Tôn trọng `no_log` của task, bỏ qua hoặc rút gọn kết quả nhạy cảm.
2. Với `ansible-core` 2.22+, hiểu rằng **task result đưa cho callback được masking** ở những vị trí Ansible quản lý, nhưng **không mặc nhiên mọi dữ liệu callback tự tạo** đều được che.
3. Không dùng Python `logging` để ghi raw secret vào `log_path`: tài liệu nêu các bản ghi do thư viện Python tự phát ra có thể **không đi qua điểm masking của `Display`**.
4. Nếu bắt buộc gửi chuỗi có dữ liệu nhạy cảm ra hệ thống ngoài Ansible, dùng `mask_secrets()` trước khi ghi **trên phiên bản hỗ trợ**, đồng thời giới hạn schema output ngay từ thiết kế.
5. Không in hoặc forward kết quả `stdout`, `stderr`, `invocation`, `hostvars`, HTTP header và secret manager responses nguyên vẹn.

**Ưu tiên log metadata đã biết an toàn** (`task name`, mã trạng thái, tên môi trường đã chuẩn hóa, request ID không chứa token) thay vì log toàn bộ object rồi tìm cách redact sau.

## 8. Lỗi lập trình dễ gây lộ dữ liệu

### 8.1. Ghi tham số vào thông báo exception

```python
# SAI: báo lỗi có chứa token, header hoặc toàn bộ response
module.fail_json(msg=f"Request failed with Authorization={token}: {exc}")

# TỐT HƠN: chỉ trả mã lỗi và nội dung không nhạy cảm
module.fail_json(msg="API từ chối yêu cầu", http_status=401)
```

`str(exc)` từ SDK/HTTP client đôi khi có URL, headers hoặc response body. Không đưa thẳng object `exception`, `request`, `response`, stack trace hay các debug dumps vào `fail_json`. Tạo **bảng ánh xạ lỗi** có mã, loại và thông báo không bí mật; thông tin chẩn đoán đầy đủ hơn chỉ được lưu qua kênh kiểm soát nếu đã được lọc và được phép.

### 8.2. Đưa credential vào lệnh shell hoặc tham số CLI

```python
# SAI: token xuất hiện trong chuỗi lệnh và có thể ở process argv/log
module.run_command(["curl", "-H", f"Authorization: Bearer {token}", url])
```

`module.run_command` an toàn hơn việc gọi shell tùy tiện đối với nguy cơ command injection, nhưng **không biến các đối số bí mật thành an toàn**: một tiến trình khác hoặc chương trình ghi log có thể quan sát argv. Nếu cần gọi HTTPS, ưu tiên `open_url` hoặc `fetch_url` của `ansible.module_utils.urls` hay SDK phù hợp, truyền token trong header do thư viện quản lý. Vẫn phải xem policy proxy, TLS, redirect và logging của SDK.

Nếu cần chạy process ngoài vì chưa có API tương đương, đánh giá cơ chế truyền secret qua file descriptor, stdin hoặc file quyền riêng do công cụ hỗ trợ; không tự giả định environment variables luôn an toàn vì các biến đó có thể được ghi trong logs, crash report hoặc có thể bị process cùng quyền đọc.

### 8.3. In giá trị ở chế độ debug

```python
# SAI: print/repr của token có thể lọt ra stdout hoặc stderr
print("api_token:", token)
raise RuntimeError(f"authentication failed: {token!r}")
```

Module Ansible phải dùng giao thức JSON phù hợp trên stdout; `print` bất ngờ còn có thể **phá việc giải mã JSON module result**. Khi kiểm thử, chỉ dùng fake secrets và logging đã lọc. Không cho rằng đặt `-v`/`-vvv` chỉ làm tăng thông tin vô hại; tracebacks và log của plugin/SDK có thể rất chi tiết.

### 8.4. Render file chứa secret với quyền không phù hợp

```yaml
- name: Render cấu hình ứng dụng có credential được cấp phép
  ansible.builtin.template:
    src: app-secrets.conf.j2
    dest: /etc/example-app/private.conf
    owner: root
    group: appsvc
    mode: '0640'
  become: true
  no_log: true
  diff: false
```

Ví dụ giả định có template thuộc repository lab và một group `appsvc` hợp lệ. `0640` chỉ phù hợp khi tài khoản dịch vụ cần đọc qua group đó và policy chấp nhận. Có môi trường phải dùng `0600` hoặc cơ chế runtime secret mount khác. **Đừng đưa secrets vào file chỉ vì task có `no_log`** nếu ứng dụng có thể lấy từ secret manager hoặc secret mount tốt hơn.

`diff: false` giúp không hiển thị chênh lệch nội dung file; `no_log: true` che task result. Cả hai không ngăn ứng dụng, OS hoặc người có quyền đọc file đích thấy plaintext. Đánh giá cả backup của `template`, bản sao tạm, fact cache, snapshot filesystem và retention.

## 9. Bảo vệ file tạm, connection và Execution Environment

Khi chạy custom module trên Linux qua SSH, Ansible có thể stage module vào `remote_tmp` rồi thực thi. Nếu `remote_user` và `become_user` đều là user thường, việc chia sẻ file module tạm cần ACL hoặc nhóm POSIX phù hợp; **không bật world-readable temp** để sửa nhanh, vì module arguments có thể chứa token.

| Thành phần | Biện pháp cần đánh giá |
|---|---|
| `remote_tmp` trên managed node | Directory do đúng user quản lý, quyền không công khai, filesystem/ACL phù hợp |
| `ansible_common_remote_group` | Chỉ dùng khi cả user kết nối và user đích thực sự thuộc nhóm chung đã kiểm tra |
| `allow_world_readable_tmpfiles` / `world_readable_temp` | Giữ tắt theo chính sách an toàn; nguy cơ file module có token bị mọi user đọc |
| SSH/WinRM | Bảo vệ host-key/TLS, connection credentials và logs; không tắt xác minh chỉ để chạy được |
| Controller/CI runner | Isolate jobs, không dùng chung thư mục chứa secret hoặc socket đã xác thực với người không tin cậy |
| Execution Environment | Image tin cậy, ghim digest, mount credential chỉ ở phạm vi cần, giảm quyền ghi của container |
| Logs và artifacts | RBAC, mã hóa khi lưu, retention ngắn, không chứa plaintext token |

Pipelining có thể giảm việc stage file module cho một số module Python, nhưng **không áp dụng với mọi loại task** và có thể xung đột với sudo `requiretty`. Nó không loại bỏ mọi bản sao secret khỏi bộ nhớ. Tắt `keep_remote_files` sau khi debug và không xóa bừa các thư mục temp đang được job khác sử dụng.

### 9.1. Secrets trong environment variables có an toàn tuyệt đối không?

Không. Truyền token từ CI qua environment variable đôi khi là giải pháp thực tế, nhưng biến có thể tồn tại trong process environment, crash dump hoặc bị ghi bởi thư viện debug. Không in `env`, `hostvars` hoặc `ansible-config dump` ở chế độ chứa dữ liệu nhạy cảm lên log công khai. Chỉ cấp biến cho process/job cần nó, thu hồi sau run và dùng credential store của nền tảng khi có thể.

### 9.2. Tránh bề mặt chẩn đoán tự tạo

Đặc biệt khi dùng AWX/Automation Controller, người có quyền xem **Job Output/Events**, callback hoặc API có thể nhìn thấy output task. Việc custom plugin 'chỉ log phục vụ debug' vẫn có thể đưa dữ liệu vào artifact tồn tại lâu sau khi secret đã được xoay. Thiết kế log **theo allowlist field** và thực hiện kiểm thử với fake canary trước khi đưa vào production.

## 10. Kiểm thử việc che bí mật bằng dữ liệu giả

Không cần một token production để biết code có khả năng làm lộ token. Tạo **canary bí mật giả, duy nhất cho bài kiểm thử**, ví dụ một chuỗi dài ngẫu nhiên có prefix `TEST_ONLY_` và tuyệt đối không dùng để truy cập tài nguyên thật.

Quy trình kiểm thử an toàn trên lab/CI:

1. Chuẩn bị input giả trong Vault/credential test hoặc runtime test cô lập; không commit một real secret.
2. Gọi custom module trong ba tình huống: thành công, trả HTTP 401 và lỗi kết nối/timeout.
3. Ghi output Ansible/callback vào file artifact được phân quyền dành cho lab (nếu bài test cần).
4. Kiểm tra rằng **chuỗi canary gốc không xuất hiện** trong stdout, stderr, callback, log_path và artifact; kiểm tra thêm một vài dạng biến đổi có liên quan đến module đang viết.
5. Kiểm tra `no_log: true` của task đã che kết quả, và khi bỏ nó trong một **bài test fake-only**, `no_log=True` của argument spec vẫn bảo vệ riêng tham số module.
6. Kiểm tra file temp/đích không có permission rộng và không còn dữ liệu thử sau khi cleanup.

Ví dụ về phép kiểm tra canary **trên một file log giả đã tạo trong lab**, không chạy với secret thật:

```bash
# TEST_CANARY là secret giả trong môi trường kiểm thử; không bật shell tracing.
# File ci-run.log chỉ chứa output bài test lab, được lưu trong thư mục private.
if grep -Fq -- "$TEST_CANARY" ci-run.log; then
  echo 'FAIL: Phát hiện canary giả trong output đã ghi'
  exit 1
fi
echo 'PASS: Không thấy canary gốc trong output kiểm tra'
```

Đây là **một lớp kiểm tra bổ sung**, không phải chứng minh tuyệt đối không lộ: token có thể bị biến đổi hoặc đã xuất hiện ở stderr/syslog/artifact khác. Chính sách CI nên bao gồm test failure path, code review và giới hạn quyền đọc log. Không vô tình in giá trị `TEST_CANARY` khi báo lỗi.

### 10.1. Kiểm thử unit và tích hợp cho custom module

| Loại kiểm thử | Điều cần chứng minh | Công cụ/chiến lược |
|---|---|---|
| Static review | Có `no_log=True` trên mọi argument nhạy cảm; không `print` raw token | Review code, linter và grep có mục tiêu |
| Unit test | Lỗi HTTP, timeout, redirect không trả token vào `fail_json` | Stub HTTP client và bắt kết quả mô phỏng |
| Integration test | Credentials giả được dùng đúng và không bị log trong EE | API mock/TLS lab, Vault test, callback recorder |
| Negative test | Bad credential, invalid endpoint, failed parser không lộ exception body | Test canary trên từng failure path |
| File permission test | File secret chỉ người được phép đọc; backup không tạo bản sao công khai | Kiểm tra owner/group/mode/ACL trong lab |
| Cross-version | Runtime có/không có API 2.22 được xử lý đúng | Matrix `ansible-core`/collection đã hỗ trợ |

Khi phân phối custom module trong collection, thêm tài liệu `DOCUMENTATION`, `EXAMPLES`, `RETURN` và kiểm thử `ansible-test` theo quy ước Ansible. Trong tài liệu module, ghi rõ tham số nào nhạy cảm, trả những trường nào và ngoại lệ nào đã được sanitize. **Không đưa secret thật vào fixtures hoặc snapshot output**.

## 11. Ma trận lỗi phổ biến và cách khắc phục

| Hiện tượng | Nguyên nhân | Cách xử lý an toàn |
|---|---|---|
| Vault đã mã hóa nhưng token vẫn hiện trong log | Task/module tự xuất secret sau khi giải mã | Kiểm tra `no_log` task, `argument_spec`, debug, callback và output của SDK |
| `invocation.module_args` có secret | Module thiếu `no_log=True` cho tham số phù hợp | Sửa ngay argument spec và audit các đường log cũ |
| `no_log: true` mà task sau vẫn lộ result | `debug`, callback hoặc logic khác dùng lại dữ liệu `register` | Không debug toàn object; giới hạn output, bảo vệ task kế tiếp |
| API lỗi làm lộ URL/header/response | Code ghi `str(exc)`, body hoặc request object | Trả mã/trạng thái an toàn, không in raw exception hoặc response |
| Token biến mất khỏi module result ở môi trường cũ | Phiên bản trước 2.22 dùng placeholder khi `no_log` option | Không phụ thuộc việc lấy lại secret từ module result; nếu cần dùng, thiết kế luồng an toàn tương thích phiên bản |
| Module import `ansible.module_utils.secrets` lỗi | `ansible-core` thấp hơn 2.22 | Ghim runtime phù hợp hoặc dùng code tương thích không phụ thuộc API mới |
| Token hiện trong log của Python SDK | SDK dùng `logging` riêng ngoài egress của `Display` | Tắt raw debug/tracing, giới hạn handlers, `mask_secrets` khi có hỗ trợ |
| Task `template` có secret bị lộ khi chạy `--diff` | Diff in nội dung file | `diff: false`, `no_log: true`, kiểm soát callback/artifacts |
| Task `shell`/`command` lộ token trong argv | Bí mật được ghép vào command line | Dùng API module/SDK và kênh truyền secrets được hỗ trợ, tránh argv |
| Rò rỉ qua transformed token | Base64/hash/URL encoding không trùng secret gốc | Không xuất dữ liệu dẫn xuất; không chỉ dựa vào string masking |
| File module tạm có quyền đọc rộng | Fallback temp world-readable hoặc quyền thư mục sai | ACL/nhóm đúng, temp private, không mở `chmod 777` |
| AWX/CI artifact lưu plaintext | Job event, stdout callback hoặc debug đã ghi ra output | Thu hồi token, hạn chế quyền/retention, audit và sửa nguồn xuất |
| Test đạt nhưng production lộ | Chỉ test success path, khác collection/EE, debug plugin bật | Thêm failure path/callback/EE tests, kiểm tra versions và môi trường thực |

## 12. Khi phát hiện rò rỉ secret: runbook ứng phó

Không nên chỉ thêm `no_log: true` rồi kết luận lỗi đã xử lý xong nếu token **đã được ghi** vào một nơi khác. Quy trình đề xuất:

```mermaid
flowchart TD
    A[Phát hiện secret hoặc canary trong log] --> B[Ngừng xuất/log thêm dữ liệu nhạy cảm]
    B --> C[Đánh giá loại secret và phạm vi truy cập]
    C --> D[Thu hồi/rotate token đã lộ theo quyền được cấp]
    D --> E[Hạn chế truy cập và xử lý bản sao log/artifact]
    E --> F[Tìm nguồn rò rỉ ở module, plugin, task, CI]
    F --> G[Sửa argument spec/no_log/logging và test canary]
    G --> H[Review, phát hành bản sửa và theo dõi]
```

1. **Cô lập đường ghi mới:** tắt chế độ debug/tracing gây lộ, hạn chế job xuất hiện thêm dữ liệu nhưng tránh xóa chứng cứ khi tổ chức yêu cầu điều tra.
2. **Thu hồi hoặc xoay secret:** với token dùng được, giả định nó có thể đã bị đọc bởi người có quyền trên log; dùng quy trình rotation của hệ thống cấp token.
3. **Xác định mọi bản sao:** CI logs, callback exporters, AWX events, file temp, backup, email/chat notification, crash dump và artifacts đã tải về.
4. **Sửa tại nguồn:** cập nhật custom module/plugin, giảm schema output, `no_log`/masking, phân quyền và retry paths.
5. **Hậu kiểm:** test canary trên đường success/failure, đánh giá tác động các phiên bản controller/EE đang chạy, kiểm tra lần xoay token đã hoàn tất.

Không dán token thật vào issue, pull request, ticket, dashboard hay hội thoại để minh họa lỗi. Hãy đưa **bằng chứng đã che** và định danh sự kiện không chứa secret, kèm quyền truy cập phù hợp cho người xử lý sự cố.

## 13. Quy trình phát triển extension an toàn

Trước khi thêm một module/lookup mới vào collection, thực hiện lần lượt:

1. **Xác định nơi chạy:** controller, managed node hay cả hai; vẽ đường đi của secret.
2. **Xác định secret nguồn:** Vault, credential store, runtime injection; không hardcode trong code hoặc defaults.
3. **Thiết kế interface:** `no_log=True` cho argument spec của module, `secret: true` cho plugin option hỗ trợ, giới hạn các tham số được nhập tùy ý.
4. **Giảm dữ liệu:** chỉ truyền token đến nơi cần, chỉ trả về trạng thái không bí mật, không in HTTP response body/header trừ khi đã kiểm chứng an toàn.
5. **Bảo vệ lỗi:** mọi `fail_json`, exception, traceback, callback và log phải dùng thông điệp đã kiểm soát.
6. **Kiểm tra runtime:** bật Vault/no_log, tránh stdout, bảo vệ file temp/đích, xác minh TLS và quyền controller/EE.
7. **Test canary:** success, fail, timeout, bad credential, redirect, verbose, check/diff và callback exporter nếu dự án sử dụng.
8. **Quản lý vòng đời:** pin `ansible-core`/collection/EE image, review PR, giới hạn người xem CI artifacts và xoay credentials khi cần.

### 13.1. Những câu hỏi bắt buộc khi review code

- Input nào là secret, **được đánh dấu ngay tại interface chưa**?
- Có `debug`, `print`, `logger`, `fail_json`, `stdout` hay `stderr` nào in request/response/token không?
- Nếu API trả lỗi hoặc timeout, exception có thể chứa header/URL/credential không?
- Có dùng subprocess với secret trong argv hay dùng shell với input không tin cậy không?
- Plugin có ghi file cache/temp, hoặc để payload sống lâu hơn thời gian cần thiết không?
- Việc đổi giữa `ansible-core` trước/sau 2.22 có làm thay đổi cơ chế masking không?
- Callback/AWX/CI/notification có quyền truy cập rộng hơn người được phép xem secret không?
- Khi test hỏng, output có đủ **mã lỗi để chẩn đoán** mà không cần in payload nhạy cảm không?

## 14. Bài tập thực hành

### Bài 1 — Phân loại các cơ chế bảo vệ

Một module nhận `api_token`, người dùng đặt `no_log: true` trên task, token được lấy qua Vault. Hãy trả lời: cơ chế nào bảo vệ secret **khi lưu**, cơ chế nào bảo vệ **giá trị tham số**, cơ chế nào che **toàn bộ task result**? Vì sao cần cả ba?

**Đáp án định hướng:** Vault bảo vệ dữ liệu at rest; `no_log=True` trong `argument_spec` đánh dấu tham số; `no_log: true` ở task che kết quả task. Không cơ chế nào bảo đảm bí mật không thể bị in qua một lệnh shell hoặc logging ngoài Ansible.

### Bài 2 — Sửa một module bị lộ dữ liệu

Cho đoạn code lỗi:

```python
module = AnsibleModule(
    argument_spec={"password": {"type": "str", "required": True}}
)
try:
    login(module.params["password"])
except Exception as exc:
    module.fail_json(msg=f"Login with {module.params['password']} failed: {exc}")
```

Hãy đề xuất thay đổi: `no_log=True` cho `password`, lỗi trả message cố định và mã lỗi an toàn, không in `str(exc)`, không trả password trong `exit_json`. Nếu login trả session token mới và runtime là 2.22+, cần làm gì nếu module phải giữ token đó?

**Gợi ý:** dùng `register_secret()` cho token mới **trước khi nó có thể xuất hiện ở ranh giới xuất dữ liệu**; tốt hơn là không trả/ghi token khi không cần.

### Bài 3 — Callback plugin và chuỗi đã biến đổi

Một callback gửi JSON task result qua HTTP. Token gốc đã được đăng ký là secret nhưng callback tạo thêm trường Base64 của token để 'dễ đọc'. Hãy giải thích vì sao masking gốc không đáng tin cậy với trường Base64, cách sửa và chính sách audit nên áp dụng.

**Đáp án:** không xuất token hoặc dạng biến đổi; callback chỉ gửi metadata cần thiết, theo dõi `no_log`, giới hạn endpoint/log/retention và test canary qua collector.

### Bài 4 — Viết kế hoạch kiểm thử chống lộ

Thiết kế bộ test cho custom module `private_api_probe`: trường hợp 200, 401, TLS error, timeout và redirect. Chỉ dùng mock server/credential giả; xác minh status là đủ để chẩn đoán và không có canary trong stdout, stderr hoặc artifact. Giải thích vì sao cần kiểm thử cả `--diff` và callback exporter nếu dự án dùng chúng.

### Bài 5 — Xử lý một token đã lộ trong CI

CI in token vào `log_path` trong một lần test failed và job artifact đã được lưu trong 30 ngày. Hãy mô tả thứ tự hành động: hạn chế truy cập, thu hồi token, rà soát nơi log được nhân bản, sửa code/task và kiểm tra lại bằng canary. Vì sao **chỉ xóa log mới và chạy lại test** không đủ để xử lý sự cố cũ?

## 15. Checklist triển khai extension có secret

- [ ] Secret không nằm trong source code, role defaults, inventory plaintext hoặc tham số CLI công khai.
- [ ] Mọi tham số nhạy cảm của custom module được đánh dấu `no_log=True` trong `argument_spec`, kể cả sub-options.
- [ ] Task có thể chứa response nhạy cảm sử dụng `no_log: true`; task xử lý tiếp không debug toàn bộ `register`.
- [ ] Module không in token qua `exit_json`, `fail_json`, exception, print, stdout/stderr hoặc Python logging.
- [ ] Không đặt token trong URL query, process argv, shell command hay file mode quá rộng.
- [ ] API client dùng HTTPS/TLS, giới hạn redirect và endpoint; không trả response body không cần thiết.
- [ ] Nếu dùng `ansible-core` 2.22+, hiểu `register_secret`, `mask_secrets` và `secret: true` cho plugin options, đồng thời biết giới hạn masking.
- [ ] Những phiên bản Ansible cũ không bị import API 2.22 hoặc giả định result masking giống phiên bản mới.
- [ ] File tạm, file cấu hình đã render, backup và EE mounts có quyền tối thiểu; không dùng world-readable temp.
- [ ] Callback, log_path, AWX events, CI artifacts và notifications được review theo allowlist output và retention.
- [ ] Đã kiểm thử canary giả trên cả success/failure/timeout/redirect và verbose/check/diff khi có liên quan.
- [ ] Có quy trình thu hồi, xoay và xử lý bí mật nếu phát hiện rò rỉ.

## Tài liệu tham khảo chính thức

- [Ansible — Module architecture và `no_log` argument option](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_program_flow_modules.html): hành vi argument spec, `no_log` và module result.
- [Ansible — Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html): hai loại `no_log`, ranh giới masking và giới hạn phát hiện secret.
- [Ansible — Handling secrets in modules and plugins](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_secret_masking.html): API 2.22 `register_secret`/`mask_secrets`, `secret: true`, callback và dữ liệu nhạy cảm.
- [Ansible — Module development conventions](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_best_practices.html): thực hành an toàn khi viết module, HTTP helper và tránh ghi tham số nhạy cảm.
- [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `log_path`, `no_log`, stdout, syslog và AWX.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): mã hóa at rest và bảo vệ secrets khi sử dụng.
- [Ansible — `ansible.builtin.uri` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): gọi HTTPS, xác minh chứng chỉ, redirect, headers và giới hạn output.
- [Ansible — Privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): quyền tệp module tạm khi chuyển giữa các user thường.
