# Giới hạn tài nguyên và kiểm tra nhật ký service khi tích hợp thất bại

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong GitLab CI/CD, job container có thể cần các service container chạy kèm, ví dụ PostgreSQL, Redis, Elasticsearch hoặc một dịch vụ giả lập API. Những container này cùng tham gia vào quá trình kiểm thử hoặc build tích hợp. Nếu service thiếu CPU/RAM, khởi động chậm, bị dừng hoặc không sẵn sàng khi script bắt đầu, job có thể thất bại dù mã ứng dụng không có lỗi.

Sau bài học, người học có thể xác định tài nguyên mà job và service sử dụng, cấu hình giới hạn theo Docker hoặc Kubernetes executor, phân biệt lỗi khởi động với lỗi ứng dụng, bật log service để điều tra, và xử lý sự cố tích hợp theo một quy trình có thể lặp lại.

## 1. Job container và service container

Trong cấu hình GitLab CI/CD, `image` xác định môi trường chính chạy script của job. `services` khai báo các container phụ trợ được khởi động cùng job để cung cấp dịch vụ qua mạng.

Ví dụ job kiểm thử cần PostgreSQL và Redis:

```yaml
integration-test:
  image: node:22-bookworm
  services:
    - name: postgres:16
      alias: db
    - name: redis:7
      alias: cache
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-only-password"
  script:
    - npm ci
    - npm run test:integration
```

Job chạy trong image Node. PostgreSQL và Redis chạy trong các service container riêng. Script có thể kết nối PostgreSQL bằng hostname `db` và Redis bằng hostname `cache` trong mạng mà Runner thiết lập cho job. Ví dụ sử dụng mật khẩu minh họa chỉ dành cho môi trường CI dùng một lần; không dùng mật khẩu cố định này cho môi trường thật.

Service container không phải tiến trình con bên trong job container. Chúng có vòng đời, filesystem và giới hạn tài nguyên riêng. Vì vậy, khi điều tra sự cố, cần xem cả log của job lẫn log của từng service.

```mermaid
flowchart TD
    A[GitLab Runner nhận job] --> B[Khởi tạo job container]
    A --> C[Khởi tạo PostgreSQL service]
    A --> D[Khởi tạo Redis service]
    B --> E[Mạng job và services]
    C --> E
    D --> E
    E --> F[Job kiểm tra readiness và chạy integration tests]
    F --> G[Thu thập log và kết quả]
```

## 2. Tài nguyên cần theo dõi

Service container tiêu thụ tài nguyên độc lập với job container. Các giới hạn cần quan tâm gồm:

| Tài nguyên | Biểu hiện khi thiếu | Hướng điều tra |
| --- | --- | --- |
| CPU | Service khởi động chậm, phản hồi truy vấn chậm, timeout hoặc CPU bị throttling | Kiểm tra CPU usage, CPU limit và thời gian xử lý |
| RAM | Service bị OOM kill, khởi động lại hoặc mất kết nối đột ngột | Kiểm tra memory usage, memory limit và log OOM |
| Disk/ephemeral storage | Database không ghi được dữ liệu, log hoặc dữ liệu tạm; container/pod có thể bị eviction | Kiểm tra dung lượng volume, writable layer và ephemeral storage |
| Network | Kết nối chập chờn, timeout, DNS/alias không phân giải được | Kiểm tra alias, port, network policy, firewall và trạng thái service |
| Process/file descriptors | Không tạo được connection/process mới, báo lỗi tài nguyên hệ thống | Kiểm tra giới hạn tiến trình, file descriptor và log service |

Không nên chỉ tăng memory khi job timeout. Timeout có thể do service chưa sẵn sàng, sai hostname/port, migration chạy lâu, connection pool cạn hoặc network bị chặn. Hãy xác định tài nguyên hoặc bước nào đang nghẽn trước khi thay đổi giới hạn.

### Job và service có giới hạn riêng

Job container thường chạy công cụ build/test và script; service container chạy database, cache hoặc hệ thống phụ trợ. Một job có thể có đủ RAM nhưng service bị giới hạn quá thấp, hoặc ngược lại. Việc đặt giới hạn cho job container không tự động chứng minh service container nhận cùng giới hạn.

Trong nhiều cấu hình, giới hạn service được quản lý tại Runner/executor thay vì khai báo trực tiếp trong `services:` của `.gitlab-ci.yml`. Điều này giúp quản trị viên kiểm soát tài nguyên trên hạ tầng dùng chung và tránh để mỗi pipeline tự cấp tài nguyên không giới hạn.

## 3. Giới hạn tài nguyên với Docker executor

Với Docker executor, GitLab Runner tạo container riêng cho job và cho từng service. Quản trị viên có thể đặt giới hạn mặc định trong `config.toml` của Runner. Một số tùy chọn thường dùng trong phần `[runners.docker]` gồm:

| Tùy chọn | Áp dụng cho | Ý nghĩa |
| --- | --- | --- |
| `memory` | Job container | Giới hạn bộ nhớ của container chạy job |
| `cpus` | Job container | Giới hạn số CPU mà job container có thể sử dụng |
| `service_memory` | Service container | Giới hạn bộ nhớ của mỗi service container |
| `service_cpus` | Service container | Giới hạn CPU của service container |
| `memory_swap` / `service_memory_swap` | Job/service | Kiểm soát giới hạn bộ nhớ cộng swap theo cấu hình Docker |
| `memory_reservation` / `service_memory_reservation` | Job/service | Mức bộ nhớ reservation theo cơ chế Docker |

Ví dụ minh họa phần cấu hình Docker executor trong `config.toml`:

```toml
[[runners]]
  name = "docker-ci-runner"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.21"
    memory = "2g"
    cpus = "2"
    service_memory = "1g"
    service_cpus = "1"
```

Trong ví dụ, job container có giới hạn cấu hình riêng và mỗi service container được áp dụng giới hạn service. Giá trị thực tế cần dựa trên số lượng job chạy đồng thời, mức tiêu thụ của image và dung lượng host. Cú pháp và các tùy chọn khả dụng phụ thuộc phiên bản GitLab Runner và Docker; quản trị viên cần đối chiếu cấu hình Runner đang triển khai.

Không đặt giới hạn quá thấp khiến database không đủ RAM để khởi động, nhưng cũng không cấp quá cao cho mọi service. Nếu runner chạy nhiều job đồng thời, tổng mức tài nguyên có thể được yêu cầu bởi nhiều job cùng lúc và vượt năng lực host dù từng container có giới hạn riêng.

## 4. Giới hạn tài nguyên với Kubernetes executor

Kubernetes executor tạo pod cho job. Pod có thể chứa container build, helper và các service container. Kubernetes quản lý tài nguyên bằng `requests` và `limits`:

- `requests` là lượng CPU/RAM được khai báo để scheduler dùng khi đặt pod lên node và để quản lý mức tài nguyên cơ sở.
- `limits` là ngưỡng tối đa container được phép sử dụng. CPU vượt giới hạn thường bị throttling; container vượt memory limit có thể bị OOM kill.

GitLab Runner Kubernetes executor có cấu hình riêng cho tài nguyên của build container và service container, chẳng hạn `cpu_request`, `memory_request`, `cpu_limit`, `memory_limit` và các tùy chọn `service_*` tương ứng. Các giá trị được đặt trong cấu hình Runner do quản trị viên quản lý.

Ví dụ minh họa:

```toml
[[runners]]
  executor = "kubernetes"
  [runners.kubernetes]
    cpu_request = "500m"
    memory_request = "512Mi"
    cpu_limit = "2"
    memory_limit = "2Gi"
    service_cpu_request = "250m"
    service_memory_request = "256Mi"
    service_cpu_limit = "1"
    service_memory_limit = "1Gi"
```

Các giá trị trên là ví dụ để minh họa cách tách tài nguyên build và service. Cấu hình thực tế còn phụ thuộc phiên bản Runner, quota của namespace, admission policy, loại node và các giới hạn do cluster áp dụng. Nếu service bị OOM kill, kiểm tra `limits.memory`, sự kiện pod và log container thay vì chỉ tăng giới hạn của build container.

Với Kubernetes, cũng cần xem xét giới hạn `ephemeral-storage` nếu service ghi nhiều dữ liệu vào filesystem tạm. Dữ liệu database kiểm thử nên được đặt trong volume phù hợp nếu cần giữ qua các bước trong cùng job; thông thường service container CI nên dùng dữ liệu tạm và không phụ thuộc trạng thái tồn tại giữa các job.

## 5. Readiness và health check của service

Container ở trạng thái running chưa chắc ứng dụng bên trong đã sẵn sàng nhận kết nối. Database có thể còn đang khởi tạo data directory, chạy recovery, áp dụng cấu hình hoặc tạo schema. Redis có thể đang nạp dữ liệu; service giả lập API có thể chưa mở port.

GitLab Runner có cơ chế chờ service khởi động tùy executor. Với Docker executor, Runner thường kiểm tra các port được image công bố; nếu không phát hiện port phù hợp, log job có thể hiển thị cảnh báo về service health check. Cơ chế này chỉ kiểm tra khả năng kết nối ở mức cổng, không chứng minh truy vấn SQL hoặc API nghiệp vụ đã hoạt động đúng.

Vì vậy, job nên có bước readiness riêng phù hợp với service. Ví dụ, image job cần cài PostgreSQL client để sử dụng `pg_isready`:

```yaml
integration-test:
  image: node:22-bookworm
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-only-password"
  script:
    - apt-get update && apt-get install -y --no-install-recommends postgresql-client
    - until pg_isready -h db -p 5432 -U runner; do echo "Waiting for PostgreSQL"; sleep 2; done
    - npm ci
    - npm run test:integration
```

`pg_isready` kiểm tra PostgreSQL có nhận kết nối hay không. Trong pipeline thực tế, nên giới hạn thời gian chờ để job không lặp vô hạn:

```bash
for attempt in $(seq 1 30); do
  if pg_isready -h db -p 5432 -U runner; then
    exit 0
  fi
  sleep 2
done
echo "PostgreSQL did not become ready in time"
exit 1
```

Đây là thời gian chờ tối đa khoảng một phút. Hãy chọn ngưỡng phù hợp với thời gian khởi động bình thường của service. Nếu service không sẵn sàng, job nên dừng với thông báo rõ ràng để log giúp xác định nguyên nhân.

## 6. Kiểm tra log service khi tích hợp thất bại

Khi test tích hợp thất bại, log của job thường chỉ cho biết ứng dụng không kết nối được hoặc truy vấn bị timeout. Log service có thể chỉ ra nguyên nhân sâu hơn: cấu hình sai, thiếu quyền, hết bộ nhớ, lỗi khởi tạo dữ liệu, port đã được sử dụng hoặc service từ chối kết nối.

### Đọc log service trong job trace

Khi service không khởi động hoặc health check thất bại, GitLab Runner có thể ghi thông tin chẩn đoán và log service vào job trace. Hãy tìm các đoạn liên quan đến tên service, health check, port, lỗi khởi động và thời điểm job bắt đầu script.

Có thể bật biến `CI_DEBUG_SERVICES` để yêu cầu Runner ghi log service vào job trace:

```yaml
integration-test:
  variables:
    CI_DEBUG_SERVICES: "true"
  services:
    - name: postgres:16
      alias: db
  script:
    - ./scripts/wait-for-db.sh
    - npm run test:integration
```

Chỉ bật chế độ này trong lần điều tra có kiểm soát và tắt sau khi hoàn tất. Log service có thể chứa dữ liệu nhạy cảm, token, thông tin kết nối hoặc nội dung biến môi trường. Do log của service có thể được xen kẽ với log job, cơ chế che giá trị masked không bảo đảm loại bỏ mọi dạng rò rỉ sau khi dữ liệu bị chia nhỏ hoặc biến đổi. Không bật debug service trên pipeline không tin cậy hoặc service production có dữ liệu thật.

### Đọc log trên Docker host

Nếu quản trị viên có quyền truy cập máy chạy Docker executor, có thể kiểm tra container và log trực tiếp trên host:

```bash
docker ps -a
docker logs <service-container-id>
docker inspect <service-container-id>
```

`docker ps -a` liệt kê container, kể cả container đã dừng. `docker logs` hiển thị stdout/stderr của service. `docker inspect` cung cấp trạng thái, exit code, cấu hình mạng và thông tin mount/resource. Tên hoặc ID container phải được lấy từ môi trường runner thực tế; không giả định container luôn tồn tại sau khi job kết thúc vì Runner có thể đã dọn dẹp.

Không cấp Docker socket cho job chỉ để chạy `docker logs`. Việc truy cập Docker daemon trên host có thể trao cho job quyền rất lớn. Nếu cần log host, quản trị viên Runner nên thu thập từ máy chủ và chia sẻ phần thông tin đã loại bỏ secrets.

### Đọc log trên Kubernetes

Với Kubernetes executor, quản trị viên có thể tìm pod của job trong namespace Runner sử dụng, sau đó đọc log của từng container:

```bash
kubectl get pods -n <runner-namespace>
kubectl describe pod <job-pod> -n <runner-namespace>
kubectl logs <job-pod> -n <runner-namespace> -c <service-container>
kubectl logs <job-pod> -n <runner-namespace> -c <service-container> --previous
```

`describe pod` hiển thị trạng thái container, sự kiện scheduling, pull image, probe, eviction và OOM. `logs --previous` lấy log của lần chạy container trước nếu container đã restart và runtime còn lưu log đó. Tên container service phụ thuộc cách Runner tạo pod và cấu hình job.

Quyền đọc pod và log phụ thuộc RBAC. Không cấp quyền cluster-admin cho job chỉ để debug service; hãy để quản trị viên hoặc tài khoản quan sát có quyền tối thiểu thực hiện việc này.

## 7. Đọc các dấu hiệu thường gặp trong log

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `connection refused` | Service chưa mở port, khởi động thất bại hoặc sai port/alias | Kiểm tra log khởi động, readiness, port và hostname |
| `could not translate host name` | Alias/DNS service không đúng hoặc container không cùng network | Kiểm tra `services:alias`, network của executor và tên host trong cấu hình ứng dụng |
| `timeout` khi kết nối | Service quá tải, khởi động chậm, network bị chặn hoặc timeout quá ngắn | Kiểm tra CPU/RAM, readiness, network và thời gian chờ |
| `OOMKilled` hoặc exit code `137` | Container vượt giới hạn memory hoặc node thiếu bộ nhớ | Kiểm tra memory limit, memory usage, pod events và log trước khi bị dừng |
| `no space left on device` | Hết disk, writable layer hoặc ephemeral storage | Kiểm tra dung lượng host/node, volume, log và dữ liệu tạm |
| `too many connections` | Database hết connection slot hoặc ứng dụng mở quá nhiều kết nối | Kiểm tra connection pool, số worker và giới hạn connection của service |
| `permission denied` | User trong service không ghi được data directory hoặc volume | Kiểm tra UID/GID, owner, mode, security context và mount |
| Health check timeout | Port chưa sẵn sàng hoặc image không công bố port để Runner kiểm tra | Kiểm tra port, log service và cơ chế readiness riêng trong script |

Khi đọc log, ghi nhận mốc thời gian. Nếu service đã crash trước khi script bắt đầu, lỗi ứng dụng trong job chỉ là hệ quả. Nếu service vẫn hoạt động nhưng truy vấn thất bại, hãy kiểm tra cấu hình database, schema, credential và dữ liệu test.

## 8. Quy trình xử lý lỗi tích hợp

Một quy trình có thứ tự giúp tránh thay đổi tài nguyên hoặc cấu hình một cách ngẫu nhiên:

1. **Xác định service liên quan.** Đọc cấu hình `services`, alias, image, port và biến môi trường mà job sử dụng.
2. **Xác định thời điểm lỗi.** Service không pull được image, không khởi động, health check timeout hay test chạy rồi mới lỗi?
3. **Kiểm tra readiness và kết nối.** Xác nhận hostname/alias, port và trạng thái ứng dụng bên trong service.
4. **Đọc log service.** Tìm lỗi cấu hình, quyền, khởi tạo dữ liệu, crash, OOM hoặc hết dung lượng.
5. **Đối chiếu tài nguyên.** Kiểm tra CPU/RAM/disk limit của service container và năng lực của host/node.
6. **Kiểm tra cấu hình Runner/executor.** Xác định Docker hay Kubernetes executor, giới hạn service và chính sách mạng/volume.
7. **Thử lại với thay đổi nhỏ.** Điều chỉnh một yếu tố có bằng chứng, chạy lại job và so sánh log trước/sau.
8. **Tắt debug và thu hồi dữ liệu nhạy cảm.** Gỡ `CI_DEBUG_SERVICES`, tránh lưu log chứa secrets vào artifact và giới hạn quyền truy cập log.

```mermaid
flowchart TD
    A[Integration test failed] --> B{Service có khởi động?}
    B -- Không --> C[Kiểm tra pull image, config và service logs]
    B -- Có --> D{Service có ready và kết nối được?}
    D -- Không --> E[Kiểm tra alias, port, health check và network]
    D -- Có --> F{Có dấu hiệu thiếu tài nguyên?}
    F -- Có --> G[Kiểm tra CPU, RAM, disk và OOM/eviction]
    F -- Không --> H[Kiểm tra schema, credentials, dữ liệu và ứng dụng]
    C --> I[Thay đổi có kiểm soát và chạy lại]
    E --> I
    G --> I
    H --> I
```

## 9. Thiết kế tài nguyên phù hợp

Không có một con số CPU/RAM phù hợp cho mọi service. Hãy đo mức sử dụng trong các lần chạy bình thường và khi tải cao, sau đó đặt giới hạn có khoảng dự phòng.

- Với PostgreSQL, mức RAM cần phụ thuộc cấu hình shared buffers, số kết nối, dữ liệu test và các thao tác migration/index.
- Với Redis, bộ nhớ phụ thuộc dữ liệu, chính sách eviction và cấu hình persistence.
- Với Elasticsearch hoặc dịch vụ JVM, cần tính heap cùng bộ nhớ native và overhead của container; giới hạn container không nên chỉ bằng heap.
- Với service giả lập API, mức tài nguyên có thể thấp hơn nhưng cần đủ CPU để xử lý đồng thời các test.

Nếu nhiều job chạy song song, tổng nhu cầu của tất cả job và service phải nằm trong khả năng host hoặc quota Kubernetes. Một runner có thể đủ tài nguyên cho một job nhưng quá tải khi nhiều pipeline chạy đồng thời. Hãy điều chỉnh concurrency cùng với giới hạn container, không chỉ tăng giới hạn riêng của service.

## 10. Ghi nhớ khi debug service

- `image` chạy script của job; `services` cung cấp container phụ trợ với vòng đời và tài nguyên riêng.
- Job và service cần được kiểm soát CPU/RAM riêng theo Docker hoặc Kubernetes executor.
- Container running chưa đồng nghĩa ứng dụng đã ready; hãy kiểm tra readiness ở mức ứng dụng trước khi test.
- Đọc cả job trace và log service để phân biệt lỗi kết nối, lỗi khởi động, lỗi ứng dụng và lỗi thiếu tài nguyên.
- `CI_DEBUG_SERVICES` hữu ích khi điều tra nhưng có thể làm lộ dữ liệu nhạy cảm trong log; chỉ bật tạm thời trên pipeline tin cậy.
- Không cấp Docker socket hoặc quyền cluster rộng cho job chỉ để lấy log; quản trị viên có thể quan sát hạ tầng từ bên ngoài.
- Điều chỉnh giới hạn dựa trên số liệu và thử từng thay đổi có kiểm soát.

Khi kết hợp giới hạn tài nguyên phù hợp, kiểm tra readiness và đọc log service đúng cách, nhóm phát triển có thể phân biệt lỗi ứng dụng với lỗi hạ tầng tích hợp, rút ngắn thời gian xử lý và giữ pipeline ổn định khi chạy đồng thời.
