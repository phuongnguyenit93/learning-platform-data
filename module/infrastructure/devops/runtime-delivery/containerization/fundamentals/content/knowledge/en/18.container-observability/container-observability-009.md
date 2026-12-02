# Gắn label hoặc metadata để liên kết container với phiên bản triển khai

Khi một ứng dụng chạy qua nhiều lần build và triển khai, chỉ nhìn tên container hoặc image tag thường không đủ để biết chính xác container đang chạy bản mã nguồn nào, được build từ pipeline nào và thuộc release nào. Docker labels cho phép gắn các cặp key-value vào image hoặc container để tra cứu, phân loại và liên kết tài nguyên runtime với thông tin phát hành.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu image, runtime, vòng đời container và cách quan sát hệ thống đang chạy. Bài học này giải thích sự khác nhau giữa metadata của image và container, cách đặt label nhất quán, cách truy vấn bằng Docker CLI/Compose và giới hạn của label khi dùng làm bằng chứng về nguồn gốc artifact.

## 1. Label là gì?

Docker label là một cặp key-value dạng chuỗi được gắn vào Docker object, chẳng hạn image, container, network hoặc volume. Label giúp bổ sung metadata để người vận hành và công cụ tự động nhận diện tài nguyên.

Ví dụ một container có thể mang các thông tin:

| Key | Value minh họa | Ý nghĩa |
|---|---|---|
| `org.example.environment` | `production` | Môi trường triển khai |
| `org.example.release` | `2026.12.1` | Tên release |
| `org.example.deployment.id` | `deploy-8472` | Lần triển khai cụ thể |
| `org.opencontainers.image.revision` | `a1b2c3d4` | Commit tạo image |
| `org.opencontainers.image.version` | `2.7.0` | Phiên bản phần mềm |

Label giúp trả lời câu hỏi “container này thuộc release nào?” hoặc “hãy liệt kê các container production của dịch vụ payments”. Giá trị label do người tạo tài nguyên cung cấp; Docker không tự xác minh nội dung đó có đúng với image hoặc source code hay không.

## 2. Phân biệt image label và container label

Image và container có vòng đời khác nhau, vì vậy metadata nên được đặt đúng phạm vi:

| Loại metadata | Gắn vào | Thời điểm xác định | Ví dụ |
|---|---|---|---|
| Image label | Image config | Khi build hoặc đóng gói image | Source repository, commit SHA, version, build timestamp |
| Container label | Container config | Khi tạo container | Environment, deployment ID, team, release rollout |
| Compose labels | Container do Compose tạo | Khi Compose tạo/recreate service | Project, service, environment, release |
| OCI manifest/index annotations | OCI manifest hoặc image index | Khi đóng gói/publish artifact | Metadata ở cấp manifest/platform/index |

Image label mô tả artifact được build. Container label mô tả instance được triển khai. Một image cùng digest có thể chạy ở staging và production, vì vậy không nên bake thông tin deployment-specific như production/staging vào image nếu cùng artifact được dùng ở nhiều môi trường.

Ngược lại, commit SHA và version của phần mềm nên được gắn vào image để metadata vẫn đi theo artifact khi image được push, pull hoặc chạy ở host khác.

## 3. Quy ước đặt tên label

Chọn key ổn định, có namespace để tránh xung đột với công cụ hoặc tổ chức khác. Ví dụ:

- `org.opencontainers.image.*`: các key metadata image được sử dụng rộng rãi trong hệ sinh thái OCI.
- `com.example.*`: namespace riêng của một tổ chức hoặc sản phẩm.
- `io.company.platform.*`: namespace nội bộ theo convention của tổ chức.

Không dùng key quá chung như `version`, `team` hoặc `env` nếu nhiều hệ thống cùng quản lý Docker objects. Một namespace rõ ràng giúp filter và tự động hóa ít nhầm lẫn hơn.

Nên thống nhất:

- Cách viết key, ví dụ chữ thường và dấu chấm phân cấp.
- Tên môi trường hợp lệ: `development`, `staging`, `production`.
- Format version và commit SHA.
- Trường nào bắt buộc trên mọi image/container.
- Trường nào chỉ xuất hiện ở deployment runtime.
- Cách xử lý giá trị không có hoặc chưa xác định.

Docker label values là chuỗi. Nếu cần số, boolean hoặc timestamp, hãy chuẩn hóa biểu diễn và timezone để công cụ downstream phân tích nhất quán.

## 4. Các key metadata image thường dùng

OCI Image Specification định nghĩa một số tên annotation phổ biến trong namespace `org.opencontainers.image`. Những key này thường được dùng làm convention cho metadata image; khi đưa vào Dockerfile `LABEL`, chúng được lưu như image config labels. OCI annotations gắn trực tiếp vào manifest/index là một lớp metadata riêng, không đồng nhất với image config labels.

| Key | Nội dung |
|---|---|
| `org.opencontainers.image.created` | Thời điểm tạo artifact |
| `org.opencontainers.image.authors` | Tác giả hoặc nhóm chịu trách nhiệm |
| `org.opencontainers.image.url` | URL liên quan đến image |
| `org.opencontainers.image.documentation` | URL tài liệu |
| `org.opencontainers.image.source` | URL source repository |
| `org.opencontainers.image.version` | Version của phần mềm |
| `org.opencontainers.image.revision` | Revision/commit trong source repository |
| `org.opencontainers.image.vendor` | Nhà cung cấp |
| `org.opencontainers.image.licenses` | License |
| `org.opencontainers.image.title` | Tên dễ đọc |
| `org.opencontainers.image.description` | Mô tả image |
| `org.opencontainers.image.base.name` | Image nền được dùng |
| `org.opencontainers.image.base.digest` | Digest của image nền |

Không phải mọi key đều bắt buộc. Chọn tập trường có thể được pipeline điền tự động và có giá trị khi điều tra release.

## 5. Gắn label vào image bằng Dockerfile

Dockerfile hỗ trợ chỉ thị `LABEL`. Ví dụ:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY build/libs/service.jar /app/service.jar

ARG APP_VERSION=0.0.0-dev
ARG VCS_REF=unknown
ARG BUILD_DATE=unknown
ARG SOURCE_URL=https://example.com/team/service

LABEL org.opencontainers.image.title="payments-api" \
      org.opencontainers.image.description="Payments API service" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="${SOURCE_URL}"

ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Build image và truyền metadata từ pipeline:

~~~bash
docker build \
  --build-arg APP_VERSION=2.7.0 \
  --build-arg VCS_REF=a1b2c3d4 \
  --build-arg BUILD_DATE=2026-12-01T05:00:00Z \
  --build-arg SOURCE_URL=https://example.com/team/payments-api \
  -t registry.example.com/team/payments-api:2.7.0 .
~~~

Các giá trị trên là ví dụ. Trong pipeline thực tế, version, commit và build date phải lấy từ release metadata hoặc hệ thống source control/build, không nhập thủ công theo trí nhớ.

Dockerfile `ARG` dùng để truyền giá trị lúc build. Không truyền password, access token hoặc private key bằng build arg để ghi vào label. Build arg và label có thể xuất hiện trong metadata hoặc build history; secret phải được cấp qua cơ chế secret mount/build secret phù hợp.

## 6. Gắn label lúc build bằng CLI

Có thể thêm hoặc ghi đè image label khi build:

~~~bash
docker build \
  --label org.opencontainers.image.version=2.7.0 \
  --label org.opencontainers.image.revision=a1b2c3d4 \
  --label org.example.build.pipeline=ci-1842 \
  -t payments-api:2.7.0 .
~~~

Với Buildx:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.version=2.7.0 \
  --label org.opencontainers.image.revision=a1b2c3d4 \
  --push \
  -t registry.example.com/team/payments-api:2.7.0 .
~~~

Buildx có thể publish image index cùng các manifest theo platform. Label trong image config thuộc từng image/platform; OCI annotations ở index/manifest cần được thiết lập bằng tùy chọn hoặc công cụ hỗ trợ annotation riêng. Không giả định một image config label tự động trở thành annotation của mọi manifest/index.

## 7. Kiểm tra image labels

Xem toàn bộ metadata image:

~~~bash
docker image inspect payments-api:2.7.0
~~~

Chỉ xem labels:

~~~bash
docker image inspect \
  --format '{{json .Config.Labels}}' \
  payments-api:2.7.0
~~~

Lấy một giá trị cụ thể:

~~~bash
docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  payments-api:2.7.0
~~~

Nếu key không tồn tại, kết quả có thể rỗng hoặc nil tùy template và dữ liệu. Pipeline nên kiểm tra label bắt buộc trước khi publish.

Image label được lưu trong image config. Khi push/pull image, metadata này đi cùng image artifact. Nếu tạo image mới từ base image có labels, labels của base có thể được kế thừa; khi khai báo cùng key ở image mới, giá trị mới sẽ ghi đè theo quy tắc build.

## 8. Gắn label vào container khi tạo

Container label được chỉ định lúc tạo container bằng `--label`:

~~~bash
docker run -d --name payments-api \
  --label org.example.environment=production \
  --label org.example.release=2.7.0 \
  --label org.example.deployment.id=deploy-8472 \
  --label org.example.owner=payments-team \
  registry.example.com/team/payments-api:2.7.0
~~~

Các label này mô tả instance cụ thể. Nếu cùng image chạy ở staging, container staging có thể dùng `environment=staging` trong khi image label vẫn giữ version và commit như cũ.

Xem labels của container:

~~~bash
docker inspect \
  --format '{{json .Config.Labels}}' \
  payments-api
~~~

Lấy deployment ID:

~~~bash
docker inspect \
  --format '{{index .Config.Labels "org.example.deployment.id"}}' \
  payments-api
~~~

Container labels được xác định khi container được tạo. Docker không cung cấp lệnh `docker update --label` để sửa label của container hiện tại. Khi metadata cần thay đổi, tạo container mới với labels mới thông qua lệnh triển khai hoặc Compose.

## 9. Kết hợp image labels và container labels

Một mô hình metadata hữu ích:

| Nhóm | Ví dụ key | Nguồn dữ liệu |
|---|---|---|
| Artifact identity | `org.opencontainers.image.version` | Release version |
| Source identity | `org.opencontainers.image.revision` | Git commit SHA |
| Source location | `org.opencontainers.image.source` | Repository URL |
| Build identity | `org.example.build.id` | CI pipeline |
| Deployment environment | `org.example.environment` | Deployment config |
| Deployment identity | `org.example.deployment.id` | Release/deployment controller |
| Runtime service | `org.example.service` | Service definition |
| Ownership | `org.example.owner` | Team/service catalog |

Ví dụ image có:

~~~text
org.opencontainers.image.version=2.7.0
org.opencontainers.image.revision=a1b2c3d4
org.opencontainers.image.source=https://example.com/team/payments-api
~~~

Container production có thêm:

~~~text
org.example.environment=production
org.example.deployment.id=deploy-8472
org.example.release=2.7.0
org.example.owner=payments-team
~~~

Khi điều tra một container, đọc container labels để biết môi trường/deployment, sau đó lấy image ID/digest để truy ngược image labels, SBOM và scan report.

## 10. Lọc container bằng label

Docker CLI hỗ trợ lọc danh sách container:

~~~bash
docker ps --filter "label=org.example.environment=production"
~~~

Lọc theo release:

~~~bash
docker ps -a --filter "label=org.example.release=2.7.0"
~~~

Lọc theo sự tồn tại của key:

~~~bash
docker ps -a --filter "label=org.example.deployment.id"
~~~

Kết hợp nhiều điều kiện:

~~~bash
docker ps -a \
  --filter "label=org.example.environment=production" \
  --filter "label=org.example.owner=payments-team"
~~~

Các filter label được kết hợp theo điều kiện AND giữa những filter riêng. Hãy xác minh cú pháp và semantics theo phiên bản Docker CLI đang dùng nếu xây script tự động.

Có thể lọc image theo label:

~~~bash
docker image ls --filter "label=org.opencontainers.image.version=2.7.0"
~~~

Filter giúp lập inventory nhanh, nhưng chỉ tìm được tài nguyên đã được gắn metadata theo convention. Container thiếu label không xuất hiện trong kết quả filter đó; vì vậy cần có policy kiểm tra metadata bắt buộc khi tạo hoặc triển khai.

## 11. Gắn label trong Docker Compose

Compose cho phép khai báo labels dưới dạng mapping hoặc danh sách:

~~~yaml
services:
  api:
    image: registry.example.com/team/payments-api:2.7.0
    labels:
      org.example.environment: production
      org.example.release: "2.7.0"
      org.example.deployment.id: deploy-8472
      org.example.owner: payments-team

  worker:
    image: registry.example.com/team/payments-worker:2.7.0
    labels:
      - "org.example.environment=production"
      - "org.example.release=2.7.0"
      - "org.example.owner=payments-team"
~~~

Compose gắn các label này vào container được tạo cho service. Giá trị có thể được thay bằng interpolation:

~~~yaml
services:
  api:
    image: "${API_IMAGE}"
    labels:
      org.example.environment: "${DEPLOY_ENV}"
      org.example.release: "${RELEASE_VERSION}"
      org.example.deployment.id: "${DEPLOYMENT_ID}"
~~~

Truyền giá trị từ môi trường triển khai hoặc file env:

~~~bash
DEPLOY_ENV=production RELEASE_VERSION=2.7.0 DEPLOYMENT_ID=deploy-8472 docker compose up -d
~~~

Trên shell Windows PowerShell, cú pháp đặt biến môi trường trước lệnh khác với Bash; có thể đặt biến bằng `$env:DEPLOY_ENV = "production"` trước khi chạy Compose. Không sao chép nguyên cú pháp Bash vào PowerShell.

Kiểm tra cấu hình đã resolve:

~~~bash
docker compose config
~~~

Kiểm tra labels trên container:

~~~bash
docker compose ps -q api
docker inspect --format '{{json .Config.Labels}}' "$(docker compose ps -q api)"
~~~

Lệnh command substitution trên dùng Bash/POSIX shell. Trong PowerShell, có thể lấy ID bằng `docker compose ps -q api` rồi truyền kết quả vào `docker inspect` theo cú pháp PowerShell.

Không tự khai báo key thuộc namespace `com.docker.compose.*`; đây là namespace dành cho Compose và các key thuộc namespace này được Compose quản lý.

## 12. Metadata tự động của Docker Compose

Compose tự gắn một số label nội bộ để nhận diện project, service và container. Các label thường gặp gồm:

- `com.docker.compose.project`: tên project.
- `com.docker.compose.service`: tên service.
- `com.docker.compose.container-number`: thứ tự instance của service.
- `com.docker.compose.oneoff`: container được tạo cho tác vụ one-off hay không.
- `com.docker.compose.config-hash`: hash cấu hình service theo cách Compose quản lý.

Tên và tập label có thể thay đổi theo phiên bản Compose. Xem metadata thực tế bằng `docker inspect`; không dựa vào label nội bộ như một API ổn định nếu không có cam kết từ tài liệu phiên bản.

Các label nội bộ giúp liên kết container với project/service, nhưng không nhất thiết cho biết Git commit, release version hoặc deployment ID. Hãy thêm label thuộc namespace của ứng dụng để phục vụ truy vết phát hành.

## 13. Cập nhật metadata khi triển khai release mới

Vì container labels được chốt lúc tạo container, thay đổi labels trong Compose file thường yêu cầu Compose tạo lại container để áp dụng cấu hình mới:

~~~bash
docker compose up -d api
~~~

Nếu chỉ muốn cập nhật service API và không muốn Compose khởi động các dependency:

~~~bash
docker compose up -d --no-deps api
~~~

Nếu cần buộc recreate:

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

Recreate có thể gây gián đoạn tùy số replica, proxy, health check và cách triển khai. Trước khi thực hiện, kiểm tra dữ liệu có nằm trong volume bền vững và service có khả năng shutdown/startup an toàn.

Lệnh `docker update` điều chỉnh một số resource settings nhưng không sửa labels. Nếu cần metadata mới, cập nhật nguồn khai báo rồi recreate container.

## 14. Liên kết label với image digest

Label giúp tra cứu, nhưng image tag có thể thay đổi nội dung theo thời gian. Để xác định artifact chính xác, ghi nhận digest:

~~~bash
docker image inspect \
  --format '{{.Id}} {{json .RepoDigests}}' \
  registry.example.com/team/payments-api:2.7.0
~~~

- Image ID thường định danh image config/content local.
- Repo digest định danh manifest đã publish trong registry.
- Multi-platform tag có thể trỏ tới image index chứa child manifest cho nhiều platform.

Một container label ghi `release=2.7.0` chỉ là metadata do người triển khai gắn vào. Nó không chứng minh container thực sự chạy digest được phê duyệt. Đối chiếu image reference, image ID/digest và deployment record để xác nhận.

Với image đa kiến trúc, lưu digest của index và platform/child manifest được runtime chọn nếu cần truy vết chi tiết. Có thể xem index:

~~~bash
docker buildx imagetools inspect registry.example.com/team/payments-api:2.7.0
~~~

## 15. Dùng label để liên kết log với release

Một số logging driver cho phép chọn container labels để đính kèm làm metadata log. Ví dụ với driver hỗ trợ tùy chọn `labels`:

~~~bash
docker run -d --name api \
  --label org.example.environment=production \
  --label org.example.release=2.7.0 \
  --log-driver json-file \
  --log-opt labels=org.example.environment,org.example.release \
  example/api:1.0
~~~

Metadata được đính kèm phụ thuộc driver và cấu hình. Có thể dùng:

~~~bash
docker logs --details api
~~~

Nếu dùng Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    labels:
      org.example.environment: production
      org.example.release: "2.7.0"
    logging:
      driver: json-file
      options:
        labels: "org.example.environment,org.example.release"
        max-size: "10m"
        max-file: "3"
~~~

Không phải logging backend nào cũng giữ metadata giống nhau. Hãy kiểm tra record thực tế ở backend trước khi xây dashboard hoặc alert dựa vào label.

## 16. Quy trình CI/CD để gắn metadata nhất quán

Một pipeline có thể tạo metadata từ cùng một nguồn release:

~~~mermaid
flowchart TD
    A[Commit và release version] --> B[CI xác định commit SHA/build ID]
    B --> C[Build image với image labels]
    C --> D[Push image và nhận digest]
    D --> E[Scan, SBOM, sign/provenance]
    E --> F[Deployment tạo container labels]
    F --> G[Inventory và logs liên kết release]
    G --> H[Đối chiếu runtime với release record]
~~~

Các trường nên được tạo tự động:

| Trường | Nguồn đề xuất |
|---|---|
| Image version | Release/tag đã duyệt |
| Revision | Commit SHA |
| Source | Repository URL |
| Created | Build timestamp UTC |
| Build ID | CI run/job ID |
| Image digest | Registry sau khi push |
| Environment | Deployment target |
| Deployment ID | Release controller/pipeline |
| Owner | Service catalog hoặc cấu hình nhóm |

Không lấy version từ tag mutable nếu tag có thể bị ghi đè. Ghi digest do registry trả về vào deployment record và dùng digest làm tham chiếu bất biến khi triển khai nếu nền tảng hỗ trợ.

## 17. Labels không phải chữ ký hay bằng chứng provenance

Label là metadata do bên tạo image/container khai báo. Người có quyền build hoặc tạo container có thể gắn giá trị bất kỳ, ví dụ khai báo commit SHA không tương ứng source thật.

Vì vậy:

- Label hữu ích cho tìm kiếm, phân loại và tương quan vận hành.
- Digest xác định nội dung artifact.
- Chữ ký số giúp xác minh artifact được ký bởi danh tính tin cậy.
- Provenance/attestation mô tả cách artifact được build và nguồn đầu vào theo định dạng có thể kiểm chứng.
- SBOM mô tả thành phần phần mềm trong artifact.

Không dùng label `signed=true` hoặc `approved=true` làm bằng chứng rằng image đã được ký/duyệt. Hãy xác minh chữ ký và attestation bằng công cụ/chính sách tương ứng, đồng thời liên kết kết quả với digest.

## 18. Bảo mật khi lưu metadata

Label thường có thể được xem bởi người có quyền đọc Docker metadata. Không lưu:

- Password, API token, private key hoặc credential.
- Session cookie hoặc authorization header.
- Dữ liệu cá nhân hoặc thông tin khách hàng.
- Nội dung bí mật của cấu hình triển khai.

Label nên chứa định danh hoặc tham chiếu không nhạy cảm. Nếu cần tham chiếu tới secret, dùng tên/version của secret object thay vì giá trị secret.

Không gắn metadata có thể gây hiểu nhầm như `compliance=passed` nếu pipeline không có bằng chứng kiểm chứng tương ứng. Tách thông tin mô tả do người tạo khai báo khỏi trạng thái policy được hệ thống bảo mật xác minh.

## 19. Thiết kế schema metadata cho một service

Ví dụ schema gợi ý cho service payments:

| Nhóm | Key | Bắt buộc | Ví dụ |
|---|---|---:|---|
| Artifact | `org.opencontainers.image.version` | Có | `2.7.0` |
| Artifact | `org.opencontainers.image.revision` | Có | `a1b2c3d4` |
| Artifact | `org.opencontainers.image.source` | Có | URL repository |
| Build | `org.example.build.id` | Có | `ci-1842` |
| Runtime | `org.example.environment` | Có | `production` |
| Runtime | `org.example.release` | Có | `2.7.0` |
| Runtime | `org.example.deployment.id` | Có | `deploy-8472` |
| Ownership | `org.example.owner` | Có | `payments-team` |
| Runtime | `org.example.region` | Tùy chọn | `ap-southeast-1` |

Schema phải được version hóa và chia sẻ với nhóm build, deploy, observability và platform. Nếu đổi key, cần có giai đoạn chuyển tiếp để dashboard, filter và automation cũ không bị hỏng.

Tránh đưa các giá trị biến động cao như request ID hoặc user ID vào container labels. Labels mô tả tài nguyên, không phải metadata của từng request; dữ liệu có cardinality lớn nên nằm trong log/trace event thay vì object labels.

## 20. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/hướng xử lý |
|---|---|---|
| Container thiếu release label | Compose file hoặc lệnh tạo container chưa khai báo label | Kiểm tra cấu hình đã resolve và `docker inspect` |
| Label image đúng nhưng container label cũ | Container được tạo từ cấu hình triển khai cũ | Recreate container với labels mới |
| `docker update` không nhận tùy chọn label | Docker không hỗ trợ sửa label container bằng lệnh này | Cập nhật nguồn khai báo và tạo container mới |
| Filter không tìm thấy container | Key/value sai, label không được gắn hoặc chọn sai project | Inspect container và kiểm tra filter |
| Image tag đúng nhưng digest khác | Tag mutable đã được cập nhật | Đối chiếu RepoDigest và deployment record |
| Labels có giá trị rỗng | Interpolation không có biến đầu vào | Kiểm tra `docker compose config` và nguồn env |
| Compose label bị từ chối | Dùng namespace dành riêng `com.docker.compose.*` | Chọn namespace riêng của tổ chức |
| Log backend không có label metadata | Driver chưa chọn labels hoặc backend bỏ metadata | Kiểm tra logging options và record thực tế |
| Label nói production nhưng container ở staging | Giá trị metadata do người triển khai gắn sai | Đối chiếu deployment controller và môi trường thật |
| Image label khai báo commit không đúng | Pipeline truyền sai build argument hoặc metadata bị giả mạo | Kiểm tra CI source revision và provenance |

Các lệnh kiểm tra nhanh:

~~~bash
docker ps -a --filter "label=org.example.environment=production"
docker inspect --format '{{json .Config.Labels}}' payments-api
docker inspect --format '{{.Image}}' payments-api
docker image inspect --format '{{json .RepoDigests}}' payments-api
docker image inspect --format '{{json .Config.Labels}}' payments-api
~~~

Khi điều tra release, lưu cả container ID, image ID, registry digest, deployment ID và thời điểm quan sát. Không chỉ lưu tag hoặc tên container.

## 21. Thực hành: truy vết một container về release

Tạo image có metadata:

~~~dockerfile
FROM alpine:3.20
ARG APP_VERSION=1.0.0
ARG VCS_REF=local
LABEL org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.source="https://example.com/lab/app"
CMD ["sh", "-c", "while true; do echo running; sleep 30; done"]
~~~

Build image:

~~~bash
docker build \
  --build-arg APP_VERSION=1.0.0 \
  --build-arg VCS_REF=abc1234 \
  -t label-lab:1.0.0 .
~~~

Kiểm tra image labels:

~~~bash
docker image inspect --format '{{json .Config.Labels}}' label-lab:1.0.0
~~~

Tạo container với metadata triển khai:

~~~bash
docker run -d --name label-lab-api \
  --label org.example.environment=staging \
  --label org.example.release=1.0.0 \
  --label org.example.deployment.id=lab-deploy-001 \
  label-lab:1.0.0
~~~

Truy vấn container theo environment:

~~~bash
docker ps --filter "label=org.example.environment=staging"
~~~

Đọc metadata container và image:

~~~bash
docker inspect --format '{{json .Config.Labels}}' label-lab-api
docker inspect --format '{{.Image}}' label-lab-api
docker image inspect --format '{{json .Config.Labels}}' label-lab:1.0.0
~~~

Thử thay đổi release label bằng cách tạo lại container với giá trị mới. Không dùng `docker update` để sửa label:

~~~bash
docker rm -f label-lab-api
docker run -d --name label-lab-api \
  --label org.example.environment=staging \
  --label org.example.release=1.0.1 \
  --label org.example.deployment.id=lab-deploy-002 \
  label-lab:1.0.0
~~~

Kết thúc lab:

~~~bash
docker rm -f label-lab-api
docker image rm label-lab:1.0.0
~~~

## 22. Checklist gắn metadata cho triển khai

- [ ] Image có version, source repository và commit revision.
- [ ] Build pipeline tạo build ID và timestamp nhất quán.
- [ ] Image digest được lưu sau khi publish.
- [ ] Container có environment, release và deployment ID.
- [ ] Key sử dụng namespace ổn định và không xung đột.
- [ ] Label values là chuỗi đã chuẩn hóa.
- [ ] Không lưu secret hoặc dữ liệu cá nhân trong labels.
- [ ] Compose không sử dụng namespace dành riêng `com.docker.compose.*`.
- [ ] Kiểm tra labels thực tế sau khi tạo/recreate container.
- [ ] Logging backend nhận metadata cần thiết nếu được cấu hình.
- [ ] Deployment record liên kết container ID với image digest.
- [ ] Chữ ký và provenance được xác minh riêng; không tin label như bằng chứng mật mã.

## 23. Ghi nhớ

- Docker label là metadata dạng key-value gắn với image hoặc container.
- Image labels mô tả artifact; container labels mô tả instance và lần triển khai.
- Các key `org.opencontainers.image.*` là convention phổ biến cho metadata image.
- OCI manifest/index annotations là metadata riêng, không đồng nhất với image config labels.
- Dockerfile `LABEL`, build `--label`, container `docker run --label` và Compose `labels:` phục vụ các phạm vi khác nhau.
- Dùng `docker inspect` để đọc labels và `docker ps --filter label=...` để tìm tài nguyên.
- Container labels được chốt lúc tạo; muốn đổi phải cập nhật cấu hình và recreate container.
- Kết hợp release/version/commit với image digest và deployment ID để truy vết chính xác.
- Logging driver có thể đưa selected labels vào log metadata nếu được hỗ trợ và cấu hình.
- Labels có thể bị khai báo sai hoặc giả mạo; chúng không thay thế digest, signature, SBOM hay provenance.
- Không lưu secret trong label và tránh đưa metadata có cardinality cao vào Docker object.

Khi image mang metadata về source và build, còn container mang metadata về môi trường và deployment, nhóm vận hành có thể liên kết tài nguyên đang chạy với release tương ứng. Kết hợp labels với digest, log và hồ sơ triển khai giúp việc điều tra, kiểm kê và rollback có căn cứ rõ ràng hơn.
