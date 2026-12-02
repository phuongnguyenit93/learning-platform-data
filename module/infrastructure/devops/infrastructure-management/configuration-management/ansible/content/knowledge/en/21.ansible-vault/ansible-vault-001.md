# Phạm vi bảo vệ dữ liệu lưu trữ của Ansible Vault

Khi dùng Ansible để quản lý nhiều máy, playbook thường cần dữ liệu nhạy cảm: mật khẩu cơ sở dữ liệu, token API, khóa ứng dụng, chứng chỉ hoặc biến kết nối. Nếu ghi trực tiếp các giá trị này trong YAML không mã hóa, người có quyền đọc repository, bản sao lưu hoặc thư mục dự án có thể nhìn thấy chúng. **Ansible Vault** cung cấp cách mã hóa nội dung tệp hoặc giá trị biến để lưu chúng cùng mã nguồn tự động hóa mà không để lộ bản rõ ngay trong các tệp đã mã hóa.

Nhưng phạm vi của Vault có giới hạn rất cụ thể: **Vault chủ yếu bảo vệ dữ liệu khi đang được lưu trữ dưới dạng mã hóa (*data at rest*)**. Khi Ansible thực thi playbook, nó phải giải mã dữ liệu để sử dụng. Từ thời điểm đó, việc giữ bí mật còn phụ thuộc vào các task, module, kết nối, hệ điều hành, log và quyền truy cập của môi trường vận hành.

Bài này thuộc chương **Ansible Vault** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, gắn với mục tiêu tự động hóa cấu hình hạ tầng qua inventory, playbook, biến Jinja2, roles, collections và vận hành nhiều máy nhất quán. Mục tiêu là hiểu chính xác điều Vault bảo vệ, điều Vault **không** bảo vệ và cách thiết kế luồng xử lý bí mật trong thực tế.

Sau bài học, bạn có thể:

- Giải thích lý do phải mã hóa bí mật trong tệp được lưu trên đĩa hoặc đưa vào Git.
- Phân biệt **tệp Vault mã hóa toàn bộ** và **biến mã hóa bằng `encrypt_string`**.
- Nhận diện các giai đoạn bí mật được giải mã, có thể đi vào log hoặc được ghi xuống máy đích.
- Hiểu vai trò và giới hạn của mật khẩu Vault, **vault ID** và quyền truy cập hệ thống.
- Thiết kế quy trình lưu trữ, giải mã khi chạy, kiểm soát đầu ra và xử lý sự cố lộ bí mật.

## 1. “Data at rest” trong luồng Ansible là gì?

Với một playbook triển khai ứng dụng, dữ liệu nhạy cảm có thể đi qua các giai đoạn:

```mermaid
flowchart TD
    A["Tệp/biến Vault đã mã hóa<br/>trong repository hoặc ổ đĩa"] --> B["Ansible controller đọc dữ liệu"]
    K["Nguồn cấp mật khẩu Vault<br/>(prompt, secret manager, file được bảo vệ)"] --> B
    B --> C["Ansible giải mã để sử dụng<br/>trong quá trình chạy"]
    C --> D["Task, template, module, plugin"]
    D --> E["Kết nối đến managed node"]
    E --> F["Tiến trình hoặc tệp trên máy đích"]
    D --> G["Kết quả task, callback, log, CI artifacts"]
```

Ở bước **A**, tệp hoặc giá trị biến được lưu dưới dạng ciphertext; người không có khóa giải mã thích hợp thường không thể đọc nội dung bí mật từ tệp này. Đây là phần mà Vault được thiết kế để xử lý.

Từ bước **C** trở đi, bí mật có thể tồn tại dưới dạng bản rõ trong bộ nhớ của controller, trong dữ liệu được module xử lý, trên managed node hoặc trong kết quả thực thi. Ansible Vault **không tự động mã hóa lại** tất cả các bản sao phát sinh từ quá trình sử dụng.

Vì vậy phải phân biệt ba câu hỏi:

1. **Bí mật nằm ở đâu khi chưa chạy playbook?** Ví dụ: tệp YAML trong Git, bản sao lưu, thư mục làm việc trên controller.
2. **Ai hoặc tiến trình nào giải mã được bí mật?** Ví dụ: người vận hành có mật khẩu Vault, runner CI được cấp secret.
3. **Bí mật xuất hiện ở đâu sau khi giải mã?** Ví dụ: template cấu hình, biến task, stdout, log, tệp trên managed node.

Vault trả lời chủ yếu cho câu hỏi thứ nhất. Hai câu hỏi sau cần các biện pháp bổ sung.

## 2. Phạm vi bảo vệ: có và không

| Tình huống | Vault bảo vệ đến đâu? | Điều kiện/biện pháp khác |
| --- | --- | --- |
| Người khác đọc **nội dung tệp Vault đã mã hóa** trong Git hoặc bản sao lưu | **Có**, bí mật vẫn là ciphertext nếu mật khẩu giải mã không bị lộ và được chọn đủ mạnh. | Quản lý riêng mật khẩu Vault; kiểm soát quyền truy cập repository. |
| Một biến có giá trị được mã hóa trong tệp YAML | **Có đối với phần giá trị được mã hóa**. | Tên biến, cấu trúc YAML, các giá trị không mã hóa vẫn có thể nhìn thấy. |
| Tên tệp, tên thư mục, lịch sử commit, kích thước và nhãn Vault | **Không**. | Tránh đặt thông tin nhạy cảm trong tên và metadata; quản lý Git phù hợp. |
| Mật khẩu giải mã Vault nằm cùng repository | **Không còn bảo đảm bí mật thực tế** nếu người đọc có cả ciphertext lẫn mật khẩu. | Cấp mật khẩu từ kênh riêng, hạn chế quyền và lưu vết truy cập. |
| Giá trị bí mật được đưa vào `debug`, `register`, stdout hoặc log | **Không**. | Tránh in bí mật, dùng `no_log: true` ở task phù hợp, quản lý log và callback. |
| Bí mật được chèn vào file cấu hình trên managed node | **Không**. File đích có thể là bản rõ. | Quyền file, quản lý user/service, bảo mật host và vòng đời bản sao. |
| Bí mật truyền qua SSH hoặc giao thức kết nối khác | **Vault không phải lớp bảo vệ đường truyền**. | Dùng kết nối được mã hóa, xác thực host và cấu hình transport an toàn. |
| Dữ liệu bí mật hiện diện trong bộ nhớ trong lúc playbook chạy | **Không**. | Bảo vệ controller/runner, quyền tiến trình và hệ thống chứa bí mật. |
| Mật khẩu ứng dụng bị lộ trước khi đưa vào Vault | **Không thể thu hồi việc đã lộ**. | Thu hồi/đổi chính mật khẩu ứng dụng; xử lý bản sao và lịch sử Git. |
| Tự động cấp quyền, thu hồi quyền đọc bí mật hoặc xoay vòng credentials | **Không**. | IAM, secret manager, chính sách rotation và kiểm toán riêng. |

**Điểm mấu chốt:** *Một tệp có mã hóa bằng Vault* không đồng nghĩa với *mọi lần sử dụng thông tin trong tệp đều an toàn*. Phải xem xét cả vòng đời dữ liệu.

## 3. Ansible Vault mã hóa những gì?

Vault thường được dùng theo hai cách.

### 3.1. Mã hóa **toàn bộ tệp**

Ta có tệp biến `vault.yml` chứa các cặp khóa/giá trị dùng trong playbook:

```yaml
# Nội dung ví dụ trước khi mã hóa, dùng giá trị giả
app_db_user: demo_user
app_db_password: "not-a-real-password"
app_api_token: "not-a-real-token"
```

Khi mã hóa toàn bộ tệp, nội dung YAML trong tệp không còn đọc trực tiếp được nữa. Thay vào đó, Ansible lưu tệp dưới định dạng Vault có phần header nhận diện, ví dụ:

```text
$ANSIBLE_VAULT;1.2;AES256;dev
<các dòng dữ liệu mã hóa, đã lược bỏ>
```

Header có thể tiết lộ rằng đây là nội dung Vault, phiên bản định dạng, thuật toán và **nhãn vault ID** (nếu có). Nó không biến tên tệp hay mọi metadata khác thành bí mật.

Một playbook vẫn có thể nạp tệp này bằng `vars_files` nếu quá trình chạy được cung cấp mật khẩu Vault phù hợp. Không cần giải mã tệp thành một bản rõ vĩnh viễn trên đĩa để Ansible dùng biến.

**Điểm mạnh:** che cả tên biến và cấu trúc bên trong tệp. **Đánh đổi:** khó review từng thay đổi trong Git, khó xem diff của biến, người sửa cần giải mã bằng công cụ phù hợp.

### 3.2. Mã hóa **một giá trị biến** bằng `encrypt_string`

Thay vì mã hóa toàn bộ file, một số giá trị có thể mang tag YAML `!vault`:

```yaml
app_db_host: db.internal.example.org
app_db_user: app_user
app_db_password: !vault |
  $ANSIBLE_VAULT;1.2;AES256;dev
  <dữ liệu đã mã hóa, chỉ minh họa>
```

Ở đây, `app_db_host`, `app_db_user`, `app_db_password` và giá trị không mã hóa vẫn hiện rõ trong repository; **chỉ nội dung của giá trị `app_db_password`** được Vault bảo vệ.

**Điểm mạnh:** dễ review cấu trúc và các phần YAML không nhạy cảm. **Đánh đổi:** có thể lộ tên biến, ý nghĩa nghiệp vụ và metadata; người viết phải nhận diện đúng tất cả giá trị cần mã hóa.

| Tiêu chí | Mã hóa cả tệp | Mã hóa giá trị biến |
| --- | --- | --- |
| Nội dung được che | Toàn bộ nội dung tệp | Chỉ giá trị đã đánh dấu `!vault` |
| Tên khóa YAML bên trong | Được che | Thường vẫn nhìn thấy |
| Review Git diff | Khó hơn | Các giá trị không nhạy cảm vẫn review được |
| Phù hợp | File chứa chủ yếu bí mật | File pha trộn cấu hình công khai và vài bí mật |
| Nguy cơ bỏ sót plaintext | Thấp hơn trong cùng tệp, nếu mọi nội dung đều được mã hóa | Cao hơn nếu quên mã hóa một giá trị nhạy cảm |

Không nên coi mọi biến nằm trong `group_vars`, `host_vars` hoặc `roles/.../vars` là đã được bảo vệ; **chỉ dữ liệu thực sự được mã hóa bằng Vault** mới nhận được lớp bảo vệ này.

## 4. Lab an toàn: đọc một bí mật đã mã hóa khi chạy playbook

Ví dụ dưới đây dùng `localhost`, giá trị giả và task chỉ kiểm tra sự hiện diện của biến. Bạn có thể làm trong một thư mục thử nghiệm riêng. Không đưa mật khẩu/tokens thật vào tệp plaintext để làm bài tập.

**Bước 1 — Tạo tệp Vault ngay từ đầu bằng editor**

```bash
ansible-vault create --vault-id dev@prompt vault.yml
```

Ansible yêu cầu tạo mật khẩu Vault và mở trình soạn thảo để nhập nội dung, chẳng hạn:

```yaml
app_db_user: demo_user
app_db_password: "example-for-learning-only"
```

Khi hoàn tất thao tác `create`, nội dung được lưu dưới dạng mã hóa trong `vault.yml`. Trong vận hành thật, cần lưu ý editor, file swap, backup hoặc plugin của editor có thể tạo **bản sao tạm của bản rõ**; chỉ sử dụng môi trường chỉnh sửa đã được kiểm soát.

**Bước 2 — Xem nội dung và kiểm tra khả năng giải mã**

```bash
ansible-vault view --vault-id dev@prompt vault.yml
```

`view` hiển thị bản rõ trong terminal sau khi nhập đúng mật khẩu. Đây là ví dụ cho việc Vault bảo vệ dữ liệu trên đĩa nhưng **không che nội dung khỏi người được cấp quyền giải mã**. Không chạy `view` trong phiên terminal đang được ghi hình, chia sẻ hoặc thu thập output không phù hợp.

**Bước 3 — Tạo `site.yml` sử dụng tệp đã mã hóa**

```yaml
---
- name: Đọc secret đã lưu bằng Ansible Vault
  hosts: localhost
  connection: local
  gather_facts: false
  vars_files:
    - vault.yml

  tasks:
    - name: Xác thực biến nhạy cảm có mặt mà không in giá trị
      ansible.builtin.assert:
        that:
          - app_db_password is defined
          - app_db_password | length > 0
        fail_msg: "Chưa cung cấp app_db_password"
      no_log: true

    - name: Thông báo đã vượt qua kiểm tra
      ansible.builtin.debug:
        msg: "Đã nạp biến hợp lệ; không hiển thị giá trị."
```

Chạy:

```bash
ansible-playbook -i localhost, site.yml --vault-id dev@prompt
```

Khi mật khẩu đúng, Ansible nạp `vault.yml` và giải mã giá trị trong quá trình chạy. Task kiểm tra không cố in bí mật. Nếu không cung cấp mật khẩu phù hợp, playbook không thể đọc nội dung mã hóa cần thiết. Bản lab dùng localhost để quan sát luồng đọc biến, không thay đổi cấu hình máy khác.

**Điều cần hiểu từ lab:** playbook có thể dùng bí mật dù file lưu trên đĩa là ciphertext. Nhưng ngay tại bước kiểm tra điều kiện, biến đã được giải mã để biểu thức có thể đọc nó. Mã hóa at rest không tương đương với việc bí mật luôn ở dạng ciphertext trong toàn bộ playbook.

### Một số lệnh quản lý thông dụng

```bash
# Tạo tệp Vault mới; chỉnh sửa nội dung trong editor
ansible-vault create --vault-id dev@prompt vault.yml

# Xem tệp đã mã hóa, xuất bản rõ ra terminal
ansible-vault view --vault-id dev@prompt vault.yml

# Chỉnh sửa tệp Vault bằng editor được Ansible quản lý
ansible-vault edit --vault-id dev@prompt vault.yml

# Mã hóa một file đang ở dạng plaintext (phải xử lý các bản plaintext cũ)
ansible-vault encrypt --vault-id dev@prompt existing-secrets.yml

# Giải mã về file plaintext trên đĩa: chỉ dùng khi thực sự cần và hiểu rủi ro
ansible-vault decrypt --vault-id dev@prompt existing-secrets.yml
```

Lệnh `encrypt` chỉ biến **phiên bản tệp hiện tại** thành ciphertext; nó **không xóa** những bản rõ đã xuất hiện trong commit trước, backup, cache, snapshot hoặc log. Lệnh `decrypt` có thể để lại bản rõ trên đĩa, vì vậy thường không cần thiết chỉ để chạy playbook.

Để tạo giá trị mã hóa riêng lẻ, `encrypt_string` có thể đọc dữ liệu từ input tương tác:

```bash
ansible-vault encrypt_string --vault-id dev@prompt --name 'app_api_token'
```

Lệnh này tạo đoạn YAML mang tag `!vault` cho tên biến được chỉ định. Khi thao tác với bí mật thật, hãy xem cách terminal lấy input và bảo đảm bí mật **không xuất hiện trong command-line argument hoặc shell history**.

## 5. Mật khẩu Vault và vault ID có bảo vệ được quyền truy cập không?

### 5.1. Mật khẩu giải mã là một bí mật riêng

Tệp mã hóa và mật khẩu giải mã **phải được quản lý độc lập**. Không nên commit file mật khẩu Vault, đưa mật khẩu vào tên tham số CLI, chép vào ví dụ README hoặc đặt cạnh bản ciphertext trong repository.

Một vài cách cung cấp mật khẩu:

| Cách | Ví dụ | Lưu ý |
| --- | --- | --- |
| Nhập tương tác | `--ask-vault-pass` hoặc `--vault-id dev@prompt` | Hợp với thao tác thủ công; người nhập vẫn có quyền giải mã. |
| Tệp mật khẩu riêng | `--vault-password-file /secure/path/vault-pass` | File phải được bảo vệ bằng quyền hệ thống và nằm ngoài nguồn mã. |
| Nguồn mật khẩu do chương trình truy xuất | `--vault-id dev@/secure/path/password-client` | Script/secret manager phải được kiểm soát quyền, log và vòng đời. |
| Runner CI/CD | Runner nhận secret từ cơ chế lưu trữ bí mật riêng | Giới hạn ai được sửa pipeline, chạy job và đọc logs/artifacts. |

Một mật khẩu Vault yếu, bị chia sẻ tùy tiện hoặc lưu cạnh dữ liệu mã hóa sẽ làm giảm mạnh lợi ích của lớp bảo vệ at rest. Quyền truy cập Git và quyền truy cập mật khẩu là hai khía cạnh khác nhau cần quản lý đồng thời.

### 5.2. Vault ID là nhãn chọn bí mật, không phải IAM

Ví dụ:

```bash
ansible-vault create --vault-id dev@prompt dev-vault.yml
ansible-vault create --vault-id prod@prompt prod-vault.yml
```

Các nhãn `dev`, `prod` giúp tổ chức các nguồn mật khẩu khi dự án có nhiều môi trường hoặc nhiều nhóm bí mật. Nhãn Vault có thể xuất hiện trong header của dữ liệu mã hóa. Tuy nhiên, **nhãn không tự cấp hay thu hồi quyền** và không thay thế phân quyền truy cập, xác thực người vận hành hoặc secret manager. Việc gắn nhãn cũng không bảo đảm rằng chỉ một nhóm người tương ứng mới được giải mã: điều quyết định là ai có được mật khẩu hợp lệ và cách Ansible được cấu hình để thử các nguồn mật khẩu.

Nếu cần tách biệt dev/prod thật sự, phải sử dụng mật khẩu riêng, cơ chế cấp quyền riêng và hạn chế runner/máy chủ nào được nhận secret của production. Không dùng một mật khẩu chung rồi chỉ đổi nhãn.

### 5.3. Đổi mật khẩu Vault khác với đổi chính bí mật ứng dụng

`ansible-vault rekey` có thể mã hóa lại dữ liệu bằng mật khẩu Vault mới, ví dụ:

```bash
ansible-vault rekey --vault-id old@prompt --new-vault-id new@prompt vault.yml
```

Việc này thay đổi **cách mở tệp Vault**, nhưng **không tự thay đổi mật khẩu database, API token hoặc private key được lưu bên trong**. Nếu token ứng dụng đã bị lộ, cần thu hồi/đổi token ở hệ thống phát hành, rồi mới cập nhật bản lưu và các dịch vụ liên quan. Đổi mật khẩu Vault đơn thuần không khiến token đã lộ mất hiệu lực.

## 6. Bí mật bị lộ ở đâu khi playbook bắt đầu chạy?

### 6.1. In biến ra stdout, debug, log hoặc CI

Xét task sau:

```yaml
- name: Ví dụ không an toàn - in bí mật
  ansible.builtin.debug:
    var: app_db_password
```

Nếu `app_db_password` đã được giải mã, `debug` có thể in **giá trị bản rõ**. Việc giá trị từng được mã hóa trong tệp Vault không ngăn nó xuất hiện trong terminal, log của job CI hoặc bản sao output.

Với các task xử lý bí mật, dùng `no_log: true` để hạn chế hiển thị tham số và kết quả trong cơ chế log thông thường:

```yaml
- name: Gọi module có tham số nhạy cảm
  ansible.builtin.uri:
    url: https://api.example.org/v1/health
    method: GET
    headers:
      Authorization: "Bearer {{ app_api_token }}"
  no_log: true
```

URL và token chỉ minh họa; ví dụ cần endpoint thật và quyền phù hợp mới thực thi thành công. `no_log` **giảm nguy cơ lộ qua kết quả task** nhưng không biến controller, callback plugin tùy biến, tiến trình bên ngoài hoặc thiết bị đích thành vùng bảo mật tuyệt đối. Đặc biệt, tránh chủ động in bí mật qua `debug`, `print`, chương trình `shell` hoặc các lệnh ghi log riêng.

### 6.2. Tạo file cấu hình trên managed node

Giả sử role có template `templates/app.env.j2`:

```jinja2
APP_DB_USER={{ app_db_user }}
APP_DB_PASSWORD={{ app_db_password }}
```

Và task:

```yaml
- name: Cài đặt file môi trường ứng dụng
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/example-app/app.env
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
```

Ansible cần giá trị đã giải mã để render template. Sau khi task chạy, `/etc/example-app/app.env` trên máy đích chứa **mật khẩu ở dạng bản rõ**, trừ khi ứng dụng có lớp bảo vệ riêng. `mode: "0600"` giúp hạn chế người dùng có thể đọc file; `become` và `no_log` cũng cần được thiết kế phù hợp. Tuy vậy, **Vault không tự mã hóa file đích**.

Trong ứng dụng thật, nên cân nhắc user/group mà tiến trình cần dùng, cơ chế cung cấp bí mật của ứng dụng, chính sách backup file đích và xóa/thu hồi bí mật khi ngừng triển khai.

### 6.3. Truyền bí mật qua kết nối

Ansible có thể dùng SSH hoặc các loại kết nối khác để trao đổi với máy đích. Nếu một module cần nhận bí mật, dữ liệu đã giải mã có thể được truyền dưới dạng tham số hoặc nội dung tệp qua kênh kết nối. **Ansible Vault không phải giao thức mã hóa mạng**. Độ an toàn khi truyền phụ thuộc vào giao thức, xác thực host, cấu hình transport và bảo mật hai đầu kết nối.

Không nên dùng Vault như lý do để bỏ qua kiểm tra SSH host key, cấu hình quyền truy cập hoặc chính sách bảo mật của CI runner.

### 6.4. Bộ nhớ, file tạm và bản sao vô tình

Bí mật có thể xuất hiện trong bộ nhớ controller, dữ liệu của task, chương trình con, file tạm, editor swap, log ứng dụng, snapshot và backup. Những nơi đó nằm ngoài phạm vi mã hóa at rest của tệp Vault gốc.

Một số thói quen làm tăng rủi ro:

- Viết giá trị bí mật trực tiếp vào lệnh shell hoặc đối số command line.
- Đặt bản giải mã trong thư mục repository rồi quên xóa.
- Đưa `vars` đã giải mã vào debug output, email, ticket hoặc log CI.
- Bật `--diff` cho task sinh tệp nhạy cảm mà không kiểm soát đầu ra; diff có thể chứa phần cấu hình bí mật.
- Lưu file mật khẩu Vault trong thư mục bị backup/chia sẻ rộng.
- Chỉnh sửa Vault qua editor có plugin tự lưu/sync sang dịch vụ không phù hợp.

**Mã hóa tệp nguồn là một lớp, không phải toàn bộ kiến trúc bảo mật bí mật.**

## 7. Case study: bí mật vẫn lộ dù có dùng Vault

Một đội vận hành dùng `group_vars/prod/vault.yml` đã mã hóa và giữ mật khẩu giải mã trong hệ thống quản lý bí mật của CI. Khi triển khai, task template render `db_password` vào `/etc/example-app/app.env`. Sau đó, một người thêm:

```yaml
- name: Xác nhận kết nối DB
  ansible.builtin.debug:
    msg: "Đang kết nối bằng mật khẩu {{ db_password }}"
```

Job CI thành công, nhưng output chứa password bản rõ; ai có quyền xem job logs có thể thấy nó. Nhóm nhầm tưởng “biến dùng Vault thì tự động che trong log”.

Phân tích:

1. **Bảo vệ lưu trữ:** `vault.yml` vẫn là ciphertext trong Git.
2. **Giải mã khi chạy:** CI được cung cấp mật khẩu Vault hợp lệ, Ansible đọc được `db_password`.
3. **Lỗ hổng:** task `debug` cố tình xuất giá trị đã giải mã ra stdout; Vault không chặn.
4. **Ảnh hưởng:** password có thể nằm trong log và các bản sao của log, dù repo không chứa plaintext.
5. **Xử lý:** dừng xuất bí mật, thu hồi/đổi password DB đã bị lộ, kiểm tra/xử lý logs và các bản sao theo chính sách, sau đó cập nhật Vault và xác minh quyền truy cập.

Nếu lộ **mật khẩu Vault**, cần xem xét những dữ liệu mà mật khẩu đó có thể giải mã, xoay vòng mật khẩu Vault **và** đánh giá nhu cầu thu hồi các credentials bên trong. Nếu lộ **credential ứng dụng**, đổi mật khẩu Vault không đủ để giải quyết sự cố.

## 8. Thiết kế luồng bảo vệ bí mật cho dự án Ansible

Với repo chứa inventory, roles và playbook dùng chung cho nhiều host, có thể áp dụng mô hình:

```text
project/
├── ansible.cfg
├── inventory/
│   ├── dev.ini
│   └── prod.ini
├── group_vars/
│   ├── dev/
│   │   └── vault.yml       # Đã mã hóa bằng Vault
│   └── prod/
│       └── vault.yml       # Đã mã hóa bằng Vault, dùng mật khẩu riêng
├── roles/
│   └── app/
│       ├── tasks/main.yml
│       └── templates/app.env.j2
└── site.yml
```

Đây là sơ đồ tổ chức gợi ý. Không coi tên file `vault.yml` là cơ chế bảo mật: file chỉ an toàn theo phạm vi Vault nếu nội dung **thực sự được mã hóa**; mật khẩu mở các tệp không nên nằm cùng repository. Các cấu hình không nhạy cảm có thể đặt trong `defaults`, `group_vars` hoặc inventory ở dạng thường, còn bí mật được gom vào nguồn có kiểm soát.

Quy trình đề xuất:

1. **Phân loại dữ liệu.** Xác định trường nào thực sự nhạy cảm: password, token, private key, secret dùng để ký. Không mã hóa vô tội vạ các biến thông thường nếu chúng cần được review.
2. **Mã hóa trước khi đưa vào quản lý phiên bản.** Tạo/chỉnh tệp bằng `ansible-vault create`/`edit`, hoặc dùng `encrypt_string` cho giá trị cần bảo vệ. Đừng commit plaintext rồi mã hóa ở commit sau.
3. **Quản lý mật khẩu riêng theo môi trường.** CI nhận secret từ kho phù hợp; tài khoản dev không mặc định được giải mã production.
4. **Giảm tối đa đường đi của bản rõ.** Chỉ cung cấp secrets cho những task cần; tránh `debug`, ghi log, đăng ký biến rồi in lại, truyền cho script không kiểm soát.
5. **Bảo vệ kết quả triển khai.** Gắn quyền file đích, bảo vệ managed host, ứng dụng, backup và log; xem xét secret manager khi cần truy cập động hoặc rotation thường xuyên.
6. **Kiểm thử phạm vi trước khi vận hành rộng.** Kiểm tra syntax, inventory/host scope, canary; với task nhạy cảm hãy quản lý đầu ra `--check`/`--diff` đúng mức.
7. **Chuẩn bị ứng phó sự cố.** Biết cách xác định phạm vi ảnh hưởng, thu hồi credential, làm sạch artifact hợp lệ và cập nhật vault/runner mà không phát tán thêm bản rõ.

### Hướng dẫn khi phối hợp với Ansible roles

Role nên nhận tên biến như `app_db_password` thay vì tự đi tìm mật khẩu trong một đường dẫn cứng. Play/inventory quyết định nguồn biến; role tập trung vào chức năng và dùng `no_log: true` tại các task có thể phơi lộ bí mật. Đừng đặt mật khẩu thực trong `defaults/main.yml` của role, vì file này thường được lưu trong Git dưới dạng dễ đọc.

Đối với role áp dụng cho nhiều OS, không quên rằng **đường dẫn file đích và quyền người dùng trên host** có thể khác nhau. Vault chỉ giải quyết mã hóa tệp/giá trị lúc lưu trữ; các kiểm tra khả năng tương thích, quyền file và hành vi của module vẫn thuộc trách nhiệm của role.

## 9. Các hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Lý do |
| --- | --- | --- |
| “Đưa `db_password` vào Vault là nó sẽ không bao giờ xuất hiện ở bản rõ.” | **Sai** | Ansible phải giải mã để dùng trong task; template, module, log hoặc máy đích có thể chứa bản rõ. |
| “Vault mã hóa cả tên file và đường dẫn chứa nó.” | **Sai** | Vault mã hóa nội dung được chọn, không tự che metadata lưu trữ. |
| “Dùng `encrypt_string` thì toàn bộ YAML được bảo vệ.” | **Sai** | Chỉ giá trị `!vault` được mã hóa. |
| “Không có password Vault phù hợp thì không đọc được nội dung cần giải mã.” | **Đúng** theo cơ chế vận hành bình thường | Bí mật của mật khẩu Vault là điều kiện cốt lõi; host/runner vẫn cần được bảo vệ. |
| “`dev@prompt` và `prod@prompt` đã tự phân quyền người dùng.” | **Sai** | Nhãn vault ID giúp chọn nguồn mật khẩu, không phải hệ thống phân quyền. |
| “Chỉ cần `ansible-vault rekey` khi token ứng dụng lộ.” | **Sai** | Phải thay/thu hồi chính token ứng dụng; rekey chỉ đổi mật khẩu mã hóa Vault. |
| “Tệp đã mã hóa an toàn thì có thể bỏ qua `no_log`.” | **Sai** | Kết quả task và stdout nằm ngoài phạm vi mã hóa nguồn. |
| “Mã hóa tệp sau khi lỡ commit plaintext sẽ xóa sạch lịch sử Git.” | **Sai** | Commit hoặc backup cũ vẫn có thể chứa bản rõ. |
| “Vault đồng nghĩa với bảo vệ SSH/WinRM.” | **Sai** | Kết nối cần cơ chế mã hóa và xác thực riêng. |

## 10. Câu hỏi tự kiểm tra

**Câu 1.** Một file `group_vars/prod/vault.yml` được mã hóa. Tên file và cấu trúc thư mục `group_vars/prod` có được giấu đi không?

> **Trả lời:** Không. Nội dung mã hóa được bảo vệ; tên file và đường dẫn là metadata bên ngoài và có thể nhìn thấy.

**Câu 2.** Một giá trị `app_api_token` được mã hóa bằng `encrypt_string` rồi task `debug` in ra biến đó. Người xem output có thể thấy gì?

> **Trả lời:** Giá trị đã giải mã có thể hiện trong output. Vault không tự che biến đã dùng trong task; nên bỏ `debug` đó và kiểm soát logging.

**Câu 3.** Vì sao cần `mode: "0600"` cho file cấu hình sinh từ template có chứa bí mật?

> **Trả lời:** Tệp đích thường chứa bản rõ, nên cần giảm số user đọc được trên managed host. Đây là lớp bảo vệ bổ sung ngoài Vault.

**Câu 4.** Một API token đã bị commit dạng plaintext tuần trước; hôm nay file chứa token được mã hóa bằng Vault. Đã giải quyết xong sự cố chưa?

> **Trả lời:** Chưa. Lịch sử repository và các bản sao cũ có thể vẫn giữ token. Phải đánh giá mức độ lộ, thu hồi/đổi token, xử lý các bản sao và bảo đảm các lần lưu sau được mã hóa.

**Câu 5.** Khi tách mật khẩu Vault của `dev` và `prod`, chỉ cần đổi nhãn `vault ID` hay còn cần gì?

> **Trả lời:** Phải dùng mật khẩu khác nhau và kiểm soát độc lập ai/runner nào được cấp mật khẩu. Nhãn đơn thuần không phải phân quyền.

**Câu 6.** Nếu bí mật được bảo vệ bằng Vault ở Git nhưng xuất hiện dưới dạng biến môi trường trong tiến trình ứng dụng, biện pháp bảo vệ ở Git còn giúp ích không?

> **Trả lời:** Có, nó vẫn giảm nguy cơ lộ từ bản lưu mã nguồn. Nhưng bí mật trong tiến trình, môi trường chạy, log và host cần cơ chế bảo vệ riêng.

## 11. Ghi nhớ

- Ansible Vault **mã hóa nội dung tệp hoặc giá trị biến được chọn khi lưu trữ**; cơ chế này hữu ích khi cần giữ playbook và secret có thể sử dụng cùng quy trình triển khai.
- **Mật khẩu giải mã Vault** phải được bảo vệ, cấp phát và quản lý độc lập; nhãn `vault ID` không thay thế quyền truy cập.
- Sau khi Ansible giải mã dữ liệu, **stdout, log, template, bộ nhớ, file tạm, kết nối và managed node** đều cần được xét riêng.
- **`no_log`, quyền tệp, kết nối an toàn, quản lý bí mật và rotation** bổ sung cho Vault nhưng không làm mất đi nhu cầu kiểm soát toàn bộ vòng đời secret.
- Đánh giá rủi ro dựa trên câu hỏi **“bí mật có thể xuất hiện ở đâu dưới dạng bản rõ?”** trước khi mở rộng playbook cho nhiều máy.

Tài liệu tham khảo: [Ansible — Protecting sensitive data with Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html), [Encrypting content with Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/vault_encrypting_content.html), [Using encrypted variables and files](https://docs.ansible.com/ansible/latest/vault_guide/vault_using_encrypted_content.html), [Managing vault passwords](https://docs.ansible.com/ansible/latest/vault_guide/vault_managing_passwords.html).
