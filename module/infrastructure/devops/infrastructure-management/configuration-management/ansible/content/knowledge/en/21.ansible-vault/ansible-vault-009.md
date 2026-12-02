# Phân biệt mã hóa khi lưu trữ với bảo vệ dữ liệu trong bộ nhớ và đầu ra bằng Ansible Vault

**Ansible Vault bảo vệ dữ liệu nhạy cảm khi dữ liệu được lưu trữ ở dạng mã hóa (data at rest).** Sau khi playbook giải mã để sử dụng, thông tin vẫn có thể xuất hiện trong bộ nhớ của tiến trình, tham số module, tệp cấu hình trên máy đích, màn hình terminal, log hoặc artifact của CI. Vì vậy, **một tệp đã được mã hóa bằng Vault không đồng nghĩa toàn bộ vòng đời của secret đã an toàn**.

Bài học thuộc chương **Ansible Vault** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kiến thức này nối tiếp việc quản lý inventory, playbook, module, biến Jinja2, roles và collections, giúp bạn tự động hóa cấu hình nhiều máy nhất quán mà vẫn kiểm soát nguy cơ rò rỉ mật khẩu, token và private key. Nội dung trực tiếp của bài là phân biệt **mã hóa khi lưu trữ** với các biện pháp bảo vệ **khi dữ liệu được giải mã và khi kết quả chạy được xuất ra**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Vault bảo vệ phần nào của vòng đời một secret, và các phần nào nằm ngoài phạm vi đó.
- Phân biệt **data at rest**, **data in use**, **data in transit** và **data in output**.
- Tạo biến hoặc tệp Vault, cung cấp mật khẩu giải mã khi chạy playbook và nhận biết thời điểm dữ liệu trở thành plaintext.
- Áp dụng `no_log: true` và `diff: false` cho task phù hợp; hiểu giới hạn của từng cơ chế.
- Đánh giá rủi ro với `debug`, `register`, template, lệnh shell, log của CI, tệp tạm, editor và file cấu hình trên máy đích.
- Nhận biết tính năng tự động che giấu secret được bổ sung từ `ansible-core 2.22` và vì sao vẫn cần thiết kế task an toàn.
- Thiết kế quy trình xử lý secret phù hợp cho nhiều môi trường, từ laptop đến CI/CD và production.

## 2. Bốn trạng thái dữ liệu cần phân biệt

| Trạng thái | Dữ liệu thường ở đâu? | Biện pháp bảo vệ chính | Vault giúp gì? |
|---|---|---|---|
| **Khi lưu trữ** (*data at rest*) | Git repository, đĩa của control node, bản sao lưu của tệp biến | Mã hóa, quyền truy cập, quản lý khóa, kiểm soát bản sao | **Có:** mã hóa tệp hoặc giá trị được đánh dấu Vault |
| **Khi sử dụng** (*data in use*) | Bộ nhớ Ansible, biến Jinja2, đối số module, tiến trình trên managed node | Giới hạn quyền, tránh ghi log, hạn chế bản sao, giảm thời gian tồn tại | **Không tự động:** Ansible phải giải mã để sử dụng giá trị thật |
| **Khi truyền** (*data in transit*) | Kết nối giữa control node và managed node, API gọi dịch vụ khác | SSH/WinRM qua kênh được bảo vệ, HTTPS/TLS, chứng thực đầu cuối | **Không thay thế:** Vault không phải cơ chế bảo mật kết nối |
| **Khi xuất ra** (*data in output*) | Terminal, callback, `log_path`, log CI, diff, stdout/stderr, artifact | `no_log`, `diff: false`, masking, kiểm soát log và artifact | **Không đủ:** dữ liệu đã giải mã có thể bị in ra hoặc lưu lại |

**Ví dụ:** Giá trị `api_token` trong một file Vault được mã hóa khi commit lên Git. Khi playbook gọi API, token phải được giải mã trong bộ nhớ và chuyển đến module. Nếu một task in `api_token` ra log, việc lưu bản gốc dưới dạng ciphertext **không cứu được bản ghi log**.

### Sơ đồ vòng đời một secret

~~~mermaid
flowchart TD
    A["Git / thư mục lưu trữ<br/>Vault ciphertext"] --> B["Control node<br/>đọc vault password"]
    B --> C["Ansible giải mã<br/>secret trong bộ nhớ"]
    C --> D["Module, Jinja2, lookup<br/>dùng giá trị thật"]
    D --> E["Kết nối SSH / WinRM<br/>hoặc TLS phù hợp"]
    E --> F["Managed node / dịch vụ<br/>nhận secret để hoạt động"]
    C -. "Có nguy cơ" .-> G["Debug, callback, log CI"]
    D -. "Có nguy cơ" .-> G
    F -. "Có nguy cơ" .-> H["File, stdout, syslog,<br/>process arguments"]
    G --> I["Cần no_log, masking,<br/>quyền truy cập log"]
    H --> J["Cần permission, loại bỏ<br/>bản sao dư thừa, audit"]
~~~

Trong sơ đồ, Vault giải quyết chủ yếu tại **A**. Những bước từ **C** đến **H** đòi hỏi biện pháp bảo vệ khác. Đây là ranh giới quan trọng nhất của bài.

## 3. Chính xác Vault mã hóa những gì?

Ansible Vault có thể mã hóa **cả tệp** hoặc **một giá trị biến**.

### 3.1. Mã hóa toàn bộ tệp

Ví dụ một file `secrets/prod.yml` được tạo bằng:

~~~bash
# Thư mục secrets/ cần tồn tại trước khi tạo file
mkdir -p secrets

# Tạo và mở file được Vault mã hóa với nhãn prod
ansible-vault create --vault-id prod@prompt secrets/prod.yml
~~~

Trong editor được mở, nhập YAML với một giá trị mật khẩu thật do môi trường thực hành của bạn quản lý:

~~~yaml
---
app_api_token: "GIÁ_TRỊ_BÍ_MẬT_CỦA_MÔI_TRƯỜNG"
db_user: "app_runtime"
~~~

Dòng `GIÁ_TRỊ_BÍ_MẬT_CỦA_MÔI_TRƯỜNG` ở đây chỉ là **chỗ giữ chỗ minh họa**, không phải token hợp lệ. Sau khi lưu, nội dung tệp trên đĩa sẽ có header dạng:

~~~text
$ANSIBLE_VAULT;1.2;AES256;prod
...
~~~

Phần `...` biểu thị ciphertext được lược bỏ khỏi ví dụ. Header cho biết định dạng Vault, thuật toán và nhãn vault ID; **nhãn `prod` không phải là mật khẩu hoặc cơ chế phân quyền**.

Với **whole-file encryption**, Ansible phải giải mã tệp khi nó được nạp hoặc tham chiếu để xác định nội dung. Tệp trên Git vẫn ở dạng mã hóa, nhưng dữ liệu được nạp vào phiên chạy có thể tồn tại dưới dạng đã giải mã.

### 3.2. Mã hóa riêng một biến

Khi chỉ một vài giá trị nhạy cảm, có thể giữ phần YAML còn lại ở dạng đọc được:

~~~bash
# Nhập plaintext qua stdin khi lệnh yêu cầu; không gõ token vào argv
ansible-vault encrypt_string --vault-id prod@prompt --stdin-name app_api_token
~~~

Lệnh sẽ yêu cầu dữ liệu đầu vào; làm theo hướng dẫn kết thúc stdin của môi trường terminal (thường là Ctrl+D). **Không nhấn Enter nếu không muốn ký tự xuống dòng trở thành một phần giá trị cần mã hóa.** Đây là ví dụ về cách tránh viết token trực tiếp thành tham số lệnh; cần kiểm soát khả năng terminal hiển thị hoặc lưu input.

Kết quả có cấu trúc gần như:

~~~yaml
---
app_name: "billing-api"
app_api_token: !vault |
  $ANSIBLE_VAULT;1.2;AES256;prod
  <CHUỖI_CIPHERTEXT_DO_ANSIBLE_TẠO_RA>
~~~

Dòng trong dấu `<...>` là chỗ giữ chỗ minh họa, **không phải ciphertext có thể dùng trực tiếp**. Dán nguyên output thực tế của `ansible-vault encrypt_string` vào tệp biến.

Với **variable-level encryption**, Ansible giải mã biến khi cần sử dụng, thay vì giải mã trước toàn bộ YAML. Tuy nhiên, sau khi giải mã, giá trị biến vẫn có thể đi vào các luồng xử lý và đầu ra như mọi plaintext khác.

| Tiêu chí | Mã hóa tệp | Mã hóa biến |
|---|---|---|
| Phạm vi | Toàn bộ file | Từng giá trị YAML với `!vault` |
| Khả năng đọc các khóa YAML trong Git | Không | Có thể đọc phần không được mã hóa |
| Thời điểm giải mã | Khi file được nạp/tham chiếu | Khi giá trị mã hóa được sử dụng |
| Trường hợp phù hợp | File chứa nhiều cấu hình nhạy cảm | Chỉ vài token/mật khẩu trong file biến |
| Có bảo vệ đầu ra runtime không? | Không mặc định | Không mặc định |

**Đừng nhầm mã hóa một biến với việc đánh dấu biến đó là “không thể in ra”.** Tính năng che giấu output của Ansible có hành vi riêng và phụ thuộc phiên bản (`ansible-core 2.22` được giải thích tại mục 7).

## 4. Từ ciphertext đến plaintext trong một playbook

Giả sử `secrets/prod.yml` ở trên chứa biến `app_api_token`. Playbook dùng nó để đặt token vào file cần thiết cho một ứng dụng trên managed node.

Tệp `site.yml`:

~~~yaml
---
- name: Cấu hình ứng dụng cần token
  hosts: app_servers
  become: true
  vars_files:
    - secrets/prod.yml

  tasks:
    - name: Tạo thư mục cấu hình ứng dụng
      ansible.builtin.file:
        path: /etc/example-app
        state: directory
        owner: root
        group: root
        mode: "0700"

    - name: Cài token cho ứng dụng
      ansible.builtin.copy:
        content: "{{ app_api_token }}"
        dest: /etc/example-app/api-token
        owner: root
        group: root
        mode: "0600"
      no_log: true
      diff: false
~~~

Chạy playbook:

~~~bash
ansible-playbook -i inventory.ini site.yml --vault-id prod@prompt
~~~

Ví dụ giả định inventory đã có nhóm `app_servers` và control node có thể kết nối, nâng quyền lên managed node. Không chạy trên hệ thống thực nếu chưa xác minh ai được phép nhận token.

Phân tích những gì xảy ra:

1. File `secrets/prod.yml` nằm trên control node dưới dạng Vault ciphertext.
2. Ansible yêu cầu vault password qua `--vault-id prod@prompt`; password này cho phép mở dữ liệu mã hóa.
3. Ansible nạp/giải mã giá trị `app_api_token` trong quá trình chạy.
4. Module `ansible.builtin.copy` nhận **giá trị thật**; không còn ở dạng ciphertext trong lời gọi module.
5. Nội dung được truyền qua kết nối do Ansible cấu hình và tạo thành **file plaintext** `/etc/example-app/api-token` trên managed node.
6. Quyền file `0600` và owner `root` hạn chế người đọc ở managed node, nhưng các thực thể có quyền đủ cao (ví dụ root), ứng dụng nhận token, bản sao lưu và tiến trình liên quan vẫn có thể truy cập.

Như vậy, **Vault bảo vệ bản sao trong repository**, còn yêu cầu hoạt động của ứng dụng quyết định token có phải xuất hiện dưới dạng plaintext trên máy đích hay không. Task đã đặt `no_log: true` để giảm nguy cơ lộ giá trị qua đầu ra Ansible, và `diff: false` để chủ động tắt diff của task. Hai tùy chọn này **không mã hóa file đích**.

### Vì sao không chỉ dựa vào `mode: "0600"`?

Quyền file ngăn các tài khoản không được phép đọc thông thường, nhưng chưa kiểm soát được root, snapshot/backup, image đĩa, process của ứng dụng, container mount hoặc cơ chế thu gom log. Nếu ứng dụng hỗ trợ đọc secret từ cơ chế đáng tin cậy khác (ví dụ secret manager hoặc secret file được mount với thời gian sống giới hạn), hãy đánh giá mô hình cấp phát phù hợp; trong mọi trường hợp, bản plaintext được ứng dụng dùng vẫn có điểm cần bảo vệ.

## 5. `no_log: true` bảo vệ đầu ra như thế nào?

`no_log` là một **task keyword** của Ansible. Khi đặt trên task, nó hướng dẫn Ansible ẩn kết quả task khỏi output callback thông thường, bao gồm các phần có thể chứa giá trị đầu vào hoặc dữ liệu trả về.

~~~yaml
- name: Thiết lập token ứng dụng mà không in kết quả nhạy cảm
  ansible.builtin.copy:
    content: "{{ app_api_token }}"
    dest: /etc/example-app/api-token
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

Đặc biệt nên cân nhắc `no_log: true` khi:

- Task nhận mật khẩu, private key, token hoặc nội dung tệp bí mật.
- Module trả về kết quả có thể chứa dữ liệu nhạy cảm.
- Một task xử lý chuỗi bí mật và bạn không kiểm soát hoàn toàn cách module/callback hiển thị kết quả.
- Một lỗi hoặc ngoại lệ của module có thể kèm thông tin nhạy cảm trong kết quả trả về.

### Những điều `no_log` **không** thực hiện

- Không mã hóa biến trong RAM hoặc tham số gửi cho module.
- Không xóa giá trị đã lưu trong một biến `register` để các task sau không thể truy cập.
- Không ngăn ứng dụng chạy trên managed node ghi token vào log của chính ứng dụng.
- Không ngăn quá trình được chạy trên managed node tạo file plaintext, process arguments hoặc log ngoài Ansible.
- Không phải sự thay thế cho mã hóa kết nối, quyền truy cập máy đích, quản lý secret trong CI hoặc chính sách bảo vệ log.
- Không đảm bảo bí mật sẽ được giữ kín khi bật các chế độ debug nội bộ của Ansible hoặc dùng plugin/callback bên thứ ba không xử lý bí mật đúng cách.

**Khuyến nghị:** đặt `no_log` trên *task sử dụng secret*, thay vì dựa vào ý nghĩ “biến này đến từ Vault nên chắc chắn an toàn”. Dù có `no_log`, vẫn phải xem xét tất cả đường đi khác mà secret có thể bị ghi ra ngoài.

## 6. Bẫy `register`: bảo vệ một task không tự bảo vệ task sau

Xem ví dụ **chỉ dùng chuỗi minh họa**, không chứa bí mật thật:

~~~yaml
---
- name: Minh họa phạm vi của no_log
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Tạo chuỗi minh họa
      ansible.builtin.command: /bin/echo DEMO_ONLY_NOT_A_SECRET
      register: demo_result
      changed_when: false
      no_log: true

    # Chỉ để học; không làm vậy với mật khẩu/token thật!
    - name: In biến đã register
      ansible.builtin.debug:
        var: demo_result.stdout
~~~

Task đầu bị ẩn khỏi output callback do `no_log: true`. **Task thứ hai vẫn có thể in `DEMO_ONLY_NOT_A_SECRET`** vì `register` còn giữ dữ liệu thật và `no_log` của task trước không tự động áp dụng cho task sau.

Tương tự, nếu một task dùng `register: api_result` và `api_result` chứa secret, đừng gọi:

~~~yaml
# VÍ DỤ KHÔNG AN TOÀN nếu api_result chứa bí mật
- name: Không in cả response có token
  ansible.builtin.debug:
    var: api_result
~~~

Cách xử lý tốt hơn là chỉ kiểm tra các thuộc tính cần thiết, không xuất giá trị nhạy cảm:

~~~yaml
- name: Kiểm tra trạng thái mà không in response
  ansible.builtin.assert:
    that:
      - api_result is succeeded
    fail_msg: "Task API không thành công; xem log đã được bảo vệ."
  no_log: true
~~~

Nếu cần xử lý kết quả thành nhiều bước, chỉ giữ thông tin thật sự cần thiết; hạn chế copy toàn bộ response; đánh dấu các task tiếp theo có thể hiển thị secret. Từ `ansible-core 2.22` có cơ chế **đăng ký giá trị là secret** để masking xuyên task, nhưng nó không làm cho dữ liệu biến mất khỏi RAM (xem mục tiếp).

## 7. Sự khác biệt từ `ansible-core 2.22`: tự động masking secret

Tài liệu Ansible hiện hành nêu rằng **từ `ansible-core 2.22`**, Ansible bổ sung khả năng đăng ký các giá trị nhạy cảm và **che chúng bằng `$REDACTED$` ở những ranh giới output mà Ansible kiểm soát**. Đây là thay đổi cần biết khi đọc tài liệu hoặc bài viết cũ nói rằng mọi `debug` đều sẽ in plaintext từ Vault.

### Các nguồn secret có thể được tự động đăng ký

Một số ví dụ theo tài liệu chính thức:

- Nội dung được giải mã từ Ansible Vault.
- Mật khẩu Vault được cung cấp qua prompt, password file hoặc script.
- Tham số module mà tác giả module đánh dấu `no_log: true` trong **argument spec**.
- Giá trị được hỏi qua prompt bảo mật.
- Các giá trị từ một số password/vault lookups và filters.

Khi được đăng ký, giá trị thật vẫn có sẵn cho tasks và templates, nhưng ở những điểm Ansible kiểm soát việc ghi output, chuỗi bí mật được thay bằng `$REDACTED$`. Điều này khác với `no_log: true` trên **task**, vốn ẩn cả kết quả của task chứ không tự đánh dấu mọi trường trong kết quả thành secret.

| Chủ đề | Trước `ansible-core 2.22` | Từ `ansible-core 2.22` |
|---|---|---|
| Vault ciphertext trên Git | Được mã hóa | Được mã hóa |
| Secret sau khi Ansible giải mã | Có plaintext dùng khi chạy | Vẫn có plaintext dùng khi chạy |
| `no_log: true` trên task | Ẩn kết quả task | Tiếp tục ẩn kết quả task |
| `debug` in giá trị Vault đã giải mã | Có nguy cơ in plaintext | Giá trị Vault được đăng ký sẽ được mask trong output do Ansible kiểm soát |
| Cơ chế `register_secret` | Chưa có | Có thể đăng ký secret từ nguồn khác; cần dùng đúng theo tài liệu |
| Rủi ro từ app logs, file đích, plugin ngoài | Vẫn tồn tại | Vẫn tồn tại |

**Không dựa vào phiên bản để bỏ `no_log` hàng loạt.** Masking nhận diện các giá trị đã đăng ký và bảo vệ những nơi Ansible trực tiếp ghi output; không che tất cả dạng biến đổi, encoding/hashing, dữ liệu đi ra ngoài do thư viện/plugin khác ghi, nội dung lưu vào tệp hoặc argument của tiến trình hệ điều hành. Trong `ansible-core 2.22`, kết quả `register` của task có `no_log` **vẫn giữ giá trị thật**; khi dữ liệu chưa được đăng ký làm secret, một task khác có thể làm lộ nó.

Kiểm tra phiên bản control node trước khi quyết định hành vi nào có sẵn:

~~~bash
ansible --version
~~~

Với project chạy nhiều phiên bản Ansible khác nhau, thiết kế task bảo vệ output nên tương thích với phiên bản thấp nhất đang được hỗ trợ. Xem thêm tài liệu [Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html) để hiểu những kiểu masking và giới hạn cụ thể.

## 8. Cảnh giác với `--diff`, `-v`, `debug` và log CI

### 8.1. Chế độ diff có thể hiển thị cấu hình chứa secret

Ansible hỗ trợ:

~~~bash
ansible-playbook -i inventory.ini site.yml --check --diff --vault-id prod@prompt
~~~

`--check` cố gắng dự đoán thay đổi; `--diff` cho phép module hỗ trợ diff in trước/sau của nội dung thay đổi. Với template hoặc file chứa secret, bản diff có thể bao gồm plaintext:

~~~yaml
- name: Cài file chứa secret, không cho xuất bản diff
  ansible.builtin.template:
    src: templates/application.ini.j2
    dest: /etc/example-app/application.ini
    owner: root
    group: root
    mode: "0600"
  diff: false
  no_log: true
~~~

**`diff: false` có phạm vi riêng:** nó tắt diff đối với task này. **`no_log: true`** xử lý đầu ra kết quả task. Không phụ thuộc duy nhất vào một cơ chế để bảo vệ tất cả luồng dữ liệu trong hệ thống.

### 8.2. Verbosity cao không phải lý do để bật xuất secret

Các tùy chọn như `-v`, `-vv`, `-vvv` và `-vvvv` giúp điều tra lỗi, nhưng tăng mức thông tin trong log. Tránh bật chế độ verbose/debug mà không kiểm soát khi chạy production, đặc biệt nếu module, plugin hoặc ứng dụng đích tự ghi request/response.

Dòng sau là **mẫu chống chỉ định** trên những phiên bản/môi trường không bảo đảm masking:

~~~yaml
# KHÔNG sử dụng để "kiểm tra mật khẩu đã giải mã"
- name: Ví dụ sai khi in token
  ansible.builtin.debug:
    var: app_api_token
~~~

Ngay cả khi `ansible-core 2.22` che được token đã đăng ký trong output của Ansible, hành động cố gắng in token vẫn là thói quen không cần thiết, có thể gây rủi ro khi chuyển sang luồng xử lý khác.

### 8.3. Log bên ngoài Ansible vẫn có thể lộ giá trị

Các đường rò rỉ thường gặp:

- Task gọi script có `print(secret)`, ghi exception kèm request headers hoặc in dữ liệu vào syslog.
- Log của CI thu stdout/stderr từ lệnh `curl`, unit test hoặc script riêng.
- Callback plugin bên thứ ba gửi nội dung sang hệ thống giám sát mà không tuân thủ cơ chế masking.
- Artifact CI chứa file cấu hình đã render hoặc tệp test chứa token.
- Webhook/API gateway, proxy, ứng dụng đích ghi Authorization header hoặc request body.
- Báo lỗi kéo theo giá trị secret đã được nối chuỗi, mã hóa hoặc biến đổi rồi xuất ra.

Điểm cần nhớ: **bật `no_log` cho task Ansible không điều khiển được mọi hệ thống ghi log bên ngoài Ansible**. Hãy xác định những nơi có thể thu thập hoặc lưu dữ liệu sau khi nó được giải mã.

## 9. Secret trong bộ nhớ, tiến trình và file tạm

Khi dùng secret, một số thành phần cần có plaintext trong RAM; đây là yêu cầu hoạt động bình thường. Có thể giảm bề mặt rủi ro bằng cách giới hạn quyền và tránh tạo bản sao không cần thiết, nhưng **Vault không cam kết bộ nhớ lúc chạy được mã hóa liên tục hoặc được xóa sạch ngay sau khi dùng**.

| Bề mặt | Điều gì có thể xảy ra? | Kiểm soát phù hợp |
|---|---|---|
| RAM của control node | Biến Vault đã giải mã, tham số task, dữ liệu template tồn tại trong tiến trình | Giảm người có quyền truy cập máy/runner, giữ môi trường ngắn hạn, quản lý quyền |
| RAM của managed node | Module hoặc ứng dụng nhận dữ liệu đã giải mã | Giới hạn quyền tiến trình, cô lập ứng dụng, cập nhật bản vá |
| Tham số dòng lệnh OS | `command` hoặc `shell` có thể đưa mật khẩu vào process arguments | Ưu tiên module có tham số chuyên dụng hoặc cách cấp secret tránh argv |
| Biến môi trường | Có thể bị tiến trình/quyền cao đọc hoặc bị công cụ giám sát ghi lại | Cân nhắc kênh cấp bí mật, giới hạn quyền và thời gian tồn tại |
| File tạm, swap, core dump | Bản plaintext có thể được tạo/lưu bởi editor, process, module hoặc runtime | Chính sách tmp, swap, dump, file mode và dọn dẹp phù hợp |
| File cấu hình đích | Ứng dụng thường yêu cầu plaintext để đọc | `owner`/`group`/`mode`, kiểm soát backup, quyền container/host |
| Log và artifact | Nội dung đã giải mã có thể bị lưu lâu hơn vòng đời tác vụ | `no_log`, `diff: false`, masking, retention và quyền truy cập |

### Đừng truyền token trong chuỗi lệnh shell khi có lựa chọn an toàn hơn

Ví dụ dễ rủi ro:

~~~yaml
# KHÔNG KHUYẾN NGHỊ: giá trị có thể xuất hiện trong process arguments
- name: Ví dụ lệnh không an toàn
  ansible.builtin.shell: "curl -H 'Authorization: Bearer {{ app_api_token }}' https://api.example.invalid/"
  no_log: true
~~~

Dù `no_log: true` che output do Ansible ghi, token vẫn có thể xuất hiện trong tham số tiến trình trên managed node, và command còn có các nguy cơ về quoting/escaping. Khi thao tác HTTP, cân nhắc module chuyên dụng `ansible.builtin.uri` với tham số phù hợp, giao thức TLS, cài đặt xác minh chứng chỉ và `no_log: true`:

~~~yaml
- name: Gửi yêu cầu API dùng token
  ansible.builtin.uri:
    url: https://api.example.invalid/v1/health
    method: GET
    headers:
      Authorization: "Bearer {{ app_api_token }}"
    validate_certs: true
    return_content: false
  no_log: true
~~~

Tên miền `example.invalid` chỉ để minh họa, không có dịch vụ thực tại địa chỉ đó. Ví dụ `uri` giúp tránh dựng lệnh shell chứa token, nhưng vẫn phải tin cậy máy chạy module, kết nối và dịch vụ nhận request; header vẫn chứa giá trị plaintext ở thời điểm sử dụng.

## 10. Rủi ro khi thao tác với Vault password và editor

### 10.1. Vault password là chìa khóa mở ciphertext

Nếu kẻ tấn công có **cả** file Vault mã hóa và mật khẩu giải mã của nó, họ có thể lấy lại secret. Không commit file password Vault, script in ra mật khẩu hoặc credential của secret manager cùng với dữ liệu mã hóa.

Một vài cách cung cấp password:

~~~bash
# Nhập tương tác
ansible-playbook -i inventory.ini site.yml --vault-id prod@prompt

# Lấy từ file/script được quản lý riêng
ansible-playbook -i inventory.ini site.yml --vault-id prod@/secure/path/vault-pass

# Cách dùng một password mặc định, nếu dự án chỉ có một vault
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
~~~

Đường dẫn `/secure/path/vault-pass` là chỗ giữ chỗ, không tồn tại mặc định. **File password Vault có thể chứa mật khẩu dạng plaintext**: phải đặt ngoài Git, bảo vệ quyền file và quyền truy cập máy. Trong CI, thường phù hợp hơn khi secret manager hoặc cơ chế cấp credential của nền tảng cung cấp mật khẩu cho phiên chạy, tránh ghi mật khẩu vào kho mã nguồn và artifact.

### 10.2. Nhãn Vault ID không tạo vùng cô lập bảo mật theo mặc định

Ví dụ:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --vault-id dev@prompt \
  --vault-id prod@prompt
~~~

Theo cấu hình mặc định, nhãn `dev`/`prod` chỉ là **gợi ý lựa chọn mật khẩu**, không phải ranh giới quyền. Ansible có thể thử các password khác nếu password có nhãn khớp không giải mã được. Nếu dự án cần chỉ thử mật khẩu trùng nhãn, có cấu hình `vault_id_match = True` trong phần `[defaults]` của `ansible.cfg`, nhưng điều đó không thay thế việc tách quyền sở hữu credential giữa các môi trường.

~~~ini
[defaults]
vault_id_match = True
~~~

Dùng mật khẩu/nguồn secret riêng cho production và hạn chế ai có thể truy xuất; chỉ đổi nhãn mà giữ chung mật khẩu không tạo được mức cô lập mong muốn.

### 10.3. `ansible-vault edit` và `view` cũng có rủi ro lộ plaintext

~~~bash
# Mở một file Vault để chỉnh sửa
ansible-vault edit --vault-id prod@prompt secrets/prod.yml

# Chỉ dùng trên terminal đáng tin cậy: lệnh này hiển thị secret
ansible-vault view --vault-id prod@prompt secrets/prod.yml
~~~

`edit` cho phép chỉnh sửa nội dung rõ trong editor rồi mã hóa lại khi lưu. Tuy nhiên, editor có thể tạo **swapfile**, **autosave**, **backup**, dữ liệu **clipboard**, lịch sử phiên, thư mục tạm hoặc plugin đồng bộ. Cần cấu hình editor để không lưu bản sao plaintext ngoài ý muốn; việc file Vault được mã hóa lại sau chỉnh sửa **không xóa mọi bản sao mà editor đã tạo**.

`ansible-vault decrypt` là thao tác khác với `edit`:

~~~bash
# CHỈ MINH HỌA: lệnh sau giải mã và lưu file plaintext trên đĩa
ansible-vault decrypt --vault-id prod@prompt secrets/prod.yml
~~~

Không chạy thao tác này trong repository chỉ để “xem thử secret”, vì file đích sẽ thành plaintext. Khi thực sự cần chuyển đổi, phải có kế hoạch xử lý file, bản sao lưu và lịch sử Git.

### 10.4. Không đưa secret vào command line hoặc lịch sử shell

~~~bash
# KHÔNG KHUYẾN NGHỊ: giá trị literal có thể nằm trong shell history
ansible-vault encrypt_string --vault-id prod@prompt 'REAL_SECRET_HERE' --name app_api_token
~~~

Thay vào đó, dùng `--stdin-name` như mục 3.2, hoặc lấy dữ liệu từ nguồn được bảo vệ và cấp vào quy trình phù hợp. Tránh bật shell tracing (`set -x` trên shell tương thích) khi thao tác secret và kiểm tra xem CI có in nguyên câu lệnh, tham số hay biến môi trường hay không.

## 11. Rò rỉ khi đưa file mã hóa tới máy đích

Một nhầm lẫn phổ biến là: “Vì `templates/secret.conf.j2` đã được Vault mã hóa nên file tạo trên server cũng mã hóa.” Điều này **sai** nếu bạn dùng các thao tác triển khai thông thường.

Theo tài liệu Ansible, khi một **file nguồn đã mã hóa** được chuyển qua các module như `copy`, `template`, `unarchive`, `script` hoặc `assemble` theo cách hỗ trợ giải mã bằng Vault, nội dung được giải mã để sử dụng trên managed node. Đây là thiết kế có chủ ý: phần mềm trên server thường cần đọc cấu hình rõ.

Ví dụ:

~~~yaml
- name: Triển khai cấu hình đã được giải mã tới server
  ansible.builtin.copy:
    src: secrets/application.ini.vault
    dest: /etc/example-app/application.ini
    decrypt: true
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

Giả định file `secrets/application.ini.vault` tồn tại và được Vault mã hóa. Giá trị `decrypt: true` ở đây làm rõ ý định dùng khả năng giải mã của module `copy`. File `/etc/example-app/application.ini` **không còn là file Vault ciphertext**, dù source trên control node vẫn mã hóa.

Đặt quyền file phù hợp và kiểm soát bản sao lưu, snapshot, quyền của dịch vụ. Nếu yêu cầu thực tế là dữ liệu phải mã hóa ngay trên đĩa của managed node, cần cơ chế *encryption at rest* ở lớp đĩa/dịch vụ hoặc khả năng tự quản lý mã hóa của ứng dụng; Vault một mình không cung cấp điều đó.

## 12. Bí mật trong các biến của inventory, role và collection

Vault áp dụng cho nội dung ở bất cứ nơi nào Ansible nạp biến, chẳng hạn:

~~~text
ansible-project/
├── inventory.ini
├── group_vars/
│   └── app_servers/
│       ├── config.yml         # Không nhạy cảm
│       └── vault.yml          # Nội dung được Vault mã hóa
├── roles/
│   └── app_service/
│       ├── defaults/main.yml  # Không đặt token thật ở đây
│       └── tasks/main.yml
└── site.yml
~~~

Lưu ý tên file và group ở trên chỉ mô tả cách tổ chức có thể dùng. Trong `group_vars`, nếu `vault.yml` mã hóa toàn bộ file, Ansible cần password để nạp các biến tương ứng.

Khi role cần secret:

- Đặt biến có tên rõ ràng, ví dụ `app_service_api_token`, để tránh trộn với những biến khác.
- Không để secret thật ở `roles/<role>/defaults/main.yml` hoặc trong example values được commit công khai.
- Nhận secret từ inventory mã hóa hoặc một nguồn quản lý secret tin cậy ở thời điểm chạy.
- Bảo vệ chính task sẽ tiêu thụ secret bằng `no_log`, `diff: false` nếu phù hợp, permission/transport đúng.
- Kiểm tra role/collection của bên thứ ba có xuất tham số, response hoặc nội dung file vào log hay không.

Việc giữ cùng một role cho staging và production không yêu cầu dùng cùng Vault password. Ngược lại, tách credential theo môi trường và phân quyền khác nhau là thực hành hợp lý để giảm phạm vi ảnh hưởng khi một nguồn bí mật bị lộ.

## 13. Kịch bản sự cố: file trên Git an toàn nhưng log CI bị lộ

Giả sử một nhóm có file `group_vars/prod/vault.yml` đã mã hóa. Một kỹ sư bổ sung task:

~~~yaml
# KHÔNG ĐƯỢC ĐƯA VÀO PIPELINE THẬT
- name: Debug dữ liệu kết nối
  ansible.builtin.debug:
    msg: "Đang dùng token {{ app_api_token }}"
~~~

Với những phiên bản Ansible cũ hoặc nguồn secret không được cơ chế masking nhận diện, output có thể hiển thị token thật. CI thu stdout, lưu log và cung cấp cho nhiều người hơn quyền xem Vault password. Một bí mật có thể được mã hóa hoàn hảo trong Git nhưng vẫn bị lộ qua log.

**Cách xử lý đúng tình huống:**

1. Loại bỏ task `debug` in secret, hoặc đổi thành chỉ in trạng thái không nhạy cảm, ví dụ `"Đã cấu hình token"`.
2. Đặt `no_log: true` cho task tiêu thụ token và `diff: false` cho thao tác có thể xuất nội dung file.
3. Kiểm tra những nơi khác đã nhận cùng giá trị: callback/log CI, artifact, log ứng dụng, error monitoring, output từ script.
4. Nếu đã có bằng chứng secret bị lộ, **thu hồi/rotate secret** theo quy trình hệ thống và kiểm soát log/artifact tồn lưu; chỉ xóa task khỏi playbook không làm secret cũ an toàn trở lại.
5. Thử lại trên môi trường thử nghiệm với **chuỗi giả**, quan sát rằng log không chứa chuỗi đó. Không dùng token thật làm dữ liệu kiểm thử rò rỉ.

Tương tự, nếu một file plaintext đã từng được commit lên Git rồi mới mã hóa bằng Vault, lịch sử Git có thể vẫn chứa phiên bản rõ. Cần đánh giá lịch sử, quyền truy cập repository và rotate secret đã lộ; mã hóa commit mới không xóa lịch sử cũ.

## 14. Quy trình an toàn đề xuất trước khi chạy playbook

~~~mermaid
flowchart TD
    A["Viết playbook / role"] --> B["Xác định tất cả secret và nơi dùng"]
    B --> C["Lưu ciphertext bằng Vault / secret manager"]
    C --> D["Cấp vault password riêng, giới hạn quyền"]
    D --> E["Rà soát task: no_log / diff / file mode"]
    E --> F["Test bằng dữ liệu giả trên staging"]
    F --> G{"Log và artifact có lộ dữ liệu?"}
    G -- Có --> E
    G -- Không --> H["Chạy thay đổi có kiểm soát"]
    H --> I["Kiểm tra log, quyền file và chính sách lưu trữ"]
~~~

Khi cần kiểm tra tác động trước khi chạy thật:

~~~bash
# Kiểm tra cấu trúc playbook
ansible-playbook -i inventory.ini site.yml --syntax-check --vault-id prod@prompt

# Chạy thử trong môi trường được phép, chỉ sử dụng dữ liệu giả
ansible-playbook -i inventory.ini site.yml --check --diff --vault-id prod@prompt
~~~

Đối với playbook có secret thật, `--check --diff` **không tự bảo đảm an toàn đầu ra**. Dù các task nhạy cảm đã có `no_log`/`diff: false`, hãy hiểu rằng callback, script phụ trợ và ứng dụng đích có thể có luồng ghi log riêng. Ngoài ra check mode có thể không mô phỏng đúng mọi thay đổi do module, quyền truy cập hoặc dependency giữa các task.

Để xác nhận không có secret xuất hiện trong log, chỉ dùng **giá trị giả do bạn tạo**, không phải token hoặc mật khẩu production. Sau khi nghiệm thu, gắn cấu hình callback/log an toàn vào pipeline và kiểm tra lại khi nâng `ansible-core` hoặc thay collection.

### Checklist trước production

| Câu hỏi | Nếu chưa trả lời rõ |
|---|---|
| Secret được mã hóa trong Git và bản sao lưu của control node? | Phân loại lại vị trí lưu và nguồn cấp secret |
| Vault password có được quản lý tách biệt với ciphertext? | Tách credential, giới hạn người và dịch vụ truy cập |
| Tất cả task tiêu thụ secret đã được rà soát output? | Dùng `no_log: true` khi phù hợp |
| Task tạo file nhạy cảm có quyền hạn chế và tắt diff? | Dùng `mode: "0600"`, owner/group thích hợp, `diff: false` |
| Có script, callback, log CI, backup, artifact nào khác nhận plaintext? | Rà soát và kiểm soát các đầu ra đó |
| Đã kiểm tra hành vi theo đúng phiên bản `ansible-core` đang triển khai? | Kiểm tra phiên bản và thử bằng dữ liệu giả |
| Có quy trình rotate và thu hồi secret sau sự cố? | Hoàn thiện trước khi dùng cho hệ thống quan trọng |

## 15. Bài thực hành tự kiểm tra

### Bài 1 — Đánh dấu ranh giới bảo vệ

Phân loại từng tình huống thuộc **at rest**, **in use**, **in transit** hay **in output**:

1. Một file `secrets/prod.yml` trong repository có header `$ANSIBLE_VAULT;1.2;AES256;prod`.
2. Giá trị `app_api_token` vừa được giải mã để dùng trong một task.
3. Module đưa token đến máy chủ qua kênh SSH đã cấu hình.
4. Task in `response.json` chứa token vào log CI.
5. Token được ghi vào `/etc/example-app/api-token` và ứng dụng trên máy đích đọc file.

Gợi ý: tình huống 5 liên quan **dữ liệu đã trở lại trạng thái lưu trữ trên đĩa**, nhưng lúc này là *plaintext*, không còn là Vault ciphertext. Đừng chỉ gắn nhãn; hãy chỉ ra cơ chế bảo vệ tương ứng.

### Bài 2 — Sửa playbook có nguy cơ rò rỉ

Cho playbook minh họa:

~~~yaml
- name: Ghi token
  ansible.builtin.copy:
    content: "{{ app_api_token }}"
    dest: /tmp/api-token

- name: Debug token
  ansible.builtin.debug:
    var: app_api_token
~~~

Hãy sửa theo ba mục tiêu: không in secret, hạn chế quyền file đích và tránh diff. Gợi ý: thay đường dẫn `/tmp` bằng thư mục cấu hình được quản lý, đặt `owner`/`group`/`mode: "0600"` và `no_log: true`, `diff: false` cho task; xóa `debug`. Giải thích vì sao ngay cả phiên bản Ansible mới có masking thì cũng nên bỏ bước in token.

### Bài 3 — Kiểm tra phạm vi `no_log`

Với ví dụ `register` ở mục 6, hãy dự đoán output của hai task. Tại sao task thứ hai vẫn truy cập được biến? Nếu `demo_result` chứa secret thật chưa được đăng ký cho masking, cần thay đổi những gì?

### Bài 4 — Phân tích sự cố

Một nhóm dùng Vault đúng cách, nhưng file `/etc/example-app/application.ini` chứa token có quyền `0644` trên máy đích; đồng thời CI bật `--diff` và lưu log 90 ngày. Hãy liệt kê **ít nhất ba đường rò rỉ** ngoài repository và đề xuất cách khắc phục cho từng đường.

### Câu hỏi ôn tập

1. Vault có bảo vệ secret trong RAM sau khi giải mã không?
2. `no_log: true` trên task A có tự động xóa secret trong `register` hoặc chặn task B in secret không?
3. `diff: false` khác `no_log: true` ở điểm nào?
4. Vì sao file được Vault mã hóa trên control node có thể được tạo thành plaintext trên managed node?
5. Từ `ansible-core 2.22`, nội dung Vault đã giải mã được bảo vệ thêm ở đâu? Điều đó có thay thế quản lý file đích không?
6. Vì sao mật khẩu Vault và ciphertext không nên để chung một nơi mà nhiều người cùng đọc được?

**Gợi ý đáp án:** (1) Không; (2) Không; (3) tắt diff của task so với ẩn output kết quả task; (4) phần mềm máy đích cần giá trị thật và Ansible giải mã khi copy/template theo cấu hình; (5) masking ở các điểm xuất dữ liệu do Ansible kiểm soát, không thay thế quản lý file/tiến trình; (6) có cả hai thì có thể giải mã dữ liệu lưu trữ.

## 16. Tóm tắt

- **Vault = mã hóa dữ liệu khi lưu trữ**, chủ yếu để giữ ciphertext trên Git/đĩa của control node.
- **Dữ liệu trong bộ nhớ và lúc sử dụng có thể là plaintext**; Vault không bảo vệ mọi tiến trình, file đích hoặc log.
- **`no_log: true`** che đầu ra task theo phạm vi của nó; **`diff: false`** tắt diff của task. Vẫn phải kiểm soát output từ các script, dịch vụ và công cụ bên ngoài.
- **`register` giữ giá trị thật**; việc một task được che output không tự bảo vệ mọi task sau.
- **`ansible-core 2.22`** bổ sung masking các secret đã đăng ký trong output do Ansible kiểm soát, nhưng không thay thế kiểm soát quyền truy cập, không mã hóa dữ liệu đang dùng và không bảo vệ mọi nơi dữ liệu có thể bị ghi lại.
- **Secret cần quản lý xuyên suốt vòng đời:** lúc tạo, lưu, giải mã, truyền, sử dụng, ghi file, kiểm tra, xoay vòng và thu hồi.

## Tài liệu tham khảo chính thức

- [Ansible Community Documentation — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): mục đích Vault và giới hạn bảo vệ data at rest.
- [Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html): mã hóa file/biến, editor và rủi ro với bản sao plaintext.
- [Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html): vault ID, nguồn password và thời điểm nội dung file xuất hiện dưới dạng giải mã.
- [Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `no_log` và cơ chế bảo vệ đầu ra.
- [Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html): hành vi từ `ansible-core 2.22` và giới hạn masking.
- [Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): sử dụng `--diff` và `diff: false`.
