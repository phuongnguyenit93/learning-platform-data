# Đóng gói công cụ sinh manifest và ghim phiên bản

Cùng một Git commit có thể sinh manifest khác nếu binary render, plugin config hoặc dependency thay đổi. Cài công cụ bằng một lệnh tải latest trong mỗi lần generate làm đầu vào triển khai khó kiểm soát, ngay cả khi source ứng dụng đã được review. Đóng gói và ghim phiên bản giúp xác định chính xác môi trường tạo desired state.

Trong module **DEVOPS_ARGO_CD**, Argo CD lấy nguồn cấu hình, render manifest rồi đối soát với Kubernetes. Công cụ render là một phần của chuỗi đó. Bài học xây dựng image công cụ có thể truy vết, thử render bằng artifact thực và đưa image digest vào cấu hình CMP theo quy trình nâng cấp có kiểm chứng.

Lab dùng Kustomize như một binary quen thuộc để học đóng gói; Argo CD đã có Kustomize native, nên bài không khẳng định mọi ứng dụng Kustomize cần CMP. Mọi image URL, version, checksum và digest placeholder phải được thay bằng artifact thật đã chọn. Không có lệnh build/push/rollout nào được thực hiện lên hệ thống thật chỉ vì tài liệu này được biên soạn.

## 1. Những định danh cần được giữ riêng

| Định danh | Nó xác định điều gì? | Giới hạn cần hiểu |
|---|---|---|
| Tool version | Phiên bản logic, ví dụ release Kustomize đã chọn | Hai binary tự build cùng version có thể khác nội dung |
| Binary SHA256 | Nội dung một file executable cụ thể | Không tự chứng minh nhà phát hành hoặc độ an toàn |
| Base image digest | Nội dung runtime/bước build được chọn | Cần đúng platform và nguồn tin cậy |
| Plugin contract version | Giao diện input/output của plugin | Không tự khóa version tool hoặc image |
| Toolchain source commit | Dockerfile/config/lock được review | Artifact ngoài repo cần được ràng buộc bằng digest |
| Final image digest | Artifact OCI được đưa vào môi trường chạy | Không thay kiểm chứng provenance, tương thích và behavior |
| Application source revision | Cấu hình ứng dụng cần render | Chưa đủ để dựng lại output nếu toolchain đổi |

Không dùng plugin name v1 làm bằng chứng image đã bất biến. Một plugin có cùng contract v1 vẫn có thể đổi tool từ release này sang release khác; phải xem cấu hình image digest và bản ghi phát hành thực.

Tag như cmp-tools:stable hoặc cmp-tools:1.2.0 giúp con người tìm kiếm nhưng có thể được cập nhật theo policy registry. Reference có digest xác định nội dung artifact được yêu cầu. Pin digest cũng không có nghĩa bỏ cập nhật bảo mật; nó làm cập nhật trở thành một thay đổi có thể xem xét.

## 2. Xác định phạm vi gói công cụ

```mermaid
flowchart LR
    S[Dockerfile, plugin config và lock trong Git] --> B[Build được quản lý]
    T[Binary và checksum từ nguồn đã chọn] --> B
    R[Base images theo digest] --> B
    B --> I[Image công cụ theo digest]
    I --> L[Render fixture và kiểm tra runtime]
    L --> C[Commit cấu hình CMP dùng digest]
    C --> A[Argo CD render ứng dụng]
```

Một gói công cụ nên có:

- Binary/tool và runtime thật cần dùng, với OS/architecture xác định.
- Plugin config hoặc wrapper có version/source rõ ràng.
- Metadata đủ nối source commit, binary checksum, base images, build run và final digest.
- Fixture và kết quả kiểm tra output/lỗi theo hợp đồng.
- Owner, phạm vi tương thích và đường nâng cấp/quay lui.

Gói không nên chứa Git token, kubeconfig, private key, dữ liệu giải mã hoặc manifest của một ứng dụng cụ thể nếu chúng không thuộc nhiệm vụ phân phối tool. Credential cần được cấp bằng cơ chế runtime đúng scope khi thật sự cần.

Các cách thêm tool vào Argo CD gồm custom image hoặc đưa binary qua volume/init container tùy kiến trúc. Với CMP sidecar, quản lý image riêng giúp gắn công cụ và config vào một artifact; nếu dùng init download vẫn phải pin, xác minh và kiểm tra lại cùng các đầu vào. Xem [Argo CD Custom Tooling](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

## 3. Khóa đầu vào trước khi build

Lab chỉ tạo image `linux/amd64`. Chuẩn bị release binary Linux amd64 từ nguồn Kustomize chính thức hoặc pipeline nội bộ được tin cậy. Chọn một release cụ thể đã được chấp nhận, không gọi script tự chọn latest ở runtime. Xem [Kustomize binary releases](https://kubectl.docs.kubernetes.io/installation/kustomize/binaries/).

Nếu tải archive, xác minh checksum/signature/provenance của archive theo policy trước khi giải nén. Checksum binary sau giải nén là một giá trị khác checksum archive. Không dùng checksum tar.gz để kiểm tra file executable rồi xử lý mismatch bằng cách bỏ kiểm tra.

Repo toolchain lab có cấu trúc:

```text
cmp-toolchain/
├── Dockerfile
├── .dockerignore
├── plugin.yaml
├── toolchain.lock.json
└── artifacts/linux_amd64/
    ├── kustomize
    └── SHA256SUMS
```

Binary có thể do CI chuẩn bị từ kho artifact đã quản lý, không bắt buộc commit executable vào Git. File lock/source được review phải ràng buộc đúng binary mà CI đưa vào context. Build workspace không được tự thay artifact sau khi đã xác minh.

`toolchain.lock.json` minh họa:

```json
{
  "schemaVersion": 1,
  "platform": "linux/amd64",
  "tool": {
    "name": "kustomize",
    "version": "<RELEASE_VERSION_DA_CHON>",
    "binarySha256": "<64_HEX_CUA_BINARY_LINUX_AMD64>"
  },
  "verifyImage": "busybox:<VERSION_DA_CHON>@sha256:<DIGEST_THUC>",
  "argocdImage": "quay.io/argoproj/argocd:<RELEASE_DA_CHON>@sha256:<DIGEST_THUC>",
  "pluginContract": "kustomize-packaged-v1"
}
```

Placeholder không phải lock hợp lệ để build. Chọn base Argo CD theo bản cài lab để giảm sai khác runtime khi thử; base này có nhiều công cụ hơn một image tối giản. Môi trường thật có thể tối giản runtime sau khi kiểm tra đủ binary/library/certificate cần thiết.

`verifyImage` cần có shell, sha256sum và chmod; phải chọn artifact/platform hỗ trợ các lệnh đó. Cả verify image và runtime image đều được chốt bằng digest đã xác minh, không chỉ tag.

Một checksum và binary lấy từ cùng một nguồn chưa được tin cậy chỉ kiểm tra tính khớp giữa hai file đó. Kiểm chứng nguồn, chữ ký hoặc build identity là lớp riêng; đừng gọi SHA256 match là bằng chứng đầy đủ tool đến từ publisher mong muốn.

## 4. Đóng plugin config cùng image

`plugin.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: kustomize-packaged
spec:
  version: v1
  discover:
    fileName: kustomization.yaml
  generate:
    command:
      - /usr/local/bin/kustomize-locked
    args:
      - build
      - .
  preserveFileMode: false
  provideGitCreds: false
```

Tên binary riêng kustomize-locked và path tuyệt đối giúp tránh chạy nhầm Kustomize có sẵn trong base image qua PATH. Đừng chỉ copy binary mới vào một thư mục rồi gọi kustomize chung mà không xác nhận executable thực.

File này là cấu hình CMP bên trong container, không phải CR để kubectl apply trực tiếp. Plugin contract kustomize-packaged-v1 sẽ được Application lựa chọn; version contract và release tool được quản lý riêng. Xem [Argo CD CMP configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Lab không cần Git credential sharing hoặc giữ executable mode của file repo. Nếu tool thật có nhu cầu khác, đánh giá lại quyền, wrapper và dữ liệu được sinh thay vì bật các khả năng đó mặc định cho mọi source.

Nếu plugin config nằm trong ConfigMap mutable bên ngoài image, image digest không khóa được nội dung config ấy. Khi chọn cách đó cần gắn riêng config revision/hash và quy trình rollout. Lab bake config vào image để một artifact mang cả tool và hợp đồng generate đang thử.

## 5. Dockerfile kiểm tra artifact và dùng base đã chốt

`Dockerfile`:

```dockerfile
ARG VERIFY_IMAGE
ARG ARGOCD_IMAGE

FROM ${VERIFY_IMAGE} AS verify
WORKDIR /checked
COPY artifacts/linux_amd64/kustomize /checked/kustomize
COPY artifacts/linux_amd64/SHA256SUMS /checked/SHA256SUMS
RUN sha256sum -c /checked/SHA256SUMS && chmod 0555 /checked/kustomize

FROM ${ARGOCD_IMAGE}
USER root
COPY --from=verify --chown=999:999 --chmod=0555 \
  /checked/kustomize /usr/local/bin/kustomize-locked
COPY --chown=999:999 --chmod=0444 \
  plugin.yaml /home/argocd/cmp-server/config/plugin.yaml
COPY --chown=999:999 --chmod=0444 \
  toolchain.lock.json /opt/toolchain/toolchain.lock.json
USER 999
ENTRYPOINT ["/var/run/argocd/argocd-cmp-server"]
```

Không có default image latest cho hai ARG bắt buộc. Builder cần hỗ trợ COPY --chmod của Dockerfile; xác nhận Buildx/BuildKit phù hợp trước thực hành. Bước verify kiểm tra file checksum đã chuẩn bị, còn runtime không tự tải binary khi generate.

Build tạm dùng root để đặt file/ownership, rồi runtime dùng UID 999 theo cấu hình CMP lab. File executable/config được đặt permission phù hợp; vẫn cần securityContext và mount writable đúng nhu cầu khi chạy trong Pod.

Entrypoint ở /var/run/argocd được cung cấp qua cơ chế cài CMP của Argo CD trong Pod. Image local chưa có volume đó không chạy entrypoint mặc định như một container độc lập; các phép thử tool local ở sau dùng --entrypoint rõ ràng.

Lab dùng base Argo CD cùng release, nhưng việc nâng Argo CD vẫn phải kiểm tra lại compatibility của CMP binary, plugin protocol, path và image runtime. Không trộn một base/tag tự cập nhật với repo-server release đã cố định rồi coi digest tool là đủ.

Docker khuyến nghị pin base digest khi cần kiểm soát nội dung và dùng multi-stage để phân tách bước chuẩn bị với runtime. Xem [Docker build best practices](https://docs.docker.com/build/building/best-practices/). Pinning xác định đầu vào, không tự bảo đảm build byte-for-byte tái lập trên mọi builder.

`.dockerignore` theo danh sách file cần cho build:

```text
*
!Dockerfile
!plugin.yaml
!toolchain.lock.json
!artifacts/
!artifacts/linux_amd64/
!artifacts/linux_amd64/kustomize
!artifacts/linux_amd64/SHA256SUMS
```

Kiểm tra context thực không mang credential, output giải mã hoặc thư mục debug. Không dùng COPY . . chỉ để giảm số dòng Dockerfile nếu chưa xác định toàn bộ dữ liệu trong context.

## 6. Chuẩn bị checksum và kiểm tra lock trong CI lab

Runner Linux lab có Git, jq, Docker Buildx và quyền push một repository image thử nghiệm. CI checkout source toolchain đã được chọn, lấy đúng binary đã kiểm chứng rồi đặt vào artifacts/linux_amd64/kustomize.

Từ root build context:

```bash
set -euo pipefail

PLATFORM=$(jq -er '.platform' toolchain.lock.json)
test "$PLATFORM" = linux/amd64
TOOL_VERSION=$(jq -er '.tool.version' toolchain.lock.json)
BINARY_SHA=$(jq -er '.tool.binarySha256' toolchain.lock.json)
VERIFY_IMAGE=$(jq -er '.verifyImage' toolchain.lock.json)
ARGOCD_IMAGE=$(jq -er '.argocdImage' toolchain.lock.json)
[[ "$BINARY_SHA" =~ ^[0-9a-f]{64}$ ]]
[[ "$VERIFY_IMAGE" =~ @sha256:[0-9a-f]{64}$ ]]
[[ "$ARGOCD_IMAGE" =~ @sha256:[0-9a-f]{64}$ ]]

printf '%s  kustomize\n' "$BINARY_SHA" \
  > artifacts/linux_amd64/SHA256SUMS
```

Định dạng trong SHA256SUMS tham chiếu file kustomize tại WORKDIR /checked của verify stage. File được tạo từ checksum trong lock, không tính hash binary bất kỳ rồi tự gọi giá trị mới là expected checksum.

Regex chỉ kiểm tra hình dạng, không xác minh nội dung publisher hoặc policy version. Thực hiện bước nhận diện/xác minh artifact trước đó; reject placeholder, release không được hỗ trợ hoặc artifact sai architecture theo quy trình CI.

Nếu Kustomize tải từ archive chính thức, lưu được liên kết release/archive checksum và binary checksum để điều tra. Nếu tự build từ source, giữ commit source, dependency lock, builder image/toolchain và bằng chứng build tương ứng.

Không truyền credential qua Docker ARG hoặc bake vào layer. Push/pull quyền registry và credential tải artifact thuộc cơ chế CI/secret mount thích hợp; build metadata/provenance có thể lưu thông tin đầu vào không nên chứa bí mật.

## 7. Build candidate, lấy digest và giữ hồ sơ phát hành

Build một candidate vào registry lab, sau đó kiểm thử chính artifact theo digest. Push candidate không đồng nghĩa được phép dùng production. Các biến CI phải đến từ cấu hình đáng tin và không chứa token trong URL.

```bash
: "${IMAGE_REPOSITORY:?required}"
: "${CI_RUN_ID:?required}"
[[ "$CI_RUN_ID" =~ ^[A-Za-z0-9_.-]+$ ]]

SOURCE_REVISION=$(git rev-parse HEAD)
CANDIDATE_TAG="${IMAGE_REPOSITORY}:candidate-${CI_RUN_ID}"

docker buildx build \
  --platform "$PLATFORM" \
  --build-arg "VERIFY_IMAGE=$VERIFY_IMAGE" \
  --build-arg "ARGOCD_IMAGE=$ARGOCD_IMAGE" \
  --label "org.opencontainers.image.revision=$SOURCE_REVISION" \
  --label "org.opencontainers.image.version=$TOOL_VERSION" \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --tag "$CANDIDATE_TAG" \
  --push .

IMAGE_DIGEST=$(jq -er '."containerimage.digest"' build-metadata.json)
[[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
TOOLCHAIN_IMAGE="${IMAGE_REPOSITORY}@${IMAGE_DIGEST}"
printf '%s\n' "$TOOLCHAIN_IMAGE"
```

Dùng containerimage.digest, không nhầm containerimage.config.digest trong metadata Buildx. Final reference có thể là index chứa platform manifest/attestations; giữ đúng loại digest được phát hành. Xem [Buildx metadata output](https://docs.docker.com/reference/cli/docker/buildx/build/#metadata-file).

SBOM/provenance hỗ trợ ghi nhận thành phần và nguồn build; tạo attestation chưa tương đương xác minh identity/chữ ký theo policy. Giữ và kiểm chứng theo miền tin cậy của tổ chức trước chấp nhận artifact. Xem [Docker build attestations](https://docs.docker.com/build/metadata/attestations/).

Hồ sơ sau build cần nối source commit, lock, binary SHA, base images, platform, run ID, final image digest và kết quả test. Không yêu cầu file bên trong image chứa digest của chính image đó; final digest chỉ được nối vào hồ sơ bên ngoài sau khi artifact đã tạo.

Không rebuild lại ở từng môi trường rồi coi kết quả là cùng candidate. Promote reference theo digest đã được kiểm chứng; nếu rebuild tạo digest khác, đó là artifact cần được đánh giá theo quy trình tương ứng.

## 8. Kiểm thử chính image theo digest bằng fixture local

Chạy các bước này trên runner hỗ trợ Linux amd64 hoặc môi trường emulation đã được xác định. Không bỏ --platform rồi hiểu một lần chạy thành công trên laptop là đủ cho node production khác architecture.

Xác nhận tool trong candidate có thể thực thi dưới UID/runtime hạn chế:

```bash
docker run --rm --platform linux/amd64 \
  --network none --read-only --user 999:999 \
  --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  --entrypoint /usr/local/bin/kustomize-locked \
  "$TOOLCHAIN_IMAGE" version
```

Đối chiếu output version với release đã chọn và giữ output đó trong hồ sơ CI phù hợp. Format version có thể khác giữa các release/cách build; parser kiểm tra cần theo hợp đồng tool đã chọn, không đoán một field chung cho mọi binary.

Tạo fixture không chứa secret tại fixtures/basic. File deployment.yaml:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: toolchain-probe
spec:
  replicas: 1
  selector:
    matchLabels:
      app: toolchain-probe
  template:
    metadata:
      labels:
        app: toolchain-probe
    spec:
      containers:
        - name: probe
          image: busybox:1.37.0
          command:
            - sleep
            - "3600"
          envFrom:
            - configMapRef:
                name: toolchain-fixture
```

`fixtures/basic/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
configMapGenerator:
  - name: toolchain-fixture
    literals:
      - MODE=lab
generatorOptions:
  disableNameSuffixHash: true
```

Đây chỉ là input render, chưa yêu cầu chạy workload. Files/directories trên host cần quyền read/traverse cho UID 999 trong container. Không chữa lỗi permission bằng cách chạy test dưới root rồi bỏ kiểm tra runtime non-root.

Từ root repo toolchain, với fixtures/basic có thể bind mount đọc được:

```bash
render_basic_fixture() {
  docker run --rm --platform linux/amd64 \
    --network none --read-only --user 999:999 \
    --cap-drop ALL --security-opt no-new-privileges \
    --tmpfs /tmp:rw,nosuid,nodev,size=64m \
    --mount "type=bind,src=$PWD/fixtures/basic,dst=/work,readonly" \
    --entrypoint /usr/local/bin/kustomize-locked \
    "$TOOLCHAIN_IMAGE" build /work
}

render_basic_fixture > fixture-first.yaml
render_basic_fixture > fixture-second.yaml
cmp fixture-first.yaml fixture-second.yaml
```

Kỳ vọng có Deployment toolchain-probe và ConfigMap toolchain-fixture với reference khớp; hai lần render giống nhau trong fixture này. Kiểm tra object/field theo hợp đồng, không chỉ exit code. So byte output hữu ích cho fixture xác định, còn so hai phiên bản renderer có thể cần chuẩn hóa cấu trúc để phân biệt formatting với thay đổi dữ liệu.

Test lỗi trên fixture riêng có resource file không tồn tại. Renderer phải trả nonzero; không bọc bằng lệnh làm mất exit code hoặc đưa stream rỗng thành thành công. Giữ log chẩn đoán không chứa secret và kiểm tra không phát partial desired set như kết quả hợp lệ.

Chạy được khi --network none chứng minh fixture local này không cần network, không chứng minh mọi app dùng tool đều không có remote dependency. Bổ sung fixture đại diện cho plugin flags, transformers, generator, remote/vendored input mà môi trường thật sử dụng.

## 9. Đưa digest vào cấu hình sidecar và giữ config hiệu lực

Sau khi candidate vượt kiểm tra cần thiết, tạo thay đổi cấu hình Argo CD lab dùng đúng TOOLCHAIN_IMAGE. Ví dụ patch Deployment dưới đây phải ghép với base cài Argo CD đúng release, không apply như bản cài độc lập:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: argocd-repo-server
  namespace: argocd
spec:
  template:
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: amd64
      containers:
        - name: kustomize-packaged
          image: registry.example.com/platform/cmp-kustomize@sha256:<FINAL_IMAGE_DIGEST_THUC>
          command:
            - /var/run/argocd/argocd-cmp-server
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: var-files
              mountPath: /var/run/argocd
              readOnly: true
            - name: plugins
              mountPath: /home/argocd/cmp-server/plugins
            - name: packaged-cmp-tmp
              mountPath: /tmp
      volumes:
        - name: packaged-cmp-tmp
          emptyDir:
            sizeLimit: 256Mi
```

Thay digest thực, giữ các container/env/volumes/init cần thiết của base. var-files/plugins và bước cung cấp argocd-cmp-server phải đã tồn tại đúng cách. Node selector áp dụng cho toàn repo-server Pod, nên lab cần node phù hợp và các selector/affinity khác không xung đột.

Plugin config đã bake ở /home/argocd/cmp-server/config/plugin.yaml trong image. Không mount một ConfigMap khác chồng lên file đó mà vẫn báo cấu hình đã được pin cùng image. Một volume/tool chồng lên kustomize-locked cũng phá giả định artifact đang chạy giống image đã thử.

Tmp sidecar phải tách với tmp repo-server. Xác nhận socket/tmp writable với UID 999, phần còn lại read-only theo nhu cầu. Mẫu limit là điểm bắt đầu lab, cần đo đạc theo tải thực trước khi dùng rộng.

Render toàn bộ bộ cài sau patch và xem diff, không để thao tác merge làm mất container/volume khác. Rollout repo-server là thay đổi control plane có thể ảnh hưởng render của các app dùng instance đó; áp dụng phạm vi lab trước.

Application dùng plugin sẽ tham chiếu tên contract, ví dụ:

```yaml
source:
  repoURL: https://git.example.com/platform/workload-config.git
  targetRevision: main
  path: apps/toolchain-probe
  plugin:
    name: kustomize-packaged-v1
```

Đây chỉ là source fragment, không phải Application đầy đủ. Plugin name không chứa final image digest: digest nằm trong cấu hình workload chạy CMP. Cần giữ liên kết giữa source Application, plugin contract và image/config thực của sidecar.

## 10. Xác nhận artifact thực đang chạy và đường command được dùng

Đọc Pod/container sau rollout, không chỉ image trong file Git:

```bash
kubectl --context management -n argocd get pods \
  -l app.kubernetes.io/name=argocd-repo-server \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}{end}'
```

Thay context/selector theo bản cài lab. Chọn đúng Pod mới và kiểm tra status/rollout; trong lúc rollout có thể có Pod cũ/mới chạy các image khác nhau.

Đọc version của binary cụ thể trong sidecar đã chọn:

```bash
kubectl --context management -n argocd exec pod/REPO_SERVER_POD \
  -c kustomize-packaged -- /usr/local/bin/kustomize-locked version
```

Không chạy lệnh kustomize chung rồi mặc định nó là file được generate gọi. Kiểm tra plugin config/command và các volumeMount hiệu lực để không bị shadow bởi PATH hoặc file mount.

Giữ cả requested image reference, Pod UID/container name và runtime imageID trong hồ sơ quan sát khi cần. Với OCI index/multi-platform, runtime có thể báo digest ở lớp manifest/config khác; không so chuỗi khác lớp rồi kết luận artifact bị đổi mà chưa resolve platform tương ứng.

Khi tool local đúng nhưng plugin render khác, đối chiếu source revision/path, flags, plugin config, input env/parameter, dependency và Argo CD build environment. Image đúng là một bằng chứng quan trọng, chưa phải toàn bộ hợp đồng render.

Các lệnh chẩn đoán nên trả version/path/status cần thiết, không dump env, Secret, kubeconfig hoặc generated manifests có dữ liệu nhạy cảm. Binary/version có thể công khai theo policy nhưng credential trong môi trường runtime không phải metadata toolchain.

## 11. Ghim tool chưa khóa hết input tạo manifests

| Đầu vào ngoài binary | Điều cần cố định/kiểm soát |
|---|---|
| Plugin config/wrapper | Bake trong image hoặc gắn config revision/hash và rollout |
| Chart/dependency | Version/lock/artifact và khả năng truy xuất theo policy |
| Kustomize remote base | Ref bất biến hoặc vendor vào source được quản lý |
| Tool plugin bổ sung | Version/digest, vị trí tải và quyền thực thi |
| API version/capabilities | Môi trường render/cluster metadata có ảnh hưởng output |
| Environment/parameters | Giá trị hiệu lực và nguồn quản lý |
| Secret/provider lookup | Version/quyền và ranh giới plaintext, nếu kiến trúc dùng |
| Thời gian/random data | Tránh đưa biến động không cần thiết vào desired state |

Đừng pin Kustomize rồi để remote base trỏ main và coi cùng Git SHA ứng dụng luôn tái hiện output. Vendor input hoặc pin ref theo yêu cầu, và kiểm tra các file/đường dẫn thực được đưa tới CMP.

Với Helm, file lock hỗ trợ quản lý dependency theo công cụ nhưng không thay mọi lớp kiểm chứng artifact/publisher. Kiểm tra policy registry, archive/chart được dùng và dữ liệu values cùng tool version. Nếu chart source hoặc tooling có thêm plugin, chúng cũng thuộc toolchain.

Một build có đầu vào được pin giúp điều tra, còn khả năng build tái lập cần được đo/kiểm tra riêng. Cache builder, metadata thời gian, provenance hoặc cách đóng gói có thể làm hai image rebuild khác digest dù tool logical version giống.

Do đó promote image đã chọn thường đơn giản hơn việc rebuild ở từng môi trường rồi đòi cùng digest. Nếu tổ chức yêu cầu reproducible build, giữ bằng chứng so sánh và mô tả sai khác đã được chấp nhận, không suy ra từ Dockerfile có digest.

## 12. Architecture và nền tảng là một phần của version

Lab chỉ đóng một binary Linux amd64. Không thêm --platform linux/arm64 vào build của Dockerfile này rồi kỳ vọng file artifacts/linux_amd64/kustomize biến thành binary arm64.

Image metadata có platform không tự chuyển instruction set của executable đã COPY. Build hoặc lấy đúng binary cho từng target, xác minh checksum tương ứng và thử chạy/render trên từng platform cần hỗ trợ.

Khi mở rộng multi-platform:

1. Có artifact/checksum riêng cho linux/amd64, linux/arm64 hoặc target được dùng.
2. Dockerfile/pipeline chọn artifact theo target có kiểm tra, không fallback lặng sang amd64.
3. Base/runtime và CMP binary đều hỗ trợ platform tương ứng.
4. Fixture được chạy trên platform thực hoặc emulation đã đánh giá, với kết quả được ghi nhận.
5. OCI index được phát hành cùng manifest/digest từng platform để điều tra.

Xem [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/). Digest index và digest platform manifest là các định danh liên quan nhưng khác nhau; ghi đúng reference được triển khai và platform được chạy.

Nếu chọn single-platform image cho repo-server/CMP Pod, cluster cần lịch đặt Pod đúng platform như lab. Nếu node pool thay architecture, đó là thay đổi tương thích cần kiểm tra lại, không chỉ đổi một label scheduling để Pod được chạy.

## 13. Nâng cấp, promote và quay lui gói công cụ

Một lần nâng tool nên tạo một candidate digest mới, giữ digest cũ còn truy xuất được và so output bằng source/fixture đã chọn. Không mutate tag stable rồi chờ Pod tự kéo lại mà thiếu quyết định version.

Một luồng phù hợp:

- Chọn release/base/security update theo policy và cập nhật lock/source trong PR toolchain.
- Xác minh input, build candidate và thu final digest thực.
- Chạy fixture hợp lệ/lỗi, test non-root/read-only và kiểm tra artifact theo yêu cầu.
- So render một tập app đại diện giữa digest cũ/mới; phân loại thay đổi định dạng và dữ liệu.
- Tạo thay đổi cấu hình Argo CD dùng digest mới, ghi phạm vi app chịu ảnh hưởng và mốc quay lui.
- Rollout lab/phạm vi nhỏ, quan sát render/diff và xử lý lỗi trước mở rộng.

Nếu mọi app cùng dùng contract kustomize-packaged-v1 trên một instance, đổi image của sidecar đó có thể ảnh hưởng tất cả các app ấy. Giới hạn thử nghiệm bằng instance lab hoặc contract/plugin mới có tên rõ khi cần chạy song song; không đăng ký hai plugin cùng tên để mong app tự chọn image đúng.

Plugin contract version chỉ cần đổi theo hợp đồng tương thích đã định nghĩa, không phải mọi security rebuild đều phải đặt v2. Dù giữ v1, final image digest và kết quả kiểm chứng vẫn phải được cập nhật trong hồ sơ phát hành.

Quay lui tool image/config là một thay đổi ở môi trường render, khác với revert source ứng dụng hoặc rollback workload. Render bằng tool cũ chưa tự làm live resources quay về nếu chưa có sync/quy trình tương ứng.

Giữ registry retention và khóa truy xuất cho artifact cũ theo khoảng phục hồi cần thiết. Nếu digest cũ bị dọn hoặc không còn dùng được theo policy, kế hoạch quay lui phải được điều chỉnh có chủ đích, không ghi một reference không pull được vào cấu hình.

## 14. Chẩn đoán sai version và lỗi đóng gói

| Triệu chứng | Kiểm tra trước | Hướng sửa |
|---|---|---|
| Tool version không như lock | Path generate, PATH, file mount chồng, candidate digest | Dùng đúng binary tuyệt đối và artifact đã thử |
| Checksum fail khi build | Binary/archive/platform và expected checksum | Sửa đúng input, không tắt verify |
| Exec format error | Architecture binary, image và node | Đóng đúng artifact/target platform |
| Container local báo thiếu CMP entrypoint | Có đang dùng entrypoint cần volume từ Argo CD không? | Override entrypoint để test tool; kiểm tra cài CMP trong Pod |
| Permission denied | UID, executable mode, mount owner, rootfs/tmp | Cấp đúng quyền/path, không chuyển root mù quáng |
| Tool trong image đúng nhưng render vẫn khác | Plugin config, env/flags, source/dependency | Đối chiếu toàn bộ input hiệu lực |
| Git đã đổi digest nhưng Pod còn cũ | Rollout status, controller quản lý, imagePull lỗi | Xác nhận Pod mới chạy đúng artifact |
| Gỡ ConfigMap không đổi behavior | Config bake hay mount, plugin process/config đã nhận chưa | Kiểm tra file hiệu lực và rollout theo bản cài |
| Candidate pass nhưng app thật fail | Fixture thiếu feature/dependency của app | Bổ sung case đại diện và đánh giá tương thích |
| Rollback không hoạt động | Artifact retention, schema/tool tương thích, config cũ | Khôi phục đúng bộ input, không chỉ tên tag |

Không dùng restart liên tục để thay bước xác định version/digest/file đang chạy. Một Pod restart với cùng image/config lỗi vẫn có thể cho đúng lỗi cũ; cache render cũng cần được phân biệt với tool runtime khi điều tra.

Khi lỗi dependency download, xem lại lý do runtime cần download và policy network/credential. Không cấp Internet hoặc Git admin rộng để bù cho một artifact/dependency chưa được pin.

Thành công kỹ thuật của build không đồng nghĩa output đúng nghiệp vụ. Một binary có version/sha đúng vẫn có thể có thay đổi hành vi; fixture và so manifests giữa release là phần cần thiết trước promote.

## 15. Tiêu chí hoàn tất và hồ sơ truy vết

Một gói công cụ được kiểm soát cần có bằng chứng:

- Source Dockerfile/plugin/lock đã được chọn và liên kết với build run.
- Binary đúng version/platform, checksum được xác minh và nguồn artifact được đánh giá.
- Base images theo digest; final image digest lấy từ artifact đã publish, không đoán từ tag.
- Tool/config hiệu lực không bị PATH hoặc volume mount thay ngoài ý muốn.
- Fixture và trường hợp lỗi được chạy bằng chính image theo digest trong runtime hạn chế phù hợp.
- Cấu hình sidecar dùng digest đã chấp nhận, có quan sát Pod/tool version sau rollout.
- Input dependency/parameters quan trọng được kiểm soát, có owner và đường nâng cấp/quay lui.

Lab hoàn tất khi tạo được candidate image từ artifact đã chuẩn bị, ghi digest, chạy fixture bằng reference bất biến và giải thích được sự khác nhau giữa tool version, binary checksum, plugin contract và image digest. Nếu chưa có cluster lab, kết quả container test chưa được báo thành đã triển khai CMP thành công.

Khi nối với Argo CD, cần thêm bằng chứng cấu hình sidecar/Application đúng contract, render/diff đúng và rollout không gây ảnh hưởng ngoài phạm vi đã chọn. Không dùng file lock tồn tại hoặc tag có dạng version làm đại diện cho các bước kiểm tra đó.

Đóng gói tốt giữ được cả nội dung công cụ lẫn cách nó được thực thi. Ghim phiên bản làm thay đổi toolchain rõ ràng, còn khả năng vận hành đến từ kiểm chứng artifact thực, input đầy đủ và quy trình promote/khôi phục có bằng chứng.