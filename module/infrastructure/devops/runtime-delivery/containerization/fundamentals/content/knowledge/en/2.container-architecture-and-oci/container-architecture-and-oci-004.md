# Phân biệt công cụ build image với runtime chạy container

## Bối cảnh và mục tiêu

Trong quy trình container hóa, **build image** và **chạy container** là hai công việc nối tiếp nhau nhưng có mục tiêu và công cụ khác nhau. Công cụ build nhận mã nguồn, Dockerfile hoặc một bộ đặc tả build để tạo ra image có thể phân phối. Runtime nhận image đã có, chuẩn bị filesystem và môi trường cô lập, rồi khởi chạy tiến trình ứng dụng.

Sự khác biệt này rất quan trọng khi thiết kế pipeline CI/CD, chọn công cụ cho máy phát triển hoặc node Kubernetes, và xử lý lỗi. Một image build thành công chưa chắc chạy được trên mọi máy; một runtime có thể chạy image tương thích OCI nhưng không có nghĩa nó chịu trách nhiệm biên dịch mã nguồn hay tạo image.

Bài học thuộc chương **Kiến trúc hệ sinh thái container và các chuẩn OCI** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích đầu vào, đầu ra và trách nhiệm của công cụ build image.
- Giải thích runtime cần làm gì để tạo và chạy container từ image.
- Phân biệt BuildKit, Buildah, Docker Buildx với containerd, CRI-O, runc và crun.
- Mô tả vì sao một số công cụ build có thể dùng môi trường cô lập hoặc runtime ở bên dưới mà vẫn không phải là runtime chạy ứng dụng.
- Theo dõi luồng từ mã nguồn đến image trong registry rồi đến tiến trình container.
- Chọn đúng lớp công cụ khi xử lý lỗi build, lỗi phân phối image hoặc lỗi khởi chạy container.

## Hai giai đoạn với hai đầu ra khác nhau

Có thể bắt đầu bằng cách nhìn vào đầu ra của từng giai đoạn:

    Mã nguồn + Dockerfile + build context
                    |
                    v
            Công cụ build image
                    |
                    v
          Image gồm manifest, config,
                các filesystem layer
                    |
                    v
                 Registry
                    |
                    v
          Máy triển khai tải image
                    |
                    v
          Engine / runtime cấp cao
                    |
                    v
           OCI runtime + kernel
                    |
                    v
           Tiến trình ứng dụng chạy

**Build image** tạo ra một artifact bất biến theo nội dung: image gồm manifest, cấu hình và các layer filesystem. Artifact này có thể được gắn tag, định danh bằng digest, lưu trong registry và chuyển giữa các môi trường.

**Run container** sử dụng image để tạo một môi trường thực thi trên máy cụ thể. Runtime chuẩn bị root filesystem, mount, namespace, cgroups và các thiết lập bảo mật, sau đó khởi chạy tiến trình được cấu hình.

| Tiêu chí | Build image | Run container |
|---|---|---|
| Mục tiêu | Đóng gói ứng dụng thành image | Tạo môi trường cô lập và chạy tiến trình |
| Đầu vào chính | Mã nguồn, build context, Dockerfile hoặc build definition, tham số build | Image, cấu hình container, lệnh chạy và tài nguyên máy |
| Đầu ra | Image manifest, configuration và layer | Container/task và tiến trình đang chạy hoặc đã kết thúc |
| Công việc điển hình | Cài dependency, biên dịch, đóng gói file, tạo layer | Chuẩn bị rootfs, mount, namespace, cgroups, khởi chạy process |
| Công cụ tiêu biểu | BuildKit, Docker Buildx, Buildah, Buildpacks | containerd, CRI-O, runc, crun; thường được điều phối qua engine |
| Thời điểm chính | Trong giai đoạn phát triển hoặc CI | Khi triển khai hoặc chạy ứng dụng |
| Lỗi thường gặp | Sai build context, thiếu dependency, lỗi biên dịch, cache sai, sai nền tảng | Sai entrypoint, thiếu biến môi trường, thiếu quyền, mount lỗi, thiếu tài nguyên |

Hai giai đoạn liên kết qua image. Runtime không cần mã nguồn hay Dockerfile để chạy một image đã được tạo đúng cách; công cụ build cũng không cần giữ tiến trình ứng dụng hoạt động sau khi đã xuất image.

## Công cụ build image làm những việc gì?

Công cụ build image biến một tập đầu vào thành image theo định dạng có thể phân phối. Tùy công cụ, đầu vào có thể gồm:

- **Build context:** tập file được gửi hoặc cung cấp cho builder, thường là thư mục dự án.
- **Dockerfile hoặc build definition:** mô tả các bước tạo filesystem và cấu hình image.
- **Build arguments và biến môi trường build:** tham số điều chỉnh quy trình build.
- **Base image:** image nền dùng làm điểm bắt đầu cho một stage.
- **Thông tin nền tảng:** hệ điều hành và kiến trúc đích, chẳng hạn linux/amd64 hoặc linux/arm64.
- **Thông tin xác thực và nguồn dependency:** quyền truy cập registry hoặc kho package cần thiết trong quá trình build.

Builder thực hiện các bước như đọc build definition, phân tích phụ thuộc giữa các bước, lấy base image, chạy lệnh build, tạo snapshot filesystem, tính toán cache và xuất image. Đầu ra thường gồm manifest, image configuration và các layer dạng blob theo định dạng tương thích Docker hoặc OCI.

### Dockerfile và các bước build

Ví dụ Dockerfile cho một ứng dụng Java:

    # Stage build: biên dịch ứng dụng
    FROM maven:3.9-eclipse-temurin-21 AS build
    WORKDIR /workspace

    COPY pom.xml .
    RUN mvn -q -DskipTests dependency:go-offline

    COPY src ./src
    RUN mvn -q -DskipTests package

    # Stage runtime: chỉ đóng gói artifact cần để chạy
    FROM eclipse-temurin:21-jre
    WORKDIR /app

    COPY --from=build /workspace/target/app.jar app.jar
    USER 10001
    EXPOSE 8080
    ENTRYPOINT ["java", "-jar", "/app/app.jar"]

Dockerfile mô tả cách tạo image qua hai stage. Stage build có Maven và JDK để biên dịch ứng dụng. Stage cuối dùng JRE và chỉ sao chép file JAR cần thiết. Builder tạo image cuối cùng từ stage runtime; các công cụ biên dịch và file tạm của stage build không cần xuất hiện trong filesystem cuối.

Lệnh build có thể được gọi như sau:

    docker build -t registry.example.com/team/app:1.0.0 .

Dấu chấm cuối lệnh chỉ định build context là thư mục hiện tại. Docker CLI nhận lệnh và chuyển yêu cầu đến builder được cấu hình, thường là BuildKit thông qua Docker Buildx trong các môi trường hiện đại. Kết quả là image mang tag registry.example.com/team/app:1.0.0.

### Layer và cache

Builder thường chia các thay đổi filesystem thành những layer. Các bước build có thể được cache khi đầu vào liên quan không đổi. Ví dụ, sao chép file khai báo dependency trước khi sao chép toàn bộ mã nguồn giúp builder tái sử dụng layer tải dependency khi chỉ có mã nguồn thay đổi.

Cache có thể được lưu cục bộ hoặc xuất/nhập giữa các lần build tùy công cụ và cấu hình. Cache làm giảm thời gian build, nhưng không nên coi cache là nguồn chân lý cho tính đúng đắn. Khi build không tái lập hoặc có dấu hiệu sử dụng dữ liệu cũ, cần xem xét cache key, build arguments, dependency không khóa phiên bản và nguồn dữ liệu bên ngoài.

### Multi-stage build và đa nền tảng

Multi-stage build tách môi trường biên dịch khỏi môi trường chạy cuối. Cách này thường giúp image nhỏ hơn và giảm số công cụ không cần thiết có mặt trong image phát hành.

Với image đa nền tảng, builder có thể tạo manifest index tham chiếu đến các image dành cho nhiều kiến trúc. Ví dụ:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      -t registry.example.com/team/app:1.0.0 \
      --push .

Builder cần có worker phù hợp hoặc cơ chế giả lập để thực hiện các bước build cho nền tảng đích. Việc tạo được image cho một kiến trúc không tự đảm bảo ứng dụng chạy được trên kiến trúc khác; dependency native, binary, base image và cấu hình phải tương thích.

## Các công cụ build image phổ biến

### BuildKit và Docker Buildx

**BuildKit** là backend build image có kiến trúc hỗ trợ cache, thực thi song song, build graph, secret mount, SSH mount và xuất image theo nhiều định dạng. Nó hiểu Dockerfile thông qua frontend tương ứng và có thể được tích hợp vào nhiều workflow.

**Docker Buildx** là plugin CLI cung cấp giao diện cho các chức năng build của BuildKit. Các lệnh như docker buildx build cho phép chọn builder, nền tảng, cache, output và nơi đẩy image.

Ví dụ:

    # Xem các builder đã cấu hình
    docker buildx ls

    # Tạo và sử dụng một builder
    docker buildx create --name ci-builder --use

    # Build và tải image vào kho image cục bộ của Docker
    docker buildx build --load -t demo-web:dev .

    # Build và đẩy image trực tiếp lên registry
    docker buildx build --push \
      -t registry.example.com/team/demo-web:1.0 \
      .

Một điểm cần hiểu là BuildKit có thể chạy build step trong worker hoặc môi trường thực thi được cô lập. Một số loại worker dựa trên OCI runtime hoặc containerd để thực hiện lệnh RUN. Điều đó phục vụ quá trình tạo image: các tiến trình trong build sandbox là tiến trình tạm thời của bước build. Chúng không phải container ứng dụng cuối cùng được triển khai để phục vụ người dùng.

### Buildah

**Buildah** là công cụ xây dựng và thao tác image container, hỗ trợ quy trình build theo Dockerfile hoặc thao tác từng bước với filesystem và cấu hình image. Buildah có thể hoạt động mà không cần Docker daemon.

Ví dụ:

    # Build image từ Containerfile hoặc Dockerfile
    buildah bud -t localhost/demo-web:dev .

    # Xem image cục bộ
    buildah images

    # Đẩy image lên registry
    buildah push localhost/demo-web:dev \
      docker://registry.example.com/team/demo-web:dev

Buildah tập trung vào việc tạo và thao tác image. Việc một workflow build dùng namespace, mount hoặc môi trường thực thi tạm thời không biến Buildah thành runtime chạy ứng dụng.

Podman cung cấp lệnh podman build với workflow tương tự Docker. Trong hệ sinh thái Podman, chức năng build dựa trên các thành phần của Buildah. Người dùng có thể dùng Podman để build image và cũng có thể dùng Podman để tạo, chạy, dừng container; hai lệnh thuộc hai giai đoạn khác nhau dù nằm trong cùng một CLI.

### Buildpacks

**Cloud Native Buildpacks** cung cấp cách biến mã nguồn thành image thông qua builder và buildpack. Buildpack phát hiện ngôn ngữ, cài dependency, biên dịch hoặc chuẩn bị ứng dụng, sau đó tạo image theo quy ước của nền tảng.

Ví dụ với Pack CLI:

    pack build registry.example.com/team/web:1.0 \
      --builder paketobuildpacks/builder-jammy-base

Buildpacks hữu ích khi muốn giảm việc tự viết Dockerfile và chuẩn hóa quy trình build theo ngôn ngữ hoặc framework. Đầu ra vẫn là image; để chạy ứng dụng từ image đó, hệ thống triển khai vẫn cần engine/runtime thích hợp.

### Phân biệt công cụ build với công cụ phân phối image

Một số công cụ làm việc với image nhưng không phải builder và cũng không phải runtime. Ví dụ, **Skopeo** có thể inspect, copy hoặc đồng bộ image giữa các registry mà không cần khởi chạy container ứng dụng.

Các thao tác thường gặp:

- Build: tạo image từ mã nguồn và build definition.
- Push: gửi image đã tạo lên registry.
- Pull: tải image từ registry về máy.
- Copy: sao chép image giữa các kho hoặc định dạng được hỗ trợ.
- Run: tạo và khởi chạy container từ image.

Không nên gọi mọi công cụ thao tác với image là công cụ build. Cần nhìn vào đầu vào, đầu ra và trách nhiệm chính của công cụ.

## Runtime chạy container làm những việc gì?

Runtime chạy container sử dụng image có sẵn để thiết lập môi trường thực thi. Tùy kiến trúc, công việc được chia giữa container engine, runtime cấp cao và OCI runtime cấp thấp.

### Container engine điều phối

Container engine cung cấp giao diện quản lý và điều phối thao tác. Ví dụ, Docker Engine nhận yêu cầu từ Docker CLI qua Docker API, quản lý image, network, volume và phối hợp với containerd. Podman cung cấp CLI để quản lý image và container, có thể vận hành cục bộ theo kiến trúc daemonless.

Engine thường xử lý các cấu hình mà người vận hành khai báo như tên container, cổng, biến môi trường, volume, restart policy và giới hạn tài nguyên. Engine chuyển các yêu cầu phù hợp đến runtime và các thành phần hệ thống.

### Runtime cấp cao quản lý vòng đời

**containerd** và **CRI-O** là các ví dụ về runtime cấp cao thường gặp:

- **containerd** quản lý image, snapshot filesystem, container và task. Nó phối hợp với shim và OCI runtime để khởi chạy tiến trình.
- **CRI-O** được thiết kế để tích hợp với Kubernetes qua Container Runtime Interface (CRI), quản lý việc tạo và vận hành container cho workload do kubelet điều khiển.

Runtime cấp cao không đồng nghĩa với công cụ build. Nó có thể pull image từ registry và chuẩn bị nội dung image để chạy, nhưng pull image chỉ là lấy artifact đã tồn tại; đó không phải là build image từ mã nguồn.

### OCI runtime cấp thấp tạo môi trường thực thi

**runc** và **crun** là các ví dụ về OCI runtime cấp thấp. Chúng nhận runtime bundle theo OCI Runtime Specification, thường gồm root filesystem và file config.json, rồi yêu cầu kernel thiết lập môi trường cho tiến trình.

Các thiết lập có thể gồm:

- Namespace để cô lập góc nhìn về process, network, mount, IPC, hostname và những tài nguyên liên quan.
- Cgroups để giới hạn và theo dõi CPU, bộ nhớ cùng các tài nguyên được hỗ trợ.
- Mount để thiết lập root filesystem, filesystem ảo và các volume được gắn vào.
- User, group, capabilities, seccomp, Linux Security Modules và các thuộc tính bảo mật khác theo cấu hình.
- Lệnh, đối số, biến môi trường và thư mục làm việc của tiến trình.

Runtime không tạo một kernel riêng cho container. Tiến trình container dùng kernel của máy chủ và được cô lập bằng các cơ chế kernel cung cấp.

### Runtime bundle và image không phải cùng một thứ

Image là artifact được đóng gói và phân phối. Runtime bundle là cấu trúc đầu vào mà OCI runtime sử dụng để tạo một container cụ thể. Engine hoặc runtime cấp cao chuẩn bị root filesystem từ image, kết hợp cấu hình chạy, mount và các thiết lập theo yêu cầu rồi tạo bundle.

Vì vậy, không nên hiểu rằng OCI runtime nhận nguyên một Dockerfile để chạy. Dockerfile thuộc giai đoạn build. OCI runtime làm việc với cấu hình thực thi và root filesystem đã được chuẩn bị.

## Vì sao công cụ build đôi khi sử dụng runtime?

Đây là điểm dễ gây nhầm lẫn. Trong lúc build, các lệnh như RUN apt-get install, RUN mvn package hoặc RUN npm ci cần được thực thi. Builder phải cung cấp một môi trường có filesystem, process và các quyền cần thiết để những lệnh đó chạy.

Tùy kiến trúc, builder có thể:

- Dùng worker riêng với cơ chế snapshot filesystem.
- Tạo sandbox hoặc môi trường cô lập cho từng build step.
- Dùng containerd, OCI runtime hoặc các cơ chế kernel để thực thi lệnh trong build.
- Chạy build step trong môi trường máy ảo hoặc worker từ xa.

Các tiến trình này phục vụ việc **tạo artifact**. Khi build step kết thúc, builder ghi nhận thay đổi filesystem vào snapshot/layer và tiếp tục bước kế tiếp. Sau cùng, builder xuất image. Các build sandbox có vòng đời riêng, không phải container ứng dụng cuối cùng.

Ngược lại, runtime triển khai sử dụng image đã tạo, chuẩn bị môi trường chạy và giữ tiến trình ứng dụng hoạt động theo vòng đời container. Runtime có thể tạo container từ cùng image nhiều lần với cấu hình, mạng, volume và giới hạn tài nguyên khác nhau.

| Câu hỏi | Builder | Runtime |
|---|---|---|
| Có thể thực thi lệnh shell không? | Có, để thực hiện build step như RUN | Có, để chạy lệnh ứng dụng được cấu hình |
| Có thể dùng namespace hoặc cgroups không? | Có thể, để cô lập build sandbox | Có, để cô lập và quản lý container chạy ứng dụng |
| Có thể gọi OCI runtime không? | Một số kiến trúc có thể dùng làm backend cho build worker | Có, thường để tạo tiến trình container |
| Kết quả chính là gì? | Image mới hoặc artifact build | Container/task và tiến trình ứng dụng |
| Tiến trình có mục đích gì? | Tạo filesystem và artifact | Cung cấp chức năng của ứng dụng khi triển khai |

Sự trùng nhau ở một số cơ chế hệ thống không làm thay đổi trách nhiệm của công cụ. Một builder có thể dùng runtime để thực thi lệnh build, nhưng kết quả mà builder chịu trách nhiệm tạo ra vẫn là image.

## Luồng hoàn chỉnh từ mã nguồn đến ứng dụng chạy

Giả sử nhóm phát triển cần phát hành ứng dụng web.

**Bước 1: Chuẩn bị nguồn.** Mã nguồn, Dockerfile, file cấu hình build và dependency được đưa vào repository. Pipeline xác định build context và các tham số cần thiết.

**Bước 2: Build image.** CI gọi BuildKit thông qua Docker Buildx hoặc dùng Buildah. Builder đọc Dockerfile, lấy base image, chạy các build step, tạo snapshot và cache, sau đó xuất image.

**Bước 3: Định danh và phân phối.** Pipeline gắn tag phát hành, có thể lấy digest của image, rồi push manifest và blob lên registry. Registry lưu artifact để các môi trường khác tải về.

**Bước 4: Chọn image trên máy đích.** Máy triển khai pull image theo tag hoặc digest. Với image đa nền tảng, client chọn manifest phù hợp với kiến trúc máy đích.

**Bước 5: Tạo container.** Người vận hành hoặc hệ thống điều phối gửi yêu cầu run. Engine/runtime cấp cao chuẩn bị root filesystem và cấu hình chạy, rồi gọi OCI runtime để thiết lập namespace, cgroups, mount và khởi chạy tiến trình.

**Bước 6: Theo dõi và quản lý.** Runtime cùng engine theo dõi trạng thái tiến trình, phục vụ việc xem log, gửi tín hiệu, dừng, khởi động lại hoặc xóa container theo chính sách của hệ thống.

Một ví dụ với Docker:

    # Giai đoạn build: tạo image
    docker buildx build \
      -t registry.example.com/team/web:1.0.0 \
      --push .

    # Giai đoạn triển khai: tạo và chạy container từ image
    docker run -d \
      --name web \
      -p 8080:8080 \
      --memory=512m \
      --cpus=1 \
      registry.example.com/team/web:1.0.0

Lệnh docker buildx build gọi builder để tạo và đẩy image. Lệnh docker run yêu cầu Docker Engine tạo container từ image đó. Hai lệnh có thể cùng xuất hiện trong một pipeline nhưng thực hiện hai trách nhiệm khác nhau.

Với Podman, workflow tương ứng có thể là:

    # Build image
    podman build -t localhost/web:1.0.0 .

    # Run container
    podman run -d \
      --name web \
      -p 8080:8080 \
      localhost/web:1.0.0

Việc cùng một CLI cung cấp cả build và run không có nghĩa builder và runtime là một thành phần. CLI là giao diện; mỗi lệnh gọi đến phần chức năng phù hợp bên dưới.

## Mối liên hệ với các chuẩn OCI

Các chuẩn OCI giúp tách biệt định dạng artifact và hợp đồng thực thi:

| Chuẩn | Gắn với giai đoạn nào? | Vai trò |
|---|---|---|
| OCI Image Specification | Đầu ra build và đầu vào phân phối/chạy | Định nghĩa cấu trúc image gồm manifest, configuration và layer |
| OCI Distribution Specification | Phân phối image | Định nghĩa giao thức client trao đổi manifest và blob với registry |
| OCI Runtime Specification | Tạo và chạy container | Định nghĩa runtime bundle và cấu hình thực thi mà OCI runtime xử lý |

Builder có thể xuất image theo định dạng OCI hoặc định dạng Docker tương thích. Registry phân phối manifest và blob theo giao thức được hỗ trợ. Runtime cấp cao chuẩn bị môi trường và gọi OCI runtime với bundle tương ứng.

OCI không bắt buộc mọi builder, engine hay runtime phải đến từ cùng một nhà cung cấp. Miễn là định dạng và giao thức tương thích, image có thể được tạo bằng công cụ này, lưu ở registry khác và chạy trên runtime khác. Khả năng tương thích thực tế vẫn phụ thuộc kiến trúc CPU, hệ điều hành, kernel, cấu hình bảo mật và các tính năng mà môi trường hỗ trợ.

## Runtime trong Kubernetes

Trong Kubernetes, kubelet giao tiếp với runtime thông qua **Container Runtime Interface (CRI)**. Runtime hỗ trợ CRI như containerd hoặc CRI-O tiếp nhận yêu cầu tạo pod sandbox, tạo container, dừng và xóa container theo vòng đời workload.

Luồng khái quát:

    Developer / CI
         |
         v
    BuildKit hoặc Buildah
         |
         v
    OCI-compatible image
         |
         v
    Registry
         |
         v
    kubelet -- CRI --> containerd hoặc CRI-O
                            |
                            v
                       shim / runc
                            |
                            v
                       Linux kernel
                            |
                            v
                    Container process

Kubernetes không yêu cầu kubelet build image. Image cần được tạo và đưa lên registry trước khi workload tham chiếu đến nó. kubelet yêu cầu runtime tải image nếu cần và tạo container từ image đó.

Cần phân biệt:

- BuildKit hoặc Buildah tạo image.
- Registry lưu trữ và phân phối image.
- CRI là giao diện giữa kubelet và runtime.
- containerd hoặc CRI-O quản lý vòng đời container và đáp ứng CRI.
- runc hoặc crun thực thi cấu hình container theo OCI Runtime Specification.

Một node Kubernetes có thể dùng containerd hoặc CRI-O để chạy workload mà không cần Docker Engine. Công cụ build trong pipeline CI có thể là BuildKit, Buildah hoặc dịch vụ build khác; builder không nhất thiết phải cài trên node chạy ứng dụng.

## Chọn công cụ theo công việc

| Nhu cầu | Lựa chọn thường gặp | Lý do |
|---|---|---|
| Build Dockerfile trong dự án dùng Docker | Docker Buildx / BuildKit | Workflow quen thuộc, cache và build đa nền tảng |
| Build image trong môi trường không có Docker daemon | Buildah | Có thể xây dựng image độc lập với Docker daemon |
| Chuẩn hóa build theo ngôn ngữ/framework | Cloud Native Buildpacks | Dùng builder/buildpack để biến mã nguồn thành image |
| Copy hoặc inspect image giữa registry | Skopeo | Thao tác với image artifact mà không cần chạy ứng dụng |
| Quản lý vòng đời container trên máy chủ | Docker Engine, Podman hoặc containerd tùy kiến trúc | Cung cấp giao diện và cơ chế tạo, chạy, dừng container |
| Runtime cho node Kubernetes | containerd hoặc CRI-O | Tích hợp kubelet qua CRI |
| Thực thi OCI runtime bundle | runc hoặc crun | Tạo môi trường thực thi dựa trên OCI Runtime Specification |

Khi lựa chọn công cụ, hãy xác định trước nhiệm vụ đang cần giải quyết. Nếu cần biên dịch, cài dependency và tạo image, tìm builder. Nếu cần tạo tiến trình từ image, tìm engine/runtime. Nếu cần chuyển image đến môi trường khác, dùng registry và công cụ phân phối.

## Xử lý lỗi theo đúng giai đoạn

### Lỗi trong quá trình build

Ví dụ: lệnh docker buildx build thất bại tại bước RUN mvn package.

Cần kiểm tra:

- Build context có chứa đúng source và file cần thiết không?
- Đường dẫn COPY có đúng và không bị loại bởi .dockerignore không?
- Base image có tồn tại và hỗ trợ nền tảng đích không?
- Dependency có thể tải được không, credentials có được truyền an toàn không?
- Build argument, biến môi trường và phiên bản compiler có đúng không?
- Cache có đang giữ kết quả không phù hợp không?

Lỗi này thuộc builder hoặc môi trường build. Thay đổi cấu hình runtime chạy ứng dụng thường không giải quyết được lỗi biên dịch.

### Lỗi khi tải image

Ví dụ: máy triển khai không pull được image từ registry.

Cần kiểm tra địa chỉ registry, repository, tag hoặc digest, quyền truy cập, chứng thư TLS, kết nối mạng và manifest có hỗ trợ kiến trúc máy đích không. Đây là vấn đề phân phối image hoặc xác thực registry.

### Lỗi khi khởi chạy container

Ví dụ: image đã pull thành công nhưng container thoát ngay sau khi chạy.

Cần kiểm tra:

- Entrypoint và command có đúng không?
- Ứng dụng có nhận đủ biến môi trường và secret không?
- User trong image có quyền đọc file hoặc ghi vào thư mục cần thiết không?
- Volume và mount có đúng đường dẫn, quyền sở hữu và chế độ truy cập không?
- Cổng ứng dụng có khớp với cấu hình publish port không?
- Giới hạn CPU, memory hoặc chính sách bảo mật có làm tiến trình thất bại không?
- Log và exit code của tiến trình cho biết nguyên nhân gì?

Lỗi này thuộc cấu hình chạy, ứng dụng hoặc runtime. Nếu image được build sai, có thể cần quay lại builder; nhưng không nên mặc định mọi lỗi runtime đều do build.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| docker build và docker run làm cùng một việc | build tạo image; run yêu cầu engine/runtime tạo container từ image |
| BuildKit là runtime chạy ứng dụng | BuildKit là builder; worker của nó có thể dùng sandbox hoặc runtime làm backend để thực thi build step |
| containerd là công cụ build image | containerd quản lý image và vòng đời container; nó có thể pull image nhưng không thay thế builder chuyên dụng |
| runc biên dịch ứng dụng | runc là OCI runtime cấp thấp, thực thi runtime bundle để khởi chạy tiến trình |
| Buildah là runtime vì có thể chạy lệnh trong môi trường cô lập | Buildah tập trung vào build và thao tác image; môi trường cô lập phục vụ build step |
| Image đã build xong thì ứng dụng chắc chắn chạy được | Build thành công chỉ xác nhận builder tạo được artifact; ứng dụng còn phụ thuộc cấu hình, kiến trúc, quyền và môi trường runtime |
| Registry là nơi chạy container | Registry lưu và phân phối image; container chạy trên máy có engine/runtime |
| Một CLI có cả build và run nghĩa là chỉ có một thành phần | CLI có thể điều phối nhiều backend và chức năng khác nhau |

## Ghi nhớ

Công cụ build image nhận mã nguồn, build context và build definition để tạo manifest, configuration và các layer. BuildKit, Docker Buildx, Buildah và Buildpacks thuộc nhóm công cụ này. Runtime chạy container sử dụng image đã có để chuẩn bị root filesystem, cấu hình namespace, cgroups, mount và khởi chạy tiến trình. containerd và CRI-O quản lý vòng đời ở lớp runtime cấp cao; runc và crun thực thi cấu hình theo OCI Runtime Specification.

Một builder có thể sử dụng sandbox, namespace, cgroups hoặc OCI runtime để chạy các lệnh trong build step. Đó là cơ chế giúp tạo image. Khi triển khai, runtime sử dụng image đã tạo để chạy ứng dụng theo cấu hình của môi trường đích. Hãy phân biệt công cụ theo đầu vào, đầu ra và trách nhiệm chính của nó để thiết kế pipeline rõ ràng và xử lý sự cố đúng giai đoạn.
