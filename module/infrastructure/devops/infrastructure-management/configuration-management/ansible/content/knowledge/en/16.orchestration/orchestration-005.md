# Sử dụng run_once và nhận diện hành vi theo từng lô serial

## 1. Mục tiêu bài học

Khi triển khai cấu hình lên một cụm máy, không phải task nào cũng nên chạy trên từng máy. Có thao tác chỉ cần thực hiện một lần trong một nhóm, chẳng hạn tạo bản ghi triển khai, gọi bước chuẩn bị chung hoặc tổng hợp một kết quả dùng cho các node cùng batch. Ansible cung cấp keyword `run_once` để chạy task trên một host được chọn trong phạm vi thực thi hiện tại.

Tuy nhiên, khi play dùng `serial`, Ansible chia danh sách host thành nhiều **batch**. Khi đó, `run_once` có nghĩa là một lần **trong mỗi batch**, không phải một lần cho toàn bộ play. Hiểu nhầm điểm này có thể khiến migration, thông báo, tạo release marker hoặc thao tác dùng chung bị lặp ngoài ý muốn.

Bài học thuộc chương **Điều phối** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Sau bài này, bạn có thể:

1. Giải thích `run_once` và `serial` tương tác như thế nào.
2. Phân biệt “một lần mỗi batch” với “một lần toàn play”.
3. Dùng `ansible_play_batch`, `ansible_play_hosts` và `ansible_play_hosts_all` để quan sát phạm vi host.
4. Hiểu kết quả `register` và facts của task `run_once` được chia sẻ trong batch như thế nào.
5. Phân biệt `run_once` với `delegate_to: localhost` và một play riêng chạy trên localhost.
6. Chọn cách điều phối an toàn cho task dùng chung, migration, health check và rollout nhiều host.

> **Quy tắc thực hành:** trước khi đặt `run_once: true` cho một thao tác có tác dụng phụ, hãy xác định rõ phạm vi “một lần” là một batch, một play hay toàn bộ workflow.

## 2. `run_once` là gì?

`run_once` là **task keyword** yêu cầu Ansible thực hiện task trên một host được chọn thay vì thực hiện riêng task đó trên mọi host đang thuộc phạm vi của task. Với strategy thông thường `linear`, task được chọn thực hiện trên host đầu tiên đủ điều kiện trong batch hiện tại. Kết quả và facts của task được áp dụng cho các host đang hoạt động trong cùng batch.

Ví dụ play không dùng `serial`:

```yaml
---
- name: Lấy một mã build dùng chung cho play
  hosts: app_servers
  gather_facts: false

  tasks:
    - name: Tạo mã triển khai một lần
      ansible.builtin.command:
        argv:
          - /usr/local/bin/create-release-id
      register: release_id
      run_once: true
      changed_when: false

    - name: Hiển thị mã đã nhận
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} dùng release {{ release_id.stdout }}"
```

Trong play này, nếu không có `serial` và không có hành vi strategy đặc biệt, task tạo mã release chỉ chạy một lần trên host được chọn. Biến `release_id` có thể được dùng bởi các host trong phạm vi áp dụng kết quả của task.

Lệnh `create-release-id` chỉ là ví dụ giả định. `changed_when: false` chỉ đúng nếu công cụ thực sự chỉ đọc hoặc tạo dữ liệu bên ngoài nhưng không thay đổi host theo cách Ansible cần báo. Không dùng cờ này để che một thao tác triển khai đã thay đổi trạng thái.

### Những điều `run_once` không có nghĩa

- Không đồng nghĩa chạy trên controller. Nếu không có delegation, task vẫn chạy trên **managed host được chọn**.
- Không đồng nghĩa chạy một lần cho mọi play hoặc mọi lần chạy workflow.
- Không tự bảo đảm thao tác có thể retry an toàn hoặc idempotent.
- Không tự khóa các job Ansible khác đang chạy đồng thời.
- Không thay thế cơ chế transaction, distributed lock, leader election hoặc idempotency key của hệ thống bên ngoài.

## 3. `serial` chia play thành các batch

`serial` quy định số host được xử lý trong một lượt/batch trước khi Ansible chuyển sang batch kế tiếp. Ví dụ có năm host và `serial: 2`:

```yaml
---
- name: Triển khai ứng dụng từng nhóm hai máy
  hosts: app_servers
  serial: 2

  tasks:
    - name: Hiển thị batch hiện tại
      ansible.builtin.debug:
        msg: "{{ ansible_play_batch }}"
```

Giả sử inventory và thứ tự host là:

```text
app01
app02
app03
app04
app05
```

Ansible sẽ xử lý các batch:

| Batch | Host trong batch | Kích thước |
| --- | --- | ---: |
| 1 | app01, app02 | 2 |
| 2 | app03, app04 | 2 |
| 3 | app05 | 1 |

Batch cuối có thể nhỏ hơn giá trị `serial` khi số host còn lại ít hơn. Với `serial: 2`, task được thực hiện theo lượt hai host, hoàn tất batch hiện tại rồi mới chuyển sang batch tiếp theo.

`serial` cũng hỗ trợ tỷ lệ phần trăm và danh sách kích thước batch theo tài liệu Playbook Keywords/Strategies. Khi dùng phần trăm, quy mô thực tế phụ thuộc tổng số host và quy tắc làm tròn tối thiểu của Ansible. Với rollout quan trọng, hãy kiểm tra thứ tự host và batch thực tế, không suy diễn từ số lượng kỳ vọng.

## 4. Hành vi kết hợp: `run_once` trong play có `serial`

Đây là nội dung cốt lõi của bài.

Khi play chia batch bằng `serial`, `run_once` chỉ chạy trên một host **trong batch hiện tại**. Khi batch kế tiếp bắt đầu, task `run_once` lại có cơ hội được thực hiện một lần trong batch mới.

Ví dụ năm host, `serial: 2` và một task `run_once`:

```yaml
---
- name: Triển khai theo batch và tạo marker mỗi batch
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Tạo marker cho batch hiện tại
      ansible.builtin.debug:
        msg: "Một lần cho batch {{ ansible_play_batch }}"
      run_once: true
```

Kết quả khái niệm:

| Batch | Host được task chọn | Số lần task thực hiện |
| --- | --- | ---: |
| 1: app01, app02 | Một host trong batch 1 | 1 |
| 2: app03, app04 | Một host trong batch 2 | 1 |
| 3: app05 | Host duy nhất trong batch 3 | 1 |
| **Tổng play** |  | **3 lần** |

`run_once` vì vậy không bảo đảm task chỉ chạy một lần trên toàn bộ năm host. Đây là lỗi thiết kế phổ biến nếu task thực hiện hành động không được lặp, ví dụ tạo một release record toàn cụm, chạy schema migration một lần hoặc gửi một thông báo duy nhất cho cả đợt rollout.

```mermaid
flowchart TD
    A["Play nhắm 5 host, serial: 2"] --> B["Batch 1: app01, app02"]
    B --> C["run_once: chạy 1 lần trong batch 1"]
    C --> D["Batch 2: app03, app04"]
    D --> E["run_once: chạy 1 lần trong batch 2"]
    E --> F["Batch 3: app05"]
    F --> G["run_once: chạy 1 lần trong batch 3"]
    G --> H["Tổng cộng 3 lần trong một play"]
```

### Vì sao hành vi này hữu ích?

Nhiều thao tác cần thực hiện cho từng đợt rollout chứ không phải chỉ toàn hệ thống:

- Tạo marker hoặc ghi nhận trạng thái của batch.
- Tạo một artifact cho nhóm node đang triển khai.
- Chạy bước điều phối trước health check của batch.
- Tổng hợp kết quả trước khi cho phép batch kế tiếp.
- Gửi một thông báo theo từng đợt thay đổi.

Task đó vẫn phải được thiết kế idempotent hoặc có khóa chống lặp phù hợp, vì play có thể chạy lại sau khi lỗi hoặc bị người vận hành khởi động lại.

## 5. Các magic variables để quan sát phạm vi host

Ansible cung cấp các magic variables hữu ích khi điều phối:

| Biến | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `ansible_play_batch` | Batch hiện tại | Danh sách host đang được xử lý trong batch hiện tại, gồm các host còn hoạt động theo ngữ cảnh play |
| `ansible_play_hosts` | Play hiện tại | Danh sách host đang hoạt động trong play; host failed hoặc unreachable không còn nằm trong danh sách hoạt động |
| `ansible_play_hosts_all` | Play hiện tại | Danh sách host ban đầu được nhắm tới bởi play, không bị thu hẹp theo batch hiện tại |
| `inventory_hostname` | Host hiện tại | Alias host Ansible đang xử lý |
| `hostvars` | Inventory | Truy cập biến/facts của host khác khi dữ liệu đã tồn tại |
| `groups` | Inventory | Mapping tên nhóm sang danh sách host |

Có thể quan sát bằng task:

```yaml
- name: Báo cáo batch và phạm vi play
  ansible.builtin.debug:
    msg:
      current_host: "{{ inventory_hostname }}"
      current_batch: "{{ ansible_play_batch }}"
      active_hosts: "{{ ansible_play_hosts }}"
      all_target_hosts: "{{ ansible_play_hosts_all }}"
```

Lệnh trên chạy trên từng host nếu không dùng `run_once`; output sẽ lặp theo số host. Để chỉ in một lần trong mỗi batch:

```yaml
- name: In thông tin batch một lần
  ansible.builtin.debug:
    msg:
      batch: "{{ ansible_play_batch }}"
      active_hosts: "{{ ansible_play_hosts }}"
      all_targets: "{{ ansible_play_hosts_all }}"
  run_once: true
```

Trong ví dụ có `serial`, task này in một lần ở mỗi batch, nhờ vậy người vận hành quan sát được sự khác nhau giữa tập host trong batch và tổng tập host của play.

### Không nhầm danh sách batch với danh sách toàn play

- Dùng `ansible_play_batch` khi cần biết **những host cùng lượt rollout**.
- Dùng `ansible_play_hosts_all` khi cần biết **tập host được play nhắm ban đầu**.
- Dùng `ansible_play_hosts` khi cần xem **những host còn hoạt động** tại thời điểm task chạy.

Nếu một host failed ở batch trước, danh sách host hoạt động của play có thể thay đổi; đừng dùng nó như snapshot bất biến ban đầu. Khi cần kiểm soát chính xác workflow, lưu lại manifest hoặc danh sách host đã được phê duyệt theo chính sách của pipeline.

## 6. Kết quả `register` và facts được chia sẻ trong batch

Theo hành vi của Ansible khi dùng `run_once`, kết quả task và facts được áp dụng cho các host đang hoạt động trong **batch hiện tại**. Điều này giúp các host trong cùng batch sử dụng kết quả chung, chẳng hạn release ID hoặc dữ liệu do một bước điều phối tạo ra.

Ví dụ:

```yaml
---
- name: Chia sẻ mã phát hành cho host trong batch
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Tạo mã phát hành cho batch
      ansible.builtin.command:
        argv:
          - /usr/local/bin/create-batch-id
      register: batch_id
      run_once: true
      changed_when: false

    - name: Dùng mã phát hành
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} nhận batch id {{ batch_id.stdout }}"
```

Mỗi batch có một lần tạo mã và kết quả `batch_id` được dùng trong batch đó. Batch tiếp theo thực hiện task `run_once` lại và nhận kết quả của lượt tương ứng.

Lưu ý:

1. `register` là biến kết quả task, không phải biến toàn cục bền vững cho tất cả lần chạy Ansible.
2. Với `serial`, kết quả được chia sẻ cho host trong batch hiện tại; không mặc định batch sau nhận cùng kết quả.
3. Nếu task được delegate, cần hiểu host context của task và tùy chọn `delegate_facts` trước khi kết luận facts sẽ được lưu vào host nào.
4. Nếu host bị loại do lỗi hoặc unreachable, không giả định nó vẫn nhận và sử dụng được kết quả như host đang hoạt động.
5. Nếu cần một dữ liệu xuyên suốt nhiều play/batch, hãy tạo và lưu nó ở một nơi có phạm vi rõ ràng (ví dụ controller, artifact hoặc hệ thống điều phối), rồi truyền lại có kiểm soát.

### Với `delegate_facts`

Mặc định, facts thu thập bởi task được delegate thường gắn với host gốc của task; `delegate_facts: true` thay đổi nơi gắn facts sang host được delegate. Đây là khái niệm riêng với việc `run_once` chọn host thực hiện task. Không bật `delegate_facts` chỉ vì muốn chia sẻ một biến `register`; hãy chọn đúng cơ chế dữ liệu cần dùng.

## 7. `run_once` và `delegate_to: localhost` không giống nhau

`delegate_to` quyết định **task thực thi ở đâu**. `run_once` quyết định task được thực hiện **trên bao nhiêu host trong phạm vi hiện tại**.

| Cấu hình | Host lựa chọn | Nơi task chạy | Với `serial` |
| --- | --- | --- | --- |
| Không keyword nào | Mỗi host hiện tại | Managed host tương ứng | Mỗi host trong từng batch |
| `run_once: true` | Một host trong batch | Host được chọn | Một lần mỗi batch |
| `delegate_to: localhost` | Mỗi host hiện tại | Control node/localhost | Một lần cho mỗi host trong batch, vẫn có thể lặp nhiều lần |
| `run_once: true` + `delegate_to: localhost` | Một host trong batch | Control node/localhost | Một lần delegate trong mỗi batch |
| Play riêng `hosts: localhost` | Một host localhost | Control node/localhost | Một lần trong play localhost, độc lập batch của play khác |

Ví dụ dễ nhầm:

```yaml
- name: Gửi một lời gọi từ controller cho từng app host
  ansible.builtin.uri:
    url: https://deploy-api.example.invalid/hosts/{{ inventory_hostname }}
    method: POST
  delegate_to: localhost
```

Task trên được đánh giá cho từng host gốc và mỗi host đều delegate tới localhost. `delegate_to: localhost` **không tự làm task chạy một lần**.

Nếu thêm `run_once: true`, nó chỉ delegate một lần trong batch hiện tại. Với ba batch, endpoint vẫn có thể nhận ba request.

### Khi cần thực hiện một lần trên controller cho toàn workflow

Tách bước điều phối thành một play riêng có `hosts: localhost`:

```yaml
---
- name: Tạo một release record cho toàn workflow
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo release record một lần
      ansible.builtin.command:
        argv:
          - /usr/local/bin/create-release-record
      register: release_record
      changed_when: false

- name: Triển khai từng batch
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Triển khai ứng dụng với release id đã tạo
      ansible.builtin.debug:
        msg: "Deploy {{ inventory_hostname }} using workflow release record"
```

Ví dụ này minh họa cấu trúc hai play. Để chuyển giá trị giữa hai play, lưu dữ liệu bằng cơ chế phù hợp: có thể dùng fact trên localhost và truy cập qua `hostvars['localhost']` nếu playbook cùng lần chạy và ngữ cảnh cho phép, hoặc dùng artifact/vars được quản lý rõ ràng. Đừng giả định biến `register` của host app sẽ tự tồn tại trên localhost hay trên mọi play không liên quan.

**Cẩn trọng:** `hosts: localhost` tạo một play riêng, không tự động bảo đảm hệ thống bên ngoài chỉ xử lý một lần trong mọi trường hợp. Nếu playbook được khởi chạy đồng thời ở hai CI jobs, cả hai workflow đều có thể tạo record. Đối với thao tác toàn cục, nên dùng idempotency key, transaction, lock hoặc API có khả năng chống trùng.

## 8. Một lần cho toàn play với điều kiện host đầu tiên

Một lựa chọn khác khi task cần giữ trong play nhắm nhiều managed hosts là điều kiện dùng `ansible_play_hosts_all[0]`:

```yaml
- name: Rollout với một bước toàn play
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Ghi một marker cho toàn play
      ansible.builtin.debug:
        msg: "Chỉ host đầu tiên của toàn play thực hiện bước này"
      when: inventory_hostname == ansible_play_hosts_all[0]

    - name: Triển khai trên từng host
      ansible.builtin.debug:
        msg: "Triển khai {{ inventory_hostname }}"
```

Điều kiện được đánh giá theo từng host, nhưng chỉ host có alias bằng phần tử đầu tiên của danh sách host ban đầu mới thỏa. Vì host đó thuộc batch đầu tiên khi play bắt đầu, task chỉ được thực hiện một lần trong lượt rollout này; các batch sau không có host nào thỏa điều kiện.

**Đánh đổi và giới hạn:**

- Thứ tự của `ansible_play_hosts_all` phụ thuộc thứ tự host mà Ansible tạo ra từ inventory và keyword `order`. Nếu đổi inventory hoặc `order`, host thực hiện task cũng đổi.
- Nếu host đầu tiên không thể chạy task (ví dụ unreachable từ đầu), điều kiện không tự chọn một host thay thế; task có thể không được thực hiện.
- Đây vẫn là task chạy trên managed host đầu tiên, không phải controller. Nếu cần chạy trên controller, kết hợp delegation nhưng vẫn phải hiểu host gốc và failure.
- Khi cần một thao tác toàn workflow thật sự độc lập, play riêng `hosts: localhost` thường dễ đọc và dễ điều phối hơn.

Không kết hợp điều kiện này với `run_once` một cách máy móc; `run_once` đã có phạm vi theo batch và có thể làm ý nghĩa điều kiện khó đọc.

## 9. Thứ tự host, strategy và tính xác định của host được chọn

`run_once` cần một host được Ansible chọn trong nhóm phù hợp. Với strategy `linear` mặc định, task đồng bộ theo task giữa các host trong batch, và `run_once` áp dụng trên host đầu tiên đủ điều kiện của batch.

Thứ tự host chịu ảnh hưởng từ inventory và keyword `order` (ví dụ `inventory`, `sorted`, `reverse_inventory`, `shuffle`). Vì vậy, không nên mặc định host cụ thể nào sẽ chạy task nếu inventory hoặc order có thể thay đổi.

### Strategy `free` cần được cân nhắc riêng

Strategy `free` cho phép mỗi host tiến qua các task độc lập theo tốc độ riêng, không chờ các host khác hoàn thành cùng task như `linear`. Tài liệu Ansible cảnh báo `run_once` không được hỗ trợ theo cùng semantics trong strategy `free`; task có thể được thực thi cho từng host và phát cảnh báo.

Nếu orchestration phụ thuộc chính xác “một lần mỗi batch”, hãy dùng strategy phù hợp và xác minh hành vi bằng phiên bản Ansible đang chạy. Không dựa vào `run_once` trong strategy `free` như một khóa chống chạy trùng.

## 10. Cẩn trọng với thao tác có tác dụng phụ

Một task `run_once` có thể tạo dữ liệu, gửi request, thay đổi database hoặc cập nhật một hệ thống bên ngoài. Nếu play có `serial`, thao tác đó có thể lặp một lần mỗi batch; nếu workflow được chạy lại, nó có thể lặp thêm; nếu hai workflow chạy song song, cả hai đều có thể thực hiện.

| Loại thao tác | Có thể dùng `run_once`? | Điều kiện an toàn |
| --- | --- | --- |
| Tính toán hoặc tổng hợp dữ liệu chỉ đọc | Thường phù hợp | Đầu vào và phạm vi dữ liệu rõ |
| Tạo marker cho từng batch | Phù hợp nếu có chủ đích | Marker phải gắn batch/release ID rõ |
| Gửi một thông báo cho mỗi batch | Phù hợp | Nội dung/định danh batch không tạo thông báo trùng khi retry workflow |
| Tạo release record toàn hệ thống | Không dùng `run_once` với `serial` nếu chỉ cần một lần toàn play | Dùng controller play riêng, idempotency key hoặc API chống trùng |
| Database schema migration | Không mặc định dùng `run_once` theo batch | Migration có lock/idempotency và một điểm điều phối toàn workflow |
| Restart service | Thường không cần `run_once` | Handler theo từng host mới áp dụng thay đổi trên mỗi node |
| Thêm user/package trên mỗi node | Không dùng `run_once` | Task cần thực hiện cho từng host và nên idempotent |
| Tạo artifact chung trên controller | Có thể delegate hoặc dùng play localhost riêng | Phân biệt một lần mỗi batch và một lần toàn workflow |

### Migration và race condition

Không dùng `run_once` để thay thế distributed lock. Một workflow có `serial` có thể vô tình chạy migration một lần cho mỗi batch. Một workflow thứ hai khởi động cùng thời điểm cũng có thể chạy migration song song. Hãy dùng công cụ migration có transaction/lock, migration version hoặc cơ chế idempotency phù hợp.

Một mô hình phổ biến:

1. Play localhost thực hiện preflight và migration một lần bằng công cụ có khóa.
2. Play triển khai ứng dụng chạy theo `serial`.
3. Mỗi node được kiểm tra health sau khi cấu hình và service đã cập nhật.
4. Nếu một batch lỗi, dừng rollout để điều tra; không tiếp tục tự động như thể migration và deploy vẫn thành công.

## 11. Lab trên localhost: quan sát một lần mỗi batch

Lab dùng `ansible.builtin.debug`, không gọi API, không sửa service hoặc cấu hình hệ thống. Mục tiêu là quan sát batch và số lần `run_once` được thực thi.

Tạo file `run-once-serial-lab.yml`:

```yaml
---
- name: Quan sát run_once trong từng serial batch
  hosts: lab_nodes
  gather_facts: false
  serial: 2
  strategy: linear

  tasks:
    - name: Hiển thị host thuộc batch hiện tại
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          current_batch: "{{ ansible_play_batch }}"
          active_play_hosts: "{{ ansible_play_hosts }}"
          all_play_hosts: "{{ ansible_play_hosts_all }}"

    - name: Đánh dấu task chạy một lần trong batch
      ansible.builtin.debug:
        msg: "run_once chạy từ host {{ inventory_hostname }} cho batch {{ ansible_play_batch }}"
      run_once: true

    - name: Task chạy trên từng host
      ansible.builtin.debug:
        msg: "Task thông thường trên {{ inventory_hostname }}"
```

Tạo inventory lab `lab.ini`:

```ini
[lab_nodes]
node01 ansible_connection=local
node02 ansible_connection=local
node03 ansible_connection=local
node04 ansible_connection=local
node05 ansible_connection=local
```

Các alias node chỉ là host logic; tất cả sử dụng local connection nên không cần năm máy thật.

### 11.1. Kiểm tra cú pháp và danh sách host

```bash
ansible --version

ansible-inventory -i lab.ini --graph
ansible-playbook -i lab.ini run-once-serial-lab.yml --syntax-check
ansible-playbook -i lab.ini run-once-serial-lab.yml --list-hosts
ansible-playbook -i lab.ini run-once-serial-lab.yml --list-tasks
```

### 11.2. Chạy và đếm handler output

```bash
ansible-playbook -i lab.ini run-once-serial-lab.yml
```

Kết quả mong đợi:

- Task hiển thị batch chạy cho từng host: tổng cộng năm lần.
- Task `run_once` xuất hiện ba lần: một lần cho batch `node01,node02`, một lần cho `node03,node04` và một lần cho `node05`.
- Task thông thường cuối cùng chạy cho năm host: năm lần.

Bảng kiểm tra:

| Task | Batch 1 | Batch 2 | Batch 3 | Tổng |
| --- | ---: | ---: | ---: | ---: |
| In batch theo từng host | 2 | 2 | 1 | 5 |
| `run_once: true` | 1 | 1 | 1 | **3** |
| Task thông thường | 2 | 2 | 1 | 5 |

Tên host được chọn có thể chịu ảnh hưởng thứ tự inventory/strategy; điều cần xác minh là task `run_once` xuất hiện đúng một lần trong mỗi batch với strategy đã chọn.

### 11.3. Thử so sánh với một lần toàn play

Trong cùng lab, thêm task:

```yaml
    - name: Chỉ chạy trên host đầu tiên của toàn play
      ansible.builtin.debug:
        msg: "Một lần toàn play: {{ inventory_hostname }}"
      when: inventory_hostname == ansible_play_hosts_all[0]
```

Chạy lại. Với danh sách host ban đầu và thứ tự không thay đổi, task này chỉ xuất hiện một lần trong batch đầu. Các batch sau không có host nào thỏa điều kiện.

Đây là so sánh quan sát được giữa `run_once` và điều kiện host đầu tiên toàn play; không thay thế cách tổ chức play controller riêng khi tác vụ cần chạy trên control node.

## 12. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Một task `run_once` chạy ba lần dù đặt true | Play có ba batch `serial` | Xác định có cần một lần mỗi batch hay một lần toàn play |
| Task delegate localhost vẫn chạy nhiều lần | `delegate_to` chỉ thay nơi thực thi, không giới hạn số host gốc | Kết hợp `run_once` cho mỗi batch hoặc tách play localhost |
| Release record bị tạo trùng | `run_once` lặp theo batch hoặc workflow chạy lại/song song | Tạo idempotency key, lock hoặc controller play riêng |
| Kết quả register không có ở batch sau | Kết quả của `run_once` được chia sẻ trong phạm vi batch hiện tại | Lưu kết quả ở nơi có phạm vi xuyên batch hoặc tạo play điều phối |
| Host không dự kiến được chọn | Order/inventory/host failure làm thay đổi host đầu tiên đủ điều kiện | Chọn thứ tự rõ, kiểm tra inventory và không gắn quyền đặc biệt tùy tiện cho host đầu |
| Task chạy trên mọi host với strategy free | `run_once` không có semantics được hỗ trợ như linear | Dùng strategy phù hợp hoặc cơ chế điều phối riêng |
| Một batch không đủ số host | Tổng host còn lại nhỏ hơn serial size hoặc host bị loại khỏi batch | Kiểm tra `ansible_play_batch` và trạng thái host |
| Migration lặp theo batch | Nhầm một lần mỗi batch với một lần toàn play | Chuyển migration ra play điều phối một lần và dùng migration lock |
| Kết quả host khác nhau sau khi lỗi | Host failed/unreachable không còn trong tập active hosts | Phân biệt `ansible_play_hosts` với `ansible_play_hosts_all` và dừng khi cần |

## 13. Bài tập vận dụng

### Bài 1. Đếm số lần chạy

Có 7 host, play khai báo `serial: 3` và một task `run_once: true`. Trong điều kiện không host nào bị loại:

**Đáp án:** có ba batch `3 + 3 + 1`, nên task chạy ba lần trong một play, một lần mỗi batch.

### Bài 2. Delegate có đủ để chạy một lần không?

Task có `delegate_to: localhost` nhưng không có `run_once`, play có 6 host và `serial: 2`.

**Đáp án:** task vẫn được xử lý cho từng host gốc và delegate tới localhost; tổng cộng có thể có sáu lần thực thi tại localhost, không phải ba hay một. Delegate không tự giới hạn số lần.

### Bài 3. Một thao tác migration chỉ được chạy một lần toàn workflow

Play deploy 10 host theo `serial: 2`. Có nên đặt migration task với `run_once: true` trong play deploy không?

**Đáp án:** không nếu migration chỉ được chạy một lần toàn workflow. Với 10 host và batch 2, task có thể chạy năm lần. Tách migration sang một play điều phối riêng, ví dụ `hosts: localhost`, và dùng cơ chế lock/idempotency của công cụ migration.

### Bài 4. Đọc ba magic variables

Trong một play có 5 host, `serial: 2`, task đang chạy ở batch thứ hai. Ý nghĩa khác nhau giữa `ansible_play_batch`, `ansible_play_hosts` và `ansible_play_hosts_all` là gì?

**Đáp án:** `ansible_play_batch` cho biết các host ở batch hiện tại (ví dụ node03/node04); `ansible_play_hosts` là host còn hoạt động trong play; `ansible_play_hosts_all` là tập host được play nhắm tới ban đầu (ví dụ cả năm node).

### Bài 5. Chọn strategy

Play dùng `strategy: free` nhưng thiết kế dựa trên giả định `run_once` chỉ chạy một lần trong batch. Rủi ro là gì?

**Đáp án:** `run_once` không được hỗ trợ với semantics tương tự ở strategy free; task có thể thực thi trên từng host và Ansible cảnh báo. Dùng linear hoặc một play/controller orchestration riêng rồi xác minh theo phiên bản đang cài.

### Bài 6. Kết quả register có tồn tại xuyên batch không?

Task `run_once` trong batch 1 tạo `batch_token` bằng `register`. Batch 2 cần dùng cùng giá trị. Có thể mặc định trông cậy vào biến đó không?

**Đáp án:** không. Kết quả/facts của run_once được chia sẻ trong batch hiện tại; không thiết kế như một biến workflow toàn cục. Lưu vào nơi có phạm vi xuyên play/batch hoặc tạo một release ID ở bước controller trước play rollout.

### Bài 7. Host đầu tiên toàn play

Muốn một task chỉ chạy trên host đầu tiên trong `ansible_play_hosts_all`, vì sao điều kiện `inventory_hostname == ansible_play_hosts_all[0]` khác `run_once`?

**Đáp án:** điều kiện được đánh giá trên từng host và chỉ host đầu tiên toàn play thỏa; nó không phụ thuộc việc task run_once được chọn lại theo batch. Với `serial`, host đầu tiên thuộc batch đầu nên điều kiện chỉ đúng một lần trong toàn play. Nếu host đầu tiên không thể chạy task, không tự có host thay thế.

### Checklist tự đánh giá

- [ ] Tôi hiểu `run_once` chỉ chạy một lần trong batch hiện tại khi dùng `serial`.
- [ ] Tôi tính được số lần task chạy từ số batch, không nhầm với tổng số host.
- [ ] Tôi phân biệt `delegate_to` với giới hạn số host thực thi.
- [ ] Tôi dùng đúng `ansible_play_batch`, `ansible_play_hosts` và `ansible_play_hosts_all`.
- [ ] Tôi hiểu register/facts từ run_once được chia sẻ theo batch.
- [ ] Tôi không dùng run_once như distributed lock hoặc cơ chế idempotency.
- [ ] Tôi tách tác vụ toàn workflow sang play điều phối phù hợp khi cần.
- [ ] Tôi cân nhắc strategy, host order, failure và concurrency trước rollout.

## 14. Tài liệu tham khảo chính thức

1. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `run_once`, `serial`, `delegate_to`, `delegate_facts`, `order` và `strategy`.
2. [Ansible — Strategies: controlling playbook execution](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): batch với `serial`, strategy `linear`/`free` và điều phối host.
3. [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html): `ansible_play_batch`, `ansible_play_hosts`, `ansible_play_hosts_all`, `hostvars`.
4. [Ansible — Delegation, rolling updates, and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): `delegate_to`, `run_once`, kết quả/facts trong batch và thao tác trên localhost.
5. [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): dùng `when` để điều kiện hóa task theo biến.
6. [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): phạm vi biến, `hostvars` và chia sẻ dữ liệu giữa host.
7. [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): host failed/unreachable và ảnh hưởng lên danh sách host hoạt động.

**Nguyên tắc áp dụng:** `run_once` là lựa chọn điều phối **trong phạm vi batch hiện tại**. Khi play có `serial`, hãy tính số batch trước khi giao cho task một tác dụng phụ. Nếu nghiệp vụ yêu cầu một lần toàn workflow, hãy tổ chức một bước điều phối riêng và sử dụng khóa/idempotency ở hệ thống có tác dụng phụ, thay vì dựa vào `run_once` như một bảo đảm toàn cục.
