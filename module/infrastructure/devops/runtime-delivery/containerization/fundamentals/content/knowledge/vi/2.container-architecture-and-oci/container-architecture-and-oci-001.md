# Vai trò của container engine, runtime, registry và công cụ dòng lệnh

## Bối cảnh và mục tiêu

Một ứng dụng chạy trong container thường đi qua nhiều thành phần: công cụ dòng lệnh nhận yêu cầu từ người dùng, container engine điều phối thao tác, runtime chuẩn bị môi trường cô lập và khởi chạy tiến trình, còn registry lưu trữ image để các máy có thể phân phối và sử dụng. Những thành phần này phối hợp với nhau nhưng đảm nhiệm các trách nhiệm khác nhau.

Trong hệ sinh thái container, Open Container Initiative (OCI) công bố các đặc tả chung cho image, môi trường thực thi và giao thức phân phối. Nhờ các hợp đồng này, image được đóng gói bằng một công cụ có thể được lưu trong registry và chạy bằng runtime tương thích khác, miễn là nền tảng và các điều kiện thực thi phù hợp.

Bài học thuộc chương **Kiến trúc hệ sinh thái container và các chuẩn OCI** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, vận hành và quản lý vòng đời container.

Sau bài học, người học có thể:

- Phân biệt container engine, runtime, registry và CLI theo trách nhiệm của từng thành phần.
- Giải thích luồng từ lệnh CLI đến tiến trình container đang chạy.
- Phân biệt runtime cấp cao với OCI runtime cấp thấp.
- Mô tả vai trò của các đặc tả OCI và cách chúng hỗ trợ khả năng tương thích.
- Chọn công cụ phù hợp cho thao tác phát triển, vận hành máy chủ hoặc tích hợp Kubernetes.

## Bức tranh tổng thể của hệ sinh thái container

Có thể hình dung một lần chạy container theo luồng tổng quát sau:

    Nhà phát triển hoặc hệ thống CI
                |
                v
       CLI: docker / podman / nerdctl
                |
                v
       Engine hoặc bộ quản lý container
                |
                +-----------> Registry (pull image)
                |
                v
       Runtime cấp cao: containerd / CRI-O
                |
                v
       Shim và OCI runtime: runc / crun
                |
                v
       Linux kernel
       - namespaces: cô lập góc nhìn tài nguyên
       - cgroups: giới hạn và theo dõi tài nguyên
       - mounts: thiết lập filesystem của container
                |
                v
       Tiến trình ứng dụng trong container

Đây là mô hình khái quát. Không phải sản phẩm nào cũng có đủ các tiến trình hoặc ranh giới thành phần giống nhau. Docker Engine thường dùng dockerd để điều phối và containerd để quản lý vòng đời container. Podman có kiến trúc daemonless trong chế độ cục bộ. Một số môi trường Kubernetes gọi trực tiếp runtime thông qua Container Runtime Interface (CRI), không đi qua Docker Engine.

Trong luồng trên, registry tham gia khi cần lấy hoặc đẩy image. Sau khi image đã có trên máy, runtime có thể tạo container mà không cần truy cập registry ở mỗi lần khởi chạy.

## Container engine: lớp điều phối thao tác container

**Container engine** là tên gọi chung cho lớp công cụ cung cấp giao diện và cơ chế quản lý image, container cùng các tài nguyên liên quan. OCI không định nghĩa một chuẩn riêng cho khái niệm engine. Vì vậy, phạm vi chức năng cụ thể phụ thuộc vào sản phẩm.

Một engine thường cung cấp các khả năng sau:

- Nhận yêu cầu tạo, chạy, dừng, xóa và quan sát container.
- Quản lý image cục bộ, thực hiện pull và push image đến registry.
- Cấu hình mạng, cổng, volume, biến môi trường và chính sách khởi chạy.
- Tích hợp bộ xây dựng image hoặc ủy quyền việc build cho một thành phần như BuildKit.
- Cung cấp API hoặc giao diện dòng lệnh để người dùng và hệ thống tự động hóa điều khiển.
- Kết nối với runtime để chuẩn bị và thực thi tiến trình container.

Engine giúp người dùng làm việc ở mức thao tác mong muốn. Người dùng có thể yêu cầu “chạy image này, mở cổng 8080 và gắn volume”, thay vì tự gọi từng thao tác hệ thống để tạo namespace, mount filesystem và cấu hình cgroups.

### Docker Engine

Docker Engine là một ví dụ phổ biến về container engine. Trong mô hình thông dụng, kiến trúc gồm:

- **Docker CLI**: chương trình dòng lệnh mà người dùng gọi bằng lệnh docker.
- **Docker daemon (dockerd)**: nhận yêu cầu qua Docker API và điều phối image, container, network, volume cùng các chức năng của engine.
- **containerd**: thành phần quản lý vòng đời container ở lớp runtime cấp cao.
- **OCI runtime**, thường là runc: được gọi để tạo môi trường thực thi và khởi chạy tiến trình container.

Khi người dùng chạy lệnh docker run, CLI gửi yêu cầu đến Docker Engine API. dockerd xử lý cấu hình, bảo đảm image sẵn có, chuẩn bị tài nguyên cần thiết rồi phối hợp với containerd. containerd tiếp tục gọi shim và OCI runtime phù hợp để khởi chạy tiến trình.

Docker Engine thường tích hợp quy trình build dựa trên BuildKit. Điều đó không có nghĩa chức năng build, engine và runtime là cùng một thành phần; chúng là các phần có thể được tích hợp hoặc thay thế riêng tùy kiến trúc.

### Podman

Podman là một công cụ quản lý container và image có giao diện dòng lệnh gần với Docker. Ở chế độ cục bộ, Podman có kiến trúc daemonless: lệnh podman làm việc trực tiếp với thư viện quản lý của nó và gọi OCI runtime khi cần. Cách tổ chức này giúp người dùng thao tác container mà không cần một daemon trung tâm thường trực như mô hình Docker Engine truyền thống.

Podman vẫn có thể cung cấp API service cho các trường hợp truy cập từ xa hoặc tích hợp. Vì vậy, “daemonless” mô tả cách vận hành mặc định ở chế độ cục bộ, không có nghĩa hệ sinh thái Podman không bao giờ có dịch vụ nền.

## Runtime: lớp thực hiện container

Từ “runtime” thường được dùng cho nhiều lớp khác nhau. Khi đọc tài liệu hoặc cấu hình hệ thống, cần xác định runtime đang nói đến thành phần quản lý vòng đời hay thành phần trực tiếp thiết lập môi trường thực thi.

### Runtime cấp cao

Runtime cấp cao quản lý vòng đời container và kết nối với các thành phần khác của hệ thống. Nó có thể đảm nhiệm việc tiếp nhận image, quản lý nội dung và snapshot filesystem, tạo cấu hình thực thi, theo dõi trạng thái container và gọi OCI runtime.

Hai ví dụ thường gặp:

- **containerd**: runtime cấp cao có thể được sử dụng độc lập hoặc làm thành phần bên dưới Docker Engine. Nó quản lý image, snapshot, container và task, đồng thời phối hợp với shim và OCI runtime để thực thi workload.
- **CRI-O**: runtime được thiết kế để tích hợp với Kubernetes thông qua CRI. CRI-O tập trung vào việc cung cấp chức năng cần thiết để Kubernetes tạo và quản lý container bằng các image tương thích OCI.

containerd và CRI-O không phải là hai OCI runtime cấp thấp. Chúng thường ủy quyền việc thiết lập container cho runc, crun hoặc một OCI runtime tương thích khác.

### OCI runtime cấp thấp

OCI runtime cấp thấp trực tiếp xử lý một **runtime bundle** theo OCI Runtime Specification. Bundle thường có filesystem root của container và file cấu hình config.json mô tả cách chạy tiến trình.

Các ví dụ phổ biến:

- **runc**: OCI runtime được sử dụng rộng rãi, đặc biệt trong các hệ thống dựa trên containerd.
- **crun**: OCI runtime khác, có thể được dùng thay cho runc trong những môi trường tương thích.

Khi được gọi, OCI runtime đọc cấu hình bundle và yêu cầu kernel thiết lập môi trường cho tiến trình, bao gồm:

- Namespace để cô lập góc nhìn về process, network, mount, IPC, hostname và các tài nguyên liên quan.
- Cgroups để áp dụng giới hạn và theo dõi mức sử dụng CPU, bộ nhớ cùng các tài nguyên được hỗ trợ.
- Mount để thiết lập root filesystem, các điểm gắn kết và những filesystem cần thiết.
- Danh tính người dùng, nhóm, capabilities, chính sách bảo mật và các thuộc tính thực thi được cấu hình.

OCI runtime không tự tạo ra một kernel riêng cho mỗi container. Container vẫn sử dụng kernel của máy chủ; runtime cấu hình các cơ chế cô lập mà kernel cung cấp.

### Vai trò của shim

Trong một số kiến trúc, đặc biệt là containerd, có thành phần **shim** nằm giữa runtime cấp cao và tiến trình container. Shim hỗ trợ quản lý tiến trình sau khi thao tác khởi tạo ban đầu hoàn tất, chuyển tiếp tín hiệu, thu thập trạng thái hoặc mã thoát và duy trì ranh giới quản lý giữa daemon với tiến trình container.

Việc có shim giúp vòng đời của container ít phụ thuộc trực tiếp vào vòng đời của tiến trình daemon quản lý. Chi tiết triển khai thay đổi theo phiên bản và loại runtime, nhưng có thể nhớ shim là lớp kết nối và quản lý tiến trình ở giữa containerd với workload.

## Registry: nơi lưu trữ và phân phối image

**Container registry** là dịch vụ lưu trữ và phân phối image. Registry cho phép một máy build image đẩy image lên, sau đó máy chủ triển khai hoặc máy phát triển khác tải image xuống.

Registry thường lưu:

- Manifest mô tả image và tham chiếu đến các thành phần của image.
- Image configuration chứa metadata như thông tin cấu hình mặc định khi chạy.
- Các layer dưới dạng blob.
- Manifest index khi image hỗ trợ nhiều nền tảng, chẳng hạn Linux/amd64 và Linux/arm64.

Registry cũng thường cung cấp xác thực, phân quyền truy cập, giao tiếp qua TLS, quản lý repository và các chính sách lưu giữ. Những tính năng như quét lỗ hổng, ký image hoặc kiểm soát chuỗi cung ứng có thể do registry, nền tảng bổ trợ hoặc công cụ tích hợp cung cấp; không nên giả định mọi registry đều hỗ trợ giống nhau.

Một số registry được sử dụng phổ biến:

- Docker Hub.
- GitHub Container Registry (GHCR).
- Amazon Elastic Container Registry (ECR).
- Azure Container Registry (ACR).
- Google Artifact Registry.
- Registry tự triển khai theo chuẩn OCI Distribution.

### Repository, tag và digest

Một image thường được tham chiếu theo dạng:

    registry.example.com/team/web:1.4.2

Trong đó:

- registry.example.com là địa chỉ registry.
- team/web là tên repository.
- 1.4.2 là tag.

Tag là nhãn dễ đọc và có thể được cập nhật để trỏ đến image khác. Vì vậy, cùng một tag có thể cho kết quả khác nhau tại hai thời điểm nếu quy trình phát hành cho phép ghi đè tag.

Digest là mã định danh nội dung, thường có dạng thuật toán và giá trị băm, ví dụ sha256:.... Khi tham chiếu image bằng digest, người vận hành xác định chính xác nội dung đã được băm thay vì phụ thuộc vào một tag có thể thay đổi. Trong triển khai cần tính tái lập và khả năng kiểm toán, digest giúp xác định image đã thực sự được sử dụng.

### Registry không chạy container

Registry chỉ lưu trữ và phân phối nội dung image. Registry không tạo namespace, không áp dụng cgroups và không khởi chạy tiến trình ứng dụng. Những việc đó thuộc trách nhiệm của engine và runtime trên máy chạy container.

Khi engine yêu cầu pull image, nó giao tiếp với registry để tải manifest và các blob cần thiết. Sau đó, runtime sử dụng image đã có trên máy để tạo filesystem và chạy container.

## Công cụ dòng lệnh: cách người dùng điều khiển hệ sinh thái

**Command-line interface (CLI)** là giao diện để người dùng hoặc script gửi yêu cầu đến engine, runtime hay registry. CLI không tự thực hiện toàn bộ chức năng container. Nó phân tích tham số, xác thực đầu vào và gọi API hoặc thành phần tương ứng.

Các công cụ có tên lệnh gần nhau nhưng phạm vi khác nhau:

| Công cụ | Vai trò chính | Trường hợp sử dụng |
|---|---|---|
| docker | CLI điều khiển Docker Engine | Build, pull, push, run, inspect và quản lý container trên máy dùng Docker Engine |
| podman | CLI quản lý container và image | Vận hành container theo mô hình daemonless ở chế độ cục bộ hoặc qua API service |
| nerdctl | CLI thân thiện với người dùng cho containerd | Thực hiện các thao tác container tương tự Docker trong môi trường containerd |
| ctr | CLI cấp thấp đi kèm containerd | Kiểm tra và gỡ lỗi các đối tượng containerd; không phải giao diện ưu tiên cho mọi workflow người dùng |
| crictl | CLI làm việc qua Container Runtime Interface | Kiểm tra pod, container và image trên node Kubernetes |
| buildah | Công cụ xây dựng image | Tạo image theo các workflow không phụ thuộc Docker daemon |
| skopeo | Công cụ kiểm tra và sao chép image | Xem metadata, copy hoặc đồng bộ image giữa các registry |

Cần phân biệt công cụ điều khiển với dịch vụ mà nó điều khiển. Ví dụ, crictl là CLI nói chuyện với CRI endpoint; nó không phải runtime. Tương tự, ctr là CLI để thao tác với containerd; bản thân ctr không thay thế daemon containerd.

### Một số lệnh Docker thường gặp

Các lệnh sau minh họa một workflow phổ biến. Tên registry và repository chỉ là ví dụ, cần thay bằng giá trị của môi trường thực tế.

    # Xây dựng image từ Dockerfile trong thư mục hiện tại
    docker build -t ghcr.io/acme/web:1.4.2 .

    # Đăng nhập registry
    docker login ghcr.io

    # Đẩy image lên registry
    docker push ghcr.io/acme/web:1.4.2

    # Tải image về máy chạy
    docker pull ghcr.io/acme/web:1.4.2

    # Tạo và chạy container
    docker run -d \
      --name web \
      -p 8080:8080 \
      --memory=512m \
      --cpus=1 \
      ghcr.io/acme/web:1.4.2

    # Xem container và log
    docker ps
    docker logs web

    # Dừng container
    docker stop web

Trong ví dụ này, CLI chuyển yêu cầu đến Docker Engine. Engine xử lý việc lấy image và cấu hình container, rồi phối hợp với runtime để khởi chạy tiến trình. Các tham số cổng và tài nguyên là cấu hình được chuyển qua engine đến những lớp thực thi phù hợp.

## Các chuẩn OCI tạo nên khả năng tương thích

Open Container Initiative duy trì các đặc tả giúp những công cụ khác nhau có thể trao đổi image và phối hợp trong quá trình thực thi. Ba đặc tả quan trọng cần phân biệt là Image, Runtime và Distribution.

| Đặc tả | Chuẩn hóa điều gì? | Ví dụ về nội dung |
|---|---|---|
| OCI Image Specification | Cấu trúc và định dạng image | Manifest, configuration, layer, image layout |
| OCI Runtime Specification | Cách mô tả môi trường thực thi container | Runtime bundle, config.json, process, mounts, namespaces và cấu hình nền tảng |
| OCI Distribution Specification | API phân phối nội dung image và artifact | Trao đổi manifest và blob giữa client với registry |

### OCI Image Specification

Image được biểu diễn bằng manifest tham chiếu đến configuration và các layer. Configuration chứa thông tin như kiến trúc, hệ điều hành, lịch sử build và cấu hình mặc định của container. Các layer biểu diễn những thay đổi filesystem theo từng lớp.

Cấu trúc theo lớp cho phép nhiều image dùng chung các layer giống nhau. Khi tải image, engine hoặc runtime có thể chỉ cần lấy những blob chưa có trong kho nội dung cục bộ. Với image đa nền tảng, một index có thể tham chiếu đến manifest riêng cho từng kiến trúc.

### OCI Runtime Specification

Runtime Specification mô tả cấu hình để một runtime tạo và chạy container. Runtime bundle là đầu vào của OCI runtime; trong đó file config.json mô tả tiến trình, root filesystem, mount, namespace, giới hạn tài nguyên và các thiết lập liên quan.

Đặc tả này tạo ra hợp đồng chung giữa thành phần chuẩn bị bundle và thành phần thực thi. Một engine hoặc runtime cấp cao có thể tạo bundle, rồi giao cho runc hoặc crun xử lý nếu hai bên tương thích.

### OCI Distribution Specification

Distribution Specification mô tả giao thức API để client và registry trao đổi manifest cùng blob. Nhờ đó, công cụ build, engine và registry khác nhà cung cấp có thể trao đổi image theo một giao diện chung.

OCI không quy định một container engine duy nhất, cũng không bắt buộc mọi CLI phải có cùng cú pháp. Các đặc tả chuẩn hóa những phần giao tiếp và định dạng cốt lõi; sản phẩm vẫn có thể khác nhau về API quản trị, giao diện, chính sách bảo mật hoặc tính năng mở rộng.

## Luồng hoàn chỉnh: từ build đến container đang chạy

Xét một nhóm phát triển đóng gói ứng dụng web và triển khai lên máy chủ.

**Bước 1: Xây dựng image.** Nhà phát triển đặt Dockerfile cùng mã nguồn và chạy lệnh build. Công cụ build tạo filesystem theo layer, metadata và manifest của image. Engine lưu image trong kho nội dung cục bộ.

**Bước 2: Đẩy image lên registry.** CLI yêu cầu engine đăng nhập và push image. Client gửi manifest cùng các blob còn thiếu đến registry. Registry lưu nội dung và trả về thông tin tham chiếu image.

**Bước 3: Máy triển khai tải image.** Trên máy đích, engine hoặc runtime cấp cao pull image từ registry. Manifest cho biết các blob cần thiết; nội dung được tải và lưu vào kho cục bộ. Nếu image có nhiều kiến trúc, client chọn manifest phù hợp với nền tảng đích.

**Bước 4: Chuẩn bị container.** Engine chuyển cấu hình chạy đến runtime cấp cao. Runtime cấp cao chuẩn bị snapshot filesystem và runtime bundle, rồi gọi shim cùng OCI runtime theo kiến trúc của sản phẩm.

**Bước 5: Kernel thiết lập môi trường cô lập.** OCI runtime cấu hình namespace, cgroups, mount và các thuộc tính bảo mật theo bundle. Sau đó, runtime khởi chạy tiến trình được khai báo trong cấu hình image hoặc được ghi đè bởi lệnh chạy.

**Bước 6: Theo dõi vòng đời.** Engine và runtime ghi nhận trạng thái, hỗ trợ xem log, gửi tín hiệu, dừng hoặc xóa container. Khi container bị xóa, dữ liệu trong writable layer của container có thể mất; dữ liệu cần lưu lâu dài nên đặt trong volume hoặc hệ thống lưu trữ bên ngoài.

Luồng này cho thấy mỗi thành phần có một ranh giới trách nhiệm. Registry phân phối nội dung; CLI chuyển yêu cầu; engine điều phối; runtime chuẩn bị và thực thi; kernel cung cấp cơ chế cô lập và quản lý tài nguyên.

## Runtime trong Kubernetes

Trong Kubernetes, kubelet cần một giao diện thống nhất để yêu cầu runtime tạo và quản lý workload. Giao diện đó là **Container Runtime Interface (CRI)**.

Luồng khái quát:

    kubelet
       |
       | CRI (gRPC)
       v
    containerd hoặc CRI-O
       |
       v
    shim / OCI runtime (ví dụ runc)
       |
       v
    Linux kernel

CRI là hợp đồng giao tiếp giữa kubelet và runtime. containerd có thể cung cấp CRI plugin; CRI-O được xây dựng để triển khai giao diện này. Runtime sau đó sử dụng OCI runtime để thực thi container.

Docker Engine là một container engine phổ biến, nhưng kubelet không sử dụng Docker CLI để quản lý từng container. Các phiên bản Kubernetes hiện đại thường kết nối với runtime hỗ trợ CRI như containerd hoặc CRI-O. Nếu một môi trường cần dùng Docker Engine làm backend cho kubelet, nó cần lớp adapter tương thích CRI, chẳng hạn cri-dockerd.

Không nên nhầm CRI với OCI:

- CRI định nghĩa cách kubelet yêu cầu runtime thực hiện các thao tác phục vụ Kubernetes.
- OCI Runtime Specification định nghĩa cấu hình và hành vi của OCI runtime khi tạo container.
- OCI Image Specification định nghĩa định dạng image được phân phối và sử dụng.

Các chuẩn này bổ trợ cho nhau ở những ranh giới khác nhau.

## Chọn công cụ theo nhu cầu

- **Phát triển trên máy cá nhân:** Docker Engine và Docker CLI có workflow quen thuộc, tài liệu phong phú và phù hợp để học build, run, network, volume.
- **Môi trường ưu tiên Podman:** Podman cung cấp CLI quen thuộc và chế độ daemonless cục bộ; phù hợp khi muốn quản lý container mà không phụ thuộc daemon trung tâm thường trực.
- **Node Kubernetes:** containerd hoặc CRI-O thường đảm nhiệm giao tiếp CRI và quản lý workload. Dùng crictl để kiểm tra trạng thái qua CRI; dùng ctr hoặc nerdctl khi cần thao tác trực tiếp với containerd.
- **Pipeline build và phân phối image:** Buildah hỗ trợ xây dựng image; Skopeo hỗ trợ kiểm tra và sao chép image giữa các registry. Có thể kết hợp chúng với hệ thống CI/CD.
- **Vận hành registry:** chọn dịch vụ phù hợp với yêu cầu xác thực, phân quyền, lưu trữ, vùng triển khai, khả năng kiểm toán và chính sách vòng đời image.

Dù chọn bộ công cụ nào, cần xác định rõ ai chịu trách nhiệm build, ai quản lý image, ai điều phối vòng đời container và OCI runtime nào thực sự khởi chạy tiến trình.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Engine và runtime là một | Engine điều phối trải nghiệm quản lý; runtime thực hiện các bước quản lý và khởi chạy container. Một sản phẩm có thể tích hợp nhiều lớp. |
| containerd là OCI runtime cấp thấp | containerd là runtime cấp cao; nó thường gọi runc hoặc crun để thực thi container. |
| Registry chạy ứng dụng | Registry chỉ lưu và phân phối image; container chạy trên máy có engine/runtime. |
| CLI tự cô lập tiến trình | CLI gửi yêu cầu đến engine, runtime hoặc API; kernel và runtime mới thiết lập môi trường thực thi. |
| OCI chuẩn hóa toàn bộ Docker hoặc Podman | OCI chuẩn hóa định dạng image, môi trường runtime và giao thức phân phối; không chuẩn hóa toàn bộ lệnh CLI hay API quản trị của từng engine. |
| Cùng image luôn chạy giống hệt ở mọi nơi | Khả năng tương thích còn phụ thuộc kiến trúc CPU, hệ điều hành, kernel, quyền, cấu hình runtime và tài nguyên được cung cấp. |

Khi một image chạy được trên máy phát triển nhưng thất bại trên máy triển khai, cần kiểm tra ít nhất kiến trúc CPU và hệ điều hành của image, digest thực tế đã tải, cấu hình runtime, quyền truy cập, mount và các giới hạn tài nguyên. Việc cùng tuân theo OCI giúp giảm khác biệt về định dạng và giao tiếp, nhưng không loại bỏ mọi khác biệt giữa môi trường.

## Ghi nhớ

Container engine cung cấp lớp điều phối để người dùng quản lý image và container. Runtime cấp cao như containerd hoặc CRI-O quản lý vòng đời và kết nối với hệ thống điều phối; OCI runtime như runc hoặc crun thiết lập môi trường thực thi dựa trên cấu hình OCI và cơ chế của kernel. Registry lưu trữ, phân phối image; CLI là giao diện để người dùng hoặc pipeline gửi yêu cầu đến các thành phần đó.

Ba đặc tả OCI cần nhớ theo đúng vai trò: **Image** định nghĩa cấu trúc image, **Runtime** định nghĩa cấu hình và môi trường thực thi, còn **Distribution** định nghĩa giao thức trao đổi image với registry. Khi phân biệt được các ranh giới này, người học có thể đọc sơ đồ triển khai, lựa chọn công cụ và xử lý sự cố container một cách có hệ thống.
