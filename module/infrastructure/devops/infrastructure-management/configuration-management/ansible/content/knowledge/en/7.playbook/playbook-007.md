# Đọc trạng thái `ok`, `changed`, `skipped`, `failed` và `unreachable`

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Đọc kết quả từng task và phần `PLAY RECAP` của `ansible-playbook` theo từng máy được quản lý.
- Phân biệt chính xác `ok`, `changed`, `skipped`, `failed` và `unreachable`, đặc biệt là lỗi thực thi với lỗi kết nối.
- Giải thích vì sao `changed=0` là tín hiệu quan trọng khi kiểm tra tính hội tụ (*idempotency*), và vì sao `changed=1` chưa chứng minh mọi thứ hoạt động đúng.
- Tự tạo tình huống `ok`, `changed`, `skipped` và `failed` bằng playbook thử nghiệm an toàn trên `localhost`.
- Chẩn đoán nguyên nhân, chọn hành động khắc phục và hiểu tác động của `when`, `changed_when`, `failed_when`, `ignore_errors`, `ignore_unreachable` và `block/rescue` đối với kết quả báo cáo.

## 1. Vì sao cần hiểu trạng thái playbook?

Khi Ansible quản lý nhiều máy, một playbook có thể chạy cùng một task trên từng host nhưng nhận kết quả khác nhau. Chẳng hạn một task tạo thư mục cấu hình:

- Trên `web01`, thư mục đã tồn tại và đúng quyền → `ok`.
- Trên `web02`, thư mục chưa tồn tại nên module tạo mới → `changed`.
- Trên `db01`, host không đáp ứng điều kiện `when` → `skipped`.
- Trên `web03`, module có thể chạy nhưng bị từ chối quyền → `failed`.
- Trên `web04`, không thiết lập được kết nối SSH → `unreachable`.

Điểm cốt lõi: **trạng thái được xác định đối với từng task trên từng host**, và Ansible tổng hợp kết quả theo host ở cuối lượt chạy. Không nên thấy một dòng thành công rồi kết luận cả playbook đã thành công trên tất cả máy.

Trong bài này, ta giả định playbook quản lý máy Linux qua kết nối SSH, đồng thời dùng `localhost` để thực hành không phụ thuộc máy từ xa. Các nguyên tắc về trạng thái áp dụng rộng hơn, nhưng phương pháp khắc phục kết nối có thể khác khi dùng WinRM, network device hay connection plugin khác.

### Luồng thực thi và nơi xuất hiện trạng thái

```text
ansible-playbook -i inventory.yml site.yml
                 |
                 v
          Inventory + host pattern
                 |
                 v
          PLAY [Ten play]
                 |
                 v
          TASK [Ten task]
            /    |      \
         web01 web02    db01
           |      |       |
          ok   changed  skipped / failed / unreachable
                 |
                 v
          TASK tiep theo (neu host con duoc phep)
                 |
                 v
          PLAY RECAP: thong ke cho TUNG host
```

Đầu ra terminal có thể khác nhau về màu sắc, thứ tự host và bố cục tùy phiên bản Ansible, callback plugin, chiến lược thực thi và mức độ song song. Hãy nhận diện **tên task, host và kết quả**, thay vì dựa vào màu sắc.

## 2. Đọc từng dòng của một lần chạy

Ví dụ giả định cho một playbook quản lý cấu hình:

```text
PLAY [Chuan hoa may chu web] *******************************************

TASK [Dam bao thu muc cau hinh ton tai] ********************************
ok: [web01]
changed: [web02]
skipping: [db01]

TASK [Kiem tra tep cau hinh] ********************************************
fatal: [web03]: FAILED! => {"changed": false, "msg": "Permission denied"}
fatal: [web04]: UNREACHABLE! => {"changed": false, "msg": "Connection timed out"}
```

Đây là **đầu ra minh họa của một số task**, không phải toàn bộ log của một lượt chạy hoàn chỉnh.

| Dạng dòng log | Diễn giải | Điều cần lưu ý |
| --- | --- | --- |
| `ok: [web01]` | Module/task hoàn tất thành công và không báo thay đổi ở lần xử lý đó | Có thể là một task đọc dữ liệu hoặc tài nguyên đã đúng trạng thái |
| `changed: [web02]` | Module/task thành công và báo có thay đổi | Thay đổi được **báo cáo bởi module**; cần xác minh tác động thực tế |
| `skipping: [db01]` | Task hoặc một phần xử lý được bỏ qua | Thường do `when` không thỏa; đọc điều kiện để xác nhận là chủ đích |
| `fatal: [web03]: FAILED!` | Task thất bại sau khi được Ansible xử lý | Đọc `msg`, `rc`, `stderr` và điều kiện lỗi |
| `fatal: [web04]: UNREACHABLE!` | Ansible không kết nối được với host qua cơ chế đang dùng | Kiểm tra địa chỉ, cổng, tài khoản, credential, mạng và plugin kết nối |

Từ `fatal` trong log gắn với kết quả lỗi ở host đó; mặc định Ansible dừng các task tiếp theo **trên host bị lỗi**, nhưng vẫn có thể tiếp tục với các host khác. Quy tắc tiếp tục có thể đổi bởi `ignore_errors`, `ignore_unreachable`, `block/rescue` hoặc chính sách dừng cả play.

## 3. Trạng thái `ok`: task thành công, không báo thay đổi

Một task báo `ok` khi Ansible coi việc thực thi đã thành công và kết quả **không có thay đổi**. Ví dụ:

```yaml
---
- name: Kiem tra thong tin may dieu khien
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Hien thi thong bao
      ansible.builtin.debug:
        msg: "Playbook dang chay"
```

Kết quả thường gặp:

```text
TASK [Hien thi thong bao] **********************************************
ok: [localhost] => {
    "msg": "Playbook dang chay"
}
```

Module `ansible.builtin.debug` chỉ hiển thị thông tin; bình thường nó không tạo thay đổi trên host. Các module mô tả trạng thái như `file`, `copy` hoặc `package` cũng có thể trả `ok` khi trạng thái hiện tại **đã khớp** điều kiện mong muốn.

**Không suy diễn quá mức:** `ok` chỉ có nghĩa task được coi là thành công theo logic Ansible; nó không xác nhận toàn hệ thống khỏe mạnh, dịch vụ đáp ứng ứng dụng hay các task khác đã thành công.

Một chi tiết của thống kê tổng: ở `PLAY RECAP`, `ok=N` đếm các task thành công, **bao gồm cả những task báo `changed`**. Vì vậy, `ok` và `changed` không phải hai nhóm kết quả hoàn toàn loại trừ nhau trong bảng tổng hợp: `changed` là tập con của số lượt task thành công theo thống kê thông thường.

## 4. Trạng thái `changed`: Ansible báo đã thay đổi trạng thái

Các module quản lý cấu hình cố gắng đạt **trạng thái mong muốn**. Ví dụ:

```yaml
- name: Dam bao thu muc minh hoa ton tai
  ansible.builtin.file:
    path: /tmp/ansible-playbook-status-demo
    state: directory
    mode: "0755"
```

Nếu thư mục chưa tồn tại, module tạo thư mục và thường báo `changed`. Khi chạy lại với cùng cấu hình, nếu thư mục đã tồn tại và quyền phù hợp, module thường báo `ok`.

```text
Lan chay thu nhat:
  changed: [localhost]     # Tao thu muc (neu chua co)

Lan chay thu hai:
  ok: [localhost]          # Thu muc da dat trang thai mong muon
```

Đây là tín hiệu của **idempotency**: chạy lại một tác vụ hướng tới trạng thái cố định mà không tạo thay đổi không cần thiết. Tuy nhiên, một lượt chạy `changed=0` **không tự chứng minh** tất cả yêu cầu cấu hình đều đúng: tác vụ có thể không kiểm tra đầy đủ mục tiêu, đã bị bỏ qua hoặc gặp lỗi logic.

### Vì sao có task chỉ đọc mà vẫn báo `changed`?

Với `ansible.builtin.command` hoặc `ansible.builtin.shell`, Ansible thường coi việc thực thi lệnh là có thay đổi theo mặc định, kể cả khi lệnh chỉ đọc thông tin.

Ví dụ:

```yaml
- name: Doc thong tin uptime
  ansible.builtin.command: uptime
  register: uptime_result
```

Dù `uptime` chỉ đọc dữ liệu, kết quả vẫn có thể là `changed`. Nếu muốn thể hiện đúng ý định “chỉ kiểm tra”:

```yaml
- name: Doc thong tin uptime va khong bao thay doi
  ansible.builtin.command: uptime
  register: uptime_result
  changed_when: false
```

Từ khóa `changed_when` **điều chỉnh cách Ansible phân loại kết quả task**, không hoàn tác hay ngăn thay đổi hệ thống. Đặt `changed_when: false` cho một lệnh thực sự sửa dữ liệu sẽ **che mất** dấu hiệu thay đổi. Chỉ làm vậy khi đã hiểu chính xác tác động.

### Trạng thái `changed` và handler

Một task báo thay đổi có thể kích hoạt handler đã khai báo trong `notify`:

```yaml
tasks:
  - name: Cap nhat cau hinh dich vu
    ansible.builtin.copy:
      src: files/app.conf
      dest: /etc/example-app/app.conf
      mode: "0644"
    notify: Khoi dong lai dich vu

handlers:
  - name: Khoi dong lai dich vu
    ansible.builtin.service:
      name: example-app
      state: restarted
```

Đoạn trên là ví dụ cấu trúc, yêu cầu có file nguồn và dịch vụ tương ứng trên máy thật. Thông thường, handler chỉ được thông báo khi task báo `changed`, nên báo thay đổi sai có thể khiến dịch vụ khởi động lại không cần thiết. Tác vụ này cũng thường cần nâng quyền trên Linux.

## 5. Trạng thái `skipped`: task không được thực hiện

`skipped` thường xuất hiện khi điều kiện `when` trả về false:

```yaml
- name: Chi hien thi tren moi truong production
  ansible.builtin.debug:
    msg: "Day la production"
  when: environment | default('development') == 'production'
```

Nếu host không có biến `environment` hoặc biến khác `production`:

```text
TASK [Chi hien thi tren moi truong production] ************************
skipping: [localhost]
```

Một task bị bỏ qua **không tự động là lỗi**. Điều quan trọng là phân biệt “bỏ qua đúng thiết kế” với “bỏ qua do biến sai hoặc điều kiện sai”.

Các trường hợp đáng kiểm tra:

- `when` phụ thuộc biến từ inventory, `group_vars`, `host_vars` hoặc facts.
- Task dùng điều kiện theo hệ điều hành hoặc môi trường, ví dụ `ansible_facts['os_family']`.
- Một nhánh điều kiện chỉ dành cho một số host, số khác được phép bỏ qua.
- Module hoặc hành động có thể được báo skipped trong check mode nếu không hỗ trợ mô phỏng.
- Trong task có `loop`, từng phần tử có thể được xử lý hoặc bị skip theo điều kiện, vì vậy cần đọc cả `item` liên quan.

**Không đánh đồng “không xuất hiện trong log” và “skipped”.** Chẳng hạn khi dùng `--tags` hoặc `--skip-tags`, task có thể bị loại khỏi phạm vi thực thi và không hiển thị như một dòng `skipping`. Muốn chẩn đoán, xem lại tags, điều kiện và host pattern.

Khi điều kiện quá phức tạp, nên tách ra các biến có tên rõ nghĩa, kiểm tra giá trị của chúng trong môi trường thử nghiệm, và tránh hiện dữ liệu nhạy cảm qua `debug`.

## 6. Trạng thái `failed`: task đã được xử lý nhưng không thành công

`failed` thường nghĩa là Ansible có thể xử lý task nhưng module hoặc chính điều kiện của task xác định rằng công việc thất bại.

Các ví dụ:

- Không đủ quyền ghi vào một đường dẫn hệ thống.
- Module báo lỗi vì tham số, trạng thái tài nguyên hoặc phụ thuộc không phù hợp.
- Lệnh `command`/`shell` trả mã thoát khác 0 mà module coi là lỗi.
- Task `ansible.builtin.fail` được sử dụng để dừng khi điều kiện nghiệp vụ không đạt.
- Từ khóa `failed_when` được định nghĩa và đánh giá thành true.

Ví dụ cố ý tạo lỗi mà không tác động máy từ xa:

```yaml
- name: Co y bao loi de minh hoa
  ansible.builtin.fail:
    msg: "Mo phong mot tac vu that bai"
  when: demo_fail | default(false) | bool
```

Khi `demo_fail=true`, dòng kết quả điển hình:

```text
TASK [Co y bao loi de minh hoa] ***************************************
fatal: [localhost]: FAILED! => {
    "changed": false,
    "msg": "Mo phong mot tac vu that bai"
}
```

Với thiết lập mặc định, Ansible **dừng các task tiếp theo trên host thất bại** nhưng có thể tiếp tục host khác. Task lỗi trên một host không có nghĩa tất cả các host đã thất bại.

### Phân biệt `failed` với `changed`

Một task có thể đã thực hiện thay đổi rồi sau đó thất bại, hoặc module tự báo vừa `changed` vừa `failed` tùy hoàn cảnh. Vì vậy, không được suy luận “`failed` tức không có thay đổi nào xảy ra”. Khi điều tra lỗi trong triển khai, hãy kiểm tra phần việc đã hoàn tất, trạng thái thực tế và bước khôi phục trước khi chạy lại.

### `failed_when`: định nghĩa rõ tiêu chí lỗi

Đôi khi một chương trình trả mã thoát cụ thể nhưng mã đó được coi là kết quả nghiệp vụ chấp nhận được. Ví dụ:

```yaml
- name: Kiem tra gia tri theo quy uoc chuong trinh
  ansible.builtin.command: /usr/local/bin/custom-check
  register: check_result
  changed_when: false
  failed_when: check_result.rc not in [0, 3]
```

Đây là ví dụ minh họa, **không chạy được nếu không có chương trình** `/usr/local/bin/custom-check`. Nó giả định mã thoát `0` và `3` là những kết quả hợp lệ do chương trình quy định. `failed_when` kiểm soát cách báo lỗi; không làm một chương trình thất bại trở nên hoạt động đúng.

Ưu tiên dùng module chuyên dụng và điều kiện thất bại cụ thể, tránh `failed_when: false` trên mọi task để che lỗi thật.

## 7. Trạng thái `unreachable`: Ansible không thể liên lạc với host

`unreachable` là lỗi thuộc **giai đoạn kết nối/transport** giữa control node và managed node. Nó thường xuất hiện trước khi module có thể thực thi bình thường trên máy đích.

Ví dụ log:

```text
TASK [Kiem tra host] ***************************************************
fatal: [web04]: UNREACHABLE! => {
    "changed": false,
    "msg": "Failed to connect to the host via ssh: Connection timed out",
    "unreachable": true
}
```

Trong hệ thống thực, nguyên nhân có thể là:

| Nhóm nguyên nhân | Ví dụ | Kiểm tra |
| --- | --- | --- |
| Địa chỉ đích | `ansible_host` sai, DNS không phân giải | `ansible-inventory -i inventory.yml --host web04`; kiểm tra DNS |
| Đường mạng | Firewall, routing, ACL, bastion không cho phép kết nối | Thử đường đi từ **nơi thực thi Ansible** đến host |
| Cổng hoặc giao thức | `ansible_port` sai; SSH daemon không nghe; connection plugin sai | Kiểm tra cấu hình SSH/WinRM/network plugin và cổng thực |
| Xác thực | `ansible_user` sai, SSH key không được phép hoặc credential lỗi | Kiểm tra tài khoản, quyền trên host, private key/credential |
| Máy đích | Host tắt, dịch vụ kết nối chưa sẵn sàng | Kiểm tra trạng thái hệ thống từ kênh quản trị phù hợp |

Đây là cách đọc đúng bản chất:

- `failed`: task đã đến bước xử lý và không đạt tiêu chí thành công.
- `unreachable`: Ansible **không kết nối được** hoặc không thiết lập được đường thực thi tương ứng.

Không phải tất cả lỗi trên máy đích đều là `unreachable`. Ví dụ SSH đã thành công nhưng Python bị thiếu khiến module thông thường không chạy được có thể dẫn đến `failed`. Hãy đọc nội dung `msg` thay vì đoán nguyên nhân chỉ từ tên trạng thái.

Khi host bị đánh dấu `UNREACHABLE`, Ansible mặc định loại host đó khỏi danh sách host đang hoạt động cho phần còn lại của lượt chạy. Các task dành cho host khác vẫn có thể tiếp tục.

### Vì sao `ignore_errors` không giải quyết `unreachable`?

`ignore_errors: true` được thiết kế cho lỗi task có kết quả `failed`, **không xử lý lỗi kết nối không thể tới host**. Đối với tình huống host tạm thời không thể liên lạc, Ansible có `ignore_unreachable`:

```yaml
- name: Kiem tra host co the tam thoi offline
  ansible.builtin.ping:
  ignore_unreachable: true
```

Tùy chọn này cho phép play tiếp tục thử các task kế tiếp trên host unreachable; nó không sửa được DNS, mạng, SSH hay credential. Vì vậy, **không nên bật hàng loạt chỉ để làm bảng recap trông đẹp hơn**. Với host đã bị Ansible loại khỏi danh sách đang hoạt động, cơ chế `ansible.builtin.meta: clear_host_errors` có thể dùng để cho Ansible thử lại sau khi xử lý sự cố; cần hiểu tác động trước khi sử dụng.

### `block/rescue` có bắt được `unreachable` không?

Không theo cách xử lý lỗi task thông thường: `rescue` kích hoạt khi task trong `block` trả kết quả `failed`, không dùng để xử lý lỗi host không thể kết nối hoặc định nghĩa task sai. Việc host không thể truy cập cần được điều tra ở lớp inventory, network, connection plugin và credential.

## 8. Đọc `PLAY RECAP` để nhìn toàn bộ lượt chạy

Ở cuối playbook, callback mặc định thường in bảng tổng hợp theo từng host. Một ví dụ:

```text
PLAY RECAP ************************************************************
web01 : ok=8 changed=1 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
web02 : ok=7 changed=0 unreachable=0 failed=0 skipped=3 rescued=0 ignored=0
db01  : ok=2 changed=0 unreachable=1 failed=0 skipped=0 rescued=0 ignored=0
web03 : ok=4 changed=1 unreachable=0 failed=1 skipped=1 rescued=0 ignored=0
```

Đây là **số liệu giả định để học cách đọc**, không phải kết quả từ ví dụ playbook sẽ chạy bên dưới.

| Trường trong recap | Ý nghĩa thực hành |
| --- | --- |
| `ok=N` | Số lượt task thành công của host trong thống kê; **bao gồm task báo `changed`** |
| `changed=N` | Số lượt task mà module/Ansible đã báo thay đổi |
| `unreachable=N` | Số lỗi kết nối không thể tiếp cận host được thống kê |
| `failed=N` | Số lỗi task còn được ghi là thất bại theo kết quả cuối |
| `skipped=N` | Số lượt task bị Ansible báo bỏ qua |
| `rescued=N` | Số lỗi task được nhánh `rescue` xử lý thành công |
| `ignored=N` | Số lỗi task được bỏ qua theo cơ chế `ignore_errors` hoặc xử lý tương ứng |

### Đọc từng host trong ví dụ

- **`web01`:** có 8 task thành công, trong đó 1 task báo thay đổi; 2 task bị bỏ qua; không còn lỗi được báo. Cần xác minh thay đổi có đúng kỳ vọng.
- **`web02`:** 7 task thành công và không task nào báo thay đổi. Có thể đây là host đã đúng trạng thái mong muốn hoặc chỉ chạy các task đọc; cần đối chiếu với mục tiêu playbook.
- **`db01`:** có lỗi kết nối `unreachable=1`. Những task chạy thành công trước lỗi không chứng minh tác vụ toàn bộ đã xong; phải xử lý khả năng kết nối trước khi coi deployment thành công.
- **`web03`:** có lỗi task `failed=1`. Dù một số task khác đã thành công hoặc báo thay đổi, máy này vẫn cần điều tra riêng.

### Những bẫy khi đọc recap

**Bẫy 1: Cộng `ok` với `changed` để ra tổng task thành công.**  
Sai trong trường hợp thông thường vì `changed` đã được tính trong `ok`. Ví dụ `ok=8 changed=1` nghĩa là 8 lượt task thành công, trong đó 1 báo thay đổi.

**Bẫy 2: Chỉ xem dòng cuối của một host.**  
Cần tìm log task cụ thể gây lỗi hoặc gây thay đổi, nhất là khi có nhiều play trong cùng một playbook.

**Bẫy 3: Coi `skipped=0` luôn tốt hơn `skipped=4`.**  
Không đúng. Bỏ qua một nhánh chỉ chạy cho hệ điều hành khác có thể là thiết kế hợp lý. Ngược lại, bỏ qua task quan trọng vì một biến bị sai có thể khiến cấu hình không đạt mục tiêu.

**Bẫy 4: Coi `failed=0` là không có lỗi trong suốt quá trình.**  
Khi dùng `ignore_errors` hoặc `rescue`, một lỗi đã xuất hiện trong log nhưng có thể được thống kê ở `ignored` hoặc `rescued`, thay vì `failed` cuối cùng. Hãy xem cả các cột phụ.

**Bẫy 5: Coi `changed=0` là không phát sinh tác động.**  
Nếu module hay điều kiện `changed_when` báo cáo thiếu chính xác, thay đổi vẫn có thể xảy ra. Ngoài ra, trong `--check`, `changed` có thể chỉ là **dự đoán** của module về thay đổi sẽ xảy ra, chưa chắc đã áp dụng.

## 9. Thực hành: tự quan sát bốn trạng thái trên `localhost`

Bài thực hành này chạy trên máy Linux/macOS với Python và `ansible-core` phù hợp. Không cần tạo máy ảo hoặc thiết lập SSH đến máy từ xa.

### 9.1. Tạo playbook thử nghiệm

Lưu nội dung sau thành `status-demo.yml`:

```yaml
---
- name: Minh hoa cac trang thai task trong Ansible
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Buoc 1 - Hien thi thong tin
      ansible.builtin.debug:
        msg: "Bat dau kiem tra"

    - name: Buoc 2 - Dam bao thu muc minh hoa ton tai
      ansible.builtin.file:
        path: /tmp/ansible-playbook-status-demo
        state: directory
        mode: "0755"

    - name: Buoc 3 - Kiem tra lai cung trang thai
      ansible.builtin.file:
        path: /tmp/ansible-playbook-status-demo
        state: directory
        mode: "0755"

    - name: Buoc 4 - Minh hoa task bi skip
      ansible.builtin.debug:
        msg: "Dong nay khong xuat hien"
      when: false

    - name: Buoc 5 - Chi bao loi khi duoc yeu cau
      ansible.builtin.fail:
        msg: "Day la loi duoc mo phong"
      when: demo_fail | default(false) | bool
```

Ở đây:

- Bước 1 thường trả `ok`.
- Bước 2 thường trả `changed` ở lần đầu **nếu thư mục chưa tồn tại**.
- Bước 3 thường trả `ok` vì thư mục vừa được tạo và đã đúng trạng thái.
- Bước 4 trả `skipped` do `when: false`.
- Bước 5 mặc định cũng trả `skipped`. Khi truyền `demo_fail=true`, task dùng `ansible.builtin.fail` để tạo lỗi `failed` có kiểm soát.

Tác động duy nhất có chủ ý lên hệ thống trong kịch bản cơ bản là tạo hoặc chỉnh quyền thư mục `/tmp/ansible-playbook-status-demo`. Hãy dùng một môi trường thử nghiệm và đảm bảo đường dẫn này không chứa dữ liệu bạn cần giữ.

### 9.2. Kiểm tra trước khi chạy

```bash
ansible-playbook -i 'localhost,' status-demo.yml --syntax-check
ansible-playbook -i 'localhost,' status-demo.yml --list-hosts
```

Dấu phẩy trong `-i 'localhost,'` thể hiện inventory inline chỉ có host `localhost`. Trong playbook, `connection: local` yêu cầu dùng kết nối cục bộ, nên không cần dịch vụ SSH.

### 9.3. Chạy lần đầu và quan sát recap

```bash
ansible-playbook -i 'localhost,' status-demo.yml
```

Nếu thư mục chưa tồn tại, một kết quả tiêu biểu:

```text
TASK [Buoc 1 - Hien thi thong tin] ************************************
ok: [localhost] => {
    "msg": "Bat dau kiem tra"
}

TASK [Buoc 2 - Dam bao thu muc minh hoa ton tai] ***********************
changed: [localhost]

TASK [Buoc 3 - Kiem tra lai cung trang thai] **************************
ok: [localhost]

TASK [Buoc 4 - Minh hoa task bi skip] *********************************
skipping: [localhost]

TASK [Buoc 5 - Chi bao loi khi duoc yeu cau] **************************
skipping: [localhost]

PLAY RECAP ************************************************************
localhost : ok=3 changed=1 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

Giải thích: ba task thành công là bước 1, 2 và 3; trong đó bước 2 báo thay đổi. Hai task được bỏ qua là bước 4 và 5. Nếu thư mục đã tồn tại và có đúng quyền, `changed` ở bước 2 cũng có thể bằng 0.

### 9.4. Chạy lại để quan sát tính hội tụ

```bash
ansible-playbook -i 'localhost,' status-demo.yml
```

Lần thứ hai, trong điều kiện không ai thay đổi thư mục giữa các lần chạy:

```text
PLAY RECAP ************************************************************
localhost : ok=3 changed=0 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

Giá trị `changed=0` cho biết các task quản lý thư mục đã nhận thấy trạng thái mong muốn được đáp ứng. Đây là kiểm tra cơ bản cho tính lặp lại của module `file`.

### 9.5. Chủ động tạo `failed` bằng một biến

```bash
ansible-playbook -i 'localhost,' status-demo.yml \
  -e demo_fail=true
```

Bước 5 bây giờ sẽ chạy và báo lỗi giả lập. Recap điển hình, nếu thư mục vẫn đúng trạng thái:

```text
TASK [Buoc 5 - Chi bao loi khi duoc yeu cau] **************************
fatal: [localhost]: FAILED! => {"changed": false, "msg": "Day la loi duoc mo phong"}

PLAY RECAP ************************************************************
localhost : ok=3 changed=0 unreachable=0 failed=1 skipped=1 rescued=0 ignored=0
```

Lượt chạy này thường kết thúc với mã thoát khác 0 vì play có lỗi chưa được xử lý. Đây là cách an toàn để nghiên cứu `failed` và ảnh hưởng tới pipeline CI/CD mà không tạo lỗi cấu hình thật.

### 9.6. Quan sát `--check --diff`

```bash
ansible-playbook -i 'localhost,' status-demo.yml --check --diff
```

Với module hỗ trợ check mode, `changed` có thể là **thay đổi dự kiến**. Nếu thư mục chưa có, check mode có thể báo nó sẽ thay đổi nhưng không thực sự tạo thư mục, dẫn đến khác biệt giữa các task phụ thuộc nhau. Đối với `ansible.builtin.fail`, nếu bạn truyền `demo_fail=true`, nó vẫn có thể báo lỗi ở check mode. Kiểm tra thay đổi vì thế cần kết hợp đọc đầu ra với hiểu biết về khả năng hỗ trợ check mode của từng module.

## 10. Xử lý lỗi một cách có chủ đích

Có những trường hợp một task không đạt kết quả bình thường nhưng playbook vẫn có cách khắc phục. Ansible hỗ trợ các cơ chế sau, song người vận hành cần phân biệt **xử lý lỗi** với **che lỗi**.

### 10.1. `ignore_errors` chỉ dành cho lỗi task

```yaml
- name: Thu mot buoc khong bat buoc
  ansible.builtin.command: /usr/local/bin/optional-check
  ignore_errors: true
```

Nếu module thất bại theo cơ chế thông thường, task được ghi nhận đã có lỗi nhưng play có thể tiếp tục; recap có thể có `ignored=1` thay vì `failed=1` cuối cùng. Đường dẫn chương trình chỉ để minh họa. **Không dùng `ignore_errors: true` tràn lan**: lỗi cấu hình quan trọng có thể bị bỏ qua và để hệ thống ở trạng thái không nhất quán.

### 10.2. `block/rescue` để xử lý lỗi có dự tính

```yaml
- name: Thu nghiem phuong an du phong
  block:
    - name: Co y tao loi trong block
      ansible.builtin.fail:
        msg: "Mo phong loi de kiem tra rescue"

  rescue:
    - name: Ghi nhan da xu ly trong rescue
      ansible.builtin.debug:
        msg: "Da chuyen sang nhanh xu ly du phong"

  always:
    - name: Ghi nhan hoan tat vi du
      ansible.builtin.debug:
        msg: "Da ket thuc khoi xu ly"
```

Khi task trong `block` thất bại, Ansible chạy `rescue`. Nếu nhánh rescue thành công, kết quả thất bại ban đầu được xem là đã xử lý đối với việc tiếp tục chạy play; thống kê vẫn có thể ghi `rescued=1`. Nhánh `always` được dùng cho công việc cần thực hiện sau khối theo cơ chế xử lý block.

Giới hạn: `rescue` không thay thế xử lý `UNREACHABLE` hoặc định nghĩa task không hợp lệ. Việc “có rescue” cũng không tự chứng minh hệ thống đã khôi phục hoàn toàn; tác vụ cứu lỗi phải thực sự kiểm tra hoặc phục hồi trạng thái mong muốn.

### 10.3. Handler sau khi task thất bại

Nếu task trước đó đã báo `changed` và gửi `notify`, nhưng một task khác thất bại sau đó, handler thường **không được chạy trên host thất bại** theo hành vi mặc định. Có thể cân nhắc `force_handlers: true` hoặc `--force-handlers` trong tình huống có kiểm soát, nhưng một host `unreachable` vẫn có thể khiến handler không chạy được. Khi đọc log triển khai, hãy xem handler đã được thông báo và có thực thi thành công hay không.

### 10.4. Mối quan hệ với `register`, `changed_when` và `failed_when`

Khi cần xử lý kết quả của lệnh, có thể dùng:

```yaml
- name: Doc thong tin khong thay doi cau hinh
  ansible.builtin.command: uptime
  register: uptime_result
  changed_when: false

- name: Hien thi ma thoat va stdout
  ansible.builtin.debug:
    msg:
      - "rc={{ uptime_result.rc }}"
      - "stdout={{ uptime_result.stdout }}"
```

`register` lưu kết quả; các thuộc tính thường gặp ở module chạy lệnh gồm `rc`, `stdout`, `stderr`, `changed` và `failed`. Không phải module nào cũng trả cùng bộ khóa. `changed_when` quyết định khi nào báo thay đổi và `failed_when` quyết định khi nào coi task thất bại; cả hai phải phản ánh **tiêu chí thực tế** chứ không dùng để làm đẹp báo cáo.

## 11. Quy trình đọc kết quả khi vận hành nhiều máy

Một quy trình thực tế giúp hạn chế bỏ sót lỗi:

1. **Xác nhận host đích trước khi chạy:** dùng `ansible-inventory --graph`, `ansible-inventory --host` và `ansible-playbook --list-hosts` để kiểm tra inventory, biến kết nối và phạm vi.
2. **Đọc lần lượt các task báo `FAILED!` hoặc `UNREACHABLE!`:** ghi rõ host, tên task, thông báo lỗi và loại sự cố. Không chỉ nhìn tổng số.
3. **Đối chiếu `changed` với thay đổi dự kiến:** số `changed` lớn có thể hợp lý trong lần cài đặt đầu; vẫn cần xác minh cấu hình và kết quả ứng dụng.
4. **Rà soát `skipped` ở những task quan trọng:** tìm điều kiện `when` hoặc dữ liệu đầu vào khiến task bị bỏ qua.
5. **Đọc toàn bộ `PLAY RECAP` theo host:** ưu tiên xử lý `unreachable>0` và `failed>0`; xem cả `rescued`/`ignored` để biết lỗi nào đã được xử lý hoặc bỏ qua.
6. **Chỉ chạy lại sau khi xác định nguyên nhân và phạm vi ảnh hưởng:** dùng `--limit` để kiểm soát nhóm host, và `--check --diff` khi module hỗ trợ để dự đoán thay đổi.

Ví dụ trước khi chạy playbook triển khai:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml site.yml --list-hosts
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --check --diff
```

Các lệnh trên giúp quan sát cấu hình và kiểm tra trước, nhưng `--syntax-check` không xác minh kết nối, còn `--check` không mô phỏng hoàn hảo mọi module. Với job thật trên nhiều host, log hoặc hệ thống điều phối như Automation Controller cần lưu rõ phiên bản playbook/collection, inventory, thời điểm, người chạy và kết quả.

Khi cần chi tiết hơn về lỗi, dùng `-v` hoặc `-vvv` có kiểm soát. Tránh ghi hoặc chia sẻ mật khẩu, token và các giá trị nhạy cảm trong log; sử dụng Vault, credential store và `no_log: true` đúng chỗ. `no_log` làm giảm thông tin hiện trong log của task nhưng không thay cho quản lý bí mật đầy đủ.

## 12. Câu hỏi tự kiểm tra

**1. Một host có `ok=10 changed=2`. Có phải 12 task đã chạy thành công?**  
Không. Theo thống kê thông thường, 2 task báo thay đổi nằm trong 10 task thành công.

**2. Playbook có `changed=0` trên tất cả host, vậy có chắc hệ thống đúng trạng thái không?**  
Chưa chắc. Cần kiểm tra các task có thực sự bao phủ yêu cầu, có bị skipped hay không và mô-đun có báo thay đổi chính xác không.

**3. Khi gặp `UNREACHABLE!`, nên kiểm tra gì trước khi sửa logic playbook?**  
Kiểm tra inventory, `ansible_host`, `ansible_user`, `ansible_port`, kết nối mạng, SSH/WinRM, credential và plugin kết nối.

**4. Vì sao `ignore_errors: true` không phải cách đúng để xử lý host tắt máy?**  
Vì đó là lỗi `unreachable` ở tầng kết nối; `ignore_errors` chỉ xử lý lỗi task được báo `failed`.

**5. Một task dùng `command: uptime` báo `changed`. Điều này chứng minh máy đã đổi cấu hình chưa?**  
Không. Module `command` có thể báo thay đổi do đã chạy lệnh. Có thể dùng `changed_when: false` cho tác vụ chỉ đọc sau khi xác nhận tác động.

**6. Task hiện `skipping: [web02]`, có phải playbook đã thất bại?**  
Không. Cần kiểm tra `when` và dữ liệu liên quan để biết việc bỏ qua có đúng thiết kế không.

**7. Một host có `failed=0 rescued=1` nghĩa là không có lỗi xảy ra?**  
Không. Đã có lỗi task được nhánh `rescue` xử lý; cần xem log để hiểu nguyên nhân và hiệu quả khắc phục.

**8. Sau khi tạo thư mục bằng module `file`, chạy lại và thấy `ok`. Kết luận hợp lý nhất là gì?**  
Ở thời điểm chạy lại, module nhận thấy thư mục và các thuộc tính được yêu cầu đã đúng trạng thái. Đây là tín hiệu của hành vi idempotent đối với tác vụ này.

## Tài liệu chính thức để đọc thêm

- [Creating a playbook — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_playbook.html): cấu trúc kết quả task, ví dụ `PLAY RECAP` và cách chạy.
- [Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `ignore_errors`, `ignore_unreachable`, `changed_when`, `failed_when` và handlers.
- [Blocks — Handling errors with blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always` và giới hạn xử lý lỗi.
- [Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): mối liên hệ giữa `changed`, `notify` và handler.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): cách diễn giải thay đổi dự kiến trước khi áp dụng.
- [Ansible playbooks — Desired state and idempotency](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): trạng thái mong muốn và ý nghĩa việc chạy lại.
