# Build image và gắn phiên bản nguồn hoặc digest

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo cổng thông tin tự phục vụ cho lập trình viên. Backend plugin kết nối portal với SCM, CI/CD, Kubernetes và registry. Khi một thay đổi được merge, CI cần build container image, gắn thông tin nguồn, đẩy image lên registry và trả về định danh có thể dùng để triển khai cũng như truy vết về commit đã tạo ra nó.

Một image tag như **latest** hoặc **production** tiện để con người đọc nhưng có thể được di chuyển sang image khác. Git commit SHA cho biết source revision, nhưng không tự xác định image artifact đã build. Image digest xác định nội dung manifest/index trong registry, nhưng không tự cho biết source code, workflow hoặc dependency nào đã tạo ra image đó. Pipeline cần lưu cả source identity và artifact identity, sau đó liên kết chúng bằng metadata/provenance.

Sau bài học, người học có thể:

1. Phân biệt application version, Git revision, image tag và image digest.
2. Build Backstage backend image theo quy trình host build hoặc multi-stage build.
3. Gắn OCI image labels cho source repository, revision, version và build time.
4. Dùng Docker Buildx/GitHub Actions để build và push image.
5. Thu thập digest do registry trả về và dùng digest trong deployment.
6. Hiểu multi-platform image index và platform-specific manifest digest.
7. Liên kết image với Software Catalog entity và CI/CD pipeline.
8. Xuất build metadata, SBOM và provenance để hỗ trợ truy vết.
9. Kiểm tra image sau khi push và xử lý lỗi build/tag/digest.

## 2. Ba định danh cần giữ riêng

Khi build một container image, có ba loại định danh thường xuất hiện:

| Định danh | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **Source revision** | Git commit SHA 8a31f... | Source code chính xác nào được dùng? |
| **Version/tag** | 1.4.0, sha-8a31f..., release-2026.11.30 | Con người hoặc pipeline gọi build/release này bằng tên gì? |
| **Image digest** | sha256:9d1f... | Nội dung image manifest/index chính xác nào được lưu trong registry? |

Các giá trị này bổ sung cho nhau:

- Git SHA định danh source revision.
- Version/tag tạo tên dễ đọc và áp dụng quy ước release.
- Digest định danh artifact theo nội dung và là giá trị phù hợp nhất để triển khai bất biến.

### 2.1. Tag có thể thay đổi

Tag là tên tham chiếu trong registry. Ví dụ:

~~~text
ghcr.io/my-business-shop/payments-api:1.4.0
ghcr.io/my-business-shop/payments-api:main
ghcr.io/my-business-shop/payments-api:latest
~~~

Registry có thể cho phép một tag được cập nhật để trỏ tới manifest khác. Vì vậy, hai lần pull cùng tag latest ở hai thời điểm khác nhau có thể nhận hai image khác nhau.

Tag theo commit giúp tìm image được build từ revision tương ứng:

~~~text
ghcr.io/my-business-shop/payments-api:sha-8a31f9c
~~~

Tuy nhiên, tag sha-... vẫn là tag. Nếu registry cho phép ghi đè tag, nó không tự trở thành immutable. Hãy cấu hình tag immutability/retention policy ở registry nếu nền tảng hỗ trợ, và lưu digest do registry trả về.

### 2.2. Digest định danh artifact

Image reference theo digest có dạng:

~~~text
ghcr.io/my-business-shop/payments-api@sha256:9d1f4a...
~~~

Digest là checksum mật mã của manifest hoặc image index. Khi nội dung manifest thay đổi, digest cũng thay đổi. Triển khai theo digest giúp cluster lấy đúng artifact đã được pipeline kiểm tra, kể cả khi tag dễ đọc bị di chuyển sau đó.

Digest không thay thế kiểm tra chữ ký/provenance. Nó xác định nội dung; hệ thống deploy vẫn cần xác minh registry, nguồn phát hành và policy tin cậy trước khi triển khai.

### 2.3. Version không nhất thiết bằng Git SHA

Một release có thể có version 1.4.0, được build từ commit 8a31f.... Nhiều commit có thể được build trước khi phát hành một version, và một commit có thể được build lại với cấu hình hoặc dependency khác.

Hãy lưu tối thiểu:

- **version:** version ứng dụng/release theo quy ước nhóm.
- **revision:** Git commit SHA chính xác.
- **digest:** digest của image đã push.
- **build ID:** định danh run của CI.
- **source:** URL repository.

## 3. Quy trình build image cho Backstage

Backstage là ứng dụng được tổ chức tùy biến theo workspace, không phải một image đóng gói sẵn dùng chung cho mọi tổ chức. Pipeline build image từ source repository của Backstage app, bao gồm frontend, backend và các plugin nội bộ.

~~~mermaid
flowchart TD
  A["Git push / release tag"] --> B["Checkout exact commit"]
  B --> C["Install dependencies from lockfile"]
  C --> D["Lint, typecheck, test, config validation"]
  D --> E["Build Backstage packages"]
  E --> F["Build OCI image + source labels"]
  F --> G["Push to container registry"]
  G --> H["Capture registry digest"]
  H --> I["Generate build record / provenance"]
  I --> J["Publish release metadata"]
  J --> K["Deploy image@sha256:digest"]
  K --> L["Verify running workload"]
~~~

Các bước trước build bảo đảm artifact chỉ được tạo từ source đã kiểm tra. Bước sau push ghi lại digest và gắn nó với source revision. Deployment dùng cùng digest để tránh tag bị thay đổi giữa build và rollout.

## 4. Chuẩn bị Backstage workspace trước khi build

CI của Backstage thường kiểm tra lint, type, test, config schema và Docker build. Các lệnh dưới đây là ví dụ cho workspace được tạo bằng @backstage/create-app; điều chỉnh script theo package manager và cấu trúc repository thực tế.

~~~sh
yarn install --immutable
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli repo test
yarn build:all
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

Tùy chọn --lax cho phép biến môi trường chưa có trong CI được giữ unresolved; --strict vẫn kiểm tra cấu trúc theo config schema. Không cần đưa secret production vào CI chỉ để validate schema.

Backstage có thể build image sau khi backend bundle đã được tạo:

~~~sh
docker build . -f packages/backend/Dockerfile \
  --tag ghcr.io/my-business-shop/devops-backstage:local
~~~

Build context là repository root để Dockerfile truy cập yarn.lock, root package.json, Yarn configuration, backend bundle và các file cần thiết. Dockerfile nằm tại packages/backend/Dockerfile.

### 4.1. Host build và multi-stage build

| Cách build | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| Host build | CI runner cài dependency, chạy TypeScript/build backend; Docker chủ yếu đóng gói bundle | Thường nhanh hơn, cache dependency hiệu quả |
| Multi-stage build | Docker thực hiện cài dependency, build và đóng gói trong các stage | Khi muốn build hoàn toàn trong container hoặc môi trường CI yêu cầu |

Với host build, dùng cùng Node.js version giữa runner và Docker base image. Khác version có thể gây lỗi native module khi chạy image. Kiểm tra .dockerignore để loại .git, node_modules, cache và file local; không đưa app-config.local.yaml hoặc secret vào build context.

### 4.2. Những gì không nên bake vào image

Image nên chứa application code và production dependencies. Các giá trị theo môi trường được inject khi chạy:

- Database password/connection secret.
- SCM token, OAuth client secret và webhook secret.
- Cloud credential hoặc kubeconfig.
- Environment-specific endpoint và hostname.
- Signing private key.

Không truyền secret bằng Docker ARG hoặc ENV nếu giá trị có thể xuất hiện trong image metadata/history. Dùng BuildKit secret mount cho secret thật sự cần trong bước build, và ưu tiên runtime secret manager cho credential của ứng dụng.

## 5. Gắn source metadata bằng OCI image labels

Open Container Initiative (OCI) định nghĩa bộ key metadata chuẩn có prefix org.opencontainers.image. Các key hữu ích:

| OCI key | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| org.opencontainers.image.source | URL source repository | https://github.com/my-business-shop/devops-backstage |
| org.opencontainers.image.revision | Source control revision | 8a31f9c... |
| org.opencontainers.image.version | Version của phần mềm được đóng gói | 1.4.0 |
| org.opencontainers.image.created | Thời điểm build theo RFC 3339 | 2026-11-30T12:30:00Z |
| org.opencontainers.image.vendor | Tổ chức phát hành | My Business Shop |
| org.opencontainers.image.title | Tên image/phần mềm | DEVOPS_BACKSTAGE |
| org.opencontainers.image.description | Mô tả phần mềm | Internal developer portal |

Các key này giúp registry, scanner và công cụ quản lý image nhận diện nguồn và phiên bản. org.opencontainers.image.revision là source revision, không phải image digest.

### 5.1. Gắn labels trong Dockerfile

Có thể khai báo build arguments và dùng chúng trong LABEL:

~~~dockerfile
ARG SOURCE_URL
ARG VCS_REF
ARG APP_VERSION
ARG BUILD_DATE

LABEL org.opencontainers.image.source=$SOURCE_URL \
      org.opencontainers.image.revision=$VCS_REF \
      org.opencontainers.image.version=$APP_VERSION \
      org.opencontainers.image.created=$BUILD_DATE \
      org.opencontainers.image.vendor="My Business Shop" \
      org.opencontainers.image.title="DEVOPS_BACKSTAGE"
~~~

Đặt các lệnh này trong stage tạo final image để labels nằm trên image được push. Không đặt nhầm vào build stage trung gian rồi giả định metadata tự truyền sang final stage.

~~~sh
docker buildx build . \
  -f packages/backend/Dockerfile \
  --build-arg SOURCE_URL=https://github.com/my-business-shop/devops-backstage \
  --build-arg VCS_REF=8a31f9c1234567890abcdef1234567890abcdef12 \
  --build-arg APP_VERSION=1.4.0 \
  --build-arg BUILD_DATE=2026-11-30T12:30:00Z \
  --tag ghcr.io/my-business-shop/devops-backstage:sha-8a31f9c \
  --push
~~~

Trong pipeline, lấy revision từ commit đang checkout, version từ tag/release metadata và build date từ CI. Không nhập thủ công các giá trị này cho mỗi build.

### 5.2. Labels và manifest annotations

Docker LABEL lưu metadata trong image config. Buildx cũng hỗ trợ annotations để gắn annotation vào OCI manifest, image index hoặc descriptor theo target được chọn. Hai cơ chế có mục đích liên quan nhưng không đồng nhất:

- Image labels thường được đọc qua image config/inspection tools.
- Manifest/index annotations nằm trong OCI descriptor/manifest và có thể được registry/tooling sử dụng ở tầng distribution.

Nếu cần metadata theo OCI distribution, hãy kiểm tra annotation target và registry support của Buildx. Không giả định mọi tool đọc labels cũng sẽ đọc manifest annotations hoặc ngược lại.

## 6. Tag strategy và quy tắc bất biến

Một pipeline thường phát hành nhiều tag cho cùng image digest:

| Tag | Ý nghĩa | Quy tắc đề xuất |
| --- | --- | --- |
| sha-<git-sha> | Build từ source revision | Không ghi đè; bật immutability nếu registry hỗ trợ |
| 1.4.0 | Release version | Chỉ tạo khi phát hành version; không tái sử dụng |
| main | Build mới nhất của nhánh chính | Có thể di chuyển |
| latest | Alias cho image mới nhất theo policy | Không dùng làm định danh production |
| pr-123 | Build phục vụ review | Có retention/cleanup riêng |

Một commit có thể tạo nhiều image khác nhau nếu base image, dependency, build args, platform hoặc toolchain thay đổi. Do đó tag sha-<git-sha> chỉ có ý nghĩa trace source; digest mới xác định artifact cuối cùng.

### 6.1. Đề xuất quy tắc tag

- Pull request: tag tạm pr-<number>-<run-id> nếu cần push image cho test environment.
- Push lên main: tag sha-<short-sha> và alias main.
- Release tag: tag version như 1.4.0, đồng thời giữ tag theo full SHA.
- Production deploy: luôn ghi và triển khai image@sha256:....

Nếu registry hỗ trợ immutable tags, bật cho tag version và tag commit. Tag main/latest là alias di chuyển nên không áp immutable policy cho các tag này.

## 7. Build và push bằng Docker Buildx

Buildx cung cấp build metadata, digest và hỗ trợ provenance/SBOM attestation. Với image được push lên registry, lấy digest từ kết quả build thay vì tự tính digest hoặc suy ra từ tag.

~~~sh
docker buildx build . \
  -f packages/backend/Dockerfile \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.source=https://github.com/my-business-shop/devops-backstage \
  --label org.opencontainers.image.revision=8a31f9c1234567890abcdef1234567890abcdef12 \
  --label org.opencontainers.image.version=1.4.0 \
  --tag ghcr.io/my-business-shop/devops-backstage:sha-8a31f9c \
  --provenance=true \
  --sbom=true \
  --metadata-file build-metadata.json \
  --push
~~~

Sau khi build, file metadata có trường containerimage.digest cùng descriptor metadata. Dùng giá trị này để tạo image reference:

~~~text
ghcr.io/my-business-shop/devops-backstage@sha256:<digest>
~~~

Không dùng containerimage.config.digest thay cho image manifest/index digest trong deployment reference. Registry image reference theo digest cần digest của manifest hoặc image index được push.

### 7.1. Multi-platform image

Nếu build cho linux/amd64 và linux/arm64, registry thường lưu một image index (manifest list) tham chiếu tới manifest của từng platform. Digest được trả về cho index có thể khác digest của từng platform manifest.

Đối với deployment đa kiến trúc, ghi lại digest của index đã push. Runtime chọn manifest phù hợp với platform node. Khi điều tra một node cụ thể, có thể cần xem thêm platform-specific digest.

Không tự ghép digest của từng architecture thành một digest chung; dùng descriptor/index do Buildx và registry cung cấp.

## 8. GitHub Actions: build, push và lưu digest

Ví dụ workflow sau minh họa luồng push image lên GitHub Container Registry (GHCR). Các action version hiển thị để dễ đọc; production nên pin action theo full commit SHA đã được review, đồng thời cập nhật có kiểm soát.

~~~yaml
name: Build Backstage image

on:
  push:
    branches: [main]
    tags: ['v*']

permissions:
  contents: read
  packages: write

jobs:
  build:
    runs-on: ubuntu-latest
    outputs:
      image_ref: ${{ steps.publish.outputs.image_ref }}
    steps:
      - name: Checkout source
        uses: actions/checkout@v6

      - name: Set up Node
        uses: actions/setup-node@v6
        with:
          node-version: 24

      - name: Install dependencies
        run: yarn install --immutable

      - name: Validate and build
        run: |
          yarn backstage-cli repo lint
          yarn tsc:full
          yarn backstage-cli repo test
          yarn backstage-cli config:check --lax --strict \
            --config app-config.yaml \
            --config app-config.production.yaml
          yarn build:all

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Build and push
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          file: packages/backend/Dockerfile
          push: true
          platforms: linux/amd64,linux/arm64
          tags: |
            ghcr.io/my-business-shop/devops-backstage:sha-${{ github.sha }}
            ghcr.io/my-business-shop/devops-backstage:${{ github.ref_name }}
          labels: |
            org.opencontainers.image.source=https://github.com/${{ github.repository }}
            org.opencontainers.image.revision=${{ github.sha }}
            org.opencontainers.image.version=${{ github.ref_name }}
          provenance: true
          sbom: true

      - name: Record immutable image reference
        id: publish
        shell: bash
        run: |
          IMAGE="ghcr.io/my-business-shop/devops-backstage"
          IMAGE_REF="${IMAGE}@${{ steps.build.outputs.digest }}"
          echo "image_ref=${IMAGE_REF}" >> "$GITHUB_OUTPUT"
          echo "Published ${IMAGE_REF}"
~~~

Workflow trên là mẫu cho nhánh/tag được phép phát hành. Với pull request, thường chạy lint/type/test/config và build image không push; không cấp quyền packages: write hoặc credential deploy cho workflow từ fork. Nếu cần kiểm tra image PR, dùng registry và quyền tạm phù hợp.

Trong ví dụ, ref_name được dùng làm version label để minh họa cách lấy metadata từ event. Với nhánh main, giá trị này là tên nhánh chứ không phải SemVer. Nếu tổ chức yêu cầu version ứng dụng theo SemVer, hãy lấy version từ release tag hoặc metadata của package, truyền giá trị đó vào OCI version label và vẫn lưu Git SHA riêng.

### 8.1. Truyền digest sang deployment job

Deployment job nên nhận output image_ref từ build job:

~~~yaml
  deploy:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: Checkout deployment manifests
        uses: actions/checkout@v6

      - name: Deploy immutable image
        env:
          IMAGE_REF: ${{ needs.build.outputs.image_ref }}
        run: |
          echo "Deploying ${IMAGE_REF}"
          # Update manifest/Helm values with IMAGE_REF.
          # Apply deployment using the approved deployment mechanism.
~~~

Trong pipeline thật, bước deploy cần dùng công cụ triển khai đã được tổ chức phê duyệt. Không chỉ in digest ra log rồi để manifest production tiếp tục tham chiếu tag mutable.

### 8.2. Lưu ý về Git context

docker/build-push-action mặc định có thể build từ Git context của event. Khi đó thay đổi file được tạo trong các step trước build không tự động xuất hiện trong build context. Nếu workflow cần build từ workspace đã checkout và có file được sinh ra trước đó, đặt context: . sau bước checkout.

## 9. Lưu build metadata và release record

Sau khi image được push, pipeline nên lưu một record có thể được tra cứu từ deployment, Backstage hoặc hệ thống release:

~~~json
{
  "component": "component:default/devops-backstage",
  "source": "https://github.com/my-business-shop/devops-backstage",
  "revision": "8a31f9c1234567890abcdef1234567890abcdef12",
  "version": "1.4.0",
  "image": "ghcr.io/my-business-shop/devops-backstage",
  "digest": "sha256:9d1f4a...",
  "imageRef": "ghcr.io/my-business-shop/devops-backstage@sha256:9d1f4a...",
  "buildId": "github-actions-1842",
  "workflow": ".github/workflows/build-image.yml",
  "platforms": ["linux/amd64", "linux/arm64"],
  "created": "2026-11-30T12:30:00Z"
}
~~~

Đây là schema ví dụ của release record nội bộ, không phải schema bắt buộc của Backstage. Có thể lưu dưới dạng build artifact, release asset, deployment record hoặc trong plugin backend chuyên trách.

### 9.1. Liên kết với Software Catalog

Backstage Catalog entity mô tả component và quan hệ sở hữu. Annotation có thể liên kết entity với SCM hoặc pipeline mà plugin tương ứng hiểu.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: devops-backstage
  description: Internal developer portal
  annotations:
    github.com/project-slug: my-business-shop/devops-backstage
    circleci.com/project-slug: github/my-business-shop/devops-backstage
    delivery.my-business-shop.io/image: ghcr.io/my-business-shop/devops-backstage
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: developer-platform
~~~

github.com/project-slug và circleci.com/project-slug là annotation được Backstage/plugin hỗ trợ theo integration tương ứng. delivery.my-business-shop.io/image là custom annotation minh họa; cần plugin hoặc processor nội bộ đọc nó mới có hành vi cụ thể.

Catalog descriptor phù hợp để lưu liên kết ổn định như repository, pipeline, registry image name hoặc dashboard. Không nên cập nhật file catalog-info.yaml bằng một commit mới sau mỗi build chỉ để ghi digest mới nhất. Digest thay đổi theo từng artifact; hãy lưu per-build digest trong release/deployment record và hiển thị qua CI/CD/deployment plugin. Nếu tổ chức muốn Catalog có pointer tới deployment hiện tại, hãy cập nhật tự động qua entity provider/processor hoặc API có kiểm soát, đồng thời giữ lịch sử release ở nơi phù hợp.

### 9.2. Không nhầm Catalog annotation với image metadata

Có hai lớp metadata:

- **OCI image labels/annotations:** đi cùng image trong registry, dùng để nhận diện source/version của artifact.
- **Backstage Catalog annotations:** metadata trên entity, dùng để liên kết component với hệ thống bên ngoài.

Hai lớp có thể mang cùng repository URL hoặc version, nhưng không tự đồng bộ với nhau. Pipeline hoặc integration service cần ghi nhận và đối chiếu chúng.

## 10. Xác minh image sau khi push

Sau push, xác minh registry trả đúng digest và metadata:

~~~sh
docker buildx imagetools inspect \
  ghcr.io/my-business-shop/devops-backstage@sha256:<digest>

docker image inspect \
  ghcr.io/my-business-shop/devops-backstage:sha-8a31f9c \
  --format '{{json .Config.Labels}}'
~~~

Kiểm tra:

1. Registry reference đúng repository và digest.
2. org.opencontainers.image.revision bằng commit SHA được checkout.
3. org.opencontainers.image.source trỏ đúng repository.
4. org.opencontainers.image.version khớp release version hoặc build convention.
5. Image index có đúng platform cần triển khai.
6. Provenance/SBOM attestation đã được tạo và gắn với digest mong đợi nếu pipeline yêu cầu.
7. Image có thể pull bằng danh tính runtime của cluster.
8. Container khởi động, health check đạt và Backstage kết nối được database/auth provider.

Không chỉ kiểm tra tag tồn tại. Một tag có thể đã trỏ sang digest khác sau lần build.

## 11. Provenance, SBOM và chữ ký

Digest xác định artifact nhưng không giải thích cách artifact được tạo ra. Với production release, nên liên kết digest với bằng chứng build:

- **Provenance:** source revision, builder/workflow, build parameters và quan hệ giữa source với artifact.
- **SBOM:** danh sách package/dependency được đóng gói trong image.
- **Signature:** chứng minh image/attestation được ký bởi identity hoặc key được tin cậy.
- **Policy verification:** kiểm tra chữ ký, builder identity, source repository, branch/workflow và yêu cầu bảo mật trước deploy.

Docker Buildx và docker/build-push-action hỗ trợ tạo provenance và SBOM attestations. Bật provenance: true và sbom: true là bước tạo bằng chứng; deployment pipeline vẫn phải verify attestation theo trust policy.

Không coi label org.opencontainers.image.revision là provenance hoàn chỉnh. Label do build process ghi; nó không tự chứng minh builder đã lấy source từ commit đó hoặc pipeline được tin cậy. Dùng attestation được ký và xác minh khi cần bằng chứng chuỗi cung ứng.

## 12. Triển khai image bằng digest

Kubernetes Deployment nên dùng image reference đầy đủ theo digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: devops-backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: devops-backstage
  template:
    metadata:
      labels:
        app: devops-backstage
    spec:
      containers:
        - name: backstage
          image: ghcr.io/my-business-shop/devops-backstage@sha256:9d1f4a...
          ports:
            - name: http
              containerPort: 7007
~~~

Digest trong ví dụ là placeholder; production phải được lấy từ output thật của build job. Không copy digest minh họa vào manifest.

Nếu dùng Helm, đặt repository và digest thành hai values riêng:

~~~yaml
image:
  repository: ghcr.io/my-business-shop/devops-backstage
  digest: sha256:9d1f4a...
~~~

Template:

~~~yaml
image: "{{ .Values.image.repository }}@{{ .Values.image.digest }}"
~~~

Không nối đồng thời tag và digest theo dạng :tag@sha256:... trừ khi công cụ yêu cầu giữ tag để hiển thị; digest vẫn là phần xác định nội dung được pull.

### 12.1. Ghi nhận image đang chạy

Sau rollout, đối chiếu image reference mong muốn với image được Kubernetes runtime báo cáo:

~~~sh
kubectl get pods -l app=devops-backstage \
  -o jsonpath='{range .items[*]}{.metadata.name}{": "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

imageID thường chứa digest đã pull, nhưng format có thể khác theo container runtime. Dùng dữ liệu này để xác minh Pod đang chạy artifact mong đợi, không chỉ kiểm tra Deployment spec.

## 13. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Docker build không tìm thấy yarn.lock | Build context là packages/backend thay vì repository root | Chạy build từ root với -f packages/backend/Dockerfile |
| Native module lỗi khi container start | Node version host build khác Node base image | Đồng bộ Node version |
| Image build được local nhưng thiếu plugin nội bộ | Dockerfile không copy package/plugin hoặc backend bundle chưa được build | Kiểm tra yarn build:all, bundle và Dockerfile context |
| Labels rỗng | Build args không được truyền hoặc LABEL nằm ở stage không phải final | Kiểm tra args và final stage |
| Tag tồn tại nhưng digest thay đổi | Tag mutable bị push lại | Dùng digest đã ghi nhận và bật immutable tag policy |
| Buildx không trả digest | Build chưa push, output không phải registry hoặc action output chưa được capture | Kiểm tra push: true và build metadata |
| Multi-platform pull lỗi | Thiếu platform manifest hoặc registry/index không đúng | Inspect image index và platforms |
| Deployment chạy image cũ | Manifest vẫn dùng tag cache hoặc digest chưa cập nhật | Kiểm tra rendered manifest và Pod imageID |
| Provenance/SBOM không xuất hiện | Attestation chưa bật hoặc registry/tool không hỗ trợ | Kiểm tra Buildx flags, registry và attestation referrer |
| Backstage Catalog không hiện build status | Thiếu CI annotation/plugin hoặc entity chưa liên kết pipeline | Kiểm tra annotation, plugin integration và quyền API |
| Catalog hiển thị digest cũ | Metadata deployment không được cập nhật | Đọc release record/deployment plugin hoặc cập nhật entity provider |
| Workflow không thấy file được generate trước build | Buildx đang dùng Git context mặc định | Dùng checkout và context: . |
| Registry từ chối push | Thiếu permission/package visibility hoặc login sai | Kiểm tra token scope và registry auth |

### Quy trình chẩn đoán

1. Ghi lại commit SHA, workflow run ID và tag dự kiến.
2. Kiểm tra build logs và Docker build context.
3. Kiểm tra labels/annotations trong image config và manifest.
4. Xác nhận registry đã nhận image.
5. Lấy digest từ output Buildx/action hoặc registry.
6. Inspect image theo digest và kiểm tra platform.
7. Đối chiếu provenance/SBOM nếu release policy yêu cầu.
8. Xác nhận release record chứa source revision và digest tương ứng.
9. Kiểm tra Deployment spec và Pod imageID.
10. Chỉ rollback/roll forward sau khi xác định đúng digest đang chạy và digest mục tiêu.

## 14. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE có repository Backstage monorepo. Mỗi lần merge vào main, pipeline cần build backend image và publish lên GHCR. Hiện tại Deployment dùng tag latest, Catalog entity có link tới GitHub repository nhưng không thể xác định Pod đang chạy commit nào.

**Yêu cầu:**

1. Hoàn thiện CI checks: lint, typecheck, test, config validation và yarn build:all.
2. Build image bằng Dockerfile tại packages/backend/Dockerfile với build context ở repository root.
3. Gắn OCI labels source, revision, version, created.
4. Push tag sha-<full-git-sha> lên registry.
5. Bật registry tag immutability nếu có thể.
6. Bật Buildx provenance và SBOM attestation.
7. Capture output digest và tạo image reference repository@sha256:digest.
8. Lưu release record gồm component, source URL, Git SHA, version, digest, build ID và platform.
9. Liên kết Catalog entity với repository và CI/CD provider bằng annotation phù hợp.
10. Dùng release/deployment record để hiển thị digest theo từng lần build.
11. Thay Kubernetes Deployment từ latest sang image reference theo digest.
12. Sau rollout, xác minh Pod imageID khớp digest mong đợi.
13. Thử push lại một tag mutable để quan sát digest thay đổi, rồi xác nhận deployment theo digest vẫn trỏ artifact cũ.
14. Viết runbook truy vết từ Pod → digest → release record → Git commit → workflow run.

**Tiêu chí hoàn thành:** Mỗi image production có source revision và digest; pipeline không triển khai tag mutable; Catalog có liên kết tới repository/CI; release record nối được artifact với source; deployment và Pod runtime được xác minh bằng digest.

## 15. Checklist trước production

- [ ] CI checkout đúng commit và lưu full Git SHA.
- [ ] Lint, typecheck, test và config validation pass trước image build.
- [ ] Backstage backend bundle được build trước khi Docker đóng gói.
- [ ] Docker build context là repository root khi dùng packages/backend/Dockerfile.
- [ ] Node version của host build khớp base image.
- [ ] .dockerignore loại file local, secret, cache và node_modules.
- [ ] Không bake production secret vào image.
- [ ] OCI source, revision, version và created labels được gắn.
- [ ] Version/tag strategy được định nghĩa rõ.
- [ ] Tag theo commit/release không bị ghi đè nếu registry hỗ trợ immutability.
- [ ] Buildx push image và pipeline capture digest từ output thật.
- [ ] Multi-platform image index được kiểm tra nếu build nhiều kiến trúc.
- [ ] Provenance/SBOM được tạo khi release policy yêu cầu.
- [ ] Signature/attestation được verify theo trust policy.
- [ ] Release record lưu source revision, digest, build ID và image reference.
- [ ] Catalog annotation liên kết repository/CI; custom annotation có consumer rõ ràng.
- [ ] Deployment manifest dùng image@sha256:digest.
- [ ] Pod runtime imageID được đối chiếu sau rollout.
- [ ] Có quy trình rollback bằng digest đã biết.
- [ ] Có retention policy cho image, build record, SBOM và provenance.

## 16. Ghi nhớ

Build image là bước tạo artifact từ source; gắn source revision và digest là bước làm cho artifact có thể truy vết và triển khai chính xác. Git SHA xác định source, tag giúp con người gọi tên build, còn digest xác định nội dung manifest/index trong registry. Với DEVOPS_BACKSTAGE, CI cần build Backstage bundle, tạo image với OCI metadata, push image, lưu digest cùng release record và liên kết component với repository/CI trong Catalog. Production deployment nên dùng repository@sha256:digest, sau đó đối chiếu Pod imageID. Provenance, SBOM và chữ ký bổ sung bằng chứng về cách image được tạo và ai phát hành nó.

## Tài liệu tham khảo

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/)
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/)
- [Backstage — Well-known Annotations on Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [OCI — Image Specification Annotations](https://specs.opencontainers.org/image-spec/annotations/)
- [Docker — Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker — Build and push GitHub Action](https://github.com/docker/build-push-action)
- [Docker — GitHub Actions build guide](https://docs.docker.com/build/ci/github-actions/)
