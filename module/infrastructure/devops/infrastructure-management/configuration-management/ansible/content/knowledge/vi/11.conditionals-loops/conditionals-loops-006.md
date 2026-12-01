# Đọc `results` khi `register` được dùng với vòng lặp trong Ansible

Một playbook Ansible thường phải kiểm tra trạng thái của nhiều dịch vụ, nhiều thư mục hoặc nhiều địa chỉ trước khi quyết định bước cấu hình tiếp theo. Ta có thể dùng `loop` để chạy cùng một task trên từng phần tử và dùng `register` để lưu kết quả. Tuy nhiên, kết quả của **một task có vòng lặp** có cấu trúc khác với kết quả của task chỉ chạy một lần.

Điểm cốt lõi là: **`register` kết hợp `loop` tạo biến chứa danh sách `results`**, trong đó mỗi phần tử là kết quả của **một lượt lặp**. Muốn đọc `stdout`, `rc`, `changed`, `failed` hoặc `skipped` cho từng phần tử, cần đi vào danh sách này thay vì chỉ truy cập một trường ở cấp ngoài.

Trong chương *Điều kiện và vòng lặp*, hiểu cấu trúc kết quả giúp bạn áp dụng `when`, kiểm tra lệnh trả về, lọc các mục thành công/thất bại, tạo báo cáo và quyết định thay đổi trên nhiều máy có thể kiểm soát được.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `register` khi không có `loop` và khi có `loop`.
- Đọc cấu trúc `registered_var.results` và tìm kết quả tương ứng với từng phần tử ban đầu.
- Phân biệt trạng thái tổng hợp `changed`/`failed`/`skipped` với trạng thái từng lượt lặp.
- Sử dụng `when`, `default`, `is skipped`, `selectattr`, `rejectattr` và `map` để xử lý kết quả an toàn.
- Hiểu tác động của `loop_control.loop_var`, `loop_control.label`, `until`, `ignore_errors` và dữ liệu `register` trên từng host.
- Thực hành đọc, lọc và kiểm chứng kết quả vòng lặp trên `localhost` mà không thay đổi hệ thống.

## 1. Ôn lại `loop` và `register`

**`loop`** đưa từng phần tử của một danh sách vào một task. Theo mặc định, phần tử hiện tại được truy cập qua biến `item`:

```yaml
- name: In tung ten dich vu
  ansible.builtin.debug:
    msg: "Dich vu: {{ item }}"
  loop:
    - nginx
    - ssh
    - cron
```

Task trên được lặp ba lần và tạo ba thông báo.

**`register`** lưu kết quả một task vào biến để các task tiếp theo có thể tham chiếu:

```yaml
- name: Lay ten tai khoan hien tai
  ansible.builtin.command: id -un
  register: account_check
  changed_when: false

- name: Hien thi stdout cua task don
  ansible.builtin.debug:
    msg: "{{ account_check.stdout }}"
```

Với task không có vòng lặp, biến `account_check` thường là một dictionary chứa trực tiếp các trường `stdout`, `rc`, `stderr`, `changed`... (tùy module). Vì vậy `account_check.stdout` có ý nghĩa.

Khi thêm `loop`, một task tạo **nhiều kết quả**. Không nên suy luận rằng biến đăng ký có một `stdout` đại diện cho mọi lần chạy.

## 2. Cấu trúc `results` khi `register` đi cùng `loop`

Xét ví dụ chỉ đọc trên hệ điều hành POSIX:

```yaml
- name: In tung gia tri qua lenh printf
  ansible.builtin.command:
    argv:
      - printf
      - "%s"
      - "{{ item }}"
  loop:
    - alpha
    - beta
  register: echo_batch
  changed_when: false
```

Ansible chạy lệnh `printf` hai lần, rồi lưu một cấu trúc có dạng khái quát:

```yaml
echo_batch:
  changed: false
  failed: false
  msg: All items completed
  results:
    - item: alpha
      rc: 0
      stdout: alpha
      stderr: ""
      changed: false
      failed: false
      # ... có thể có cmd, stdout_lines, delta...
    - item: beta
      rc: 0
      stdout: beta
      stderr: ""
      changed: false
      failed: false
      # ... có thể có cmd, stdout_lines, delta...
```

Đây là **sơ đồ minh họa**, không phải bản ghi byte-for-byte của Ansible. Các trường được trả về phụ thuộc module, tình huống, phiên bản và cấu hình callback; không phải lần chạy nào cũng có mọi khóa trong bảng minh họa.

```text
echo_batch
  |
  +-- changed / failed / skipped      <- trạng thái tổng hợp của task
  |
  +-- results                         <- DANH SÁCH kết quả từng lượt
       |
       +-- [0] { item: alpha, stdout: alpha, rc: 0, ... }
       |
       +-- [1] { item: beta,  stdout: beta,  rc: 0, ... }
```

| Đường dẫn | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `echo_batch` | Dictionary | Kết quả tổng hợp của task có vòng lặp. |
| `echo_batch.results` | List | Danh sách các kết quả của từng lượt lặp. |
| `echo_batch.results[0]` | Dictionary | Kết quả của lượt lặp đầu tiên. |
| `echo_batch.results[0].item` | String trong ví dụ | Giá trị đầu vào `alpha` của lượt lặp đầu tiên. |
| `echo_batch.results[0].stdout` | String | Chuỗi đầu ra của lệnh `printf`. |
| `echo_batch.results[0].rc` | Integer | Mã trả về của lệnh, thông thường `0` khi thành công. |
| `echo_batch.changed` | Boolean | Trạng thái thay đổi **tổng hợp** của task. |

### 2.1. Cách đọc đúng và cách đọc sai

```yaml
- name: In stdout cua muc dau tien
  ansible.builtin.debug:
    msg: "{{ echo_batch.results[0].stdout }}"
```

Hoặc, để xử lý tất cả phần tử, lặp lại trên `results`:

```yaml
- name: In tat ca ket qua theo tung muc
  ansible.builtin.debug:
    msg: "Input={{ item.item }}; output={{ item.stdout }}; rc={{ item.rc }}"
  loop: "{{ echo_batch.results }}"
```

Ở task thứ hai, **`item` của vòng lặp mới là một dictionary kết quả**; còn `item.item` bên trong nó chính là phần tử của vòng lặp ban đầu. Đây là điểm dễ gây nhầm:

```text
Vòng lặp ban đầu:        item = "alpha"
Vòng lặp đọc kết quả:    item = {item: "alpha", stdout: "alpha", rc: 0, ...}
                         item.item    = "alpha"
                         item.stdout  = "alpha"
```

Ngược lại, `echo_batch.stdout` thường **không tồn tại** đối với task đã sử dụng `loop`; việc truy cập trường này dễ gây lỗi biến không có thuộc tính `stdout`.

### 2.2. Khi nào có thể dựa vào chỉ số?

`results[0]`, `results[1]` hữu ích để quan sát dữ liệu đơn giản, nhưng không nên mặc định rằng phần tử thứ hai **luôn** tương ứng một dịch vụ cố định trong mọi lần chạy. Danh sách đầu vào có thể thay đổi, có phần tử bị skip hoặc được sinh động từ inventory/API.

Khi phân tích, ưu tiên đọc lại định danh ban đầu qua `item`, ví dụ `result.item.name`, thay vì gắn ý nghĩa nghiệp vụ vào chỉ số. Với bài kiểm tra hai phần tử cố định, truy cập theo chỉ số vẫn hợp lệ nếu đã chắc chắn danh sách có đủ phần tử.

## 3. Các trường trong kết quả của từng lượt lặp

Không phải module nào cũng trả cùng một cấu trúc. `ansible.builtin.command`/`shell` thường có `rc`, `stdout`, `stderr`; module quản lý tệp như `file` hoặc `stat` trả về những thuộc tính khác.

| Trường thường gặp | Khi nào hữu ích? | Lưu ý |
| --- | --- | --- |
| `item` | Liên hệ kết quả với giá trị đã đưa vào `loop`. | Có thể đổi tên nếu dùng `loop_control.loop_var`. |
| `rc` | Xét mã thoát của lệnh `command`/`shell`. | Không có ở mọi module hoặc mục bị skip. |
| `stdout`, `stdout_lines` | Phân tích đầu ra lệnh. | Không nên kỳ vọng ở `debug`, `stat`, mục skip. |
| `stderr` | Điều tra lỗi lệnh. | Có thể là chuỗi rỗng dù task thất bại vì lý do khác. |
| `changed` | Xem một lượt lặp có báo thay đổi không. | Phụ thuộc module và `changed_when`. |
| `failed` | Xem một lượt lặp có thất bại không. | Có thể được biểu diễn dưới dạng flag hoặc suy từ kết quả tùy tình huống. |
| `skipped` | Phân biệt mục bị bỏ qua bởi `when`. | Mục skip thường không có `stdout`/`rc`. |
| `msg` | Thông điệp chi tiết từ module hoặc cơ chế skip/lỗi. | Nội dung có thể khác giữa các module. |
| `attempts` | Số lần thử khi kết hợp với retry/`until`. | Chỉ có khi cơ chế retry tương ứng áp dụng. |

Nên xem phần **Return Values** trong tài liệu module bạn đang dùng. Ví dụ, `stat` đặt thông tin tệp trong `stat`, không tự nhiên tạo `stdout`. Cũng không nên ép kiểu `rc` của một module không có mã thoát chỉ để sử dụng cùng biểu thức với `command`.

Một cách truy cập an toàn khi kiểm tra tổng quát:

```yaml
- name: Tom tat ket qua tung muc
  ansible.builtin.debug:
    msg:
      - "Input={{ item.item | default('khong-co-item') }}"
      - "rc={{ item.rc | default('khong-co-rc') }}"
      - "stdout={{ item.stdout | default('khong-co-stdout') }}"
      - "skipped={{ item.skipped | default(false) }}"
  loop: "{{ echo_batch.results | default([]) }}"
```

`default` phù hợp để hiển thị một trạng thái chưa có dữ liệu. Khi viết logic thay đổi hệ thống, không nên dùng giá trị dự phòng tùy tiện nếu việc thiếu `rc` hoặc `stdout` thật ra là lỗi cần điều tra.

## 4. Phân biệt trạng thái tổng hợp và trạng thái từng lượt

Theo cách Ansible tổng hợp kết quả một task có vòng lặp:

- `registered_var.changed` thường `true` nếu **ít nhất một** lượt báo `changed`.
- `registered_var.failed` thường `true` nếu **ít nhất một** lượt thất bại.
- `registered_var.skipped` chỉ `true` khi **tất cả** lượt lặp bị skip (hoặc task được bỏ qua theo cơ chế phù hợp); nếu một lượt có chạy, trạng thái tổng hợp thường không phải skipped.

Ví dụ, với ba phần tử và điều kiện chỉ chạy hai phần tử:

```text
results[0]    alpha    chạy thành công
results[1]    beta     skipped
results[2]    gamma    chạy thành công
-----------------------------------
Trạng thái task tổng hợp: không phải toàn bộ skipped
```

Vì vậy:

```yaml
when: echo_batch is skipped
```

không có nghĩa là "đã có ít nhất một phần tử bị skip". Muốn tìm những phần tử bị skip, phải kiểm tra các phần tử của `echo_batch.results`.

Tương tự, nếu tổng hợp `failed: true`, điều đó không cho biết **mục nào** thất bại. Hãy xem `results` và nhận diện `item` tương ứng. Khi task thất bại mà không có `ignore_errors` hoặc xử lý lỗi phù hợp, các task tiếp theo trên host ấy có thể không tiếp tục; không thể mặc định một task báo cáo đặt sau đó luôn được thực thi.

### 4.1. Cách xem kết quả trong quá trình học

```yaml
- name: Xem toan bo bien dang ky
  ansible.builtin.debug:
    var: echo_batch
```

Khi học cấu trúc, `debug: var` giúp quan sát danh sách `results`, `item` và các khóa thực tế. Trong môi trường thật, dữ liệu trả về có thể chứa đường dẫn nội bộ, tham số module, token hoặc đầu ra nhạy cảm; không in toàn bộ biến đăng ký ra log công khai. Dùng `no_log: true` cho tác vụ chứa bí mật khi thích hợp.

## 5. Kết hợp `when` với `loop`: đọc cả mục bị skip

`when` được đánh giá **riêng cho từng phần tử** trong vòng lặp. Do đó, các mục không thỏa điều kiện thường được ghi nhận là skipped, thay vì biến mất khỏi cấu trúc kết quả.

```yaml
- name: Chi kiem tra cac dich vu da duoc bat
  ansible.builtin.command:
    argv:
      - printf
      - "%s"
      - "{{ item.name }}"
  loop:
    - {name: alpha, enabled: true}
    - {name: beta, enabled: false}
    - {name: gamma, enabled: true}
  when: item.enabled | bool
  register: checks
  changed_when: false
```

Hình dạng dữ liệu dự kiến:

```yaml
checks:
  results:
    - item: {name: alpha, enabled: true}
      rc: 0
      stdout: alpha
      changed: false
    - item: {name: beta, enabled: false}
      skipped: true
      skip_reason: "Conditional result was False"
    - item: {name: gamma, enabled: true}
      rc: 0
      stdout: gamma
      changed: false
```

Nội dung `skip_reason` có thể khác theo phiên bản; các trường `rc` và `stdout` **không nên được truy cập trực tiếp** đối với mục bị skip.

### 5.1. Xử lý riêng mục đã chạy

```yaml
- name: Chi in output cua muc co stdout
  ansible.builtin.debug:
    msg: "{{ item.item.name }} => {{ item.stdout }}"
  loop: "{{ checks.results | selectattr('stdout', 'defined') | list }}"
```

`selectattr('stdout', 'defined')` giữ những dictionary có khóa `stdout`. Đối với ví dụ `command`, đây là cách đơn giản để lấy những lượt đã thực thi và có kết quả lệnh. Tuy nhiên, đây **không phải một định nghĩa phổ quát về thành công**: một lệnh có thể có `stdout` mà vẫn trả mã lỗi. Nếu cần lọc thành công, nên kiểm tra cả trạng thái lỗi hoặc `rc`.

```yaml
- name: Chi in muc command tra ve ma 0
  ansible.builtin.debug:
    msg: "{{ item.item.name }} => {{ item.stdout | default('') }}"
  loop: "{{ checks.results }}"
  when:
    - item.rc is defined
    - item.rc == 0
```

Nếu cần xử lý mục bị skip:

```yaml
- name: Liet ke cac muc bi bo qua
  ansible.builtin.debug:
    msg: "Skipped: {{ item.item.name }}"
  loop: "{{ checks.results }}"
  when: item is skipped
```

Test `is skipped` của Ansible phù hợp để kiểm tra một dictionary kết quả đã bị skip. Với những module trả cấu trúc khác, hãy kiểm tra kết quả thật trước khi chọn thuộc tính để lọc.

### 5.2. Lọc hoặc đếm bằng Jinja2

```yaml
- name: Thong ke cac ket qua
  ansible.builtin.debug:
    msg:
      - "Tong so muc={{ checks.results | length }}"
      - "So muc skip={{ checks.results | selectattr('skipped', 'defined') | selectattr('skipped') | list | length }}"
      - "Cac stdout={{ checks.results | selectattr('stdout', 'defined') | map(attribute='stdout') | list }}"
```

Trong ví dụ, tổng cộng có ba mục, một mục được skip và hai chuỗi stdout. `selectattr` tạo bộ lọc trên list kết quả; `map` trích một thuộc tính của mỗi phần tử. **Dùng `| list`** khi cần hiện thực hóa iterator thành danh sách để đếm hoặc in rõ ràng.

Nếu muốn đếm kết quả `changed: true`, có thể dùng:

```jinja2
{{ checks.results | selectattr('changed', 'defined') | selectattr('changed') | list | length }}
```

Đừng kết luận một mục đã thay đổi hệ thống chỉ vì có `stdout`: `changed` mới là trường mô tả trạng thái thay đổi do module/task báo cáo. Trong ví dụ, `changed_when: false` ghi nhận lệnh `printf` là thao tác chỉ đọc.

## 6. Khi phần tử đầu vào là dictionary

Trong môi trường quản lý nhiều máy, mỗi phần tử của `loop` thường là một dictionary mô tả dịch vụ:

```yaml
vars:
  service_checks:
    - name: web
      port: 8080
      enabled: true
    - name: metrics
      port: 9090
      enabled: false
```

Khi thực thi với `loop: "{{ service_checks }}"`, kết quả của từng lượt chứa **toàn bộ dictionary đầu vào** trong `result.item`, ví dụ:

```yaml
- name: Xem cong theo gia tri item ban dau
  ansible.builtin.debug:
    msg: "Name={{ item.item.name }}, port={{ item.item.port }}"
  loop: "{{ service_result.results }}"
```

Điều này đặc biệt hữu ích khi một lệnh trả về chuỗi đầu ra không có tên dịch vụ. Dựa vào `result.item.name` có thể ghép kết quả với đúng đối tượng đã được kiểm tra.

Để tránh truy cập mơ hồ, cú pháp ngoặc vuông cũng hợp lệ:

```jinja2
{{ result['item']['name'] }}
{{ result['stdout'] | default('') }}
```

Với tên khóa có thể trùng phương thức của dictionary như `items`, `keys`, `values`, cú pháp `['key']` thường rõ ràng và an toàn hơn dấu chấm.

## 7. `loop_control`: đổi tên biến lặp và đọc kết quả

Ansible cho phép đổi biến lặp mặc định `item` thành tên khác bằng `loop_control.loop_var`. Điều này hữu ích khi dùng vòng lặp lồng nhau hoặc muốn tên biến mô tả rõ ý nghĩa.

```yaml
- name: Kiem tra cac nhan
  ansible.builtin.command:
    argv:
      - printf
      - "%s"
      - "{{ target.name }}"
  loop:
    - {name: alpha}
    - {name: beta}
  loop_control:
    loop_var: target
    label: "{{ target.name }}"
  register: renamed_checks
  changed_when: false
```

Ở đây, `target` được dùng thay cho `item` trong task đầu tiên. Kết quả từng lượt thường mang thông tin tên biến lặp `ansible_loop_var: target` và dữ liệu đầu vào dưới khóa `target`:

```yaml
renamed_checks:
  results:
    - ansible_loop_var: target
      target: {name: alpha}
      stdout: alpha
      rc: 0
    - ansible_loop_var: target
      target: {name: beta}
      stdout: beta
      rc: 0
```

Khi đọc kết quả ở task sau, dùng `item.target.name` nếu vòng lặp **đọc kết quả** vẫn dùng tên mặc định `item`:

```yaml
- name: In ket qua cua tung target
  ansible.builtin.debug:
    msg: "{{ item.target.name }} => {{ item.stdout }}"
  loop: "{{ renamed_checks.results }}"
```

**`loop_control.label` chỉ thay nhãn hiển thị** của từng lượt lặp, không đổi bản thân dictionary đầu vào hay khiến dữ liệu biến mất khỏi kết quả `register`. Không dùng `label` như một cơ chế che bí mật: muốn bảo vệ thông tin nhạy cảm cần sử dụng `no_log` và giới hạn log.

Khi dùng `loop_control.index_var`, có thể đặt tên cho chỉ số của vòng lặp. Tuy nhiên, nếu muốn quyết định hành động theo dịch vụ cụ thể, hãy ưu tiên định danh trong `item` thay vì suy luận từ chỉ số, vì thứ tự danh sách có thể thay đổi.

## 8. Xử lý kết quả lỗi và `until` theo từng lượt

### 8.1. Mã trả về khác 0 và tác vụ thất bại

Một lệnh có `rc != 0` thường bị module `command` đánh dấu thất bại. Nếu muốn **thu thập đầy đủ kết quả để phân tích sau**, có thể thử nghiệm với `ignore_errors: true`, nhưng phải nắm rõ rằng nó cho phép play tiếp tục **sau những lỗi task có thể bỏ qua**, không biến lần kiểm tra thất bại thành thành công.

```yaml
- name: Kiem tra cac duong dan tren localhost
  ansible.builtin.command:
    argv:
      - test
      - -e
      - "{{ item }}"
  loop:
    - /etc/hosts
    - /duong-dan-khong-ton-tai-vi-du
  register: path_checks
  changed_when: false
  ignore_errors: true

- name: Bao cao muc kiem tra that bai
  ansible.builtin.debug:
    msg: "Path={{ item.item }}, rc={{ item.rc | default('N/A') }}"
  loop: "{{ path_checks.results }}"
  when: item is failed
```

Nếu `/etc/hosts` tồn tại và đường dẫn ví dụ không tồn tại, lượt đầu có mã `0`, lượt sau thường có mã khác `0`. Kết quả thất bại có thể hiện `failed: true`; trạng thái tổng hợp của `path_checks` cũng có thể là failed dù `ignore_errors` cho phép thực thi task kế tiếp.

Đây là mẫu để **quan sát** và báo cáo có chủ đích. Trong quy trình triển khai quan trọng, không nên dùng `ignore_errors: true` rộng rãi rồi bỏ qua bước đánh giá kết quả. Có thể dùng `ansible.builtin.assert` hoặc `ansible.builtin.fail` để dừng theo điều kiện nghiệp vụ sau khi đã thu thập bằng chứng.

### 8.2. `failed_when` và `changed_when`

Hai từ khóa được đánh giá cho từng lượt lặp, nên chúng ảnh hưởng các trường trạng thái trong `results`:

```yaml
- name: Kiem tra khong thay doi
  ansible.builtin.command:
    argv: [printf, "%s", "{{ item }}"]
  loop:
    - alpha
    - beta
  register: value_checks
  changed_when: false
```

`changed_when: false` có lý khi task chỉ đọc; nó **không** thay đổi `rc` hoặc `stdout`. Còn `failed_when` cho phép định nghĩa riêng điều kiện thất bại, nhưng phải thiết kế cẩn thận để không che lỗi hệ thống. Các điều kiện dựa trên biến `register` khi đang lặp có thể nhìn thấy kết quả của **lượt hiện tại** theo cơ chế Ansible; sau khi task hoàn thành, biến đó trở thành tập kết quả tổng hợp.

### 8.3. Kết hợp với `until`

Một task có thể retry mỗi phần tử cho đến khi đạt điều kiện:

```yaml
- name: Thu lenh kiem tra cho tung muc
  ansible.builtin.command:
    argv: [printf, "%s", "{{ item }}"]
  loop:
    - alpha
    - beta
  register: retried_checks
  until: retried_checks.rc == 0
  retries: 3
  delay: 1
  changed_when: false
```

Ở thời điểm đánh giá `until` của **mỗi lượt**, biến `retried_checks` đại diện cho kết quả lượt đang được thử; còn **sau khi toàn bộ task hoàn thành**, `retried_checks.results` là danh sách kết quả từng phần tử. Một số lượt có thể có trường `attempts` để chỉ số lần thử. Đừng viết `until: retried_checks.results[0].rc == 0` như thể danh sách tổng hợp đã tồn tại ngay từ lượt đầu.

Khi nhiều lần retry xuất hiện, kết quả cuối cùng của mỗi phần tử trong `results` không nhất thiết lưu mọi chi tiết của từng lần thử; muốn điều tra từng lần retry có thể phải xem log ở độ chi tiết phù hợp, tránh làm lộ dữ liệu nhạy cảm.

## 9. Registered results phụ thuộc host và chỉ tồn tại trong lần chạy

Khi play áp dụng cho nhiều máy qua inventory:

```yaml
- name: Kiem tra tai khoan tren cac may web
  hosts: web
  gather_facts: false
  tasks:
    - name: Lay ten tai khoan voi tung gia tri
      ansible.builtin.command:
        argv: [printf, "%s", "{{ item }}"]
      loop: [a, b]
      register: web_checks
      changed_when: false
```

Mỗi host được chọn sẽ có **biến `web_checks` riêng trong ngữ cảnh host đó**. `web01` và `web02` có thể cùng một tên biến nhưng chứa các kết quả thực thi riêng. `register` **không tự gom** mọi kết quả từ mọi host thành một list chung duy nhất ở máy điều khiển.

Nếu cần truy cập kết quả của một host khác, có thể dùng `hostvars['web01']['web_checks']` khi biến tồn tại và được phép truy cập. Tuy nhiên, không nên giả định tất cả host đều đã chạy task, còn hoạt động hoặc có cùng trường kết quả. Khi cần báo cáo tổng hợp nhiều máy, nên thiết kế bước gom dữ liệu rõ ràng và xử lý trường hợp host unreachable hoặc skipped.

Các biến được tạo bởi `register` phục vụ **lần chạy playbook hiện tại**; chúng không tự được lưu bền vững cho các lần chạy sau. Nếu cần dữ liệu liên phiên, cần cơ chế lưu trữ riêng có kiểm soát, không nhầm với fact cache hoặc một file trạng thái bên ngoài.

## 10. Thực hành đầy đủ: kiểm tra, lọc và kiểm chứng `results`

Bài thực hành dưới đây dùng `localhost` trên Linux/macOS hoặc môi trường POSIX có Ansible, Python và chương trình `printf`. Không cần SSH tới máy bên ngoài, không tạo hoặc xóa tệp và không cần đặc quyền `root`.

### Bước 1 — Tạo playbook minh họa

```bash
mkdir -p ~/ansible-loop-results-lab
cd ~/ansible-loop-results-lab

cat > loop-results.yml <<'EOF'
---
- name: Doc results cua register trong loop
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    candidates:
      - {name: alpha, enabled: true}
      - {name: beta, enabled: false}
      - {name: gamma, enabled: true}
  tasks:
    - name: Kiem tra tung candidate duoc bat
      ansible.builtin.command:
        argv:
          - printf
          - "%s"
          - "{{ item.name }}"
      loop: "{{ candidates }}"
      loop_control:
        label: "{{ item.name }}"
      when: item.enabled | bool
      register: probe_batch
      changed_when: false

    - name: In dang du lieu va ket qua tong hop
      ansible.builtin.debug:
        msg:
          - "results type={{ probe_batch.results | type_debug }}"
          - "total={{ probe_batch.results | length }}"
          - "changed={{ probe_batch.changed | default(false) }}"
          - "skipped={{ probe_batch.skipped | default(false) }}"

    - name: In cac muc da thuc thi thanh cong
      ansible.builtin.debug:
        msg: "{{ item.item.name }} => {{ item.stdout }} (rc={{ item.rc }})"
      loop: "{{ probe_batch.results }}"
      loop_control:
        label: "{{ item.item.name }}"
      when:
        - item.rc is defined
        - item.rc == 0

    - name: In cac muc bi skip
      ansible.builtin.debug:
        msg: "Skipped: {{ item.item.name }}"
      loop: "{{ probe_batch.results }}"
      loop_control:
        label: "{{ item.item.name }}"
      when: item is skipped

    - name: Thong ke bang bo loc Jinja2
      ansible.builtin.debug:
        msg:
          - "skipped={{ probe_batch.results | selectattr('skipped', 'defined') | selectattr('skipped') | list | length }}"
          - "outputs={{ probe_batch.results | selectattr('stdout', 'defined') | map(attribute='stdout') | list }}"

    - name: Kiem tra so luong ket qua
      ansible.builtin.assert:
        that:
          - probe_batch.results | length == 3
          - (probe_batch.results | selectattr('stdout', 'defined') | list | length) == 2
          - (probe_batch.results | selectattr('skipped', 'defined') | selectattr('skipped') | list | length) == 1
          - not probe_batch.changed
EOF
```

### Bước 2 — Kiểm tra và chạy

```bash
ansible-playbook -i 'localhost,' loop-results.yml --syntax-check
ansible-playbook -i 'localhost,' loop-results.yml
```

**Kỳ vọng:** `probe_batch.results` là list có ba phần tử; `alpha` và `gamma` có `stdout` tương ứng, `beta` bị skip. Tổng trạng thái `changed` là false vì task `command` được đánh dấu chỉ đọc bằng `changed_when: false`. Các phép `assert` dự kiến thành công.

Task `debug` có `when` sẽ hiển thị trạng thái skipped cho các lượt không khớp điều kiện của **vòng lặp đọc kết quả**; điều đó không làm thay đổi dữ liệu `probe_batch.results` đã được ghi nhận ở task đầu.

### Bước 3 — Truy cập riêng một phần tử để hiểu đường dẫn

Thêm một task `debug` sau task `Kiem tra so luong ket qua`:

```yaml
- name: Hien thi ket qua dau tien
  ansible.builtin.debug:
    msg:
      - "{{ probe_batch.results[0].item.name }}"
      - "{{ probe_batch.results[0].stdout }}"
```

Chú ý dấu `-` của task mới phải cùng cấp với các task khác trong danh sách `tasks`. Cách đọc theo chỉ số này phù hợp vì bài lab biết trước `alpha` là phần tử đầu tiên.

### Bước 4 — Thử lỗi thường gặp

Trong một task `debug`, thử thay `probe_batch.results[0].stdout` bằng `probe_batch.stdout` rồi chạy lại. Quan sát lỗi truy cập thuộc tính không tồn tại. Khôi phục đường dẫn đúng sau khi thực hành.

Tiếp đó, thử thay `item.item.name` bằng `item.name` ở task đọc kết quả. Vì `item` lúc này là **dictionary kết quả**, nó thường không có khóa `name` ở cấp ngoài; tên nằm trong `item.item.name`.

### Bước 5 — Thử `loop_control.loop_var` (nâng cao)

Ở task đầu tiên, có thể đổi biến lặp thành `candidate`:

```yaml
loop: "{{ candidates }}"
loop_control:
  loop_var: candidate
  label: "{{ candidate.name }}"
when: candidate.enabled | bool
```

Đồng thời thay `"{{ item.name }}"` trong tham số `argv` bằng `"{{ candidate.name }}"`. Khi đọc `results` ở các task tiếp theo, dùng `item.candidate.name` thay cho `item.item.name`. Sự thay đổi này giúp bạn nhận thấy cấu trúc kết quả chịu tác động của tên biến lặp.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `'dict object' has no attribute 'stdout'` | Đọc `batch.stdout` của task có loop. | Dùng `batch.results` rồi đọc `result.stdout` cho từng lượt. |
| `'list object' has no attribute 'stdout'` | Đọc `batch.results.stdout` như một dict. | `results` là list; lặp hoặc chọn một phần tử trước. |
| `item.item` không có `name` | Phần tử đầu vào không phải dict có `name`, hoặc task dùng `loop_var` khác. | Xem cấu trúc thật trong `results`; dùng đúng tên khóa. |
| Lỗi `rc` hoặc `stdout` ở một mục | Mục đó bị skip, module không trả trường hoặc xảy ra lỗi trước khi chạy. | Dùng `is defined`, `is skipped` và kiểm tra Return Values của module. |
| `registered.failed` là true nhưng không biết mục lỗi | Đang chỉ xem trạng thái tổng hợp. | Duyệt `results`, tìm `item is failed` hoặc mã `rc` phù hợp. |
| `registered.skipped` là false dù có mục skip | Không phải mọi lượt đều bị skip. | Lọc `results` theo từng mục có `skipped`. |
| Kết quả của `beta` xuất hiện trong list nhưng không có stdout | `when` bỏ qua một lượt, không xóa dữ liệu đầu vào. | Kiểm tra `skipped`; tránh đọc stdout của mục bỏ qua. |
| `item` đột nhiên là một dict phức tạp | Vòng lặp mới duyệt các kết quả đã đăng ký. | Phân biệt `item` hiện tại và `item.item` của vòng lặp ban đầu. |
| Kết quả thiếu toàn bộ trên một host | Host không được chọn, unreachable hoặc task không được chạy. | Kiểm tra `hosts`, `--limit`, trạng thái host, điều kiện và biến có được định nghĩa. |
| Task xử lý kết quả không chạy sau một mục lỗi | Lỗi không được xử lý làm dừng luồng task của host. | Xem cơ chế `ignore_errors`/`block`/`rescue` khi cần, vẫn phải đánh giá lỗi thực tế. |
| `changed: true` cho lệnh chỉ đọc | Module `command` mặc định không tự biết lệnh có thay đổi hay không. | Dùng `changed_when: false` khi chắc chắn lệnh chỉ đọc; ưu tiên module idempotent. |
| Log hiển thị dữ liệu nhạy cảm trong kết quả | `debug: var` hoặc `loop_control.label` in thông tin không nên công khai. | Không ghi secrets vào `item`, dùng `no_log` và quản lý quyền xem log. |

## 12. Những nguyên tắc nên áp dụng trong playbook thực tế

1. **Thiết kế dữ liệu đầu vào có định danh rõ.** Nếu kiểm tra nhiều dịch vụ, list các dict chứa `name`, `port`, `enabled` giúp liên hệ kết quả với nguồn gốc hơn một list chuỗi không có ngữ cảnh.
2. **Luôn phân biệt mức tổng hợp và từng lượt.** `batch.failed` trả lời có lượt nào lỗi; `batch.results` mới cho biết lượt nào, với kết quả gì.
3. **Không suy đoán trường luôn tồn tại.** Kiểm tra `rc is defined`, `item is skipped` hoặc `stdout is defined` trước khi dùng với dữ liệu đến từ nhiều module.
4. **Giữ kết quả có thể giải thích.** Trong task quan sát, dùng `changed_when: false`; khi đã cần thay đổi hệ thống, dựa vào module hỗ trợ idempotency và trạng thái thực tế.
5. **Kiểm tra từng host riêng.** Cùng một playbook chạy trên nhiều máy có thể tạo các danh sách `results` khác nhau do điều kiện, quyền hoặc trạng thái máy.
6. **Không che các lỗi quan trọng.** `ignore_errors` hữu ích cho phép tổng hợp báo cáo nhưng không thay thế quyết định dừng hoặc xử lý lỗi; không dùng `failed_when: false` vô điều kiện để đánh dấu thành công.
7. **Bảo vệ dữ liệu trong kết quả.** Log, biến `register` và callback có thể chứa tham số lệnh, đường dẫn nội bộ hoặc bí mật. Dùng Ansible Vault cho secrets lúc lưu và `no_log` thích hợp trong quá trình xử lý.

## 13. Câu hỏi tự kiểm tra

1. Khi `register: run_info` được dùng trong một task có `loop`, vì sao `run_info.stdout` có thể gây lỗi?
2. `run_info.results` có kiểu dữ liệu gì và mỗi phần tử đại diện cho điều gì?
3. Nếu một item bị skip, có chắc nó sẽ biến mất khỏi `results` không?
4. `run_info.skipped` ở cấp ngoài có ý nghĩa gì khi chỉ một phần tử bị skip?
5. Một lượt lặp `command` có `rc: 0` và `stdout: abc`. Làm sao đọc hai giá trị này khi đang lặp lại trên `run_info.results`?
6. Nếu đầu vào là dict `{name: web, port: 80}`, nên tìm `name` ở đâu trong kết quả?
7. `selectattr('stdout','defined')` có đủ chứng minh mọi lệnh đều thành công không? Vì sao?
8. Khi task đầu dùng `loop_control.loop_var: target`, dữ liệu phần tử đầu vào trong mỗi kết quả nằm dưới khóa nào?
9. `until` với `loop` khác cách đọc `results` sau khi toàn bộ task hoàn thành như thế nào?
10. Vì sao không nên xem `debug: var: run_info` là an toàn tuyệt đối trên production?

**Gợi ý trả lời:** (1) vì `stdout` nằm trong từng phần tử `results`; (2) list các dictionary kết quả; (3) không, lượt skip thường có bản ghi với `skipped: true`; (4) không phải toàn bộ lượt bị skip; (5) `item.rc`, `item.stdout`; (6) `item.item.name` khi lặp lại kết quả; (7) không, cần xét `rc`/`failed`; (8) khóa `target`; (9) `until` đánh giá kết quả lượt hiện tại, sau task mới có danh sách tổng hợp; (10) kết quả có thể chứa metadata hoặc bí mật nhạy cảm.

## Tài liệu tham khảo

- [Ansible — Loops: Registering variables with a loop](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Conditionals: registered variables và vòng lặp](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — `ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — Handling errors in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
