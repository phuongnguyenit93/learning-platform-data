# Kiểm tra kiểu và ràng buộc đầu vào bằng `assert`

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Sử dụng module `ansible.builtin.assert` để kiểm tra biến đầu vào trước khi chạy các task thay đổi cấu hình.
- Phân biệt **biến đã được khai báo**, **biến có kiểu phù hợp** và **biến đáp ứng quy tắc nghiệp vụ**.
- Áp dụng các test Jinja2 như `is defined`, `is string`, `is integer`, `is boolean`, `is mapping`, `is sequence` cùng phép so sánh và biểu thức chính quy.
- Kiểm tra miền giá trị, chuỗi, danh sách, dictionary và quan hệ phụ thuộc giữa các tham số.
- Chẩn đoán lỗi do YAML, `--extra-vars`, ép kiểu và thứ tự ưu tiên biến gây ra.
- Thiết kế bước xác thực đầu vào sớm trong `pre_tasks` hoặc role để vận hành nhiều host Ansible nhất quán hơn.

## 1. Vì sao cần kiểm tra đầu vào trước khi chạy playbook?

Trong tự động hóa cấu hình hạ tầng, playbook thường nhận biến từ inventory, `group_vars`, `host_vars`, role defaults, file biến hoặc `--extra-vars`. Cùng một playbook có thể triển khai ứng dụng lên hàng chục máy, mỗi môi trường dùng giá trị riêng.

Ví dụ một playbook quản lý dịch vụ nhận các tham số:

| Biến | Giá trị hợp lệ kỳ vọng | Nếu đầu vào sai |
| --- | --- | --- |
| `app_port` | Số nguyên từ 1 đến 65535 | Dịch vụ không thể bind cổng hoặc mở nhầm cổng |
| `replica_count` | Số nguyên từ 1 đến 10 | Tạo quá ít hoặc quá nhiều instance |
| `enable_tls` | Boolean `true`/`false` | Nhầm chuỗi `"false"` với giá trị Boolean |
| `deploy_env` | Một trong `dev`, `staging`, `production` | Triển khai sai môi trường hoặc chọn nhánh logic không mong muốn |
| `allowed_regions` | Danh sách không rỗng, các phần tử thuộc tập cho phép | Phân bổ tài nguyên sang vùng ngoài chính sách |

Nếu biến `app_port` bị ghi thành `"8080"` (chuỗi) thay vì `8080` (số nguyên), một số module hoặc template có thể tự chuyển kiểu; module khác lại báo lỗi khi chạy. Kết quả phụ thuộc nơi biến được sử dụng, khiến sự cố xuất hiện muộn và khó kiểm tra.

**`ansible.builtin.assert` giúp playbook dừng với thông báo rõ ràng khi đầu vào không đáp ứng điều kiện.** Thay vì bắt đầu cài gói, tạo thư mục hoặc sửa tệp rồi mới phát hiện biến sai, ta xác thực cấu hình trước các tác vụ có tác động.

```text
Inventory / group_vars / host_vars / vars_files / extra_vars
                           |
                           v
                  Du lieu bien dau vao
                           |
                           v
              ansible.builtin.assert
                 /                 \
              PASS                 FAIL
               |                     |
               v                     v
      Thuc hien task       Dung host co loi, bao
      cau hinh tiep         ro rang buoc khong dat
               |
               v
         Doc PLAY RECAP
```

Lưu ý: `assert` là một lớp kiểm tra **điều kiện do người viết định nghĩa**. Nếu điều kiện thiếu hoặc sai, `assert` vẫn có thể thành công dù giá trị chưa phù hợp với yêu cầu thực. Nó cũng không thay thế kiểm thử kết nối, quyền truy cập, sự tồn tại của tài nguyên hoặc kiểm thử ứng dụng.

## 2. Cú pháp cơ bản của `ansible.builtin.assert`

Ví dụ kiểm tra hai biến được định nghĩa trong play:

```yaml
---
- name: Kiem tra tham so cau hinh
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_port: 8080
    deploy_env: staging

  tasks:
    - name: Xac nhan du lieu hop le
      ansible.builtin.assert:
        that:
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - deploy_env in ['dev', 'staging', 'production']
        fail_msg: "Thong so trien khai khong hop le."
        success_msg: "Da xac thuc cac tham so trien khai."
        quiet: true
```

Trong task trên:

- `that` nhận **một danh sách biểu thức điều kiện**. Tất cả biểu thức cần đánh giá là đúng để task thành công.
- `fail_msg` là thông báo khi điều kiện không đạt; dùng lời giải thích hữu ích cho người vận hành.
- `success_msg` là thông báo tùy chọn khi các điều kiện hợp lệ.
- `quiet: true` giảm thông tin chi tiết của các biểu thức thành công trong kết quả.

Biểu thức trong `that` sử dụng cú pháp điều kiện của Ansible/Jinja2, **không cần bao quanh bằng `{{ ... }}`**. Nếu viết điều kiện dài hoặc chứa dấu nháy, ký tự đặc biệt, hãy đặt toàn bộ biểu thức trong chuỗi YAML:

```yaml
- name: Kiem tra ten ung dung
  ansible.builtin.assert:
    that:
      - "app_name is string and app_name is match('^[a-z][a-z0-9-]{2,39}$')"
    fail_msg: "app_name phai dai 3-40 ky tu, chu thuong, so hoac dau gach ngang."
```

FQCN `ansible.builtin.assert` làm rõ module thuộc `ansible-core`. Module này là một action plugin xử lý phần đánh giá điều kiện trên **control node**, với ngữ cảnh biến của host đang được xử lý. Bản thân task `assert` không yêu cầu module Python chạy trên máy đích; tuy nhiên, các task khác trong play như `gather_facts` hoặc tác vụ cấu hình vẫn có thể cần kết nối. Vì vậy, `gather_facts: false` và việc đặt assert ở đầu play giúp thực hiện kiểm tra đầu vào mà chưa cần tương tác với máy đích.

### Kết quả thành công và thất bại

Với các giá trị hợp lệ, task thường hiện:

```text
TASK [Xac nhan du lieu hop le] ***************************************
ok: [localhost]
```

Khi một điều kiện sai, ví dụ `app_port` vượt quá 65535, đầu ra có thể tương tự:

```text
TASK [Xac nhan du lieu hop le] ***************************************
fatal: [localhost]: FAILED! => {
    "assertion": "app_port <= 65535",
    "changed": false,
    "evaluated_to": false,
    "msg": "Thong so trien khai khong hop le."
}
```

Định dạng chính xác phụ thuộc callback plugin và phiên bản Ansible. `assert` không thực hiện thay đổi cấu hình; khi kiểm tra thành công, task thường có `changed: false`. Khi điều kiện không đạt, host bị lỗi theo cơ chế xử lý task thông thường, giúp phát hiện vấn đề trước khi thực hiện việc có thể gây tác động.

## 3. Ba lớp kiểm tra: tồn tại, kiểu và ràng buộc

Một biến được xem là phù hợp khi đáp ứng cả ba câu hỏi.

### 3.1. Biến có được định nghĩa không?

Sử dụng test `is defined` hoặc `is not defined`:

```yaml
- name: Dam bao da cung cap ma moi truong
  ansible.builtin.assert:
    that:
      - deploy_env is defined
    fail_msg: "Thieu bien deploy_env trong cau hinh."
```

`is defined` chỉ kiểm tra biến có tồn tại trong ngữ cảnh hay không. Nó **không bảo đảm biến có giá trị hữu ích**. Ví dụ:

```yaml
deploy_env: null
```

Biến vẫn được định nghĩa nhưng có giá trị `null` (Jinja2: `none`). Có thể kiểm tra thêm:

```yaml
- name: Dam bao moi truong khong rong
  ansible.builtin.assert:
    that:
      - "deploy_env is defined and deploy_env is not none"
      - "deploy_env is string and (deploy_env | trim | length) > 0"
```

Trong ví dụ, điều kiện có `and` dùng cơ chế đánh giá ngắn mạch của Jinja2: nếu biến chưa được khai báo, nhánh sau của cùng biểu thức không cần truy cập giá trị.

Khi xác thực nhiều trường phụ thuộc vào một dictionary, nên **tách thành task kiểm tra cấu trúc trước**, rồi mới kiểm tra nội dung. Điều này làm thông báo lỗi dễ hiểu hơn và tránh tham chiếu tới khóa chưa tồn tại.

### 3.2. Biến có đúng kiểu không?

Các test Jinja2 thường gặp trong Ansible:

| Test | Điều xác nhận | Ví dụ hợp lệ | Lưu ý |
| --- | --- | --- | --- |
| `x is string` | Giá trị là chuỗi | `"deploy"` | `"8080"` là chuỗi dù trông như số |
| `x is integer` | Giá trị là số nguyên, không phải Boolean | `8080` | Phù hợp kiểm tra cổng và số lượng |
| `x is number` | Giá trị thuộc kiểu số | `3.5` | Rộng hơn `integer`; không đủ chặt cho số cổng |
| `x is boolean` | Giá trị Boolean | `true` hoặc `false` | Chuỗi `"true"` không phải Boolean |
| `x is mapping` | Giá trị dạng ánh xạ/dictionary | `{name: api}` | Kiểm tra khóa trước khi dùng `x['name']` |
| `x is sequence` | Giá trị có tính chất chuỗi phần tử | `[a, b]` | Cũng có thể đúng với chuỗi hoặc mapping; cần loại trừ |
| `x is none` | Giá trị là null | `null` | Khác với biến không được định nghĩa |
| `x is defined` | Biến có định nghĩa | `foo: null` | Không kiểm tra kiểu hoặc nội dung |

**Bẫy thường gặp với danh sách:** test `is sequence` một mình chưa bảo đảm đầu vào là danh sách YAML. Chuỗi cũng là một sequence. Khi yêu cầu một danh sách các khu vực, có thể dùng:

```yaml
- name: Kiem tra bien danh sach
  ansible.builtin.assert:
    that:
      - "allowed_regions is sequence"
      - "allowed_regions is not string"
      - "allowed_regions is not mapping"
      - "(allowed_regions | length) > 0"
    fail_msg: "allowed_regions phai la danh sach khong rong."
```

Đoạn này giả định `allowed_regions` đã được định nghĩa. Với đầu vào bên ngoài, nên thêm bước kiểm tra `is defined` trước khi truy cập.

### 3.3. Giá trị có nằm trong phạm vi cho phép không?

Kiểm tra kiểu chỉ là bước đầu. `app_port: -1` là số nguyên nhưng là cổng không hợp lệ. Một số lượng worker bằng `0` có thể là số nguyên nhưng không đáp ứng yêu cầu triển khai.

```yaml
- name: Kiem tra gioi han tai nguyen
  ansible.builtin.assert:
    that:
      - "app_port is integer and app_port >= 1 and app_port <= 65535"
      - "replica_count is integer and replica_count >= 1 and replica_count <= 10"
    fail_msg: "Cong hoac so replica nam ngoai gioi han cho phep."
```

Có thể viết gọn thành biểu thức so sánh chuỗi:

```yaml
- "app_port is integer and 1 <= app_port <= 65535"
```

Tuy nhiên, khi giải thích lỗi cho người dùng, việc chia thành các assertion nhỏ giúp xác định điều kiện thất bại rõ hơn.

## 4. Mẫu kiểm tra quan trọng trong thực tế

### 4.1. Giới hạn giá trị theo tập cho phép

Tránh chấp nhận chuỗi tùy ý cho tên môi trường:

```yaml
- name: Xac minh moi truong duoc ho tro
  ansible.builtin.assert:
    that:
      - "deploy_env is string"
      - "deploy_env in ['dev', 'staging', 'production']"
    fail_msg: "deploy_env chi duoc la dev, staging hoac production."
```

Nếu người nhập đặt `deploy_env: prodcution`, assertion thất bại ngay. Cách này phù hợp khi biến điều khiển task có mức ảnh hưởng cao như triển khai production.

### 4.2. Kiểm tra chuỗi: không rỗng, độ dài, định dạng

```yaml
- name: Xac minh service_name
  ansible.builtin.assert:
    that:
      - "service_name is string"
      - "(service_name | trim | length) >= 3"
      - "(service_name | trim | length) <= 40"
      - "service_name is match('^[a-z][a-z0-9-]*$')"
    fail_msg: "service_name phai dai 3-40 ky tu va dung chu thuong/so/dau '-'."
```

Trong ví dụ, `is match(...)` kiểm tra biểu thức chính quy. Ký hiệu `^` và `$` đặt giới hạn tại đầu/cuối chuỗi để tránh khớp một phần. Chính sách đặt tên là giả định của bài tập; dự án thật cần chọn tập ký tự và giới hạn phù hợp với đích sử dụng.

### 4.3. Kiểm tra kiểu Boolean

Một lỗi thường xuất hiện khi truyền biến qua CLI:

```yaml
enable_tls: "false"  # Chuoi
```

Dòng trên **không giống**:

```yaml
enable_tls: false    # Boolean
```

Dùng:

```yaml
- name: Chi chap nhan Boolean
  ansible.builtin.assert:
    that:
      - enable_tls is boolean
    fail_msg: "enable_tls phai la Boolean true/false, khong phai chuoi."
```

Test `is boolean` buộc người nhập cung cấp kiểu rõ ràng. Đừng chỉ dùng biểu thức `if enable_tls` để xác nhận kiểu; một chuỗi không rỗng có thể được coi là đúng trong logic điều kiện dù nội dung của nó là `"false"`.

### 4.4. Kiểm tra dictionary và khóa bắt buộc

Giả sử dịch vụ cần cấu hình:

```yaml
database:
  host: db01.internal.example
  port: 5432
```

Kiểm tra thành hai lớp:

```yaml
- name: Xac nhan database la mapping
  ansible.builtin.assert:
    that:
      - "database is defined and database is mapping"
    fail_msg: "database phai la mot dictionary."

- name: Xac nhan cac truong database
  ansible.builtin.assert:
    that:
      - "'host' in database"
      - "'port' in database"
      - "database['host'] is string and (database['host'] | length) > 0"
      - "database['port'] is integer and 1 <= database['port'] <= 65535"
    fail_msg: "database can host khong rong va port hop le."
```

Sử dụng `database['host']` thay vì `database.host` khi tên khóa có thể trùng tên phương thức/thuộc tính của dictionary. Task đầu giúp bảo đảm biến là mapping; task sau chỉ chạy nếu task đầu thành công.

### 4.5. Kiểm tra từng phần tử trong danh sách

Đầu vào:

```yaml
allowed_regions:
  - ap-southeast-1
  - ap-southeast-2
```

Giả sử đã kiểm tra đây là danh sách không rỗng, có thể dùng một assertion cho mỗi phần tử:

```yaml
- name: Kiem tra tung vung duoc su dung
  ansible.builtin.assert:
    that:
      - "item is string"
      - "item in ['ap-southeast-1', 'ap-southeast-2']"
    fail_msg: "Region duoc khai bao khong nam trong danh sach cho phep."
  loop: "{{ allowed_regions }}"
  loop_control:
    label: "{{ item }}"
```

Mỗi phần tử được xác nhận riêng. Với một danh sách lớn, log có thể dài; có thể dùng cách tổng hợp các giá trị không hợp lệ khi phù hợp. Đừng đưa bí mật vào `loop_control.label` hoặc `fail_msg`.

### 4.6. Kiểm tra điều kiện phụ thuộc giữa hai biến

Khi bật TLS, playbook phải nhận thêm đường dẫn chứng chỉ:

```yaml
- name: Rang buoc tham so TLS
  ansible.builtin.assert:
    that:
      - enable_tls is boolean
      - >-
        not enable_tls
        or (
          tls_cert_path is defined
          and tls_cert_path is string
          and (tls_cert_path | length) > 0
        )
    fail_msg: "Khi enable_tls=true, can cung cap tls_cert_path khong rong."
```

Nếu `enable_tls: false`, không bắt buộc truyền chứng chỉ; nếu `true`, biến chứng chỉ phải tồn tại và là chuỗi không rỗng. Assertion **chưa xác minh file chứng chỉ có thật hoặc hợp lệ**. Muốn kiểm tra tệp trên managed node cần dùng module phù hợp (ví dụ `ansible.builtin.stat`) và kiểm tra kết quả của module đó.

## 5. Bài thực hành hoàn chỉnh: kiểm tra cấu hình ứng dụng trước khi triển khai

Ví dụ này chạy trên `localhost`, không cần SSH đến máy từ xa và không sửa cấu hình hệ thống. Nó thể hiện cách dùng `pre_tasks` để kiểm tra đầu vào **trước khi chạy task nghiệp vụ**.

### 5.1. Tạo file `validate-app.yml`

```yaml
---
- name: Validate application variables before deployment
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app:
      name: demo-api
      port: 8080
      replicas: 2
      enable_tls: false
      tls_cert_path: null
      regions:
        - ap-southeast-1
        - ap-southeast-2

  pre_tasks:
    - name: Ensure app is defined as mapping
      ansible.builtin.assert:
        that:
          - "app is defined and app is mapping"
        fail_msg: "app phai la mapping chua cac truong cau hinh."

    - name: Validate required app fields and types
      ansible.builtin.assert:
        that:
          - "'name' in app and app['name'] is string"
          - "(app['name'] | length) >= 3"
          - "app['name'] is match('^[a-z][a-z0-9-]{2,39}$')"
          - "'port' in app and app['port'] is integer"
          - "1 <= app['port'] <= 65535"
          - "'replicas' in app and app['replicas'] is integer"
          - "1 <= app['replicas'] <= 10"
          - "'enable_tls' in app and app['enable_tls'] is boolean"
          - "'regions' in app and app['regions'] is sequence"
          - "app['regions'] is not string"
          - "app['regions'] is not mapping"
          - "(app['regions'] | length) > 0"
        fail_msg: "app khong dat rang buoc ten, port, replicas, TLS hoac regions."
        success_msg: "Cac truong app co kieu va gia tri hop le."
        quiet: true

    - name: Validate TLS dependency
      ansible.builtin.assert:
        that:
          - >-
            not app['enable_tls']
            or (
              'tls_cert_path' in app
              and app['tls_cert_path'] is string
              and (app['tls_cert_path'] | length) > 0
            )
        fail_msg: "Bat TLS can tls_cert_path la chuoi khong rong."

    - name: Validate allowed regions
      ansible.builtin.assert:
        that:
          - "item is string"
          - "item in ['ap-southeast-1', 'ap-southeast-2']"
        fail_msg: "app.regions chua mot gia tri khong duoc ho tro."
      loop: "{{ app['regions'] }}"
      loop_control:
        label: "{{ item }}"

  tasks:
    - name: Report that validation has passed
      ansible.builtin.debug:
        msg: >-
          app={{ app['name'] }},
          port={{ app['port'] }},
          replicas={{ app['replicas'] }},
          tls={{ app['enable_tls'] }}
```

Các điểm cần nắm:

- `pre_tasks` chạy trước phần `tasks`, nên nếu một assertion thất bại, task thông báo ở cuối sẽ không chạy trên host đó theo cơ chế xử lý lỗi mặc định.
- Kiểm tra cấu trúc `app` trước, sau đó mới đọc các khóa của mapping.
- Số nguyên, Boolean, chuỗi và danh sách được kiểm tra theo **kiểu dữ liệu gốc**, rồi mới xét phạm vi.
- Kiểm tra TLS thể hiện ràng buộc liên trường: `enable_tls=true` kéo theo yêu cầu `tls_cert_path`.
- Vòng lặp kiểm tra từng region; chỉ sau khi danh sách đạt kiểm tra kiểu/không rỗng mới thực hiện vòng lặp.
- Task `debug` cuối bài chỉ hiển thị thông tin mẫu, không triển khai ứng dụng.

### 5.2. Chạy kiểm tra thành công

```bash
ansible-playbook -i 'localhost,' validate-app.yml --syntax-check
ansible-playbook -i 'localhost,' validate-app.yml
```

Dấu phẩy ở `'localhost,'` biểu thị inventory dạng danh sách host inline. Mẫu playbook đã cấu hình `connection: local` và `gather_facts: false` nên không cần SSH tới máy khác.

Một đầu ra được rút gọn:

```text
TASK [Ensure app is defined as mapping] *****************************
ok: [localhost]

TASK [Validate required app fields and types] ***********************
ok: [localhost]

TASK [Validate TLS dependency] **************************************
ok: [localhost]

TASK [Validate allowed regions] *************************************
ok: [localhost] => (item=ap-southeast-1)
ok: [localhost] => (item=ap-southeast-2)

TASK [Report that validation has passed] ****************************
ok: [localhost]

PLAY RECAP **********************************************************
localhost : ok=6 changed=0 unreachable=0 failed=0 skipped=0
```

Đây là đầu ra minh họa: số lượt `ok` trong recap có thể phản ánh cách callback tổng hợp một task có loop, nên đừng dùng đúng một con số ở đây làm tiêu chí kiểm thử. Điều cần quan sát là **không có assertion thất bại** và task thông báo chỉ chạy sau khi tất cả ràng buộc hợp lệ.

### 5.3. Tạo đầu vào sai kiểu để kiểm tra fail sớm

Tạo `invalid-app.yml`:

```yaml
---
app:
  name: demo-api
  port: "8080"   # Sai kieu: string, khong phai integer
  replicas: 2
  enable_tls: false
  tls_cert_path: null
  regions:
    - ap-southeast-1
```

Chạy:

```bash
ansible-playbook -i 'localhost,' validate-app.yml \
  --extra-vars @invalid-app.yml
```

Biến `app` từ `--extra-vars` có độ ưu tiên cao hơn `vars` trong play và **ghi đè giá trị `app` của bài thực hành**. Kiểm tra kiểu `app['port'] is integer` sẽ trả false, vì giá trị trong dấu nháy là chuỗi.

Lỗi điển hình:

```text
fatal: [localhost]: FAILED! => {
    "assertion": "'port' in app and app['port'] is integer",
    "evaluated_to": false,
    "msg": "app khong dat rang buoc ten, port, replicas, TLS hoac regions."
}
```

Sửa `port: "8080"` thành `port: 8080` rồi chạy lại. Nếu các trường khác hợp lệ, assertion sẽ thành công.

### 5.4. Thử thêm ba kiểu lỗi

Có thể chỉnh lần lượt `invalid-app.yml` (giữ các trường còn lại hợp lệ) để quan sát:

| Thay đổi đầu vào | Điều kiện bị vi phạm | Kết quả mong đợi |
| --- | --- | --- |
| `port: 70000` | `1 <= port <= 65535` | Assertion về khoảng cổng thất bại |
| `enable_tls: "false"` | `is boolean` | Assertion về kiểu Boolean thất bại |
| `regions: []` | Danh sách phải không rỗng | Assertion về số phần tử thất bại |
| `enable_tls: true` và `tls_cert_path: null` | Bật TLS cần đường dẫn chứng chỉ | Assertion ràng buộc liên trường thất bại |
| `regions: [ap-southeast-9]` | Region không nằm trong tập cho phép | Assertion trong vòng lặp thất bại |

Mỗi lần chỉ nên thay một giả định để hiểu vì sao giá trị bị từ chối. Kết thúc bài tập, xóa hoặc sửa các tệp đầu vào thử nghiệm theo nhu cầu của bạn.

## 6. Vì sao nguồn biến có thể làm kiểu dữ liệu thay đổi?

Ansible nhận biến từ nhiều nơi. Nội dung trông giống nhau khi in ra màn hình có thể mang kiểu dữ liệu khác nhau.

### 6.1. YAML giữ được khác biệt giữa chuỗi, số và Boolean

```yaml
app_port: 8080            # Integer
app_port_as_text: "8080"  # String
enable_tls: false         # Boolean
tls_as_text: "false"      # String
regions:                  # List
  - ap-southeast-1
database:                 # Mapping
  host: db01
  port: 5432
empty_value: null         # None/null
```

Trong những trường hợp yêu cầu kiểu chặt chẽ, nên tránh biến số được đặt trong dấu nháy chỉ để dễ nhìn.

### 6.2. `--extra-vars key=value` thường tạo chuỗi

Ví dụ:

```bash
ansible-playbook -i 'localhost,' validate-app.yml \
  -e 'app_port=8080'
```

Dạng `key=value` của extra-vars thông thường đưa giá trị vào dưới dạng **chuỗi**. Vì vậy, `app_port` có thể là `"8080"`, không thỏa `is integer`.

Để giữ kiểu dữ liệu, ưu tiên file YAML/JSON:

```bash
ansible-playbook -i 'localhost,' validate-app.yml -e @config.yml
```

Với `config.yml`:

```yaml
app_port: 8080
enable_tls: false
```

File biến cho phép Ansible nạp giá trị có kiểu theo cú pháp YAML. Ngoài ra, dạng `-e` nhận đối tượng JSON/YAML đúng cấu trúc có thể giữ kiểu, nhưng quoting trên Bash, PowerShell và các môi trường CI khác nhau; file biến thường dễ review và tái sử dụng hơn.

**Thứ tự ưu tiên:** `--extra-vars` có ưu tiên rất cao trong hệ thống biến Ansible. Một biến hợp lệ trong `group_vars` vẫn có thể bị ghi đè bằng đầu vào không hợp lệ từ CLI. Do đó, việc kiểm tra cần dựa trên giá trị **sau khi Ansible áp dụng quy tắc ưu tiên**, tại thời điểm task chạy.

### 6.3. Dùng `type_debug` để quan sát kiểu thực tế

Trong một play thử nghiệm:

```yaml
- name: Xem kieu du lieu dau vao
  ansible.builtin.debug:
    msg:
      - "app_port type={{ app_port | ansible.builtin.type_debug }}"
      - "enable_tls type={{ enable_tls | ansible.builtin.type_debug }}"
```

`ansible.builtin.type_debug` là filter trả tên kiểu dữ liệu mà Ansible/Jinja2 đang thấy. Tên cụ thể có thể khác giữa các phiên bản hoặc dạng chuỗi đặc biệt (chẳng hạn chuỗi có đánh dấu unsafe), nên **không nên viết assertion bằng cách so sánh cứng tên kiểu trả về**. Để kiểm tra tính đúng đắn, dùng các test `is integer`, `is string`, `is boolean`, v.v.

Không dùng `debug` để in mật khẩu, khóa riêng hoặc token. Với biến nhạy cảm cần dùng Ansible Vault hoặc hệ thống quản lý secret, đồng thời kiểm soát logging và cân nhắc `no_log: true` ở task phù hợp.

### 6.4. Ép kiểu có thể che đầu vào sai

Một cách viết dễ gây lỗi:

```yaml
- name: Kiem tra cong sau khi ep kieu
  ansible.builtin.assert:
    that:
      - "(app_port | int) >= 1"
      - "(app_port | int) <= 65535"
```

Nếu người dùng vô tình cung cấp chuỗi `"8080"`, việc ép sang số có thể khiến assertion thành công dù đầu vào đã vi phạm hợp đồng kiểu. Với chuỗi không chuyển đổi được, filter có thể sử dụng giá trị fallback theo cách khó nhận ra nếu không kiểm soát.

Khi **hợp đồng đầu vào yêu cầu số nguyên**, nên kiểm tra bằng `app_port is integer` trước. Chỉ chuyển kiểu khi chính giao diện nhận đầu vào được thiết kế rõ ràng là chuỗi, và phải xác thực định dạng chuỗi đó trước khi chuyển. Ví dụ, một biến môi trường OS luôn được đọc dưới dạng chuỗi có thể cần bước kiểm tra số nguyên biểu diễn bằng chữ số rồi chuyển đổi có chủ đích.

Tương tự, `default(8080)` có thể hữu ích cho tham số tùy chọn, nhưng nếu `app_port` là **bắt buộc**, cung cấp default sẽ che việc không truyền tham số. Hãy phân biệt rạch ròi giữa giá trị bắt buộc và giá trị có mặc định được tài liệu hóa.

## 7. `assert` với inventory, group_vars, roles và nhiều host

### 7.1. Kiểm tra biến sau khi được gộp theo host

Một tổ chức có thể đặt:

```text
inventory/
  production/
    hosts.yml
    group_vars/
      all.yml
      web.yml
    host_vars/
      web01.yml
```

Ví dụ, `group_vars/web.yml` quy định `replica_count: 3`, còn `host_vars/web01.yml` đặt `replica_count: 20`. Nếu playbook có `assert` kiểm tra giới hạn tối đa 10, task sẽ phát hiện **giá trị hiệu lực trên `web01`**.

Dùng các lệnh kiểm tra inventory:

```bash
ansible-inventory -i inventory/production/hosts.yml --graph
ansible-inventory -i inventory/production/hosts.yml --host web01
```

Sau đó chạy playbook trên một host nhỏ trước:

```bash
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --limit web01 --check
```

`--check` giúp xem trước thay đổi đối với các module có hỗ trợ. `assert` vẫn đánh giá các biến đầu vào; tuy nhiên, check mode không có nghĩa mọi module và tài nguyên bên ngoài đều được mô phỏng đầy đủ.

### 7.2. Đặt kiểm tra ở `pre_tasks` để fail sớm

Với cấu hình quan trọng, cách đọc đơn giản là:

```yaml
---
- name: Validate before changing service configuration
  hosts: web
  gather_facts: false

  pre_tasks:
    - name: Validate service port
      ansible.builtin.assert:
        that:
          - "service_port is defined and service_port is integer"
          - "1 <= service_port <= 65535"
        fail_msg: "service_port phai la so nguyen tu 1 den 65535."

  tasks:
    - name: Gather facts after input validation
      ansible.builtin.setup:

    - name: Continue with deployment
      ansible.builtin.debug:
        msg: "Inputs passed; deployment tasks can follow here"
```

Ví dụ này minh họa vị trí kiểm tra. Khi dùng play thật, cần đảm bảo các biến có nguồn hợp lệ và hạn chế tác vụ có side effect trước bước kiểm tra. Nếu `pre_tasks` cần facts để xác thực, phải thu thập facts có chủ đích, và hiểu rằng bước thu thập đó có thể cần kết nối tới managed node.

### 7.3. Đặt kiểm tra trong role để ràng buộc áp dụng nhất quán

Nếu một role được tái sử dụng trong nhiều playbook, các task `assert` có thể nằm ở phần đầu của role hoặc phần validate inputs được import trước các tác vụ còn lại. Như vậy, mỗi nơi sử dụng role đều nhận cùng một hợp đồng cấu hình.

Các phiên bản Ansible hiện đại cũng có cơ chế **role argument specification** (ví dụ `meta/argument_specs.yml`) để mô tả và kiểm tra tham số role. Cơ chế đó hữu ích cho hợp đồng kiểu và tham số bắt buộc ở mức role. `assert` vẫn hữu ích để diễn đạt những ràng buộc **liên trường hoặc phụ thuộc nghiệp vụ**, như “nếu bật TLS thì phải có chứng chỉ”, “cổng không được trùng” hay “số replica nằm trong khoảng cho phép”.

### 7.4. Lưu ý khi dùng trên nhiều host

`assert` kiểm tra điều kiện trong **ngữ cảnh biến của từng host**. Nếu play nhắm tới 100 host, cùng một biểu thức có thể trả kết quả khác nhau do inventory, group vars hoặc host vars. Một host thất bại có thể bị dừng các task tiếp theo, trong khi host khác tiếp tục, theo chính sách xử lý lỗi của play.

Nếu điều kiện đầu vào là một quy tắc **chung cho toàn bộ đợt triển khai**, cần thiết kế việc xác thực trước các thay đổi trên toàn đội máy. Chẳng hạn có thể chạy một play kiểm tra cấu hình chung trên `localhost` trước, sau đó mới chạy play triển khai trên nhóm host đích; nếu cần kiểm tra riêng mỗi host, tiếp tục dùng assertion trong play nhắm host đó. Đừng mặc định rằng mọi host đều được xác thực thành công chỉ vì một host đã vượt qua `assert`.

## 8. Thông báo lỗi, bí mật và giới hạn của `assert`

Thông báo tốt giúp người vận hành sửa cấu hình, nhưng không tiết lộ giá trị nhạy cảm.

Ví dụ:

```yaml
- name: Validate production environment
  ansible.builtin.assert:
    that:
      - "deploy_env is defined and deploy_env in ['dev', 'staging', 'production']"
    fail_msg: "deploy_env phai la dev, staging hoac production."
    success_msg: "deploy_env hop le."
```

Không nên viết `fail_msg` in nguyên chuỗi kết nối database, mật khẩu, token API hay khóa riêng. Nếu buộc phải xác thực một secret, có thể kết hợp các tiêu chí không tiết lộ giá trị, quản lý bằng Ansible Vault hoặc credential store và áp dụng `no_log: true` phù hợp. Lưu ý `no_log` có thể làm mất chi tiết chẩn đoán trong log, nên hãy thiết kế thông báo lỗi an toàn ngay từ đầu.

**Những điều `assert` không tự làm được:**

- Không kết nối dịch vụ bên ngoài chỉ bằng cách kiểm tra kiểu của hostname hay URL.
- Không xác nhận cổng đang mở hoặc quyền SSH/sudo hợp lệ.
- Không bảo đảm một file chứng chỉ thực sự tồn tại chỉ vì đường dẫn là chuỗi.
- Không bảo đảm nội dung JSON, YAML hoặc template sau khi render tuân thủ schema ứng dụng nếu chưa có kiểm tra tương ứng.
- Không biến một playbook có task nguy hiểm thành an toàn; nếu assert đặt sau task thay đổi, nó có thể thất bại quá muộn.
- Không thay cho kiểm thử role, kiểm thử tích hợp, `--syntax-check` và kiểm tra thay đổi `--check --diff`.

Cần chọn công cụ theo mục tiêu: dùng `assert` cho **hợp đồng biến và logic**, `ansible-inventory` để xem biến inventory và host, module `stat`/`uri`/`wait_for` cho điều kiện tài nguyên phù hợp, và kiểm thử triển khai để xác minh hành vi thực tế.

## 9. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `is integer` thất bại dù in ra `8080` | Giá trị thực là chuỗi `"8080"` | Dùng `type_debug`; kiểm tra YAML quotes và cách truyền `-e` |
| `is boolean` thất bại với `"false"` | Người nhập tạo chuỗi thay vì Boolean | Sửa thành `false` không có dấu nháy trong YAML |
| Assertion báo biến chưa được định nghĩa | Sai tên biến, thiếu nguồn khai báo hoặc scope chưa phù hợp | Xem inventory, `group_vars`, `vars_files` và quy tắc precedence |
| `sequence` thành công với chuỗi | Chuỗi cũng là sequence | Kiểm tra thêm `is not string` và `is not mapping` |
| Truy cập `database['port']` báo lỗi undefined | Mapping không có khóa bắt buộc | Kiểm tra cấu trúc và khóa trước khi truy cập |
| Assertion thành công nhưng triển khai vẫn sai | Điều kiện thiếu, sai hoặc chỉ kiểm tra kiểu | Bổ sung ràng buộc phạm vi, liên trường và kiểm thử hành vi |
| Trong CI giá trị biến khác laptop | `--extra-vars`, inventory source, vars_files hoặc phiên bản môi trường khác | Kiểm tra nguồn và mức ưu tiên biến, dùng file YAML có kiểm soát |
| Log chứa credential khi assertion thất bại | In giá trị bí mật trong `fail_msg`, `debug` hoặc vòng lặp | Loại bỏ log nhạy cảm, dùng Vault/credential store và `no_log` phù hợp |

**Quy trình chẩn đoán gợi ý:**

1. Xác nhận biến nào và điều kiện nào thất bại.
2. Kiểm tra nguồn cung cấp biến và thứ tự ưu tiên, đặc biệt `--extra-vars`.
3. Kiểm tra kiểu bằng `type_debug` nếu biến không nhạy cảm.
4. Phân biệt lỗi cấu trúc (thiếu khóa, sai kiểu) với lỗi nghiệp vụ (ngoài khoảng, không thuộc tập cho phép).
5. Sửa dữ liệu đầu vào tại nguồn, chạy lại assertion; chỉ sau đó mới tiếp tục các bước cấu hình.

## 10. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1: dự đoán kết quả

Cho dữ liệu:

```yaml
app_port: "443"
replica_count: 0
enable_tls: "false"
deploy_env: production
allowed_regions: ap-southeast-1
```

Giả sử hợp đồng yêu cầu `app_port` là số nguyên 1–65535, `replica_count` là số nguyên 1–10, `enable_tls` là Boolean, `deploy_env` thuộc tập cho phép, `allowed_regions` là danh sách không rỗng.

Hãy dự đoán kết quả:

| Biến | Hợp lệ? | Lý do |
| --- | --- | --- |
| `app_port` | Không | `"443"` là chuỗi, sai kiểu |
| `replica_count` | Không | `0` ngoài khoảng 1–10 |
| `enable_tls` | Không | `"false"` là chuỗi, không phải Boolean |
| `deploy_env` | Có | `production` thuộc tập cho phép |
| `allowed_regions` | Không | Giá trị là chuỗi, không phải danh sách |

Sửa dữ liệu thành:

```yaml
app_port: 443
replica_count: 2
enable_tls: false
deploy_env: production
allowed_regions:
  - ap-southeast-1
```

### Bài tập 2: thêm ràng buộc mới

Trong `validate-app.yml`, bổ sung yêu cầu: nếu `replicas >= 5` thì phải đặt `enable_tls: true`. Một biểu thức tham khảo:

```yaml
- name: Require TLS when replicas are high
  ansible.builtin.assert:
    that:
      - "app['replicas'] < 5 or app['enable_tls']"
    fail_msg: "replicas >= 5 yeu cau enable_tls=true."
```

Biểu thức này giả định các task kiểm tra kiểu `replicas` và `enable_tls` đã chạy thành công trước đó. Trong bài thực hành, hãy thử `replicas: 5` với `enable_tls: false` rồi sửa thành `true` kèm đường dẫn chứng chỉ phù hợp để xem sự thay đổi kết quả.

### Bài tập 3: xác minh thứ tự ưu tiên biến

Trong file mặc định của play đặt `app.port: 8080`, rồi truyền một file qua `-e @invalid-app.yml` với `app.port: "8080"`. Quan sát assertion thất bại. Giải thích vì sao dữ liệu được khai báo trong `vars` của play không cứu được lỗi: **extra-vars có ưu tiên cao hơn**.

### Câu hỏi tự kiểm tra

**1. Có thể viết `that: ["{{ app_port > 0 }}"]` được không?**  
Trong `that` nên dùng trực tiếp biểu thức điều kiện, ví dụ `"app_port > 0"`, không cần cú pháp nội suy `{{ ... }}`.

**2. `is defined` khác `is not none` thế nào?**  
Một biến có thể được định nghĩa với giá trị `null`. `is defined` kiểm tra sự tồn tại; `is not none` kiểm tra giá trị khác null.

**3. Vì sao cần `is integer` trước khi dùng `1 <= port <= 65535`?**  
Để từ chối chuỗi, Boolean hoặc kiểu dữ liệu không phù hợp và tránh hành vi so sánh không có ý nghĩa.

**4. Biến `allowed_regions: "ap-southeast-1"` có thể thỏa `is sequence` không?**  
Có. Chuỗi cũng là sequence; phải loại trừ kiểu chuỗi và mapping khi hợp đồng yêu cầu danh sách.

**5. `ansible.builtin.assert` có làm thay đổi máy đích không?**  
Bản thân việc đánh giá điều kiện của assert không tạo thay đổi cấu hình. Các task khác trong play vẫn có thể kết nối và thay đổi tài nguyên, nên phải đặt bước kiểm tra trước chúng.

**6. Vì sao không nên dùng `| int` trên mọi đầu vào trước assertion?**  
Nó có thể chuyển một giá trị sai kiểu thành hợp lệ hoặc che lỗi nhập liệu. Nếu hợp đồng yêu cầu số nguyên, cần kiểm tra kiểu gốc.

**7. Có thể xác nhận file chứng chỉ tồn tại chỉ bằng `tls_cert_path is string` không?**  
Không. Điều kiện đó chỉ kiểm tra kiểu. Cần dùng kiểm tra tài nguyên thực tế như `ansible.builtin.stat` ở nơi tệp phải tồn tại.

**8. Nếu một host thất bại ở `pre_tasks`, các host còn lại có luôn dừng không?**  
Không nhất thiết. Mặc định kết quả được xử lý theo host; chính sách dừng cả play còn phụ thuộc cấu hình như `any_errors_fatal` và chiến lược thực thi.

## Tài liệu chính thức tham khảo

- [ansible.builtin.assert module — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): tham số `that`, `fail_msg`, `success_msg`, `quiet` và giá trị trả về.
- [Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): biểu thức `when`, kiểm tra điều kiện và cú pháp Jinja2.
- [Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): nguồn biến, phạm vi và cách dùng trong playbook.
- [Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): bộ lọc như `type_debug`, `int` và xử lý dữ liệu.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): mức ưu tiên `--extra-vars` và các nguồn cấu hình.
- [Role argument validation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html#role-argument-validation): định nghĩa hợp đồng tham số cho role.
- [Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): bảo vệ biến và dữ liệu nhạy cảm.
