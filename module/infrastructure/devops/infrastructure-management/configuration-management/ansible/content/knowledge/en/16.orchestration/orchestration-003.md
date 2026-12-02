# Điều chỉnh forks và throttle theo loại tài nguyên trong Ansible

Khi Ansible triển khai playbook lên nhiều máy, tốc độ chạy không chỉ phụ thuộc số host trong inventory. Mỗi task tiêu thụ tài nguyên khác nhau: kiểm tra file thường nhẹ; cài package tạo tải lên repository và disk; migration có thể gây tranh chấp database; task gọi API có thể bị giới hạn request. Nếu dùng cùng một mức song song cho tất cả, có bước chạy quá chậm và có bước làm quá tải control node hoặc dịch vụ dùng chung.

Ansible cung cấp hai cơ chế chính để điều phối worker:

- **`forks`** giới hạn số worker thực thi host đồng thời ở cấp lượt chạy Ansible.
- **`throttle`** giới hạn số worker đồng thời ở một task hoặc block cụ thể.

Bài học thuộc chương **Điều phối** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ học mối quan hệ giữa `forks`, `throttle`, `serial` và `strategy`; xác định loại tài nguyên bị giới hạn; chọn concurrency phù hợp; và đo lường để điều chỉnh theo bằng chứng.

## 1. Vì sao cần điều chỉnh mức song song?

Giả sử play chọn 40 host web. Mỗi host cần thu thập facts, cài package, render template, đăng ký node qua API và chạy health check. Những task này có hồ sơ tài nguyên khác nhau:

| Loại công việc | Tài nguyên dễ bị giới hạn | Rủi ro khi đồng thời quá nhiều |
| --- | --- | --- |
| Thu thập facts và xử lý template | CPU/RAM control node và host đích | Thiếu worker, memory pressure |
| Tải/cài package | Mạng, repository, disk I/O, package lock | Mirror quá tải, transaction chậm |
| Truy vấn hoặc migration DB | Connection pool, CPU/IO, lock | Hết connection, lock contention |
| Gọi API quản lý tài sản | Rate limit, quota, connection pool | HTTP 429, timeout, API giảm chất lượng |
| Sao chép file lớn | Băng thông, storage, disk I/O | Nghẽn mạng và storage |
| Restart dịch vụ | Capacity ứng dụng và load balancer | Nhiều node cùng mất khả năng phục vụ |

Mục tiêu điều phối là cân bằng **throughput**, bảo vệ tài nguyên và giới hạn phạm vi lỗi. Mức song song phù hợp với task I/O-bound có thể không phù hợp với task CPU-bound hoặc task gọi một backend có quota chặt.

## 2. `forks`: giới hạn worker toàn lượt chạy

`forks` là số process worker Ansible sử dụng để xử lý host đồng thời. Giá trị mặc định thường là **5**, nếu cấu hình hoặc dòng lệnh không ghi đè.

Đặt trong `ansible.cfg`:

```ini
[defaults]
forks = 20
```

Hoặc ghi đè cho một lượt chạy:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --forks 12
```

Có thể kiểm tra file cấu hình Ansible đang đọc và các giá trị được thay đổi:

```bash
ansible --version
ansible-config dump --only-changed
```

`ansible --version` hiển thị đường dẫn file cấu hình được phát hiện. Trong môi trường CI, đừng giả định mọi repository/job đều dùng chung một `ansible.cfg`.

### `forks` không phải số host của inventory

Nếu inventory có 200 host và `forks = 20`, Ansible vẫn có thể xử lý cả 200 host trong lượt chạy; các host được xử lý theo từng đợt worker. `forks` giới hạn số worker đồng thời, không thu hẹp tập host được chọn.

```text
Inventory: 40 host
forks: 10
serial: không đặt
        │
        ▼
Tối đa 10 worker host đồng thời
        │
        ▼
Worker hoàn thành rồi nhận host tiếp theo
```

Mô hình này còn chịu ảnh hưởng của `serial`, strategy, trạng thái host, task action và connection. Tăng worker không giúp ích nếu bottleneck nằm ở database, API hoặc repository.

### Chọn giá trị khởi đầu

Bắt đầu với mức vừa phải, sau đó đo CPU/RAM control node, số kết nối SSH, thời gian hoàn thành, latency backend, timeout và tỷ lệ lỗi. Tăng worker từng bước khi throughput cải thiện và tài nguyên còn dư. Không có công thức cố định kiểu “forks bằng số core nhân một hệ số” đúng cho mọi workload.

## 3. `throttle`: giới hạn một task hoặc block

`throttle` hạ số worker đồng thời thực hiện một task hoặc block, trong khi các task khác có thể sử dụng mức song song chung.

Ví dụ play có `forks: 20` nhưng API registration chỉ nên nhận tối đa ba invocation đồng thời:

```yaml
- name: Đăng ký node vào inventory service
  ansible.builtin.uri:
    url: https://inventory-api.example.net/v1/nodes
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code:
      - 200
      - 201
  throttle: 3
```

Task chỉ cho phép tối đa ba worker host thực hiện đồng thời trong phạm vi điều phối của play. Nếu 40 host được chọn, API registration sẽ được chia thành nhiều lượt thay vì dồn cả 40 invocation cùng lúc. Ví dụ cần endpoint, xác thực, request schema, idempotency và xử lý 429 phù hợp trước khi dùng với API thật.

**Throttle chỉ có thể giảm mức song song.** Nó không làm tăng concurrency vượt giới hạn bởi `forks` hoặc `serial`.

| forks | serial | throttle tại task | Số host đồng thời tối đa do các giới hạn này |
| ---: | ---: | ---: | ---: |
| 20 | Không đặt | Không đặt | Khoảng 20 |
| 20 | Không đặt | 3 | 3 |
| 20 | 5 | Không đặt | 5 trong batch |
| 20 | 5 | 2 | 2 tại task bị throttle |
| 4 | Không đặt | 10 | 4 |
| 20 | 1 | 10 | 1 trong batch |

Bảng thể hiện giới hạn tổng quát; số hoạt động thực tế có thể thấp hơn do số host còn lại, strategy, task delegation hoặc lỗi.

### Throttle ở cấp block

Có thể hạn chế một nhóm thao tác có tải lớn:

```yaml
- name: Nhóm thao tác kiểm tra database
  throttle: 2
  block:
    - name: Kiểm tra schema
      ansible.builtin.command: /usr/local/bin/catalog-db check-schema
      changed_when: false

    - name: Chạy bước migration
      ansible.builtin.command: /usr/local/bin/catalog-db migrate
      register: migration_result
      changed_when: "'updated' in migration_result.stdout"
```

Đây là ví dụ cấu trúc. Migration thật cần backup, idempotency, khóa migration, timeout và phương án khôi phục. `throttle: 2` không bảo đảm hai host không cùng tác động một schema database dùng chung. Nếu migration phải chạy đúng một lần toàn hệ thống, cần bước điều phối riêng hoặc khóa ở tầng database.

## 4. Phân biệt `forks`, `throttle`, `serial` và `strategy`

| Cơ chế | Phạm vi | Câu hỏi được giải quyết |
| --- | --- | --- |
| `forks` | Lượt chạy Ansible | Có tối đa bao nhiêu worker xử lý host cùng lúc? |
| `throttle` | Task hoặc block | Một bước cụ thể được phép chạy đồng thời tối đa bao nhiêu worker? |
| `serial` | Play | Chia host thành những lô có kích thước bao nhiêu? |
| `strategy` | Play | Các host trong batch tiến qua danh sách task theo nhịp nào? |

### `serial` giới hạn batch host

```yaml
- name: Rolling update theo lô ba máy
  hosts: webservers
  serial: 3
  tasks:
    - name: Hiển thị host đang xử lý
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}"
```

Nếu có 10 host, `serial: 3` tạo các batch có tối đa 3 host: 3, 3, 3 và 1. Khi batch hiện tại hoàn thành play, Ansible mới chuyển sang batch tiếp theo. Nếu `forks: 20` nhưng `serial: 3`, play vẫn chỉ có tối đa ba host ở batch hiện tại.

### `strategy` điều khiển nhịp task

`strategy: linear` (chiến lược mặc định phổ biến) khiến các host trong batch tiến qua các task theo nhịp đồng bộ. `strategy: free` cho phép host nhanh tiến sang task sau trong khi host khác còn xử lý task trước.

```yaml
- name: Cập nhật cấu hình theo nhịp đồng bộ
  hosts: appservers
  strategy: linear
  serial: 5
  tasks:
    - name: Render cấu hình
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/catalog/app.conf
```

Với `free`, không nên giả định mọi host đã hoàn thành bước kiểm tra trước khi host khác tiến bước tiếp theo. `throttle` vẫn giới hạn concurrency của task; `strategy` định hình nhịp tiến qua các task.

## 5. Điều chỉnh theo loại tài nguyên

Giá trị `throttle` nên xuất phát từ tài nguyên thực sự bị giới hạn, không phải một hằng số tùy tiện.

### 5.1. CPU và RAM của control node

Các task xử lý template lớn, dữ liệu inventory hoặc plugin có thể tiêu tốn CPU/RAM trên control node. Bắt đầu với `forks` vừa phải, theo dõi CPU, memory, process và thời gian chờ. Nếu task CPU-bound, tăng worker có thể làm context switching và RAM tăng mà throughput không tốt hơn. Với workload I/O-bound, nhiều worker có thể giúp tận dụng thời gian chờ network.

### 5.2. Package manager và repository

Cài package đồng thời tạo tải lên repository/mirror, cache proxy, mạng và disk I/O của các host.

```yaml
- name: Cài công cụ nền tảng
  ansible.builtin.package:
    name:
      - curl
      - jq
    state: present
  become: true
  throttle: 5
```

`throttle: 5` giới hạn số host đồng thời thực hiện task cài package. Việc cài hai gói trên cùng một host vẫn do package manager xử lý; throttle không chia transaction theo từng package.

Nếu mirror trả timeout, 503 hoặc bị rate limit, hạ throttle và xem xét cache/proxy. Package lock nội bộ một host khác với giới hạn concurrency giữa các host: throttle giảm áp lực lên mirror nhưng không giải quyết transaction bị lock bởi tiến trình khác trên cùng máy.

### 5.3. Database và connection pool

Task truy vấn/migration có thể bị giới hạn bởi connection pool, CPU/IO hoặc lock của database.

```yaml
- name: Kiểm tra trạng thái database
  ansible.builtin.command: /usr/local/bin/catalog-db check
  changed_when: false
  throttle: 2
```

Với migration thay đổi schema, throttle chỉ hạn chế số host thực thi đồng thời. Nếu task có mặt trong play gồm 20 host, nó vẫn có thể chạy tuần tự nhiều lần. Khi một migration phải chạy một lần toàn hệ thống, nên tách thành play điều phối riêng, dùng `run_once` với phạm vi được hiểu rõ, hoặc áp dụng khóa migration của công cụ/database.

### 5.4. API có rate limit

`throttle` giảm số host đồng thời gọi task nhưng **không trực tiếp đảm bảo request/second**.

```yaml
- name: Đọc metadata node từ API
  ansible.builtin.uri:
    url: "https://inventory-api.example.net/v1/nodes/{{ inventory_hostname }}"
    method: GET
    status_code: 200
  delegate_to: localhost
  throttle: 2
  register: node_info
```

Do task được delegate về localhost, nó vẫn có thể phát sinh theo từng host gốc. `throttle: 2` giới hạn invocation đồng thời, không đặt khoảng cách giữa các request. Nếu API giới hạn 10 request/giây, cần xét thêm thời gian request, retry/backoff, HTTP 429/503, quota theo token/client và các job khác cùng gọi API.

**Concurrency và rate không giống nhau.** Hai request đồng thời có thể hoàn thành rất nhanh và tạo rate cao; hai request chậm có thể giữ connection lâu nhưng rate thấp. Dùng metric và quota của API để chọn giới hạn. `loop_control.pause` có thể tạo khoảng dừng giữa các item tuần tự trên một host, nhưng không phải rate limiter toàn cục.

### 5.5. Storage, network và truyền file

Khi copy artifact lớn, bottleneck có thể là băng thông, storage backend, disk I/O hoặc CPU nén/giải nén.

```yaml
- name: Phân phối artifact đến host
  ansible.builtin.copy:
    src: artifacts/catalog.tar.gz
    dest: /var/tmp/catalog.tar.gz
    owner: root
    group: root
    mode: '0640'
  throttle: 3
```

Với artifact lớn trên nhiều máy, cân nhắc web server/object storage nội bộ hoặc hệ thống phân phối artifact chuyên dụng. Đo throughput, packet loss, latency và I/O; tăng throttle có thể giúp đến một điểm rồi làm toàn hệ thống nghẽn hơn.

### Bảng gợi ý chọn giới hạn

| Tài nguyên | Điểm nghẽn cần quan sát | Hướng bắt đầu |
| --- | --- | --- |
| Control node CPU/RAM | CPU, memory, worker process | `forks` vừa phải, tăng từng bước |
| Repository/package mirror | Request, bandwidth, timeout, 5xx | `throttle` ở task cài package |
| Database connection pool | Active connections, lock, query latency | `throttle` thấp; migration có khóa riêng |
| API rate limit | HTTP 429, quota, request/second | `throttle` và backoff/rate limiter |
| Storage/network | Throughput, IOPS, queue depth | `throttle` ở task truyền dữ liệu |
| Rolling service | Capacity, health, error rate | `serial` theo batch và health gate |

Các gợi ý là điểm khởi đầu, không phải giá trị production mặc định.

## 6. Tương tác với `delegate_to` và `run_once`

Delegation thay đổi nơi thực thi task nhưng không nhất thiết thay đổi phạm vi host gốc. Một task dùng `delegate_to: localhost` trong play `hosts: appservers` vẫn phát sinh theo từng host appserver nếu không có cơ chế khác.

```yaml
- name: Gửi trạng thái từng node tới API từ control node
  ansible.builtin.uri:
    url: https://inventory-api.example.net/v1/nodes
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code:
      - 200
      - 201
  delegate_to: localhost
  throttle: 2
```

Task này thực thi tại localhost cho từng host gốc, với tối đa hai invocation đồng thời theo giới hạn throttle. Hữu ích khi API dùng chung token hoặc quota từ control node.

Tuy vậy, một job CI khác vẫn có thể gọi cùng API; throttle trong play này không phải khóa phân tán. Nếu quota toàn hệ thống, cần rate limiter hoặc cơ chế điều phối chung. `run_once: true` cũng không phải giới hạn API toàn hệ thống; trong play có `serial`, task run_once có thể được thực hiện một lần cho mỗi batch. Nếu cần một bước toàn cục, cân nhắc play riêng `hosts: localhost` với idempotency phù hợp.

## 7. `loop`, `async` và concurrency

`loop` lặp item theo task trên mỗi host; nó không mặc nhiên tạo worker riêng cho từng item.

```yaml
- name: Kiểm tra nhiều endpoint
  ansible.builtin.uri:
    url: "{{ item }}"
    method: GET
    status_code: 200
  loop:
    - https://service-a.example.net/health
    - https://service-b.example.net/health
    - https://service-c.example.net/health
```

Các item được xử lý theo thứ tự trên từng host. `forks` điều phối host, còn `throttle` giới hạn worker của task; chúng không tự làm ba item chạy song song.

Ansible hỗ trợ task bất đồng bộ:

```yaml
- name: Chạy job build kéo dài
  ansible.builtin.command: /usr/local/bin/catalog-build
  async: 1800
  poll: 10
```

`async` đặt giới hạn thời gian tối đa cho job theo giây; `poll` đặt chu kỳ Ansible kiểm tra kết quả. Với `poll: 0`, Ansible khởi chạy job rồi tiếp tục mà không chờ kết quả ngay; sau đó cần lưu job ID và gọi `ansible.builtin.async_status` để kiểm tra và thu hồi kết quả. Async không tạo concurrency vô hạn; số job vẫn chịu giới hạn worker và tài nguyên hệ thống. Với task có tác dụng phụ, phải bảo đảm retry không tạo job trùng.

## 8. Ví dụ playbook: forks chung, throttle riêng

Giả sử nhóm staging có nhiều host Linux:
- Mức worker chung tối đa 12.
- Cài package trên tối đa 4 host cùng lúc để bảo vệ mirror.
- Gọi API đăng ký node trên tối đa 2 host cùng lúc.
- Task cấu hình còn lại dùng giới hạn chung.

`ansible.cfg`:

```ini
[defaults]
forks = 12
```

`playbooks/configure-app.yml`:

```yaml
---
- name: Cấu hình ứng dụng trên nhóm staging
  hosts: appservers
  become: true
  gather_facts: true
  strategy: linear
  serial: 8

  tasks:
    - name: Cài công cụ cơ bản
      ansible.builtin.package:
        name:
          - curl
          - jq
        state: present
      throttle: 4

    - name: Đăng ký node vào inventory service
      ansible.builtin.uri:
        url: https://inventory-api.example.net/v1/nodes
        method: POST
        body_format: json
        body:
          hostname: "{{ inventory_hostname }}"
          os: "{{ ansible_facts['distribution'] }}"
        status_code:
          - 200
          - 201
      delegate_to: localhost
      throttle: 2

    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: /opt/catalog
        state: directory
        owner: catalog
        group: catalog
        mode: '0750'

    - name: Bảo đảm dịch vụ đang chạy
      ansible.builtin.service:
        name: catalog
        state: started
        enabled: true
```

Giải thích:
- `forks = 12` đặt worker chung cho lượt chạy.
- `serial: 8` tạo batch tối đa tám host.
- Task package `throttle: 4` giới hạn bốn host đồng thời.
- API task `throttle: 2` giới hạn hai invocation đồng thời; thực thi tại control node nhưng gắn với host gốc.
- Task file/service không có throttle riêng, nhưng vẫn chịu forks và serial.

Vì batch chỉ có tám host, `serial` giới hạn các task thông thường ở tối đa tám host; hai task có điểm nóng được giới hạn thấp hơn. Đây là ví dụ cấu trúc, không phải playbook production sẵn sàng. API cần xác thực an toàn, idempotency, timeout/backoff và xử lý 429; package cần repository phù hợp; service catalog phải tồn tại. Không in token ra output và dùng Vault/secret manager cùng `no_log` phù hợp.

## 9. Đo lường và điều chỉnh thay vì đoán

Một cấu hình tốt cần dựa trên dữ liệu workload.

### Bước 1: Ghi baseline

Theo dõi:
- Tổng thời gian chạy.
- CPU/RAM control node và managed nodes.
- Số kết nối SSH đồng thời.
- Latency, timeout, HTTP 429/503 của API.
- Repository throughput, transaction time và lỗi lock.
- Database active connections, lock waits và query latency.
- Network throughput, disk I/O, queue depth.
- Số host/task failed hoặc unreachable.

### Bước 2: Thay một giới hạn tại một thời điểm

1. Chạy với forks 5, throttle mặc định; ghi baseline.
2. Tăng forks lên 8, giữ các yếu tố khác.
3. Nếu control node ổn nhưng API trả 429, đặt throttle task API thấp hơn.
4. Nếu repository chịu tải tốt, thử tăng throttle package.
5. Kiểm tra throughput có cải thiện và dịch vụ dùng chung có ổn định không.

Đổi nhiều tham số cùng lúc làm khó xác định nguyên nhân. Ghi lại cấu hình đã đo để có thể quay về mức ổn định.

### Bước 3: Dừng tăng khi xuất hiện dấu hiệu bão hòa

- Throughput không tăng hoặc giảm khi tăng worker.
- CPU gần bão hòa, memory pressure/swap tăng.
- Request latency, timeout hoặc 429 tăng.
- Repository/mirror phát sinh 5xx hoặc lock contention.
- Database hết connection hoặc lock waits kéo dài.
- Host mất kết nối hoặc health dịch vụ xấu đi.

Khi thấy các dấu hiệu này, giảm concurrency và điều tra bottleneck. Retry quá nhiều có thể tạo retry storm.

Biểu mẫu ghi kết quả:

| Lần đo | Forks | Throttle API | Throttle package | Thời gian | Lỗi/latency | Kết luận |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Baseline | 5 | — | — | Điền số đo | Điền số đo | Điểm tham chiếu |
| Thử 1 | 8 | — | — | Điền số đo | Điền số đo | Tác động của worker |
| Thử 2 | 8 | 2 | — | Điền số đo | Điền số đo | API ổn định hơn? |
| Thử 3 | 8 | 2 | 4 | Điền số đo | Điền số đo | Mirror chịu tải? |

Đây là biểu mẫu, không phải kết quả benchmark đã đo. Không lấy số ví dụ làm cam kết capacity.

## 10. Kiểm soát an toàn trước khi chạy nhiều worker

Trước khi tăng concurrency, kiểm tra:

1. **Inventory:** đúng host, group và môi trường chưa? Inventory động có thể thay đổi số host giữa các lượt.
2. **Quyền và credential:** nhiều worker có thể cùng dùng token; phạm vi và quota phải rõ.
3. **Idempotence:** task có thể chạy lại mà không tạo bản ghi hoặc tài nguyên trùng không?
4. **Tài nguyên dùng chung:** nhiều host có cùng ghi database, file, API record hoặc storage path không?
5. **Locking:** backend có khóa? Throttle không phải distributed lock.
6. **Timeout/retry:** có backoff không? Tránh retry đồng loạt sau timeout.
7. **Failure policy:** có nên dùng `any_errors_fatal`, `max_fail_percentage` hoặc `serial` để dừng đợt?
8. **Observability:** metric/log có đủ nhưng không làm lộ secret không?
9. **Rollback:** nếu batch đầu thất bại hoặc thay đổi một phần, khôi phục thế nào?
10. **Canary:** đã thử trên nhóm nhỏ trước khi mở rộng chưa?

`throttle` giới hạn thực thi trong một playbook, không phải khóa toàn hệ thống. Nếu hai pipeline chạy cùng lúc, mỗi pipeline đều có thể cho phép hai task API đồng thời; tổng số invocation có thể là bốn hoặc nhiều hơn. Quota toàn cục cần điều phối ở API/job queue hoặc từ phía dịch vụ.

### Kết hợp `--limit` và `serial`

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-app.yml --limit app01 --check --diff
```

`--limit` thu hẹp tập host đã chọn; `serial` chia tập đó thành batch; `forks` và `throttle` giới hạn worker thực thi. Bốn cơ chế không thay thế nhau. `--check` chỉ mô phỏng trong phạm vi module hỗ trợ; `--diff` có thể lộ dữ liệu nhạy cảm nếu template chứa secret.

## 11. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Tăng forks nhưng playbook không nhanh hơn | Bottleneck nằm ở API, DB, repository hoặc network | Đo bottleneck trước khi tăng worker |
| API trả HTTP 429 | Quá nhiều request hoặc vượt quota | Throttle, backoff và quản lý quota |
| `throttle: 5` nhưng chỉ thấy hai worker | Forks thấp, serial nhỏ, ít host hoặc task đang chờ | Kiểm tra tất cả giới hạn |
| `throttle: 20` nhưng chỉ chạy tám host | `serial: 8` hoặc `forks: 8` đang giới hạn | Tính concurrency thực tế |
| Package task chậm dù control node rảnh | Mirror hoặc disk I/O là bottleneck | Giảm/tối ưu throttle, mirror/cache |
| Migration chạy nhiều lần trên database dùng chung | Task được thực hiện trên từng host | Điều phối một lần, khóa migration |
| Delegated API call vẫn phát sinh nhiều request | Delegation không bỏ fan-out theo host gốc | Throttle task hoặc play localhost riêng |
| `run_once` lặp ở batch sau | Có `serial`; run_once có thể theo batch | Tách bước toàn cục sang play riêng |
| API vẫn vượt quota dù throttle nhỏ | Job khác cùng gọi API hoặc một invocation tạo nhiều request | Rate limiter ở tầng dịch vụ |
| Tăng throttle làm lỗi SSH | Bastion/SSH server chịu nhiều session | Giảm worker hoặc tăng capacity có kiểm soát |
| Retry làm quá tải nặng hơn | Retry đồng loạt, thiếu backoff | Giới hạn retry và backoff |
| Nghĩ throttle chia concurrency theo item | Loop xử lý item theo task trên mỗi host | Phân biệt concurrency host và item |

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành 1: quan sát forks

Dùng inventory lab gồm 10 host thử nghiệm với task `debug` hoặc task đọc nhẹ. Chạy lần lượt:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml --forks 2

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml --forks 5

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml --forks 10
```

Ghi lại thời gian, CPU/RAM và số connection. Với task rất nhẹ, chênh lệch có thể nhỏ; mục tiêu là hiểu worker limit.

### Bài thực hành 2: throttle riêng một task

1. Giữ `forks = 8`.
2. Tạo task đọc trạng thái trên 10 host.
3. Thêm `throttle: 2`.
4. So sánh với task không throttle.
5. Đặt `serial: 4` và dự đoán mức đồng thời tối đa.
6. Quan sát giới hạn nào đang chi phối.

Không tạo tải lên database/API/repository thật cho bài tập.

### Bài thực hành 3: điều phối theo loại tài nguyên

Thiết kế playbook giả lập ba nhóm task: cài package với throttle 4; gọi API đọc với throttle 2; tạo cấu hình local trên từng host không có throttle riêng. Giải thích lý do chọn các giới hạn, thêm log thời gian và ghi baseline. Khi chuyển sang staging, phải xác nhận quota, phạm vi host và phương án khôi phục.

### Câu hỏi tự kiểm tra

**1. `forks` điều khiển điều gì?**  
Giới hạn số worker Ansible xử lý host đồng thời ở cấp lượt chạy.

**2. `throttle` điều khiển điều gì?**  
Giới hạn số worker đồng thời thực hiện task hoặc block cụ thể; nó chỉ giảm mức song song được phép bởi các giới hạn cấp cao hơn.

**3. `throttle: 2` có nghĩa toàn bộ play chỉ chạy hai host không?**  
Không. Nó chỉ áp dụng ở task/block được khai báo; task khác vẫn có thể dùng worker theo giới hạn chung.

**4. Với `forks = 20`, `serial = 5` và `throttle = 2`, task bị throttle có thể chạy tối đa bao nhiêu host cùng lúc?**  
Tối đa hai host. Task không có throttle riêng bị giới hạn bởi batch năm host.

**5. Tăng forks có giải quyết API rate limit không?**  
Không. Nó có thể làm số invocation đồng thời tăng. Hãy throttle task API, backoff và quản lý quota.

**6. `delegate_to: localhost` có nghĩa API chỉ được gọi một lần không?**  
Không. Task vẫn có thể phát sinh theo từng host gốc; cần throttle hoặc play điều phối riêng.

**7. `loop` có chạy từng item song song theo forks không?**  
Không mặc định. Loop xử lý item trên mỗi host; forks điều phối host.

**8. `serial` và `throttle` khác nhau thế nào?**  
Serial chia host thành batch cho play; throttle giới hạn concurrency của task/block.

**9. Throttle migration xuống 1 có đảm bảo migration chỉ chạy một lần toàn hệ thống không?**  
Không. Task có thể chạy tuần tự trên từng host; cần bước điều phối một lần hoặc migration lock.

**10. Làm thế nào chọn forks/throttle phù hợp?**  
Bắt đầu từ mức an toàn, đo throughput, latency, lỗi và tài nguyên control node/backend; điều chỉnh từng bước theo metric.

Điều phối concurrency trong Ansible không phải cuộc thi đặt số worker cao nhất. **`forks` thiết lập nhịp chung cho lượt chạy, `throttle` bảo vệ task có điểm nghẽn, `serial` giới hạn batch host và `strategy` xác định nhịp tiến qua task.** Chọn từng giới hạn theo tài nguyên thực sự bị tiêu thụ, thử trên môi trường kiểm soát và quan sát hệ thống trước khi mở rộng. Cách làm này giúp playbook đạt throughput phù hợp mà vẫn giữ được tính nhất quán, kiểm soát lỗi và độ ổn định của hạ tầng.

## Tài liệu tham khảo chính thức

- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Configuration settings: DEFAULT_FORKS](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html#default-forks)
- [Ansible — ansible-playbook command line: --forks](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Loops and loop control](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html)
