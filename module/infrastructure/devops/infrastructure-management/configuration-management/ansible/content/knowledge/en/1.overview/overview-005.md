# Luồng thực thi từ dữ liệu đầu vào đến trạng thái máy đích trong Ansible

## 1. Mục tiêu và bức tranh tổng thể

Ansible tự động hóa việc đưa các máy được quản lý về trạng thái cấu hình mong muốn. Người vận hành mô tả **máy nào cần tác động**, **giá trị cấu hình nào được sử dụng** và **những công việc nào cần thực hiện**; Ansible kết hợp các dữ liệu đó, kết nối đến từng máy, chạy module và trả lại kết quả có thể kiểm tra. Cách làm này phù hợp với quản lý hạ tầng nhất quán trên nhiều máy: cài gói, tạo tệp, cấu hình dịch vụ, quản lý người dùng và triển khai ứng dụng.

Sau bài này, người học có thể:

- Lần theo đường đi của dữ liệu từ inventory, playbook, biến, template và cấu hình chạy đến máy đích.
- Giải thích thời điểm Ansible xác định host, thu thập facts, đánh giá điều kiện, dựng Jinja2 và thực thi module.
- Phân biệt trạng thái mong muốn, trạng thái thực tế và kết quả `ok` / `changed` / `failed` / `unreachable`.
- Đọc một ví dụ hoàn chỉnh để dự đoán máy đích thay đổi gì ở lần chạy đầu và các lần chạy tiếp theo.
- Kiểm tra phạm vi, xem trước thay đổi và nhận diện giới hạn của `--check` trước khi vận hành thật.

**Ý chính:** playbook mô tả các bước đưa hệ thống về trạng thái mong muốn; chính các **module** thực hiện hoặc xác minh thay đổi trên máy đích. Ansible không đồng bộ toàn bộ máy vào một “ảnh chụp cấu hình” chung và cũng không tự bảo đảm rằng một playbook bất kỳ có thể chạy lặp mà không phát sinh thay đổi.

### Các thành phần tham gia

| Thành phần | Vai trò trong luồng |
| --- | --- |
| **Control node** | Máy chạy `ansible-playbook`, đọc đầu vào, điều phối play và task, mở kết nối và tổng hợp kết quả. |
| **Inventory** | Khai báo host, group, địa chỉ kết nối và có thể cả biến theo host/group; có thể là tệp tĩnh hoặc inventory động. |
| **Playbook** | Tệp YAML gồm các play; mỗi play chọn host và khai báo một chuỗi task, role, handler cùng các thiết lập thực thi. |
| **Variables / facts** | Dữ liệu dùng để quyết định tác vụ và giá trị cấu hình; facts là thông tin được lấy từ máy đích khi có thu thập facts. |
| **Jinja2 template** | Kết hợp mẫu với biến trong ngữ cảnh của từng host để tạo nội dung hoặc giá trị truyền cho module. |
| **Plugins, collections, modules** | Plugins hỗ trợ inventory, kết nối, điều phối và các hành vi khác; collections đóng gói nội dung Ansible; module thực hiện tác vụ cụ thể. |
| **Managed node** | Máy đích có trạng thái thực tế cần kiểm tra và thay đổi; thông thường không phải cài một agent Ansible chạy thường trú. |

Với Linux/Unix thông dụng, control node thường kết nối bằng **SSH**; nhiều module Python cần trình thông dịch Python phù hợp trên máy đích. Những trường hợp khác dùng cơ chế riêng, chẳng hạn WinRM/PSRP với Windows hoặc `network_cli`/`httpapi` với thiết bị mạng. Vì vậy, “Ansible luôn dùng SSH và Python trên mọi máy” là một cách hiểu sai.

## 2. Luồng thực thi từ đầu vào đến kết quả

```mermaid
flowchart TD
    A["Đầu vào: inventory, playbook, biến, template, Vault, ansible.cfg và CLI"]
    B["Control node nạp cấu hình, inventory và playbook"]
    C["Chọn play, host phù hợp và phạm vi chạy"]
    D["Kết nối máy đích; thu thập facts nếu được bật"]
    E["Với mỗi task và host: hợp nhất ngữ cảnh biến, xét when/tags, dựng Jinja2"]
    F["Action/connection plugin chuyển yêu cầu và chạy module"]
    G["Module kiểm tra trạng thái hiện tại và áp dụng thay đổi cần thiết"]
    H["Nhận kết quả ok/changed/failed/unreachable; cập nhật registered vars"]
    I["Nếu task changed và có notify: xếp handler chờ chạy"]
    J["Chạy handler đến hạn và tổng hợp PLAY RECAP"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> E
    I --> J
```

Sơ đồ biểu diễn một đường đi điển hình. Ansible xử lý **nhiều host và nhiều task**, nên tại bước `E`–`I` có sự lặp lại theo host, task và các đợt thực thi; không phải mọi task đều cần mở kết nối mới hoặc chạy mã trên máy đích. Một số tác vụ, action plugin và lookup xử lý chủ yếu hoặc hoàn toàn trên control node.

### Giai đoạn A — Thu nhận đầu vào và xác định phạm vi

Khi gọi `ansible-playbook`, Ansible đọc tùy chọn dòng lệnh, tìm cấu hình Ansible đang có hiệu lực, nạp inventory và phân tích playbook. Một lệnh chạy thường có dạng:

```bash
ansible-playbook -i inventory.ini site.yml --limit web01
```

Ở đây `-i` chọn inventory, `site.yml` là playbook, còn `--limit` thu hẹp tập host có thể được chọn. Trong playbook, `hosts: web` tiếp tục giới hạn play vào group `web`; **tập máy thực chạy là phần giao giữa host pattern và giới hạn áp dụng**, có xét đến inventory thực tế. `--tags` / `--skip-tags` còn có thể chọn task theo tag.

Các thiết lập như `ansible.cfg`, biến môi trường, tùy chọn CLI, từ khóa playbook và biến có quy tắc ưu tiên riêng. Không nên suy luận rằng “cấu hình khai báo sau trong mọi file luôn thắng”. Riêng biến, Ansible có nhiều mức ưu tiên; chẳng hạn `group_vars`, `host_vars`, `vars` trong play, role defaults và `--extra-vars` không ngang hàng. Khi hai nguồn cùng đặt một tên, phải đối chiếu **variable precedence** để biết giá trị cuối cùng.

### Giai đoạn B — Chuẩn bị ngữ cảnh cho từng host

Ansible xác định các biến dùng cho mỗi host từ inventory, `group_vars`, `host_vars`, playbook, roles và các nguồn được cấu hình khác. Biến kết nối như `ansible_host`, `ansible_user` giúp xác định địa chỉ và tài khoản. Những biến trong biểu thức Jinja2 được đánh giá theo ngữ cảnh host và task tại thời điểm sử dụng; không nên hình dung mọi template đều được render một lần ngay khi bắt đầu playbook.

Nếu một play bật `gather_facts: true`, Ansible thường thực hiện bước lấy thông tin máy đích trước các task thông thường của play. Các facts như hệ điều hành, kiến trúc hoặc mạng chỉ sẵn sàng sau khi đã được thu thập hoặc nạp từ nguồn facts phù hợp. Bật `gather_facts: false` có thể giảm công việc đầu play, nhưng task phụ thuộc facts phải có cách cung cấp dữ liệu tương ứng.

### Giai đoạn C — Điều phối và thực thi task

Mỗi task chỉ định một module, chẳng hạn `ansible.builtin.apt`, `ansible.builtin.template` hoặc `ansible.builtin.service`, cùng tham số. Trước khi gọi module, Ansible có thể xét `when`, xử lý vòng lặp, dựng các giá trị Jinja2 và thực hiện phần việc của action plugin ở control node. Sau đó, tùy plugin kết nối, Ansible gửi yêu cầu đến máy đích, có thể dùng `become` để nâng quyền, và thu kết quả module trả về.

Module quản lý trạng thái có thể so sánh **thực tế** với **mong muốn**. Ví dụ:

- `apt: {name: nginx, state: present}` kiểm tra việc cài gói và cài nếu còn thiếu.
- `template: {src: site.conf.j2, dest: /etc/nginx/conf.d/site.conf}` dựng nội dung theo biến rồi cập nhật tệp đích khi nội dung hoặc các thuộc tính được quản lý khác không khớp.
- `service: {name: nginx, state: started}` bảo đảm dịch vụ đang chạy; không yêu cầu khởi động lại mỗi lần playbook chạy.

Đây là ý nghĩa thực hành của **idempotency**: khi không có biến động từ bên ngoài và trạng thái đã đạt yêu cầu, chạy lại những task được thiết kế phù hợp thường không tạo thay đổi mới. Tính chất này phụ thuộc module và cách viết task. Chẳng hạn `ansible.builtin.shell` hoặc `command` không tự biết “trạng thái mong muốn” của một lệnh tùy ý; cần `creates`, `removes`, điều kiện hoặc cách quản lý trạng thái thích hợp nếu muốn hành vi chạy lặp ổn định.

### Giai đoạn D — Nhận kết quả và kích hoạt hành động liên quan

Một task có thể trả về:

| Kết quả | Ý nghĩa vận hành |
| --- | --- |
| `ok` | Task hoàn thành, không báo thay đổi được áp dụng. |
| `changed` | Module cho biết đã thay đổi trạng thái hoặc, trong check mode, dự kiến cần thay đổi. |
| `skipped` | Task không được chạy, ví dụ vì `when` không thỏa. |
| `failed` | Task chạy nhưng lỗi; thông báo đi kèm giúp tìm nguyên nhân. |
| `unreachable` | Ansible không thể liên lạc với host bằng kết nối được chọn. |

Kết quả còn có thể chứa `stdout`, `stderr`, `rc`, `diff`, `ansible_facts` hoặc dữ liệu riêng từng module. `register` lưu kết quả cho các task tiếp theo, ví dụ dùng `web_result.changed` trong điều kiện. Với `notify`, **chỉ task báo `changed` mới thông báo handler**. Một handler bị thông báo nhiều lần thông thường chỉ chạy một lần trong mỗi điểm xử lý handler tương ứng; nó thường được xử lý sau các phần task của play và có thể chạy sớm bằng `ansible.builtin.meta: flush_handlers`.

Đầu ra cuối cùng `PLAY RECAP` tổng hợp kết quả **theo từng host**. Nó cho biết host nào đã thay đổi, lỗi hoặc không kết nối được; bản thân recap không xác nhận rằng ứng dụng đáp ứng mọi yêu cầu nghiệp vụ. Muốn xác minh thực tế còn cần health check, kiểm thử, quan sát dịch vụ và các tiêu chí nghiệm thu phù hợp.

## 3. Ví dụ xuyên suốt: đưa các web server về cấu hình Nginx mong muốn

Giả sử có hai máy Debian/Ubuntu được quản lý qua SSH, người dùng kết nối có thể dùng `sudo`, và trên control node đã cài Ansible cùng collection/module cần thiết. Mục tiêu là bảo đảm Nginx được cài, phục vụ cổng cấu hình và chạy khi máy khởi động. Các địa chỉ IP thuộc dải tài liệu, cần thay bằng địa chỉ máy thật trong môi trường thực hành.

```text
ansible-demo/
├── inventory.ini
├── group_vars/
│   └── web.yml
├── templates/
│   └── site.conf.j2
└── site.yml
```

**Tệp `inventory.ini` — máy nào cần quản lý:**

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deployer
web02 ansible_host=192.0.2.11 ansible_user=deployer
```

`web01` và `web02` là tên host trong inventory; `ansible_host` chỉ địa chỉ kết nối. Cả hai thuộc group `web`, vì vậy play có `hosts: web` sẽ chọn cả hai nếu không có giới hạn khác.

**Tệp `group_vars/web.yml` — dữ liệu dùng chung của group:**

```yaml
site_port: 8080
site_message: "Managed by Ansible"
```

**Tệp `templates/site.conf.j2` — cấu hình sẽ tạo trên từng host:**

```jinja2
server {
    listen {{ site_port }};
    server_name _;

    location /health {
        default_type text/plain;
        return 200 "{{ site_message }}";
    }
}
```

Khi render cho `web01` hoặc `web02`, hai biểu thức Jinja2 lấy giá trị từ `group_vars/web.yml`. Kết quả mong muốn trong `/etc/nginx/conf.d/training.conf` có `listen 8080;` và `return 200 "Managed by Ansible";`. Đây là một ví dụ cụ thể cho thấy **dữ liệu đầu vào trở thành nội dung tệp trên máy đích**.

**Tệp `site.yml` — trình tự áp dụng trạng thái:**

```yaml
---
- name: Cấu hình Nginx cho các web server Debian/Ubuntu
  hosts: web
  become: true
  gather_facts: true
  serial: 1

  tasks:
    - name: Bảo đảm Nginx đã được cài
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true

    - name: Tạo cấu hình website từ template
      ansible.builtin.template:
        src: templates/site.conf.j2
        dest: /etc/nginx/conf.d/training.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload Nginx

    - name: Bảo đảm Nginx hoạt động và tự khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Trong ví dụ này, `become: true` cho phép thực thi các tác vụ cần quyền quản trị; quyền đó chỉ hoạt động khi phương thức `sudo`/nâng quyền trên host được cấu hình phù hợp. `serial: 1` yêu cầu xử lý từng host theo đợt một máy, hữu ích khi thay đổi dịch vụ đang phục vụ lưu lượng. Dù vậy, cấu hình Nginx thực tế có thể còn phụ thuộc các tệp khác trên host; hãy kiểm tra cấu hình tổng thể trước khi dùng trong môi trường thật.

### Theo dõi lần chạy đầu tiên

1. `ansible-playbook` nạp `inventory.ini` và `site.yml`; play chọn group `web`. Vì `serial: 1`, `web01` và `web02` được xử lý theo từng đợt một host (thứ tự cụ thể phụ thuộc thứ tự host Ansible xác định).
2. Control node kết nối đến host, thực hiện `gather_facts` và chuẩn bị ngữ cảnh có `site_port=8080`, `site_message="Managed by Ansible"`.
3. Task `apt` kiểm tra gói `nginx`. Nếu chưa có, nó cài gói và báo `changed`.
4. Task `template` render Jinja2 theo dữ liệu của host, tạo hoặc cập nhật `training.conf`. Nếu nội dung/thuộc tính khác trạng thái mong muốn, task báo `changed` và `notify` handler `Reload Nginx`.
5. Task `service` bảo đảm Nginx đang chạy và được bật khi khởi động; nếu cần thay đổi, nó báo `changed`.
6. Khi đến điểm chạy handler, Ansible reload Nginx nếu handler đã được thông báo. Sau khi hoàn tất đợt host này, Ansible tiếp tục đợt kế tiếp; `PLAY RECAP` tổng hợp kết quả tất cả các host ở cuối lần chạy.

**Chạy lại khi không ai sửa cấu hình:** task cài gói, template và bảo đảm trạng thái dịch vụ thường sẽ trả `ok`. Vì template không còn `changed`, handler reload sẽ không bị thông báo. Nếu một quản trị viên tự sửa `training.conf` trên `web02`, lần chạy sau có thể phát hiện khác biệt, ghi lại nội dung từ template và chỉ reload dịch vụ ở host đã thay đổi. Đó là cơ chế sửa **configuration drift** thông qua việc chạy lại playbook.

Không nên suy luận rằng toàn bộ playbook có khả năng rollback tự động: nếu một task ở giữa bị lỗi, những thay đổi từ task trước có thể vẫn tồn tại. Quản lý giao dịch nhiều máy, phục hồi ứng dụng và rollback cần được thiết kế riêng.

## 4. Điều gì xảy ra khi chạy trên nhiều máy?

Nếu không đặt `serial`, chiến lược mặc định `linear` thường chạy cùng một task trên các host trong đợt hiện tại, với mức song song bị giới hạn bởi `forks`; rồi mới chuyển sang task tiếp theo. Cụ thể, một play có thể xử lý task `apt` trên nhiều máy trước khi xử lý task `template` trên những máy đó. `serial` chia host thành các đợt nhỏ; `strategy`, `throttle` và `forks` tiếp tục ảnh hưởng cách điều phối.

Điều này có ba hệ quả quan trọng:

- **Biến và facts mang ngữ cảnh của host:** cùng một template có thể tạo nội dung khác nhau trên các host nếu `host_vars` khác nhau.
- **Kết quả thay đổi là riêng từng host:** `web01` có thể `ok`, trong khi `web02` `changed` hoặc `unreachable` ở cùng một task.
- **Handler cũng theo ngữ cảnh host:** host có task `template` thay đổi sẽ nhận thông báo reload; host không thay đổi không nhất thiết reload.

Các tác vụ `delegate_to`, `run_once`, `local_action` hoặc play sử dụng `connection: local` có thể chuyển nơi thực thi khỏi host đang được xét. Khi phân tích một playbook phức tạp, hãy xem cả **host mang ngữ cảnh biến** lẫn **máy thực thi tác vụ**, vì hai vị trí này không phải lúc nào cũng trùng nhau.

## 5. Kiểm soát thay đổi trước khi áp dụng

Trước khi vận hành, xác nhận inventory, phạm vi host và cấu trúc playbook:

```bash
# Xem inventory sau khi Ansible phân tích
ansible-inventory -i inventory.ini --graph

# Xem các host được chọn cho play
ansible-playbook -i inventory.ini site.yml --list-hosts

# Kiểm tra cú pháp YAML/playbook ở mức Ansible
ansible-playbook -i inventory.ini site.yml --syntax-check

# Mô phỏng thay đổi và xem diff trên một host
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff

# Áp dụng thật, trước tiên giới hạn một host
ansible-playbook -i inventory.ini site.yml --limit web01
```

`--syntax-check` không bảo đảm module sẽ chạy thành công hoặc cấu hình ứng dụng sẽ hợp lệ trên máy đích. `--check` là **chế độ mô phỏng**: các module hỗ trợ sẽ dự đoán có thay đổi hay không mà không áp dụng thay đổi; module không hỗ trợ có thể bỏ qua hoặc không đưa ra dự đoán hữu ích. Nếu một task check-mode giả lập cài gói nhưng task sau cần thư mục do gói đó tạo, kết quả mô phỏng có thể khác chạy thật. `--diff` chỉ hiển thị chênh lệch khi module hỗ trợ và cần tránh để lộ nội dung bí mật. Sau khi có môi trường cơ sở phù hợp, nên kết hợp mô phỏng, triển khai trên host thử nghiệm và kiểm tra kết quả thực tế.

Với tác vụ nhạy cảm, không đặt mật khẩu/API token trực tiếp trong playbook hoặc inventory có thể được chia sẻ. **Ansible Vault** giúp mã hóa dữ liệu lưu trữ (ví dụ tệp biến) và Ansible giải mã để dùng khi thực thi; `no_log: true` và `diff: false` ở các task phù hợp giúp hạn chế lộ giá trị trong output. Vault không tự bảo vệ bí mật một khi giá trị đã được giải mã và dùng ở bước thực thi, nên còn phải quản lý quyền truy cập và hệ thống ghi log.

## 6. Chẩn đoán lỗi dựa trên vị trí trong luồng

| Dấu hiệu | Nơi nên kiểm tra | Gợi ý xác minh |
| --- | --- | --- |
| `skipping: no hosts matched` | Inventory, `hosts`, `--limit` | `ansible-inventory --graph`, `--list-hosts`; kiểm tra tên group và host. |
| `UNREACHABLE` | Địa chỉ, DNS, SSH/WinRM, xác thực, firewall | Kiểm tra `ansible_host`, `ansible_user`, phương thức kết nối và quyền truy cập. |
| `VARIABLE IS NOT DEFINED` | Tên và phạm vi biến, thời điểm có facts | Kiểm tra `group_vars`, `host_vars`, `vars`, các task trước và `gather_facts`. |
| Lỗi template/Jinja2 | Biểu thức, dữ liệu và kiểu biến | Kiểm tra giá trị đầu vào, tên biến, bộ lọc; xem host cụ thể đang render. |
| `Permission denied` | `become`, tài khoản SSH, quyền tệp | Kiểm tra quyền trên host, cấu hình sudo và thuộc tính `owner`/`mode`. |
| Task cứ báo `changed` mỗi lần | Module hoặc task chưa xác định trạng thái đúng | Xem tham số `state`, so sánh tệp, lệnh `shell`/`command`, `changed_when`. |
| Thay file nhưng dịch vụ chưa nhận cấu hình | `notify`, handler, điều kiện chạy và tính hợp lệ cấu hình | Xem task có báo `changed` không, handler có thực thi không, kiểm tra cấu hình và log dịch vụ. |

Khi cần thêm thông tin, có thể dùng `-v` hoặc tăng mức verbosity có kiểm soát. Với tác vụ chứa dữ liệu nhạy cảm, không đẩy toàn bộ output debug lên hệ thống log chung. Mỗi lỗi nên được khoanh vùng theo đường đi **đầu vào → lựa chọn host → ngữ cảnh biến → kết nối → module → kết quả → handler**, thay vì chạy lại toàn bộ playbook mà không đọc kết quả.

## 7. Tự kiểm tra mức hiểu

1. Inventory chứa `web01` và `web02`, play có `hosts: web` nhưng lệnh thêm `--limit web02`. Host nào nhận task? Điều gì xảy ra nếu `web02` không thuộc group `web`?
2. `site_port` đặt trong `group_vars/web.yml` là `8080`, nhưng `host_vars/web02.yml` đặt `9090`. Tệp `training.conf` trên mỗi máy sẽ khác nhau ở đâu?
3. Task `template` báo `ok` ở `web01` và `changed` ở `web02`; cả hai đều `notify: Reload Nginx`. Handler được chạy cho host nào?
4. Tại sao không thể xem `--check` là bằng chứng chắc chắn rằng lần chạy thật sẽ thành công, nhất là khi máy chưa cài gói nào?
5. Nếu chạy playbook lần hai nhưng task dùng `shell: date > /tmp/run.txt`, vì sao không thể kết luận toàn bộ playbook sẽ idempotent?

**Gợi ý đáp án:** (1) Chỉ `web02` nếu nó khớp cả `hosts` và `--limit`; nếu không sẽ không có host phù hợp. (2) `web01` dùng `8080`, `web02` dùng `9090`, với giả định không có biến mức ưu tiên cao hơn. (3) `web02`, vì chỉ host này có thay đổi được báo cáo. (4) Check mode phụ thuộc khả năng hỗ trợ của module và không tạo các điều kiện tiên quyết thật. (5) Lệnh tùy ý không tự cung cấp cơ chế so sánh trạng thái mong muốn, nên phải quản lý điều kiện và cách báo thay đổi riêng.

## Tài liệu tham khảo

- [Ansible — Creating a playbook](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_playbook.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — `ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
