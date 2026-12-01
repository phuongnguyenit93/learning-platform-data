# Thiết kế luồng build, kiểm thử, xuất bản image và cập nhật kho GitOps

Một luồng CI tích hợp Argo CD cần nối được mã nguồn đã kiểm thử với image cụ thể, thay đổi GitOps và kết quả triển khai. CI tạo artifact và đề xuất desired state; Argo CD đọc desired state đó rồi đối soát với Kubernetes. Hai phần phối hợp qua Git và registry, không cần dùng chung toàn bộ credential.

Trong module **DEVOPS_ARGO_CD**, Git là nguồn trạng thái mong muốn. Vì vậy thiết kế cần chỉ rõ commit nào tạo image, digest nào được kiểm chứng, file môi trường nào được cập nhật và Application nào tiếp nhận thay đổi. Build xanh hoặc push image thành công chưa chứng minh ứng dụng đã triển khai và khỏe trên cluster.

Bài học dùng một ứng dụng HTTP nhỏ đóng gói bằng BusyBox và một repo GitOps riêng với Kustomize. Các URL, registry, danh tính và dữ liệu placeholder là minh họa, cần thay bằng môi trường lab thực tế. Các lệnh CI dùng Bash trên runner Linux có Docker/Buildx; không trộn với cú pháp PowerShell của máy vận hành.

## 1. Phân chia trách nhiệm CI và Argo CD

| Thành phần | Trách nhiệm | Quyền không nhất thiết cần |
|---|---|---|
| CI kiểm tra mã | Kiểm tra source, unit/integration test phù hợp | Ghi Kubernetes production |
| CI build/publish | Tạo image và đẩy candidate vào registry | Quản trị Argo CD hoặc cluster |
| CI cập nhật GitOps | Đổi tham chiếu artifact, render, tạo PR | Token sync mọi Application |
| Người/rule review | Chấp nhận thay đổi vào nguồn môi trường | Credential push image nếu không cần |
| Argo CD | Đọc Git, render, diff, sync và quan sát resource | Quyền push image hoặc ghi ngược source repo |
| Hệ thống quan sát triển khai | Xác nhận revision/artifact và tín hiệu phục vụ | Quyền sửa desired state chỉ để đọc kết quả |

Tài liệu [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/) mô tả các bước build/publish image và cập nhật manifest. Nếu Application bật auto-sync, CI không cần gọi Argo CD API chỉ để yêu cầu sync sau mỗi commit.

Mô hình này giúp giữ thông tin triển khai trong Git và giảm credential cluster trong runner build. Tuy nhiên, quyền ghi repo GitOps vẫn có ảnh hưởng triển khai, nên phải giới hạn người/bot, nhánh, review và phạm vi thay đổi theo chính sách môi trường.

## 2. Thiết kế chuỗi bằng chứng từ source tới workload

```mermaid
flowchart LR
    S[Source commit] --> T[Kiểm thử source]
    T --> B[Build image một lần]
    B --> R[Registry: image digest]
    R --> I[Kiểm chứng image theo digest]
    I --> P[PR cập nhật repo GitOps]
    P --> M[Merge desired config]
    M --> A[Argo CD render và sync]
    A --> H[Workload và kiểm tra phục vụ]
```

Ghi lại tối thiểu bốn định danh:

| Định danh | Ví dụ | Vì sao cần |
|---|---|---|
| Source SHA | Commit của repo ứng dụng | Biết source nào được build |
| Image digest | `sha256:...` | Biết nội dung artifact được chọn |
| GitOps/config SHA | Commit thay tham chiếu môi trường | Biết desired state nào được triển khai |
| Argo CD operation/revision | Revision và thời điểm sync | Biết lần thực thi nào áp dụng desired state |

Source SHA và GitOps SHA thường khác nhau. Chúng thuộc hai repo và hai thời điểm khác nhau. Source commit cũng không thay thế image digest: build lại cùng source có thể tạo digest khác nếu dependency, base image hoặc môi trường build đã đổi.

Một hồ sơ CI có thể ghi source SHA, build/run ID, registry reference theo digest, test report và PR GitOps. Bước sau bổ sung GitOps SHA thực sau merge và kết quả triển khai. Không gắn nhãn “deployed” cho một job mới chỉ mở PR.

## 3. Chọn ranh giới repo và nguồn kích hoạt

Repo ứng dụng chứa source, Dockerfile và test. Repo GitOps chứa cấu hình môi trường và tham chiếu image đã chọn. Ví dụ:

```text
release-probe-source/
├── Dockerfile
├── app.sh
└── index.html

gitops-config/
├── applications/release-probe-dev.yaml
├── projects/release-probe-lab.yaml
└── apps/release-probe/
    ├── base/
    │   ├── kustomization.yaml
    │   ├── deployment.yaml
    │   └── service.yaml
    └── overlays/dev/
        └── kustomization.yaml
```

Tách repo giúp phân biệt thay mã và thay cấu hình, đồng thời thiết kế quyền/review riêng. Argo CD có hướng dẫn về sự phân chia này tại [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#separating-config-vs-source-code-repositories).

Monorepo vẫn có thể dùng nếu trigger, ownership và quyền được thiết kế rõ. Tránh vòng lặp: bot cập nhật manifest → kích hoạt build source → bot tạo commit manifest mới → tiếp tục build vô hạn. Chỉ kích hoạt build khi phần source liên quan thay đổi hoặc có yêu cầu build hợp lệ; job kiểm tra GitOps chỉ render/validate, không mặc định build lại image.

PR từ nguồn không đáng tin cậy có thể chạy kiểm tra không đặc quyền, nhưng không nên nhận credential push registry/GitOps chỉ vì cùng repo có workflow release. Tách event và miền tin cậy trước khi cấp secret cho job.

## 4. Image cần được định danh bất biến

Một tag như `latest` hoặc `dev` có thể đổi nội dung mà Git không đổi. Để trace và quay lui rõ hơn, ghi digest trong desired state. Tag vẫn hữu ích để tra cứu, nhưng digest mới xác định nội dung manifest/index đã xuất bản.

Ví dụ tên tag cho mỗi lần build:

```text
registry.example.com/commerce/release-probe:git-<SOURCE_SHA>-<CI_RUN_ID>
```

Run ID cần phân biệt các lần thực thi theo chính sách của nền tảng CI. Nếu re-run dùng lại cùng run ID, chọn thêm attempt hoặc quy tắc chống ghi đè phù hợp. Không cho rằng source SHA luôn tương ứng duy nhất một digest nếu pipeline cho phép rebuild.

Image đa nền tảng có thể có digest của index và digest riêng cho manifest theo kiến trúc. Chọn loại reference được dùng để deploy/test và ghi rõ phạm vi kiểm thử. Ví dụ lab giới hạn `linux/amd64` với runner hỗ trợ kiến trúc đó, không tự chứng minh các nền tảng khác đã chạy tốt.

Khóa dependency/base image phù hợp nhu cầu tái lập. Việc gắn source SHA vào tag không tự làm một base tag bên ngoài bất biến. Giữ artifact đã chọn qua các môi trường thay vì build lại riêng cho dev/staging/prod rồi xem đó là cùng bản.

## 5. Đặt kiểm thử trước đúng quyết định publish và promotion

Có nhiều loại kiểm thử với vị trí khác nhau:

| Bước | Kiểm tra | Nếu fail |
|---|---|---|
| Trước build release | Source lint/unit test và kiểm tra phụ thuộc theo dự án | Không tạo release candidate đủ điều kiện |
| Trong build | Compile/package và build checks | Không có artifact thành công để publish |
| Trên image | Self-test, scan hoặc kiểm tra runtime phù hợp | Không cập nhật desired state tới image đó |
| Trên GitOps diff | Render/schema/policy, đích triển khai và thay đổi resource | Không merge cấu hình môi trường |
| Sau triển khai | Rollout/health và smoke test dịch vụ | Giữ promotion sau, xử lý lỗi theo runbook |

Một image có thể được push vào vùng candidate trước kiểm thử container theo digest, để test đúng artifact từ registry. Điều đó không có nghĩa candidate đã được phép triển khai. Nếu registry là nơi lưu artifact test, cổng phải chặn cập nhật GitOps khi test fail và có chính sách dọn candidate phù hợp.

Không kiểm thử image A rồi build lại image B để push mà không chứng minh chúng trùng nội dung. Nếu dùng phương án build/push một lần rồi test theo digest, giữ nguyên digest đó cho PR GitOps.

SBOM, provenance, chữ ký hoặc kết quả scan là các bằng chứng theo chính sách chuỗi cung ứng. Việc tạo chúng không tự làm Kubernetes từ chối artifact sai; cần cơ chế kiểm tra/enforcement tương ứng nếu hệ thống yêu cầu.

## 6. Lab source: HTTP image nhỏ có self-test

`index.html` chỉ chứa một dòng:

```text
release-probe
```

`app.sh`:

```sh
#!/bin/sh
set -eu

case "${1:-serve}" in
  --self-test)
    test -s /www/index.html
    grep -qx 'release-probe' /www/index.html
    ;;
  serve)
    exec httpd -f -p 8080 -h /www
    ;;
  *)
    echo 'Unsupported command' >&2
    exit 2
    ;;
esac
```

`Dockerfile`:

```dockerfile
FROM busybox:1.37.0
ARG SOURCE_SHA
LABEL org.opencontainers.image.revision=$SOURCE_SHA
COPY app.sh /app.sh
COPY index.html /www/index.html
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/bin/sh", "/app.sh"]
CMD ["serve"]
```

Bản lab dùng base version cụ thể để dễ thực hành; với pipeline thật, chọn/pin base digest đã được kiểm chứng theo chính sách. Label revision là dữ liệu truy vết, không phải một attestation tự xác minh được.

HTTP server đọc file đã đóng gói và dùng cổng 8080 nên không cần chạy root để mở cổng thấp. Self-test kiểm tra dữ liệu tĩnh trong image; nó chỉ là test nhỏ của demo, không thay test nghiệp vụ cho dịch vụ thật.

## 7. Build, publish và kiểm chứng cùng một digest

Giả định runner Linux có Docker Buildx, Git và `jq`; builder/registry login được chuẩn bị bằng cơ chế CI an toàn. Không đưa password vào Dockerfile, build ARG hoặc log. Biến `IMAGE_REPO` không chứa tag; các giá trị phải do cấu hình trusted của pipeline cung cấp.

```bash
set -euo pipefail

SOURCE_SHA=$(git rev-parse HEAD)
: "${CI_RUN_ID:?CI_RUN_ID must identify this build run}"
: "${IMAGE_REPO:?IMAGE_REPO must be configured}"

IMAGE_TAG="${IMAGE_REPO}:git-${SOURCE_SHA}-${CI_RUN_ID}"

sh -n app.sh
grep -qx 'release-probe' index.html

docker buildx build \
  --platform linux/amd64 \
  --build-arg "SOURCE_SHA=$SOURCE_SHA" \
  --tag "$IMAGE_TAG" \
  --metadata-file build-metadata.json \
  --push .

IMAGE_DIGEST=$(jq -er '."containerimage.digest"' build-metadata.json)
[[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
IMMUTABLE_REF="${IMAGE_REPO}@${IMAGE_DIGEST}"

docker pull "$IMMUTABLE_REF"
docker run --rm "$IMMUTABLE_REF" --self-test
```

Script chỉ đi tiếp khi các lệnh thành công. Image đã được xuất bản dưới dạng candidate trước self-test cuối; nếu test fail, không chạy bước cập nhật GitOps. Bước test dùng reference từ registry theo digest, không chỉ tên tag hoặc một image cũ còn trong cache local.

Buildx metadata phân biệt digest image với digest config. Ví dụ dùng `containerimage.digest`, không lấy nhầm `containerimage.config.digest` làm reference deploy. Tham khảo [Buildx metadata file](https://docs.docker.com/reference/cli/docker/buildx/build/#metadata-file).

Lưu `SOURCE_SHA`, `CI_RUN_ID`, `IMAGE_DIGEST` và `IMMUTABLE_REF` thành output/artifact không nhạy cảm để job cập nhật GitOps nhận đúng giá trị. Nếu tách job/runner, không giả định biến shell hoặc Docker cache tự tồn tại ở job sau. Truyền output theo cơ chế artifact/job output của nền tảng CI và kiểm tra lại định dạng.

## 8. Repo GitOps: Deployment, Service và overlay image

`apps/release-probe/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: release-probe
spec:
  replicas: 1
  selector:
    matchLabels:
      app: release-probe
  template:
    metadata:
      labels:
        app: release-probe
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: release-probe:bootstrap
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
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: [ALL]
```

`release-probe:bootstrap` là tên image logic để transformer thay thế; không sync overlay khi còn trỏ placeholder này. Image lab chỉ đọc file và mở cổng 8080, phù hợp cấu hình không cần ghi root filesystem. Điều chỉnh theo policy cluster và ứng dụng thật khi dùng ngoài demo.

`apps/release-probe/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: release-probe
spec:
  selector:
    app: release-probe
  ports:
    - name: http
      port: 80
      targetPort: http
```

`apps/release-probe/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

Overlay khởi đầu `apps/release-probe/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
```

CI sẽ thêm/cập nhật trường `images` của overlay bằng reference đã kiểm chứng. Một kết quả minh họa sau chỉnh sửa có thể là:

```yaml
images:
  - name: release-probe
    newName: registry.example.com/commerce/release-probe
    digest: sha256:<DIGEST_64_KY_TU_HEX_THUC>
```

Thay bằng digest thật, không apply placeholder. Kustomize hỗ trợ thay image name/tag/digest qua transformer; cần kiểm tra output render để bảo đảm đúng container nhận thay đổi. Xem [Kustomize images](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/images/).

Không dùng tìm-thay text không giới hạn trên toàn repo để cập nhật image: có thể đổi nhầm container khác, môi trường khác hoặc annotation. Chọn rõ path môi trường và tên image logic mà pipeline sở hữu.

## 9. Cập nhật repo GitOps bằng thay đổi nhỏ có thể review

Giả định job cập nhật nhận được `SOURCE_SHA`, `CI_RUN_ID`, `IMMUTABLE_REF` từ job artifact đã thành công; có Git, Kustomize đúng phiên bản và credential GitOps qua cơ chế không nhúng token vào URL.

Ví dụ trên runner/job có thư mục làm việc mới:

```bash
set -euo pipefail

: "${SOURCE_SHA:?SOURCE_SHA is required}"
: "${CI_RUN_ID:?CI_RUN_ID is required}"
: "${IMMUTABLE_REF:?IMMUTABLE_REF is required}"
: "${GITOPS_URL:?GITOPS_URL is required}"

[[ "$SOURCE_SHA" =~ ^[0-9a-f]{40,64}$ ]]
[[ "$CI_RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]]
[[ "$IMMUTABLE_REF" =~ @sha256:[0-9a-f]{64}$ ]]

GITOPS_DIR="$PWD/gitops-config"
git clone --branch main --single-branch "$GITOPS_URL" "$GITOPS_DIR"
cd "$GITOPS_DIR"
PROMOTION_BRANCH="ci/release-probe-${SOURCE_SHA:0:12}-${CI_RUN_ID}"
git switch -c "$PROMOTION_BRANCH"

(
  cd apps/release-probe/overlays/dev
  kustomize edit set image "release-probe=$IMMUTABLE_REF"
)

kustomize build apps/release-probe/overlays/dev > rendered-dev.yaml

if git diff --quiet -- apps/release-probe/overlays/dev/kustomization.yaml; then
  printf '%s\n' 'Desired image reference is already present'
  exit 0
fi

git diff -- apps/release-probe/overlays/dev/kustomization.yaml
git add -- apps/release-probe/overlays/dev/kustomization.yaml
git config user.name 'gitops-ci'
git config user.email 'gitops-ci@example.invalid'
git commit -m "release-probe: promote source $SOURCE_SHA"
git push -u origin "$PROMOTION_BRANCH"
```

Danh tính commit/email và branch policy là ví dụ cần thay theo tổ chức. Script chưa tự merge hoặc gọi Argo CD sync. Sau khi branch được push, adapter của nền tảng CI/Git tạo hoặc cập nhật PR với base đúng, source SHA, image digest, test report và diff môi trường.

Kiểm tra digest đầy đủ có thuộc image repository được phép, không chỉ có cú pháp `@sha256`. Giá trị immutable ref phải lấy từ job tin cậy; regex là kiểm tra định dạng, không phải chứng minh nguồn gốc artifact hoặc quyền phê duyệt.

`rendered-dev.yaml` là output kiểm tra trên runner, không được add trong ví dụ. Kiểm tra schema/policy trên output bằng công cụ đã chọn và pin phù hợp. Nếu render có dữ liệu nhạy cảm, bảo vệ artifact/log tương ứng; không mặc định đưa toàn bộ output vào PR công khai.

PR chỉ nên thay file pipeline được giao. Nếu có diff ở project, destination, RBAC hoặc cấu hình môi trường khác, coi đó là thay đổi ngoài phạm vi và yêu cầu xử lý đúng luồng review.

## 10. Argo CD tiếp nhận desired state từ Git

Trong lab, nền tảng tạo namespace `release-probe-dev` trước. Cluster có quyền pull image đã publish; nếu registry riêng, chuẩn bị image pull credential qua cơ chế cluster, không chép credential push của CI vào Pod.

Project `projects/release-probe-lab.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: release-probe-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/gitops-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: release-probe-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Service
    - group: ""
      kind: Pod
```

Application `applications/release-probe-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: release-probe-dev
  namespace: argocd
spec:
  project: release-probe-lab
  source:
    repoURL: https://git.example.com/platform/gitops-config.git
    targetRevision: main
    path: apps/release-probe/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: release-probe-dev
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

Thay repo/destination phù hợp. Bản lab dùng cluster local; cluster từ xa phải được đăng ký với credential đúng quyền. Trước khi tạo Application, bảo đảm overlay trên `main` đã có immutable image reference thật, không còn placeholder `release-probe:bootstrap`.

Baseline auto-sync dùng cho dev lab, chưa auto-prune để không biến việc bỏ resource thành xóa tự động ngoài bài thực hành. Production có thể dùng mô hình khác với PR approval, sync window hoặc bước sync được kiểm soát.

Khi PR GitOps được merge, Application theo `main` sẽ nhận thay đổi qua cơ chế refresh/poll/webhook của bản cài. Webhook có thể giúp phản hồi nhanh hơn, nhưng không thay source of truth hoặc tạo quyền triển khai khác. Không gắn một thời gian cố định làm cam kết mọi hệ thống sẽ sync xong trong khoảng đó.

## 11. Quyền CI, registry, GitOps và cluster phải được tách rõ

| Danh tính | Quyền cần trong thiết kế | Tránh cấp theo thói quen |
|---|---|---|
| Job kiểm tra PR source | Đọc source và tài nguyên test cần thiết | Credential production hoặc push GitOps |
| Job build/publish tin cậy | Push image repository được giao | Quyền quản trị registry toàn tổ chức |
| Bot GitOps | Tạo branch/PR hoặc cập nhật repo theo policy | Bypass review/force push production |
| Argo CD | Đọc Git/registry metadata khi cần, quyền đích phù hợp | Token push registry của CI |
| Observer triển khai | Đọc trạng thái Application và tín hiệu phục vụ | Update project/cluster hoặc sync mọi ứng dụng |

Credential ghi repo thường được cấp ở cấp repository theo khả năng provider; đừng nói một token repo-write tự là ACL chỉ cho một path YAML. Phạm vi file còn cần được kiểm tra bằng workflow, review và rule bảo vệ phù hợp.

Dùng cơ chế credential ngắn hạn hoặc danh tính workload khi hạ tầng hỗ trợ; nếu dùng secret tĩnh, cần owner, rotation và quyền hẹp. Không nhúng token vào Git URL, Dockerfile, build argument hoặc dòng log. Không bật trace shell chứa secret để debug đăng nhập.

Với nền tảng như GitHub Actions, kiểm soát code không đáng tin cậy, quyền token và dependency/action được dùng trong workflow. Nếu pin action/tool theo revision, có quy trình cập nhật và review. Tham khảo [Secure use](https://docs.github.com/en/actions/reference/security/secure-use).

Các job build/test có thể thực thi code từ source; coi đó là miền thực thi cần được phân loại trước khi cấp credential. Một PR sửa script test không nên tự có khả năng lấy token promotion chỉ vì test chạy trong cùng repo.

## 12. Xử lý job đồng thời, retry và candidate cũ

Giả sử commit A chạy chậm, commit B mới hơn build nhanh và đã được đưa vào GitOps. Nếu job A hoàn tất sau rồi cập nhật overlay về image A, pipeline có thể làm môi trường lùi về candidate cũ ngoài ý định.

Cần chọn một chính sách rõ:

- Tuần tự hóa promotion theo ứng dụng/môi trường.
- Hoặc kiểm tra candidate còn phù hợp với source ref/chính sách promotion trước merge.
- Hoặc quản lý hàng đợi release có thứ tự và cho phép rollback như một quyết định riêng.

Không so sánh thứ tự thời gian bằng cách so chuỗi SHA. Nếu dùng quan hệ commit, cần Git graph và source history phù hợp; nếu dùng release sequence, đó phải là dữ liệu được hệ thống tin cậy quản lý. Việc A có run ID nhỏ hơn hay job kết thúc muộn hơn cũng chưa tự nói A là release nên triển khai.

Khi branch GitOps đã thay đổi, cập nhật PR/base và chạy lại render/check cần thiết. Không force push nhánh môi trường để giải quyết conflict. Nếu có thay đổi sau approval, áp dụng lại yêu cầu review theo policy đã chọn.

Retry cần có tính lặp lại: cùng artifact/môi trường đã được chọn thì không tạo các commit giống nhau vô hạn. Ví dụ script có no-change check ở mức file. Nhưng trước khi tạo PR mới, còn cần tra PR/candidate đã có theo source/digest/release ID; một script chạy lại từ đầu có thể gặp branch đã tồn tại hoặc tạo PR trùng.

Image publish thành công nhưng PR thất bại là trạng thái artifact chưa được chọn để triển khai, không phải deployment thất bại cần rollback cluster. Giữ candidate để retry promotion hoặc dọn theo retention policy. Đừng xóa artifact đang được môi trường khác tham chiếu chỉ vì job của một môi trường thất bại.

## 13. Xác minh triển khai bằng revision, image và tín hiệu phục vụ

Sau merge GitOps, một người/observer được giao quyền có thể kiểm tra:

```bash
argocd app get release-probe-dev --refresh
argocd app diff release-probe-dev
argocd app wait release-probe-dev --sync --health --timeout 180
kubectl --context management -n release-probe-dev rollout status \
  deployment/release-probe --timeout=180s
kubectl --context management -n release-probe-dev get deployment release-probe \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
```

Đây là thao tác của miền quan sát/vận hành đã có quyền, không phải yêu cầu mọi runner build phải nhận kubeconfig. Nếu CI cần chờ kết quả triển khai, có thể dùng danh tính đọc Application phù hợp ở bước observer riêng; auto-sync không yêu cầu cấp thêm quyền sync chỉ để đọc trạng thái.

Đối chiếu GitOps revision đã merge và immutable ref mong đợi với spec workload. Kiểm tra Pod đang chạy/ready và image thực theo cách biểu diễn của runtime khi cần; spec template đổi chưa chứng minh tất cả Pod đã rollout.

Với HTTP lab, người vận hành có thể port-forward Service để thử endpoint từ máy được phép:

```bash
kubectl --context management -n release-probe-dev port-forward service/release-probe 8080:80
```

Trong terminal khác, gọi `http://127.0.0.1:8080/`; kỳ vọng nội dung `release-probe`. Port-forward chỉ là đường kiểm tra lab, không thay phép thử DNS/Ingress/load balancer thật của production.

Các mốc nên được báo riêng:

```text
BUILT → PUSHED → IMAGE_VERIFIED → CONFIG_PR_OPENED
      → CONFIG_MERGED → SYNCED → HEALTHY → SERVICE_CHECK_PASSED
```

Một lần wait hết timeout cần được phân loại theo trạng thái thực, không tự coi là đã deploy hoặc tự rollback. Với ứng dụng thật, tiêu chí health/smoke/quan sát nghiệp vụ cần được owner định nghĩa rõ.

## 14. Chẩn đoán lỗi và thiết kế khôi phục

| Giai đoạn lỗi | Trạng thái thực có thể có | Việc xử lý phù hợp |
|---|---|---|
| Source test fail | Chưa có candidate đủ điều kiện | Sửa source/test, không cập nhật GitOps |
| Build fail | Không có image build thành công | Đọc dependency/cache/build log phù hợp |
| Push fail | Image local/build output có thể có, registry chưa có reference dùng được | Retry publish theo chính sách, không đoán digest |
| Self-test/scan image fail | Candidate đã có trong registry nhưng chưa đủ điều kiện | Chặn promotion, ghi bằng chứng và xử lý candidate |
| GitOps render/policy fail | Chưa có config merge hợp lệ | Sửa đúng overlay/đầu vào và review lại |
| PR/push conflict | Artifact còn, desired config chưa cập nhật | Cập nhật base, xử lý thứ tự candidate, không force branch môi trường |
| Argo CD không nhận config | GitOps đã merge nhưng source/ref/refresh/credential có vấn đề | Kiểm tra đúng Application và source revision |
| ImagePullBackOff | Desired image đã tới cluster nhưng pull thất bại | Digest/repository, registry network và pull credential đích |
| Pod không Ready | Image đã chạy nhưng workload chưa đạt probe/điều kiện | Đọc event/log và cấu hình runtime |
| Healthy nhưng kiểm tra phục vụ fail | Health check chưa bao phủ lỗi | Dừng promotion sau và xử lý theo runbook |

Khi cần rollback lâu dài, cập nhật desired image reference ở repo GitOps sang digest đã kiểm chứng hoặc tạo thay đổi sửa tiến. Giữ artifact cũ theo retention đủ cho nhu cầu khôi phục; revert Git không lấy lại image đã bị registry xóa.

Không rebuild source cũ rồi khẳng định đó là cùng image cũ nếu không có bằng chứng digest. Build lại có thể khác do base/dependency/môi trường. Nếu cần artifact cũ, dùng đúng digest còn được lưu và vẫn phù hợp với dữ liệu runtime hiện tại.

Với database migration hoặc tác dụng ngoài Kubernetes, quay lại image không tự khôi phục dữ liệu. Luồng release cần kế hoạch tương thích/khôi phục hoặc sửa tiến theo loại thay đổi.

## 15. Hoàn thành lab và đánh giá luồng CI

Lab nên chứng minh đủ các tình huống:

1. Source test thành công, build/publish một candidate và lấy được digest thật.
2. Self-test trên đúng reference từ registry thành công trước khi cập nhật GitOps.
3. Một PR nhỏ chỉ thay image của overlay dev và qua render/review tương ứng.
4. Merge làm Argo CD nhận GitOps SHA mới và triển khai đúng immutable ref.
5. Deployment Ready và HTTP lab trả đúng nội dung.
6. Khi test fail, pipeline không tạo promotion đủ điều kiện dù candidate có thể đã được publish.
7. Khi hai candidate chạy đồng thời, job cũ không tự ghi đè bản mới ngoài chính sách.
8. Retry không tạo vô hạn commit/PR giống nhau và có thể truy lại artifact đã dùng.

Lưu source SHA, digest, CI run/test report, GitOps PR/SHA, Application operation và kết quả quan sát. Không trộn credential vào hồ sơ bằng chứng.

Một thiết kế tốt cho phép thay công cụ CI mà vẫn giữ hợp đồng giữa các bước: kiểm thử đúng input, publish artifact có định danh rõ, cập nhật desired state bằng thay đổi có thể review, rồi xác nhận kết quả thực ở cluster. Khi hợp đồng đó rõ ràng, CI và Argo CD phối hợp được mà không cần chia sẻ một tài khoản quản trị cho toàn bộ chuỗi phân phối.