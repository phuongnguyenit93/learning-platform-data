# Đánh giá khi cần module hoặc plugin riêng thay cho nội dung sẵn có

Ansible cung cấp nhiều cách tự động hóa: module có sẵn, playbook, roles, collections, template Jinja2, lookup, filter, inventory plugin và connection plugin. Khi gặp một hệ thống mới hoặc quy trình cấu hình đặc thù, phản xạ phổ biến là **viết ngay module Python hoặc plugin riêng**. Cách đó đôi khi cần thiết, nhưng thường tạo thêm một thành phần phải kiểm thử, phát hành, cập nhật bảo mật và hỗ trợ qua nhiều phiên bản Ansible.

Bài học thuộc chương **Mở rộng Ansible** trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, nơi người học đã làm việc với inventory, kết nối, playbook, module, Jinja2, roles, collections, Vault và kiểm tra thay đổi trước khi chạy trên nhiều máy. Mục tiêu không chỉ là biết *cách* viết phần mở rộng mà quan trọng hơn là **đánh giá khi nào đáng viết**, khi nào nên tái sử dụng nội dung sẵn có và cách chứng minh quyết định kỹ thuật đó.

Sau bài học, bạn có thể:

1. Phân biệt **module**, **plugin**, **role**, **collection** và một đoạn task dùng module có sẵn.
2. Ưu tiên tìm giải pháp **ansible.builtin**, collection phù hợp và mô hình playbook/role trước khi phát triển mới.
3. Đánh giá yêu cầu về idempotency, check mode, diff, lỗi, bảo mật, hiệu năng, phạm vi tái sử dụng và chi phí bảo trì.
4. Chọn đúng điểm mở rộng: module để quản lý trạng thái tài nguyên; filter/lookup/inventory/action/connection plugin cho những nhu cầu khác nhau.
5. Thiết kế hợp đồng đầu vào/đầu ra, kiểm thử và đóng gói một phần mở rộng vào collection với ranh giới quyền rõ ràng.

## 1. Nắm đúng công cụ trước khi quyết định mở rộng

Các thành phần Ansible có mục đích khác nhau:

| Thành phần | Nó làm gì? | Khi nào ưu tiên? |
| --- | --- | --- |
| **Playbook/task** | Điều phối các bước và điều kiện theo host | Quy trình có thể mô tả bằng module sẵn có |
| **Role** | Đóng gói tasks, handlers, defaults, templates, files, meta | Cần tái sử dụng một quy trình cấu hình |
| **Module** | Thực hiện một đơn vị thao tác/quản lý tài nguyên và trả kết quả JSON | Cần giao diện tài nguyên có trạng thái rõ ràng |
| **Plugin** | Mở rộng một cơ chế của Ansible: filter, lookup, inventory, connection, callback, action... | Cần thay đổi cách Ansible lấy dữ liệu, kết nối, render hoặc điều phối |
| **Collection** | Gói phân phối modules, plugins, roles, module_utils, tài liệu và tests | Cần chia sẻ, version hóa và phát hành nội dung Ansible |
| **Jinja2 template** | Render dữ liệu thành văn bản theo biến | Chỉ cần tạo file cấu hình từ dữ liệu đã được chuẩn bị |

**Collection là phương tiện đóng gói**, không phải giải pháp thay thế module hoặc plugin. Một collection có thể chứa cả hai. Một role cũng không phải module: role thường gọi nhiều module để tiến hành các bước, còn module định nghĩa một thao tác với tham số và kết quả có cấu trúc.

### Module và plugin khác nhau về trách nhiệm

Module như **ansible.builtin.file**, **ansible.builtin.template**, **ansible.builtin.uri** thường được gọi từ task và có hợp đồng trạng thái **changed/failed**. Nhiều module thực thi trên managed node; khi dùng **hosts: localhost**, **connection: local** hoặc **delegate_to: localhost**, module chạy tại môi trường được chỉ định.

Plugin có nhiều loại và vị trí thực thi:

- **Filter plugin** bổ sung hàm chuyển đổi giá trị trong Jinja2.
- **Lookup plugin** lấy dữ liệu từ nguồn phục vụ quá trình template/biến, thường ở phía control node.
- **Inventory plugin** biến nguồn dữ liệu thành host/group/vars.
- **Connection plugin** xác định cách giao tiếp với đích.
- **Callback plugin** xử lý events/output.
- **Action plugin** chạy logic điều phối ở phía controller cho một task/module.
- **Strategy plugin** điều chỉnh cách lập lịch task giữa các host.

Không nên tạo module mới chỉ để viết hoa chuỗi hay chuẩn hóa tên: đó là trường hợp có thể dùng **filter**. Ngược lại, không nên thực hiện thao tác ghi cấu hình hạ tầng trực tiếp trong filter; nó làm mờ mô hình **changed**, **check mode**, lỗi và quyền.

## 2. Cây quyết định: tái sử dụng trước, mở rộng sau

Quy trình lựa chọn có thể biểu diễn như sau:

~~~mermaid
flowchart TD
    A[Phát sinh nhu cầu tự động hóa] --> B{Module built-in hoặc collection đã xử lý được?}
    B -- Có --> C[Dùng module phù hợp và kiểm thử]
    B -- Chưa --> D{Có thể ghép an toàn bằng nhiều task/role?}
    D -- Có --> E[Dùng playbook/role với idempotency và verify]
    D -- Không --> F{Chỉ cần chuyển đổi dữ liệu hoặc nguồn biến?}
    F -- Có --> G[Đánh giá filter/lookup/inventory plugin]
    F -- Không --> H{Cần quản lý một tài nguyên có trạng thái?}
    H -- Có --> I[Đánh giá custom module]
    H -- Không --> J[Đánh giá action/connection/callback/strategy plugin]
    I --> K[Thiết kế API, test, security, ownership]
    G --> K
    J --> K
    K --> L{Lợi ích vượt chi phí sở hữu?}
    L -- Không --> M[Đơn giản hóa yêu cầu hoặc dùng giải pháp sẵn có]
    L -- Có --> N[Phát triển và đóng gói collection]
~~~

Nên đặt các câu hỏi theo thứ tự:

1. **Đã có module hỗ trợ tài nguyên chưa?** Tìm theo FQCN, ví dụ **ansible.builtin**, **ansible.posix**, collection của nhà cung cấp hoặc collection được tổ chức chấp nhận.
2. **Vấn đề là một bước hay một quy trình?** Nếu chỉ cần kết hợp template → copy → restart → verify, role có thể đủ.
3. **Yêu cầu có thực sự cần logic chạy trong Ansible engine không?** Nếu chỉ chuẩn hóa dữ liệu trong Jinja2, filter có thể phù hợp.
4. **Có trạng thái mong muốn và trạng thái hiện tại không?** Nếu cần tạo/cập nhật/xóa một tài nguyên không được module hiện có hỗ trợ, custom module bắt đầu đáng cân nhắc.
5. **Ai sẽ bảo trì thành phần mới trong hai năm tới?** Nếu không có chủ sở hữu, test và kế hoạch nâng phiên bản, tránh tạo phần mở rộng không thể vận hành.

**Đừng chọn công cụ theo sở thích ngôn ngữ lập trình.** Việc một API có thể gọi bằng Python không có nghĩa phải viết Python module. Đôi khi **ansible.builtin.uri** cùng một số assert và verify đã đáp ứng đầy đủ.

## 3. Tìm nội dung sẵn có một cách có hệ thống

Một quyết định tự viết chỉ đáng tin khi đã có bằng chứng đã rà những khả năng gần nhất.

### Bắt đầu từ ansible.builtin

Các ví dụ thường giải quyết được nhiều việc:

| Nhu cầu | Nội dung có thể xem trước | Lý do |
| --- | --- | --- |
| Quản lý file/owner/mode | **ansible.builtin.file**, **copy**, **template** | Có trạng thái khai báo, mode và khả năng chạy lại |
| Package/service | **ansible.builtin.package**, **service**, **systemd_service** | Tránh tự chạy shell kiểm tra thủ công |
| Gọi HTTP API | **ansible.builtin.uri** | Có method, status, headers, JSON và TLS options |
| Tải tài nguyên | **ansible.builtin.get_url** | Có checksum/validation theo module |
| Phân tích metadata file | **ansible.builtin.stat** | Không cần tải cả file về controller |
| Đọc/tìm dữ liệu biến | **lookup/query**, filter sẵn có | Tránh viết lookup/filter trùng lặp |
| Kiểm tra chính sách | **ansible.builtin.assert**, **fail** | Trả FAIL rõ khi preflight không đạt |
| Tổ chức quy trình | **include_tasks**, **import_role**, **roles** | Không cần module mới cho logic điều phối |

Ví dụ, một file cấu hình được quản lý bằng template Jinja2, kiểm tra cú pháp trước khi ghi và reload qua handler thường **không cần module Python riêng**.

### Tiếp theo là collections

Cân nhắc nội dung từ collection của vendor hoặc cộng đồng khi chúng có đầy đủ:

- Tài liệu và ví dụ dùng được cho **platform/API version** của bạn.
- Phiên bản hỗ trợ **ansible-core/Python/SDK** mà runner đang sử dụng.
- Hợp đồng **state, check mode, diff, idempotence, return values** phù hợp.
- Chính sách hỗ trợ, issue handling, bảo mật và tốc độ sửa lỗi chấp nhận được.
- License và nguồn phát hành được tổ chức phê duyệt.
- Khả năng dùng FQCN ổn định và pin version trong dự án.

Tra cứu trên môi trường đã chuẩn bị:

~~~bash
ansible-playbook --version
ansible-galaxy collection list

# Xem tham số và yêu cầu module built-in
ansible-doc -t module ansible.builtin.uri
ansible-doc -t module ansible.builtin.template

# Ví dụ: chỉ chạy khi collection tương ứng đã được cài
ansible-doc -t module community.general.some_module
~~~

**community.general.some_module** là tên minh họa, không bảo đảm có module thật. Trong thực tế phải thay bằng **FQCN chính xác** đã xác minh trước khi dùng **ansible-doc**.

**Không đánh giá dựa trên tên module một mình.** Một module có tên giống tài nguyên nhưng không hỗ trợ chức năng bạn cần — như xóa, pagination, check mode, một field API mới hoặc quyền cần thiết — thì chưa chắc là lựa chọn an toàn.

## 4. Những dấu hiệu cho thấy chưa cần viết phần mở rộng

Trước khi tạo code mới, hãy kiểm tra các trường hợp sau.

### Chỉ cần gom task và biến thành một role

Nếu nhiều đội đang lặp:

~~~yaml
- name: Tạo thư mục cấu hình
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: example-app
    mode: '0750'

- name: Render file cấu hình
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example-app
    mode: '0640'
  notify: Restart example app
~~~

Đây là **chuỗi thao tác có sẵn**, nên đóng vào role **app_config** với defaults/argument_specs/handlers/test, chứ không phải viết module mới để tự tạo thư mục và render Jinja2.

### Chỉ cần một phép biến đổi Jinja2 đơn giản

~~~jinja2
{{ service_name | lower | trim | replace(' ', '-') }}
~~~

Nếu quy tắc chuẩn hóa chỉ là những phép biến đổi hiển nhiên, dùng filter sẵn có sẽ dễ review hơn. Chỉ cân nhắc filter plugin riêng khi có **schema và nhiều trường hợp biên phức tạp**, được tái sử dụng rộng hoặc cần lỗi/validation nhất quán.

### Chỉ cần gọi API một vài bước

Nếu API chỉ có một endpoint đọc và một endpoint cập nhật trạng thái, **ansible.builtin.uri** có thể đủ. Nếu sau đó cần xử lý pagination, resource diff phức tạp, error taxonomy, retry/backoff hay quan hệ tài nguyên lặp trong nhiều project, mức lợi ích của module riêng có thể tăng.

### Chỉ thiếu một lệnh shell

**ansible.builtin.command** hoặc **shell** có thể cần khi công cụ chuyên dụng không có module, nhưng cần giải thích:

- Khi nào task được coi **changed**?
- Có thể chạy lại mà không tạo thay đổi thừa không?
- **check mode** sẽ báo gì?
- Dữ liệu đầu vào có được tách argv/escape để tránh injection không?
- Nếu command lỗi giữa chừng, hệ thống còn ở trạng thái nào?
- Có thể dùng module có sẵn thay thế không?

Lạm dụng **shell** để né việc tìm module tốt có thể làm playbook mất tính khai báo và khó kiểm chứng, nhưng **một command có guard rõ** vẫn tốt hơn việc vội tạo module không được bảo trì.

## 5. Bảng đánh giá lợi ích và chi phí sở hữu

Một custom module hoặc plugin tạo ra một **API nội bộ**. API đó cần người dùng tin tưởng và nâng cấp được. Có thể đánh giá theo các tiêu chí sau:

| Tiêu chí | Thiên về tái sử dụng | Thiên về custom |
| --- | --- | --- |
| Mức lặp lại | Dùng trong một role nhỏ | Nhiều teams và nhiều playbook dùng |
| Hỗ trợ từ module hiện có | Đáp ứng phần lớn use case | Thiếu thao tác cốt lõi, khó ghép an toàn |
| Trạng thái tài nguyên | Dễ GET/compare/PUT bằng vài task | Phức tạp, cần reconcile nhất quán |
| Giao diện API | Ổn định, tài liệu tốt | API độc quyền, có quy tắc bất biến riêng |
| Check/diff/rollback | Các module sẵn có đáp ứng | Cần mô hình chuyên biệt và audit rõ |
| Performance | Ít API calls, dữ liệu nhỏ | Nhiều bước lặp; một client tốt có thể giảm calls |
| Security | Credential/permissions đã được quản lý | Cần abstraction để giảm lộ secret và rủi ro injection |
| Testing/ownership | Không có đội bảo trì custom | Có owner, CI, versioning và hỗ trợ nâng cấp |
| Tính tương thích | Có upstream active | Upstream không còn hỗ trợ platform bắt buộc |

**Không có ngưỡng số học cố định** như “trên ba task phải viết module”. Ba task với GET/PUT/verify có thể rất rõ ràng; một task shell thiếu idempotence cũng có thể gây rủi ro lớn. Quyết định dựa trên **độ đúng, rủi ro, khả năng duy trì và chi phí vận hành thực tế**.

### Chi phí thường bị bỏ sót

- Viết tài liệu, ví dụ, argument spec, return values và changelog.
- Test cho lỗi API, timeout, rate limit, SSL, phân quyền và dữ liệu không hợp lệ.
- Kiểm tra idempotence, check mode, diff, trạng thái changed.
- Nâng Python, ansible-core, SDK, collections và Execution Environment.
- Sửa CVE/dependency, bảo đảm không xuất secrets ra log.
- Quản lý package/namespace/FQCN và các version đã phát hành.
- Hỗ trợ người dùng khi API vendor thay đổi.

Nếu dùng module có sẵn đã được hỗ trợ tốt, phần chi phí này chủ yếu nằm ở upstream và việc kiểm thử tích hợp của nhóm bạn.

## 6. Ví dụ: trước khi viết module hãy thử uri và playbook

Giả sử một **service catalog API nội bộ** có tài nguyên **entry**, mỗi entry có thuộc tính **tier** là **bronze/silver/gold**. API giả định:

- **GET /api/v1/entries/{name}** trả **200** và JSON chứa **tier**, hoặc **404** khi chưa tồn tại.
- **PUT /api/v1/entries/{name}** với JSON **{"tier": "..."}** tạo/cập nhật entry, trả **200/201/204**.
- HTTPS dùng chứng chỉ tin cậy; token bearer có quyền hạn chế.
- PUT của API được thiết kế để đặt **trạng thái mong muốn**, không tạo bản ghi mới hoặc sự kiện phụ ngoài ý muốn mỗi lần gọi.

Với hợp đồng đơn giản này, một playbook khai báo được trạng thái bằng module có sẵn:

~~~yaml
---
- name: Đồng bộ một entry thử nghiệm vào service catalog
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    catalog_api_base: "https://catalog.example.invalid/api/v1"
    catalog_entry_name: "example-app"
    catalog_desired_tier: "silver"

  tasks:
    - name: Kiểm tra đầu vào trước khi gọi API
      ansible.builtin.assert:
        that:
          - catalog_entry_name is match('^[a-z0-9][a-z0-9-]{0,62}$')
          - catalog_desired_tier in ['bronze', 'silver', 'gold']
          - vault_catalog_api_token is defined
          - vault_catalog_api_token | length > 0
        fail_msg: Đầu vào hoặc credential API không hợp lệ.
      no_log: true

    - name: Đọc entry hiện tại
      ansible.builtin.uri:
        url: "{{ catalog_api_base }}/entries/{{ catalog_entry_name }}"
        method: GET
        headers:
          Authorization: "Bearer {{ vault_catalog_api_token }}"
        return_content: true
        status_code:
          - 200
          - 404
        validate_certs: true
        timeout: 15
      register: catalog_current
      changed_when: false
      no_log: true

    - name: Chỉ PUT khi entry thiếu hoặc tier khác
      ansible.builtin.uri:
        url: "{{ catalog_api_base }}/entries/{{ catalog_entry_name }}"
        method: PUT
        headers:
          Authorization: "Bearer {{ vault_catalog_api_token }}"
        body_format: json
        body:
          tier: "{{ catalog_desired_tier }}"
        status_code:
          - 200
          - 201
          - 204
        validate_certs: true
        timeout: 15
      when: >-
        catalog_current.status == 404 or
        (catalog_current.json.tier | default('')) != catalog_desired_tier
      no_log: true

    - name: Đọc lại entry sau thao tác
      ansible.builtin.uri:
        url: "{{ catalog_api_base }}/entries/{{ catalog_entry_name }}"
        method: GET
        headers:
          Authorization: "Bearer {{ vault_catalog_api_token }}"
        status_code: 200
        return_content: true
        validate_certs: true
        timeout: 15
      register: catalog_verified
      changed_when: false
      no_log: true

    - name: Xác nhận trạng thái nghiệp vụ
      ansible.builtin.assert:
        that:
          - catalog_verified.json.tier | default('') == catalog_desired_tier
        fail_msg: Catalog entry chưa ở trạng thái mong muốn.
~~~

**Đây là API giả định**, không phải endpoint có thể chạy công khai. Domain **example.invalid** được dùng để tránh nhầm với production. Biến **vault_catalog_api_token** phải được cấp bằng Vault hoặc secret manager, không lưu plaintext trong repository.

### Những gì ví dụ giải quyết

- Đọc trạng thái hiện tại trước khi ghi.
- Không gọi PUT khi tier đã đúng; task PUT khi bỏ qua không gây thay đổi.
- Truyền JSON có kiểu dữ liệu rõ.
- Xác minh lại kết quả sau khi API trả thành công.
- Dùng HTTPS và **validate_certs: true**, không in token hoặc body nhạy cảm vào log.
- Chạy trên localhost, do đó môi trường thực thi và quyền network đến API được xác định rõ.

### Những gì ví dụ chưa giải quyết hoàn toàn

- **Check mode:** task **uri** không phải mô hình reconcile tài nguyên đầy đủ với hỗ trợ check mode của một module chuyên dụng. Cần thiết kế riêng phép đọc/dự đoán khi dùng **--check**, không giả định PUT sẽ được mô phỏng hoàn hảo.
- **Race condition:** tài nguyên có thể bị thay đổi giữa GET và PUT; API có ETag/If-Match thì nên cân nhắc optimistic concurrency.
- **Rate limit/retry:** API có thể trả 429, 5xx hoặc timeout; cần chính sách retry giới hạn và phân biệt lỗi có thể retry.
- **Diff:** playbook chưa xuất một bản diff có cấu trúc và đã che các trường nhạy cảm.
- **Bảo mật:** API có thể trả dữ liệu nhạy cảm; **no_log** che đầu ra task Ansible nhưng không giải quyết logging ở mọi tầng.
- **Quy mô:** nếu nhiều role đều viết lại chuỗi GET/PUT/verify, code sẽ khó duy trì và chi phí gọi API có thể lớn.
- **Tính đúng nghiệp vụ:** phải xác nhận PUT thật sự idempotent theo semantics của vendor. Không phải mọi PUT đều không có side effect.

Nếu rủi ro trên xuất hiện lặp lại ở nhiều project, lúc ấy **custom resource module** có thể cung cấp một giao diện tốt hơn.

## 7. Khi nào custom module thực sự đáng đầu tư?

**Custom module** phù hợp khi có một đơn vị thao tác với **trạng thái mong muốn** mà Ansible cần quản lý giống một resource.

Ví dụ từ service catalog:

~~~yaml
- name: Đặt tier cho dịch vụ
  acme.ops.catalog_entry:
    name: example-app
    tier: silver
    state: present
  register: catalog_change
~~~

Đây là **FQCN minh họa cho module chưa tồn tại**. Nó cho thấy hợp đồng mong muốn sau khi đã phát triển, không phải code có thể chạy trước khi collection được cài.

Module thực sự nên chịu trách nhiệm:

1. **Đọc trạng thái hiện tại** và phát hiện resource thiếu/tồn tại.
2. **So sánh** với trạng thái mong muốn theo các quy tắc có cấu trúc.
3. **Dự đoán thay đổi trong check mode** mà không thực hiện thao tác ghi.
4. **Áp dụng thay đổi chỉ khi cần**; hỗ trợ retry hoặc concurrency an toàn.
5. **Xác minh** trạng thái sau khi ghi, hoặc mô tả rõ giới hạn khi API bất đồng bộ.
6. **Trả kết quả** gồm changed, thông tin an toàn để log và lỗi phân loại rõ ràng.
7. **Không rò secret**, có validate TLS, timeout và xử lý lỗi.
8. **Có tests** xác nhận chạy lại không đổi và failed_when/changed_when của bên gọi không cần đoán.

### Các dấu hiệu nên xây module hơn role chứa uri

- API có nhiều thao tác **present/absent/update**, field optional, patch semantics.
- Nhiều playbook đều triển khai cùng quy tắc trạng thái và kiểm tra lỗi.
- Đòi hỏi **idempotence/check mode/diff** thống nhất trên mọi lần gọi.
- Cần xử lý pagination, async polling, ETag, retry/backoff, tính ổn định.
- Kết quả cần chuẩn hóa để những task sau dùng được, không phải phân tích HTTP response thô.
- Người dùng nghiệp vụ nên khai báo **state: present**, không tự viết các bước API thấp.

Không nên tự viết module nếu vấn đề chỉ là **thiếu một option mới** trong module upstream có người bảo trì tích cực. Khi phù hợp, hãy mở issue/PR upstream để tránh duy trì một fork riêng lâu dài.

## 8. Hợp đồng module: đầu vào, trạng thái, lỗi và đầu ra

Trước khi code, viết một **module contract** để người dùng review:

| Nhóm | Hợp đồng đề xuất |
| --- | --- |
| FQCN | **acme.ops.catalog_entry** |
| Resource identity | **name** bắt buộc, không được chứa ký tự gây sai URL/path |
| Desired state | **state: present/absent**, **tier** khi present |
| Endpoint/auth | **api_url**, **api_token**, **validate_certs**, **timeout** |
| Secret | **api_token** có **no_log: true** trong argument spec |
| Idempotence | Resource đã đúng → **changed: false** |
| Check mode | Dự đoán cần tạo/sửa/xóa nhưng không gọi API ghi |
| Diff | Trước/sau ở mức field không nhạy cảm, nếu hỗ trợ |
| Errors | Không tìm thấy, không đủ quyền, sai schema, lỗi mạng, conflict |
| Results | **changed**, id/name, trạng thái an toàn và metadata cần thiết |
| Runtime | Chạy ở localhost/controller nếu dùng Python SDK/API local |
| Tests | Tạo, sửa, xóa, chạy lại, lỗi 403/404/409/429/5xx, check mode |

**Một module không chỉ là wrapper quanh một HTTP request.** Giá trị chính là hợp đồng tài nguyên, semantics ổn định, kiểm soát lỗi và hỗ trợ vận hành của Ansible.

### Phác thảo logic reconcile

Đoạn sau là **pseudocode thiết kế**, không phải module chạy được — các hàm **read_resource**, **apply_resource** và **remove_resource** phải được triển khai, test và kiểm soát API thật:

~~~python
def reconcile(module):
    desired = module.params
    current = read_resource(desired["name"])

    plan = compare_resource(current, desired)
    if not plan.needs_change:
        module.exit_json(changed=False, resource=plan.safe_summary)

    if module.check_mode:
        module.exit_json(
            changed=True,
            resource=plan.safe_summary,
            would_change=plan.safe_diff,
        )

    if desired["state"] == "absent":
        remove_resource(desired["name"])
    else:
        apply_resource(desired)

    verified = read_resource(desired["name"])
    if not matches_desired_state(verified, desired):
        module.fail_json(msg="Post-check did not match desired state")

    module.exit_json(changed=True, resource=safe_summary(verified))
~~~

**Không coi pseudocode là giải pháp hoàn chỉnh.** Trong module thật cần xử lý trường hợp resource đã absent trước khi xóa, lỗi HTTP/auth, callback API bất đồng bộ, timeout, JSON response, conflict và exception. Ngoài ra, khi API trả các trường nhạy cảm, **safe_summary** không được chứa token hoặc secret.

### Sử dụng AnsibleModule đúng trách nhiệm

Với module Python, **AnsibleModule** từ **ansible.module_utils.basic** hỗ trợ khai báo **argument_spec**, kiểm tra tham số, **supports_check_mode**, đọc **module.params** và trả kết quả bằng **exit_json/fail_json**. Ví dụ phần khởi tạo:

~~~python
from ansible.module_utils.basic import AnsibleModule

module = AnsibleModule(
    argument_spec=dict(
        name=dict(type="str", required=True),
        state=dict(type="str", choices=["present", "absent"], default="present"),
        tier=dict(type="str", choices=["bronze", "silver", "gold"]),
        api_url=dict(type="str", required=True),
        api_token=dict(type="str", required=True, no_log=True),
        validate_certs=dict(type="bool", default=True),
        timeout=dict(type="int", default=15),
    ),
    required_if=[("state", "present", ["tier"])],
    supports_check_mode=True,
)
~~~

Đây là **trích đoạn cấu hình argument spec**, chưa có **main()**, client hoặc logic reconcile nên **không phải module hoàn chỉnh để chạy**. Giá trị của nó là cho thấy schema và phân loại dữ liệu nhạy cảm được kiểm soát ngay từ giao diện.

Khi thêm **supports_check_mode=True**, module **phải thật sự không thực hiện ghi trong check mode**. Chỉ gắn cờ mà vẫn gọi API tạo/sửa/xóa là lỗi nghiêm trọng.

## 9. Khi nào nên viết plugin thay vì module?

Plugin mở rộng cơ chế Ansible chứ không phải chỉ là một resource operation.

| Loại plugin | Tình huống nên cân nhắc | Tránh dùng khi |
| --- | --- | --- |
| **Filter** | Chuẩn hóa, validate, chuyển đổi một giá trị Jinja2 | Cần gọi API ghi hay quản lý state |
| **Test** | Kiểm tra một quy tắc điều kiện trong Jinja2 | Chỉ dùng so sánh built-in đơn giản |
| **Lookup** | Đọc metadata/secret từ nguồn controller-side theo hợp đồng rõ | Định dùng lookup gây side effect hoặc lấy dataset lớn mỗi host |
| **Inventory** | Nguồn CMDB/API động cấp host/group/vars | Danh sách host tĩnh nhỏ có thể dùng YAML inventory |
| **Connection** | Giao thức quản trị đích đặc thù chưa được hỗ trợ | SSH/WinRM/network_cli/HTTPAPI sẵn có đã đáp ứng |
| **Callback** | Xuất metrics/events theo schema audit của tổ chức | Chỉ cần stdout/debug bình thường |
| **Action** | Logic controller-side trước/sau module, quản lý local file/transfer hoặc coordination | Task thông thường đã có module hỗ trợ |
| **Strategy** | Lịch trình task giữa hosts có yêu cầu rất đặc thù | **serial**, **forks**, **throttle**, strategy có sẵn đáp ứng |
| **Vars** | Nạp biến theo nguồn/quy tắc riêng với lifecycle phù hợp | Có thể dùng group_vars/host_vars/Vault hoặc lookup sẵn |

**Đừng tự viết connection plugin** chỉ vì cần chuyển từ SSH sang một giao thức đang được hỗ trợ trong **ansible.netcommon** hoặc collection vendor. Connection plugin phải xử lý phiên, auth, transport, lỗi và an toàn, chi phí bảo trì thường lớn.

**Đừng tự viết callback plugin** chỉ để dump toàn bộ biến của mọi host. Nó dễ tạo log lớn và lộ credentials, đặc biệt trong AWX/Controller.

### Phân biệt lookup và filter

- **Lookup:** đi ra một nguồn ngoài hoặc môi trường controller để **lấy dữ liệu**, ví dụ đọc file, truy vấn kho metadata, lấy giá trị được cho phép.
- **Filter:** nhận giá trị đã có và **biến đổi/validate dữ liệu**, ví dụ chuẩn hóa slug hoặc kiểm tra định dạng.

Nhiều filter có thể hoạt động như hàm thuần, dễ test, không gây side effect. Một lookup gọi API có thể tốn mạng, có rate limit, cần cache và phân quyền. Cả hai đều có thể được đánh giá lặp trong Jinja2; vì vậy cần cân nhắc phạm vi và kích thước dữ liệu.

## 10. Ví dụ filter plugin nhỏ nhưng có giá trị tái sử dụng

Giả sử nhiều role cần chuẩn hóa **service identifier** theo hợp đồng:

- Chỉ nhận chuỗi.
- Loại khoảng trắng ở hai đầu và chuyển về chữ thường.
- Sau chuẩn hóa, chỉ cho phép chữ thường ASCII, số, dấu chấm, gạch ngang và gạch dưới.
- Chiều dài 1–63 ký tự.
- Ký tự đầu phải là chữ hoặc số.
- Input không hợp lệ trả lỗi rõ ràng, không âm thầm thay thành tên tài nguyên khác.

Nếu quy tắc này được dùng ở nhiều nơi, một **filter plugin** có unit tests giúp tránh sao chép biểu thức Jinja2 dài.

Cấu trúc collection minh họa:

~~~text
ansible_collections/
└── acme/
    └── ops/
        ├── galaxy.yml
        ├── plugins/
        │   └── filter/
        │       └── normalize_service_id.py
        └── tests/
            └── unit/
                └── plugins/
                    └── filter/
                        └── ...
~~~

**plugins/filter/normalize_service_id.py**:

~~~python
import re
from ansible.errors import AnsibleFilterError


_VALID = re.compile(r"[a-z0-9][a-z0-9._-]{0,62}\Z")


def normalize_service_id(value):
    if not isinstance(value, str):
        raise AnsibleFilterError(
            "normalize_service_id expects a string"
        )

    normalized = value.strip().lower()

    if not _VALID.fullmatch(normalized):
        raise AnsibleFilterError(
            "service id must be 1-63 ASCII letters/digits/._- "
            "and start with a letter or digit"
        )

    return normalized


class FilterModule:
    def filters(self):
        return {
            "normalize_service_id": normalize_service_id,
        }
~~~

Gọi bằng FQCN của collection:

~~~yaml
- name: Kiểm tra định danh dịch vụ
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    service_name: " Example-App "

  tasks:
    - name: Chuẩn hóa tên
      ansible.builtin.set_fact:
        safe_service_id: "{{ service_name | acme.ops.normalize_service_id }}"

    - name: Xác nhận kết quả mong đợi
      ansible.builtin.assert:
        that:
          - safe_service_id == 'example-app'
~~~

**acme.ops** là namespace/collection minh họa; filter chỉ hoạt động sau khi collection được xây/cài vào đường dẫn Ansible có thể tìm thấy. Code không thay đổi host hoặc gọi API, nên không cần tạo module hay đánh dấu **changed** cho một tài nguyên bên ngoài. **set_fact** dùng để giữ biến cho task sau, không có nghĩa filter là một module quản lý state.

### Khi nào filter này cũng không cần thiết?

Nếu một role chỉ dùng **service_name | lower | trim** và không cần validation phức tạp, filter riêng tạo thêm dependency không cần thiết. Khi quy tắc có ảnh hưởng tới tên file, IAM resource hoặc DNS, việc có **một hợp đồng validation dùng chung và unit tests** mới tạo giá trị.

**Chú ý:** **lower()** của Python có thể xử lý Unicode, nhưng regex cuối chỉ chấp nhận ASCII theo yêu cầu của ví dụ. Đây là thiết kế chủ động để không âm thầm đổi một identifier ngoài policy.

## 11. Chọn inventory plugin, lookup hoặc action plugin đúng vấn đề

### Trường hợp inventory động

Giả sử tổ chức lưu máy chủ trong CMDB. Một **inventory plugin** có thể:

- Xác thực vào CMDB theo nguồn secret được cho phép.
- Chỉ lấy hosts thuộc environment/site/tag mong muốn.
- Tạo groups và hostvars theo schema đã định nghĩa.
- Dùng cache/TTL hợp lý, xử lý pagination và rate limit.
- Fail rõ khi API thiếu dữ liệu hoặc credential không hợp lệ.

Trước khi viết plugin, kiểm tra có collection inventory nào hỗ trợ chính CMDB/cloud đó, hoặc dùng **ansible.builtin.constructed** cùng inventory hiện có để xây group theo điều kiện. Nếu nguồn có thể export YAML ổn định trong CI, **inventory tĩnh được sinh có kiểm soát** đôi khi dễ vận hành hơn plugin động chạy mỗi lần.

**Không để inventory plugin tự thay đổi tài nguyên CMDB** trong quá trình liệt kê hosts. Việc khám phá đích phải có semantics đọc, có thể kiểm chứng và không gây hiệu ứng phụ.

### Trường hợp lookup riêng

Một lookup có thể phù hợp khi dự án phải đọc một giá trị cấu hình từ kho metadata nội bộ không có integration chuẩn. Các yêu cầu quan trọng:

- Input rõ kiểu, giới hạn số kết quả và thời gian chờ.
- Không đưa secret vào log hoặc exception.
- Cache có TTL khi được phép và hiểu nguy cơ dữ liệu cũ.
- Không thực hiện thao tác ghi trong lúc render template.
- Biết lookup được đánh giá **ở controller** và có thể lặp theo host/task.

Nếu chỉ đọc một khóa từ file YAML trong project, dùng lookup/filter sẵn có trước khi viết plugin.

### Trường hợp action plugin

**Action plugin** được thực thi ở phía controller và có thể điều phối logic hỗ trợ một action/module, chẳng hạn chuyển file, chuẩn bị dữ liệu hoặc thực hiện thao tác controller-side trước khi gọi module. Đây là mức mở rộng phức tạp: phải hiểu task context, connection, result handling và cơ chế Ansible plugins.

Nếu yêu cầu chỉ là gọi một REST API qua localhost, **module với hosts: localhost** hoặc **ansible.builtin.uri** thường đơn giản và dễ kiểm tra hơn việc tạo action plugin.

## 12. Vị trí thực thi, interpreter và phụ thuộc

Một trong những nguyên nhân custom extension lỗi là đặt code/SDK sai nơi.

~~~mermaid
flowchart LR
    A[Playbook + inventory] --> B[Control node / Execution Environment]
    B --> C[Filter, lookup, inventory, action plugins]
    B --> D{Nơi chạy module}
    D -->|Remote| E[Managed Linux/Windows/network target]
    D -->|Local/delegated| F[Controller hoặc host delegate]
    E --> G[State/OS/API]
    F --> G
~~~

Điểm cần nhớ:

- **Filter/lookup/inventory/action plugins** thường làm việc ở phía controller/Ansible process. Chúng cần Python dependency trong **Execution Environment** hoặc virtual environment của controller.
- **Module Python thông thường** có thể được chuyển sang managed node qua kết nối, nên máy đích cần Python interpreter và dependency phù hợp nếu module chạy từ xa.
- Với **hosts: localhost**, **connection: local** hoặc **delegate_to: localhost**, module API có thể dùng SDK nằm trong EE/control node. Khi cần, kiểm tra **ansible_python_interpreter**.
- Thiết bị mạng qua **network_cli** có mô hình plugin/module riêng; không giả định có Python trên router.
- **module_utils** cho phép chia sẻ code giữa modules trong collection, nhưng không tự đặt dependency vào đúng interpreter; package cần được khai báo/cài tại nơi code thực thi.

### Ma trận dependency nên ghi trước khi phát triển

| Thành phần | Nơi cần có | Ví dụ |
| --- | --- | --- |
| ansible-core và collection | Control node/EE | Module/plugin được phân giải theo FQCN |
| Python library của filter/lookup | Control node/EE | JSON parser/SDK phù hợp |
| Python library của module remote | Managed node | Module chạy qua SSH sử dụng SDK remote |
| Python library của module local API | EE/controller | Module gọi REST/cloud API trên localhost |
| Executable remote | Managed node | CLI mà module/command thực thi |
| SSH credential/secret | Cấp theo phiên chạy và nơi sử dụng | Vault/secret manager/Controller credential |

Bài học về **Execution Environment** đặc biệt liên quan ở đây: một custom plugin hoạt động trên laptop có thể lỗi ở CI nếu image không chứa collection hoặc Python SDK. Pin dependency, build image, kiểm tra import và integration test bằng **chính EE image** sẽ giúp tránh sai khác môi trường.

## 13. Idempotency, check mode và diff: tiêu chí chấp nhận tối thiểu

### Idempotency

Một thao tác quản lý cấu hình nên hội tụ về trạng thái mong muốn:

~~~text
Lần 1: trạng thái hiện tại khác desired -> thay đổi, changed=true
Lần 2: trạng thái hiện tại đã đúng -> không ghi nữa, changed=false
~~~

Không chỉ kiểm tra exit code bằng 0. Một API có thể trả HTTP 200 nhưng không áp dụng trạng thái, hoặc trả 202 vì tác vụ bất đồng bộ. Custom module cần hiểu semantics của tài nguyên và xác minh đủ để báo **changed** đúng.

### Check mode

Khi người dùng chạy:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --check
~~~

Module hỗ trợ check mode phải **không thực hiện thay đổi** nhưng vẫn dự đoán được có cần thay đổi hay không theo dữ liệu có thể đọc. Nếu module không thể dự đoán an toàn, phải mô tả giới hạn và phản ánh đúng vào implementation/docs; không được báo PASS giả.

Đối với module có action ghi, bài test nên cố ý thiết lập trạng thái lệch và xác minh **không có API PUT/DELETE** trong check mode.

### Diff và dữ liệu nhạy cảm

Một số module có thể xuất **diff** trước/sau để hỗ trợ review. Nếu thực hiện, nên:

- Chỉ hiển thị field không nhạy cảm.
- Tránh lộ token, password, private key, raw config.
- Không đưa body chứa secrets vào **module.exit_json**, exception hoặc debug.
- Phân biệt diff dự đoán trong check mode và diff của trạng thái đã áp dụng.

**changed=true** không đồng nghĩa trạng thái đã được hậu kiểm thành công. Với resource có tính bất đồng bộ, cần trạng thái **pending**/polling phù hợp, có timeout và quy tắc FAIL rõ.

## 14. Bảo mật trong custom module và plugin

Phần mở rộng là code được Ansible tải và thực thi với quyền của job tương ứng. Một module/plugin từ nguồn không tin cậy có thể đọc biến, credential hoặc thực hiện mạng/file I/O. Vì vậy, mức độ review phải tương xứng với quyền của runner.

| Rủi ro | Biện pháp |
| --- | --- |
| Thư viện/plugin được tải từ nguồn không tin cậy | Pin collection/version, registry được duyệt, review code và provenance |
| Token bị hiển thị | **no_log** cho argument spec và task; không return raw token |
| TLS bị tắt để “sửa lỗi nhanh” | Xác thực certificate, cấu hình CA đúng |
| Shell injection | Tránh shell, dùng API/library có tham số, validate dữ liệu |
| Ghi nhầm cloud account/cluster | Preflight identity/context/inventory và giới hạn quyền |
| Resource bị xóa ngoài ý muốn | Hợp đồng **state: absent**, owner/scope guard, check mode |
| Dữ liệu ngoài quá lớn | Server-side filter, pagination, timeout, giới hạn input |
| Module kiểm tra secret trong error | Che dữ liệu nhạy cảm trong fail_json/exception |
| Retry tạo side effect trùng | Idempotency key, compare state, handling conflict |
| Code trong collection bị sửa trái phép | Branch protection, review, artifact integrity |

### Chú ý riêng với lookup và filter

Filter nên thiên về **hàm thuần**, không tạo side effect. Một filter gửi request ghi đến API ngay trong Jinja2 có thể chạy lại lúc render và không có cơ chế kiểm soát **changed/check mode** như task Ansible.

Lookup đọc secrets cũng cần giới hạn cache và logging. **no_log** trên task sử dụng secret giúp giảm phát tán kết quả nhưng không thay thế kiểm soát mã lookup, quyền của controller hoặc nơi dữ liệu được lưu.

### Không biến plugin thành đường vòng của cơ chế phê duyệt

Nếu production được bảo vệ bằng AWX/Controller workflow hoặc CI/CD gate, không được tạo action plugin tự gọi API production ở bước lint/syntax-check của PR. Dù playbook không có task deploy, **code plugin có side effect** có thể vi phạm ranh giới tin cậy.

Phần mở rộng cần chịu cùng chính sách kiểm tra provenance, quyền và kết quả như mọi automation có khả năng thay đổi hệ thống.

## 15. Cách tổ chức custom extension trong collection

Khi một custom module/plugin thật sự cần dùng lâu dài, nên đóng gói theo cấu trúc collection có namespace và version:

~~~text
ansible_collections/
└── acme/
    └── ops/
        ├── galaxy.yml
        ├── README.md
        ├── CHANGELOG.md
        ├── plugins/
        │   ├── modules/
        │   │   └── catalog_entry.py
        │   ├── module_utils/
        │   │   └── catalog_client.py
        │   ├── filter/
        │   │   └── normalize_service_id.py
        │   └── inventory/
        │       └── catalog_inventory.py
        ├── roles/
        │   └── catalog_service/
        └── tests/
            ├── unit/
            └── integration/
~~~

**Một ví dụ cấu trúc**, không có nghĩa mọi project phải tạo đủ module/plugin. Chỉ tạo những thành phần được sử dụng; tránh plugin trống hoặc collection có quá nhiều API không được bảo trì.

### Gói phát hành và version

Tệp **galaxy.yml** mô tả metadata collection; nên định nghĩa namespace, name, version, authors, readme, description và license theo schema công cụ sử dụng. Cần:

- Tuân thủ semantic versioning hoặc chính sách version nhất quán được công bố.
- Document rõ tham số bắt buộc, default, secret và response của module.
- Ghi changelog khi thay đổi behavior, đặc biệt **changed**, check mode và return values.
- Có hướng dẫn nâng cấp và tương thích ansible-core/Python/API.
- Giữ tests chạy trên ma trận môi trường thật mà tổ chức hỗ trợ.

Ví dụ lệnh công cụ (chạy từ **thư mục gốc collection** phù hợp):

~~~bash
# Đọc tài liệu của module sau khi collection được cài đúng đường dẫn
ansible-doc -t module acme.ops.catalog_entry

# Đọc tài liệu của filter custom
ansible-doc -t filter acme.ops.normalize_service_id

# Bộ lệnh kiểm thử thường dùng khi môi trường đã chuẩn bị
ansible-test sanity
ansible-test units
ansible-test integration
~~~

Các lệnh **ansible-test** yêu cầu cấu trúc và dependency kiểm thử phù hợp. Lệnh **integration** có thể cần dịch vụ giả, container hoặc lab an toàn. **Không chạy integration test có khả năng tạo/xóa tài nguyên thật trên production**.

### Có nên gửi đóng góp upstream?

Nếu vấn đề là một bug hoặc option còn thiếu ở collection hiện được dùng rộng rãi, cân nhắc gửi issue/PR upstream thay vì copy nguyên một module và sửa trong fork. Điều đó giảm nợ kỹ thuật lâu dài. Tuy nhiên, với API nội bộ không thể công bố, collection nội bộ và quy trình release riêng thường hợp lý hơn.

## 16. Chiến lược kiểm thử phần mở rộng

Một module/plugin tự phát triển cần test ở nhiều cấp, không chỉ chạy thử một task trên laptop.

### Unit tests

- Filter: đúng chuỗi, khoảng trắng, Unicode, số, kiểu sai và giá trị biên.
- Module: compare desired/current với nhiều trạng thái, không gọi API ghi khi không cần.
- HTTP client: lỗi mạng, timeout, 401/403, 404, 409, 429 và 5xx.
- Secrets: token không xuất hiện trong response hoặc exception đã lọc.
- Mapping: field trong JSON được chuyển đúng schema và không thiếu giá trị.

### Sanity checks

**ansible-test sanity** kiểm tra nhiều quy tắc cấu trúc, tài liệu và coding standard mà Ansible mong đợi. Chạy theo bộ phiên bản công cụ phù hợp với collection, ghi lỗi rõ ràng để ngăn merge code chưa sẵn sàng.

### Integration tests

Trong môi trường test có API giả hoặc sandbox:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Resource chưa có, state present | Tạo đúng và changed=true |
| Resource đã đúng | Không ghi, changed=false |
| Resource khác desired | Cập nhật một lần và changed=true |
| Chạy lại sau thành công | changed=false |
| Check mode khi thiếu resource | Dự đoán changed=true, không gọi API ghi |
| State absent với resource đã thiếu | changed=false |
| API trả 403 | fail_json rõ, không lộ token |
| API trả 429 | Retry/backoff giới hạn hoặc FAIL theo hợp đồng |
| API trả 202 async | Chờ/poll đến trạng thái đã định, có timeout |
| Dữ liệu sai schema | Fail trước khi tác động |
| Plugin filter nhận số hoặc input sai | Lỗi validation theo hợp đồng |
| Version API khác | Fail rõ hoặc nhánh compatibility đã được test |

Nếu tài nguyên nhạy cảm, cần canary trên phạm vi nhỏ, có inventory/credentials riêng, backup và rollback. Unit tests PASS **không chứng minh** một custom module an toàn trên mọi phiên bản hạ tầng thật.

### Kiểm thử tính tương thích

Ghi rõ ma trận:

- **ansible-core**, phiên bản collection.
- Python bên controller/EE và Python bên managed node nếu module chạy remote.
- SDK và API server version.
- Linux/Windows/network OS được hỗ trợ.
- Check mode/diff, async và parallelism nếu có.
- Collection dependencies và thứ tự tải plugin.

Không được khẳng định hỗ trợ nền tảng chưa có test/bằng chứng thực.

## 17. Đo hiệu quả trước và sau khi tạo custom extension

Lợi ích của extension nên được chứng minh, không chỉ nhận xét “code gọn hơn”.

Giả sử role cũ có 5 task gọi API và module mới gói chúng thành 1 task. Cần đo:

1. **Số request API thực tế** trong trạng thái no-change, create và update.
2. **Thời gian** của một lượt chạy theo số host/resource tương đương.
3. **Tính đúng của changed/no-change**, đặc biệt khi chạy lại.
4. **Check mode** có dự đoán đúng và không thay đổi thật không?
5. **Độ rõ của lỗi**: timeout/403/404/409/429 có được phân loại đúng không?
6. **Khả năng quan sát**: operator biết resource nào bị thay và vì sao không?
7. **Chi phí bảo trì**: thêm tests/CI/code review có bù được thời gian tiết kiệm ở các project không?

Bảng so sánh minh họa:

| Chỉ số | Dùng modules/role sẵn có | Dùng custom module |
| --- | --- | --- |
| Số dòng playbook | Cần đo | Cần đo |
| Request API / resource | Cần đo | Cần đo |
| Runtime trên 100 resources | Cần đo | Cần đo |
| No-change report chính xác | Cần kiểm tra | Cần kiểm tra |
| Check mode không side effect | Cần kiểm tra | Cần kiểm tra |
| Test coverage | Theo project | Theo collection + project |
| Owner bảo trì | Role owner + upstream | Collection owner |
| Upgrade API/SDK | Theo module hiện có | Tự chịu trách nhiệm |

Một module mới có thể giảm số dòng playbook nhưng làm tăng code Python và maintenance burden. **Tối ưu tổng chi phí vòng đời**, không chỉ tối ưu số dòng YAML.

## 18. Ví dụ lựa chọn trong những tình huống thực tế

### Tình huống A: triển khai cấu hình ứng dụng Linux

**Yêu cầu:** tạo thư mục, render template, kiểm tra config, reload service nếu file thay đổi.

**Lựa chọn:** **ansible.builtin.file + template + handler** trong role. Không cần custom module vì công việc đã được module sẵn có bao phủ và role tái sử dụng quy trình đủ tốt.

### Tình huống B: API nội bộ đơn giản

**Yêu cầu:** đặt một field của một entry, GET/PUT có semantics rõ và ít người dùng.

**Lựa chọn:** dùng **ansible.builtin.uri** cùng preflight, so sánh trạng thái và verify. Chỉ nâng thành module nếu contract trở nên phức tạp hoặc được dùng rộng rãi.

### Tình huống C: API nội bộ quản lý tài nguyên có quan hệ phức tạp

**Yêu cầu:** resource có các trạng thái present/absent, nhiều loại field, tác vụ bất đồng bộ, pagination và concurrency.

**Lựa chọn:** cân nhắc **custom module** kèm **module_utils** cho API client; triển khai check mode, idempotence, lỗi và tests thành một contract dùng chung.

### Tình huống D: chuẩn hóa định danh trên nhiều role

**Yêu cầu:** cùng một quy tắc validation phức tạp, nhiều trường hợp biên.

**Lựa chọn:** **filter plugin** có unit tests, dùng FQCN trong Jinja2. Nếu chỉ lower/trim đơn giản, dùng filter sẵn có.

### Tình huống E: host inventory thay đổi theo CMDB

**Yêu cầu:** xây group từ CMDB theo environment/tag và hostvars, phải kiểm soát TTL/caching.

**Lựa chọn:** trước hết tìm **inventory plugin** sẵn có hoặc cách export inventory có kiểm soát; nếu thiếu hợp đồng truy cập cần thiết, cân nhắc custom inventory plugin.

### Tình huống F: network device dùng giao thức riêng

**Yêu cầu:** thao tác CLI/transport đặc thù không được network_cli/HTTPAPI/NETCONF và vendor collection hỗ trợ.

**Lựa chọn:** đánh giá sâu trước khi viết **connection plugin** hay action/module chuyên biệt. Chi phí xử lý prompt, timeout, authentication, host key, retry và tương thích firmware thường rất cao. Nếu có thể mở rộng vendor collection qua upstream, nên ưu tiên giải pháp đó.

### Tình huống G: CI cần gửi báo cáo audit

**Yêu cầu:** ghi một vài chỉ số sau run.

**Lựa chọn:** dùng callback/notification/logging hiện có nếu đủ. Chỉ tạo **callback plugin** khi thật sự cần schema events hoặc tích hợp logging chuẩn của tổ chức và có ràng buộc bảo vệ secrets.

## 19. Checklist ra quyết định trước khi viết code mới

Dùng checklist trong PR/thiết kế kỹ thuật:

- [ ] Đã tìm **ansible.builtin** và collections phù hợp, xem **ansible-doc** chính xác?
- [ ] Đã xác nhận module/plugin hiện có thiếu **chức năng cốt lõi**, không chỉ chưa biết cách cấu hình?
- [ ] Đã thử phương án **role/playbook/uri/template/filters** trong lab?
- [ ] Nhu cầu là **resource operation** hay là **cơ chế plugin** (filter, lookup, inventory, callback, connection, action)?
- [ ] Có hợp đồng đầu vào, output, lỗi, **changed**, **check mode**, **diff** và secrets?
- [ ] Đã xác định nơi code chạy: **controller/EE**, managed node hay delegate?
- [ ] Dependency và quyền của runtime đã được thống nhất?
- [ ] Module/plugin không thực hiện side effect trong ngữ cảnh không được phép?
- [ ] Có tests cho no-change, update, failure, check mode, credential và timeout?
- [ ] Có kế hoạch tích hợp CI/CD, review, versioning và migration?
- [ ] Có chủ sở hữu chịu trách nhiệm khi API, Python hoặc ansible-core nâng phiên bản?
- [ ] Lợi ích được chứng minh bằng tính đúng/khả năng tái sử dụng/hiệu năng, không chỉ giảm YAML?

Nếu nhiều câu trả lời còn là “chưa biết”, nên hoàn thành đánh giá và prototype nhỏ trước khi đưa custom extension vào production.

## 20. Bài tập thực hành

**Bài 1 — Phân loại công cụ.** Một nhóm cần: tạo file cấu hình, chuẩn hóa identifier, gọi API đọc một secret, lấy danh sách host từ CMDB và kết nối một thiết bị qua giao thức đặc thù. Với từng nhu cầu, hãy chọn **module có sẵn, role, filter, lookup, inventory hoặc connection plugin** và nêu một tiêu chí trước khi quyết định custom.

**Bài 2 — Đánh giá API.** Dựa trên service catalog GET/PUT ở mục 6, hãy viết bảng current/desired/change cho ba tình huống: entry không tồn tại, tier khác, tier đã đúng. Giải thích tại sao chỉ nhận HTTP 200 chưa đủ coi là idempotent.

**Bài 3 — Check mode.** Một custom module có **supports_check_mode=True** nhưng vẫn gọi API PUT trước khi **exit_json**. Phân tích lỗi thiết kế và mô tả thứ tự logic cần sửa.

**Bài 4 — Filter hay module?** Quy tắc đặt service ID gồm chữ ASCII, số, dấu chấm, gạch dưới và gạch ngang, tối đa 63 ký tự. Viết các testcase hợp lệ, không hợp lệ và lý do filter plugin là lựa chọn phù hợp hơn custom module.

**Bài 5 — Lookup performance.** Một lookup nội bộ được gọi trong template của 500 host, mỗi lần tải 2 MB JSON. Đề xuất cách giới hạn nguồn, cache có TTL hoặc tiền xử lý một lần; giải thích vì sao chỉ thêm **| length** không giảm payload ban đầu.

**Bài 6 — Ownership.** Một module nội bộ không có tests, author nghỉ việc, API vendor vừa thay version. Nêu các rủi ro và đề xuất tiêu chí nghiệm thu/duy trì trước khi cho phép production tiếp tục dùng nó.

**Bài 7 — Bảo mật.** Một module có tham số **api_token** và in toàn bộ response khi fail. Hãy chỉ ra rủi ro, cách dùng **no_log** trong argument spec, thông điệp **fail_json** đã lọc và giới hạn quyền API.

**Bài 8 — Upstream hay fork?** Collection vendor đang thiếu một field API, còn logic hiện tại đáp ứng tất cả yêu cầu khác. So sánh gửi PR upstream, dùng tạm uri và fork module; chỉ ra khi nào mỗi phương án hợp lý.

**Bài 9 — Vị trí thực thi.** Một custom module gọi cloud SDK và chạy theo **hosts: app**. SDK chỉ được cài trong EE; job báo ModuleNotFoundError trên managed host. Giải thích nguyên nhân và các cách bố trí module/delegation/SDK an toàn.

**Bài 10 — Kiểm thử module.** Thiết kế bộ test cho resource có **state: present/absent** với dữ liệu ban đầu chưa có, đã đúng, sai, lỗi 403, timeout, 409 conflict và check mode. Xác định expected **changed**, kết quả API và hành vi retry.

**Bài 11 — Quyết định bằng dữ liệu.** Một role hiện có 6 task và 2 request API mỗi resource, còn module custom mới 1 task nhưng 4 request API. Hãy liệt kê những phép đo và tiêu chí bảo mật/khả năng bảo trì cần xem trước khi chọn cách triển khai.

**Bài 12 — Review thiết kế.** Viết một bản proposal ngắn cho custom inventory plugin: nguồn dữ liệu, auth, filter theo environment/site, phân trang, cache TTL, xử lý lỗi, schema hostvars, secret handling, tests, versioning và rollback khi API không hoạt động.

## 21. Nguyên tắc ghi nhớ

- **Tìm module/collection sẵn có trước khi viết code mới.** Kiểm tra khả năng, phiên bản và mức hỗ trợ thực tế, không chỉ tên gọi.
- **Role tái sử dụng quy trình; module quản lý tài nguyên; plugin mở rộng cơ chế của Ansible; collection đóng gói và phát hành chúng.**
- **Đừng viết module chỉ để ghép vài task có sẵn** hoặc filter chỉ để lower/trim một chuỗi.
- **Custom module đáng đầu tư** khi có trạng thái tài nguyên phức tạp, nhu cầu lặp lại và cần hợp đồng thống nhất về idempotency, check mode, diff, lỗi và bảo mật.
- **Chọn plugin đúng loại:** filter cho chuyển đổi dữ liệu, lookup cho nguồn dữ liệu, inventory cho host/group, connection cho transport, callback cho events và action cho logic controller-side.
- **Xác định nơi code thực thi** và cài dependency đúng controller/EE hoặc managed node.
- **Không để phần mở rộng phá ranh giới tin cậy:** tránh secret leakage, TLS bypass, code không được review và side effects không được kiểm soát.
- **Tính đến toàn bộ vòng đời:** tests, CI, documentation, versioning, owner, nâng Python/ansible-core/SDK và khả năng gửi đóng góp upstream.
- **Quyết định dựa trên tính đúng, khả năng vận hành và bằng chứng**, không dựa trên số dòng YAML ít hơn.

Một phần mở rộng Ansible tốt không phải là phần mở rộng phức tạp nhất, mà là phần mở rộng **chỉ được tạo khi nội dung sẵn có không đáp ứng hợp đồng cần thiết**, được đóng gói và kiểm thử rõ ràng, giữ mô hình idempotent và có người bảo trì. Chính khả năng chọn đúng **module, plugin hay role** mới giúp tự động hóa cấu hình hạ tầng bền vững khi số lượng máy, môi trường và hệ thống tích hợp tăng lên.
