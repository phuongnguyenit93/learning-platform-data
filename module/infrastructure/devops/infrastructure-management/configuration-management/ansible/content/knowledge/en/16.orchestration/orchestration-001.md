# Hiểu chiến lược linear, free và thứ tự tiến triển giữa các host

Khi một playbook chạy trên nhiều máy, Ansible phải quyết định **host nào được thực hiện task tiếp theo và lúc nào host đó được chuyển sang task kế tiếp**. Quyết định này ảnh hưởng trực tiếp tới thời điểm cập nhật cấu hình, restart dịch vụ, kiểm tra health và xử lý lỗi giữa các máy.

Ansible cung cấp các strategy plugin để điều phối luồng task. Hai chiến lược được dùng nhiều nhất là **`linear`** và **`free`**:

- **`linear`** là chiến lược mặc định. Các host trong cùng batch tiến qua danh sách task theo từng bước; Ansible chuyển sang task kế tiếp sau khi các host còn tham gia hoàn thành task hiện tại.
- **`free`** cho phép mỗi host tiến nhanh theo khả năng của nó mà không phải chờ các host khác hoàn thành cùng task trước khi đi tiếp.

Chiến lược thực thi không đồng nghĩa với thứ tự ưu tiên host trong inventory. Nó điều khiển **nhịp tiến triển giữa các task**, trong khi `order`, `serial`, `forks` và `throttle` ảnh hưởng cách chọn host, chia batch và mức độ song song.

Bài học thuộc chương **Điều phối** của module tự động hóa cấu hình hạ tầng bằng Ansible. Sau bài này, bạn có thể chọn strategy theo yêu cầu triển khai, phân biệt thứ tự task với thứ tự host, thiết kế rollout theo batch, dự đoán ảnh hưởng tới handler và failure, rồi kiểm chứng hành vi trên inventory lab trước khi vận hành nhiều máy.

## 1. Ansible điều phối nhiều host như thế nào?

Một play thường xác định nhóm host bằng `hosts`, sau đó chạy các task theo thứ tự khai báo. Khi play chọn nhiều host, Ansible có thể thực thi task trên nhiều host đồng thời trong giới hạn `forks`.

Ví dụ:

```yaml
---
- name: Cau hinh nhom web
  hosts: web
  tasks:
    - name: Kiem tra ket noi
      ansible.builtin.ping:

    - name: Tao thu muc ung dung
      ansible.builtin.file:
        path: /tmp/demo-app
        state: directory
```

Nếu inventory có ba host `web01`, `web02`, `web03`, play sẽ áp dụng danh sách task cho tập host đó. Câu hỏi điều phối là: **Ansible yêu cầu host chuyển từ task ping sang task tạo thư mục vào thời điểm nào?**

### 1.1. Task order và host order là hai khái niệm khác nhau

- **Task order**: thứ tự các task trong playbook. Ví dụ kiểm tra kết nối trước, cập nhật file sau, restart dịch vụ cuối cùng.
- **Host order**: thứ tự host được chọn hoặc xử lý trong một batch. Có thể chịu ảnh hưởng của inventory, `order` và các giới hạn thực thi.
- **Execution strategy**: quy tắc xác định các host tiến qua task đồng bộ hay độc lập.
- **Batching**: cách chia tập host thành từng nhóm bằng `serial`.

Ví dụ, playbook khai báo task A trước task B không có nghĩa Ansible bắt buộc xử lý xong mọi task của `web01` rồi mới bắt đầu bất kỳ task nào trên `web02`. Với `linear`, task được đồng bộ giữa các host trong batch; với `free`, mỗi host có thể tiến sang task tiếp theo sớm hơn.

### 1.2. Mô hình điều phối khái quát

```text
Inventory + host pattern
          |
          v
      Chọn host
          |
          v
  Chia batch (serial)
          |
          v
  Strategy plugin của play
       /          \
      /            \
  linear           free
    |                |
 Task N trên       Mỗi host tự
 các host trong    tiến qua task
 batch             theo tốc độ riêng
    |                |
 Chờ host còn      Không chờ host
 tham gia hoàn     khác hoàn thành
 tất task hiện tại cùng task
    \                /
     \              /
       Handler / kết thúc
```

Sơ đồ là mô hình khái quát. Số host thực thi đồng thời còn bị giới hạn bởi `forks`, `throttle`, trạng thái kết nối và cách chia batch. Host đã failed hoặc unreachable cũng không tiếp tục như host bình thường.

## 2. Strategy linear: đồng bộ theo từng task

### 2.1. Cách hoạt động

`linear` là strategy mặc định của Ansible nếu play không chỉ định strategy khác.

Với một batch gồm `web01`, `web02`, `web03`, trình tự khái niệm:

```text
Task 1: ping
  web01 ----+
  web02 ----+---- hoàn tất task 1
  web03 ----+
                 |
                 v
Task 2: triển khai file
  web01 ----+
  web02 ----+---- hoàn tất task 2
  web03 ----+
                 |
                 v
Task 3: kiểm tra cấu hình
  web01 ----+
  web02 ----+---- hoàn tất task 3
  web03 ----+
```

Host có thể chạy task đồng thời; linear không có nghĩa chạy tuần tự từng host. Điểm quan trọng là các host còn tham gia trong batch **được đồng bộ ở ranh giới giữa các task**.

Nếu `web01` hoàn thành task 1 nhanh nhưng `web02` còn xử lý, `web01` sẽ chờ tại ranh giới task trước khi chuyển sang task 2 trong cùng batch. Đây là đặc điểm hữu ích khi các bước cần giữ nhịp nhất quán trên tập host.

### 2.2. Khai báo tường minh

```yaml
---
- name: Cap nhat nhom web theo tung buoc
  hosts: web
  strategy: linear

  tasks:
    - name: Kiem tra ket noi
      ansible.builtin.ping:

    - name: Tao thu muc phat hanh
      ansible.builtin.file:
        path: /tmp/release-demo
        state: directory
        mode: "0755"
```

Không khai báo `strategy` cũng có hiệu lực `linear` theo mặc định trong cấu hình thông thường. Viết tường minh có ích khi playbook là tài liệu vận hành và nhóm muốn làm rõ quyết định điều phối.

### 2.3. Ưu điểm và giới hạn

| Khía cạnh | Linear |
| --- | --- |
| Nhịp task | Các host trong batch được đồng bộ theo task |
| Tác vụ có phụ thuộc giữa các bước | Dễ suy luận thứ tự trạng thái giữa nhóm host |
| Host nhanh và host chậm | Host nhanh có thể chờ host chậm ở ranh giới task |
| Tác động của một host lỗi | Host lỗi ngừng theo quy tắc lỗi; các host khác có thể tiếp tục nếu play chưa bị dừng theo chính sách |
| Phù hợp | Triển khai theo từng giai đoạn, cấu hình cần đồng bộ task, thao tác cần dễ theo dõi |
| Hạn chế | Một host chậm có thể làm chậm việc chuyển task của các host còn lại |

Dùng linear khi bạn cần **mốc đồng bộ theo task** trên những host trong cùng batch, ví dụ tất cả host cần hoàn tất bước chuẩn bị trước khi bước xác minh tiếp theo bắt đầu.

## 3. Strategy free: mỗi host tự tiến triển

### 3.1. Cách hoạt động

Với `free`, mỗi host có thể thực hiện task kế tiếp ngay khi chính host đó hoàn thành task hiện tại. Host không cần chờ các host còn lại hoàn thành cùng task.

```text
                    Task 1          Task 2          Task 3
web01 (nhanh)  ------ ping ---------- copy ---------- check --->
web02 (vừa)    ------ ping ----------- chờ/copy ------ check --->
web03 (chậm)   ------ ping ---------------------------- copy -- check --->
                  mỗi host tiến theo tốc độ riêng
```

Ví dụ, `web01` hoàn tất kiểm tra nhanh và chuyển sang cài file trong khi `web03` vẫn đang hoàn thành task đầu. Tại cùng một thời điểm, các host có thể đang ở **những task khác nhau** của cùng play.

Khi một host chạy trước, nó vẫn tuân theo thứ tự task của playbook đối với chính host đó. `free` không đảo thứ tự task và không tự chạy task sau trước task trước trên cùng một host.

### 3.2. Khai báo free

```yaml
---
- name: Xu ly cac host doc lap
  hosts: workers
  strategy: free

  tasks:
    - name: Thu thap thong tin host
      ansible.builtin.command:
        argv: [hostname]
      register: host_name
      changed_when: false

    - name: Ghi nhan thong tin
      ansible.builtin.debug:
        msg: "Da kiem tra {{ host_name.stdout }}"
```

Task thứ hai trên một host chỉ chạy sau task thứ nhất của chính host đó hoàn tất. Nhưng `worker01` có thể đã chạy task thứ hai trong khi `worker02` vẫn đang chạy task thứ nhất.

### 3.3. Ưu điểm và giới hạn

| Khía cạnh | Free |
| --- | --- |
| Nhịp task | Mỗi host tiến độc lập |
| Host nhanh | Không cần chờ các host khác ở ranh giới task |
| Host chậm | Không giữ các host nhanh ở cùng một task barrier |
| Tính đồng bộ giữa host | Không đảm bảo các host cùng ở một task tại cùng thời điểm |
| Phù hợp | Tác vụ độc lập theo host, kiểm tra/thu thập dữ liệu, công việc không cần phối hợp chặt giữa các máy |
| Hạn chế | Khó suy luận trạng thái toàn nhóm tại một thời điểm; logic cần host cùng hoàn thành bước trước có thể không phù hợp |

Free không tự làm task nhanh hơn trên từng host. Nó chủ yếu **giảm thời gian chờ đồng bộ** giữa những host có tốc độ khác nhau. Thời gian hoàn thành toàn play vẫn phụ thuộc tải hệ thống, mạng, giới hạn song song và tác vụ chậm nhất.

## 4. So sánh linear và free qua một ví dụ

Giả sử play có hai task:

1. `prepare`: thời gian hoàn thành lần lượt của ba host là 2, 7 và 3 giây.
2. `configure`: mỗi host cần 2 giây.

Với linear, task configure chỉ bắt đầu trên batch sau khi host còn tham gia đã hoàn thành prepare. Với free, host hoàn tất prepare có thể bắt đầu configure ngay.

> Minh họa thời gian giả định, không phải số đo hiệu năng thực tế.

```text
                 0s      2s      4s      7s      9s
LINEAR
web01 prepare    [--]    chờ................ [-- configure --]
web02 prepare    [-------].................. [-- configure --]
web03 prepare    [---]   chờ................ [-- configure --]

FREE
web01 prepare    [--][-- configure --]
web02 prepare    [-------][-- configure --]
web03 prepare    [---]  [-- configure --]
```

Các mốc trên chỉ minh họa quan hệ chờ. Ansible có thể chạy module đồng thời trong giới hạn forks; độ trễ kết nối, thời gian phân tích và lịch trình scheduler sẽ làm thời điểm thực tế khác đi.

### 4.1. Khi nào linear phù hợp hơn?

- Các bước cấu hình cần tạo thành những giai đoạn rõ ràng trên một nhóm host.
- Bạn muốn task kiểm tra chỉ bắt đầu sau khi task chuẩn bị trên batch đã hoàn tất.
- Việc quan sát output theo từng giai đoạn và xử lý lỗi dễ hơn khi các host đi cùng nhịp.
- Một host chậm cần được coi là tín hiệu trì hoãn giai đoạn tiếp theo của batch.

### 4.2. Khi nào free phù hợp hơn?

- Các host xử lý độc lập, không có ràng buộc phải chờ nhau giữa các task.
- Có khác biệt lớn về thời gian xử lý giữa các host.
- Task sau chỉ phụ thuộc kết quả task trước **trên cùng host**.
- Bạn chấp nhận các host ở các giai đoạn khác nhau trong cùng thời điểm.

### 4.3. Không chọn free chỉ vì muốn nhanh

Nếu task trên `web01` sửa schema database dùng chung, còn task trên `web02` triển khai ứng dụng phụ thuộc schema, để các host tự tiến độc lập có thể tạo ra trạng thái không nhất quán. Đây là bài toán **thứ tự triển khai và dependency**, không đơn thuần là tốc độ.

Với phụ thuộc liên host, hãy cân nhắc tách thành các play theo giai đoạn, dùng `serial`, kiểm tra health, điều phối bằng hệ thống chuyên biệt hoặc thiết kế một điểm đồng bộ rõ ràng. Đổi strategy sang linear cũng chỉ tạo đồng bộ task trong batch, không tự giải quyết mọi phụ thuộc nghiệp vụ giữa các host.

## 5. Giới hạn số host chạy đồng thời bằng forks

Strategy quyết định **cách host tiến qua task**; `forks` giới hạn số tiến trình worker Ansible xử lý song song.

Ví dụ trên dòng lệnh:

```bash
ansible-playbook -i inventory.ini site.yml --forks 10
```

Hoặc cấu hình trong `ansible.cfg`:

```ini
[defaults]
forks = 10
```

Mặc định phổ biến của Ansible là 5 forks nếu không có cấu hình khác. Giá trị hiệu lực cần kiểm tra theo môi trường chạy, bởi `ansible.cfg`, biến môi trường và option CLI có thể ảnh hưởng cấu hình.

| Forks | Tác động |
| --- | --- |
| Thấp | Ít kết nối đồng thời, tải nhẹ hơn nhưng rollout nhiều host có thể lâu |
| Cao | Có thể xử lý nhiều host cùng lúc, nhưng tăng tải CPU, memory, mạng, SSH và dịch vụ đích |
| Vượt quá khả năng host | Có thể gây quá tải, timeout, lock hoặc lỗi tài nguyên |

Tăng `forks` không thay đổi tính chất đồng bộ của `linear` hoặc `free`. Ví dụ, linear với 20 host và 5 forks vẫn tiến qua task theo batch điều phối; free với cùng forks vẫn cho phép host đã hoàn tất tiến trước, nhưng tổng số tiến trình thực thi đồng thời vẫn bị giới hạn.

## 6. serial: chia rollout thành từng batch

`serial` giới hạn số host được xử lý trong mỗi lượt của play. Nó hữu ích khi cập nhật dịch vụ cần duy trì đủ năng lực phục vụ hoặc khi bạn muốn thử trên một phần nhỏ trước.

Ví dụ:

```yaml
---
- name: Rolling update nhom web
  hosts: web
  serial: 2
  strategy: linear

  tasks:
    - name: Cap nhat ung dung
      ansible.builtin.debug:
        msg: "Cap nhat {{ inventory_hostname }}"

    - name: Kiem tra sau cap nhat
      ansible.builtin.debug:
        msg: "Health check {{ inventory_hostname }}"
```

Nếu có 5 host, play được chia thành các batch 2, 2 và 1 host. Với `linear`, các host trong mỗi batch đồng bộ theo task; khi batch hiện tại hoàn thành play theo quy tắc, Ansible chuyển sang batch kế tiếp.

### 6.1. serial có thể khai báo tỷ lệ

Ví dụ:

```yaml
serial:
  - 1
  - "20%"
  - "100%"
```

Danh sách serial mô tả kích thước các batch theo thứ tự; khi batch cuối cùng được khai báo bằng tỷ lệ, số host thực tế được tính theo tập host còn lại và quy tắc phân chia của Ansible. Không nên chỉ nhìn chuỗi tỷ lệ rồi tự tính một con số mà không xét cách Ansible làm tròn và số host còn lại.

Có thể dùng giá trị cố định hoặc tỷ lệ theo quy mô nhóm. Chọn batch nhỏ lúc đầu giúp giới hạn blast radius; tăng kích thước sau khi có bằng chứng các bước kiểm tra đạt.

### 6.2. serial kết hợp strategy free

`serial` và `strategy` giải quyết hai cấp độ khác nhau:

- `serial` xác định **host nào thuộc batch đang được xử lý**.
- `strategy` xác định **host trong batch tiến qua task như thế nào**.

Với `strategy: free` và `serial: 2`, hai host trong batch vẫn có thể tiến độc lập. Khi batch kết thúc theo quy tắc của play, Ansible mới chuyển sang batch tiếp theo. Hãy kiểm thử tổ hợp này nếu rollout yêu cầu thời điểm dừng/kiểm tra nghiêm ngặt.

## 7. order: chọn thứ tự host trong inventory

Tham số play `order` điều khiển cách chọn thứ tự host trong tập host đã được xác định. Một số giá trị thường dùng:

| Giá trị | Ý nghĩa |
| --- | --- |
| `inventory` | Theo thứ tự inventory cung cấp |
| `reverse_inventory` | Đảo thứ tự inventory |
| `sorted` | Sắp xếp theo tên host |
| `reverse_sorted` | Sắp xếp theo tên host theo chiều ngược |
| `shuffle` | Xáo trộn thứ tự |

Ví dụ:

```yaml
- name: Thu tu host co the du doan
  hosts: web
  order: sorted
  strategy: linear
  tasks:
    - name: Bao cao host
      ansible.builtin.debug:
        var: inventory_hostname
```

`order: sorted` giúp chọn host theo thứ tự tên. Nhưng điều đó **không có nghĩa** task trên host đầu tiên phải hoàn tất toàn play trước khi task trên host thứ hai chạy. Với linear, các host trong batch vẫn chạy từng task theo cơ chế đồng bộ.

Với `order: shuffle`, thứ tự có thể khác giữa các lần chạy. Không dùng shuffle khi hệ thống có quy tắc ưu tiên host cụ thể hoặc cần tái lập thứ tự triển khai.

## 8. throttle: giới hạn song song cho một task

`throttle` giới hạn số host có thể thực thi đồng thời **đối với task được áp dụng**, trong phạm vi các giới hạn song song khác như forks và batch.

Ví dụ:

```yaml
tasks:
  - name: Goi dich vu API ben ngoai voi gioi han nho
    ansible.builtin.uri:
      url: https://api.example.invalid/maintenance
      method: POST
      status_code: 200
    throttle: 1
```

`throttle: 1` yêu cầu task này chạy tối đa trên một host tại một thời điểm. Đây là ví dụ cú pháp; endpoint `example.invalid` là tên miền dành cho tài liệu, không phải dịch vụ thật.

| Cơ chế | Phạm vi giới hạn |
| --- | --- |
| `forks` | Số worker tối đa của Ansible trên playbook run |
| `serial` | Số host trong batch của play |
| `throttle` | Mức song song cho task cụ thể |

Các giới hạn phối hợp với nhau. Tăng forks không vượt qua giới hạn `serial` hoặc `throttle`; giảm throttle có thể khiến một task chạy chậm hơn nhưng bảo vệ API, database hoặc dịch vụ có giới hạn tải.

## 9. Ảnh hưởng tới lỗi và handler

### 9.1. Host lỗi không đồng nghĩa toàn play dừng ngay

Khi một host gặp task failure, Ansible thường đánh dấu host đó failed và không tiếp tục các task bình thường như host thành công. Các host khác có thể tiếp tục theo strategy và chính sách lỗi hiện tại.

Nếu yêu cầu dừng rộng hơn, xem xét các cơ chế như:

- `any_errors_fatal: true`: dừng play theo chính sách khi có lỗi fatal.
- `max_fail_percentage`: đặt ngưỡng lỗi được phép trong một play/batch theo quy tắc của Ansible.
- `block/rescue/always`: phục hồi hoặc thực hiện cleanup trong phạm vi task.
- `ignore_errors`: bỏ qua một số lỗi task để tiếp tục, nhưng không phải cách thay thế thiết kế failure policy.

Các cơ chế trên không thay thế strategy; chúng phối hợp để quyết định hệ thống phản ứng ra sao khi task lỗi.

### 9.2. Handler được xử lý theo host

Task trên `web01` changed và notify handler không có nghĩa handler cũng chạy trên `web02`. Thông báo handler được ghi nhận theo host. Với linear, handler thường được xử lý ở ranh giới handler của batch/play; với free, host có thể tiến tới điểm xử lý handler của chính nó mà không chờ các host khác cùng hoàn thành task trước.

Nếu host đã failed sau khi notify, handler thường không chạy trên host đó theo mặc định; `force_handlers` có thể thay đổi hành vi đối với handler đã được notify, nhưng không thể khắc phục host unreachable. Trước khi bật force handlers, cần hiểu liệu reload/restart sau lỗi có còn an toàn không.

### 9.3. run_once và free

`run_once: true` yêu cầu task chỉ chạy một lần trên một host được chọn theo ngữ cảnh play/batch. Với `serial`, hành vi này cần được hiểu trong phạm vi batch đang xử lý; không nên mặc định nó chỉ chạy đúng một lần cho toàn bộ mọi batch.

Ngoài ra, task `run_once` dưới strategy `free` không có ý nghĩa đồng bộ giữa host giống như khi sử dụng linear; Ansible có thể cảnh báo rằng `run_once` không được hỗ trợ theo cách mong đợi với free và task có thể được áp dụng theo host. Nếu cần thao tác đúng một lần trước rollout, hãy tách thành play riêng nhắm tới nhóm điều khiển phù hợp hoặc thiết kế cơ chế khóa/leader rõ ràng, thay vì dựa vào run_once trong free.

## 10. Những hiểu nhầm thường gặp về thứ tự

| Hiểu nhầm | Thực tế |
| --- | --- |
| Linear nghĩa là chạy hết host 1 rồi mới tới host 2 | Linear đồng bộ theo task trong batch; các host vẫn có thể chạy song song |
| Free đảo thứ tự task | Free giữ thứ tự task trên từng host nhưng host tiến độc lập |
| Host đầu inventory luôn chạy xong trước | Không thể suy ra điều đó chỉ từ thứ tự inventory |
| Tăng forks làm free nhanh vô hạn | Forks chỉ giới hạn số worker đồng thời; tài nguyên và kết nối vẫn có giới hạn |
| Serial thay thế strategy | Serial chia batch; strategy vẫn quyết định nhịp task trong batch |
| Order sorted đảm bảo triển khai tuần tự | Nó sắp xếp việc chọn host; không tự buộc hoàn thành toàn play từng host một |
| Task changed trên một host làm handler chạy mọi host | Handler chỉ chạy trên host đã notify và còn đủ điều kiện thực thi |
| Free đồng nghĩa rollout an toàn hơn | Free có thể làm các host ở những giai đoạn khác nhau; phải xét dependency |
| run_once luôn chỉ chạy một lần trong mọi strategy | Cần xét serial và strategy; với free không nên dựa vào run_once để điều phối chung |

Điểm quan trọng là tách **thứ tự chọn host**, **số host chạy đồng thời**, **ranh giới batch** và **đồng bộ giữa task**. Bốn yếu tố này thường bị trộn lẫn khi đánh giá playbook nhiều host.

## 11. Bài thực hành: quan sát linear và free trên inventory lab

Lab sau dùng các host giả lập bằng kết nối local để bạn kiểm tra cấu trúc playbook mà không cần VM từ xa. Vì mỗi host logic có thể trỏ về cùng localhost, đây là **mô phỏng luồng task**, không dùng để đo tải hoặc thời gian thực tế của nhiều máy vật lý.

### 11.1. Inventory

Tạo `inventory.ini`:

```ini
[lab]
node_a ansible_connection=local
node_b ansible_connection=local
node_c ansible_connection=local
```

### 11.2. Playbook linear.yml

```yaml
---
- name: Quan sat linear
  hosts: lab
  gather_facts: false
  strategy: linear
  order: inventory

  tasks:
    - name: Ghi nhan buoc 1
      ansible.builtin.debug:
        msg: "step=prepare host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 2
      ansible.builtin.debug:
        msg: "step=configure host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 3
      ansible.builtin.debug:
        msg: "step=verify host={{ inventory_hostname }}"
```

Với linear, bạn sẽ quan sát thứ tự logic theo bước: task prepare trên batch được xử lý trước task configure của batch, rồi đến verify. Thứ tự dòng output giữa các host có thể xen kẽ tùy cách hiển thị; điều cần quan sát là ranh giới chuyển task.

### 11.3. Playbook free.yml

```yaml
---
- name: Quan sat free
  hosts: lab
  gather_facts: false
  strategy: free
  order: inventory

  tasks:
    - name: Ghi nhan buoc 1
      ansible.builtin.debug:
        msg: "step=prepare host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 2
      ansible.builtin.debug:
        msg: "step=configure host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 3
      ansible.builtin.debug:
        msg: "step=verify host={{ inventory_hostname }}"
```

Với các task debug chạy rất nhanh, output có thể vẫn trông gần giống linear. Điều đó **không chứng minh free không hoạt động**; bạn cần task có thời lượng khác nhau trên host thật hoặc lab có độ trễ có kiểm soát để quan sát việc host nhanh tiến trước.

### 11.4. Cách quan sát khác biệt bằng độ trễ

Trên các VM Linux lab riêng biệt, có thể thêm task lệnh chỉ chờ với thời gian khác nhau:

```yaml
- name: Tao do tre rieng cho tung host
  ansible.builtin.command:
    argv:
      - sleep
      - "{{ hostvars[inventory_hostname].lab_delay | string }}"
  changed_when: false
```

Khai báo biến `lab_delay` theo từng host trong inventory, ví dụ 1, 5 và 2 giây. Lệnh `sleep` chỉ chờ, không sửa cấu hình. Task tiếp theo in thời gian và hostname để đối chiếu.

Không chạy ba host local cùng trỏ một máy để kết luận về hiệu năng thật; dùng ba VM lab riêng nếu muốn quan sát sự khác nhau giữa host. Việc output của Ansible được gom và hiển thị cũng có thể làm thứ tự dòng log không phản ánh chính xác thời điểm bắt đầu task. Để kiểm chứng chặt hơn, lưu timestamp từ từng managed node hoặc quan sát log có thời gian trên host.

### 11.5. Thử serial và throttle

Thay play bằng:

```yaml
- name: Quan sat rollout tung batch
  hosts: lab
  serial: 2
  strategy: linear
  tasks:
    - name: Bao cao batch
      ansible.builtin.debug:
        msg: "batch host={{ inventory_hostname }}"
```

Bạn có thể thêm `throttle: 1` vào một task để hạn chế số host chạy task đó cùng lúc. Quan sát rằng `serial` thay tập host của batch còn `throttle` giới hạn song song tại task.

### 11.6. Chạy kiểm tra

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini linear.yml --syntax-check
ansible-playbook -i inventory.ini linear.yml
ansible-playbook -i inventory.ini free.yml --syntax-check
ansible-playbook -i inventory.ini free.yml
```

Lab chỉ dùng `debug` và các tác vụ chờ trong ví dụ mở rộng. Không có thao tác restart dịch vụ hay chỉnh sửa file hệ thống.

## 12. Lỗi điều phối thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Playbook có vẻ chạy tuần tự dù forks lớn | Play dùng serial nhỏ, throttle thấp hoặc task có dependency | Kiểm tra play strategy, serial, task throttle và kết nối |
| Host nhanh phải chờ lâu | Strategy linear đang đồng bộ tại task hiện tại | Xác định có thật sự cần barrier; cân nhắc free cho các task độc lập |
| Free tạo trạng thái host không đồng bộ | Hành vi vốn có của strategy free | Kiểm tra dependency liên host; tách play hoặc dùng linear/serial |
| Output log không theo thứ tự inventory | Host chạy song song hoặc strategy free | Dùng timestamp và inventory_hostname để đối chiếu; không suy thời điểm chỉ từ thứ tự dòng |
| Một số host không chạy task sau | Host failed/unreachable hoặc bị loại khỏi play | Đọc task failure và trạng thái host riêng |
| Batch rollout không như mong muốn | serial, order hoặc host pattern không đúng | Chạy `--list-hosts`, kiểm tra inventory và cấu hình serial |
| Task API vẫn bị gọi đồng thời nhiều lần | Chưa giới hạn throttle hoặc forks/batch quá lớn | Dùng `throttle`, giảm forks hoặc serial |
| Handler chạy ở thời điểm khác dự kiến | Điểm flush, strategy và ranh giới batch ảnh hưởng handler | Rà notify, handler, flush_handlers và output theo host |
| run_once thực thi nhiều lần theo batch | serial chia play thành nhiều batch; task được xử lý theo batch | Tách play một lần hoặc dùng thiết kế orchestration riêng |
| Free kết hợp run_once gây cảnh báo/hành vi không như mong muốn | Strategy free không đồng bộ host để đảm bảo run_once như linear | Không dựa vào run_once trong free; tách task sang play thích hợp |
| Check mode không phản ánh thời gian hoàn thành | Check mode chỉ mô phỏng task theo hỗ trợ module | Đánh giá strategy bằng lab thực; không dùng check mode đo hiệu năng |
| Host mất kết nối giữa rollout | Lỗi mạng, SSH hoặc timeout | Kiểm tra host cụ thể; điều chỉnh timeout/retry theo nguyên nhân, không tăng forks mù quáng |

Quy trình điều tra nên theo thứ tự:

```text
Host pattern có chọn đúng host?
            |
            v
serial có chia batch như dự định?
            |
            v
strategy là linear hay free?
            |
            v
forks và throttle giới hạn ra sao?
            |
            v
Host nào đang task nào / host nào failed?
            |
            v
Handler và chính sách lỗi có ảnh hưởng?
            |
            v
Đối chiếu log có timestamp trên host
```

Không kết luận strategy sai chỉ dựa vào thứ tự output trên màn hình. Khi nhiều host thực thi đồng thời, callback có thể hiển thị kết quả theo cách khiến log xen kẽ.

## 13. Hướng dẫn chọn strategy cho triển khai thực tế

| Kịch bản | Chiến lược/gợi ý |
| --- | --- |
| Cấu hình web server trên các host có bước phụ thuộc theo giai đoạn | Linear; nếu cần giới hạn rủi ro, thêm serial |
| Thu thập fact độc lập trên số lượng host lớn | Có thể dùng free khi các bước độc lập và output không cần đồng bộ |
| Cập nhật một cluster cần luôn giữ một số node sẵn sàng | Linear + serial phù hợp để tạo batch và điểm kiểm tra; vẫn cần health check và rollback plan |
| Gọi API giới hạn tốc độ | Bổ sung throttle cho task liên quan; điều chỉnh forks/batch |
| Một công việc phải chạy đúng một lần trước rollout | Tách play riêng hoặc cơ chế leader/lock; tránh dựa vào run_once dưới free |
| Các host phải cùng hoàn thành kiểm tra trước khi phát hành giai đoạn kế | Linear trong batch hoặc tách play theo giai đoạn |
| Các host độc lập, thời gian xử lý chênh lệch lớn | Free có thể giảm thời gian chờ, sau khi xác minh không có dependency liên host |

Trước khi chọn strategy, hãy trả lời:

1. Task tiếp theo chỉ phụ thuộc kết quả trên **cùng host** hay phụ thuộc host khác?
2. Có yêu cầu tất cả host của batch hoàn tất bước trước trước khi bước tiếp theo bắt đầu không?
3. Bao nhiêu host được phép chạy đồng thời mà không làm quá tải dịch vụ?
4. Nếu một host lỗi giữa rollout, có thể tiếp tục các host còn lại hay phải dừng?
5. Handler, database migration, load balancer và health check cần được điều phối theo giai đoạn nào?
6. Có thể tái lập và quan sát thứ tự thực tế bằng log timestamp hay không?

## 14. Bài tập tự kiểm tra

**Câu 1.** Strategy nào là mặc định và đồng bộ các host trong batch theo từng task?

**Đáp án:** `linear`.

**Câu 2.** Với `strategy: free`, một host hoàn thành task 1 có cần đợi mọi host khác xong task 1 mới được chạy task 2 không?

**Đáp án:** Không. Host có thể tiến độc lập theo tốc độ của mình, miễn vẫn tuân thủ thứ tự task trên chính host đó.

**Câu 3.** `forks: 20` có nghĩa play luôn chạy đúng 20 host đồng thời không?

**Đáp án:** Không. Đây là giới hạn worker; số thực tế còn phụ thuộc số host, serial, throttle, kết nối và tài nguyên.

**Câu 4.** `serial: 2` có thay thế strategy không?

**Đáp án:** Không. Serial chia host thành batch; strategy quyết định cách host trong batch tiến qua task.

**Câu 5.** `order: sorted` có nghĩa Ansible xử lý xong toàn bộ play trên host đầu tiên rồi mới tới host thứ hai không?

**Đáp án:** Không. Nó ảnh hưởng thứ tự chọn host; với linear, task vẫn đồng bộ giữa các host trong batch.

**Câu 6.** Nếu API chỉ cho phép một yêu cầu thay đổi tại một thời điểm, dùng tham số nào để giới hạn song song cho task gọi API?

**Đáp án:** `throttle: 1`, đồng thời cân nhắc forks và serial.

**Câu 7.** Vì sao không nên dựa vào `run_once` để chạy một migration duy nhất trong play dùng free?

**Đáp án:** Free không tạo barrier đồng bộ giữa host để bảo đảm ngữ nghĩa run_once như mong muốn; nên tách play hoặc dùng cơ chế leader/lock phù hợp.

**Câu 8.** Output của free cho thấy host B in task verify trước host A. Có thể kết luận task order của playbook bị đảo không?

**Đáp án:** Không. Mỗi host vẫn giữ thứ tự task riêng; chỉ có tiến độ giữa các host khác nhau.

## 15. Checklist trước khi chọn strategy

- [ ] Đã phân tích dependency giữa các task trên cùng host và giữa các host.
- [ ] Đã quyết định có cần ranh giới đồng bộ theo task hay không.
- [ ] Đã chọn `linear` cho luồng cần đồng bộ trong batch hoặc `free` cho host độc lập.
- [ ] Đã xác định `serial` và kích thước batch phù hợp với năng lực phục vụ.
- [ ] Đã đặt `forks` phù hợp với tài nguyên control node, mạng và managed nodes.
- [ ] Đã dùng `throttle` cho task gọi hệ thống có giới hạn đồng thời khi cần.
- [ ] Đã hiểu `order` chỉ điều khiển cách chọn host, không tạo thứ tự hoàn thành toàn play từng host.
- [ ] Đã rà tác động của failure, `any_errors_fatal`, `max_fail_percentage`, handlers và `force_handlers`.
- [ ] Đã kiểm tra trường hợp `run_once` kết hợp với serial/free và tách công việc chạy một lần khi cần.
- [ ] Đã kiểm thử strategy trên inventory lab và đối chiếu log có hostname/timestamp.
- [ ] Đã thử batch nhỏ, kiểm tra health và có phương án xử lý lỗi trước khi rollout rộng.
- [ ] Không suy luận thứ tự thực thi chỉ từ thứ tự dòng output hoặc từ tên host trong inventory.

**Ghi nhớ:** `linear` đồng bộ tiến độ các host theo task trong batch; `free` cho từng host tự tiến theo tốc độ riêng. `serial` chọn quy mô rollout theo batch, `order` quyết định thứ tự chọn host, `forks` và `throttle` giới hạn mức song song. Khi tách rõ các cơ chế này và kiểm thử dependency giữa host, bạn có thể thiết kế playbook triển khai nhanh hơn mà vẫn kiểm soát được thời điểm thay đổi và rủi ro vận hành.

