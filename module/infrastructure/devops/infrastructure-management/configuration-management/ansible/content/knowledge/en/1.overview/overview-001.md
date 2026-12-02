# Ansible là gì và bài toán quản lý cấu hình trong DevOps

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao quản lý cấu hình trở thành vấn đề khi số lượng máy chủ, môi trường và lần triển khai tăng lên.
- Mô tả Ansible, mô hình điều khiển qua kết nối từ xa và các khái niệm `inventory`, `playbook`, `module`, `task`.
- Phân biệt trạng thái mong muốn, tính **idempotent** và hiện tượng **configuration drift** (lệch cấu hình).
- Đọc, kiểm tra và chạy một playbook mẫu để cấu hình nhất quán nhiều máy Ubuntu.
- Nhận biết khi nào nên kết hợp Ansible với công cụ cấp phát hạ tầng, CI/CD và cơ chế quản lý bí mật.

## 1. Vì sao DevOps cần quản lý cấu hình?

Giả sử một đội vận hành 20 máy chủ web cho ba môi trường `dev`, `staging` và `production`. Mỗi máy cần phiên bản gói phần mềm phù hợp, thư mục và quyền truy cập đúng, dịch vụ được bật khi khởi động, và các tệp cấu hình tương ứng với môi trường. Nếu kỹ sư SSH vào từng máy rồi chạy lệnh thủ công, công việc ban đầu có vẻ đơn giản nhưng sẽ nhanh chóng phát sinh vấn đề:

| Tình huống | Hệ quả khi thao tác thủ công |
| --- | --- |
| Một máy được sửa trực tiếp để xử lý sự cố nhưng thay đổi không được ghi lại | Các máy cùng vai trò có cấu hình khác nhau, khó tìm nguyên nhân lỗi |
| Cần cài cùng một gói trên hàng chục máy | Thao tác lặp lại tốn thời gian, dễ bỏ sót hoặc sai thứ tự |
| Cần dựng lại máy sau sự cố | Phụ thuộc vào trí nhớ và ghi chép của người vận hành |
| Một bản cập nhật phải chạy qua `staging` rồi mới tới `production` | Khó chứng minh đã áp dụng đúng các bước trên từng môi trường |
| Cần biết ai đã thay đổi cấu hình nào | Lịch sử shell trên từng máy thiếu ngữ cảnh phê duyệt, kiểm thử và phiên bản |

**Quản lý cấu hình (configuration management)** là việc xác định, áp dụng và duy trì trạng thái cấu hình mong muốn cho hệ thống. Trạng thái đó có thể bao gồm gói phần mềm, dịch vụ, người dùng, quyền truy cập, tệp cấu hình, chứng chỉ và tham số vận hành. Khi cấu hình được mô tả thành mã, đội DevOps có thể đưa nó vào Git, kiểm tra thay đổi, chạy lại và tái sử dụng.

Hai khái niệm nền tảng là:

- **Desired state (trạng thái mong muốn):** mô tả hệ thống *cần ở trạng thái nào*, chẳng hạn “gói Nginx đã được cài và dịch vụ đang chạy”.
- **Configuration drift (lệch cấu hình):** trạng thái thực tế của một máy dần khác với chuẩn đã thống nhất, ví dụ một máy bị tắt Nginx hoặc có tệp cấu hình được sửa ngoài quy trình.

Khi có cơ chế khai báo và áp dụng cấu hình, cùng một định nghĩa có thể dùng để đưa nhiều máy về trạng thái thống nhất và khôi phục máy mới nhanh hơn.

## 2. Ansible là gì?

**Ansible** là công cụ tự động hóa hạ tầng, thường được sử dụng để **quản lý cấu hình**, **cấp phát và chuẩn bị hệ thống**, **triển khai ứng dụng** và **điều phối nhiều bước vận hành**. Người dùng mô tả công việc bằng playbook viết bằng YAML; Ansible xác định những máy đích cần thao tác, kết nối tới chúng và thực thi các module phù hợp.

Trong cách sử dụng phổ biến với Linux/Unix:

1. **Control node** là máy cài Ansible và khởi chạy lệnh, có thể là máy kỹ sư hoặc runner của CI/CD.
2. **Inventory** mô tả danh sách máy đích và cách nhóm chúng, ví dụ `webservers`, `databases`.
3. Ansible thường kết nối tới **managed nodes** (máy được quản lý) qua **SSH**, thực thi tác vụ và nhận kết quả.
4. Playbook tập hợp các **task**, mỗi task thường gọi một **module** như `ansible.builtin.apt`, `ansible.builtin.copy` hoặc `ansible.builtin.service`.

Ansible thường được gọi là **agentless** vì trong mô hình SSH phổ biến không cần cài một dịch vụ agent Ansible chạy thường trực trên từng máy Linux. Tuy nhiên, máy đích vẫn cần đáp ứng điều kiện của cách kết nối và module đang sử dụng; nhiều module Linux cần Python. Với Windows, Ansible có thể dùng WinRM hoặc PSRP cùng các module phù hợp, thay vì áp dụng nguyên xi quy trình SSH/Linux.

```mermaid
flowchart LR
    A["Git: playbook và cấu hình"] --> B["Control node / CI runner"]
    I["Inventory: nhóm máy và biến"] --> B
    B -->|"SSH"| L1["Máy Linux web01"]
    B -->|"SSH"| L2["Máy Linux web02"]
    B -->|"WinRM / PSRP"| W["Máy Windows"]
    L1 --> R["Kết quả: ok / changed / failed"]
    L2 --> R
    W --> R
```

Sơ đồ mô tả luồng điều khiển điển hình: cấu hình và inventory được đưa vào lần chạy Ansible; Ansible kết nối từ control node, thực hiện tác vụ trên các máy được chọn và trả kết quả. Ansible không mặc định chạy liên tục để tự phát hiện mọi thay đổi trên máy. Muốn kiểm tra hoặc đưa máy về chuẩn theo chu kỳ, bạn phải chủ động lập lịch hoặc kích hoạt các lần chạy phù hợp.

## 3. Các thành phần cần biết trước khi viết playbook

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Inventory** | Liệt kê và nhóm máy cần quản lý; có thể tĩnh hoặc lấy động từ hệ thống khác | Nhóm `webservers` gồm `web01`, `web02` |
| **Playbook** | Tệp YAML mô tả một hay nhiều *play* và thứ tự các công việc | `site.yml` |
| **Play** | Gắn một nhóm máy đích với danh sách task, biến và đặc quyền thực thi | `hosts: webservers` |
| **Task** | Một bước công việc có tên, thường gọi một module | “Đảm bảo Nginx được cài” |
| **Module** | Đơn vị thực hiện hành động cụ thể và trả kết quả | `ansible.builtin.apt` |
| **Variable / Jinja2** | Tham số hóa cấu hình theo máy hoặc môi trường và kết xuất giá trị vào nội dung | `{{ inventory_hostname }}` |
| **Role** | Đóng gói tasks, handlers, templates và biến để tái sử dụng | Role `webserver` |
| **Collection** | Gói phân phối module, plugin, role và nội dung Ansible liên quan | `ansible.builtin` |
| **Handler** | Task chỉ được kích hoạt khi có task thông báo thay đổi | Khởi động lại dịch vụ sau khi đổi tệp cấu hình |
| **Vault** | Mã hóa dữ liệu nhạy cảm được lưu cùng dự án Ansible | Tệp biến chứa mật khẩu đã mã hóa |

Tên đầy đủ dạng `ansible.builtin.copy` được gọi là **Fully Qualified Collection Name (FQCN)**. Viết rõ FQCN giúp người đọc xác định module được sử dụng và giảm nhầm lẫn khi một dự án có nhiều collection.

Một playbook thường có cấu trúc:

```yaml
---
- name: Mô tả mục tiêu của play
  hosts: ten_nhom_trong_inventory
  become: true
  tasks:
    - name: Mô tả một thay đổi
      ansible.builtin.module_name:
        option_name: option_value
```

Ở đây, `hosts` chọn máy từ inventory; `become: true` yêu cầu nâng quyền (thường qua `sudo`) cho các task cần thao tác hệ thống, với điều kiện tài khoản kết nối được cấp quyền tương ứng. `module_name` chỉ là chỗ giữ chỗ minh họa, không phải module có thể chạy.

## 4. Vì sao tính idempotent quan trọng?

Một thao tác có tính **idempotent** khi áp dụng lặp lại với cùng điều kiện mà không tiếp tục tạo ra thay đổi không cần thiết sau khi trạng thái mục tiêu đã đạt được.

Ví dụ, với một máy đã cài Nginx:

```yaml
- name: Đảm bảo gói Nginx có mặt
  ansible.builtin.apt:
    name: nginx
    state: present
```

Ở lần đầu, task có thể cài gói và được báo `changed`. Nếu gói đã có và không có thay đổi nào khác liên quan, những lần chạy sau thường được báo `ok`. Module diễn đạt **trạng thái cần đạt** (`present`), thay vì một chuỗi lệnh cài đặt thực hiện vô điều kiện.

Điều này có lợi vì cùng playbook được sử dụng cho máy mới, máy đã chạy lâu và lần khôi phục sau sự cố. Tuy nhiên, **không phải mọi task đều tự động idempotent**: các lệnh `shell`/`command`, script tùy biến hoặc tác vụ gọi API có tác dụng phụ có thể tạo thay đổi ở mỗi lần chạy. Tính idempotent còn phụ thuộc cách dùng module và điều kiện thực tế.

Ansible cũng phân biệt ba trạng thái kết quả thường gặp:

- `ok`: task đã thực hiện thành công và không báo thay đổi.
- `changed`: task đã thực hiện thành công và báo có thay đổi.
- `failed`: task thất bại; cần xem thông báo lỗi và tác động tới các bước tiếp theo.

Các số liệu này giúp rà soát thay đổi giữa các lần chạy, nhưng không thay thế việc kiểm tra dịch vụ thực sự hoạt động đúng.

## 5. Thực hành: cấu hình hai máy chủ web Ubuntu

Tình huống: bạn cần hai máy Ubuntu cài Nginx, luôn bật dịch vụ khi khởi động và có một trang kiểm tra thống nhất. Ví dụ tập trung vào máy Ubuntu/Debian dùng trình quản lý gói APT; hệ điều hành khác sẽ cần module hoặc tham số khác.

### 5.1. Chuẩn bị

Giả sử bạn có:

- Một **control node** đã cài Ansible và chạy được `ansible`/`ansible-playbook`.
- Hai máy Ubuntu thử nghiệm có IP minh họa `192.0.2.10` và `192.0.2.11`; khi thực hành hãy thay bằng IP hoặc tên DNS thực tế.
- Tài khoản SSH `deploy` trên mỗi máy, có thể nâng quyền bằng `sudo` khi cần; các máy có Python và truy cập kho gói APT phù hợp.

Tạo thư mục làm việc với hai tệp sau:

```text
ansible-demo/
├── inventory.ini
└── site.yml
```

Nội dung `inventory.ini`:

```ini
[webservers]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy
```

`web01`, `web02` là tên logic trong Ansible; `ansible_host` là địa chỉ dùng để kết nối. Nhóm `webservers` cho phép chạy cùng một play với hai máy. Trong dự án thực tế, inventory có thể được chia theo môi trường hoặc lấy từ cloud/API để hạn chế cập nhật thủ công.

Kiểm tra khả năng kết nối và thực thi module:

```bash
ansible -i inventory.ini webservers -m ansible.builtin.ping
```

**Lưu ý:** `ansible.builtin.ping` kiểm tra Ansible có kết nối và thực thi module được hay không; đây không phải lệnh ICMP `ping` thông thường. Nếu thất bại, cần kiểm tra SSH, khóa truy cập, người dùng, Python trên máy đích và cấu hình mạng trước khi chạy playbook.

### 5.2. Viết playbook

Nội dung `site.yml`:

```yaml
---
- name: Đưa các máy web Ubuntu về cấu hình mẫu
  hosts: webservers
  become: true

  vars:
    page_title: "Trang kiểm tra được quản lý bằng Ansible"

  tasks:
    - name: Đảm bảo Nginx được cài
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Tạo trang kiểm tra độc lập với trang web chính
      ansible.builtin.copy:
        dest: /var/www/html/ansible-demo.html
        content: |
          <!doctype html>
          <html lang="vi">
          <head>
            <meta charset="utf-8">
            <title>{{ page_title }}</title>
          </head>
          <body>
            <h1>{{ page_title }}</h1>
            <p>Máy: {{ inventory_hostname }}</p>
          </body>
          </html>
        owner: root
        group: root
        mode: "0644"

    - name: Đảm bảo Nginx đang chạy và bật khi khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Điểm cần đọc trong ví dụ:

1. `hosts: webservers` áp dụng play cho cả hai máy trong nhóm.
2. `become: true` dùng quyền nâng cao để cài gói, ghi tệp hệ thống và quản lý dịch vụ.
3. Module `apt` bảo đảm gói có mặt; `update_cache` làm mới thông tin kho gói khi cần, còn `cache_valid_time` giới hạn việc làm mới liên tục.
4. Module `copy` ghi một tệp có nội dung dự kiến. Các biểu thức `{{ page_title }}` và `{{ inventory_hostname }}` được kết xuất bởi Jinja2; tên máy sẽ khác nhau trên từng host.
5. Module `service` bảo đảm dịch vụ đã khởi chạy và được bật ở lần khởi động hệ thống tiếp theo.

Ví dụ dùng tên tệp `ansible-demo.html` để thực hành mà không thay thế trang chủ hiện có. Với website thật, cấu hình virtual host, TLS, quyền truy cập và vòng đời triển khai ứng dụng cần được thiết kế riêng.

### 5.3. Xem trước, chạy và kiểm tra

Thực hiện các lệnh tại thư mục `ansible-demo/`:

```bash
# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.ini site.yml --syntax-check

# Ước lượng thay đổi và xem khác biệt tệp nếu module hỗ trợ
ansible-playbook -i inventory.ini site.yml --check --diff

# Áp dụng cấu hình thật trên hai máy
ansible-playbook -i inventory.ini site.yml

# Chạy lần nữa để kiểm tra khả năng lặp lại
ansible-playbook -i inventory.ini site.yml
```

`--syntax-check` kiểm tra khả năng phân tích playbook, không xác nhận mọi tham số, quyền hay kết nối đều đúng. `--check` yêu cầu Ansible mô phỏng thay đổi trên những module có hỗ trợ; `--diff` hiển thị một số khác biệt, đặc biệt với tệp được quản lý. **Không coi check mode là bảo đảm tuyệt đối**: một số module không hỗ trợ mô phỏng đầy đủ và một playbook trên máy hoàn toàn mới có thể cần tài nguyên được tạo ở task trước nhưng check mode chưa tạo chúng.

Sau khi chạy thật, có thể kiểm tra dịch vụ và truy cập `http://<dia-chi-may>/ansible-demo.html` trong mạng thử nghiệm nếu cổng HTTP được cho phép. Khi chạy lại mà không đổi input hoặc trạng thái hệ thống, các task quản lý gói, tệp và dịch vụ thông thường sẽ báo `ok` nhiều hơn `changed`. Đây là cách quan sát sơ bộ tính idempotent.

**Về an toàn vận hành:** hãy bắt đầu với môi trường thử nghiệm, dùng tài khoản có quyền phù hợp, rà soát `--check --diff`, triển khai theo nhóm nhỏ và chuẩn bị cách khôi phục trước khi áp dụng lên production. Check mode không thay thế thử nghiệm tích hợp hoặc kế hoạch rollback.

## 6. Từ ví dụ nhỏ tới quản lý hạ tầng thực tế

Khi mở rộng lên hàng trăm máy, việc để toàn bộ logic trong một `site.yml` sẽ khó bảo trì. Ansible cung cấp các cơ chế tổ chức để kiểm soát độ phức tạp:

| Nhu cầu | Cách Ansible thường giải quyết |
| --- | --- |
| Tách môi trường `dev`/`staging`/`production` | Inventory, nhóm host và biến theo nhóm/máy |
| Dùng chung cấu hình nhưng khác port hoặc đường dẫn | Variables và template Jinja2 |
| Dùng lại logic cài Nginx ở nhiều dự án | Role, collection |
| Chỉ khởi động lại dịch vụ khi cấu hình có thay đổi | `notify` và handler |
| Tránh đưa mật khẩu/token dưới dạng rõ vào Git | Ansible Vault hoặc secret manager tích hợp |
| Lấy danh sách máy biến động trên cloud | Dynamic inventory hoặc inventory plugin |
| Kiểm tra thay đổi trước khi triển khai | Git review, lint, test, `--check`, `--diff`, triển khai theo đợt |
| Có bằng chứng đã áp dụng cấu hình | Log lần chạy, kết quả từng host/task, lịch sử pipeline và commit |

Chẳng hạn, thay vì chép từng mật khẩu vào playbook, dự án có thể lưu biến bí mật đã mã hóa bằng Ansible Vault và cấp quyền giải mã có kiểm soát lúc chạy. Vault bảo vệ dữ liệu **khi lưu trữ dưới dạng mã hóa**; nó không tự động bảo vệ bí mật nếu người dùng in giá trị ra log hay để lộ khóa giải mã. Khi sử dụng module hoặc task có thể xuất dữ liệu nhạy cảm, cần cân nhắc cơ chế che log như `no_log: true`.

Tương tự, `roles` thường được dùng để gom task, template, file và handler theo một trách nhiệm. Ví dụ một role `webserver` có thể nhận các biến `listen_port` và `document_root` rồi áp dụng cùng logic cho nhiều nhóm máy. **Collections** mở rộng hệ sinh thái module và plugin để tự động hóa cloud, thiết bị mạng, container và các nền tảng khác.

Trong thực tế, Ansible thường được gắn vào pipeline:

```mermaid
flowchart LR
    A["Đề xuất thay đổi trên Git"] --> B["Review và kiểm tra"]
    B --> C["Chạy trên staging"]
    C --> D["Đánh giá kết quả"]
    D --> E["Chạy có kiểm soát trên production"]
    E --> F["Thu thập log và đối chiếu trạng thái"]
```

Quy trình này tạo mối liên hệ giữa *định nghĩa cấu hình*, *người phê duyệt*, *lần chạy* và *kết quả*. Chất lượng vận hành còn phụ thuộc kiểm thử, phân quyền, theo dõi và quy trình phản ứng khi thất bại; bản thân một playbook không tự tạo ra tất cả các bảo đảm đó.

## 7. Ansible khác gì shell script, Terraform và công cụ triển khai?

| Công cụ/cách làm | Thế mạnh chính | Quan hệ với Ansible |
| --- | --- | --- |
| **Shell script** | Tiện cho chuỗi lệnh nhỏ, kiểm tra nhanh, thao tác đặc thù | Ansible bổ sung inventory, module theo trạng thái và báo cáo theo host; script vẫn có chỗ dùng khi module không đáp ứng |
| **Terraform / OpenTofu** | Khai báo, tạo và quản lý vòng đời tài nguyên hạ tầng như VM, mạng, dịch vụ cloud | Thường dùng để tạo tài nguyên; Ansible có thể cấu hình hệ điều hành và dịch vụ sau khi máy sẵn sàng |
| **CI/CD** | Kích hoạt, kiểm tra, phê duyệt và ghi nhận các bước phát hành | Có thể gọi Ansible như một bước triển khai hoặc vận hành |
| **Kubernetes** | Điều phối workload container và đối chiếu trạng thái mong muốn trong cluster | Phù hợp cho workload container; Ansible có thể hỗ trợ chuẩn bị máy, cấu hình phụ trợ hoặc thao tác API liên quan |

Ranh giới không tuyệt đối: Ansible có module để làm việc với cloud và Kubernetes; Terraform cũng có cơ chế tích hợp cấu hình. Sự phân công nên dựa trên tài nguyên cần quản lý, đặc điểm trạng thái, khả năng kiểm soát thay đổi và năng lực của đội vận hành.

## 8. Những giới hạn và lỗi tư duy thường gặp

**“Có YAML là hệ thống sẽ tự đồng bộ liên tục.”** Sai. Ansible thường hoạt động khi được gọi. Nếu ai đó sửa cấu hình sau lần chạy, sự lệch chuẩn vẫn tồn tại cho tới khi hệ thống có lần kiểm tra hoặc áp dụng tiếp theo. Cần xác định lịch chạy, cảnh báo và quyền thay đổi trực tiếp trên máy.

**“Task nào cũng chạy lại an toàn.”** Sai. Task dùng module theo trạng thái như `apt`, `copy`, `service` thường dễ lặp lại hơn các lệnh shell tùy ý. Khi bắt buộc dùng lệnh, cần tự xác định điều kiện chạy, trạng thái báo `changed` và cách xử lý lỗi.

**“`--check` chạy tốt thì production chắc chắn an toàn.”** Sai. Check mode có giới hạn; lỗi mạng, đặc quyền, gói phần mềm, thứ tự phụ thuộc và tác động của ứng dụng vẫn có thể chỉ xuất hiện khi chạy thật. Hãy thử ở staging, có giám sát và kế hoạch phục hồi.

**“Agentless nghĩa là không có yêu cầu gì trên máy đích.”** Sai. Phải có đường kết nối, xác thực, quyền, runtime hoặc plugin phù hợp với module; trên nhiều máy Linux, Python vẫn là điều kiện cần.

**“Mọi cấu hình nên được ghi trực tiếp trong playbook.”** Không nên. Biến theo môi trường, template, role và kho bí mật giúp tránh trùng lặp, giảm rủi ro lộ thông tin và dễ review hơn. Đồng thời, các giá trị quan trọng như quyền file cần được khai báo rõ để tránh phụ thuộc mặc định khác nhau giữa máy.

## 9. Bài tập tự kiểm tra

1. Tại sao sửa trực tiếp `/etc/nginx/` trên một máy production lại có thể gây *configuration drift*? Đội vận hành cần làm gì để thay đổi đó được duy trì và tái lập?
2. Nếu `web01` đã cài Nginx còn `web02` chưa cài, task `ansible.builtin.apt` với `state: present` có thể trả trạng thái gì ở từng máy? Vì sao?
3. Trong playbook ví dụ, muốn thay thông điệp trên trang kiểm tra, nên sửa dòng nào? Khi chạy lại, task nào có khả năng báo `changed`?
4. Vì sao cần phân biệt `--syntax-check`, `--check --diff` và chạy thật? Mỗi cách kiểm tra bỏ sót điều gì?
5. Nếu thêm 100 máy mới từ cloud, bạn sẽ thay đổi cách quản lý inventory và vai trò của pipeline như thế nào để tránh thao tác thủ công?

**Gợi ý đối chiếu:** (1) thay đổi ngoài định nghĩa chuẩn sẽ không tái tạo được; cần cập nhật cấu hình được quản lý trong Git và triển khai theo quy trình. (2) `web01` thường `ok`, `web02` thường `changed`, giả sử không có lỗi hay thay đổi khác. (3) sửa biến `page_title`; task `copy` có thể báo `changed`. (4) lần lượt kiểm tra phân tích YAML, mô phỏng một phần thay đổi và áp dụng thực tế; cả ba đều cần thiết tùy tình huống. (5) cân nhắc dynamic inventory, nhóm máy, role tái sử dụng và quy trình triển khai theo đợt.

## Kết luận

Ansible biến các thao tác cấu hình lặp lại thành định nghĩa có thể đọc, kiểm tra, lưu phiên bản và thực thi cho nhiều máy. Giá trị cốt lõi của nó trong DevOps là giúp đội ngũ mô tả **trạng thái mong muốn**, giảm **lệch cấu hình**, thực hiện thay đổi nhất quán và có dữ liệu để đối chiếu sau triển khai. Từ nền tảng này, bạn có thể học sâu hơn về inventory, kết nối, playbook, module, biến Jinja2, roles, collections, Ansible Vault và quy trình kiểm soát thay đổi trước khi vận hành ở quy mô lớn.
