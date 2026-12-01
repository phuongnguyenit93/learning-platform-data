# Cấu trúc `tasks`, `handlers`, `templates`, `files`, `defaults`, `vars` và `meta` trong Ansible Roles

## 1. Vì sao cần tổ chức cấu hình thành role?

Khi một playbook phải cài đặt gói, tạo thư mục, triển khai tệp cấu hình, khởi động dịch vụ và duy trì cấu hình trên nhiều máy, viết mọi thao tác trong một tệp YAML sẽ nhanh chóng gây khó đọc và khó tái sử dụng. **Ansible role** gom các thành phần của một trách nhiệm hạ tầng vào một cấu trúc thư mục có quy ước. Chẳng hạn, role `webapp` chịu trách nhiệm chuẩn bị máy chủ web; playbook chỉ cần khai báo máy đích và gọi role đó.

Trong quản lý cấu hình hạ tầng bằng Ansible, cấu trúc role giúp:

- **Tách trách nhiệm:** tác vụ thi hành, thao tác phản ứng với thay đổi, tệp mẫu, tệp tĩnh và biến cấu hình có vị trí riêng.
- **Tái sử dụng:** cùng một role áp dụng cho môi trường thử nghiệm và sản xuất thông qua các giá trị cấu hình khác nhau.
- **Duy trì tính nhất quán:** mọi máy cùng nhóm được đưa về trạng thái mong muốn bằng các module Ansible có tính idempotent.
- **Kiểm soát thay đổi:** có thể kiểm tra cú pháp, chạy chế độ dự báo (`--check`) và xem khác biệt (`--diff`) trước khi áp dụng trên nhiều máy.

Sau bài này, bạn có thể đọc một role đang có, chọn đúng thư mục để thêm một thay đổi và tạo một role nhỏ từ đầu với `tasks`, `handlers`, `templates`, `files`, `defaults`, `vars` và `meta`.

## 2. Cây thư mục chuẩn và vai trò của từng thành phần

Ví dụ một dự án có playbook `site.yml` và role `webapp`:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── webapp/
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── templates/
        │   └── site.conf.j2
        ├── files/
        │   └── index.html
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml
        └── meta/
            └── main.yml
```

| Thành phần | Chứa nội dung gì? | Quy tắc cần nhớ |
|---|---|---|
| `tasks/main.yml` | Danh sách task cài đặt và cấu hình tài nguyên | Điểm vào mặc định của các task trong role, thực thi theo thứ tự |
| `handlers/main.yml` | Các task xử lý sự kiện thay đổi, thường reload/restart dịch vụ | Task thông thường dùng `notify` để yêu cầu handler chạy khi có thay đổi |
| `templates/` | Tệp mẫu Jinja2, thường có đuôi `.j2` | Module `ansible.builtin.template` dựng nội dung từ biến trước khi ghi vào máy đích |
| `files/` | Tệp tĩnh cần sao chép nguyên nội dung | Module `ansible.builtin.copy` có thể lấy tệp tương đối từ thư mục này |
| `defaults/main.yml` | Giá trị cấu hình mặc định của role | Có độ ưu tiên biến thấp, phù hợp làm giao diện tùy chỉnh cho người dùng role |
| `vars/main.yml` | Biến của role có độ ưu tiên cao hơn `defaults` | Phù hợp với giá trị nội bộ; tránh đặt ở đây những tham số cần ghi đè linh hoạt |
| `meta/main.yml` | Metadata và danh sách role phụ thuộc | Dùng `dependencies` khi role phải chạy sau role phụ thuộc; metadata còn phục vụ phân phối role |

Đây là **quy ước thư mục** mà Ansible tự nhận diện khi nạp role; không cần khai báo đường dẫn đến từng tệp `main.yml`. Các thư mục không dùng có thể được bỏ qua. Role cũng có thể thêm `tasks/install.yml`, `tasks/configure.yml` hay nhiều template khác và gọi chúng từ `tasks/main.yml`.

Một role có thể nằm trong `roles/` của dự án, trong đường dẫn cấu hình bởi `roles_path`, hoặc trong một Ansible collection. Cấu trúc bên trong role vẫn tuân theo nguyên tắc tương tự.

## 3. Luồng thực thi: từ playbook đến handler

Ví dụ playbook gọi một role:

```yaml
# site.yml
---
- name: Cau hinh cac may chu web
  hosts: webservers
  become: true
  roles:
    - role: webapp
      webapp_listen_port: 8080
```

Khi play này chạy, Ansible nạp role và các biến liên quan, thực thi task trong `tasks/main.yml` theo thứ tự, đồng thời ghi nhận các handler được thông báo bởi task có trạng thái `changed`. Handler thường được chạy tại các điểm đồng bộ handler của play, trong đó có cuối phần task của play. Có thể yêu cầu chạy sớm hơn bằng `meta: flush_handlers` khi thật sự cần.

```mermaid
flowchart TD
    A[Playbook khai báo role webapp] --> B[Nạp defaults, vars và metadata]
    B --> C[Chạy tasks/main.yml]
    C --> D{Task có changed và notify?}
    D -- Có --> E[Đưa handler vào hàng đợi]
    D -- Không --> F[Chạy task tiếp theo]
    E --> F
    F --> G[Đến điểm chạy handlers]
    G --> H[Thực thi mỗi handler được thông báo]
```

**Điểm phân biệt quan trọng:** `tasks` là các bước cần kiểm tra, duy trì trạng thái trên mỗi lần chạy; `handlers` là các bước phản ứng với những thay đổi thực tế. Ví dụ sửa tệp cấu hình Nginx có thể yêu cầu reload Nginx, nhưng không nên reload nếu tệp vẫn y nguyên.

## 4. Ví dụ hoàn chỉnh: role cấu hình Nginx trên Ubuntu/Debian

Ta sẽ xây một role `webapp` cài Nginx, tạo thư mục web, đưa trang HTML tĩnh lên máy chủ, sinh cấu hình virtual host từ Jinja2 và reload Nginx khi cấu hình đổi. Ví dụ dùng `apt` và bố cục `sites-available`/`sites-enabled`, nên **nhắm đến Ubuntu/Debian có Nginx**, có quyền `become`, và có hệ quản lý dịch vụ tương thích. Hệ điều hành khác cần điều chỉnh package manager và đường dẫn cấu hình.

### 4.1. `defaults/main.yml`: biến có thể tùy chỉnh

```yaml
# roles/webapp/defaults/main.yml
---
webapp_listen_port: 8080
webapp_site_name: ansible-demo
webapp_document_root: /var/www/ansible-demo
```

Đây là những **giá trị mặc định công khai** của role. Playbook ở phần trước thay `webapp_listen_port` thành `8080` (trùng mặc định để dễ nhìn); môi trường khác có thể dùng `9090` mà không sửa code role.

### 4.2. `vars/main.yml`: giá trị nội bộ của role

```yaml
# roles/webapp/vars/main.yml
---
webapp_package_name: nginx
webapp_service_name: nginx
webapp_site_config: "/etc/nginx/sites-available/{{ webapp_site_name }}.conf"
```

Các giá trị này mô tả cách role tương tác với Nginx trên hệ điều hành đã chọn. Biến trong `vars/main.yml` thường có độ ưu tiên cao hơn biến inventory; nếu muốn người triển khai dễ thay tên package hoặc dịch vụ, hãy chuyển những biến đó sang `defaults/main.yml`.

### 4.3. `files/index.html`: nội dung tĩnh

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Ansible Role Demo</title></head>
  <body><h1>Trang duoc trien khai bang Ansible role</h1></body>
</html>
```

Tệp nằm trong `files/` được sao chép dưới dạng nguyên bản. Nếu HTML cần thay đổi theo inventory, ví dụ hiển thị tên môi trường, hãy đặt nó trong `templates/` và dùng module `template`.

### 4.4. `templates/site.conf.j2`: cấu hình từ biến Jinja2

```nginx
# roles/webapp/templates/site.conf.j2
server {
    listen {{ webapp_listen_port }};
    server_name _;

    root {{ webapp_document_root }};
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Ansible kết xuất các biểu thức `{{ ... }}` trên **máy điều khiển** rồi module `template` chuyển nội dung đã kết xuất tới máy đích. Với `webapp_listen_port: 8080`, dòng `listen` nhận giá trị `8080`. Đừng dùng `copy` nếu cần xử lý Jinja2; `copy` không tự diễn giải biểu thức trong nội dung tệp nguồn.

### 4.5. `tasks/main.yml`: chuỗi thao tác đạt trạng thái mong muốn

```yaml
# roles/webapp/tasks/main.yml
---
- name: Cai dat Nginx
  ansible.builtin.apt:
    name: "{{ webapp_package_name }}"
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Tao thu muc chua website
  ansible.builtin.file:
    path: "{{ webapp_document_root }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Trien khai trang HTML tinh
  ansible.builtin.copy:
    src: index.html
    dest: "{{ webapp_document_root }}/index.html"
    owner: root
    group: root
    mode: "0644"

- name: Tao cau hinh virtual host
  ansible.builtin.template:
    src: site.conf.j2
    dest: "{{ webapp_site_config }}"
    owner: root
    group: root
    mode: "0644"
  notify: Reload webapp nginx

- name: Kich hoat virtual host
  ansible.builtin.file:
    src: "{{ webapp_site_config }}"
    dest: "/etc/nginx/sites-enabled/{{ webapp_site_name }}.conf"
    state: link
  notify: Reload webapp nginx

- name: Dam bao Nginx duoc bat va chay
  ansible.builtin.service:
    name: "{{ webapp_service_name }}"
    enabled: true
    state: started
```

Ansible tự tìm `index.html` trong `roles/webapp/files/` và `site.conf.j2` trong `roles/webapp/templates/` khi role sử dụng các đường dẫn `src` tương đối như trên. `cache_valid_time: 3600` cho phép tái sử dụng cache APT còn mới trong một giờ; sau khoảng đó, việc cập nhật cache có thể được ghi nhận là thay đổi hợp lệ. Các module `apt`, `file`, `copy`, `template` và `service` kiểm tra trạng thái tài nguyên trước khi thực hiện thay đổi; nhờ đó việc chạy lặp lại thường không tạo thay đổi ở tài nguyên đã đúng trạng thái.

Hai task cấu hình virtual host đều `notify` cùng tên handler. Nếu cả hai thay đổi trong một lượt chạy, handler đó vẫn được xếp chạy **một lần** tại điểm chạy handlers; nếu không có task nào báo `changed`, nó không chạy.

### 4.6. `handlers/main.yml`: chỉ reload khi có thay đổi

```yaml
# roles/webapp/handlers/main.yml
---
- name: Reload webapp nginx
  ansible.builtin.service:
    name: "{{ webapp_service_name }}"
    state: reloaded
```

`notify: Reload webapp nginx` phải khớp tên handler. `state: reloaded` yêu cầu nạp lại cấu hình dịch vụ; `state: restarted` khởi động lại dịch vụ. Chọn thao tác phù hợp với phần mềm và loại thay đổi. Handler không phải cơ chế kiểm thử cấu hình: trong môi trường sản xuất, nên bổ sung bước xác thực cấu hình Nginx (`nginx -t`) và cơ chế triển khai an toàn trước khi cho phép reload.

### 4.7. `meta/main.yml`: metadata và dependencies

```yaml
# roles/webapp/meta/main.yml
---
dependencies: []
```

`dependencies: []` nghĩa là ví dụ này không yêu cầu role khác chạy trước. Khi role thực sự phụ thuộc vào một role khác, có thể khai báo:

```yaml
# Minh hoa cho role co dependency, khong phai cau hinh bat buoc cua vi du.
dependencies:
  - role: common
```

Khi có dependency, role `common` phải tồn tại trong đường dẫn role/collection mà Ansible tìm được và phải đáp ứng môi trường chạy. `meta/main.yml` cũng có thể khai báo `galaxy_info` như mô tả, tác giả, giấy phép và nền tảng hỗ trợ khi đóng gói, chia sẻ role qua Ansible Galaxy. Không nên thêm dependency chỉ để tổ chức các task cùng một trách nhiệm; có thể chia task thành các tệp con ngay trong một role.

### 4.8. Playbook gọi role và truyền tham số

```yaml
# site.yml
---
- name: Trien khai may chu web
  hosts: webservers
  become: true
  roles:
    - role: webapp
      webapp_listen_port: 9090
      webapp_site_name: training
      webapp_document_root: /var/www/training
```

Với khai báo này, role dựng trang trong `/var/www/training` và cấu hình Nginx lắng nghe cổng `9090`. Cần bảo đảm cổng được phép trong tường lửa và không xung đột với dịch vụ hiện có. Nếu máy chạy nhiều virtual host, `server_name _` trong ví dụ chỉ là cấu hình minh họa; cần thiết kế tên miền, cổng và default server phù hợp trước khi dùng thực tế.

## 5. Quy tắc chi tiết của từng thư mục

### `tasks/`: thực thi và chia nhỏ công việc

`tasks/main.yml` là điểm vào mặc định. Khi số task tăng, chia thành các tệp theo giai đoạn và gọi từ `main.yml`:

```yaml
# roles/webapp/tasks/main.yml
---
- name: Cai dat cac thanh phan
  ansible.builtin.import_tasks: install.yml

- name: Cau hinh dich vu
  ansible.builtin.import_tasks: configure.yml
```

`import_tasks` nạp task tĩnh trong lúc phân tích playbook; `include_tasks` nạp động khi chạy và hữu ích nếu đường dẫn hoặc điều kiện cần quyết định ở runtime. Các tệp `install.yml` và `configure.yml` là **danh sách task**, không phải playbook chứa `hosts` ở cấp cao nhất. Những tệp này chỉ là ví dụ mở rộng, không cần tạo để chạy mẫu một tệp ở mục 4.

### `handlers/`: liên kết `changed` và `notify`

Handler đặc biệt phù hợp với reload dịch vụ sau khi sửa cấu hình. Một số đặc tính quan trọng:

- Task chỉ gửi thông báo khi kết quả là `changed`, trừ khi chủ động điều chỉnh bằng `changed_when` hoặc cơ chế khác.
- Nhiều thông báo đến cùng handler trong một chu kỳ khiến handler chạy một lần; thứ tự chạy handler tuân theo thứ tự định nghĩa handler, không phải thứ tự các thông báo.
- Handler thường được xử lý sau mỗi phần thực thi task tương ứng của play; có thể dùng `ansible.builtin.meta: flush_handlers` nếu bắt buộc áp dụng sớm trước task kế tiếp.
- Nếu play lỗi trước điểm chạy handler, handler đã thông báo có thể không được thực thi; cần thiết kế xử lý lỗi và `force_handlers` khi quy trình yêu cầu.

Không đặt lệnh reload sau *mọi* task bằng `command` nếu chỉ cần reload khi cấu hình đổi, vì điều đó tạo tác động không cần thiết và làm mất lợi ích idempotency.

### `templates/` và `files/`: tệp sinh động so với tệp nguyên bản

| Nhu cầu | Đặt ở đâu? | Module thường dùng | Kết quả |
|---|---|---|---|
| Cấu hình theo cổng, host, môi trường | `templates/nginx.conf.j2` | `ansible.builtin.template` | Kết xuất Jinja2 rồi triển khai |
| Trang HTML, script hoặc chứng chỉ công khai cố định | `files/` | `ansible.builtin.copy` | Sao chép nguyên nội dung |
| Tạo thư mục, liên kết hoặc quyền | Không bắt buộc có tệp nguồn | `ansible.builtin.file` | Duy trì trạng thái filesystem |

Trong Jinja2, `{{ variable }}` chèn giá trị, `{% if ... %}` và `{% for ... %}` hỗ trợ điều kiện, vòng lặp. Cần đặc biệt chú ý escape, dấu nháy và định dạng đích (Nginx, YAML, JSON); nội dung được kết xuất vẫn phải hợp lệ theo ứng dụng nhận cấu hình. Không đưa mật khẩu hoặc khóa bí mật thẳng vào tệp mẫu/tệp tĩnh đã commit; sử dụng Ansible Vault hoặc một hệ quản lý bí mật phù hợp và hạn chế hiển thị dữ liệu nhạy cảm trong log.

### `defaults/` và `vars/`: khác nhau ở khả năng ghi đè

```yaml
# roles/webapp/defaults/main.yml
webapp_listen_port: 8080
```

```yaml
# group_vars/webservers.yml (vi du tai du an goi role)
webapp_listen_port: 9090
```

Trong trường hợp thông thường, giá trị `9090` từ inventory/group variables ghi đè mặc định `8080`. Ngược lại, nếu role đặt `webapp_listen_port` trong `vars/main.yml`, biến role có độ ưu tiên cao hơn nhiều loại biến inventory và giá trị cấu hình bên ngoài có thể không còn tác dụng như mong đợi. Thứ tự ưu tiên đầy đủ của Ansible còn phụ thuộc loại biến, vị trí khai báo và phiên bản sử dụng; **đừng mặc định mọi biến đều có thể ghi đè lẫn nhau**.

Nguyên tắc thực hành:

- Đưa cổng, tên thư mục đích, tính năng bật/tắt và tham số môi trường vào `defaults/main.yml`.
- Đưa các hằng số nội bộ ít cần thay đổi vào `vars/main.yml`, hoặc dùng `defaults` nếu người vận hành vẫn cần tùy chỉnh.
- Đặt biến theo tiền tố của role (`webapp_...`) để giảm đụng tên giữa nhiều role.
- Giữ bí mật ngoài mã nguồn không mã hóa; role có thể nhận giá trị bí mật qua biến đã được bảo vệ, thay vì lưu trực tiếp trong `defaults` hay `vars`.

### `meta/`: phụ thuộc và phân phối role

Metadata cho phép role khai báo danh sách role cần chạy trước và thông tin phục vụ quản lý/phân phối. Dependencies là **quan hệ giữa các role**; chúng không thay thế việc chia nhỏ task hay cài đặt package bằng module. Khi role phụ thuộc `common`, cần chắc chắn `common` đã sẵn sàng và không tạo vòng phụ thuộc. Đối với role dùng trong collection, cách đóng gói và tham chiếu role tuân theo quy ước collection tương ứng.

## 6. Kiểm tra role trước khi triển khai hàng loạt

Từ thư mục `ansible-project/`, với inventory chứa nhóm `webservers` và máy đích có quyền phù hợp, lần lượt thực hiện:

```bash
# Kiem tra cu phap va kha nang phan tich playbook.
ansible-playbook -i inventory.ini site.yml --syntax-check

# Du bao thay doi, dong thoi hien diff voi module ho tro.
ansible-playbook -i inventory.ini site.yml --check --diff

# Ap dung len may dich sau khi xem xet ket qua.
ansible-playbook -i inventory.ini site.yml

# Chay lai de kiem chung tinh idempotent.
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` dự báo kết quả với các module có hỗ trợ check mode; nó **không bảo đảm** mô phỏng hoàn toàn mọi tác vụ và cũng không xác nhận Nginx sẽ chấp nhận cấu hình mới. `--diff` có thể hiển thị nội dung thay đổi, nên tránh để lộ thông tin nhạy cảm trong output. Với cấu hình dịch vụ quan trọng, cần có bước kiểm tra cú pháp của dịch vụ, kiểm thử trên một máy đại diện và chiến lược triển khai theo nhóm nhỏ trước khi mở rộng.

Để rà soát thêm quy ước triển khai, có thể chạy `ansible-lint` nếu công cụ này đã được cài trên máy điều khiển. Sau lần triển khai thành công đầu tiên, chạy lặp lại trong cùng trạng thái thường cho `changed=0` ở các task duy trì cấu hình và không kích hoạt handler reload. Nếu vẫn có task liên tục báo thay đổi, hãy điều tra task đó trước khi nhân rộng.

## 7. Lỗi thường gặp và cách nhận diện

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Role không tìm thấy | Chưa đặt role tại `roles/`, `roles_path` hoặc collection phù hợp | Kiểm tra nơi lưu role và tên gọi trong playbook |
| Task báo không tìm được `src` | Tệp không nằm đúng `files/`/`templates/`, hoặc sai đường dẫn tương đối | Kiểm tra tên tệp, chữ hoa/thường và module sử dụng |
| Biến thay đổi ở inventory nhưng role không nhận | Giá trị cùng tên nằm trong `vars/main.yml` với độ ưu tiên cao | Chuyển tham số cần tùy chỉnh vào `defaults/main.yml` |
| Handler không chạy | Task không báo `changed`, sai tên `notify`, hoặc play thất bại trước điểm xử lý | Xem output task, tên handler và luồng lỗi |
| Nginx reload thất bại | Tệp mẫu sinh ra cấu hình sai hoặc xung đột cổng/server block | Kiểm tra tệp đã kết xuất và chạy kiểm tra cấu hình dịch vụ |
| Mỗi lượt chạy đều có thay đổi | Task sử dụng lệnh không có kiểm soát trạng thái hoặc tệp sinh ra không ổn định | Ưu tiên module chuyên dụng, kiểm tra `changed_when` và nguồn template |
| Role chạy sai thứ tự | Hiểu nhầm dependencies và thứ tự tasks | Kiểm tra `meta/main.yml`, thứ tự role và điểm chạy handler |

## 8. Checklist thiết kế một role dễ vận hành

1. **Xác định một trách nhiệm rõ ràng** cho role: ví dụ cài và cấu hình Nginx, thay vì gộp nhiều dịch vụ không liên quan.
2. **Đặt công việc ở `tasks/main.yml`**, chia tệp con khi cần, dùng module có khả năng kiểm tra trạng thái.
3. **Chỉ dùng `notify` cho phản ứng cần thiết**, ví dụ reload sau khi cấu hình hoặc liên kết virtual host thay đổi.
4. **Chọn đúng `templates/` hoặc `files/`** tùy nội dung cần kết xuất Jinja2 hay sao chép nguyên bản.
5. **Đặt biến có thể tùy chỉnh trong `defaults`**, giữ `vars` cho những quyết định nội bộ thực sự cần độ ưu tiên cao.
6. **Khai báo `meta/dependencies` có chủ đích**, tránh phụ thuộc vòng và ghi rõ điều kiện môi trường.
7. **Kiểm tra trước khi chạy diện rộng**, bao gồm cú pháp, check/diff, kiểm thử cấu hình dịch vụ và lần chạy lặp lại.

## 9. Tự kiểm tra kiến thức

**Tình huống A:** Một tệp `nginx.conf.j2` dùng `{{ webapp_listen_port }}` cần triển khai theo từng môi trường. Bạn đặt nó ở đâu, dùng module nào và đặt biến cổng ở đâu để dễ ghi đè?  
**Gợi ý đáp án:** `templates/`, module `ansible.builtin.template`, biến cổng trong `defaults/main.yml`.

**Tình huống B:** Một lượt chạy sửa cả template và symlink, hai task cùng `notify` handler reload. Handler chạy mấy lần?  
**Gợi ý đáp án:** Một lần tại điểm xử lý handler tương ứng, trừ trường hợp có thêm chu kỳ thông báo sau khi đã flush handler.

**Tình huống C:** Đội vận hành sửa `webapp_listen_port` ở `group_vars` nhưng kết quả không đổi vì role cũng đặt biến đó trong `vars/main.yml`. Cần chỉnh thiết kế thế nào?  
**Gợi ý đáp án:** Chuyển biến có mục đích tùy chỉnh sang `defaults/main.yml`; chỉ giữ biến nội bộ ở `vars/main.yml`.

**Tình huống D:** Sau lần chạy đầu, playbook liên tục restart dịch vụ dù không có cấu hình mới. Bạn sẽ xem ở đâu trước?  
**Gợi ý đáp án:** Xem task nào báo `changed`, cách task phát `notify`, và liệu có lệnh hoặc template tạo khác biệt không ổn định. Chỉ reload/restart khi tài nguyên liên quan thật sự thay đổi.

Một role tốt kết hợp **task idempotent**, **handler có điều kiện**, **nguồn tệp đúng loại**, **biến có giao diện tùy chỉnh rõ ràng** và **metadata phụ thuộc minh bạch**. Nắm được vai trò từng thư mục giúp bạn xây playbook ngắn hơn, kiểm soát thay đổi dễ hơn và triển khai cấu hình nhất quán lên nhiều máy.
