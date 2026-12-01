# Chạy tác vụ dài bằng async, poll và async_status trong Ansible

## 1. Vì sao cần chạy bất đồng bộ?

Nhiều task Ansible hoàn thành nhanh: tạo thư mục, chép template, cài gói nhỏ hoặc bật dịch vụ. Nhưng một số thao tác có thể kéo dài nhiều phút, như cập nhật hệ thống, chạy migration cơ sở dữ liệu, tải artifact lớn, build ứng dụng hoặc tạo chỉ mục dữ liệu.

Mặc định, Ansible thực thi task trên host đích và chờ kết quả. Với tác vụ dài, việc chờ có thể khiến kết nối SSH hoặc timeout ở tầng trung gian hết hạn, hoặc khiến play bị giữ ở một task lâu hơn mong muốn.

Cơ chế **asynchronous actions** cho phép Ansible khởi chạy tác vụ trên managed host và quản lý thời gian chờ rõ ràng hơn. Ba thành phần cần hiểu:

- `async`: giới hạn thời gian tối đa cho job bất đồng bộ, tính bằng giây.
- `poll`: cách Ansible kiểm tra trạng thái job và chờ kết quả.
- `ansible.builtin.async_status`: truy vấn trạng thái hoặc kết quả của job bằng job ID (JID).

Hai cách dùng phổ biến:

1. **Chờ kết quả ngay trong task:** đặt `async` lớn hơn 0 và `poll` lớn hơn 0. Ansible khởi chạy job, định kỳ poll cho đến khi hoàn tất hoặc hết giới hạn.
2. **Khởi chạy rồi tiếp tục:** đặt `async` lớn hơn 0 và `poll: 0`. Ansible trả JID ngay, không chờ job hoàn tất; một task sau dùng `async_status` để theo dõi.

~~~mermaid
flowchart TD
    A["Task có thể kéo dài"] --> B{"Chọn poll"}
    B -->|"poll > 0"| C["Khởi chạy async job"]
    C --> D["Ansible đợi và poll định kỳ"]
    D --> E{"Job hoàn tất?"}
    E -->|"Chưa"| D
    E -->|"Có hoặc timeout"| F["Trả kết quả task"]
    B -->|"poll = 0"| G["Khởi chạy job và nhận JID"]
    G --> H["Play tiếp tục task khác"]
    H --> I["async_status với JID"]
    I --> J{"finished?"}
    J -->|"Chưa"| K["Đợi rồi poll lại"]
    K --> I
    J -->|"Rồi"| L["Đọc kết quả, xử lý lỗi"]
~~~

Async không biến mọi module thành dịch vụ nền độc lập trên control node. Ansible vẫn phải khởi chạy tiến trình trên host được quản lý và cần kết nối phù hợp để lấy trạng thái khi polling.

## 2. Hai tham số cốt lõi: async và poll

### 2.1. async: giới hạn thời gian của job

`async` khai báo số giây tối đa cho phép tác vụ chạy:

~~~yaml
- name: Chạy công việc cập nhật trong tối đa 1800 giây
  ansible.builtin.command: /usr/local/bin/update-index
  async: 1800
  poll: 10
~~~

Trong ví dụ:
- Job được phép chạy tối đa 30 phút.
- Ansible kiểm tra trạng thái khoảng mỗi 10 giây.
- Nếu job kết thúc sớm, Ansible nhận kết quả và chuyển task tiếp theo.
- Nếu thời hạn async hết trước khi job hoàn tất, job bị xem là hết thời gian theo cơ chế async của Ansible.

`async` là giới hạn của job, không phải timeout của một lần kết nối SSH. Đặt quá ngắn khiến job kết thúc trước khi hoàn tất; đặt quá dài khiến tiến trình lỗi có thể tồn tại lâu hơn dự kiến.

### 2.2. poll: cách Ansible chờ kết quả

| Giá trị | Hành vi |
|---|---|
| `poll` lớn hơn 0 | Ansible chờ và kiểm tra trạng thái định kỳ; task kết thúc khi job hoàn tất hoặc hết giới hạn |
| `poll: 0` | Khởi chạy rồi trả về ngay; play tiếp tục mà không chờ job |
| Không khai báo `poll` khi có `async` | Ansible dùng giá trị mặc định dương (thường là 10 giây) để chờ |

Poll nhỏ giúp phát hiện kết quả sớm nhưng tạo thêm lượt kiểm tra và traffic. Poll lớn làm thời gian phát hiện job hoàn tất chậm hơn. Khi cần chạy nhiều job song song hoặc xen kẽ task độc lập, `poll: 0` hữu ích hơn, nhưng người viết phải chủ động theo dõi JID.

### 2.3. Phân biệt các loại timeout

| Cấu hình | Điều khiển điều gì? |
|---|---|
| `async` của task | Thời gian tối đa job async được phép chạy |
| `poll` của task | Khoảng cách giữa các lần kiểm tra khi Ansible đang chờ |
| `retries` và `delay` | Số lần thử và thời gian giữa các lần thử trong task polling |
| Timeout của connection/SSH | Giới hạn kết nối và thao tác mạng theo cấu hình tương ứng |

Tăng `async` không tự động sửa mọi lỗi SSH, proxy hoặc firewall. Ansible vẫn cần kết nối ban đầu và cần truy vấn trạng thái nếu poll.

## 3. Cách 1: async với poll dương để chờ hoàn tất

Đây là cách đơn giản khi muốn cho phép task chạy lâu hơn nhưng playbook vẫn cần **đợi kết quả trước khi sang task kế tiếp**.

~~~yaml
---
- name: Làm mới chỉ mục tìm kiếm
  hosts: search
  become: true
  tasks:
    - name: Chạy lệnh cập nhật chỉ mục
      ansible.builtin.command: /usr/local/bin/rebuild-search-index
      async: 1800
      poll: 15
      register: rebuild_result

    - name: Hiển thị kết quả sau khi job kết thúc
      ansible.builtin.debug:
        var: rebuild_result
~~~

Task đầu được phép chạy tối đa 1800 giây. Ansible poll khoảng mỗi 15 giây và chỉ chuyển sang task debug khi có kết quả cuối cùng hoặc task thất bại/hết hạn.

`register` lưu kết quả task trong biến theo host. Khi poll dương, biến này thường chứa dữ liệu kết quả cuối cùng, gồm trạng thái và đầu ra mà module trả về. Cấu trúc chi tiết tùy module, nên hãy quan sát kết quả thực tế trong môi trường thử nghiệm.

Chọn poll dương khi task sau phụ thuộc trực tiếp vào kết quả, không cần chạy việc khác trong lúc job hoạt động và muốn playbook tuần tự, dễ đọc.

## 4. Cách 2: poll: 0 để khởi chạy rồi tiếp tục

Khi tác vụ dài có thể chạy song song với công việc khác, dùng `poll: 0`. Ansible trả về JID ngay sau khi khởi chạy.

~~~yaml
- name: Bắt đầu cập nhật chỉ mục
  ansible.builtin.command: /usr/local/bin/rebuild-search-index
  async: 1800
  poll: 0
  register: rebuild_job
~~~

Kết quả đăng ký thường có trường `ansible_job_id`. JID định danh job trên host đã khởi chạy. Hãy giữ nguyên JID và không tự tạo giá trị thay thế.

~~~yaml
- name: Bắt đầu cập nhật chỉ mục
  ansible.builtin.command: /usr/local/bin/rebuild-search-index
  async: 1800
  poll: 0
  register: rebuild_job

- name: Ghi nhận job đã bắt đầu
  ansible.builtin.debug:
    msg: "Đã gửi job cập nhật trên {{ inventory_hostname }}"

- name: Làm tác vụ độc lập trong lúc job chạy
  ansible.builtin.command: /usr/local/bin/check-local-disk
  changed_when: false
~~~

Các task sau có thể chạy khi job async chưa hoàn tất. Không đọc kết quả hoặc dùng tài nguyên mà job đang tạo cho đến khi xác nhận job đã hoàn tất.

**Quan trọng:** `poll: 0` không chờ job tự hoàn thành rồi báo lỗi trong task khởi chạy. Nó chỉ khởi chạy và trả JID. Nếu không gọi `async_status` hoặc không có cơ chế theo dõi khác, playbook có thể kết thúc trong khi job vẫn chạy.

## 5. Theo dõi job bằng async_status

Module `ansible.builtin.async_status` truy vấn trạng thái job. Nó cần JID được trả về lúc khởi chạy và phải được gọi trong ngữ cảnh host đã tạo job.

~~~yaml
- name: Khởi chạy công việc dài
  ansible.builtin.command: /usr/local/bin/rebuild-search-index
  async: 1800
  poll: 0
  register: rebuild_job

- name: Chờ job hoàn tất và lấy kết quả
  ansible.builtin.async_status:
    jid: "{{ rebuild_job.ansible_job_id }}"
  register: rebuild_status
  until: rebuild_status.finished | default(false)
  retries: 180
  delay: 10
~~~

Ý nghĩa:
- `jid` nhận job ID đã lưu trong `rebuild_job`.
- `register` giữ kết quả của lần kiểm tra.
- `until` yêu cầu Ansible thử lại cho đến khi điều kiện kết thúc đúng.
- `retries` giới hạn số lần thử.
- `delay` là khoảng chờ giữa các lần thử.

180 lần thử với delay 10 giây tạo khoảng chờ dự kiến xấp xỉ 30 phút, chưa tính thời gian mỗi lần kiểm tra. Giới hạn `async: 1800` và tổng thời gian polling cần được thiết kế nhất quán. Nếu hết retries trước khi job hoàn tất, task theo dõi thất bại; điều đó không đồng nghĩa job đã tự động bị dừng ngay lúc ấy.

### Xác minh thành công, không chỉ xác minh đã kết thúc

~~~yaml
- name: Xác nhận lệnh cập nhật kết thúc thành công
  ansible.builtin.assert:
    that:
      - rebuild_status.finished | bool
      - rebuild_status.rc | default(1) == 0
    fail_msg: "Job cập nhật chỉ mục thất bại trên {{ inventory_hostname }}"
~~~

`finished: true` cho biết job đã kết thúc, nhưng kết thúc có thể thành công hoặc thất bại. Với lệnh `command` hoặc `shell`, kiểm tra `rc` và thông tin lỗi. Với module khác, kiểm tra cấu trúc kết quả tương ứng thay vì mặc định mọi kết quả đều có `rc`.

## 6. Chạy trên nhiều host: fan-out rồi fan-in

Một kịch bản thường gặp là cập nhật dữ liệu trên nhiều máy, sau đó chỉ tiếp tục khi từng host đã hoàn tất.

~~~yaml
---
- name: Chuẩn bị dữ liệu trên nhóm worker
  hosts: workers
  gather_facts: false
  tasks:
    - name: Khởi chạy cập nhật dữ liệu nền
      ansible.builtin.command: /usr/local/bin/refresh-worker-data
      async: 2400
      poll: 0
      register: refresh_job

    - name: Thu thập trạng thái job vừa khởi chạy
      ansible.builtin.async_status:
        jid: "{{ refresh_job.ansible_job_id }}"
      register: refresh_status
      until: refresh_status.finished | default(false)
      retries: 240
      delay: 10

    - name: Kiểm tra mã thoát
      ansible.builtin.assert:
        that:
          - refresh_status.finished | bool
          - refresh_status.rc | default(1) == 0
        fail_msg: "Refresh dữ liệu thất bại trên {{ inventory_hostname }}"
~~~

Mỗi host có JID riêng. Mỗi host phải theo dõi đúng job mà chính nó khởi chạy.

Nếu muốn **khởi chạy job trên toàn bộ host trước rồi mới đợi**, hãy tách thành hai play. Play đầu chỉ khởi chạy async; play thứ hai truy vấn trạng thái. Biến register gắn với host và có thể được truy cập qua `hostvars` trong play tiếp theo của cùng lần chạy.

~~~yaml
---
- name: Khởi chạy trên tất cả worker
  hosts: workers
  gather_facts: false
  tasks:
    - name: Gửi job làm mới dữ liệu
      ansible.builtin.command: /usr/local/bin/refresh-worker-data
      async: 2400
      poll: 0
      register: refresh_job

- name: Chờ job của từng worker
  hosts: workers
  gather_facts: false
  tasks:
    - name: Theo dõi job đã khởi chạy ở play trước
      ansible.builtin.async_status:
        jid: "{{ hostvars[inventory_hostname]['refresh_job']['ansible_job_id'] }}"
      register: refresh_status
      until: refresh_status.finished | default(false)
      retries: 240
      delay: 10

    - name: Xác nhận job thành công
      ansible.builtin.assert:
        that:
          - refresh_status.finished | bool
          - refresh_status.rc | default(1) == 0
        fail_msg: "Worker {{ inventory_hostname }} refresh không thành công"
~~~

Play thứ hai phải chạy trên cùng phạm vi host; nếu một host không được chọn ở play đầu, job/JID có thể không tồn tại. Giữ nguyên phạm vi host hoặc xử lý trường hợp thiếu JID rõ ràng.

## 7. Vòng lặp, nhiều JID và giới hạn đồng thời

Khi dùng loop với task async có `poll: 0`, mỗi item khởi chạy một job và kết quả register được tổng hợp trong danh sách `results`. Mỗi phần tử thường chứa item gốc cùng JID riêng. Không dùng một JID cho tất cả item.

~~~yaml
- name: Khởi chạy các job nén độc lập
  ansible.builtin.command:
    argv:
      - /usr/bin/tar
      - -czf
      - "/var/tmp/{{ item }}.tar.gz"
      - -C
      - /srv/data
      - "{{ item }}"
  loop:
    - customers
    - orders
    - reports
  async: 3600
  poll: 0
  register: archive_jobs
~~~

Sau task, theo dõi từng JID bằng loop qua danh sách `archive_jobs.results` hoặc tách task theo từng JID bằng `include_tasks`. Khi dùng loop với `until`, cần hiểu cách Ansible đánh giá kết quả của cả task loop ở phiên bản đang chạy; kiểm tra cấu trúc `results` thực tế và xác minh từng job, không chỉ dựa vào trạng thái tổng thể.

Với nhiều JID độc lập, task file theo dõi từng JID giúp xử lý từng kết quả rõ ràng. Không tham chiếu một task file include chưa tồn tại; hãy tạo file đó trong dự án và truyền JID tương ứng.

**Giới hạn tài nguyên:** ba lệnh tar chạy cùng lúc không phải lúc nào cũng nhanh hơn chạy tuần tự. Chúng có thể tranh chấp CPU, ổ đĩa và I/O. Cần giới hạn số job đồng thời dựa trên năng lực host; giới hạn số host bằng strategy hoặc `serial` khi phù hợp.

## 8. Idempotence và tránh khởi chạy trùng job

Một rủi ro của async là **khởi chạy công việc mới mỗi lần playbook chạy**, ngay cả khi công việc trước vẫn hoạt động. Điều này có thể dẫn tới:
- Cùng một migration chạy nhiều lần.
- Hai tiến trình ghi vào cùng một file hoặc database.
- Tài nguyên CPU, RAM và I/O bị sử dụng quá mức.
- Kết quả lần chạy sau ghi đè kết quả lần trước.

Module `command` không tự bảo đảm chương trình tùy ý có tính idempotent. Trước khi chạy async, cần thiết kế điều kiện để job không bị khởi tạo trùng:
- Chương trình có khóa độc quyền hoặc cơ chế nhận biết lần chạy đang hoạt động.
- Kiểm tra trạng thái đích trước khi khởi chạy.
- Dùng marker, trạng thái database hoặc API ứng dụng khi phù hợp.
- Đặt timeout hợp lý và có cách xác định job cũ đã hoàn tất chưa.
- Không dùng `retries` trên task khởi chạy theo cách vô tình tạo nhiều tiến trình độc lập.

Ví dụ kiểm tra marker trước khi khởi chạy:

~~~yaml
- name: Kiểm tra marker hoàn thành
  ansible.builtin.stat:
    path: /var/lib/example-app/index-ready
  register: index_marker

- name: Chỉ khởi chạy rebuild khi marker chưa tồn tại
  ansible.builtin.command: /usr/local/bin/rebuild-index
  async: 1800
  poll: 0
  register: rebuild_job
  when: not index_marker.stat.exists
~~~

Đây là kiểm tra đơn giản. Với job có thể thất bại giữa chừng, marker chỉ nên được tạo sau khi xác minh thành công. Nếu nhiều lần chạy đồng thời có thể xảy ra, kiểm tra marker đơn lẻ có race condition; cần khóa ở ứng dụng hoặc hệ thống điều phối.

Với task kiểm tra không thay đổi hệ thống, dùng `changed_when: false`. Không đặt nó cho task khởi chạy công việc thực sự thay đổi dữ liệu chỉ để làm báo cáo “xanh”; điều đó làm mất tín hiệu change quan trọng.

## 9. Timeout và xử lý lỗi

Phân biệt:
- `async` giới hạn thời gian job được phép chạy.
- `retries` và `delay` giới hạn thời gian Ansible chờ điều kiện `until`.
- Connection timeout ảnh hưởng việc khởi chạy hoặc truy vấn trạng thái qua kết nối.
- Job có thể tiếp tục sau khi task polling hết retries nếu giới hạn async chưa đến và không có thao tác dừng job.

Khi polling hết retries, không giả định job đã dừng. Cần truy vấn lại JID hoặc thực hiện biện pháp dừng có chủ đích theo cơ chế của hệ thống.

Một task theo dõi có thể phát hiện:
- Job chưa kết thúc.
- Job kết thúc với mã thoát khác 0.
- JID không còn tồn tại hoặc file trạng thái không đọc được.
- Host mất kết nối khi hỏi trạng thái.
- Job bị kết thúc do thời hạn async.

Giữ JID và tên host trong log vận hành. Với tác vụ quan trọng, ghi lại phiên bản chương trình, thời điểm bắt đầu, timeout và đầu ra lỗi ở nơi được bảo vệ.

Trong play nhiều host, một host thất bại không nhất thiết làm host khác dừng ngay. Tùy `serial`, `max_fail_percentage` và strategy, Ansible có thể tiếp tục xử lý host còn lại. Nếu yêu cầu tất cả host hoàn thành trước bước tiếp theo, hãy đặt điều kiện fan-in rõ ràng và xử lý host thiếu JID hoặc thất bại.

Không dùng `ignore_errors: true` cho task async rồi tiếp tục rollout như thành công. Nếu chấp nhận lỗi một số host, phải định nghĩa tiêu chí và báo cáo các host đó tường minh.

## 10. Dọn trạng thái async sau khi hoàn tất

Trạng thái job được lưu trong thư mục async cache trên managed host (thường dưới thư mục home của tài khoản thực thi, tùy cấu hình). JID và file trạng thái cho phép `async_status` truy vấn kết quả.

Trong các phiên bản hỗ trợ, `ansible.builtin.async_status` có chế độ `cleanup` để xóa file trạng thái của job đã biết:

~~~yaml
- name: Dọn file trạng thái sau khi đã lưu kết quả
  ansible.builtin.async_status:
    jid: "{{ refresh_job.ansible_job_id }}"
    mode: cleanup
  register: cleanup_result
~~~

Chỉ cleanup **sau khi** đã đọc và ghi nhận kết quả. Cleanup xóa trạng thái theo JID; nó không phải cách dừng tiến trình đang chạy. Kiểm tra `ansible-doc ansible.builtin.async_status` theo phiên bản đang dùng vì tùy chọn hỗ trợ có thể thay đổi.

Không xóa toàn bộ thư mục async cache bằng thao tác filesystem tùy tiện khi còn job khác hoạt động; việc đó có thể khiến Ansible không thể theo dõi job đang chạy.

Quy trình hợp lý:
1. Khởi chạy và đăng ký JID.
2. Poll đến khi kết thúc.
3. Kiểm tra mã thoát và trạng thái ứng dụng.
4. Lưu log hoặc metrics cần thiết.
5. Cleanup trạng thái async nếu chính sách yêu cầu.

Nếu job thất bại, giữ đủ thông tin để điều tra trước khi dọn.

## 11. Giới hạn và lưu ý khi dùng async

| Tình huống | Lưu ý |
|---|---|
| Module không hỗ trợ async | Không phải mọi module đều hỗ trợ; kiểm tra tài liệu module |
| Check mode (`--check`) | Async task không được hỗ trợ đầy đủ trong check mode; không dùng để mô phỏng job nền |
| Playbook kết thúc khi poll bằng 0 | Job có thể vẫn tiếp tục; phải có cơ chế theo dõi |
| Control node mất kết nối | Job đã khởi chạy có thể vẫn chạy trên host; cần JID để truy vấn lại nếu có thể |
| Host reboot | Tiến trình và file trạng thái phụ thuộc hệ điều hành và cách job được khởi chạy; không giả định tự tiếp tục |
| `become` | Job chạy với ngữ cảnh user đã thiết lập; thư mục async cache và quyền truy cập có thể khác |
| Async trên nhiều host | Mỗi host có JID riêng; truy vấn đúng JID trên đúng host |
| Dùng loop | Mỗi item có thể có JID riêng; ghép kết quả đúng item |
| Handler | Không notify handler trước khi job hoàn tất nếu handler phụ thuộc kết quả |
| `serial`/strategy | Ảnh hưởng số host khởi chạy cùng lúc và thứ tự fan-out/fan-in |

Async phù hợp cho tiến trình tác vụ trên host, không thay thế hệ thống workflow bền vững như queue, scheduler hay orchestrator có lưu trạng thái lâu dài.

## 12. Bài thực hành: chạy job local rồi truy vấn JID

Bài thực hành tạo một tệp marker trong thư mục dự án trên localhost. Không cần SSH hoặc quyền root.

Tạo `async-lab.yml`:

~~~yaml
---
- name: Học async và async_status trên localhost
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    lab_dir: "{{ playbook_dir }}/async-lab"
  tasks:
    - name: Tạo thư mục lab
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: '0750'

    - name: Khởi chạy tác vụ có thời gian chạy ngắn
      ansible.builtin.command:
        argv:
          - /bin/sh
          - -c
          - "sleep 5 && printf 'completed\n' > '{{ lab_dir }}/result.txt'"
      async: 60
      poll: 0
      register: lab_job

    - name: Hiển thị JID đã nhận
      ansible.builtin.debug:
        msg: "Job ID: {{ lab_job.ansible_job_id }}"

    - name: Chờ job hoàn tất
      ansible.builtin.async_status:
        jid: "{{ lab_job.ansible_job_id }}"
      register: lab_status
      until: lab_status.finished | default(false)
      retries: 12
      delay: 2

    - name: Xác minh mã thoát
      ansible.builtin.assert:
        that:
          - lab_status.finished | bool
          - lab_status.rc | default(1) == 0
        fail_msg: "Tác vụ thực hành không hoàn tất thành công"

    - name: Đọc tệp kết quả sau khi job hoàn tất
      ansible.builtin.command:
        argv:
          - /bin/cat
          - "{{ lab_dir }}/result.txt"
      register: lab_output
      changed_when: false

    - name: Hiển thị nội dung
      ansible.builtin.debug:
        var: lab_output.stdout
~~~

Chạy trên control node Linux/WSL có Ansible:

~~~bash
ansible-playbook -i 'localhost,' -c local async-lab.yml --syntax-check
ansible-playbook -i 'localhost,' -c local async-lab.yml
~~~

Task dùng `/bin/sh`, `sleep` và `printf` nên dành cho môi trường Unix-like. Trên Windows control node hoặc managed host Windows, cần chương trình và connection/module phù hợp; không dùng nguyên lệnh Unix này.

Kết quả mong đợi:
- Task khởi chạy trả JID ngay.
- Task debug hiển thị JID.
- `async_status` poll cho tới khi `finished` đúng.
- Assert xác minh mã thoát bằng 0.
- Task đọc kết quả thấy nội dung `completed`.

Có thể thay `sleep 5` thành `sleep 20` để quan sát thời gian chờ. Nếu đặt `async: 5`, job có thể hết giới hạn trước khi lệnh hoàn tất; chỉ thử trong thư mục học tập, không áp dụng tùy tiện cho production.

## 13. Checklist thiết kế async cho production

Trước khi dùng async cho migration, backup, cập nhật hoặc build, hãy trả lời:

1. **Job có an toàn khi chạy lại không?** Nếu không, cơ chế khóa nào ngăn việc khởi chạy trùng?
2. **Giới hạn async hợp lý là bao nhiêu?** Thời gian đã đo ở môi trường đại diện và có dự phòng chưa?
3. **Cần poll đồng bộ hay poll bằng 0?** Task sau phụ thuộc kết quả hay có thể chạy độc lập?
4. **JID được giữ ở đâu?** Biến register theo host hay hệ thống điều phối được kiểm soát?
5. **Khi poll hết retries thì sao?** Có tiếp tục theo dõi, dừng rollout hoặc can thiệp job không?
6. **Thành công được xác định thế nào?** `finished` đã đủ chưa, hay phải kiểm tra `rc`, file đầu ra và health check?
7. **Có cleanup không?** Khi nào xóa trạng thái job và đã lưu log cần thiết chưa?
8. **Giới hạn đồng thời là bao nhiêu?** Bao nhiêu host/job có thể chạy cùng lúc mà không nghẽn tài nguyên?
9. **Job có bị ảnh hưởng bởi reboot, become hoặc mất kết nối không?** Cách phục hồi và truy vấn trạng thái là gì?
10. **Module có hỗ trợ async không?** Đã kiểm tra tài liệu module và phiên bản Ansible hiện dùng chưa?

Dùng `poll` dương khi cần chờ kết quả trong cùng task; dùng `poll: 0` khi cần khởi chạy rồi làm việc khác. Trong cả hai trường hợp, hãy đặt timeout hợp lý, giữ JID, xác minh kết quả, xử lý lỗi và dọn trạng thái theo quy trình rõ ràng.
