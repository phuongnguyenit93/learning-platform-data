# Định danh phiên bản đang triển khai bằng commit và digest

Khi một ứng dụng chạy ở staging hoặc production, nhóm vận hành cần trả lời chính xác hai câu hỏi: **mã nguồn nào đã tạo ra phiên bản này** và **binary hoặc container image nào đang chạy**. Tên tag như `latest`, `stable` hoặc `v2.4.0` giúp con người nhận biết phiên bản, nhưng tag có thể được gán lại cho nội dung khác. Vì vậy, chỉ ghi tên tag trong lịch sử triển khai chưa đủ để xác định chính xác nội dung đã chạy.

Một quy trình triển khai có thể truy vết nên ghi lại ít nhất:

- **Commit SHA:** xác định revision của mã nguồn đã được build.
- **Artifact digest:** xác định chính xác container image hoặc artifact được phát hành.
- **Environment:** xác định môi trường nhận phiên bản đó.
- **Pipeline và job:** xác định lần build và lần deploy đã tạo ra, đưa phiên bản vào môi trường.
- **Deployment record:** ghi lại thời điểm triển khai và kết quả xác minh.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài này tập trung vào cách liên kết commit SHA với OCI image digest, chuyển cùng một image qua nhiều môi trường và lưu bằng chứng để xác định chính xác phiên bản đang chạy.

## 1. Commit SHA và image digest xác định hai đối tượng khác nhau

Commit SHA và image digest đều là giá trị hash, nhưng chúng định danh các đối tượng khác nhau.

**Commit SHA** là mã định danh của một commit trong Git. Nó đại diện cho revision của repository, bao gồm snapshot file và metadata commit. GitLab cung cấp biến `CI_COMMIT_SHA` chứa revision mà pipeline đang build.

**Image digest** là mã định danh nội dung của image manifest hoặc image index trong OCI registry. Digest thường có dạng `sha256:` theo sau bởi 64 ký tự hexadecimal. Nó được tính từ nội dung manifest hoặc index, vì vậy thay đổi nội dung được tham chiếu sẽ tạo digest khác.

Ví dụ:

~~~text
Source repository:
  commit = 8a7f2c... (CI_COMMIT_SHA)

Container registry:
  image = registry.example.com/team/api
  tag   = 8a7f2c...
  digest= sha256:4f8b... (64 hex characters)

Deployment:
  environment = production
  image_ref   = registry.example.com/team/api@sha256:4f8b...
~~~

Commit SHA trả lời câu hỏi “mã nguồn nào được dùng?”. Image digest trả lời câu hỏi “image nào được triển khai?”. Cần lưu cả hai để nối nguồn với artifact.

Một commit không tự xác định duy nhất một image. Cùng commit có thể được build với JDK hoặc base image khác, dependency được resolve khác, build argument khác, hoặc target architecture khác. Ngược lại, nếu không lưu provenance, chỉ nhìn digest cũng không thể suy ra commit nguồn một cách đáng tin cậy.

Trong merge request pipeline dùng merged results, `CI_COMMIT_SHA` có thể là SHA của temporary merge commit mà GitLab tạo để kiểm thử kết hợp source và target branch. Khi phát hành, hãy ghi đúng SHA mà pipeline thực sự build; nếu cần liên kết thêm với commit gốc của merge request, lưu riêng source branch SHA. Với release từ protected branch hoặc tag, xác nhận pipeline đang build đúng ref phát hành.

Với artifact không phải container, chẳng hạn JAR hoặc WAR, dùng checksum SHA-256 của file sau khi đóng gói và lưu checksum cạnh commit SHA. Không ghép checksum của file JAR vào cú pháp `image@sha256:...`; cú pháp đó dành cho container image reference trong registry.

## 2. Phân biệt tag, commit SHA và digest

Container registry cho phép tham chiếu image bằng tag hoặc digest.

| Thành phần | Ví dụ | Ý nghĩa | Có thể thay đổi đích tham chiếu? |
| --- | --- | --- | --- |
| Tag dễ đọc | `api:v2.4.0` | Tên phiên bản do nhóm đặt | Có, nếu registry cho phép ghi đè tag |
| Tag theo commit | `api:8a7f2c...` | Tag gắn với commit SHA | Có, trừ khi registry áp dụng immutable tag policy |
| Digest | `api@sha256:4f8b...` | Định danh nội dung manifest hoặc index | Không thể đổi nội dung mà vẫn giữ cùng digest |
| Commit SHA | `8a7f2c...` | Revision trong Git | Xác định commit cụ thể |

Tag là tên tham chiếu thuận tiện. Digest là định danh nội dung. Một tag có thể trỏ đến digest mới sau khi được push lại; do đó, hai lần deploy dùng cùng tag vẫn có thể chạy image khác nhau.

Ví dụ, tag `api:stable` hôm nay trỏ đến digest A. Sau một lần push khác, tag đó có thể trỏ đến digest B. Nếu môi trường chỉ ghi `api:stable`, lịch sử không đủ để biết chính xác image nào đã chạy.

Khi triển khai container, dùng dạng:

~~~text
registry.example.com/team/api@sha256:4f8b...
~~~

Đây là cách pin image bằng digest. Tag vẫn hữu ích để tìm kiếm hoặc hiển thị phiên bản, nhưng deployment cần ghi digest thực tế.

## 3. Digest hoạt động theo mô hình content-addressable

OCI image được tạo từ các thành phần như manifest, config và filesystem layers. Manifest tham chiếu đến config và các layer; mỗi đối tượng được định danh bằng digest của nội dung.

Với image đa kiến trúc, một image index (còn gọi là manifest list) có thể tham chiếu đến các manifest dành cho từng nền tảng, chẳng hạn `linux/amd64` và `linux/arm64`.

~~~mermaid
flowchart TD
  A["Image reference"] --> B["OCI image index (digest)"]
  B --> C["Manifest linux/amd64"]
  B --> D["Manifest linux/arm64"]
  C --> E["Config + filesystem layers"]
  D --> F["Config + filesystem layers"]
~~~

Nếu digest được lấy từ image index, runtime chọn manifest con phù hợp với kiến trúc node. Dùng index digest giúp pin tập image đa kiến trúc đã phát hành. Nếu cần xác định manifest cụ thể trên một nền tảng, phải ghi thêm platform và digest của manifest tương ứng.

Không nhầm các loại digest trong metadata build:

- `containerimage.digest`: digest của image manifest hoặc index được publish, thường là giá trị cần dùng làm image reference.
- `containerimage.config.digest`: digest của config object bên trong image; không dùng nó thay cho image reference.
- Digest của từng layer: xác định layer riêng lẻ, không phải reference đầy đủ để triển khai image.

Với Docker Buildx, trường `containerimage.digest` trong file metadata là giá trị cần đọc để tạo `IMAGE_REF`.

## 4. Vì sao không nên chỉ deploy bằng tag?

Triển khai bằng tag có thể tạo ra sai lệch giữa các môi trường:

1. Pipeline build push `api:stable` lên registry.
2. Staging deploy `api:stable`.
3. Một pipeline khác push image mới lên cùng tag.
4. Production deploy `api:stable`.
5. Staging và production có thể đang chạy hai image khác nhau dù manifest triển khai đều ghi cùng tên tag.

Khi dùng digest, cả staging và production tham chiếu cùng một nội dung:

~~~text
Staging:
  registry.example.com/team/api@sha256:4f8b...

Production:
  registry.example.com/team/api@sha256:4f8b...
~~~

Kubernetes cũng khuyến nghị dùng digest khi cần bảo đảm các Pod chạy cùng một phiên bản image. Nếu chỉ dùng tag có thể bị thay đổi, các Pod tạo ở những thời điểm khác nhau có thể chạy nội dung khác nhau.

Dùng tag theo commit giúp dễ tìm image trong registry, nhưng không tự biến tag thành bất biến. Nếu cần bảo vệ tag, cấu hình immutable tag hoặc chính sách hạn chế quyền ghi đè tại registry. Deployment vẫn nên pin digest.

## 5. Quy trình build một lần, promote cùng digest

Một quy trình triển khai có thể truy vết nên tách ba hoạt động:

1. **Build:** tạo image từ commit cụ thể, push vào registry và thu digest.
2. **Test:** kiểm tra chính image đã push, không build một image khác cho bước kiểm thử.
3. **Deploy/promote:** đưa cùng image digest qua staging và production.

~~~mermaid
flowchart LR
  A["Git commit SHA"] --> B["Build image"]
  B --> C["Push registry"]
  C --> D["Capture image digest"]
  D --> E["Test exact digest"]
  E --> F["Deploy staging"]
  F --> G["Approval"]
  G --> H["Deploy production"]
  H --> I["Record commit + digest + environment"]
~~~

Không build lại image riêng cho production nếu mục tiêu là promote đúng artifact đã được staging kiểm thử. Nếu build lại, dù source commit giống nhau, kết quả vẫn có thể khác do base image, dependency, build argument hoặc thời điểm build.

Mỗi môi trường nên nhận cùng `IMAGE_REF` đã được xác định ở bước build. Sự khác nhau giữa staging và production nằm ở cấu hình runtime, secrets và tài nguyên môi trường, không nằm ở binary được build lại.

## 6. Gắn commit SHA vào image metadata

OCI image có thể chứa labels để ghi nguồn gốc và thông tin build. Một số label hữu ích:

| Label | Giá trị đề xuất |
| --- | --- |
| `org.opencontainers.image.revision` | Full commit SHA |
| `org.opencontainers.image.source` | URL repository |
| `org.opencontainers.image.version` | Version hoặc release tag |
| `org.opencontainers.image.created` | Thời điểm build image theo UTC |
| `org.opencontainers.image.title` | Tên ứng dụng hoặc service |

Ví dụ Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre

ARG VCS_REF
ARG VERSION

LABEL org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.title="orders-api"

WORKDIR /app
COPY build/libs/orders-api.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Ví dụ trên dùng tag base image để dễ đọc. Với build release cần tái lập, nên pin base image bằng digest đã xác minh, ví dụ `FROM eclipse-temurin:21-jre@sha256:<base-image-digest>`, và cập nhật digest theo quy trình nâng cấp base image. Việc pin image đầu ra không đủ nếu base image và dependency đầu vào vẫn có thể thay đổi.

Pipeline truyền giá trị khi build:

~~~bash
docker buildx build \
  --build-arg VCS_REF="$CI_COMMIT_SHA" \
  --build-arg VERSION="$CI_COMMIT_TAG" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  .
~~~

Nếu pipeline không chạy trên tag, `CI_COMMIT_TAG` rỗng. Có thể dùng version từ build file hoặc truyền một giá trị fallback có quy ước rõ ràng.

Labels giúp người vận hành xem metadata trong image, nhưng bản thân label không phải bằng chứng mật mã. Một người có thể build image khác và tự đặt label revision giống nhau. Muốn xác minh nguồn gốc mạnh hơn, cần kết hợp digest với chữ ký và provenance/attestation.

## 7. Lấy digest sau khi push bằng Docker Buildx

Không nên tự tính digest từ tag hoặc suy đoán từ tên image. Hãy lấy digest từ kết quả push của registry/build tool.

Docker Buildx hỗ trợ `--metadata-file`. Sau khi build và push thành công, file JSON chứa metadata của kết quả, trong đó có `containerimage.digest`.

Ví dụ lệnh:

~~~bash
docker buildx build \
  --push \
  --metadata-file image-metadata.json \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" \
  --label "org.opencontainers.image.source=$CI_PROJECT_URL" \
  .
~~~

Đọc digest:

~~~bash
IMAGE_DIGEST="$(jq -er '."containerimage.digest"' image-metadata.json)"
printf '%s\n' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$'
IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST"
printf 'IMAGE_REF=%s\n' "$IMAGE_REF"
~~~

Lệnh kiểm tra bảo đảm giá trị có dạng SHA-256. Nếu file metadata không có trường hoặc giá trị không đúng định dạng, job cần thất bại trước khi tạo artifact deployment.

Đừng lấy `containerimage.config.digest` thay cho `containerimage.digest`. Config digest định danh config object; image reference cần digest của manifest hoặc index.

## 8. Lưu digest giữa các job bằng dotenv artifact

GitLab CI/CD có thể truyền digest từ job build sang job deploy qua dotenv report. Job build tạo file `image.env`, sau đó khai báo file ở `artifacts:reports:dotenv`.

Ví dụ:

~~~yaml
stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  before_script:
    - apk add --no-cache jq
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker buildx create --use --name ci-builder
  script:
    - docker buildx build --push --metadata-file image-metadata.json --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" --label "org.opencontainers.image.source=$CI_PROJECT_URL" .
    - IMAGE_DIGEST="$(jq -er '."containerimage.digest"' image-metadata.json)"
    - printf '%s\n' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$'
    - printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" > image.env
    - printf 'IMAGE_REF=%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" >> image.env
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" >> image.env
    - printf 'IMAGE_TAG=%s\n' "$CI_COMMIT_SHA" >> image.env
  artifacts:
    reports:
      dotenv: image.env
    paths:
      - image.env
      - image-metadata.json
    expire_in: 30 days
~~~

Runner cần hỗ trợ Docker-in-Docker và được cấu hình quyền phù hợp, thường là privileged mode. Nếu tổ chức dùng BuildKit, Buildah hoặc builder khác, giữ nguyên nguyên tắc: lấy digest thực tế sau khi push và lưu digest trong artifact.

Với Docker-in-Docker dùng TLS, Runner cần mount volume dùng chung cho chứng chỉ client, thường là `/certs/client`, theo cấu hình Docker executor. Nếu Runner không bật privileged mode hoặc không chia sẻ certificate volume đúng cách, service Docker daemon có thể không khởi động hoặc CLI không kết nối được. Điều chỉnh image version và cấu hình Runner theo chuẩn đã được quản trị viên phê duyệt.

Trong job downstream, khai báo `needs` với `artifacts: true` để nhận dotenv report:

~~~yaml
test_published_image:
  stage: test
  image: docker:27.5.1-cli
  needs:
    - job: build_image
      artifacts: true
  script:
    - test -n "$IMAGE_REF"
    - docker pull "$IMAGE_REF"
    - ./scripts/test-container-image.sh "$IMAGE_REF"
~~~

GitLab nạp các giá trị dotenv thành job variables. Như vậy, job test và deploy dùng đúng digest đã tạo ở job build.

Không tự tạo lại `IMAGE_REF` từ tag trong job deploy. Hãy dùng biến được truyền từ build job và kiểm tra giá trị có tồn tại trước khi deploy.

Dotenv artifact chỉ nên chứa metadata không nhạy cảm như digest, image reference và commit SHA. Không dùng dotenv report để truyền password, token hoặc private key; artifact có thể được tải bởi các job/người dùng có quyền truy cập tương ứng.

## 9. Triển khai image bằng digest vào GitLab Environment

GitLab Environment biểu diễn một đích triển khai cụ thể như development, staging hoặc production. Khi deploy job khai báo `environment:name`, GitLab tạo hoặc cập nhật environment và ghi deployment vào lịch sử của environment sau khi job thực hiện triển khai.

Các predefined variables hữu ích:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_COMMIT_SHA` | Commit được pipeline build. |
| `CI_COMMIT_REF_NAME` | Branch hoặc tag của pipeline. |
| `CI_PIPELINE_ID` | ID pipeline. |
| `CI_JOB_ID` | ID job deploy hiện tại. |
| `CI_ENVIRONMENT_ID` | ID environment, khi job khai báo environment name. |
| `CI_ENVIRONMENT_NAME` | Tên environment. |
| `CI_ENVIRONMENT_URL` | URL environment, khi được khai báo. |
| `CI_ENVIRONMENT_TIER` | Tier của environment. |

Ví dụ deploy staging:

~~~yaml
deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_image
      artifacts: true
    - job: test_published_image
      artifacts: false
  before_script:
    - apk add --no-cache jq
  script:
    - test -n "$IMAGE_DIGEST"
    - test "$IMAGE_REF" = "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - ./scripts/deploy.sh "$IMAGE_REF" staging
    - ./scripts/verify-deployment.sh "$IMAGE_REF" staging
    - |
      jq -n \
        --arg environment "$CI_ENVIRONMENT_NAME" \
        --arg environment_id "$CI_ENVIRONMENT_ID" \
        --arg commit "$CI_COMMIT_SHA" \
        --arg digest "$IMAGE_DIGEST" \
        --arg image "$IMAGE_REF" \
        --arg pipeline "$CI_PIPELINE_ID" \
        --arg job "$CI_JOB_ID" \
        --arg deployed_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
        '{environment: $environment, environment_id: $environment_id, commit: $commit, image_digest: $digest, image_ref: $image, pipeline_id: $pipeline, deploy_job_id: $job, deployed_at: $deployed_at}' \
        > deployment-record.json
  artifacts:
    paths:
      - deployment-record.json
    expire_in: 1 year
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
~~~

Các script `deploy.sh` và `verify-deployment.sh` là script của project, cần triển khai image và xác nhận workload thực tế đang dùng image reference được truyền vào. Artifact `deployment-record.json` lưu bằng chứng gắn commit, digest, pipeline, job và environment.

GitLab Environment history giúp xem deployment nào đã được tạo. Metadata JSON giúp nhóm truy xuất digest cụ thể ngay cả khi cần đối chiếu với hệ thống runtime hoặc công cụ quan sát bên ngoài.

## 10. Ví dụ cập nhật Kubernetes Deployment bằng image digest

Với Kubernetes, trường `image` của container có thể dùng reference theo digest. Ví dụ:

~~~bash
kubectl set image deployment/orders-api \
  orders-api="$IMAGE_REF" \
  --namespace=staging

kubectl rollout status deployment/orders-api \
  --namespace=staging \
  --timeout=180s
~~~

Trong đó `IMAGE_REF` có dạng:

~~~text
registry.example.com/team/orders-api@sha256:4f8b...
~~~

Để kiểm tra Pod đã được cập nhật, có thể xem image được khai báo trong Pod spec:

~~~bash
kubectl get pods \
  --namespace=staging \
  --selector=app=orders-api \
  -o jsonpath='{range .items[*]}{.spec.containers[*].image}{"\n"}{end}'
~~~

Để kiểm tra image ID mà runtime báo cáo:

~~~bash
kubectl get pods \
  --namespace=staging \
  --selector=app=orders-api \
  -o jsonpath='{range .items[*]}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

Với image đa kiến trúc, Pod spec có thể giữ index digest trong image reference, trong khi runtime imageID có thể phản ánh manifest con theo kiến trúc node. Khi so sánh, cần hiểu digest đang kiểm tra là index hay platform manifest.

Không chỉ kiểm tra lệnh `kubectl set image` trả về thành công. Cần chờ rollout hoàn tất, kiểm tra Pod readiness và health endpoint. Nếu rollout thất bại, ghi nhận digest đang được yêu cầu và digest thực tế mà workload báo cáo.

## 11. Promote cùng một digest từ staging sang production

Một cách triển khai an toàn là build một lần rồi promote cùng artifact qua các môi trường.

~~~yaml
deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_image
      artifacts: true
    - job: test_published_image
      artifacts: false
    - job: deploy_staging
      artifacts: false
  before_script:
    - apk add --no-cache jq
  script:
    - test -n "$IMAGE_DIGEST"
    - test "$IMAGE_REF" = "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - ./scripts/deploy.sh "$IMAGE_REF" production
    - ./scripts/verify-deployment.sh "$IMAGE_REF" production
    - |
      jq -n \
        --arg environment "$CI_ENVIRONMENT_NAME" \
        --arg commit "$CI_COMMIT_SHA" \
        --arg digest "$IMAGE_DIGEST" \
        --arg image "$IMAGE_REF" \
        --arg pipeline "$CI_PIPELINE_ID" \
        --arg job "$CI_JOB_ID" \
        --arg deployed_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
        '{environment: $environment, commit: $commit, image_digest: $digest, image_ref: $image, pipeline_id: $pipeline, deploy_job_id: $job, deployed_at: $deployed_at}' \
        > deployment-record.json
  artifacts:
    paths:
      - deployment-record.json
    expire_in: 1 year
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  allow_failure: false
~~~

Ví dụ này chỉ cho phép production deployment trên protected tag và yêu cầu thao tác manual. Project phải cấu hình protected tags, protected environment và quyền deploy tương ứng. Cấu hình thực tế có thể dùng approval rules hoặc quy trình phát hành khác của tổ chức.

Điểm quan trọng là job production nhận cùng `IMAGE_REF` từ build job. Không chạy lại Docker build trong job production. Nếu staging đã kiểm thử digest A, production cũng phải triển khai digest A.

## 12. Ghi lại deployment identity ngoài GitLab

GitLab lưu lịch sử environment và deployment job. Tuy nhiên, để điều tra sự cố hoặc kiểm toán dài hạn, nhóm nên duy trì một deployment record có thể xuất và truy vấn độc lập.

Ví dụ JSON:

~~~json
{
  "service": "orders-api",
  "environment": "production",
  "source": {
    "project": "platform/orders-api",
    "commit_sha": "8a7f2c1d...",
    "ref": "v2.4.0"
  },
  "artifact": {
    "image": "registry.example.com/team/orders-api",
    "tag": "8a7f2c1d...",
    "digest": "sha256:4f8b..."
  },
  "deployment": {
    "pipeline_id": "8124",
    "job_id": "44120",
    "deployed_at": "2026-12-01T12:00:00Z",
    "result": "success"
  }
}
~~~

Các trường quan trọng:

- `service`: service hoặc workload được triển khai.
- `environment`: tên môi trường.
- `commit_sha`: source revision.
- `image.digest`: digest của image được triển khai.
- `pipeline_id` và `job_id`: liên kết tới log GitLab.
- `deployed_at`: thời điểm triển khai theo UTC.
- `result`: kết quả xác minh sau deploy.

Deployment record có thể được lưu như GitLab Job Artifact, gửi đến deployment tracking service hoặc ghi vào hệ thống release metadata. Không ghi secrets, token, mật khẩu hay nội dung biến môi trường nhạy cảm vào record.

Nếu record chỉ tồn tại dưới dạng artifact có thời hạn lưu ngắn, nó có thể biến mất trước khi cần điều tra. Chọn retention phù hợp hoặc lưu bản ghi release vào kho có vòng đời dài hơn.

## 13. Xác minh image có đúng nguồn và đúng digest

Digest bảo đảm định danh nội dung image. Nó không tự chứng minh image được build từ repository hoặc pipeline đáng tin cậy.

Để xác minh nguồn gốc mạnh hơn, kết hợp:

1. **Commit label:** ghi revision trong OCI metadata.
2. **Build provenance:** lưu thông tin builder, source, materials và quy trình tạo image.
3. **SBOM:** ghi danh sách thành phần và dependency bên trong image.
4. **Chữ ký image:** ký image theo digest.
5. **Verification trước deploy:** kiểm tra chữ ký và policy trước khi cập nhật workload.

GitLab có hướng dẫn dùng Cosign để ký image theo digest. Quy trình ký lấy digest sau push, ký chính digest đó và kiểm tra chữ ký trước khi deploy. Cách này tránh ký nhầm một tag đã bị thay đổi.

Ví dụ minh họa kiểm tra digest trong deployment job:

~~~bash
test -n "$IMAGE_DIGEST"
case "$IMAGE_REF" in
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST") ;;
  *)
    echo "Image reference does not match the recorded digest"
    exit 1
    ;;
esac
~~~

Nếu project dùng Cosign, có thể thêm job verify signature và provenance theo identity policy của tổ chức. Không chỉ kiểm tra rằng “có chữ ký”; cần xác nhận signer, issuer, repository, workflow và commit được phép.

## 14. Rollback bằng digest đã triển khai trước đó

Rollback cần khôi phục đúng artifact đã chạy trước đây. Nếu deployment record lưu digest, nhóm có thể lấy digest trước đó và triển khai lại mà không phải build lại commit cũ.

Ví dụ:

~~~text
Current production:
  commit = 9bc123...
  digest = sha256:bbbb...

Previous stable deployment:
  commit = 8a7f2c...
  digest = sha256:aaaa...
~~~

Rollback dùng:

~~~bash
PREVIOUS_IMAGE_REF="registry.example.com/team/orders-api@sha256:aaaa..."
./scripts/deploy.sh "$PREVIOUS_IMAGE_REF" production
./scripts/verify-deployment.sh "$PREVIOUS_IMAGE_REF" production
~~~

Không dùng tag `previous` hoặc `stable` nếu không xác minh tag đang trỏ đến digest nào. Nếu tag đã bị gán lại, rollback có thể triển khai sai image.

Trước khi rollback, kiểm tra:

- Digest cũ vẫn tồn tại trong registry và có thể pull.
- Image tương thích với schema database và API hiện tại.
- Migration có thể rollback hoặc ứng dụng cũ vẫn tương thích với schema mới.
- Secrets và cấu hình runtime phù hợp với phiên bản cũ.
- Health check và rollout verification có thể xác nhận kết quả.

Rollback image không tự rollback database migration hoặc dữ liệu đã thay đổi. Cần kế hoạch riêng cho dữ liệu và schema.

## 15. Quản lý digest cho image đa kiến trúc

Một image có thể chứa nhiều manifest cho các kiến trúc khác nhau. Buildx có thể push một image index trỏ tới manifest `amd64`, `arm64` và các platform khác.

Khi lưu digest:

- Ghi digest của index nếu muốn một reference chung cho nhiều kiến trúc.
- Ghi thêm danh sách platform được publish.
- Nếu cần đối chiếu image runtime trên node cụ thể, lưu platform và digest manifest con.
- Không so sánh config digest với index digest như thể chúng là cùng một đối tượng.

Ví dụ metadata:

~~~json
{
  "image_ref": "registry.example.com/team/api@sha256:1111...",
  "index_digest": "sha256:1111...",
  "platforms": [
    {
      "platform": "linux/amd64",
      "manifest_digest": "sha256:aaaa..."
    },
    {
      "platform": "linux/arm64",
      "manifest_digest": "sha256:bbbb..."
    }
  ]
}
~~~

Các giá trị trên chỉ minh họa cấu trúc. Digest thực tế phải được đọc từ metadata hoặc registry sau khi push.

## 16. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Deploy staging và production dùng cùng tag nhưng chạy khác image | Tag đã được push lại giữa hai lần deploy | Lưu digest sau build và deploy bằng `image@sha256:...`. |
| Không đọc được `containerimage.digest` | Buildx metadata file chưa được tạo, push thất bại hoặc jq không tìm thấy key | Kiểm tra exit code build, nội dung metadata và xác thực key trước khi tạo dotenv. |
| `IMAGE_REF` rỗng trong deploy job | Job deploy không tải dotenv artifact hoặc `needs` thiếu artifacts | Khai báo `needs: build_image` với `artifacts: true`; kiểm tra file dotenv. |
| Image pull bị lỗi sau deploy | Registry credentials thiếu, digest không tồn tại hoặc image đã bị cleanup | Kiểm tra quyền pull và retention policy; giữ digest đang dùng và các release cần rollback. |
| Digest trong manifest khác digest được deploy | Pipeline deploy tạo lại tag hoặc tự resolve tag thay vì dùng digest artifact | Truyền nguyên `IMAGE_REF` từ build job và kiểm tra trước deploy. |
| Kubernetes chạy Pod với image ID khác index digest | Runtime hiển thị manifest digest theo kiến trúc node | Kiểm tra platform và đối chiếu manifest con với OCI index. |
| Commit label không khớp commit pipeline | Build args hoặc labels lấy từ biến sai | Truyền full `CI_COMMIT_SHA` trực tiếp và lưu cùng deployment record. |
| GitLab không hiển thị environment deployment | Job thiếu `environment:name` hoặc job chưa tạo deployment thành công | Kiểm tra keyword environment và trạng thái deploy job. |
| Rollback tag cũ triển khai sai image | Tag đã bị thay đổi hoặc bị xóa | Rollback bằng digest đã lưu trong deployment record. |
| Cùng commit tạo ra digest khác nhau | Base image, dependency, build arguments hoặc thời gian build khác nhau | Pin toolchain và dependencies; lưu provenance và build metadata. |
| Signature verify thất bại | Chữ ký không khớp digest hoặc signer không được policy cho phép | Kiểm tra digest, issuer, identity, repository và attestation policy. |

## 17. Checklist định danh phiên bản trước khi deploy

- [ ] Pipeline ghi full commit SHA từ `CI_COMMIT_SHA`.
- [ ] Image được tag theo full commit SHA để dễ tìm kiếm.
- [ ] Sau khi push, pipeline lấy digest thực tế từ Buildx hoặc registry.
- [ ] Đã phân biệt `containerimage.digest` với `containerimage.config.digest`.
- [ ] Digest được kiểm tra đúng định dạng trước khi tạo deployment artifact.
- [ ] Job build lưu `IMAGE_DIGEST`, `IMAGE_REF` và `SOURCE_COMMIT` bằng dotenv report.
- [ ] Job test và deploy tải đúng artifact từ build job.
- [ ] Deployment dùng `image@sha256:...`, không chỉ dùng tag mutable.
- [ ] Staging và production promote cùng một digest.
- [ ] GitLab deployment job khai báo `environment:name` và deployment tier.
- [ ] Deployment record lưu commit, digest, pipeline ID, deploy job ID, environment và timestamp.
- [ ] Workload được kiểm tra sau deploy, bao gồm rollout và health check.
- [ ] Digest cũ được giữ trong registry theo retention policy để hỗ trợ rollback.
- [ ] Rollback dùng digest đã ghi nhận.
- [ ] Với image đa kiến trúc, lưu index digest và thông tin platform.
- [ ] Với yêu cầu bảo mật cao, verify signature, provenance và SBOM trước deploy.
- [ ] Deployment metadata không chứa secrets hoặc credentials.

## 18. Tài liệu tham khảo

- [GitLab Predefined CI/CD Variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_COMMIT_SHA`, `CI_ENVIRONMENT_NAME`, `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_URL` và deployment tier.
- [GitLab Environments](https://docs.gitlab.com/ci/environments/) — tạo environment, khai báo deployment job và xem lịch sử deployment.
- [GitLab Sign and Verify Container Images](https://docs.gitlab.com/artifact-registry/workflows/sign_images/) — build image, lấy digest sau push và ký image theo digest.
- [Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/) — dùng `--metadata-file` để lấy digest từ kết quả build.
- [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — content-addressable image, manifest và image index.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — dùng digest để pin image và hiểu cách runtime pull image.

