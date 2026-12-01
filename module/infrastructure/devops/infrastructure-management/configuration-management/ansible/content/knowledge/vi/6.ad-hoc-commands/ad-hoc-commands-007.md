# Nhận diện khi tác vụ ad hoc cần chuyển thành playbook có kiểm soát

Trong Ansible, **lệnh ad hoc** giúp thực hiện một tác vụ trực tiếp từ terminal mà không cần viết playbook. Bạn có thể kiểm tra kết nối, xem thông tin hệ thống, kiểm tra trạng thái dịch vụ hoặc thực hiện một thay đổi nhỏ trên những máy được chọn. Cách làm này rất hữu ích khi xử lý sự cố hoặc khám phá một môi trường mới.

Tuy nhiên, khi một thao tác bắt đầu được lặp lại, ảnh hưởng nhiều máy, cần nhiều bước phụ thuộc nhau hoặc phải được kiểm tra và phê duyệt, việc tiếp tục dựa vào lịch sử terminal sẽ làm tăng rủi ro. Khi đó, nên **chuyển quy trình thành playbook có kiểm soát**: mô tả rõ trạng thái cần đạt, lưu mã nguồn để review, giới hạn phạm vi triển khai, kiểm tra trước khi chạy và ghi lại kết quả.

Bài thuộc chương **Lệnh ad hoc** của lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Mục tiêu là nhận diện đúng **điểm chuyển đổi** từ thao tác tức thời sang quy trình lặp lại được, sau đó thực hành chuyển một thay đổi cấu hình sang playbook sử dụng inventory, module, biến Jinja2, handler và các biện pháp kiểm soát. Đây cũng là nền tảng để mở rộng dần sang roles, collections, Ansible Vault và vận hành nhiều máy nhất quán.

## 1. Lệnh ad hoc làm gì và giới hạn ở đâu?

Cú pháp phổ biến:

```bash
ansible <host-pattern> -i <inventory> -m <module> -a '<module-arguments>' [options]
```

Trong đó:

- `<host-pattern>` là host hoặc group được chọn từ inventory, ví dụ `web01` hoặc `webservers`.
- `-i` chỉ định nguồn inventory.
- `-m` chỉ định module, ví dụ `ansible.builtin.command`, `ansible.builtin.service` hoặc `ansible.builtin.apt`.
- `-a` truyền tham số tới module.
- Những tùy chọn như `--limit`, `-b` / `--become` và `--check` giúp kiểm soát phạm vi, quyền thực thi và việc dự đoán thay đổi.

Ví dụ, dùng một lệnh **chỉ đọc** để xem thời gian hoạt động của host thử nghiệm:

```bash
ansible -i inventories/staging/hosts.yml webservers \
  -m ansible.builtin.command -a 'uptime' \
  --limit web01
```

Nếu cần kiểm tra kết nối Ansible đến nhóm máy:

```bash
ansible -i inventories/staging/hosts.yml webservers \
  -m ansible.builtin.ping
```

`ansible.builtin.ping` kiểm tra khả năng kết nối và thực thi module Ansible trên máy đích; đây không phải phép kiểm tra ICMP ping. Các lệnh trong bài được trình bày theo shell Bash; trên PowerShell, cần điều chỉnh cách nối dòng và quoting.

### Khi nào ad hoc phù hợp?

| Tình huống | Ví dụ | Lý do |
| --- | --- | --- |
| Chẩn đoán tức thời | `uptime`, kiểm tra dung lượng hoặc dịch vụ | Cần đọc trạng thái nhanh, ít bước |
| Kiểm tra đường kết nối | `ansible.builtin.ping` tới một group | Xác minh inventory, SSH và môi trường thực thi |
| Khám phá thông tin | Gọi `ansible.builtin.setup` có chọn lọc | Lấy facts để điều tra, không đổi cấu hình |
| Khắc phục sự cố đơn lẻ có chủ đích | Khởi động lại một dịch vụ trên đúng một máy | Có thể cần hành động ngay theo quy trình sự cố |
| Thử một module trong lab | `ansible.builtin.file` trên một máy dùng để học | Kiểm chứng cách module hoạt động trước khi tự động hóa |

Ad hoc **không mặc nhiên không an toàn hay không idempotent**. Lệnh ad hoc dùng các module Ansible như playbook; module `file` với `state: directory` vẫn có thể idempotent. Khác biệt chính là **khả năng mô tả, lưu giữ, tổ chức, review và kiểm soát một quy trình nhiều bước**.

Ví dụ một lần restart khi sự cố:

```bash
ansible -i inventories/staging/hosts.yml web01 \
  -m ansible.builtin.service \
  -a 'name=nginx state=restarted' -b
```

Đây là thao tác có tác dụng phụ: `state=restarted` yêu cầu restart ngay cả khi dịch vụ đang chạy. Trong tình huống cần khắc phục sự cố, hành vi này có thể hợp lý. Nhưng nếu phải chạy lệnh đó mỗi ngày, cần tìm nguyên nhân và mô tả **trạng thái mong muốn** thay vì biến việc restart lặp đi lặp lại thành quy trình mặc định.

## 2. Dấu hiệu cho thấy đã đến lúc chuyển sang playbook

Một thay đổi cần được đưa vào playbook khi **việc quản lý cách thực hiện** quan trọng ngang với kết quả tức thời. Những dấu hiệu dưới đây đáng xem xét cùng nhau:

| Dấu hiệu | Biểu hiện cụ thể | Điều cần có ở playbook |
| --- | --- | --- |
| **Lặp lại** | Cùng chuỗi lệnh được chạy mỗi tuần hoặc mỗi lần triển khai | Một định nghĩa phiên bản hóa và có thể chạy lại |
| **Nhiều host** | Phải cập nhật 10, 50 hoặc hàng trăm máy | Chọn group chính xác, giới hạn và triển khai theo đợt |
| **Nhiều bước phụ thuộc** | Cài gói → ghi cấu hình → kiểm tra → reload | Thứ tự task, handler và điều kiện rõ ràng |
| **Rủi ro gián đoạn** | Đổi cấu hình proxy, SSH, firewall, database | Kiểm tra trước, canary, theo dõi và phương án khôi phục |
| **Cần chứng cứ thay đổi** | Muốn biết ai đề xuất, thay gì, dùng cấu hình nào | Git, code review, log và kết quả thực thi |
| **Khác nhau theo môi trường** | Dev, staging, prod dùng cùng logic nhưng khác biến | Inventory/group vars/host vars và template Jinja2 |
| **Xử lý lỗi, thử lại** | Máy A thành công, máy B thất bại giữa chừng | Task idempotent, cơ chế quan sát, xử lý lỗi có mục đích |
| **Có bí mật** | Lệnh chứa mật khẩu API, token, dữ liệu nhạy cảm | Ansible Vault/secret manager, giới hạn log bằng `no_log` |
| **Nhiều người cùng vận hành** | Mỗi kỹ sư có một phiên bản lệnh riêng | Quy trình chung, tài liệu và quyền phê duyệt |
| **Cần đảm bảo trạng thái lâu dài** | Người khác sửa cấu hình, phải đưa hệ thống trở lại chuẩn | Module khai báo trạng thái, nguồn cấu hình chuẩn |

### Một quy tắc ra quyết định thực tế

Đây là **heuristic vận hành**, không phải quy định kỹ thuật của Ansible:

1. **Thao tác chỉ đọc, thực hiện một lần, đích rất hẹp:** thường tiếp tục dùng ad hoc.
2. **Thao tác ghi cấu hình lặp lại hoặc bao gồm nhiều bước:** mặc định cân nhắc chuyển sang playbook.
3. **Thao tác có tác động lớn, cần review, phê duyệt hoặc kế hoạch khôi phục:** đưa vào playbook hoặc một quy trình tự động hóa được quản lý ngay cả khi chỉ chạy một lần.
4. **Lệnh khẩn cấp trong sự cố:** có thể chạy ad hoc theo quyền hạn và quy trình ứng cứu; sau sự cố, đánh giá có cần một playbook/runbook được kiểm soát cho lần sau hay không.

Một thao tác **chưa từng lặp lại** vẫn có thể bắt buộc phải được lập thành playbook nếu thay đổi quá rộng hoặc quá rủi ro. Ngược lại, không cần viết playbook chỉ để hỏi một máy “đã chạy bao lâu?” một lần.

### Sơ đồ quyết định

```text
Đã biết rõ nhóm host và mục đích?
      │
      ├── Chưa → Kiểm tra inventory, tác động và quyền trước
      │
      └── Rồi
           │
           ├── Chỉ đọc, thao tác đơn giản, một lần?
           │      └── Có → Ad hoc thường phù hợp
           │
           └── Có thay đổi hệ thống?
                  │
                  ├── Lặp lại / nhiều bước / nhiều host?
                  ├── Có rủi ro gián đoạn / khó hoàn nguyên?
                  ├── Cần review, audit hoặc phê duyệt?
                  └── Cần biến theo môi trường hay bí mật?
                         │
                         └── Có ít nhất một yếu tố đáng kể
                                   ↓
                         Playbook có kiểm soát
                         + preflight + review
                         + kiểm tra + phạm vi
                         + quan sát/khôi phục
```

## 3. Vì sao chuỗi lệnh ad hoc khó duy trì?

Giả sử một nhóm cần đổi tham số `worker_connections` trong cấu hình Nginx trên nhiều máy. Ban đầu người vận hành dùng lệnh shell sửa trực tiếp rồi restart dịch vụ:

```bash
# Ví dụ minh họa cách làm rủi ro; không chạy trên production.
ansible -i inventories/staging/hosts.yml webservers \
  -b -m ansible.builtin.shell \
  -a "sed -i 's/worker_connections 768;/worker_connections 1024;/' /etc/nginx/nginx.conf"

ansible -i inventories/staging/hosts.yml webservers \
  -b -m ansible.builtin.service \
  -a 'name=nginx state=restarted'
```

Các vấn đề không dễ nhìn thấy ngay:

- Nếu file có `worker_connections 512;` hoặc có khoảng trắng khác, `sed` có thể không thay đổi gì nhưng lệnh vẫn trả exit code thành công.
- `ansible.builtin.shell` thường không thể tự suy ra thay đổi thật từ câu lệnh; báo cáo `changed` có thể không phản ánh cấu hình đã đạt mục tiêu.
- Không kiểm tra cú pháp Nginx trước khi áp dụng nội dung, có thể làm dịch vụ không khởi động hoặc reload được.
- Lệnh restart chạy trên mọi host, kể cả host không thay đổi cấu hình, có thể gây gián đoạn thừa.
- Nếu nửa nhóm thành công còn nửa nhóm lỗi, người vận hành phải tự đối chiếu trạng thái từng host.
- Không có file trong Git để review chính xác ý định, tham số, phạm vi hoặc lý do triển khai.
- Lần sau một thành viên có thể sao chép lệnh cũ với inventory hoặc giá trị sai.

Lưu hai dòng này vào script Bash có thể cải thiện chút ít khả năng tái sử dụng, nhưng **vẫn chưa tự giải quyết** vấn đề nhận biết trạng thái, validate, xử lý lỗi, thay đổi theo nhóm và khả năng review từng bước. Một playbook được thiết kế đúng sẽ cho phép đưa các yếu tố đó vào quy trình.

## 4. Biến lệnh tức thời thành trạng thái mong muốn

Bước đầu tiên của việc chuyển đổi là diễn đạt lại câu lệnh theo **kết quả cần duy trì**, thay vì mô tả thao tác thủ công.

| Mệnh lệnh thao tác | Trạng thái mong muốn thích hợp |
| --- | --- |
| `apt install nginx` | Gói `nginx` đã được cài: `state: present` |
| `mkdir /opt/app` | Thư mục tồn tại với quyền/owner xác định |
| `sed -i ... nginx.conf` | Tham số cấu hình có đúng một giá trị được quản lý |
| `systemctl start nginx` | Dịch vụ đang chạy: `state: started` |
| `systemctl restart nginx` mỗi lượt | Dịch vụ chạy; chỉ reload/restart khi thay đổi liên quan đòi hỏi |
| `echo ... >> /etc/file` | Nội dung đích hiện diện đúng và không bị nối trùng |

Có hai tính chất cần phân biệt:

- **Idempotence:** sau khi task đạt đích trong cùng điều kiện đầu vào, chạy lại không tiếp tục gây thay đổi không cần thiết. Có thể minh họa bằng `T(T(S)) = T(S)`.
- **Hội tụ:** từ trạng thái ban đầu chưa đúng, việc chạy các task đưa hệ thống về trạng thái mong muốn. Một task có thể “không đổi gì” mỗi lần nhưng vẫn không hội tụ nếu kiểm tra sai điều kiện thực tế.

Để đạt hai tính chất đó, ưu tiên module chuyên dụng như `ansible.builtin.apt`, `ansible.builtin.file`, `ansible.builtin.lineinfile`, `ansible.builtin.template` và `ansible.builtin.service`. Các module `command` và `shell` chỉ nên dùng khi không có cách khai báo trạng thái phù hợp, hoặc khi đã có guard/kiểm tra trạng thái đáng tin cậy.

Trong trường hợp cấu hình phức tạp, quản lý toàn bộ file bằng `template` có thể phù hợp hơn thay đổi từng dòng bằng `lineinfile`. Lựa chọn phụ thuộc quyền sở hữu nội dung file và nguy cơ ghi đè cấu hình do thành phần khác quản lý.

## 5. Ví dụ chuyển đổi: quản lý cấu hình Nginx bằng playbook

Ví dụ dưới đây giả định:

- Các máy thuộc nhóm `webservers` đều dùng Debian/Ubuntu, có Nginx hoặc được phép cài Nginx.
- File `/etc/nginx/nginx.conf` có block `events` và dòng `worker_connections` nằm trên một dòng riêng như cấu trúc thông dụng.
- Tài khoản điều khiển có quyền SSH và được phép dùng `become: true`.
- Bạn thử nghiệm trên môi trường staging với một máy trước khi triển khai cho các máy khác.
- Bạn đã xác định giá trị `1024` phù hợp tải và tài nguyên; đây chỉ là tham số minh họa, không phải khuyến nghị tuning chung.

### 5.1. Đặt phạm vi host trong inventory

Tệp `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: deploy
```

Các IP trên thuộc dải dùng cho tài liệu; thay bằng địa chỉ thực của môi trường thử nghiệm. Để phân biệt staging và production, tổ chức thường đặt inventory và biến theo môi trường riêng biệt. Đừng ngầm dựa vào inventory mặc định nếu thao tác có rủi ro.

### 5.2. Viết playbook

Tạo `playbooks/manage-nginx.yml`:

```yaml
---
- name: Quản lý cấu hình Nginx trên nhóm web
  hosts: webservers
  become: true
  gather_facts: true
  serial: 1

  vars:
    nginx_worker_connections: 1024

  pre_tasks:
    - name: Xác minh máy thuộc họ Debian
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "Ví dụ này chỉ áp dụng cho Debian/Ubuntu"

  tasks:
    - name: Bảo đảm Nginx đã được cài
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Bảo đảm worker_connections đúng giá trị mong muốn
      ansible.builtin.lineinfile:
        path: /etc/nginx/nginx.conf
        regexp: '^\s*worker_connections\s+'
        line: "    worker_connections {{ nginx_worker_connections }};"
        insertafter: '^\s*events\s*\{'
        backup: true
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Nạp lại cấu hình Nginx

    - name: Bảo đảm Nginx đang chạy và được bật khi khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Nạp lại cấu hình Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**Cách các thành phần kiểm soát hoạt động:**

1. `hosts: webservers` giới hạn play vào group máy web; `serial: 1` triển khai từng host một trong nhóm, giúp giảm phạm vi lỗi đồng thời. Việc ứng dụng còn phục vụ được hay không vẫn phụ thuộc kiến trúc load balancer, health check và năng lực dự phòng.
2. `pre_tasks` kiểm tra họ hệ điều hành trước khi gọi module quản lý gói phù hợp. Nếu nhóm có nhiều hệ điều hành, cần tổ chức xử lý theo distro hoặc dùng module/package phù hợp.
3. `apt: state: present` bảo đảm gói Nginx có mặt mà không tự nâng lên bản mới nhất mỗi lượt.
4. `lineinfile` chỉnh đúng dòng tham số theo biểu thức chính quy; `{{ nginx_worker_connections }}` là giá trị biến được render qua Jinja2. Việc chèn mới giả định block `events` có bố cục như đã nêu.
5. `validate: '/usr/sbin/nginx -t -c %s'` yêu cầu kiểm tra một tệp cấu hình ứng viên trước khi thay tệp thật. Cần bảo đảm Nginx trên máy đích hỗ trợ kiểu kiểm tra này, đường dẫn binary đúng, các file `include` hiện diện và kiểm tra thử trên staging.
6. `backup: true` tạo bản sao dự phòng tệp gốc khi thay đổi theo hỗ trợ của module; **không tự động rollback** khi các bước về sau thất bại.
7. `notify` chỉ thông báo handler khi task chỉnh cấu hình báo thay đổi. Handler reload được gọi theo cơ chế xử lý handler, thường ở cuối phần task của batch; trong một batch, nhiều lần notify cùng handler vẫn chỉ kích hoạt một lượt. Nếu nội dung đã đúng, không có reload thừa.
8. `service: state: started` duy trì trạng thái đang chạy, khác với `state: restarted` luôn chủ động khởi động lại.

### Lưu ý khi áp dụng ví dụ

Đây là bài tập về **nhận diện và tổ chức thay đổi**. Trước khi dùng trên production, cần xác minh cấu trúc file Nginx thực tế, các vị trí có thể chứa `worker_connections` và chính sách tuning hiện hành. `lineinfile` chỉ kiểm soát một dòng; nếu file có nhiều block, nhiều dòng trùng hoặc cú pháp khác, nên chuyển sang template được quản lý toàn bộ hoặc logic kiểm tra rõ ràng.

Kiểm tra cú pháp bằng `nginx -t` giúp tránh một nhóm lỗi cấu hình, nhưng không chứng minh rằng hiệu năng, routing hoặc ứng dụng phía sau vẫn hoạt động đúng. Một thay đổi production cần thêm kiểm tra sức khỏe, metric và phương án khôi phục phù hợp.

## 6. Quy trình triển khai có kiểm soát

Một playbook tồn tại trong Git chưa đủ để đảm bảo an toàn. Cần có luồng vận hành thống nhất từ lúc viết đến khi xác nhận kết quả.

### Bước 1: Đưa mã nguồn và đầu vào vào quản lý phiên bản

Lưu playbook, inventory và biến không nhạy cảm trong repository được review. Tách các giá trị theo môi trường qua `group_vars`/`host_vars` hoặc một cơ chế cấu hình rõ ràng. Với mã dùng chung nhiều playbook, cân nhắc tổ chức thành **role**; các module/plugin/role từ bên ngoài thường được phân phối qua **collections** với phiên bản được kiểm soát.

Đối với mật khẩu, token hoặc khóa bí mật, dùng **Ansible Vault** để mã hóa file biến lưu trữ hoặc secret manager thích hợp. Không truyền bí mật trực tiếp trong lệnh ad hoc vì có thể lưu vào shell history, process arguments hoặc log. Cả playbook cũng cần `no_log: true` tại các task nhạy cảm để giảm nguy cơ lộ giá trị khi thực thi.

### Bước 2: Xác nhận inventory và phạm vi ảnh hưởng

Các lệnh dưới đây chạy từ gốc dự án có cấu trúc như ví dụ:

```bash
ansible --version
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --list-hosts
```

`ansible --version` cho biết file `ansible.cfg` đang được sử dụng. `--graph` cho biết các host/group inventory đã parse; `--list-hosts` giúp xác nhận playbook thực sự chọn máy nào. Đây là bước đặc biệt quan trọng khi có nhiều nguồn inventory động/tĩnh và nhiều môi trường.

### Bước 3: Kiểm tra cú pháp và xem trước thay đổi

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml \
  --limit web01 --check --diff
```

`--syntax-check` phát hiện nhiều lỗi cấu trúc playbook. `--check` cố dự đoán thay đổi, `--diff` hiển thị chênh lệch cho các module hỗ trợ. Chúng **không thay thế chạy thật**: nếu gói Nginx chưa cài, task tiếp theo kiểm tra file cấu hình có thể thất bại ngay trong check mode vì việc cài gói chỉ được giả lập. Một số module cũng không hỗ trợ check mode hoặc diff đầy đủ.

Với dữ liệu nhạy cảm, cân nhắc không bật `--diff` hoặc dùng `no_log` cho task xử lý secret để tránh thông tin bị ghi vào log CI.

### Bước 4: Chạy trên một host thử nghiệm

Sau khi review thay đổi, thử trên host đầu tiên trong staging:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --limit web01
```

Quan sát: task nào báo `ok`, task nào báo `changed`, có lỗi nào không, cấu hình Nginx có hợp lệ không, dịch vụ có hoạt động đúng chức năng không. Nếu môi trường có HTTP endpoint hoặc cơ chế health check, xác minh thêm kết quả từ bên ngoài host.

### Bước 5: Mở rộng có giới hạn và quan sát

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --limit webservers
```

Do playbook khai báo `serial: 1`, Ansible xử lý theo batch một host. Tuy vậy, `serial` không tự rút host khỏi load balancer, không tự kiểm tra mức dự phòng và không tự rollback. Quy trình triển khai nhiều host có thể cần thêm task drain/enable load balancer, health check sau mỗi batch hoặc sự điều phối từ CI.

Với production, nên có bản cấu hình/commit đã review, xác nhận ticket hoặc phê duyệt theo quy trình tổ chức, giới hạn số máy thử nghiệm, theo dõi lỗi và một phương án khôi phục rõ ràng. `--limit` hữu ích cho canary; còn `serial` quản lý mức độ tuần tự bên trong playbook.

### Bước 6: Chạy lại để kiểm tra idempotence và độ hội tụ

Sau lần chạy thành công, chạy lại playbook với cùng đầu vào và không có tác động bên ngoài:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --limit webservers
```

Nếu đã đạt trạng thái mong muốn, các task quản lý gói, dòng cấu hình và dịch vụ thường báo `ok`, handler không bị gọi. Khi một người sửa file ngoài quy trình, lượt chạy sau có thể báo `changed` để khôi phục cấu hình chuẩn — điều này **không vi phạm idempotence**, vì trạng thái đầu vào đã khác.

`changed=0` trong phần recap là **tín hiệu hữu ích**, nhưng chưa chứng minh mọi điều kiện nghiệp vụ đã đúng. Cần kiểm tra cấu hình đích, dịch vụ và health check thật, đặc biệt khi module hoặc biểu thức `changed_when` có thể báo sai trạng thái.

## 7. Phê duyệt, nhật ký và khả năng khôi phục

Một quy trình có kiểm soát thường cần trả lời được: **Ai yêu cầu thay đổi? Thay đổi gì? Chạy ở đâu? Khi nào? Bằng phiên bản nào? Kết quả thế nào? Có cách khôi phục không?**

| Kiểm soát | Cách áp dụng thực tế |
| --- | --- |
| Version control | Lưu playbook, template, biến không bí mật và inventory trong Git |
| Code review | Kiểm tra ý định, modules, điều kiện, host pattern và thao tác có tác dụng phụ |
| Phạm vi thực thi | Ghi rõ `-i`, `--limit`, chiến lược triển khai theo batch |
| Kết quả có thể truy vết | Lưu commit/tag, người duyệt, lệnh thực thi và recap đã lọc dữ liệu nhạy cảm |
| Preflight | Kiểm tra cú pháp, inventory, host count, precondition và check mode |
| Post-deploy | Kiểm tra service, API/health endpoint, metric hoặc yêu cầu nghiệp vụ |
| Khôi phục | Giữ bản config trước thay đổi, phiên bản artifact cũ và hướng dẫn rollback |
| Quản lý secret | Vault hoặc secret manager; hạn chế quyền và log đầu ra |

**Rollback không phải đặc tính tự có của playbook.** Một số thay đổi có thể đảo ngược bằng cách khôi phục file hoặc phiên bản gói; nhưng thay đổi schema cơ sở dữ liệu, xóa tài nguyên hoặc chuyển dữ liệu có thể không đảo ngược đơn giản. Trước khi viết task, xác định tác động nghiệp vụ và yêu cầu khôi phục.

### Vì sao không nên chỉ bọc lệnh ad hoc trong script?

Một script gọi liên tiếp nhiều lệnh `ansible ... -m shell` có thể được review, nhưng vẫn khó mô tả trạng thái mong muốn, handler, biến theo từng môi trường và thứ tự phụ thuộc bằng module chuyên dụng. Nếu quy trình đã có nhiều bước liên quan, **playbook là cách tổ chức phù hợp** vì Ansible có sẵn các cơ chế cần thiết. Script vẫn hữu ích để gọi playbook với tham số chuẩn, làm entry point CI hoặc kiểm tra trước triển khai, miễn là logic cấu hình chính nằm ở nơi có thể quản lý và kiểm chứng.

## 8. Mô hình xử lý lỗi và chạy lại an toàn

Trong một lượt chạy nhiều máy, lỗi có thể xảy ra sau khi một phần công việc đã hoàn thành. Ví dụ gói Nginx được cài trên hai host, nhưng host thứ ba không có kết nối mạng. Hướng xử lý phù hợp gồm:

1. Xác định host và task nào thất bại; xem `failed` và `unreachable` trong recap.
2. Kiểm tra nguyên nhân thực tế, như lỗi SSH, thiếu quyền `become`, file cấu hình khác dự kiến, phụ thuộc không sẵn có.
3. Khắc phục nguyên nhân và chạy lại trên phạm vi phù hợp, tận dụng các task idempotent để không lặp tác động trên những host đã đạt đích.
4. Nếu thay đổi có hậu quả khó đảo ngược, thực hiện phương án khôi phục đã chuẩn bị thay vì chỉ chạy lại và hy vọng kết quả tốt hơn.

Không nên dùng:

```yaml
- name: Ví dụ che lỗi thiếu an toàn
  ansible.builtin.shell: /usr/local/bin/deploy-something
  ignore_errors: true
  changed_when: false
```

`ignore_errors: true` có thể khiến playbook tiếp tục khi task thất bại; `changed_when: false` chỉ sửa trạng thái báo cáo, **không ngăn lệnh gây thay đổi**. Các tùy chọn này có ứng dụng hợp lệ khi thiết kế rõ điều kiện xử lý, nhưng không được dùng để che sự không chắc chắn của lệnh gốc.

Khi phải dùng `command` cho tác vụ khởi tạo một lần, guard như `creates` có thể giúp tránh chạy lại nếu ứng dụng đã tạo một dấu hoàn thành đáng tin cậy:

```yaml
- name: Khởi tạo dịch vụ chỉ khi chưa có dấu hoàn thành
  ansible.builtin.command:
    cmd: /usr/local/bin/app-init
    creates: /var/lib/myapp/.initialized
```

Ví dụ giả định chính `app-init` tạo `/var/lib/myapp/.initialized` **chỉ sau khi thành công**. Nếu script không tạo tệp này hoặc tạo trước khi hoàn tất, guard không đủ an toàn. Khi có thể, nên kiểm tra **trạng thái nghiệp vụ thật** thay vì chỉ kiểm tra sự tồn tại của một file.

## 9. Phân biệt playbook, role, collection và runbook

Không phải quy trình nào cũng cần đưa ngay vào role hoặc collection riêng. Hãy chọn hình thức đủ để giải quyết vấn đề hiện tại:

| Hình thức | Khi phù hợp | Điểm cần lưu ý |
| --- | --- | --- |
| Ad hoc | Một lệnh ngắn, phạm vi nhỏ, chẩn đoán hoặc sự cố tức thời | Xác nhận host và tác động trước khi chạy |
| Playbook | Quy trình gồm nhiều bước hoặc cần review/kiểm soát lần chạy | Sử dụng module và trạng thái mong muốn |
| Role | Nhóm task, biến, template, handler tái sử dụng cho nhiều playbook | Giữ interface biến rõ ràng, có cấu trúc |
| Collection | Phân phối nhiều role, module, plugin hoặc nội dung Ansible theo phiên bản | Quản lý dependencies và tương thích |
| Runbook vận hành | Hướng dẫn ra quyết định, quyền phê duyệt, điểm dừng, khôi phục và xử lý sự cố | Có thể liên kết tới playbook hoặc ad hoc được phép |

Ví dụ, một playbook `manage-nginx.yml` ban đầu đủ cho một nhóm. Khi nhiều ứng dụng cùng cần chuẩn Nginx, bạn có thể chuyển task và handler vào role `nginx_config`, đưa các tham số như `nginx_worker_connections` vào defaults và tái sử dụng role từ nhiều playbook. Việc đóng gói thành collection thường chỉ cần khi phân phối và quản lý phiên bản ở phạm vi tổ chức hoặc nhiều repository.

Runbook và playbook hỗ trợ nhau: **playbook thực thi trạng thái kỹ thuật**, còn runbook xác định lúc nào được chạy, ai phê duyệt, chọn môi trường nào, theo dõi điều gì và dừng khi nào.

## 10. Những lỗi ra quyết định hay gặp

| Cách làm chưa phù hợp | Vì sao rủi ro | Cách cải thiện |
| --- | --- | --- |
| Chạy lại lệnh `service restarted` theo lịch | Restart không cần thiết, có thể gây gián đoạn | Duy trì `started`; reload qua handler nếu cấu hình đổi |
| Copy-paste nhiều lệnh ad hoc để triển khai | Sai tham số, bỏ bước hoặc lệch môi trường | Viết playbook định nghĩa trình tự và biến |
| Thêm `changed_when: false` để đạt `changed=0` | Chỉ che báo cáo, không bảo đảm idempotence | Dùng module/guard phản ánh thay đổi thực tế |
| Dùng `shell` để sửa file có module tương ứng | Khó kiểm soát drift, quoting và lỗi cú pháp | Dùng `lineinfile` hoặc `template` |
| Tin `--check` sẽ bảo đảm chạy thật an toàn | Check mode có giới hạn với nhiều module và bước phụ thuộc | Staging, validate, canary, health check |
| Dùng `hosts: all` với inventory không kiểm tra | Có thể động đến host ngoài dự kiến | `--graph`, `--list-hosts`, `--limit` và scope inventory |
| Đưa secret vào `-a` hoặc playbook Git | Lộ ở history, argument list, log hoặc repository | Vault/secret manager, `no_log`, quyền hạn chế |
| Bật `ignore_errors` cho mọi task | Có thể khiến lỗi cấu hình bị bỏ qua | Xử lý lỗi theo điều kiện cụ thể và dừng ở điểm cần thiết |
| Nghĩ `serial: 1` đồng nghĩa zero downtime | Mỗi lần sửa một host vẫn có thể làm hệ thống thiếu năng lực | Kiểm tra load balancer, dự phòng và health check |
| Không ghi lại thay đổi sau xử lý sự cố | Khó biết cấu hình chuẩn và khó tránh sự cố lặp lại | Hậu kiểm, đồng bộ playbook và runbook |

## 11. Bài thực hành: lựa chọn đúng công cụ

Với mỗi tình huống sau, hãy phân loại **ad hoc**, **playbook** hoặc **playbook kết hợp runbook/phê duyệt**, rồi giải thích:

| Tình huống | Lựa chọn gợi ý | Vì sao |
| --- | --- | --- |
| Kiểm tra `uptime` của một host lúc điều tra sự cố | Ad hoc | Chỉ đọc, một bước |
| Kiểm tra SSH tới 20 máy mới thêm vào inventory | Ad hoc | Module kiểm tra, không sửa cấu hình |
| Cài cùng bộ gói và dịch vụ cho 50 máy mới hàng tháng | Playbook | Lặp lại, nhiều host, cần idempotence |
| Đổi cấu hình reverse proxy trên production đang phục vụ khách hàng | Playbook + runbook/phê duyệt | Rủi ro gián đoạn, cần canary và khôi phục |
| Chạy một lần migration schema không đảo ngược | Playbook hoặc công cụ migration được kiểm soát + runbook | Dù chạy một lần vẫn phải kiểm soát, kiểm tra và chuẩn bị khôi phục |
| Restart một máy theo quy trình xử lý incident đã xác nhận | Ad hoc có kiểm soát | Thao tác tức thời, hẹp; cần ghi nhận sau sự cố |
| Một lệnh cập nhật firewall phải chạy trên toàn fleet | Playbook + kiểm soát triển khai chặt | Có thể mất kết nối tới chính control node |

### Thử chuyển đổi một tác vụ nhỏ

1. Trên môi trường lab, dùng `ansible -i <inventory> <host> -m ansible.builtin.command -a 'uptime'` và quan sát kết quả. Giải thích vì sao không cần playbook riêng.
2. Viết một playbook quản lý thư mục `/opt/demo` bằng `ansible.builtin.file` với owner, group và mode xác định. Chọn một host hoặc nhóm lab.
3. Kiểm tra `--syntax-check`, `--list-hosts` và `--check --diff`; sau đó chạy thật trên đúng host thử nghiệm.
4. Chạy lại playbook khi không thay đổi đầu vào. Quan sát `ok`/`changed`. Cố ý đổi quyền thư mục trong lab rồi chạy lại để xem Ansible sửa drift.
5. Bổ sung biến đường dẫn thư mục hoặc mode qua inventory/group vars; kiểm tra cùng playbook sử dụng được với hai môi trường lab khác nhau.
6. Ghi lại: nhóm host được chọn, trạng thái trước/sau, kết quả chạy, ai review và cách hoàn tác thay đổi quyền nếu cần.

### Câu hỏi tự kiểm tra

**1. Một lệnh ad hoc gọi `ansible.builtin.file` có thể idempotent không?**  
Có. Tính idempotent phụ thuộc thao tác và module, không phụ thuộc việc gọi qua ad hoc hay playbook.

**2. Vì sao thay đổi chỉ chạy một lần vẫn có thể cần playbook?**  
Vì tác động có thể lớn, nhiều bước, cần xác nhận trước/sau, audit hoặc khôi phục. Tần suất không phải tiêu chí duy nhất.

**3. `serial: 1` có bảo đảm không gián đoạn dịch vụ không?**  
Không. Nó chỉ giới hạn số host được xử lý trong một batch của play; tính sẵn sàng còn phụ thuộc hệ thống bên ngoài và health check.

**4. Khi chạy lại playbook mà task báo `changed` do người khác sửa tệp, liệu idempotence bị phá vỡ?**  
Không nhất thiết. Trạng thái thực tế đã lệch khỏi đích nên việc khôi phục có thể tạo thay đổi chính đáng.

**5. Khi dùng `--check --diff` đạt kết quả tốt, có thể bỏ qua việc chạy thử trên staging không?**  
Không. Check mode chỉ dự đoán một phần thay đổi và không bảo đảm hoạt động thực tế sau triển khai.

**6. Sự khác biệt giữa playbook và runbook là gì?**  
Playbook mô tả tác vụ kỹ thuật Ansible thực thi; runbook mô tả quyết định vận hành, điều kiện cho phép, giám sát, khôi phục và xử lý khi có lỗi.

Một kỹ sư sử dụng Ansible tốt không cố chuyển **mọi** thao tác thành playbook. Họ biết sử dụng ad hoc để quan sát và hành động nhanh khi phù hợp, đồng thời nhận ra lúc một thay đổi phải được diễn đạt thành **trạng thái mong muốn có thể review, thử nghiệm, chạy lại, quan sát và kiểm soát phạm vi**. Đó là điểm chuyển từ thao tác thủ công sang vận hành cấu hình nhất quán trên nhiều máy.

## Tài liệu tham khảo

- [Ansible — Introduction to ad hoc commands](https://docs.ansible.com/projects/ansible/latest/command_guide/intro_adhoc.html)
- [Ansible — Intro to playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
