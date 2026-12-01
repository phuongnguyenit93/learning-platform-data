# Kết hợp when với loop và xử lý vòng lặp không có phần tử trong Ansible

## 1. Vấn đề thường gặp khi tự động hóa theo danh sách

Trong Ansible, một task có thể phải xử lý nhiều tài khoản, gói phần mềm, service, file cấu hình hoặc máy chủ. Tuy nhiên, **không phải phần tử nào cũng đủ điều kiện để xử lý**. Ví dụ, trong cùng một danh sách ứng dụng chỉ những dịch vụ có `enabled: true` và thuộc môi trường đang triển khai mới được áp dụng cấu hình.

Ngoài ra, danh sách có thể **rỗng**, chưa được khai báo hoặc trả về từ API mà không có bản ghi. Playbook cần phân biệt:

- **Không có phần tử:** không có lần thực thi module nào trong loop.
- **Có phần tử nhưng tất cả bị `when` loại:** Ansible xét điều kiện cho từng phần tử và bỏ qua từng lần thực thi.
- **Có phần tử hợp lệ:** task chạy riêng với các phần tử được chọn.

Trong mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, kỹ thuật này nối liền inventory, playbook, module, biến Jinja2, roles/collections và kiểm tra thay đổi trước khi vận hành nhiều máy. Nó cũng giúp tránh triển khai nhầm đối tượng hoặc vô tình coi việc không có dữ liệu đầu vào là một lần triển khai thành công.

**Mục tiêu học tập:**

1. Hiểu thứ tự Ansible chuẩn bị `loop` và đánh giá `when` trên từng `item`.
2. Dùng `default([])` để xử lý **danh sách tùy chọn chưa được định nghĩa**.
3. Phân biệt danh sách rỗng với tất cả phần tử bị skip, và biết lúc nào phải dùng `assert` để báo lỗi.
4. Xử lý danh sách các dictionary, biến kiểu boolean, vòng lặp trên mapping và kết quả `register.results`.
5. Viết playbook có ví dụ kiểm chứng được mà không cần kết nối máy đích thật.

## 2. Cơ chế kết hợp when với loop

`loop` yêu cầu một **danh sách** và cung cấp từng phần tử thông qua biến mặc định `item`. `when` là biểu thức điều kiện Jinja2; khi đặt cùng `loop`, Ansible **đánh giá `when` riêng cho mỗi phần tử**. Nếu điều kiện đúng, module được gọi cho phần tử đó; nếu sai, phần tử đó bị bỏ qua.

```yaml
---
- name: Minh họa lọc phần tử trong vòng lặp
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: In các số lớn hơn 5
      ansible.builtin.debug:
        msg: "Đang xét số {{ item }}"
      loop: [0, 2, 4, 6, 8, 10]
      when: item > 5
```

Kết quả dự kiến:

| `item` | `item > 5` | Trạng thái |
| ---: | :---: | --- |
| 0 | false | skipped |
| 2 | false | skipped |
| 4 | false | skipped |
| 6 | true | Task `debug` chạy |
| 8 | true | Task `debug` chạy |
| 10 | true | Task `debug` chạy |

**Điểm phân biệt:** `when` không biến toàn bộ danh sách thành một danh sách mới. Nó quyết định **có chạy module cho item hiện tại hay không**. Những item bị skip có thể vẫn được biểu diễn trong kết quả của task nếu bạn dùng `register`.

```mermaid
flowchart TD
    A["Ansible xác định danh sách cho loop"] --> B{"Danh sách có phần tử?"}
    B -->|"Không"| Z["Không có lần gọi module nào<br/>Vòng lặp không có phần tử"]
    B -->|"Có"| C["Lấy item hiện tại"]
    C --> D{"when đúng với item?"}
    D -->|"Không"| E["Đánh dấu lần lặp là skipped"]
    D -->|"Có"| F["Thực thi module cho item"]
    E --> G{"Còn item?"}
    F --> G
    G -->|"Có"| C
    G -->|"Không"| H["Tổng hợp kết quả task"]
```

### Viết biểu thức when, không bọc thêm dấu nội suy

Đúng:

```yaml
when: item > 5
```

Nên tránh:

```yaml
when: "{{ item > 5 }}"
```

`when` vốn là ngữ cảnh đánh giá biểu thức Jinja2, vì vậy **không cần `{{ ... }}`**. Ngược lại, các giá trị cần đưa dữ liệu vào tham số module thường dùng dấu nội suy, ví dụ `msg: "{{ item }}"` hoặc `name: "{{ item.name }}"`.

## 3. Danh sách rỗng: không có item để đánh giá when

Xét task:

```yaml
- name: Hiển thị từng gói trong danh sách
  ansible.builtin.debug:
    msg: "Gói cần xử lý: {{ item }}"
  loop: []
  when: item != 'nginx'
```

Danh sách `[]` không có item; Ansible **không chạy module và cũng không đánh giá `when` cho một item cụ thể nào**. Một số callback có thể hiển thị thông báo task bị skip vì danh sách không có phần tử; dạng log cụ thể phụ thuộc callback và phiên bản.

Không nên diễn giải như sau:

- “Điều kiện `item != 'nginx'` sai” — **sai**, vì không có item nào được kiểm tra.
- “Task đã cấu hình thành công một máy” — **sai**, vì module không được gọi.
- “Playbook chắc chắn phải thất bại khi danh sách rỗng” — **sai**, vì danh sách rỗng thường là đầu vào hợp lệ cho vòng lặp.

Nếu danh sách trống **được chấp nhận** theo yêu cầu vận hành, bỏ qua là đúng. Nếu danh sách trống **là lỗi dữ liệu**, cần một task kiểm tra riêng trước vòng lặp.

### Ba trạng thái dễ bị nhầm

| Dữ liệu đầu vào | Cơ chế | Kết quả diễn giải |
| --- | --- | --- |
| `[]` | Không có item | Không lần gọi module nào |
| `[{'enabled': false}]`, `when: item.enabled` | Có một item, `when` sai | Một phần tử bị skip |
| `[{'enabled': true}]`, `when: item.enabled` | Có một item, `when` đúng | Module chạy một lần |

Số lần module thực sự được gọi **không đồng nghĩa** số phần tử trong danh sách đầu vào.

## 4. Biến danh sách chưa được định nghĩa: default([])

Một sai lầm phổ biến là viết `when` để “bảo vệ” biến loop chưa có:

```yaml
# Dễ lỗi khi optional_packages chưa được định nghĩa
- name: In gói tùy chọn
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ optional_packages }}"
  when: optional_packages is defined
```

Ở đây Ansible vẫn phải chuẩn bị dữ liệu cho `loop`. Nếu `optional_packages` không có giá trị, lỗi có thể xảy ra **trước khi có bất kỳ item nào để đánh giá `when`**. Điều kiện `when: optional_packages is defined` không phải cách thay thế một iterator hợp lệ.

Giải pháp khi danh sách thực sự là **tùy chọn**:

```yaml
- name: Hiển thị từng gói tùy chọn nếu có
  ansible.builtin.debug:
    msg: "Gói: {{ item }}"
  loop: "{{ optional_packages | default([]) }}"
```

`default([])` làm cho biến **chưa được định nghĩa** trở thành danh sách rỗng. Không có phần tử thì Ansible không thực hiện lần lặp nào, thay vì báo lỗi vì biến không tồn tại.

**Chú ý về dữ liệu kiểu `null`:** mặc định, `default([])` thay giá trị *undefined*, **không tự thay giá trị đã được khai báo là `null`/`None`**. Bạn có thể thấy cách viết `default([], true)` để thay cả giá trị falsy, nhưng nó cũng thay `false`, `0` và chuỗi rỗng. Nếu danh sách là đầu vào quan trọng, nên **kiểm tra đúng kiểu** thay vì dùng fallback quá rộng và che lỗi dữ liệu.

### So sánh các trường hợp

| Trạng thái của `optional_packages` | `optional_packages \| default([])` | Hướng xử lý |
| --- | --- | --- |
| Không khai báo | `[]` | Hợp lý khi biến tùy chọn |
| `[]` | `[]` | Không gọi module |
| `['curl', 'git']` | Danh sách hai phần tử | Xét từng item |
| `null` | Vẫn là `null` | Dữ liệu không đúng danh sách; nên chuẩn hóa hoặc báo lỗi |
| `'curl'` | Vẫn là chuỗi | Không coi chuỗi là danh sách phần tử để lặp |
| `false` | Vẫn là boolean | Sai kiểu; không lặng lẽ coi là danh sách rỗng |

Vì vậy, **`default([])` là cơ chế cho “không có biến tùy chọn”, không phải trình kiểm tra schema**. Nếu API hoặc inventory có thể trả `null`, cần quyết định rõ `null` nghĩa là “không chọn gì” hay là dữ liệu không hợp lệ.

## 5. Khi danh sách rỗng là lỗi: kiểm tra trước khi loop

Giả sử danh sách account bắt buộc phải có ít nhất một phần tử trước khi cấp quyền. Bỏ qua một vòng lặp rỗng có thể khiến pipeline báo xanh dù không tài khoản nào được xử lý.

```yaml
---
- name: Xác thực danh sách tài khoản bắt buộc
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    required_accounts:
      - deploy
      - monitor

  tasks:
    - name: Xác nhận danh sách tài khoản hợp lệ và không rỗng
      ansible.builtin.assert:
        that:
          - required_accounts is defined
          - required_accounts is sequence
          - required_accounts is not string
          - required_accounts is not mapping
          - (required_accounts | default([]) | length) > 0
        fail_msg: "required_accounts phải là danh sách không rỗng"

    - name: Hiển thị những tài khoản cần cấp quyền
      ansible.builtin.debug:
        msg: "Tài khoản: {{ item }}"
      loop: "{{ required_accounts }}"
```

`assert` ở đây là **cổng kiểm soát dữ liệu**. Nó không tự tạo user. Các biểu thức `is sequence`, `is not string`, `is not mapping` tránh nhầm chuỗi hoặc dictionary với một danh sách. Trong một schema quan trọng, có thể bổ sung kiểm tra **kiểu từng phần tử**, định dạng tên và quy định không trùng nhau trước khi thực hiện module thật.

Nếu chính sách cho phép danh sách rỗng nhưng bạn vẫn muốn có log giải thích, dùng task độc lập:

```yaml
- name: Thông báo không có gói tùy chọn để xử lý
  ansible.builtin.debug:
    msg: "Danh sách optional_packages đang rỗng; không cần thay đổi"
  when: (optional_packages | default([]) | length) == 0

- name: Liệt kê các gói tùy chọn
  ansible.builtin.debug:
    msg: "Gói: {{ item }}"
  loop: "{{ optional_packages | default([]) }}"
```

Task đầu chạy khi danh sách rỗng, giúp người đọc log phân biệt “có chủ đích không làm gì” với “vòng lặp thất bại”. Nó không thay đổi dữ liệu đầu vào và không làm vòng lặp sau xuất hiện thêm item.

## 6. Ví dụ tự chứa: kết hợp nhiều điều kiện trên từng đối tượng

Ví dụ thực hành dưới đây chỉ dùng `ansible.builtin.debug`, chạy trực tiếp trên control node nên **không cài gói và không đụng tới máy đích**. Tạo `select-services.yml`:

```yaml
---
- name: Lựa chọn các dịch vụ cần triển khai trong production
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    target_environment: production
    candidate_services:
      - name: billing
        enabled: true
        environment: production
        port: 8080
      - name: reports
        enabled: false
        environment: production
        port: 8081
      - name: catalog
        enabled: true
        environment: staging
        port: 8082
      - name: search
        enabled: true
        environment: production
        port: 8083

  tasks:
    - name: Thông báo khi không có dịch vụ ứng viên
      ansible.builtin.debug:
        msg: "Không có dịch vụ để xét"
      when: (candidate_services | default([]) | length) == 0

    - name: In thông tin dịch vụ được chọn cho production
      ansible.builtin.debug:
        msg: "Chọn {{ item.name }} trên cổng {{ item.port }}"
      loop: "{{ candidate_services | default([]) }}"
      loop_control:
        label: "{{ item.name | default('không có tên') }}"
      when:
        - item.enabled | default(false) | bool
        - item.environment | default('') == target_environment
      register: service_selection

    - name: Thống kê số phần tử đủ điều kiện
      ansible.builtin.debug:
        msg: >-
          Số lần debug được thực thi:
          {{ service_selection.results | default([])
             | rejectattr('skipped', 'equalto', true)
             | list | length }}
```

Thực hiện:

```bash
ansible-playbook -i localhost, select-services.yml --syntax-check
ansible-playbook -i localhost, select-services.yml
```

Dấu phẩy trong `-i localhost,` biểu thị inventory dạng danh sách host một dòng; ở ví dụ này play cũng đã đặt `connection: local`. Bài thực hành không cần kết nối SSH đến host khác.

**Từng item được xử lý như sau:**

| Dịch vụ | `enabled` | `environment` | Kết luận |
| --- | :---: | --- | --- |
| `billing` | true | production | Chạy task debug |
| `reports` | false | production | Skip do `enabled` |
| `catalog` | true | staging | Skip do sai môi trường |
| `search` | true | production | Chạy task debug |

`when` có thể là danh sách điều kiện; Ansible áp dụng phép **AND** giữa các điều kiện. Để biểu diễn OR, viết biểu thức như `when: item.role == 'web' or item.role == 'api'` hoặc dùng toán tử `in` trên một danh sách cho phép.

Task cuối cho biết có **hai lần thực thi debug được chọn**. Bộ lọc `rejectattr('skipped', 'equalto', true)` loại những phần tử được đánh dấu skip trong `results`. Trong ví dụ debug đơn giản, các phần tử còn lại đại diện cho lần thực thi đã diễn ra; trong tình huống thực tế còn phải kiểm tra trạng thái **`failed`**, **`changed`** và kết quả nghiệp vụ của module, không mặc định “không skip” nghĩa là thành công.

### Thử biến danh sách thành rỗng

Đổi trong bản sao `select-services.yml`:

```yaml
candidate_services: []
```

Khi đó:

1. Task thông báo rỗng được chạy.
2. Task có `loop` không gọi `debug` cho dịch vụ nào.
3. Task thống kê hiển thị số lần được chọn là **0** vì `results` rỗng.

Nếu **xóa hẳn** khóa `candidate_services`, hai task có fallback `default([])` vẫn xử lý tương tự. Nếu đặt `candidate_services: null` thì đây là đầu vào **khác** và cần chuẩn hóa/kiểm tra kiểu; ví dụ này không cố biến `null` thành danh sách.

## 7. when kiểm tra từng item, không kiểm tra toàn bộ danh sách một lần

Xét:

```yaml
- name: In gói đang được bật
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ packages | default([]) }}"
  when: item.enabled | default(false) | bool
```

Ở đây `item.enabled` thay đổi theo từng phần tử. Nếu `packages` gồm 100 dictionary, Ansible có thể đánh giá điều kiện 100 lần, thực thi module cho các item đúng và ghi skipped cho item sai.

Nếu yêu cầu là **chặn cả task** khi môi trường không được phép, đặt một điều kiện độc lập với item:

```yaml
- name: In các gói chỉ khi đang ở môi trường thử nghiệm
  ansible.builtin.debug:
    msg: "Gói: {{ item }}"
  loop: "{{ packages | default([]) }}"
  when: target_environment == 'staging'
```

Vì điều kiện không phụ thuộc `item`, nó cho cùng kết quả đối với tất cả phần tử. Tuy nhiên, Ansible vẫn chuẩn bị vòng lặp và kiểm tra điều kiện theo từng item; nó không phải một “bộ điều khiển vòng lặp” chạy trước rồi hủy việc đọc biến. Với danh sách lớn và điều kiện tổng thể có thể tắt toàn bộ nhóm công việc, cân nhắc cấu trúc task/`include_tasks` phù hợp.

### Phối hợp cả điều kiện toàn cục và theo item

```yaml
when:
  - deployment_enabled | default(false) | bool
  - item.enabled | default(false) | bool
  - item.environment | default('') == target_environment
```

Ba điều kiện kết hợp bằng AND: phải cho phép triển khai, item được bật và item đúng môi trường. Mặc dù `default(false)` giúp an toàn khi một field thiếu, dữ liệu metadata sai schema vẫn nên được báo lỗi nếu đó là điều kiện an toàn quan trọng.

## 8. Khi nào tiền lọc danh sách, khi nào dùng when?

Một cách khác để giảm số item bị skipped là **lọc danh sách trước khi loop**, rồi đưa danh sách đã lọc trực tiếp cho module:

```yaml
- name: In các dịch vụ đã bật sau khi lọc trước
  ansible.builtin.debug:
    msg: "Dịch vụ: {{ item.name }}"
  loop: >-
    {{ candidate_services | default([])
       | selectattr('enabled', 'equalto', true)
       | list }}
  loop_control:
    label: "{{ item.name }}"
```

Với dữ liệu `enabled` là boolean thật và cấu trúc đồng nhất, task chỉ nhận các item có `enabled: true`. Nếu không có phần tử nào phù hợp, **vòng lặp kết quả cũng rỗng**.

| Lựa chọn | Ưu điểm | Điểm cần lưu ý |
| --- | --- | --- |
| `loop: danh_sách` và `when: item.enabled` | Rõ ràng lý do từng item được bỏ qua; dễ debug trong giai đoạn học | Có thể tạo nhiều dòng skipped trong log |
| `loop: danh_sách \| selectattr(...) \| list` | Đầu vào chỉ còn phần tử cần thực thi, log gọn hơn | Không còn thấy những item bị lọc ở mức task; cần kiểm tra việc lọc riêng |
| Nhóm task trong `include_tasks` | Áp dụng nhiều bước cho một phần tử, tách quy trình | Cần file task riêng; phân biệt logic include động với import tĩnh |

Không mặc định `selectattr('enabled', 'equalto', true)` có cùng hành vi với `item.enabled | bool` nếu dữ liệu nguồn chứa chuỗi `"true"`, số hoặc giá trị thiếu. Hãy **chuẩn hóa kiểu dữ liệu** và điều kiện cho đúng với schema trước khi thay đổi cách lọc.

## 9. Vòng lặp trên dictionary hoặc mapping rỗng

`loop` phù hợp với **list**. Với một mapping, cần chuyển thành danh sách các cặp key/value. Ansible hỗ trợ `dict2items` hoặc `query('dict', ...)`.

Ví dụ:

```yaml
---
- name: Duyệt cổng dịch vụ khai báo theo tên
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    service_ports:
      web: 8080
      metrics: 9090
      legacy: 0

  tasks:
    - name: In các dịch vụ có cổng hợp lệ
      ansible.builtin.debug:
        msg: "{{ item.key }}: {{ item.value }}"
      loop: "{{ query('dict', service_ports | default({})) }}"
      when: (item.value | int) > 0
```

`query('dict', ...)` cung cấp danh sách phần tử có `item.key` và `item.value`. Với `service_ports: {}` hoặc biến không được khai báo, `default({})` cho mapping rỗng và `query('dict', ...)` tạo một danh sách rỗng.

Phương án tương đương dùng filter:

```yaml
loop: "{{ service_ports | default({}) | dict2items }}"
```

Trong trường hợp này, `legacy: 0` có mặt trong danh sách nhưng bị skip bởi `when`; nếu mapping hoàn toàn rỗng thì không có lần lặp nào. Đây là hai tình huống khác nhau dù số lần gọi module bằng nhau.

## 10. Register: kết quả của loop rỗng và các item bị skip

Nếu task sử dụng `register` với `loop`, biến được đăng ký thông thường chứa một trường **`results`** là danh sách các kết quả riêng của mỗi item. Các cờ `changed`, `failed`, `skipped` bên ngoài mô tả trạng thái tổng thể của task. Theo tài liệu Ansible, `changed` hoặc `failed` tổng thể có thể là true khi ít nhất một item thay đổi/thất bại; `skipped` tổng thể true khi mọi item đều skip.

Ví dụ:

```yaml
- name: Đọc thông tin mỗi dịch vụ được bật
  ansible.builtin.debug:
    msg: "Dịch vụ {{ item.name }} được xét"
  loop: "{{ candidate_services | default([]) }}"
  when: item.enabled | default(false) | bool
  register: loop_report

- name: Hiển thị thông tin từng item
  ansible.builtin.debug:
    msg: >-
      item={{ item.item.name | default('không tên') }};
      skipped={{ item.skipped | default(false) }}
  loop: "{{ loop_report.results | default([]) }}"
  loop_control:
    label: "{{ item.item.name | default('không tên') }}"
```

Trong task thứ hai, `item` là **một kết quả** của task loop trước, nên `item.item` là **đối tượng nguồn** của lần lặp trước đó. Đừng dùng `loop_report.stdout` hoặc `loop_report.item` như một task không có loop.

Khi đầu vào `candidate_services` rỗng, `loop_report.results` thường là danh sách rỗng; đoạn `loop: "{{ loop_report.results | default([]) }}"` sẽ không gọi `debug` lần nào. Cần tách hai trường hợp:

```yaml
- name: Báo danh sách dịch vụ đầu vào không có phần tử
  ansible.builtin.debug:
    msg: "Không có dịch vụ nào trong danh sách"
  when: (candidate_services | default([]) | length) == 0

- name: Báo danh sách có dữ liệu nhưng không item nào đủ điều kiện
  ansible.builtin.debug:
    msg: "Có dịch vụ ứng viên, nhưng không dịch vụ nào được chọn"
  when:
    - (candidate_services | default([]) | length) > 0
    - >-
      (loop_report.results | default([])
       | rejectattr('skipped', 'equalto', true)
       | list | length) == 0
```

**Không dùng riêng `loop_report is skipped` để kết luận danh sách nguồn rỗng**: một vòng lặp có các item nhưng tất cả đều bị `when` skip cũng có thể có trạng thái skipped ở cấp tổng thể. Muốn biết **không có dữ liệu đầu vào**, hãy kiểm tra `length` của nguồn; muốn biết **không item nào đủ điều kiện**, kiểm tra kết quả sau khi lọc skip.

### Những giới hạn quan trọng khi đọc kết quả

- Một phần tử bị skip có thể **không có** trường `rc`, `stdout` hoặc dữ liệu trả về đặc thù của module; chỉ đọc khi đã kiểm tra.
- Một item lỗi có thể khiến task tổng thể failed và host không tiếp tục chạy task sau; nếu phải xử lý lỗi, dùng `block/rescue` hoặc chiến lược lỗi đã được đánh giá.
- Một task có `loop` nhưng chưa được chạy do lọc tags hoặc không nằm trong phạm vi thực thi có thể chưa tạo biến `loop_report`; cần thêm `is defined` khi thật sự có nhánh này.
- `register` không phải nơi lưu kết quả lâu dài giữa các lần chạy playbook.

## 11. Loop control, tên item và an toàn log

Khi item là dictionary lớn, output mặc định có thể in rất nhiều dữ liệu. Dùng `loop_control.label` để hiển thị phần có ý nghĩa nhất:

```yaml
- name: Kiểm tra service được bật
  ansible.builtin.debug:
    msg: "Đang xét {{ svc.name }}"
  loop: "{{ candidate_services | default([]) }}"
  loop_control:
    loop_var: svc
    label: "{{ svc.name | default('không tên') }}"
  when: svc.enabled | default(false) | bool
```

`loop_control.loop_var: svc` đổi tên biến lặp từ `item` thành `svc`, hữu ích khi gọi các file task con hoặc tránh nhầm biến trong nhiều cấp lặp. **Khi đã đổi loop_var, phải dùng `svc` nhất quán** ở module, `label` và `when`.

`label` chỉ giảm thông tin hiển thị trong log vòng lặp, **không che dữ liệu bí mật**. Nếu danh sách chứa token hoặc mật khẩu, không chèn chúng vào `name`, `msg` hoặc `label`. Dùng Vault/secret store cùng `no_log: true` khi task xử lý secret và kiểm soát quyền đọc log.

### Tránh lỗi khi item thiếu field

Với dữ liệu tùy chọn:

```yaml
when:
  - item.enabled | default(false) | bool
  - item.name is defined
```

Khi dữ liệu là đối tượng phức tạp, các kiểm tra này giúp tránh tham chiếu field thiếu. Nhưng nếu `name` là trường bắt buộc cho nhiệm vụ an ninh hoặc cấp quyền, việc im lặng skip một item có thể là **lỗi vận hành**. Khi đó phải kiểm tra tính đầy đủ của input bằng `assert` hoặc một bước xác thực riêng trước khi gọi module.

## 12. Lưu ý khi có nhiều host và khi điều kiện dùng facts

`when` được đánh giá theo **host hiện tại** và theo **item hiện tại**. Một host có thể cho phép triển khai item `billing` trong khi host khác bỏ qua nó vì biến của host khác nhau. Nếu input đến từ `host_vars`/`group_vars` hoặc facts thì kết quả phải được kiểm tra theo từng host.

Ví dụ gói chỉ cài trên Debian:

```yaml
- name: Bảo đảm các gói được khai báo cho Debian đã cài đặt
  ansible.builtin.package:
    name: "{{ item }}"
    state: present
  loop: "{{ debian_packages | default([]) }}"
  when: ansible_facts['os_family'] == 'Debian'
```

Ví dụ này cần facts chứa `os_family` được thu thập hoặc cung cấp trước đó. Nếu đặt `gather_facts: false` mà không có facts tương ứng, điều kiện có thể thất bại vì biến thiếu. Có thể bảo vệ bằng `ansible_facts.get('os_family', '') == 'Debian'` khi `ansible_facts` tồn tại hoặc dùng kiểm tra rõ ràng; tuy nhiên với chính sách triển khai dựa trên hệ điều hành, **thiếu facts nên được xác minh và xử lý**, không nên tự coi đó là một hệ điều hành khác.

Nhớ rằng `loop: []` vẫn không có item để chạy, ngay cả khi điều kiện host đúng. Ngược lại, nếu có 20 item và điều kiện host sai, có thể xuất hiện 20 kết quả skipped tương ứng với việc đánh giá từng item.

## 13. Khi cần chạy nhiều task cho mỗi item

Một task trong `loop` gọi **một module/action** cho mỗi item. Không gắn trực tiếp `loop` lên `block` như thể block là một action có thể lặp; nếu cần nhiều bước cho từng dịch vụ, một thiết kế thường gặp là dùng `ansible.builtin.include_tasks` động.

Ví dụ cấu trúc (**cần tạo file nhiệm vụ tương ứng nếu thực hành**):

```yaml
- name: Nạp chuỗi tác vụ cho mỗi ứng dụng được bật
  ansible.builtin.include_tasks: tasks/configure-one-service.yml
  loop: "{{ candidate_services | default([]) }}"
  loop_control:
    loop_var: service_item
    label: "{{ service_item.name | default('không tên') }}"
  when: service_item.enabled | default(false) | bool
```

Khi danh sách trống, không có lần include nào. Khi một item bị skip, file task không được nạp cho item đó. File `tasks/configure-one-service.yml` có thể tham chiếu `service_item` ở nhiều task bên trong. Phân biệt với `import_tasks`, vì import là tái sử dụng tĩnh và có quy tắc áp dụng điều kiện khác.

Đây chỉ là minh họa cú pháp include, **không phải một ví dụ chạy độc lập** vì file con chưa được cung cấp. Ví dụ tự chứa ở phần 6 không cần file ngoài.

## 14. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `'optional_packages' is undefined` dù có `when: optional_packages is defined` | `loop` vẫn cần iterator hợp lệ trước khi xét `item` | Dùng `loop: "{{ optional_packages \| default([]) }}"` |
| `Invalid data passed to 'loop'` | Input là string, mapping, `null` hoặc kiểu khác danh sách | Xác thực schema; dùng `dict2items` cho mapping |
| `'item' is undefined` | Đặt điều kiện dùng `item` ở task không có loop hoặc đã đổi tên `loop_var` | Đặt `when` cùng task có loop và dùng đúng tên biến |
| Task không thực hiện gì nhưng play vẫn xanh | Danh sách rỗng được coi là hợp lệ mặc định | Thêm `assert` nếu ít nhất một item là bắt buộc |
| Có item nhưng tất cả hiển thị skipped | `when` sai đối với từng item, hoặc giá trị là chuỗi/kiểu không mong muốn | Kiểm tra metadata và kiểu boolean; xem `debug` có kiểm soát |
| Lệnh xử lý số chạy sai | So sánh string với number hoặc filter đặt sai | Dùng `\| int` trên giá trị thích hợp |
| `result.stdout`/`rc` không tồn tại | Item bị skip hoặc module không trả field đó | Đọc `results` theo từng item và kiểm tra field trước |
| Kết quả `register` bị hiểu là không có dữ liệu | Nhầm vòng lặp trống với mọi item bị skip | So sánh `length` danh sách nguồn và `results` |
| Log có nhiều skipped làm khó theo dõi | Nhiều item bị loại ở `when` | Cân nhắc `selectattr` lọc trước nếu schema rõ và cần log gọn |
| Secret xuất hiện trong item/label | In nguyên dictionary chứa mật khẩu | Dùng `no_log` và label không chứa dữ liệu nhạy cảm |
| Kiểm tra bằng `--check` nhưng không phát hiện lỗi | Một số module không chạy hoặc không mô phỏng đủ | Đọc mức hỗ trợ check mode; xác minh ở môi trường thử nghiệm |

### Quy trình debug theo từng lớp

1. **Input:** biến danh sách có tồn tại, đúng kiểu và có phần tử không?
2. **Iterator:** `loop` nhận đúng list hay chưa, hay cần `default([])`/`dict2items`?
3. **Điều kiện:** `when` đọc đúng field/kiểu của `item` và biến theo host không?
4. **Thực thi:** module thực sự chạy bao nhiêu lần và trên host nào?
5. **Kết quả:** `register.results` có bao nhiêu item, item nào skipped/failed/changed?
6. **Nghiệp vụ:** số mục được xử lý bằng 0 là trường hợp được phép hay phải báo lỗi?

Kiểm tra theo trình tự này giúp tránh sửa biểu thức Jinja2 khi lỗi thực tế là dữ liệu nguồn không tồn tại hoặc đang dùng sai inventory.

## 15. Kiểm tra phạm vi và thay đổi trước khi vận hành

Với playbook `select-services.yml` tự chứa ở phần 6:

```bash
# Không chạy module: kiểm tra cấu trúc playbook
ansible-playbook -i localhost, select-services.yml --syntax-check

# Không chạy module: kiểm tra tập host được chọn
ansible-playbook -i localhost, select-services.yml --list-hosts

# Chạy ví dụ an toàn trên localhost (chỉ dùng module debug)
ansible-playbook -i localhost, select-services.yml
```

Với playbook triển khai thật, trước tiên xác minh host pattern và tổng số phần tử sẽ tác động, sau đó dùng `--check --diff` ở những module có hỗ trợ. Kiểm tra `--check` không bảo đảm mọi điều kiện chạy giống hệt chế độ thực, nhất là khi task trước lẽ ra tạo file, facts hoặc kết quả để task sau sử dụng.

Khi nhiều host nhận danh sách khác nhau, hãy xác nhận số lượng item và số lượng item **đủ điều kiện** theo từng host. Một loop rỗng có thể là trạng thái bình thường trên nhóm staging, nhưng là lỗi nghiêm trọng nếu production bắt buộc phải có target. Không đặt cùng một fallback rỗng cho cả hai tình huống mà không có quyết định chính sách.

## 16. Bài tập thực hành

1. **when theo item:** thay `loop` trong ví dụ số bằng `[1, 5, 6, 9]`; dự đoán số task `debug` chạy và item nào bị skip.
2. **Danh sách rỗng:** đặt `loop: []` và thêm một task `debug` trước đó để thông báo rõ không có mục cần xử lý.
3. **Biến undefined:** dùng `loop: "{{ optional_packages }}"` khi biến không tồn tại, giải thích lỗi; sửa thành `default([])` rồi kiểm chứng.
4. **Danh sách bắt buộc:** dùng `assert` để bảo đảm `required_accounts` có ít nhất một mục trước khi chạy loop; kiểm chứng play dừng đúng khi danh sách rỗng.
5. **Dictionary và điều kiện:** cho mapping `service_ports` gồm một dịch vụ có cổng bằng 0; dùng `query('dict', ...)` và `when` để bỏ qua dịch vụ đó.
6. **Tất cả item skipped:** đổi `enabled: false` cho mọi dịch vụ của bản sao ví dụ phần 6. Giải thích khác biệt giữa danh sách nguồn không rỗng và số item được xử lý bằng 0.
7. **Kiểm tra results:** in `service_selection.results` (chỉ trong môi trường thực hành), rồi dùng `rejectattr('skipped', 'equalto', true)` để đếm những item không bị skip.
8. **An toàn đầu vào:** thử đặt `candidate_services: null` và `candidate_services: "billing"` trong bản sao; nêu lý do không nên âm thầm biến các giá trị này thành list hợp lệ.

**Tiêu chí hoàn thành:** bạn viết được một task kết hợp `loop` với `when` mà điều kiện thay đổi theo từng item; xử lý được danh sách tùy chọn không có biến, phân biệt no-op có chủ đích với thiếu dữ liệu bắt buộc, và đọc đúng kết quả `register.results` khi có item bị bỏ qua.

## Tài liệu tham khảo chính thức

- [Ansible — Conditionals: Using conditionals in loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): `when` được đánh giá riêng trên từng item, `default([])` cho danh sách undefined và `query('dict', ...)` cho mapping.
- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): input dạng list, `query`, `loop_control`, `register.results` và trạng thái skipped.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): biến theo host và truy cập giá trị từ nguồn inventory/playbook.
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): kiểm tra tiền điều kiện và báo lỗi có chủ đích.
- [Ansible — Reusing playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): cách phân biệt include động với import tĩnh khi tách nhiều task.
- [Ansible — Check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn mô phỏng trước khi áp dụng cấu hình.
