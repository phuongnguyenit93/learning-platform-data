# Khởi động lại bằng reboot và chờ máy sẵn sàng trong Ansible

## 1. Vì sao reboot cần có bước chờ và xác minh?

Trong vận hành hạ tầng, một số thay đổi chỉ có hiệu lực sau khi khởi động lại máy: cập nhật kernel, nâng cấp thư viện hệ thống, thay đổi cấu hình mạng hoặc cài đặt bản vá bảo mật. Nếu playbook gửi lệnh reboot rồi lập tức chạy task tiếp theo, kết nối SSH/WinRM có thể đang mất, dịch vụ chưa khởi động xong hoặc ứng dụng chưa sẵn sàng nhận lưu lượng.

Ansible cung cấp các module chuyên dụng để điều phối vòng đời này:

- **`ansible.builtin.reboot`:** khởi động lại managed node, chờ máy tắt, khởi động trở lại và thực thi lệnh kiểm tra để xác nhận máy đã sẵn sàng theo tiêu chí của module.
- **`ansible.builtin.wait_for_connection`:** chờ kết nối Ansible tới managed node hoạt động lại và thực hiện kiểm tra end-to-end qua transport/plugin đang cấu hình.
- **`ansible.windows.win_reboot`:** module tương ứng dành cho Windows, cần collection `ansible.windows`.

Bài học thuộc chương **Hệ điều hành** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kỹ năng này kết nối việc quản lý inventory, kết nối SSH/WinRM, playbook, biến, roles/collections và kiểm tra thay đổi trước khi tác động tới nhiều máy. Mục tiêu là reboot có kiểm soát, xác định rõ điều kiện sẵn sàng và giảm rủi ro gián đoạn dịch vụ.

Sau bài học, bạn có thể:

1. Dùng `ansible.builtin.reboot` để khởi động lại Linux/Unix và xác nhận máy đã trở lại.
2. Hiểu `reboot_timeout`, `connect_timeout`, `pre_reboot_delay`, `post_reboot_delay` và `test_command`.
3. Phân biệt xác minh reboot với kiểm tra kết nối bằng `wait_for_connection`.
4. Tổ chức reboot tuần tự bằng `serial` và phạm vi host phù hợp.
5. Dùng module Windows tương ứng và thiết kế bước kiểm tra dịch vụ sau reboot.
6. Xử lý timeout, mất kết nối, quyền truy cập và các tình huống máy chưa thực sự phục vụ được ứng dụng.

## 2. Luồng reboot và xác minh máy trở lại

Một lần reboot được điều phối tốt thường có các giai đoạn:

1. Chạy task trên host hiện tại và yêu cầu hệ điều hành khởi động lại.
2. Chờ kết nối bị ngắt hoặc máy rời khỏi trạng thái hoạt động trước đó.
3. Thử kết nối lại sau khi máy khởi động.
4. Xác minh một lệnh kiểm tra trên máy có thể chạy thành công.
5. Tiếp tục các task sau khi điều kiện của module reboot được đáp ứng.

```mermaid
flowchart TD
    A["Playbook gọi ansible.builtin.reboot"] --> B["Gửi yêu cầu reboot tới managed node"]
    B --> C["Máy tắt / kết nối mất"]
    C --> D["Chờ máy khởi động trở lại"]
    D --> E{"Kết nối Ansible thành công?"}
    E -->|"Chưa"| F["Thử lại trong giới hạn timeout"]
    F --> E
    E -->|"Có"| G["Chạy test_command"]
    G --> H{"Lệnh xác minh thành công?"}
    H -->|"Chưa"| I["Tiếp tục thử lại trong giới hạn"]
    I --> G
    H -->|"Có"| J["Task reboot hoàn thành"]
    J --> K["Chạy task kiểm tra dịch vụ / ứng dụng"]
```

`ansible.builtin.reboot` đã tích hợp cơ chế chờ và xác minh reboot, do đó thông thường không cần ghép thêm lệnh shell `reboot` với một khoảng `pause` cố định. Đợi một số giây cố định không chứng minh máy đã khởi động xong: máy nhanh có thể chờ thừa, máy chậm có thể vẫn chưa sẵn sàng.

**Sẵn sàng ở cấp kết nối** cũng khác **sẵn sàng phục vụ ứng dụng**. Module reboot xác nhận máy đã khởi động và lệnh thử thành công; nó không tự chứng minh cơ sở dữ liệu đã recovery, API đã healthy hay node đã được đưa trở lại load balancer.

## 3. Dùng ansible.builtin.reboot trên Linux/Unix

### 3.1. Ví dụ tối thiểu

```yaml
---
- name: Khởi động lại các máy Linux trong nhóm web
  hosts: web
  become: true
  gather_facts: false
  tasks:
    - name: Khởi động lại máy và chờ kết nối hoạt động trở lại
      ansible.builtin.reboot:
```

`ansible.builtin.reboot` là module thuộc `ansible-core`. Tên đầy đủ FQCN được khuyến nghị để tránh xung đột với module cùng tên từ collection khác. Task cần được thực thi trên những máy thực sự được phép reboot và thường cần quyền quản trị hệ điều hành. `become: true` sử dụng cơ chế nâng quyền đã được cấu hình cho tài khoản kết nối; không tự cấp quyền nếu `sudo`/chính sách tương ứng chưa cho phép.

Trên Linux, module chọn lệnh reboot phù hợp với hệ điều hành. Không cần viết `ansible.builtin.command: cmd: reboot` rồi tự phỏng đoán thời điểm máy trở lại. Module chuyên dụng có logic xác định thời điểm boot trước và sau, chờ kết nối và xác minh trạng thái.

### 3.2. Điều chỉnh thời gian chờ

```yaml
- name: Reboot máy Linux sau khi cập nhật kernel
  ansible.builtin.reboot:
    msg: "Máy sẽ khởi động lại để hoàn tất cập nhật kernel"
    pre_reboot_delay: 0
    post_reboot_delay: 15
    connect_timeout: 10
    reboot_timeout: 900
    test_command: whoami
```

Các tham số chính:

| Tham số | Ý nghĩa |
| --- | --- |
| `msg` | Thông điệp gửi tới người dùng trên máy đích trước khi reboot, nếu nền tảng hỗ trợ |
| `pre_reboot_delay` | Thời gian chờ trước khi phát lệnh reboot |
| `post_reboot_delay` | Thời gian chờ sau lệnh reboot thành công trước khi bắt đầu xác minh máy trở lại |
| `connect_timeout` | Thời gian tối đa cho một lần thử kết nối tới managed node trước khi đóng và thử lại |
| `reboot_timeout` | Giới hạn thời gian cho việc xác minh reboot và kiểm tra lệnh thử |
| `test_command` | Lệnh chạy trên máy đã khởi động lại; module chờ tới khi lệnh trả về thành công |
| `boot_time_command` | Lệnh trả về một chuỗi nhận diện thời điểm boot để so sánh trước và sau reboot |
| `reboot_command` | Lệnh reboot tùy chỉnh, khi thực sự cần thay hành vi mặc định |
| `search_paths` | Các thư mục được tìm để xác định lệnh reboot/shutdown trên máy đích |

Mặc định, `reboot_timeout` là 600 giây. Điểm dễ nhầm là thời gian này được đánh giá **riêng cho hai giai đoạn**: xác minh máy đã reboot và xác minh `test_command` thành công. Vì vậy tổng thời gian thực tế có thể lên tới khoảng **hai lần giá trị cấu hình**, chưa kể overhead khác. Không xem `reboot_timeout: 900` là cam kết toàn bộ task chắc chắn kết thúc dưới 15 phút.

`connect_timeout` quy định một lần thử kết nối, còn `reboot_timeout` giới hạn giai đoạn xác minh. `post_reboot_delay` là thời gian chờ cố định có chủ đích sau khi lệnh reboot thành công, không thay thế cơ chế thử kết nối.

### 3.3. Lưu ý đặc biệt về pre_reboot_delay trên Linux

Theo tài liệu module, trên Linux, macOS và OpenBSD, `pre_reboot_delay` được chuyển đổi thành phút và làm tròn xuống. Giá trị dưới 60 giây được đặt thành 0. Ví dụ `pre_reboot_delay: 30` trên Linux **không đồng nghĩa chờ 30 giây**; nó có thể trở thành 0.

Trên Solaris và FreeBSD, cách xử lý có thể là giây. Vì vậy, không sao chép một giá trị delay giữa các hệ điều hành mà không kiểm tra tài liệu module và nền tảng thật. Nếu cần thông báo/chuẩn bị dài hơn, hãy tổ chức bước drain, thông báo hoặc orchestration riêng trước task reboot.

### 3.4. Chọn test_command phù hợp

Mặc định module dùng `whoami` làm lệnh thử. Nếu lệnh này chạy thành công sau khi máy khởi động lại, Ansible xem máy đã đủ khả năng thực thi một lệnh theo transport. Bạn có thể đặt lệnh khác:

```yaml
- name: Reboot và kiểm tra systemd đã hoạt động
  ansible.builtin.reboot:
    reboot_timeout: 900
    test_command: systemctl is-system-running
```

Tuy nhiên, `systemctl is-system-running` có thể trả trạng thái không phải `running` khi máy ở degraded hoặc đang khởi tạo một số unit. Chỉ dùng lệnh này nếu tiêu chí đó phù hợp chính sách môi trường. Một `test_command` tốt cần:

- Chạy nhanh, không gây thay đổi và có mã thoát thành công khi điều kiện đạt.
- Không phụ thuộc vào dịch vụ chưa được khởi động ở giai đoạn quá sớm.
- Không ghi ra secret hoặc làm thay đổi trạng thái của hệ thống mỗi lần thử.

Nếu cần xác nhận ứng dụng, nên dùng task health check sau reboot riêng thay vì biến `test_command` thành một quy trình kiểm tra quá rộng.

## 4. Dùng wait_for_connection khi cần chờ kết nối độc lập

`ansible.builtin.wait_for_connection` đợi transport của Ansible trở lại hoạt động và kiểm tra end-to-end bằng cơ chế ping tương ứng. Nó phù hợp khi một bước trước đó làm máy tạm thời mất kết nối, ví dụ:

- Tạo máy ảo mới và cần đợi SSH/WinRM sẵn sàng.
- Thay đổi giao diện mạng hoặc khởi động lại network service.
- Wake-on-LAN rồi đợi máy bật lên.
- Một module quản trị cloud đã thực hiện reboot ngoài luồng Ansible.

Ví dụ:

```yaml
- name: Chờ máy có thể được Ansible điều khiển trở lại
  ansible.builtin.wait_for_connection:
    delay: 20
    connect_timeout: 10
    sleep: 5
    timeout: 600
```

| Tham số | Ý nghĩa |
| --- | --- |
| `delay` | Đợi trước khi bắt đầu polling |
| `connect_timeout` | Giới hạn cho một lần thử kết nối |
| `sleep` | Khoảng chờ giữa các lần kiểm tra |
| `timeout` | Tổng thời gian tối đa chờ kết nối khả dụng |

`wait_for_connection` dùng kết nối/transport đang cấu hình của Ansible và module ping phù hợp để kiểm tra. Với SSH, nó không chỉ xác nhận cổng 22 mở mà kiểm tra Ansible có thể thực hiện trao đổi hợp lệ. Với Windows, module hỗ trợ transport tương ứng và cơ chế Windows ping.

### Không ghép hai module một cách máy móc

`ansible.builtin.reboot` vốn đã chờ máy tắt, trở lại và chạy `test_command`. Một chuỗi như:

```yaml
- name: Reboot máy
  ansible.builtin.reboot:

- name: Chờ kết nối lại thêm lần nữa
  ansible.builtin.wait_for_connection:
    timeout: 600
```

thường là dư thừa nếu mục đích duy nhất là chờ reboot. Tuy nhiên, một `wait_for_connection` riêng vẫn hữu ích nếu có **bước khác** sau reboot hoặc một orchestration ngoài Ansible làm thay đổi kết nối.

### Phân biệt wait_for_connection và wait_for

| Module | Chờ điều gì? | Ví dụ |
| --- | --- | --- |
| `ansible.builtin.wait_for_connection` | Ansible kết nối và thực thi kiểm tra ping trên managed node | Máy sau reboot có SSH/WinRM dùng được |
| `ansible.builtin.wait_for` | Một điều kiện cụ thể như cổng TCP mở, file xuất hiện/biến mất, nội dung khớp regex hoặc kết nối được drain | Cổng 8080 mở sau khi ứng dụng start |

Mở được cổng TCP không đảm bảo Ansible đăng nhập được; ngược lại, Ansible kết nối được không bảo đảm API của ứng dụng đã healthy. Chọn đúng tiêu chí chờ.

## 5. Playbook thực hành: reboot một máy rồi kiểm tra dịch vụ

Ví dụ dưới đây dành cho **Linux dùng systemd** và máy thử nghiệm đã được cấp quyền. Tạo inventory:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
```

`192.0.2.11` là địa chỉ tài liệu, thay bằng IP thật được phép quản lý. Playbook `reboot-web.yml`:

```yaml
---
- name: Khởi động lại web server và xác minh Nginx hoạt động
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Gửi lệnh reboot và chờ máy khởi động lại thành công
      ansible.builtin.reboot:
        msg: "Ansible đang reboot máy sau bảo trì"
        reboot_timeout: 900
        connect_timeout: 10
        post_reboot_delay: 10
        test_command: whoami
      register: reboot_result

    - name: Xác nhận module đã thực hiện reboot
      ansible.builtin.assert:
        that:
          - reboot_result.rebooted | bool
        fail_msg: "Không xác nhận được máy đã reboot"

    - name: Kiểm tra service Nginx đang hoạt động
      ansible.builtin.service_facts:

    - name: Xác nhận Nginx đã khởi động
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - ansible_facts.services['nginx.service'].state == 'running'
        fail_msg: "Máy đã kết nối trở lại nhưng Nginx chưa running"

    - name: Ghi nhận thời gian chờ reboot
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} đã reboot;
          thời gian chờ {{ reboot_result.elapsed }} giây
```

Các điểm cần hiểu:

1. Task reboot tự thực hiện chờ và xác minh kết nối; `register` giữ các trường như `rebooted` và `elapsed`.
2. `reboot_result.rebooted` cho biết module đã thực hiện reboot hay không; không nên suy ra chỉ từ trạng thái `changed`.
3. `service_facts` thu thập thông tin các service trên Linux dùng systemd. Tên unit và định dạng dữ liệu cần phù hợp nền tảng thực tế.
4. Assert cuối tách rõ **máy đã trở lại** và **dịch vụ đã chạy**. Đây là hai điều kiện khác nhau.

Ví dụ này thực sự reboot máy. Chỉ chạy trong maintenance window đã duyệt, với console hoặc cơ chế phục hồi ngoài băng nếu SSH/OS không trở lại. Không thử trên máy sản xuất đang phục vụ người dùng chỉ để học cú pháp.

## 6. Reboot nhiều máy: dùng serial và giới hạn phạm vi

Nếu inventory có nhiều web server, reboot tất cả cùng lúc có thể làm mất toàn bộ năng lực phục vụ. `serial` chia host thành các batch; Ansible hoàn thành play trên batch hiện tại trước khi chuyển sang batch tiếp theo.

```yaml
---
- name: Reboot web servers theo từng máy
  hosts: web
  become: true
  serial: 1
  max_fail_percentage: 0
  tasks:
    - name: Reboot máy trong batch hiện tại
      ansible.builtin.reboot:
        reboot_timeout: 900
        post_reboot_delay: 10

    - name: Xác nhận Nginx hoạt động sau reboot
      ansible.builtin.service_facts:

    - name: Dừng nếu Nginx không chạy
      ansible.builtin.assert:
        that:
          - ansible_facts.services['nginx.service'].state == 'running'
        fail_msg: "Nginx chưa chạy sau reboot; không tiếp tục rollout"
```

`serial: 1` giới hạn mỗi batch một host. Cần hoàn thiện task kiểm tra trên batch trước khi batch sau được tiến hành. `max_fail_percentage: 0` thể hiện không chấp nhận lỗi host trong batch theo ngưỡng của play, nhưng phải hiểu cách Ansible xác định phần trăm lỗi và chiến lược thực thi; không nên coi đây là cơ chế rollback.

Trong môi trường production thực tế, quy trình nên có thêm:

1. **Drain khỏi load balancer:** chuyển host ra khỏi pool hoặc ngừng nhận traffic trước reboot bằng API/module của hệ thống load balancer.
2. **Reboot và kiểm tra:** dùng module reboot, sau đó kiểm tra dịch vụ và endpoint.
3. **Đưa trở lại pool:** chỉ re-enable host khi health check nghiệp vụ đạt.
4. **Chuyển sang host tiếp theo:** khi node hiện tại đã phục vụ ổn định.

Không có task drain/enable load balancer trong ví dụ trên vì từng hệ thống dùng module/API khác nhau. `serial` chỉ kiểm soát số host trong batch, không tự drain traffic hoặc đánh giá sức khỏe ứng dụng.

### Giới hạn phạm vi trước khi reboot

Trước khi thực thi playbook, dùng các lệnh:

```bash
# Kiểm tra cú pháp
ansible-playbook -i inventory.ini reboot-web.yml --syntax-check

# Xác nhận những host playbook sẽ tác động
ansible-playbook -i inventory.ini reboot-web.yml --list-hosts

# Chọn một host thử nghiệm đã được cho phép
ansible-playbook -i inventory.ini reboot-web.yml --limit web01
```

`--list-hosts` không reboot máy. `--syntax-check` cũng không reboot và không chứng minh quyền sudo hoặc kết nối thật hoạt động. Khi chạy dòng cuối, playbook **sẽ gửi yêu cầu reboot**; đây không phải lệnh dry-run.

`--check` không phải cách xác minh an toàn cho thao tác reboot thật. Tài liệu module reboot không coi việc mô phỏng check mode là một cuộc reboot đã xảy ra. Không dùng recap của check mode để kết luận máy đã được khởi động lại.

## 7. Windows: sử dụng ansible.windows.win_reboot

Với Windows, dùng `ansible.windows.win_reboot` thuộc collection `ansible.windows` thay cho `ansible.builtin.reboot`. Ví dụ:

```yaml
---
- name: Khởi động lại Windows và chờ WinRM sẵn sàng
  hosts: windows
  gather_facts: false
  tasks:
    - name: Reboot máy Windows và xác minh WinRM trở lại
      ansible.windows.win_reboot:
        reboot_timeout: 1200
        pre_reboot_delay: 5
        post_reboot_delay: 20
        test_command: whoami
```

Trước khi chạy, control node cần cài collection:

```bash
ansible-galaxy collection install ansible.windows
```

Managed node Windows phải có Windows Remote Management/WinRM được cấu hình, tài khoản và phương thức xác thực hợp lệ, cổng mạng phù hợp và quyền reboot. `win_reboot` có các tham số tương tự nhưng kiểu dữ liệu/đơn vị thời gian và hành vi delay phù hợp Windows; đừng sao chép mọi giá trị từ Linux một cách mặc định.

`ansible.builtin.wait_for_connection` cũng hỗ trợ Windows thông qua transport và ping module tương ứng. Nếu mục tiêu là chờ WinRM hoạt động lại sau một thao tác ngoài module reboot, có thể dùng:

```yaml
- name: Chờ Ansible kết nối lại Windows qua WinRM
  ansible.builtin.wait_for_connection:
    delay: 20
    connect_timeout: 10
    sleep: 5
    timeout: 900
```

Không cần cài `ansible-core` hay Python trên Windows managed node chỉ để chạy module WinRM thông thường; yêu cầu thực tế phụ thuộc module/collection và cấu hình remoting đang dùng. Với Linux, phần lớn module thường yêu cầu Python tương thích ở managed node.

## 8. Tham số reboot nâng cao và các giới hạn

### boot_time_command

Module reboot cần một cách xác định máy đã khởi động lại. Mặc định, trên Linux/Unix phù hợp, `boot_time_command` đọc một định danh boot như:

```yaml
boot_time_command: cat /proc/sys/kernel/random/boot_id
```

Giá trị trước reboot và sau reboot được so sánh để xác nhận máy đã boot lại. Một lệnh tùy chỉnh phải trả về chuỗi ổn định trong cùng một lần boot nhưng thay đổi giữa hai lần boot. Nếu mỗi lần chạy lệnh trong **cùng một boot** cũng tạo ra output khác nhau (ví dụ timestamp hiện tại), module có thể kết luận sai và task không hoàn thành. Chỉ tùy chỉnh khi nền tảng hoặc môi trường ảo hóa cần cách nhận diện khác.

### reboot_command

`reboot_command` cho phép chỉ định lệnh khởi động lại tùy chỉnh. Khi đã dùng tham số này, tài liệu module xác định `pre_reboot_delay`, `post_reboot_delay` và `msg` bị bỏ qua vì module thực thi trực tiếp lệnh đã cung cấp. Vì vậy, chỉ dùng khi có lý do kỹ thuật rõ ràng và tự hiểu đầy đủ hành vi lệnh.

### search_paths

Nếu lệnh reboot nằm ở vị trí bất thường, `search_paths` cho module biết những thư mục cần tìm. Module không nhất thiết tôn trọng `PATH` của người dùng từ phiên SSH; dùng FQCN và kiểm tra đúng lệnh trên hệ điều hành đích.

### rebooted và elapsed

Sau task thành công, module trả về:

| Trường | Ý nghĩa |
| --- | --- |
| `rebooted` | Boolean cho biết máy đã được reboot |
| `elapsed` | Thời gian chờ, tính bằng giây |

Có thể đăng ký kết quả:

```yaml
- name: Reboot máy và lưu kết quả
  ansible.builtin.reboot:
    reboot_timeout: 900
  register: reboot_result

- name: Ghi nhận host đã khởi động lại
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} rebooted={{ reboot_result.rebooted }}, elapsed={{ reboot_result.elapsed }}s"
```

Không hiển thị toàn bộ kết quả nếu task hoặc biến có dữ liệu nhạy cảm. Trong tình huống reboot thông thường, hai trường này đủ để ghi nhận trạng thái cơ bản.

## 9. Các tình huống lỗi và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Không gửi được yêu cầu reboot | Tài khoản không có quyền, sudo không hoạt động hoặc lệnh reboot không có trên máy | Kiểm tra quyền quản trị, `become` và `search_paths` |
| Máy tắt nhưng không quay lại | OS boot lỗi, filesystem/kernel lỗi, hypervisor hoặc mạng không phục hồi | Dùng console ngoài băng, hypervisor console hoặc quy trình khôi phục của nền tảng |
| Máy đã boot nhưng task vẫn timeout | SSH/WinRM, DNS, firewall hoặc xác thực chưa sẵn sàng | Kiểm tra transport, `connect_timeout`, logs dịch vụ remoting và đường mạng |
| Task mất quá nhiều thời gian | `reboot_timeout` được tính riêng cho hai giai đoạn | Tính tổng ngân sách thời gian; điều chỉnh phù hợp môi trường |
| Test command liên tục thất bại | Lệnh kiểm tra không phù hợp hoặc phụ thuộc dịch vụ chưa sẵn sàng | Chọn lệnh ngắn, ổn định; tách health check ứng dụng ra sau reboot |
| Reboot trên Linux không chờ theo số giây mong muốn | `pre_reboot_delay` được đổi sang phút và làm tròn xuống trên Linux/macOS/OpenBSD | Kiểm tra quy tắc theo OS; không dùng giá trị dưới 60 giây với kỳ vọng chờ tương ứng |
| Nginx không hoạt động sau reboot | Service disabled, config lỗi hoặc phụ thuộc mạng chưa lên | Kiểm tra `service_facts`, log ứng dụng và validator cấu hình |
| Windows reboot xong nhưng không kết nối lại | WinRM chưa khởi động hoặc cấu hình firewall/authentication sai | Dùng `ansible.windows.win_reboot` và kiểm tra WinRM trên Windows |
| Tất cả node trong cụm mất dịch vụ | Reboot đồng thời, không drain load balancer hoặc batch không phù hợp | Dùng `serial`, drain/health check và rollout có kiểm soát |

### Quy trình debug theo lớp

1. **Quyền:** Ansible có quyền gửi lệnh reboot không?
2. **Hệ điều hành:** module có đúng loại cho Linux/Windows không?
3. **Kết nối:** SSH/WinRM có hoạt động trước reboot không, và cấu hình sau reboot có thể quay lại không?
4. **Ngân sách thời gian:** timeout có phù hợp tốc độ boot, cloud-init, cập nhật kernel và dịch vụ khởi tạo không?
5. **Xác minh:** test command có thể chạy ổn định ngay khi máy trở lại không?
6. **Ứng dụng:** service và endpoint thực tế đã khỏe chưa?
7. **Phạm vi:** có bao nhiêu host reboot cùng lúc, và traffic đã được drain chưa?

Nếu node không trở lại, Ansible không thể tự sửa mọi lỗi boot từ phía kết nối đã mất. Phải có đường truy cập console, serial console, hypervisor management hoặc quy trình khôi phục ngoài băng để chẩn đoán.

## 10. An toàn và vận hành trong maintenance window

Reboot là hành động gián đoạn dịch vụ. Trước khi chạy trên production, phải xác định rõ:

- **Phạm vi host:** inventory và pattern có chọn đúng máy không; tránh `hosts: all` nếu không cần.
- **Thời điểm:** maintenance window, thông báo người dùng và các phụ thuộc đã được chuẩn bị.
- **Tính sẵn sàng:** cụm có đủ node còn lại khi một node bị reboot không.
- **Drain và phục hồi traffic:** host phải được đưa khỏi load balancer trước reboot và chỉ được đưa vào lại sau health check.
- **Timeout và đường phục hồi:** đủ thời gian chờ và có quyền truy cập console nếu máy không trở lại.
- **Bảo mật:** thông điệp reboot không chứa bí mật; thông tin truy cập, log và API quản trị được bảo vệ.

Một mẫu tổ chức rollout có thể là:

```text
Kiểm tra inventory
        ↓
Drain host khỏi traffic
        ↓
Reboot một host (serial: 1)
        ↓
Chờ kết nối Ansible hoạt động
        ↓
Kiểm tra service và health endpoint
        ↓
Đưa host trở lại load balancer
        ↓
Chuyển sang host tiếp theo
```

`serial: 1` giúp giảm số máy reboot đồng thời, nhưng không bảo đảm toàn bộ cụm luôn khỏe. Nếu một host không trở lại, cần dừng rollout và điều tra thay vì cố reboot tiếp toàn bộ fleet. Có thể dùng `any_errors_fatal` hoặc chính sách failure phù hợp, kết hợp cơ chế orchestration của load balancer và monitoring.

## 11. Checklist trước khi chạy

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| Đúng module theo OS | Linux dùng `ansible.builtin.reboot`; Windows dùng `ansible.windows.win_reboot` |
| Quyền reboot hợp lệ | Tài khoản và `become`/Windows permissions được xác nhận |
| Kết nối hiện tại tốt | SSH/WinRM hoạt động, host key và chứng thực hợp lệ |
| Host pattern chính xác | `--list-hosts` cho đúng tập máy |
| Timeout phù hợp | Cân nhắc khởi tạo OS, cập nhật và thời gian chạy test command |
| Test command đúng | Lệnh xác minh ổn định, nhanh, không thay đổi trạng thái |
| Ứng dụng có health check | Task sau reboot kiểm tra dịch vụ/endpoint thực tế |
| Rollout an toàn | `serial`, drain traffic, monitoring và tiêu chí dừng |
| Có đường phục hồi | Console ngoài băng/hypervisor hoặc quy trình khôi phục |

## 12. Bài tập thực hành

Thực hiện trên máy ảo hoặc managed node thử nghiệm đã được cấp quyền; không thử reboot máy đang phục vụ dịch vụ người dùng.

1. **Đọc tài liệu module:** chạy `ansible-doc ansible.builtin.reboot` và ghi lại ý nghĩa `reboot_timeout`, `connect_timeout`, `pre_reboot_delay`, `post_reboot_delay`.
2. **Kiểm tra kết nối:** dùng `ansible.builtin.wait_for_connection` sau khi khởi động VM từ công cụ quản trị bên ngoài, quan sát thời gian `elapsed`.
3. **Reboot một Linux host:** dùng `ansible.builtin.reboot` với `reboot_timeout` phù hợp và `register` kết quả. Đọc `rebooted`, `elapsed`.
4. **Kiểm tra ứng dụng:** thêm `service_facts` hoặc `uri` sau reboot để xác nhận service/API thật sự khỏe, không chỉ kết nối SSH.
5. **Mô phỏng nhiều node:** cấu hình `serial: 1` trên inventory thử nghiệm có nhiều VM. Dự đoán trình tự thực thi và điều kiện chuyển batch.
6. **Windows:** nếu có môi trường Windows và collection `ansible.windows`, đọc tài liệu `win_reboot` và xác định các yêu cầu WinRM trước khi thực hành.
7. **Xử lý timeout:** cố ý đặt timeout ngắn trong môi trường lab rồi giải thích khác biệt giữa máy boot chậm, kết nối chưa phục hồi và test command không thành công.

**Tiêu chí hoàn thành:** bạn chọn đúng module theo hệ điều hành, giải thích được hai giai đoạn timeout, biết lúc nào cần `wait_for_connection`, và viết được một playbook reboot có giới hạn phạm vi cùng bước xác minh dịch vụ sau đó.

## 13. Tài liệu tham khảo chính thức

- [Ansible — ansible.builtin.reboot](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/reboot_module.html): tham số reboot, timeout, test command, nhận diện boot và giá trị trả về.
- [Ansible — ansible.builtin.wait_for_connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): chờ transport có thể dùng và kiểm tra Ansible ping.
- [Ansible — ansible.windows.win_reboot](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_reboot_module.html): reboot Windows qua WinRM và tham số liên quan.
- [Ansible — ansible.builtin.wait_for](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): chờ port, file, nội dung hoặc kết nối được drain.
- [Ansible — Controlling playbook execution: strategies and serial](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): giới hạn host theo batch và điều phối thực thi.
