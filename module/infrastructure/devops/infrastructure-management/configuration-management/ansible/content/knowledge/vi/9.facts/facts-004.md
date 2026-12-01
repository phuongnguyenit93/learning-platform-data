# Sử dụng facts để điều chỉnh tác vụ theo hệ điều hành trong Ansible

Một playbook thường được áp dụng cho nhiều máy có hệ điều hành khác nhau. Nhóm máy web có thể gồm Ubuntu, Debian, Rocky Linux hoặc Red Hat Enterprise Linux (RHEL). Cùng là yêu cầu “cài đặt và khởi động dịch vụ”, nhưng **trình quản lý gói, tên dịch vụ, đường dẫn cấu hình và phiên bản phần mềm** có thể khác nhau. Nếu playbook luôn gọi `apt` hoặc mặc định mọi máy đều có đường dẫn `/etc/debian_version`, những host khác hệ điều hành sẽ thất bại hoặc bị cấu hình sai.

Ansible cung cấp **facts** — thông tin mô tả trạng thái và đặc điểm của host được thu thập qua các module. Facts về hệ điều hành giúp playbook **đưa ra quyết định dựa trên dữ liệu host thực tế**: chọn module cài đặt gói, chọn tên dịch vụ, đặt template đúng đường dẫn hoặc từ chối hệ điều hành chưa được hỗ trợ. Bài học này tập trung vào cách sử dụng facts để điều chỉnh tác vụ trong một hệ thống vận hành nhiều máy, kết hợp inventory, playbook, điều kiện `when`, Jinja2, role và kiểm tra thay đổi trước khi triển khai.

## 1. Facts là gì? Khác gì với biến inventory?

**Facts** là những thông tin mà Ansible có thể lấy từ host, thường trong giai đoạn `gather_facts` đầu mỗi play. Trên hệ thống Linux thông dụng, `ansible.builtin.setup` cung cấp phần lớn facts: họ hệ điều hành, bản phân phối, phiên bản, kiến trúc CPU, giao diện mạng, thông tin bộ nhớ và nhiều dữ liệu khác.

**Biến inventory** là dữ liệu do người vận hành hoặc một nguồn inventory khai báo, chẳng hạn `ansible_host`, `ansible_user`, `app_environment` hoặc `app_port`. Chúng nói Ansible nên kết nối tới đâu và cấu hình ứng dụng thế nào. Facts mô tả những gì Ansible quan sát được từ máy đích tại thời điểm thu thập.

| Nguồn | Ví dụ | Cách xuất hiện |
| --- | --- | --- |
| Inventory / group vars | `ansible_host: 192.0.2.11`, `app_environment: staging` | Do người quản trị hoặc inventory plugin cung cấp |
| Facts hệ điều hành | `ansible_facts['os_family']`, `ansible_facts['distribution']` | Thu thập từ host, thường qua `gather_facts` |
| Biến do playbook tính toán | `service_name`, `config_path` | `vars`, `set_fact`, role hoặc template |
| Kết quả task | `package_result['changed']` | Module trả về và lưu qua `register` |

Ví dụ, inventory có thể khai báo một máy là `web01`, nhưng host thực tế đang chạy Ubuntu. Sau khi thu thập facts, Ansible có thể biết máy đó thuộc họ `Debian`, sử dụng bản phân phối `Ubuntu` và có phiên bản cụ thể. Playbook sẽ dựa vào dữ liệu đó để chọn cách triển khai phù hợp.

> Facts phụ thuộc quyền truy cập, khả năng chạy module và dữ liệu thực tế trên máy. Chúng có thể thiếu, cũ hoặc không đại diện đầy đủ cho môi trường chạy trong container/chroot. Với thay đổi quan trọng, kiểm tra thêm **điều kiện hoạt động thực tế** thay vì chỉ dựa vào tên hệ điều hành.

## 2. Nhóm facts liên quan đến hệ điều hành

Sau khi thu thập thành công, bạn thường truy cập facts bằng dictionary `ansible_facts`:

| Facts | Mục đích | Giá trị có thể gặp |
| --- | --- | --- |
| `ansible_facts['os_family']` | Xác định họ hệ điều hành để chọn nhánh xử lý chung | `Debian`, `RedHat` |
| `ansible_facts['distribution']` | Xác định bản phân phối cụ thể | `Ubuntu`, `Debian`, `Rocky`, `RedHat` |
| `ansible_facts['distribution_version']` | Xem phiên bản phân phối đầy đủ | Ví dụ `22.04` hoặc `9.4` |
| `ansible_facts['distribution_major_version']` | So sánh nhánh phiên bản lớn | `22`, `9` |
| `ansible_facts['system']` | Nhận diện hệ điều hành nền tảng | `Linux`, `FreeBSD` |
| `ansible_facts['architecture']` | Kiến trúc máy đích | `x86_64`, `aarch64` |
| `ansible_facts['pkg_mgr']` | Gợi ý trình quản lý gói được nhận diện | `apt`, `dnf` |
| `ansible_facts['service_mgr']` | Gợi ý trình quản lý dịch vụ | `systemd`, `sysvinit` |
| `ansible_facts['python']` | Thông tin Python được dùng trên máy đích | Dictionary chứa thông tin phiên bản, executable |

Đây là **ví dụ giá trị**, không phải kết quả bắt buộc cho mọi bản phân phối, phiên bản Ansible hay hệ thống. Chẳng hạn Ubuntu có `os_family = Debian` nhưng `distribution = Ubuntu`; Rocky Linux thường thuộc họ `RedHat` nhưng tên phân phối là `Rocky`.

### Chọn mức độ phân nhánh nào?

- Nếu **hai bản phân phối dùng cùng cơ chế**, ví dụ Debian và Ubuntu đều sử dụng APT, điều kiện theo `os_family` có thể đủ.
- Nếu **tên gói, dịch vụ hoặc đường dẫn khác nhau theo distro**, kiểm tra `distribution` hoặc sử dụng bảng ánh xạ riêng.
- Nếu một cách cấu hình **chỉ có từ phiên bản nhất định**, xét thêm `distribution_major_version` hoặc dữ liệu tương thích cụ thể.
- Nếu hành vi phụ thuộc **trình quản lý gói/dịch vụ thực sự**, có thể cần xem `pkg_mgr` / `service_mgr` hoặc kiểm tra khả năng tương ứng, không chỉ suy từ họ OS.

Nên phân nhánh **ở mức đủ cụ thể để chính xác**. Phân nhánh quá rộng có thể bỏ sót ngoại lệ; phân nhánh từng phiên bản dù logic giống hệt sẽ làm playbook khó bảo trì.

## 3. Thu thập và xem facts trước khi viết điều kiện

### 3.1. Thu thập tự động ở đầu play

Theo mặc định, Ansible thường thu thập facts khi bắt đầu mỗi play:

```yaml
---
- name: Quan sát facts của nhóm máy Linux
  hosts: linux
  gather_facts: true

  tasks:
    - name: In một số facts về hệ điều hành
      ansible.builtin.debug:
        msg:
          - "OS family: {{ ansible_facts['os_family'] }}"
          - "Distribution: {{ ansible_facts['distribution'] }}"
          - "Version: {{ ansible_facts['distribution_version'] }}"
          - "Package manager: {{ ansible_facts['pkg_mgr'] }}"
```

`gather_facts: true` yêu cầu Ansible thu thập dữ liệu trước khi thực hiện các task trong `tasks`. Trên host Linux, việc này thường cần kết nối được và có môi trường thực thi module tương thích, bao gồm Python cho nhiều module. Nếu thu thập facts thất bại, những task cần facts sẽ không có dữ liệu mong đợi.

Với nhóm `linux`, bạn phải có inventory đã khai báo group đó hoặc đổi `hosts: linux` thành tên group thực tế.

### 3.2. Dùng lệnh ad hoc để khảo sát facts

Trước khi sửa playbook, có thể gọi module `setup` trên một host thử nghiệm:

```bash
ansible -i inventories/lab/hosts.yml linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*' \
  --limit web01
```

Lệnh này lọc những facts mà module trả về có tên bắt đầu bằng `ansible_distribution`. Muốn xem đúng họ hệ điều hành:

```bash
ansible -i inventories/lab/hosts.yml linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_os_family' \
  --limit web01
```

Kết quả của module `setup` thường chứa các khóa ở dạng `ansible_os_family` hoặc `ansible_distribution` **bên trong kết quả facts**. Khi dùng trong playbook, cách truy cập có namespace rõ ràng là `ansible_facts['os_family']` hoặc `ansible_facts['distribution']`.

Chỉ khảo sát facts trên máy được phép quản lý. Một số facts có thể chứa IP, tên thiết bị, biến môi trường hoặc chi tiết hạ tầng nội bộ; không đưa output đầy đủ vào log công khai.

### 3.3. Thu thập có chọn lọc khi cần

Việc gom toàn bộ facts trên một fleet lớn tốn thời gian và có thể cung cấp nhiều dữ liệu hơn playbook cần. Với dữ liệu OS cơ bản, có thể dùng tập facts tối thiểu:

```yaml
---
- name: Thu thập nhóm facts cơ bản
  hosts: linux
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: Hiển thị họ OS
      ansible.builtin.debug:
        msg: "Họ hệ điều hành: {{ ansible_facts['os_family'] }}"
```

`gather_subset` dùng để điều chỉnh nhóm dữ liệu thu thập. Tập `min` thường cung cấp thông tin hệ điều hành cơ bản; nếu playbook cần những facts ngoài subset đang dùng, phải mở rộng lựa chọn và kiểm chứng giá trị thực tế.

Một cách khác là **tắt thu thập tự động** và gọi `setup` đúng nơi cần:

```yaml
---
- name: Thu thập facts ở thời điểm được kiểm soát
  hosts: linux
  gather_facts: false

  tasks:
    - name: Lấy facts tối thiểu
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - min

    - name: Xác nhận họ OS
      ansible.builtin.debug:
        var: ansible_facts['os_family']
```

Ví dụ thứ hai phù hợp khi cần quyết định thời điểm và phạm vi thu thập. Với playbook đơn giản, `gather_facts: true` thường rõ ràng hơn.

## 4. Dùng `when` để chọn task theo hệ điều hành

Một điều kiện trong Ansible được viết bằng từ khóa `when`. **Không bao biểu thức trong `{{ ... }}`** vì `when` đã nhận biểu thức Jinja2.

### 4.1. Phân nhánh theo họ OS

Ví dụ thực hiện đúng module quản lý gói cho hai nhóm Linux:

```yaml
---
- name: Ví dụ chọn module cài đặt theo họ OS
  hosts: linux
  become: true
  gather_facts: true

  tasks:
    - name: Cài curl trên Debian/Ubuntu
      ansible.builtin.apt:
        name: curl
        state: present
      when: ansible_facts['os_family'] == 'Debian'

    - name: Cài curl trên họ RedHat có DNF
      ansible.builtin.dnf:
        name: curl
        state: present
      when: ansible_facts['os_family'] == 'RedHat'
```

Ví dụ giả định các máy thuộc họ RedHat có DNF khả dụng và đã cấu hình kho gói; điều này **không đúng với mọi phiên bản/hệ điều hành trong họ RedHat**. Trên hệ cũ có YUM hoặc môi trường tối giản, cần sử dụng module phù hợp. Mỗi task `when` được xét trên từng host bằng facts của chính host đó: task không thỏa điều kiện sẽ được báo là `skipped`.

**Điểm cần chú ý:** playbook trên không có task xử lý các họ OS khác. Nếu inventory vô tình chứa máy không thuộc Debian/RedHat, cả hai task có thể bị skip mà lượt chạy trông vẫn thành công. Khi phạm vi hỗ trợ có giới hạn, nên **kiểm tra và dừng rõ ràng** trước khi thao tác.

### 4.2. Kiểm tra tiền điều kiện bằng `assert`

```yaml
pre_tasks:
  - name: Chỉ chấp nhận họ OS đã kiểm thử
    ansible.builtin.assert:
      that:
        - ansible_facts['os_family'] in ['Debian', 'RedHat']
      fail_msg: "Họ OS chưa được kiểm thử cho playbook này"
```

Đặt đoạn trên trong play có `gather_facts: true` sẽ khiến host không nằm trong danh sách hỗ trợ dừng với thông báo có ý nghĩa. Nếu cần kiểm tra DNF, phiên bản tối thiểu hoặc gói có sẵn, thêm điều kiện phù hợp với thiết kế thực tế.

### 4.3. Phân nhánh theo distro hoặc phiên bản

Nếu chỉ áp dụng một task cho Ubuntu:

```yaml
- name: Chạy tác vụ riêng cho Ubuntu
  ansible.builtin.debug:
    msg: "Đây là Ubuntu"
  when: ansible_facts['distribution'] == 'Ubuntu'
```

Một yêu cầu theo phiên bản lớn, ví dụ Ubuntu từ phiên bản major 22 trở lên:

```yaml
- name: Áp dụng nhánh dành cho Ubuntu phiên bản đã kiểm thử
  ansible.builtin.debug:
    msg: "Đang dùng nhánh Ubuntu 22+"
  when:
    - ansible_facts['distribution'] == 'Ubuntu'
    - ansible_facts['distribution_major_version'] | int >= 22
```

`distribution_major_version` thường được lưu dưới dạng chuỗi. Filter `| int` tránh so sánh chuỗi từ điển như `'9' > '10'`. Ví dụ chỉ minh họa **cú pháp điều kiện**; trước khi chấp nhận Ubuntu 22+, cần kiểm tra phiên bản thật sự được hỗ trợ và những khác biệt của phần mềm đang cấu hình.

Khi cần so sánh phiên bản đầy đủ, dùng test `version` của Ansible với dữ liệu thích hợp thay vì tự chia chuỗi bằng dấu chấm:

```yaml
when:
  - ansible_facts['distribution'] == 'Ubuntu'
  - ansible_facts['distribution_version'] is version('22.04', '>=')
```

Test này có ích với các phiên bản theo quy ước thông dụng; đối với định dạng phiên bản đặc biệt hoặc nhà phân phối thay đổi quy tắc, cần xác nhận cách so sánh phù hợp.

## 5. Cách đơn giản hóa: module đa nền tảng và bảng ánh xạ

Có hai chiến lược khi muốn chạy cùng một ý định trên nhiều OS:

1. **Module tổng quát**: dùng `ansible.builtin.package` thay vì tự chọn APT/DNF khi chỉ cần bảo đảm một gói hiện diện.
2. **Bảng ánh xạ (*mapping*)**: đặt tên gói, dịch vụ, file và template theo OS vào một dictionary; task dùng chung tra giá trị theo facts.

Ví dụ thông dụng với `package`:

```yaml
- name: Bảo đảm curl đã được cài trên host được hỗ trợ
  ansible.builtin.package:
    name: curl
    state: present
```

`package` là lớp trừu tượng cố gắng chọn trình quản lý gói thích hợp. Tuy nhiên, **tên gói có thể khác nhau**, kho gói có thể chưa cấu hình, và hành vi nâng cấp/cài đặt còn phụ thuộc backend. Module tổng quát không tự xóa hết khác biệt giữa các bản phân phối.

### Chọn tên dịch vụ bằng mapping

Dịch vụ đồng bộ thời gian `chrony` là ví dụ đơn giản: gói thường có tên `chrony`, nhưng tên service có thể là `chrony` trên Debian/Ubuntu và `chronyd` trên RHEL/Rocky. Tên và cách kích hoạt phải được kiểm chứng trên phiên bản OS được quản lý.

Đặt bảng ánh xạ trong play:

```yaml
vars:
  chrony_by_os_family:
    Debian:
      package: chrony
      service: chrony
    RedHat:
      package: chrony
      service: chronyd
```

Trong task, chọn giá trị theo facts:

```yaml
- name: Cài gói đồng bộ thời gian
  ansible.builtin.package:
    name: "{{ chrony_by_os_family[ansible_facts['os_family']]['package'] }}"
    state: present

- name: Đảm bảo dịch vụ đồng bộ thời gian hoạt động
  ansible.builtin.service:
    name: "{{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"
    state: started
    enabled: true
```

Bảng ánh xạ giúp **tách dữ liệu khác nhau theo OS khỏi logic thực thi chung**. Khi thêm một bản phân phối mới có khác biệt, bạn có thể thêm cấu hình tương ứng và bài kiểm tra phù hợp thay vì sao chép cả chuỗi task.

Với các thông số phụ thuộc **distro cụ thể**, có thể dùng mapping theo `ansible_facts['distribution']` thay vì `os_family`, hoặc mapping lồng theo family → distro → version nếu thật sự cần.

## 6. Playbook đầy đủ: cài và bật chrony trên Debian/RedHat

Ví dụ sau dùng cả facts, validation và bảng ánh xạ. Tạo file `playbooks/manage-chrony.yml`:

```yaml
---
- name: Duy trì dịch vụ đồng bộ thời gian trên Linux
  hosts: linux
  become: true
  gather_facts: true
  serial: 2

  vars:
    chrony_by_os_family:
      Debian:
        package: chrony
        service: chrony
      RedHat:
        package: chrony
        service: chronyd

  pre_tasks:
    - name: Xác minh họ hệ điều hành được hỗ trợ
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in chrony_by_os_family
        fail_msg: >-
          Không hỗ trợ họ OS {{ ansible_facts['os_family'] }}.
          Hãy bổ sung mapping và kiểm thử trước khi triển khai.

    - name: Hiển thị lựa chọn dành cho host
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "OS: {{ ansible_facts['distribution'] }} {{ ansible_facts['distribution_version'] }}"
          - "Package: {{ chrony_by_os_family[ansible_facts['os_family']]['package'] }}"
          - "Service: {{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"

  tasks:
    - name: Bảo đảm gói chrony có mặt
      ansible.builtin.package:
        name: "{{ chrony_by_os_family[ansible_facts['os_family']]['package'] }}"
        state: present

    - name: Bảo đảm chrony đang chạy và tự khởi động
      ansible.builtin.service:
        name: "{{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"
        state: started
        enabled: true
```

### Vì sao playbook được tổ chức như vậy?

- `gather_facts: true` tạo dữ liệu đầu vào trước khi `assert` và các task truy cập `ansible_facts`.
- `pre_tasks` kiểm tra họ OS nằm trong mapping. Host chưa hỗ trợ thất bại với thông báo rõ ràng, tránh “thành công” giả do tất cả task đều bị skip.
- `debug` giúp người vận hành nhìn thấy lựa chọn gói và dịch vụ **của từng host**, thuận tiện khi làm việc với nhiều bản phân phối trong cùng inventory.
- `package` cố gắng chọn package manager thích hợp; tên gói được lấy qua mapping dựa trên host.
- `service` dùng tên dịch vụ phù hợp, bảo đảm `state: started` và `enabled: true`.
- `serial: 2` triển khai từng batch tối đa hai host, giúp giảm phạm vi tác động đồng thời. Nó không tự cung cấp health check hoặc rollback.

Đây là **playbook thực hành**. Trên một số hệ thống, chrony có thể xung đột với dịch vụ đồng bộ giờ khác; kho gói hoặc trình quản lý dịch vụ có thể khác giả định. Trước khi chạy thật, kiểm tra hệ thống đang dùng dịch vụ nào, cấu hình chính sách NTP nào và các gói nào được tổ chức cho phép.

### Hành vi chạy lại

Trên một host đủ điều kiện và có gói/dịch vụ đúng:

| Lượt chạy | Trạng thái ban đầu | Kỳ vọng |
| --- | --- | --- |
| Lần 1 | Chưa có gói hoặc dịch vụ chưa chạy | Task cần sửa báo `changed` |
| Lần 2 | Không thay đổi đầu vào hay cấu hình bên ngoài | Các task thường báo `ok`, không thay đổi thừa |
| Lần 3 | Dịch vụ bị dừng ngoài quy trình | Task `service` có thể báo `changed` và đưa dịch vụ về trạng thái đang chạy |

Kỳ vọng trên phụ thuộc các module, môi trường và trạng thái host thật. Đây là minh họa cho **idempotence** và **hội tụ**, không phải kết quả thử nghiệm đã chạy.

## 7. Khi đường dẫn và template khác nhau theo OS

Không chỉ tên package/service, đường dẫn cấu hình cũng có thể khác nhau. Chẳng hạn, chrony thường dùng:

| Họ OS | Đường dẫn cấu hình hay gặp |
| --- | --- |
| Debian/Ubuntu | `/etc/chrony/chrony.conf` |
| RHEL/Rocky | `/etc/chrony.conf` |

Nếu cần quản lý file cấu hình, hãy thêm thuộc tính `config_path` và `template` vào mapping:

```yaml
chrony_by_os_family:
  Debian:
    package: chrony
    service: chrony
    config_path: /etc/chrony/chrony.conf
    template: chrony-debian.conf.j2
  RedHat:
    package: chrony
    service: chronyd
    config_path: /etc/chrony.conf
    template: chrony-redhat.conf.j2
```

Sau đó dùng mapping trong task:

```yaml
- name: Render cấu hình chrony cho từng họ OS
  ansible.builtin.template:
    src: "{{ chrony_by_os_family[ansible_facts['os_family']]['template'] }}"
    dest: "{{ chrony_by_os_family[ansible_facts['os_family']]['config_path'] }}"
    owner: root
    group: root
    mode: '0644'
    backup: true
  notify: Khởi động lại chrony
```

Handler tương ứng (đặt dưới `handlers` của play):

```yaml
handlers:
  - name: Khởi động lại chrony
    ansible.builtin.service:
      name: "{{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"
      state: restarted
```

**Lưu ý:** đây là **hai đoạn minh họa để ghép vào playbook**, không phải playbook đầy đủ có thể chạy ngay. Các file `chrony-debian.conf.j2` và `chrony-redhat.conf.j2` phải được tạo trước, kiểm tra cú pháp và đáp ứng yêu cầu NTP của tổ chức. Không ghi đè toàn bộ cấu hình dịch vụ trên production bằng một template chưa kiểm chứng; một file cấu hình không hợp lệ hoặc không có máy chủ NTP đúng có thể làm gián đoạn đồng bộ thời gian.

### Vì sao nên dùng handler?

Không nên restart chrony ở **mỗi lần** chạy playbook. Handler chỉ được thông báo khi task template báo thay đổi, giúp giảm tác động thừa. Tuy nhiên, `state: restarted` vẫn gây restart mỗi khi handler thực sự chạy; đây là hành vi có chủ đích sau khi nội dung cấu hình thay đổi.

Nếu dịch vụ hỗ trợ nạp lại cấu hình không gián đoạn, có thể cân nhắc reload theo khả năng thực tế. Đừng suy đoán mọi dịch vụ có thể reload hoặc dùng cùng một cách reload trên mọi bản phân phối.

## 8. Phân nhánh task theo OS bằng `include_tasks` và tổ chức role

Khi hai hệ điều hành chỉ khác một tên gói, mapping là lựa chọn gọn. Nhưng nếu **trình tự nhiều bước khác nhau hoàn toàn**, đưa các bước vào những file task riêng sẽ dễ quản lý hơn.

Ví dụ trong một playbook:

```yaml
tasks:
  - name: Tác vụ riêng cho Debian family
    ansible.builtin.include_tasks: tasks/debian.yml
    when: ansible_facts['os_family'] == 'Debian'

  - name: Tác vụ riêng cho RedHat family
    ansible.builtin.include_tasks: tasks/redhat.yml
    when: ansible_facts['os_family'] == 'RedHat'
```

`include_tasks` là include động: Ansible đánh giá điều kiện trên task include để quyết định có nạp các task bên trong hay không. Các file `tasks/debian.yml` và `tasks/redhat.yml` cần tồn tại, chứa **danh sách task hợp lệ** và có thể được dùng cùng với `pre_tasks` để từ chối hệ điều hành chưa hỗ trợ.

Với `import_tasks` (import tĩnh), điều kiện và cách phân tích task có các chi tiết khác. Cần hiểu rõ sự khác nhau trước khi đổi loại include, nhất là khi task bên trong thay đổi biến dùng cho điều kiện.

Trong **role**, có thể dùng cấu trúc:

```text
roles/
  time-sync/
    tasks/
      main.yml
      debian.yml
      redhat.yml
    templates/
      chrony-debian.conf.j2
      chrony-redhat.conf.j2
    defaults/
      main.yml
    handlers/
      main.yml
```

`tasks/main.yml` định tuyến logic theo facts; `defaults/main.yml` chứa tham số mặc định và mapping có thể được role sử dụng. Khi nhiều dự án chia sẻ role, collection giúp đóng gói và kiểm soát phiên bản. Dù tổ chức bằng cách nào, hãy giữ những nhánh OS **được hỗ trợ và kiểm thử rõ ràng**.

## 9. Facts, thứ tự thực thi và những giới hạn cần hiểu

### 9.1. Facts chỉ có sau khi được thu thập hoặc có nguồn tương ứng

Playbook sau có nguy cơ thất bại:

```yaml
---
- name: Ví dụ thiếu facts
  hosts: linux
  gather_facts: false

  tasks:
    - name: In OS family khi chưa thu thập facts
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

Khi `gather_facts: false`, bạn **không thể mặc nhiên giả định** `ansible_facts['os_family']` tồn tại. Facts có thể được cung cấp qua cache hoặc một task khác, nhưng đó là điều kiện riêng phải được xác nhận.

Nếu bạn muốn tối ưu thời gian, hãy thu thập `min` bằng `setup` trước khi truy cập, hoặc thiết kế chiến lược cache phù hợp.

### 9.2. Facts của host khác có thể không sẵn

Biểu thức:

```jinja2
{{ hostvars['db01']['ansible_facts']['distribution'] }}
```

chỉ hợp lệ khi `db01` có trong inventory và facts cần thiết của máy đó đã được thu thập hoặc tải từ cache trong ngữ cảnh phù hợp. Không phải vì `db01` có trong inventory thì facts của nó tự động có đầy đủ. Một play giới hạn chỉ chạy trên `webservers` thường không tự đi thu thập facts của toàn bộ nhóm database.

Nếu cần đọc thông tin host khác, phải thiết kế thời điểm thu thập và quyền truy cập dữ liệu rõ ràng; tránh phụ thuộc vào facts chưa tồn tại.

### 9.3. Facts có thể cũ hoặc thay đổi trong một lượt chạy

Thông thường facts được lấy ở đầu play và dùng trong các task tiếp theo. Nếu playbook **nâng cấp OS**, thay đổi hostname, cấu hình giao diện mạng hoặc khởi động lại máy, những facts đã lấy trước thay đổi có thể không còn phản ánh đúng trạng thái mới.

Bạn có thể thu thập lại khi thực sự cần:

```yaml
- name: Thu thập lại facts sau thay đổi có ảnh hưởng đến hệ thống
  ansible.builtin.setup:
```

Không cần gọi `setup` lại sau mọi task; chỉ làm khi dữ liệu mới ảnh hưởng đến lựa chọn ở các bước tiếp theo.

### 9.4. Cache facts và kiểm soát độ tươi dữ liệu

Ansible có cơ chế fact cache để lưu facts qua nhiều lượt chạy khi được cấu hình. Cache hữu ích khi cần tái sử dụng dữ liệu đã thu thập nhưng có thể dẫn đến lựa chọn sai nếu máy được cài lại OS hoặc thay đổi phiên bản sau lần thu thập trước.

Khi quyết định một tác vụ nhạy cảm dựa trên OS, cần biết facts đến từ **lượt thu thập mới** hay **cache**, hiểu thời gian sống (TTL) và làm mới dữ liệu khi cần. Không coi cache là nguồn sự thật bất biến; cũng không nhầm fact cache với **inventory cache**, vốn lưu danh sách host/metadata từ inventory động.

### 9.5. Fact injection và tên biến lịch sử

Trong nhiều ví dụ cũ, bạn sẽ thấy:

```jinja2
{{ ansible_os_family }}
{{ ansible_distribution }}
{{ ansible_distribution_major_version }}
```

Đây là cách truy cập những biến ở dạng `ansible_*` được đưa vào không gian biến. Các thiết lập liên quan đến *fact injection* và cách nạp facts có thể ảnh hưởng khả năng sử dụng những tên này. **Ưu tiên `ansible_facts['os_family']` và `ansible_facts['distribution']`**, vì chúng cho thấy rõ dữ liệu đến từ facts và ít nhập nhằng với các biến khác.

Đừng tự ghi đè những key trong `ansible_facts` chỉ để làm một nhánh playbook chạy qua. Muốn kiểm thử quyết định theo OS mà không có host thật, nên thiết kế bảng ánh xạ và logic có thể được thử độc lập trong môi trường lab.

## 10. Kiểm chứng trước khi áp dụng trên nhiều máy

Để điều chỉnh task theo OS một cách có kiểm soát, sử dụng quy trình theo mức tác động tăng dần:

1. **Liệt kê inventory**: xác nhận group, host và nguồn được chọn.
2. **Lấy facts ở lab hoặc staging**: xem `os_family`, `distribution` và `pkg_mgr` trên các đại diện.
3. **Kiểm tra điều kiện và mapping**: `assert` chặn OS không hỗ trợ; `debug` cho thấy package/service/path được chọn cho từng máy.
4. **Kiểm tra cú pháp**: dùng `--syntax-check`.
5. **Xem trước tác động**: chạy `--check --diff` trên một host thử nghiệm; ghi nhận giới hạn của check mode.
6. **Chạy thật trên số ít host**: xác nhận gói, dịch vụ và kết quả vận hành.
7. **Mở rộng theo đợt**: dùng `--limit` và `serial`, sau đó kiểm tra trạng thái và khả năng chạy lại.

Ví dụ lệnh từ thư mục gốc dự án:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-chrony.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-chrony.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-chrony.yml --limit web01 --check --diff
```

`--check` cố mô phỏng thay đổi mà không áp dụng, nhưng không phải module nào cũng hỗ trợ đầy đủ. Với task phụ thuộc trạng thái vừa được tạo, dự đoán có thể khác chạy thật. `--diff` chỉ phát sinh khác biệt ở các module hỗ trợ và có thể hiển thị nội dung nhạy cảm; không bật nó một cách tùy tiện trong log công khai.

### Nhận diện OS không có nghĩa máy đủ điều kiện triển khai

Cần phân biệt:

- **Facts nói “đây là Debian family”**: có thể gợi ý dùng `apt`.
- **Máy thực tế có APT và kho gói phù hợp**: điều kiện để cài gói thành công.
- **Dịch vụ có tên đúng và được hệ thống quản lý**: điều kiện để `service` vận hành như mong đợi.
- **Hệ thống đáp ứng yêu cầu nghiệp vụ**: phải xác minh bằng kiểm thử hoặc health check thích hợp.

Nếu một máy là container tối giản không có systemd hoặc không có package manager thông dụng, nó có thể cùng họ OS nhưng không thể chạy nguyên mẫu task như trên. Với nhiều loại host, đôi khi **khả năng thực tế** (*capability*) quan trọng hơn tên phân phối.

## 11. Lỗi thường gặp khi dùng facts phân nhánh

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `ansible_facts['os_family']` báo undefined | `gather_facts: false`, `setup` chưa chạy hoặc kết nối lỗi | Thu thập facts trước và kiểm tra lỗi gather |
| Cả hai nhánh Debian/RedHat đều `skipped` | Host thuộc họ khác hoặc giá trị facts không như giả định | In facts và dùng `assert` để từ chối host chưa hỗ trợ |
| Nhánh RedHat dùng DNF nhưng bị lỗi | Host không có DNF/phụ thuộc phù hợp | Kiểm tra `pkg_mgr`, phiên bản OS và chọn module tương ứng |
| Chọn service đúng họ OS mà `service` báo không tìm thấy | Tên service khác theo distro/phiên bản hoặc không có service manager | Kiểm tra service thực tế và tinh chỉnh mapping |
| So sánh version cho kết quả lạ | Dùng so sánh chuỗi hoặc dữ liệu version không chuẩn | Dùng `| int` cho major version hoặc test `version` phù hợp |
| Truy cập `ansible_distribution` thất bại | Cách inject facts bị cấu hình khác | Dùng `ansible_facts['distribution']` |
| Playbook áp dụng sai sau khi nâng cấp OS | Facts cache cũ hoặc facts được lấy trước thay đổi | Thu thập lại, xác minh TTL và source của facts |
| Cấu hình Debian/Ubuntu bị ghi nhầm đường dẫn | Dùng mapping quá rộng hoặc bỏ qua distro cụ thể | Phân nhánh chi tiết tới distro/version khi cần |
| `--check` báo thành công nhưng chạy thật lỗi | Module không hỗ trợ check mode đầy đủ hoặc dependency chỉ xuất hiện khi chạy thật | Kiểm tra trên staging và xác minh điều kiện thực tế |
| Output facts làm lộ thông tin nội bộ | Debug toàn bộ `ansible_facts` vào CI | Chỉ in các trường cần thiết, hạn chế quyền truy cập log |

Khi một task OS-specific thất bại, hãy kiểm tra **facts đã thu thập → điều kiện được đánh giá → mapping/module được chọn → khả năng thực tế của host**. Quy trình đó thường hiệu quả hơn việc đổi `when` đến khi task tình cờ chạy qua.

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành trên môi trường lab

Chuẩn bị ít nhất một máy thử nghiệm Debian/Ubuntu và, nếu có điều kiện, một máy thuộc họ RedHat. Cả hai cần quyền kết nối Ansible và quyền cài đặt gói phù hợp.

1. Tạo inventory với group `linux` và khai báo hai host lab. Xác nhận host bằng `ansible-inventory --graph`.
2. Chạy `ansible.builtin.setup` với `filter=ansible_os_family` và `filter=ansible_distribution*`. Ghi lại kết quả từng host.
3. Viết playbook chỉ có `debug` và `when` để hiển thị “nhánh Debian” hoặc “nhánh RedHat”. Dùng `assert` để phát hiện host chưa hỗ trợ.
4. Chạy playbook `manage-chrony.yml` trong phần 6 trên staging sau khi kiểm tra trạng thái dịch vụ đồng bộ giờ hiện tại. Dùng `--limit` cho một host trước.
5. Sau khi chạy thành công, chạy lại với cùng đầu vào và quan sát `ok`, `changed`. Nếu dịch vụ bị dừng ngoài quy trình trong môi trường lab, chạy lại để quan sát hội tụ.
6. Thêm thuộc tính `config_path` vào mapping và tạo task `debug` in đường dẫn theo từng host, chưa cần thay file thật.
7. Đặt `gather_facts: false` và chạy thử trong môi trường không có cache phù hợp để quan sát thiếu facts; sửa bằng một task `setup` trước task cần dữ liệu.
8. Xây một role đơn giản chia tác vụ theo Debian/RedHat bằng `include_tasks` khi cần các bước khác nhau. Giữ điều kiện OS rõ ràng và chạy kiểm tra syntax.

### Câu hỏi tự kiểm tra

**1. `ansible_facts['os_family']` khác `ansible_facts['distribution']` ở đâu?**  
`os_family` là họ OS (ví dụ Debian), còn `distribution` là bản phân phối cụ thể (ví dụ Ubuntu).

**2. Vì sao nên viết `when: ansible_facts['os_family'] == 'Debian'` mà không dùng `{{ ... }}`?**  
Vì `when` nhận trực tiếp một biểu thức Jinja2; lớp template trong dấu ngoặc nhọn không cần thiết và có thể dẫn đến lỗi hoặc cảnh báo.

**3. Tại sao dùng `package` thay vì luôn viết hai task `apt`/`dnf`?**  
`package` có thể trừu tượng hóa việc chọn trình quản lý gói khi ý định và tên gói tương tự giữa các hệ điều hành; cần kiểm tra backend và tên gói thực tế.

**4. Bảng ánh xạ dịch vụ theo họ OS giúp gì?**  
Giữ logic task dùng chung và lưu riêng khác biệt về package/service/path theo từng họ OS để dễ kiểm soát và mở rộng.

**5. `gather_facts: false` có nghĩa không thể dùng facts ở mọi trường hợp?**  
Không. Facts có thể đến từ cache hoặc một task `setup` riêng; nhưng không được mặc nhiên cho rằng dữ liệu đã tồn tại.

**6. Chỉ cần `os_family == 'RedHat'` đã đủ để chắc chắn task DNF chạy được chưa?**  
Chưa. Phải xem trình quản lý gói có sẵn, phiên bản, repo và phụ thuộc thực tế của máy.

**7. Vì sao phải có `assert` trong playbook chỉ hỗ trợ hai họ OS?**  
Để phát hiện host không thuộc phạm vi hỗ trợ thay vì để toàn bộ task điều kiện bị skip mà người vận hành tưởng là thành công.

Facts biến một playbook từ tập lệnh cố định thành quy trình **có thể thích ứng với hạ tầng**. Hãy thu thập facts đủ dùng, chọn mức phân nhánh chính xác, tách khác biệt về package/service/path thành mapping hoặc task file, và kiểm tra các giả định trước khi chạy trên nhiều máy. Khi kết hợp với inventory, Jinja2, roles, collections, Vault và các bước kiểm tra triển khai, cách này giúp Ansible duy trì cấu hình nhất quán dù máy đích có nhiều hệ điều hành khác nhau.

## Tài liệu tham khảo

- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — ansible.builtin.package module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_module.html)
- [Ansible — Includes and imports](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_includes.html)
