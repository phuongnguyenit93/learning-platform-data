# Tạo, xem và chỉnh sửa tệp được mã hóa bằng Ansible Vault

## 1. Bối cảnh: vì sao một playbook cần dữ liệu được mã hóa?

Ansible cho phép quản lý nhiều máy một cách nhất quán bằng inventory, playbook, module, role và biến Jinja2. Trong thực tế, playbook thường cần thông tin bí mật như mật khẩu database, API token, private key hoặc thông tin xác thực tới dịch vụ. Nếu ghi trực tiếp các giá trị này vào `group_vars`, `host_vars` hay role rồi đẩy lên Git, người đọc repository có thể lấy được bí mật ngay cả khi không có quyền truy cập máy chủ đích.

**Ansible Vault** là cơ chế mã hóa nội dung để lưu bí mật an toàn hơn **khi nằm trên đĩa và trong kho mã nguồn** (*encryption at rest*). Với một mật khẩu/khóa Vault phù hợp, Ansible có thể tự giải mã dữ liệu khi thực thi playbook. Bạn không phải giải mã file thành văn bản thuần trước khi chạy.

Bài này tập trung vào ba thao tác trực tiếp với **file được mã hóa toàn bộ**:

- `ansible-vault create`: tạo file mới và lưu nội dung được mã hóa ngay từ đầu.
- `ansible-vault view`: xem nội dung đã giải mã trong terminal, không ghi đè file nguồn.
- `ansible-vault edit`: mở nội dung đã giải mã bằng trình soạn thảo rồi mã hóa lại sau khi lưu.

Bạn cũng sẽ học cách phân biệt ba lệnh trên với `encrypt`, `decrypt`, `encrypt_string`, `rekey`, cách cấp mật khẩu bằng `--vault-id` và cách sử dụng biến đã mã hóa trong playbook/role. Nội dung phù hợp cho người đã biết cú pháp YAML và cách chạy `ansible-playbook` cơ bản.

> **Phạm vi bảo vệ:** Vault bảo vệ nội dung đã mã hóa trong file. Khi playbook sử dụng bí mật, nội dung có thể xuất hiện trong bộ nhớ, bản render template, tham số lệnh, log hoặc file trên máy được quản lý nếu thiết kế task không cẩn thận. Vault không tự thay thế cơ chế phân quyền, `no_log`, quyền file hoặc hệ thống quản lý secret.

## 2. Hai hình thức mã hóa và vòng đời dữ liệu

Ansible hỗ trợ mã hóa **nguyên file** và mã hóa **một giá trị trong YAML**. Chúng dùng cùng cơ chế Vault nhưng phù hợp với các tình huống khác nhau.

| Hình thức | Nội dung trên Git | Cách thao tác phổ biến | Khi nên chọn |
| --- | --- | --- | --- |
| Mã hóa toàn file | Toàn bộ phần thân file là ciphertext; không đọc được tên biến bên trong nếu không giải mã. | `create`, `view`, `edit`, `encrypt`, `rekey`. | Một file chứa nhiều mật khẩu/token, hoặc cần ẩn toàn bộ cấu trúc bí mật. |
| Mã hóa một giá trị | YAML vẫn đọc được tên biến và các giá trị không nhạy cảm; giá trị bí mật có thẻ `!vault`. | `encrypt_string` rồi chèn giá trị vào YAML. | Cấu hình muốn review phần lớn nội dung công khai nhưng ẩn riêng vài biến. |

Ví dụ về **file mã hóa toàn bộ** trên đĩa:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
376161353166... (ciphertext được lược bớt để minh họa)
```

Đây chỉ là minh họa định dạng, không phải file Vault hợp lệ để chạy. Dòng đầu là header có định dạng/thuật toán và có thể có *vault ID label* như `dev`; tên biến và giá trị bí mật đều ở trong phần đã mã hóa. Nhãn `dev` có thể nhìn thấy nhưng **không phải mật khẩu** và **không tự buộc Ansible chỉ dùng đúng khóa của nhãn đó** trong mọi cấu hình.

Luồng xử lý thông thường:

```mermaid
flowchart TD
    A["Soạn YAML bí mật trong Vault editor"] --> B["Ansible Vault mã hóa và lưu file"]
    B --> C["Commit file ciphertext vào repository"]
    C --> D["Cấp mật khẩu Vault cho ansible-playbook"]
    D --> E["Ansible giải mã biến khi sử dụng"]
    E --> F["Task cấu hình host bằng biến"]
    F --> G["Kiểm soát log và quyền file đầu ra"]
```

Mật khẩu Vault cần được giữ **ngoài repository**. Mã hóa file giúp có thể lưu trữ dữ liệu bí mật dưới dạng ciphertext trên Git nhưng không có nghĩa bất kỳ người dùng repository nào cũng nên được cấp mật khẩu giải mã.

## 3. Chuẩn bị môi trường và cấu trúc bài thực hành

Cần có Ansible trên máy điều khiển (controller), terminal, một trình soạn thảo văn bản và quyền tạo file trong thư mục thực hành. Các thao tác `create`/`view`/`edit` của Vault thực hiện trên **controller**; không cần SSH đến máy khác chỉ để mã hóa một file.

Kiểm tra lệnh có sẵn:

```bash
ansible --version
ansible-vault --help
```

Sử dụng cấu trúc ví dụ:

```text
vault-lab/
├── inventory.ini
├── site.yml
└── group_vars/
    └── all/
        ├── main.yml        # Biến không nhạy cảm
        └── vault.yml       # File sẽ được mã hóa hoàn toàn
```

Tạo thư mục khi dùng shell Linux/macOS:

```bash
mkdir -p vault-lab/group_vars/all
cd vault-lab
```

Trong bài, tên biến và giá trị ví dụ mang tính **giả lập**. Không sử dụng mật khẩu thực trong ảnh chụp màn hình, lịch sử shell, bài tập chia sẻ hoặc ví dụ gửi cho người khác. Nếu dùng môi trường chung, cần kiểm tra quyền truy cập thư mục trên controller.

## 4. `ansible-vault create`: tạo file đã mã hóa ngay từ đầu

Đứng tại thư mục `vault-lab`, chạy:

```bash
ansible-vault create --vault-id dev@prompt group_vars/all/vault.yml
```

Ý nghĩa:

- `create` yêu cầu tạo một file mới, mở editor để nhập nội dung rồi lưu dưới dạng mã hóa.
- `--vault-id dev@prompt` đặt nhãn Vault là `dev` và yêu cầu người chạy nhập mật khẩu tương tác. Với một Vault mới, Ansible thường yêu cầu nhập và xác nhận mật khẩu.
- `group_vars/all/vault.yml` là file đích sẽ được tạo; thư mục cha phải tồn tại trước.

Trong editor được mở, nhập **YAML thuần ở thời điểm soạn**:

```yaml
---
vault_demo_api_token: "LAB_TOKEN_REPLACE_ME"
vault_demo_db_password: "LAB_PASSWORD_REPLACE_ME"
```

Lưu và thoát khỏi editor. Ansible Vault sẽ ghi file `vault.yml` ở dạng ciphertext. Không có bước `ansible-vault encrypt` riêng sau `create`.

Bạn có thể xem **header** trên đĩa mà không tiết lộ bí mật:

```bash
head -n 1 group_vars/all/vault.yml
```

Với định dạng hỗ trợ nhãn vault ID, header có dạng tương tự `$ANSIBLE_VAULT;1.2;AES256;dev`. Không chỉnh sửa trực tiếp header hoặc ciphertext bằng editor thông thường: mọi thay đổi thủ công có thể khiến file không giải mã được.

**Lưu ý:** Nếu file đích đã có dữ liệu, không dùng `create` để ghi đè. Hãy xem trạng thái file trước và dùng `edit` khi file đã được mã hóa. Đối với một file YAML **đang ở dạng văn bản thuần**, dùng `encrypt` (phần 8) sau khi đã bảo đảm bản plaintext không còn nằm trong Git hoặc bản sao không được bảo vệ.

## 5. `ansible-vault view`: xem nội dung mà không ghi file plaintext

Để kiểm tra tên biến hoặc nội dung đã mã hóa:

```bash
ansible-vault view --vault-id dev@prompt group_vars/all/vault.yml
```

Sau khi nhập đúng mật khẩu, Ansible hiển thị nội dung YAML đã giải mã trên **standard output**. File gốc vẫn được mã hóa trên đĩa. Đây là thao tác chỉ đọc, hữu ích khi muốn xác nhận giá trị mà không sửa dữ liệu.

`view` an toàn hơn việc giải mã file trực tiếp ra thư mục dự án, nhưng nội dung bí mật **đã xuất hiện trên terminal**. Người dùng có quyền đọc terminal, công cụ ghi phiên làm việc, bộ thu log hoặc lịch sử cuộn của terminal có thể nhìn thấy nó. Trong CI/CD hoặc máy dùng chung, nên hạn chế dùng `view` nếu output bị thu thập tự động.

Để phân biệt các trường hợp:

| Lệnh | Nội dung plaintext xuất hiện ở đâu? | File Vault gốc sau lệnh |
| --- | --- | --- |
| `ansible-vault view` | Output của terminal | Vẫn mã hóa. |
| `ansible-vault edit` | Trong phiên editor tạm thời | Mã hóa lại sau khi lưu và thoát thành công. |
| `ansible-vault decrypt` | Trên đĩa dưới dạng file plaintext | Không còn mã hóa ở đích giải mã. |

Không tự động chuyển hướng output của `view` vào file log, không dán nội dung vào issue/PR và không dùng `debug: var=...` để chứng minh biến bí mật đã được nạp.

## 6. `ansible-vault edit`: chỉnh sửa rồi mã hóa lại

Khi cần cập nhật một khóa, bổ sung token hoặc đổi nội dung YAML, chạy:

```bash
ansible-vault edit --vault-id dev@prompt group_vars/all/vault.yml
```

Ansible hỏi mật khẩu, giải mã nội dung để mở trong editor và xử lý việc lưu lại file đã mã hóa khi phiên chỉnh sửa kết thúc thành công. Bạn chỉnh sửa YAML **bên trong editor** như một file thông thường, chẳng hạn thêm:

```yaml
---
vault_demo_api_token: "LAB_TOKEN_ROTATED"
vault_demo_db_password: "LAB_PASSWORD_REPLACE_ME"
vault_demo_service_key: "LAB_SERVICE_KEY_REPLACE_ME"
```

Thoát editor đúng cách sau khi lưu. Sau đó có thể dùng lại `ansible-vault view` để kiểm tra, hoặc chạy playbook với mật khẩu Vault để xác minh cú pháp và việc nạp biến.

Những điểm cần hiểu:

1. **Edit sửa nội dung, không phải xoay khóa Vault.** Đổi mật khẩu API/database trong nội dung YAML là khác với đổi mật khẩu dùng để mã hóa file Vault. Muốn đổi mật khẩu mã hóa, dùng `rekey`.
2. **YAML vẫn phải hợp lệ sau khi giải mã.** Vault bảo vệ byte nội dung, không tự phát hiện lỗi cấu trúc YAML hoặc lỗi tên biến.
3. **Editor có thể tạo file tạm, swap hoặc backup.** Cấu hình editor và thư mục tạm phải được bảo vệ, đặc biệt trên máy dùng chung. Không chủ động lưu bản plaintext cạnh repository.
4. **Không sửa ciphertext thủ công.** Nếu cần thay đổi dữ liệu, dùng `edit`; nếu cần đổi mật khẩu mã hóa, dùng `rekey`.

Có thể chọn trình soạn thảo qua biến môi trường `EDITOR` trong shell phù hợp. Chẳng hạn trên Linux:

```bash
EDITOR=vim ansible-vault edit --vault-id dev@prompt group_vars/all/vault.yml
```

Ví dụ này giả định `vim` đã cài. Trong tổ chức, hãy chọn editor có cấu hình xử lý file tạm phù hợp với chính sách bảo vệ secret.

## 7. Dùng file Vault trong inventory và playbook

Sau khi tạo `group_vars/all/vault.yml`, bạn có thể sử dụng biến đã mã hóa như biến Ansible thông thường. Ansible tự nạp các file biến hợp lệ bên trong thư mục `group_vars/all/` và giải mã dữ liệu khi bạn cung cấp mật khẩu phù hợp.

`inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

`group_vars/all/main.yml` chứa các biến có thể chia sẻ và cách tham chiếu bí mật:

```yaml
---
demo_environment: lab
demo_api_endpoint: "https://example.invalid/api"
demo_api_token: "{{ vault_demo_api_token }}"
```

File `group_vars/all/vault.yml` được tạo bằng `create` chứa:

```yaml
# NỘI DUNG CHỈ HIỆN KHI ĐÃ GIẢI MÃ; file thực tế trên đĩa là ciphertext.
---
vault_demo_api_token: "LAB_TOKEN_REPLACE_ME"
vault_demo_db_password: "LAB_PASSWORD_REPLACE_ME"
```

`site.yml` chỉ xác nhận Ansible nạp biến, **không in giá trị bí mật**:

```yaml
---
- name: Xác minh một file biến được mã hóa có thể sử dụng
  hosts: lab
  gather_facts: false

  tasks:
    - name: Kiểm tra biến bí mật tồn tại và không rỗng
      ansible.builtin.assert:
        that:
          - demo_api_token is defined
          - demo_api_token | length > 0
        quiet: true
      no_log: true

    - name: Thông báo kiểm tra biến đã hoàn thành
      ansible.builtin.debug:
        msg: "Đã kiểm tra biến bí mật cho {{ inventory_hostname }}; giá trị không được hiển thị."
```

Kiểm tra và chạy:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt --syntax-check
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
```

Ở lần chạy thứ hai, Ansible hỏi mật khẩu Vault nếu cần, giải mã biến khi nạp dữ liệu và dùng chúng cho task. Không phải gọi `ansible-vault decrypt` trước. `no_log: true` ở task sử dụng secret giúp hạn chế rò rỉ nội dung trong log thông thường; lưu ý vẫn phải tránh in giá trị tại các task khác.

File mẫu này sử dụng `localhost` nên không thay đổi hạ tầng. Khi chuyển sang inventory nhiều máy, `group_vars/all` áp dụng cho các host trong phạm vi inventory/play tương ứng; Ansible tiếp tục tuân thủ độ ưu tiên biến nếu cùng tên biến xuất hiện ở nhiều nguồn.

## 8. Phân biệt `create`, `view`, `edit` với các lệnh khác

| Lệnh | Mục đích | Tác động lên file nguồn |
| --- | --- | --- |
| `create` | Tạo file mới ở dạng đã mã hóa sau khi nhập nội dung qua editor. | Tạo file ciphertext mới. |
| `view` | Đọc file Vault và hiển thị plaintext ra terminal. | Không sửa file. |
| `edit` | Thay đổi nội dung đã mã hóa bằng editor. | Lưu lại file ciphertext sau khi edit thành công. |
| `encrypt` | Mã hóa một file plaintext đang tồn tại. | Thay nội dung file thành ciphertext theo mặc định. |
| `decrypt` | Giải mã một file Vault thành plaintext. | Thay nội dung file thành plaintext theo mặc định; cần kiểm soát nơi lưu. |
| `rekey` | Thay mật khẩu/khóa dùng để mã hóa. | Viết lại ciphertext bằng khóa mới. |
| `encrypt_string` | Mã hóa một giá trị để chèn vào YAML dưới dạng `!vault`. | Tạo output để dùng trong YAML, không tạo file Vault toàn phần theo cách `create`. |

Ví dụ chuyển **file đang là plaintext** thành file Vault:

```bash
ansible-vault encrypt --vault-id dev@prompt group_vars/all/legacy_secrets.yml
```

Ví dụ giải mã tại chỗ (chỉ khi có lý do rõ ràng và đường dẫn được kiểm soát):

```bash
ansible-vault decrypt --vault-id dev@prompt group_vars/all/legacy_secrets.yml
```

Lệnh `decrypt` làm file nguồn trở thành **plaintext** và có thể vô tình bị commit. Với mục đích xem hoặc chỉnh sửa, ưu tiên `view` và `edit`. Nếu file từng tồn tại ở dạng plaintext trong commit trước, chỉ mã hóa phiên bản hiện tại **không xóa bí mật khỏi lịch sử Git**; cần xem bí mật đó đã lộ và xoay vòng thông tin xác thực tương ứng.

Nếu chỉ muốn mã hóa một giá trị, có thể dùng lệnh tương tác tránh để secret nằm trong tham số shell:

```bash
ansible-vault encrypt_string --vault-id dev@prompt --stdin-name vault_demo_api_token
```

Sau khi nhập mật khẩu Vault nếu được hỏi, nhập giá trị mẫu qua stdin và kết thúc bằng EOF (`Ctrl+D` trên terminal Linux/macOS). Kết quả là đoạn YAML chứa `!vault` và ciphertext, có thể đặt trong file biến không mã hóa toàn phần. Không truyền token thật trực tiếp như tham số trên dòng lệnh vì một số shell, công cụ giám sát tiến trình hoặc lịch sử lệnh có thể ghi lại chuỗi đó.

## 9. Quản lý mật khẩu bằng `--vault-id`

`--vault-id` chỉ định nguồn mật khẩu và có thể kèm nhãn để tổ chức nhiều tập secret. Với bài thực hành:

```bash
ansible-vault view --vault-id dev@prompt group_vars/all/vault.yml
ansible-playbook -i inventory.ini site.yml --vault-id dev@prompt
```

`dev` là nhãn, `@prompt` yêu cầu nhập mật khẩu tương tác. Với thiết lập đơn giản không dùng nhãn, các lệnh cũng hỗ trợ `--ask-vault-pass`:

```bash
ansible-vault view --ask-vault-pass group_vars/all/vault.yml
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
```

Trong môi trường tự động hóa, có thể chỉ đến một file mật khẩu hoặc chương trình cung cấp mật khẩu:

```bash
ansible-playbook -i inventory.ini site.yml --vault-password-file /secure/path/vault-pass.txt
```

Đường dẫn trên chỉ là minh họa, không cần tạo file này trong bài lab. Nếu tổ chức chọn cách này, file/script mật khẩu phải có quyền truy cập hạn chế và nằm **ngoài repository**; CI nên lấy mật khẩu từ kho secret được quản lý. Không ghi mật khẩu Vault vào `ansible.cfg` được commit, biến môi trường có thể bị in ra log hay đối số lệnh công khai.

Khi quản lý nhiều môi trường, có thể dùng nhãn khác nhau:

```bash
# Ví dụ hai file Vault được tạo với hai mật khẩu riêng.
ansible-vault create --vault-id staging@prompt group_vars/all/staging_vault.yml
ansible-vault create --vault-id production@prompt group_vars/all/production_vault.yml
```

Chỉ dùng hai file trong cùng inventory nếu đó là thiết kế có chủ đích: `group_vars/all` có thể nạp cả hai file cho cùng play. Tổ chức phổ biến hơn là phân tách inventory môi trường (`inventories/staging`, `inventories/production`) và đặt secret riêng theo môi trường hoặc theo nhóm host. Khi cần mở được cả hai loại file trong một lần chạy, có thể cung cấp nhiều `--vault-id`:

```bash
ansible-playbook -i inventory.ini site.yml --vault-id staging@prompt --vault-id production@prompt
```

Ansible thường ưu tiên thử secret có nhãn khớp với header, nhưng có thể thử secret khác theo cấu hình. Vì thế **nhãn không thay thế việc tách quyền truy cập**; dùng khóa riêng, phân quyền nguồn khóa và cấu hình phù hợp nếu cần ràng buộc nhãn chặt chẽ.

## 10. Đổi giá trị bí mật khác với đổi mật khẩu Vault

Đây là hai hoạt động thường bị nhầm:

**Trường hợp A — Đổi API token trong file:** nhà cung cấp dịch vụ cấp token mới; bạn dùng `ansible-vault edit`, thay giá trị `vault_demo_api_token`, lưu lại rồi chạy playbook áp dụng token mới. Mật khẩu mở Vault không đổi.

**Trường hợp B — Đổi mật khẩu mã hóa Vault:** cần rút quyền truy cập của người đã biết mật khẩu cũ hoặc áp dụng chính sách xoay khóa; dùng `ansible-vault rekey`:

```bash
ansible-vault rekey --vault-id dev@prompt --new-vault-id dev@prompt group_vars/all/vault.yml
```

Lệnh yêu cầu thông tin khóa cũ và mới qua prompt tương ứng, sau đó mã hóa lại file bằng khóa mới. Ví dụ giữ nhãn `dev`; nếu muốn đổi nhãn, có thể chỉ định nhãn mới ở `--new-vault-id` và cập nhật cấu hình chạy playbook phù hợp. Sau khi đổi khóa, người chỉ biết mật khẩu cũ không thể giải mã phiên bản mới **nếu không có bản sao ciphertext cũ**. Tuy nhiên, mật khẩu cũ có thể vẫn giải mã các phiên bản file trước đó trong lịch sử Git, nên phải đánh giá thêm nhu cầu thu hồi/đổi chính các secret bên trong file.

Sau rekey, kiểm tra file mới bằng mật khẩu mới và xác minh playbook tiếp tục hoạt động. Không gửi mật khẩu cũ/mới qua chat, comment PR hoặc log pipeline.

## 11. Dùng secret an toàn khi render template và chạy role

Trong môi trường nhiều máy, Vault thường kết hợp với role và Jinja2. Một role có thể đặt cấu hình công khai trong `defaults/main.yml`, còn secret thực tế nằm trong file Vault của inventory. Ví dụ role nhận `demo_api_token` do inventory cung cấp và dùng trong template cấu hình dịch vụ.

Task của role:

```yaml
- name: Tạo file cấu hình có chứa token trên máy đích
  ansible.builtin.template:
    src: client.conf.j2
    dest: /etc/example-client/client.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
```

Template `templates/client.conf.j2`:

```jinja2
api_endpoint = {{ demo_api_endpoint }}
api_token = {{ demo_api_token }}
```

Ví dụ giả định thư mục `/etc/example-client/` đã tồn tại và tài khoản chạy task có đủ quyền; chỉ nên dùng trên máy lab có ứng dụng tương ứng. Khi `template` render, token xuất hiện trong nội dung file đích trên máy được quản lý. `mode: "0600"` hạn chế quyền đọc file; `no_log: true` tránh hiển thị dữ liệu bí mật trong log task/diff thông thường. Nếu cấu hình có ký tự cần escaping hoặc format cụ thể, cần xử lý đúng cú pháp ứng dụng trước khi triển khai.

Một số quy tắc vận hành:

1. Không dùng `debug: var=demo_api_token`, `echo` hoặc `command` chứa secret trong tham số dòng lệnh.
2. Chỉ đặt `no_log: true` trên các task có nguy cơ hiển thị secret; đừng biến nó thành cách che mọi lỗi cấu hình trong toàn play.
3. Đặt quyền file đầu ra phù hợp (`0600` với file chỉ chủ sở hữu được đọc) và cân nhắc quyền thư mục chứa file.
4. Chạy `--syntax-check`, `--check` và `--diff` trên môi trường kiểm thử; nếu dữ liệu cấu hình chứa secret, `no_log` phải được áp dụng từ lúc thiết kế task.
5. Không mặc định secret đã được bảo vệ sau khi ra khỏi Vault: ứng dụng, container, file sinh ra, log phía máy chủ và hệ thống giám sát đều có chính sách bảo vệ riêng.

## 12. Các lỗi thường gặp khi tạo, xem và sửa file Vault

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `view`/`edit` không giải mã được | Mật khẩu sai, chọn nhầm vault ID hoặc nguồn khóa không sẵn có. | Kiểm tra nhãn trong header, chọn đúng nguồn mật khẩu; không thử ghi đè hoặc xóa file. |
| Ansible báo không có vault secret phù hợp | Chạy playbook/kiểm tra cú pháp mà không cấp mật khẩu. | Thêm `--vault-id ...@prompt`, `--ask-vault-pass` hoặc cơ chế cung cấp khóa được phép. |
| `create` không ghi được file | Thư mục cha chưa tồn tại hoặc thiếu quyền ghi. | Tạo thư mục và kiểm tra quyền rồi chạy lại; tránh ghi đè file cũ. |
| Sau `edit`, playbook báo lỗi YAML | Lỗi indent, thiếu dấu nháy, trùng tên biến hoặc nhập nhầm cấu trúc. | Mở lại bằng `edit` và sửa YAML; chạy `ansible-playbook --syntax-check` với Vault password. |
| Dùng editor thường chỉ thấy `$ANSIBLE_VAULT...` | File đã mã hóa đang được mở như plaintext. | Dùng `ansible-vault view` hoặc `ansible-vault edit`; không chỉnh ciphertext thủ công. |
| `group_vars` không nạp biến | File đặt sai thư mục, sai inventory/playbook path hoặc tên biến không khớp. | Kiểm tra vị trí `group_vars/all/`, tên file `.yml`, inventory và thứ tự ưu tiên biến. |
| Secret xuất hiện trong log dù đã mã hóa bằng Vault | Task `debug`, template diff hoặc thông báo lỗi in giá trị đã giải mã. | Bỏ debug giá trị nhạy cảm, dùng `no_log` ở task thích hợp và rà soát log/artifact. |
| File plaintext xuất hiện sau khi thử lệnh `decrypt` | Lệnh `decrypt` giải mã file trên đĩa thay vì chỉ hiển thị. | Di chuyển/xóa bản plaintext một cách an toàn theo chính sách tổ chức; mã hóa lại khi cần và xem xét lịch sử Git. |
| Đã đổi mật khẩu Vault nhưng playbook CI vẫn lỗi | Pipeline vẫn dùng mật khẩu/khóa cũ. | Cập nhật nguồn khóa trong secret store và chạy kiểm tra có kiểm soát. |
| Bảo mật file Vault rồi nhưng tài khoản cũ vẫn dùng được secret | Chỉ `rekey` file, chưa xoay API token/password thật hoặc còn phiên bản ciphertext cũ. | Thu hồi/xoay chính thông tin xác thực và kiểm tra quyền truy cập kho mã nguồn, bản backup. |

## 13. Quy trình làm việc an toàn cho nhóm vận hành

Để đưa file Vault vào quy trình review và triển khai có kiểm soát:

1. **Xác định phạm vi bí mật:** phân biệt cấu hình công khai với mật khẩu/token; tách file theo inventory/môi trường hoặc nhóm quyền truy cập khi phù hợp.
2. **Tạo file bằng `create`:** chọn tên biến rõ nghĩa như `vault_database_password`, cấp mật khẩu từ kênh riêng và lưu ciphertext.
3. **Kiểm tra không lộ plaintext:** xem nội dung repository chuẩn bị commit; xác nhận file Vault có header hợp lệ, không có bản `.bak`, `.swp`, `.orig`, output giải mã hoặc secret trong commit khác.
4. **Dùng trong playbook qua tên biến:** ánh xạ biến Vault sang cấu hình/role bằng Jinja2; không in trực tiếp giá trị bí mật.
5. **Kiểm tra trước khi chạy:** dùng `--syntax-check`, inventory đúng phạm vi, `--check --diff` khi phù hợp; mọi bước đều cần mật khẩu Vault nếu có file mã hóa phải nạp.
6. **Khi thay đổi secret:** `edit` để cập nhật nội dung, `rekey` để đổi khóa mã hóa; đồng bộ nguồn khóa CI và rà soát các phiên bản cũ.
7. **Phản ứng khi lộ:** thu hồi token/password gốc ở hệ thống cung cấp secret, không chỉ mã hóa lại file hoặc làm sạch working tree.

Ansible Vault phù hợp để lưu giữ secret dạng file cùng mã hạ tầng có kiểm soát, nhưng tổ chức có yêu cầu audit, cấp quyền tạm thời hoặc xoay khóa tự động có thể cần kết hợp thêm secret manager. `Vault` là một lớp bảo vệ dữ liệu, không phải toàn bộ hệ thống quản lý bí mật.

## 14. Bài tập tự thực hành

### Bài 1 — Tạo và xem file đã mã hóa

Tạo thư mục lab như phần 3, chạy `ansible-vault create --vault-id dev@prompt group_vars/all/vault.yml`. Nhập hai biến giả lập và đóng editor. Kiểm tra file trên đĩa có header Vault, sau đó dùng `ansible-vault view --vault-id dev@prompt ...` để xác nhận giá trị xuất hiện khi giải mã. Trả lời: file gốc có bị đổi thành plaintext sau `view` không?

### Bài 2 — Chỉnh sửa nội dung, không đổi khóa

Dùng `ansible-vault edit` sửa `vault_demo_api_token` từ giá trị thử nghiệm A sang B; bổ sung `vault_demo_service_key`. Chạy lại `view` và so sánh. Giải thích vì sao thao tác này không làm mật khẩu Vault thay đổi.

### Bài 3 — Nạp Vault vào playbook

Hoàn thành `inventory.ini`, `group_vars/all/main.yml` và `site.yml` như phần 7. Chạy `--syntax-check`, sau đó `ansible-playbook` với `--vault-id dev@prompt`. Thử chạy mà không cấp mật khẩu để quan sát thông báo lỗi và khôi phục lệnh đúng. Không thêm `debug` in token để kiểm tra.

### Bài 4 — Phân biệt encrypt và rekey

Tạo một file YAML **chỉ chứa dữ liệu giả** rồi dùng `ansible-vault encrypt` để chuyển nó thành ciphertext. Trên một file thử nghiệm khác, dùng `rekey` đổi mật khẩu Vault. Đối chiếu: thay đổi nào ảnh hưởng tới giá trị các biến bên trong và thay đổi nào chỉ ảnh hưởng đến mật khẩu dùng để mở file?

### Câu hỏi kiểm tra kiến thức

1. Vì sao nên dùng `ansible-vault edit` thay cho `ansible-vault decrypt` để cập nhật một file Vault?
2. `--vault-id dev@prompt` xác định điều gì? Nhãn `dev` có tự bảo đảm quyền truy cập chỉ thuộc môi trường development không?
3. Nếu `group_vars/all/vault.yml` đã được mã hóa, `ansible-playbook` có cần giải mã file ra đĩa trước khi chạy không?
4. Khi một task dùng secret để render template, Vault còn bảo vệ file kết quả trên managed host không? Bạn cần thiết kế thêm các biện pháp nào?
5. Sự khác biệt giữa đổi API token trong file (`edit`) và đổi mật khẩu dùng để mã hóa file (`rekey`) là gì?

## 15. Tài liệu tham khảo

- [Ansible Community Documentation — Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/vault.html): giới thiệu các loại nội dung có thể mã hóa và phạm vi bảo vệ.
- [Ansible Community Documentation — Encrypting content with Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/vault_encrypting_content.html): `create`, `view`, `edit`, `encrypt`, `decrypt`, `encrypt_string` và `rekey`.
- [Ansible Community Documentation — Using encrypted variables and files](https://docs.ansible.com/ansible/latest/vault_guide/vault_using_encrypted_content.html): cách dùng secret được mã hóa trong playbook.
- [Ansible Community Documentation — Managing Vault passwords](https://docs.ansible.com/ansible/latest/vault_guide/vault_managing_passwords.html): `--vault-id`, password file, nhiều vault ID và quản lý khóa.
- [Ansible Community Documentation — `ansible-vault` CLI](https://docs.ansible.com/ansible/latest/cli/ansible-vault.html): cú pháp tham số lệnh.

**Ghi nhớ:** `create` tạo file đã mã hóa, `view` kiểm tra nội dung mà không thay file nguồn, còn `edit` cập nhật nội dung rồi mã hóa lại. Hãy cấp mật khẩu qua kênh an toàn, dùng Vault trực tiếp trong playbook, kiểm soát những nơi giá trị đã giải mã có thể xuất hiện và phân biệt rõ sửa bí mật với xoay khóa Vault.
