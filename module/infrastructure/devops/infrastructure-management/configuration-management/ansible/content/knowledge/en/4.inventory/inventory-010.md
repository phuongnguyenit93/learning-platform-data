# Giới hạn phạm vi chạy bằng `--limit` và xác minh host trước khi thực thi

## 1. Vì sao phải xác minh phạm vi trước khi chạy Ansible?

Ansible giúp cấu hình nhiều máy bằng inventory, kết nối SSH hoặc connection plugin phù hợp, playbook và các module. Khả năng chạy hàng loạt rất hữu ích, nhưng cũng khiến một lệnh chọn nhầm host có thể thay đổi cùng lúc hàng chục hoặc hàng trăm máy. Vì vậy, người vận hành cần biết **playbook định chạy trên những host nào** và **tập host thực tế còn lại sau khi áp dụng bộ lọc** trước khi cho phép thay đổi.

Trong Ansible, ba lớp thông tin quyết định phạm vi thông thường:

1. **Inventory** chứa các host, nhóm host, quan hệ nhóm và biến kết nối.
2. **`hosts:` trong từng play** chỉ định các host mà play đó có thể nhắm tới.
3. **Tùy chọn dòng lệnh `--limit` (hay `-l`)** giới hạn thêm các host từ inventory mà play có thể thực thi.

Có thể hình dung với mỗi play:

> **Host sẽ được chọn = host khớp `hosts:` của play ∩ host khớp `--limit`**, dựa trên inventory được Ansible nạp tại thời điểm chạy.

Nếu không cung cấp `--limit`, Ansible dùng phạm vi do `hosts:` quyết định. `--limit` **không mở rộng** play sang những host không khớp `hosts:`. Nó là bộ lọc tập host, không phải cơ chế cấp quyền bảo mật: các tác vụ gọi API hoặc `delegate_to` vẫn có thể tác động đến tài nguyên bên ngoài tập host được lọc.

Bài học thuộc phần **Inventory** của module Ansible, tập trung vào kiểm soát phạm vi vận hành. Kỹ thuật áp dụng chung cho playbook cấu hình, triển khai roles, chạy module, sử dụng biến Jinja2 và quy trình quản lý nhiều máy; nó đặc biệt quan trọng khi dùng chung kho playbook cho dev, staging và production.

## 2. Inventory mẫu xuyên suốt bài

Giả sử nhóm vận hành có ba máy web và một máy cơ sở dữ liệu thuộc production. Máy `web01` là canary; máy `web03` đang được bảo trì. Tạo tệp `inventory.ini`:

~~~ini
[web]
web01.example.internal ansible_host=192.0.2.11
web02.example.internal ansible_host=192.0.2.12
web03.example.internal ansible_host=192.0.2.13

[db]
db01.example.internal ansible_host=192.0.2.21

[production:children]
web
db

[canary]
web01.example.internal

[maintenance]
web03.example.internal

[web:vars]
ansible_user=deploy
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
~~~

Đây là dữ liệu mẫu dùng dải địa chỉ tài liệu `192.0.2.0/24`; hãy thay tên host, IP và đường dẫn khóa bằng giá trị được cấp phát thực tế khi thực hành. Giả định control node đã thiết lập phương thức kết nối, xác thực host key và user key phù hợp.

Các nhóm mang ý nghĩa:

| Nhóm | Host thành viên | Vai trò |
|---|---|---|
| `web` | `web01`, `web02`, `web03` | Máy phục vụ ứng dụng web |
| `db` | `db01` | Máy cơ sở dữ liệu |
| `production` | Toàn bộ thành viên của `web` và `db` | Tập production |
| `canary` | `web01` | Máy được phép thử trước |
| `maintenance` | `web03` | Máy cần tạm loại khỏi đợt cập nhật |

Trong inventory thật, các tên máy là `web01.example.internal`..., nhưng bảng dùng tên rút gọn để dễ đọc. Nhóm `production:children` **chứa các nhóm con**; nó không tự tạo thêm máy nào. Một host có thể xuất hiện đồng thời trong nhiều nhóm; chẳng hạn `web01.example.internal` vừa thuộc `web`, `production` vừa thuộc `canary`.

Để khảo sát trước khi chạy playbook:

~~~bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web02.example.internal
~~~

`--graph` giúp thấy quan hệ nhóm và host. `--host` hiển thị các biến áp dụng cho một host, hữu ích để kiểm tra `ansible_host`, `ansible_user` hoặc biến kết nối. Lưu ý đầu ra inventory có thể chứa dữ liệu nhạy cảm nếu quản lý biến kém; không đưa toàn bộ kết quả vào log công khai.

### Tên inventory và địa chỉ kết nối là hai thông tin khác nhau

Với dòng:

~~~ini
web02.example.internal ansible_host=192.0.2.12
~~~

`web02.example.internal` là **inventory hostname** dùng trong host pattern; `192.0.2.12` là địa chỉ SSH mà biến `ansible_host` chỉ định. Vì vậy, để chỉ chọn máy này, dùng `--limit web02.example.internal`. Không nên giả định `--limit 192.0.2.12` sẽ khớp alias inventory chỉ vì đó là địa chỉ kết nối.

## 3. `--limit` hoạt động cùng `hosts:` như thế nào?

Xét playbook `configure-web.yml`:

~~~yaml
---
- name: Kiểm tra phạm vi máy web
  hosts: web
  gather_facts: false
  tasks:
    - name: Hiển thị máy được chọn
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}"
~~~

Play có `hosts: web`, nên tối đa chỉ chọn ba máy web trong inventory mẫu. Giả sử chạy:

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit web02.example.internal
~~~

Chỉ `web02.example.internal` có thể vào danh sách host của play này. Nếu thay bằng:

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit db
~~~

Không có host phù hợp vì `db` không giao với `web`. **`--limit db` không biến play có `hosts: web` thành play cấu hình máy DB**.

Với playbook có nhiều play, Ansible áp dụng bộ lọc giới hạn cho **từng play**, vì mỗi play có thể khai báo `hosts:` khác nhau:

~~~yaml
---
- name: Cấu hình web
  hosts: web
  tasks:
    - name: Thông báo web
      ansible.builtin.debug:
        msg: "web: {{ inventory_hostname }}"

- name: Cấu hình cơ sở dữ liệu
  hosts: db
  tasks:
    - name: Thông báo db
      ansible.builtin.debug:
        msg: "db: {{ inventory_hostname }}"
~~~

Khi chạy playbook này với `--limit web`, play thứ hai không có host nào để xử lý. Với `--limit production`, hai play có thể chọn các host tương ứng ở production. Cần kiểm tra danh sách host **trên từng play**, nhất là khi playbook gồm nhiều vai trò hoặc nhiều nhóm.

## 4. Cú pháp chọn và loại trừ host

Ansible dùng **host patterns** để diễn đạt tập host. Các mẫu sau dựa trên inventory ở mục 2:

| Pattern trong `--limit` | Host được chọn từ inventory | Mục đích |
|---|---|---|
| `web02.example.internal` | Chỉ `web02` | Chạy một host xác định |
| `web` | `web01`, `web02`, `web03` | Chạy toàn bộ nhóm web |
| `production` | Ba host web và `db01` | Chạy toàn production |
| `web:db` | Ba host web và `db01` | Hợp hai nhóm |
| `web:&production` | Ba host web | Giao của hai nhóm |
| `web:!canary` | `web02`, `web03` | Loại máy canary |
| `web:!maintenance` | `web01`, `web02` | Loại máy đang bảo trì |
| `web:&production:!canary:!maintenance` | Chỉ `web02` | Giao nhóm và loại trừ nhiều nhóm |
| `web01.example.internal:web02.example.internal` | `web01`, `web02` | Chọn hai host đích cụ thể |

Đây là **kết quả khớp pattern với inventory**; tập host cuối cùng của một play vẫn phải giao với `hosts:` như đã giải thích. Thứ tự chạy thực tế của các host không được suy ra từ thứ tự xuất hiện trong bảng.

Các ký hiệu quan trọng:

- **`:`** giữa các tên nhóm/host: hợp tập hợp (OR).
- **`:&`** trước một nhóm: giao tập hợp (AND), chỉ giữ host cùng thuộc nhóm đó.
- **`:!`** trước một nhóm: loại trừ host thuộc nhóm đó (NOT).

Ví dụ nên đặt pattern trong **dấu nháy đơn**:

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --list-hosts
~~~

Cách trích dẫn này giúp shell chuyển nguyên chuỗi chứa `!`, `&`, `:` cho Ansible, tránh việc shell diễn giải ký tự đặc biệt. Trong Bash chạy tương tác, `!` còn có thể liên quan đến history expansion nếu không được trích dẫn đúng.

Một số môi trường có tên nhóm theo địa điểm hoặc tầng, ví dụ `hanoi`, `production`, `web`. Khi đó `web:&production:&hanoi` chọn các máy thuộc cả ba nhóm. Tên nhóm có thể mang ý nghĩa nghiệp vụ, nhưng phải có dữ liệu inventory thực sự hỗ trợ; pattern không tự kiểm chứng máy thuộc đúng môi trường.

### Lưu ý về wildcard và pattern khớp rộng

Ansible hỗ trợ wildcard trong host patterns, chẳng hạn `web*` có thể khớp các tên host/nhóm bắt đầu bằng `web`. Điều này tiện cho khám phá, nhưng có nguy cơ vô tình chọn cả host vừa được thêm vào inventory. Trong production, nên ưu tiên nhóm đã được quản trị rõ hoặc danh sách host cụ thể và **luôn chạy `--list-hosts`** với chính pattern sẽ dùng.

Không dùng pattern mơ hồ như `all` khi chỉ định thay đổi ở phạm vi nhỏ. `all` có nghĩa là tất cả host inventory mà play cho phép, chứ không có ý nghĩa “mọi host đã được phê duyệt cho đợt triển khai”.

## 5. Xác minh phạm vi bằng `--list-hosts`

`--list-hosts` là bước quan trọng nhất khi muốn xác nhận những host mà Ansible **sẽ chọn cho từng play**. Nó liệt kê kết quả chọn host mà không chạy các task trong playbook.

~~~bash
ansible-playbook -i inventory.ini configure-web.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --list-hosts
~~~

Với inventory mẫu, danh sách cho play web phải chỉ chứa:

~~~text
web02.example.internal
~~~

Output thực tế của Ansible còn có tên play, số lượng host và thông tin định dạng khác. Khi thao tác thật, không chỉ kiểm tra rằng `web02` xuất hiện: cần xác nhận **không có host ngoài dự kiến** và **số lượng host đúng với danh sách đã được duyệt**.

`--list-hosts` giúp kiểm tra:

1. Đã đọc **đúng inventory** hay chưa?
2. Các host có thực sự là thành viên các nhóm mong muốn không?
3. Pattern `--limit` có loại trừ canary/maintenance như dự kiến không?
4. Playbook nhiều play có vô tình chọn DB hoặc nhóm khác không?
5. Danh sách và số lượng host có khớp kế hoạch thay đổi không?

**Giới hạn của `--list-hosts`:** nó chỉ đánh giá tập host, không chứng minh SSH có thể kết nối, user có đủ quyền `sudo`, module hỗ trợ check mode, tác vụ là idempotent hoặc không thể tạo thay đổi ngoài phạm vi. Nó cũng không thực thi role/task để xác nhận từng thay đổi.

Nếu inventory đến từ cloud hoặc CMDB, inventory động có thể được làm mới giữa hai lần chạy. Để tránh nhầm, dùng cùng nguồn inventory, cùng giá trị cấu hình và xác minh lại ngay trước khi thực thi nếu danh sách máy có thể thay đổi.

### Kiểm tra mẫu host với lệnh ad hoc

Đối với một host pattern độc lập với playbook, có thể sử dụng:

~~~bash
ansible -i inventory.ini \
  'web:&production:!canary:!maintenance' \
  --list-hosts
~~~

Lệnh ad hoc cho biết các host khớp pattern trên inventory. Tuy nhiên, nó **không thay thế** việc kiểm tra `ansible-playbook ... --list-hosts`, bởi playbook có thể dùng `hosts:` khác với pattern đã thử.

## 6. Xác minh host sau khi đã chọn đúng tập

**Chọn đúng host** và **kết nối được đúng máy đó** là hai bước kiểm tra riêng biệt. Sau khi `--list-hosts` khớp kế hoạch, cần xác minh khả năng kết nối và quyền trên một tập nhỏ đã xác định.

### 6.1. Kiểm tra kết nối qua Ansible

~~~bash
ansible -i inventory.ini web \
  --limit web02.example.internal \
  -m ansible.builtin.ping
~~~

Nếu thành công, module thường trả về `pong`. `ansible.builtin.ping` không gửi ICMP echo như lệnh `ping` của hệ điều hành; nó thử kết nối và chạy một module Ansible. Module này thường cần môi trường Python phù hợp ở managed node. Vì vậy, nếu lỗi, cần phân biệt lỗi DNS/SSH, host key, xác thực user và Python trên máy đích.

Trường hợp muốn kiểm tra việc chạy một lệnh đơn giản trên host chưa có Python:

~~~bash
ansible -i inventory.ini web \
  --limit web02.example.internal \
  -m ansible.builtin.raw -a 'id -un'
~~~

`raw` có thể thực thi lệnh thông qua connection plugin mà không yêu cầu Python trên host để chạy chính module này. Các module khác vẫn có thể yêu cầu Python hoặc những phụ thuộc riêng.

Nếu nghi SSH kết nối sai máy, cần xác minh **SSH host key** dựa trên fingerprint nhận được qua nguồn tin cậy; `--limit` và tên inventory không thay thế bước kiểm tra danh tính máy chủ. Không tắt host key checking chỉ để playbook chạy qua lỗi.

### 6.2. Kiểm tra cú pháp và xem trước thay đổi

Giả sử có playbook cấu hình Nginx thực tế:

~~~yaml
---
- name: Bảo đảm Nginx hiện diện trên máy web
  hosts: web
  become: true
  tasks:
    - name: Cài gói Nginx
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
~~~

Ví dụ giả định máy đích dùng Ubuntu/Debian và tài khoản SSH đã được cấp quyền `sudo` thích hợp.

Trước khi áp dụng, người vận hành có thể lần lượt kiểm tra:

~~~bash
# Kiểm tra cú pháp (không chạy các task)
ansible-playbook -i inventory.ini nginx.yml \
  --syntax-check

# Xem host được chọn cho đợt này
ansible-playbook -i inventory.ini nginx.yml \
  --limit web02.example.internal \
  --list-hosts

# Kiểm tra thử một phần thay đổi dự kiến
ansible-playbook -i inventory.ini nginx.yml \
  --limit web02.example.internal \
  --check --diff
~~~

`--syntax-check` kiểm tra cấu trúc/cú pháp có thể đánh giá ở bước này, không đảm bảo mọi tham số hoặc runtime trên host đều đúng. `--check` mô phỏng tác vụ với module hỗ trợ check mode; `--diff` có thể hiển thị khác biệt cho module có hỗ trợ. Một số task không có kết quả check chính xác hoặc có hành vi đặc thù, nên luôn kiểm tra tài liệu của module và logic playbook. Diff hoặc verbose output có thể chứa nội dung nhạy cảm; cần bảo vệ log, kiểm soát `no_log` và secret nếu có.

### 6.3. Phạm vi dự kiến khác với phạm vi tác động

Ngay cả khi `--list-hosts` chỉ báo `web02`, task trong play vẫn có thể gây tác động ở nơi khác:

~~~yaml
---
- name: Minh họa tác vụ được ủy quyền cho máy khác
  hosts: web
  gather_facts: false
  tasks:
    - name: Chạy lệnh kiểm tra trên controller
      ansible.builtin.command: hostname
      delegate_to: localhost
      changed_when: false
~~~

`--limit web02.example.internal` chọn host nguồn `web02` cho play, nhưng task `delegate_to: localhost` chạy trên controller. Tương tự, task điều khiển cloud/Kubernetes qua API có thể tác động tới tài nguyên khác dựa vào thông số truyền vào, dù host điều phối được chọn rất ít. Do đó, **`--limit` là hàng rào chọn host của play, không phải giới hạn tuyệt đối mọi tác động bên ngoài**.

Trước khi chạy thay đổi nhạy cảm, rà soát task có `delegate_to`, `local_action`, `connection: local`, lệnh gọi API, module quản lý tài nguyên bên ngoài, các role/handler và việc lấy tên đích từ biến Jinja2. Việc chọn một máy nguồn không đồng nghĩa task chỉ có thể thay đổi máy ấy.

## 7. Quy trình chạy từng đợt: canary, loại trừ và mở rộng

Giả sử kế hoạch là cập nhật Nginx cho ba máy web, nhưng `web03` đang bảo trì. Có thể tiến hành theo các bước sau:

1. **Giai đoạn canary:** Chỉ chọn `web01`, xác minh host và chạy thay đổi trên máy đó.
2. **Kiểm tra sau triển khai:** Đánh giá sức khỏe ứng dụng, log, kiểm thử và kết quả theo tiêu chí được chấp thuận.
3. **Giai đoạn mở rộng:** Chọn các máy web production còn lại, loại canary đã thực hiện và máy maintenance.
4. **Theo dõi và hoàn tất:** Đối chiếu host thành công/thất bại, kiểm tra trạng thái dịch vụ và xử lý máy tạm hoãn theo lịch riêng.

Lệnh kiểm tra và chạy cho giai đoạn canary:

~~~bash
ansible-playbook -i inventory.ini nginx.yml \
  --limit canary --list-hosts

ansible-playbook -i inventory.ini nginx.yml \
  --limit canary --check --diff

ansible-playbook -i inventory.ini nginx.yml \
  --limit canary
~~~

Sau khi có kết quả canary đạt yêu cầu, mở rộng đến tập còn lại:

~~~bash
ansible-playbook -i inventory.ini nginx.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --list-hosts

ansible-playbook -i inventory.ini nginx.yml \
  --limit 'web:&production:!canary:!maintenance' \
  --check --diff

ansible-playbook -i inventory.ini nginx.yml \
  --limit 'web:&production:!canary:!maintenance'
~~~

Trong inventory mẫu, giai đoạn thứ hai chỉ chọn `web02.example.internal`; `web03` cần một đợt thay đổi riêng sau khi kết thúc bảo trì. Điều kiện chuyển giai đoạn nên dựa trên kết quả kiểm thử và tiêu chí vận hành, không chỉ dựa vào việc playbook báo `ok`.

### Khi muốn kiểm soát số host đồng thời

`--limit` giới hạn **host thuộc đợt chạy**, nhưng không tự đặt kích thước mỗi batch. Với playbook có `serial: 1`, Ansible xử lý lần lượt một host thuộc tập được chọn trong mỗi batch:

~~~yaml
---
- name: Triển khai web theo từng máy
  hosts: web
  serial: 1
  tasks:
    - name: Hiển thị máy trong batch hiện tại
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}"
~~~

`serial` giải quyết **cách phân đợt** bên trong tập host đã chọn; `--limit` giải quyết **máy nào được chọn**. Chúng bổ sung cho nhau. Số host thực tế chạy đồng thời còn chịu ảnh hưởng của chiến lược thực thi và các thiết lập như `forks`.

## 8. Những lỗi thường gặp khi dùng `--limit`

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
|---|---|---|
| Kết quả `--list-hosts` là 0 host | Host không có trong inventory, sai tên nhóm, hoặc `hosts:` không giao với `--limit` | Kiểm tra `ansible-inventory --graph`, tên play `hosts:` và pattern |
| Chọn IP nhưng không khớp host | Inventory dùng alias và `ansible_host` chứa IP | Dùng tên inventory hostname trong `--limit` |
| Chọn thừa host production | Nhầm `web:production` (hợp) với `web:&production` (giao) | Đọc lại cú pháp, chạy `--list-hosts` để so khớp |
| Máy bảo trì vẫn có trong danh sách | Host chưa được thêm đúng nhóm `maintenance`, hoặc pattern thiếu `:!maintenance` | Kiểm tra quan hệ nhóm và tính cập nhật của inventory |
| CLI lỗi hoặc không nhận pattern | Shell diễn giải `!`, `&` và ký tự đặc biệt | Bao pattern trong dấu nháy đơn và in lại câu lệnh thực tế |
| List host đúng nhưng ping lỗi | Kết nối, host key, tài khoản, quyền hoặc Python chưa đúng | Dùng SSH trực tiếp, `ansible.builtin.ping`/`raw` và xem log phù hợp |
| List host đúng nhưng một tác vụ ảnh hưởng hệ thống khác | Task dùng `delegate_to`, `local_action` hoặc gọi API | Rà soát task và đối tượng đích thực của API/module |
| Danh sách host thay đổi giữa preflight và run | Inventory động/CMDB/cloud có thay đổi | Xác minh lại ngay trước khi chạy, ghi nhận danh sách đã phê duyệt |

Lỗi hay gặp nhất là thấy một host “nằm trong nhóm web” rồi mặc định nó chắc chắn là máy production. Inventory group chỉ đáng tin khi nguồn quản trị nhóm được cập nhật chính xác. Hãy đánh giá kết quả thực tế bằng tên host và số lượng, thay vì chỉ dựa vào tên pattern.

## 9. Checklist trước mỗi đợt thực thi

Đối với đợt thay đổi có phạm vi rõ ràng, có thể dùng trình tự sau:

- [ ] **Xác nhận môi trường:** đúng nguồn `-i`, đúng playbook, đúng phiên bản code/roles/collections và biến cấu hình.
- [ ] **Xác nhận tập host:** kiểm tra nhóm bằng `ansible-inventory --graph` và host theo tên inventory.
- [ ] **Liệt kê phạm vi cuối cùng:** chạy `ansible-playbook ... --limit 'PATTERN' --list-hosts` với đúng tham số dùng khi thực thi.
- [ ] **Đối chiếu số lượng và danh sách:** nhận diện từng host thuộc canary, maintenance và các nhóm bị loại trừ.
- [ ] **Xác minh kết nối:** kiểm tra SSH host key, tài khoản và dùng `ansible.builtin.ping` hoặc phương thức tương ứng theo loại managed node.
- [ ] **Kiểm tra cú pháp/tác động:** sử dụng `--syntax-check`, `--check --diff` khi được module hỗ trợ; rà soát tác vụ ủy quyền và gọi API.
- [ ] **Chạy theo từng đợt:** thực thi canary trước, đánh giá sức khỏe ứng dụng rồi mới mở rộng.
- [ ] **Theo dõi kết quả:** ghi nhận host `ok`, `changed`, `failed`, `unreachable` và xử lý tập máy chưa hoàn tất.

Khi quy trình được dùng trong CI/CD, có thể lưu câu lệnh và kết quả xác minh host cùng phiếu thay đổi (đã loại bỏ thông tin nhạy cảm). Điều này giúp người vận hành và người phê duyệt nhìn rõ tác động dự kiến, đặc biệt khi inventory được sinh động từ cloud hoặc hệ thống quản trị tài sản.

## 10. Bài tập thực hành và câu hỏi tự kiểm tra

Vẫn dùng inventory ở mục 2 và playbook có `hosts: web`:

1. Nếu chạy `--limit production`, những host nào thuộc phạm vi thực thi của play? Vì sao không chọn `db01`?
2. Viết pattern chỉ chọn máy web production, loại trừ host thuộc `canary` và `maintenance`. Kết quả còn lại là host nào?
3. So sánh `--limit 'web:db'` với `--limit 'web:&db'` trên inventory đã cho. Vì sao kết quả khác nhau?
4. Cần kiểm tra danh sách host của toàn bộ playbook nhiều play mà không chạy task. Lệnh nào phù hợp? Điều gì sẽ không được kiểm tra bởi lệnh này?
5. Một lệnh `--list-hosts` liệt kê đúng một host, nhưng một task có `delegate_to: localhost` gọi API để tạo nhiều VM. Có thể nói mọi tác động của playbook chỉ giới hạn ở một host không?
6. Vì sao `serial: 1` không thay thế được `--limit` trong yêu cầu “chỉ chạy hai host đã duyệt”?

**Gợi ý đáp án:**

1. Ba host `web01`, `web02`, `web03`: dù `production` chứa `db01`, play chỉ có `hosts: web`.
2. `web:&production:!canary:!maintenance`, chỉ còn `web02.example.internal`.
3. `web:db` là hợp các nhóm; `web:&db` là giao và rỗng trong inventory này. Khi dùng trong play `hosts: web`, kết quả cuối còn chịu giao với `hosts:`.
4. `ansible-playbook -i inventory.ini PLAYBOOK.yml --limit 'PATTERN' --list-hosts`. Lệnh không kiểm tra kết nối SSH, quyền, tác động thật và các task có side effect.
5. Không. `--limit` chỉ lọc host nguồn được chọn; task có thể chạy tại controller hoặc ảnh hưởng tài nguyên bên ngoài qua API.
6. `serial: 1` chia các host đã chọn thành batch một máy; nếu không giới hạn, toàn bộ các host khớp `hosts:` vẫn có thể được xử lý qua các batch.

**Thói quen vận hành cần hình thành:** Sau khi viết `--limit`, hãy dùng `--list-hosts` để chứng minh tập host thực tế khớp phạm vi đã duyệt; tiếp đó xác minh kết nối và kiểm tra tác động của các task trước khi chạy thay đổi.
