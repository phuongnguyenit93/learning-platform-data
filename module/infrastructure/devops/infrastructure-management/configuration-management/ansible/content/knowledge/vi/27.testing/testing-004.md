# Thiết kế kiểm tra chức năng dịch vụ sau cấu hình bằng Ansible

Một playbook Ansible có thể chạy thành công, tệp cấu hình được ghi đúng chỗ và dịch vụ báo `running` nhưng người dùng vẫn không truy cập được ứng dụng. Cổng có thể chưa mở trên tường lửa; reverse proxy có thể trả về trang lỗi; ứng dụng có thể chưa kết nối được cơ sở dữ liệu; hoặc phiên bản đang phục vụ không phải bản vừa triển khai. Vì vậy, **kiểm tra chức năng sau cấu hình** (*post-configuration functional verification*) phải đánh giá hành vi thực tế của dịch vụ, thay vì chỉ dựa vào trạng thái task.

Đây là bài học thuộc chương **Kiểm thử** trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ kết hợp inventory, kết nối, playbook, module, biến Jinja2, roles, collections và Ansible Vault với quy trình kiểm tra thay đổi trước khi chạy, nhằm bảo đảm nhiều máy cùng đáp ứng một hợp đồng vận hành rõ ràng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kiểm tra **cấu hình**, **process/service**, **cổng**, **giao thức**, **chức năng** và **phụ thuộc bên ngoài**.
- Viết tiêu chí kiểm thử có đầu vào, kết quả kỳ vọng, thời hạn, nơi quan sát và điều kiện dừng rõ ràng.
- Sử dụng `ansible.builtin.service_facts`, `wait_for`, `uri`, `assert`, `register` và `retries/until` trong playbook hậu kiểm.
- Thiết kế kiểm tra từ chính managed node, từ control node và từ đường đi của người dùng; hiểu kết luận khác nhau của mỗi điểm kiểm tra.
- Gắn hậu kiểm với handlers, rolling deployment, kiểm soát lỗi, rollback và bằng chứng vận hành.
- Biết giới hạn của `--syntax-check`, `--check`, `--diff` và các phép thử quá đơn giản như ping hay HTTP 200.

## 2. Vì sao cấu hình đúng vẫn có thể chưa hoạt động?

Xét một dịch vụ web trên Linux:

~~~yaml
- name: Bảo đảm nginx đang chạy
  ansible.builtin.systemd_service:
    name: nginx
    state: started
    enabled: true
~~~

Task thành công chỉ chứng minh yêu cầu điều khiển dịch vụ được thực hiện theo module. Nó **không tự chứng minh**:

- Nginx đang lắng nghe đúng cổng và đúng địa chỉ.
- Reverse proxy đang trỏ tới upstream chính xác.
- Chứng chỉ TLS được trình duyệt chấp nhận.
- Đường đi của người dùng qua firewall/load balancer đến được dịch vụ.
- Endpoint trả nội dung, định dạng dữ liệu và trạng thái nghiệp vụ như mong đợi.
- Ứng dụng đã kết nối được database, cache hoặc API bên ngoài cần thiết.

Do đó, cần thiết kế một **chuỗi bằng chứng tăng dần**, từ kiểm tra cấu hình trên host đến kiểm tra chức năng ở điểm sử dụng.

| Tầng kiểm tra | Câu hỏi | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Cấu hình** | Tệp/tham số đã đúng chưa? | Kiểm tra Nginx config, template và biến | Không chứng minh tiến trình đang phục vụ |
| **Service/process** | Dịch vụ đã chạy chưa? | `service_facts`, `systemd_service` | Process chạy chưa chắc nhận request |
| **Socket** | Đã lắng nghe cổng chưa? | `wait_for` tới `127.0.0.1:8080` | TCP connect không chứng minh HTTP đúng |
| **Giao thức** | Endpoint trả đúng mã/header không? | `uri` với HTTP 200, JSON, TLS | HTTP 200 vẫn có thể chứa nội dung sai |
| **Chức năng** | Hành vi ứng dụng có đáp ứng hợp đồng không? | `/ready`, dữ liệu JSON, version, thao tác đọc thử | Một endpoint chưa đại diện mọi luồng |
| **End-to-end** | Người dùng/hệ thống bên ngoài đi qua cả mạng và phụ thuộc được không? | Probe từ controller, LB hoặc monitoring vantage point | Kết quả phụ thuộc điểm quan sát và quyền truy cập |

**Nguyên tắc:** Chỉ kết luận mức mà bằng chứng chứng minh. `HTTP 200` từ `127.0.0.1` không chứng minh người dùng bên ngoài truy cập HTTPS được; một probe từ ngoài đạt không chứng minh mọi tính năng nghiệp vụ đều hoạt động.

## 3. Viết hợp đồng kiểm tra trước khi viết playbook

Một bộ hậu kiểm tốt phải xác định **dịch vụ nào**, **trạng thái nào được chấp nhận**, **kiểm tra từ đâu** và **nếu không đạt thì xử lý thế nào**.

Ví dụ dịch vụ minh họa tên `Widget API`:

| Kiểm tra | Tiền điều kiện | Kỳ vọng | Nơi chạy | Khi không đạt |
| --- | --- | --- | --- | --- |
| Service `widget` | Host Linux/systemd đã cài phần mềm | Service tồn tại, `running` | Managed node | Dừng để kiểm tra cài đặt/log |
| Cổng 8080 | Process đã khởi động | TCP kết nối trong 30 giây | Managed node | Báo lỗi startup/bind |
| `GET /health` | HTTP listener sẵn sàng | Mã 200, body `ready` | Managed node | Dừng hoặc retry trong thời hạn |
| `GET /ready` | Phụ thuộc nội bộ đã khởi tạo | JSON có `status: ok` | Managed node | Dừng rollout, kiểm tra dependency |
| `GET /version` | Artifact đã kích hoạt | Version đúng release manifest | Managed node hoặc đường ngoài | Dừng: có thể vẫn chạy bản cũ |
| Truy cập qua HTTPS | DNS, LB, CA, firewall đã cấu hình | TLS hợp lệ, mã 200, response phù hợp | Điểm kiểm tra ngoài host | Dừng chuyển traffic hoặc rollback |
| Luồng nghiệp vụ thử | Có dữ liệu thử và quyền tối thiểu | Giá trị đọc về đúng như hợp đồng | Runner kiểm thử riêng | Điều tra và quyết định phục hồi |

Ví dụ các biến kiểm tra có thể được quản lý theo môi trường:

~~~yaml
# group_vars/widget_servers.yml - dữ liệu giả định
widget_service_name: widget
widget_local_host: "127.0.0.1"
widget_http_port: 8080
widget_health_path: /health
widget_expected_health_body: ready
widget_expected_version: "2.4.1"
widget_startup_timeout: 30
~~~

Các giá trị trên là **hợp đồng kiểm tra giả định**, phải khớp với hệ thống thật. Đừng «làm cho test xanh» bằng cách sửa kỳ vọng theo phản hồi lỗi nếu chưa xác minh thiết kế hoặc release manifest.

### 3.1. Phân biệt liveness, readiness và chức năng nghiệp vụ

- **Liveness** trả lời tiến trình có còn sống và phản hồi tối thiểu hay không. Liveness không nhất thiết phụ thuộc database để tránh restart dây chuyền khi database gặp sự cố.
- **Readiness** trả lời phiên bản này đã sẵn sàng nhận traffic chưa. Endpoint có thể kiểm tra những phụ thuộc thiết yếu và trả lỗi khi không sẵn sàng.
- **Business smoke test** kiểm tra một luồng nghiệp vụ tiêu biểu với dữ liệu thử. Nó có thể cần xác thực, quyền và dữ liệu seed.

Không giả định mọi hệ thống đều có sẵn `/health`, `/ready` hoặc `/version`. Hãy thiết kế và tài liệu hóa chúng như một **API quan sát** của ứng dụng, bao gồm ý nghĩa từng trạng thái, timeout và chính sách dữ liệu nhạy cảm.

### 3.2. Thời hạn và độ ổn định

Ứng dụng có thể cần vài giây để tải cấu hình, kết nối cache hoặc hoàn tất migration an toàn. Hậu kiểm nên có **timeout và retry có giới hạn**, thay vì kết luận lỗi ngay khi request đầu tiên thất bại.

Ví dụ: cho phép tối đa sáu lần kiểm tra, cách nhau năm giây. Nếu chưa đạt, playbook phải thất bại và báo rõ host/endpoint. Không retry vô hạn; điều đó có thể che lỗi thật và kéo dài thời gian gián đoạn.

## 4. Nơi thực thi phép kiểm tra quyết định ý nghĩa kết quả

Ansible thường chạy trên **control node** và thực hiện module ở **managed node** qua SSH, WinRM/PSRP hoặc kết nối network phù hợp. Cần xác định phép kiểm tra chạy ở đâu.

~~~text
                 Control node / Execution Environment
                       |                 |
                  SSH/WinRM           HTTP probe
                       |                 |
                       v                 v
                Managed node A      LB / public endpoint
                [app process]             |
                       |                  v
                  127.0.0.1:8080      Managed nodes A/B
                       |
                  database/cache
~~~

| Điểm kiểm tra | Phát hiện tốt | Không đại diện |
| --- | --- | --- |
| `127.0.0.1` trên managed node | Process, bind cục bộ, health nội bộ | Firewall vào host, DNS, LB, client path |
| Control node/EE dùng `delegate_to: localhost` | Kết nối từ môi trường chạy Ansible tới host/LB | Đường đi từ người dùng cuối ở mạng khác |
| Monitoring probe ở vùng người dùng | DNS/TLS/LB/network và hành vi endpoint từ vùng đó | Mọi chức năng hoặc mọi khu vực nếu chỉ có một điểm |
| API smoke test có tài khoản thử | Luồng xác thực và chức năng quan trọng | Mọi edge case hoặc tải thực tế |

Ví dụ `ansible.builtin.uri` không có `delegate_to` trên một play Linux qua SSH sẽ thực thi tại **managed node**. Nếu thêm `delegate_to: localhost`, request thường chạy trên **controller hoặc bên trong Execution Environment**. `localhost` của EE có thể không cùng network với laptop phát lệnh.

Với Windows, có thể dùng `ansible.windows.win_uri` và các module Windows tương ứng trên managed node. Với thiết bị mạng, kiểm tra định tuyến, interface hoặc giao thức thường dùng collection của nền tảng và API telemetry; không giả định thiết bị có Python hay chạy `uri` như Linux.

## 5. Ví dụ thực hành: xác minh dịch vụ web sau khi áp dụng cấu hình

Để có một ví dụ tự chứa, dùng Nginx trên Linux có `systemd`. Mục tiêu là minh họa thiết kế hậu kiểm bằng một endpoint `/health` trả về `ready`. Đây là **dịch vụ web mẫu**; trong ứng dụng thật, endpoint readiness phải thể hiện những dependency quan trọng của chính ứng dụng.

Giả định:

- Các host thử nghiệm đã kết nối qua SSH và tài khoản Ansible có quyền `become`.
- Repository package cung cấp Nginx; hệ điều hành dùng `systemd` và đường dẫn cấu hình `/etc/nginx/conf.d/*.conf` được Nginx nạp từ cấu hình chính.
- Cổng 8080 chưa bị chiếm và việc mở listener ở host thử nghiệm được phép.
- Không dùng hostname/địa chỉ ví dụ để thao tác trên môi trường production.

### 5.1. Inventory

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    web_servers:
      hosts:
        web01.example.invalid:
          ansible_host: 192.0.2.21
        web02.example.invalid:
          ansible_host: 192.0.2.22
~~~

Địa chỉ `192.0.2.0/24` và tên miền `.invalid` chỉ dùng cho tài liệu. Thay bằng host trong lab mà bạn được phép quản lý.

### 5.2. Template cấu hình

Tạo `playbooks/templates/health.conf.j2`:

~~~nginx
server {
    listen 8080;
    server_name _;

    location = /health {
        default_type text/plain;
        add_header Cache-Control "no-store" always;
        return 200 "ready";
    }
}
~~~

Nginx trả một body cố định giúp minh họa kiểm tra status **và** nội dung. Nó **chưa chứng minh** ứng dụng thật hoạt động, bởi không đọc database hoặc xử lý request nghiệp vụ nào.

### 5.3. Playbook cấu hình và hậu kiểm cục bộ

Tạo `playbooks/configure-and-verify.yml`:

~~~yaml
---
- name: Cấu hình Nginx và kiểm tra dịch vụ sau thay đổi
  hosts: web_servers
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    health_port: 8080
    expected_health_body: ready

  tasks:
    - name: Bảo đảm Nginx đã được cài
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Bảo đảm Nginx được khởi động
      ansible.builtin.systemd_service:
        name: nginx
        enabled: true
        state: started

    - name: Phân phối cấu hình health endpoint
      ansible.builtin.template:
        src: templates/health.conf.j2
        dest: /etc/nginx/conf.d/ansible-health.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Reload nginx

    - name: Kiểm tra cú pháp cấu hình Nginx hiện tại
      ansible.builtin.command: nginx -t
      changed_when: false

    - name: Áp dụng reload được thông báo trước hậu kiểm
      ansible.builtin.meta: flush_handlers

    - name: Thu thập thông tin các service
      ansible.builtin.service_facts:

    - name: Kiểm tra service Nginx đang chạy
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - "ansible_facts.services['nginx.service'].state == 'running'"
        fail_msg: "Nginx service chưa ở trạng thái running"

    - name: Chờ HTTP listener sẵn sàng ở cổng nội bộ
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ health_port }}"
        state: started
        timeout: 30

    - name: Kiểm tra HTTP status và nội dung health endpoint
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ health_port }}/health"
        method: GET
        return_content: true
        status_code: 200
        timeout: 5
      register: local_health
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (local_health.status | default(0)) == 200 and
        (local_health.content | default('') | trim) == expected_health_body

  handlers:
    - name: Reload nginx
      ansible.builtin.systemd_service:
        name: nginx
        state: reloaded
~~~

Đối với một máy đã chạy cấu hình đúng, module theo trạng thái mong muốn thường trả `ok` thay vì `changed`. Khi template đổi, handler được gọi; lệnh `meta: flush_handlers` bảo đảm reload diễn ra **trước** khi kiểm tra listener và HTTP. Nếu không flush, handler có thể chỉ chạy ở cuối play và hậu kiểm vô tình đo phiên bản cấu hình cũ.

**Ý nghĩa từng kiểm tra:**

1. `nginx -t` phát hiện nhiều lỗi cú pháp trước reload; nó không thay thế thử chức năng.
2. `service_facts` trả thông tin dịch vụ, `assert` xác minh key `nginx.service` và trạng thái `running` ở host systemd giả định.
3. `wait_for` chờ TCP listener trong thời hạn 30 giây, giúp tách lỗi startup khỏi lỗi HTTP.
4. `uri` thử yêu cầu HTTP, mã 200 và body `ready`. `retries`/`until` cho phép dịch vụ hội tụ có giới hạn.
5. `serial: 1` xử lý từng host; nếu tác vụ thất bại, playbook dừng xử lý theo chính sách `any_errors_fatal`, nhưng **không tự rollback** host vừa cấu hình.

**Giới hạn của ví dụ:** Nginx config phải thực sự include thư mục `conf.d`, và `listen 8080` phải không xung đột với các cấu hình khác. Phần cài đặt là minh họa cho lab; trong production nên tách role baseline/package khỏi role hậu kiểm, xác thực cấu hình ứng viên **trước khi ghi đè cấu hình đang dùng**, và xây dựng phương án phục hồi đã được thử nghiệm. HTTP plaintext trên cổng 8080 chỉ dùng trong lab; endpoint công khai cần TLS, firewall và cơ chế xác thực phù hợp.

### 5.4. Chạy và kiểm tra sơ bộ

~~~bash
# Kiểm tra phạm vi host
ansible-inventory -i inventories/lab/hosts.yml --graph

# Kiểm tra cú pháp và cách Ansible phân tích playbook
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/configure-and-verify.yml --syntax-check

# Áp dụng trên lab được phép
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/configure-and-verify.yml
~~~

Việc thử `--check --diff` có thể hữu ích cho thay đổi cấu hình, nhưng một số module/handler không hỗ trợ check mode đầy đủ và những file chưa thật sự tạo có thể khiến bước hậu kiểm sau đó không có điều kiện thực hiện. Do đó một lượt `--check` **không chứng minh** luồng cài mới hoặc startup/reload sẽ thành công. Hãy triển khai thử thật trong môi trường cách ly, có thể phục hồi.

## 6. Tách hậu kiểm thành playbook độc lập

Trong hệ thống lớn, bạn thường cần chạy lại hậu kiểm **mà không thay đổi cấu hình**: sau bảo trì, khi điều tra sự cố, hoặc ngay trước khi mở rộng rollout. Có thể tách playbook chỉ đọc kiểm tra:

~~~yaml
# playbooks/verify-web.yml
---
- name: Hậu kiểm dịch vụ web đã được cấu hình
  hosts: web_servers
  gather_facts: false
  serial: 1

  vars:
    health_port: 8080
    expected_body: ready

  tasks:
    - name: Kiểm tra listener cục bộ
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ health_port }}"
        timeout: 30

    - name: Thử chức năng HTTP trong giới hạn thời gian
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ health_port }}/health"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: probe
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (probe.status | default(0)) == 200 and
        (probe.content | default('') | trim) == expected_body
~~~

Playbook này không cài package, viết file hay restart service. Dù vậy, nó vẫn cần **quyền kết nối vào host** và các công cụ/collection phù hợp. Bảo đảm phép kiểm tra không làm thay đổi dữ liệu nghiệp vụ (ví dụ dùng GET không tạo giao dịch); với endpoint thật, đừng giả định một HTTP GET bất kỳ đều không có tác dụng phụ.

Lệnh chạy lại sau khi triển khai:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml playbooks/verify-web.yml
~~~

Việc tách hậu kiểm khỏi cấu hình cũng tạo ra một tín hiệu rõ ràng cho pipeline: **cấu hình thành công** và **hành vi dịch vụ đạt yêu cầu** là hai điều kiện riêng.

## 7. Kiểm tra từ bên ngoài host và qua TLS

Kiểm tra `127.0.0.1` chỉ chứng minh đường cục bộ. Nếu người dùng đến qua DNS, load balancer, firewall và HTTPS, cần chạy thêm một phép kiểm tra từ vị trí **có tuyến mạng tương đương**:

~~~yaml
- name: Kiểm tra HTTPS từ control node đến endpoint được cấp
  ansible.builtin.uri:
    url: "{{ public_health_url }}"
    method: GET
    status_code: 200
    validate_certs: true
    timeout: 10
    return_content: true
  register: public_probe
  changed_when: false
  delegate_to: localhost
  become: false
  retries: 3
  delay: 5
  until: (public_probe.status | default(0)) == 200
~~~

Biến `public_health_url` phải được lấy từ cấu hình môi trường đã xác minh, ví dụ `https://api.staging.example.invalid/health`. Dùng URL có giao thức `https` và chứng chỉ được xác thực. Tránh `validate_certs: false` trong môi trường vận hành vì nó có thể che lỗi chứng chỉ hoặc nguy cơ giả mạo endpoint.

Nếu task trên được chạy trong một play cho nhiều host, nó sẽ được **ủy quyền** sang controller cho từng host. Khi probe vào **một URL chung** của load balancer, nhiều lần chạy có thể đo cùng một nhóm backend mà không chứng minh chính host vừa cập nhật được kiểm tra. Muốn kiểm tra trực tiếp từng backend, dùng một endpoint phù hợp với host và bảo đảm HTTPS/SNI/certificate vẫn hợp lệ; còn muốn kiểm tra tuyến người dùng thực, dùng probe qua LB nhưng kết hợp kiểm tra identity/version/backend được trả về.

**Không cố tạo sự chính xác giả:** probe từ controller chỉ phản ánh đường mạng của controller/EE. Nếu vị trí này khác mạng người dùng, hãy bổ sung synthetic monitoring hoặc test runner tại khu vực người dùng quan trọng.

## 8. Kiểm tra JSON và đúng phiên bản ứng dụng

Một health endpoint tốt có thể trả JSON có cấu trúc:

~~~json
{
  "status": "ok",
  "version": "2.4.1",
  "dependencies": {
    "database": "ok",
    "cache": "ok"
  }
}
~~~

Giả sử API thật có hợp đồng dữ liệu như trên, bạn có thể kiểm tra:

~~~yaml
- name: Đọc trạng thái readiness
  ansible.builtin.uri:
    url: "http://127.0.0.1:8080/ready"
    method: GET
    status_code: 200
    return_content: true
    timeout: 5
  register: readiness
  changed_when: false
  retries: 6
  delay: 5
  until: >-
    (readiness.status | default(0)) == 200 and
    (readiness.json.status | default('')) == 'ok'

- name: Xác nhận phiên bản và các phụ thuộc thiết yếu
  ansible.builtin.assert:
    that:
      - readiness.json.version == expected_release_version
      - readiness.json.dependencies.database == 'ok'
      - readiness.json.dependencies.cache == 'ok'
    fail_msg: "Readiness/phiên bản hoặc phụ thuộc chưa đúng kỳ vọng"
~~~

`uri` có thể đưa phản hồi JSON vào `readiness.json` khi response là JSON hợp lệ với content type thích hợp. Nếu API trả HTML, plaintext, lỗi 401 hoặc không có khóa như dự kiến, hậu kiểm phải thất bại rõ ràng; không nên tự chuyển mọi phản hồi thành «khỏe».

Biến `expected_release_version` phải đến từ **manifest của đúng artifact đã triển khai**. Một symlink hoặc process `running` chưa chứng minh ứng dụng đã nạp bản mới nếu restart/reload bị bỏ qua. Kiểm tra version từ API hoặc một nguồn runtime đáng tin cậy giúp phát hiện lỗi này.

Với endpoint yêu cầu xác thực, cấp token qua Vault hoặc secret manager, đặt `no_log: true` ở task có credential/response nhạy cảm và dùng tài khoản thử có quyền tối thiểu. Không để secret hoặc dữ liệu cá nhân xuất hiện trong `fail_msg`, debug hay artifact CI.

## 9. Ghép hậu kiểm vào chiến lược triển khai nhiều máy

Một quy trình rolling deployment điển hình:

~~~text
Build/test artifact đã xác thực
             |
             v
Chọn canary hoặc host đầu tiên
             |
             v
Pre-check baseline và khả năng truy cập
             |
             v
Drain host khỏi load balancer (nếu có)
             |
             v
Áp dụng cấu hình / kích hoạt release
             |
             v
Reload/restart theo điều kiện
             |
             v
Post-check local + readiness + version
             |
             v
Post-check từ điểm ngoài host
          /       \
        Đạt      Không đạt
         |          |
         v          v
Rejoin traffic   Dừng rollout
         |       Phục hồi nếu an toàn
         v          |
Kiểm tra metric   Kiểm tra lại phục hồi
         |
         v
Host/batch tiếp theo
~~~

`serial: 1` hoặc một tỷ lệ batch giúp giới hạn số máy đang thay đổi. Nhưng `serial` **không tự điều khiển load balancer**, không giữ session và không chứng minh lượng capacity còn lại đủ phục vụ người dùng.

Trong Ansible, có thể dùng:

- `notify` và handler để reload/restart khi cấu hình thực sự đổi.
- `meta: flush_handlers` để bảo đảm dịch vụ đã áp dụng thay đổi trước khi test.
- `register` để lưu kết quả probe theo host, `assert` để nêu điều kiện hợp lệ.
- `retries`, `delay`, `until` để chờ trạng thái cần hội tụ, có giới hạn thời gian.
- `serial`, `any_errors_fatal` và chính sách lỗi để ngừng rollout; `block/rescue/always` để tổ chức phục hồi khi còn đủ điều kiện thực thi.

### 9.1. Một `rescue` minh họa ý tưởng phục hồi

~~~yaml
# Đoạn task minh họa; cần có baseline và điều kiện restore riêng
- name: Triển khai và hậu kiểm có nhánh xử lý lỗi
  block:
    - name: Kích hoạt cấu hình đã được chuẩn bị
      ansible.builtin.command: /usr/local/sbin/activate-config
      changed_when: true

    - name: Xác nhận API trả trạng thái tốt
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: true
      register: health_after_change
      changed_when: false

    - name: Kiểm tra nội dung đáp ứng
      ansible.builtin.assert:
        that:
          - (health_after_change.content | trim) == 'ready'

  rescue:
    - name: Báo lỗi để ngừng triển khai và kích hoạt runbook phục hồi
      ansible.builtin.fail:
        msg: "Hậu kiểm thất bại; cần phục hồi theo runbook đã kiểm thử"
~~~

Các lệnh `activate-config` ở trên là **placeholder, không phải chương trình có sẵn**. Mẫu chỉ thể hiện nhánh lỗi, **chưa tự thực hiện rollback**. Để phục hồi thật, phải lưu trạng thái trước thay đổi, chuẩn bị snapshot/artifact cũ, xác minh cách khôi phục và kiểm tra sau phục hồi. `rescue` không bảo đảm xử lý được trường hợp host mất kết nối hoặc lỗi bên ngoài cơ chế task failure.

### 9.2. Rollback không đồng nghĩa chỉ restart

Với dịch vụ dùng dữ liệu bền vững, đổi lại binary hoặc tệp cấu hình có thể chưa đủ. Database migration, phiên bản API, credentials hoặc trạng thái queue đã thay đổi có thể khiến release cũ không còn tương thích. Kế hoạch hậu kiểm cần gắn với **điều kiện rollback có thể thực hiện**, điều kiện phải chuyển sang xử lý thủ công và ngưỡng gọi người trực.

## 10. Hậu kiểm phải tránh tạo tác động phụ

Một functional test cũng có thể gây lỗi nếu được thiết kế kém:

| Cách kiểm tra | Rủi ro | Cách làm phù hợp |
| --- | --- | --- |
| `GET /health` trả 200 cố định | «Xanh giả» dù app hoặc DB lỗi | Tách liveness và readiness, kiểm tra phụ thuộc thiết yếu |
| Chạy thao tác tạo/xóa dữ liệu thật | Thay đổi dữ liệu sản xuất hoặc gây trùng giao dịch | Dùng tài khoản và dữ liệu thử có cleanup, ưu tiên luồng chỉ đọc |
| Test với quyền admin rộng | Có thể sửa/xóa tài nguyên ngoài phạm vi | Tài khoản thử quyền tối thiểu |
| Gửi quá nhiều request cùng lúc | Tự tạo tải và che lỗi đo | Rate limit, batch nhỏ, timeout có chủ đích |
| In response hoặc header có token | Lộ secret trong CI/log | `no_log`, lọc thông tin nhạy cảm |
| Retry vô hạn | Kéo dài sự cố, cản trở dừng rollout | Retry/timeout hữu hạn và tiêu chí dừng |
| Xem body `ok` là đủ | Không biết đúng backend/version | Kiểm tra version, identity và một luồng nghiệp vụ phù hợp |
| Tắt kiểm tra chứng chỉ TLS | Che lỗi bảo mật/định tuyến | Dùng trust store đúng và `validate_certs: true` |

Tránh dùng endpoint thật yêu cầu dữ liệu nhạy cảm chỉ để «test nhanh». Nếu cần kiểm tra sâu, xây dựng **synthetic transaction** riêng có dữ liệu giả, quota, tài khoản và cơ chế dọn dẹp an toàn.

## 11. Chẩn đoán khi hậu kiểm thất bại

| Triệu chứng | Có thể do | Đường kiểm tra |
| --- | --- | --- |
| Service không có trong `service_facts` | Chưa cài, tên service sai, service manager khác | Kiểm tra package, unit và tên service |
| Service `running` nhưng `wait_for` timeout | Chưa bind cổng, bind nhầm interface, crash loop, firewall local | Logs, cấu hình listener, `ss`/`netstat` |
| TCP kết nối được, HTTP trả 502/503 | Reverse proxy/upstream hoặc dependency lỗi | Nginx/app logs, upstream health, DB/cache |
| HTTP 200 nhưng body/version sai | Config cũ, process chưa reload, route nhầm backend | Handler, endpoint identity, release manifest |
| Local health đạt, kiểm tra ngoài thất bại | Firewall, LB, DNS, TLS, route, network policy | Probe từ đúng điểm, LB backend, chứng chỉ |
| Tất cả host đạt nhưng khách hàng vẫn lỗi | End-to-end path hoặc luồng nghiệp vụ chưa được test | Synthetic transaction, logs, metrics và trace |
| Thỉnh thoảng thất bại | Startup race, timeout, tài nguyên, cân bằng tải không đều | Retry giới hạn, phân tích lỗi theo host/zone |
| `--check` không chạy được probe | Module không hỗ trợ check mode hoặc trạng thái thử chưa tồn tại | Chạy post-check thật trong môi trường được phép |
| `assert` lỗi «undefined» | Response không có JSON/key như dự kiến | Kiểm tra status, content type, schema với thông tin không nhạy cảm |
| CI có kết quả khác máy phát triển | EE, inventory, proxy, DNS, CA, quyền truy cập khác | So sánh môi trường chạy và điểm quan sát |

Một quy trình điều tra tốt ghi nhận **hostname**, **version dự kiến**, **version đang chạy**, **endpoint**, **thời điểm**, **mã lỗi**, **số lần thử** và **điểm đo**. Với log nhạy cảm, chỉ ghi metadata cần thiết; đưa chi tiết có secret vào hệ thống log bảo vệ theo chính sách.

## 12. Kiểm tra trước và sau không phải một việc

**Pre-check** xác nhận môi trường ban đầu phù hợp để thay đổi: host đúng, service/baseline hiện hành hợp lệ, lưu được backup, có đường rollback và không có sự cố nghiêm trọng chưa xử lý.

**Post-check** xác nhận trạng thái **sau khi** thao tác hoàn tất và handler/restart đã được áp dụng. Cần so sánh với **kỳ vọng của phiên bản mới**, không dùng máy móc kỳ vọng từ trước thay đổi.

Ví dụ:

| Thời điểm | Giả định/kỳ vọng |
| --- | --- |
| Trước triển khai | `/version` trả `2.4.0`; cổng 8080 đang phục vụ ổn định |
| Sau triển khai | `/version` trả `2.4.1`; `/ready` đạt, giao thức HTTP/TLS và phụ thuộc bình thường |
| Sau rollback | `/version` trở lại `2.4.0`; readiness và đường người dùng vẫn đạt |

Việc xác nhận version cũ sau rollback là cần thiết: task khôi phục file có thể báo thành công nhưng process vẫn giữ version mới trong bộ nhớ nếu chưa restart đúng.

## 13. Tích hợp hậu kiểm vào CI/CD và vận hành lâu dài

Trong pipeline, có thể tách:

1. **Build và test artifact:** unit test, integration test, scan, xác thực version/digest.
2. **Static review:** `ansible-lint`, `--syntax-check`, xem inventory và biến đầu vào.
3. **Pre-check môi trường:** xác nhận baseline, kết nối, backup và điều kiện triển khai.
4. **Apply có kiểm soát:** cấu hình/triển khai theo canary hoặc batch, không đổi toàn bộ host cùng lúc.
5. **Post-check tự động:** local health, readiness, version, end-to-end probe và metrics.
6. **Quyết định phát hành:** chỉ đưa host trở lại traffic/mở rộng batch khi đạt; nếu không, dừng và kích hoạt quy trình phục hồi.

Sau triển khai, có thể chạy playbook hậu kiểm định kỳ hoặc dùng monitoring chuyên dụng để phát hiện drift/sự cố runtime. **Ansible không thay thế hệ thống giám sát liên tục**: một phép thử đạt tại thời điểm deploy không đảm bảo dịch vụ vẫn khỏe nhiều giờ sau.

Khi tái sử dụng qua nhiều ứng dụng, xây role `service_verification` nhận đầu vào như service name, port, endpoint, expected status/body/version và timeout. Khai báo hợp đồng biến với `meta/argument_specs.yml` khi phù hợp, đồng thời giữ cách kiểm tra đặc thù ứng dụng ở task/plugin riêng. Không cố viết một test duy nhất cho mọi giao thức và mọi loại dịch vụ.

## 14. Tình huống áp dụng thực tế

Một nhóm vận hành 12 máy ứng dụng sau Nginx load balancer. Trước đây pipeline chỉ kiểm tra `systemctl is-active` và đánh dấu deploy thành công. Một lần cập nhật làm reverse proxy trỏ vào upstream sai. Service Nginx vẫn `running` trên mọi máy, nhưng người dùng nhận HTTP 502.

Nhóm bổ sung quy trình:

- Trước triển khai, xác nhận baseline, phiên bản đang chạy và health từ cả host lẫn LB.
- Cập nhật một canary, reload cấu hình, thử `/health` nội bộ và endpoint ứng dụng, kiểm tra version đúng.
- Từ mạng có tuyến tương đương người dùng, gửi HTTPS request qua LB; xác nhận chứng chỉ, HTTP status, nội dung và metrics tỷ lệ lỗi.
- Chỉ rejoin canary và tiếp tục batch mới khi đạt; nếu thất bại, dừng rollout, kiểm tra cấu hình/route và dùng bản đã biết tốt để phục hồi theo runbook.
- Lưu kết quả theo host và release digest để điều tra và kiểm toán.

Với cách này, một task `changed: true` hoặc một service `running` chỉ là **một tín hiệu** trong bộ kiểm tra. Quyết định phát hành dựa trên hành vi thực tế tại đúng điểm quan sát.

## 15. Bài tập thực hành

1. **Thiết kế test matrix:** cho dịch vụ HTTP trên ba host, xác định precondition, expected status/body/version, thời hạn, điểm đo, điều kiện dừng và nơi lưu bằng chứng.
2. **Kiểm tra theo tầng:** chạy `service_facts`, `wait_for`, `uri` trong lab và ghi nhận lớp nào phát hiện được từng lỗi giả định: service dừng, port sai, endpoint trả 404, body sai.
3. **Tách verify-only:** xây playbook hậu kiểm độc lập, chạy lại hai lần và xác minh nó không làm thay đổi cấu hình hay restart process.
4. **Thử hội tụ:** cho dịch vụ mẫu cố ý phản hồi chậm, đặt `retries` và `delay` có giới hạn. So sánh lỗi timeout với lỗi HTTP status và lỗi business contract.
5. **Từ bên ngoài:** so sánh probe trên managed node với `delegate_to: localhost`; tạo một cấu hình firewall ở lab khiến local đạt nhưng external thất bại, rồi giải thích bằng chứng.
6. **Tích hợp rollout:** triển khai từng host bằng `serial: 1`, chỉ cho host tiếp theo được xử lý khi hậu kiểm đạt. Thảo luận vì sao `serial` không tự drain/rejoin load balancer.
7. **Thiết kế rollback:** lưu release manifest trước thay đổi; mô tả cách xác nhận rollback thật sự đưa phiên bản cũ và chức năng trở lại, bao gồm các giới hạn liên quan database.

## 16. Câu hỏi tự kiểm tra

**Hỏi:** Service `running` và cổng 8080 mở đã đủ kết luận ứng dụng hoạt động chưa?

**Đáp:** Chưa. Đó là bằng chứng ở tầng process và TCP. Cần thêm kiểm tra giao thức, nội dung đáp ứng, phiên bản và các dependency/luồng chức năng quan trọng.

**Hỏi:** Vì sao dùng `meta: flush_handlers` trước hậu kiểm?

**Đáp:** Vì một handler reload/restart có thể được hoãn đến cuối play. Flush giúp bảo đảm hậu kiểm đo trạng thái **đã áp dụng** thay đổi, thay vì process/config cũ.

**Hỏi:** `--check --diff` qua có thay được post-check thực tế không?

**Đáp:** Không. Check mode dự báo một phần thay đổi và không phải mọi module đều chạy đầy đủ trong chế độ này; nó không chứng minh dịch vụ đã thực sự reload, khởi động hay xử lý request mới.

**Hỏi:** Local HTTP 200 nhưng kiểm tra qua HTTPS load balancer thất bại thì sao?

**Đáp:** Cần điều tra đường đi từ điểm quan sát: DNS, TLS, firewall, LB, backend route và quyền truy cập. Local đạt chỉ chứng minh đường cục bộ.

**Hỏi:** Nếu post-check thất bại, có thể cho các host còn lại tiếp tục để «xem lỗi có lặp lại» không?

**Đáp:** Với triển khai thông thường, nên dừng rollout theo chính sách và điều tra host đã lỗi trước khi mở rộng ảnh hưởng. Việc thử nghiệm có chủ đích cần môi trường và ngưỡng rủi ro được phê duyệt riêng.

**Ghi nhớ:** Hậu kiểm chức năng sau cấu hình phải chứng minh **dịch vụ trả đúng hành vi mong đợi từ đúng điểm quan sát**, trong thời hạn được xác định và với tiêu chí thất bại rõ ràng. Kết hợp `service_facts`, `wait_for`, `uri`, `assert`, `register`, `until`, handlers, rollout theo batch và kế hoạch phục hồi sẽ giúp Ansible vận hành nhiều máy nhất quán hơn.
