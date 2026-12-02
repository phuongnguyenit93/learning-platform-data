# Điều chỉnh `forks`, `serial` và `throttle` theo tải thực tế

## 1. Tối ưu hiệu năng không đồng nghĩa chạy càng nhiều host càng tốt

Ansible điều phối nhiều máy từ một **control node** (máy chạy lệnh Ansible hoặc execution environment). Khi inventory tăng từ vài máy lên hàng trăm máy, thời gian chạy playbook có thể dài vì kết nối SSH/WinRM, thu thập facts, tải files, thực thi module, chờ dịch vụ khởi động hoặc gọi API bên ngoài. Một phản xạ thường gặp là tăng `forks` thật cao để chạy song song. Nhưng điều này có thể đẩy tải lên CPU/RAM của controller, mạng, máy đích, load balancer hoặc cloud API và khiến cả chiến dịch chậm hơn hoặc thất bại.

Ngược lại, đặt `serial: 1` trên một tác vụ đọc cấu hình hàng trăm host có thể kéo dài quy trình không cần thiết. Với mỗi loại công việc, cần quyết định **độ song song tối đa**, **kích thước mỗi đợt** và **tác vụ cần hạn chế riêng**.

Ansible có ba công cụ điều phối cơ bản:

- **`forks`**: giới hạn số worker mà Ansible dùng để thực thi các tác vụ trên host trong một lần chạy.
- **`serial`**: chia tập host của một play thành các **batch** (đợt); hoàn thành play ở batch này trước khi bắt đầu batch tiếp theo.
- **`throttle`**: giới hạn số task instances chạy đồng thời ở mức **task hoặc block**, thường cho công việc nặng hoặc một API có giới hạn tải.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài này vận dụng inventory, playbook, modules, roles/collections, biến Jinja2, Ansible Vault, kiểm tra trước khi chạy và vận hành nhiều máy nhất quán để chọn concurrency dựa trên **số liệu**, không dựa vào cảm giác.

Sau bài học, bạn có thể:

1. Phân biệt chính xác `forks`, `serial`, `throttle` với chiến lược `linear`/`free` và `--limit`.
2. Tính giới hạn đồng thời có thể xảy ra trên một task và dự đoán các batch.
3. Đo thời gian thực thi, CPU/RAM controller, tải managed nodes, lỗi kết nối, HTTP 429, độ trễ và tỷ lệ lỗi dịch vụ.
4. Thiết kế thí nghiệm so sánh các mức concurrency có tính lặp lại.
5. Viết playbook minh họa kiểm tra read-only, rolling update và hạn chế thao tác riêng bằng `throttle`.
6. Chọn cấu hình an toàn cho các tình huống cloud API, dịch vụ chịu tải, network devices hoặc nhiều pipeline chạy đồng thời.

> **Nguyên tắc:** Mục tiêu là **giảm thời gian hoàn thành nhưng vẫn đáp ứng các ngưỡng lỗi, khả dụng, bảo mật và giới hạn của hệ thống**, không phải làm cho biểu đồ CPU đạt 100%.

## 2. Mô hình điều phối: giới hạn nào có hiệu lực trước?

Với một play dùng chiến lược mặc định `linear` và một task thông thường, số host tối đa cùng thực thi task đó thường bị giới hạn bởi:

```text
concurrency_task <= min(
    số host còn hoạt động trong batch hiện tại,
    forks,
    throttle của task/block nếu được đặt
)
```

Đây là **giới hạn trên lý thuyết**, không phải lời hứa số host sẽ đồng thời chạy thật. Chỉ có hai host sẵn sàng, các host SSH chậm, task chỉ thực thi có điều kiện hoặc API bên ngoài chặn thì concurrency thực tế thấp hơn. Nếu `throttle` không được đặt, bỏ giới hạn đó khỏi phép tính.

Ví dụ inventory có 12 web hosts:

| `forks` | `serial` | `throttle` trên task đang xét | Concurrency tối đa của task | Ý nghĩa |
| ---: | ---: | ---: | ---: | --- |
| 5 | Không đặt | Không đặt | 5 | Giới hạn controller mặc định khi không bị override |
| 12 | Không đặt | Không đặt | 12 | Tất cả host có thể cùng thực thi một task |
| 12 | 3 | Không đặt | 3 | Chỉ 3 host nằm trong batch |
| 12 | 3 | 2 | 2 | Task cụ thể giảm từ 3 xuống 2 |
| 4 | 8 | 2 | 2 | Task cụ thể giới hạn 2 dù batch có 8 host |
| 4 | 8 | 10 | 4 | `throttle: 10` không vượt được `forks: 4` |
| 20 | 1 | 1 | 1 | `serial: 1` quyết định; `throttle: 1` không làm giảm thêm |

Trong một playbook nhiều plays, giới hạn `serial` chỉ áp dụng cho **play nơi khai báo nó**. `forks` được cấu hình cho quá trình `ansible-playbook`; nếu tổ chức chạy **nhiều job Controller/CI cùng lúc**, mỗi job có thể sử dụng worker của riêng mình. Không dùng công thức trên như giới hạn tổng toàn hạ tầng.

### Hình dung với 8 host

```mermaid
flowchart TD
    A["Inventory: 8 host"] --> B["forks = 6: tối đa 6 workers"]
    B --> C["serial = 2: mỗi batch chỉ có 2 host"]
    C --> D["Task thường: tối đa 2 host chạy cùng lúc"]
    C --> E["Task throttle = 1: chỉ 1 host chạy task này"]
    D --> F["Hoàn tất các tasks của batch"]
    E --> F
    F --> G["Bắt đầu batch kế tiếp"]
```

Phải phân biệt **worker đồng thời thực hiện task** với **host có thể bị ảnh hưởng bởi thao tác đã khởi động**. Nếu một task nhanh chóng gửi lệnh restart rồi trả về trước khi dịch vụ Ready, `throttle: 1` chỉ tuần tự hóa thời điểm gọi restart; nó **không bảo đảm chỉ một máy ngừng phục vụ** trong suốt khoảng thời gian khởi động lại.

## 3. `forks`: điều chỉnh năng lực song song của controller

### 3.1. Cấu hình `forks`

`forks` mặc định của `ansible-core` là **5**, trừ khi cấu hình khác ghi đè. Có thể đặt trong `ansible.cfg`:

```ini
[defaults]
forks = 10
```

Hoặc chỉ áp dụng cho một lần chạy:

```bash
ansible-playbook -i inventories/staging/hosts.yml -f 10 playbooks/verify.yml

# Cách viết tương đương:
ansible-playbook -i inventories/staging/hosts.yml --forks 10 playbooks/verify.yml
```

Biến môi trường `ANSIBLE_FORKS` cũng có thể đặt giới hạn. Khi xác minh kết quả, phải xem cấu hình **đang có hiệu lực**, chứ không chỉ đọc một file `ansible.cfg`:

```bash
ansible --version
ansible-config dump --only-changed
ansible-config dump | grep DEFAULT_FORKS
```

Lệnh `grep` ở ví dụ dành cho shell Linux/macOS; trên Windows dùng bộ lọc tương đương. Với lệnh có `-f`, tùy chọn CLI có thể ghi đè giá trị trong file cấu hình. Cần lưu cả command thực tế vào báo cáo đo đạc để lần chạy sau so sánh đúng điều kiện.

### 3.2. Tăng `forks` có thể cải thiện những gì?

Nếu playbook thực thi các task độc lập trên nhiều host và **thời gian chủ yếu nằm ở chờ mạng/SSH hoặc xử lý trên máy đích**, controller có thể xử lý thêm host trong khi những host khác đang chờ. Khi đó tăng `forks` từ 5 lên 10 hoặc 20 đôi khi giảm đáng kể tổng thời gian.

Tuy nhiên, hiệu quả tăng dần rồi chạm ngưỡng:

- **CPU/RAM controller hoặc EE**: mỗi worker, callback, plugin và quá trình xử lý kết quả tiêu thụ tài nguyên.
- **File descriptors/SSH sockets**: mở nhiều phiên SSH hoặc persistent connections làm tăng áp lực lên hệ điều hành và đường mạng.
- **DNS, bastion, SSH gateway**: điểm tập trung có thể giới hạn số kết nối mới/phiên đồng thời.
- **Máy đích**: nhiều task cùng chạy có thể cạnh tranh CPU, I/O, ổ đĩa, package manager hoặc database.
- **Cloud/API rate limit**: nhiều task gọi đồng thời có thể nhận HTTP 429, throttling hoặc retry kéo dài.
- **Automation Controller/AWX**: một job có `forks: 20` không đồng nghĩa cả platform cho phép vô hạn job song song; execution nodes, instances, container cgroups và hàng đợi vẫn có giới hạn.

Đừng dùng `forks` rất lớn chỉ vì inventory có hàng nghìn host. Hãy bắt đầu từ một mức vừa phải, đo bão hòa và xác định **nút thắt thật sự** trước khi tăng.

### 3.3. `forks` không phải số thread của một module

`forks` kiểm soát cách Ansible điều phối hosts; nó không tự tăng tốc **một task đơn lẻ trên một host**. Nếu một lệnh trên máy đích cần 10 phút để chạy, `forks: 50` không biến tác vụ đó thành 10 giây.

Với tasks chạy tại `localhost` hoặc `delegate_to: localhost`, nhiều host khác nhau vẫn có thể làm Ansible gọi API hoặc ghi file **song song trên cùng controller**. Tăng `forks` có thể làm cạnh tranh khóa, ghi đè file hoặc bùng số yêu cầu tới một API chung. Khi đó cần `throttle` hoặc thiết kế tác vụ tập trung.

## 4. `serial`: kiểm soát kích thước đợt và mức ảnh hưởng

### 4.1. Khai báo theo số nguyên

`serial` là keyword cấp **play**:

```yaml
---
- name: Triển khai theo đợt hai host
  hosts: webservers
  gather_facts: false
  strategy: linear
  serial: 2
  tasks:
    - name: Đọc trạng thái không sửa host
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

Giả sử có 7 host trong play, chúng được chia thành 4 đợt: 2, 2, 2, 1. Ansible hoàn tất các tasks của đợt đầu rồi mới bắt đầu đợt sau. Với chiến lược `linear`, trong mỗi đợt, hosts tiến **từng task cùng nhau** (trong giới hạn `forks`).

### 4.2. Theo phần trăm hoặc danh sách canary

```yaml
# Thay thế nhau, không khai báo cùng lúc:
serial: "25%"

# Canary 1 host, tiếp đó 2 host, sau đó phần còn lại.
serial:
  - 1
  - 2
  - "100%"
```

Với 20 host, `serial: "25%"` tương ứng khoảng 5 host một đợt. Batch cuối nhận phần còn lại. Ansible bảo đảm tỷ lệ nhỏ vẫn có ít nhất 1 host mỗi batch. Khi dùng danh sách, các giá trị đầu tiên áp dụng cho các đợt đầu, giá trị cuối tiếp tục được áp dụng cho những đợt tiếp theo nếu còn host.

**Cẩn trọng với phần trăm và số lượng host ít:** `serial: "25%"` trên 4 host chỉ có 1 host mỗi đợt; nhưng cùng cấu hình trên 100 host có thể cập nhật 25 host cùng lúc. Nếu vận hành production, luôn tính lại số host thực tế trước khi duyệt `serial`.

### 4.3. `serial` không đồng nghĩa giới hạn lưu lượng truy cập

Với rolling deployment, `serial: 2` có nghĩa chỉ hai hosts trong batch được cập nhật trong cùng giai đoạn. Nó **không tự**:

- Drain traffic ra khỏi hai hosts ở load balancer.
- Chờ ứng dụng trở lại `Ready` trước khi khởi động lại host khác nếu playbook thiếu health check.
- Xác minh hệ thống còn đủ capacity khi hai hosts bị loại khỏi pool.
- Tự rollback khi ứng dụng lỗi.

`serial` hữu ích vì tạo ra ranh giới từng đợt để ta **đặt health gates và chính sách dừng**. Khi dịch vụ quan trọng, cần kết hợp load balancer, kiểm tra bên ngoài và rollback.

### 4.4. `serial` còn thay đổi phạm vi xử lý lỗi

`max_fail_percentage` được đánh giá trên **batch hiện tại** khi play dùng `serial`. Ví dụ:

```yaml
- name: Minh họa ngưỡng lỗi theo đợt
  hosts: webservers
  serial: 10
  max_fail_percentage: 20
  tasks:
    - name: Kiểm tra trạng thái dịch vụ
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

Trong một batch 10 host, **2 host lỗi chưa vượt 20%**, còn **3 host lỗi thì vượt** và play có thể bị dừng theo chính sách. Với batch 2 host, ngưỡng phần trăm có hiệu ứng khác đáng kể; phải cân nhắc bằng số host cụ thể.

Nếu một host lỗi phải dừng toàn bộ rollout, có thể dùng `any_errors_fatal: true` ở play. Cơ chế này không phải nút kill tức thời: Ansible xử lý task gây lỗi trong batch hiện tại rồi mới dừng phần còn lại.

## 5. `throttle`: hãm đúng tác vụ gây tải

Đặt `throttle` tại **task** hoặc **block** có lợi khi phần lớn playbook có thể chạy nhanh, nhưng một thao tác cụ thể làm quá tải hệ thống đích:

```yaml
---
- name: Chỉ hãm task đọc qua dịch vụ quản trị chung
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Đọc uptime trên các máy
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false

    - name: Giới hạn hai lần chạy đồng thời của một tác vụ đắt đỏ
      ansible.builtin.command: /usr/local/bin/approved-maintenance-check
      changed_when: false
      throttle: 2
```

`/usr/local/bin/approved-maintenance-check` là **lệnh giả định** do tổ chức cung cấp; không thể chạy nguyên xi trên host chưa cài. Điểm quan trọng là task thứ nhất vẫn có thể tận dụng `forks`, còn task thứ hai bị giới hạn 2 host đồng thời.

### 5.1. Giới hạn cho cả block

```yaml
- name: Hai bước gây tải nên cùng bị giới hạn
  throttle: 2
  block:
    - name: Đọc thông số trước thay đổi
      ansible.builtin.command: /usr/local/bin/read-device-state
      changed_when: false

    - name: Xác nhận kết quả dự kiến
      ansible.builtin.command: /usr/local/bin/verify-device-state
      changed_when: false
```

Các lệnh này cũng chỉ minh họa, không phải commands mặc định. Khi có tasks gọi API thật, thay bằng module chuyên dụng và điều kiện kiểm tra phù hợp.

**Lưu ý:** `throttle` là giới hạn số **host-task instances đang chạy**. Nó không phải một bộ giới hạn **requests/giây (QPS)** có đồng hồ hoặc hàng đợi tập trung. Nếu một task có loop tạo 50 request rất nhanh, hoặc có 10 jobs cùng chạy, hệ thống API vẫn có thể nhận nhiều request/giây.

### 5.2. Task được `delegate_to: localhost` vẫn có thể chạy đồng thời

Giả sử 50 hosts cùng gọi API quản trị tập trung thông qua một task được delegate:

```yaml
- name: Gọi API giám sát có giới hạn từ controller
  ansible.builtin.uri:
    url: "{{ monitoring_api_url }}/hosts/{{ inventory_hostname | urlencode }}"
    method: GET
    headers:
      Authorization: "Bearer {{ monitoring_api_token }}"
    status_code: [200]
    validate_certs: true
    timeout: 10
  delegate_to: localhost
  become: false
  throttle: 2
  no_log: true
```

`monitoring_api_url` và `monitoring_api_token` phải được cấp an toàn theo môi trường, ví dụ từ Vault hoặc secret manager. Mẫu này phụ thuộc API thực tế. `throttle: 2` giảm số host cùng gọi API trong **play hiện tại**, kể cả khi request đều phát từ controller, nhưng **không bảo đảm** dưới một ngưỡng QPS/giây toàn hệ thống.

Nếu endpoint có giới hạn toàn account hoặc nhiều job chia sẻ chung quota, dùng thêm hàng đợi, rate limiter, scheduling hoặc chính sách concurrency của Controller/CI và xử lý HTTP 429/retry theo tài liệu API. Không xem `delay` của một task đơn lẻ là một global rate limiter.

### 5.3. `throttle` cao hơn giới hạn khác không làm tăng concurrency

Giả sử `forks: 5` và `serial: 2`. Khi đặt `throttle: 10`, task tối đa vẫn chạy trên **2 host** vì batch có hai host. Nếu `serial: 10` và `forks: 5`, đặt `throttle: 3` mới làm giảm xuống 3. Điều này giúp xác định thứ tự điều chỉnh: không mất công sửa `throttle` nếu `serial` đã là nút thắt thấp hơn.

## 6. `linear`, `free`, `run_once` và `async` có thể thay đổi kết quả

### 6.1. Chiến lược `linear` và `free`

`linear` là chiến lược mặc định: trong batch, Ansible chờ các host được chọn xử lý **task hiện tại** trước khi sang task tiếp theo. Điều này dễ hiểu khi cần điểm kiểm tra đồng bộ.

`free` cho phép một host hoàn thành task và **tiến tiếp** mà không đợi những host đang chậm ở cùng task. Ví dụ một nhóm host hỗn hợp có SSH hoặc thao tác khác nhau nhiều:

```yaml
- name: Thu thập dữ liệu độc lập
  hosts: webservers
  gather_facts: false
  strategy: free
  tasks:
    - name: Đọc thời gian hoạt động
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

Chiến lược `free` vẫn tuân theo batch được `serial` xác định, nhưng thay đổi cách hosts tiến qua tasks. Nó có thể có lợi khi tasks độc lập và host chậm không nên giữ host nhanh chờ ở từng bước. Ngược lại, **không chọn `free` chỉ để tăng tốc một rolling deployment cần đồng bộ những cổng an toàn giữa các hosts**.

### 6.2. `run_once` với `serial` không phải một lần duy nhất toàn chiến dịch

`run_once: true` chạy một lần **cho mỗi batch** khi có `serial`. Vì thế:

```yaml
- name: Ví dụ không an toàn cho migration chỉ chạy một lần
  hosts: webservers
  serial: 2
  tasks:
    - name: Migration có thể chạy lại trên từng batch
      ansible.builtin.command: /opt/app/migrate-once
      run_once: true
```

Đoạn trên là **ví dụ sai để giải thích lỗi**, không nên chạy thật. Với migration hoặc chuẩn bị chung chỉ được làm một lần, nên đặt nó trong **play riêng trên host/runner thích hợp**, không nằm trong play chia batch. Có thể dùng điều kiện chỉ chọn host đầu tiên của toàn play theo tài liệu, nhưng một play riêng thường dễ đánh giá và kiểm toán hơn.

### 6.3. `async` có thể tạo công việc nền ngoài nhịp chờ

Với `async` và `poll: 0`, Ansible có thể khởi động task nền rồi chuyển tiếp mà **không chờ task nền hoàn thành**. Khi đó, `throttle` chỉ giới hạn quá trình task được khởi chạy tại thời điểm điều phối, **không tự giới hạn số tiến trình đã được khởi động và vẫn còn chạy**.

Đây là rủi ro khi thao tác package manager, restart hoặc các tác vụ cần khóa độc quyền. Nếu dùng `async`, phải có cơ chế polling/status và cổng an toàn trước khi xử lý batch kế tiếp. Với `poll > 0`, Ansible vẫn chờ task async hoàn thành theo cách polling được cấu hình. Không kết hợp các tùy chọn này khi chưa hiểu hết vòng đời task.

## 7. Điều chỉnh dựa trên tải thực tế: đo cái gì?

Tối ưu bắt đầu bằng **baseline** trên môi trường có thể tái lập, không bắt đầu bằng chỉnh YAML. Một phép đo hữu ích cần ghi nhận cả hiệu năng lẫn độ an toàn:

| Vị trí | Chỉ số nên thu thập | Tín hiệu giới hạn |
| --- | --- | --- |
| Ansible controller/EE | Wall-clock time, CPU %, memory peak, số worker/process, file descriptors, context switches | CPU gần bão hòa, RAM thiếu, OOM, lỗi mở socket |
| SSH/bastion/network | Thời gian establish connection, retry, timeout, số phiên đồng thời, băng thông | SSH timeout, banner exchange chậm, gateway quá tải |
| Managed nodes | CPU, load average, memory, I/O wait, disk latency, service restarts | Tác vụ làm chậm ứng dụng hoặc đụng package lock |
| Load balancer/ứng dụng | Healthy backends, error rate, p95/p99 latency, queue length, RPS | Mất capacity, HTTP 5xx, tăng độ trễ |
| Cloud/API chung | Requests/s, throttling/429, 5xx, retry count, API latency, quota còn lại | Rate limit, backoff kéo dài, ngắt requests |
| AWX/Automation Controller | Số jobs queued/running, CPU/RAM execution nodes, job duration, artifact growth | Hàng đợi tăng, execution node không đủ tài nguyên |
| Playbook | Task có wall time lớn, phần thay đổi, failed/unreachable hosts, số retries | Tăng concurrency không cải thiện task chậm nhất |

Một phép đo chỉ có **tổng thời gian** chưa đủ. Ví dụ cấu hình A hoàn thành trong 120 giây nhưng làm tăng tỷ lệ HTTP 5xx lên 4%; cấu hình B cần 150 giây mà không ảnh hưởng dịch vụ. Nếu ngưỡng production cho phép error rate rất thấp, B có thể là lựa chọn đúng.

### 7.1. Đo tổng thời gian và thời gian từng task

Trên máy Linux/macOS, có thể đo wall-clock time bằng `time`:

```bash
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 5 playbooks/verify.yml
```

Nếu có collection `ansible.posix` và callback `ansible.posix.profile_tasks`, có thể bật profiler:

```bash
ansible-galaxy collection list ansible.posix
ansible-doc -t callback ansible.posix.profile_tasks

# Bật callback trong lần đo trên một runner được phép.
ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks \
  ansible-playbook -i inventories/staging/hosts.yml \
  -f 10 playbooks/verify.yml
```

Callback `profile_tasks` hiển thị thời gian và tổng hợp tasks tiêu tốn nhiều thời gian; nó **không tự chứng minh** vấn đề do CPU, SSH hay API. Cần kết hợp số liệu hệ thống bên ngoài. Collection `ansible.posix` không nằm trong `ansible-core` theo mặc định; phải cài đúng phiên bản nếu muốn dùng.

Để khảo sát SSH, inventory plugin và API, có thể dùng logs hoặc metrics của hệ thống quản trị tương ứng. **Không bật debug/verbosity quá cao cùng credentials production**: nhiều log có thể chứa hostname, biến hoặc dữ liệu bí mật.

### 7.2. Giữ nguyên điều kiện khi so sánh

Mỗi phép đo cần cố gắng giữ:

- **Cùng inventory và số host**: vì `--limit` thay đổi concurrency khả dụng.
- **Cùng phiên bản playbook, roles, collections, Ansible/EE**: không đồng thời đổi code và `forks`.
- **Cùng lượng công việc**: so sánh lần chạy đầu với lần không còn thay đổi (idempotent) có thể dẫn tới kết luận sai.
- **Cùng mạng, bastion, API quota và loại máy đích**: vùng cloud, đường mạng, cluster cũng ảnh hưởng.
- **Giai đoạn tải tương đương**: đo lúc ứng dụng tải thấp và lúc tải cao là hai mục tiêu khác nhau.
- **Cùng mức caching**: SSH ControlPersist, fact caching, dynamic inventory caching có thể làm lần chạy sau nhanh hơn.

Nếu không thể giữ hoàn toàn đồng nhất, ghi lại khác biệt trong báo cáo và đừng suy diễn cải thiện chỉ do một thông số.

## 8. Phương pháp thử nghiệm: tăng dần, ghi số liệu, có ngưỡng dừng

Giả sử team phải chạy kiểm tra read-only trên 100 Linux hosts, `ansible-core` và EE đã được chốt phiên bản. Mục tiêu là giảm thời gian nhưng không để SSH timeout hoặc controller thiếu RAM.

**Quy trình đề xuất:**

1. **Kiểm kê:** xác minh `--list-hosts`, SSH gateway, nhóm hosts và workload của tác vụ; loại trừ giờ peak production nếu chưa được duyệt.
2. **Baseline:** chạy với `forks: 5`, không đặt `serial`, không đặt `throttle`, thu thập ít nhất vài mẫu khi điều kiện gần tương đương.
3. **Tăng từng nấc:** thử `forks: 10`, `20`, có thể `40` trong lab nếu controller/host/API đủ khả năng; không đồng thời thay strategy.
4. **Ghi thời gian, p95 latency và lỗi:** quan sát controller, managed hosts, SSH gateway, API và ứng dụng.
5. **Xác định điểm lợi ích biên thấp hoặc rủi ro tăng:** dừng tăng `forks` khi thời gian không cải thiện rõ, lỗi gia tăng hoặc vượt các ngưỡng đã đặt.
6. **Phân đoạn task:** nếu chỉ một task/API gây tải, giữ `forks` đủ cao cho những task còn lại và đặt `throttle` riêng.
7. **Chọn `serial` theo tính sẵn sàng:** chỉ áp dụng batch nhỏ cho task thay đổi có rủi ro hoặc những hệ thống cần cửa kiểm tra mỗi đợt.
8. **Chạy lại để xác nhận:** dùng nhiều mẫu, thu thập median/p95 và so sánh kết quả trước/sau trong môi trường được kiểm soát.

### Ví dụ bảng kết quả đo giả định

Các số dưới đây **được dựng để minh họa phương pháp**, không phải benchmark thật của Ansible:

| `forks` | Thời gian tổng (giây) | CPU controller cao nhất | Lỗi SSH/API | Ghi chú |
| ---: | ---: | ---: | ---: | --- |
| 5 | 260 | 32% | 0 | Baseline |
| 10 | 170 | 54% | 0 | Tăng tốc rõ |
| 20 | 141 | 82% | 2 | Bắt đầu có lỗi |
| 40 | 162 | 97% | 7 | Tăng forks làm kết quả xấu hơn |

Nếu mục tiêu yêu cầu **0 lỗi**, `forks: 10` là điểm thử tiếp hợp lý hơn `20` hay `40` dù số liệu giả định tại mức 20 nhanh hơn. Tùy chính sách, nên bổ sung ngưỡng latency, RAM và tỷ lệ lỗi của managed service. Không chọn cấu hình production bằng một lượt chạy duy nhất.

## 9. Cách ước lượng kích thước batch khi dịch vụ đang chịu tải

Với triển khai rolling, `serial` trước tiên cần dựa trên **năng lực chịu tải còn lại**, không dựa vào khả năng CPU của Ansible controller.

Một phép ước lượng đơn giản:

```text
(N - B - F) * C >= L

N = số backend healthy trước khi triển khai
B = số backend tối đa có thể rời pool trong một batch
F = số backend dự phòng cho sự cố khác (nếu chính sách yêu cầu)
C = capacity an toàn ước lượng của mỗi backend
L = tải đỉnh cần phục vụ
```

Ví dụ một cụm có 8 backends, mỗi backend xử lý **an toàn** 200 requests/giây, tải đỉnh 1.000 requests/giây, cần dự phòng thêm 1 backend sự cố:

- Với `B=2`: còn `(8-2-1)*200 = 1.000` requests/giây, **vừa đủ** theo mô hình đơn giản.
- Với `B=3`: còn `(8-3-1)*200 = 800` requests/giây, **không đủ**.
- Với `B=1`: còn `(8-1-1)*200 = 1.200` requests/giây, có biên tốt hơn.

Đây chỉ là **mô hình sơ bộ**, chưa xét tải không đều, cache warm-up, graceful shutdown, session affinity, latency, các giới hạn database hoặc shared dependencies. Để chọn `serial` trong production, nên có capacity test và monitoring thực tế. Ngay cả khi `B=2` thỏa công thức, việc hai hosts cùng restart có thể tạo ra một cửa sổ lỗi nếu LB chưa drain hoặc health gate không đầy đủ.

**Lưu ý:** `throttle: 1` trên task restart trong batch 2 không đảm bảo hai hosts không cùng downtime; task restart có thể trả về trước khi ứng dụng đạt readiness. Nếu yêu cầu chỉ **một backend bị ảnh hưởng tại một thời điểm**, chọn `serial: 1` với các bước drain → thay đổi → readiness → rejoin trong cùng play.

## 10. Lab 1: đo tác động của `forks` và `throttle` bằng task chỉ đọc

Đây là lab tương đối an toàn nếu được thực hiện trên các Linux hosts do bạn quản lý. Tạo các file minh họa sau **trong project thực hành riêng**; bài học này không thực thi chúng.

### 10.1. Inventory mẫu

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        stage-web-01:
          ansible_host: 192.0.2.11
        stage-web-02:
          ansible_host: 192.0.2.12
        stage-web-03:
          ansible_host: 192.0.2.13
        stage-web-04:
          ansible_host: 192.0.2.14
        stage-web-05:
          ansible_host: 192.0.2.15
        stage-web-06:
          ansible_host: 192.0.2.16
        stage-web-07:
          ansible_host: 192.0.2.17
        stage-web-08:
          ansible_host: 192.0.2.18
```

Các IP `192.0.2.0/24` chỉ dùng cho tài liệu; thay bằng IP/DNS của lab thật. Cần bảo đảm SSH credential và host key đã được cấu hình an toàn; không dùng các lệnh ví dụ như bài thử tải trên hệ thống không được phép.

### 10.2. Playbook đo read-only

`playbooks/verify.yml`:

```yaml
---
- name: Lab quan sát concurrent tasks
  hosts: webservers
  gather_facts: false
  strategy: linear
  tasks:
    - name: Kiểm tra uptime trên mọi host
      ansible.builtin.command: /usr/bin/uptime
      register: uptime_result
      changed_when: false

    - name: Kiểm tra uptime nhưng chỉ tối đa 2 hosts đồng thời
      ansible.builtin.command: /usr/bin/uptime
      register: throttled_uptime
      changed_when: false
      throttle: 2

    - name: Đánh giá kết quả chứ không in toàn bộ môi trường
      ansible.builtin.assert:
        that:
          - uptime_result.rc == 0
          - throttled_uptime.rc == 0
```

Ở đây dùng cùng một lệnh chỉ đọc để học **hành vi điều phối**. Vì `uptime` thường chạy quá nhanh, chênh lệch tổng thời gian có thể khó quan sát và bị chi phối bởi SSH; muốn đo hiệu năng meaningful cần chọn workload thử nghiệm **hợp lệ** có thời gian tác vụ đo được, hoặc dùng callback timing để xem thời gian từng task.

Các lệnh so sánh:

```bash
# Kiểm tra inventory và cú pháp trước.
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify.yml --syntax-check

# Giữ nguyên inventory, code và môi trường, chỉ thay forks.
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 2 playbooks/verify.yml
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 5 playbooks/verify.yml
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 8 playbooks/verify.yml
```

Tại task thứ nhất, `forks: 8` có thể xử lý tối đa 8 hosts trong một lần. Tại task thứ hai, dù `forks: 8`, `throttle: 2` chỉ cho tối đa 2 hosts chạy task đồng thời. Với `forks: 2`, task `throttle: 2` không hạ giới hạn thêm.

Nếu muốn thấy batch rõ ràng, thêm `serial: 2` ở cấp play và chạy lại. Khi đó ở cả hai tasks, mỗi batch chỉ có tối đa 2 hosts; tác dụng bổ sung của `throttle: 2` không còn. Có thể dùng `serial: 4`, `forks: 8` và `throttle: 2` để quan sát cả ba giới hạn.

## 11. Lab 2: rolling update và health gate trong batch nhỏ

Ví dụ dưới đây minh họa vì sao tốc độ triển khai **phải bị ràng buộc bởi tính sẵn sàng của dịch vụ**, không chỉ throughput của controller.

### 11.1. Điều kiện của lab

- Nhóm `webservers` là Linux hosts staging có `catalog.service` chạy bằng systemd.
- Ứng dụng lắng nghe cổng `8080`, trả HTTP `200` tại `/ready` khi sẵn sàng.
- File cấu hình `/etc/catalog/catalog.conf` được dịch vụ đọc khi restart.
- Đã có bản backup/rollback phù hợp, quyền `become` và kiểm thử trước khi thay đổi.
- Khi áp dụng trên môi trường phục vụ traffic thật, có **quy trình drain/rejoin load balancer** và kiểm tra capacity; ví dụ đơn giản sau **không tự triển khai LB**.

Trong bài thực hành, tạo `templates/catalog.conf.j2` trong project:

```ini
# Cấu hình minh họa, chỉ dùng nếu ứng dụng lab thật sự đọc các keys này.
service_name={{ app_name }}
listen_port={{ app_port }}
log_level={{ app_log_level }}
```

File cấu hình chỉ là **mẫu giả định**, phải thay bằng định dạng hợp lệ của ứng dụng thực tế. Không áp file này lên service production nếu chưa xác định parser và quy trình rollback.

`group_vars/webservers.yml`:

```yaml
---
app_name: catalog
app_port: 8080
app_log_level: info
```

### 11.2. Playbook tuần tự hóa hoàn chỉnh một host rồi chuyển host kế tiếp

`playbooks/rollout.yml`:

```yaml
---
- name: Rolling update có kiểm tra readiness từng host
  hosts: webservers
  become: true
  gather_facts: false
  strategy: linear
  serial: 1
  any_errors_fatal: true

  pre_tasks:
    - name: Xác minh các giá trị cấu hình có trong khoảng hợp lệ
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_port | int >= 1
          - app_port | int <= 65535
          - app_log_level in ['debug', 'info', 'warning', 'error']

    - name: Kiểm tra ứng dụng trước khi thay đổi
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        method: GET
        status_code: [200]
        timeout: 4
      register: prior_health
      until: prior_health.status | default(0) == 200
      retries: 3
      delay: 2

  tasks:
    - name: Áp dụng cấu hình từ template đã review
      ansible.builtin.template:
        src: "{{ playbook_dir }}/../templates/catalog.conf.j2"
        dest: /etc/catalog/catalog.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Restart catalog

    - name: Thực thi handler trước kiểm tra readiness
      ansible.builtin.meta: flush_handlers

    - name: Kiểm tra ứng dụng Ready sau cập nhật
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        method: GET
        status_code: [200]
        timeout: 4
      register: readiness
      until: readiness.status | default(0) == 200
      retries: 12
      delay: 5

    - name: Ghi kết quả không nhạy cảm
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} qua readiness; chuyển host sau khi hoàn tất"

  handlers:
    - name: Restart catalog
      ansible.builtin.systemd_service:
        name: catalog.service
        state: restarted
```

Với `serial: 1`, host tiếp theo **chưa vào batch** cho đến khi các tasks của host trước hoàn tất. `meta: flush_handlers` buộc restart chạy **trước** health check; nếu không flush, handler có thể chạy muộn, khiến phép thử kiểm tra trạng thái cũ. Một host trả về readiness lỗi sẽ làm task thất bại, từ đó `any_errors_fatal: true` dừng những batch tiếp theo.

**Hạn chế cần nói rõ:** mẫu này chưa drain host khỏi LB, chưa tự rollback sau lỗi, chưa bảo đảm không mất traffic, và chưa xác minh trạng thái từ đường mạng bên ngoài. Trên production phải bổ sung drain → chờ kết nối cũ → thay đổi → readiness → rejoin → kiểm tra LB healthy, cùng runbook rollback. `backup: true` của module `template` chỉ tạo bản sao file cấu hình cũ; nó không tự rollback systemd service.

### 11.3. Thử chuyển `serial` từ 1 lên 2

Khi đã có số liệu capacity và hệ thống staging, có thể thử `serial: 2`. Tuy nhiên:

- Hai hosts trong batch có thể cùng cập nhật template.
- Handler restart có thể được gọi gần cùng lúc nếu `forks >= 2`.
- `throttle: 1` đặt trên handler chỉ làm cho **lệnh restart** chạy tuần tự, không bảo đảm host thứ nhất đạt readiness trước khi restart host thứ hai.
- Với `strategy: linear`, health check sau `flush_handlers` diễn ra ở mức batch; Ansible không tự xây một “serial nhỏ bên trong batch” để bảo vệ downtime.

Nếu cần **mỗi host hoàn tất restart và readiness trước khi bắt đầu host khác**, giữ `serial: 1` cho play có rủi ro. Có thể đặt một play **preflight read-only** ở trước với `forks` cao để rút ngắn thời gian kiểm tra mà không tăng số host bị ảnh hưởng bởi rollout.

## 12. Tối ưu không chỉ bằng ba con số

Một tác vụ không dùng facts nhưng vẫn để `gather_facts: true` có thể tốn nhiều thời gian và tạo thêm kết nối trên hàng trăm host. Những tối ưu sau nên được đánh giá **sau khi đã đo**:

### 12.1. Thu thập facts đúng nhu cầu

```yaml
- name: Không cần facts cho kiểm tra độc lập
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Chạy lệnh chỉ đọc
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

Nếu một task cần `ansible_facts`, đừng tắt gather rồi giả định các biến vẫn có mặt. Có thể xem `gather_subset`, `setup` có chọn lọc hoặc fact caching được quản lý phù hợp; cache có thể cũ, nên phải có TTL và quy tắc invalidation cho các quyết định quan trọng.

### 12.2. Giảm overhead SSH khi phù hợp

Kết nối SSH có thể được tối ưu bằng ControlPersist và tùy chọn `pipelining` nếu connection plugin, privilege escalation và chính sách bảo mật cho phép:

```ini
[ssh_connection]
pipelining = True
```

Theo tài liệu, pipelining có thể giảm số thao tác truyền/module qua SSH, nhưng có thể xung đột với một số thiết lập `sudo/become` như `requiretty`. Cần thử trên staging trước, không tắt host key checking hay tùy tiện mở quyền chỉ để tăng tốc.

### 12.3. Tránh thay đổi không cần thiết

Dùng các modules idempotent như `template`, `copy`, `package` và cấu hình `changed_when` hợp lý cho lệnh chỉ đọc. Nếu mọi lần chạy đều restart service hoặc cài lại package, bottleneck không nhất thiết nằm ở `forks`. Nên đo riêng tần suất `changed` và số lần reboot/restart để tìm nguyên nhân.

### 12.4. Tách các công việc có đặc tính tải khác nhau

Cùng một pipeline có thể gồm:

1. **Preflight inventory/facts/read-only:** `forks` tương đối cao, có thể không cần `serial`.
2. **Thao tác API chung:** dùng `throttle` riêng; nếu quota toàn account, thêm limiter/queue ngoài playbook.
3. **Rolling deployment:** `serial` nhỏ theo availability budget; health gate, drain/rejoin, rollback.
4. **Xác minh cuối:** có thể tăng `forks` để đọc trạng thái nhanh nếu không ảnh hưởng dịch vụ.

Đây thường hiệu quả hơn một `serial: 1` áp lên toàn bộ các bước kiểm tra không nhạy cảm hoặc một `forks: 100` áp lên mọi thao tác bất kể rủi ro.

## 13. Các tình huống cụ thể và lựa chọn ban đầu

| Tình huống | Gợi ý điều chỉnh ban đầu | Chỉ số quyết định |
| --- | --- | --- |
| Kiểm tra read-only trên nhiều Linux hosts | Bắt đầu `forks` vừa phải rồi tăng dần; không đặt `serial` nếu không cần | Tổng thời gian, SSH errors, controller CPU/RAM |
| Rolling update web ở sau LB | `serial: 1` hoặc batch nhỏ theo capacity; `linear`; health gate | Healthy backends, p95 latency, HTTP 5xx, rollback |
| API cloud giới hạn requests/s | `forks` cho task khác, `throttle` thấp ở task API, xử lý retry/backoff | HTTP 429, API quota, retry count, request latency |
| Thiết bị mạng có control plane yếu | Batch nhỏ và hạn chế commands nặng, timeout hợp lý | CLI/NETCONF/API latency, CPU thiết bị, connection failures |
| Tải file lớn đến hàng trăm hosts | Theo dõi băng thông/disk I/O; tăng `forks` từng nấc và giới hạn transfer nếu cần | NIC throughput, I/O wait, queue depth |
| AWX nhiều jobs cùng lúc | Cân đối concurrency tổng của các jobs và tài nguyên execution nodes | Running/queued jobs, CPU/RAM EE, API rate limit tổng |
| Migration database chỉ được chạy một lần | Play riêng, quyền riêng; không trông vào `run_once` trong serial | Locks, schema compatibility, thời gian migration |
| Một thao tác delegated ghi vào file chung | `throttle: 1` hoặc thiết kế tác vụ tổng hợp thực hiện một lần | Race condition, file corruption, audit |

Các con số cụ thể phải đến từ **benchmark và chính sách vận hành của tổ chức**, không phải quy tắc cứng cho mọi hệ thống.

## 14. Những ngộ nhận thường gây lỗi

| Ngộ nhận | Thực tế | Cách sửa |
| --- | --- | --- |
| “`forks: 50` làm 50 hosts cùng restart an toàn” | `forks` không có health gate hay biết capacity | Dùng `serial` và kiểm tra trạng thái/LB |
| “`serial: 10` nghĩa tối đa 10 workers” | Nếu `forks: 5`, chỉ tối đa 5 host-task workers đồng thời | Xem `min(forks, batch size)` |
| “`throttle: 20` có thể tăng tốc dù forks chỉ 5” | `throttle` chỉ **hạ giới hạn**, không vượt forks hoặc batch | Tăng `forks` nếu thực sự cần và đã đo |
| “`throttle: 1` đảm bảo chỉ 1 service downtime” | Task restart có thể trả trước khi service Ready; task nền có thể tiếp tục | Dùng `serial: 1` và health gate hoặc cơ chế điều phối chặt hơn |
| “`serial: 25%` luôn là vài host” | Số host phụ thuộc quy mô play; 100 host tương ứng 25 host | Kiểm tra `--list-hosts` và tính batch thực tế |
| “`run_once` chỉ chạy 1 lần toàn playbook” | Với `serial`, có thể chạy một lần **mỗi batch** | Đưa global task vào play riêng |
| “`delegate_to: localhost` chắc chắn tuần tự” | Nhiều host có thể gọi cùng controller/API qua nhiều forks | Dùng throttle/lock/queue |
| “`--limit` là giới hạn bảo mật credential” | Nó chỉ giới hạn host Ansible chọn; credential vẫn có scope của nó | IAM/RBAC/SSH permissions riêng |
| “`async: ... poll: 0` tuân throttle đến khi việc nền xong” | Throttle không điều phối thời gian sống toàn bộ công việc nền | Có polling/gating và giới hạn job thực |
| “`--check --diff` chứng minh cấu hình sẽ an toàn” | Check mode phụ thuộc module, không thực hiện đầy đủ side effects | Test staging thật, health checks và rollback |
| “Một lần benchmark là đủ” | Cache, tải mạng/host và lịch jobs thay đổi kết quả | Lặp nhiều lần, báo median/p95, ghi điều kiện |
| “Tăng forks lúc chậm chắc chắn có lợi” | Controller, SSH gateway hoặc API có thể bão hòa và chậm hơn | Quan sát metrics, giảm hoặc phân tách task |

### Lỗi kết nối tăng khi tăng `forks`

Nếu nhận `UNREACHABLE`, SSH timeout hoặc lỗi handshake khi tăng từ 10 lên 40 forks:

1. Ghi lại nhóm host và `ansible.cfg`, bảo đảm cùng inventory và network path.
2. Xem CPU/RAM/file descriptors của controller, giới hạn cgroup trong EE và áp lực của bastion/SSH gateway.
3. Kiểm tra số connections/s, DNS, SSH ControlPersist, giới hạn phía host và network rate limits.
4. Thử hạ `forks` và đo lại; không giải quyết bằng cách tăng `timeout` vô hạn.
5. Nếu phải chạy quy mô lớn, cân nhắc chia inventory/đợt và giới hạn số jobs chạy đồng thời.

### HTTP 429 hoặc API throttling

Nếu module cloud/API bắt đầu nhận 429:

1. Xác định quota áp dụng theo **account, token, region, endpoint hay toàn tổ chức**.
2. Giảm concurrency tại task `throttle` và tổng jobs có cùng credential/quota.
3. Dùng retry/backoff theo khuyến nghị nhà cung cấp, đọc `Retry-After` khi có hỗ trợ.
4. Tránh “retry storm” khi tất cả workers cùng retry đúng một thời điểm; dùng jitter khi có cơ chế phù hợp.
5. Theo dõi tỷ lệ thành công và thời gian hoàn thành **sau retries**, không chỉ số request ban đầu.

## 15. Quy trình an toàn trước khi thay đổi trên production

Một mẫu kiểm tra trước khi nâng `forks` hay `serial`:

```bash
# Xác nhận cấu hình và version đang có hiệu lực.
ansible --version
ansible-config dump --only-changed

# Xem tập host thật và group.
ansible-inventory -i inventories/production/hosts.yml --graph
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/rollout.yml --list-hosts

# Kiểm tra cấu trúc playbook.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/rollout.yml --syntax-check

# Nếu các modules hỗ trợ, xem trước thay đổi trên một host đã được phép.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/rollout.yml --limit prod-web-canary --check --diff
```

Đây là các **lệnh ví dụ**; inventory production, tên canary và playbook phải có thật tại tổ chức mới chạy được. `--check --diff` không đảm bảo các module đều mô phỏng được restart, health gate hoặc thay đổi API. Diff có thể tiết lộ secret; tắt diff cho task nhạy cảm và chỉ cấp quyền xem log thích hợp.

Trước khi chấp thuận thay đổi concurrency:

- Ghi nhận baseline, các metrics theo dõi và giới hạn lỗi/capacity.
- Xác minh tên host, groups, `--limit`, credentials, job concurrency và change window.
- Kiểm tra các task có `delegate_to`, `async`, `run_once`, handlers và migration.
- Xác định số lượng backend tối đa có thể rời pool và cơ chế drain/rejoin.
- Bảo đảm playbook dừng rollout khi health check thất bại, có rollback và người chịu trách nhiệm.
- Chỉ thay **một tham số mỗi lần thử** khi muốn so sánh nhân quả, lưu số liệu trước/sau.

Không tăng `forks` production chỉ vì controller CPU còn trống nếu cloud API, SSH gateway hoặc service đích đã chạm giới hạn.

## 16. Bài tập thực hành

### Bài tập 1 — Tính giới hạn trên mỗi task

Có 20 hosts, cấu hình `forks: 8`, `serial: 5` và một task có `throttle: 2`. Hãy cho biết (a) batch có bao nhiêu host, (b) task thường tối đa mấy host đồng thời, (c) task throttled tối đa mấy host đồng thời. Sau đó thay `forks: 3` và giải thích vì sao batch 5 không đồng nghĩa 5 workers.

### Bài tập 2 — So sánh ba mức `forks` trên lab

Sử dụng `verify.yml` ở mục 10, kiểm tra 8 hosts lab đã được cho phép, chạy với `-f 2`, `-f 5` và `-f 8`. Ghi wall time và một chỉ số controller CPU. Không lấy một lần chạy duy nhất để tuyên bố mức tối ưu.

### Bài tập 3 — Chứng minh `throttle` không nâng `forks`

Với `forks: 3`, không đặt `serial`, thử `throttle: 2` rồi `throttle: 10` trên task read-only. Dự đoán concurrency tối đa và đối chiếu thời gian. Giải thích tại sao `throttle: 10` không làm task chạy trên 10 host đồng thời.

### Bài tập 4 — Giới hạn batch theo capacity

Một cụm có 10 backends, mỗi backend có capacity an toàn 150 req/s, tải đỉnh 1.000 req/s và muốn giữ dự phòng 1 backend. Theo công thức `(N-B-F)*C >= L`, tìm batch lớn nhất thỏa mô hình sơ bộ. Sau đó nêu ít nhất ba lý do vì sao vẫn cần health check và load test thực tế.

### Bài tập 5 — Phân tích lỗi `run_once` với `serial`

Cho play có `serial: 3` trên 9 hosts và task migration có `run_once: true`. Hỏi task migration có nguy cơ chạy mấy lần? Thiết kế lại thành một play riêng trước play rolling và giải thích cách xác minh kết quả migration.

### Bài tập 6 — Chặn “restart nhanh hơn readiness”

Giả sử `serial: 2`, một handler `throttle: 1` restart service trong 1 giây nhưng ứng dụng cần 30 giây để Ready. Giải thích vì sao vẫn có thể có hai backend chưa sẵn sàng cùng lúc. Sửa playbook hoặc phương án điều phối để mỗi backend đạt readiness trước khi chuyển host.

### Bài tập 7 — Tối ưu có ngưỡng SLO

Dùng bảng benchmark giả định tại mục 8. Chọn một mức `forks` khi tiêu chí bắt buộc là **0 lỗi SSH/API**. Nếu thay đổi chính sách cho phép một lượng lỗi nhỏ nhưng bắt buộc error rate của ứng dụng không tăng, những metrics bổ sung nào cần đo trước khi chọn?

### Câu hỏi tự đánh giá

1. `forks`, `serial` và `throttle` khác nhau theo **phạm vi tác dụng** như thế nào?
2. Nếu `forks: 20` nhưng `serial: 1`, tăng `forks` lên 40 có tăng số host trong batch không?
3. Vì sao cần giới hạn cả job concurrency tại AWX/CI thay vì chỉ `throttle` trong playbook?
4. `strategy: free` giải quyết được vấn đề host chậm nào, và khi nào không nên dùng?
5. Vì sao phép đo chỉ có tổng thời gian mà không có lỗi/latency là không đủ?
6. Khi task `delegate_to: localhost` gọi cùng một API, có mặc định được thực hiện tuần tự không?
7. Vì sao `serial` giúp rolling deployment nhưng không tự bảo đảm zero downtime?
8. Tại sao khi dùng `--check --diff` vẫn cần thử trên staging?
9. Đâu là dấu hiệu cần giảm `forks` và đâu là dấu hiệu nên thêm `throttle` chỉ cho một task?
10. Vì sao việc cố định image/collections và inventory quan trọng khi benchmark?

## 17. Kết luận vận hành

Ba tham số phục vụ **ba mục đích khác nhau**: `forks` quản lý năng lực song song của controller, `serial` quản lý quy mô host của từng đợt, và `throttle` giảm độ đồng thời của một task/block cụ thể. Hãy dùng công thức giới hạn trên để dự đoán hoạt động, nhưng luôn kiểm chứng bằng wall time, CPU/RAM, network/API errors, khả năng phục vụ của ứng dụng và các số đo của môi trường thật.

Một quy trình hiệu quả thường **tăng concurrency của các phép kiểm tra độc lập**, **hãm các API hoặc thao tác đắt đỏ** ở đúng task và **dùng batch nhỏ, có readiness gate** cho thay đổi ảnh hưởng tính khả dụng. Mục tiêu cuối cùng không phải nhiều workers nhất, mà là **thực thi nhanh, đúng, ổn định và có thể khôi phục** trên nhiều máy.

### Tài liệu tham khảo chính thức

- [Ansible — Controlling playbook execution: strategies, forks, serial, throttle và run_once](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Configuration Settings: DEFAULT_FORKS và CALLBACKS_ENABLED](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Playbook Keywords: serial, throttle, strategy](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Error handling: any_errors_fatal, max_fail_percentage](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Delegation, concurrency và run_once](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html)
- [Ansible — SSH connection và pipelining](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html)
- [Ansible — ansible.posix.profile_tasks callback](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/profile_tasks_callback.html)
- [Ansible — Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Handlers và flush_handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
