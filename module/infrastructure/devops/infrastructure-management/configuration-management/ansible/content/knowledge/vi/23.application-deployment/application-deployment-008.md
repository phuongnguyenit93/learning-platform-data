# Điều phối loại máy khỏi bộ cân bằng tải rồi đưa trở lại bằng Ansible

Trong một hệ thống web có nhiều máy ứng dụng, cập nhật phần mềm trực tiếp trên tất cả máy cùng lúc dễ làm người dùng gặp lỗi hoặc mất kết nối. Cách triển khai cuốn chiếu (*rolling deployment*) thường là **ngừng gửi yêu cầu mới đến từng máy, đợi yêu cầu đang xử lý kết thúc, cập nhật ứng dụng, kiểm tra máy đã sẵn sàng rồi mới đưa máy trở lại bộ cân bằng tải**. Sau đó quy trình lặp lại với máy tiếp theo.

Bài này thuộc chương **Triển khai ứng dụng** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Chúng ta kết hợp inventory, playbook, module, biến Jinja2 và cơ chế ủy quyền thực thi của Ansible để điều phối thay đổi trên nhiều máy nhất quán. Ví dụ sử dụng HAProxy, nhưng các nguyên tắc áp dụng tương tự cho reverse proxy, load balancer trên đám mây hoặc bộ điều phối dịch vụ khác, với API và cơ chế kiểm tra trạng thái tương ứng.

Sau bài học, bạn có thể:

- Phân biệt **drain**, **disable**, **health check** và **enable** một backend member.
- Xây dựng luồng `drain → chờ hết kết nối → deploy → readiness → enable → xác minh`.
- Dùng `serial`, `delegate_to`, `block`/`rescue`, `until` và `wait_for` để điều phối an toàn.
- Hiểu rủi ro khi có nhiều load balancer, kết nối dài, sticky sessions và triển khai đồng thời.
- Chọn hành vi khi lỗi theo hướng không tự đưa máy chưa sẵn sàng trở lại nhận lưu lượng.

## 1. Bài toán: cập nhật một máy khi những máy khác vẫn phục vụ

Giả sử hệ thống có một backend tên `web_backend`, gồm ba máy ứng dụng và hai máy HAProxy:

```mermaid
flowchart TD
    U["Người dùng"] --> L1["HAProxy lb01"]
    U --> L2["HAProxy lb02"]
    L1 --> A["app01"]
    L1 --> B["app02"]
    L1 --> C["app03"]
    L2 --> A
    L2 --> B
    L2 --> C
```

Khi cần nâng cấp `app02`, mục tiêu là để `app01` và `app03` tiếp tục đáp ứng yêu cầu, còn `app02` tạm thời không nhận phiên mới. Khi bản mới trên `app02` chạy khỏe, hai HAProxy mới cho phép chọn `app02` trở lại. Ta tiếp tục với `app01` hoặc `app03`.

```mermaid
flowchart TD
    A["Xác minh dung lượng và tình trạng backend"] --> B["Chọn 1 máy: app02"]
    B --> C["Đưa app02 vào drain trên MỌI HAProxy"]
    C --> D{"Kết nối đang xử lý đã thoát<br/>hoặc đạt chính sách timeout?"}
    D -->|Chưa| W["Tiếp tục chờ, quan sát hoặc dừng"]
    W --> D
    D -->|Đã đạt| E["Cập nhật artifact/config, restart có kiểm soát"]
    E --> F{"Readiness của app02<br/>và đường LB → app02 đạt?"}
    F -->|Không| X["Giữ app02 ngoài vòng cân bằng tải<br/>Dừng rollout và điều tra"]
    F -->|Có| G["Enable app02 trên MỌI HAProxy"]
    G --> H{"Kiểm tra trạng thái backend<br/>và lưu lượng thực tế đạt?"}
    H -->|Không| X
    H -->|Có| I{"Còn máy cần cập nhật?"}
    I -->|Có| B
    I -->|Không| J["Hoàn tất đợt triển khai"]
```

**Mấu chốt:** việc bật lại backend là bước có điều kiện. Một máy được khởi động không có nghĩa ứng dụng đã sẵn sàng nhận yêu cầu, và một câu trả lời HTTP 200 trên địa chỉ chung của load balancer chưa chứng minh **chính máy vừa cập nhật** đang khỏe.

## 2. Hiểu đúng drain, disable và readiness

Các load balancer cung cấp cơ chế hơi khác nhau; cần đọc tài liệu của thiết bị đang dùng. Về mặt vận hành:

| Trạng thái/động tác | Mục đích | Điều cần kiểm tra |
| --- | --- | --- |
| **Drain** | Ngừng cấp phần lớn yêu cầu/phiên mới cho member, để các kết nối đang hoạt động kết thúc theo cơ chế của load balancer. | Số session/connection còn lại, sticky session, thời gian chờ. |
| **Disable/maintenance** | Loại member khỏi phục vụ theo chính sách cụ thể của thiết bị. | Ảnh hưởng lên kết nối hiện hữu có thể khác drain. |
| **Readiness check** | Ứng dụng xác nhận có thể nhận công việc, ví dụ đã kết nối dependency quan trọng. | Kiểm tra trực tiếp trên máy cần triển khai, không chỉ địa chỉ chung. |
| **Enable/ready** | Cho load balancer cân nhắc phân phối lưu lượng lại cho member. | Trạng thái health check phía load balancer và tuyến thực tế. |

Với HAProxy, trạng thái **drain** có thể vẫn chấp nhận một số kết nối theo cơ chế persistence/stickiness. Vì vậy không nên định nghĩa drain đơn giản là “không có bất kỳ request mới nào” trong mọi cấu hình. Với WebSocket, gRPC stream, HTTP keep-alive hoặc tác vụ xử lý lâu, việc chờ số kết nối về không có thể kéo dài; đội vận hành cần timeout và chính sách xử lý phiên rõ ràng.

**Health check** là phép đo khả năng đáp ứng, còn **drain** là lệnh điều khiển lưu lượng. Không nên thay thế drain bằng cách cố tình làm endpoint health trả lỗi: load balancer có thể chỉ phát hiện sau vài chu kỳ, và những người kiểm soát hệ thống sẽ khó phân biệt giữa bảo trì chủ động và sự cố.

### Mỗi đợt drain cần bảo đảm còn đủ năng lực

Nếu đang có ba máy nhưng hai máy vốn đã lỗi, `serial: 1` vẫn có thể khiến máy tốt cuối cùng bị drain. Trước mỗi đợt phải kiểm tra **số backend đang khỏe**, tải thực tế, lưu lượng, độ trễ, hàng đợi và khả năng chịu tải khi mất một máy. Đếm số host trong inventory **không đủ** để xác minh điều đó.

Một chính sách ví dụ là: “Chỉ drain nếu sau khi bỏ máy được chọn vẫn còn ít nhất hai backend khỏe và đủ công suất dự phòng”. Ngưỡng thật phụ thuộc SLO, mô hình tải và độ quan trọng của ứng dụng.

## 3. Chuẩn bị inventory, ánh xạ member và quyền truy cập

Giả sử máy chủ ứng dụng chạy Linux với systemd, mỗi node phục vụ HTTP trên cổng `8080`, có endpoint `GET /ready` trả `200` **chỉ khi** thật sự sẵn sàng. Hai HAProxy cùng dùng backend `web_backend`, và tên server ở cấu hình HAProxy trùng với biến `lb_member_name` trong inventory.

**`inventories/prod/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app01:
          ansible_host: 192.0.2.11
          lb_member_name: app01
        app02:
          ansible_host: 192.0.2.12
          lb_member_name: app02
        app03:
          ansible_host: 192.0.2.13
          lb_member_name: app03

    load_balancers:
      hosts:
        lb01:
          ansible_host: 198.51.100.11
        lb02:
          ansible_host: 198.51.100.12
```

Các IP thuộc dải dành cho tài liệu; khi thực hành, thay bằng địa chỉ của môi trường thử nghiệm được phép truy cập.

Cần chuẩn bị:

1. **HAProxy** có admin socket trên từng load balancer, chẳng hạn `/run/haproxy/admin.sock`, và user thực thi được cấp quyền điều khiển socket.
2. **Ansible controller** kết nối được tới các app server và các load balancer bằng danh tính phù hợp. Quyền `become` trên hai nhóm có thể cần được thiết kế riêng.
3. **Tài liệu cấu hình HAProxy** xác nhận tên backend, tên server, hành vi khi drain và kiểm tra health; nếu dùng nhiều instance HAProxy, phải điều khiển **đầy đủ** những instance đang nhận lưu lượng.
4. **Artifact ứng dụng** được xây dựng và kiểm thử trước, có định danh phiên bản bất biến; ví dụ `files/example-app-2026.12.01.jar`.
5. **Đường rollback** rõ ràng: giữ bản phát hành cũ, biết cách đổi lại symlink và restart dịch vụ, có phương án kiểm tra trạng thái sau rollback.

### Chọn adapter cho load balancer

Không có một module Ansible chung cho mọi nhà cung cấp. Ví dụ trong bài dùng **`community.general.haproxy`** thông qua HAProxy runtime socket. Đây là module của collection `community.general`, **không thuộc `ansible.builtin`**. Trên controller cần cài collection có phiên bản tương thích với `ansible-core`:

```bash
ansible-galaxy collection install community.general
```

Trong dự án thực tế nên cố định phiên bản collection đã kiểm thử trong `collections/requirements.yml` và cài từ đó ở CI, tránh để từng runner tự chọn phiên bản khác nhau. Nếu hạ tầng dùng cloud load balancer, ingress controller hoặc API của nhà cung cấp khác, cần thay phần gọi HAProxy bằng adapter/API tương ứng; các bước điều phối còn lại về nguyên tắc không đổi.

## 4. Vì sao dùng `serial: 1` và `delegate_to`?

Hai cơ chế này giải quyết hai vấn đề khác nhau:

```yaml
- name: Rolling deploy ứng dụng
  hosts: app
  serial: 1
  strategy: linear
  any_errors_fatal: true
```

- `serial: 1` chia nhóm host mục tiêu thành các đợt **một máy**, thay vì chạy thay đổi lên toàn bộ app server cùng lúc.
- `strategy: linear` giữ các host trong cùng một đợt đi qua các task theo thứ tự; với `serial: 1` mỗi đợt có một host.
- `any_errors_fatal: true` giúp dừng các đợt tiếp theo khi có lỗi chưa được xử lý thành công; trong ví dụ `rescue` sẽ báo lỗi trở lại bằng `fail`.
- `delegate_to: lb01` hoặc `delegate_to: "{{ item }}"` thực hiện lệnh điều khiển **trên load balancer** dù host hiện tại của play vẫn là `app02`.

Một task drain chạy từ `app02` qua ủy quyền không làm Ansible “chuyển mục tiêu playbook” sang `lb01` cho những task tiếp theo. Sau task được delegate, các bước deploy vẫn áp dụng cho `app02`.

Lưu ý: `serial: 1` **không khóa** các lần chạy playbook độc lập. Nếu hai pipeline chạy đồng thời, mỗi pipeline có thể drain một máy khác, làm mất công suất dự phòng. Phải có cơ chế khóa/mutex ở tầng điều phối rollout hoặc một controller được phép điều khiển triển khai duy nhất.

## 5. Playbook ví dụ: drain → deploy → ready → enable

Ví dụ dưới đây có thể dùng làm **khung triển khai có điều kiện**, không phải playbook đem chạy production ngay. Nó giả định dịch vụ systemd `example-app` đã được cài, lắng nghe cổng `8080`, sử dụng JAR `/opt/example-app/current/app.jar`, và artifact JAR hợp lệ đã có trong thư mục `files/` cạnh playbook. Ngoài ra, các bước kiểm tra công suất thực tế và xác minh trạng thái HAProxy sau khi enable phải được tích hợp với công cụ giám sát của hệ thống.

**`site.yml`**

```yaml
---
- name: Rolling deployment từng app node qua HAProxy
  hosts: app
  gather_facts: false
  become: true
  serial: 1
  strategy: linear
  any_errors_fatal: true

  vars:
    lb_backend: web_backend
    lb_admin_socket: /run/haproxy/admin.sock
    app_root: /opt/example-app
    app_port: 8080
    app_ready_path: /ready

  pre_tasks:
    - name: Kiểm tra dữ liệu tối thiểu của rollout
      ansible.builtin.assert:
        that:
          - groups['app'] | length >= 2
          - groups['load_balancers'] | default([]) | length >= 1
          - hostvars[inventory_hostname].lb_member_name is defined
          - app_version | default('') is match('^[A-Za-z0-9._-]+$')
        fail_msg: >-
          Thiếu backend, ánh xạ member hoặc app_version hợp lệ.
          Số host trong inventory không thay thế kiểm tra capacity
          và health thực tế trên load balancer.

  tasks:
    - name: Triển khai an toàn trên từng host
      block:
        - name: Đưa member vào drain trên tất cả HAProxy
          community.general.haproxy:
            state: drain
            backend: "{{ lb_backend }}"
            host: "{{ hostvars[inventory_hostname].lb_member_name }}"
            socket: "{{ lb_admin_socket }}"
            wait: true
            wait_interval: 3
            wait_retries: 20
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"

        - name: Tạo thư mục cho release mới
          ansible.builtin.file:
            path: "{{ app_root }}/releases/{{ app_version }}"
            state: directory
            owner: root
            group: root
            mode: "0755"

        - name: Sao chép artifact phiên bản mới
          ansible.builtin.copy:
            src: "files/example-app-{{ app_version }}.jar"
            dest: "{{ app_root }}/releases/{{ app_version }}/app.jar"
            owner: root
            group: root
            mode: "0644"

        - name: Trỏ current đến release mới
          ansible.builtin.file:
            path: "{{ app_root }}/current"
            src: "{{ app_root }}/releases/{{ app_version }}"
            state: link
            force: true

        - name: Restart dịch vụ theo release mới
          ansible.builtin.systemd_service:
            name: example-app
            state: restarted

        - name: Chờ ứng dụng mở cổng trên host vừa triển khai
          ansible.builtin.wait_for:
            host: 127.0.0.1
            port: "{{ app_port }}"
            state: started
            delay: 2
            timeout: 90

        - name: Kiểm tra readiness từ chính app node
          ansible.builtin.uri:
            url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
            status_code: 200
            return_content: false
            timeout: 5
          register: app_readiness
          retries: 20
          delay: 3
          until: >-
            app_readiness.status is defined
            and app_readiness.status == 200

        - name: Kiểm tra đường kết nối từ mỗi HAProxy tới node
          ansible.builtin.uri:
            url: "http://{{ hostvars[inventory_hostname].ansible_host }}:{{ app_port }}{{ app_ready_path }}"
            status_code: 200
            return_content: false
            timeout: 5
            use_proxy: false
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"
          register: lb_to_app_readiness
          retries: 10
          delay: 3
          until: >-
            lb_to_app_readiness.status is defined
            and lb_to_app_readiness.status == 200

        - name: Cho phép member nhận lưu lượng trở lại trên mọi HAProxy
          community.general.haproxy:
            state: enabled
            backend: "{{ lb_backend }}"
            host: "{{ hostvars[inventory_hostname].lb_member_name }}"
            socket: "{{ lb_admin_socket }}"
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"

      rescue:
        - name: Cố gắng giữ member ở trạng thái drain khi có lỗi
          community.general.haproxy:
            state: drain
            backend: "{{ lb_backend }}"
            host: "{{ hostvars[inventory_hostname].lb_member_name }}"
            socket: "{{ lb_admin_socket }}"
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"
          register: rescue_drain
          ignore_errors: true

        - name: Dừng rollout để kiểm tra node và trạng thái từng LB
          ansible.builtin.fail:
            msg: >-
              Rollout thất bại trên {{ inventory_hostname }}.
              Đã thử đưa member về drain trên tất cả load balancer.
              Phải kiểm tra trạng thái thực tế từng LB, log ứng dụng,
              bản phát hành và khả năng rollback trước khi tiếp tục.
```

Trong task kiểm tra kết nối từ HAProxy, URL được viết trên một dòng để tránh khoảng trắng ngoài ý muốn. Địa chỉ `ansible_host` giả định là địa chỉ ứng dụng mà HAProxy có thể kết nối trực tiếp. Nếu HAProxy kiểm tra qua một địa chỉ/port khác (TLS, container, proxy nội bộ), thay phép kiểm tra bằng tuyến đúng theo hạ tầng.

### Tại sao `rescue` chỉ “cố gắng” drain?

Khi task lỗi, Ansible không thể cam kết mọi load balancer đều còn kết nối và nhận lệnh. Ví dụ, `lb01` đã drain nhưng `lb02` mất kết nối: quá trình có thể ở trạng thái không đồng nhất. `ignore_errors: true` trong **riêng bước phục hồi** giúp tiếp tục gửi thông báo lỗi cuối cùng, chứ không biến lỗi thành thành công. Task `fail` khiến đợt triển khai thất bại và ngăn tiếp tục rollout.

Không đặt `enable` trong `always`: khối `always` được chạy ngay cả khi deploy hoặc readiness thất bại. Nếu tự động enable ở đó, ta có nguy cơ đưa chính máy lỗi trở lại nhận lưu lượng. Trong tình huống lỗi, **giữ máy ngoài vòng phục vụ, điều tra và phục hồi có kiểm chứng** thường là lựa chọn thận trọng hơn.

## 6. Giải thích từng bước và điều kiện để chuyển trạng thái

### Bước 1 — Xác minh backend trước khi drain

Trước khi gửi lệnh drain, hệ thống cần xác nhận:

- Member mục tiêu đang tồn tại trong backend đúng và mapping inventory ↔ tên HAProxy không bị lệch.
- Các LB đang nhận lưu lượng đều có thể điều khiển được.
- Những member còn lại đang **healthy**, đủ khả năng chịu tải trong lúc một máy bị loại.
- Không có một lần rolling deployment khác đang thực hiện.
- Có ngưỡng tối thiểu về năng lực phục vụ và kế hoạch khi vượt timeout.

Các điều kiện này thường cần dữ liệu từ **runtime stats/metrics** của load balancer hoặc monitoring; chỉ dùng `groups['app'] | length` trong ví dụ nhằm phát hiện cấu hình thử nghiệm vô lý, **không thay thế capacity gate ở production**. Nếu thiết bị có API truy vấn số server UP, số kết nối và tỷ lệ lỗi, hãy biến chúng thành các điều kiện `assert`/`fail` thực sự trước drain.

### Bước 2 — Drain trên tất cả đường vào

Một ứng dụng có thể được truy cập qua nhiều load balancer hoặc nhiều backend pool. Nếu chỉ drain tại `lb01` nhưng `lb02` vẫn phân phối yêu cầu mới tới máy đang nâng cấp, bước bảo trì đã bị phá vỡ.

Trong ví dụ:

```yaml
delegate_to: "{{ item }}"
loop: "{{ groups['load_balancers'] }}"
```

giúp thực hiện điều khiển trên từng LB được khai báo. Tuy nhiên, chính inventory phải liệt kê **đúng và đủ** toàn bộ nơi tiếp nhận lưu lượng, bao gồm các thiết bị khu vực khác hoặc ingress ngoài hệ thống nếu có.

Một thiết kế lớn nên đóng gói hành động `drain`, `wait_for_drain`, `enable` và `query_member_state` thành các task riêng của role/collection theo nhà cung cấp. Khi chuyển từ HAProxy sang cloud LB, chỉ thay lớp adapter; hợp đồng điều phối vẫn kiểm tra cùng các điều kiện an toàn.

### Bước 3 — Đợi lưu lượng cũ rút khỏi node

`wait: true` trong ví dụ HAProxy nhằm chờ các kết nối còn hoạt động rút khỏi member theo khả năng của module/runtime socket. Tham số `wait_interval` và `wait_retries` giới hạn số lần chờ; cần đối chiếu phiên bản collection đang dùng và yêu cầu tải thực tế.

Không dùng `ansible.builtin.pause` với một số giây cố định làm **bằng chứng** đã drain xong. Mười giây có thể đủ với HTTP thông thường nhưng không đủ với upload, WebSocket, gRPC stream hoặc transaction dài. Hãy dựa trên số kết nối thực hoặc tín hiệu của nhà cung cấp, có thời hạn chờ rõ ràng. Nếu timeout, quyết định hủy đợt deploy, gia hạn thời gian hay kết thúc phiên phải theo chính sách ứng dụng.

Cũng không nên dùng `ansible.builtin.wait_for: state=drained` như một lời khẳng định chung rằng **bộ cân bằng tải** đã hết phiên. `wait_for` quan sát kết nối TCP theo điều kiện tại host được chạy, còn drain của LB là trạng thái định tuyến/phân phối trên thiết bị; hai góc nhìn có thể khác nhau.

### Bước 4 — Cài bản mới sau khi tách khỏi lưu lượng

Playbook tạo thư mục release mới, copy JAR, đổi symlink `current` và restart systemd service. Việc dùng tên release gắn với `app_version` giúp giữ bản cũ để rollback.

Tuy nhiên, cần xác minh checksum/chữ ký artifact, quyền truy cập và tính tương thích của dữ liệu. Nếu bản mới thay schema database theo cách không thể đảo ngược, đổi lại symlink không tạo ra rollback hoàn chỉnh. Với hệ thống thật, thiết kế migration tương thích ngược hoặc quy trình chuyển đổi dữ liệu được xét riêng.

**Không phụ thuộc vào handler restart ở cuối play** nếu bắt buộc phải kiểm tra phiên bản mới trước enable. Handler thông thường chạy ở thời điểm xử lý handler; nếu restart bị trì hoãn tới sau bước enable, có thể mở lại lưu lượng trong khi ứng dụng chưa chạy bản mới. Ví dụ dùng `systemd_service: state: restarted` trực tiếp để giữ thứ tự rõ ràng. Nếu dùng handler, phải quản lý thời điểm `meta: flush_handlers` và xử lý lỗi cẩn thận.

### Bước 5 — Kiểm tra readiness từ nhiều góc nhìn

Hai kiểm tra trong mẫu có mục đích khác nhau:

| Phép kiểm tra | Kiểm chứng được gì? | Chưa kiểm chứng được gì? |
| --- | --- | --- |
| `wait_for` cổng `8080` | Tiến trình/cổng TCP đã bắt đầu lắng nghe | Ứng dụng đã sẵn sàng nghiệp vụ, dependency đã sẵn sàng |
| `uri` tới `127.0.0.1:8080/ready` trên app | Ứng dụng tự báo sẵn sàng | Đường mạng từ LB tới app, trạng thái thành viên LB |
| `uri` từ từng LB tới địa chỉ app | Đường LB → backend và endpoint readiness hoạt động | Member đã được LB cho vào pool và thực sự nhận lưu lượng qua frontend |
| Truy vấn HAProxy runtime stats sau enable | Trạng thái member từ góc nhìn LB | Tất cả luồng nghiệp vụ phức tạp đều đạt |
| Smoke test qua frontend của LB | Đường người dùng đi qua frontend hoạt động | Request có thể được trả lời bởi **máy khác** |

Endpoint `/ready` nên kiểm tra điều kiện thật sự cần để phục vụ, ví dụ ứng dụng đã tải cấu hình, kết nối được hệ thống phụ thuộc quan trọng và sẵn sàng chấp nhận yêu cầu. Không nên chỉ trả `200` khi process vẫn còn sống. Phân biệt `/live` (liveness) và `/ready` (readiness) nếu ứng dụng có cả hai.

### Bước 6 — Enable và xác minh lại trạng thái LB

Sau khi tất cả readiness check đạt, Ansible gửi lệnh enable tới từng LB. Nhưng **lệnh enable trả thành công chưa chứng minh member đã chuyển sang UP**: HAProxy có thể vẫn đánh dấu DOWN nếu health check chưa đạt, hoặc có thiết lập maintenance/weight/runtime khác tác động. Phải truy vấn trạng thái member từ runtime stats/API và xác nhận các trạng thái mong đợi trước khi sang máy tiếp theo.

Ví dụ với HAProxy admin socket, đội vận hành có thể truy vấn `show stat` hoặc API giám sát tương ứng để quan sát status, session count và health. Cú pháp và cách phân tích đầu ra cần được kiểm thử theo phiên bản HAProxy đang dùng, thay vì giả định mọi cấu hình đều xuất ra một định dạng ổn định cho automation.

Sau đó chạy smoke test qua frontend hoặc bài kiểm tra giao dịch thực tế. **Một lần gọi frontend trả 200 không đủ chứng minh member vừa enable đang nhận traffic** vì LB có thể chọn máy khác. Muốn chứng minh riêng node, dùng thống kê per-member hoặc một phương thức tracing có kiểm soát.

## 7. Xử lý lỗi và khôi phục

Trong rolling deployment, điều quan trọng là xác định **trạng thái của máy** tại thời điểm lỗi. Bảng sau là hướng xử lý:

| Lỗi xảy ra lúc | Trạng thái dự kiến | Hành động phù hợp |
| --- | --- | --- |
| Kiểm tra đầu vào/capacity thất bại trước drain | Máy vẫn phục vụ như trước | Dừng, sửa điều kiện hoặc hoãn rollout. |
| Không drain được một trong các LB | Có thể đã drain một phần, LB khác vẫn gửi traffic | **Không deploy**; kiểm tra và đồng bộ trạng thái member trên mọi LB. |
| Drain chờ hết kết nối bị timeout | Một số kết nối còn hoạt động | Dừng/hoãn theo chính sách; không cưỡng chế restart trừ khi đã được chấp thuận. |
| Copy artifact hoặc đổi release thất bại sau drain | Máy vẫn ngoài pool, app có thể còn bản cũ | Kiểm tra artifact/permission, khôi phục release nếu cần; xác nhận trước enable. |
| Restart hoặc readiness thất bại | Máy không sẵn sàng nhận traffic | Giữ drain, thu thập log, rollback hoặc sửa ứng dụng rồi kiểm tra lại. |
| Enable chỉ thành công trên một phần các LB | Trạng thái pool không nhất quán | Drain trở lại ở nơi có thể, dừng rollout và xử lý bằng runbook. |
| Enable xong nhưng smoke test/metric xấu | Máy có thể đang nhận lưu lượng không đạt | Ưu tiên drain lại, dừng rollout; điều tra và rollback khi thích hợp. |

**Không tự động enable trong nhánh lỗi** chỉ vì muốn “dọn dẹp” trạng thái. Một trạng thái tạm thời giảm số backend thường an toàn hơn việc tự động gửi traffic tới phiên bản đang lỗi. Tuy nhiên, nếu số backend còn lại không đủ công suất, cần kế hoạch ứng phó về capacity, điều hướng lưu lượng hoặc rollback trên cơ sở kiểm chứng.

### Rollback qua release cũ

Nếu đã triển khai bản mới nhưng readiness thất bại, quy trình rollback điển hình là:

1. Giữ node ở trạng thái drain trên tất cả LB.
2. Xác định bản phát hành hoạt động trước đó và dữ liệu cần bảo toàn.
3. Đổi lại symlink `current`, khởi động lại dịch vụ hoặc dùng cơ chế rollback của ứng dụng.
4. Kiểm tra readiness trên node và từ đường kết nối của các LB.
5. Kiểm tra trạng thái member, chỉ enable khi máy đã đạt mọi tiêu chí.

Thao tác đổi symlink là một **chi tiết triển khai**, không tự bảo đảm rollback: database migration, cache schema, secret, phiên bản giao thức và thông điệp hàng đợi cũng có thể ảnh hưởng. Nếu rollback không an toàn, cần giữ node ngoài pool và xử lý theo kế hoạch khôi phục cụ thể.

### Phục hồi khi một HAProxy không nhận lệnh

Ví dụ `lb01` đã drain `app02` nhưng `lb02` trả lỗi kết nối. Không nên giả định rằng `rescue` chắc chắn đưa mọi LB về cùng trạng thái. Cần kiểm tra từng LB bằng nguồn trạng thái độc lập, đặc biệt nếu playbook mất kết nối giữa chừng. Sau khi xác minh máy có đang phục vụ traffic hay không, có thể chọn đưa cả hệ thống về trạng thái trước rollout hoặc tiếp tục bảo trì theo một thao tác được kiểm soát.

## 8. Những yếu tố làm rolling deployment khó hơn

### 8.1. Nhiều load balancer và nhiều vùng

Nếu tầng trước có DNS, CDN, cloud LB, HAProxy vùng A/B hoặc service mesh, danh sách `load_balancers` trong inventory có thể chưa mô tả toàn bộ đường lưu lượng. Kiểm tra cả kết nối trực tiếp, health của từng pool, ingress nội bộ và các tuyến canary. Với hệ thống phân tán, thay đổi trạng thái có thể truyền đi không tức thì; nên dùng truy vấn trạng thái sau thao tác thay vì chỉ tin kết quả gọi API.

### 8.2. Sticky sessions và kết nối dài

Session affinity có thể khiến cùng người dùng tiếp tục quay lại member đang drain trong một số chế độ. WebSocket/gRPC streaming, download dài hoặc job chạy đồng bộ có thể không thoát trong thời gian ngắn. Cần quy định timeout, graceful shutdown và cách xử lý request dở dang. Nếu ứng dụng lưu session trên bộ nhớ từng node, phải cân nhắc chia sẻ session hoặc chuyển session trước khi bảo trì.

### 8.3. Dung lượng và tốc độ rollout

`serial: 1` thường là điểm xuất phát an toàn, nhưng chưa chắc tối ưu cho hàng trăm máy. Có thể dùng `serial: 10%` hoặc nhiều đợt có kích thước khác nhau khi đã có dữ liệu capacity và cơ chế giới hạn đợt triển khai. Với `serial` theo phần trăm, vẫn phải bảo đảm số member đang hoạt động không giảm dưới ngưỡng. Chạy song song nhiều rollout hoặc batch quá lớn có thể gây quá tải máy còn lại.

### 8.4. Cấu hình HAProxy runtime có vòng đời riêng

Lệnh đặt trạng thái server qua admin socket thường tác động lên **trạng thái runtime**. Việc reload/restart HAProxy, cấu hình được quản lý từ Git hoặc hệ thống điều phối khác có thể thay đổi lại trạng thái. Do đó cần biết hệ thống nào là nguồn chân lý, cách đồng bộ desired state và cách xử lý một LB khởi động lại trong lúc node vẫn đang bảo trì.

Không nên để một playbook đặt `drain` rồi giả định trạng thái này bền vững vô hạn. Với hệ thống lớn, có thể cần cơ chế maintenance state được lưu tại hệ điều phối hoặc provider, tùy công nghệ sử dụng.

### 8.5. Kiểm soát quyền và bí mật

Điều khiển backend có tác động trực tiếp đến khả năng phục vụ người dùng. Tài khoản automation cần quyền phù hợp đối với socket/API load balancer; credential kết nối và token điều khiển phải được bảo vệ theo môi trường. Dùng Ansible Vault khi cần bảo vệ dữ liệu nhạy cảm lưu trên đĩa, nhưng nhớ Vault không tự che biến đã giải mã khỏi output; với task có token/API key, cần `no_log: true` và quản lý log/diff.

## 9. Kiểm tra trước khi triển khai thật

Quy trình đề xuất:

```bash
# 1. Kiểm tra cú pháp
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --syntax-check

# 2. Kiểm tra những host sẽ bị tác động
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --list-hosts

# 3. Kiểm tra các task dự kiến
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --list-tasks

# 4. Triển khai một canary sau khi đã kiểm tra capacity và quyền
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --limit app02

# 5. Triển khai theo rolling batch (serial: 1)
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01
```

Lệnh dùng `\` để nối dòng theo shell Unix; với PowerShell nên đặt toàn bộ một lệnh trên một dòng. **Không nên chạy thẳng các lệnh trên production** trước khi thay địa chỉ/host, xác thực quyền, chuẩn bị artifact, thử trên môi trường staging và bổ sung các gate về capacity/trạng thái backend đã nêu.

Với playbook có các thao tác điều khiển LB và khởi động lại dịch vụ, `--check` **không bảo đảm tái hiện đầy đủ điều gì sẽ xảy ra**. Một số module/API có thể không hỗ trợ check mode như mong đợi; một số bước phải chạy thật mới kiểm chứng được. Không dùng `--check` làm bằng chứng rằng quá trình drain và enable đã hoàn tất.

### Bộ kiểm thử nên có ở staging

| Kiểm thử | Kết quả cần đạt |
| --- | --- |
| Drain một backend đang healthy | Backend ngừng nhận phần lớn phiên mới theo đúng cơ chế của LB, các phiên cũ được theo dõi. |
| Người dùng tải trang trong lúc drain | Dịch vụ vẫn hoạt động qua các backend còn lại. |
| Kết nối dài đang tồn tại | Được xử lý theo timeout/graceful policy, không bị bỏ qua một cách âm thầm. |
| Deploy bản mới và readiness thành công | Node được enable trở lại, healthy theo LB stats và metric ứng dụng. |
| Artifact sai hoặc service không chạy | Node giữ ngoài pool, playbook báo thất bại, các node khác không tiếp tục triển khai. |
| Một LB từ chối lệnh | Không đổi release khi chưa drain an toàn; trạng thái không đồng nhất được phát hiện. |
| Smoke test sau enable thất bại | Đưa node lỗi về drain nếu có thể, dừng rollout, điều tra. |
| Hai pipeline chạy đồng thời | Chỉ một pipeline được phép thay đổi cùng backend tại một thời điểm. |
| Triển khai lại cùng release | Không gây thay đổi không cần thiết ngoài các hành vi restart được chủ đích thiết kế. |

Ví dụ `systemd_service: state: restarted` trong bài **luôn restart** khi đến task này, kể cả nếu artifact không đổi. Để đạt idempotency nghiêm ngặt, có thể dùng `register` trên bước copy/symlink và chỉ restart khi có thay đổi hoặc cấu hình dịch vụ yêu cầu; khi đó vẫn phải giữ thứ tự restart → readiness → enable. Không nên khẳng định playbook minh họa hoàn toàn idempotent.

## 10. Các lỗi thường gặp

| Lỗi | Vì sao nguy hiểm? | Hướng khắc phục |
| --- | --- | --- |
| Chỉ dùng `serial: 1` mà không drain | Node vẫn nhận traffic khi restart. | Thêm thao tác LB drain và chờ kết nối trước cập nhật. |
| Drain chỉ trên một HAProxy | LB khác vẫn điều hướng yêu cầu tới node đang bảo trì. | Điều khiển và xác minh toàn bộ LB có hiệu lực. |
| Đợi cố định `sleep 10` | Request dài có thể còn đang xử lý. | Theo dõi số phiên/kết nối và áp dụng timeout. |
| Chỉ kiểm tra port đang mở | App có thể đang khởi tạo hoặc dependency chưa sẵn sàng. | Kiểm tra readiness theo nghiệp vụ. |
| Chỉ smoke test URL chung | Có thể request trả về từ máy khác. | Bổ sung status/health per-member. |
| Luôn enable trong `always` | Máy lỗi bị đưa trở lại nhận traffic. | Chỉ enable khi readiness/health thành công. |
| Rollout nhiều máy khi capacity thiếu | Máy còn lại bị quá tải dù từng deploy không lỗi. | Dùng health/capacity gate trước từng batch. |
| Không có khóa triển khai đồng thời | Hai rollout có thể cùng drain nhiều node. | Dùng mutex/điều phối độc quyền. |
| Tin trạng thái runtime là vĩnh viễn | LB reload có thể thay đổi điều khiển đang áp dụng. | Kiểm soát desired state, kiểm tra sau reload. |
| Bỏ qua lỗi của module LB và vẫn deploy | Có thể đang cập nhật máy còn nhận traffic. | Fail sớm, xác minh trạng thái và dừng rollout. |
| Bật lại dựa trên `started` của service | Service chạy nhưng có thể không xử lý được yêu cầu. | Dùng readiness và kiểm tra từ LB. |
| Không giữ release trước đó | Khó rollback khi deploy thất bại. | Artifact bất biến, release versioned, runbook rollback. |

## 11. Bài tập tự kiểm tra

**Câu 1.** Có ba app server. `serial: 1` đã đủ để đảm bảo không gián đoạn khi restart từng máy chưa?

> **Đáp án:** Chưa. Cần drain backend member trước khi restart, xác minh lưu lượng rút khỏi node, kiểm tra máy còn lại đủ công suất và chỉ enable khi ứng dụng mới sẵn sàng. `serial` chỉ giới hạn số host được Ansible xử lý trong một đợt.

**Câu 2.** Tại sao drain trên `lb01` nhưng không drain trên `lb02` là lỗi?

> **Đáp án:** `lb02` có thể tiếp tục phân phối yêu cầu đến máy đang cập nhật. Phải cập nhật trạng thái ở mọi đường vào và xác minh tính nhất quán.

**Câu 3.** Một task `uri` gọi `https://app.example.org/ready` trả `200` sau khi enable `app02`. Có thể kết luận `app02` đã healthy trong HAProxy không?

> **Đáp án:** Không. Có thể `app01` trả lời request. Cần kiểm tra riêng `app02` qua endpoint trực tiếp và trạng thái member trong HAProxy.

**Câu 4.** Task triển khai thất bại sau drain. Dùng `always` để bật lại server có hợp lý không?

> **Đáp án:** Không nên tự động enable khi chưa biết ứng dụng khỏe. Giữ node ngoài pool, dừng rollout, sửa/rollback và kiểm tra lại rồi mới enable.

**Câu 5.** Có hàng nghìn WebSocket kết nối đang tồn tại. Vì sao đợi cố định 30 giây không đủ chứng minh đã an toàn?

> **Đáp án:** Kết nối dài có thể chưa kết thúc; session affinity và chính sách của LB cũng ảnh hưởng. Cần quan sát kết nối/số phiên thật và có thời gian drain cùng kế hoạch graceful shutdown phù hợp.

**Câu 6.** Nếu dùng một pipeline duy nhất cho phép deploy production, có cần bảo vệ tài khoản điều khiển HAProxy riêng không?

> **Đáp án:** Có. Pipeline cần được cấp quyền theo môi trường và được bảo vệ quyền sửa/chạy; tài khoản socket/API của HAProxy cũng phải có phạm vi tối thiểu phù hợp. Không coi tên inventory hay tag là cơ chế phân quyền.

## 12. Ghi nhớ khi triển khai

1. **Draining là bước thay đổi đường lưu lượng**, không phải chỉ dừng service trên node.
2. **Xử lý từng máy với `serial`**, điều khiển LB bằng `delegate_to`, và kiểm tra năng lực phục vụ thật trước mỗi batch.
3. **Trình tự tối thiểu:** drain trên mọi LB → xác minh/chờ kết nối → triển khai → readiness trên node và từ LB → enable → xác minh trạng thái LB và smoke test.
4. **Fail an toàn:** khi deploy hoặc health fail, không tự enable node; giữ ngoài pool, báo lỗi và có runbook rollback.
5. **Kiểm soát sự khác biệt giữa hạ tầng:** HAProxy, cloud load balancer và ingress có API/health semantics khác nhau; chỉ thay adapter sau khi xác minh chính xác hành vi.
6. **Điều phối cần chính sách ngoài playbook:** chống triển khai đồng thời, phân quyền môi trường, monitoring và capacity gate.

Tài liệu đọc thêm: [Ansible — Delegating tasks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_delegation.html), [Ansible — Blocks and error handling](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_blocks.html), [Ansible — Strategies and rolling execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html), [Ansible — community.general.haproxy](https://docs.ansible.com/ansible/latest/collections/community/general/haproxy_module.html), [HAProxy — Runtime API](https://www.haproxy.com/documentation/haproxy-runtime-api/).
