# Phân biệt Vault ID với cơ chế phân quyền dữ liệu

Trong hạ tầng được quản lý bằng Ansible, các playbook, inventory, role và collection thường cần thông tin nhạy cảm: mật khẩu cơ sở dữ liệu, token API, khóa kết nối hoặc chứng chỉ. **Ansible Vault** cho phép mã hóa biến hoặc tệp để tránh lưu các giá trị đó ở dạng rõ trong repository. Khi có nhiều môi trường hoặc nhiều loại bí mật, tùy chọn **Vault ID** giúp xác định *nhãn* đi kèm nguồn mật khẩu giải mã.

Điểm cần nắm vững: **Vault ID không phải cơ chế phân quyền (authorization/RBAC/ACL)**. Một nhãn như `dev`, `prod` hay `finance` không xác thực danh tính người dùng, không quyết định người nào được đọc tệp và cũng không giới hạn host nào có thể nhận dữ liệu. Bảo mật thực tế phụ thuộc vào mật khẩu mã hóa, cách quản lý quyền truy cập mật khẩu và các quyền trên repository, hệ thống CI/CD, máy điều khiển và máy đích.

Bài học này làm rõ giới hạn bảo mật của Vault ID, minh họa hai môi trường dev/prod và hướng dẫn vận hành nhiều máy nhất quán mà không nhầm lẫn nhãn mật khẩu với chính sách phân quyền.

## 1. Ba khái niệm dễ nhầm: Vault ID, mật khẩu Vault và quyền truy cập

| Thành phần | Là gì? | Có tác dụng gì? | Không có tác dụng gì? |
| --- | --- | --- | --- |
| **Vault ID** (ví dụ `prod`) | Nhãn công khai gắn với dữ liệu đã mã hóa và nguồn mật khẩu. | Giúp Ansible ưu tiên chọn mật khẩu phù hợp khi giải mã; giúp người vận hành nhận biết mục đích của dữ liệu. | Không xác thực người dùng, không tạo vai trò hay quyền, không quyết định ai được biết mật khẩu. |
| **Mật khẩu Vault** (*vault secret/password*) | Giá trị bí mật được dùng để mã hóa và giải mã dữ liệu. | Ai có mật khẩu đúng và có dữ liệu mã hóa thì có khả năng giải mã bằng công cụ phù hợp. | Không tự quản lý danh tính người dùng hoặc phạm vi sử dụng bản rõ sau khi giải mã. |
| **Phân quyền truy cập** | Chính sách và công cụ như IAM, ACL, quyền Git, quyền CI/CD, tài khoản dịch vụ và secret manager. | Kiểm soát ai được lấy mật khẩu, xem tệp, khởi chạy job hay triển khai đến từng môi trường. | Không tự mã hóa nội dung trừ khi hệ thống được cấu hình thực hiện việc đó. |

Ba lớp này thường phối hợp với nhau nhưng **không thể dùng thay thế cho nhau**.

Ví dụ: một tệp được mã hóa với nhãn `prod` không có nghĩa chỉ thành viên nhóm production được giải mã. Nếu một người có cả tệp và mật khẩu thực tế để giải mã, nhãn `prod` không tự ngăn họ. Ngược lại, người chỉ biết chuỗi ký tự `prod` không có khả năng giải mã khi thiếu mật khẩu.

### Nhãn nằm ngay trong phần header

Một tệp được mã hóa với Vault ID `dev` có thể bắt đầu bằng:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
```

Đây chỉ là **dòng header minh họa**, chưa phải nội dung tệp Vault hoàn chỉnh. Nó cho biết định dạng, thuật toán và nhãn. Chuỗi `dev` **không phải bí mật**; nhãn nằm dưới dạng văn bản có thể đọc được ngay cả khi không có mật khẩu. Phần ciphertext phía sau header mới chứa nội dung đã được mã hóa.

Nếu sử dụng `ansible-vault encrypt_string`, phần dữ liệu được mã hóa có thể nằm trong một biến YAML với tag `!vault`; cơ chế nhãn và mật khẩu vẫn có ý nghĩa tương tự. Khi mã hóa cả tệp, nội dung tệp được bảo vệ; khi mã hóa từng biến, tên biến và những trường không mã hóa vẫn có thể hiện rõ.

## 2. Vault ID thực sự hoạt động thế nào?

Cú pháp chung:

```text
--vault-id <label>@<source>
```

Trong đó:

- `label` là nhãn định danh do người vận hành chọn, chẳng hạn `dev` hoặc `prod`.
- `source` là **nơi cung cấp mật khẩu Vault**: `prompt` để nhập tương tác, đường dẫn tệp mật khẩu hoặc chương trình lấy mật khẩu từ nguồn bảo mật.
- Lệnh `--vault-id` có thể được khai báo nhiều lần để cung cấp nhiều mật khẩu.

Ví dụ:

```bash
# Nhập mật khẩu dev tương tác
ansible-vault view --vault-id dev@prompt inventories/dev/group_vars/all/vault.yml

# Khi một playbook cần cả hai nguồn mật khẩu
ansible-playbook -i inventory.yml site.yml \
  --vault-id dev@prompt \
  --vault-id prod@prompt
```

Đoạn lệnh thứ hai chỉ minh họa cú pháp cung cấp nhiều nguồn mật khẩu; `inventory.yml` và `site.yml` phải tồn tại trong dự án của bạn. Mỗi `@prompt` có thể yêu cầu nhập mật khẩu tương ứng. Chỉ cung cấp những nguồn bí mật mà lần chạy thực sự cần.

### Quy tắc mặc định: nhãn là gợi ý, không phải kiểm tra bắt buộc

Khi gặp dữ liệu được mã hóa, mặc định Ansible:

1. Ưu tiên thử mật khẩu có Vault ID **trùng nhãn** trong dữ liệu.
2. Nếu không giải mã được, có thể thử các mật khẩu Vault khác đã được cung cấp, theo thứ tự nguồn mật khẩu.
3. Chỉ giải mã thành công khi gặp **mật khẩu thực sự đúng**.

Vì vậy, **nếu cùng một mật khẩu được dùng cho `dev` và `prod`**, nhãn khác nhau vẫn không tạo ra ranh giới bảo mật. Ngay cả với nhãn không khớp, một mật khẩu đúng vẫn có thể giải mã theo hành vi mặc định.

Ngược lại, Ansible **không bắt buộc các tệp cùng nhãn phải được mã hóa bằng cùng một mật khẩu**. Hai tệp có header `...;prod` vẫn có thể dùng hai mật khẩu khác nhau; khi đó người vận hành phải biết nguồn mật khẩu riêng của từng tệp. Đây thường là lỗi quản trị dễ gây khó hiểu khi một tệp giải mã thành công còn tệp khác cùng nhãn lại thất bại.

### Bật kiểm tra nhãn khớp bằng vault_id_match

Có thể thiết lập trong `ansible.cfg`:

```ini
[defaults]
vault_id_match = True
```

Tương đương, Ansible có biến môi trường `ANSIBLE_VAULT_ID_MATCH` dành cho thiết lập này.

Khi bật, Ansible chỉ thử mật khẩu có **Vault ID trùng với nhãn gắn trong dữ liệu**. Điều này tăng tính nhất quán, tránh dùng nhầm nguồn mật khẩu và có thể làm giảm những lần thử giải mã không cần thiết. Giá trị mặc định của `vault_id_match` là `False`.

Tuy nhiên:

- `vault_id_match = True` **vẫn không phải ACL hay RBAC**: người có mật khẩu hợp lệ và quyền chạy công cụ có thể giải mã dữ liệu qua cơ chế phù hợp, bất kể bạn đặt tên nhãn là gì.
- Cấu hình này **không buộc các dữ liệu cùng nhãn dùng một mật khẩu duy nhất**.
- Với dữ liệu cũ không có nhãn, cần kiểm tra hành vi và chiến lược di chuyển trước khi bật trên toàn dự án.
- Người có quyền thay đổi cấu hình hoặc tự dùng công cụ giải mã không bị ràng buộc về mặt quyền truy cập chỉ bởi một tùy chọn của Ansible.

**Kết luận kỹ thuật:** `vault_id_match` là quy tắc **chọn nguồn mật khẩu trong tiến trình giải mã**, không phải chính sách xác định **ai được phép giải mã**.

## 3. So sánh hành vi bằng các tình huống cụ thể

Giả sử có hai mật khẩu thực sự **khác nhau** là `K_dev` và `K_prod`, được lưu an toàn ngoài repository. Ta dùng `dev` và `prod` làm nhãn tương ứng.

| Tệp / nhãn trong header | Mật khẩu được cung cấp | Hành vi mặc định (`vault_id_match=False`) | Với `vault_id_match=True` |
| --- | --- | --- | --- |
| Tệp dev, nhãn `dev`, mã hóa bằng `K_dev` | `dev@` nguồn trả về `K_dev` | Giải mã thành công. | Giải mã thành công. |
| Tệp dev, nhãn `dev`, mã hóa bằng `K_dev` | Chỉ `prod@` nguồn trả về `K_prod` | Thất bại do mật khẩu sai. | Thất bại do nhãn không khớp. |
| Tệp dev, nhãn `dev`, mã hóa bằng `K_dev` | Chỉ `prod@` nguồn trả về chính `K_dev` | **Có thể giải mã**, dù nhãn khác. | Không thử mật khẩu nhãn `prod` cho dữ liệu nhãn `dev`. |
| Tệp dev, nhãn `dev`, mã hóa bằng `K_dev` | `dev@` nguồn trả về mật khẩu khác `K_dev` | Thất bại nếu không có mật khẩu đúng khác. | Thất bại vì mật khẩu ứng với nhãn không đúng. |
| Hai tệp cùng nhãn `prod` nhưng mã hóa bằng hai mật khẩu khác nhau | Chỉ một mật khẩu cho nhãn `prod` | Chỉ tệp mã hóa bằng mật khẩu được cấp giải mã được. | Vẫn vậy; nhãn không ép hai tệp dùng chung khóa. |

Bảng mô tả **cách Ansible lựa chọn và thử các nguồn mật khẩu**, không mô tả hệ thống phân quyền. Việc có được mật khẩu, có quyền đọc tệp ciphertext và có quyền chạy mã trên máy điều khiển là các câu hỏi bảo mật nằm bên ngoài bảng.

## 4. Ví dụ thực hành: dev và prod phải tách mật khẩu lẫn quyền truy cập

Giả sử một hệ thống có hai môi trường. Nhóm phát triển được vận hành dev, còn môi trường prod chỉ dành cho đội vận hành hoặc CI/CD production. Mục tiêu là quản lý một biến `app_api_token` mà không đưa giá trị rõ vào Git.

### Bước 1. Tổ chức hai inventory riêng

Tạo thư mục trong dự án Ansible:

```bash
mkdir -p inventories/dev/group_vars/all
mkdir -p inventories/prod/group_vars/all
```

Cấu trúc mong muốn:

```text
ansible-project/
├── ansible.cfg
├── site.yml
└── inventories/
    ├── dev/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── all/
    │           └── vault.yml
    └── prod/
        ├── hosts.yml
        └── group_vars/
            └── all/
                └── vault.yml
```

**`inventories/dev/hosts.yml`**:

```yaml
---
all:
  children:
    app:
      hosts:
        dev01.example.internal:
          ansible_user: deploy
```

**`inventories/prod/hosts.yml`**:

```yaml
---
all:
  children:
    app:
      hosts:
        prod01.example.internal:
          ansible_user: deploy
```

Các hostname và tài khoản ở đây chỉ là ví dụ; thay bằng các máy thực tế bạn được giao quản trị. `group_vars/all/vault.yml` được tìm theo inventory tương ứng; hai inventory cho phép đặt bộ biến khác nhau theo môi trường. **Tách inventory giúp quản lý phạm vi host, nhưng không tự cấp hoặc thu hồi quyền giải mã.**

### Bước 2. Tạo hai tệp Vault, dùng hai mật khẩu riêng

```bash
ansible-vault create \
  --vault-id dev@prompt \
  inventories/dev/group_vars/all/vault.yml

ansible-vault create \
  --vault-id prod@prompt \
  inventories/prod/group_vars/all/vault.yml
```

Lệnh mở trình soạn thảo. **Chỉ để minh họa**, nội dung trước khi lưu của từng tệp có thể là:

**Trong tệp dev (nội dung nhập vào editor, trước khi mã hóa):**

```yaml
---
app_api_token: "demo-token-dev-not-a-real-secret"
```

**Trong tệp prod (nội dung nhập vào editor, trước khi mã hóa):**

```yaml
---
app_api_token: "demo-token-prod-not-a-real-secret"
```

Hãy đặt **hai mật khẩu Vault khác nhau** khi chương trình yêu cầu nhập. Sau khi lưu và thoát editor, tệp trên đĩa sẽ ở dạng mã hóa. Các token trên chỉ là chuỗi thử nghiệm, **không dùng làm secret của dịch vụ thật**.

Không chép mật khẩu Vault vào `ansible.cfg` hoặc `requirements.yml`. Nếu cần cài đặt tự động, dùng nguồn mật khẩu riêng với quyền truy cập hạn chế hoặc hệ thống quản lý bí mật đã cấp quyền theo danh tính.

### Bước 3. Tham chiếu biến mà không in giá trị ra log

**`site.yml`**:

```yaml
---
- name: Kiểm tra cấu hình bí mật của ứng dụng
  hosts: app
  gather_facts: false
  tasks:
    - name: Xác nhận token đã được cung cấp
      ansible.builtin.assert:
        that:
          - app_api_token is defined
          - (app_api_token | length) > 0
        quiet: true
      no_log: true
```

Tác vụ chỉ xác nhận biến tồn tại và không rỗng. `no_log: true` giúp ngăn giá trị nhạy cảm xuất hiện trong đầu ra chuẩn của tác vụ Ansible. Trong thực tế, khi dùng biến để kết xuất file cấu hình hoặc truyền cho ứng dụng, vẫn phải quản lý quyền file ở máy đích, log của ứng dụng và tác dụng phụ của module.

### Bước 4. Chạy riêng từng môi trường

```bash
# Phạm vi dev, chỉ cung cấp mật khẩu dev
ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml \
  --vault-id dev@prompt \
  --syntax-check

ansible-playbook \
  -i inventories/dev/hosts.yml \
  site.yml \
  --vault-id dev@prompt \
  --check --limit dev01.example.internal

# Phạm vi prod, chỉ cung cấp mật khẩu prod
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml \
  --vault-id prod@prompt \
  --check --limit prod01.example.internal
```

`--syntax-check` kiểm tra cú pháp mà không thay thế kiểm tra kết nối/quyền. `--check` là chế độ thử, một số module có giới hạn mô phỏng; với playbook mẫu chỉ có `assert`, không có thay đổi hạ tầng. Các lệnh yêu cầu người vận hành có inventory hợp lệ và mật khẩu Vault tương ứng.

Trong môi trường triển khai thực tế, công đoạn production nên thực hiện từ **job CI/CD được cấp quyền** hoặc tài khoản vận hành phù hợp. Nếu người dùng có quyền dùng mật khẩu production từ máy cá nhân, việc tách `--vault-id prod` với `--vault-id dev` sẽ không ngăn người đó giải mã thông tin production.

## 5. Thiết kế quyền truy cập thật: bảo vệ nguồn mật khẩu và quy trình chạy

Ansible Vault bảo vệ bí mật **khi lưu trữ**; quyền truy cập phải được thiết kế ở các lớp khác nhau.

```mermaid
flowchart TD
    A["Tệp mã hóa + nhãn Vault ID<br/>trong repository"] --> B["Ansible cần giải mã"]
    C["IAM / quyền CI / chính sách secret manager"] --> D{"Danh tính được lấy<br/>mật khẩu Vault?"}
    D -->|Có| E["Nguồn mật khẩu phù hợp"]
    D -->|Không| F["Không phát mật khẩu"]
    E --> B
    B --> G{"Mật khẩu có giải mã<br/>được ciphertext?"}
    G -->|Có| H["Ansible sử dụng bản rõ trong lần chạy"]
    G -->|Không| I["Giải mã thất bại"]
    J["Quyền inventory / SSH / sudo / job"] --> K["Kiểm soát phạm vi triển khai"]
    H --> K
```

### Lớp 1: Ai được đọc repository và tệp mã hóa?

Giới hạn quyền vào repository và nội dung liên quan theo nhu cầu. Bản thân ciphertext không chứa secret ở dạng rõ, nhưng tên file, tên biến (nếu chỉ mã hóa từng biến), nhãn Vault ID, địa chỉ hệ thống hoặc dữ liệu vận hành khác vẫn có thể tiết lộ thông tin. Tệp Vault có thể được lưu trong Git theo chính sách của tổ chức; **mật khẩu giải mã và các file chứa mật khẩu phải được lưu riêng**, không commit cạnh ciphertext.

### Lớp 2: Ai được lấy mật khẩu thật?

Đây là ranh giới quan trọng nhất khi dùng Vault:

- Cấp quyền truy cập mật khẩu `dev` cho danh tính hoặc job thật sự cần dev; chỉ cấp quyền `prod` cho đội vận hành/job production.
- Dùng **mật khẩu khác nhau** cho từng phạm vi nhạy cảm, đặc biệt giữa dev và prod. Cùng nhãn khác tên nhưng cùng mật khẩu vẫn là cùng khả năng giải mã.
- Có thể lưu mật khẩu trong secret manager hoặc hệ thống keyring; chương trình lấy mật khẩu có thể được dùng với `--vault-id prod@<password-client>`. Chính **secret manager và cơ chế xác thực của nó** kiểm tra quyền; Vault ID chỉ giúp chương trình biết tên secret cần tìm.
- Nếu dùng file mật khẩu, giới hạn quyền đọc trên máy điều khiển, không commit file, không đặt trong artifact công khai và bảo vệ khi sao lưu.
- CI/CD nên có tài khoản dịch vụ riêng, biến môi trường/credential do nền tảng quản lý, chính sách phê duyệt production và nhật ký truy cập phù hợp.

Ví dụ **cú pháp minh họa** khi CI có một password client đã được cấu hình xác thực an toàn:

```bash
ansible-playbook \
  -i inventories/prod/hosts.yml \
  site.yml \
  --vault-id prod@/opt/automation/vault-password-client
```

Đường dẫn `/opt/automation/vault-password-client` là ví dụ; chương trình phải tồn tại, thực thi được và trả mật khẩu phù hợp. Việc gắn chuỗi `prod` vào đường dẫn này **không tự cấp quyền cho người chạy**. Chính tài khoản máy, secret manager và chính sách IAM quyết định có được lấy mật khẩu hay không.

### Lớp 3: Ai được chạy playbook và thay đổi host?

Ngay cả khi giải mã được Vault, người dùng chưa chắc có quyền SSH, `sudo` hoặc quyền khởi chạy deployment job. Quyền truy cập inventory, thông tin đăng nhập máy đích, phê duyệt triển khai, phân tách môi trường, `--limit` và những vai trò của hệ thống CI/CD đều ảnh hưởng đến phạm vi thay đổi.

Ngược lại, **`--limit` không phải biện pháp bảo vệ quyền đọc bí mật**: nó giới hạn host bị tác động trong lần chạy, không bảo đảm ngăn truy cập các ciphertext hoặc mật khẩu mà người thực thi vốn đã sở hữu. Role, collection và tên nhóm inventory cũng không tự tạo ACL cho Vault.

### Lớp 4: Dữ liệu sau khi giải mã được bảo vệ ra sao?

Vault không tự che mọi kết quả khi dữ liệu đã được Ansible giải mã:

- Tránh in biến bí mật bằng `debug`, hiển thị trong lỗi, `register`, log hoặc pipeline.
- Đặt `no_log: true` ở các tác vụ có thể đưa bí mật ra stdout/callback log; vẫn kiểm tra log của công cụ bên ngoài Ansible.
- Hạn chế dùng `--diff` ở bước triển khai bí mật vì có thể làm lộ phần thay đổi nếu tác vụ không được che phù hợp.
- Khi dùng module `copy`, `template` hoặc những module liên quan để chuyển file Vault vào máy đích, file có thể được **giải mã trên đích**; cần cấu hình `owner`, `group`, `mode` và quyền truy cập tiến trình phù hợp.
- Không truyền secret rõ trong đối số dòng lệnh nếu hệ điều hành có thể ghi lịch sử shell hoặc hiển thị process arguments.

Không nên coi việc một playbook chạy thành công là bằng chứng rằng người vận hành đã thiết lập đúng quyền truy cập dữ liệu trong toàn hệ thống.

## 6. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế | Cách làm đúng |
| --- | --- | --- |
| “Vault ID `prod` tức là chỉ admin production mới mở được.” | Vault ID là nhãn; không kiểm tra danh tính. | Giới hạn quyền lấy mật khẩu prod tại secret manager và quyền chạy job. |
| “Khác Vault ID thì chắc chắn không giải mã chéo.” | Mặc định Ansible có thể thử những mật khẩu khác; dùng lại mật khẩu làm mất phân tách. | Dùng mật khẩu riêng và bật `vault_id_match` khi muốn khớp nhãn nhất quán. |
| “Bật `vault_id_match` là có RBAC.” | Chỉ thay đổi chiến lược thử mật khẩu trong Ansible. | Dùng IAM/ACL, quyền Git, CI/CD, nguồn bí mật và kiểm toán. |
| “Mã hóa file rồi để mật khẩu cạnh nó trong Git cũng an toàn.” | Ai đọc được cả hai có thể giải mã. | Tách nơi lưu ciphertext và nơi lưu mật khẩu, giới hạn quyền truy cập. |
| “Dùng `--limit dev` sẽ ngăn người chạy đọc secret prod.” | `--limit` chỉ giới hạn host được chạy trong playbook. | Chỉ cấp nguồn mật khẩu prod cho người/job được phép. |
| “Sau khi chạy, secret vẫn luôn mã hóa trên host.” | Một số module sẽ đưa dữ liệu đã giải mã đến máy đích. | Kiểm soát quyền file, log, backup và luồng secret tại runtime. |
| “Cùng nhãn luôn đồng nghĩa cùng mật khẩu.” | Ansible không bắt buộc điều đó, kể cả khi khớp nhãn được bật. | Quản lý mapping nhãn → nguồn mật khẩu tập trung, kiểm thử và luân chuyển rõ ràng. |

## 7. Vận hành và xử lý sự cố đúng lớp

Nếu thấy lỗi `Decryption failed (no vault secrets were found that could decrypt)` hoặc lỗi có ý nghĩa tương tự, cần kiểm tra có phải thiếu mật khẩu, sai mật khẩu, nhãn không khớp khi bật `vault_id_match`, hoặc source/client không lấy được secret. Không nên vội tắt kiểm tra nhãn hoặc chia sẻ password production cho nhiều người chỉ để chạy thành công.

Hướng kiểm tra không làm lộ bản rõ:

1. Kiểm tra cấu hình hiệu lực: `ansible-config dump --only-changed`, đặc biệt `vault_id_match` và các nguồn Vault ID mặc định.
2. Xác nhận nhãn mong đợi từ tên tệp và phần header Vault (header không chứa plaintext bí mật).
3. Kiểm tra job đang cung cấp `--vault-id` nào, nguồn mật khẩu có quyền truy cập hợp lệ và đang lấy đúng giá trị hay không.
4. Kiểm tra phiên bản Ansible, cách nạp `group_vars`/`host_vars` và inventory thực sự được dùng.
5. Chỉ người được cấp quyền mới thử `ansible-vault view --vault-id ... <file>` trong môi trường an toàn; **lệnh này hiển thị nội dung đã giải mã**, tránh ghi màn hình hoặc log công khai.

### Đổi mật khẩu Vault không đồng nghĩa thu hồi quyền dịch vụ

Với tệp Vault mã hóa toàn bộ, có thể dùng `ansible-vault rekey` để mã hóa lại bằng mật khẩu Vault mới. Chẳng hạn, khi cả mật khẩu cũ và mới đều cùng nhãn `prod` nhưng lấy từ hai nguồn khác nhau:

```bash
ansible-vault rekey \
  --vault-id prod@/secure/old-prod-vault-password \
  --new-vault-id prod@/secure/new-prod-vault-password \
  inventories/prod/group_vars/all/vault.yml
```

Hai đường dẫn trong ví dụ là placeholder cho **hai file mật khẩu thực sự tồn tại và được bảo vệ**, không phải file cần tạo trong repository. Cần quản lý quyền đọc và chuyển đổi nguồn mật khẩu cùng thời điểm với việc cập nhật ciphertext. Thao tác `rekey` cho tệp Vault **không áp dụng trực tiếp cho những biến được mã hóa riêng bằng `encrypt_string`**; các biến đó cần được mã hóa lại theo quy trình phù hợp.

Nếu nghi ngờ kẻ khác đã nhìn thấy **giá trị bí mật gốc** như token API hoặc mật khẩu database, chỉ thay **mật khẩu Vault** không đủ: phải thu hồi/luân chuyển **chính token hoặc mật khẩu dịch vụ**, sau đó mã hóa và triển khai giá trị mới.

## 8. Checklist thiết kế phân tách dữ liệu giữa các môi trường

- [ ] Hiểu rõ **Vault ID là nhãn**, còn bảo vệ nội dung phụ thuộc vào mật khẩu mã hóa.
- [ ] Dùng mật khẩu Vault khác nhau giữa dev, staging, production và các nhóm cần tách quyền.
- [ ] Đặt quyền truy cập mật khẩu tại IAM/secret manager/credential store; không đưa file mật khẩu lên Git.
- [ ] Tách inventory và quyền thực thi deployment theo môi trường, hạn chế tài khoản có quyền trên production.
- [ ] Cân nhắc `vault_id_match = True` để tránh thử sai nguồn mật khẩu; xác minh tác động với dữ liệu không có nhãn.
- [ ] Hạn chế cung cấp nhiều `--vault-id` trong một job nếu job chỉ cần một phạm vi bí mật.
- [ ] Bảo vệ bản rõ khi chạy bằng quyền file, `no_log` và kiểm soát log, artifact, backup.
- [ ] Kiểm tra cú pháp, giới hạn host và thử trên môi trường an toàn trước khi triển khai nhiều máy.
- [ ] Có quy trình luân chuyển mật khẩu Vault **và** luân chuyển bí mật dịch vụ khi có sự cố.
- [ ] Ghi lại ai sở hữu mỗi loại secret, ai được cấp quyền, quy trình cấp/thu hồi và nhật ký truy cập.

Khi áp dụng đúng các lớp trên, Ansible Vault giữ cho dữ liệu nhạy cảm không xuất hiện ở dạng rõ trong mã nguồn, Vault ID giúp tổ chức nhiều nguồn mật khẩu có thể quản lý được, còn quyền truy cập thật được thực thi bởi các hệ thống quản trị danh tính, kho bí mật và kiểm soát triển khai. Phân biệt rõ ba khái niệm này là điều kiện quan trọng để dùng Ansible an toàn khi vận hành nhiều nhóm máy và môi trường.

### Tài liệu chính thức

- [Ansible — Managing vault passwords và giới hạn của Vault IDs](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_managing_passwords.html)
- [Ansible — Using encrypted variables and files: nhiều Vault ID, thứ tự thử mật khẩu, dữ liệu trên host](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)
- [Ansible — Encrypting content: mã hóa từng biến và toàn bộ tệp](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html)
- [Ansible — Configuration setting DEFAULT_VAULT_ID_MATCH](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — ansible-vault CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-vault.html)
