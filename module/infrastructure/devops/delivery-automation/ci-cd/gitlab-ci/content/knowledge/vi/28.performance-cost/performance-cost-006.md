# Phân bổ CPU, RAM và dung lượng cho từng loại job

Bài học thuộc chương **Hiệu năng và chi phí** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Mỗi job CI/CD tiêu thụ tài nguyên theo cách khác nhau. Job lint có thể hoàn thành nhanh với ít RAM; job compile hoặc build image cần CPU và dung lượng ghi tạm; integration test có thể cần nhiều RAM và service đi kèm; job deploy thường dùng ít CPU nhưng cần quyền truy cập mạng và tài nguyên môi trường. Nếu cấp cùng một cấu hình cho mọi job, Runner có thể lãng phí tài nguyên ở job nhẹ hoặc thiếu tài nguyên ở job nặng.

Phân bổ tài nguyên hiệu quả bắt đầu từ việc đo workload, xác định giới hạn của executor và nhóm job theo nhu cầu. Sau đó, cấu hình Runner hoặc Kubernetes requests/limits, điều chỉnh số job chạy đồng thời, quản lý artifact/cache và theo dõi chi phí thực tế.

Sau bài học, bạn có thể:

- Phân loại job theo nhu cầu CPU, RAM, dung lượng tạm và thời gian chạy.
- Đọc các chỉ số CPU, memory, disk và thời gian để tìm job gây nghẽn.
- Phân biệt tài nguyên được yêu cầu (request), giới hạn tối đa (limit) và năng lực thực tế của Runner.
- Cấu hình tài nguyên cho Kubernetes executor và hiểu giới hạn cấu hình của Docker/Shell executor.
- Chọn Runner tags theo lớp tài nguyên và mức độ tin cậy.
- Tính ảnh hưởng của parallel jobs, matrix và concurrency tới tổng tài nguyên.
- Giảm dung lượng workspace, artifact và cache mà không làm mất tính tái lập của build.
- Xây dựng quy trình đo, điều chỉnh và kiểm soát chi phí CI/CD.

## 1. Mỗi loại job có một hồ sơ tài nguyên khác nhau

Trước khi chọn CPU hoặc RAM, hãy hiểu job thực hiện công việc gì và tài nguyên nào là nút thắt.

| Loại job | Đặc điểm tải | Tài nguyên thường cần quan tâm |
|---|---|---|
| Lint, format, static checks | Chạy nhanh, đọc source và phân tích cú pháp | CPU vừa phải, RAM thấp đến vừa, workspace nhỏ. |
| Unit test | Chạy nhiều test process hoặc test runner | CPU theo mức song song, RAM theo số worker và fixture. |
| Compile/build ứng dụng | Biên dịch, bundle, tạo binary | CPU và RAM; disk tạm cho intermediate files. |
| Build container image | Đọc build context, tạo layer và nén image | CPU, RAM, disk/ephemeral storage và network. |
| Integration test | Chạy ứng dụng cùng database, broker hoặc service | RAM cho nhiều container, CPU và dung lượng log/data tạm. |
| End-to-end/browser test | Khởi chạy browser, driver và ứng dụng | RAM cao hơn unit test, CPU và disk cho browser/cache. |
| Security scan/SBOM | Phân tích source, dependency hoặc image | RAM và disk phụ thuộc kích thước repository, image và database scan. |
| Package/publish | Nén, ký, upload package hoặc image | CPU cho nén/ký, disk tạm và băng thông mạng. |
| Deploy/stop | Gọi API cluster/cloud, cập nhật workload | CPU/RAM thường thấp, nhưng cần network, credential và quyền đúng phạm vi. |

Đây là hồ sơ tương đối, không phải định mức cố định. Một dự án lớn có thể khiến lint hoặc security scan tiêu thụ nhiều RAM hơn build của dự án nhỏ. Hãy đo chính workload của dự án.

### CPU, RAM và dung lượng là ba giới hạn khác nhau

- **CPU** ảnh hưởng thời gian xử lý. Khi CPU bị giới hạn, job có thể chạy lâu hơn do throttling hoặc phải chờ CPU.
- **RAM** ảnh hưởng số tiến trình có thể chạy cùng lúc. Khi vượt giới hạn memory, container có thể bị OOMKilled hoặc tiến trình bị hệ điều hành kết thúc.
- **Dung lượng tạm (ephemeral storage)** chứa source checkout, build output, container writable layers, log và dữ liệu tạm. Khi hết disk, job có thể thất bại dù CPU và RAM còn dư.
- **Network** ảnh hưởng thời gian tải dependency, image và upload artifact. Nhiều job song song có thể gây nghẽn registry hoặc mirror.
- **Thời gian Runner bị chiếm dụng** ảnh hưởng khả năng nhận job mới và chi phí compute theo giờ.

Không giải quyết mọi lỗi chậm bằng cách tăng CPU. Nếu thời gian chủ yếu nằm ở tải dependency hoặc upload artifact, cần tối ưu network, cache và kích thước dữ liệu.

## 2. Đo trước khi cấp tài nguyên

Không nên chọn request/limit chỉ dựa trên cảm giác. Hãy lấy dữ liệu từ nhiều lần chạy đại diện:

1. Chọn các job tiêu biểu ở pipeline thường, pipeline lớn và merge request.
2. Ghi thời gian chạy, CPU sử dụng, memory peak, disk peak và kích thước artifact/cache.
3. Ghi số job song song, Runner/executor và image được sử dụng.
4. So sánh job thành công, job chậm và job bị OOM/disk full.
5. Dùng percentile như p50, p90 hoặc p95 để thấy cả tải phổ biến và tải cao, thay vì chỉ nhìn trung bình.

Ví dụ bảng đo:

| Job | Thời gian p50 | Thời gian p95 | CPU peak | RAM peak | Disk tạm peak |
|---|---:|---:|---:|---:|---:|
| lint | 35 giây | 55 giây | 0.4 core | 450 MiB | 0.8 GiB |
| unit_test | 2 phút | 4 phút | 1.6 core | 1.8 GiB | 1.2 GiB |
| build_app | 3 phút | 7 phút | 2.8 core | 3.2 GiB | 4.5 GiB |
| integration_test | 5 phút | 11 phút | 2.0 core | 5.5 GiB | 6 GiB |
| build_image | 4 phút | 9 phút | 3.5 core | 4.0 GiB | 8 GiB |

Các số trên chỉ là dữ liệu minh họa cho cách lập bảng, không phải định mức mặc định của GitLab. Một job có CPU peak thấp nhưng chạy lâu có thể đang chờ network, disk hoặc service; hãy xem log và metric trước khi tăng CPU.

### Đọc dấu hiệu nghẽn

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| CPU liên tục chạm limit và thời gian tăng | CPU throttling; kiểm tra parallelism và request/limit. |
| Memory peak gần limit hoặc job bị OOMKilled | Thiếu RAM, worker/process quá nhiều hoặc memory leak. |
| Disk còn rất ít, lỗi no space left | Workspace, image layers, cache hoặc artifact tạm quá lớn. |
| Job chờ lâu trước khi bắt đầu | Thiếu Runner slot, Runner offline hoặc tags không có Runner phù hợp. |
| CPU thấp nhưng job kéo dài | Dependency download, network, service readiness hoặc I/O. |
| Nhiều job bị chậm cùng lúc | Pool Runner hoặc node bị quá tải; kiểm tra tổng concurrency. |

Tách thời gian **pending** (chờ Runner) khỏi thời gian **running** (thực thi). Tăng CPU/RAM cho job không giải quyết được thời gian pending nếu nguyên nhân là thiếu Runner slot hoặc sai tags.

## 3. Phân biệt request, limit và tài nguyên khả dụng

Trong môi trường container, request và limit có ý nghĩa khác nhau:

- **Request** là lượng tài nguyên được khai báo để scheduler dùng khi xếp workload lên node. Với Kubernetes, CPU/memory request ảnh hưởng việc chọn node và tính toán khả năng cấp phát.
- **Limit** là ngưỡng tối đa container được phép sử dụng. CPU có thể bị throttle khi chạm limit; memory vượt limit thường khiến container bị OOMKilled.
- **Allocatable** là tài nguyên node có thể cấp cho workload sau khi dành phần cho hệ thống và daemon.

Request không phải mức sử dụng thực tế và limit không phải tài nguyên được bảo đảm luôn có sẵn. Nếu request quá thấp, node có thể bị overcommit; nếu limit quá thấp, job dễ bị throttle hoặc OOM. Nếu request quá cao, scheduler có thể không tìm được node dù workload thường sử dụng ít hơn.

Ví dụ node có 8 vCPU và 32 GiB RAM tổng cộng không có nghĩa toàn bộ 8 vCPU/32 GiB có thể cấp cho job. Kubernetes dành một phần cho hệ điều hành, kubelet, runtime và daemon; hãy lập kế hoạch theo allocatable.

### Tính tổng tải đồng thời

Nếu một pool có N job chạy đồng thời và mỗi job có request CPU/RAM như nhau:

\[
CPU_{requests,total}=N\times CPU_{request}
\]

\[
Memory_{requests,total}=N\times Memory_{request}
\]

Ví dụ 6 job cùng request 1.5 CPU và 2 GiB RAM cần tổng request 9 CPU và 12 GiB RAM. Nếu node pool chỉ còn allocatable 8 CPU, scheduler không thể đặt cả 6 job cùng lúc; một số job phải chờ hoặc pool cần mở rộng.

Với nhiều loại job:

\[
CPU_{total}=\sum_i N_i\times CPU_{request,i}
\]

\[
Memory_{total}=\sum_i N_i\times Memory_{request,i}
\]

Đây là phép tính lập kế hoạch cho tải đồng thời. Cần thêm headroom cho daemon, system pods, burst, cache và workload khác trong cluster. Không dùng tổng limit làm năng lực bảo đảm của node; scheduler chủ yếu dựa vào request.

## 4. Cấp tài nguyên theo loại job với Kubernetes executor

Khi GitLab Runner dùng Kubernetes executor, mỗi job được chạy trong pod. Runner có thể đặt requests/limits cho build container, helper container và service containers. Các giá trị mặc định và giới hạn cho phép được cấu hình trong config.toml của Runner.

Các CI/CD variables thường dùng để yêu cầu tài nguyên cho build container:

| Variable | Ý nghĩa |
|---|---|
| KUBERNETES_CPU_REQUEST | CPU request của build container. |
| KUBERNETES_CPU_LIMIT | CPU limit của build container. |
| KUBERNETES_MEMORY_REQUEST | Memory request của build container. |
| KUBERNETES_MEMORY_LIMIT | Memory limit của build container. |
| KUBERNETES_EPHEMERAL_STORAGE_REQUEST | Ephemeral storage request. |
| KUBERNETES_EPHEMERAL_STORAGE_LIMIT | Ephemeral storage limit. |

Trong Kubernetes, CPU có thể ghi theo số core hoặc millicore: 1 tương đương một CPU, 500m tương đương nửa CPU. Memory và ephemeral storage thường dùng đơn vị Mi/Gi (mebibyte/gibibyte); hãy thống nhất đơn vị khi so sánh request, limit và metric.

Các biến override chỉ có hiệu lực khi Runner được cấu hình cho phép ghi đè và giá trị nằm trong ngưỡng quản trị. Không phải mọi project đều có quyền tự chọn tài nguyên tùy ý.

Ví dụ cấu hình Runner trong config.toml (rút gọn):

~~~toml
[[runners]]
  name = "kubernetes-ci"
  executor = "kubernetes"

  [runners.kubernetes]
    namespace = "gitlab-runners"
    cpu_request = "500m"
    cpu_limit = "2"
    memory_request = "1Gi"
    memory_limit = "4Gi"
    ephemeral_storage_request = "2Gi"
    ephemeral_storage_limit = "8Gi"

    cpu_request_overwrite_max_allowed = "4"
    cpu_limit_overwrite_max_allowed = "8"
    memory_request_overwrite_max_allowed = "8Gi"
    memory_limit_overwrite_max_allowed = "16Gi"
    ephemeral_storage_request_overwrite_max_allowed = "20Gi"
    ephemeral_storage_limit_overwrite_max_allowed = "30Gi"
~~~

Đây là ví dụ minh họa; các trường cần được kiểm tra theo phiên bản GitLab Runner và cấu hình executor đang dùng. Giá trị *_overwrite_max_allowed đặt ngưỡng tối đa mà job có thể yêu cầu ghi đè. Không đặt ngưỡng lớn hơn năng lực cluster hoặc quota namespace.

Job có thể yêu cầu profile phù hợp:

~~~yaml
lint:
  stage: test
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "250m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "512Mi"
    KUBERNETES_MEMORY_LIMIT: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "2Gi"
  script:
    - npm run lint

build:
  stage: build
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "2"
    KUBERNETES_CPU_LIMIT: "4"
    KUBERNETES_MEMORY_REQUEST: "3Gi"
    KUBERNETES_MEMORY_LIMIT: "6Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "5Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "10Gi"
  script:
    - npm ci
    - npm run build
~~~

Ví dụ yêu cầu build container lớn hơn lint. Runner phải cho phép override tới các mức đó, và cluster phải có đủ allocatable/quota. Nếu Runner không bật overwrite, biến có thể không thay đổi requests/limits thực tế của pod.

### Tài nguyên của helper và service container

Một job Kubernetes có thể gồm build container, helper container và service containers. Helper thường xử lý clone source, cache và artifact; service có thể là database, Redis hoặc broker. Vì vậy, chỉ tăng memory của build container không chắc giải quyết được pod bị OOM nếu helper hoặc service mới là container vượt ngưỡng.

Khi job có nhiều service:

- Ước tính tổng request/limit của tất cả container trong pod.
- Cấu hình service resource requests/limits nếu Runner hỗ trợ và cho phép override.
- Giới hạn số service chạy cùng lúc.
- Dọn dữ liệu test và log không cần thiết.
- Kiểm tra pod events để biết container nào bị OOMKilled hoặc ephemeral storage vượt ngưỡng.

## 5. Docker executor: cấu hình tài nguyên ở Runner

Với Docker executor, các giới hạn CPU/RAM của job container thường được quản lý trong cấu hình Runner, ví dụ:

~~~toml
[[runners]]
  name = "docker-medium"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    cpus = "2"
    memory = "4g"
    memory_swap = "4g"
    memory_reservation = "2g"
~~~

Các trường Docker executor áp dụng theo cấu hình Runner/runner instance, không phải một cơ chế CI YAML phổ quát để mỗi job tự đặt CPU và memory limit tùy ý. Nếu cần lớp tài nguyên khác nhau, có thể đăng ký các Runner riêng với cấu hình khác nhau rồi chọn bằng tags:

~~~yaml
lint:
  tags:
    - docker-small
  script:
    - ./ci/lint.sh

integration_test:
  tags:
    - docker-large
  script:
    - ./ci/integration-test.sh
~~~

Tag chỉ định tuyến job tới Runner có tag tương ứng. Nó không tự áp đặt quota; quản trị viên phải cấu hình tài nguyên thực tế trên từng Runner và kiểm soát ai có thể sử dụng Runner đó.

### Shell executor

Shell executor chạy job trực tiếp trên máy Runner. Không có lớp container riêng tự động giới hạn CPU/RAM cho từng job. Các job có thể cạnh tranh CPU, memory, disk và process trên cùng host.

Nếu dùng Shell executor:

- Ưu tiên host chuyên dụng cho workload CI.
- Dùng OS-level controls như cgroups/systemd hoặc cơ chế tương đương để giới hạn workload.
- Tách Runner theo mức độ tin cậy và nhu cầu tài nguyên.
- Tránh chạy mã từ fork không tin cậy trên host có credential hoặc dữ liệu nhạy cảm.
- Theo dõi disk, process, file descriptor và memory trên host.

## 6. Chọn Runner tags theo resource class

Một cách đơn giản để phân bổ workload là định nghĩa một số lớp Runner:

| Tag | Nhóm job | Cấu hình gợi ý |
|---|---|---|
| ci-small | Lint, format, metadata checks | Ít CPU/RAM, thời gian ngắn. |
| ci-medium | Unit test, package nhỏ | CPU/RAM vừa, workspace tiêu chuẩn. |
| ci-large | Compile lớn, browser test, build image | CPU/RAM cao, ephemeral storage lớn. |
| ci-deploy | Deploy/stop và gọi API | Tài nguyên thấp, network/credential được kiểm soát. |

Ví dụ:

~~~yaml
stages:
  - validate
  - test
  - build
  - deploy

lint:
  stage: validate
  tags: [ci-small]
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  tags: [ci-medium]
  script:
    - ./ci/unit-test.sh

build_image:
  stage: build
  tags: [ci-large]
  script:
    - ./ci/build-image.sh

deploy_staging:
  stage: deploy
  tags: [ci-deploy]
  script:
    - ./ci/deploy-staging.sh
~~~

Thiết kế tag theo cả tài nguyên và mức độ tin cậy. Runner có quyền deploy không nên là Runner mặc định cho mọi job. Runner privileged hoặc Runner truy cập production cần được bảo vệ và chỉ nhận job từ ref/job được phép.

Nếu một job có nhiều tags, Runner phải thỏa mãn các tag cần thiết theo quy tắc matching của GitLab. Hãy giữ naming rõ ràng, tránh tạo quá nhiều tag trùng ý nghĩa khiến job khó được định tuyến.

## 7. Concurrency và parallel jobs làm tăng tổng tài nguyên

Tài nguyên một job sử dụng không phải toàn bộ chi phí pipeline. Khi parallel, parallel:matrix hoặc nhiều pipeline cùng chạy, số job đồng thời có thể tăng nhanh.

Ví dụ:

~~~yaml
test_matrix:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres", "mysql", "redis"]
  script:
    - ./ci/test.sh
~~~

Ma trận trên tạo 6 job. Nếu mỗi job request 1 CPU và 2 GiB RAM, tổng request cực đại của nhóm này là 6 CPU và 12 GiB RAM khi tất cả chạy đồng thời. Cần cộng thêm job build, service containers, các pipeline khác và workload hệ thống.

### Giới hạn số job đồng thời

Các lớp giới hạn có thể gồm:

- concurrent trong cấu hình GitLab Runner: giới hạn tổng số job mà tiến trình Runner xử lý đồng thời.
- limit theo runner: giới hạn job đồng thời cho một runner configuration.
- Kubernetes node capacity và namespace ResourceQuota: giới hạn workload thực tế.
- Autoscaling: thêm/bớt Runner hoặc node theo hàng đợi và tải.
- parallel/parallel:matrix: số job mà cấu hình pipeline tạo ra.

Tăng concurrent không tạo thêm CPU hoặc RAM. Nếu số job tăng vượt khả năng pool, job có thể chậm do tranh chấp tài nguyên hoặc pod pending vì scheduler không tìm được node phù hợp.

### Tránh chạy trùng pipeline

Pipeline branch và merge request có thể cùng chạy cho một commit nếu workflow chưa được thiết kế để tránh trùng lặp. Dùng workflow:rules để chỉ tạo nguồn pipeline cần thiết. Với job có thể bỏ qua khi có commit mới, cân nhắc interruptible: true kết hợp auto-cancel redundant pipelines theo chính sách dự án.

resource_group tuần tự hóa các job cùng tác động đến một tài nguyên logic, ví dụ deploy vào staging. Nó không phải giới hạn CPU/RAM chung và không thay thế Runner concurrency hoặc quota.

## 8. Dung lượng workspace, artifact và cache

Dung lượng CI/CD gồm nhiều vùng khác nhau:

1. **Workspace**: source checkout, file build, test output và dữ liệu tạm.
2. **Container writable layer**: file phát sinh trong job container.
3. **Ephemeral storage**: workspace, log, emptyDir và container layers trên node Kubernetes.
4. **Cache**: dependency hoặc dữ liệu dùng lại giữa các job/pipeline.
5. **Artifacts**: đầu ra cần chuyển hoặc lưu giữ sau job.
6. **Registry/package storage**: container images, package versions và layer.

Không nhầm artifacts:expire_in với giới hạn disk của Runner. Artifact có thể được lưu ở object storage hoặc storage của GitLab, còn job vẫn cần disk tạm để tạo và đóng gói artifact.

### Giảm kích thước checkout

Nếu dự án có lịch sử Git lớn và job không cần toàn bộ commit history, có thể dùng shallow clone:

~~~yaml
variables:
  GIT_DEPTH: "20"
~~~

Chỉ giảm depth khi các script không cần lịch sử sâu, tag cũ hoặc lệnh như git describe dựa trên commit xa. Một số công cụ versioning và release cần đủ history; kiểm tra trước khi áp dụng.

### Chỉ upload file cần thiết

~~~yaml
build:
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    exclude:
      - dist/**/*.map
      - dist/**/*.tmp
    expire_in: 7 days
~~~

Không upload toàn bộ workspace nếu chỉ cần dist/. Loại file tạm, debug dump, dependency directory hoặc dữ liệu nhạy cảm khỏi artifact. Giữ source map nếu quy trình debug/release cần chúng; quyết định dựa trên nhu cầu thực tế.

### Dùng cache có mục đích

~~~yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
~~~

Cache dependency có thể giảm thời gian tải lại package. Chọn cache key theo lockfile để khi dependency thay đổi, cache được tách phù hợp. Không cache node_modules một cách mặc định nếu môi trường hoặc phiên bản runtime không tương thích; cache package manager store thường dễ tái sử dụng hơn.

Với nhiều job cùng dùng cache, có thể chỉ định một job cập nhật cache bằng policy pull-push, các job còn lại chỉ tải cache bằng pull. Điều này giảm nhiều job đồng thời upload cùng một cache archive.

### Ước tính dung lượng artifact

Nếu mỗi pipeline tạo A GiB artifact, có P pipeline mỗi ngày và retention R ngày, dung lượng lưu trữ thô gần đúng:

\[
Storage \approx A\times P\times R
\]

Ví dụ 0.8 GiB/pipeline, 25 pipeline/ngày và 14 ngày retention cần khoảng 280 GiB trước khi tính compression, deduplication và overhead của storage. Đây là phép ước tính ngân sách, không phải dự báo chính xác hóa đơn.

Rà soát expire_in, số phiên bản package giữ lại, image tags cũ và registry cleanup policy. Không xóa artifact cần cho release/audit hoặc rollback trước khi hết thời hạn lưu giữ đã thống nhất.

## 9. Tối ưu thời gian mà không tăng tài nguyên vô ích

Một job có thể chạy nhanh hơn bằng cách giảm công việc hoặc tránh chờ đợi, thay vì tăng CPU/RAM.

| Vấn đề | Hướng tối ưu |
|---|---|
| Tải dependency lặp lại | Dùng cache package manager, mirror nội bộ và lockfile ổn định. |
| Job build làm lại ở nhiều stage | Chia artifact rõ ràng và dùng needs:artifacts để chuyển đầu ra. |
| Pipeline chờ cả stage dài dù job đã sẵn sàng | Dùng needs cho dependency thực sự để cho phép chạy sớm. |
| Nhiều job kiểm thử cùng một dữ liệu | Dùng fixture tối ưu hoặc service riêng; tránh tải lại dataset lớn. |
| Build context container quá lớn | Dùng .dockerignore, chỉ COPY file cần thiết và tối ưu layer. |
| Image lớn | Chọn base image phù hợp, loại build tool khỏi runtime image và dọn package cache. |
| Nhiều pipeline trùng | Thiết kế workflow rules và auto-cancel theo chính sách. |
| Upload artifact chậm | Chỉ lưu đầu ra cần thiết, nén phù hợp và chọn storage/network gần Runner. |
| Runner pending | Điều chỉnh capacity/autoscaling hoặc định tuyến tags, không tăng limit của job. |

### Dùng needs để giảm thời gian chờ

~~~yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths: [dist/]

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
  script:
    - ./ci/package.sh dist/
~~~

needs cho phép job package chạy khi các dependency được khai báo đã hoàn thành, không cần chờ tất cả job ở stage test khác. Tuy nhiên, không bỏ dependency kiểm thử bắt buộc chỉ để rút ngắn pipeline.

## 10. Ước tính chi phí compute

Chi phí CI/CD phụ thuộc mô hình tính phí của hạ tầng: vCPU-hour, memory-hour, node-hour, storage, network egress hoặc phí phút CI của nền tảng. Một cách ước tính nội bộ là tính tài nguyên được cấp nhân với thời gian sử dụng:

\[
CPU\ hours=\sum_j CPU_{allocated,j}\times RuntimeHours_j
\]

\[
Memory\ GiB\ hours=\sum_j Memory_{allocated,j}\times RuntimeHours_j
\]

Ví dụ một job được cấp 2 vCPU, 4 GiB RAM và chạy 10 phút:

- CPU consumption theo allocation: 2 × 10/60 = 0.333 vCPU-hour.
- Memory allocation: 4 × 10/60 = 0.667 GiB-hour.

Đây là số liệu quy đổi để phân tích, không nhất thiết là cách nhà cung cấp tính hóa đơn. Nếu dùng Kubernetes autoscaling, node có thể được tính theo thời gian tồn tại của node thay vì tổng request của từng pod. Nếu Runner chạy trên máy cố định, chi phí có thể tồn tại cả khi không có job.

### Phân bổ chi phí theo nhóm

Gắn metadata dễ truy vết cho từng job/pipeline:

- Project ID/path.
- Runner hoặc runner class.
- Job name và stage.
- Pipeline source.
- Commit/ref.
- Duration và trạng thái.
- CPU/memory request, peak và disk usage nếu hệ thống metric cung cấp.
- Artifact/cache bytes.

Tổng hợp theo project, nhóm job hoặc team để tìm nơi tiêu thụ compute và storage nhiều nhất. Không phân bổ chi phí chỉ theo số job: một job build image 15 phút có thể tốn tài nguyên hơn nhiều job lint vài giây.

## 11. Ví dụ phân bổ tài nguyên theo job class

Ví dụ dưới đây dùng Kubernetes executor có overwrite được bật. Giá trị chỉ là điểm bắt đầu minh họa; cần điều chỉnh sau khi đo và kiểm tra quota.

~~~yaml
stages:
  - validate
  - test
  - build
  - publish

lint:
  stage: validate
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "250m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "512Mi"
    KUBERNETES_MEMORY_LIMIT: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "1Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "2Gi"
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "1"
    KUBERNETES_CPU_LIMIT: "2"
    KUBERNETES_MEMORY_REQUEST: "2Gi"
    KUBERNETES_MEMORY_LIMIT: "3Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "2Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "4Gi"
  script:
    - ./ci/unit-test.sh

build:
  stage: build
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "2"
    KUBERNETES_CPU_LIMIT: "4"
    KUBERNETES_MEMORY_REQUEST: "4Gi"
    KUBERNETES_MEMORY_LIMIT: "6Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "5Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "10Gi"
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

publish:
  stage: publish
  tags: [kubernetes-ci]
  variables:
    KUBERNETES_CPU_REQUEST: "500m"
    KUBERNETES_CPU_LIMIT: "1"
    KUBERNETES_MEMORY_REQUEST: "1Gi"
    KUBERNETES_MEMORY_LIMIT: "2Gi"
    KUBERNETES_EPHEMERAL_STORAGE_REQUEST: "2Gi"
    KUBERNETES_EPHEMERAL_STORAGE_LIMIT: "4Gi"
  needs:
    - job: build
      artifacts: true
  script:
    - ./ci/publish.sh dist/
~~~

Trong ví dụ, build có request cao hơn lint và publish vì cần compile và tạo output. Publish vẫn cần disk để nhận artifact và đóng gói/upload. Tất cả job dùng cùng Runner tag; Runner phải hỗ trợ resource overrides và giới hạn cho phép đủ cao. Trong tổ chức cần tách mức tin cậy, có thể route publish sang Runner protected riêng.

## 12. Quy trình sizing và điều chỉnh

Khi đưa phân bổ tài nguyên vào vận hành:

1. **Lập danh sách job:** phân nhóm lint, test, build, scan, package, deploy.
2. **Đo baseline:** thu thập duration, CPU, memory peak, disk peak và kích thước artifact/cache.
3. **Xác định executor:** Docker, Kubernetes hoặc Shell; hiểu tài nguyên được cấu hình ở Runner hay job.
4. **Đặt request:** phản ánh nhu cầu thường gặp và hỗ trợ scheduler xếp workload.
5. **Đặt limit:** bảo vệ node/host khỏi một job chiếm toàn bộ tài nguyên, nhưng đủ cao cho burst hợp lý.
6. **Đặt concurrency:** tính tổng request của các job đồng thời và capacity của Runner/node pool.
7. **Tách resource class:** định tuyến job nhỏ, vừa, lớn và deploy vào Runner phù hợp.
8. **Quản lý dung lượng:** giảm checkout/build context, chọn artifact paths, retention và cache key.
9. **Chạy thử:** so sánh p50/p95, pending time, OOM, throttling và disk pressure.
10. **Điều chỉnh có kiểm soát:** thay đổi từng nhóm job, theo dõi tác động và giữ khả năng rollback cấu hình.
11. **Theo dõi chi phí:** tổng hợp compute/storage/network theo project và loại job.

Không tăng đồng thời CPU, RAM và concurrency nếu chưa biết nút thắt. Thay đổi từng biến giúp xác định nguyên nhân và tránh tăng chi phí mà không cải thiện thời gian.

## 13. Tự kiểm tra

**Tình huống 1:** Job build thường chạy 6 phút nhưng gần đây kéo dài 12 phút. CPU sử dụng thấp, network download dependency cao. Có nên tăng CPU limit trước không?

Đáp án: chưa. Dữ liệu cho thấy job có thể đang chờ tải dependency. Kiểm tra registry/mirror, cache package manager và network trước khi tăng CPU.

**Tình huống 2:** Kubernetes pod của job bị OOMKilled dù CPU còn thấp. Cần điều chỉnh tài nguyên nào?

Đáp án: kiểm tra memory peak và container bị OOM. Có thể tăng memory request/limit trong ngưỡng Runner cho phép, giảm số worker hoặc giảm dữ liệu được giữ trong RAM. CPU không giải quyết lỗi thiếu memory.

**Tình huống 3:** Runner có 8 CPU allocatable. Pipeline tạo 8 job, mỗi job request 2 CPU. Điều gì xảy ra?

Đáp án: tổng request là 16 CPU, vượt capacity 8 CPU. Kubernetes chỉ có thể schedule một phần job; phần còn lại pending cho tới khi có tài nguyên hoặc workload kết thúc.

**Tình huống 4:** Một nhóm tăng Runner concurrent từ 4 lên 12 nhưng node pool không thay đổi. Vì sao pipeline có thể chậm hơn?

Đáp án: nhiều job tranh chấp CPU, memory và disk; pod có thể pending hoặc bị throttle/OOM. Tăng concurrency không tạo thêm năng lực compute.

**Tình huống 5:** Job deploy cần ít CPU nhưng thường thất bại vì không đủ disk. Những nơi nào cần kiểm tra?

Đáp án: artifact tải về, workspace checkout, container writable layer, cache, log và ephemeral storage trên node. Cần giảm file tải/giữ lại hoặc tăng ephemeral storage phù hợp.

**Tình huống 6:** Nhiều job dùng chung cache và cùng upload cache archive ở cuối job. Cách giảm tải phù hợp là gì?

Đáp án: chọn một job cập nhật cache với policy pull-push; các job còn lại chỉ đọc bằng pull. Dùng cache key dựa trên lockfile và không lưu secret trong cache.

Phân bổ CPU, RAM và dung lượng theo loại job giúp Runner sử dụng tài nguyên đúng với workload, giảm job pending, OOM và disk pressure. Đo thực tế, cấu hình đúng theo executor, tính tổng concurrency và quản lý artifact/cache là các bước cần đi cùng nhau để cải thiện hiệu năng mà vẫn kiểm soát chi phí.

## Tài liệu tham khảo

- [GitLab Runner: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Runner: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab CI/CD: Parallel jobs](https://docs.gitlab.com/ci/jobs/job_control/#parallelize-large-jobs)
- [GitLab CI/CD: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [Kubernetes: Resource management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes: Resource quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
