# Xây dựng image container trong CI

Bài học thuộc chương **Đóng gói và xuất bản** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Sau khi ứng dụng đã được build và kiểm thử, pipeline có thể đóng gói nó thành container image để chạy nhất quán trên máy phát triển, môi trường kiểm thử và production. Image cần chứa ứng dụng cùng runtime và thư viện cần thiết, đồng thời loại bỏ công cụ build, source không cần thiết và thông tin bí mật. Job CI sẽ tạo image, gắn nhãn có thể truy vết, xác thực với container registry rồi đẩy image lên nơi các môi trường triển khai có thể lấy về.

Sau bài học, bạn có thể:

- Giải thích vai trò của Dockerfile, build context, image tag và container registry.
- Viết Dockerfile gọn bằng runtime image và người dùng không có quyền cao.
- Dùng Docker-in-Docker (DinD) trong GitLab CI để build và push image.
- Cấu hình Runner, TLS, registry credentials và rules phù hợp.
- Gắn tag image theo commit để truy vết nguồn build.
- Phân biệt container image trong registry với GitLab job artifact.
- Nhận biết rủi ro của privileged runner, Docker socket và secrets trong build context.

## 1. Luồng xây dựng image trong pipeline

Một pipeline đóng gói ứng dụng thành container image thường đi qua các bước:

1. Lấy source code và chạy kiểm thử.
2. Tạo sản phẩm ứng dụng như JAR hoặc WAR.
3. Chuẩn bị Dockerfile và build context.
4. Runner khởi động builder, đọc Dockerfile và tạo các image layer.
5. Job xác thực với registry.
6. Job gắn tag và push image lên registry.
7. Job triển khai hoặc hệ thống runtime lấy image theo tag hoặc digest.

~~~mermaid
flowchart TD
    A[Commit source code] --> B[Build và kiểm thử ứng dụng]
    B --> C[Tạo JAR/WAR]
    C --> D[Chuẩn bị Dockerfile và build context]
    D --> E[Runner build container image]
    E --> F[Đăng nhập container registry]
    F --> G[Push image với tag theo commit]
    G --> H[Deploy lấy image từ registry]
~~~

Container image là gói triển khai bất biến theo nội dung các layer và manifest tại thời điểm build. Tag như `app:main` có thể được cập nhật để trỏ sang image mới; tag theo commit SHA giúp xác định image được tạo từ commit nào. Khi cần bảo đảm chính xác tuyệt đối nội dung triển khai, có thể lưu và triển khai theo image digest.

## 2. Dockerfile mô tả image cần tạo

Dockerfile khai báo image nền, thư mục làm việc, file cần sao chép, cấu hình runtime và lệnh khởi động container. Với ứng dụng Java đã được build ở job trước, image runtime chỉ cần JRE và file JAR:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

COPY target/app.jar /app/app.jar

USER 10001

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong ví dụ:

- `FROM` chọn runtime image có Java 21 JRE.
- `WORKDIR` đặt thư mục làm việc cho tiến trình.
- `COPY` đưa JAR đã build vào image.
- `USER 10001` chạy ứng dụng bằng UID không phải root.
- `EXPOSE` ghi nhận cổng ứng dụng dự kiến lắng nghe; nó không tự publish cổng ra host.
- `ENTRYPOINT` khai báo lệnh khởi động ứng dụng.

Tên file JAR và cổng cần khớp với dự án thực tế. Nếu ứng dụng cần ghi file, hãy cấp quyền cho đúng thư mục dữ liệu; tránh chạy toàn bộ container bằng root chỉ để khắc phục lỗi quyền.

### Build nhiều giai đoạn

Nếu muốn Docker tự build ứng dụng bên trong image, có thể dùng multi-stage build. Giai đoạn đầu chứa Maven/JDK và source; giai đoạn cuối chỉ nhận file JAR:

~~~dockerfile
FROM maven:3.9.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -ntp dependency:go-offline

COPY src/ src/
RUN mvn -B -ntp package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Builder stage giữ compiler, Maven và source; runtime stage chỉ chứa JRE và JAR. Nhờ vậy image cuối thường nhỏ hơn và ít công cụ hơn. Trong ví dụ này, thay `app.jar` theo tên artifact thực tế. Với Maven multi-module, cần sao chép thêm POM hoặc module cần thiết trước khi chạy build để tận dụng layer cache.

Nếu pipeline đã build và kiểm thử JAR trong job riêng, Dockerfile runtime-only ở phần trên tránh build lại ứng dụng. Nếu Dockerfile tự build ứng dụng, cần quyết định rõ bước kiểm thử nào chạy trong pipeline và tránh vô tình bỏ qua kiểm thử khi đóng gói.

## 3. Giới hạn build context bằng .dockerignore

Build context là tập file Docker client gửi cho builder để thực hiện lệnh COPY và ADD. Khi chạy `docker build .`, dấu chấm chỉ thư mục hiện tại làm build context. Nếu context chứa .git, cache dependency, file cấu hình hoặc credential, chúng có thể bị gửi đến builder và có nguy cơ bị sao chép vào layer.

Với Dockerfile runtime-only ở trên, file `target/app.jar` phải có mặt trong context. Có thể tạo `.dockerignore` như sau:

~~~text
.git
.gitlab
.m2/
.gradle/
.env
*.pem
*.key
target/*
!target/app.jar
~~~

Quy tắc cuối loại các file trong `target/` nhưng giữ lại `target/app.jar` để Dockerfile sao chép. Điều chỉnh danh sách theo cấu trúc repository; không loại file mà Dockerfile cần. Không dựa vào .dockerignore như cơ chế duy nhất để bảo vệ secret: không đưa credential vào workspace hoặc build context ngay từ đầu.

## 4. Chọn cách build image trong GitLab CI

GitLab Runner không tự cung cấp Docker daemon cho mọi executor. Job cần một builder có quyền tạo image và đẩy image lên registry. Các cách thường gặp:

| Cách build | Cách hoạt động | Ưu điểm | Điểm cần kiểm soát |
|---|---|---|---|
| Docker-in-Docker (DinD) | Job dùng Docker CLI kết nối đến Docker daemon chạy trong service container. | Dễ tích hợp với Docker CLI và Dockerfile hiện có. | Thường cần Runner ở chế độ privileged; cần cấu hình TLS và cô lập Runner. |
| Docker socket binding | Job dùng Docker daemon của host qua socket được mount. | Không cần chạy daemon thứ hai. | Job có thể điều khiển daemon host, tạo rủi ro lớn với máy Runner và các workload khác. |
| Rootless BuildKit hoặc Buildah | Builder chạy theo mô hình không yêu cầu quyền root của Docker daemon, tùy cấu hình Runner. | Có thể giảm nhu cầu privileged và hỗ trợ build hiện đại. | Cần thiết lập riêng cho storage, networking, registry auth và cache. |

Bài học dùng DinD để minh họa vì nó thể hiện rõ quan hệ giữa job container, service container và Docker daemon. Với môi trường có yêu cầu bảo mật cao, hãy đánh giá builder rootless và chính sách Runner trước khi chọn cách triển khai.

## 5. Cấu hình Runner cho Docker-in-Docker

Với Docker executor, DinD thường yêu cầu Runner cho phép privileged mode để service daemon có thể khởi động các thành phần cần thiết. Quản trị viên cấu hình Runner chuyên dụng cho workload build image, ví dụ trong `config.toml`:

~~~toml
[[runners]]
  name = "container-image-builder"
  executor = "docker"

  [runners.docker]
    privileged = true
    volumes = ["/certs/client", "/cache"]
~~~

Đây là đoạn cấu hình minh họa, không phải file cấu hình hoàn chỉnh. Runner cần được đăng ký, gắn tag phù hợp và chỉ nhận workload đã được tin cậy. Volume `/certs/client` cho phép Docker CLI trong job truy cập client certificate do DinD service tạo khi bật TLS. Cấu hình volume và privileged mode phải được quản trị viên thiết lập ở Runner; khai báo biến trong .gitlab-ci.yml không tự cấp các quyền này.

Privileged mode làm giảm đáng kể ranh giới cô lập giữa container và host. Không dùng Runner privileged dùng chung cho pipeline chạy mã tùy ý từ fork hoặc dự án không cùng mức độ tin cậy. Hãy tách Runner, giới hạn tag, protected refs và quyền truy cập registry.

## 6. Build và push image bằng GitLab Container Registry

Nếu GitLab Container Registry được bật cho dự án, GitLab cung cấp các biến CI/CD tích hợp:

| Biến | Ý nghĩa |
|---|---|
| `CI_REGISTRY` | Hostname của GitLab Container Registry. |
| `CI_REGISTRY_IMAGE` | Đường dẫn image gốc của dự án trong registry. |
| `CI_REGISTRY_USER` | Tên người dùng xác thực trong job. |
| `CI_REGISTRY_PASSWORD` | Mật khẩu job-scoped, thường tương ứng với CI job token. |
| `CI_COMMIT_SHA` | SHA đầy đủ của commit đang chạy pipeline. |
| `CI_COMMIT_REF_SLUG` | Tên ref đã chuẩn hóa để dùng trong tag hoặc key. |

Ví dụ pipeline build JAR trước, sau đó build và push image:

~~~yaml
stages:
  - build
  - image

build_java:
  stage: build
  image: maven:3.9.9-eclipse-temurin-21
  script:
    - mvn -B -ntp package
  artifacts:
    paths:
      - target/app.jar
    expire_in: 1 week

build_container_image:
  stage: image
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  tags:
    - docker-privileged
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: /certs
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: /certs/client
  needs:
    - job: build_java
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG'
    - when: never
  before_script:
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker info
    - docker build --pull --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

Trong ví dụ:

- `build_java` tạo JAR và upload dưới dạng artifact.
- `build_container_image` tải artifact bằng `needs`, vì vậy `target/app.jar` có mặt trong build context.
- Docker CLI kết nối đến DinD service qua hostname `docker` và cổng TLS 2376.
- `docker login` đọc password từ stdin, tránh đưa password trực tiếp vào tham số dòng lệnh.
- Image được gắn tag bằng commit SHA và push vào đường dẫn của dự án.
- `rules` chỉ cho phép push image ở default branch hoặc pipeline tag; điều này giúp giới hạn việc ghi registry vào ref đã chọn.

Phiên bản Docker CLI và DinD trong ví dụ cần tương thích và được pin cùng phiên bản. Hãy cập nhật sang phiên bản đã được tổ chức phê duyệt và kiểm tra tương thích Runner trước khi dùng. Runner phải có tag `docker-privileged`, bật privileged mode và mount volume chứng chỉ như phần trước. Nếu TLS volume chưa được cấu hình đúng, job có thể báo lỗi kết nối đến daemon hoặc không tìm thấy client certificate.

Nếu registry ngoài GitLab được sử dụng, thay các biến registry tích hợp bằng hostname và credential lưu trong CI/CD variables được bảo vệ. Không ghi username/password cố định vào YAML.

## 7. Chọn tag image có thể truy vết

Một image có thể được gắn nhiều tag, nhưng mỗi tag có ý nghĩa khác nhau:

| Tag | Đặc điểm | Cách sử dụng |
|---|---|---|
| Commit SHA | Gắn với một commit cụ thể, thuận tiện truy vết. | Phù hợp cho triển khai và rollback theo phiên bản source. |
| Branch slug | Thường được cập nhật theo commit mới của branch. | Phù hợp cho môi trường thử nghiệm liên tục. |
| Version/release tag | Gắn với một bản phát hành đã được đặt tên. | Phù hợp cho release khi quy tắc tag được kiểm soát. |
| `latest` | Tag di động, có thể trỏ đến image khác theo thời gian. | Chỉ nên dùng như nhãn tiện lợi, không phải định danh duy nhất để triển khai. |

Tag commit SHA giúp xác định nguồn build nhưng registry vẫn có thể cho phép ghi đè tag. Nếu cần bảo đảm tag release không bị thay đổi, bật chính sách immutable tag hoặc quyền ghi phù hợp ở registry. Với triển khai có yêu cầu tái lập cao, ghi lại digest do registry trả về và triển khai bằng dạng `image@sha256:...`.

Không đưa trực tiếp tên branch hoặc tag Git chưa chuẩn hóa vào Docker tag. Tên ref có thể chứa ký tự không hợp lệ với quy tắc tag image. `CI_COMMIT_REF_SLUG` là dạng chuẩn hóa phù hợp hơn cho tag branch; tag phát hành nên tuân theo quy ước phiên bản rõ ràng.

## 8. Bảo vệ registry credentials và build secrets

Job build image thường cần quyền push vào registry. Credential chỉ nên tồn tại trong phạm vi job và có quyền tối thiểu:

- Dùng `CI_REGISTRY_USER`/`CI_REGISTRY_PASSWORD` khi đẩy vào GitLab Container Registry.
- Với registry ngoài, lưu credential trong CI/CD variables được masked và protected; chỉ cấp cho pipeline từ protected refs.
- Không ghi credential trong Dockerfile bằng `ENV` hoặc `ARG`.
- Không sao chép `settings.xml`, `.npmrc`, `gradle.properties`, `.env`, private key hoặc kubeconfig vào image.
- Không in biến bí mật ra log và không lưu chúng trong cache/artifact.

Nếu quá trình build cần tải dependency từ repository riêng, hãy dùng cơ chế secret mount được builder hỗ trợ (ví dụ BuildKit secret) hoặc chuẩn bị dependency trong job trước rồi chỉ đưa sản phẩm cần thiết vào build context. `ARG` và `ENV` không phải kho secret; giá trị có thể xuất hiện trong metadata hoặc layer history tùy cách dùng.

File .dockerignore giúp loại các file không cần thiết khỏi context, nhưng không thay thế phân quyền và quản lý secret. Một job có quyền push image có thể xuất bản mọi file được đưa vào layer; hãy kiểm tra Dockerfile và build context trước khi cấp quyền.

## 9. Giảm kích thước và tăng tính tái lập của image

Image gọn giúp tải nhanh, giảm dung lượng registry và giảm bề mặt tấn công. Có thể áp dụng:

1. Dùng multi-stage build để loại compiler và build tools khỏi runtime image.
2. Chọn runtime image tối thiểu nhưng vẫn được cập nhật bảo mật và tương thích ứng dụng.
3. Chỉ COPY JAR/WAR và file runtime cần thiết.
4. Dùng .dockerignore để loại .git, cache, test output và file không liên quan.
5. Chạy ứng dụng bằng UID không phải root và chỉ cấp quyền ghi cần thiết.
6. Pin base image bằng tag phiên bản rõ ràng; với yêu cầu tái lập nghiêm ngặt, pin digest.
7. Gắn OCI labels như revision để truy vết source commit.
8. Quét image và dependency trước khi triển khai.

`docker build --pull` yêu cầu builder kiểm tra/pull base image được tham chiếu. Nếu Dockerfile chỉ dùng tag di động như `latest`, cùng một commit có thể tạo image khác ở lần build sau khi tag nền thay đổi. Pin digest giúp xác định chính xác base image; cập nhật digest nên được thực hiện như một thay đổi có review.

## 10. Build cache của Docker và cache của GitLab

Docker builder có cơ chế cache layer dựa trên các lệnh Dockerfile và nội dung build context. GitLab CI cache lưu các đường dẫn trong workspace để tái sử dụng giữa job/pipeline. Hai cơ chế không giống nhau:

| Cơ chế | Dữ liệu lưu | Mục tiêu |
|---|---|---|
| Docker layer/build cache | Kết quả các bước Dockerfile có thể tái sử dụng | Tránh chạy lại các layer không thay đổi. |
| GitLab CI cache | Thư mục dependency hoặc dữ liệu có thể tái tạo trong workspace | Giảm tải dependency hoặc dữ liệu chuẩn bị ở lần chạy sau. |
| GitLab artifacts | File đầu ra của job như JAR/WAR hoặc báo cáo | Chuyển file cụ thể giữa các job hoặc lưu để tải xuống. |
| Container registry | Image manifest và các layer đã push | Phân phối image đến môi trường chạy. |

Ví dụ Dockerfile multi-stage nên sao chép file khai báo dependency trước source để các layer tải dependency có thể được tái sử dụng khi source thay đổi nhưng manifest không đổi. Với Maven, có thể COPY `pom.xml` rồi chạy `dependency:go-offline`, sau đó mới COPY source. Với Gradle, thứ tự COPY cần phản ánh các file wrapper, settings và build scripts trước source.

Nếu dùng BuildKit/Buildx, có thể cấu hình cache import/export tới registry. Hãy tách cache tag khỏi tag phát hành, giới hạn quyền ghi và tránh nhiều pipeline ghi cùng một cache tag mà không có chiến lược phối hợp. Cache builder cũng chỉ là tối ưu; build phải chạy được khi cache trống.

## 11. Chẩn đoán lỗi build và push image

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Cannot connect to the Docker daemon | `DOCKER_HOST` sai, service chưa sẵn sàng hoặc Runner không hỗ trợ DinD. | Kiểm tra alias `docker`, cổng 2376, log service và cấu hình Runner. |
| TLS certificate error | Thiếu volume `/certs/client`, sai `DOCKER_CERT_PATH` hoặc TLS chưa bật đồng bộ. | Kiểm tra `DOCKER_TLS_CERTDIR`, `DOCKER_TLS_VERIFY` và mount chứng chỉ trên Runner. |
| DinD service không khởi động | Runner chưa bật privileged mode hoặc môi trường không cho phép daemon. | Dùng Runner chuyên dụng đã cấu hình quyền phù hợp hoặc chọn builder khác. |
| `docker login` bị từ chối | Registry chưa bật, credential hết hạn hoặc token thiếu quyền push. | Kiểm tra `CI_REGISTRY`, quyền job token và protected variables. |
| `COPY target/app.jar` không tìm thấy file | Artifact chưa được tải hoặc đường dẫn/tên JAR khác thực tế. | Kiểm tra `needs:artifacts`, `artifacts:paths` và nội dung workspace. |
| Build context quá lớn | Thiếu .dockerignore hoặc context chứa cache/source không cần thiết. | Giới hạn context và loại file không liên quan. |
| Image push bị từ chối | Job không có quyền ghi repository hoặc tag bị policy chặn. | Kiểm tra project registry, quyền token và quy tắc immutable tag. |
| Image không chạy ở runtime | Sai entrypoint, thiếu file, sai port hoặc runtime image không tương thích. | Chạy container thử, xem log và xác minh Dockerfile cuối cùng. |
| Image chứa file bí mật | Secret bị COPY vào context hoặc layer. | Loại secret khỏi workspace/context; xoay vòng credential đã lộ và build lại image. |

Khi debug, tách lỗi theo giai đoạn: Runner chuẩn bị service, kết nối daemon, xác thực registry, build layer, push manifest/layer. `docker info` giúp xác nhận CLI đã kết nối daemon trước khi bắt đầu build. Không tắt TLS hoặc mở daemon không xác thực như cách khắc phục mặc định.

## 12. Quy trình kiểm tra trước khi dùng image

Trước khi cho phép job push image:

1. Xác nhận Dockerfile tạo đúng runtime image và lệnh khởi động.
2. Xác nhận build context chỉ chứa file cần thiết; kiểm tra .dockerignore.
3. Xác nhận JAR/WAR đã được build và kiểm thử trong job trước.
4. Kiểm tra Runner tag, executor, privileged mode và TLS volume.
5. Kiểm tra image client và DinD service dùng phiên bản tương thích, được pin.
6. Đăng nhập registry bằng credential job-scoped hoặc protected variable.
7. Build và push tag gắn với commit SHA.
8. Xác nhận image xuất hiện trong registry và có thể pull bằng một job hoặc môi trường thử nghiệm.
9. Quét image, kiểm tra layer và metadata; không để secret hoặc công cụ build không cần thiết trong runtime image.
10. Chỉ cho phép pipeline từ ref đáng tin cậy push vào repository/tag phát hành.

## 13. Tự kiểm tra

**Tình huống 1:** Job đã tạo được JAR nhưng lệnh COPY target/app.jar trong Dockerfile báo không tìm thấy file. Cần kiểm tra điều gì?

Đáp án: kiểm tra artifact từ job build có được khai báo trong artifacts:paths và tải vào job image qua needs với artifacts: true hay không. Đồng thời xác nhận đường dẫn và tên file trùng với Dockerfile.

**Tình huống 2:** Job DinD báo không kết nối được daemon tại tcp://docker:2376. Những cấu hình nào cần kiểm tra?

Đáp án: kiểm tra service có alias docker, DOCKER_HOST, TLS variables, volume /certs/client và Runner có cấu hình privileged phù hợp hay không.

**Tình huống 3:** Vì sao không nên dùng Docker socket của host cho mọi job đến từ merge request bên ngoài?

Đáp án: job có thể điều khiển Docker daemon của host thông qua socket và tạo container hoặc mount tài nguyên với quyền rộng. Mã không đáng tin cậy có thể khai thác quyền đó để ảnh hưởng đến máy Runner.

**Tình huống 4:** Image được push với tag latest. Có thể dùng tag này làm định danh duy nhất cho lần triển khai production không?

Đáp án: không nên. latest là tag di động và có thể trỏ sang image khác. Dùng tag commit SHA hoặc digest để xác định chính xác image cần triển khai.

**Tình huống 5:** Một Dockerfile có ENV REGISTRY_PASSWORD=... để tải dependency riêng. Rủi ro là gì?

Đáp án: giá trị có thể bị lưu trong image metadata hoặc layer history. Hãy dùng secret mount của builder hoặc chuẩn bị dependency bằng secret trong job trước, không ghi credential vào Dockerfile hay layer.

**Tình huống 6:** Tại sao cần .dockerignore dù pipeline đã có .gitignore?

Đáp án: .gitignore điều khiển file Git theo dõi; Docker builder không tự dùng nó để loại file khỏi build context. .dockerignore xác định riêng file nào được gửi cho builder.

Xây dựng image trong CI kết nối kết quả build đã kiểm thử với nơi phân phối container. Dockerfile quyết định nội dung runtime, Runner cung cấp builder, registry lưu image và tag/digest giúp triển khai đúng phiên bản. Khi giới hạn build context, bảo vệ quyền builder và quản lý credentials đúng cách, pipeline có thể tạo image có thể truy vết và triển khai an toàn hơn.

## Tài liệu tham khảo

- [GitLab: Build and push container images](https://docs.gitlab.com/ci/docker/)
- [GitLab Container Registry](https://docs.gitlab.com/user/packages/container_registry/)
- [GitLab Docker-in-Docker](https://docs.gitlab.com/ci/docker/using_docker_build/)
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker build context and .dockerignore](https://docs.docker.com/build/concepts/context/)
- [Docker build best practices](https://docs.docker.com/build/building/best-practices/)
