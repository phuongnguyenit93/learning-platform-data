# Sử dụng loop_control, loop_var và nhãn hiển thị

## Mục tiêu bài học

Trong Ansible, `loop` giúp thực hiện cùng một tác vụ với nhiều phần tử: tạo nhiều tài khoản, kiểm tra nhiều dịch vụ, xử lý danh sách cổng hoặc sinh file cấu hình cho từng ứng dụng. Khi một phần tử là dictionary lớn, đầu ra mặc định có thể dài và khó đọc. Khi có vòng lặp lồng nhau hoặc task được tái sử dụng, tên biến mặc định `item` lại dễ gây xung đột.

`loop_control` cho phép **điều chỉnh cách Ansible quản lý và hiển thị từng lượt lặp**. Bài này tập trung vào hai tính năng cốt lõi: `loop_control.loop_var` để đặt tên rõ ràng cho phần tử hiện tại và `loop_control.label` để rút gọn nhãn trong output. Bạn cũng sẽ học `index_var`, `extended`, `pause` và cách sử dụng chúng cùng `when`, `register`, `include_tasks` trong quá trình tự động hóa cấu hình nhiều máy.

Sau bài học, bạn có thể:

- Giải thích vai trò của `loop`, `item` và `loop_control`, phân biệt giới hạn của chúng với tính song song giữa các host.
- Đặt `label` phù hợp để dễ tìm host, service hoặc tài nguyên gây lỗi trong log.
- Đổi `item` thành tên có nghĩa bằng `loop_var` và tránh va chạm trong vòng lặp lồng nhau.
- Lấy chỉ số lần lặp bằng `index_var` và metadata qua `extended: true`.
- Kết hợp vòng lặp với `when`, `register`, `assert` và các tác vụ cấu hình có kiểm soát.

## 1. Cơ chế mặc định của loop và lý do cần loop_control

Ví dụ inventory của nhóm web chứa một danh sách dịch vụ. Một task Ansible có thể dùng `loop`:

```yaml
---
- name: Thử loop cơ bản trên controller
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    services:
      - name: api
        port: 8080
        enabled: true
      - name: worker
        port: 9090
        enabled: false

  tasks:
    - name: In cấu hình từng dịch vụ
      ansible.builtin.debug:
        msg: "Service {{ item.name }} uses port {{ item.port }}"
      loop: "{{ services }}"
```

Khi task chạy, Ansible lần lượt gán các phần tử vào biến **mặc định `item`**:

```text
Lần 1: item = {name: api, port: 8080, enabled: true}
Lần 2: item = {name: worker, port: 9090, enabled: false}
```

Nếu danh sách có hàng chục thuộc tính, output có thể in nhãn `item={...}` rất dài cho mỗi lượt. Trong code được tái sử dụng, `item` cũng không cho người đọc biết đó là một dịch vụ, một host hay một cổng.

`loop_control` được đặt **cùng cấp với `loop` trong task**, không phải bên trong tham số module:

```yaml
- name: In tên dịch vụ với nhãn ngắn
  ansible.builtin.debug:
    msg: "Port {{ item.port }}"
  loop: "{{ services }}"
  loop_control:
    label: "{{ item.name }}"
```

Bây giờ nhãn lượt lặp được hiển thị ngắn như `(item=api)` hoặc `(item=worker)`, còn module vẫn nhận **toàn bộ dictionary `item`**.

Các tùy chọn đáng chú ý:

| Tùy chọn | Tác dụng | Ví dụ |
| --- | --- | --- |
| `loop_var` | Đổi tên biến giữ phần tử hiện tại | `loop_var: service` |
| `label` | Chọn nội dung nhãn hiển thị cho mỗi lượt | `label: "{{ service.name }}"` |
| `index_var` | Đặt tên biến chỉ số lượt lặp, bắt đầu từ 0 | `index_var: service_idx` |
| `extended` | Bật metadata về vòng lặp qua `ansible_loop` | `extended: true` |
| `extended_allitems` | Kiểm soát việc giữ toàn bộ danh sách trong metadata | `extended_allitems: false` |
| `pause` | Tạm dừng giữa các lượt lặp trong task | `pause: 1` |

`loop_control` **không thay đổi danh sách host** mà playbook đang chọn, và `label` không biến đổi dữ liệu thực tế. Khi vận hành nhiều máy, phạm vi host vẫn do inventory, `hosts:` và `--limit` quyết định.

## 2. Rút gọn log bằng loop_control.label

Giả sử dữ liệu thực tế có thêm metadata phục vụ triển khai:

```yaml
services:
  - name: api
    port: 8080
    enabled: true
    owner: platform
    tags: [staging, internal]
    health_path: /health
  - name: frontend
    port: 8081
    enabled: true
    owner: web
    tags: [staging, public]
    health_path: /
```

Nếu task dùng `loop: "{{ services }}"` mà không chỉ định nhãn, output thường kèm biểu diễn của phần tử dictionary, khiến log dài và khó quét khi có hàng trăm dịch vụ.

Dùng `label` để chỉ hiển thị trường định danh dễ nhận ra:

```yaml
- name: Xác minh dữ liệu của từng dịch vụ
  ansible.builtin.assert:
    that:
      - item.name | length > 0
      - item.port | int >= 1
      - item.port | int <= 65535
  loop: "{{ services }}"
  loop_control:
    label: "{{ item.name }}"
```

Lúc này, nếu một bản ghi có `port` không hợp lệ, nhãn cho biết **dịch vụ nào** bị lỗi. Đây là lợi ích quan trọng khi kiểm tra dữ liệu trước khi chạy `template`, `service` hoặc `package`.

### Nhãn nên chứa thông tin nào?

Với dữ liệu theo môi trường, tên có thể trùng nhau. Nhãn có thể kết hợp hai giá trị:

```yaml
loop_control:
  label: "{{ item.name }}:{{ item.port }}"
```

Trong playbook quản lý nhiều máy, Ansible đã kèm **tên inventory host** trong phần output; nhãn nên chỉ rõ tài nguyên **bên trong host** (tên dịch vụ, user hoặc file). Không cần nhét toàn bộ dictionary vào nhãn.

Nhãn được đánh giá trong ngữ cảnh lượt lặp. Nếu `item.name` không tồn tại, chính biểu thức nhãn có thể làm task thất bại. Do đó hãy bảo đảm schema đầu vào hoặc dùng mặc định chỉ khi nghiệp vụ cho phép:

```yaml
loop_control:
  label: "{{ item.name | default('unnamed-service') }}"
```

**Bảo mật:** `loop_control.label` chỉ thay đổi cách hiển thị nhãn vòng lặp; nó **không che giấu** giá trị nhạy cảm trong tham số, kết quả module, output ở mức verbose hoặc biến `register`. Khi task xử lý bí mật, dùng Ansible Vault/secret manager và cân nhắc `no_log: true` phù hợp, thay vì coi nhãn ngắn là cơ chế ẩn secret.

## 3. Đổi tên biến bằng loop_control.loop_var

Theo mặc định, phần tử hiện tại tên là `item`. Trong task đơn giản điều đó đủ dùng, nhưng đoạn mã dài có thể dễ đọc hơn nếu gọi rõ `service` hoặc `user_account`.

```yaml
- name: In thông tin dịch vụ
  ansible.builtin.debug:
    msg: "Service={{ service.name }}, port={{ service.port }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
```

Có hai điểm phải thay đổi cùng nhau:

1. `loop_var: service` bảo Ansible tạo biến phần tử mang tên **`service`** thay cho `item` trong ngữ cảnh task này.
2. Các biểu thức trong module và `label` phải tham chiếu `service.name`, `service.port`. Không tiếp tục dùng `item.name` chỉ vì quen tay.

**Sai thường gặp:**

```yaml
- name: Ví dụ SAI - gọi item dù đã đặt loop_var
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
```

Khi không có biến `item` nào khác trong ngữ cảnh, task có thể báo `'item' is undefined`. Nếu trùng với một `item` từ vòng ngoài, tác vụ còn có nguy cơ đọc **nhầm phần tử**. Cách sửa đúng là dùng `{{ service.name }}`.

Chọn tên biến thể hiện đúng dữ liệu:

| Danh sách đang lặp | `loop_var` nên đặt | Cách tham chiếu |
| --- | --- | --- |
| `services` | `service` | `service.name` |
| `users` | `user_account` | `user_account.username` |
| `paths` | `target_path` | `target_path` |
| `firewall_rules` | `firewall_rule` | `firewall_rule.port` |
| `instances` | `instance` | `instance.id` |

Ansible thường phát hiện và báo lỗi khi tên loop variable bị đụng với biến đã được dùng trong vòng lặp lồng nhau; đổi tên biến riêng cho mỗi tầng là cách phòng tránh. `loop_var` không tạo biến tồn tại vĩnh viễn ngoài ngữ cảnh vòng lặp đó.

## 4. Lấy số thứ tự với index_var

Khi cần ghi số thứ tự, tạo tên file thử nghiệm hoặc theo dõi lượt lặp, sử dụng `index_var`. Giá trị bắt đầu từ **0**:

```yaml
- name: In số thứ tự của từng dịch vụ
  ansible.builtin.debug:
    msg: "Index={{ service_idx }}, display={{ service_idx + 1 }}, name={{ service.name }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    index_var: service_idx
    label: "{{ service_idx + 1 }}. {{ service.name }}"
```

Nếu có hai dịch vụ `api` và `frontend`:

| Lượt | `service_idx` | Số thứ tự hiển thị | `service.name` |
| --- | ---: | ---: | --- |
| Đầu tiên | 0 | 1 | `api` |
| Thứ hai | 1 | 2 | `frontend` |

Nếu dùng chỉ số để truy cập một list khác, nhớ rằng index bắt đầu từ 0. Nếu dùng làm số thứ tự cho người đọc, cộng 1 là lựa chọn trực quan.

Khi kết hợp `loop_var` và `index_var`, tên của hai biến phải **khác nhau**, không chọn tên có thể đè lên biến cấu hình hiện có.

### Kiểm soát ý nghĩa của chỉ số

Nếu bạn lọc danh sách trước khi loop:

```yaml
loop: "{{ services | selectattr('enabled', 'equalto', true) | list }}"
loop_control:
  loop_var: service
  index_var: service_idx
  label: "{{ service.name }}"
```

Thì `service_idx` mô tả vị trí **trong danh sách đã lọc**, không phải vị trí ban đầu trong `services`. Khi cần đối chiếu với hệ thống ngoài, dùng ID ổn định của tài nguyên thay vì dựa vào index dễ thay đổi.

## 5. Metadata của vòng lặp: extended và ansible_loop

`loop_control.extended: true` cung cấp thêm metadata trong biến `ansible_loop`. Đây là cách hữu ích để biết phần tử đầu/cuối hoặc tổng số phần tử mà không tự tính tay.

```yaml
- name: Xem trạng thái vòng lặp mở rộng
  ansible.builtin.debug:
    msg: >-
      {{ service.name }}: lần {{ ansible_loop.index }}/{{ ansible_loop.length }},
      first={{ ansible_loop.first }},
      last={{ ansible_loop.last }}
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
    extended: true
    extended_allitems: false
```

Những thuộc tính thường dùng:

| Thuộc tính `ansible_loop` | Ý nghĩa |
| --- | --- |
| `index` | Vị trí bắt đầu từ 1 |
| `index0` | Vị trí bắt đầu từ 0 |
| `revindex`, `revindex0` | Chỉ số đếm ngược bắt đầu từ 1 / 0 |
| `first`, `last` | Boolean cho biết lượt đầu tiên/cuối cùng |
| `length` | Tổng số phần tử của danh sách lặp |
| `previtem`, `nextitem` | Phần tử liền trước/sau, nếu tồn tại |
| `allitems` | Tham chiếu tới toàn bộ danh sách khi tính năng này được bật |

Trong ví dụ, `extended_allitems: false` giảm việc gắn danh sách đầy đủ vào `ansible_loop`. Điều này hữu ích khi lặp qua nhiều dictionary lớn, vì callback/serialization có thể tốn bộ nhớ khi `allitems` được tham chiếu từ từng kết quả. Tùy chọn `extended_allitems` chỉ có ở các phiên bản `ansible-core` hỗ trợ; kiểm tra phiên bản trước khi áp dụng cho dự án cũ.

**Phân biệt:** `index_var` cung cấp một biến chỉ số có tên do bạn chọn; `extended` tạo ra dictionary metadata có nhiều trường. Không cần bật `extended` chỉ để lấy chỉ số 0-based khi `index_var` đã đáp ứng.

## 6. Tạm dừng giữa các lượt bằng loop_control.pause

Khi cùng một task gọi API hoặc thao tác nhẹ trên danh sách tài nguyên, có thể cần khoảng cách giữa các lượt lặp trên **một host**:

```yaml
- name: Đọc từng tên dịch vụ có khoảng nghỉ
  ansible.builtin.debug:
    msg: "Review {{ service.name }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
    pause: 1
```

`pause: 1` yêu cầu tạm dừng khoảng một giây giữa các vòng lặp của task. Nó không phải công cụ giới hạn tổng tốc độ trên một hệ thống nhiều controller hoặc nhiều host đang chạy đồng thời.

| Mục tiêu | Cơ chế phù hợp |
| --- | --- |
| Nhãn output ngắn | `loop_control.label` |
| Đổi tên phần tử hiện tại | `loop_control.loop_var` |
| Tạm dừng giữa các phần tử trong task | `loop_control.pause` |
| Giới hạn số worker Ansible đồng thời | `--forks`/`forks` |
| Giới hạn mức đồng thời của task trong playbook | `throttle` |
| Chạy theo từng lô host | `serial` |
| Giới hạn tập host thực sự được chọn | `--limit` |

Với API có rate limit toàn hệ thống, chỉ thêm `pause` không đủ nếu nhiều host/runner vẫn gọi API cùng lúc. Cần xem đồng thời giới hạn kết nối, quota, cơ chế retry và cách phân lô.

## 7. Vòng lặp lồng nhau và xung đột item

Bài toán thực tế: mỗi dịch vụ có nhiều endpoint hoặc cổng cần kiểm tra. Để xử lý một loạt task cho từng dịch vụ, bạn có thể dùng `ansible.builtin.include_tasks` với vòng lặp bên ngoài và một `loop` khác bên trong tệp được include.

**Tại sao không dùng cùng `item`?** Nếu vòng ngoài và vòng trong đều dùng `item`, biến của một vòng có thể đè lên biến của vòng kia. Ansible có thể báo lỗi phát hiện xung đột biến lặp. Hãy đặt tên riêng `service` cho vòng ngoài và `endpoint` cho vòng trong.

Cấu trúc minh họa:

```text
ansible-loop-lab/
├── inventory.ini
├── main.yml
└── check-endpoints.yml
```

Nội dung `inventory.ini` cho bài thử local:

```ini
[lab]
localhost ansible_connection=local
```

Nội dung `main.yml`:

```yaml
---
- name: Duyệt từng service rồi từng endpoint
  hosts: lab
  gather_facts: false

  vars:
    services:
      - name: api
        endpoints:
          - /health
          - /ready
      - name: frontend
        endpoints:
          - /
          - /assets

  tasks:
    - name: Xử lý endpoints của mỗi dịch vụ
      ansible.builtin.include_tasks: check-endpoints.yml
      loop: "{{ services }}"
      loop_control:
        loop_var: service
        label: "{{ service.name }}"
```

Nội dung `check-endpoints.yml`:

```yaml
---
- name: Hiển thị endpoint để kiểm tra
  ansible.builtin.debug:
    msg: "Service {{ service.name }} -> endpoint {{ endpoint }}"
  loop: "{{ service.endpoints }}"
  loop_control:
    loop_var: endpoint
    label: "{{ service.name }}{{ endpoint }}"
```

Chạy:

```bash
ansible-playbook -i inventory.ini main.yml --syntax-check
ansible-playbook -i inventory.ini main.yml
```

Kết quả logic là 4 tổ hợp:

```text
api -> /health
api -> /ready
frontend -> /
frontend -> /assets
```

Trong mỗi lượt, `service` của vòng ngoài vẫn được dùng trong tệp task được include; `endpoint` đại diện cho phần tử hiện tại của vòng trong. Điều này giúp code rõ ràng ngay cả khi task phải dùng đồng thời dữ liệu của cả hai cấp.

**Lưu ý:** `include_tasks` là cơ chế nạp task động, không phải một module thực hiện HTTP request. Ví dụ trên chỉ in thông tin. Muốn thực sự kiểm tra endpoint, hãy chọn module phù hợp với nơi chạy và chính sách mạng, thêm điều kiện/timeout và tránh đặt thông tin xác thực trong output.

### Khi nào không cần include_tasks?

Nếu chỉ cần tạo tất cả tổ hợp của hai list trong **một task**, có thể dùng filter Jinja2 `product`:

```yaml
- name: In các cặp môi trường và thành phần
  ansible.builtin.debug:
    msg: "{{ pair[0] }} / {{ pair[1] }}"
  loop: "{{ ['staging', 'production'] | product(['api', 'frontend']) | list }}"
  loop_control:
    loop_var: pair
    label: "{{ pair[0] }}:{{ pair[1] }}"
```

Filter `product` tạo tích Descartes: 2 môi trường nhân 2 thành phần thành 4 cặp. Nhưng khi mỗi phần tử ngoài cần chạy **nhiều task**, mẫu `include_tasks` thường dễ quản lý và bảo trì hơn.

## 8. Kết hợp loop_control với điều kiện when

Một task có thể chỉ xử lý những dịch vụ được bật. Với `loop_var` đã định nghĩa, điều kiện phải tham chiếu chính biến đó:

```yaml
- name: Chỉ hiển thị dịch vụ được bật
  ansible.builtin.debug:
    msg: "Enabled {{ service.name }} on port {{ service.port }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
  when: service.enabled
```

Ansible kiểm tra `when` **cho từng phần tử** của vòng lặp. Những dịch vụ có `enabled: false` bị đánh dấu **skipped** chứ không nhất thiết bị loại khỏi danh sách loop ban đầu. Do đó log có thể hiện cả các lượt bị bỏ qua.

Để không phát sinh lượt lặp cho dịch vụ đã tắt, có thể lọc **trước**:

```yaml
- name: Chỉ lặp qua dịch vụ đang bật
  ansible.builtin.debug:
    msg: "Enabled {{ service.name }}"
  loop: "{{ services | selectattr('enabled', 'equalto', true) | list }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
```

So sánh hai cách:

| Cách | Có duyệt phần tử `enabled: false`? | Có kết quả skipped? |
| --- | --- | --- |
| `loop: services` + `when: service.enabled` | Có kiểm tra điều kiện trên từng phần tử | Thường có |
| `loop: services | selectattr(...) | list` | Không đưa phần tử tắt vào loop | Không, vì phần tử đã được lọc |

Cần giữ boolean YAML đúng kiểu, ví dụ `enabled: false` không có dấu nháy. Chuỗi `"false"` không tương đương với boolean `false` nếu biểu thức dựa vào truthiness. Với nguồn dữ liệu từ inventory động hoặc API, nên dùng task `assert` để kiểm tra kiểu trước khi dùng điều kiện quyết định phạm vi thay đổi.

## 9. register, kết quả loop và nhãn hiển thị

Khi dùng `register` trên một task có `loop`, Ansible lưu các kết quả theo lượt trong thuộc tính `results` của biến đăng ký. `loop_control.label` giúp đọc output nhưng không thay thế dữ liệu gốc trong kết quả.

```yaml
- name: Ghi nhận kết quả kiểm tra dịch vụ
  ansible.builtin.debug:
    msg: "Name={{ service.name }}, port={{ service.port }}"
  loop: "{{ services }}"
  loop_control:
    loop_var: service
    label: "{{ service.name }}"
  register: service_report

- name: Đếm số lượt lặp đã xử lý
  ansible.builtin.debug:
    msg: "Total results: {{ service_report.results | length }}"
```

Trên danh sách 3 phần tử, `service_report.results | length` là 3. Với task có `when`, thuộc tính `results` vẫn có thể chứa cả kết quả **skipped**; không dùng số lượng phần tử trong `results` làm số lượng thay đổi thành công mà không kiểm tra trạng thái từng phần tử.

Khi `loop_var: service`, mỗi kết quả thường gắn thông tin phần tử theo tên đã đổi và metadata `ansible_loop_var`. Nếu một phần khác cần biết tên biến lặp mà không muốn hard-code, có thể tham khảo magic variable `ansible_loop_var` trong ngữ cảnh Ansible hỗ trợ; với những task đơn giản, đặt tên tường minh vẫn dễ hiểu hơn.

### Vì sao label không bảo vệ dữ liệu nhạy cảm?

Giả sử mỗi phần tử có `password`. Đổi nhãn thành tên user **không ngăn** module hoặc kết quả đăng ký xuất các trường còn lại. Để xử lý bí mật:

- Không lưu mật khẩu/token dạng rõ trong inventory hoặc tệp biến đưa vào Git.
- Dùng Ansible Vault hoặc secret manager theo chính sách.
- Dùng `no_log: true` cho task có dữ liệu bí mật khi phù hợp; cân nhắc mọi đường log, debug và quyền truy cập hệ thống.
- Chỉ in những trường không nhạy cảm bằng `debug`.

Bảo vệ log là nhiệm vụ khác với nâng cao khả năng đọc log. `label` phục vụ **quan sát và khắc phục sự cố**, không phải bảo mật.

## 10. Playbook hoàn chỉnh: kiểm tra loop_var, label và index_var trên localhost

Bài thử dưới đây chỉ dùng `debug` và `assert` trên **localhost**, không kết nối mạng hoặc thay đổi cấu hình máy từ xa. Lưu thành `loop-control-lab.yml`:

```yaml
---
- name: Thực hành loop_control trên localhost
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    services:
      - name: api
        port: 8080
        enabled: true
      - name: worker
        port: 9090
        enabled: false
      - name: frontend
        port: 8081
        enabled: true

  tasks:
    - name: Kiểm tra từng bản ghi dịch vụ
      ansible.builtin.assert:
        that:
          - service.name is defined
          - service.port is defined
          - service.enabled is boolean
          - service.port | int >= 1
          - service.port | int <= 65535
      loop: "{{ services }}"
      loop_control:
        loop_var: service
        label: "{{ service.name }}"

    - name: Xử lý dịch vụ đang bật
      ansible.builtin.debug:
        msg: >-
          #{{ service_index + 1 }} {{ service.name }}
          listens on {{ service.port }}
      loop: "{{ services }}"
      loop_control:
        loop_var: service
        index_var: service_index
        label: "{{ service.name }}"
      when: service.enabled
      register: service_report

    - name: Xem số kết quả được lưu
      ansible.builtin.debug:
        msg: "Registered {{ service_report.results | length }} loop results"

    - name: Xác nhận cả lượt skipped vẫn nằm trong results
      ansible.builtin.assert:
        that:
          - service_report.results | length == 3
          - (service_report.results | selectattr('skipped', 'defined') | list | length) == 1
        success_msg: Đã xác nhận đúng kết quả loop và skipped

    - name: Chỉ lặp qua dịch vụ enabled bằng filter
      ansible.builtin.debug:
        msg: "Active {{ service.name }}"
      loop: "{{ services | selectattr('enabled', 'equalto', true) | list }}"
      loop_control:
        loop_var: service
        label: "{{ service.name }}"
        extended: true
        extended_allitems: false
```

Chạy:

```bash
ansible-playbook loop-control-lab.yml --syntax-check
ansible-playbook loop-control-lab.yml
```

Quan sát kết quả mong đợi:

- Task kiểm tra schema chạy 3 lượt, nhãn chỉ hiển thị `api`, `worker`, `frontend`.
- Task `Xử lý dịch vụ đang bật` có 2 lượt được chạy và 1 lượt skipped (`worker`); index dựa trên **danh sách gốc**, vì vậy lượt của `frontend` có `service_index = 2`.
- `service_report.results` có 3 phần tử kể cả skipped; task `assert` giúp kiểm chứng điều đó.
- Task cuối chỉ lặp qua hai dịch vụ enabled vì danh sách đã được lọc trước. `ansible_loop` metadata được tạo nhưng output chỉ in tên dịch vụ.

Trong mã của dự án, hãy thay `debug` bằng module phù hợp và chỉ thao tác trên host đã được kiểm chứng. Việc `--syntax-check` thành công không có nghĩa dữ liệu thực hoặc host inventory luôn hợp lệ.

## 11. Những lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| `'item' is undefined` | Đã khai báo `loop_var: service` nhưng task vẫn dùng `item` | Đổi mọi tham chiếu trong task và label sang `service` |
| Ansible báo collision khi lặp lồng nhau | Hai vòng cùng dùng `item` hoặc cùng tên `loop_var` | Đặt tên riêng như `service` và `endpoint` |
| Nhãn hiển thị lỗi vì thiếu thuộc tính | `label: "{{ service.name }}"` nhưng bản ghi không có `name` | Kiểm tra schema hoặc dùng default có chủ đích |
| Vẫn thấy dữ liệu nhạy cảm trong log | Tưởng `label` có chức năng che giấu output | Dùng Vault/secret manager và `no_log` phù hợp, tránh debug secrets |
| Chỉ số bắt đầu từ 0 ngoài dự kiến | `index_var` là chỉ số 0-based | Cộng 1 khi cần hiển thị cho người đọc |
| `ansible_loop` undefined | Chưa bật `extended: true` | Bật extended nếu cần metadata |
| Bật `extended_allitems: false` nhưng vẫn truy cập `ansible_loop.allitems` | Đã tắt việc đưa danh sách đầy đủ vào metadata | Không tham chiếu `allitems`, hoặc đổi thiết kế nếu thật sự cần |
| `loop` báo cần một list | Truyền dictionary hoặc kết quả lookup không phải list | Dùng `dict2items` cho dictionary, `query` hoặc `wantlist=True` cho lookup |
| Output có nhiều skipped | `when` được kiểm tra từng phần tử | Lọc danh sách trước nếu không muốn đưa phần tử đó vào vòng lặp |
| `register.results` nhiều hơn số task thực sự chạy | Kết quả gồm cả lượt skipped | Đọc thuộc tính `skipped`/`failed` của từng result |
| Thêm `pause` nhưng API vẫn bị rate limit | Nhiều host hoặc controller chạy đồng thời | Kết hợp giới hạn toàn hệ thống, `throttle`/`serial` và retry phù hợp |
| Cấu hình nhầm máy dù label đúng | Label không quyết định host được chọn | Xác nhận inventory, `--list-hosts`, `--limit` và kết nối |

Chuỗi chẩn đoán nên đi từ **kiểu dữ liệu đầu vào → giá trị phần tử hiện tại → tên loop_var → điều kiện when → nhãn label → kết quả register**. Hãy thử ở `localhost` với module chỉ đọc trước khi chuyển sang tác vụ thay đổi trạng thái.

## 12. Thực hành mở rộng

1. Trong `loop-control-lab.yml`, thay `loop_var: service` bằng `loop_var: app_service` và cập nhật các tham chiếu. Giải thích vì sao chỉ sửa khóa `loop_var` mà không sửa phần thân task sẽ gây lỗi.
2. Sửa nhãn thành `{{ service_index + 1 }}. {{ service.name }}` rồi quan sát index của `frontend` khi `worker` bị skipped. So sánh với việc lọc list trước khi lặp.
3. Bật `extended: true` và in `ansible_loop.index`, `ansible_loop.length`, `ansible_loop.first` và `ansible_loop.last` để nhận diện vòng đầu/cuối.
4. Tạo hai tệp `main.yml`, `check-endpoints.yml` như phần 7; xác minh output gồm 4 cặp service/endpoint và không có xung đột biến `item`.
5. Thêm một dịch vụ thiếu `name`; quan sát vì sao label truy cập trực tiếp có thể lỗi. Đề xuất dùng `assert` để phát hiện dữ liệu không hợp lệ trước.
6. Tạo ví dụ list user có trường `username` và trường nhạy cảm `password` giả lập. Chỉ dùng dữ liệu lab, đặt `label` là username, sau đó giải thích vì sao `label` không đủ để bảo mật và khi nào cần `no_log`.
7. Đối với 20 host phía sau bastion, giải thích vì sao `loop_control.pause` không thay thế `--forks`, `serial` hoặc `throttle` khi cần kiểm soát đồng thời.

**Tiêu chí hoàn thành:** bạn biết chọn nhãn hữu ích cho log, đặt tên biến loop tường minh, tránh va chạm trong vòng lặp lồng nhau, giải thích chỉ số/metadata vòng lặp, phân biệt skipped với phần tử đã bị lọc và áp dụng kiểm soát log, host cùng quyền truy cập trước khi chạy task thay đổi cấu hình.

## Tài liệu tham khảo

- [Ansible — Loops](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_loops.html): `loop`, `loop_control.label`, `loop_var`, `index_var`, `pause` và `extended`.
- [Ansible — Conditionals](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_conditionals.html): `when` trong task và vòng lặp.
- [Ansible — Reusing tasks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html): `include_tasks` và cách tổ chức task tái sử dụng.
- [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): `forks`, `serial`, `throttle` khi chạy nhiều host.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html): bảo vệ dữ liệu bí mật, khác với rút gọn nhãn hiển thị.
