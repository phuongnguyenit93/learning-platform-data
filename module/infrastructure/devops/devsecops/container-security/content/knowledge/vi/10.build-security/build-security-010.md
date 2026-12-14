# Dọn dẹp builder, cache và thông tin xác thực sau build

## 1. Bối cảnh, mục tiêu và phạm vi

Một lệnh **docker buildx build** kết thúc thành công chưa đồng nghĩa mọi dấu vết build đã biến mất. Builder có thể giữ source code, dependency, layer trung gian và cache mount; runner CI có thể giữ SSH agent, token, cấu hình đăng nhập registry, file tạm và log. Cache từng được export lên registry hay dịch vụ lưu trữ khác có vòng đời riêng với cache trên máy build.

Trong chương **Bảo mật build** của module **DEVSECOPS_CONTAINER_SECURITY**, dọn dẹp sau build là một kiểm soát của chuỗi cung ứng container. Nó bổ sung cho thiết kế image an toàn, quản lý secrets, SBOM, quét lỗ hổng và bảo vệ registry trước khi workload được chạy với giới hạn đặc quyền, chính sách Pod/Kubernetes và giám sát runtime. Mục tiêu là giới hạn dữ liệu và quyền còn tồn tại sau mỗi lần xây dựng image, đồng thời giữ lại đúng bằng chứng cần cho truy vết.

Sau khi học bài này, bạn có thể:

1. Xác định tài nguyên build tồn tại tại đâu: image, builder, cache local/remote, runner và kho credential.
2. Kiểm kê builder trước khi dọn và chọn lệnh có phạm vi thay vì xóa diện rộng.
3. Phân biệt **docker buildx prune**, **docker builder prune**, **docker buildx rm**, **docker image rm** và retention của registry.
4. Quản lý vòng đời SSH agent, BuildKit secrets, token đăng nhập registry và file credential tạm.
5. Thiết kế cleanup CI có **trap/finally**, xử lý cả trường hợp thất bại và runner bị gián đoạn.
6. Thực hành với secret giả trên builder riêng, xác minh cache đã được xử lý và artifact cuối không chứa secret mount.

**Giới hạn quan trọng:** Dọn cache không thể sửa việc secret đã lọt vào image, log hoặc registry. Khi credential lộ, phải thu hồi/rotate tại hệ thống cấp quyền và xử lý các bản sao liên quan.

## 2. Dấu vết sau một lần build

Ví dụ pipeline: runner checkout repository → BuildKit tải dependency riêng tư → tạo image → export cache → scan/SBOM → push registry. Mỗi thành phần có một chính sách lưu giữ khác nhau.

~~~mermaid
flowchart TD
    A["Runner CI<br/>workspace, SSH agent, Docker config"] --> B["BuildKit builder<br/>layer, metadata, cache mount"]
    B --> C["Image cuối<br/>local Docker Engine"]
    B --> D["Registry cache / CI cache / object storage"]
    C --> E["Registry chứa image, SBOM, attestation"]
    A --> F["CI logs và artifacts"]
    D --> G["Retention, quyền đọc và quy trình xóa riêng"]
    E --> G
    F --> G
~~~

| Nơi lưu | Dữ liệu có khả năng còn lại | Kiểm soát sau build |
| --- | --- | --- |
| **Image cuối** | Binary, cấu hình, layer, file bị COPY nhầm, ENV | Scan filesystem/image metadata, thay artifact nếu lộ |
| **BuildKit builder** | Source/dependency, intermediate layers, cache mount | Quản lý owner, GC/prune theo builder, xóa builder riêng |
| **Docker image store** | Image dùng **--load**, các tag và layer local | Xóa đúng image local không còn cần |
| **Remote cache** | Cache từng xuất bằng **--cache-to** | Phân quyền, TTL, kiểm tra/xóa theo backend |
| **Registry image** | Manifest, blob, tag/digest, SBOM, provenance | Retention, registry policy, xử lý bản sao và backup |
| **Runner/workspace** | Checkout, file tạm, Docker config, biến secret | CI isolation, cleanup, secret management |
| **SSH agent / credential helper** | Khóa đang được agent dùng, token phiên đăng nhập | Đóng phiên của job, logout, revoke khi lộ |
| **CI logs, artifacts** | Output lệnh, đường dẫn, URL chứa token | Masking, hạn quyền xem, retention và incident handling |

Điểm mấu chốt: **BuildKit secret mount** và **SSH mount** chỉ hiện diện trong lệnh **RUN** được cấp quyền, nhưng *chương trình bên trong RUN vẫn có thể tự sao chép secret vào file, in token ra log hoặc đưa nội dung riêng tư vào output*. Khi đó image hoặc cache có thể chứa dữ liệu nhạy cảm dù mount được cấu hình đúng.

Prune cache local không xóa remote cache. Xóa image local không xóa image đã push. **docker logout** không vô hiệu hóa token còn sống ở registry. Từng vị trí phải được kiểm tra riêng.

## 3. Quy trình ra quyết định trước khi dọn

### 3.1. Quyền sở hữu và phạm vi

Trước khi dùng lệnh cleanup, xác minh:

- Builder thuộc một job, một dự án, cả nhóm hay nhiều nhóm? Driver là **docker**, **docker-container**, **kubernetes** hoặc remote?
- Có build, scan, test, deployment đang sử dụng builder, image hoặc cache đó?
- Cache có được export sang registry, dịch vụ cache CI hoặc object storage?
- Image tag/digest nào cần giữ cho triển khai, rollback, điều tra hoặc đối chiếu SBOM?
- Agent, Docker config và secret file do job tạo hay thuộc người dùng/máy chia sẻ?

**Nguyên tắc vận hành:** Với job biệt lập, dọn tài nguyên riêng ngay sau khi không còn cần. Với builder dùng chung, áp dụng lịch GC, giới hạn dung lượng, thời hạn lưu và owner rõ ràng; không prune giữa lúc có build quan trọng đang hoạt động.

### 3.2. Ngăn secret đi vào layer ngay từ đầu

Cách làm sai:

~~~dockerfile
# SAI: private key có nguy cơ nằm trong layer/cache.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@github.com:ORG/private-repo.git
RUN rm /root/.ssh/id_ed25519

# SAI: build ARG/ENV không phải kênh an toàn cho secret.
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
~~~

Xóa file ở **RUN** sau không xóa nội dung của layer **COPY** trước đó. Lịch sử, cache hoặc artifact đã xuất có thể còn giữ dữ liệu.

Thay bằng cơ chế tạm thời:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN apk add --no-cache git openssh-client

# File này phải chứa host key được xác minh độc lập.
COPY build-ssh/known_hosts /etc/ssh/ssh_known_hosts

RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:ORG/private-repo.git /work

FROM alpine:3.21
# Chỉ sao chép artifact đã build, không sao chép private key hay Git cache.
COPY --from=fetch /work/dist/app /app
ENTRYPOINT ["/app"]
~~~

~~~bash
# Agent do máy build/CI cung cấp khóa hợp lệ.
docker buildx build --ssh default -t private-app:local .
~~~

Dockerfile là ví dụ mô hình: repository và **/work/dist/app** phải tồn tại trong dự án thực. Host key cần được đối chiếu fingerprint qua kênh tin cậy; không tin ngay kết quả **ssh-keyscan**. Stage **fetch** vẫn có thể giữ source riêng tư trong cache, kể cả khi final image chỉ nhận artifact.

Với token HTTPS, sử dụng **RUN --mount=type=secret** và **docker buildx build --secret**. Không đặt token trong **ARG**, **ENV**, URL, command line có thể được log, build context hoặc file version control.

## 4. Kiểm kê builder và dung lượng cache

### 4.1. Xem builder, driver và cache

~~~bash
# Liệt kê các builder và driver.
docker buildx ls

# Chi tiết của builder đã được phân quyền quản lý.
docker buildx inspect --builder team-builder

# Thống kê record cache trong đúng builder.
docker buildx du --builder team-builder

# Thống kê image, container, volume, build cache của Docker Engine local.
docker system df -v
~~~

Tên **team-builder** là placeholder. **docker buildx du** cho biết cache của builder đang xét và phần có thể thu hồi. **docker system df -v** chỉ đo phạm vi Docker Engine local mà CLI đang kết nối; không thể thay thế báo cáo của BuildKit remote, registry cache hay object storage.

Bảng lựa chọn:

| Công cụ | Phạm vi | Trường hợp nên dùng |
| --- | --- | --- |
| **docker buildx prune --builder NAME** | Cache của một Buildx builder | Team/job biết rõ builder và chính sách cache |
| **docker builder prune** | Cache Docker builder do Engine local quản lý | Máy chỉ dùng cache tương ứng của Docker daemon |
| **docker buildx rm NAME** | Instance Buildx builder đã chỉ định | Builder tạm thuộc riêng job và không còn dùng |
| **docker image rm IMAGE:TAG** | Image trong Docker image store local | Xóa image test/local không còn cần |
| **docker system prune** | Nhiều nhóm tài nguyên Docker local | Bảo trì host đã được lên kế hoạch, có owner |

Không mặc định dùng **docker system prune -a --volumes** sau mỗi build. Phạm vi lệnh rộng hơn cache builder, có thể làm mất image/volume/container mà người khác cần.

### 4.2. Dọn cache theo tuổi trên builder dùng chung

~~~bash
# Kiểm tra trước.
docker buildx du --builder team-builder

# Ví dụ: thu hồi cache phù hợp bộ lọc cũ hơn 7 ngày.
docker buildx prune \
  --builder team-builder \
  --filter "until=168h" \
  --force

# Kiểm tra lại sau.
docker buildx du --builder team-builder
~~~

**--force** bỏ xác nhận tương tác; chỉ dùng trong automation khi tên builder, phạm vi và lịch GC đã được phê duyệt. **until=168h** lọc theo tuổi cache, không bảo đảm cache mới hơn hay đang dùng sẽ được thu hồi. Prune thường khiến lần build sau cần tải lại dependency/build lại layer; cân bằng giữa dung lượng, bảo mật và hiệu năng.

Với Docker Engine local có thể dùng:

~~~bash
docker builder prune --filter "until=168h"

# --all mở rộng phạm vi cache không dùng; áp dụng khi hiểu tác động.
docker builder prune --all --filter "until=168h"
~~~

Hai lệnh trên không thay thế việc prune/xóa từng Buildx builder tách biệt ở driver hoặc daemon khác. Với builder chạy lâu dài, nên cân nhắc cấu hình garbage collection của BuildKit theo giới hạn dung lượng và tuổi record, kèm giám sát ổ đĩa.

### 4.3. Xóa builder tạm của CI

Cách biệt lập tài nguyên là tạo builder có tên riêng cho một job rồi hủy đúng builder đó:

~~~bash
# Chọn tên duy nhất, bảo đảm không trùng builder đang tồn tại.
docker buildx create \
  --name ci-build-1234 \
  --driver docker-container

docker buildx inspect --builder ci-build-1234 --bootstrap

docker buildx build \
  --builder ci-build-1234 \
  --load \
  -t demo:local \
  .

# Sau build và các bước cần builder:
docker buildx rm ci-build-1234
~~~

Đối với driver **docker-container**, xóa builder thường thu hồi container/state do Buildx quản lý trừ khi chủ ý giữ state. Vẫn cần kiểm tra tài nguyên còn lại, đặc biệt nếu builder dùng volume riêng, không hoàn thành cleanup hay dùng cache từ xa. Không xóa builder có nhiều job đang sử dụng.

**--load** nạp image cuối vào Docker image store, nên **docker buildx rm** không tự xóa image local ấy. Nếu image chỉ dành cho thử nghiệm, gỡ đúng tag bằng **docker image rm** sau khi không còn cần.

## 5. Giới hạn rủi ro từ cache local và cache từ xa

### 5.1. Mã nguồn riêng tư trong intermediate layer

Ví dụ:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=ssh,required=true go mod download
COPY . .
RUN go build -o /out/app ./cmd/app
~~~

Khóa SSH không được tự sao chép vào layer nếu forwarding được cấu hình đúng. Tuy nhiên, cache của **go mod download** và các stage build có thể giữ module riêng tư hoặc source. Một image runtime tối giản chỉ hạn chế thành phần *cuối cùng*, không xóa cache stage build.

Cache mount cũng có thể giữ dữ liệu:

~~~dockerfile
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build ./...
~~~

**type=cache** được thiết kế để giữ dữ liệu qua các lần build; không dùng nó để giữ token/khóa SSH. Phải đánh giá liệu dependency hoặc kết quả build riêng tư có đi vào mount hay không và phân quyền cho builder tương ứng.

### 5.2. Registry cache có vòng đời độc lập

Ví dụ cú pháp export/import cache:

~~~bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  -t registry.example.com/team/app:1.0 \
  --push \
  .
~~~

**mode=max** có thể export nhiều kết quả trung gian, tăng hiệu quả cache nhưng cũng tăng nguy cơ phân phối layer chứa source/dependency riêng tư tới nơi người khác được phép đọc. Đây là ví dụ để phân tích rủi ro, không phải lựa chọn mặc định cho mọi pipeline. **mode=min** thu hẹp nội dung export so với **mode=max**, nhưng vẫn cần review các layer cuối và quyền truy cập.

Khi có remote cache, hãy ghi lại:

1. Reference/tag/bucket/cache key cụ thể và owner.
2. Nhóm được quyền đọc, ghi, overwrite và xóa.
3. Nội dung nhạy cảm có thể xuất hiện trong các layer trung gian.
4. TTL/retention, backup, bản sao và cơ chế garbage collection của backend.
5. Cách xác nhận thực sự đã xóa cache; xóa tag không luôn đồng nghĩa blob bị xóa ngay.

Không suy luận rằng **docker buildx prune** ở local xóa được cache **type=registry**, **type=gha** hoặc object storage. Việc xóa cần công cụ/chính sách của backend tương ứng. Cache dùng chung giữa nhánh tin cậy và pull request không tin cậy phải được cách ly quyền truy cập.

### 5.3. Một chính sách retention tham khảo

| Môi trường | Cách tiếp cận |
| --- | --- |
| Runner dùng một lần | Hủy builder riêng sau job; remote cache có policy độc lập |
| Builder của cả team | Giới hạn dung lượng và tuổi record; lịch GC kèm cảnh báo |
| Repository chứa dependency nhạy cảm | Builder/cache riêng, hạn quyền đọc, cân nhắc không export intermediate cache |
| Điều tra incident | Giữ bằng chứng có thời hạn, phân quyền, xóa theo quy trình điều tra |

Các con số như 24 giờ hay 7 ngày chỉ là ví dụ. Retention phải phù hợp yêu cầu tái lập build, khả năng rollback, chi phí và quy định của tổ chức.

## 6. Dọn SSH agent, BuildKit secret và credential registry

### 6.1. SSH agent: socket tạm không đồng nghĩa agent đã dừng

**RUN --mount=type=ssh** chỉ cấp socket trong lệnh được mount; agent vẫn có thể tiếp tục chạy ở máy build/CI. Cần phân biệt:

- **Agent riêng do CI job tạo:** Dừng khi job kết thúc, bảo đảm runner/workspace được dọn.
- **Agent chung của developer:** Không kill agent hoặc chạy **ssh-add -D** khi có thể làm mất danh tính của người dùng/job khác.
- **Agent/secret manager do nền tảng quản lý:** Hủy session theo cơ chế nền tảng và thu hồi quyền khi cần.

Ví dụ shell cho agent *riêng của job*:

~~~bash
set -euo pipefail
eval "$(ssh-agent -s)"

cleanup_agent() {
  # Chỉ chấm dứt agent vừa được chính job khởi tạo.
  ssh-agent -k >/dev/null 2>&1 || true
}
trap cleanup_agent EXIT

# Tệp khóa được secret manager/runner cung cấp, không nằm trong Git.
ssh-add "$CI_DEPLOY_KEY_FILE"

docker buildx build --ssh default --load -t private-app:ci .
~~~

Không bật **set -x**, không in private key, không đưa tệp khóa vào Docker context. Nếu job tự tạo file khóa tạm, phải quản lý/xóa file đó trong cleanup riêng. **ssh-agent -k** không thu hồi khóa tại Git server: nếu khóa đã lộ cần revoke deploy key và phát hành khóa mới.

### 6.2. BuildKit secret mount

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=api_token,required=true \
    sh -eu -c 'test -s /run/secrets/api_token; echo "secret mount available"'
~~~

~~~bash
# CI_API_TOKEN phải đến từ secret manager của runner.
docker buildx build \
  --secret id=api_token,env=CI_API_TOKEN \
  -t my-app:ci \
  .
~~~

Secret mount không tự trở thành layer và được BuildKit tháo sau lệnh **RUN**. Không cần thêm lệnh **rm /run/secrets/api_token** để "xóa secret mount". Điều cần kiểm soát là file/biến nguồn secret trên runner, output do lệnh tạo, build cache và log.

Thay đổi secret không tự động làm mất hiệu lực cache của lệnh. Nếu secret ảnh hưởng output, cần chủ động thiết kế cache invalidation bằng tín hiệu **không chứa bí mật** hoặc hạn chế cache ở bước phù hợp. Không truyền secret qua build argument chỉ để ép cache miss.

### 6.3. Docker login và cấu hình xác thực

**docker login** lưu credential qua credential helper hoặc Docker client configuration. Khi không có helper, dữ liệu auth trong **config.json** có thể chỉ ở dạng base64, không phải mã hóa bảo mật. Runner dùng chung không nên ghi thông tin đăng nhập của job vào cấu hình chung.

Mẫu dùng **DOCKER_CONFIG** tạm:

~~~bash
set -euo pipefail

registry="registry.example.com"
tmp_docker_config="$(mktemp -d)"
export DOCKER_CONFIG="$tmp_docker_config"

cleanup_login() {
  docker logout "$registry" >/dev/null 2>&1 || true
  if [[ -n "$tmp_docker_config" && -d "$tmp_docker_config" ]]; then
    rm -rf -- "$tmp_docker_config"
  fi
}
trap cleanup_login EXIT

printf '%s' "$CI_REGISTRY_PASSWORD" |
  docker login "$registry" \
    --username "$CI_REGISTRY_USER" \
    --password-stdin

# Build/push phù hợp với pipeline của bạn.
~~~

**--password-stdin** tránh đưa password trực tiếp vào dòng lệnh. Đoạn mã dùng Bash và một thư mục tạm do job tự tạo; **rm -rf** được giới hạn vào thư mục đó. Không thay thành xóa toàn bộ **~/.docker** vì có thể làm hỏng phiên đăng nhập của người khác. Nếu tổ chức cấu hình credential helper bên ngoài, phải hiểu nơi helper giữ credential và thu hồi theo cơ chế của nó.

**docker logout** xóa auth khỏi phía client hiện tại; nó không nhất thiết revoke token tại registry/IdP. Nếu credential thực sự lộ, cần rotate/revoke tại nguồn cấp quyền. Nên dùng token ngắn hạn và quyền đúng repository, tránh tài khoản admin chung.

### 6.4. Workspace, log và biến môi trường

Sau build cần kiểm tra checkout, **.env**, tệp cấu hình, log, artifact và runner cache:

- Dùng **.dockerignore** loại trừ tệp secret khỏi build context; cấu hình ignore phù hợp cho artifact upload của CI.
- Không ghi URL chứa token, nội dung environment, file auth hoặc command trace nhạy cảm vào build log.
- Dùng thư mục tạm/secret manager của runner. Giảm tối đa việc secret chạm ổ đĩa lưu lâu dài.
- **unset CI_API_TOKEN** có thể bỏ biến khỏi shell hiện tại nhưng không xóa bản sao đã có trong process khác, log, snapshot hay cache.
- Với runner tái sử dụng, dựa trên cơ chế isolation/cleanup của nền tảng CI; tránh xóa workspace không thuộc job.
- Xóa file thường không bảo đảm loại bỏ mọi bản sao trên SSD, filesystem copy-on-write hoặc backup. Khi đã lộ secret, thu hồi quyền vẫn là bước bắt buộc.

## 7. Khung cleanup trong CI/CD

Một pipeline bảo mật nên đi theo chuỗi:

~~~mermaid
flowchart LR
    A["Cấp quyền tối thiểu, builder riêng"] --> B["Build với SSH/secret mount"]
    B --> C["Kiểm thử, SBOM, scan, policy gate"]
    C --> D["Đẩy image hợp lệ vào registry"]
    D --> E["Finally: logout, đóng agent, xóa builder/tệp tạm"]
    E --> F["Bằng chứng cleanup và retention remote"]
~~~

Một khung Bash cho **runner Linux riêng của một job**:

~~~bash
#!/usr/bin/env bash
set -euo pipefail
set +x

registry="registry.example.com"
builder="ci-$CI_JOB_ID"
tmp_docker_config="$(mktemp -d)"
export DOCKER_CONFIG="$tmp_docker_config"
builder_created=0

cleanup() {
  if (( builder_created == 1 )); then
    docker buildx rm "$builder" >/dev/null 2>&1 || \
      echo "WARN: builder cleanup failed: $builder" >&2
  fi

  docker logout "$registry" >/dev/null 2>&1 || true

  if [[ -n "$tmp_docker_config" && -d "$tmp_docker_config" ]]; then
    rm -rf -- "$tmp_docker_config"
  fi
}
trap cleanup EXIT

# CI_JOB_ID phải duy nhất và không được chứa ký tự không hợp lệ.
docker buildx create --name "$builder" --driver docker-container
builder_created=1

printf '%s' "$CI_REGISTRY_PASSWORD" |
  docker login "$registry" \
    --username "$CI_REGISTRY_USER" \
    --password-stdin

# Build với secret từ CI, không đưa giá trị secret vào ARG/ENV Dockerfile.
docker buildx build \
  --builder "$builder" \
  --secret id=repo_token,env=CI_REPO_TOKEN \
  -t "$registry/team/app:$CI_COMMIT_SHA" \
  --push \
  .

# Với production, tổ chức thứ tự build -> scan/SBOM -> policy -> push;
# ví dụ ở đây chỉ minh họa credential, builder và cleanup.
~~~

**Giải thích:**

1. **builder_created** giúp cleanup chỉ xóa builder mà job đã tạo thành công. Với CI thực, xác minh tên builder duy nhất và có quyền quản lý daemon tương ứng.
2. **trap EXIT** chạy khi shell kết thúc thông thường, kể cả nhiều lỗi shell. Nó không bảo đảm chạy khi **SIGKILL**, máy/runner crash hoặc mất kết nối cưỡng bức; phải có runner ephemeral hay cơ chế quét tài nguyên mồ côi theo TTL.
3. Nếu **docker buildx rm** lỗi, ghi cảnh báo và đưa vào giám sát/thử lại có kiểm soát; không coi báo cáo cleanup là PASS khi builder còn tồn tại.
4. Mẫu giả sử chưa dùng SSH agent riêng. Nếu job tự khởi tạo agent, thêm bước đóng agent trong **cleanup**; không đụng agent dùng chung.
5. Image và remote cache đã push vẫn tồn tại theo retention registry. Tách quy trình GC registry khỏi cleanup local.
6. Khi cần scan trước push, có thể xuất artifact để scan từ builder/staging theo chiến lược CI; không lấy script minh họa trên làm toàn bộ pipeline production.

## 8. Lab thực hành: builder biệt lập, secret giả, dọn cache

**Mục đích:** Kiểm tra secret mount có phạm vi, image cuối không giữ secret mount, phép thử thiếu secret thất bại, và builder của lab được xóa. Không cần tài khoản Git hay registry thật.

**Yêu cầu:** Docker Engine và Buildx hoạt động, Bash, quyền tạo builder. Làm trong thư mục lab riêng có một file **Dockerfile**. Chọn tên builder chưa được dùng; ví dụ sau dùng **cleanup-lab-010**.

### 8.1. Dockerfile của lab

~~~dockerfile
# syntax=docker/dockerfile:1

FROM alpine:3.21 AS build
WORKDIR /work

# Chỉ kiểm tra secret mount tồn tại, không in hoặc ghi giá trị secret.
RUN --mount=type=secret,id=demo_token,required=true \
    sh -eu -c 'test -s /run/secrets/demo_token; mkdir -p /out; printf "%s\n" "artifact-ok" > /out/result.txt'

FROM alpine:3.21
COPY --from=build /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
~~~

### 8.2. Build bằng builder riêng và chuỗi không bí mật

~~~bash
docker buildx create \
  --name cleanup-lab-010 \
  --driver docker-container

docker buildx inspect --builder cleanup-lab-010 --bootstrap

# Không dùng credential thật cho bài thực hành.
export DEMO_TOKEN="LAB_NON_SECRET_MARKER_010"

docker buildx build \
  --builder cleanup-lab-010 \
  --secret id=demo_token,env=DEMO_TOKEN \
  --progress=plain \
  --load \
  -t cleanup-lab:local \
  .

docker run --rm cleanup-lab:local
~~~

**Kết quả mong đợi:** container in **artifact-ok**. Giá trị demo không được in bởi Dockerfile, không được COPY vào final image. **--load** tạo image local độc lập với cache trong builder.

### 8.3. Xác minh và thực hiện phép thử âm

~~~bash
docker image inspect cleanup-lab:local \
  --format '{{json .Config.Env}}'

docker image history --no-trunc cleanup-lab:local

# Image cuối dùng Alpine nên có /bin/sh để kiểm tra.
docker run --rm --entrypoint sh cleanup-lab:local \
  -eu -c \
  'test -s /app/result.txt; test ! -e /run/secrets/demo_token; test ! -e /root/.docker/config.json'

# Tắt cache và không chuyển secret: bước required=true phải FAIL.
docker buildx build \
  --builder cleanup-lab-010 \
  --no-cache \
  --progress=plain \
  --load \
  -t cleanup-lab:no-secret \
  .
~~~

Build không truyền **--secret** phải thất bại tại **RUN --mount=type=secret,id=demo_token,required=true**. Đây là kết quả kỳ vọng. Nếu thất bại trước đó do mạng hoặc base image, sửa điều kiện môi trường rồi đánh giá lại.

Không nhìn thấy marker ở **inspect/history** chỉ là dấu hiệu hỗ trợ, chưa chứng minh không có secret nào trong cache/log. Với image thật cần kết hợp review Dockerfile, scan filesystem của image, kiểm soát export cache và log CI.

### 8.4. Dọn đúng tài nguyên của lab

~~~bash
# Kiểm kê cache riêng của lab trước khi thu hồi.
docker buildx du --builder cleanup-lab-010

# Chỉ prune trên builder lab, sau khi các phép thử kết thúc.
docker buildx prune --builder cleanup-lab-010 --force

# Xóa builder của lab, không động tới builder của người khác.
docker buildx rm cleanup-lab-010

# --load đã tạo image trong Docker Engine: phải dọn riêng.
docker image rm cleanup-lab:local

# Xóa biến giả trong shell hiện hành.
unset DEMO_TOKEN
~~~

Nếu tên **cleanup-lab-010** đã tồn tại trước khi bắt đầu, không xóa builder đó. Chọn tên riêng mới và dùng nhất quán. Nếu cleanup thất bại, kiểm tra lỗi và tài nguyên còn lại trước khi gọi lab hoàn thành.

| Kiểm tra | Bằng chứng | Kỳ vọng |
| --- | --- | --- |
| Build có secret | Output **docker buildx build --secret** | Thành công |
| Build thiếu secret | Output **--no-cache** không truyền **--secret** | Thất bại tại RUN yêu cầu secret |
| Image cuối | **docker run ... test** | Không có **/run/secrets/demo_token** |
| Cache builder | **docker buildx du** trước prune | Xác định cache của builder lab |
| Thu hồi builder | **docker buildx ls** sau **rm** | Không còn tên builder lab |
| Image local | Kiểm tra Docker image store | Image **cleanup-lab:local** đã gỡ |
| Bí mật thật | Review Dockerfile/lệnh | Không được sử dụng trong lab |

## 9. Xác minh cleanup ngoài lab

**Builder và image store local:**

~~~bash
docker buildx ls
docker system df -v

# Chỉ chạy khi team-builder còn tồn tại.
docker buildx du --builder team-builder
~~~

Nếu đã xóa một builder tạm, xác nhận tên đó không còn trong **docker buildx ls**. Không gọi **docker buildx du** trên builder đã bị xóa và coi lỗi "builder not found" là báo cáo dung lượng.

**Agent và Docker config của job:** Kiểm tra agent riêng đã dừng, thư mục **DOCKER_CONFIG** tạm đã biến mất, file token tạm do job tạo không còn; không in nội dung file private key hoặc config auth vào log. Khi agent đã dừng, **ssh-add -l** có thể báo không kết nối được agent, nhưng đó không phải bằng chứng khóa trên Git server đã được revoke.

**Image cuối:** Review image manifest/config, filesystem, history và kết quả secret scan. Ví dụ chỉ có ý nghĩa khi image tồn tại trong local image store:

~~~bash
docker image history --no-trunc my-app:tested
docker image inspect my-app:tested
~~~

Đừng chỉ dựa vào **history**: secret được ghi thành file có thể không hiện ra trong metadata. Với image chỉ ở registry, cần dùng công cụ đọc image từ registry.

**Remote cache và registry:** Kiểm tra qua UI/API của backend về cache key/reference, artifact/tag/digest, quyền, lịch retention và trạng thái dọn bản sao. Không có một lệnh Docker local nào xác nhận thay cho tất cả hệ thống này.

**CI logs/artifacts:** Rà soát secret masking, giới hạn quyền xem, thời hạn lưu và pipeline record. Bằng chứng cleanup nên ghi job ID, builder ID, thao tác thành công/thất bại và owner xử lý phần còn lại, nhưng tuyệt đối không ghi giá trị secret.

## 10. Nếu đã lộ credential hoặc mã nguồn trong cache

Khi phát hiện private key, token, source nội bộ bị ghi vào layer/cache, xử lý theo quy trình ứng phó sự cố:

1. **Khoanh vùng:** Thu thập build ID, commit, builder, cache backend, image digest, registry, log và khoảng thời gian liên quan.
2. **Cắt quyền:** Thu hồi hoặc rotate credential tại hệ thống cấp phát; hạn chế quyền đọc artifact nghi ngờ. Không trì hoãn revoke chỉ để chờ prune.
3. **Xác định nguồn:** Tìm thao tác **COPY**, **ARG**, **ENV**, script in secret, URL token và **--cache-to** có khả năng xuất layer.
4. **Sửa thiết kế:** Chuyển sang SSH/secret mount, tách stage, bỏ log bí mật, giới hạn credential, ngăn script không tin cậy dùng agent.
5. **Tái build:** Dùng credential mới, pin dependency, quét lỗ hổng, kiểm tra SBOM và image mới trước triển khai.
6. **Thu hồi artifact cũ:** Dọn builder/cache local, registry image, remote cache, CI artifacts/log và replica/backups theo khả năng/quy trình của từng hệ thống. Xóa tag không chắc đã xóa ngay mọi blob.
7. **Lưu bằng chứng và phòng ngừa:** Ghi quyết định, nơi đã xử lý, credential đã revoke, kết quả kiểm tra và bổ sung policy để tránh tái diễn.

**Tình huống:** Một token registry được đưa qua **ARG** và image đã push. Xóa ARG rồi prune laptop không thu hồi token hoặc image ở registry. Phải revoke token, sửa Dockerfile, rebuild, thay artifact và xử lý registry/remote cache/log theo phạm vi sự cố.

## 11. Checklist runbook bảo mật sau build

### Trước khi build

- [ ] Builder có owner, tên duy nhất nếu thuộc job và chính sách retention nếu dùng chung.
- [ ] Token/SSH deploy key chỉ có quyền tối thiểu, thời hạn phù hợp.
- [ ] Bí mật được cấp qua secret manager/agent; không đưa vào **ARG/ENV**, Git, Docker context.
- [ ] File **known_hosts** được xác minh; **.dockerignore** loại trừ file nhạy cảm phù hợp.
- [ ] Cache local/remote có phân loại dữ liệu, quyền đọc, TTL và ngưỡng dung lượng.

### Trong khi build

- [ ] Secret/SSH mount chỉ mở trong **RUN** cần thiết; dùng **required=true** khi cần.
- [ ] Không in secret, biến môi trường nhạy cảm hoặc token trong URL lên log.
- [ ] Dependency được pin; hạn chế script không tin cậy khi agent đang mở.
- [ ] Multi-stage build chỉ đưa thành phần runtime thiết yếu vào image cuối.
- [ ] Đã đánh giá rủi ro export intermediate cache, đặc biệt với **mode=max**.

### Sau khi build

- [ ] Đã hoàn tất test, SBOM, scan/policy gate và ghi artifact digest để truy vết.
- [ ] Đã logout registry trong Docker config tạm, đóng agent riêng và dọn tệp credential tạm.
- [ ] Đã xóa builder riêng hoặc xác nhận cache thuộc chính sách GC của builder dùng chung.
- [ ] Đã quản lý image local, remote cache và registry theo retention từng nơi.
- [ ] Đã kiểm tra final image không chứa secret/SSH socket và không có log lộ token.
- [ ] Cleanup thất bại phát cảnh báo; có kế hoạch xử lý tài nguyên mồ côi sau crash.
- [ ] Nếu có lộ bí mật, đã kích hoạt rotate/revoke và điều tra tất cả bản sao.

## 12. Tự kiểm tra và bài tập mở rộng

**Câu 1.** Tại sao xóa builder local không bảo đảm một **--cache-to type=registry** đã được xóa?

*Gợi ý:* Hai backend lưu trữ độc lập, có ACL và retention riêng.

**Câu 2.** Tại sao không cần **RUN rm /run/secrets/token** khi dùng BuildKit secret mount, nhưng vẫn cần dọn credential sau build?

*Gợi ý:* Mount là tạm thời; nguồn credential phía runner và mọi bản sao do chương trình tạo có thể tồn tại lâu hơn.

**Câu 3.** Khi **docker logout** thành công nhưng token đã lọt vào log CI, việc gì còn thiếu?

*Gợi ý:* Logout chỉ xử lý phía client; token server có thể còn hiệu lực, cần revoke/rotate và xử lý log.

**Câu 4.** Vì sao **--cache-to ...,mode=max** nhạy cảm hơn trong project có dependency riêng tư?

*Gợi ý:* Cache có thể chứa intermediate layer khác với final image được tối giản.

**Bài tập tình huống:** Team có runner dùng chung, ổ đĩa thường đầy. Một thành viên đề xuất **docker system prune -a --volumes -f** sau mọi job. Hãy xây dựng runbook thay thế: cách kiểm kê builder/cache, xác định owner, chính sách GC theo tuổi/dung lượng, xử lý builder riêng của job, đăng nhập registry bằng **DOCKER_CONFIG** tạm và theo dõi remote cache. Chỉ ra chỉ số và bằng chứng xác nhận dọn dẹp thành công mà không ảnh hưởng build của nhóm khác.

## 13. Ghi nhớ

- Image, builder, cache local, remote cache, registry, runner và credential store là **những nơi lưu khác nhau**; cleanup phải diễn ra đúng từng nơi.
- Kiểm kê với **docker buildx ls/du**, prune trên builder có owner rõ ràng, xóa builder riêng và gỡ image local khi không còn cần.
- **SSH forwarding** và **secret mounts** hạn chế khóa/token đi vào layer, nhưng không ngăn script ghi secret ra log hay cache.
- Đóng agent, logout và dọn tệp tạm là thao tác vận hành; khi credential đã lộ, **thu hồi/rotate tại nguồn cấp quyền** là bắt buộc.
- Cleanup có trách nhiệm, retention và bằng chứng kiểm chứng góp phần bảo vệ toàn chu trình build, phân phối, scan, SBOM, registry và runtime container.
