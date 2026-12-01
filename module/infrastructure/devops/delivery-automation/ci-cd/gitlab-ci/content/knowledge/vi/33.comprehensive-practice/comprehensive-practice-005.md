# Dựng rồi xuất bản image với đầu ra digest có thể truy vết

Một pipeline phát hành container cần trả lời được ba câu hỏi: image được dựng từ commit nào, image nào đã được kiểm tra và môi trường triển khai đang chạy chính xác nội dung nào. Tên tag như `v2.3.0` hoặc `main` giúp con người nhận diện phiên bản, nhưng tag có thể được gắn lại cho nội dung khác. Digest SHA-256 xác định nội dung image trong registry và là định danh phù hợp để kiểm tra, triển khai và quay lui.

Bài học thuộc chương **Thực hành tổng hợp** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này thực hành một luồng hoàn chỉnh: build image một lần, push vào GitLab Container Registry, lấy digest từ Buildx metadata, kiểm chứng image bằng digest và triển khai đúng image đã xác minh.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt image tag, image digest và Git commit SHA.
- Cấu hình GitLab CI job để build và push container image lên GitLab Container Registry.
- Xác thực registry bằng CI job token mà không đưa password vào log.
- Lấy digest chính xác từ đầu ra Buildx metadata.
- Truyền image reference dạng `registry/repository@sha256:...` qua các job.
- Kiểm tra image đã push bằng cách pull và chạy smoke test theo digest.
- Lưu provenance gắn image với commit, pipeline và builder.
- Triển khai production bằng digest đã xác minh, không build lại ở deploy job.
- Xử lý lỗi push, tag trùng, digest sai và rollback.
- Thiết kế runner, secrets và quyền registry phù hợp với mức độ tin cậy của pipeline.

## 1. Bài toán: tag chưa đủ để xác định image

Container image thường được tham chiếu bằng tên registry, repository và tag:

```text
registry.gitlab.com/group/project/service:v2.3.0
```

Tag dễ đọc nhưng có thể thay đổi. Nếu một người hoặc job có quyền push lại `v2.3.0`, tag có thể trỏ tới image khác với image đã được kiểm tra trước đó. Điều này tạo ra khoảng cách giữa kết quả kiểm thử và sản phẩm thực tế được triển khai.

Registry cũng cung cấp digest, thường có dạng:

```text
registry.gitlab.com/group/project/service@sha256:0123456789abcdef...
```

Digest là mã băm của manifest hoặc image index được registry lưu. Khi client pull bằng digest, registry phải trả nội dung khớp định danh đó; nếu nội dung khác, digest sẽ khác. Digest vì thế là định danh bất biến phù hợp để đưa qua các giai đoạn verify và deploy.

| Định danh | Ví dụ | Vai trò |
| --- | --- | --- |
| Git tag | `v2.3.0` | Đánh dấu phiên bản source trong Git |
| Git commit SHA | `a1b2c3...` | Xác định source revision đã build |
| Image tag | `service:v2.3.0` | Tên dễ đọc để tìm image trong registry |
| Image digest | `service@sha256:...` | Xác định chính xác manifest/image content |

Một pipeline đáng tin cậy cần giữ mối liên hệ giữa bốn định danh này. Git commit SHA không thay thế image digest: cùng một commit có thể tạo ra hai image khác nhau nếu base image, dependency, toolchain hoặc build process thay đổi.

## 2. Luồng thực hành tổng thể

Pipeline mẫu gồm các bước sau:

```text
Protected Git tag
      |
      v
Validate source and Dockerfile
      |
      v
Build image once with Buildx
      |
      +--> Push image to GitLab Container Registry
      +--> Read containerimage.digest from metadata
      +--> Write image.env + provenance.json
      |
      v
Verify job pulls registry/repository@sha256:digest
      |
      +--> Inspect manifest
      +--> Run package/image smoke test
      |
      v
Manual protected production deployment
      |
      +--> Deploy the same image@digest
      +--> Record digest in deployment metadata
      |
      v
Monitor deployment / rollback to previous digest
```

Điểm quan trọng là job verify và deploy nhận cùng một `IMAGE_REF` từ job build. Không chạy `docker build` lần thứ hai trong job deploy vì kết quả build có thể khác. Nếu cần sửa sản phẩm, tạo commit/tag mới, build lại và tạo digest mới.

## 3. Chuẩn bị repository và Dockerfile

Một cấu trúc repository minh họa:

```text
.
├── .gitlab-ci.yml
├── Dockerfile
├── .dockerignore
├── src/
├── ci/
│   ├── validate-image-inputs.sh
│   ├── smoke-test-image.sh
│   └── deploy-image.sh
└── README.md
```

Dockerfile cần tạo image có thể chạy, giảm bề mặt tấn công và gắn metadata source. Ví dụ dưới đây dùng placeholder cho base image đã được tổ chức phê duyệt; thay chúng bằng image và digest thực tế trước khi chạy:

```dockerfile
FROM registry.example.com/build/go-toolchain@sha256:<builder-digest> AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN mkdir -p /out && CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM registry.example.com/runtime/minimal@sha256:<runtime-digest>
ARG VCS_REF
LABEL org.opencontainers.image.revision="$VCS_REF"
LABEL org.opencontainers.image.source="https://gitlab.example.com/group/project"

COPY --from=build /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

Các điểm cần lưu ý:

- Pin base image bằng digest để cùng một Dockerfile không âm thầm lấy base image mới khi tag upstream thay đổi.
- Giữ builder và runtime stage riêng để không đưa compiler và package build vào runtime image.
- Chạy tiến trình bằng user không phải root nếu ứng dụng hỗ trợ.
- Gắn OCI labels như revision và source để hỗ trợ truy vết.
- `VCS_REF` là metadata công khai, không phải secret; không truyền token qua `ARG` hoặc `LABEL`.
- Ví dụ giả định ứng dụng Go có `go.mod`, `go.sum` và `cmd/service`; điều chỉnh lệnh build cho stack thực tế.

### Giảm build context bằng `.dockerignore`

```dockerignore
.git
.gitlab
.env
.env.*
*.pem
*.key
secrets/
node_modules/
tmp/
coverage/
```

Chỉ loại trừ các đường dẫn phù hợp với repository. `.dockerignore` giúp tránh gửi file không cần thiết vào build context, nhưng không thay thế việc kiểm soát secrets. Không đặt secret trong repository rồi trông chờ Docker bỏ qua file đó.

## 4. Chuẩn bị GitLab Container Registry và Runner

Trong project GitLab, xác nhận Container Registry được bật và `CI_REGISTRY`, `CI_REGISTRY_IMAGE` có giá trị. Các predefined variables thường dùng:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_REGISTRY` | Hostname của Container Registry gắn với project |
| `CI_REGISTRY_IMAGE` | Đường dẫn image repository của project |
| `CI_REGISTRY_USER` | Username dùng trong job để push/pull registry |
| `CI_REGISTRY_PASSWORD` | Password ngắn hạn của job, thường gắn với `CI_JOB_TOKEN` |
| `CI_COMMIT_SHA` | Commit SHA đang được pipeline build |
| `CI_COMMIT_TAG` | Git tag khi pipeline được kích hoạt bởi tag |
| `CI_COMMIT_REF_PROTECTED` | Cho biết ref hiện tại có protected hay không |
| `CI_PIPELINE_URL` | URL pipeline tạo ra image |

Job build/push dùng Docker-in-Docker (DinD) trong ví dụ. Runner cần được cấu hình hỗ trợ DinD, thường là Docker executor với privileged mode và TLS certificate volume. Privileged mode làm tăng quyền của job; chỉ dùng runner chuyên dụng, được bảo vệ và không nhận code từ fork không tin cậy.

Ví dụ cấu hình runner Docker cần có volume chia sẻ chứng thư TLS của DinD, tương tự:

```toml
[[runners]]
  executor = "docker"
  [runners.docker]
    privileged = true
    volumes = ["/certs/client", "/cache"]
```

Đây là đoạn cấu hình minh họa, không phải file `config.toml` hoàn chỉnh. Chỉ áp dụng cho runner chuyên dụng của pipeline tin cậy. Nếu tổ chức không cho phép privileged DinD, cân nhắc BuildKit rootless hoặc builder chuyên dụng theo hướng dẫn của nền tảng; không tự bật privileged trên shared runner.

## 5. Đăng nhập registry an toàn

GitLab cung cấp `CI_REGISTRY_USER` và `CI_REGISTRY_PASSWORD` cho job khi Container Registry được bật. Có thể đăng nhập bằng password stdin:

```sh
printf '%s' "$CI_REGISTRY_PASSWORD" \
  | docker login "$CI_REGISTRY" \
      --username "$CI_REGISTRY_USER" \
      --password-stdin
```

Không dùng `docker login -p "$CI_REGISTRY_PASSWORD"` vì password có thể xuất hiện trong process arguments hoặc log. Không in biến môi trường để debug. Job token có thời hạn theo job; không lưu nó vào artifact, cache, dotenv hoặc image layer.

Nếu cần push sang registry khác, dùng deploy token/project token có scope tối thiểu và lưu dưới dạng protected, masked CI/CD variable hoặc secret manager. Chỉ cấp quyền ghi cho job build/publish; job verify chỉ cần quyền đọc; job deploy chỉ cần quyền triển khai vào môi trường đích.

## 6. Chọn tag image phù hợp

Một cách đặt tag phổ biến là dùng commit SHA:

```text
${CI_REGISTRY_IMAGE}:${CI_COMMIT_SHA}
```

Tag này giúp tìm image được tạo từ commit cụ thể. Với release pipeline, có thể gắn thêm version tag như `v2.3.0`, nhưng deploy vẫn nên dùng digest.

Không dùng `latest` làm định danh triển khai. `latest` là tag thông thường, có thể trỏ sang nội dung mới bất kỳ lúc nào. Tag commit SHA cũng không tự động bất biến nếu người có quyền push có thể ghi đè tag; hãy hạn chế quyền push và bật quy tắc bảo vệ tag nếu GitLab instance hỗ trợ.

Nên giữ:

- Git tag protected cho release, ví dụ `v*`.
- Image tag theo commit SHA để truy vết build.
- Version tag cho người dùng nếu cần.
- Image digest làm định danh chính khi verify, deploy và rollback.

Nếu tag đã tồn tại, không âm thầm ghi đè một nội dung khác. Kiểm tra digest hiện tại và tạo release/version mới theo quy trình có audit trail.

Nếu push cả Git tag vào image tag, quy ước Git tag cần tương thích với cú pháp Docker tag, chẳng hạn `v2.3.0`; không dùng Git tag có dấu `/` làm Docker tag trực tiếp.

Registry cleanup policy cũng cần giữ lại image digest đang chạy và các digest còn được dùng cho rollback. Trước khi xóa tag cũ, kiểm tra inventory deployment và retention của release; cleanup có thể khiến digest không còn pull được nếu manifest không còn reference được giữ lại.

## 7. Build và push một lần bằng Docker Buildx

Docker Buildx hỗ trợ BuildKit và có thể ghi metadata của kết quả build ra file. Trường `containerimage.digest` trong metadata cung cấp digest của image đã được xuất bản.

Lệnh cơ bản:

```sh
docker buildx build \
  --pull \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" \
  --build-arg VCS_REF="$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json \
  --provenance=true \
  .
```

Giải thích:

- `--pull` kiểm tra/pull base image theo tham chiếu trong Dockerfile. Để kết quả có thể tái lập, base image vẫn cần được pin bằng digest.
- `--push` xuất bản image thẳng lên registry sau khi build.
- `--tag` có thể đặt cả tag commit SHA và tag release; hai tag được push từ cùng một lần build.
- `--build-arg VCS_REF` truyền commit SHA làm metadata OCI, không phải credential.
- `--metadata-file` ghi thông tin kết quả build để job lấy digest.
- `--provenance=true` yêu cầu BuildKit tạo provenance attestation nếu phiên bản Buildx/builder và registry hỗ trợ.

Không chạy `docker build` ở một job khác để tạo lại image. Job tiếp theo dùng digest lấy từ metadata và pull đúng nội dung đã push.

## 8. Lấy digest từ Buildx metadata

Sau khi lệnh build thành công, đọc digest:

```sh
IMAGE_DIGEST="$(jq -er '.["containerimage.digest"] | select(test("^sha256:[0-9a-f]{64}$"))' build-metadata.json)"
IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"

printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" > image.env
printf 'IMAGE_REF=%s\n' "$IMAGE_REF" >> image.env
```

`jq -e` làm job thất bại nếu trường không tồn tại hoặc không khớp định dạng digest SHA-256. Không tự tính digest từ tag hoặc lấy một chuỗi ngẫu nhiên trong log; cần dùng giá trị Buildx báo cho kết quả image đã push.

Ví dụ `image.env`:

```dotenv
IMAGE_DIGEST=sha256:0123456789abcdef...
IMAGE_REF=registry.gitlab.com/group/project@sha256:0123456789abcdef...
```

Đây là metadata, không phải secret. GitLab dotenv report cho phép job downstream nhận `IMAGE_DIGEST` và `IMAGE_REF` như biến môi trường. Không đưa registry password, token hoặc credential vào dotenv report.

## 9. Ghi provenance gắn với commit và pipeline

Digest cho biết image content; provenance giải thích image được tạo từ đâu. Ít nhất nên lưu:

- Project path và commit SHA.
- Git tag nếu pipeline được kích hoạt bởi tag.
- Pipeline URL và job URL.
- Image repository, tag và digest.
- Builder/Buildx version và thời điểm build.
- Base image digest và dependency lockfile revision nếu có.
- SBOM/provenance attestation khi policy yêu cầu.

Ví dụ tạo JSON metadata:

```sh
jq -n \
  --arg project "$CI_PROJECT_PATH" \
  --arg commit "$CI_COMMIT_SHA" \
  --arg tag "${CI_COMMIT_TAG:-}" \
  --arg pipeline "$CI_PIPELINE_URL" \
  --arg image "$CI_REGISTRY_IMAGE" \
  --arg digest "$IMAGE_DIGEST" \
  --arg built_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  '{project:$project,commit:$commit,tag:$tag,pipeline_url:$pipeline,
    image:$image,digest:$digest,built_at:$built_at}' \
  > image-provenance.json
```

File này là metadata do pipeline tạo; nó chưa tự động trở thành chữ ký số hoặc attestation có thể xác minh độc lập. Nếu cần bằng chứng chuỗi cung ứng mạnh hơn, lưu BuildKit provenance/SBOM theo định dạng được hỗ trợ, ký attestation bằng danh tính tin cậy và xác minh chữ ký ở bước deploy.

Job artifact có thể hết hạn theo `expire_in`. Đối với release cần truy vết dài hạn, lưu provenance/attestation cùng registry hoặc hệ thống lưu trữ có retention phù hợp; đừng chỉ dựa vào dotenv hoặc artifact tạm của pipeline.

## 10. Pipeline GitLab CI/CD hoàn chỉnh

Ví dụ dưới đây dùng Docker-in-Docker có TLS, Buildx metadata, dotenv và job verify/deploy theo digest. Phiên bản Docker CLI và DinD phải được pin cùng một phiên bản đã được tổ chức kiểm tra; cặp `27.5.1` và digest placeholder trong ví dụ chỉ minh họa cách pin, hãy thay bằng phiên bản còn được hỗ trợ cùng digest image đã xác minh trong môi trường của bạn.

```yaml
stages:
  - validate
  - build
  - verify
  - deploy

variables:
  DOCKER_CLI_IMAGE: "docker:27.5.1-cli@sha256:<approved-cli-image-digest>"
  DOCKER_DIND_IMAGE: "docker:27.5.1-dind@sha256:<approved-dind-image-digest>"
  DOCKER_HOST: "tcp://docker:2376"
  DOCKER_TLS_CERTDIR: "/certs"
  DOCKER_TLS_VERIFY: "1"
  DOCKER_CERT_PATH: "/certs/client"
  BUILD_PLATFORM: "linux/amd64"

validate_image:
  stage: validate
  image: alpine:3.21@sha256:<approved-alpine-image-digest>
  script:
    - test -f Dockerfile
    - test -f .dockerignore
    - ./ci/validate-image-inputs.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

build_and_push_image:
  stage: build
  image: "$DOCKER_CLI_IMAGE"
  tags:
    - protected-dind
  services:
    - name: "$DOCKER_DIND_IMAGE"
      alias: docker
  needs:
    - validate_image
  before_script:
    - apk add --no-cache jq
    - docker info
    - docker buildx version
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker buildx create --name ci-builder --use
    - docker buildx inspect --bootstrap
    - >-
      docker buildx build
      --pull
      --push
      --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
      --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
      --platform "$BUILD_PLATFORM"
      --build-arg VCS_REF="$CI_COMMIT_SHA"
      --metadata-file build-metadata.json
      --provenance=true
      .
    - IMAGE_DIGEST="$(jq -er '.["containerimage.digest"] | select(test("^sha256:[0-9a-f]{64}$"))' build-metadata.json)"
    - IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"
    - BUILDX_VERSION="$(docker buildx version)"
    - BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    - printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" > image.env
    - printf 'IMAGE_REF=%s\n' "$IMAGE_REF" >> image.env
    - >-
      jq -n
      --arg project "$CI_PROJECT_PATH"
      --arg commit "$CI_COMMIT_SHA"
      --arg tag "${CI_COMMIT_TAG:-}"
      --arg pipeline "$CI_PIPELINE_URL"
      --arg job "$CI_JOB_URL"
      --arg image "$CI_REGISTRY_IMAGE"
      --arg digest "$IMAGE_DIGEST"
      --arg builder "$BUILDX_VERSION"
      --arg platform "$BUILD_PLATFORM"
      --arg built_at "$BUILT_AT"
      '{project:$project,commit:$commit,tag:$tag,pipeline_url:$pipeline,job_url:$job,image:$image,digest:$digest,builder:$builder,platform:$platform,built_at:$built_at}'
      > image-provenance.json
  artifacts:
    access: developer
    reports:
      dotenv: image.env
    paths:
      - build-metadata.json
      - image-provenance.json
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

verify_image:
  stage: verify
  image: "$DOCKER_CLI_IMAGE"
  tags:
    - protected-dind
  services:
    - name: "$DOCKER_DIND_IMAGE"
      alias: docker
  needs:
    - job: build_and_push_image
      artifacts: true
  before_script:
    - docker info
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - test -n "$IMAGE_REF"
    - echo "$IMAGE_REF" | grep -Eq '@sha256:[0-9a-f]{64}$'
    - docker pull "$IMAGE_REF"
    - docker image inspect "$IMAGE_REF" > pulled-image-inspect.json
    - ./ci/smoke-test-image.sh "$IMAGE_REF"
    - printf 'Verified image: %s\n' "$IMAGE_REF" > verification.txt
  artifacts:
    access: developer
    paths:
      - pulled-image-inspect.json
      - verification.txt
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

deploy_production:
  stage: deploy
  image: registry.example.com/ci/deploy-tools@sha256:<approved-image-digest>
  tags:
    - production-deploy
  needs:
    - job: build_and_push_image
      artifacts: true
    - job: verify_image
      artifacts: false
  environment:
    name: production
  resource_group: production
  script:
    - test -n "$IMAGE_REF"
    - echo "$IMAGE_REF" | grep -Eq '@sha256:[0-9a-f]{64}$'
    - ./ci/deploy-image.sh "$IMAGE_REF"
    - printf 'DEPLOYED_IMAGE_REF=%s\n' "$IMAGE_REF" > deployment.env
  artifacts:
    access: maintainer
    paths:
      - deployment.env
    expire_in: 90 days
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
```

### Điều kiện để ví dụ chạy được

- GitLab Container Registry phải được bật cho project.
- Protected tag pattern phải được cấu hình và người tạo tag có quyền phù hợp.
- Runner dùng Docker executor phải hỗ trợ DinD, TLS và privileged mode theo policy.
- Runner có tag `protected-dind` phải được đánh dấu protected và chỉ nhận job từ ref được bảo vệ; tag chỉ chọn runner, còn protected setting và quyền project mới tạo ranh giới tin cậy.
- Runner có tag `production-deploy` phải được giới hạn cho deploy và được cấu hình quyền truy cập môi trường production ở mức tối thiểu.
- Docker CLI và DinD image phải cùng phiên bản đã kiểm tra; thay ví dụ `27.5.1` và digest placeholder bằng image reference đã phê duyệt.
- Docker CLI image trong ví dụ là Alpine-based nên có `apk`; nếu chọn variant khác, cài `jq` bằng package manager tương ứng.
- Buildx plugin phải có trong CLI image và builder phải truy cập được registry.
- `validate-image-inputs.sh`, `smoke-test-image.sh` và `deploy-image.sh` là script của repository, cần triển khai theo ứng dụng.
- `deploy-image.sh` phải triển khai chính xác tham số `IMAGE_REF` và ghi lại digest trong hệ thống deployment.
- Image `deploy-tools` phải chứa công cụ triển khai thực tế (ví dụ `kubectl` hoặc Helm), được pin bằng digest và được kiểm tra trước khi dùng.
- Environment `production` nên được cấu hình protected trong GitLab; deploy token/secret chỉ cấp cho job này.

Pipeline chỉ chạy trên protected tag để tạo một đường phát hành rõ ràng. Có thể mở rộng build validation cho merge request, nhưng không cấp quyền push release hoặc production credential cho pipeline từ fork.

## 11. Kiểm chứng image đúng digest

Job verify không dùng tag `CI_COMMIT_SHA`; nó dùng `IMAGE_REF` có dạng `repository@sha256:digest`. `docker pull` phải lấy đúng manifest theo digest. Sau đó cần chạy kiểm tra phù hợp với ứng dụng.

Ví dụ smoke test script:

```sh
#!/bin/sh
set -eu

IMAGE_REF="$1"

# Kiểm tra image khởi động và trả về trạng thái sẵn sàng.
docker run --detach --rm --name image-smoke "$IMAGE_REF"
trap 'docker stop image-smoke >/dev/null 2>&1 || true' EXIT

attempt=0
until docker exec image-smoke /service healthcheck; do
  attempt=$((attempt + 1))
  if [ "$attempt" -ge 20 ]; then
    echo "Image did not become healthy" >&2
    exit 1
  fi
  sleep 2
done
```

Script minh họa giả định image có lệnh `/service healthcheck` và Docker daemon có thể chạy container. Điều chỉnh theo ứng dụng: có thể kiểm tra `--version`, gọi endpoint health nội bộ hoặc chạy integration test với service dependencies. Không dùng `docker run` với quyền privileged trừ khi thật sự cần.

Nếu image cần cấu hình để khởi động, cấp fixture không nhạy cảm trong job verify. Không truyền production secret vào smoke test; kiểm tra artifact bằng môi trường test và credential riêng.

## 12. Kiểm tra digest ở registry và manifest list

Với image đa kiến trúc, digest có thể xác định một OCI image index/manifest list chứa nhiều platform manifest. Khi pull theo digest, Docker chọn manifest phù hợp với platform của client từ index đó.

Điều cần phân biệt:

- Digest của image index: định danh tập hợp manifest cho nhiều kiến trúc.
- Digest của platform manifest: định danh image cụ thể cho một kiến trúc.
- Digest của config/layer: định danh các thành phần bên trong image.

Khi triển khai trên nhiều kiến trúc, ghi rõ digest đang lưu là digest index hay digest platform. Nếu mục tiêu là cùng một release hỗ trợ `amd64` và `arm64`, publish một manifest list/index và triển khai theo digest index để runtime chọn đúng platform manifest.

Có thể dùng Buildx inspect để xem image đã push:

```sh
docker buildx imagetools inspect "$IMAGE_REF"
```

Nếu registry không trả image theo digest, kiểm tra quyền đọc, tag push đã hoàn tất, proxy/cache registry và metadata file. Không thay digest bằng tag chỉ để job verify xanh.

## 13. Dùng digest trong deployment

Deploy job phải nhận `IMAGE_REF` từ artifact dotenv của job build và chỉ chạy sau khi `verify_image` thành công. Script triển khai không được tự build hoặc tự resolve tag mutable.

Ví dụ với Kubernetes Deployment:

```sh
kubectl set image deployment/service \
  service="$IMAGE_REF" \
  --namespace production

kubectl rollout status deployment/service \
  --namespace production \
  --timeout=180s
```

`IMAGE_REF` cần là `registry/repository@sha256:...`. Service account dùng bởi deploy job cần quyền tối thiểu trên namespace production. Trong môi trường thật, nên quản lý manifest/Helm/Kustomize có version và ghi digest vào desired state, thay vì chỉ thực hiện một lệnh imperatively không có audit.

Khi rollout hoàn tất, ghi lại:

- Release tag và commit SHA.
- Image repository và digest.
- Pipeline/job URL.
- Environment và deployment ID.
- Thời gian deploy và kết quả rollout.
- Digest trước đó để hỗ trợ rollback.

## 14. Rollback bằng digest đã triển khai trước đó

Rollback cần trỏ tới digest của image đã được xác minh trước đó. Không dùng tag `previous` hoặc `stable` nếu tag có thể thay đổi.

Ví dụ:

```sh
kubectl set image deployment/service \
  service="registry.gitlab.com/group/project@sha256:<previous-digest>" \
  --namespace production

kubectl rollout status deployment/service \
  --namespace production \
  --timeout=180s
```

Trước rollback, xác nhận digest cũ vẫn còn trong registry, có provenance và tương thích với schema/configuration hiện tại. Rollback image không tự động rollback database migration hoặc external state; cần kế hoạch tương thích dữ liệu riêng.

## 15. Build secrets an toàn với BuildKit

Một số build cần truy cập package registry riêng hoặc tải dependency nội bộ. Không truyền credential bằng Docker build argument:

```sh
# Không làm theo cách này
docker build --build-arg NPM_TOKEN="$NPM_TOKEN" .
```

Build args có thể xuất hiện trong metadata, history hoặc build output tùy cách sử dụng. Dùng BuildKit secret mount:

```dockerfile
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
```

Lệnh build:

```sh
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json \
  .
```

`NPMRC_FILE` nên là CI/CD file variable được bảo vệ, chỉ cấp cho protected tag job. Secret mount chỉ cung cấp file trong bước `RUN` tương ứng; không `COPY` file đó vào image và không in nội dung ra log. Xóa file tạm do job tự tạo khi không còn cần thiết.

## 16. SBOM và provenance attestation

Digest xác định nội dung image nhưng tự nó không giải thích image được build bằng source nào, toolchain nào hoặc dependency nào. Để nâng mức truy vết:

- Tạo SBOM từ image cuối cùng hoặc build metadata đủ tin cậy.
- Lưu provenance gắn commit, pipeline, builder và base image.
- Ký image hoặc attestation bằng danh tính CI được quản lý.
- Verify chữ ký/provenance trước khi deploy production.
- Lưu bằng chứng cùng digest trong registry hoặc kho artifact có retention dài hạn.

Buildx có tùy chọn `--provenance` và `--sbom` ở các phiên bản phù hợp. Cần kiểm tra phiên bản Buildx, loại registry và công cụ verify để biết attestation được lưu và truy xuất ra sao. Không giả định một file JSON do job tạo ra đã được ký hoặc chứng minh nguồn gốc.

Ví dụ bổ sung SBOM nếu Buildx và registry của bạn hỗ trợ:

```sh
docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json \
  --provenance=true \
  --sbom=true \
  .
```

Nếu dùng scanner bên ngoài, quét image theo digest sau push và gắn report với đúng digest. Không quét tag mutable rồi ghi kết quả như thể nó thuộc một digest cụ thể.

## 17. Bảo vệ quyền push, verify và deploy

Chia quyền theo công việc:

| Job | Quyền cần thiết | Quyền không nên có |
| --- | --- | --- |
| Build/push | Push image vào project registry; đọc dependency cần thiết | Production deploy credential nếu không deploy |
| Verify | Pull image theo digest và chạy test | Quyền ghi registry hoặc production |
| Deploy | Đọc image đã publish; cập nhật đúng environment | Quyền sửa source/tag hoặc push image mới |
| Rollback | Đọc digest release trước và cập nhật environment | Quyền ghi đè image đã phát hành |

Các biện pháp:

- Dùng protected tags và protected environments.
- Không cấp protected variables cho pipeline từ fork hoặc branch không tin cậy.
- Dùng job token hoặc deploy token với scope nhỏ nhất.
- Tách runner privileged cho build khỏi runner deploy nếu có thể.
- Không chia sẻ Docker socket/credential giữa workload khác mức tin cậy.
- Không lưu `docker config.json` có auth trong artifact/cache.
- Hạn chế ai được push tag release hoặc xóa image đã phát hành.
- Ghi audit trail cho thao tác deploy và rollback.

## 18. Bảo đảm tính tái lập và khả năng truy vết

Build cùng commit có thể cho digest khác nếu đầu vào build không cố định. Các nguồn biến động gồm:

- Base image tag trỏ sang digest mới.
- Dependency được resolve mà không khóa version/checksum.
- Toolchain hoặc BuildKit version thay đổi.
- Build script tải tài nguyên không được pin.
- Timestamp hoặc metadata không xác định được đưa vào layer.
- Build chạy trên kiến trúc hoặc platform khác.

Để giảm biến động:

- Pin base image bằng digest.
- Commit lockfile và dùng chế độ cài dependency có lock.
- Pin builder/Buildx và CI image theo phiên bản đã kiểm tra.
- Lưu build arguments không nhạy cảm và platform.
- Ghi provenance cho mỗi digest.
- Với multi-platform, khai báo rõ `--platform` và lưu digest index.

Tính tái lập tuyệt đối phụ thuộc toolchain và ứng dụng; không tuyên bố hai lần build giống nhau chỉ vì cùng commit SHA. Digest được tạo từ lần build thực tế là bằng chứng chính xác cho sản phẩm đã push.

## 19. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| `docker login` thất bại | Registry chưa bật, job token thiếu quyền hoặc biến rỗng | Kiểm tra `CI_REGISTRY*`, registry setting và quyền job token |
| Không kết nối được Docker daemon | DinD service chưa sẵn sàng, TLS volume hoặc `DOCKER_HOST` sai | Kiểm tra service log, TLS cert path và runner volumes |
| Runner từ chối privileged service | Runner không cho phép DinD privileged | Dùng runner chuyên dụng đã phê duyệt hoặc builder rootless |
| `docker buildx` không tồn tại | CLI image thiếu plugin hoặc phiên bản không phù hợp | Pin Docker CLI image có Buildx và kiểm tra `docker buildx version` |
| Buildx push thành công nhưng thiếu digest | Metadata file không được ghi hoặc jq filter sai | Giữ `build-metadata.json`, kiểm tra trường `containerimage.digest` và fail closed |
| Job downstream không có `IMAGE_REF` | Dotenv report không được tải qua `needs` hoặc file sai định dạng | Khai báo `artifacts:reports:dotenv`, `needs:artifacts: true` và kiểm tra `image.env` |
| Pull theo digest bị 404 | Image chưa push xong, digest lấy sai hoặc quyền đọc thiếu | Kiểm tra registry manifest, digest và auth; không fallback sang tag |
| Verify job pull image nhưng smoke test lỗi | Image khởi động lỗi, thiếu config hoặc healthcheck không đúng | Chạy test phù hợp với runtime và dùng fixture an toàn |
| Deploy chạy image khác với verify | Deploy dùng tag mutable hoặc tự build lại | Chỉ truyền và triển khai `IMAGE_REF` theo digest |
| Cùng commit tạo digest khác | Base image/dependency/toolchain thay đổi | Pin digest, lock dependency và ghi provenance |
| Multi-arch image chạy sai platform | Dùng platform manifest digest hoặc build thiếu kiến trúc | Publish/verify manifest index và ghi rõ platform |
| Provenance không truy xuất được | Registry/Buildx không lưu attestation theo cách mong đợi | Kiểm tra phiên bản, registry support và công cụ inspect/verify |

## 20. Bài tập thực hành

### Bài tập A — Build và push image

1. Tạo Dockerfile multi-stage và `.dockerignore`.
2. Bật Container Registry cho project.
3. Cấu hình protected tag và runner chuyên dụng.
4. Tạo tag release thử nghiệm trên commit đã review.
5. Chạy job `build_and_push_image`.
6. Xác nhận tag commit xuất hiện trong registry.
7. Mở `build-metadata.json` và tìm `containerimage.digest`.

Kết quả mong đợi: job tạo được image và file metadata chứa digest đúng định dạng `sha256:`.

### Bài tập B — Verify bằng digest

1. Kiểm tra `image.env` chứa `IMAGE_REF` kết thúc bằng `@sha256:<64 hex>`.
2. Chạy job verify và xác nhận pull theo digest thành công.
3. Chạy smoke test trên chính image đã pull.
4. So sánh digest được verify với digest trong provenance.

Kết quả mong đợi: job verify không tham chiếu tag mutable và không build lại image.

### Bài tập C — Deploy và rollback

1. Cấu hình environment `production` là protected.
2. Chạy manual deploy job bằng digest đã verify.
3. Ghi digest vào deployment metadata.
4. Thử rollback sang digest của release trước trong môi trường test.
5. Xác nhận runtime đang chạy đúng digest được chỉ định.

Kết quả mong đợi: triển khai và rollback đều dùng image reference theo digest.

### Bài tập D — Thử tình huống lỗi

- Sửa `IMAGE_REF` thành digest sai và xác nhận verify thất bại.
- Xóa quyền pull của job verify và xác nhận job không fallback sang tag.
- Thử chạy pipeline trên branch/fork không protected và xác nhận không có production secret.
- Thay đổi base image digest rồi build lại; quan sát digest image mới.
- Tạo lại tag thử nghiệm và kiểm tra registry policy ngăn ghi đè release tag nếu được cấu hình.

## Checklist hoàn thành

- [ ] Dockerfile dùng base image đã pin và có metadata source.
- [ ] `.dockerignore` loại trừ file không cần trong build context.
- [ ] Runner có executor và quyền phù hợp với builder.
- [ ] Registry login dùng `--password-stdin` và không in credential.
- [ ] Protected tag pipeline build/push image đúng một lần.
- [ ] Buildx ghi `build-metadata.json` và job trích `containerimage.digest`.
- [ ] `IMAGE_REF` có dạng `repository@sha256:...` và được truyền bằng dotenv report.
- [ ] Provenance liên kết image digest với commit và pipeline.
- [ ] Verify job pull và test đúng image theo digest.
- [ ] Deploy job chỉ chạy sau verify và dùng cùng `IMAGE_REF`.
- [ ] Production environment được bảo vệ và deploy có audit trail.
- [ ] Rollback dùng digest cũ đã xác minh.
- [ ] Secrets không đi vào build args, image layer, artifact hoặc cache.
- [ ] SBOM/provenance attestation được lưu và xác minh nếu policy yêu cầu.

## Tài liệu tham khảo

- [GitLab Docs: Build and push container images](https://docs.gitlab.com/user/packages/container_registry/build_and_push_images/) — xác thực registry và build/push trong CI/CD.
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD` và commit/pipeline metadata.
- [GitLab Docs: CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — truyền dotenv report và artifact giữa các job.
- [Docker Docs: Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/) — `--push`, `--metadata-file`, provenance và SBOM.
- [Docker Docs: Image digests](https://docs.docker.com/dhi/core-concepts/digests/) — định danh image bằng digest.

Khi build một lần, lấy digest từ metadata của lần push và dùng cùng digest ở bước verify lẫn deploy, pipeline tạo được chuỗi truy vết từ commit tới image đang chạy. Tag giúp con người tìm phiên bản; digest bảo đảm các giai đoạn đang kiểm tra và triển khai cùng một nội dung image.
