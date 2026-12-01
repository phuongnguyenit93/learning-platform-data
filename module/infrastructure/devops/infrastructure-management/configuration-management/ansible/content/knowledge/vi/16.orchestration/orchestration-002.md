# Giới hạn thực thi theo lô bằng serial

## Mục tiêu bài học

Khi triển khai cấu hình hoặc phiên bản ứng dụng lên một cụm máy, chạy tất cả host cùng lúc có thể làm gián đoạn dịch vụ diện rộng. Một playbook cập nhật 30 web server đồng thời có thể khiến quá nhiều máy rời khỏi load balancer, làm cạn kết nối tới database hoặc khiến phiên bản mới gặp lỗi trên toàn cụm trước khi đội vận hành kịp dừng.

Ansible cung cấp từ khóa **`serial`** ở cấp play để chia các host đã được chọn thành những **batch (lô)** và lần lượt thực thi play trên từng lô. Sau khi hoàn thành một batch, Ansible chuyển sang batch tiếp theo nếu play chưa bị dừng bởi lỗi hoặc điều kiện điều phối.

Bài học thuộc chương **Điều phối** của module Ansible, tập trung vào triển khai theo lô nhằm kiểm soát phạm vi ảnh hưởng trong quá trình tự động hóa cấu hình hạ tầng. Sau bài học, bạn có thể:

- Giải thích cách `serial` chia danh sách host thành batch và chọn kích thước batch bằng số nguyên, phần trăm hoặc danh sách kích thước.
- Dự đoán host nào thuộc `ansible_play_batch`, phân biệt batch hiện tại với `ansible_play_hosts_all`.
- Phân biệt `serial`, `forks`, `throttle` và `--limit`.
- Thiết kế rollout có drain, cập nhật, validate, handler, health check và bước dừng khi batch không đạt.
- Đánh giá tác động của `max_fail_percentage`, `any_errors_fatal`, `run_once`, `rescue` và `meta: end_batch`.
- Thử nghiệm logic batch trong môi trường localhost trước khi áp dụng lên cụm thật.

## 1. Vì sao cần chia batch?

Giả sử cụm web có 12 máy sau load balancer. Mỗi lần cập nhật cần đưa một máy ra khỏi nhận traffic, cài cấu hình mới, reload dịch vụ và kiểm tra sức khỏe trước khi đưa máy trở lại.

Nếu cập nhật đồng thời cả 12 host, load balancer có thể không còn máy phục vụ. Triển khai theo từng batch giúp chỉ một nhóm nhỏ rời khỏi phục vụ cùng lúc, trong khi các host còn lại tiếp tục phục vụ.

Sơ đồ triển khai với `serial: 2`:

```text
Danh sách host được chọn:  web01 web02 web03 web04 web05 web06

Batch 1: [web01, web02]
       | drain -> update -> validate -> reload -> health check
       | hoàn tất batch
       v
Batch 2: [web03, web04]
       | drain -> update -> validate -> reload -> health check
       | hoàn tất batch
       v
Batch 3: [web05, web06]
       | drain -> update -> validate -> reload -> health check
       v
Play hoàn tất
```

Với `serial: 2`, Ansible lấy tối đa hai host trong mỗi batch. Các task của play được thực thi theo chiến lược đã chọn trên batch hiện tại; khi batch kết thúc, handler được xử lý theo vòng đời play/batch rồi Ansible mới tiến tới batch kế tiếp.

**Serial không phải cơ chế tự động triển khai an toàn.** Nó chỉ điều khiển kích thước nhóm host đang được xử lý. Bạn vẫn cần viết các bước drain, validate, health check, phục hồi và tiêu chí dừng. Nếu task cập nhật thành công nhưng health check không đạt, Ansible không tự khôi phục phiên bản trước.

### Những điều serial kiểm soát

| Câu hỏi | Cơ chế |
| --- | --- |
| Chọn những host nào? | Inventory, `hosts:`, host pattern và `--limit` |
| Chia thành các nhóm theo thứ tự nào? | `serial` và `order` |
| Bao nhiêu host có thể được xử lý đồng thời trong batch? | `forks`, cùng các giới hạn khác |
| Một task được chạy đồng thời trên tối đa bao nhiêu host? | `throttle` |
| Khi lỗi thì dừng play hay tiếp tục? | `any_errors_fatal`, `max_fail_percentage`, xử lý lỗi và strategy |
| Sau khi cấu hình thay đổi thì reload ở đâu? | `notify`, handler và `meta: flush_handlers` |

## 2. Cấu hình serial bằng số nguyên

Dạng đơn giản nhất:

```yaml
---
- name: Triển khai web theo từng nhóm hai máy
  hosts: web
  serial: 2
  gather_facts: false

  tasks:
    - name: Hiển thị batch hiện tại
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}; batch={{ ansible_play_batch }}"
```

Nếu inventory có sáu host và không bị giới hạn thêm, Ansible chia thành ba batch, mỗi batch tối đa hai host.

| Batch | Host |
| --- | --- |
| 1 | web01, web02 |
| 2 | web03, web04 |
| 3 | web05, web06 |

Nếu số host không chia hết cho kích thước batch, batch cuối chứa số host còn lại. Ví dụ 7 host với `serial: 3` tạo batch 3, 3 và 1.

`serial: 1` là cách triển khai từng máy một (canary/one-at-a-time). Nó hữu ích khi cần quan sát kết quả trước khi đụng tới máy kế tiếp, nhưng tổng thời gian chạy sẽ dài hơn và không thay thế health check.

### Serial bằng phần trăm

Có thể biểu diễn batch theo tỷ lệ phần trăm số host được chọn:

```yaml
- name: Triển khai tối đa một phần tư cụm mỗi batch
  hosts: web
  serial: "25%"
  gather_facts: false

  tasks:
    - name: In số host trong batch
      ansible.builtin.debug:
        msg: "{{ ansible_play_batch | length }} host trong batch"
```

Giả sử có 12 host, `25%` tương ứng 3 host mỗi batch. Kích thước thực tế được tính theo số host của play và được làm tròn theo quy tắc của Ansible, có bảo đảm batch không rỗng. Khi tính kế hoạch production, nên kiểm tra với đúng số host thực tế bằng `--list-hosts` và một lần chạy lab.

Chuỗi phần trăm phải được đặt trong dấu nháy để YAML không hiểu sai. Ví dụ `serial: "20%"`.

## 3. Kết hợp danh sách kích thước batch

`serial` có thể là một danh sách số nguyên và/hoặc chuỗi phần trăm. Cách này cho phép rollout thận trọng ở giai đoạn đầu rồi mở rộng dần:

```yaml
---
- name: Canary rồi tăng kích thước rollout
  hosts: web
  serial:
    - 1
    - 5
    - "20%"
  gather_facts: false

  tasks:
    - name: Báo cáo quy mô batch
      ansible.builtin.debug:
        msg: >-
          Host={{ inventory_hostname }},
          batch={{ ansible_play_batch | length }},
          all={{ ansible_play_hosts_all | length }}
```

Ý nghĩa:

1. Batch đầu tiên tối đa 1 host.
2. Batch kế tiếp tối đa 5 host.
3. Các batch tiếp theo dùng 20% số host được chọn cho mỗi lô, cho tới khi xử lý hết danh sách.

Nếu không còn đủ host cho kích thước tiếp theo, batch cuối có số host còn lại. Nếu danh sách `serial` đã dùng hết nhưng vẫn còn host, Ansible tiếp tục dùng kích thước cuối cùng cho các batch sau.

Ví dụ với 18 host, minh họa kích thước có thể là 1, 5, rồi 20% của 18 cho các batch tiếp theo (số host còn lại được chia theo quy tắc phần trăm). Khi cần biết chính xác từng batch, hãy thử với inventory cụ thể vì danh sách host, giới hạn và quy tắc làm tròn ảnh hưởng kết quả.

### Khi nào dùng từng dạng?

| Dạng | Phù hợp |
| --- | --- |
| `serial: 1` | Thay đổi rủi ro cao, cần canary từng máy |
| `serial: 2` hoặc `3` | Cụm nhỏ, muốn giới hạn số host rời phục vụ |
| `serial: "10%"` | Quy mô cụm lớn, rollout theo tỷ lệ |
| `serial: [1, 5, "20%"]` | Mở đầu rất thận trọng rồi tăng dần |
| `serial: 100%` | Một batch bao trùm toàn bộ host được chọn, tương tự không chia nhỏ |

Không chọn batch chỉ dựa trên số lượng host. Hãy dựa vào dung lượng phục vụ còn lại, giới hạn kết nối, khả năng chịu lỗi, thời gian health check và mức độ rủi ro của thay đổi.

## 4. Phân biệt ansible_play_batch và ansible_play_hosts_all

Khi play có `serial`, các magic variables sau giúp quan sát phạm vi:

| Biến | Ý nghĩa |
| --- | --- |
| `ansible_play_batch` | Danh sách host đang hoạt động trong batch hiện tại |
| `ansible_play_hosts` | Danh sách host hiện còn hoạt động trong play, có thể thay đổi khi host bị lỗi/được loại |
| `ansible_play_hosts_all` | Toàn bộ host ban đầu được chọn cho play, không chỉ batch hiện tại |
| `inventory_hostname` | Host hiện tại đang thực thi task |

Ví dụ:

```yaml
- name: Quan sát phạm vi khi có serial
  hosts: web
  serial: 2
  gather_facts: false

  tasks:
    - name: In host và batch
      ansible.builtin.debug:
        msg:
          - "Current host: {{ inventory_hostname }}"
          - "Current batch: {{ ansible_play_batch }}"
          - "All selected hosts: {{ ansible_play_hosts_all }}"
```

`ansible_play_batch` hữu ích để kiểm tra batch hiện tại hoặc tạo thông báo vận hành. Tuy nhiên, đừng dùng nó như cách duy nhất để xác định trạng thái service hay số máy khỏe. Host có thể đã bị đánh dấu failed và không còn nằm trong danh sách hoạt động, trong khi hệ thống bên ngoài vẫn cần xác minh.

### Inventory order và thứ tự batch

Ansible mặc định xử lý host theo thứ tự inventory sau khi áp dụng pattern/limit. Có thể chọn thứ tự bằng keyword `order`:

```yaml
- name: Chọn thứ tự host trước khi chia batch
  hosts: web
  order: sorted
  serial: 2
  gather_facts: false

  tasks:
    - ansible.builtin.debug:
        msg: "{{ inventory_hostname }} thuộc {{ ansible_play_batch }}"
```

Một số giá trị thường gặp của `order`:

- `inventory`: thứ tự từ inventory (mặc định).
- `sorted`: sắp xếp theo tên host.
- `reverse_sorted`: sắp xếp tên theo chiều ngược lại.
- `shuffle`: xáo trộn thứ tự host.

Chỉ dùng `shuffle` khi thứ tự ngẫu nhiên phù hợp với mục tiêu; nếu cần canary là máy cụ thể, hãy xác định rõ host pattern/limit hoặc dữ liệu inventory để host canary được chọn trước. Không dựa vào tên host tình cờ đứng đầu danh sách.

## 5. Serial khác forks, throttle và limit

Đây là điểm rất dễ nhầm.

- `serial` xác định **bao nhiêu host thuộc một batch rollout**.
- `forks` xác định **số worker tối đa** Ansible có thể dùng đồng thời trong một lượt chạy.
- `throttle` giới hạn **mức đồng thời của một task cụ thể**.
- `--limit` giảm **tập host được chọn** cho lượt chạy.

Ví dụ playbook chọn 20 web host với `serial: 5`, CLI dùng `--forks 10`, nhưng một task có `throttle: 2`. Trong batch có 5 host, Ansible có thể xử lý tối đa 5 host theo serial, nhưng task bị throttle chỉ chạy trên tối đa 2 host cùng lúc; tổng mức song song còn chịu giới hạn forks và strategy.

| Cấu hình | Tác động trong ví dụ |
| --- | --- |
| 20 host được chọn | Phạm vi tổng của play |
| `serial: 5` | Mỗi batch tối đa 5 host |
| `--forks 10` | Tối đa 10 worker, nhưng batch chỉ có 5 host |
| `throttle: 2` trên một task | Task đó tối đa 2 host đồng thời |
| `--limit web01,web02` | Chỉ còn hai host được chọn; serial áp dụng trên tập đã giới hạn |

Sơ đồ:

```text
Inventory + hosts pattern + --limit
              |
              v
      Tập host được chọn
              |
              | serial
              v
        Batch hiện tại
              |
              | strategy / forks
              v
      Các task được điều phối
              |
              | throttle (nếu task có)
              v
     Số host thực thi task đồng thời
```

Ví dụ cụ thể:

```yaml
---
- name: Điều phối theo batch và giới hạn task
  hosts: web
  serial: 5
  gather_facts: false

  tasks:
    - name: Task kiểm tra API có concurrency thấp
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200
      throttle: 2
```

`throttle: 2` không chia batch và cũng không giới hạn tổng host sẽ được xử lý; nó chỉ giới hạn task gắn keyword đó. Ngược lại, `serial: 5` áp dụng cho toàn bộ play.

**Chọn đúng công cụ:** nếu chỉ muốn triển khai một máy, dùng `--limit`; nếu muốn lần lượt cập nhật từng nhóm, dùng `serial`; nếu chỉ muốn giảm concurrency của một API task, dùng `throttle`; nếu muốn tăng/giảm worker chung, dùng `forks`.

## 6. Handler được xử lý theo batch

Handler thường chạy ở cuối play. Khi có `serial`, Ansible xử lý handler đã được notify trong batch hiện tại trước khi chuyển sang batch kế tiếp. Đây là đặc điểm quan trọng cho rolling update: nếu file cấu hình thay đổi và handler reload dịch vụ được notify, batch có thể hoàn tất reload trước khi host của batch sau bắt đầu.

```yaml
---
- name: Cập nhật cấu hình theo batch
  hosts: web
  serial: 2
  become: true

  tasks:
    - name: Cập nhật cấu hình của web service
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        owner: root
        group: root
        mode: "0644"
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Luồng:

1. Batch hiện tại xử lý task template trên các host thuộc batch.
2. Host có file thay đổi notify handler reload.
3. Khi batch tới thời điểm flush handler, handler được thực thi trên host đã notify.
4. Sau khi batch kết thúc, Ansible chuyển sang batch tiếp theo nếu play tiếp tục.

Nếu task sau khi notify thất bại trên một host, handler có thể bị bỏ qua theo hành vi mặc định cho host failed. Có thể bật `force_handlers: true` nếu muốn cố chạy handler đã notify, nhưng phải hiểu giới hạn unreachable và rủi ro reload sau lỗi. Chủ đề handler/force handler cần được đánh giá riêng trong thiết kế.

### Flush handler sớm trong batch

Có thể gọi `meta: flush_handlers` khi cần reload ngay trước một bước kiểm tra:

```yaml
tasks:
  - name: Cập nhật config
    ansible.builtin.template:
      src: templates/web.conf.j2
      dest: /etc/example/web.conf
    notify: Reload web

  - name: Chạy các handler đang chờ
    ansible.builtin.meta: flush_handlers

  - name: Health check sau reload
    ansible.builtin.uri:
      url: http://127.0.0.1/health
      status_code: 200
```

Flush chỉ xử lý handler đã notify tại thời điểm đó. Nó không tạo handler mới nếu file không đổi và không tự rollback nếu health check thất bại. Khi dùng với serial, thiết kế vị trí flush để mỗi batch kiểm tra được trạng thái của chính batch đó trước khi tiến xa hơn.

## 7. Xử lý lỗi với max_fail_percentage

Từ khóa `max_fail_percentage` đặt ngưỡng tỷ lệ host thất bại trước khi Ansible dừng play. Khi dùng cùng `serial`, ngưỡng được đánh giá theo batch đang xử lý.

```yaml
---
- name: Dừng rollout khi lỗi vượt ngưỡng batch
  hosts: web
  serial: 5
  max_fail_percentage: 20
  gather_facts: false

  tasks:
    - name: Kiểm tra điều kiện trước triển khai
      ansible.builtin.command: /usr/local/bin/check-prerequisites
      changed_when: false
```

Với batch 5 host và ngưỡng 20%, cần lưu ý quy tắc là tỷ lệ lỗi phải **vượt quá** ngưỡng thì play mới dừng vì max fail. Nếu muốn dừng khi có một lỗi trong batch 5, chọn ngưỡng phù hợp (ví dụ 0%) và kiểm tra hành vi với phiên bản/chiến lược thực tế.

Bảng minh họa với `serial: 5`:

| Host lỗi trong batch | Tỷ lệ lỗi | Nếu `max_fail_percentage: 20` |
| ---: | ---: | --- |
| 0 | 0% | Tiếp tục |
| 1 | 20% | Không vượt ngưỡng |
| 2 | 40% | Vượt ngưỡng, dừng play |
| 3 | 60% | Vượt ngưỡng, dừng play |

Phải tính theo **batch size thực tế**. Nếu batch cuối chỉ có 2 host, một lỗi tương đương 50%; cùng một ngưỡng sẽ cho kết quả khác batch đủ 5 host.

Không coi `max_fail_percentage` là health check. Nó dựa trên host/task failure theo cơ chế Ansible, không tự đánh giá số request lỗi, latency hoặc khả năng phục vụ của ứng dụng.

## 8. any_errors_fatal và dừng trên lỗi

`any_errors_fatal: true` yêu cầu Ansible dừng play rộng hơn khi có lỗi chưa xử lý xảy ra. Khi kết hợp với serial, lỗi trong batch hiện tại có thể khiến play dừng sau khi hoàn tất task gây lỗi trên các host thuộc batch theo chiến lược hiện hành; Ansible không tiếp tục các batch sau.

```yaml
---
- name: Dừng toàn bộ rollout nếu task quan trọng lỗi
  hosts: web
  serial: 2
  any_errors_fatal: true
  gather_facts: false

  tasks:
    - name: Kiểm tra điều kiện bắt buộc
      ansible.builtin.command: /usr/local/bin/check-prerequisites
      changed_when: false

    - name: Cập nhật cấu hình
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
      notify: Reload web

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

So sánh:

| Cơ chế | Mục đích |
| --- | --- |
| Mặc định | Host lỗi bị loại khỏi phần còn lại của play; các host khác có thể tiếp tục |
| `max_fail_percentage` | Dừng nếu tỷ lệ host thất bại vượt ngưỡng trong batch |
| `any_errors_fatal` | Dừng play rộng hơn khi có lỗi chưa xử lý |
| `ignore_errors` | Bỏ qua lỗi task thông thường để tiếp tục; không phải chiến lược rollout |
| `block/rescue` | Bắt lỗi và xử lý trong nhánh rescue; trạng thái lỗi được coi là đã xử lý nếu rescue thành công |

Chọn chính sách dựa trên yêu cầu: nếu bất kỳ lỗi nào trong rollout có thể gây không nhất quán, `any_errors_fatal` có thể phù hợp. Nếu cụm chịu được một tỷ lệ lỗi nhỏ và có quy trình phục hồi, có thể cân nhắc `max_fail_percentage`. Cả hai đều không tự rollback những host đã cập nhật thành công.

## 9. run_once và serial: một điểm dễ bất ngờ

`run_once: true` không mặc nhiên có nghĩa “chỉ một lần cho toàn bộ play bất kể serial”. Khi play có nhiều batch, task run_once được thực hiện một lần **cho mỗi batch** theo cơ chế Ansible. Điều này có thể gây side effect lặp lại ngoài dự kiến nếu task tạo release marker, gọi migration toàn cụm hoặc thay đổi một tài nguyên dùng chung.

Ví dụ:

```yaml
- name: Minh họa run_once với serial
  hosts: web
  serial: 2
  gather_facts: false

  tasks:
    - name: Báo cáo một lần trên mỗi batch
      ansible.builtin.debug:
        msg: "Batch đầu mối: {{ inventory_hostname }}; batch={{ ansible_play_batch }}"
      run_once: true
```

Nếu mục tiêu thực sự là chạy **một lần cho toàn bộ lượt triển khai**, hãy thiết kế tách riêng một play điều phối không có serial, hoặc dùng điều kiện/biến điều phối rõ ràng. Ví dụ có thể chạy migration trước một play rolling update, kiểm tra migration hoàn tất rồi mới bắt đầu play có serial.

```yaml
---
- name: Thực hiện bước chuẩn bị dùng chung một lần
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  tasks:
    - name: Mô phỏng chuẩn bị release
      ansible.builtin.debug:
        msg: "Chuẩn bị release một lần trước rolling update"

- name: Cập nhật web theo batch
  hosts: web
  serial: 2
  tasks:
    - name: Cập nhật từng host
      ansible.builtin.debug:
        msg: "Update {{ inventory_hostname }}"
```

Đây là cấu trúc minh họa. Nếu bước dùng chung cần truy cập tài nguyên bên ngoài, hãy đảm bảo nó có cơ chế lock/idempotence và xử lý lỗi riêng. Không dùng `run_once` cho database migration một cách tùy tiện khi play có serial.

## 10. end_batch và điều khiển batch hiện tại

Trong những phiên bản Ansible hỗ trợ, meta action `end_batch` cho phép kết thúc batch hiện tại mà không nhất thiết kết thúc toàn bộ play. Đây là cơ chế điều khiển nâng cao; phải kiểm tra phiên bản `ansible-core` và tài liệu `ansible.builtin.meta` đang dùng.

Ví dụ ý tưởng:

```yaml
- name: Dừng batch hiện tại nếu hệ thống không đủ điều kiện
  ansible.builtin.command: /usr/local/bin/check-cluster-capacity
  register: capacity_check
  changed_when: false
  failed_when: false

- name: Kết thúc batch hiện tại nếu capacity không đạt
  ansible.builtin.meta: end_batch
  when: capacity_check.rc != 0
```

`end_batch` bỏ các task còn lại của batch hiện tại và chuyển điều phối sang batch kế tiếp theo semantics của meta action. Nó **không tự đánh dấu batch là thành công về mặt nghiệp vụ**, không rollback thay đổi đã thực hiện trước đó và không thay cho `any_errors_fatal`. Cần thiết kế rõ việc batch tiếp theo có nên tiếp tục hay không; nếu điều kiện không đạt mang tính toàn cụm, dùng cơ chế dừng phù hợp thay vì chỉ end batch.

Nếu cần một batch không làm gì thêm vì một điều kiện cụ thể, dùng `end_batch` theo phiên bản hỗ trợ và ghi log rõ lý do để người vận hành hiểu vì sao task bị bỏ qua.

## 11. Bài thực hành localhost: quan sát các batch

Bạn có thể xem logic chia batch mà không cần nhiều máy thật bằng cách tạo nhiều alias inventory cùng kết nối local. Các alias cùng trỏ tới controller, vì vậy **chỉ dùng để quan sát điều phối**, không phải mô phỏng tải hoặc tính độc lập của nhiều máy.

Tạo `inventory.ini`:

```ini
[lab]
lab01 ansible_connection=local
lab02 ansible_connection=local
lab03 ansible_connection=local
lab04 ansible_connection=local
lab05 ansible_connection=local
```

Tạo `serial-lab.yml`:

```yaml
---
- name: Quan sát batch bằng localhost aliases
  hosts: lab
  serial: 2
  gather_facts: false

  tasks:
    - name: Hiển thị batch hiện tại
      ansible.builtin.debug:
        msg:
          - "Current host={{ inventory_hostname }}"
          - "Current batch={{ ansible_play_batch }}"
          - "All selected={{ ansible_play_hosts_all }}"
```

Kiểm tra và chạy:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini serial-lab.yml --syntax-check
ansible-playbook -i inventory.ini serial-lab.yml --list-hosts
ansible-playbook -i inventory.ini serial-lab.yml
```

Kết quả logic với 5 host và `serial: 2` là batch có 2, 2 và 1 host. Output từng host trong cùng batch sẽ cho thấy danh sách `ansible_play_batch` giống nhau.

### Thử nghiệm các cách chia khác

Chỉ thay giá trị `serial` rồi chạy lại:

```yaml
serial: 1
```

```yaml
serial: "40%"
```

```yaml
serial:
  - 1
  - 2
```

Ghi lại số batch, số host mỗi batch và sự khác nhau giữa `ansible_play_batch` với `ansible_play_hosts_all`. Với danh sách phần trăm, kiểm tra kết quả trên đúng số host thực tế thay vì tính nhẩm cho cụm khác.

**Giới hạn lab:** năm alias đều thực thi trên một máy điều khiển, nên không có load balancer, failure domain, network latency hoặc tài nguyên độc lập. Để kiểm tra rolling deployment thật, cần staging gồm nhiều managed node độc lập và một cơ chế drain/health check phù hợp.

## 12. Thiết kế rolling update cho dịch vụ web

Một quy trình rolling update thường có các bước:

1. Chọn đúng host và xác nhận sức khỏe cụm ban đầu.
2. Đưa host/batch ra khỏi load balancer (drain).
3. Cập nhật package/configuration/application.
4. Validate candidate và chạy handler reload/restart.
5. Health check từ host hoặc điểm giám sát đáng tin cậy.
6. Đưa host trở lại load balancer.
7. Chỉ sau khi batch đạt mới tiến tới batch kế tiếp.

Khung playbook minh họa:

```yaml
---
- name: Rolling update web service
  hosts: web
  serial: 1
  max_fail_percentage: 0
  become: true
  gather_facts: false

  tasks:
    - name: Drain host khỏi load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.net/pools/web/{{ inventory_hostname }}/drain"
        method: POST
        status_code: [200, 202]
      delegate_to: localhost
      become: false

    - name: Cập nhật cấu hình service
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

    - name: Chạy handler reload trước kiểm tra
      ansible.builtin.meta: flush_handlers

    - name: Health check tại localhost của managed node
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200
      register: health
      retries: 10
      delay: 3
      until: health.status == 200

    - name: Đưa host trở lại load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.net/pools/web/{{ inventory_hostname }}/enable"
        method: POST
        status_code: [200, 202]
      delegate_to: localhost
      become: false

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Đây là khung cần tùy biến; endpoint load balancer, xác thực API, module, service và health check phải khớp hệ thống thật. Khi dùng `delegate_to: localhost`, tác vụ API chạy trên control node; vì vậy thư viện/certificate/credential của API phải sẵn sàng tại controller. Giá trị `inventory_hostname` được gửi như định danh host cần drain, cần bảo đảm API load balancer dùng đúng định danh đó.

**Điều kiện dừng và phục hồi:** với `serial: 1` và `max_fail_percentage: 0`, lỗi chưa được xử lý trong batch có thể dừng play theo ngưỡng. Tuy nhiên, nếu host đã bị drain và task sau thất bại, host có thể vẫn ở trạng thái drained. Cần bổ sung `block/rescue/always` hoặc quy trình rollback có kiểm soát để quyết định giữ host ngoài pool, khôi phục cấu hình cũ hay bật lại sau khi xác nhận sức khỏe. Không tự động bật host trở lại khi service chưa khỏe.

Với API load balancer hoặc thao tác drain, bảo đảm request idempotent hoặc có cách đọc trạng thái hiện tại trước khi gọi lại. Tránh để retry của Ansible tạo nhiều side effect ngoài ý muốn.

## 13. Chẩn đoán lỗi và sai lầm thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Tất cả host chạy cùng lúc dù muốn rollout từng máy | `serial` đặt sai cấp hoặc playbook khác đang chạy | Đặt serial ở cấp play, kiểm tra play thực thi và batch output |
| Chỉ một vài host được xử lý | `--limit`, pattern hoặc inventory đã thu hẹp phạm vi | Dùng `ansible-playbook --list-hosts`, kiểm tra inventory |
| Batch lớn hơn khả năng phục vụ | Chọn serial không dựa trên capacity | Tính số host cần giữ online, thử canary và giảm batch |
| Task chạy tối đa hai host dù serial lớn hơn | Task có `throttle: 2` hoặc forks thấp | Kiểm tra throttle, forks và strategy |
| Handler chạy sau mỗi batch | Handler flush theo vòng đời batch khi serial được dùng | Đây là behavior cần dự tính; kiểm tra handler và health check |
| Task run_once lặp nhiều lần | `run_once` thực hiện một lần mỗi batch khi play có serial | Tách play dùng chung hoặc dùng cơ chế điều phối rõ |
| Batch kế tiếp không bắt đầu | Ngưỡng failure bị vượt hoặc any_errors_fatal dừng play | Xem play recap, max_fail_percentage và task failure |
| Một host fail nhưng play tiếp tục | Mặc định các host khác có thể tiếp tục | Cấu hình chính sách dừng lỗi nếu yêu cầu toàn cụm dừng |
| Task health check fail sau khi host được drain | Host có thể còn ở trạng thái drained | Thiết kế rescue/always có quyết định phục hồi an toàn |
| 20% lỗi nhưng play vẫn tiếp tục | Ngưỡng chỉ kích hoạt khi tỷ lệ thất bại vượt giá trị max_fail_percentage | Tính tỷ lệ theo batch và quy tắc vượt ngưỡng |
| Dùng serial phần trăm nhưng batch không đúng số dự kiến | Số host được chọn và làm tròn khác giả định | Kiểm tra tập host thật và thử trong staging |
| end_batch kết thúc batch nhưng rollout vẫn tiếp tục | Meta action chỉ kết thúc batch, không dừng toàn play | Dùng any_errors_fatal hoặc điều kiện dừng phù hợp nếu cần |
| Drain/enable bị gọi nhiều lần | API action không idempotent hoặc task retry | Thiết kế đọc trạng thái, idempotency key và xử lý lỗi API |

Chuỗi chẩn đoán nên theo thứ tự:

```text
1. Inventory/pattern/--limit chọn bao nhiêu host?
2. order sắp xếp danh sách host như thế nào?
3. serial tạo batch nào và kích thước ra sao?
4. forks/throttle giới hạn task đồng thời không?
5. Task nào fail, ignore hoặc được rescue?
6. max_fail_percentage / any_errors_fatal có dừng play?
7. Handler của batch đã chạy chưa?
8. Health check và trạng thái load balancer có đạt?
```

## 14. Bài tập tự kiểm tra

Giả sử inventory có 11 web server. Hãy làm các bài sau:

1. Dự đoán các batch với `serial: 1`, `serial: 3` và `serial: "25%"`. Xác minh bằng lab aliases.
2. Đổi `serial: 3` thành danh sách `[1, 2, "50%"]`. Ghi lại batch đầu, batch thứ hai và các batch tiếp theo.
3. Thêm `order: sorted` rồi `order: reverse_sorted`; xác định host canary thay đổi ra sao.
4. Chạy với `serial: 5`, `max_fail_percentage: 20`; giả sử 1 host fail và sau đó 2 host fail trong batch. Giải thích khi nào ngưỡng bị vượt.
5. Thử `any_errors_fatal: true` và giải thích vì sao batch sau không tiếp tục khi có lỗi chưa được xử lý.
6. Thêm `throttle: 2` vào một task trong play `serial: 5`; phân biệt số host của batch với số host đang chạy task đó.
7. Dùng `run_once: true` cùng `serial: 2`; quan sát task chạy theo từng batch và thiết kế lại nếu thao tác cần chạy một lần toàn play.
8. Tạo handler reload, notify từ task template và kiểm tra handler flush trước batch tiếp theo.
9. Thiết kế rolling update gồm drain, update, validate, reload, health check, enable và nhánh phục hồi nếu health check fail.
10. Giải thích vì sao `serial` không tự bảo đảm số lượng máy đang phục vụ luôn đủ và cần kiểm tra capacity của load balancer.

**Tiêu chí hoàn thành:** bạn tính được batch từ số host đã chọn, giải thích được quan hệ giữa serial/forks/throttle/limit, cấu hình được chính sách dừng lỗi, quan sát được thời điểm handler chạy và xây dựng được quy trình rolling update có health check cùng phương án phục hồi.

## Tài liệu tham khảo

- [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, `order`, `forks`, `throttle`, `run_once` và chiến lược thực thi.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): `max_fail_percentage`, `any_errors_fatal`, failed và unreachable hosts.
- [Ansible — Handlers](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_handlers.html): notification, hàng đợi handler và flush.
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/meta_module.html): `flush_handlers`, `end_batch` và các hành động meta.
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/ansible/latest/cli/ansible-playbook.html): `--limit`, `--forks`, `--list-hosts` và các tùy chọn thực thi.
