# Thực hiện build và đặt tag cho image đầu ra

Trong chương **Build image, tối ưu cache và tổ chức multi-stage build**, bài học này hướng dẫn cách chuyển Dockerfile và build context thành container image, đặt tag cho image đầu ra, kiểm tra image sau khi build và chuẩn bị image để phân phối. Đây là bước nối giữa mã nguồn của ứng dụng và artifact có thể chạy trên container runtime.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một quy trình build rõ ràng giúp tạo image có thể tái lập, dễ truy vết và được triển khai đúng phiên bản.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt Dockerfile, build context, builder và image đầu ra.
- Chạy lệnh docker build hoặc docker buildx build với các tùy chọn phù hợp.
- Đặt một hoặc nhiều tag cho image và hiểu ý nghĩa của tag.
- Tổ chức tên repository, version tag và commit tag nhất quán.
- Chọn target trong Dockerfile multi-stage và xác định platform đầu ra.
- Kiểm tra image ID, tag, labels, architecture và digest.
- Đẩy image lên registry và xác minh artifact đã được phát hành.
- Phân biệt build cache với image tag và biết khi nào cần làm mới base image.

## 1. Từ Dockerfile đến image đầu ra

Quá trình build nhận một tập đầu vào và tạo ra image. Những thành phần quan trọng:

- **Dockerfile hoặc Containerfile:** mô tả các bước build, filesystem, metadata, user mặc định, entrypoint và command.
- **Build context:** tập file được gửi cho builder để thực hiện build. Context thường là thư mục được chỉ định ở cuối lệnh build.
- **Builder:** thành phần thực thi các bước build, xử lý cache và tạo các layer image. Docker hiện đại sử dụng BuildKit trong phần lớn cài đặt.
- **Build target:** giai đoạn được chọn trong Dockerfile multi-stage. Target cuối cùng thường là image runtime được phát hành.
- **Image output:** artifact chứa manifest, cấu hình và các filesystem layer; có thể lưu vào image store cục bộ hoặc đẩy lên registry.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A[Source code va Dockerfile] --> B[Build context]
    B --> C[Builder / BuildKit]
    C --> D[Resolve base images]
    D --> E[Execute build stages va cache]
    E --> F[Image output]
    F --> G[Dat tag va kiem tra]
    G --> H[Local image store]
    G --> I[Push len registry]
~~~

Build không chỉ là chạy một lệnh để tạo file. Builder cần đọc context, giải quyết image nền, thực thi các instruction, tái sử dụng hoặc tạo layer, rồi xuất image theo output được chọn.

## 2. Chuẩn bị Dockerfile và build context

Trước khi build, cần xác định Dockerfile và context. Ví dụ cấu trúc dự án:

~~~text
orders-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
├── src/
│   └── main/
└── README.md
~~~

Nếu đang ở thư mục orders-api, có thể build bằng:

~~~bash
docker build -t orders-api:1.0.0 .
~~~

Dấu chấm cuối lệnh là build context hiện tại. Builder chỉ có thể truy cập các file thuộc context theo cơ chế của builder và các nguồn được khai báo riêng. Dockerfile nằm ở context có thể được chỉ định bằng tùy chọn -f:

~~~bash
docker build -f docker/Dockerfile -t orders-api:1.0.0 .
~~~

Trong ví dụ này, Dockerfile ở docker/Dockerfile nhưng context vẫn là thư mục hiện tại. Đường dẫn COPY và ADD được tính từ build context, không phải từ thư mục chứa Dockerfile. Đây là điểm dễ nhầm khi Dockerfile đặt trong thư mục con.

### Dùng .dockerignore

File .dockerignore loại bỏ những file không cần gửi vào build context, ví dụ:

~~~text
.git
.idea
.vscode
target
build
node_modules
*.log
.env
secrets/
~~~

Không đưa credential, file môi trường chứa secret, thư mục build cũ hoặc dữ liệu không cần thiết vào context. Context nhỏ giúp giảm thời gian truyền dữ liệu, tránh cache bị vô hiệu hóa bởi file không liên quan và hạn chế nguy cơ vô tình đưa dữ liệu nhạy cảm vào image.

Quy tắc .dockerignore cần được kiểm tra cùng Dockerfile. Nếu bỏ qua thư mục cần COPY, bước build sẽ thất bại hoặc tạo image thiếu nội dung. Không nên dùng quy tắc loại trừ quá rộng mà không xác minh các file thực sự cần thiết.

## 3. Build image với docker build

Cú pháp cơ bản:

~~~bash
docker build [OPTIONS] PATH | URL | -
~~~

Ví dụ:

~~~bash
docker build -t orders-api:1.0.0 .
~~~

Tùy chọn -t hoặc --tag gán tên và tag cho image đầu ra. Cú pháp tham chiếu thường có dạng:

~~~text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
~~~

Ví dụ:

~~~bash
docker build -t registry.example.com/platform/orders-api:1.0.0 .
~~~

Nếu không chỉ định tag, Docker thường dùng tag mặc định latest cho tham chiếu image. Không nên dựa vào latest để xác định chính xác phiên bản được triển khai vì tag này có thể được cập nhật để trỏ đến image khác.

Một số tùy chọn build thường gặp:

| Tùy chọn | Mục đích |
|---|---|
| -t, --tag | Đặt tên và tag cho image đầu ra |
| -f, --file | Chọn Dockerfile hoặc Containerfile |
| --target | Chọn stage cụ thể trong Dockerfile multi-stage |
| --platform | Chọn hệ điều hành và kiến trúc đích |
| --build-arg | Truyền giá trị cho ARG trong Dockerfile |
| --pull | Yêu cầu kiểm tra/tải lại image nền theo chính sách pull |
| --no-cache | Không dùng cache cho các bước build |
| --progress | Chọn cách hiển thị tiến độ build |
| --secret | Cấp secret cho bước build theo cơ chế BuildKit |
| --label | Gắn metadata label vào image, tùy builder và cách sử dụng |

Ví dụ build với Dockerfile riêng, tag và build argument:

~~~bash
docker build \
  -f docker/Dockerfile \
  --build-arg APP_VERSION=1.4.2 \
  --tag orders-api:1.4.2 \
  .
~~~

Build argument được khai báo trong Dockerfile bằng ARG. Không dùng ARG hoặc ENV để đưa password, token hay private key vào image. Giá trị build argument có thể xuất hiện trong metadata hoặc build history tùy cách dùng; secret nên được truyền qua cơ chế BuildKit secret.

## 4. Docker build và Docker Buildx

Trong Docker hiện đại, docker build thường sử dụng BuildKit thông qua Buildx. Buildx cung cấp thêm các khả năng như chọn builder, build đa nền tảng, quản lý cache nâng cao và xuất image theo nhiều loại output.

Kiểm tra Buildx và builder:

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect
~~~

Build một image bằng Buildx:

~~~bash
docker buildx build \
  --tag orders-api:1.4.2 \
  .
~~~

Cách image được lưu hoặc xuất phụ thuộc builder driver và cấu hình output. Để chủ động chỉ định kết quả, có thể dùng:

- **--load:** nạp image vào image store cục bộ của Docker. Thường phù hợp với build một platform để chạy hoặc kiểm tra ngay trên máy.
- **--push:** đẩy image trực tiếp lên registry.
- **--output:** chỉ định loại output và đích xuất cụ thể, ví dụ image archive hoặc registry.

Ví dụ build một platform và nạp vào local image store:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag orders-api:1.4.2 \
  --load \
  .
~~~

Ví dụ build rồi đẩy trực tiếp lên registry:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  .
~~~

Với builder sử dụng driver không tự nạp image vào local store, nếu không chỉ định output phù hợp thì image có thể chỉ được giữ trong cache của builder. Vì vậy, hãy chọn rõ --load hoặc --push khi cần một image có thể sử dụng ở bước tiếp theo.

## 5. Build từ Dockerfile multi-stage và chọn target

Dockerfile multi-stage chia quy trình thành nhiều stage. Một stage có thể chứa compiler, package manager và công cụ build; stage runtime cuối cùng chỉ giữ executable cùng dependency cần thiết.

Ví dụ Dockerfile cho ứng dụng Java tạo JAR:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline

COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app

COPY --from=build /workspace/target/*.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Build target runtime:

~~~bash
docker build \
  --target runtime \
  --tag orders-api:1.4.2 \
  .
~~~

Nếu cần kiểm tra riêng stage build, có thể chọn target build:

~~~bash
docker build \
  --target build \
  --tag orders-api:build-debug \
  .
~~~

Tag build-debug chỉ nên dùng cho mục đích kiểm tra nếu stage chứa compiler, source hoặc công cụ không cần thiết khi chạy ứng dụng. Image phát hành thường nên trỏ đến stage runtime để giảm kích thước và bề mặt tấn công.

Khi chọn target, hãy bảo đảm stage được chọn có đủ nội dung và metadata để chạy độc lập. Stage build và runtime có thể có entrypoint, user hoặc file system khác nhau.

## 6. Đặt nhiều tag cho cùng một lần build

Một image đầu ra có thể được gắn nhiều tag. Ví dụ muốn phát hành tag phiên bản và tag commit:

~~~bash
docker build \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --tag registry.example.com/platform/orders-api:git-a1b2c3d \
  .
~~~

Hai tag được gán cho image đầu ra của cùng lần build. Điều này giúp vừa có tên phiên bản dễ đọc, vừa có nhãn truy vết đến commit nguồn.

Có thể đặt tag cho image đã tồn tại cục bộ mà không build lại:

~~~bash
docker image tag orders-api:build \
  registry.example.com/platform/orders-api:1.4.2
~~~

Lệnh docker image tag tạo một tham chiếu tag khác tới image hiện có trong local image store; nó không build lại image và không tạo bản sao độc lập của các layer. Có thể kiểm tra image ID để xác nhận:

~~~bash
docker image inspect \
  --format '{{.Id}} {{json .RepoTags}}' \
  registry.example.com/platform/orders-api:1.4.2
~~~

Đặt thêm tag không thay đổi nội dung filesystem hoặc cấu hình image. Nếu cần thay đổi nội dung, phải build image mới.

## 7. Quy ước đặt tên và tag cho image đầu ra

Một quy ước tag tốt cần dễ đọc, dễ truy vết và phù hợp với quy trình phát hành. Một số dạng thường gặp:

| Tag | Mục đích |
|---|---|
| 1.4.2 | Phiên bản phát hành theo semantic versioning |
| 1.4 | Nhãn theo nhánh phiên bản tương thích nếu quy trình cho phép cập nhật tag |
| git-a1b2c3d | Liên kết image với commit cụ thể |
| build-20261201.3 | Nhận diện một lần build trong pipeline |
| staging | Tag triển khai cho môi trường staging, thường có thể thay đổi |
| latest | Tag mặc định hoặc nhãn tiện dụng, không nên dùng làm định danh bất biến |

Ví dụ một quy ước:

~~~text
registry.example.com/platform/orders-api:1.4.2
registry.example.com/platform/orders-api:git-a1b2c3d
registry.example.com/platform/orders-api:build-20261201.3
~~~

Một số nguyên tắc:

1. Dùng repository path nhất quán theo tổ chức, nhóm và ứng dụng.
2. Dùng version tag cho bản phát hành đã được xác định.
3. Dùng commit tag để truy vết mã nguồn tạo ra image.
4. Tránh tái sử dụng tag phát hành đã công bố nếu quy trình yêu cầu tính bất biến.
5. Không xem tag môi trường như staging hoặc production là định danh nội dung vĩnh viễn; chúng thường được cập nhật khi triển khai bản mới.
6. Ghi nhận digest sau khi push để xác định chính xác nội dung image đã phát hành.

Tag là nhãn tham chiếu có thể thay đổi. Một tag như 1.4.2 không tự bảo đảm rằng registry sẽ không cho phép cập nhật tag đó. Chính sách bất biến tag phải được thiết lập ở registry hoặc quy trình phát hành.

## 8. Tag và digest khác nhau như thế nào?

Tag là tên dễ đọc trỏ đến image hoặc manifest. Digest là định danh dựa trên nội dung, thường có dạng sha256 và được tính từ manifest hoặc image content tương ứng.

Ví dụ:

~~~text
registry.example.com/platform/orders-api:1.4.2
registry.example.com/platform/orders-api@sha256:abcdef...
~~~

Tag có thể được cập nhật để trỏ sang nội dung mới. Digest xác định chính xác nội dung mà nó đại diện; nếu nội dung thay đổi thì digest cũng thay đổi.

Trong triển khai cần tính tái lập, nên lưu digest sau khi push và dùng tham chiếu digest khi deploy. Điều này tránh trường hợp cùng một tag được kéo ở hai thời điểm nhưng nhận hai image khác nhau.

Có thể xem thông tin image local:

~~~bash
docker image inspect orders-api:1.4.2
~~~

Sau khi push, có thể kiểm tra manifest và digest trên registry bằng Buildx:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
~~~

Digest của manifest list hoặc image index đa nền tảng có thể khác digest của manifest cho từng platform. Khi ghi nhận digest để triển khai, cần xác định đang dùng digest của index hay manifest platform cụ thể.

## 9. Gắn labels để truy vết image

Ngoài tag, image có thể mang labels để lưu metadata như source repository, version, revision hoặc thời điểm build. Dockerfile có thể khai báo:

~~~dockerfile
LABEL org.opencontainers.image.title="orders-api"
LABEL org.opencontainers.image.version="1.4.2"
LABEL org.opencontainers.image.source="https://example.com/platform/orders-api"
LABEL org.opencontainers.image.revision="a1b2c3d"
~~~

Các tên org.opencontainers.image.* là nhóm metadata phổ biến trong hệ sinh thái OCI. Chúng giúp công cụ registry, scanner và hệ thống quản lý artifact hiển thị thông tin nguồn gốc.

Có thể truyền label trong lệnh build:

~~~bash
docker build \
  --label org.opencontainers.image.version=1.4.2 \
  --label org.opencontainers.image.revision=a1b2c3d \
  --tag orders-api:1.4.2 \
  .
~~~

Nếu label đã được khai báo trong Dockerfile, giá trị truyền từ CLI có thể ghi đè label tương ứng trong cấu hình image. Nên chọn một nguồn metadata nhất quán để tránh version hoặc revision trong tag và label không khớp nhau.

Kiểm tra labels:

~~~bash
docker image inspect \
  --format '{{json .Config.Labels}}' \
  orders-api:1.4.2
~~~

## 10. Quản lý cache và làm mới image nền

BuildKit tái sử dụng kết quả của các instruction khi đầu vào liên quan chưa thay đổi. Cache giúp giảm thời gian build, nhưng cần hiểu khi nào cache có thể khiến image không nhận thay đổi mong muốn.

Một số tùy chọn:

~~~bash
# Build bình thường, sử dụng cache phù hợp
docker build -t orders-api:1.4.2 .

# Không sử dụng cache cho các bước build
docker build --no-cache -t orders-api:1.4.2 .

# Yêu cầu kiểm tra/tải image nền mới hơn
docker build --pull -t orders-api:1.4.2 .

# Kết hợp pull image nền và không dùng cache
docker build --pull --no-cache -t orders-api:1.4.2 .
~~~

--no-cache không đồng nghĩa với --pull. Tùy chọn thứ nhất yêu cầu thực thi lại các bước thay vì dùng build cache; tùy chọn thứ hai yêu cầu kiểm tra hoặc tải lại image nền theo chính sách pull. Nếu muốn build lại từ đầu với base image mới, có thể cần dùng cả hai.

Cache không phải image tag. Một lần build dùng cache vẫn có thể tạo tag mới; đặt tag khác không tự buộc builder chạy lại tất cả instruction. Ngược lại, --no-cache không tự đặt tag phiên bản mới nếu lệnh không có tag phù hợp.

Để tận dụng cache, thường nên sắp xếp Dockerfile sao cho các dependency ít thay đổi được xử lý trước, còn source code thường xuyên thay đổi được COPY ở các bước sau. Khi build thay đổi một layer, các bước phụ thuộc sau đó có thể cần chạy lại.

## 11. Build đa nền tảng và đặt tag cho image index

Một ứng dụng có thể cần image chạy trên nhiều kiến trúc, chẳng hạn linux/amd64 và linux/arm64. Buildx có thể tạo image cho nhiều platform trong một lần build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  .
~~~

Khi push thành công, registry có thể lưu một manifest list hoặc OCI image index trỏ đến manifest phù hợp cho từng platform. Client kéo image bằng cùng một tag sẽ chọn manifest tương ứng với kiến trúc của môi trường chạy.

Với build đa nền tảng, output registry thường là cách thuận tiện để phát hành image index. --load thường dùng cho một platform vào local image store; khả năng nạp image đa nền tảng phụ thuộc builder và image store. Nếu chỉ cần chạy thử trên máy hiện tại, có thể build riêng platform tương ứng với host và dùng --load.

Kiểm tra image index:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
~~~

Kết quả giúp xác định những platform được công bố. Đừng chỉ dựa vào tag để kết luận image có hỗ trợ mọi kiến trúc; cần kiểm tra manifest và chạy thử trên môi trường đích.

## 12. Đẩy image lên registry

Trước khi push, repository đích cần tồn tại hoặc registry phải cho phép tạo repository tự động theo policy. Đăng nhập:

~~~bash
docker login registry.example.com
~~~

Không truyền mật khẩu trực tiếp trong command line hoặc lưu credential vào Dockerfile. Trong CI, dùng secret store của pipeline và phương thức đăng nhập phù hợp; có thể dùng --password-stdin để tránh đưa password vào đối số lệnh.

Build với tag registry:

~~~bash
docker build \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  .
~~~

Push tag:

~~~bash
docker push registry.example.com/platform/orders-api:1.4.2
~~~

Nếu có nhiều tag, push từng tag hoặc dùng Buildx push một lần với các tag được khai báo khi build:

~~~bash
docker buildx build \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --tag registry.example.com/platform/orders-api:git-a1b2c3d \
  --push \
  .
~~~

Sau khi push, kiểm tra registry đã nhận image và digest. Lưu digest trong metadata phát hành hoặc deployment record để có thể truy vết image thực sự được chạy.

## 13. Quy trình build và đặt tag trong CI/CD

Một pipeline build image có thể thực hiện theo thứ tự:

1. Checkout đúng commit của source code.
2. Xác định version và commit SHA.
3. Đăng nhập registry bằng credential được quản lý như secret.
4. Build từ đúng Dockerfile và build context.
5. Gắn version tag và commit tag.
6. Chạy kiểm tra image hoặc smoke test theo quy trình.
7. Push image lên registry.
8. Lấy digest và lưu metadata build.
9. Dùng digest hoặc version tag theo policy để triển khai.

Ví dụ Bash minh họa:

~~~bash
IMAGE_REPO="registry.example.com/platform/orders-api"
APP_VERSION="1.4.2"
GIT_SHA="a1b2c3d"

docker buildx build \
  --tag "$IMAGE_REPO:$APP_VERSION" \
  --tag "$IMAGE_REPO:git-$GIT_SHA" \
  --push \
  .
~~~

Ví dụ này giả định pipeline đã checkout source, xác thực registry và cấu hình builder phù hợp. Trong pipeline thật, version và commit SHA nên được lấy từ metadata của lần build thay vì nhập thủ công. Nếu build thất bại, pipeline phải dừng trước bước deploy; không nên để tag phát hành trỏ đến một artifact chưa được xác minh.

Có thể lưu thêm thông tin build như repository, commit, builder version, platform, digest và thời điểm build. Những dữ liệu này hỗ trợ điều tra khi cần biết image được tạo từ source nào và bằng cấu hình nào.

## 14. Xác minh image đầu ra trước khi phát hành

Sau build, kiểm tra image tồn tại và có đúng thông tin:

~~~bash
docker image ls orders-api
docker image inspect orders-api:1.4.2
~~~

Kiểm tra các trường quan trọng:

~~~bash
docker image inspect \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}} ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  orders-api:1.4.2
~~~

Các câu hỏi cần xác minh:

- Image được tạo từ đúng Dockerfile và context chưa?
- Tag có đúng repository và version dự kiến không?
- OS và architecture có phù hợp môi trường chạy không?
- ENTRYPOINT, CMD, user, exposed ports và labels có đúng không?
- Image có chứa file build, secret hoặc công cụ không cần thiết không?
- Image có thể khởi chạy và thực hiện smoke test không?
- Digest sau push có được ghi nhận không?

Có thể chạy thử container từ image mới:

~~~bash
docker run --rm orders-api:1.4.2 --version
~~~

Lệnh kiểm tra cần phù hợp với ứng dụng. Một số image không hỗ trợ tham số --version; khi đó có thể dùng health endpoint, lệnh kiểm tra riêng hoặc một bài smoke test phù hợp.

## 15. Các lỗi thường gặp khi build và đặt tag

### Build context không chứa file cần COPY

Nguyên nhân có thể là chỉ định sai đường dẫn context hoặc .dockerignore loại bỏ file. Kiểm tra vị trí dấu chấm cuối lệnh build, Dockerfile và quy tắc ignore.

### Tag gắn sai image hoặc sai repository

Kiểm tra thứ tự tùy chọn, tên image, registry host và tag. Dùng docker image inspect để xác nhận image ID và RepoTags trước khi push.

### Buildx hoàn thành nhưng không thấy image trong docker image ls

Builder có thể chỉ giữ output trong cache hoặc xuất sang một nơi khác. Dùng --load để nạp image một platform vào local store hoặc --push để đẩy thẳng lên registry.

### Tag mới nhưng nội dung image không thay đổi

Đặt tag chỉ tạo hoặc cập nhật tham chiếu. Nó không build lại image. Nếu source hoặc Dockerfile đã thay đổi, cần chạy build mới rồi gắn tag cho output mới.

### Build dùng base image cũ

Cache và image nền local có thể khiến kết quả khác kỳ vọng. Xem xét --pull để kiểm tra base image mới; dùng --no-cache nếu cần chạy lại các bước build không dùng cache.

### Push bị từ chối

Kiểm tra registry host, repository path, quyền push, trạng thái đăng nhập, TLS và policy của registry. Tag local cần có tên repository đúng với registry đích.

### Image chạy trên máy build nhưng lỗi ở môi trường đích

Kiểm tra architecture, platform, thư viện native, biến môi trường, quyền filesystem, network và dependency. Với nhiều kiến trúc, xác minh manifest list và thử trên platform đích.

### Tag latest trỏ đến phiên bản không mong muốn

Tag có thể được cập nhật bởi lần build hoặc pipeline khác. Dùng version tag và digest trong release record; cấu hình policy registry để hạn chế ghi đè tag phát hành nếu cần.

## 16. Quy trình mẫu từ source đến image đã gắn tag

Giả sử dự án có Dockerfile ở root và cần phát hành image cho ứng dụng orders-api. Có thể thực hiện:

~~~bash
# 1. Xác định thông tin build
IMAGE_REPO="registry.example.com/platform/orders-api"
APP_VERSION="1.4.2"
GIT_SHA="a1b2c3d"

# 2. Build image và gắn hai tag
docker build \
  --pull \
  --tag "$IMAGE_REPO:$APP_VERSION" \
  --tag "$IMAGE_REPO:git-$GIT_SHA" \
  .

# 3. Xác minh image local
docker image inspect "$IMAGE_REPO:$APP_VERSION"

# 4. Chạy smoke test phù hợp với ứng dụng
docker run --rm "$IMAGE_REPO:$APP_VERSION" --version

# 5. Đăng nhập và push
docker login registry.example.com
docker push "$IMAGE_REPO:$APP_VERSION"
docker push "$IMAGE_REPO:git-$GIT_SHA"

# 6. Kiểm tra manifest và digest trên registry
docker buildx imagetools inspect "$IMAGE_REPO:$APP_VERSION"
~~~

Trong pipeline sản xuất, nên thực hiện đăng nhập bằng secret đã được cấp, không yêu cầu nhập thủ công. Nếu dùng Buildx để build và push trực tiếp, có thể thay các bước build/push bằng một lệnh buildx build với hai tag và --push. Sau đó ghi nhận digest và dùng nó cho deployment.

## 17. Những nhầm lẫn thường gặp

### Dockerfile và image là một

Dockerfile là mô tả quy trình build; image là artifact được tạo ra từ Dockerfile, build context và các đầu vào liên quan.

### Build context là thư mục chứa Dockerfile

Context là đường dẫn được truyền ở cuối lệnh build. Dockerfile có thể nằm ở nơi khác thông qua -f. COPY và ADD thông thường lấy dữ liệu từ context.

### Đặt tag mới nghĩa là đã build image mới

Tag chỉ là tên tham chiếu đến image. Muốn nội dung thay đổi, cần build lại từ đầu vào mới.

### Tag là định danh bất biến

Tag có thể được cập nhật. Digest mới là định danh nội dung phù hợp để ghi nhận chính xác artifact đã phát hành.

### --no-cache tự động tải base image mới

--no-cache vô hiệu hóa việc tái sử dụng build cache. --pull mới yêu cầu kiểm tra hoặc tải lại image nền theo policy. Hai tùy chọn giải quyết hai vấn đề khác nhau.

### Buildx luôn đưa image vào local image store

Output phụ thuộc builder driver và tùy chọn output. Dùng --load khi muốn nạp image một platform vào local store hoặc --push khi muốn xuất lên registry.

### Push thành công nghĩa là image đã được kiểm thử

Push chỉ xác nhận registry nhận artifact. Cần kiểm tra metadata, digest và smoke test trước khi phát hành hoặc deploy.

## Tự kiểm tra

1. Build context được xác định bởi phần nào trong lệnh docker build? Dockerfile có bắt buộc nằm ở root của context không?
2. Viết lệnh build image orders-api với tag 1.4.2 từ thư mục hiện tại.
3. Làm thế nào để gắn cả version tag và commit tag trong cùng một lần build?
4. docker image tag khác docker build như thế nào?
5. Vì sao tag latest không phù hợp làm định danh duy nhất trong quy trình triển khai?
6. Khi nào dùng --load và khi nào dùng --push trong docker buildx build?
7. --pull và --no-cache giải quyết hai vấn đề gì?
8. Vì sao nên lưu digest sau khi push image lên registry?
9. Cần kiểm tra những trường nào trong docker image inspect trước khi phát hành image?
10. Hãy mô tả quy trình build, tag, smoke test, push và ghi nhận digest cho một ứng dụng.

Khi có thể tạo image từ đúng context, gắn tag theo quy ước, xác minh metadata và phân phối artifact lên registry, người học đã hoàn thành bước build và định danh image để chuyển sang các công đoạn triển khai container.

