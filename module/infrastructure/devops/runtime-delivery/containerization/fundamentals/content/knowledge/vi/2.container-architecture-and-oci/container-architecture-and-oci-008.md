# Quan hệ giữa Docker, Podman và các thành phần trong hệ sinh thái

Trong chương **Kiến trúc hệ sinh thái container và các chuẩn OCI**, bài học này đặt Docker và Podman vào đúng vị trí trong toàn bộ chuỗi công cụ container. Hai công cụ đều giúp xây dựng, phân phối và chạy container, nhưng có kiến trúc, cách quản lý tiến trình và lựa chọn thành phần khác nhau. Để hiểu sự khác biệt, cần phân biệt giao diện dòng lệnh, engine, container runtime, image builder, registry, chuẩn OCI và nền tảng orchestration.

Đây là một phần của module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS`, nơi người học tìm hiểu cách container đóng gói và cô lập ứng dụng bằng image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành build, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Docker và Podman là hai cách tiếp cận phổ biến để làm việc với những thành phần đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt Docker CLI, Docker Engine, containerd, runc và các thành phần build image.
- Mô tả kiến trúc daemonless của Podman và vai trò của libpod, conmon cùng OCI runtime.
- Giải thích OCI chuẩn hóa định dạng image, hợp đồng runtime và giao thức phân phối như thế nào.
- Nhận biết các thành phần bổ trợ như registry, BuildKit, Buildah, Skopeo, containerd, CRI-O và Kubernetes.
- Lựa chọn Docker hoặc Podman dựa trên môi trường, yêu cầu bảo mật, quy trình build và tích hợp hiện có.

## 1. Bắt đầu bằng cách phân biệt các lớp trong hệ sinh thái

Một lệnh như `docker run nginx` trông đơn giản, nhưng phía sau có nhiều thành phần phối hợp. Giao diện dòng lệnh nhận lệnh của người dùng, engine quản lý vòng đời container, runtime mức thấp thiết lập môi trường cô lập và khởi chạy tiến trình, còn registry lưu trữ image để các máy có thể tải về.

Các khái niệm sau thường xuất hiện cùng nhau nhưng không đồng nghĩa:

| Thành phần | Trách nhiệm chính | Ví dụ |
|---|---|---|
| CLI | Nhận lệnh, hiển thị kết quả và gọi API hoặc thư viện quản lý | `docker`, `podman`, `nerdctl` |
| Engine hoặc lớp quản lý container | Quản lý container, image, network, volume và vòng đời trên host | Docker Engine, Podman/libpod |
| Container runtime mức cao | Quản lý vòng đời container, snapshot, image và phối hợp runtime mức thấp | containerd, CRI-O |
| OCI runtime mức thấp | Tạo và chạy container theo cấu hình và bundle OCI | `runc`, `crun` |
| Image builder | Biến mã nguồn và Dockerfile/Containerfile thành image | BuildKit, Buildah |
| Registry | Lưu trữ và phân phối image qua mạng | Docker Hub, Harbor, Amazon ECR, GitHub Container Registry |
| Công cụ image | Kiểm tra, sao chép hoặc chuyển image giữa registry | Skopeo |
| Orchestrator | Lập lịch và duy trì workload trên nhiều node | Kubernetes, Docker Swarm |

Một sản phẩm có thể tích hợp nhiều lớp hoặc cung cấp giao diện thuận tiện để gọi các lớp khác. Vì thế, tên lệnh mà người dùng gõ không nhất thiết là tên của thành phần trực tiếp tạo tiến trình container.

## 2. Docker gồm CLI, Engine và các runtime phía dưới

Docker là hệ sinh thái công cụ và sản phẩm để xây dựng, phân phối và chạy ứng dụng đóng gói trong container. Trong môi trường Linux, kiến trúc Docker Engine thường có các thành phần chính sau:

- **Docker CLI (`docker`):** công cụ dòng lệnh nhận lệnh như `docker build`, `docker pull`, `docker run`, `docker logs` và gửi yêu cầu đến Docker Engine API.
- **Docker daemon (`dockerd`):** dịch vụ nền cung cấp Docker Engine API, quản lý các đối tượng Docker và điều phối thao tác với containerd.
- **containerd:** thành phần quản lý vòng đời container và các tác vụ liên quan như image, snapshot, task. Docker Engine sử dụng containerd để thực hiện nhiều công việc ở lớp container.
- **containerd shim:** tiến trình trung gian gắn với container/task, giúp container có thể tiếp tục hoạt động khi tiến trình quản lý cấp trên được khởi động lại hoặc thay đổi.
- **OCI runtime như `runc`:** nhận cấu hình và bundle theo OCI Runtime Specification, thiết lập namespaces, cgroups, filesystem và khởi chạy tiến trình container.
- **BuildKit:** hệ thống build được Docker sử dụng để xây image hiệu quả, hỗ trợ cache, build nhiều nền tảng và các tính năng build hiện đại.

Luồng đơn giản hóa khi chạy container có thể hình dung như sau:

```mermaid
flowchart TD
    A[Docker CLI] -->|Docker Engine API| B[dockerd]
    B --> C[containerd]
    C --> D[containerd shim]
    D --> E[runc hoac OCI runtime]
    E --> F[Container process]
    B <--> G[Image, network, volume]
    H[Registry] <--> B
    I[BuildKit] --> B
```

Đây là sơ đồ khái quát. Chi tiết nội bộ có thể thay đổi theo phiên bản Docker Engine, hệ điều hành và cấu hình image store. Trên macOS và Windows, Docker Desktop thường chạy môi trường Linux bên trong máy ảo hoặc môi trường Linux chuyên dụng; container Linux sử dụng kernel Linux của môi trường đó. Trên Linux, Docker Engine có thể chạy trực tiếp trên kernel của host.

Điểm cần nhớ là **Docker CLI không phải Docker Engine**, và Docker Engine cũng không phải chính `runc`. CLI là giao diện; daemon điều phối; containerd quản lý vòng đời ở lớp thấp hơn; OCI runtime thực hiện bước tạo môi trường và khởi chạy tiến trình.

## 3. Podman quản lý container theo kiến trúc daemonless

Podman (Pod Manager) là công cụ quản lý container, image, volume và pod. Khác với mô hình Docker Engine truyền thống có daemon trung tâm `dockerd`, Podman được thiết kế để các lệnh cục bộ có thể làm việc trực tiếp thông qua thư viện quản lý của nó mà không cần một daemon thường trực cho toàn bộ vòng đời container.

Các thành phần thường gặp trong kiến trúc Podman gồm:

- **Podman CLI (`podman`):** giao diện dòng lệnh để build, pull, run, inspect, stop và quản lý pod.
- **libpod:** thư viện quản lý container và pod, điều phối cấu hình, vòng đời, storage và network.
- **conmon:** tiến trình giám sát container, hỗ trợ theo dõi tiến trình, lưu log và giữ một số trạng thái giám sát độc lập với tiến trình Podman ban đầu.
- **OCI runtime:** thường là `crun` hoặc `runc`, thực hiện việc tạo môi trường container theo OCI Runtime Specification.
- **containers/storage:** lớp lưu trữ image và filesystem của container, thường dùng storage driver như OverlayFS khi môi trường hỗ trợ.
- **containers/image:** thư viện xử lý image và tương tác với registry, hỗ trợ các định dạng và transport phổ biến.
- **Network backend:** các phiên bản Podman hiện đại thường sử dụng Netavark để cấu hình mạng và Aardvark DNS để phân giải tên container trên network; cấu hình cụ thể phụ thuộc phiên bản và môi trường.

Luồng khái quát:

```mermaid
flowchart TD
    A[Podman CLI] --> B[libpod]
    B --> C[conmon]
    C --> D[crun hoac runc]
    D --> E[Container process]
    B <--> F[containers/storage]
    B <--> G[containers/image]
    G <--> H[Registry]
    B --> I[Netavark va Aardvark DNS]
```

Vì không cần daemon trung tâm thường trực cho thao tác cục bộ, Podman thường thuận tiện trong môi trường muốn giảm dịch vụ nền hoặc chạy container theo user. Tuy vậy, “daemonless” không có nghĩa là không có tiến trình hỗ trợ nào. Khi chạy container, vẫn có các tiến trình như conmon và OCI runtime; Podman cũng có thể cung cấp REST API service để công cụ bên ngoài kết nối từ xa hoặc dùng socket.

### Rootless container

Podman hỗ trợ mạnh mô hình rootless, tức người dùng thông thường có thể chạy container trong user namespace mà không cần chạy toàn bộ công cụ quản lý bằng quyền root. User namespace ánh xạ UID/GID trong container sang dải ID được cấp trên host. Điều này giảm quyền trực tiếp của tiến trình container đối với host và giúp nhiều người dùng vận hành workload độc lập.

Rootless có một số giới hạn phụ thuộc kernel, filesystem, network backend và cấu hình host. Ví dụ, bind mount có thể bị giới hạn bởi quyền truy cập file; một số cổng đặc quyền hoặc thao tác network cần cấu hình bổ sung; hiệu năng storage/network có thể khác rootful. Docker Engine cũng hỗ trợ Rootless mode, vì vậy rootless không phải tính năng chỉ Podman mới có.

### Pod trong Podman

Podman có khái niệm pod để nhóm nhiều container cùng chia sẻ một số namespace, đặc biệt là network namespace theo cấu hình. Cách tổ chức này gần với ý tưởng Pod của Kubernetes, hữu ích khi một nhóm tiến trình cần cùng địa chỉ mạng hoặc vòng đời gắn kết.

Sự tương đồng về khái niệm không có nghĩa Podman là Kubernetes thu nhỏ. Podman pod chạy trên môi trường cục bộ hoặc máy được quản lý, trong khi Kubernetes có control plane, scheduler, API, controller và mô hình quản lý cluster. Công cụ `podman generate kube` và `podman kube play` có thể hỗ trợ chuyển đổi một số cấu hình theo định dạng Kubernetes, nhưng không bảo đảm mọi đặc tính hoặc tài nguyên Kubernetes đều được ánh xạ tương đương.

## 4. Docker và Podman giống và khác nhau ở đâu?

Cả Docker và Podman đều có thể làm việc với image theo chuẩn OCI, chạy container bằng OCI runtime, quản lý network/volume và hỗ trợ quy trình phát triển dựa trên Dockerfile hoặc Containerfile. Nhiều lệnh cơ bản có cú pháp gần nhau, nhưng kiến trúc quản lý và mức tương thích không hoàn toàn giống nhau.

| Khía cạnh | Docker Engine | Podman |
|---|---|---|
| Kiến trúc cục bộ | Thường có daemon `dockerd` quản lý tập trung | Daemonless cho thao tác cục bộ; dùng libpod và tiến trình hỗ trợ |
| Giao diện | Docker CLI và Engine API | Podman CLI; có REST API service tùy nhu cầu |
| Thành phần runtime | Thường dùng containerd và OCI runtime như `runc` | Dùng OCI runtime như `crun` hoặc `runc` qua lớp quản lý của Podman |
| Chạy rootless | Có Docker Rootless mode | Hỗ trợ rootless như một cách vận hành phổ biến |
| Pod | Không có mô hình pod cục bộ tương đương trong Docker Engine cơ bản; có thể dùng Compose hoặc Swarm theo nhu cầu | Có đối tượng pod để nhóm container |
| Build image | Docker Build/BuildKit và Buildx | `podman build`, thường tích hợp Buildah hoặc thành phần build phù hợp |
| API tương thích | Cung cấp Docker Engine API | Có thể bật dịch vụ API tương thích một phần với Docker API |
| Công cụ nhiều container | Docker Compose | Có thể dùng `podman compose` thông qua provider Compose được cài đặt; hành vi phụ thuộc provider và phiên bản |
| Máy không chạy Linux | Docker Desktop cung cấp môi trường chạy container Linux | Podman Machine tạo VM Linux để chạy container trên macOS/Windows |
| Môi trường phù hợp | Hệ sinh thái Docker rộng, quy trình đã chuẩn hóa theo Docker | Môi trường cần rootless, pod cục bộ, hoặc muốn quản lý container không phụ thuộc daemon Docker |

### Lệnh gần nhau không đồng nghĩa hành vi giống hệt

Các lệnh cơ bản thường tương tự:

```bash
# Docker
docker pull nginx:1.27
docker run -d --name web -p 8080:80 nginx:1.27
docker ps
docker logs web

# Podman
podman pull nginx:1.27
podman run -d --name web -p 8080:80 nginx:1.27
podman ps
podman logs web
```

Những lệnh này minh họa điểm tương đồng ở thao tác phổ biến. Các tùy chọn nâng cao, cách xử lý network, volume, cgroup, security option, restart policy và tích hợp hệ thống có thể khác. Script vận hành hoặc CI nên được kiểm thử trên engine thực tế thay vì giả định mọi lệnh Docker đều thay thế nguyên trạng bằng Podman được.

### Docker API compatibility của Podman

Một số công cụ phát triển chỉ biết nói chuyện với Docker Engine API. Podman có thể cung cấp API service qua Unix socket hoặc TCP endpoint để các công cụ đó gửi yêu cầu. Trên Linux, người dùng có thể bật socket/service theo tài liệu và cấu hình biến `DOCKER_HOST` cho client cần kết nối.

API compatibility giúp tái sử dụng một số công cụ, nhưng không phải cam kết tương thích tuyệt đối. Những endpoint, extension hoặc hành vi đặc thù của Docker có thể chưa được Podman hỗ trợ hoặc có cách triển khai khác. Khi chuyển đổi, cần kiểm tra các luồng quan trọng như build, compose, inspect, logs, exec, network và volume.

## 5. OCI tạo nền tảng tương thích giữa các công cụ

Open Container Initiative (OCI) là dự án chuẩn mở thuộc Linux Foundation, xây dựng các đặc tả để các công cụ container có thể trao đổi image và phối hợp chạy container theo hợp đồng chung. OCI không phải một engine, runtime hay sản phẩm cạnh tranh trực tiếp với Docker và Podman. OCI định nghĩa cách các thành phần nên biểu diễn và trao đổi dữ liệu.

Ba đặc tả nền tảng thường được nhắc đến là:

### OCI Image Specification

Đặc tả image mô tả cấu trúc image, gồm manifest, image configuration và các filesystem layer. Manifest liên kết cấu hình và các layer bằng digest; cấu hình chứa thông tin như architecture, operating system, environment, entrypoint và lịch sử build. Nhờ cấu trúc được chuẩn hóa, image được tạo bằng một công cụ có thể được registry lưu trữ và runtime khác tải về, miễn là công cụ hỗ trợ định dạng và nền tảng tương ứng.

### OCI Runtime Specification

Đặc tả runtime mô tả bundle và cấu hình cần thiết để tạo, chạy và kết thúc container. Bundle thường gồm root filesystem và tệp cấu hình `config.json`. OCI runtime như `runc` hoặc `crun` đọc cấu hình đó, thiết lập các cơ chế cô lập của Linux và khởi chạy tiến trình theo yêu cầu.

### OCI Distribution Specification

Đặc tả distribution định nghĩa API để phân phối nội dung OCI, gồm cách kiểm tra, tải và đẩy manifest cùng blob giữa client và registry. Trong thực tế, nhiều registry và client hỗ trợ OCI Distribution cùng với Docker Registry HTTP API V2 và các định dạng image liên quan.

Ba đặc tả tạo ra các ranh giới rõ ràng:

| Đặc tả | Chuẩn hóa điều gì? | Thành phần sử dụng |
|---|---|---|
| OCI Image | Cấu trúc và nội dung image | Builder, registry, client và runtime |
| OCI Runtime | Bundle và cấu hình chạy container | Runtime mức cao và runtime mức thấp |
| OCI Distribution | Giao thức trao đổi image | Registry và công cụ push/pull/copy |

OCI giúp tăng khả năng tương tác, nhưng không khiến mọi engine có hành vi giống nhau. Cấu hình Compose, lệnh quản lý, API, network driver, volume driver, policy bảo mật và cách tích hợp hệ điều hành vẫn có thể khác nhau. Một image tương thích OCI có thể chạy ở nhiều môi trường, trong khi quy trình triển khai bao quanh image vẫn cần điều chỉnh.

## 6. Các công cụ khác trong hệ sinh thái container

Docker và Podman không phải hai công cụ duy nhất. Mỗi thành phần giải quyết một phần công việc và có thể được kết hợp tùy môi trường.

### BuildKit và Buildah: xây dựng image

**BuildKit** là backend build hiện đại thường được dùng qua Docker Buildx. Nó hỗ trợ cache theo nội dung, build đa nền tảng, mount secret/SSH trong bước build và xuất image hoặc artifact theo nhiều định dạng.

**Buildah** cung cấp công cụ và thư viện để xây dựng, sửa đổi image theo chuẩn OCI. Nó có thể dùng Dockerfile/Containerfile hoặc các thao tác build ở mức thấp hơn. Podman thường tích hợp khả năng build thông qua Buildah hoặc thành phần build được cấu hình trong bản phân phối.

Dockerfile và Containerfile thường dùng cùng cú pháp. Tên `Containerfile` phổ biến trong hệ sinh thái Podman, còn `Dockerfile` vẫn được hỗ trợ. Cú pháp chung giúp chia sẻ quy trình build, nhưng các tính năng mở rộng riêng của từng builder có thể không tương thích hoàn toàn.

### Skopeo: kiểm tra và di chuyển image

Skopeo làm việc trực tiếp với image ở registry và các nguồn lưu trữ khác mà không nhất thiết phải chạy container hoặc tải toàn bộ image vào daemon cục bộ. Các tác vụ thường gặp gồm inspect metadata, copy image giữa hai registry, đồng bộ tag và kiểm tra manifest.

Ví dụ sao chép một image giữa hai registry:

```bash
skopeo copy \
  docker://registry.example.com/team/api:1.4 \
  docker://harbor.example.com/team/api:1.4
```

Lệnh thực tế có thể cần thông tin xác thực hoặc tùy chọn TLS phù hợp. Skopeo giúp tách việc phân phối image khỏi việc chạy container.

### Registry: kho lưu trữ và phân phối image

Registry lưu manifest và các layer của image, hỗ trợ xác thực, phân quyền, tag, digest và chính sách lưu giữ. Có thể dùng registry công cộng hoặc tự vận hành như Harbor. Trong môi trường sản xuất, registry cần được cấu hình TLS, quyền truy cập tối thiểu, quét lỗ hổng, ký/xác minh image và quy trình quản lý vòng đời tag/digest.

### containerd và CRI-O: runtime cho nền tảng điều phối

**containerd** là runtime mức cao, quản lý vòng đời container và image. Nó có thể được sử dụng trực tiếp bởi công cụ như `nerdctl` hoặc được Docker Engine và Kubernetes tích hợp. **CRI-O** là runtime được thiết kế để tích hợp với Kubernetes thông qua Container Runtime Interface (CRI).

Kubernetes giao tiếp với runtime node thông qua CRI. Runtime mức cao như containerd hoặc CRI-O sau đó sử dụng OCI runtime mức thấp như `runc` hoặc `crun` để tạo container. Đây là lý do một cluster Kubernetes có thể chạy image được build bằng Docker hoặc Podman mà không cần chạy Docker Engine trên mỗi node.

Từ Kubernetes 1.24, dockershim tích hợp sẵn đã bị loại bỏ. Điều đó không làm image được build bằng Docker mất khả năng chạy trên Kubernetes; điều thay đổi là Kubernetes không còn dùng dockershim làm lớp tích hợp mặc định để nói chuyện với Docker Engine. Khả năng chạy image phụ thuộc vào định dạng image và runtime được cấu hình.

## 7. Bức tranh tổng thể: từ mã nguồn đến workload đang chạy

Một quy trình container thường kết hợp nhiều nhóm thành phần:

```mermaid
flowchart LR
    A[Source code] --> B[BuildKit hoac Buildah]
    B --> C[OCI image]
    C --> D[Registry]
    D --> E[Docker Engine hoac Podman]
    E --> F[containerd hoac lop quan ly tuong ung]
    F --> G[runc hoac crun]
    G --> H[Container process]
    I[Kubernetes hoac Swarm] -. dieu phoi .-> E
```

Sơ đồ là cách nhìn logic, không phải mọi sản phẩm đều có đúng chuỗi tiến trình giống nhau. Chẳng hạn Podman sử dụng libpod và có thể gọi OCI runtime mà không đi qua containerd trong luồng cục bộ thông thường. Với Kubernetes, kubelet giao tiếp với runtime qua CRI; runtime sau đó gọi OCI runtime theo kiến trúc của nó.

Có thể chia quy trình thành bốn giai đoạn:

1. **Build:** BuildKit hoặc Buildah đọc mã nguồn và Dockerfile/Containerfile, tạo image.
2. **Distribute:** image được đẩy lên registry; Skopeo có thể sao chép image giữa các registry.
3. **Run:** Docker Engine hoặc Podman tải image và yêu cầu lớp runtime tạo container trên host.
4. **Orchestrate:** khi cần quản lý nhiều node, Kubernetes hoặc Docker Swarm điều phối workload, còn runtime trên từng node thực hiện việc chạy container.

Network, storage, secret, policy bảo mật và monitoring là các năng lực chạy xuyên suốt những giai đoạn này. Chúng có thể do engine, plugin, hệ điều hành, registry, orchestrator hoặc công cụ bên ngoài cung cấp.

## 8. Chọn Docker, Podman hay công cụ khác?

Không có một lựa chọn phù hợp cho mọi nhóm. Hãy bắt đầu từ môi trường đích, cách nhóm phát triển, yêu cầu quyền hạn và những tích hợp đã tồn tại.

| Nhu cầu | Hướng lựa chọn có thể phù hợp |
|---|---|
| Nhóm đã chuẩn hóa quy trình quanh Docker Engine, Compose và Docker Desktop | Tiếp tục dùng Docker nếu đáp ứng yêu cầu vận hành và bảo mật |
| Muốn chạy container cục bộ không cần daemon quản lý thường trực | Cân nhắc Podman |
| Cần chạy rootless và nhóm container theo pod trên host | Podman là lựa chọn đáng xem xét; cũng đánh giá Docker Rootless mode nếu phù hợp |
| Cần build đa nền tảng, cache và quy trình build nâng cao | Đánh giá BuildKit/Buildx và khả năng tích hợp với pipeline |
| Cần build image theo cách tích hợp với Podman hoặc script Linux | Đánh giá Buildah |
| Cần sao chép image giữa registry hoặc kiểm tra manifest | Dùng Skopeo |
| Cần runtime cho Kubernetes | Đánh giá containerd hoặc CRI-O theo yêu cầu nền tảng |
| Cần triển khai và duy trì workload trên nhiều node | Chọn nền tảng orchestration như Kubernetes hoặc Docker Swarm; Docker/Podman đơn lẻ không thay thế lớp này |

Khi so sánh, nên thử một workload đại diện với các thao tác build, pull, run, inspect, logs, exec, network, volume, restart và shutdown. Kiểm tra cả rootless, tích hợp CI, registry riêng, chính sách bảo mật và cách giám sát. Một bài thử nhỏ có thể phát hiện khác biệt mà bảng tính năng không thể hiện.

## 9. Ví dụ thực hành: cùng một image trên Docker và Podman

Giả sử nhóm có image `registry.example.com/team/catalog:2.1`. Nếu image tuân thủ định dạng tương thích OCI hoặc định dạng Docker image được runtime hỗ trợ, nhóm có thể dùng Docker hoặc Podman để tải và chạy image đó.

```bash
# Tải image bằng Docker
docker pull registry.example.com/team/catalog:2.1

# Chạy image bằng Docker
docker run -d --name catalog -p 8080:8080 \
  registry.example.com/team/catalog:2.1

# Tải và chạy cùng image bằng Podman
podman pull registry.example.com/team/catalog:2.1
podman run -d --name catalog -p 8080:8080 \
  registry.example.com/team/catalog:2.1
```

Image giống nhau không có nghĩa cấu hình host giống nhau. Nếu ứng dụng yêu cầu volume, quyền truy cập file, cổng đặc quyền, network đặc biệt, device hoặc security option, cần xác minh cấu hình trên cả hai môi trường. Digest image giúp xác định chính xác nội dung được chạy khi cần tái lập kết quả.

Để kiểm tra image và digest, có thể dùng các lệnh như:

```bash
docker image inspect registry.example.com/team/catalog:2.1
podman image inspect registry.example.com/team/catalog:2.1
skopeo inspect docker://registry.example.com/team/catalog:2.1
```

Khi triển khai sản xuất, nên tham chiếu image bằng digest nếu quy trình yêu cầu bất biến nội dung. Tag như `latest` hoặc `2.1` có thể được cập nhật để trỏ sang nội dung khác tùy chính sách registry.

## 10. Những nhầm lẫn thường gặp

### Docker chỉ là một runtime

Docker là hệ sinh thái có CLI, Engine, API, daemon, tích hợp containerd, công cụ build và các tiện ích khác. `runc` mới là ví dụ về OCI runtime mức thấp được dùng trong nhiều cấu hình.

### Podman không có bất kỳ daemon hoặc tiến trình nền nào

Podman không cần daemon trung tâm thường trực cho thao tác cục bộ, nhưng container vẫn có tiến trình giám sát như conmon và runtime thực thi. Khi bật API service, Podman còn có tiến trình phục vụ yêu cầu từ client.

### OCI là tên gọi khác của Docker

OCI là tổ chức và bộ đặc tả mở. Docker và Podman là các hệ sinh thái công cụ có thể tuân thủ những đặc tả OCI để tăng khả năng tương tác.

### Image build bằng Docker chỉ chạy được trên Docker

Image theo OCI hoặc định dạng Docker image tương thích có thể chạy trên nhiều runtime. Khác biệt thường nằm ở định dạng được hỗ trợ, kiến trúc CPU/OS, cấu hình host, network, storage hoặc hành vi của công cụ quản lý.

### Podman tương thích Docker API nên mọi ứng dụng Docker đều hoạt động

Podman cung cấp lớp tương thích API cho nhiều use case, nhưng không bảo đảm mọi endpoint và hành vi Docker đều được triển khai giống hệt. Cần kiểm thử ứng dụng tích hợp cụ thể.

### containerd, CRI-O và runc là các công cụ cùng cấp

containerd và CRI-O là runtime mức cao tích hợp với các lớp quản lý hoặc Kubernetes. `runc` và `crun` là OCI runtime mức thấp thực hiện việc tạo container theo bundle và cấu hình. Chúng có thể phối hợp trong cùng một chuỗi thực thi.

## Tự kiểm tra

1. Khi chạy `docker run`, vai trò của Docker CLI, `dockerd`, containerd và `runc` khác nhau như thế nào?
2. Vì sao nói Podman daemonless nhưng vẫn có thể có tiến trình conmon và OCI runtime hoạt động?
3. OCI Image Specification, OCI Runtime Specification và OCI Distribution Specification chuẩn hóa những phần nào?
4. Nếu một image được build bằng Docker có định dạng tương thích OCI, điều gì vẫn cần kiểm tra trước khi chạy nó bằng Podman?
5. Trong Kubernetes, vì sao containerd hoặc CRI-O có thể được dùng thay cho Docker Engine mà vẫn chạy image được build từ Docker?
6. Khi một công cụ chỉ hỗ trợ Docker Engine API, Podman API service giúp ích gì và giới hạn tương thích nào cần lưu ý?

Khi phân biệt được lớp giao diện, engine, runtime mức cao, OCI runtime, builder, registry và orchestrator, người học có thể hiểu Docker và Podman như hai cách ghép các thành phần trong cùng một hệ sinh thái container mở rộng. Đây là nền tảng để lựa chọn công cụ và chẩn đoán vấn đề ở đúng lớp khi triển khai ứng dụng.
