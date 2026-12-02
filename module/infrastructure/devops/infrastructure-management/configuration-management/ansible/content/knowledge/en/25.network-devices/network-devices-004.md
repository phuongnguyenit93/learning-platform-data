# Thu thập facts và sao lưu cấu hình thiết bị

Tự động hóa hạ tầng mạng bằng Ansible không chỉ là gửi một loạt lệnh cấu hình đến switch hoặc router. Trước khi thay đổi VLAN, interface, routing hay chính sách truy cập, người vận hành cần **biết chính xác thiết bị đang ở trạng thái nào** và **lưu được cấu hình hiện tại** để đối chiếu, kiểm toán hoặc phục hồi khi cần. Đây là hai bước nền tảng của quản lý cấu hình thiết bị mạng.

Bài học thuộc chương **Thiết bị mạng** của module quản lý cấu hình hạ tầng bằng Ansible, kết nối các khái niệm inventory, giao thức kết nối, playbook, module, biến Jinja2, roles/collections, Ansible Vault và quy trình kiểm tra thay đổi. Trọng tâm là:

1. **Thu thập facts:** lấy thông tin có cấu trúc như hostname, phiên bản hệ điều hành mạng, model, serial hoặc trạng thái interface bằng module phù hợp với nhà sản xuất.
2. **Sao lưu cấu hình:** lấy bản cấu hình đang hoạt động (*running configuration*) và bảo quản an toàn trên control node.
3. **Xác minh bằng chứng:** kiểm tra file sao lưu tồn tại, không rỗng, có checksum, gắn đúng host và mã thay đổi; sau đó mới thực hiện thao tác cấu hình có tác động.

Trong ví dụ xuyên suốt, thiết bị dùng **Cisco IOS/IOS XE** qua kết nối **network_cli**. Cú pháp module, facts và cơ chế backup thay đổi theo nền tảng; không áp dụng nguyên xi ví dụ IOS cho Junos, EOS, NX-OS hoặc firewall khác.

## 1. Facts và bản sao cấu hình khác nhau ở đâu?

| Khía cạnh | Network facts | Configuration backup |
| --- | --- | --- |
| Mục đích | Mô tả thuộc tính, trạng thái thiết bị theo schema của module | Giữ bản sao cấu hình tại một thời điểm |
| Dữ liệu thường có | Hostname, OS version, model, serial, interface facts | Các dòng cấu hình đang hoạt động |
| Hình thức | Biến có cấu trúc trong kết quả Ansible | File văn bản hoặc artifact định dạng do thiết bị/module cung cấp |
| Công cụ ví dụ | **cisco.ios.ios_facts** | **cisco.ios.ios_config** với **backup: true** |
| Dùng để | Kiểm tra loại thiết bị, điều kiện hỗ trợ, baseline, báo cáo inventory | So sánh cấu hình, truy vết thay đổi, hỗ trợ quy trình khôi phục |
| Giới hạn | Chỉ là dữ liệu được module hỗ trợ và thu thập | Không tự bảo đảm khôi phục được; có thể chứa secrets |

Một facts result không phải bản sao đầy đủ của cấu hình. Ngược lại, bản cấu hình có thể không cho biết chính xác tình trạng hoạt động tại thời điểm thu thập, chẳng hạn interface hiện đang up hay down hoặc thiết bị đang dùng image nào.

### Running configuration và startup configuration

Trên nền tảng có khái niệm **running-config** và **startup-config**:

- **Running-config** là cấu hình đang được áp dụng trong bộ nhớ/thiết bị tại thời điểm đọc.
- **Startup-config** là cấu hình được dùng khi khởi động lại, nếu nền tảng duy trì loại cấu hình này.

Hai bản có thể khác nhau nếu quản trị viên thay đổi running-config nhưng chưa lưu. Vì vậy, yêu cầu “sao lưu cấu hình” phải nói rõ **sao lưu loại nào**. Ví dụ dùng **ios_config backup: true** để lấy **running-config**; không được mặc định coi đó là bản startup-config hoặc một bản backup có thể khôi phục chỉ bằng một thao tác.

## 2. Điều kiện cần trước khi kết nối thiết bị

Với thiết bị IOS/IOS XE, cần chuẩn bị:

- **Control node:** Ansible/ansible-core và các collection tương thích; cài **cisco.ios** và **ansible.netcommon** theo phiên bản được tổ chức kiểm thử.
- **Kết nối:** đường quản trị cho phép SSH từ control node đến thiết bị; thiết bị hỗ trợ phiên CLI mà connection plugin dùng.
- **Danh tính:** tài khoản có quyền đọc facts, đọc running-config và, nếu cần, nâng quyền vào enable mode.
- **Inventory:** khai báo chính xác tên host, địa chỉ quản trị, **ansible_connection** và **ansible_network_os**.
- **An toàn:** mật khẩu SSH và enable secret được lưu trong Vault hoặc credential manager; không ghi thẳng vào kho mã nguồn.
- **Nơi lưu backup:** control node có thư mục dành riêng, quyền truy cập hạn chế, đủ dung lượng và chính sách lưu giữ.

Ví dụ cài collections trong môi trường học tập:

~~~bash
ansible-galaxy collection install cisco.ios ansible.netcommon
ansible-galaxy collection list
~~~

Trong production, nên cố định phiên bản collection bằng tệp requirements và cài từ nguồn đã được phê duyệt. Sự tương thích giữa phiên bản **ansible-core**, collection, network OS và thiết bị cần được xác minh bằng ma trận kiểm thử của tổ chức; tên collection có thể tồn tại dù một bản cũ không hỗ trợ thiết bị đang dùng.

### Cơ chế kết nối network_cli

Thiết bị mạng chạy hệ điều hành chuyên dụng thường không có Python như máy chủ Linux. Vì thế, không nên mặc định dùng **ansible.builtin.setup** hoặc kết nối SSH thông thường rồi chạy module Python trên thiết bị.

Đối với IOS qua CLI:

~~~yaml
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
~~~

**network_cli** điều khiển phiên CLI qua kết nối mạng; **ansible_network_os** giúp Ansible chọn cách xử lý prompt, câu lệnh và đặc thù platform. Trên nền tảng hỗ trợ NETCONF/HTTPAPI, connection plugin và module phù hợp có thể khác.

## 3. Tổ chức inventory và credential cho nhóm thiết bị

Giả sử project có hai thiết bị mạng thử nghiệm:

~~~text
network-automation/
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── ios/
│               ├── main.yml
│               └── vault.yml
├── collect-and-backup.yml
└── artifacts/
    └── device-config/
~~~

**inventories/lab/hosts.yml**:

~~~yaml
---
all:
  children:
    ios:
      hosts:
        ios-sw01:
          ansible_host: 192.0.2.51
        ios-rtr01:
          ansible_host: 192.0.2.52
~~~

Hai địa chỉ **192.0.2.x** chỉ dành cho tài liệu, không phải thiết bị thật. Tên **inventory_hostname** như **ios-sw01** được dùng nhất quán trong tên thư mục backup và báo cáo; **ansible_host** là đích quản trị thực tế.

**inventories/lab/group_vars/ios/main.yml**:

~~~yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: networkops
ansible_become: true
ansible_become_method: enable
~~~

Với tài khoản đã ở đúng privilege level, tổ chức có thể không cần enable; hãy kiểm tra mô hình phân quyền thiết bị. Trên IOS, một số lệnh **show running-config** có thể cần quyền cao.

**inventories/lab/group_vars/ios/vault.yml** chứa dữ liệu bí mật **sau khi mã hóa**, ví dụ các khóa:

~~~yaml
# Ví dụ tên biến, không phải secret thật
---
ansible_password: "DEMO_ONLY_CHANGE_ME"
ansible_become_password: "DEMO_ONLY_CHANGE_ME"
~~~

Đoạn trên chỉ minh họa **tên biến trước khi mã hóa** và dùng placeholder; trong project thật phải mã hóa tệp bằng Ansible Vault **trước khi lưu vào repository**, hoặc dùng nguồn secrets được quản lý. Không commit bất kỳ credential chưa mã hóa nào dù chỉ tồn tại trong một phiên bản lịch sử.

Ví dụ mã hóa file mới được tạo với giá trị thử:

~~~bash
ansible-vault encrypt inventories/lab/group_vars/ios/vault.yml \
  --vault-id net@prompt
~~~

Khi chạy playbook, truyền **--vault-id net@prompt** để Ansible có thể giải mã nguồn biến. Vault bảo vệ secret trong file khi lưu trữ; nó không tự bảo vệ mật khẩu khỏi logging, output module hoặc file backup chứa thông tin nhạy cảm.

## 4. Thu thập network facts với cisco.ios.ios_facts

Không sử dụng **gather_facts: true** như một play Linux thông thường. Thay vào đó, gọi network facts module phù hợp với hệ điều hành thiết bị:

~~~yaml
---
- name: Thu thập thông tin IOS
  hosts: ios
  gather_facts: false

  tasks:
    - name: Đọc facts cơ bản và phần cứng
      cisco.ios.ios_facts:
        gather_subset:
          - min
          - hardware
      register: device_facts

    - name: In tóm tắt thông tin không nhạy cảm
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          device_hostname: "{{ device_facts.ansible_facts.ansible_net_hostname | default('unknown') }}"
          os_version: "{{ device_facts.ansible_facts.ansible_net_version | default('unknown') }}"
          model: "{{ device_facts.ansible_facts.ansible_net_model | default('unknown') }}"
~~~

Ví dụ sử dụng hai subset **min** và **hardware** để tránh thu thập quá nhiều dữ liệu không cần thiết. Dữ liệu trả về có thể khác nhau tùy platform, phiên bản collection và quyền tài khoản; dùng **default** để xử lý trường không có. Với một module/platform không hỗ trợ subset đang chọn, phải điều chỉnh theo tài liệu của phiên bản collection thực tế.

### Network facts không đồng nghĩa với Ansible setup facts

**ansible.builtin.setup** hướng đến thu thập facts trên máy chủ có Python và hệ điều hành tương ứng. Còn **cisco.ios.ios_facts** gửi lệnh phù hợp IOS qua network connection để xây dựng dữ liệu mạng.

Một số thuộc tính thường được module facts công bố là:

| Biến facts điển hình | Nội dung |
| --- | --- |
| **ansible_net_hostname** | Hostname do thiết bị báo |
| **ansible_net_version** | Phiên bản network OS |
| **ansible_net_model** | Dòng/model thiết bị |
| **ansible_net_serialnum** | Serial number, nếu platform và quyền hỗ trợ |
| **ansible_net_interfaces** | Dữ liệu interface nếu subset tương ứng được thu thập |

Những trường trên là **ví dụ về schema**, không bảo đảm mọi phiên bản IOS/collection đều trả đủ. Khi cần kiểm tra interface, có thể dùng subset/resource module được collection hỗ trợ; nên chọn đúng nhóm facts, tránh **gather_subset: all** trên hàng trăm thiết bị khi không cần thiết.

### Dùng facts để phát hiện sai inventory

Ví dụ hostname trả về khác với tên mong đợi:

~~~yaml
- name: Kiểm tra hostname thiết bị
  ansible.builtin.assert:
    that:
      - device_facts.ansible_facts.ansible_net_hostname is defined
      - device_facts.ansible_facts.ansible_net_hostname == inventory_hostname
    fail_msg: >-
      Hostname thực tế không khớp inventory.
      Dừng để kiểm tra địa chỉ quản trị hoặc quy ước đặt tên.
~~~

Điều kiện này chỉ phù hợp nếu tổ chức quy định **inventory_hostname bằng hostname trên thiết bị**. Nếu inventory dùng alias, hãy so sánh với một biến **expected_device_hostname** được quản lý độc lập.

Cần thận trọng khi in serial, địa chỉ quản trị, topology hoặc toàn bộ facts: chúng không nhất thiết là mật khẩu, nhưng vẫn có thể thuộc dữ liệu hạ tầng nhạy cảm.

## 5. Sao lưu running-config bằng cisco.ios.ios_config

Đối với IOS/IOS XE, module **cisco.ios.ios_config** hỗ trợ **backup: true**, giúp thu thập cấu hình đang chạy và lưu thành file trên **control node**. Một thao tác backup không yêu cầu người dùng tự viết lệnh **show running-config** rồi copy stdout.

Ví dụ cơ bản:

~~~yaml
---
- name: Sao lưu running-config thiết bị IOS
  hosts: ios
  gather_facts: false

  tasks:
    - name: Sao lưu cấu hình hiện tại
      cisco.ios.ios_config:
        backup: true
      register: backup_result
      no_log: true
~~~

Khi không chỉ định nơi lưu, module thường dùng thư mục backup mặc định theo ngữ cảnh playbook/role. Để phục vụ kiểm toán, nên khai báo **backup_options.dir** và **backup_options.filename** rõ ràng.

~~~yaml
- name: Lưu running-config có tên nhất quán
  cisco.ios.ios_config:
    backup: true
    backup_options:
      dir: "{{ playbook_dir }}/artifacts/device-config/{{ inventory_hostname }}"
      filename: "running-{{ change_id }}.cfg"
  register: backup_result
  no_log: true
~~~

**backup_options.dir** là nơi lưu **trên control node**, không phải đường dẫn trên switch/router. File được tạo có thể chứa local usernames, chuỗi xác thực, SNMP community, khóa hoặc dữ liệu cấu hình nhạy cảm. Để hạn chế rủi ro:

- Dùng thư mục có quyền truy cập chỉ dành cho tài khoản vận hành.
- Chạy Ansible với chính sách file permission/umask phù hợp, và điều chỉnh mode của file backup sau khi tạo.
- Không đưa backup thành artifact CI công khai hoặc tự động commit plaintext vào Git.
- Dùng tên có **host + mã thay đổi/phiên backup**; hạn chế ghi đè bản cũ.
- Kiểm tra checksum và chính sách lưu trữ mã hóa, vòng đời lưu giữ, phương án phục hồi.

### Backup trước và sau thay đổi

Cần phân biệt:

1. **Pre-change backup:** chạy trước khi tác động lên thiết bị, phục vụ đối chiếu và quy trình khôi phục.
2. **Post-change backup:** sau khi đã áp dụng và xác nhận cấu hình đúng, chụp thêm trạng thái mới để tạo bằng chứng thay đổi.

Sử dụng tên file khác nhau, chẳng hạn **pre-CHG123.cfg** và **post-CHG123.cfg**. Nếu dùng lại đúng tên file, có thể ghi đè mất snapshot trước thay đổi. Nếu một deployment thay đổi đồng thời nhiều host, cần lưu mỗi host vào thư mục riêng và có mã chạy duy nhất.

**Chú ý:** **backup: true** lưu dữ liệu cấu hình; nó không tự kiểm tra cấu hình mới đúng, không tự tạo một restore point atomic và cũng không đồng nghĩa lưu running-config vào startup-config trên thiết bị.

## 6. Playbook tổng hợp: thu facts, backup, kiểm chứng artifact

Ví dụ **collect-and-backup.yml** sau kết hợp các bước trước thành một quy trình có kiểm tra kết quả. **change_id** là mã chạy phải duy nhất trong thư mục backup để tránh ghi đè. Với môi trường thật, nên lấy nó từ change request/CI run và kiểm tra tính duy nhất.

~~~yaml
# collect-and-backup.yml
---
- name: Inventory snapshot và backup thiết bị IOS
  hosts: ios
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    change_id: "CHG-DEMO-001"
    backup_root: "{{ playbook_dir }}/artifacts/device-config"

  tasks:
    - name: Kiểm tra mã thay đổi hợp lệ
      ansible.builtin.assert:
        that:
          - change_id is string
          - change_id is match('^[A-Za-z0-9._-]+$')
          - change_id | length > 0
        fail_msg: change_id chỉ được chứa chữ, số, dấu chấm, gạch ngang hoặc gạch dưới.

    - name: Tạo thư mục backup riêng cho thiết bị trên control node
      ansible.builtin.file:
        path: "{{ backup_root }}/{{ inventory_hostname }}"
        state: directory
        mode: '0700'
      delegate_to: localhost
      become: false

    - name: Ngăn ghi đè file backup của một lượt chạy cũ
      ansible.builtin.stat:
        path: "{{ backup_root }}/{{ inventory_hostname }}/running-{{ change_id }}.cfg"
      register: previous_backup
      delegate_to: localhost
      become: false

    - name: Yêu cầu mã chạy chưa được dùng
      ansible.builtin.assert:
        that:
          - not previous_backup.stat.exists
        fail_msg: File backup với change_id này đã tồn tại, cần dùng mã mới.

    - name: Thu thập facts thiết bị
      cisco.ios.ios_facts:
        gather_subset:
          - min
          - hardware
      register: device_facts

    - name: Sao lưu running-config về control node
      cisco.ios.ios_config:
        backup: true
        backup_options:
          dir: "{{ backup_root }}/{{ inventory_hostname }}"
          filename: "running-{{ change_id }}.cfg"
      register: backup_result
      no_log: true

    - name: Xác nhận module đã trả đường dẫn backup
      ansible.builtin.assert:
        that:
          - backup_result.backup_path is defined
          - backup_result.backup_path | length > 0
        fail_msg: Không nhận được backup_path; cần kiểm tra module và quyền truy cập.

    - name: Giới hạn quyền của file backup
      ansible.builtin.file:
        path: "{{ backup_result.backup_path }}"
        state: file
        mode: '0600'
      delegate_to: localhost
      become: false

    - name: Kiểm tra file backup trên control node
      ansible.builtin.stat:
        path: "{{ backup_result.backup_path }}"
        checksum_algorithm: sha256
        get_checksum: true
      register: backup_stat
      delegate_to: localhost
      become: false

    - name: Xác nhận backup tồn tại, có dữ liệu và checksum
      ansible.builtin.assert:
        that:
          - backup_stat.stat.exists
          - backup_stat.stat.isreg
          - backup_stat.stat.size > 0
          - backup_stat.stat.checksum is defined
        fail_msg: Backup không hợp lệ, không được coi là đã hoàn tất.

    - name: Lưu manifest với metadata không chứa bản cấu hình
      ansible.builtin.copy:
        dest: "{{ backup_root }}/{{ inventory_hostname }}/manifest-{{ change_id }}.json"
        mode: '0600'
        content: "{{ backup_manifest | to_nice_json }}\n"
      vars:
        backup_manifest:
          schema_version: 1
          change_id: "{{ change_id }}"
          inventory_host: "{{ inventory_hostname }}"
          network_os: "cisco.ios.ios"
          device_hostname: "{{ device_facts.ansible_facts.ansible_net_hostname | default('unknown') }}"
          os_version: "{{ device_facts.ansible_facts.ansible_net_version | default('unknown') }}"
          config_kind: "running-config"
          backup_filename: "running-{{ change_id }}.cfg"
          backup_sha256: "{{ backup_stat.stat.checksum }}"
          backup_bytes: "{{ backup_stat.stat.size }}"
          status: "verified"
      delegate_to: localhost
      become: false

    - name: Báo kết quả đã lọc thông tin nhạy cảm
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          backup_file: "running-{{ change_id }}.cfg"
          backup_size: "{{ backup_stat.stat.size }}"
          checksum_sha256: "{{ backup_stat.stat.checksum }}"
          result: verified
~~~

**Đọc quy trình:** các task tạo thư mục, kiểm tra file, đặt quyền, tính checksum và ghi manifest được **delegate_to: localhost** để chạy trên control node. Task **ios_facts** và **ios_config** chạy qua kết nối mạng tới thiết bị. **serial: 1** giảm số phiên thiết bị được xử lý đồng thời trong ví dụ; mức song song thực tế phải phụ thuộc giới hạn thiết bị và hệ thống quản trị.

**any_errors_fatal: true** là một lựa chọn để dừng theo phạm vi play khi có lỗi, phù hợp kịch bản thay đổi có kiểm soát. Với lịch sao lưu định kỳ trên hàng trăm thiết bị, có thể chọn chính sách tiếp tục các host độc lập và tổng hợp lỗi riêng; không nên tự coi mọi job backup là atomic.

Phần manifest là tài liệu truy vết backup: tên host, mã lượt chạy, network OS, phiên bản, checksum và kích thước. Một file đã tồn tại, không rỗng và có checksum **chỉ chứng minh đã thu được dữ liệu**; muốn khẳng định nó đầy đủ hoặc khôi phục được, cần thêm kiểm tra nội dung/khả năng restore theo quy trình vendor cụ thể.

### Những giới hạn của ví dụ

- Mã **CHG-DEMO-001** cố định chỉ phù hợp một lần chạy minh họa. Các lượt chạy sau cần mã duy nhất; không tự xóa bản backup cũ.
- Bước kiểm tra tên file giúp tránh ghi đè thông thường, nhưng không thay thế khóa/atomic write nếu nhiều pipeline cùng sử dụng **change_id** trên một host. Với môi trường đồng thời, cần cơ chế cấp ID và lưu artifact an toàn.
- **backup_path** là giá trị do module trả về trên các phiên bản hỗ trợ backup; nếu module/collection đổi API, phải kiểm tra contract trước khi sử dụng.
- Không gửi bản cấu hình vào **debug**, manifest hoặc output CI. **no_log** giúp giảm việc ghi dữ liệu nhạy cảm trong log task, nhưng vẫn cần bảo vệ artifact khi lưu trữ và sao lưu.
- Việc áp dụng **file mode 0600** sau bước backup không thay thế **umask 077** hoặc policy quyền của control node trong khoảng thời gian file vừa được tạo.

## 7. Thực thi kiểm tra trước khi kết nối và sao lưu

Từ thư mục project, xác nhận danh sách thiết bị:

~~~bash
# Xem host và nhóm trong inventory
ansible-inventory -i inventories/lab/hosts.yml --graph --vault-id net@prompt

# Liệt kê các host playbook sẽ xử lý
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml --list-hosts --vault-id net@prompt

# Kiểm tra cú pháp playbook và module có thể phân giải
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml --syntax-check --vault-id net@prompt
~~~

Sau khi đã xác nhận đúng host, có quyền kết nối, thiết lập nơi lưu an toàn, chạy trên một thiết bị canary:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml \
  --limit ios-sw01 \
  --vault-id net@prompt
~~~

Nếu canary thành công, mở rộng:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml \
  --vault-id net@prompt
~~~

Để chạy lặp lại trên toàn bộ thiết bị, **phải thay change_id bằng ID mới** hoặc dùng một nguồn ID do pipeline truyền vào. Nếu chạy lại ví dụ nguyên trạng, playbook sẽ cố ý FAIL khi thấy file cũ.

**Không nên mặc định dùng --check như một bằng chứng đã sao lưu.** Check mode có thể mô phỏng hoặc bỏ qua thao tác tùy module; sau khi chạy với **--check**, cần xác nhận file artifact có thực sự được tạo hay không. Với yêu cầu backup, tiêu chí chính là file thật, checksum, nơi lưu và khả năng mở đọc/khôi phục trong môi trường kiểm soát.

## 8. Sao lưu qua lệnh CLI khi nền tảng không có workflow backup tương ứng

Không phải thiết bị nào cũng có module **\*_config** hỗ trợ tùy chọn **backup** giống IOS. Với nền tảng dùng network_cli, có thể dùng module **ansible.netcommon.cli_command** để đọc lệnh hiển thị cấu hình thích hợp, rồi lưu stdout vào file trên control node. Đây là **phương án thay thế**, không phải lý do để bỏ qua module network collection nếu đã có chức năng chuyên dụng.

Ví dụ cách đọc output trên IOS:

~~~yaml
- name: Đọc running-config qua CLI
  ansible.netcommon.cli_command:
    command: show running-config
  register: running_config_output
  no_log: true
~~~

Muốn lưu lại, cần tạo thư mục an toàn rồi dùng **ansible.builtin.copy** với **delegate_to: localhost** và **content: "{{ running_config_output.stdout }}"**, đặt quyền 0600 và **no_log: true**. Cần kiểm tra chuỗi output có đầy đủ hay bị phân trang, cắt ngắn, thêm ký tự điều khiển hoặc header bất thường; tùy thiết bị có thể cần disable pagination trước khi lấy cấu hình.

**Quan trọng:** Không tự động áp dụng lệnh **show running-config** cho tất cả vendor. Một thiết bị khác có cú pháp, cơ chế phân quyền và định dạng backup riêng; một số chỉ cung cấp cấu hình qua NETCONF, HTTPAPI hoặc API management.

Có thể tham khảo các module fact tương ứng để hiểu cách chọn platform:

| Hệ thiết bị | Module facts ví dụ | Ghi chú |
| --- | --- | --- |
| Cisco IOS/IOS XE | **cisco.ios.ios_facts** | Ví dụ chính của bài |
| Cisco NX-OS | **cisco.nxos.nxos_facts** | Kiểm tra connection và backup của NX-OS |
| Arista EOS | **arista.eos.eos_facts** | Kiểm tra phiên bản EOS và collection tương ứng |
| Juniper Junos | **junipernetworks.junos.junos_facts** | Thường dùng connection NETCONF và cơ chế backup khác |

Tên và tính năng cụ thể phải được xác nhận với collection/phiên bản đang cài; không suy rằng schema facts và thông số backup của mọi module giống nhau.

## 9. Bảo vệ dữ liệu nhạy cảm và quản lý backup an toàn

**Running-config thường là dữ liệu nhạy cảm.** Nó có thể chứa địa chỉ nội bộ, hostname, cộng đồng SNMP, chính sách firewall, user account, các chuỗi xác thực hoặc cấu hình chứa secret có thể giải mã/khai thác theo hình thức khác. Đôi khi thiết bị chỉ lưu hash của password, nhưng không có nghĩa cấu hình được phép công khai.

| Rủi ro | Kiểm soát đề xuất |
| --- | --- |
| Password SSH/enable lưu trong Git | Ansible Vault hoặc secret manager, credential theo môi trường |
| Running-config được in ra stdout | Không dùng debug full output, đặt **no_log** khi backup |
| Backup nằm ở thư mục chia sẻ công khai | Folder mode 0700, file 0600, lưu trữ mã hóa và phân quyền đọc |
| CI upload artifact toàn bộ | Chỉ lưu artifact ở kho kiểm soát, cấp quyền và thời hạn lưu giữ |
| Backup bị sửa hoặc ghi đè | Định danh lượt chạy, checksum, policy bất biến/versioning |
| Mất khóa/thiết bị và cần khôi phục | Lưu backup và khóa giải mã theo quy trình phục hồi riêng |
| Có thay đổi ngoài Ansible | Định kỳ đo lại checksum, diff được kiểm duyệt, phát hiện drift |
| Xóa snapshot quá sớm | Chính sách retention theo yêu cầu audit và khả năng rollback |
| Backup file nằm trên máy không đáng tin | Dùng control node/runner được harden và giám sát truy cập |

### Checksum không thay thế kiểm chứng cấu hình

SHA-256 giúp phát hiện thay đổi byte giữa hai artifact. Nếu hai backup khác checksum, cần biết nguyên nhân: thay đổi cấu hình thực sự, thứ tự dòng, comment, timestamp hoặc metadata do thiết bị đưa vào. Nếu checksum giống nhau, nội dung bytes giống nhau trong phạm vi thuật toán băm, nhưng điều đó không chứng minh routing đang ổn hoặc mọi phiên SSH đều thành công.

Không công bố hash của dữ liệu chứa bí mật có entropy thấp vào nơi công khai nếu chính sách coi đó là rủi ro; metadata và checksum cũng cần phân quyền theo yêu cầu tổ chức.

### Có nên commit file backup vào Git?

Đối với cấu hình thiết bị mạng thật, **không nên commit bản running-config plaintext** vào kho chia sẻ chỉ vì muốn dễ xem diff. Git giữ lịch sử, dễ nhân bản và khó xóa hoàn toàn bí mật đã lộ. Nếu tổ chức cần quản lý phiên bản cấu hình, dùng kho backup chuyên dụng, mã hóa khi lưu trữ, phân quyền, retention và cơ chế đối chiếu đã che secrets.

**Ansible Vault** có thể mã hóa dữ liệu nhạy cảm được lưu cùng Ansible, nhưng không tự áp dụng mã hóa cho artifact do **ios_config backup** tạo. Muốn mã hóa backup khi lưu, cần thêm bước hoặc hệ thống lưu trữ bảo mật riêng, phù hợp chính sách quản lý khóa.

## 10. Từ backup đến kiểm tra drift và chuẩn bị thay đổi

Một quy trình an toàn cho thiết bị mạng:

~~~mermaid
flowchart TD
    A[Chọn inventory và thiết bị mục tiêu] --> B[Xác minh OS, kết nối, quyền đọc]
    B --> C[Thu network facts]
    C --> D[Sao lưu running-config]
    D --> E{Artifact hợp lệ và bảo quản an toàn?}
    E -- Không --> F[Dừng và xử lý lỗi]
    E -- Có --> G[Đối chiếu baseline và kế hoạch thay đổi]
    G --> H[Áp dụng cấu hình có kiểm soát]
    H --> I[Kiểm tra trạng thái kết nối và dịch vụ mạng]
    I --> J[Sao lưu hậu thay đổi bằng tên mới]
    J --> K[Ghi change ID, checksum, kết quả xác minh]
~~~

Bản backup có thể đóng vai trò mốc trước thay đổi, nhưng còn cần:

- **Kiểm tra phạm vi:** đúng host, site, loại thiết bị và nhóm chức năng.
- **Kiểm tra khác biệt dự kiến:** trước khi cấu hình, dùng cơ chế diff/check phù hợp với network module đang chọn; không coi hỗ trợ check mode là đồng nhất giữa mọi thiết bị.
- **Kiểm tra liên thông:** thay đổi SSH, quản trị, VLAN/routing hay ACL có thể làm mất kết nối đến chính thiết bị đang cấu hình.
- **Đường khôi phục ngoài băng (OOB):** có quyền truy cập console hoặc đường quản trị độc lập nếu thao tác có nguy cơ cắt kết nối.
- **Phương án rollback theo vendor:** không giả định một file running-config có thể được đẩy ngược và khôi phục nguyên trạng trên mọi firmware; cần thử cách restore trước.
- **Hậu kiểm:** interface, neighbor, route, reachability, dịch vụ hoặc trạng thái chính xác mà thay đổi tác động.

Để so sánh hai bản cấu hình, có thể dùng công cụ diff trong một môi trường hạn chế quyền, nhưng hãy **lọc dữ liệu nhạy cảm** trước khi dán vào ticket hoặc review công khai. Những thay đổi không mong đợi nên được xác minh nguyên nhân thay vì tự động ghi đè theo baseline.

## 11. Lỗi thường gặp khi thu facts và backup

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Timeout khi SSH | Địa chỉ quản trị sai, ACL, routing, port SSH, quá tải thiết bị | Kiểm tra inventory, đường mạng, SSH và giới hạn kết nối |
| Prompt không nhận diện được | Sai **ansible_network_os**, firmware/prompt không tương thích | Kiểm tra platform, plugin và collection version |
| Lỗi privilege khi đọc config | Tài khoản thiếu quyền hoặc enable secret sai | Cấp quyền tối thiểu phù hợp, xem cấu hình become |
| **gather_facts: true** lỗi như host Linux | Gọi cơ chế setup không phù hợp network device | Tắt gather_facts và dùng module network facts |
| Facts thiếu model/interface | Subset chưa được lấy, platform không cung cấp | Chọn subset phù hợp, xử lý trường thiếu rõ ràng |
| Backup ghi sai tên thiết bị | Inventory alias hoặc ansible_host sai | So sánh facts hostname với baseline, ghi cả inventory_hostname |
| Backup file rỗng hoặc bị cắt | CLI bị phân trang, session timeout, module/transport lỗi | Kiểm tra size, checksum, nội dung và cảnh báo module |
| Backup trước thay đổi bị ghi đè | Dùng lại filename/change_id | Tạo ID duy nhất và cơ chế ngăn ghi đè |
| Backup xuất hiện trong CI logs | In stdout config hoặc debug register | no_log và giới hạn artifact/logging |
| Backup đúng nhưng không thể restore | Không thử quy trình khôi phục, sai loại config | Lập kế hoạch restore riêng và thử trong lab |
| Bản backup đã cũ | Có thay đổi ngoài Ansible sau thời điểm chụp | Thu snapshot mới trước một thay đổi tiếp theo |
| Lệnh --check chạy xong nhưng không thấy backup | Module không thực thi thao tác trong check mode | Chạy backup thật và xác nhận artifact |
| Có khác biệt giữa running/startup | Chưa lưu thay đổi vào startup-config | Ghi rõ loại cấu hình, kiểm tra chính sách lưu cấu hình |

## 12. Bài tập thực hành

**Bài 1 – Facts hay cấu hình?** Cho ba yêu cầu: kiểm tra phiên bản IOS, lưu toàn bộ running-config trước bảo trì, và xác định một cổng đang up/down. Hãy chọn loại dữ liệu/module phù hợp và giải thích giới hạn của từng phép đo.

**Bài 2 – Thiết kế inventory.** Viết inventory cho ba thiết bị IOS ở hai site; dùng group vars để đặt connection và network OS, dùng host vars để lưu địa chỉ quản trị. Chỉ ra cách cung cấp password/enable secret mà không ghi plaintext vào Git.

**Bài 3 – Thu thập facts có chọn lọc.** Viết task lấy **min** và **hardware** rồi in hostname, model, phiên bản OS. Thêm điều kiện kiểm tra loại hệ điều hành hoặc hostname dựa trên baseline được duyệt trước khi backup.

**Bài 4 – Backup tránh ghi đè.** Với hai lượt bảo trì **CHG001** và **CHG002**, thiết kế đường dẫn/thư mục cho từng thiết bị và mỗi lượt. Tính checksum sau backup và chỉ đánh dấu hoàn tất khi file tồn tại, không rỗng và có mã lượt chạy phù hợp.

**Bài 5 – Phát hiện rủi ro secrets.** Một người thêm task debug toàn bộ **backup_result** và upload thư mục backup làm public CI artifact. Nêu các rủi ro, giải pháp hạn chế log, quyền file, lưu trữ mã hóa và retention.

**Bài 6 – Giải thích độ lệch.** Running-config và startup-config trên một router khác nhau sau thao tác cấu hình. Hãy giải thích nguyên nhân, bản nào cần sao lưu theo mục đích rollback, và vì sao phải mô tả rõ thao tác lưu trạng thái trên thiết bị.

**Bài 7 – Chuẩn bị rollback.** Một thay đổi ACL có nguy cơ cắt SSH từ control node. Lập quy trình gồm kiểm tra đường quản trị, backup trước thay đổi, xác nhận kết nối sau thay đổi và phương án console/OOB nếu không thể tự động revert.

## 13. Ghi nhớ khi vận hành nhiều thiết bị

- **Facts mô tả thiết bị**; **backup bảo toàn bản cấu hình** tại thời điểm thu thập. Cần cả hai để có bối cảnh và dấu vết.
- Với IOS/IOS XE, dùng **ansible.netcommon.network_cli** và **cisco.ios.ios_facts** để thu thông tin, **cisco.ios.ios_config backup: true** để lưu running-config.
- Tổ chức inventory và Vault cho đúng platform, quyền truy cập và nhóm host; không đưa credential hoặc running-config plaintext vào log.
- Tên file backup phải xác định **thiết bị, mã lượt chạy và loại snapshot**. Chỉ xác nhận hoàn tất sau khi kiểm tra artifact có dữ liệu và checksum.
- Backup là điều kiện hỗ trợ rollback, **không phải một lệnh restore dùng chung cho mọi hãng thiết bị**. Cần thử quy trình khôi phục và duy trì đường quản trị an toàn.
- Trước khi thay đổi hàng loạt, chạy kiểm tra trên một thiết bị canary, xác nhận health/network behavior, rồi mở rộng theo từng nhóm với bản backup trước và sau thay đổi.

Kết hợp facts, sao lưu, kiểm tra artifact và vận hành có kiểm soát giúp Ansible quản lý cấu hình thiết bị mạng nhất quán, truy vết được lịch sử và giảm rủi ro khi thay đổi hạ tầng nhiều thiết bị.
