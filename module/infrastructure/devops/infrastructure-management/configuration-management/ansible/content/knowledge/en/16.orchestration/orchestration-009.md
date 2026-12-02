# Thêm host trong phiên chạy bằng add_host hoặc tạo nhóm bằng group_by

## Mục tiêu bài học

Trong vận hành hạ tầng, tập máy cần quản lý đôi khi chỉ được xác định sau khi playbook bắt đầu chạy. Ví dụ, một play có thể gọi API cấp phát máy ảo, nhận về địa chỉ của các instance vừa tạo rồi cần cấu hình chúng ngay trong cùng lượt chạy. Ở tình huống khác, playbook thu thập facts từ các máy hiện có và muốn nhóm chúng theo hệ điều hành, phiên bản hoặc vai trò để các play tiếp theo áp dụng cấu hình phù hợp.

Ansible cung cấp hai module thuộc `ansible.builtin` cho hai nhu cầu này:

- **`ansible.builtin.add_host`** thêm một host và có thể gắn host đó vào một hoặc nhiều group trong inventory đang được giữ trong bộ nhớ của lượt chạy `ansible-playbook`.
- **`ansible.builtin.group_by`** tạo group trong inventory đang chạy dựa trên biến của host hiện tại, thường là facts đã thu thập.

Cả hai đều thay đổi cấu trúc inventory **trong bộ nhớ của lượt chạy**; chúng không ghi file inventory tĩnh xuống đĩa và không thay thế inventory plugin động. Bài học tập trung vào cách thêm host hoặc phân nhóm để các play sau có thể nhắm đúng tập máy.

Sau bài học, bạn có thể:

- Phân biệt thêm host mới bằng `add_host` với phân nhóm host hiện có bằng `group_by`.
- Khai báo alias, địa chỉ kết nối, cổng, user và biến host khi thêm máy vào inventory trong bộ nhớ.
- Dùng group động trong play sau và hiểu vì sao không thể thay đổi danh sách host của play hiện tại giữa chừng.
- Nhóm máy theo facts và nhóm lồng nhau bằng `parents`.
- Nhận diện giới hạn quan trọng của `--limit`, `hostvars`, `groups`, thứ tự play và dữ liệu đầu vào động.
- Thiết kế ví dụ có kiểm tra, tránh thêm host sai hoặc nhắm nhầm máy trong quá trình tự động hóa.

## 1. Inventory trong bộ nhớ của một lượt chạy

Inventory cung cấp cho Ansible danh sách host, group và các biến liên quan. Inventory có thể đến từ file INI/YAML, nhiều nguồn cùng lúc hoặc plugin truy vấn nền tảng như cloud/CMDB.

Khi một playbook chạy, Ansible nạp inventory ban đầu rồi duy trì một inventory trong bộ nhớ. Hai module trong bài có thể bổ sung thông tin cho inventory đang hoạt động:

```text
Inventory ban đầu
(file / plugin / nhiều nguồn)
          |
          v
ansible-playbook nạp host, group, variables
          |
          +-----------------------------+
          |                             |
          v                             v
    add_host                         group_by
    thêm host mới                    gom host hiện có
    và group tùy chọn                 vào group theo key
          |                             |
          +-------------+---------------+
                        |
                        v
           Inventory trong bộ nhớ đã cập nhật
                        |
                        v
             Các play tiếp theo nhắm group/host mới
```

| Thành phần | Nội dung |
| --- | --- |
| Host | Một máy hoặc endpoint được Ansible quản lý, có tên inventory và biến kết nối |
| Group | Tập host được đặt tên để chọn cùng nhau |
| Host variables | Biến gắn với từng host, ví dụ `ansible_host`, `ansible_port`, `ansible_user` |
| Dynamic group | Group được tạo trong thời gian chạy bằng `group_by` hoặc được thêm cùng host bằng `add_host` |
| In-memory inventory | Cấu trúc host/group đang tồn tại trong tiến trình `ansible-playbook` hiện tại |

Điểm quan trọng là **thứ tự play**. Danh sách host của một play được xác định khi play bắt đầu. Nếu task trong play thêm host hoặc group, play đó không tự mở rộng để chạy lại các task trước đó trên host mới. Một play tiếp theo mới có thể dùng group vừa được tạo.

Cả `add_host` và `group_by` là module có sẵn trong `ansible-core`; không cần cài collection bên ngoài.

## 2. Phân biệt add_host và group_by

Hai module có mục đích khác nhau:

| Tiêu chí | `ansible.builtin.add_host` | `ansible.builtin.group_by` |
| --- | --- | --- |
| Đối tượng chính | Host chưa có hoặc cần bổ sung vào inventory hiện tại | Host đã thuộc play đang chạy |
| Nhiệm vụ | Thêm host, có thể gắn vào group và thêm biến | Tạo group dựa trên biến của từng host |
| Dữ liệu đầu vào thường gặp | Tên máy, IP, port, user, dữ liệu API/cloud | Facts như OS family, distribution, architecture, role |
| Tạo host mới? | Có | Không |
| Tạo group? | Có thể thêm host vào group chỉ định | Tạo group theo khóa `key` |
| Có tác dụng lên máy từ xa? | Không tự tạo máy; chỉ thêm thông tin host vào inventory | Không thay đổi máy; chỉ cập nhật group membership |
| Dữ liệu tồn tại ở đâu? | Inventory trong bộ nhớ của lượt chạy hiện tại | Inventory trong bộ nhớ của lượt chạy hiện tại |
| Dùng trong play sau? | Có | Có |

Ví dụ ngắn:

```yaml
# Thêm một máy vừa được cấp phát
- name: Đưa host mới vào group app_new
  ansible.builtin.add_host:
    name: app-2026-01
    groups: app_new
    ansible_host: 192.0.2.31
    ansible_user: deploy

# Phân nhóm host hiện tại theo họ hệ điều hành
- name: Gom host theo OS
  ansible.builtin.group_by:
    key: "os_{{ ansible_facts['os_family'] | lower }}"
```

Địa chỉ `192.0.2.31` ở ví dụ là địa chỉ dành cho tài liệu, không phải máy thật. `add_host` không gọi API cloud để tạo instance; nó chỉ ghi nhận host mà một bước cấp phát trước đó đã tạo. `group_by` cũng không thu thập facts thay cho `gather_facts`; nếu key dựa vào facts, cần bảo đảm facts đã tồn tại.

## 3. Thêm host bằng ansible.builtin.add_host

Cú pháp cơ bản:

```yaml
- name: Thêm host vào inventory trong bộ nhớ
  ansible.builtin.add_host:
    name: app-01
    groups:
      - app_new
      - linux_targets
    ansible_host: 192.0.2.31
    ansible_user: deploy
    ansible_port: 22
    app_environment: staging
```

Các tham số thường dùng:

| Tham số | Ý nghĩa |
| --- | --- |
| `name` | Tên host/alias được thêm vào inventory; bắt buộc |
| `groups` | Danh sách group muốn gắn host vào |
| `ansible_host` | Địa chỉ hoặc tên endpoint thực tế dùng để kết nối |
| `ansible_port` | Cổng kết nối nếu không dùng mặc định |
| `ansible_user` | User kết nối |
| Các biến khác | Có thể truyền cùng host để dùng trong play sau |

`name` xác định tên host trong Ansible, còn `ansible_host` cho biết địa chỉ kết nối. Hai giá trị có thể khác nhau: alias có thể là `new-web-01`, trong khi địa chỉ thực tế là IP hoặc DNS do hệ thống cấp phát trả về.

Ví dụ thêm máy qua bastion/tunnel:

```yaml
- name: Thêm host với alias và endpoint quản trị
  ansible.builtin.add_host:
    name: private-web-01
    groups: web_new
    ansible_host: 10.20.1.15
    ansible_port: 2222
    ansible_user: deploy
```

Ví dụ chỉ có ý nghĩa khi đường kết nối và thông tin xác thực đã được chuẩn bị. Không đặt private key, mật khẩu hoặc token dạng rõ trong các tham số biến được log; dùng cơ chế credential/secret phù hợp như Ansible Vault hoặc secret manager.

### Thêm nhiều host bằng loop

Giả sử một task trước đã nhận danh sách instance từ hệ thống cấp phát:

```yaml
new_instances:
  - name: app-new-01
    address: 192.0.2.41
    port: 22
    environment: staging
  - name: app-new-02
    address: 192.0.2.42
    port: 2222
    environment: staging
```

Có thể thêm từng host:

```yaml
- name: Đưa các instance mới vào inventory
  ansible.builtin.add_host:
    name: "{{ instance.name }}"
    groups:
      - app_new
      - "{{ instance.environment }}"
    ansible_host: "{{ instance.address }}"
    ansible_port: "{{ instance.port | int }}"
    ansible_user: deploy
  loop: "{{ new_instances }}"
  loop_control:
    loop_var: instance
    label: "{{ instance.name }}"
```

Ở đây `loop_var: instance` tránh dùng tên chung `item`, còn `label` làm output gọn và dễ xác định instance. Trước khi gọi `add_host`, cần kiểm tra schema: `name`, `address`, `port`, `environment` phải tồn tại và có kiểu/giá trị hợp lệ.

Module chỉ thêm các host vào inventory trong bộ nhớ. Playbook không tự tạo VM, không tự cấp IP và cũng không xác nhận rằng endpoint SSH có thể truy cập. Đó là trách nhiệm của bước cấp phát, kiểm tra trạng thái cloud và kết nối.

## 4. Play sau nhắm tới host vừa được thêm

Một host mới được thêm trong play hiện tại có thể được chọn trong **play tiếp theo**. Ví dụ hoàn chỉnh:

```yaml
---
- name: Chuẩn bị danh sách instance lab
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Thêm hai host lab vào inventory trong bộ nhớ
      ansible.builtin.add_host:
        name: "{{ instance.name }}"
        groups: lab_dynamic
        ansible_connection: ansible.builtin.local
        lab_role: "{{ instance.role }}"
      loop:
        - name: lab-app-01
          role: api
        - name: lab-app-02
          role: worker
      loop_control:
        loop_var: instance
        label: "{{ instance.name }}"

- name: Xử lý các host vừa thêm
  hosts: lab_dynamic
  gather_facts: false

  tasks:
    - name: Xác nhận host và biến gắn kèm
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "lab_role={{ lab_role }}"
```

Play đầu chạy trên localhost và chỉ sửa inventory trong bộ nhớ. Play thứ hai chọn group `lab_dynamic` vừa được tạo. Trong lab, các alias đều dùng kết nối local để không cần máy SSH thật; chúng không phải hai máy độc lập.

Trong môi trường thực tế, thay `ansible_connection: ansible.builtin.local` bằng thông tin kết nối hợp lệ do inventory/cấp phát cung cấp và thực hiện các bước kiểm tra kết nối trước khi thay đổi cấu hình.

### Vì sao không thêm rồi xử lý ngay trong cùng play?

Giả sử play có `hosts: localhost`. Sau khi chạy `add_host`, tập host của play đó vẫn là localhost. Task sau trong cùng play không tự chuyển sang chạy trên host mới chỉ vì inventory đã được cập nhật.

Cách tổ chức thường rõ ràng hơn:

1. Play 1: gọi API/cấp phát hoặc xác định host và thêm chúng bằng `add_host`.
2. Play 2: chọn group vừa tạo trong `hosts:`.
3. Play 3 (nếu cần): xác minh/đăng ký host sau cấu hình hoặc đưa kết quả vào một group khác.

Đừng cố thay đổi `hosts:` bằng biến trong lúc play đang thực thi. `hosts:` được dùng để xác định mục tiêu khi play bắt đầu.

## 5. Giới hạn quan trọng của --limit

`--limit` trên dòng lệnh lọc tập host được phép tham gia lượt chạy. Host được thêm bằng `add_host` **không vượt qua giới hạn này**. Vì vậy, nếu gọi playbook với limit chỉ chứa một nhóm ban đầu không bao gồm host mới, play sau có thể không chạy trên những host vừa thêm.

Ví dụ chạy:

```bash
ansible-playbook -i inventory.ini provision-and-configure.yml --limit existing_hosts
```

Nếu playbook thêm host vào group `new_targets`, giới hạn `existing_hosts` không tự mở rộng thành `new_targets`. Muốn xử lý host mới, limit phải bao gồm các alias/group đó theo mục tiêu vận hành và được kiểm thử trước.

| Tình huống | Kết quả cần hiểu |
| --- | --- |
| Không dùng `--limit` | Play sau có thể nhắm group mới được tạo trong bộ nhớ |
| Limit chỉ gồm group cũ | Host mới không vượt qua limit |
| Limit có tên/group của host mới | Các host phù hợp có thể được chọn theo limit |
| Host mới vẫn được tham chiếu qua `hostvars` hoặc delegation | Có thể còn truy cập dữ liệu host dù không được chọn làm target play |

Không nên dùng `--limit all` theo thói quen để né vấn đề. Hãy xác định rõ phạm vi triển khai. Với pipeline production, có thể có bước lập inventory ngoài playbook hoặc tạo artifact inventory đã review, sau đó gọi một lượt chạy riêng với giới hạn host được phê duyệt.

## 6. Phân nhóm host bằng ansible.builtin.group_by

`group_by` tạo group từ dữ liệu của **host hiện tại**. Use case thường gặp là phân nhóm theo hệ điều hành sau khi thu thập facts, rồi chọn cấu hình phù hợp ở play tiếp theo.

```yaml
---
- name: Thu thập facts và phân nhóm theo OS family
  hosts: linux
  gather_facts: true

  tasks:
    - name: Tạo group từ OS family
      ansible.builtin.group_by:
        key: "os_{{ ansible_facts['os_family'] | lower }}"

- name: Cấu hình host Debian
  hosts: os_debian
  gather_facts: false
  tasks:
    - name: Xác nhận nhóm Debian
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} thuộc Debian family"

- name: Cấu hình host RedHat
  hosts: os_redhat
  gather_facts: false
  tasks:
    - name: Xác nhận nhóm RedHat
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} thuộc RedHat family"
```

Ví dụ này giả định group `linux` chỉ chứa host có fact `os_family`. `group_by` chạy một lần trên mỗi host của play, đọc giá trị của host đó rồi đưa host vào group tương ứng. Các group mới được dùng trong play sau của cùng lượt chạy.

### Tạo group theo nhiều fact

Có thể kết hợp nhiều fact để phân loại chi tiết hơn:

```yaml
- name: Phân nhóm theo OS và kiến trúc
  ansible.builtin.group_by:
    key: "platform_{{ ansible_facts['os_family'] | lower }}_{{ ansible_facts['architecture'] }}"
```

Ví dụ tạo các group dạng `platform_debian_x86_64` hoặc `platform_redhat_aarch64`, tùy facts thật của từng host.

Chỉ dùng trường fact đã có; nếu play đặt `gather_facts: false` và chưa có fact cache hợp lệ, biểu thức có thể undefined. Có thể dùng task assert trước group_by hoặc bảo đảm gather diễn ra trong play.

### Group lồng nhau với parents

Tham số `parents` cho phép đặt group động bên dưới một hoặc nhiều group cha:

```yaml
- name: Phân nhóm OS theo version và kiến trúc
  ansible.builtin.group_by:
    key: "el{{ ansible_facts['distribution_major_version'] }}_{{ ansible_facts['architecture'] }}"
    parents:
      - "enterprise_linux"
```

Host vừa tham gia group được tạo từ key, vừa nằm trong parent group `enterprise_linux` theo cấu trúc group. Từ đó play sau có thể chọn group cha nếu muốn quản lý tất cả host enterprise Linux, hoặc group con khi cần cấu hình cụ thể hơn.

Lưu ý: ví dụ dùng prefix `el` chỉ phù hợp khi tập host mục tiêu đã được giới hạn vào các hệ tương ứng; không nên áp dụng cho mọi OS family. Hãy đặt tên group phản ánh thực tế và tránh tạo một group có tên gây hiểu nhầm.

Tên group được tạo từ chuỗi key. Theo tài liệu module, khoảng trắng trong group name được chuyển thành dấu gạch ngang; tốt nhất chủ động tạo key chỉ gồm chữ, số, gạch dưới hoặc gạch nối để tên ổn định, dễ dùng trong host pattern.

## 7. Khi nào nên dùng add_host, khi nào nên dùng group_by?

Dùng `add_host` khi bạn có **một máy mới** hoặc một alias mới cần xuất hiện trong inventory của lượt chạy hiện tại. Ví dụ: cấp phát VM qua cloud API, nhận IP từ quy trình provisioning, hoặc tạo danh sách máy tạm từ kết quả của một bước orchestration.

Dùng `group_by` khi các host **đã được chọn trong play hiện tại** và bạn muốn nhóm chúng theo facts/host variables. Ví dụ: phân tách Debian/RedHat, chia nhóm theo kiến trúc, theo môi trường đã được khai báo hoặc theo capability được phát hiện.

| Nhu cầu | Lựa chọn |
| --- | --- |
| Máy ảo vừa được tạo cần cấu hình ngay | `add_host` |
| Gán host mới vào các group theo vai trò | `add_host` với `groups` |
| Gom host đã gather facts theo OS | `group_by` |
| Chia host theo architecture | `group_by` |
| Tạo nhóm con theo distribution major version | `group_by` với key kết hợp |
| Lưu inventory để lần chạy sau vẫn thấy host | Inventory file/plugin/CMDB/cloud dynamic inventory, không phải hai module này |
| Tạo máy thật hoặc cấp IP | Công cụ provisioning/cloud API; sau đó mới có thể `add_host` |

Hai module có thể phối hợp: một play thêm các host mới vào group tổng, sau đó một play kết nối/gather facts, và một play tiếp theo dùng `group_by` để phân loại các host đó. Đây là quy trình nhiều giai đoạn, phù hợp khi dữ liệu từ hệ thống cấp phát chỉ cung cấp thông tin kết nối ban đầu.

## 8. Kết hợp add_host với dữ liệu trả về từ API

Ví dụ minh họa sau giả định task gọi API đã trả về danh sách máy mới trong biến `provision_result.json.instances`. Tên endpoint, token và schema thực tế phụ thuộc cloud/CMDB; module `uri` ở đây chỉ thể hiện cách truyền kết quả sang inventory.

```yaml
---
- name: Lấy danh sách instance đã cấp phát
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Gọi API của hệ thống cấp phát
      ansible.builtin.uri:
        url: https://provisioner.example.net/api/v1/instances
        method: GET
        return_content: true
        status_code: 200
      register: provision_result
      no_log: true

    - name: Xác nhận dữ liệu trước khi thêm host
      ansible.builtin.assert:
        that:
          - provision_result.json.instances is sequence
          - provision_result.json.instances | length > 0

    - name: Thêm instance vào inventory trong bộ nhớ
      ansible.builtin.add_host:
        name: "{{ instance.inventory_name }}"
        groups:
          - provisioned
          - "env_{{ instance.environment }}"
        ansible_host: "{{ instance.address }}"
        ansible_user: "{{ instance.ssh_user | default('deploy') }}"
        provision_id: "{{ instance.id }}"
      loop: "{{ provision_result.json.instances }}"
      loop_control:
        loop_var: instance
        label: "{{ instance.inventory_name }}"

- name: Kiểm tra host vừa được cấp phát
  hosts: provisioned
  gather_facts: false
  tasks:
    - name: Kiểm tra kết nối Ansible
      ansible.builtin.ping:
```

Đây là mẫu cấu trúc, không phải endpoint công khai dùng được ngay. Trước khi chạy thật, cần xác nhận API trả JSON đúng schema, cấu hình xác thực, TLS, quyền đọc và giới hạn dữ liệu. `no_log: true` giúp tránh hiển thị response có thể chứa dữ liệu nhạy cảm; khi bật, log cũng khó chẩn đoán hơn, nên hãy tạo thông tin debug không nhạy cảm riêng.

`assert` trên kiểu dữ liệu tổng quát chưa đủ để xác nhận từng phần tử. Trong quy trình thật, cần kiểm tra từng instance có `inventory_name`, `address`, `environment` và `id`, đồng thời xác minh IP/domain nằm trong dải được phép, tên không trùng và môi trường đúng. Không nhận dữ liệu API không tin cậy rồi đưa trực tiếp vào host pattern hoặc biến có quyền cao mà không validate.

### Kết nối và identity của host mới

Sau khi thêm host, Ansible cần biết cách kết nối:

- `name`: alias duy nhất và ổn định trong inventory của lượt chạy.
- `ansible_host`: địa chỉ/endpoint thực tế.
- `ansible_port`: cổng kết nối khi khác mặc định.
- `ansible_user`: tài khoản quản trị được cấp.
- `ansible_connection`: connection plugin nếu khác SSH mặc định.
- Các biến ứng dụng: environment, role, region, provision ID.

Không nhầm `inventory_hostname` với `ansible_host`. Play sau thường hiển thị alias trong `inventory_hostname`, trong khi connection plugin dùng `ansible_host` để kết nối.

## 9. Kiểm tra group và host sau khi tạo

Một số magic variables hữu ích:

| Biến | Nội dung |
| --- | --- |
| `groups` | Mapping group name → danh sách inventory host |
| `hostvars` | Mapping inventory host → variables đã biết |
| `inventory_hostname` | Alias inventory của host hiện tại |
| `ansible_play_hosts_all` | Các host ban đầu được chọn cho play hiện tại |
| `ansible_play_batch` | Host còn hoạt động trong batch hiện tại nếu dùng serial |

Ví dụ xem group vừa tạo:

```yaml
- name: Kiểm tra group mới
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Hiển thị thành viên nhóm provisioned
      ansible.builtin.debug:
        var: groups['provisioned']

    - name: Đọc biến của một host mới
      ansible.builtin.debug:
        msg: "{{ hostvars['app-new-01']['ansible_host'] | default('chưa có địa chỉ') }}"
```

Tên host `app-new-01` chỉ là ví dụ; phải thay bằng alias đã thêm. Dùng `default` khi trường tùy chọn có thể vắng và dùng assert nếu trường bắt buộc.

Một group có thể rỗng hoặc chưa tồn tại nếu không có host nào được đưa vào. Trước khi lặp qua `groups['provisioned']`, có thể dùng `groups.get('provisioned', [])` để tránh lỗi undefined khi group chưa tạo. Tuy nhiên, nếu nghiệp vụ yêu cầu phải có instance, nên assert số lượng lớn hơn 0 thay vì âm thầm bỏ qua.

## 10. Phạm vi, biến và thứ tự thực thi

Các thay đổi inventory trong bộ nhớ có ảnh hưởng tới những play tiếp theo trong cùng lượt chạy, nhưng không tự động trở thành cấu hình vĩnh viễn.

| Nguồn | Tồn tại sau khi playbook kết thúc? | Ghi chú |
| --- | --- | --- |
| Host/group ban đầu từ file inventory | Có, trong file nguồn | Lần chạy sau nạp lại từ nguồn |
| Host thêm bởi `add_host` | Không tự ghi vào file inventory | Chỉ tồn tại trong tiến trình playbook |
| Group tạo bởi `group_by` | Không tự ghi vào file inventory | Được dùng bởi play sau trong cùng lượt |
| Biến gắn với host được add_host | Không tự lưu thành inventory file | Có thể đọc qua hostvars trong lượt chạy |
| Fact cache cấu hình riêng | Có thể tồn tại theo cache plugin/TTL | Là cơ chế khác, không phải lưu dynamic group |

Nếu cần giữ host cho lượt sau, hãy ghi chúng vào nguồn inventory có kiểm soát hoặc để plugin/CMDB/cloud inventory truy vấn lại ở lần chạy mới. Không dùng `add_host` như cơ sở dữ liệu inventory lâu dài.

### Biến group và host

`add_host` có thể gắn biến trực tiếp cho host mới; `group_by` chủ yếu tạo group membership, còn biến host/group vẫn đến từ inventory và các nguồn biến khác. Nếu nhiều host được thêm vào cùng group nhưng cần cấu hình dùng chung, có thể dùng biến group được khai báo từ nguồn inventory hoặc tạo biến khi thêm từng host. Tránh giả định group động tự sinh mọi biến ứng dụng cần thiết.

Với một host thuộc nhiều group, quy tắc precedence và hợp nhất group vars vẫn có ý nghĩa. Không dùng tên group động để ghi đè tùy tiện cấu hình nhạy cảm; hãy đặt tên rõ, xác định nguồn dữ liệu và kiểm tra giá trị hiệu lực.

## 11. Những rủi ro và lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Play sau không thấy host vừa thêm | Sai group, sai thứ tự play hoặc host không vượt qua `--limit` | Kiểm tra group name, vị trí play và limit |
| Thêm host nhưng không kết nối được | `ansible_host`, port, user hoặc connection plugin sai | Kiểm tra dữ liệu provision và chạy ping trên đúng host |
| `group_by` tạo group sai | Fact chưa gather, key sai hoặc giá trị khác giả định | Assert fact trước, hiển thị key không nhạy cảm và kiểm tra chính tả |
| Group name có khoảng trắng đổi thành dấu gạch ngang | Hành vi chuẩn hóa tên group của module | Chủ động dùng key không có khoảng trắng |
| Host mới không được xử lý với `--limit` | Host không khớp giới hạn CLI | Giới hạn phải chứa alias/group mới được chọn |
| Host thêm vào cùng alias bị xung đột | Tên inventory trùng hoặc biến không nhất quán | Dùng định danh duy nhất, kiểm tra trước khi add |
| Dữ liệu API làm sai host/group | Không validate tên, địa chỉ hoặc environment | Kiểm tra schema, allowlist, dải IP và quyền trước add_host |
| Host đã thêm biến nhưng play không dùng được | Đặt biến sai key hoặc tham chiếu nhầm `inventory_hostname`/`ansible_host` | Kiểm tra `hostvars` và phân biệt alias với endpoint |
| Group_by không thêm host mới | Module chỉ phân nhóm host hiện tại, không cấp phát host | Dùng add_host sau khi có dữ liệu máy mới |
| Mong nhóm tồn tại ở lần chạy sau nhưng không thấy | In-memory inventory không được lưu vào file | Dùng inventory source/plugin hoặc quy trình ghi inventory được review |
| `groups['x']` undefined | Không có task nào tạo group hoặc tên group khác | Kiểm tra tên và dùng `groups.get` khi phù hợp |
| Lệnh add_host báo changed dù không thay máy | Module cập nhật in-memory inventory và báo changed | Đây là thay đổi trạng thái inventory, không phải thay đổi remote host |

### Giới hạn với --check và dữ liệu phát sinh

`add_host` và `group_by` là thao tác trên inventory trong bộ nhớ, không phải thay đổi máy đích. Tài liệu module mô tả check mode của chúng ở mức partial; inventory trong bộ nhớ vẫn có thể được cập nhật trong lúc kiểm tra, dù không tác động hệ thống từ xa. Vì vậy đừng xem `--check` là bằng chứng rằng cả playbook có provisioning/API side effect đều an toàn.

Nếu playbook gọi API tạo VM, task API đó có thể có tác dụng thật tùy module và check-mode support. Tách bước cấp phát khỏi bước cấu hình hoặc dùng môi trường staging khi cần kiểm chứng toàn bộ luồng.

## 12. Bài thực hành localhost

Bài lab này mô phỏng thêm host và tạo group trong cùng lượt chạy mà không kết nối máy từ xa.

Tạo tệp `dynamic-groups-lab.yml`:

```yaml
---
- name: Tạo host lab trong inventory bộ nhớ
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  tasks:
    - name: Thêm các alias lab vào group vừa tạo
      ansible.builtin.add_host:
        name: "{{ item.name }}"
        groups:
          - lab_dynamic
        ansible_connection: ansible.builtin.local
        lab_role: "{{ item.role }}"
      loop:
        - name: lab-api-01
          role: api
        - name: lab-worker-01
          role: worker

    - name: Xác nhận group đã có thành viên
      ansible.builtin.assert:
        that:
          - groups['lab_dynamic'] | length == 2
          - "'lab-api-01' in groups['lab_dynamic']"
          - "'lab-worker-01' in groups['lab_dynamic']"

- name: Chạy trên group vừa được thêm
  hosts: lab_dynamic
  gather_facts: false

  tasks:
    - name: In alias và role
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} has role {{ lab_role }}"

    - name: Tạo group con theo vai trò của từng host
      ansible.builtin.group_by:
        key: "role_{{ lab_role }}"

- name: Chạy trên group api vừa được group_by tạo
  hosts: role_api
  gather_facts: false

  tasks:
    - name: Xác nhận phân nhóm theo role
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} được chọn trong role_api"
```

Chạy:

```bash
ansible-playbook dynamic-groups-lab.yml --syntax-check
ansible-playbook dynamic-groups-lab.yml
```

Kết quả mong đợi:

- Play đầu tạo group `lab_dynamic` gồm `lab-api-01` và `lab-worker-01`.
- Play thứ hai chọn hai host mới; mỗi host hiển thị biến `lab_role`.
- `group_by` tạo các group `role_api` và `role_worker` dựa trên biến của host.
- Play cuối chỉ nhắm tới group `role_api`, nên chỉ host `lab-api-01` được chọn.

Các alias trong lab đều kết nối local tới cùng control node. Mục đích chỉ là chứng minh cách inventory và group thay đổi theo thời gian; nó không kiểm tra network, SSH hoặc khả năng chịu tải của nhiều máy.

### Thực hành thêm group_by theo facts

Thử đổi play lab để bật `gather_facts: true` trên localhost, rồi tạo group theo `ansible_facts['os_family']`. Xác nhận group được tạo có tên phù hợp và có thể được chọn trong play sau. Nếu chạy trên managed node thật, mỗi host có thể vào một group khác nhau tùy hệ điều hành.

## 13. Bài tập tự kiểm tra

1. Tạo hai alias bằng `add_host` trong play localhost; đưa chúng vào hai group khác nhau và đọc biến của chúng trong play kế tiếp.
2. Đổi alias nhưng giữ `ansible_host`; giải thích vì sao `inventory_hostname` đổi trong khi địa chỉ kết nối giữ nguyên.
3. Dùng một list JSON giả lập do API trả về, validate từng bản ghi trước khi gọi add_host. Xác định những trường nào bắt buộc.
4. Thử chạy playbook với `--limit` chỉ chứa group ban đầu và quan sát host mới có được xử lý không. Điều chỉnh limit để bao gồm nhóm mới theo cách có kiểm soát.
5. Dùng `group_by` tạo nhóm theo OS family và architecture; kiểm tra membership bằng `groups`.
6. Tạo group lồng bằng `parents`; vẽ quan hệ group cha/con và giải thích play sau có thể chọn từng cấp như thế nào.
7. Giải thích tại sao `group_by` không thay thế `add_host`, và tại sao `add_host` không thay thế dynamic inventory plugin.
8. Viết luồng gồm provisioning → add_host → gather facts → group_by → cấu hình theo group. Thêm bước dừng nếu không có instance hợp lệ.
9. Giải thích vì sao các host được add không tự tồn tại ở lượt chạy playbook tiếp theo, và chọn một nguồn inventory lâu dài thích hợp.

**Tiêu chí hoàn thành:** bạn chọn đúng module cho host mới hoặc group mới, triển khai được luồng nhiều play, giải thích đúng tác động của `--limit`, kiểm tra được membership/hostvars, và không nhầm inventory trong bộ nhớ với nguồn inventory lâu dài.

## Tài liệu tham khảo

- [Ansible — ansible.builtin.add_host](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/add_host_module.html): thêm host và group vào in-memory inventory, tham số name/groups và giới hạn `--limit`.
- [Ansible — ansible.builtin.group_by](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/group_by_module.html): tạo group dựa trên biến của host, key và parents.
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): chọn host/group trong play và trên dòng lệnh.
- [Ansible — Inventory introduction](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): host, group, host variables và inventory sources.
- [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html): `groups`, `hostvars`, `inventory_hostname` và các magic variables.
