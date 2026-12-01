# Cấp mật khẩu giải mã qua lời nhắc hoặc password client

Khi dùng Ansible Vault, bạn có thể lưu biến nhạy cảm trong file được mã hóa và vẫn quản lý playbook, inventory, roles hoặc collections như bình thường. Nhưng Ansible phải có **mật khẩu Vault phù hợp tại thời điểm cần giải mã**. Mật khẩu này có thể do người vận hành nhập vào lời nhắc, đọc từ một file được bảo vệ, hoặc do một **vault password client** lấy từ hệ thống quản lý bí mật.

Trong chương **Ansible Vault** của lộ trình tự động hóa cấu hình hạ tầng, đây là kiến thức quan trọng để chuyển từ thao tác thủ công sang vận hành nhất quán nhiều máy và chạy pipeline CI/CD. Bài học tập trung vào **cách cấp nguồn mật khẩu giải mã**, đặc biệt là hai phương án lời nhắc tương tác và password client; đồng thời làm rõ cách phối hợp với `--vault-id`, các lỗi thường gặp và giới hạn bảo mật cần hiểu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **mật khẩu Vault** với mật khẩu SSH, mật khẩu `become` và các bí mật ứng dụng nằm trong nội dung đã mã hóa.
- Dùng `--ask-vault-pass` hoặc `--vault-id dev@prompt` để nhập mật khẩu tương tác.
- Giải thích cấu trúc `--vault-id label@source` và cách dùng nhiều nguồn mật khẩu.
- Hiểu giao diện của một **vault password client**: nhận nhãn Vault khi cần, đọc bí mật từ nguồn tin cậy, ghi duy nhất mật khẩu ra **stdout**.
- Biết khi nào sử dụng `--vault-password-file`, password client và các tùy chọn cấu hình mặc định.
- Xác minh việc giải mã qua ví dụ có thể thực hành trên `localhost` mà không làm lộ giá trị bí mật.

## 2. Mật khẩu Vault dùng để làm gì?

Ansible Vault mã hóa **nội dung file** hoặc **giá trị biến**. Khi chạy playbook cần dữ liệu đó, Ansible phải lấy được khóa giải mã từ mật khẩu Vault mà người dùng cung cấp. Nếu mật khẩu không khớp, dữ liệu đã mã hóa sẽ không đọc được.

Phân biệt bốn loại thông tin dễ nhầm:

| Loại thông tin | Mục đích | Cách cung cấp điển hình |
| --- | --- | --- |
| **Mật khẩu Vault** | Giải mã nội dung được Ansible Vault bảo vệ | `--ask-vault-pass`, `--vault-id`, `--vault-password-file` |
| **Mật khẩu SSH** | Đăng nhập vào máy được quản lý nếu không dùng phương thức khác | `--ask-pass` hoặc cơ chế xác thực SSH |
| **Mật khẩu privilege escalation** | Chuyển quyền qua `become`/sudo | `--ask-become-pass` |
| **Secret của ứng dụng** | Token API, mật khẩu cơ sở dữ liệu, khóa ứng dụng được playbook sử dụng | Biến/tệp đã mã hóa, secret manager hoặc nguồn khác |

Ví dụ: file `secrets.yml` chứa `database_password` được mã hóa bằng Ansible Vault. Khi chạy playbook, bạn nhập **mật khẩu Vault** để Ansible đọc được biến `database_password`. Hai giá trị này có thể khác nhau và thường **nên khác nhau**. Việc biết mật khẩu Vault cũng không tự cấp quyền SSH, quyền sudo hay quyền truy cập dịch vụ.

**Giới hạn bảo mật:** Vault bảo vệ dữ liệu **khi được lưu trữ**. Sau khi giải mã trong phiên chạy, task hoặc template vẫn có thể vô tình in bí mật ra log, output hoặc file đích. Cần quản lý quyền truy cập và dùng `no_log: true` cho task có khả năng làm lộ thông tin.

## 3. Phương án 1: nhập mật khẩu tại lời nhắc

Cách đơn giản nhất để giải mã nội dung trong playbook có một mật khẩu Vault là:

```bash
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
```

Ansible sẽ hiển thị lời nhắc trong terminal để nhập mật khẩu. Với `ansible-vault`, cùng lựa chọn đó dùng được cho các tác vụ như xem, sửa hoặc tạo nội dung mã hóa:

```bash
# Xem file đã mã hóa; nội dung được giải mã sẽ hiện trên màn hình.
ansible-vault view --ask-vault-pass secrets.yml

# Mở nội dung file đã mã hóa trong trình soạn thảo.
ansible-vault edit --ask-vault-pass secrets.yml

# Tạo file được mã hóa bằng mật khẩu nhập tại lời nhắc.
ansible-vault create --ask-vault-pass secrets.yml
```

Lưu ý: lệnh `view` **hiển thị nội dung rõ** trong terminal/pager; chỉ dùng trên môi trường phù hợp, tránh terminal được chia sẻ, ghi màn hình hoặc thu log.

### Dùng lời nhắc có nhãn với `--vault-id`

Khi làm việc với nhiều môi trường, dùng nhãn giúp dễ biết đang nhập mật khẩu nào:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
ansible-vault view secrets-dev.yml --vault-id dev@prompt
```

Cú pháp tổng quát:

```text
--vault-id <nhãn>@<nguồn>

Ví dụ:
--vault-id dev@prompt
           │    └── nguồn mật khẩu: hỏi người dùng qua terminal
           └─────── nhãn Vault: dev
```

`dev` chỉ là nhãn do nhóm tự đặt, có thể là `staging`, `prod` hoặc `database`. Khi mã hóa bằng một nhãn, header của dữ liệu Vault có thể chứa nhãn đó ở dạng **văn bản rõ**, ví dụ:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
```

Nhãn là metadata phục vụ nhận diện và chọn nguồn mật khẩu; **không phải mật khẩu**, cũng không phải cơ chế phân quyền.

### `--ask-vault-pass` và `--vault-id @prompt`

Ba cách dưới đây đều có thể dùng để yêu cầu nhập một mật khẩu, nhưng độ rõ ràng về nhãn khác nhau:

| Lệnh | Ý nghĩa |
| --- | --- |
| `--ask-vault-pass` | Hỏi một mật khẩu Vault theo cơ chế truyền thống. |
| `--vault-id @prompt` | Hỏi một mật khẩu qua cú pháp `--vault-id` nhưng không ghi nhãn cụ thể. |
| `--vault-id dev@prompt` | Hỏi mật khẩu qua terminal và gắn nguồn này với nhãn `dev`. |

**Khi nên dùng:** lời nhắc phù hợp cho thao tác thủ công, xử lý sự cố hoặc khi người có quyền cần trực tiếp nhập bí mật. Nó thường **không phù hợp** với pipeline không có terminal tương tác, vì tiến trình có thể lỗi hoặc chờ đầu vào mà không nhận được.

## 4. Phương án trung gian: file chứa mật khẩu Vault

Ansible có thể đọc mật khẩu từ một file văn bản:

```bash
ansible-playbook -i inventory.ini site.yml \
  --vault-password-file /duong-dan-an-toan/vault-password

ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@/duong-dan-an-toan/dev-password
```

File mật khẩu thường chứa **một dòng** với mật khẩu Vault. Đây là **file nguồn mật khẩu**, khác với file dữ liệu đã mã hóa như `secrets.yml`.

Ưu điểm là không cần nhập lại khi chạy. Tuy nhiên, file mật khẩu bản thân nó chứa **bí mật rõ** và phải được bảo vệ:

- Không commit file mật khẩu vào Git; không chép nó vào artifact, image hoặc thư mục chia sẻ.
- Chỉ cấp quyền đọc cho tài khoản cần chạy Ansible; trên Linux/Unix có thể đặt quyền phù hợp như `chmod 600` cho file.
- Không đưa mật khẩu thật vào đối số dòng lệnh, shell history, ví dụ tài liệu hoặc pipeline logs.
- Nếu file bị lộ, cần thay mật khẩu Vault theo quy trình quản trị; việc xóa dòng Git mới nhất không xóa thông tin khỏi lịch sử repository.

Để chọn giữa file và client đúng cách, hãy nhớ: `--vault-password-file` **có thể nhận đường dẫn một file văn bản hoặc một script thực thi**. Khi đường dẫn là script thực thi, Ansible có thể chạy script và dùng chuỗi từ stdout làm mật khẩu. Phần tiếp theo trình bày cách xây dựng script theo quy ước chuyên dụng.

## 5. Phương án 2: vault password client

**Vault password client** là một chương trình nhỏ do Ansible gọi để **lấy mật khẩu Vault từ nguồn bên ngoài**. Nguồn đó có thể là secret manager của tổ chức, keyring hệ điều hành hoặc một kho mật khẩu đã được cấu hình quyền truy cập. Mục tiêu là để mật khẩu không phải lưu trực tiếp cạnh playbook.

Luồng hoạt động:

```mermaid
flowchart LR
    A["ansible-playbook<br/>--vault-id dev@./vault-pass-client.py"] --> B["Ansible chạy password client"]
    B --> C["Client chọn bí mật theo Vault ID"]
    C --> D["Keyring / Secret manager"]
    D --> E["Client ghi mật khẩu vào stdout"]
    E --> F["Ansible thử giải mã nội dung Vault"]
    F --> G["Task dùng biến đã giải mã"]
```

### Giao diện mà Ansible mong đợi

Theo quy ước được Ansible hỗ trợ:

1. Script có tên kết thúc bằng `-client` hoặc `-client.EXTENSION`, chẳng hạn `vault-pass-client.py`.
2. File có quyền **thực thi** trong môi trường chạy.
3. Script ghi **đúng giá trị mật khẩu** thành một dòng ra **stdout**, không ghi log, banner, nhãn hay văn bản mô tả vào stdout.
4. Script chấp nhận đối số `--vault-id <nhãn>`. Khi gọi `--vault-id dev@./vault-pass-client.py`, Ansible có thể chạy tương đương `./vault-pass-client.py --vault-id dev`.
5. Nếu phải hỏi thông tin từ người dùng, lời nhắc của client nên sử dụng **TTY**. Không dùng stdout để in lời nhắc vì Ansible đọc stdout như mật khẩu.
6. Khi thất bại, client cần trả mã lỗi khác 0 và chỉ ghi thông báo chẩn đoán **không chứa bí mật** ra stderr.

### Ví dụ client lấy mật khẩu từ `pass`

Ví dụ sau dành cho máy điều khiển **Linux/macOS có Python 3 và password-store (`pass`)** đã được cài, cấu hình GPG và cấp quyền hợp lệ. Nó minh họa việc tích hợp với kho mật khẩu; trong thực tế có thể thay `pass` bằng API của secret manager nội bộ.

Giả sử kho `pass` có hai mục `infra/ansible/vault/dev` và `infra/ansible/vault/prod`, mỗi mục lưu mật khẩu Vault của môi trường tương ứng ở **dòng đầu tiên**. Tạo script `scripts/vault-pass-client.py`:

```python
#!/usr/bin/env python3
"""Cung cấp mật khẩu Ansible Vault từ pass (password-store)."""

import argparse
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--vault-id",
        choices=("dev", "prod"),
        required=True,
        help="Nhãn Vault cần lấy mật khẩu",
    )
    args = parser.parse_args()

    # Không nối đầu vào tùy ý thành lệnh shell.
    secret_path = f"infra/ansible/vault/{args.vault_id}"
    try:
        result = subprocess.run(
            ["pass", "show", secret_path],
            check=True,
            capture_output=True,
            text=True,
        )
        password = result.stdout.splitlines()[0]
        if not password:
            raise ValueError("Mật khẩu trống")
    except (FileNotFoundError, subprocess.CalledProcessError,
            IndexError, ValueError):
        print("Không đọc được mật khẩu Vault từ password-store", file=sys.stderr)
        return 1

    # stdout chỉ chứa mật khẩu, kèm newline kết thúc.
    print(password)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Cấp quyền thực thi (Linux/macOS):

```bash
chmod 700 scripts/vault-pass-client.py
```

Sau khi người vận hành đã cấu hình `pass` và lưu mật khẩu vào kho, sử dụng client:

```bash
# Ansible gọi script với đối số --vault-id dev.
ansible-vault view secrets-dev.yml \
  --vault-id dev@./scripts/vault-pass-client.py

# Mật khẩu cho hai nhãn được lấy từ hai mục khác nhau trong kho.
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@./scripts/vault-pass-client.py \
  --vault-id prod@./scripts/vault-pass-client.py
```

Ví dụ này **không tự tạo mật khẩu trong `pass`**. Bạn phải có secret thực, cấu hình GPG/keyring và quyền truy cập từ trước; nếu chưa có, client sẽ báo lỗi. Khi áp dụng cho CI/CD, cần chuẩn bị định danh, chính sách truy cập và khả năng xác thực **không tương tác** của secret backend.

Script được thiết kế để yêu cầu `--vault-id` rõ ràng và từ chối các nhãn không được khai báo. Nếu muốn gọi script bằng `--vault-password-file` trong chế độ **không gắn nhãn**, cần thiết kế script chấp nhận cách gọi không có `--vault-id` rồi chọn nguồn mật khẩu mặc định một cách có chủ đích.

### Client và password file: điểm khác biệt

| Đặc điểm | File mật khẩu rõ | Password client |
| --- | --- | --- |
| Nguồn bí mật | Chuỗi mật khẩu trong file trên đĩa | Keyring/secret manager hoặc hệ thống được client tích hợp |
| Cách Ansible lấy | Đọc nội dung file | Chạy executable, lấy stdout |
| Tương tác | Không cần nếu file đọc được | Tùy backend và cơ chế xác thực |
| Quản lý truy cập | Quyền đọc file | Quyền chạy client **và** quyền truy cập secret backend |
| Tổ chức nhiều môi trường | Nhiều file riêng | Client có thể chọn bí mật theo `--vault-id` |
| Rủi ro nổi bật | Lộ file mật khẩu rõ | Client hoặc log/backend cấu hình sai làm lộ bí mật |

**Lưu ý:** sử dụng password client không tự biến quá trình thành an toàn tuyệt đối. Script vẫn phải nhận được bí mật và đưa mật khẩu vào tiến trình Ansible. Quyền thực thi, quyền truy cập secret manager, audit, xử lý lỗi và output đều cần được kiểm soát.

## 6. Nhiều Vault ID trong cùng một playbook

Một hệ thống có thể tách bí mật theo môi trường hoặc mục đích. Khi đó, có thể cung cấp **nhiều** `--vault-id`:

```bash
# Lấy mật khẩu dev từ client, hỏi mật khẩu prod tại terminal.
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@./scripts/vault-pass-client.py \
  --vault-id prod@prompt
```

Điểm quan trọng về hành vi giải mã:

- Mỗi `--vault-id` có **nhãn** và **nguồn mật khẩu**.
- Khi nội dung mã hóa có nhãn khớp một nguồn, Ansible ưu tiên thử mật khẩu của nhãn tương ứng.
- **Theo mặc định**, nhãn chỉ là **gợi ý**: nếu cách thử ưu tiên thất bại, Ansible vẫn có thể thử các mật khẩu khác đã cung cấp.
- Nếu nội dung không có nhãn hoặc không có nhãn nào khớp, Ansible thường thử các nguồn mật khẩu theo thứ tự khai báo.
- Nhãn giống nhau **không bảo đảm** hai file đã được mã hóa bằng cùng một mật khẩu; nếu quản lý không nhất quán, chúng vẫn có thể cần nguồn mật khẩu khác nhau.

Ví dụ trong file cấu hình `ansible.cfg`:

```ini
[defaults]
vault_id_match = True
```

Tùy chọn `vault_id_match = True` (tương ứng `DEFAULT_VAULT_ID_MATCH` hoặc `ANSIBLE_VAULT_ID_MATCH`) giới hạn việc thử mật khẩu chỉ với nội dung mang Vault ID phù hợp. Nó giúp hành vi rõ ràng hơn khi nhiều mật khẩu được cung cấp, nhưng có thể làm các file Vault **không có nhãn** hoặc mang nhãn không đúng bị lỗi giải mã. Cần kiểm tra cách mã hóa hiện tại trước khi bật.

**Đừng hiểu Vault ID là phân quyền:** người có đúng mật khẩu vẫn có thể giải mã dữ liệu tương ứng bằng công cụ phù hợp; cơ chế ghép nhãn không thay thế secret manager, IAM hay việc tách môi trường.

## 7. Thực hành có kiểm soát: giải mã qua prompt và client

Ví dụ này chỉ dùng `localhost` và `ansible.builtin.assert`/`ansible.builtin.debug`, không thay đổi máy đích. Bạn cần cài `ansible-core` và có terminal tương tác cho phần dùng `prompt`.

### Bước 1 — Tạo nội dung demo và mã hóa

Trong một thư mục thực hành mới, tạo file Vault bằng lệnh:

```bash
ansible-vault create --vault-id dev@prompt secrets.yml
```

Ansible sẽ yêu cầu mật khẩu Vault cho nhãn `dev`, sau đó mở trình soạn thảo để bạn điền nội dung YAML minh họa:

```yaml
---
demo_api_token: "token-gia-lap-khong-dung-trong-he-thong-that"
```

Lưu và đóng trình soạn thảo. File `secrets.yml` trên đĩa lúc này chứa văn bản đã mã hóa thay vì YAML rõ. Giá trị `demo_api_token` là **bí mật ứng dụng giả lập**; mật khẩu Vault bạn vừa nhập là bí mật **riêng** dùng để mã hóa/giải mã file này.

### Bước 2 — Viết playbook sử dụng biến đã mã hóa

Tạo `site.yml` cạnh file `secrets.yml`:

```yaml
---
- name: Kiểm tra cấp mật khẩu Vault
  hosts: localhost
  connection: local
  gather_facts: false
  vars_files:
    - secrets.yml

  tasks:
    - name: Xác nhận biến đã được giải mã và nạp
      ansible.builtin.assert:
        that:
          - demo_api_token is defined
          - demo_api_token | length > 0
      no_log: true

    - name: In thông báo không chứa token
      ansible.builtin.debug:
        msg: "Đọc biến Vault thành công."
```

Lệnh đầu tiên để chạy:

```bash
ansible-playbook -i localhost, site.yml --vault-id dev@prompt
```

Kết quả kỳ vọng: Ansible hỏi mật khẩu, sau đó chạy hai task thành công nếu bạn nhập đúng. Output không in `demo_api_token`.

Bạn cũng có thể thử:

```bash
ansible-playbook -i localhost, site.yml --ask-vault-pass
```

Trong cấu hình mặc định, một mật khẩu Vault đúng vẫn có thể giải mã file mang nhãn `dev` vì nhãn chỉ là gợi ý. Nếu bạn đã bật `vault_id_match = True`, cách gọi không cung cấp đúng nhãn có thể không phù hợp với file này; hãy dùng `--vault-id dev@prompt`.

### Bước 3 — Chạy bằng password client

Giả sử đã lưu **cùng mật khẩu Vault** của `secrets.yml` vào mục `infra/ansible/vault/dev` trong `pass`, đồng thời có script `scripts/vault-pass-client.py` theo mục 5:

```bash
ansible-playbook -i localhost, site.yml \
  --vault-id dev@./scripts/vault-pass-client.py
```

Kết quả kỳ vọng: playbook thành công mà Ansible không tự hỏi mật khẩu Vault trong terminal; client truy vấn password-store. Nếu password-store cần mở khóa GPG, backend vẫn có thể hỏi người dùng qua cơ chế riêng. Với môi trường CI/CD, phải tổ chức xác thực backend phù hợp để tiến trình không cần tương tác.

Nếu client trả mật khẩu **khác** mật khẩu dùng khi tạo `secrets.yml`, Ansible không thể giải mã file và playbook thất bại. Lỗi không được khắc phục bằng cách đổi nhãn `dev` thành tên khác khi nội dung vẫn dùng mật khẩu cũ.

### Bước 4 — Kiểm tra bằng `ansible-vault` trước khi chạy nhiều máy

```bash
# Kiểm tra nguồn mật khẩu prompt; chỉ xem dữ liệu demo.
ansible-vault view --vault-id dev@prompt secrets.yml

# Hoặc xác minh client cung cấp đúng mật khẩu.
ansible-vault view --vault-id dev@./scripts/vault-pass-client.py secrets.yml
```

Chỉ xem file bí mật thật ở nơi cho phép hiển thị nội dung; tránh chụp màn hình, sao chép output vào issue hoặc gửi vào hệ thống log.

## 8. Mặc định hóa nguồn mật khẩu mà không nhúng secret vào playbook

Nếu môi trường luôn dùng một nguồn mật khẩu, bạn có thể cấu hình đường dẫn tới **client** (hoặc file mật khẩu) trong `ansible.cfg`:

```ini
[defaults]
vault_password_file = ./scripts/vault-pass-client.py
```

Tuy nhiên, client mẫu ở mục 5 **yêu cầu nhãn bắt buộc**, nên **không dùng trực tiếp** cấu hình này với script mẫu. Cấu hình trên chỉ phù hợp nếu bạn triển khai một client chấp nhận lời gọi không có `--vault-id` và xác định an toàn nguồn mật khẩu mặc định. Với script mẫu, ưu tiên truyền `--vault-id dev@./scripts/vault-pass-client.py` một cách tường minh.

Có thể cấu hình nguồn theo nhãn trong `ansible.cfg`:

```ini
[defaults]
vault_identity_list = dev@./scripts/vault-pass-client.py, prod@./scripts/vault-pass-client.py
```

Tùy chọn `vault_identity_list` tương đương việc cung cấp nhiều `--vault-id` mặc định. Bạn cũng có thể cấu hình qua biến môi trường `ANSIBLE_VAULT_IDENTITY_LIST` theo quy ước của Ansible. Đường dẫn và khả năng xác thực backend phải phù hợp với **working directory**, runtime và danh tính chạy trong máy điều khiển/pipeline.

Các giá trị cấu hình trên chỉ là **đường dẫn hoặc tham chiếu tới nguồn mật khẩu**; không phải nội dung mật khẩu. Không đưa mật khẩu rõ vào `ansible.cfg`, image container, output CI hay biến môi trường được log công khai.

## 9. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Playbook thông báo không tìm được Vault secret | Chưa cung cấp nguồn mật khẩu, cấu hình sai hoặc không thể đọc/thi hành client | Kiểm tra `--ask-vault-pass`/`--vault-id` và quyền truy cập nguồn |
| Đã nhập mật khẩu nhưng giải mã thất bại | Mật khẩu không khớp, file được mã hóa bằng mật khẩu khác, nhãn không phù hợp khi bật `vault_id_match` | Kiểm tra nhãn, nguồn và thử `ansible-vault view` trên dữ liệu demo |
| Client báo thiếu `--vault-id` | Dùng client yêu cầu nhãn với `--vault-password-file` hoặc không truyền nhãn | Chuyển sang `--vault-id dev@path/to/client` hoặc thiết kế default an toàn |
| Client bị từ chối thực thi | Thiếu quyền executable/shebang, thiếu Python hoặc phụ thuộc backend | Kiểm tra quyền file, runtime và secret store |
| Client có stdout nhưng giải mã vẫn thất bại | Stdout chứa log/banners, trả nhầm secret, bí mật trống hoặc sai mật khẩu | Đảm bảo stdout chỉ có một dòng mật khẩu; chuyển chẩn đoán sang stderr, không in secret |
| Chạy thủ công thành công, CI thất bại | Thiếu TTY, sai working directory, CI chưa được cấp quyền secret manager hoặc backend đòi tương tác | Dùng credential của runner, xác minh đường dẫn và phương thức xác thực không tương tác |
| Có cả mật khẩu `dev` và `prod` nhưng vẫn sai | Cấp thiếu nguồn, nhãn trùng, hoặc giả định nhãn là ràng buộc bắt buộc | Đối chiếu nhãn và mật khẩu được dùng khi mã hóa, xem `vault_id_match` |
| Dữ liệu bị lộ sau khi giải mã thành công | Task debug/template/log/diff xuất bí mật | Xem lại task, `no_log` và chính sách thu thập log |

Khi chẩn đoán lỗi, không dùng cách `echo` mật khẩu ra terminal, gửi mật khẩu vào chat/ticket hoặc bật log chi tiết rồi lưu bí mật vào artifact. Nếu cần xác minh client, kiểm tra mã thoát, quyền truy cập và dùng một file Vault thử nghiệm thay cho secret thực.

## 10. Thực hành tốt trong vận hành nhiều máy

1. **Đặt ranh giới bí mật rõ ràng.** Mật khẩu Vault giải mã dữ liệu ở máy điều khiển; quyền SSH, sudo và truy cập ứng dụng vẫn được quản trị độc lập.
2. **Ưu tiên prompt cho tác vụ có người giám sát.** `--vault-id env@prompt` rõ nhãn và không cần lưu mật khẩu Vault rõ trên đĩa để chạy một lần.
3. **Ưu tiên password client cho tự động hóa.** Cho CI/CD lấy đúng secret theo danh tính runner và nhãn môi trường; phân quyền tối thiểu, ghi audit trên backend, xử lý rotation theo quy trình.
4. **Quản lý nhiều môi trường tách bạch.** Cấp `dev`/`prod` từ nguồn phù hợp, xem xét `vault_id_match = True` nếu dữ liệu có nhãn nhất quán.
5. **Không để client làm lộ bí mật.** Mật khẩu chỉ được truyền qua stdout cho Ansible; log, traceback, stderr và output của pipeline không được chứa secret.
6. **Hạn chế hiển thị sau giải mã.** Dùng `no_log: true` với task có secret; rà soát `--diff`, template, thông báo lỗi và artifact. `--check`/`--diff` là công cụ kiểm tra thay đổi, không phải cơ chế che giấu bí mật.
7. **Thử với inventory nhỏ trước.** Dùng `--syntax-check`, thử trên staging và `--limit` khi chạy playbook triển khai thật. Không đưa secret thật vào ví dụ hoặc repository.
8. **Chuẩn bị kế hoạch rotation.** Khi thay mật khẩu Vault, cần mã hóa lại nội dung liên quan (chẳng hạn bằng `ansible-vault rekey`), cập nhật nguồn mà client đọc và kiểm tra playbook tiêu thụ bí mật.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Lệnh nào yêu cầu nhập tương tác mật khẩu cho nội dung gắn nhãn `prod`?

A. `ansible-playbook site.yml --ask-become-pass`  
B. `ansible-playbook site.yml --vault-id prod@prompt`  
C. `ansible-playbook site.yml --tags prod`

**Đáp án:** B. `--vault-id prod@prompt` gắn nguồn mật khẩu từ lời nhắc với nhãn `prod`. `--ask-become-pass` dùng cho nâng quyền; tags dùng lọc task.

**Câu 2.** Khi Ansible chạy `--vault-id dev@./scripts/vault-pass-client.py`, client nhận thông tin nào để chọn secret?

**Đáp án:** Với client tuân theo quy ước `-client.py`, Ansible truyền tùy chọn `--vault-id dev`; client dùng nhãn để lấy mật khẩu tương ứng và in duy nhất mật khẩu ra stdout.

**Câu 3.** Vì sao script in `"Vault password: abc"` ra stdout thường không dùng được?

**Đáp án:** Ansible đọc stdout làm giá trị mật khẩu. Văn bản mô tả trở thành một phần của chuỗi nên sai mật khẩu. Các thông báo chẩn đoán phải sang stderr và không được chứa mật khẩu.

**Câu 4.** Nếu file Vault có nhãn `dev` nhưng bạn chỉ cung cấp đúng mật khẩu dưới nhãn `other`, Ansible có luôn từ chối không?

**Đáp án:** Không nhất thiết. Mặc định nhãn là gợi ý; Ansible có thể thử các mật khẩu được cấp. Khi bật `vault_id_match = True`, chỉ nguồn có nhãn phù hợp mới được dùng cho dữ liệu đã gắn nhãn.

**Câu 5.** Nếu pipeline không có TTY và cần giải mã file Vault của môi trường production, nên làm gì?

**Đáp án:** Thiết lập password client hoặc nguồn bí mật khác hoạt động không tương tác, được cấp quyền theo danh tính runner; dùng `--vault-id prod@...` và kiểm soát secret backend, logs và môi trường chạy. Không thêm mật khẩu thật trực tiếp vào file playbook hay dòng lệnh.

## 12. Ghi nhớ

- **`--ask-vault-pass`:** nhập mật khẩu Vault trực tiếp khi Ansible hỏi.
- **`--vault-id dev@prompt`:** cũng nhập tương tác nhưng gắn nguồn với nhãn `dev`.
- **`--vault-password-file <file>`:** đọc mật khẩu từ file hoặc từ script executable phù hợp; file rõ cần được bảo vệ.
- **`--vault-id dev@<password-client>`:** Ansible gọi client, client có thể nhận `--vault-id dev`, truy xuất secret và trả **một dòng mật khẩu qua stdout**.
- **Vault ID mặc định là gợi ý**, có thể dùng `vault_id_match = True` khi đã chuẩn hóa nhãn.
- **Mã hóa ở trạng thái lưu trữ không thay thế việc bảo vệ dữ liệu khi chạy**: quản lý quyền truy cập và tránh để task/log làm lộ secret.

### Tài liệu tham khảo

- [Ansible Documentation — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html): `--ask-vault-pass`, `--vault-id`, nhiều mật khẩu và cấu hình mặc định.
- [Ansible Documentation — Managing vault passwords](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_managing_passwords.html): client script, labels, lưu trữ nguồn mật khẩu, `vault_id_match`.
- [Ansible Documentation — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html): phân biệt file được mã hóa và biến được mã hóa.
- [Ansible Documentation — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `vault_password_file`, `vault_identity_list`, `vault_id_match`.
- [Ansible Documentation — ansible-vault CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-vault.html): `create`, `view`, `edit` và `rekey`.
