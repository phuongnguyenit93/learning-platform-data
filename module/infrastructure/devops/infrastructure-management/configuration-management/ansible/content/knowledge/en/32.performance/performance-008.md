# Đánh giá độ đúng và tải tài nguyên sau thay đổi hiệu năng

Tối ưu Ansible thường bắt đầu từ một câu hỏi: *“Vì sao playbook chạy quá lâu khi inventory có hàng chục hoặc hàng trăm máy?”* Người vận hành có thể tăng `forks`, đổi `strategy`, giảm `gather_facts`, bật SSH pipelining, dùng fact cache hoặc thực thi bất đồng bộ. Những thay đổi này có thể rút ngắn thời gian triển khai, nhưng cũng có thể làm tăng CPU/RAM trên controller, tạo nhiều kết nối SSH, gây quá tải máy đích hoặc làm sai thứ tự những task phụ thuộc nhau.

Vì vậy, **thay đổi hiệu năng chỉ thành công khi đồng thời thỏa mãn ba điều kiện**:

1. **Độ đúng (*correctness*):** trạng thái mong muốn được giữ nguyên, các tác vụ cần thiết chạy đủ, dữ liệu không sai và không phát sinh thay đổi ngoài phạm vi.
2. **Hiệu năng (*performance*):** thời gian hoàn thành và khả năng xử lý nhiều host cải thiện một cách đo được, trên phép thử công bằng.
3. **Tải tài nguyên (*resource load*):** CPU, RAM, I/O, mạng, số kết nối và tải của hệ thống đích vẫn nằm trong giới hạn được phép.

Bài thuộc chương **Hiệu năng** của lộ trình DevOps quản lý hạ tầng bằng Ansible. Nội dung kết nối inventory, kết nối SSH, playbook, module, biến, roles, collections, Vault và cách kiểm tra thay đổi trước khi chạy với một quy trình **đo trước → tối ưu một biến → chạy lại → kiểm chứng trạng thái và tải → quyết định giữ hoặc quay lui**.

## 1. Vì sao chạy nhanh hơn chưa chắc tốt hơn?

Giả sử hai cách chạy cùng playbook:

- **A — Baseline:** `forks=2`, hoàn thành trên toàn bộ host trong thời gian dài hơn.
- **B — Candidate:** `forks=8`, hoàn thành nhanh hơn khi thử trong lab.

Nếu B làm một số host `unreachable`, tăng bộ nhớ khiến execution environment bị OOM, hoặc cùng lúc restart tất cả service làm ứng dụng gián đoạn, thì tối ưu này **không đạt** dù thời gian thực thi của một lượt thấp hơn. Cần phân biệt **thời gian job Ansible kết thúc** với **thời gian hệ thống phục hồi trạng thái khỏe mạnh và ổn định**.

Một nguyên tắc hữu ích:

> Đánh giá tốc độ trên **cùng phạm vi công việc hợp lệ** và chỉ công nhận cải thiện khi **độ đúng không suy giảm**, **tỷ lệ hoàn thành không giảm** và **tải đỉnh vẫn nằm trong ngân sách tài nguyên**.

Đừng tối ưu chỉ vì recap ghi `changed=0`: một task bị bỏ qua, một host không nằm trong `--limit` hoặc một module không quản lý đủ thuộc tính cũng có thể khiến lượt chạy trông “nhẹ” hơn mà không thực hiện đầy đủ công việc.

### Ba dạng rủi ro sau tối ưu

| Dạng | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Sai hành vi** | Đổi `strategy: linear` sang `free` khiến task phụ thuộc trạng thái toàn cụm chạy không đúng thời điểm. | Cấu hình không đồng nhất hoặc service lỗi dù task riêng lẻ thành công. |
| **Sai độ phủ** | Giảm thời gian bằng cách bỏ `gather_facts` nhưng logic chọn package phụ thuộc `ansible_facts['os_family']`. | Thiếu dữ liệu hoặc cấu hình sai trên một nhóm OS. |
| **Quá tải** | Tăng `forks` quá cao làm controller hết RAM, SSH server đạt giới hạn kết nối hoặc API bị rate-limit. | Timeout, retry, latency tăng, có thể còn chậm hơn baseline. |

## 2. Xác định chính xác thay đổi đang đo

Các tham số thường được tối ưu có phạm vi khác nhau:

| Thay đổi | Mục đích | Rủi ro cần đánh giá |
| --- | --- | --- |
| Tăng `forks` (mặc định phổ biến là 5) | Nhiều host được xử lý đồng thời hơn. | CPU/RAM, file descriptors, SSH, API và tải đích tăng đột biến. |
| Dùng `strategy: free` thay `linear` | Host hoàn thành task sớm được tiếp tục mà không chờ các host chậm ở cùng task. | Các bước phối hợp nhiều host không còn rào đồng bộ theo từng task. |
| Thay `serial` | Giới hạn số host trong một đợt rollout. | Một batch lớn hơn có thể làm giảm năng lực phục vụ của cả cụm. |
| Dùng `throttle` | Giảm số tác vụ đồng thời cho một task/block nặng hoặc API bị giới hạn. | Chạy chậm hơn có chủ đích nhưng giảm tải đỉnh; không tăng được song song vượt `forks`/`serial`. |
| `gather_facts: false` | Bỏ việc thu thập facts không cần thiết. | Task Jinja2/role dùng facts có thể lỗi hoặc dùng dữ liệu không đầy đủ. |
| Fact caching | Tránh lặp lại một số lần lấy facts. | Dữ liệu cũ (stale) hoặc cache chia sẻ không đúng quyền/môi trường. |
| SSH pipelining | Giảm thao tác truyền module khi connection plugin hỗ trợ. | Tương tác với `become`/`requiretty`, policy SSH và cấu hình kết nối. |
| Thay vòng lặp/task bằng module phù hợp | Giảm overhead hoặc số lượt gọi SSH. | Phải bảo đảm cùng ngữ nghĩa và idempotency, không chỉ cùng output console. |
| `async` / `poll` | Điều phối tác vụ lâu hoặc cho phép tiếp tục công việc khác. | Tác vụ có thể chưa hoàn tất khi bước phụ thuộc bắt đầu; cần xử lý kết quả và giới hạn concurrency. |

**Không thay đồng thời năm thứ rồi so thời gian trước/sau.** Khi kết quả sai, sẽ không biết nguyên nhân. Hãy chọn **một biến có chủ đích** cho một vòng thử, cố định playbook, inventory, dữ liệu, phiên bản Ansible/collections và đặc tính máy lab.

## 3. Thiết kế phép đo có thể so sánh

Một benchmark cần định nghĩa rõ **đơn vị công việc** (*workload*), **điều kiện thử** và **cửa sổ đo**.

### 3.1. Cố định các yếu tố

Ghi vào phiếu thử:

- Git commit của playbook, roles, templates và source of truth.
- Phiên bản `ansible-core`, collection, Python, OS/EE image digest.
- Inventory và số host **thực sự được nhắm đến**; phân bố host theo nhóm/OS/vị trí mạng.
- Credential và kiểu kết nối (SSH, WinRM, `network_cli`), cấu hình `become`.
- Cùng input `group_vars`, `host_vars`, Vault ID và `--extra-vars`.
- Trạng thái ban đầu của host: máy chưa hội tụ, đã hội tụ hoặc bị sửa có chủ đích.
- Số lần lặp, thời gian thử và mức tải nền trên controller/target.
- Các tham số thay đổi: `forks`, `strategy`, `serial`, `throttle`, cache hoặc pipelining.

Không so một lượt **first run cần tạo tài nguyên** với một lượt **đã idempotent** rồi kết luận tham số sau nhanh hơn. Hai lượt đó làm việc khác nhau. Nếu đo đường triển khai thay đổi, hãy tạo lại cùng snapshot/trạng thái ban đầu trước mỗi lần. Nếu đo overhead của lượt chạy không có thay đổi, trước hết phải bảo đảm tất cả host đã hội tụ.

### 3.2. Chỉ số cần thu

| Nhóm | Chỉ số | Vì sao cần? |
| --- | --- | --- |
| **Thời gian** | Wall-clock time của job; thời gian từng task/batch. | Thể hiện trải nghiệm vận hành và điểm nghẽn. |
| **Độ phân tán** | p50/p95 của thời gian qua nhiều lượt. | Tránh kết luận từ một lần chạy may mắn. |
| **Thông lượng** | Host được xử lý thành công / phút với workload cố định. | So tốc độ khi inventory nhiều host. |
| **Độ đúng** | Số host pass verify / tổng host yêu cầu. | Chống “nhanh vì bỏ sót”. |
| **Độ tin cậy** | `failed`, `unreachable`, retry/timeout, task bị skip ngoài ý muốn. | Phát hiện lỗi khi tăng song song. |
| **Idempotency** | Task thay đổi không cần thiết ở lượt chạy sau. | Phát hiện vòng hội tụ không ổn định. |
| **Controller** | CPU, RSS/peak memory, process, file descriptors, I/O. | Phát hiện nghẽn do fork và plugin. |
| **Kết nối** | Kết nối SSH đồng thời, số phiên mới, lỗi handshake. | Kiểm soát tải mạng và thiết bị đầu cuối. |
| **Managed nodes** | CPU, memory, load average, disk I/O, latency service. | Bảo đảm automation không làm tổn hại host. |
| **Dịch vụ/phụ thuộc** | HTTP error rate, latency, queue lag, API rate-limit, DB connections. | Đo tác động nghiệp vụ của workload. |

**Tổng số host dự kiến** là mẫu số cần giữ cố định. Không chỉ dựa trên recap của các host đã chạy; đối chiếu với `--list-hosts`, inventory và host bị loại bởi `--limit` hoặc điều kiện. Một host unreachable là **chưa kiểm chứng trạng thái**, không phải pass.

## 4. Thực hành: so `forks=2` với `forks=8`

Bài thực hành dùng các máy **Linux lab** có SSH và Python, mỗi máy cho phép người dùng test ghi vào `/tmp`. Mục tiêu là xác minh tất cả host có một banner cố định; thay đổi hiệu năng duy nhất là số `forks` trên controller. Không restart service, không sửa firewall, không cần credential production.

> Các host và địa chỉ ở ví dụ là tên minh họa. Chỉ chạy sau khi có **ít nhất tám host lab được cấp quyền**, phù hợp với việc thử song song. Nếu chỉ có hai host, tăng `forks` từ 2 lên 8 không thể tạo tám phiên thực thi hữu ích.

### 4.1. Cấu trúc

```text
ansible-performance-lab/
├── inventory.ini
├── prepare.yml
├── run.yml
└── verify.yml
```

**`inventory.ini`**:

```ini
[lab]
lab01.example.invalid ansible_user=automation
lab02.example.invalid ansible_user=automation
lab03.example.invalid ansible_user=automation
lab04.example.invalid ansible_user=automation
lab05.example.invalid ansible_user=automation
lab06.example.invalid ansible_user=automation
lab07.example.invalid ansible_user=automation
lab08.example.invalid ansible_user=automation
```

Những hostname này **không phải máy có thể kết nối mặc định**. Hãy thay bằng tám host thử nghiệm thật; kiểm tra kết nối và quyền trước khi đo.

### 4.2. Chuẩn bị trạng thái giống nhau

**`prepare.yml`**:

```yaml
---
- name: Hội tụ banner để mọi host có cùng trạng thái
  hosts: lab
  gather_facts: false
  serial: 1

  tasks:
    - name: Tạo file banner cố định trong lab
      ansible.builtin.copy:
        dest: /tmp/ansible-perf-banner.txt
        content: "Managed by Ansible performance lab\n"
        mode: "0644"
```

Chạy một lần để chuẩn bị, sau đó xác minh. `serial: 1` ở **prepare** chỉ là cách thay đổi từng host an toàn, **không nằm trong playbook dùng để đo**. Mục tiêu phép đo tiếp theo là kiểm tra tốc độ quản lý trạng thái **đã hội tụ**.

### 4.3. Workload dùng cho phép đo

**`run.yml`**:

```yaml
---
- name: Kiểm tra và hội tụ banner trên toàn bộ host lab
  hosts: lab
  gather_facts: false

  tasks:
    - name: Duy trì nội dung và quyền file banner
      ansible.builtin.copy:
        dest: /tmp/ansible-perf-banner.txt
        content: "Managed by Ansible performance lab\n"
        mode: "0644"
      register: banner_converge

    - name: Báo liệu host còn cần thay đổi hay không
      ansible.builtin.debug:
        msg: "banner_changed={{ banner_converge.changed | bool }}"
```

Không đặt `serial` hoặc `throttle` trong workload vì hai cơ chế này có thể giới hạn concurrency, che tác dụng của `-f`. Giữ mặc định `strategy: linear` cho cả hai phép đo. Chỉ thay **`-f 2` / `-f 8`**.

### 4.4. Playbook xác minh độc lập trạng thái thực

**`verify.yml`**:

```yaml
---
- name: Kiểm chứng trạng thái banner sau thay đổi hiệu năng
  hosts: lab
  gather_facts: false

  tasks:
    - name: Đọc metadata của banner
      ansible.builtin.stat:
        path: /tmp/ansible-perf-banner.txt
      register: banner_stat

    - name: Kiểm tra file đúng loại và mode
      ansible.builtin.assert:
        that:
          - banner_stat.stat.exists | default(false)
          - banner_stat.stat.isreg | default(false)
          - banner_stat.stat.mode | default('') == '0644'
        fail_msg: "File thiếu, không phải regular file hoặc sai mode"

    - name: Đọc nội dung thực tế từ host
      ansible.builtin.slurp:
        src: /tmp/ansible-perf-banner.txt
      register: banner_actual

    - name: Đối chiếu banner với hợp đồng nghiệm thu cố định
      ansible.builtin.assert:
        that:
          - (banner_actual.content | b64decode) == 'Managed by Ansible performance lab\n'
        fail_msg: "Nội dung trên host không khớp yêu cầu"

    - name: Dự báo việc tái hội tụ mà không sửa host
      ansible.builtin.copy:
        dest: /tmp/ansible-perf-banner.txt
        content: "Managed by Ansible performance lab\n"
        mode: "0644"
      check_mode: true
      register: banner_predicted

    - name: Xác nhận không còn thay đổi cần thiết
      ansible.builtin.assert:
        that:
          - not banner_predicted.changed
        fail_msg: "Banner chưa hội tụ hoặc vừa bị tác nhân khác sửa"
```

`verify.yml` dùng `stat`, `slurp` và `assert` để xác minh **trạng thái thật trên host**, chứ không chỉ tin vào recap. Bước `copy` có `check_mode: true` kiểm tra việc chạy lại có cần thay đổi không. Vì nội dung banner là công khai, ví dụ này không cần xử lý secret; với task nhạy cảm, **không dùng `slurp` rồi in nội dung vào job log**.

### 4.5. Chạy kiểm tra ban đầu

```bash
# Kiểm tra syntax và danh sách host; thay hostname bằng lab thật
ansible-playbook -i inventory.ini prepare.yml --syntax-check
ansible-playbook -i inventory.ini run.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml --syntax-check
ansible-playbook -i inventory.ini run.yml --list-hosts

# Kiểm tra SSH và Python trên toàn bộ host
ansible -i inventory.ini lab -m ansible.builtin.ping

# Hội tụ trạng thái, rồi kiểm tra độc lập
ansible-playbook -i inventory.ini prepare.yml
ansible-playbook -i inventory.ini verify.yml
```

Nếu một host không kết nối được hoặc verify fail, **dừng đo và sửa điều kiện lab**. Đừng loại host bị lỗi khỏi chỉ số sau thử nghiệm rồi so với baseline đủ tám host.

### 4.6. Đo thời gian hai phương án

Trên **Linux control node** có GNU `/usr/bin/time`:

```bash
# Baseline: 2 fork, workload đã hội tụ
/usr/bin/time -v \
  ansible-playbook -i inventory.ini run.yml -f 2

# Sau đó kiểm chứng tất cả host
ansible-playbook -i inventory.ini verify.yml

# Candidate: 8 fork, chính xác cùng workload và inventory
/usr/bin/time -v \
  ansible-playbook -i inventory.ini run.yml -f 8

# Kiểm chứng lại mọi host
ansible-playbook -i inventory.ini verify.yml
```

Khi muốn lập báo cáo, chạy **nhiều lượt độc lập** cho mỗi phương án và ghi `Elapsed (wall clock) time`, `Maximum resident set size` cùng số `failed`/`unreachable`/`changed`. GNU `time -v` cung cấp thông tin cho process được đo, nhưng số RSS cao nhất của process chính **không nhất thiết là tổng bộ nhớ cực đại của tất cả child forks**. Cần quan sát thêm **toàn bộ process tree hoặc cgroup/container** để đánh giá đỉnh RAM của job.

**Phương pháp đo công bằng:** lặp A và B xen kẽ hoặc đổi thứ tự thử qua các vòng để hạn chế ảnh hưởng của cache, network warm-up và tải nền. Không đo song song A với B trên cùng host lab vì chúng sẽ tranh tài nguyên. Đặt số lần lặp đủ để thấy độ phân tán; không kết luận từ duy nhất một số wall-clock time.

**Ý nghĩa của kết quả:** vì file đã hội tụ, `changed=0` được kỳ vọng ở task `copy` trên toàn bộ host. Đây là phép đo overhead của việc kiểm tra cấu hình đã đúng. Nếu cần kiểm thử hiệu năng **triển khai có thay đổi thật**, phải dùng cùng trạng thái đầu vào chưa hội tụ trước mỗi lần, ví dụ VM snapshot riêng; không lấy lượt A tạo file rồi lượt B chỉ kiểm tra file làm phép so.

## 5. Quan sát tải tài nguyên trên controller và managed nodes

`/usr/bin/time -v` chỉ là một góc nhìn. Muốn trả lời “tối ưu có làm quá tải không?”, cần theo dõi ít nhất controller, các managed nodes và hệ thống phụ thuộc như SSH/API.

### 5.1. Trên controller hoặc execution environment

Ví dụ công cụ trên Linux (có thể cần cài `sysstat`):

```bash
# Theo dõi CPU, bộ nhớ và runnable/blocked tasks theo thời gian
vmstat 1

# Theo dõi toàn bộ process; giới hạn output hoặc lọc theo PID khi cần
pidstat -rud -p ALL 1

# Theo dõi I/O theo block device, nếu có sysstat
iostat -xz 1

# Quan sát tài nguyên process Ansible và các tiến trình con
ps -eo pid,ppid,%cpu,%mem,rss,cmd
```

Chạy các lệnh giám sát trên **phiên terminal khác** trong lúc benchmark đang thực thi. Các lệnh này minh họa khả năng quan sát, không phải lời khuyên chạy không kiểm soát trên production; `ps ... cmd` có thể hiển thị tham số command-line có chứa thông tin nhạy cảm.

Cần phân biệt:

- **CPU trung bình:** có thể thấp dù từng thời điểm CPU bão hòa.
- **RSS của từng process:** không cộng máy móc thành memory thực dùng vì các tiến trình có thể dùng chung trang bộ nhớ; khi job chạy trong container, xem thêm **cgroup/container memory** và OOM events.
- **Load average:** không đồng nhất với phần trăm CPU; phải đọc cùng số core và I/O wait.
- **I/O wait/disk queue:** có thể cho thấy phần tạo/tải artifact hoặc callback logging làm nghẽn storage.
- **File descriptors:** tăng cùng kết nối SSH và số process; thiếu FD có thể khiến kết nối thất bại.

Với AWX/Automation Controller, tài nguyên có thể chia giữa **controller service, execution node, container EE và network path**. Chỉ đọc CPU của một Pod không thể đại diện cho toàn bộ job; cần xem quota, memory limit, CPU throttling và trạng thái OOM của đúng execution container.

### 5.2. Trên managed nodes

Một tăng `forks` có thể tạo **burst** hoạt động trên nhiều máy cùng lúc. Theo dõi:

- CPU %, memory available, swap và OOM kills.
- I/O, filesystem latency, disk free, tốc độ ghi log.
- Số session SSH đang mở, khả năng chấp nhận kết nối mới, lỗi từ `sshd`.
- Thời gian xử lý service health-check, HTTP p95 latency, error rate.
- Tải database, rate limit API, số connection tới backend dùng chung.

**Không chỉ đo tài nguyên tại một máy “nhanh”.** Host yếu hơn hoặc ở mạng xa có thể trở thành nút nghẽn khi tăng concurrency. Với một nhóm 100 host, ghi nhận ít nhất các đại diện theo cấu hình CPU/RAM, vùng mạng và vai trò workload; để xác minh đúng phải kiểm tra trạng thái tất cả host bị tác động.

Ví dụ khi có dịch vụ HTTP, có thể chạy bài test chỉ đọc từ hệ thống giám sát hoặc health-check trước/sau. `ansible.builtin.uri` không hỗ trợ check mode đầy đủ, nên không dùng `--check` làm thay thế cho truy vấn trạng thái chạy thật. Nếu cần HTTP GET theo định kỳ, hãy thiết kế tác vụ riêng không thay đổi trạng thái và xử lý timeout, TLS, retry và kết quả an toàn.

### 5.3. Tải mạng và giới hạn dịch vụ chung

Với nhiều SSH fork, các host cùng mở phiên tới một bastion hoặc SSH gateway có thể làm nghẽn gateway dù controller không quá tải. Với API rate-limited, tăng song song có thể tạo HTTP 429, retry và tổng thời gian dài hơn. Với task triển khai package, nhiều máy tải dependency từ cùng mirror/registry có thể tạo nghẽn băng thông.

Nếu giới hạn nằm ở API hoặc nguồn tải dùng chung, **giảm song song tại task nặng** bằng `throttle` có thể cho kết quả tổng thể tốt hơn tăng `forks` vô điều kiện.

## 6. Hiểu chính xác `forks`, `serial` và `throttle`

Ba cấu hình này thường bị nhầm là cùng một kiểu giới hạn.

### `forks`: số worker tối đa của Ansible

Ví dụ:

```bash
ansible-playbook -i inventory.ini run.yml -f 8
```

`-f 8` cho phép Ansible dùng tối đa tám fork để thực thi trên các host theo cơ chế strategy hiện hành. Không bảo đảm luôn có tám host hoạt động đồng thời: còn phụ thuộc số host, tình trạng host, dạng task, strategy, `serial`, `throttle` và tài nguyên sẵn có.

### `serial`: chia đợt host cho cả play

```yaml
- name: Cập nhật dịch vụ theo từng batch hai host
  hosts: app
  serial: 2

  tasks:
    - name: Đặt placeholder cho ví dụ rollout
      ansible.builtin.debug:
        msg: "Thực thi trên {{ inventory_hostname }}"
```

`serial: 2` khiến Ansible xử lý hai host trong một batch, hoàn thành play cho batch trước khi chuyển sang batch tiếp. Điều này phù hợp rolling deployment, không phải “tối ưu tốc độ” đơn thuần; tác dụng chính là **kiểm soát độ rộng ảnh hưởng**. Nếu `serial: 2` đang dùng, tăng `forks` từ 8 lên 50 thường không mang lại khả năng xử lý đồng thời trên 50 host cho play đó.

### `throttle`: giới hạn riêng task hoặc block

```yaml
- name: Chạy thao tác nặng trên các host ứng dụng
  hosts: app
  gather_facts: false

  tasks:
    - name: Gọi tác vụ nặng đã được phê duyệt
      ansible.builtin.command:
        argv:
          - /usr/local/bin/safe-approved-operation
      throttle: 2
      changed_when: false
```

Đây là **cấu trúc minh họa**. `safe-approved-operation` không phải lệnh Ansible/OS có sẵn; phải thay bằng thao tác đã được phép và khai báo `changed_when` đúng với hành vi thật. `throttle: 2` giới hạn số worker cho task, hữu ích khi API/backend không chịu được số yêu cầu lớn. `throttle` chỉ có tác dụng hạn chế **dưới giới hạn đang có**; nó không tăng được số worker vượt `forks` hay số host trong batch `serial`.

### Quy tắc đánh giá

| Khi đo | Phải ghi lại |
| --- | --- |
| Tăng forks | Giá trị `-f`, số host, strategy, `serial`, `throttle`, CPU/RAM/SSH peak. |
| Điều chỉnh serial | Batch size, thời gian hoàn thành, health/lượng traffic còn phục vụ. |
| Thêm throttle | Task nào bị giới hạn, API 429/timeout, throughput và tải peak trước/sau. |

**Không bỏ `serial` hoặc `throttle` của các task production chỉ để có thời gian benchmark đẹp hơn** nếu đó là cơ chế bảo vệ availability hoặc API quota.

## 7. Đổi strategy hoặc bỏ gather_facts: kiểm tra độ đúng trước

### `linear` và `free` khác nhau về thứ tự

**`linear`** mặc định chờ các host trong batch hoàn thành task hiện tại trước khi tiến sang task tiếp theo. **`free`** cho phép mỗi host tiếp tục những task sau khi xong task trước đó, không phải chờ host chậm tại từng ranh giới task.

```yaml
- name: Tác vụ không phụ thuộc trạng thái liên host
  hosts: lab
  strategy: free
  gather_facts: false

  tasks:
    - name: Đọc metadata file cục bộ của host
      ansible.builtin.stat:
        path: /etc/motd
      register: motd_metadata

    - name: Hiển thị host đã đọc metadata
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} -> {{ motd_metadata.stat.exists | default(false) }}"
```

`free` có thể giảm thời gian chờ khi các host có tốc độ khác nhau, nhưng **không thể coi nó an toàn cho mọi playbook**. Nếu task 2 cần bảo đảm task 1 đã hoàn thành trên **mọi host**, đổi sang `free` có thể phá giả định. Những mẫu như `run_once`, `delegate_to`, `hostvars`, thao tác lên shared state hoặc điều phối rolling traffic cần xem lại theo semantics của strategy cụ thể.

**Bài kiểm chứng sau đổi strategy:** không chỉ xác nhận mỗi host có file đúng, mà còn kiểm tra các bất biến **toàn cụm** như giới hạn số node bị restart cùng lúc, thứ tự migration trước rollout, kết quả load balancer và trạng thái database. Các bất biến này có thể không được phát hiện bằng `stat` trên từng host.

### Tắt gather_facts chỉ khi thật sự không cần

Ví dụ **dễ bị lỗi**:

```yaml
- name: Cấu hình phụ thuộc hệ điều hành
  hosts: lab
  gather_facts: false

  tasks:
    - name: Hiển thị họ hệ điều hành
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

Nếu không có facts từ nguồn khác/cache hợp lệ, truy cập `ansible_facts['os_family']` sẽ thất bại. Không sửa bằng cách xóa task kiểm tra nếu task tiếp theo vẫn cần phân biệt OS. Những lựa chọn hợp lý:

- Giữ `gather_facts: true` ở những play cần nhiều facts.
- Gọi `ansible.builtin.setup` với `gather_subset` thích hợp để chỉ lấy dữ liệu cần thiết.
- Dùng fact cache với TTL/chính sách làm mới rõ ràng, và đánh giá nguy cơ stale.
- Thiết kế các biến rõ từ inventory khi chúng thật sự là dữ liệu cấu hình, không phải trạng thái thực cần quan sát.

**Đo giảm thời gian lấy facts không đủ** để chứng minh role còn đúng. Test trên nhiều OS, interface, hostname và trạng thái khác nhau; xác nhận các nhánh `when` vẫn chọn task cần thiết.

## 8. Pipelining, SSH persistence và giới hạn quyền

**Ansible pipelining** có thể giảm số thao tác mạng khi thực thi module qua connection plugin có hỗ trợ, nên thường được đưa vào danh sách tối ưu:

```ini
[connection]
pipelining = True
```

Tuy nhiên, pipelining có thể tương tác với **privilege escalation**, đặc biệt môi trường `sudo` có `requiretty`. Không tự sửa `sudoers` hay mở rộng quyền để bật pipelining chỉ nhằm chạy nhanh hơn; cần thử trên host lab, hiểu chính sách SSH/`become` và có approval thích hợp. Một số connection plugin không hỗ trợ pipelining hoặc có cách hoạt động riêng.

SSH connection persistence và `ControlPersist` có thể giảm overhead mở nhiều kết nối nhưng làm tăng nhu cầu quản lý socket, thời gian giữ kết nối, session trên bastion và khả năng stale connection. Nếu bật những thay đổi này, đo **số phiên SSH thực**, timeout, lỗi handshake và quyền access, không chỉ wall-clock time.

Đối với thiết bị mạng, `network_cli`, `httpapi` và `netconf` có cơ chế kết nối/timeout riêng. Tối ưu Linux qua OpenSSH không tự suy ra tối ưu router/switch; cần tham khảo tài liệu platform và đo hiệu quả thực trên thiết bị lab.

## 9. Độ đúng: tập kiểm chứng phải đi xa hơn exit code

Một lần `ansible-playbook` thành công có thể vẫn để sót lỗi về cấu hình, tính ổn định hoặc bảo mật. Bài test sau thay đổi hiệu năng nên bao gồm:

### 9.1. Trước khi chạy: kiểm tra phạm vi và cú pháp

```bash
ansible-playbook -i inventory.ini run.yml --syntax-check
ansible-playbook -i inventory.ini run.yml --list-hosts
ansible-inventory -i inventory.ini --graph
```

Đây là bước **preflight**, chưa có bằng chứng trạng thái trên host. Đặc biệt, `--list-hosts` không kiểm tra kết nối hay quyền.

### 9.2. Sau khi chạy: kiểm tra hậu điều kiện

- Nội dung, mode, owner và checksum của file trong phạm vi quản lý, nếu chúng là yêu cầu.
- Version package/service thật; `state: present` không chứng minh version cụ thể.
- Service health, TCP/HTTP endpoint, error rate và chức năng nghiệp vụ quan trọng.
- Sự hiện diện của mọi host, bao gồm host chậm/khác OS hoặc đang khó kết nối.
- Không có task bị bỏ qua ngoài ý muốn do `when`/tags/strategy và facts chưa có.
- Các bất biến liên host, ví dụ không có quá nhiều node cùng rời load balancer.

### 9.3. Kiểm tra idempotency

Sau khi trạng thái đã hội tụ, chạy lại cùng input và xác minh không còn thay đổi **không cần thiết**. Đừng dùng `changed_when: false` để “làm đẹp” benchmark; nó có thể che thay đổi thật mà không sửa nguyên nhân. Một task được phép thay đổi chủ đích ở mỗi lần chạy cần có lý do và phép đo riêng.

### 9.4. Kiểm tra rollback và sự cố

Với thay đổi `forks`/strategy/serial` ảnh hưởng rollout, phải thử đường dừng và khôi phục trong lab hoặc staging: một host bị mất kết nối, API chậm/rate-limited, task nặng thất bại, health check không đạt. Không để logic `ignore_errors` che lỗi chỉ vì muốn job kết thúc nhanh. Thay đổi hướng chạy có thể ảnh hưởng thời điểm handlers, notifications và các bước phục hồi; cần kiểm thử những luồng thực sự sử dụng trong production.

## 10. Đọc kết quả: tốc độ tăng nhưng tải có đạt không?

Ví dụ **số liệu giả lập để minh họa cách kết luận**, không phải kết quả đã đo từ hệ thống thật:

| Chỉ số | Baseline A | Candidate B | Diễn giải |
| --- | ---: | ---: | --- |
| Số host mục tiêu | 80 | 80 | Cùng phạm vi. |
| Host verify pass | 80 | 79 | **Candidate sai độ phủ/độ đúng.** |
| p50 wall time | 140 giây | 94 giây | B nhanh hơn. |
| p95 wall time | 156 giây | 130 giây | B có độ biến động đáng kể. |
| RAM peak của EE | 620 MiB | 1.480 MiB | Cần so với container memory limit. |
| SSH timeout/unreachable | 0 | 1 | Candidate tăng rủi ro vận hành. |
| HTTP error rate đỉnh khi rollout | 0,2% | 4,5% | Candidate có thể gây gián đoạn dịch vụ. |

**Quyết định:** không chấp nhận candidate B chỉ vì p50 giảm. B thất bại ít nhất một điều kiện đúng trạng thái (79/80 host pass) và làm tăng lỗi dịch vụ. Nên điều tra nguyên nhân, giảm concurrency hoặc dùng `throttle`/`serial` để giới hạn tác động rồi chạy lại toàn bộ quy trình đánh giá.

Ví dụ khác: nếu B giữ **100% host pass**, không có retry/timeout, idempotency đạt và mức RAM/CPU/latency đều trong ngân sách, thì thời gian giảm mới là **cải thiện có thể cân nhắc áp dụng**. Không tự gán ngưỡng “chấp nhận được” cho tất cả hệ thống; SLO, thời gian bảo trì và ngân sách resource phải do nhóm chịu trách nhiệm xác nhận.

### Công thức phân tích đơn giản

Thời gian tiết kiệm tương đối:

\[
\text{Time reduction (\%)} =
\frac{T_{\text{baseline}}-T_{\text{candidate}}}{T_{\text{baseline}}}
\times 100
\]

Throughput:

\[
\text{Throughput} =
\frac{\text{Số host hoàn tất và được verify}}
{\text{Tổng thời gian đo}}
\]

Chỉ tính host **được verify thành công**, không tính host chưa chạy hoặc bị skip. Khi workload khác nhau hoặc target có số task khác nhau, so throughput thuần theo host có thể gây hiểu lầm; lúc đó phải chuẩn hóa đơn vị công việc hoặc phân nhóm benchmark.

Về p95, nên có đủ số lần lặp để phép phân vị có ý nghĩa. Với chỉ 2–3 lượt, báo toàn bộ quan sát hoặc median đơn giản, **không suy diễn p95 là ước lượng ổn định**.

## 11. Thiết kế cổng chấp nhận thay đổi hiệu năng

Một thay đổi nên đi qua các bước rõ ràng:

```mermaid
flowchart TD
    A["Baseline: khóa Git, inventory, EE, dữ liệu"] --> B["Đo nhiều lượt + tài nguyên + hậu điều kiện"]
    B --> C["Tối ưu một biến: forks/strategy/..."]
    C --> D["Chạy candidate trong cùng điều kiện"]
    D --> E{"Độ đúng và phạm vi<br/>100% theo tiêu chí?"}
    E -->|Không| X["Reject / rollback thay đổi tối ưu"]
    E -->|Có| F{"Tải peak, lỗi, latency<br/>trong ngân sách?"}
    F -->|Không| X
    F -->|Có| G{"Cải thiện có ý nghĩa<br/>và đủ số lượt đo?"}
    G -->|Không| H["Điều tra / tiếp tục thử nghiệm"]
    G -->|Có| I["Review & canary ở staging"]
    I --> J["Giám sát production, giữ đường quay về baseline"]
```

Một biểu mẫu quyết định hữu ích:

| Điều kiện | Tiêu chí cần ghi trước khi đo | Quyết định nếu không đạt |
| --- | --- | --- |
| Độ phủ | Toàn bộ host dự kiến đã được kiểm tra. | Không chấp nhận. |
| Correctness | Tất cả hậu điều kiện bắt buộc pass. | Không chấp nhận. |
| Reliability | Không tăng lỗi/timeout ngoài ngân sách được phê duyệt. | Không chấp nhận hoặc điều tra. |
| Idempotency | Không phát sinh thay đổi ngoài thiết kế ở lượt sau. | Điều tra trước rollout. |
| Controller peak load | CPU/RAM/FD nằm dưới giới hạn theo chính sách. | Giảm concurrency hoặc mở rộng capacity có đánh giá. |
| Managed node / shared service | Không làm suy giảm health/SLO vượt ngưỡng. | Dừng thử nghiệm hoặc rollback. |
| Speed gain | Cải thiện qua nhiều lượt, đủ để bù độ phức tạp. | Có thể giữ baseline. |
| Khả năng phục hồi | Đã thử dừng/rollback tham số và rollout theo batch. | Chưa sẵn sàng triển khai rộng. |

**Không được coi các ngưỡng mẫu là chính sách mặc định của Ansible.** Ví dụ quy tắc “0 host unreachable” có thể bắt buộc cho deploy production, nhưng một bài audit dài trên môi trường không ổn định có thể có SLO và cách xử lý khác. Điều phải làm là **đặt tiêu chí trước khi biết candidate chạy nhanh hơn hay chậm hơn**.

## 12. Tự động hóa đánh giá trong CI/CD hoặc Controller

Một pipeline kiểm tra thay đổi hiệu năng có thể chia làm hai đường:

### Đường nhanh cho pull request

1. Syntax/lint: playbook và role vẫn hợp lệ.
2. Unit/verify nhỏ: biến, cấu hình Jinja2 và output mô phỏng không đổi.
3. Lab functional test: hội tụ, verify và idempotency.
4. Kiểm tra thời gian tương đối với baseline trên lab ổn định nếu dữ liệu đủ tin cậy.

### Đường rộng cho nightly hoặc trước release

1. Benchmark nhiều lượt trên inventory lab đại diện.
2. Bổ sung nhiều OS, SSH latency, kiểu host yếu/mạnh, và một số failure case.
3. Thu CPU/RAM/I/O/network/SSH từ controller, EE và target.
4. Kiểm tra tác động của concurrency lên API/backends, SLO của dịch vụ.
5. Xác nhận ngưỡng chấp nhận, review và lên phương án canary/rollback.

Trong AWX/Automation Controller, hãy ghi đúng **job template, project revision, inventory, credential scope và EE image digest**. Nếu job A dùng image/collection khác B, bạn không còn thay một biến duy nhất. Có thể dùng job event/task duration, telemetry và logs đã loại secret để quan sát, nhưng cần lưu thời điểm đầu/cuối theo cùng phương pháp giữa các ô.

**Không dựa duy nhất vào exit code `ansible-playbook`.** Job có thể thành công khi `changed>0`, khi task chưa kiểm tra đầy đủ hoặc khi một điều kiện nghiệp vụ không được đưa vào playbook. Kết hợp structured reports và verify hậu điều kiện để quyết định.

### Bảo vệ secret trong benchmark

Benchmark thường tạo nhiều log hơn vận hành thường ngày. Giữ các biện pháp bảo mật như `no_log: true` và `diff: false` với task chứa credential, không bật `-vvv`/`ANSIBLE_DEBUG` trên production chỉ để profiling, không đưa Vault password vào command line hoặc tên artifact. Giữ tài liệu báo cáo ở dạng tổng hợp, không in toàn bộ `hostvars` hoặc result của task nhạy cảm.

Khi dùng fact cache, profile callback hoặc plugin bổ sung, kiểm tra quyền và chính sách retention của dữ liệu đo. Tối ưu hiệu năng không được đánh đổi bằng rò rỉ bí mật hoặc nới lỏng IAM.

## 13. Những sai lầm khi kết luận hiệu năng

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| So lần A phải cài package với lần B chỉ `ok`. | Workload khác nhau. | Chuẩn hóa trạng thái ban đầu trước mỗi lượt. |
| Báo “nhanh hơn” khi đã giảm `--limit`. | Bỏ bớt host không phải tối ưu. | So đủ cùng tập host và số task cần chạy. |
| Chỉ đọc wall-clock time. | Không biết tài nguyên nào bị quá tải hoặc tác động SLO. | Đo CPU/RAM/SSH/I/O và dịch vụ đích. |
| Chỉ đo CPU của controller. | Có thể nghẽn managed nodes, bastion, API hoặc registry. | Quan sát toàn đường thực thi. |
| Chỉ dùng recap `failed=0`. | Không chứng minh đúng file, quyền, service, dữ liệu. | Kiểm chứng hậu điều kiện độc lập. |
| Tăng `forks` mà quên `serial`/`throttle`. | Concurrency thực không tăng như dự định. | Ghi đầy đủ ba tham số và strategy. |
| Đổi `strategy: free` với task có phối hợp toàn cụm. | Mất đồng bộ giữa các host. | Test bất biến liên host và thứ tự phụ thuộc. |
| Bỏ facts để giảm thời gian nhưng vẫn dùng facts trong `when`. | Có thể bỏ sai task hoặc lỗi undefined. | Xác định nhu cầu facts và kiểm thử nhiều OS. |
| Dùng `--check` thay chạy thật. | Module có thể skip và không tạo trạng thái phụ thuộc. | Chạy thật trên lab rồi verify. |
| Bật pipelining bất chấp policy `sudo`. | Có thể lỗi become hoặc vi phạm chính sách. | Thử trên lab, review quyền, không nới lỏng tùy tiện. |
| Đọc p95 từ hai lượt đo. | Mẫu quá nhỏ, không đáng tin. | Lặp nhiều lượt; mô tả độ bất định. |
| Bỏ qua OOM vì job đã kết thúc. | Container EE có thể bị giới hạn/throttled hoặc tác vụ khác bị ảnh hưởng. | Đo cgroup và hệ thống dùng chung. |

## 14. Checklist nghiệm thu sau một thay đổi hiệu năng

- [ ] Xác định chính xác **một thay đổi** đang tối ưu: forks, strategy, serial, throttle, facts, cache hoặc pipelining.
- [ ] Giữ cùng Git revision, inventory, variables, Ansible/collections/EE và credential scope giữa baseline/candidate.
- [ ] Đã kiểm tra `--syntax-check`, `--list-hosts` và số host được nhắm đến.
- [ ] Định nghĩa workload là **converged run** hay **change-applying run**, không trộn hai loại.
- [ ] Chạy nhiều lượt, đổi thứ tự đo và ghi lại tải nền.
- [ ] Đo wall time/task duration, tỷ lệ hoàn thành và độ phân tán thời gian.
- [ ] Đo CPU/RAM/process/FD của controller hoặc EE, không chỉ một process cha.
- [ ] Đo SSH/network/API, tình trạng managed nodes và dịch vụ phụ thuộc.
- [ ] Không tăng lỗi timeout, `failed`/`unreachable` hay task bị skip ngoài thiết kế.
- [ ] Mọi host được kiểm chứng đạt đúng hậu điều kiện; không chỉ rely vào recap.
- [ ] Chạy lại để đánh giá idempotency và khả năng hội tụ.
- [ ] Khi đổi strategy/serial/throttle, kiểm tra bất biến toàn cụm và availability.
- [ ] Khi tắt gather_facts hoặc bật cache, thử trên những OS/host cần dữ liệu đó.
- [ ] Khi bật pipelining/SSH optimizations, xác minh `become` và connection policies.
- [ ] Log, callback, telemetry và report không làm lộ secret từ Vault hoặc inventory.
- [ ] Đã đặt tiêu chí GO/HOLD/REJECT, có kế hoạch quay về cấu hình baseline.
- [ ] Kết quả benchmark và chính sách quyết định được lưu đủ để so sánh ở lần tối ưu tiếp theo.

**Kết luận:** đánh giá hiệu năng Ansible không chỉ là tìm lệnh `-f` lớn nhất hay strategy nhanh nhất. Một cải thiện đáng giữ phải **làm cùng công việc đúng hơn hoặc nhanh hơn mà không tăng rủi ro vận hành**. Khi nhóm DevOps đo được trạng thái thực trên mọi host, idempotency, độ ổn định và chi phí tài nguyên trên toàn đường thực thi, họ mới có cơ sở để đưa thay đổi từ lab sang staging rồi production một cách nhất quán.

### Tài liệu tham khảo chính thức

- [Ansible — Strategies, forks, serial, throttle và điều khiển playbook](https://docs.ansible.com/projects/ansible/latest/playbooks_strategies.html)
- [Ansible — Configuration settings: DEFAULT_FORKS, ANSIBLE_PIPELINING, gathering và cache](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbooks_checkmode.html)
- [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html)
- [Ansible — Fact caching and gathering](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
