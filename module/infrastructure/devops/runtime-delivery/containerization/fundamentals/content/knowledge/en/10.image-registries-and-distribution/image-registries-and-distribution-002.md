# Phân biệt registry công khai, registry riêng và registry chạy cục bộ

Trong chương **Registry và phân phối image có kiểm soát**, bài học này phân biệt ba cách cung cấp container image: registry công khai, registry riêng và registry chạy cục bộ. Cả ba đều có thể lưu trữ và phân phối image theo giao thức tương thích OCI/Docker, nhưng khác nhau về quyền truy cập, vị trí triển khai, trách nhiệm vận hành và cách kiểm soát dữ liệu.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Chọn đúng loại registry giúp image đến được đúng môi trường, đúng người dùng và đúng phiên bản, đồng thời kiểm soát được quyền push/pull và nguồn gốc artifact.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích registry, repository, image tag, manifest, blob và digest.
- Phân biệt registry công khai với registry riêng theo chính sách truy cập.
- Nhận diện registry chạy cục bộ và phân biệt nó với local image store của Docker hoặc Podman.
- Chọn loại registry phù hợp cho phát triển, kiểm thử, CI/CD và phát hành production.
- Tag, push và pull image qua registry bằng Docker CLI.
- Thiết lập một registry cục bộ phục vụ thử nghiệm và lưu trữ dữ liệu bền vững.
- Hiểu vai trò của authentication, authorization, TLS, secret và credential helper.
- Đánh giá các yếu tố vận hành như tính sẵn sàng, backup, retention, scanning, signing và replication.

## 1. Registry là gì?

Container registry là dịch vụ lưu trữ, tra cứu và phân phối container image. Registry nhận image từ quy trình build hoặc client qua thao tác push, sau đó cung cấp image cho máy khác qua thao tác pull. Registry thường hỗ trợ manifest, image index, metadata và các blob chứa filesystem layer.

Một image reference thường có cấu trúc:

~~~text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
~~~

Ví dụ:

~~~text
docker.io/library/nginx:1.27
ghcr.io/acme-platform/orders-api:2.4.1
registry.example.com/platform/orders-api:2.4.1
localhost:5000/dev/orders-api:2.4.1
~~~

Các phần có ý nghĩa:

- **Registry host:** địa chỉ dịch vụ registry, ví dụ docker.io, ghcr.io, registry.example.com hoặc localhost:5000.
- **Namespace:** nhóm, tổ chức hoặc tài khoản sở hữu repository. Một số registry có quy ước namespace riêng.
- **Repository:** tên tập hợp các image liên quan, thường đại diện cho một ứng dụng hoặc thành phần.
- **Tag:** nhãn dễ đọc trỏ đến một image hoặc manifest, ví dụ 2.4.1, staging hoặc latest.

Nếu không ghi registry host, Docker CLI thường áp dụng registry mặc định là Docker Hub. Ví dụ nginx:1.27 được hiểu theo repository trên Docker Hub.

### Registry, repository và image khác nhau thế nào?

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Registry | Dịch vụ cung cấp API lưu trữ và phân phối | Docker Hub, GHCR, registry nội bộ |
| Repository | Không gian lưu các phiên bản image cùng tên | platform/orders-api |
| Image manifest | Mô tả config và các layer của một image | Manifest cho linux/amd64 |
| Image index | Tập hợp manifest theo platform | Image đa nền tảng amd64 và arm64 |
| Blob | Dữ liệu nội dung như layer hoặc config | Layer nén và config JSON |
| Tag | Tên tham chiếu có thể thay đổi | 2.4.1, stable |
| Digest | Định danh dựa trên nội dung | sha256:... |

Registry không nhất thiết lưu một file image đơn lẻ. Nó lưu các thành phần theo cấu trúc manifest và blob. Khi client pull image, engine lấy manifest phù hợp rồi tải các blob cần thiết; những layer đã có cục bộ có thể được tái sử dụng.

## 2. Ba khái niệm cần tách biệt: công khai, riêng và cục bộ

Ba thuật ngữ trong bài mô tả các khía cạnh khác nhau:

- **Công khai (public):** nhấn mạnh chính sách hiển thị và quyền truy cập. Người dùng có thể pull image công khai theo điều kiện của dịch vụ; push thường vẫn cần xác thực và quyền ghi.
- **Riêng (private):** nhấn mạnh quyền truy cập bị giới hạn cho tài khoản, nhóm hoặc hệ thống được cấp quyền. Registry private có thể do nhà cung cấp cloud vận hành hoặc do tổ chức tự host.
- **Cục bộ (local):** nhấn mạnh vị trí triển khai hoặc phạm vi mạng. Registry chạy trên máy developer, máy trong LAN hoặc server nội bộ. Nó có thể yêu cầu đăng nhập hoặc chỉ cho phép truy cập trong mạng riêng.

Vì vậy, ba loại này không phải lúc nào cũng loại trừ nhau. Một registry chạy cục bộ có thể là private vì chỉ mở trong LAN và yêu cầu xác thực. Một dịch vụ registry do cloud cung cấp có thể có repository public lẫn private.

## 3. Registry công khai

Registry công khai cho phép cộng đồng hoặc người dùng bên ngoài tổ chức truy cập image theo chính sách public của repository. Đây là nơi phổ biến để phân phối image nền, image mã nguồn mở, công cụ phát triển và artifact được công bố rộng rãi.

Ví dụ dịch vụ có thể cung cấp repository public:

- **Docker Hub:** registry phổ biến, có repository public và private.
- **GitHub Container Registry (GHCR):** registry tích hợp với hệ sinh thái GitHub, hỗ trợ package public hoặc private.
- **Quay.io:** dịch vụ registry có thể dùng cho repository công khai và riêng.
- **Các registry public khác:** do dự án hoặc nhà cung cấp xây dựng theo OCI Distribution.

### Đặc điểm

- Người dùng có thể pull image mà không cần được cấp quyền riêng nếu repository được công khai và dịch vụ cho phép anonymous pull.
- Push thường cần đăng nhập và quyền ghi vào namespace/repository.
- Image public có thể được dùng làm base image hoặc dependency trong Dockerfile.
- Dịch vụ có thể áp dụng rate limit, quota, giới hạn dung lượng hoặc điều khoản sử dụng.
- Người phát hành cần quan tâm đến tên repository, tag, digest, giấy phép và thông tin nguồn gốc.

### Ví dụ pull image công khai

~~~bash
docker pull nginx:1.27
docker pull alpine:3.20
~~~

Docker hiểu hai tham chiếu trên thuộc registry mặc định. Có thể ghi đầy đủ host:

~~~bash
docker pull docker.io/library/nginx:1.27
~~~

### Push image lên repository public

Giả sử có quyền ghi vào namespace example-team:

~~~bash
docker login
docker tag orders-api:2.4.1 example-team/orders-api:2.4.1
docker push example-team/orders-api:2.4.1
~~~

Lệnh docker login xác thực với registry mặc định. Repository phải thuộc namespace mà tài khoản được phép push. Một repository public không có nghĩa mọi người đều được quyền ghi image vào đó.

### Khi nào nên dùng public registry?

- Phân phối image nền hoặc công cụ mã nguồn mở.
- Chia sẻ image demo, workshop hoặc bài thực hành.
- Phát hành sản phẩm container cho khách hàng hoặc cộng đồng.
- Công bố image cần được nhiều môi trường độc lập pull.

Không nên đẩy image chứa source nội bộ, secret, dữ liệu khách hàng hoặc cấu hình riêng lên repository public. Trước khi công bố, cần kiểm tra layer và metadata vì xóa file ở layer sau không loại bỏ nội dung nhạy cảm đã được ghi ở layer trước.

## 4. Registry riêng (private registry)

Private registry giới hạn quyền truy cập theo danh tính hoặc policy. Dịch vụ có thể được nhà cung cấp cloud vận hành hoặc do tổ chức tự triển khai. Ví dụ gồm Amazon Elastic Container Registry (ECR), Azure Container Registry (ACR), Google Artifact Registry, GitLab Container Registry và các triển khai tương thích OCI như Harbor.

### Đặc điểm

- Người dùng hoặc workload cần được xác thực trước khi pull hoặc push theo policy.
- Quyền đọc và ghi có thể được cấp riêng theo repository, project, namespace hoặc nhóm.
- Có thể tích hợp với IAM, SSO, service account, token hoặc cơ chế xác thực của nền tảng.
- Tổ chức kiểm soát khả năng hiển thị, retention, audit, vulnerability scanning và replication theo tính năng dịch vụ.
- Registry private phù hợp để lưu image ứng dụng nội bộ, image đã kiểm thử và artifact phát hành.

Private không đồng nghĩa registry phải nằm trong datacenter của tổ chức. Một registry cloud-hosted vẫn là private nếu repository chỉ dành cho danh tính được cấp quyền.

### Đăng nhập và pull image private

Ví dụ với registry có host riêng:

~~~bash
docker login registry.example.com
docker pull registry.example.com/platform/orders-api:2.4.1
~~~

Docker CLI lưu thông tin xác thực theo cơ chế credential store/helper được cấu hình. Không nên chia sẻ file cấu hình Docker có credential hoặc token cho người khác.

### Tag và push image private

~~~bash
docker tag orders-api:2.4.1 \
  registry.example.com/platform/orders-api:2.4.1

docker push registry.example.com/platform/orders-api:2.4.1
~~~

Tên image phải chứa đúng registry host và repository path. Nếu tag chỉ là orders-api:2.4.1, Docker sẽ hiểu đây là image thuộc registry mặc định, không phải registry riêng.

### Quyền đọc và quyền ghi

Một mô hình quyền thường gặp:

| Danh tính | Quyền phù hợp |
|---|---|
| Developer | Pull image nền và push image vào repository phát triển được cấp |
| CI build identity | Push vào repository của ứng dụng, đọc base image cần thiết |
| Runtime node | Chỉ pull image được phép triển khai |
| Release manager | Quản lý tag phát hành hoặc promotion theo quy trình |
| Registry administrator | Quản lý cấu hình, policy, storage và người dùng |

Không cấp quyền administrator cho mọi pipeline hoặc runtime node. CI thường chỉ cần quyền push vào một số repository; node chạy ứng dụng thường chỉ cần pull.

## 5. Registry chạy cục bộ (local registry)

Local registry là một registry service được triển khai trên máy cá nhân, máy chủ trong LAN hoặc môi trường phát triển nội bộ. Nó cung cấp endpoint registry thật, cho phép Docker/Podman push và pull image qua giao thức registry.

Một local registry hữu ích khi:

- Thực hành push/pull mà không cần công bố image ra Internet.
- Kiểm thử pipeline build và deploy.
- Chia sẻ image giữa các máy trong mạng phát triển.
- Thử nghiệm cấu hình registry, TLS và authentication.
- Làm registry cache hoặc mirror trong môi trường lab.

Local registry có thể chỉ lắng nghe trên loopback, ví dụ localhost:5000, hoặc mở trong mạng nội bộ bằng hostname/IP của server. Nếu nhiều máy cần truy cập, cần cấu hình DNS hoặc địa chỉ mạng, firewall, TLS và xác thực phù hợp.

### Khởi chạy registry cục bộ để thử nghiệm

Docker Distribution cung cấp image registry. Có thể chạy một registry lab:

~~~bash
docker volume create registry-data

docker run -d \
  --name local-registry \
  --restart=always \
  -p 5000:5000 \
  -v registry-data:/var/lib/registry \
  registry:2
~~~

Lệnh này:

- Tạo named volume registry-data để dữ liệu registry tồn tại sau khi container registry được thay thế.
- Chạy dịch vụ registry trên cổng 5000 trong container.
- Publish cổng 5000 ra host.
- Đặt restart policy để registry được khởi động lại theo quy tắc Docker.

Đây là cấu hình thực hành trên máy local. Khi mở registry cho máy khác hoặc dùng trong môi trường dùng chung, cần cấu hình TLS, authentication, network access và backup theo yêu cầu vận hành.

Kiểm tra container:

~~~bash
docker ps --filter name=local-registry
docker logs local-registry
~~~

Có thể kiểm tra endpoint API phiên bản:

~~~bash
curl http://localhost:5000/v2/
~~~

Với registry hoạt động và chưa yêu cầu xác thực, endpoint thường trả về một JSON object rỗng hoặc phản hồi tương thích API. Mã HTTP và nội dung phản hồi cần được kiểm tra theo cấu hình registry.

### Tag và push image vào local registry

Giả sử image orders-api:2.4.1 đã có trong local image store:

~~~bash
docker tag orders-api:2.4.1 localhost:5000/dev/orders-api:2.4.1
docker push localhost:5000/dev/orders-api:2.4.1
~~~

Sau đó pull lại bằng reference registry:

~~~bash
docker pull localhost:5000/dev/orders-api:2.4.1
~~~

Kiểm tra tag cục bộ:

~~~bash
docker image ls localhost:5000/dev/orders-api
~~~

Địa chỉ localhost:5000 được hiểu theo góc nhìn của Docker daemon đang xử lý lệnh. Nếu CLI kết nối đến daemon từ xa, localhost có thể là máy chạy daemon chứ không phải máy đang mở terminal. Đây là nguyên nhân thường gặp khi push/pull local registry qua remote context.

### Dừng và khởi động lại local registry

~~~bash
docker stop local-registry
docker start local-registry
~~~

Named volume giữ dữ liệu registry độc lập với vòng đời container. Nếu xóa container nhưng vẫn giữ volume, có thể tạo lại registry container và gắn volume đó. Không xóa volume khi còn cần các image đã push.

## 6. Local registry khác local image store như thế nào?

Đây là điểm rất dễ nhầm:

- **Local image store:** nơi Docker Engine hoặc Podman lưu image trên máy để chạy container. Image có thể được build hoặc pull về mà không cần push lên registry.
- **Local registry:** một dịch vụ registry có endpoint và API để client push/pull image. Dịch vụ có thể chạy ngay trên máy đó hoặc trên một server nội bộ.

Ví dụ build image:

~~~bash
docker build -t orders-api:2.4.1 .
~~~

Image được tạo trong local image store. Lệnh này chưa đẩy image lên registry.

Gắn tag registry và push:

~~~bash
docker tag orders-api:2.4.1 localhost:5000/dev/orders-api:2.4.1
docker push localhost:5000/dev/orders-api:2.4.1
~~~

Lúc này image được truyền từ local image store lên registry service. Một máy khác có thể pull image từ registry nếu truy cập được endpoint và có quyền.

| Hoạt động | Local image store | Local registry |
|---|---|---|
| docker build | Lưu image đầu ra vào store theo output mặc định | Không tự nhận image |
| docker run image:tag | Dùng image local nếu đã có hoặc pull từ registry theo quy tắc | Không được truy cập chỉ vì registry đang chạy |
| docker tag | Tạo thêm local reference | Chưa gửi dữ liệu lên registry |
| docker push | Đọc image từ store để gửi đi | Nhận manifest và blobs |
| docker pull | Nhận image và lưu vào store | Cung cấp manifest và blobs |
| Chia sẻ image cho máy khác | Không tự chia sẻ | Có thể chia sẻ qua endpoint mạng |

Nếu chỉ cần chạy container trên cùng một máy, local image store có thể đã đủ. Nếu cần một máy khác pull image hoặc cần kiểm thử luồng phân phối thực tế, cần registry service.

## 7. So sánh public, private và local registry

| Tiêu chí | Registry công khai | Registry riêng | Registry chạy cục bộ |
|---|---|---|---|
| Trọng tâm | Khả năng công bố và truy cập rộng | Kiểm soát danh tính và quyền | Vị trí triển khai gần môi trường phát triển |
| Phạm vi truy cập | Internet hoặc mạng có thể truy cập dịch vụ | Người dùng/workload được cấp quyền | Loopback, LAN hoặc mạng nội bộ |
| Authentication | Có thể cho anonymous pull; push thường cần login | Thường yêu cầu xác thực | Tùy cấu hình; có thể lab không auth hoặc private có auth |
| Vận hành | Thường do nhà cung cấp quản lý | Cloud-hosted hoặc self-hosted | Thường do nhóm phát triển/vận hành quản lý |
| Dữ liệu phù hợp | Image công bố, open source, base image | Image nội bộ và release artifact | Image thử nghiệm, pipeline lab, cache nội bộ |
| Rủi ro chính | Lộ image ngoài ý muốn, rate limit, tag thay đổi | Quản lý quyền, secret, chi phí và retention | TLS/auth yếu, thiếu backup, single point of failure |
| Chia sẻ giữa nhiều tổ chức | Thuận tiện nếu public | Theo quyền được cấp | Cần kết nối mạng và policy cụ thể |
| Dùng production | Có thể dùng nếu phù hợp policy | Rất phổ biến | Chỉ phù hợp nếu được vận hành như dịch vụ production có kiểm soát |

Một registry private có thể được host cục bộ; do đó khi lựa chọn, hãy xem xét hai câu hỏi riêng: image có được công khai không và registry nằm ở đâu/ai vận hành nó?

## 8. Authentication, authorization và TLS

Registry lưu image có thể chứa mã ứng dụng, thư viện nội bộ và thông tin cấu hình. Bảo vệ registry cần nhiều lớp:

### Authentication: xác định danh tính

Authentication trả lời câu hỏi “ai đang truy cập?”. Các cơ chế thường gặp:

- Username/password.
- Access token hoặc personal access token.
- Service account cho CI/CD.
- IAM identity hoặc workload identity của cloud.
- SSO/OIDC thông qua nền tảng registry hoặc identity provider.

### Authorization: giới hạn hành động

Authorization trả lời câu hỏi “danh tính này được phép làm gì?”. Ví dụ:

- Pull repository A nhưng không được pull repository B.
- Push vào repository phát triển nhưng không được ghi đè release.
- Quản lý project nhưng không được thay đổi cấu hình registry toàn hệ thống.

Tách quyền pull và push giúp giảm tác động khi credential của runtime node bị lộ.

### TLS: bảo vệ kết nối

TLS mã hóa lưu lượng và giúp client xác minh endpoint registry. Với registry truy cập qua mạng, nên dùng HTTPS với chứng chỉ được client tin cậy. Tránh gửi credential qua kết nối HTTP không được bảo vệ.

Một số Docker Engine có cơ chế cấu hình insecure registry cho môi trường lab. Đây là ngoại lệ làm giảm bảo vệ kết nối; không nên áp dụng cho registry production hoặc mạng dùng chung. Cách đúng là cấu hình chứng chỉ TLS phù hợp và cài CA tin cậy cho client.

### Credential trong Docker CLI

Đăng nhập:

~~~bash
docker login registry.example.com
~~~

Đăng xuất:

~~~bash
docker logout registry.example.com
~~~

Trong môi trường tương tác, nên dùng credential helper hoặc secret store để bảo vệ thông tin xác thực. Trong CI/CD, lấy token từ secret manager hoặc cơ chế cấp credential ngắn hạn của nền tảng. Không commit credential vào repository, Dockerfile, build argument hoặc script được lưu trong source.

## 9. Phân phối image giữa các môi trường

Một luồng phân phối thường có các giai đoạn:

~~~mermaid
flowchart LR
    A[Developer / CI build] --> B[Local image store]
    B --> C[Push image]
    C --> D[Registry]
    D --> E[Pull by test environment]
    E --> F[Validation]
    F --> G[Promote approved image]
    G --> H[Production nodes pull]
~~~

Ví dụ:

1. CI build image từ commit đã xác định.
2. Gắn tag commit và version.
3. Push vào registry private.
4. Môi trường test pull image theo tag hoặc digest.
5. Sau khi kiểm thử và phê duyệt, release được triển khai bằng digest đã xác minh.
6. Production node pull cùng artifact đã được kiểm thử.

Không nên build lại image riêng cho production nếu mục tiêu là triển khai đúng artifact đã kiểm thử. Nên promote cùng image giữa các môi trường và thay đổi cấu hình runtime qua cơ chế triển khai.

### Push và pull

~~~bash
# Gắn tag đầy đủ registry
docker tag orders-api:2.4.1 \
  registry.example.com/platform/orders-api:2.4.1

# Push image lên registry
docker push registry.example.com/platform/orders-api:2.4.1

# Pull image về máy khác
docker pull registry.example.com/platform/orders-api:2.4.1

# Chạy container từ image đã pull
docker run --rm registry.example.com/platform/orders-api:2.4.1
~~~

Máy pull cần DNS, network route, TLS trust và quyền truy cập phù hợp. Nếu repository private, client phải xác thực trước khi pull.

## 10. Tag có thể thay đổi, digest xác định nội dung

Registry thường cho phép nhiều tag tham chiếu đến cùng image. Tag như stable, staging hoặc latest có thể được cập nhật để trỏ tới artifact khác.

Ví dụ:

~~~text
registry.example.com/platform/orders-api:2.4.1
registry.example.com/platform/orders-api:stable
registry.example.com/platform/orders-api@sha256:...
~~~

Tag phù hợp để tìm image theo quy ước phát hành. Digest phù hợp để xác định chính xác nội dung manifest. Trong triển khai production cần tính tái lập, nên lưu digest trong release record hoặc manifest triển khai.

Kiểm tra manifest:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:2.4.1
~~~

Với image đa nền tảng, registry có thể lưu OCI image index trỏ đến manifest riêng cho từng platform. Digest của index và digest của manifest platform có thể khác nhau. Cần chọn đúng loại digest theo mục tiêu triển khai.

## 11. Registry mirror và pull-through cache

Registry mirror hoặc pull-through cache giúp giảm tải đường truyền và tăng tốc pull image. Khi client yêu cầu image, mirror có thể lấy nội dung từ upstream registry và lưu cache để các lần pull sau không phải tải lại toàn bộ.

Lợi ích:

- Giảm độ trễ khi nhiều node dùng cùng base image.
- Tiết kiệm băng thông ra Internet.
- Giảm phụ thuộc trực tiếp vào upstream registry trong một số tình huống.
- Có thể tập trung policy truy cập hoặc quan sát lưu lượng pull.

Giới hạn:

- Cache không nhất thiết chứa mọi image hoặc mọi tag.
- Tag mutable có thể tạo vấn đề về freshness và cache invalidation.
- Mirror không tự động trở thành nguồn phát hành chính thức.
- Cần xác định hành vi khi upstream không truy cập được hoặc image chưa từng được cache.
- Cần quản lý TLS, xác thực và retention cho cache.

Không nên nhầm mirror với private registry chứa image do tổ chức build và phát hành. Mirror thường phục vụ truy xuất nội dung từ upstream; private registry nội bộ thường là nơi lưu artifact của tổ chức.

## 12. Lưu trữ, retention và backup

Registry là một phần của chuỗi cung ứng phần mềm. Khi registry mất dữ liệu hoặc hết dung lượng, pipeline build/push và môi trường triển khai có thể bị ảnh hưởng.

Các khía cạnh vận hành cần xem xét:

- **Storage backend:** filesystem, object storage hoặc backend được nhà cung cấp quản lý.
- **Retention policy:** giữ lại tag release, image đang triển khai và các artifact cần rollback; dọn image tạm theo chính sách.
- **Garbage collection:** xóa dữ liệu không còn được tham chiếu theo quy trình của registry. Không xóa blob thủ công khi chưa hiểu cơ chế tham chiếu.
- **Backup:** bảo vệ dữ liệu registry, metadata, cấu hình và thông tin cần thiết để khôi phục.
- **Replication:** sao chép artifact giữa region hoặc datacenter khi cần độ sẵn sàng.
- **Monitoring:** theo dõi dung lượng, lỗi push/pull, latency, số request và trạng thái backend.
- **Audit:** ghi nhận danh tính push, pull, delete và thay đổi quyền khi dịch vụ hỗ trợ.

Retention không nên chỉ xóa image cũ theo tuổi. Cần giữ các version đang được triển khai, artifact cần cho rollback và image có yêu cầu lưu trữ theo chính sách tổ chức.

## 13. Kiểm tra bảo mật và nguồn gốc image

Registry có thể tích hợp hoặc kết nối với công cụ scanning, signing và provenance:

- **Vulnerability scanning:** kiểm tra package trong image và báo cáo lỗ hổng đã biết.
- **Image signing:** xác minh artifact đến từ pipeline hoặc danh tính phát hành được tin cậy.
- **Provenance/attestation:** mô tả source, builder và quy trình tạo image.
- **Policy enforcement:** chặn hoặc cảnh báo image không đáp ứng policy.
- **SBOM:** liệt kê thành phần phần mềm trong image.

Một image nằm trong private registry không tự động an toàn. Quyền push cần được giới hạn, credential cần được bảo vệ, image cần được scan và artifact cần được xác minh theo mức độ rủi ro.

Khi pull image public, không chỉ dựa vào tên repository hoặc tag. Hãy xác minh nguồn, digest, chữ ký và chính sách của tổ chức trước khi dùng làm base image hoặc triển khai.

## 14. Chọn registry theo từng giai đoạn

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Học Docker, thử push/pull trên một máy | Local registry | Thực hành luồng registry mà không cần công bố image |
| Dùng base image mã nguồn mở | Public registry đáng tin cậy | Dễ truy cập và chia sẻ |
| Build ứng dụng nội bộ | Private registry | Kiểm soát quyền và artifact nội bộ |
| CI/CD cho nhiều nhóm | Private registry có IAM/SSO và audit | Quản lý quyền theo nhóm và pipeline |
| Mạng nội bộ hạn chế Internet | Private registry nội bộ hoặc mirror | Giảm phụ thuộc upstream |
| Phát hành image cho cộng đồng | Public registry | Người dùng bên ngoài có thể pull |
| Production nhiều node | Registry có độ sẵn sàng, backup và policy rõ ràng | Phục vụ triển khai ổn định |
| Thử nghiệm cấu hình registry | Local registry | Dễ tạo, xóa và kiểm tra trong lab |

Việc chọn registry cần dựa trên tính nhạy cảm của image, số lượng người dùng, môi trường triển khai, yêu cầu kiểm toán, chi phí, hiệu năng và khả năng vận hành. Không có một lựa chọn tối ưu cho mọi trường hợp.

## 15. Những lỗi thường gặp

### Push nhầm lên Docker Hub thay vì registry riêng

Nếu image reference không có registry host, Docker thường dùng registry mặc định. Hãy kiểm tra tag đầy đủ trước khi push:

~~~bash
docker image ls
docker image inspect orders-api:2.4.1
~~~

Sau đó tag lại với host đúng:

~~~bash
docker tag orders-api:2.4.1 \
  registry.example.com/platform/orders-api:2.4.1
~~~

### Bị từ chối khi push

Nguyên nhân có thể là chưa login, token hết hạn, thiếu quyền ghi, sai namespace hoặc repository path. Kiểm tra endpoint và danh tính đang dùng; cấp đúng quyền push cho repository mục tiêu.

### Pull private image bị lỗi unauthorized

Xác thực với đúng registry host và xác minh danh tính có quyền đọc repository. Login vào một registry host không tự cấp quyền cho registry khác.

### Local registry không truy cập được từ máy khác

localhost chỉ trỏ về chính máy mà client hoặc daemon đang nhìn thấy. Máy khác cần dùng hostname/IP có thể truy cập, mở firewall đúng cổng, cấu hình DNS và TLS. Nếu Docker CLI dùng remote context, cần xác định localhost đang thuộc host nào.

### Registry container bị xóa làm mất image

Nếu dữ liệu registry chỉ nằm trong writable layer của container, xóa container có thể làm mất dữ liệu. Dùng volume hoặc storage backend bền vững và kiểm tra backup.

### Registry HTTP bị Docker từ chối

Docker Engine có policy bảo vệ registry không dùng TLS. Với môi trường dùng chung, cấu hình HTTPS và CA trust. Chỉ dùng insecure registry trong lab cô lập khi đã hiểu rủi ro và không truyền dữ liệu nhạy cảm.

### Tag trỏ đến image khác với kỳ vọng

Tag có thể bị ghi đè hoặc cập nhật. Dùng digest để triển khai chính xác, bật immutable tag policy nếu registry hỗ trợ và lưu release metadata.

### Registry hết dung lượng

Kiểm tra dung lượng backend, retention, image cũ và quy trình garbage collection. Không xóa trực tiếp blob đang được manifest tham chiếu.

## 16. Thực hành: chạy local registry và phân phối một image

Bài thực hành sau giúp quan sát luồng từ local image store đến registry service.

### Bước 1: tạo registry và volume

~~~bash
docker volume create registry-data

docker run -d \
  --name local-registry \
  --restart=always \
  -p 5000:5000 \
  -v registry-data:/var/lib/registry \
  registry:2
~~~

### Bước 2: tạo image thử nghiệm

~~~bash
mkdir registry-lab
cd registry-lab
~~~

Tạo Dockerfile:

~~~dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "echo image-from-local-registry"]
~~~

Build image:

~~~bash
docker build -t registry-demo:1.0 .
~~~

### Bước 3: tag theo endpoint local registry

~~~bash
docker tag registry-demo:1.0 localhost:5000/lab/registry-demo:1.0
~~~

### Bước 4: push image

~~~bash
docker push localhost:5000/lab/registry-demo:1.0
~~~

### Bước 5: pull image và chạy thử

Để mô phỏng client chưa có image, có thể xóa local reference thử nghiệm sau khi đã xác nhận image đã được push. Không xóa image khác đang được sử dụng:

~~~bash
docker image rm registry-demo:1.0
docker image rm localhost:5000/lab/registry-demo:1.0

docker pull localhost:5000/lab/registry-demo:1.0
docker run --rm localhost:5000/lab/registry-demo:1.0
~~~

Kết quả mong đợi là container in ra:

~~~text
image-from-local-registry
~~~

### Bước 6: kiểm tra registry và dữ liệu

~~~bash
docker logs local-registry
docker volume inspect registry-data
~~~

Có thể dừng rồi khởi động lại registry và pull lại image để kiểm tra dữ liệu đã được lưu trong volume:

~~~bash
docker stop local-registry
docker start local-registry
docker pull localhost:5000/lab/registry-demo:1.0
~~~

### Bước 7: dọn môi trường lab

~~~bash
docker rm -f local-registry
docker volume rm registry-data
~~~

Chỉ xóa volume sau khi đã hoàn tất kiểm tra và không còn cần image trong registry lab. Việc xóa volume sẽ xóa dữ liệu registry đã lưu.

## Những nhầm lẫn thường gặp

### Public registry cho phép mọi người push

Public thường mô tả khả năng đọc hoặc hiển thị repository. Push vẫn cần xác thực và quyền ghi.

### Private registry bắt buộc phải tự host

Private registry có thể do cloud provider vận hành. Điều quan trọng là policy truy cập, không phải nơi đặt máy chủ.

### Local registry chính là image store trên máy

Local image store là nơi engine lưu image để chạy. Local registry là dịch vụ có API mà client có thể push/pull.

### Local registry luôn chỉ dành cho một máy

Registry chạy local có thể mở cho LAN hoặc mạng nội bộ. Khi nhiều máy truy cập, cần hostname/IP, firewall, TLS và authentication phù hợp.

### Push image chỉ là đổi tên image

docker tag đổi hoặc thêm local reference. docker push mới truyền manifest và blobs lên registry.

### Tag xác định nội dung bất biến

Tag có thể được cập nhật. Digest mới định danh nội dung cụ thể và phù hợp hơn cho triển khai cần tính tái lập.

### Image trong private registry mặc nhiên an toàn

Private registry giảm khả năng truy cập công khai nhưng vẫn cần bảo vệ credential, quyền push, TLS, scan, signing, audit và backup.

## Tự kiểm tra

1. Registry, repository, manifest, blob, tag và digest có vai trò gì?
2. Vì sao public registry vẫn thường yêu cầu xác thực khi push?
3. Một registry private có thể được nhà cung cấp cloud vận hành hay không? Giải thích.
4. Local registry khác local image store ở điểm nào?
5. Viết các lệnh tag, push và pull một image vào localhost:5000.
6. Vì sao localhost:5000 có thể không trỏ đến máy đang mở terminal khi Docker daemon chạy từ xa?
7. Authentication và authorization bảo vệ registry theo hai cách nào?
8. Vì sao registry chạy qua mạng cần TLS và credential được quản lý an toàn?
9. Registry mirror khác private registry phát hành artifact nội bộ như thế nào?
10. Cần lưu trữ, backup và retention những thành phần nào để registry có thể phục hồi?
11. Khi triển khai production, vì sao nên ghi nhận digest thay vì chỉ lưu tag?
12. Hãy đề xuất loại registry cho một nhóm phát triển nội bộ, một dự án open source và một môi trường lab trên máy cá nhân.

Khi phân biệt được chính sách truy cập với vị trí triển khai, đồng thời hiểu rõ registry service và local image store, người học có thể chọn đúng nơi lưu image và thiết kế luồng phân phối phù hợp từ máy phát triển đến môi trường chạy.

