# Kubernetes executor và tài nguyên pod

GitLab Runner có thể dùng Kubernetes executor để chạy mỗi job CI/CD trong một Kubernetes Pod. Khi nhận job, Runner giao tiếp với Kubernetes API để tạo pod, theo dõi quá trình thực thi, gửi log và trạng thái về GitLab, sau đó dọn dẹp pod theo cấu hình. Cách tổ chức này tận dụng khả năng lập lịch và mở rộng của Kubernetes, đồng thời tạo môi trường riêng cho từng job.

Để vận hành ổn định, cần hiểu pod chứa những container nào, tài nguyên được cấp cho từng container ra sao, Kubernetes chọn node như thế nào và dữ liệu nào còn tồn tại sau khi job kết thúc. Cấu hình CPU, bộ nhớ và ephemeral storage ảnh hưởng trực tiếp đến khả năng lập lịch, tốc độ job và nguy cơ bị throttling, OOMKilled hoặc eviction.

## 1. Luồng thực thi của Kubernetes executor

Kubernetes executor có hai thành phần cần phân biệt:

- **GitLab Runner manager**: tiến trình Runner đăng ký với GitLab, nhận job và gọi Kubernetes API để tạo, theo dõi hoặc xóa pod. Manager thường chạy trong một pod riêng hoặc trên một máy có quyền truy cập cluster.
- **Job pod**: pod được tạo cho một job cụ thể. Các container bên trong pod thực hiện checkout, chạy script, hỗ trợ artifact/cache và cung cấp dịch vụ phụ trợ.

```mermaid
flowchart TD
    G["GitLab: job pending"] --> R["GitLab Runner manager"]
    R -->|Kubernetes API| K["Kubernetes scheduler"]
    K --> N["Node phù hợp"]
    N --> P["Pod của job"]
    P --> B["Build container: script"]
    P --> H["Helper container: Git, artifacts, cache"]
    P --> S["Service containers: database, broker..."]
    B --> O["Exit code và log"]
    H --> A["Artifacts/cache"]
    O --> R
    A --> R
    R --> G
    R -->|Xóa pod sau job| P
```

Luồng tổng quát:

1. GitLab đưa job vào hàng đợi và Runner manager nhận job phù hợp.
2. Runner manager gửi yêu cầu tạo pod đến Kubernetes API trong namespace đã cấu hình.
3. Kubernetes scheduler tìm node đáp ứng requests, node selector, affinity, tolerations, quota và các ràng buộc khác.
4. Pod khởi chạy các container cần thiết. Build container thực thi script; helper container hỗ trợ các thao tác GitLab Runner; service containers cung cấp dịch vụ phụ trợ nếu job khai báo.
5. Runner theo dõi trạng thái pod và container, thu thập log, xử lý artifact/cache và báo kết quả về GitLab.
6. Khi job hoàn tất, Runner dọn dẹp tài nguyên pod theo cấu hình.

Thông thường, mỗi job có một pod riêng. Hai job trong cùng pipeline có thể chạy trên hai pod khác nhau, thậm chí trên hai node khác nhau. Vì vậy, không nên giả định filesystem, tiến trình hoặc biến shell của job trước vẫn tồn tại trong job sau.

## 2. Các container trong job pod

Một job pod thường có các nhóm container sau:

| Container | Vai trò | Ví dụ |
|---|---|---|
| Build container | Chạy các lệnh trong `before_script`, `script` và phần thực thi chính của job. | Image `node:22-alpine` để cài dependency và chạy test. |
| Helper container | Hỗ trợ Runner thực hiện checkout source, xử lý artifact, cache và một số thao tác nội bộ. | Helper image tương thích với phiên bản GitLab Runner. |
| Service container | Cung cấp dịch vụ phụ trợ được khai báo trong job. | PostgreSQL, Redis hoặc dịch vụ cần cho integration test. |

Các container trong cùng pod chia sẻ network namespace của pod. Với Kubernetes executor, build container thường truy cập service container qua `localhost` và cổng dịch vụ; cần dùng đúng cổng mà service lắng nghe. Container không tự động chia sẻ filesystem. Chỉ những volume được mount chung mới tạo vùng file dùng chung giữa các container.

### Build container

Build container sử dụng image được khai báo trong job hoặc cấu hình mặc định của Runner:

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm run test:integration
```

Image quyết định công cụ, thư viện hệ thống và môi trường của lệnh. Nên chọn image phù hợp với ứng dụng, ghim phiên bản cụ thể và tránh dùng image `latest` nếu cần khả năng tái tạo. Runner cần truy cập được registry để tải image; với registry riêng, phải cấu hình thông tin xác thực theo cơ chế an toàn.

### Helper container

Helper container thực hiện các thao tác mà Runner cần để chuẩn bị workspace và trao đổi dữ liệu với GitLab. Phiên bản helper image cần tương thích với GitLab Runner và kiến trúc node. Thông thường nên để Runner chọn helper image tương ứng, chỉ tùy chỉnh khi có yêu cầu rõ ràng và đã kiểm tra tính tương thích.

### Service containers

Job có thể khai báo dịch vụ như database hoặc message broker:

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DATABASE_HOST: localhost
  script:
    - npm ci
    - npm run test:integration
```

Ví dụ giả định project đã khai báo biến CI/CD `CI_TEST_DB_PASSWORD` với giá trị phù hợp. Không lưu mật khẩu thật trong repository. Job phải chờ database sẵn sàng trước khi chạy test; việc container đã khởi động không luôn đồng nghĩa dịch vụ đã nhận kết nối. Có thể dùng lệnh health check hoặc vòng lặp chờ có giới hạn thời gian.

## 3. Requests và limits: Kubernetes cấp tài nguyên như thế nào?

Kubernetes sử dụng **resource requests** và **resource limits** để lập lịch và giới hạn mức tiêu thụ tài nguyên của container.

- **Request** là lượng tài nguyên container yêu cầu. Scheduler dùng request để đánh giá node có đủ năng lực nhận pod hay không.
- **Limit** là mức tối đa container được phép sử dụng đối với tài nguyên có hỗ trợ giới hạn.

Các đơn vị thường gặp:

| Tài nguyên | Ví dụ | Ý nghĩa |
|---|---|---|
| CPU | `100m`, `500m`, `1` | `1000m` tương đương 1 CPU; `500m` tương đương nửa CPU. |
| Memory | `128Mi`, `512Mi`, `2Gi` | Dung lượng bộ nhớ theo đơn vị nhị phân. |
| Ephemeral storage | `512Mi`, `2Gi` | Dung lượng lưu trữ tạm trên node dành cho container/pod. |

### CPU request và CPU limit

CPU request ảnh hưởng đến quyết định xếp pod lên node. Nếu request quá cao so với tài nguyên còn khả dụng, pod có thể ở trạng thái `Pending` với lý do không thể lập lịch.

CPU limit giới hạn thời gian CPU mà container có thể sử dụng. Khi container cần nhiều CPU hơn limit, Kubernetes có thể throttle CPU. Job vẫn chạy nhưng chậm, đặc biệt với compile, test song song hoặc xử lý dữ liệu lớn.

### Memory request và memory limit

Memory request được scheduler dùng để chọn node. Memory limit đặt giới hạn bộ nhớ cho container. Nếu tiến trình vượt giới hạn, kernel có thể kết thúc tiến trình và container thường hiển thị trạng thái `OOMKilled`.

Khác với CPU, vượt memory limit thường dẫn đến kết thúc tiến trình thay vì chỉ bị giảm tốc. Vì vậy, đặt memory limit quá thấp có thể làm job thất bại đột ngột; đặt quá cao lại làm giảm số pod có thể được xếp lên node và tăng nguy cơ thiếu tài nguyên toàn cluster.

### Ephemeral storage

Ephemeral storage là vùng lưu trữ tạm trên node, được dùng cho writable container layer, log và các vùng dữ liệu tạm như `emptyDir`. Request ảnh hưởng đến lập lịch; limit giúp kiểm soát mức sử dụng. Khi pod hoặc node vượt ngưỡng lưu trữ tạm, Kubernetes có thể eviction pod.

Job build frontend, giải nén dependency hoặc tạo nhiều file trung gian có thể tiêu thụ nhiều ephemeral storage dù CPU và memory vẫn đủ. Cần theo dõi dung lượng workspace, log và thư mục tạm khi điều tra pod bị eviction.

## 4. Phân bổ tài nguyên cho build, helper và service

Một pod có thể gồm nhiều container, và mỗi nhóm container có thể được cấu hình request/limit riêng. Runner hỗ trợ các thiết lập chung cho build container cùng các thiết lập riêng cho helper và service containers.

Ví dụ cấu hình trong `config.toml` của GitLab Runner:

```toml
[[runners]]
  name = "kubernetes-ci"
  url = "https://gitlab.example.com"
  token = "REDACTED_RUNNER_AUTH_TOKEN"
  executor = "kubernetes"

  [runners.kubernetes]
    namespace = "ci-jobs"
    image = "alpine:3.20"
    cpu_request = "250m"
    cpu_limit = "1"
    memory_request = "256Mi"
    memory_limit = "1Gi"
    ephemeral_storage_request = "512Mi"
    ephemeral_storage_limit = "2Gi"
    helper_cpu_request = "100m"
    helper_cpu_limit = "500m"
    helper_memory_request = "128Mi"
    helper_memory_limit = "512Mi"
    service_cpu_request = "100m"
    service_cpu_limit = "500m"
    service_memory_request = "128Mi"
    service_memory_limit = "512Mi"
    privileged = false
```

Các giá trị trên chỉ là ví dụ khởi đầu. Cần đo mức sử dụng thực tế của job, helper và service để chọn request/limit phù hợp. Token trong ví dụ là placeholder; không commit token thật hoặc file cấu hình chứa credential vào repository.

### Ghi đè tài nguyên theo từng job

Trong một số môi trường, quản trị viên muốn cho job nặng dùng nhiều tài nguyên hơn job thông thường. Kubernetes executor hỗ trợ các biến job như:

```yaml
variables:
  KUBERNETES_CPU_REQUEST: "500m"
  KUBERNETES_CPU_LIMIT: "1"
  KUBERNETES_MEMORY_REQUEST: "512Mi"
  KUBERNETES_MEMORY_LIMIT: "1Gi"
```

Các biến này chỉ có tác dụng khi Runner administrator cho phép ghi đè và đặt giới hạn tối đa tương ứng trong cấu hình Runner, ví dụ `cpu_request_overwrite_max_allowed`, `cpu_limit_overwrite_max_allowed`, `memory_request_overwrite_max_allowed` và `memory_limit_overwrite_max_allowed`. Nếu không được bật, giá trị từ job có thể bị bỏ qua. Chính sách giới hạn ghi đè ngăn job tự yêu cầu tài nguyên vượt quá ngân sách của runner hoặc namespace.

Các biến ghi đè tài nguyên cho helper/service có tên và điều kiện cấu hình riêng. Khi cần dùng, hãy đối chiếu phiên bản GitLab Runner đang triển khai và chỉ cho phép những mức ghi đè phù hợp với workload.

## 5. Kubernetes chọn node để chạy pod

Pod chỉ được lập lịch khi có node thỏa mãn các yêu cầu về tài nguyên và ràng buộc scheduling. Ngoài requests, Runner có thể cấu hình các thuộc tính như:

- `node_selector`: chỉ chọn node có label phù hợp, ví dụ node dành riêng cho workload CI.
- Node affinity: mô tả điều kiện chọn node linh hoạt hơn, có thể bắt buộc hoặc ưu tiên.
- Tolerations: cho phép pod được đặt lên node có taint tương ứng.
- Namespace resource quota và limit range: giới hạn tổng tài nguyên hoặc giá trị mặc định trong namespace.
- Image pull secrets và quyền truy cập registry: ảnh hưởng đến khả năng tải image sau khi pod được lập lịch.

Ví dụ node selector trong `config.toml`:

```toml
[runners.kubernetes.node_selector]
  "kubernetes.io/os" = "linux"
  "workload" = "ci"
```

Node selector này yêu cầu node có hai label tương ứng. Nếu cluster không có node nào thỏa mãn, pod sẽ ở trạng thái `Pending`. Nếu node có label nhưng không đủ CPU hoặc memory theo requests, pod cũng không được lập lịch.

### Tác động của concurrency

Khi nhiều job chạy đồng thời, mỗi pod tiêu thụ một phần tài nguyên của node. Nếu một runner cho phép quá nhiều job song song, tổng requests có thể vượt năng lực cluster, khiến job xếp hàng ở trạng thái pending. Ngược lại, giới hạn concurrency quá thấp có thể làm runner không tận dụng hết tài nguyên.

Nên đặt concurrency dựa trên tổng requests dự kiến của các pod và năng lực node pool. Khi tăng số job song song, hãy theo dõi CPU, memory, ephemeral storage, thời gian chờ scheduler và giới hạn quota của namespace.

## 6. Cô lập và quyền truy cập trong Kubernetes executor

Mỗi job chạy trong pod riêng giúp giới hạn tiến trình và filesystem của job trong vòng đời pod. Tuy vậy, pod không phải ranh giới bảo mật tuyệt đối như máy ảo. Các container vẫn chia sẻ kernel của node; các container trong cùng pod chia sẻ network namespace và có thể dùng volume được mount chung.

### Hai service account khác nhau

Khi thiết kế quyền, cần phân biệt:

1. **Danh tính của Runner manager**: dùng để gọi Kubernetes API tạo, theo dõi và xóa pod, cùng các tài nguyên liên quan. Danh tính này cần RBAC đủ quyền trong namespace được quản lý.
2. **Service account của job pod**: là danh tính mà tiến trình trong job sử dụng khi gọi Kubernetes API hoặc dịch vụ trong cluster. Job thường không cần quyền quản trị cluster; chỉ cấp quyền tối thiểu nếu workload thực sự cần truy cập Kubernetes.

Không cấp `cluster-admin` cho job pod chỉ để làm cho pipeline chạy được. Nếu một job triển khai cần truy cập cluster, hãy cấp một service account riêng với quyền giới hạn theo namespace và loại tài nguyên cần thao tác.

### Giảm quyền container

Với workload thông thường, ưu tiên:

- Không chạy container ở chế độ privileged nếu không thật sự cần.
- Không mount Docker socket của node vào job pod.
- Dùng user không phải root nếu image và công cụ hỗ trợ.
- Hạn chế capability Linux và quyền ghi filesystem.
- Không mount secret hoặc volume nhạy cảm vào mọi job.
- Tách runner/namespace cho workload tin cậy và không tin cậy khi yêu cầu bảo mật khác nhau.
- Kiểm soát image được phép dùng, registry được truy cập và thời gian tồn tại của credential.

Docker-in-Docker hoặc thao tác cần quyền đặc biệt có thể yêu cầu privileged mode tùy kiến trúc. Đây là ngoại lệ làm tăng phạm vi rủi ro; cần đánh giá kỹ runner nào được phép nhận job đó và không dùng chung với workload không tin cậy.

## 7. Workspace, volume và dữ liệu sau khi pod kết thúc

Workspace của job thường nằm trong filesystem của pod hoặc volume được Runner mount. Khi pod bị xóa, dữ liệu chỉ tồn tại trong lớp filesystem tạm hoặc `emptyDir` cũng mất theo pod.

Các cơ chế lưu dữ liệu cần được chọn theo mục đích:

| Cơ chế | Vòng đời và mục đích |
|---|---|
| Container writable layer | Dữ liệu tạm trong vòng đời container; mất khi container bị xóa. |
| `emptyDir` | Volume tạm tồn tại trong vòng đời pod; phù hợp chia sẻ dữ liệu giữa container trong cùng pod. |
| PersistentVolumeClaim (PVC) | Volume có thể tồn tại qua nhiều pod theo chính sách storage; cần quản lý quyền truy cập và vòng đời. |
| GitLab artifacts | Lưu đầu ra job để tải xuống hoặc chuyển cho job khác theo cấu hình artifact. |
| GitLab cache | Tái sử dụng dependency hoặc dữ liệu có thể tạo lại giữa các lần chạy. |
| Object storage hoặc registry | Lưu gói build, image và dữ liệu cần chia sẻ ngoài vòng đời pod. |

Không dựa vào thư mục làm việc của pod để truyền file giữa hai job. Hãy khai báo `artifacts` cho đầu ra bắt buộc, `cache` cho dữ liệu có thể tái tạo, hoặc dùng storage/registry phù hợp cho dữ liệu có vòng đời dài.

Ví dụ lưu kết quả build:

```yaml
build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Artifact được GitLab lưu theo cấu hình instance/project, không phụ thuộc việc pod build còn tồn tại. Cache có mục đích tăng tốc và không nên là bản sao duy nhất của dữ liệu cần thiết để phát hành.

## 8. Ví dụ pipeline chạy bằng Kubernetes executor

Ví dụ sau kết hợp runner tag, image, service, tài nguyên job và artifact:

```yaml
stages:
  - verify
  - build

integration_tests:
  stage: verify
  image: node:22-alpine
  tags:
    - kubernetes
  services:
    - name: postgres:16-alpine
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DATABASE_HOST: localhost
    KUBERNETES_CPU_REQUEST: "500m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "512Mi"
    KUBERNETES_MEMORY_LIMIT: "1Gi"
  script:
    - npm ci
    - npm run test:integration
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week

build_app:
  stage: build
  image: node:22-alpine
  tags:
    - kubernetes
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Ví dụ giả định:

- Runner được đăng ký với tag `kubernetes`, dùng Kubernetes executor và administrator cho phép các mức resource override trong job.
- Namespace có quota và node pool đủ năng lực cho build container, helper container và PostgreSQL service.
- Biến CI/CD `CI_TEST_DB_PASSWORD` đã được cấu hình an toàn.
- Script test tạo báo cáo trong thư mục `reports/`.
- Repository có `package-lock.json` và các script npm tương ứng.

Mỗi job tạo pod riêng. `integration_tests` có thêm service PostgreSQL; `build_app` tạo pod khác và nhận tài nguyên theo cấu hình riêng. Artifact là cơ chế lưu kết quả sau khi pod kết thúc.

## 9. Chọn requests/limits theo workload

Không nên đặt mọi job cùng một cấu hình tài nguyên. Hãy bắt đầu bằng đo lường và phân loại workload:

| Loại job | Đặc điểm | Cách chọn tài nguyên |
|---|---|---|
| Lint hoặc kiểm tra định dạng | CPU và memory thấp, thời gian ngắn. | Request vừa phải; limit đủ để xử lý repo lớn mà không chiếm quá nhiều node. |
| Unit test | Có thể tăng CPU khi chạy song song; memory phụ thuộc runtime và bộ test. | Đo đỉnh memory; đặt CPU request đủ để scheduler phân bổ năng lực. |
| Build/compile | Thường cần CPU và ephemeral storage cao hơn. | Kiểm tra thời gian CPU throttling, kích thước workspace và file trung gian. |
| Integration test | Cần thêm service containers như database hoặc broker. | Tính cả requests/limits của service containers vào tổng tài nguyên pod. |
| Security scan hoặc phân tích lớn | Có thể dùng memory cao và nhiều file tạm. | Theo dõi OOMKilled và ephemeral storage eviction; tách runner pool nếu cần. |

Một quy trình thực tế:

1. Chạy workload đại diện và ghi nhận CPU, memory, ephemeral storage của từng container.
2. Chọn requests đủ để scheduler đặt pod lên node phù hợp.
3. Đặt limits theo mức đỉnh hợp lý và ngân sách namespace.
4. Chạy nhiều job đồng thời để kiểm tra tổng requests và ảnh hưởng lên node pool.
5. Điều chỉnh theo log, metrics và trạng thái pod thay vì chỉ tăng limit khi gặp lỗi.

## 10. Điều tra lỗi pod và tài nguyên

Khi job pending hoặc thất bại, hãy kiểm tra trạng thái pod và sự kiện Kubernetes trước khi thay đổi script.

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Pod `Pending` | Thiếu CPU/memory theo requests, selector không khớp node, taint chưa có toleration, quota vượt giới hạn. | Xem pod events, node capacity, requests và quota namespace. |
| `ImagePullBackOff` hoặc `ErrImagePull` | Sai tên/tag image, registry không truy cập được, thiếu image pull secret. | Kiểm tra image, registry credentials và quyền kéo image. |
| Container `OOMKilled` | Memory vượt limit hoặc node chịu áp lực bộ nhớ. | Xem trạng thái container, memory metrics và đặt lại request/limit phù hợp. |
| Pod bị `Evicted` | Áp lực tài nguyên node hoặc vượt ephemeral storage. | Xem pod events, dung lượng node, log và workspace tạm. |
| Job chạy chậm bất thường | CPU bị throttling, node quá tải hoặc image pull lâu. | Xem CPU usage/throttling, node utilization và thời gian tải image. |
| Pod tạo thất bại với `Forbidden` | Runner manager thiếu quyền RBAC trong namespace. | Kiểm tra service account của manager và Role/RoleBinding. |
| Job không truy cập được Kubernetes API | Service account của job pod thiếu quyền hoặc token không được mount theo cấu hình. | Kiểm tra service account của pod, RBAC và chính sách automount token. |
| Job không tìm thấy service | Host, cổng, readiness hoặc cấu hình service sai. | Kiểm tra container service, log và kết nối trong network namespace của pod. |

Khi có quyền truy cập cluster, các lệnh thường dùng để điều tra gồm:

```bash
kubectl get pods -n ci-jobs
kubectl describe pod <job-pod> -n ci-jobs
kubectl get events -n ci-jobs --sort-by=.lastTimestamp
kubectl logs <job-pod> -n ci-jobs -c build
kubectl top pod <job-pod> -n ci-jobs --containers
```

Tên container thực tế có thể khác tùy cấu hình Runner và phiên bản. `kubectl describe pod` cùng Events thường giúp xác định lý do scheduler không đặt được pod hoặc lý do kubelet kết thúc container.

## 11. Những nhầm lẫn thường gặp

- **Nhầm Runner manager với job pod**: manager điều phối qua Kubernetes API; job pod mới chứa container chạy script.
- **Cho rằng một pipeline chỉ có một pod**: mỗi job thường có pod riêng, vì vậy job trong cùng pipeline có thể chạy ở node khác nhau.
- **Cho rằng request là giới hạn tối đa**: request phục vụ scheduling; limit mới đặt ngưỡng sử dụng tối đa cho tài nguyên tương ứng.
- **Cho rằng CPU limit gây lỗi giống memory limit**: CPU thường bị throttling; memory vượt limit có thể làm container bị OOMKilled.
- **Chỉ tính tài nguyên build container**: helper và service containers cũng tiêu thụ CPU, memory và storage.
- **Cho rằng dữ liệu workspace còn sau khi job kết thúc**: pod bị dọn dẹp; dùng artifacts, cache, PVC hoặc storage ngoài cho dữ liệu cần giữ.
- **Cho rằng pod là ranh giới bảo mật tuyệt đối**: các container vẫn chia sẻ kernel node; privileged mode và quyền service account cần được kiểm soát.
- **Dùng chung service account quyền cao cho mọi job**: cấp quyền tối thiểu và tách danh tính Runner manager khỏi job pod.

## 12. Ghi nhớ

Kubernetes executor tạo pod để chạy job và dùng Kubernetes scheduler để chọn node dựa trên requests cùng các ràng buộc scheduling. Pod thường chứa build, helper và các service containers; mỗi nhóm có thể cần mức tài nguyên khác nhau. CPU request ảnh hưởng đến scheduling, CPU limit có thể gây throttling; memory vượt limit có thể dẫn đến OOMKilled; ephemeral storage thiếu có thể khiến pod bị eviction. Cần tách quyền Runner manager khỏi service account của job, dùng artifact/cache hoặc storage phù hợp để giữ dữ liệu và coi pod là môi trường cô lập theo job với giới hạn bảo mật rõ ràng. Đo lường từng workload, cấu hình requests/limits hợp lý và kiểm tra pod events sẽ giúp pipeline chạy ổn định, tiết kiệm tài nguyên cluster.
