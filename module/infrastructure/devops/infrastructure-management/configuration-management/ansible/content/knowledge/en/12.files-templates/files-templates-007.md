# Tải dữ liệu bằng `get_url` hoặc `uri` và kiểm tra chứng thư hoặc checksum

Trong quản lý cấu hình hạ tầng với Ansible, nhiều tác vụ cần lấy dữ liệu từ nguồn bên ngoài: gói cài đặt, tệp cấu hình mẫu, danh sách chứng thư CA, bản phát hành ứng dụng hoặc phản hồi JSON của một API. Tải được dữ liệu mới chỉ là bước đầu. Người vận hành còn phải trả lời: **đã kết nối đúng máy chủ chưa, nội dung có bị sửa đổi không, và tệp tải về có thật sự là bản được phép triển khai không?**

Hai module thường dùng là **`ansible.builtin.get_url`** để tải tệp về máy được quản lý và **`ansible.builtin.uri`** để trao đổi HTTP/HTTPS với web service, lấy nội dung hoặc lưu phản hồi vào tệp. Việc kiểm tra **chứng thư TLS** và **checksum** giải quyết các rủi ro khác nhau; không nên xem chúng là hai lựa chọn hoàn toàn thay thế được cho nhau.

Bài thuộc chương **Tệp và mẫu**, kết nối kiến thức về inventory, playbook, biến Jinja2, Vault và kiểm tra thay đổi trước khi chạy để xây dựng quy trình lấy dữ liệu có thể lặp lại và đáng tin cậy trên nhiều máy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn `get_url` hay `uri` theo mục tiêu tải artifact hoặc tương tác API.
- Hiểu lệnh HTTP chạy từ máy nào, nơi lưu `dest`, và cách dùng `delegate_to` khi muốn tải trên controller.
- Cấu hình `validate_certs: true`, xử lý chứng thư do CA nội bộ ký và tránh vô hiệu hóa xác minh TLS.
- Dùng `checksum: "sha256:<digest>"` của `get_url`; nhận biết hạn chế khi lấy checksum từ URL khác.
- Kiểm tra hash riêng bằng `stat` và `assert` nếu tải tệp qua `uri`.
- Phân biệt tính toàn vẹn của nội dung với xác thực nguồn phát hành, đồng thời bảo vệ token và header HTTP.
- Thực hành hai module trên localhost với một HTTP server chỉ phục vụ loopback, không cần máy đích bên ngoài.

## 1. Chọn đúng module theo mục đích

| Tiêu chí | `ansible.builtin.get_url` | `ansible.builtin.uri` |
| --- | --- | --- |
| Mục tiêu chính | Đảm bảo một tệp được tải từ URL đến đường dẫn đích. | Gửi HTTP request, đọc status, headers, JSON/body, hoặc lưu body vào tệp. |
| Giao thức | HTTP, HTTPS và FTP. | HTTP và HTTPS. |
| Thao tác thường gặp | Tải artifact, gói phát hành, file nhị phân, file cấu hình. | Gọi REST API GET/POST/PUT, đọc manifest, kiểm tra endpoint, tải body có điều kiện. |
| Tham số trung tâm | `url`, `dest`, `checksum`, `mode`. | `url`, `method`, `headers`, `status_code`, `return_content`, `dest`. |
| Kiểm tra TLS | `validate_certs: true` (mặc định). | `validate_certs: true` (mặc định); có `ca_path` cho CA PEM. |
| So sánh checksum tải về | **Có**: tham số `checksum`. | **Không có tham số `checksum` tương đương**; dùng `stat`/`assert` hoặc quy trình xác minh riêng. |
| Tính idempotent | Tối ưu cho quản lý tệp; ảnh hưởng bởi `dest`, `checksum`, `force`. | Tùy phương thức và endpoint; không nên giả định POST hoặc lưu `dest` là idempotent. |
| Chế độ `--check` | Hỗ trợ **một phần**, có thể dự đoán `changed` sai. | Không hỗ trợ check mode theo tài liệu module. |

Ví dụ lựa chọn:

- Muốn đưa `agent-2.4.1.tar.gz` vào `/opt/agent/` với hash đã được duyệt: dùng `get_url`.
- Muốn gọi `GET /api/releases/2.4.1` để nhận JSON mô tả phiên bản, URL và metadata: dùng `uri`.
- Muốn tải nội dung nhị phân bằng `uri` vì API có cơ chế xác thực hoặc phản hồi đặc biệt: có thể dùng `dest`, **nhưng phải xác minh checksum riêng** nếu cần bảo đảm toàn vẹn.

## 2. Dữ liệu được tải xuống ở đâu?

Mặc định, cả `get_url` và `uri` là module thực thi trên **máy được play chọn** (managed node), không tự động tải tệp vào máy điều khiển Ansible.

```text
Control node (chạy ansible-playbook)
       |
       | SSH / kết nối Ansible
       v
Managed node: web01
       |
       | HTTP/HTTPS request từ chính web01
       v
Máy chủ phát hành / API
       |
       | phản hồi hoặc dữ liệu tải về
       v
Managed node: /opt/agent/agent.tar.gz
```

Ví dụ:

```yaml
- name: Tai artifact tren may web
  hosts: web
  tasks:
    - name: Tai goi phat hanh
      ansible.builtin.get_url:
        url: "https://releases.example.org/agent/2.4.1/agent.tar.gz"
        dest: "/opt/agent/agent-2.4.1.tar.gz"
        mode: "0644"
        validate_certs: true
```

Ví dụ là tình huống triển khai, URL thuộc tên miền tài liệu, không phải artifact có thật. Đường dẫn `dest` thuộc máy `web01` được chọn bởi inventory; nơi đó cần quyền ghi và khả năng kết nối HTTPS tới URL.

Nếu muốn request phát ra **từ controller**, ví dụ API chỉ cho phép IP của runner:

```yaml
- name: Kiem tra trang thai API tu controller
  ansible.builtin.uri:
    url: "https://api.example.org/health"
    method: GET
    status_code: 200
    validate_certs: true
  delegate_to: localhost
  run_once: true
```

`delegate_to: localhost` chuyển việc thực thi task đến máy điều khiển; `run_once` giảm việc gọi API lặp lại cho nhiều host trong những trường hợp phù hợp. **Lưu ý:** với play có `serial`, `run_once` có thể chạy một lần cho mỗi batch, không mặc định một lần cho cả playbook. Nếu cần request đúng một lần toàn cục, thường thiết kế một play riêng `hosts: localhost`.

Khi dùng `uri` với `dest` dưới `delegate_to: localhost`, tệp cũng được lưu trên controller. Khi dùng `get_url` với `hosts: web`, tệp được tải tại từng máy web, tránh phải copy từ controller sang nhiều host nhưng mỗi máy cần truy cập tới nguồn phát hành.

## 3. Kiểm tra chứng thư TLS: xác thực server và kênh truyền

HTTPS thiết lập kết nối TLS giữa máy gửi request và server. Khi `validate_certs: true`, client sẽ xác minh chứng thư server theo chuỗi tin cậy và tên máy chủ, đồng thời kiểm tra các điều kiện hợp lệ có liên quan như thời hạn chứng thư. **Cài đúng CA tin cậy** là một phần của việc này.

| Cơ chế | Trả lời câu hỏi | Không tự bảo đảm |
| --- | --- | --- |
| HTTPS + `validate_certs: true` | Client đang dùng kết nối TLS tới server có chứng thư được chấp nhận cho hostname yêu cầu. | Artifact ở server không bị chủ sở hữu hoặc hệ thống phát hành thay đổi. |
| `checksum: sha256:...` | Bytes nhận về có khớp giá trị hash kỳ vọng không. | Hash kỳ vọng đến từ nguồn độc lập, đáng tin; danh tính người phát hành. |
| Chữ ký số của bản phát hành | Nếu xác minh đúng khóa tin cậy: artifact do bên giữ khóa ký phát hành và không bị chỉnh sửa sau khi ký. | Tính an toàn của chính phần mềm hoặc quyết định phê duyệt phiên bản. |

Tách ba lớp này giúp tránh nhầm lẫn giữa **bảo vệ đường truyền**, **kiểm tra tính toàn vẹn** và **xác thực nguồn phát hành**.

### 3.1. Giữ `validate_certs: true`

Với cả hai module, đây là giá trị mặc định; khai báo tường minh giúp tài liệu triển khai rõ chính sách:

```yaml
- name: Doc metadata HTTPS
  ansible.builtin.uri:
    url: "https://api.example.org/releases/current"
    method: GET
    validate_certs: true
    status_code: 200
  register: release_info
```

**Không coi `validate_certs: false` là cách sửa lỗi chứng thư.** Khi bỏ xác minh chứng thư, kết nối TLS không còn bảo đảm client đang giao tiếp với endpoint dự kiến, tạo cơ hội cho tấn công trung gian hoặc nhận nội dung bị thay thế. Điều này đặc biệt nguy hiểm khi request chứa token hoặc tệp tải về sẽ được thực thi.

### 3.2. Chứng thư của CA nội bộ hoặc server private

Trong nội bộ doanh nghiệp, server `artifacts.internal.example` có thể sử dụng chứng thư do một CA riêng của tổ chức ký. Nếu máy chạy request chưa tin CA này, module có thể báo lỗi xác minh TLS.

Hướng xử lý:

1. Kiểm tra URL và hostname có khớp chứng thư server không, đồng thời kiểm tra thời gian hệ thống.
2. Xác nhận CA của server là CA được tổ chức phê duyệt, không tự tin một chứng thư được gửi qua kênh không an toàn.
3. Với `uri`, có thể sử dụng `ca_path` trỏ tới file CA PEM trên **máy chạy module**:

```yaml
- name: Doc API noi bo bang CA duoc tin cay
  ansible.builtin.uri:
    url: "https://artifacts.internal.example/api/releases"
    method: GET
    validate_certs: true
    ca_path: "/etc/ssl/company-ca.pem"
    status_code: 200
```

File `/etc/ssl/company-ca.pem` phải tồn tại và được quản lý an toàn trên host thực thi task. Đây là file chứng thư CA tin cậy, không phải file private key.

4. Với `get_url`, tài liệu module không cung cấp tham số `ca_path` như `uri`. Cách thông dụng là **cài CA tin cậy vào trust store phù hợp trên host thực thi**, rồi tiếp tục dùng `validate_certs: true`. Quy trình cài đặt/điều chỉnh trust store phụ thuộc hệ điều hành và môi trường Python/TLS, cần kiểm thử theo tổ chức.
5. Nếu API yêu cầu **mTLS**, hai module còn hỗ trợ `client_cert` và `client_key` để trình bày chứng thư phía client. Đây là xác thực client riêng biệt với việc tin cậy chứng thư server; private key phải được bảo vệ.

### 3.3. Redirect, proxy và credential

Các request có thể đi qua proxy hoặc HTTP redirect. Mặc định cả hai module có thể sử dụng proxy được khai báo trong môi trường của máy thực thi; `use_proxy: false` chỉ nên dùng khi mạng và chính sách cho phép truy cập trực tiếp.

Khi request mang header `Authorization`, hãy giới hạn việc chuyển tiếp header này khi bị redirect:

```yaml
- name: Goi API voi token an toan
  ansible.builtin.uri:
    url: "https://api.example.org/v1/releases"
    method: GET
    headers:
      Authorization: "Bearer {{ api_token }}"
      Accept: "application/json"
    validate_certs: true
    unredirected_headers:
      - Authorization
    status_code: 200
  no_log: true
```

`unredirected_headers` ngăn các header đã liệt kê bị gửi lại trên request theo redirect; cần kiểm tra luồng xác thực của API nếu server dựa vào redirect. Khi API không cần redirect, có thể đặt `follow_redirects: none` (đối với `uri`). Ngoài ra, lưu `api_token` bằng Ansible Vault hoặc kho secrets; tránh nhúng token trong URL và tránh in response chứa bí mật bằng `debug`. `no_log: true` hỗ trợ giảm nguy cơ lộ output nhưng không thay thế việc quản lý secrets.

## 4. Dùng `get_url` để tải artifact và xác minh SHA-256

**`ansible.builtin.get_url` phù hợp khi mục tiêu cuối là một tệp trên host.** Tham số `checksum` giúp module so sánh hash của nội dung tải về với hash được kỳ vọng.

### 4.1. Mẫu cơ bản với checksum cố định

```yaml
---
- name: Tai artifact theo phien ban da duyet
  hosts: web
  become: true
  vars:
    artifact_url: "https://releases.example.org/agent/2.4.1/agent.tar.gz"
    # Cung cap trusted_sha256 (64 ky tu hex) tu nguon da xac minh.
  tasks:
    - name: Tai artifact va xac minh SHA-256
      ansible.builtin.get_url:
        url: "{{ artifact_url }}"
        dest: "/opt/agent/agent-2.4.1.tar.gz"
        checksum: "sha256:{{ trusted_sha256 | mandatory }}"
        mode: "0644"
        validate_certs: true
        timeout: 30
```

Để dùng mẫu trên, bạn phải cung cấp **`trusted_sha256` thật**, được lấy từ nguồn phát hành tin cậy và kiểm tra độc lập trước khi chạy. Không có giá trị hash cố định được bịa ra trong ví dụ vì hash phải khớp đúng artifact thực.

`checksum` có cú pháp:

```text
<thuật_toán>:<giá_trị_hex>

Ví dụ cấu trúc: sha256:<64 ký tự hex đã được xác minh>
```

Theo tài liệu Ansible, module cũng chấp nhận `<algorithm>:<URL tệp checksum>`, chẳng hạn:

```yaml
checksum: "sha256:https://releases.example.org/agent/2.4.1/SHA256SUMS"
```

Tệp checksum từ URL phải chứa digest đúng định dạng mà module có thể xử lý. Khi artifact và checksum đều lấy từ cùng một server có thể bị chiếm quyền, kẻ tấn công có thể thay **cả hai**; checksum vẫn khớp nhưng không chứng minh bản phát hành là hợp lệ. Với artifact quan trọng, ưu tiên hash được duyệt và **ghim trong cấu hình đáng tin cậy**, hoặc xác minh chữ ký số bằng khóa đã tin cậy.

**Vì sao dùng SHA-256?** Đây là lựa chọn thông dụng để kiểm tra toàn vẹn artifact; không nên ưu tiên MD5/SHA-1 cho xác thực phát hành mới vì có hạn chế về an toàn va chạm. Thuật toán khả dụng phụ thuộc `hashlib`/OpenSSL trên máy chạy module; hệ thống chế độ FIPS có thể không cho dùng MD5.

### 4.2. `dest`, `force` và tính idempotent

| Tình huống | Hành vi cần hiểu |
| --- | --- |
| `dest` là đường dẫn **file**, chưa tồn tại | `get_url` cần tải tệp mới. |
| `dest` là file đã tồn tại, có `checksum` khớp | Có thể bỏ qua tải lại khi `force: false`. |
| File đã tồn tại nhưng checksum **không khớp** | Module sẽ tải lại và xác minh theo digest kỳ vọng; tải sai digest dẫn đến thất bại. |
| Không có `checksum`, file đã tồn tại, `force: false` (mặc định) | Thông thường module không tải lại chỉ vì nội dung trên server thay đổi. |
| `force: true` | Yêu cầu tải lại kể cả đã có file; module chỉ thay file đích khi nội dung khác. |
| `dest` là **thư mục** | Tên file được chọn từ URL/server; module tải lại khi chạy, độc lập với `force`/`checksum`, nhưng chỉ thay file nếu nội dung thay đổi. |

Đối với bản phát hành quan trọng, nên dùng **tên file cụ thể có phiên bản** và checksum đã duyệt. Điều này dễ kiểm tra và hạn chế trường hợp thay artifact nhưng giữ nguyên URL cùng tên. `mode: "0644"` thể hiện quyền file dự kiến; với dữ liệu có độ nhạy cao, cần đặt quyền chặt hơn và kiểm soát owner/group.

### 4.3. Kiểm tra kết quả task

```yaml
- name: Luu ket qua download
  ansible.builtin.get_url:
    url: "{{ artifact_url }}"
    dest: "/opt/agent/agent-2.4.1.tar.gz"
    checksum: "sha256:{{ trusted_sha256 | mandatory }}"
    mode: "0644"
    validate_certs: true
  register: download_result

- name: Bao cao trang thai khong tiet lo secret
  ansible.builtin.debug:
    msg:
      - "changed={{ download_result.changed }}"
      - "dest={{ download_result.dest }}"
```

Đầu ra module có thể chứa `dest`, `elapsed`, `checksum_src`, `checksum_dest` hoặc metadata khác. Không coi các trường kiểm tra SHA-1 nội bộ mang tên `checksum_src`/`checksum_dest` là bằng chứng thay thế cho việc xác minh SHA-256 được yêu cầu trong tham số `checksum`.

Nếu cần xác minh lại hash tại một thời điểm khác, dùng `ansible.builtin.stat` với `checksum_algorithm: sha256` rồi so sánh với digest đã duyệt.

## 5. Dùng `uri` để đọc HTTP API hoặc tải body

`ansible.builtin.uri` phù hợp khi cần làm việc với **giao thức HTTP**, ví dụ kiểm tra status code, gửi header, đọc JSON, gọi API có authentication hoặc dùng các phương thức ngoài GET.

### 5.1. Đọc manifest JSON bằng HTTPS

```yaml
- name: Doc thong tin phien ban tu release API
  ansible.builtin.uri:
    url: "https://api.example.org/v1/releases/2.4.1"
    method: GET
    headers:
      Accept: application/json
    validate_certs: true
    status_code: 200
    return_content: true
  register: release_response

- name: Xac minh response co cau truc du kien
  ansible.builtin.assert:
    that:
      - release_response.status == 200
      - release_response.json is mapping
      - release_response.json.sha256 is defined
      - release_response.json.sha256 is match('^[0-9a-fA-F]{64}$')
    fail_msg: "Release API khong tra ve metadata SHA-256 hop le"
```

Đây là ví dụ API **giả định** cần trả JSON với key `sha256` và header Content-Type phù hợp. Module `uri` có thể phân tích JSON vào `release_response.json` nếu response là JSON với Content-Type `application/json`; `return_content: true` đưa body vào `content` để có thể xem khi cần. Dữ liệu thực tế phụ thuộc API, phải kiểm tra schema và xử lý response thiếu trường.

**Cảnh báo bảo mật:** xác minh cú pháp 64 ký tự hex **không tự chứng minh** hash đó đáng tin. Nếu API cũng bị kẻ tấn công kiểm soát, giá trị hash có thể được thay đổi. Cần chính sách ghim hash, chữ ký phát hành hoặc kiểm soát nguồn dữ liệu độc lập nếu yêu cầu xác thực artifact.

### 5.2. Lưu response HTTP vào file bằng `uri`

```yaml
- name: Luu artifact qua endpoint GET
  ansible.builtin.uri:
    url: "https://downloads.example.org/releases/2.4.1/agent.tar.gz"
    method: GET
    dest: "/var/tmp/agent-2.4.1.tar.gz.part"
    status_code: 200
    validate_certs: true
  register: uri_download
```

Khi chỉ cần tải artifact, `get_url` thường là lựa chọn tự nhiên hơn vì có sẵn `checksum`. Nếu dùng `uri` với `dest`, cần tách rõ **lưu bytes** và **xác minh bytes**. `uri` không có tham số checksum native tương đương `get_url`.

Mẫu kiểm tra sau tải:

```yaml
- name: Tinh SHA-256 cua tep staging
  ansible.builtin.stat:
    path: "/var/tmp/agent-2.4.1.tar.gz.part"
    get_checksum: true
    checksum_algorithm: sha256
  register: staged_artifact

- name: Dung lai neu tep khong hop le
  ansible.builtin.assert:
    that:
      - staged_artifact.stat.exists
      - staged_artifact.stat.isreg
      - staged_artifact.stat.checksum == (trusted_sha256 | mandatory)
    fail_msg: "SHA-256 khong khop: khong duoc phat hanh artifact"
```

Sau khi kiểm tra thành công, quy trình triển khai có thể chuyển tệp staging sang đường dẫn chính thức và cài đặt quyền phù hợp, ví dụ qua một task `copy` với `remote_src: true`. Nếu kiểm tra thất bại, **không được sử dụng tệp staging**. Với artifact nhạy cảm, giới hạn quyền đọc thư mục staging và dọn tệp sai hash theo quy trình an toàn.

`uri` còn hỗ trợ `status_code` là danh sách mã chấp nhận được, ví dụ `[200, 202]` khi API có contract như vậy. Không coi `status: 200` một mình là xác minh nội dung. Nếu API dùng `POST` hay `PUT`, lưu ý các lệnh đó **có thể thay đổi trạng thái server**, ngay cả khi playbook không thay file trên host.

## 6. `checksum` và chữ ký số không phải cùng một thứ

Giả sử một artifact được tải qua HTTPS:

```text
Kết nối TLS tin cậy
       |
       v
Nhận bytes artifact
       |
       v
Tính SHA-256 thực tế --- so sánh ---> SHA-256 kỳ vọng từ nguồn đã duyệt
       |                                  |
       +------ KHỚP ----------------------+
                  |
                  v
          Có thể tiếp tục xử lý
```

Checksum có ích để phát hiện tải thiếu, lỗi truyền hoặc nội dung khác với digest đã ghim. Nhưng nếu hash kỳ vọng được lấy một cách không an toàn cùng với artifact, một đối thủ có quyền sửa nguồn có thể khiến cả file và hash cùng thay đổi.

Với chuỗi cung ứng phần mềm quan trọng, hãy xem xét:

1. Ghim phiên bản và SHA-256 trong repository cấu hình qua quy trình review, hoặc dùng nguồn manifest được xác thực độc lập.
2. Khi nhà phát hành cung cấp chữ ký số, kiểm tra chữ ký và khóa công khai đã được phân phối qua kênh đáng tin trước khi cài artifact.
3. Chỉ thực thi hoặc giải nén artifact **sau khi** kiểm tra thành công, và không cho phép file chưa xác minh đi vào đường dẫn chạy production.
4. Bảo vệ cả kho lưu artifact và hệ thống CI/CD; checksum không thay thế việc quản trị nguồn phát hành.

Không có tham số `checksum` nào của `get_url` tự chứng minh artifact có chữ ký hợp lệ. Chữ ký số phải được xác minh bằng cơ chế phù hợp riêng.

## 7. Hạn chế trong check mode và xác minh khi chạy thật

Tùy chọn `ansible-playbook --check` hữu ích cho nhiều module quản lý trạng thái, nhưng có giới hạn quan trọng với tải dữ liệu:

| Module | Hành vi check mode cần lưu ý |
| --- | --- |
| `get_url` | Chỉ hỗ trợ **một phần**: có thể dùng HTTP HEAD để kiểm tra URL, **không tải nội dung đầy đủ để so hash** và dự đoán `changed` có thể sai. |
| `uri` | Tài liệu module ghi **không hỗ trợ check mode**, nên task có thể bị skip trong check mode. |

Vì vậy:

- `--check` **không xác nhận** rằng bản phát hành sẽ qua kiểm tra SHA-256 khi tải thật.
- URL có thể trả HEAD khác GET; một check mode thành công không chứng minh body có sẵn hay nội dung đúng.
- Khi cần kiểm thử, dùng phòng lab/staging được phép tải thật với một bản phát hành đã ghim hash.
- Kết hợp kiểm tra inventory (`--list-hosts`), quyền ghi đích, đường truyền TLS, hash và trạng thái trả về; không chỉ nhìn `changed`.

Đối với module `uri`, đừng thêm `check_mode: false` một cách tùy tiện để ép chạy POST/PUT trong lúc người vận hành dự kiến chỉ mô phỏng thay đổi. Nếu một task được cố ý cho chạy trong check mode, cần xét tác động thực tế của request.

## 8. Bài thực hành: tải cùng nội dung bằng hai module và kiểm tra SHA-256

Phòng lab này thực hiện trên **localhost Linux** với Ansible và Python 3 đã cài. Nó sử dụng HTTP **chỉ trên loopback `127.0.0.1`** để tập trung quan sát việc tải dữ liệu và checksum, **không dùng HTTP thường cho artifact production**. Phần xác thực TLS/CA đã được trình bày ở mục 3 và chỉ nên thử trên HTTPS server được ủy quyền.

### Bước 1 — Tạo một artifact nhỏ và hash kỳ vọng

Trên terminal A:

```bash
mkdir -p ~/ansible-url-lab/served ~/ansible-url-lab/downloads
cd ~/ansible-url-lab

printf 'ansible-demo-artifact-v1\n' > served/payload.txt
sha256sum served/payload.txt | awk '{print $1}' > trusted.sha256

# In ra digest de quan sat (khong phai secret).
cat trusted.sha256
```

Tệp `trusted.sha256` trong lab là một hash tạo từ file thử nghiệm. Trong production, **hash phải được xác minh từ nguồn đáng tin trước khi chấp nhận**; không nên tự tính lại hash của artifact vừa tải rồi dùng làm "hash kỳ vọng", vì cách đó không phát hiện việc nguồn bị thay đổi.

### Bước 2 — Mở HTTP server chỉ trên loopback

Vẫn ở terminal A:

```bash
cd ~/ansible-url-lab/served
python3 -m http.server 8765 --bind 127.0.0.1
```

Giữ terminal này mở trong thời gian thực hành. Server chỉ phục vụ `127.0.0.1:8765` và không yêu cầu credential. Không đặt file nhạy cảm trong thư mục `served`.

### Bước 3 — Tạo playbook dùng cả `get_url` và `uri`

Mở terminal B:

```bash
cd ~/ansible-url-lab
cat > download-lab.yml <<'EOF'
---
- name: Kiem tra tai du lieu va checksum tren localhost
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    endpoint: "http://127.0.0.1:8765/payload.txt"
    trusted_digest: "{{ lookup('ansible.builtin.file', 'trusted.sha256') | trim }}"
  tasks:
    - name: Tai voi get_url va xac minh SHA-256
      ansible.builtin.get_url:
        url: "{{ endpoint }}"
        dest: "{{ playbook_dir }}/downloads/payload-get.txt"
        checksum: "sha256:{{ trusted_digest }}"
        mode: "0644"
      register: get_result

    - name: Tai cung tep bang uri GET
      ansible.builtin.uri:
        url: "{{ endpoint }}"
        method: GET
        dest: "{{ playbook_dir }}/downloads/payload-uri.txt"
        status_code: 200
        mode: "0644"
      register: uri_result

    - name: Tinh SHA-256 cho tep do uri tai
      ansible.builtin.stat:
        path: "{{ playbook_dir }}/downloads/payload-uri.txt"
        get_checksum: true
        checksum_algorithm: sha256
      register: uri_file

    - name: Xac nhan body cua uri co checksum dung
      ansible.builtin.assert:
        that:
          - uri_file.stat.exists
          - uri_file.stat.isreg
          - uri_file.stat.checksum == trusted_digest
        fail_msg: "Body tai bang uri khong khop SHA-256"

    - name: In tom tat thuc hanh
      ansible.builtin.debug:
        msg:
          - "get_url changed={{ get_result.changed }}"
          - "uri HTTP status={{ uri_result.status }}"
          - "uri sha256={{ uri_file.stat.checksum }}"
EOF
```

Lưu ý: ví dụ cố ý dùng `http://127.0.0.1` nên không kiểm tra chứng thư TLS; với URL HTTPS thật, giữ `validate_certs: true`. Hai task tải thực hiện trên localhost do `hosts: localhost` và `connection: local`. File `trusted.sha256` được đọc từ controller bằng lookup `ansible.builtin.file`, còn nội dung HTTP được lấy từ web server đang chạy ở terminal A.

### Bước 4 — Kiểm tra cú pháp và chạy thật

```bash
ansible-playbook -i 'localhost,' download-lab.yml --syntax-check
ansible-playbook -i 'localhost,' download-lab.yml
```

Kết quả mong đợi: `get_url` tải một tệp có digest khớp; `uri` trả HTTP status `200` và lưu phản hồi vào file khác; task `stat` tính SHA-256; task `assert` thành công nếu hai file chứa cùng nội dung mong đợi.

Chạy playbook lần thứ hai để so sánh trạng thái. Với `get_url`, file đích và checksum đã khớp thì module có thể bỏ qua tải lại. Không suy luận module `uri` phải báo `changed=false` tương tự: nó hướng đến giao tiếp HTTP và có quy tắc quản lý file riêng.

### Bước 5 — Chủ động tạo checksum mismatch

Trong terminal B, thay nội dung **file nguồn ở phòng lab** rồi chạy lại:

```bash
printf 'ansible-demo-artifact-TAMPERED\n' > served/payload.txt
ansible-playbook -i 'localhost,' download-lab.yml
```

`trusted.sha256` vẫn chứa digest cũ, nên `get_url` sẽ phát hiện dữ liệu không phù hợp và task dự kiến thất bại. Đây là lỗi có chủ đích để quan sát cơ chế **không chấp nhận artifact sai checksum**. Không sử dụng file mới làm artifact hợp lệ chỉ vì server vẫn trả HTTP `200`.

Khôi phục nguồn rồi chạy lại:

```bash
printf 'ansible-demo-artifact-v1\n' > served/payload.txt
ansible-playbook -i 'localhost,' download-lab.yml
```

Khi kết thúc bài, dừng HTTP server ở terminal A bằng `Ctrl+C`. Bài lab không cần cấu hình SSH, không yêu cầu `root` và chỉ ghi tệp dưới `~/ansible-url-lab`.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `CERTIFICATE_VERIFY_FAILED` hoặc lỗi xác minh TLS | CA chưa tin cậy, hostname không khớp, chứng thư hết hạn hoặc chuỗi chứng thư thiếu. | Kiểm tra URL, đồng hồ hệ thống, CA/chain, trust store trên host chạy request; với `uri`, xem `ca_path`. |
| Chạy được khi `validate_certs: false` nhưng lỗi với `true` | Môi trường thiếu CA tin cậy hoặc endpoint TLS cấu hình sai. | Sửa chứng thư/trust store; không dùng `false` làm giải pháp production. |
| `checksum mismatch` ở `get_url` | File khác nội dung được duyệt, hash nhầm phiên bản hoặc digest nhập sai. | Kiểm tra phiên bản URL, hash nguồn độc lập, tệp đã tải; không tự cập nhật hash để “cho qua”. |
| `get_url` không tải lại khi URL có nội dung mới | `dest` file tồn tại, `force: false`, không có checksum mới. | Dùng artifact được version hóa và checksum ghim; xem hành vi `force` theo nhu cầu. |
| File bị tải lại mỗi lần dù không đổi | `dest` được khai báo là thư mục thay vì đường dẫn file cụ thể. | Dùng `dest` là file khi muốn quản lý theo tên và checksum rõ ràng. |
| `uri` trả 200 nhưng hash sai | API trả nội dung khác artifact kỳ vọng; HTTP 200 không chứng minh bytes đúng. | `stat` với SHA-256 và `assert`, không phát hành file sai hash. |
| `uri` không có `checksum` | Module thiên về HTTP request/response. | Dùng `get_url` nếu tải artifact; hoặc tải staging bằng `uri` và xác minh riêng. |
| `401` / `403` | Thiếu token, thông tin xác thực sai hoặc không đủ quyền. | Kiểm tra quyền và cơ chế auth đúng API; dùng Vault, `no_log`; không đưa token lên URL/log. |
| `404` hoặc redirect bất thường | URL bản phát hành sai, đổi vị trí hoặc endpoint yêu cầu redirect. | Kiểm tra URL, `status_code`, `follow_redirects`; bảo vệ `Authorization` qua `unredirected_headers`. |
| `get_url` timeout trên máy đích nhưng controller truy cập được | Request chạy từ managed node, khác routing, DNS hoặc proxy. | Kiểm tra mạng và proxy trên host thực thi; cân nhắc `delegate_to: localhost` khi đúng kiến trúc. |
| `--check` báo changed dù không cần cập nhật | `get_url` chỉ hỗ trợ check mode một phần. | Xác minh trên staging bằng lần tải thật, kiểm tra checksum; không kết luận từ check mode. |
| Permission denied ghi `dest` | Tài khoản kết nối không có quyền tới thư mục. | Dùng đường dẫn được cấp quyền, `become` khi được phép; đặt owner/mode phù hợp. |
| Artifact tải đúng nhưng vẫn không tin được | Hash được lấy cùng nguồn bị chiếm quyền; chưa xác minh chữ ký hoặc nguồn phát hành. | Dùng hash được duyệt độc lập, ký số, quản lý khóa tin cậy và quy trình phê duyệt. |
| Ví dụ lab trả connection refused | Terminal HTTP server chưa chạy, port khác hoặc chỉ định sai IP. | Xác minh server lắng nghe `127.0.0.1:8765`, URL trong playbook và terminal A. |

## 10. Checklist vận hành trước khi đưa artifact vào production

1. **Phạm vi:** Xác định đúng inventory, `hosts:`, `--limit`; dùng `--list-hosts` trước khi chạy nhiều máy.
2. **Nguồn dữ liệu:** Ghim phiên bản, URL hoặc API contract; đánh giá chủ sở hữu và độ tin cậy của nguồn phát hành.
3. **Xác thực TLS:** Dùng HTTPS, giữ `validate_certs: true`; cài CA nội bộ đúng nơi request chạy nếu cần.
4. **Toàn vẹn:** Có SHA-256 kỳ vọng đã được xác minh độc lập; khi dùng `uri` với file, thực hiện bước `stat`/`assert`.
5. **Nguồn gốc phát hành:** Với phần mềm quan trọng, xác minh chữ ký số nếu có và quản lý khóa công khai đáng tin.
6. **Credential:** Giới hạn quyền token, giữ bí mật trong Vault/secret manager, ngăn header `Authorization` rò rỉ qua redirect và log.
7. **Đường dẫn đích:** Dùng đường dẫn file cụ thể, quyền sở hữu/mode rõ ràng và đường dẫn staging nếu cần; không cài artifact trước khi xác minh.
8. **Kiểm thử:** Hiểu giới hạn `--check`; xác thực bằng lần chạy thật trên môi trường thử nghiệm, không dùng production làm nơi thử hash sai.
9. **Quan sát:** Theo dõi status code, `changed`, lỗi checksum/TLS và ghi log vừa đủ, tránh in secrets hoặc response nhạy cảm.
10. **Khôi phục:** Có phương án quay lại phiên bản đã biết, lưu dấu vết artifact được duyệt và dừng quy trình khi nguồn hoặc hash sai.

## 11. Câu hỏi tự kiểm tra

1. Khi cần tải tệp nhị phân và kiểm tra SHA-256 trực tiếp trong task, nên ưu tiên `get_url` hay `uri`? Vì sao?
2. Khi cần gửi request GET, đọc JSON và kiểm tra mã trạng thái, module nào phù hợp hơn?
3. `validate_certs: true` xác minh điều gì, và vì sao chưa đủ để tin một bản phát hành?
4. Khác biệt giữa `checksum: "sha256:..." ` và `validate_certs: true` là gì?
5. Vì sao một file checksum được tải từ cùng server bị tấn công không bảo đảm authenticity?
6. Trong play `hosts: web`, `get_url` ghi `dest` trên controller hay từng máy web? Điều gì xảy ra với `delegate_to: localhost`?
7. `uri` có tự kiểm tra checksum SHA-256 bằng tham số `checksum` không? Nếu không, kết hợp những module nào?
8. Vì sao không nên dùng `validate_certs: false` để chữa lỗi CA nội bộ?
9. Tại sao kết quả `--check` của `get_url` chưa bảo đảm file thật sẽ qua được xác minh hash?
10. Nếu `get_url` không tải lại file đích đã tồn tại mặc dù server đổi nội dung, bạn sẽ kiểm tra các tùy chọn nào?

**Gợi ý:** (1) `get_url`, hỗ trợ `checksum` native; (2) `uri`; (3) danh tính TLS server/đường truyền, không bảo đảm artifact hợp lệ; (4) tính toàn vẹn nội dung so với xác thực kết nối; (5) cả artifact và hash có thể cùng bị sửa; (6) trên từng web host, hoặc controller khi delegate; (7) không, dùng `stat` với `checksum_algorithm: sha256` rồi `assert`; (8) vô hiệu hóa xác thực server, phải bổ sung CA đúng cách; (9) check mode dùng HEAD và không kiểm tra toàn bộ bytes; (10) `dest` là file/thư mục, `force` và checksum dự kiến.

## Tài liệu tham khảo

- [Ansible — `ansible.builtin.get_url` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html)
- [Ansible — `ansible.builtin.uri` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html)
- [Ansible — `ansible.builtin.stat` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — `ansible.builtin.assert` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Delegating tasks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
