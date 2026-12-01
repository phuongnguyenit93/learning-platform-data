# Chạy tác vụ gọi API tại control node hoặc máy được ủy quyền trong Ansible

## 1. Bài toán của Cloud và container

Không phải mọi tác vụ Ansible đều cần chạy trên máy có tên trong `hosts`. Khi triển khai ứng dụng lên đám mây hoặc nền tảng container, playbook có thể cần gọi **API quản lý** để tra cứu phiên bản phát hành, tạo tài nguyên cloud, cập nhật cấu hình Kubernetes hoặc kiểm tra trạng thái registry. Những API này thường được truy cập từ **control node** hay một **máy được ủy quyền** có mạng, công cụ và credential phù hợp, thay vì từ từng máy ứng dụng.

Ví dụ, inventory có 20 máy `appservers`, nhưng hệ thống chỉ cần hỏi API phát hành **một lần** để lấy bản ứng dụng đã duyệt. Nếu đặt task gọi API như task thông thường trong play có `hosts: appservers`, Ansible có thể gọi API đến 20 lần, mỗi lần từ một host khác nhau. Điều này vừa dư thừa, vừa đòi 20 máy có quyền và đường mạng ra API. Thiết kế phù hợp là tách bước tra cứu API trên control node khỏi bước áp dụng kết quả trên các máy đích.

Trong lộ trình quản lý cấu hình hạ tầng bằng Ansible, nội dung này kết nối kiến thức về **inventory, playbook, module, biến Jinja2, roles, collections và Vault** với vận hành Cloud và container: biết module chạy ở đâu, credential tồn tại ở đâu và thay đổi hạ tầng đi qua ranh giới quyền hạn nào.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **control node**, **managed host**, **delegated host** và dịch vụ API.
2. Dùng `hosts: localhost`, `connection: local` hoặc `delegate_to` để điều khiển vị trí thực thi tác vụ.
3. Dùng `ansible.builtin.uri` để truy vấn hoặc gửi yêu cầu HTTP API có xác thực và kiểm tra phản hồi.
4. Hiểu `run_once`, `serial`, `inventory_hostname`, `register`, `set_fact` và `delegate_facts` khi thực thi từ máy được ủy quyền.
5. Tích hợp kết quả API vào việc triển khai ứng dụng lên nhiều máy và dùng collections chuyên biệt cho cloud/container.
6. Bảo vệ token, hạn chế API call trùng lặp, dự báo tác động và chẩn đoán lỗi mạng hoặc quyền.

## 2. Những máy nào tham gia một lần chạy?

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Control node** | Máy chạy tiến trình `ansible-playbook`, đọc inventory và dựng task | Laptop DevOps, runner CI, execution environment của Controller/AWX |
| **Managed host** | Máy thuộc tập `hosts` mà play nhắm tới | `app01`, `app02`, VM Linux hoặc Windows |
| **Delegated host** | Máy thực sự nhận thực thi một task đã có `delegate_to` | `localhost`, máy trung gian `api_runner` có quyền gọi cloud API |
| **API endpoint** | Dịch vụ nhận yêu cầu HTTP/API từ nơi module chạy | API release, Kubernetes API server, AWS API, registry nội bộ |

```mermaid
flowchart LR
    C[Control node: ansible-playbook] --> T[Task trong playbook]
    T -->|Thường| H[Managed host: app01]
    T -->|delegate_to localhost| L[Control node chạy module]
    T -->|delegate_to api_runner| R[Máy được ủy quyền]
    L --> API[Cloud hoặc container API]
    R --> API
    H --> APP[Cấu hình ứng dụng trên host]
```

**Điểm mấu chốt:** `hosts` quyết định **những inventory host mà play áp dụng**, còn `delegate_to` thay đổi **nơi thực thi module của một task**. Dù task được ủy quyền, `inventory_hostname` vẫn là host gốc của lượt task, trừ khi bạn chủ động tham chiếu một biến khác. Khi không có `delegate_to`, module thông thường chạy tại từng host được chọn; những action/plugin có bản chất chạy trên controller là ngoại lệ cần xem tài liệu riêng.

Với `delegate_to: localhost`, tiến trình điều khiển tạo task nhưng module thực thi trong môi trường cục bộ của job. Trên **Automation Controller/AWX**, `localhost` thường là môi trường chạy job hoặc execution environment, **không phải** laptop của người kích hoạt. Với `delegate_to: api_runner`, module được truyền đến `api_runner` và chạy tại đó; đường mạng đến API, Python SDK và quyền filesystem cần tồn tại trên máy được ủy quyền.

Module `ansible.builtin.uri` trong các ví dụ nhắm tới host thực thi **POSIX** (Linux/macOS phù hợp). Nếu muốn gọi HTTP API **ngay trên một máy Windows**, xem module `ansible.windows.win_uri` và kết nối Windows tương ứng. Ủy quyền một task `ansible.builtin.uri` đến Windows host qua WinRM không biến module Linux thành module Windows.

## 3. Ba mẫu điều khiển vị trí thực thi

### 3.1. Một play riêng `hosts: localhost`

Khi tác vụ API có phạm vi toàn đợt triển khai (ví dụ lấy version duy nhất), cách rõ nhất là tạo một play chạy trên localhost:

```yaml
---
- name: Lay thong tin release tren control node
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  tasks:
    - name: Kiem tra ket noi den API
      ansible.builtin.uri:
        url: https://api.example.test/health
        method: GET
        status_code: 200
        validate_certs: true
      register: api_health
      changed_when: false
      check_mode: false
```

Nếu inventory không định nghĩa `localhost`, Ansible có thể tạo **implicit localhost** cho nhiều trường hợp sử dụng. Khai báo `connection: local` làm ý định rõ ràng: không SSH quay lại chính máy điều khiển. `become: false` tránh vô tình sử dụng quyền nâng cao do play hay môi trường kế thừa.

Trong một số môi trường Python virtualenv, khi khai báo kết nối local thủ công, có thể cần `ansible_python_interpreter: '{{ ansible_playbook_python }}'` để module sử dụng đúng interpreter đang chạy Ansible thay vì một bản Python mặc định khác. Task GET ở trên đặt `check_mode: false` để **vẫn thực hiện truy vấn đọc** trong lượt `--check`; chỉ làm điều này khi endpoint không gây thay đổi trạng thái.

Ưu điểm: một play localhost chỉ chạy tác vụ API một lần, tách rõ API khỏi các host ứng dụng, dễ truyền dữ liệu sang play sau qua `hostvars['localhost']`.

### 3.2. `delegate_to: localhost` trong play của managed hosts

Đôi khi mỗi host cần gửi trạng thái riêng tới một API, nhưng bản thân host không được truy cập API:

```yaml
---
- name: Bao cao tung host ve he thong quan ly
  hosts: appservers
  gather_facts: false
  tasks:
    - name: Gui ten host vao API tu control node
      ansible.builtin.uri:
        url: https://api.example.test/v1/host-reports
        method: POST
        body_format: json
        body:
          host: '{{ inventory_hostname }}'
          status: ready
        status_code: [200, 201, 202]
        validate_certs: true
      delegate_to: localhost
      become: false
```

Task này thực thi tại control node **một lần cho mỗi host** của play. Với 20 host, có thể có 20 yêu cầu API; điều đó phù hợp với báo cáo theo từng host nhưng không phù hợp với thao tác chỉ nên xảy ra một lần cho toàn môi trường. API ghi dữ liệu như ví dụ phải có cơ chế tránh tạo bản ghi trùng nếu playbook được chạy lại; `POST` không tự nhiên có tính idempotent.

### 3.3. `delegate_to: api_runner` trên máy trung gian

Một số tổ chức chỉ cho phép máy trong mạng quản trị gọi API cloud. Ta có thể định nghĩa host `api_runner` trong inventory với credential SSH và Python phù hợp rồi ủy quyền task:

```yaml
- name: Truy van API tu may quan tri trung gian
  ansible.builtin.uri:
    url: https://api.internal.example.test/v1/status
    method: GET
    validate_certs: true
    status_code: 200
  delegate_to: api_runner
  become: false
  register: delegated_api_result
  changed_when: false
```

`api_runner` phải được Ansible kết nối thành công; việc chỉ ghi tên trong `delegate_to` không tự mở một kết nối mạng trung gian hay tạo proxy. Task gọi API sử dụng **mạng từ `api_runner` đến endpoint**. Nếu delegated node cần thư viện Python/SDK, chúng phải được cài trong Python environment mà Ansible module sử dụng trên delegated node.

Một task được delegate vẫn thuộc **ngữ cảnh host gốc** về lịch thực thi và biến `inventory_hostname`. Vì vậy, nếu task ở trên nằm trong play `hosts: appservers`, Ansible vẫn có thể gọi API cho từng app server, chỉ khác rằng lời gọi xuất phát từ `api_runner`. Muốn API được gọi một lần toàn bộ, sử dụng play riêng cho `api_runner` hoặc thiết kế có `run_once` với những lưu ý ở mục 8.

## 4. `ansible.builtin.uri`: module chung để gọi REST API

`ansible.builtin.uri` gửi yêu cầu HTTP(S) **từ nơi module được thực thi**. Nó phù hợp để gọi API nội bộ hoặc các endpoint chưa có module Ansible chuyên biệt. Các tham số thường dùng:

| Tham số | Ý nghĩa | Ví dụ |
|---|---|---|
| `url` | Endpoint đầy đủ | `https://api.example.test/v1/releases` |
| `method` | HTTP verb | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` |
| `headers` | HTTP headers như `Accept`, `Authorization` | `Authorization: Bearer ...` |
| `body_format: json` | Tuần tự hóa `body` thành JSON; đặt Content-Type thích hợp | Gửi object trong body |
| `status_code` | Danh sách HTTP status được coi là hợp lệ | `[200, 201]` |
| `return_content` | Trả nội dung response khi cần | `true` |
| `validate_certs` | Xác thực chứng chỉ HTTPS | `true` |
| `timeout` | Giới hạn thời gian chờ yêu cầu | `30` giây |
| `url_username`, `url_password` | Basic Auth nếu API yêu cầu | Biến được bảo vệ |
| `force_basic_auth` | Gửi Basic Auth ngay từ đầu nếu cần | Chỉ bật khi endpoint tin cậy và yêu cầu |

Ví dụ API được bảo vệ bằng Bearer token:

```yaml
- name: Lay metadata phien ban ung dung da duoc duyet
  ansible.builtin.uri:
    url: https://api.example.test/v1/releases/demo-api/production
    method: GET
    headers:
      Accept: application/json
      Authorization: 'Bearer {{ release_api_token }}'
    status_code: 200
    return_content: true
    validate_certs: true
    timeout: 30
  delegate_to: localhost
  become: false
  register: release_response
  changed_when: false
  no_log: true
```

Nếu response có `Content-Type: application/json` hợp lệ, kết quả `uri` thường chứa dữ liệu đã giải mã JSON trong trường `release_response.json`; có thể kiểm tra `release_response.status`, `release_response.json.version` và các trường tài liệu API công bố. **Không mặc định mọi API đều trả JSON**, hoặc mọi lỗi sẽ kèm trường `json`; cần kiểm tra response schema trước khi truy cập trường lồng nhau.

`changed_when: false` diễn đạt rằng `GET` chỉ đọc thông tin. `no_log: true` ngăn thông tin token và nội dung response nhạy cảm xuất hiện trong output thông thường của Ansible. Không nên đặt `no_log` lên mọi task một cách mù quáng vì sẽ làm khó chẩn đoán; chỉ che các task có dữ liệu nhạy cảm và xuất ra kết quả đã làm sạch khi cần quan sát.

Đối với API trả về `404` cho tài nguyên chưa tồn tại, có thể chấp nhận `status_code: [200, 404]` và xử lý hai nhánh rõ ràng. Khi API trả `429`, `500`, `502` hoặc timeout, xem cơ chế retry/backoff, rate limit và tính idempotent của HTTP verb trước khi gửi lại yêu cầu.

## 5. Ví dụ đầy đủ: tra cứu release tại control node, triển khai trên nhiều máy

Tình huống: hệ thống API phát hành giữ metadata bản `demo-api` đã được duyệt cho production. API trả JSON theo hợp đồng giả định:

```json
{
  "version": "1.8.3",
  "sha256": "<chuỗi 64 ký tự hex SHA-256 của artifact đã phê duyệt>"
}
```

Đây là **dữ liệu minh họa**, không phải response có thật. Tên miền `example.test`, tên app, đường dẫn và inventory trong bài phải được thay bằng thông tin thật ở môi trường lab. Để giá trị checksum có ý nghĩa, endpoint này phải là **nguồn phát hành đã được xác thực, có quyền xuất bản kiểm soát**; không được lấy hash không rõ nguồn rồi xem đó là bằng chứng artifact an toàn.

Giả sử control node có kết nối tới API phát hành và máy ứng dụng có kết nối tới kho artifact HTTPS. Trong môi trường CI, token được cấp qua biến môi trường `RELEASE_API_TOKEN` từ secret store. Không đặt token trực tiếp vào repository.

### 5.1. Inventory

```yaml
# inventory.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
        app02.example.test:
          ansible_host: 192.0.2.11
```

Hai địa chỉ trên thuộc dải ví dụ dùng cho tài liệu. Chúng không phải máy chủ có thể kết nối để chạy bài lab trực tiếp.

### 5.2. Playbook gồm hai play

```yaml
# deploy-demo-api.yml
---
- name: Lay thong tin release da phe duyet tren control node
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  vars:
    ansible_python_interpreter: '{{ ansible_playbook_python }}'
    release_api_url: https://api.example.test/v1/releases/demo-api/production
    release_api_token: "{{ lookup('ansible.builtin.env', 'RELEASE_API_TOKEN') }}"

  tasks:
    - name: Xac nhan control node nhan duoc API token
      ansible.builtin.assert:
        that:
          - release_api_token | length > 0
        fail_msg: 'Chua co RELEASE_API_TOKEN tu secret store duoc phep'
      no_log: true

    - name: Doc release metadata tu API
      ansible.builtin.uri:
        url: '{{ release_api_url }}'
        method: GET
        headers:
          Authorization: 'Bearer {{ release_api_token }}'
          Accept: application/json
        status_code: 200
        return_content: true
        validate_certs: true
        timeout: 30
      register: release_response
      changed_when: false
      check_mode: false
      no_log: true

    - name: Kiem tra contract cua release metadata
      ansible.builtin.assert:
        that:
          - release_response.json is defined
          - release_response.json is mapping
          - release_response.json.version is defined
          - release_response.json.sha256 is defined
          - release_response.json.version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - release_response.json.sha256 is match('^[0-9A-Fa-f]{64}$')
        fail_msg: 'Release API tra ve metadata khong hop le'
      no_log: true

    - name: Luu gia tri release can trien khai cho play tiep theo
      ansible.builtin.set_fact:
        approved_release_version: '{{ release_response.json.version }}'
        approved_release_sha256: '{{ release_response.json.sha256 }}'

- name: Phan phoi cung mot release len nhom application servers
  hosts: appservers
  become: true
  gather_facts: false
  serial: 2
  vars:
    artifact_version: "{{ hostvars['localhost']['approved_release_version'] }}"
    artifact_sha256: "{{ hostvars['localhost']['approved_release_sha256'] }}"
    artifact_dir: /opt/demo-api/releases
    artifact_filename: "demo-api-{{ artifact_version }}.jar"

  tasks:
    - name: Tao thu muc luu release
      ansible.builtin.file:
        path: '{{ artifact_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Tai dung artifact va xac minh SHA-256
      ansible.builtin.get_url:
        url: 'https://artifacts.example.test/demo-api/{{ artifact_version }}/{{ artifact_filename }}'
        dest: '{{ artifact_dir }}/{{ artifact_filename }}'
        checksum: 'sha256:{{ artifact_sha256 }}'
        owner: root
        group: root
        mode: '0644'
        validate_certs: true

    - name: Tinh checksum cua file tren may dich
      ansible.builtin.stat:
        path: '{{ artifact_dir }}/{{ artifact_filename }}'
        checksum_algorithm: sha256
        get_checksum: true
      register: artifact_file

    - name: Xac nhan artifact duoc nhan dung
      ansible.builtin.assert:
        that:
          - artifact_file.stat.exists
          - artifact_file.stat.isreg
          - (artifact_file.stat.checksum | lower) == (artifact_sha256 | lower)
        fail_msg: 'Artifact tai may dich khong khop release da duyet'
```

Luồng vận hành:

1. **Play 1** chạy trên `localhost` duy nhất, kiểm tra token, gọi API metadata và xác thực cấu trúc JSON.
2. `set_fact` lưu `approved_release_version` và `approved_release_sha256` trên host `localhost` trong phiên thực thi playbook.
3. **Play 2** dùng `hostvars['localhost']` đọc đúng hai giá trị đó cho tất cả `appservers`. Không gọi API thêm một lần nữa cho từng host.
4. `get_url` được thực thi trên **mỗi managed host**, kiểm tra checksum trong lúc tải; `stat`/`assert` xác minh đường dẫn và tệp cuối cùng.
5. Playbook dừng sau bước chuẩn bị artifact. Việc kích hoạt service hoặc container mới chỉ nên được thực hiện ở một bước tiếp theo sau các kiểm tra và phê duyệt cần thiết.

**Giới hạn:** Ví dụ là một thiết kế minh họa, cần API trả đúng schema đã giả định và máy đích có quyền ghi, kết nối tới artifact registry. Trong thực tế, cần xử lý authentication của kho artifact, phiên bản Java, health check và rollback. Nếu play 1 lỗi thì play 2 không có dữ liệu cần thiết để chạy; không nên tự thay bằng một bản release không được duyệt.

## 6. Khi chỉ control node được phép ra Internet

Ở nhiều môi trường cloud riêng hoặc vùng production tách mạng, các máy ứng dụng không được phép truy cập kho bên ngoài. Khi đó, có thể **tải artifact một lần ở control node rồi chuyển qua Ansible**. Khác biệt quan trọng với ví dụ mục 5 là hướng truyền file:

| Thiết kế | Nơi thực sự tải | Nơi nhận file | Module phân phối |
|---|---|---|---|
| `get_url` trong play `hosts: appservers` | Mỗi `appserver` | Chính `appserver` | Không cần thêm khi đã tải trên host |
| `get_url` trong play `hosts: localhost` | Control node | Mỗi `appserver` | `ansible.builtin.copy` với `src` local |
| `get_url` với `delegate_to: api_runner` | Máy được ủy quyền | Managed hosts | Phải thiết kế bước chuyển từ delegated host đến control/managed host |

Ví dụ tải tại control node (đã có `artifact_version` và `artifact_sha256` được xác minh):

```yaml
- name: Tai artifact tren control node
  ansible.builtin.get_url:
    url: 'https://artifacts.example.test/demo-api/{{ artifact_version }}/demo-api-{{ artifact_version }}.jar'
    dest: '/var/tmp/demo-api-{{ artifact_version }}.jar'
    checksum: 'sha256:{{ artifact_sha256 }}'
    mode: '0600'
    validate_certs: true
  delegate_to: localhost
  become: false
  run_once: true

- name: Chep artifact tu control node len managed host
  ansible.builtin.copy:
    src: '/var/tmp/demo-api-{{ artifact_version }}.jar'
    dest: '/opt/demo-api/releases/demo-api-{{ artifact_version }}.jar'
    owner: root
    group: root
    mode: '0644'
```

Đây là **đoạn task bổ sung**, giả định thư mục đích trên managed host tồn tại và nơi lưu `/var/tmp` trên control node được phép sử dụng. Cần tạo cache riêng với quyền tối thiểu, dọn tệp sau job và xác minh lại SHA-256 trên từng managed host. `copy` không dùng `remote_src: true` vì `src` nằm trên controller. Nếu ngược lại nguồn nằm ngay trên managed host, `remote_src: true` mới thích hợp.

Lưu ý `run_once` trong play dùng `serial` chỉ chạy một lần **trên mỗi batch** (xem mục 8); nếu cần tải đúng một lần cho toàn workflow, nên thực hiện trong play riêng `hosts: localhost` trước khi bắt đầu play triển khai. Với Controller/AWX, filesystem cục bộ của execution environment có thể bị xóa sau job; không coi `/var/tmp` là kho cache bền vững.

## 7. Gọi API qua máy được ủy quyền: mạng, runtime và kết quả

Giả sử máy `api_runner` là một Linux host trong mạng quản trị có thể truy cập cloud API, còn control node và appservers không có đường mạng trực tiếp. Inventory tối thiểu có thể khai báo:

```yaml
# inventory.yml - doan bo sung cho vi du
all:
  children:
    api_gateways:
      hosts:
        api_runner:
          ansible_host: 192.0.2.50
```

Các biến xác thực SSH của `api_runner` nên được cấp từ inventory/credential store đúng môi trường; ví dụ cố ý không đưa mật khẩu vào file. Ansible **kết nối tới `api_runner` như một managed host** để thực thi module, nên tài khoản đó cần được phép chạy Python module và mạng ra API. Không cần cấp quyền root cho yêu cầu HTTP đọc trạng thái.

### 7.1. Một play API chạy hẳn trên gateway

Nếu mục tiêu là chỉ gọi API một lần từ gateway, tạo play riêng nhắm trực tiếp gateway thay vì delegate từ toàn bộ nhóm ứng dụng:

```yaml
---
- name: Kiem tra registry tu may gateway quan tri
  hosts: api_runner
  gather_facts: false
  become: false
  tasks:
    - name: Goi API registry qua mang gateway
      ansible.builtin.uri:
        url: https://registry.internal.example.test/v2/
        method: GET
        status_code: [200, 401]
        validate_certs: true
        timeout: 15
      register: registry_probe
      changed_when: false

    - name: In HTTP status, khong in token hoac body
      ansible.builtin.debug:
        msg: 'Registry status: {{ registry_probe.status }}'
```

Với Docker Registry v2, HTTP `401` có thể là phản hồi dự kiến của một endpoint yêu cầu xác thực; nó chứng minh kết nối HTTP hoạt động **nhưng không chứng minh có quyền pull image**. Cần gọi tiếp API được phép bằng credential phù hợp và kiểm tra yêu cầu thực tế. Tên miền trong ví dụ không phải registry có thật.

### 7.2. Ủy quyền một task từ play hiện tại

```yaml
- name: Kiem tra API tu api_runner thay cho tung appserver
  ansible.builtin.uri:
    url: https://api.internal.example.test/v1/health
    method: GET
    status_code: 200
    validate_certs: true
  delegate_to: api_runner
  become: false
  register: api_probe
  changed_when: false
```

Task trên chạy ở gateway nhưng `api_probe` được **register trong ngữ cảnh host gốc** đang được play xử lý. Nếu play có nhiều appservers, mỗi host có thể có kết quả riêng. `delegate_to` không tự lưu `api_probe` vào `hostvars['api_runner']`, cũng không tự giảm số lần gọi API.

`delegate_facts: true` có thể dùng với các module trả về Ansible facts hoặc `set_fact` để gán facts cho host được ủy quyền, thay vì host gốc. Tuy nhiên, nhiều host cùng ghi một fact lên gateway có thể tạo kết quả khó dự đoán. Khi cần một tập biến chung, mẫu **play riêng cho localhost/gateway → `set_fact` → play triển khai đọc bằng `hostvars`** thường dễ hiểu và an toàn hơn.

### 7.3. Biến và thư viện cần nằm ở đúng chỗ

- `inventory_hostname` vẫn là tên managed host gốc trong một task được delegate. Dùng `hostvars['api_runner']` nếu thật sự cần biến của gateway, và `hostvars[inventory_hostname]` nếu cần dữ liệu của máy ứng dụng.
- Phần lớn **lookup plugins** (ví dụ `lookup('ansible.builtin.env', 'TOKEN')`) được thực hiện khi render biểu thức trên control node. Chúng không tự đọc biến môi trường của gateway dù task có `delegate_to: api_runner`.
- HTTP request do `ansible.builtin.uri` thực hiện sẽ đi từ nơi module chạy. Proxy, DNS, CA certificates và firewall của máy đó quyết định khả năng kết nối.
- `environment:` của task có thể đặt biến môi trường cho module trên delegated host; cần bảo vệ giá trị đó và tránh log. Với API credential, ưu tiên secret store và cơ chế cấp quyền tối thiểu.
- Nếu dùng module cloud có Python SDK, SDK phải hiện diện trong Python interpreter ở nơi module **thực thi**. Với `delegate_to: localhost` đó là control node/execution environment; với `delegate_to: api_runner` đó là gateway.

## 8. `run_once`, `serial` và tránh gọi API trùng lặp

**`delegate_to` không đồng nghĩa `run_once`.** Số lần thực thi phụ thuộc các host của play và chiến lược chạy task. Ví dụ:

```yaml
- name: Tra cuu API mot lan trong dot host dang xu ly
  ansible.builtin.uri:
    url: https://api.example.test/v1/releases/demo-api/production
    method: GET
    status_code: 200
  delegate_to: localhost
  become: false
  run_once: true
  register: release_info
  changed_when: false
```

| Ngữ cảnh | Task có chạy mấy lần? | Quyết định thiết kế |
|---|---|---|
| `hosts: appservers`, không `delegate_to`, không `run_once` | Thông thường một lần trên mỗi appserver | Dùng cho cấu hình/kiểm tra trên từng host |
| `hosts: appservers`, có `delegate_to: localhost`, không `run_once` | Một lần **tại localhost cho mỗi appserver** | Dùng khi API cần xử lý từng host |
| `hosts: appservers`, có `delegate_to: localhost` và `run_once: true` | Một lần trên nhóm host được xử lý cùng lượt | Hợp lý với tác vụ chung trong play đơn giản |
| Play dùng `serial: 2` và `run_once: true` | `run_once` có thể chạy một lần cho **mỗi batch** hai host | Không dùng mẫu này khi API chỉ được ghi một lần toàn deployment |
| Một play riêng `hosts: localhost` trước play `hosts: appservers` | Một lần cho play localhost | Phù hợp cho metadata chung, cập nhật hạ tầng toàn cục |

**Cảnh báo về chiến lược chạy:** với một số execution strategy như `free`, `run_once` không được bảo đảm theo cách bạn kỳ vọng. Khi API có thao tác tạo/xóa tài nguyên một lần duy nhất, dùng play riêng nhắm một host điều phối hoặc API có cơ chế idempotency/locking. `run_once` cũng không phải khóa phân tán giữa nhiều job Ansible chạy đồng thời.

Đối với API theo từng host nhưng bị giới hạn tốc độ, có thể thêm:

```yaml
- name: Bao cao trang thai theo tung host va han che dong thoi
  ansible.builtin.uri:
    url: https://api.example.test/v1/host-status
    method: POST
    body_format: json
    body:
      host: '{{ inventory_hostname }}'
      state: configured
    status_code: [200, 201, 202]
  delegate_to: localhost
  become: false
  throttle: 1
```

`throttle: 1` giới hạn số lượt task cùng lúc trên các host trong một job; **không** giới hạn tốc độ request của các job khác đang chạy song song. Đối với API rate limit chặt, dùng kiểm soát ở tầng pipeline hoặc gateway cùng cơ chế retry/backoff được tính toán phù hợp. Cần làm cho endpoint nhận báo cáo có tính idempotent nếu trạng thái có thể được gửi lặp lại.

## 9. Dùng collection chuyên biệt thay cho REST thủ công khi phù hợp

`ansible.builtin.uri` cho phép gọi một HTTP endpoint bất kỳ, nhưng với cloud và container phổ biến, **module trong collection chuyên biệt** thường có khả năng mô tả trạng thái mong muốn, đọc kết quả trả về và hỗ trợ idempotency rõ hơn. Những collection này vẫn tuân theo quy tắc nơi thực thi của Ansible.

| Nhu cầu | Collection/module tham khảo | Nơi thường chạy và điều kiện cần |
|---|---|---|
| Tra cứu tài nguyên Kubernetes | `kubernetes.core.k8s_info` | Control node/gateway có quyền truy cập Kubernetes API, kubeconfig và thư viện Python theo yêu cầu module |
| Tạo/cập nhật đối tượng Kubernetes | `kubernetes.core.k8s` | Nơi thực thi có quyền RBAC phù hợp; nên khai báo resource definition và `state` |
| Tra cứu EC2 từ AWS | `amazon.aws.ec2_instance_info` | Control node/gateway có AWS credentials, `boto3`/`botocore` và đường mạng AWS API |
| Quản lý EC2 | `amazon.aws.ec2_instance` | Dùng IAM quyền tối thiểu, region và resource tags phù hợp |
| Tra cứu Docker container | `community.docker.docker_container_info` | Nơi module chạy có thể kết nối Docker daemon/API, có thư viện cần thiết theo tài liệu phiên bản |
| Quản lý Docker container | `community.docker.docker_container` | Có quyền Docker API và cấu hình image/port/volume đúng; không mặc định cần chạy trên chính application host |

**Ví dụ kiểm tra Kubernetes namespace từ control node:**

```yaml
---
- name: Doc doi tuong Kubernetes tu control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Tim namespace training
      kubernetes.core.k8s_info:
        api_version: v1
        kind: Namespace
        name: training
      register: namespace_info
```

Ví dụ giả định `kubernetes.core` đã cài, control node có Python dependencies đúng phiên bản và có `kubeconfig` được cấp quyền. `k8s_info` chỉ tra cứu; `namespace_info.resources` có thể là danh sách rỗng nếu namespace chưa tồn tại. Không mặc định kubeconfig nằm ở laptop người dùng khi chạy job trên Controller/AWX.

**Ví dụ kiểm tra EC2 bằng AWS API:**

```yaml
---
- name: Tra cuu EC2 tu control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Lay thong tin instances cua moi truong staging
      amazon.aws.ec2_instance_info:
        region: ap-southeast-1
        filters:
          'tag:Environment': staging
      register: ec2_info
```

Ví dụ là thao tác đọc. Phải cài collection `amazon.aws` và thư viện yêu cầu, cấp AWS credentials theo chính sách IAM của tổ chức. IAM role, môi trường hoặc kho credential cần được thiết lập trong **runtime** thực tế, không đưa access key vào playbook.

**Ví dụ tra cứu Docker daemon có thể truy cập từ nơi chạy module:**

```yaml
- name: Tra cuu container demo-api
  community.docker.docker_container_info:
    name: demo-api
  register: container_info
```

Task chỉ thành công khi module kết nối được đến Docker daemon đích theo cấu hình Docker connection (`docker_host` hoặc môi trường tương ứng). Nếu play chạy trên controller nhưng daemon ở host khác, cần cấu hình endpoint và quyền một cách rõ ràng; không suy ra rằng inventory host tự biến thành Docker endpoint. Quyền truy cập Docker socket/API thường rất mạnh, phải giới hạn tài khoản và đường truyền.

### Khóa collection và kiểm chứng runtime

```yaml
# requirements.yml - chi la mau cau truc; chon version da kiem tra cho du an.
---
collections:
  - name: kubernetes.core
  - name: amazon.aws
  - name: community.docker
```

```bash
# Cai vao moi truong su dung cho ansible-playbook.
ansible-galaxy collection install -r requirements.yml

# Xem collections da cai va tai lieu module.
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s_info
ansible-doc -t module amazon.aws.ec2_instance_info
ansible-doc -t module community.docker.docker_container_info
```

Trong triển khai thật, nên thêm trường `version` với **phiên bản đã kiểm chứng** và xây execution environment kèm Python dependencies tương ứng. Không phải collection nào cũng mang đủ SDK cần thiết; `ansible-galaxy collection install` không thay thế việc cài thư viện Python và cấu hình credential cho từng API.

## 10. Idempotency và check mode với REST API

Một tác vụ `GET` là đọc dữ liệu và có thể đặt `changed_when: false`. Nhưng `POST`, `PATCH`, `PUT`, `DELETE` có thể làm thay đổi hệ thống ngoài Ansible. `ansible.builtin.uri` không tự biến một thao tác ghi tùy ý thành **idempotent**; bạn cần thiết kế trạng thái mong muốn.

### 10.1. Đọc trạng thái trước rồi mới ghi

Ví dụ API nội bộ hỗ trợ GET `/v1/policies/demo-api` trả `200` khi tồn tại và `404` khi chưa có, và hỗ trợ `PUT` để tạo resource theo tên cố định:

```yaml
- name: Kiem tra policy tren API
  ansible.builtin.uri:
    url: https://api.example.test/v1/policies/demo-api
    method: GET
    status_code: [200, 404]
    validate_certs: true
  delegate_to: localhost
  become: false
  register: policy_lookup
  changed_when: false
  check_mode: false

- name: Tao policy neu chua co
  ansible.builtin.uri:
    url: https://api.example.test/v1/policies/demo-api
    method: PUT
    body_format: json
    body:
      name: demo-api
      max_replicas: 3
    status_code: [200, 201, 204]
    validate_certs: true
  delegate_to: localhost
  become: false
  when:
    - policy_lookup.status == 404
    - not ansible_check_mode
  changed_when: true
```

Đây là hợp đồng **API giả định**, không phải API cloud có thật. `GET` được cho phép thực hiện ngay cả khi playbook ở check mode vì đây là truy vấn đọc; task `PUT` bị bỏ qua trong check mode. Nếu policy đã tồn tại nhưng cấu hình khác giá trị mong muốn, ví dụ này **chưa xử lý drift**: cần đọc các trường hiện tại, so sánh giá trị, rồi `PUT`/`PATCH` chỉ khi thật sự khác. API phải xác định rõ tính chất idempotent của request và quy tắc xử lý xung đột.

`ansible.builtin.uri` không cung cấp mô phỏng check mode đầy đủ cho mọi HTTP verb. Trong môi trường có yêu cầu preview, có thể thiết kế thêm task so sánh dữ liệu hiện tại và in **kế hoạch thay đổi đã loại bỏ secrets**; không gọi API ghi khi `ansible_check_mode` là true. Một lệnh `--check` thành công không bảo đảm cloud API đã chấp nhận thay đổi tương lai.

### 10.2. Retry và nguy cơ gửi trùng

Đối với GET an toàn, có thể retry có giới hạn khi gặp lỗi tạm thời:

```yaml
- name: Doc health API voi retry co gioi han
  ansible.builtin.uri:
    url: https://api.example.test/health
    method: GET
    status_code: 200
    timeout: 10
  delegate_to: localhost
  become: false
  register: health_response
  retries: 3
  delay: 5
  until: health_response.status | default(0) == 200
  changed_when: false
```

Không sao chép chính sách retry GET sang `POST` tạo tài nguyên mà không kiểm tra API: nếu lần gọi đầu thành công nhưng client bị timeout, gọi lại có thể tạo **bản ghi thứ hai**. Với API ghi, ưu tiên module idempotent, idempotency key do server hỗ trợ, `PUT` vào resource có định danh cố định hoặc bước đối chiếu trạng thái trước khi retry.

## 11. Credential, Vault và bảo vệ đường kết nối

API cloud, container registry và hệ thống phát hành thường dùng token, khóa API, tài khoản dịch vụ, IAM role, kubeconfig hoặc certificate. **Quyết định nơi chạy module cũng là quyết định nơi credential phải được phép sử dụng.** Với API task chạy tại `localhost`, secret thường phải được cấp cho runner hoặc execution environment; với delegated gateway, có thể cần cơ chế cấp secret an toàn tới gateway hoặc cung cấp credential của gateway đã được phê duyệt.

### 11.1. Cấp token từ nguồn được bảo vệ

Trong ví dụ ở mục 5, `lookup('ansible.builtin.env', 'RELEASE_API_TOKEN')` đọc biến môi trường của **control node**, nên có thể kết hợp với CI secret store hoặc credential injection của nền tảng điều khiển. Nếu chạy cục bộ, người vận hành có thể dùng Ansible Vault để lưu một biến mã hóa và truyền `--vault-id` khi chạy, nhưng không đưa tệp chứa mật khẩu giải mã Vault vào Git.

```yaml
# Vi du ve bien logic trong file Ansible Vault da duoc ma hoa.
release_api_token: '<token-thuc-te-chi-nhap-qua-ansible-vault>'
```

Khi dùng Vault, hãy bỏ cách đọc biến từ môi trường trong playbook hoặc cấu hình thứ tự ưu tiên rõ ràng; không giữ hai nguồn token mâu thuẫn cùng tên. File Vault mã hóa có thể đặt cùng project, còn mật khẩu giải mã nên nằm trong kho credential riêng. `no_log: true` cho task dùng token; không `debug` biến này và không lưu response nhạy cảm thành artifact CI.

### 11.2. TLS, redirects và chính sách mạng

- Luôn ưu tiên API `https://` và `validate_certs: true`; cài CA nội bộ phù hợp thay vì tắt xác minh chứng chỉ.
- Giữ URL API ở miền chính thức, hạn chế redirect tới host khác. `ansible.builtin.uri` có `follow_redirects` và `unredirected_headers`: nếu cần theo redirect, cân nhắc không chuyển tiếp `Authorization` ngoài endpoint tin cậy.
- Chỉ cấp IAM role, Kubernetes RBAC hoặc token cho phạm vi resource và HTTP operation cần dùng. Một task chỉ đọc namespace không cần quyền xóa cluster.
- Khi dùng delegated host, kiểm tra network egress từ host đó. Việc mô tả `delegate_to` trong YAML không thay thế rule firewall, route hoặc cấu hình proxy.
- Với Kubernetes, kubeconfig thường chứa endpoint và thông tin xác thực; bảo vệ file này và giới hạn đối tượng có thể xem hoặc gắn nó vào job.
- Với Docker API, quyền điều khiển daemon có thể dẫn tới quyền rất cao trên máy Docker; không phơi socket/API công khai hoặc dùng kết nối không xác thực.

### 11.3. Không in dữ liệu nhạy cảm

```yaml
- name: Doc API co token duoc bao ve
  ansible.builtin.uri:
    url: https://api.example.test/v1/private/status
    method: GET
    headers:
      Authorization: 'Bearer {{ release_api_token }}'
    status_code: 200
    validate_certs: true
    follow_redirects: none
  delegate_to: localhost
  become: false
  no_log: true
  changed_when: false
```

`no_log` giảm nguy cơ lộ request/response trong Ansible output, nhưng không kiểm soát log ở proxy, API gateway hay hệ thống audit của nhà cung cấp. Khi cần log để giám sát, chỉ in mã trạng thái, request ID hoặc thông tin không nhạy cảm đã được lọc. Không in raw headers, bearer token hoặc toàn bộ response khi chưa phân loại dữ liệu.

## 12. Đưa tác vụ API vào CI và Automation Controller/AWX

### 12.1. Với CI

Một pipeline CI/CD triển khai cloud có thể thực hiện:

1. Checkout project Ansible tại commit đã được duyệt.
2. Chuẩn bị Python environment và collections đã **khóa phiên bản**; đồng bộ manifest release.
3. Cấp API token ngắn hạn từ CI secret store cho job được phép chạy, tránh cấp secret production cho pull request không đáng tin cậy.
4. Chạy play điều phối API trên `localhost` của runner và xác minh response trước bước thay đổi máy.
5. Chạy phần triển khai trên inventory canary/production theo chính sách duyệt và ghi lại release version, job ID, kết quả kiểm chứng.
6. Thu hồi/để hết hạn token khi job kết thúc; không lưu token trong cache, artifact hoặc log.

Đối với API AWS hoặc Kubernetes, có thể dùng credential theo workload identity/IAM role hoặc service account theo khả năng nền tảng thay vì lưu access key dài hạn. Kiểm tra xem identity được cấp trong **tiến trình thực thi Ansible** hay chỉ tồn tại ở bước build trước đó.

### 12.2. Với Automation Controller/AWX

| Thành phần | Tác dụng |
|---|---|
| Project | Cung cấp playbook, inventory liên quan và revision mã |
| Inventory | Nhóm managed hosts và, nếu cần, gateway `api_runner` |
| Execution Environment | Chứa Ansible, collection và Python SDK cần để gọi API từ `localhost` |
| Credential | Cấp quyền SSH cho gateway/managed hosts hoặc thông tin xác thực cloud/API qua cơ chế phù hợp |
| Job Template | Kết hợp project, playbook, inventory, execution environment và credential |
| Workflow/Approval | Điều phối bước đọc metadata, phê duyệt, áp dụng thay đổi và kiểm tra sau triển khai |

Khi dùng `hosts: localhost` hoặc `delegate_to: localhost` trong Job Template, module chạy trong **execution environment của job**; nếu module thiếu `kubernetes` Python package hoặc AWS SDK, việc cài vào laptop cá nhân không giải quyết được lỗi. Khi dùng `delegate_to: api_runner`, module chạy trên gateway và cần phụ thuộc tương ứng tại đó. Bước kiểm tra mạng, CA và credential phải diễn ra **tại đúng nơi module chạy**.

Job có quyền dùng cloud credential có thể tạo hoặc xóa tài nguyên ngay cả khi người kích hoạt không nhìn thấy secret ở dạng rõ. Bởi vậy, cần kiểm soát quyền chạy/sửa Job Template, quyền gắn credential, sửa project và inventory; xem chúng như một phần của chính sách quản lý quyền API.

## 13. Khắc phục sự cố theo nơi thực thi

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `uri` không kết nối được API | DNS, firewall, proxy, CA hoặc đường mạng tại nơi thực thi module | Xác định task đang chạy ở localhost, gateway hay managed host rồi kiểm tra từ máy đó |
| `delegate_to: localhost` gọi API nhiều lần | Task nằm trong play nhiều host, không có `run_once` hoặc play riêng | Tách play localhost hoặc thiết kế số lần gọi đúng yêu cầu |
| `run_once` vẫn gửi nhiều request | Play có `serial` chia thành nhiều batch | Chuyển tác vụ toàn cục thành play riêng trước khi rollout |
| `401 Unauthorized` | Token sai/hết hạn hoặc thiếu thông tin xác thực | Xác minh nguồn credential và phạm vi quyền, không in token ra log |
| `403 Forbidden` | Identity hợp lệ nhưng không có quyền API/RBAC/IAM | Kiểm tra permission/role tối thiểu cho endpoint và tài nguyên |
| Lỗi TLS/CA | Chứng chỉ API chưa được tin cậy trong runtime | Cài CA đúng vào delegated host/EE và giữ `validate_certs: true` |
| API trả JSON nhưng task `undefined` | Response khác schema hoặc lỗi HTTP không có trường JSON | Xem status và schema bằng dữ liệu an toàn; dùng `assert` trước khi truy cập field |
| `kubernetes.core` báo thiếu module Python | Collection có nhưng chưa cài SDK vào nơi module chạy | Kiểm tra Python interpreter và requirements trong EE hoặc delegated host |
| `amazon.aws` không thấy credential | IAM role/token chỉ tồn tại trên host khác hoặc job khác | Kiểm tra identity trong nơi gọi AWS API và vùng `region` |
| Docker API bị từ chối | Sai Docker socket/endpoint, TLS hoặc permission | Kiểm tra quyền kết nối daemon và không mở rộng quyền ngoài nhu cầu |
| `--check` làm API task bị skipped | `uri` không hỗ trợ check mode đầy đủ | Cho phép GET chỉ đọc chạy với `check_mode: false`; chặn các thao tác ghi |
| Task tạo resource chạy lặp lại | Gọi `POST` không kiểm tra trạng thái hoặc không có idempotency key | Dùng module chuyên biệt, query trước khi ghi và logic so sánh |
| `register` không có ở `hostvars['api_runner']` | `delegate_to` không tự chuyển ownership của biến register | Đọc biến trên host gốc, hoặc dùng play riêng/set_fact và `delegate_facts` phù hợp |
| Local thành công, Controller thất bại | Execution environment khác phiên bản, thiếu SDK/kubeconfig/CA | Đối chiếu image EE, collections, network và credential của Job Template |

Để chẩn đoán nhất quán, hãy trả lời theo thứ tự: **Task thuộc play nào? Module chạy trên máy nào? Máy đó có đường mạng và DNS tới API không? Credential/SDK có được cung cấp tại đó không? API trả status/schema gì? Tác vụ ghi có thực sự idempotent không?** Tránh sửa lỗi bằng cách đưa thêm token vào repository hoặc tắt xác minh TLS.

### Kiểm tra playbook trước khi chạy thật

```bash
# Kiem tra cu phap playbook va inventory.
ansible-playbook -i inventory.yml deploy-demo-api.yml --syntax-check

# Kiem tra du bao. Doc canh bao ve get_url va uri trong check mode.
ansible-playbook -i inventory.yml deploy-demo-api.yml --check

# Chay tren moi truong co credential va quyen duoc phep.
ansible-playbook -i inventory.yml deploy-demo-api.yml

# Chay lai de quan sat cac task co thay doi khong can thiet.
ansible-playbook -i inventory.yml deploy-demo-api.yml
```

Ví dụ ở mục 5 cần biến môi trường `RELEASE_API_TOKEN` và endpoint thật đã được cấp quyền; các URL/IP mẫu không truy cập được. Với `--check`, module `uri` thường bị bỏ qua nếu không ép thực thi GET đọc; module `get_url` cũng chỉ mô phỏng một phần, nên lần check có thể không có tệp để `stat`/`assert`. Một check run **không đủ chứng minh artifact hoặc cloud resource đã được tạo đúng**. Cần lượt kiểm tra thực tế trên môi trường đại diện và bước xác minh trạng thái cuối.

## 14. Bài tập thực hành có hướng dẫn

### Tình huống A — API chỉ cần gọi một lần

**Đề:** Playbook cấu hình 30 máy `appservers`, đồng thời cần gọi API cấp mã release đúng một lần trước khi chạy. Bạn chọn `run_once` trong một play đang dùng `serial: 5` hay tách play localhost?

**Gợi ý:** Tách **play `hosts: localhost`** để gọi API một lần rồi lưu metadata với `set_fact`. Play cho 30 máy đọc qua `hostvars['localhost']` và dùng `serial` để triển khai theo batch. `run_once` trong play có `serial` có thể chạy lại mỗi batch.

### Tình huống B — Máy gọi API nằm trong mạng quản trị

**Đề:** Laptop có thể kết nối SSH tới `api_runner` nhưng không truy cập Kubernetes API. Máy `api_runner` có mạng tới cluster. Cần đặt `delegate_to` và thư viện ở đâu?

**Gợi ý:** Dùng `delegate_to: api_runner` hoặc play `hosts: api_runner`, cài collection/SDK cần thiết trên nơi thực thi module, cấp kubeconfig/RBAC phù hợp tại đó. Xác nhận TLS/CA, không cho rằng SDK trên laptop được sử dụng từ xa.

### Tình huống C — Kết quả bị gắn nhầm host

**Đề:** Task nằm trong play `hosts: appservers` nhưng có `delegate_to: localhost` và `register: api_result`. Sau đó một task tìm `hostvars['localhost']['api_result']` và báo không có. Vì sao?

**Gợi ý:** `delegate_to` đổi nơi chạy module; kết quả `register` vẫn gắn với **host gốc** của task. Muốn biến chung, tạo play riêng localhost rồi `set_fact`, hoặc dùng cơ chế phân phối kết quả một cách có chủ đích.

### Tình huống D — Check mode bỏ qua bước kiểm tra API

**Đề:** Một task `uri` GET chạy khi triển khai thật nhưng bị `skipped` ở lượt `--check`. Có nên đặt `check_mode: false` cho mọi task API không?

**Gợi ý:** Không. Có thể cho phép **GET chỉ đọc** chạy trong check mode bằng `check_mode: false`, `changed_when: false`. Với `POST`/`PUT`/`DELETE`, cần tránh thay đổi tài nguyên khi đang xem trước; tách bước đọc và bước ghi bằng điều kiện rõ ràng.

### Tình huống E — Retry sinh trùng tài nguyên

**Đề:** API tạo VM trả timeout sau khi server đã nhận lệnh. Ansible retry `POST` và tạo thêm một VM. Thiết kế sửa thế nào?

**Gợi ý:** Sử dụng module cloud idempotent hoặc idempotency key do API hỗ trợ. Kiểm tra resource ID/trạng thái sau timeout trước khi gửi lại. Không mặc định `until`/`retries` an toàn cho mọi thao tác ghi.

### Tình huống F — Rò rỉ token khi đổi sang gateway

**Đề:** Task gọi API chuyển từ `localhost` sang `api_runner`; lập trình viên in toàn bộ `register` để kiểm tra. Rủi ro gì xuất hiện?

**Gợi ý:** Headers hoặc response có thể chứa token và dữ liệu nhạy cảm. Dùng secret store, `no_log: true` cho task nhạy cảm; chỉ hiển thị status hoặc trường đã lọc. Kiểm tra cách token đến delegated host và quyền xem job logs.

## 15. Checklist thiết kế tác vụ Cloud/container API

- [ ] Xác định rõ API cần đọc hay ghi và **số lần** thao tác mong muốn.
- [ ] Chọn `hosts: localhost`, `delegate_to: localhost`, play trên `api_runner` hoặc task trực tiếp trên managed host theo vị trí mạng thật.
- [ ] Kiểm tra `inventory_hostname`, `run_once`, `serial` và phạm vi của biến `register`/`set_fact`.
- [ ] Dùng FQCN của module; ưu tiên collection cloud/container có hỗ trợ desired state khi có.
- [ ] Cài collection và Python dependencies trong **nơi module sẽ thực thi**, gồm execution environment hoặc delegated gateway.
- [ ] Cấp token/IAM/kubeconfig từ nguồn bảo vệ; giới hạn quyền và không in secrets vào log.
- [ ] Xác minh HTTPS, CA, redirect, proxy, DNS và network egress từ nơi gọi API.
- [ ] Kiểm tra `status_code`, JSON schema và trường hợp API không trả nội dung như kỳ vọng.
- [ ] Khi dùng `--limit`, vẫn bao gồm play điều phối `localhost`/`api_runner` cần thiết; không giới hạn chỉ vào nhóm appservers rồi bỏ mất nguồn dữ liệu của play sau.
- [ ] Phân biệt GET đọc với thao tác ghi; thiết kế idempotency và retry an toàn.
- [ ] Không xem `--check` là bằng chứng đã gọi và xác minh API thành công nếu module không hỗ trợ check mode.
- [ ] Kiểm thử trong lab/canary, giới hạn rollout và đối chiếu trạng thái cloud/ứng dụng sau thay đổi.

## 16. Tài liệu tham khảo chính thức

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): `delegate_to`, `delegate_facts`, local actions và số lần thực thi.
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `run_once`, `serial`, `throttle` và batch.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP API, status, header, body, TLS và check mode; trên Windows xem `ansible.windows.win_uri`.
- [Ansible — `ansible.builtin.get_url`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): tải artifact và kiểm tra checksum.
- [Collection `kubernetes.core`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/index.html): module truy vấn và quản lý Kubernetes.
- [Collection `amazon.aws`](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/index.html): các module quản lý AWS.
- [Collection `community.docker`](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/index.html): quản lý Docker API và container.

**Kết luận:** Khi Ansible điều khiển Cloud và container, điều quan trọng là **chạy module tại đúng nơi có quyền và đường mạng tới API**, chọn rõ task chạy mỗi host hay một lần chung, và quản lý kết quả giữa các play một cách nhất quán. Sử dụng play localhost, `delegate_to`, `run_once` có kiểm soát, credential được bảo vệ và module phù hợp giúp tự động hóa API an toàn hơn, giảm request dư thừa và triển khai nhiều máy với cùng dữ liệu phát hành đã được xác minh.
