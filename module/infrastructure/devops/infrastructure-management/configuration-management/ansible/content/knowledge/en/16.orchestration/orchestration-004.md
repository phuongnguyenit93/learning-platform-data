# Ủy quyền tác vụ bằng delegate_to và local_action trong Ansible

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách `delegate_to` chuyển một task sang host khác trong khi play vẫn xử lý host ban đầu.
- Phân biệt host gốc, delegate host và control node để chọn đúng nơi chạy lệnh.
- Dùng `delegate_to: localhost` và cú pháp `local_action` để gọi API, tạo artifact hoặc cập nhật hệ thống điều phối từ control node.
- Hiểu biến và facts trong ngữ cảnh delegate; biết khi nào cần `delegate_facts`.
- Kết hợp `run_once`, `serial` và `throttle` để giới hạn số lần hoặc mức đồng thời của tác vụ điều phối.
- Xây dựng quy trình triển khai có drain, deploy, health check và phục hồi.
- Kiểm tra inventory, kết nối, credential và trạng thái trước khi chạy.

## 1. Vì sao cần ủy quyền tác vụ?

Trong một quy trình triển khai web, có những thao tác cần chạy trên máy ứng dụng và những thao tác cần chạy từ control node hoặc máy điều phối. Ví dụ: rút một máy khỏi load balancer, cập nhật ứng dụng trên máy đó, kiểm tra health endpoint rồi đưa máy trở lại pool.

Nếu viết mọi thao tác như task bình thường trong play có `hosts: web`, Ansible sẽ chạy từng task trên từng web host. Nhưng API load balancer có thể chỉ truy cập được từ control node; chạy lệnh quản trị load balancer trên từng web server vừa sai nơi, vừa có thể cần credential không nên cấp cho application host.

`delegate_to` cho phép một task đang nằm trong luồng xử lý của host gốc được thực thi trên một host khác. `local_action` là cú pháp rút gọn cho task delegate về localhost.

```mermaid
flowchart TD
    A["Play chọn web01 và web02"] --> B["Xử lý host gốc web01"]
    B --> C["delegate_to: localhost"]
    C --> D["Control node gọi API load balancer"]
    D --> E["Task cấu hình tiếp tục trên web01"]
    E --> F["Health check"]
    F --> G["Delegate localhost cập nhật pool"]
    A --> H["Xử lý host gốc web02"]
    H --> I["Quy trình tương tự"]
```

Ý quan trọng: **delegate thay đổi nơi thực thi task, không tự thay đổi host mà play đang xử lý**. Khi task của `web01` được delegate sang localhost, task vẫn thuộc lượt xử lý `web01`; kết quả `register` thường được lưu trong ngữ cảnh host gốc đó.

## 2. delegate_to: chỉ định nơi thực thi

Cú pháp cơ bản:

```yaml
- name: Kiểm tra phiên bản công cụ trên control node
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployctl
      - --version
  delegate_to: localhost
  changed_when: false
```

Task trên chạy tại localhost theo connection setup của Ansible. Với môi trường phổ biến, localhost thường được cấu hình dùng connection local; có thể khai báo tường minh trong inventory hoặc cấu hình phù hợp nếu cần.

Delegate tới máy công cụ khác cũng tương tự:

```yaml
- name: Kiểm tra endpoint từ ops runner
  ansible.builtin.command:
    argv:
      - /usr/local/bin/health-probe
      - https://app.example.internal/health
  delegate_to: ops-runner
  changed_when: false
```

Lúc này lệnh được thực thi trên `ops-runner`. Host này cần được Ansible phân giải, có kết nối và runtime phù hợp với module. Delegate host không nhất thiết thuộc pattern `hosts` của play, nhưng phải có cách kết nối thích hợp.

### 2.1. Phân biệt các host

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Host gốc | Host đang được play xử lý | `web01` |
| Delegate host | Host thực thi task được ủy quyền | `localhost` hoặc `ops-runner` |
| Control node | Máy chạy Ansible và điều khiển kết nối | Máy kỹ sư hoặc CI runner |
| Managed node | Máy Ansible quản lý | `web01`, `web02`, có thể cả `ops-runner` |

### 2.2. Delegate không làm task tự chạy một lần

Giả sử play có ba web host:

```yaml
- name: Gọi tool trên localhost theo từng web host
  hosts: web
  tasks:
    - name: Gửi tên host cho công cụ local
      ansible.builtin.command:
        argv:
          - /usr/local/bin/deployctl
          - inspect
          - "{{ inventory_hostname }}"
      delegate_to: localhost
      changed_when: false
```

Task thường chạy ba lần trên localhost, lần lượt nhận tên host gốc. Nếu cần một lần duy nhất trong scope của play/batch, hãy dùng `run_once` và hiểu tương tác với `serial`; không trông chờ `delegate_to: localhost` tự loại bỏ các lần lặp.

## 3. local_action: cú pháp rút gọn

Task dùng `local_action`:

```yaml
- name: Đọc phiên bản deployctl trên control node
  local_action:
    module: ansible.builtin.command
    argv:
      - /usr/local/bin/deployctl
      - --version
  changed_when: false
```

Cách viết tương đương:

```yaml
- name: Đọc phiên bản deployctl trên control node
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployctl
      - --version
  delegate_to: localhost
  changed_when: false
```

Cả hai có cùng ý định. Trong playbook mới, `delegate_to: localhost` thường dễ đọc vì giữ cú pháp module đồng nhất và thể hiện rõ nơi thực thi.

`local_action` không biến task thành shell command. Nếu module được gọi là `ansible.builtin.command`, quy tắc không qua shell vẫn áp dụng. Muốn pipeline hoặc redirection, phải cân nhắc `ansible.builtin.shell` và kiểm soát input.

### 3.1. Gọi API từ control node

```yaml
- name: Hỏi API điều phối từ control node
  ansible.builtin.uri:
    url: https://orchestrator.example.internal/api/status
    method: GET
    status_code: 200
    return_content: true
  delegate_to: localhost
  register: orchestrator_status
  changed_when: false
```

Module `uri` chạy tại localhost; control node cần truy cập mạng, CA/certificate, proxy và credential phù hợp. Nếu chỉ ops runner có đường mạng tới API, hãy delegate sang `ops-runner`.

## 4. Biến và kết quả trong ngữ cảnh delegate

Khi delegate, cần phân biệt host gốc với delegate host. Nhiều biến task context vẫn đại diện host gốc, trong khi một số biến connection dùng để kết nối có thể được lấy từ delegate host.

Ví dụ cần gọi health endpoint của host đang được xử lý:

```yaml
- name: Kiểm tra endpoint của host gốc từ localhost
  ansible.builtin.uri:
    url: "http://{{ hostvars[inventory_hostname]['ansible_host'] | default(inventory_hostname) }}:8080/health"
    method: GET
    status_code: 200
  delegate_to: localhost
  register: app_health
  changed_when: false
```

`inventory_hostname` xác định host gốc, chẳng hạn `web01`. Truy cập `hostvars[inventory_hostname]` giúp lấy địa chỉ của chính host đó, không phụ thuộc vào biến connection đang dùng để delegate. Đây là cách rõ ràng khi URL cần trỏ đến ứng dụng trên web host chứ không phải localhost.

### 4.1. register thuộc ngữ cảnh host gốc

Với task delegate chạy theo từng web host, result `app_health` được lưu cho host gốc đang xử lý. Vì vậy, sau khi các task hoàn tất, có thể đọc kết quả tương ứng qua hostvars của từng web host, nếu task không bị skip hoặc unreachable.

Không hiểu nhầm rằng vì module chạy trên localhost nên result tự động thuộc localhost. `delegate_to` thay nơi chạy; kết quả vẫn gắn với host gốc theo ngữ nghĩa task.

### 4.2. delegate_facts

Facts thu thập trong task delegate mặc định thường được gắn vào host gốc. Nếu mục đích là thu thập và lưu facts cho chính delegate host, dùng `delegate_facts: true`:

```yaml
- name: Thu thập facts của ops runner
  ansible.builtin.setup:
  delegate_to: ops-runner
  delegate_facts: true

- name: Hiển thị distribution của ops runner
  ansible.builtin.debug:
    msg: "{{ hostvars['ops-runner']['ansible_facts']['distribution'] | default('unknown') }}"
  run_once: true
```

Trong trường hợp này facts được gán cho `ops-runner` và có thể tham chiếu qua `hostvars['ops-runner']`. Delegate host phải được Ansible phân giải và truy cập được. Không bật `delegate_facts` nếu mục tiêu thực tế là thu thập facts của từng web host.

## 5. run_once và serial

`run_once: true` khiến task được thực hiện một lần trong nhóm host đang được xử lý. Nhưng khi play có `serial`, play chia host thành nhiều batch; `run_once` có thể chạy một lần **trên mỗi batch**, không phải một lần cho toàn chiến dịch.

```yaml
- name: Triển khai theo từng batch nhỏ
  hosts: web
  serial: 2
  tasks:
    - name: Gửi sự kiện bắt đầu batch
      ansible.builtin.uri:
        url: https://orchestrator.example.internal/api/deployments/batch-start
        method: POST
        status_code: [200, 201, 202]
      delegate_to: localhost
      run_once: true
```

Nếu có 7 host, batch có thể là 2, 2, 2 và 1; task trên có thể chạy bốn lần, một lần cho mỗi batch.

Nếu cần đúng một lần cho toàn chiến dịch, cân nhắc tách thành play orchestration riêng, không dùng cùng cơ chế serial của play host, hoặc dùng điều kiện trạng thái rõ ràng. Khi `run_once` chạy, các biến host có thể đại diện cho host đầu tiên trong batch; nếu cần dữ liệu của toàn nhóm, hãy lấy qua `groups`/`hostvars` thay vì giả định host đại diện.

## 6. throttle và giới hạn đồng thời

`throttle` giới hạn số worker đồng thời thực thi một task:

```yaml
- name: Làm mới API với tối đa một task đồng thời
  ansible.builtin.uri:
    url: https://orchestrator.example.internal/api/refresh
    method: POST
    status_code: [200, 202]
  delegate_to: localhost
  throttle: 1
```

`throttle: 1` không biến task thành chạy một lần; nó hạn chế concurrency. Nó cũng không thay thế rate limit phía API, không ngăn nhiều controller cùng gọi API và không đảm bảo exactly-once khi có retry.

| Cơ chế | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `delegate_to` | Nơi thực thi task | Chuyển task sang host khác |
| `run_once` | Scope play/batch đang xử lý | Một lần trong nhóm host hiện tại |
| `serial` | Batch của play | Triển khai host theo từng đợt |
| `throttle` | Mức đồng thời của task | Hạn chế số worker cùng thực thi |
| `forks` | Phiên Ansible | Giới hạn worker song song toàn cục |

Với API có giới hạn request, nên dùng thêm backoff, idempotency key và kiểm soát concurrency ở phía dịch vụ.

## 7. Orchestration: drain, deploy, health check và undrain

Một luồng rollout web điển hình:

1. Rút host hiện tại khỏi load balancer.
2. Cập nhật ứng dụng trên host gốc.
3. Gọi health endpoint từ control node hoặc ops runner.
4. Chỉ đưa host trở lại pool khi health check thành công.
5. Ghi nhận kết quả và tiếp tục host kế tiếp.

Playbook minh họa:

```yaml
---
- name: Triển khai web theo từng host
  hosts: web
  serial: 1
  gather_facts: false
  become: true

  vars:
    app_release: "2026.12.01"

  tasks:
    - name: Rút host hiện tại khỏi load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.internal/v1/pools/web/members/{{ inventory_hostname }}"
        method: DELETE
        status_code: [200, 202, 204, 404]
        headers:
          Authorization: "Bearer {{ lb_api_token }}"
      delegate_to: localhost
      register: drain_result
      no_log: true
      changed_when: drain_result.status in [200, 202, 204]

    - name: Cài release trên máy web
      ansible.builtin.command:
        argv:
          - /usr/local/sbin/deploy-myapp
          - --release
          - "{{ app_release }}"
      register: deploy_result
      changed_when: deploy_result.rc == 0 and 'deployed' in deploy_result.stdout

    - name: Kiểm tra health endpoint từ control node
      ansible.builtin.uri:
        url: "http://{{ hostvars[inventory_hostname]['ansible_host'] | default(inventory_hostname) }}:8080/health"
        method: GET
        status_code: 200
        return_content: false
      delegate_to: localhost
      register: health_result
      retries: 10
      delay: 3
      until: health_result.status == 200
      changed_when: false

    - name: Đưa host trở lại load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.internal/v1/pools/web/members/{{ inventory_hostname }}"
        method: PUT
        body_format: json
        body:
          enabled: true
        status_code: [200, 202, 204]
        headers:
          Authorization: "Bearer {{ lb_api_token }}"
      delegate_to: localhost
      no_log: true
      changed_when: true
```

Đây là ví dụ về cấu trúc, không phải playbook production có thể chạy nguyên trạng. Endpoint, API semantics, credential và CLI là giả định. Đặc biệt `changed_when: true` ở undrain chỉ phù hợp nếu mỗi response thành công thực sự tạo một thay đổi; nếu API có thể trả về trạng thái đã enabled mà không đổi, cần đọc result và phân loại chính xác hơn.

`serial: 1` giới hạn rollout theo từng host. Drain và undrain được gọi từ localhost nhưng vẫn gắn với host gốc thông qua `inventory_hostname`. Cài release chạy trên host gốc vì không có `delegate_to`. Health check chạy từ control node và truy cập đúng địa chỉ host gốc.

### 7.1. Phục hồi khi deploy thất bại

Nếu deploy hoặc health check thất bại sau khi drain, host có thể vẫn ở ngoài load balancer. Không nên undrain vô điều kiện trong `always`, vì điều đó có thể đưa một ứng dụng lỗi trở lại phục vụ người dùng.

Có thể dùng `block`/`rescue` để ghi nhận và thực hiện chính sách phục hồi:

```yaml
- name: Triển khai sau khi host đã drain
  block:
    - name: Cài release
      ansible.builtin.command:
        argv:
          - /usr/local/sbin/deploy-myapp
          - --release
          - "{{ app_release }}"

    - name: Xác minh health
      ansible.builtin.uri:
        url: "http://{{ hostvars[inventory_hostname]['ansible_host'] }}:8080/health"
        status_code: 200
      delegate_to: localhost
      register: health_result
      until: health_result.status == 200
      retries: 10
      delay: 3

  rescue:
    - name: Ghi nhận host chưa vượt qua rollout
      ansible.builtin.debug:
        msg: "Rollout thất bại trên {{ inventory_hostname }}; giữ trạng thái cần xử lý"

    - name: Dừng với thông báo rõ ràng
      ansible.builtin.fail:
        msg: "Không đưa host trở lại pool khi ứng dụng chưa được xác minh"
```

Đoạn trên chỉ minh họa nhánh lỗi và chủ động dừng; nó chưa rollback hoặc tự khôi phục. Quy trình thật cần quyết định giữ drain, rollback phiên bản, thử lại hay mở lại pool sau khi kiểm chứng. `rescue` không xử lý mọi loại lỗi như unreachable hoặc lỗi cú pháp.

## 8. Inventory và kết nối cho delegate host

Nếu delegate tới localhost, có thể khai báo tường minh:

```yaml
all:
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.41
          ansible_user: deploy
```

Ansible thường có implicit localhost; chỉ khai báo rõ nếu cần thiết lập connection/interpreter hoặc biến riêng. Tránh định nghĩa trùng gây bất ngờ.

Nếu delegate tới ops runner:

```yaml
all:
  hosts:
    ops-runner:
      ansible_host: 192.0.2.50
      ansible_user: automation
    web01:
      ansible_host: 192.0.2.41
      ansible_user: deploy
```

Các IP là địa chỉ minh họa thuộc dải tài liệu, phải thay bằng host thực được phép quản lý. Delegate host cần kết nối, tài khoản, key, interpreter và quyền thích hợp. Module gọi API có thể cần chạy trên control node vì mạng/credential; một công cụ nội bộ khác có thể chỉ được cài trên ops runner.

Kiểm tra inventory trước khi chạy:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/staging/hosts.yml --host ops-runner
```

Lệnh xem host có thể hiển thị biến nhạy cảm. Không lưu hoặc chia sẻ output đầy đủ nếu inventory chứa credential.

## 9. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Task local chạy nhiều lần | Delegate theo từng host gốc | Xác định có cần mỗi host hay một lần; dùng run_once/play riêng |
| URL health trỏ nhầm máy | Biến địa chỉ đang thuộc ngữ cảnh delegate | Dùng `hostvars[inventory_hostname]` cho host gốc |
| Facts delegate gắn vào host gốc | Không đặt `delegate_facts: true` | Bật đúng lúc cần và kiểm tra hostvars |
| Delegate host không kết nối được | Inventory, SSH key, user, Python hoặc firewall sai | Kiểm tra host delegate riêng |
| Tool không có trên localhost | Control node không có executable/dependency | Cài hoặc delegate tới ops runner có tool |
| run_once vẫn chạy nhiều lần | Play có serial, nên một lần mỗi batch | Tách play điều phối nếu cần một lần toàn chiến dịch |
| API nhận quá nhiều request đồng thời | Thiếu throttle/rate limit, nhiều job chạy cùng lúc | Kiểm soát concurrency và idempotency phía API |
| Host vẫn bị drain sau lỗi | Chưa thiết kế phục hồi | Có block/rescue, cảnh báo và rollback theo chính sách |
| Credential xuất hiện trong log | Header/response chứa secret | Vault/secret manager, no_log và log an toàn |
| Check mode thiếu result | Module delegate/API không hỗ trợ mô phỏng đầy đủ | Phân biệt check với chạy thật, thử staging |

## 10. Nguyên tắc an toàn

- **Credential đúng nơi:** API token chỉ cần có tại nơi task API thực thi; dùng Vault hoặc secret manager.
- **Giới hạn output:** header Authorization và response có thể chứa bí mật; dùng `no_log: true` khi phù hợp và duy trì kênh chẩn đoán an toàn.
- **Không coi delegate là phân quyền:** quyền sửa playbook, inventory và credential cần kiểm soát riêng.
- **Xác định scope run_once:** hiểu rõ một lần mỗi batch hay một lần toàn chiến dịch.
- **Không nhầm throttle với exactly-once:** API nên hỗ trợ idempotency key và chống request lặp.
- **Thiết kế phục hồi:** không đưa host chưa healthy trở lại load balancer một cách vô điều kiện.
- **Xác minh từng host:** endpoint phải trỏ đúng host gốc và kiểm tra đúng phiên bản ứng dụng.
- **Tách vai trò:** role cấu hình máy ứng dụng có thể độc lập với play/role điều phối load balancer, monitoring hoặc CMDB.

## 11. Bài tập tự kiểm tra

**Bài 1 — Host thực thi và host gốc.** Play chọn hai host trong `web` và có task `delegate_to: localhost`. Task chạy bao nhiêu lần theo mặc định, chạy ở đâu và `inventory_hostname` mang giá trị nào?

**Bài 2 — local_action.** Viết task kiểm tra phiên bản `deployctl` trên control node bằng `local_action`, rồi viết cách tương đương với `delegate_to`.

**Bài 3 — Biến khi delegate.** Task gọi health endpoint từ localhost nhưng cần IP của web host gốc. Viết biểu thức lấy `ansible_host` qua `hostvars[inventory_hostname]`.

**Bài 4 — delegate_facts.** Play chạy trên 20 web host nhưng cần thu thập facts của `ops-runner` và gán cho host đó. Viết task `setup` tương ứng và chỉ ra cách đọc dữ liệu trong `hostvars`.

**Bài 5 — run_once và serial.** Play có 9 host, `serial: 3` và một task delegate kèm `run_once: true`. Task có thể chạy bao nhiêu lần? Tổ chức thế nào nếu yêu cầu chỉ một lần toàn chiến dịch?

**Bài 6 — throttle.** Viết task delegate tới localhost với `throttle: 1`. Vì sao nó giới hạn concurrency nhưng không bảo đảm API nhận đúng một request?

**Bài 7 — Load balancer.** Nêu thứ tự drain, deploy, health check và undrain. Nếu health check thất bại, tại sao không undrain vô điều kiện trong `always`?

**Bài 8 — Preflight.** Với inventory có web, ops-runner và localhost, hãy nêu cách kiểm tra host, kết nối delegate và bảo vệ credential trong output/log.

**Gợi ý đối chiếu:** (1) thường hai lần trên localhost, inventory_hostname lần lượt là từng web host. (2) local_action gọi command --version; dạng delegate thêm `delegate_to: localhost`. (3) `hostvars[inventory_hostname]['ansible_host']`. (4) setup delegate tới ops-runner và bật delegate_facts; đọc `hostvars['ops-runner']`. (5) thường ba lần, một lần mỗi batch; tách play riêng nếu muốn một lần toàn chiến dịch. (6) throttle giảm đồng thời, không ngăn retry hay controller khác. (7) giữ host drain và cảnh báo/rollback cho tới khi health đạt. (8) kiểm tra graph/host list, kết nối runner, dùng Vault/no_log và giới hạn quyền.

## Tổng kết

`delegate_to` và `local_action` giúp Ansible phối hợp thao tác giữa managed node, control node và máy điều phối. Cần phân biệt **nơi thực thi task** với **host gốc đang được xử lý**: delegate không tự đổi `inventory_hostname`, không tự làm task chạy một lần và không tự chuyển facts sang delegate host. Dùng `delegate_facts` khi cần lưu facts cho delegate, `run_once` theo đúng scope play/batch và `throttle` để giới hạn concurrency. Trong workflow triển khai, kết hợp drain, cập nhật, health check và phục hồi có điều kiện; bảo vệ API credential, xác minh endpoint theo host gốc và kiểm tra kết quả thật trước khi mở rộng rollout. Cách tổ chức này giúp orchestration nhiều máy rõ trách nhiệm, kiểm soát tác động và vận hành nhất quán bằng Ansible.
