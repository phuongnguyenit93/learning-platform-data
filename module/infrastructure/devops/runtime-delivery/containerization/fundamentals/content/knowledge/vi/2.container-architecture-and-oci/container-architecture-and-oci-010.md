# Đọc sơ đồ tổng thể từ mã nguồn đến image và container đang chạy

## 1. Mục tiêu và phạm vi

Để hiểu container hoạt động như thế nào, cần theo dõi toàn bộ đường đi của ứng dụng: từ mã nguồn và các tệp phụ thuộc, qua quá trình build để tạo image, phân phối image qua registry, rồi đến lúc runtime tạo và khởi chạy container trên máy chủ. Mỗi giai đoạn có đầu vào, đầu ra và thành phần chịu trách nhiệm riêng.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, tập trung vào cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Sơ đồ tổng thể cần giúp người học nhận ra image là sản phẩm được build và phân phối, còn container là một phiên chạy được runtime tạo từ image cùng cấu hình cụ thể.

Khi đọc sơ đồ, hãy luôn đặt ba câu hỏi: **thành phần nào đang xử lý**, **nó nhận và tạo ra dữ liệu gì**, và **ranh giới nào chuyển giao trách nhiệm cho thành phần kế tiếp**. Cách đọc này áp dụng được cho Docker Engine, containerd, CRI-O và các nền tảng điều phối như Kubernetes.

## 2. Phân biệt mã nguồn, image và container

Ba khái niệm này liên quan trực tiếp nhưng không thể dùng thay thế cho nhau.

| Thành phần | Nội dung | Vòng đời |
|---|---|---|
| Mã nguồn (source code) | Mã ứng dụng, tệp build, dependency manifest, cấu hình build và các tài nguyên cần thiết | Được phát triển, quản lý phiên bản và thay đổi trong repository |
| Image | Gói bất biến gồm metadata và các lớp filesystem chứa ứng dụng cùng phụ thuộc cần thiết | Được build, gắn tag hoặc digest, lưu trữ và phân phối qua registry |
| Container | Một phiên chạy được tạo từ image, kèm cấu hình về tiến trình, mạng, mount, người dùng và tài nguyên | Được tạo, khởi động, theo dõi, dừng và xóa bởi runtime hoặc nền tảng điều phối |

Mã nguồn chưa phải là image. Quá trình build đọc mã nguồn cùng build context và chỉ thị build để tạo ra image. Image cũng chưa phải container đang chạy: runtime cần lấy image, chuẩn bị filesystem, áp dụng cấu hình cô lập và khởi chạy tiến trình.

Có thể tạo nhiều container từ cùng một image. Chúng dùng chung nội dung image theo cơ chế lưu trữ của runtime nhưng có trạng thái chạy, cấu hình, mạng và writable layer riêng. Một image đã build có thể được phân phối mà không cần mang theo tiến trình đang chạy trên máy build.

## 3. Sơ đồ tổng thể từ repository đến tiến trình

Sơ đồ dưới đây mô tả luồng phổ biến khi dùng Docker để build image và chạy container trên một máy Linux. Các sản phẩm khác có thể thay đổi cách tổ chức thành phần nội bộ, nhưng các bước chính vẫn tương tự.

~~~mermaid
flowchart TD
    A["Repository: source code, dependencies"] --> B["Build context + Dockerfile"]
    B --> C["Builder / BuildKit"]
    C --> D["Filesystem layers + image metadata"]
    D --> E["OCI image: config, manifest, layers"]
    E --> F["Registry: push / pull"]
    F --> G["Image store + snapshotter"]
    G --> H["OCI runtime bundle"]
    H --> I["OCI runtime: runc hoặc runtime tương thích"]
    I --> J["Container process"]
    J --- K["Linux kernel: namespaces, cgroups"]
~~~

Có thể đọc sơ đồ thành bốn chặng:

1. **Build:** mã nguồn và build context được builder xử lý theo Dockerfile để tạo filesystem layers và metadata.
2. **Đóng gói và phân phối:** các thành phần được tổ chức thành image theo định dạng OCI hoặc định dạng tương thích, sau đó được đẩy lên hoặc kéo xuống từ registry.
3. **Chuẩn bị chạy:** runtime lấy image, giải nén hoặc mount các layer qua image store và snapshotter, rồi tạo filesystem cùng cấu hình cho container.
4. **Khởi chạy:** OCI runtime tạo môi trường thực thi và bắt đầu tiến trình. Kernel của host cung cấp các cơ chế cô lập và giới hạn tài nguyên.

Một số luồng chạy image đã có sẵn trên máy nên không cần truy cập registry. Registry là nơi phân phối image, không phải thành phần bắt buộc phải được gọi mỗi lần container khởi động.

## 4. Chặng 1: từ mã nguồn đến build context

### 4.1. Repository chứa những gì?

Một repository ứng dụng thường có mã nguồn, dependency manifest, script build, kiểm thử, tài nguyên tĩnh và một Dockerfile. Dockerfile mô tả cách tạo image: chọn image nền, thiết lập thư mục làm việc, sao chép tệp, cài đặt phụ thuộc, khai báo cổng hoặc lệnh mặc định.

Ví dụ, một dự án Java đã tạo sẵn tệp app.jar có thể dùng Dockerfile đơn giản:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Dockerfile này tạo image từ image nền có JRE, chép artifact vào image, chọn user không phải root và khai báo lệnh chạy mặc định. Trong quy trình build thực tế, app.jar phải được tạo trước hoặc được tạo trong một stage build riêng. Không nên đưa khóa bí mật, token hay dữ liệu môi trường riêng vào Dockerfile hoặc build context.

### 4.2. Build context là gì?

Khi chạy lệnh build, client gửi Dockerfile cùng build context đến builder. Build context là tập tệp mà quá trình build được phép tham chiếu, thường là thư mục được chỉ định ở cuối lệnh:

~~~bash
docker build -t orders-api:1.0 .
~~~

Dấu chấm cuối lệnh có nghĩa là thư mục hiện tại được dùng làm build context. Các chỉ thị COPY và ADD có thể lấy dữ liệu từ context theo quy tắc của builder. Nếu context quá lớn, quá trình gửi dữ liệu và kiểm tra cache có thể chậm, đồng thời làm tăng nguy cơ đưa nhầm tệp vào image.

Tệp .dockerignore loại các đường dẫn không cần gửi trong context, ví dụ:

~~~text
.git
.gradle
build/
target/
.env
*.log
~~~

Cần kiểm tra quy tắc ignore để chắc chắn artifact cần thiết vẫn có trong context và secret không bị đưa vào. .dockerignore giúp thu hẹp context; nó không phải cơ chế quản lý secret thay cho secret store.

### 4.3. Builder và BuildKit

Docker CLI thường gửi yêu cầu đến Docker Engine. Engine có thể sử dụng BuildKit làm backend build. BuildKit phân tích Dockerfile, giải quyết các phụ thuộc giữa các bước, thực thi những bước cần thiết và tận dụng cache khi đầu vào của một bước không thay đổi.

Ví dụ, nếu dependency manifest ít thay đổi hơn mã nguồn, có thể sao chép manifest và tải dependency trước, rồi mới sao chép mã nguồn. Khi chỉ sửa mã nguồn, builder có cơ hội tái sử dụng cache của bước tải dependency. Cache giúp giảm thời gian build; nó không làm thay đổi yêu cầu rằng image cuối cùng phải chứa đúng nội dung và phụ thuộc cần thiết.

Dockerfile nhiều stage thường dùng một stage để biên dịch và một stage khác để chạy artifact. Nhờ vậy, image runtime có thể không chứa compiler, source tree và các công cụ chỉ cần trong lúc build. Tuy nhiên, phải bảo đảm stage cuối sao chép đủ artifact, chứng thư hoặc thư viện runtime mà ứng dụng thực sự cần.

## 5. Chặng 2: từ kết quả build đến OCI image

### 5.1. Image được cấu tạo như thế nào?

Một OCI image không đơn giản là một tệp nén chứa toàn bộ máy tính. Nó là tập hợp các đối tượng có liên kết bằng descriptor và digest. Với một image manifest thông thường, những thành phần quan trọng gồm:

- **Image config:** mô tả cấu hình mặc định như môi trường, user, working directory, entrypoint, command và lịch sử build.
- **Filesystem layers:** các thay đổi filesystem được đóng gói theo từng lớp, thường được lưu dưới dạng blob.
- **Image manifest:** tham chiếu đến config và danh sách layer, đồng thời khai báo media type và digest của các đối tượng.
- **Image index (manifest list):** có thể tham chiếu nhiều manifest cho các nền tảng khác nhau, chẳng hạn linux/amd64 và linux/arm64.

Digest là mã định danh nội dung được tính từ dữ liệu. Khi một descriptor tham chiếu đến blob bằng digest, hệ thống có thể kiểm tra nội dung nhận được có khớp với nội dung được tham chiếu hay không. Tag như orders-api:1.0 là tên dễ đọc và có thể được cập nhật để trỏ sang manifest khác; digest xác định nội dung cụ thể hơn, phù hợp khi cần triển khai bất biến và truy vết.

### 5.2. Layers và filesystem

Các chỉ thị build có thể tạo ra những thay đổi filesystem được lưu thành layer. Khi image được sử dụng, các layer được ghép theo thứ tự để tạo thành filesystem nhìn thấy bởi container. Việc chia layer cho phép nhiều image dùng chung các lớp giống nhau và tránh truyền lại dữ liệu đã có khi phân phối.

Một layer được xem như nội dung bất biến sau khi tạo. Nếu một bước sau thay đổi hoặc xóa tệp, layer mới lưu phần thay đổi tương ứng; nội dung cũ vẫn tồn tại trong layer trước đó. Vì vậy, xóa một tệp ở layer sau không nhất thiết làm giảm kích thước image nếu tệp lớn vẫn còn trong layer trước. Cách sắp xếp chỉ thị build có ảnh hưởng đến cache, khả năng tái sử dụng layer và kích thước image.

Khi container được tạo, runtime thường bổ sung một writable layer cho các thay đổi phát sinh trong phiên chạy. Dữ liệu trong lớp ghi này thuộc vòng đời container và có thể mất khi container bị xóa. Dữ liệu cần tồn tại lâu dài nên được lưu qua volume hoặc hệ thống lưu trữ bên ngoài theo thiết kế ứng dụng.

### 5.3. OCI giải quyết phần nào của quy trình?

Open Container Initiative (OCI) duy trì các đặc tả mở để các công cụ khác nhau có thể trao đổi image và tạo môi trường chạy tương thích. Ba đặc tả thường gặp là:

| Đặc tả OCI | Vai trò | Câu hỏi nó trả lời |
|---|---|---|
| Image Specification | Quy định cấu trúc image, config, manifest, index và layer | Image được đóng gói và mô tả như thế nào? |
| Distribution Specification | Quy định cách phân phối nội dung image giữa client và registry qua API | Image được trao đổi với registry như thế nào? |
| Runtime Specification | Quy định cấu hình và vòng đời môi trường chạy container | Runtime nhận cấu hình nào để tạo và chạy container? |

OCI không phải một container engine duy nhất. Docker Engine, containerd, CRI-O và các công cụ khác có thể triển khai hoặc tích hợp các thành phần theo cách riêng, miễn là đáp ứng những giao diện và đặc tả tương ứng.

### 5.4. Build, tag, inspect và push image

Một luồng lệnh minh họa:

~~~bash
# Build image từ Dockerfile và build context hiện tại
docker build -t registry.example.com/team/orders-api:1.0 .

# Xem metadata image
docker image inspect registry.example.com/team/orders-api:1.0

# Đăng nhập registry bằng cơ chế xác thực phù hợp
docker login registry.example.com

# Đẩy image lên registry
docker push registry.example.com/team/orders-api:1.0
~~~

Trong môi trường production, cần lưu lại digest của image sau khi push và triển khai theo digest khi muốn bảo đảm mọi máy chạy cùng một nội dung. Quyền truy cập registry, xác thực, chính sách lưu trữ, quét lỗ hổng và nguồn gốc image đều là một phần của chuỗi cung ứng phần mềm.

## 6. Chặng 3: registry phân phối image đến máy chạy

Registry là dịch vụ lưu và phân phối image. Một repository trong registry có thể chứa nhiều tag hoặc manifest. Khi client hoặc runtime yêu cầu một image, nó tra cứu manifest, xác định config và các layer cần thiết, rồi tải những blob chưa có trong kho cục bộ.

~~~mermaid
sequenceDiagram
    participant B as Builder
    participant R as Registry
    participant H as Host image store
    participant C as Container runtime
    B->>R: Push manifest và các blob
    C->>R: Pull manifest theo tag hoặc digest
    R-->>C: Trả manifest và descriptor
    C->>R: Lấy các layer còn thiếu
    R-->>C: Trả config và layer blobs
    C->>H: Lưu, kiểm tra và chuẩn bị image
~~~

Một image có thể gồm nhiều layer đã tồn tại trên máy. Runtime hoặc image service có thể chỉ tải những blob còn thiếu, dựa trên digest và nội dung đã lưu. Vì vậy, dung lượng truyền qua mạng có thể nhỏ hơn tổng kích thước logic của image.

Với image đa nền tảng, tag có thể trỏ đến một image index. Client chọn manifest phù hợp với nền tảng máy đích, ví dụ hệ điều hành Linux và kiến trúc CPU ARM64. Nếu không có manifest phù hợp, việc pull hoặc chạy image có thể thất bại, trừ khi có cơ chế giả lập hoặc biện pháp tương thích khác được cấu hình.

Registry không chạy ứng dụng. Nó chỉ phân phối artifact. Sau khi image được tải và chuẩn bị trên host, runtime mới tạo container từ image đó.

## 7. Chặng 4: từ image đến container đang chạy

### 7.1. Image store và snapshotter

Khi nhận yêu cầu chạy image, container manager cần bảo đảm image có trên máy. Các layer có thể được lưu dưới dạng blob và được giải nén hoặc mount thông qua snapshotter. Snapshotter quản lý các snapshot filesystem và hỗ trợ tạo một filesystem có thể ghi cho container từ các lớp image chỉ đọc.

Tùy runtime và snapshotter, cách lưu trữ có thể khác nhau: giải nén layer thành thư mục, dùng filesystem hỗ trợ snapshot hoặc áp dụng cơ chế lazy-pull. Điểm chung là container cần có một root filesystem phù hợp để tiến trình nhìn thấy các tệp ứng dụng và thư viện.

### 7.2. OCI runtime bundle

Trước khi gọi OCI runtime, thành phần quản lý container chuẩn bị một bundle theo OCI Runtime Specification. Bundle thường bao gồm:

- **config.json:** mô tả process cần chạy, root filesystem, mount, namespace, giới hạn tài nguyên, thiết bị và các thiết lập liên quan.
- **Thư mục root filesystem:** filesystem đã được ghép từ image layers và cấu hình writable phù hợp.

OCI runtime nhận bundle để tạo và chạy container. Ví dụ phổ biến là runc, một runtime cấp thấp triển khai OCI Runtime Specification. Runtime cấp thấp thực hiện các thao tác gần hệ điều hành như tạo namespace, thiết lập cgroups, mount filesystem và khởi chạy tiến trình.

### 7.3. Runtime không phải toàn bộ container engine

Cần phân biệt các lớp runtime:

- **Container engine hoặc container manager:** cung cấp giao diện người dùng/API và điều phối vòng đời container, image, network, volume.
- **Containerd hoặc CRI-O:** quản lý các tác vụ container cấp cao hơn như image, snapshot và vòng đời container; có thể tích hợp runtime cấp thấp.
- **OCI runtime như runc:** thực hiện việc tạo môi trường thực thi và khởi chạy tiến trình theo cấu hình OCI.
- **Kernel host:** cung cấp cơ chế tiến trình, filesystem, network, namespace, cgroups và các tính năng bảo mật.

Trong kiến trúc Docker Engine phổ biến, Docker CLI gửi yêu cầu qua API đến Docker daemon (dockerd). Daemon phối hợp với BuildKit cho build và với containerd để quản lý vòng đời container; containerd có thể dùng runc để tạo container. Các thành phần phụ trợ như containerd shim giúp quản lý tiến trình container sau khi runtime cấp thấp đã hoàn thành thao tác khởi tạo.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    U["docker CLI / API client"] --> D["Docker daemon (dockerd)"]
    D --> B["BuildKit: build image"]
    D --> C["containerd: image và container lifecycle"]
    C --> S["Snapshotter: root filesystem"]
    C --> H["containerd shim"]
    H --> R["runc: OCI runtime"]
    R --> P["Container process"]
    P --> K["Host Linux kernel"]
    K --> N["namespaces và cgroups"]
~~~

Sơ đồ này mô tả một cách tích hợp phổ biến của Docker trên Linux. Phiên bản, nền tảng và cấu hình có thể làm thay đổi chi tiết triển khai; không nên giả định mọi lệnh Docker luôn gọi cùng một chuỗi tiến trình nội bộ trên mọi hệ điều hành.

### 7.4. Kernel tạo môi trường cô lập như thế nào?

Container thông thường không khởi động một kernel riêng. Tiến trình container chạy trên kernel của host và sử dụng các cơ chế kernel để có góc nhìn tài nguyên và giới hạn riêng.

- **Namespaces** cô lập góc nhìn của tiến trình đối với các tài nguyên như process ID, network, mount, hostname, IPC và user ID. Một namespace không tự tạo ra kernel mới.
- **Cgroups** tổ chức tiến trình theo nhóm để theo dõi và giới hạn tài nguyên như CPU và bộ nhớ; tùy cấu hình còn có thể áp dụng cho I/O và các tài nguyên khác.
- **Capabilities** chia nhỏ một số quyền quản trị của root thành các quyền riêng, giúp cấp đúng quyền cần thiết cho tiến trình.
- **Seccomp** có thể lọc các system call mà tiến trình được phép thực hiện.
- **Linux Security Modules**, ví dụ SELinux hoặc AppArmor, có thể áp dụng chính sách kiểm soát truy cập bổ sung.

Các cơ chế này phối hợp để tạo môi trường thực thi được giới hạn. Hiệu quả bảo vệ phụ thuộc vào cấu hình host, runtime, quyền được cấp, kernel và chính sách bảo mật. Chạy container với quyền privileged, mount các đường dẫn host nhạy cảm hoặc cấp quá nhiều capability có thể làm suy yếu đáng kể ranh giới cô lập.

## 8. Đọc lệnh chạy và theo dõi container

Sau khi image có sẵn trên máy, có thể tạo container:

~~~bash
docker run -d --name orders-api --publish 8080:8080 --memory 512m --cpus 1.0 registry.example.com/team/orders-api:1.0
~~~

Các tùy chọn có ý nghĩa như sau:

- **-d** chạy container ở chế độ nền.
- **--name** đặt tên dễ nhận biết cho container.
- **--publish 8080:8080** ánh xạ cổng host sang cổng container theo cấu hình mạng của engine.
- **--memory 512m** đặt giới hạn bộ nhớ.
- **--cpus 1.0** giới hạn mức CPU theo cách Docker hỗ trợ trên host.
- Đối số cuối là image dùng để tạo container.

Lệnh này yêu cầu Docker tạo container từ image. Nếu image chưa có trên máy, Docker có thể pull từ registry trước. Sau khi runtime tạo môi trường và khởi chạy tiến trình mặc định của image, container được xem là đang chạy khi tiến trình chính còn hoạt động.

Các lệnh thường dùng để quan sát vòng đời:

~~~bash
# Liệt kê container đang chạy
docker ps

# Xem log của container
docker logs orders-api

# Xem cấu hình và trạng thái chi tiết
docker inspect orders-api

# Mở shell hoặc chạy lệnh trong container (nếu image có shell)
docker exec -it orders-api sh

# Gửi yêu cầu dừng container
docker stop orders-api

# Xóa container đã dừng
docker rm orders-api
~~~

Container có vòng đời gắn với cấu hình tạo ra nó. Khi cần đổi biến môi trường, giới hạn tài nguyên, port mapping hoặc cấu hình mount, thông thường cần tạo container mới với cấu hình mong muốn. Image có thể được giữ lại và dùng để tạo nhiều container khác.

## 9. Một luồng triển khai hoàn chỉnh và các điểm cần kiểm tra

Bảng sau nối các bước trong sơ đồ với dữ liệu và lỗi thường gặp:

| Bước | Thành phần chính | Đầu vào | Đầu ra hoặc kết quả | Điều cần kiểm tra |
|---|---|---|---|---|
| 1. Quản lý mã | Repository, hệ thống quản lý phiên bản | Source code và dependency manifest | Một phiên bản mã nguồn có thể truy vết | Commit, dependency lock, artifact build |
| 2. Chuẩn bị build | Dockerfile, build context, .dockerignore | Mã nguồn, Dockerfile và tệp được phép truy cập | Context gửi đến builder | Context không quá lớn, không chứa secret |
| 3. Build | BuildKit hoặc builder tương thích | Context, chỉ thị build, base image | Filesystem layers và image metadata | Cache, stage build, lỗi phụ thuộc, reproducibility |
| 4. Đóng gói | OCI image tooling | Config và layer blobs | Manifest hoặc image index cùng descriptor | Media type, digest, kiến trúc CPU, tag |
| 5. Phân phối | Registry | Manifest và blob | Image được lưu và có thể pull | Xác thực, quyền truy cập, TLS, digest, retention |
| 6. Chuẩn bị host | Image service, snapshotter | Manifest, config, layers | Image cục bộ và root filesystem | Dung lượng đĩa, blob integrity, nền tảng tương thích |
| 7. Tạo container | Container manager, OCI runtime | Image, cấu hình chạy, OCI bundle | Container được tạo và tiến trình được khởi chạy | User, namespace, cgroups, mount, network, capability |
| 8. Vận hành | Runtime, kernel, hệ thống quan sát | Tiến trình và yêu cầu ứng dụng | Container hoạt động hoặc kết thúc | Log, health, tài nguyên, tín hiệu dừng, cleanup |

Một số tình huống lỗi giúp xác định đúng giai đoạn cần điều tra:

- **Build không tìm thấy tệp:** kiểm tra build context, .dockerignore, đường dẫn và thứ tự các chỉ thị COPY.
- **Image build thành công nhưng không pull được:** kiểm tra tên repository, tag hoặc digest, thông tin xác thực registry, TLS và quyền truy cập.
- **Image pull thành công nhưng container không khởi động:** kiểm tra kiến trúc image, entrypoint, command, quyền tệp, biến môi trường và log lỗi khởi chạy.
- **Container khởi động rồi thoát:** kiểm tra tiến trình chính, exit code và log. Container thường kết thúc khi tiến trình chính kết thúc.
- **Ứng dụng chạy nhưng không truy cập được từ bên ngoài:** kiểm tra ứng dụng có bind đúng interface/cổng trong container hay không, port mapping, network policy, firewall và đường định tuyến.
- **Container bị dừng do thiếu bộ nhớ:** kiểm tra giới hạn cgroups, mức sử dụng bộ nhớ và dấu hiệu OOM; xác định ứng dụng có cần điều chỉnh heap hoặc giới hạn hay không.
- **Mất dữ liệu sau khi tạo container mới:** kiểm tra dữ liệu có đang nằm trong writable layer hay chưa được gắn volume hoặc chuyển sang hệ thống lưu trữ bền vững.

## 10. Khi Kubernetes tham gia vào sơ đồ

Trên một máy dùng Docker Engine trực tiếp, người vận hành có thể gọi Docker API để tạo container. Trong Kubernetes, người dùng thường khai báo Pod và workload mong muốn; kubelet trên node phối hợp với container runtime thông qua Container Runtime Interface (CRI).

Một luồng khái quát trên node Kubernetes:

~~~mermaid
flowchart TD
    A["Pod spec từ API server"] --> B["kubelet"]
    B --> C["CRI: runtime service"]
    C --> D["containerd hoặc CRI-O"]
    D --> E["Image service: pull image"]
    D --> F["Pod sandbox và container lifecycle"]
    F --> G["OCI runtime như runc"]
    G --> H["Container processes"]
    H --> I["Host kernel"]
~~~

Kubelet quản lý trạng thái mong muốn của Pod và gọi CRI để yêu cầu runtime tạo sandbox, tải image và khởi chạy container. containerd hoặc CRI-O đảm nhiệm phần tích hợp runtime trên node; OCI runtime cấp thấp tạo tiến trình container. Kubernetes không cần Docker daemon làm runtime node mặc định trong các phiên bản hiện đại, nhưng image được tạo bằng Docker vẫn có thể được dùng nếu tuân thủ định dạng tương thích.

Cần phân biệt hai giao diện: CRI là giao diện giữa kubelet và container runtime; OCI Runtime Specification là đặc tả cấu hình mà runtime cấp thấp dùng để tạo container. Chúng nằm ở các tầng khác nhau của kiến trúc.

## 11. Checklist đọc một sơ đồ container bất kỳ

Khi gặp sơ đồ của một nền tảng hoặc sản phẩm mới, có thể lần lượt xác định:

1. **Nguồn đầu vào:** mã nguồn, Dockerfile, build context và dependency được lấy từ đâu?
2. **Bộ phận build:** công cụ nào phân tích chỉ thị build, thực thi bước build và quản lý cache?
3. **Định dạng artifact:** image có manifest, config, layers và digest ra sao? Có hỗ trợ image đa nền tảng không?
4. **Kênh phân phối:** registry nào lưu image, cách xác thực và pull image như thế nào?
5. **Kho lưu trữ trên host:** image layers được lưu và ghép thành root filesystem bằng thành phần nào?
6. **Bộ phận tạo tiến trình:** container manager, runtime cấp cao và OCI runtime cấp thấp phối hợp ra sao?
7. **Cơ chế kernel:** namespaces, cgroups, capabilities và chính sách bảo mật được áp dụng ở đâu?
8. **Quan sát và vòng đời:** log, trạng thái, health check, restart, stop và cleanup được quản lý bởi thành phần nào?

Nếu sơ đồ không ghi tên Docker, containerd hay runc, vẫn có thể đọc theo vai trò: builder, registry, image store, container manager, OCI runtime và kernel. Tên sản phẩm có thể thay đổi nhưng luồng trách nhiệm vẫn có thể nhận diện.

## 12. Kết luận

Đường đi từ mã nguồn đến container đang chạy gồm hai quy trình lớn. Quy trình build biến source code và build context thành OCI image có metadata, manifest và filesystem layers. Quy trình runtime phân phối hoặc lấy image về host, chuẩn bị root filesystem và cấu hình OCI, sau đó dùng runtime cùng kernel để tạo và khởi chạy tiến trình container.

Khi hiểu rõ ranh giới giữa các giai đoạn, có thể xác định lỗi ở đúng lớp: lỗi build thuộc builder hoặc context; lỗi phân phối thuộc registry và image; lỗi tạo tiến trình thuộc container manager, OCI runtime hoặc kernel; lỗi ứng dụng thuộc tiến trình và cấu hình khi chạy. Đây là nền tảng để đọc sơ đồ Docker, containerd, CRI-O và Kubernetes một cách có hệ thống, đồng thời hiểu vì sao image có thể di chuyển giữa các môi trường tương thích trong khi container là một phiên chạy gắn với host và cấu hình cụ thể.
