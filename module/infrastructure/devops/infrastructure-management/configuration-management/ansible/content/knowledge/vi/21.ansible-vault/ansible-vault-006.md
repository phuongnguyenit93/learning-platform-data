# Sử dụng nhiều Vault ID cho các nhóm bí mật trong Ansible

Trong hạ tầng do Ansible quản lý, một playbook có thể cần mật khẩu cơ sở dữ liệu, token của ứng dụng, khóa cho dịch vụ giám sát và thông tin xác thực của nhiều môi trường. Nếu tất cả bí mật đều được mã hóa bằng **cùng một mật khẩu Vault**, người được phép sửa một nhóm bí mật có khả năng giải mã cả những nhóm khác. **Vault ID** giúp đặt tên cho từng danh tính mã hóa, cung cấp nhiều nguồn mật khẩu khi chạy Ansible và tổ chức bí mật theo mục đích sử dụng.

Bài học thuộc chương **Ansible Vault**, trong module quản lý hạ tầng bằng Ansible: từ inventory, playbook, module và biến Jinja2 đến roles, collections, kiểm tra thay đổi trước khi áp dụng và vận hành nhiều máy nhất quán. Nội dung tập trung vào **nhiều Vault ID cho các nhóm bí mật**: cách thiết kế, tạo dữ liệu mã hóa, chạy playbook, kiểm tra, xoay vòng mật khẩu và tránh những nhầm lẫn về ranh giới bảo mật.

## 1. Bạn sẽ làm được gì sau bài này?

- Giải thích sự khác biệt giữa **Vault ID (nhãn)**, **mật khẩu Vault** và **tệp/giá trị được mã hóa**.
- Lựa chọn cách phân nhóm bí mật theo môi trường, hệ thống hoặc trách nhiệm vận hành.
- Sử dụng nhiều tùy chọn `--vault-id` khi tạo tệp, chỉnh sửa, chạy playbook và kiểm tra cấu hình.
- Phối hợp Vault ID với cấu trúc `group_vars`, inventory, roles và Execution Environment mà không nhầm lẫn phạm vi biến.
- Biết cách dùng nguồn mật khẩu tương tác, tệp mật khẩu và chương trình cung cấp mật khẩu cho CI/CD.
- Xoay vòng mật khẩu, xử lý lỗi giải mã và nhận diện các giới hạn của Ansible Vault.

## 2. Vì sao cần nhiều Vault ID?

Giả sử đội DevOps vận hành ba nhóm:

| Nhóm bí mật | Ví dụ | Người/quy trình cần truy cập |
| --- | --- | --- |
| `app` | API token, thông tin xác thực dịch vụ ứng dụng | Nhóm triển khai ứng dụng |
| `database` | Mật khẩu tài khoản database, thông tin kết nối nhạy cảm | Nhóm cơ sở dữ liệu và dịch vụ được ủy quyền |
| `monitoring` | Token gửi metrics hoặc tích hợp giám sát | Nhóm vận hành giám sát |

Một mật khẩu chung khiến việc phân quyền và đổi mật khẩu trở nên khó khăn. Với ba Vault ID, mỗi nhóm có thể sử dụng **mật khẩu riêng**:

~~~text
                Ansible controller / Execution Environment
                                  |
                 +----------------+----------------+
                 |                |                |
          ID: app           ID: database    ID: monitoring
          password A        password B      password C
                 |                |                |
       app/vault.yml    database/vault.yml  monitoring/vault.yml
                 |                |                |
                 +----------------+----------------+
                                  |
                     Playbook / role cần bí mật
                                  |
                  Managed nodes, API hoặc dịch vụ
~~~

Điều này giúp vận hành theo nguyên tắc **chỉ cấp mật khẩu cần thiết**. Ví dụ pipeline chỉ triển khai ứng dụng không cần giữ mật khẩu Vault của nhóm giám sát nếu không đọc dữ liệu của nhóm đó.

**Giới hạn cần nhớ:** Vault ID chỉ là **nhãn nhận diện** dùng cho quá trình mã hóa/giải mã; bản thân nhãn không phải cơ chế phân quyền, danh tính người dùng hay một chính sách ACL. Ranh giới truy cập thật phụ thuộc vào **mật khẩu khác nhau**, nơi lưu mật khẩu, quyền chạy playbook và quyền đọc dữ liệu sau khi giải mã.

## 3. Cơ chế Vault ID hoạt động thế nào?

Ansible Vault mã hóa nội dung dữ liệu để lưu ở trạng thái được bảo vệ (*encryption at rest*). Cú pháp thông thường:

~~~bash
ansible-vault create --vault-id app@prompt inventory/group_vars/app/vault.yml
~~~

Trong `app@prompt`:

- `app` là **Vault ID label** (nhãn, có thể đặt theo nhóm nghiệp vụ như `dev`, `prod`, `database`).
- `@` tách nhãn với nguồn cung cấp mật khẩu.
- `prompt` yêu cầu người vận hành nhập mật khẩu qua lời nhắc tương tác.

Tùy chọn tổng quát:

~~~text
--vault-id <nhan>@<nguon-mat-khau>
~~~

Một số nguồn mật khẩu thường dùng:

| Ví dụ | Ý nghĩa | Phù hợp |
| --- | --- | --- |
| `--vault-id app@prompt` | Hỏi mật khẩu của nhãn `app` trong terminal | Máy phát triển, vận hành thủ công |
| `--vault-id database@/run/secrets/vault-database` | Đọc mật khẩu từ tệp ở đường dẫn chỉ định | CI runner/EE được cấp tệp bí mật bảo vệ |
| `--vault-id monitoring@./get-monitoring-password` | Gọi chương trình thực thi để lấy mật khẩu | Tích hợp nguồn bí mật bên ngoài |

Tên nhãn có thể khác tên thư mục hoặc nhóm inventory, nhưng **nên đặt nhất quán** để người vận hành dễ biết mật khẩu nào cần dùng.

### 3.1. Nhãn xuất hiện trong dữ liệu mã hóa

Tệp được mã hóa bằng Vault ID có thể có dòng đầu như sau:

~~~text
$ANSIBLE_VAULT;1.2;AES256;app
~~~

Đây là **header minh họa**, chưa phải tệp mã hóa hoàn chỉnh. Thành phần `app` trong header cho Ansible biết nhãn đã dùng khi mã hóa; những dòng tiếp theo là dữ liệu ciphertext. Không coi nhãn là bí mật: người đọc repository có thể nhìn thấy nó mà không biết mật khẩu.

### 3.2. Ansible chọn mật khẩu khi giải mã

Khi nhận nhiều tùy chọn `--vault-id`, Ansible có thể sử dụng nhiều nguồn mật khẩu. Mặc định, Ansible ưu tiên thử bí mật có **nhãn khớp** với dữ liệu mã hóa, sau đó có thể thử những bí mật khác đã được cung cấp. Vì vậy:

- **Nhãn khớp giúp chọn đúng mật khẩu nhanh và dễ hiểu.**
- **Nhãn không tự ngăn dùng mật khẩu của nhãn khác** nếu cơ chế thử mật khẩu được phép và chúng tình cờ trùng nhau.
- Có thể cấu hình `vault_id_match = True` để chỉ thử nguồn mật khẩu có nhãn phù hợp, khi dùng dữ liệu Vault có nhãn. Cần kiểm tra và chuẩn hóa dữ liệu cũ trước khi bật quy tắc nghiêm ngặt này.

Ví dụ cấu hình `ansible.cfg`:

~~~ini
[defaults]
vault_id_match = True
~~~

Thiết lập này giúp bắt sai nhãn sớm hơn, nhưng **không thay thế** việc tách mật khẩu, giới hạn quyền đọc nguồn mật khẩu và kiểm soát quyền truy cập môi trường chạy.

## 4. Thiết kế cấu trúc bí mật cho nhiều nhóm

Ví dụ một dự án có hai nhóm máy `app` và `database`, mỗi nhóm dùng một mật khẩu Vault độc lập:

~~~text
ansible-project/
├── ansible.cfg
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       ├── app/
│       │   ├── vars.yml
│       │   └── vault.yml         # Mã hóa với Vault ID app
│       └── database/
│           ├── vars.yml
│           └── vault.yml         # Mã hóa với Vault ID database
└── site.yml
~~~

Trong `inventory/hosts.yml`:

~~~yaml
all:
  children:
    app:
      hosts:
        app01.example.invalid:
    database:
      hosts:
        db01.example.invalid:
~~~

Hai hostname trên chỉ để minh họa; khi áp dụng thực tế, hãy thay bằng host có thể truy cập qua connection plugin phù hợp.

Các tệp `vars.yml` chứa cấu hình **không nhạy cảm**, ví dụ:

~~~yaml
# inventory/group_vars/app/vars.yml
app_http_port: 8080
app_db_host: db01.example.internal
~~~

~~~yaml
# inventory/group_vars/database/vars.yml
database_port: 5432
~~~

Các tệp `vault.yml` sẽ chứa dữ liệu nhạy cảm và được mã hóa **toàn bộ**, chẳng hạn nội dung logic:

~~~yaml
# Nội dung nhập trong trình soạn thảo trước khi Vault mã hóa:
# inventory/group_vars/app/vault.yml
vault_app_api_token: "<gia-tri-bi-mat-cua-app>"
~~~

~~~yaml
# Nội dung nhập trong trình soạn thảo trước khi Vault mã hóa:
# inventory/group_vars/database/vault.yml
vault_database_admin_password: "<gia-tri-bi-mat-cua-database>"
~~~

Các chuỗi trong dấu ngoặc nhọn là **placeholder** để giảng giải, không phải bí mật thật. Sau khi lưu bằng `ansible-vault create`, tệp chứa ciphertext, không chứa YAML đọc được như các đoạn mẫu trên.

**Phân biệt hai cơ chế:** `group_vars/app` quyết định **host nào nhận biến** theo inventory; Vault ID `app` quyết định **nguồn mật khẩu nào dùng để mã hóa và giải mã**. Tên giống nhau là quy ước quản lý có chủ đích, **không có cơ chế tự động ánh xạ Vault ID sang inventory group**.

## 5. Tạo từng tệp với Vault ID tương ứng

Từ thư mục dự án đã chuẩn bị, chạy:

~~~bash
# Tạo tệp mã hóa cho nhóm ứng dụng
ansible-vault create --vault-id app@prompt inventory/group_vars/app/vault.yml

# Tạo tệp mã hóa cho nhóm database, dùng mật khẩu khác
ansible-vault create --vault-id database@prompt inventory/group_vars/database/vault.yml
~~~

Mỗi lệnh yêu cầu mật khẩu Vault và mở trình soạn thảo. Nhập các biến ở mục 4 vào đúng tệp rồi lưu/thoát trình soạn thảo. Sử dụng **mật khẩu độc lập, đủ mạnh** cho từng nhãn. Không nhập mật khẩu Vault vào nội dung YAML: mật khẩu Vault chỉ được cung cấp tại prompt hoặc nguồn mật khẩu chuyên dụng.

Khi chỉnh sửa bí mật trong một tệp đã mã hóa:

~~~bash
ansible-vault edit --vault-id app@prompt inventory/group_vars/app/vault.yml
ansible-vault edit --vault-id database@prompt inventory/group_vars/database/vault.yml
~~~

Ansible giải mã nội dung tạm thời để chỉnh sửa, rồi mã hóa lại khi lưu. Vì vậy máy vận hành và trình soạn thảo vẫn phải đáng tin cậy: tránh lưu bản sao plaintext, backup hoặc swap không được bảo vệ.

Nếu chỉ cần kiểm tra bằng mắt trong môi trường được phép:

~~~bash
ansible-vault view --vault-id app@prompt inventory/group_vars/app/vault.yml
~~~

Lệnh `view` đưa nội dung đã giải mã ra terminal; **không** chạy trong pipeline có log công khai, không chuyển output sang log hoặc tệp không được bảo vệ.

## 6. Sử dụng nhiều Vault ID khi chạy playbook

Giả sử `site.yml` có hai play, mỗi play cấu hình một nhóm máy và cần biến riêng:

~~~yaml
---
- name: Kiểm tra đầu vào bí mật của nhóm ứng dụng
  hosts: app
  gather_facts: false
  tasks:
    - name: Xác nhận token ứng dụng đã được cung cấp
      ansible.builtin.assert:
        that:
          - vault_app_api_token is defined
          - (vault_app_api_token | default('') | length) > 0
        fail_msg: "Thiếu token ứng dụng"
      no_log: true

- name: Kiểm tra đầu vào bí mật của nhóm database
  hosts: database
  gather_facts: false
  tasks:
    - name: Xác nhận mật khẩu database đã được cung cấp
      ansible.builtin.assert:
        that:
          - vault_database_admin_password is defined
          - (vault_database_admin_password | default('') | length) > 0
        fail_msg: "Thiếu mật khẩu database"
      no_log: true
~~~

Hai task `assert` ở đây **chỉ kiểm tra có đầu vào bí mật**, chưa cấu hình hệ thống. Khi viết role thực tế, truyền biến Vault cho module chuyên dụng, đặt `no_log: true` trên những task có thể vô tình in bí mật và hạn chế xuất biến bằng `debug` hoặc thông báo lỗi.

Chạy cả hai nhóm bằng hai Vault ID:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml --vault-id app@prompt --vault-id database@prompt
~~~

Ansible có thể yêu cầu nhập hai mật khẩu và giải mã dữ liệu cần thiết khi tải biến/task. Nếu chỉ triển khai nhóm `app`, bạn có thể giới hạn host và chỉ cung cấp danh tính phù hợp:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml --limit app --vault-id app@prompt
~~~

Lệnh giới hạn này phù hợp **khi playbook và các role/plugin thực sự chỉ cần dữ liệu mã hóa của nhóm `app`**. Nếu một task trên `app` đọc bí mật từ `database` qua `hostvars`, `include_vars`, lookup hoặc luồng khác, vẫn cần khả năng giải mã dữ liệu đó.

**Lưu ý quan trọng:** cấp cả hai mật khẩu giúp playbook có khả năng giải mã hai nhóm, nhưng nó không có nghĩa Ansible luôn phải đọc mọi tệp Vault trong dự án. Việc nạp biến phụ thuộc vào inventory, hosts, các play, role và cách sử dụng `vars_files`, `include_vars` hoặc lookup.

## 7. Mã hóa từng giá trị với `encrypt_string`

Ngoài mã hóa cả tệp, Ansible Vault hỗ trợ mã hóa **một giá trị** để nhúng trong YAML chứa cả biến thường và biến bí mật:

~~~bash
ansible-vault encrypt_string --vault-id app@prompt --stdin-name vault_app_api_token
~~~

Sau khi chạy, nhập giá trị bí mật qua **stdin** theo hướng dẫn của lệnh và kết thúc nhập. Lệnh in ra một cấu trúc YAML dạng:

~~~yaml
vault_app_api_token: !vault |
  $ANSIBLE_VAULT;1.2;AES256;app
  ...du-lieu-da-ma-hoa...
~~~

Đây chỉ là **mẫu hình dạng**: dòng dữ liệu rút gọn ở trên không phải ciphertext hợp lệ. Khi dùng thực tế, hãy sao chép toàn bộ output hợp lệ vào YAML cần quản lý.

Ưu và nhược điểm:

| Cách mã hóa | Khi nào phù hợp | Điểm cần lưu ý |
| --- | --- | --- |
| **Cả tệp `vault.yml`** | Nhiều bí mật cùng nhóm/cùng người phụ trách | Khó xem diff của từng khóa; `ansible-vault edit/view` áp dụng trực tiếp cho tệp |
| **Một biến `!vault`** | Muốn giữ cấu trúc YAML thông thường và chỉ mã hóa các giá trị nhạy cảm | Tên biến, cấu trúc và dữ liệu khác vẫn hiển thị; thao tác `edit/view` trên cả tệp YAML hỗn hợp không giống tệp Vault mã hóa toàn bộ |

Đặc biệt, **Vault ID của một giá trị `!vault` không quyết định phạm vi biến**. Cùng một tệp YAML có thể chứa các giá trị được mã hóa bởi nhiều nhãn, nhưng vận hành và xoay vòng thường dễ quản lý hơn nếu tách rõ nhóm bí mật.

Không truyền secret trực tiếp dưới dạng tham số dòng lệnh nếu có thể tránh, vì shell history, danh sách tiến trình hoặc hệ thống ghi log có thể lưu lại giá trị đó. Ưu tiên nhập qua stdin an toàn, prompt hoặc cơ chế lấy bí mật phù hợp.

## 8. Cung cấp nhiều mật khẩu trong CI/CD và Execution Environment

Người vận hành có thể dùng `@prompt`; pipeline không tương tác thường cần nguồn mật khẩu không phụ thuộc nhập tay. Ví dụ, runner đã được cấp hai tệp mật khẩu ở **ngoài repository**:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@/run/secrets/ansible-vault-app \
  --vault-id database@/run/secrets/ansible-vault-database
~~~

Đây là cú pháp shell nhiều dòng cho môi trường Linux. Đường dẫn `/run/secrets/...` chỉ là ví dụ; nguồn bí mật phải do cơ chế đáng tin cậy của runner hoặc container tạo ra với quyền truy cập thích hợp. Nếu chạy trên Windows/PowerShell, dùng lệnh một dòng hoặc ký tự xuống dòng phù hợp với shell.

### 8.1. Mật khẩu có thể đến từ chương trình cung cấp mật khẩu

Ansible hỗ trợ nguồn Vault ID là chương trình thực thi để lấy mật khẩu khi chạy. Điều này phù hợp khi CI được phép đọc bí mật từ secret manager:

~~~bash
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@./get-app-vault-password \
  --vault-id database@./get-database-vault-password
~~~

Các đường dẫn ở trên chỉ là ví dụ **giao diện**: chương trình phải tồn tại, thực thi được và xuất mật khẩu đúng giao thức Ansible hỗ trợ. Thiết kế script để trả mật khẩu qua stdout mà không kèm log/trạng thái phụ; không in mật khẩu vào CI log, không hardcode trong script được commit. Secret manager và quyền của runner phải được quản lý độc lập với nội dung Vault.

### 8.2. Những điều cần kiểm soát trong CI

- **Chỉ cấp những mật khẩu pipeline thực sự cần.** Một job chỉ triển khai app không nên có mật khẩu database nếu không dùng.
- **Tách quyền truy cập theo môi trường.** Runner development không được mặc nhiên có quyền đọc mật khẩu production.
- **Giữ mật khẩu ngoài Git.** Không commit tệp password, cache, script chứa secret hay output giải mã.
- **Giới hạn log và artifact.** Tác vụ có biến bí mật cần `no_log: true`; kiểm tra template render, callback plugin, stdout/stderr và log của công cụ ngoài.
- **Khóa phiên bản công cụ.** Test việc giải mã và nạp biến với bản ansible-core, collection và image EE mà pipeline đang dùng.
- **Đảm bảo nguồn bí mật có mặt trong EE.** Đường dẫn tệp trên host runner không tự xuất hiện trong container nếu không được mount/cấp vào môi trường chạy.

Ansible Vault **bảo vệ dữ liệu khi lưu trữ**. Khi playbook chạy, Ansible cần giải mã để dùng bí mật; Vault không tự bảo vệ bí mật khỏi một task in ra stdout, một máy điều khiển bị xâm nhập hoặc một người có mật khẩu giải mã.

## 9. Quản lý nhiều Vault ID trong cấu hình Ansible

Khi dự án luôn dùng cùng một bộ Vault ID, có thể cấu hình danh sách danh tính để giảm việc lặp tùy chọn CLI:

~~~ini
# ansible.cfg - ví dụ dành cho runner có nguồn mật khẩu hợp lệ
[defaults]
vault_identity_list = app@/run/secrets/ansible-vault-app, database@/run/secrets/ansible-vault-database
vault_id_match = True
~~~

Không đặt mật khẩu thực trong `ansible.cfg`. Chỉ cấu hình **nhãn và đường dẫn nguồn mật khẩu**; các tệp/script cung cấp mật khẩu cần được cấp bằng cơ chế bảo mật riêng. Môi trường phát triển và CI có thể dùng cấu hình khác nhau, miễn nhãn được sử dụng nhất quán.

Trong thực tế, truyền `--vault-id` trực tiếp từ pipeline thường dễ quan sát chính xác runner nào được cấp loại bí mật nào. Cấu hình tập trung thuận tiện khi nhiều playbook cùng dùng một bộ danh tính, nhưng cần quản lý quyền đọc nguồn mật khẩu tương ứng.

Nếu bật `vault_id_match = True`, hãy kiểm tra các tệp Vault cũ không có nhãn hoặc có nhãn chưa thống nhất. Cơ chế khớp nhãn nghiêm ngặt có thể khiến một tệp trước đây giải mã được nhờ thử nhiều mật khẩu nay bị từ chối.

## 10. Xoay vòng mật khẩu và đổi Vault ID

Xoay vòng là yêu cầu thực tế khi thành viên rời nhóm, nghi ngờ lộ mật khẩu hoặc theo lịch bảo mật. Đổi tên nhãn **không** tương đương đổi mật khẩu; cần **rekey**, tức giải mã bằng mật khẩu cũ và mã hóa lại bằng mật khẩu mới.

### 10.1. Đổi mật khẩu nhưng giữ nguyên nhãn

Với tệp mã hóa toàn bộ bằng `app`:

~~~bash
ansible-vault rekey \
  --vault-id app@prompt \
  --new-vault-id app@prompt \
  inventory/group_vars/app/vault.yml
~~~

Lệnh dùng mật khẩu cũ để đọc và mật khẩu mới để mã hóa lại. Vì cả hai dùng nhãn `app`, header vẫn thuộc nhóm `app` nhưng bí mật mở khóa đã đổi. Đây là ví dụ tương tác; khi chạy thực tế, kiểm tra prompt và các tệp đã được rekey trước khi vô hiệu hóa nguồn mật khẩu cũ.

### 10.2. Chuyển một tệp từ nhãn cũ sang nhãn mới

Nếu có tệp đã mã hóa bằng nhãn `legacy` và muốn chuyển vào nhóm `database`:

~~~bash
ansible-vault rekey \
  --vault-id legacy@prompt \
  --new-vault-id database@prompt \
  inventory/group_vars/database/vault.yml
~~~

Lệnh trên áp dụng cho **tệp hiện đang có header `legacy`**, không phải tệp `database` mới tạo ở mục 5. Khi chuyển nhóm, phải cập nhật nguồn mật khẩu trong CI, tài liệu vận hành và các quy trình triển khai có liên quan.

### 10.3. Quy trình xoay vòng an toàn

1. Thống kê các tệp và giá trị mã hóa thuộc nhãn cần thay; kiểm tra các pipeline/role phụ thuộc.
2. Cấp mật khẩu mới qua secret manager hoặc nguồn an toàn; bảo đảm người phụ trách có thể dùng cả mật khẩu cũ và mới trong giai đoạn chuyển đổi.
3. Rekey từng **tệp Vault mã hóa toàn bộ** và kiểm tra lại khả năng giải mã bằng mật khẩu mới.
4. Với các biến `!vault` nhúng trong tệp thường, xử lý từng giá trị mã hóa theo quy trình phù hợp; đừng giả định `ansible-vault rekey` trực tiếp trên cả tệp YAML thường sẽ chuyển toàn bộ biến `!vault`.
5. Cập nhật CI/EE và runner, thử playbook trên inventory kiểm soát, sau đó thu hồi nguồn mật khẩu cũ.
6. Theo dõi những bản sao tệp mã hóa, bản backup và thời điểm triển khai để tránh pipeline cũ tiếp tục cần mật khẩu đã bị thu hồi.

**Quan trọng:** xoay vòng mật khẩu Vault chỉ thay đổi khóa giải mã **dữ liệu lưu trong Vault**. Nó không tự xoay vòng token API, mật khẩu database hay credential thực được lưu bên trong. Nếu bí mật bên trong đã lộ, phải thu hồi và thay chính bí mật đó ở dịch vụ liên quan, rồi mã hóa giá trị mới.

## 11. Kiểm tra thay đổi mà không tiết lộ bí mật

Ngay cả khi chỉ kiểm tra cú pháp hoặc mô phỏng thay đổi, Ansible vẫn có thể cần giải mã biến trước khi chạy task. Cung cấp đúng các Vault ID và áp dụng quy trình kiểm tra phù hợp:

~~~bash
# Phân tích cú pháp theo bộ mật khẩu dự kiến
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@prompt \
  --vault-id database@prompt \
  --syntax-check

# Kiểm tra dự kiến thay đổi trên môi trường được phép
ansible-playbook -i inventory/hosts.yml site.yml \
  --vault-id app@prompt \
  --vault-id database@prompt \
  --check --diff
~~~

`--syntax-check` không thay cho kiểm tra giải mã ở mọi nhánh runtime; `--check` mô phỏng tác động với giới hạn hỗ trợ của từng module. Cả hai tùy chọn không làm mất nhu cầu bảo vệ dữ liệu bí mật: một template chứa credential có thể xuất hiện trong output diff của công cụ/module nếu không được che phù hợp.

Khi task thao tác dữ liệu nhạy cảm, sử dụng `no_log: true` một cách có chủ đích, tránh debug/ghi biến và thử nghiệm trong môi trường hạn chế quyền. Không biến `--diff` thành một cách công bố bí mật trong CI.

## 12. Sự cố thường gặp và cách xử lý

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| Lỗi «no vault secrets found» | Không cung cấp nguồn mật khẩu phù hợp | Kiểm tra `--vault-id`, `vault_identity_list` và môi trường CI |
| «Decryption failed» | Mật khẩu sai, dữ liệu hỏng hoặc nhãn không khớp khi bật match | Xác minh header, nhãn, đúng nguồn mật khẩu và tệp ciphertext |
| Cung cấp `app@prompt` nhưng tệp `database` vẫn giải mã được | Hai mật khẩu trùng nhau hoặc cơ chế thử các nguồn khác đang bật | Tách mật khẩu và cân nhắc `vault_id_match = True` |
| Chạy `--limit app` vẫn đòi mật khẩu database | Playbook/vars_files/role/lookup vẫn tải biến hoặc ciphertext thuộc database | Lần theo nơi load biến, `hostvars`, `include_vars` và task được thực thi |
| Máy cá nhân chạy được nhưng CI không giải mã | Runner/EE thiếu tệp password hoặc đường dẫn không có trong container | Kiểm tra mount, quyền file, phiên bản Ansible và câu lệnh thực tế |
| Đã rekey nhưng pipeline vẫn lỗi | CI dùng mật khẩu cũ hoặc bản ciphertext khác | Kiểm tra đồng bộ nguồn bí mật, bản triển khai và lịch sử artifact |
| Không thể dùng `ansible-vault edit` với YAML chứa `!vault` | Đây là tệp YAML thường có biến mã hóa riêng lẻ | Chỉnh sửa YAML và mã hóa lại từng giá trị `!vault` |

Một cách điều tra có hệ thống:

1. Xác định **tệp hoặc giá trị** bị lỗi và nó thuộc nhãn Vault nào; nhìn header mã hóa, không in nội dung plaintext.
2. Xác minh playbook/inventory/role nào đang tải dữ liệu đó, kể cả các biến của nhóm host không ngờ tới.
3. Kiểm tra runner/controller/EE được cấp đúng nguồn mật khẩu hay không. Tránh chạy lệnh in mật khẩu ra terminal để «test nhanh».
4. Đối chiếu cấu hình `vault_id_match`, các danh tính đã cung cấp và khả năng mật khẩu bị dùng chung giữa các nhãn.
5. Sửa nguồn mật khẩu hoặc bố cục nạp biến; chạy lại ở môi trường được phép, sau đó ghi nhận cách xử lý để các lần triển khai sau nhất quán.

## 13. Các nguyên tắc thiết kế nên áp dụng

### 13.1. Chọn nhóm theo ranh giới truy cập thật

Nhóm theo môi trường (`dev`, `staging`, `prod`) phù hợp khi đội vận hành và CI được phân quyền theo môi trường. Nhóm theo hệ thống (`database`, `app`, `monitoring`) phù hợp khi các nhóm có người giữ mật khẩu riêng. Có thể kết hợp tên như `prod_database`, `prod_app` khi cả môi trường lẫn bộ phận phụ trách đều quan trọng, nhưng tránh tạo quá nhiều ID khiến việc cấp phát khó kiểm soát.

### 13.2. Đặt tên biến bí mật rõ ràng

Sử dụng tên có tiền tố như `vault_app_api_token`, `vault_database_admin_password` để tránh trùng biến giữa inventory và role. Trong role có thể ánh xạ sang tên biến công khai rõ nghĩa:

~~~yaml
- name: Cấu hình ứng dụng với biến đã được Ansible giải mã
  hosts: app
  roles:
    - role: company.application.configure
      vars:
        application_api_token: "{{ vault_app_api_token }}"
~~~

Đây là **mẫu minh họa**: role `company.application.configure` cần tồn tại trong collection hoặc đường dẫn role tương ứng và tự bảo vệ việc log credential. Tên biến có tiền tố `vault_` chỉ là quy ước đặt tên, không khiến giá trị tự động được mã hóa.

### 13.3. Tách quản lý mật khẩu khỏi mã nguồn

Chỉ đưa **ciphertext** vào kho mã nếu chính sách cho phép. Không lưu vault password, mật khẩu của dịch vụ, log giải mã hoặc bản sao plaintext cùng repository. Bảo vệ thư mục temp, cache, backup và quyền truy cập máy điều khiển; quy trình review phải tránh paste dữ liệu nhạy cảm.

### 13.4. Hiểu đúng ranh giới bảo mật

Người có đủ quyền chạy Ansible cùng mật khẩu Vault có thể lấy được plaintext trong thời gian chạy. Vault ID giúp vận hành **nhiều khóa giải mã**, nhưng không tự cấp quyền theo user, tự audit hành vi hay tự thu hồi API token sau khi giải mã. Với yêu cầu kiểm toán hoặc lấy bí mật động, cân nhắc tích hợp secret manager bên ngoài qua lookup/plugin thích hợp.

## 14. Tình huống áp dụng thực tế

Đội vận hành có hai pipeline: **Deploy App** và **Migrate Database**. Ban đầu mỗi job giữ chung mật khẩu Vault, nên đội ứng dụng vô tình được quyền giải mã mật khẩu quản trị database dù không dùng đến. Nhóm chuyển sang thiết kế:

- File bí mật cho app được mã hóa dưới nhãn `app`, mật khẩu chỉ cấp cho job Deploy App.
- File bí mật cho database được mã hóa dưới nhãn `database`, mật khẩu chỉ cấp cho job Migrate Database.
- Job tổng hợp được phê duyệt mới nhận cả hai Vault ID; job thông thường chỉ nhận đúng một ID.
- Tệp mật khẩu nằm trong secret store của CI hoặc vùng được mount an toàn vào EE, không có trong repository.
- Khi đổi thành viên hoặc nghi ngờ lộ quyền, nhóm rekey đúng tập tệp bị ảnh hưởng, thu hồi quyền đọc nguồn mật khẩu cũ và rà soát các credential bên trong nếu có nguy cơ bị tiết lộ.

Kết quả là cấu trúc playbook và inventory vẫn có thể dùng chung, trong khi quyền giải mã được chia theo nhiệm vụ vận hành. Việc triển khai trên nhiều host trở nên nhất quán hơn vì mỗi môi trường có nguồn mật khẩu và quy trình kiểm tra rõ ràng.

## 15. Bài tập thực hành

1. **Tạo hai Vault ID:** Xây dựng inventory gồm `app` và `database`; tạo hai tệp `group_vars/<group>/vault.yml` bằng `ansible-vault create` với mật khẩu riêng. Kiểm tra header mã hóa mà không tiết lộ nội dung.
2. **Thử đủ và thiếu mật khẩu:** Chạy playbook mẫu với cả hai `--vault-id`, sau đó cố tình bỏ một ID khi chạy play cần cả hai nhóm. Ghi nhận lỗi và giải thích nguyên nhân.
3. **Thử giới hạn host:** Chạy `--limit app` và chỉ cấp mật khẩu `app`. Thêm một `vars_files` hoặc `include_vars` cần bí mật database rồi giải thích vì sao khi đó lệnh có thể cần thêm ID.
4. **So sánh hai cách mã hóa:** Tạo một tệp Vault mã hóa toàn bộ và một YAML thường có một giá trị `!vault` từ `encrypt_string`. So sánh nội dung có thể nhìn thấy trong repository và cách cập nhật bí mật.
5. **Thử chính sách khớp nhãn:** Với dữ liệu thử, tìm hiểu sự khác biệt khi `vault_id_match` bật/tắt, đặc biệt nếu hai nhãn vô tình dùng cùng mật khẩu. Chỉ dùng dữ liệu thử, không dùng bí mật sản xuất.
6. **Lập kế hoạch rekey:** Mô tả trình tự xoay vòng mật khẩu `database`, cập nhật CI và xác minh không pipeline nào còn phụ thuộc vào mật khẩu cũ.

## 16. Tự kiểm tra kiến thức

**Hỏi:** Đặt một tệp vào thư mục `group_vars/database` có tự khiến Ansible mã hóa nó bằng Vault ID `database` không?

**Đáp:** Không. Inventory xác định phạm vi biến; thao tác mã hóa phải chỉ định Vault ID bằng `ansible-vault`. Tên thư mục và nhãn giống nhau chỉ là một quy ước tổ chức.

**Hỏi:** Vì sao một playbook cần truyền hai tùy chọn `--vault-id`?

**Đáp:** Vì trong luồng thực thi, Ansible cần giải mã dữ liệu thuộc hai nhóm sử dụng mật khẩu khác nhau. Mỗi `--vault-id` cung cấp một nguồn mật khẩu có nhãn.

**Hỏi:** Bật `vault_id_match = True` có biến nhãn thành một cơ chế phân quyền tuyệt đối không?

**Đáp:** Không. Thiết lập này giúp giới hạn việc thử mật khẩu theo nhãn, còn bảo mật thật vẫn phụ thuộc mật khẩu độc lập, cách cấp quyền cho nguồn mật khẩu và an toàn của môi trường chạy.

**Hỏi:** Dùng `ansible-vault rekey` có đổi mật khẩu tài khoản database nằm trong tệp không?

**Đáp:** Không. Rekey đổi mật khẩu để **giải mã tệp Vault**; mật khẩu tài khoản database bên trong giữ nguyên cho đến khi bạn thay đổi nó ở database và cập nhật nội dung được mã hóa.

**Ghi nhớ:** Tổ chức nhiều Vault ID là quản lý **nhiều nguồn mật khẩu giải mã** có nhãn rõ ràng. Kết hợp chúng với inventory, `group_vars`, roles, CI/CD và quy trình rekey giúp Ansible vận hành nhóm bí mật tách biệt, nhưng vẫn phải bảo vệ plaintext, nhật ký và quyền đọc secret trong toàn bộ vòng đời triển khai.
