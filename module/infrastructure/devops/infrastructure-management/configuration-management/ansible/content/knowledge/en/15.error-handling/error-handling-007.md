# Quản lý mã trả về, stdout và stderr khi gọi lệnh

## 1. Vì sao cần quản lý kết quả lệnh có chủ đích?

Trong playbook Ansible, đôi khi module chuyên dụng chưa đáp ứng thao tác cần làm, hoặc nhóm vận hành phải gọi một chương trình dòng lệnh do ứng dụng cung cấp. Khi đó, `ansible.builtin.command` hoặc `ansible.builtin.shell` thực thi chương trình trên máy đích và trả lại một đối tượng kết quả. Đối tượng này giúp Ansible biết lệnh chạy thành công hay thất bại, đã in nội dung gì và có cần đánh dấu task là thay đổi trạng thái hay không.

Ba trường thường được dùng:

- **`rc` (return code):** mã thoát của tiến trình. Quy ước phổ biến là `0` thành công, giá trị khác `0` biểu thị lỗi theo hợp đồng của chương trình.
- **`stdout`:** dữ liệu chương trình ghi ra luồng standard output.
- **`stderr`:** dữ liệu chương trình ghi ra luồng standard error, thường dùng cho chẩn đoán, cảnh báo hoặc lỗi.

Không thể kết luận chỉ từ việc `stderr` có nội dung rằng lệnh thất bại; một chương trình có thể ghi warning ra stderr nhưng trả `rc=0`. Tương tự, stdout có dòng “OK” không đủ chứng minh thao tác thành công nếu `rc` khác 0 hoặc chương trình có quy ước kết quả riêng.

Sau bài học, người học có thể:

1. Thu thập và đọc `rc`, `stdout`, `stderr` bằng `register`.
2. Phân biệt lỗi của tiến trình với quy tắc đánh giá task bằng `failed_when`.
3. Điều khiển trạng thái `changed` bằng `changed_when` để tránh handler chạy sai.
4. Chọn `command` hoặc `shell`, xử lý pipeline và mã thoát đúng.
5. Xây dựng retry, timeout, kiểm tra output và log an toàn mà không làm lộ dữ liệu nhạy cảm.

## 2. Vòng đời một lệnh trong Ansible

```mermaid
flowchart TD
    A["Task gọi command hoặc shell"]
    B["Tiến trình chạy trên managed node"]
    C["Ansible nhận rc, stdout, stderr"]
    D["register lưu kết quả theo host"]
    E["failed_when đánh giá task"]
    F["changed_when đánh giá changed"]
    G["Task tiếp tục hoặc host bị đánh dấu failed"]
    H["notify handler nếu task báo changed"]
    A --> B --> C --> D --> E --> F
    F --> G
    F --> H
```

Kết quả thường có dạng object tương tự:

```yaml
{
  "changed": true,
  "rc": 0,
  "stdout": "service-ready",
  "stderr": "",
  "cmd": "/usr/local/bin/check-service"
}
```

Đây là **minh họa cấu trúc**, không phải output cố định của mọi phiên bản/module. Các field bổ sung như `start`, `end`, `delta`, `stdout_lines`, `stderr_lines` hoặc `invocation` có thể xuất hiện tùy module. Hãy dùng tài liệu module và output thực tế thay vì giả định mọi chương trình trả cùng định dạng.

### 2.1. `rc` phản ánh hợp đồng của chương trình

Quy ước mã thoát phổ biến:

| Giá trị | Cách hiểu thường gặp | Lưu ý |
| --- | --- | --- |
| `0` | Thành công | Chương trình hoàn thành theo hợp đồng của nó; chưa chắc hệ thống đã đạt trạng thái nghiệp vụ mong muốn |
| `1` | Lỗi tổng quát hoặc kết quả “không đúng” | Ý nghĩa tùy chương trình; một số công cụ dùng `1` để biểu thị “không tìm thấy” |
| Giá trị khác `0` | Thường được xem là thất bại | Đọc exit-code contract của lệnh, không tự gán ý nghĩa chung cho từng số |

Ansible thường đánh dấu task `command`/`shell` là failed khi `rc` khác `0`. Nếu chương trình có quy ước riêng, chẳng hạn `1` nghĩa là “không có bản cập nhật”, cần viết điều kiện đánh giá dựa trên tài liệu chính thức của chương trình.

### 2.2. `stdout` và `stderr` là hai luồng riêng

Giả sử lệnh kiểm tra in kết quả ra stdout và warning ra stderr:

```text
stdout: service-ready
stderr: warning: optional plugin is not installed
rc:    0
```

Task có thể thành công dù stderr không rỗng. Nếu cần kiểm tra một thông điệp cụ thể, hãy kiểm tra đúng luồng và nội dung đã được chuẩn hóa:

```yaml
- name: Kiểm tra dịch vụ đã sẵn sàng
  ansible.builtin.command: /usr/local/bin/check-service
  register: service_check
  changed_when: false
  failed_when: service_check.rc != 0 or 'service-ready' not in service_check.stdout
```

Task này chỉ đọc trạng thái nên đặt `changed_when: false`. Điều kiện `failed_when` xác nhận cả mã thoát và nội dung cần có. Nếu chương trình có thể trả nhiều ngôn ngữ hoặc định dạng output thay đổi theo phiên bản, hãy ưu tiên output có cấu trúc (JSON/API) thay vì so khớp chuỗi tự do.

## 3. Chọn `command` hay `shell`?

### 3.1. Ưu tiên `command` khi không cần shell

`ansible.builtin.command` chạy chương trình trực tiếp, không thông qua shell. Dùng nó cho thao tác có executable và đối số rõ ràng:

```yaml
- name: Đọc phiên bản ứng dụng
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - --version
  register: app_version
  changed_when: false
```

Dùng `argv` giúp tách executable và từng đối số, hạn chế lỗi quoting và shell injection. Nếu dùng dạng chuỗi `cmd`, module xử lý theo quy tắc tách đối số riêng; nó không mở rộng biến môi trường, pipe, redirect hay wildcard như một shell đầy đủ.

Các trường hợp không cần shell:

- Chạy executable với tham số đã biết.
- Đọc phiên bản, trạng thái hoặc danh sách.
- Gọi script trực tiếp khi interpreter/shebang và đường dẫn đã rõ.
- Muốn giảm bề mặt lỗi do quoting hoặc ký tự đặc biệt.

### 3.2. Dùng `shell` khi thực sự cần tính năng shell

`ansible.builtin.shell` chạy lệnh qua shell trên managed node (mặc định thường là `/bin/sh`). Dùng khi cần pipe, redirect, biến shell, compound command hoặc cú pháp shell:

```yaml
- name: Tìm số dòng lỗi trong log
  ansible.builtin.shell: "grep -i 'error' /var/log/example-app/app.log | wc -l"
  register: error_count
  changed_when: false
```

Vì có shell, cần quan tâm quoting và dữ liệu không tin cậy. Không nối trực tiếp input do người dùng/API cung cấp vào một chuỗi lệnh. Nếu có thể, truyền đối số bằng `command.argv`; nếu buộc phải shell, validate/allowlist dữ liệu và quote theo đúng shell đang sử dụng.

### 3.3. Pipeline có thể che mã lỗi của lệnh đầu

Với nhiều shell kiểu POSIX, mã thoát của pipeline mặc định thường là mã của **lệnh cuối cùng**. Ví dụ:

```bash
grep "critical" /path/that/does/not/exist | wc -l
```

`grep` có thể thất bại nhưng `wc` vẫn chạy và trả `rc=0`, khiến Ansible tưởng cả pipeline thành công. Khi dùng Bash, có thể bật `pipefail`:

```yaml
- name: Tìm lỗi mà vẫn giữ mã lỗi từ pipeline
  ansible.builtin.shell: |
    set -o pipefail
    grep -i 'critical' /var/log/example-app/app.log | wc -l
  args:
    executable: /bin/bash
  register: critical_count
  changed_when: false
```

`set -o pipefail` làm pipeline trả mã lỗi khác 0 nếu một lệnh trong pipeline thất bại (theo quy tắc Bash). Chỉ dùng khi `/bin/bash` có trên host và phù hợp với script; `/bin/sh` không nhất thiết hỗ trợ `pipefail`. Nếu `grep` trả `1` đơn giản vì không tìm thấy chuỗi, chương trình có thể coi đó là kết quả hợp lệ; khi ấy cần viết `failed_when` thể hiện rõ hợp đồng mong muốn.

## 4. Lưu kết quả bằng `register`

### 4.1. Đọc các field cơ bản

```yaml
---
- name: Thu thập thông tin bằng chương trình CLI
  hosts: app
  gather_facts: false
  tasks:
    - name: Lấy phiên bản ứng dụng
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - --version
      register: version_result
      changed_when: false

    - name: Hiển thị kết quả đã kiểm tra
      ansible.builtin.debug:
        msg:
          - "rc={{ version_result.rc }}"
          - "version={{ version_result.stdout | trim }}"
```

`register` lưu kết quả trong biến gắn với **host hiện tại**. Khi chạy trên nhiều host, `version_result` của mỗi host có giá trị riêng. Trong play sau cùng lần chạy, có thể truy cập qua `hostvars` nếu host đã thực hiện task tạo biến và biến còn trong ngữ cảnh.

### 4.2. Trường dạng dòng

Ngoài chuỗi `stdout` và `stderr`, kết quả có thể cung cấp `stdout_lines` và `stderr_lines` để xử lý theo từng dòng:

```yaml
- name: Đọc danh sách feature đã bật
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - features
      - --list-enabled
  register: feature_result
  changed_when: false

- name: Kiểm tra feature payments có trong danh sách
  ansible.builtin.assert:
    that:
      - "'payments' in feature_result.stdout_lines"
```

`stdout_lines` thường tiện hơn khi kiểm tra từng mục. Tuy nhiên, nó chỉ chia văn bản thành các dòng; không biến output tùy ý thành cấu trúc dữ liệu đáng tin cậy. Nếu chương trình hỗ trợ JSON, ưu tiên yêu cầu JSON rồi parse và kiểm tra schema.

### 4.3. `register` sau task skip hoặc failed

Một biến `register` không phải lúc nào cũng chứa các field mà task phía sau mong đợi. Nếu task bị skip do `when`, kết quả có thể mang trạng thái `skipped`; nếu command thất bại và play chưa dừng vì cấu hình đặc biệt, kết quả có thể chứa `failed`, `rc` và output lỗi. Trước khi đọc `stdout`, hãy kiểm tra biến và trạng thái:

```yaml
- name: Chỉ dùng kết quả khi task thực sự chạy
  ansible.builtin.debug:
    msg: "{{ check_result.stdout | default('chưa có output') }}"
  when:
    - check_result is defined
    - not (check_result.skipped | default(false))
```

Không dùng `ignore_errors` chỉ để tránh play dừng mà không có kế hoạch xử lý trạng thái. Nếu tiếp tục sau lỗi là chủ đích, phải phân loại kết quả và xử lý lỗi rõ ràng ở task sau.

## 5. Điều khiển thành công bằng `failed_when`

### 5.1. Mã thoát khác 0 nhưng là kết quả nghiệp vụ hợp lệ

Một số lệnh sử dụng mã thoát để biểu thị trạng thái thay vì lỗi. Chẳng hạn `grep` trả `0` khi tìm thấy, `1` khi không tìm thấy, và thường dùng mã khác cho lỗi thực thi. Nếu câu hỏi là “dòng cấu hình đã tồn tại chưa?”, `rc=1` có thể là kết quả hợp lệ:

```yaml
- name: Kiểm tra khóa feature có trong file hay chưa
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - -x
      - feature_enabled=true
      - /etc/example-app/features.conf
  register: feature_line
  changed_when: false
  failed_when: feature_line.rc not in [0, 1]
```

Task được coi là failed nếu `rc` không thuộc `0` hoặc `1`. Sau đó có thể diễn giải:

```yaml
- name: Báo trạng thái feature
  ansible.builtin.debug:
    msg: "{{ 'đã bật' if feature_line.rc == 0 else 'chưa bật' }}"
```

Ví dụ giả định file tồn tại, quyền đọc phù hợp, và grep chạy trên máy Linux. Nếu file không tồn tại, `grep` thường trả mã lỗi khác `1` (thường là `2`), nên task sẽ failed theo điều kiện. Cách phân loại này phải dựa trên exit-code contract của chương trình.

### 5.2. Dùng danh sách điều kiện hay một biểu thức

Các ví dụ sau khác nhau:

```yaml
# Danh sách: các điều kiện thường được kết hợp theo AND
failed_when:
  - result.rc != 0
  - "'fatal' in result.stderr"

# Một biểu thức: chủ động dùng OR
failed_when: result.rc != 0 or 'fatal' in result.stderr
```

Ở dạng danh sách, Ansible yêu cầu **mọi điều kiện** trong danh sách đúng thì task mới bị đánh dấu failed (AND). Nếu muốn thất bại khi *một trong hai* điều kiện xuất hiện, viết một biểu thức có `or` như ví dụ thứ hai. Đây là lỗi cấu hình thường gặp: chuyển biểu thức `A or B` thành danh sách hai dòng có thể thay đổi logic thành `A and B`.

### 5.3. Không bỏ qua lỗi thật

Ví dụ không nên viết:

```yaml
- name: Chạy migration
  ansible.builtin.command: /usr/local/bin/app-migrate
  failed_when: false
```

Task luôn được coi là không failed theo điều kiện tự đặt, kể cả khi migration trả mã lỗi. Nếu cần chấp nhận một mã cụ thể, hãy cho phép đúng trường hợp đó:

```yaml
- name: Chạy kiểm tra migration
  ansible.builtin.command: /usr/local/bin/app-migrate --check
  register: migration_check
  changed_when: false
  failed_when: migration_check.rc not in [0, 3]
```

Trong ví dụ, `3` chỉ được cho phép nếu tài liệu chương trình định nghĩa rõ là “cần migration” hoặc trạng thái hợp lệ. Không tự chọn một mã bất kỳ để bỏ qua lỗi; nên ghi comment hoặc tài liệu hóa ý nghĩa mã đặc biệt.

## 6. Điều khiển changed bằng `changed_when`

### 6.1. Vì sao command read-only cần `changed_when: false`?

Ansible thường không thể biết một lệnh tùy ý có làm thay đổi hệ thống hay không. Module `command`/`shell` có thể báo `changed` theo mặc định khi được thực thi (ngoại lệ liên quan `creates`/`removes`), ngay cả khi lệnh chỉ đọc trạng thái. Điều đó ảnh hưởng recap và đặc biệt quan trọng nếu task có `notify` handler.

Ví dụ kiểm tra trạng thái:

```yaml
- name: Đọc trạng thái dịch vụ
  ansible.builtin.command:
    argv:
      - systemctl
      - is-active
      - example-app
  register: service_state
  changed_when: false
  failed_when: service_state.rc != 0
```

Task này chỉ đọc trạng thái; không reload/restart dịch vụ. Đặt `changed_when: false` ngăn task báo thay đổi giả và không kích hoạt handler do trạng thái “changed”.

### 6.2. Đánh dấu changed theo kết quả nghiệp vụ

Nếu lệnh thật sự thay đổi trạng thái nhưng chương trình không có module Ansible riêng, hãy định nghĩa điều kiện dựa trên output đã kiểm chứng:

```yaml
- name: Đồng bộ cấu hình từ công cụ ứng dụng
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - sync-config
  register: sync_result
  changed_when: "'configuration updated' in sync_result.stdout"
  failed_when: sync_result.rc != 0
  notify: Restart example app
```

Ví dụ giả định CLI trả chính xác thông điệp `configuration updated` khi thực hiện thay đổi và không trả thông điệp này khi đã đồng bộ. Hợp đồng output cần ổn định; nếu phiên bản khác dùng ngôn ngữ/format khác, điều kiện phải cập nhật. Nếu chương trình không cung cấp output đáng tin để xác định thay đổi, không nên tự suy đoán; hãy dùng module chuyên dụng hoặc kiểm tra trạng thái trước/sau.

### 6.3. `creates` và `removes`

`command` có thể bỏ qua lệnh khi một đường dẫn đã tồn tại hoặc không tồn tại:

```yaml
- name: Chỉ chạy script cài đặt nếu marker chưa tồn tại
  ansible.builtin.command:
    argv:
      - /usr/local/bin/install-example
    creates: /var/lib/example-app/installed.marker
```

`creates` khiến Ansible bỏ qua lệnh nếu file đã tồn tại; `removes` làm điều ngược lại, chỉ chạy khi file được chỉ định tồn tại. Cách này hữu ích cho lệnh cài đặt một lần, nhưng chỉ là **điều kiện file**, không phải kiểm tra đầy đủ trạng thái ứng dụng. File marker có thể tồn tại dù cài đặt bị hỏng hoặc đã đổi phiên bản. Với quản lý package/service, hãy ưu tiên module idempotent như `package`, `service` hoặc module của ứng dụng.

## 7. Retry, until, delay và timeout

### 7.1. Chờ một dịch vụ sẵn sàng

Một lệnh kiểm tra có thể chưa thành công ngay sau khi service restart. Dùng `retries`, `delay` và `until` để thử lại:

```yaml
- name: Chờ ứng dụng phản hồi health check
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-example-app
      - --ready
  register: readiness
  changed_when: false
  failed_when: readiness.rc != 0
  retries: 10
  delay: 3
  until: readiness.rc == 0 and 'ready' in readiness.stdout
```

Ansible chạy lại task cho tới khi điều kiện `until` đúng hoặc hết số lần thử. `retries: 10` với `delay: 3` có nghĩa có tối đa số lần thử theo cấu hình và khoảng nghỉ giữa các lần; thời gian thực tế còn phụ thuộc thời lượng mỗi lệnh, kết nối và cách Ansible áp dụng lần thử. Hãy chọn tổng thời gian chờ phù hợp với SLA khởi động của ứng dụng.

`until` là điều kiện dừng retry; `failed_when` là quy tắc đánh dấu task failed. Nếu điều kiện until cuối cùng không bao giờ đúng, task sẽ thất bại sau khi hết retries. Không đặt retry cho thao tác không an toàn hoặc không idempotent như charge payment, tạo user không kiểm soát hoặc migration không hỗ trợ chạy lại.

### 7.2. Timeout cho tiến trình

Có thể giới hạn thời gian chạy của lệnh bằng tham số `timeout` của module command/shell ở các phiên bản hỗ trợ. Ví dụ:

```yaml
- name: Giới hạn thời gian kiểm tra endpoint nội bộ
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-example-app
    timeout: 15
  register: check_result
  changed_when: false
```

Kiểm tra tài liệu module của phiên bản đang sử dụng để xác nhận tham số có sẵn và cách nó xử lý tiến trình con. Timeout ở module không thay thế timeout của connection, API client hoặc chính ứng dụng.

## 8. Chọn cấu trúc dữ liệu và xử lý output đáng tin

### 8.1. Ưu tiên output có cấu trúc

Nếu CLI hỗ trợ JSON:

```yaml
- name: Lấy trạng thái dạng JSON
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - status
      - --output
      - json
  register: status_result
  changed_when: false
  failed_when: status_result.rc != 0

- name: Parse JSON và xác minh cấu trúc
  ansible.builtin.set_fact:
    app_status: "{{ status_result.stdout | from_json }}"

- name: Kiểm tra trạng thái ứng dụng
  ansible.builtin.assert:
    that:
      - app_status.state is defined
      - app_status.state == 'ready'
```

`from_json` parse chuỗi thành cấu trúc dữ liệu. Nếu stdout không phải JSON hợp lệ, việc parse sẽ lỗi; do đó chỉ dùng khi chương trình đảm bảo định dạng. Với dữ liệu không tin cậy, cần kiểm tra schema, kiểu, kích thước và giá trị hợp lệ trước khi sử dụng làm đầu vào thay đổi hạ tầng.

### 8.2. Không parse output bằng cách cắt chuỗi thiếu kiểm soát

Tránh phụ thuộc vào vị trí cột/field của output dành cho con người, ví dụ `awk '{print $3}'` trên một lệnh có format thay đổi theo locale hoặc version. Ưu tiên:

- CLI/API có `--json` hoặc định dạng máy đọc được.
- Module Ansible chuyên dụng trả mapping/list có schema rõ.
- Validate kết quả với `assert`, kiểm tra key, type và miền giá trị.
- Nếu chỉ có text, dùng regex hẹp theo hợp đồng đã xác nhận và kiểm tra trường hợp thiếu/trùng.

### 8.3. Chuẩn hóa dòng và khoảng trắng

`stdout` là chuỗi; khi so sánh giá trị một dòng, thường dùng `trim`:

```yaml
- name: Đọc mode của ứng dụng
  ansible.builtin.command: /usr/local/bin/example-app --mode
  register: mode_result
  changed_when: false

- name: Kiểm tra mode
  ansible.builtin.assert:
    that:
      - mode_result.stdout | trim == 'production'
```

Chỉ dùng `trim` khi khoảng trắng đầu/cuối không có ý nghĩa trong hợp đồng output. Với output nhiều dòng hoặc định dạng có khoảng trắng quan trọng, giữ nguyên và xử lý theo cấu trúc phù hợp.

## 9. Bảo mật stdout, stderr và log

stdout/stderr có thể chứa đường dẫn nội bộ, username, token, câu lệnh đầy đủ hoặc dữ liệu do người dùng cung cấp. Không nên đưa toàn bộ object `register` vào debug hoặc ticket mà chưa kiểm tra:

```yaml
# Tránh trên môi trường thật nếu lệnh có thể trả secrets:
- name: Không debug toàn bộ kết quả
  ansible.builtin.debug:
    var: command_result
```

Với task xử lý bí mật, dùng `no_log: true`:

```yaml
- name: Đăng nhập CLI bằng credential được cấp an toàn
  ansible.builtin.command:
    argv:
      - /usr/local/bin/example-app
      - auth
      - --token
      - "{{ app_api_token }}"
  register: auth_result
  no_log: true
  changed_when: false
  failed_when: auth_result.rc != 0
```

Ví dụ minh họa cách che output task, nhưng truyền token qua đối số dòng lệnh vẫn có thể làm token xuất hiện trong process list hoặc audit của hệ điều hành. Ưu tiên cơ chế credential file có permission hạn chế, file descriptor, environment/credential provider được hỗ trợ, hoặc module/API chuyên dụng không lộ secret trong argv. `no_log` giảm việc Ansible hiển thị dữ liệu; nó **không mã hóa dữ liệu tại nguồn, không xóa secrets khỏi process list và không bảo vệ mọi hệ thống log bên ngoài**.

Nếu cần chẩn đoán task có `no_log`, không nên tắt che log trên production chỉ để xem output. Dùng môi trường lab với dữ liệu giả, hoặc chỉnh lệnh để trả về thông tin đã lọc không chứa bí mật.

## 10. Playbook thực hành: phân loại thành công, chưa có và lỗi thật

Ví dụ giả định chương trình `/usr/local/bin/example-app` cung cấp lệnh `feature-status` với hợp đồng:

- `rc=0`: feature đã bật.
- `rc=1`: feature chưa bật.
- `rc≥2`: lỗi thực thi hoặc lỗi hệ thống.

Đây là **hợp đồng giả định để học cách xử lý**, không phải quy ước chung của Ansible hay của mọi CLI.

```yaml
---
- name: Kiểm tra feature và báo cáo kết quả
  hosts: app
  gather_facts: false
  become: false
  tasks:
    - name: Đọc trạng thái feature payments
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - feature-status
          - payments
      register: feature_status
      changed_when: false
      failed_when: feature_status.rc not in [0, 1]

    - name: Hiển thị kết quả theo host
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{
            'payments enabled'
            if feature_status.rc == 0
            else 'payments not enabled'
          }}

    - name: Kích hoạt feature nếu chưa bật
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - feature-enable
          - payments
      register: enable_result
      when: feature_status.rc == 1
      changed_when: enable_result.rc == 0
      failed_when: enable_result.rc != 0

    - name: Xác minh lại feature sau khi kích hoạt
      ansible.builtin.command:
        argv:
          - /usr/local/bin/example-app
          - feature-status
          - payments
      register: verify_status
      changed_when: false
      failed_when: verify_status.rc != 0
```

Trình tự: task đầu phân loại ba trường hợp; nếu feature chưa bật (`rc=1`), task thứ hai mới chạy. Task cuối đọc trạng thái lại và chỉ thành công khi chương trình trả `rc=0`. Trong ví dụ này `changed_when` của lệnh kích hoạt dựa trên thành công, nhưng chỉ đúng nếu chương trình bảo đảm lệnh đó thay đổi trạng thái khi được gọi. Nếu lệnh trả `rc=0` cả khi feature vốn đã bật, cần xác định trạng thái trước/sau hoặc dùng module chuyên dụng để báo changed chính xác.

Trong triển khai thật, việc task thứ hai chỉ chạy khi trạng thái ban đầu là `1`; nếu có tiến trình khác thay đổi feature giữa lúc kiểm tra và kích hoạt, CLI phải tự xử lý cạnh tranh an toàn. Nếu không, hãy dùng API có cơ chế compare-and-set hoặc transaction.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Task failed dù chương trình in “not found” | Chương trình dùng `rc=1` cho trạng thái không tìm thấy | Đọc hợp đồng exit code, viết `failed_when` cho phép đúng mã đó |
| Task thành công nhưng thao tác không đúng | Chỉ kiểm tra `rc=0` mà không kiểm tra nội dung/kết quả nghiệp vụ | Kiểm tra stdout có cấu trúc hoặc truy vấn trạng thái sau thao tác |
| Có stderr nhưng task vẫn thành công | Chương trình ghi warning ra stderr và trả `rc=0` | Phân loại theo rc và nội dung được tài liệu hóa, không coi stderr khác rỗng là lỗi tự động |
| Pipeline báo thành công dù lệnh đầu lỗi | Shell trả mã thoát của lệnh cuối | Dùng Bash `set -o pipefail` hoặc tránh pipeline |
| Handler chạy sau lệnh chỉ đọc | `command`/`shell` báo changed mặc định | Đặt `changed_when: false` |
| Handler không chạy dù thao tác có đổi | `changed_when` sai hoặc task không gửi `notify` | Xác định điều kiện changed theo hợp đồng output, kiểm tra tên handler |
| Task sau lỗi vì `stdout` undefined | Task trước bị skip hoặc biến register chưa được tạo | Kiểm tra `is defined` và trạng thái skipped/failed |
| Lệnh chạy chậm vô hạn | Không giới hạn runtime hoặc lệnh chờ tài nguyên | Dùng timeout phù hợp, kiểm tra timeout của connection/ứng dụng |
| Retry tạo dữ liệu trùng | Thao tác không idempotent nhưng bị thực thi nhiều lần | Thiết kế idempotency key, kiểm tra trạng thái trước hoặc dùng module phù hợp |
| Log làm lộ token | Debug/register hoặc command output hiển thị dữ liệu nhạy cảm | `no_log: true`, lọc output, bảo vệ log và không truyền secret qua argv nếu có lựa chọn tốt hơn |
| Output thay đổi sau nâng cấp CLI | Điều kiện grep/regex phụ thuộc format người đọc | Dùng JSON/API và test contract theo phiên bản |

## 12. Bài tập tự kiểm tra

**Câu 1.** Một lệnh trả `rc=0`, `stdout="ready"` và `stderr="warning: cache unavailable"`. Có thể kết luận task failed không? Cần thêm thông tin nào?

**Câu 2.** Vì sao `command` phù hợp hơn `shell` khi chạy `/usr/bin/example --name app01` với tham số đã tách rõ?

**Câu 3.** Với pipeline `grep error app.log | wc -l`, vì sao `rc=0` chưa chứng minh grep thành công? Viết cách dùng Bash `pipefail`.

**Câu 4.** Một task chỉ đọc trạng thái service nhưng recap cho thấy `changed`. Cần dùng điều kiện nào và vì sao?

**Câu 5.** `failed_when` là một danh sách gồm `result.rc != 0` và `'fatal' in result.stderr`. Điều kiện logic có ý nghĩa gì? Muốn failed nếu một trong hai điều kiện đúng thì viết thế nào?

**Câu 6.** Chương trình dùng `rc=1` để chỉ trạng thái “feature chưa bật”, còn `rc=2` là lỗi. Hãy viết `failed_when` để chỉ mã `0` và `1` được chấp nhận.

**Câu 7.** Vì sao `no_log: true` không làm cho việc truyền token qua command-line arguments trở nên an toàn tuyệt đối?

**Câu 8.** Một lệnh tạo tài nguyên bị đặt `retries: 5` nhưng không có cơ chế idempotency. Điều gì có thể xảy ra khi request đầu đã thành công ở phía server nhưng kết nối trả kết quả lỗi?

**Gợi ý đáp án:** (1) Không đủ căn cứ; rc=0 thường là thành công, stderr có thể là warning; kiểm tra hợp đồng ứng dụng và trạng thái nghiệp vụ. (2) command chạy trực tiếp, không cần shell nên giảm rủi ro quoting/injection. (3) Lệnh wc có thể trả 0 dù grep lỗi; dùng `ansible.builtin.shell` với `executable: /bin/bash` và `set -o pipefail`. (4) `changed_when: false` vì task chỉ đọc, tránh recap changed giả và notify handler ngoài ý muốn. (5) Danh sách kết hợp AND; dùng một biểu thức `result.rc != 0 or 'fatal' in result.stderr` nếu muốn OR. (6) `failed_when: result.rc not in [0, 1]`. (7) Token vẫn có thể xuất hiện trong process list/audit hoặc log hệ điều hành; no_log chỉ che output Ansible ở phạm vi task. (8) Retry có thể tạo tài nguyên trùng; cần idempotency key hoặc kiểm tra trạng thái trước/sau.

## Tài liệu tham khảo

- [Ansible — ansible.builtin.command module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — ansible.builtin.shell module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Loops and retries](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible — Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
