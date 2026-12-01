# Viết README, ví dụ sử dụng và cam kết tương thích của role

Một **Ansible role** có thể tự động cài gói, đưa tệp cấu hình vào đúng vị trí, quản lý dịch vụ và áp dụng cùng một cấu hình lên nhiều máy. Nhưng nếu người dùng role không biết cần truyền biến gì, chạy trên hệ điều hành nào, phải cấp quyền gì và phiên bản nào tương thích, role đó rất khó tái sử dụng an toàn. Vì vậy, mỗi role cần có **README** giải thích giao diện sử dụng và một **cam kết tương thích** dựa trên bằng chứng kiểm thử.

Bài học thuộc chương **Roles** của học phần tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung kết nối việc viết tài liệu role với inventory, playbook, module, biến Jinja2, collections, Ansible Vault, kiểm tra thay đổi và vận hành nhiều máy nhất quán.

## 1. README là hợp đồng sử dụng của role

README cần trả lời những câu hỏi mà một người khác phải biết **trước khi gọi role**:

| Người dùng cần biết | README nên trả lời |
| --- | --- |
| Role làm gì? | Tài nguyên được tạo/sửa; trạng thái cuối mong đợi; những gì nằm ngoài phạm vi. |
| Chạy ở đâu? | Hệ điều hành, phiên bản Ansible, Python, kiến trúc hoặc nền tảng được hỗ trợ. |
| Cần chuẩn bị gì? | Inventory, kết nối SSH/WinRM phù hợp, quyền **become**, package manager, mạng, secrets. |
| Cài và gọi thế nào? | Cách cài role/collection, cấu trúc thư mục, playbook tối thiểu chạy được. |
| Điều chỉnh bằng gì? | Biến công khai, kiểu dữ liệu, mặc định, giá trị hợp lệ, tác dụng và ví dụ. |
| Role phụ thuộc vào gì? | Roles/collections khác, module, gói hoặc dịch vụ cần tồn tại. |
| Khi chạy xảy ra điều gì? | Handler, restart/reload, tác động lên file, tag, idempotency, check mode, diff. |
| Phiên bản có ổn định không? | Chính sách đổi tên biến, nâng cấp, tương thích ngược, phiên bản đã kiểm thử. |
| Khi lỗi xử lý ra sao? | Cách xác minh, log an toàn, giới hạn đã biết và cách quay lại trạng thái trước. |

README nên được đặt ngay tại thư mục gốc của role, để người dùng đọc được khi role được phân phối qua Git, Ansible Galaxy hoặc nằm trong một collection. README không thay thế code, nhưng là tài liệu tham chiếu cho **giao diện công khai**: người dùng không phải đọc toàn bộ **tasks/main.yml**, **handlers/main.yml** và **defaults/main.yml** để đoán cách sử dụng.

### Cấu trúc tài liệu đề xuất

Một README dễ duy trì thường có thứ tự:

1. **Tên, mục đích, phạm vi** và hành vi của role.
2. **Yêu cầu và tương thích**: hệ điều hành, phiên bản, đặc quyền, kết nối và dependency.
3. **Biến đầu vào**: bảng biến có mặc định, kiểu và giới hạn.
4. **Ví dụ tối thiểu**: inventory, playbook và cách thực thi.
5. **Ví dụ thực tế**: ghi đè biến từ inventory, dùng Vault hoặc kết hợp nhiều role.
6. **Hành vi vận hành**: thay đổi tệp, dịch vụ, handlers, check mode, idempotency, tags.
7. **Kiểm chứng, thay đổi phiên bản và khắc phục sự cố**.
8. **License, tác giả/bảo trì và nơi báo lỗi** nếu phù hợp.

Có thể thêm **CHANGELOG.md**, tài liệu thiết kế và hướng dẫn đóng góp, nhưng README vẫn cần đầy đủ để người sử dụng thực hiện một lượt chạy cơ bản mà không phải tìm nhiều tệp.

## 2. Ví dụ xuyên suốt: role cấu hình máy chủ web

Giả sử nhóm vận hành tạo role **web_server** để cài **nginx** trên Ubuntu, quản lý cấu hình virtual host mặc định và bảo đảm dịch vụ đang chạy. Đây là **role minh họa**, không phải role đã được cài sẵn hoặc đã được kiểm thử trong môi trường hiện tại.

Cây thư mục điển hình:

~~~text
roles/
└── web_server/
    ├── README.md
    ├── defaults/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── meta/
    │   ├── main.yml
    │   └── argument_specs.yml
    ├── tasks/
    │   └── main.yml
    ├── templates/
    │   └── site.conf.j2
    └── tests/
        └── ...
~~~

Trong role này:

- **tasks/main.yml** cài nginx, triển khai tệp cấu hình từ Jinja2 template, bật và khởi động dịch vụ.
- **defaults/main.yml** chứa các mặc định người dùng có thể ghi đè.
- **handlers/main.yml** định nghĩa hành động reload khi cấu hình thay đổi.
- **meta/main.yml** khai báo metadata và phụ thuộc role.
- **meta/argument_specs.yml** mô tả giao diện và có thể kích hoạt kiểm tra kiểu, tham số bắt buộc khi role được gọi trên phiên bản Ansible hỗ trợ.
- **README.md** nói rõ những đầu vào, tác động và phiên bản được hỗ trợ.

Trong ví dụ, giao diện công khai gồm hai biến: **web_server_port** (cổng TCP, mặc định 8080) và **web_server_server_name** (tên máy chủ cho Nginx, mặc định dấu gạch dưới). Task triển khai template đến **/etc/nginx/sites-available/default**, nên README phải chỉ rõ file này có thể bị ghi đè. Đây là tác động cần biết trước khi đưa role vào hạ tầng đang hoạt động.

## 3. Viết một README mẫu có thể tái sử dụng

Bên dưới là **README mẫu dành cho role giả định web_server**. Nhóm phát triển cần điều chỉnh các đường dẫn, giá trị, quyền và phiên bản để khớp với code thật. Những trường liên quan đến **kết quả CI** chỉ được chuyển thành tuyên bố “đã kiểm thử” sau khi có kết quả kiểm thử tương ứng.

~~~~markdown
# web_server

Cài đặt và cấu hình Nginx cho một website tĩnh trên Ubuntu.
Role quản lý gói nginx, cấu hình virtual host mặc định và trạng thái
dịch vụ nginx. Role không triển khai mã ứng dụng hoặc cấp TLS certificate.

## Yêu cầu

- Managed nodes: Ubuntu 22.04 hoặc 24.04 (các nền tảng mục tiêu).
- Control node: ansible-core và phiên bản Python phù hợp với ma trận
  tương thích đã được xác minh của role.
- Kết nối SSH đến các host từ inventory.
- Quyền become (sudo) để cài gói, ghi /etc/nginx và quản lý dịch vụ.
- Nguồn APT được cấu hình và host có thể tải gói nginx.

## Biến công khai

| Biến | Kiểu | Mặc định | Ý nghĩa |
| --- | --- | --- | --- |
| web_server_port | int | 8080 | Cổng Nginx lắng nghe, từ 1 đến 65535. |
| web_server_server_name | str | "_" | Giá trị server_name trong cấu hình Nginx. |

Đặt mặc định thực trong defaults/main.yml. Ghi đè tại
group_vars/host_vars, play vars hoặc khi gọi role theo nhu cầu.
Không đặt thông tin nhạy cảm trong README hoặc defaults.

## Ví dụ tối thiểu

Inventory (inventory.ini):

~~~ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
~~~

Playbook (site.yml):

~~~yaml
---
- name: Cấu hình các máy chủ web
  hosts: web
  become: true
  gather_facts: true

  roles:
    - role: web_server
      vars:
        web_server_port: 8080
        web_server_server_name: app.example.internal
~~~

Chạy kiểm tra và áp dụng:

~~~bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
ansible-playbook -i inventory.ini site.yml --limit web01
~~~

Địa chỉ 192.0.2.10 chỉ để minh họa; thay bằng host thật.
Chạy playbook ở thư mục cha chứa roles/web_server/ hoặc cấu hình
roles_path phù hợp.

## Tác động và giới hạn

- Cài gói nginx qua APT nếu chưa tồn tại.
- Quản lý /etc/nginx/sites-available/default.
- Bật và khởi động dịch vụ nginx.
- Khi template thay đổi, thông báo handler reload nginx.
- Các thao tác chỉ chạy khi host khớp inventory và điều kiện áp dụng.
- Không bảo đảm giữ nguyên chỉnh sửa thủ công trên tệp được quản lý.

## Tương thích đã kiểm chứng

Điền bảng các tổ hợp ansible-core, OS và Python đã vượt qua CI/integration
test; đính kèm phiên bản role, ngày chạy và liên kết bằng chứng.
Không tuyên bố hỗ trợ các tổ hợp chưa được kiểm thử.

## Nâng cấp, bảo mật và hỗ trợ

- Xem CHANGELOG trước khi đổi phiên bản role.
- Cố định phiên bản role/collection trong môi trường production.
- Dùng Ansible Vault hoặc bộ quản lý bí mật phù hợp cho secrets.
- Báo lỗi kèm phiên bản role, ansible-core, OS, lệnh chạy đã ẩn secrets,
  và các bước tái hiện.
~~~~

Một README công khai tốt không nên để câu “hỗ trợ mọi phiên bản Ubuntu/Ansible” nếu nhóm vận hành chỉ kiểm thử vài tổ hợp. Đặt mục tiêu **rõ phạm vi, minh bạch về bằng chứng, dễ lặp lại**.

## 4. Biến đầu vào: tài liệu phải khớp với defaults và argument specs

Các biến mà role cho phép người dùng thay đổi là một phần của API. Dùng tiền tố theo tên role giúp tránh va chạm khi một playbook nạp nhiều role:

~~~yaml
# roles/web_server/defaults/main.yml
---
web_server_port: 8080
web_server_server_name: "_"
~~~

Trong README, với mỗi biến nên ghi:

| Thuộc tính | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Tên | **web_server_port** | Người dùng biết biến cần truyền chính xác. |
| Kiểu | **int** | Tránh truyền nhầm string/list vào template hoặc module. |
| Mặc định | **8080** | Biết hành vi nếu không ghi đè. |
| Giá trị hợp lệ | **1–65535** | Biết giới hạn để kiểm soát đầu vào. |
| Tác động | Tạo hoặc đổi dòng **listen** của Nginx | Biết thay đổi có thể ảnh hưởng truy cập dịch vụ. |
| Bí mật? | Không | Tránh nhầm lẫn với biến cần mã hóa bằng Vault. |
| Quan hệ phụ thuộc | Cổng phải được cho phép trong firewall | Tách rõ trách nhiệm role và môi trường. |

**defaults/main.yml** có độ ưu tiên thấp, do đó thuận tiện để người dùng ghi đè từ inventory hoặc playbook. Ngược lại, các giá trị trong **vars/main.yml** thường khó ghi đè hơn; nên hạn chế đặt đầu vào công khai ở đó. Luôn kiểm tra quy tắc precedence thực tế của Ansible khi có nhiều nguồn biến, nhất là **extra vars**.

Có thể tạo **meta/argument_specs.yml** để mô tả và kiểm tra đầu vào của role:

~~~yaml
---
argument_specs:
  main:
    short_description: Cài và cấu hình Nginx
    description:
      - Quản lý Nginx trên các Ubuntu đã được kiểm thử.
    options:
      web_server_port:
        type: int
        required: false
        default: 8080
        description:
          - Cổng Nginx lắng nghe.
      web_server_server_name:
        type: str
        required: false
        default: "_"
        description:
          - Giá trị server_name của Nginx.
~~~

Ansible hỗ trợ **role argument specification** có thể tự động chạy bước xác thực khi gọi role. Tuy nhiên, **default** trong argument specs dùng để mô tả giao diện; **giá trị mặc định vận hành** vẫn cần được khai báo trong **defaults/main.yml**. Argument specs giúp phát hiện thiếu biến hoặc sai kiểu, nhưng **không tự kiểm tra toàn bộ ràng buộc nghiệp vụ**: để bảo vệ miền giá trị cổng, role có thể dùng một task **ansible.builtin.assert**:

~~~yaml
- name: Kiểm tra cổng web_server_port
  ansible.builtin.assert:
    that:
      - web_server_port | int >= 1
      - web_server_port | int <= 65535
    fail_msg: web_server_port phải từ 1 đến 65535.
~~~

Trong triển khai nghiêm ngặt, cần kết hợp xác thực kiểu và giá trị; chuyển kiểu bằng **| int** có thể che giấu đầu vào không hợp lệ nếu không kiểm soát. Những giới hạn như cổng hợp lệ, format tên miền, biến bắt buộc hoặc loại hệ điều hành phải được ghi cùng ở README và trong logic kiểm tra của role.

## 5. Ví dụ sử dụng cần chạy được và chỉ ra phạm vi

### 5.1. Ví dụ tối thiểu với role local

Nếu role nằm tại **roles/web_server/** trong project, có thể dùng:

~~~yaml
# site.yml
---
- name: Thiết lập dịch vụ web
  hosts: web
  become: true
  roles:
    - role: web_server
~~~

Thay giá trị mặc định bằng inventory group vars:

~~~yaml
# group_vars/web.yml
---
web_server_port: 8080
web_server_server_name: "site.internal"
~~~

Inventory minh họa:

~~~ini
# inventory.ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy
~~~

Hai địa chỉ IP trong dải **192.0.2.0/24** chỉ dành cho tài liệu. Phải thay bằng địa chỉ và thông tin kết nối thực tế.

~~~bash
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
ansible-playbook -i inventory.ini site.yml --limit web01
ansible-playbook -i inventory.ini site.yml --limit web
~~~

Trình tự thể hiện đúng mục đích của các bước: xem host đích, kiểm tra cú pháp, mô phỏng cho một máy rồi mới mở rộng. **--check** và **--diff** phụ thuộc khả năng hỗ trợ của từng module; chúng không thay thế việc kiểm tra trên môi trường thử nghiệm. Lệnh áp dụng thật nên đi kèm quy trình rollback hoặc phương án phục hồi khi role thay đổi cấu hình dịch vụ.

### 5.2. Ví dụ với role trong collection

Role nằm trong collection có thể được gọi bằng tên đủ phần, ví dụ **example.platform.web_server**:

~~~yaml
---
- name: Chuẩn hóa cấu hình web
  hosts: web
  become: true
  roles:
    - role: example.platform.web_server
      vars:
        web_server_port: 8080
~~~

Nếu dùng collection từ bên ngoài, tài liệu cần nêu chính xác collection phải cài, phiên bản đã thử nghiệm và nguồn phân phối. Tên **example.platform.web_server** chỉ là tên minh họa; không ngụ ý collection đó tồn tại. Nên dùng **FQCN** cho module và role trong collection khi có thể, nhằm tránh nhập nhằng tên và giúp người đọc nhận diện dependency.

### 5.3. Ví dụ với biến bí mật

Nếu role thực tế hỗ trợ credential, token hoặc password, README chỉ được hiển thị **tên biến và cách truyền**. Không chép giá trị thật vào ví dụ, nhật ký hay Git:

~~~yaml
# site.yml
---
- name: Cấu hình ứng dụng
  hosts: app
  become: true
  vars_files:
    - vault.yml
  roles:
    - role: app_server
~~~

~~~bash
ansible-vault encrypt vault.yml
ansible-playbook -i inventory.ini site.yml --ask-vault-pass
~~~

Ví dụ này dùng role **app_server** giả định có biến bí mật riêng; không hàm ý role **web_server** ở trên cần password. Người viết README phải nêu rõ biến nào là secrets và thiết lập **no_log: true** ở các task xử lý giá trị nhạy cảm nếu cần, đồng thời xem xét nguy cơ lộ thông tin qua **--diff**, thông báo lỗi và output.

## 6. Khai báo phụ thuộc và metadata role

README phải phân biệt ít nhất ba lớp phụ thuộc:

1. **Phụ thuộc hệ thống:** package manager, systemd, gói nginx, quyền sudo và kết nối tới máy đích.
2. **Phụ thuộc Ansible:** phiên bản **ansible-core**, collection chứa module/plugin, role khác nếu có.
3. **Phụ thuộc dữ liệu:** host vars, facts, tệp template, certificate hoặc secrets từ Vault.

Tệp **meta/main.yml** có thể cung cấp metadata dùng trong hệ sinh thái Ansible Galaxy:

~~~yaml
---
galaxy_info:
  author: Infrastructure Team
  description: Configure Nginx for supported Ubuntu servers
  license: MIT
  min_ansible_version: "2.19"
  platforms:
    - name: Ubuntu
      versions:
        - jammy
        - noble

dependencies: []
~~~

Đây là **minh họa metadata**. Hệ thống phải kiểm thử role thực tế trước khi công bố rằng nó tương thích **ansible-core 2.19** hoặc hai bản Ubuntu tương ứng. Trường **min_ansible_version** và danh sách **platforms** là thông tin khai báo, **không thay cho kiểm thử** hoặc bảo đảm Ansible tự từ chối mọi môi trường ngoài phạm vi. Nếu role thật có role dependencies, khai báo đúng tại **dependencies** và ghi rõ kỳ vọng của chúng trong README.

Đối với role phân phối từ Git hoặc Galaxy, project có thể cố định phiên bản qua **requirements.yml**. Ví dụ một role được phát hành từ repository Git:

~~~yaml
# requirements.yml
---
roles:
  - name: web_server
    src: git+https://git.example.net/infra/ansible-role-web-server.git
    version: v1.4.2
~~~

~~~bash
ansible-galaxy role install -r requirements.yml -p roles
~~~

Đường dẫn Git và tag **v1.4.2** chỉ là minh họa. Chỉ sử dụng một tag, commit hoặc phiên bản thực tồn tại. Đối với **collections**, sử dụng cơ chế cài collection và khai báo phiên bản tương ứng; không giả định rằng cài một role sẽ tự giải quyết toàn bộ collection dependencies. README của role nên chỉ người dùng tới tệp requirements của project khi cần tái hiện môi trường.

## 7. Định nghĩa “tương thích” thành cam kết kiểm chứng được

Câu “role tương thích với Ansible” quá rộng. Một tuyên bố hữu ích phải xác định ít nhất:

- **Phiên bản role:** bản phát hành hoặc commit nào.
- **Control node:** dải phiên bản **ansible-core**, Python và các plugin/collections cần thiết.
- **Managed node:** hệ điều hành và phiên bản, kiến trúc khi có ảnh hưởng, Python/interpreter hoặc phương thức kết nối.
- **Hành vi cam kết:** cài mới, chạy lại không thay đổi ngoài dự kiến, nâng cấp, xử lý trạng thái hiện có, check/diff, handler.
- **Bằng chứng:** CI job, log integration test hoặc kết quả chạy trên môi trường staging.
- **Giới hạn:** nền tảng chưa thử, chế độ không hỗ trợ, rủi ro đã biết.

Ví dụ một **bảng ma trận cần kiểm thử** cho role web_server giả định:

| ansible-core | Managed node | Kiểu kiểm thử dự kiến | Trạng thái tài liệu |
| --- | --- | --- | --- |
| 2.19 | Ubuntu 22.04 | Syntax, lint, apply, idempotency, verify service | Chỉ công bố hỗ trợ khi tất cả PASS |
| 2.19 | Ubuntu 24.04 | Syntax, lint, apply, idempotency, verify service | Chỉ công bố hỗ trợ khi tất cả PASS |
| 2.20 | Ubuntu 24.04 | Syntax, lint, apply, idempotency, verify service | Chỉ công bố hỗ trợ khi tất cả PASS |
| Phiên bản khác | Chưa xác định | Chưa có bằng chứng | Không cam kết |

**Các dòng trên là kế hoạch minh họa, không phải kết quả test đã chạy.** Khi chuyển thành README thực tế, thay mỗi trạng thái bằng kết quả kèm ngày, ID pipeline và phiên bản role. Nếu Ansible hoặc một hệ điều hành đã hết thời hạn hỗ trợ của nhà cung cấp, ghi rõ điều đó và cân nhắc gỡ khỏi ma trận; “role vẫn chạy” không đồng nghĩa nhà cung cấp còn phát hành bản vá bảo mật.

### 7.1. Đơn vị kiểm thử nên bao gồm những gì?

| Loại kiểm thử | Điều cần xác minh |
| --- | --- |
| Static check | YAML hợp lệ, **ansible-playbook --syntax-check**, **ansible-lint** theo quy tắc project. |
| Cài đặt lần đầu | Role tạo đúng cấu hình và dịch vụ có trạng thái dự kiến. |
| Idempotency | Chạy lặp lại trên môi trường không đổi; lần hai không báo thay đổi không cần thiết. |
| Check mode | Thông báo dự kiến thay đổi trong phạm vi các module hỗ trợ; không phụ thuộc sai vào thay đổi chưa áp dụng. |
| Diff mode | Chênh lệch cấu hình hữu ích, không lộ secrets. |
| Handler | Reload/restart chỉ xảy ra khi cần; không làm ngắt dịch vụ ngoài kỳ vọng. |
| Nâng cấp | Có thể nâng từ bản role trước lên bản mới với biến/config đang sử dụng. |
| Nhiều host | Role hoạt động trên từng host thuộc inventory; không tạo sai khác khó dự đoán. |
| Trường hợp lỗi | Thiếu quyền, package unavailable, biến sai kiểu, Nginx config không hợp lệ. |

**Molecule**, container, VM hoặc pipeline CI có thể giúp thử nhiều tổ hợp, nhưng công cụ nào được dùng cần phù hợp với loại thao tác. Role quản lý systemd/nginx chẳng hạn có thể cần VM hoặc container được cấu hình phù hợp; một container tối giản không có service manager sẽ không kiểm chứng được hành vi vận hành thực tế.

Khi hứa hỗ trợ check mode, phải phân biệt **role cung cấp thông tin xem trước hữu ích** và **role bảo đảm mô phỏng mọi tác dụng phụ**. Một số module, command hoặc task phụ thuộc trạng thái mới có thể hoạt động khác khi **--check**. Bản cam kết nên chỉ rõ phần nào được kiểm chứng.

### 7.2. Tương thích ngược của biến và hành vi

Đối với role đang được nhiều playbook gọi, thay đổi giao diện có thể gây lỗi dù task vẫn chạy:

| Thay đổi | Tác động đến người dùng | Cách xử lý |
| --- | --- | --- |
| Đổi tên **web_server_port** | Playbook cũ truyền biến không còn tác dụng | Cung cấp giai đoạn chuyển tiếp, cảnh báo deprecated và hướng dẫn migration. |
| Đổi cổng mặc định từ 8080 sang 80 | Triển khai cũ đổi hành vi dù không sửa playbook | Coi là thay đổi quan trọng; nâng phiên bản và ghi rõ. |
| Thay đường dẫn tệp cấu hình được role quản lý | Có thể ảnh hưởng tệp thủ công hoặc role khác | Ghi tác động, kiểm thử upgrade, cung cấp rollback. |
| Bỏ hỗ trợ Ubuntu 22.04 | Một nhóm host không còn trong phạm vi | Thông báo trước, cập nhật ma trận và kế hoạch thay thế. |
| Thay handler từ reload sang restart | Có thể làm gián đoạn kết nối | Nêu rõ ở CHANGELOG và đánh giá tác động production. |

Nếu project áp dụng **Semantic Versioning**, có thể quy ước tăng **MAJOR** khi phá tương thích, **MINOR** cho tính năng tương thích ngược và **PATCH** cho sửa lỗi tương thích. Tuy nhiên, điều quan trọng nhất là định nghĩa chính sách rõ ràng và tuân thủ nó; không phải mọi role công khai đều tự động bảo đảm SemVer. Nên gắn version/tag và phát hành changelog tương ứng với thay đổi đã được duyệt.

## 8. Viết ví dụ như một bài kiểm tra tài liệu

Một ví dụ tốt phải cho người đọc tái hiện được trên môi trường mục tiêu:

1. **Khởi tạo rõ điều kiện:** inventory có group phù hợp, đường dẫn role, biến và quyền **become**.
2. **Dùng tên có thật trong role:** nếu README ghi **web_server_port** thì **defaults/main.yml**, argument specs và template phải đọc chính biến đó.
3. **Chỉ phụ thuộc vào những gì đã nói:** nếu task cần Python trên target, package repository, collection hoặc Vault, phải ghi yêu cầu.
4. **Trình bày cách kiểm tra trước khi chạy:** **--list-hosts**, **--syntax-check**, **--check**, **--diff** khi phù hợp.
5. **Trình bày cách xác minh:** kiểm tra Nginx đã chạy, cấu hình đúng và cổng mong đợi có thể phục vụ truy cập.
6. **Không nhầm lẫn “chạy thành công” với “đúng hành vi”:** một lượt playbook trả về exit code 0 chưa chứng minh dịch vụ đáp ứng yêu cầu hoặc ứng dụng có thể kết nối.

Ví dụ bước hậu kiểm trên Ubuntu:

~~~bash
# Thực hiện trên host được quản lý bằng kết nối phù hợp
sudo nginx -t
sudo systemctl is-active nginx
sudo ss -ltn
~~~

**nginx -t** kiểm tra cú pháp cấu hình; **systemctl is-active nginx** kiểm tra dịch vụ đang active; **ss -ltn** hiển thị socket TCP lắng nghe. Cần đối chiếu với cổng đã cấu hình và chính sách firewall. Nếu muốn kiểm tra thực sự từ máy khách, bổ sung lệnh HTTP phù hợp, không suy ra khả năng truy cập bên ngoài chỉ từ trạng thái service.

Nếu README đề xuất chạy **--tags config** hoặc **--skip-tags deploy**, hãy bảo đảm role thật sự có định nghĩa tag tương ứng. Tag không làm tự động chạy các bước phụ thuộc; khi dùng **include_tasks/include_role** động còn phải xử lý đúng sự kế thừa tag. Chỉ tài liệu hóa những tag ổn định mà người dùng được phép dựa vào.

## 9. Giữ README và role đồng bộ qua vòng đời phát triển

Một luồng thay đổi role có thể được tổ chức như sau:

~~~mermaid
flowchart TD
  A[Đổi task, biến hoặc dependency] --> B[Cập nhật defaults, argument_specs và README]
  B --> C[Kiểm tra ví dụ và cú pháp]
  C --> D[Chạy integration test trên ma trận mục tiêu]
  D --> E{Tất cả điều kiện cam kết đạt?}
  E -- Chưa --> F[Sửa code hoặc thu hẹp cam kết]
  F --> C
  E -- Đạt --> G[Cập nhật CHANGELOG và version]
  G --> H[Phát hành với bằng chứng kiểm thử]
~~~

Quy trình không bắt buộc dùng một hệ CI cụ thể; điểm cốt lõi là **code, ví dụ, bảng tương thích và version** được đánh giá cùng một thay đổi.

Có thể kiểm soát sai lệch tài liệu bằng một checklist review:

- Tên biến trong README có khớp **defaults/main.yml** và **meta/argument_specs.yml** không?
- Ví dụ playbook có được kiểm thử với cùng phiên bản role trong PR không?
- **meta/main.yml**, requirements và ma trận hỗ trợ có phản ánh đúng module/collection thực dùng không?
- Tác động đến host, file, handler, firewall và quyền có được mô tả chính xác không?
- Có thay đổi phá tương thích hoặc deprecation phải ghi ở CHANGELOG không?
- Tuyên bố “đã kiểm thử” có liên kết tới run tương ứng không?
- Có lộ password, token, private key hoặc diff nhạy cảm trong ví dụ/CI log không?

README viết rõ **điều gì được bảo đảm** và **điều gì chưa được kiểm thử** giúp người sử dụng đánh giá đúng rủi ro khi tái sử dụng role trên hàng chục hay hàng trăm máy.

## 10. Các lỗi phổ biến và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| README chỉ có tên role, không có playbook | Người dùng phải tự đoán cách gọi | Thêm inventory/playbook tối thiểu và lệnh chạy cụ thể. |
| Dùng biến trong ví dụ nhưng không định nghĩa trong defaults | Ví dụ lỗi hoặc hành vi khó dự đoán | Đồng bộ tên biến; tài liệu hóa biến bắt buộc. |
| Ghi “hỗ trợ mọi phiên bản” | Người dùng hiểu nhầm phạm vi | Công bố đúng tổ hợp được kiểm chứng và giới hạn chưa thử. |
| Dùng mẫu role local để giải thích collection role mà không nói khác biệt | Lỗi đường dẫn hoặc tên gọi | Cho ví dụ **role: web_server** và **role: namespace.collection.role** riêng. |
| Quên dependency và quyền **become** | Chạy lỗi giữa chừng | Ghi version/collections, package manager, kết nối và đặc quyền. |
| Đưa secrets thật vào README | Rò rỉ dữ liệu | Dùng placeholder, Vault và biện pháp che log phù hợp. |
| Tuyên bố hỗ trợ **--check/--diff** khi role có command gây side effect | Mô phỏng sai hoặc làm thay đổi thật | Kiểm thử theo module và ghi rõ giới hạn. |
| Không ghi file sẽ bị quản lý/ghi đè | Người dùng vô tình mất chỉnh sửa thủ công | Công bố đường dẫn, phạm vi ghi và hướng dẫn sao lưu hoặc di chuyển cấu hình. |
| Không cập nhật README khi đổi tên biến | Playbook cũ gãy sau nâng cấp | Xem tài liệu là một phần bắt buộc của PR và release. |

## 11. Bài tập thực hành

**Bài 1 – Đọc giao diện role.** Với role **web_server** ở ví dụ, hãy xác định các thông tin cần bổ sung trước khi triển khai thật: địa chỉ host thực, quyền SSH/sudo, policy mạng, phiên bản ansible-core và kết quả CI. Giải thích vì sao mỗi thông tin ảnh hưởng đến khả năng chạy lại được.

**Bài 2 – Tài liệu hóa biến.** Thêm biến **web_server_document_root** có mặc định **/var/www/html**. Cập nhật bảng biến, **defaults/main.yml**, mô tả trong argument specs, template Jinja2 và ví dụ playbook. Xác định các giới hạn hợp lệ và rủi ro khi người dùng cung cấp đường dẫn tùy ý.

**Bài 3 – Ma trận tương thích.** Lập ma trận cho hai phiên bản Ubuntu và hai phiên bản ansible-core mà tổ chức của bạn thực sự đang dùng. Đề xuất các test tối thiểu và cách ghi nhận CI run. Phân biệt **“đã kiểm thử và đạt”**, **“chưa thử”** và **“không hỗ trợ”**.

**Bài 4 – Thay đổi phá tương thích.** Role bản mới đổi **web_server_port** thành **nginx_listen_port**. Viết hướng dẫn migration giữ được playbook cũ trong một giai đoạn chuyển tiếp. Cho biết nên cập nhật README, CHANGELOG, defaults và argument specs như thế nào.

**Bài 5 – Review trước khi publish.** Một README ghi “không restart dịch vụ”, nhưng **handlers/main.yml** dùng **state: restarted** khi template đổi. Hãy chỉ ra mâu thuẫn, cách kiểm tra tác động và bước cần thực hiện trước khi phát hành.

## 12. Kết luận vận hành

Khi tái sử dụng role Ansible, hãy xem **README là hợp đồng kỹ thuật**: cách gọi role, biến nào được phép thay đổi, tài nguyên nào sẽ bị quản lý, dependency nào phải chuẩn bị và môi trường nào đã được xác minh. Ví dụ cần đủ dữ liệu để chạy lại được, trong khi cam kết tương thích phải dựa trên ma trận kiểm thử, phiên bản và bằng chứng cụ thể.

Một role có thể đúng về YAML nhưng vẫn khó vận hành nếu giao diện không được tài liệu hóa; ngược lại, một README đẹp cũng không tạo ra bảo đảm khi code, CI và metadata không đồng bộ. Duy trì cả ba cùng nhau giúp tổ chức role và collections dùng lại được qua nhiều playbook, inventory và nhóm máy, đồng thời hỗ trợ thay đổi cấu hình có kiểm soát.
