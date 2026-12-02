# Truy vết commit nguồn, image, cấu hình và phiên bản đang chạy

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, một workload Kubernetes được tạo từ nhiều đầu vào: mã nguồn, quy trình build, container image, cấu hình triển khai, Secret reference và trạng thái do controller reconcile. Khi có lỗi hoặc cần kiểm toán một release, chỉ biết tên image hay số phiên bản ứng dụng là chưa đủ. Đội vận hành cần lần ngược được Pod đang chạy được build từ commit nào, build bằng pipeline nào, dùng image digest nào, áp dụng cấu hình từ commit nào và đang chạy trên cluster/namespace nào.

Truy vết release tạo ra mối liên hệ có thể kiểm chứng giữa source code, artifact, configuration và runtime. Chuỗi này hỗ trợ điều tra sự cố, rollback, kiểm toán thay đổi, phát hiện drift và chứng minh artifact đang chạy đã đi qua các bước kiểm thử/chính sách cần thiết.

## 1. Chuỗi truy vết từ source tới runtime

Một chuỗi release điển hình:

1. Developer commit và push mã nguồn lên Git.
2. CI xác định repository, commit SHA, branch/tag và trạng thái working tree.
3. Pipeline chạy test, scan, build image và tạo SBOM/provenance.
4. Image được push vào registry, nhận immutable digest và được ký.
5. Release promotion cập nhật image digest và chart/config reference trong GitOps repository.
6. GitOps controller đồng bộ đúng config commit vào cluster.
7. Deployment controller tạo ReplicaSet và Pod từ Pod template.
8. Kubelet/runtime kéo image, khởi động container và báo imageID.
9. Observability gắn service version/release ID vào log, trace và metric để xác nhận phiên bản phục vụ traffic.

~~~~mermaid
flowchart LR
    A[Source repository<br/>commit SHA] --> B[CI pipeline<br/>tests and build]
    B --> C[OCI image<br/>digest]
    B --> D[SBOM and provenance]
    C --> E[Registry<br/>signature]
    D --> E
    E --> F[GitOps repository<br/>config commit]
    F --> G[GitOps controller<br/>sync revision]
    G --> H[Deployment / ReplicaSet]
    H --> I[Pod on node<br/>runtime imageID]
    I --> J[Logs, traces, metrics<br/>release verification]
~~~~

Mỗi mũi tên cần một ID hoặc bằng chứng có thể tra cứu. Nếu pipeline chỉ ghi “build thành công” mà không lưu commit SHA và digest, hoặc manifest chỉ dùng tag có thể thay đổi, chuỗi truy vết sẽ bị đứt.

## 2. Phân biệt các phiên bản thường bị nhầm lẫn

Một release có thể mang nhiều giá trị phiên bản khác nhau:

| Giá trị | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| Source revision | Git commit SHA | Mã nguồn chính xác nào được build? |
| Application version | 2.8.1 | Phiên bản sản phẩm mà đội phát triển công bố là gì? |
| Build ID | pipeline-1842 | Lần chạy pipeline nào tạo artifact? |
| Image tag | 2.8.1 hoặc release-2026-12 | Registry tag nào được dùng để tra cứu? |
| Image digest | sha256:... | Nội dung image bất biến nào được tham chiếu? |
| Chart/package version | Helm chart 4.3.0 | Template triển khai nào được dùng? |
| Config revision | Git commit của repo cấu hình | Cấu hình môi trường nào được áp dụng? |
| GitOps sync revision | Commit controller đã đồng bộ | Controller đang reconcile revision nào? |
| Deployment revision | Số revision của ReplicaSet | Lần rollout nào của Deployment? |
| Runtime imageID | Image ID do container runtime báo | Container trên node thực tế dùng image nào? |

Các giá trị này liên quan nhưng không thay thế nhau. Deployment revision không phải source commit; image tag không phải image digest; application version không cho biết config revision; GitOps sync revision không chứng minh mọi Pod đã chạy image mới.

## 3. Dùng commit SHA làm định danh source

Mỗi lần build nên ghi nhận:

- Repository URL hoặc định danh repository ổn định.
- Commit SHA đầy đủ, không chỉ short SHA nếu cần đối chiếu chính xác.
- Branch và tag tại thời điểm build.
- Pull request/change reference nếu có.
- Trạng thái working tree và submodule revision.
- Build workflow, pipeline run ID và builder identity.
- Thời điểm build và phiên bản toolchain.

Ví dụ lệnh Git:

~~~~bash
# Commit hiện tại
git rev-parse HEAD

# Thông tin commit
git show -s --format=fuller HEAD

# Kiểm tra file chưa commit
git status --short

# Liệt kê submodule và revision
git submodule status
~~~~

Pipeline production nên build từ commit đã được review/merge và có working tree xác định. Nếu build từ workspace có thay đổi chưa commit, commit SHA không mô tả đầy đủ nội dung được đóng gói. Cần cấm hoặc ghi nhận rõ dirty build; không gắn một commit SHA sạch cho artifact chứa file ngoài commit.

## 4. Tách application version khỏi source revision

Application version thường là phiên bản semantic như 2.8.1; source revision là commit SHA. Nhiều commit có thể thuộc cùng một version trong quá trình phát triển, và một commit có thể được build lại bằng toolchain khác tạo ra artifact khác.

Nên lưu cả hai:

- Application version phục vụ giao tiếp sản phẩm, release notes và API compatibility.
- Source revision phục vụ điều tra chính xác nội dung mã nguồn.
- Build ID phục vụ truy lại log, test result và pipeline.
- Image digest phục vụ xác định artifact bất biến.

Endpoint thông tin phiên bản của ứng dụng có thể trả về version, commit và build ID. Không đưa credential, đường dẫn nội bộ nhạy cảm hoặc biến môi trường bí mật vào endpoint này.

## 5. Gắn metadata vào container image

OCI image config hỗ trợ labels để lưu metadata build. Các key thường dùng gồm:

| OCI label | Nội dung |
|---|---|
| org.opencontainers.image.source | URL repository nguồn |
| org.opencontainers.image.revision | Commit SHA |
| org.opencontainers.image.version | Application version |
| org.opencontainers.image.created | Thời điểm tạo image |
| org.opencontainers.image.title | Tên artifact |
| org.opencontainers.image.licenses | License metadata nếu phù hợp |

Ví dụ trong Dockerfile:

~~~~dockerfile
ARG APP_VERSION
ARG VCS_REF
ARG BUILD_DATE

LABEL org.opencontainers.image.title="payments-api"
LABEL org.opencontainers.image.version="$APP_VERSION"
LABEL org.opencontainers.image.revision="$VCS_REF"
LABEL org.opencontainers.image.created="$BUILD_DATE"
LABEL org.opencontainers.image.source="https://git.example.com/platform/payments-api"
~~~~

Build pipeline truyền các giá trị này từ commit và release metadata đã xác minh. Dockerfile label chỉ là metadata do builder ghi vào image; nó không tự chứng minh giá trị là thật. Cần provenance/attestation được ký và gắn với digest để xác minh nguồn gốc.

Không đưa token, password, private key hoặc nội dung Secret vào build args, image labels hay image layer. Build argument có thể xuất hiện trong metadata/log tùy builder và cách build.

## 6. Image tag và digest

Tag giúp con người tìm artifact, ví dụ 2.8.1, stable hoặc production. Tag có thể bị trỏ sang digest khác nếu registry cho phép ghi đè. Vì vậy, tag không đủ để chứng minh image đang chạy là nội dung đã kiểm thử.

Digest là hash nội dung manifest OCI. Khi deploy, ưu tiên tham chiếu digest:

~~~~yaml
containers:
  - name: api
    image: registry.example.com/payments/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~~

Digest trong ví dụ là giá trị minh họa, cần thay bằng digest thực do registry trả về. Có thể giữ tag để đọc dễ hơn nhưng digest phải là định danh bất biến được dùng cho promotion và deployment.

Quy trình nên build một lần rồi promote cùng digest qua dev, staging và production. Nếu build lại image ở mỗi môi trường, artifact có thể khác dù cùng source commit, làm giảm khả năng tái lập và điều tra.

## 7. Multi-architecture image và imageID

Một image tag/digest có thể tham chiếu OCI image index chứa nhiều manifest theo architecture, ví dụ linux/amd64 và linux/arm64. Node chọn manifest phù hợp với platform của nó.

Do đó:

- Digest của image index có thể khác digest manifest platform-specific.
- Runtime imageID có thể hiển thị repo digest hoặc định danh manifest mà runtime sử dụng.
- Hai node khác architecture có thể báo imageID khác nhau nhưng cùng thuộc một image index đã được phát hành.

Khi đối chiếu, cần biết digest được pin trong Pod spec là digest index hay manifest đơn. Dùng registry tooling để xem index và child manifest; không kết luận image bị thay đổi chỉ vì imageID hiển thị khác dạng digest mong đợi.

## 8. Lưu SBOM và provenance cùng artifact

SBOM (Software Bill of Materials) liệt kê thành phần phần mềm trong image, ví dụ package hệ điều hành, thư viện và dependency. Có thể xuất theo SPDX hoặc CycloneDX.

Provenance mô tả cách artifact được tạo:

- Source repository và commit.
- Builder identity và build workflow.
- Build parameters và dependency/materials.
- Artifact digest đầu ra.
- Thời điểm build và thông tin xác thực của attestation.

SBOM trả lời “artifact gồm những thành phần nào”; provenance trả lời “artifact được tạo từ đâu và bằng quy trình nào”. Cả hai nên được liên kết với image digest thay vì chỉ gắn với tag.

Pipeline có thể lưu SBOM và provenance dưới dạng OCI artifact/attestation trong registry hoặc hệ thống artifact có retention phù hợp. Giữ chúng lâu ít nhất bằng thời gian cần hỗ trợ release và điều tra bảo mật.

## 9. Ký và xác minh image

Image signature giúp xác minh artifact đến từ signer được tin cậy và nội dung không bị thay đổi sau khi ký. Với công cụ như cosign, một luồng minh họa:

~~~~bash
# Ký image theo digest bằng key hoặc keyless identity đã cấu hình
cosign sign registry.example.com/payments/api@sha256:<digest>

# Xác minh chữ ký với identity và issuer mong đợi
cosign verify \
  --certificate-identity=<expected-builder-identity> \
  --certificate-oidc-issuer=<expected-issuer> \
  registry.example.com/payments/api@sha256:<digest>
~~~~

Tên identity, issuer và cách quản lý key phải khớp hệ thống CI thực tế. Không chấp nhận chữ ký chỉ vì image có signature; policy phải xác minh đúng signer, repository, workflow và digest.

Admission policy có thể chặn Pod dùng image không có chữ ký hợp lệ hoặc provenance không đạt yêu cầu. Cần triển khai policy theo chế độ audit/warn trước khi enforce để tránh chặn workload hợp lệ ngoài dự kiến.

## 10. Tách source repository và GitOps configuration repository

Nhiều tổ chức tách mã ứng dụng và cấu hình triển khai:

| Repository | Nội dung | Owner chính |
|---|---|---|
| Application source | Source code, test, Dockerfile, build workflow | Application team |
| Platform configuration | Helm values, Kustomize overlays, policy và namespace config | Platform/application owner theo phân quyền |
| Release metadata/artifact | SBOM, provenance, test report và release record | CI/release engineering |

Tách repo giúp cấu hình production được review độc lập với code. Tuy nhiên, cần liên kết hai commit: source commit tạo image và config commit tham chiếu image digest đó.

Một release có thể dùng source commit A nhưng config commit B. Điều đó bình thường; hai giá trị trả lời hai câu hỏi khác nhau. Khi điều tra, cần tìm đúng cả hai.

## 11. Truy vết cấu hình triển khai

Configuration revision có thể gồm:

- Git commit của GitOps repository.
- Helm chart version và values revision.
- Kustomize base/overlay revision.
- Image digest và replica/resource configuration.
- ConfigMap reference hoặc version.
- Secret reference và version ID của secret manager.
- Feature flag/config service revision nếu ứng dụng dùng cấu hình ngoài cluster.

Không lưu giá trị Secret vào release record. Chỉ lưu định danh an toàn như secret name, external secret reference hoặc version ID nếu policy cho phép. Hash của Secret cũng có thể làm lộ thông tin đối với giá trị có entropy thấp; không dùng hash như giải pháp thay thế quản lý bí mật.

Với Helm, chart version không nhất thiết bằng application version. Với Kustomize, cần ghi commit của repo và overlay môi trường. Nếu manifest được render trong pipeline, lưu render artifact hoặc hash để so sánh với object đã apply.

## 12. GitOps controller và sync revision

Trong mô hình GitOps, Git là nguồn desired state; controller như Argo CD hoặc Flux quan sát repository và reconcile cluster.

Một chuỗi GitOps cần ghi:

- Repository URL và branch/tag được theo dõi.
- Config commit SHA đã được controller đọc.
- Path hoặc application/kustomization name.
- Sync/reconcile status và thời điểm thành công.
- Commit hoặc revision mà controller báo đang áp dụng.
- Drift hoặc health status của workload.

Sync thành công cho biết controller đã áp dụng desired state theo cơ chế của nó. Nó không tự chứng minh tất cả Pod đã khởi động image mới, readiness đã đạt hoặc nghiệp vụ thành công.

Tránh để CI pipeline và GitOps controller cùng sửa trực tiếp một trường của cùng Deployment. CI nên build/push image và cập nhật GitOps repo qua pull request hoặc release automation; GitOps controller là thành phần reconcile cluster.

## 13. Gắn release metadata vào Deployment và Pod

Annotation có thể lưu metadata truy vết trên Deployment và Pod template. Ví dụ:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-prod
  annotations:
    platform.example.com/source-revision: "7f31c0a9..."
    platform.example.com/build-id: "pipeline-1842"
    platform.example.com/release-id: "payments-2026.12.02-3"
    platform.example.com/config-revision: "b2e6d8f1..."
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
      annotations:
        platform.example.com/source-revision: "7f31c0a9..."
        platform.example.com/build-id: "pipeline-1842"
        platform.example.com/release-id: "payments-2026.12.02-3"
        platform.example.com/config-revision: "b2e6d8f1..."
    spec:
      containers:
        - name: api
          image: registry.example.com/payments/api@sha256:<digest>
~~~~

Các giá trị commit/build/release là minh họa. Nên gắn metadata vào Pod template để thay đổi metadata tạo rollout mới và Pod mới mang cùng release context. Annotation phù hợp với giá trị truy vết không dùng làm selector; label nên dành cho thuộc tính cần chọn/lọc với cardinality được kiểm soát.

Không để một controller ghi đè annotation của controller khác. Chọn một nguồn authoritative cho mỗi field và xác định rõ CI, GitOps controller hay admission mutation chịu trách nhiệm thêm metadata.

## 14. Deployment revision không phải source revision

Deployment controller tạo ReplicaSet mới khi Pod template thay đổi. Kubernetes gắn revision cho lịch sử rollout của Deployment. Revision thường tăng theo thay đổi Pod template nhưng không phải Git commit SHA.

Ví dụ:

~~~~bash
# Xem lịch sử rollout
kubectl rollout history deployment/payments-api -n payments-prod

# Xem chi tiết một revision
kubectl rollout history deployment/payments-api -n payments-prod --revision=7

# Xem ReplicaSet và số replica
kubectl get replicasets -n payments-prod -l app=payments-api

# Xem Deployment generation và rollout status
kubectl get deployment payments-api -n payments-prod -o wide
kubectl rollout status deployment/payments-api -n payments-prod
~~~~

Một Deployment revision có thể được tạo bởi thay đổi image, environment variable, resource limit, annotation hoặc bất kỳ thay đổi Pod template nào. Để biết source commit, cần đọc annotation/provenance/release record gắn với revision đó.

## 15. Xác minh image trong Pod spec và runtime

Có ít nhất hai lớp cần kiểm tra:

1. Pod spec cho biết image reference mà Kubernetes yêu cầu.
2. Container status cho biết imageID runtime báo sau khi pull/resolve.

Lệnh kiểm tra Deployment image:

~~~~bash
kubectl get deployment payments-api -n payments-prod \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="api")].image}'
~~~~

Lệnh xem image và imageID của Pod:

~~~~bash
kubectl get pods -n payments-prod -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~~

Kiểm tra đầy đủ hơn bằng describe:

~~~~bash
kubectl describe pod <pod-name> -n payments-prod
~~~~

Nếu Pod có init container hoặc sidecar, cần kiểm tra image của tất cả container, không chỉ container chính. Với workload có nhiều replica, lấy thông tin từng Pod vì rollout có thể đang ở trạng thái mixed version.

## 16. Xác minh GitOps revision và trạng thái reconcile

Tên lệnh tùy công cụ:

~~~~bash
# Argo CD: xem application, sync revision và health
argocd app get payments-prod

# Flux: xem trạng thái các Kustomization
flux get kustomizations -A

# Xem object GitOps API nếu cluster cài Flux
kubectl get kustomizations.kustomize.toolkit.fluxcd.io -A
~~~~

Các lệnh Argo CD/Flux chỉ chạy khi CLI, quyền truy cập và controller tương ứng đã được cài. Hãy lưu commit/revision mà controller báo, không chỉ lưu tên branch như main vì branch tiếp tục thay đổi.

Nếu controller báo OutOfSync hoặc Reconciling, cần xác định diff cụ thể. Nếu báo Synced nhưng workload vẫn cũ, kiểm tra controller ownership, field manager, rollout strategy và Pod readiness.

## 17. Tạo release record thống nhất

Một release record giúp nối các bằng chứng rải rác trong Git, CI, registry, GitOps và cluster. Ví dụ cấu trúc:

~~~~yaml
release:
  service: payments-api
  environment: production
  release_id: payments-2026.12.02-3
  source:
    repository: https://git.example.com/platform/payments-api
    commit: 7f31c0a9...
  build:
    pipeline: ci/payments-api
    run_id: pipeline-1842
    builder_identity: ci-release-builder
  artifact:
    image: registry.example.com/payments/api
    digest: sha256:0123456789abcdef...
    sbom: registry.example.com/payments/api-sbom@sha256:...
    provenance: registry.example.com/payments/api-attestation@sha256:...
    signature_verified: true
  configuration:
    repository: https://git.example.com/platform/cluster-config
    commit: b2e6d8f1...
    path: clusters/prod/payments
    chart_version: 4.3.0
  deployment:
    cluster: prod-ap-southeast
    namespace: payments-prod
    name: payments-api
    revision: "7"
  verification:
    rollout_complete: true
    ready_replicas: 3
    runtime_image_digest_verified: true
~~~~

Đây là mẫu minh họa. Record thực tế nên được tạo tự động từ CI, registry, GitOps controller và Kubernetes API. Không cho người dùng tự điền tùy ý các trường chứng minh nguồn gốc; mỗi trường nên có nguồn dữ liệu authoritative và timestamp.

## 18. Theo dõi release trong logs, metrics và traces

Khi ứng dụng khởi động, có thể xuất version metadata vào:

- Structured logs: service, environment, release ID, source revision và build ID.
- Distributed traces: resource attributes hoặc service tags.
- Metrics: version label chỉ khi cardinality được kiểm soát.
- Health/info endpoint: version, commit và build ID không nhạy cảm.
- Dashboard: desired release, observed Pod versions và rollout state.

Tránh gắn commit SHA, Pod UID, request ID hoặc release ID có tần suất thay đổi cao vào mọi metric nếu điều đó tạo cardinality lớn. Dùng log/trace hoặc metadata inventory để lưu chi tiết; metric nên giữ tập nhãn hữu hạn.

Sau deploy, kiểm tra trace từ request thật để biết Pod nào đã phục vụ request và release metadata tương ứng. Chỉ kiểm tra Deployment spec chưa chứng minh traffic đã đi tới Pod mới.

## 19. Phân biệt desired state, observed state và served version

Ba trạng thái cần đối chiếu:

| Trạng thái | Nguồn dữ liệu | Ý nghĩa |
|---|---|---|
| Desired | GitOps commit và object spec trong API | Phiên bản hệ thống muốn chạy |
| Observed | ReplicaSet, Pod status và runtime imageID | Phiên bản container đã được tạo và chạy |
| Served | Endpoint/trace/log hoặc version endpoint qua traffic | Phiên bản thực sự đang phục vụ request |

Trong rolling update, cả Pod cũ và Pod mới có thể cùng tồn tại. Service có thể gửi traffic tới cả hai nếu chúng Ready. Nếu yêu cầu không được phép trộn phiên bản, cần chiến lược rollout/canary và kiểm tra traffic routing phù hợp.

## 20. Promotion giữa dev, staging và production

Một quy trình promotion có thể:

1. CI build image từ source commit đã review.
2. Test và scan image.
3. Tạo SBOM, provenance và signature.
4. Push artifact và ghi digest.
5. Deploy digest đó vào dev.
6. Chạy integration, contract, performance và security tests.
7. Mở pull request cập nhật digest trong staging config.
8. Sau approval, promote cùng digest tới production config.
9. GitOps controller sync config commit.
10. Xác minh Pod imageID, readiness, synthetic test và business metrics.

Không rebuild image khi promote giữa môi trường. Chỉ thay đổi cấu hình môi trường cần thiết và lưu config revision riêng. Nếu cần rebuild vì security patch hoặc thay đổi dependency, đó là artifact mới với digest và release record mới.

## 21. Kiểm soát thay đổi cấu hình và Secret

ConfigMap, Helm values, Kustomize overlays và external configuration có thể làm thay đổi hành vi ứng dụng dù image không đổi.

Để truy vết:

- Lưu config source trong Git và ghi commit đã áp dụng.
- Gắn checksum/config revision vào Pod template nếu cần tạo rollout khi cấu hình thay đổi.
- Với Secret, lưu secret reference/version ID an toàn, không lưu value.
- Ghi feature flag/config service revision nếu có thể thay đổi hành vi runtime.
- Audit ai thay đổi cấu hình và ai phê duyệt.
- Phân biệt config được mount như volume với config được inject qua environment; cách cập nhật runtime khác nhau.

Một Secret volume có thể được kubelet cập nhật nội dung theo cơ chế projection, nhưng ứng dụng cần đọc lại file để nhận giá trị mới. Environment variable không tự đổi trong process đang chạy; thường cần tạo Pod mới để nạp giá trị mới.

## 22. Rollback phải khôi phục cả image và cấu hình

Rollback chỉ image mà giữ config mới có thể không đưa ứng dụng về trạng thái trước release. Cần lưu cặp:

- Image digest và release ID.
- Config repo commit/chart version/overlay.
- Secret reference version nếu credential đã đổi.
- Database schema migration state.
- Feature flag state nếu có liên quan.

Khi rollback, khôi phục config commit tương ứng và deploy lại digest trước đó. Kiểm tra compatibility của database migration: migration destructive có thể không rollback an toàn chỉ bằng cách chạy image cũ.

Với GitOps, rollback thường là revert config commit hoặc tạo commit mới trỏ về digest/config cũ. Không sửa trực tiếp object bằng kubectl rồi để GitOps controller lập tức reconcile ngược lại.

## 23. Điều tra khi image đang chạy không khớp release mong muốn

Quy trình điều tra:

1. Ghi lại namespace, Deployment, Pod, node và thời điểm request lỗi.
2. Đọc image reference trong Deployment spec.
3. Xem ReplicaSet revision và Pod template annotations.
4. Đọc image reference và imageID từng Pod.
5. Đối chiếu digest với registry và release record.
6. Kiểm tra source commit/build ID trong provenance.
7. Kiểm tra GitOps sync revision và config diff.
8. Xem rollout status, readiness, old replica và events.
9. Kiểm tra traffic routing và trace để biết Pod nào phục vụ request.
10. Xác định có sidecar/init container hoặc config/feature flag khác biệt hay không.

Các nguyên nhân thường gặp:

- Deployment chưa được GitOps sync.
- Pod cũ vẫn Ready trong rolling update.
- Image tag bị ghi đè trong registry.
- Một node không pull được image mới và Pod đang dùng image cũ.
- CI build từ dirty workspace hoặc commit khác.
- GitOps repo trỏ digest đúng nhưng values overlay khác môi trường.
- Admission policy hoặc image pull error khiến Pod mới không tạo được.
- Một controller khác ghi đè image hoặc Pod template.
- Runtime imageID hiển thị child manifest digest của multi-arch image.

## 24. Lệnh điều tra end-to-end

~~~~bash
# Source repository: lấy commit và trạng thái working tree
git rev-parse HEAD
git status --short

# Kubernetes: desired image trong Deployment
kubectl get deployment payments-api -n payments-prod \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="api")].image}'

# Kubernetes: rollout history
kubectl rollout history deployment/payments-api -n payments-prod

# Kubernetes: ReplicaSet revisions
kubectl get replicasets -n payments-prod -l app=payments-api

# Kubernetes: image spec và runtime imageID của từng Pod
kubectl get pods -n payments-prod -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'

# Kubernetes: annotations và template metadata
kubectl get deployment payments-api -n payments-prod -o yaml

# Kubernetes: trạng thái rollout và events
kubectl rollout status deployment/payments-api -n payments-prod
kubectl get events -n payments-prod --sort-by=.lastTimestamp

# Argo CD hoặc Flux: chỉ chạy CLI tương ứng nếu được cài
argocd app get payments-prod
flux get kustomizations -A
~~~~

Các lệnh Git chạy trong source repository. Các lệnh kubectl cần context và quyền phù hợp; xác nhận đúng cluster trước khi đọc hoặc thao tác production. Lệnh Argo CD/Flux là tùy chọn theo công cụ GitOps đang dùng.

## 25. Bảo đảm tính toàn vẹn của chuỗi truy vết

Chuỗi truy vết có thể bị làm sai nếu metadata do người dùng tự khai báo mà không có xác minh. Cần:

- Ký image digest và provenance bằng identity của builder được tin cậy.
- Bảo vệ pipeline definition và quyền sửa workflow.
- Dùng protected branch/review cho source và GitOps repository.
- Lưu artifact bằng digest và registry retention phù hợp.
- Xác minh signature/provenance trước khi admission cho phép deploy.
- Audit thay đổi Deployment, ConfigMap, Secret reference và RoleBinding.
- Bảo vệ release record khỏi sửa/xóa trái phép.
- Đồng bộ thời gian giữa Git, CI, registry, cluster và observability.
- Đảm bảo quyền truy cập log/audit không cho người phát hành xóa bằng chứng.

Metadata trong annotation là thông tin tiện tra cứu, không phải bằng chứng mật mã. Để chứng minh nguồn gốc, cần signature/attestation được xác minh theo trust policy.

## 26. Kiểm thử traceability trong pipeline

Mỗi release nên có kiểm thử xác minh chuỗi:

1. Commit SHA trong pipeline trùng commit được phê duyệt.
2. Build record chỉ ra builder identity và workflow đúng.
3. Image digest trong registry trùng digest pipeline xuất ra.
4. SBOM và provenance tham chiếu đúng digest.
5. Signature được xác minh bằng trust root mong đợi.
6. GitOps config commit trỏ đúng digest.
7. Controller báo đã sync đúng config revision.
8. Deployment Pod template có source/build/release/config metadata.
9. Pod runtime imageID tương ứng image digest đã phát hành.
10. Synthetic request/trace chứng minh phiên bản mới đang phục vụ.

Nếu bất kỳ bước nào không có bằng chứng, release nên được đánh dấu chưa đủ traceability và xử lý theo chính sách trước khi mở rộng production traffic.

## 27. Các anti-pattern phổ biến

| Anti-pattern | Rủi ro | Cách xử lý |
|---|---|---|
| Chỉ dùng tag mutable như latest | Không biết chính xác nội dung image | Pin digest |
| Rebuild image ở mỗi môi trường | Artifact khác nhau dù cùng source | Build một lần, promote cùng digest |
| Chỉ ghi application version | Không truy ra commit hoặc build | Lưu commit SHA, build ID và digest |
| Coi Deployment revision là Git commit | Liên kết source sai | Lưu source/config revision riêng |
| Không lưu GitOps sync revision | Không biết config nào được áp dụng | Thu thập revision từ controller |
| Chỉ kiểm tra Deployment spec | Pod cũ có thể vẫn đang phục vụ | Kiểm tra ReplicaSet, Pod imageID và traffic |
| Đưa Secret vào annotation/log | Lộ credential | Chỉ lưu reference/version ID an toàn |
| Tin metadata do người dùng khai báo | Không chứng minh được nguồn gốc | Dùng signed provenance và admission verification |
| CI và GitOps cùng sửa live object | Drift và reconcile loop | GitOps là nguồn desired state |
| Không lưu SBOM/provenance | Khó đánh giá rủi ro dependency | Tạo và giữ artifact gắn với digest |
| Không lưu config revision | Rollback image nhưng giữ config không tương thích | Rollback image và config theo release record |

## 28. Checklist cho một release có thể truy vết

**Source và build**

- Repository và commit SHA đầy đủ đã được ghi?
- Working tree sạch và submodule revision xác định?
- Build ID, builder identity và pipeline definition được lưu?
- Test/scan report liên kết tới commit và artifact?

**Artifact**

- Image được tham chiếu bằng digest?
- Tag có immutable policy hoặc không được dùng làm định danh duy nhất?
- OCI labels có source/revision/version phù hợp?
- SBOM và provenance được tạo và liên kết với digest?
- Signature được ký và xác minh theo trust policy?

**Configuration và deployment**

- Config repo commit, chart version và overlay được ghi?
- GitOps controller sync đúng revision?
- Deployment/Pod template mang release metadata?
- Pod image spec và runtime imageID đã được đối chiếu?
- Mọi replica và sidecar/init container đều đúng phiên bản?

**Runtime và vận hành**

- Rollout hoàn tất và Pod Ready?
- Service/EndpointSlice/traffic route tới Pod đúng?
- Logs/traces/metrics có release metadata?
- Rollback có image digest và config revision tương ứng?
- Release record không chứa Secret và có thể audit?

## 29. Những điểm cần nắm vững

- Truy vết release phải nối source commit, build run, image digest, config commit, GitOps sync, Deployment revision, Pod và runtime imageID.
- Commit SHA, application version, build ID, image tag, image digest và Deployment revision là các định danh khác nhau.
- Image tag có thể thay đổi; digest là định danh nội dung phù hợp để promote giữa môi trường.
- Multi-architecture image có thể có index digest và manifest digest riêng; cần hiểu khi so sánh imageID.
- SBOM mô tả thành phần artifact; provenance mô tả nguồn và quy trình build; signature xác minh trust.
- GitOps config revision độc lập với source revision và phải được lưu riêng.
- Deployment revision không phải source commit; runtime imageID và traffic observation mới giúp xác minh Pod thực tế.
- Annotation hỗ trợ tra cứu nhưng không thay thế signed attestation.
- Rollback cần xem xét image, config, Secret reference, feature flag và database migration.
- Traceability cần được kiểm thử tự động trong pipeline và kiểm chứng bằng runtime evidence.

Một release chỉ thực sự truy vết được khi đội vận hành có thể đi từ một request hoặc Pod đang chạy ngược về image digest, build pipeline, source commit và cấu hình đã áp dụng, đồng thời chứng minh các bằng chứng đó thuộc cùng một release.
