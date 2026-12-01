# Liên kết commit mã nguồn, image digest và commit cấu hình

Khi có sự cố, biết tên tag hoặc thời điểm deploy thường chưa đủ để trả lời ứng dụng đang chạy được build từ đâu. Cần nối được commit mã nguồn, image digest đã xuất bản và commit cấu hình mà Argo CD thực sự đồng bộ. Sau đó mới đối chiếu với workload đang chạy trên cluster.

Trong module **DEVOPS_ARGO_CD**, Git là nguồn desired state và Argo CD đối soát với Kubernetes. Commit source tạo artifact; commit GitOps chọn artifact cùng cấu hình môi trường; sync operation áp dụng desired state. Ba định danh này có liên hệ nhưng không phải cùng một giá trị và không được dùng thay cho nhau.

Bài học thiết kế hồ sơ truy vết và một lab nhỏ dùng image HTTP, Helm chart và annotation trên workload. Tên repo, registry, URL, ID và placeholder là minh họa; cần thay bằng dữ liệu thật trước khi thực hành. Không đưa credential vào metadata hoặc hồ sơ release.

## 1. Ba định danh trả lời ba câu hỏi khác nhau

| Định danh | Câu hỏi | Ví dụ thông tin đi kèm |
|---|---|---|
| Source commit | Mã nguồn nào được dùng để build? | Repo URL, full SHA, workflow/run ID |
| Image digest | Nội dung artifact nào được chọn? | Image repository, manifest/index digest, platform |
| Config commit | Desired state môi trường nào được áp dụng? | Repo GitOps, SHA, source path, PR/approval |

Một source SHA ngắn giúp hiển thị nhưng full SHA và repo URL phù hợp hơn để đối chiếu lâu dài. Một digest không kèm registry/repository cũng có thể thiếu ngữ cảnh để truy xuất artifact trong môi trường đang dùng.

Không coi tag `git-abc123` là bằng chứng image thật sự được build từ abc123. Tag do người hoặc công cụ gán và có thể bị cập nhật theo policy registry. Digest xác định nội dung artifact, nhưng bản thân digest cũng không nói source nào tạo ra nó nếu thiếu bằng chứng build.

Commit GitOps có thể chỉ đổi replica, endpoint hoặc annotation và giữ nguyên image digest. Ngược lại, cùng image có thể được dùng ở nhiều commit cấu hình và nhiều môi trường. Cần lưu quan hệ đầy đủ thay vì cố tìm một SHA “đại diện cho tất cả”.

## 2. Mô hình quan hệ có thể là một-nhiều

```mermaid
flowchart LR
    S[Source commit S] --> B1[Build run 1]
    S --> B2[Build run 2]
    B1 --> D1[Image digest D1]
    B2 --> D2[Image digest D2]
    D1 --> C1[Config commit dev]
    D1 --> C2[Config commit staging]
    D1 --> C3[Config commit prod]
    C3 --> O[Argo CD operation]
    O --> P[Pod và image runtime thực tế]
```

Build lại cùng source có thể cho digest khác do base image, dependency, build tool hoặc input sinh thêm. Nếu quy trình yêu cầu build tái lập, phải kiểm chứng điều đó; source SHA giống nhau chưa tự chứng minh hai artifact giống nhau.

Promote cùng artifact qua nhiều môi trường nghĩa là giữ digest đã chọn, còn config commit có thể khác vì cấu hình môi trường khác. Không build lại riêng cho production rồi xem đó là artifact staging chỉ vì source SHA giống.

Một Application có thể dùng nhiều source. Khi đó hồ sơ cấu hình phải có từng source/revision/path hoặc chart version liên quan, không ép mọi thứ vào một config SHA không tồn tại. Lab cuối bài cố ý dùng một source Git cho chart và values để dễ quan sát resolved revision.

## 3. Hồ sơ build và hồ sơ triển khai có thời điểm khác nhau

Hồ sơ build có thể được tạo ngay khi image được xuất bản:

```yaml
schemaVersion: 1
source:
  repository: https://git.example.com/commerce/trace-probe.git
  revision: '<FULL_SOURCE_SHA>'
build:
  runId: build-0042
  runUrl: https://ci.example.com/runs/0042
artifact:
  repository: registry.example.com/commerce/trace-probe
  digest: '<SHA256_DIGEST_THUC>'
  platform: linux/amd64
```

Hồ sơ triển khai bổ sung dữ liệu chỉ biết sau promotion/merge:

```yaml
releaseId: rel-trace-probe-0042
artifactReference: registry.example.com/commerce/trace-probe@sha256:<DIGEST_THUC>
configuration:
  repository: https://git.example.com/platform/trace-config.git
  revision: '<CONFIG_SHA_SAU_MERGE>'
  path: chart
  pullRequest: https://git.example.com/platform/trace-config/pulls/42
target:
  argocdInstance: management-primary
  application: trace-probe-dev
  clusterId: c001
  namespace: trace-lab
```

Hai YAML trên là schema hồ sơ minh họa, không phải Kubernetes resource. Không apply trực tiếp và không coi placeholder là dữ liệu hợp lệ.

Build job chưa biết chắc commit merge cuối của repo GitOps, nên không cần đoán config SHA khi tạo image. Một job/observer sau merge có thể nối config SHA thực với hồ sơ build đã có. Nơi lưu có thể là hệ thống release/CI hoặc kho artifact được quản lý, miễn có identity, retention và khả năng truy vấn phù hợp.

Không dùng một field do tác giả tự sửa để thay bằng chứng review hoặc provenance. Hồ sơ nên tham chiếu PR, kết quả test và hệ thống phát hành dữ liệu để người kiểm tra xác định mức tin cậy.

## 4. Đưa thông tin source vào image một cách nhất quán

OCI định nghĩa các key như `org.opencontainers.image.source` cho URL source và `org.opencontainers.image.revision` cho revision của phần mềm đóng gói. Có thể dùng những key này trong metadata image theo công cụ build đang dùng. Xem [OCI annotation keys](https://github.com/opencontainers/image-spec/blob/main/annotations.md).

Dockerfile lab dùng image config labels để lưu thông tin tương ứng:

```dockerfile
FROM busybox:1.37.0
ARG SOURCE_REPOSITORY
ARG SOURCE_REVISION
LABEL org.opencontainers.image.source=$SOURCE_REPOSITORY
LABEL org.opencontainers.image.revision=$SOURCE_REVISION
RUN mkdir -p /www && printf '%s\n' "$SOURCE_REVISION" > /www/source-revision.txt
COPY index.html /www/index.html
USER 10001:10001
EXPOSE 8080
CMD ["httpd", "-f", "-p", "8080", "-h", "/www"]
```

`index.html` chứa chuỗi `trace-probe`. Base version trong lab là ví dụ; môi trường thật nên chọn/pin base phù hợp chính sách. Thông tin source được ghi vào image và endpoint đọc nội bộ để hỗ trợ đối chiếu, không chứa secret.

Phân biệt image config labels với annotation của image manifest/index hoặc descriptor. Chúng có thể dùng key cùng quy ước nhưng nằm ở lớp dữ liệu khác; cần dùng công cụ đọc đúng lớp. Không thấy một label trong output manifest thô chưa đủ kết luận image không có metadata tương ứng trong config.

Label revision là lời khai do pipeline/build đặt. Nếu người build có thể ghi source SHA bất kỳ, label đó không tự chứng minh tính đúng đắn. Nó giúp truy vấn nhanh, còn độ tin cậy cao hơn cần nguồn build đáng tin và bằng chứng có thể xác minh.

## 5. Build một artifact, lấy đúng digest và phát hành bản ghi

Giả định runner Linux có Git, Docker Buildx và jq, đã được cấp quyền push image repository lab. Source được checkout ở revision CI đã chọn và working tree sạch trước build.

```bash
set -euo pipefail

: "${SOURCE_REPOSITORY:?SOURCE_REPOSITORY is required}"
: "${IMAGE_REPOSITORY:?IMAGE_REPOSITORY is required}"
: "${CI_RUN_ID:?CI_RUN_ID is required}"
: "${CI_RUN_URL:?CI_RUN_URL is required}"

test -z "$(git status --porcelain)"
SOURCE_REVISION=$(git rev-parse HEAD)
IMAGE_TAG="${IMAGE_REPOSITORY}:git-${SOURCE_REVISION}-${CI_RUN_ID}"

docker buildx build \
  --platform linux/amd64 \
  --build-arg "SOURCE_REPOSITORY=$SOURCE_REPOSITORY" \
  --build-arg "SOURCE_REVISION=$SOURCE_REVISION" \
  --tag "$IMAGE_TAG" \
  --metadata-file build-metadata.json \
  --push .

IMAGE_DIGEST=$(jq -er '."containerimage.digest"' build-metadata.json)
[[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
IMAGE_REFERENCE="${IMAGE_REPOSITORY}@${IMAGE_DIGEST}"

jq -n \
  --arg repo "$SOURCE_REPOSITORY" \
  --arg source "$SOURCE_REVISION" \
  --arg run "$CI_RUN_ID" \
  --arg runUrl "$CI_RUN_URL" \
  --arg image "$IMAGE_REFERENCE" \
  '{schemaVersion:1, source:{repository:$repo, revision:$source}, build:{runId:$run, runUrl:$runUrl}, artifact:{reference:$image}}' \
  > build-record.json
```

`containerimage.digest` là trường digest artifact từ metadata Buildx, khác `containerimage.config.digest`. Dùng đúng loại digest cho reference triển khai; không lấy nhầm config digest vì cùng bắt đầu bằng sha256. Tham khảo [Buildx metadata file](https://docs.docker.com/reference/cli/docker/buildx/build/#metadata-file).

Test, scan hoặc xác minh theo chính sách phải gắn với image reference đã chọn trước khi promotion. Nếu dùng job khác, truyền image reference và bản ghi qua output/artifact được quản lý, không dựa vào một biến shell ở runner cũ.

Giá trị repo/run ID phải từ cấu hình CI đáng tin và có định dạng phù hợp; không đưa credential vào URL hoặc build arg. `git status` sạch cũng không chứng minh toàn bộ dependency tái lập: build còn có base image và input ngoài source cần được ghi nhận theo yêu cầu.

## 6. Đối chiếu metadata image và provenance

Đọc metadata image theo digest vừa publish:

```bash
docker pull "$IMAGE_REFERENCE"
docker image inspect "$IMAGE_REFERENCE" \
  --format '{{index .Config.Labels "org.opencontainers.image.source"}}'
docker image inspect "$IMAGE_REFERENCE" \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Kết quả revision phải khớp full source SHA trong hồ sơ build. Với multi-platform image, tool có thể đọc config của platform được pull; cần biết đang đối chiếu platform nào.

Provenance mô tả cách và nơi artifact được build. Docker Build có cơ chế provenance attestations; hệ thống khác cũng có cơ chế gắn attestation với subject artifact. Việc tạo file JSON metadata hoặc một label chưa tương đương xác minh provenance. Xem [Docker provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/).

Nếu dùng GitHub artifact attestations, xác minh phải kiểm tra đúng artifact và nguồn build/repository được tin cậy theo policy. Một ví dụ dạng lệnh, chỉ áp dụng khi hệ thống đã phát hành attestation tương ứng:

```bash
gh attestation verify "oci://$IMAGE_REFERENCE" -R ORGANIZATION/REPOSITORY
```

Thay repository và cơ chế xác thực phù hợp. Tham khảo [Using artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations). Không lấy một lệnh verify báo thành công theo policy quá rộng làm bằng chứng artifact đến từ mọi workflow mà tổ chức mong muốn; phải chọn các ràng buộc identity/issuer/source phù hợp.

Digest xác định nội dung, metadata hỗ trợ tìm kiếm, provenance được xác minh cung cấp bằng chứng nguồn gốc theo miền tin cậy. Cả ba có vai trò khác nhau; cũng không tự chứng minh artifact đã được triển khai hay ứng dụng đang phục vụ tốt.

## 7. Commit cấu hình chọn image và cấu hình môi trường

Repo GitOps nên ghi reference bất biến và dữ liệu liên kết cần thiết. Ví dụ values:

```yaml
image:
  repository: registry.example.com/commerce/trace-probe
  digest: sha256:<DIGEST_64_KY_TU_HEX_THUC>
trace:
  releaseId: rel-trace-probe-0042
  sourceRepository: https://git.example.com/commerce/trace-probe.git
  sourceRevision: '<FULL_SOURCE_SHA>'
  buildRunUrl: https://ci.example.com/runs/0042
  configRevision: supplied-at-render-time
```

Thay placeholder bằng dữ liệu thật; digest và source revision được đưa vào PR từ job artifact đã kiểm chứng. Check CI của repo GitOps cần đối chiếu image reference với build record, kiểm tra output render và phạm vi môi trường trước merge.

Không yêu cầu file trong commit phải chứa SHA của chính commit đó. Nếu thêm field configRevision bằng SHA rồi commit lại, commit mới lại có SHA khác; đó là vòng tự tham chiếu không có ích cho luồng thông thường.

Có hai cách tách việc này: lưu config SHA thật vào hồ sơ triển khai sau merge, hoặc đưa resolved revision vào metadata ở bước render bởi công cụ hỗ trợ. Lab dùng cả nguồn quan sát Argo CD và biến build environment để minh họa, đồng thời giữ config SHA ngoài image đã build trước đó.

## 8. Lab Helm chart mang liên kết xuống workload

Repo cấu hình lab:

```text
trace-config/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/deployment.yaml
└── argocd/
    ├── project.yaml
    └── application.yaml
```

Lưu values ở phần 7 thành `chart/values.yaml`, thay digest/source SHA/URL bằng dữ liệu thực từ build record. `chart/Chart.yaml`:

```yaml
apiVersion: v2
name: trace-probe
version: 0.1.0
type: application
```

`chart/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: trace-probe
  labels:
    app: trace-probe
  annotations:
    trace.example.com/release-id: {{ .Values.trace.releaseId | quote }}
    trace.example.com/source-repository: {{ .Values.trace.sourceRepository | quote }}
    trace.example.com/source-revision: {{ .Values.trace.sourceRevision | quote }}
    trace.example.com/config-revision: {{ .Values.trace.configRevision | quote }}
    trace.example.com/build-run-url: {{ .Values.trace.buildRunUrl | quote }}
spec:
  replicas: 1
  selector:
    matchLabels:
      app: trace-probe
  template:
    metadata:
      labels:
        app: trace-probe
      annotations:
        trace.example.com/release-id: {{ .Values.trace.releaseId | quote }}
        trace.example.com/source-revision: {{ .Values.trace.sourceRevision | quote }}
        trace.example.com/config-revision: {{ .Values.trace.configRevision | quote }}
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: web
          image: {{ printf "%s@%s" .Values.image.repository .Values.image.digest | quote }}
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Dùng annotation cho SHA, image reference hoặc URL dài thay vì cố đưa mọi giá trị vào label. Đây là metadata truy vết tự thiết kế dưới prefix minh họa; thay bằng prefix tổ chức. Nó không chuyển Kubernetes ownership hoặc cấp quyền thao tác.

Đưa config revision vào Pod template làm mỗi thay đổi giá trị đó có thể tạo rollout, kể cả khi image không đổi. Lab chọn cách này để truy vết Pod rõ ràng. Nếu không muốn một thay đổi audit-only gây rollout, chỉ ghi ở cấp Deployment/hồ sơ quan sát và ghi nhận giới hạn truy vết Pod tương ứng.

Source revision annotation cũng là dữ liệu được khai báo từ values. Cần đối chiếu với image/build record, không tin annotation chỉ vì nó đã xuất hiện trên Pod.

## 9. Đưa resolved config revision vào lúc render

Argo CD cung cấp build environment, trong đó `ARGOCD_APP_REVISION` là revision đã resolve của source đang được render. Helm parameters có thể được thay thế từ build environment theo cơ chế Argo CD. Lab single-source dùng nó để tránh ghi SHA tự tham chiếu vào Git. Xem [Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/build-environment/) và [Helm Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#build-environment).

Project `argocd/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: trace-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/trace-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: trace-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
```

Application `argocd/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: trace-probe-dev
  namespace: argocd
spec:
  project: trace-lab
  source:
    repoURL: https://git.example.com/platform/trace-config.git
    targetRevision: main
    path: chart
    helm:
      parameters:
        - name: trace.configRevision
          value: $ARGOCD_APP_REVISION
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: trace-lab
```

Thay URL bằng repo thật. Application CR vẫn chứa chuỗi biến theo cơ chế render; manifest Deployment phải chứa resolved SHA thực, không chứa `$ARGOCD_APP_REVISION` hoặc `supplied-at-render-time`. Kiểm tra output Argo CD thay vì chỉ đọc field Application.

Không hiểu biến này là source SHA của repo ứng dụng đã build image. Trong ví dụ, source Application là repo `trace-config`, nên nó biểu diễn commit cấu hình. Source SHA ứng dụng vẫn lấy từ build record/values và image metadata.

Khi source là Helm repository, target revision/chart version và resolved revision có ngữ nghĩa khác Git SHA. Với multiple sources, lưu từng source/revision và kiểm tra biến trong ngữ cảnh bản cài; không dùng một biến duy nhất để thay mọi định danh của cả release.

## 10. Thực hành từ artifact tới commit cấu hình

Chuẩn bị cluster lab, Argo CD namespace `argocd`, namespace workload `trace-lab`, repo credential và quyền pull image. Context `management` là cluster dùng thử local của ví dụ. Nếu dùng registry riêng, chuẩn bị pull credential đích theo cơ chế riêng, không đưa token push CI vào values.

Trình tự đầu vào:

1. Commit source ứng dụng, build và publish image; lưu source SHA S1, digest D1 và run ID.
2. Đối chiếu metadata image/provenance theo policy; hoàn tất test cần thiết cho D1.
3. Tạo PR repo `trace-config` ghi D1 và S1 vào values; kiểm tra output render và phạm vi đích.
4. Merge PR, ghi config SHA thực C1; khi Application theo main, xác định SHA thực mà Argo CD nhận.
5. Tạo project/Application bằng nguồn khai báo theo quyền bootstrap của lab.

Render local trong repo config cần cung cấp config revision tương ứng nếu muốn mô phỏng trường đó:

```bash
CONFIG_REVISION=$(git rev-parse HEAD)
helm template trace-probe-dev ./chart --namespace trace-lab \
  --set-string "trace.configRevision=$CONFIG_REVISION"
```

Lệnh Helm local không tự biết biến build environment của Argo CD. Kiểm tra image reference, source SHA và config SHA trong output. Sau đó bootstrap/sync lab:

```bash
kubectl --context management create namespace trace-lab
kubectl --context management apply -f argocd/project.yaml
kubectl --context management apply -f argocd/application.yaml
argocd app get trace-probe-dev --refresh
argocd app manifests trace-probe-dev --source git
argocd app diff trace-probe-dev
argocd app sync trace-probe-dev
argocd app wait trace-probe-dev --sync --health --timeout 180
```

Nếu namespace đã có, xác nhận đúng phạm vi rồi bỏ qua bước tạo. Application baseline sync thủ công để người học đọc manifest trước thao tác. Không sync khi còn placeholder hoặc có image/source/config metadata không khớp.

C1 trong hồ sơ có thể cần cập nhật thành merge/config revision thực tế sau các commit bootstrap khác. Hãy dùng bằng chứng resolved revision của Application, không mặc định SHA được ghi trước đó luôn là SHA cuối của branch đang theo dõi.

## 11. Đối chiếu Application, Deployment và từng Pod

Đọc các revision của Application single-source lab:

```bash
kubectl --context management -n argocd get application trace-probe-dev \
  -o jsonpath='{.spec.source.targetRevision}{"\n"}{.status.sync.revision}{"\n"}{.status.operationState.syncResult.revision}{"\n"}{.status.operationState.phase}'
```

`targetRevision: main` là ref mong muốn, không phải SHA resolved. Status và operation gần nhất cần được đọc cùng thời điểm; một operation Succeeded cũ không chứng minh config mới đã xuống cluster.

Đọc desired/live image và metadata workload:

```bash
kubectl --context management -n trace-lab rollout status deployment/trace-probe --timeout=180s
kubectl --context management -n trace-lab get deployment trace-probe \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}{.metadata.annotations.trace\.example\.com/source-revision}{"\n"}{.metadata.annotations.trace\.example\.com/config-revision}'
kubectl --context management -n trace-lab get pods -l app=trace-probe -o wide
```

Với từng Pod cần xác nhận, đọc object hoặc các field đã chọn: UID, owner, annotation source/config revision, image trong spec, imageID trong container status và readiness. Trong rollout có thể tồn tại Pod cũ và mới; không lấy một Pod bất kỳ làm đại diện cho toàn bộ ứng dụng.

| Cặp cần đối chiếu | Kỳ vọng |
|---|---|
| Build record source S1 ↔ image metadata/provenance | Cùng source theo bằng chứng đã xác minh |
| Build record digest D1 ↔ values/render image reference | Desired state chọn đúng artifact |
| Argo CD resolved config C1 ↔ annotation render | Có cùng revision cấu hình của source lab |
| Operation result ↔ trạng thái Deployment/Pod | Lần sync đúng revision và rollout đã hoàn tất theo điều kiện |
| Pod thực ↔ artifact được chọn | Image/platform tương ứng, không chỉ tên tag giống |

Container runtime có thể báo imageID của manifest/config theo cách khác reference index đa nền tảng. Không so sánh hai chuỗi khác lớp rồi kết luận sai artifact. Giữ cả requested reference và runtime imageID, dùng registry metadata/công cụ phù hợp để resolve platform khi cần.

Nếu muốn đối chiếu dữ liệu trong image lab, chọn một Pod cụ thể và ghi UID trước khi port-forward:

```bash
kubectl --context management -n trace-lab port-forward pod/POD_NAME 8080:8080
```

Trong terminal khác, đọc `http://127.0.0.1:8080/source-revision.txt`; kỳ vọng S1. Thay POD_NAME bằng Pod đã chọn, không coi endpoint qua một Pod đang rollout là bằng chứng mọi replica đã cùng phiên bản. Dữ liệu endpoint vẫn là một thông tin do image build ghi vào, cần đọc cùng digest và bằng chứng nguồn gốc.

## 12. Tạo bản ghi quan sát sau triển khai

Một observer có quyền đọc có thể bổ sung hồ sơ sau merge/sync mà không sửa commit đã tạo ra cấu hình. Ví dụ:

```yaml
schemaVersion: 1
releaseId: rel-trace-probe-0042
sourceRevision: '<S1_FULL_SHA>'
artifactReference: registry.example.com/commerce/trace-probe@sha256:<D1>
configuration:
  repository: https://git.example.com/platform/trace-config.git
  resolvedRevision: '<C1_FULL_SHA>'
  path: chart
observation:
  argocdInstance: management-primary
  application: trace-probe-dev
  operationStartedAt: '<THOI_DIEM_OPERATION_THUC>'
  operationPhase: Succeeded
  observedAt: '<THOI_DIEM_QUAN_SAT_THUC>'
  clusterId: c001
  namespace: trace-lab
  rolloutComplete: true
  podUids:
    - '<POD_UID_THUC>'
```

Đây là bản ghi kết quả minh họa, không phải field do người vận hành tự gán rồi xem là bằng chứng. Dữ liệu phải được lấy từ hệ thống thực có kiểm soát quyền; lưu thời điểm vì trạng thái có thể đổi sau đó.

Observer không cần quyền sửa project, sync mọi Application hoặc push registry chỉ để thu thập kết quả. Nếu job build cũng báo cáo deployment, tách trạng thái rõ và không kết thúc “deployed” ngay ở lúc push image hoặc merge PR.

Nếu lưu bản ghi vào một repo audit, commit của bản ghi audit là một định danh khác C1. Không quay lại sửa configRevision trong commit C1 chỉ để chứa SHA audit mới; giữ quan hệ tham chiếu giữa các hồ sơ.

Retention cần giữ đủ build report, artifact/provenance, PR/config history và quan sát để trả lời sự cố trong khoảng thời gian tổ chức yêu cầu. Một digest vẫn còn trong Git không giúp pull image nếu registry đã dọn artifact đó.

## 13. Các phép thử giúp phát hiện liên kết sai

Không chỉ diễn tập trường hợp dữ liệu đều đúng. Có thể kiểm tra trên lab:

| Tình huống | Điều cần phát hiện |
|---|---|
| Values ghi source S2 nhưng image vẫn là D1 build từ S1 | Metadata khai báo không khớp build/image evidence |
| Cùng source S1 build lại thành D2 | Không coi source giống là artifact giống |
| Config C2 chỉ đổi replica, vẫn dùng D1 | Source/image không cần thay chỉ vì config SHA mới |
| Application pin C1 trong khi PR đã merge C2 | Desired/live vẫn dùng config cũ dù branch có thay đổi |
| Pod cũ còn trong rollout | Không gộp kết quả một Pod thành kết quả mọi replica |
| Tag trỏ image mới nhưng Git dùng D1 | Digest vẫn chọn artifact cũ; tag không quyết định deployment này |
| Annotation configRevision còn nguyên biến | Cơ chế render/substitution chưa có hiệu lực |
| Approval gắn digest khác digest deploy | Chuỗi promotion và bằng chứng bị đứt |

Với phép thử metadata sai, cổng kiểm tra phải chặn trước merge/promotion theo policy đã chọn. Không sửa annotation live để làm dữ liệu nhìn có vẻ khớp; phải xác định giá trị thật và sửa nguồn sai.

Khi dùng image updater, multiple sources hoặc override Helm/Kustomize, kiểm tra manifest cuối. Một values file có D1 nhưng parameter ưu tiên cao hơn chọn D2 vẫn làm kết quả deploy khác hồ sơ. Bằng chứng cần đi tới effective render, không dừng ở file mà người review vừa mở.

Với config revision trong Pod template, phép thử đổi replica có thể đồng thời đổi annotation C2 và tạo rollout. Đây là hành vi có chủ đích của lab; thiết kế thực tế cần quyết định mức truy vết Pod mong muốn và chi phí rollout trước khi chọn cách gắn metadata.

## 14. Dùng chuỗi liên kết khi điều tra hoặc quay lui

Khi lỗi xuất hiện, bắt đầu từ workload thực: Application/cluster/namespace, Pod UID và thời điểm. Từ đó đi ngược:

```text
Pod/runtime image → image reference/digest → build record/source commit
                 → config revision/PR → approval và lần sync
```

Cũng cần đi xuôi để xác định phạm vi ảnh hưởng: digest D1 đang được config nào chọn, Application nào dùng các config đó và những cluster/namespace nào đã rollout. Một image xấu có thể xuất hiện ở nhiều môi trường; một config xấu có thể chỉ ảnh hưởng một môi trường dù image vẫn tốt.

Khi quay lui lâu dài, thay desired reference ở repo GitOps về artifact/config đã được kiểm chứng hoặc sửa tiến theo quyết định. Giữ rõ source commit cũ, digest cũ và config commit phục hồi mới. Commit revert là commit mới, không nhất thiết có cùng SHA với config tốt trước đó.

Không rebuild source cũ rồi mặc định gọi artifact mới là D1. Nếu muốn dùng artifact cũ, cần đúng digest còn được lưu, vẫn truy xuất được và vẫn phù hợp với dữ liệu/phụ thuộc hiện tại. Với dữ liệu đã migration, liên kết source-image-config giúp điều tra nhưng không tự phục hồi database.

Nếu bằng chứng provenance/metadata có xung đột, ghi rõ phần đã xác minh và phần còn nghi vấn. Đừng chọn một field tiện nhìn trên UI rồi thay toàn bộ hồ sơ để khớp field đó.

## 15. Tiêu chí hoàn tất và duy trì khả năng truy vết

Một chuỗi liên kết đạt yêu cầu khi có thể trả lời bằng bằng chứng:

- Repo/full source SHA nào đi vào build và workflow/run nào tạo artifact.
- Image repository/digest nào được xuất bản và kiểm chứng.
- PR/config SHA nào chọn artifact cùng cấu hình môi trường nào.
- Application thực đã resolve và sync revision nào, vào đích nào.
- Deployment/Pod quan sát tại thời điểm nào, với image/platform và trạng thái rollout nào.
- Metadata nào chỉ là khai báo, bằng chứng nào đã được xác minh theo miền tin cậy.

Lab hoàn tất khi S1 được lưu trong image/build record, D1 được ghi đúng vào config, C1 resolved được đưa vào manifest mà không tự tham chiếu Git, workload chạy image mong đợi và hồ sơ quan sát nối lại đủ ba định danh. Thêm một phép thử sai metadata hoặc đổi config không đổi image để chứng minh công cụ/qui trình không chỉ hoạt động với trường hợp thuận lợi.

Sau thay builder, registry, công cụ render, mô hình nhiều source hoặc cách quản lý Application, lặp lại đối chiếu. Khả năng truy vết chỉ có giá trị khi định danh được lấy từ đúng lớp, quan hệ giữa chúng được giữ nhất quán và dữ liệu vẫn có thể truy xuất lúc cần điều tra hoặc phục hồi.