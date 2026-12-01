# Dừng triển khai bằng `any_errors_fatal` hoặc `max_fail_percentage` trong Ansible

Khi triển khai cấu hình hoặc phiên bản mới lên nhiều máy, lỗi trên một host có thể ảnh hưởng tới toàn bộ đợt phát hành. Mặc định, Ansible thường dừng các task tiếp theo trên host bị lỗi nhưng vẫn tiếp tục với những host còn hoạt động. Hành vi này phù hợp với tác vụ độc lập, nhưng có thể nguy hiểm khi các máy phải cùng đạt trạng thái hợp lệ trước khi quy trình chuyển sang giai đoạn tiếp theo.

Ansible cung cấp hai cơ chế điều khiển ở cấp play: **`any_errors_fatal`** để dừng khi có lỗi nghiêm trọng đầu tiên, và **`max_fail_percentage`** để dừng khi tỷ lệ host thất bại vượt ngưỡng cho phép. Kết hợp với **`serial`**, chúng giúp triển khai theo từng đợt và giới hạn phạm vi ảnh hưởng khi xảy ra sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích hành vi mặc định khi một task thất bại trên một host.
- Chọn `any_errors_fatal` khi bất kỳ lỗi nào cũng phải ngăn các bước tiếp theo.
- Cấu hình `max_fail_percentage` theo tỷ lệ lỗi được chấp nhận.
- Tính ngưỡng đúng và hiểu điều kiện **vượt quá** thay vì bằng ngưỡng.
- Kết hợp `serial` với ngưỡng lỗi để triển khai rolling update.
- Phân biệt task failed, host unreachable, task bị ignore và lỗi được rescue.
- Thiết kế playbook dừng an toàn, kiểm tra kết quả và lập kế hoạch rollback.

## 1. Hành vi mặc định khi task thất bại

Theo mặc định, khi một task trả về trạng thái failed trên một host, Ansible dừng thực hiện các task tiếp theo trên **host đó**. Các host khác chưa thất bại vẫn có thể tiếp tục play. Vì vậy, một play có thể kết thúc với một số host thành công và một số host thất bại.

```yaml
---
- name: Kiem tra va cap nhat nhieu web server
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Kiem tra trang thai dich vu
      ansible.builtin.command:
        argv:
          - /usr/local/bin/check-web
      changed_when: false

    - name: Cap nhat ung dung
      ansible.builtin.command:
        argv:
          - /usr/local/bin/deploy-web
```

Nếu `check-web` thất bại trên `web02`, host này thường không chạy task `Cap nhat ung dung`; các host khác có thể tiếp tục. Cơ chế mặc định không tự bảo đảm cả nhóm web server dừng khi một máy báo lỗi.

Hãy xác định trước: có chấp nhận một host lỗi trong khi các host khác tiếp tục không? Có cần tất cả host hoàn thành một task trước khi chuyển bước không? Với rolling update, tỷ lệ lỗi tối đa trong một batch là bao nhiêu? Khi dừng, hệ thống đang ở trạng thái nào và có thể tiếp tục hoặc rollback bằng cách nào?

## 2. Dùng `any_errors_fatal` khi bất kỳ lỗi nào cũng phải dừng

`any_errors_fatal: true` yêu cầu Ansible coi lỗi task đủ điều kiện là lỗi nghiêm trọng cho toàn bộ play. Khi một task trả về lỗi, Ansible hoàn tất task đó trên các host trong **batch hiện tại**, sau đó dừng thực thi play trên tất cả host. Các task tiếp theo và các play tiếp theo trong playbook không được chạy.

```yaml
---
- name: Tat load balancer truoc khi bao tri
  hosts: load_balancers
  any_errors_fatal: true
  tasks:
    - name: Dua load balancer vao maintenance
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lb-maintenance
          - enable
      changed_when: true

- name: Bao tri frontend khi load balancer da san sang
  hosts: frontends
  tasks:
    - name: Dung frontend de cap nhat
      ansible.builtin.service:
        name: frontend
        state: stopped
      become: true
```

Nếu một host load balancer gặp lỗi ở task đầu, Ansible hoàn tất task đó trên các host trong batch hiện tại rồi dừng; play bảo trì frontend phía sau không được bắt đầu. Đây là lựa chọn phù hợp khi bước đầu là **điều kiện tiên quyết** cho toàn bộ quy trình.

### 2.1. Đặt chính sách ở cấp play hoặc block

Ở cấp play, chính sách áp dụng rộng cho các task của play:

```yaml
- name: Deploy ung dung
  hosts: app
  any_errors_fatal: true
  tasks:
    - name: Kiem tra dieu kien
      ansible.builtin.command: /usr/local/bin/preflight
      changed_when: false

    - name: Deploy
      ansible.builtin.command: /usr/local/bin/deploy
      changed_when: true
```

Ở cấp block, có thể giới hạn chính sách vào một nhóm thao tác có tính chất phụ thuộc:

```yaml
- name: Cap nhat thanh phan quan trong
  hosts: app
  tasks:
    - name: Cac buoc phai thanh cong dong bo
      block:
        - name: Kiem tra cau hinh
          ansible.builtin.command:
            argv: [/usr/local/bin/appctl, validate]
          changed_when: false

        - name: Ap dung migration
          ansible.builtin.command:
            argv: [/usr/local/bin/appctl, migrate]
          changed_when: true
      any_errors_fatal: true
```

Block giúp diễn đạt rằng các bước bên trong có yêu cầu dừng đồng bộ. Khi kết hợp với `rescue`, phải hiểu rõ lỗi nào đã được xử lý và liệu trạng thái đã thực sự được khôi phục hay chưa.

### 2.2. Task hiện tại trên các host trong batch vẫn hoàn tất

`any_errors_fatal` không nhất thiết ngắt tức thì mọi tiến trình đang chạy giữa một task. Ansible hoàn tất task gây lỗi trên các host thuộc batch hiện tại; sau đó play dừng cho tất cả host. Với `forks` lớn, một task có thể đã bắt đầu trên nhiều host trước khi controller nhận được lỗi đầu tiên.

Vì vậy, không xem `any_errors_fatal` là cơ chế hủy tức thì các tiến trình hệ điều hành đã khởi chạy. Nếu task hiện tại thực hiện thao tác không thể đảo ngược, cần thiết kế preflight, thu hẹp `serial` hoặc chia quy trình thành các giai đoạn có điểm xác nhận rõ ràng.

### 2.3. Khi nào nên dùng?

Phù hợp với điều kiện mà chỉ một lỗi cũng khiến bước tiếp theo mất an toàn:

- Không thể bắt đầu nâng cấp frontend nếu load balancer chưa vào maintenance.
- Không thể tiếp tục cấu hình cụm nếu kiểm tra quorum thất bại.
- Không thể chuyển traffic nếu xác minh chứng thư hoặc cấu hình proxy thất bại.
- Không thể chạy migration tiếp theo nếu bước chuẩn bị schema không thành công.

Không nên áp dụng cho mọi tác vụ độc lập. Một task thu thập thông tin không quan trọng có thể không cần dừng toàn bộ quy trình chỉ vì một máy thiếu dữ liệu.

## 3. Dùng `max_fail_percentage` để giới hạn tỷ lệ host thất bại

`max_fail_percentage` đặt ngưỡng tỷ lệ host được phép thất bại trong một play. Khi tỷ lệ thất bại **vượt quá** ngưỡng này, Ansible hủy phần còn lại của play.

```yaml
---
- name: Rolling update web servers
  hosts: webservers
  serial: 10
  max_fail_percentage: 30
  tasks:
    - name: Kiem tra dich vu truoc deploy
      ansible.builtin.command:
        argv: [/usr/local/bin/check-web]
      changed_when: false

    - name: Cap nhat web server
      ansible.builtin.command:
        argv: [/usr/local/bin/deploy-web]
      changed_when: true
```

Với batch 10 host, nếu hơn 3 host thất bại thì play bị dừng. Nếu đúng 3 host thất bại (30%), ngưỡng chưa bị vượt qua nên play có thể tiếp tục theo quy tắc xử lý lỗi của Ansible.

### 3.1. Ngưỡng phải bị vượt qua, không phải bằng

Đây là quy tắc rất quan trọng:

**Ansible hủy play khi tỷ lệ thất bại lớn hơn `max_fail_percentage`, không phải khi tỷ lệ bằng giá trị cấu hình.**

```text
Tỷ lệ thất bại (%) = số host failed / số host trong batch x 100

Điều kiện hủy:
Tỷ lệ thất bại > max_fail_percentage
```

Ví dụ batch có 4 host:

| Số host failed | Tỷ lệ | `max_fail_percentage: 50` | `max_fail_percentage: 49` |
| ---: | ---: | --- | --- |
| 0 | 0% | Tiếp tục | Tiếp tục |
| 1 | 25% | Tiếp tục | Tiếp tục |
| 2 | 50% | Tiếp tục vì bằng 50% | Dừng vì 50% lớn hơn 49% |
| 3 | 75% | Dừng | Dừng |
| 4 | 100% | Dừng | Dừng |

Nếu mục tiêu là dừng ngay khi **2 trong 4 host** thất bại, đặt ngưỡng 49, không phải 50.

Với batch 10 host, muốn dừng khi 3 host lỗi (30%), đặt ngưỡng 29. Nếu đặt 30, Ansible chỉ dừng khi số host lỗi vượt 30%, tức ít nhất 4 host.

### 3.2. Tính ngưỡng từ số host muốn chấp nhận

Giả sử batch có `N` host và muốn dừng khi có ít nhất `F` host thất bại. Do điều kiện là tỷ lệ phải vượt ngưỡng, đặt giá trị ngưỡng ngay dưới tỷ lệ mục tiêu:

```text
Tỷ lệ mục tiêu = F / N x 100

Ngưỡng cấu hình < tỷ lệ mục tiêu
```

Ví dụ batch 8 host, muốn dừng khi 2 host lỗi:

- Tỷ lệ mục tiêu là 25%.
- Đặt `max_fail_percentage: 24`.
- Khi 2/8 host lỗi, tỷ lệ 25% lớn hơn 24%, play bị hủy.

Với batch nhỏ, hãy tính và thử các trường hợp biên. Không làm tròn ngưỡng lên nếu mục tiêu nghiệp vụ là dừng tại đúng số lỗi đã chọn.

## 4. Kết hợp `serial` với ngưỡng lỗi trong rolling deployment

`serial` chia host thành các batch; Ansible hoàn tất play trên một batch rồi mới chuyển sang batch tiếp theo. Khi dùng `max_fail_percentage` cùng `serial`, ngưỡng được tính **trên từng batch**, không phải toàn bộ inventory.

```yaml
---
- name: Rolling deploy theo tung batch
  hosts: webservers
  serial: 4
  max_fail_percentage: 49
  tasks:
    - name: Dua host vao maintenance
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lbctl
          - disable
          - "{{ inventory_hostname }}"
      delegate_to: localhost
      changed_when: true

    - name: Cap nhat ung dung
      ansible.builtin.command:
        argv: [/usr/local/bin/deploy-web]
      changed_when: true

    - name: Kiem tra dich vu sau deploy
      ansible.builtin.command:
        argv: [/usr/local/bin/health-check]
      changed_when: false
```

Đây là cấu trúc minh họa; các lệnh `lbctl` và `deploy-web` phải được thay bằng công cụ thật có xác nhận tác động, xác thực và khả năng rollback. Không chạy nguyên ví dụ trên hệ thống thật nếu các lệnh đó chưa tồn tại và chưa được kiểm thử.

Giả sử inventory có 12 web server và `serial: 4`:

```text
12 host
  |
  +-- Batch 1: 4 host --> hoàn tất trước
  |
  +-- Batch 2: 4 host --> chỉ bắt đầu nếu batch 1 không vượt ngưỡng
  |
  +-- Batch 3: 4 host --> chỉ bắt đầu nếu batch 2 không vượt ngưỡng
```

Với `max_fail_percentage: 49`, batch 4 host sẽ dừng play khi có ít nhất 2 host failed. Nếu batch 1 chỉ có một host lỗi, tỷ lệ là 25%, chưa vượt 49%; Ansible có thể tiếp tục các host khác và chuyển sang batch tiếp theo. Nếu hai host lỗi, tỷ lệ là 50%, vượt 49%, nên phần còn lại của play bị hủy.

**Phạm vi ngưỡng là batch.** Một lỗi đơn lẻ trong batch nhỏ có tỷ lệ cao hơn nhiều so với cùng một lỗi trong batch lớn. Thay đổi `serial` cũng thay đổi cách diễn giải chính sách lỗi.

### 4.1. Dùng serial theo tỷ lệ hoặc danh sách

Ngoài số nguyên cố định, `serial` hỗ trợ tỷ lệ:

```yaml
serial: "25%"
```

Hoặc danh sách kích thước batch:

```yaml
serial:
  - 1
  - 5
  - 10
```

Cấu hình danh sách cho phép bắt đầu thận trọng với một host, sau đó tăng kích thước batch ở các lượt tiếp theo. Khi dùng ngưỡng lỗi, cần tính lại theo kích thước từng batch; batch cuối có thể nhỏ hơn batch trước.

### 4.2. Chọn giữa hai cơ chế

| Nhu cầu | Cơ chế nên cân nhắc |
| --- | --- |
| Chỉ một lỗi trong task quan trọng cũng phải dừng toàn play | `any_errors_fatal: true` |
| Chấp nhận một vài lỗi trong mỗi batch nhưng dừng khi vượt tỷ lệ | `max_fail_percentage` kết hợp `serial` |
| Triển khai từng host, chỉ chuyển batch tiếp theo khi batch hiện tại đạt điều kiện | `serial: 1` hoặc batch phù hợp, cùng chính sách lỗi |
| Một task trong block bắt buộc thành công trước các bước tiếp theo | `any_errors_fatal` ở cấp block hoặc play |
| Host độc lập, lỗi một máy không ảnh hưởng máy khác | Có thể giữ hành vi mặc định và xử lý kết quả sau |

Không nên kết hợp cả hai từ khóa mà không có lý do rõ ràng. Nếu kết hợp, hãy kiểm thử bằng inventory staging để đội vận hành hiểu chính sách dừng thực tế.

## 5. Điều gì được tính là host failed?

Hai cơ chế trên dựa vào trạng thái lỗi mà Ansible ghi nhận. Các từ khóa khác có thể thay đổi cách Ansible đánh giá task.

### 5.1. `failed_when` định nghĩa lỗi nghiệp vụ

Một lệnh có thể trả mã khác 0 nhưng đó là kết quả nghiệp vụ được chấp nhận. Ví dụ `grep` trả mã 1 khi không tìm thấy chuỗi:

```yaml
- name: Tim chuoi READY
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - --
      - READY
      - /var/tmp/app-status.txt
  register: readiness
  changed_when: false
  failed_when: readiness.rc not in [0, 1]
```

Ở đây mã 0 (tìm thấy) và 1 (không tìm thấy) không bị đánh dấu failed; mã lớn hơn 1 mới là lỗi. Khi dùng `failed_when`, ngưỡng dừng chỉ phản ứng với kết quả được Ansible đánh dấu thất bại. Đừng vô tình biến một lỗi thực sự thành trạng thái thành công.

Các điều kiện trong danh sách `failed_when` được nối bằng AND; nếu cần OR, viết biểu thức có toán tử `or` rõ ràng.

### 5.2. `ignore_errors` có thể làm thay đổi ngưỡng

```yaml
- name: Chay lenh co the loi nhung bo qua
  ansible.builtin.command:
    argv: [/usr/local/bin/optional-check]
  ignore_errors: true
```

`ignore_errors: true` cho phép tiếp tục sau lỗi task dạng failed. Không nên kỳ vọng một lỗi đã được bỏ qua sẽ kích hoạt chính sách dừng giống lỗi chưa được xử lý. Nếu cần tiếp tục để thu thập dữ liệu, hãy đăng ký kết quả và xử lý có chủ đích; tránh bỏ qua lỗi vô điều kiện rồi dùng recap như thể mọi host đã thành công.

### 5.3. Task được rescue khác task failed chưa xử lý

Một lỗi trong block có thể được xử lý bằng `rescue`:

```yaml
- name: Deploy co xu ly loi
  block:
    - name: Ap dung migration
      ansible.builtin.command:
        argv: [/usr/local/bin/appctl, migrate]
  rescue:
    - name: Ghi nhan va khoi phuc
      ansible.builtin.debug:
        msg: "Migration failed; starting recovery procedure"
```

Nếu rescue xử lý lỗi thành công, Ansible coi lỗi của block đã được xử lý cho luồng tiếp tục. Tuy nhiên, rescue thành công không tự chứng minh ứng dụng đã trở lại trạng thái ban đầu. Phải xác minh trạng thái khôi phục; nếu recovery không đạt, hãy phát sinh lỗi rõ ràng bằng `ansible.builtin.fail` hoặc `assert` phù hợp.

### 5.4. Host unreachable khác task failed thông thường

Khi Ansible không thể kết nối tới host, host được đánh dấu **UNREACHABLE** và thường bị loại khỏi danh sách host hoạt động. `ignore_errors` không xử lý thay cho lỗi kết nối; muốn thay đổi hành vi đối với unreachable có từ khóa riêng `ignore_unreachable`.

Không nên giả định các cơ chế xử lý task failed thay thế việc khôi phục kết nối. Khi vận hành, theo dõi cả nhóm `failed` và `unreachable`, đồng thời xác định chính sách phù hợp.

## 6. Thiết kế quy trình dừng triển khai an toàn

Một chính sách dừng chỉ hữu ích khi các bước trước và sau lỗi được thiết kế đúng:

1. **Preflight:** xác minh inventory, phiên bản, quyền, dung lượng, kết nối và điều kiện dịch vụ.
2. **Chọn phạm vi:** dùng `hosts`, `--limit` và `serial` để xác định batch.
3. **Đặt chính sách lỗi:** chọn `any_errors_fatal` nếu không chấp nhận lỗi; hoặc `max_fail_percentage` nếu có ngưỡng cụ thể.
4. **Thay đổi có kiểm soát:** áp dụng cấu hình hoặc phần mềm theo batch.
5. **Health check:** xác minh ứng dụng sau thay đổi, đánh dấu lỗi đúng bằng `failed_when` hoặc `assert`.
6. **Quyết định tiếp tục:** chỉ cho batch sau chạy khi batch trước không vượt ngưỡng.
7. **Hậu xử lý:** ghi nhận host đã cập nhật, host lỗi, host unreachable và quyết định rollback hoặc mở lại traffic.

### 6.1. Dùng `serial: 1` cho canary deployment

Một cách thận trọng là triển khai một host trước:

```yaml
- name: Canary deploy
  hosts: webservers
  serial: 1
  max_fail_percentage: 0
  tasks:
    - name: Deploy canary
      ansible.builtin.command:
        argv: [/usr/local/bin/deploy-web]
      changed_when: true

    - name: Health check canary
      ansible.builtin.command:
        argv: [/usr/local/bin/health-check]
      changed_when: false
```

Với batch một host, chỉ một host lỗi tạo tỷ lệ 100%, vượt ngưỡng 0 và hủy phần còn lại của play. Nếu canary thành công, Ansible tiếp tục host kế tiếp. Vẫn cần bảo đảm health check đo đúng mức sẵn sàng và task triển khai có thể vận hành lặp lại.

### 6.2. Dừng không tự động rollback

Khi play bị hủy, Ansible không tự động hoàn tác các thay đổi đã thực hiện trên host trước đó. Ví dụ batch 1 triển khai thành công, batch 2 vượt ngưỡng lỗi, batch 3 không chạy; batch 1 vẫn ở phiên bản mới.

Vì vậy, playbook cần ghi nhận phiên bản thực tế và có quy trình rollback riêng. Có thể chia thành các play hoặc pipeline stage để dừng traffic, triển khai, kiểm tra health, rollback khi vượt ngưỡng và chỉ bật traffic khi điều kiện đạt.

Không đặt một task rollback không điều kiện ở cuối play rồi cho rằng nó luôn chạy sau khi Ansible abort. Khi play dừng do lỗi fatal, task sau đó không chạy; rollback phải là quy trình được điều phối rõ ràng và đã được kiểm thử.

## 7. Thực hành trên localhost: mô phỏng chính sách lỗi

Bài lab dùng `debug` và điều kiện xác định lỗi trên localhost. Nó giúp quan sát cú pháp, nhưng vì chỉ có một host nên **không thể chứng minh phép tính tỷ lệ theo batch nhiều host**. Phần tính toán sẽ được minh họa bằng bảng và bài tập riêng.

### Bước 1 — Quan sát hành vi bỏ qua lỗi

```bash
mkdir -p ~/ansible-failure-threshold-lab
cd ~/ansible-failure-threshold-lab
```

Tạo `default.yml`:

```yaml
---
- name: Quan sat loi task theo mac dinh
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Tao mot task that bai co chu dich
      ansible.builtin.debug:
        msg: "Gia lap loi"
      failed_when: true
      ignore_errors: true

    - name: Task sau van chay do loi da duoc ignore
      ansible.builtin.debug:
        msg: "Play tiep tuc"
```

Chạy:

```bash
ansible-playbook -i 'localhost,' default.yml
```

Task đầu được đánh dấu failed rồi bỏ qua theo `ignore_errors`; task sau vẫn chạy. Đây là minh họa luồng, không phải mẫu để bỏ qua lỗi production.

### Bước 2 — Quan sát `any_errors_fatal`

Tạo `fatal.yml`:

```yaml
---
- name: Dung play khi task loi
  hosts: localhost
  connection: local
  gather_facts: false
  any_errors_fatal: true
  tasks:
    - name: Tao loi chu dich
      ansible.builtin.debug:
        msg: "Task nay that bai"
      failed_when: true

    - name: Task nay khong duoc chay
      ansible.builtin.debug:
        msg: "Neu thay dong nay thi can xem lai"
```

Chạy:

```bash
ansible-playbook -i 'localhost,' fatal.yml
```

Kỳ vọng: play dừng sau task failed; task thứ hai không chạy. Ansible trả mã thoát khác 0 cho lần chạy thất bại.

### Bước 3 — Quan sát `max_fail_percentage`

Tạo `threshold.yml`:

```yaml
---
- name: Minh hoa nguong loi
  hosts: localhost
  connection: local
  gather_facts: false
  max_fail_percentage: 0
  tasks:
    - name: Tao loi chu dich
      ansible.builtin.debug:
        msg: "Host nay se failed"
      failed_when: true
```

Với một host, tỷ lệ lỗi là 100%, lớn hơn 0 nên play bị dừng. Lab localhost không minh họa được trường hợp 1/4 hoặc 2/4 host lỗi; cần inventory nhiều host thử nghiệm để xác minh batch.

### Bước 4 — Tính ngưỡng cho batch

Không cần triển khai thật để làm bài tính:

- Batch 4 host, muốn dừng khi 2 host lỗi: đặt 49.
- Batch 5 host, muốn dừng khi 2 host lỗi: tỷ lệ mục tiêu 40%, đặt 39.
- Batch 10 host, dừng khi host thứ ba lỗi: đặt 29.
- Batch 1 host, dừng ngay khi host đó lỗi: đặt 0.

Kiểm tra lại bằng điều kiện **tỷ lệ thực tế lớn hơn ngưỡng**.

### Bước 5 — Inventory thử nghiệm nhiều host (tùy chọn)

Chỉ dùng VM/container thử nghiệm mà bạn có quyền quản lý. Tạo inventory bốn host có thể kết nối, rồi dùng task cố ý thất bại trên đúng hai host bằng điều kiện dựa trên biến nhóm thử nghiệm. Đặt `serial: 4` và so sánh:

- `max_fail_percentage: 50`: đúng hai trong bốn host thất bại bằng 50%, nên chưa vượt ngưỡng.
- `max_fail_percentage: 49`: hai trong bốn host thất bại vượt 49%, nên play dừng và không chuyển sang batch tiếp theo.

Không thử bằng cách cố ý làm hỏng máy production. Lưu recap để xác nhận số host `failed`, `unreachable` và `skipped` thay vì chỉ dựa vào thông báo cuối.

## 8. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Play vẫn chạy khi đúng một nửa host lỗi và ngưỡng là 50 | Tỷ lệ bằng ngưỡng; Ansible yêu cầu vượt ngưỡng. | Giảm ngưỡng, ví dụ 49 cho 2/4. |
| Đặt ngưỡng 30 nhưng 3/10 host lỗi vẫn tiếp tục | 30% bằng ngưỡng, chưa vượt. | Dùng 29 nếu muốn dừng khi đủ 3 host. |
| Tỷ lệ lỗi khác mong đợi khi đổi `serial` | Ngưỡng được tính trên từng batch. | Tính lại theo kích thước mỗi batch, kể cả batch cuối. |
| Một host lỗi nhưng host khác vẫn chạy task tiếp theo | Hành vi mặc định dừng trên host lỗi. | Dùng `any_errors_fatal` nếu lỗi phải dừng cả play. |
| `any_errors_fatal` không ngắt task ngay tức thì | Task hiện tại được hoàn tất trên host trong batch. | Thiết kế task ngắn, ít side effect và batch phù hợp. |
| Lỗi không làm dừng do có `ignore_errors: true` | Lỗi đã bị bỏ qua. | Bỏ ignore hoặc xử lý kết quả bằng task kiểm tra tổng hợp. |
| Lỗi trong block không làm dừng như dự kiến | `rescue` đã xử lý lỗi và luồng được tiếp tục. | Xác minh recovery; phát sinh lỗi mới nếu khôi phục không đạt. |
| Host UNREACHABLE không được xử lý như failed task | Unreachable là trạng thái kết nối riêng. | Theo dõi unreachable và phục hồi kết nối; xem `ignore_unreachable` khi phù hợp. |
| Play dừng nhưng host trước đó vẫn ở phiên bản mới | Abort không rollback thay đổi đã áp dụng. | Có play/pipeline rollback riêng và lưu version/state. |
| Task sau vẫn chạy dù kết quả lệnh không mong muốn | `failed_when` chưa định nghĩa đúng lỗi nghiệp vụ. | Kiểm tra rc/stdout/stderr và đặt điều kiện lỗi chính xác. |
| Một host lỗi ở batch đầu nhưng batch sau vẫn chạy | Ngưỡng chưa vượt hoặc lỗi đã ignore/rescue. | Kiểm tra recap và tỷ lệ lỗi của batch. |

## 9. Checklist trước khi dùng chính sách dừng

1. Xác định lỗi nào phải dừng toàn play và lỗi nào có thể xử lý riêng.
2. Kiểm tra `failed_when` để mã trả về nghiệp vụ không bị phân loại sai.
3. Rà soát `ignore_errors`, `ignore_unreachable` và `block/rescue` vì chúng ảnh hưởng luồng lỗi.
4. Chọn `any_errors_fatal` cho điều kiện tiên quyết nghiêm ngặt; chọn `max_fail_percentage` cho ngưỡng lỗi của rollout.
5. Tính lại ngưỡng theo batch khi dùng `serial`; nhớ điều kiện là **lớn hơn**.
6. Xác định `forks` và phạm vi batch để hiểu task hiện tại có thể đã bắt đầu trên nhiều host.
7. Xác minh health check đo đúng mức sẵn sàng trước khi batch sau chạy.
8. Chuẩn bị rollback vì abort không hoàn tác thay đổi trước đó.
9. Theo dõi riêng `failed` và `unreachable` trong recap và log.
10. Thử chính sách bằng inventory staging có kích thước tương ứng trước production.

## 10. Câu hỏi tự kiểm tra

1. Theo mặc định, một task thất bại trên một host ảnh hưởng thế nào đến các host còn lại?
2. `any_errors_fatal: true` dừng playbook vào thời điểm nào đối với batch hiện tại?
3. `max_fail_percentage` khác `any_errors_fatal` ở mục đích điều khiển nào?
4. Với batch 4 host, muốn dừng khi 2 host failed thì nên đặt ngưỡng bao nhiêu? Vì sao 50 không đủ?
5. Khi có `serial: 10`, tỷ lệ lỗi được tính trên toàn inventory hay từng batch?
6. Nếu batch cuối chỉ còn 2 host, cần lưu ý gì khi áp dụng ngưỡng phần trăm?
7. `ignore_errors: true` ảnh hưởng như thế nào tới việc dừng theo ngưỡng?
8. Host unreachable có giống task failed thông thường không?
9. Vì sao rescue thành công có thể làm thay đổi quyết định tiếp tục play?
10. Khi Ansible dừng giữa rolling update, các host đã cập nhật trước đó có tự rollback không?

**Gợi ý trả lời:** (1) Host lỗi dừng task tiếp theo trên chính host đó; các host khác có thể tiếp tục. (2) Ansible hoàn tất task fatal trên các host trong batch hiện tại rồi dừng play trên tất cả host. (3) Một cơ chế dừng theo lỗi nghiêm trọng đầu tiên, một cơ chế dừng khi tỷ lệ lỗi vượt ngưỡng. (4) 49, vì 50% chỉ bằng ngưỡng. (5) Từng batch. (6) Cùng số host lỗi tạo tỷ lệ cao hơn. (7) Lỗi được ignore có thể không kích hoạt chính sách dừng giống lỗi chưa xử lý. (8) Không; unreachable là trạng thái kết nối riêng. (9) Lỗi đã được xử lý trong block và luồng có thể tiếp tục; phải xác minh recovery. (10) Không, cần quy trình rollback riêng.

## Tài liệu tham khảo

- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Strategies and execution control](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Playbook keywords: any_errors_fatal, max_fail_percentage, serial](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Blocks and error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
