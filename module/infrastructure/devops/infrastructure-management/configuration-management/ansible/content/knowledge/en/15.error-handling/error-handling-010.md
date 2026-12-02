# Thiết kế bù trừ và quay lui thay vì giả định playbook là giao dịch

## 1. Vì sao playbook không tự động là một giao dịch?

Một lần triển khai thường gồm nhiều thay đổi: sao lưu file cấu hình, ghi phiên bản mới, kiểm tra cú pháp, reload dịch vụ và xác minh health endpoint. Nếu bước cuối thất bại, các task trước có thể **đã tạo side effect** trên máy đích. Ansible không tự động đưa mọi tài nguyên về trạng thái ban đầu như một transaction manager.

Trong mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, người học tự động hóa cấu hình hạ tầng qua inventory, kết nối, playbook, module, biến Jinja2, roles/collections, Vault và kiểm tra thay đổi trước khi chạy. Khi các bước này tác động tới nhiều máy hoặc hệ thống bên ngoài, cần một chính sách phục hồi có thể kiểm chứng.

Hai khái niệm cần phân biệt:

- **Rollback (quay lui):** đưa thành phần về phiên bản hoặc trạng thái trước đó, ví dụ khôi phục file cấu hình từ bản sao.
- **Compensation (bù trừ):** thực hiện một hành động mới để đảo ngược hoặc giảm tác động nghiệp vụ đã xảy ra, ví dụ thu hồi quyền vừa cấp hoặc gửi yêu cầu hoàn tiền.

Một playbook có thể phối hợp checkpoint, `block/rescue/always`, backup và task xác minh để thực hiện bù trừ. Nhưng đó vẫn là một **quy trình điều phối có trạng thái**, không phải transaction nguyên tử trên toàn bộ host, service và hệ thống bên ngoài.

Sau bài học, bạn có thể:

1. Giải thích vì sao playbook nhiều task không mặc định có tính nguyên tử.
2. Xác định checkpoint, trạng thái trước thay đổi và điều kiện kích hoạt rollback.
3. Dùng `block`, `rescue`, `always` để xử lý lỗi có chủ đích.
4. Backup, triển khai, validate và khôi phục file cấu hình.
5. Giữ trạng thái thất bại sau khi rollback thành công để báo cáo không sai lệch.
6. Thiết kế rollout nhiều host có giới hạn phạm vi, tiêu chí dừng và đường phục hồi.
7. Nhận diện các side effect không thể tự động hoàn tác như migration dữ liệu hoặc email đã gửi.

## 2. Transaction và quy trình bù trừ khác nhau thế nào?

Trong cơ sở dữ liệu, transaction có thể cung cấp các thuộc tính ACID: atomicity, consistency, isolation và durability. Với transaction nguyên tử, thay đổi được commit hoặc có thể rollback theo cơ chế của hệ thống giao dịch.

Playbook Ansible thường gọi nhiều module và dịch vụ qua các kết nối khác nhau. Mỗi task có thể hoàn tất độc lập và tạo side effect ngay trên managed node hoặc hệ thống bên ngoài. Nếu task sau thất bại, Ansible không có một nhật ký giao dịch chung để tự hoàn tác mọi thay đổi trước đó.

| Tiêu chí | Transaction do hệ thống quản lý | Playbook Ansible nhiều task |
| --- | --- | --- |
| Atomicity | Có thể bảo đảm trong phạm vi transaction | Không mặc định; task trước có thể đã lưu thay đổi |
| Consistency | Được kiểm soát bởi ràng buộc và logic giao dịch | Phụ thuộc validator, health check và chính sách playbook |
| Isolation | Có cơ chế cô lập theo hệ thống giao dịch | Host hoặc dịch vụ khác có thể thấy trạng thái trung gian |
| Durability | Do transaction engine quản lý | Phụ thuộc module, filesystem và hệ thống đích |
| Rollback | Có thể do transaction engine thực hiện | Phải thiết kế backup và hành động phục hồi |

Ví dụ:

```text
1. Tạo thư mục release
2. Sao lưu cấu hình hiện tại
3. Ghi file cấu hình mới
4. Kiểm tra cú pháp
5. Reload dịch vụ
6. Gọi health endpoint
```

Nếu bước 5 thất bại, file mới có thể đã tồn tại trên đĩa. Nếu bước 6 thất bại, service có thể đã nạp cấu hình mới nhưng ứng dụng không phục vụ đúng. Ansible không tự hiểu rằng cần khôi phục file cũ, reload lại phiên bản cũ và xác minh hệ thống.

Một quy trình phục hồi phải trả lời được:

- **Đã thay đổi những gì?** File, package, service, quyền, dữ liệu hay tài nguyên bên ngoài.
- **Trạng thái trước đó là gì?** Có backup, version ID hoặc snapshot không?
- **Điều kiện kích hoạt là gì?** Validator thất bại, health check không đạt hay vượt ngưỡng lỗi?
- **Thứ tự bù trừ thế nào?** Ví dụ khôi phục file trước rồi reload service.
- **Nếu rollback cũng thất bại thì sao?** Giữ log, checkpoint và chuyển sang phục hồi thủ công.

## 3. Chọn rollback hay compensation

Không phải mọi tác động đều có thể đảo ngược bằng cách sao chép file cũ.

| Tài nguyên/thay đổi | Chiến lược phù hợp | Giới hạn |
| --- | --- | --- |
| File cấu hình | Backup, validate file mới, phục hồi bản cũ | Phải bảo toàn owner, mode, ACL, SELinux context khi cần |
| Package | Ghi nhận phiên bản cũ rồi cài lại nếu repository còn gói đó | Dependency hoặc migration kèm theo có thể không đảo ngược |
| Service | Khôi phục cấu hình rồi reload/restart | Session đang chạy và side effect không tự được phục hồi |
| Release ứng dụng | Chuyển current pointer hoặc traffic về release cũ | Phải giữ release cũ và kiểm tra compatibility |
| Database schema | Migration bù trừ/forward fix hoặc restore có kiểm soát | Downgrade có thể làm mất dữ liệu |
| Tài khoản/quyền | Thu hồi quyền hoặc xóa tài khoản được tạo trong lần chạy | Không thu hồi được hành động đã được quyền đó thực hiện |
| API bên ngoài | Gửi lệnh đối ứng có ID/idempotency key | Đối tác có thể timeout hoặc đã xử lý request |
| Email/thông báo | Gửi thông báo đính chính | Không thu hồi được thư đã được đọc |

**Rollback** đưa một thành phần về phiên bản trước; **compensation** xử lý tác động nghiệp vụ đã phát sinh. Ví dụ có thể rollback file cấu hình thanh toán nhưng khoản tiền đã gửi sang cổng thanh toán cần quy trình hoàn tiền riêng.

Nếu không thể xác định trạng thái trước đó hoặc không có hành động bù trừ hợp lệ, cần xem đây là rủi ro triển khai và bổ sung checkpoint/phương án vận hành trước khi chạy.

## 4. Thiết kế checkpoint trước thay đổi

Checkpoint là bằng chứng về trạng thái hệ thống trước khi bước tiếp theo bắt đầu. Tùy loại tài nguyên, checkpoint có thể là:

- Bản sao file cấu hình cùng metadata và checksum.
- Release ID hoặc image digest đang hoạt động.
- Phiên bản package và dependency.
- Snapshot database đã được xác minh khả năng restore.
- Membership trong load balancer.
- ID của request API, tài khoản hoặc quyền vừa tạo.

Checkpoint hữu ích phải được tạo **trước side effect**, truy xuất được trong nhánh rescue và gắn với host/release/run cụ thể. Không chỉ ghi “đã backup”; cần biết file nằm đâu, checksum nào và ai có quyền đọc.

Với file cấu hình Linux, quy trình checkpoint thường gồm:

1. Dùng `stat` xác minh file nguồn tồn tại và là file thường.
2. Tạo thư mục backup có quyền hạn chế.
3. Sao chép file hiện tại vào đường dẫn riêng cho lần triển khai.
4. Chỉ sau khi backup thành công mới triển khai file mới.
5. Nếu bước sau thất bại, khôi phục bản checkpoint và kiểm tra lại dịch vụ.

Đường dẫn backup nên chứa deployment ID hoặc release ID do pipeline cung cấp để các lần chạy không ghi đè cùng một bản. Nếu file là symlink, ACL hoặc có SELinux context, cần quyết định rõ thuộc tính nào phải bảo toàn.

## 5. block, rescue và always

Ansible hỗ trợ nhóm task trong `block` với các nhánh:

- `block`: công việc bình thường.
- `rescue`: chạy khi một task trong block trả trạng thái `failed`.
- `always`: các task dọn dẹp hoặc ghi nhận sau block/rescue theo luồng xử lý của Ansible.

```yaml
---
- name: Triển khai ứng dụng có nhánh phục hồi
  hosts: app
  tasks:
    - name: Thay đổi cấu hình ứng dụng
      block:
        - name: Thực hiện các bước triển khai
          ansible.builtin.debug:
            msg: "Triển khai phiên bản mới"
      rescue:
        - name: Xử lý khi một bước thất bại
          ansible.builtin.debug:
            msg: "Thực hiện rollback hoặc compensation"
      always:
        - name: Ghi nhận kết thúc quy trình
          ansible.builtin.debug:
            msg: "Đã kết thúc trên {{ inventory_hostname }}"
```

Đây là skeleton minh họa, chưa phải quy trình rollback hoàn chỉnh.

`rescue` chỉ được kích hoạt khi task trong block trả trạng thái `failed`. Nó **không xử lý mọi loại lỗi**:

- Lỗi cú pháp hoặc định nghĩa task/playbook không kích hoạt rescue như lỗi module trong lúc chạy.
- Host `UNREACHABLE` không kích hoạt nhánh `rescue`/`always` theo cơ chế block thông thường.
- Task bị `skipped` không kích hoạt rescue.

Nếu task trong block thất bại nhưng tất cả task rescue thành công, Ansible coi lỗi đã được xử lý cho luồng điều khiển và có thể tiếp tục play. Tuy nhiên, recap vẫn ghi nhận rescued failure. Nếu mục tiêu triển khai phải bị đánh dấu thất bại dù rollback thành công, cần chủ động gọi `ansible.builtin.fail` ở cuối rescue.

Rollback thành công chỉ chứng minh hệ thống đã được đưa về trạng thái an toàn theo thiết kế; nó không có nghĩa mục tiêu triển khai ban đầu đã thành công.

## 6. Ví dụ: backup, triển khai, validate và rollback cấu hình

Ví dụ sau giả định file `/etc/nginx/conf.d/site.conf` đã tồn tại trên Linux; Nginx và lệnh `nginx -t` đã được cài. Tài khoản Ansible có quyền đọc/ghi file và reload dịch vụ. Biến `deployment_id` phải do pipeline cung cấp và được xác thực để không chứa đường dẫn tùy ý.

```yaml
---
- name: Triển khai Nginx có checkpoint và rollback cấu hình
  hosts: web
  become: true
  serial: 1
  vars:
    nginx_config_path: /etc/nginx/conf.d/site.conf
    backup_root: /var/backups/ansible/nginx
    backup_path: "{{ backup_root }}/{{ deployment_id }}/site.conf"

  tasks:
    - name: Xác nhận file cấu hình hiện tại tồn tại
      ansible.builtin.stat:
        path: "{{ nginx_config_path }}"
        follow: false
      register: nginx_config_stat

    - name: Dừng nếu file hiện tại không phải file thường
      ansible.builtin.assert:
        that:
          - nginx_config_stat.stat.exists | default(false)
          - nginx_config_stat.stat.isreg | default(false)
        fail_msg: "Không có file cấu hình hiện tại để tạo checkpoint"

    - name: Tạo thư mục checkpoint cho lần triển khai
      ansible.builtin.file:
        path: "{{ backup_path | dirname }}"
        state: directory
        owner: root
        group: root
        mode: '0700'

    - name: Sao lưu cấu hình hiện tại trên managed node
      ansible.builtin.copy:
        src: "{{ nginx_config_path }}"
        dest: "{{ backup_path }}"
        remote_src: true
        owner: root
        group: root
        mode: '0600'

    - name: Triển khai và xác minh cấu hình mới
      block:
        - name: Ghi file cấu hình Nginx mới
          ansible.builtin.template:
            src: templates/site.conf.j2
            dest: "{{ nginx_config_path }}"
            owner: root
            group: root
            mode: '0644'

        - name: Kiểm tra cú pháp cấu hình mới
          ansible.builtin.command:
            cmd: nginx -t
          changed_when: false

        - name: Reload Nginx sau khi validator thành công
          ansible.builtin.service:
            name: nginx
            state: reloaded

        - name: Xác minh endpoint sau reload
          ansible.builtin.uri:
            url: http://127.0.0.1/health
            status_code: 200
            return_content: false

      rescue:
        - name: Khôi phục file cấu hình từ checkpoint
          ansible.builtin.copy:
            src: "{{ backup_path }}"
            dest: "{{ nginx_config_path }}"
            remote_src: true
            owner: root
            group: root
            mode: '0644'

        - name: Kiểm tra cú pháp cấu hình đã khôi phục
          ansible.builtin.command:
            cmd: nginx -t
          changed_when: false

        - name: Reload Nginx với cấu hình cũ
          ansible.builtin.service:
            name: nginx
            state: reloaded

        - name: Báo triển khai thất bại dù rollback đã hoàn tất
          ansible.builtin.fail:
            msg: >-
              Triển khai thất bại tại task {{ ansible_failed_task.name }}.
              Cấu hình cũ đã được khôi phục và xác minh.
              Nguyên nhân: {{ ansible_failed_result.msg | default('không có chi tiết') }}

      always:
        - name: Ghi nhận vị trí checkpoint
          ansible.builtin.debug:
            msg: "Checkpoint của {{ inventory_hostname }}: {{ backup_path }}"
```

**Cách đọc ví dụ:**

1. `stat` và `assert` xác nhận file thường tồn tại trước khi tạo bản sao.
2. `copy` với `remote_src: true` sao lưu file **nội bộ trên managed node**, không tải về control node.
3. `template` triển khai file mới.
4. `nginx -t` kiểm tra cú pháp trước reload. `changed_when: false` vì đây là lệnh kiểm tra.
5. Sau reload, `uri` kiểm tra endpoint trên loopback của managed node.
6. Nếu một task trong block thất bại, rescue khôi phục checkpoint, validate lại, reload cấu hình cũ rồi gọi `fail` để giữ trạng thái thất bại của lần triển khai.
7. `always` ghi lại vị trí backup; không xóa checkpoint vì cần dùng cho điều tra hoặc phục hồi tiếp.

Ví dụ này phù hợp cho một file Linux đã tồn tại. Nếu file được tạo mới, rollback cần xóa file mới và khôi phục trạng thái “không tồn tại”. Nếu file nguồn là symlink, có ACL hoặc SELinux context, phải bổ sung cách bảo toàn thuộc tính theo chính sách. Nếu rescue copy, validate hoặc reload cũng thất bại, hệ thống chưa được xác nhận phục hồi và cần giữ backup để điều tra.

Endpoint `/health` chỉ là ví dụ; cần thay bằng health check thực tế. Nên có retry/backoff trước khi kết luận ứng dụng không khỏe để tránh rollback do lỗi tạm thời.

## 7. Ghi nhận lỗi sau khi rollback

Trong rescue, Ansible cung cấp hai biến đặc biệt:

| Biến | Nội dung |
| --- | --- |
| `ansible_failed_task` | Task trả trạng thái failed và kích hoạt rescue |
| `ansible_failed_result` | Kết quả trả về của task đó, tương tự dữ liệu từ register |

```yaml
rescue:
  - name: Ghi nhận task gây lỗi
    ansible.builtin.debug:
      msg:
        failed_task: "{{ ansible_failed_task.name }}"
        failure_message: "{{ ansible_failed_result.msg | default('không có chi tiết') }}"
```

Chỉ ghi các trường được phép chia sẻ; kết quả module có thể chứa đường dẫn nội bộ, tham số hoặc dữ liệu nhạy cảm. Không gửi password/token vào log hoặc hệ thống ticket.

Sau khi rescue thành công, Ansible có thể tiếp tục play như thể lỗi block đã được xử lý. Nếu pipeline phải báo deployment failed, kết thúc rescue bằng `ansible.builtin.fail`. Nếu chính sách coi rollback là trạng thái phục hồi chấp nhận được và muốn play tiếp tục, hãy ghi metric/trạng thái riêng để phân biệt “deploy thành công” và “đã rollback”.

## 8. always và cleanup

`always` phù hợp cho việc dọn file tạm, giải phóng lock, ghi thời điểm kết thúc hoặc gỡ maintenance marker khi điều kiện cho phép.

```yaml
tasks:
  - name: Chạy validator với file tạm
    block:
      - name: Tạo file tạm
        ansible.builtin.tempfile:
          state: file
          suffix: .conf
        register: validator_temp

      - name: Kiểm tra file tạm
        ansible.builtin.command:
          cmd: "/usr/local/bin/config-check {{ validator_temp.path }}"
        changed_when: false

    always:
      - name: Xóa file tạm nếu đã tạo
        ansible.builtin.file:
          path: "{{ validator_temp.path }}"
          state: absent
        when: validator_temp is defined and validator_temp.path is defined
```

Đây là trích đoạn; validator phải tồn tại trên managed node. `always` không bảo đảm chạy trong mọi lỗi: unreachable host hoặc lỗi định nghĩa task không kích hoạt nhánh always theo cơ chế block thông thường. Không xóa checkpoint trong always nếu nó còn cần cho rollback lần hai hoặc điều tra. Phân biệt **temporary artifact** với **recovery checkpoint** và áp dụng retention riêng.

## 9. Nhiều host: bù trừ không phải rollback toàn cụm nguyên tử

Giả sử play chạy trên ba host:

```text
web01: deploy thành công
web02: deploy thất bại, rollback thành công
web03: chưa bắt đầu
```

Lúc này cụm không đồng nhất: `web01` dùng phiên bản mới, `web02` dùng phiên bản cũ, `web03` chưa thay đổi. Ansible không tự đảo ngược `web01` chỉ vì `web02` thất bại.

```mermaid
flowchart TD
    A["Bắt đầu rollout theo batch"] --> B["Cập nhật web01"]
    B --> C{"Health check web01"}
    C -->|"Đạt"| D["Ghi nhận web01 phiên bản mới"]
    C -->|"Không đạt"| E["Rollback web01"]
    D --> F["Cập nhật web02"]
    F --> G{"Health check web02"}
    G -->|"Đạt"| H["Ghi nhận web02 phiên bản mới"]
    G -->|"Không đạt"| I["Rollback web02"]
    I --> J["Dừng rollout và đánh giá cụm"]
    H --> K["Tiếp tục batch kế tiếp"]
```

Các chiến lược có thể cân nhắc:

| Chiến lược | Khi một host lỗi | Phù hợp khi |
| --- | --- | --- |
| Roll-forward | Giữ host đã lên bản mới, sửa lỗi ở host còn lại rồi tiếp tục | Phiên bản tương thích ngược |
| Rollback theo host | Host lỗi quay lại bản cũ; host tốt giữ bản mới | Chấp nhận trạng thái hỗn hợp tạm thời |
| Rollback toàn đợt | Đưa các host đã lên bản mới về bản cũ | Cần giữ cụm đồng nhất và rollback đã được kiểm thử |
| Dừng và giữ trạng thái | Không tiếp tục host mới; thu thập bằng chứng và chuyển người vận hành | Nguyên nhân chưa rõ hoặc rollback có rủi ro |

`serial` giới hạn số host trong một batch; nó không tự rollback các batch trước. `any_errors_fatal: true` có thể dừng play trên các host còn lại khi lỗi nghiêm trọng, nhưng cũng không tự khôi phục host đã triển khai thành công.

```yaml
---
- name: Triển khai từng máy và dừng khi gặp lỗi
  hosts: web
  serial: 1
  any_errors_fatal: true
  tasks:
    - name: Triển khai và xác minh phiên bản
      block:
        - name: Gọi task triển khai thực tế
          ansible.builtin.debug:
            msg: "Thay bằng thao tác triển khai đã kiểm thử"

        - name: Xác minh health check
          ansible.builtin.assert:
            that:
              - deployment_health_ok | default(false) | bool
      rescue:
        - name: Chạy quy trình rollback của host hiện tại
          ansible.builtin.debug:
            msg: "Thay bằng các task phục hồi thực tế"

        - name: Giữ trạng thái thất bại để dừng rollout
          ansible.builtin.fail:
            msg: "Host không đạt health check; dừng rollout"
```

Skeleton này không thực hiện cài đặt hay rollback; thay task `debug` bằng hành động đã kiểm thử. `fail` ở cuối rescue giữ lỗi triển khai để không tiếp tục như thể mục tiêu đã thành công.

## 10. Compensation cho API và tác động dữ liệu

Một số thao tác không thể khôi phục bằng cách copy file, ví dụ API tạo cloud resource, cấp quyền IAM, gửi job vào queue hoặc chạy database migration.

Nếu task tạo resource qua API, ghi nhận ID trả về:

```yaml
- name: Tạo resource thử nghiệm qua API
  ansible.builtin.uri:
    url: "{{ api_base_url }}/resources"
    method: POST
    body_format: json
    body:
      name: "{{ resource_name }}"
    status_code: 201
  register: create_resource_result

- name: Lưu ID để dùng cho compensation
  ansible.builtin.set_fact:
    created_resource_id: "{{ create_resource_result.json.id }}"
```

Ví dụ giả định API trả JSON có `id`, endpoint hỗ trợ POST và xác thực được cấu hình an toàn. Khi cần bù trừ, chỉ xóa resource do lần chạy này tạo:

```yaml
- name: Xóa resource vừa tạo nếu cần compensation
  ansible.builtin.uri:
    url: "{{ api_base_url }}/resources/{{ created_resource_id }}"
    method: DELETE
    status_code:
      - 200
      - 202
      - 204
      - 404
  when: created_resource_id is defined
```

`404` được chấp nhận để thao tác xóa có thể lặp lại trong API phù hợp. API thật có thể trả mã khác; đọc hợp đồng API trước khi dùng. Không xóa tài nguyên chỉ dựa vào tên nếu chưa xác minh quyền sở hữu. Với timeout sau POST, resource có thể đã được tạo dù Ansible không nhận response; cần idempotency key hoặc bước truy vấn đối soát trước khi gửi lại.

### Database migration

Migration dữ liệu cần chiến lược riêng:

- **Expand-contract:** thêm schema tương thích cũ, triển khai ứng dụng hỗ trợ cả hai phiên bản, chuyển dữ liệu/traffic, rồi mới xóa phần cũ trong giai đoạn riêng.
- **Forward fix:** sửa lỗi bằng migration mới thay vì cố downgrade schema.
- **Backup/restore:** chỉ dùng khi đã xác minh tính nhất quán, thời điểm snapshot và khả năng phục hồi; restore có thể làm mất ghi nhận hợp lệ sau snapshot.

Không đặt một lệnh `DROP COLUMN` hoặc restore database vào rescue như một thao tác hoàn tác chung. Nếu migration đã ghi dữ liệu mới, việc khôi phục phải đánh giá mất mát dữ liệu và giao dịch đang diễn ra.

## 11. Handler và rollback

Task triển khai template có thể notify handler reload. Nếu task sau đó thất bại trước điểm flush, handler mặc định có thể chưa chạy trên host đó. File trên đĩa đã đổi nhưng service vẫn dùng trạng thái cũ.

Một cấu trúc rõ ràng:

1. Validate nội dung mới bằng tham số `validate` của template hoặc task validator trước khi notify.
2. Dùng `meta: flush_handlers` tại checkpoint cần thiết để áp dụng thay đổi rồi mới health check.
3. Nếu health check thất bại, rollback file cũ và reload lần nữa.
4. Nếu host unreachable, chuyển sang recovery ngoài băng.

```yaml
tasks:
  - name: Triển khai file cấu hình đã qua validator
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/app/app.conf
      validate: "/usr/local/bin/app-config-check %s"
    notify: reload app service

  - name: Flush handler để dịch vụ nạp cấu hình
    ansible.builtin.meta: flush_handlers

  - name: Xác minh health endpoint sau reload
    ansible.builtin.uri:
      url: http://127.0.0.1:8080/health
      status_code: 200
```

`validate` chạy trình kiểm tra trên file tạm trước khi module ghi đè file đích. Lệnh validator và placeholder `%s` phải phù hợp ứng dụng; đây không phải shell pipeline tổng quát. Nếu health check thất bại, nhánh xử lý lỗi cần khôi phục backup và notify/reload cấu hình cũ có chủ đích.

## 12. Idempotency của bước bù trừ

Một quy trình bù trừ tốt cần chịu được tình huống được gọi lại, ví dụ orchestration timeout hoặc người vận hành chạy lại playbook.

| Bước bù trừ | Thiết kế dễ lặp | Rủi ro |
| --- | --- | --- |
| Khôi phục file | Copy checkpoint đã xác định về đúng đích | Backup bị ghi đè hoặc sai release ID |
| Xóa resource | Xóa theo ID đã ghi nhận, chấp nhận trạng thái absent nếu API cho phép | Xóa nhầm resource do lần chạy khác tạo |
| Thu hồi quyền | Đặt trạng thái absent/revoke theo principal và resource cụ thể | Thu hồi quyền dùng chung của người khác |
| Chuyển traffic | Chọn release ID cụ thể và xác minh routing | Chuyển sang release không tương thích |
| Restore database | Theo runbook có snapshot và checkpoint | Mất dữ liệu phát sinh sau snapshot |

Lưu trạng thái theo deployment ID, release ID hoặc transaction ID để compensation chỉ tác động lên tài nguyên của lần chạy đó. Tránh dựa vào tên hiển thị hoặc timestamp không được xác thực.

## 13. Các lỗi và giới hạn

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Task trước đổi file, task sau fail | Ansible không tự rollback side effect | Tạo checkpoint và rescue |
| Rescue thành công nhưng pipeline xanh | Ansible coi lỗi block đã được xử lý | Gọi `fail` sau rollback nếu deployment phải thất bại |
| Rescue không chạy | Lỗi parse/definition, unreachable hoặc task không trả failed | Phân loại lỗi và có recovery ngoài băng |
| Always không chạy | Lỗi không đi qua block handler, ví dụ unreachable | Không phụ thuộc only-on-host cleanup cho bảo đảm tuyệt đối |
| Rollback copy thành công nhưng service lỗi | Chưa reload hoặc cấu hình cũ cũng không hợp lệ | Validate, reload, health check và cảnh báo |
| Backup không tồn tại | Checkpoint thất bại hoặc chưa được tạo | Không triển khai khi checkpoint bắt buộc chưa sẵn sàng |
| Rollback thất bại | Quyền, disk, file, service hoặc kết nối không khả dụng | Giữ backup/log, dừng rollout và chuyển phục hồi |
| Host A mới, host B cũ | Rollout nhiều host không nguyên tử | Chọn roll-forward, rollback theo host hoặc toàn đợt |
| Handler không chạy sau task fail | Handler pending thường không chạy trên failed host | Tổ chức flush/force có đánh giá hoặc rollback tường minh |
| Compensation tạo tác động trùng | Operation không idempotent hoặc thiếu ID | Lưu idempotency key và kết quả từng bước |

Bốn điều rescue không thể thay thế:

1. **Kết nối ngoài băng:** host unreachable thì Ansible không thể copy/restore qua kết nối đã mất.
2. **Backup có thể khôi phục:** file checkpoint không chứng minh database hoặc application state đã được backup.
3. **Tương thích phiên bản:** khôi phục file cũ không bảo đảm phiên bản cũ tương thích với dữ liệu hiện tại.
4. **Quan sát sau phục hồi:** cần health check và trạng thái để xác nhận hệ thống thực sự phục vụ trở lại.

## 14. Kiểm tra trước khi áp dụng

```bash
# Kiểm tra cú pháp
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Xác nhận host trong phạm vi
ansible-playbook -i inventory.ini deploy.yml --list-hosts

# Mô phỏng thay đổi nếu các module hỗ trợ
ansible-playbook -i inventory.ini deploy.yml --check --diff

# Thử trên một host đã được cấp quyền
ansible-playbook -i inventory.ini deploy.yml --limit web01
```

`--check` không chứng minh nhánh rescue, API compensation hay rollback sẽ thành công. Một số module không hỗ trợ đầy đủ check mode; task phụ thuộc kết quả task trước có thể không có dữ liệu để đánh giá. `--diff` có thể lộ nội dung cấu hình, nên cần kiểm soát output và quyền đọc log.

Sau thử nghiệm, xác minh:

- File mới/phục hồi có đúng owner, group, mode và context không.
- Validator có thành công không.
- Dịch vụ có active/running không.
- Health endpoint và các phụ thuộc có hoạt động không.
- Checkpoint đúng deployment ID và còn đọc được không.
- Báo cáo phân biệt deploy thành công, rollback thành công và rollback thất bại không.

## 15. Bài tập thực hành

Thực hành trên VM Linux hoặc môi trường lab được cấp quyền. Không mô phỏng rollback dữ liệu production bằng lệnh phá hủy.

1. **Phân tích transaction:** liệt kê sáu task của một deployment và xác định task tạo side effect.
2. **Checkpoint:** sao chép file cấu hình test vào thư mục backup riêng có quyền hạn chế; kiểm tra checksum.
3. **Rollback:** thay file test bằng template cố ý sai, kích hoạt validator, khôi phục backup và kiểm tra nội dung cũ.
4. **Giữ lỗi:** kết thúc rescue bằng `ansible.builtin.fail`; phân biệt deployment failed với rollback completed.
5. **Cleanup:** tạo file tạm trong block và dùng always xóa file; thử cả success và failure.
6. **Unreachable:** giải thích vì sao rescue không khôi phục được máy mất kết nối và thiết kế đường console ngoài băng.
7. **Nhiều host:** dùng `serial: 1` trên hai VM lab; làm health check host thứ hai thất bại, ghi lại trạng thái từng host.
8. **Compensation API:** tạo resource, ghi ID, xóa theo ID khi bước sau thất bại; xử lý trường hợp API timeout nhưng resource có thể đã tạo.
9. **Database:** chọn migration giả định và thiết kế expand-contract hoặc forward fix; nêu rủi ro restore snapshot sau khi có dữ liệu mới.

**Tiêu chí hoàn thành:** bạn giải thích được vì sao playbook không phải transaction, tạo checkpoint trước thay đổi, khôi phục được file bằng rescue nhưng vẫn giữ trạng thái deployment failed, và nhận diện được các tác động nhiều host/hệ thống ngoài cần compensation riêng.

## 16. Tài liệu tham khảo chính thức

- [Ansible — Blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always`, `ansible_failed_task` và `ansible_failed_result`.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): task failed, unreachable host, `force_handlers`, `failed_when` và `changed_when`.
- [Ansible — Strategies and rolling updates](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, batch và điều phối trên nhiều host.
- [Ansible — ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html): sao chép file, `remote_src` và thuộc tính file.
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): render cấu hình và tham số `validate`.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn mô phỏng và kiểm tra diff trước triển khai.
