# Ngăn lộ bí mật qua debug, register, callback hoặc log

> **Chương:** Bảo mật  
> **Phạm vi học:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng bằng Ansible thông qua inventory, kết nối, playbook, module, biến Jinja2, roles và collections; bảo vệ bí mật bằng Vault, kiểm tra thay đổi trước khi chạy và vận hành nhất quán trên nhiều máy.

## 1. Bài toán: bí mật được mã hóa nhưng vẫn có thể xuất hiện trong log

Giả sử nhóm DevOps dùng Ansible Vault để lưu `database_password` và một token gọi API triển khai. Tệp trong Git đã được mã hóa, quyền repository được quản lý chặt chẽ. Tuy nhiên, sau khi chạy Job Template trên AWX, một người mở Job Events và thấy token nằm trong đầu ra của task `debug`. Người khác tải log CI xuống máy cá nhân để điều tra lỗi; một callback gửi kết quả lên hệ thống giám sát đã ghi cả HTTP headers chứa token.

Đây là lỗi bảo mật **trong giai đoạn thực thi**: Vault bảo vệ dữ liệu *khi lưu trữ*, nhưng Ansible cần giải mã để sử dụng. Từ thời điểm đó, bí mật có thể đi qua biến, module arguments, kết quả `register`, stdout/stderr, callback, diff, bộ nhớ cache, file tạm và hệ thống lưu trữ log.

Bài này tập trung vào việc **ngăn rò rỉ bí mật qua `debug`, `register`, callback hoặc log**, không chỉ bằng một thuộc tính `no_log` đơn lẻ mà bằng thiết kế luồng dữ liệu và kiểm chứng đầu ra.

### Mục tiêu sau bài học

Người học có thể:

1. Nhận diện các điểm bí mật đi vào và đi ra khỏi Ansible trong một lần chạy.
2. Phân biệt `no_log` ở cấp **task** với tùy chọn `no_log` do tác giả **module** khai báo.
3. Hiểu vì sao `register` và `set_fact` có thể tiếp tục giữ giá trị nhạy cảm sau một task đã được che output.
4. Viết playbook xử lý token mà không dùng `debug` để in giá trị, không lộ request headers, response body hoặc exception.
5. Rà soát `stdout_callback`, các callback bổ sung, `log_path`, AWX Job Events và pipeline CI.
6. Phân biệt khả năng masking mới từ `ansible-core 2.22` với giới hạn của các phiên bản trước.
7. Thiết kế kiểm thử bằng **bí mật giả**, đọc log sau chạy và quy trình phản ứng nếu phát hiện lộ.
8. Kết hợp Vault, quyền tối thiểu, giới hạn inventory, roles/collections và `--check --diff` đúng cách để bảo vệ tự động hóa trên nhiều máy.

## 2. Mô hình đe dọa: dữ liệu nhạy cảm có thể thoát ra ở đâu?

Một lần chạy Ansible thường có các thành phần:

~~~mermaid
flowchart TD
    A["Vault / Secret Manager / Credential Store"] -->|"Dữ liệu giải mã ở runtime"| B["Variables và task arguments"]
    B --> C["Module / action / lookup"]
    C --> D["Task result: stdout, stderr, json, invocation"]
    D --> E["register / set_fact / variables"]
    D --> F["stdout callback + callback bổ sung"]
    E --> G["debug / assert / template / task tiếp theo"]
    F --> H["Terminal / CI log / AWX Job Events"]
    G --> H
    E --> I["Fact cache / file / external service"]
    C --> J["Remote syslog / app log / file tạm"]
~~~

| Đường lộ | Ví dụ dễ mắc | Ai có thể nhìn thấy? |
|---|---|---|
| **Task banner/name** | Tên task chứa `{{ api_token }}` | Người xem output, callback và Job Events |
| **`debug`** | `debug: var=login_result` | Người xem terminal hoặc log |
| **Module arguments** | Truyền token vào URL, argv hay headers | Callback/verbose output, công cụ theo dõi hoặc log khác |
| **`register`** | Lưu response có `json.access_token` | Task sau có thể truy cập, in hoặc ghi đi nơi khác |
| **`set_fact` / cache** | `cacheable: true` cho secret | Người có quyền đọc bộ nhớ cache facts |
| **Callback** | Callback gửi toàn bộ task result qua HTTP | Dịch vụ giám sát, máy lưu trữ callback |
| **`log_path`, CI, AWX** | Ghi stdout/stderr xuống nơi nhiều người được xem | Người tải log, admin, dịch vụ indexing |
| **`--diff` và verbose/debug mode** | In nội dung file hoặc dữ liệu thô khi chẩn đoán | Log pipeline, người xem diff |
| **Managed node** | Script tự ghi token ra syslog hoặc file | Người quản trị host, hệ thống thu thập log |
| **Artifact ngoài Ansible** | File JSON, report, template hoặc backup chứa secret | Người đọc artifact, backup, object storage |

**Định nghĩa ranh giới:** các biện pháp bảo vệ output của Ansible không có nghĩa là mọi chương trình, plugin, API và hệ điều hành đều tự tuân thủ. Phải kiểm soát cả điểm **sinh bí mật**, **truyền dữ liệu**, **lưu tạm**, **ghi log** và **quyền đọc** của từng chặng.

### 2.1. Đối tượng cần bảo vệ

Trong mô hình inventory, connection và playbook Ansible, “bí mật” có thể là:

- Mật khẩu WinRM/SSH, mật khẩu `become`, private key.
- Mật khẩu mở Vault và mật khẩu ứng dụng nằm trong tệp Vault.
- API token dùng gọi cloud, registry hoặc secret manager.
- Chuỗi kết nối database có chứa password, HTTP Authorization header.
- Chứng chỉ private key, key file, thông tin xác thực trong URL.
- Giá trị response từ bước đăng nhập hoặc bootstrap, dù ban đầu không có trong Vault.

Không chỉ chuỗi có tên `password` mới nhạy cảm. Một trường `stdout` chứa chuỗi JWT, `session_cookie` hoặc connection URL vẫn là secret nếu có thể sử dụng để truy cập hệ thống.

## 3. `no_log: true` bảo vệ gì, và không bảo vệ gì?

Đây là cơ chế quan trọng nhất ở **cấp task** để hạn chế dữ liệu nhạy cảm xuất hiện trong output do Ansible quản lý.

### 3.1. Dùng đúng ở task có đầu vào/đầu ra nhạy cảm

~~~yaml
# Chỉ là ví dụ; API endpoint và biến lấy từ môi trường lab/secret store.
- name: Gọi API nội bộ bằng token được cấp an toàn
  ansible.builtin.uri:
    url: "https://api.example.invalid/v1/deployments/status"
    method: GET
    headers:
      Authorization: "Bearer {{ service_api_token }}"
    status_code: 200
    return_content: false
  delegate_to: localhost
  register: api_response
  no_log: true
~~~

`no_log: true` ở **task** làm Ansible kiểm duyệt kết quả của task này khi gửi ra callback. Nó giúp tránh việc header, response, lỗi, invocation hoặc dữ liệu phát sinh bất ngờ từ task lộ trong output thông thường. Đặc biệt cần thiết khi giao tiếp API có thể trả về lỗi chứa giá trị token hoặc nội dung nhạy cảm.

Nếu nhiều task cùng xử lý secret, cần đánh giá **từng task**. Có thể đặt `no_log: true` trên một block hoặc play nếu phù hợp, nhưng sẽ khó chẩn đoán hơn; thường nên thu hẹp ở các task nhạy cảm và chỉ in thông tin kiểm chứng an toàn ở task khác.

### 3.2. `no_log` không xóa biến và không “đánh dấu mọi byte là bí mật”

Task đã được che output **vẫn có thể sử dụng `register`** để giữ kết quả cho task sau. `no_log` cấp task không xóa `api_response` khỏi bộ nhớ, không cấm task khác đọc `api_response.json`, và không bảo vệ dữ liệu nếu nó được viết trực tiếp đến file hoặc gửi đến hệ thống ngoài.

Đây là phản ví dụ **không được dùng với bí mật thật**:

~~~yaml
# SAI: task đầu được che nhưng task sau lại in giá trị đã register.
- name: Tạo kết quả có token (minh họa bằng giá trị giả)
  ansible.builtin.set_fact:
    demo_token: "FAKE_ONLY_DO_NOT_USE_AS_CREDENTIAL"
  register: token_task
  no_log: true

- name: SAI - debug toàn bộ register
  ansible.builtin.debug:
    var: token_task
~~~

`token_task` có thể chứa nhiều metadata, trong đó có dữ liệu không nên công bố. Với bí mật thật, chỉ nhìn thấy task trước bị “censored” chưa chứng minh các task sau an toàn.

Một ví dụ rõ hơn, thường gặp sau khi gọi API:

~~~yaml
# KHÔNG LÀM với response thật chứa token:
- name: SAI - in toàn bộ response có thể chứa secrets
  ansible.builtin.debug:
    var: api_response

# Cũng không nên in trường nhạy cảm:
- name: SAI - in token từ response
  ansible.builtin.debug:
    msg: "Token={{ api_response.json.access_token }}"
~~~

**Hệ quả:** phải bảo vệ **toàn bộ đường đi của giá trị** sau `register`, không chỉ task sinh ra nó.

### 3.3. Cách kiểm tra kết quả mà không in secret

Thay vì xuất toàn bộ response, kiểm tra trạng thái đơn giản:

~~~yaml
- name: Xác minh yêu cầu API thành công mà không in response
  ansible.builtin.assert:
    that:
      - api_response.status | default(0) | int == 200
    fail_msg: "API không trả về HTTP 200; xem mã lỗi và logs an toàn."
    success_msg: "Yêu cầu API trả HTTP 200."
~~~

Lệnh `assert` này chỉ kiểm tra **một số trạng thái**. Khi muốn dùng response để cấu hình tiếp, nên trích riêng trường thật sự cần, tránh đưa cả response vào biến được in/log ở task sau.

Nếu assertion liên quan nội dung secret, thông báo lỗi có thể chứa biểu thức hoặc dữ liệu nhạy cảm. Khi đó cần dùng `no_log` trên assertion hoặc chuyển sang kiểm tra boolean được tính riêng, tránh gắn giá trị thật vào `fail_msg`/`success_msg`.

### 3.4. Hai ý nghĩa khác nhau của `no_log`

| Nơi khai báo | Ai quyết định? | Hiệu quả |
|---|---|---|
| `no_log: true` ở **task/play/block** | Tác giả playbook | Che **toàn bộ kết quả task đó** trong output/callback thông thường |
| `no_log=True` trong **argument spec của module** | Tác giả module | Đánh dấu **một argument** là nhạy cảm; cách xử lý đầu ra phụ thuộc phiên bản ansible-core |

Đừng nhầm rằng đặt `no_log` trên module được gọi sẽ tự động bảo vệ mọi trường trong một API response. Nếu task có thể chứa bí mật mà module không biết trước, **task-level `no_log: true` vẫn cần thiết**.

### 3.5. Những giới hạn thực tế

`no_log` **không**:

1. Ngăn module thực hiện yêu cầu mạng chứa token; module vẫn cần secret để xác thực.
2. Ngăn một script bên ngoài Ansible tự ghi secret ra file, syslog, HTTP proxy hoặc app log.
3. Tự xóa registered variable hoặc file tạm, fact cache hay artifact chứa secret.
4. Tự kiểm soát quyền xem Job Events của AWX, log CI hoặc quyền download artifacts.
5. Bảo đảm một callback tùy biến không lấy dữ liệu từ nguồn ngoài task result rồi tự gửi đi.
6. Thay thế việc tắt chế độ `ANSIBLE_DEBUG` hoặc log kết nối mức thấp trong production.
7. Thay thế Ansible Vault, secret manager, HTTPS/TLS và quyền tối thiểu.

## 4. Ngăn rò rỉ qua `debug`, tên task và các thông báo lỗi

### 4.1. Debug chỉ dành cho dữ liệu được phép công bố

Sai:

~~~yaml
- name: SAI - xem thông tin đăng nhập để chẩn đoán
  ansible.builtin.debug:
    msg:
      - "DB password: {{ database_password }}"
      - "API response: {{ auth_result }}"
~~~

Đúng hơn: chỉ xuất những thông tin **không nhạy cảm**.

~~~yaml
- name: Thông báo kết quả kiểm chứng không chứa bí mật
  ansible.builtin.debug:
    msg:
      - "Máy thực thi: {{ inventory_hostname }}"
      - "Môi trường: {{ deployment_environment }}"
      - "Bước kiểm tra kết nối đã hoàn thành."
~~~

Ngay cả `inventory_hostname` và `deployment_environment` đôi khi là metadata nội bộ cần kiểm soát truy cập log; “không nhạy cảm” phải được xác định theo chính sách của nhóm.

### 4.2. Tránh nội suy secret vào `name` của task

Ví dụ sai:

~~~yaml
# SAI: một số callback/task banner có thể hiển thị tên task.
- name: "Thiết lập kết nối với token {{ api_token }}"
  ansible.builtin.debug:
    msg: "Chỉ là ví dụ về rủi ro trong tên task"
~~~

Dùng tên tĩnh và có ý nghĩa:

~~~yaml
- name: Thiết lập kết nối API bằng credential được quản lý
  ansible.builtin.uri:
    url: "https://api.example.invalid/v1/health"
    headers:
      Authorization: "Bearer {{ api_token }}"
    status_code: 200
    return_content: false
  no_log: true
~~~

Tên task, thông điệp lỗi thủ công, label của loop, report summary và URL đều có thể trở thành **kênh hiển thị**. Không chỉ rà soát `debug: var=...`; hãy rà cả Jinja2 interpolation trong phần được log.

### 4.3. Lỗi, retry, loop và `assert`

Một API lỗi có thể trả lại request context, token hoặc body để chẩn đoán. Với task chứa secret:

- Đặt `no_log: true` trên task gọi API, kể cả khi có `register` và `until`/`retries`.
- Tránh dùng `failed_when` hoặc `fail_msg` chèn trực tiếp nội dung response nhạy cảm.
- Không đặt `loop_control.label` thành một giá trị secret. Label chỉ là cách hiển thị loop, **không phải cơ chế che secret**.
- Nếu task nhận danh sách đối tượng gồm secret, `no_log: true` có thể che output của cả task; vẫn kiểm tra logging và callback của bản Ansible đang dùng.
- Nếu dùng `ignore_errors`, đó chỉ là chính sách xử lý lỗi, không liên quan ẩn bí mật.

Không đặt `no_log: true` lên mọi task một cách máy móc. Việc che toàn bộ output làm khó quan sát lỗi vận hành; cách tốt là **phân loại dữ liệu**, che task nhạy cảm và cung cấp kiểm tra độc lập chỉ xuất status an toàn.

## 5. `register`, `set_fact` và bộ nhớ cache: bí mật còn ở đâu sau task?

### 5.1. `register` không phải kho bí mật chuyên dụng

`register` giữ task result để tác vụ sau có thể dùng, ví dụ:

~~~yaml
- name: Gọi API có thể trả token hoặc metadata nhạy cảm
  ansible.builtin.uri:
    url: "https://auth.example.invalid/v1/session"
    method: POST
    body_format: json
    body:
      client_id: "{{ app_client_id }}"
      client_secret: "{{ app_client_secret }}"
  register: auth_result
  no_log: true
  delegate_to: localhost
~~~

Trong ví dụ, `auth_result` có thể chứa JSON response, trạng thái HTTP, headers và metadata. Dù output của task bị che, giá trị thật trong `register` vẫn được giữ lại cho playbook sử dụng. Không làm:

~~~yaml
# SAI: dòng này có thể đưa toàn bộ response ra log.
- name: SAI - in raw auth result
  ansible.builtin.debug:
    var: auth_result
~~~

Không cần “debug tất cả để chắc chắn đăng nhập thành công”. Dùng `assert` trên điều kiện an toàn như HTTP status hoặc một boolean không chứa token.

### 5.2. Chỉ giữ dữ liệu tối thiểu cần cho bước sau

Nếu cần một token trong một luồng ngắn, nên chọn thiết kế:

- Nguồn token từ credential manager/lookup an toàn, chỉ tồn tại trong job cần dùng.
- Task tạo/nhận token dùng `no_log: true`.
- Task sử dụng token tiếp theo cũng dùng `no_log: true`, nhất là khi truyền qua headers, body hay argv.
- Những task xuất thông báo chỉ dùng mã trạng thái, số lượng hoặc kết quả kiểm tra đã phân loại.
- Không đẩy token vào `set_stats`, report, HTTP callback hoặc fact cache.

Ví dụ dùng lại giá trị từ `register` mà không in ra:

~~~yaml
- name: Gọi endpoint cần token vừa nhận
  ansible.builtin.uri:
    url: "https://api.example.invalid/v1/resources"
    method: GET
    headers:
      Authorization: "Bearer {{ auth_result.json.access_token }}"
    status_code: 200
    return_content: false
  delegate_to: localhost
  register: resources_result
  no_log: true

- name: Xác minh API trả kết quả mong đợi
  ansible.builtin.assert:
    that:
      - resources_result.status | default(0) | int == 200
    fail_msg: "Không thể xác minh API; xem logs hạn chế quyền."
~~~

Đây là **đoạn minh họa luồng**, không thể chạy nếu chưa có task tạo `auth_result` và endpoint tương ứng. Không đưa API response thật vào các ví dụ công khai.

### 5.3. `set_fact` và `cacheable`

`set_fact` tạo biến cho host trong phạm vi thực thi. Khi bật `cacheable: true` và hệ thống cấu hình fact cache lâu dài, giá trị có thể được lưu lại trong cache, trên disk, Redis hoặc backend khác tùy cấu hình.

~~~yaml
# SAI: đưa secret vào fact cache có thể tồn tại sau job.
- name: SAI - cache mật khẩu cho lần chạy sau
  ansible.builtin.set_fact:
    database_password: "{{ vault_database_password }}"
    cacheable: true
  no_log: true
~~~

`no_log: true` che output của task, **không mã hóa giá trị trong fact cache**. Nếu cache được chia sẻ hoặc backup, secret có thể rời khỏi vùng kiểm soát mong muốn.

Giải pháp ưu tiên là không lưu secret lâu dài dưới dạng fact. Nếu cần giữ dữ liệu an toàn cho một job, sử dụng nguồn credential được quản lý và giữ trong phạm vi tối thiểu; khi cần cache kết quả, chỉ cache dữ liệu không nhạy cảm như trạng thái health, version hoặc ID đã được đánh giá an toàn.

### 5.4. `set_stats` và biến tổng hợp

Một job AWX hoặc workflow có thể lấy số liệu từ `ansible.builtin.set_stats`. Chỉ đưa **thống kê được phép công bố** vào đó:

~~~yaml
- name: Xuất thống kê an toàn cho workflow
  ansible.builtin.set_stats:
    data:
      validation_ok: true
      environment: "{{ deployment_environment }}"
~~~

Không đưa token, password, response JSON chứa secret hoặc private key vào `set_stats`. Dữ liệu workflow artifacts và job event storage có cơ chế quyền/lưu giữ riêng.

## 6. Callback plugins: stdout, callback bổ sung và tích hợp ngoài

Ansible sử dụng **callback plugins** để trình bày kết quả và gửi thông tin cho hệ thống bên ngoài. Chúng là lớp thường bị bỏ qua trong kiểm tra bảo mật.

### 6.1. Hai nhóm quan trọng

- **Stdout callback**: quyết định cách `ansible-playbook` hiển thị kết quả trên terminal. Thường chỉ có một stdout callback chính hoạt động.
- **Callback bổ sung**: có thể gửi metrics, notification, JSON events hoặc dữ liệu kết quả sang file, database, dashboard, hệ thống chat hoặc dịch vụ giám sát.

Cùng một playbook có thể chạy với callback mặc định trên laptop nhưng callback riêng trong CI/controller. Vì vậy không thể chỉ dựa vào log terminal của developer để kết luận production không lộ bí mật.

### 6.2. Kiểm tra callback đang dùng

~~~bash
# Liệt kê callback plugin mà controller có thể tìm thấy
ansible-doc -t callback -l

# Xem những cấu hình khác mặc định đang có hiệu lực
ansible-config dump --only-changed

# Xác định bản Ansible trước khi dựa vào cơ chế secret masking
ansible --version
~~~

Cần kiểm tra `ansible.cfg`, biến môi trường và cấu hình execution environment/runner thực sự chạy job. Output của `ansible-config dump --only-changed` có thể chứa đường dẫn nội bộ hoặc thông số cần giữ riêng; không đưa bừa lên kênh công khai.

Một cấu hình tối giản mang tính định hướng:

~~~ini
# ansible.cfg (minh họa cho môi trường lab)
[defaults]
stdout_callback = default
display_args_to_stdout = False

# Chỉ cấu hình log_path nếu có chỗ lưu an toàn và chính sách giữ log.
# log_path = /var/log/ansible/ansible.log

# Không bật callbacks_enabled cho plugin chưa được review.
~~~

`display_args_to_stdout` có thể đưa tên và giá trị biến vào task output để phân biệt task tương tự; điều này hữu ích khi vận hành, nhưng **không nên bật mà chưa đánh giá nguy cơ chứa bí mật**.

### 6.3. Quy tắc review callback bên thứ ba

Với mỗi callback gửi dữ liệu đi nơi khác, hỏi:

1. Callback nhận trường nào: `task name`, `result`, `invocation`, `stdout`, `stderr`, host vars hay fact cache?
2. Callback có tôn trọng kết quả được kiểm duyệt do `no_log` hay không?
3. Nó có truy cập trực tiếp dữ liệu không thuộc task result rồi gửi ra ngoài không?
4. Nó có ghi bằng Python `logging`, file riêng, webhook, HTTP headers hoặc message queue không?
5. Đích nhận có TLS, xác thực, giới hạn quyền đọc, thời hạn lưu và cơ chế xóa không?
6. Khi plugin lỗi, có in nguyên payload hoặc stack trace chứa secret không?
7. Plugin có được kiểm tra với bản `ansible-core`/EE thực sự sử dụng hay chỉ test trên laptop?

**Không viết callback mới bằng cách dump `result._result` hoặc toàn bộ inventory vào log**. Nếu cần telemetry, chỉ gửi allowlist fields như trạng thái, thời gian, tên task đã phân loại và số lượng host; đừng thu thập toàn bộ result để lọc sau khi dữ liệu đã rời khỏi controller.

### 6.4. Ví dụ payload quan sát an toàn

Một record dành cho metrics có thể chỉ cần:

~~~json
{
  "job_type": "configure_linux",
  "environment": "lab",
  "result": "success",
  "hosts_ok": 2,
  "hosts_failed": 0,
  "duration_seconds": 38
}
~~~

Ngay cả hostname, username, tài nguyên cloud và đường dẫn nội bộ có thể được xem là dữ liệu hạn chế theo chính sách tổ chức. Không mặc định đưa tất cả metadata vào hệ thống monitoring công cộng.

## 7. Log của Ansible, CI/CD và AWX/Controller

### 7.1. Những nơi log có thể xuất hiện

| Nơi lưu | Cơ chế tạo | Biện pháp kiểm soát |
|---|---|---|
| **Terminal** | Stdout callback, warnings/errors | Không in secret; hạn chế bản ghi terminal |
| **`log_path` controller** | Ansible ghi output xuống file | Phân quyền file, retention, hạn chế plugin không tin cậy |
| **Syslog / Windows Event Log trên managed node** | Module hoặc lệnh từ xa ghi log | Không in credential trong command, rà soát log host |
| **CI/CD** | Runner thu stdout/stderr, artifacts | Hạn chế viewer, retention, archive và step debug |
| **AWX/Controller Job Events** | Hệ thống lưu kết quả các task | RBAC, retention, audit và thiết lập logging |
| **External callback/collector** | Callback gửi dữ liệu tới bên thứ ba | Review plugin, redact và kiểm soát quyền |
| **Application/HTTP proxy logs** | Hệ thống ngoài Ansible ghi request/response | Tránh token trong URL; cấu hình log masking phía dịch vụ |

Mã `no_log` của Ansible không thể tự kiểm soát mọi hệ thống trên.

### 7.2. `ANSIBLE_DEBUG` và verbosity cao

Trong production, tránh bật `ANSIBLE_DEBUG=1` hoặc cấu hình `debug=True` trừ khi có quy trình xử lý sự cố đặc biệt. Tài liệu Ansible cảnh báo **debug mode có thể lộ thông tin nhạy cảm ngay cả khi `no_log` được bật**.

Lệnh `-vvv`/`-vvvv` làm tăng chi tiết chẩn đoán; nó không phải “cơ chế bảo mật” và có thể đưa thêm dữ liệu kỹ thuật vào output. Khi điều tra production:

- Ưu tiên sao chép sự cố bằng dữ liệu giả ở môi trường lab.
- Chỉ bật verbosity cao cho người được ủy quyền, trong thời gian giới hạn.
- Chuyển log tới vị trí bảo mật, không đính kèm công khai vào issue/ticket.
- Thu hồi/xóa log chẩn đoán theo retention, tránh lưu cùng artifact phát hành.

### 7.3. `persistent_log_messages` là trường hợp đặc biệt

Một số network connection plugin có tùy chọn `persistent_log_messages`, ghi tương tác với thiết bị/connection liên tục. Điều này có thể lưu lại thông tin cấu hình, mật khẩu hoặc chuỗi nhạy cảm từ quá trình giao tiếp. Trong các phiên bản Ansible có secret masking, đường log này cũng có những giới hạn và **không được bảo đảm được che tự động**.

**Không bật `persistent_log_messages` trong job production thông thường.** Nếu cần trong một cuộc điều tra đã phê duyệt, cô lập phạm vi, bảo vệ log và xóa/rotate dữ liệu được ghi theo quy trình của nhóm.

### 7.4. Không đưa secret vào command line

Ví dụ cần tránh:

~~~bash
# SAI: mật khẩu thực trong CLI có thể vào shell history/process/log.
ansible-playbook deploy.yml -e 'db_password=REAL_PASSWORD_HERE'
~~~

Chuỗi trên chỉ là phản ví dụ, không phải mật khẩu thật. Nên cấp secret bằng Vault, password client hoặc secret manager được CI/AWX tích hợp. Đồng thời không đưa token vào URL theo dạng query parameter nếu dịch vụ hỗ trợ header an toàn hơn, vì URL thường được log bởi proxy/access logs.

## 8. Cơ chế masking bí mật trong `ansible-core 2.22` trở lên

Ngoài `no_log` ở task, Ansible có thêm **cơ chế đăng ký và che secret trong output** bắt đầu từ **`ansible-core 2.22`**. Đây là khả năng **phụ thuộc phiên bản**, không nên mặc định áp dụng cho mọi EE/CI đang sử dụng Ansible.

### 8.1. Cơ chế hoạt động ở mức ý tưởng

Khi một giá trị được **đăng ký là secret**, Ansible thay chuỗi đó bằng `$REDACTED$` tại các điểm output mà chính Ansible kiểm soát, ví dụ màn hình, `log_path`, một số callback result và module logging. **Giá trị thật vẫn nằm trong biến và được dùng bởi task**; cơ chế này không mã hóa biến trong bộ nhớ.

Ansible 2.22 có thể tự đăng ký một số giá trị như dữ liệu đã giải mã từ Vault, mật khẩu prompt và các module/plugin option được khai báo là bí mật. Nhưng **`no_log: true` ở task không tự biến tất cả trường của `register` thành secret đã đăng ký**. Một task sau vẫn có thể in giá trị đã `register` nếu giá trị đó chưa được đăng ký theo cơ chế masking.

### 8.2. Chủ động đăng ký giá trị nhạy cảm

Với `ansible-core 2.22+`, tài liệu chính thức mô tả filter `register_secret` và cú pháp `register` dạng projection. Ví dụ sau **chỉ minh họa API**, endpoint phải được thay bằng hệ thống thử nghiệm đã phê duyệt:

~~~yaml
- name: Nhận token từ dịch vụ giả lập
  ansible.builtin.uri:
    url: https://auth.example.invalid/v1/token
    method: POST
    return_content: true
  register:
    api_token: _task.result.json.access_token | register_secret
    token_response: _task.result
  no_log: true

- name: Kiểm tra có token mà không in giá trị
  ansible.builtin.assert:
    that:
      - api_token is defined
      - api_token | length > 0
    success_msg: "Token đã được tiếp nhận."
~~~

**Ý nghĩa:** `register_secret` trả lại chuỗi ban đầu để task sau vẫn dùng, nhưng yêu cầu Ansible che chuỗi đó khi xuất ra output mà cơ chế masking kiểm soát. `no_log: true` trên task lấy token vẫn được khuyến nghị để giảm rủi ro khi response chứa dữ liệu nhạy cảm khác hoặc lỗi xảy ra trước khi token được đăng ký.

Nếu dùng bản Ansible **trước 2.22**, không dùng cú pháp projection/filter này nếu chưa kiểm tra hỗ trợ; giải pháp tương thích hơn là `register` thông thường và **`no_log: true` ở mọi task xử lý giá trị nhạy cảm**.

### 8.3. Masking không bao phủ mọi bản sao

Các trường hợp masking không bảo đảm:

- Chuỗi đã bị mã hóa base64, URL-encode, hash, đổi chữ hoa hoặc cắt bớt: thường **không còn khớp nguyên văn** với secret đã đăng ký.
- File được module ghi trực tiếp trên managed node, ứng dụng tự ghi log hoặc plugin tự in ra ngoài cơ chế display.
- Thư viện Python ghi log qua `logging` không đi qua lớp display masking.
- `persistent_log_messages`, bộ nhớ cache facts và inventory.
- Callback bên thứ ba gửi dữ liệu tự thu thập ra external service.
- Secret được đăng ký quá muộn, hoặc phát sinh trong worker/module mà chặng hiển thị dữ liệu thô chưa biết giá trị đó.
- Một secret quá ngắn: masking có thể che nhầm nhiều đoạn văn bản chung và tiết lộ dấu vết cấu trúc.

Cơ chế masking là **lưới an toàn bổ sung**, không phải bằng chứng không thể rò rỉ. Tính chính xác và hành vi nội bộ cũng có thể thay đổi giữa các bản Ansible; cần kiểm tra trên đúng phiên bản trong Execution Environment.

## 9. Thiết kế playbook an toàn: nhận token → sử dụng → kiểm chứng

Dưới đây là một mô hình kết hợp các biện pháp trên. Nó dùng host `localhost` để giao tiếp API từ controller/EE, chỉ giữ output cần thiết và không in bí mật.

### 9.1. Cấu trúc dự án

~~~text
secure-automation/
├── ansible.cfg
├── inventory/
│   └── hosts.yml
├── group_vars/
│   └── all/
│       └── vault.yml          # được mã hóa bằng Ansible Vault
└── playbooks/
    └── check-api.yml
~~~

Trong `vault.yml` đã mã hóa, sau khi giải mã có biến kiểu:

~~~yaml
# MẪU DỮ LIỆU GIẢ, KHÔNG COMMIT DƯỚI DẠNG PLAINTEXT
service_api_token: "<TOKEN_FROM_APPROVED_SOURCE>"
~~~

Tạo file được mã hóa với công cụ phù hợp:

~~~bash
# Trong controller lab có editor và temp-file an toàn
ansible-vault create group_vars/all/vault.yml
~~~

Với hệ thống thật, có thể lấy token từ secret manager thay cho tệp Vault. Mật khẩu **mở Vault** và token **gọi API** là hai secret khác nhau, cần quyền và chu kỳ xoay riêng.

### 9.2. Playbook mẫu

~~~yaml
# playbooks/check-api.yml
---
- name: Kiểm tra API bằng secret được cấp an toàn
  hosts: localhost
  connection: local
  gather_facts: false

  # Nạp tệp Vault tường minh để không phụ thuộc cơ chế tìm group_vars.
  # Đường dẫn tương đối với thư mục chứa playbook.
  vars_files:
    - ../group_vars/all/vault.yml

  vars:
    deployment_environment: lab

  tasks:
    - name: Gọi endpoint cần token
      ansible.builtin.uri:
        url: "https://api.example.invalid/v1/health"
        method: GET
        headers:
          Authorization: "Bearer {{ service_api_token }}"
        status_code: 200
        return_content: false
      register: api_health
      no_log: true
      changed_when: false

    - name: Xác minh trạng thái được phép hiển thị
      ansible.builtin.assert:
        that:
          - api_health.status | default(0) | int == 200
        fail_msg: "API không đạt yêu cầu; xem kết quả an toàn."
        success_msg: "API trả HTTP 200."

    - name: In bản tóm tắt không chứa secret
      ansible.builtin.debug:
        msg:
          - "Môi trường: {{ deployment_environment }}"
          - "Kết quả: kiểm tra API thành công"
~~~

Chú ý thiết kế:

1. `api_health` có thể giữ thông tin response, nhưng task lấy response được bảo vệ bằng `no_log`.
2. Không có `debug: var=api_health`, cũng không đưa token vào tên task hoặc message.
3. Assertion chỉ kiểm tra status số nguyên.
4. `changed_when: false` phản ánh endpoint GET chỉ đọc theo mục đích; nếu API thực tế gây side effect thì phải thiết kế lại.
5. Không dùng `--diff` để in bản khác biệt chứa secret.
6. Endpoint `api.example.invalid` cố ý là địa chỉ không hoạt động. Người học phải thay bằng endpoint **lab** được phép, có TLS hợp lệ và credential thử nghiệm.

Khi gọi API từ role/collection, nên giữ hợp đồng input rõ ràng: `service_api_token` là biến nhạy cảm được cấp từ bên ngoài, không khai báo mật khẩu thật trong `defaults/main.yml` hay `README`. Mọi module/handler/callback tiêu thụ biến phải được review.

### 9.3. Dùng `--check` và `--diff` an toàn

`--check` mô phỏng những module hỗ trợ check mode, nhưng nó **không bảo đảm dữ liệu không bị ghi log**. Nếu task làm việc với token, vẫn phải đặt `no_log` đúng chỗ và không bật debug/verbose không cần thiết.

`--diff` hữu ích khi render cấu hình từ Jinja2, nhưng có thể hiển thị mật khẩu trong file:

~~~yaml
- name: Triển khai cấu hình có chứa token
  ansible.builtin.template:
    src: app-secrets.conf.j2
    dest: /etc/myapp/app-secrets.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

Dùng cả `no_log: true` và `diff: false` cho task nhạy cảm giúp tránh vô tình in nội dung rõ qua kết quả task hoặc diff. **Hai cờ này không bảo vệ việc file được ghi trên máy đích**: owner/mode, filesystem, backup và quyền đọc file vẫn phải được quản lý.

## 10. Kiểm thử không rò rỉ bằng dữ liệu giả

Đừng thử độ an toàn logging bằng credential production. Hãy tạo **canary secret giả** có chuỗi dễ tìm, chạy trong môi trường cô lập và quét tất cả nơi output được phép truy cập.

### 10.1. Kịch bản kiểm thử

Tạo một playbook lab:

~~~yaml
# playbooks/test-output-safety.yml
---
- name: Kiểm thử che đầu ra bằng token giả
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    fake_token: "FAKE_TOKEN_FOR_OUTPUT_TEST_7f3d2c"

  tasks:
    - name: Tạo một result chứa token giả
      ansible.builtin.set_fact:
        demo_sensitive_value: "{{ fake_token }}"
      register: demo_sensitive_result
      no_log: true

    - name: Xác nhận giá trị vẫn dùng được nội bộ
      ansible.builtin.assert:
        that:
          - demo_sensitive_value == fake_token
        success_msg: "Dữ liệu vẫn khả dụng."
      no_log: true

    - name: Chỉ in thông báo an toàn
      ansible.builtin.debug:
        msg: "Kiểm tra thành công; không hiển thị token giả."
~~~

**Chú ý:** marker trong ví dụ chỉ là chuỗi giả, **không dùng làm mật khẩu**. Không thay nó bằng token thật. Đừng viết task `debug` in biến nhạy cảm rồi tin rằng `no_log` ở task trước đủ bảo vệ.

Chạy với log thử nghiệm được lưu **chỉ trong lab**:

~~~bash
# Tạo bản ghi output kiểm thử, KHÔNG dùng credential thật.
ansible-playbook -i localhost, -c local \
  playbooks/test-output-safety.yml \
  > lab-ansible-output.log 2>&1

# Tìm marker giả trong output; không in lại nội dung nhạy cảm.
if grep -Fq "FAKE_TOKEN_FOR_OUTPUT_TEST_7f3d2c" lab-ansible-output.log; then
  echo "FAIL: có marker giả trong log"
  exit 1
else
  echo "PASS: không thấy marker giả trong log"
fi
~~~

**Điều kiện pass chỉ áp dụng cho output đã quét.** CI còn có thể có AWX Job Events, callback sink, event stream, file log khác và artifact lưu riêng. Nếu cần bao phủ chúng, phải cấu hình một môi trường lab có quyền đọc các nguồn đó và kiểm tra từng kênh; không đủ chỉ quét một file terminal.

Khi kịch bản thử chỉ chạy localhost với secret giả, tránh khiến output của `ansible-config dump` hoặc hệ thống khác chứa credential thực. Luôn kiểm soát việc giữ và dọn file log thử theo chính sách.

### 10.2. Kiểm thử âm tính có kiểm soát

Để chứng minh cơ chế, có thể tạo **một bản thử riêng chỉ dùng fake token**, cố tình thêm task `debug: var=demo_sensitive_result` và quan sát marker xuất hiện trong log của phiên bản Ansible mà nhóm dùng. Sau đó xóa task không an toàn và chạy lại bài test bảo vệ.

Không đặt đoạn âm tính này vào pipeline production hoặc môi trường có credential thật. Mục tiêu là hiểu **chính xác task nào làm lộ giá trị**, không phải tạo thêm log có secret.

### 10.3. Những điểm cần kiểm chứng tại CI và AWX

| Nơi | Kiểm tra bằng marker giả | Giới hạn cần lưu ý |
|---|---|---|
| Terminal của controller | Quét stdout/stderr đã redirect | Không bao gồm file log khác |
| `log_path` | Quét tệp log lab nếu được bật | Thư viện ngoài có thể ghi trực tiếp |
| CI Job log | Truy cập log job thử và tìm marker | Có thể có step khác hoặc log retention khác |
| AWX Job Events | Tìm marker trong sự kiện job thử | RBAC và event persistence phụ thuộc hệ thống |
| Custom callback endpoint | Kiểm tra payload nhận từ job thử | Phải kiểm tra từng callback thực sự được bật |
| Fact cache | Xác nhận không lưu secret (nếu có cấu hình) | Masking output không mã hóa cache |
| Host logs/file artifacts | Kiểm tra script/module có ghi marker không | `no_log` không kiểm soát mọi file trên host |

Ngoài tìm chuỗi rõ, nên cân nhắc **biến thể mã hóa và bản sao rút gọn** theo luồng dữ liệu thực tế, ví dụ một callback tự encode base64 token. Cơ chế exact-match redaction không đảm bảo che dạng đã biến đổi.

## 11. Quy trình phản ứng khi phát hiện lộ secret

Nếu phát hiện bí mật thật trong log:

1. **Giới hạn truy cập ngay:** khoanh vùng Job/CI artifact, tạm hạn chế quyền xem và chia sẻ, ngừng đẩy log sang hệ thống công khai. Không repost nội dung chứa bí mật vào issue.
2. **Đánh giá phạm vi:** xác định secret nào, thời gian, nơi hiển thị, callback/collector nào nhận, ai đã có quyền xem hoặc tải.
3. **Vô hiệu hóa hoặc xoay vòng credential tại hệ thống nguồn** theo mức độ rủi ro. Không chỉ xóa log rồi cho rằng credential cũ an toàn.
4. **Khắc phục nguyên nhân:** bỏ `debug`, sửa task name, thêm `no_log`, giới hạn callback, tắt debug/persistent logs, sửa cache và nguồn file xuất.
5. **Xử lý bản sao:** rà soát log CI, AWX, SIEM, object storage, backups, artifact và retention/khả năng xóa theo chính sách; không tùy tiện xóa bằng chứng điều tra mà không có phối hợp an ninh.
6. **Đánh giá hậu quả:** kiểm tra audit logs/API access của credential bị lộ, dấu hiệu sử dụng bất thường và host/tài nguyên chịu ảnh hưởng.
7. **Kiểm thử ngăn tái diễn:** thêm test marker giả, review mã và cấu hình callback vào CI trước khi cho phép job production chạy lại.
8. **Ghi nhận sau sự cố:** điều chỉnh phân quyền, rotation policy, logging defaults và hướng dẫn xử lý dữ liệu nhạy cảm.

### Tại sao rekey Vault chưa đủ?

Nếu mật khẩu mở **Ansible Vault** bị lộ, rekey file Vault có thể thay khóa bảo vệ bản mã mới, nhưng các bản mã cũ trong Git/backup vẫn có thể mở bằng mật khẩu cũ. Nếu token hoặc mật khẩu của **ứng dụng** đã lộ qua Job Events, phải xử lý chính credential ở hệ thống ứng dụng/cloud/API, không chỉ đổi mật khẩu Vault. Đây là hai vòng đời bí mật khác nhau.

## 12. Checklist bảo vệ đầu ra trước khi triển khai

| Điểm kiểm tra | Câu hỏi bắt buộc | Tiêu chí chấp nhận |
|---|---|---|
| **Nguồn bí mật** | Token được lấy từ đâu? | Vault/secret manager/credential store có kiểm soát |
| **Task arguments** | Task nào truyền secret? | Có `no_log: true` trên task nhạy cảm |
| **Result/`register`** | Task sau có thể in lại secret? | Không debug raw result, chỉ lấy trường cần |
| **`set_fact`/cache** | Có lưu secret lâu dài? | Không dùng `cacheable: true` với secret |
| **`debug`/task name** | Có Jinja2 nội suy secret không? | Chỉ xuất allowlist dữ liệu không nhạy cảm |
| **Callback** | Đã review plugin ngoài chưa? | Không gửi raw result đến dịch vụ không được phép |
| **Logs** | Log đi đến đâu, ai xem được? | RBAC, retention, TLS và vị trí lưu an toàn |
| **Debug mode** | Có `ANSIBLE_DEBUG`/persistent logging? | Tắt ở production trừ ca xử lý sự cố kiểm soát |
| **Diff/verbosity** | Có thể lộ nội dung config? | Dùng `diff: false` và tránh verbosity cao khi nhạy cảm |
| **Managed node** | Script/module tự ghi secret không? | Rà soát syslog, app log, file, backup |
| **Version Ansible** | EE đang dùng ansible-core nào? | Biết có/không có masking từ 2.22 |
| **Kiểm thử** | Đã dùng fake canary token? | Không tìm thấy marker trong các kênh cần bảo vệ |
| **Sự cố** | Nếu token lộ có biết cách rotate không? | Có runbook và người chịu trách nhiệm |

Lưu ý: “Không tìm thấy marker” là điều kiện hữu ích nhưng **không phải bằng chứng tuyệt đối**. Thay đổi dạng chuỗi, plugin ngoài và một số kênh không được quét có thể tạo false negative.

## 13. Bài tập thực hành

**Bối cảnh:** Một role triển khai Java từ AWX cần gọi API lấy token, sử dụng token để kiểm tra artifact, render cấu hình ứng dụng và cuối cùng kiểm tra service. Nhóm đã mã hóa `service_api_token` trong Vault nhưng CI báo rằng credential xuất hiện trong một tập tin log sau đợt kiểm thử.

### Nhiệm vụ

1. Vẽ sơ đồ đường đi của secret từ Vault/credential manager qua biến, task, `register`, `debug`, callback, `log_path`, CI và AWX.
2. Xác định **ít nhất bốn nguồn lộ** từ mã sau: task name có Jinja2 token, `debug: var=auth_result`, `set_fact cacheable: true` và callback gửi raw result.
3. Viết lại task `ansible.builtin.uri` dùng token trong `Authorization` header với `no_log: true`, chỉ kiểm tra HTTP status ở bước sau.
4. Giải thích tại sao `no_log` ở task lấy token **không tự che** việc task sau `debug` in biến `register`.
5. Chọn những thông tin có thể đưa vào log an toàn: HTTP status, tên môi trường, tên host, số lượng máy thành công — xem xét từng trường có được chính sách nhóm cho phép công bố không.
6. Rà soát `ansible.cfg`: tìm `log_path`, `display_args_to_stdout`, `stdout_callback` và `callbacks_enabled`. Giải thích nguy cơ của mỗi tùy chọn.
7. Trong một lab riêng, dùng token giả `FAKE_TOKEN_FOR_OUTPUT_TEST_7f3d2c` để chạy `test-output-safety.yml`; quét terminal log và callback test nếu có.
8. Nếu môi trường chạy `ansible-core 2.22+`, thử filter `register_secret` với dữ liệu giả. Nếu chạy bản cũ hơn, nêu biện pháp thay thế tương thích.
9. Tạo một task `template` ghi file chứa secret với `mode: "0600"`, `no_log: true` và `diff: false`. Giải thích vì sao vẫn cần quản lý quyền trên máy đích.
10. Mô tả lý do không đưa secret thật vào `--extra-vars` trực tiếp trên command line hoặc vào `task name`.
11. Thiết kế policy quyền xem AWX Job Events và CI logs phù hợp với team vận hành.
12. Giả sử secret thật đã lộ ra callback webhook: lập trình tự cô lập log, rotate credential, rà soát hệ thống đích và thêm kiểm thử phòng ngừa.

### Câu hỏi tự kiểm tra

- Mục đích của `no_log: true` ở task là gì? Nó có xóa dữ liệu khỏi `register` không?
- Vì sao phải bảo vệ cả task **sinh token** lẫn task **sử dụng token**?
- Một callback ngoài Ansible có thể làm lộ secret bằng đường nào, ngay cả khi stdout callback không hiển thị?
- `ANSIBLE_DEBUG` khác `ansible.builtin.debug` ra sao, và tại sao phải cẩn thận với cả hai?
- Fact cache có được bảo vệ bởi output masking không?
- `--check --diff` có mặc nhiên an toàn với Jinja2 template chứa mật khẩu không?
- Vai trò của `register_secret` ở ansible-core 2.22 là gì; vì sao nó không thay thế `no_log`?
- Vì sao scan một file output không đủ chứng minh an toàn toàn bộ CI/AWX?
- Nếu token ứng dụng đã lộ thì chỉ rekey Vault có giải quyết hết vấn đề không?

**Tiêu chí đạt:** Người học nhận diện và khắc phục các đường lộ debug/register/callback/log; thực hiện task API có `no_log`, không in secret ở task sau; phân biệt cache với output, kiểm tra bằng token giả; có chính sách logging, quyền truy cập và runbook khi lộ dữ liệu.

## 14. Tổng kết và tài liệu tham khảo

**Bảo vệ bí mật trong Ansible là bảo vệ cả vòng đời dữ liệu, không chỉ mã hóa file.** Vault bảo vệ bí mật khi lưu trong repository; `no_log: true` giúp che output của task nhạy cảm; kỷ luật `register` và `debug` ngăn task sau tái xuất giá trị; review callback và log bảo đảm đầu ra không bị gửi tới hệ thống ngoài quyền kiểm soát. Trong phiên bản `ansible-core 2.22+`, cơ chế secret masking có thể giảm thêm rủi ro nhưng không bao phủ tất cả biến thể và kênh rò rỉ.

Với roles, collections, inventory và execution environments, hãy coi **output an toàn** là một điều kiện kiểm thử bắt buộc trước khi chạy playbook diện rộng. Dùng dữ liệu giả để kiểm chứng, phân quyền tối thiểu cho người chạy/vị trí lưu log và luôn có kế hoạch rotate credential thực sự khi phát hiện lộ.

**Tài liệu chính thức để đối chiếu phiên bản đang sử dụng:**

- [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `log_path`, đầu ra và `no_log`.
- [Ansible — Masking secrets in Ansible output](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_secret_masking.html): cơ chế từ `ansible-core 2.22`, `register_secret` và giới hạn masking.
- [Ansible — Callback plugins](https://docs.ansible.com/projects/ansible/latest/plugins/callback.html): phân loại và cấu hình callback.
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `ANSIBLE_DEBUG`, `stdout_callback`, `display_args_to_stdout` và cấu hình log.
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html): Vault và nguồn biến được mã hóa.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when` và tác động đến kết quả.

