# Kết hợp điều kiện và kiểm tra biến đã được định nghĩa

## Mục tiêu bài học

Trong chương **Điều kiện và vòng lặp** của Ansible, playbook thường chạy trên nhiều hệ điều hành, nhiều môi trường và các host có bộ biến không hoàn toàn giống nhau. Bạn cần quyết định **khi nào một task được chạy**, đồng thời tránh lỗi khi tham chiếu một biến chưa được khai báo.

Sau bài này, bạn có thể:

- Sử dụng `when` để thực thi task theo điều kiện Jinja2, biết khi nào viết `and`, `or`, `not` và danh sách nhiều điều kiện.
- Phân biệt `is defined`, `is undefined`, giá trị `null`/`none`, chuỗi rỗng, danh sách rỗng và boolean `false`.
- Kiểm tra biến tùy chọn bằng `default`, đọc dictionary lồng nhau an toàn, tránh đánh giá thuộc tính chưa tồn tại.
- Kết hợp `when` và `loop` để chỉ xử lý phần tử đáp ứng điều kiện; nhận biết thời điểm biến `item` tồn tại.
- Kiểm tra biến đến từ inventory, `group_vars`, `host_vars`, facts, `register`, `set_fact` và `--extra-vars` trước khi sử dụng.
- Viết bài thực hành tự chứa có thể chạy trên **control node**, đối chiếu các task `ok`/`skipped` và kiểm tra trước khi triển khai playbook thật.

Chủ đề này nằm trong module Ansible dành cho **tự động hóa cấu hình hạ tầng**: từ inventory, kết nối và playbook đến template Jinja2, roles/collections, Vault, kiểm tra thay đổi và vận hành đồng nhất nhiều máy. Kiểm tra biến và điều kiện là cách giúp một playbook tái sử dụng được giữa các môi trường, đồng thời dừng rõ ràng khi dữ liệu bắt buộc bị thiếu.

## 1. Vì sao cần kiểm tra biến trước khi chạy task?

Giả sử nhóm `web` có hai máy Linux. Cả hai đều cần ứng dụng, nhưng chỉ một máy bật thêm endpoint metrics. Trong inventory, biến `metrics_enabled` có thể được khai báo trên một host và **không có** trên host còn lại.

Nếu viết:

```yaml
- name: Hien thi thong tin metrics
  ansible.builtin.debug:
    msg: "Metrics duoc bat"
  when: metrics_enabled
```

task có thể lỗi vì `metrics_enabled` chưa được định nghĩa trên host không có biến. Đây là lỗi khác với điều kiện trả về `false`.

Cách an toàn khi biến là **tùy chọn**, mặc định tắt:

```yaml
- name: Hien thi thong tin metrics khi duoc bat
  ansible.builtin.debug:
    msg: "Metrics duoc bat"
  when: metrics_enabled | default(false) | bool
```

Biểu thức lần lượt:

1. Lấy `metrics_enabled` nếu tồn tại.
2. Nếu biến **undefined**, dùng `false` nhờ `default(false)`.
3. Chuyển về boolean có chủ đích bằng `| bool`, rồi quyết định chạy task.

Nếu muốn phân biệt rõ **không khai báo** với **đã khai báo nhưng tắt**, dùng `is defined` thay vì gán mặc định. Hai nhu cầu này khác nhau và cần được thiết kế ngay từ đầu.

## 2. Cú pháp của when: biểu thức Jinja2 không cần dấu {{ }}

Ví dụ đơn giản:

```yaml
---
- name: Kiem tra dieu kien co ban
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    deploy_env: staging

  tasks:
    - name: Chi chay o staging
      ansible.builtin.debug:
        msg: "Dang o moi truong staging"
      when: deploy_env == 'staging'
```

Chạy từ thư mục chứa tệp `conditions.yml`:

```bash
ansible-playbook -i localhost, conditions.yml
```

Đối với `when`, **viết trực tiếp biểu thức Jinja2**, không bọc trong `{{ ... }}`. Ví dụ:

| Cách viết | Đánh giá |
| --- | --- |
| `when: deploy_env == 'staging'` | Đúng |
| `when: metrics_enabled \| default(false) \| bool` | Đúng |
| `when: "'web' in group_names"` | Đúng; dấu nháy bao cả biểu thức YAML |
| `when: "{{ deploy_env == 'staging' }}"` | Không nên dùng; Ansible có thể cảnh báo về dấu ngoặc Jinja2 trong điều kiện |

Ngược lại, trong chuỗi template hoặc thông báo `debug.msg`, bạn vẫn dùng cú pháp nội suy:

```yaml
- name: In gia tri
  ansible.builtin.debug:
    msg: "Moi truong: {{ deploy_env }}"
  when: deploy_env is defined
```

`when` có thể được dùng với các module thay đổi trạng thái như `package`, `template`, `service` hoặc `file`, nhưng trong bài thực hành ta ưu tiên `debug` và `assert` để quan sát an toàn.

## 3. is defined và is undefined

Hai phép kiểm tra quan trọng nhất là:

- `variable is defined`: biến có thể được giải quyết trong ngữ cảnh hiện tại.
- `variable is undefined`: biến không được định nghĩa trong ngữ cảnh hiện tại.

Ví dụ minh họa:

```yaml
---
- name: Phan biet bien co va khong co
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: orders

  tasks:
    - name: App name duoc khai bao
      ansible.builtin.debug:
        msg: "Ung dung: {{ app_name }}"
      when: app_name is defined

    - name: Endpoint tuy chon chua khai bao
      ansible.builtin.debug:
        msg: "Khong co custom endpoint"
      when: custom_endpoint is undefined
```

Trong playbook trên, task đầu `ok` vì `app_name` được khai báo trong `vars`. Task thứ hai cũng `ok` vì `custom_endpoint` chưa được khai báo. Thêm `custom_endpoint` bằng inventory, play vars hoặc `-e` sẽ khiến task thứ hai được bỏ qua.

**Cần nhớ:** `is defined` kiểm tra **sự tồn tại của biến**, không kiểm tra giá trị có hợp lệ, không rỗng hoặc đang bật.

| Khai báo YAML | `is defined` | `is undefined` | Giá trị thực tế |
| --- | --- | --- | --- |
| Không khai báo `feature_flag` | `false` | `true` | Undefined |
| `feature_flag: false` | `true` | `false` | Boolean false |
| `feature_flag: null` | `true` | `false` | None/null |
| `feature_flag: ""` | `true` | `false` | Chuỗi rỗng |
| `feature_flag: []` | `true` | `false` | List rỗng |
| `feature_flag: 0` | `true` | `false` | Số 0 |

Một biến được khai báo `null` vẫn **được định nghĩa**. Nếu một task yêu cầu giá trị khác `null`, phải thêm `is not none` hoặc một bước xác thực phù hợp.

### 3.1. Kiểm tra có giá trị khác null

```yaml
- name: Xu ly endpoint neu da khai bao va khong null
  ansible.builtin.debug:
    msg: "Endpoint: {{ custom_endpoint }}"
  when: custom_endpoint is defined and custom_endpoint is not none
```

Nếu `custom_endpoint: ""`, điều kiện trên **vẫn đúng** vì chuỗi rỗng không phải null. Khi muốn yêu cầu một chuỗi không rỗng:

```yaml
- name: Hien thi endpoint khong rong
  ansible.builtin.debug:
    msg: "Endpoint: {{ custom_endpoint }}"
  when: >-
    custom_endpoint is defined
    and custom_endpoint is string
    and (custom_endpoint | trim | length) > 0
```

Việc kiểm tra kiểu trước khi gọi `trim` giúp tránh giả định đầu vào luôn là chuỗi.

### 3.2. Khi biến bắt buộc phải có

Nếu thiếu biến là **lỗi cấu hình**, đừng chỉ bỏ qua task. Dùng `ansible.builtin.assert`:

```yaml
- name: Bat buoc truyen ten image
  ansible.builtin.assert:
    that:
      - image_tag is defined
      - image_tag is not none
      - (image_tag | string | length) > 0
    fail_msg: "Can cung cap image_tag hop le."
```

`assert` kiểm tra điều kiện và **báo lỗi rõ ràng** nếu không đạt; điều này thích hợp cho tham số triển khai, tên service, cổng kết nối hoặc đường dẫn cấu hình bắt buộc.

## 4. Kết hợp and, or, not và nhiều điều kiện

Ansible sử dụng biểu thức điều kiện theo cú pháp Jinja2.

### 4.1. and: tất cả điều kiện phải đúng

```yaml
- name: Chi thuc hien neu dung moi truong va co phien ban
  ansible.builtin.debug:
    msg: "Deployment hop le tren staging"
  when: deploy_env == 'staging' and release_version is defined
```

Lưu ý thứ tự đọc: Jinja2 dùng **short-circuit** đối với `and` và `or`. Với `and`, khi vế trái là false, vế phải không cần đánh giá. Điều này rất hữu ích để bảo vệ các phép truy cập có thể undefined:

```yaml
- name: Chi doc phien ban khi config ton tai
  ansible.builtin.debug:
    msg: "Version: {{ app_config.version }}"
  when: app_config is defined and app_config.version is defined
```

Nếu `app_config` không tồn tại, vế sau không được đánh giá nên tránh lỗi truy cập thuộc tính của biến undefined.

### 4.2. Danh sách when là AND

Thay vì một dòng dài, có thể dùng list:

```yaml
- name: Chi ap dung khi du dieu kien
  ansible.builtin.debug:
    msg: "Co the xu ly application"
  when:
    - deploy_env is defined
    - deploy_env in ['dev', 'staging']
    - app_config is defined
```

Các điều kiện trong danh sách `when` được kết hợp theo logic **AND**. Cách này dễ đọc khi có nhiều phép kiểm tra độc lập.

### 4.3. or: chỉ cần một điều kiện đúng

```yaml
- name: Chay tren dev hoac staging
  ansible.builtin.debug:
    msg: "Moi truong khong phai production"
  when: deploy_env in ['dev', 'staging']
```

Hoặc viết rõ OR:

```yaml
- name: Kiem tra co bat mot trong hai tinh nang
  ansible.builtin.debug:
    msg: "Co it nhat mot tinh nang"
  when: >-
    (feature_api | default(false) | bool)
    or (feature_worker | default(false) | bool)
```

Nếu có ý định viết logic OR trong một danh sách `when`, phải để hai nhánh OR **trong cùng một biểu thức**. Hai dòng độc lập trong list có ý nghĩa AND.

### 4.4. not và dấu ngoặc

```yaml
- name: Bo qua neu dang bao tri
  ansible.builtin.debug:
    msg: "Khong o che do bao tri"
  when: not (maintenance_mode | default(false) | bool)
```

Dùng dấu ngoặc cho các tổ hợp phức tạp:

```yaml
- name: Xu ly tren staging co canary hoac dev
  ansible.builtin.debug:
    msg: "Duoc phep xu ly"
  when: >-
    (deploy_env == 'staging' and (canary_enabled | default(false) | bool))
    or deploy_env == 'dev'
```

Đừng nhầm `not feature is defined` với một điều kiện ghép khó đọc. Khi cần kiểm tra biến không tồn tại, viết thẳng `feature is undefined` để biểu đạt chính xác hơn.

## 5. default: cung cấp giá trị dự phòng khi biến thiếu

Filter `default` rất hữu ích với **biến tùy chọn**:

```yaml
- name: Hien thi so lan retry
  ansible.builtin.debug:
    msg: "Retries={{ retry_count | default(3) }}"
```

Nếu `retry_count` chưa được khai báo, kết quả là `3`. Nếu nó bằng `0`, mặc định `default(3)` **không** thay thế vì `0` là giá trị đã được định nghĩa.

So sánh:

| Biểu thức | Dùng giá trị thay thế khi nào? | Phù hợp với |
| --- | --- | --- |
| `value \| default('fallback')` | Khi `value` undefined | Hầu hết biến tùy chọn |
| `value \| default(false)` | Khi `value` undefined | Flag mặc định tắt |
| `value \| default([])` | Khi `value` undefined | List tùy chọn cho vòng lặp |
| `value \| default({}, true)` | Khi undefined **hoặc falsy** | Trường hợp muốn thay cả `null`, rỗng, false... |
| `value is defined` | Không cung cấp giá trị thay thế | Chỉ kiểm tra tồn tại |

Tham số thứ hai của `default(..., true)` khiến các giá trị falsy như `false`, `0`, chuỗi rỗng hoặc list rỗng cũng bị thay. Điều này **dễ làm mất ý nghĩa** của một cấu hình cố ý tắt. Không sử dụng tùy tiện với các biến boolean hoặc số lượng có thể bằng 0.

### 5.1. Boolean và lỗi kiểu dữ liệu từ extra vars

Một lỗi thường gặp:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e 'feature_enabled=false'
```

Dạng `key=value` từ `-e` tạo **chuỗi** `"false"`, không phải boolean false. Khi dùng trực tiếp `when: feature_enabled`, chuỗi không rỗng có thể được hiểu là truthy.

Để xử lý flag một cách rõ ràng:

```yaml
- name: Chi chay khi tinh nang duoc bat
  ansible.builtin.debug:
    msg: "Feature enabled"
  when: feature_enabled | default(false) | bool
```

Với các biến có nhiều kiểu hơn, nên truyền JSON/YAML để giữ kiểu:

```bash
# JSON: false là boolean, không phải chuỗi
ansible-playbook -i localhost, check-optional.yml \
  -e '{"feature_enabled":false}'
```

Không dùng `| bool` như một cơ chế xác thực mọi đầu vào tùy ý: với các chuỗi không được nhận diện là boolean, phiên bản Ansible có thể cảnh báo hoặc xử lý khác mong đợi. Nếu cần hợp đồng đầu vào nghiêm ngặt, kiểm tra kiểu bằng `feature_enabled is boolean` và dùng JSON/YAML.

## 6. Kiểm tra dictionary lồng nhau trước khi đọc thuộc tính

Trong thực tế, biến cấu hình thường là dictionary:

```yaml
app_config:
  name: orders
  deployment:
    strategy: rolling
    replicas: 3
```

Tham chiếu trực tiếp một khóa chưa có:

```yaml
- name: Vi du de loi neu thieu port
  ansible.builtin.debug:
    msg: "{{ app_config.service.port }}"
```

có thể làm task thất bại nếu `app_config`, `service` hoặc `port` không được định nghĩa.

### 6.1. Dùng kiểm tra từng mức với short-circuit

```yaml
- name: Chi in port khi co du duong dan
  ansible.builtin.debug:
    msg: "Port={{ app_config.service.port }}"
  when: >-
    app_config is defined
    and app_config is mapping
    and app_config.service is defined
    and app_config.service is mapping
    and app_config.service.port is defined
    and app_config.service.port is not none
```

Kiểm tra từ ngoài vào trong, dùng `and` để tránh cố đọc `port` trước khi xác định dictionary cha tồn tại. Khi dữ liệu từ API hoặc extra vars có thể sai kiểu, `is mapping` giúp tránh một số lỗi truy cập.

### 6.2. Dùng get khi chỉ cần một khóa tùy chọn

```yaml
- name: Chi xu ly neu co port duoc khai bao
  ansible.builtin.debug:
    msg: "Port={{ service_config['port'] }}"
  when: >-
    service_config is defined
    and service_config is mapping
    and 'port' in service_config
```

Hoặc khi giá trị dự phòng có ý nghĩa:

```yaml
- name: In port hoac mac dinh
  ansible.builtin.debug:
    msg: "Port={{ (service_config | default({})).get('port', 8080) }}"
  when: service_config is undefined or service_config is mapping
```

Điều kiện bảo vệ kiểu giúp tránh trường hợp `service_config` được định nghĩa là list/chuỗi và không hỗ trợ `.get(...)`.

**Phân biệt:** `dict.get('port', 8080)` thường chỉ dùng fallback khi khóa không tồn tại; nếu khóa có giá trị `null`, kết quả vẫn là null. Khi một cổng bắt buộc phải là số hợp lệ, hãy kiểm tra và báo lỗi thay vì âm thầm chọn fallback.

### 6.3. Kiểm tra kiểu và giá trị trước khi dùng

Với port cần nằm trong khoảng 1–65535:

```yaml
- name: Xac thuc service_port bat buoc
  ansible.builtin.assert:
    that:
      - service_port is defined
      - service_port is not none
      - (service_port | string) is match('^[0-9]+$')
      - (service_port | int) >= 1
      - (service_port | int) <= 65535
    fail_msg: "service_port phai la so nguyen 1-65535."
```

Ví dụ dùng `| string` để hỗ trợ dữ liệu từ inventory INI/JSON/YAML, rồi chuyển kiểu khi so sánh. Nếu một module đích yêu cầu số nguyên thật, nên truyền JSON/YAML đúng kiểu hoặc chuyển kiểu ở nơi sử dụng. Không dùng `| int` trên chuỗi bất kỳ mà không có validation: một đầu vào sai có thể được chuyển thành giá trị không mong đợi.

## 7. Kết hợp when với loop trên dữ liệu tùy chọn

Trong playbook, một vòng lặp có thể cần xử lý **chỉ một số phần tử** theo điều kiện.

Giả sử input:

```yaml
components:
  - name: api
    enabled: true
    port: 8080
  - name: metrics
    enabled: false
    port: 9090
  - name: worker
    port: 5672
```

Bạn muốn in những component được bật và có port hợp lệ.

```yaml
- name: Hien thi component duoc bat
  ansible.builtin.debug:
    msg: "{{ item.name }} su dung port {{ item.port }}"
  loop: "{{ components | default([]) }}"
  loop_control:
    label: "{{ item.name | default('khong-ten') }}"
  when: >-
    item.name is defined
    and (item.enabled | default(false) | bool)
    and item.port is defined
```

Kết quả:

- `api`: `ok`, vì có tên, bật `true` và có port.
- `metrics`: `skipped`, vì `enabled: false`.
- `worker`: `skipped`, vì `enabled` chưa khai báo và được mặc định thành false.

Ansible đánh giá `when` **riêng cho từng phần tử** trong `loop`. Mỗi lần lặp, `item` là phần tử hiện tại. Nếu một phần tử bị bỏ qua, không có nghĩa toàn bộ vòng lặp dừng.

### 7.1. Vì sao cần default([]) ở chính loop?

Sai khi `components` có thể không tồn tại:

```yaml
- name: Vi du de loi khi components undefined
  ansible.builtin.debug:
    var: item
  loop: "{{ components }}"
  when: components is defined
```

**Vấn đề:** Ansible phải chuẩn bị danh sách lặp trước khi tạo các lượt lặp để đánh giá `when`; biến `components` chưa tồn tại có thể gây lỗi ngay từ bước chuẩn bị `loop`. Chỉ đặt `when: components is defined` **không bảo vệ được** biểu thức `loop` đã cần đánh giá.

Đúng với list tùy chọn:

```yaml
- name: Loop an toan khi thieu danh sach
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ components | default([]) }}"
```

Nếu `components` là một list rỗng, task không có phần tử để xử lý. Nếu biến được định nghĩa sai kiểu, chẳng hạn chuỗi hoặc dictionary trong trường hợp module yêu cầu list, `default([])` không tự biến nó thành list hợp lệ; cần xác thực kiểu bằng `assert`.

### 7.2. Phân biệt lọc dữ liệu và bỏ qua mỗi item

Có hai hướng giải quyết:

| Cách | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| `loop` + `when` | `when: item.enabled \| default(false) \| bool` | Điều kiện gắn với thao tác từng item |
| Lọc list trước khi lặp | `selectattr('enabled', 'defined')` | Muốn tạo danh sách đầu vào đã được lọc |

Ví dụ chỉ lấy các phần tử có khóa `enabled`:

```yaml
- name: Liet ke component co khai bao enabled
  ansible.builtin.debug:
    msg: "{{ item.name | default('unknown') }}"
  loop: "{{ components | default([]) | selectattr('enabled', 'defined') | list }}"
```

Đoạn trên **chỉ kiểm tra có khai báo `enabled`**, không kiểm tra giá trị bật/tắt. Phần tử `metrics` với `enabled: false` vẫn nằm trong kết quả. Muốn chọn component thật sự bật, phải kiểm tra boolean riêng.

### 7.3. Tránh truy cập thuộc tính không có trong log/label

Trong vòng lặp, `loop_control.label` giúp hiển thị phần tử ngắn gọn. Nếu list có phần tử thiếu `name`, dùng:

```yaml
loop_control:
  label: "{{ item.name | default('khong-co-ten') }}"
```

Điều này giảm nguy cơ log thất bại khi một phần tử thiếu tên, nhưng **không thay thế** việc xác thực các trường bắt buộc. Nếu thiếu `name` làm dữ liệu đầu vào không hợp lệ, nên có task `assert` riêng báo lỗi rõ ràng thay vì bỏ qua âm thầm.

## 8. Bài thực hành hoàn chỉnh trên control node

Ví dụ này chỉ sử dụng `debug` và `assert`, do đó không cần SSH đến managed node. Có thể chạy trên Linux, macOS hoặc môi trường Linux phù hợp cho Ansible.

Tạo file `check-optional.yml`:

```yaml
---
- name: Kiem tra dieu kien va bien tuy chon
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    deploy_env: staging
    app_config:
      name: orders
      deployment:
        version: "1.4.2"
        strategy: rolling

    components:
      - name: api
        enabled: true
        port: 8080
      - name: metrics
        enabled: false
        port: 9090
      - name: worker
        port: 5672

  tasks:
    - name: Xac nhan moi truong da dinh nghia
      ansible.builtin.assert:
        that:
          - deploy_env is defined
          - deploy_env in ['dev', 'staging', 'production']
        fail_msg: "deploy_env phai la dev, staging hoac production."

    - name: In phien ban neu duoc khai bao
      ansible.builtin.debug:
        msg: "Version={{ app_config.deployment.version }}"
      when: >-
        app_config is defined
        and app_config.deployment is defined
        and app_config.deployment.version is defined

    - name: Co cau hinh canary hay chua
      ansible.builtin.debug:
        msg: "Chua cau hinh canary"
      when: canary_percentage is undefined

    - name: Chi mo ta rolling deployment tren staging
      ansible.builtin.debug:
        msg: "Dung rolling deployment"
      when:
        - deploy_env == 'staging'
        - app_config.deployment.strategy | default('') == 'rolling'

    - name: In component co hieu luc
      ansible.builtin.debug:
        msg: "{{ item.name }} -> port {{ item.port }}"
      loop: "{{ components | default([]) }}"
      loop_control:
        label: "{{ item.name | default('khong-ten') }}"
      when: >-
        item.name is defined
        and (item.enabled | default(false) | bool)
        and item.port is defined

    - name: Xac thuc danh sach component la list
      ansible.builtin.assert:
        that:
          - components is defined
          - components is sequence
          - components is not string
        fail_msg: "components phai la mot danh sach."

    - name: In thong tin flag tuy chon
      ansible.builtin.debug:
        msg: "Feature enabled"
      when: feature_enabled | default(false) | bool
```

Chạy với dữ liệu mặc định:

```bash
ansible-playbook -i localhost, check-optional.yml
```

Kết quả logic dự kiến:

| Task | Trạng thái dự kiến | Lý do |
| --- | --- | --- |
| Xác nhận `deploy_env` | `ok` | `staging` có trong danh sách hợp lệ |
| In phiên bản | `ok` | Dictionary và `version` đều tồn tại |
| Chưa cấu hình canary | `ok` | `canary_percentage` chưa khai báo |
| Rolling trên staging | `ok` | Hai điều kiện đều đúng |
| Component `api` | `ok` | Bật và có port |
| Component `metrics` | `skipped` | `enabled: false` |
| Component `worker` | `skipped` | Thiếu `enabled` nên dùng mặc định false |
| Kiểm tra cấu trúc list | `ok` | `components` là list |
| In feature flag | `skipped` | `feature_enabled` undefined, mặc định false |

Task `debug` và `assert` chạy bằng action phía control node; ở đây không có module thay đổi trạng thái máy đích. Ví dụ nhằm minh họa **logic conditionals**, không chứng minh SSH, Python trên máy đích hoặc quyền sudo đã được cấu hình đúng.

### 8.1. Thử truyền biến bằng --extra-vars

Truyền một flag bật:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"feature_enabled":true}'
```

Task cuối sẽ `ok` và in `Feature enabled`. Với:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"feature_enabled":false}'
```

task đó sẽ `skipped`.

Thử thêm `canary_percentage`:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"canary_percentage":10}'
```

Task `Chua cau hinh canary` sẽ bị bỏ qua vì biến đã được định nghĩa; điều này **không khẳng định giá trị 10 hợp lệ** cho mọi quy trình canary. Nếu bài toán cần giới hạn 0–100, hãy thêm `assert` riêng.

### 8.2. Kiểm tra khi một biến được định nghĩa nhưng không hợp lệ

Thử:

```bash
ansible-playbook -i localhost, check-optional.yml \
  -e '{"deploy_env":"unknown"}'
```

Bước `assert` đầu sẽ báo lỗi, thay vì cho phép môi trường bất kỳ đi vào playbook. Trong một playbook triển khai thật, nên đặt validation **trước những task thay đổi trạng thái**.

Một lưu ý về extra vars: `--extra-vars` có độ ưu tiên cao nhất trong các nguồn biến, nên giá trị từ `-e` có thể ghi đè biến `vars` trong play. Đó là lý do ngay cả một playbook có mặc định hợp lệ vẫn cần xác thực giá trị hiệu lực tại thời điểm chạy.

## 9. Biến đến từ facts, register và set_fact

Không phải mọi biến đều đến từ file YAML. Một số biến chỉ có sau khi Ansible thực hiện bước nhất định.

### 9.1. Facts của hệ điều hành

Nếu playbook có `gather_facts: false`, không nên giả định `ansible_facts['os_family']` đã có. Có thể viết điều kiện an toàn:

```yaml
- name: Chi mo ta he Dieu hanh Debian
  ansible.builtin.debug:
    msg: "Ho Dieu hanh Debian"
  when: (ansible_facts | default({})).get('os_family', '') == 'Debian'
```

Nếu dữ liệu OS là **bắt buộc** cho một tác vụ quản lý package, nên bật `gather_facts: true` hoặc gọi `ansible.builtin.setup` trước, rồi xác thực đúng fact cần dùng. Không nên mặc định chọn một OS và tiến hành thay đổi nếu fact vắng mặt.

Ví dụ thay đổi tác vụ theo hệ điều hành:

```yaml
- name: Chay rieng tren Debian family
  ansible.builtin.debug:
    msg: "Se dung cac module phu hop voi Debian"
  when:
    - ansible_facts is defined
    - "'os_family' in ansible_facts"
    - ansible_facts['os_family'] == 'Debian'
```

Ví dụ này chỉ in mô tả; trong playbook thực, module package hoặc role chuyên biệt cần phụ thuộc đúng facts và compatibility của managed node.

### 9.2. register có thể tồn tại ngay cả khi task đã skipped

Một task `register` dùng để lưu kết quả:

```yaml
- name: Kiem tra kernel neu duoc yeu cau
  ansible.builtin.command: uname -s
  register: kernel_probe
  changed_when: false
  when: run_kernel_probe | default(false) | bool

- name: In kernel neu command thuc su da chay
  ansible.builtin.debug:
    msg: "{{ kernel_probe.stdout }}"
  when: >-
    kernel_probe is defined
    and not (kernel_probe.skipped | default(false))
    and kernel_probe.stdout is defined
```

Ví dụ này dành cho managed node POSIX có lệnh `uname`. Khi task đầu bị `skipped`, biến `kernel_probe` **có thể vẫn tồn tại** với metadata như `skipped: true`, nhưng không có `stdout`. Vì vậy, **`kernel_probe is defined` chưa đủ** để truy cập `kernel_probe.stdout`.

Khi cần phân biệt task đã thành công, còn có thể kiểm tra `kernel_probe is succeeded` trong bối cảnh phù hợp. Không dùng `stdout` của một lệnh chưa chạy hoặc lỗi mà không xét trạng thái.

### 9.3. set_fact chỉ sẵn sàng sau khi được tạo

```yaml
- name: Tao bien tinh toan neu du dieu kien
  ansible.builtin.set_fact:
    selected_port: "{{ app_port | int }}"
  when: app_port is defined

- name: In port neu da duoc gan
  ansible.builtin.debug:
    msg: "Port={{ selected_port }}"
  when: selected_port is defined
```

Nếu `app_port` không tồn tại, task `set_fact` được bỏ qua và `selected_port` có thể vẫn undefined. Task sau nhờ `is defined` sẽ bỏ qua an toàn.

Nếu `selected_port` cần tồn tại bắt buộc cho bước triển khai, hãy dùng `assert` để fail thay vì bỏ qua. Khi nhiều nguồn biến trùng tên, cần nhớ `--extra-vars` có thể ghi đè cả biến do `set_fact` tạo; hãy chọn tên biến tính toán riêng nếu cần tránh xung đột.

## 10. Điều kiện trên block, import và include

Các task liên quan có thể được đặt trong `block` để chia sẻ điều kiện:

```yaml
- name: Nhom tac vu tuy chon khi co feature
  when: feature_enabled | default(false) | bool
  block:
    - name: Buoc thu nhat
      ansible.builtin.debug:
        msg: "Step 1"

    - name: Buoc thu hai
      ansible.builtin.debug:
        msg: "Step 2"
```

Điều kiện của `block` được áp dụng cho các task trong block. Nó không biến `block` thành một module riêng; mỗi task vẫn được đánh giá điều kiện phù hợp.

**Phân biệt quan trọng khi tái sử dụng task file:**

- `import_tasks` là **nhập tĩnh**. Điều kiện `when` đặt trên import có thể được **kế thừa vào từng task được nhập**, nên nếu các task bên trong làm thay đổi giá trị điều kiện thì những task sau có thể bị skip.
- `include_tasks` là **include động**. Điều kiện `when` trên include quyết định có include file hay không tại thời điểm đó; nó không tự áp dụng như một điều kiện lặp lại cho từng task con sau khi include.

Ví dụ cấu trúc:

```yaml
- name: Include nhom task neu co cau hinh
  ansible.builtin.include_tasks: optional-tasks.yml
  when: optional_config is defined
```

Nếu `optional-tasks.yml` chứa các tham chiếu tới biến lồng nhau khác, cần tiếp tục kiểm tra biến ngay trong task tương ứng. Đừng coi điều kiện trên include là bảo vệ tự động mọi biểu thức trong file đó.

Lưu ý khi import/include: phạm vi biến, cách kế thừa điều kiện và thứ tự thực thi là những yếu tố quan trọng khi tổ chức roles và collections; kiểm tra logic với task đơn giản trước khi trộn vào quy trình triển khai thật.

## 11. Quy tắc thiết kế điều kiện cho playbook dễ bảo trì

Một playbook rõ ràng thường phân loại biến thành **bắt buộc** hoặc **tùy chọn** trước khi viết điều kiện.

| Trường hợp | Cách viết ưu tiên | Lý do |
| --- | --- | --- |
| Biến bắt buộc | `assert: that: - release_version is defined` | Báo lỗi sớm, rõ ràng |
| Feature flag tùy chọn | `when: feature_enabled \| default(false) \| bool` | Mặc định tắt khi thiếu |
| Field tùy chọn của dictionary | `when: config is defined and config.port is defined` | Tránh tham chiếu undefined |
| List có thể không được khai báo | `loop: "{{ items \| default([]) }}"` | Loop nhận list rỗng khi thiếu |
| Chỉ xử lý item được bật | `when: item.enabled \| default(false) \| bool` | Điều kiện theo từng item |
| Nhiều điều kiện đồng thời | Danh sách `when` hoặc `and` | Dễ đọc và kiểm thử |
| Một trong hai điều kiện đủ | `or` trong cùng biểu thức | Tránh nhầm list when là OR |
| Cần dùng fact OS | Thu thập facts rồi kiểm tra có khóa | Không suy đoán khi facts vắng |
| Biến có thể false/null/rỗng | Kết hợp `is defined` với kiểm tra giá trị/kiểu | Tồn tại không đồng nghĩa hợp lệ |

Một số nguyên tắc vận hành:

1. **Đặt điều kiện kiểm tra ngay trước chỗ sử dụng biến.** Khi task dài hoặc có nhiều nguồn dữ liệu, một `assert` ở đầu play có thể được kết hợp với kiểm tra tại task nếu biến được tạo sau đó.
2. **Dùng `default` cho giá trị tùy chọn; dùng `assert` cho giá trị bắt buộc.** Nếu cấu hình thiếu có thể gây triển khai sai, bỏ qua task âm thầm là hành vi khó phát hiện.
3. **Giữ kiểu dữ liệu đúng.** JSON/YAML có thể truyền boolean/số/list thật, còn `key=value` từ `-e` thường tạo chuỗi.
4. **Không đánh giá thuộc tính con trước khi kiểm tra cha.** Với dữ liệu lồng nhau, dùng `and`, `is mapping` hoặc `get` theo ngữ cảnh.
5. **Không coi check mode là cơ chế xác thực đầy đủ.** `--check`/`--diff` giúp xem trước nhưng không thay thế điều kiện đúng, validation và kiểm thử môi trường.
6. **Tránh in secret trong output của điều kiện.** Dùng Ansible Vault hoặc hệ thống quản lý bí mật; với task có dữ liệu nhạy cảm, xem xét `no_log: true` và không dump toàn bộ `hostvars`.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `'feature_enabled' is undefined` | Tham chiếu trực tiếp biến tùy chọn | Dùng `is defined` hoặc `default(false)` |
| `'dict object' has no attribute 'port'` | Thiếu khóa trong dictionary | Kiểm tra từng mức hoặc dùng `get` |
| `when: "{{ condition }}"` có warning | Đặt dấu ngoặc Jinja2 ở nơi không cần | Viết trực tiếp biểu thức |
| `when` có hai dòng nhưng task không chạy | Danh sách `when` kết hợp AND | Dùng `or` trong một biểu thức nếu muốn một trong hai |
| `when: flag` chạy dù flag được truyền `false` | `flag` là chuỗi không rỗng từ `-e key=value` | Truyền JSON/YAML boolean; dùng `| bool` khi phù hợp |
| `is defined` đúng nhưng task lỗi khi dùng biến | Biến được khai báo `null`, rỗng hoặc sai kiểu | Thêm `is not none`, `is mapping`, `is string`, validation |
| Vòng lặp lỗi dù có `when: items is defined` | Biểu thức `loop` đã cần đánh giá trước `when` | `loop: "{{ items \| default([]) }}"` |
| Loop bị skip hết khi thiếu `enabled` | Flag tùy chọn mặc định false | Kiểm tra chính sách: thiếu có nên mặc định tắt hay fail? |
| `register is defined` nhưng không có `stdout` | Task nguồn bị skipped | Kiểm tra `skipped`/`stdout is defined` trước khi truy cập |
| Không có facts OS | `gather_facts: false` hoặc chưa chạy setup | Thu thập facts, kiểm tra các khóa cần thiết |
| Dictionary không có giá trị dự kiến | Nguồn biến ưu tiên cao hơn ghi đè | Xem variable precedence, kiểm tra hiệu lực tại task |
| Thêm `--check` nhưng task chẩn đoán không chạy | Module có khả năng check mode riêng | Đọc tài liệu module; không dùng check mode làm phép thử duy nhất |

Cách chẩn đoán:

1. Kiểm tra **tên biến và nguồn**: inventory, play vars, host vars, role defaults, `register`, `set_fact`, extra vars.
2. Xác định **kiểu dữ liệu và giá trị hiệu lực tại task** bằng `type_debug` hoặc `debug` có kiểm soát, chỉ với biến không nhạy cảm.
3. Chia biểu thức dài thành các kiểm tra **tồn tại → kiểu → giá trị**, thử bằng `assert` hoặc `debug`.
4. Với loop, kiểm tra biểu thức `loop` trước khi xem logic `when` của từng item.
5. Dùng `--list-hosts` và chạy trên một host/lab thích hợp trước khi mở rộng tác vụ thay đổi trạng thái.

## 13. Bài tập tự luyện

### Bài tập 1: dự đoán trạng thái

Cho các biến:

```yaml
feature_enabled: false
retry_count: 0
app_config:
  name: orders
  port: null
components: []
```

Hãy dự đoán:

| Biểu thức | Đúng/sai dự kiến | Giải thích |
| --- | --- | --- |
| `feature_enabled is defined` | True | Boolean false vẫn là biến đã khai báo |
| `feature_enabled is undefined` | False | Biến có tồn tại |
| `retry_count \| default(3) == 0` | True | `default(3)` không thay số 0 |
| `app_config.port is defined` | True | Khóa có tồn tại, dù giá trị null |
| `app_config.port is not none` | False | Giá trị null |
| `components \| length == 0` | True | List rỗng |
| `missing_var \| default(false) \| bool` | False | Undefined được thay bằng false |

Tự thay các giá trị bằng `null`, `""`, `true` hoặc chuỗi `"false"` và giải thích thay đổi.

### Bài tập 2: vòng lặp với biến tùy chọn

Chỉnh `components` trong file `check-optional.yml`:

1. Thêm một component `gateway` có `enabled: true` và `port: 8088`.
2. Thêm một component `cache` không có `enabled`.
3. Đổi `metrics.enabled` thành `true`.
4. Chạy lại playbook, dự đoán những item nào `ok` hoặc `skipped`.
5. Bỏ hoàn toàn khai báo `components` trong playbook và quan sát tác vụ loop (nếu biến này không đến từ nguồn khác, `default([])` sẽ cho list rỗng). Sửa bước `assert` nếu bạn chủ định cho phép danh sách vắng mặt.

### Bài tập 3: bắt buộc cấu hình an toàn

Viết điều kiện để một task chỉ chạy khi:

- `deploy_env` đã được định nghĩa và bằng `production`;
- `release_version` là chuỗi không rỗng;
- `approval_granted` là boolean true, mặc định false nếu chưa được định nghĩa.

Tham khảo:

```yaml
- name: Kiem tra dau vao production
  ansible.builtin.assert:
    that:
      - deploy_env is defined
      - deploy_env == 'production'
      - release_version is defined
      - release_version is string
      - (release_version | trim | length) > 0
      - approval_granted is defined
      - approval_granted is boolean
      - approval_granted
    fail_msg: "Thieu dieu kien trien khai production."
```

Ví dụ chọn chính sách **bắt buộc có biến approval kiểu boolean**, nên biến thiếu gây fail. Nếu muốn mặc định false mà vẫn cho phép task bị skip thay vì fail, dùng `when: approval_granted | default(false) | bool` và tách validation bắt buộc ra task khác. Đây là **hai yêu cầu nghiệp vụ khác nhau**.

### Câu hỏi tự kiểm tra

1. `when: feature is defined` khác `when: feature | default(false) | bool` như thế nào?
2. Khi biến đã khai báo `null`, `is defined` trả về gì?
3. Vì sao `default(false, true)` có thể gây nhầm lẫn nếu `false` là giá trị được cấu hình có chủ đích?
4. Tại sao danh sách nhiều điều kiện `when` tương đương AND chứ không phải OR?
5. Khi nào nên dùng `assert` thay vì `when` để phát hiện thiếu biến?
6. Vì sao `when: items is defined` chưa đủ để bảo vệ một `loop: "{{ items }}"`?
7. Với dictionary lồng nhau, làm thế nào để tránh truy cập một khóa con khi khóa cha chưa có?
8. Vì sao biến `register` có thể tồn tại dù task nguồn bị bỏ qua?
9. Điều gì có thể xảy ra khi dùng `when: flag` với chuỗi `"false"` từ extra vars?
10. Khi nhiều host dùng chung playbook, kiểm tra điều kiện và dữ liệu input giúp ngăn lỗi triển khai thế nào?

**Tiêu chí hoàn thành:** Bạn đọc được biểu thức `when`, biết phân biệt undefined/null/false/rỗng, kết hợp điều kiện với vòng lặp an toàn, và chủ động kiểm tra những biến bắt buộc trước khi playbook thay đổi cấu hình thật.

## Tài liệu tham khảo

- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Filters: providing default values](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — ansible.builtin.debug](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

