# Chờ dịch vụ bằng wait_for hoặc kiểm tra HTTP bằng uri

## 1. Vì sao phải chờ và kiểm tra readiness?

Trong vận hành hạ tầng bằng Ansible, nhiều tác vụ có tính bất đồng bộ về mặt thực tế. Playbook có thể cài package, ghi file cấu hình, khởi động service hoặc gọi API triển khai; nhưng task trả về thành công chưa có nghĩa dịch vụ đã sẵn sàng nhận yêu cầu tiếp theo.

Ví dụ sau khi khởi động một web service:

- Tiến trình đã được tạo nhưng socket chưa lắng nghe.
- Cổng TCP đã mở nhưng ứng dụng còn khởi tạo cache hoặc kết nối database.
- HTTP endpoint trả 503 trong lúc dependency chưa sẵn sàng.
- Endpoint /health trả 200 nhưng payload lại báo degraded.

Ansible có hai module thường dùng để xử lý các tình huống này:

- **ansible.builtin.wait_for**: chờ một điều kiện kết nối hoặc tài nguyên, chẳng hạn cổng TCP mở/đóng, file xuất hiện hoặc socket path tồn tại.
- **ansible.builtin.uri**: gửi HTTP/HTTPS request, kiểm tra status code, header, nội dung phản hồi hoặc dữ liệu JSON của API.

wait_for xác nhận một điều kiện kỹ thuật nền tảng. uri xác nhận hành vi ở tầng HTTP. Hai module bổ sung cho nhau; không dùng “cổng mở” để đại diện cho “ứng dụng hoạt động đúng”.

## 2. Chọn wait_for hay uri?

| Yêu cầu | Module phù hợp | Điều được chứng minh |
|---|---|---|
| TCP port bắt đầu lắng nghe | wait_for | Có thể kết nối TCP tới host/port từ vị trí probe |
| TCP port đã đóng | wait_for, state stopped | Điều kiện cổng đóng được quan sát trong thời gian chờ |
| File xuất hiện | wait_for với path | Đường dẫn/file tồn tại |
| Unix socket xuất hiện | wait_for với path | Socket path đã xuất hiện |
| HTTP endpoint trả status mong muốn | uri | Request nhận được mã trạng thái được chấp nhận |
| API trả JSON có field cụ thể | uri + register + assert/until | Response đáp ứng hợp đồng nội dung đã khai báo |
| HTTPS endpoint | uri | Có phản hồi HTTPS hợp lệ theo chính sách xác minh TLS |
| Người dùng truy cập được dịch vụ | uri từ probe host/load balancer | Đường truy cập được kiểm tra tại vị trí thực thi request |

~~~mermaid
flowchart TD
    A["Cần chờ điều kiện sau triển khai"] --> B{"Điều kiện TCP, file hoặc socket?"}
    B -->|"Có"| C["ansible.builtin.wait_for"]
    B -->|"Không"| D{"Cần xác minh HTTP/HTTPS/API?"}
    D -->|"Có"| E["ansible.builtin.uri"]
    D -->|"Không"| F["Chọn probe phù hợp giao thức"]
    C --> G["Xác minh readiness theo yêu cầu"]
    E --> G
    F --> G
~~~

Ví dụ: chờ cổng 8080 mở là bước hợp lý sau khi process khởi động; tiếp theo gọi /health và yêu cầu JSON status=ok để xác nhận ứng dụng sẵn sàng. Nếu dịch vụ dùng giao thức khác HTTP, uri không phải công cụ phù hợp.

## 3. Chờ cổng TCP bằng wait_for

### 3.1. Chờ cổng bắt đầu lắng nghe

Giả sử ứng dụng lắng nghe TCP port 8080. Một task có thể chờ tối đa 60 giây:

~~~yaml
- name: Chờ ứng dụng mở cổng TCP 8080
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 8080
    state: started
    delay: 2
    timeout: 60
~~~

- host là địa chỉ module sẽ thử kết nối. 127.0.0.1 là loopback của máy nơi task thực sự chạy.
- port là cổng TCP cần kiểm tra.
- state: started chờ đến khi cổng bắt đầu lắng nghe/kết nối được.
- delay đợi trước khi bắt đầu kiểm tra.
- timeout là thời gian tối đa chờ điều kiện đạt.

Module mặc định chạy trên managed node của task. Vì vậy, ví dụ trên probe từ chính máy ứng dụng, không phải máy người dùng cuối. Nếu cần kiểm tra từ load balancer hoặc máy giám sát, phải đặt task ở đúng host kiểm tra, ví dụ dùng delegate_to.

### 3.2. Chờ cổng đóng

Một số thao tác yêu cầu chắc chắn listener cũ không còn hoạt động:

~~~yaml
- name: Chờ ứng dụng cũ ngừng lắng nghe cổng 8080
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 8080
    state: stopped
    timeout: 45
~~~

state: stopped hữu ích trong quy trình dừng dịch vụ, nhưng port đóng không chứng minh process đã biến mất hoàn toàn. Tiến trình có thể vẫn tồn tại nhưng chưa bind socket. Nếu cần xác nhận process đã kết thúc, dùng module quản lý service/process hoặc một phép kiểm tra phù hợp khác.

### 3.3. Chờ file hoặc socket xuất hiện

~~~yaml
- name: Chờ file báo hoàn tất xuất hiện
  ansible.builtin.wait_for:
    path: /var/lib/myapp/ready.marker
    state: present
    timeout: 90

- name: Chờ socket ứng dụng xuất hiện
  ansible.builtin.wait_for:
    path: /run/myapp/myapp.sock
    state: present
    timeout: 30
~~~

Đường dẫn xuất hiện chưa chứng minh nội dung file đúng, file được ghi hoàn chỉnh, socket nhận request hoặc quyền truy cập hợp lệ. Nếu cần kiểm tra sâu, dùng stat, slurp hoặc một client/probe chuyên dụng sau bước wait.

## 4. Kiểm tra HTTP bằng uri

### 4.1. Kiểm tra status code

Sau khi cổng mở, gọi health endpoint:

~~~yaml
- name: Kiểm tra endpoint health trả HTTP 200
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
  register: health_response
  changed_when: false
~~~

Nếu response status không nằm trong status_code, task thường được đánh dấu failed. return_content yêu cầu giữ nội dung phản hồi trong kết quả để task sau kiểm tra. changed_when: false phù hợp với request GET chỉ đọc.

uri chạy trên host nơi task được thực thi. Nếu gọi 127.0.0.1, module truy cập loopback tại host đó. Muốn kiểm tra từ control node, dùng delegate_to: localhost; nếu kiểm tra từ probe host, delegate tới host ấy. Chọn vị trí probe theo câu hỏi cần trả lời: readiness local hay network reachability từ một vùng khác.

### 4.2. Kiểm tra nội dung JSON

Giả sử API trả:

~~~json
{
  "status": "ok",
  "database": "connected"
}
~~~

Có thể kiểm tra cấu trúc và giá trị:

~~~yaml
- name: Gọi health endpoint và lấy JSON
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
  register: app_health
  changed_when: false

- name: Xác nhận ứng dụng và database sẵn sàng
  ansible.builtin.assert:
    that:
      - app_health.json is defined
      - app_health.json.status | default('') == 'ok'
      - app_health.json.database | default('') == 'connected'
    fail_msg: "Ứng dụng chưa đạt readiness contract"
~~~

Truy cập thuộc tính json phù hợp khi response có JSON hợp lệ để module parse. Nếu API trả văn bản, kiểm tra content hoặc header theo hợp đồng. Tránh truy cập sâu vào key chưa tồn tại; dùng default cho field tùy chọn hoặc assertion để báo lỗi rõ ràng.

### 4.3. Kiểm tra nội dung văn bản

~~~yaml
- name: Kiểm tra endpoint trả text readiness
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/ready
    method: GET
    status_code: 200
    return_content: true
  register: readiness
  changed_when: false

- name: Yêu cầu nội dung phản hồi đúng
  ansible.builtin.assert:
    that:
      - readiness.content | default('') == 'READY'
    fail_msg: "Endpoint không trả READY"
~~~

So sánh chuỗi chính xác chỉ phù hợp nếu API cam kết không có newline hoặc whitespace thừa. Trong hệ thống thật, có thể cần chuẩn hóa có kiểm soát hoặc parse JSON thay vì so sánh chuỗi thô.

## 5. Retry, delay và until

Không phải dịch vụ nào cũng sẵn sàng ngay lần gọi đầu. Ansible cho phép kết hợp register, retries, delay và until:

~~~yaml
- name: Chờ health endpoint sẵn sàng
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
    timeout: 5
  register: health_response
  changed_when: false
  retries: 12
  delay: 5
  until:
    - health_response.status | default(0) == 200
    - health_response.json is defined
    - health_response.json.status | default('') == 'ok'
~~~

Ansible thử lại theo số lần retry và chờ delay giữa các lần. until đánh giá kết quả đã register; khi toàn bộ điều kiện trong danh sách đúng, task kết thúc thành công. Nếu hết số lần mà điều kiện còn sai, task thất bại.

Thời gian thực tế còn phụ thuộc thời gian từng request. uri có timeout riêng cho request; wait_for có timeout cho toàn bộ quá trình chờ. Không đặt timeout từng request quá dài nếu còn nhiều retry, vì tổng thời gian có thể vượt cửa sổ triển khai.

### Cho phép trạng thái 503 tạm thời

Nếu ứng dụng trả 503 trong lúc khởi tạo, có thể chấp nhận rõ cả 503 và 200 rồi dùng until để chờ 200:

~~~yaml
- name: Chờ API hết trạng thái khởi tạo
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code:
      - 200
      - 503
    return_content: true
    timeout: 4
  register: api_health
  changed_when: false
  retries: 10
  delay: 3
  until: api_health.status | default(0) == 200
~~~

Cách này chỉ hợp lý khi 503 được xác định là trạng thái tạm trong lúc khởi động. Không chấp nhận mọi HTTP status để retry; 401, 404 hoặc lỗi TLS/DNS có thể là cấu hình sai cần dừng ngay.

Không đặt failed_when: false trên diện rộng chỉ để retry mọi lỗi. Nó có thể biến lỗi DNS, TLS hoặc URL sai thành một vòng chờ dài và làm mờ nguyên nhân thật.

## 6. Quy trình kết hợp: chờ cổng rồi kiểm tra HTTP

~~~yaml
---
- name: Triển khai và xác minh ứng dụng web
  hosts: app_servers
  become: true
  tasks:
    - name: Khởi động dịch vụ ứng dụng
      ansible.builtin.service:
        name: myapp
        state: started
        enabled: true

    - name: Chờ cổng TCP 8080 lắng nghe
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: 8080
        state: started
        delay: 2
        timeout: 60

    - name: Chờ API health trả trạng thái sẵn sàng
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: app_health
      changed_when: false
      become: false
      retries: 12
      delay: 5
      until:
        - app_health.status | default(0) == 200
        - app_health.json is defined
        - app_health.json.status | default('') == 'ok'

    - name: Xác nhận database đã sẵn sàng
      ansible.builtin.assert:
        that:
          - app_health.json.database | default('') == 'connected'
        fail_msg: "Ứng dụng mở cổng nhưng database chưa sẵn sàng"
~~~

Trình tự:

1. service yêu cầu ứng dụng chạy.
2. wait_for chờ TCP listener trên loopback.
3. uri gửi HTTP request và chờ response đạt điều kiện.
4. assert xác minh thêm dependency trong readiness contract.

Ví dụ giả định service tên myapp, ứng dụng nghe ở 8080, endpoint trả JSON và field database có giá trị connected. Điều chỉnh URL, cổng, user, quyền và hợp đồng response theo ứng dụng thực tế. Nếu service dùng systemd, có thể thay module service bằng systemd_service.

become: false ở task uri cho phép probe bằng user thường nếu không cần quyền root. Quyền điều khiển service không nhất thiết là quyền cần để gọi health endpoint.

## 7. Probe từ host khác bằng delegate_to

### 7.1. Local readiness

Nếu task không có delegate_to và dùng 127.0.0.1, từng managed node tự kiểm tra service của mình. Đây là cách phù hợp để xác minh từng instance sau deploy.

### 7.2. Probe từ control node

~~~yaml
- name: Kiểm tra endpoint từ control node
  ansible.builtin.uri:
    url: "http://{{ ansible_host }}:8080/health"
    method: GET
    status_code: 200
    return_content: true
  delegate_to: localhost
  register: external_probe
  changed_when: false
  become: false
~~~

Task vẫn thuộc play host hiện tại nhưng module thực thi trên localhost của Ansible. ansible_host phải là địa chỉ mà control node truy cập được. DNS, firewall, route hoặc load balancer khác nhau có thể làm kết quả probe này khác kết quả local.

### 7.3. Probe qua load balancer

Muốn xác minh người dùng truy cập được, hãy gọi URL qua DNS/load balancer/ingress thay vì chỉ loopback backend. Một request công khai có thể được load balancer chuyển đến backend bất kỳ; vì vậy probe công khai không chứng minh từng backend đều khỏe.

Một quy trình đầy đủ thường có hai lớp: probe local trên từng host để tìm instance lỗi, và probe qua load balancer sau khi backend pool được cập nhật để xác minh đường truy cập tổng thể.

## 8. HTTPS, authentication và bảo mật

### 8.1. HTTPS và xác minh chứng thư

~~~yaml
- name: Kiểm tra endpoint HTTPS
  ansible.builtin.uri:
    url: https://api.example.internal/health
    method: GET
    status_code: 200
    validate_certs: true
    return_content: true
  register: https_health
  changed_when: false
~~~

Giữ xác minh TLS khi kiểm tra dịch vụ thật. Với CA nội bộ, cài CA vào trust store đúng cách hoặc cấu hình trust phù hợp; không tắt xác minh chỉ để vượt qua lỗi chứng thư.

### 8.2. API cần token

~~~yaml
- name: Kiểm tra API có xác thực
  ansible.builtin.uri:
    url: https://api.example.internal/health
    method: GET
    headers:
      Authorization: "Bearer {{ health_api_token }}"
    status_code: 200
    validate_certs: true
  register: secure_health
  changed_when: false
  no_log: true
~~~

health_api_token nên đến từ Ansible Vault hoặc secret manager. no_log hạn chế secret xuất hiện trong output của task nhưng không thay thế việc bảo vệ nguồn secret, file cache, controller và log của hệ thống bên ngoài.

Health endpoint nên trả dữ liệu tối thiểu như status hoặc tên dependency. Tránh hiển thị token, connection string, query nhạy cảm hoặc stack trace ra endpoint không được bảo vệ. Không debug toàn bộ register result khi response có dữ liệu nhạy cảm.

Module uri chạy tại host được chọn cho task. Proxy environment, DNS, CA trust và network route phải đúng tại nơi thực thi request. Cùng URL có thể cho kết quả khác nhau khi một task chạy trên localhost và task khác chạy trên managed node.

## 9. Một số tình huống chờ khác

### 9.1. Chờ database TCP

~~~yaml
- name: Chờ database lắng nghe TCP 5432
  ansible.builtin.wait_for:
    host: "{{ db_host }}"
    port: 5432
    state: started
    timeout: 90
  delegate_to: localhost
  become: false
~~~

Vì task được delegate tới control node, kết nối được thử từ control node tới db_host. Nếu control node không có tuyến mạng tới database nhưng app host có, hãy đặt probe từ app host hoặc một probe host phù hợp.

Cổng 5432 mở không chứng minh database chấp nhận tài khoản, schema tồn tại hoặc query nghiệp vụ thành công. Cần module/client hoặc health endpoint chuyên biệt nếu yêu cầu xác minh sâu hơn.

### 9.2. Chờ SSH sau khi khởi tạo máy

~~~yaml
- name: Chờ SSH của máy mới sẵn sàng
  ansible.builtin.wait_for:
    host: "{{ ansible_host | default(inventory_hostname) }}"
    port: 22
    state: started
    delay: 5
    timeout: 180
  delegate_to: localhost
  become: false
~~~

Đây là probe từ control node. Cổng 22 mở chưa chứng minh SSH user, private key, host key hoặc quyền become đã đúng. Sau khi port sẵn sàng, vẫn phải thử Ansible connection và xác minh host key qua nguồn tin cậy.

### 9.3. Chờ listener cũ dừng trước restart

~~~yaml
- name: Chờ listener cũ dừng trước khi thay phiên bản
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 8080
    state: stopped
    timeout: 45
~~~

Sau khi port đóng, mới tiếp tục bước thay thế hoặc khởi động phiên bản mới. Không dùng điều kiện này để khẳng định process cũ đã dọn dữ liệu hoặc transaction; cần kiểm tra riêng nếu nghiệp vụ yêu cầu.

## 10. Đặt timeout và ngân sách chờ

Đợi quá ngắn gây false negative; đợi quá dài giữ tài nguyên và trì hoãn khắc phục. Mỗi bước cần timeout theo đặc tính ứng dụng và SLA.

| Giai đoạn | Thời gian minh họa | Ý nghĩa |
|---|---:|---|
| Chờ process mở port | Tối đa 60 giây | Startup ở tầng TCP |
| Mỗi HTTP request | 5 giây | Giới hạn thời gian một request |
| Retry HTTP | 12 lần, delay 5 giây | Cho phép ứng dụng warm up |
| Hậu kiểm dependency | Theo giới hạn riêng | Database/cache/queue |

Các con số chỉ là ví dụ. Thời gian thực tế gồm DNS, TCP handshake, TLS handshake, thời gian xử lý request và khoảng delay giữa lần thử.

Ngân sách chờ nên dựa trên p95/p99 startup đã đo, cửa sổ triển khai, số host chạy đồng thời, ảnh hưởng đến dependency và ngưỡng cảnh báo. Timeout của một request và timeout tổng của bước chờ là hai khái niệm khác nhau.

## 11. Khi chờ thất bại: xử lý có chủ đích

wait_for hoặc uri hết timeout thường làm play thất bại trên host liên quan. Đây là hành vi hợp lý nếu readiness là điều kiện bắt buộc để tiếp tục rollout.

Ví dụ thu thập chẩn đoán khi probe lỗi:

~~~yaml
- name: Kiểm tra readiness và thu thập chẩn đoán
  block:
    - name: Chờ API sẵn sàng
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: true
        timeout: 4
      register: health
      changed_when: false
      retries: 8
      delay: 5
      until: health.status | default(0) == 200

  rescue:
    - name: Thu thập trạng thái service
      ansible.builtin.command:
        argv:
          - systemctl
          - status
          - myapp
          - --no-pager
      register: service_diagnostics
      changed_when: false
      failed_when: false

    - name: Hiển thị thông tin chẩn đoán
      ansible.builtin.debug:
        var: service_diagnostics.stdout_lines
~~~

Đây là ví dụ cho Linux dùng systemd. failed_when: false được dùng có chủ đích để giữ output ngay cả khi service lỗi; không dùng nó cho bước readiness bắt buộc. Nếu rescue hoàn tất, Ansible có thể xem lỗi đã được xử lý và tiếp tục. Cần quyết định rõ có dừng rollout hoặc phát sinh lỗi cuối cùng hay không; không để pipeline coi dịch vụ chưa sẵn sàng là thành công.

Có thể dùng always để thu thập dữ liệu cần thiết cả khi block thành công lẫn thất bại. Không in secrets hoặc toàn bộ environment của process vào log.

Không retry vô hạn. Timeout hữu hạn giúp pipeline có điểm kết thúc, giữ log điều tra, cho orchestration quyết định retry/rollback và tránh giữ slot triển khai. Retry phù hợp với trạng thái tạm thời, không thay thế xử lý sai URL, chứng thư hết hạn, token sai hoặc firewall chặn.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| wait_for hết timeout dù service chạy | Sai host/interface, app bind IP khác, namespace khác | Kiểm tra bind address, route và nơi task thực thi |
| Cổng mở nhưng uri thất bại | App chưa ready, status/path sai | Kiểm tra readiness contract, log và response |
| uri gọi 127.0.0.1 nhưng không thấy app | Task chạy trên host khác do delegate_to | Xác định execution host và URL |
| HTTPS lỗi certificate | CA chưa tin cậy, hostname không khớp hoặc cert hết hạn | Cài CA/sửa cert, không tắt TLS verify |
| API trả 401/403 | Token hoặc quyền sai | Kiểm tra secret source và scope |
| API trả 503 liên tục | Dependency chưa sẵn sàng hoặc service lỗi | Kiểm tra database/cache/queue và log |
| health.json undefined | Response không phải JSON hợp lệ | Kiểm tra content type/body và hợp đồng API |
| Task chạy quá lâu | Request timeout lớn, retry/delay cộng dồn | Tính ngân sách tổng và timeout từng lớp |
| Local probe đạt nhưng người dùng vẫn lỗi | DNS, LB, ingress, firewall hoặc TLS | Thêm probe từ đường truy cập người dùng |
| failed=0 nhưng readiness chưa xác minh | Probe bị skipped hoặc lỗi bị ignore/rescue | Đối chiếu skipped/ignored/rescued và tiêu chí cuối |

## 13. Bài tập và tự kiểm tra

### Tình huống A — Chờ port

Sau khi bật service catalog, cần chờ TCP 9090 lắng nghe tối đa 45 giây. Hãy viết task.

**Gợi ý:**

~~~yaml
- name: Chờ catalog lắng nghe
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 9090
    state: started
    timeout: 45
~~~

### Tình huống B — Chờ HTTP readiness

API http://127.0.0.1:9090/health phải trả status 200 và JSON field status bằng ok. API có thể mất 30 giây để warm up.

**Gợi ý:** Dùng uri, register, return_content, timeout request ngắn, retries, delay và until kiểm tra cả HTTP status lẫn JSON field. Ngân sách retry phải đủ cho startup nhưng có giới hạn.

### Tình huống C — Probe từ đâu?

Bạn chạy play trên từng backend nhưng muốn xác minh load balancer truy cập được dịch vụ. Vì sao gọi 127.0.0.1 trên từng backend chưa đủ? Nên đặt probe ở đâu?

**Gợi ý:** Loopback chỉ xác minh instance trên host. Cần gọi URL qua DNS/load balancer từ probe host có network path giống người dùng; vẫn giữ probe local để nhận diện backend lỗi.

### Tình huống D — Xử lý 503

Endpoint trả 503 trong lúc khởi động nhưng có thể đạt 200 sau 20 giây. Vì sao không nên đưa mọi HTTP status vào status_code rồi chỉ assert status cuối?

**Gợi ý:** Chỉ chấp nhận trạng thái tạm thời đã xác định, ví dụ 503 và 200. Các mã lỗi auth/config khác cần dừng. Retry không nên che lỗi DNS/TLS hoặc endpoint sai.

### Câu hỏi tổng hợp

1. wait_for port mở chứng minh điều gì và không chứng minh điều gì?
2. Khi nào nên dùng uri thay vì wait_for?
3. uri với status_code 200 có đủ kết luận ứng dụng đúng nghiệp vụ không?
4. Vì sao 127.0.0.1 cho kết quả khác khi task dùng delegate_to localhost?
5. Retry/delay/until khác timeout tổng như thế nào?
6. Vì sao không nên dùng failed_when: false cho mọi lỗi health check?
7. Nếu probe task bị skipped, có thể kết luận readiness không?

**Gợi ý trả lời:** (1) Chứng minh TCP port có trạng thái được yêu cầu tại vị trí probe, không chứng minh HTTP/API hay nghiệp vụ. (2) Khi cần status/header/body/API qua HTTP/HTTPS. (3) Không; cần kiểm tra response contract và hành vi nghiệp vụ. (4) Loopback là máy nơi module thực thi. (5) Retry điều khiển số lần và khoảng nghỉ; timeout giới hạn thời gian chờ, mỗi request có thể có timeout riêng. (6) Nó biến lỗi thật thành kết quả không fail và che nguyên nhân. (7) Không; phải xác định lý do skip và thực hiện probe bắt buộc.

**Ghi nhớ:** Dùng wait_for để chờ điều kiện ở mức cổng/file/socket; dùng uri để kiểm tra HTTP/HTTPS và readiness contract. Đặt timeout hữu hạn, retry có mục tiêu, chạy probe từ đúng vị trí mạng, bảo vệ token và luôn hậu kiểm trạng thái dịch vụ thay vì chỉ dựa vào việc task khởi động đã thành công.
