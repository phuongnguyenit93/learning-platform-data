# Gắn tag theo commit hoặc phiên bản và ghi nhận digest sau push

Khi pipeline đóng gói ứng dụng thành container image, một image cần có tên tham chiếu để người dùng và hệ thống triển khai tìm thấy trong registry. Tag theo commit giúp truy ngược image về đúng source revision; tag theo phiên bản như `v1.4.0` giúp nhận diện bản phát hành. Tuy nhiên, tag là tên tham chiếu có thể được cập nhật. Để xác định chính xác nội dung đã push, pipeline cần ghi nhận **digest** của image sau khi registry nhận image.

Trong quy trình GitLab CI/CD, nên build image một lần, push với tag commit và tag phiên bản khi có release, sau đó lấy digest do công cụ build trả về. Job triển khai nhận image reference dạng `registry/path@sha256:...` và dùng đúng digest đó ở staging hoặc production. Cách làm này giữ mối liên hệ giữa source, bản phát hành và nội dung thực tế trong registry.

## 1. Phân biệt image name, tag và digest

Một container image thường được tham chiếu theo dạng:

```text
registry.example.com/group/project/image:tag
registry.example.com/group/project/image@sha256:<digest>
```

Các thành phần:

- **Registry**: nơi lưu image, ví dụ GitLab Container Registry.
- **Repository/image name**: đường dẫn nhóm và project chứa image.
- **Tag**: tên dễ đọc như `a1b2c3...`, `v1.4.0` hoặc `stable`.
- **Digest**: mã băm nội dung manifest theo chuẩn OCI/Docker, thường có dạng `sha256:` theo sau bởi 64 ký tự hex.

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Image repository | `registry.gitlab.com/acme/storefront` | Địa chỉ repository trong registry. |
| Commit tag | `registry.gitlab.com/acme/storefront:8f3a...` | Gắn image với commit cụ thể. |
| Version tag | `registry.gitlab.com/acme/storefront:v1.4.0` | Tên phát hành dễ đọc. |
| Digest reference | `registry.gitlab.com/acme/storefront@sha256:abc...` | Định danh nội dung image theo digest. |

Tag giúp tìm image thuận tiện. Digest xác định nội dung manifest đã được push. Khi một tag bị di chuyển sang image khác, reference theo digest vẫn trỏ đến nội dung cũ nếu registry còn lưu manifest đó.

## 2. Chọn chiến lược tag theo commit và phiên bản

Một pipeline thường cần hai loại tag với mục đích khác nhau.

### Tag theo commit

`CI_COMMIT_SHA` là mã commit đầy đủ mà pipeline đang xử lý. Dùng nó làm tag giúp mỗi image có thể truy ngược về source revision:

```yaml
variables:
  IMAGE_COMMIT_TAG: "$CI_COMMIT_SHA"
```

Ví dụ reference:

```text
registry.gitlab.com/acme/storefront:8f3a9b7c...<full-commit-sha>
```

Nên ưu tiên commit SHA đầy đủ để giảm nguy cơ va chạm. `CI_COMMIT_SHORT_SHA` ngắn và dễ đọc hơn nhưng có xác suất trùng cao hơn trong tập commit lớn. Tag theo commit vẫn có thể bị ghi đè nếu người hoặc job khác push lại cùng tag; muốn bảo đảm bất biến cần bật chính sách tag immutability/protected tags ở registry hoặc giới hạn quyền ghi.

### Tag theo phiên bản phát hành

Khi pipeline chạy trên Git tag phát hành, `CI_COMMIT_TAG` chứa tên Git tag, ví dụ `v1.4.0`. Có thể dùng giá trị đó làm image tag:

```yaml
variables:
  IMAGE_VERSION_TAG: "$CI_COMMIT_TAG"
```

Tag phiên bản giúp người dùng nhận diện release, nhưng chỉ nên được push từ Git tag đã bảo vệ và tuân theo quy ước versioning của project. Docker/OCI tag có quy tắc ký tự riêng; Git tag hợp lệ chưa chắc là Docker tag hợp lệ. Nếu quy ước Git tag có dấu `/` hoặc ký tự không được phép, cần ánh xạ sang image tag hợp lệ một cách xác định.

### Có nên dùng `latest`?

`latest` có thể tiện cho môi trường thử nghiệm hoặc trải nghiệm thủ công, nhưng nó là tag thay đổi theo lần push. Không dùng `latest` làm bằng chứng về phiên bản đang chạy ở production. Nếu cần duy trì tag này, hãy coi nó là alias thuận tiện và luôn lưu digest tương ứng.

## 3. Build một lần và gắn nhiều tag

Khi phát hành `v1.4.0`, cùng một nội dung image có thể được gắn hai tag:

- Tag commit: `:8f3a...` để truy vết source.
- Tag release: `:v1.4.0` để người dùng tìm bản phát hành.

Nên build một lần rồi push cùng image với cả hai tag. Nếu build riêng cho từng tag, khác biệt về dependency, thời điểm tải hoặc môi trường build có thể tạo ra hai digest khác nhau dù tên tag cùng chỉ một release.

Với Docker Buildx, có thể truyền nhiều `--tag` trong cùng lệnh:

```bash
docker buildx build \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" \
  --push \
  .
```

Ví dụ trên giả định pipeline chạy trên Git tag và tag đó hợp lệ với quy tắc tag của image. Với pipeline branch, chỉ thêm tag commit; chỉ thêm tag phiên bản khi `CI_COMMIT_TAG` có giá trị. Buildx tạo một lần và gắn các tag vào cùng kết quả push.

## 4. Ghi nhận digest sau push

Digest chỉ có ý nghĩa khi lấy từ kết quả image đã được xuất lên registry. Không tự tính digest từ tên tag, commit SHA hoặc file Dockerfile. Các công cụ build/push có thể cung cấp digest manifest sau khi push.

Docker Buildx hỗ trợ `--metadata-file` để ghi metadata của kết quả build. Trường `containerimage.digest` chứa digest của image output được push:

```bash
docker buildx build \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --push \
  --metadata-file image-metadata.json \
  .

IMAGE_DIGEST="$(jq -r '."containerimage.digest" // empty' image-metadata.json)"
printf 'Image digest: %s\n' "$IMAGE_DIGEST"
```

Digest thường có dạng:

```text
sha256:4f8c...<64-hex-characters>
```

Để triển khai, ghép repository với digest:

```bash
IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"
```

Với multi-platform build, digest có thể định danh OCI image index/manifest list chứa các manifest cho nhiều kiến trúc. Khi đó, digest index là reference thích hợp để triển khai cùng một bản phát hành trên các node kiến trúc khác nhau. Không nhầm `containerimage.digest` với digest của image config hoặc một layer riêng lẻ.

### Xác minh digest

Sau khi đọc digest từ metadata, nên kiểm tra định dạng trước khi ghi vào dotenv hoặc dùng trong deploy:

```bash
printf '%s' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$' || {
  echo "Build did not return a valid image manifest digest" >&2
  exit 1
}
```

Có thể dùng Buildx để kiểm tra registry resolve được reference theo digest:

```bash
docker buildx imagetools inspect "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
```

Lệnh inspect cần credential đọc registry. Nếu push thành công nhưng inspect thất bại, hãy kiểm tra repository, quyền đọc, kết nối registry và digest được ghi trong metadata.

## 5. Ví dụ GitLab CI: push tag commit và tag release rồi lưu digest

Ví dụ sau dùng GitLab Container Registry và Docker Buildx. Job chỉ publish từ protected branch hoặc protected Git tag để hạn chế việc pipeline không tin cậy ghi image vào registry.

```yaml
stages:
  - publish
  - deploy

publish_image:
  stage: publish
  image: docker:27.4.1-cli
  services:
    - name: docker:27.4.1-dind
      alias: docker
  tags:
    - docker-privileged
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - apk add --no-cache jq
    - docker info
    - docker buildx version
    - docker buildx inspect --bootstrap
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - |
      set -eu
      set -- --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

      if [ -n "${CI_COMMIT_TAG:-}" ]; then
        if ! printf '%s' "$CI_COMMIT_TAG" | grep -Eq '^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$'; then
          echo "Git tag is not a valid OCI/Docker image tag: $CI_COMMIT_TAG" >&2
          exit 1
        fi
        set -- "$@" --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
      fi

      docker buildx build \
        --push \
        --metadata-file image-metadata.json \
        --label "org.opencontainers.image.revision=$CI_COMMIT_SHA" \
        --label "org.opencontainers.image.source=$CI_PROJECT_URL" \
        "$@" .

      IMAGE_DIGEST="$(jq -r '."containerimage.digest" // empty' image-metadata.json)"
      if ! printf '%s' "$IMAGE_DIGEST" | grep -Eq '^sha256:[0-9a-f]{64}$'; then
        echo "Missing or invalid pushed image digest" >&2
        exit 1
      fi

      IMAGE_REF="${CI_REGISTRY_IMAGE}@${IMAGE_DIGEST}"
      docker buildx imagetools inspect "$IMAGE_REF"

      {
        printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST"
        printf 'IMAGE_REF=%s\n' "$IMAGE_REF"
        printf 'IMAGE_COMMIT_TAG=%s\n' "$CI_COMMIT_SHA"
      } > image.env

      if [ -n "${CI_COMMIT_TAG:-}" ]; then
        printf 'IMAGE_VERSION_TAG=%s\n' "$CI_COMMIT_TAG" >> image.env
      fi
  artifacts:
    reports:
      dotenv: image.env
    paths:
      - image-metadata.json
      - image.env
    expire_in: 30 days

deploy_staging:
  stage: deploy
  needs:
    - job: publish_image
      artifacts: true
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - IMAGE_REF="$(sed -n 's/^IMAGE_REF=//p' image.env)"
    - test -n "$IMAGE_REF"
    - ./ci/deploy.sh "$IMAGE_REF" staging

deploy_production:
  stage: deploy
  needs:
    - job: publish_image
      artifacts: true
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - IMAGE_REF="$(sed -n 's/^IMAGE_REF=//p' image.env)"
    - test -n "$IMAGE_REF"
    - ./ci/deploy.sh "$IMAGE_REF" production
```

Các giả định cần đáp ứng trước khi dùng ví dụ:

- Project đã bật GitLab Container Registry và job có các biến `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`.
- Runner tag `docker-privileged` được gắn với runner cho phép Docker-in-Docker. Runner phải bật privileged mode và chia sẻ volume chứng thư TLS client `/certs/client` giữa job và service.
- Image `docker:27.4.1-cli` có Docker Buildx plugin; job cài `jq` để đọc metadata JSON.
- Protected branch và protected Git tag đã được cấu hình trong GitLab.
- `./ci/deploy.sh` là script của project, nhận image reference theo digest và triển khai đúng môi trường.
- Protected environment `production` và quyền người được phép deploy được cấu hình trong GitLab.
- Thời hạn artifact 30 ngày phải đủ dài cho thời gian review/approval và deploy; điều chỉnh `expire_in` theo quy trình phát hành thực tế.

Trong pipeline branch, job push image bằng tag commit. Trong pipeline release tag, cùng lệnh build push cả tag commit và tag phiên bản; cả hai trỏ tới kết quả của một lần build. `image.env` ghi lại digest và reference đầy đủ; file này được lưu thành artifact và tải về qua `needs:artifacts: true`. Ví dụ deploy đọc `IMAGE_REF` trực tiếp từ file artifact làm nguồn có thẩm quyền. Nếu dùng dotenv để cung cấp biến môi trường tiện lợi, cần nhớ các biến pipeline/project có precedence cao hơn có thể ghi đè giá trị dotenv; không để một biến bên ngoài thay đổi image reference được triển khai.

## 6. Dùng digest ở bước triển khai

Sau khi publish, deploy job nên dùng `IMAGE_REF` dạng `registry/path@sha256:...` thay vì dựng lại reference từ một tag có thể thay đổi.

Ví dụ script triển khai:

```bash
#!/usr/bin/env bash
set -euo pipefail

image_ref="${1:?image reference is required}"
environment="${2:?environment is required}"

if ! [[ "$image_ref" =~ @sha256:[0-9a-f]{64}$ ]]; then
  echo "Expected an image reference pinned by digest" >&2
  exit 2
fi

./ci/platform-deploy-command \
  --environment "$environment" \
  --image "$image_ref"
```

Script này là mẫu; `platform-deploy-command` cần được thay bằng công cụ triển khai của nền tảng. Điều kiện kiểm tra bảo đảm script nhận reference có digest trước khi gọi hệ thống đích. Hãy giữ lại image reference trong deployment log hoặc metadata của release để truy vết.

Khi staging đã xác nhận image tốt, production nên nhận cùng `IMAGE_REF`. Không build lại từ cùng commit trong job production, vì môi trường build hoặc dependency bên ngoài có thể đã thay đổi và tạo digest khác. Nếu dùng dotenv variable trực tiếp thay vì đọc file artifact, kiểm tra precedence của GitLab variables và ngăn người gọi pipeline ghi đè biến định danh image.

## 7. Gắn tag phiên bản mà không build lại

Nếu image đã được push theo commit và digest đã được ghi nhận, có thể gắn thêm alias phiên bản cho cùng nội dung mà không build lại. Với Buildx, `imagetools create` có thể tạo tag mới tham chiếu đến manifest đã tồn tại:

```bash
docker buildx imagetools create \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" \
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
```

Lệnh này giả định digest nguồn đã tồn tại trong registry và job có quyền đọc/ghi repository. Cần kiểm tra tag release hợp lệ và chưa được sử dụng theo chính sách phát hành. Với image đa kiến trúc, kiểm tra hành vi manifest/index của registry và phiên bản Buildx.

Thông thường, cách đơn giản hơn là build một lần và truyền cả tag commit lẫn tag phiên bản trong cùng lệnh `buildx build --push` như ví dụ pipeline ở trên. `imagetools create` hữu ích khi muốn tạo alias sau đó hoặc promotion một digest đã được kiểm tra.

## 8. Digest và tính bất biến của bản phát hành

Digest là định danh nội dung, nhưng tính sẵn có của image còn phụ thuộc registry giữ manifest và các blob liên quan. Nếu image bị xóa theo retention policy hoặc cleanup, reference theo digest có thể không còn tải được.

Để bảo đảm khả năng triển khai và rollback:

- Giữ image release trong registry đủ lâu theo chính sách lưu trữ.
- Bảo vệ tag phát hành khỏi việc ghi đè nếu registry hỗ trợ immutable/protected tags.
- Giới hạn quyền push và delete registry cho đúng job/nhóm.
- Lưu digest cùng commit SHA, version, pipeline ID và thời điểm publish.
- Dùng digest đã kiểm tra khi triển khai, rollback và điều tra sự cố.
- Không xóa manifest/layer đang được môi trường production tham chiếu.

Tag theo commit giúp tìm lại image; version tag giúp nhận diện release; digest là giá trị cần dùng để pin nội dung triển khai. Ba giá trị này bổ sung cho nhau.

## 9. Kiểm tra tính nhất quán giữa tag và digest

Sau push, nên kiểm tra các tag dự kiến đều trỏ đến cùng digest. Có thể dùng `docker buildx imagetools inspect` cho từng tag:

```bash
docker buildx imagetools inspect "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
docker buildx imagetools inspect "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
```

Đầu ra hiển thị digest của manifest hoặc image index. Với pipeline release, digest của tag commit và tag phiên bản cần khớp với digest đã ghi nhận trong metadata. Nếu không khớp, có thể tag đã bị ghi đè, job khác push cùng tag hoặc pipeline đã build hai lần.

Lệnh thứ hai chỉ áp dụng cho pipeline chạy trên Git tag; với pipeline branch, `CI_COMMIT_TAG` không có giá trị nên chỉ kiểm tra tag commit.

Khi kiểm tra bằng registry API, phân biệt digest của manifest/index với digest config/layer. Chỉ so sánh cùng loại đối tượng và cùng thuật toán. Với multi-platform image, một tag có thể trỏ đến manifest list/index; từng kiến trúc lại có manifest riêng bên dưới.

## 10. Quản lý quyền và nguồn push

Publish image là thao tác ghi vào registry, do đó không nên cho mọi pipeline từ merge request không tin cậy thực hiện.

Các biện pháp nên kết hợp:

- Chỉ publish từ protected branch hoặc protected tag.
- Dùng credential registry có quyền ghi đúng project/repository.
- Không đưa credential publish vào pipeline từ fork hoặc mã nguồn không tin cậy.
- Giới hạn ai có thể tạo protected release tag.
- Bật tag immutability/protection nếu registry hỗ trợ.
- Tách quyền build, push và deploy nếu quy trình có yêu cầu bảo mật cao.
- Ghi lại digest, commit và pipeline để audit.

`CI_REGISTRY_PASSWORD` thường gắn với credential job và có thời hạn ngắn; không lưu nó vào artifact, dotenv hoặc log. Với registry khác, dùng deploy token hoặc credential được quản lý trong CI/CD variables/secret manager với scope ghi đúng repository.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `docker: command not found` | Image job không có Docker CLI. | Chọn image CLI phù hợp và kiểm tra `docker version`. |
| Không kết nối được Docker daemon | Sai `DOCKER_HOST`, TLS path hoặc runner chưa cấu hình service/network. | Kiểm tra DIND service, cert volume và runner configuration. |
| `denied: requested access to the resource is denied` | Credential không có quyền push hoặc registry path sai. | Kiểm tra `CI_REGISTRY_IMAGE`, project registry và quyền job token. |
| Tag bị từ chối | Git tag chứa ký tự không hợp lệ với OCI/Docker tag. | Ánh xạ sang tag hợp lệ hoặc sửa quy ước release tag. |
| Push thành công nhưng không có digest trong file | Không dùng metadata file, build chưa push hoặc đọc sai trường JSON. | Dùng `--metadata-file`, kiểm tra file và `containerimage.digest`. |
| Digest rỗng hoặc sai định dạng | Metadata không đầy đủ hoặc build output không phải registry image. | Dừng pipeline, không phát hành reference không xác định; kiểm tra log Buildx. |
| Deploy kéo tag khác nội dung đã test | Tag bị ghi đè sau khi test. | Deploy bằng `repository@sha256:...`, không resolve lại tag. |
| Tag commit và version có digest khác nhau | Hai lần build khác nhau hoặc tag đã bị push lại. | Build một lần với nhiều tag và xác minh digest sau push. |
| Digest không tải được sau một thời gian | Registry retention hoặc cleanup đã xóa manifest/blob. | Điều chỉnh retention và bảo vệ image đang được triển khai. |

Khi có lỗi, giữ lại `image-metadata.json`, log push, image reference và pipeline ID. Không tiếp tục deploy nếu digest không hợp lệ hoặc registry không resolve được reference.

## 12. Checklist phát hành image

- Image repository đúng project/registry đích.
- Job publish chỉ chạy trên nguồn được tin cậy và protected.
- Commit tag dùng SHA đầy đủ để truy vết source.
- Version tag tuân theo quy ước release và quy tắc OCI/Docker.
- Một lần build tạo các tag cần thiết cho cùng nội dung.
- Build/push tạo metadata và digest manifest hợp lệ.
- Pipeline xác minh digest và lưu `IMAGE_REF` theo dạng `repository@sha256:...`.
- Digest được truyền sang job sau bằng dotenv artifact hoặc metadata phù hợp.
- Staging và production triển khai cùng digest đã kiểm tra.
- Registry retention giữ image đủ lâu cho deploy và rollback.
- Quyền push/delete và chính sách tag được giới hạn.
- Digest, commit, version và pipeline ID được ghi lại để audit.

## 13. Ghi nhớ

Tag theo commit giúp truy ngược source revision; tag theo phiên bản giúp nhận diện release; digest xác định nội dung manifest đã push. Hãy build một lần, gắn tag commit và tag version trong cùng lần push, lấy digest từ metadata của công cụ build, kiểm tra digest và lưu image reference dạng `repository@sha256:...`. Truyền reference đó sang job deploy bằng dotenv/artifact và triển khai staging/production từ cùng digest. Tag có thể thay đổi và `latest` chỉ là alias; digest mới là định danh cần dùng để pin chính xác nội dung image trong quá trình phát hành.
