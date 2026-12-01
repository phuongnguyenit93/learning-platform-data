# Sử dụng until, retries và delay cho thao tác cần chờ

## 1. Mục tiêu bài học

Trong tự động hóa cấu hình hạ tầng bằng Ansible, một thao tác có thể **chưa sẵn sàng ngay lập tức** dù các bước trước đã thành công: dịch vụ vừa khởi động cần nạp dữ liệu, API đang trả mã 503, cơ sở dữ liệu chưa chấp nhận kết nối hoặc máy ảo vừa được tạo vẫn đang khởi động. Nếu kiểm tra đúng một lần rồi dừng, playbook có thể thất bại do trạng thái tạm thời. Ngược lại, thử lại không giới hạn có thể che lỗi thật và làm tăng thời gian triển khai.

Bài học thuộc chương **Điều kiện và vòng lặp** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, kết nối kiến thức về inventory, connection, playbook, module, biến Jinja2, roles và vận hành nhiều host nhất quán. Trọng tâm là **cơ chế thử lại một task có giới hạn**: `until`, `retries` và `delay`.

Sau bài học, bạn có thể:

1. Giải thích đúng vai trò của `until`, `retries`, `delay` và `register`.
2. Đọc kết quả từng lượt thử, điều kiện thành công và trường `attempts` trong biến đã `register`.
3. Viết phép chờ an toàn cho health check HTTP, một lệnh kiểm tra có `rc/stdout` và trạng thái sẵn sàng của máy.
4. Phân biệt retry với `when`, `loop`, `wait_for`, `wait_for_connection` và `async`/`poll`.
5. Thiết lập giới hạn thời gian, xử lý khi hết lượt thử và tránh lặp các thao tác thay đổi trạng thái không an toàn.
6. Thực hành trên `localhost` mà không cần cloud, dịch vụ mạng hoặc server đích.

## 2. Ba từ khóa giải quyết vấn đề gì?

Trong Ansible, `until`, `retries` và `delay` là **task keywords**. Chúng điều khiển việc **Ansible có thực thi lại cùng một task hay không**, không phải tham số riêng của module `command`, `uri` hoặc `service`.

| Keyword | Vai trò | Ví dụ |
| --- | --- | --- |
| `until` | Biểu thức điều kiện kết thúc; thành công khi biểu thức được đánh giá là đúng | `until: probe.rc == 0` |
| `retries` | Giới hạn **tổng số lần thử tối đa** theo cú pháp playbook hiện hành | `retries: 5` |
| `delay` | Số giây chờ **giữa các lần thử**, không phải thời gian chờ trước lần đầu | `delay: 3` |
| `register` | Ghi lại kết quả lần thực thi task để dùng trong `until` và task tiếp theo | `register: probe` |

Ví dụ:

```yaml
- name: Chờ một lệnh kiểm tra báo sẵn sàng
  ansible.builtin.command:
    cmd: /usr/local/bin/check-readiness
  register: readiness
  until: readiness.rc == 0
  retries: 5
  delay: 3
  changed_when: false
```

Đây là **ví dụ môi trường thật**: `/usr/local/bin/check-readiness` phải tồn tại, trả exit code `0` khi sẵn sàng và mã khác `0` khi chưa sẵn sàng. `changed_when: false` chỉ phù hợp nếu lệnh thực sự **chỉ kiểm tra** và không thay đổi gì. Khi có output, có thể kiểm tra thêm `stdout`, `status` hoặc các trường được module trả về.

Diễn tiến:

1. Ansible chạy task lần đầu **ngay** khi đến task.
2. `register` nhận kết quả thực thi lần đó.
3. Ansible đánh giá biểu thức `until` bằng kết quả vừa có.
4. Nếu đúng, **kết thúc thành công** và chuyển sang task kế tiếp.
5. Nếu sai và còn lượt thử, chờ `delay` giây rồi **thực thi lại task**.
6. Nếu không đạt điều kiện sau khi hết các lượt thử, task bị **failed**; play thông thường dừng xử lý host đó, trừ khi đã có cơ chế xử lý lỗi có chủ đích.

```mermaid
flowchart TD
    A["Bắt đầu task"] --> B["Chạy module/action"]
    B --> C["Cập nhật biến register"]
    C --> D{"Biểu thức until đúng?"}
    D -->|Có| E["Task thành công, chuyển tiếp"]
    D -->|Không| F{"Còn lượt thử?"}
    F -->|Có| G["Chờ delay giây"]
    G --> B
    F -->|Không| H["Task failed: điều kiện chưa đạt"]
```

**Một điểm dễ nhầm:** `until` không có nghĩa “ngủ tới khi hết thời gian”. Nó **kiểm tra lại cùng một task**; `retries` giới hạn số lượt, còn `delay` tạo khoảng nghỉ giữa chúng.

## 3. Cú pháp đúng: từ khóa đặt ở cấp task

Cần phân biệt **mapping tham số module** và **task keywords**. Trong ví dụ sau, `uri.url` và `uri.method` là tham số của module `ansible.builtin.uri`; còn `register`, `until`, `retries`, `delay` nằm ngang cấp tên module:

```yaml
- name: Đợi API trả HTTP 200
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    timeout: 3
  register: health
  until: (health.status | default(0) | int) == 200
  retries: 6
  delay: 5
```

Nếu đặt `until` ở **bên trong** `ansible.builtin.uri:`, Ansible sẽ hiểu nó là tham số module và có thể báo lỗi `Unsupported parameters`. Các từ khóa điều khiển retry thuộc **task**, nên phải đặt đúng cấp thụt lề YAML.

Trong `until:`, viết **biểu thức Jinja2 thuần** (như `health.status == 200`), không bọc `{{ ... }}`. Các giá trị `retries` và `delay` nên được khai báo rõ, dễ review và đoán được thời gian chờ tối đa.

### 3.1. Giá trị mặc định và hành vi theo phiên bản

Theo [tài liệu Loops của Ansible](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html):

- Khi dùng `until` mà không khai báo rõ, mặc định là **`retries: 3`** và **`delay: 5`**.
- Với `retries: 5`, Ansible mô tả task chạy **tối đa 5 lần**; `delay` áp dụng giữa các lần cần thử lại.
- Từ **Ansible Core 2.16**, nếu khai báo `retries` mà **không có `until`**, Ansible cũng có thể thử lại cho tới khi task thành công hoặc hết số lượt. Ở các nhánh cũ hơn, `retries` không kèm `until` không hoạt động theo cách này.
- Để ý đồ rõ ràng và tương thích khi bảo trì playbook, **nên khai báo `until` tường minh** cho một phép chờ có tiêu chí sẵn sàng cụ thể.

> Mốc phiên bản quan trọng vì module Ansible có thể được nâng cấp độc lập giữa laptop, CI runner và Execution Environment. Hãy kiểm tra `ansible --version` của môi trường thực thi trước khi phụ thuộc vào hành vi mới.

### 3.2. Đếm lượt và tính khoảng chờ

Với `retries: 5`, `delay: 3`:

| Lượt thử | Nếu chưa đạt, làm gì tiếp? |
| --- | --- |
| 1 | Chờ 3 giây rồi thử lần 2 |
| 2 | Chờ 3 giây rồi thử lần 3 |
| 3 | Chờ 3 giây rồi thử lần 4 |
| 4 | Chờ 3 giây rồi thử lần 5 |
| 5 | Nếu vẫn chưa đạt, task failed |

Nếu task chỉ mất thời gian rất ngắn để kiểm tra, tổng khoảng **nghỉ giữa lượt** nhiều nhất là **12 giây**. Thời gian của **chính mỗi lần gọi module**, thiết lập kết nối và overhead Ansible phải tính thêm. Vì vậy `retries × delay` không phải phép tính chính xác tổng timeout của job.

Ví dụ một HTTP request có `timeout: 3` có thể chờ tới giới hạn đó ở mỗi lần thử, ngoài khoảng `delay`. Trong pipeline cần dự toán thời gian tổng thể, đặt giới hạn cho **mỗi lần thử**, **số lần thử** và **toàn bộ job** theo yêu cầu vận hành.

## 4. Đọc kết quả bằng `register` và `attempts`

`register` giúp lấy dữ liệu đã trả về sau khi module chạy. Những trường thường dùng gồm:

| Trường | Nguồn điển hình | Ý nghĩa |
| --- | --- | --- |
| `result.rc` | `command`, `shell` | Mã thoát của lệnh, `0` thường là thành công |
| `result.stdout` | `command`, `shell` | Đầu ra chuẩn; có thể chứa từ khóa sẵn sàng |
| `result.stderr` | `command`, `shell` | Đầu ra lỗi để chẩn đoán |
| `result.status` | `uri` | HTTP status code nếu request đã nhận phản hồi |
| `result.json` | `uri` khi response là JSON hợp lệ được module parse | Dữ liệu health hoặc metadata của API |
| `result.failed` | Kết quả thực thi | Trạng thái lỗi do module/engine xác định |
| `result.changed` | Kết quả thực thi | Module có báo thay đổi hay không |
| `result.attempts` | Task có retry và `register` | Số lượt thực thi đã được thực hiện của task |

Ví dụ chờ output có từ `READY`:

```yaml
- name: Đợi công cụ readiness trả về READY
  ansible.builtin.command:
    cmd: /usr/local/bin/check-readiness
  register: probe
  until: "'READY' in (probe.stdout | default(''))"
  retries: 5
  delay: 2
  changed_when: false

- name: In số lượt thử nếu thành công
  ansible.builtin.debug:
    msg: "Ready sau {{ probe.attempts }} lượt; output={{ probe.stdout }}"
```

Nếu lệnh chỉ in chữ `READY` nhưng trả exit code khác 0, điều kiện chỉ nhìn `stdout` có thể không phản ánh thành công thực sự. Với công cụ kiểm tra có exit code rõ ràng, nên xét **cả mã thoát và nội dung**:

```yaml
until: >
  (probe.rc | default(1) | int) == 0
  and 'READY' in (probe.stdout | default(''))
```

Một số API có thể trả `200` cho endpoint còn ở trạng thái `starting`. Khi đó chỉ kiểm tra status code là **chưa đủ**; cần xét thêm trường JSON như `ready` (nếu hợp đồng API định nghĩa trường đó).

### Kết quả cuối và thông tin trung gian

Sau khi task thành công, biến `register` lưu **kết quả cuối cùng** cùng `attempts`. Nó **không phải** một mảng chứa toàn bộ phản hồi từ từng lần thử. Để quan sát các lượt trung gian, có thể chạy:

```bash
ansible-playbook -i 'localhost,' retry-lab.yml -vv
```

`-vv` thường hiển thị các thông báo `FAILED - RETRYING`; tăng độ verbose sẽ làm log dài hơn và có thể xuất hiện dữ liệu nhạy cảm từ module. Hạn chế ghi `stdout`/`stderr` khi chúng chứa token, mật khẩu hoặc payload nội bộ.

## 5. Lab tự chứa: quan sát đúng ba lượt thử trên `localhost`

Lab đầu tiên không yêu cầu dịch vụ, SSH, cloud hay script ngoài. Thay vì chờ một API thật, ta dùng **`ansible.builtin.debug` luôn thành công** và cố ý tạo điều kiện `until` chỉ đúng ở lần thứ ba. Điều này cô lập cơ chế retry để dễ hiểu.

Tạo file `retry-lab.yml`:

```yaml
---
- name: Thực hành until retries delay trên localhost
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Mô phỏng kiểm tra trạng thái cần ba lượt
      ansible.builtin.debug:
        msg: "Đang kiểm tra trạng thái giả lập"
      register: readiness_probe
      until: (readiness_probe.attempts | default(0) | int) >= 3
      retries: 4
      delay: 1

    - name: Xác nhận đã chạy ba lượt
      ansible.builtin.assert:
        that:
          - readiness_probe.attempts == 3
          - readiness_probe is succeeded
        success_msg: "Điều kiện sẵn sàng sau ba lượt thử"
        fail_msg: "Số lượt thử không như dự kiến"

    - name: In kết quả cuối
      ansible.builtin.debug:
        msg:
          - "Số lượt thử: {{ readiness_probe.attempts }}"
          - "Nội dung cuối: {{ readiness_probe.msg }}"
```

Đây là **mô phỏng điều kiện bằng bộ đếm của Ansible**, không phải phép thử readiness của một dịch vụ. `debug` không sửa cấu hình nên phù hợp cho bài học mà không cần setup máy đích.

### 5.1. Kiểm tra và chạy

```bash
ansible --version

ansible-playbook -i 'localhost,' retry-lab.yml --syntax-check
ansible-playbook -i 'localhost,' retry-lab.yml --list-hosts

ansible-playbook -i 'localhost,' retry-lab.yml -vv
```

Kỳ vọng:

- Task đầu được thực hiện **ba lần**: điều kiện chưa đạt ở `attempts=1` và `attempts=2`, đạt ở `attempts=3`.
- Giữa các lần thử chưa đạt, Ansible chờ **1 giây**.
- Task `assert` thành công vì `readiness_probe.attempts == 3`.
- Dù `retries: 4` cho phép tối đa bốn lượt, Ansible dừng **sớm ngay khi điều kiện đúng**.

### 5.2. Tự thử trường hợp hết lượt

Thay điều kiện trong task đầu thành:

```yaml
until: (readiness_probe.attempts | default(0) | int) >= 6
retries: 4
delay: 1
```

Khi chạy lại, task chỉ có tối đa bốn lượt nên **không thể đạt điều kiện** và sẽ báo `FAILED` sau khi hết lượt. Các task phía sau trong play thường không được chạy trên host đó. Khôi phục điều kiện `>= 3` trước khi tiếp tục bài lab.

### 5.3. Tại sao dùng `register` bên trong `until` vẫn được?

Ansible nhận kết quả **sau mỗi lần thực thi**, cập nhật biến đã đăng ký và sau đó mới đánh giá `until`. Nhờ vậy `readiness_probe.attempts` có thể được sử dụng ngay trong điều kiện của **chính task đó**. Điều này khác với truy cập biến `register` trước khi task bắt đầu: lúc ấy biến chưa được tạo hoặc có thể chứa dữ liệu từ ngữ cảnh trước.

## 6. Tình huống thật: chờ health check HTTP chuyển sang sẵn sàng

Giả sử dịch vụ ứng dụng trên **mỗi managed node** mở HTTP health endpoint `http://127.0.0.1:8080/health` nhưng cần vài giây khởi tạo. Ta dùng `ansible.builtin.uri` để kiểm tra trên **chính node mà play đang nhắm tới**:

```yaml
---
- name: Chờ dịch vụ ứng dụng trên các máy Linux
  hosts: app_servers
  gather_facts: false

  tasks:
    - name: Chờ endpoint health phản hồi HTTP 200
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        timeout: 3
        return_content: false
      register: health
      until: (health.status | default(0) | int) == 200
      retries: 8
      delay: 5

    - name: Báo số lượt cần để endpoint sẵn sàng
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} healthy sau {{ health.attempts }} lượt"
```

Trong ví dụ:

- `app_servers` phải tồn tại trong inventory thật. `127.0.0.1` ở đây là **localhost của từng managed node**, vì `uri` chạy trên node đó; nó **không phải localhost của control node**.
- Nếu cần kiểm tra qua load balancer hoặc từ control node, thay đổi endpoint và cách triển khai, có thể dùng `delegate_to: localhost` sau khi xác minh network path và đặt đúng phạm vi dữ liệu.
- `uri.timeout: 3` là tham số **của module**, giới hạn thời gian kết nối/socket mỗi request. `delay: 5` là **task keyword** chờ giữa các lần thử.
- Khi cổng chưa mở hoặc HTTP status chưa đúng, điều kiện `until` không đạt và Ansible thử lại trong giới hạn.
- Endpoint HTTP 200 **chỉ bảo đảm điều kiện đã định nghĩa**; nếu hợp đồng dịch vụ đòi JSON `ready=true`, phải kiểm tra thêm nội dung đó.

Nếu endpoint trả JSON `{"ready": true}` và kết quả `uri` có trường `json`, điều kiện có thể viết chặt hơn:

```yaml
until: >
  (health.status | default(0) | int) == 200
  and ((health.json | default({})).get('ready', false) | bool)
```

Một API có thể trả `200` nhưng chưa thực sự sẵn sàng nếu phần dữ liệu `ready` không đúng; hãy bám theo hợp đồng health endpoint của dịch vụ. Trong production, ưu tiên **HTTPS và kiểm tra chứng chỉ**, kiểm soát bí mật xác thực và tránh đưa token vào logs.

**Không dùng ví dụ HTTP này như lab `localhost` tự chạy** nếu không có server thực sự nghe trên cổng 8080. Lab mục 5 đã cung cấp một trường hợp chạy được mà không cần service.

## 7. Chờ một lệnh trả exit code 0 hoặc nội dung mong muốn

`ansible.builtin.command` trả `rc`, `stdout` và `stderr`. Một công cụ read-only có thể quy ước `rc=0` khi tài nguyên đã sẵn sàng, `rc!=0` khi chưa.

```yaml
- name: Đợi trạng thái sẵn sàng từ script kiểm tra
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-readiness
      - --service
      - catalog
  register: readiness
  until: >
    (readiness.rc | default(1) | int) == 0
    and 'READY' in (readiness.stdout | default(''))
  retries: 6
  delay: 5
  changed_when: false
```

Lợi ích của `argv`: các đối số được truyền theo danh sách, giảm nhầm lẫn khi có dấu cách. Module `command` **không thông qua shell** và không xử lý `|`, `>` hay `&&` như shell. Nếu công cụ check cần dùng shell thật, phải đánh giá rủi ro input và dùng `ansible.builtin.shell` một cách thận trọng.

**Điều kiện tốt nên kiểm tra kết quả mong muốn**, không chỉ chờ một khoảng thời gian. Ví dụ, chờ `rc=0` và `stdout` chứa `READY` thường cụ thể hơn việc dùng `pause` 30 giây rồi hy vọng dịch vụ đã khởi động.

### Điều gì xảy ra nếu không có `changed_when: false`?

Module `command` thường báo `changed: true` sau khi thực thi thành công vì Ansible không thể biết lệnh có thay đổi gì hay không. Nếu lệnh **chỉ kiểm tra trạng thái**, có thể dùng `changed_when: false` để kết quả báo cáo chính xác hơn. Tuy nhiên chỉ đặt khi bạn **biết chắc** lệnh không có tác dụng thay đổi; đừng che thay đổi của một task cài package, chạy migration hoặc cập nhật cấu hình.

## 8. So sánh với `when`, `loop` và `async`

Các keyword này có mục đích khác nhau:

| Cơ chế | Khi nào chạy lại? | Câu hỏi nó giải quyết |
| --- | --- | --- |
| `when` | Không tự thử lại; điều kiện sai thì skip | **Có nên chạy task này hay không?** |
| `loop` | Chạy theo từng phần tử của danh sách | **Cần thực hiện thao tác trên những phần tử nào?** |
| `until` + `retries` + `delay` | Chạy lại task cho tới khi điều kiện đạt hoặc hết lượt | **Kết quả tạm thời đã chuyển sang trạng thái cần chưa?** |
| `async` + `poll` / `async_status` | Quản lý hoặc theo dõi tác vụ chạy lâu ở nền | **Một công việc dài đã hoàn thành chưa?** |
| `wait_for` / `wait_for_connection` | Module chuyên biệt tự kiểm tra lại một điều kiện | **Port/file/connection đã trở nên sẵn sàng chưa?** |

`when` được đánh giá để quyết định **có thực hiện task**. Khi task bị skip, `until` không có phép thực thi module để thử lại. Muốn chờ một giá trị thay đổi, **không dùng `when` đơn độc**.

`loop` chạy task **trên mỗi item**. Khi kết hợp với `until`, **mỗi item có vòng retry riêng**; các host hoặc item khác nhau có thể thành công/thất bại ở những lượt khác nhau.

`async` dành cho một công việc có thể mất nhiều thời gian, ví dụ triển khai package hoặc backup. Nó không tự thay thế việc kiểm tra **điều kiện ứng dụng đã sẵn sàng**. Thường cần `async_status` hoặc bước kiểm tra readiness phù hợp sau khi job kết thúc.

### 8.1. `until` kết hợp `loop`

Ví dụ minh họa chỉ đọc: kiểm tra health của hai dịch vụ. Đây là bối cảnh có endpoint thật, không phải lab chạy độc lập:

```yaml
- name: Kiểm tra readiness từng endpoint
  ansible.builtin.uri:
    url: "{{ item }}"
    method: GET
    timeout: 3
  loop:
    - http://127.0.0.1:8080/health
    - http://127.0.0.1:9090/health
  register: health_checks
  until: (health_checks.status | default(0) | int) == 200
  retries: 4
  delay: 2
```

Ansible áp dụng `until` **theo từng `item`**. Sau khi task hoàn tất, `health_checks.results` chứa danh sách kết quả cho các phần tử đã chạy, khác với trường hợp không có `loop`. Một endpoint thất bại có thể khiến **toàn bộ task vòng lặp thất bại** dù endpoint còn lại thành công.

Không nên tự dùng một chuỗi `loop` với hàng trăm host/endpoint và `retries` lớn. Thời gian chờ có thể nhân theo số item và số host. Hãy chia nhóm, đặt giới hạn và xử lý theo lớp dịch vụ quan trọng.

### 8.2. `when` kết hợp `until`

```yaml
- name: Chỉ chờ health cho nhóm host có bật ứng dụng
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
  register: app_health
  until: (app_health.status | default(0) | int) == 200
  retries: 5
  delay: 3
  when: app_enabled | default(false) | bool
```

Nếu `app_enabled` là false, task bị **skip**; không có lượt retry. Nếu true, các lần thử mới bắt đầu. Trong inventory thật, biến `app_enabled` cần được quản lý nhất quán để tránh bỏ qua sai máy.

## 9. Khi nào nên dùng `wait_for` hoặc `wait_for_connection`?

`until` linh hoạt vì có thể kiểm tra hầu như mọi kết quả module. Nhưng một số kiểu chờ đã có module chuyên dụng.

### 9.1. Chờ port hoặc file bằng `ansible.builtin.wait_for`

Khi chỉ cần chờ **một TCP port mở**, dùng `ansible.builtin.wait_for`:

```yaml
- name: Đợi cổng TCP 5432 trên managed node mở
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 5432
    state: started
    timeout: 90
    connect_timeout: 3
    delay: 0
    sleep: 2
```

Khác biệt rất quan trọng:

- `wait_for.timeout` là **giới hạn tổng thời gian đợi** của module, không phải `retries` của task.
- `wait_for.delay` là thời gian nghỉ **trước khi bắt đầu kiểm tra lần đầu**.
- `wait_for.sleep` là khoảng nghỉ **giữa các lần polling** của module.
- `wait_for.connect_timeout` giới hạn mỗi lần thử kết nối TCP.
- Đặt `host: 127.0.0.1` kiểm tra từ **máy đang thực thi module**. Nếu cần kiểm tra port từ control node hoặc load balancer, dùng `delegate_to` và host đích phù hợp.

Ví dụ chờ file được tạo:

```yaml
- name: Đợi dấu hiệu hoàn tất do ứng dụng tạo
  ansible.builtin.wait_for:
    path: /var/run/myapp/ready.flag
    state: present
    timeout: 120
    sleep: 3
```

`wait_for` kiểm tra **tồn tại file** hoặc port; nó không tự bảo đảm dữ liệu trong file đúng định dạng hoặc ứng dụng có thể phục vụ request. Nếu service có health JSON, `uri` kết hợp `until` có thể cho tiêu chí mạnh hơn.

Tài liệu `wait_for` ghi nhận hỗ trợ POSIX; với Windows, xem `ansible.windows.win_wait_for`.

### 9.2. Chờ máy mới có thể được Ansible điều khiển

Sau khi provision VM, SSH/WinRM hoặc Python/PowerShell của managed node chưa sẵn sàng. Trong trường hợp này, task bình thường có thể báo **UNREACHABLE**, không có kết quả module như `rc` hoặc `status` để `until` đánh giá ổn định. Dùng module **`ansible.builtin.wait_for_connection`** được thiết kế cho việc chờ kết nối Ansible:

```yaml
---
- name: Chờ máy vừa được cấp phát và thu thập facts sau đó
  hosts: new_servers
  gather_facts: false

  tasks:
    - name: Chờ kết nối quản lý thực sự khả dụng
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        sleep: 5
        timeout: 180

    - name: Thu thập facts khi máy đã sẵn sàng
      ansible.builtin.setup:

    - name: Báo máy sẵn sàng
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} đã kết nối được và thu thập facts"
```

`wait_for_connection` sử dụng cơ chế kết nối của Ansible và kiểm tra đầu-cuối bằng `ansible.builtin.ping` hoặc `ansible.windows.win_ping` tùy nền tảng/connection. Nó phù hợp hơn khi mục tiêu là **Ansible thực sự truy cập và thực thi được module trên host**, không chỉ TCP port trả lời.

Cần đặt `gather_facts: false` ở đầu play vì nếu Ansible cố thu thập facts **trước khi chờ SSH/WinRM** thì play có thể thất bại trước khi đến task chờ.

### 9.3. Chọn cơ chế phù hợp

| Mục tiêu | Công cụ phù hợp |
| --- | --- |
| Chờ HTTP health 200 hoặc JSON ready | `uri` + `register` + `until` |
| Chờ command read-only trả `rc=0` hoặc `stdout=READY` | `command` + `register` + `until` |
| Chờ TCP port bắt đầu chấp nhận kết nối | `wait_for` |
| Chờ file xuất hiện/biến mất | `wait_for` |
| Chờ SSH/WinRM và khả năng chạy module sau provision | `wait_for_connection` |
| Chờ quá trình chạy lâu và lấy trạng thái job | `async` + `poll`/`async_status` |
| Chỉ cần tạm nghỉ một khoảng thời gian cố định | `pause` hoặc `wait_for` chỉ với timeout, nhưng không chứng minh readiness |

**Ưu tiên phép thử có điều kiện thật** thay vì một `sleep` cố định. Phép chờ có điều kiện có thể kết thúc ngay khi hệ thống sẵn sàng và thất bại có ý nghĩa khi quá thời hạn.

## 10. Xử lý khi hết lượt thử

Một job cần quy định rõ **thành công** và **thất bại**. Nếu `until` không đạt sau `retries` lần, task bị failed; không nên biến lỗi này thành thành công vô điều kiện để playbook tiếp tục cấu hình máy chưa sẵn sàng.

### 10.1. Thông báo nguyên nhân cuối cùng bằng `block`/`rescue`

```yaml
- name: Chờ và báo lỗi khi dịch vụ chưa sẵn sàng
  block:
    - name: Kiểm tra health endpoint nhiều lần
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        timeout: 3
      register: health
      until: (health.status | default(0) | int) == 200
      retries: 5
      delay: 3

  rescue:
    - name: Hiển thị lỗi health cuối cùng
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Số lượt: {{ health.attempts | default('unknown') }}"
          - "HTTP status: {{ health.status | default('unavailable') }}"
          - "Thông báo: {{ health.msg | default('no message') }}"

    - name: Dừng play trên host này với lỗi rõ ràng
      ansible.builtin.fail:
        msg: "Health endpoint chưa sẵn sàng sau các lần thử"
```

Đoạn này trình bày lỗi dễ hiểu và **vẫn giữ trạng thái thất bại** nhờ `ansible.builtin.fail`. Nếu chỉ `debug` trong `rescue` rồi cho play tiếp tục, một số trường hợp Ansible có thể coi lỗi đã được xử lý; chỉ làm vậy khi kiến trúc triển khai thật sự có phương án phục hồi an toàn.

**Lưu ý:** `rescue` xử lý **task failed** theo cơ chế block; nó không tự xử lý mọi tình huống **UNREACHABLE** hay lỗi cú pháp, lỗi inventory. Với sự cố kết nối ban đầu, ưu tiên `wait_for_connection` và chẩn đoán đường mạng.

### 10.2. Vai trò của `failed_when` và `changed_when`

`failed_when` cho phép định nghĩa trạng thái **failed** của kết quả module; `changed_when` định nghĩa báo cáo **changed**. Khi dùng cùng `until`, phải xem xét:

- Không đặt `failed_when: false` một cách vô điều kiện để che lỗi. Điều đó có thể làm task được coi là thành công dù health check thực tế chưa đạt, đặc biệt nếu không có `until`.
- Không đặt `ignore_errors: true` chỉ để job “xanh”. Nó có thể để play tiếp tục trên máy chưa sẵn sàng. Nếu muốn có lối đi lỗi có kiểm soát, dùng `block`/`rescue` và thông điệp rõ ràng.
- Với task chỉ đọc, `changed_when: false` làm báo cáo phù hợp hơn. Với task có thay đổi, **không che `changed`** để giữ báo cáo idempotency trung thực.

### 10.3. Giới hạn trên nhiều host

Khi chờ cả nhóm `app_servers`, mỗi host có thể retry độc lập. Một máy sẵn sàng sau một lượt, máy khác cần nhiều lượt, còn một máy có thể hết lượt và fail. Không nên suy từ kết quả một host rằng cả nhóm sẵn sàng.

Trước rollout production:

1. Kiểm tra inventory và host pattern bằng `ansible-playbook ... --list-hosts`.
2. Đặt `retries`, `delay`, timeout của module và giới hạn job phù hợp SLO, thời gian triển khai.
3. Dùng `serial`/`throttle` khi thao tác trên nhiều host để giảm áp lực lên API hoặc dịch vụ.
4. Chỉ retry các phép kiểm tra hay thao tác **idempotent** hoặc có khóa chống lặp rõ ràng.
5. Log kết quả cuối có kiểm soát; tránh đưa credential, token và nội dung nhạy cảm từ `stdout`/`stderr` vào log.

## 11. Những sai lầm thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `until` bị báo `Unsupported parameters` | Đặt `until` trong mapping module | Đặt `until` ngang cấp tên module |
| `until: readiness.rc == 0` báo biến chưa tồn tại | Không dùng `register: readiness` hoặc sai tên biến | Đặt `register` cùng task và đối chiếu trường module thực sự trả |
| Task dừng ngay dù đã đặt `retries` | Không có `until` trên nhánh Ansible cũ, hoặc task skip vì `when` | Kiểm tra `ansible --version`; dùng `until` tường minh và xét `when` |
| Task thử mãi đến khi chạm hạn lớn | Số `retries` quá cao, `delay` dài hoặc request timeout lớn | Giới hạn lượt, delay và timeout của từng request |
| Dịch vụ chưa khỏe nhưng `until` đã đúng | Chỉ kiểm tra HTTP 200 trong khi response báo `ready=false` | Kiểm tra hợp đồng API, thêm tiêu chí JSON/body cần thiết |
| Gọi `until` mà gặp `UNREACHABLE` | Không kết nối được đến máy để chạy module | Dùng `wait_for_connection`, sửa SSH/WinRM/inventory |
| `changed=true` ở mọi lượt check `command` | `command` không biết lệnh chỉ đọc | Chỉ với lệnh read-only, thêm `changed_when: false` |
| Sau timeout job vẫn tiếp tục deploy | Có `ignore_errors` hoặc `rescue` che lỗi | Dừng rõ ràng hoặc triển khai phục hồi có kiểm soát |
| Dùng cùng `until` với `loop` bị chậm bất thường | Mỗi item có retry riêng | Tính số item × số lượt, chia nhóm và giới hạn song song |
| Log lộ token trong health endpoint | Response/headers được ghi ra do verbose/debug | Dùng secret management, `no_log` cho task phù hợp, ẩn dữ liệu log |
| Thấy `attempts=1` nhưng tưởng là lỗi | Condition đạt ngay ở lượt đầu | Một lần là hành vi tối ưu; không cần chờ hết `retries` |
| `wait_for.delay` bị hiểu là giữa các lượt | Nhầm module parameter với task keyword `delay` | Với `wait_for` dùng `sleep` cho khoảng giữa lần kiểm tra |

## 12. Bài tập vận dụng có đáp án

### Bài 1. Phân biệt ba keyword

Task sau có ý nghĩa gì?

```yaml
- name: Đợi trạng thái READY
  ansible.builtin.command: /usr/local/bin/check-readiness
  register: r
  until: r.rc == 0
  retries: 4
  delay: 2
```

**Đáp án:** chạy cùng lệnh tối đa bốn lượt, giữa những lượt chưa đạt chờ hai giây, dừng sớm khi exit code bằng 0; nếu hết lượt vẫn không có `rc=0` thì task failed. `r` giữ kết quả cuối và `attempts`. Lệnh là giả định, chỉ chạy trên máy có sẵn công cụ kiểm tra.

### Bài 2. Dự đoán số lượt lab

Trong `retry-lab.yml` có `retries: 4`, `delay: 1`, `until: readiness_probe.attempts >= 3`. Task chạy bao nhiêu lần nếu không có lỗi ngoài dự kiến?

**Đáp án:** ba lần, vì lượt thứ ba đạt điều kiện; có hai khoảng chờ giữa các lượt, mỗi khoảng một giây. `retries: 4` là giới hạn tối đa, không phải yêu cầu phải chạy đủ bốn lần.

### Bài 3. Chọn đúng module

Bạn đang ở controller Linux và vừa tạo một VM. SSH chưa sẵn sàng. Chọn `uri` + `until` hay `wait_for_connection`?

**Đáp án:** `wait_for_connection`, với `gather_facts: false` để không thu thập facts quá sớm. Module này chờ khả năng kết nối Ansible và chạy phép thử đầu-cuối, thay vì chỉ đánh giá HTTP response.

### Bài 4. Chờ API có JSON readiness

Endpoint trả `{"ready": false}` và HTTP 200 trong lúc khởi tạo; sau vài giây chuyển `{"ready": true}`, vẫn HTTP 200. Vì sao `until: health.status == 200` không đủ?

**Đáp án:** status 200 đã đúng từ đầu nên Ansible ngừng retry dù ứng dụng chưa sẵn sàng. Kiểm tra cả trường JSON `ready` sau khi bảo đảm response đã parse thành cấu trúc hợp lệ, ví dụ:

```yaml
until: >
  (health.status | default(0) | int) == 200
  and ((health.json | default({})).get('ready', false) | bool)
```

### Bài 5. Cân nhắc retry một thao tác thay đổi trạng thái

Một task gửi API tạo hóa đơn có thể đã tạo bản ghi thành công nhưng response bị timeout. Có nên thêm `retries: 10` và `until` thử lại không?

**Đáp án:** **không nên thử lại mù quáng**. Endpoint có thể đã xử lý request; gửi lại có thể tạo hóa đơn trùng. Cần API hỗ trợ **idempotency key**, truy vấn trạng thái theo request ID hoặc một bước kiểm tra chỉ đọc trước khi quyết định thử lại. Retry phù hợp nhất với kiểm tra trạng thái hoặc thao tác bảo đảm được tính idempotent.

### Bài 6. Khác nhau giữa hai loại `delay`

Hai task sau có `delay: 5`, nhưng hành vi khác gì?

```yaml
- name: Retry task
  ansible.builtin.command: /usr/local/bin/check-readiness
  register: r
  until: r.rc == 0
  retries: 4
  delay: 5

- name: Đợi port mở
  ansible.builtin.wait_for:
    port: 8080
    delay: 5
    sleep: 2
    timeout: 60
```

**Đáp án:** `delay: 5` ở task đầu là **task keyword** chờ năm giây giữa các lần chạy lệnh. `delay: 5` bên trong `wait_for` là **tham số module** chờ năm giây **trước lần kiểm tra port đầu tiên**; `sleep: 2` mới là khoảng kiểm tra lại bên trong `wait_for`.

### Checklist tự đánh giá

- [ ] Tôi biết `until` là điều kiện kết thúc, `retries` giới hạn số lượt, `delay` chờ giữa các lần thử.
- [ ] Tôi đặt ba keyword và `register` **ngang cấp tên module**.
- [ ] Tôi có thể giải thích vì sao retry kết thúc sớm và cách đọc `result.attempts`.
- [ ] Tôi dùng `rc`, `stdout`, HTTP `status` hoặc JSON response đúng với tiêu chí readiness của dịch vụ.
- [ ] Tôi không dùng `until` để thay thế việc chờ **kết nối Ansible** tới host chưa sẵn sàng.
- [ ] Tôi phân biệt `wait_for.delay`, `wait_for.sleep`, task `delay` và request `timeout`.
- [ ] Tôi biết task failed khi hết lượt, có cách báo lỗi và dừng thay đổi nguy hiểm.
- [ ] Tôi cân nhắc idempotency, tải API, log nhạy cảm và thời gian tối đa trước khi triển khai cho nhiều máy.

## 13. Tài liệu tham khảo chính thức

1. [Ansible — Loops: Retrying a task until a condition is met](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): `until`, `retries`, `delay`, `attempts`, hành vi từ Ansible Core 2.16 và phối hợp với `loop`.
2. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): định nghĩa task keywords `until`, `retries`, `delay`, `when`, `register`.
3. [`ansible.builtin.uri` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP status, response JSON và timeout mỗi request.
4. [`ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): `argv`, `rc`, `stdout` và giới hạn của việc chạy lệnh không qua shell.
5. [`ansible.builtin.wait_for` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): chờ port/file, `delay`, `sleep` và `timeout`.
6. [`ansible.builtin.wait_for_connection` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): chờ SSH/WinRM và khả năng chạy module theo connection.
7. [Ansible — Blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): dùng `block` và `rescue` cho lỗi task.
8. [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html): chạy và theo dõi tác vụ lâu bằng `async`/`poll`.

**Nguyên tắc áp dụng:** sử dụng `until` để chờ **một điều kiện quan sát được** thay đổi, giới hạn bằng `retries` và `delay`, kiểm tra kết quả qua `register`, và thất bại rõ ràng khi quá ngưỡng. Với nhiều managed nodes, ưu tiên phép kiểm tra không gây tác dụng phụ và chọn module chờ chuyên dụng khi phù hợp.
