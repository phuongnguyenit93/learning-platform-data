# Quản lý delegated facts và dữ liệu giữa nhiều host trong Ansible

## 1. Bài toán điều phối dữ liệu nhiều host

Trong playbook quản lý hạ tầng, task đôi khi cần chạy trên một máy khác với máy đang được xử lý. Ví dụ, web server cần đăng ký vào load balancer; control node cần tổng hợp trạng thái nhiều node; hoặc Ansible cần lấy facts từ database host trong khi play hiện tại chạy trên nhóm web.

Ansible hỗ trợ **delegation** qua tùy chọn **delegate_to** để chuyển nơi thực thi task. Với facts thu thập từ host được ủy quyền, **delegate_facts** quyết định facts được gắn cho host nào. Kết hợp với **hostvars**, **register**, **set_fact**, **run_once** và **serial**, playbook có thể trao đổi dữ liệu giữa nhiều host.

Cần phân biệt ba câu hỏi:

1. **Task chạy ở đâu?** Host được chọn bởi **hosts** hay host đích trong **delegate_to**?
2. **Kết quả thuộc về ai?** Biến đăng ký và facts được gắn với inventory host nào?
3. **Dữ liệu đã sẵn sàng chưa?** Host tạo dữ liệu đã chạy task hay chưa, nhất là khi có **serial** hoặc thực thi song song?

Sau bài học, người học có thể phân biệt host gốc với delegated host, sử dụng **delegate_facts: true**, truy cập dữ liệu qua **hostvars**, điều phối bằng **run_once** và thiết kế pha thu thập–tổng hợp an toàn.

## 2. Mô hình: nơi thực thi và chủ sở hữu dữ liệu

```mermaid
flowchart TD
    P["Play: hosts = web"]
    W1["Host gốc: web01"]
    W2["Host gốc: web02"]
    D["delegate_to: db01"]
    DB["Task thực thi trên db01"]
    R["register: kết quả task"]
    F0["Mặc định: gathered facts gắn host gốc"]
    F1["delegate_facts: true: gathered facts gắn db01"]
    P --> W1
    P --> W2
    W1 --> D --> DB
    W2 --> D
    DB --> R
    R --> F0
    R --> F1
```

Các quy tắc cần nhớ:

- **inventory_hostname** nhận diện host gốc đang được Ansible xử lý, kể cả khi task được delegate.
- **delegate_to** thay đổi nơi thực thi task; nó không tự thay đổi host gốc của play.
- Với gathered facts, mặc định Ansible gắn facts vào host gốc. **delegate_facts: true** chuyển nơi lưu gathered facts sang delegated host.
- Kết quả **register** của task delegated vẫn được lưu theo host gốc đang được xử lý.
- **delegate_facts** không phải cờ tổng quát để chuyển mọi biến runtime, output hay register sang delegated host.

Ví dụ play xử lý **web01**, task delegate sang **db01**: inventory_hostname vẫn là **web01**. Nếu dùng register **query_result**, biến nằm trong ngữ cảnh host gốc; không tự chuyển thành hostvars của db01.

## 3. delegate_to: chuyển nơi chạy task

### 3.1. Delegate tới localhost

Một tác vụ có thể chạy trên control node trong khi play vẫn duyệt các host thuộc nhóm web:

```yaml
---
- name: Ghi nhận trạng thái các web node
  hosts: web
  gather_facts: false
  tasks:
    - name: Gọi công cụ ghi nhận trên control node
      ansible.builtin.command:
        argv:
          - /usr/local/bin/record-web-node
          - "{{ inventory_hostname }}"
      delegate_to: localhost
      register: record_result
      changed_when: record_result.rc == 0
```

Nếu có ba web host, task có thể chạy ba lần trên localhost, mỗi lần nhận tên host gốc khác nhau. **register** lưu kết quả riêng theo từng host gốc. Mẫu này thích hợp nếu công cụ xử lý từng host độc lập. Nếu cần một lượt tổng hợp duy nhất, hãy thiết kế task tổng hợp riêng và cân nhắc run_once cùng serial.

### 3.2. Delegate tới host trong inventory

Ví dụ đăng ký web node vào load balancer bằng công cụ chạy tại control node:

```yaml
- name: Đăng ký web node vào load balancer
  ansible.builtin.command:
    argv:
      - /usr/local/bin/lbctl
      - add
      - "{{ hostvars[inventory_hostname].ansible_host }}"
  delegate_to: localhost
  register: lb_result
  changed_when: "'added' in lb_result.stdout"
  failed_when: lb_result.rc != 0
```

Đây là ví dụ giả định công cụ lbctl có output như trên. Nếu lệnh add trả thành công cả khi node đã tồn tại, điều kiện changed cần phản ánh đúng hợp đồng CLI hoặc nên dùng module/API idempotent.

Delegation hữu ích khi gọi API quản trị hoặc load balancer từ control node, chạy lệnh trên bastion, cập nhật DNS/CMDB, hoặc tạo tài nguyên tập trung khi play đang duyệt từng host. Không delegate tùy tiện task cần thao tác file hoặc service của host gốc; với copy/template cần xác định source và destination nằm ở đâu.

### 3.3. Biến trong task delegated

Phần lớn biến của task vẫn thuộc ngữ cảnh host gốc. Muốn đọc biến ứng dụng của delegated host, truy cập rõ qua hostvars:

```yaml
- name: Đọc thông tin của db01
  ansible.builtin.debug:
    msg: >-
      task host={{ inventory_hostname }},
      db address={{ hostvars['db01']['ansible_host'] | default('chưa khai báo') }}
  delegate_to: db01
```

Thông tin kết nối của delegated host được dùng cho kết nối tới host đích; nhưng không nên giả định mọi biến Jinja2 tự động đổi sang delegated host. Khi cần field của host đích, dùng hostvars['db01'] và kiểm tra field đó có tồn tại.

## 4. delegate_facts: gắn gathered facts cho delegated host

### 4.1. Hành vi mặc định

Khi task thu thập facts được delegate, mặc định facts được gắn cho host gốc đang được xử lý. Nếu play chạy trên nhóm web nhưng task thực sự thu thập dữ liệu của db01, cách mặc định có thể làm facts database xuất hiện trong ngữ cảnh web host.

```yaml
- name: Thu thập facts của db01 từ web play
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts từ delegated host
      ansible.builtin.setup:
      delegate_to: db01
```

Nếu không bật delegate_facts, facts có thể được gắn vào host gốc (ví dụ web01) thay vì db01.

### 4.2. Bật delegate_facts: true

```yaml
- name: Thu thập facts của database đúng host sở hữu
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts trên db01 và gắn facts cho db01
      ansible.builtin.setup:
      delegate_to: db01
      delegate_facts: true
```

Sau khi thành công, facts thu thập từ db01 được gắn cho host db01, có thể truy cập qua hostvars['db01']['ansible_facts'] trong các task phù hợp về sau.

delegate_facts có ý nghĩa khi task delegated thu thập facts. Không hiểu nó như công cụ chung để chuyển register, set_fact hay output bất kỳ sang host đích.

### 4.3. Thu thập facts từ một group không thuộc play

```yaml
- name: Thu thập facts từ database nodes
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather facts cho mỗi database host
      ansible.builtin.setup:
      delegate_to: "{{ item }}"
      delegate_facts: true
      loop: "{{ groups['db'] }}"
      run_once: true
```

Task lặp qua các host trong groups['db']; delegate_facts: true gắn facts vào từng delegated host. Ví dụ giả định database host có trong inventory, có thể kết nối từ control node và dùng connection variables phù hợp.

**Cảnh báo về serial:** run_once: true áp dụng một lần trong batch hiện tại khi play dùng serial, nên task có thể chạy một lần mỗi batch chứ không phải một lần duy nhất cho toàn play. Nếu cần gather group db đúng một lần, hãy thiết kế play điều phối riêng không bị chia batch hoặc cơ chế điều phối có idempotency rõ ràng.

## 5. hostvars: truy cập dữ liệu của host khác

### 5.1. Inventory vars và facts

hostvars là mapping với key là inventory hostname:

```yaml
- name: Đọc facts của db01 từ web play
  hosts: web
  gather_facts: false
  tasks:
    - name: Hiển thị địa chỉ và hệ điều hành database
      ansible.builtin.debug:
        msg: >-
          address={{ hostvars['db01']['ansible_host'] | default('không có IP riêng') }},
          OS={{ hostvars['db01']['ansible_facts']['distribution'] | default('chưa gather') }}
```

hostvars['db01'] có thể chứa inventory variables dù db01 chưa gather facts. Các field trong ansible_facts chỉ có nếu facts đã được thu thập, được delegate đúng cách hoặc nạp từ fact cache. hostvars không tự tạo kết nối để thu thập facts.

### 5.2. Dữ liệu runtime do set_fact tạo

```yaml
- name: Tính endpoint theo host đang được xử lý
  ansible.builtin.set_fact:
    web_endpoint: "http://{{ ansible_host }}:8080"

- name: Đọc endpoint của web01
  ansible.builtin.debug:
    msg: "{{ hostvars['web01']['web_endpoint'] | default('chưa tạo') }}"
```

Sau khi task đầu chạy trên web01, web_endpoint thuộc host đó. Task đọc chỉ thành công khi web01 đã thực hiện task tạo biến. Trong play chạy song song, host này không mặc nhiên hoàn tất mọi task trước một host khác; cần thiết kế điểm đồng bộ thay vì dựa vào timing.

### 5.3. register sau delegation

```yaml
- name: Query database qua delegated host
  ansible.builtin.command:
    argv:
      - /usr/local/bin/db-admin
      - status
  delegate_to: db01
  register: db_status
  changed_when: false
```

Task chạy trên db01, nhưng db_status là kết quả của task theo host gốc đang được xử lý. Nếu play duyệt web01 và web02, mỗi host có kết quả db_status riêng dù cả hai lệnh đều chạy trên db01. delegate_facts: true không chuyển biến register sang hostvars db01.

## 6. Gom dữ liệu nhiều host theo pha

Thiết kế ổn định thường chia thành ba pha: thu thập trên từng host; đồng bộ sau khi các host cần thiết hoàn tất; tổng hợp trên localhost hoặc host quản lý.

### 6.1. Ví dụ hai play: thu thập rồi tổng hợp

Inventory:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
web03 ansible_host=192.0.2.13

[all:vars]
ansible_user=deployer
```

Các IP 192.0.2.x là địa chỉ tài liệu, cần thay khi thử nghiệm thật.

**report.yml:**

```yaml
---
- name: Pha 1 - Thu thập dữ liệu trên từng web host
  hosts: web
  gather_facts: true
  tasks:
    - name: Tạo bản ghi để tổng hợp
      ansible.builtin.set_fact:
        report_entry:
          hostname: "{{ inventory_hostname }}"
          address: "{{ ansible_host | default(inventory_hostname) }}"
          os_family: "{{ ansible_facts['os_family'] }}"

- name: Pha 2 - Tổng hợp sau khi play đầu hoàn tất
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    web_hosts: "{{ groups['web'] }}"
  tasks:
    - name: Bảo đảm mọi host đã có report_entry
      ansible.builtin.assert:
        that:
          - hostvars[item]['report_entry'] is defined
      loop: "{{ web_hosts }}"

    - name: Tạo danh sách báo cáo
      ansible.builtin.set_fact:
        web_report: "{{ web_hosts | map('extract', hostvars, 'report_entry') | list }}"

    - name: Hiển thị báo cáo tổng hợp
      ansible.builtin.debug:
        var: web_report
```

Play thứ hai bắt đầu sau khi play đầu kết thúc theo luồng thông thường. Nó kiểm tra từng host đã có report_entry rồi lấy dữ liệu từ hostvars. Nếu host thất bại, unreachable, bị loại bởi --limit hoặc bị skip task tạo biến, assertion sẽ báo thiếu dữ liệu thay vì âm thầm tạo báo cáo không đầy đủ.

### 6.2. Vì sao không nên tổng hợp ngay trong task đầu?

Nếu task trên web01 đọc hostvars['web02']['report_entry'] trước khi web02 hoàn tất task tạo dữ liệu, field có thể chưa tồn tại. run_once trong cùng play không tự bảo đảm mọi host đã hoàn tất pha thu thập; với serial, ranh giới batch càng làm giả định này không an toàn.

Tách thành play tổng hợp sau pha thu thập tạo một hàng rào đồng bộ rõ ràng ở cấp play.

## 7. run_once, serial và concurrency

### 7.1. run_once thường có phạm vi batch

```yaml
- name: Play chia nhiều batch
  hosts: web
  serial: 2
  tasks:
    - name: Chạy thao tác một lần trong batch
      ansible.builtin.debug:
        msg: "Batch hiện tại đã bắt đầu"
      run_once: true
```

Với năm host và serial: 2, play có thể có ba batch; task run_once có thể chạy ba lần, mỗi batch một lần. Nếu task tạo tài nguyên toàn cục, điều này có thể gây trùng hoặc cập nhật lặp.

Nếu cần một lần tổng thể, cân nhắc play riêng chạy trên localhost sau pha thu thập. Cần kiểm tra --limit để bảo đảm localhost và các host nguồn dữ liệu vẫn nằm trong phạm vi dự kiến.

### 7.2. Delegate localhost và thao tác toàn cục

```yaml
- name: Cập nhật record toàn cục trên control node
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-global-record
  delegate_to: localhost
  run_once: true
```

Trong play không chia batch, task được thực hiện một lần cho play và chạy trên localhost. Khi có serial, run_once có thể chạy một lần mỗi batch. Với API hoặc CLI tác động tài nguyên toàn cục, hãy dùng play điều phối riêng hoặc idempotency key ở hệ thống đích.

### 7.3. Race condition khi nhiều host cùng delegate

Nếu nhiều host cùng delegate đến localhost để append một file hoặc cập nhật cùng API, task có thể chạy đồng thời theo forks. Hậu quả có thể là dữ liệu xen kẽ, mất dòng, tạo tài nguyên trùng hoặc task đọc kết quả trước khi các host khác ghi xong.

Biện pháp:

- Mỗi host ghi vào một file riêng có tên ổn định, rồi play tổng hợp đọc sau.
- Tách pha thu thập và pha tổng hợp thành các play.
- Dùng API hỗ trợ transaction, unique key hoặc idempotent update.
- Dùng serial, throttle hoặc giảm forks khi phù hợp; giảm concurrency không thay thế thiết kế đồng bộ.

## 8. Facts cho các nền tảng khác nhau

Không phải mọi delegated host đều dùng module ansible.builtin.setup. Với Windows hoặc network device, chọn facts module trong collection và connection plugin phù hợp. Ý tưởng gắn facts đúng host vẫn giữ nguyên, nhưng cần xác minh tài liệu module cụ thể.

Ví dụ Windows (giả định collection và WinRM đã cài/cấu hình):

```yaml
- name: Gather Windows facts từ một play điều phối
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts của win01
      ansible.windows.setup:
      delegate_to: win01
      delegate_facts: true
      run_once: true
```

Không dùng ansible.builtin.setup trên mọi thiết bị chỉ theo thói quen; module facts và nền tảng phải tương thích.

## 9. Dữ liệu thiếu, host lỗi và inventory thay đổi

### 9.1. Kiểm tra trước khi đọc hostvars

```yaml
- name: Xác minh facts của db01 trước khi dùng
  ansible.builtin.assert:
    that:
      - "'db01' in hostvars"
      - hostvars['db01']['ansible_facts'] is defined
      - hostvars['db01']['ansible_facts']['os_family'] is defined
    fail_msg: "Facts của db01 chưa sẵn sàng hoặc chưa được thu thập."
```

Có host trong inventory không có nghĩa host đã gather facts hoặc task tạo dữ liệu runtime. Nếu host bị loại bởi --limit, skip bởi when, unreachable hoặc failed, dữ liệu có thể thiếu. Play tổng hợp nên phát hiện thiếu thay vì âm thầm bỏ qua.

### 9.2. meta: refresh_inventory không tự gather facts

Nếu nguồn inventory thay đổi giữa lần chạy, meta: refresh_inventory có thể yêu cầu nạp lại inventory. Nhưng nó không tự thu thập facts mới, không bảo đảm tập host của play hiện tại mở rộng tức thời và không tạo các biến runtime register/set_fact chưa từng được thực thi. Với host vừa tạo, thường cần play tiếp theo chọn lại host, sau đó gather facts hoặc query API theo thứ tự rõ ràng.

## 10. Playbook thực hành: delegated facts rồi tổng hợp

Ví dụ tách hai pha. Play đầu chạy trên web nhưng gather facts của db01, lưu facts vào đúng delegated host. Play sau trên localhost đọc facts đó. Giả định db01 trong inventory, có kết nối và là nền tảng hỗ trợ setup.

```yaml
---
- name: Pha 1 - Thu thập facts của database
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập facts trên db01 và gắn cho db01
      ansible.builtin.setup:
      delegate_to: db01
      delegate_facts: true
      run_once: true

- name: Pha 2 - Tổng hợp facts đã lưu đúng host
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Bảo đảm facts của db01 sẵn sàng
      ansible.builtin.assert:
        that:
          - hostvars['db01']['ansible_facts'] is defined
          - hostvars['db01']['ansible_facts']['os_family'] is defined

    - name: Tạo bản tóm tắt database
      ansible.builtin.set_fact:
        database_summary:
          host: db01
          os_family: "{{ hostvars['db01']['ansible_facts']['os_family'] }}"
          distribution: "{{ hostvars['db01']['ansible_facts']['distribution'] | default('unknown') }}"

    - name: Hiển thị báo cáo
      ansible.builtin.debug:
        var: database_summary
```

Play đầu không dùng serial, do đó run_once giới hạn việc gather delegated còn một lần trong play. Nếu đổi thành serial, phải đánh giá lại vì run_once có thể chạy ở từng batch. Play thứ hai bắt đầu sau play đầu và là nơi phù hợp để đọc, xác minh và tổng hợp dữ liệu.

### Lệnh kiểm tra

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini delegated-facts.yml --syntax-check
ansible-playbook -i inventory.ini delegated-facts.yml --list-hosts
ansible-playbook -i inventory.ini delegated-facts.yml --limit web01 -v
```

Với --limit web01, play đầu chỉ có một host gốc để kích hoạt task delegated; db01 vẫn phải có trong inventory và có thể kết nối. Cần xác minh giới hạn không loại bỏ host hoặc dữ liệu mà play sau cần.

## 11. Bảo mật và độ tin cậy

- **Facts nhạy cảm:** facts có thể chứa hostname, private IP, interface, version và custom facts. Không debug toàn bộ hostvars.
- **Credentials:** không chuyển token/password qua argv hoặc output không được bảo vệ. Dùng Vault/secret manager và no_log khi task có thể tiết lộ dữ liệu.
- **Độ mới:** delegated facts có thể đến từ fact cache; delegate_facts: true không đồng nghĩa dữ liệu mới. Gather lại khi nghiệp vụ yêu cầu.
- **Quyền delegated host:** xác minh user, become, connection plugin và đường mạng từ nơi điều khiển.
- **Nguồn dữ liệu:** chỉ delegate đến host đã xác định trong inventory/allowlist; validate tên host hoặc địa chỉ nhận từ input bên ngoài.
- **Tính toàn vẹn:** dùng API idempotent, unique key hoặc pha tổng hợp khi nhiều host cùng ghi một nơi.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Facts db xuất hiện trong web host | Thiếu delegate_facts: true | Xác minh host sở hữu facts |
| hostvars db01 ansible_facts chưa tồn tại | Chưa gather, task skip, host unreachable hoặc host bị limit | Kiểm tra play order, run_once, --limit, connection |
| register vẫn nằm ở host gốc | Đây là hành vi lưu kết quả task delegated | Đọc qua host gốc; không nhầm với delegated facts |
| Task localhost chạy nhiều lần | Play duyệt nhiều host, không có run_once | Tách pha tổng hợp hoặc dùng run_once đúng phạm vi |
| run_once chạy nhiều lần | Play dùng serial, một lần mỗi batch | Dùng play riêng không chia batch hoặc idempotency |
| Hostvars bị undefined | Host chưa tạo dữ liệu hoặc task bị skip | Đồng bộ theo pha, assert trước khi đọc |
| Nhiều host ghi đè một file trên localhost | Delegated task chạy song song | File riêng từng host, tổng hợp sau hoặc API có concurrency control |
| Facts delegated bị cũ | Fact cache hoặc chưa gather lại | Gather trước quyết định quan trọng |
| Delegated host unreachable | Sai host, user, connection, route hoặc quyền | Kiểm tra inventory và kết nối từ control node |
| Play tổng hợp không chạy | --limit loại localhost | Điều chỉnh pattern và giới hạn có chủ đích |

## 13. Bài tập tự kiểm tra

**Câu 1.** Play chạy trên web, task có delegate_to db01 và dùng setup. Mặc định facts gắn cho host nào? Muốn gắn cho db01 cần thêm gì?

**Câu 2.** Task delegated từ web01 tới db01 có register: result. Sau task, nên tìm kết quả ở hostvars của host nào?

**Câu 3.** Play có hosts: web, serial: 2, run_once: true. Với năm host, task có thể chạy bao nhiêu lần?

**Câu 4.** Vì sao delegate_facts: true không phải công cụ chuyển mọi output/register/set_fact sang delegated host?

**Câu 5.** Task trên web01 đọc hostvars của web02, nhưng web02 chưa chạy set_fact. Cần thiết kế luồng thế nào?

**Câu 6.** Nhiều host cùng delegate localhost để append vào một file. Có những race condition nào và cách tránh?

**Câu 7.** Vì sao play tổng hợp trên localhost nên chạy sau play thu thập thay vì run_once trong play web?

**Gợi ý đáp án:** (1) Mặc định gắn vào host gốc; thêm delegate_facts: true để gắn cho delegated host. (2) Host gốc web01, vì register lưu kết quả theo host đang được xử lý. (3) Có thể ba lần tương ứng ba batch; run_once có phạm vi batch khi dùng serial. (4) Cờ phục vụ gathered facts. (5) Tách pha thu thập trên mọi host rồi tổng hợp ở play sau và kiểm tra defined. (6) Ghi file riêng hoặc tổng hợp sau; dùng API idempotent/lock nếu chia sẻ tài nguyên. (7) Play sau tạo ranh giới đồng bộ sau pha thu thập.

## Tài liệu tham khảo

- [Ansible — Delegation, rolling updates, and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Using variables and hostvars](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Playbook strategies](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
