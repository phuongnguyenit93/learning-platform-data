# Tạo môi trường xem trước bằng Pull Request generator

## Mục tiêu và tình huống mở đầu

Khi một pull request thay đổi giao diện hoặc cấu hình triển khai, reviewer thường cần xem ứng dụng chạy trước khi merge. Dùng chung một môi trường test cho mọi nhánh dễ gây ghi đè: người thử PR này có thể đang nhìn phiên bản của PR khác.

Pull Request generator giúp ApplicationSet phát hiện các PR phù hợp và sinh một Application cho mỗi PR. Mỗi Application có thể trỏ tới commit của PR và triển khai vào một namespace riêng. Khi PR không còn thỏa điều kiện, tập Application được sinh sẽ thay đổi theo policy quản lý.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: dùng Git làm nguồn trạng thái mong muốn, Argo CD phân phối ứng dụng Kubernetes và đối soát với cluster. Mục tiêu là tạo preview có định danh rõ, kiểm tra đúng commit và dọn được tài nguyên khi vòng đời PR kết thúc.

Sau bài học, người học có thể:

- Giải thích vai trò của PR generator, CI và application controller.
- Chọn PR bằng label và filter theo đúng ngữ nghĩa.
- Đặt tên Application/namespace ổn định theo số PR.
- Dùng `head_sha` để xác định commit source được triển khai.
- Tách credential SCM API, credential Git và credential cluster.
- Thực hành tạo, cập nhật, xem và dọn một preview lab.
- Nhận diện rủi ro từ fork, mã chưa tin cậy, dữ liệu thật và cleanup.
- Chẩn đoán lỗi ở đúng tầng thay vì coi mọi môi trường chưa sẵn sàng là lỗi generator.

Các manifest, URL và kết quả kỳ vọng trong bài phục vụ môi trường lab. Bài không khẳng định đã tạo PR hoặc chạy các lệnh trên một hệ thống cụ thể.

## 1. PR generator làm gì trong chuỗi preview?

### 1.1. Phát hiện PR và tạo tham số

PR generator gọi API của SCM provider để lấy các PR/MR phù hợp với cấu hình. Các tham số như số PR, branch và head SHA được đưa vào template ApplicationSet.

~~~mermaid
flowchart TB
    A[Pull request và metadata SCM] --> B[PR generator]
    B --> C[Tham số number, branch, head_sha]
    C --> D[Template ApplicationSet]
    D --> E[Application của PR]
    E --> F[Argo CD đọc source]
    F --> G[Sync vào vùng preview]
    H[CI build và kiểm tra] --> I[Artifact hoặc image]
    I --> G
~~~

Generator phát hiện PR. Nó không tự build image, chạy unit test, tạo database hay chứng minh ứng dụng đã sẵn sàng. [Pull Request generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/).

### 1.2. Tách ba kết quả

| Kết quả | Bằng chứng cần xem |
|---|---|
| PR được chọn | Danh sách PR/metadata và output generator |
| Application được sinh đúng | Tên, project, source SHA và destination của child |
| Preview hoạt động | Sync, health, workload, nội dung ứng dụng và đường truy cập |

Có Application chưa đồng nghĩa có preview chạy được. Có Deployment Ready cũng chưa chắc ứng dụng đang dùng artifact đúng commit nếu image được chọn độc lập với source manifest.

### 1.3. Preview không phải deployment production thu nhỏ một cách tự động

Môi trường preview cần phạm vi riêng về dữ liệu, danh tính và tài nguyên. Không sao chép toàn bộ secret production hoặc dùng chung database ghi được chỉ để preview giống thật hơn.

Một namespace riêng giúp tách tên tài nguyên, nhưng không tự tạo ranh giới đủ cho mọi loại mã không tin cậy. Credential, admission, Pod policy, network và các dịch vụ ngoài cluster vẫn cần được thiết kế.

## 2. Hợp đồng vòng đời của preview

Một mô hình cơ bản:

~~~text
PR mở và thỏa điều kiện
  → Có bộ tham số
  → Có Application mong muốn
  → Sync theo policy
  → Preview sẵn sàng nếu các bước triển khai thành công

PR có commit mới
  → head_sha thay đổi
  → Application giữ định danh, revision được cập nhật
  → Preview chuyển commit theo policy sync

PR đóng hoặc không còn thỏa điều kiện
  → Không còn Application đó trong tập sinh
  → Child được xử lý theo delete policy
  → Workload được xử lý theo finalizer/vòng đời
  → Namespace và dịch vụ ngoài được dọn theo owner riêng
~~~

Đây là hợp đồng cần kiểm chứng. Việc bỏ label có thể ảnh hưởng vòng đời tương tự PR không còn thuộc tập; nó không phải nút pause vô hại cho mọi cấu hình.

Cần quyết định từ đầu:

- Preview có tự sync không?
- Ai cho phép một PR tham gia preview?
- Commit mới có cần xét lại quyền tham gia không?
- Child có được xóa khi PR đóng không?
- Workload, namespace, PVC và tài nguyên ngoài cluster do ai dọn?
- Preview được giữ tối đa bao lâu nếu SCM hoặc cleanup lỗi?

## 3. Chọn PR bằng label và filter

### 3.1. Ví dụ GitHub

Bài dùng GitHub để minh họa. Các provider khác có field, state và credential riêng; không chép nguyên cấu hình GitHub sang GitLab rồi chỉ đổi tên khối.

Ví dụ:

~~~yaml
pullRequest:
  github:
    owner: example
    repo: preview-lab
    labels:
      - preview
  requeueAfterSeconds: 180
~~~

Với GitHub, label list chọn các PR có đủ nhãn được yêu cầu theo cơ chế tài liệu. Các phiên bản có thêm lựa chọn excluded labels cần được đối chiếu với CRD và controller trước khi dùng.

Nếu không đặt label/filter, tập PR được xem xét có thể rộng hơn ý định. Hãy xác định rõ nguồn PR đáng tin thay vì triển khai mọi PR công khai.

### 3.2. Điều kiện trong một filter và giữa nhiều filter

Ví dụ yêu cầu branch nguồn bắt đầu bằng preview/ và branch đích là main:

~~~yaml
filters:
  - branchMatch: '^preview/.*$'
    targetBranchMatch: '^main$'
~~~

Hai điều kiện trong cùng filter cần cùng thỏa. Nếu tách thành hai phần tử filter, có thể thành lựa chọn OR giữa các filter theo cơ chế được tài liệu mô tả:

~~~yaml
# Không tương đương với ví dụ phía trên
filters:
  - branchMatch: '^preview/.*$'
  - targetBranchMatch: '^main$'
~~~

Không copy một ví dụ nhiều dòng rồi mặc định tất cả điều kiện được AND toàn bộ.

Branch/title match là regex của cơ chế filter, không phải glob thư mục Git. Dùng anchor khi cần so khớp toàn bộ giá trị. Một title chứa từ được duyệt cũng không phải bằng chứng nội dung PR đã được phê duyệt.

### 3.3. Label là điều kiện tham gia, không tự là approval cho mọi commit

PR được gắn label preview rồi nhận commit mới có thể vẫn giữ label. Nếu môi trường tự sync theo head SHA, commit mới có thể được triển khai mà không có một lần chấp thuận nhãn mới.

Do đó, nếu label được dùng làm cổng cho mã chưa tin cậy, cần cơ chế xét lại theo **SHA cụ thể** hoặc quy trình đáng tin cậy tương ứng. Chỉ hạn chế ai gắn label chưa giải quyết đầy đủ vòng đời commit sau đó.

PR generator không mặc định chờ mọi CI check thành công chỉ vì repository có required checks để merge. Merge gate và preview deployment gate là hai việc khác nhau.

## 4. Chọn định danh và revision

### 4.1. Dùng số PR để giữ tên ổn định

Ví dụ:

~~~yaml
metadata:
  name: 'demo-pr-{{.number}}'
spec:
  destination:
    namespace: 'demo-pr-{{.number}}'
~~~

Khi PR 42 có commit mới, Application vẫn là demo-pr-42. Revision thay đổi thay vì tạo một Application mới cho mỗi commit.

Không nên đưa head SHA vào tên nếu mục tiêu là một môi trường được cập nhật liên tục cho mỗi PR. Mỗi SHA làm tên đổi có thể tạo nhiều tài nguyên mới và cleanup phức tạp.

Số PR chỉ duy nhất trong phạm vi repository/provider tương ứng. Nếu nhiều repository dùng chung hệ thống, thêm tiền tố ổn định đủ phân biệt.

### 4.2. Không dùng branch thô làm mọi loại tên

Branch có thể chứa dấu chéo, ký tự hoặc độ dài không phù hợp tên Kubernetes/hostname. PR generator có tham số slug theo khả năng phiên bản, nhưng chuẩn hóa có thể tạo trùng hoặc làm mất ý nghĩa.

Số PR cộng tiền tố repository thường dễ quản lý hơn cho namespace. Branch/title có thể giữ trong annotation để hỗ trợ quan sát, sau khi đánh giá dữ liệu được đưa vào metadata.

### 4.3. Head SHA xác định commit source

~~~yaml
source:
  targetRevision: '{{.head_sha}}'
~~~

Head SHA là commit đầu PR mà generator quan sát. Khi có push mới, nó thay đổi theo dữ liệu SCM.

Điều này giúp gắn source manifest với một commit cụ thể. Nó không chứng minh commit đó có build thành công hay image tag đã trỏ đúng artifact.

Với fork, repoURL và khả năng fetch SHA cần được kiểm chứng theo provider, cách Argo CD đọc repository và credential. Không mặc định một head SHA từ fork luôn fetch được qua repoURL của base repository trong mọi môi trường.

Bài lab giới hạn PR từ branch trong repository do nhóm kiểm soát. Hỗ trợ fork cần một thiết kế nguồn/credential và ranh giới tin cậy riêng.

## 5. Ba loại credential không thay thế nhau

| Credential | Mục đích |
|---|---|
| SCM API token hoặc GitHub App | Liệt kê PR và metadata qua API |
| Repository credential của Argo CD | Fetch Git/chart/source của Application |
| Cluster credential/danh tính triển khai | Tạo hoặc cập nhật tài nguyên Kubernetes |

SCM API token đọc được PR không đồng nghĩa repo-server fetch source riêng tư được. Repository clone được cũng không đồng nghĩa generator có quyền liệt kê PR.

Trong ví dụ:

~~~yaml
tokenRef:
  secretName: github-preview-token
  key: token
~~~

Secret đó phải được nền tảng cấp bằng cơ chế quản lý bí mật đã chọn trong phạm vi namespace/controller tương ứng. Không commit token thật vào Git hoặc đưa token vào URL.

Chọn quyền API tối thiểu phù hợp với provider và loại token; kiểm tra việc token hết hạn, bị thu hồi hoặc không còn truy cập được repository. Nếu dùng GitHub App, dùng field và định dạng Secret được phiên bản hỗ trợ, không khai báo đồng thời nhiều cơ chế rồi đoán cơ chế nào thắng.

Không có token có thể dẫn tới request anonymous, giới hạn tần suất thấp hơn và chỉ thấy nguồn công khai theo provider. Đây không phải cấu hình chung cho mọi preview riêng tư. [Repository credential của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 6. Lab: preview HTTP cho một PR nội bộ

### 6.1. Phạm vi và điều kiện

Dùng cluster lab không có dữ liệu production, Argo CD có ApplicationSet và một repository GitHub do nhóm kiểm soát.

Chuẩn bị:

- Repository thật thay example/preview-lab.
- Nhánh main và một branch preview/hello.
- ApplicationSet manifest nằm ở nguồn do nền tảng quản lý, không cho PR workload tự sửa nó.
- SCM API credential đọc PR nếu cần.
- Repository credential riêng nếu source là private.
- Context Kubernetes platform-lab và Argo CD context lab đúng môi trường.
- Cách tạo namespace preview bởi nền tảng.
- Project và admission hạn chế workload preview.
- Không có tài nguyên trùng tên của bài.

Lab bắt đầu với manual sync để người học kiểm tra Application đầu ra trước khi chạy workload. Auto-sync sẽ được xem xét ở bước riêng.

### 6.2. Source workload trong PR

Trong repository, đặt `preview/manifests/demo.yaml` gồm ba tài nguyên sau.

ConfigMap chứa trang preview:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: preview-page
data:
  index.html: |
    <!doctype html>
    <html lang="vi">
      <meta charset="utf-8">
      <title>PR preview lab</title>
      <h1>Preview của pull request</h1>
      <p>Nội dung này đến từ commit được Application chọn.</p>
    </html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: preview-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: preview-web
  template:
    metadata:
      labels:
        app: preview-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.37.0
          command:
            - httpd
            - -f
            - -p
            - "8080"
            - -h
            - /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: page
              mountPath: /www
              readOnly: true
      volumes:
        - name: page
          configMap:
            name: preview-page
---
apiVersion: v1
kind: Service
metadata:
  name: preview-web
spec:
  type: ClusterIP
  selector:
    app: preview-web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Các tài nguyên không ghi namespace; mỗi Application dùng namespace riêng theo thiết kế.

BusyBox httpd được dùng để phục vụ file tĩnh ở port không đặc quyền trong lab. Lựa chọn image/tag cần được môi trường chấp thuận và kiểm chứng; khi áp dụng thật, dùng artifact và cơ chế pin theo chính sách tổ chức. [Tham chiếu httpd của BusyBox](https://busybox.net/downloads/BusyBox.html).

Lab không build mã ứng dụng. Thay đổi trang HTML giúp quan sát source PR mà không phụ thuộc pipeline build riêng.

### 6.3. Mở PR và ghi lại số cùng SHA

Tạo PR từ preview/hello vào main trong repository lab. Đây là thao tác người học thực hiện trên hệ thống của mình, không phải yêu cầu agent gửi thông báo hay tạo PR trong bài.

Ghi:

~~~text
Repository:
PR number:
Head SHA:
Target branch:
Label preview:
Tác giả và loại nguồn: branch nội bộ đã kiểm soát
~~~

Giả sử PR number là 42 cho các lệnh minh họa tiếp theo. Thay bằng số thực tế; không tạo nhầm namespace dựa trên số ví dụ.

Chưa cần bật auto-sync hoặc gắn dữ liệu thật. Nền tảng chuẩn bị namespace dựa trên PR đã xác minh.

### 6.4. Nền tảng chuẩn bị namespace

Ví dụ namespace cho PR 42:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-pr-42
  labels:
    preview.example.com/repository: demo
    preview.example.com/pr: "42"
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Nhãn PSA và phiên bản tiêu chuẩn cần theo chính sách nền tảng. Latest phù hợp minh họa lab; môi trường vận hành có thể pin phiên bản được kiểm thử.

Namespace được tạo và quản lý bởi nền tảng, không nằm trong source PR. Với môi trường thực tế, bổ sung quota, network policy, service account và hạn chế truy cập phù hợp.

Không đặt credential quản trị hoặc secret production vào namespace. Không coi Restricted là cơ chế giới hạn mọi service account/Secret được tham chiếu; cần policy bổ sung khi mô hình yêu cầu.

### 6.5. Project cố định cho lab

Để bài lab chỉ có một PR, project có thể giới hạn chính xác namespace đã chuẩn bị:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: preview-lab
  namespace: argocd
spec:
  description: Preview lab for one reviewed pull request
  sourceRepos:
    - https://github.com/example/preview-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: demo-pr-42
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: ""
      kind: Pod
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
~~~

Thay URL và số PR trước khi áp dụng. Những loại child như Pod/ReplicaSet được liệt kê để hỗ trợ quan sát cùng các ràng buộc của phiên bản.

Khi mở rộng nhiều PR, có thể dùng cơ chế destination được quản lý phù hợp với dải namespace preview. Đừng mở namespace wildcard toàn cluster hoặc cho phép namespace argocd để tránh cập nhật project.

Project kiểm soát source, destination và loại tài nguyên; không tự chứng minh Pod template hoặc mã PR an toàn. [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 6.6. ApplicationSet

Lưu `pr-preview.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: demo-pr-preview
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - pullRequest:
        github:
          owner: example
          repo: preview-lab
          tokenRef:
            secretName: github-preview-token
            key: token
          labels:
            - preview
        filters:
          - branchMatch: '^preview/.*$'
            targetBranchMatch: '^main$'
        requeueAfterSeconds: 180
  syncPolicy:
    preserveResourcesOnDeletion: false
  template:
    metadata:
      name: 'demo-pr-{{.number}}'
      labels:
        app.kubernetes.io/part-of: demo-pr-preview
      annotations:
        preview.example.com/head-sha: '{{.head_sha}}'
        preview.example.com/branch: '{{.branch}}'
    spec:
      project: preview-lab
      source:
        repoURL: https://github.com/example/preview-lab.git
        targetRevision: '{{.head_sha}}'
        path: preview/manifests
      destination:
        server: https://kubernetes.default.svc
        namespace: 'demo-pr-{{.number}}'
~~~

Những lựa chọn quan trọng:

- Owner/repo, source repo, path, project và cluster cố định do nền tảng quản lý.
- Nhãn preview và filter chọn PR.
- Tên Application/namespace dựa trên số PR.
- Source revision dựa trên head SHA.
- Chưa bật child automatic sync.
- Preserve false phù hợp mục tiêu dọn workload dùng một lần khi child bị xóa; cần kiểm tra finalizer thực tế.
- Namespace không nằm trong tập workload do child quản lý, nên có vòng đời riêng.

Nếu repo công khai và lab dùng anonymous API, có thể bỏ tokenRef theo thiết kế đã chọn, chấp nhận phạm vi và rate limit tương ứng. Không để tokenRef trỏ tới Secret không tồn tại rồi coi lỗi là không có PR.

### 6.7. Gắn label và preview đầu ra

Chỉ gắn label preview sau khi đã xác minh PR lab và nguồn nội bộ phù hợp. Nếu parent chưa được áp dụng, có thể dùng generate để kiểm tra tập trước:

~~~bash
argocd appset generate pr-preview.yaml --argocd-context lab -o yaml
~~~

Kỳ vọng một Application demo-pr-42:

~~~text
project: preview-lab
repoURL: đúng repository lab
targetRevision: đúng head SHA quan sát được
destination server: cluster lab
destination namespace: demo-pr-42
~~~

Nếu nhiều PR khác cũng thỏa điều kiện, output có thể có nhiều Application. Không bỏ qua các thành viên đó; thu hẹp nguồn lab hoặc review toàn bộ tập.

Generate không tự build image hoặc tạo namespace. Nó cũng chưa chứng minh source SHA fetch được và workload triển khai thành công. [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 6.8. Áp dụng và sync có kiểm soát

Sau khi đã thay placeholder, chuẩn bị namespace/project/credential và xác nhận tập:

~~~bash
kubectl --context platform-lab apply -f pr-preview.yaml

kubectl --context platform-lab -n argocd get applicationset demo-pr-preview -o yaml

kubectl --context platform-lab -n argocd get application demo-pr-42 -o yaml
~~~

Đọc owner reference, finalizer và revision. Sau đó:

~~~bash
argocd app get demo-pr-42 --argocd-context lab

argocd app diff demo-pr-42 --argocd-context lab

argocd app sync demo-pr-42 --argocd-context lab
~~~

Quan sát workload:

~~~bash
kubectl --context platform-lab -n demo-pr-42 get deployment,replicaset,pod,service,configmap

kubectl --context platform-lab -n demo-pr-42 rollout status deployment/preview-web
~~~

Nếu cluster đích khác cluster điều khiển, dùng context đích đúng cho các lệnh workload. Không kết luận không có Pod vì đang đọc nhầm cluster.

### 6.9. Xem trang qua port-forward

~~~bash
kubectl --context platform-lab -n demo-pr-42 port-forward service/preview-web 8080:80
~~~

Mở địa chỉ localhost ở port 8080 trên máy người học. Dừng port-forward sau khi kiểm tra.

Lab không tạo ingress công khai. Khi triển khai preview URL thật, cần DNS, ingress, TLS, xác thực và giới hạn truy cập phù hợp; không coi hostname được template là đủ để bảo vệ một ứng dụng chưa được merge.

## 7. Commit mới và tính đúng của phiên bản preview

Sửa nội dung HTML trên branch của PR rồi push commit mới. Ghi head SHA mới.

Chuỗi quan sát:

1. SCM API thấy head SHA mới.
2. Generator cập nhật bộ tham số.
3. Application giữ tên demo-pr-42 nhưng targetRevision đổi.
4. Argo CD so sánh source mới.
5. Với lab manual sync, sync lại sau khi đọc diff.
6. Kiểm tra ConfigMap live và trang hiển thị.

ConfigMap volume có thời gian cập nhật theo cơ chế Kubernetes; không mặc định trình duyệt sẽ hiển thị ngay trong cùng thời điểm patch. Đối chiếu nội dung ConfigMap, Pod và cache trình duyệt trước khi kết luận dùng sai SHA.

Nếu child bật auto-sync, bước triển khai có thể tự diễn ra. Tuy nhiên, label preview cũ có thể vẫn còn sau push. Quy trình tin cậy phải xét commit mới, không chỉ trạng thái label được gắn từ trước.

## 8. Từ lab manual sync tới preview tự động

Có thể bổ sung child sync policy sau khi đã kiểm chứng ranh giới:

~~~yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: true
          prune: true
          selfHeal: true
~~~

Đây là đoạn bổ sung vào template, không phải manifest thay thế. Field enabled cần được hỗ trợ bởi phiên bản; điều chỉnh theo release đúng.

Auto-sync làm thay đổi quan hệ phê duyệt: PR mới hoặc head SHA mới có thể dẫn tới thực thi workload mà không có thao tác sync thủ công. Chỉ bật khi nguồn, admission, credential, dữ liệu và cơ chế gate đáp ứng mô hình tin cậy.

Tắt selfHeal không phải cách chắc chắn ngăn mọi cập nhật từ source. Nếu cần pause, xử lý đúng child auto-sync và ownership từ ApplicationSet. [Automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### 8.1. Image của ứng dụng thật

Với ứng dụng có build:

~~~text
PR head SHA
  → CI kiểm tra và build
  → Artifact/image gắn với SHA hoặc digest
  → Nguồn triển khai tham chiếu artifact đó
  → Argo CD sync
  → Health và kiểm thử preview
~~~

PR generator không chờ image tồn tại chỉ vì template có tag cùng SHA. Nếu Application chạy trước build hoàn tất, có thể gặp ImagePullBackOff hoặc lỗi khác.

Cần một cơ chế gate đáng tin theo SHA/artifact hoặc cơ chế cập nhật nguồn triển khai sau build. Không coi một label tồn tại lâu dài là bằng chứng tất cả head SHA tiếp theo đã build và được kiểm tra.

CI của PR không tin cậy cũng không nên nhận credential quản trị để tự patch Application. Với GitHub Actions, workflow đặc quyền thực thi nội dung PR chưa tin cậy cần được thiết kế theo hướng dẫn bảo mật. [Bảo mật workflow GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use).

## 9. Polling, webhook và độ trễ

### 9.1. Polling

PR generator định kỳ đọc API theo requeueAfterSeconds. Tài liệu hiện tại mô tả mặc định 30 phút; ví dụ lab chọn 180 giây để quan sát dễ hơn.

Giảm thời gian không đồng nghĩa preview sẵn sàng sau đúng số giây đó. Còn có thời gian generator, render, sync, scheduler, image pull và readiness.

Với nhiều ApplicationSet hoặc repository, polling quá dày làm tăng tải API và rate limit. Chọn khoảng phù hợp với quy mô.

### 9.2. Webhook

ApplicationSet có webhook server riêng theo cơ chế triển khai của nó. Không mặc định webhook Argo CD API server đang dùng cho Git source sẽ tự phục vụ PR generator.

Cần cấu hình endpoint, sự kiện phù hợp, HTTPS và xác minh secret theo tài liệu provider/Argo CD. Webhook là tín hiệu để xử lý lại dữ liệu, không phải approval cho nội dung PR. [Thực hành webhook của GitHub](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks).

Kiểm tra các sự kiện mở, đóng, mở lại, thay label và cập nhật commit được phiên bản hỗ trợ. Một delivery thành công chưa chứng minh workload đã rollout.

Polling vẫn hữu ích để đối soát khi delivery bị lỡ hoặc hạ tầng webhook tạm lỗi; thiết kế độ trễ theo cơ chế thật của hệ thống.

## 10. Cleanup khi PR không còn thuộc tập

### 10.1. PR đóng, merge hoặc mất label

Khi PR không còn phù hợp tiêu chí, generator không còn trả thành viên tương ứng. Nếu policy ApplicationSet cho phép delete, child có thể bị xóa.

Trong lab, cần kiểm tra:

~~~text
PR 42 đã không còn thỏa điều kiện.
Application demo-pr-42 đã được xử lý theo delete policy.
Resources finalizer của child đã dọn workload được quản lý nếu cấu hình yêu cầu.
Deployment/Service/ConfigMap không còn.
Namespace demo-pr-42 vẫn có owner vòng đời riêng.
~~~

Nếu controller policy là create-only hoặc create-update, child có thể còn live dù PR không còn được sinh. Auto-sync của child còn tồn tại là vấn đề khác; không gọi nó là preview đã được tắt.

### 10.2. Prune và xóa Application là hai cơ chế khác

`automated.prune` xử lý tài nguyên không còn trong source trong quá trình sync Application. Xóa Application kéo theo cleanup workload qua finalizer là một đường vòng đời khác.

Tắt prune không tự giữ workload khi Application bị xóa có resources finalizer. Ngược lại, preserveResourcesOnDeletion không tự bảo vệ mọi xóa namespace/PVC. [Vòng đời ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Đọc finalizer live; không suy toàn bộ từ field trên parent, nhất là với child đã tồn tại từ cấu hình trước.

### 10.3. Namespace cần owner dọn riêng

Lab tạo namespace bằng nền tảng, child chỉ quản lý Deployment/Service/ConfigMap. Vì vậy, đóng PR không tự chứng minh namespace đã được xóa.

Sau khi xác nhận child không còn được sinh, workload đã được dọn và namespace chỉ chứa tài nguyên lab của PR đó, nền tảng có thể xóa đúng namespace dùng một lần:

~~~bash
kubectl --context platform-lab delete namespace demo-pr-42
~~~

Thay bằng số PR thật và xác minh mục tiêu trước khi chạy. Không xóa namespace dùng chung hoặc namespace còn dữ liệu cần giữ.

Nếu có PVC, database, bucket, DNS hay tài nguyên cloud ngoài cluster, cần owner, chính sách giữ/xóa và kiểm tra thực tế riêng. Namespace rỗng không chứng minh không còn chi phí bên ngoài.

### 10.4. Dọn theo TTL và phát hiện rác

Ngoài trigger PR, nên có báo cáo tài nguyên quá tuổi hoặc không còn PR tương ứng. TTL không thay trigger chính nhưng giúp phát hiện cleanup lỗi.

Một bộ kiểm tra có thể đối chiếu:

~~~text
Application preview còn live nhưng PR đã đóng.
Namespace preview không còn Application.
PVC hoặc tài nguyên ngoài cluster vượt thời gian giữ.
Finalizer đang pending.
Preview gắn với SHA không còn hợp lệ theo policy.
~~~

Không tự xóa chỉ vì tên bắt đầu bằng demo-pr-. Dùng inventory ownership và chính sách được duyệt để xác định mục tiêu.

## 11. Lỗi API khác với tập PR rỗng

Một repository không có PR phù hợp khác với lỗi hết token, rate limit, timeout hoặc không được truy cập repository.

Không chuyển mọi lỗi API thành danh sách rỗng trong pipeline. Làm vậy có thể biến sự cố quyền truy cập thành tín hiệu loại bỏ môi trường.

Một số phiên bản có tùy chọn tiếp tục khi repository không được tìm thấy, trả tập rỗng thay vì lỗi. Nếu dùng tính năng đó, phải hiểu provider có thể trả 404 khi token mất quyền; tập rỗng có thể dẫn tới xóa child nếu policy cho phép.

Hành vi và field liên quan cần đối chiếu đúng release. Không bật tùy chọn bỏ qua lỗi chỉ để controller hết đỏ trước khi đánh giá cleanup và loại credential.

Kiểm thử thu hồi credential trên lab riêng và giữ bằng chứng trạng thái child. Không dùng token production để tạo lỗi có chủ đích.

## 12. Ranh giới tin cậy với PR và fork

### 12.1. PR có thể thay manifest và mã chạy

Nếu source path nằm ở head SHA của PR, tác giả có thể sửa Deployment, hook, image hoặc tài nguyên khác mà project cho phép. Một project chỉ hạn chế destination chưa đủ phân tích mọi nội dung workload.

Cần policy Pod, service account tối thiểu, giới hạn Secret/PVC tham chiếu, quota và mạng theo mô hình. Không cho workload preview sửa Argo CD, RBAC cluster hoặc namespace quản trị.

### 12.2. Giữ template quản trị ngoài quyền PR workload

Project, cluster, source repo và cơ chế credential nên nằm trong cấu hình nền tảng được review. Không lấy các giá trị nhạy cảm trực tiếp từ title, branch hoặc file do PR không tin cậy điều khiển.

Tài liệu ApplicationSet đặc biệt cảnh báo project được template và nguồn PR có thể chọn project quyền rộng. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

### 12.3. Namespace riêng không thay mọi lớp cô lập

Một Pod ở namespace riêng vẫn có thể gọi dịch vụ mạng, sử dụng tài nguyên node hoặc khai thác quyền đã được cấp theo cấu hình. Với mã không tin cậy từ bên ngoài, có thể cần cluster/runtime/nút riêng và cơ chế build an toàn hơn.

Lab này giới hạn nguồn nội bộ đã được kiểm soát. Không mở rộng thành “deploy mọi fork công khai” chỉ bằng cách bỏ label/filter.

### 12.4. Preview URL cũng cần kiểm soát

Ứng dụng chưa merge có thể có lỗi bảo mật hoặc hiển thị dữ liệu không nên công khai. Với preview URL thật, cân nhắc xác thực, hạn chế mạng, TLS, DNS và cache.

URL có số PR hoặc khó đoán không phải một cơ chế xác thực. Đóng PR cũng cần kiểm tra ingress/DNS/certificate và tài nguyên ngoài được dọn theo owner, không chỉ Deployment.

## 13. Bộ ca kiểm tra hoàn chỉnh

| Ca | Kỳ vọng cần chứng minh |
|---|---|
| PR mở nhưng chưa có label | Không thuộc tập preview theo mẫu |
| PR có label, đúng branch và target | Sinh đúng một Application cho PR |
| PR sai target branch | Filter loại đúng |
| Hai PR cùng repository | Hai định danh và namespace khác nhau |
| Push commit mới | Giữ tên child, revision đổi đúng SHA |
| Build chưa có image | Generator không tự chờ; gate triển khai phải giải quyết |
| PR từ fork | Bị loại theo quy trình hoặc được xử lý qua cơ chế đã kiểm chứng riêng |
| Bỏ label/đóng PR | Tập không còn child, cleanup theo policy |
| Reopen và label còn phù hợp | Có thể sinh lại theo dữ liệu SCM; xem xét namespace/dữ liệu cũ |
| Token hết hạn hoặc mất quyền | Phân loại lỗi, không tự coi là không còn PR |
| Tài nguyên pending finalizer | Có báo cáo và quy trình xử lý |
| Namespace còn sau cleanup | Owner nền tảng dọn đúng phạm vi |
| PR thay manifest đặc quyền | Project/admission chặn theo thiết kế |
| Webhook lỡ delivery | Polling/đối soát phát hiện trong khoảng được thiết kế |

Mỗi ca cần ghi PR number, head SHA, thời điểm, parent revision, child revision và kết quả workload khi có. Không lưu token hoặc nội dung Secret.

## 14. Chẩn đoán theo từng tầng

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| Không có Application | PR state, label/filter, credential API, rate limit, generator conditions |
| Chọn quá nhiều PR | AND/OR của filters, regex, labels, repo/owner |
| Có child nhưng source không fetch được | Repo credential, SHA, fork/ref và URL |
| Có child nhưng namespace lỗi | Namespace chưa được nền tảng cấp hoặc destination bị project chặn |
| Revision child không đổi | Polling/webhook, dữ liệu SCM, policy update, ignore hoặc controller |
| ImagePullBackOff | Build/artifact registry, tag/digest, pull credential; không chỉ generator |
| Trang cũ | SHA nguồn, ConfigMap live, rollout/volume update, cache truy cập |
| PR đóng nhưng child còn | Delete policy, lỗi API, polling, ownership |
| Child mất nhưng workload còn | Finalizer/preserve hoặc cleanup lỗi |
| Workload mất nhưng namespace còn | Namespace có owner riêng theo thiết kế |
| Webhook nhận 2xx nhưng preview chưa sẵn sàng | Queue, reconcile, source, sync và rollout |
| Mọi preview bị ảnh hưởng sau lỗi repo | Hành vi lỗi/tập rỗng và policy vòng đời theo phiên bản |

Không thêm quyền quản trị hoặc tắt TLS validation để chữa mọi lỗi. Xác định lớp lỗi rồi sửa cấu hình phù hợp của lab.

## 15. Câu hỏi tự kiểm tra

1. PR generator có tự build image hoặc chờ CI pass không?
2. Vì sao branch nguồn và branch đích cần đặt trong cùng filter khi muốn AND?
3. Label preview có tự phê duyệt mọi commit mới trong PR không?
4. Tên theo số PR có lợi gì so với tên chứa SHA?
5. Head SHA của source có chứng minh image đúng commit không?
6. Vì sao API token, Git credential và cluster credential cần được phân biệt?
7. Với fork, cần kiểm chứng việc fetch source như thế nào?
8. Đóng PR có luôn xóa namespace không?
9. Tắt prune có tự giữ workload khi Application bị xóa không?
10. Vì sao lỗi 404 hoặc mất quyền repository không nên tự chuyển thành tập rỗng?
11. Namespace riêng có đủ cho mã công khai không tin cậy không?
12. Bằng chứng nào cần có để kết luận preview đang chạy đúng SHA và đã được dọn hoàn toàn?

Bài thực hành đạt mục tiêu khi người học tạo được preview của một PR được chọn rõ ràng, quan sát đúng commit, cập nhật qua commit mới và chứng minh vòng đời Application, workload cùng namespace theo đúng chủ thể sở hữu.

## Tài liệu đối chiếu

Các field provider, filter và hành vi lỗi thay đổi theo release. Đối chiếu đúng Argo CD/CRD và SCM provider đang dùng trước khi tự động hóa toàn bộ vòng đời.

- [Pull Request generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [ApplicationSet resource modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/) và [deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/), [private repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/) và [auto-sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [GitHub webhook best practices](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) và [GitHub Actions security](https://docs.github.com/en/actions/reference/security/secure-use)
