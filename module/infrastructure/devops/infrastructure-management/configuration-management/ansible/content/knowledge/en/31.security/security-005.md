# Sử dụng no_log và diff: false với nhận thức về giới hạn bảo vệ

Khi dùng Ansible để cấu hình nhiều máy, playbook thường cần làm việc với mật khẩu cơ sở dữ liệu, token API, khóa riêng, chứng chỉ, chuỗi kết nối và nội dung file cấu hình nhạy cảm. Những giá trị này có thể được mã hóa bằng **Ansible Vault** khi lưu trong repository, nhưng sẽ trở thành bản rõ khi được sử dụng trong một lần chạy. Nếu chạy `ansible-playbook --diff`, bật logging hoặc ghi kết quả job vào AWX/Controller, dữ liệu có thể xuất hiện trong đầu ra dù bản gốc trong Git đã được mã hóa.

Hai từ khóa giúp hạn chế lộ thông tin ở **mức task** là:

- **`no_log: true`:** yêu cầu Ansible che **kết quả/đầu ra thông thường của task** khỏi các callback/log do Ansible kiểm soát.
- **`diff: false`:** không xuất phần **khác biệt trước/sau** của task, kể cả khi toàn playbook được gọi bằng `--diff`.

Cả hai đều quan trọng nhưng **không phải hệ thống mã hóa, không phải quyền truy cập và không bảo đảm bí mật không thể bị lộ**. Bài thuộc chương **Bảo mật** của lộ trình tự động hóa cấu hình bằng Ansible, tập trung vào phạm vi thật của hai từ khóa, cách đặt chúng vào playbook, phối hợp với Vault và vận hành an toàn trên nhiều host.

## 1. Vì sao secret vẫn có thể lộ dù dùng Ansible Vault?

Hãy hình dung một playbook dùng biến `db_password` lấy từ Vault để kết xuất file cấu hình:

```mermaid
flowchart TD
    A["Git: vault.yml đã mã hóa"] --> B["Control node hoặc EE<br/>giải mã trong lúc chạy"]
    B --> C["Template / module nhận bản rõ"]
    C --> D["Managed node nhận file / API request"]
    C --> E["Kết quả task: stdout, stderr,<br/>diff, callback"]
    E --> F["CI logs / AWX job events / log_path"]
    D --> G["File đích / ứng dụng / backup"]
    H["no_log: true"] -.-> E
    I["diff: false"] -.-> E
    J["ACL, credential policy, TLS,<br/>quyền file, log policy"] --> D
```

Vault chủ yếu bảo vệ **dữ liệu lúc lưu trữ** (*at rest*) trong nguồn quản lý. Đến thời điểm Ansible kết xuất template hoặc gọi API, giá trị thật phải được truyền tới module và/hoặc máy đích. Khi đó có nhiều bề mặt rò rỉ khác nhau:

| Bề mặt | Ví dụ rủi ro | Biện pháp chính |
| --- | --- | --- |
| **Task output** | `stdout`, `stderr`, `msg`, dữ liệu trả về chứa token. | `no_log: true` tại task nhạy cảm; kiểm tra các callback và các task sử dụng kết quả tiếp theo. |
| **Diff** | `--check --diff` hiển thị dòng `password=...` trước/sau. | `diff: false` cho task quản lý nội dung nhạy cảm; dùng `no_log` khi cả kết quả nhạy cảm. |
| **Controller/job logs** | `log_path`, CI console, AWX/Controller job events. | Giới hạn quyền xem, thời gian lưu, lọc log, tránh bật debug nguy hiểm. |
| **Dữ liệu trên máy đích** | File `/etc/.../secret.ini`, quyền file, log dịch vụ, backup. | `owner`/`group`/`mode`, phân quyền tiến trình, log policy, mã hóa lưu trữ khi thích hợp. |
| **Biến và cache** | `register`, `set_fact`, fact cache, inventory cache chứa bản rõ. | Không in lại biến; hạn chế cache và nơi lưu, không chuyển secret vào facts nếu không cần. |
| **Kết nối/công cụ ngoài** | Process arguments, shell history, API proxy logs, callback tự viết. | Truyền secret qua cơ chế an toàn, không gắn vào command line, quản lý plugin/credential. |

Vì vậy, cần phân biệt **che đầu ra**, **ngăn diff** và **bảo vệ dữ liệu thật tại điểm sử dụng**. Hai từ khóa của bài chỉ giải quyết một phần vấn đề.

## 2. So sánh chính xác `no_log: true` và `diff: false`

| Tiêu chí | `no_log: true` | `diff: false` |
| --- | --- | --- |
| Cấp cấu hình | Task/play/block theo khả năng thừa kế keyword; có thể ghi trực tiếp trên task. | Task keyword, có thể khai báo tại phạm vi phù hợp để tắt diff. |
| Đích kiểm soát | Kết quả task được hiển thị qua callback/output thông thường. | Phần `diff` do task/module tạo ra. |
| Khi job chạy **không** có `--diff` | Vẫn che output của task. | Thường không làm khác biệt vì diff chưa được bật. |
| Khi job chạy **có** `--diff` | Che kết quả task; nên thêm `diff: false` cho ý định rõ ràng. | Ngăn xuất diff của task dù job bật diff toàn cục. |
| Ảnh hưởng tới thay đổi trên host | **Không** tự chặn thay đổi. | **Không** tự chặn thay đổi. |
| Ảnh hưởng tới `--check` | **Không** biến tác vụ thành dry-run. | **Không** biến tác vụ thành dry-run. |
| Ảnh hưởng tới `register` | Kết quả vẫn có thể được dùng ở task khác; **không tự xóa secret khỏi biến**. | Không chặn `stdout`, `stderr`, `msg` hoặc những trường kết quả khác. |
| Bảo vệ file, API hoặc secret ở runtime | Không. | Không. |

**Ghi nhớ:**

- `no_log: true` trả lời: *“Có nên đưa kết quả của task này vào output Ansible không?”*
- `diff: false` trả lời: *“Có nên đưa bản so sánh trước/sau của task này vào output không?”*
- `--check` trả lời: *“Có thể dự báo thay đổi mà không áp dụng được không?”* — tùy module.
- `mode: "0600"` và các quyền khác trả lời: *“Ai được phép đọc file ở máy đích?”*

Một task có `no_log: true` vẫn thực sự gửi secret tới máy đích. Một task có `diff: false` vẫn có thể in dữ liệu nhạy cảm trong lỗi hoặc `stdout`. Không được xem hai keyword là thay thế cho nhau.

## 3. `no_log` hoạt động đến đâu?

### 3.1. Che kết quả của một task

Ví dụ một API request có thể trả về token hoặc JSON chứa dữ liệu nhạy cảm:

```yaml
- name: Gọi dịch vụ cần credential
  ansible.builtin.uri:
    url: https://api.example.invalid/v1/private-status
    method: GET
    headers:
      Authorization: "Bearer {{ service_api_token }}"
    return_content: true
  register: private_response
  no_log: true
```

Khi có `no_log: true`, Ansible thông thường **không trình bày nội dung kết quả chi tiết của task** cho callback như với một task không che. Người vận hành có thể vẫn nhìn thấy thông tin tổng quát như tên task, trạng thái changed/failed trong recap và thông báo kết quả đã bị che.

Điều này **không đồng nghĩa** Ansible đã xóa `private_response`. Những giá trị thực vẫn cần tồn tại để các task tiếp theo sử dụng. Vì vậy, phải đánh giá cả các bước **sau** task nhạy cảm.

Ví dụ **KHÔNG nên dùng** ở code thật:

```yaml
- name: Ví dụ phản tác dụng - in lại toàn bộ response nhạy cảm
  ansible.builtin.debug:
    var: private_response
```

Dù task gọi API trước đó có `no_log: true`, task `debug` độc lập phía sau **không tự kế thừa quyền che**. Trên các phiên bản Ansible không có cơ chế masking mới hoặc với giá trị chưa được nhận diện là secret, việc này có thể làm lộ response.

Cách an toàn hơn là **chỉ kiểm tra một hậu điều kiện không nhạy cảm**, tránh hiển thị dữ liệu:

```yaml
- name: Xác minh API trả kết quả hợp lệ
  ansible.builtin.assert:
    that:
      - private_response.status | default(0) == 200
    fail_msg: "API không trả HTTP 200"
  no_log: true
```

Ví dụ sử dụng `no_log` cả khi assert vì trong một số tình huống lỗi/tham số được mở rộng có thể chứa thông tin không mong muốn. Trong hệ thống thật, có thể chỉ xuất thông điệp tổng quát an toàn ở một task riêng.

### 3.2. Không có “hiệu ứng che” tự động cho mọi lần dùng lại secret

Đây là điểm quan trọng nhất: **`no_log` là lựa chọn che kết quả của task mà nó áp dụng**, không phải nhãn bí mật vĩnh viễn cho mọi biến xuất hiện trong task.

Nếu một task tạo token và lưu bằng `register`, token vẫn nằm trong bộ nhớ của lần chạy. Task sau có thể dùng token để kết xuất template hoặc gửi API. Nhưng nếu task sau in token ra, `no_log` ở task trước **không đủ** để bảo vệ.

Chính tài liệu Ansible nêu ví dụ `no_log: true` ở task sinh mật khẩu không chặn một task `debug` khác in `password_result.stdout`. Vì vậy:

- Đặt `no_log: true` trên **mọi task có đầu vào hoặc đầu ra nhạy cảm**.
- Không dùng `debug: var=...` lên toàn bộ kết quả, hostvars, facts hoặc secret.
- Không chuyển secret sang `set_fact` có `cacheable: true` trừ khi đã thiết kế cache bảo mật.
- Không cho plugin tùy chỉnh, callback ngoài hoặc job wrapper xuất kết quả gốc sang dịch vụ khác.

### 3.3. Có thể áp dụng ở nhiều phạm vi, nhưng nên giới hạn

Một block có nhiều task cùng sử dụng secret có thể sử dụng:

```yaml
- name: Các thao tác với dữ liệu nhạy cảm
  no_log: true
  block:
    - name: Đọc token từ nguồn bí mật
      ansible.builtin.set_fact:
        temporary_token: "{{ api_token_from_secret_store }}"

    - name: Gọi API bằng token
      ansible.builtin.uri:
        url: https://api.example.invalid/v1/update
        method: POST
        headers:
          Authorization: "Bearer {{ temporary_token }}"
        body_format: json
        body:
          requested_state: active
        status_code: 200
```

Đây là **mẫu minh họa**; các biến/endpoint phải được cấu hình trong hệ thống thật. `no_log: true` ở block áp dụng cho các task bên trong khi không có override. Các task nằm ngoài block vẫn cần được xem xét riêng; không nên đặt một play dài ở chế độ `no_log` toàn phần chỉ để “an toàn hơn” vì điều đó làm khó chẩn đoán lỗi hạ tầng.

**Hạn chế phạm vi che:** chia nhiệm vụ thành phần công khai (có thể quan sát) và phần nhạy cảm (che), dùng thông điệp kết quả đã được thiết kế để không tiết lộ dữ liệu riêng tư. Có thể đánh giá `changed`, HTTP status tổng quát và trạng thái dịch vụ bằng các điều kiện không cần in credential.

## 4. `diff: false` chặn gì khi chạy `--diff`?

Ansible hỗ trợ **diff mode** để xem thay đổi trước/sau trên những module có khả năng cung cấp diff, đặc biệt `ansible.builtin.template`, `copy` và một số module quản lý file hoặc cấu hình.

Ví dụ kiểm tra một file công khai:

```bash
ansible-playbook -i inventory.ini site.yml \
  --check --diff \
  --limit app-stg-01.example.invalid
```

Khi module hỗ trợ, kết quả có thể bao gồm:

```diff
--- before: /etc/demo-app/banner.txt
+++ after: /etc/demo-app/banner.txt
@@
-Release: previous
+Release: candidate
```

Với file `secret.ini`, nếu diff chứa `password=...`, màn hình terminal, CI log hoặc AWX job events có thể lưu lại bản rõ. Hãy chặn diff **ngay trên task sinh file nhạy cảm**:

```yaml
- name: Ghi file cấu hình có secret, không trình bày diff
  ansible.builtin.template:
    src: templates/secret.ini.j2
    dest: /etc/demo-app/secret.ini
    owner: root
    group: demoapp
    mode: "0640"
  diff: false
  no_log: true
  become: true
```

Cả hai từ khóa `diff` và `no_log` ở ví dụ này nằm **cùng cấp với tên module**, không phải bên trong dictionary tham số của `ansible.builtin.template`.

`diff: false` có ý nghĩa **ngay cả khi toàn playbook chạy với `--check --diff` hoặc `--diff`**, vì nó tắt phần diff của riêng task. Tuy nhiên, trạng thái `changed` vẫn có thể được Ansible đánh giá và báo tổng quát. Nếu chỉ muốn giữ diff của những file **không nhạy cảm**, đặt `diff: false` trên phần liên quan secret, không tắt khả năng xem diff hữu ích của toàn bộ playbook.

### `diff: false` không tắt stdout hoặc lỗi

Ví dụ **không đủ an toàn**:

```yaml
- name: Ví dụ không nên dùng - diff false không che command stdout
  ansible.builtin.command:
    argv:
      - /usr/local/bin/show-private-setting
  register: private_setting_output
  diff: false
```

`ansible.builtin.command` có thể trả `stdout` hoặc `stderr` chứa dữ liệu nhạy cảm; `diff: false` **không phải cơ chế che các trường này**. Nếu đầu ra có khả năng chứa secret, cần `no_log: true` và thiết kế lại tác vụ để không xuất bí mật không cần thiết. Chương trình ví dụ chỉ là tên minh họa, không phải tiện ích có sẵn trên Linux.

### `--check` cũng không phải ranh giới bảo mật

`--check` yêu cầu các module hỗ trợ mô phỏng thay đổi. Nó **không có nghĩa dữ liệu nhạy cảm chưa được đọc hoặc chưa được giải mã**: để render template hay dự đoán sự khác biệt, Ansible vẫn có thể phải đọc secret.

Ngoài ra, module có mức hỗ trợ check mode khác nhau; một task đặt `check_mode: false` có thể thực hiện thay đổi ngay cả trong lượt chạy toàn cục có `--check`. Cần kiểm tra điều này trong code review và hạn chế quyền của job dùng để xem trước. Chỉ gọi `--check --diff` trên môi trường và credential có thẩm quyền, với cả các task bí mật đã được che đúng cách.

## 5. Ví dụ đầy đủ: file cấu hình không bí mật và file chứa secret

Kịch bản: trên **Linux staging lab**, Ansible triển khai hai file:

1. `/etc/demo-app/banner.txt` chứa thông báo công khai, có thể xem diff.
2. `/etc/demo-app/secret.ini` chứa một password thật từ Ansible Vault, **không được in trong diff/task output**.

Giả định host staging đã có group `demoapp` và role/ứng dụng sở hữu file được quản trị riêng. Các hostname, đường dẫn và tên ứng dụng chỉ là ví dụ; **không chạy trực tiếp trên production** khi chưa xác nhận quyền, backup và đường phục hồi.

### 5.1. Cấu trúc dự án

```text
ansible-secret-lab/
├── inventory.ini
├── site.yml
├── vault.yml                 # phải lưu ở dạng mã hóa
└── templates/
    └── secret.ini.j2
```

**`inventory.ini`**:

```ini
[staging]
app-stg-01.example.invalid ansible_user=automation
```

Tên máy dùng miền tài liệu; thay bằng host lab do bạn quản lý. Tài khoản `automation` phải được cấp quyền `become` phù hợp với thao tác vào `/etc`.

### 5.2. Tạo tệp Vault, không lưu password dạng rõ vào Git

Từ thư mục dự án:

```bash
ansible-vault create --vault-id staging@prompt vault.yml
```

Lệnh sẽ hỏi **mật khẩu mã hóa của Vault** và mở trình soạn thảo. Để thử nghiệm không dùng secret thật, nội dung được nhập **trong editor trước khi mã hóa** có thể là:

```yaml
---
app_db_password: "DEMO_ONLY_NOT_A_REAL_SECRET_2026"
```

Đây là chuỗi giả dùng để tập thực hành. Với môi trường thật, điền credential được cấp quyền trong môi trường kiểm soát, **không commit phiên bản plaintext** của file và không truyền mật khẩu mã hóa Vault qua command-line có thể bị ghi lại. Sau khi lưu, `vault.yml` phải là ciphertext bắt đầu bằng header `$ANSIBLE_VAULT;...`, không còn YAML rõ.

Tệp ciphertext có thể được commit theo chính sách Git của tổ chức; **mật khẩu mở Vault và source password file/script phải ở nơi khác**, được quản lý bởi secret manager hoặc công cụ quản trị credential với IAM. Vault ID `staging` chỉ là nhãn giúp chọn nguồn mật khẩu, không tự kiểm tra quyền đọc dữ liệu.

### 5.3. Nội dung template nhạy cảm

**`templates/secret.ini.j2`**:

```ini
[database]
password={{ app_db_password }}
```

File `.j2` chứa **biểu thức tham chiếu biến**, không chứa password rõ. Điều đó vẫn chưa bảo đảm output an toàn: trong lúc render, password sẽ thành giá trị thực ở file đích. Nếu đặt `--diff` mà không tắt, module có thể xuất bản rõ của file trước/sau.

### 5.4. Playbook chia rõ phần công khai và phần bí mật

**`site.yml`**:

```yaml
---
- name: Triển khai file công khai và file bí mật trên staging
  hosts: staging
  become: true
  gather_facts: false
  serial: 1

  vars_files:
    - vault.yml

  tasks:
    - name: Chuẩn bị thư mục cấu hình ứng dụng
      ansible.builtin.file:
        path: /etc/demo-app
        state: directory
        owner: root
        group: demoapp
        mode: "0750"

    - name: Ghi thông báo công khai, cho phép xem diff
      ansible.builtin.copy:
        dest: /etc/demo-app/banner.txt
        content: |
          Managed by Ansible
          Environment: staging
        owner: root
        group: demoapp
        mode: "0644"

    - name: Ghi file secret - không log dữ liệu và không hiện diff
      ansible.builtin.template:
        src: templates/secret.ini.j2
        dest: /etc/demo-app/secret.ini
        owner: root
        group: demoapp
        mode: "0640"
      register: secret_file_result
      no_log: true
      diff: false

    - name: Báo chỉ số không nhạy cảm về lần cập nhật file
      ansible.builtin.debug:
        msg: "secret.ini cần cập nhật hoặc đã cập nhật: {{ secret_file_result.changed | bool }}"
```

**Các điểm cần đọc kỹ:**

- `no_log: true` đặt ngay trên task `template` để che dữ liệu nhạy cảm khỏi kết quả hiển thị.
- `diff: false` tắt phần so sánh nội dung của task, kể cả khi gọi playbook với `--diff`.
- `register` vẫn cho phép task sau sử dụng `secret_file_result.changed`; không in toàn bộ `secret_file_result` hoặc nội dung file.
- `mode: "0640"` cấp quyền file cho root và group `demoapp`. Quyền group chỉ phù hợp khi ứng dụng thực sự cần đọc file và các thành viên group được quản lý; nếu chỉ root cần đọc, có thể chọn `"0600"`.
- `mode: "0750"` trên thư mục cho phép group được duyệt đi vào thư mục, không mở rộng cho những user khác.
- `serial: 1` thay đổi từng host. Nó giảm phạm vi tác động nhưng **không phải chính sách bảo vệ secret**.
- File banner không chứa dữ liệu nhạy cảm nên có thể hiển thị diff, giúp phát hiện drift; không cần che toàn bộ playbook.

**Tránh suy diễn:** `changed=false` hoặc task báo thành công không tự chứng minh người dùng khác không đọc được secret, không có bản sao trong backup, và không có log ở ứng dụng. Cần kiểm tra thêm quyền máy đích và luồng dữ liệu sau khi deploy.

### 5.5. Chạy kiểm tra an toàn trên staging

```bash
# Kiểm tra cú pháp, inventory và phạm vi trước
ansible-playbook -i inventory.ini site.yml \
  --vault-id staging@prompt --syntax-check

ansible-playbook -i inventory.ini site.yml \
  --vault-id staging@prompt --list-hosts

# Xem trước trên duy nhất host thử nghiệm; diff của secret.ini bị tắt
ansible-playbook -i inventory.ini site.yml \
  --vault-id staging@prompt \
  --check --diff \
  --limit app-stg-01.example.invalid

# Chạy thật sau khi được duyệt
ansible-playbook -i inventory.ini site.yml \
  --vault-id staging@prompt \
  --limit app-stg-01.example.invalid
```

Ở đầu ra thông thường có thể thấy tên task, số lượng `ok`/`changed`/`failed`. Phần diff của `banner.txt` có thể được hiển thị; riêng nội dung `secret.ini` không được đưa vào diff bởi cấu hình task.

**Không dùng `-vvv`/`ANSIBLE_DEBUG` trên job production để kiểm tra việc che secret**. Tài liệu Ansible nhấn mạnh các đường debug và plugin có thể làm lộ thông tin ngoài phạm vi che của một task. Chỉ kiểm thử bằng chuỗi giả ở môi trường tách biệt, và kiểm tra logs theo từng phiên bản/callback thực tế.

### 5.6. Xác minh file mà không mở nội dung bí mật

Để kiểm tra metadata trên host staging, có thể dùng lệnh Ansible ad-hoc đọc metadata (không in nội dung):

```bash
ansible staging -i inventory.ini \
  -b -m ansible.builtin.stat \
  -a 'path=/etc/demo-app/secret.ini'
```

`stat` có thể trả metadata và checksum theo module/phiên bản; output này **không nên mặc định xem là công khai hoàn toàn** nếu tên đường dẫn, chủ sở hữu hoặc thông tin cấu hình cũng nhạy cảm. Khi không cần checksum, có thể viết task `stat` với `get_checksum: false` và chỉ `assert` những trường cần kiểm tra.

Trong hệ thống thật, bổ sung kiểm tra tiến trình có quyền group đọc đúng file, ứng dụng hoạt động, đường log không ghi password, file backup hoặc snapshot được bảo vệ. **Không in `slurp.content`, `lookup('file', ...)` hay toàn bộ file `secret.ini` vào CI output** chỉ để chứng minh triển khai thành công.

## 6. Điều gì xảy ra với `register`, `set_fact`, callback và debug?

Một cách hình dung chính xác:

```text
Task A (no_log: true)
   |
   +--> callback của Task A: kết quả bị che
   |
   +--> register / biến trong bộ nhớ: giá trị thật vẫn tồn tại
                                         |
                                         v
                              Task B dùng lại biến
                                         |
                             nếu Task B in ra → có nguy cơ lộ
```

### Trên các phiên bản trước `ansible-core` 2.22

Không có cơ chế masking toàn cục cho các giá trị tự sinh theo cách mới. Vì thế, một password do task `command` tạo và `register` có thể được in lại bởi `debug` ở task sau **ngay cả khi task tạo giá trị có `no_log: true`**. Tác giả playbook phải che **từng bước** và quản lý nơi secret đi qua.

### Từ `ansible-core` 2.22: có thêm masking cho secret đã đăng ký

Ansible bổ sung cơ chế **secret masking**: khi một giá trị được nhận diện/đăng ký là secret, Ansible thay giá trị đó bằng `$REDACTED$` tại những điểm xuất dữ liệu mà nó kiểm soát. Một số nguồn được tự động nhận diện gồm:

- Biến đã giải mã từ Ansible Vault, theo cách thức nạp dữ liệu.
- Mật khẩu Vault được cung cấp qua prompt/file/script.
- Một số module arguments được tác giả module đánh dấu `no_log` trong `argument_spec`.
- Prompt password và những tùy chọn secret của connection/become plugin.
- Giá trị được khai báo rõ bằng filter `ansible.builtin.register_secret`.

**Phân biệt hai cách dùng trùng tên:** `no_log` tại **task** che cả kết quả task; còn `no_log` trong **argument spec của module** là metadata do tác giả module đặt trên một tham số nhạy cảm. Chúng có cơ chế và phạm vi khác nhau. Việc có masking từ phiên bản 2.22 **không thay thế `no_log: true` trên task**.

Ví dụ ghi nhận một giá trị là secret trong `ansible-core` 2.22 trở lên:

```yaml
- name: Đăng ký token sẵn có để Ansible che ở đầu ra do nó quản lý
  ansible.builtin.set_fact:
    safe_api_token: "{{ api_token | ansible.builtin.register_secret }}"
  no_log: true
```

Ví dụ này giả định `api_token` đã được lấy an toàn từ một nguồn bí mật và là chuỗi phù hợp. Filter trả về **giá trị thật** để tác vụ sau dùng, đồng thời đăng ký nó để che khi Ansible xuất output mà nó kiểm soát. Nó **không mã hóa lại giá trị trong bộ nhớ** hoặc xóa token khỏi bất kỳ file/service nào. Với bản core cũ hơn 2.22, filter này không tồn tại; cần chọn giải pháp thích hợp theo phiên bản đang vận hành.

**Điểm đặc biệt quan trọng:** `no_log: true` trên task **không tự đăng ký toàn bộ kết quả task là các secret có thể được masking mãi về sau**. Ví dụ nếu một task sinh chuỗi mới trong `stdout` và bạn `register` kết quả rồi `debug` ở task khác, giá trị đó có thể vẫn lộ nếu chưa được đăng ký là secret. Tài liệu 2.22 mô tả tách biệt rất rõ hai cơ chế này.

### Giới hạn của masking tự động

Masking kiểu 2.22 là **best effort**, không bảo đảm mọi dữ liệu đều được che:

- Một biến được biến đổi thành base64, URL-encoded, uppercase hoặc hash có thể không trùng chuỗi đã đăng ký. Bản biến đổi **không tự bị che**.
- Dữ liệu được ghi bởi thư viện Python trực tiếp vào logging, callback bên thứ ba hoặc file bên ngoài Ansible có thể không đi qua lớp che.
- `persistent_log_messages` của kết nối thiết bị mạng có thể lưu thông tin tương tác nhạy cảm; cần tránh bật trên production.
- Fact cache và inventory cache có thể chứa giá trị thật; đây không phải đầu ra đã masking.
- Một plugin hoặc connection có thể hiển thị raw output trước khi giá trị mới được đăng ký; thay đổi tùy phiên bản và plugin.
- Các worker/host đang chạy đồng thời có thể không chia sẻ ngay giá trị secret vừa được một worker đăng ký.
- Secret rất ngắn có thể gây che nhầm nhiều chuỗi bình thường, hoặc để lộ mẫu ký tự qua vị trí bị che.

Do đó, **không dựa hoàn toàn vào output masking**. Tiếp tục áp dụng `no_log` đúng task, tránh tạo đầu ra chứa secret ngay từ đầu, quản lý log/callback và quyền dữ liệu trong toàn bộ đường đi.

## 7. Những nguồn rò rỉ ngoài khả năng của `no_log` và `diff`

| Kênh rò rỉ | Vì sao hai keyword không đủ? | Biện pháp vận hành |
| --- | --- | --- |
| **File trên managed node** | Secret được gửi đến file đích ở dạng thực để ứng dụng đọc. | `owner`/`group`/`mode`, ACL thích hợp, hạn chế backup và đọc file. |
| **Ứng dụng / API logs** | Module hoặc ứng dụng đích tự ghi request/response. | Không log auth header, audit ứng dụng, xoay token nếu lộ. |
| **Process arguments** | Tham số command line có thể bị OS/process monitor thu thập. | Tránh truyền secret qua argv; ưu tiên module/credential API an toàn. |
| **Shell history** | Người vận hành gõ trực tiếp password vào lệnh có thể bị lưu lịch sử. | Dùng Vault prompt/password client/secret manager, không chép secret vào shell. |
| **Temporary files** | Render/copy/transfer hoặc chương trình ngoài có thể tạo file tạm. | Kiểm soát quyền máy điều khiển/máy đích và việc dọn dẹp; kiểm thử pipeline. |
| **Task name và tham số templated** | Tên task có thể dùng Jinja2 hoặc plugin riêng in metadata ngoài kết quả. | Không nhúng secret vào `name`, tags, labels hay tên job. |
| **`debug` / verbosity / debugger** | Task khác có thể in lại kết quả; debug low-level đi qua đường riêng. | Không in secret, tránh chế độ debug nguy hiểm ở production. |
| **Custom callback / AWX events** | Plugin hoặc job wrapper có thể tự lưu thông tin từ nơi ngoài kết quả đã che. | Review callback, cài đặt quyền xem job, retention và external event sinks. |
| **Inventory/fact cache** | Cache lưu giá trị thực để tái sử dụng, không phải log đầu ra đã che. | Tránh cache secret; giới hạn quyền đọc và TTL của cache. |
| **Quyền truy cập Vault** | Người có ciphertext và mật khẩu vẫn có thể tự giải mã. | IAM/ACL, tách mật khẩu theo môi trường, quản lý secret lifecycle. |

**Phân quyền không được suy ra từ việc log bị che.** Một user có quyền truy cập target bằng account có đặc quyền vẫn có thể đọc file secret, bất kể job AWX có `no_log`. Ngược lại, người được quyền xem log tổng hợp chưa chắc có quyền đọc bản rõ nếu mọi kênh được thiết kế đúng.

## 8. Tác động tới khả năng quan sát và xử lý sự cố

Che dữ liệu giúp giảm rủi ro lộ secret, nhưng cũng làm khó debug. Khi task nhạy cảm thất bại, `no_log: true` có thể khiến người vận hành chỉ biết task lỗi mà không thấy thông báo chi tiết. Cần thiết kế **kênh kiểm tra an toàn** thay vì tạm tắt `no_log` ngay trên production.

### 8.1. Chia tác vụ thành bước có thể quan sát và bước nhạy cảm

Ví dụ:

```yaml
- name: Kiểm tra đầu vào không chứa nội dung secret
  ansible.builtin.assert:
    that:
      - app_db_password is defined
      - app_db_password is string
      - (app_db_password | length) > 0
    fail_msg: "Thiếu biến mật khẩu cơ sở dữ liệu"
  no_log: true

- name: Render file secret, che nội dung và diff
  ansible.builtin.template:
    src: templates/secret.ini.j2
    dest: /etc/demo-app/secret.ini
    owner: root
    group: demoapp
    mode: "0640"
  no_log: true
  diff: false
  become: true

- name: Đọc metadata file, không đọc nội dung
  ansible.builtin.stat:
    path: /etc/demo-app/secret.ini
    get_checksum: false
  register: secret_stat
  become: true

- name: Kiểm tra file tồn tại và mode 0640
  ansible.builtin.assert:
    that:
      - secret_stat.stat.exists | default(false)
      - secret_stat.stat.isreg | default(false)
      - secret_stat.stat.mode | default('') == '0640'
    fail_msg: "File bí mật thiếu hoặc sai mode"
```

Đoạn mã minh họa cần nhóm `demoapp` tồn tại và các biến/template được cấp đúng nguồn. Nó tách việc **xử lý bản rõ** ra khỏi việc **báo trạng thái không nhạy cảm**. Khi file đúng mode, chưa thể khẳng định toàn bộ bảo mật đã đúng: phải kiểm tra danh sách thành viên group, backup, quy tắc log và dịch vụ dùng file.

### 8.2. Cố định những thông tin có thể log

Nên ghi: job ID, Git revision, version của role/collection/EE, inventory đã được phê duyệt, hostname cần kiểm tra, tên task không chứa secret, kết quả pass/fail, thời điểm và thay đổi đã được che nội dung.

Không nên ghi: password, token, URL chứa credential, full `extra_vars`, toàn bộ `hostvars`, stdout từ lệnh nhạy cảm, `ansible-playbook -vvv` ở production, output của `ansible-vault view` hoặc file có secret đã render.

Thay vì tắt `no_log` để xem lỗi, ưu tiên **reproduce trên lab với secret giả** và các bước kiểm chứng chỉ đọc. Nếu nhất thiết cần log chi tiết trong xử lý sự cố nghiêm trọng, phải có phê duyệt, giới hạn người xem, thời gian lưu ngắn và phương án luân chuyển mọi secret có nguy cơ lộ.

## 9. Cách kiểm thử việc che dữ liệu bằng giá trị giả

Đừng dùng token production làm chuỗi thử. Với một secret giả duy nhất như `DEMO_ONLY_NOT_A_REAL_SECRET_2026` được đưa vào Vault lab, thực hiện quy trình:

1. Tạo job lab có `--check --diff` với cùng task render secret.
2. Bật callback/logging theo cách CI hoặc AWX staging đang sử dụng, nhưng **không dùng các chế độ debug nguy hiểm**.
3. Xem stdout, job events và file log được phép truy cập; kiểm tra chuỗi giả **không xuất hiện ở output nào**.
4. Xác nhận có thể quan sát task name, trạng thái chung và lỗi không nhạy cảm.
5. Chạy trên host lab có quyền để bảo đảm file đích đã render đúng nội dung mà ứng dụng cần; **không đưa bản rõ vào log báo cáo**.
6. Thử một task khác cố dùng lại kết quả đã `register` trên môi trường chỉ chứa chuỗi giả để xác nhận nguy cơ theo phiên bản Ansible; không đem mẫu cố tình gây rò rỉ sang production.
7. Kiểm tra với callback/EE/Ansible version dự định triển khai và **lặp lại khi nâng phiên bản**.

Có thể thiết kế một bước CI kiểm tra file log **đã được thu thập có kiểm soát** chỉ chứa dữ liệu giả:

```bash
# Chạy trong CI lab, với file job.log chỉ chứa dữ liệu thử nghiệm
if grep -Fq "DEMO_ONLY_NOT_A_REAL_SECRET_2026" job.log; then
  echo "FAIL: synthetic secret appeared in the test log"
  exit 1
fi
echo "PASS: synthetic secret not found in this log"
```

Đây chỉ là **kiểm tra phủ định cho một chuỗi thử trong một log cụ thể**. Nó không chứng minh mọi biến bí mật đều an toàn, không phát hiện chuỗi đã được mã hóa/biến đổi và không xem được log ứng dụng hay dữ liệu trên target. Kết quả cần được mô tả đúng phạm vi.

### Kiểm thử bằng check mode: hiểu đầu ra đúng

| Tình huống | Quan sát được | Không được suy ra |
| --- | --- | --- |
| `--check --diff`, task banner công khai | Diff có thể cho biết nội dung sẽ đổi. | Không chắc mọi task trong playbook đã được mô phỏng đầy đủ. |
| `--check --diff`, task secret dùng `diff: false` | Không có diff của task đó khi module tuân thủ cờ diff. | Secret không hề được đọc, giải mã hoặc đi qua bộ nhớ. |
| Task có `no_log: true` | Kết quả được che trong callback thông thường. | Mọi task sau sẽ không thể in lại giá trị hoặc file đích được mã hóa. |
| `ansible-core` 2.22 masking secret đã đăng ký | Một số giá trị xuất qua kênh do Ansible kiểm soát thành `$REDACTED$`. | Mọi plugin, file, cache và chuỗi biến đổi đều đã được che. |
| `changed=0` sau khi chạy | Các tài nguyên module đã kiểm tra không cần thay đổi. | Không có rò rỉ hoặc mọi quyền truy cập đều đúng. |

## 10. Quy tắc bảo mật theo loại task

| Loại task | `no_log: true`? | `diff: false`? | Lưu ý |
| --- | --- | --- | --- |
| Cài package công khai (`apt`, `dnf`) | Thường không cần nếu output không nhạy cảm. | Tùy yêu cầu vận hành. | Giữ log để chẩn đoán dependency. |
| Tạo thư mục không nhạy cảm | Thường không cần. | Thường không cần. | Kiểm tra owner/mode. |
| Render file secret bằng `template` | **Nên dùng.** | **Nên dùng.** | Mở quyền file tối thiểu, quản lý backup. |
| Gửi API token qua `uri` | **Nên dùng** nếu request/response có secret. | Nên tắt khi có thể có diff nhạy cảm. | Không log header, body hoặc response. |
| Tạo secret bằng `command`/plugin | **Nên dùng.** | Tùy module. | Kiểm soát `stdout`/`stderr`, cache và việc dùng lại kết quả. |
| `debug` với biến chỉ chứa thông tin công khai | Không bắt buộc. | Không liên quan nhiều. | Chỉ in dữ liệu được phê duyệt. |
| `debug` toàn bộ `hostvars` hoặc kết quả chứa secret | **Tránh task này** hơn là chỉ cố che. | Không giải quyết. | Rủi ro tiết lộ nhiều nguồn dữ liệu. |
| Handler restart service | Tùy việc service có in secret trong lỗi. | Tùy task. | Không tự coi handler luôn an toàn vì task template đã che. |
| Ghi cấu hình network device có credential | **Nên dùng** với task chứa bí mật. | **Nên dùng** nếu diff thể hiện secret. | Kiểm soát cả `persistent_log_messages` và log thiết bị. |

Các từ “nên dùng” phụ thuộc vào dữ liệu và phiên bản module thực tế. **Không bật `no_log` cho mọi task vô điều kiện** vì có thể che mất tín hiệu cần thiết để phát hiện lỗi, drift và hành vi bất thường. Hãy phân loại nguồn dữ liệu và chỉ định rõ phạm vi bảo vệ trong review.

## 11. Những nhầm lẫn cần tránh

**Nhầm lẫn 1: “Có `no_log` thì password không tồn tại ở runtime.”**  
Sai. Module, template hoặc ứng dụng vẫn cần giá trị thật để làm việc. Bảo vệ runtime, cache, file đích, quyền target và log ngoài Ansible phải thực hiện riêng.

**Nhầm lẫn 2: “`diff: false` che mọi log của task.”**  
Sai. Nó chỉ điều chỉnh phần diff, không thay thế `no_log` và không ngăn chương trình ngoài tự in password.

**Nhầm lẫn 3: “`--check --diff` vô hại vì không chạy thật.”**  
Sai. Secret có thể vẫn được giải mã và xuất qua diff; một số task có `check_mode: false` còn có thể chạy thật. Chỉ sử dụng trên phạm vi được cấp quyền.

**Nhầm lẫn 4: “`no_log` ở task lấy password bảo vệ cả task `debug` phía sau.”**  
Sai. Phạm vi che kết quả không tự kéo dài sang những task khác; masking của 2.22 có điều kiện riêng và vẫn có giới hạn.

**Nhầm lẫn 5: “Secret đã vào Vault thì file đích được mã hóa.”**  
Sai. `template`/`copy` có thể đưa bản rõ vào file để ứng dụng đọc. Phải kiểm soát mode, ownership, backup và storage.

**Nhầm lẫn 6: “Masked output nghĩa là người xem log có cùng quyền với người dùng secret.”**  
Sai. Cấp quyền sử dụng secret, quyền SSH, quyền AWX job template và quyền xem log là những vấn đề khác nhau. Chúng cần có chính sách riêng.

**Nhầm lẫn 7: “Bản mới đã tự masking, không cần `no_log` nữa.”**  
Sai. Cơ chế từ 2.22 là bổ sung theo giá trị đã nhận diện, không bảo vệ mọi đường ghi log hoặc mọi dạng biến đổi. Dùng phòng thủ nhiều lớp.

## 12. Checklist cho review và vận hành

- [ ] Đã xác định tất cả nguồn secret: Vault, credentials từ Controller, API, inventory, role, environment và lookup plugin.
- [ ] Không commit password rõ, Vault password file/script hoặc khóa riêng vào repository.
- [ ] Task có thể nhận/trả secret sử dụng `no_log: true` trong phạm vi cần thiết.
- [ ] Task tạo/ghi secret vào file có `diff: false`; không cho `--diff` công khai nội dung.
- [ ] Các task dùng lại `register`/`set_fact` không in dữ liệu nhạy cảm.
- [ ] Không dùng `debug` toàn bộ `hostvars`, response API, raw stdout/stderr hoặc tập biến bí mật.
- [ ] Hiểu phiên bản `ansible-core` đang chạy và giới hạn masking từ 2.22 trở lên (nếu dùng).
- [ ] File đích có owner, group, mode đúng; quyền ứng dụng và backup được kiểm tra.
- [ ] Callback, `log_path`, AWX job events, CI artifact và fact/inventory cache có retention và phân quyền thích hợp.
- [ ] Không bật `ANSIBLE_DEBUG`/persistent connection logging trên production khi chưa có phương án kiểm soát bí mật.
- [ ] Đã thử `--check --diff` trên môi trường staging với secret **giả**, không lộ output không mong muốn.
- [ ] Các hậu điều kiện được xác minh bằng metadata/trạng thái nghiệp vụ không cần in password.
- [ ] Có quy trình xử lý rò rỉ: dừng chia sẻ log, đánh giá phạm vi, thu hồi/luân chuyển secret và sửa nguyên nhân.
- [ ] Khi nâng Ansible, collection, EE hoặc callback, thực hiện lại bài kiểm thử che log.
- [ ] Vai trò IAM/RBAC, Vault password, SSH/`become` và quyền xem job/log được phân tách theo nhu cầu.

**Kết luận:** `no_log: true` là biện pháp che **kết quả của task**, còn `diff: false` ngăn **phần khác biệt trước/sau** xuất hiện trong output của task. Chúng giúp giảm rủi ro lộ dữ liệu khi dùng Ansible với Vault, template, roles và automation platform, nhưng không xóa secret khỏi bộ nhớ, không mã hóa file đích và không thay thế phân quyền hoặc bảo vệ log ở những hệ thống khác. Hãy dùng chúng đúng phạm vi, kiểm tra bằng dữ liệu giả và bổ sung các lớp bảo vệ từ source đến managed node.

### Tài liệu tham khảo chính thức

- [Ansible — Logging Ansible output và no_log](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible — Check mode, diff mode và task-level diff: false](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Masking secrets in Ansible output (ansible-core 2.22+)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html)
- [Ansible — Playbook keywords: no_log, diff, check_mode](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Encrypting content with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — Handling secrets in modules and plugins](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_secret_masking.html)
