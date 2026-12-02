# Xác nhận sau triển khai và ghi lại phiên bản hoặc commit cấu hình

Một playbook Ansible trả về **PLAY RECAP** với các task thành công chưa chứng minh rằng ứng dụng đã sẵn sàng phục vụ người dùng. Dịch vụ có thể đang chạy nhưng không mở cổng, HTTP trả 503, ứng dụng vẫn chạy bản cũ, hoặc cấu hình trên máy bị ghi đè ngoài quy trình. Vì vậy, mỗi lần triển khai cần hai hoạt động đi cùng nhau:

1. **Xác nhận sau triển khai (post-deployment verification):** kiểm tra trạng thái thực của ứng dụng, kết nối, chức năng quan trọng, phiên bản và các ràng buộc cấu hình.
2. **Ghi lại dấu vết triển khai:** xác định bản ứng dụng đã đưa lên, commit hoặc phiên bản cấu hình được dùng, host nhận thay đổi và bằng chứng kiểm tra, để có thể truy vết hoặc rollback.

Bài thuộc chương **Triển khai ứng dụng** trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Các bước sử dụng inventory, kết nối Ansible, playbook, module, biến Jinja2, role, Vault và kiểm tra trước khi chạy để vận hành nhiều máy nhất quán.

## 1. Phân biệt “chạy xong” với “triển khai thành công”

Một lượt chạy Ansible thường xác nhận rằng module đã cố đưa tài nguyên về trạng thái mong muốn và các task được thực thi không báo lỗi. Điều đó là cần thiết nhưng chưa đủ.

| Lớp xác nhận | Câu hỏi | Công cụ hoặc bằng chứng |
| --- | --- | --- |
| Playbook | Task cài đặt/cấu hình có hoàn thành? | Exit code, recap, lỗi module |
| Tiến trình/dịch vụ | Dịch vụ có đang hoạt động? | systemd service facts, trạng thái tiến trình |
| Kết nối | Cổng và endpoint có phản hồi? | wait_for, uri, kiểm tra mạng |
| Ứng dụng | Health/readiness hoặc chức năng tối thiểu có đạt? | HTTP status, JSON health response, smoke test |
| Phiên bản | Bản đang chạy có đúng bản được yêu cầu? | Endpoint version, binary version, digest |
| Cấu hình | Cấu hình thực tế có đúng cấu hình mong muốn? | Checksum SHA-256, kiểm tra schema, kiểm thử chức năng |
| Truy vết | Có thể trả lời “đã chạy bản nào, từ commit nào, lên host nào”? | Manifest, log CI/CD, Git commit, artifact digest |
| An toàn vận hành | Có lỗi mới, độ trễ hoặc mức lỗi vượt ngưỡng? | Monitoring, metric, canary, kiểm tra sau deploy |

**Post-deployment verification** là một cổng quyết định. Nếu các điều kiện quan trọng chưa đạt, hệ thống không nên tự báo đợt triển khai thành công hoặc tiếp tục mở rộng sang các máy khác.

### Tại sao exit code 0 chưa đủ?

Ví dụ role triển khai một file cấu hình rồi khởi động lại service. Task **ansible.builtin.service** có thể thành công khi service được khởi động, nhưng ứng dụng chỉ bắt đầu kết nối database sau đó vài giây. Service vẫn có thể báo đang chạy trong lúc HTTP health chưa sẵn sàng. Ngược lại, một endpoint trả 200 cũng chưa đủ nếu nó được trả từ bản release cũ hoặc proxy trỏ sai backend.

Cần xác định **điều kiện sẵn sàng đo được** thay vì dùng một dấu hiệu duy nhất.

## 2. Ba loại dấu vết phiên bản không nên nhầm lẫn

Một lần triển khai có thể mang nhiều version:

| Thuộc tính | Ví dụ minh họa | Thông tin nó chứng minh |
| --- | --- | --- |
| **app_release** | 1.8.3 | Phiên bản ứng dụng được chọn để triển khai |
| **app_artifact_digest** | sha256 của package/image | Đúng nội dung artifact bất biến nào đã phân phối |
| **config_commit** | Git commit của repository cấu hình | Nguồn code/playbook/inventory ở revision nào |
| **config_file_sha256** | Checksum của file sau render trên host | Nội dung cấu hình thực tế tại thời điểm đo |
| **inventory_revision** | Commit của repo inventory riêng | Danh sách host và các nguồn inventory tại revision nào |
| **deployment_id** | ID pipeline hoặc release job | Lần triển khai cụ thể đã tạo ra trạng thái |
| **host/environment** | app-prod-01 / prod | Đích kiểm tra và áp dụng |

**Commit Git của cấu hình không giống checksum file cấu hình trên host.** Một commit có thể tạo ra nhiều file khác nhau do **group_vars**, **host_vars**, facts, Vault và template Jinja2. Ngược lại, checksum file đích thể hiện đúng bytes trên host nhưng không cho biết vì sao file có nội dung đó nếu thiếu commit và các đầu vào triển khai.

Một tên phiên bản do pipeline truyền vào cũng chưa chứng minh bản đó thực sự chạy. Hãy đối chiếu với nguồn độc lập trên host hoặc ứng dụng, ví dụ health endpoint xuất ra version, checksum binary, package version hoặc image digest.

## 3. Xác định hợp đồng kiểm tra trước khi triển khai

Giả sử nhóm vận hành có ứng dụng **example-app** chạy trên Ubuntu với **systemd**, phục vụ HTTP cổng **8080** và cung cấp hai endpoint:

- **GET /health** trả JSON có trạng thái và version, ví dụ body bên dưới.
- **GET /ready** chỉ trả thành công khi ứng dụng đã đủ khả năng phục vụ lưu lượng, kể cả các dependency thiết yếu.

~~~json
{
  "status": "ok",
  "version": "1.8.3"
}
~~~

Các endpoint, service name và giá trị trong bài là **giả định của hệ thống minh họa**. Khi áp dụng thực tế, phải kiểm tra API và SLA của ứng dụng trước khi đưa vào playbook.

Ma trận điều kiện chấp nhận ví dụ:

| Kiểm tra | Điều kiện PASS | Xử lý khi FAIL |
| --- | --- | --- |
| systemd | **example-app.service** tồn tại và state là **running** | Dừng rollout, điều tra log dịch vụ |
| Local TCP | Cổng 8080 mở trong thời hạn cho phép | Không chuyển sang bước tiếp theo |
| HTTP health | Status 200, JSON **status=ok** | Retry có giới hạn, sau đó báo lỗi |
| Version | JSON **version** khớp **app_release** đã duyệt | Không ghi nhận thành công, kiểm tra artifact |
| Cấu hình | File tồn tại, là file thường và có checksum SHA-256 | Ghi lỗi, kiểm tra template và đường dẫn |
| Config checksum (nếu có baseline) | SHA-256 khớp checksum đã duyệt cho host | Dừng rollout, xác định drift |
| Readiness | /ready đạt nếu đó là điều kiện phục vụ traffic | Chưa đưa máy vào cân bằng tải |
| Ghi nhận | Manifest chứa release, config commit, checksum, host | Chỉ ghi trạng thái đã xác minh sau các check |

Không phải ứng dụng nào cũng có endpoint version hoặc readiness. Nếu không có, phải chọn **bằng chứng tương đương đáng tin cậy**, và tài liệu hóa giới hạn của phép đo. Không nên tự đổi “health trả 200” thành “mọi chức năng đều hoạt động” khi chưa có smoke test phù hợp.

## 4. Chuẩn bị inventory và metadata của lần triển khai

Ví dụ cấu trúc một project Ansible:

~~~text
ansible-project/
├── inventories/
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── app.yml
├── release-metadata.yml
├── deploy.yml
└── verify-and-record.yml
~~~

Inventory production:

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
        app-prod-02:
          ansible_host: 192.0.2.22
          ansible_user: deploy
~~~

Biến môi trường chung:

~~~yaml
# inventories/prod/group_vars/app.yml
---
app_environment: prod
app_port: 8080
app_health_path: /health
app_config_path: /etc/example-app/app.conf
app_manifest_path: /var/lib/example-app/deployment.json
~~~

Dải IP **192.0.2.0/24** dành cho ví dụ tài liệu. Hãy thay bằng host thật, phương thức kết nối và quyền **become** phù hợp.

Metadata của bản phát hành:

~~~yaml
# release-metadata.yml — ví dụ dữ liệu công khai, không chứa secrets
---
app_release: "1.8.3"
config_commit: "0123456789abcdef0123456789abcdef01234567"
deployment_id: "pipeline-1042"
~~~

Hash 40 ký tự trong ví dụ là **placeholder**, không đại diện cho commit Git đã được xác thực. Trong pipeline thực tế, các trường phải được lấy từ nguồn build/release đã được tin cậy. **Đặc biệt không tự đặt config_commit dựa vào tên môi trường hay mã thời gian.**

### Thu thập commit cấu hình đúng cách

Tại **repository cấu hình trên control node hoặc trong CI**:

~~~bash
# Xác minh đang ở repository được dùng để triển khai
git rev-parse --show-toplevel

# In chính xác commit checkout hiện tại
git rev-parse --verify HEAD

# Xem các thay đổi chưa được commit
git status --porcelain
~~~

Lệnh **git rev-parse --verify HEAD** trả commit của checkout hiện tại, nhưng **không bao gồm các thay đổi chưa commit**. Nếu pipeline chấp nhận working tree có chỉnh sửa, chỉ ghi HEAD sẽ làm sai dấu vết nguồn. Nên yêu cầu trạng thái sạch hoặc ghi thêm định danh/bằng chứng của phần thay đổi ngoài commit được phép.

Cũng cần phân biệt repository: **config_commit** phải đến từ repository thực sự cung cấp playbook/template/inventory. Nếu ứng dụng, cấu hình và inventory nằm ở ba repo độc lập, cần ghi các commit riêng; không dùng một SHA để đại diện cho mọi nguồn.

## 5. Playbook kiểm tra sau triển khai và ghi manifest

Ví dụ sau giả định **deploy.yml đã triển khai example-app trước đó**. Nó chỉ thực hiện xác nhận, sau đó ghi manifest lên managed node; **không tự cài hoặc phát hành ứng dụng**. Người dùng cần thay đường dẫn, service và quy ước health theo hệ thống thật.

~~~yaml
# verify-and-record.yml
---
- name: Xác nhận và lưu dấu vết triển khai
  hosts: app
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  tasks:
    - name: Kiểm tra đầu vào của release
      ansible.builtin.assert:
        that:
          - app_release is defined
          - app_release is string
          - app_release | length > 0
          - config_commit is defined
          - config_commit is string
          - config_commit is match('^[0-9a-fA-F]{40}$|^[0-9a-fA-F]{64}$')
          - deployment_id is defined
          - deployment_id | length > 0
        fail_msg: Thiếu metadata release hoặc config_commit không hợp lệ.

    - name: Thu thập trạng thái service
      ansible.builtin.service_facts:

    - name: Xác nhận systemd service đang chạy
      ansible.builtin.assert:
        that:
          - "'example-app.service' in ansible_facts.services"
          - "ansible_facts.services['example-app.service'].state == 'running'"
        fail_msg: example-app.service chưa ở trạng thái running.

    - name: Chờ cổng ứng dụng sẵn sàng trên chính host
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ app_port }}"
        state: started
        timeout: 30

    - name: Kiểm tra HTTP health có giới hạn retry
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}{{ app_health_path }}"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: app_health
      until: app_health.status | default(0) == 200
      retries: 10
      delay: 3
      changed_when: false

    - name: Xác nhận nội dung health và đúng release
      ansible.builtin.assert:
        that:
          - app_health.json is defined
          - app_health.json.status | default('') == 'ok'
          - app_health.json.version | default('') == app_release
        fail_msg: Ứng dụng chưa healthy hoặc đang chạy sai version.

    - name: Lấy checksum của cấu hình đã triển khai
      ansible.builtin.stat:
        path: "{{ app_config_path }}"
        checksum_algorithm: sha256
        get_checksum: true
      register: app_config_stat

    - name: Xác nhận file cấu hình tồn tại và có checksum
      ansible.builtin.assert:
        that:
          - app_config_stat.stat.exists
          - app_config_stat.stat.isreg
          - app_config_stat.stat.checksum is defined
        fail_msg: Không tìm thấy file cấu hình được quản lý.

    - name: Đối chiếu checksum kỳ vọng khi được cung cấp
      ansible.builtin.assert:
        that:
          - app_config_stat.stat.checksum == expected_config_sha256
        fail_msg: File cấu hình trên host khác checksum đã duyệt.
      when: expected_config_sha256 is defined

    - name: Bảo đảm thư mục ghi manifest tồn tại
      ansible.builtin.file:
        path: /var/lib/example-app
        state: directory
        owner: root
        group: root
        mode: '0750'

    - name: Ghi manifest của bản đã được xác minh
      ansible.builtin.copy:
        dest: "{{ app_manifest_path }}"
        owner: root
        group: root
        mode: '0640'
        content: "{{ deployment_manifest | to_nice_json }}\n"
      vars:
        deployment_manifest:
          schema_version: 1
          deployment_id: "{{ deployment_id }}"
          environment: "{{ app_environment }}"
          host: "{{ inventory_hostname }}"
          app_release: "{{ app_release }}"
          config_commit: "{{ config_commit }}"
          config_file_sha256: "{{ app_config_stat.stat.checksum }}"
          verification: passed

    - name: In tóm tắt không chứa secret
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          release: "{{ app_release }}"
          config_commit: "{{ config_commit }}"
          config_sha256: "{{ app_config_stat.stat.checksum }}"
          deployment_id: "{{ deployment_id }}"
          verification: passed
~~~

### Vì sao các bước được sắp xếp như vậy?

- **Assert đầu vào trước:** không tiếp tục khi thiếu release hoặc commit hợp lệ về mặt định dạng. Một SHA đúng định dạng **chưa chứng minh** commit tồn tại; pipeline phải lấy nó từ Git checkout xác thực.
- **service_facts:** kiểm tra state thay vì gọi module service với **state: started** làm dịch vụ tự khởi động và che mất lỗi đang xảy ra. Ví dụ giả định dùng systemd; cách kiểm tra có thể khác trên Windows, container hoặc init system khác.
- **wait_for:** chờ local TCP mở, có timeout rõ ràng. Cổng mở là tín hiệu ban đầu, không thay thế HTTP health.
- **uri:** kiểm tra HTTP theo chính sách và retry có giới hạn. Endpoint dùng localhost trên managed node. Nếu cần xác nhận từ phía cân bằng tải hoặc từ mạng bên ngoài, phải kiểm tra thêm ở vị trí đó.
- **assert version:** ứng dụng phải báo đúng **app_release**; nếu cổng đã mở nhưng release cũ vẫn phục vụ, bài kiểm tra sẽ FAIL.
- **stat:** đo checksum SHA-256 của file được triển khai. Khi có checksum được duyệt theo host, so sánh trực tiếp thay vì chỉ lưu con số.
- **copy manifest:** đặt **sau toàn bộ điều kiện PASS**. Một health check thất bại sẽ khiến play dừng trước khi ghi trạng thái **verification: passed**.

Manifest được tạo từ các đầu vào ổn định nên một lần chạy lại với cùng release và nội dung cấu hình không bắt buộc thay đổi tệp. Không tạo timestamp động trong nội dung file ở mỗi lần chạy nếu muốn giữ tính **idempotent**. Thời điểm thực thi có thể được ghi ở pipeline/log riêng hoặc dùng một timestamp được chốt duy nhất cho mỗi deployment.

### Ví dụ manifest thực tế sẽ có dạng gì?

~~~json
{
  "app_release": "1.8.3",
  "config_commit": "0123456789abcdef0123456789abcdef01234567",
  "config_file_sha256": "<sha256-thuc-te-tren-host>",
  "deployment_id": "pipeline-1042",
  "environment": "prod",
  "host": "app-prod-01",
  "schema_version": 1,
  "verification": "passed"
}
~~~

Dòng checksum ở trên là **placeholder để giải thích cấu trúc**; Ansible sẽ ghi giá trị hex được module **stat** tính trên managed node. Manifest chỉ nên chứa thông tin cần truy vết; không bao giờ ghi credential, token, biến Vault giải mã hoặc kết quả debug chứa secret.

## 6. Chạy đúng trình tự: kiểm tra, deploy, verify, rồi mở rộng

Giả sử **deploy.yml** là playbook triển khai thực của project và **release-metadata.yml** đã được pipeline tạo từ bản phát hành được phê duyệt.

~~~bash
# Kiểm tra phạm vi trước khi thay đổi hệ thống
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-01 --list-hosts

# Kiểm tra cú pháp
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --syntax-check

# Xem trước thay đổi trên canary (trong phạm vi module hỗ trợ)
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-01 --check --diff \
  --extra-vars @release-metadata.yml

# Triển khai thật lên host canary
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-01 \
  --extra-vars @release-metadata.yml

# Xác minh và ghi manifest cho chính host vừa triển khai
ansible-playbook -i inventories/prod/hosts.yml \
  verify-and-record.yml --limit app-prod-01 \
  --extra-vars @release-metadata.yml
~~~

Chỉ sau khi canary đạt các điều kiện chấp nhận, tiếp tục triển khai host còn lại hoặc nhóm tiếp theo:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-02 \
  --extra-vars @release-metadata.yml

ansible-playbook -i inventories/prod/hosts.yml \
  verify-and-record.yml --limit app-prod-02 \
  --extra-vars @release-metadata.yml
~~~

**Lưu ý:** các lệnh ví dụ này không cung cấp nội dung của **deploy.yml**; nó phải tồn tại và có logic cài đặt/triển khai ứng dụng phù hợp. Không chạy trên hệ thống thật nếu chưa chuẩn bị dependency, network, quyền truy cập, kế hoạch rollback và điều kiện chấp nhận.

Ở các hệ thống lớn, có thể tích hợp check vào **post_tasks** của playbook triển khai và dùng **serial** để xử lý từng đợt. Khi tổ chức như vậy, cần bảo đảm verify chỉ được thực thi sau khi role triển khai và các handlers cần thiết đã chạy; có thể dùng **meta: flush_handlers** ở điểm phù hợp nếu health phụ thuộc vào handler reload/restart. Trong nhiều playbook, handlers mặc định chạy ở các điểm flush của play, nên việc đặt health check quá sớm có thể kiểm tra cấu hình cũ.

Sử dụng **--check/--diff** trước deploy vẫn cần thiết, nhưng check mode chỉ mô phỏng khi module hỗ trợ, và diff có thể lộ thông tin nhạy cảm trong cấu hình. Với tài nguyên chứa mật khẩu, áp dụng **no_log** và kiểm soát output tương ứng.

## 7. Kiểm tra cả readiness và đường đi của người dùng

Health local hữu ích để xác định mỗi host hoạt động, nhưng một dịch vụ có thể khỏe trên localhost mà không thể truy cập qua load balancer, firewall hoặc TLS ở lớp ngoài.

Với ứng dụng có endpoint riêng cho readiness, có thể bổ sung:

~~~yaml
- name: Xác nhận endpoint readiness trên host
  ansible.builtin.uri:
    url: "http://127.0.0.1:{{ app_port }}/ready"
    method: GET
    status_code: 200
    timeout: 5
  register: readiness
  until: readiness.status | default(0) == 200
  retries: 10
  delay: 3
  changed_when: false
~~~

Điều kiện **readiness** có thể bao gồm database, cache, hàng đợi hoặc các dependency. Tuy nhiên, không nên bắt endpoint health luôn kiểm thử tất cả dịch vụ phụ thuộc nếu điều đó làm hàng loạt container bị đánh dấu lỗi chỉ vì một dependency bên ngoài; cần thống nhất ý nghĩa liveness và readiness với nhóm ứng dụng.

Để kiểm thử từ một nơi đại diện cho luồng người dùng, có thể chạy **ansible.builtin.uri** trên control node bằng **delegate_to: localhost** và kiểm tra endpoint công khai hoặc endpoint canary:

~~~yaml
- name: Kiểm tra luồng truy cập từ control node
  ansible.builtin.uri:
    url: "https://app.example.invalid/ready"
    method: GET
    status_code: 200
    timeout: 10
  delegate_to: localhost
  become: false
  register: external_ready
  changed_when: false
~~~

Miền **example.invalid** là placeholder nên lệnh phải được thay bằng endpoint thật. Trước khi coi check này là bằng chứng trên từng host, cần biết load balancer đang định tuyến đến đâu: truy cập qua URL chung có thể trả 200 từ một host khác và che lỗi trên canary.

Smoke test có thể xác minh hành vi API quan trọng, khả năng đọc dữ liệu hoặc xử lý một request thử nghiệm không phá hủy trạng thái. Khi cần dữ liệu test, phải chuẩn bị cơ chế cleanup hoặc dataset phù hợp và tránh ghi secrets ra log.

## 8. Gắn dấu vết với commit, artifact và kết quả thực tế

Một bản ghi đủ hữu ích cho điều tra nên trả lời:

1. **Ai/cái gì yêu cầu triển khai?** ID pipeline, change request, người phê duyệt hoặc automation.
2. **Triển khai ở đâu?** Environment, inventory source, host và nhóm.
3. **Triển khai cái gì?** App release, artifact digest, commit nguồn ứng dụng nếu phù hợp.
4. **Cấu hình từ đâu?** Config repository commit, inventory revision, role/collection version và bộ biến đã được phê duyệt.
5. **Đã đo thấy gì?** Version runtime, trạng thái health/readiness, checksum file, kết quả smoke test.
6. **Khi nào và với bằng chứng nào?** Timestamp của pipeline, job URL, log/report đã lọc bí mật.

Nếu ứng dụng được đóng gói thành container, dùng digest image bất biến sẽ chắc chắn hơn tag có thể bị thay đổi. Nếu phát hành bằng package, lưu version và checksum của package. Một Git commit có thể trỏ đến source code nhưng không chứng minh binary trên host được build từ commit đó; cần một chuỗi cung ứng artifact đáng tin cậy.

### Thu thập manifest làm bằng chứng pipeline

Sau khi ghi manifest trên máy đích, có thể thu thập bản sao vào thư mục artifact trên control node:

~~~yaml
- name: Thu thập manifest triển khai của từng host
  ansible.builtin.fetch:
    src: /var/lib/example-app/deployment.json
    dest: ./artifacts/
    flat: false
~~~

**fetch** với **flat: false** tổ chức kết quả có tên host và đường dẫn nguồn, giúp tránh các host ghi đè file của nhau. Cần chạy task này khi host đã có manifest và kiểm soát nơi lưu artifact. Nếu một bước deploy thất bại, không được gán nhãn bản ghi **passed** chỉ vì còn manifest từ lần triển khai trước.

Manifest trên host cho biết trạng thái của lần xác minh đã ghi, **không phải chứng cứ vĩnh viễn rằng host vẫn không đổi**. Drift có thể xảy ra sau đó do sửa file thủ công, automation khác hoặc thay đổi runtime. Cần kiểm tra lại checksum và runtime khi audit hoặc trước lần triển khai kế tiếp.

### Kiểm soát thay đổi ngoài Git

Hai tình huống gây nhầm lẫn thường gặp:

- **Working tree chưa sạch:** **config_commit** chỉ cho biết HEAD, chưa bao gồm thay đổi chưa commit. CI nên chỉ triển khai từ revision đã chốt và kiểm tra trạng thái repository.
- **Cấu hình sinh từ biến ngoài repository:** Vault, secret manager, dynamic inventory hoặc lookup có thể thay đổi mà commit vẫn giống nhau. Bản ghi nên gồm version/ID nguồn cấu hình ngoài, hoặc checksum đã duyệt của dữ liệu đầu ra, nhưng không đưa plaintext secret vào manifest.

Nếu cần biết một tệp nhạy cảm có đúng nội dung mà không lộ thông tin, hãy chỉ báo kết quả PASS/FAIL của phép so sánh hoặc dùng cơ chế băm/định danh được thiết kế phù hợp với chính sách bảo mật; ngay cả hash công khai của secret có entropy thấp cũng có thể tạo rủi ro dò đoán ngoại tuyến.

## 9. Cơ chế fail, retry và rollback

### Retry có giới hạn

Ứng dụng thường cần vài giây để khởi động, nên dùng **until**, **retries** và **delay** trong health check. Nhưng không nên retry vô hạn:

- Retry quá ít dễ báo lỗi giả khi ứng dụng đang warm-up.
- Retry quá nhiều giữ rollout bị treo hoặc che lỗi thực.
- Retry status 200 mà không kiểm tra version có thể chấp nhận bản release cũ.
- Một endpoint trả 500 liên tục cần thông báo rõ lỗi và liên kết tới log ứng dụng.

Nếu tiêu chí không đạt sau số lần cho phép, task phải **FAIL** để pipeline dừng.

### Thất bại không được tạo bằng chứng thành công giả

Không ghi bản ghi **verification: passed** trước khi health/version/config check hoàn thành. Một task **rescue** có thể dùng để thu thập log đã che dữ liệu hoặc tạo bản ghi thất bại riêng, nhưng không nên vô tình chuyển trạng thái triển khai thành thành công.

Ví dụ cách ghi báo cáo lỗi bằng cấu trúc block/rescue:

~~~yaml
- name: Kiểm tra có xử lý thất bại
  block:
    - name: Xác nhận một điều kiện quan trọng
      ansible.builtin.assert:
        that:
          - deployment_verified | default(false) | bool
        fail_msg: Điều kiện triển khai chưa đạt.

  rescue:
    - name: Ghi nhận sự cố vào log kiểm soát
      ansible.builtin.debug:
        msg: "Deployment verification FAILED trên {{ inventory_hostname }}"

    - name: Giữ trạng thái playbook là thất bại
      ansible.builtin.fail:
        msg: Dừng rollout để điều tra hoặc rollback.
~~~

Đoạn này chỉ minh họa xử lý lỗi, chưa phải cơ chế rollback. **Không** giả định rằng Ansible tự khôi phục bản cũ sau khi một task thất bại.

### Rollback cần dữ liệu gì?

Để rollback có kiểm soát, cần lưu đủ metadata của lần triển khai **đang hoạt động tốt trước đó**:

| Dữ liệu | Lý do |
| --- | --- |
| Previous app release/artifact digest | Có đúng binary/package/image để đưa về |
| Previous config commit và inventory revision | Tái tạo được cấu hình đã duyệt |
| Previous rendered config hoặc backup có kiểm soát | Phục hồi file khi cần và có quyền thực hiện |
| Database schema/migration state | Đánh giá xem mã ứng dụng cũ còn đọc được dữ liệu hay không |
| Deployment ID và kết quả kiểm tra trước | Xác định mốc rollback tin cậy |
| Phương án chuyển traffic | Tránh đưa host lỗi trở lại phục vụ |

Cấu hình rollback chỉ an toàn khi tương thích với trạng thái dữ liệu hiện có. Không phải migration database nào cũng đảo ngược được. Sau rollback vẫn phải chạy **cùng loại health/version/config verification** và ghi manifest của trạng thái được khôi phục.

## 10. Kiểm soát secrets và độ tin cậy của bằng chứng

Trong hạ tầng thực tế, template ứng dụng có thể cần secrets mã hóa bằng **Ansible Vault**. Những biến đó chỉ được giải mã khi Ansible nhận đúng khóa; release manifest và thông báo debug không được chứa giá trị giải mã.

Các nguyên tắc:

- Đặt **no_log: true** cho các task xử lý credential hoặc output nhạy cảm. Không in toàn bộ **hostvars** hoặc template chứa password.
- Bảo vệ file cấu hình đích bằng **owner/group/mode**, giới hạn quyền CI và log pipeline.
- Không đưa Vault password, token hoặc SSH private key vào **release-metadata.yml** được commit. Tệp này chỉ chứa ID phiên bản và metadata không nhạy cảm.
- Không coi **--check --diff** là bảo đảm an toàn tuyệt đối: một số task không mô phỏng được, và diff có thể làm lộ nội dung.
- Nếu endpoint xác minh cần Authorization header, lấy token từ secret manager/Vault và dùng **no_log** ở task gọi API, không ghi header vào log.
- Không tạo bản dump đầy đủ kết quả kiểm tra khi API health trả cả thông tin riêng tư hoặc dữ liệu khách hàng.

Độ tin cậy của manifest phụ thuộc vào **quyền ghi file**, nguồn metadata và quy trình đối chiếu. Nếu một tài khoản có thể tùy ý sửa file manifest trên host, file đó không phải bằng chứng chống giả mạo. Với yêu cầu kiểm toán cao, nên lưu bằng chứng ở CI/CD hoặc hệ thống audit có quyền và chính sách lưu giữ riêng, kèm job ID và dấu vết cấp phát artifact.

## 11. Lỗi vận hành thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Playbook thành công nhưng HTTP 503 | Service khởi động nhưng dependency chưa sẵn sàng | Thêm readiness check và retry có giới hạn |
| Health 200 nhưng version vẫn cũ | Load balancer trỏ host khác, artifact chưa đổi hoặc cache | Kiểm tra version trực tiếp trên canary/host và đường đi traffic |
| Version đúng nhưng cấu hình không đúng | Host vars, template, Vault hoặc thao tác thủ công gây drift | Kiểm tra file checksum và baseline theo host |
| Commit đúng nhưng file trên host khác nhau | Cấu hình được render từ biến hoặc facts riêng | Ghi checksum per-host, không đồng nhất commit với file hash |
| Mỗi lượt verify làm Ansible báo changed | Manifest dùng timestamp động hoặc ghi file không idempotent | Chốt metadata theo deployment, chỉ ghi lại khi nội dung đổi |
| Hệ thống báo passed dù health thất bại | Ghi manifest quá sớm hoặc rescue nuốt lỗi | Xác nhận trước rồi ghi; giữ exit code lỗi |
| Bằng chứng chứa password | Debug, diff hoặc log API lộ secret | no_log và kiểm soát dữ liệu đưa vào artifact |
| Deploy xong mới phát hiện sai inventory | Thiếu --list-hosts và kiểm tra ma trận | Xác minh inventory, limit, biến trước khi apply |
| Canary PASS nhưng các host còn lại FAIL | Host khác cấu hình/mạng/quyền | Verify trên từng host và dừng theo đợt |
| Rollback về binary cũ nhưng ứng dụng vẫn lỗi | Database/schema hoặc cấu hình không tương thích | Kiểm tra kế hoạch rollback toàn hệ thống và xác nhận lại |
| Bản ghi đã cũ nhưng bị hiểu là trạng thái hiện tại | Manifest không cập nhật khi có drift | Kiểm tra runtime/checksum lại khi cần, lưu thời điểm xác minh |

## 12. Bài tập thực hành

**Bài 1 – Thiết kế điều kiện chấp nhận.** Một dịch vụ API mở cổng 8080, nhưng cần database trước khi xử lý request. Hãy đề xuất bốn phép xác minh: systemd, kết nối TCP, readiness và version. Giải thích mỗi phép đo phát hiện được vấn đề gì.

**Bài 2 – Phát hiện release sai.** Pipeline yêu cầu app_release **1.8.3**, nhưng endpoint trả JSON version **1.8.2** cùng status **ok**. Dự đoán điều gì xảy ra trong **verify-and-record.yml** và vì sao không được ghi manifest trạng thái passed.

**Bài 3 – Truy vết cấu hình.** Hai host chạy cùng app_release và config_commit, nhưng checksum file app.conf khác nhau. Nêu ít nhất ba nguyên nhân khả dĩ và cách xác định sự khác biệt có chủ đích hay không.

**Bài 4 – Kiểm tra idempotency.** Chạy lại playbook verify-and-record với cùng release và file cấu hình chưa đổi. Xác định task nào nên báo **ok**, task nào có thể báo **changed** lần đầu và lý do không nên tạo timestamp mới mỗi lần ghi manifest.

**Bài 5 – Tích hợp canary.** Với 10 host sau load balancer, thiết kế các đợt triển khai, kiểm tra readiness, xác nhận phiên bản và điều kiện dừng. Giải thích vì sao một HTTP 200 từ URL chung chưa chứng minh mọi host đã lên bản mới.

**Bài 6 – Lập kế hoạch rollback.** Một bản cập nhật ứng dụng kèm migration database. Hãy liệt kê các thông tin cần ghi trong manifest, các bước kiểm tra tương thích ngược và cách xác nhận sau khi rollback.

**Bài 7 – Kiểm toán secrets.** Trong file cấu hình có mật khẩu database. Đề xuất cách kiểm tra checksum, lưu dấu vết và gửi báo cáo CI mà không xuất plaintext hoặc hash dễ dò đoán của bí mật ra nơi công khai.

## 13. Nguyên tắc ghi nhớ

- **PLAY RECAP là điểm khởi đầu:** cần xác nhận cả dịch vụ, HTTP readiness, phiên bản runtime và trạng thái cấu hình thực tế.
- **Commit cấu hình cho biết nguồn**, **checksum file cho biết nội dung trên host**, còn **release/artifact digest cho biết ứng dụng đã phát hành**; những bằng chứng này bổ sung cho nhau.
- **Chỉ ghi manifest passed sau khi kiểm tra đạt.** Nếu không đạt, dừng rollout và giữ bằng chứng lỗi thay vì công bố thành công.
- **Dùng cùng inventory, biến, role, collection và release metadata** trong các bước deploy và verify; kiểm tra theo canary trước khi mở rộng.
- **Không lưu bí mật trong log hoặc manifest.** Kết hợp Vault, quyền truy cập, no_log và CI artifact có kiểm soát.
- **Rollback cũng là một lần triển khai cần xác nhận.** Phải giữ được release/config đã biết tốt và đánh giá trạng thái database cùng các dependency.

Khi các bước trên được đưa vào playbook hoặc pipeline, Ansible không chỉ tự động thay đổi cấu hình mà còn giúp chứng minh **đã triển khai đúng bản nào, từ nguồn nào, trên host nào, và đã kiểm tra thành công bằng điều kiện gì**.
