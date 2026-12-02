# Xác thực đầu vào bằng `argument_specs` trong Ansible Roles

Trong Ansible, **role** đóng gói các task, biến, template và handler để có thể tái sử dụng khi cấu hình nhiều máy. Tuy nhiên, khả năng tái sử dụng chỉ đáng tin cậy khi người gọi biết role cần những biến nào và Ansible phát hiện được giá trị không hợp lệ **trước khi** các task thay đổi hạ tầng. `argument_specs` giúp định nghĩa hợp đồng đầu vào cho role: tên biến, kiểu dữ liệu, biến bắt buộc, giá trị được phép và cấu trúc dữ liệu lồng nhau.

Bài học thuộc chương **Roles**, tập trung vào cách thiết kế, sử dụng và kiểm thử hợp đồng đầu vào của role trong quy trình tự động hóa cấu hình hạ tầng bằng Ansible. Các ví dụ dùng cú pháp tương thích với **ansible-core 2.11 trở lên** (phiên bản đưa vào cơ chế kiểm tra tham số role).

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Giải thích vì sao role cần khai báo đầu vào thay vì chỉ đọc biến trực tiếp trong task.
- Tạo `meta/argument_specs.yml` với entry point `main`, `options`, `required`, `type`, `elements`, `choices` và các tùy chọn lồng nhau.
- Gọi role qua `roles` hoặc `ansible.builtin.include_role` và nhận biết thời điểm kiểm tra đầu vào diễn ra.
- Phân biệt trách nhiệm của `argument_specs`, `defaults/main.yml` và `ansible.builtin.assert`.
- Kiểm thử cả trường hợp hợp lệ lẫn không hợp lệ, đồng thời tránh lỗi phạm vi biến và lộ bí mật khi vận hành nhiều máy.

## 2. Vấn đề: role không có hợp đồng đầu vào

Giả sử một role cấu hình dịch vụ web đọc biến `web_config_port`:

~~~yaml
# roles/web_config/tasks/main.yml
- name: Hiển thị cổng sẽ cấu hình
  ansible.builtin.debug:
    msg: "Dịch vụ sẽ nghe trên cổng {{ web_config_port }}"
~~~

Nếu người gọi quên khai báo `web_config_port`, task có thể dừng với lỗi «variable is undefined». Nếu truyền `web_config_port: "abc"`, các task đầu tiên có thể vẫn chạy, còn task tạo cấu hình hoặc khởi động dịch vụ mới thất bại. Khi chạy playbook trên nhiều máy, lỗi muộn có thể khiến trạng thái hạ tầng không đồng nhất.

Một role có hợp đồng đầu vào sẽ nêu rõ:

| Câu hỏi của người sử dụng | Cách biểu đạt trong hợp đồng |
| --- | --- |
| Biến nào cần cung cấp? | `options` và `required: true` |
| Biến phải thuộc kiểu gì? | `type: int`, `str`, `bool`, `list`, `dict`… |
| Phần tử trong danh sách thuộc kiểu gì? | `elements: str` khi `type: list` |
| Giá trị nào được chấp nhận? | `choices` |
| Dictionary cần những khóa con nào? | `type: dict` kết hợp `options` lồng nhau |
| Đầu vào có ý nghĩa gì? | `description` và `short_description` |

**Điểm cốt lõi:** `argument_specs` kiểm tra cấu trúc và kiểu dữ liệu; các ràng buộc nghiệp vụ như «cổng TCP từ 1 đến 65535», «đường dẫn phải tồn tại» hoặc «hai biến phải nhất quán» có thể cần kiểm tra bổ sung trong task.

## 3. Ansible tìm và thực thi `argument_specs` như thế nào?

Một role thường có cấu trúc:

~~~text
playbook.yml
roles/
└── web_config/
    ├── defaults/
    │   └── main.yml
    ├── meta/
    │   └── argument_specs.yml
    └── tasks/
        └── main.yml
~~~

Ansible đọc định nghĩa hợp đồng tại `roles/<tên_role>/meta/argument_specs.yml`. Trong tệp này, khóa cấp cao nhất là `argument_specs`; dưới đó là các **entry point**. Entry point `main` tương ứng với `tasks/main.yml`. Role có thể định nghĩa thêm entry point cho các file task khác khi gọi qua `tasks_from`.

Khi role có hợp đồng cho entry point được gọi, Ansible tự chèn bước kiểm tra tham số trước các task của entry point đó. Nếu kiểm tra thất bại, role dừng trước khi thực thi phần cấu hình của chính role. Bước kiểm tra tự động mang tag `always`; việc lọc tag thông thường không nên được xem là cách bỏ qua kiểm tra.

~~~text
Playbook gọi role
        |
        v
Ansible xác định entry point và biến đang có hiệu lực
        |
        v
Kiểm tra theo meta/argument_specs.yml
        |
        +---- Không hợp lệ ---> Dừng role, báo lỗi đầu vào
        |
        v
Thực hiện tasks/main.yml (hoặc tasks_from được chọn)
        |
        v
Các task áp dụng trạng thái cấu hình mong muốn
~~~

Lưu ý: giá trị mà role nhìn thấy chịu ảnh hưởng của **cơ chế ưu tiên và phạm vi biến Ansible**. Hợp đồng không tạo ra một không gian tham số cô lập như hàm trong ngôn ngữ lập trình; biến có thể đến từ inventory, `group_vars`, `host_vars`, playbook, role defaults hoặc biến truyền lúc gọi. Vì vậy nên đặt tiền tố riêng cho các biến public của role, chẳng hạn `web_config_`.

## 4. Ví dụ hoàn chỉnh: khai báo đầu vào role cấu hình web

Ta xây dựng role `web_config` nhận cổng dịch vụ, danh sách gói, chế độ bật dịch vụ, mức log và địa chỉ lắng nghe. Để tập trung vào **xác thực**, các task minh họa chỉ kiểm tra ràng buộc và in cấu hình đã nhận; trong hệ thống thật, có thể thay phần in bằng task template, package và service phù hợp.

### 4.1. Định nghĩa hợp đồng

Tạo `roles/web_config/meta/argument_specs.yml`:

~~~yaml
argument_specs:
  main:
    short_description: Kiểm tra đầu vào cấu hình dịch vụ web
    description:
      - Xác thực các biến trước khi role áp dụng cấu hình.
      - Cổng dịch vụ phải được người gọi cung cấp.
    options:
      web_config_port:
        type: int
        required: true
        description:
          - Cổng TCP mà dịch vụ web sẽ sử dụng.

      web_config_packages:
        type: list
        elements: str
        required: false
        default:
          - nginx
        description:
          - Danh sách các gói cần cài đặt.

      web_config_enabled:
        type: bool
        required: false
        default: true
        description:
          - Có bật dịch vụ khi khởi động hệ thống hay không.

      web_config_log_level:
        type: str
        required: false
        default: info
        choices:
          - info
          - warning
          - error
        description:
          - Mức ghi log được hỗ trợ.

      web_config_bind:
        type: dict
        required: false
        description:
          - Địa chỉ lắng nghe và cấu hình TLS của dịch vụ.
        options:
          address:
            type: str
            required: false
            default: "0.0.0.0"
          tls:
            type: bool
            required: false
            default: false
~~~

Cách đọc cấu trúc:

- `main` là tên entry point; `short_description` và `description` mô tả mục đích của entry point.
- `options` chứa các tham số mà role dự kiến tiêu thụ. Mỗi tham số có một nhóm thuộc tính riêng.
- `required: true` yêu cầu biến phải có giá trị trong ngữ cảnh khi role được kiểm tra.
- `type: list` + `elements: str` mô tả danh sách chuỗi; `choices` giới hạn tập giá trị cho mức log.
- `web_config_bind` là một dictionary. Khóa `options` bên trong mô tả và kiểm tra thêm `address`, `tls`.

Khai báo `default` trong hợp đồng giúp thể hiện giá trị dự kiến và phục vụ xử lý/hiển thị tham số, nhưng **không nên dựa vào đó để khởi tạo biến dùng trong task**. Khai báo giá trị mặc định thực tế ở `defaults/main.yml` để hành vi role rõ ràng và nhất quán.

### 4.2. Khai báo mặc định lúc chạy

Tạo `roles/web_config/defaults/main.yml`:

~~~yaml
web_config_packages:
  - nginx
web_config_enabled: true
web_config_log_level: info
web_config_bind:
  address: "0.0.0.0"
  tls: false
~~~

Ta **cố ý không đặt** `web_config_port` trong defaults vì muốn người gọi bắt buộc quyết định cổng. Nếu đặt biến này trong `defaults/main.yml`, giá trị mặc định đã làm nó hiện diện và `required: true` không còn phát hiện được việc người gọi quên truyền cổng.

Khi cập nhật giá trị mặc định, hãy cập nhật cả metadata `default` tương ứng trong hợp đồng để tài liệu và hành vi không lệch nhau.

### 4.3. Sử dụng đầu vào trong task

Tạo `roles/web_config/tasks/main.yml`:

~~~yaml
- name: Kiểm tra cổng TCP thuộc khoảng hợp lệ
  ansible.builtin.assert:
    that:
      - (web_config_port | int) >= 1
      - (web_config_port | int) <= 65535
    fail_msg: "web_config_port phải từ 1 đến 65535"

- name: Hiển thị cấu hình web đã được kiểm tra
  ansible.builtin.debug:
    msg:
      port: "{{ web_config_port | int }}"
      packages: "{{ web_config_packages }}"
      enabled: "{{ web_config_enabled }}"
      log_level: "{{ web_config_log_level }}"
      bind: "{{ web_config_bind }}"
~~~

Ở đây, `argument_specs` bắt các lỗi thiếu tham số, sai kiểu hay `log_level` ngoài tập `choices`. Sau đó `assert` kiểm tra ý nghĩa của một số hợp lệ về kiểu: số nguyên `70000` vẫn là số nguyên, nhưng không phải cổng TCP hợp lệ.

Việc dùng `| int` trong task cũng nhắc rằng kiểm tra kiểu **có thể thực hiện chuyển đổi khi thẩm định**; không nên mặc định rằng biến gốc đã được chuyển thành kiểu Python mong muốn ở mọi chỗ sử dụng.

### 4.4. Gọi role bằng playbook

Tạo `playbook.yml` ở cùng cấp với thư mục `roles/`:

~~~yaml
- name: Kiểm thử đầu vào role web_config
  hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: web_config
      vars:
        web_config_port: 8080
        web_config_log_level: warning
        web_config_bind:
          address: "127.0.0.1"
          tls: false
~~~

Chạy thử:

~~~bash
ansible-playbook -i localhost, playbook.yml --check
~~~

Kết quả mong đợi: bước kiểm tra tham số của role đạt, bước `assert` đạt và task `debug` hiển thị cổng `8080`, mức log `warning`, địa chỉ `127.0.0.1`. Đây là ví dụ kiểm tra cục bộ, chưa triển khai dịch vụ web thực tế.

## 5. Các tình huống lỗi và cách xác định nguyên nhân

Thay một giá trị trong `playbook.yml` rồi chạy lại. Các thông báo lỗi thực tế có thể khác nhau theo phiên bản ansible-core.

| Dữ liệu đầu vào | Kết quả mong đợi | Lớp phát hiện |
| --- | --- | --- |
| Không khai báo `web_config_port` và không có biến này ở nơi khác | Báo thiếu tham số bắt buộc | `argument_specs` (`required`) |
| `web_config_port: "khong_phai_so"` | Báo giá trị không thể dùng làm số nguyên | `argument_specs` (`type`) |
| `web_config_port: 70000` | Qua kiểm tra kiểu, dừng tại khoảng cổng | `ansible.builtin.assert` |
| `web_config_log_level: debug` | Không thuộc `info`, `warning`, `error` | `argument_specs` (`choices`) |
| `web_config_packages: {name: nginx}` | Dictionary không phù hợp với tham số danh sách | `argument_specs` (`type: list`) |
| `web_config_packages: [nginx, 123]` | Cần xem hành vi ép kiểu; không dùng ví dụ này làm kiểm thử chuỗi «nghiêm ngặt» | Bộ kiểm tra kiểu và cách chuyển đổi giá trị |
| `web_config_bind: "127.0.0.1"` | Không phải dictionary | `argument_specs` (`type: dict`) |

Ví dụ kiểm tra thiếu biến:

~~~yaml
roles:
  - role: web_config
    vars:
      web_config_log_level: info
      # web_config_port bị bỏ quên
~~~

Ansible sẽ dừng ở bước xác thực của role nếu không tìm thấy `web_config_port` từ bất kỳ nguồn biến hợp lệ nào. Nhờ vậy các task xử lý cấu hình của role chưa chạy.

**Không suy ra từ `required` rằng biến phải do người gọi truyền trực tiếp.** Nếu inventory, play vars hoặc role defaults đã định nghĩa nó, điều kiện có mặt vẫn có thể đạt. Muốn buộc từng môi trường phải chọn cổng cụ thể, không khai báo mặc định cho biến đó và quản lý rõ nguồn cung cấp biến.

## 6. Xác thực entry point khác `main`

Một role có thể cung cấp các luồng công việc riêng, chẳng hạn `tasks/main.yml` cấu hình dịch vụ và `tasks/healthcheck.yml` chỉ kiểm tra kết nối. Mỗi entry point có thể có bộ tham số khác nhau:

~~~yaml
# Trích đoạn minh họa: roles/web_config/meta/argument_specs.yml
argument_specs:
  main:
    short_description: Cấu hình web
    options:
      web_config_port:
        type: int
        required: true

  healthcheck:
    short_description: Kiểm tra địa chỉ dịch vụ web
    options:
      web_config_healthcheck_url:
        type: str
        required: true
~~~

Gọi entry point `healthcheck`:

~~~yaml
- name: Kiểm tra sức khỏe dịch vụ web
  ansible.builtin.include_role:
    name: web_config
    tasks_from: healthcheck
  vars:
    web_config_healthcheck_url: "http://127.0.0.1:8080/health"
~~~

Trong ví dụ này phải tồn tại `roles/web_config/tasks/healthcheck.yml` với các task tương ứng. Ví dụ metadata ở trên là **một phương án mở rộng độc lập**, không phải nội dung để chép đè lên mẫu đầy đủ ở mục 4; khi áp dụng thực tế, hãy giữ các `options` của `main` cần thiết và thêm entry point `healthcheck`.

Cả `ansible.builtin.include_role` (nạp động) và `ansible.builtin.import_role` (nạp tĩnh) đều có cơ chế `rolespec_validate` để kiểm soát việc kiểm tra hợp đồng. Giá trị mặc định là bật; chỉ tắt có chủ đích trong tình huống đặc biệt đã được đánh giá. Để role đáng tin cậy, nên duy trì kiểm tra trong pipeline thông thường.

## 7. Phân biệt `argument_specs`, defaults và các lớp kiểm tra khác

| Cơ chế | Mục đích chính | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| `meta/argument_specs.yml` | Định nghĩa và kiểm tra hợp đồng đầu vào role | Cổng là `int`, log level thuộc `choices` | Không thay thế ràng buộc nghiệp vụ và kiểm tra trạng thái thực của máy |
| `defaults/main.yml` | Cung cấp giá trị mặc định có ưu tiên thấp | Mức log `info`, dịch vụ được bật | Không tự phát hiện đầu vào sai nếu không có kiểm tra khác |
| `ansible.builtin.assert` | Kiểm tra điều kiện logic tại thời điểm task chạy | `1 <= port <= 65535` | Điều kiện do người viết tự thiết kế và bảo trì |
| `ansible-playbook --syntax-check` | Kiểm tra cú pháp và cấu trúc có thể phân tích tĩnh | Sai thụt lề YAML, tên task/module… | Không thay cho một lượt chạy kiểm tra đầu vào thực tế |
| `ansible-playbook --check` | Mô phỏng nhiều thay đổi để kiểm tra playbook | Xem dự kiến thay đổi trong môi trường test | Không phải module/task nào cũng hỗ trợ check mode đầy đủ |
| `ansible-lint` | Đối chiếu quy tắc chất lượng và best practices | Cách đặt tên, cú pháp, tính nhất quán | Không bảo đảm dữ liệu runtime hay điều kiện kinh doanh hợp lệ |

Một quy trình an toàn là kiểm tra tĩnh sớm, xác thực đầu vào ngay đầu role, kiểm tra điều kiện đặc thù bằng `assert` và chạy `--check --diff` trên inventory thử nghiệm trước khi áp dụng thật. Các lớp này bổ sung cho nhau.

## 8. Những lưu ý khi dùng role ở môi trường nhiều máy

### 8.1. Đặt tên biến có tiền tố riêng

Ansible sử dụng không gian biến chịu ảnh hưởng của play, inventory và cơ chế ưu tiên biến. Tên chung như `port`, `user` hay `enabled` có thể trùng với biến của role khác. Nên dùng `web_config_port`, `web_config_enabled` và tài liệu hóa chúng trong `argument_specs`.

### 8.2. Kiểu dữ liệu không thay được kiểm tra ngữ nghĩa

`type: int` giúp phát hiện đầu vào không chuyển được sang số nguyên, nhưng không bảo đảm cổng nằm trong khoảng hợp lệ. Tương tự, `type: str` không xác nhận URL truy cập được, file tồn tại hay chứng chỉ còn hạn. Hãy dùng `assert`, module truy vấn hoặc tác vụ kiểm tra chuyên biệt cho các yêu cầu này.

### 8.3. Chú ý kiểu giá trị từ inventory và template

Một giá trị trông giống số hoặc boolean có thể đi qua YAML, Jinja2, biến môi trường hoặc `--extra-vars` với kiểu khác mong đợi. Một số bộ kiểm tra tham số có cơ chế chuyển đổi kiểu khi thẩm định. Do đó cần kiểm thử đúng đường đi của dữ liệu; ở nơi task thực sự cần số, danh sách hay boolean, hãy xử lý/kiểm tra kiểu phù hợp.

### 8.4. Không đặt bí mật trong ví dụ hay thông báo lỗi

Nếu role nhận mật khẩu, token hoặc khóa riêng, lưu đầu vào qua Ansible Vault hay hệ thống quản lý bí mật thích hợp; tránh in trong `debug`, log và thông báo `assert`. Với task sử dụng bí mật, cân nhắc `no_log: true` và đánh giá đường truyền dữ liệu liên quan. `argument_specs` không thay thế cơ chế quản lý bí mật.

### 8.5. Giữ hợp đồng đồng bộ khi nâng cấp role

Thêm một biến `required: true` có thể làm các playbook cũ thất bại. Khi thay đổi hợp đồng, rà soát caller, thông báo hành vi mới, cập nhật defaults nếu phù hợp và kiểm thử các môi trường quan trọng. Tránh đổi tên biến công khai đột ngột; nếu phải đổi, có thể có giai đoạn chuyển tiếp với tài liệu rõ ràng.

### 8.6. Đặt kiểm tra trước thay đổi hạ tầng

Các task `assert` bổ sung nên nằm sớm, ngay sau bước xác thực tự động, trước các task `package`, `template`, `service` hoặc thay đổi firewall. Khi playbook tác động nhiều host, thất bại sớm sẽ giảm nguy cơ chỉ một phần máy được cấu hình.

## 9. Kiểm thử role và xử lý sự cố

Để xác nhận hợp đồng hoạt động, sử dụng inventory/test playbook trong môi trường thử nghiệm:

1. **Trường hợp đạt:** cung cấp đầy đủ `web_config_port: 8080` và các giá trị hợp lệ; xác minh task của role chạy.
2. **Trường hợp thiếu:** xóa `web_config_port` khỏi mọi nguồn biến phù hợp; xác minh role báo thiếu ngay ở bước validation.
3. **Trường hợp sai kiểu:** truyền `web_config_port: "abc"`; xác minh lỗi xuất hiện trước task đầu tiên của role.
4. **Trường hợp sai ngữ nghĩa:** truyền `web_config_port: 70000`; xác minh bước validation kiểu qua nhưng `assert` từ chối.
5. **Trường hợp entry point phụ:** gọi `tasks_from: healthcheck` với và không có `web_config_healthcheck_url` để kiểm tra hợp đồng tương ứng.

Các lệnh hữu ích:

~~~bash
# Xem phiên bản đang sử dụng
ansible --version

# Kiểm tra cú pháp playbook
ansible-playbook -i localhost, playbook.yml --syntax-check

# Chạy thử (task phụ thuộc check mode có thể có giới hạn)
ansible-playbook -i localhost, playbook.yml --check

# Xem mô tả/đầu vào role nếu role nằm trên đường dẫn Ansible tìm được
ansible-doc -t role web_config
~~~

Nếu kết quả không như mong đợi, kiểm tra lần lượt:

- **Không thấy bước validation:** file có nằm đúng `meta/argument_specs.yml`, khóa `argument_specs` và entry point có khớp file task được gọi không; phiên bản ansible-core có hỗ trợ không?
- **`required: true` không báo thiếu:** biến có thể đã được khai báo qua defaults, inventory, play vars hoặc `--extra-vars`; xem lại các nguồn biến đang có hiệu lực.
- **Kiểm tra đúng nhưng task xử lý dữ liệu lỗi:** xem khả năng chuyển kiểu ở bước validation, kiểm tra biến trước lúc dùng, bổ sung `assert` phù hợp.
- **Validation thất bại sau khi sửa metadata:** xác minh vị trí thụt lề của `options` và kiểu YAML thực tế (`list`, `dict`, `bool`); thử một đầu vào đơn giản để cô lập lỗi.
- **Tưởng chỉ gọi entry point phụ nhưng kiểm tra của `main` xuất hiện:** rà soát cách include/import role, `tasks_from` và các role phụ thuộc/được gọi thêm trong luồng thực thi.

## 10. Tình huống áp dụng

Một nhóm DevOps duy trì role `company_nginx` dùng chung cho môi trường development, staging và production. Nhóm quy định biến `company_nginx_listen_port` phải là số nguyên, `company_nginx_sites` là danh sách dictionary với các khóa `server_name` và `root`, còn `company_nginx_service_enabled` là boolean.

Trước khi có hợp đồng, một inventory production vô tình truyền `company_nginx_sites` dưới dạng chuỗi và role chỉ hỏng ở task dựng template trên một nhóm host. Sau khi định nghĩa `argument_specs`, lỗi hình dạng dữ liệu được phát hiện ngay khi role bắt đầu. Nhóm bổ sung `assert` để cấm cổng ngoài dải hợp lệ, kiểm tra quyền truy cập các đường dẫn cấu hình ở task riêng và dùng `--check --diff` trong pipeline. Kết quả là quá trình triển khai có điểm kiểm tra rõ ràng, thông báo lỗi cụ thể hơn và dễ tái sử dụng role giữa các môi trường.

Khi áp dụng cách làm này, đừng chỉ viết metadata cho đủ: hãy coi `argument_specs` là **API công khai của role**. Mỗi biến công khai cần tên dễ hiểu, mô tả chính xác, kiểu phù hợp, yêu cầu bắt buộc hợp lý và kiểm thử khi thay đổi.

## 11. Tự luyện tập

1. Mở rộng role `web_config` với biến `web_config_allowed_hosts` dạng danh sách chuỗi, mặc định rỗng. Khai báo đúng ở cả `argument_specs.yml` và `defaults/main.yml`.
2. Thêm biến `web_config_timeout` kiểu số nguyên và viết `assert` kiểm tra giá trị lớn hơn 0. Thử lần lượt `5`, `0` và `"abc"` để xác định lỗi thuộc lớp nào.
3. Tạo `tasks/healthcheck.yml` và entry point `healthcheck` riêng; dùng `include_role` với `tasks_from` để kiểm tra hợp đồng.
4. Tạo một biến trùng tên trong `group_vars` hoặc inventory rồi quan sát tác động của ưu tiên/phạm vi biến lên `required: true`; sau đó đổi sang tên có tiền tố role.
5. Viết một playbook thử nghiệm chạy qua `--syntax-check` và `--check`; ghi lại điều gì được kiểm tra ở từng bước và điều gì cần thêm `assert`.

**Ghi nhớ:** `argument_specs` giúp role nói rõ «tôi chấp nhận đầu vào nào» và dừng sớm khi đầu vào không đáp ứng hợp đồng. `defaults` cung cấp giá trị mặc định lúc chạy; `assert` bảo vệ các điều kiện nghiệp vụ; quy trình kiểm thử giữ cho role an toàn và nhất quán khi áp dụng trên nhiều máy.
