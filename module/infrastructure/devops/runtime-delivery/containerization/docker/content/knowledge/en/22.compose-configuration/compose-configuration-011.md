# Khả năng hỗ trợ thuộc tính phụ thuộc vào nền tảng thực thi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một file `compose.yaml` đúng **Compose Specification** vẫn có thể bị cảnh báo, bị từ chối hoặc không tạo được hành vi mong muốn trên một nền tảng thực thi cụ thể.
- Phân biệt **chuẩn mô tả**, **phiên bản Docker Compose CLI**, **Docker Engine/daemon**, **hệ điều hành và kiến trúc CPU**, **driver/plugin**, và **backend triển khai** như local Docker Engine hoặc Docker Swarm.
- Nhận biết các nhóm thuộc tính dễ khác nhau theo môi trường: `build`, `deploy`, `develop`/Compose Watch, `platform`, `gpus`, `devices`, `network_mode`, `volumes`, `secrets`, `configs`, `sysctls` và resource limits.
- Giải thích vì sao `version: "3.8"` trong Compose file hiện đại **không khóa bộ tính năng** và không bảo đảm runtime hỗ trợ những thuộc tính mà file mô tả.
- Sử dụng `docker compose version`, `docker version`, `docker info`, `docker context show`, `docker compose config` và `docker inspect` để đánh giá cấu hình **trên đúng môi trường đích**.
- Thiết kế cấu hình chung tối thiểu, override theo nền tảng, `profiles` và kiểm tra khác biệt trước khi triển khai.
- Thực hành kiểm tra một Compose project Linux-container an toàn, đối chiếu cấu hình được chấp nhận với trạng thái runtime thật, và thử một thuộc tính chỉ hỗ trợ khi có tài nguyên cụ thể.
- Phân biệt lỗi **parse/schema**, lỗi **không hỗ trợ thuộc tính**, lỗi **thiếu capability ở daemon/host** và lỗi **ứng dụng chạy nhưng cấu hình không có hiệu lực**.

## 1. Câu hỏi cốt lõi: YAML hợp lệ có nghĩa chạy được mọi nơi?

Một file Compose có thể chứa:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    deploy:
      replicas: 4
      placement:
        constraints:
          - node.labels.zone == west
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

Xét cú pháp, đây là các thuộc tính được mô tả trong hệ sinh thái Compose/Deploy. Nhưng file **không chứng minh** rằng máy người học có:

- Một cluster có các node và label `zone=west` để áp dụng placement.
- Bốn replica có thể được phân lịch như mong muốn.
- NVIDIA GPU được daemon nhận diện, driver/runtime được cấu hình và quota phần cứng cho mỗi instance.
- Backend triển khai hỗ trợ toàn bộ thuộc tính `deploy` với cùng ngữ nghĩa.

Trên một Docker Engine local thông thường, khái niệm **placement constraint theo node của cluster** không giống scheduler của Swarm. Dù một số tùy chọn `deploy.resources` có thể được Docker Compose hiện đại ánh xạ thành giới hạn runtime, không được suy ra toàn bộ `deploy` đều có hiệu lực.

**Kết luận đầu tiên:** Compose file là **mô hình mong muốn**; mức độ thực thi phải được xác nhận ở **implementation và platform thực tế**.

~~~mermaid
flowchart TD
    A["Compose Specification<br/>cú pháp/ngữ nghĩa mong muốn"] --> B["Compose CLI / implementation<br/>phiên bản và tính năng"]
    B --> C["Backend triển khai<br/>local Engine / Swarm / nền tảng khác"]
    C --> D["Host OS / kernel / kiến trúc / hardware"]
    D --> E["Driver / network / storage / runtime"]
    E --> F["Container thực chạy<br/>hành vi và metadata"]
    F --> G["Ứng dụng có thực sự đáp ứng yêu cầu?"]
~~~

Hình minh họa **các tầng cần kiểm chứng**, không ám chỉ mỗi tầng luôn là một tiến trình độc lập. Điểm quan trọng: parse đúng ở tầng trên **không tự bảo đảm** hành vi ở tầng dưới.

## 2. Compose Specification không phải cam kết hỗ trợ 100%

**Compose Specification** mô tả cú pháp và hành vi của mô hình ứng dụng nhiều container, bao gồm các yếu tố local runtime, Linux/Windows-specific settings và thông tin phục vụ việc deploy trên cluster.

Theo phần **Status of this document** của Compose Specification, không implementation nào được kỳ vọng phải hỗ trợ mọi thuộc tính; một số chỉ có thể xác nhận tại runtime. Chuẩn cũng mô tả các hướng xử lý thuộc tính không được hỗ trợ:

| Chế độ implementation theo tinh thần Specification | Khi gặp thuộc tính không hỗ trợ |
| --- | --- |
| **Default** | Cảnh báo rồi bỏ qua thuộc tính, nếu implementation dùng chế độ này. |
| **Strict** | Cảnh báo và từ chối file. |
| **Loose** | Có thể bỏ qua cả thuộc tính không hỗ trợ và thuộc tính chưa biết. |

Đây là **mô tả các chế độ tương thích của implementation**, không phải cam kết rằng mọi phiên bản của lệnh `docker compose` đều có cờ CLI tương ứng để chọn từng chế độ.

### Ba câu hỏi khác nhau

1. **Thuộc tính có được Specification mô tả không?** Ví dụ `deploy.resources` được mô tả trong Compose Deploy Specification.
2. **Compose CLI/implementation có hiểu thuộc tính đó không?** Nếu không, có thể báo lỗi, cảnh báo hoặc bỏ qua tùy implementation.
3. **Platform thực tế có thể thực hiện yêu cầu đó không?** Ví dụ không thể cấp NVIDIA GPU khi host không có GPU hoặc runtime/driver chưa được cấu hình.

Một câu trả lời “có” ở bước 1 không kéo theo hai bước sau.

**Nguồn chính thức:** [Compose Specification — Status](https://compose-spec.github.io/compose-spec/01-status.html).

## 3. Năm lớp thường quyết định một thuộc tính có hiệu lực

| Lớp | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| **Định nghĩa trong chuẩn** | `build.platforms`, `deploy.placement`, `depends_on`. | Compose Specification và trang reference tương ứng. |
| **CLI/implementation** | Docker Compose plugin mới/cũ, hỗ trợ `develop`, `include` hoặc `gpus`. | `docker compose version`, tài liệu phiên bản, `docker compose config`. |
| **Docker daemon/backend** | Docker Engine local, remote context, Swarm manager, rootless Engine. | `docker context show`, `docker version`, `docker info`. |
| **Kernel/OS/hardware** | Linux cgroups, Windows isolation, ARM64, NVIDIA GPU, mount behavior. | OS/Arch trong `docker info`, capability thực tế trên máy đích. |
| **Driver và môi trường** | Volume plugin, network driver, BuildKit/Buildx, runtime GPU, host filesystem. | `docker inspect`, lệnh của plugin/driver và runtime test. |

### Ví dụ: cùng YAML, kết quả khác nhau

~~~yaml
services:
  app:
    image: example/app:1.0
    shm_size: "256m"
~~~

Với Linux containers hỗ trợ tmpfs `/dev/shm`, `shm_size` có thể thay đổi dung lượng mount. Nhưng nếu bạn chuyển sang Windows containers hoặc môi trường không có cùng cơ chế IPC/kernel, không được mặc định hành vi tương đương.

**Bài học:** Phải ghi lại bộ thông tin môi trường đi kèm với một kết quả kiểm thử. Chỉ lưu `compose.yaml` là chưa đủ để tái tạo đầy đủ hành vi trên nền tảng khác.

## 4. `version` trong Compose file hiện đại không khóa tính năng

Trong các tài liệu cũ, có thể gặp:

~~~yaml
version: "3.8"
services:
  web:
    image: nginx:alpine
~~~

Với Docker Compose hiện đại theo Compose Specification, trường top-level `version` được giữ để tương thích ngược nhưng **đã lỗi thời (obsolete)**, thường chỉ có tính thông tin và có thể tạo cảnh báo. Docker Compose hiện đại dùng schema mới nhất mà implementation hỗ trợ để phân tích file, **không chọn bộ feature chính xác dựa trên số `3.8`**.

Cấu hình khuyến nghị:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

**Không làm:** Thêm `version: "3.9"` với mục đích “bật” một thuộc tính mới, hoặc đổi về `"2.4"` để ép tính năng Swarm/runtime hoạt động. Muốn biết thuộc tính được hỗ trợ hay không, kiểm tra **Compose CLI version + backend/platform**.

Nguồn: [Docker Docs — Version and name](https://docs.docker.com/reference/compose-file/version-and-name/).

## 5. `docker compose` không đồng nghĩa `docker stack deploy`

Hai workflow có thể nhận tài liệu có dáng dấp Compose, nhưng **không cùng implementation và không có cùng tập thuộc tính**:

| Workflow | Đối tượng chính | Lưu ý |
| --- | --- | --- |
| `docker compose up` | Compose project trên Docker Engine được chọn. | Tạo và quản lý container, network, volume theo Compose CLI. |
| `docker compose build` | Build image theo Compose Build Specification khi có hỗ trợ. | Cần build backend/BuildKit/Buildx; không phải chức năng scheduler của Swarm. |
| `docker stack deploy` | Triển khai stack lên Docker Swarm. | Dùng khả năng Swarm và định dạng Compose legacy/subset; không triển khai mọi thuộc tính Compose hiện đại. |
| Công cụ chuyển Compose sang nền tảng khác | Implementation/chuyển đổi riêng. | Cần tài liệu feature matrix, không được giả định parity với Docker Compose. |

Ví dụ dùng `docker stack deploy -c compose.yaml stackname` **không có nghĩa** Swarm sẽ build image từ `services.web.build`. Trong quy trình Swarm thông thường, image cần được build/push trước tới registry mà các node truy cập được.

**Đặc biệt:** Một số thuộc tính phục vụ development như `develop.watch` không phải tính năng Swarm stack; ngược lại `deploy.placement.constraints` nhắm tới môi trường có scheduler theo node. Không thể lấy hiệu quả của hai nhóm này ở local Docker Engine làm bằng chứng cho môi trường còn lại.

## 6. `build`: hỗ trợ build là một khả năng có điều kiện

Compose Build Specification là phần **tùy chọn** của Compose Specification. Một platform có thể chấp nhận mô hình dịch vụ nhưng không thực hiện các bước build image.

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: registry.example.org/team/api:1.2.0
~~~

Trên Docker Compose local với build backend phù hợp, `docker compose build api` hoặc `docker compose up --build` có thể build image từ thư mục project. Trên một hệ thống chỉ pull/deploy image, phải cung cấp artifact image từ pipeline build trước đó.

### Chuỗi build–push–deploy bền vững

~~~text
Source code + Dockerfile
  -> CI build + test
  -> push image tới registry
  -> kiểm tra digest / SBOM / provenance theo chính sách
  -> môi trường đích pull image bằng tag/digest đã được phê duyệt
  -> deploy và healthcheck
~~~

Tách build khỏi deploy giúp môi trường production không cần source code, build secrets hoặc quyền truy cập toolchain.

### Không suy luận image đã được tạo

`docker compose config` phân tích phần `build` nhưng không chứng minh có Dockerfile hợp lệ, mạng pull base image, buildx hỗ trợ hay artifact đã được build thành công. Phải chạy **build trong môi trường kiểm thử phù hợp** và xác nhận image kết quả.

## 7. `build.platforms` và `services.platform` không giống nhau

~~~yaml
services:
  api:
    platform: linux/amd64
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
~~~

**Hai ý nghĩa khác nhau:**

- `services.api.platform`: yêu cầu platform của image/container mà service sẽ sử dụng khi chạy, ví dụ `linux/amd64`.
- `services.api.build.platforms`: danh sách platform **muốn build**. Nó có thể đòi một builder và image store hỗ trợ multi-platform image.

Compose Build Specification có những trường hợp báo lỗi như:

- Danh sách platform chứa platform không được hỗ trợ.
- Yêu cầu multi-platform build nhưng implementation/image store không xử lý được đầu ra.
- `build.platforms` được khai báo nhưng không chứa `services.platform` đã chọn cho runtime.

Trên host ARM64, chỉ định `linux/amd64` không tự bảo đảm có thể chạy binary AMD64; cần emulation hoặc cơ chế runtime tương ứng. Ngược lại, image multi-platform chỉ hữu ích nếu registry/image index thực sự chứa manifest của platform đích.

~~~bash
docker info --format 'OS={{.OSType}} Architecture={{.Architecture}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

Các lệnh này là **quan sát khả năng**, không tự chứng minh mọi Dockerfile cross-compile đúng. Kiểm tra image manifest bằng `docker buildx imagetools inspect IMAGE:TAG` nếu image đã push, và chạy thử trên platform mục tiêu khi được phép.

## 8. `deploy` là phần tùy chọn của Specification

Compose Deploy Specification mô tả các khả năng như:

- `deploy.mode` / `replicas`.
- `deploy.endpoint_mode`, ví dụ VIP hoặc DNS round-robin.
- `deploy.placement.constraints` và `preferences`.
- `deploy.update_config` / `rollback_config`.
- `deploy.resources.limits` / `reservations`.
- Device reservations như GPU.

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.2.0
    deploy:
      mode: replicated
      replicas: 3
      placement:
        constraints:
          - node.labels.role == app
      update_config:
        parallelism: 1
        order: start-first
~~~

**Không coi đoạn YAML là cam kết local Docker Compose sẽ có scheduler theo node, VIP hoặc rolling update giống Swarm.** Các thuộc tính deploy có ngữ nghĩa khi platform hỗ trợ; việc chúng được chấp nhận trong parse không chứng minh platform có đầy đủ cơ chế đó.

### Một sắc thái quan trọng: không được nói “toàn bộ deploy đều bị bỏ qua”

Docker Compose hiện đại có thể thực thi **một số** ràng buộc/tùy chọn của `deploy` trên local Engine, chẳng hạn những phần được ánh xạ sang runtime limits hoặc GPU reservations trong môi trường hỗ trợ.

Do đó hai nhận định tuyệt đối đều sai:

- “Có `deploy` thì Docker Compose local chắc chắn thực thi toàn bộ”.
- “`deploy` luôn bị Docker Compose local bỏ qua”.

**Đúng hơn:** Đọc reference, xác minh implementation/version, rồi quan sát từng thuộc tính trong container/host hoặc hệ thống điều phối thực.

Nguồn: [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/).

## 9. `deploy.resources`: yêu cầu limit không đồng nghĩa với bảo đảm reservation

Ví dụ:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 256M
        reservations:
          cpus: "0.25"
          memory: 128M
~~~

| Loại | Ý nghĩa mong muốn | Điều phải xác minh |
| --- | --- | --- |
| `limits.memory` | Ràng buộc lượng memory tối đa theo cơ chế runtime. | Cgroup/HostConfig và memory pressure thật. |
| `limits.cpus` | Giới hạn mức CPU container sử dụng. | CPU quota/period và runtime stats. |
| `reservations.memory` | Nhu cầu memory tối thiểu để scheduler bố trí/ưu tiên. | Backend có cơ chế reservation/scheduler hay chỉ ánh xạ một phần? |
| `reservations.cpus` | Nhu cầu CPU mong muốn cho scheduling. | Có thực sự được bảo lưu phần CPU không? |

**Giới hạn (limit)** và **bảo lưu (reservation)** không phải một. Trong cgroups/local runtime, giá trị “reservation” nếu được ánh xạ có thể có semantics khác một cluster scheduler có khả năng giữ chỗ tài nguyên cho các node. Đừng cam kết QoS/SLA chỉ vì YAML có `reservations`.

### Cách kiểm tra trên Docker Engine Linux

~~~bash
docker compose -p cf011lab config
docker compose -p cf011lab up -d
docker compose -p cf011lab ps

# Sau khi lấy được đúng container ID:
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}' CONTAINER_ID
docker stats --no-stream CONTAINER_ID
~~~

Đây là quy trình **minh họa** với service test phù hợp; không chạy nguyên xi trên production. `docker inspect` cho biết cấu hình runtime, `docker stats` cho biết mức sử dụng tại thời điểm đo. Không lấy riêng `docker compose config` làm bằng chứng giới hạn thực thi.

## 10. GPU và device reservation: thiếu phần cứng thì YAML không cứu được

Docker Compose hỗ trợ các cấu hình GPU trên những hệ thống có driver/runtime/host tương ứng:

~~~yaml
services:
  ml:
    image: nvidia/cuda:12.6.3-base-ubuntu24.04
    profiles: ["gpu"]
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

Điểm bắt buộc trong ví dụ device reservation là `capabilities: [gpu]`. `count` và `device_ids` là hai cách chọn thiết bị **không được dùng đồng thời** trong cùng reservation theo quy tắc Docker.

**Điều kiện môi trường:**

- Host có GPU phù hợp và driver đã cài.
- Docker Engine hỗ trợ GPU access qua runtime/toolkit phù hợp.
- Docker Desktop/WSL/backend nếu dùng phải được cấu hình tương ứng.
- Image/app tương thích GPU/CUDA/driver version.
- Người vận hành thực sự muốn cấp quyền truy cập thiết bị cho workload.

~~~bash
docker compose --profile gpu config
~~~

Lệnh trên chỉ xác minh cấu hình profile, **không chứng minh GPU được gắn thành công**. Với môi trường GPU lab được cấp phép, cần chạy container và thử công cụ như `nvidia-smi`/framework device detection phù hợp để xác nhận.

### Điều không nên làm

Không thêm `privileged: true` hoặc mount toàn bộ `/dev` chỉ vì GPU reservation không hoạt động. Việc này tăng quyền rất rộng nhưng không thay thế driver/runtime tương thích.

Nguồn: [Docker Docs — Compose GPU support](https://docs.docker.com/compose/how-tos/gpu-support/).

## 11. Khác biệt Linux native, Docker Desktop và Windows containers

Docker Desktop macOS/Windows chạy Linux containers thông qua VM/backend. Windows còn có chế độ Windows containers với kernel/file-system semantics khác.

| Thuộc tính/tình huống | Linux Engine (Linux containers) | Docker Desktop Linux containers | Windows containers |
| --- | --- | --- | --- |
| `tmpfs` / `/dev/shm` | Dựa vào cơ chế Linux kernel. | Nằm trong môi trường Linux VM/backend. | Không giả định hỗ trợ như Linux tmpfs. |
| `ulimits`/`sysctls` | Phụ thuộc kernel/user namespace và quyền. | Phụ thuộc kernel Linux VM/backend, không phải macOS/Windows host kernel. | Không suy diễn Linux resource limits sang Windows kernel. |
| Bind mount source path | Đường dẫn trên host chạy daemon. | Desktop có cơ chế chia sẻ host↔VM. | Đường dẫn Windows, luật mount/ACL khác. |
| `network_mode: host` | Network namespace host Linux. | Chỉ hỗ trợ theo phiên bản/tùy chọn Desktop, với giới hạn. | Không tự tương đương Linux host network. |
| `isolation` | Không dùng giống Windows Hyper-V/process isolation. | Thường không phải thuộc tính dành cho Linux workload. | Có thể liên quan Windows process/Hyper-V isolation. |
| GPU access | Phụ thuộc driver/toolkit host. | Phụ thuộc khả năng GPU/backend Desktop. | Cơ chế thiết bị/runtime Windows khác. |

**Không dùng từ “Windows” một cách mơ hồ.** Chạy **Linux container trên Windows Docker Desktop** khác với chạy **Windows container image**. Một Compose file chứa `image: alpine:3.21` đòi Linux container runtime; không thể chạy như một Windows process container thông thường.

### Kiểm tra runtime OS

~~~bash
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}}'
docker version
~~~

Nếu `OSType=linux` thì daemon đang điều khiển Linux containers. Điều đó chưa xác định host là Linux native hay Desktop; kiểm tra thêm Docker Desktop/backend/context để giải thích đường dẫn và giới hạn.

## 12. `network_mode: host` phụ thuộc platform

~~~yaml
services:
  monitor:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    network_mode: host
~~~

Với Linux Engine host networking, container dùng network stack host, khác bridge network mặc định; port publishing không còn cách hoạt động như `ports` thông thường.

Trên Docker Desktop, host networking được Docker Docs mô tả là tính năng opt-in trên phiên bản phù hợp (từ **Docker Desktop 4.34**), và có những giới hạn ở lớp TCP/UDP. Không được suy luận rằng các interface và cơ chế Linux host networking giống hệt macOS/Windows host.

**Không ghép:**

~~~yaml
# Cấu hình không phù hợp về ngữ nghĩa; tránh dùng.
services:
  api:
    image: nginx:alpine
    network_mode: host
    ports:
      - "8080:80"
~~~

Với host networking, `ports` không áp dụng như bridge mode; Compose/Engine có thể từ chối cấu hình xung đột. Nếu cần expose dịch vụ theo port host, cân nhắc bridge network và `ports` rõ ràng, ít quyền hơn.

Nguồn: [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/).

## 13. `sysctls`: một ví dụ cấu hình phụ thuộc kernel/namespace

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    sysctls:
      net.core.somaxconn: "1024"
~~~

Không phải mọi `sysctl` của host có thể đặt từ container. Chỉ các tham số hỗ trợ trong namespace phù hợp và được daemon/runtime cho phép mới có thể áp dụng. Các sysctl kernel-wide ảnh hưởng host hoặc nằm ngoài quyền thường bị từ chối.

**Cần kiểm tra:**

- Kernel/daemon có hỗ trợ khóa đó trong namespace container không?
- Chính sách rootless/user namespace và security profile có cho phép không?
- Runtime có thực sự đặt giá trị đó cho container không?
- Ứng dụng có dùng/tham số đó ảnh hưởng đúng workload không?

Không thêm `privileged: true` hoặc sửa sysctl host rộng rãi chỉ để một file Compose pass. Nếu hệ thống thực sự cần kernel tuning toàn host, xử lý qua quản trị host với đánh giá ảnh hưởng mọi container.

## 14. `secrets`/`configs`: cùng khai báo, semantics có thể khác

Ví dụ Compose:

~~~yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token

secrets:
  app_token:
    file: ./secrets/app-token.txt
~~~

Trên Docker Compose local với Linux containers, secret dựa trên file thường được đưa vào container dưới dạng file mount (ví dụ `/run/secrets/app_token`). Cách phân phối, ownership, lifecycle và mức bảo vệ **không mặc nhiên giống** secret store do Swarm/orchestrator quản lý.

### Hai điểm dễ hiểu nhầm

1. **Các thuộc tính `uid`, `gid`, `mode` không luôn có hiệu lực giống nhau.** Với file-based secret trong Docker Compose, triển khai dựa vào bind mount có thể không hỗ trợ UID/GID remapping; Docker Docs nêu rằng với nguồn secret là file, các thuộc tính ấy có thể bị bỏ qua theo implementation. Cần quan sát permission thật bên trong container.
2. **Windows containers có giới hạn mount file khác Linux.** Không sao chép nguyên kỳ vọng `/run/secrets` hoặc bind mount từng file của Linux sang Windows container mà không kiểm tra tài liệu hỗ trợ và kết quả runtime.

Không đặt credential thật vào file demo hoặc in nội dung secret qua `docker compose config`, logs, screenshot. `config` giúp kiểm tra mô hình nhưng **không phải công cụ kiểm toán bí mật**.

### `configs` cũng cần xét backend

`configs` giúp khai báo file cấu hình phân phối cho service, nhưng nguồn file/external config, quyền truy cập và khả năng cập nhật khi runtime chạy có thể khác giữa local Compose và orchestrator. Không tự giả định external config object có sẵn ở mọi Docker Engine hoặc config được cập nhật live mà không recreate.

## 15. Named volume và bind mount không có tính di động giống nhau

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true

volumes:
  data:
~~~

**Bind mount** phụ thuộc đường dẫn trên host của Docker daemon hoặc đường dẫn được Docker Desktop chia sẻ. Thư mục `./site` có thể tồn tại trên laptop nhưng **không tồn tại trên remote daemon**. Compose có thể parse đường dẫn hoàn toàn hợp lệ nhưng runtime mount thất bại hoặc gắn sai source.

**Named volume** phụ thuộc volume driver và phạm vi Docker Engine. Một volume tên `data` trên host A không tự là cùng dữ liệu với volume tên `data` trên host B. Chỉ đổi context hoặc di chuyển image không chuyển dữ liệu.

| Vấn đề | Bind mount | Named volume |
| --- | --- | --- |
| Đường dẫn/tên nguồn | Path host, phụ thuộc OS/cơ chế chia sẻ. | Volume name do Engine/driver quản lý. |
| Remote daemon | Source được xử lý ở phía daemon. | Volume thuộc daemon/driver của remote host. |
| Khi recreate container | File host còn nếu không bị xóa. | Named volume thường còn nếu không xóa volume. |
| Di chuyển sang host mới | Phải đưa file và permission tới host mới. | Backup/restore hoặc dùng shared volume plugin phù hợp. |
| Hiệu năng trên Desktop | Có thể chịu overhead file sharing. | Có thể thuận lợi cho I/O nhiều file nhỏ trong VM. |

Điều này liên quan trực tiếp đến việc thiết kế Compose cho laptop, CI và server: **cùng YAML không có nghĩa cùng filesystem**.

## 16. `develop` và Compose Watch: tính năng phục vụ development

Trong Docker Compose có hỗ trợ, `develop.watch` có thể đồng bộ file/rebuild image khi source thay đổi:

~~~yaml
services:
  app:
    image: example/dev-app:1.0
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./package.json
~~~

Đây là **mẫu cấu hình** cho một ứng dụng có Dockerfile và đường dẫn thật, không phải lab chạy nguyên xi. Docker Docs nêu `develop` thuộc phần Compose Develop Specification và yêu cầu Compose CLI có phiên bản hỗ trợ (ví dụ triển khai trong Docker Compose 2.22+).

### Không đồng nhất với deploy

- `docker compose watch` hoặc `docker compose up --watch` dành cho một workflow development được hỗ trợ.
- Không suy ra `docker stack deploy` hoặc backend cloud sẽ theo dõi file trên máy developer.
- Không suy ra watcher sẽ làm việc tốt với mọi filesystem/macOS/Windows/remote context; cần kiểm tra file sharing, quyền, ignore rules và resource usage.
- Không nhúng source code bind mount hay watch vào file production mặc định nếu production chỉ cần immutable image.

## 17. `profiles` giúp chọn service, không tạo capability mới

Ví dụ:

~~~yaml
services:
  api:
    image: nginx:alpine

  debug:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    profiles:
      - debug

  gpu-job:
    image: nvidia/cuda:12.6.3-base-ubuntu24.04
    profiles:
      - gpu
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

Lệnh:

~~~bash
docker compose config --services
docker compose --profile debug config --services
docker compose --profile gpu config --services
~~~

`profiles` cho phép tạo **các tập service khác nhau** từ một project. Nhưng bật `--profile gpu` **không tạo GPU** nếu host thiếu phần cứng/driver. Bật `--profile debug` không tự cấp quyền `--privileged` hoặc khả năng chạy các công cụ không có trong image.

### Một bẫy với dependency

Nếu service không có profile `api` lại `depends_on` vào service chỉ nằm trong profile `gpu` mà không có cách kích hoạt/quan hệ phù hợp, cấu hình project sau lọc profile có thể trở nên không hợp lệ. Kiểm tra `docker compose config`/`--profile` trên **đúng tổ hợp service** sẽ triển khai.

Profiles là cơ chế chọn workload, không thay cho feature detection.

## 18. Gộp file Compose theo môi trường: điều cần biết

Một kỹ thuật phổ biến là:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Compose merge theo các quy tắc trong Specification; không phải YAML deep merge chung áp dụng y hệt cho mọi trường:

- Mapping thường được merge theo key, giá trị ở file sau có thể override.
- Sequence thường được append, nhưng có **ngoại lệ**.
- `command`, `entrypoint` và `healthcheck.test` có quy tắc override, không nối hai command.
- `ports`, `volumes`, `secrets`, `configs` có quy tắc unique keys để merge/replace phù hợp.

**Ví dụ nguy hiểm:** Bạn nghĩ file production override `ports` sẽ xóa cổng debug 0.0.0.0 từ file base, nhưng nếu hai entry có khóa unique khác nhau chúng có thể **cùng tồn tại** sau merge. Phải xem `docker compose config` cuối cùng, không đoán theo trực giác.

Nguồn: [Docker Docs — Merge Compose files](https://docs.docker.com/reference/compose-file/merge/).

### Override không giải quyết lỗi ứng dụng thiếu capability

Một file riêng cho Linux có thể chứa `sysctls`/`tmpfs`, còn file dành cho Windows container có thể phải dùng cơ chế khác hoàn toàn. Không nên cố “dịch” tính năng kernel Linux chỉ bằng sửa tên trường YAML; đôi khi cần thay cả image hoặc kiến trúc runtime.

## 19. `include` và tính năng mới cũng phụ thuộc phiên bản Compose

Compose có thể dùng top-level `include` ở các implementation hỗ trợ để tái sử dụng cấu hình từ file khác:

~~~yaml
include:
  - ./components/metrics/compose.yaml

services:
  api:
    image: example/api:1.0
~~~

Không được giả định mọi phiên bản Docker Compose cũ hoặc `docker stack deploy` đều hiểu `include`. Khi file được include, đường dẫn tương đối có thể được giải theo **project directory của mô hình được include**; hành vi này khác với việc merge toàn bộ file bằng `-f` trong một số tình huống.

**Quy tắc:** Nếu dự án cần `include`, `develop`, `models` hoặc tính năng mới khác, ghi **minimum supported Compose version** trong tài liệu/deployment pipeline, rồi kiểm tra CLI của CI và production. Không dùng top-level `version` để giả vờ khóa version CLI.

## 20. Biến môi trường: nội suy ở host không đồng nghĩa đưa biến vào container

Ví dụ:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-18088}:80"
~~~

`${WEB_PORT:-18088}` được Compose **nội suy khi đọc cấu hình** từ môi trường/`--env-file`/`.env` theo quy tắc của CLI. Nó quyết định **host port**, không tự tạo biến môi trường `WEB_PORT` trong container Nginx.

### Muốn truyền biến vào ứng dụng

~~~yaml
services:
  worker:
    image: alpine:3.21
    environment:
      APP_MODE: "development"
~~~

Lúc này `APP_MODE` được đưa vào runtime process environment của container.

### Muốn literal `$` để shell bên trong container tự mở rộng

~~~yaml
services:
  worker:
    image: alpine:3.21
    environment:
      APP_MODE: "development"
    command: ["sh", "-c", "echo $$APP_MODE"]
~~~

Trong Compose file, `$$` ngăn Compose nội suy và cho shell trong container xử lý biến `APP_MODE`. Tránh dùng cùng một chuỗi rồi kỳ vọng có cùng kết quả ở Bash, PowerShell, CI và container.

### Dùng required variable để fail sớm

~~~yaml
services:
  app:
    image: "registry.example.org/team/app:${IMAGE_TAG:?IMAGE_TAG is required}"
~~~

Nếu `IMAGE_TAG` thiếu/rỗng, Compose trả lỗi thay vì mặc định dùng một tag ngoài dự kiến. Tốt cho tham số build/deploy **không nhạy cảm**; với secret, dùng secret store/CI secret input, không in giá trị trong `config` hay log.

Nguồn: [Docker Docs — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/).

## 21. Khung kiểm chứng theo sáu mức độ

Hãy dùng một hệ thống bằng chứng tăng dần:

**Mức 1 — File có parse được không?**

~~~bash
docker compose -f compose.yaml config --quiet
~~~

Giá trị: phát hiện nhiều lỗi YAML/schema/nội suy. **Không chứng minh** daemon/runtime hỗ trợ hoặc image tồn tại.

**Mức 2 — Mô hình sau merge/interpolation là gì?**

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --images
~~~

Giá trị: thấy service, image, port/mount/env cuối cùng. **Không chứng minh** feature được thực thi.

**Mức 3 — Docker CLI/Engine là phiên bản nào?**

~~~bash
docker compose version
docker version
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

Giá trị: biết implementation/backend hiện tại; cần kết hợp feature docs.

**Mức 4 — Docker có tạo tài nguyên đúng không?**

~~~bash
docker compose -p cf011lab up -d
docker compose -p cf011lab ps -a
docker compose -p cf011lab logs --tail 50
~~~

Giá trị: kiểm tra container/image/network/volume và lỗi runtime. **Chỉ thực hiện trên môi trường lab được phép**.

**Mức 5 — Thuộc tính có hiện trong HostConfig/network/mount thật?**

~~~bash
docker inspect --format '{{json .HostConfig}}' CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
~~~

Giá trị: đối chiếu cấu hình runtime. Không in toàn bộ inspect của production vào ticket công khai nếu có env/metadata nhạy cảm.

**Mức 6 — Hành vi ứng dụng đúng không?**

Kiểm tra service từ đúng client network, đo giới hạn tài nguyên, quyền đọc/ghi, healthcheck, tải GPU, consistency và persistence. Một thuộc tính có mặt trong inspect chưa tự chứng minh **mọi yêu cầu nghiệp vụ** được đáp ứng.

## 22. Lab chính: cấu hình base chạy Linux containers

Lab minh họa cách **tách tính năng cơ bản khỏi tùy chọn phụ thuộc platform**. Dùng image Nginx và Alpine chính thức, không yêu cầu Dockerfile của riêng bài học.

**Điều kiện:**

- Docker Engine local/lab dùng **Linux containers**.
- Docker Compose plugin có thể chạy `docker compose`.
- Có thể pull `nginx:stable-alpine` và `alpine:3.21` nếu chưa cache.
- Host TCP port **18088** còn trống và không có project thật cùng tên.
- Không chạy lệnh dọn/tạo trên remote production context.

### Cấu trúc thư mục

~~~text
cf011-lab/
├── compose.yaml
├── compose.linux.yaml
├── compose.dev.yaml
└── compose.gpu.yaml
~~~

Bạn chỉ tạo các file trong **thư mục lab riêng**. Các file này chỉ tồn tại khi người học tự thực hiện lab, không phải file trong workspace bài học hiện tại.

### Nội dung `compose.yaml`

~~~yaml
name: cf011lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-18088}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

  tools:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    profiles:
      - tools
~~~

**Vì sao mẫu này tương đối portable cho Linux containers?**

- Không yêu cầu GPU, host networking, sysctl, bind mount từ Windows/macOS, Swarm scheduler hoặc plugin volume.
- `web` dùng image Nginx Linux và port publish chỉ trên host IPv4 loopback.
- `healthcheck` dùng `wget` có sẵn trong các image Nginx Alpine thông dụng; kiểm tra runtime image thực tế trước khi khẳng định.
- `tools` không chạy mặc định vì nằm trong profile; chỉ bật khi muốn quan sát debug.
- `${WEB_PORT:-18088}` có mặc định rõ, giảm xung đột host port khi cần đổi.

**Điều vẫn cần kiểm tra:** Image tag còn được registry cung cấp, kiến trúc host được hỗ trợ, health binary thực sự có, cổng host còn trống và firewall/daemon cho phép publish.

## 23. Lab: kiểm tra base configuration trước khi tạo container

Trong thư mục `cf011-lab`:

~~~bash
docker context show
docker compose version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
docker compose -f compose.yaml config --services
~~~

Các kết luận nên thu được:

1. Bạn biết **Docker Engine thật** đang được CLI sử dụng.
2. Cấu hình sau interpolation có host port mặc định 18088, trừ khi `WEB_PORT` đã được đặt.
3. `web` có trong project mặc định.
4. `tools` là một optional/profile service, chỉ xuất hiện trong tập chạy khi kích hoạt profile tương ứng.

### Thử bật profile

~~~bash
docker compose --profile tools -f compose.yaml config --services
~~~

Lệnh có thể cho thấy cả `web` và `tools` trong mô hình sau khi bật profile. Dù `tools` dùng đúng Alpine, bản thân lựa chọn profile chưa chứng minh image đã pull hoặc container đã chạy.

### Một cách chọn host port khác

Trong Bash:

~~~bash
WEB_PORT=18089 docker compose -f compose.yaml config
~~~

Trong Windows PowerShell:

~~~powershell
$env:WEB_PORT = "18089"
docker compose -f compose.yaml config
Remove-Item Env:WEB_PORT
~~~

Mục tiêu của bước này là kiểm tra **cơ chế nội suy** và tính khác nhau giữa shell, không cần container. Trên PowerShell, biến môi trường trong phiên shell vẫn còn cho đến khi được xóa/ghi đè; đừng vô tình giữ cổng thử nghiệm khi chuyển sang bước tiếp.

## 24. Lab: chạy service cơ bản và xem trạng thái thật

Chỉ thực hiện trên Engine local/lab sau khi xác minh tên project và port:

~~~bash
docker ps -a --filter label=com.docker.compose.project=cf011lab
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail 30 web
~~~

Trên Linux/macOS host có `curl`:

~~~bash
curl -i http://127.0.0.1:18088/
~~~

Trên Windows PowerShell:

~~~powershell
curl.exe -i http://127.0.0.1:18088/
~~~

HTTP status 200 hoặc response của Nginx chứng minh **cổng host hoạt động và Nginx trả response thật**. `docker compose ps` cũng sẽ thể hiện trạng thái health nếu Nginx healthcheck được áp dụng và chạy thành công.

**Đọc thêm runtime config:**

~~~bash
docker compose -f compose.yaml ps -q web
~~~

Với Bash:

~~~bash
cid=$(docker compose -f compose.yaml ps -q web)
docker inspect --format 'PortBindings={{json .HostConfig.PortBindings}}' "$cid"
docker inspect --format 'Health={{json .State.Health}}' "$cid"
~~~

Với PowerShell:

~~~powershell
$cid = docker compose -f compose.yaml ps -q web
docker inspect --format 'PortBindings={{json .HostConfig.PortBindings}}' $cid
docker inspect --format 'Health={{json .State.Health}}' $cid
~~~

Nếu request thất bại, không tự suy luận image/Nginx không hỗ trợ. Có thể do cổng bị chiếm, container exited, proxy/daemon khác hoặc host publish sai; kiểm tra logs, status và đúng context.

## 25. Lab: thêm override `compose.linux.yaml` và đối chiếu

File override chỉ dành cho **Linux container environment** có hỗ trợ giới hạn tương ứng:

~~~yaml
services:
  web:
    shm_size: "128m"
    ulimits:
      nofile:
        soft: 1024
        hard: 4096
~~~

**Đừng nhầm**:

- `shm_size` thay đổi quota tmpfs `/dev/shm` trong runtime Linux phù hợp, không tự tăng cgroup `--memory`.
- `ulimits.nofile` là giới hạn file descriptor của process, không phải số FD đang được mở.
- Hai thuộc tính phụ thuộc Engine/kernel/OS/quyền; Docker Compose parse được nhưng runtime có thể không hỗ trợ trong một số chế độ.

### Xem mô hình sau merge

~~~bash
docker compose -f compose.yaml -f compose.linux.yaml config
~~~

Đối chiếu xem `web` có `shm_size` và `ulimits`. Lệnh này không cần runtime execution.

### Áp dụng trên Engine Linux lab

~~~bash
docker compose -f compose.yaml -f compose.linux.yaml up -d
docker compose -f compose.yaml -f compose.linux.yaml ps -a
~~~

Với Bash/Zsh:

~~~bash
cid=$(docker compose -f compose.yaml -f compose.linux.yaml ps -q web)
docker inspect --format 'ShmSize={{.HostConfig.ShmSize}} Ulimits={{json .HostConfig.Ulimits}}' "$cid"
docker exec "$cid" sh -c 'df -h /dev/shm; cat /proc/1/limits'
~~~

Kỳ vọng trên môi trường hỗ trợ: `/dev/shm` gần 128 MiB và `Max open files` theo cấu hình 1024/4096 trong process phù hợp.

**Nếu không đúng:** Kiểm tra có thực sự recreate container sau thay config không, driver/daemon version, Windows/Linux mode và quyền runtime. Đừng chỉnh host sysctl hoặc cho container `--privileged` theo phản xạ.

## 26. Lab: file development override có thể không phù hợp production

Nội dung `compose.dev.yaml`:

~~~yaml
services:
  tools:
    profiles:
      - tools
    environment:
      APP_MODE: development

  web:
    environment:
      LAB_ENVIRONMENT: "development"
~~~

Chạy:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose --profile tools -f compose.yaml -f compose.dev.yaml config
~~~

Khi muốn chạy cả `tools`:

~~~bash
docker compose --profile tools -f compose.yaml -f compose.dev.yaml up -d
docker compose --profile tools -f compose.yaml -f compose.dev.yaml ps
~~~

**Điểm chú ý:** Cấu hình `environment` chỉ chứng minh biến được truyền cho process, **không bắt Nginx tự thay đổi cách phục vụ** vì có `LAB_ENVIRONMENT`. Một property có mặt trong HostConfig vẫn có thể **không có tác dụng nghiệp vụ** nếu ứng dụng không đọc nó.

Với dự án thật, file development có thể chứa bind mount/source watcher/debug tools, nhưng tuyệt đối không để các mount có quyền ghi lên host hoặc debug port tự động “lọt” vào production merge.

## 27. Lab: GPU override chỉ để kiểm tra khả năng hỗ trợ

Nội dung `compose.gpu.yaml`:

~~~yaml
services:
  gpu-check:
    image: nvidia/cuda:12.6.3-base-ubuntu24.04
    command: ["nvidia-smi"]
    profiles:
      - gpu
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

### Bước 1 — Chỉ parse, chưa yêu cầu GPU

~~~bash
docker compose -f compose.yaml -f compose.gpu.yaml --profile gpu config
~~~

**Nếu parse thành công:** Bạn mới biết implementation có thể hiểu cấu hình. Chưa chứng minh host có GPU, driver phù hợp hoặc image CUDA có thể chạy.

### Bước 2 — Runtime test chỉ trên máy GPU đã được phép

Nếu thực sự có GPU/runtime hỗ trợ và chủ động muốn test:

~~~bash
docker compose -f compose.yaml -f compose.gpu.yaml \
  --profile gpu run --rm gpu-check
~~~

Kỳ vọng khi môi trường được thiết lập đúng là `nvidia-smi` trong container nhận diện GPU được cấp. Nhưng thất bại có thể đến từ thiếu GPU, driver/toolkit, device permission, image/platform mismatch hoặc Compose/Engine chưa hỗ trợ cấu hình.

**Không thử trên máy production/CI không có GPU** với kỳ vọng Compose tự cung cấp hardware. Nếu cần GPU trong production, hãy yêu cầu capability này như một tiêu chí hạ tầng, không “điều chỉnh YAML” tới khi qua lỗi.

## 28. Dọn lab và tránh xóa dữ liệu không liên quan

Khi đã hoàn tất các thử nghiệm dùng project `cf011lab`:

~~~bash
docker compose -f compose.yaml -f compose.linux.yaml down
~~~

Lệnh `down` thông thường dừng/xóa các container và network của project theo cấu hình, **không tự xóa named volume** theo mặc định. Bài lab này không cần named volume hay data production, nhưng nguyên tắc dọn vẫn quan trọng.

Nếu bạn đã dùng các file override khác, kiểm tra `docker compose -p cf011lab ps -a` và dùng **đúng project/file set** để dọn các tài nguyên lab đã tạo. Không dọn theo pattern tên quá rộng khi có thể có project khác trên Engine.

Không dùng:

~~~text
docker system prune -a --volumes
docker compose down -v
docker rm -f <container-id-khong-xac-minh>
~~~

Những lệnh trên có thể làm mất dữ liệu/tài nguyên ngoài phạm vi bài thực hành. Không nên xóa image base `nginx:stable-alpine` hoặc `alpine:3.21` vì các workload khác có thể dùng chung.

## 29. Sơ đồ ra quyết định khi thêm thuộc tính mới

~~~mermaid
flowchart TD
    A["Muốn thêm thuộc tính Compose"] --> B{"Specification có định nghĩa?"}
    B -->|"Không rõ / không"| C["Kiểm tra tài liệu / tránh khóa lạ"]
    B -->|"Có"| D{"Implementation & version hỗ trợ?"}
    D -->|"Không"| E["Nâng cấp có kiểm soát hoặc dùng cách khác"]
    D -->|"Có"| F{"Runtime/platform có capability?"}
    F -->|"Không"| G["Thay thiết kế, hạ tầng hoặc profile"]
    F -->|"Có"| H["config + runtime inspect + behavior test"]
    H --> I{"Kết quả đúng?"}
    I -->|"Có"| J["Đưa vào CI feature matrix / tài liệu vận hành"]
    I -->|"Không"| K["Phân tích parse, daemon, driver, app"]
~~~

Điểm quan trọng là **không bỏ qua bước runtime test**. Với thuộc tính liên quan bảo mật, resource, volume và networking, hành vi thực càng quan trọng hơn trạng thái “file valid”.

## 30. Lập ma trận hỗ trợ theo môi trường đích

Ví dụ một tổ chức có ba môi trường:

| Thuộc tính | Laptop Docker Desktop | CI Linux Engine | Production Swarm |
| --- | --- | --- | --- |
| `services.image` | Kiểm tra image manifest/arch. | Kiểm tra pull/auth. | Image phải có ở registry node truy cập được. |
| `services.build` | Có thể build với toolchain local. | Build được nếu CI có builder. | Không mặc định để `stack deploy` build source. |
| `develop.watch` | Chỉ khi Compose version/workflow hỗ trợ. | Thường không cần. | Không dùng như deployment feature. |
| `deploy.placement` | Không có cluster scheduler kiểu Swarm. | Không có nếu là Engine standalone. | Có thể áp dụng khi node labels/constraints hợp lệ. |
| `deploy.resources` | Kiểm tra ánh xạ cụ thể. | Kiểm tra inspect/cgroups. | Kiểm tra scheduler/runtime và giới hạn node. |
| `gpus` | Phụ thuộc GPU passthrough/driver. | CI runner phải có GPU. | Node phải được gắn thiết bị và có runtime hỗ trợ. |
| `network_mode: host` | Tùy Desktop version/setting. | Phụ thuộc Linux host/runtime. | Kiểm tra host-mode semantics của Swarm. |
| Bind mount | Host file sharing + paths. | Path trong runner/daemon. | Mỗi node phải có source phù hợp nếu scheduling di chuyển. |
| Secrets/configs | Kiểm tra cách mount và ownership local. | Kiểm tra source/permissions. | Kiểm tra secret/config backend riêng của Swarm. |

**Đây là ma trận câu hỏi kiểm thử, không phải kết luận cố định cho mọi version.** Nhóm vận hành nên điền trạng thái **PASS/FAIL/NOT APPLICABLE**, cách test, log và phiên bản đã xác minh cho từng môi trường cụ thể.

## 31. Phân biệt bốn nhóm lỗi khi triển khai

| Nhóm | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **Lỗi cấu trúc/parse** | YAML sai, field không được biết đến, interpolation thiếu biến bắt buộc. | `docker compose config`, kiểm tra schema và phiên bản. |
| **Thuộc tính không được hỗ trợ** | CLI cảnh báo bỏ qua hoặc từ chối feature, backend không triển khai semantics. | Xem feature matrix theo implementation; thay thiết kế hoặc nâng cấp có kiểm soát. |
| **Thiếu runtime capability** | Không có GPU/driver, mount path không tồn tại, kernel từ chối sysctl, image sai OS/arch. | Kiểm tra Engine/OS/hardware/driver và quyền host. |
| **Cấu hình được áp dụng nhưng app vẫn sai** | HostConfig thể hiện limit nhưng app không có metrics; healthy local nhưng client không tới được. | Test từ đúng client, đo behavior/health/SLO của ứng dụng. |

### Ví dụ điển hình

**Trường hợp A:** `docker compose config` chấp nhận `deploy.placement.constraints` trên laptop. Điều này không tạo một cluster có node labels.

**Trường hợp B:** `docker compose config` chấp nhận `gpus`, nhưng `up` báo thiết bị không được tìm thấy. Cần kiểm tra GPU/runtime thay vì sửa YAML bừa bãi.

**Trường hợp C:** Bind mount source có path Windows hợp lệ từ PowerShell, nhưng remote Docker Engine Linux không thể mở thư mục đó. Phải xác định vị trí **daemon**, không chỉ shell.

**Trường hợp D:** `mem_limit` hiển thị trong inspect nhưng container OOM. Không có nghĩa limit “không được hỗ trợ”; có thể ứng dụng thực sự vượt ngân sách.

## 32. Troubleshooting: từng thuộc tính, từng tầng

| Triệu chứng | Nguyên nhân cần xét | Kiểm chứng phù hợp |
| --- | --- | --- |
| `version: "3.8"` vẫn cảnh báo obsolete | Compose hiện đại không dùng version để chọn schema. | Bỏ field cũ và kiểm tra CLI/version thực. |
| Thuộc tính mới gây lỗi trên CI nhưng local chạy | CI dùng Compose plugin cũ hoặc khác implementation. | `docker compose version` hai môi trường. |
| `deploy.placement` không bố trí workload theo node trên laptop | Local Engine không có scheduler cluster kiểu Swarm. | Xác định backend; test trên môi trường orchestrator phù hợp. |
| `deploy.resources` có trong YAML nhưng hiệu lực không rõ | Ánh xạ tùy implementation/field. | Inspect HostConfig/cgroups và giới hạn thực. |
| `build.platforms` báo không lưu được multi-platform image | Builder/image store không hỗ trợ output cần thiết. | `docker buildx ls/inspect`, xem builder driver và docs. |
| Container ARM64 báo exec format error | Image/binary sai kiến trúc hoặc thiếu emulation. | Inspect manifest, `platform`, binary và runtime. |
| Compose parse GPU reservation nhưng chạy báo missing driver/device | Host không có GPU hoặc runtime/toolkit chưa sẵn sàng. | Docker GPU prerequisites và device runtime test. |
| `network_mode: host` trên Desktop không hoạt động như Linux native | Chưa hỗ trợ/bật feature hoặc giới hạn Desktop L4. | Desktop version/settings, network mode và test. |
| `network_mode: host` kết hợp `ports` lỗi | Host network không dùng bridge port publishing. | Bỏ tổ hợp không phù hợp, chọn network design đúng. |
| `sysctls` bị daemon từ chối | Khóa kernel không namespaced hoặc không được cấp quyền. | Linux kernel/daemon policy, không thêm privileged mù quáng. |
| `tmpfs` trên Windows containers không hoạt động | Cơ chế Linux tmpfs không tương ứng. | OS mode và tài liệu Windows container backend. |
| Compose file secret có `uid` nhưng file vẫn root-owned | File-based secret bind mount không hỗ trợ remapping như mong muốn. | Kiểm tra permission thực, secret source và implementation. |
| Bind mount source rỗng trên remote Engine | Source path được giải ở daemon remote, không phải laptop. | `docker context show` và mount inspect. |
| Volume cùng tên nhưng data khác | Khác daemon/driver/host. | Inspect volumes ở từng context, backup/restore. |
| `develop.watch` không được hiểu | Compose version cũ hoặc workflow không hỗ trợ. | CLI version và Compose Develop docs. |
| `include` hoạt động khác `-f` | Include xử lý project directory/conflict khác merge. | `docker compose config` và docs include. |
| Overlay file vẫn publish cổng debug | Quy tắc merge list/unique key không xóa entry cũ. | In toàn bộ `docker compose config` cuối cùng. |
| `profiles` bật nhưng GPU vẫn không có | Profile chỉ chọn service. | Kiểm tra driver/capability thực. |
| `docker stack deploy` từ chối Compose mới | Stack parser là workflow/định dạng khác. | Swarm/stack docs, tạo file deploy riêng phù hợp. |
| `docker compose config` PASS nhưng `up` FAIL | Config không pull image, tạo mounts hay xin quyền GPU. | Đọc lỗi runtime, image/driver/permission/backend. |
| `docker compose down -v` làm mất state | Xóa volume do project quản lý. | Backup/restore, tránh cleanup có `-v` không kiểm soát. |

## 33. Case study: cấu hình cluster chạy trên laptop nhưng deploy không như mong đợi

Một nhóm viết Compose file:

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.2.0
    deploy:
      replicas: 5
      placement:
        constraints:
          - node.labels.region == sg
~~~

Lập trình viên thấy `docker compose config` không báo lỗi và nghĩ production sẽ có năm instance được đặt trên những node có label `region=sg`. Nhưng môi trường local chỉ có **một Docker Engine** và không có Swarm node scheduler.

**Sai sót:** Đồng nhất việc file được parse với capability cluster được triển khai.

**Cách giải quyết:**

1. Xác định production dùng Compose local, Swarm hay orchestrator nào.
2. Chọn file/định dạng phù hợp backend triển khai.
3. Với Swarm, xác nhận node labels, image registry, placement constraints và replica status thật.
4. Với local Compose, không mô tả placement như thể có node scheduler; nếu cần scale, đánh giá giới hạn host và cổng/container_name.
5. Ghi bằng chứng ở tầng runtime/scheduler sau rollout, không dừng ở `config`.

## 34. Case study: GPU Compose chạy trên máy developer nhưng CI fail

Một file:

~~~yaml
services:
  training:
    image: example/ml-training:1.0
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
~~~

Developer dùng workstation có GPU và driver. CI runner dùng một VM CPU-only. `docker compose config` có thể thành công trên cả hai, nhưng ở CI container fail khi tạo thiết bị GPU.

**Đúng cách xử lý:**

- Phân loại test: unit/integration CPU-only có thể chạy trên CI thông thường; test GPU đặt trên runner có GPU đúng version.
- Dùng profiles/override hoặc pipeline jobs để chọn workload phù hợp; không bật GPU profile trên CPU-only runner.
- Kiểm tra image và driver trước khi chạy, dùng logs từ daemon và framework.
- Không tắt GPU requirement trong training production chỉ để CI “xanh” nếu mô hình thật bắt buộc GPU.

**Bài học:** Một thuộc tính hợp lệ có thể mô tả **yêu cầu hạ tầng chưa được cấp**, không phải lỗi YAML.

## 35. Case study: file secret có quyền không giống kỳ vọng

Một ứng dụng non-root chạy bằng UID 10001. Nhóm khai báo:

~~~yaml
services:
  app:
    image: example/app:1.0
    user: "10001:10001"
    secrets:
      - source: api_token
        target: api_token
        uid: "10001"
        gid: "10001"
        mode: 0o400

secrets:
  api_token:
    file: ./secrets/token.txt
~~~

**Tình huống:** Compose parse thành công, nhưng khi chạy Linux container trên local Compose, secret file không được remap ownership theo ý định. Ứng dụng có thể báo permission denied.

**Nguyên nhân:** File-based secrets trên Docker Compose local được triển khai bằng bind mount và có giới hạn về `uid`/`gid`/`mode` theo tài liệu implementation. Tính di động của thuộc tính secret phụ thuộc backend và nguồn secret.

**Hướng xử lý:**

- Kiểm tra phiên bản Compose và nguồn secret, đọc tài liệu backend.
- Xác minh quyền file thực, user chạy process và cách mount trong container.
- Dùng secret source/cơ chế phân phối phù hợp, không mở quyền host bừa bãi.
- Không đưa token thật vào logs hay file ví dụ; bảo vệ, thu hồi credential nếu bị lộ.

## 36. Bài tập tự kiểm tra

**Câu 1.** Compose file có field được Specification định nghĩa. Có bảo đảm Docker Compose local sẽ thực thi chính xác không?

*Gợi ý:* Không. Cần kiểm tra implementation, backend, OS/capability và hành vi runtime.

**Câu 2.** `version: "3.8"` có ép Docker Compose hiện đại dùng chính xác schema Compose 3.8 không?

*Gợi ý:* Không. Trường version obsolete, không khóa tập tính năng.

**Câu 3.** `docker compose config` PASS có chứng minh GPU đã được cấp cho container không?

*Gợi ý:* Không. Parse/interpolation khác với device runtime test.

**Câu 4.** Vì sao `deploy.placement.constraints` có thể không có hiệu lực như mong đợi trên một Docker Engine local?

*Gợi ý:* Không có scheduler nhiều node theo Swarm; đó là capability platform.

**Câu 5.** Có đúng rằng **mọi** thuộc tính `deploy` đều bị Docker Compose local bỏ qua?

*Gợi ý:* Không. Một số có thể được triển khai; phải kiểm tra từng trường/phiên bản/backend.

**Câu 6.** `services.platform` và `build.platforms` cùng chỉ định image chạy trên nền tảng nào?

*Gợi ý:* Không hẳn; một cái là runtime selection, một cái là danh sách target build.

**Câu 7.** Một script Compose chạy local Desktop nhưng không bind mount được trên remote daemon. Nguyên nhân đầu tiên cần nghĩ tới?

*Gợi ý:* Bind source path được xử lý trên host của daemon, không tự là path của laptop.

**Câu 8.** Bật `--profile gpu` có tạo GPU cho CI runner CPU-only không?

*Gợi ý:* Không. Profile chỉ chọn service.

**Câu 9.** `network_mode: host` có phải luôn cùng semantics trên Docker Desktop và Linux Engine native?

*Gợi ý:* Không. Desktop có điều kiện về version/setting và giới hạn.

**Câu 10.** `docker stack deploy` có tự build `services.build` như `docker compose build` không?

*Gợi ý:* Không nên giả định; Swarm thường cần image được build/push trước.

**Câu 11.** Tại sao `docker compose config` vẫn có thể chứa hai host ports sau khi dùng overlay file tưởng rằng đã override?

*Gợi ý:* Merge của `ports` dùng unique-key rules, không phải ghi đè mọi list.

**Câu 12.** Compose file-based secrets có chắc áp dụng UID/GID/mode giống Swarm secrets không?

*Gợi ý:* Không. Backend bind-mount và secret source có giới hạn riêng.

**Câu 13.** Một field `mem_limit` xuất hiện trong inspect có bảo đảm workload không bao giờ bị OOM?

*Gợi ý:* Không. Nó là giới hạn, workload vẫn có thể vượt mức.

**Câu 14.** Khi bổ sung `develop.watch` vào dự án, cần cập nhật gì ngoài YAML?

*Gợi ý:* Minimum Compose version, file sharing/source paths, workflow development và kiểm tra watcher runtime.

## 37. Checklist triển khai Compose trên nhiều môi trường

- [ ] Xác định **Compose implementation/version** ở laptop, CI và production.
- [ ] Ghi Docker Engine version, context/daemon, host OS, container OS và architecture.
- [ ] Không dùng top-level `version` làm cơ chế khóa compatibility.
- [ ] Tách file cấu hình base và phần chỉ hợp lệ cho Linux/Windows/Desktop/GPU/Swarm.
- [ ] Chọn `build` vs prebuilt image theo pipeline phát hành, không đòi production tự build.
- [ ] Kiểm tra `services.platform` và `build.platforms` với image manifests và builder capability.
- [ ] Đánh giá **từng** thuộc tính `deploy`, không nói “tất cả được hỗ trợ” hoặc “tất cả bị bỏ qua”.
- [ ] Chỉ yêu cầu GPU/device nếu host có hardware/driver/runtime được cấp phép.
- [ ] Xác minh `sysctls`, `tmpfs`, `ulimits`, network mode, namespace và resource limits trên đúng OS/kernel.
- [ ] Kiểm tra bind source ở phía Docker daemon, volume driver và dữ liệu cần backup.
- [ ] Kiểm tra semantics secrets/configs/UID/GID/ACL theo backend; không dùng secret thật trong file lab.
- [ ] Kiểm tra `develop`, `include`, `profiles` và các tính năng mới theo minimum CLI version.
- [ ] Xác minh thứ tự merge và nội suy biến bằng `docker compose config` trên từng file set.
- [ ] Chạy container trên environment test giống production, dùng `inspect` để xác minh từng setting quan trọng.
- [ ] Kiểm thử **hành vi ứng dụng** chứ không chỉ parse YAML hay nhìn status `Up`.
- [ ] Xem warnings/ignored fields như một lỗi release cần điều tra nếu field liên quan bảo mật/availability.
- [ ] Có ma trận PASS/FAIL/N/A, bằng chứng/phiên bản, người duyệt và rollback plan.
- [ ] Không dùng `down -v` hoặc `system prune --volumes` khi chưa kiểm tra dữ liệu.

## 38. Tổng kết

**Compose Specification là ngôn ngữ mô tả ứng dụng, không phải giấy bảo đảm mọi platform sẽ thực thi giống nhau.** Một thuộc tính có thể được chuẩn định nghĩa nhưng chỉ hỗ trợ ở implementation/phiên bản nhất định, cần kernel/driver/hardware cụ thể, hoặc có semantics khác giữa local Docker Engine và cluster orchestrator.

Đặc biệt lưu ý `build`, `deploy`, `develop`, GPU, `platform`, host networking, Windows/Linux containers, bind mounts, secrets/configs và resource limits. Với Docker Compose hiện đại, top-level `version` không khóa feature set; muốn kiểm tra, hãy biết phiên bản CLI và backend thật, dùng `docker compose config` để thấy mô hình, sau đó tạo container trong lab, kiểm tra HostConfig/cgroups/mounts và thử **hành vi thực**.

Quy trình an toàn: **đọc chuẩn → xác định implementation → xác minh runtime capabilities → tách cấu hình theo platform → kiểm tra parse/merge → chạy smoke test đúng môi trường → quan sát và ghi lại bằng chứng**. Nhờ vậy Dockerfile, BuildKit, Docker Engine và Compose hỗ trợ phát hành nhất quán hơn mà không đánh đồng YAML hợp lệ với một deployment đáng tin cậy.

## Tài liệu tham khảo chính thức

- [Compose Specification — Status of this document](https://compose-spec.github.io/compose-spec/01-status.html): tính tùy chọn và các chế độ xử lý thuộc tính không hỗ trợ.
- [Docker Docs — Compose Specification](https://docs.docker.com/reference/compose-file/): tổng quan mô hình Compose và các nhóm thuộc tính.
- [Docker Docs — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/): `version` obsolete và project name.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): thuộc tính của services và caveats triển khai.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): optional deployment metadata, placement, resources và devices.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `build`, `platforms` và hỗ trợ builder.
- [Docker Docs — Compose GPU support](https://docs.docker.com/compose/how-tos/gpu-support/): GPU device reservations và prerequisite runtime.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): host network trên Linux và Docker Desktop.
- [Docker Docs — Compose file container spec](https://docs.docker.com/reference/compose-file/container-spec/): `secrets`, `configs`, mount/UID/GID và container settings.
- [Docker Docs — Compose Develop Specification](https://docs.docker.com/reference/compose-file/develop/): `develop` và watch.
- [Docker Docs — Compose profiles](https://docs.docker.com/reference/compose-file/profiles/): chọn nhóm services theo profile.
- [Docker Docs — Compose merge rules](https://docs.docker.com/reference/compose-file/merge/): merge mapping, sequence và các trường đặc biệt.
- [Docker Docs — Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/): biến `${VAR}`, defaults và `$$` escape.
- [Docker Docs — Compose include](https://docs.docker.com/reference/compose-file/include/): include và relative project directories.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): workflow Swarm stack khác Compose local.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra YAML đã merge/interpolate.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): đối chiếu runtime HostConfig, Mounts và Networks.
