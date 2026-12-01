# Sử dụng assert và fail cho điều kiện tiên quyết trong Ansible

## 1. Vì sao cần kiểm tra điều kiện tiên quyết?

Một playbook Ansible thường thực hiện nhiều bước liên tiếp: kiểm tra hệ điều hành, chuẩn bị thư mục, tạo cấu hình, cài gói, khởi động dịch vụ và xác minh kết quả. Những bước sau chỉ đúng khi điều kiện của bước trước đã được đáp ứng.

Ví dụ, role triển khai ứng dụng có thể yêu cầu:
- Máy đích thuộc một họ hệ điều hành được hỗ trợ.
- Phiên bản hệ điều hành nằm trong phạm vi đã kiểm thử.
- Biến tên gói, phiên bản, cổng và đường dẫn đã được khai báo.
- Thư mục triển khai có thể truy cập và tài khoản thực thi có quyền phù hợp.
- Dịch vụ phụ thuộc đã sẵn sàng trước khi cấu hình ứng dụng.

Nếu playbook bỏ qua các điều kiện này, lỗi có thể chỉ xuất hiện ở một task xa hơn, như lỗi package manager, lỗi template hoặc dịch vụ không khởi động. Thông báo khi đó thường khó chỉ ra nguyên nhân đầu tiên.

Ansible cung cấp hai module hữu ích để kiểm soát điều kiện:

- **`ansible.builtin.assert`**: kiểm tra một hoặc nhiều biểu thức. Nếu điều kiện không đúng, task thất bại với thông báo do người viết xác định.
- **`ansible.builtin.fail`**: chủ động kết thúc task bằng trạng thái thất bại khi nhánh logic hiện tại không được phép tiếp tục.

`assert` phù hợp khi bạn muốn diễn đạt “các điều kiện sau phải đúng”. `fail` phù hợp khi bạn đã xác định một tình huống cụ thể cần dừng ngay. Cả hai giúp playbook thất bại sớm, rõ nguyên nhân và tránh tiếp tục các thay đổi không phù hợp.

## 2. Cú pháp và hành vi của assert

Ví dụ đơn giản:

~~~yaml
- name: Xác nhận hệ điều hành thuộc phạm vi hỗ trợ
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Host {{ inventory_hostname }} dùng họ OS không được hỗ trợ"
    success_msg: "Hệ điều hành của {{ inventory_hostname }} được hỗ trợ"
~~~

Các tham số thường dùng:

| Tham số | Ý nghĩa |
|---|---|
| `that` | Một biểu thức hoặc danh sách biểu thức phải đúng |
| `fail_msg` | Thông báo khi có điều kiện không đạt |
| `success_msg` | Thông báo khi tất cả điều kiện đạt |
| `quiet` | Giảm thông tin hiển thị của task khi phiên bản hỗ trợ tùy chọn này |

Với `that` là danh sách, **mọi điều kiện đều phải đúng**. Nếu một điều kiện sai, task thất bại. Không nên xem danh sách đó như cơ chế thu thập đầy đủ mọi lỗi giống một bộ kiểm định schema chuyên dụng. Hãy viết thông báo tổng hợp đủ rõ và chia thành các assert theo nhóm khi cần chẩn đoán từng loại đầu vào.

~~~yaml
- name: Xác nhận tham số triển khai
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name | length > 0
      - app_port is defined
      - app_port | int >= 1
      - app_port | int <= 65535
    fail_msg: "Thiếu tên ứng dụng hoặc cổng nằm ngoài phạm vi hợp lệ"
~~~

`is defined` kiểm tra biến đã tồn tại; các phép kiểm tra tiếp theo xác minh giá trị có thể dùng được. Cần chú ý rằng ép kiểu bằng filter `int` có thể biến một chuỗi không phải số thành giá trị số mặc định theo quy tắc của filter. Với đầu vào cần xác thực nghiêm ngặt, hãy kiểm tra định dạng trước khi chỉ dựa vào phép ép kiểu.

## 3. fail: chủ động dừng theo nhánh logic

`ansible.builtin.fail` không kiểm tra danh sách điều kiện giống assert. Task này luôn thất bại khi được thực thi; người viết thường kết hợp nó với `when` để chỉ dừng trong trường hợp không được chấp nhận.

~~~yaml
- name: Dừng nếu hệ điều hành không nằm trong phạm vi
  ansible.builtin.fail:
    msg: >-
      Không triển khai trên {{ ansible_facts['distribution'] }}
      {{ ansible_facts['distribution_version'] }}.
      Chỉ hỗ trợ Debian và Ubuntu trong release đã kiểm thử.
  when: ansible_facts['distribution'] not in ['Debian', 'Ubuntu']
~~~

Nếu điều kiện `when` sai, task bị skip; nếu đúng, task fail và play của host đó dừng theo cơ chế lỗi Ansible thông thường.

| Tình huống | Module phù hợp | Lý do |
|---|---|---|
| Nhiều biến bắt buộc phải có | `assert` | Gom điều kiện vào một hợp đồng đầu vào |
| Xác minh cổng nằm trong khoảng hợp lệ | `assert` | Diễn đạt rõ điều kiện đúng |
| Xác minh service phụ thuộc đã sẵn sàng | `assert` hoặc `fail` có điều kiện | Có thể kiểm tra trạng thái rồi báo lý do |
| Một hệ điều hành nằm ngoài phạm vi | `fail` với `when`, hoặc `assert` | Chọn một cách diễn đạt nhất quán |
| Người vận hành chọn sai môi trường production | `fail` có điều kiện | Dừng rõ ràng trước thay đổi |
| Một nhánh logic không được phép tiếp tục | `fail` | Diễn đạt trực tiếp quyết định dừng |

Không nên dùng `fail` như một cách thay thế cho mọi lỗi tự nhiên của module. Nếu task cài gói đã báo lỗi có ích, không cần bọc nó bằng task `fail` chung chung làm mất ngữ cảnh. Hãy kiểm tra điều kiện mà playbook có thể biết trước và để module chuyên trách báo lỗi vận hành thực tế.

## 4. Kiểm tra biến bắt buộc và giá trị hợp lệ

Giả sử role triển khai một dịch vụ web có các biến đầu vào:

~~~yaml
app_name: catalog-api
app_port: 8080
app_user: catalog
app_root: /opt/catalog-api
app_environment: staging
~~~

Có thể kiểm tra trước khi gọi các task thay đổi:

~~~yaml
- name: Kiểm tra biến bắt buộc và kiểu dữ liệu cơ bản
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name is string
      - app_name | length > 0
      - app_port is defined
      - app_port is number
      - app_port >= 1
      - app_port <= 65535
      - app_user is defined
      - app_user is string
      - app_root is defined
      - app_root is string
      - app_root.startswith('/')
      - app_environment in ['dev', 'staging', 'prod']
    fail_msg: >-
      Tham số ứng dụng không hợp lệ. Kiểm tra tên, kiểu dữ liệu,
      cổng, tài khoản, đường dẫn tuyệt đối và môi trường.
~~~

`app_port: 8080` là số; `app_port: "8080"` là chuỗi. Khi hợp đồng yêu cầu số, nên truyền đúng kiểu ngay tại nguồn và tránh chuyển đổi một cách âm thầm.

Có thể chia thành hai bước để thông báo dễ hiểu hơn:

~~~yaml
- name: Kiểm tra biến đã khai báo
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_port is defined
      - app_root is defined
      - app_environment is defined
    fail_msg: "Thiếu một hoặc nhiều biến bắt buộc của ứng dụng"

- name: Kiểm tra giá trị sau khi biến đã tồn tại
  ansible.builtin.assert:
    that:
      - app_name is string
      - app_name | length > 0
      - app_port is number
      - app_port >= 1
      - app_port <= 65535
      - app_root is string
      - app_root.startswith('/')
      - app_environment in ['dev', 'staging', 'prod']
    fail_msg: "Có biến được khai báo nhưng giá trị hoặc kiểu không hợp lệ"
~~~

Tách hai task tránh tham chiếu một biến chưa khai báo trong chính biểu thức kiểm tra giá trị của nó. Đây là cách làm dễ đọc khi playbook có nhiều tham số.

## 5. Kiểm tra danh sách, dictionary và cấu trúc lồng nhau

Khi role nhận một danh sách backend, chỉ kiểm tra biến đã tồn tại là chưa đủ. Cần xác minh đó là danh sách và mỗi phần tử có cấu trúc mà template hoặc task mong đợi.

~~~yaml
backends:
  - name: api-01
    host: 10.20.1.11
    port: 8080
    enabled: true
  - name: api-02
    host: 10.20.1.12
    port: 8081
    enabled: true
~~~

Điều kiện tổng quát:

~~~yaml
- name: Xác nhận danh sách backend
  ansible.builtin.assert:
    that:
      - backends is defined
      - backends is sequence
      - backends is not string
      - backends | length > 0
    fail_msg: "backends phải là danh sách không rỗng"
~~~

Sau đó kiểm tra từng phần tử:

~~~yaml
- name: Xác nhận trường của từng backend
  ansible.builtin.assert:
    that:
      - item is mapping
      - item.name is defined
      - item.host is defined
      - item.port is defined
      - item.enabled is defined
      - item.port is number
      - item.port >= 1
      - item.port <= 65535
      - item.enabled is boolean
    fail_msg: "Backend {{ item.name | default('không có tên') }} có dữ liệu không hợp lệ"
  loop: "{{ backends }}"
~~~

Điều kiện xác minh từng phần tử chạy riêng. Thông báo có thể bổ sung chỉ số vòng lặp hoặc tên backend để xác định bản ghi lỗi.

Nếu cấu trúc sâu hoặc có nhiều loại dữ liệu, việc viết toàn bộ logic trong một biểu thức assert trở nên khó đọc. Có thể dùng JSON Schema ở bước kiểm tra dữ liệu bên ngoài, module kiểm tra chuyên dụng hoặc chia thành các task kiểm tra theo nhóm trường. `assert` phù hợp cho hợp đồng cấu hình vừa phải, không phải một hệ thống xác thực schema tổng quát.

## 6. Kiểm tra hệ điều hành và phiên bản trước khi chọn module

Một playbook quản lý package có thể hỗ trợ Debian/Ubuntu và RHEL, nhưng mỗi họ dùng package manager và repository khác nhau. Hãy thu thập facts trước khi truy cập các biến đó:

~~~yaml
---
- name: Kiểm tra nền tảng
  hosts: managed
  gather_facts: true
  tasks:
    - name: Xác nhận họ hệ điều hành được hỗ trợ
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: >-
          Host {{ inventory_hostname }} có OS family
          {{ ansible_facts['os_family'] | default('unknown') }}
          nằm ngoài phạm vi hỗ trợ.
~~~

Nếu chỉ hỗ trợ một số release, kiểm tra cả distribution và major version. Không nên dùng điều kiện `os_family` đơn lẻ nếu module hoặc repository chỉ tương thích một vài bản cụ thể.

~~~yaml
- name: Xác nhận bản phân phối và phiên bản
  ansible.builtin.assert:
    that:
      - ansible_facts['distribution'] in ['Ubuntu', 'Debian']
      - ansible_facts['distribution_major_version'] | int >= 22
    fail_msg: >-
      Host {{ inventory_hostname }} không nằm trong ma trận
      hệ điều hành đã được kiểm thử.
  when: ansible_facts['os_family'] == 'Debian'
~~~

Đoạn trên là ví dụ minh họa chính sách cho một dự án giả định; ngưỡng phiên bản phải thay bằng ma trận hỗ trợ thực tế. Debian và Ubuntu có chu kỳ phát hành khác nhau, nên không suy rằng cùng một ngưỡng major version có ý nghĩa tương đương cho hai distro.

Khi hỗ trợ nhiều nền tảng, có thể dùng group vars hoặc biến role xác định danh sách distro/release được hỗ trợ, sau đó assert trước khi cài gói hoặc ghi file.

## 7. Kiểm tra tài khoản, thư mục và quyền trước khi thay đổi

Các task tạo tệp cấu hình hoặc triển khai release thường phụ thuộc vào user, group và thư mục đích. Có thể kiểm tra đường dẫn trước khi ghi:

~~~yaml
- name: Bảo vệ đường dẫn triển khai
  ansible.builtin.assert:
    that:
      - app_root is defined
      - app_root is string
      - app_root.startswith('/')
      - app_root not in ['/', '/etc', '/usr', '/var']
    fail_msg: "app_root phải là thư mục ứng dụng riêng, không phải thư mục hệ thống"
~~~

Kiểm tra đường dẫn tồn tại và kiểu đối tượng:

~~~yaml
- name: Quan sát thư mục triển khai hiện có
  ansible.builtin.stat:
    path: "{{ app_root }}"
  register: app_root_stat

- name: Không tiếp tục nếu đường dẫn tồn tại nhưng không phải thư mục
  ansible.builtin.fail:
    msg: "Đường dẫn {{ app_root }} đã tồn tại nhưng không phải thư mục"
  when:
    - app_root_stat.stat.exists
    - not app_root_stat.stat.isdir
~~~

`stat` chỉ quan sát trạng thái; `fail` dừng nếu kết quả không đáp ứng điều kiện. Nếu thư mục chưa có, playbook có thể tạo bằng `ansible.builtin.file` sau khi các điều kiện khác đã đạt.

Đối với user/group, kiểm tra bằng module `ansible.builtin.getent` hoặc quản lý tường minh bằng `ansible.builtin.user` và `ansible.builtin.group`. Không giả định tham số `owner` trong module file tự tạo tài khoản tương ứng.

## 8. Kiểm tra service phụ thuộc và cổng trước khi cấu hình

Ứng dụng có thể yêu cầu cơ sở dữ liệu hoặc dịch vụ nền đã chạy trước khi triển khai. Một pattern phổ biến là lấy service facts rồi assert:

~~~yaml
- name: Thu thập trạng thái service
  ansible.builtin.service_facts:

- name: Yêu cầu PostgreSQL đang hoạt động
  ansible.builtin.assert:
    that:
      - "'postgresql.service' in ansible_facts['services']"
      - ansible_facts['services']['postgresql.service']['state'] == 'running'
    fail_msg: >-
      PostgreSQL chưa chạy trên {{ inventory_hostname }}.
      Hãy kiểm tra service trước khi triển khai ứng dụng.
~~~

Tên service và cấu trúc dữ liệu phải phù hợp distro. Một số hệ thống có tên instance khác, chẳng hạn service gắn số phiên bản. Nếu không chắc tên unit, hãy quan sát `ansible_facts['services']` ở môi trường thử nghiệm trước khi viết điều kiện chặt.

Một kiểu kiểm tra khác là kiểm tra kết nối tới dependency. Ví dụ dùng `ansible.builtin.wait_for` để chờ cổng TCP:

~~~yaml
- name: Chờ PostgreSQL sẵn sàng trên máy đích
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 5432
    state: started
    timeout: 30
~~~

`wait_for` xác minh kết nối ở góc nhìn của host thực thi task. Nếu database ở máy khác, phải đặt host thành địa chỉ mà host hiện tại có thể truy cập. Cổng mở không chứng minh tài khoản database đăng nhập được hoặc schema ứng dụng đã sẵn sàng; cần kiểm tra mức ứng dụng nếu điều kiện đó quan trọng.

## 9. Kết hợp assert/fail với block, rescue và always

Ansible hỗ trợ `block`, `rescue` và `always` để nhóm task và xử lý lỗi:

~~~yaml
- name: Triển khai cấu hình ứng dụng
  block:
    - name: Kiểm tra tham số đầu vào
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_port is defined
          - app_port | int >= 1
          - app_port | int <= 65535
        fail_msg: "Thông tin ứng dụng không hợp lệ"

    - name: Tạo thư mục triển khai
      ansible.builtin.file:
        path: "{{ app_root }}"
        state: directory
        mode: '0750'
      become: true

  rescue:
    - name: Ghi thông tin lỗi
      ansible.builtin.debug:
        msg: "Khối triển khai thất bại trên {{ inventory_hostname }}"

  always:
    - name: Ghi nhận kết thúc khối
      ansible.builtin.debug:
        msg: "Đã xử lý xong khối trên {{ inventory_hostname }}"
~~~

Cần hiểu rõ semantics:

- `block` nhóm các task được thực thi theo thứ tự.
- `rescue` chạy khi một task trong block thất bại theo điều kiện xử lý lỗi của Ansible.
- `always` chạy sau block, kể cả khi có lỗi thông thường cần xử lý.
- Nếu `rescue` thành công, Ansible có thể xem lỗi đã được xử lý và tiếp tục play; điều này ảnh hưởng trạng thái tổng thể và cần được thiết kế có chủ đích.

**Không nên dùng rescue chỉ để in thông báo rồi mặc định tiếp tục như thành công.** Nếu không thể khôi phục hoặc điều kiện an toàn chưa được đáp ứng, hãy kết thúc nhánh xử lý bằng `fail` sau khi ghi nhận cần thiết. Cũng không đặt task xóa dữ liệu vào `always` nếu việc xóa không phải lúc nào cũng an toàn.

Một ví dụ khôi phục rõ ràng hơn là giữ cấu hình cũ, thử triển khai cấu hình mới, nếu thất bại thì khôi phục bản cũ và xác minh lại. Chiến lược backup/rollback phải được thiết kế theo ứng dụng; `rescue` không tự động tạo transaction hay hoàn tác những thay đổi trước đó.

## 10. Kiểm tra điều kiện không làm lộ bí mật

`assert` thường cần mô tả điều kiện, nhưng không nên đưa giá trị nhạy cảm vào thông báo lỗi. Ví dụ, không nên hiển thị token hoặc password để nói rằng biến đã được khai báo.

~~~yaml
- name: Yêu cầu token API tồn tại
  ansible.builtin.assert:
    that:
      - api_token is defined
      - api_token | length > 0
    fail_msg: "Thiếu API token cần thiết cho bước triển khai"
    quiet: true
  no_log: true
~~~

`no_log: true` giúp hạn chế ghi dữ liệu task vào output/log của Ansible. Tùy tình huống, việc che toàn bộ task cũng làm khó chẩn đoán; thông báo `fail_msg` nên giải thích tên cấu hình bị thiếu mà không in giá trị bí mật.

Bí mật nên được quản lý qua Ansible Vault hoặc hệ thống secrets phù hợp. `assert` chỉ kiểm tra điều kiện, không mã hóa biến và không thay thế kiểm soát truy cập.

## 11. Tiền kiểm trước khi thực hiện thay đổi diện rộng

Một quy trình an toàn có thể gồm:

~~~bash
# Xem inventory và nhóm host
ansible-inventory -i inventory.yml --graph

# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.yml site.yml --syntax-check

# Kiểm tra host được chọn
ansible-playbook -i inventory.yml site.yml --list-hosts

# Kiểm tra dự đoán trên một host đại diện
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
~~~

Tiền kiểm bằng assert vẫn có thể chạy trong check mode. Tuy nhiên, nếu điều kiện phụ thuộc kết quả của một task trước đó không thực sự thực thi trong check mode, dữ liệu kiểm tra có thể chưa tồn tại hoặc không phản ánh trạng thái thật. Không xem `--check` là sandbox mô phỏng đầy đủ mọi module và mọi nhánh.

Với playbook nhiều host, xác nhận riêng:
- Phạm vi host trong từng play.
- Biến bắt buộc và kiểu dữ liệu đầu vào.
- Hệ điều hành và release được hỗ trợ.
- Đường dẫn, tài khoản, quyền và service phụ thuộc.
- Những task nào thay đổi hệ thống và cách khôi phục nếu chúng thất bại.

## 12. Những lỗi thường gặp khi viết điều kiện tiên quyết

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Assert lỗi undefined variable | Tham chiếu biến trước khi kiểm tra nó tồn tại | Tách task kiểm tra is defined và task kiểm tra giá trị |
| Cổng chuỗi "8080" được chấp nhận ngoài ý muốn | Ép kiểu bằng int làm mất thông tin kiểu đầu vào | Xác thực kiểu/định dạng tại nguồn trước khi dùng |
| Host OS không hỗ trợ vẫn chạy task khác | Chỉ skip một task, không dừng play | Dùng assert/fail sớm trước khối cấu hình |
| fail luôn báo lỗi | Không có when hoặc điều kiện luôn đúng | Kiểm tra logic nhánh và biến điều kiện |
| Service facts không có unit mong đợi | Khác tên service giữa distro hoặc chưa có facts | Quan sát service facts và chuẩn hóa tên theo nền tảng |
| Assert thành công nhưng ứng dụng vẫn lỗi | Điều kiện kiểm tra chưa bao phủ phụ thuộc thực tế | Bổ sung health check ở mức ứng dụng |
| Rescue in lỗi rồi play tiếp | Rescue thành công khiến lỗi được xem là đã xử lý | Chỉ tiếp tục nếu khôi phục thực sự đạt; nếu không hãy fail lại |
| Assert in bí mật ra log | Thông báo chứa giá trị nhạy cảm | Chỉ báo tên biến/trạng thái, dùng Vault và no_log |
| Check mode báo thiếu dữ liệu task trước | Task trước chỉ mô phỏng thay đổi | Kiểm thử trong staging hoặc tách bước kiểm tra độc lập |

## 13. Bài thực hành: dừng sớm trước khi triển khai

Bài thực hành chạy trên localhost, không sửa hệ thống. Tạo `preflight.yml`:

~~~yaml
---
- name: Kiểm tra điều kiện trước triển khai
  hosts: localhost
  connection: local
  gather_facts: true

  vars:
    app_name: catalog-api
    app_port: 8080
    app_environment: staging
    supported_os_families:
      - Debian
      - RedHat

  tasks:
    - name: Xác nhận nền tảng
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in supported_os_families
        fail_msg: "Họ hệ điều hành này không nằm trong phạm vi bài tập"

    - name: Xác nhận tên và cổng ứng dụng
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_name is string
          - app_name | length > 0
          - app_port is number
          - app_port >= 1
          - app_port <= 65535
          - app_environment in ['dev', 'staging', 'prod']
        fail_msg: "Tên, cổng hoặc môi trường ứng dụng không hợp lệ"

    - name: Chặn môi trường production trong bài học local
      ansible.builtin.fail:
        msg: "Bài thực hành không cho phép triển khai production"
      when: app_environment == 'prod'

    - name: Xác nhận tất cả điều kiện đã đạt
      ansible.builtin.debug:
        msg: "{{ app_name }} đã qua preflight trên {{ inventory_hostname }}"
~~~

Chạy:

~~~bash
ansible-playbook -i 'localhost,' -c local preflight.yml --syntax-check
ansible-playbook -i 'localhost,' -c local preflight.yml
~~~

Sau khi chạy thành công, lần lượt thử:
1. Đổi `app_port` thành `0`; assert phải dừng trước task debug.
2. Đổi `app_name` thành chuỗi rỗng; kiểm tra thông báo.
3. Đổi `app_environment` thành `prod`; task fail có điều kiện phải dừng play.
4. Đổi `app_environment` thành `staging`; play tiếp tục nếu các điều kiện khác hợp lệ.
5. Đổi danh sách hệ điều hành được hỗ trợ để quan sát assert kiểm soát nền tảng.

Đây là ví dụ học tập; khi chuyển sang managed hosts, cần thay `localhost` bằng nhóm inventory thật và bổ sung các điều kiện dựa trên facts, quyền và phụ thuộc của ứng dụng.

## 14. Bài thực hành mở rộng: kiểm tra thư mục trước khi ghi cấu hình

Giả sử task triển khai cần ghi vào thư mục `/opt/catalog-api`. Trước khi gọi template, cần xác nhận biến đường dẫn hợp lệ và không va chạm với một tệp thường:

~~~yaml
- name: Kiểm tra đường dẫn và chuẩn bị ứng dụng
  hosts: app
  become: true
  gather_facts: true
  vars:
    app_root: /opt/catalog-api

  tasks:
    - name: Kiểm tra đường dẫn nằm trong vùng ứng dụng cho phép
      ansible.builtin.assert:
        that:
          - app_root is string
          - app_root.startswith('/opt/')
          - app_root != '/opt'
        fail_msg: "Đường dẫn ứng dụng không nằm trong vùng được phê duyệt"

    - name: Quan sát đường dẫn hiện tại
      ansible.builtin.stat:
        path: "{{ app_root }}"
      register: app_root_stat

    - name: Dừng nếu đường dẫn đang là một tệp
      ansible.builtin.fail:
        msg: "{{ app_root }} là tệp, không thể dùng làm thư mục triển khai"
      when:
        - app_root_stat.stat.exists
        - not app_root_stat.stat.isdir

    - name: Tạo thư mục sau khi tiền kiểm đạt
      ansible.builtin.file:
        path: "{{ app_root }}"
        state: directory
        owner: catalog
        group: catalog
        mode: '0750'
~~~

Ví dụ này đặt thứ tự rõ ràng: xác thực biến, quan sát filesystem, dừng ở trạng thái xung đột rồi mới tạo thư mục. Nếu tài khoản catalog chưa tồn tại hoặc quyền sudo không phù hợp, task tạo thư mục vẫn có thể thất bại; đó là điều kiện vận hành khác cần được quản lý.

assert và fail không làm cho một playbook trở nên an toàn một cách tự động. Chúng giúp biến các giả định thành điều kiện rõ ràng mà Ansible có thể kiểm tra. Khi đặt các kiểm tra này trước task thay đổi, người vận hành phát hiện sai cấu hình sớm hơn, nhận thông báo dễ hiểu hơn và tránh tiếp tục triển khai trên những host không đáp ứng điều kiện tiên quyết.
