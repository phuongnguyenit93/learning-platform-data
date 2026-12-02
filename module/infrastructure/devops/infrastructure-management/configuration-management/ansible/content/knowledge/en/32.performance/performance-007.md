# Phân tách tác vụ gọi API khỏi tác vụ thực thi trên máy đích

## 1. Vì sao cần phân tách?

Một playbook Ansible có thể quản lý hàng trăm máy ứng dụng, nhưng không phải mọi bước đều cần thực hiện trên từng máy. Những việc như **đọc manifest bản phát hành**, **lấy cấu hình môi trường**, **tra cứu metadata cloud**, **kiểm tra một namespace Kubernetes** hoặc **đọc danh sách phiên bản được phê duyệt** thường thuộc nhóm thao tác với API điều khiển chung. Ngược lại, tạo thư mục, cài package, đặt file cấu hình, khởi động dịch vụ và xác minh trạng thái file là thao tác trên **managed node**.

Nếu đặt lệnh gọi API chung trong play có `hosts: appservers`, Ansible có thể thực hiện cùng một HTTP request cho từng host. Với 100 host, một task GET chung có thể tạo tới 100 lời gọi không cần thiết, tăng độ trễ, tiêu thụ quota, làm chậm pipeline và có nguy cơ nhận dữ liệu không nhất quán nếu API thay đổi trong lúc rollout.

Nguyên tắc thực hành:

> **Gọi API đúng số lần cần thiết, tại nơi có mạng và quyền phù hợp; sau đó phân phối kết quả đã kiểm tra cho những task thật sự chạy trên máy đích.**

Bài học thuộc chương **Hiệu năng** của lộ trình quản lý cấu hình hạ tầng với Ansible. Nó kết hợp inventory, playbook, module `ansible.builtin.uri`, biến Jinja2, task delegation, roles, Ansible Vault và cách kiểm tra thay đổi trước khi vận hành nhiều máy nhất quán.

Sau bài này, bạn có thể:

1. Phân loại thao tác API chung, API theo từng host và thao tác cấu hình host.
2. Chọn `hosts: localhost`, `delegate_to`, `run_once` và `serial` mà không tạo lời gọi dư thừa.
3. Lưu dữ liệu API bằng `set_fact` trên host điều phối và đọc an toàn qua `hostvars`.
4. Thiết kế playbook gồm bước **đọc API một lần** và bước **áp dụng lên các máy theo batch**.
5. Giới hạn đồng thời, tránh vượt rate limit, xử lý retry và giữ tính idempotent.
6. Đo hiệu năng thực tế, xác định bottleneck và tránh đánh đổi tốc độ lấy rủi ro bảo mật.

## 2. Nhận diện ba loại tác vụ

| Loại tác vụ | Đơn vị công việc thực sự | Ví dụ | Thiết kế ưu tiên |
|---|---|---|---|
| **API toàn đợt triển khai** | Một lần cho một phiên bản hoặc môi trường | Lấy metadata release production, kiểm tra policy môi trường | Play riêng `hosts: localhost` hoặc play trên gateway |
| **API theo từng host/tài nguyên** | Một lần cho mỗi định danh thực sự khác nhau | Gửi trạng thái của từng server, lấy cấu hình riêng theo host | Task theo host có giới hạn đồng thời, hoặc API batch nếu hỗ trợ |
| **Tác vụ trên managed node** | Một lần trên mỗi host cần thay đổi | Cài package, template file, kiểm tra service, restart | Play `hosts: appservers` cùng module phù hợp |

Không nên tối ưu bằng cách ép **mọi** API chỉ chạy một lần: nếu endpoint trả cấu hình khác nhau theo host, một response chung có thể không đủ. Ngược lại, không nên nhân bản API call toàn cục chỉ vì inventory có nhiều host. Đúng số lần gọi là số lần tương ứng với **ý nghĩa nghiệp vụ của tài nguyên**.

### 2.1. Bốn đại lượng giúp đánh giá

- **Số request API** và số request trùng cho cùng một khóa dữ liệu.
- **Thời gian API**: DNS, kết nối TLS, chờ phản hồi, phân tích JSON và retry.
- **Thời gian cấu hình host**: SSH/WinRM round trips, module execution, tải/copy file, reboot, health check.
- **Tác động vận hành**: rate limit/HTTP 429, timeout, resource quota, concurrency và tính nhất quán của version.

Với (N) host, một request metadata được gọi tại mỗi host tạo khoảng (N) request. Nếu API cung cấp **một manifest bất biến dùng chung**, chuyển nó thành play điều phối duy nhất làm số request metadata giảm về **một**. Đây là giảm số request, **không có nghĩa tổng thời gian pipeline chắc chắn giảm theo đúng tỷ lệ (N)**: Ansible có thể chạy song song, còn host tasks, network, lock hoặc API caching vẫn ảnh hưởng thời gian tổng.

### 2.2. Tránh tối ưu sai mục tiêu

Một API trả lời nhanh nhưng được gọi 500 lần có thể tạo tải lớn lên control plane. Một task copy file lớn tới 500 máy mới là bottleneck khác. Cần đo trước khi chỉnh `forks`, `strategy` hoặc thêm caching; nếu phần chậm nhất là reboot, việc giảm một request API không thể giải quyết hoàn toàn.

## 3. Hiểu nơi thực thi trong Ansible

```mermaid
flowchart TD
    C[Control node / Execution Environment] --> P[Playbook điều phối]
    P -->|Play 1: hosts localhost| A[Đọc API chung, xác minh metadata]
    A --> F[set_fact tại localhost]
    F -->|hostvars localhost| H[Play 2: managed hosts]
    H --> H1[app01: cấu hình / kiểm tra]
    H --> H2[app02: cấu hình / kiểm tra]
    H --> H3[app03: cấu hình / kiểm tra]
    G[Secret store / Vault] --> A
```

**Control node** là nơi chạy `ansible-playbook`. Trong Controller/AWX, `localhost` của job thường là **execution environment** của chính job, không phải laptop người khởi chạy. **Managed host** là máy được nhắm tới trong `hosts`. **Delegated host** là nơi một task thực thi khi bạn đặt `delegate_to` (ví dụ `localhost` hoặc gateway có mạng tới API).

Ba mẫu dễ nhầm:

```yaml
# A: Thuc thi tren moi appserver vi nam trong play hosts: appservers.
- name: Read API on each managed host
  ansible.builtin.uri:
    url: https://release.example.test/api/v1/current
    method: GET
  # Neu play co 50 host, co the goi 50 lan tu 50 host.
```

```yaml
# B: Thuc thi tren controller nhung VAN moi host mot lan.
- name: Read API from control node for each selected host
  ansible.builtin.uri:
    url: https://release.example.test/api/v1/current
    method: GET
  delegate_to: localhost
  become: false
  # Neu play co 50 host, van co the goi 50 lan tai localhost.
```

```yaml
# C: Khi API cung cap thong tin chung, tach ra mot play rieng.
- name: Read release metadata once
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Request release metadata
      ansible.builtin.uri:
        url: https://release.example.test/api/v1/current
        method: GET
      changed_when: false
```

Mẫu C làm ý định “đọc metadata toàn cục một lần” rõ ràng nhất. Mẫu B vẫn hợp lệ cho API cần đọc **theo từng host** nhưng host đích không được phép gọi API. `delegate_to` đổi **vị trí thực thi**, không đổi **số vòng lặp host**.

### 3.1. Khi nào chọn gateway thay vì `localhost`?

Nếu control node không có route tới API cloud/registry nhưng máy `api_runner` trong mạng quản trị có, hãy dùng **một play riêng `hosts: api_runner`** cho tác vụ chung. Khi chỉ một task trong play lớn cần chạy qua gateway, có thể dùng `delegate_to: api_runner`, nhưng phải đánh giá số lần gọi và ngữ cảnh biến.

Lưu ý: module `ansible.builtin.uri` chạy từ môi trường POSIX nơi module được thực thi. Nếu thực hiện HTTP request **trên Windows managed host**, dùng module Windows phù hợp như `ansible.windows.win_uri`. Kết nối WinRM tới Windows không làm module POSIX tự trở thành module Windows.

## 4. Thiết kế ranh giới giữa API và tác vụ máy đích

Để hai giai đoạn độc lập nhưng vẫn liên kết:

1. **Đọc metadata:** một play trên localhost/gateway dùng credential API có quyền tối thiểu.
2. **Kiểm tra schema và giá trị:** xác thực HTTP status, định dạng version, kiểu dữ liệu và giới hạn port, không chấp nhận JSON tùy ý.
3. **Lưu bản chụp dữ liệu đã duyệt:** tạo fact ở host điều phối để các host sau dùng **cùng một snapshot**.
4. **Áp dụng lên managed nodes:** task `file`, `template`, `copy`, `package`, `service`... dùng snapshot để đạt trạng thái mong muốn.
5. **Xác minh kết quả cuối:** đọc file hoặc health check trên máy đích, ghi trạng thái theo host mà không lộ secrets.

Với dữ liệu metadata **không bí mật**, có thể lưu bằng `ansible.builtin.set_fact` tại localhost và tra `hostvars['localhost']` trong play tiếp theo **của cùng một lần chạy**. Fact này không phải kho lưu dữ liệu bền vững giữa các job. Không dùng `cacheable: true` chỉ để tăng tốc nếu chưa có chính sách TTL, phân quyền và xử lý dữ liệu cũ.

### 4.1. Cấu trúc dự án minh họa

```text
ansible-api-performance/
├── inventory/
│   └── staging.yml
├── playbooks/
│   └── deploy-with-api.yml
└── README-internal-project.md  # Chi la ten minh hoa, khong tao trong bai.
```

Inventory nhóm `appservers`:

```yaml
# inventory/staging.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
        app02.example.test:
          ansible_host: 192.0.2.11
        app03.example.test:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: ansible_deploy
```

Các IP thuộc dải dành cho tài liệu, không phải máy chạy được ngay. Trên lab thực tế cần SSH/WinRM hợp lệ, host key được tin cậy và quyền `become` được cấp cho việc ghi `/etc`.

### 4.2. Hợp đồng API release

Giả định một endpoint nội bộ được **phê duyệt** trả response JSON:

```json
{
  "version": "1.8.3",
  "http_port": 8080,
  "feature_enabled": true
}
```

Đây là response **giả định**, không phải dữ liệu được truy xuất thật. API chỉ cung cấp metadata chung cho cùng một môi trường. Thực tế, cần quyết định chính sách “bản release nào được duyệt” tại CI/release manager và bảo vệ endpoint, thay vì để mỗi managed host tự hỏi `latest`.

## 5. Playbook hoàn chỉnh: một lần đọc API, nhiều lần áp dụng cấu hình

Ví dụ sử dụng **hai play** trong cùng một tệp. Play thứ nhất đọc API trên control node, kiểm tra dữ liệu và lưu `approved_release`. Play thứ hai lấy chính bản metadata đó để tạo cấu hình đồng nhất trên các máy ứng dụng.

Để tránh hardcode credential, token được cấp vào biến môi trường `RELEASE_API_TOKEN` **bởi secret store của CI hoặc cơ chế bảo vệ tương đương**. URL, tài khoản và các máy trong ví dụ đều là placeholder: không có API thực tại `release.example.test` để chạy nguyên văn.

```yaml
# playbooks/deploy-with-api.yml
---
- name: Resolve approved release once on the control node
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    release_api_url: https://release.example.test/api/v1/approved/staging
    release_api_token: "{{ lookup('ansible.builtin.env', 'RELEASE_API_TOKEN') }}"

  tasks:
    - name: Require an API token injected by the trusted runner
      ansible.builtin.assert:
        that:
          - release_api_token | length > 0
        fail_msg: Release API credential is missing
      no_log: true

    - name: Read approved release metadata
      ansible.builtin.uri:
        url: "{{ release_api_url }}"
        method: GET
        headers:
          Accept: application/json
          Authorization: "Bearer {{ release_api_token }}"
        status_code: 200
        return_content: true
        follow_redirects: none
        validate_certs: true
        timeout: 30
      register: release_response
      changed_when: false
      check_mode: false
      no_log: true

    - name: Validate release metadata before sharing with hosts
      ansible.builtin.assert:
        that:
          - release_response.json is defined
          - release_response.json is mapping
          - release_response.json.version is defined
          - release_response.json.http_port is defined
          - release_response.json.feature_enabled is defined
          - release_response.json.version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - release_response.json.http_port is integer
          - (release_response.json.http_port | int) >= 1024
          - (release_response.json.http_port | int) <= 65535
          - release_response.json.feature_enabled is boolean
        fail_msg: Release API returned invalid or incomplete metadata
      no_log: true

    - name: Store only approved non-secret settings for downstream hosts
      ansible.builtin.set_fact:
        approved_release:
          version: "{{ release_response.json.version }}"
          http_port: "{{ release_response.json.http_port }}"
          feature_enabled: "{{ release_response.json.feature_enabled }}"

- name: Apply the same approved release settings to appservers
  hosts: appservers
  gather_facts: false
  become: true
  serial: 5
  vars:
    approved_release: "{{ hostvars['localhost']['approved_release'] }}"
  tasks:
    - name: Ensure application configuration directory exists
      ansible.builtin.file:
        path: /etc/demo-app
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render small non-secret release configuration
      ansible.builtin.copy:
        dest: /etc/demo-app/release.conf
        content: |
          version={{ approved_release.version }}
          http_port={{ approved_release.http_port }}
          feature_enabled={{ approved_release.feature_enabled | bool | ternary('true', 'false') }}
        owner: root
        group: root
        mode: "0644"

    - name: Read deployed configuration on each managed node
      ansible.builtin.slurp:
        src: /etc/demo-app/release.conf
      register: deployed_config

    - name: Check the deployed configuration matches approved release
      ansible.builtin.assert:
        that:
          - "('version=' ~ approved_release.version) in (deployed_config.content | b64decode)"
          - "('http_port=' ~ (approved_release.http_port | string)) in (deployed_config.content | b64decode)"
        fail_msg: Managed host configuration differs from approved release
```

**Luồng dữ liệu thực tế:**

1. `hosts: localhost` chỉ có một host điều phối, nên task `uri` gọi endpoint metadata **một lần cho mỗi lần chạy playbook**.
2. `register: release_response` lưu response trong context của localhost. `assert` xác minh schema trước khi cung cấp giá trị cho host đích.
3. `set_fact` tạo một dictionary **không chứa token** ở localhost. Nó có thể được tra qua `hostvars['localhost']['approved_release']` từ các play sau trong cùng phiên chạy.
4. `hosts: appservers` áp dụng cấu hình lên mỗi host. `serial: 5` chia host theo batch tối đa năm máy, **không làm play API đầu tiên chạy lại**.
5. `copy` ghi một file cấu hình nhỏ; `slurp` và `assert` đọc và kiểm tra kết quả ngay trên từng máy. Với cấu hình lớn hoặc phức tạp nên dùng `ansible.builtin.template` với file Jinja2 trong role.

Ví dụ này cố ý **không** restart dịch vụ, thay đổi database hoặc triển khai binary thật. Để kích hoạt version mới, cần thêm task health check, service handler, canary và rollback phù hợp ứng dụng. File `0644` chỉ được phép vì metadata minh họa không có secret; nếu chứa token, phải đặt owner/mode hạn chế, `no_log` và quản lý bản sao rõ trên managed node.

### 5.1. Tại sao không đặt `register` trực tiếp trong play `appservers`?

Nếu một task API có `delegate_to: localhost` và `register: release_response` bên trong play nhiều host, kết quả `register` thường được gắn vào **host gốc** của lượt task, không tự trở thành một fact toàn cục tại `hostvars['localhost']`. Nếu mỗi host đều gọi cùng endpoint, kết quả còn có thể khác nhau theo thời điểm.

Với **play localhost riêng**, `set_fact` có phạm vi rõ ràng, số request không phụ thuộc số host và toàn bộ batch cùng dùng một snapshot đã được kiểm tra. Đây là lựa chọn dễ bảo trì khi metadata áp dụng cho cả đợt triển khai.

### 5.2. Những giả định và giới hạn cần biết

- `ansible.builtin.uri` giải mã JSON vào trường `json` khi response có content type JSON hợp lệ. Nếu API trả HTML, text hoặc schema khác, bước `assert` phải từ chối.
- `check_mode: false` ở task **GET chỉ đọc** cho phép thực hiện API call ngay trong `--check` để có dữ liệu cho các task sau. Không dùng tùy tiện cho API ghi vì có thể làm thay đổi trạng thái trong lượt xem trước.
- `--check` trên play quản lý host có hạn chế: file chưa được tạo thật có thể khiến `slurp`/assert thất bại. Đừng coi dry-run là phép thử thay thế lượt kiểm tra trên lab hoặc staging.
- Dùng `--limit appservers` **có thể loại play localhost** khỏi lần chạy và làm `hostvars['localhost']['approved_release']` không tồn tại. Nếu chỉ giới hạn host cần áp dụng, bảo đảm host điều phối vẫn thuộc phạm vi chạy, ví dụ `--limit 'localhost:app01.example.test'`, hoặc thiết kế pipeline tách bước tạo manifest được truyền vào play sau theo cơ chế đã kiểm soát.
- `lookup('ansible.builtin.env', ...)` lấy biến môi trường trên **control node** khi render biểu thức, không đọc biến môi trường của managed node hoặc delegated gateway.
- Nếu chạy qua Controller/AWX, localhost là runtime của job; Python packages, trust store và network đến API phải có trong Execution Environment đó.

## 6. Chạy và quan sát hai giai đoạn

Lệnh minh họa trên control node đã có Ansible, inventory thật và secret môi trường do hệ thống cấp:

```bash
# Kiem tra playbook co phan tich duoc va hosts co dung khong.
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml --syntax-check

ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml --list-hosts

# Thu tren lab/staging duoc cap phep.
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml

# Chay lai va theo doi changed de danh gia idempotency.
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml
```

Để ý kết quả hai play: ở play localhost, task GET phải xuất hiện **một lần**; ở play `appservers`, mỗi host cần nhận phiên bản giống nhau. Đừng bật `-vvv` và xuất toàn bộ response khi API có token hoặc metadata nhạy cảm. Thay vào đó, có thể đưa `release version` không nhạy cảm vào một task `debug` riêng sau bước kiểm chứng và tránh in token.

Nếu lỗi xảy ra:

- **Play API thất bại:** dừng trước khi chạm đến managed hosts; điều tra DNS/TLS/auth/schema ở control node.
- **Play host thất bại:** API đã được xác minh nhưng file, SSH, `become` hoặc service trên một số máy có vấn đề; tập trung vào host/task cụ thể.
- **Một batch bị lỗi:** dùng `serial` để giới hạn tác động, kiểm tra trạng thái trước khi tiếp tục; việc tách hai play làm nguồn version nhất quán khi rollback/phục hồi.

**Lưu ý tính nhất quán:** Một snapshot trong `set_fact` chỉ tồn tại trong lần chạy hiện tại. Job khác chạy sau có thể lấy release mới. Đối với yêu cầu tái triển khai chính xác, lưu **manifest release bất biến đã duyệt** cùng Git commit/build ID, thay vì liên tục truy vấn endpoint `latest`.

## 7. Cẩn trọng với `run_once`, `serial` và số lần gọi thực tế

Ansible có thể chạy một task ở nhiều host đồng thời theo `forks`. Có vẻ chỉ cần thêm `run_once: true` vào task API là đủ, nhưng cách này có những giới hạn:

```yaml
# Minh hoa trong play hosts: appservers
serial: 5
tasks:
  - name: Read global API on the controller
    ansible.builtin.uri:
      url: https://release.example.test/api/v1/approved/staging
      method: GET
    delegate_to: localhost
    become: false
    run_once: true
```

Đây là **đoạn cú pháp minh họa bên trong một play**, không phải một playbook hoàn chỉnh. Khi play có `serial: 5`, `run_once: true` thường được đánh giá **một lần trên mỗi batch**. Ví dụ có 20 máy và bốn batch, task API chung vẫn có thể thực thi bốn lần. Cách này phù hợp nếu mỗi batch cần kiểm tra trạng thái/API riêng; nó không phù hợp khi muốn dùng **một phiên bản được duyệt cố định** cho toàn deployment.

| Cách tổ chức | Số lần gọi API chung trong một lần chạy, về nguyên tắc | Nhận xét |
|---|---|---|
| Task GET thông thường dưới `hosts: appservers` | Theo số host được xử lý | Có thể gây lặp và quá tải |
| Task có `delegate_to: localhost`, không có `run_once` | Vẫn theo số host | Đổi nơi chạy, không đổi số lần |
| `delegate_to: localhost` + `run_once: true` | Thường một lần trên mỗi batch của play | Cần xem `serial`, strategy và ngữ cảnh |
| Một play riêng `hosts: localhost` trước play managed hosts | Một lần trên play localhost | Rõ ràng nhất khi metadata dùng chung |
| Một play riêng `hosts: api_runner` chỉ có một gateway | Một lần trên gateway | Khi API chỉ truy cập được từ mạng quản trị |

**Với strategy `free`**, Ansible không bảo đảm `run_once` theo cùng semantics như strategy `linear`; hãy tránh phụ thuộc vào `run_once` để bảo vệ thao tác toàn cục trong play dùng `free`. Một play riêng nhắm đúng một host điều phối có ý định rõ hơn.

Ngoài ra, `run_once` **không phải distributed lock** giữa hai pipeline đang chạy đồng thời. Hai job độc lập có thể vẫn gửi hai POST tạo tài nguyên nếu không có idempotency key, khóa hoặc chính sách concurrency ở CI/API.

### 7.1. Khi API phải chạy sau một batch

Không phải mọi API đều nên gọi trước rollout. Nếu API có nhiệm vụ **đăng ký kết quả của mỗi batch** hoặc cập nhật load balancer sau khi một nhóm máy đã vượt health check, gọi một lần trên mỗi batch là hợp lý. Khi đó:

- Đánh dấu rõ API thuộc batch nào; không dùng cùng idempotency key cho nhiều batch khác nhau.
- Kiểm tra những host trong batch đã đạt health check.
- Chỉ gửi thông tin batch đã xác nhận thành công.
- Không gửi trạng thái thành công khi task trước thất bại hoặc một host bị bỏ qua do `--limit`.

Với yêu cầu thao tác một lần **sau toàn bộ rollout**, dùng play điều phối riêng ở cuối workflow hoặc cơ chế điều phối của CI/Controller, thay vì dựa vào `run_once` bên trong các batch.

## 8. Khi API cần dữ liệu riêng cho từng host

Ví dụ API cấu hình trả `http_port` khác nhau theo hostname. Khi ấy **không thể lấy một cấu hình chung rồi áp cho tất cả**. Có hai hướng:

### 8.1. Ưu tiên API bulk/batch nếu hợp đồng hỗ trợ

Một API có thể trả mapping cho nhiều host:

```json
{
  "hosts": {
    "app01.example.test": {"http_port": 8081},
    "app02.example.test": {"http_port": 8082}
  }
}
```

Play localhost gọi endpoint bulk **một lần hoặc theo số trang**, kiểm tra mapping có đủ các host được chọn, rồi lưu:

```yaml
# Doan task minh hoa trong play hosts: localhost.
- name: Save approved per-host mapping from validated API response
  ansible.builtin.set_fact:
    approved_host_config: "{{ bulk_response.json.hosts }}"
```

Trong play trên các host, mỗi máy lấy **phần dữ liệu của chính mình**:

```yaml
# Doan task minh hoa trong play hosts: appservers.
- name: Confirm host has a configuration entry
  ansible.builtin.assert:
    that:
      - inventory_hostname in hostvars['localhost']['approved_host_config']

- name: Select only the current host's approved port
  ansible.builtin.set_fact:
    selected_http_port: >-
      {{ hostvars['localhost']['approved_host_config'][inventory_hostname]['http_port'] }}
```

Đoạn trên giả định `bulk_response` là dữ liệu đã được lấy và kiểm tra trên localhost, bao gồm cấu trúc `hosts`. Trước khi `set_fact`, phải kiểm tra rằng response là mapping, tên host không bị trùng, giá trị port đúng kiểu/range và không có dữ liệu nhạy cảm nằm trong fact. **Một bulk endpoint không tự an toàn**; nếu response rất lớn, cần thiết kế pagination, giới hạn kích thước hoặc chia nhóm request đúng theo hợp đồng API.

Nếu `groups['appservers']` gồm 5.000 máy nhưng job chỉ được phép chạy 10 máy, không mặc định gửi danh sách tất cả 5.000 tới API. Cần xác định rõ phạm vi đã được duyệt, xét `--limit` và chọn tập host mục tiêu phù hợp với workflow.

### 8.2. API theo host không có bulk endpoint

Khi mỗi host thực sự cần một request riêng, có thể gọi API từ controller nhưng giới hạn mức đồng thời:

```yaml
# Trong play hosts: appservers, moi host co mot request GET khac nhau.
- name: Read the policy for the current host through the controller
  ansible.builtin.uri:
    url: "https://policy.example.test/api/v1/hosts/{{ inventory_hostname | urlencode }}"
    method: GET
    status_code: 200
    validate_certs: true
    timeout: 20
  delegate_to: localhost
  become: false
  throttle: 2
  register: per_host_policy
  changed_when: false
```

`throttle: 2` giới hạn **số lượt thực thi đồng thời của task trong một job**, không nhất thiết giới hạn chính xác số request mỗi giây. Nếu API chỉ cho phép 10 request/giây, cần cơ chế rate limiter thực sự hoặc điều phối batch có nhịp phù hợp. Các job chạy đồng thời từ pipeline khác **không cùng chia sẻ** `throttle` này.

Kết quả `per_host_policy` được `register` trong **context của managed host gốc** đang được xử lý, dù request thực sự xuất phát tại localhost. Điều này phù hợp khi response của từng host là khác nhau; không đọc nhầm kết quả qua `hostvars['localhost']['per_host_policy']`.

### 8.3. So sánh ba chiến lược khi API theo host

| Chiến lược | Ưu điểm | Đổi lại |
|---|---|---|
| Mỗi host tự gọi API | Không phải chuyển dữ liệu qua controller | Mỗi host cần mạng, CA, credential; khó kiểm soát quota chung |
| Mỗi host delegate đến localhost/gateway | Credential và network tập trung, không cấp API token cho mọi host | Vẫn nhiều request; phải kiểm soát `forks`, `throttle`, retries |
| Bulk API tại localhost | Giảm request, tạo snapshot đồng bộ và dễ audit | Response lớn; cần schema, pagination, phân phối mapping và hạn chế dữ liệu dư |

Sự lựa chọn phụ thuộc API có hỗ trợ batch, mức rate limit, kích thước payload và yêu cầu nhất quán. Không cố gộp API calls nếu điều đó khiến dữ liệu của host này vô tình được áp lên host khác.

## 9. Tối ưu concurrency mà không tạo nghẽn cổ chai mới

### 9.1. `forks`, `serial` và `throttle` làm việc khác nhau

| Cơ chế | Phạm vi tác động chính | Dùng khi nào? |
|---|---|---|
| `forks` hoặc `-f` | Số tiến trình worker Ansible có thể xử lý đồng thời | Điều chỉnh khả năng thực thi task trên nhiều host |
| `serial` | Số hoặc tỷ lệ host được đưa vào mỗi batch của play | Giảm blast radius, thực hiện rolling deployment |
| `throttle` | Giới hạn số task instance cùng lúc | Task API, restart hoặc thao tác vào tài nguyên dùng chung |
| `run_once` | Chỉ chọn một host trong batch tương ứng | Bước batch-level, không thay thế play điều phối toàn cục |
| CI concurrency / lock | Số deployment/job dùng chung tài nguyên | Chống hai job cùng sửa staging/cloud resources |

Ví dụ tăng `forks` để đẩy cấu hình nhanh hơn:

```bash
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml -f 10
```

Đây chỉ là tùy chọn điều phối task, **không bảo đảm tốc độ tăng tương ứng**. Nếu đường truyền hoặc CPU control node bão hòa, tăng forks có thể làm chậm. Khi kết nối tới API hoặc database có quota thấp, tăng forks càng có thể khiến nhiều request cùng thất bại.

Một quy tắc thực hành: tách **API global** ra play localhost để không chịu ảnh hưởng bởi số host/forks; sau đó điều chỉnh `serial` cho rollout và `throttle` cho những task cần giới hạn đồng thời. Chọn giá trị bằng số liệu thử nghiệm thực tế, không lấy một con số “chuẩn” cho mọi hệ thống.

### 9.2. Tập trung quyền không đồng nghĩa tập trung toàn bộ tải

Đưa toàn bộ HTTP requests về localhost giúp giảm nhu cầu cấp token cho managed hosts, nhưng có thể tạo nghẽn tại:

- CPU và network của control node hoặc execution environment.
- HTTP connection pool, proxy, firewall hoặc DNS resolver của controller.
- API gateway nhận lượng request cao từ một địa chỉ nguồn.
- Một gateway `api_runner` có khả năng thực thi Python/SDK hoặc băng thông hạn chế.

Đối với API thực sự theo host và lưu lượng lớn, cần **API bulk**, chia batch có giới hạn, cache theo key hoặc gateway có năng lực thích hợp. Tránh biến control node thành một điểm tải tập trung không được đo đạc.

## 10. Retry, timeout và API rate limiting

Thất bại nhất thời của API có thể đến từ DNS, TLS, gateway, quota hoặc một đợt bảo trì. Retry hợp lý giúp job bền bỉ hơn, nhưng tăng request và thời gian đợi. Phải phân biệt **truy vấn GET chỉ đọc** và **request thay đổi trạng thái**.

### 10.1. Retry có giới hạn cho GET

```yaml
# Vi du task trong play hosts: localhost.
- name: Read API health with a limited retry policy
  ansible.builtin.uri:
    url: https://release.example.test/health
    method: GET
    status_code: [200, 429, 503]
    validate_certs: true
    timeout: 10
  register: api_health_result
  retries: 3
  delay: 5
  until: api_health_result.status | default(0) == 200
  changed_when: false
  check_mode: false
```

Ở đây `until` yêu cầu status 200, còn 429 và 503 được xem là trạng thái có thể retry. Nếu hết lần thử mà vẫn không trả 200, task thất bại. `delay: 5` là khoảng dừng cố định, **không tự tuân theo HTTP `Retry-After`**, cũng không thực hiện exponential backoff có jitter; khi API yêu cầu chiến lược khác, thiết kế theo hợp đồng và rate-limit policy của API.

**Một task API ở play localhost có thể gửi nhiều HTTP requests nếu có retries.** Khi thống kê, phân biệt **số lượt thực thi task** với **số request HTTP thực tế** và số lần thử lại. Cách tính chi phí hiệu năng phải xem cả hai.

### 10.2. Với `POST`, `PUT`, `PATCH` và `DELETE`

Nếu một request tạo resource thành công ở server nhưng client timeout trước khi nhận response, retry `POST` có thể tạo resource thứ hai. Vì vậy:

1. Ưu tiên module Ansible chuyên biệt có semantics **desired state** và idempotency rõ ràng khi có.
2. Nếu dùng `uri`, chọn resource ID ổn định; dùng `PUT`/upsert khi API thực sự bảo đảm semantics thích hợp.
3. Nếu server hỗ trợ **idempotency key**, tạo key ổn định cho cùng thay đổi và gửi đúng header theo tài liệu API.
4. Sau timeout, tra cứu trạng thái resource trước khi quyết định retry thao tác ghi.
5. Đặt CI concurrency/lock khi nhiều job có thể cùng thay đổi một tài nguyên.

Không giả định rằng `run_once` hoặc `throttle: 1` sẽ giải quyết nguy cơ hai job độc lập tạo cùng một cloud resource; hai cơ chế đó chỉ điều phối task trong những phạm vi nhất định của Ansible.

### 10.3. Timeout và giới hạn thời gian toàn job

`timeout` của `ansible.builtin.uri` giới hạn chờ theo hoạt động HTTP của module, nhưng thời gian pipeline còn có DNS, retries, play khác và chờ reboot. Hãy đặt các giới hạn ở **nhiều lớp**: request timeout, số retries, timeout job CI và cửa sổ bảo trì. Không đặt retry vô hạn; khi API gặp sự cố dài hạn, nên dừng và báo lỗi hơn là làm rollout bị treo không có giới hạn.

## 11. Cache và bản chụp metadata: nhanh nhưng phải đúng

Phân tách API thành một play đã loại bỏ nhiều request trùng trong **một job**. Caching còn có thể giảm request **giữa nhiều job**, nhưng làm xuất hiện rủi ro **dùng dữ liệu cũ**.

| Cách giữ dữ liệu | Phạm vi | Ưu điểm | Rủi ro |
|---|---|---|---|
| `set_fact` mặc định trong play localhost | Một lần chạy Ansible | Đơn giản, dễ kiểm tra, không cần kho ngoài | Job khác phải gọi lại API |
| Fact cache với `cacheable: true` và backend được cấu hình | Có thể vượt qua nhiều lần chạy | Giảm request lặp nếu TTL và invalidation đúng | Dữ liệu cũ, phân quyền, secrets lộ trong cache |
| Release manifest bất biến được phê duyệt | Theo phiên bản/bản phát hành | Tái triển khai đúng version, audit và rollback | Cần quy trình tạo, ký, phát hành và bảo vệ |
| HTTP cache / ETag trên gateway | Theo tài nguyên/điều kiện API | Giảm băng thông nếu API hỗ trợ | 304 không chứa body, phải có bản cached đáng tin cậy |

### 11.1. Tại sao không bật `cacheable` ở mọi nơi?

Với một API có biến động, `set_fact: cacheable: true` không tạo ra cơ chế invalidation tự động theo business release. Nếu job mới dùng cache sau khi release đã thay đổi, các host có thể được cấu hình sai phiên bản. Ngoài ra, fact cache có thể lưu thông tin nhạy cảm qua nhiều lần chạy.

Chỉ bật cache khi đã xác định:

- Key bao gồm môi trường, ứng dụng, tài nguyên và khi cần cả phiên bản.
- TTL hoặc cách vô hiệu hóa cache rõ ràng.
- Nguồn API có ETag, version, timestamp hoặc digest để phát hiện stale data.
- Ai được đọc/ghi cache, cách bảo vệ dữ liệu và cách xử lý khi cache lỗi.
- Quy tắc rollback khi cache chứa version không còn được phép triển khai.

**Dữ liệu mật khẩu/token không nên được đưa vào fact cache** chỉ vì muốn tiết kiệm một request. Token được cấp tạm cho runner hoặc workload identity sẽ an toàn hơn khi được yêu cầu đúng thời điểm và không lưu trong output.

### 11.2. Dùng manifest đã duyệt cho quy trình tái triển khai

Khi một pipeline CI giải quyết release metadata rồi dùng ở **một job khác**, `set_fact` của job đầu không tự chuyển sang job sau. Hãy dùng **artifact manifest không nhạy cảm, có kiểm tra nội dung**, hoặc cơ chế lưu kết quả do orchestration platform cung cấp.

Ví dụ manifest:

```yaml
# release-lock.yml - du lieu minh hoa duoc tao tu quy trinh phat hanh.
---
application: demo-app
environment: staging
version: "1.8.3"
http_port: 8080
feature_enabled: true
```

Job triển khai sau phải xác minh file manifest tương ứng đúng commit/build, đúng môi trường và đã được phê duyệt. Nếu manifest tham chiếu artifact nhị phân, ghi và kiểm tra **checksum SHA-256 của artifact**; chữ ký/provenance cần được dùng khi yêu cầu xác thực nguồn phát hành. Không coi một YAML file thay đổi tùy ý là đủ để chứng minh nội dung đã được duyệt.

### 11.3. Một snapshot cho cả rollout

Với deploy nhiều batch, việc đọc lại `latest` giữa các batch có thể khiến một nửa máy chạy cấu hình A và một nửa chạy B. Phân tách play API trước khi rollout hoặc dùng release-lock đã duyệt tạo **mốc nhất quán**: toàn bộ host trong cùng lần chạy dùng dữ liệu chung.

Nếu business yêu cầu thay đổi cấu hình thời gian thực theo từng batch, hãy nói rõ đó là chính sách khác; không giả vờ rằng hệ thống đang triển khai một phiên bản bất biến. Cần có version/ràng buộc và log để xác minh từng batch đã nhận gì.

## 12. Đo hiệu năng trước và sau thay đổi

### 12.1. Thiết lập đường cơ sở

Ghi lại một lượt chạy trong điều kiện được kiểm soát:

- Số host, số batch, số forks, strategy, phiên bản `ansible-core` và execution environment.
- Tổng thời gian playbook; thời gian riêng của API task và những task host nặng nhất.
- Số API requests và retries, số lỗi HTTP 429/5xx, độ trễ trung vị và các lượt chậm.
- Dung lượng dữ liệu API, số host áp dụng cấu hình thành công, số task `changed`.
- Băng thông và tải CPU của control node/gateway nếu có dấu hiệu nghẽn.

Lấy timing tổng trong shell phù hợp (trên Linux/macOS):

```bash
time ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml
```

Để phân tích thời gian theo task, có thể dùng callback **`ansible.posix.profile_tasks`** nếu collection `ansible.posix` đã được cài và tương thích với runtime:

```bash
ansible-doc -t callback ansible.posix.profile_tasks

ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks \
  ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml
```

Khi dùng Controller/AWX, cũng có thể dựa trên job events, thời gian từng task và request metrics của API gateway. **Không tự bật verbose logging toàn bộ response** chỉ để lấy timing, vì header/token/response có thể chứa dữ liệu nhạy cảm.

### 12.2. So sánh thiết kế, không đoán tốc độ

| Chỉ số | Thiết kế gọi API trên từng host | Thiết kế tách một play API toàn cục |
|---|---|---|
| Số GET cho một manifest chung, không tính retries | Khoảng N request khi có N host | Một request cho play điều phối |
| Vị trí credential API | Có thể nằm ở mỗi host hoặc controller nếu delegate | Tập trung trong runtime điều phối |
| Tính nhất quán giữa batches | Có thể nhận bản metadata khác nhau | Cùng snapshot trong một lần chạy |
| Áp lực lên quota API | Tăng theo số host | Phần lớn độc lập với số host |
| Thời gian tạo file trên mỗi host | Vẫn cần | Vẫn cần |
| Rủi ro khi localhost gặp lỗi | Phụ thuộc thiết kế, có thể lỗi từng host | Lỗi play đầu có thể chặn toàn bộ deploy trước khi tác động |

Đây là **so sánh theo mô hình**, không phải kết quả benchmark đã đo. Nếu API có cache và hỗ trợ nhiều kết nối, wall-clock của thiết kế gọi API trên từng host có thể không lớn như tổng thời gian của N request; nhưng lượng request/quota vẫn tăng. Lấy số liệu trong môi trường thử nghiệm trước khi tuyên bố đã cải thiện một tỷ lệ phần trăm cụ thể.

### 12.3. Đặt ngưỡng đánh giá

Ví dụ một pipeline cần thỏa các mục tiêu do đội vận hành xác định: không vượt quota API, không có metadata drift giữa host, tỷ lệ lỗi HTTP trong ngưỡng, deployment kết thúc trong maintenance window và playbook chạy lại ít thay đổi ngoài dự kiến. Nếu tăng tốc bằng cách **bỏ kiểm tra checksum, tắt TLS hoặc cấp quyền admin rộng hơn**, đó không phải tối ưu hiệu năng phù hợp.

## 13. Bảo mật khi tách các nhiệm vụ

Hiệu năng và bảo mật cần được giải quyết cùng nhau. Chuyển API call lên control node/gateway giúp **không phải cấp API token cho mọi managed host**, nhưng lại làm credential tập trung ở một nơi có giá trị cao. Cần kiểm soát nơi lưu và nơi sử dụng nó.

### 13.1. Bảo vệ nguồn credential

Trong local development, token có thể được nạp từ Ansible Vault qua credential được bảo vệ. Trong CI, ưu tiên secret store/workload identity hoặc token ngắn hạn cấp cho job tin cậy. Trong Automation Controller, dùng credential phù hợp với job template và RBAC, tránh đưa secret vào `extra_vars` có thể lộ hoặc image EE.

Quy tắc chung:

1. Không commit token, private key hay Vault password ở dạng rõ.
2. Không đặt secret trong đường dẫn URL, CLI argument hoặc shell script có `set -x`.
3. Sử dụng `no_log: true` cho task có Authorization header và response nhạy cảm; chỉ log status/request ID đã lọc.
4. Giữ `validate_certs: true`; cấu hình CA tin cậy thay vì tắt xác minh HTTPS.
5. Chỉ cấp scope `read release metadata` cho GET; job này không cần quyền xóa artifact, tạo VM hoặc sửa cloud policy.
6. Nếu dùng gateway, kiểm tra quyền SSH đến gateway, Python/SDK, network egress và secret delivery **ở gateway**.

### 13.2. API call trên delegated host không tự đọc secret của delegated host

Một biểu thức như `lookup('ansible.builtin.env', 'TOKEN')` thường được giải quyết trên **control node** khi Ansible render task, ngay cả khi task dùng `delegate_to: api_runner`. Nếu cần identity của gateway, nên dựa trên cơ chế credential/workload identity được thiết kế cho gateway, hoặc truyền bí mật theo kênh được phép mà không lưu nó trong playbook. Không suy luận rằng `delegate_to` tự chuyển mọi biến môi trường hoặc kho secret từ control node sang gateway.

### 13.3. Không đánh đổi correctness để giảm request

Chỉ chia sẻ những field được phép chia sẻ. Dữ liệu trả về có thể khác theo tenant, namespace, ứng dụng, region hoặc host. Cần kiểm tra scope của token và response; nếu một host bị áp nhầm cấu hình của host khác, số request ít hơn không giúp hệ thống đúng hơn.

Khi toàn bộ rollout dùng một snapshot, hãy bảo đảm snapshot được phê duyệt, xác thực và có version/digest. Với dữ liệu dùng cho quyết định nhạy cảm, kiểm tra provenance/chữ ký hoặc nguồn có quyền xuất bản được kiểm soát.

## 14. Tích hợp mô hình hai giai đoạn vào CI/CD và Controller

### 14.1. Một job có hai play

Đây là cách đơn giản nhất khi pipeline chỉ có một tiến trình Ansible:

```mermaid
flowchart LR
    R[Commit và approval] --> J[Job Ansible được cấp credential]
    J --> A[Play localhost: API read + validate]
    A --> S[Snapshot trong hostvars]
    S --> H[Play appservers: apply theo serial]
    H --> V[Health check / verify]
    V --> O[Job result và audit]
```

Một Job Template của Controller/AWX có thể chạy trực tiếp `playbooks/deploy-with-api.yml`, dùng đúng Execution Environment và inventory. Credential API được cấp từ kho được phép cho job runtime; Machine Credential được dùng kết nối managed hosts. Nếu API token được cấp qua cơ chế riêng của Controller, cần bảo đảm biểu thức trong playbook đọc từ **đúng tên biến hoặc lookup** đã cấu hình, không giả định biến môi trường tự tồn tại.

Ưu điểm: `set_fact`/ `hostvars` giữ snapshot trong cùng process/job, không cần tạo artifact trung gian. Nhược điểm: khi job bị hủy sau khi API đã đọc metadata, job chạy lại có thể lấy metadata mới; vì vậy cần release manifest đã duyệt hoặc version khóa rõ cho những deployment phải tái tạo.

### 14.2. Hai job độc lập: resolve rồi deploy

Với pipeline lớn, việc tách job **Resolve release** và **Deploy** có thể phù hợp vì:

- Job Resolve chỉ có quyền **đọc API**, không có SSH credential để sửa managed hosts.
- Job Deploy chỉ nhận **manifest không nhạy cảm đã được kiểm tra**, không nhất thiết phải có token API release.
- Có thể chèn bước phê duyệt và lưu bằng chứng version/checksum được chọn trước khi tác động production.

Tuy nhiên, `set_fact` trong job Resolve **không tự tồn tại** ở job Deploy. Cần xuất manifest có nguồn đáng tin, chữ ký/digest hoặc reference được kiểm tra, rồi cấp cho job Deploy. Đừng lưu cả raw HTTP response có token dưới dạng artifact, và không cho job Deploy lấy lại `latest` rồi bỏ qua giá trị người phê duyệt.

### 14.3. Gate trước rollout

Các cổng kiểm tra phù hợp:

1. Lint và syntax check playbook/role.
2. Test contract response của API bằng mock/fixture, thử 200 hợp lệ, schema thiếu field, 401, 429 và 5xx.
3. Kiểm thử trong môi trường lab/staging với API thật được phép, xác minh số request và nội dung release.
4. Chạy `--check` để dự báo những module có hỗ trợ; không coi nó là đảm bảo API hoặc file đã thực sự được kiểm chứng.
5. Chạy canary/ `serial` trên managed hosts, xác minh trạng thái cuối và có kế hoạch rollback.

Đối với pipeline nhiều project chạy song song, kiểm soát concurrency khi chúng chia sẻ một API quota hay cùng ứng dụng/namespace; `serial` chỉ chia host của **một play**, không ngăn các job độc lập cùng thay đổi tài nguyên.

## 15. Chẩn đoán lỗi theo tầng thực thi

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra phù hợp |
|---|---|---|
| API được gọi một lần trên **mỗi** host dù đã delegate | `delegate_to` chỉ đổi nơi chạy, không đổi host loop | Đếm request; chuyển API global thành play localhost riêng |
| `run_once` vẫn gọi API nhiều lần | Play dùng `serial` hoặc strategy không phù hợp | Kiểm tra số batch; dùng play một host điều phối |
| `hostvars['localhost']` không có `approved_release` | Play API bị skip/lỗi, hoặc `--limit` loại localhost | Kiểm tra danh sách host của play, task `set_fact` và phạm vi job |
| `register` chỉ xuất hiện trên appserver, không ở gateway | Task `delegate_to` giữ kết quả register theo host gốc | Dùng `hostvars[inventory_hostname]`, hoặc play riêng/set_fact có chủ đích |
| Một số máy nhận version khác nhau | Từng host gọi endpoint thay đổi như `latest` | Chụp metadata trước rollout hoặc khóa release manifest |
| HTTP 429 khi tăng forks | Quota API bị vượt, nhiều request đồng thời | Giảm request trùng, dùng bulk, giới hạn throttle/rate và retry an toàn |
| Retry khiến nhiều resource được tạo | POST không idempotent; timeout sau khi server đã xử lý | Kiểm tra resource trước retry, dùng idempotency key/module chuyên dụng |
| API chậm dù Ansible không có nhiều host | DNS, TLS, gateway, proxy, token refresh hoặc endpoint chậm | Đo latency tại nơi module chạy; xem API gateway metrics |
| API trên localhost chạy được, gateway lỗi | Mạng/CA/SDK/credential khác nhau | Kiểm tra đúng delegated host và Python interpreter của nó |
| API trên gateway chạy được, controller lỗi | Execution Environment thiếu mạng/CA/SDK/token | Xác minh runtime job và cấu hình credential/egress |
| `--check` thất bại ở `slurp` | File chưa được tạo vì check mode không ghi thật | Chỉ kiểm tra trạng thái có sẵn, hoặc skip assertion phụ thuộc file trong dry-run |
| `uri` không có trường `json` | API trả text/HTML hoặc lỗi HTTP không đúng contract | Kiểm tra status và Content-Type, validate schema trước khi truy cập |
| Giảm request nhưng thời gian deploy không giảm | Thời gian SSH/module/reboot là bottleneck | Xem per-task timing và host health; không chỉ xem API count |
| Job sau không thấy `set_fact` của job trước | Facts không được chia sẻ tự động giữa jobs | Dùng manifest không nhạy cảm, kiểm tra provenance/digest |
| Cache mang dữ liệu của lần deploy trước | TTL/invalidation/key không đúng | Xóa cache lỗi, khóa release version và thêm policy cache |
| API response lộ token trong job log | `debug`/callback/verbosity hoặc artifact chứa dữ liệu nhạy cảm | Hạn chế log, dùng `no_log`, xử lý rò rỉ và thu hồi credential |

### Quy trình phân tích một trường hợp “Ansible chạy chậm”

1. **Xác định loại tác vụ:** API đọc metadata chung, request từng host hay thao tác trên host?
2. **Xác định nơi chạy:** control node, delegated gateway hay mỗi managed host?
3. **Đếm số lần:** một lần/job, một lần/batch hay một lần/host; tính cả retries.
4. **Đo thời gian:** tách HTTP latency và SSH/module execution time.
5. **Kiểm tra quyền và lỗi:** TLS, HTTP 429/5xx, IAM/RBAC, timeout, thiếu SDK.
6. **Chọn một tối ưu có thể kiểm chứng:** play localhost, bulk API, throttle, cache hợp lệ hoặc tăng năng lực runner.
7. **Đo lại và kiểm tra correctness:** mọi host dùng đúng config, idempotent, không lộ secret và không bỏ qua health check.

## 16. Bài tập thực hành có hướng dẫn

### Bài tập A — Chặn 120 request trùng nhau

**Đề:** Một play `hosts: appservers` gồm 120 máy, mỗi máy chạy `ansible.builtin.uri` với cùng URL trả version release hiện tại. Yêu cầu chỉ chọn **một** version cho toàn rollout. Bạn thay đổi thiết kế thế nào?

**Gợi ý:** Tạo play `hosts: localhost` trước để GET một lần, validate response và lưu `set_fact`. Play `appservers` dùng `hostvars['localhost']` và triển khai theo batch; không lặp GET trên mỗi host.

### Bài tập B — Đã `delegate_to` nhưng vẫn có nhiều request

**Đề:** Người vận hành thêm `delegate_to: localhost` cho task API và kỳ vọng từ 120 request giảm còn một, nhưng log API vẫn cho thấy gần 120 request. Vì sao?

**Gợi ý:** `delegate_to` chỉ đổi **địa điểm thực thi**. Task vẫn chạy cho từng inventory host trong play. Dùng play localhost riêng hoặc thiết kế `run_once` có hiểu biết về `serial`/strategy.

### Bài tập C — Một API call mỗi batch

**Đề:** Play có `serial: 10`, tổng 50 host, task API có `delegate_to: localhost` và `run_once: true`. Có chắc API chỉ được gọi một lần không?

**Gợi ý:** Không. Với `serial`, `run_once` có thể chạy **một lần mỗi batch**. Nếu muốn chỉ một request toàn deployment, tách play localhost. Nếu business muốn xác nhận từng batch, số lần gọi theo batch có thể đúng.

### Bài tập D — API trả policy khác cho từng host

**Đề:** API trả giá trị port khác nhau cho mỗi host. Có nên lấy port của host đầu tiên rồi chia sẻ cho toàn bộ máy chỉ để giảm HTTP requests?

**Gợi ý:** Không. Cần mapping `host → port` đã kiểm tra. Ưu tiên bulk API, hoặc request theo host có giới hạn đồng thời. Mỗi host chỉ nhận dữ liệu gắn với `inventory_hostname` của chính nó.

### Bài tập E — HTTP 429 sau khi tăng forks

**Đề:** Pipeline đổi `forks` từ mức thấp lên cao để tăng tốc. API theo host bắt đầu trả 429 và job kéo dài vì retry. Bạn điều chỉnh ở lớp nào?

**Gợi ý:** Đo rate limit và số request; phân biệt quota chung và đồng thời. Dùng bulk nếu hỗ trợ, `throttle` để giới hạn task concurrency hoặc rate limiter ở API/CI, thêm retry có giới hạn theo policy. Không chỉ tăng timeout.

### Bài tập F — CI tách Resolve và Deploy thành hai job

**Đề:** Job Resolve đã gọi API và `set_fact` thành công. Job Deploy chạy sau nhưng không thấy biến qua `hostvars['localhost']`. Tại sao?

**Gợi ý:** Hai job là hai lần chạy Ansible riêng. Facts thông thường không chia sẻ tự động. Dùng manifest release không nhạy cảm đã được ký/xác minh hoặc cơ chế truyền output của hệ điều phối, không truy vấn lại `latest` nếu version đã được phê duyệt.

### Bài tập G — Check mode và tệp chưa tồn tại

**Đề:** `--check` hoàn thành bước GET API nhưng lỗi tại `slurp` vì `release.conf` chưa được tạo thật. Có phải metadata API sai không?

**Gợi ý:** Chưa chắc. `--check` mô phỏng thay đổi và không tạo file mới. Tách assertion chỉ có nghĩa sau khi triển khai thực, hoặc thiết kế nhánh check mode không đọc file chưa tồn tại. API GET có thể được bật trong check mode khi thật sự chỉ đọc.

### Bài tập H — Nhanh hơn nhưng không nhất quán

**Đề:** Đội dự án tối ưu bằng cache metadata API trong một ngày. Trong ngày, bản release bị thu hồi nhưng các job mới vẫn dùng metadata cũ. Lỗi thuộc lớp nào?

**Gợi ý:** Cache/invalidation và release approval. Cần TTL hoặc invalidation theo manifest version, nguồn sự thật được kiểm soát và policy thu hồi. Tốc độ không được ưu tiên hơn correctness/rollback.

### Bài tập I — Chỉ API chạy một lần, job vẫn chậm

**Đề:** Sau thay đổi, số request chung giảm từ nhiều xuống một nhưng tổng thời gian playbook hầu như không đổi. Nên làm gì tiếp?

**Gợi ý:** Đo theo task. Bottleneck có thể nằm ở tải artifact, tạo package, chờ service, SSH handshake hoặc reboot. Phân tách API vẫn có lợi cho quota/consistency, nhưng cần tối ưu đúng phần chiếm thời gian thực tế.

## 17. Checklist trước khi đưa vào vận hành

- [ ] Đã phân loại API global, API từng host và tác vụ quản lý managed node.
- [ ] API global được chạy ở play điều phối riêng với số lần gọi dự kiến rõ ràng.
- [ ] Đã kiểm tra ảnh hưởng của `delegate_to`, `run_once`, `serial` và strategy hiện tại.
- [ ] Đã xác định nơi module chạy, nơi có mạng tới API, Python SDK và credential đúng phạm vi.
- [ ] API GET có TLS hợp lệ, HTTP status/schema được kiểm tra và token không xuất hiện trong log.
- [ ] Kết quả chia sẻ cho các host không chứa secrets không cần thiết; dữ liệu được gắn đúng môi trường/host.
- [ ] Các managed hosts trong cùng rollout dùng version/manifest nhất quán.
- [ ] Có cách xử lý `--limit` để play localhost không bị bỏ qua ngoài ý muốn.
- [ ] Đã cân nhắc API bulk, pagination, `throttle`, retry/backoff và rate limit thực tế.
- [ ] Thao tác API ghi có cơ chế idempotency, không retry mù quáng khi timeout.
- [ ] Fact cache/manifest giữa jobs có quy tắc TTL, invalidation, quyền truy cập và provenance.
- [ ] Đã đo số API requests và per-task execution time trước–sau, không chỉ quan sát tổng thời gian.
- [ ] Đã kiểm thử các tình huống API 401, 429, 5xx, response sai schema và network timeout.
- [ ] Lượt `--check` không bị hiểu nhầm là đã áp dụng và xác minh mọi thay đổi thực.
- [ ] Có canary/rolling deployment, health check, audit và kế hoạch rollback.

## 18. Tài liệu chính thức để tra cứu

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): `delegate_to`, `delegate_facts`, `local_action` và `run_once`.
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `linear`, `free`, `serial`, `throttle`, `run_once` và `forks`.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP methods, status, TLS, response và giới hạn check mode.
- [Ansible — `ansible.builtin.set_fact`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html): biến runtime, `cacheable` và precedence.
- [Ansible — Fact caching](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html): facts, caching và data lifetime.
- [Ansible — `ansible.posix.profile_tasks`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/profile_tasks_callback.html): timing từng task khi collection tương ứng có mặt.
- [Ansible — Using Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): bảo vệ dữ liệu nhạy cảm trong playbook/inventory.

Khi sử dụng các kỹ thuật trên, hãy tra cứu tài liệu **đúng phiên bản `ansible-core` và collections mà Execution Environment của dự án đang chạy**. Đừng suy đoán rằng một plugin hoặc callback hiện diện trong bản `ansible-core` tối giản.

**Kết luận:** Cải thiện hiệu năng Ansible không chỉ là tăng `forks`. Khi metadata dùng chung được **gọi một lần trên control node hoặc gateway**, kiểm tra rồi chia sẻ dưới dạng snapshot, playbook giảm request dư thừa, hạn chế quota/rate limit và giữ một bản cấu hình nhất quán cho toàn rollout. Những công việc thực sự khác nhau theo host vẫn cần được thực hiện đúng host, có giới hạn đồng thời, quyền tối thiểu và kiểm chứng trạng thái cuối. Đây là cách tối ưu giúp tự động hóa nhiều máy **nhanh hơn khi có thể, đúng và an toàn trong mọi trường hợp**.
