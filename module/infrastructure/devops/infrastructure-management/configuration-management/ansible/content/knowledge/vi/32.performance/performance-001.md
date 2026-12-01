# Đo thời gian task và xác định điểm nghẽn trước khi tối ưu Ansible

Khi một playbook Ansible mất 20 phút để cấu hình 100 máy, phản ứng thường gặp là tăng `forks`, tắt `gather_facts` hoặc chạy nhiều task song song. Nhưng nếu chưa đo đạc, những thay đổi này có thể không làm nhanh hơn, thậm chí khiến SSH quá tải, dịch vụ bị restart đồng thời hoặc làm mất bước kiểm tra quan trọng. **Tối ưu hiệu năng Ansible phải bắt đầu từ bằng chứng về thời gian chạy và điểm nghẽn**, không phải từ một danh sách mẹo cấu hình.

Bài học thuộc chương **Hiệu năng** trong module làm chủ tự động hóa cấu hình hạ tầng bằng Ansible. Những kỹ năng inventory, kết nối, playbook, module, biến Jinja2, roles/collections, Vault và kiểm tra thay đổi trước khi chạy được đặt trong ngữ cảnh đo lường: **cần tối ưu công đoạn nào, với những điều kiện nào và có còn bảo đảm cấu hình nhiều máy nhất quán hay không**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Định nghĩa các thước đo hiệu năng thực tế: **wall-clock time**, thời gian task, thời gian theo phase, số host xử lý, throughput và tỷ lệ lỗi.
- Bật và đọc kết quả từ callback `ansible.posix.profile_tasks`, `ansible.posix.timer`; hiểu ý nghĩa và giới hạn của phép đo.
- Thiết kế benchmark có thể lặp lại: cố định inventory, Git revision, Execution Environment, trạng thái host, concurrency và điều kiện mạng.
- Phân biệt điểm nghẽn do **controller/EE**, **inventory và facts**, **kết nối**, **task/module**, **tải tệp**, **API bên ngoài** và **cơ chế điều phối**.
- Đưa ra giả thuyết có thể kiểm tra, thay đổi **một yếu tố tại một thời điểm**, so sánh trước–sau và xác nhận không làm mất tính đúng/idempotency.
- Nhận biết vì sao `forks`, `serial`, `strategy`, `pipelining`, fact caching, handlers và bất đồng bộ chỉ có ích trong một số tình huống.

## 2. «Playbook chậm» có nhiều nghĩa

Một job Ansible có thể mất thời gian tại nhiều công đoạn:

~~~text
Yêu cầu chạy / CI / AWX Controller
                 |
                 v
       Chờ job được cấp slot
                 |
                 v
      Project sync / EE image pull
                 |
                 v
      Inventory và biến đầu vào
                 |
                 v
      Kết nối SSH/WinRM/API
                 |
                 v
        Gathering facts
                 |
                 v
    Tasks: template, package, copy,
      command, uri, service, ...
                 |
                 v
       Handlers và post-check
                 |
                 v
        Kết thúc + ghi kết quả
~~~

Nếu một job trong AWX chờ execution capacity hoặc tải image lâu, tối ưu `ansible.builtin.template` sẽ không giải quyết thời gian chờ đó. Nếu playbook đã chạy nhưng task `apt` mất nhiều phút để cập nhật package index, tăng số forks có thể chỉ khiến nhiều máy đồng loạt gọi mirror. Vì vậy phải tách các lớp thời gian.

| Câu hỏi | Dữ liệu cần thu |
| --- | --- |
| Từ lúc bấm Run đến lúc hoàn tất mất bao lâu? | **End-to-end job latency** gồm cả queue/sync khi có |
| Thực thi Ansible thực sự mất bao lâu? | **Playbook wall-clock time** |
| Task nào chiếm nhiều thời gian chờ nhất? | Profiling từng task và số host/task |
| Có một host chậm kéo cả batch không? | Kết quả theo host, batch, timeout, failed/unreachable |
| Chậm ở controller hay managed node? | CPU/RAM/I/O controller, SSH/API, CPU/disk/lock trên host |
| Khi tăng số host, thời gian tăng ra sao? | Host count, concurrency, throughput, wall time |
| Làm nhanh hơn có phá chức năng không? | Post-check, idempotency, số lỗi, ảnh hưởng dịch vụ |

Không nên chỉ dùng một con số tổng kết `PLAY RECAP` để kết luận hiệu năng. `PLAY RECAP` chủ yếu tóm tắt trạng thái task theo host (`ok`, `changed`, `failed`...), không phải bộ đo profiling đầy đủ.

## 3. Chọn chỉ số phù hợp trước khi tối ưu

### 3.1. Thời gian tổng (*wall-clock time*)

**Wall-clock time** là khoảng thời gian thực từ khi playbook bắt đầu đến khi kết thúc. Nó bao gồm thời gian chờ kết nối, task, callbacks, điều phối và xử lý tổng hợp, không chỉ CPU đang thực thi.

~~~text
wall_time = timestamp_end - timestamp_start
~~~

Với workflow qua CI/AWX, cần ghi riêng:

~~~text
job_end_to_end = waiting_time + startup/sync_time
               + execution_time + finalization_time
~~~

Đây là **phân rã khái niệm**, không phải cam kết rằng mọi hệ thống luôn ghi chính xác bốn trường như trên. Trong một số nền tảng, phase chồng lấn hoặc được báo bằng các timestamp/loại Job khác nhau. Hãy chọn mốc đo nhất quán.

### 3.2. Thời gian một task

Một task có thể mất 30 giây vì thực thi trên 30 host và phải chờ host chậm nhất, dù lệnh trên từng máy chỉ chạy 1–2 giây. Profiling hiển thị thời gian liên quan **bước thực thi ở mức Ansible**, không tự tách được chi phí network, Python interpreter, module startup và thời gian CPU của một process.

**Không cộng các số thời gian task hoặc thời gian của từng host một cách máy móc** để suy ra wall time của một playbook chạy song song. Nhiều host có thể thực thi đồng thời; `serial`, `strategy`, handlers và scheduling tạo ra các khoảng chờ khác nhau.

### 3.3. Throughput, tỷ lệ lỗi và số host

~~~text
throughput ≈ số host hoàn tất hợp lệ / wall_time
~~~

Khi so sánh hai lần chạy, bắt buộc ghi **số host thực sự được xử lý**, số host failed/unreachable và thời gian chờ retry/timeout. Một playbook «nhanh hơn» vì bỏ qua 20 host không phải kết quả tối ưu.

### 3.4. Cold run và steady-state run

Ansible có hai trạng thái đo rất khác:

- **Cold run/first converge:** host chưa đạt cấu hình mong muốn; package được cài, file được copy và service có thể restart.
- **Steady-state/idempotent run:** host đã đúng cấu hình; đa số task trả `ok`, không cần cài lại hoặc restart.

Hai loại đo phục vụ câu hỏi khác nhau. Nếu tối ưu quá trình **phát hành cấu hình lần đầu**, đo cold run; nếu tối ưu tác vụ **kiểm tra/cân bằng trạng thái định kỳ**, đo steady-state. Không so baseline cold run với ứng viên steady-state rồi tuyên bố cải thiện vài lần.

## 4. Chuẩn bị phép đo có thể lặp lại

Một benchmark tốt cần kiểm soát các biến gây nhiễu:

| Điều kiện | Vì sao ảnh hưởng |
| --- | --- |
| Git commit/playbook/roles | Mỗi thay đổi task có thể làm kết quả khác |
| Phiên bản ansible-core và collections | Plugin/module/callback có thể thay hành vi |
| Execution Environment và Python runtime | Dependency, image và hiệu năng controller khác nhau |
| Inventory và số host | Thay đổi batch, host chậm nhất và throughput |
| Connection plugin/SSH/WinRM/PSRP | Handshake, multiplexing, privilege escalation khác |
| `forks`, `serial`, `strategy`, `throttle` | Quyết định concurrency và cách host chờ nhau |
| Facts/cache | Cache nóng và gather đầy đủ cho kết quả khác nhau |
| Trạng thái ban đầu của host | First converge khác idempotent rerun |
| Độ trễ mạng/API và tải hệ thống | Sự dao động có thể lớn hơn mức tối ưu nhỏ |
| Verbosity, callbacks và log sink | Ghi quá nhiều output có thể tạo overhead |

**Quy trình tối thiểu:**

1. Chốt mục tiêu, ví dụ «giảm wall time của playbook hậu kiểm trên cùng 40 host, không tăng failed/unreachable».
2. Khóa Git revision, inventory snapshot, EE/collection, concurrency và trạng thái host.
3. Chạy nhiều lần, ghi mốc thời gian và kết quả từng run; phân biệt run khởi động nóng/lạnh.
4. Chọn số đo đại diện như **median** và ghi độ biến thiên/những lần lỗi; đừng chỉ chọn run nhanh nhất.
5. Quan sát task/phase có tỷ trọng lớn, đặt giả thuyết nguyên nhân và thiết kế một thay đổi nhỏ.
6. Đo lại trong cùng điều kiện, kiểm tra kết quả chức năng và khả năng rollback trước khi áp dụng rộng.

Khi phải thử tối ưu có thể thay đổi production (ví dụ concurrency), ưu tiên môi trường lab/staging có điều kiện tương đương rồi tăng theo từng bước. Không làm benchmark bằng cách tăng tải không kiểm soát lên hạ tầng quan trọng.

## 5. Công cụ chính: callback đo thời gian Ansible

### 5.1. `ansible.posix.profile_tasks`

Callback `ansible.posix.profile_tasks` bổ sung thông tin thời gian theo task và tổng hợp những task tốn nhiều thời gian. Nó rất hữu ích để tìm **ứng viên nghi vấn** trước khi điều tra sâu. Plugin thuộc collection `ansible.posix`, **không phải thành phần đi kèm riêng ansible-core**; phải có collection tương ứng trong môi trường chạy Ansible.

~~~bash
# Kiểm tra collection hiện có trong controller/EE
ansible-galaxy collection list

# Cài trong môi trường lab khi chưa có
ansible-galaxy collection install ansible.posix

# Kiểm tra callback và tham số phiên bản đã cài
ansible-doc -t callback ansible.posix.profile_tasks
~~~

Cách bật theo `ansible.cfg` tham khảo:

~~~ini
[defaults]
callbacks_enabled = ansible.posix.profile_tasks, ansible.posix.timer
~~~

Để đo cho một lượt chạy trong shell POSIX mà không sửa cấu hình dự án:

~~~bash
ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks,ansible.posix.timer \
  ansible-playbook -i inventories/lab/hosts.yml playbooks/probe.yml
~~~

`ANSIBLE_CALLBACKS_ENABLED` là cách cấu hình qua environment cho Ansible phù hợp. Nếu callback không xuất hiện, xác minh `ansible.cfg` thực sự được nạp, phiên bản collection và cách runner/EE cấu hình callback. Không sửa toàn bộ cấu hình production chỉ để bật profiling.

### 5.2. `ansible.posix.timer`

`ansible.posix.timer` bổ sung **thời gian tổng của lượt chạy** vào phần thống kê. Dùng cùng `profile_tasks` để có cả bức tranh tổng thể và các task nổi bật.

~~~bash
ansible-doc -t callback ansible.posix.timer
~~~

Hai callback trên là loại bổ sung/aggregate, nên có thể hoạt động cùng callback stdout mặc định trong môi trường CLI phù hợp. Mặc dù vậy, **AWX/Automation Controller và một số runner có cách thu thập event/hiển thị log riêng**; phải kiểm tra khả năng và cấu hình callback của đúng môi trường thay vì mặc định output CLI giống hệt UI.

### 5.3. `ansible.posix.profile_roles`

Nếu playbook được đóng gói thành nhiều role, callback `ansible.posix.profile_roles` có thể giúp quan sát chi phí theo role ở những phiên bản hỗ trợ. Dùng nó để xác định role nào cần điều tra tiếp, sau đó quay lại mức task/host.

~~~bash
ansible-doc -t callback ansible.posix.profile_roles
~~~

Tránh bật quá nhiều callback hoặc log mức `-vvv` trong mọi lần benchmark: output, dữ liệu nhạy cảm và overhead ghi log có thể làm thay đổi kết quả đo.

### 5.4. Ví dụ kết quả profiling và cách đọc

Các con số sau **hoàn toàn giả định**, dùng để luyện phân tích, không phải output thực tế từ hệ thống:

~~~text
Playbook wall time: 00:04:12

Top tasks (thời gian quan sát được):
  Gathering Facts                     00:01:28
  Copy application artifact           00:00:56
  Ensure OS packages                  00:00:49
  Verify application readiness        00:00:34
  Render configuration template       00:00:08
~~~

Điều rút ra **không phải** «hãy tắt facts» ngay lập tức. Ta cần hỏi:

- Task `Gathering Facts` đang chạy trên bao nhiêu host và có host chậm bất thường không?
- Các task sau có thực sự sử dụng facts nào? Nếu có, cần tập facts nào?
- Copy artifact truyền dữ liệu từ controller tới host bao nhiêu lần? Kích thước và mạng có phải điểm nghẽn?
- Package task đang chờ mirror/lock trên máy đích hay chỉ chờ kết nối?
- Readiness tốn 34 giây vì dịch vụ khởi động thực sự chậm hay vì `retries`/`delay`?

**Phân tích từng giả thuyết bằng phép đo bổ sung** mới cho phép lựa chọn thay đổi phù hợp.

## 6. Ví dụ lab: đo một playbook trước khi sửa

Để tránh ảnh hưởng hệ thống, ta bắt đầu với playbook **chỉ đọc** trên nhóm máy Linux có SSH và Python dùng được cho Ansible, không cài/gỡ package hay restart dịch vụ.

### 6.1. Inventory lab

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab01.example.invalid:
          ansible_host: 192.0.2.51
        lab02.example.invalid:
          ansible_host: 192.0.2.52
~~~

Các hostname `.invalid` và địa chỉ `192.0.2.0/24` chỉ để minh họa; hãy thay bằng máy lab thật và credential phù hợp. Nếu sử dụng SSH user có quyền hạn chế, các task đọc dưới đây không yêu cầu `become`.

### 6.2. Playbook đo baseline

Tạo `playbooks/probe.yml`:

~~~yaml
---
- name: Đo các giai đoạn cơ bản của kết nối và facts
  hosts: lab_linux
  gather_facts: true
  strategy: linear

  tasks:
    - name: Kiểm tra module và kết nối SSH/Python
      ansible.builtin.ping:
      changed_when: false

    - name: Đọc thông tin service trên host
      ansible.builtin.service_facts:

    - name: Xác nhận dữ liệu service là dictionary
      ansible.builtin.assert:
        that:
          - ansible_facts.services is mapping
        fail_msg: "Không có facts dịch vụ như dự kiến"

    - name: Đọc metadata của một file hệ thống
      ansible.builtin.stat:
        path: /etc/hosts
      register: hosts_file

    - name: Xác nhận file hệ thống tồn tại
      ansible.builtin.assert:
        that:
          - hosts_file.stat.exists
~~~

Lệnh đo:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml --syntax-check

ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks,ansible.posix.timer \
  ansible-playbook -i inventories/lab/hosts.yml playbooks/probe.yml
~~~

`ansible.builtin.ping` **không phải ICMP ping**; nó kiểm tra khả năng thực thi module Python trên target và làm phép kiểm tra kết nối cơ bản. `service_facts` thu thập thông tin dịch vụ, có thời gian khác nhau theo service manager/host. `stat` truy vấn metadata trên host.

Khi chạy `gather_facts: true`, bước thu thập facts có thể xuất hiện như một tác vụ trong output. Chính playbook này giúp tạo một baseline để so sánh ảnh hưởng của facts và số host, chưa nhằm mô phỏng mọi loại workload.

### 6.3. Ghi lại kết quả

| Trường đo | Giá trị cần điền |
| --- | --- |
| Git revision | SHA của `probe.yml` và inventory/requirements |
| ansible-core / collection | Phiên bản đã chạy |
| EE hoặc virtual environment | Tên/tag/digest đã quản lý |
| Host scope | Số host, số batch, unreachable |
| `forks` | Concurrency limit của Ansible |
| `strategy`/`serial` | Cách điều phối task |
| Điều kiện run | Cold / steady state, tải mạng/host |
| Tổng wall time | Giá trị `timer` và đồng hồ runner nếu có |
| Top tasks | Tên task, thời lượng quan sát, số host |
| Kết quả | `ok`/`changed`/`failed` và hậu kiểm |

Không chỉ ghi screenshot của callback rồi xóa context. Nếu mất host count, concurrency hoặc điều kiện ban đầu, rất khó giải thích tại sao lần chạy mới nhanh/chậm hơn.

## 7. Tách điểm nghẽn bằng câu hỏi chẩn đoán

Một bảng dấu hiệu hữu ích:

| Dấu hiệu profiling | Nhóm nguyên nhân có thể | Cách thu hẹp giả thuyết |
| --- | --- | --- |
| Chậm trước khi task đầu tiên bắt đầu | CI queue, project sync, image pull, inventory plugin | So timestamp queue/start, kiểm tra job phases |
| `Gathering Facts` chiếm nhiều thời gian | Phạm vi facts quá rộng, SSH/Python startup, host chậm | So facts cần dùng, xem host latency |
| Nhiều task nhẹ đều tốn vài giây | Kết nối, privilege escalation, controller load | So một task nhỏ trên một host với nhiều host |
| Một task package kéo dài | Mirror, cache lock, package manager, disk | Kiểm tra log và process/package source trên host |
| `copy`/`template`/`unarchive` chậm | Kích thước tệp, transfer, template render, disk | Ghi bytes, checksum, số lần copy, tốc độ mạng |
| `uri`/cloud module chậm | Remote API latency, rate limit, retry | Đo API riêng, status/headers, timeout/backoff |
| Một host giữ cả nhóm | `strategy: linear`, timeout, host overload | So output host, batch và trạng thái kết nối |
| Tăng `forks` nhưng không nhanh | Network/API throttling, CPU/RAM controller, `serial`/`throttle` | Theo dõi resource và thực concurrency |
| Task `wait_for`/`pause`/`async_status` dài | Chờ chủ đích hoặc thiết kế polling | Xác minh timeout, readiness và business SLO |
| AWX chạy chậm dù CLI nhanh | Queue, EE, sync, topology, event logging | Phân tách thời gian chờ và thời gian thực thi |

**Ưu tiên hỏi «thời gian đi đâu?» trước «điều chỉnh tham số nào?»**. Việc tinh chỉnh `forks` không rút ngắn một task đang chờ database lock; tắt facts không giảm thời gian gọi API bên ngoài.

## 8. Điểm nghẽn do controller và Execution Environment

Ansible thường điều phối nhiều kết nối từ controller/EE. Khi concurrency tăng, CPU, RAM, tiến trình, socket, file descriptor, DNS, disk hoặc log sink trên controller có thể trở thành giới hạn.

### 8.1. Nhận biết

- Máy điều khiển sử dụng CPU cao, RAM tăng và job bị scheduler chờ.
- Nhiều fork tạo ra nhưng các task không tiến triển nhanh hơn.
- Thời gian tạo process/module tăng khi tăng số host.
- Callback/log ở mức verbosity cao hoặc lưu event quá nhiều.
- Khác biệt lớn giữa laptop và AWX/Automation Controller dù cùng playbook.

### 8.2. Kiểm tra

Trong hệ thống thực, đo CPU/RAM/I/O của **đúng node chạy job**; nếu dùng EE/container, hãy quan sát resource limit và usage của container/worker chứ không chỉ máy người vận hành. Thu thập cả queue time, số job đồng thời, số host và khả năng mạng.

**Đừng suy ra «controller yếu» chỉ từ task chậm.** Nếu remote API trả chậm hoặc managed node đang quá tải, controller có thể chờ I/O và mức CPU thấp.

## 9. Điểm nghẽn ở kết nối SSH, WinRM và thiết bị mạng

### 9.1. SSH tới Linux/Unix

Chi phí một task có thể gồm handshake, xác thực, chuyển module, tạo process Python, privilege escalation và xử lý output. Những tác vụ nhỏ lặp trên hàng trăm host dễ bị chi phí kết nối chi phối.

Các giả thuyết có thể thử:

- Kết nối có được tái sử dụng qua SSH multiplexing/ControlPersist theo cấu hình connection plugin hiện hành không?
- DNS và mạng quản trị có độ trễ/chậm bất thường không?
- `become` có tương tác hoặc policy gây chậm không?
- Mỗi task có truyền dữ liệu lớn hoặc gọi process tốn chi phí startup không?
- Có nhiều host unreachable khiến timeout kéo dài không?

**SSH pipelining** có thể giảm một số round-trip và thao tác truyền module trong những môi trường hỗ trợ. Tuy nhiên không bật mù: nó có điều kiện tương thích với cấu hình privilege escalation, chính sách `requiretty` cũ và từng connection plugin. Kiểm thử trên host lab cùng chính sách trước khi áp dụng.

### 9.2. WinRM/PSRP tới Windows

Chi phí có thể nằm ở phiên WinRM/PSRP, khởi tạo PowerShell, TLS/authentication hoặc chính module Windows. Không áp dụng cách đo «SSH + Python startup» của Linux sang Windows một cách máy móc. Kiểm tra connection plugin, transport, controller dependency, Windows performance và job logs tương ứng.

### 9.3. Network CLI/NETCONF/API

Thiết bị mạng có thể giới hạn số phiên quản trị đồng thời, tốc độ thực thi lệnh hoặc API request. Tăng `forks` có thể vượt giới hạn session trên thiết bị, AAA server hoặc bộ điều khiển mạng; hãy đo theo loại platform và đặt concurrency hợp lý theo topology.

Khi chạy lệnh `show` nhiều lần trên hàng trăm switch, cần xét liệu có thể thu structured facts một lần và tái sử dụng dữ liệu trong cùng lượt chạy thay vì mở nhiều vòng đọc lặp.

## 10. Thu thập facts: đo trước khi quyết định tắt

`gather_facts: true` có ích khi playbook cần OS, interface, distribution, package manager hoặc thông tin hệ thống. Nhưng nếu playbook chỉ gọi một API từ controller và không dùng facts remote, gathering có thể là chi phí không cần thiết.

### 10.1. Playbook không phụ thuộc facts

~~~yaml
---
- name: Kiểm tra TCP đơn giản không cần full facts
  hosts: lab_linux
  gather_facts: false

  tasks:
    - name: Kiểm tra khả năng thực thi Ansible module
      ansible.builtin.ping:
      changed_when: false
~~~

Với play này, không cần thu facts trước task `ping`. Nhưng việc tắt gather không bỏ đi chi phí kết nối/module của chính `ping`.

### 10.2. Chỉ thu những facts cần thiết

Nếu một role chỉ cần subset facts, có thể dùng `ansible.builtin.setup` để lấy một phần thay vì toàn bộ:

~~~yaml
- name: Thu thập tập facts tối thiểu khi cần
  ansible.builtin.setup:
    gather_subset:
      - min
~~~

Đây là task minh họa để đặt vào một play Linux có kết nối thích hợp. Đừng dùng `gather_facts: false` rồi truy cập các biến `ansible_facts` chưa được tạo; hãy xác định tập dữ liệu thật sự cần và kiểm tra output của `setup` trên OS/ansible-core đang dùng.

### 10.3. Fact caching

Fact caching có thể giảm chi phí nếu nhiều play chạy gần nhau và chấp nhận sử dụng dữ liệu đã lưu. Nhưng dữ liệu cache **có tuổi** và có thể sai sau khi host được nâng cấp hoặc đổi địa chỉ/cấu hình.

Không áp dụng fact cache cho dữ liệu phải **mới tuyệt đối** trong hậu kiểm, ví dụ trạng thái service ngay sau deploy hoặc IP mới đổi, nếu chưa có chiến lược refresh/TTL phù hợp. Lợi ích phải được đo bằng một run có cache lạnh và một run cache nóng, không trình bày cache nóng như phép tối ưu hợp lệ cho mọi loại kiểm tra.

## 11. Hiểu concurrency: `forks`, `serial`, `strategy` và `throttle`

Các khái niệm này có mục đích khác nhau:

| Cơ chế | Điều khiển | Nhầm lẫn thường gặp |
| --- | --- | --- |
| `forks` | Số lượng worker thực thi tác vụ trên các host có thể hoạt động song song | Tăng luôn nhanh hơn |
| `strategy: linear` | Các host trong lượt chơi/batch đi qua từng task theo nhịp chung | Không có thời gian chờ host chậm |
| `strategy: free` | Host có thể tiến sang task tiếp theo độc lập hơn, khi còn slot | Luôn an toàn cho mọi dependency |
| `serial` | Cỡ batch host của một play, chạy hết batch trước batch tiếp | Chỉ là tham số hiệu năng, không liên quan availability |
| `throttle` | Giới hạn số worker đồng thời cho task/block | Không cần khi remote API có rate limit |
| `run_once` | Chạy task một lần trong scope phù hợp | Tự động là một lần trên toàn bộ play bất kể `serial` |

Mặc định playbook Ansible sử dụng strategy `linear`; khi không cấu hình khác, số forks mặc định thông dụng là **5**. Các giá trị này có thể được override bởi `ansible.cfg`, CLI và môi trường chạy; đo trong điều kiện thật trước khi suy luận. (Ví dụ áp dụng `-f 10` không có nghĩa sẽ có 10 remote calls chạy đồng thời nếu play chỉ có 3 host hoặc `serial: 1`.)

### 11.1. Điều chỉnh forks theo thử nghiệm

~~~bash
# Đo với 5 forks
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml -f 5

# Đo với 10 forks trên cùng phạm vi và cùng điều kiện
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml -f 10
~~~

Nếu inventory chỉ có **hai host** thì so sánh `-f 5` và `-f 10` hầu như không phải phép thử scale hợp lý; muốn đo hiệu ứng concurrency cần **đủ host** và capacity an toàn. Không tăng tới hàng chục/hàng trăm forks mà không có phép thử và giám sát controller/đích.

### 11.2. `serial` ảnh hưởng tổng wall time

~~~yaml
---
- name: Rolling configuration có giới hạn batch
  hosts: web_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Kiểm tra kết nối Ansible trên từng batch
      ansible.builtin.ping:
~~~

Giả sử có 20 host, `serial: 2` chia thành nhiều batch và giới hạn số máy trong mỗi đợt. Nó có thể **làm tổng wall time dài hơn** so với triển khai nhiều host đồng thời, nhưng là lựa chọn đúng khi cần duy trì capacity hoặc tránh cùng lúc restart cả cụm. Tối ưu **không có nghĩa giảm mọi guardrail vận hành để lấy số thời gian đẹp**.

### 11.3. `strategy: free` và dependency giữa các host

~~~yaml
---
- name: Thu thập dữ liệu độc lập từ các host
  hosts: lab_linux
  gather_facts: false
  strategy: free

  tasks:
    - name: Kiểm tra khả năng thực thi module
      ansible.builtin.ping:

    - name: Kiểm tra metadata file
      ansible.builtin.stat:
        path: /etc/hosts
~~~

Với các host độc lập, `free` có thể giảm thời gian chờ do một host chậm. Nhưng nếu playbook yêu cầu barrier kiểu «mọi node hoàn tất bước chuẩn bị rồi mới chuyển traffic» hoặc dùng logic đồng bộ giữa nhiều host, strategy này có thể phá thứ tự mong muốn. Một số tính năng như `run_once` cũng cần xem lại khi thay strategy. Hãy ưu tiên **tính đúng của rollout**.

### 11.4. `throttle` để bảo vệ API phụ thuộc

~~~yaml
- name: Truy vấn API nhạy với rate limit
  ansible.builtin.uri:
    url: "{{ monitoring_api_url }}"
    method: GET
    status_code: 200
    timeout: 10
  throttle: 2
  register: monitoring_result
  changed_when: false
~~~

Đây là một task minh họa; cần đặt trong play có URL và credential được cấu hình hợp lệ. `throttle: 2` có thể **giảm tốc độ tức thời** nhưng tránh HTTP 429, retry hàng loạt hoặc gây tải cho hệ thống giám sát. Đo **thời gian hoàn tất thành công**, không chỉ thời gian một lần request lỗi.

## 12. Điểm nghẽn từ module, task và lặp Jinja2

Một số task chậm vì chính nội dung công việc:

- Cài package phải giải dependency và chờ repo/network hoặc lock package manager.
- Copy hàng nghìn file nhỏ gây nhiều metadata và I/O hơn so với artifact được đóng gói phù hợp.
- Render template lớn với nhiều vòng lặp/lookup có thể tốn CPU của controller.
- Tạo nhiều task nhỏ gọi cùng một API có thể tốn round-trip và quota.
- Vòng lặp với `include_tasks`/`lookup` hoặc truy vấn dữ liệu lặp lại có thể tạo thêm chi phí.
- Task shell không idempotent có thể khiến mỗi run làm thay đổi thật, gây restart/đồng bộ lại không cần thiết.

### 12.1. Giảm round-trip khi có logic tương đương

Ví dụ cấu hình ba thư mục bằng một task lặp:

~~~yaml
- name: Bảo đảm các thư mục ứng dụng tồn tại
  ansible.builtin.file:
    path: "{{ item }}"
    state: directory
    owner: root
    group: root
    mode: "0755"
  loop:
    - /opt/widget
    - /opt/widget/releases
    - /var/log/widget
~~~

Đây là cách **giảm phần lặp về code/maintainability**; không được bảo đảm luôn nhanh hơn ba task riêng, bởi module vẫn phải xử lý từng item và có thể có overhead loop. Đo kết quả và kiểm tra các đường dẫn có khác quyền/hợp đồng cấu hình không trước khi gộp.

### 12.2. Đánh giá sao chép artifact

Nếu `copy` truyền một archive lớn tới 100 máy, thời gian có thể do bandwidth từ controller. Cân nhắc thiết kế mà managed node tải artifact bất biến từ kho gần nó bằng `get_url`, kèm checksum và TLS hợp lệ, nếu hạ tầng cho phép.

~~~yaml
- name: Tải artifact đã phát hành từ repository
  ansible.builtin.get_url:
    url: "{{ artifact_url }}"
    dest: /var/tmp/widget.tar.gz
    checksum: "sha256:{{ artifact_sha256 }}"
    mode: "0644"
~~~

Không tự kết luận `get_url` luôn tốt hơn `copy`: có thể kho artifact hạn chế concurrency, mạng từ host đến kho chậm hoặc phần mềm yêu cầu mirror. **Tính nguyên vẹn artifact, secret và kiểm soát nguồn** luôn là điều kiện bắt buộc; không bỏ checksum chỉ để download nhanh.

### 12.3. Tận dụng handlers đúng cách

~~~yaml
- name: Render cấu hình thay đổi có kiểm soát
  ansible.builtin.template:
    src: templates/widget.ini.j2
    dest: /etc/widget/widget.ini
    owner: root
    group: root
    mode: "0640"
  notify: Restart Widget

handlers:
  - name: Restart Widget
    ansible.builtin.systemd_service:
      name: widget
      state: restarted
~~~

Đây là đoạn nhiệm vụ/handler bên trong play hoặc role phù hợp, **không phải playbook hoàn chỉnh**. Handler chỉ được thông báo khi task thay đổi và có thể tránh restart ở steady-state run. Nhưng nếu cần hậu kiểm **ngay sau restart**, dùng `meta: flush_handlers` ở vị trí thích hợp trước phép kiểm tra.

## 13. Đọc đúng chi phí chờ, retry và timeout

Một task có thời lượng lớn không nhất thiết «tốn tài nguyên»; nhiều khi nó đang **chờ trạng thái mong muốn**.

~~~yaml
- name: Chờ ứng dụng sẵn sàng nhận traffic
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/ready
    method: GET
    status_code: 200
    timeout: 5
  register: readiness
  changed_when: false
  retries: 10
  delay: 3
  until: (readiness.status | default(0)) == 200
~~~

Phải hỏi:

1. Ứng dụng **thực sự cần bao lâu** để sẵn sàng sau khi restart?
2. Điều kiện readiness có phản ánh dependency cần thiết không, hay chỉ trả 200 mặc định?
3. Retry có đang che một lỗi cấu hình vĩnh viễn?
4. Task đang đợi **một host** hay nhiều host trong cùng batch?
5. Có thể giảm thời gian khởi động ứng dụng thay vì giảm timeout kiểm tra không?

**Không giảm `timeout` hoặc `retries` chỉ để số đo nhanh hơn.** Một playbook fail sớm có vẻ «nhanh», nhưng làm giảm tỷ lệ triển khai thành công. Mục tiêu là **thời gian hoàn tất trạng thái đúng**, với sai số/độ ổn định phù hợp SLO.

## 14. Ví dụ phân tích bảng đo và chọn giả thuyết

Giả sử một playbook cấu hình trên 40 host có các kết quả benchmark **giả định** dưới đây:

| Run | Số host | Trạng thái ban đầu | Forks | Wall time | Failed/unreachable |
| --- | ---: | --- | ---: | ---: | ---: |
| Baseline 1 | 40 | Steady-state | 5 | 193 giây | 0 |
| Baseline 2 | 40 | Steady-state | 5 | 187 giây | 0 |
| Baseline 3 | 40 | Steady-state | 5 | 190 giây | 0 |
| Candidate 1 | 40 | Steady-state | 5 | 149 giây | 0 |
| Candidate 2 | 40 | Steady-state | 5 | 147 giây | 0 |
| Candidate 3 | 40 | Steady-state | 5 | 152 giây | 0 |

Giả định ứng viên chỉ thay **phạm vi facts thu thập** vì kiểm toán mã nguồn cho thấy các task không dùng facts ngoài subset tối thiểu. Các yếu tố khác gồm Git/EE, inventory, network và số host được giữ tương đương.

- **Median baseline:** 190 giây.
- **Median candidate:** 149 giây.
- **Mức giảm thời gian median:** 41 giây, tương đương khoảng 21,6%.
- **Kết luận tạm:** thay đổi đáng xem xét vì các run đều hoàn tất 40 host không lỗi, nhưng còn cần kiểm tra chức năng và tính đúng của các điều kiện dùng facts trên từng OS nhóm host.

Không thể suy ra mọi playbook sẽ nhanh hơn 21,6%: đây là **số liệu giả định cho một workload cụ thể**. Nếu mức dao động giữa các run vượt lợi ích đo được, cần thêm mẫu hoặc kiểm soát nguồn nhiễu trước khi quyết định.

### 14.1. Vì sao chỉ đổi một yếu tố?

Nếu cùng lúc tăng forks từ 5 lên 30, bật SSH pipelining, tắt facts và đổi strategy, bạn không biết thay đổi nào thực sự giúp hay hại. Muốn có causal evidence, dùng một dãy thử nghiệm:

~~~text
Baseline (giữ nguyên)
     |
     v
Giả thuyết A: facts là điểm nghẽn
     |
     v
Chỉ đổi gather_subset / gather_facts khi an toàn
     |
     v
Đo lại + kiểm tra hậu điều kiện
     |
   +----+
   | OK?|
   +----+
    /  \
   No  Yes
   |    |
   v    v
Revert  Ghi bằng chứng và chọn giả thuyết tiếp theo
~~~

Khi tìm thấy cải thiện, vẫn cần kiểm tra trên một số trạng thái host đại diện: cold run, steady state, host chậm, host thuộc distribution khác và nhóm có quyền kết nối khác nhau.

## 15. Profiling theo từng host và từng phase

Callback `profile_tasks` đặc biệt hữu ích để thấy task nào đang kéo dài ở mức playbook. Tuy nhiên, để biết **host nào chậm**, cần bổ sung dữ liệu theo host (event timestamps trong runner/Controller, log có cấu trúc hoặc phép đo riêng trên host).

Ví dụ:

~~~text
Task: Verify package metadata
  host01 -> 0.6 giây
  host02 -> 0.7 giây
  host03 -> 22.4 giây
  host04 -> 0.8 giây
~~~

Các số này là **ví dụ giả định**. Nếu `strategy: linear`, một host bị chậm có thể khiến phần còn lại chờ trước task tiếp theo. Cần tìm lý do cụ thể của `host03`: network RTT, disk I/O, lock package manager, DNS hoặc repository. Tăng forks không loại bỏ được một host bị lock.

### 15.1. Đo các phase trong pipeline AWX/CI

Trong AWX/Automation Controller hoặc CI/CD, phân biệt:

| Phase | Dữ liệu có ích | Biện pháp dựa trên kết quả |
| --- | --- | --- |
| Queue | Job queued/start timestamps, capacity | Kiểm tra scheduling/execution capacity |
| Prepare | Git Project sync, Inventory source sync | Cache/sync policy và thời điểm đồng bộ hợp lệ |
| EE startup | Image pull, container startup | Quản EE image, registry/network |
| Execute | Task/role timing, host results | Tối ưu nội dung playbook/connection/concurrency |
| Verify | Readiness, API và retry | Tối ưu ứng dụng hoặc kỳ vọng hội tụ |
| Finalize | Event persistence, log output, callback overhead | Logging/retention không làm lộ bí mật |

Không mặc định một bản AWX hay Controller nào cũng có giao diện báo các phase theo đúng tên/bộ timestamp trong bảng. Nêu rõ **nguồn quan sát** (CI timeline, Job details, event API, logs) của môi trường đang dùng.

## 16. Các tối ưu có thể áp dụng *sau* khi đo

| Điểm nghẽn đã chứng minh | Ứng viên cải thiện | Rủi ro cần giữ |
| --- | --- | --- |
| Fact gathering không cần thiết | `gather_facts: false` hoặc subset | Không được dùng facts chưa có |
| Facts lặp lại, giá trị có thể cũ trong TTL cho phép | Fact caching phù hợp | Cache stale, sai kết quả sau thay đổi |
| CPU/RAM controller hạn chế, quá nhiều jobs | Điều chỉnh job capacity/EE resources | Resource contention, chi phí |
| Kết nối có nhiều round-trip | SSH multiplexing/pipelining khi hỗ trợ | Privilege escalation/compatibility |
| Quá ít concurrency và nhiều host độc lập | Tăng `forks` từng bước, đo lại | Quá tải mạng/API/host |
| Host chậm cản host độc lập | Cân nhắc `strategy: free` | Phá barrier giữa host |
| `serial` nhỏ với nhiệm vụ chỉ đọc | Điều chỉnh batch nếu safe | Không phá guardrail availability |
| API bị rate limit | `throttle`, backoff hợp lý, cache/query batching | Không bỏ dữ liệu bắt buộc |
| Task copy truyền artifact lớn | Registry/artifact repository + checksum | Nguồn tin cậy, digest, bandwidth |
| Service restart mỗi run | Task idempotent và handler | Không bỏ restart thực sự cần thiết |
| Nhiều phép thử `uri` cùng endpoint | Tái sử dụng kết quả trong cùng run | Tránh dữ liệu stale ở hậu kiểm |
| Nhiều tác vụ chờ dài | Phân tích startup và readiness | Không giảm timeout dẫn đến false negative |

**Không chọn tối ưu chỉ vì nó xuất hiện trong bảng.** Mỗi đề xuất là **một giả thuyết** cần chứng minh bằng dữ liệu của hệ thống.

## 17. Tối ưu mà vẫn giữ tính đúng và an toàn

Một cải thiện chỉ được chấp nhận nếu vượt đủ các gate:

1. **Tính đúng:** tất cả điều kiện cấu hình, trạng thái dịch vụ và post-check quan trọng vẫn đạt.
2. **Tính idempotent:** chạy lại không tạo thay đổi không cần thiết hoặc restart hàng loạt.
3. **Số host đầy đủ:** không có host bị bỏ sót, unreachable hoặc lỗi được che bằng `ignore_errors`.
4. **Bảo mật:** không lộ secret, không tắt TLS verification, không giảm logging/audit bắt buộc chỉ để nhanh hơn.
5. **Availability:** không đổi rolling deployment thành cập nhật đồng thời toàn bộ cụm khi không đủ capacity.
6. **Khả năng khôi phục:** snapshot/backup, rollback và monitoring vẫn có.
7. **Hiệu quả ổn định:** kết quả lặp lại được trong một số lần chạy, không chỉ một lần nhanh bất thường.

### 17.1. Không bỏ validation để lấy thời gian đẹp

Các bước như `--syntax-check`, kiểm tra biến đầu vào, xác minh checksum, health check và review diff có thể tăng thời gian pipeline nhưng giảm rủi ro phát hành lỗi. Nếu chỉ số đang tối ưu là **độ trễ đến phiên bản hoạt động an toàn**, việc bỏ kiểm tra có thể làm kết quả tổng thể tệ hơn vì tăng sự cố và rollback.

### 17.2. Không tối ưu bằng cách che lỗi

Các cách làm sai:

- Thêm `ignore_errors: true` cho task chậm đang fail.
- Giảm `retries`/`timeout` mà không hiểu vì sao dịch vụ cần hội tụ.
- Bỏ hosts bị chậm khỏi inventory để làm benchmark đẹp.
- Dùng `changed_when: false` để che việc một lệnh thực sự sửa hệ thống hoặc gây restart.
- Tắt `no_log` hoặc xuất bí mật ra callback chỉ để dễ debug.
- Bỏ backup, pre-check hoặc post-check để giảm tổng thời gian.

Đối với workload có thao tác nguy hiểm, một phép tối ưu được xem là tốt khi **tăng tỷ lệ hoàn tất đúng trong thời gian chấp nhận được**, không phải chỉ giảm số giây của những run thành công.

## 18. Tình huống thực tế: tối ưu nhầm nguyên nhân

Một đội DevOps quản lý 80 host ứng dụng. Job cấu hình trên AWX mất khoảng 12 phút. Người vận hành dự định tăng `forks` từ 5 lên 40 vì cho rằng Ansible quá tuần tự.

Nhóm đo lại và quan sát:

- Một phần thời gian xảy ra **trước khi playbook bắt đầu**, do chờ execution capacity và pull EE image.
- `Gathering Facts` chiếm thời gian đáng kể nhưng playbook chỉ dùng vài dữ liệu OS.
- Task tải artifact bị chậm ở nhóm host xa kho nội bộ.
- Một task kiểm tra readiness chờ ứng dụng khởi động, không phải overhead của Ansible.
- Playbook dùng `serial: 5` để duy trì capacity khi restart service.

Nếu chỉ tăng `forks`, những vấn đề queue/image pull và startup không được giải quyết; `serial: 5` cũng giới hạn số host trong một batch. Việc tăng concurrency quá mạnh còn có thể khiến artifact server và SSH gateway chịu tải lớn.

Thay vào đó, đội:

1. Tách thời gian queue/EE startup khỏi thực thi và điều chỉnh capacity theo kế hoạch vận hành.
2. Thu thập chỉ những facts cần thiết, giữ nguyên các điều kiện sử dụng facts.
3. Đo đường đi artifact tới từng vùng và thử giải pháp phân phối có checksum.
4. Xác định readiness timeout và thời gian khởi động thực tế của ứng dụng; không giảm retry vô tội vạ.
5. Giữ batch size tương thích availability, so sánh nhiều run và kiểm tra dịch vụ sau mỗi batch.

Kết quả mong muốn là **rút ngắn độ trễ triển khai an toàn**, chứ không làm số worker tăng lên mà thiếu bằng chứng.

## 19. Bài tập thực hành

1. **Đo baseline:** tạo inventory lab có ít nhất hai Linux host, chạy `probe.yml` cùng `profile_tasks` và `timer` ba lần, ghi tổng wall time, top tasks, số host và trạng thái.
2. **Phân biệt run:** đo một playbook cấu hình thử nghiệm ở cold run và steady-state run. Giải thích vì sao không so hai trạng thái như cùng một workload.
3. **Xác định điểm nghẽn facts:** đo `gather_facts: true` và một phiên bản chỉ lấy tập dữ liệu cần thiết; kiểm tra task downstream vẫn đúng.
4. **Thử concurrency an toàn:** nếu lab đủ host, đo `-f 5` và `-f 10` cùng số host, không thay đồng thời `serial`/`strategy`; so hiệu quả và resource controller.
5. **Phân tích host chậm:** tạo một host lab có độ trễ cao bằng cơ chế thử nghiệm an toàn, quan sát ảnh hưởng tới `strategy: linear`; giải thích khi nào `free` phù hợp.
6. **Kiểm tra throughput:** chạy trên 5, 10 và 20 host thử nghiệm (nếu có), ghi thời gian, throughput và tỷ lệ lỗi. Không so sánh nếu các nhóm host có tốc độ/OS khác biệt lớn chưa được kiểm soát.
7. **Đo API:** tạo hoặc dùng endpoint lab có response chậm/rate limit, đo task `uri` và thử `throttle`/retry phù hợp; chứng minh kết quả vẫn đúng.
8. **Bài toán phân phối artifact:** so sánh `copy` từ controller với `get_url` từ một kho lab đáng tin cậy cho một file có checksum; ghi kích thước và thời gian, không bỏ xác thực nội dung.
9. **Phân tách AWX/CI:** dùng timeline giả định để tách queue, Project sync, EE pull, playbook execution và verify; tìm phase có ích nhất để tối ưu.
10. **Viết báo cáo:** lập bảng baseline/candidate, giả thuyết, thay đổi duy nhất, điều kiện kiểm soát, số run, median, độ biến thiên, failed hosts và quyết định giữ/revert.

## 20. Câu hỏi tự kiểm tra

**Hỏi:** Một task hiển thị 45 giây trong `profile_tasks` có chắc module đã dùng 45 giây CPU trên host đích không?

**Đáp:** Không. Thời gian ở mức task có thể gồm điều phối, kết nối và chờ nhiều host cùng hoàn tất. Cần đo thêm theo host và hệ thống để tách phần CPU thực.

**Hỏi:** Vì sao tăng `forks` không luôn làm playbook nhanh?

**Đáp:** Vì số host, `serial`, `throttle`, mạng, API rate limit và resource controller/managed nodes có thể giới hạn concurrency. Tăng quá mức có thể gây lỗi hoặc tăng thời gian chờ.

**Hỏi:** Khi nào có thể dùng `gather_facts: false`?

**Đáp:** Khi các task không cần facts, hoặc khi facts cần thiết được thu theo cách khác đã kiểm chứng. Nếu playbook truy cập `ansible_facts` chưa có, tắt gathering sẽ gây lỗi hoặc sai logic.

**Hỏi:** Có thể đo với `--check --diff` rồi coi đó là thời gian deploy thật không?

**Đáp:** Không. Check mode có thể bỏ qua hoặc mô phỏng module khác với apply thật; tải package, restart, network và workflow có thể không xuất hiện tương tự. Cần đo workload thực theo phạm vi cho phép.

**Hỏi:** Vì sao nên ghi Git revision, EE, số host và trạng thái ban đầu?

**Đáp:** Vì các yếu tố đó quyết định khối lượng công việc và môi trường thực thi. Thiếu chúng, không thể kết luận thay đổi mã có thực sự làm nhanh hơn hay phép đo chỉ gặp workload khác.

**Hỏi:** Tại sao `serial: 1` có thể chậm nhưng vẫn là thiết kế đúng?

**Đáp:** Vì nó hạn chế số host bị ảnh hưởng cùng lúc, hỗ trợ rolling deployment và bảo đảm capacity/availability khi service cần restart. Không hy sinh an toàn chỉ để giảm wall time.

**Hỏi:** Một lần chạy nhanh hơn nhưng có một host `unreachable` thì có phải tối ưu thành công không?

**Đáp:** Không. Cần đo kết quả hoàn tất hợp lệ trên toàn bộ host mục tiêu và tỷ lệ lỗi. Một run bỏ sót host không tương đương workload ban đầu.

**Ghi nhớ:** **Đo trước, xác định điểm nghẽn, nêu giả thuyết, thay một yếu tố, đo lại và kiểm tra tính đúng** là quy trình tối ưu Ansible đáng tin cậy. Dùng `profile_tasks`/`timer` để tìm vị trí chậm, phân biệt queue/EE với execution, kiểm soát facts, connection và concurrency, rồi chỉ giữ tối ưu khi nhiều lần chạy cho thấy hiệu quả **mà không mất idempotency, bảo mật, hậu kiểm và khả năng phục hồi trên nhiều máy**.

## 21. Tài liệu chính thức để đối chiếu theo phiên bản

Các callback và tham số có thể thay đổi theo ansible-core và collection. Khi áp dụng thực tế, đối chiếu tài liệu đúng phiên bản đã cài:

- [Ansible Community — `ansible.posix.profile_tasks` callback](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/profile_tasks_callback.html)
- [Ansible Community — `ansible.posix.timer` callback](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/timer_callback.html)
- [Ansible Community — Callback plugins](https://docs.ansible.com/projects/ansible/latest/plugins/callback.html)
- [Ansible Community — Playbook strategies, forks, serial và throttle](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible Community — Ansible configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)

Các URL `latest` trỏ tới tài liệu được cập nhật; hãy khớp với phiên bản **ansible-core, collection và Execution Environment** của môi trường học tập/vận hành trước khi dùng một cấu hình cụ thể.
